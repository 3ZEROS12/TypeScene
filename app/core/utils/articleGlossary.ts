import { PracticeArticleWordType, type Sentence, type Word } from '../types'
import { isCommonLocalWord, normalizeWordForLookup, peekLocalWord, stripWordPunctuation } from './wordLookup.ts'

/**
 * 兜底高频常用词 / 星期 / 月份 / 数词 / 常见不规则过去式
 * 与朗文 3000 配合，确保极常见基础词不会出现冗余微注。
 */
const COMMON_STOP_WORDS = new Set<string>([
  'monday',
  'tuesday',
  'wednesday',
  'thursday',
  'friday',
  'saturday',
  'sunday',
  'january',
  'february',
  'march',
  'april',
  'june',
  'july',
  'august',
  'september',
  'october',
  'november',
  'december',
  'zero',
  'four',
  'five',
  'six',
  'seven',
  'eight',
  'nine',
  'eleven',
  'twelve',
  'thirteen',
  'fourteen',
  'fifteen',
  'sixteen',
  'seventeen',
  'eighteen',
  'nineteen',
  'twenty',
  'thirty',
  'forty',
  'fifty',
  'sixty',
  'seventy',
  'eighty',
  'ninety',
  'hundred',
  'thousand',
  'million',
  'billion',
  'according',
  'probably',
  'actually',
  'basically',
  'literally',
  'definitely',
  'certainly',
  'obviously',
  'especially',
  'particularly',
  'however',
  'therefore',
  'moreover',
  'furthermore',
  'nevertheless',
  'meanwhile',
  'otherwise',
  'given',
  'taken',
  'written',
  'spoken',
  'broken',
  'driven',
  'chosen',
  'fallen',
  'grown',
  'known',
  'shown',
  'thrown',
  'worn',
  'drawn',
  'flown',
  'blown',
  'found',
  'made',
  'said',
  'went',
  'came',
  'felt',
  'left',
  'kept',
  'built',
  'sent',
  'spent',
  'held',
  'stood',
  'lost',
  'paid',
  'heard',
  'brought',
  'thought',
  'taught',
  'caught',
  'bought',
  'also',
  'still',
  'even',
  'just',
  'only',
  'very',
  'much',
  'many',
  'more',
  'most',
  'some',
  'such',
  'what',
  'which',
  'when',
  'where',
  'while',
  'then',
  'there',
  'these',
  'those',
  'their',
  'them',
  'they',
  'your',
  'into',
  'onto',
  'upon',
  'from',
  'with',
  'without',
  'within',
  'about',
  'above',
  'across',
  'after',
  'against',
  'along',
  'among',
  'around',
  'before',
  'behind',
  'below',
  'between',
  'beyond',
  'during',
  'except',
  'inside',
  'outside',
  'since',
  'through',
  'toward',
  'towards',
  'under',
  'until',
  'really',
  'always',
  'never',
  'often',
  'sometimes',
  'usually',
  'today',
  'tomorrow',
  'yesterday',
  'tonight',
  'everyone',
  'everybody',
  'everything',
  'someone',
  'somebody',
  'something',
  'anyone',
  'anybody',
  'anything',
  'nobody',
  'nothing',
  'quite',
  'rather',
  'almost',
  'already',
  'enough',
  'perhaps',
  'maybe',
  'together',
  'alone',
  'working',
  'looking',
  'going',
  'coming',
  'making',
  'taking',
  'giving',
  'getting',
  'using',
  'doing',
  'having',
  'being',
])

const PAREN_RE = /[（(][^）)]*[）)]|<[^>]*>/g
const SENSE_SPLIT_RE = /[；;，,、]/
const EXPLANATORY_RE = /^(?:尤指|对…|指|亦作|见|即)/

function posMatches(rawPos: string | undefined, target: 'n' | 'v' | 'adj' | 'adv'): boolean {
  const pos = (rawPos ?? '').trim().toLowerCase()
  if (!pos) return false
  if (target === 'n') return /^n\.?$/.test(pos) || pos.startsWith('n.')
  if (target === 'v') return /^v(?:t|i)?\.?$/.test(pos) || /^v(?:t|i)?\./.test(pos)
  if (target === 'adj') return /^adj\.?$/.test(pos) || pos.startsWith('adj.')
  return /^adv\.?$/.test(pos) || pos.startsWith('adv.')
}

function pickPreferredTrans(
  word: Word,
  surfaceToken: string,
  posHints?: Array<'n' | 'v' | 'adj' | 'adv'>
): string {
  const entries = (word.trans ?? []).filter(t => t?.cn?.trim())
  if (!entries.length) return ''

  const lower = surfaceToken.toLowerCase()
  const lemma = stripWordPunctuation(word.word ?? '').toLowerCase()

  let priorities: Array<'n' | 'v' | 'adj' | 'adv'> = []
  if (/(?:able|ible|ous|ful|less|ive)$/.test(lower)) {
    priorities = ['adj']
  } else if (lower.endsWith('ly') && lower.length > 5) {
    priorities = ['adv', 'adj']
  } else if (
    (lower.endsWith('s') || lower.endsWith('es') || lower.endsWith('ies')) &&
    lower !== lemma &&
    !/(?:ous|less|ness|ss|us|is)$/.test(lower)
  ) {
    priorities = ['n']
  } else if (lower.endsWith('ed') || lower.endsWith('ing')) {
    priorities = ['adj', 'v']
  }

  const combined = [...priorities, ...(posHints ?? [])]
  for (const target of combined) {
    const matched = entries.find(entry => posMatches(entry.pos, target))
    if (matched?.cn) return matched.cn
  }

  return entries[0]?.cn ?? ''
}

/**
 * 为生僻词/进阶词提取简短核心中文释义（理想 2-5 字，最长 6 字），适合放在行间窄空隙中。
 */
export function extractShortGloss(
  word: Word,
  surfaceToken: string,
  posHints?: Array<'n' | 'v' | 'adj' | 'adv'>
): string | null {
  const rawCn = pickPreferredTrans(word, surfaceToken, posHints)
  if (!rawCn) return null

  const cleanedParts = rawCn
    .replace(PAREN_RE, '')
    .split(SENSE_SPLIT_RE)
    .map(part =>
      part
        .replace(/[“”"「」]/g, '')
        .replace(/^[，,、。.；;：:\s]+|[，,、。.；;：:\s…]+$/g, '')
        .trim()
    )
    .filter(part => part.length > 0 && !EXPLANATORY_RE.test(part) && !part.startsWith('（'))

  if (!cleanedParts.length) return null

  const ideal = cleanedParts.find(part => part.length >= 2 && part.length <= 5)
  if (ideal) return ideal

  const first = cleanedParts[0]!
  return first.length > 6 ? first.slice(0, 6) : first
}

function expandLookupCandidates(token: string): { candidates: string[]; lyBase?: string } {
  const candidates = normalizeWordForLookup(token)
  const lower = token.toLowerCase()
  let lyBase: string | undefined
  if (lower.endsWith('ly') && lower.length > 5) {
    lyBase = lower.endsWith('ily') ? `${lower.slice(0, -3)}y` : lower.slice(0, -2)
    if (!candidates.includes(lyBase)) candidates.push(lyBase)
  }
  return { candidates, lyBase }
}

export interface BuildArticleGlossOptions {
  simpleWords?: string[]
  namePatterns?: string[]
}

/**
 * 为整篇文章生成 `${sectionIndex}-${sentenceIndex}-${wordIndex}` -> 极简中文微注映射。
 * 只标注非常用词汇，并按词元全局去重（全篇首次出现时标注），同句内防横向拥挤。
 */
export function buildArticleGlossMap(
  sections: Sentence[][],
  options: BuildArticleGlossOptions = {}
): Map<string, string> {
  const result = new Map<string, string>()
  if (!Array.isArray(sections) || !sections.length) return result

  const simpleSet = new Set((options.simpleWords ?? []).map(w => w.toLowerCase().trim()).filter(Boolean))
  const nameSet = new Set((options.namePatterns ?? []).map(w => w.toLowerCase().trim()).filter(Boolean))
  const seenLemmas = new Set<string>()

  for (let i = 0; i < sections.length; i++) {
    const section = sections[i] ?? []
    for (let j = 0; j < section.length; j++) {
      const words = section[j]?.words ?? []
      let lastGlossedWordIdx = -10
      let lastGlossedWordLen = 0

      for (let w = 0; w < words.length; w++) {
        const wordObj = words[w]
        if (!wordObj || wordObj.type !== PracticeArticleWordType.Word) continue

        const token = stripWordPunctuation(wordObj.word ?? '')
        if (!token || token.length < 4 || !/^[A-Za-z]+$/.test(token)) continue

        const lower = token.toLowerCase()
        if (nameSet.has(lower)) continue

        // 跳过句中大写专有名词（保留句首词）
        const hasPriorWordInSentence = words
          .slice(0, w)
          .some(item => item.type === PracticeArticleWordType.Word && /[A-Za-z0-9]/.test(item.word ?? ''))
        if ((w > 0 && hasPriorWordInSentence) && /^[A-Z]/.test(token)) continue

        const { candidates, lyBase } = expandLookupCandidates(token)
        if (
          candidates.some(
            cand => COMMON_STOP_WORDS.has(cand.toLowerCase()) || simpleSet.has(cand.toLowerCase())
          ) ||
          isCommonLocalWord(token)
        ) {
          continue
        }

        let found = peekLocalWord(token)
        if (!found && lyBase) {
          found = peekLocalWord(lyBase)
        }
        if (!found) continue

        const lemmaKey = stripWordPunctuation(found.word ?? '').toLowerCase()
        if (!lemmaKey || seenLemmas.has(lemmaKey)) continue
        if (
          COMMON_STOP_WORDS.has(lemmaKey) ||
          simpleSet.has(lemmaKey) ||
          isCommonLocalWord(lemmaKey)
        ) {
          continue
        }

        // 同句紧邻短词防重叠保护
        if (w - lastGlossedWordIdx <= 1 && lastGlossedWordLen + token.length < 15) {
          continue
        }

        const gloss = extractShortGloss(found, token)
        if (!gloss) continue

        result.set(`${i}-${j}-${w}`, gloss)
        seenLemmas.add(lemmaKey)
        lastGlossedWordIdx = w
        lastGlossedWordLen = token.length
      }
    }
  }

  return result
}

const SCENE_BASIC_STOP_WORDS = new Set<string>([
  'the',
  'and',
  'for',
  'are',
  'but',
  'not',
  'you',
  'all',
  'any',
  'can',
  'had',
  'her',
  'was',
  'one',
  'our',
  'out',
  'day',
  'get',
  'has',
  'him',
  'his',
  'how',
  'its',
  'may',
  'new',
  'now',
  'old',
  'see',
  'two',
  'way',
  'who',
  'did',
  'got',
  'let',
  'put',
  'say',
  'she',
  'too',
  'use',
  'yes',
  'yet',
  'hey',
  'hi',
  'hello',
  'bye',
  'man',
  'bro',
  'guy',
  'sir',
  'that',
  'with',
  'have',
  'this',
  'will',
  'your',
  'from',
  'they',
  'know',
  'want',
  'been',
  'good',
  'much',
  'some',
  'time',
  'very',
  'when',
  'come',
  'here',
  'just',
  'like',
  'long',
  'make',
  'many',
  'more',
  'only',
  'over',
  'such',
  'take',
  'than',
  'them',
  'well',
  'were',
  'what',
  'then',
  'also',
  'back',
  'even',
  'give',
  'look',
  'most',
  'must',
  'need',
  'said',
  'same',
  'show',
  'tell',
  'work',
  'down',
  'keep',
  'last',
  'made',
  'mean',
  'move',
  'next',
  'stop',
  'talk',
  'wait',
  'walk',
  'away',
  'fine',
  'okay',
  'sure',
  'yeah',
  'wait',
  'about',
  'after',
  'again',
  'could',
  'every',
  'first',
  'going',
  'great',
  'other',
  'right',
  'still',
  'their',
  'there',
  'these',
  'thing',
  'think',
  'those',
  'three',
  'under',
  'water',
  'where',
  'which',
  'while',
  'would',
  'before',
  'being',
  'doing',
  'having',
  'making',
  'saying',
  'taking',
  'trying',
  'little',
  'never',
  'really',
  'should',
  'please',
  'thanks',
  'sorry',
  'because',
  'already',
  'anything',
  'everything',
  'something',
  'nothing',
  'someone',
  'everyone',
  'nobody',
  'anyway',
  'actually',
  'maybe',
  'either',
  'enough',
  'around',
  'between',
  'behind',
  'inside',
  'outside',
  'without',
])

const SCENE_CONTRACTIONS = new Set<string>([
  "you're",
  "we're",
  "they're",
  "he's",
  "she's",
  "it's",
  "that's",
  "what's",
  "who's",
  "there's",
  "here's",
  "don't",
  "doesn't",
  "didn't",
  "won't",
  "can't",
  "couldn't",
  "wouldn't",
  "shouldn't",
  "isn't",
  "aren't",
  "wasn't",
  "weren't",
  "hasn't",
  "haven't",
  "hadn't",
  "i'm",
  "i'll",
  "i'd",
  "i've",
  "you'll",
  "you've",
  "you'd",
  "we'll",
  "we've",
  "they'll",
  "they've",
  "let's",
])

const NOUN_PRECEDERS = new Set<string>([
  'a',
  'an',
  'the',
  'my',
  'your',
  'his',
  'her',
  'its',
  'our',
  'their',
  'this',
  'that',
  'these',
  'those',
  'some',
  'any',
  'no',
  'every',
  'each',
  'another',
  'one',
  'two',
  'three',
  'four',
  'five',
])

const VERB_PRECEDERS = new Set<string>([
  'to',
  'can',
  'could',
  'will',
  'would',
  'shall',
  'should',
  'may',
  'might',
  'must',
  'do',
  'does',
  'did',
  "don't",
  "doesn't",
  "didn't",
  "won't",
  "can't",
  "let's",
  'please',
])

function nextWordTokenLower(tokens: Array<{ text: string; isWord: boolean }>, startIdx: number): string {
  for (let k = startIdx + 1; k < tokens.length; k++) {
    const t = tokens[k]
    if (t?.isWord) return t.text.trim().toLowerCase()
    if (t?.text && /[,.!?;:]/.test(t.text)) return ''
  }
  return ''
}

function prevWordTokenLower(tokens: Array<{ text: string; isWord: boolean }>, startIdx: number): string {
  for (let k = startIdx - 1; k >= 0; k--) {
    const t = tokens[k]
    if (t?.isWord) return t.text.trim().toLowerCase()
    if (t?.text && /[,.!?;:]/.test(t.text)) return ''
  }
  return ''
}

function inferScenePosHints(
  tokens: Array<{ text: string; isWord: boolean }>,
  idx: number,
  word: Word
): Array<'n' | 'v' | 'adj' | 'adv'> {
  const prev = prevWordTokenLower(tokens, idx)
  const next = nextWordTokenLower(tokens, idx)

  if (prev && VERB_PRECEDERS.has(prev)) {
    return ['v']
  }

  if (prev && NOUN_PRECEDERS.has(prev)) {
    // 若紧跟着还有内容词且当前词存在 adj 词条，倾向形容词（如 a full meal 中的 full）
    const nextIsContent = next && !NOUN_PRECEDERS.has(next) && !VERB_PRECEDERS.has(next) && next.length >= 3
    const hasAdj = (word.trans ?? []).some(t => posMatches(t.pos, 'adj'))
    if (nextIsContent && hasAdj) return ['adj', 'n']
    return ['n']
  }

  // 若前面看起来是个修饰性形容词（前面是冠词+词）且后面没有紧跟名词，则当前词倾向名词
  if (prev && prev.length >= 3 && !next) {
    return ['n']
  }

  // 默认口语/情景词卡优先展示名词或动词本身，避免生僻缩合词义
  return ['n', 'adj', 'v']
}

/** 情景口语常见多义词上下文首义覆盖，避免机械取词典生僻义（如 clip->夹子、officer->军官） */
const SCENE_CONTEXT_GLOSS_OVERRIDES: Record<string, string> = {
  clip: '录像片段',
  officer: '警官',
  rack: '餐架',
  shift: '班次',
  bill: '账单',
  fine: '罚款',
  charge: '收费',
  credit: '署名',
  slide: '幻灯片',
  slides: '幻灯片',
  paper: '论文',
  grade: '分数',
  draft: '草稿',
  drafts: '草稿',
  spot: '位子',
  spots: '空位',
  line: '队伍',
  seat: '座位',
  seats: '座位',
  fair: '公平',
  proof: '证据',
  claim: '声称',
  quote: '报价',
  receipt: '收据',
  policy: '规定',
  refund: '退款',
  drop: '送达',
  custody: '经手',
  plate: '餐盘',
  tray: '托盘',
  trays: '托盘',
  check: '核对',
  screen: '屏幕',
  record: '录像',
  bike: '自行车',
  ground: '地面',
  lane: '车道',
  blind: '盲区',
  chain: '链条',
  crash: '撞车',
  notice: '通知',
  rent: '房租',
  deposit: '押金',
  looped: '循环播放',
  snap: '发火',
  snaps: '发火',
  snapping: '发火',
  sheet: '表格',
  key: '标准答案',
  margin: '余地',
  petition: '复核申请',
  seal: '封条',
  bangs: '刘海',
  swirl: '发旋',
  perm: '烫发',
  chunk: '一块',
  notch: '缺口',
  tutor: '辅导',
  aisle: '过道',
  plug: '插座',
}

/**
 * 为情景实战短句生成 `tokenIndex -> 极简首义微注` 映射。
 * 与文章模式不同：不按 Longman 3000 过滤常规内容词（以便托住地道场景中的口语实词），
 * 仅过滤虚词/高频功能词与代词，并按词元句内去重与防相邻短词拥挤。
 */
export function buildSceneGlossMap(tokens: Array<{ text: string; isWord: boolean }>): Map<number, string> {
  const result = new Map<number, string>()
  if (!Array.isArray(tokens) || !tokens.length) return result

  const seenLemmas = new Set<string>()
  let wordOrdinal = 0
  let lastGlossedOrdinal = -10
  let lastGlossedTokenLen = 0
  let lastGlossedTextLen = 0

  for (let i = 0; i < tokens.length; i++) {
    const tok = tokens[i]
    if (!tok?.isWord) continue

    const curOrdinal = wordOrdinal++
    const rawLower = tok.text.trim().toLowerCase()
    if (!rawLower || SCENE_CONTRACTIONS.has(rawLower)) continue

    const cleanToken = rawLower.endsWith("'s") ? tok.text.slice(0, -2) : tok.text
    const token = stripWordPunctuation(cleanToken)
    if (!token || token.length < 3 || !/^[A-Za-z]+$/.test(token)) continue

    const lower = token.toLowerCase()
    const { candidates, lyBase } = expandLookupCandidates(token)
    if (
      SCENE_BASIC_STOP_WORDS.has(lower) ||
      COMMON_STOP_WORDS.has(lower) ||
      candidates.some(c => SCENE_BASIC_STOP_WORDS.has(c.toLowerCase()) || COMMON_STOP_WORDS.has(c.toLowerCase()))
    ) {
      continue
    }

    let found = peekLocalWord(token)
    if (!found && lyBase) {
      found = peekLocalWord(lyBase)
    }

    const overrideGloss =
      SCENE_CONTEXT_GLOSS_OVERRIDES[lower] ||
      (found?.word ? SCENE_CONTEXT_GLOSS_OVERRIDES[stripWordPunctuation(found.word).toLowerCase()] : undefined)

    if (!found && !overrideGloss) continue

    const lemmaKey = found?.word ? stripWordPunctuation(found.word).toLowerCase() : lower
    if (!lemmaKey || seenLemmas.has(lemmaKey)) continue
    if (SCENE_BASIC_STOP_WORDS.has(lemmaKey) || COMMON_STOP_WORDS.has(lemmaKey)) continue

    let gloss = overrideGloss
    if (!gloss && found) {
      const posHints = inferScenePosHints(tokens, i, found)
      gloss = extractShortGloss(found, token, posHints)
    }
    if (!gloss) continue

    if (
      curOrdinal - lastGlossedOrdinal <= 1 &&
      lastGlossedTokenLen + token.length < 11 &&
      lastGlossedTextLen + gloss.length > 6
    ) {
      continue
    }

    result.set(i, gloss)
    seenLemmas.add(lemmaKey)
    lastGlossedOrdinal = curOrdinal
    lastGlossedTokenLen = token.length
    lastGlossedTextLen = gloss.length
  }

  return result
}
