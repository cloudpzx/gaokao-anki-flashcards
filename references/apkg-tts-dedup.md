# Packaging (`.apkg`), TTS Audio, AnkiConnect & Semantic Dedup

## 1. `cards.json` Schema

```json
[
  {
    "card_type": "cloze",
    "text": "[英语-词汇填空] 透过晨雾，可以看到<b>在远处</b>有一丝微弱的亮光。<br><br>A faint light could be seen {{c1::in the distance::提示：distance 介词短语}} through the morning mist.",
    "extra": "<small>💡考点：<b>in the distance</b>（在远处）</small>",
    "deck": "英语::词汇",
    "tags": ["手写词汇", "短语填空", "高频短语"],
    "tts_text": "A faint light could be seen in the distance through the morning mist.",
    "tts_lang": "en",
    "tts_position": "back"
  }
]
```

Optional per-card TTS override fields:
- `"tts": false` — skip TTS for this card
- `"tts_text"` — exact text to synthesize (e.g. spell out `3km` as `3 kilometers` for smoother audio)
- `"tts_lang"` — `"en"` (default for English cards)
- `"tts_position"` — `"front"` | `"back"` | `"none"`
- `"tts_examples": true` — opt in to synthesizing `【例句助记】` on Pattern B cards

---

## 2. Automatic TTS Audio Rules (`scripts/tts_helper.py`)

Uses free `edge-tts` (default voice `en-US-AriaNeural`, zero API key) with content-hash caching in `media/tts_cache/tts_<sha1>.mp3`.

- **`[英语-词汇填空]` (Pattern A)**: Reconstructs the complete English sentence (strips the Chinese line before `<br><br>`, expands `{{c1::answer::hint}}` -> `answer`) and places `[sound:...]` strictly on **back (`extra`)**.
- **`[英语-高频词汇]` (Pattern B)**: Synthesizes only the blue-highlighted English word/phrase and places `[sound:...]` inline on **front** (moves to `extra` if the English term itself is clozed).
- **`[英语-词汇例句]` (Pattern C, Basic)**: Synthesizes the English sentence on **front** (via `tts_text` + `"tts_position": "front"`).
- **`[英语-语法填空]` (Pattern D) & `[英语-写作]` (Pattern E)**: Reconstructed complete English sentence goes strictly on **back (`extra`)**.

---

## 3. Validation & `.apkg` Packaging Commands

```bash
# 1. Strict format & anti-leak validation
python <skill_path>/scripts/validate_cards.py cards.json --strict

# 2. Package .apkg with free edge-tts MP3 audio (use --tts-optional on mobile DSH Go)
python <skill_path>/scripts/gen_apkg.py cards.json output.apkg --tts-optional

# Optional: switch to British voice
python <skill_path>/scripts/gen_apkg.py cards.json output.apkg --tts --en-voice en-GB-SoniaNeural
```

`gen_apkg.py` creates deterministic deck IDs & note GUIDs, embeds all MP3 files, and bundles mobile-friendly light + dark mode (`.nightMode` / `.night_mode`) CSS for AnkiDroid & Desktop Anki.

---

## 4. Pure-Text `.txt` Export (Optional, Without Audio/Extra)

When pure text without audio is requested, write UTF-8 without BOM using raw HTML tags:

```txt
#separator:tab
#html:true
#notetype:填空题
#deck column:2
#tags column:3
```

Note: `.txt` 3-column import maps only to `Text`, `Deck`, and `Tags` (no `Extra` field). For Pattern A (`[英语-词汇填空]`), always prefer `.apkg` so `💡考点` and `[sound:...]` stay hidden on the back (`Extra`).

---

## 5. Desktop AnkiConnect Sync & Offline Mobile Deduplication

- **Desktop Push** (requires Anki Desktop + AnkiConnect `2055492159` at `127.0.0.1:8765`):
  ```bash
  python <skill_path>/scripts/ankiconnect_sync.py cards.json --tts --batch-tag import::261212
  ```
- **Desktop Semantic Dedup** (protects all `reps > 0` studied cards; only suspends & tags `auto_dup` on unreviewed duplicates):
  ```bash
  python <skill_path>/scripts/dedup_ankiconnect.py scan --deck 英语 -o dedup_candidates.json
  # After Agent reviews pairs -> dedup_decisions.json:
  python <skill_path>/scripts/dedup_ankiconnect.py apply dedup_decisions.json --report dedup_report.md --open-browser
  ```
- **Mobile Offline Pre-Import Dedup** (DSH Go + AnkiDroid `.txt` export, zero network):
  ```bash
  python <skill_path>/scripts/dedup_ankiconnect.py scan --cards-file cards.json --ref-file ankidroid_export.txt -o dedup_candidates.json
  python <skill_path>/scripts/dedup_ankiconnect.py filter cards.json dedup_decisions.json -o clean_cards.json
  python <skill_path>/scripts/gen_apkg.py clean_cards.json output.apkg --tts-optional
  ```
