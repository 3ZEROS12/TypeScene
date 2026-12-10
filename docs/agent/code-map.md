# TypeScene 源码架构索引（Source Code Map）

> 本手册 **仅适用于存在 `app/`、`nuxt.config.ts` 的源码仓库**；若面对解压后的绿色便携版（无源码），请改用 `docs/agent/dicts.md`、`scenes.md`、`settings.md` 提供的 JSON 热生效接口。

---

## 1. 按定制需求定位代码文件

| 我想改什么 | 核心源码文件 | 关键函数 / 组件说明 |
| :--- | :--- | :--- |
| **三套护眼主题色板 / CSS 变量** | `app/core/hooks/theme.ts`<br>`app/assets/css/main.scss` | `THEME_OPTIONS` 定义暖纸白/灰绿/柔雾深炭色值；`html.paper` / `html.sage` / `html.dark` CSS 变量 |
| **导航栏、布局与全局弹窗** | `app/layouts/default.vue`<br>`app/pages/index.vue` | 左侧边栏、主题切换入口；极简 `type___` 欢迎页及像素玫瑰徽标 |
| **单词释义折叠与卡片展示** | `app/components/word/TranslationList.vue`<br>`app/components/word/TypeWord.vue`<br>`app/components/word/WordRootCard.vue` | 高频义大字优先 + 次要义折叠；说文构词拆解与同族词点击查词 |
| **说文词根数据与跨词书匹配** | `app/core/utils/wordRoots.ts`<br>`app/core/utils/wordLookup.ts`<br>`scripts/build-word-roots.py` | 词根规则、前缀后缀拆分与 `lookup_index.json` 离线检索（`AppEnv.CAN_REQUEST` 离线保护） |
| **文章行间生僻词微注** | `app/core/utils/articleGlossary.ts`<br>`app/components/article/TypingArticle.vue` | 生僻词筛选与淡色行间注；`SCENE_CONTEXT_GLOSS_OVERRIDES` 场景上下文词义纠偏 |
| **情景剧场核心逻辑与自建合并** | `app/core/utils/scenes.ts` | `CampusScene` 类型、`loadCampusScenes()`（内置 + `custom_scenes.json`）、`resolveSceneOutcome()` |
| **情景剧场交互、跳过与公式卡** | `app/pages/(scenes)/scenes.vue`<br>`app/pages/(scenes)/practice-scene/[id].vue`<br>`app/components/scenes/ScenePhraseDrill.vue` | 场景大厅、4–5 轮分支实战（`直发`/快捷键/撤回/竖排进度胶囊/公式换词卡）与素材本速刷 |
| **Built-in 10 幕场景生成脚本** | `scripts/build-campus-scenes.py`<br>`scripts/scene_data/` | 场景剧本源码与可泛化句式数据；改完后跑 `python scripts/build-campus-scenes.py --verify` |
| **设置项定义与外部热覆盖** | `app/core/stores/setting.ts`<br>`app/core/utils/userSettingsOverride.ts`<br>`app/core/composables/useInit.ts` | `SettingState` 默认值；白名单外部配置合并；启动初始化流程 |
| **设置页面与练习中就地弹窗** | `app/pages/setting.vue`<br>`app/components/setting/SettingDialog.vue`<br>`app/components/setting/SceneSetting.vue` | 全部设置 Tab 与单词/文章/情景练习侧边栏就地弹窗 |
| **快捷键映射与环境常量** | `app/core/config/env.ts`<br>`app/core/types/enum.ts` | `DefaultShortcutKeyMap`、`ShortcutKey`、`APP_NAME` |
| **帮助页与 Agent 示例提示词** | `app/pages/help.vue` | 模块用法说明、一键复制 Agent 定制指令卡片 |
| **本地服务与 Windows 便携打包** | `scripts/serve.mjs`<br>`scripts/portable/TypeSceneLauncher.cs`<br>`scripts/build-portable.ps1` | 零依赖 HTTP 服务（优先直读 `public/dicts`, `/list`, `/config`）；便携版桌面壳 |

---

## 2. 源码修改后的标准验证流程

```bash
# 1. 类型检查（目标：0 errors）
npx nuxt typecheck

# 2. 若改动涉及自定义数据或配置文件
node scripts/validate-custom.mjs --all-scenes

# 3. 静态站点生成（输出到 .output/public/，供 serve.mjs 与便携打包使用）
pnpm run generate

# 4. 本地静态预览（端口默认 5567，可用 PORT 环境变量覆盖）
node scripts/serve.mjs
```
