# Gaokao Anki Flashcards 技能包

面向高考及高中备考的智能 Anki 制卡、语音配音与语义去重技能，原生兼容 **Antigravity**、**Claude Code**、**DeepSeek Harness (DSH)**、**DSH Go (移动端)** 等 Agent 生态。

---

## 🎯 核心功能

1. **全科手写笔记与错题识别制卡**：
   - 黑红双色手写笔记、正误判断纠错、纯黑印刷/手写文本；
   - **文言文字词与翻译**：蓝字高亮重点字（`<font color="#0066cc">`），字词义项与全句译文同 `c1` 双挖空防泄题；
   - **理综实验装置图（带图防泄题）**：自动校正照片方向，支持 `crop_helper.py` 自动遮挡红笔答案/批注（正面遮挡图 `*_q.jpg`，背面原图 `*_a.jpg`），一键打包 `.apkg`；
   - **英语专项**：语法填空错题自动四分类（裸填/动词/冠词/其他）、作文好句话题打标、高频词汇/短语例句卡（例句目标词自动加粗高亮、按场景/考法精准打 Tag、默认附带单词/短语正面朗读，例句不加朗读）。
2. **全自动免费 TTS 语音嵌入（`edge-tts`）**：
   - 支持一键为英语词汇/短语（仅词条正面内联朗读，例句默认不配音）、英语作文/语法填空和语文古诗文/文言文合成自然朗读 `.mp3`，自动区分正面/背面（防听音泄题），打包进 `.apkg` 或推送到 Anki。
3. **全场景 `.apkg` 打包与质量校验**：
   - 同时支持 `.json` 与 `.txt` 输入、支持 `Cloze 挖空` 与 `Basic 问答` 双模板、内置 AnkiDroid 深色模式（`.nightMode`）CSS、确定性牌组/卡片 ID，并提供 `validate_cards.py` 自动防呆检查（化学式 HTML `<sub>`/`<sup>` 规范、MathJax 嵌套、HTML 转义、换行破坏等）。
4. **AnkiConnect + Python + AI 零成本语义去重**：
   - 保护已复习老卡（`reps > 0` 严格只读），用本地 TF-IDF/n-gram 初筛 + Agent 语义复核抓出“同考点异表述”重复卡，安全暂停并打上 `auto_dup` 标签，同时生成含“移花接木合并建议”的对照报告。

---

## 🤖 不会用终端？直接发给你的 Agent 帮你装（推荐）

把下面这段话直接复制发给 **DSH Go / Antigravity / Claude Code** 等 Agent，它会自动帮你在手机或电脑上装好：

- **首次安装（复制整句发给 Agent）**：
  > 请帮我安装 `https://github.com/cloudpzx/gaokao-anki-flashcards.git` 这个 Anki 制卡技能到当前环境的技能目录（如 `~/.dsh/skills/gaokao-anki-flashcards` 或对应 Agent 的 skills 目录），并安装 `genanki` 和 `edge-tts`（如需裁剪图片再装 `pillow`），装好后检查一下 `SKILL.md` 和脚本是否能正常调用。

- **以后升级（复制整句发给 Agent）**：
  > 请帮我把已安装的 `gaokao-anki-flashcards` 技能目录执行 `git pull` 更新到最新版。

---

## 💻 桌面端快速安装与使用

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 常用脚本命令

- **格式与语法校验**：
  ```bash
  python scripts/validate_cards.py cards.json --strict
  ```
- **打包 `.apkg`（含图片 + 可选 `--tts` 语音嵌入）**：
  ```bash
  python scripts/gen_apkg.py cards.json output.apkg --tts
  # 也可以直接把 .txt 转成带语音的 .apkg：
  python scripts/gen_apkg.py notes.txt output.apkg --tts
  ```
- **直推到桌面端 Anki（需开启 Anki 并安装 AnkiConnect 插件 `2055492159`）**：
  ```bash
  python scripts/ankiconnect_sync.py cards.json --tts --batch-tag import::261206
  ```
- **Anki 语义去重（扫描 → Agent 语义复核 → 安全隔离）**：
  ```bash
  python scripts/dedup_ankiconnect.py scan --deck 高考 -o dedup_candidates.json
  # 由 Agent 复核生成 dedup_decisions.json 后执行：
  python scripts/dedup_ankiconnect.py apply dedup_decisions.json --report dedup_report.md --open-browser
  ```

---

## 📱 手机端 DSH Go + AnkiDroid 使用

在手机端 **DSH Go** 内置终端安装（纯 Python 依赖，**无需编译 `numpy`**，几秒钟装完）：

```bash
mkdir -p ~/.dsh/skills
git clone https://github.com/cloudpzx/gaokao-anki-flashcards.git ~/.dsh/skills/gaokao-anki-flashcards
pip install genanki edge-tts
# 若需使用实验装置图裁剪遮挡（crop_helper.py），再补装 pillow（或直接 pip install -r ~/.dsh/skills/gaokao-anki-flashcards/requirements.txt）
```

> **其他 Agent 生态**：Antigravity / Claude Code / Codex 用户也可直接 `git clone` 到全局或项目技能目录（如 `~/.agents/skills/`、`~/.claude/skills/` 或 `.agent/skills/`）。
> **升级技能**：进入技能目录运行 `git pull` 即可同步最新功能。

- **带图/带语音一键制卡（推荐 `.apkg`）**：
  - 使用 `--tts-optional` 可自动为英语/古诗文合成 MP3 并打包进 `.apkg`（无网络时自动降级跳过配音不报错），手机文件管理器点击 `.apkg` 用 **AnkiDroid** 打开即可导入；
  - 模板内置 AnkiDroid 夜间模式（`.nightMode` / `.night_mode`）与中文字体适配。
- **纯文本导出（`.txt`）**：直接保存 UTF-8 无 BOM `.txt` 后在 AnkiDroid 右上角「导入」。
- **手机端离线导入前去重（无需桌面端 AnkiConnect）**：
  - 在 AnkiDroid 中导出当前牌组为 `.txt`（如 `ankidroid_export.txt`），即可本地运行语义初筛与过滤：
  ```bash
  python ~/.dsh/skills/gaokao-anki-flashcards/scripts/dedup_ankiconnect.py scan --cards-file cards.json --ref-file ankidroid_export.txt -o dedup_candidates.json
  # Agent 复核生成 dedup_decisions.json 后过滤再打包：
  python ~/.dsh/skills/gaokao-anki-flashcards/scripts/dedup_ankiconnect.py filter cards.json dedup_decisions.json -o clean_cards.json
  python ~/.dsh/skills/gaokao-anki-flashcards/scripts/gen_apkg.py clean_cards.json output.apkg --tts-optional
  ```

---

## 📦 目录结构

```text
gaokao-anki-flashcards/
├── SKILL.md                          # 核心工作流与触发规则
├── references/                       # 学科模板、格式规范与去重文档
├── scripts/
│   ├── card_utils.py                 # 文本清洗、确定性 ID 与校验共用库
│   ├── crop_helper.py                # EXIF 矫正、防泄题红笔遮挡裁剪工具
│   ├── validate_cards.py             # .txt / .json 导入前静态校验
│   ├── tts_helper.py                 # edge-tts 语音合成与防泄题嵌入
│   ├── gen_apkg.py                   # 支持图文音与暗黑模式的 .apkg 打包器
│   ├── ankiconnect_client.py         # AnkiConnect HTTP 客户端
│   ├── ankiconnect_sync.py           # 卡片与媒体直推 Anki 工具
│   └── dedup_ankiconnect.py          # 本地向量初筛 + AI 语义去重隔离工具
├── requirements.txt
├── README.md
└── evals/
```

---

## 📄 开源许可

[MIT License](LICENSE)
