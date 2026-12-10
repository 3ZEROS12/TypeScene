# 外部配置调整指南（External Settings Specification）

TypeScene 提供 **免重新编译热生效** 的外部配置覆盖文件：

- 源码仓路径：`public/config/user-settings.json`
- 绿色便携版路径：`app/config/user-settings.json`

---

## 1. 工作机制（为什么不会覆盖用户后续手动调整？）

```json
{
  "_comment": "说明文字",
  "_revision": 1,
  "settings": {
    "theme": "dark",
    "wordSound": true,
    "showWordRoots": true
  }
}
```

1. TypeScene 在每次页面初始化（`useInit.ts`）时读取 `/config/user-settings.json`（不走缓存）。
2. 当 `_revision` 为 `0` 或空时不作任何处理；当 `_revision` 变更为新的值（如 `1`、`2` 或 `"2026-12-10-1"`）且与浏览器 `localStorage` 中上次应用的版本不同时，按白名单合入 `settings` 并保存、弹出顶部应用提示。
3. **关键**：同一个 `_revision` 只应用一次，因此用户之后在「设置」页面里的手动微调不会被反复覆盖。**每次你代表用户修改本文件时，务必同步递增或更新 `_revision`。**
4. `fontSize` 与 `shortcutKeyMap` 支持**部分字段合并**（只改你想调整的字号或个别快捷键即可，其余保持原样）。

---

## 2. 受支持的设置白名单全表

### 通用与护眼外观

| 字段名 | 类型 / 可选值 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `theme` | `'paper' \| 'sage' \| 'dark' \| 'auto'` | `'paper'` | 暖纸白 / 护眼灰绿 / 柔雾深炭 / 跟随系统 |
| `startupPage` | `'last' \| 'words' \| 'scenes' \| 'articles' \| 'welcome'` | `'last'` | 打开网站默认进入的页面 |
| `showToolbar` | `boolean` | `true` | 练习时展开底部/工具栏信息 |
| `showPanel` | `boolean` | `true` | 展开右侧边/词表辅助面板 |
| `sideExpand` | `boolean` | `true` | 左侧主导航栏是否默认展开 |
| `showUsageTips` | `boolean` | `true` | 显示操作与快捷键微提示 |

### 单词练习、说文构词与记忆曲线

| 字段名 | 类型 / 可选值 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `soundType` | `'uk' \| 'us'` | `'uk'` | 默认英文口音：英音 / 美音 |
| `wordPracticeMode` | 整数 `0..9` | `0` | `0`=系统智能, `1`=自由, `2`=自测, `3`=默写, `4`=听写, `5`=随机复习, `6`=复习 |
| `wordPracticeType` | 整数 `0..4` | `0` | `0`=跟写, `1`=拼写, `2`=自测, `3`=听写, `4`=默写 |
| `wordReviewRatio` | 整数 `0..10` | `3` | 系统模式下复习词与新学词比例 |
| `autoAddRandomReviewWhenNoDue` | `boolean` | `false` | 无到期复习词时自动抽取已学词复习 |
| `streamlinedNewWordFlow` | `boolean` | `true` | 精简记忆流（跟写 7 词即拼后直入默写） |
| `repeatCount` | 整数 `1..10` | `1` | 单词跟写重复次数 |
| `dictation` | `boolean` | `false` | 开启隐藏拼写默写模式 |
| `translate` | `boolean` | `true` | 显示中文释义 |
| `showNearWord` | `boolean` | `true` | 顶部显示上一个/下一个单词 |
| `ignoreCase` | `boolean` | `true` | 打字时忽略大小写 |
| `ignoreSymbol` | `boolean` | `true` | 过滤标点符号校验 |
| `ignoreSimpleWord` | `boolean` | `false` | 自动跳过常见简单词 |
| `autoNextWord` | `boolean` | `false` | 打完正确拼写后自动跳转下一词 |
| `inputWrongClear` | `boolean` | `false` | 拼写输入错误时自动清空重敲 |
| `waitTimeForChangeWord` | 整数 `0..5000` (ms) | `300` | 自动切换下一词等待毫秒数 |
| `spaceCooldownTime` | 整数 `0..3000` (ms) | `0` | 完成后空格键防误触冷却时间 |
| `practiceSentence` | `boolean` | `false` | 单词后附带练习完整例句 |
| `autoPlayFirstSentence` | `boolean` | `true` | 单词发音完自动朗读首条例句 |
| `showWordRoots` | `boolean` | `true` | 显示说文构词与词根拆解 |
| `showCrossBookGroupBar` | `boolean` | `true` | 显示“命中核心词族 · 同组词提醒栏” |
| `showMaskedRootClues` | `boolean` | `true` | 默写/自测时展示不剧透拼写的词根线索 |
| `alwaysShowAllTrans` | `boolean` | `false` | 展开全部次要/低频延伸释义 |
| `showEtymologyAndRelWords` | `boolean` | `false` | 显示补充词源长文与派生词表 |
| `showWordQuestion` | `boolean` | `true` | 自测阶段显示中文选择题选项 |
| `alwaysShowNote` | `boolean` | `true` | 始终展开个人单词笔记 |
| `fsrsEasyLimit` | 整数 `0..10` | `0` | 复习词自动判 Easy 的最大出错次数阈值（新词首次学习即使 0 错也封顶判 Good，避免跳过次日巩固） |
| `fsrsGoodLimit` | 整数 `0..20` | `1` | FSRS 自动判 Good 的最大出错次数阈值 |
| `fsrsHardLimit` | 整数 `0..30` | `3` | FSRS 自动判 Hard 的最大出错次数阈值（超出则判 Again；默认启用按天调度与防雪崩抖动） |

### 文章练习与情景剧场

| 字段名 | 类型 / 可选值 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `articleExtension` | `boolean` | `true` | 文章段落行间显示生僻词浅色微注 |
| `articleAutoPlayNext` | `boolean` | `false` | 文章练完自动跳下一篇 |
| `sceneWordGloss` | `boolean` | `true` | 情景英文句子上方显示核心词浅色首义微注 |
| `sceneLiteralTrans` | `boolean` | `true` | 情景回复同时展示地道意译与字面直译对照 |
| `sceneShowFormula` | `boolean` | `true` | 情景拆解卡展示可泛化公式与换词套用 |
| `sceneAutoSpeak` | `boolean` | `true` | 进入情景每轮自动朗读对方台词 |
| `sceneAllowProfane` | `boolean` | `true` | 是否展示情景实战与素材本中的「暴躁粗口」档台词 |

### 发音、音效与字号

| 字段名 | 类型 / 可选值 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `wordSound` / `articleSound` | `boolean` | `true` / `true` | 单词自动发音 / 文章朗读开关 |
| `ttsProvider` | `'browser' \| 'openai'` | `'browser'` | TTS 语音引擎：浏览器内置（自动优先本地）或 OpenAI 兼容 `/v1/audio/speech` 接口 |
| `ttsApiUrl` | `string` (<= 512) | `''` | 自定义 TTS 接口完整 URL（如 `https://.../v1/audio/speech`） |
| `ttsApiKey` | `string` (<= 512) | `''` | 自定义 TTS Bearer Token（无鉴权可留空；注意切勿把真实 Key 提交进公开 Git 仓库） |
| `ttsModel` | `string` (<= 128) | `'tts-1'` | 自定义 TTS 请求体 `model` 字段 |
| `ttsVoice` | `string` (<= 128) | `'en-US-AriaNeural'` | 自定义 TTS 请求体 `voice` 字段 |
| `keyboardSound` / `effectSound` | `boolean` | `true` / `true` | 键盘机械声 / 对错提示音开关 |
| `keyboardSoundFile` | `'机械键盘' \| '机械键盘1' \| '机械键盘2' \| '老式机械键盘' \| '笔记本键盘'` | `'笔记本键盘'` | 按键音色 |
| `*Volume`（`wordSoundVolume`, `sentenceSoundVolume`, `articleSoundVolume`, `keyboardSoundVolume`, `effectSoundVolume`） | `0..100` | `100` | 各通道音量百分比 |
| `*Speed`（`wordSoundSpeed`, `sentenceSoundSpeed`, `articleSoundSpeed`） | `0.5..2` | `1` | 各通道播放倍速 |
| `fontSize.wordForeignFontSize` / `wordTranslateFontSize` | `20..96` / `12..48` | `48` / `20` | 单词页英文/中文基础字号 |
| `fontSize.articleForeignFontSize` / `articleTranslateFontSize` | `16..80` / `12..48` | `48` / `20` | 文章页英文/中文基础字号 |

### 快捷键 (`shortcutKeyMap`)

支持按 `DefaultShortcutKeyMap`（见 `app/core/config/env.ts`）局部覆盖，如：
`ToggleTheme`（默认 `Ctrl+Q`）、`ToggleDictation`（`Ctrl+I`）、`ToggleShowTranslate`（`Ctrl+Z`）、`PlayWordPronunciation`（`Ctrl+P`）、`Previous`（`Ctrl+⬅`）、`Next`（`Ctrl+➡`）、`ShowWord`（`Escape`）、`Ignore`（`Tab`）。

---

## 3. 常用组合预设示例

**预设 A：夜间护眼沉浸默写（低刺激、大字、强化说文线索）**

```json
{
  "_revision": 1,
  "settings": {
    "theme": "dark",
    "dictation": true,
    "showWordRoots": true,
    "showMaskedRootClues": true,
    "autoNextWord": true,
    "waitTimeForChangeWord": 400,
    "keyboardSoundVolume": 35,
    "fontSize": { "wordForeignFontSize": 56, "wordTranslateFontSize": 22 }
  }
}
```

**预设 B：纯盲打速刷情景模式（关掉微注与字面直译，专攻脱口反应）**

```json
{
  "_revision": 2,
  "settings": {
    "startupPage": "scenes",
    "sceneWordGloss": false,
    "sceneLiteralTrans": false,
    "sceneShowFormula": true,
    "sceneAutoSpeak": true
  }
}
```

---

## 4. 校验命令

```bash
node scripts/validate-custom.mjs --only settings
# 便携版：
node validate-custom.mjs --only settings
```

> 若在源码仓中希望修改“所有新用户的编译期出厂默认值”，直接修改 `app/core/stores/setting.ts` 中的 `getDefaultSettingState()` 并执行 `pnpm run generate`。
