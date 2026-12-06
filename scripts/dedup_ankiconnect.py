"""Semantic deduplication for Anki via AnkiConnect + local TF-IDF pre-screening + Agent review.

Zero external API keys required:
  1. `scan`: Pulls notes from AnkiConnect, splits into Protected Pool (reps > 0, strictly
     read-only) and Candidate Pool (is:new, not suspended, not tagged auto_dup), runs fast
     local CJK n-gram + English token TF-IDF similarity, and writes `dedup_candidates.json`.
     Also supports `--cards-file <cards.json|cards.txt>` for pre-import duplicate checks!
  2. Agent Semantic Review: The AI Agent inspects `dedup_candidates.json`, filters out Gaokao
     false positives (e.g. 有丝分裂 vs 减数分裂, 少量 vs 过量), and saves `dedup_decisions.json`.
  3. `apply`: Re-verifies `reps == 0` for safety, suspends confirmed duplicate new cards,
     tags them `auto_dup`, optionally merges better explanations into old cards (with
     `--apply-upgrades`), and generates `dedup_report.md`.

Usage:
    python dedup_ankiconnect.py scan [--deck 高考] [-o dedup_candidates.json] [--threshold 0.28]
    python dedup_ankiconnect.py scan --cards-file cards.json [-o dedup_candidates.json]
    python dedup_ankiconnect.py scan --cards-file cards.json --ref-file ankidroid_export.txt -o dedup_candidates.json
    python dedup_ankiconnect.py filter cards.json dedup_decisions.json -o clean_cards.json
    python dedup_ankiconnect.py apply dedup_decisions.json [--report dedup_report.md] [--apply-upgrades]
"""

import argparse
import json
import math
import os
import re
import sys
from collections import Counter
from datetime import datetime
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ankiconnect_client import AnkiConnectClient, AnkiConnectError
from card_utils import SUBJECT_PREFIX_RE, load_cards_json, save_cards_json, strip_for_semantic, strip_html
from gen_apkg import parse_txt_to_cards

CJK_SPAN_RE = re.compile(r'[\u4e00-\u9fff]+')
EN_WORD_RE = re.compile(r'[a-zA-Z]{2,}')
CHEM_NUM_RE = re.compile(r'(?:[A-Z][a-z]?\d*|\d+(?:\.\d+)?)')
EN_HEAD_FONT_RE = re.compile(r'<font[^>]*>\s*<b>([A-Za-z][A-Za-z\s/\'-]{1,40})</b>', re.IGNORECASE)
EN_SINGLE_TERM_RE = re.compile(r'^[A-Za-z][A-Za-z\s/\'-]{1,40}$')
STOP_CJK = set('的了是在和与及或把将被让给用从向到于中上下里内外面有会能可要就都也而并又且对为以之其所什么怎么哪谁多少几啊呢吧吗？。，、：；！？（）()[] ')


def tokenize_semantic(clean_text: str, answers: Optional[List[str]] = None) -> Counter:
    """Build weighted token counts (CJK 1/2-grams, English unigrams/bigrams, short boosted answers)."""
    counts: Counter = Counter()

    def add_tokens(text: str, weight: int = 1) -> None:
        for span in CJK_SPAN_RE.findall(text):
            for ch in span:
                if ch not in STOP_CJK:
                    counts[f'zh1:{ch}'] += weight
            for i in range(len(span) - 1):
                counts[f'zh2:{span[i:i + 2]}'] += 2 * weight

        words = [w.lower() for w in EN_WORD_RE.findall(text)]
        for w in words:
            counts[f'en:{w}'] += 2 * weight
        for i in range(len(words) - 1):
            counts[f'en2:{words[i]}_{words[i + 1]}'] += 2 * weight

        for tok in CHEM_NUM_RE.findall(text):
            if len(tok) >= 2:
                counts[f'tok:{tok}'] += 2 * weight

    add_tokens(clean_text, weight=1)
    for ans in answers or []:
        if len(ans.strip()) <= 10:
            add_tokens(ans, weight=1)
    return counts


def _cjk_char_bigram_sets(text: str) -> Tuple[set, set]:
    cset = {ch for span in CJK_SPAN_RE.findall(text) for ch in span if ch not in STOP_CJK}
    bset = set()
    for span in CJK_SPAN_RE.findall(text):
        for i in range(len(span) - 1):
            bset.add(span[i:i + 2])
    return cset, bset


def _cjk_lexical_similarity(text_a: str, text_b: str) -> float:
    """Compute CJK character + bigram Dice/bounded-containment similarity for paraphrased Chinese."""
    ca, ba = _cjk_char_bigram_sets(text_a)
    cb, bb = _cjk_char_bigram_sets(text_b)
    if not ca or not cb:
        return 0.0
    char_inter = len(ca & cb)
    char_dice = (2.0 * char_inter) / (len(ca) + len(cb))
    char_ov = char_inter / max(min(len(ca), len(cb)), 6)
    bi_dice = (2.0 * len(ba & bb)) / (len(ba) + len(bb)) if (ba and bb) else 0.0
    return 0.4 * char_dice + 0.35 * char_ov + 0.25 * bi_dice


def _answer_overlap(ans_a: List[str], ans_b: List[str]) -> float:
    if not ans_a or not ans_b:
        return 0.0
    set_a = {re.sub(r'\s+', '', a.lower()) for a in ans_a if len(a.strip()) >= 2}
    set_b = {re.sub(r'\s+', '', b.lower()) for b in ans_b if len(b.strip()) >= 2}
    if not set_a or not set_b:
        return 0.0
    exact = len(set_a & set_b) / max(len(set_a), len(set_b))
    contain_hits = 0
    for a in set_a:
        if any((a in b or b in a) for b in set_b):
            contain_hits += 1
    contain = contain_hits / max(len(set_a), len(set_b))

    joined_a = ''.join(sorted(set_a))
    joined_b = ''.join(sorted(set_b))
    grams_a = {c for c in joined_a if c not in STOP_CJK} | {joined_a[i:i + 2] for i in range(len(joined_a) - 1)}
    grams_b = {c for c in joined_b if c not in STOP_CJK} | {joined_b[i:i + 2] for i in range(len(joined_b) - 1)}
    dice = (2.0 * len(grams_a & grams_b)) / (len(grams_a) + len(grams_b)) if (grams_a and grams_b) else 0.0
    return max(exact, 0.85 * contain, 0.8 * dice)


def _extract_en_headwords(raw_primary: str, cloze_answers: List[str]) -> set:
    """Extract target English vocabulary headwords/phrases for cross-format matching."""
    terms = set()
    for m in EN_HEAD_FONT_RE.findall(raw_primary or ''):
        cleaned = re.sub(r'\s*\([^)]*\)', '', m).strip().lower()
        if cleaned:
            terms.add(cleaned)
    for ans in cloze_answers or []:
        t = ans.strip()
        if EN_SINGLE_TERM_RE.match(t) and len(t) >= 3:
            terms.add(t.lower())
    return terms


def _is_classical_chinese(rec: dict) -> bool:
    """Return True if a card belongs to Classical Chinese (文言文)."""
    if rec.get('subject') != '语文':
        return False
    deck = rec.get('deck', '')
    module = rec.get('module', '')
    raw = rec.get('raw_primary', '')
    return ('文言' in deck) or ('文言' in module) or ('【重点字】' in raw) or ('【全句译文】' in raw)


def _extract_classical_sentence(raw_primary: str) -> str:
    """Extract only the original classical Chinese quote (CJK chars only, no definitions/translations)."""
    body = SUBJECT_PREFIX_RE.sub('', raw_primary or '')
    head = re.split(r'(?:<br\s*/?>|<b>\s*【重点字】|【重点字】)', body, maxsplit=1, flags=re.IGNORECASE)[0]
    head_clean = strip_html(head)
    return ''.join(CJK_SPAN_RE.findall(head_clean))


def _classical_sentence_similarity(sent_a: str, sent_b: str) -> Tuple[float, float]:
    """Return (char_dice, bigram_containment) between two CJK-only classical quotes."""
    if not sent_a or not sent_b:
        return 0.0, 0.0
    ca, cb = set(sent_a), set(sent_b)
    char_dice = (2.0 * len(ca & cb)) / (len(ca) + len(cb))
    ba = {sent_a[i:i + 2] for i in range(len(sent_a) - 1)}
    bb = {sent_b[i:i + 2] for i in range(len(sent_b) - 1)}
    if ba and bb:
        bi_cont = len(ba & bb) / min(len(ba), len(bb))
    else:
        bi_cont = 1.0 if sent_a == sent_b else 0.0
    return char_dice, bi_cont


def _extract_primary_text_from_anki_note(note: dict) -> Tuple[str, str]:
    """Return (primary_text, extra_text) from an AnkiConnect notesInfo entry."""
    fields = note.get('fields', {})
    if 'Text' in fields:
        return fields['Text'].get('value', ''), fields.get('Extra', {}).get('value', '')
    if 'Front' in fields and 'Back' in fields:
        front = fields['Front'].get('value', '')
        back = fields['Back'].get('value', '')
        extra = fields.get('Extra', {}).get('value', '')
        return f'{front}<br>{back}', extra
    ordered = sorted(fields.items(), key=lambda kv: kv[1].get('order', 0))
    primary = ordered[0][1].get('value', '') if ordered else ''
    extra = ordered[1][1].get('value', '') if len(ordered) > 1 else ''
    return primary, extra


def fetch_anki_pool(client: AnkiConnectClient, deck: str) -> List[dict]:
    """Fetch notes and review statistics from AnkiConnect for the target deck."""
    query = f'deck:"{deck}"' if deck else '*'
    card_ids = client.find_cards(query)
    if not card_ids:
        return []

    cards = client.cards_info(card_ids)
    note_stats: Dict[int, dict] = {}
    for c in cards:
        nid = c['note']
        entry = note_stats.setdefault(nid, {
            'note_id': nid,
            'deck': c.get('deckName', ''),
            'model': c.get('modelName', ''),
            'card_ids': [],
            'max_reps': 0,
            'max_interval': 0,
            'all_suspended': True,
            'any_new': False,
        })
        entry['card_ids'].append(c['cardId'])
        entry['max_reps'] = max(entry['max_reps'], int(c.get('reps', 0)))
        entry['max_interval'] = max(entry['max_interval'], int(c.get('interval', 0)))
        if int(c.get('queue', 0)) != -1:
            entry['all_suspended'] = False
        if int(c.get('type', 0)) == 0:
            entry['any_new'] = True

    notes = client.notes_info(list(note_stats.keys()))
    records: List[dict] = []
    for n in notes:
        nid = n['noteId']
        st = note_stats[nid]
        primary, extra = _extract_primary_text_from_anki_note(n)
        sem = strip_for_semantic(primary, st['deck'])
        tags = n.get('tags', [])
        records.append({
            'note_id': nid,
            'card_ids': st['card_ids'],
            'deck': st['deck'],
            'model': n.get('modelName', st['model']),
            'tags': tags,
            'max_reps': st['max_reps'],
            'max_interval': st['max_interval'],
            'suspended': st['all_suspended'],
            'is_protected': st['max_reps'] > 0,
            'raw_primary': primary,
            'raw_extra': extra,
            'extra_clean': strip_html(extra),
            **sem,
        })
    return records


def build_tfidf_vectors(token_lists: List[Counter]) -> List[Dict[str, float]]:
    """Compute L2-normalized sparse TF-IDF vectors (pure Python, zero numpy needed)."""
    n_docs = len(token_lists)
    if n_docs == 0:
        return []

    df: Counter = Counter()
    for tc in token_lists:
        for term in tc.keys():
            df[term] += 1

    use_idf = n_docs >= 20
    vectors: List[Dict[str, float]] = []
    for tc in token_lists:
        vec: Dict[str, float] = {}
        sq_sum = 0.0
        for term, cnt in tc.items():
            tf = 1.0 + math.log(cnt)
            idf = (math.log((n_docs + 1.0) / (df[term] + 1.0)) + 1.0) if use_idf else 1.0
            w = tf * idf
            vec[term] = w
            sq_sum += w * w
        if sq_sum > 0.0:
            inv_norm = 1.0 / math.sqrt(sq_sum)
            for term in vec:
                vec[term] *= inv_norm
        vectors.append(vec)
    return vectors


def _sparse_cosine(vec_a: Dict[str, float], vec_b: Dict[str, float]) -> float:
    if len(vec_a) > len(vec_b):
        vec_a, vec_b = vec_b, vec_a
    return sum(w * vec_b[t] for t, w in vec_a.items() if t in vec_b)


def _load_local_records(path: str, id_prefix: str = 'local', is_protected: bool = False) -> List[dict]:
    """Load cards.json or Anki .txt into normalized scan records for offline use."""
    raw_cards = parse_txt_to_cards(path) if path.lower().endswith('.txt') else load_cards_json(path)
    records = []
    for idx, c in enumerate(raw_cards):
        raw_text = c.get('text') or f"{c.get('front', '')}<br>{c.get('back', '')}"
        sem = strip_for_semantic(raw_text, c.get('deck', ''))
        records.append({
            'local_index': idx,
            'note_id': f'{id_prefix}_{idx}',
            'deck': c.get('deck', ''),
            'tags': c.get('tags', []),
            'max_reps': 1 if is_protected else 0,
            'max_interval': 0,
            'suspended': False,
            'is_protected': is_protected,
            'raw_primary': raw_text,
            'raw_extra': c.get('extra', ''),
            'extra_clean': strip_html(c.get('extra', '')),
            **sem,
        })
    return records


def scan_duplicates(
    url: str,
    deck: str,
    output_path: str,
    threshold: float = 0.28,
    top_k: int = 3,
    cross_subject: bool = False,
    include_intra_new: bool = True,
    new_tag_filter: str = '',
    cards_file: str = '',
    ref_file: str = '',
) -> dict:
    """Run local TF-IDF pre-screening against AnkiConnect notes or an offline --ref-file."""
    if ref_file:
        anki_records = _load_local_records(ref_file, id_prefix='ref', is_protected=bool(cards_file))
    else:
        client = AnkiConnectClient(url=url)
        client.ping()
        anki_records = fetch_anki_pool(client, deck=deck)

    if not anki_records and not cards_file:
        result = {
            'mode': 'offline_ref' if ref_file else 'anki_pool',
            'deck': deck or '*',
            'protected_count': 0,
            'candidate_count': 0,
            'pairs': [],
        }
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print('[Scan] No existing notes found in target deck.')
        return result

    if cards_file:
        candidates = _load_local_records(cards_file, id_prefix='local', is_protected=False)
        references = [r for r in anki_records if not r['suspended'] and 'auto_dup' not in r['tags']]
        if not references and include_intra_new:
            references = candidates
        mode = 'pre_import_offline' if ref_file else 'pre_import'
    else:
        protected = [r for r in anki_records if r['is_protected']]
        candidates = []
        for r in anki_records:
            if r['is_protected'] or r['suspended'] or 'auto_dup' in r['tags']:
                continue
            if new_tag_filter and new_tag_filter not in r['tags']:
                continue
            candidates.append(r)
        references = protected + (candidates if include_intra_new else [])
        mode = 'anki_pool'

    if not candidates or not references:
        result = {
            'mode': mode,
            'deck': deck or '*',
            'protected_count': sum(1 for r in anki_records if r['is_protected']),
            'candidate_count': len(candidates),
            'pairs': [],
        }
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(
            f'[Scan] Protected={result["protected_count"]}, Candidates={len(candidates)}, '
            f'Pairs=0 -> {output_path}'
        )
        return result

    all_docs = candidates + references
    tokens = [tokenize_semantic(d['clean_text'], d.get('cloze_answers')) for d in all_docs]
    vecs = build_tfidf_vectors(tokens)
    cand_vecs = vecs[:len(candidates)]
    ref_vecs = vecs[len(candidates):]

    pairs = []
    seen_pairs = set()

    for ci, cand in enumerate(candidates):
        scored_matches = []
        for ri, ref in enumerate(references):
            if mode == 'anki_pool':
                if cand['note_id'] == ref['note_id']:
                    continue
                if not ref['is_protected'] and int(cand['note_id']) < int(ref['note_id']):
                    continue
            elif ref is cand or cand['note_id'] == ref['note_id']:
                continue
            elif str(cand['note_id']).startswith('local_') and str(ref['note_id']).startswith('local_'):
                if int(cand['local_index']) <= int(ref['local_index']):
                    continue
            if not cross_subject and cand['subject'] and ref['subject'] and cand['subject'] != ref['subject']:
                continue

            tfidf_sim = _sparse_cosine(cand_vecs[ci], ref_vecs[ri])
            ans_ov = _answer_overlap(cand.get('cloze_answers', []), ref.get('cloze_answers', []))
            cjk_lex = _cjk_lexical_similarity(cand['clean_text'], ref['clean_text'])
            en_head_match = 0.0
            if (cand['subject'] == '英语' or ref['subject'] == '英语'):
                ch = _extract_en_headwords(cand.get('raw_primary', ''), cand.get('cloze_answers', []))
                rh = _extract_en_headwords(ref.get('raw_primary', ''), ref.get('cloze_answers', []))
                if ch & rh:
                    en_head_match = 0.78

            # Classical Chinese: different original sentences with the same grammar/word point are NOT duplicates
            if _is_classical_chinese(cand) and _is_classical_chinese(ref):
                sa = _extract_classical_sentence(cand.get('raw_primary', ''))
                sb = _extract_classical_sentence(ref.get('raw_primary', ''))
                char_dice, bi_cont = _classical_sentence_similarity(sa, sb)
                if bi_cont < 0.50 and char_dice < 0.60:
                    continue
                blended = max(0.50 * char_dice + 0.50 * bi_cont, 0.60 * tfidf_sim + 0.40 * bi_cont)
            else:
                blended = max(tfidf_sim, cjk_lex, en_head_match, 0.60 * tfidf_sim + 0.25 * cjk_lex + 0.15 * ans_ov)
            if blended >= threshold:
                scored_matches.append((blended, tfidf_sim, ans_ov, ref))

        scored_matches.sort(key=lambda x: x[0], reverse=True)
        for blended, tfidf_sim, ans_ov, ref in scored_matches[:top_k]:
            pair_key = (str(cand['note_id']), str(ref['note_id']))
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)
            pairs.append({
                'new_note_id': cand['note_id'],
                'old_note_id': ref['note_id'],
                'old_is_protected': bool(ref['is_protected']),
                'old_reps': ref['max_reps'],
                'old_interval': ref.get('max_interval', 0),
                'similarity': round(blended, 4),
                'tfidf_cosine': round(tfidf_sim, 4),
                'answer_overlap': round(ans_ov, 4),
                'subject': cand['subject'] or ref['subject'],
                'new_deck': cand['deck'],
                'old_deck': ref['deck'],
                'new_text': cand['clean_text'],
                'new_answers': cand.get('cloze_answers', []),
                'new_extra': cand.get('extra_clean', ''),
                'old_text': ref['clean_text'],
                'old_answers': ref.get('cloze_answers', []),
                'old_extra': ref.get('extra_clean', ''),
            })

    pairs.sort(key=lambda p: p['similarity'], reverse=True)
    result = {
        'generated_at': datetime.now().isoformat(timespec='seconds'),
        'mode': mode,
        'deck': deck or '*',
        'threshold': threshold,
        'protected_count': sum(1 for r in anki_records if r['is_protected']),
        'candidate_count': len(candidates),
        'pair_count': len(pairs),
        'pairs': pairs,
    }
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(
        f'[Scan] Mode={mode} | Protected(reps>0)={result["protected_count"]} | '
        f'Candidates={len(candidates)} | Candidate Pairs={len(pairs)} -> {output_path}'
    )
    return result


def apply_decisions(
    url: str,
    decisions_path: str,
    report_path: str = 'dedup_report.md',
    dup_tag: str = 'auto_dup',
    apply_upgrades: bool = False,
    open_browser: bool = False,
) -> dict:
    """Safely suspend & tag confirmed duplicate new cards while protecting reviewed cards."""
    with open(decisions_path, 'r', encoding='utf-8-sig') as f:
        raw = json.load(f)
    decisions = raw.get('decisions', raw) if isinstance(raw, dict) else raw
    if not isinstance(decisions, list):
        raise ValueError('decisions JSON must be a list or an object with a "decisions" list.')

    client = AnkiConnectClient(url=url)
    client.ping()

    dup_items = [d for d in decisions if d.get('is_duplicate') is True]
    new_ids = sorted({int(d['new_note_id']) for d in dup_items if str(d.get('new_note_id', '')).isdigit()})
    old_ids = sorted({int(d['old_note_id']) for d in dup_items if str(d.get('old_note_id', '')).isdigit()})

    notes_map = {n['noteId']: n for n in client.notes_info(list(set(new_ids + old_ids)))}
    all_card_ids = []
    for n in notes_map.values():
        all_card_ids.extend(n.get('cards', []))
    cards_map = {c['cardId']: c for c in client.cards_info(all_card_ids)}

    suspended_notes = []
    skipped_protected = []
    upgraded_notes = []
    upgrade_suggestions = []
    report_rows = []

    for item in dup_items:
        nid = item.get('new_note_id')
        oid = item.get('old_note_id')
        if not str(nid).isdigit():
            continue
        nid = int(nid)
        oid = int(oid) if str(oid).isdigit() else None

        note_info = notes_map.get(nid)
        if not note_info:
            continue

        cids = note_info.get('cards', [])
        max_reps = max((int(cards_map[cid].get('reps', 0)) for cid in cids if cid in cards_map), default=0)
        if max_reps > 0:
            skipped_protected.append({'new_note_id': nid, 'max_reps': max_reps, 'reason': item.get('reason', '')})
            continue

        client.suspend(cids)
        client.add_tags([nid], dup_tag)
        suspended_notes.append(nid)

        better = str(item.get('better_source', 'same')).lower()
        upgrade_note = item.get('upgrade_note', '')
        upgrade_fields = item.get('upgrade_fields')

        if better == 'new':
            if apply_upgrades and oid and isinstance(upgrade_fields, dict) and upgrade_fields:
                client.update_note_fields(oid, upgrade_fields)
                upgraded_notes.append({'old_note_id': oid, 'from_new_note_id': nid, 'fields': list(upgrade_fields.keys())})
            else:
                upgrade_suggestions.append({
                    'new_note_id': nid,
                    'old_note_id': oid,
                    'upgrade_note': upgrade_note or '新卡表述或解析更完整，可手动复制覆盖老卡字段（不丢进度）',
                })

        old_primary = ''
        if oid and oid in notes_map:
            old_primary = strip_html(_extract_primary_text_from_anki_note(notes_map[oid])[0])
        new_primary = strip_html(_extract_primary_text_from_anki_note(note_info)[0])

        report_rows.append({
            'new_note_id': nid,
            'old_note_id': oid,
            'reason': item.get('reason', ''),
            'better_source': better,
            'new_preview': new_primary[:80],
            'old_preview': old_primary[:80],
            'upgrade_note': upgrade_note,
        })

    # Write clean Markdown report
    lines = [
        f'# Anki 语义去重执行报告 ({datetime.now().strftime("%Y-%m-%d %H:%M")})',
        '',
        f'- 复核总条数：{len(decisions)}',
        f'- 确认重复并已隔离（暂停 + 标签 `{dup_tag}`）：**{len(suspended_notes)}** 张新卡',
        f'- 保护跳过（已有复习记录 `reps > 0`）：**{len(skipped_protected)}** 张',
        f'- 自动合并更新老卡：**{len(upgraded_notes)}** 张',
        '',
        '## 已隔离重复卡片明细',
        '',
        '| 新卡 NoteID | 老卡 NoteID | 新卡摘要 | 老卡摘要 | 判重理由 | 更优来源 |',
        '|---|---|---|---|---|---|',
    ]
    for r in report_rows:
        def _md_cell(s: str) -> str:
            return re.sub(r'\s+', ' ', (s or '')).replace('|', '｜').strip()

        lines.append(
            f"| `{r['new_note_id']}` | `{r['old_note_id']}` | {_md_cell(r['new_preview'])} | {_md_cell(r['old_preview'])} | {_md_cell(r['reason'])} | `{r['better_source']}` |"
        )

    if upgrade_suggestions:
        lines.extend([
            '',
            '## 可“移花接木”升级的老卡建议（新卡内容更优）',
            '',
        ])
        for s in upgrade_suggestions:
            lines.append(f"- 新卡 `{s['new_note_id']}` → 建议补充到老卡 `{s['old_note_id']}`：{s['upgrade_note']}")

    if skipped_protected:
        lines.extend([
            '',
            '## 安全保护拦截（未改动）',
            '',
        ])
        for sp in skipped_protected:
            lines.append(f"- Note `{sp['new_note_id']}` 已有 {sp['max_reps']} 次复习记录，已拒绝暂停。")

    lines.extend([
        '',
        '## 后续操作建议',
        '',
        f'在 Anki 浏览器中搜索 `tag:{dup_tag}`，确认无误杀后全选删除即可；老卡复习进度已完整保留。',
    ])

    with open(report_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')

    if open_browser and suspended_notes:
        client.gui_browse(f'tag:{dup_tag}')

    print(
        f'[Apply] Suspended & tagged ({dup_tag}): {len(suspended_notes)} | '
        f'Protected skipped: {len(skipped_protected)} | Report: {report_path}'
    )
    return {
        'suspended_note_ids': suspended_notes,
        'skipped_protected': skipped_protected,
        'upgraded_notes': upgraded_notes,
        'report_path': report_path,
    }


def filter_local_cards(cards_json_path: str, decisions_path: str, output_path: str) -> dict:
    """Filter out confirmed local_<idx> duplicates from cards.json (for offline/mobile DSH Go)."""
    cards = load_cards_json(cards_json_path)
    with open(decisions_path, 'r', encoding='utf-8-sig') as f:
        raw = json.load(f)
    decisions = raw.get('decisions', raw) if isinstance(raw, dict) else raw

    drop_indices = set()
    for d in decisions:
        if d.get('is_duplicate') is True:
            nid = str(d.get('new_note_id', ''))
            if nid.startswith('local_') and nid[6:].isdigit():
                drop_indices.add(int(nid[6:]))

    kept = [c for idx, c in enumerate(cards) if idx not in drop_indices]
    save_cards_json(output_path, kept)
    print(f'[Filter] Kept {len(kept)}/{len(cards)} cards (removed {len(drop_indices)} duplicate(s)) -> {output_path}')
    return {'total': len(cards), 'kept': len(kept), 'removed': len(drop_indices), 'output_path': output_path}


def main() -> None:
    parser = argparse.ArgumentParser(description='Zero-API semantic deduplication via AnkiConnect or offline files')
    parser.add_argument('--url', default=os.environ.get('ANKICONNECT_URL', 'http://127.0.0.1:8765'))
    sub = parser.add_subparsers(dest='command', required=True)

    p_scan = sub.add_parser('scan', help='Scan AnkiConnect pool or offline files for candidate duplicate pairs')
    p_scan.add_argument('--deck', default='高考', help='Deck prefix/name to scan (empty for all decks)')
    p_scan.add_argument('-o', '--output', default='dedup_candidates.json', help='Output candidates JSON path')
    p_scan.add_argument('--threshold', type=float, default=0.28, help='Similarity threshold (0-1)')
    p_scan.add_argument('--top-k', type=int, default=3, help='Max candidate matches per new card')
    p_scan.add_argument('--cross-subject', action='store_true', help='Compare across different subjects')
    p_scan.add_argument('--no-intra-new', action='store_true', help='Do not compare new cards against each other')
    p_scan.add_argument('--new-tag', default='', help='Only check new notes carrying this tag')
    p_scan.add_argument('--cards-file', default='', help='Optional local cards.json/.txt for pre-import check')
    p_scan.add_argument('--ref-file', default='', help='Optional exported Anki .txt/.json for offline mobile scan')

    p_filter = sub.add_parser('filter', help='Filter confirmed duplicates out of local cards.json (offline/mobile)')
    p_filter.add_argument('cards_json', help='Input local cards.json')
    p_filter.add_argument('decisions_json', help='Path to dedup_decisions.json')
    p_filter.add_argument('-o', '--output', required=True, help='Output filtered cards.json path')

    p_apply = sub.add_parser('apply', help='Apply AI-verified dedup_decisions.json safely via AnkiConnect')
    p_apply.add_argument('decisions_json', help='Path to dedup_decisions.json produced by AI review')
    p_apply.add_argument('--report', default='dedup_report.md', help='Output Markdown report path')
    p_apply.add_argument('--tag', default='auto_dup', help='Tag added to suspended duplicate new cards')
    p_apply.add_argument('--apply-upgrades', action='store_true', help='Apply upgrade_fields to old cards')
    p_apply.add_argument('--open-browser', action='store_true', help='Open Anki Browser filtered to auto_dup')

    args = parser.parse_args()
    try:
        if args.command == 'scan':
            scan_duplicates(
                url=args.url,
                deck=args.deck,
                output_path=args.output,
                threshold=args.threshold,
                top_k=args.top_k,
                cross_subject=args.cross_subject,
                include_intra_new=not args.no_intra_new,
                new_tag_filter=args.new_tag,
                cards_file=args.cards_file,
                ref_file=args.ref_file,
            )
        elif args.command == 'filter':
            filter_local_cards(args.cards_json, args.decisions_json, args.output)
        elif args.command == 'apply':
            apply_decisions(
                url=args.url,
                decisions_path=args.decisions_json,
                report_path=args.report,
                dup_tag=args.tag,
                apply_upgrades=args.apply_upgrades,
                open_browser=args.open_browser,
            )
    except AnkiConnectError as exc:
        print(f'[ERROR] {exc}', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
