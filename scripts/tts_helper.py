"""Generate and embed edge-tts MP3 audio into Gaokao Anki cards.json.

Usage:
    python tts_helper.py <cards.json> [-o <out.json>] [--media-dir media]
                         [--en-voice en-US-AriaNeural] [--zh-voice zh-CN-XiaoxiaoNeural]
                         [--subjects 英语,语文] [--vocab-examples] [--force]

Behavior:
    - Caches MP3 files in <media-dir>/tts_cache/ by content hash + voice.
    - Automatically determines what to speak and whether audio goes on the front
      or back (Extra) so answers are never leaked before flipping the card:
        * [英语-高频词汇]: highlighted English word/phrase -> inline on front next to term
          (example sentences are NOT synthesized by default; pass --vocab-examples to opt in)
        * [英语-写作]: English sentence inside {{c1::...}} (or back field) -> back (Extra)
        * [英语-语法填空]: reconstructed full English sentence -> back (Extra)
        * [语文-文言文]: classical Chinese sentence -> front (unless marked back)
        * [语文-默写] / [语文-古诗文默写]: answer lines -> back (Extra)
    - Explicit overrides on any card object:
        "tts_text": "exact text to synthesize",
        "tts_lang": "en" | "zh",
        "tts_position": "front" | "back" | "none",
        "tts_examples": true | false
"""

import argparse
import asyncio
import hashlib
import os
import re
import socket
import sys
import threading
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from card_utils import (
    CLOZE_RE,
    SUBJECT_PREFIX_RE,
    load_cards_json,
    save_cards_json,
    strip_html,
)

DEFAULT_EN_VOICE = os.environ.get('GAOKAO_EN_VOICE', 'en-US-AriaNeural')
DEFAULT_ZH_VOICE = os.environ.get('GAOKAO_ZH_VOICE', 'zh-CN-XiaoxiaoNeural')

HIGHLIGHT_FONT_RE = re.compile(
    r'(?:<font[^>]*>\s*<b>(.*?)</b>\s*</font>|<b>\s*<font[^>]*>(.*?)</font>\s*</b>)',
    re.IGNORECASE | re.DOTALL,
)
BOLD_TAG_RE = re.compile(r'<b>(.*?)</b>', re.IGNORECASE | re.DOTALL)
EXAMPLE_SENTENCE_RE = re.compile(r'<b>\s*【例句助记】\s*</b>\s*(.*?)(?:<br>|$)', re.IGNORECASE | re.DOTALL)
VOCAB_KEYWORDS = ('词汇', '短语', '单词', '词组', '熟词生义')
POS_PREFIX_RE = re.compile(
    r'^(?:(?:n|v|vt|vi|adj|adv|prep|conj|pron|det|num|art|int)\.'
    r'(?:\s*/\s*(?:n|v|vt|vi|adj|adv|prep|conj|pron|det|num|art|int)\.)*\s+)+',
    re.IGNORECASE,
)


def _clean_english_for_tts(text: str) -> str:
    """Clean English card text (expand clozes, remove parenthesized hints like (write) and ellipses)."""
    s = CLOZE_RE.sub(lambda mm: mm.group(1), text or '')
    s = strip_html(s).replace('’', "'").replace('‘', "'")
    s = re.sub(r'\s*\([A-Za-z][A-Za-z\s/\'.-]*\)', '', s)
    s = s.replace('...', ' ').replace('…', ' ')
    return re.sub(r'\s+', ' ', s).strip()


def _normalize_spelling_variant(phrase: str) -> str:
    """Normalize common US/UK spelling differences to detect redundant slash variants."""
    words = []
    for raw_w in re.findall(r"[A-Za-z']+", phrase.lower()):
        w = raw_w
        if len(w) >= 5:
            w = re.sub(r'our', 'or', w)
            w = re.sub(r'ise\b', 'ize', w)
            w = re.sub(r'yse\b', 'yze', w)
            w = re.sub(r're\b', 'er', w)
            w = re.sub(r'ogue\b', 'og', w)
            w = re.sub(r'll(ed|ing|er)\b', r'l\1', w)
            w = w.replace('ae', 'e').replace('oe', 'e')
        words.append(w)
    return ' '.join(words)


def _clean_english_term_for_tts(text: str) -> str:
    """Clean an English headword or phrase for natural TTS pronunciation."""
    s = _clean_english_for_tts(text)
    if not s:
        return ''
    s = POS_PREFIX_RE.sub('', s).strip()
    s = re.sub(r"\bsb(?:'s|’s)\b", "somebody's", s, flags=re.IGNORECASE)
    s = re.sub(r"\bsth(?:'s|’s)\b", "something's", s, flags=re.IGNORECASE)
    s = re.sub(r'\bsb\.?(?=\s|$|[.,;?!])', 'somebody', s, flags=re.IGNORECASE)
    s = re.sub(r'\bsth\.?(?=\s|$|[.,;?!])', 'something', s, flags=re.IGNORECASE)
    s = re.sub(r'\s*[↔→←≈=]\s*', ', ', s)

    if '/' in s:
        parts = [re.sub(r'\s+', ' ', p).strip() for p in s.split('/')]
        deduped: List[str] = []
        seen_norms = set()
        for part in parts:
            if not part:
                continue
            norm = _normalize_spelling_variant(part)
            if norm and norm in seen_norms:
                continue
            if norm:
                seen_norms.add(norm)
            deduped.append(part)
        s = ', '.join(deduped)

    return re.sub(r'\s+', ' ', s).strip(' ,')


def _clean_chinese_for_tts(text: str) -> str:
    """Clean Chinese text for natural TTS reading."""
    s = strip_html(text)
    s = re.sub(r'[「」『』\[\]【】]', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def _extract_vocab_term(body: str) -> Tuple[str, bool]:
    """Extract target English term from vocab card body and whether it came from a highlight tag."""
    lead = re.split(r'<b>\s*【中文释义】|【中文释义】|<br\s*/?>', body, maxsplit=1, flags=re.IGNORECASE)[0]
    term_match = HIGHLIGHT_FONT_RE.search(lead)
    if term_match:
        raw = term_match.group(1) if term_match.group(1) is not None else term_match.group(2)
        return raw, True
    bold_match = BOLD_TAG_RE.search(lead)
    if bold_match:
        return bold_match.group(1), True
    return lead, False


def _insert_sound_inline_in_vocab(field_val: str, sound_tag: str) -> str:
    """Place [sound:...] immediately after the highlighted vocab term on the card front."""
    if sound_tag in field_val:
        return field_val

    prefix_match = SUBJECT_PREFIX_RE.match(field_val)
    offset = prefix_match.end() if prefix_match else 0
    rest = field_val[offset:]
    lead_split = re.split(r'(<b>\s*【中文释义】|【中文释义】|<br\s*/?>)', rest, maxsplit=1, flags=re.IGNORECASE)
    lead = lead_split[0]
    tail = ''.join(lead_split[1:])

    tag_match = HIGHLIGHT_FONT_RE.search(lead) or BOLD_TAG_RE.search(lead)
    if tag_match:
        end = tag_match.end()
        after_tag = lead[end:]
        existing_sound = re.match(r'^(\s*)\[sound:([^\]]+)\]', after_tag)
        if existing_sound:
            existing_fname = existing_sound.group(2)
            if existing_fname.startswith('tts_'):
                new_lead = f"{lead[:end]} {sound_tag}{after_tag[existing_sound.end():]}"
                return f"{field_val[:offset]}{new_lead}{tail}"
            return field_val
        new_lead = f"{lead[:end]} {sound_tag}{after_tag}"
        return f"{field_val[:offset]}{new_lead}{tail}"

    if re.search(r'\[sound:[^\]]+\]', lead):
        return field_val
    if lead.strip():
        return f"{field_val[:offset]}{lead.rstrip()} {sound_tag}{tail}"
    return f"{field_val} {sound_tag}".strip()


def infer_tts_jobs(
    card: dict,
    allowed_subjects: Optional[set] = None,
    include_vocab_examples: bool = False,
) -> List[Dict[str, object]]:
    """Infer TTS synthesis jobs for a single card dict.

    Returns a list of dicts:
      {"text": str, "lang": "en"|"zh", "position": "front"|"back", "inline_vocab": bool}.
    """
    pos_override = str(card.get('tts_position', '')).strip().lower()
    if pos_override == 'none' or card.get('tts') is False:
        return []

    text = card.get('text', '') or card.get('front', '')
    back = card.get('back', '')
    deck = card.get('deck', '')

    m = SUBJECT_PREFIX_RE.match(text)
    subject = m.group(1).strip() if m else ''
    module = (m.group(2) or '').strip() if m else ''
    if not subject and deck:
        parts = [p.strip() for p in deck.split('::') if p.strip()]
        subject = parts[1] if len(parts) >= 2 and parts[0] == '高考' else (parts[0] if parts else '')

    if allowed_subjects and subject and subject not in allowed_subjects:
        return []

    # Explicit tts_text override
    if card.get('tts_text'):
        tts_text = str(card['tts_text']).strip()
        lang = str(card.get('tts_lang', '')).lower()
        if not lang:
            lang = 'en' if re.search(r'[A-Za-z]{3,}', tts_text) and not re.search(r'[\u4e00-\u9fff]', tts_text) else 'zh'
        return [{
            'text': tts_text,
            'lang': lang,
            'position': pos_override if pos_override in ('front', 'back') else 'back',
            'inline_vocab': False,
        }]

    jobs: List[Dict[str, object]] = []
    body = text[m.end():] if m else text

    # 0. English Chinese-to-English Phrase Cloze ([英语-词汇填空]):
    #    Reconstruct complete English sentence and place audio strictly on back (Extra) to prevent leaks.
    if subject == '英语' and ('词汇填空' in module or '短语填空' in module):
        segments = re.split(r'(?:<br\s*/?>\s*)+', body, flags=re.IGNORECASE)
        en_segments = [
            seg for seg in segments
            if re.search(r'[A-Za-z]{2,}', CLOZE_RE.sub(lambda mm: mm.group(1), seg))
            and not re.search(r'^\s*(?:<small>)?\s*💡', seg)
        ]
        target_seg = en_segments[-1] if en_segments else body
        eng = _clean_english_for_tts(target_seg)
        if eng and re.search(r'[A-Za-z]{3,}', eng):
            jobs.append({
                'text': eng,
                'lang': 'en',
                'position': pos_override if pos_override in ('front', 'back') else 'back',
                'inline_vocab': False,
            })
        return jobs

    # 1. English High-Frequency Vocabulary (word/phrase audio only by default; no example audio)
    if subject == '英语' and any(k in module or k in deck for k in VOCAB_KEYWORDS):
        raw_term, _has_highlight = _extract_vocab_term(body)
        term = _clean_english_term_for_tts(raw_term)
        if term and re.search(r'[A-Za-z]', term):
            # Anti-leak: if the English term itself is hidden inside {{c1::...}}, move audio to back
            is_clozed_term = bool(CLOZE_RE.search(raw_term))
            default_pos = 'back' if is_clozed_term else 'front'
            target_pos = pos_override if pos_override in ('front', 'back') else default_pos
            jobs.append({
                'text': term,
                'lang': 'en',
                'position': target_pos,
                'inline_vocab': target_pos == 'front',
            })

        want_examples = bool(card.get('tts_examples', include_vocab_examples))
        if want_examples:
            ex_match = EXAMPLE_SENTENCE_RE.search(body)
            if ex_match:
                ex_text = _clean_english_for_tts(ex_match.group(1))
                if ex_text:
                    jobs.append({
                        'text': ex_text,
                        'lang': 'en',
                        'position': 'back',
                        'inline_vocab': False,
                    })
        return jobs

    # 2. English Writing (Chinese front -> English sentence answer)
    if subject == '英语' and ('写作' in module or '作文' in module or '写作' in deck):
        if back and re.search(r'[A-Za-z]{3,}', back):
            eng = _clean_english_for_tts(back)
        else:
            clozes = CLOZE_RE.findall(body)
            eng = _clean_english_for_tts(clozes[0][0]) if clozes else ''
        if eng:
            jobs.append({
                'text': eng,
                'lang': 'en',
                'position': pos_override if pos_override in ('front', 'back') else 'back',
            })
        return jobs

    # 3. English Grammar Cloze (fill only the first cloze = answer, drop syntax explanation cloze)
    if subject == '英语' and ('语法' in module or '语法填空' in deck):
        first_block = body.split('<b>【语法考点】')[0]
        # Replace {{c1::ans}} with ans and drop parenthesized hint words right after blank
        reconstructed = re.sub(
            r'(\{\{c\d+::(.*?)(?:::(.*?))?\}\})\s*\([^)]*\)',
            lambda mm: mm.group(2),
            first_block,
            flags=re.DOTALL,
        )
        reconstructed = CLOZE_RE.sub(lambda mm: mm.group(1), reconstructed)
        eng = _clean_english_for_tts(reconstructed)
        if eng and re.search(r'[A-Za-z]{3,}', eng):
            jobs.append({
                'text': eng,
                'lang': 'en',
                'position': pos_override if pos_override in ('front', 'back') else 'back',
            })
        return jobs

    # 4. Classical Chinese / Dictation
    if subject == '语文' and ('文言' in module or '文言' in deck):
        first_line = body.split('<br>')[0]
        zh = _clean_chinese_for_tts(first_line)
        if zh:
            jobs.append({
                'text': zh,
                'lang': 'zh',
                'position': pos_override if pos_override in ('front', 'back') else 'front',
            })
        return jobs

    if subject == '语文' and ('默写' in module or '诗词' in module or '诗歌' in module):
        clozes = CLOZE_RE.findall(body)
        if clozes:
            zh = _clean_chinese_for_tts('，'.join(c[0] for c in clozes))
            if zh:
                jobs.append({
                    'text': zh,
                    'lang': 'zh',
                    'position': pos_override if pos_override in ('front', 'back') else 'back',
                })
        return jobs

    return jobs


def _audio_filename(text: str, voice: str) -> str:
    digest = hashlib.sha1(f"{voice}||{text}".encode('utf-8')).hexdigest()[:12]
    return f"tts_{digest}.mp3"


async def _synthesize_one(
    edge_tts_mod,
    text: str,
    voice: str,
    out_path: str,
    sem: asyncio.Semaphore,
    force: bool = False,
) -> bool:
    if not force and os.path.isfile(out_path) and os.path.getsize(out_path) > 256:
        return True
    async with sem:
        for attempt in range(2):
            try:
                communicate = edge_tts_mod.Communicate(text, voice)
                await asyncio.wait_for(communicate.save(out_path), timeout=20.0)
                if os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
                    return True
            except Exception as exc:
                if attempt == 1:
                    print(f"[TTS Warning] Failed for '{text[:40]}...': {exc}", file=sys.stderr)
                await asyncio.sleep(0.5)
    return False


async def _run_batch(
    unique_tasks: List[Tuple[str, str, str]],
    en_voice: str,
    zh_voice: str,
    force: bool,
) -> Dict[str, bool]:
    try:
        import edge_tts
    except ImportError as exc:
        raise RuntimeError("edge-tts is not installed. Run: pip install edge-tts") from exc

    sem = asyncio.Semaphore(4)
    coros = []
    paths = []
    for text, lang, out_path in unique_tasks:
        voice = en_voice if lang == 'en' else zh_voice
        paths.append(out_path)
        coros.append(_synthesize_one(edge_tts, text, voice, out_path, sem, force=force))
    results = await asyncio.gather(*coros)
    return dict(zip(paths, results))


def _preflight_tts_runtime(timeout: float = 4.5) -> None:
    """Fail fast when offline or when socket/loopback is blocked (prevents asyncio.run hang)."""
    try:
        import edge_tts  # noqa: F401
    except ImportError as exc:
        raise RuntimeError("edge-tts is not installed. Run: pip install edge-tts") from exc

    # Verify asyncio's internal socketpair won't block forever on restricted Windows sandboxes
    pair_ok = {'done': False, 'err': None}

    def _probe_pair() -> None:
        try:
            s1, s2 = socket.socketpair()
            s1.close()
            s2.close()
            pair_ok['done'] = True
        except Exception as exc:
            pair_ok['err'] = exc

    t = threading.Thread(target=_probe_pair, daemon=True)
    t.start()
    t.join(timeout=min(timeout, 2.0))
    if not pair_ok['done']:
        detail = pair_ok['err'] or 'loopback socketpair timed out'
        raise RuntimeError(f"Async runtime/loopback unavailable for edge-tts ({detail}).")

    # Verify target TTS host (or configured HTTP/HTTPS proxy) is reachable without waiting 20s+ per task
    proxy_url = (
        os.environ.get('HTTPS_PROXY')
        or os.environ.get('https_proxy')
        or os.environ.get('HTTP_PROXY')
        or os.environ.get('http_proxy')
        or os.environ.get('ALL_PROXY')
        or os.environ.get('all_proxy')
        or ''
    ).strip()
    if proxy_url:
        parsed = urlparse(proxy_url if '://' in proxy_url else f'http://{proxy_url}')
        host = parsed.hostname or '127.0.0.1'
        port = parsed.port or 443
    else:
        host, port = 'speech.platform.bing.com', 443

    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass
    except OSError as exc:
        raise RuntimeError(f"Network unavailable for edge-tts ({host}:{port}: {exc}).") from exc


def enrich_cards_with_tts(
    cards: List[dict],
    media_dir: str = 'media',
    en_voice: str = DEFAULT_EN_VOICE,
    zh_voice: str = DEFAULT_ZH_VOICE,
    allowed_subjects: Optional[set] = None,
    include_vocab_examples: bool = False,
    force: bool = False,
    base_dir: str = '',
) -> Tuple[List[dict], int]:
    """Generate MP3 audio for eligible cards and attach [sound:...] tags + media paths."""
    cache_dir = os.path.join(media_dir, 'tts_cache')
    os.makedirs(cache_dir, exist_ok=True)

    card_jobs: List[Tuple[int, List[Dict[str, object]]]] = []
    unique_map: Dict[str, Tuple[str, str, str]] = {}

    for idx, card in enumerate(cards):
        jobs = infer_tts_jobs(
            card,
            allowed_subjects=allowed_subjects,
            include_vocab_examples=include_vocab_examples,
        )
        if not jobs:
            continue
        resolved_jobs = []
        for job in jobs:
            voice = en_voice if job['lang'] == 'en' else zh_voice
            fname = _audio_filename(str(job['text']), voice)
            out_path = os.path.join(cache_dir, fname)
            job_copy = dict(job)
            job_copy['filename'] = fname
            job_copy['path'] = out_path
            resolved_jobs.append(job_copy)
            unique_map[out_path] = (str(job['text']), str(job['lang']), out_path)
        card_jobs.append((idx, resolved_jobs))

    if not unique_map:
        return cards, 0

    status_map: Dict[str, bool] = {}
    pending_tasks: List[Tuple[str, str, str]] = []
    for text, lang, out_path in unique_map.values():
        if not force and os.path.isfile(out_path) and os.path.getsize(out_path) > 256:
            status_map[out_path] = True
        else:
            pending_tasks.append((text, lang, out_path))

    if pending_tasks:
        _preflight_tts_runtime()
        status_map.update(asyncio.run(_run_batch(pending_tasks, en_voice, zh_voice, force)))
    generated_count = sum(1 for ok in status_map.values() if ok)

    abs_base = os.path.abspath(base_dir) if base_dir else ''
    updated = [dict(c) for c in cards]
    for idx, resolved_jobs in card_jobs:
        card = updated[idx]
        media_list = list(card.get('media', []))
        is_basic = str(card.get('card_type', 'cloze')).lower() == 'basic'

        for job in resolved_jobs:
            job_path = str(job['path'])
            if not status_map.get(job_path):
                continue
            sound_tag = f"[sound:{job['filename']}]"
            if job['position'] == 'front':
                field_key = 'front' if is_basic and 'front' in card else 'text'
                cur_val = card.get(field_key, '')
                if job.get('inline_vocab'):
                    card[field_key] = _insert_sound_inline_in_vocab(cur_val, sound_tag)
                elif sound_tag not in cur_val:
                    card[field_key] = f"{cur_val} {sound_tag}".strip()
            else:
                if sound_tag not in card.get('extra', ''):
                    existing = card.get('extra', '').strip()
                    card['extra'] = f"{existing}<br>{sound_tag}" if existing else sound_tag

            rel_path = job_path
            if abs_base:
                abs_job = os.path.abspath(job_path)
                try:
                    if os.path.commonpath([abs_base, abs_job]) == abs_base:
                        rel_path = os.path.relpath(abs_job, abs_base)
                except ValueError:
                    pass
            rel_path = rel_path.replace('\\', '/')
            if rel_path not in media_list:
                media_list.append(rel_path)

        if media_list:
            card['media'] = media_list

    return updated, generated_count


def main() -> None:
    parser = argparse.ArgumentParser(description='Synthesize edge-tts MP3 audio for cards.json')
    parser.add_argument('cards_json', help='Input cards JSON file')
    parser.add_argument('-o', '--output', help='Output JSON path (defaults to overwriting input)')
    parser.add_argument('--media-dir', default='', help='Base media directory (defaults to <input_dir>/media)')
    parser.add_argument('--en-voice', default=DEFAULT_EN_VOICE, help=f'English voice (default: {DEFAULT_EN_VOICE})')
    parser.add_argument('--zh-voice', default=DEFAULT_ZH_VOICE, help=f'Chinese voice (default: {DEFAULT_ZH_VOICE})')
    parser.add_argument('--subjects', default='英语', help='Comma-separated subjects to enable TTS for')
    parser.add_argument(
        '--vocab-examples',
        action='store_true',
        help='Also synthesize English vocab example sentences on card back (disabled by default)',
    )
    parser.add_argument('--force', action='store_true', help='Regenerate cached MP3 files')
    args = parser.parse_args()

    input_dir = os.path.dirname(os.path.abspath(args.cards_json)) or '.'
    effective_media_dir = args.media_dir or os.path.join(input_dir, 'media')

    cards = load_cards_json(args.cards_json)
    allowed = {s.strip() for s in args.subjects.split(',') if s.strip()} if args.subjects else None
    updated, count = enrich_cards_with_tts(
        cards,
        media_dir=effective_media_dir,
        en_voice=args.en_voice,
        zh_voice=args.zh_voice,
        allowed_subjects=allowed,
        include_vocab_examples=args.vocab_examples,
        force=args.force,
        base_dir=input_dir,
    )
    out_path = args.output or args.cards_json
    save_cards_json(out_path, updated)
    print(f"[TTS] Processed {len(updated)} cards, active audio clips: {count} -> {out_path}")


if __name__ == '__main__':
    main()
