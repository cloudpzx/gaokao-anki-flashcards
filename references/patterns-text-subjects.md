# Text-Based Subject Patterns (Patterns 1–5, 7–10)

All cards prepend `[学科-模块考点]`, retain black-pen wording verbatim where applicable, place `💡提示` **outside** `{{c1::...}}`, and never nest `{{c1::...}}` inside `💡提示`.

---

## Pattern 1: Q&A Notes (黑笔提问 + 红笔简答)

- **Visual traits**: Ends with `?` or has clear question-and-answer separation; no inline underlines.
- **Rule**: Keep the black-pen question verbatim as stem; wrap only core keywords in `{{c1::...}}`.
- **Template**: `[学科-模块考点] 黑笔原问题？<br><b>【答案】</b> {{c1::精简核心答案}}`
- **Example**: `[生物-细胞呼吸] M基因缺失导致细胞质基质丙酮酸含量显著上升，M蛋白的作用是？<br><b>【答案】</b> {{c1::转运丙酮酸进线粒体}}`

---

## Pattern 2: True/False Correction Notes (判断并纠错)

- **Visual traits**: A statement followed by red `×` (or `√`) and a short correction.
- **Rule**: Keep black statement verbatim; put `×，核心纠错词` inside `{{c1::...}}`. Place detailed explanation in `<br><small>💡提示：...</small>` outside the cloze.
- **Template**: `[学科-模块考点] 黑笔原命题？（判断并纠错）<br><b>【答案】</b> {{c1::×，核心纠错词}}`
- **Example**: `[生物-有丝分裂] 某二倍体植物（\( 2N=24 \)）在有丝分裂前期 DNA 数为 48？<br><b>【答案】</b> {{c1::×，应为核DNA数为48}}`

---

## Pattern 3: Declarative Cloze Notes (黑笔陈述 + 横线红笔填词)

- **Visual traits**: Declarative sentence with underlines and red keywords on/above the line.
- **Rule**: Keep surrounding black text verbatim; convert only the underlined red keyword to `{{c1::...}}`.
- **Template**: `[学科-模块考点] 黑笔语境前缀 {{c1::横线上的红笔词}} 黑笔语境后缀。`
- **Example**: `[化学-卤化银] AgF {{c1::易溶}}于水。<br><small>💡提示：AgCl、AgBr、AgI 均难溶且有感光性</small>`

---

## Pattern 4: Classical Chinese Notes (文言文字词释义与句子翻译)

- **Visual traits**: Word definitions (`字词：释义`) with or without original sentences and vernacular translations.
- **Rules**:
  1. Highlight target words in the original sentence with `<font color="#0066cc"><b>目标字</b></font>`.
  2. If the original sentence or translation is missing from the notes, supplement a canonical Gaokao/textbook sentence and standard vernacular translation.
  3. Use the **same `c1` index** for both `【重点字】` and `【全句译文】` so translation never leaks the word definition before flipping.
  4. Multi-word sentences list all target words under `<b>【重点字】</b>` separated by semicolons.
- **Template**:
  `[语文-文言文] 原文例句（重点字用 <font color="#0066cc"><b>字</b></font> 高亮）<br><br><b>【重点字】</b>重点词：{{c1::核心义项/活用/通假}}<br><b>【全句译文】</b>{{c1::规范现代汉语翻译}}`
- **Deck**: `高考::语文::文言文`

---

## Pattern 5: Pure Black Text / Printed Textbook Fallback

- **Visual traits**: Single-color black handwriting or printed text without underlines or red ink.
- **Rule**: Cloze only the shortest, highest-value key term, threshold condition (e.g. `适宜温度`, `过量/少量`), or causal endpoint (ideally 2–8 characters). Split multi-point blocks into atomic cards when sub-points are independent.

---

## Pattern 7: English Grammar Cloze Error Cards (英语语法填空错题卡)

- **Visual traits**: Sentences with blanks, underlines, or parenthesized hint words like `(write)`.
- **Rules**:
  1. Reconstruct the sentence with `{{c1::正确答案}}` at the blank.
  2. Add `{{c1::语法考点}}` using the same `c1` index so both answer and rule are tested together.
  3. Tag with one of the 4 exact categories in Column 3 / `tags`:
     - `裸填`: No hint word (conjunctions, pronouns, prepositions, adverbs)
     - `动词`: Verb hint (tense, voice, non-finite forms, S-V agreement)
     - `冠词`: `a` / `an` / `the`
     - `其他`: Noun plural, adj/adv conversion, comparative, pronoun, etc.
- **Template**: `[英语-语法填空] 原题句子（空格处用 {{c1::正确答案}} 替换）<br><br><b>【语法考点】</b>{{c1::简短语法术语}}`
- **Deck**: `高考::英语::语法填空`

---

## Pattern 8: English Writing Notes Cards (英语作文笔记卡)

- **Visual traits**: Chinese-English bilingual sentences, topic expressions, or essay templates.
- **Rules**:
  1. Keep English faithful to the source notes (if a grammatical typo exists in raw handwritten notes, keep or gently correct and explain in `💡提示`).
  2. Display Chinese on the front; cloze the English sentence with `{{c1::...}}` (or use `{{c1::英文整句::核心句型提示}}` / `card_type: "basic"` when the sentence is long > 20 words and user prefers Q&A).
  3. Tag with topic category (`传统文化`, `科技创新`, `环境保护`, `校园生活`, `社会热点`, `人物品质`, `健康运动`, `邀请建议`, `报道宣传`, `演讲稿`, `求助信`, `通用表达`, or existing note label).
- **Template**: `[英语-写作] 中文含义<br><br><b>【英文表达】</b>{{c1::完整英文句子}}`
- **Deck**: `高考::英语::写作`

---

## Pattern 9: English High-Frequency Vocabulary & Phrases (英语高频词汇/短语卡)

- **Visual traits**: Handwritten word/phrase lists with Chinese meanings (with or without example sentences).
- **Rules**:
  1. Highlight the target English word/phrase in `<font color="#0066cc"><b>word/phrase</b></font>`.
  2. Cloze only the core Chinese meaning(s) under `<b>【中文释义】</b>`.
  3. Add a concise, natural Gaokao-level example sentence under `<b>【例句助记】</b>` and **bold (`<b>...</b>`) the target word/phrase (including inflected/conjugated forms like `strode into`, `licked`, `put ourselves in another's skin`) inside the example sentence**, followed by `<small>💡例句译文：...</small>` (outside cloze). (`gen_apkg.py` and `ankiconnect_sync.py` also auto-bold missed example sentences as a safety fallback.)
  4. **Scene & Function Tags (精准打标)**: Keep source tags (e.g. `手写词汇`), and add 1–3 specific tags per card instead of applying identical generic tags to every row:
     - **Function / Exam Type**: `高频短语`, `写作表达`, `读后续写`, `阅读高频`, `熟词生义`
     - **Scene / Topic**: `动作神态`, `心理情绪`, `环保生态`, `科技生活`, `文化艺术`, `社会议题`, `教育成长`, `医疗健康`, `逻辑衔接`
  5. **Default Word/Phrase Audio (No Example Audio)**: Unless the user explicitly asks for pure text without audio, always package via `gen_apkg.py ... --tts-optional` (or push via `ankiconnect_sync.py --tts`) so each card automatically embeds pronunciation `[sound:...]` for **only the target word/phrase** placed inline right after `<font color="#0066cc"><b>...</b></font>` on the front. Do **not** generate audio for `【例句助记】` example sentences.
- **Template**: `[英语-高频词汇] <font color="#0066cc"><b>wake-up call</b></font><br><br><b>【中文释义】</b>{{c1::警钟 / 警示}}<br><br><b>【例句助记】</b>The sudden illness served as a <b>wake-up call</b> for him to change his unhealthy lifestyle.<br><small>💡例句译文：这场突如其来的疾病敲响了警钟，促使他改变不健康的生活方式。</small>`
- **Deck**: `高考::英语::词汇`

---

## Pattern 10: Science Mistake Attribution & Scenario Dictation (理科错题归因 / 情景默写)

- **Science Mistake Cards**: Avoid clozing long calculation steps. Keep the core condition/trap in `{{c1::...}}` and place `💡提示` or `extra` for mistake diagnosis (`【错因/避坑】`).
- **Chinese Scenario Dictation (`[语文-默写]`)**: Front shows the comprehension/scenario prompt; cloze the required lines (`{{c1::上句，下句}}`); put high-risk characters in `<small>💡易错字：...</small>`.
- **Decks**: `高考::语文::默写`, `高考::数学`, `高考::物理`, `高考::化学::...`, `高考::生物`, `高考::政治`, `高考::历史`, `高考::地理`.
