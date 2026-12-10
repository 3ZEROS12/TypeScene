import type { SceneChoice, SceneTypingMode } from './scenes'

const AUTO_SKIP_SYMBOLS = new Set([',', '.', '?', '!', '-', '"'])
const ALNUM_RE = /[A-Za-z0-9]/

export interface RenderChar {
  char: string
  state: 'typed' | 'visible' | 'masked' | 'hint-first'
  isCursor: boolean
}

export interface RenderToken {
  text: string
  isWord: boolean
  isMasked: boolean
  chars: RenderChar[]
}

export function isAutoSkipSymbol(ch: string): boolean {
  return AUTO_SKIP_SYMBOLS.has(ch)
}

function charsEqual(actual: string, target: string, ignoreCase: boolean): boolean {
  if (!ignoreCase) return actual === target
  return actual.toLowerCase() === target.toLowerCase()
}

export function advanceOverSymbols(text: string, index: number, ignoreSymbol: boolean): number {
  if (!ignoreSymbol) return index
  let cur = index
  while (cur < text.length && isAutoSkipSymbol(text[cur]!)) {
    cur++
  }
  return cur
}

export function matchSceneKey(
  text: string,
  index: number,
  key: string,
  ignoreCase: boolean,
  ignoreSymbol: boolean
): { ok: boolean; nextIndex: number } {
  const cur = advanceOverSymbols(text, index, ignoreSymbol)
  if (cur >= text.length) {
    return { ok: false, nextIndex: cur }
  }

  const targetChar = text[cur]!
  if (targetChar === "'" && ignoreSymbol) {
    if (key === "'") {
      return { ok: true, nextIndex: advanceOverSymbols(text, cur + 1, ignoreSymbol) }
    }
    const nextChar = text[cur + 1]
    if (nextChar && charsEqual(key, nextChar, ignoreCase)) {
      return { ok: true, nextIndex: advanceOverSymbols(text, cur + 2, ignoreSymbol) }
    }
    return { ok: false, nextIndex: index }
  }

  if (charsEqual(key, targetChar, ignoreCase)) {
    return { ok: true, nextIndex: advanceOverSymbols(text, cur + 1, ignoreSymbol) }
  }

  return { ok: false, nextIndex: index }
}

export function findMatchingChoiceByKey(
  choices: SceneChoice[],
  key: string,
  ignoreCase: boolean,
  ignoreSymbol: boolean
): { choice: SceneChoice; nextIndex: number } | null {
  for (const choice of choices) {
    const res = matchSceneKey(choice.text, 0, key, ignoreCase, ignoreSymbol)
    if (res.ok) {
      return { choice, nextIndex: res.nextIndex }
    }
  }
  return null
}

export function stepBackSceneIndex(text: string, index: number, ignoreSymbol: boolean): number {
  if (index <= 0) return 0
  let cur = index - 1
  if (ignoreSymbol) {
    while (cur > 0 && isAutoSkipSymbol(text[cur]!)) {
      cur--
    }
    if (text[cur] === "'") {
      cur = Math.max(0, cur - 1)
    }
  }
  return cur
}

export function isSentenceComplete(text: string, index: number, ignoreSymbol: boolean): boolean {
  return advanceOverSymbols(text, index, ignoreSymbol) >= text.length
}

export function computeClozeMask(text: string, clozeList?: string[]): boolean[] {
  const mask = new Array<boolean>(text.length).fill(false)
  if (!clozeList?.length) return mask
  const lower = text.toLowerCase()

  for (const rawSpan of clozeList) {
    const span = rawSpan.trim().toLowerCase()
    if (!span) continue
    let from = 0
    while (from < lower.length) {
      const idx = lower.indexOf(span, from)
      if (idx === -1) break
      const end = Math.min(text.length, idx + span.length)
      for (let i = idx; i < end; i++) {
        if (ALNUM_RE.test(text[i]!)) {
          mask[i] = true
        }
      }
      from = idx + span.length
    }
  }
  return mask
}

export function buildSceneRenderChars(
  text: string,
  typedIndex: number,
  mode: SceneTypingMode,
  isActive: boolean,
  isRevealed: boolean,
  clozeList?: string[],
  maskFirstChar = false
): RenderChar[] {
  const safeTyped = Math.max(0, Math.min(typedIndex, text.length))
  const clozeMask = mode === 'cloze' ? computeClozeMask(text, clozeList) : null
  const out: RenderChar[] = []

  for (let i = 0; i < text.length; i++) {
    const ch = text[i]!
    const isCursor = isActive && i === safeTyped

    if (i < safeTyped) {
      out.push({ char: ch, state: 'typed', isCursor: false })
      continue
    }

    if (mode === 'full' || isRevealed) {
      out.push({ char: ch, state: 'visible', isCursor })
      continue
    }

    if (mode === 'cloze') {
      if (!clozeMask?.[i]) {
        out.push({ char: ch, state: 'visible', isCursor })
      } else if (!maskFirstChar && i === 0) {
        out.push({ char: ch, state: 'hint-first', isCursor })
      } else {
        out.push({ char: '_', state: 'masked', isCursor })
      }
      continue
    }

    // mode === 'blind'
    if (!ALNUM_RE.test(ch)) {
      out.push({ char: ch, state: 'visible', isCursor })
    } else if (!maskFirstChar && i === 0) {
      out.push({ char: ch, state: 'hint-first', isCursor })
    } else {
      out.push({ char: '_', state: 'masked', isCursor })
    }
  }

  return out
}

export function isCharMaskedAt(
  text: string,
  index: number,
  mode: SceneTypingMode,
  isRevealed: boolean,
  clozeList?: string[],
  maskFirstChar = false
): boolean {
  if (mode === 'full' || isRevealed) return false
  const ch = text[index]
  if (!ch || !ALNUM_RE.test(ch)) return false
  if (!maskFirstChar && index === 0) return false
  if (mode === 'blind') return true
  const mask = computeClozeMask(text, clozeList)
  return Boolean(mask[index])
}

const TOKEN_SPLIT_RE = /[a-zA-Z]+(?:'[a-zA-Z]+)?|[^a-zA-Z]+/g

export function buildSceneRenderTokens(
  text: string,
  typedIndex: number,
  mode: SceneTypingMode,
  isActive: boolean,
  isRevealed: boolean,
  clozeList?: string[],
  maskFirstChar = false
): RenderToken[] {
  const chars = buildSceneRenderChars(text, typedIndex, mode, isActive, isRevealed, clozeList, maskFirstChar)
  if (!text) return []

  const tokens: RenderToken[] = []
  TOKEN_SPLIT_RE.lastIndex = 0
  let match: RegExpExecArray | null
  while ((match = TOKEN_SPLIT_RE.exec(text)) !== null) {
    const seg = match[0]
    const start = match.index
    const slice = chars.slice(start, start + seg.length)
    const isWord = /[a-zA-Z]/.test(seg)
    const isMasked = slice.some(c => c.state === 'masked')
    tokens.push({
      text: seg,
      isWord,
      isMasked,
      chars: slice,
    })
  }
  return tokens
}
