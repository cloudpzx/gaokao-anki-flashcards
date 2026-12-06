# Anki Formatting, Deck Hierarchy & MathJax Spec

## Standardized Hierarchical Gaokao Decks

Assign each card to its module deck in Column 2 / `"deck"` and prepend `[学科-具体考点]` to Column 1 / `"text"`:

- 语文文言文 -> `高考::语文::文言文`
- 语文诗歌鉴赏 -> `高考::语文::诗歌鉴赏`
- 语文情景默写 -> `高考::语文::默写`
- 语文其他 -> `高考::语文`
- 数学 -> `高考::数学`
- 英语高频词汇 -> `高考::英语::词汇`
- 英语语法填空 -> `高考::英语::语法填空`
- 英语写作 -> `高考::英语::写作`
- 英语其他 -> `高考::英语`
- 物理 -> `高考::物理`
- 化学反应原理 -> `高考::化学::化学反应原理`
- 化学有机化学 -> `高考::化学::有机化学`
- 化学实验与性质 -> `高考::化学::物质性质与实验`
- 化学其他 -> `高考::化学`
- 生物 -> `高考::生物`
- 政治 -> `高考::政治`
- 历史 -> `高考::历史`
- 地理 -> `高考::地理`

---

## `.txt` Format Rules (For Pure-Text Export)

1. **Fixed 5-Line Header (UTF-8 without BOM)**:
   ```txt
   #separator:tab
   #html:true
   #notetype:填空题
   #deck column:2
   #tags column:3
   ```
   *(Note: If the user uses English Anki where the default cloze note type is `Cloze`, note that `#notetype:填空题` can be changed to `#notetype:Cloze` or exported via `gen_apkg.py` to avoid note-type mismatch.)*
2. **Three Tab-Separated Columns**: `Card body` + `\t` + `Deck` + `\t` + `Tags` (space-separated tags; never put spaces inside a single tag).
3. **Single Physical Line per Card**: Use `<br>` for line breaks. Never insert raw newlines inside a record.
4. **Raw Unescaped HTML**: Always write raw `<br>`, `<b>`, `<font>`, `<small>`, never `&lt;` or `&gt;`.

---

## Critical MathJax & Cloze Rules (Gotchas)

1. **Never nest `{{c1::...}}` inside `\(...\)` or `$$...$$`**:
   - WRONG: `当 \( K > {{c1::10^5}} \) 时` (breaks MathJax rendering in Anki)
   - RIGHT: `当 \( K > \) {{c1::\( 10^5 \)}} 时` or `当 {{c1::\( K > 10^5 \)}} 时`
2. **Never leave bare `\ce{...}` outside MathJax delimiters**:
   - WRONG: `C 元素转化为 {{c1::\ce{CO2(g)}}}`
   - RIGHT: `C 元素转化为 {{c1::\( \ce{CO2(g)} \)}}`
3. **Avoid `}}}` collision at the end of a cloze**:
   - If a cloze ends with `}` (not `\)`), put a space before `}}`: `{{c1::\frac{1}{2} }}` (or wrap in `\( ... \)` so it ends with `\)}}`).
4. **Keep `💡提示` outside clozes and cloze-free**:
   - Never put `💡提示` inside `{{c1::...}}`, and never embed `{{c1::...}}` inside `<small>💡提示：...</small>`.
5. **Always validate before delivery**:
   ```bash
   python <skill_path>/scripts/validate_cards.py <output.txt|cards.json> --strict
   ```
