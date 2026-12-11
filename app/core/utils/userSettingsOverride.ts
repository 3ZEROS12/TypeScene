import { Toast } from '@/base'
import { DefaultShortcutKeyMap } from '../config/env.ts'
import type { SettingState } from '../stores/setting.ts'
import { resourceWrap } from './index.ts'

export const USER_SETTINGS_REVISION_STORAGE_KEY = 'typescene-user-settings-revision'

type ValidatorRule =
  | { type: 'boolean' }
  | { type: 'number'; min: number; max: number; integer?: boolean }
  | { type: 'enum'; values: readonly string[] }
  | { type: 'string'; maxLength?: number }

export const USER_SETTINGS_SCALAR_RULES = {
  // 通用与主题
  theme: { type: 'enum', values: ['paper', 'sage', 'dark', 'auto'] as const },
  startupPage: { type: 'enum', values: ['last', 'words', 'scenes', 'articles', 'welcome'] as const },
  showToolbar: { type: 'boolean' },
  showPanel: { type: 'boolean' },
  sideExpand: { type: 'boolean' },
  showUsageTips: { type: 'boolean' },

  // 单词练习与说文构词
  soundType: { type: 'enum', values: ['uk', 'us'] as const },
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
  wordLoopShuffle: { type: 'boolean' },
  wordLoopGroupSize: { type: 'number', min: 2, max: 20, integer: true },
  showWordQuestion: { type: 'boolean' },
  alwaysShowNote: { type: 'boolean' },

  // FSRS 记忆参数阈值
  fsrsEasyLimit: { type: 'number', min: 0, max: 10, integer: true },
  fsrsGoodLimit: { type: 'number', min: 0, max: 20, integer: true },
  fsrsHardLimit: { type: 'number', min: 0, max: 30, integer: true },

  // 文章练习与行间微注
  articleSound: { type: 'boolean' },
  articleAutoPlayNext: { type: 'boolean' },
  articleSoundVolume: { type: 'number', min: 0, max: 100 },
  articleSoundSpeed: { type: 'number', min: 0.5, max: 2 },
  articleExtension: { type: 'boolean' },
  articleGlossLevel: { type: 'enum', values: ['standard', 'dense', 'advanced'] as const },

  // 情景实战
  sceneWordGloss: { type: 'boolean' },
  sceneLiteralTrans: { type: 'boolean' },
  sceneShowFormula: { type: 'boolean' },
  sceneAutoSpeak: { type: 'boolean' },
  sceneAllowProfane: { type: 'boolean' },

  // 键盘与提示音
  ttsProvider: { type: 'enum', values: ['browser', 'openai'] as const },
  ttsApiUrl: { type: 'string', maxLength: 512 },
  ttsApiKey: { type: 'string', maxLength: 512 },
  ttsModel: { type: 'string', maxLength: 128 },
  ttsVoice: { type: 'string', maxLength: 128 },
  keyboardSound: { type: 'boolean' },
  keyboardSoundVolume: { type: 'number', min: 0, max: 100 },
  keyboardSoundFile: {
    type: 'enum',
    values: ['机械键盘', '机械键盘1', '机械键盘2', '老式机械键盘', '笔记本键盘'] as const,
  },
  effectSound: { type: 'boolean' },
  effectSoundVolume: { type: 'number', min: 0, max: 100 },
} as const satisfies Record<string, ValidatorRule>

export const FONT_SIZE_RANGES = {
  articleForeignFontSize: { min: 16, max: 80 },
  articleTranslateFontSize: { min: 12, max: 48 },
  wordForeignFontSize: { min: 20, max: 96 },
  wordTranslateFontSize: { min: 12, max: 48 },
} as const

function isPlainObject(val: unknown): val is Record<string, unknown> {
  return Boolean(val) && typeof val === 'object' && !Array.isArray(val)
}

function validateScalar(rule: ValidatorRule, val: unknown): boolean {
  if (rule.type === 'boolean') return typeof val === 'boolean'
  if (rule.type === 'enum') return typeof val === 'string' && rule.values.includes(val)
  if (rule.type === 'string') {
    return typeof val === 'string' && (rule.maxLength === undefined || val.length <= rule.maxLength)
  }
  if (typeof val !== 'number' || !Number.isFinite(val)) return false
  if (rule.integer && !Number.isInteger(val)) return false
  return val >= rule.min && val <= rule.max
}

export function buildSafeSettingsPatch(
  rawSettings: unknown,
  currentState: Pick<SettingState, 'fontSize' | 'shortcutKeyMap'>
): { patch: Partial<SettingState>; appliedCount: number } {
  if (!isPlainObject(rawSettings)) {
    return { patch: {}, appliedCount: 0 }
  }

  const patch: Record<string, unknown> = {}
  let appliedCount = 0

  for (const [key, value] of Object.entries(rawSettings)) {
    if (key === 'fontSize' && isPlainObject(value)) {
      const nextFontSize = { ...currentState.fontSize }
      let fontChanged = false
      for (const [fontKey, range] of Object.entries(FONT_SIZE_RANGES)) {
        const num = value[fontKey]
        if (typeof num === 'number' && Number.isFinite(num) && num >= range.min && num <= range.max) {
          ;(nextFontSize as Record<string, number>)[fontKey] = num
          fontChanged = true
          appliedCount += 1
        }
      }
      if (fontChanged) {
        patch.fontSize = nextFontSize
      }
      continue
    }

    if (key === 'shortcutKeyMap' && isPlainObject(value)) {
      const nextMap = { ...currentState.shortcutKeyMap }
      let mapChanged = false
      for (const [shortcutName, shortcutBinding] of Object.entries(value)) {
        if (
          Object.prototype.hasOwnProperty.call(DefaultShortcutKeyMap, shortcutName) &&
          typeof shortcutBinding === 'string' &&
          shortcutBinding.trim().length > 0
        ) {
          nextMap[shortcutName] = shortcutBinding.trim()
          mapChanged = true
          appliedCount += 1
        }
      }
      if (mapChanged) {
        patch.shortcutKeyMap = nextMap
      }
      continue
    }

    if (Object.prototype.hasOwnProperty.call(USER_SETTINGS_SCALAR_RULES, key)) {
      const rule = (USER_SETTINGS_SCALAR_RULES as Record<string, ValidatorRule>)[key]
      if (rule && validateScalar(rule, value)) {
        patch[key] = value
        appliedCount += 1
      }
    }
  }

  return { patch: patch as Partial<SettingState>, appliedCount }
}

/**
 * 读取外部热生效配置 public/config/user-settings.json。
 * 仅当 _revision 非 0/空且与上次已应用的版本不同时才按白名单写入，避免覆盖用户后续手动调整。
 */
export async function applyExternalUserSettings(
  settingStore: { $state: SettingState; setState: (obj: any) => void },
  saveSettingState: (state: SettingState) => Promise<void>
): Promise<number> {
  if (!import.meta.client) return 0

  try {
    const res = await fetch(resourceWrap('/config/user-settings.json'), { cache: 'no-store' })
    if (!res.ok) return 0

    const data = (await res.json()) as { _revision?: unknown; settings?: unknown }
    if (!isPlainObject(data)) return 0

    const revRaw = data._revision
    if (revRaw === undefined || revRaw === null || revRaw === '' || revRaw === 0 || revRaw === '0') {
      return 0
    }
    const revision = String(revRaw).trim()
    if (!revision || revision === '0') return 0

    let appliedRevision: string | null = null
    try {
      appliedRevision = localStorage.getItem(USER_SETTINGS_REVISION_STORAGE_KEY)
    } catch {
      // ignore storage access issues
    }
    if (appliedRevision === revision) return 0

    const { patch, appliedCount } = buildSafeSettingsPatch(data.settings, settingStore.$state)

    try {
      localStorage.setItem(USER_SETTINGS_REVISION_STORAGE_KEY, revision)
    } catch {
      // ignore storage access issues
    }

    if (appliedCount === 0) return 0

    settingStore.setState(patch)
    await saveSettingState(settingStore.$state)
    Toast.success(`已应用外部配置更新（${appliedCount} 项）`)
    return appliedCount
  } catch {
    return 0
  }
}
