# 数据来源与版权边界说明（Data Sources & Redistribution Policy）

TypeScene 的代码遵循 **GNU GPL v3.0** 开源，但学习内容（词书、课文与音频）各自拥有独立的版权状态。**GPL v3.0 只适用于软件源代码与我们原创的学习材料，不能替受版权保护的商业教材或出版物授权再分发。**

因此，公开源码仓库与公开发行包仅随仓附带「原创内容 + 上游原有可继承公开数据」；商业出版物衍生词书与教材课文由学习者在本机通过本地叠加层自行导入，不纳入 Git 追踪与发行包。

---

## 一、随仓库公开发布的数据清单

| 文件路径 | 条目数 | 来源分类 | 许可与版权说明 |
| :--- | :--- | :--- | :--- |
| `public/dicts/en/scenes/campus_scenes.json` | 10 幕情景 | 原创 | 本项目原创情景剧本与对话分支（随项目 GPL-3.0 开源）。 |
| `public/dicts/en/word/Emotion_Output.json` | 200 词条 | 原创 | 本项目原创情绪输出专题词典（含场景注记与替代建议，GPL-3.0）。 |
| `public/dicts/en/word/word_roots.json` | 597 词根 / 5,514 词 | 原创梳理 | 按《Word Power Made Easy》的构词教学思路整理的词缀拆解与同族线索索引，不含原书正文。 |
| `public/dicts/en/word/WPME_Roots.json` | 276 词条 | 原创衍生索引 | 仅保留公开词汇释义与章节索引，未收录原书受版权保护的课后习题与讲述段落。 |
| `public/dicts/en/article/IELTS_SPEAKING_PART1.json` | 12 篇 | 原创 | 本项目自编高频话题短答练习素材（GPL-3.0）。 |
| `public/dicts/en/article/IELTS_SPEAKING_PART2.json` | 10 篇 | 原创 | 本项目自编叙事独白练习素材（GPL-3.0）。 |
| `public/dicts/en/article/IELTS_WRITING.json` | 10 篇 | 原创 | 本项目自编论证段落练习素材（GPL-3.0）。 |
| `public/dicts/en/article/DAILY_ENGLISH.json` | 20 篇 | 原创 | 本项目自编日常对话素材（GPL-3.0）。 |
| `public/dicts/en/article/SQL_PRACTICE.json` | 12 篇 | 原创 | 本项目自编 SQL 查询跟打练习（GPL-3.0）。 |
| `public/dicts/en/article/PYTHON_PRACTICE.json` | 12 篇 | 原创 | 本项目自编 Python 数据处理代码练习（GPL-3.0）。 |
| `public/dicts/en/word/CET4_T.json` | 2,607 词条 | 上游继承 | 继承自 [zyronon/TypeWords](https://github.com/zyronon/TypeWords) 仓库原有公开词库，并在项目内完成词源词头校验。 |
| `public/dicts/en/article/NCE_1.json` 及 `public/sound/article/nce1/` | 5 篇 + 音频 | 上游继承 | 继承自上游 `zyronon/TypeWords` 仓库原有基础示例内容；按键音效亦继承自上游仓库。 |
| `public/dicts/en/word/lookup_index.json` | 19,952 词条 | MIT 许可派生索引 | 用于文章点击查词与行间浅色微注的本地精简索引（含词头、音标、简短释义与 4,326 个常见词标记，**已剥离所有例句与短语**）。公开索引现已完全基于 MIT 许可的 [ECDICT](https://github.com/skywind3000/ECDICT) 重建，并合并仓库自有 `CET4_T.json` / `WPME_Roots.json` 与人工校准的 `CURATED_PRIMARY_TRANS` 高频多义释义表；不再依赖受版权限制的第三方词书。 |

> **在线联网说明**：TypeScene 的学习进度、生词本、素材本与设置全部保存在本地浏览器中；唯一的外部联网请求是 **有道词典在线单词发音接口**（`dict.youdao.com/dictvoice`）与查词弹窗内的外链跳转。无其他数据上传或统计脚本。

---

## 二、不随仓库分发的第三方受版权限制内容

以下文件已在 `.gitignore` 中排除，并由 `scripts/purge-private-data.mjs` 在打包发行前强制清除，**不会出现在 Git 历史与公开下载包中**：

- **词书（9 本）**：`IELTS_3_T.json`、`IELTSKingLu807.json`、`IELTS_tinglichangjing.json`、`IELTSVocabularyBible.json`、`Longman_Communication_3000.json`、`IELTS_reading_test_points.json`、`TOEFL_Writing_HighFreq.json`、`Oxford5000.json`、`Oxford5000_Advanced.json`
- **文章与音频（4 本）**：`NCE_2.json`、`NCE_3.json`、`NCE_4.json`、`BBC_6MIN.json`，以及 `public/sound/article/nce3/`、`public/sound/article/bbc6min/`
- **完整版查词索引**：`lookup_index.local.json`（含从个人词库聚合的例句与短语）

---

## 三、个人本机如何导入自有词库（`*.local.json` 叠加层）

如果你已合法取得上述教材或持有个人整理的词表、专业课术语表，可以通过以下任意一种方式**零编译在本机恢复使用**，且完全不会污染 Git 提交：

1. **软件内直接导入**：在「单词 / 文章 → 词书或书籍列表」中使用内置的 Excel / JSON 导入功能。
2. **目录叠加层（推荐给本地运行与 AI Agent）**：
   - 将词书或文章 JSON 放入 `public/dicts/en/word/` 或 `public/dicts/en/article/`（绿色便携版对应 `app/dicts/en/...`）；
   - 将元信息条目写入同目录下的叠加清单：
     - `list/word.local.json` / `list/recommend_word.local.json`
     - `list/article.local.json` / `list/recommend_article.local.json`
   - 前端会由 `app/core/utils/dictList.ts` 自动请求 `*.json` 与可选的 `*.local.json` 并在内存中合并（同 `id` 以本地叠加项为准，文件缺失时静默跳过）。
   - 如果需要包含例句的完整查词索引，可在放入自有词书后运行 `D:/Workspace/environment/Python314/python.exe scripts/build-lookup-index.py --local`（或 `python scripts/build-lookup-index.py --local`），生成的 `lookup_index.local.json` 会优先于公开版被加载；公开索引本身仅需 MIT 许可的 ECDICT CSV（`--ecdict` / `ECDICT_CSV` / `$TEMP/ecdict-src/ecdict.csv`）即可重建。
