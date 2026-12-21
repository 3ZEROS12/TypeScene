<div align="center">

<img src="./public/favicon.svg" width="72" height="72" alt="TypeScene logo" />

<h1>TypeScene</h1>

<p><strong>打字学英语的离线工具，内置 FSRS-6 曲线与情景盲打</strong></p>
<p>基于 TypeWords（GPL-3.0）重构 · 提供在线 PWA 与免环境 Windows 便携版 · 词根拆解、长文行间注词与 AI Agent 免编译定制</p>

<p>
  <a href="https://3zeros12.github.io/TypeScene/">
    <img src="https://img.shields.io/badge/%E5%9C%A8%E7%BA%BF%E4%BD%93%E9%AA%8C-GitHub%20Pages%20PWA-2E7D6F?style=for-the-badge" alt="在线体验 GitHub Pages PWA" />
  </a>
  <a href="https://github.com/3ZEROS12/TypeScene/releases/latest">
    <img src="https://img.shields.io/badge/%E4%B8%8B%E8%BD%BD-Windows%20%E7%BB%BF%E8%89%B2%E4%BE%BF%E6%90%BA%E7%89%88-1E3A5F?style=for-the-badge" alt="下载 Windows 绿色便携版" />
  </a>
</p>

[![Release](https://img.shields.io/github/v/release/3ZEROS12/TypeScene?style=flat-square&color=2E7D6F)](https://github.com/3ZEROS12/TypeScene/releases/latest)
[![在线体验](https://img.shields.io/badge/在线体验-GitHub%20Pages-2E7D6F?style=flat-square)](https://3zeros12.github.io/TypeScene/)
[![CI Check](https://github.com/3ZEROS12/TypeScene/actions/workflows/ci.yml/badge.svg)](https://github.com/3ZEROS12/TypeScene/actions/workflows/ci.yml)
[![Deploy Pages](https://github.com/3ZEROS12/TypeScene/actions/workflows/deploy-pages.yml/badge.svg)](https://github.com/3ZEROS12/TypeScene/actions/workflows/deploy-pages.yml)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPL--3.0-4A5568?style=flat-square)](./LICENSE)
[![Stack: Nuxt 4 + Vue 3](https://img.shields.io/badge/Nuxt%204-Vue%203-3A847F?style=flat-square)](./package.json)

<p>
  <a href="#为什么选-typescene对比原版-typewords">为什么选 TypeScene</a> ·
  <a href="#界面预览">界面预览</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#核心功能">核心功能</a> ·
  <a href="#ai-agent-免编译定制">AI Agent 定制</a> ·
  <a href="#随仓数据与参与共建">共建与致谢</a>
</p>

</div>

---

## 为什么选 TypeScene？（对比原版 TypeWords）

如果你喜欢 **TypeWords** 用键盘打字记单词的手感，却常常在真实刷词时碰到这些卡点：**记忆曲线按分钟乱跳导致反复弹窗、词书乱序刷新或隔天就还原回 A-Z、读长文章遇生词得来回查字典、敲完了单词真遇到事还是张不开嘴、不想自己折腾 Node 环境编译**——TypeScene 围绕这些痛点做了重构：

| 对比维度 | 原版 `TypeWords` | 重构版 `TypeScene`（基于 [zyronon/TypeWords](https://github.com/zyronon/TypeWords) GPL-3.0） |
| :--- | :--- | :--- |
| **记忆曲线与复习调度** | 启用分钟级短时步长且关闭抖动；`/fsrs` 路由缺失；未按遗忘风险排序 | **重写 FSRS-6 科学记忆曲线（Anki / 墨墨同款开源算法）**：按天稳定调度 + 防雪崩抖动 + 按提取概率 `R` 优先复习最濒临遗忘的词 + 新增 **`/fsrs` 7 天复习规划页** + 自测新增「模糊」档 |
| **真乱序与单词测试** | 词书乱序刷新或隔天容易还原；测试页直接全库开考且缺少错词复盘 | **刷新不还原真乱序**（固定本地随机种子持久化）与默认 5 词一组乱序即拼（支持 `3 / 5 / 7 / 10` 词可调）；重写 `words-test` 测试页，支持考前自选范围/题量、每轮真洗牌、`1–4` / `A–D` 全键盘作答（Windows 中文输入法下直接触发，`Space`/`Enter` 切题，`R` 复读）、错词重测并回写 FSRS |
| **真实场景口语盲打** | 侧重单词与课文跟打，缺少贴近生活冲突的情绪开口训练 | 新增 **10 幕真实场景口语盲打**（冷静/反讽/硬气/粗口四档语气分支、双指标多结局、字面直译对照与可泛化换词句式）+ **200 词情绪输出词典** |
| **释义分层、词根与行间微注** | 全部释义平权堆叠，词根较浅；文章遇生词需手动逐词点查 | **高频常见义大字置顶** + 冷门义折叠；**5,514 词高频词根拆解**与跨词书同族线索直接展示在释义下方；文章提供三档行间生词微注密度（默认贴合初中+「标准辅助」，可选高频全注/仅进阶词）及按语境词性校准的释义 |
| **开箱即用与护眼外观** | 默认自行克隆源码运行，冷白/强对比夜间模式；首页含推广弹窗 | 提供 **Windows 解压即用便携版（双击 `TypeScene.exe` 免装环境）** 与 **在线 PWA**；**护眼灰绿（默认）/ 暖纸白 / 柔雾深炭**三色与默认自动收起的左侧导航栏；零广告零弹窗，启动直达上次学习 |
| **AI Agent 免编译定制** | 扩展词书、界面和场景需修改前端代码后重新构建 | 内置 `AGENTS.md`、热加载配置 `user-settings.json` 与情景模板 `custom_scenes.json`，交给常用 AI Agent 改完 JSON 刷新即生效 |

---

## 界面预览

| FSRS-6 科学记忆曲线看板（Anki / 墨墨同款算法） | 真实场景口语盲打 · 四档语气分支 |
| :---: | :---: |
| ![FSRS-6 记忆曲线与复习规划看板](./docs/screenshots/fsrs-planner.png) | ![情景实战对话与分支](./docs/screenshots/scene-dialogue.png) |
| **高频释义置顶与 5,514 词根拆解** | **文章精读 · 行间淡色生词提示** |
| ![单词练习与词根拆解卡](./docs/screenshots/word-roots.png) | ![文章行间生僻词微注](./docs/screenshots/article-gloss.png) |
| **场景复盘 · 直译对照与可换词公式** | **单词测试 · 自选范围与真乱序** |
| ![情景结局与表达对照](./docs/screenshots/scene-ending.png) | ![单词测试配置页](./docs/screenshots/words-test.png) |

---

## 快速开始

### 1. 零配置直接使用（推荐）

- **浏览器在线使用（PWA）**：直接打开 [**https://3zeros12.github.io/TypeScene/**](https://3zeros12.github.io/TypeScene/)，点击浏览器地址栏「安装应用」即可作为桌面独立窗口离线运行，学习进度默认保存在本机浏览器。
- **Windows 绿色便携版（免装 Node.js）**：前往 [**Releases**](https://github.com/3ZEROS12/TypeScene/releases/latest) 下载 `TypeScene-win-portable.zip`，解压后双击 **`TypeScene.exe`** 自动打开独立窗口；关闭窗口后可在右下角系统托盘一键唤起。

### 2. 本地源码运行与打包

环境要求：Node.js 22+、pnpm 10+。

```bash
pnpm install
pnpm run dev        # 启动本地开发服务 (http://localhost:5567)
pnpm run check      # 类型检查与数据连通性校验
pnpm run generate   # 导出静态站点到 .output/public
```

<details>
<summary>Windows 无黑窗独立启动与绿色便携版自打包命令</summary>

生成 `.output/public` 后，可在仓库根目录执行：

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

## 核心功能

### 1. FSRS-6 科学记忆曲线（Anki / 墨墨同款开源算法）与真乱序测试

- **告别分钟级折腾，按天稳定调度**：默认关闭分钟级短时步长干扰（`enable_short_term = false`），开启防雪崩随机抖动（`enable_fuzz = true`）；新词首次 0 错进入「良好」（约 2–3 天后巩固），进入复习轮后 0 错才判「简单」；当日待复习超出上限时，按提取概率 `R` 由低到高优先抽出最容易忘记的单词。
- **自测四档回忆反馈与 `/fsrs` 规划页**：复习自测支持「我认识 [1] / 模糊 [4] / 不认识 [2] / 已掌握 [3]」四档评价；新增 `/fsrs` 记忆曲线看板，清晰查看已跟踪词数、今日待复习与逾期统计、未来 7 天复习分布柱状图及单卡记忆重置。
- **刷新不还原的持久真乱序 & 全键盘测试重练**：词书切换「持久乱序」后写入本机固定种子，刷新页面或隔天重开都会稳住相同的随机词序（可随时换新种子洗牌）；`words-test` 支持考前自选「已学单词 / 今日到期复习 / 整本词典」与题量，每轮真洗牌出题，答题支持 `1–4` / `A–D` 全键盘直选（Windows 中文输入法下也能直接触发，`Space`/`Enter` 切下一题，`R` 复读发音），交卷后展示正确率成绩单、一键只重测错词并可选回写 FSRS。

### 2. 高频释义置顶与 5,514 词根拆解联动

- **高频主干义大字置顶**：按词频切分释义层级，常见核心含义居中放大展示，冷门延伸义自动折叠收起，不再为了找一个常用意思从头扫到底。
- **5,514 词根拆解与跨词书联动**：整理 597 组词根索引（`word_roots.json`）与 276 词《说文解字》主题词书（`WPME_Roots.json`），拆解结构与同族词直接展现在释义下方；在任意词书学到相关词时，页面触发「命中核心词族 · 同组词提醒栏」。
- **精简新词学习流与可调分组即拼**：默认开启 `streamlinedNewWordFlow`，跟写 5 词即拼（默认分组乱序测试，每组词数支持 `3 / 5 / 7 / 10` 可调）后直接进入默写，也可在设置页随时切回原版七步流。

### 3. 真实场景口语盲打与 200 词情绪词典

- **4 档语气分支盲打开口**：内置 10 幕 4–5 轮校园与日常交锋，每轮给出「冷静克制 / 阴阳反讽 / 硬气轻躁 / 暴躁粗口」四条表达路线，敲首字母锁定后打完英文整句（或切换挖空/盲打）才算发声，把真话练成脱口而出的肌肉记忆。
- **直译对照与可泛化换词公式**：引入「火药味 / 筹码」双维推演多结局（含谈崩或吃亏结局）；每条表达配套「实际想说的话 + 字面直译 + 句式公式与换词示例」，练完自动沉淀进「我的素材本」支持空格盲打速刷，另附 **200 词条情绪输出词典**（`Emotion_Output.json`）。

> [!NOTE]
> 情景实战与情绪词典收录了贴近真实冲突的口语粗口表达，「暴躁粗口」档**默认开启**。如需在课堂、办公或公共场合演示，可在 **「设置 → 情景实战」** 关闭「显示强粗口表达」（`sceneAllowProfane`），候选台词与素材本速刷会立即隐藏该档位。

### 4. 文章精读 · 行间淡色生词提示与本机查词

- **不打断阅读视线的行间微注**：依托约 2 万词本机查词索引（MIT 许可 ECDICT 重建），提供三档注释密度（默认「标准辅助」仅过滤约 600 个基础常用词，贴合初中+阅读；也可切换「高频全注」或「仅进阶词（四六级+）」），并按上下文词性优先匹配常用释义，在文章上下两行缝隙间轻度标注生词首义（`articleExtension`），读长文章不用频频切出去查词。
- **正文单词点击即查**：文章正文与情景对话里的任意英文词支持直接点击弹窗查词，本地索引即时返回音标与释义，未收录词附带必应 / 金山词霸 / 有道外链切换。

### 5. 纸墨护眼主题与零干扰启动

- **低对比度纸墨三色与收起式导航**：默认 **护眼灰绿**（`#ECF2EC`），另提供 **暖纸白**（`#F5F2EB`）与低眩光 **柔雾深炭**（`#17191C`）；左侧导航栏默认自动收起，鼠标移入展开（可在设置中常驻固定）。
- **无打扰启动**：极简 `type___` 欢迎页默认直达「继续上次学习」；移除外部统计脚本、推广弹窗、扫码弹框与网盘群聊导流。

---

## AI Agent 免编译定制

TypeScene 不在页面里强塞调用第三方 API 的聊天窗，而是将源码目录与便携版目录都做成对外部 AI Agent（Claude Code、Cursor、Codex、Antigravity、Gemini CLI 等）友好的规范工程。把目录与 [`AGENTS.md`](./AGENTS.md) 交给你的 Agent，改完刷新浏览器即可生效：

| 定制需求 | 写入位置 | 验证方式 |
| :--- | :--- | :--- |
| 新增个人专业 / 考试词书 | `public/dicts/en/word/` + `public/list/word.local.json` | `node scripts/validate-custom.mjs --only dicts` |
| 把真实经历写成情景剧本 | `public/dicts/en/scenes/custom_scenes.json` | `node scripts/validate-custom.mjs --only scenes` |
| 调整配色、字号、快捷键与粗口过滤 | `public/config/user-settings.json` | `node scripts/validate-custom.mjs --only settings` |

> 常用自然语言提示词模板可在软件内的 **「帮助」** 页面一键复制。

---

## 随仓数据与参与共建

<details>
<summary>随仓数据清单、版权边界与已知限制</summary>

- **开源与私有用书分轨**：GNU GPL v3.0 仅覆盖软件代码与本项目原创内容。公开仓库与公开发行包仅随附原创情景（10 幕）、情绪词典（200 词）、词根库（5,514 词）、7 本自编文章与上游原有基础示例（`CET4_T`、`NCE_1`），**不包含任何商业出版词书、教材原文或付费音频**。自用合法词库请挂载在未追踪的叠加清单 `list/*.local.json`（由 `app/core/utils/dictList.ts` 自动合并），详见 [`docs/DATA_SOURCES.md`](./docs/DATA_SOURCES.md)。
- **外部联网边界**：唯一外部联网请求为单词与例句发音调用有道在线语音接口（`dict.youdao.com/dictvoice`）。无账号强制登录、无行为追踪，进度默认保存在本机浏览器 IndexedDB / localStorage（支持「设置 → 数据与备份」导出 `.zip`/`.json` 备份；存储键保留 `type-words-*` / `typing-word-*` 以兼容上游旧存档）。
- **查词索引来源说明**：公开仓库附带的精简索引 `lookup_index.json`（仅保留词头、音标与简短释义，已剥离例句与短语）已完全基于 MIT 许可的 [ECDICT](https://github.com/skywind3000/ECDICT) 重建，并合并仓库自有词库与人工校准的高频多义词释义表，不再包含受版权限制的第三方词书内容。
- **便携版平台**：单文件启动器（`TypeScene.exe`）仅针对 Windows 提供；macOS / Linux 用户可直接使用在线 PWA 或本地 `pnpm run generate` + `node scripts/serve.mjs`。

</details>

- **情景剧本投稿与讨论**：欢迎通过 [情景投稿 Issue 模板](https://github.com/3ZEROS12/TypeScene/issues/new?template=scene_submission.yml) 提交你设计的真实交锋剧本，或在 [GitHub Discussions](https://github.com/3ZEROS12/TypeScene/discussions) 反馈建议；审校合入主库后将保留你的署名，规范详见 [`CONTRIBUTING.md`](./CONTRIBUTING.md) 与 [`CODE_OF_CONDUCT.md`](./CODE_OF_CONDUCT.md)。
- **致谢上游**：本项目基于 [zyronon/TypeWords](https://github.com/zyronon/TypeWords)（提交 `1bcc2a2`）重构，感谢原作者 **zyronon** 与上游全体贡献者的开源铺路。
- **开源协议**：依据上游许可证要求，本项目继续以 **[GNU General Public License v3.0](./LICENSE)** 发布，修改声明见 [`NOTICE`](./NOTICE)。
