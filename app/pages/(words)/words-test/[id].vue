<script setup lang="ts">
import { computed, onMounted, onUnmounted, toRaw, watch } from 'vue'
import dayjs from 'dayjs'
import isSameOrBefore from 'dayjs/plugin/isSameOrBefore'
import { createEmptyCard, Rating } from 'ts-fsrs'
import { BackIcon, BaseButton, BaseIcon, BasePage, Switch, Toast, VolumeIcon } from '@/base'
import { useRoute, useRouter } from 'vue-router'
import { useBaseStore } from '@/core/stores/base.ts'
import type { Dict, Question, Word } from '@/core/types/types.ts'
import { getDefaultDict } from '@/core/types/func.ts'
import { _getDictDataByUrl, applyDictWordOrder, isDictIdMatch, shuffle, useNav } from '@/core/utils'
import { fetchDictListJson } from '@/core/utils/dictList'
import { DICT_LIST } from '@/core/config/env.ts'
import { useRuntimeStore } from '@/core/stores/runtime.ts'
import { usePlayBeep, usePlayCorrect, usePlayWordAudio } from '@/core/hooks/sound.ts'
import { getShortcutKey } from '@/core/hooks/event.ts'
import { ShortcutKey, WordPracticeMode } from '@/core/types/enum'
import { useSettingStore } from '@/core/stores/setting.ts'
import { buildQuestion } from '@/core/utils/word-test'
import TranslationList from '@/components/word/TranslationList.vue'
import { useWordOptions } from '@/core/hooks/dict.ts'
import { useNextCard } from '@/core/hooks/fsrs.ts'
import { useDataSyncPersistence } from '@/core/composables/useDataSyncPersistence.ts'
import { closeWordCollectPicker, openWordCollectPicker } from '@/core/hooks/useWordCollectPicker.ts'

dayjs.extend(isSameOrBefore)

type TestPhase = 'config' | 'testing' | 'summary'
type TestScope = 'learned' | 'due' | 'all'
type TestCountOption = 10 | 20 | 50 | 'all'

const route = useRoute()
const router = useRouter()
const { nav } = useNav()
const base = useBaseStore()
const runtimeStore = useRuntimeStore()
const settingStore = useSettingStore()
const dataSync = useDataSyncPersistence()
const { nextCard } = useNextCard()
const playBeep = usePlayBeep()
const playCorrect = usePlayCorrect()
const playWordAudio = usePlayWordAudio()
const { isWordCollect, toggleWordCollect } = useWordOptions()

let loading = $ref(true)
let phase = $ref<TestPhase>('config')
let dict = $ref<Dict>()
let question = $ref<Question | null>(null)
let index = $ref(0)
let allWords = $ref<Word[]>([])
let testWords = $ref<Word[]>([])

let scope = $ref<TestScope>('learned')
let countOption = $ref<TestCountOption>(20)
let syncFsrs = $ref(true)

let submitted = $ref(false)
let selectedIndex = $ref(-1)
let correctCount = $ref(0)
let wrongItems = $ref<Word[]>([])
let fsrsDirty = false

const currentWord = $computed(() => question?.candidates[question.correctIndex]?.word)

const ignoreSet = computed(() => base.getIgnoreWordsSet())

function filterIgnored(list: Word[]): Word[] {
  const filtered = list.filter(item => !ignoreSet.value.has(item.word))
  return filtered.length ? filtered : list
}

const learnedPool = computed<Word[]>(() => {
  if (!allWords.length || !dict) return []
  const learnedEnd = dict.complete ? allWords.length : Math.min(Math.max(0, Number(dict.lastLearnIndex) || 0), allWords.length)
  if (learnedEnd <= 0) return []
  return filterIgnored(allWords.slice(0, learnedEnd))
})

const duePool = computed<Word[]>(() => {
  if (!allWords.length) return []
  const wordMap = new Map(allWords.map(item => [item.word, item]))
  const now = dayjs()
  const dueWords: Word[] = []
  for (const [wordKey, card] of Object.entries(base.fsrsData ?? {})) {
    if (ignoreSet.value.has(wordKey)) continue
    if (!dayjs(card.due).isSameOrBefore(now, 'day')) continue
    const target = wordMap.get(wordKey)
    if (target) dueWords.push(target)
  }
  return dueWords
})

const allPool = computed<Word[]>(() => {
  if (!allWords.length) return []
  return filterIgnored(allWords)
})

const activePool = computed<Word[]>(() => {
  if (scope === 'due') return duePool.value
  if (scope === 'learned') return learnedPool.value
  return allPool.value
})

const targetQuestionCount = computed(() => {
  const available = activePool.value.length
  if (!available) return 0
  if (countOption === 'all') return available
  return Math.min(countOption, available)
})

const accuracyPercent = computed(() => {
  if (!testWords.length) return 0
  return Math.round((correctCount / testWords.length) * 100)
})

function openCollectPicker(word: Word, event: MouseEvent) {
  openWordCollectPicker(word, event.currentTarget as HTMLElement, {
    excludeDictId: dict?.id != null ? String(dict.id) : undefined,
  })
}

function buildCurrentQuestion() {
  const word = testWords[index]
  question = word ? buildQuestion(word, allWords) : null
}

function startSessionWithPool(pool: Word[], countLimit?: number) {
  const cleanPool = pool.filter(Boolean)
  if (!cleanPool.length) {
    Toast.warning('当前范围没有可测试的单词！')
    return
  }
  const shuffled = shuffle(cleanPool)
  testWords = countLimit && countLimit > 0 ? shuffled.slice(0, countLimit) : shuffled
  index = 0
  submitted = false
  selectedIndex = -1
  correctCount = 0
  wrongItems = []
  phase = 'testing'
  if (typeof document !== 'undefined') {
    ;(document.activeElement as HTMLElement | null)?.blur?.()
  }
  buildCurrentQuestion()
  if (settingStore.wordSound) playCurrentWord(false)
}

function startConfiguredTest() {
  startSessionWithPool(activePool.value, countOption === 'all' ? undefined : countOption)
}

function retryWrongWords() {
  if (!wrongItems.length) return
  startSessionWithPool(wrongItems.slice())
}

function startAnotherRound() {
  startSessionWithPool(activePool.value, countOption === 'all' ? undefined : countOption)
}

function backToConfig() {
  closeWordCollectPicker()
  submitted = false
  selectedIndex = -1
  phase = 'config'
}

async function flushFsrsIfDirty() {
  if (!fsrsDirty) return
  fsrsDirty = false
  await dataSync.saveDictState()
}

async function init() {
  loading = true
  try {
    let dictId = String(route.params.id ?? '')
    let d = base.word.bookList.find(v => isDictIdMatch(v, dictId))
    if (!d && runtimeStore.editDict?.id && isDictIdMatch(runtimeStore.editDict, dictId)) {
      d = runtimeStore.editDict
    }
    if (!d) {
      const dictList = await fetchDictListJson(DICT_LIST.WORD.ALL)
      const found = dictList.flat().find(v => isDictIdMatch(v, dictId))
      if (found) d = getDefaultDict(found)
    }
    if (!d && isDictIdMatch(base.sdict, dictId)) {
      d = base.sdict
    }
    if (!d?.id) {
      loading = false
      return router.push('/words')
    }

    if (!d.words?.length && !d.custom && !d.system) {
      const loaded = await _getDictDataByUrl(d)
      loaded.wordOrderMode = d.wordOrderMode ?? 'default'
      loaded.shuffleSeed = d.shuffleSeed
      loaded.lastLearnIndex = d.lastLearnIndex
      loaded.perDayStudyNumber = d.perDayStudyNumber
      loaded.complete = d.complete
      loaded.words = applyDictWordOrder(loaded.words, loaded)
      d = loaded
    }

    dict = d
    allWords = toRaw(dict.words).slice()
    loading = false

    if (!allWords.length) {
      Toast.warning('没有单词可测试！')
      return
    }

    if (learnedPool.value.length >= 4) {
      scope = 'learned'
    } else if (duePool.value.length >= 4) {
      scope = 'due'
    } else {
      scope = 'all'
    }

    // 若来自「随机单词测试」弹窗且已显式指定范围与题量，则重新真洗牌后直接开考
    const isFromShuffleDialog =
      settingStore.wordPracticeMode === WordPracticeMode.ShuffleWordsTest &&
      Boolean(runtimeStore.routeData?.shuffleRange) &&
      Boolean(runtimeStore.routeData?.taskWords?.review?.length)

    if (isFromShuffleDialog) {
      startSessionWithPool(toRaw(runtimeStore.routeData.taskWords.review))
      Toast.info('按快捷键进行选择，例如按 [' + aShortcutKey + '] 选择 A', { duration: 3000 })
    } else {
      phase = 'config'
    }
  } catch (e) {
    console.error('words-test init failed', e)
    loading = false
    Toast.error('词库加载失败，请返回重试')
  }
}

function select(i: number) {
  if (phase !== 'testing') return
  const q = question
  if (!q || submitted) return
  if (i < 0 || i >= q.candidates.length) return
  selectedIndex = i
  submitted = true
  const targetWord = q.candidates[q.correctIndex]?.word
  if (!targetWord) return

  if (i === q.correctIndex) {
    correctCount++
    playCorrect()
    if (syncFsrs && base.fsrsData[targetWord.word]) {
      base.fsrsData[targetWord.word] = nextCard(base.fsrsData[targetWord.word], Rating.Good)
      fsrsDirty = true
    }
  } else {
    playBeep()
    const lower = targetWord.word.toLowerCase()
    if (!wrongItems.some(item => item.word.toLowerCase() === lower)) {
      wrongItems.push(targetWord)
    }
    if (!base.wrong.words.find((v: Word) => v.word.toLowerCase() === lower)) {
      base.wrong.words.push(targetWord)
      base.wrong.length = base.wrong.words.length
    }
    if (syncFsrs) {
      const card = base.fsrsData[targetWord.word] ?? createEmptyCard()
      base.fsrsData[targetWord.word] = nextCard(card, Rating.Again)
      fsrsDirty = true
    }
  }
}

function playCurrentWord(handle = true) {
  if (!question) return
  const word = question.candidates[question.correctIndex]?.word.word
  if (word) playWordAudio(word, handle)
}

async function next() {
  if (phase !== 'testing' || !submitted) return
  closeWordCollectPicker()
  submitted = false
  selectedIndex = -1
  if (index + 1 >= testWords.length) {
    phase = 'summary'
    await flushFsrsIfDirty()
    return
  }
  index++
  buildCurrentQuestion()
  if (settingStore.wordSound) playCurrentWord(false)
}

async function skipQuestion() {
  if (phase !== 'testing') return
  closeWordCollectPicker()
  submitted = false
  selectedIndex = -1
  if (index + 1 >= testWords.length) {
    phase = 'summary'
    await flushFsrsIfDirty()
    return
  }
  index++
  buildCurrentQuestion()
  if (settingStore.wordSound) playCurrentWord(false)
}

async function end() {
  closeWordCollectPicker()
  await flushFsrsIfDirty()
  router.back()
}

async function backToWords() {
  closeWordCollectPicker()
  await flushFsrsIfDirty()
  nav('/words')
}

const aShortcutKey = $computed(() => settingStore.shortcutKeyMap[ShortcutKey.ChooseA] || '1')
const bShortcutKey = $computed(() => settingStore.shortcutKeyMap[ShortcutKey.ChooseB] || '2')
const cShortcutKey = $computed(() => settingStore.shortcutKeyMap[ShortcutKey.ChooseC] || '3')
const dShortcutKey = $computed(() => settingStore.shortcutKeyMap[ShortcutKey.ChooseD] || '4')
const nextShortcutKey = $computed(() => settingStore.shortcutKeyMap[ShortcutKey.WordTestingNext] || 'Space')
const soundShortcutKey = $computed(() => settingStore.shortcutKeyMap[ShortcutKey.PlayWordPronunciation] || 'Tab')

const CODE_OPTION_INDEX: Record<string, number> = {
  Digit1: 0,
  Numpad1: 0,
  KeyA: 0,
  Digit2: 1,
  Numpad2: 1,
  KeyB: 1,
  Digit3: 2,
  Numpad3: 2,
  KeyC: 2,
  Digit4: 3,
  Numpad4: 3,
  KeyD: 3,
}

const KEY_OPTION_INDEX: Record<string, number> = {
  '1': 0,
  a: 0,
  A: 0,
  '2': 1,
  b: 1,
  B: 1,
  '3': 2,
  c: 2,
  C: 2,
  '4': 3,
  d: 3,
  D: 3,
}

function handleTestKeyDown(e: KeyboardEvent) {
  if (window?.disableEventListener) return
  if (e.ctrlKey || e.metaKey || e.altKey) return
  const target = e.target as HTMLElement | null
  if (target?.closest('input, textarea, select, [contenteditable="true"]')) return

  if (phase === 'config') {
    if ((e.code === 'Enter' || e.code === 'NumpadEnter' || e.key === 'Enter') && targetQuestionCount.value > 0) {
      e.preventDefault()
      startConfiguredTest()
    }
    return
  }

  if (phase !== 'testing') return

  const shortcut = getShortcutKey(e)
  const shortcutMap = settingStore.shortcutKeyMap

  if (shortcut && shortcut === shortcutMap[ShortcutKey.PlayWordPronunciation]) {
    e.preventDefault()
    playCurrentWord()
    return
  }
  if (e.code === 'KeyR' || e.key === 'r' || e.key === 'R') {
    e.preventDefault()
    playCurrentWord()
    return
  }

  if (!submitted) {
    const customChoices = [
      shortcutMap[ShortcutKey.ChooseA],
      shortcutMap[ShortcutKey.ChooseB],
      shortcutMap[ShortcutKey.ChooseC],
      shortcutMap[ShortcutKey.ChooseD],
    ]
    const customIndex = shortcut ? customChoices.indexOf(shortcut) : -1
    const mappedIndex =
      customIndex >= 0
        ? customIndex
        : (CODE_OPTION_INDEX[e.code] ?? KEY_OPTION_INDEX[e.key] ?? -1)
    if (mappedIndex >= 0) {
      e.preventDefault()
      select(mappedIndex)
    }
    return
  }

  if (
    (shortcut && shortcut === shortcutMap[ShortcutKey.WordTestingNext]) ||
    e.code === 'Space' ||
    e.code === 'Enter' ||
    e.code === 'NumpadEnter' ||
    e.code === 'ArrowRight' ||
    e.key === ' ' ||
    e.key === 'Enter' ||
    e.key === 'ArrowRight'
  ) {
    e.preventDefault()
    void next()
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleTestKeyDown)
})

let initialized = false
watch(
  () => base.load,
  loaded => {
    if (loaded && !initialized) {
      initialized = true
      void init()
    }
  },
  { immediate: true }
)
onUnmounted(() => {
  window.removeEventListener('keydown', handleTestKeyDown)
  closeWordCollectPicker()
  void flushFsrsIfDirty()
})
</script>

<template>
  <BasePage>
    <div class="card flex flex-col text-xl color-main">
      <div class="flex items-center justify-between gap-3">
        <div class="flex items-center gap-2 min-w-0 flex-1">
          <BackIcon class="shrink-0" />
          <div class="page-title truncate" :title="`单词测试：${dict?.name || '加载中...'}`">
            单词测试：{{ dict?.name || '加载中...' }}
          </div>
        </div>
        <div class="flex items-center gap-3 shrink-0">
          <BaseButton v-if="phase === 'testing'" size="small" type="info" @click="backToConfig">重新配置</BaseButton>
          <div v-if="phase === 'testing'" class="text-base tabular-nums text-[var(--color-sub-text)]">
            {{ index + 1 }} / {{ testWords.length }}
          </div>
        </div>
      </div>
      <div class="line my-2"></div>

      <div v-if="loading" class="py-12 text-center text-base text-[var(--color-sub-text)]">
        正在加载词库与干扰项...
      </div>

      <!-- 测试配置卡 -->
      <div v-else-if="phase === 'config'" class="flex flex-col gap-5 py-2 max-w-190">
        <div class="text-sm text-[var(--color-sub-text)]">
          每次开考均执行真正随机洗牌，并自动过滤「已掌握」与简单词，给出四选一混淆释义题。
        </div>

        <div class="test-config-panel flex flex-col gap-4">
          <div class="flex flex-col gap-2">
            <div class="text-sm font-semibold">出题范围</div>
            <div class="flex flex-wrap gap-2">
              <button
                type="button"
                class="test-chip"
                :class="{ active: scope === 'learned', disabled: !learnedPool.length }"
                :disabled="!learnedPool.length"
                @click="scope = 'learned'"
              >
                已学单词 ({{ learnedPool.length }})
              </button>
              <button
                type="button"
                class="test-chip"
                :class="{ active: scope === 'due', disabled: !duePool.length }"
                :disabled="!duePool.length"
                @click="scope = 'due'"
              >
                今日到期复习 ({{ duePool.length }})
              </button>
              <button
                type="button"
                class="test-chip"
                :class="{ active: scope === 'all', disabled: !allPool.length }"
                :disabled="!allPool.length"
                @click="scope = 'all'"
              >
                整本词典 ({{ allPool.length }})
              </button>
            </div>
          </div>

          <div class="border-0 border-t border-solid border-[var(--color-line)] pt-4 flex flex-col gap-2">
            <div class="text-sm font-semibold">本轮题量</div>
            <div class="flex flex-wrap gap-2">
              <button
                v-for="opt in [10, 20, 50, 'all'] as const"
                :key="String(opt)"
                type="button"
                class="test-chip"
                :class="{ active: countOption === opt }"
                @click="countOption = opt"
              >
                {{ opt === 'all' ? `全部 (${activePool.length})` : `${opt} 题` }}
              </button>
            </div>
          </div>

          <div class="border-0 border-t border-solid border-[var(--color-line)] pt-4 flex items-center justify-between gap-4">
            <div>
              <div class="text-sm font-medium">同步结果到 FSRS 记忆曲线</div>
              <div class="text-xs text-[var(--color-sub-text)] mt-0.5">
                开启后，测错的词会记入错词本并按「忘记」拉回明天复习，已入库词答对按「良好」推进间隔。
              </div>
            </div>
            <Switch v-model="syncFsrs" />
          </div>
        </div>

        <div class="text-xs text-[var(--color-sub-text)] flex flex-wrap items-center gap-x-3 gap-y-1">
          <span>键盘操作：</span>
          <span><kbd class="ts-kbd">1–4</kbd> 或 <kbd class="ts-kbd">A–D</kbd> 选择</span>
          <span><kbd class="ts-kbd">Space</kbd> / <kbd class="ts-kbd">Enter</kbd> 下一题</span>
          <span><kbd class="ts-kbd">R</kbd> 重播发音</span>
        </div>

        <div class="flex items-center gap-3 pt-1">
          <BaseButton type="primary" size="large" :disabled="!targetQuestionCount" @click="startConfiguredTest">
            开始测试（{{ targetQuestionCount }} 题）
          </BaseButton>
          <BaseButton type="info" size="large" @click="end">返回</BaseButton>
        </div>
      </div>

      <!-- 答题视图 -->
      <div v-else-if="phase === 'testing' && question" class="flex flex-col gap-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div v-if="currentWord" class="text-4xl en-article-family flex flex-wrap items-center gap-2">
            <span>{{ currentWord.word }}</span>
            <VolumeIcon
              :title="`发音 (${soundShortcutKey} / R)`"
              :cb="playCurrentWord"
            />
            <BaseIcon
              :title="isWordCollect(currentWord) ? $t('uncollect') : $t('collect')"
              @click.stop="toggleWordCollect(currentWord)"
            >
              <IconFluentStar16Filled v-if="isWordCollect(currentWord)" />
              <IconFluentStar16Regular v-else />
            </BaseIcon>
            <BaseIcon :title="$t('collect_to_dict')" @click.stop="openCollectPicker(currentWord, $event)">
              <IconFluentStarAdd16Regular />
            </BaseIcon>
          </div>
          <div class="text-xs text-[var(--color-sub-text)] hidden md:flex items-center gap-2">
            <span><kbd class="ts-kbd">1–4</kbd> / <kbd class="ts-kbd">A–D</kbd> 选答</span>
            <span>·</span>
            <span><kbd class="ts-kbd">Space</kbd> 下一题</span>
          </div>
        </div>

        <div class="grid gap-3">
          <div
            v-for="(opt, i) in question.candidates"
            :key="opt.word.word"
            class="option border border-solid rounded-xl cursor-pointer px-4 py-3 flex flex-col justify-between gap-2 transition-colors"
            :class="{
              'option-correct': submitted && i === question.correctIndex,
              'option-wrong': submitted && i === selectedIndex && i !== question.correctIndex,
            }"
            @click="submitted ? playWordAudio(opt.word.word) : select(i)"
          >
            <div class="flex items-start gap-3">
              <kbd class="ts-kbd mt-1 shrink-0">
                {{ ['A', 'B', 'C', 'D'][i] }} · {{ [aShortcutKey, bShortcutKey, cShortcutKey, dShortcutKey][i] }}
              </kbd>
              <TranslationList class="flex-1 min-w-0" :word="opt.word" :show-full="false" :core-only="!submitted"></TranslationList>
            </div>
            <div
              class="flex items-center gap-2 text-sm pl-14"
              :class="{ 'cursor-pointer': submitted }"
              v-opacity="submitted"
              @click.stop="submitted && playWordAudio(opt.word.word)"
            >
              <span class="en-article-family font-medium">{{ opt.word.word }}</span>
              <VolumeIcon v-if="submitted" :title="'发音'" :cb="() => playWordAudio(opt.word.word)" />
              <template v-if="submitted">
                <BaseIcon
                  :title="isWordCollect(opt.word) ? $t('uncollect') : $t('collect')"
                  @click.stop="toggleWordCollect(opt.word)"
                >
                  <IconFluentStar16Filled v-if="isWordCollect(opt.word)" />
                  <IconFluentStar16Regular v-else />
                </BaseIcon>
                <BaseIcon :title="$t('collect_to_dict')" @click.stop="openCollectPicker(opt.word, $event)">
                  <IconFluentStarAdd16Regular />
                </BaseIcon>
              </template>
            </div>
          </div>
        </div>

        <div class="mt-2 flex flex-wrap items-center gap-3">
          <BaseButton type="primary" :disabled="!submitted" @click="next">
            {{ index + 1 >= testWords.length ? '查看测试成绩' : `下一题 [${nextShortcutKey}]` }}
          </BaseButton>
          <BaseButton v-if="!submitted" type="info" @click="skipQuestion">跳过本题</BaseButton>
          <BaseButton type="info" @click="end">结束</BaseButton>
        </div>
      </div>

      <!-- 结算成绩单 -->
      <div v-else-if="phase === 'summary'" class="flex flex-col gap-5 py-2">
        <div class="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div class="summary-kpi">
            <div class="text-xs text-[var(--color-sub-text)]">本轮题数</div>
            <div class="text-2xl font-bold mt-1">{{ testWords.length }}</div>
          </div>
          <div class="summary-kpi">
            <div class="text-xs text-[var(--color-sub-text)]">答对</div>
            <div class="text-2xl font-bold mt-1 summary-correct">{{ correctCount }}</div>
          </div>
          <div class="summary-kpi">
            <div class="text-xs text-[var(--color-sub-text)]">答错</div>
            <div class="text-2xl font-bold mt-1 summary-wrong">{{ wrongItems.length }}</div>
          </div>
          <div class="summary-kpi">
            <div class="text-xs text-[var(--color-sub-text)]">正确率</div>
            <div class="text-2xl font-bold mt-1 color-[var(--color-link)]">{{ accuracyPercent }}%</div>
          </div>
        </div>

        <div v-if="wrongItems.length" class="flex flex-col gap-2">
          <div class="text-sm font-semibold">本轮错词复盘（已同步加入错词本）</div>
          <div class="grid gap-2 max-h-80 overflow-y-auto pr-1">
            <div
              v-for="item in wrongItems"
              :key="item.word"
              class="rounded-lg border border-solid border-[var(--color-line)] p-3 flex flex-wrap items-center justify-between gap-2 bg-[var(--color-second)]/25"
            >
              <div class="flex flex-col gap-1">
                <div class="flex items-center gap-2">
                  <span class="text-lg font-semibold en-article-family">{{ item.word }}</span>
                  <VolumeIcon :title="'发音'" :cb="() => playWordAudio(item.word)" />
                </div>
                <div class="text-sm text-[var(--color-sub-text)]">
                  <TranslationList :word="item" :show-full="false" :core-only="true" />
                </div>
              </div>
              <div class="flex items-center gap-2">
                <BaseIcon
                  :title="isWordCollect(item) ? $t('uncollect') : $t('collect')"
                  @click.stop="toggleWordCollect(item)"
                >
                  <IconFluentStar16Filled v-if="isWordCollect(item)" />
                  <IconFluentStar16Regular v-else />
                </BaseIcon>
                <BaseIcon :title="$t('collect_to_dict')" @click.stop="openCollectPicker(item, $event)">
                  <IconFluentStarAdd16Regular />
                </BaseIcon>
              </div>
            </div>
          </div>
        </div>

        <div v-else class="rounded-lg border border-solid border-[var(--color-line)] p-4 text-sm bg-[var(--color-second)]/35">
          本轮全部答对！
        </div>

        <div class="flex flex-wrap gap-3 pt-1">
          <BaseButton v-if="wrongItems.length" type="primary" @click="retryWrongWords">
            只重测错词（{{ wrongItems.length }}）
          </BaseButton>
          <BaseButton :type="wrongItems.length ? 'info' : 'primary'" @click="startAnotherRound">换题再测一轮</BaseButton>
          <BaseButton type="info" @click="backToConfig">修改测试范围</BaseButton>
          <BaseButton type="info" @click="backToWords">返回单词页</BaseButton>
        </div>
      </div>
    </div>
  </BasePage>
</template>

<style scoped>
.test-config-panel {
  padding: 1.1rem 1.25rem;
  border-radius: 0.75rem;
  border: 1px solid var(--color-line);
  background: color-mix(in srgb, var(--color-second) 35%, var(--color-card-bg));
}

.option {
  min-height: 76px;
  border-color: var(--color-line);
  background: var(--color-card-bg);
}

.option:hover {
  background: var(--color-second);
  border-color: var(--color-item-border);
}

.option-correct {
  border-color: #2e6f5e;
  background: color-mix(in srgb, #2e6f5e 10%, var(--color-card-bg));
  color: #245a4c;
}

.option-wrong {
  border-color: #b43b3b;
  background: color-mix(in srgb, #b43b3b 10%, var(--color-card-bg));
  color: #962f2f;
}

.summary-correct {
  color: #2e6f5e;
}

.summary-wrong {
  color: #b43b3b;
}

:global(html.dark) .option-correct {
  border-color: #5ca88e;
  background: color-mix(in srgb, #5ca88e 14%, var(--color-card-bg));
  color: #8fd1b9;
}

:global(html.dark) .option-wrong {
  border-color: #d46b6b;
  background: color-mix(in srgb, #d46b6b 14%, var(--color-card-bg));
  color: #eb9a9a;
}

:global(html.dark) .summary-correct {
  color: #8fd1b9;
}

:global(html.dark) .summary-wrong {
  color: #eb9a9a;
}

.ts-kbd {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0.14rem 0.48rem;
  font-size: 0.76rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  line-height: 1.25;
  border-radius: 0.35rem;
  border: 1px solid var(--color-item-border);
  background: var(--color-second);
  color: var(--color-sub-text);
  white-space: nowrap;
}

.test-chip {
  border: 1px solid var(--color-item-border);
  background: var(--color-card-bg);
  color: var(--color-main-text);
  font-size: 0.85rem;
  padding: 0.42rem 0.9rem;
  border-radius: 0.5rem;
  cursor: pointer;
  transition: all 0.2s ease;
}

.test-chip:hover:not(.disabled):not(.active) {
  background: var(--color-second);
}

.test-chip.active {
  border-color: var(--color-link);
  color: var(--color-link);
  background: color-mix(in srgb, var(--color-link) 10%, var(--color-card-bg));
  font-weight: 600;
}

.test-chip.disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.summary-kpi {
  padding: 0.85rem 1rem;
  border-radius: 0.65rem;
  border: 1px solid var(--color-line);
  background: color-mix(in srgb, var(--color-second) 45%, transparent);
}
</style>
