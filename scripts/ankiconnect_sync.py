"""Push Gaokao cards (with images & optional TTS audio) directly to Anki via AnkiConnect.

Usage:
    python ankiconnect_sync.py <cards.json|cards.txt> [--tts] [--media-dir media]
                               [--batch-tag import::261206] [--allow-duplicate]
                               [--url http://127.0.0.1:8765]
"""

import argparse
import os
import sys
from datetime import datetime
from typing import Dict, List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ankiconnect_client import AnkiConnectClient, AnkiConnectError
from card_utils import enrich_vocab_card, extract_media_refs, load_cards_json, sanitize_tags, validate_card_text
from gen_apkg import SHARED_CSS, _resolve_media_path, parse_txt_to_cards

CLOZE_MODEL_NAME = 'Gaokao Cloze with Images'
BASIC_MODEL_NAME = 'Gaokao Basic'


def ensure_models(client: AnkiConnectClient) -> None:
    """Create Gaokao Cloze and Basic note types in Anki if missing."""
    existing = set(client.model_names())
    if CLOZE_MODEL_NAME not in existing:
        client.create_model(
            model_name=CLOZE_MODEL_NAME,
            fields=['Text', 'Extra'],
            css=SHARED_CSS,
            is_cloze=True,
            templates=[{
                'Name': 'Cloze',
                'Front': '{{cloze:Text}}',
                'Back': '{{cloze:Text}}<br><br>{{Extra}}',
            }],
        )
    if BASIC_MODEL_NAME not in existing:
        client.create_model(
            model_name=BASIC_MODEL_NAME,
            fields=['Front', 'Back', 'Extra'],
            css=SHARED_CSS,
            is_cloze=False,
            templates=[{
                'Name': 'Card 1',
                'Front': '{{Front}}',
                'Back': '{{FrontSide}}<hr id="answer">{{Back}}<br><br>{{Extra}}',
            }],
        )


def sync_cards(
    input_path: str,
    url: str,
    use_tts: bool = False,
    media_dir: str = 'media',
    tts_subjects: str = '英语,语文',
    batch_tag: str = '',
    allow_duplicate: bool = False,
    skip_validate: bool = False,
    en_voice: str = '',
    zh_voice: str = '',
    include_vocab_examples: bool = False,
) -> Dict[str, object]:
    """Push cards and media directly to Anki via AnkiConnect."""
    input_dir = os.path.dirname(os.path.abspath(input_path)) or '.'
    effective_media_dir = media_dir or os.path.join(input_dir, 'media')
    cards = parse_txt_to_cards(input_path) if input_path.lower().endswith('.txt') else load_cards_json(input_path)
    if not cards:
        raise ValueError('Input contains 0 cards.')

    cards = [enrich_vocab_card(c) for c in cards]

    if not skip_validate:
        all_issues: List[str] = []
        for idx, card in enumerate(cards, 1):
            card_type = str(card.get('card_type', 'cloze')).lower()
            extra = card.get('extra', '')
            if card_type == 'basic':
                front = card.get('front', card.get('text', ''))
                back = card.get('back', '')
                issues = validate_card_text(front, f'{back}\n{extra}')
            else:
                issues = validate_card_text(card.get('text', ''), extra)
            for msg in issues:
                all_issues.append(f'Card #{idx}: {msg}')
        if all_issues:
            preview = '\n  - '.join(all_issues[:10])
            raise AnkiConnectError(
                f'Validation failed ({len(all_issues)} issue(s)); fix formatting before syncing '
                f'(or pass --skip-validate):\n  - {preview}'
            )

    if use_tts:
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
        print(f'[TTS] Synthesized/cached {tts_count} audio clip(s).')

    client = AnkiConnectClient(url=url)
    version = client.ping()
    print(f'[AnkiConnect] Connected (API v{version}) at {url}')
    ensure_models(client)

    existing_decks = set(client.deck_names())
    uploaded_media = set()
    notes_payload: List[dict] = []

    auto_batch_tag = batch_tag or f"import::{datetime.now().strftime('%y%m%d')}"

    for card in cards:
        deck_name = card.get('deck', '高考::其他').strip() or '高考::其他'
        if deck_name not in existing_decks:
            client.create_deck(deck_name)
            existing_decks.add(deck_name)

        card_type = str(card.get('card_type', 'cloze')).lower()
        tags = sanitize_tags(card.get('tags', []))
        if auto_batch_tag not in tags:
            tags.append(auto_batch_tag)

        extra = card.get('extra', '')
        if card_type == 'basic':
            front = card.get('front', card.get('text', ''))
            back = card.get('back', '')
            model_name = BASIC_MODEL_NAME
            fields = {'Front': front, 'Back': back, 'Extra': extra}
            combined_html = f'{front}\n{back}\n{extra}'
        else:
            text = card.get('text', '')
            model_name = CLOZE_MODEL_NAME
            fields = {'Text': text, 'Extra': extra}
            combined_html = f'{text}\n{extra}'

        explicit_media = [m for m in card.get('media', []) if m]
        for path in explicit_media:
            resolved_p = path if os.path.isfile(path) else os.path.join(input_dir, path)
            if os.path.isfile(resolved_p):
                fname = os.path.basename(resolved_p)
                if fname not in uploaded_media:
                    client.store_media_file(fname, resolved_p)
                    uploaded_media.add(fname)

        imgs, sounds = extract_media_refs(combined_html)
        for ref in imgs + sounds:
            fname = os.path.basename(ref)
            if fname in uploaded_media:
                continue
            resolved = _resolve_media_path(ref, explicit_media, effective_media_dir, base_dir=input_dir)
            if resolved:
                client.store_media_file(fname, resolved)
                uploaded_media.add(fname)

        notes_payload.append({
            'deckName': deck_name,
            'modelName': model_name,
            'fields': fields,
            'tags': tags,
            'options': {
                'allowDuplicate': allow_duplicate,
                'duplicateScope': 'deck',
            },
        })

    note_ids = client.add_notes(notes_payload)
    added = [nid for nid in note_ids if nid is not None]
    skipped = len(note_ids) - len(added)
    print(
        f'[SUCCESS] Synced to Anki: {len(added)} added, {skipped} skipped (exact duplicate), '
        f'{len(uploaded_media)} media file(s) uploaded. Batch tag: {auto_batch_tag}'
    )
    return {
        'added_note_ids': added,
        'skipped_count': skipped,
        'media_uploaded': len(uploaded_media),
        'batch_tag': auto_batch_tag,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description='Push Gaokao cards directly to Anki via AnkiConnect')
    parser.add_argument('input_path', help='Path to cards.json or Anki .txt file')
    parser.add_argument('--tts', action='store_true', help='Generate and upload edge-tts MP3 audio')
    parser.add_argument('--tts-subjects', default='英语,语文', help='Subjects for --tts')
    parser.add_argument('--en-voice', default='', help='Optional English edge-tts voice (e.g. en-GB-SoniaNeural)')
    parser.add_argument('--zh-voice', default='', help='Optional Chinese edge-tts voice')
    parser.add_argument(
        '--vocab-examples',
        action='store_true',
        help='Also synthesize English vocab example sentences on card back (disabled by default)',
    )
    parser.add_argument('--media-dir', default='', help='Media base directory (defaults to <input_dir>/media)')
    parser.add_argument('--batch-tag', default='', help='Batch tag added to all pushed notes')
    parser.add_argument('--allow-duplicate', action='store_true', help='Allow exact first-field duplicates')
    parser.add_argument('--skip-validate', action='store_true', help='Skip pre-sync formatting validation')
    parser.add_argument('--url', default=os.environ.get('ANKICONNECT_URL', 'http://127.0.0.1:8765'))
    args = parser.parse_args()

    try:
        sync_cards(
            input_path=args.input_path,
            url=args.url,
            use_tts=args.tts,
            media_dir=args.media_dir,
            tts_subjects=args.tts_subjects,
            batch_tag=args.batch_tag,
            allow_duplicate=args.allow_duplicate,
            skip_validate=args.skip_validate,
            en_voice=args.en_voice,
            zh_voice=args.zh_voice,
            include_vocab_examples=args.vocab_examples,
        )
    except AnkiConnectError as exc:
        print(f'[ERROR] {exc}', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
