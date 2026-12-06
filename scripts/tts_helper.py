"""Generate and embed edge-tts MP3 audio into Gaokao Anki cards.json.

Usage:
    python tts_helper.py <cards.json> [-o <out.json>] [--media-dir media]
                         [--en-voice en-US-AriaNeural] [--zh-voice zh-CN-XiaoxiaoNeural]
                         [--subjects 英语,语文] [--force]

Behavior:
    - Caches MP3 files in <media-dir>/tts_cache/ by content hash + voice.
    - Automatically determines what to speak and whether audio goes on the front
      or back (Extra) so answers are never leaked before flipping the card:
        * [英语-高频词汇]: highlighted English term -> front; optional example sentence -> back
        * [英语-写作]: English sentence inside {{c1::...}} (or back field) -> back (Extra)
        * [英语-语法填空]: reconstructed full English sentence -> back (Extra)
        * [语文-文言文]: classical Chinese sentence -> front (unless marked back)
        * [语文-默写] / [语文-古诗文默写]: answer lines -> back (Extra)
    - Explicit overrides on any card object:
        "tts_text": "exact text to synthesize",
        "tts_lang": "en" | "zh",
        "tts_position": "front" | "back" | "none"
"""

import argparse
import asyncio
import hashlib
import os
import re
import sys
from typing import Dict, List, Optional, Tuple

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

HIGHLIGHT_FONT_RE = re.compile(r'<font[^>]*>\s*<b>(.*?)</b>\s*</font>', re.IGNORECASE | re.DOTALL)
EXAMPLE_SENTENCE_RE = re.compile(r'<b>\s*【例句助记】\s*</b>\s*(.*?)(?:<br>|$)', re.IGNORECASE | re.DOTALL)


def _clean_english_for_tts(text: str) -> str:
    """Clean English card text (remove parenthesized cloze hints like (write) and ellipses)."""
    s = strip_html(text)
    s = re.sub(r'\s*\([A-Za-z][A-Za-z\s/\'-]*\)', '', s)
    s = s.replace('...', ' ').replace('…', ' ')
    return re.sub(r'\s+', ' ', s).strip()


def _clean_chinese_for_tts(text: str) -> str:
    """Clean Chinese text for natural TTS reading."""
    s = strip_html(text)
    s = re.sub(r'[「」『』\[\]【】]', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def infer_tts_jobs(card: dict, allowed_subjects: Optional[set] = None) -> List[Dict[str, str]]:
    """Infer TTS synthesis jobs for a single card dict.

    Returns a list of dicts: {"text": str, "lang": "en"|"zh", "position": "front"|"back"}.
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
        }]

    jobs: List[Dict[str, str]] = []
    body = text[m.end():] if m else text

    # 1. English High-Frequency Vocabulary
    if subject == '英语' and ('词汇' in module or '短语' in module or '词汇' in deck):
        term_match = HIGHLIGHT_FONT_RE.search(body)
        if term_match:
            term = _clean_english_for_tts(term_match.group(1))
            if term:
                jobs.append({
                    'text': term,
                    'lang': 'en',
                    'position': pos_override if pos_override in ('front', 'back') else 'front',
                })
        ex_match = EXAMPLE_SENTENCE_RE.search(body)
        if ex_match:
            ex_text = _clean_english_for_tts(ex_match.group(1))
            if ex_text:
                jobs.append({
                    'text': ex_text,
                    'lang': 'en',
                    'position': 'back',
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


def enrich_cards_with_tts(
    cards: List[dict],
    media_dir: str = 'media',
    en_voice: str = DEFAULT_EN_VOICE,
    zh_voice: str = DEFAULT_ZH_VOICE,
    allowed_subjects: Optional[set] = None,
    force: bool = False,
) -> Tuple[List[dict], int]:
    """Generate MP3 audio for eligible cards and attach [sound:...] tags + media paths."""
    cache_dir = os.path.join(media_dir, 'tts_cache')
    os.makedirs(cache_dir, exist_ok=True)

    card_jobs: List[Tuple[int, List[Dict[str, str]]]] = []
    unique_map: Dict[str, Tuple[str, str, str]] = {}

    for idx, card in enumerate(cards):
        jobs = infer_tts_jobs(card, allowed_subjects=allowed_subjects)
        if not jobs:
            continue
        resolved_jobs = []
        for job in jobs:
            voice = en_voice if job['lang'] == 'en' else zh_voice
            fname = _audio_filename(job['text'], voice)
            out_path = os.path.join(cache_dir, fname)
            job_copy = dict(job)
            job_copy['filename'] = fname
            job_copy['path'] = out_path
            resolved_jobs.append(job_copy)
            unique_map[out_path] = (job['text'], job['lang'], out_path)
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
        status_map.update(asyncio.run(_run_batch(pending_tasks, en_voice, zh_voice, force)))
    generated_count = sum(1 for ok in status_map.values() if ok)

    updated = [dict(c) for c in cards]
    for idx, resolved_jobs in card_jobs:
        card = updated[idx]
        media_list = list(card.get('media', []))
        is_basic = str(card.get('card_type', 'cloze')).lower() == 'basic'

        for job in resolved_jobs:
            if not status_map.get(job['path']):
                continue
            sound_tag = f"[sound:{job['filename']}]"
            if job['position'] == 'front':
                field_key = 'front' if is_basic and 'front' in card else 'text'
                if sound_tag not in card.get(field_key, ''):
                    card[field_key] = f"{card.get(field_key, '')} {sound_tag}".strip()
            else:
                if sound_tag not in card.get('extra', ''):
                    existing = card.get('extra', '').strip()
                    card['extra'] = f"{existing}<br>{sound_tag}" if existing else sound_tag

            rel_path = job['path'].replace('\\', '/')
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
    parser.add_argument('--subjects', default='英语,语文', help='Comma-separated subjects to enable TTS for')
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
        force=args.force,
    )
    out_path = args.output or args.cards_json
    save_cards_json(out_path, updated)
    print(f"[TTS] Processed {len(updated)} cards, active audio clips: {count} -> {out_path}")


if __name__ == '__main__':
    main()
