import { withAppBaseURL } from './base-url.ts'
import { normalizeWordForLookup, stripWordPunctuation } from './wordLookup.ts'

/** 词族 / 构词来源类型（用于 UI 标签清晰区分：古典词根 / 历史同源词 / 词族衍生 / 合成词） */
export type WordRootSourceKind = 'root' | 'cognate' | 'affix' | 'compound'

/** 词根词缀拆解：单个语素 */
export interface MorphemePart {
  /** 展示文本，例如 "pre-"、"dict"、"-ion" */
  t: string
  /** 角色：p = 前缀，r = 词根/核心词干，s = 后缀 */
  k: 'p' | 'r' | 's'
  /** 简明中文含义，例如 "在前"、"说"、"名词" */
  m: string
}

/** 扩展词族条目（历史同源词组 / 核心词干衍生族 / 合成词族） */
export interface WordFamilyEntry {
  kind: 'cognate' | 'affix' | 'compound'
  title: string
  family: RootFamilyMember[]
}

/** 同根词族成员 */
export interface RootFamilyMember {
  /** 词族成员（小写展示形式），须存在于已安装词库 */
  w: string
  /** 简短中文释义（2-8 字） */
  c: string
}

/** 易混词 / 同根近义辨析项（《说文解字》对比记忆） */
export interface RootCompareItem {
  /** 对比词（小写），点击可跳转查词 */
  w: string
  /** 一句话辨析差异（中文） */
  diff: string
}

/** 《英语说文解字》主题词群（跨词根同主题同组词） */
export interface RootThemeEntry {
  id: string
  title: string
  desc: string
  members: RootFamilyMember[]
}

/** 词根目录条目 */
export interface RootCatalogEntry {
  /** 词根展示形式，例如 "dict / dic" */
  forms: string
  /** 语源与词源原形，例如 "拉丁语 dicere" */
  origin: string
  /** 词根核心中文含义，例如 "说、宣告" */
  meaning: string
  /** 《英语说文解字》主题标签，例如 "说文解字 · 言谈表达" */
  wpme?: string
  /** 一句话记忆钩子 */
  tip?: string
  /** 精选同根词族（最多 12 个） */
  family: RootFamilyMember[]
}

/** 单词的词根拆解原始条目 */
export interface WordRootRawEntry {
  /** 结构化语素拆解（纯历史同源或词干中心词条可为空数组） */
  p: MorphemePart[]
  /** 来源分类：root（默认古典词根）/ cognate（历史同源词）/ affix（词族衍生） */
  src?: WordRootSourceKind
  /** 主词根 ID，须存在于 roots 中 */
  r?: string
  /** 可选第二词根 ID，用于 biography、empathy 这类双词根词 */
  r2?: string
  /** 可选扩展词族 ID，须存在于 families 中 */
  g?: string
  /** 所属《说文解字》主题词群 ID，须存在于 themes 中 */
  th?: string
  /** 派生词所桥接到的核心词（例如 prediction -> predict） */
  base?: string
  /** WPME「先概念后单词」核心画面/行为特征（中文） */
  idea?: string
  /** 一句话构词或溯源逻辑（中文，<= 75 字） */
  l?: string
  /** 可选的词源/记忆故事钩子（<= 90 字） */
  n?: string
  /** 易混/同根辨析对 */
  cmp?: RootCompareItem[]
  /** 不剧透英文拼写的回忆线索（供默写/听写阶段提示） */
  clue?: string
}

/** 词根词缀数据集（public/dicts/en/word/word_roots.json） */
export interface WordRootsDataset {
  version: number
  roots: Record<string, RootCatalogEntry>
  families?: Record<string, WordFamilyEntry>
  themes?: Record<string, Omit<RootThemeEntry, 'id'>>
  words: Record<string, WordRootRawEntry>
}

/** 解析后的单词词根信息（供 UI 直接渲染） */
export interface ResolvedWordRoot {
  /** 实际命中的词条（小写） */
  word: string
  /** 来源类型：古典词根 / 历史同源 / 词族衍生 */
  source: WordRootSourceKind
  /** 若由派生桥接命中，记录所指向的核心词 */
  base?: string
  /** 扩展词族标题（如「核心词 consider（考虑）」或「历史词源 · 同源词」） */
  familyTitle?: string
  parts: MorphemePart[]
  primaryRoot: RootCatalogEntry | null
  secondaryRoot: RootCatalogEntry | null
  theme: RootThemeEntry | null
  idea?: string
  logic?: string
  note?: string
  cmp: RootCompareItem[]
  clue: string
  /** 同根 / 同源 / 词族同组词 */
  family: RootFamilyMember[]
  /** 同 WPME 主题跨词根同组词（已对 family 去重） */
  themePeers: RootFamilyMember[]
}

export interface RootSourceDisplayMeta {
  rowLabel: string
  shortLabel: string
  sourceBadge: string
  pillClass: '' | 'is-cognate' | 'is-affix' | 'is-compound'
}

/** 各来源展示标签单一事实来源（供面板、说文卡、查词浮窗复用） */
export const ROOT_SOURCE_META: Record<WordRootSourceKind, RootSourceDisplayMeta> = {
  root: {
    rowLabel: '同根串记',
    shortLabel: '同根',
    sourceBadge: '古典词根',
    pillClass: '',
  },
  cognate: {
    rowLabel: '同源词',
    shortLabel: '同源',
    sourceBadge: '同源词',
    pillClass: 'is-cognate',
  },
  affix: {
    rowLabel: '词族衍生',
    shortLabel: '词族',
    sourceBadge: '词族衍生',
    pillClass: 'is-affix',
  },
  compound: {
    rowLabel: '合成串记',
    shortLabel: '合成',
    sourceBadge: '合成词',
    pillClass: 'is-compound',
  },
}

const WORD_ROOTS_PATH = '/dicts/en/word/word_roots.json'
/** 同根词族最多展示数量 */
const FAMILY_LIMIT = 10
/** 主词族少于该数量时，补充第二词根的词族 */
const PRIMARY_FAMILY_MIN = 4
/** 从第二词根补充的词族上限 */
const SECONDARY_FAMILY_LIMIT = 3
/** 同主题同组词最多展示数量 */
const THEME_PEER_LIMIT = 12

let dataset: WordRootsDataset | null = null
let loadPromise: Promise<WordRootsDataset | null> | null = null

function asText(value: unknown): string {
  return typeof value === 'string' ? value.trim() : ''
}

function normalizePart(raw: unknown): MorphemePart | null {
  if (!raw || typeof raw !== 'object') return null
  const source = raw as Record<string, unknown>
  const t = asText(source.t)
  const k = source.k
  if (!t) return null
  if (k !== 'p' && k !== 'r' && k !== 's') return null
  return { t, k, m: asText(source.m) }
}

function normalizeFamily(raw: unknown): RootFamilyMember[] {
  if (!Array.isArray(raw)) return []
  const members: RootFamilyMember[] = []
  for (const item of raw) {
    if (!item || typeof item !== 'object') continue
    const source = item as Record<string, unknown>
    const w = asText(source.w).toLowerCase()
    if (!w) continue
    members.push({ w, c: asText(source.c) })
  }
  return members
}

function normalizeRoot(raw: unknown): RootCatalogEntry | null {
  if (!raw || typeof raw !== 'object') return null
  const source = raw as Record<string, unknown>
  const forms = asText(source.forms)
  const meaning = asText(source.meaning)
  if (!forms || !meaning) return null
  const entry: RootCatalogEntry = {
    forms,
    origin: asText(source.origin),
    meaning,
    family: normalizeFamily(source.family),
  }
  const wpme = asText(source.wpme)
  if (wpme) entry.wpme = wpme
  const tip = asText(source.tip)
  if (tip) entry.tip = tip
  return entry
}

function normalizeCompareList(raw: unknown): RootCompareItem[] {
  if (!Array.isArray(raw)) return []
  const items: RootCompareItem[] = []
  for (const item of raw) {
    if (!item || typeof item !== 'object') continue
    const source = item as Record<string, unknown>
    const w = asText(source.w).toLowerCase()
    const diff = asText(source.diff)
    if (!w || !diff) continue
    items.push({ w, diff })
  }
  return items
}

function normalizeWordEntry(raw: unknown): WordRootRawEntry | null {
  if (!raw || typeof raw !== 'object') return null
  const source = raw as Record<string, unknown>
  const parts = Array.isArray(source.p)
    ? source.p.map(normalizePart).filter((part): part is MorphemePart => !!part)
    : []
  const l = asText(source.l)
  const th = asText(source.th)
  const g = asText(source.g)
  if (!parts.length && !l && !th && !g) return null

  const entry: WordRootRawEntry = { p: parts }
  if (source.src === 'root' || source.src === 'cognate' || source.src === 'affix' || source.src === 'compound') {
    entry.src = source.src
  }
  const r = asText(source.r)
  if (r) entry.r = r
  const r2 = asText(source.r2)
  if (r2) entry.r2 = r2
  if (g) entry.g = g
  if (th) entry.th = th
  const base = asText(source.base).toLowerCase()
  if (base) entry.base = base
  const idea = asText(source.idea)
  if (idea) entry.idea = idea
  if (l) entry.l = l
  const n = asText(source.n)
  if (n) entry.n = n
  const cmp = normalizeCompareList(source.cmp)
  if (cmp.length) entry.cmp = cmp
  const clue = asText(source.clue)
  if (clue) entry.clue = clue
  return entry
}

function normalizeFamilyGroup(raw: unknown): WordFamilyEntry | null {
  if (!raw || typeof raw !== 'object') return null
  const source = raw as Record<string, unknown>
  const family = normalizeFamily(source.family)
  if (!family.length) return null
  return {
    kind: source.kind === 'affix' || source.kind === 'compound' ? source.kind : 'cognate',
    title: asText(source.title),
    family,
  }
}

function normalizeTheme(raw: unknown): Omit<RootThemeEntry, 'id'> | null {
  if (!raw || typeof raw !== 'object') return null
  const source = raw as Record<string, unknown>
  const title = asText(source.title)
  if (!title) return null
  const members = normalizeFamily(source.members)
  if (!members.length) return null
  return {
    title,
    desc: asText(source.desc),
    members,
  }
}

/** 数据来自构建产物，做一次轻量清洗，避免脏条目让渲染崩溃 */
function normalizeDataset(raw: unknown): WordRootsDataset | null {
  if (!raw || typeof raw !== 'object') return null
  const source = raw as Record<string, unknown>
  const roots: Record<string, RootCatalogEntry> = {}
  if (source.roots && typeof source.roots === 'object') {
    for (const [id, value] of Object.entries(source.roots as Record<string, unknown>)) {
      const key = asText(id)
      if (!key) continue
      const entry = normalizeRoot(value)
      if (entry) roots[key] = entry
    }
  }
  const families: Record<string, WordFamilyEntry> = {}
  if (source.families && typeof source.families === 'object') {
    for (const [id, value] of Object.entries(source.families as Record<string, unknown>)) {
      const key = asText(id)
      if (!key) continue
      const entry = normalizeFamilyGroup(value)
      if (entry) families[key] = entry
    }
  }
  const themes: Record<string, Omit<RootThemeEntry, 'id'>> = {}
  if (source.themes && typeof source.themes === 'object') {
    for (const [id, value] of Object.entries(source.themes as Record<string, unknown>)) {
      const key = asText(id)
      if (!key) continue
      const entry = normalizeTheme(value)
      if (entry) themes[key] = entry
    }
  }
  const words: Record<string, WordRootRawEntry> = {}
  if (source.words && typeof source.words === 'object') {
    for (const [word, value] of Object.entries(source.words as Record<string, unknown>)) {
      const key = asText(word).toLowerCase()
      if (!key) continue
      const entry = normalizeWordEntry(value)
      if (entry) words[key] = entry
    }
  }
  if (!Object.keys(words).length) return null
  const version = Number(source.version)
  return { version: Number.isFinite(version) ? version : 1, roots, families, themes, words }
}

async function loadWordRoots(): Promise<WordRootsDataset | null> {
  try {
    const res = await fetch(withAppBaseURL(WORD_ROOTS_PATH))
    if (!res.ok) return null
    dataset = normalizeDataset(await res.json())
    return dataset
  } catch {
    return null
  }
}

/** 懒加载词根数据集（单例 Promise，只成功加载一次；失败静默返回 null，可重试） */
export function ensureWordRootsIndex(): Promise<WordRootsDataset | null> {
  if (dataset) return Promise.resolve(dataset)
  if (loadPromise) return loadPromise
  if (typeof window === 'undefined' || typeof fetch !== 'function') return Promise.resolve(null)
  loadPromise = loadWordRoots().then(result => {
    loadPromise = null
    return result
  })
  return loadPromise
}

/** 词根数据集是否已经就绪 */
export function isWordRootsLoaded(): boolean {
  return dataset !== null
}

const MORPHEME_ROLE_ZH: Record<MorphemePart['k'], string> = {
  p: '前缀',
  r: '词根',
  s: '后缀',
}

function buildFallbackClue(
  entry: WordRootRawEntry,
  primaryRoot: RootCatalogEntry | null,
  secondaryRoot: RootCatalogEntry | null
): string {
  // 默写/听写阶段仅提示语素中文义，避免剧透英文字母
  if (!entry.p.length) {
    return entry.idea ? `画面：${entry.idea}` : ''
  }
  let rootIndex = 0
  const pieces = entry.p.map(part => {
    const label =
      part.k === 'r'
        ? entry.src === 'compound'
          ? '部件'
          : entry.src === 'affix'
            ? '核心词'
            : MORPHEME_ROLE_ZH[part.k]
        : MORPHEME_ROLE_ZH[part.k]
    let hint = part.m
    if (part.k === 'r') {
      if (!hint) {
        hint = rootIndex === 0 ? (primaryRoot?.meaning ?? '') : (secondaryRoot?.meaning ?? '')
      }
      rootIndex++
    }
    return hint ? `${label}[${hint}]` : label
  })
  const structure = pieces.join(' + ')
  return entry.idea ? `画面：${entry.idea} · ${structure}` : `结构：${structure}`
}

/** 语素角色 -> 样式类名 */
export const MORPHEME_ROLE_CLASS: Record<MorphemePart['k'], string> = {
  p: 'is-prefix',
  r: 'is-root',
  s: 'is-suffix',
}

/** 同步读取已加载的词根信息，未加载或未收录时返回 null */
export function peekWordRoot(word: string): ResolvedWordRoot | null {
  if (!dataset) return null
  const token = stripWordPunctuation((word ?? '').trim()).toLowerCase()
  if (!token) return null

  const candidates = normalizeWordForLookup(word)
  if (token.length >= 6) {
    for (const suf of ['ly', 'ness', 'ment']) {
      if (token.endsWith(suf) && token.length - suf.length >= 4) {
        candidates.push(token.slice(0, -suf.length))
      }
    }
  }

  let matchedWord = ''
  let entry: WordRootRawEntry | null = null
  const exact = dataset.words[token]
  if (exact) {
    matchedWord = token
    entry = exact
  } else {
    for (const candidate of candidates) {
      const key = candidate.toLowerCase()
      const hit = dataset.words[key]
      if (hit) {
        matchedWord = key
        entry = hit
        break
      }
    }
  }
  if (!entry) return null

  const parts = entry.p
  const primaryRoot = entry.r ? (dataset.roots[entry.r] ?? null) : null
  const secondaryRoot = entry.r2 ? (dataset.roots[entry.r2] ?? null) : null
  const groupEntry = entry.g ? (dataset.families?.[entry.g] ?? null) : null
  const rawTheme = entry.th ? (dataset.themes?.[entry.th] ?? null) : null
  const theme: RootThemeEntry | null = rawTheme && entry.th ? { id: entry.th, ...rawTheme } : null
  const source: WordRootSourceKind =
    entry.src === 'cognate' || entry.src === 'affix' || entry.src === 'compound'
      ? entry.src
      : groupEntry?.kind ?? 'root'

  const excluded = new Set<string>([token, matchedWord])
  for (const candidate of candidates) excluded.add(candidate.toLowerCase())

  const family: RootFamilyMember[] = []
  const seen = new Set<string>()
  const pushMember = (member: RootFamilyMember, limit: number) => {
    if (family.length >= limit) return
    const key = member.w.toLowerCase()
    if (!key || excluded.has(key) || seen.has(key)) return
    seen.add(key)
    family.push({ w: key, c: member.c })
  }

  // 若当前词由派生桥接而来，优先把核心原词放在同组词第一位
  if (entry.base && !excluded.has(entry.base)) {
    const baseMember =
      primaryRoot?.family.find(m => m.w.toLowerCase() === entry.base) ??
      groupEntry?.family.find(m => m.w.toLowerCase() === entry.base) ??
      secondaryRoot?.family.find(m => m.w.toLowerCase() === entry.base) ??
      rawTheme?.members.find(m => m.w.toLowerCase() === entry.base)
    if (baseMember) pushMember(baseMember, FAMILY_LIMIT)
  }

  if (primaryRoot) {
    for (const member of primaryRoot.family) pushMember(member, FAMILY_LIMIT)
  }
  if (groupEntry) {
    for (const member of groupEntry.family) pushMember(member, FAMILY_LIMIT)
  }
  if (secondaryRoot && family.length < PRIMARY_FAMILY_MIN) {
    const target = Math.min(FAMILY_LIMIT, family.length + SECONDARY_FAMILY_LIMIT)
    for (const member of secondaryRoot.family) pushMember(member, target)
  }

  const themePeers: RootFamilyMember[] = []
  if (rawTheme) {
    for (const member of rawTheme.members) {
      if (themePeers.length >= THEME_PEER_LIMIT) break
      const key = member.w.toLowerCase()
      if (!key || excluded.has(key) || seen.has(key)) continue
      seen.add(key)
      themePeers.push({ w: key, c: member.c })
    }
  }

  return {
    word: matchedWord,
    source,
    base: entry.base,
    familyTitle: groupEntry?.title || undefined,
    parts,
    primaryRoot,
    secondaryRoot,
    theme,
    idea: entry.idea,
    logic: entry.l,
    note: entry.n,
    cmp: (entry.cmp ?? []).filter(item => !excluded.has(item.w)),
    clue: entry.clue || buildFallbackClue(entry, primaryRoot, secondaryRoot),
    family,
    themePeers,
  }
}
