# Image-Based Cards, TTS Audio, and `.apkg` Packaging

Use `cards.json` -> `scripts/gen_apkg.py` whenever cards include cropped diagrams, TTS audio, Basic Q&A cards, or when the user prefers one-click `.apkg` import on Anki / AnkiDroid.

---

## Pattern 6: Image-Based Knowledge Cards (带图片知识点卡)

### Leak-Free Cropping Principles (严禁正面截图泄题)
1. **Clean Diagram First**: Whenever possible, crop **only the clean diagram / blank apparatus** without any red-pen answers, `×`/`√` marks, or handwritten corrections, and convert all question text and corrections into structured `{{c1::...}}` text clozes.
2. **Dual-Image Masking (`crop_helper.py`)**: When the cropped region **must** include surrounding text, labels, or red-pen markings that would reveal the answer on the card front:
   - Run `scripts/crop_helper.py crop` with `--auto-mask-red` (auto-detects and covers red-ink handwriting) and/or `--mask x1,y1,x2,y2` (masks black-ink answers or printed labels).
   - Put the **masked question image** (`card_NN_q.jpg`) in `"text"` (front), and put the **unmasked original image** (`<img src="card_NN_a.jpg">`) in `"extra"` (back, visible only after flipping!).
   ```bash
   python <skill_path>/scripts/crop_helper.py crop photo.jpg --bbox 0.05,0.10,0.48,0.45 --out media/card_01 --auto-mask-red
   ```
3. **Cognitive Load**: Keep each card focused on 1–3 high-value blanks (`{{c1::...}}`). If a single diagram tests > 3 independent sub-questions, split into separate cards referencing the same image file (the image is deduplicated inside `.apkg`).

### `cards.json` Schema

```json
[
  {
    "card_type": "cloze",
    "text": "[化学-蒸馏实验] <img src=\"card_01_q.jpg\"><br><br><b>【填空】</b>碎瓷片的作用是 {{c1::防暴沸}}；温度计水银球位于 {{c1::支管口处}}。<br><small>💡提示：冷凝水下进上出</small>",
    "extra": "原图核对：<img src=\"card_01_a.jpg\"><br>蒸馏利用互溶液体沸点差异分离。",
    "tags": ["化学实验", "蒸馏"],
    "deck": "高考::化学::物质性质与实验",
    "media": ["media/card_01_q.jpg", "media/card_01_a.jpg"]
  },
  {
    "card_type": "basic",
    "front": "[英语-写作] 随着科技的飞速发展，我们的生活发生了巨大的变化。",
    "back": "With the rapid development of technology, our life has undergone tremendous changes.",
    "extra": "with + 名词短语作伴随状语",
    "tags": ["科技创新"],
    "deck": "高考::英语::写作"
  }
]
```

---

## TTS Audio Embedding (`edge-tts`, Free & Zero API Key)

- **When to enable**: Pass `--tts` (or `--tts-optional`) to `gen_apkg.py` or `--tts` to `ankiconnect_sync.py`, or run `scripts/tts_helper.py` beforehand. **Enabled by default for Pattern 9 English Vocabulary/Phrase cards** unless user asks for text-only output.
- **Anti-leak & placement rules** (handled automatically by `tts_helper.py`):
  - `[英语-高频词汇]`: Synthesizes **only the target English word/phrase** and places `[sound:...]` inline on **front** right after `<font color="#0066cc"><b>...</b></font>` (or moves to `extra` if the English term itself is clozed). **Example sentences (`【例句助记】`) are NOT synthesized by default** (pass `--vocab-examples` only if explicitly requested).
  - `[英语-写作]` & `[英语-语法填空]`: Reconstructed complete English audio goes strictly to **back (`extra`)** so Anki autoplay never leaks the answer before flipping.
  - `[语文-文言文]`: Original classical sentence goes on **front**; `[语文-默写]` goes strictly to **back (`extra`)**.
- **Caching**: Audio files are cached in `media/tts_cache/tts_<sha1>.mp3` by voice + text hash.
- **Per-card override fields** (optional in `cards.json`):
  - `"tts": false` — skip TTS for this card
  - `"tts_text"`, `"tts_lang"` (`"en"`|`zh"`), `"tts_position"` (`"front"`|`back"`|`none"`), `"tts_examples": true`

---

## Packaging Commands

```bash
# 1. Validate before packaging
python <skill_path>/scripts/validate_cards.py cards.json --strict

# 2. Build .apkg (use --tts-optional on mobile DSH Go so offline runs still succeed)
python <skill_path>/scripts/gen_apkg.py cards.json output.apkg --tts-optional

# 3. Also accepts 3-column .txt directly to compile into .apkg + TTS!
python <skill_path>/scripts/gen_apkg.py notes.txt output.apkg --tts
```

`gen_apkg.py` uses deterministic `deck_id` (`crc32`), deterministic note `guid`, Android/iOS/Windows CJK font stack, and dark-mode (`.nightMode` & `.night_mode`) CSS for AnkiDroid.
