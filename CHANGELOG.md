# 更新日志（Changelog）

本文件记录 TypeScene 基于 `zyronon/TypeWords@1bcc2a2` 重构以来的版本变化。

## [1.1.1] - 2026-12-10

### 纯简体中文界面锁定与历史冗余清理
- **锁定纯简体中文，修复英文/中文混杂**：移除顶栏残缺的多语言切换入口（`文A`）、清理 13 份半成品语言包及 `i18n.xlsx`（约 1 MB），并在客户端初始化时清除遗留 `i18n_redirected` Cookie，消除设置页、侧边栏等处中英文混杂问题。
- **清理已废除的上游残留文件**：删除不再使用的 `doc` / `feedback` / `about` 跳转页与未引用组件（`ResourceCard`、`CollectNotice`、`MigrateDialog`、`IeDialog`、`WordFailedTable`、`List`、`channel-icons/Github`、`.dockerignore`）及冗余常量类型。
- **仓库地址与语言统计调整**：GitHub 仓库重命名为 `3ZEROS12/TypeWords-Scene`（应用内名称、`TypeScene.exe` 与便携包保持 `TypeScene` 不变），同步更新 README 与 GitHub Pages 链接，并在 `.gitattributes` 排除构建辅助 `.py` 脚本以恢复准确的项目主语言统计。

## [1.1.0] - 2026-12-10

### FSRS-6 科学记忆曲线（Anki / 墨墨同款开源算法）、持久乱序与测试重练机制
- **FSRS-6 调度与遗忘风险优先队列**：校准默认错误阈值（`0 / 1 / 3`）、关闭分钟级短时步长（`enable_short_term = false`）并启用防雪崩随机抖动（`enable_fuzz = true`）；新词全对封顶计入 `Good`（2–3 天后巩固），进入复习轮后 0 错才判 `Easy`；每日到期复习超出上限时，按提取概率 $R$ 由低到高优先安排最濒临遗忘的单词，并在设置页提供「恢复推荐参数」。
- **自测四档回忆反馈**：在自测模式加入 **「模糊」（快捷键 `4`）**，按 `Rating.Hard` 计入复习间隔并展开释义例句，但不直接塞入错词本。
- **新增 `/fsrs` 记忆曲线与复习规划页**：修复原入口 404，支持全部/当前词书切换，直观查看已跟踪词数、今日待复习与逾期词数、长期稳固词、平均提取概率 $R$、未来 7 天复习分布图及单卡重置。
- **种子化持久乱序（修复 `#166`）**：为词书新增 `wordOrderMode` 与 `shuffleSeed` 持久化字段，在 `/words` 与 `/dict` 支持一键切换「顺序 / 持久乱序」及重新洗牌，刷新或跨天重载均保持相同乱序；并修复直接刷新 `/dict` 触发空请求报错的问题。
- **重构单词测试与抽查范围**：`words-test` 新增考前配置卡（已学词 / 今日到期 / 整本词典，10 / 20 / 50 / 全部）、每轮真洗牌、结算成绩单与错词重测及 FSRS 回写；修复 `ShufflePracticeSettingDialog` 范围计数少算 1 个词的 off-by-one 问题。

### 上游高频痛点与学习体验修复
- **词形还原与遮罩完善**：增强文章与情景点击查词的不规则词形及后缀归并匹配，避免高亮遮罩漏词或 HTML 标签转义异常。
- **输入防抖、标点容错与听写提示修复**：优化文章/句子练习防抖与标点容错，修复自测快速打字误判，并完善听写提示链条（`DictationReveal`）。
- **TTS 弹窗治理与配置校验**：收敛冗余音频报错弹窗频率，强化外部 `user-settings.json` 白名单校验，保障免编译配置稳定性。

## [1.0.0] - 2026-12-10

### 护眼外观与启动体验
- 新增三套经过低对比度光学校准的主题：**暖纸白**（默认 `#F5F2EB`）、**护眼灰绿**（`#ECF2EC`）与**柔雾深炭**（`#17191C`）。
- 将原营销落地页改为极简 `type___` 欢迎页，并支持「继续上次学习 / 词库 / 文章 / 情景 / 欢迎页」五种启动策略自由切换。
- 清理原版内置的外部统计脚本、广告导流横幅、小程序码弹窗、网盘与群聊引导。

### 词义层级与说文构词系统
- 词条卡片按 `frequency` 分层：核心释义大字置顶展示，低频与延伸释义默认折叠按需展开。
- 新增 **5,514 词 / 597 词根**构词索引（`word_roots.json`）与 **276 词**《说文解字》主题线索词书（`WPME_Roots.json`），将词根拆解、前缀派生与「命中核心词族 · 同组词提醒栏」统一平铺在同一词卡中。
- 精简新词学习流：跟写 7 词完成即拼后直接进入默写（`streamlinedNewWordFlow`），保留完整拼写/听写模式自由切换。

### 文章阅读行间微注与本地查词
- 新增文章段落行间生僻词浅色微注（`articleExtension`），基于 3,158 个常用核心词自动过滤高熟词，不打断连续阅读视线。
- 支持文章与情景英文句内点击查词弹窗，优先使用本机 `lookup_index.json`（8,476 词）秒级弹出，未命中时提供必应/金山词霸/有道外链检索。

### 情绪词典与真实场景口语盲打
- 新增 **200 词条**情绪输出专题词典（`Emotion_Output.json`），标注适用语域、冒犯分级与安全替代表达。
- 新增 **10 幕** 4–5 轮真实情景剧场（覆盖校园、学业职场、生活消费三类），采用「敲首字母锁定路线并盲打触发」代替传统选择题。
- 每条对话支持「意译 + 字面直译双语对照」「可泛化句式公式 + 2 组换词例句」「火药味 / 筹码双维结局判定」以及「素材本盲打速刷」。
- 在「设置 → 情景实战」中提供「显示强粗口表达（`sceneAllowProfane`）」开关，默认开启，支持一键隐藏「暴躁粗口」档台词以便公共场合演示。

### 外部 AI Agent 免编译定制架构
- 编写面向外部 AI Agent 的分域手册 [`AGENTS.md`](./AGENTS.md)、`CLAUDE.md` 与 `docs/agent/{dicts,scenes,settings,code-map}.md`。
- 新增 `public/dicts/en/scenes/custom_scenes.json` 与 `public/config/user-settings.json` 热生效入口，以及零依赖校验脚本 `scripts/validate-custom.mjs`。

### 开源发布与发行工具
- 拆分公开词库清单（`list/*.json`）与本机私有叠加层（`list/*.local.json`），确保受版权限制的第三方教材不会随源码或发行包分发，并配套 `scripts/purge-private-data.mjs`。
- 重绘新品牌图标（`favicon.svg` / `favicon.ico` / PWA 图标），配套 Windows 无黑窗启动器与 `.github/workflows/ci.yml`。
- 上线 GitHub Pages PWA 站点（`https://3zeros12.github.io/TypeWords-Scene/`），提供 Windows 绿色便携打包脚本 `scripts/build-portable.ps1`，并完成无用历史依赖清理与传递依赖安全补丁升级（`0` 已知漏洞）。
