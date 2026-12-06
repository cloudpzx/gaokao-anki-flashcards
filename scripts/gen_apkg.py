"""Generate Anki .apkg files with embedded images and TTS audio for Gaokao flashcards.

Usage:
    python gen_apkg.py <cards.json|cards.txt> <output.apkg> [--tts] [--media-dir media]

Supports:
    - Both cards.json and 3-column Anki .txt files as input
    - Cloze cards (card_type="cloze", default) and Basic Q&A cards (card_type="basic")
    - Optional --tts to automatically synthesize MP3 audio via edge-tts
    - Deterministic deck IDs and note GUIDs so re-importing updates rather than duplicates
    - Mobile-friendly light + dark mode (.nightMode) CSS
"""

import argparse
import os
import sys
from typing import Dict, List

import genanki

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from card_utils import (
    deterministic_guid,
    deterministic_id,
    enrich_vocab_card,
    extract_media_refs,
    load_cards_json,
    sanitize_tags,
    validate_card_text,
)

SHARED_CSS = (
    '.card {'
    '  font-family: "Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", "Droid Sans Fallback", arial, sans-serif;'
    '  font-size: 18px;'
    '  line-height: 1.65;'
    '  color: #222;'
    '  background: #fff;'
    '  text-align: left;'
    '  padding: 14px;'
    '  word-wrap: break-word;'
    '}'
    ' img {'
    '  max-width: 100%;'
    '  height: auto;'
    '  margin: 8px 0;'
    '  display: block;'
    '  border-radius: 4px;'
    '}'
    ' .cloze { font-weight: bold; color: #0066cc; }'
    ' small { color: #555; }'
    ' sub, sup { font-size: 75%; line-height: 0; position: relative; vertical-align: baseline; }'
    ' sup { top: -0.45em; }'
    ' sub { bottom: -0.25em; }'
    ' .nightMode.card, .nightMode .card, .night_mode.card, .night_mode .card { color: #e6e6e6; background: #1e1e1e; }'
    ' .nightMode .cloze, .night_mode .cloze { color: #66b3ff; }'
    ' .nightMode small, .night_mode small { color: #aaaaaa; }'
    ' .nightMode font[color="#0066cc"], .night_mode font[color="#0066cc"] { color: #66b3ff !important; }'
)

# Fixed model ID — keep constant so Anki recognises updates to existing cards.
CLOZE_MODEL_ID = 1607392320
BASIC_MODEL_ID = 1607392321

CLOZE_MODEL = genanki.Model(
    CLOZE_MODEL_ID,
    'Gaokao Cloze with Images',
    model_type=genanki.Model.CLOZE,
    fields=[
        {'name': 'Text'},
        {'name': 'Extra'},
    ],
    templates=[{
        'name': 'Cloze',
        'qfmt': '{{cloze:Text}}',
        'afmt': '{{cloze:Text}}<br><br>{{Extra}}',
    }],
    css=SHARED_CSS,
)

BASIC_MODEL = genanki.Model(
    BASIC_MODEL_ID,
    'Gaokao Basic',
    model_type=genanki.Model.FRONT_BACK,
    fields=[
        {'name': 'Front'},
        {'name': 'Back'},
        {'name': 'Extra'},
    ],
    templates=[{
        'name': 'Card 1',
        'qfmt': '{{Front}}',
        'afmt': '{{FrontSide}}<hr id="answer">{{Back}}<br><br>{{Extra}}',
    }],
    css=SHARED_CSS,
)


def parse_txt_to_cards(txt_path: str) -> List[dict]:
    """Parse a 3-column tab-separated Anki .txt file into cards.json format."""
    cards: List[dict] = []
    with open(txt_path, 'r', encoding='utf-8-sig') as f:
        for line_no, raw_line in enumerate(f, 1):
            line = raw_line.rstrip('\r\n')
            if not line or line.startswith('#'):
                continue
            parts = line.split('\t')
            if len(parts) < 2:
                raise ValueError(f"{txt_path}:{line_no}: expected at least 2 tab-separated columns.")
            text = parts[0]
            deck = parts[1].strip() or '高考::其他'
            tags = sanitize_tags(parts[2] if len(parts) >= 3 else '')
            cards.append({
                'text': text,
                'extra': '',
                'deck': deck,
                'tags': tags,
                'media': [],
            })
    return cards


def _resolve_media_path(ref: str, explicit_media: List[str], media_dir: str, base_dir: str = '.') -> str:
    """Resolve an image or sound filename referenced in card HTML to a disk path."""
    base = os.path.basename(ref)
    for m in explicit_media:
        if os.path.basename(m) == base:
            for candidate in (m, os.path.join(base_dir, m)):
                if os.path.isfile(candidate):
                    return candidate
    candidates = [
        ref,
        os.path.join(base_dir, ref),
        os.path.join(media_dir, base),
        os.path.join(media_dir, 'tts_cache', base),
        os.path.join(base_dir, 'media', base),
        os.path.join(base_dir, 'media', 'tts_cache', base),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return ''


def build_apkg(
    input_path: str,
    output_path: str,
    use_tts: bool = False,
    tts_optional: bool = False,
    media_dir: str = '',
    tts_subjects: str = '英语,语文',
    strict_validate: bool = False,
    en_voice: str = '',
    zh_voice: str = '',
    include_vocab_examples: bool = False,
) -> None:
    """Read cards JSON/TXT and produce an .apkg package."""
    input_dir = os.path.dirname(os.path.abspath(input_path)) or '.'
    effective_media_dir = media_dir or os.path.join(input_dir, 'media')

    if input_path.lower().endswith('.txt'):
        cards = parse_txt_to_cards(input_path)
    else:
        cards = load_cards_json(input_path)

    if not cards:
        print('Error: input contains 0 cards.', file=sys.stderr)
        sys.exit(1)

    cards = [enrich_vocab_card(c) for c in cards]

    if use_tts or tts_optional:
        try:
            from tts_helper import DEFAULT_EN_VOICE, DEFAULT_ZH_VOICE, enrich_cards_with_tts
            allowed = {s.strip() for s in tts_subjects.split(',') if s.strip()} if tts_subjects else None
            cards, tts_count = enrich_cards_with_tts(
                cards,
                media_dir=effective_media_dir,
                en_voice=en_voice or DEFAULT_EN_VOICE,
                zh_voice=zh_voice or DEFAULT_ZH_VOICE,
                allowed_subjects=allowed,
                include_vocab_examples=include_vocab_examples,
                base_dir=input_dir,
            )
            print(f'[TTS] Active audio files generated/reused: {tts_count}')
        except Exception as exc:
            if tts_optional:
                print(f'[TTS Warning] Skipping TTS audio (offline or missing dependency): {exc}', file=sys.stderr)
            else:
                raise

    decks: Dict[str, genanki.Deck] = {}
    all_media = []
    validation_issues = 0

    for idx, card in enumerate(cards, 1):
        deck_name = card.get('deck', '高考::其他').strip() or '高考::其他'
        if deck_name not in decks:
            decks[deck_name] = genanki.Deck(deterministic_id(deck_name), deck_name)

        card_type = str(card.get('card_type', 'cloze')).strip().lower()
        tags = sanitize_tags(card.get('tags', []))
        extra = card.get('extra', '')

        if card_type == 'basic':
            front = card.get('front', card.get('text', ''))
            back = card.get('back', '')
            issues = validate_card_text(front, f'{back}\n{extra}')
            guid = card.get('guid') or deterministic_guid(deck_name, f'{front}||{back}', 'basic')
            note = genanki.Note(
                model=BASIC_MODEL,
                fields=[front, back, extra],
                tags=tags,
                guid=guid,
            )
            combined_html = f'{front}\n{back}\n{extra}'
        else:
            text = card.get('text', '')
            issues = validate_card_text(text, extra)
            guid = card.get('guid') or deterministic_guid(deck_name, text, 'cloze')
            note = genanki.Note(
                model=CLOZE_MODEL,
                fields=[text, extra],
                tags=tags,
                guid=guid,
            )
            combined_html = f'{text}\n{extra}'

        if issues:
            validation_issues += len(issues)
            for msg in issues:
                print(f'[Validation Warning] Card #{idx}: {msg}', file=sys.stderr)
            if strict_validate:
                sys.exit(1)

        decks[deck_name].add_note(note)

        explicit_media = [m for m in card.get('media', []) if m]
        for media_path in explicit_media:
            resolved_explicit = media_path if os.path.isfile(media_path) else os.path.join(input_dir, media_path)
            if os.path.isfile(resolved_explicit):
                all_media.append(resolved_explicit)
            else:
                print(f'[Warning] Card #{idx} media file not found: {media_path}', file=sys.stderr)

        imgs, sounds = extract_media_refs(combined_html)
        for ref in imgs + sounds:
            resolved = _resolve_media_path(ref, explicit_media, effective_media_dir, base_dir=input_dir)
            if resolved:
                all_media.append(resolved)
            else:
                print(f'[Warning] Card #{idx} referenced media missing on disk: {ref}', file=sys.stderr)

    # Deduplicate media files by basename so genanki doesn't bundle duplicates
    unique_media_by_name: Dict[str, str] = {}
    for path in all_media:
        unique_media_by_name.setdefault(os.path.basename(path), path)

    pkg = genanki.Package(list(decks.values()))
    pkg.media_files = list(unique_media_by_name.values())
    pkg.write_to_file(output_path)

    print(f'[SUCCESS] Generated: {output_path}')
    print(f'   Cards: {len(cards)}')
    print(f'   Decks: {", ".join(decks.keys())}')
    print(f'   Media files: {len(pkg.media_files)}')
    if validation_issues:
        print(f'   Validation warnings: {validation_issues}')


def main() -> None:
    parser = argparse.ArgumentParser(description='Generate Gaokao Anki .apkg package')
    parser.add_argument('input_path', help='Path to cards.json or Anki .txt file')
    parser.add_argument('output_path', help='Output .apkg file path')
    parser.add_argument('--tts', action='store_true', help='Synthesize and embed edge-tts MP3 audio')
    parser.add_argument('--tts-optional', action='store_true', help='Try TTS audio and fall back cleanly if offline')
    parser.add_argument('--tts-subjects', default='英语,语文', help='Subjects enabled for --tts')
    parser.add_argument('--en-voice', default='', help='Optional English edge-tts voice (e.g. en-GB-SoniaNeural)')
    parser.add_argument('--zh-voice', default='', help='Optional Chinese edge-tts voice')
    parser.add_argument(
        '--vocab-examples',
        action='store_true',
        help='Also synthesize English vocab example sentences on card back (disabled by default)',
    )
    parser.add_argument('--media-dir', default='', help='Media directory (defaults to <input_dir>/media)')
    parser.add_argument('--strict', action='store_true', help='Fail if validation warnings occur')
    args = parser.parse_args()

    build_apkg(
        input_path=args.input_path,
        output_path=args.output_path,
        use_tts=args.tts,
        tts_optional=args.tts_optional,
        media_dir=args.media_dir,
        tts_subjects=args.tts_subjects,
        strict_validate=args.strict,
        en_voice=args.en_voice,
        zh_voice=args.zh_voice,
        include_vocab_examples=args.vocab_examples,
    )


if __name__ == '__main__':
    main()
