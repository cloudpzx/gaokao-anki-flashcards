---
name: gaokao-anki-flashcards
description: Convert photos of handwritten high school notes, black-and-red pen notebooks, textbook pages, classical Chinese vocabulary/translation lists, exam mistakes, experiment apparatus diagrams, English grammar cloze error logs, English vocabulary lists, or English writing notes into AnkiDroid/Anki importable flashcard files (.txt or .apkg with optional TTS audio), and sync or semantically deduplicate Anki decks via AnkiConnect. Trigger whenever the user uploads an image of handwritten notes or study materials (even with an empty message or brief prompt like '制卡', '转anki', '识别', '错题', '作文', '词汇'), asks to generate .apkg with audio, or asks to clean/deduplicate Anki cards via AnkiConnect.
---

# Gaokao Anki Flashcards

Extract handwritten high school notes, mistakes, and diagrams into Anki-ready flashcards (`.txt`, `.apkg` with embedded images & `edge-tts` MP3 audio, or direct AnkiConnect push) across Gaokao subjects, and run zero-API semantic deduplication while protecting existing review progress.

## Summary

Classify uploaded study materials into the appropriate Gaokao card pattern, preserve original stem wording verbatim, enforce concise cloze deletions and outside-cloze `💡提示` hints, validate MathJax/HTML safety, optionally embed `edge-tts` pronunciation audio and bundle into `.apkg`, or push/deduplicate directly against Desktop Anki via AnkiConnect without losing `reps > 0` study history.

## When to Use

- User uploads photos of handwritten notes, dual-color notes, classical Chinese lists, textbook pages, exam mistakes, experiment diagrams, English grammar errors, English vocabulary, or English writing notes (with or without brief triggers like `"制卡"`, `"Anki"`, `"识别"`, `"错题"`, `"作文"`, `"词汇"`).
- User asks to convert cards into `.apkg` with embedded images or English/Chinese TTS audio (`--tts`).
- User asks to push cards directly to Desktop Anki or deduplicate semantic duplicates in Anki via AnkiConnect (`去重`, `清理重复卡片`, `AnkiConnect`).

## Core Workflow

### 1. Identify Note Pattern & Route to Reference

Classify each note into one of the supported patterns before generating cards:

1. **Q&A Notes** (Black question + Red answer) -> Cloze core keywords
2. **True/False Correction Notes** (Statement + `×` + correction) -> Cloze `×，核心纠错词`
3. **Declarative Cloze Notes** (Underlined black text + red answer) -> Cloze underlined keyword
4. **Classical Chinese** (文言文字词释义与句子翻译) -> Blue highlight `<font color="#0066cc"><b>...</b></font>` + dual `{{c1::...}}`
5. **Pure Black / Textbook Fallback** -> Cloze shortest key term or threshold condition
6. **Image-Based Cards** (实验装置图/示意图) -> Leak-free crop (`crop_helper.py` with `--auto-mask-red`/`--mask`) + `cards.json` + `.apkg`
7. **English Grammar Cloze Errors** (语法填空错题) -> `{{c1::答案}}` + `{{c1::考点}}` + tag (`裸填`/`动词`/`冠词`/`其他`)
8. **English Writing Notes** (作文中英好句) -> Topic tag + Chinese prompt + `{{c1::英文整句}}` (or `Basic` card)
9. **English High-Frequency Vocabulary** (高频词汇/短语) -> Blue word + inline front word/phrase audio (no example audio) + `{{c1::中文释义}}` + example sentence with `<b>target</b>` bolded + `💡例句译文` + scene/function tags (`高频短语`/`读后续写`/`动作神态`/`心理情绪`/`熟词生义` etc.)
10. **Science Mistake Attribution & Scenario Dictation** (理科错题归因 / 语文情景默写)

- For text-based pattern templates & examples (Patterns 1–5, 7–10), read [references/patterns-text-subjects.md](references/patterns-text-subjects.md).
- For image cropping, `cards.json` schema, TTS audio, and `.apkg` packaging (Pattern 6 & `--tts`), read [references/patterns-diagrams-apkg.md](references/patterns-diagrams-apkg.md).
- For deck names, `.txt` headers, and MathJax/Cloze rules, read [references/anki-format-spec.md](references/anki-format-spec.md).

### 2. Enforce Core Card Quality Rules

1. **Zero-Paraphrase Stems**: Keep handwritten black-pen wording verbatim; keep answers concise.
2. **Same-`c1` vs Atomic Splitting**:
   - Keep `{{c1::...}}` on the same index when multiple blanks would leak each other (e.g., classical Chinese word + translation, grammar answer + rule).
   - Split independent sub-questions (> 3 unrelated blanks) into separate atomic cards so review load stays manageable.
3. **Hints Outside Cloze**: Always place `<br><small>💡提示：...</small>` **outside** `{{c1::...}}` and never put `{{c1::...}}` inside `💡提示`.
4. **Full-Page Coverage**: When a single image contains > 15 notes (e.g. 2-column vocabulary or classical Chinese sheets), write **all** extracted cards to the output `.txt`/`.json`/`.apkg` file (do not drop the second half), and show a concise summary/preview in chat.

### 3. Validate & Deliver Output

Always run validation before finalizing output:

```bash
python <skill_path>/scripts/validate_cards.py <output.txt|cards.json> --strict
```

Choose the delivery mode matching the request and environment:
- **Pure-Text Cards (`.txt`)**: Write UTF-8 without BOM using raw HTML tags (no `&lt;`/`&gt;`). *(For **Pattern 9 English Vocabulary/Phrases**, always also build the `.apkg` with `--tts-optional` or push with `--tts` by default so word/phrase pronunciation audio is included—unless the user explicitly asks for text-only output without audio.)*
- **Packaged `.apkg` (English Vocabulary Audio by Default, Images, Audio `--tts`, or Mobile One-Tap AnkiDroid Import)**:
  ```bash
  python <skill_path>/scripts/gen_apkg.py <cards.json|cards.txt> <output.apkg> --tts-optional
  ```
  `--tts` / `--tts-optional` uses free `edge-tts` with content-hash caching (`<input_dir>/media/tts_cache/`). For `[英语-高频词汇]`, it synthesizes **only the target word/phrase** inline right after `<font color="#0066cc"><b>...</b></font>` on the card front (**do not** synthesize `【例句助记】` example sentences); for answer-revealing cards (`[英语-写作]`, `[英语-语法填空]`, `[语文-默写]`), audio goes strictly on the back (`Extra`) so answers never leak. `--tts-optional` falls back cleanly to a non-audio `.apkg` if offline on mobile.
- **Direct Push via AnkiConnect** (Desktop only, when Anki is running on `127.0.0.1:8765`):
  ```bash
  python <skill_path>/scripts/ankiconnect_sync.py <cards.json|cards.txt> [--tts] [--batch-tag import::YYMMDD]
  ```
  On mobile (**DSH Go + AnkiDroid**), do not attempt `127.0.0.1:8765`; deliver `.apkg` (or `.txt`) directly in the working directory for one-tap AnkiDroid import.

### 4. Semantic Deduplication (AnkiConnect Desktop or Offline Mobile `--ref-file`)

When the user asks to deduplicate cards, follow [references/ankiconnect-dedup.md](references/ankiconnect-dedup.md):
1. **Scan**:
   - Desktop (AnkiConnect): `python <skill_path>/scripts/dedup_ankiconnect.py scan --deck 高考 -o dedup_candidates.json`
   - Mobile / Offline (DSH Go + AnkiDroid export `.txt`/`.json`): `python <skill_path>/scripts/dedup_ankiconnect.py scan --cards-file cards.json --ref-file exported.txt -o dedup_candidates.json`
2. **Agent Review**: Inspect `dedup_candidates.json`, eliminate Gaokao look-alike false positives (e.g. `有丝分裂` vs `减数分裂`, `少量` vs `过量`), and write `dedup_decisions.json`.
3. **Apply / Filter**:
   - Desktop: `python <skill_path>/scripts/dedup_ankiconnect.py apply dedup_decisions.json --report dedup_report.md` (suspends & tags `auto_dup` ONLY on `reps == 0` new cards; `reps > 0` cards are strictly protected).
   - Mobile pre-import: `python <skill_path>/scripts/dedup_ankiconnect.py filter cards.json dedup_decisions.json -o clean_cards.json` before packaging `.apkg`.

## Critical Gotchas

- **Chemistry Formulas & Equations (HTML `<sub>`/`<sup>` Only — Never Plain Text, Never `\ce{...}`)**: Always format chemical formulas, ions, charges, and reaction equations using raw HTML `<sub>`/`<sup>` and standard Unicode reaction symbols (`→`, `⇌`, `↑`, `↓`, `·`, `&lt;`, `&gt;`), e.g. `CO<sub>2</sub>`, `SO<sub>4</sub><sup>2-</sup>`, `O<sub>2</sub><sup>2-</sup>`, `2Al + 2OH<sup>-</sup> + 6H<sub>2</sub>O → {{c1::2[Al(OH)<sub>4</sub>]<sup>-</sup> + 3H<sub>2</sub>↑}}`.
  - **NEVER** leave plain ASCII formulas (`H2O`, `S2O3^2-`, `Cr2O72-`, `2e-`, `v_H2`), otherwise subscripts/superscripts won't render.
  - **NEVER** use `\ce{...}` (`mhchem`) or `&lt;=&gt;` — `mhchem`/MathJax fails to render equations on AnkiDroid/offline WebViews, collides with `{{c1::...}}` clozes, and misparses ions like `CO32-`/`O22-`. `validate_cards.py` and `ankiconnect_sync.py` both reject plain-text formulas and `\ce{...}`.
- **MathJax & Cloze Collision**: When using MathJax `\(...\)` or `$$...$$` for pure math expressions, never put `{{c1::...}}` inside `\(...\)` or `$$...$$`. If a cloze ends with `}`, add a trailing space before `}}` (or wrap in `\( ... \)`).
- **HTML Escaping**: Never escape `<br>`, `<b>`, `<font>`, `<small>`, `<sub>`, `<sup>` into `&lt;` / `&gt;` (use `&lt;` / `&gt;` only for math comparison operators `<` and `>`).
- **TTS & Image Answer Leaking**: Never leave red-pen answers, `×`/`√` marks, or answer labels exposed on the front image (`text`)—use `scripts/crop_helper.py` (`--auto-mask-red` / `--mask`) to put masked `*_q.jpg` on front and unmasked `*_a.jpg` in `Extra`. Similarly, never put answer-revealing English/dictation `[sound:...]` on the front of Cloze cards.
- **Classical Chinese Dedup Scope**: Different classical Chinese sentences testing the same word or grammar point (e.g. two distinct sentences both testing `宾语前置` or `名词作动词`) are **NOT duplicates**—only match on the same original classical sentence.
- **Progress Protection in Dedup**: Never delete or suspend cards with `reps > 0`. Always use `dedup_ankiconnect.py` (`suspend` + `tag:auto_dup`) for reversible isolation.
