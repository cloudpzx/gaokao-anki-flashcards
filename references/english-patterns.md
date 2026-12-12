# English Anki Flashcard Patterns (Patterns A–E)

Standardized English-only card templates for high school / Gaokao learners. Default decks use the clean hierarchy `英语::词汇`, `英语::语法填空`, and `英语::写作`.

---

## Pattern A: Chinese-to-English Phrase Cloze (`[英语-词汇填空]`, Default)

Best for turning vocabulary & collocation notebooks into active-recall practice.

- **Deck**: `英语::词汇`
- **Card type**: `"cloze"`
- **Front (`text`)**:
  `[英语-词汇填空] 中文整句翻译（对应考点的词意用 <b>...</b> 加粗）<br><br>English example sentence with {{c1::target phrase::提示：词根或结构提示}}.`
- **Back (`extra`)**:
  `<small>💡考点：<b>target phrase</b>（中文释义；如有拼写/搭配纠错在此说明）</small>`
- **TTS audio**: Automatically synthesized for the complete reconstructed English sentence and placed strictly on the **back (`extra`)** so audio never leaks the answer before flipping.
- **Hint design rules**:
  - Give root + structure hints that uniquely pinpoint the tested collocation without giving away the answer:
    - Preposition collocation: `提示：evolve + 介词` / `提示：be + distant + 介词`
    - Fixed noun/verb phrase: `提示：cover + 费用 (e-)` / `提示：cover / distance`
    - Word-form conversion: `提示：evolve 名词` / `提示：evolve 形容词 + n.`
    - Secondary meaning (熟词生义): `提示：c- (报道)` / `提示：c- (= quilt)`
    - Idiom / proverb: `提示：谚语 / cover`
  - Make tense unambiguous via sentence context (`has {{c1::evolved into::...}}`, `was {{c1::covered with::...}}`) or note `(过去式)` in the hint when needed.
- **JSON Example**:
  ```json
  {
    "card_type": "cloze",
    "text": "[英语-词汇填空] 这笔奖学金足以<b>支付</b>他大学课本的费用。<br><br>The scholarship was enough to {{c1::cover the expense of::提示：cover + 费用 (e-)}} his college textbooks.",
    "extra": "<small>💡考点：<b>cover the expense of</b>（支付……的费用；注意拼写为 <b>expense</b>，非 expence）</small>",
    "deck": "英语::词汇",
    "tags": ["手写词汇", "短语填空", "熟词生义", "高频短语"],
    "tts_text": "The scholarship was enough to cover the expense of his college textbooks.",
    "tts_lang": "en",
    "tts_position": "back"
  }
  ```

---

## Pattern B: Vocabulary Recognition (`[英语-高频词汇]`, English -> Chinese)

Use when the user asks for quick passive-recognition cards ("看英文背中文").

- **Deck**: `英语::词汇`
- **Card type**: `"cloze"`
- **Template**:
  `[英语-高频词汇] <font color="#0066cc"><b>wake-up call</b></font><br><br><b>【中文释义】</b>{{c1::警钟 / 警示}}<br><br><b>【例句助记】</b>The sudden illness served as a <b>wake-up call</b> for him to change his unhealthy lifestyle.<br><small>💡例句译文：这场突如其来的疾病敲响了警钟，促使他改变不健康的生活方式。</small>`
- **TTS audio**: Synthesizes **only the target word/phrase** inline right after `<font color="#0066cc"><b>...</b></font>` on the front (example sentences are not synthesized unless `--vocab-examples` is passed).

---

## Pattern C: Sentence Translation Q&A (`[英语-词汇例句]`, Basic Front/Back)

Use when the user wants an English example sentence on the front and its Chinese translation below the answer divider on the back.

- **Deck**: `英语::词汇`
- **Card type**: `"basic"`
- **JSON Example**:
  ```json
  {
    "card_type": "basic",
    "front": "[英语-词汇例句] What used to be a small school has <font color=\"#0066cc\"><b>evolved into</b></font> a famous university.",
    "back": "曾经的一所小学校如今已<b>演变为</b>一所著名的大学。",
    "extra": "<small>💡考点：<b>evolve into</b> = develop into（演变为 / 进化为）</small>",
    "deck": "英语::词汇",
    "tags": ["手写词汇", "词汇例句", "高频短语"],
    "tts_text": "What used to be a small school has evolved into a famous university.",
    "tts_lang": "en",
    "tts_position": "front"
  }
  ```

---

## Pattern D: English Grammar Cloze Errors (`[英语-语法填空]`)

- **Deck**: `英语::语法填空`
- **Card type**: `"cloze"`
- **Rules**:
  1. Replace the blank with `{{c1::正确答案}}` and test the rule with `{{c1::语法考点}}` on the **same `c1` index**.
  2. Tag with one of the 4 exact categories:
     - `裸填` (conjunctions, pronouns, prepositions, adverbs — no hint word)
     - `动词` (tense, voice, non-finite verbs, subject-verb agreement)
     - `冠词` (`a` / `an` / `the`)
     - `其他` (plurals, adj/adv conversion, comparatives, word formation)
  3. Audio of the reconstructed full English sentence goes strictly on the back (`extra`).
- **Template**:
  `[英语-语法填空] The bridge {{c1::built}} (build) in 1998 is still in good condition.<br><br><b>【语法考点】</b>{{c1::非谓语动词过去分词作后置定语}}`

---

## Pattern E: English Writing & Continuation Writing (`[英语-写作]`)

- **Deck**: `英语::写作`
- **Card type**: `"cloze"` (or `"basic"` for long sentences > 20 words)
- **Rules**:
  1. Display Chinese on the front; cloze the English sentence with `{{c1::完整英文句子::核心句型提示}}`.
  2. Tag with topic/scene (`读后续写`, `动作神态`, `心理情绪`, `传统文化`, `科技创新`, `环境保护`, `校园生活`, `社会热点`, `通用表达`, etc.).
  3. Audio of the English sentence goes strictly on the back (`extra`).
- **Template**:
  `[英语-写作] 随着科技的飞速发展，我们的生活发生了巨大的变化。<br><br><b>【英文表达】</b>{{c1::With the rapid development of technology, our life has undergone tremendous changes.::提示：with 复合结构 / undergo}}`
