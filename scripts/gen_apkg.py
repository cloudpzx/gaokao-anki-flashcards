"""
Generate Anki .apkg files with embedded images for Gaokao flashcards.

Usage: python gen_apkg.py <cards.json> <output.apkg>

cards.json format:
[
  {
    "text": "[化学-蒸馏] <img src=\"card_01.jpg\"><br>碎瓷片作用 {{c1::防暴沸}}",
    "extra": "",
    "tags": ["化学实验"],
    "deck": "高考::化学",
    "media": ["media/card_01.jpg"]
  }
]

The script reads the JSON, groups cards by deck, creates a genanki Package
with all media files bundled in, and writes a single .apkg that can be
double-clicked to import into Anki — no manual media copying needed.
"""

import sys
import json
import os
import genanki

# Fixed model ID — must stay constant so Anki recognises updates to existing cards.
CLOZE_MODEL = genanki.Model(
    1607392320,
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
    css=(
        '.card {'
        '  font-family: "Microsoft YaHei", arial, sans-serif;'
        '  font-size: 18px;'
        '  color: #333;'
        '  background: #fff;'
        '  text-align: left;'
        '  padding: 12px;'
        '}'
        ' img {'
        '  max-width: 100%;'
        '  height: auto;'
        '  margin: 8px 0;'
        '  display: block;'
        '}'
        ' .cloze { font-weight: bold; color: #0066cc; }'
    )
)


def build_apkg(cards_json_path, output_path):
    """Read cards JSON and produce an .apkg file."""
    with open(cards_json_path, encoding='utf-8-sig') as f:
        cards = json.load(f)

    if not cards:
        print("Error: cards.json is empty.")
        sys.exit(1)

    # Group cards by deck name
    decks = {}
    all_media = []

    for card in cards:
        deck_name = card.get('deck', '高考::其他')
        if deck_name not in decks:
            # Deterministic deck ID from name
            deck_id = abs(hash(deck_name)) % (2**31)
            decks[deck_name] = genanki.Deck(deck_id, deck_name)

        note = genanki.Note(
            model=CLOZE_MODEL,
            fields=[card['text'], card.get('extra', '')],
            tags=card.get('tags', []),
        )
        decks[deck_name].add_note(note)

        # Collect media file paths
        for media_path in card.get('media', []):
            if os.path.isfile(media_path):
                all_media.append(media_path)
            else:
                print(f"Warning: media file not found: {media_path}")

    # Build package
    pkg = genanki.Package(list(decks.values()))
    pkg.media_files = list(set(all_media))
    pkg.write_to_file(output_path)

    print(f"[SUCCESS] Generated: {output_path}")
    print(f"   Cards: {len(cards)}")
    print(f"   Decks: {', '.join(decks.keys())}")
    print(f"   Media files: {len(pkg.media_files)}")


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print(f"Usage: python {sys.argv[0]} <cards.json> <output.apkg>")
        sys.exit(1)
    build_apkg(sys.argv[1], sys.argv[2])
