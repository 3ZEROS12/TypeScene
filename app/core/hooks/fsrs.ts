import { type Card, type CardInput, FSRS, type FSRSParameters, type Grade, Rating, State } from 'ts-fsrs'
import { useSettingStore } from '../stores/setting.ts'

export interface WrongTimesLimits {
  easy: number
  good: number
  hard: number
}

export function createFsrsInstance(params: FSRSParameters): FSRS {
  return new FSRS(params)
}

/**
 * 根据本轮错误次数与卡片阶段推导 FSRS 评分等级：
 * - 新词（State.New / 无历史卡）0 错最高只评 Good（约 2~3 天后巩固），避免首次练习就跳过 8 天；
 * - 只有进入复习态后依然 0 错（或达到 easy 上限）才评 Easy。
 */
export function computeGradeByWrongTimes(
  wrongTimes: number | undefined,
  limits: WrongTimesLimits,
  options?: { isNewCard?: boolean }
): Grade {
  if (wrongTimes === undefined) {
    return Rating.Good
  }
  if (wrongTimes <= limits.easy) {
    return options?.isNewCard ? Rating.Good : Rating.Easy
  }
  if (wrongTimes <= limits.good) {
    return Rating.Good
  }
  if (wrongTimes <= limits.hard) {
    return Rating.Hard
  }
  return Rating.Again
}

/**
 * 计算单张卡片在给定时刻下的提取概率 R ∈ [0, 1]。
 * 新卡或缺少上次复习时间时返回 1（尚未进入遗忘衰减）。
 */
export function getCardRetrievability(
  card: CardInput | Card | undefined | null,
  params: FSRSParameters,
  now: Date = new Date(),
  fsrsInstance?: FSRS
): number {
  if (!card || (card as Card).state === State.New || !(card as Card).last_review) {
    return 1
  }
  const fsrs = fsrsInstance ?? createFsrsInstance(params)
  const raw = Number(fsrs.get_retrievability(card, now, false))
  if (!Number.isFinite(raw)) return 0
  return Math.min(1, Math.max(0, raw))
}

/**
 * 参考墨墨背单词的复习优先级思路：
 * 到期词池超出每日复习上限时，按当下提取概率 R 升序排（R 越低代表遗忘风险越高，优先安排复习）；
 * R 相同时按到期时间更早者优先。
 */
export function sortDueReviewWordsByRisk(
  entries: Array<[string, Card]>,
  params: FSRSParameters,
  now: Date = new Date()
): string[] {
  if (entries.length <= 1) {
    return entries.map(([word]) => word)
  }
  const fsrs = createFsrsInstance(params)
  return entries
    .map(([word, card]) => ({
      word,
      r: getCardRetrievability(card, params, now, fsrs),
      dueMs: new Date(card.due).getTime() || 0,
    }))
    .sort((a, b) => {
      if (Math.abs(a.r - b.r) > 1e-6) return a.r - b.r
      return a.dueMs - b.dueMs
    })
    .map(item => item.word)
}

export function useGetGradeByWrongTimes() {
  const store = useSettingStore()
  function getGradeByWrongTimes(wrongTimes?: number, options?: { isNewCard?: boolean }): Grade {
    return computeGradeByWrongTimes(
      wrongTimes,
      {
        easy: store.fsrsEasyLimit,
        good: store.fsrsGoodLimit,
        hard: store.fsrsHardLimit,
      },
      options
    )
  }
  return { getGradeByWrongTimes }
}

export function useNextCard() {
  const store = useSettingStore()
  function nextCard(card: CardInput | Card, grade: Grade, now: Date = new Date()): Card {
    // 每次调度实时读取最新 fsrsParameters，确保用户在设置页调整参数后立即生效
    const fsrs = createFsrsInstance(store.fsrsParameters)
    return fsrs.next(card, now, grade).card
  }
  function getRetrievability(card: CardInput | Card | undefined | null, now: Date = new Date()): number {
    return getCardRetrievability(card, store.fsrsParameters, now)
  }
  return { nextCard, getRetrievability }
}
