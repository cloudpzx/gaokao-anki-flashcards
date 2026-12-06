# AnkiConnect Direct Sync & Zero-API Semantic Deduplication

Desktop features require Desktop Anki running with **AnkiConnect** (`2055492159`, default `http://127.0.0.1:8765`).
On mobile (**DSH Go + AnkiDroid**), use the **Offline Mobile Mode (`--ref-file` + `filter`)** below—it runs purely in Python stdlib with zero `numpy` or `127.0.0.1:8765` dependency!

---

## 1. Direct Push to Desktop Anki (`ankiconnect_sync.py`)

```bash
python <skill_path>/scripts/ankiconnect_sync.py cards.json --tts --batch-tag import::261206
```
- Automatically creates missing decks and `Gaokao Cloze with Images` / `Gaokao Basic` models.
- Uploads referenced images and `tts_cache/*.mp3` media files into Anki's `collection.media`.
- Adds a batch tag (`import::YYMMDD` by default) for easy tracking or rollback.

---

## 2. Three-Stage Semantic Deduplication (`dedup_ankiconnect.py`)

Designed to eliminate "different wording, same Gaokao knowledge point" duplicates (e.g., from study group shared decks) while **100% preserving review progress** on studied cards (`reps > 0`).

### Stage 1: Scan & Local TF-IDF Pre-Screening (Python, Zero External API)

- **Clean existing Anki deck** (Protected Pool `reps > 0` vs Candidate Pool `is:new`):
  ```bash
  python <skill_path>/scripts/dedup_ankiconnect.py scan --deck 高考 -o dedup_candidates.json
  ```
- **Or offline mobile pre-import check on DSH Go + AnkiDroid** (compare local `cards.json` against an AnkiDroid-exported `.txt` or archive `.json`, zero network/AnkiConnect needed):
  ```bash
  python <skill_path>/scripts/dedup_ankiconnect.py scan --cards-file cards.json --ref-file ankidroid_export.txt -o dedup_candidates.json
  ```
- Uses same-subject blocking, CJK 1/2-gram + English word/bigram pure-Python sparse TF-IDF cosine similarity, English cross-format headword matching, and boosted cloze-answer overlap.

### Stage 2: Agent Semantic Verification

Read `dedup_candidates.json` and evaluate each pair in `pairs[]`. Output `dedup_decisions.json`:

```json
[
  {
    "new_note_id": 1733400001234,
    "old_note_id": 1700000005678,
    "is_duplicate": true,
    "reason": "均考查乙醇与金属钠反应的现象与实质，表述不同但考点完全重合",
    "better_source": "new",
    "upgrade_note": "新卡补充了反应方程式与钠沉底对比说明，建议合并到老卡 Extra",
    "upgrade_fields": {"Extra": "..."}
  }
]
```

**Critical Gaokao False-Positive Checks** (mark `"is_duplicate": false` even if similarity is high):
- **Classical Chinese different-sentence rule (文言文“异句同考点不算重”)**: Two cards with **different original classical sentences** that happen to share the same word meaning, 通假字, 词类活用, or 特殊句式 (e.g., two different sentences both testing `之`, `乎`, `宾语前置`, or `名词作动词`) are **NOT duplicates** — seeing the same grammar/word across diverse sentences is essential for Gaokao transfer. (`scan` automatically skips pairing different classical sentences.) Only the **exact same original sentence** (or an overlapping clause of the same sentence testing the same word) counts as duplicate.
- Different cell division stages or phases (`有丝分裂前期` vs `减数第一次分裂前期`)
- Opposite conditions or quantity modifiers (`少量` vs `过量`, `浓硫酸` vs `稀硫酸`, `常温` vs `标况`)
- Same word/character testing different meanings or parts of speech (`之` 作代词 vs 主谓取消独立性；`adapt` vs `adopt`)
- Related but distinct sub-points (e.g., `原理` vs `尾气处理装置`)

### Stage 3 (Desktop): Safe Isolation & Report (`apply`)

```bash
python <skill_path>/scripts/dedup_ankiconnect.py apply dedup_decisions.json --report dedup_report.md --open-browser
```
- **Hard Safety Invariant**: Re-queries AnkiConnect `cardsInfo` right before applying; refuses to suspend any note where `reps > 0`.
- Suspends duplicate unreviewed new cards and tags them `auto_dup`.
- Writes `dedup_report.md` including a **"可移花接木升级的老卡建议"** section when `better_source == "new"`.
- Only pass `--apply-upgrades` when the user explicitly confirms overwriting `old_note_id` fields with `upgrade_fields` (updating text preserves 100% of old card scheduling).

### Stage 3 (Mobile DSH Go): Filter Before Packaging (`filter`)

```bash
python <skill_path>/scripts/dedup_ankiconnect.py filter cards.json dedup_decisions.json -o clean_cards.json
python <skill_path>/scripts/gen_apkg.py clean_cards.json output.apkg --tts-optional
```
- Removes confirmed `local_<idx>` duplicates before building the `.apkg` for one-tap AnkiDroid import.
