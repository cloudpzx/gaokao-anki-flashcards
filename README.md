# English Anki Flashcards 英语专属制卡技能包

专为高中 / 高考英语学习打造的独立 Anki 制卡技能（与全科版完全隔离，不含理化生与语文模块），原生兼容 **Antigravity**、**Claude Code**、**Codex**、**DeepSeek Harness (DSH)**、**DSH Go (移动端)** 等 Agent 生态。

---

## 🎯 核心特性

1. **默认模式：看汉语 + 提示词填短语（`[英语-词汇填空]`）**
   - **正面**：中文整句翻译（考点词意加粗）+ 英文例句挖空并显示提示占位（如 `[提示：cover + 费用 (e-)]`），正面**零剧透**；
   - **背面**：高亮显示正确英文短语 + `💡考点` 释义与拼写纠错 + **整句免费英文 MP3 发音**（自动放在背面防听音泄题）。
2. **可选其他英语题型（按需切换）**
   - **看英文记释义卡**（`[英语-高频词汇]`，正面词条发音 + 例句助记目标词加粗）；
   - **看英文例句背翻译卡**（`[英语-词汇例句]`，Basic 正反面问答）；
   - **英语语法填空错题卡**（`[英语-语法填空]`，自动四分类 `裸填/动词/冠词/其他` + 背面整句发音）；
   - **英语作文 / 读后续写好句卡**（`[英语-写作]`，看汉语输出英文好句 + 背面整句发音）。
3. **纯 Python 轻量化依赖**：仅需 `genanki` 和 `edge-tts`（无需 `pillow` / `numpy`），手机端 DSH Go 几秒钟装完，一键生成支持 AnkiDroid 深色模式的 `.apkg` 卡包。
4. **防剧透校验 + 可选去重**：内置 `validate_cards.py` 自动防呆检查（防止正面泄题、HTML 转义错误等），并支持桌面端 AnkiConnect 推送及手机端离线语义去重。

---

## 🤖 不会用终端？直接复制发给你的 Agent 帮你装（推荐）

把下面这段话直接复制发给 **DSH Go / Antigravity / Claude Code / Codex** 等 Agent，它会自动只下载英语专属分支并装好依赖（不会混入其他学科）：

- **首次安装（复制整句发给 Agent）**：
  > 请帮我从 `https://github.com/cloudpzx/gaokao-anki-flashcards.git` 的 `english-only` 分支单独拉取英语制卡技能（使用 `git clone -b english-only --single-branch https://github.com/cloudpzx/gaokao-anki-flashcards.git`）安装到当前环境的技能目录（如 `~/.dsh/skills/english-anki-flashcards` 或对应 Agent 的 skills 目录），并安装 `genanki` 和 `edge-tts`，装好后检查一下 `SKILL.md` 和脚本是否能正常调用。

- **以后升级（复制整句发给 Agent）**：
  > 请帮我把已安装的 `english-anki-flashcards` 技能目录执行 `git pull` 更新到最新版。

---

## 💻 手动安装与常用命令

### 1. 安装（独立拉取 `english-only` 分支，仅含英语技能）

```bash
# 手机端 DSH Go
mkdir -p ~/.dsh/skills
git clone -b english-only --single-branch https://github.com/cloudpzx/gaokao-anki-flashcards.git ~/.dsh/skills/english-anki-flashcards
pip install -r ~/.dsh/skills/english-anki-flashcards/requirements.txt

# 桌面端 Antigravity / Claude Code / Codex 可克隆至 ~/.agents/skills/english-anki-flashcards 或项目 .agent/skills/english-anki-flashcards
```

### 2. 常用脚本命令

```bash
# 1. 格式与防剧透校验
python scripts/validate_cards.py cards.json --strict

# 2. 打包 .apkg（含免费 edge-tts 英文发音，手机端建议 --tts-optional 离线友好）
python scripts/gen_apkg.py cards.json output.apkg --tts-optional

# 可选切换英式发音：
python scripts/gen_apkg.py cards.json output.apkg --tts --en-voice en-GB-SoniaNeural

# 3. 桌面端 AnkiConnect 直推（需开启 Anki 并安装 AnkiConnect 插件 2055492159）
python scripts/ankiconnect_sync.py cards.json --tts --batch-tag import::261212

# 4. 离线/桌面语义去重（保护 reps > 0 已复习进度）
python scripts/dedup_ankiconnect.py scan --cards-file cards.json --ref-file ankidroid_export.txt -o dedup_candidates.json
```

---

## 📦 目录结构

```text
english-anki-flashcards/
├── SKILL.md                      # 英语专属制卡工作流与默认模式规则
├── references/
│   ├── english-patterns.md       # 五种英语卡型模板与提示词写法规范
│   └── apkg-tts-dedup.md         # JSON/TTS/打包/AnkiConnect/去重参考
├── scripts/
│   ├── card_utils.py             # 文本清洗、确定性 ID 与校验共用库
│   ├── validate_cards.py         # 导入前格式与防正面泄题校验
│   ├── tts_helper.py             # edge-tts 英文语音合成与自动背面防泄题嵌入
│   ├── gen_apkg.py               # 支持深色模式与音频嵌入的 .apkg 打包器
│   ├── ankiconnect_client.py     # AnkiConnect HTTP 客户端
│   ├── ankiconnect_sync.py       # 桌面端 Anki 直推工具
│   └── dedup_ankiconnect.py      # 语义去重工具
├── evals/evals.json              # 英语场景测试用例
├── requirements.txt              # 仅 genanki + edge-tts
├── LICENSE
└── README.md
```

---

## 📄 开源许可

[MIT License](LICENSE)
