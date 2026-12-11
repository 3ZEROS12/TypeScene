import { queryWord } from '../apis/words.ts'
import { AppEnv } from '../config/env.ts'
import { useBaseStore } from '../stores/base.ts'
import { isLocalRuntimeHost, withAppBaseURL } from './base-url.ts'
import type { Word } from '../types/types.ts'

const lookupCache = new Map<string, Word | null>()

export interface WordLookupResolution {
  query: string
  candidates: string[]
  data: Word | null
}

/** 常见不规则变形 -> 原形 */
const IRREGULAR_FORMS: Record<string, string> = {
  went: 'go',
  gone: 'go',
  taken: 'take',
  took: 'take',
  seen: 'see',
  saw: 'see',
  came: 'come',
  made: 'make',
  said: 'say',
  told: 'tell',
  thought: 'think',
  bought: 'buy',
  brought: 'bring',
  caught: 'catch',
  taught: 'teach',
  felt: 'feel',
  left: 'leave',
  kept: 'keep',
  slept: 'sleep',
  built: 'build',
  sent: 'send',
  spent: 'spend',
  lent: 'lend',
  meant: 'mean',
  learnt: 'learn',
  dealt: 'deal',
  lost: 'lose',
  won: 'win',
  held: 'hold',
  stood: 'stand',
  understood: 'understand',
  found: 'find',
  known: 'know',
  knew: 'know',
  grew: 'grow',
  grown: 'grow',
  threw: 'throw',
  thrown: 'throw',
  flew: 'fly',
  flown: 'fly',
  drew: 'draw',
  drawn: 'draw',
  wrote: 'write',
  written: 'write',
  chose: 'choose',
  chosen: 'choose',
  spoke: 'speak',
  spoken: 'speak',
  broke: 'break',
  broken: 'break',
  woke: 'wake',
  woken: 'wake',
  drove: 'drive',
  driven: 'drive',
  rode: 'ride',
  ridden: 'ride',
  rose: 'rise',
  risen: 'rise',
  fell: 'fall',
  fallen: 'fall',
  gave: 'give',
  given: 'give',
  ate: 'eat',
  eaten: 'eat',
  began: 'begin',
  begun: 'begin',
  drank: 'drink',
  drunk: 'drink',
  ran: 'run',
  sang: 'sing',
  sung: 'sing',
  sank: 'sink',
  sunk: 'sink',
  swam: 'swim',
  swum: 'swim',
  paid: 'pay',
  laid: 'lay',
  led: 'lead',
  read: 'read',
  met: 'meet',
  sat: 'sit',
  shot: 'shoot',
  children: 'child',
  men: 'man',
  women: 'woman',
  feet: 'foot',
  teeth: 'tooth',
  mice: 'mouse',
  lives: 'life',
  leaves: 'leaf',
  wolves: 'wolf',
  knives: 'knife',
  halves: 'half',
  selves: 'self',
  was: 'be',
  were: 'be',
  been: 'be',
  am: 'be',
  is: 'be',
  are: 'be',
  has: 'have',
  had: 'have',
  does: 'do',
  did: 'do',
  done: 'do',
  got: 'get',
  gotten: 'get',
  became: 'become',
  heard: 'hear',
  better: 'good',
  best: 'good',
  worse: 'bad',
  worst: 'bad',
  further: 'far',
  furthest: 'far',
  farther: 'far',
  farthest: 'far',
  elder: 'old',
  eldest: 'old',
  geese: 'goose',
}

const DOUBLED_CONSONANT_RE = /(bb|dd|ff|gg|ll|mm|nn|pp|rr|ss|tt|zz)$/

export function stripWordPunctuation(word: string): string {
  return word.replace(/^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$/g, '')
}

/** 生成查词候选：原词、小写、常见不规则变形以及规则词形还原结果（按优先级去重） */
export function normalizeWordForLookup(raw: string): string[] {
  const token = stripWordPunctuation(raw.trim())
  if (!token) return []

  const candidates: string[] = []
  const push = (value: string) => {
    if (!value) return
    if (!candidates.includes(value)) candidates.push(value)
  }

  push(token)
  const lower = token.toLowerCase()
  push(lower)

  const irregular = IRREGULAR_FORMS[lower]
  if (irregular) push(irregular)

  if (lower.endsWith('ies') && lower.length > 4) {
    push(`${lower.slice(0, -3)}y`)
  }
  if (lower.endsWith('ves') && lower.length > 4) {
    push(`${lower.slice(0, -3)}f`)
    push(`${lower.slice(0, -3)}fe`)
  }
  if (lower.endsWith('es') && lower.length > 3) {
    push(lower.slice(0, -2))
    push(lower.slice(0, -1))
  }
  if (
    lower.endsWith('s') &&
    lower.length > 2 &&
    !lower.endsWith('ss') &&
    !lower.endsWith('us') &&
    !lower.endsWith('is')
  ) {
    push(lower.slice(0, -1))
  }
  if (lower.endsWith('ied') && lower.length > 4) {
    push(`${lower.slice(0, -3)}y`)
  }
  if (lower.endsWith('ed') && lower.length > 3) {
    const base = lower.slice(0, -2)
    // 若去掉 -ed 后是“单短元音+单辅音”结尾（如 stared->star, hoped->hop），应优先还原为开音节加 -e（stare/hope）
    if (/[^aeiou][aeiou][bcdfghjklmnpqrstvwxz]$/.test(base) && !DOUBLED_CONSONANT_RE.test(base)) {
      push(`${base}e`)
      push(base)
    } else {
      push(base)
      push(`${base}e`)
    }
    if (DOUBLED_CONSONANT_RE.test(base)) push(base.slice(0, -1))
  }
  if (lower.endsWith('ing') && lower.length > 4) {
    const base = lower.slice(0, -3)
    if (/[^aeiou][aeiou][bcdfghjklmnpqrstvwxz]$/.test(base) && !DOUBLED_CONSONANT_RE.test(base)) {
      push(`${base}e`)
      push(base)
    } else {
      push(base)
      push(`${base}e`)
    }
    if (base.endsWith('y') && base.length >= 2) push(`${base.slice(0, -1)}ie`)
    if (DOUBLED_CONSONANT_RE.test(base)) push(base.slice(0, -1))
  }
  if ((lower.endsWith('er') || lower.endsWith('est')) && lower.length > 4) {
    const suffix = lower.endsWith('est') ? 'est' : 'er'
    const base = lower.slice(0, -suffix.length)
    push(base)
    push(`${base}e`)
    if (DOUBLED_CONSONANT_RE.test(base)) push(base.slice(0, -1))
    if (base.endsWith('i')) push(`${base.slice(0, -1)}y`)
  }

  return candidates
}

const LOCAL_DICT_FILES = [
  'WPME_Roots.json',
  'Oxford5000.json',
  'IELTS_3_T.json',
  'IELTSVocabularyBible.json',
  'TOEFL_Writing_HighFreq.json',
  'CET4_T.json',
  'Longman_Communication_3000.json',
]

const localWordIndex = new Map<string, Word>()
const commonWordSet = new Set<string>()
let localIndexPromise: Promise<void> | null = null
let localIndexLoaded = false

function indexKey(word: string | undefined): string {
  return stripWordPunctuation((word ?? '').trim()).toLowerCase()
}

function wordRichness(word: Word): number {
  let score = 0
  if (word.phonetic0?.trim()) score += 4
  if (word.phonetic1?.trim()) score += 4
  if (Array.isArray(word.trans)) score += word.trans.filter(item => item?.cn?.trim()).length * 2
  if (Array.isArray(word.phrases)) score += word.phrases.length
  if (Array.isArray(word.sentences)) score += word.sentences.length * 0.5
  return score
}

async function loadLocalWordIndex() {
  if (typeof window === 'undefined' || typeof fetch !== 'function') return
  const indexPaths = isLocalRuntimeHost()
    ? ['/dicts/en/word/lookup_index.local.json', '/dicts/en/word/lookup_index.json']
    : ['/dicts/en/word/lookup_index.json']
  for (const indexPath of indexPaths) {
    try {
      const res = await fetch(withAppBaseURL(indexPath))
      if (!res.ok) continue
      const payload = await res.json()
      const words = Array.isArray(payload?.words) ? (payload.words as Word[]) : null
      if (words && words.length > 0) {
        for (const word of words) {
          addToIndex(localWordIndex, word)
        }
        if (Array.isArray(payload?.common)) {
          for (const key of payload.common) {
            if (typeof key === 'string' && key) commonWordSet.add(key)
          }
        }
        return
      }
    } catch {}
  }

  await Promise.all(
    LOCAL_DICT_FILES.map(async file => {
      try {
        const res = await fetch(withAppBaseURL(`/dicts/en/word/${file}`))
        if (!res.ok) return
        const data = await res.json()
        if (!Array.isArray(data)) return
        const isCommonFile = file === 'Longman_Communication_3000.json'
        for (const word of data as Word[]) {
          addToIndex(localWordIndex, word)
          if (isCommonFile) {
            const k = indexKey(word?.word)
            if (k) commonWordSet.add(k)
          }
        }
      } catch {}
    })
  )
}

/** 懒加载本地词库索引（单例 Promise，只加载一次，失败也静默忽略） */
export function ensureLocalWordIndex(): Promise<void> {
  if (localIndexLoaded) return Promise.resolve()
  if (!localIndexPromise) {
    localIndexPromise = loadLocalWordIndex()
      .catch(() => {})
      .then(() => {
        localIndexLoaded = true
      })
  }
  return localIndexPromise
}

/** 当前已加载的词典词表（学习词典 + 全部词书） */
function loadedWordPools(): Word[][] {
  const baseStore = useBaseStore()
  const pools: Word[][] = []
  const studyWords = baseStore.sdict?.words
  if (Array.isArray(studyWords)) pools.push(studyWords)
  const bookList = baseStore.word?.bookList
  if (Array.isArray(bookList)) {
    for (const book of bookList) {
      if (Array.isArray(book?.words)) pools.push(book.words)
    }
  }
  return pools
}

function mergeWordEntries(richer: Word, other: Word): Word {
  const baseTrans = Array.isArray(richer.trans) ? richer.trans : []
  const extraTrans = Array.isArray(other.trans) ? other.trans : []
  if (!extraTrans.length) return richer
  const seenPos = new Set(baseTrans.map(t => String(t?.pos ?? '').trim().toLowerCase()))
  const merged = [...baseTrans]
  let changed = false
  for (const item of extraTrans) {
    if (!item?.cn?.trim()) continue
    const posKey = String(item.pos ?? '').trim().toLowerCase()
    if (!seenPos.has(posKey)) {
      seenPos.add(posKey)
      merged.push(item)
      changed = true
    }
  }
  return changed ? { ...richer, trans: merged } : richer
}

function addToIndex(index: Map<string, Word>, word: Word | null | undefined) {
  if (!word) return
  const key = indexKey(word.word)
  if (!key) return
  const existing = index.get(key)
  if (!existing) {
    index.set(key, word)
    return
  }
  if (wordRichness(word) > wordRichness(existing)) {
    index.set(key, mergeWordEntries(word, existing))
  } else {
    index.set(key, mergeWordEntries(existing, word))
  }
}

const poolIndexCache = new WeakMap<Word[], { length: number; index: Map<string, Word> }>()

/** 词书词表的查找索引，按数组长度失效（词书加载/追加后自动重建） */
function poolIndex(pool: Word[]): Map<string, Word> {
  const cached = poolIndexCache.get(pool)
  if (cached && cached.length === pool.length) return cached.index
  const index = new Map<string, Word>()
  for (const word of pool) addToIndex(index, word)
  poolIndexCache.set(pool, { length: pool.length, index })
  return index
}

function findInLoadedDictionaries(candidates: string[]): Word | null {
  let pools: Word[][]
  try {
    pools = loadedWordPools()
  } catch {
    return null
  }
  if (!pools.length) return null

  for (const pool of pools) {
    const index = poolIndex(pool)
    if (!index.size) continue
    for (const candidate of candidates) {
      const hit = index.get(candidate.toLowerCase())
      if (hit) return hit
    }
  }
  return null
}

/** 判断词（含常见词形变体）是否属于朗文 3000 常用词 */
export function isCommonLocalWord(rawWord: string): boolean {
  const token = stripWordPunctuation((rawWord ?? '').trim())
  if (!token) return false
  const candidates = normalizeWordForLookup(token)
  const lower = token.toLowerCase()
  if (lower.endsWith('ly') && lower.length > 5) {
    candidates.push(lower.slice(0, -2))
    if (lower.endsWith('ily')) candidates.push(`${lower.slice(0, -3)}y`)
  }
  for (const candidate of candidates) {
    if (commonWordSet.has(candidate.toLowerCase())) return true
  }
  return false
}

/** 同步查本地词库（已加载的词典 + 已加载的本地索引），不发网络请求 */
export function peekLocalWord(rawWord: string): Word | null {
  const candidates = normalizeWordForLookup(rawWord)
  if (!candidates.length) return null

  const loadedHit = findInLoadedDictionaries(candidates)
  if (loadedHit) return loadedHit

  for (const candidate of candidates) {
    const hit = localWordIndex.get(candidate.toLowerCase())
    if (hit) return hit
  }
  return null
}

/** 查词入口：优先命中本地词库，只有本地没有时才请求在线词典。 */
export async function resolveWordLookup(rawWord: string): Promise<WordLookupResolution> {
  const query = stripWordPunctuation(rawWord.trim())
  const candidates = normalizeWordForLookup(rawWord)
  if (!query) return { query: '', candidates, data: null }

  const cacheKey = query.toLowerCase()
  const cached = lookupCache.get(cacheKey)
  if (cached) return { query, candidates, data: cached }

  let data = peekLocalWord(query)
  if (!data && !localIndexLoaded) {
    await ensureLocalWordIndex()
    data = peekLocalWord(query)
  }
  if (data) {
    lookupCache.set(cacheKey, data)
    return { query, candidates, data }
  }

  if (AppEnv.CAN_REQUEST) {
    try {
      const res = await queryWord({ word: query })
      data = res.success && res.data ? res.data : null
    } catch {
      data = null
    }
  }
  if (data) lookupCache.set(cacheKey, data)
  return { query, candidates, data }
}

export function splitEnglishText(text: string): { text: string; isWord: boolean }[] {
  if (!text) return []
  const tokens: { text: string; isWord: boolean }[] = []
  const regex = /[a-zA-Z]+(?:'[a-zA-Z]+)?|[^a-zA-Z]+/g
  let match: RegExpExecArray | null
  while ((match = regex.exec(text)) !== null) {
    const token = match[0]
    tokens.push({ text: token, isWord: /[a-zA-Z]/.test(token) })
  }
  return tokens
}

function escapeRegExp(string: string): string {
  return string.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

export function getWordRegexes(word: string): RegExp[] {
  const normalized = word.trim().toLowerCase()
  if (!normalized) return []
  const escaped = escapeRegExp(normalized)
  const patterns = [
    `\\b${escaped}\\b`,
    `\\b${escaped}s\\b`,
    `\\b${escaped}es\\b`,
    `\\b${escaped}ed\\b`,
    `\\b${escaped}ing\\b`,
  ]
  return Array.from(new Set(patterns)).map(pattern => new RegExp(pattern, 'gi'))
}

const SHORT_CVC_RE = /^[bcdfghjklmnpqrstvwxz][aeiou][bcdfghjklmnpqrstvz]$/

/** 判断单个英文 token 是否匹配目标单词或其常见屈折/不规则变形 */
export function matchesTargetWordForm(token: string, targetWord: string): boolean {
  const target = stripWordPunctuation(targetWord.trim()).toLowerCase()
  if (!target || /\s/.test(target)) return false

  const rawToken = token.trim().replace(/(?:'s|’s|'|’)$/i, '')
  const cleanToken = stripWordPunctuation(rawToken).toLowerCase()
  if (!cleanToken) return false
  if (cleanToken === target) return true
  if (SHORT_CVC_RE.test(target) && (cleanToken === `${target}er` || cleanToken === `${target}est`)) {
    return false
  }

  return normalizeWordForLookup(cleanToken).includes(target)
}

/** 判断单个 token 是否为目标单词（含常见变形），逻辑与 SentenceHightLightWord 一致 */
export function isHighlightToken(token: string, highlightWord: string): boolean {
  return matchesTargetWordForm(token, highlightWord)
}

/** 生成与 SentenceHightLightWord 相同的高亮 HTML */
export function buildHighlightedHtml(
  text: string,
  highlightWord: string,
  options: { highLight?: boolean; dictation?: boolean } = {}
): string {
  if (!text || !highlightWord) return text

  const classNames = [options.highLight !== false ? 'highlight-word' : '', options.dictation ? 'word-shadow' : '']
    .filter(Boolean)
    .join(' ')
  return splitEnglishText(text)
    .map(token =>
      token.isWord && matchesTargetWordForm(token.text, highlightWord)
        ? `<span class="${classNames}">${token.text}</span>`
        : token.text
    )
    .join('')
}
