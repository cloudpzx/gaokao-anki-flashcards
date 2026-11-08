# Gaokao Anki Flashcards 技能包

面向高考及高中备考的智能 Anki 制卡技能，原生兼容 **DeepSeek Harness (DSH)**、**DSH Go (移动端)**、**Antigravity**、**Claude Code** 等 Agent 生态。

---

## 🎯 核心功能

拍照上传手写笔记、错题、试卷或实验图，AI 自动提取并生成高质量 Anki 挖空卡片：

1. **黑红双色手写笔记**：原汁原味保留题干黑笔句式，提取红笔核心词进行极简挖空（`{{c1::...}}`），补充提示置于挖空外部。
2. **正误判断与纠错**：保留原命题，精准提取纠错理由与核心考点。
3. **文言文字词与翻译**：高亮重点字词（`<font color="#0066cc">`），对“字词义项”与“全句现代汉语翻译”实施同步双挖空（同 `c1` 编号），防止背诵泄题。
4. **理综实验装置图（带图题）**：截取实验装置图与题干背景，自动编译为 `.apkg` 卡片包，开箱即用。
5. **英语语法填空错题**：精准分类（裸填/动词/冠词/其他），在同一张卡片上对“正确答案”和“语法考点术语”进行双填空。
6. **英语作文好句积累**：自动识别中英对照，按十大经典高考话题（传统文化、科技创新、环境保护等）打标，整句英文挖空背诵。

---

## 📱 手机端 DSH Go 安装与使用

### 1. 一键安装（推荐）

在手机端 **DSH Go** 内置 Linux 终端中执行：

```bash
mkdir -p ~/.dsh/skills
git clone https://github.com/cloudpzx/gaokao-anki-flashcards.git ~/.dsh/skills/gaokao-anki-flashcards
```

> **提示**：后续如技能有更新，只需在终端中进入该目录运行 `git pull` 即可无缝升级。

### 2. 依赖安装（可选，用于生成带图 .apkg）

若需要生成含实验插图的 `.apkg` 安装包，在终端中安装依赖：

```bash
pip install genanki
```

### 3. 手机端配合 AnkiDroid 使用

- **纯文本卡片**：直接在 DSH Go 中复制生成的文本，或保存为 `.txt` 文件，打开 **AnkiDroid** 点击右上角 **「导入」** 即可。
- **带图卡片**：点击生成的 `.apkg` 文件，选择用 **AnkiDroid** 打开即可完成整包导入。

---

## 💻 桌面端 Agent 环境安装

- **Antigravity / Agent 工作区**：
  ```bash
  git clone https://github.com/cloudpzx/gaokao-anki-flashcards.git .agent/skills/gaokao-anki-flashcards
  ```
- **DeepSeek Harness 全局技能**：
  ```bash
  git clone https://github.com/cloudpzx/gaokao-anki-flashcards.git ~/.dsh/skills/gaokao-anki-flashcards
  ```

---

## 📦 目录结构

```text
gaokao-anki-flashcards/
├── SKILL.md              # 技能核心提示词与规则定义
├── scripts/
│   └── gen_apkg.py       # 将带图题目与 JSON 数据打包为 .apkg 的 Python 脚本
├── requirements.txt      # Python 依赖
├── README.md             # 本说明文档
└── evals/                # 测试评测集
```

---

## 📄 开源许可

[MIT License](LICENSE)
