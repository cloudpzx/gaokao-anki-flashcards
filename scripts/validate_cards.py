"""Validate Gaokao Anki .txt or cards.json outputs before import.

Usage:
    python validate_cards.py <file.txt|cards.json> [--media-dir media] [--strict]
"""

import argparse
import os
import sys
from typing import List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from card_utils import extract_media_refs, load_cards_json, validate_card_text

REQUIRED_HEADERS = [
    '#separator:tab',
    '#html:true',
    '#deck column:2',
    '#tags column:3',
]


def validate_txt(path: str) -> List[str]:
    errors: List[str] = []
    with open(path, 'rb') as bf:
        raw = bf.read()
    if raw.startswith(b'\xef\xbb\xbf'):
        errors.append('File contains UTF-8 BOM; save as UTF-8 without BOM for clean Anki import.')

    try:
        lines = raw.decode('utf-8-sig').splitlines()
    except UnicodeDecodeError as exc:
        errors.append(f'File is not valid UTF-8 ({exc}); Anki requires UTF-8 encoding.')
        print(f'[Validate TXT] {path}: checked 0 cards, {len(errors)} issue(s).')
        return errors
    headers = [ln.strip() for ln in lines[:6] if ln.strip().startswith('#')]
    for req in REQUIRED_HEADERS:
        if req not in headers:
            errors.append(f'Missing required header line: {req}')
    if not any(h.startswith('#notetype:') for h in headers):
        errors.append('Missing #notetype: header line (e.g. #notetype:填空题).')

    card_count = 0
    for idx, line in enumerate(lines, 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        cols = line.split('\t')
        if len(cols) != 3:
            errors.append(f'Line {idx}: expected 3 tab-separated columns, found {len(cols)}.')
            continue
        card_count += 1
        col1, col2, _col3 = cols
        if not col2.strip():
            errors.append(f'Line {idx}: Deck column (column 2) is empty.')
        for msg in validate_card_text(col1, check_single_line=True):
            errors.append(f'Line {idx}: {msg}')

    print(f'[Validate TXT] {path}: checked {card_count} cards, {len(errors)} issue(s).')
    return errors


def validate_json(path: str, media_dir: str = '') -> List[str]:
    errors: List[str] = []
    cards = load_cards_json(path)
    input_dir = os.path.dirname(os.path.abspath(path)) or '.'
    effective_media_dir = media_dir or os.path.join(input_dir, 'media')

    for idx, card in enumerate(cards, 1):
        card_type = str(card.get('card_type', 'cloze')).lower()
        extra = card.get('extra', '')
        if card_type == 'basic':
            front = card.get('front', card.get('text', ''))
            back = card.get('back', '')
            if not front or not back:
                errors.append(f'Card #{idx}: basic card requires both front and back.')
            for msg in validate_card_text(front, f'{back}\n{extra}'):
                errors.append(f'Card #{idx}: {msg}')
            combined = f'{front}\n{back}\n{extra}'
        else:
            text = card.get('text', '')
            if not text:
                errors.append(f'Card #{idx}: cloze card requires non-empty text.')
            for msg in validate_card_text(text, extra):
                errors.append(f'Card #{idx}: {msg}')
            # Anti-leak check for Chinese-to-English phrase cloze cards ([英语-词汇填空])
            if '[英语-词汇填空]' in text or '[英语-短语填空]' in text:
                if '💡' in text:
                    errors.append(f'Card #{idx}: move 💡考点/💡提示 from text to extra on [英语-词汇填空] cards to avoid leaking answers on front.')
                if '[sound:' in text:
                    errors.append(f'Card #{idx}: move [sound:...] from text to extra on [英语-词汇填空] cards to avoid audio leaks on front.')
            combined = f'{text}\n{extra}'

        for tag in card.get('tags', []) if isinstance(card.get('tags'), list) else []:
            if ' ' in str(tag).strip():
                errors.append(f'Card #{idx}: tag "{tag}" contains spaces (Anki splits tags on spaces).')

        explicit_media = card.get('media', [])
        resolved_explicit = {}
        for m in explicit_media:
            if os.path.isfile(m):
                resolved_explicit[os.path.basename(m)] = m
            elif os.path.isfile(os.path.join(input_dir, m)):
                resolved_explicit[os.path.basename(m)] = os.path.join(input_dir, m)
            else:
                errors.append(f'Card #{idx}: media file missing on disk: {m}')

        imgs, sounds = extract_media_refs(combined)
        for ref in imgs + sounds:
            base = os.path.basename(ref)
            found = base in resolved_explicit
            if not found:
                for p in (
                    ref,
                    os.path.join(input_dir, ref),
                    os.path.join(effective_media_dir, base),
                    os.path.join(effective_media_dir, 'tts_cache', base),
                    os.path.join(input_dir, 'media', base),
                    os.path.join(input_dir, 'media', 'tts_cache', base),
                ):
                    if os.path.isfile(p):
                        found = True
                        break
            if not found:
                errors.append(f'Card #{idx}: referenced media "{ref}" not found on disk.')

    print(f'[Validate JSON] {path}: checked {len(cards)} cards, {len(errors)} issue(s).')
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description='Validate Gaokao Anki .txt or .json files')
    parser.add_argument('input_path', help='Path to .txt or .json file')
    parser.add_argument('--media-dir', default='', help='Media directory (defaults to <input_dir>/media)')
    parser.add_argument('--strict', action='store_true', help='Exit with non-zero code on any issue')
    args = parser.parse_args()

    if args.input_path.lower().endswith('.txt'):
        issues = validate_txt(args.input_path)
    else:
        issues = validate_json(args.input_path, media_dir=args.media_dir)

    for err in issues:
        print(f'  - {err}')

    if args.strict and issues:
        sys.exit(1)


if __name__ == '__main__':
    main()
