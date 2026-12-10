#!/usr/bin/env node
/**
 * TypeScene 自定义内容与外部配置校验器（零依赖纯 Node.js）。
 * 适用于源码仓（自动定位 public/）与绿色便携版（自动定位 app/）。
 *
 * 用法：
 *   node scripts/validate-custom.mjs
 *   node scripts/validate-custom.mjs --all-scenes
 *   node scripts/validate-custom.mjs --only dicts|scenes|settings
 *   node scripts/validate-custom.mjs --root <path-to-public-or-app>
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

const INTERNAL_SETTING_KEYS = new Set([
  'load',
  '_ignoreWatch',
  'webAppVersion',
  'first',
  'firstTime',
  'conflictNotice',
  'showConflictNotice2',
  'identifyMethod',
  'allowWordTip',
  'repeatCustomCount',
  'mobileNavCollapsed',
  'ttsVoiceMap',
  'fsrsParameters',
])

const SCALAR_SETTING_RULES = {
  theme: { type: 'enum', values: ['paper', 'sage', 'dark', 'auto'] },
  startupPage: { type: 'enum', values: ['last', 'words', 'scenes', 'articles', 'welcome'] },
  showToolbar: { type: 'boolean' },
  showPanel: { type: 'boolean' },
  sideExpand: { type: 'boolean' },
  showUsageTips: { type: 'boolean' },

  soundType: { type: 'enum', values: ['uk', 'us'] },
  wordSound: { type: 'boolean' },
  wordSoundVolume: { type: 'number', min: 0, max: 100 },
  wordSoundSpeed: { type: 'number', min: 0.5, max: 2 },
  sentenceSoundVolume: { type: 'number', min: 0, max: 100 },
  sentenceSoundSpeed: { type: 'number', min: 0.5, max: 2 },
  wordReviewRatio: { type: 'number', min: 0, max: 10, integer: true },
  autoAddRandomReviewWhenNoDue: { type: 'boolean' },
  repeatCount: { type: 'number', min: 1, max: 10, integer: true },
  dictation: { type: 'boolean' },
  translate: { type: 'boolean' },
  showNearWord: { type: 'boolean' },
  ignoreCase: { type: 'boolean' },
  waitTimeForChangeWord: { type: 'number', min: 0, max: 5000, integer: true },
  spaceCooldownTime: { type: 'number', min: 0, max: 3000, integer: true },
  ignoreSimpleWord: { type: 'boolean' },
  wordPracticeMode: { type: 'number', min: 0, max: 9, integer: true },
  wordPracticeType: { type: 'number', min: 0, max: 4, integer: true },
  autoNextWord: { type: 'boolean' },
  inputWrongClear: { type: 'boolean' },
  ignoreSymbol: { type: 'boolean' },
  practiceSentence: { type: 'boolean' },
  autoPlayFirstSentence: { type: 'boolean' },
  showEtymologyAndRelWords: { type: 'boolean' },
  showWordRoots: { type: 'boolean' },
  showCrossBookGroupBar: { type: 'boolean' },
  showMaskedRootClues: { type: 'boolean' },
  alwaysShowAllTrans: { type: 'boolean' },
  streamlinedNewWordFlow: { type: 'boolean' },
  showWordQuestion: { type: 'boolean' },
  alwaysShowNote: { type: 'boolean' },

  fsrsEasyLimit: { type: 'number', min: 0, max: 10, integer: true },
  fsrsGoodLimit: { type: 'number', min: 0, max: 20, integer: true },
  fsrsHardLimit: { type: 'number', min: 0, max: 30, integer: true },

  articleSound: { type: 'boolean' },
  articleAutoPlayNext: { type: 'boolean' },
  articleSoundVolume: { type: 'number', min: 0, max: 100 },
  articleSoundSpeed: { type: 'number', min: 0.5, max: 2 },
  articleExtension: { type: 'boolean' },

  sceneWordGloss: { type: 'boolean' },
  sceneLiteralTrans: { type: 'boolean' },
  sceneShowFormula: { type: 'boolean' },
  sceneAutoSpeak: { type: 'boolean' },
  sceneAllowProfane: { type: 'boolean' },

  ttsProvider: { type: 'enum', values: ['browser', 'openai'] },
  ttsApiUrl: { type: 'string', maxLength: 512 },
  ttsApiKey: { type: 'string', maxLength: 512 },
  ttsModel: { type: 'string', maxLength: 128 },
  ttsVoice: { type: 'string', maxLength: 128 },

  keyboardSound: { type: 'boolean' },
  keyboardSoundVolume: { type: 'number', min: 0, max: 100 },
  keyboardSoundFile: {
    type: 'enum',
    values: ['机械键盘', '机械键盘1', '机械键盘2', '老式机械键盘', '笔记本键盘'],
  },
  effectSound: { type: 'boolean' },
  effectSoundVolume: { type: 'number', min: 0, max: 100 },
}

const FONT_SIZE_RANGES = {
  articleForeignFontSize: { min: 16, max: 80 },
  articleTranslateFontSize: { min: 12, max: 48 },
  wordForeignFontSize: { min: 20, max: 96 },
  wordTranslateFontSize: { min: 12, max: 48 },
}

const VALID_SHORTCUT_KEYS = new Set([
  'ShowWord',
  'EditArticle',
  'Next',
  'Ignore',
  'Previous',
  'ToggleSimple',
  'ToggleCollect',
  'CollectToDict',
  'NextChapter',
  'PreviousChapter',
  'NextStep',
  'RepeatChapter',
  'DictationChapter',
  'PlayWordPronunciation',
  'ToggleShowTranslate',
  'ToggleDictation',
  'ToggleTheme',
  'ToggleToolbar',
  'ToggleConciseMode',
  'TogglePanel',
  'RandomWrite',
  'KnowWord',
  'UnknownWord',
  'MasteredWord',
  'ChooseA',
  'ChooseB',
  'ChooseC',
  'ChooseD',
  'WordTestingNext',
  'SelfTestingChooseA',
  'SelfTestingChooseB',
  'SelfTestingChooseC',
  'SelfTestingChooseD',
  'PlaySentence1',
  'PlaySentence2',
  'PlaySentence3',
  'PlaySentence4',
  'PlaySentence5',
  'PlaySentence6',
  'PlaySentence7',
  'PlaySentence8',
  'PlaySentence9',
])

const SCENE_CATEGORIES = new Set(['campus', 'study-work', 'daily-life'])
const SCENE_TONES = new Set(['calm', 'sarcastic', 'firm', 'profane'])
const SCENE_BADGES = new Set(['win', 'pyrrhic', 'standoff', 'bitter', 'backfire'])

function parseArgs(argv) {
  const opts = { root: null, allScenes: false, only: null }
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i]
    if (arg === '--all-scenes') {
      opts.allScenes = true
    } else if (arg === '--root') {
      opts.root = argv[i + 1] ?? null
      i += 1
    } else if (arg.startsWith('--root=')) {
      opts.root = arg.slice('--root='.length)
    } else if (arg === '--only') {
      opts.only = argv[i + 1] ?? null
      i += 1
    } else if (arg.startsWith('--only=')) {
      opts.only = arg.slice('--only='.length)
    }
  }
  return opts
}

function isPlainObject(val) {
  return Boolean(val) && typeof val === 'object' && !Array.isArray(val)
}

function isNonEmptyStr(val) {
  return typeof val === 'string' && val.trim().length > 0
}

function hasDataStructure(dir) {
  return (
    fs.existsSync(path.join(dir, 'list')) ||
    fs.existsSync(path.join(dir, 'dicts')) ||
    fs.existsSync(path.join(dir, 'config'))
  )
}

function resolveDataRoot(explicitRoot) {
  if (explicitRoot) {
    return path.resolve(explicitRoot)
  }
  const cwd = process.cwd()
  const candidates = [
    path.join(cwd, 'public'),
    path.resolve(__dirname, '..', 'public'),
    path.join(cwd, 'app'),
    path.join(__dirname, 'app'),
    path.resolve(__dirname, '..', 'app'),
    cwd,
  ]
  for (const dir of candidates) {
    if (fs.existsSync(dir) && hasDataStructure(dir)) {
      return dir
    }
  }
  return path.resolve(__dirname, '..', 'public')
}

function readJson(filePath, issues) {
  if (!fs.existsSync(filePath)) {
    issues.errors.push(`文件不存在：${filePath}`)
    return { ok: false, data: null }
  }
  try {
    const raw = fs.readFileSync(filePath, 'utf8')
    return { ok: true, data: JSON.parse(raw) }
  } catch (err) {
    issues.errors.push(`JSON 解析失败（${filePath}）：${err.message}`)
    return { ok: false, data: null }
  }
}

function validateDicts(dataRoot) {
  const issues = { errors: [], warnings: [], checkedCount: 0 }
  const manifestPath = path.join(dataRoot, 'list', 'word.json')
  const { ok, data: list } = readJson(manifestPath, issues)
  if (!ok) return issues

  if (!Array.isArray(list)) {
    issues.errors.push(`${manifestPath} 根节点必须是数组`)
    return issues
  }

  const seenIds = new Set()
  for (let idx = 0; idx < list.length; idx += 1) {
    const item = list[idx]
    const label = `list/word.json[${idx}]`
    if (!isPlainObject(item)) {
      issues.errors.push(`${label} 必须是对象`)
      continue
    }

    const idStr = item.id === undefined || item.id === null ? '' : String(item.id).trim()
    if (!idStr) {
      issues.errors.push(`${label}.id 不能为空`)
    } else if (seenIds.has(idStr)) {
      issues.errors.push(`${label}.id="${idStr}" 与其他词书重复`)
    } else {
      seenIds.add(idStr)
    }

    if (!isNonEmptyStr(item.enName)) issues.errors.push(`${label} (id=${idStr}) 缺少非空 enName`)
    if (!isNonEmptyStr(item.name)) issues.errors.push(`${label} (id=${idStr}) 缺少非空 name`)
    if (!isNonEmptyStr(item.url)) issues.errors.push(`${label} (id=${idStr}) 缺少非空 url`)
    if (!isNonEmptyStr(item.category)) issues.errors.push(`${label} (id=${idStr}) 缺少非空 category`)
    if (!isNonEmptyStr(item.language)) issues.errors.push(`${label} (id=${idStr}) 缺少非空 language`)
    if (item.type !== 'word') issues.errors.push(`${label} (id=${idStr}).type 必须为 "word"`)

    if (!Array.isArray(item.tags) || item.tags.length === 0 || !item.tags.every(isNonEmptyStr)) {
      issues.errors.push(`${label} (id=${idStr}).tags 必须是非空字符串数组（dict-list 页面会遍历 tags 分组）`)
    }

    if (typeof item.length !== 'number' || !Number.isInteger(item.length) || item.length < 0) {
      issues.errors.push(`${label} (id=${idStr}).length 必须是非负整数`)
    }

    if (!isNonEmptyStr(item.url)) continue
    if (path.isAbsolute(item.url) || item.url.includes('..')) {
      issues.errors.push(`${label} (id=${idStr}).url="${item.url}" 不能包含路径穿越或绝对路径`)
      continue
    }

    const dictFilePath = path.join(dataRoot, 'dicts', 'en', 'word', item.url)
    const { ok: dictOk, data: words } = readJson(dictFilePath, issues)
    if (!dictOk) continue

    if (!Array.isArray(words)) {
      issues.errors.push(`${dictFilePath} 根节点必须是单词数组`)
      continue
    }

    issues.checkedCount += 1
    if (typeof item.length === 'number' && item.length !== words.length) {
      issues.errors.push(
        `${label} (id=${idStr}, url=${item.url}) length=${item.length} 与实际词条数 ${words.length} 不一致`
      )
    }

    for (let wIdx = 0; wIdx < words.length; wIdx += 1) {
      const w = words[wIdx]
      const wLabel = `${item.url}[${wIdx}]`
      if (!isPlainObject(w)) {
        issues.errors.push(`${wLabel} 必须是对象`)
        break
      }
      if (!isNonEmptyStr(w.word)) {
        issues.errors.push(`${wLabel}.word 必须是非空字符串`)
        break
      }
      if (!Array.isArray(w.trans) || w.trans.length === 0) {
        issues.errors.push(`${wLabel} (${w.word}).trans 必须是非空释义数组`)
        break
      }
      const badTrans = w.trans.find(t => !isPlainObject(t) || typeof t.pos !== 'string' || !isNonEmptyStr(t.cn))
      if (badTrans !== undefined) {
        issues.errors.push(`${wLabel} (${w.word}).trans 元素必须包含 string 类型的 pos 和非空 cn`)
        break
      }
    }
  }

  return issues
}

function validateSceneObject(scene, sourceLabel, seenIds, issues) {
  if (!isPlainObject(scene)) {
    issues.errors.push(`${sourceLabel} 必须是对象`)
    return
  }

  const id = isNonEmptyStr(scene.id) ? scene.id.trim() : ''
  const sLabel = id ? `${sourceLabel}(id=${id})` : sourceLabel

  if (!id) {
    issues.errors.push(`${sLabel}.id 不能为空`)
  } else if (seenIds.has(id)) {
    issues.errors.push(`${sLabel}.id 与同文件内其他场景重复`)
  } else {
    seenIds.add(id)
  }

  if (!SCENE_CATEGORIES.has(scene.category)) {
    issues.errors.push(`${sLabel}.category 必须是 campus / study-work / daily-life 之一`)
  }
  if (!isNonEmptyStr(scene.title)) issues.errors.push(`${sLabel}.title 不能为空`)
  if (!isNonEmptyStr(scene.location)) issues.errors.push(`${sLabel}.location 不能为空`)
  if (!isNonEmptyStr(scene.hook)) issues.errors.push(`${sLabel}.hook 不能为空`)
  if (!isNonEmptyStr(scene.startNodeId)) issues.errors.push(`${sLabel}.startNodeId 不能为空`)

  if (!isPlainObject(scene.endings) || Object.keys(scene.endings).length === 0) {
    issues.errors.push(`${sLabel}.endings 必须是非空结局映射对象`)
  } else {
    for (const [endKey, ending] of Object.entries(scene.endings)) {
      const eLabel = `${sLabel}.endings.${endKey}`
      if (!isPlainObject(ending)) {
        issues.errors.push(`${eLabel} 必须是对象`)
        continue
      }
      if (!isNonEmptyStr(ending.id)) issues.errors.push(`${eLabel}.id 不能为空`)
      if (!isNonEmptyStr(ending.code)) issues.errors.push(`${eLabel}.code 不能为空`)
      if (!isNonEmptyStr(ending.title)) issues.errors.push(`${eLabel}.title 不能为空`)
      if (!SCENE_BADGES.has(ending.badge)) {
        issues.errors.push(`${eLabel}.badge 必须是 win / pyrrhic / standoff / bitter / backfire 之一`)
      }
      if (!isNonEmptyStr(ending.badgeLabel)) issues.errors.push(`${eLabel}.badgeLabel 不能为空`)
      if (!isNonEmptyStr(ending.stage)) issues.errors.push(`${eLabel}.stage 不能为空`)
      if (!isNonEmptyStr(ending.summary)) issues.errors.push(`${eLabel}.summary 不能为空`)
    }
  }

  if (!isPlainObject(scene.nodes)) {
    issues.errors.push(`${sLabel}.nodes 必须是对象`)
    return
  }

  if (!isNonEmptyStr(scene.startNodeId) || !isPlainObject(scene.nodes[scene.startNodeId])) {
    issues.errors.push(`${sLabel}.nodes 中不存在 startNodeId="${scene.startNodeId}"`)
    return
  }

  // 图连通性、环检测、分支与终结完整性校验
  const visited = new Set()
  const activeStack = new Set()
  let missingLiteralCount = 0
  let missingFormulaCount = 0

  function dfs(nodeId) {
    if (activeStack.has(nodeId)) {
      issues.errors.push(`${sLabel}.nodes.${nodeId} 存在循环跳转（会导致对话死循环）`)
      return
    }
    if (visited.has(nodeId)) return
    const node = scene.nodes[nodeId]
    if (!isPlainObject(node)) {
      issues.errors.push(`${sLabel}.nodes.${nodeId} 缺失或不是对象`)
      return
    }

    visited.add(nodeId)
    activeStack.add(nodeId)

    const nLabel = `${sLabel}.nodes.${nodeId}`
    const hasChoices = Array.isArray(node.choices) && node.choices.length > 0
    const hasRules = Array.isArray(node.outcomeRules) && node.outcomeRules.length > 0
    const hasDirectEnding = isPlainObject(node.ending)

    if (!hasChoices && !hasRules && !hasDirectEnding) {
      issues.errors.push(`${nLabel} 既无 choices 也无 outcomeRules/ending，玩家会卡死`)
    }

    if (hasChoices) {
      if (!isNonEmptyStr(node.npcText)) issues.errors.push(`${nLabel}.npcText 不能为空`)
      if (!isNonEmptyStr(node.npcCn)) issues.errors.push(`${nLabel}.npcCn 不能为空`)
      if (!isNonEmptyStr(node.npcLiteralCn)) missingLiteralCount += 1

      for (let cIdx = 0; cIdx < node.choices.length; cIdx += 1) {
        const ch = node.choices[cIdx]
        const cLabel = `${nLabel}.choices[${cIdx}]`
        if (!isPlainObject(ch)) {
          issues.errors.push(`${cLabel} 必须是对象`)
          continue
        }
        if (!SCENE_TONES.has(ch.tone)) {
          issues.errors.push(`${cLabel}.tone 必须是 calm / sarcastic / firm / profane 之一`)
        }
        if (!isNonEmptyStr(ch.text)) issues.errors.push(`${cLabel}.text 不能为空`)
        if (!isNonEmptyStr(ch.cn)) issues.errors.push(`${cLabel}.cn 不能为空`)
        if (!isNonEmptyStr(ch.literalCn)) missingLiteralCount += 1

        if (!isNonEmptyStr(ch.next)) {
          issues.errors.push(`${cLabel}.next 不能为空`)
        } else if (!isPlainObject(scene.nodes[ch.next])) {
          issues.errors.push(`${cLabel}.next="${ch.next}" 指向不存在的节点`)
        } else {
          dfs(ch.next)
        }

        if (!Array.isArray(ch.tips)) {
          issues.errors.push(`${cLabel}.tips 必须是数组`)
        } else {
          for (let tIdx = 0; tIdx < ch.tips.length; tIdx += 1) {
            const tip = ch.tips[tIdx]
            const tLabel = `${cLabel}.tips[${tIdx}]`
            if (!isPlainObject(tip)) {
              issues.errors.push(`${tLabel} 必须是对象`)
              continue
            }
            if (!isNonEmptyStr(tip.expr)) issues.errors.push(`${tLabel}.expr 不能为空`)
            if (!isNonEmptyStr(tip.note)) issues.errors.push(`${tLabel}.note 不能为空`)
            if (!isNonEmptyStr(tip.pattern) || !Array.isArray(tip.swaps) || tip.swaps.length === 0) {
              missingFormulaCount += 1
            }
          }
        }
      }
    } else if (hasRules) {
      let hasFallbackRule = false
      for (let rIdx = 0; rIdx < node.outcomeRules.length; rIdx += 1) {
        const rule = node.outcomeRules[rIdx]
        const rLabel = `${nLabel}.outcomeRules[${rIdx}]`
        if (!isPlainObject(rule)) {
          issues.errors.push(`${rLabel} 必须是对象`)
          continue
        }
        if (!isNonEmptyStr(rule.endingId)) {
          issues.errors.push(`${rLabel}.endingId 不能为空`)
        } else if (!isPlainObject(scene.endings?.[rule.endingId])) {
          issues.errors.push(`${rLabel}.endingId="${rule.endingId}" 在 endings 中不存在`)
        }
        if (!isNonEmptyStr(rule.reason)) {
          issues.errors.push(`${rLabel}.reason 不能为空`)
        }
        const hasCondition =
          rule.traits !== undefined ||
          rule.minTension !== undefined ||
          rule.maxTension !== undefined ||
          rule.minLeverage !== undefined ||
          rule.maxLeverage !== undefined ||
          rule.minProfane !== undefined ||
          rule.maxProfane !== undefined ||
          rule.minFirmOrProfane !== undefined ||
          rule.maxFirmOrProfane !== undefined
        if (!hasCondition) hasFallbackRule = true
      }
      if (!hasFallbackRule && !hasDirectEnding) {
        issues.warnings.push(`${nLabel}.outcomeRules 建议在末尾放一条无条件的兜底结局规则`)
      }
    }

    activeStack.delete(nodeId)
  }

  dfs(scene.startNodeId)

  for (const nodeKey of Object.keys(scene.nodes)) {
    if (!visited.has(nodeKey)) {
      issues.warnings.push(`${sLabel}.nodes.${nodeKey} 从 startNodeId="${scene.startNodeId}" 不可达`)
    }
  }
  if (missingLiteralCount > 0) {
    issues.warnings.push(`${sLabel} 有 ${missingLiteralCount} 处台词缺少字面直译（npcLiteralCn/literalCn）`)
  }
  if (missingFormulaCount > 0) {
    issues.warnings.push(`${sLabel} 有 ${missingFormulaCount} 条 tip 缺少可泛化公式或换词例句（pattern/swaps）`)
  }
}

function validateScenesFile(filePath, issues) {
  if (!fs.existsSync(filePath)) {
    issues.warnings.push(`文件不存在（已跳过）：${filePath}`)
    return
  }
  const { ok, data } = readJson(filePath, issues)
  if (!ok) return
  if (!Array.isArray(data)) {
    issues.errors.push(`${filePath} 根节点必须是场景数组`)
    return
  }

  const seenIds = new Set()
  for (let i = 0; i < data.length; i += 1) {
    issues.checkedCount += 1
    validateSceneObject(data[i], `${path.basename(filePath)}[${i}]`, seenIds, issues)
  }
}

function validateScenes(dataRoot, includeBuiltin) {
  const issues = { errors: [], warnings: [], checkedCount: 0 }
  const customPath = path.join(dataRoot, 'dicts', 'en', 'scenes', 'custom_scenes.json')
  validateScenesFile(customPath, issues)
  if (includeBuiltin) {
    const builtinPath = path.join(dataRoot, 'dicts', 'en', 'scenes', 'campus_scenes.json')
    validateScenesFile(builtinPath, issues)
  }
  return issues
}

function validateScalarSetting(rule, val, keyPath, issues) {
  if (rule.type === 'boolean') {
    if (typeof val !== 'boolean') {
      issues.errors.push(`${keyPath} 必须是布尔值 (true / false)`)
    }
    return
  }
  if (rule.type === 'enum') {
    if (typeof val !== 'string' || !rule.values.includes(val)) {
      issues.errors.push(`${keyPath} 必须是 [${rule.values.join(' | ')}] 之一`)
    }
    return
  }
  if (rule.type === 'string') {
    if (typeof val !== 'string' || (rule.maxLength !== undefined && val.length > rule.maxLength)) {
      issues.errors.push(`${keyPath} 必须是长度不超过 ${rule.maxLength ?? 512} 的字符串`)
    }
    return
  }
  if (typeof val !== 'number' || !Number.isFinite(val)) {
    issues.errors.push(`${keyPath} 必须是有效数字`)
    return
  }
  if (rule.integer && !Number.isInteger(val)) {
    issues.errors.push(`${keyPath} 必须是整数`)
  }
  if (val < rule.min || val > rule.max) {
    issues.errors.push(`${keyPath}=${val} 超出允许范围 [${rule.min}, ${rule.max}]`)
  }
}

function validateSettings(dataRoot) {
  const issues = { errors: [], warnings: [], checkedCount: 0 }
  const cfgPath = path.join(dataRoot, 'config', 'user-settings.json')
  if (!fs.existsSync(cfgPath)) {
    issues.warnings.push(`外部配置文件不存在（已跳过）：${cfgPath}`)
    return issues
  }
  const { ok, data } = readJson(cfgPath, issues)
  if (!ok) return issues

  if (!isPlainObject(data)) {
    issues.errors.push(`${cfgPath} 根节点必须是对象`)
    return issues
  }

  issues.checkedCount = 1
  if (data._revision === undefined) {
    issues.errors.push(`${cfgPath}._revision 缺失（未修改可设为 0）`)
  } else if (typeof data._revision !== 'number' && typeof data._revision !== 'string') {
    issues.errors.push(`${cfgPath}._revision 必须是数字或字符串`)
  }

  if (!isPlainObject(data.settings)) {
    issues.errors.push(`${cfgPath}.settings 必须是对象`)
    return issues
  }

  for (const [key, value] of Object.entries(data.settings)) {
    if (INTERNAL_SETTING_KEYS.has(key)) {
      issues.errors.push(`settings.${key} 属于内部状态字段，不允许外部覆盖`)
      continue
    }
    if (key === 'fontSize') {
      if (!isPlainObject(value)) {
        issues.errors.push(`settings.fontSize 必须是对象`)
        continue
      }
      for (const [fk, fv] of Object.entries(value)) {
        const range = FONT_SIZE_RANGES[fk]
        if (!range) {
          issues.errors.push(`settings.fontSize.${fk} 不是受支持的字号字段`)
          continue
        }
        if (typeof fv !== 'number' || !Number.isFinite(fv) || fv < range.min || fv > range.max) {
          issues.errors.push(`settings.fontSize.${fk}=${fv} 超出允许范围 [${range.min}, ${range.max}]`)
        }
      }
      continue
    }
    if (key === 'shortcutKeyMap') {
      if (!isPlainObject(value)) {
        issues.errors.push(`settings.shortcutKeyMap 必须是对象`)
        continue
      }
      for (const [sk, sv] of Object.entries(value)) {
        if (!VALID_SHORTCUT_KEYS.has(sk)) {
          issues.errors.push(`settings.shortcutKeyMap.${sk} 不是有效的快捷键名称`)
          continue
        }
        if (!isNonEmptyStr(sv)) {
          issues.errors.push(`settings.shortcutKeyMap.${sk} 必须是非空按键字符串`)
        }
      }
      continue
    }
    const rule = SCALAR_SETTING_RULES[key]
    if (!rule) {
      issues.errors.push(`settings.${key} 不在受支持的配置白名单中（请查阅 docs/agent/settings.md）`)
      continue
    }
    validateScalarSetting(rule, value, `settings.${key}`, issues)
  }

  if ((data._revision === 0 || data._revision === '0') && Object.keys(data.settings).length > 0) {
    issues.warnings.push(`settings 中已写入配置项，但 _revision 仍为 0，浏览器启动时不会应用；请更新 _revision`)
  }

  return issues
}

function main() {
  const opts = parseArgs(process.argv.slice(2))
  if (opts.only && !['dicts', 'scenes', 'settings'].includes(opts.only)) {
    console.error(`未知 --only 参数: ${opts.only}（可选：dicts | scenes | settings）`)
    process.exit(1)
  }

  const dataRoot = resolveDataRoot(opts.root)
  console.log(`[validate-custom] 数据根目录: ${dataRoot}`)

  const results = {}
  if (!opts.only || opts.only === 'dicts') {
    results.dicts = validateDicts(dataRoot)
  }
  if (!opts.only || opts.only === 'scenes') {
    results.scenes = validateScenes(dataRoot, opts.allScenes)
  }
  if (!opts.only || opts.only === 'settings') {
    results.settings = validateSettings(dataRoot)
  }

  let totalErrors = 0
  let totalWarnings = 0

  for (const [section, res] of Object.entries(results)) {
    const status = res.errors.length === 0 ? 'PASS' : 'FAIL'
    console.log(
      `- ${section.padEnd(8)} ${status} (checked=${res.checkedCount}, errors=${res.errors.length}, warnings=${res.warnings.length})`
    )
    for (const warn of res.warnings) {
      console.log(`  [WARN] ${warn}`)
    }
    for (const err of res.errors) {
      console.error(`  [ERR ] ${err}`)
    }
    totalErrors += res.errors.length
    totalWarnings += res.warnings.length
  }

  console.log(`[validate-custom] 总结: errors=${totalErrors}, warnings=${totalWarnings}`)
  process.exit(totalErrors === 0 ? 0 : 1)
}

main()
