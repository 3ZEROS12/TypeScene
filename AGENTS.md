# TypeScene（`type___`）— AI Agent 定制说明书

本文件面向帮助用户定制 **TypeScene** 的外部 AI Agent（如 Claude Code、Cursor、Codex、Antigravity、Gemini CLI）。
当用户提出“配一本词库 / 把文章生词做成词书 / 创建一个新情景剧场 / 把软件调成某种护眼或练习模式 / 修改某处界面与交互”时，按下方路由表只读取对应子手册，改完后必须运行校验命令。

---

## 1. 先识别你面对的是「源码仓」还是「Windows 绿色便携版」

两套目录共享同一套热生效数据结构，只有数据根目录位置与能否改代码不同：

| 运行形态 | 判断标志 | 数据根目录（`DATA_ROOT`） | 生效方式 | 能否修改 UI/Vue 源码 |
| :--- | :--- | :--- | :--- | :--- |
| **源码仓库** | 存在 `package.json`、`app/`、`public/` | `public/` | 改 `public/` 内文件后刷新浏览器即生效（`scripts/serve.mjs` 与 Vite 均优先直读）；改 `app/` 后需构建 | 可以（见 `docs/agent/code-map.md`） |
| **绿色便携版** | 存在 `TypeScene.exe` 与 `app/`，无 `package.json` | `app/` | 直接修改 `app/dicts/`、`app/list/`、`app/config/` 中的 JSON，用户刷新浏览器即热生效 | 不可改源码（无源码/构建链） |

> 绝对不要直接编辑源码仓中的 `.output/` 产物目录；若修改了 `app/` 源码，需执行构建命令重新生成 `.output/public/`。

---

## 2. 按需查阅路由表（只读当前任务需要的手册）

| 用户需求 | 必读手册 | 主要操作目标 |
| :--- | :--- | :--- |
| **配新词库 / 抽生词建词书** | [`docs/agent/dicts.md`](./docs/agent/dicts.md) | 写入 `<DATA_ROOT>/dicts/en/word/*.json` 并登记到 `list/word.local.json`（私人词书）或 `list/word.json` |
| **创建个人情景剧场 / 编写 PR 投稿场景** | [`docs/agent/scenes.md`](./docs/agent/scenes.md) | 写入 `<DATA_ROOT>/dicts/en/scenes/custom_scenes.json`（免覆盖热生效） |
| **用自然语言调整主题、开关、音效、字号与快捷键** | [`docs/agent/settings.md`](./docs/agent/settings.md) | 修改 `<DATA_ROOT>/config/user-settings.json` 并递增 `_revision`（含粗口开关 `sceneAllowProfane`） |
| **修改界面排版、主题色、词根规则、行间微注或打包逻辑** | [`docs/agent/code-map.md`](./docs/agent/code-map.md) | 仅源码仓：修改 `app/` 与 `scripts/` 后执行类型检查与静态生成 |

---

## 3. 通用红线与工程纪律

1. **离线优先与零追踪**：TypeScene 全部数据本地存储、默认断网可用（仅单词语音调用有道在线接口）；禁止引入外部分析脚本、统计埋点、强制登录弹窗、网盘/社群推广或硬编码 API Key。
2. **个人场景与私人词库走本地叠加层**：
   - 用户个人新建或定制的情景剧场**一律写入 `custom_scenes.json`**，不要直接改 `campus_scenes.json`，以免版本更新时被覆盖；前端会自动把 `custom_scenes.json` 合并排在列表最前面（允许同 `id` 覆盖内置场景）。
   - 如果词库来自私人整理的教材或受版权限制的商业出版物，**必须登记在 `list/word.local.json`**（已被 `.gitignore` 排除，不会污染 Git 仓库与 PR）；只有完全原创或可合法开源分发的词库才写入 `list/word.json`。
3. **外部配置走版本触发**：修改 `config/user-settings.json` 时**必须变更 `_revision`**（例如 `0 -> 1` 或时间戳字符串），且只写 `docs/agent/settings.md` 白名单内的字段；这样既能热生效，又不会覆盖用户后续在界面里手动改动的设置。
4. **词书清单必填 `tags` 与准确 `length`**：往 `list/word.json` 追加词书时，`tags` 必须是非空字符串数组（`dict-list.vue` 会遍历 `tags` 分组），`length` 必须严格等于词条数组长度。
5. **只陈述你亲眼验证过的结果**：修改完成后，务必运行校验脚本并真实检查输出后再向用户汇报。

---

## 4. 改完必跑的校验与构建命令

```bash
# 1. 必跑：校验词库、自建场景连通性与外部设置白名单（源码仓 & 便携版均支持，仅需 Node.js）
node scripts/validate-custom.mjs

# 便携版根目录（脚本就在根目录）运行：
node validate-custom.mjs

# 若修改了内置场景或需要全量检查 10 幕内置情景：
node scripts/validate-custom.mjs --all-scenes
```

仅当修改了 `app/` 源码时额外执行（源码仓）：

```bash
npx nuxt typecheck
pnpm run generate
```

> 本地静态预览服务在 `PORT=5567 node scripts/serve.mjs`（便携版双击 `TypeScene.exe` 即可）。
