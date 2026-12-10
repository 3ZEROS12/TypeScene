<div align="center">

<img src="./public/favicon.svg" width="72" height="72" alt="TypeScene logo" />

<h1>TypeScene</h1>

<p>纸墨护眼 · 说文构词 · 行间微注 · 情绪词典与动态情景实战 · AI Agent 免编译定制</p>
<p>基于 <a href="https://github.com/zyronon/TypeWords">zyronon/TypeWords</a>（GNU GPL v3.0）深度重构的本地优先英语学习工具</p>

[![Release](https://img.shields.io/github/v/release/3ZEROS12/TypeScene?style=flat-square&color=2E7D6F)](https://github.com/3ZEROS12/TypeScene/releases/latest)
[![在线体验](https://img.shields.io/badge/在线体验-GitHub%20Pages-2E7D6F?style=flat-square)](https://3zeros12.github.io/TypeScene/)
[![CI Check](https://github.com/3ZEROS12/TypeScene/actions/workflows/ci.yml/badge.svg)](https://github.com/3ZEROS12/TypeScene/actions/workflows/ci.yml)
[![Deploy Pages](https://github.com/3ZEROS12/TypeScene/actions/workflows/deploy-pages.yml/badge.svg)](https://github.com/3ZEROS12/TypeScene/actions/workflows/deploy-pages.yml)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPL--3.0-4A5568?style=flat-square)](./LICENSE)
[![Stack: Nuxt 4 + Vue 3](https://img.shields.io/badge/Nuxt%204-Vue%203-3A847F?style=flat-square)](./package.json)

<p>
  <a href="#界面预览">界面预览</a> ·
  <a href="#核心功能">核心功能</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#ai-agent-免编译定制">AI Agent 定制</a> ·
  <a href="#设计动机与对比">设计动机与对比</a> ·
  <a href="#参与共建与致谢">参与共建</a>
</p>

</div>

---

## 界面预览

| 单词 · 说文构词平铺 | 文章 · 行间生僻词微注 |
| :---: | :---: |
| ![单词练习与说文构词卡](./docs/screenshots/word-roots.png) | ![文章行间生僻词微注](./docs/screenshots/article-gloss.png) |
| **情景实战 · 四档语气与盲打分支** | **情景结算 · 直译对照与可泛化公式** |
| ![情景实战对话与分支](./docs/screenshots/scene-dialogue.png) | ![情景结局与表达对照](./docs/screenshots/scene-ending.png) |

---

## 核心功能

### 1. 词义层级与说文构词联动

**高频主干义大字置顶，词根拆解与跨词书同族线索直接在释义下方平铺展开。**

- 按词频切分释义层级，常用义居中放大，低频延伸义自动折叠，不必为找常用意思扫完整屏。
- 整理 597 组词根、覆盖 **5,514 词**的构词索引（`word_roots.json`）与 276 词《说文解字》主题词书（`WPME_Roots.json`），直接平铺展示在释义下方；在任意词书学习时命中同族词，页面弹出「命中核心词族 · 同组词提醒栏」。
- 默认启用精简新词流（`streamlinedNewWordFlow`：跟写 7 词即拼后直入默写），省去重复听写步骤；习惯原版七步流的用户可在设置中切回。

### 2. 文章行间微注与本地查词

**长文行距间用极淡小字标注生僻词首义，段落内任意词条支持本机秒查。**

- 依托 8,476 词本地查词索引（含 3,158 个常见核心词作熟词过滤），自动在文章上下两行缝隙间标注进阶词与生僻词首义（`articleExtension`），既能辅助顺读长文，又不打断正文焦点。
- 文章正文与情景对话里的任意英文单词支持直接点击弹窗查词，本地索引即时返回释义与音标，未收录词提供必应 / 金山词霸 / 有道外链切换。

### 3. 情绪词典与动态情景实战

**跳过固定选择题，根据语气路线敲键盘打出整句，把情绪出口练成肌肉记忆。**

- 内置 10 幕 4–5 轮校园与日常交锋，每轮提供「冷静克制 / 阴阳反讽 / 硬气轻躁 / 暴躁粗口」四档分支，保留适度颜色对比以便快速扫读语气倾向；选定分支后须**敲首字母锁定并完整打出英文（或切换挖空 / 盲打）**才算发声，按 `Alt+1~4` 可直发，支持随时撤回或跳过。
- 引入「火药味 / 筹码」双指标推演多结局（含谈崩或吃亏结局）；每条地道表达同时提供「想要表达的意思 + 字面直译 + 可泛化句式公式与换词示例」（如 `Fuck + [借口 / 规则]`）。
- 练习中遇过的地道表达自动沉淀至「我的素材本」，支持星标与空格盲打速刷；另附独立 **200 词条情绪输出专题词典**（`Emotion_Output.json`）。

> [!NOTE]
> 情景实战与情绪词典收录了贴近真实冲突的口语粗口表达，「暴躁粗口」档**默认开启**。如需在课堂、办公或公共场合演示，可在 **「设置 → 情景实战」** 关闭「显示强粗口表达」（`sceneAllowProfane`），候选台词与素材本速刷会立即隐藏该档位。

### 4. 纸墨护眼主题与零干扰启动

**低对比度纸墨三色配极简入口，打开浏览器直接回到上次学习位置。**

- 提供三套低对比度主题：默认 **暖纸白**（`#F5F2EB` 底 / `#24221F` 炭墨字）、**护眼灰绿**（`#ECF2EC`）与低眩光 **柔雾深炭**（`#17191C` 底 / `#D8DCE2` 柔灰白）。
- 极简 `type___` 欢迎页默认直达「继续上次学习」；移除外部统计脚本、广告弹窗、扫码弹框与网盘导流，底部冗余常驻提示默认可收起。

---

## 快速开始

### 直接使用

- **在线体验（PWA）**：访问 [https://3zeros12.github.io/TypeScene/](https://3zeros12.github.io/TypeScene/)，支持浏览器「安装应用」作为桌面窗口离线使用，进度默认保存在本机浏览器。
- **Windows 绿色便携版**：前往 [Releases](https://github.com/3ZEROS12/TypeScene/releases/latest) 下载 `TypeScene-win-portable.zip`，解压后双击 `TypeScene.exe` 即可打开独立窗口，免装 Node.js。

### 本地源码运行

环境要求：Node.js 22+、pnpm 10+。

```bash
pnpm install
pnpm run dev        # 启动本地开发服务 (http://localhost:5567)
pnpm run check      # 类型检查与数据连通性校验
pnpm run generate   # 导出静态站点到 .output/public
```

<details>
<summary>Windows 独立无黑窗启动与绿色便携版打包命令</summary>

生成 `.output/public` 后，可在仓库根目录执行以下 PowerShell 命令：

```powershell
# 启动无控制台黑窗的本地独立窗口服务
wscript scripts/launch.vbs

# 停止本地独立窗口服务
wscript scripts/stop.vbs

# 打包 Windows 绿色便携版（输出到 release/TypeScene-win-portable.zip）
powershell -ExecutionPolicy Bypass -File scripts/build-portable.ps1 -Build
```

</details>

---

## AI Agent 免编译定制

TypeScene 不在页面里硬塞调用第三方 API 的聊天窗，而是将项目根目录与便携版根目录做成对外部 AI Agent（Claude Code、Cursor、Codex、Antigravity、Gemini CLI 等）友好的规范工程。把仓库目录和 [`AGENTS.md`](./AGENTS.md) 交给你的 Agent，改完刷新页面即可生效：

| 定制需求 | 写入位置 | 验证方式 |
| :--- | :--- | :--- |
| 新增个人专业 / 考试词书 | `public/dicts/en/word/` + `public/list/word.local.json` | `node scripts/validate-custom.mjs --only dicts` |
| 把真实经历写成情景剧本 | `public/dicts/en/scenes/custom_scenes.json` | `node scripts/validate-custom.mjs --only scenes` |
| 调整配色、字号、快捷键与粗口过滤 | `public/config/user-settings.json` | `node scripts/validate-custom.mjs --only settings` |

> 常用自然语言提示词模板可在软件内的 **「帮助」** 页面一键复制。

---

## 设计动机与对比

<details>
<summary>为什么基于 TypeWords 做这轮重构？（5 处真实使用卡点）</summary>

在真实使用原版 TypeWords 刷词与练文章的过程中，以下五处卡点促成了这轮重构：

1. **单词页释义混乱**：高频常用义与冷门偏僻义混排，读《英语说文解字》时能串联起来的词根与同族词覆盖有限，且藏在二次点击弹窗里；底部常驻提示栏挤占版面，长例句容易被压出可视区。
2. **文章阅读视线频繁跳出**：遇到生词只能移开鼠标逐个查词，缺少在上下两行缝隙间轻度提示首义的辅助层。
3. **缺少真实语境下的情绪输出**：课本式客套对话无法应对着急、争执、维权等真实现场（例如骑车遇到横穿马路急刹车摔倒），常规选择题也练不出敲出整句的肌肉记忆。
4. **长时间学习的视觉与首页干扰**：冷白底与过强对比度的夜间模式久看累眼；首页的营销落地页、问卷、网盘和群聊入口打断学习心流。
5. **需要高度个性化但克制功能膨胀**：每个人的专业词汇、生活场景与键位习惯不同，把说明书、热加载接口和校验脚本交给用户自选的 AI Agent，比软件内置固定对话窗更轻便可控。

</details>

<details>
<summary>与上游 TypeWords 的 6 维核心差异对照表</summary>

| 维度 | 上游 `TypeWords` | 本项目 `TypeScene` |
| :--- | :--- | :--- |
| **视觉与落地页** | 偏高对比白 / 暗色，首页含推广与问卷入口 | 暖纸白 / 护眼灰绿 / 柔雾深炭三主题；极简 `type___` 欢迎页，默认续学直达 |
| **释义与构词** | 全部释义平权堆叠，词根覆盖较浅且多级折叠 | 核心义大字置顶 + 次要义折叠；5,514 词说文构词平铺 + 跨词书同族提醒栏 |
| **长文阅读** | 生词需手动鼠标点击逐词查询 | 行间浅色生僻词微注自动贴合行距 + 本地 8,476 词索引点词即查 |
| **口语输出训练** | 侧重单词与课文机械跟打 | 10 幕 4–5 轮动态情景剧场（4 档语气 + 盲打输入 + 句式公式 + 200 词情绪词典） |
| **个人定制方案** | 需修改前端源码并重新构建 | 原生配备 `AGENTS.md` 手册、`custom_scenes.json` 与 `user-settings.json` 热生效入口 |
| **运行与分发** | 以网页版和本地构建运行为主 | 提供独立 GitHub Pages PWA、`serve.mjs` 独立窗口与 Windows 绿色便携打包脚本 |

</details>

<details>
<summary>随仓数据、版权边界与已知限制</summary>

- **开源与私有用书分轨**：GNU GPL v3.0 只覆盖软件代码与本项目原创学习内容。公开仓库与公开发行包仅随附原创情景（10 幕）、情绪词典（200 词）、词根库（5,514 词）、7 本自编文章与上游原有的基础示例（`CET4_T`、`NCE_1`），**不包含任何商业出版词书、教材原文或付费音频**。合法自用的本地词库可挂载在未追踪的叠加清单 `list/*.local.json` 中（`app/core/utils/dictList.ts` 自动读取合并），详细清单与导入方法见 [`docs/DATA_SOURCES.md`](./docs/DATA_SOURCES.md)。
- **外部联网边界**：唯一外部联网请求为单词与例句发音调用有道在线语音接口（`dict.youdao.com/dictvoice`）。无账号体系、无行为统计、无云端强制同步，进度与素材本默认保存在本机浏览器中（支持「设置 → 数据管理」导出备份；存储键保留 `type-words-*` / `typing-word-*` 以兼容上游历史数据）。
- **查词索引来源说明**：公开仓库附带的精简索引 `lookup_index.json`（已剥离例句和短语，仅保留词头、音标与简短释义）整理自前期本地词库，后续版本计划切换为基于 MIT 许可的 [ECDICT](https://github.com/skywind3000/ECDICT) 重新生成。
- **便携版平台**：单文件启动器（`TypeScene.exe`）仅针对 Windows 提供；macOS / Linux 用户可使用在线 PWA 或本地 `pnpm run generate` + `node scripts/serve.mjs`。

</details>

---

## 参与共建与致谢

- **投稿与交流**：欢迎通过 [情景投稿 Issue 模板](https://github.com/3ZEROS12/TypeScene/issues/new?template=scene_submission.yml) 提交你用 AI Agent 生成的真实交锋剧本，或在 [GitHub Discussions](https://github.com/3ZEROS12/TypeScene/discussions) 交流创意；审校合入主库后将保留你的署名，提交规范与行为准则见 [`CONTRIBUTING.md`](./CONTRIBUTING.md) 与 [`CODE_OF_CONDUCT.md`](./CODE_OF_CONDUCT.md)。
- **致谢上游**：本项目基于 [zyronon/TypeWords](https://github.com/zyronon/TypeWords)（提交 `1bcc2a2`）重构，在此感谢原作者 **zyronon** 与上游全体贡献者的开源铺路。
- **开源协议**：依据上游许可证要求，本项目继续以 **[GNU General Public License v3.0](./LICENSE)** 发布，具体修改声明见 [`NOTICE`](./NOTICE)。
