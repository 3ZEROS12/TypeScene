<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import dayjs from 'dayjs'
import { State, type Card } from 'ts-fsrs'
import { BackIcon, BaseButton, BaseInput, BasePage, Pagination, PopConfirm, Toast } from '@/base'
import Empty from '@/components/Empty.vue'
import { useBaseStore } from '@/core/stores/base.ts'
import { useSettingStore } from '@/core/stores/setting.ts'
import { APP_NAME } from '@/core/config/env.ts'
import { createFsrsInstance, getCardRetrievability } from '@/core/hooks/fsrs.ts'
import { useDataSyncPersistence } from '@/core/composables/useDataSyncPersistence.ts'

useSeoMeta({
  title: `记忆曲线与复习规划｜${APP_NAME}`,
})

type ScopeMode = 'all' | 'current'
type FilterMode = 'all' | 'due' | 'risk' | 'stable'

interface FsrsRow {
  word: string
  card: Card
  stateLabel: string
  stateKey: 'new' | 'learning' | 'review'
  retrievability: number
  stability: number
  difficulty: number
  reps: number
  lapses: number
  dueDays: number
  dueText: string
  isOverdue: boolean
  isDueToday: boolean
  isStable: boolean
}

const PAGE_SIZE = 50

const router = useRouter()
const store = useBaseStore()
const settingStore = useSettingStore()
const dataSync = useDataSyncPersistence()

const scope = ref<ScopeMode>('all')
const filter = ref<FilterMode>('all')
const searchKey = ref('')
const pageNo = ref(1)

const hasCurrentDict = computed(() => Boolean(store.sdict?.id && store.sdict.words.length > 0))
const currentDictWordSet = computed(() => new Set(store.sdict.words.map(w => w.word)))

const scopedEntries = computed(() => {
  const entries = Object.entries(store.fsrsData ?? {})
  if (scope.value === 'current' && hasCurrentDict.value) {
    return entries.filter(([word]) => currentDictWordSet.value.has(word))
  }
  return entries
})

function resolveStateLabel(card: Card): { label: string; key: 'new' | 'learning' | 'review' } {
  if (card.state === State.New) return { label: '新学', key: 'new' }
  if (card.state === State.Review && (Number(card.stability) || 0) >= 21) {
    return { label: '长期稳固', key: 'review' }
  }
  return { label: '巩固中', key: 'learning' }
}

function formatDueText(dueDays: number): string {
  if (dueDays < 0) return `已逾期 ${Math.abs(dueDays)} 天`
  if (dueDays === 0) return '今天到期'
  if (dueDays === 1) return '明天到期'
  return `${dueDays} 天后`
}

const rows = computed<FsrsRow[]>(() => {
  const entries = scopedEntries.value
  if (!entries.length) return []
  const nowDate = new Date()
  const todayStart = dayjs(nowDate).startOf('day')
  const fsrs = createFsrsInstance(settingStore.fsrsParameters)

  return entries
    .map(([word, card]) => {
      const r = getCardRetrievability(card, settingStore.fsrsParameters, nowDate, fsrs)
      const dueDayStart = dayjs(card.due).startOf('day')
      const dueDays = dueDayStart.diff(todayStart, 'day')
      const stateInfo = resolveStateLabel(card)
      const stability = Number(card.stability) || 0
      const difficulty = Number(card.difficulty) || 0
      return {
        word,
        card,
        stateLabel: stateInfo.label,
        stateKey: stateInfo.key,
        retrievability: r,
        stability,
        difficulty,
        reps: Number(card.reps) || 0,
        lapses: Number(card.lapses) || 0,
        dueDays,
        dueText: formatDueText(dueDays),
        isOverdue: dueDays < 0,
        isDueToday: dueDays <= 0,
        isStable: card.state === State.Review && stability >= 21,
      }
    })
    .sort((a, b) => {
      if (Math.abs(a.retrievability - b.retrievability) > 1e-6) {
        return a.retrievability - b.retrievability
      }
      return a.dueDays - b.dueDays
    })
})

const summary = computed(() => {
  const list = rows.value
  const total = list.length
  const dueToday = list.filter(r => r.isDueToday).length
  const overdue = list.filter(r => r.isOverdue).length
  const stableCount = list.filter(r => r.isStable).length
  const avgR = total ? Math.round((list.reduce((acc, r) => acc + r.retrievability, 0) / total) * 100) : 0
  return { total, dueToday, overdue, stableCount, avgR }
})

const sevenDayBuckets = computed(() => {
  const counts = [0, 0, 0, 0, 0, 0, 0]
  for (const row of rows.value) {
    if (row.dueDays <= 0) {
      counts[0]++
    } else if (row.dueDays <= 6) {
      counts[row.dueDays]++
    }
  }
  const max = Math.max(1, ...counts)
  const labels = ['今天', '明天', '+2天', '+3天', '+4天', '+5天', '+6天']
  return counts.map((count, idx) => ({
    label: labels[idx],
    count,
    heightPct: count > 0 ? Math.max(10, Math.round((count / max) * 100)) : 4,
    isToday: idx === 0,
  }))
})

const filteredRows = computed(() => {
  const query = searchKey.value.trim().toLowerCase()
  return rows.value.filter(row => {
    if (filter.value === 'due' && !row.isDueToday) return false
    if (filter.value === 'risk' && row.retrievability >= 0.8) return false
    if (filter.value === 'stable' && !row.isStable) return false
    if (query && !row.word.toLowerCase().includes(query)) return false
    return true
  })
})

const pagedRows = computed(() => {
  const start = (pageNo.value - 1) * PAGE_SIZE
  return filteredRows.value.slice(start, start + PAGE_SIZE)
})

watch([scope, filter, searchKey], () => {
  pageNo.value = 1
})

async function resetWordCard(word: string) {
  if (!store.fsrsData[word]) return
  delete store.fsrsData[word]
  await dataSync.saveDictState()
  Toast.success(`已重置「${word}」的记忆曲线记录`)
}
</script>

<template>
  <BasePage>
    <div class="card flex flex-col gap-5 color-main">
      <!-- 顶部导航 -->
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex items-center gap-3 min-w-0 flex-1">
          <BackIcon class="shrink-0" />
          <div class="min-w-0">
            <div class="page-title truncate">记忆曲线与复习规划</div>
            <div class="text-xs text-[var(--color-sub-text)] mt-0.5 truncate">
              FSRS-6 按天调度 · 当日到期词按提取概率 R 由低到高优先安排复习
            </div>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-2 shrink-0">
          <div class="inline-flex rounded-lg border border-solid border-[var(--color-line)] p-0.5 bg-[var(--color-second)]/40">
            <button
              type="button"
              class="fsrs-pill-btn whitespace-nowrap"
              :class="{ active: scope === 'all' }"
              @click="scope = 'all'"
            >
              全部词书
            </button>
            <button
              v-if="hasCurrentDict"
              type="button"
              class="fsrs-pill-btn max-w-48 truncate"
              :class="{ active: scope === 'current' }"
              :title="`当前：${store.sdict.name}`"
              @click="scope = 'current'"
            >
              当前：{{ store.sdict.name }}
            </button>
          </div>
          <BaseButton size="small" type="info" @click="router.push('/setting?tab=fsrs')">参数设置</BaseButton>
        </div>
      </div>

      <!-- 4 项汇总指标 -->
      <div class="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div class="fsrs-kpi-card">
          <div class="text-xs text-[var(--color-sub-text)]">已跟踪词数</div>
          <div class="text-2xl font-bold mt-1 tabular-nums">{{ summary.total }}</div>
          <div class="text-xs text-[var(--color-sub-text)] mt-0.5">已纳入 FSRS 记忆调度</div>
        </div>
        <div class="fsrs-kpi-card">
          <div class="text-xs text-[var(--color-sub-text)]">今日待复习</div>
          <div class="text-2xl font-bold mt-1 color-[var(--color-link)] tabular-nums">{{ summary.dueToday }}</div>
          <div class="text-xs text-[var(--color-sub-text)] mt-0.5">含 {{ summary.overdue }} 个逾期词</div>
        </div>
        <div class="fsrs-kpi-card">
          <div class="text-xs text-[var(--color-sub-text)]">长期稳固词</div>
          <div class="text-2xl font-bold mt-1 tabular-nums">{{ summary.stableCount }}</div>
          <div class="text-xs text-[var(--color-sub-text)] mt-0.5">记忆稳定度 ≥ 21 天</div>
        </div>
        <div class="fsrs-kpi-card">
          <div class="text-xs text-[var(--color-sub-text)]">平均记忆留存率</div>
          <div class="text-2xl font-bold mt-1 tabular-nums">{{ summary.avgR }}%</div>
          <div class="text-xs text-[var(--color-sub-text)] mt-0.5">当前时刻估算提取概率 R</div>
        </div>
      </div>

      <!-- 未来 7 天复习分布 -->
      <div class="fsrs-section-box">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div class="text-sm font-semibold">未来 7 天预计复习分布</div>
          <div class="text-xs text-[var(--color-sub-text)]">开启防雪崩抖动后，同日学完的新词会自动错峰分散到期</div>
        </div>
        <div class="grid grid-cols-7 gap-2 items-end h-36 pt-6">
          <div
            v-for="item in sevenDayBuckets"
            :key="item.label"
            class="flex flex-col items-center justify-end h-full gap-1.5"
          >
            <div class="text-xs font-medium tabular-nums text-[var(--color-sub-text)]">{{ item.count }}</div>
            <div class="w-full max-w-10 flex items-end justify-center h-22">
              <div
                class="w-full rounded-t transition-all duration-300"
                :class="item.isToday ? 'bg-[var(--color-link)]/85' : 'bg-[var(--color-select-bg)]/55'"
                :style="{ height: `${item.heightPct}%` }"
              ></div>
            </div>
            <div
              class="text-xs text-[var(--color-sub-text)] text-center whitespace-nowrap"
              :title="item.isToday ? '今天（含逾期）' : item.label"
            >{{ item.label }}</div>
          </div>
        </div>
      </div>

      <!-- 筛选与明细 -->
      <div class="fsrs-section-box flex flex-col gap-3">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              class="fsrs-filter-chip"
              :class="{ active: filter === 'all' }"
              @click="filter = 'all'"
            >
              全部 ({{ rows.length }})
            </button>
            <button
              type="button"
              class="fsrs-filter-chip"
              :class="{ active: filter === 'due' }"
              @click="filter = 'due'"
            >
              今日到期 ({{ summary.dueToday }})
            </button>
            <button
              type="button"
              class="fsrs-filter-chip"
              :class="{ active: filter === 'risk' }"
              @click="filter = 'risk'"
            >
              高遗忘风险 R&lt;80% ({{ rows.filter(r => r.retrievability < 0.8).length }})
            </button>
            <button
              type="button"
              class="fsrs-filter-chip"
              :class="{ active: filter === 'stable' }"
              @click="filter = 'stable'"
            >
              已稳固 ({{ summary.stableCount }})
            </button>
          </div>
          <div class="w-full sm:w-56">
            <BaseInput v-model="searchKey" clearable placeholder="搜索已记录的单词..." />
          </div>
        </div>

        <div v-if="pagedRows.length === 0" class="flex flex-col items-center gap-3 py-6">
          <Empty />
          <BaseButton v-if="rows.length === 0" type="primary" @click="router.push('/words')">
            去单词页开始学习
          </BaseButton>
        </div>

        <div v-else class="overflow-x-auto">
          <table class="w-full text-sm border-collapse">
            <thead>
              <tr class="text-left text-xs text-[var(--color-sub-text)] border-0 border-b border-solid border-[var(--color-line)]">
                <th class="py-2 pr-3 font-medium">单词</th>
                <th class="py-2 pr-3 font-medium">阶段</th>
                <th class="py-2 pr-3 font-medium">当前留存率 R</th>
                <th class="py-2 pr-3 font-medium">稳定度 S</th>
                <th class="py-2 pr-3 font-medium">复习 / 遗忘</th>
                <th class="py-2 pr-3 font-medium">下次到期</th>
                <th class="py-2 text-right font-medium">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in pagedRows"
                :key="row.word"
                class="border-0 border-b border-solid border-[var(--color-line)]/60 hover:bg-[var(--color-second)]/35"
              >
                <td class="py-2.5 pr-3 font-medium en-article-family text-base">{{ row.word }}</td>
                <td class="py-2.5 pr-3">
                  <span class="fsrs-badge" :class="`state-${row.stateKey}`">{{ row.stateLabel }}</span>
                </td>
                <td class="py-2.5 pr-3 tabular-nums">
                  <span :class="row.retrievability < 0.8 ? 'fsrs-risk-text font-medium' : ''">
                    {{ Math.round(row.retrievability * 100) }}%
                  </span>
                </td>
                <td class="py-2.5 pr-3 tabular-nums text-[var(--color-sub-text)]">
                  {{ row.stability >= 1 ? `${row.stability.toFixed(1)} 天` : '< 1 天' }}
                </td>
                <td class="py-2.5 pr-3 tabular-nums text-[var(--color-sub-text)]">
                  {{ row.reps }} 次 / {{ row.lapses }} 忘
                </td>
                <td class="py-2.5 pr-3 tabular-nums" :class="row.isDueToday ? 'color-[var(--color-link)] font-medium' : 'text-[var(--color-sub-text)]'">
                  {{ row.dueText }}
                </td>
                <td class="py-2.5 text-right">
                  <PopConfirm
                    :title="`重置「${row.word}」的记忆记录？重置后将在后续练习中按新词重新评估`"
                    @confirm="resetWordCard(row.word)"
                  >
                    <BaseButton size="small" type="info">重置</BaseButton>
                  </PopConfirm>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-if="filteredRows.length > PAGE_SIZE" class="flex justify-end pt-2">
          <Pagination v-model:current-page="pageNo" :page-size="PAGE_SIZE" :total="filteredRows.length" />
        </div>
      </div>
    </div>
  </BasePage>
</template>

<style scoped lang="scss">
.fsrs-kpi-card {
  min-width: 0;
  overflow: hidden;
  padding: 0.9rem 1rem;
  border-radius: 0.65rem;
  background: color-mix(in srgb, var(--color-second) 55%, transparent);
  border: 1px solid var(--color-line);
}

.fsrs-section-box {
  padding: 1rem;
  border-radius: 0.75rem;
  border: 1px solid var(--color-line);
  background: color-mix(in srgb, var(--color-second) 22%, transparent);
}

.fsrs-pill-btn {
  border: none;
  background: transparent;
  color: var(--color-sub-text);
  font-size: 0.8rem;
  padding: 0.3rem 0.75rem;
  border-radius: 0.4rem;
  cursor: pointer;
  transition: all 0.2s ease;

  &.active {
    background: var(--bg-card-primary);
    color: var(--color-main);
    font-weight: 600;
  }
}

.fsrs-filter-chip {
  border: 1px solid var(--color-line);
  background: transparent;
  color: var(--color-sub-text);
  font-size: 0.78rem;
  padding: 0.28rem 0.7rem;
  border-radius: 999px;
  cursor: pointer;
  transition: all 0.2s ease;

  &.active {
    border-color: var(--color-link);
    color: var(--color-link);
    background: color-mix(in srgb, var(--color-link) 10%, transparent);
    font-weight: 600;
  }
}

.fsrs-badge {
  display: inline-block;
  font-size: 0.72rem;
  padding: 0.12rem 0.48rem;
  border-radius: 999px;
  border: 1px solid var(--color-line);
  color: var(--color-sub-text);

  &.state-review {
    border-color: color-mix(in srgb, var(--color-link) 35%, transparent);
    color: var(--color-link);
    background: color-mix(in srgb, var(--color-link) 8%, transparent);
  }
}

.fsrs-risk-text {
  color: #b45309;
}

:global(html.dark) .fsrs-risk-text {
  color: #e6a84c;
}
</style>
