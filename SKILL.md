---
name: gaokao-anki-flashcards
description: Convert photos of handwritten high school notes, black-and-red pen notebooks, textbook pages, classical Chinese vocabulary/translation lists, exam mistakes, experiment apparatus diagrams, English grammar cloze error logs, or English writing notes into AnkiDroid/Anki importable flashcard files (.txt or .apkg). Trigger whenever the user uploads an image of handwritten notes, study materials, textbook excerpts, grammar exercise errors, or writing practice (even with an empty text message or brief prompt like '制卡', '转anki', '识别', '错题', '作文') and wants Anki flashcards or follows the Gaokao note extraction workflow.
---

# Gaokao Anki Flashcards

Extract handwritten notes (dual-color notes, single-color lists, classical Chinese vocabulary, textbook pages, exam mistakes, experiment apparatus diagrams, English grammar cloze errors, English writing notes) and convert them directly into AnkiDroid/Anki importable `.txt` cloze flashcard files or `.apkg` packages (for image-based cards) across all six Gaokao subjects.

## Summary

Automatically identify visual note structures from uploaded images, enforce strict zero-paraphrase fidelity on stems, keep cloze answers concise for fast review (allowing multiple cloze deletions per card using the same c1 index), format classical Chinese notes with colored keywords and dual-cloze sentence translations, generate `.apkg` packages with embedded images for diagram-based cards, classify English grammar cloze errors into four categories (裸填/动词/冠词/其他), organize English writing notes by topic with full-sentence English cloze, place supplementary hints outside the cloze so they remain visible on the card face, map notes to hierarchical Gaokao Anki decks, and output a brief verification note followed by a clean, unescaped file.

## When to Use

- The user uploads a photo of handwritten notes (dual-color notes, classical Chinese vocabulary notes, formula sheets) or textbook/workbook pages for Anki card creation
- The user sends an image with no text or a short trigger (such as "制卡", "Anki", "识别", "错题", "作文") in a flashcard generation context
- The user asks to extract high school (Gaokao) mistakes or knowledge points into Anki cloze format
- The user uploads photos containing experiment apparatus diagrams, circuit diagrams, or labeled structural illustrations for image-based flashcards
- The user uploads English grammar cloze exercise error photos (语法填空错题)
- The user uploads English writing/essay notes with Chinese-English expressions

## Steps

### 1. Identify Visual Note Structure and Convert

Classify each numbered or distinct note in the uploaded image into one of eight patterns:

1. **Q&A Notes (Black pen question + Red pen answer, or Black pen question ending with `?` and left blank)**
   - **Visual traits**: No inline underlines; ends with a question mark or has a clear question-and-answer separation.
   - **Action**: Preserve the black pen question verbatim as the stem. Wrap the red pen answer in `{{c1::...}}`, keeping the answer as short and punchy as possible (core keywords/short phrases only, stripping redundant subject repetition from the question).
   - **Template**: `[学科-模块考点] 黑笔原问题？<br><b>【答案】</b> {{c1::精简核心答案}}`
   - **Example**: `[生物-细胞呼吸] M基因缺失导致细胞质基质丙酮酸含量显著上升，M蛋白的作用是？<br><b>【答案】</b> {{c1::转运丙酮酸进线粒体}}`

2. **True/False Correction Notes (Black pen statement + Red `×` and red correction)**
   - **Visual traits**: A statement followed by a red `×` (or `√`) and a short red correction phrase.
   - **Action**: Treat as a judgment/correction Q&A card. Keep the black statement as the stem, and put `×，精简纠错核心词` inside `{{c1::...}}` (or put the specific reason in `<br><small>💡提示：...</small>` outside `{{c1::...}}` if you want only the core keyword clozed).
   - **Template**: `[学科-模块考点] 黑笔原命题？（判断并纠错）<br><b>【答案】</b> {{c1::×，核心纠错词}}`
   - **Example**: `[生物-有丝分裂] 某二倍体植物（\( 2N=24 \)）在有丝分裂前期 DNA 数为 48？<br><b>【答案】</b> {{c1::×，应为核DNA数为48}}`

3. **Declarative Cloze Notes (Black pen sentence with underline + Red pen keyword on/above the underline)**
   - **Visual traits**: A declarative statement containing black hand-drawn underlines with red handwritten keywords written on or adjacent to the lines (or empty underlines).
   - **Action**: Keep the black pen surrounding sentence verbatim and convert only the core red keyword on the underline into `{{c1::红笔核心词}}`.
   - **Template**: `[学科-模块考点] 黑笔语境前缀 {{c1::横线上的红笔词}} 黑笔语境后缀。`
   - **Example**: `[化学-卤化银] \( \ce{AgF} \) {{c1::易溶}}于水。<br><small>💡提示：\( \ce{AgCl} \)、\( \ce{AgBr} \)、\( \ce{AgI} \) 均难溶且有感光性</small>`

4. **Classical Chinese Notes (文言文字词释义与句子翻译)**
   - **Visual traits**: High school Chinese classical notes containing word definitions (`字词：释义`) accompanied by original text sentences and vernacular translations (`原句：译文`), or isolated vocabulary entries lacking sentences or translations.
   - **Action**:
     - **Context Sentence & Color Highlighting**: Present the original text sentence with the target word highlighted using `<font color="#0066cc"><b>目标字</b></font>`.
     - **Missing Sentence or Translation Supplement**: If a note entry lacks an original sentence or vernacular translation, look up or supplement a concise, canonical Gaokao/textbook context sentence and standard vernacular translation, keeping keywords highly precise.
     - **Dual Cloze Structure**: Cloze out both the keyword definition and the full sentence translation. Default to using `{{c1::...}}` for both fields so that they test simultaneously without leaking the definition during review:
       `[语文-文言文] 原文例句（重点字用 <font color="#0066cc"><b>字</b></font> 高亮）<br><br><b>【重点字】</b>重点词：{{c1::核心义项/活用/通假}}<br><b>【全句译文】</b>{{c1::规范现代汉语翻译}}`
     - **Multi-Word Sentences**: If one sentence contains multiple target words, list them all under `<b>【重点字】</b>` separated by semicolons within `{{c1::...}}`.

5. **Pure Black Text / Printed Textbook Fallback**
   - **Visual traits**: Only black handwriting or printed text without underlines or red ink.
   - **Action**: Cloze out only the shortest, highest-value key term, threshold condition (e.g., "适宜温度", "过量/少量"), or causal endpoint (2 to 8 characters ideally).

6. **Image-Based Knowledge Cards (带图片的知识点填空卡)**
   - **Visual traits**: The image contains diagrams, apparatus setups, structural illustrations, circuit diagrams, cell structure charts, or any visual knowledge point with labeled components or annotations.
   - **Image sources & Cropping Principles**:
     - Either (a) a diagram embedded within a larger notebook/exam photo that needs to be cropped out, or (b) a standalone image file provided by the user.
     - **Full Context Cropping (包含题干与手写笔记)**: When cropping multi-grid tables or exercise diagrams (like experimental apparatus judgment tables), **crop the complete cell region together**: include the apparatus illustration, the accompanying question/sub-question description text below/beside it, and the handwritten red-pen notes/corrections. Having the full visual context directly on the card makes review significantly more intuitive.
   - **Action**:
     1. Extract/crop the complete cell/diagram block from the uploaded photo. Save as `full_cell_NN.jpg` (or `card_NN_简短描述.jpg`) in a `media/` subfolder of the working directory.
     2. Build a fill-in-the-blank card with `<img src="文件名.jpg">` followed by targeted `{{c1::...}}` cloze deletions testing the core judgment, error identification, chemical equations, and key operating mechanisms.
     3. Generate a `.apkg` file using `scripts/gen_apkg.py` (located at `.agent/skills/gaokao-anki-flashcards/scripts/gen_apkg.py`) so the image is bundled directly into the Anki package — no manual media copying needed.
   - **Template**: `[学科-模块考点] <img src="card_01_描述.jpg"><br><br><b>【填空】</b>知识点A是 {{c1::答案A}}；知识点B是 {{c1::答案B}}；知识点C是 {{c1::答案C}}。`
   - **Example**: `[化学-蒸馏实验] <img src="card_01_蒸馏装置.jpg"><br><br><b>【填空】</b>蒸馏烧瓶中碎瓷片的作用是 {{c1::防暴沸}}；温度计水银球应位于 {{c1::支管口处}}；冷凝水应 {{c1::下进上出}}。`
   - **Output**: `.apkg` file (not `.txt`). Construct a JSON array of card objects, save as `cards.json`, then run `python <skill_path>/scripts/gen_apkg.py cards.json output.apkg`. Always remind the user to double-click the `.apkg` file to import into Anki.

7. **English Grammar Cloze Error Cards (英语语法填空错题卡)**
   - **Visual traits**: English sentences with blanks, underlines, or parenthesized hint words (e.g., `(write)`, `(they)`), typically from grammar cloze exercises in Gaokao English practice papers. May include handwritten corrections, red marks, or printed answer keys.
   - **Action**:
     1. Reconstruct the original sentence with the blank.
     2. Fill in the correct answer using `{{c1::正确答案}}`.
     3. Identify the grammar point being tested and add it as a second cloze `{{c1::语法考点}}` — using the same c1 index so both are hidden on the same card.
     4. Auto-classify into one of four categories based on the question type, written to the Tags column.
   - **Four categories**:
     - **裸填** (Tag: `裸填`): No hint word given; fill based on context (conjunctions, pronouns, prepositions, adverbs).
     - **动词** (Tag: `动词`): Hint word is a verb; tests tense, voice, non-finite forms, subject-verb agreement.
     - **冠词** (Tag: `冠词`): Requires a/an/the.
     - **其他** (Tag: `其他`): Hint word is noun (singular/plural), adjective/adverb (conversion, comparative), pronoun, etc.
   - **Template**: `[英语-语法填空] 原题句子（空格处用 {{c1::正确答案}} 替换）<br><br><b>【语法考点】</b>{{c1::简短语法术语}}`
   - **Examples**:
     - 裸填: `[英语-语法填空] The reason {{c1::why}} he was late was that he missed the bus.<br><br><b>【语法考点】</b>{{c1::定语从句-关系副词why（先行词reason）}}`
     - 动词: `[英语-语法填空] The book {{c1::written}} (write) by Lu Xun is very popular.<br><br><b>【语法考点】</b>{{c1::非谓语-过去分词作后置定语（被动）}}`
     - 冠词: `[英语-语法填空] He is {{c1::an}} honest boy and everyone likes him.<br><br><b>【语法考点】</b>{{c1::不定冠词an用于元音音素开头词前}}`
     - 其他: `[英语-语法填空] With the {{c1::development}} (develop) of technology, our life has changed a lot.<br><br><b>【语法考点】</b>{{c1::词性转换 动词→名词}}`
   - **Deck**: `高考::英语::语法填空`

8. **English Writing Notes Cards (英语作文笔记卡)**
   - **Visual traits**: Handwritten notes containing Chinese-English bilingual sentences, topic-organized writing expressions, essay templates, or good sentence collections for Gaokao English writing. Format may be irregular — auto-identify and classify.
   - **Action**:
     1. Extract each Chinese-English pair from the notes.
     2. If only English is present, supply a concise accurate Chinese translation.
     3. If only Chinese is present, preserve the Chinese and flag for user to provide the English.
     4. Display Chinese on the card face; cloze out the **entire English sentence** using `{{c1::...}}`.
     5. Auto-classify into a topic category for the Tags column.
   - **Topic categories** (written to Tags column):
     - `传统文化`: 节日、习俗、文化遗产、中国元素
     - `科技创新`: 人工智能、互联网、新能源
     - `环境保护`: 低碳、垃圾分类、生态
     - `校园生活`: 学习方法、课外活动、师生关系
     - `社会热点`: 志愿服务、公共道德、城市发展
     - `人物品质`: 坚持、勇气、合作、感恩
     - `健康运动`: 体育锻炼、饮食、心理健康
     - `邀请建议`: 邀请信、建议信常用句式
     - `通用表达`: 开头结尾套句、过渡词、万能句型
     - If the user's notes already have topic labels, use those instead.
   - **Template**: `[英语-写作] 中文含义<br><br><b>【英文表达】</b>{{c1::完整英文句子}}`
   - **Examples**:
     - `[英语-写作] 随着科技的飞速发展，我们的生活发生了巨大的变化。<br><br><b>【英文表达】</b>{{c1::With the rapid development of technology, our life has undergone tremendous changes.}}`
     - `[英语-写作] 我写信是想邀请你参加我们学校下周举办的中国传统文化节。<br><br><b>【英文表达】</b>{{c1::I am writing to invite you to the Chinese Traditional Culture Festival to be held in our school next week.}}`
   - **Deck**: `高考::英语::写作`

### 2. Enforce Concise Answers and Outside-Cloze Hints

1. **Concise Answers, Multiple Cloze Allowed**:
   - Keep each `{{c1::...}}` answer as concise as possible — core keywords or short phrases.
   - A single card may have **multiple cloze deletions** (`{{c1::A}}...{{c1::B}}...{{c1::C}}`) when covering multiple knowledge points. All cloze deletions on the same card use the same `c1` index so they appear on **one card** and are tested simultaneously.
   - No hard character cap — prioritize natural knowledge-point boundaries over arbitrary length limits. The conciseness principle still applies: don't cloze entire paragraphs when a few key terms will do.
   - Strip repeated question stems from the answer.
2. **Hints Outside the Cloze (`💡提示` 不在答案里)**:
   - Place supplementary hints, comparative notes, or mnemonic clarifications **outside** `{{c1::...}}` at the end using `<br><small>💡提示：...</small>`. Never put `💡提示` inside `{{c1::...}}`.
3. **Zero-Paraphrase on Stems & Multi-Cloze Splitting**:
   - Retain 100% of the original sentence structure and wording from the handwritten black text.

### 3. Map to Hierarchical Gaokao Decks

Assign each card to its subject deck in Column 2 and prepend `[学科-具体考点]` at the beginning of Column 1:
- 语文 -> `高考::语文`
- 数学 -> `高考::数学`
- 英语 -> `高考::英语`
- 英语语法填空 -> `高考::英语::语法填空`
- 英语写作 -> `高考::英语::写作`
- 物理 -> `高考::物理`
- 化学 -> `高考::化学`
- 生物 -> `高考::生物`

### 4. Perform Fact-Checking and Batch/Truncation Control

1. **Fact-Checking**: Verify classical Chinese definitions, 通假, 活用, and scientific formulas against authoritative Gaokao standards.
2. **Truncation Control**: For a single image with more than 15 distinct notes, process only the first 15 notes. When multiple images are provided, batch all notes across the pages.

### 5. Deliver One-Shot Output

Deliver the result immediately upon receiving images. Keep the response clean and scannable:
1. **Verification Note**: State processed card count, any missing translations/sentences auto-completed, and character fidelity.
2. **For text-only cards (Patterns 1-5, 7, 8) → `.txt` File**:
   - Generate the downloadable `.txt` file in the working environment.
   - Always verify that HTML tags (`<font>`, `<b>`, `<br>`) are unescaped raw characters and NEVER HTML-escaped into `&lt;` or `&gt;`.
   - Output the complete `.txt` content inside a ```txt code block.
3. **For image-based cards (Pattern 6) → `.apkg` File**:
   - Save extracted/cropped images to a `media/` subfolder.
   - Construct a JSON array of card objects and save as `cards.json`.
   - Run `python <skill_path>/scripts/gen_apkg.py cards.json <output_name>.apkg`.
   - Tell the user to double-click the `.apkg` file to import into Anki (images are bundled automatically).

### 6. Follow `.txt` Formatting Rules

1. **Fixed 5-Line Header**:
   ```txt
   #separator:tab
   #html:true
   #notetype:填空题
   #deck column:2
   #tags column:3
   ```
2. **Three Tab-Separated Columns**: `Column 1 (Card body)` + `	` + `Column 2 (Deck)` + `	` + `Column 3 (Tags)`.
3. **Single Physical Line per Card**: Use `<br>` for line breaks. Never insert raw newlines inside a record.
4. **MathJax and HTML Tags**: Never put HTML tags inside `{{c1::...}}`. Ensure all HTML tags outside the cloze are unescaped.

## Gotchas

- **HTML Tag Escaping (`&lt;b&gt;` / `&lt;font&gt;`)**: If standard file-writing or intermediate tools escape `<` and `>` into `&lt;` and `&gt;`, Anki will display literal code tags on the card face. Always write the `.txt` file using raw byte/string file I/O and verify that `&lt;` does not appear anywhere in the output file.
- **Answer Leaking in Multi-Cloze**: In Anki cloze cards, testing `c1` displays `c2` in plaintext. For classical Chinese cards testing both words and sentences, putting both under `{{c1::...}}` ensures the translation does not reveal the word definition before the card is flipped.
