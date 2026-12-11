export interface RoseBloomStage {
  stage: 1 | 2 | 3 | 4 | 5
  src: string
  label: string
  hint: string
}

export const ROSE_BLOOM_STAGES: readonly RoseBloomStage[] = [
  {
    stage: 1,
    src: '/imgs/brand/rose/stage-1.png',
    label: '含苞待放',
    hint: '今天还没开始练习，敲下第一组词让它慢慢舒展',
  },
  {
    stage: 2,
    src: '/imgs/brand/rose/stage-2.png',
    label: '微微露蕊',
    hint: '已经迈出第一步，继续完成今日目标',
  },
  {
    stage: 3,
    src: '/imgs/brand/rose/stage-3.png',
    label: '初绽花苞',
    hint: '今日进度已接近过半，保持节奏',
  },
  {
    stage: 4,
    src: '/imgs/brand/rose/stage-4.png',
    label: '即将盛开',
    hint: '离今日目标只差最后一点点',
  },
  {
    stage: 5,
    src: '/imgs/brand/rose/stage-5.png',
    label: '今日盛放',
    hint: '今日学习目标已达成，辛苦了',
  },
] as const

export function getRoseStageByIndex(stage: number): RoseBloomStage {
  const clamped = Math.max(1, Math.min(5, Math.round(stage || 1)))
  return ROSE_BLOOM_STAGES[clamped - 1]
}

export function getRoseStageByProgress(ratio: number, hasActivityToday = false): RoseBloomStage {
  if (ratio >= 1) return ROSE_BLOOM_STAGES[4]
  if (ratio >= 0.8) return ROSE_BLOOM_STAGES[3]
  if (ratio >= 0.4) return ROSE_BLOOM_STAGES[2]
  if (ratio > 0 || hasActivityToday) return ROSE_BLOOM_STAGES[1]
  return ROSE_BLOOM_STAGES[0]
}
