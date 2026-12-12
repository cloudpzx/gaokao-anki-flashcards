---
name: english-anki-flashcards
description: Convert photos of handwritten English vocabulary notebooks, phrase lists, grammar cloze errors, reading notes, or English writing/continuation-writing sentences into Anki/AnkiDroid importable flashcards (.apkg with free edge-tts English audio or .txt), and optionally sync or semantically deduplicate Anki decks. Default vocabulary mode is Chinese-to-English phrase cloze with hint placeholders (看汉语+提示词填短语, back-side audio, zero front-side spoilers). Trigger whenever the user uploads an image of English notes/mistakes/vocabulary or asks to make English Anki cards ('制卡', '转anki', '英语卡片', '背单词', '词汇笔记', '短语填空', '语法填空', '作文', '读后续写', '打包apkg', '去重').
---

# English Anki Flashcards

Turn handwritten or printed English study materials (vocabulary/collocation notes, grammar cloze mistakes, reading notes, and writing/continuation-writing sentences) into leak-free Anki / AnkiDroid flashcards (`.apkg` with free `edge-tts` MP3 audio, `.txt`, or AnkiConnect push).

## Core Workflow

### 1. Choose the English Card Pattern

Default to **Pattern A (Phrase Cloze)** for English vocabulary and collocation notes unless the user specifies another mode:

1. **Pattern A — Chinese-to-English Phrase Cloze (`[英语-词汇填空]`, Default for Vocabulary/Phrase Notes)**
   - **Front (`text`)**: Chinese sentence (bolding the target Chinese meaning) + natural Gaokao-level English example sentence with the target word/phrase clozed using a concise hint placeholder: `{{c1::target phrase::提示：核心词根/结构}}`.
   - **Back (`extra`)**: `<small>💡考点：<b>target phrase</b>（中文释义/拼写与搭配提醒）</small>` + full English example sentence TTS audio (`[sound:...]`).
   - **Anti-leak rule**: Never place `💡考点` or `[sound:...]` inside `text` on Pattern A cards—both stay strictly in `extra` so nothing leaks before flipping.
2. **Pattern B — Vocabulary Recognition (`[英语-高频词汇]`, Optional: English -> Chinese)**
   - Use when the user asks for "看英文背中文 / 释义挖空": blue-bold headword + inline front word/phrase audio + `{{c1::中文释义}}` + `【例句助记】` (with target bolded) + `<small>💡例句译文：...</small>`.
3. **Pattern C — Sentence Translation Q&A (`[英语-词汇例句]`, Optional: Basic Front/Back)**
   - Use when the user asks for "正面英文例句、背面中文翻译": `card_type: "basic"`, front has English sentence with blue-bold target + front audio, back has Chinese translation, `extra` has `💡考点`.
4. **Pattern D — English Grammar Cloze Errors (`[英语-语法填空]`)**
   - Reconstruct sentence with `{{c1::正确答案}}` + `{{c1::语法考点}}` (same `c1` index) + exact category tag (`裸填` / `动词` / `冠词` / `其他`); full sentence audio goes strictly in `extra`.
5. **Pattern E — English Writing & Continuation Writing (`[英语-写作]`)**
   - Chinese prompt on front + `{{c1::完整英文句子::核心句型提示}}` + topic tag; full English sentence audio goes strictly in `extra`.

- For complete templates, hint-writing rules, and examples (Patterns A–E), read [references/english-patterns.md](references/english-patterns.md).
- For `cards.json` schema, `.txt` export, TTS audio overrides, `.apkg` packaging, AnkiConnect push, and offline mobile deduplication, read [references/apkg-tts-dedup.md](references/apkg-tts-dedup.md).

### 2. Enforce Card Quality Rules

1. **Full-Page Coverage**: Extract **every** vocabulary item, collocation, red-pen highlight, and bottom example sentence on the uploaded page into the output JSON/APKG—never drop the second half of a long page.
2. **Faithful Yet Accurate English**: Preserve the user's handwritten example sentences verbatim where valid; if a handwritten note contains a spelling or collocation slip (e.g., `expence` -> `expense`, `by it's cover` -> `by its cover`), use standard English in the card answer and gently explain the correction in `extra` (`💡考点`).
3. **Helpful, Non-Leaking Hints**: Inside `{{c1::answer::提示：...}}`, give enough root/structure guidance so the intended collocation is unambiguous (e.g., `提示：cover + 费用 (e-)`, `提示：evolve + 介词`), without revealing the exact answer letters.
4. **Zero Front-Side Leaks**: Whenever the English target is hidden in a cloze (Patterns A, D, E), put both `💡考点` and `[sound:...]` strictly in `extra` (back).
5. **Scene & Exam Tags**: Attach 1–3 specific tags per card (e.g., `短语填空`, `高频短语`, `熟词生义`, `词性转换`, `读后续写`, `写作表达`, `阅读高频`, `心理情绪`, `动作神态`).

### 3. Validate & Build Output

Always validate before packaging:

```bash
python <skill_path>/scripts/validate_cards.py cards.json --strict
```

Build the ready-to-import `.apkg` with embedded free `edge-tts` MP3 audio (use `--tts-optional` on mobile DSH Go so offline runs still succeed cleanly):

```bash
python <skill_path>/scripts/gen_apkg.py cards.json output.apkg --tts-optional
```

- **Mobile (DSH Go + AnkiDroid)**: Deliver `.apkg` in the working directory for one-tap AnkiDroid import (do not call `127.0.0.1:8765`).
- **Desktop Anki with AnkiConnect**: Optionally push directly via:
  ```bash
  python <skill_path>/scripts/ankiconnect_sync.py cards.json --tts --batch-tag import::YYMMDD
  ```

### 4. Optional Semantic Deduplication

Before importing or to clean an existing English deck without losing `reps > 0` review history, follow [references/apkg-tts-dedup.md](references/apkg-tts-dedup.md):
- **Desktop**: `dedup_ankiconnect.py scan --deck 英语 -o dedup_candidates.json` -> Agent review -> `apply dedup_decisions.json`
- **Mobile Offline**: `dedup_ankiconnect.py scan --cards-file cards.json --ref-file exported.txt -o dedup_candidates.json` -> Agent review -> `filter cards.json dedup_decisions.json -o clean_cards.json`

## Critical Gotchas

- **Never escape HTML tags**: Write raw `<br>`, `<b>`, `<font color="#0066cc">`, `<small>`, never `&lt;b&gt;` or `&lt;br&gt;`.
- **Never put `{{c1::...}}` inside `<small>💡...</small>`**: Hints/explanations must never contain cloze syntax.
- **No front-side `💡考点` or `[sound:...]` on Pattern A / D / E**: Keep them in `extra` so AnkiDroid/Anki does not spoil the blank before flipping.
- **Spaces in tags**: Never include spaces inside a single tag string (Anki splits tags on whitespace).
