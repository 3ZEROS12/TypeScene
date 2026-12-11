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
  'why',
  'whoa',
  'hey',
  'wow',
  'yep',
  'nope',
  'uh',
  'um',
  'oh',
  'ah',
  'ok',
  'okay',
  'yeah',
  'yes',
  'gonna',
  'wanna',
  'gotta',
  'does',
  'cannot',
  'shouldn',
  'wouldn',
  'couldn',
  'didn',
])

/**
 * 小学/初一高频基础核心词表：用于「标准辅助（初中以上）」模式下跳过最基础词汇，
 * 让四六级以内文章的核心实词（如 evolve / shelter / organism / associate 等）都能获得行间微注。
 */
const ELEMENTARY_CORE_WORDS = new Set<string>([
  'about', 'above', 'across', 'after', 'afternoon', 'again', 'age', 'ago', 'agree', 'air',
  'all', 'almost', 'alone', 'along', 'already', 'also', 'always', 'amazing', 'among', 'and',
  'angry', 'animal', 'animals', 'another', 'answer', 'any', 'anyone', 'anything', 'apple', 'april',
  'area', 'arm', 'around', 'arrive', 'art', 'ask', 'at', 'august', 'aunt', 'autumn',
  'away', 'baby', 'back', 'bad', 'bag', 'ball', 'banana', 'bank', 'baseball', 'basket',
  'basketball', 'bath', 'bathroom', 'beach', 'bear', 'beautiful', 'because', 'become', 'bed', 'bedroom',
  'beef', 'before', 'begin', 'behind', 'believe', 'below', 'beside', 'best', 'better', 'between',
  'big', 'bike', 'bird', 'birthday', 'black', 'blue', 'boat', 'body', 'book', 'boring',
  'born', 'both', 'bottle', 'box', 'boy', 'bread', 'break', 'breakfast', 'bridge', 'bright',
  'bring', 'brother', 'brown', 'build', 'building', 'bus', 'busy', 'but', 'buy', 'bye',
  'cake', 'call', 'camera', 'camp', 'can', 'candy', 'cap', 'car', 'card', 'care',
  'careful', 'carry', 'cat', 'catch', 'center', 'chair', 'change', 'cheap', 'check', 'cheese',
  'chicken', 'child', 'children', 'china', 'chinese', 'chocolate', 'choice', 'choose', 'christmas', 'church',
  'cinema', 'city', 'class', 'classmate', 'classroom', 'clean', 'clear', 'clever', 'climb', 'clock',
  'close', 'clothes', 'cloud', 'cloudy', 'club', 'coat', 'coffee', 'cold', 'collect', 'color',
  'colour', 'come', 'comfortable', 'common', 'computer', 'cook', 'cool', 'copy', 'corner', 'correct',
  'cost', 'could', 'count', 'country', 'course', 'cousin', 'cow', 'cry', 'cup', 'cut',
  'cute', 'dad', 'dance', 'danger', 'dangerous', 'dark', 'date', 'daughter', 'day', 'dead',
  'dear', 'december', 'decide', 'deep', 'delicious', 'desk', 'diary', 'dictionary', 'die', 'different',
  'difficult', 'dinner', 'dirty', 'discover', 'dish', 'do', 'doctor', 'dog', 'door', 'down',
  'draw', 'dream', 'dress', 'drink', 'drive', 'driver', 'drop', 'dry', 'duck', 'during',
  'each', 'ear', 'early', 'earth', 'east', 'easy', 'eat', 'egg', 'eight', 'eighteen',
  'eighty', 'either', 'elephant', 'eleven', 'else', 'email', 'end', 'english', 'enjoy', 'enough',
  'enter', 'evening', 'ever', 'every', 'everybody', 'everyone', 'everything', 'everywhere', 'exam', 'example',
  'excellent', 'exciting', 'excuse', 'exercise', 'expensive', 'explain', 'eye', 'face', 'fact', 'factory',
  'fall', 'family', 'famous', 'far', 'farm', 'farmer', 'fast', 'fat', 'father', 'favorite',
  'favourite', 'february', 'feel', 'feeling', 'festival', 'few', 'fifteen', 'fifth', 'fifty', 'fight',
  'fill', 'film', 'find', 'fine', 'finger', 'finish', 'fire', 'first', 'fish', 'five',
  'fix', 'floor', 'flower', 'fly', 'follow', 'food', 'foot', 'football', 'for', 'foreign',
  'forest', 'forget', 'fork', 'forty', 'four', 'fourteen', 'fourth', 'free', 'fresh', 'friday',
  'friend', 'friendly', 'from', 'front', 'fruit', 'full', 'fun', 'funny', 'future', 'game',
  'garden', 'gate', 'geography', 'get', 'gift', 'girl', 'give', 'glad', 'glass', 'glasses',
  'glove', 'go', 'goat', 'gold', 'good', 'goodbye', 'grade', 'grandfather', 'grandmother', 'grandpa',
  'grape', 'grass', 'great', 'green', 'grey', 'ground', 'group', 'grow', 'guess', 'guitar',
  'habit', 'hair', 'half', 'hall', 'hand', 'happen', 'happy', 'hard', 'hat', 'hate',
  'have', 'he', 'head', 'health', 'healthy', 'hear', 'heart', 'heavy', 'hello', 'help',
  'helpful', 'her', 'here', 'hers', 'herself', 'hey', 'hi', 'hide', 'high', 'hill',
  'him', 'himself', 'his', 'history', 'hit', 'hobby', 'hold', 'holiday', 'home', 'hometown',
  'homework', 'honest', 'hope', 'horse', 'hospital', 'hot', 'hotel', 'hour', 'house', 'housework',
  'how', 'however', 'huge', 'human', 'hundred', 'hungry', 'hurry', 'hurt', 'husband', 'ice',
  'idea', 'if', 'ill', 'important', 'in', 'inside', 'interesting', 'into', 'invite', 'island',
  'it', 'its', 'itself', 'jacket', 'january', 'jeans', 'job', 'join', 'joke', 'juice',
  'july', 'jump', 'june', 'just', 'keep', 'key', 'kid', 'kill', 'kind', 'king',
  'kitchen', 'kite', 'knee', 'knife', 'know', 'lake', 'lamp', 'land', 'language', 'large',
  'last', 'late', 'later', 'laugh', 'lazy', 'learn', 'least', 'leave', 'left', 'leg',
  'lemon', 'lend', 'lesson', 'let', 'letter', 'library', 'life', 'light', 'like', 'line',
  'lion', 'list', 'listen', 'little', 'live', 'living', 'long', 'look', 'lose', 'lot',
  'lots', 'loud', 'love', 'lovely', 'low', 'luck', 'lucky', 'lunch', 'machine', 'magazine',
  'magic', 'main', 'make', 'man', 'many', 'map', 'march', 'mark', 'market', 'marry',
  'math', 'maths', 'matter', 'may', 'maybe', 'me', 'meal', 'mean', 'meat', 'medicine',
  'meet', 'meeting', 'member', 'men', 'message', 'middle', 'might', 'mile', 'milk', 'million',
  'mind', 'mine', 'minute', 'miss', 'mistake', 'model', 'modern', 'mom', 'moment', 'monday',
  'money', 'monkey', 'month', 'moon', 'more', 'morning', 'most', 'mother', 'mountain', 'mouse',
  'mouth', 'move', 'movie', 'much', 'mum', 'museum', 'music', 'must', 'my', 'myself',
  'name', 'narrow', 'nature', 'near', 'nearly', 'necessary', 'neck', 'need', 'neighbor', 'neighbour',
  'neither', 'nervous', 'never', 'new', 'news', 'newspaper', 'next', 'nice', 'night', 'nine',
  'nineteen', 'ninety', 'no', 'nobody', 'noise', 'noisy', 'none', 'noodle', 'noon', 'north',
  'nose', 'not', 'note', 'notebook', 'nothing', 'notice', 'november', 'now', 'number', 'nurse',
  'ocean', 'october', 'of', 'off', 'office', 'often', 'oh', 'oil', 'ok', 'okay',
  'old', 'on', 'once', 'one', 'online', 'only', 'open', 'orange', 'order', 'other',
  'our', 'ours', 'ourselves', 'out', 'outside', 'over', 'own', 'page', 'paint', 'pair',
  'panda', 'paper', 'parent', 'parents', 'park', 'part', 'party', 'pass', 'past', 'pay',
  'pear', 'pen', 'pencil', 'people', 'perhaps', 'person', 'pet', 'phone', 'photo', 'piano',
  'pick', 'picnic', 'picture', 'pie', 'piece', 'pig', 'pink', 'place', 'plan', 'plane',
  'planet', 'plant', 'plate', 'play', 'player', 'playground', 'please', 'pleasure', 'pocket', 'poem',
  'point', 'police', 'policeman', 'polite', 'pool', 'poor', 'popular', 'possible', 'post', 'postcard',
  'potato', 'pound', 'practice', 'practise', 'prepare', 'present', 'pretty', 'price', 'pride', 'primary',
  'prize', 'probably', 'problem', 'program', 'programme', 'promise', 'protect', 'proud', 'public', 'pull',
  'purple', 'push', 'put', 'quarter', 'queen', 'question', 'quick', 'quickly', 'quiet', 'quietly',
  'quite', 'rabbit', 'race', 'radio', 'rain', 'rainy', 'raise', 'rather', 'reach', 'read',
  'ready', 'real', 'realize', 'really', 'reason', 'receive', 'red', 'relax', 'remember', 'repeat',
  'reply', 'report', 'rest', 'restaurant', 'result', 'return', 'rice', 'rich', 'ride', 'right',
  'ring', 'river', 'road', 'robot', 'rock', 'room', 'rope', 'rose', 'round', 'row',
  'rule', 'ruler', 'run', 'rush', 'sad', 'safe', 'safety', 'salad', 'sale', 'salt',
  'same', 'sand', 'sandwich', 'saturday', 'save', 'say', 'school', 'science', 'scientist', 'score',
  'screen', 'sea', 'search', 'season', 'seat', 'second', 'secret', 'see', 'seem', 'sell',
  'send', 'sense', 'sentence', 'september', 'serious', 'serve', 'service', 'set', 'seven', 'seventeen',
  'seventh', 'seventy', 'several', 'shake', 'shall', 'shape', 'share', 'she', 'sheep', 'shelf',
  'shine', 'ship', 'shirt', 'shoe', 'shoes', 'shop', 'shopping', 'short', 'shorts', 'should',
  'shoulder', 'shout', 'show', 'shower', 'shut', 'shy', 'sick', 'side', 'sign', 'silence',
  'silent', 'silk', 'silly', 'silver', 'similar', 'simple', 'since', 'sing', 'singer', 'single',
  'sir', 'sister', 'sit', 'situation', 'six', 'sixteen', 'sixth', 'sixty', 'size', 'skate',
  'skill', 'skirt', 'sky', 'sleep', 'sleepy', 'slow', 'slowly', 'small', 'smart', 'smell',
  'smile', 'smoke', 'snack', 'snake', 'snow', 'snowy', 'so', 'soap', 'soccer', 'sock',
  'sofa', 'soft', 'some', 'somebody', 'someone', 'something', 'sometimes', 'somewhere', 'son', 'song',
  'soon', 'sorry', 'sound', 'soup', 'south', 'space', 'speak', 'speaker', 'special', 'speech',
  'speed', 'spell', 'spend', 'spoon', 'sport', 'sports', 'spring', 'square', 'stairs', 'stamp',
  'stand', 'star', 'start', 'state', 'station', 'stay', 'steal', 'step', 'stick', 'still',
  'stomach', 'stone', 'stop', 'store', 'storm', 'story', 'straight', 'strange', 'strawberry', 'street',
  'strict', 'strong', 'student', 'study', 'stupid', 'subject', 'succeed', 'success', 'successful', 'such',
  'sudden', 'suddenly', 'sugar', 'suggest', 'suit', 'summer', 'sun', 'sunday', 'sunny', 'supermarket',
  'supper', 'support', 'suppose', 'sure', 'surprise', 'surprised', 'sweater', 'sweep', 'sweet', 'swim',
  'table', 'tail', 'take', 'talk', 'tall', 'taste', 'taxi', 'tea', 'teach', 'teacher',
  'team', 'telephone', 'television', 'tell', 'temperature', 'ten', 'tennis', 'tenth', 'term', 'terrible',
  'test', 'text', 'than', 'thank', 'thanks', 'that', 'the', 'their', 'theirs', 'them',
  'themselves', 'then', 'there', 'these', 'they', 'thick', 'thin', 'thing', 'think', 'third',
  'thirsty', 'thirteen', 'thirty', 'this', 'those', 'though', 'thought', 'thousand', 'three', 'through',
  'throw', 'thursday', 'ticket', 'tidy', 'tie', 'tiger', 'till', 'time', 'tired', 'to',
  'today', 'together', 'toilet', 'tomato', 'tomorrow', 'tonight', 'too', 'tool', 'tooth', 'top',
  'touch', 'tour', 'tourist', 'toward', 'towards', 'towel', 'tower', 'town', 'toy', 'traffic',
  'train', 'travel', 'tree', 'trip', 'trouble', 'trousers', 'truck', 'true', 'trust', 'truth',
  'try', 'tuesday', 'turn', 'tv', 'twelve', 'twenty', 'twice', 'two', 'ugly', 'umbrella',
  'uncle', 'under', 'understand', 'uniform', 'unit', 'university', 'until', 'up', 'upon', 'us',
  'use', 'useful', 'usual', 'usually', 'vacation', 'vegetable', 'very', 'video', 'village', 'violin',
  'visit', 'visitor', 'voice', 'volleyball', 'wait', 'waiter', 'wake', 'walk', 'wall', 'wallet',
  'want', 'war', 'warm', 'wash', 'waste', 'watch', 'water', 'watermelon', 'way', 'we',
  'weak', 'wear', 'weather', 'website', 'wednesday', 'week', 'weekday', 'weekend', 'weight', 'welcome',
  'well', 'west', 'western', 'wet', 'whale', 'what', 'whatever', 'wheel', 'when', 'whenever',
  'where', 'which', 'while', 'white', 'who', 'whole', 'whom', 'whose', 'why', 'wide',
  'wife', 'wild', 'will', 'win', 'wind', 'window', 'windy', 'wine', 'wing', 'winter',
  'wise', 'wish', 'with', 'within', 'without', 'woman', 'women', 'wonder', 'wonderful', 'wood',
  'word', 'work', 'worker', 'world', 'worried', 'worry', 'worse', 'worst', 'worth', 'would',
  'wow', 'write', 'writer', 'wrong', 'yard', 'year', 'yellow', 'yes', 'yesterday', 'yet',
  'you', 'young', 'your', 'yours', 'yourself', 'zero', 'zoo',
])

const PAREN_RE = /[（(][^）)]*[）)]|<[^>]*>/g
const SENSE_SPLIT_RE = /[；;，,、]/
const EXPLANATORY_RE = /^(?:尤指|对…|指|亦作|见|即)/
const DIRTY_CN_RE = /(?:^|[^\w])(?:int|adv|adj|vt|vi|prep|conj)\.|的问句时|只能用be|【同根】|【派生】/i

type PosHint = 'n' | 'v' | 'adj' | 'adv' | 'prep'

function posMatches(rawPos: string | undefined, target: PosHint): boolean {
  const pos = (rawPos ?? '').trim().toLowerCase()
  if (!pos) return false
  if (target === 'n') return /^n\.?$/.test(pos) || pos.startsWith('n.')
  if (target === 'v') return /^v(?:t|i)?\.?$/.test(pos) || /^v(?:t|i)?\./.test(pos)
  if (target === 'adj') return /^adj\.?$/.test(pos) || pos.startsWith('adj.')
  if (target === 'prep') return /^prep\.?$/.test(pos) || pos.startsWith('prep.')
  return /^adv\.?$/.test(pos) || pos.startsWith('adv.')
}

function pickPreferredTrans(
  word: Word,
  surfaceToken: string,
  posHints?: PosHint[]
): string {
  const cleanEntries = (word.trans ?? []).filter(t => t?.cn?.trim() && !DIRTY_CN_RE.test(t.cn))
  const entries = cleanEntries.length
    ? cleanEntries
    : (word.trans ?? []).filter(t => t?.cn?.trim())
  if (!entries.length) return ''

  // 在同词性/默认兜底时，优先按词典真实频次 frequency 降序选择（保留原始顺序作为稳定 tie-break）
  const sortedByFreq = entries
    .map((entry, idx) => ({ entry, idx, freq: entry.frequency ?? 1 }))
    .sort((a, b) => b.freq - a.freq || a.idx - b.idx)
    .map(item => item.entry)

  const lower = surfaceToken.toLowerCase()
  const lemma = stripWordPunctuation(word.word ?? '').toLowerCase()

  let priorities: PosHint[] = []
  if (/(?:able|ible|ous|ful|less|ive)$/.test(lower)) {
    priorities = ['adj']
  } else if (lower.endsWith('ly') && lower.length > 5) {
    priorities = ['adv', 'adj']
  } else if (lower.endsWith('ed') || lower.endsWith('ing')) {
    priorities = posHints?.[0] === 'adj' ? ['adj', 'v'] : ['v', 'adj']
  }

  // 上下文句法提示（如冠词后接名词、主语/助动词后接动词、程度副词后接形容词/副词）优先于弱形态猜想
  const combined = [...(posHints ?? []), ...priorities]
  for (const target of combined) {
    const matched = sortedByFreq.find(entry => posMatches(entry.pos, target))
    if (matched?.cn) return matched.cn
  }

  // -s/-es/-ies 结尾词（非动名词/不可数结尾）若未获明确动词提示且存在高频名词义 (freq >= 2)，优先名词复数义（如 adults/experts/grains），
  // 同时避免误伤高频 3sg 动词（如 affects 的 n. 仅 freq=0）
  if (
    !posHints?.length &&
    (lower.endsWith('s') || lower.endsWith('es') || lower.endsWith('ies')) &&
    lower !== lemma &&
    !/(?:ous|less|ness|ss|us|is)$/.test(lower)
  ) {
    const pluralNoun = sortedByFreq.find(entry => posMatches(entry.pos, 'n') && (entry.frequency ?? 1) >= 2)
    if (pluralNoun?.cn) return pluralNoun.cn
  }

  return sortedByFreq[0]?.cn ?? ''
}

/**
 * 修正精简索引首义中明显脱离常见语境的释义（如 private->二等兵、solar->屋顶室）
 */
const COMMON_GLOSS_CORRECTIONS: Record<string, string> = {
  private: '私人的',
  solar: '太阳能的',
  renewable: '可再生的',
  electricity: '电力',
  straight: '径直',
  shift: '转变',
}

/**
 * 为生僻词/进阶词提取简短核心中文释义（理想 2-5 字，最长 6 字），适合放在行间窄空隙中。
 */
export function extractShortGloss(
  word: Word,
  surfaceToken: string,
  posHints?: PosHint[]
): string | null {
  const corrected =
    COMMON_GLOSS_CORRECTIONS[stripWordPunctuation(surfaceToken).toLowerCase()] ??
    COMMON_GLOSS_CORRECTIONS[stripWordPunctuation(word.word || '').toLowerCase()]
  if (corrected) return corrected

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

  const first = cleanedParts[0]!
  // 核心首义为单字动词/名词（如 "骑"）时，不跳过首义去拿毫不相干的第二义（如 "乘坐"）；
  // 若后续有包含该核心字的 2-4 字短语（如 "骑车"），优先取之，否则保留核心单字
  if (first.length === 1) {
    const expanded = cleanedParts.slice(1).find(part => part.includes(first) && part.length >= 2 && part.length <= 4)
    return expanded ?? first
  }

  if (first.length >= 2 && first.length <= 5) return first

  const ideal = cleanedParts.find(part => part.length >= 2 && part.length <= 5)
  if (ideal) return ideal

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

export type ArticleGlossLevel = 'standard' | 'dense' | 'advanced'

export interface BuildArticleGlossOptions {
  simpleWords?: string[]
  namePatterns?: string[]
  level?: ArticleGlossLevel
}

/**
 * 为整篇文章生成 `${sectionIndex}-${sentenceIndex}-${wordIndex}` -> 极简中文微注映射。
 * 支持三档密度：
 * - standard（默认）：跳过小学/初一极高频词与停用词，让初中以上常见阅读文章都能获得适度微注
 * - dense：仅跳过高频虚词与代词，尽可能托住核心实词
 * - advanced：仅标注 Longman 3000 之外的进阶词汇（适合四六级以上）
 * 全篇按词元首次出现去重，同句内防横向拥挤。
 */
export function buildArticleGlossMap(
  sections: Sentence[][],
  options: BuildArticleGlossOptions = {}
): Map<string, string> {
  const result = new Map<string, string>()
  if (!Array.isArray(sections) || !sections.length) return result

  const level: ArticleGlossLevel = options.level ?? 'standard'
  const simpleSet = new Set((options.simpleWords ?? []).map(w => w.toLowerCase().trim()).filter(Boolean))
  const nameSet = new Set((options.namePatterns ?? []).map(w => w.toLowerCase().trim()).filter(Boolean))
  const seenLemmas = new Set<string>()
  const minTokenLen = level === 'advanced' ? 4 : 3

  for (let i = 0; i < sections.length; i++) {
    const section = sections[i] ?? []
    for (let j = 0; j < section.length; j++) {
      const words = section[j]?.words ?? []
      const contextTokens = words.map(item => ({
        text: item?.word ?? '',
        isWord: item?.type === PracticeArticleWordType.Word,
      }))
      let lastGlossedWordIdx = -10
      let lastGlossedWordLen = 0
      let lastGlossedTextLen = 0

      for (let w = 0; w < words.length; w++) {
        const wordObj = words[w]
        if (!wordObj || wordObj.type !== PracticeArticleWordType.Word) continue

        const token = stripWordPunctuation(wordObj.word ?? '')
        if (!token || token.length < minTokenLen || !/^[A-Za-z]+$/.test(token)) continue

        const lower = token.toLowerCase()
        if (nameSet.has(lower)) continue

        // 跳过句中大写专有名词（保留句首词）
        const hasPriorWordInSentence = words
          .slice(0, w)
          .some(item => item.type === PracticeArticleWordType.Word && /[A-Za-z0-9]/.test(item.word ?? ''))
        if (w > 0 && hasPriorWordInSentence && /^[A-Z]/.test(token)) continue

        const { candidates, lyBase } = expandLookupCandidates(token)
        if (
          candidates.some(
            cand =>
              COMMON_STOP_WORDS.has(cand.toLowerCase()) ||
              SCENE_BASIC_STOP_WORDS.has(cand.toLowerCase()) ||
              simpleSet.has(cand.toLowerCase())
          )
        ) {
          continue
        }

        if (level === 'standard') {
          if (candidates.some(cand => ELEMENTARY_CORE_WORDS.has(cand.toLowerCase()))) continue
        } else if (level === 'advanced') {
          if (isCommonLocalWord(token)) continue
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
          SCENE_BASIC_STOP_WORDS.has(lemmaKey) ||
          simpleSet.has(lemmaKey)
        ) {
          continue
        }
        if (level === 'standard' && ELEMENTARY_CORE_WORDS.has(lemmaKey)) continue
        if (level === 'advanced' && isCommonLocalWord(lemmaKey)) continue

        const posHints = inferContextPosHints(contextTokens, w, found)
        const gloss = extractShortGloss(found, token, posHints)
        if (!gloss) continue

        // 同句紧邻短词防横向重叠保护
        if (level === 'advanced') {
          if (w - lastGlossedWordIdx <= 1 && lastGlossedWordLen + token.length < 15) continue
        } else {
          if (
            w - lastGlossedWordIdx <= 1 &&
            lastGlossedWordLen + token.length < 11 &&
            lastGlossedTextLen + gloss.length > 6
          ) {
            continue
          }
        }

        result.set(`${i}-${j}-${w}`, gloss)
        seenLemmas.add(lemmaKey)
        lastGlossedWordIdx = w
        lastGlossedWordLen = token.length
        lastGlossedTextLen = gloss.length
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
  'why',
  'whoa',
  'hey',
  'wow',
  'yep',
  'nope',
  'uh',
  'um',
  'oh',
  'ah',
  'ok',
  'okay',
  'yeah',
  'yes',
  'gonna',
  'wanna',
  'gotta',
  'does',
  'cannot',
  'shouldn',
  'wouldn',
  'couldn',
  'didn',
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

const DEGREE_ADVERBS = new Set<string>([
  'so',
  'too',
  'very',
  'quite',
  'pretty',
  'really',
  'how',
  'as',
  'more',
  'most',
  'less',
  'super',
  'extremely',
  'fairly',
  'rather',
])

const LINKING_VERBS = new Set<string>([
  'be',
  'am',
  'is',
  'are',
  'was',
  'were',
  'been',
  'feel',
  'feels',
  'felt',
  'look',
  'looks',
  'looked',
  'seem',
  'seems',
  'seemed',
  'sound',
  'sounds',
  'stay',
  'stays',
  'become',
  'became',
  'get',
  'gets',
  'got',
])

const SUBJECT_PRONOUNS = new Set<string>(['i', 'you', 'we', 'they', 'he', 'she', 'it'])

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

function inferContextPosHints(
  tokens: Array<{ text: string; isWord: boolean }>,
  idx: number,
  word: Word
): PosHint[] {
  const prev = prevWordTokenLower(tokens, idx)
  const next = nextWordTokenLower(tokens, idx)

  if (prev && DEGREE_ADVERBS.has(prev)) {
    const hasAdv = (word.trans ?? []).some(t => posMatches(t.pos, 'adv'))
    const hasAdj = (word.trans ?? []).some(t => posMatches(t.pos, 'adj'))
    if (next && NOUN_PRECEDERS.has(next) && hasAdv) return ['adv', 'adj']
    if (hasAdj && (!next || (!NOUN_PRECEDERS.has(next) && !VERB_PRECEDERS.has(next)))) {
      return hasAdv ? ['adv', 'adj'] : ['adj', 'adv']
    }
    return ['adv', 'adj']
  }

  if (prev && LINKING_VERBS.has(prev)) {
    return ['adj', 'v']
  }

  if (prev && VERB_PRECEDERS.has(prev)) {
    // to / can / will / did 后的原形动词不会以 -s 结尾；若为 to + -s 复数名词（如 according to experts），应识别为名词
    const rawCur = (tokens[idx]?.text ?? '').trim().toLowerCase()
    if (prev === 'to' && rawCur.endsWith('s') && !/(?:ss|us|is|ous)$/.test(rawCur)) {
      return ['n']
    }
    return ['v']
  }

  // 若当前词以 -ed/-ing 结尾且后面紧跟实词名词（如 saturated fat），优先当形容词
  const curLower = (tokens[idx]?.text ?? '').trim().toLowerCase()
  const hasAdj = (word.trans ?? []).some(t => posMatches(t.pos, 'adj'))
  if (
    hasAdj &&
    (curLower.endsWith('ed') || curLower.endsWith('ing')) &&
    next &&
    !NOUN_PRECEDERS.has(next) &&
    !VERB_PRECEDERS.has(next) &&
    next.length >= 3
  ) {
    return ['adj', 'v']
  }

  if (prev && NOUN_PRECEDERS.has(prev)) {
    // 若紧跟着还有内容词且当前词存在 adj 词条，倾向形容词（如 a full meal 中的 full）
    const nextIsContent = next && !NOUN_PRECEDERS.has(next) && !VERB_PRECEDERS.has(next) && next.length >= 3
    if (nextIsContent && hasAdj) return ['adj', 'n']
    return ['n']
  }

  if (prev && SUBJECT_PRONOUNS.has(prev)) {
    return ['v', 'adv']
  }

  // 无明确上下文词性线索时，交给频次排序自然挑选最高频义，不再强行偏好名词
  return []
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
  watch: '注意',
  cursing: '爆粗口',
  cursed: '爆粗口',
  swearing: '骂脏话',
  blasting: '外放轰鸣',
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
      const posHints = inferContextPosHints(tokens, i, found)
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
