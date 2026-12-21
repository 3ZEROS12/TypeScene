# 自定义词库指南（Wordbook Specification）

当用户让你“按某主题配一本词库 / 从一篇文章提取生词做成词书 / 导入四六级考研专业词汇”时，按本规范编写并登记 JSON 文件即可 **零构建热生效**。

---

## 1. 文件位置

| 文件 | 源码仓路径 | 绿色便携版路径 | 说明 |
| :--- | :--- | :--- | :--- |
| 词书数据 | `public/dicts/en/word/<FileName>.json` | `app/dicts/en/word/<FileName>.json` | 单词对象数组 |
| 私人叠加清单（推荐） | `public/list/word.local.json` | `app/list/word.local.json` | 本机私人词书与教材导入入口（已被 `.gitignore` 排除，不会提交到仓库） |
| 公开词书清单 | `public/list/word.json` | `app/list/word.json` | 仅用于确定可开源分发的词书条目 |

> 常见内置词根与离线索引（只读参考，**不要覆盖**）：
> - `dicts/en/word/lookup_index.local.json` / `lookup_index.json`（约 2 万词本地查词索引，公开版由 MIT ECDICT 重建）
> - `dicts/en/word/word_roots.json`（5,514 词 / 597 词根构词拆解数据，按词头自动匹配）

---

## 2. 词书清单 `list/word.local.json`（或 `word.json`）条目规范

往 `list/word.local.json`（若不存在则新建为数组 `[]`）追加一条对象；前端的 `fetchDictListJson` 会自动合并 `word.json` 与 `word.local.json`：

```json
{
  "id": "custom_cs_interview_2026",
  "enName": "CS Graduate Interview Core",
  "name": "计算机保研面试核心词",
  "description": "面向保研英语口语与专业课问答的高频术语与核心表达",
  "category": "个人定制",
  "tags": ["定制", "计算机"],
  "url": "Custom_CS_Interview.json",
  "length": 2,
  "language": "en",
  "translateLanguage": "zh-CN",
  "type": "word",
  "version": 1,
  "recommended": true,
  "cover": null,
  "hidden": false
}
```

**关键约束：**
1. `id` 全局唯一（推荐用描述性英文字符串，避免与数字 ID 冲突）。
2. `tags` **必须是非空字符串数组**（例如 `["定制"]`），否则词书选择页 `dict-list.vue` 分组遍历会异常。
3. `category` 建议复用现有分类之一（`中国考试` / `国际考试` / `通用英语` / `真实口语` / `个人定制`）。
4. `length` **必须严格等于** `<url>` 文件内 JSON 数组的元素个数。
5. `url` 仅写文件名（如 `Custom_CS_Interview.json`），不要带 `../` 或前导斜杠。

---

## 3. 单词数据文件结构与最小模板

参考内置词典 `CET4_T.json` 与 `Emotion_Output.json`，每个词条为一个 JSON 对象：

```json
[
  {
    "word": "bottleneck",
    "phonetic0": "ˈbɒtlnek",
    "phonetic1": "ˈbɑːtlnek",
    "trans": [
      { "pos": "n.", "cn": "瓶颈；卡脖子的关键环节", "frequency": 2 },
      { "pos": "语境", "cn": "常用于汇报性能受限或项目阻塞点。", "frequency": 0 }
    ],
    "sentences": [
      { "c": "Database I/O turned out to be the main bottleneck.", "cn": "数据库读写最终成了主要性能瓶颈。" }
    ],
    "phrases": [
      { "c": "performance bottleneck", "cn": "性能瓶颈" }
    ],
    "synos": [
      { "pos": "近义", "cn": "阻塞/限制", "ws": ["constraint", "chokepoint"] }
    ],
    "relWords": { "root": "", "rels": [] },
    "etymology": []
  },
  {
    "word": "trade-off",
    "phonetic0": "ˈtreɪd ɒf",
    "phonetic1": "ˈtreɪd ɔːf",
    "trans": [
      { "pos": "n.", "cn": "权衡；取舍", "frequency": 2 }
    ],
    "sentences": [
      { "c": "There is always a trade-off between latency and accuracy.", "cn": "延迟和准确率之间总需要权衡取舍。" }
    ],
    "phrases": [
      { "c": "make a trade-off", "cn": "做出取舍" }
    ],
    "synos": [],
    "relWords": { "root": "", "rels": [] },
    "etymology": []
  }
]
```

**字段说明：**
- `word`（必填）：非空英文单词或短语。
- `phonetic0` / `phonetic1`：英式 / 美式音标（不带外层斜杠 `/`；若不确定请查阅已有字典或留空，不要编造）。
- `trans`（必填，非空数组）：每项含 `{ pos, cn, frequency }`。
  - **核心义与次要义折叠规则**：`frequency: 2`（或 `1`）会大字优先展示；`frequency: 0` 会自动折叠为“延伸/次要释义”，请合理标记，不要把冷门义也标成高频。
- `sentences`：推荐每词 1–2 条例句 `{ c, cn }`，贴合用户的目标场景。
- `phrases`、`synos`、`relWords`、`etymology`：可选但保留空数组 `[]` / `{ "root": "", "rels": [] }` 可保持结构统一；词根卡片优先读取全局 `word_roots.json`，只有专有词源才需要填 `etymology`。

---

## 4. 生成词书后的必做检查

```bash
node scripts/validate-custom.mjs --only dicts
# 或便携版：
node validate-custom.mjs --only dicts
```

确认输出 `- dicts    PASS (... errors=0)` 后，让用户刷新 TypeScene 进入「单词 → 更换词书」即可看到新词库。
