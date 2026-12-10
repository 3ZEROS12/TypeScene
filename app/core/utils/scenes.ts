import { _getDictDataByUrl, resourceWrap } from '@/core/utils'
import { fetchDictListJson } from '@/core/utils/dictList'
import { DICT_LIST } from '@/core/config/env.ts'
import { WordPracticeMode } from '@/core/types/enum.ts'
import { getDefaultDict } from '@/core/types/func.ts'
import { flushStatToStore, usePracticeWordPersistence } from '@/core/composables/usePracticePersistence.ts'
import { getCurrentStudyWord } from '@/core/hooks/dict.ts'
import { getPracticeWordCacheLocal } from '@/core/utils/cache.ts'
import { useBaseStore } from '@/core/stores/base.ts'
import { useRuntimeStore } from '@/core/stores/runtime.ts'
import { useSettingStore } from '@/core/stores/setting.ts'
import type { Router } from 'vue-router'

export type SceneCategory = 'campus' | 'study-work' | 'daily-life'
export type SceneTone = 'calm' | 'sarcastic' | 'firm' | 'profane'
export type SceneEndingBadge = 'win' | 'pyrrhic' | 'standoff' | 'bitter' | 'backfire'
export type SceneTypingMode = 'full' | 'cloze' | 'blind'

export const SCENE_TONE_META: Record<
  SceneTone,
  { label: string; shortLabel: string; registerLabel: string }
> = {
  calm: { label: '冷静克制', shortLabel: '冷静', registerLabel: '零粗口·通用' },
  sarcastic: { label: '阴阳反讽', shortLabel: '反讽', registerLabel: '无脏字·带刺' },
  firm: { label: '硬气轻躁', shortLabel: '轻躁', registerLabel: '轻躁·非脏话' },
  profane: { label: '暴躁粗口', shortLabel: '粗口', registerLabel: '强粗口·慎用' },
}

export const ENDING_BADGE_META: Record<SceneEndingBadge, { label: string }> = {
  win: { label: '体面拿下' },
  pyrrhic: { label: '代价惨胜' },
  standoff: { label: '僵局止损' },
  bitter: { label: '憋屈无解' },
  backfire: { label: '情绪反噬' },
}

export interface ScenePatternSwap {
  en: string
  cn: string
}

export interface SceneTip {
  expr: string
  chinglish?: string
  note: string
  transfer?: string
  pattern?: string
  patternMeaning?: string
  swaps?: ScenePatternSwap[]
}

export interface SceneChoice {
  id: string
  tone: SceneTone
  toneLabel: string
  registerTag: string
  text: string
  cn: string
  literalCn?: string
  next: string
  tensionDelta: number
  leverageDelta: number
  cloze?: string[]
  tips: SceneTip[]
}

export interface SceneEnding {
  id: string
  code: string
  title: string
  badge: SceneEndingBadge
  badgeLabel: string
  stage: string
  summary: string
}

export interface SceneTrait {
  id: string
  label: string
  hint: string
  tensionOffset: number
  leverageOffset: number
}

export interface SceneOutcomeRule {
  endingId: string
  reason: string
  traits?: string[]
  minTension?: number
  maxTension?: number
  minLeverage?: number
  maxLeverage?: number
  minProfane?: number
  maxProfane?: number
  minFirmOrProfane?: number
  maxFirmOrProfane?: number
}

export interface ResolvedSceneOutcome {
  ending: SceneEnding
  reason: string
}

export interface SceneNode {
  id: string
  stage: string
  speaker?: string
  npcText?: string
  npcCn?: string
  npcLiteralCn?: string
  choices?: SceneChoice[]
  outcomeRules?: SceneOutcomeRule[]
  ending?: SceneEnding
}

export interface CampusScene {
  id: string
  category: SceneCategory
  categoryLabel: string
  title: string
  location: string
  hook: string
  difficulty: string
  tags: string[]
  initialTension: number
  initialLeverage: number
  minTurns: number
  maxTurns: number
  hasNoGoodEnding: boolean
  endingsCount: number
  startNodeId: string
  traits: SceneTrait[]
  endings: Record<string, SceneEnding>
  nodes: Record<string, SceneNode>
  isCustom?: boolean
  author?: string
}

export type SceneProgressMap = Record<string, string[]>

export interface NotebookEntry {
  id: string
  expr: string
  chinglish?: string
  note: string
  transfer?: string
  pattern?: string
  patternMeaning?: string
  swaps?: ScenePatternSwap[]
  sentence: string
  sentenceCn: string
  tone: SceneTone
  toneLabel: string
  registerTag: string
  sceneId: string
  sceneTitle: string
  savedByUser: boolean
  practicedCount: number
  updatedAt: number
}

export type NotebookSavePayload = Omit<NotebookEntry, 'id' | 'savedByUser' | 'practicedCount' | 'updatedAt'>

const SCENE_PROGRESS_KEY = 'typewords-scene-progress-v1'
const SCENE_MODE_KEY = 'typewords-scene-mode-v1'
const SCENE_NOTEBOOK_KEY = 'typewords-scene-notebook-v1'

let scenesCache: CampusScene[] | null = null
let scenesPromise: Promise<CampusScene[]> | null = null

const CATEGORY_DEFAULT_LABELS: Record<SceneCategory, string> = {
  campus: '校园日常',
  'study-work': '学业职场',
  'daily-life': '生活消费',
}

function isPlainRecord(val: unknown): val is Record<string, unknown> {
  return Boolean(val) && typeof val === 'object' && !Array.isArray(val)
}

function sanitizeCustomScene(raw: unknown): CampusScene | null {
  if (!isPlainRecord(raw)) return null
  if (typeof raw.id !== 'string' || !raw.id.trim()) return null
  if (typeof raw.title !== 'string' || !raw.title.trim()) return null
  if (typeof raw.startNodeId !== 'string' || !raw.startNodeId.trim()) return null
  if (!isPlainRecord(raw.nodes) || !isPlainRecord(raw.nodes[raw.startNodeId])) return null

  const endingsRaw = isPlainRecord(raw.endings) ? raw.endings : {}
  const endingKeys = Object.keys(endingsRaw)
  const hasNodeEnding = Object.values(raw.nodes).some(n => isPlainRecord(n) && isPlainRecord(n.ending))
  if (!endingKeys.length && !hasNodeEnding) return null

  const category: SceneCategory =
    raw.category === 'campus' || raw.category === 'study-work' || raw.category === 'daily-life'
      ? raw.category
      : 'campus'

  const endingsCount =
    typeof raw.endingsCount === 'number' && Number.isFinite(raw.endingsCount) && raw.endingsCount > 0
      ? raw.endingsCount
      : Math.max(1, endingKeys.length)

  return {
    ...(raw as unknown as CampusScene),
    id: raw.id.trim(),
    title: raw.title.trim(),
    category,
    categoryLabel:
      typeof raw.categoryLabel === 'string' && raw.categoryLabel.trim()
        ? raw.categoryLabel.trim()
        : CATEGORY_DEFAULT_LABELS[category],
    location: typeof raw.location === 'string' && raw.location.trim() ? raw.location.trim() : '自建场景',
    hook: typeof raw.hook === 'string' ? raw.hook : '',
    difficulty: typeof raw.difficulty === 'string' && raw.difficulty.trim() ? raw.difficulty : '自建剧本',
    tags: Array.isArray(raw.tags) ? raw.tags.filter((t): t is string => typeof t === 'string') : [],
    initialTension:
      typeof raw.initialTension === 'number' && Number.isFinite(raw.initialTension) ? raw.initialTension : 25,
    initialLeverage:
      typeof raw.initialLeverage === 'number' && Number.isFinite(raw.initialLeverage) ? raw.initialLeverage : 50,
    minTurns: typeof raw.minTurns === 'number' && Number.isFinite(raw.minTurns) ? raw.minTurns : 1,
    maxTurns: typeof raw.maxTurns === 'number' && Number.isFinite(raw.maxTurns) ? raw.maxTurns : 5,
    hasNoGoodEnding: Boolean(raw.hasNoGoodEnding),
    endingsCount,
    traits: Array.isArray(raw.traits) ? (raw.traits as SceneTrait[]) : [],
    endings: endingsRaw as Record<string, SceneEnding>,
    nodes: raw.nodes as Record<string, SceneNode>,
    isCustom: true,
    author: typeof raw.author === 'string' && raw.author.trim() ? raw.author.trim() : undefined,
  }
}

export function invalidateCampusScenesCache(): void {
  scenesCache = null
  scenesPromise = null
}

async function fetchCustomScenes(): Promise<CampusScene[]> {
  try {
    const res = await fetch(resourceWrap('/dicts/en/scenes/custom_scenes.json'), { cache: 'no-store' })
    if (!res.ok) return []
    const parsed = await res.json()
    if (!Array.isArray(parsed)) {
      console.warn('[scenes] custom_scenes.json 根节点应为数组，已忽略')
      return []
    }
    const valid: CampusScene[] = []
    for (const item of parsed) {
      const sanitized = sanitizeCustomScene(item)
      if (sanitized) {
        valid.push(sanitized)
      } else {
        console.warn('[scenes] 跳过一条结构不完整的自建场景：', item)
      }
    }
    return valid
  } catch (err) {
    console.warn('[scenes] 读取自建场景 custom_scenes.json 失败，将仅使用内置场景：', err)
    return []
  }
}

export async function loadCampusScenes(): Promise<CampusScene[]> {
  if (scenesCache) return scenesCache
  if (!scenesPromise) {
    scenesPromise = Promise.all([
      fetch(resourceWrap('/dicts/en/scenes/campus_scenes.json')).then(async res => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return (await res.json()) as CampusScene[]
      }),
      fetchCustomScenes(),
    ])
      .then(([builtinList, customList]) => {
        const merged: CampusScene[] = []
        const seenIds = new Set<string>()
        // 自建场景优先排在前面，并允许同 ID 覆盖内置场景
        for (const scene of customList) {
          if (seenIds.has(scene.id)) continue
          seenIds.add(scene.id)
          merged.push(scene)
        }
        for (const scene of builtinList) {
          if (seenIds.has(scene.id)) continue
          seenIds.add(scene.id)
          merged.push(scene)
        }
        scenesCache = merged
        return merged
      })
      .catch(err => {
        scenesPromise = null
        throw err
      })
  }
  return scenesPromise
}

export function loadSceneProgress(): SceneProgressMap {
  if (typeof window === 'undefined') return {}
  try {
    const raw = localStorage.getItem(SCENE_PROGRESS_KEY)
    if (!raw) return {}
    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object') return {}
    return parsed as SceneProgressMap
  } catch {
    return {}
  }
}

export function recordSceneEnding(sceneId: string, endingId: string): SceneProgressMap {
  const current = loadSceneProgress()
  const existing = current[sceneId] ?? []
  if (!existing.includes(endingId)) {
    const next: SceneProgressMap = {
      ...current,
      [sceneId]: [...existing, endingId],
    }
    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem(SCENE_PROGRESS_KEY, JSON.stringify(next))
      } catch {
        // ignore storage quota errors
      }
    }
    return next
  }
  return current
}

const HEAVY_PROFANITY_RE = /\b(fuck\w*|shit\w*|bullshit|ass|asshole\w*|bitch\w*|dickhead\w*|piss\s+off|screw\s+you)\b/i

export function normalizeLegacyTone(tone: string, registerTag?: string, text?: string): SceneTone {
  if (tone === 'calm' || tone === 'sarcastic' || tone === 'firm' || tone === 'profane') {
    return tone
  }
  if ((registerTag && registerTag.includes('强粗口')) || (text && HEAVY_PROFANITY_RE.test(text))) {
    return 'profane'
  }
  return 'firm'
}

export function pickSceneTrait(scene: CampusScene, excludeId?: string): SceneTrait | null {
  const list = scene.traits ?? []
  if (!list.length) return null
  const pool = excludeId && list.length > 1 ? list.filter(t => t.id !== excludeId) : list
  return pool[Math.floor(Math.random() * pool.length)] ?? list[0] ?? null
}

export function resolveSceneOutcome(
  scene: CampusScene,
  node: SceneNode,
  state: {
    traitId?: string
    tension: number
    leverage: number
    profaneCount: number
    firmOrProfaneCount: number
  }
): ResolvedSceneOutcome | null {
  if (node.outcomeRules?.length) {
    for (const r of node.outcomeRules) {
      if (r.traits && (!state.traitId || !r.traits.includes(state.traitId))) continue
      if (r.minTension !== undefined && state.tension < r.minTension) continue
      if (r.maxTension !== undefined && state.tension > r.maxTension) continue
      if (r.minLeverage !== undefined && state.leverage < r.minLeverage) continue
      if (r.maxLeverage !== undefined && state.leverage > r.maxLeverage) continue
      if (r.minProfane !== undefined && state.profaneCount < r.minProfane) continue
      if (r.maxProfane !== undefined && state.profaneCount > r.maxProfane) continue
      if (r.minFirmOrProfane !== undefined && state.firmOrProfaneCount < r.minFirmOrProfane) continue
      if (r.maxFirmOrProfane !== undefined && state.firmOrProfaneCount > r.maxFirmOrProfane) continue
      const target = scene.endings?.[r.endingId]
      if (target) {
        return { ending: target, reason: r.reason }
      }
    }
  }
  if (node.ending) {
    return { ending: node.ending, reason: '按本轮对话走向收束' }
  }
  const fallback = listSceneEndings(scene)[0]
  return fallback ? { ending: fallback, reason: '情景收束' } : null
}

export function listSceneEndings(scene: CampusScene): SceneEnding[] {
  const fromMap = scene.endings ? Object.values(scene.endings) : []
  if (fromMap.length) {
    return [...fromMap].sort((a, b) => a.code.localeCompare(b.code))
  }
  return Object.values(scene.nodes)
    .filter((node): node is SceneNode & { ending: SceneEnding } => Boolean(node.ending))
    .map(node => node.ending)
    .sort((a, b) => a.code.localeCompare(b.code))
}

export function getValidUnlockedEndingIds(scene: CampusScene, progressMap: SceneProgressMap): string[] {
  const stored = progressMap[scene.id] ?? []
  const validIds = new Set(listSceneEndings(scene).map(e => e.id))
  return stored.filter(id => validIds.has(id))
}

export function loadSceneTypingMode(): SceneTypingMode {
  if (typeof window === 'undefined') return 'full'
  try {
    const raw = localStorage.getItem(SCENE_MODE_KEY)
    if (raw === 'full' || raw === 'cloze' || raw === 'blind') return raw
    return 'full'
  } catch {
    return 'full'
  }
}

export function saveSceneTypingMode(mode: SceneTypingMode): void {
  if (typeof window === 'undefined') return
  try {
    localStorage.setItem(SCENE_MODE_KEY, mode)
  } catch {
    // ignore storage quota errors
  }
}

export function normalizePhraseId(expr: string): string {
  return expr.trim().toLowerCase().replace(/\s+/g, ' ')
}

function sortNotebookEntries(list: NotebookEntry[]): NotebookEntry[] {
  return [...list].sort((a, b) => {
    if (a.savedByUser !== b.savedByUser) return a.savedByUser ? -1 : 1
    return b.updatedAt - a.updatedAt
  })
}

export function loadSceneNotebook(): NotebookEntry[] {
  if (typeof window === 'undefined') return []
  try {
    const raw = localStorage.getItem(SCENE_NOTEBOOK_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    const normalized = parsed.map(item => ({
      ...(item as NotebookEntry),
      tone: normalizeLegacyTone(
        String((item as any).tone ?? ''),
        (item as any).registerTag,
        `${(item as any).expr ?? ''} ${(item as any).sentence ?? ''}`
      ),
    }))
    return sortNotebookEntries(normalized)
  } catch {
    return []
  }
}

export function saveSceneNotebook(list: NotebookEntry[]): void {
  if (typeof window === 'undefined') return
  try {
    localStorage.setItem(SCENE_NOTEBOOK_KEY, JSON.stringify(sortNotebookEntries(list)))
  } catch {
    // ignore storage quota errors
  }
}

export interface SceneBackupSnapshot {
  progress: SceneProgressMap
  mode: SceneTypingMode
  notebook: NotebookEntry[]
}

export function exportSceneStorageSnapshot(): SceneBackupSnapshot {
  return {
    progress: loadSceneProgress(),
    mode: loadSceneTypingMode(),
    notebook: loadSceneNotebook(),
  }
}

export function restoreSceneStorageSnapshot(snapshot: unknown): boolean {
  if (typeof window === 'undefined' || !snapshot || typeof snapshot !== 'object') {
    return false
  }
  const obj = snapshot as Record<string, unknown>
  let restored = false

  if (obj.progress && typeof obj.progress === 'object' && !Array.isArray(obj.progress)) {
    const cleanProgress: SceneProgressMap = {}
    for (const [sceneId, endings] of Object.entries(obj.progress as Record<string, unknown>)) {
      if (Array.isArray(endings)) {
        cleanProgress[sceneId] = endings.filter((id): id is string => typeof id === 'string')
      }
    }
    try {
      localStorage.setItem(SCENE_PROGRESS_KEY, JSON.stringify(cleanProgress))
      restored = true
    } catch {
      // ignore storage quota errors
    }
  }

  if (obj.mode === 'full' || obj.mode === 'cloze' || obj.mode === 'blind') {
    saveSceneTypingMode(obj.mode)
    restored = true
  }

  if (Array.isArray(obj.notebook)) {
    const validEntries = obj.notebook
      .filter((item): item is NotebookEntry => Boolean(item && typeof item === 'object' && typeof (item as any).expr === 'string'))
      .map(item => ({
        ...item,
        id: item.id || normalizePhraseId(item.expr),
        tone: normalizeLegacyTone(
          String((item as any).tone ?? ''),
          (item as any).registerTag,
          `${item.expr ?? ''} ${item.sentence ?? ''}`
        ),
        savedByUser: Boolean(item.savedByUser),
        practicedCount: Number(item.practicedCount) || 0,
        updatedAt: Number(item.updatedAt) || Date.now(),
      }))
    saveSceneNotebook(validEntries)
    restored = true
  }

  return restored
}

export function toggleSavePhrase(payload: NotebookSavePayload): { list: NotebookEntry[]; saved: boolean } {
  const list = loadSceneNotebook()
  const id = normalizePhraseId(payload.expr)
  const now = Date.now()
  const idx = list.findIndex(item => item.id === id)

  if (idx >= 0) {
    const existing = list[idx]!
    const nextSaved = !existing.savedByUser
    const updated: NotebookEntry = {
      ...existing,
      ...payload,
      id,
      savedByUser: nextSaved,
      updatedAt: now,
    }
    const nextList = sortNotebookEntries([...list.slice(0, idx), updated, ...list.slice(idx + 1)])
    saveSceneNotebook(nextList)
    return { list: nextList, saved: nextSaved }
  }

  const created: NotebookEntry = {
    ...payload,
    id,
    savedByUser: true,
    practicedCount: 0,
    updatedAt: now,
  }
  const nextList = sortNotebookEntries([created, ...list])
  saveSceneNotebook(nextList)
  return { list: nextList, saved: true }
}

export function autoCollectTurnTips(scene: CampusScene, choice: SceneChoice): NotebookEntry[] {
  const list = loadSceneNotebook()
  const byId = new Map(list.map(item => [item.id, item]))
  let changed = false
  const now = Date.now()

  for (let i = 0; i < choice.tips.length; i++) {
    const t = choice.tips[i]!
    const id = normalizePhraseId(t.expr)
    if (!id) continue
    const existing = byId.get(id)
    if (existing) {
      if (!existing.chinglish || !existing.transfer || !existing.pattern) {
        byId.set(id, {
          ...existing,
          chinglish: existing.chinglish || t.chinglish,
          transfer: existing.transfer || t.transfer,
          note: existing.note || t.note,
          pattern: existing.pattern || t.pattern,
          patternMeaning: existing.patternMeaning || t.patternMeaning,
          swaps: existing.swaps?.length ? existing.swaps : t.swaps,
        })
        changed = true
      }
      continue
    }
    byId.set(id, {
      id,
      expr: t.expr,
      chinglish: t.chinglish,
      note: t.note,
      transfer: t.transfer,
      pattern: t.pattern,
      patternMeaning: t.patternMeaning,
      swaps: t.swaps,
      sentence: choice.text,
      sentenceCn: choice.cn,
      tone: choice.tone,
      toneLabel: choice.toneLabel,
      registerTag: choice.registerTag,
      sceneId: scene.id,
      sceneTitle: scene.title,
      savedByUser: false,
      practicedCount: 0,
      updatedAt: now - i,
    })
    changed = true
  }

  const nextList = sortNotebookEntries(Array.from(byId.values()))
  if (changed) {
    saveSceneNotebook(nextList)
  }
  return nextList
}

export function removeNotebookEntry(id: string): NotebookEntry[] {
  const nextList = loadSceneNotebook().filter(item => item.id !== id)
  saveSceneNotebook(nextList)
  return nextList
}

export function recordNotebookPractice(id: string): NotebookEntry[] {
  const list = loadSceneNotebook()
  const now = Date.now()
  const nextList = sortNotebookEntries(
    list.map(item =>
      item.id === id
        ? { ...item, practicedCount: (item.practicedCount || 0) + 1, updatedAt: now }
        : item
    )
  )
  saveSceneNotebook(nextList)
  return nextList
}

export function seedStarterNotebook(scenes: CampusScene[]): NotebookEntry[] {
  const list = loadSceneNotebook()
  const byId = new Map(list.map(item => [item.id, item]))
  let stamp = Date.now()

  for (const scene of scenes) {
    let picked = 0
    const orderedNodes = [
      scene.nodes[scene.startNodeId],
      ...Object.values(scene.nodes).filter(n => n.id !== scene.startNodeId),
    ].filter((n): n is SceneNode => Boolean(n))

    for (const node of orderedNodes) {
      if (picked >= 2) break
      for (const c of node.choices ?? []) {
        if (picked >= 2) break
        const firstTip = c.tips[0]
        if (!firstTip) continue
        const id = normalizePhraseId(firstTip.expr)
        if (!id || byId.has(id)) continue
        byId.set(id, {
          id,
          expr: firstTip.expr,
          chinglish: firstTip.chinglish,
          note: firstTip.note,
          transfer: firstTip.transfer,
          sentence: c.text,
          sentenceCn: c.cn,
          tone: c.tone,
          toneLabel: c.toneLabel,
          registerTag: c.registerTag,
          sceneId: scene.id,
          sceneTitle: scene.title,
          savedByUser: false,
          practicedCount: 0,
          updatedAt: stamp--,
        })
        picked++
      }
    }
  }

  const nextList = sortNotebookEntries(Array.from(byId.values()))
  saveSceneNotebook(nextList)
  return nextList
}

export async function launchEmotionDictPractice(router: Router): Promise<void> {
  const base = useBaseStore()
  const runtimeStore = useRuntimeStore()
  const settingStore = useSettingStore()
  const wordPersistence = usePracticeWordPersistence()

  if (![WordPracticeMode.Free, WordPracticeMode.System].includes(settingStore.wordPracticeMode)) {
    settingStore.wordPracticeMode = WordPracticeMode.System
  }

  if (base.sdict.id === 'Emotion_Output' && base.sdict.words?.length) {
    runtimeStore.routeData = null
    await router.push('/practice-words/Emotion_Output')
    return
  }

  if (base.sdict.id !== 'Emotion_Output') {
    const cache = await getPracticeWordCacheLocal()
    if (cache) {
      flushStatToStore((cache as any)?.statStoreData)
      await wordPersistence.clear()
    }
  }

  const list = await fetchDictListJson(DICT_LIST.WORD.ALL)
  const meta = list.find(item => item.id === 'Emotion_Output')
  if (!meta) {
    throw new Error('未在词库列表中找到 Emotion_Output')
  }

  const fullDict = await _getDictDataByUrl(getDefaultDict(meta))
  await base.changeDict(fullDict)
  runtimeStore.routeData = { taskWords: getCurrentStudyWord() }
  await router.push('/practice-words/Emotion_Output')
}
