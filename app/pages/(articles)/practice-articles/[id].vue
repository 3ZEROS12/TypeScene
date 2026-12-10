<script setup lang="ts">
import { BaseIcon, Toast, Tooltip } from '@/base'
import ConflictNotice from '@/components/dialog/ConflictNotice.vue'
import ArticleList from '@/components/list/ArticleList.vue'
import Panel from '@/components/Panel.vue'
import PracticeLayout from '@/components/PracticeLayout.vue'
import SettingDialog from '@/components/setting/SettingDialog.vue'
import StageProgress from '@/components/StageProgress.vue'
import { DICT_LIST } from '@/core/config/env.ts'
import { genArticleSectionData, usePlayArticleTextAudio, usePlaySentenceAudio } from '@/core/hooks/article.ts'
import { useArticleOptions } from '@/core/hooks/dict.ts'
import { useOnKeyboardEventListener, useStartKeyboardEventListener } from '@/core/hooks/event.ts'
import { useDisableEventListener } from '@/core/hooks/event'
import useTheme from '@/core/hooks/theme.ts'
import ArticleAudio from '@/components/article/ArticleAudio.vue'
import EditSingleArticleModal from '@/components/article/EditSingleArticleModal.vue'
import TypingArticle from '@/components/article/TypingArticle.vue'
import { useBaseStore } from '@/core/stores/base.ts'
import { usePracticeStore } from '@/core/stores/practice.ts'
import { useRuntimeStore } from '@/core/stores/runtime.ts'
import { useSettingStore } from '@/core/stores/setting.ts'
import { getDefaultArticle, getDefaultDict, getDefaultWord } from '@/core/types/func.ts'
import type { Article, ArticleItem, ArticleWord, Dict, Statistics, Word } from '@/core/types/types.ts'
import {
  _getDictDataByUrl,
  _nextTick,
  cloneDeep,
  ensureCustomDictCopy,
  msToMinute,
  total,
} from '@/core/utils'
import { fetchDictListJson } from '@/core/utils/dictList'
import { getPracticeArticleCacheLocal } from '@/core/utils/cache.ts'
import { usePracticeArticlePersistence } from '@/core/composables/usePracticePersistence'
import { emitter, EventKey, useEvents } from '@/core/utils/eventBus'
import { computed, onMounted, onUnmounted, provide, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { DictType, PracticeArticleWordType, ShortcutKey } from '@/core/types/enum.ts'

const store = useBaseStore()
const runtimeStore = useRuntimeStore()
const settingStore = useSettingStore()
const statStore = usePracticeStore()
const articlePersistence = usePracticeArticlePersistence()
const { toggleTheme } = useTheme()

let articleData = $ref({
  list: [],
  article: getDefaultArticle(),
})
let showEditArticle = $ref(false)
let typingArticleRef = $ref<any>()
let showConflictNotice = $ref(false)
let loading = $ref<boolean>(false)
let allWrongWords = new Set()
let editArticle = $ref<Article>(getDefaultArticle())
let audioRef = $ref<HTMLAudioElement>()
let timer = $ref<ReturnType<typeof setInterval> | number>(0)
let isFocus = true
let isTyped = $ref(false)
//用于解决 手动改文章时改了lastLearnIndex，同时又监听了store.sbook.lastLearnIndex，会冲突
let lock = false
const settingDialogRef = ref<InstanceType<typeof SettingDialog> | null>(null)
const teleportReady = ref(false)
const showAudioBar = ref(false)
const articleProgress = ref({ currentSentence: 0, totalSentences: 0, percent: 0 })

function onArticleProgress(val: { currentSentence: number; totalSentences: number; percent: number }) {
  articleProgress.value = val
}

function onTimerRowClick() {
  if (statStore.timerPaused) {
    statStore.resumeTimer()
  } else {
    statStore.pauseTimer('manual')
  }
}

function write() {
  // console.log('write')
  settingStore.dictation = true
  repeat()
}

//TODO 需要判断是否已忽略
//todo 使用场景是？
function repeat() {
  // console.log('repeat')
  getCurrentPractice()
}

function prev() {
  // console.log('next')
  if (store.sbook.lastLearnIndex === 0) {
    Toast.warning('已经在第一章了~')
  } else {
    store.sbook.lastLearnIndex--
    getCurrentPractice()
  }
}

const toggleShowTranslate = () => (settingStore.translate = !settingStore.translate)
const toggleDictation = () => (settingStore.dictation = !settingStore.dictation)
const togglePanel = () => (settingStore.showPanel = !settingStore.showPanel)
const skip = () => typingArticleRef?.nextSentence()
const collect = () => toggleArticleCollect(articleData.article)
const shortcutKeyEdit = () => edit()

function toggleConciseMode() {
  settingStore.showToolbar = !settingStore.showToolbar
  settingStore.showPanel = settingStore.showToolbar
}

function next() {
  articlePersistence.clear()
  if (store.sbook.lastLearnIndex >= articleData.list.length - 1) {
    store.sbook.complete = true
    store.sbook.lastLearnIndex = 0
    //todo 这里应该弹窗
  } else store.sbook.lastLearnIndex++
  getCurrentPractice()
}

const router = useRouter()
const route = useRoute()

async function init() {
  // console.log('load好了开始加载')
  let dict = getDefaultDict()
  let dictId = route.params.id
  if (dictId) {
    //先在自己的词典列表里面找，如果没有再在资源列表里面找
    dict = store.article.bookList.find(v => v.id == dictId)
    let book_list = await fetchDictListJson(DICT_LIST.ARTICLE.ALL)
    if (!dict) dict = book_list.find(v => v.id === dictId) as Dict
    if (dict && dict.id) {
      //如果是不是自定义词典，就请求数据
      if (!dict.custom) dict = await _getDictDataByUrl(dict, DictType.article)
      if (!dict.articles.length) {
        router.push('/articles')
        return Toast.warning('没有文章可学习！')
      }
      await store.changeBook(dict)
      articleData.list = cloneDeep(store.sbook.articles)
      getCurrentPractice()
      loading = false
    } else {
      router.push('/articles')
    }
  } else {
    router.push('/articles')
  }
}

const initAudio = () => {
  _nextTick(() => {
    if (import.meta.server || !audioRef) return
    audioRef.volume = settingStore.articleSoundVolume / 100
    audioRef.playbackRate = settingStore.articleSoundSpeed
  })
}

const handleVolumeUpdate = (volume: number) => {
  settingStore.articleSoundVolume = volume
}

const handleSpeedUpdate = (speed: number) => {
  settingStore.articleSoundSpeed = speed
}

watch(
  [() => store.load, () => loading],
  ([a, b]) => {
    if (a && b) init()
  },
  { immediate: true }
)

watch(
  () => settingStore.$state,
  n => {
    initAudio()
  },
  { immediate: true, deep: true }
)

//用于远程拉了新数据，被动更新当前文章
watch(
  () => store.sbook.lastLearnIndex,
  n => {
    if (lock) return
    getCurrentPractice()
  }
)

onActivated(() => {
  console.log('onActivated')
})
onMounted(() => {
  teleportReady.value = !!document.getElementById('aside-practice-tools')
  document.removeEventListener('visibilitychange', onvisibilitychange)
  document.addEventListener('visibilitychange', onvisibilitychange)

  console.log('onMounted')
  if (store.sbook?.articles?.length) {
    articleData.list = cloneDeep(store.sbook.articles)
    getCurrentPractice()
  } else {
    loading = true
  }
  if (route.query.guide) {
    showConflictNotice = false
  } else {
    showConflictNotice = true
  }
})

async function unmount() {
  document.removeEventListener('visibilitychange', onvisibilitychange)
  console.log('onUnmounted')
  const cache = await getPracticeArticleCacheLocal()
  //如果有缓存，则更新花费的时间；因为用户不输入不会保存数据
  if (cache) {
    if (runtimeStore.globalLoading) return
    runtimeStore.globalLoading = true
    cache.statStoreData.spend = statStore.spend
    await articlePersistence.save(cache)
    runtimeStore.globalLoading = false
  }
  timer && clearInterval(timer)
}

onUnmounted(unmount)

useStartKeyboardEventListener()
useDisableEventListener(() => loading)

const onvisibilitychange = async () => {
  isFocus = !document.hidden
  if (isFocus) {
    if (runtimeStore.globalLoading) return
    runtimeStore.globalLoading = true
    try {
      const cache = await articlePersistence.fetch()
      if (cache) {
        statStore.$patch(cache.statStoreData)
        typingArticleRef?.applyPracticeCache?.(cache)
      }
    } finally {
      runtimeStore.globalLoading = false
    }
  }
}

function setArticle(val: Article) {
  statStore.wrong = 0
  statStore.total = 0
  statStore.startDate = Date.now()
  statStore.spend = 0
  allWrongWords = new Set()
  articleData.list[store.sbook.lastLearnIndex] = val
  articleData.article = val
  let ignoreSet = [store.allIgnoreWordsSet, store.knownWordsSet][settingStore.ignoreSimpleWord ? 0 : 1]
  articleData.article.sections.map((v, i) => {
    v.map(w => {
      w.words.map(s => {
        if (!ignoreSet.has(s.word.toLowerCase()) && s.type === PracticeArticleWordType.Word) {
          statStore.total++
        }
      })
    })
  })

  statStore.resumeTimer()
  isTyped = false
  clearInterval(timer)
  timer = setInterval(() => {
    if (isFocus && !statStore.timerPaused) {
      statStore.spend += 1000
    }
  }, 1000)

  _nextTick(typingArticleRef?.init)
}

async function complete() {
  clearInterval(timer)
  //todo 有空了改成实时保存
  let data: Partial<Statistics> & { title: string; articleId: number } = {
    articleId: Number(articleData.article.id),
    title: articleData.article.title,
    spend: statStore.spend,
    startDate: statStore.startDate,
    total: statStore.total,
    wrong: statStore.wrong,
  }

  if (store.sbook.lastLearnIndex >= store.sbook.length - 1) {
    store.sdict.complete = true
  }
  store.sbook.statistics.push(data as any)

  //重置
  statStore.wrong = 0
  statStore.startDate = Date.now()
}

function getCurrentPractice() {
  emitter.emit(EventKey.resetWord)
  let currentArticle = articleData.list[store.sbook.lastLearnIndex]
  let article = getDefaultArticle(currentArticle)
  if (article.sections.length) {
    setArticle(article)
  } else {
    genArticleSectionData(article)
    setArticle(article)
  }
}

function saveArticle(val: Article) {
  console.log('saveArticle', val, JSON.stringify(val?.lrcPosition))
  console.log('saveArticle', val.textTranslate)
  showEditArticle = false
  const nextBook = ensureCustomDictCopy(store.sbook)
  const rIndex = nextBook.articles.findIndex(v => v.id === val.id)
  if (rIndex > -1) {
    nextBook.articles[rIndex] = cloneDeep(val)
  }
  if (store.article.studyIndex > -1) {
    store.article.bookList[store.article.studyIndex] = getDefaultDict(nextBook)
  }
  setArticle(val)
}

function edit(val: Article = articleData.article) {
  editArticle = val
  showEditArticle = true
}

function wrong(word: Word) {
  let temp = word.word.toLowerCase()
  //过滤简单词
  if (settingStore.ignoreSimpleWord) {
    if (store.simpleWords.includes(temp)) return
  }
  if (!allWrongWords.has(temp)) {
    allWrongWords.add(temp)
    statStore.wrong++
  }

  if (!store.wrong.words.find((v: Word) => v.word.toLowerCase() === temp)) {
    store.wrong.words.push(getDefaultWord(word))
    store.wrong.length = store.wrong.words.length
  }
}

function nextWord(word: ArticleWord) {
  if (!store.allIgnoreWords.includes(word.word.toLowerCase()) && word.type === PracticeArticleWordType.Word) {
    statStore.inputWordNumber++
  }
}

async function changeArticle(val: ArticleItem) {
  if (lock) return
  lock = true
  await articlePersistence.clear()
  let rIndex = articleData.list.findIndex(v => v.id === val.item.id)
  if (rIndex > -1) {
    store.sbook.lastLearnIndex = rIndex
    getCurrentPractice()
  }
  initAudio()
  lock = false
}

const handlePlayNext = (nextArticle: Article) => {
  let rIndex = articleData.list.findIndex(v => v.id === nextArticle.id)
  if (rIndex > -1) {
    store.sbook.lastLearnIndex = rIndex
    getCurrentPractice()
  }
}

const { isArticleCollect, toggleArticleCollect } = useArticleOptions()

function play() {
  typingArticleRef?.play()
}

function show() {
  typingArticleRef?.showSentence()
}

function onKeyUp() {
  typingArticleRef?.hideSentence()
}

async function onKeyDown(e: KeyboardEvent) {}

useOnKeyboardEventListener(onKeyDown, onKeyUp)

useEvents([
  [EventKey.write, write],
  [EventKey.repeatStudy, repeat],
  [EventKey.continueStudy, next],

  [ShortcutKey.PreviousChapter, prev],
  [ShortcutKey.RepeatChapter, repeat],
  [ShortcutKey.DictationChapter, write],
  [ShortcutKey.ToggleShowTranslate, toggleShowTranslate],
  [ShortcutKey.ToggleDictation, toggleDictation],
  [ShortcutKey.ToggleTheme, toggleTheme],
  [ShortcutKey.ToggleConciseMode, toggleConciseMode],
  [ShortcutKey.ToggleToolbar, () => (settingStore.showToolbar = !settingStore.showToolbar)],
  [ShortcutKey.TogglePanel, togglePanel],
  [ShortcutKey.NextChapter, next],
  [ShortcutKey.PlayWordPronunciation, play],
  [ShortcutKey.ShowWord, show],
  [ShortcutKey.Next, skip],
  [ShortcutKey.ToggleCollect, collect],
  [ShortcutKey.EditArticle, shortcutKeyEdit],
])

const { playSentenceAudio } = usePlaySentenceAudio()
const { playArticleTextAudio } = usePlayArticleTextAudio()

function play2(e) {
  _nextTick(() => {
    if (settingStore.articleSound || e.handle) {
      playSentenceAudio(e.sentence, audioRef)
    }
  })
}

function playArticleHeadAudio(e) {
  _nextTick(() => {
    playArticleTextAudio(e, audioRef)
  })
}

const currentPractice = computed(() => {
  if (store.sbook.statistics?.length) {
    return store.sbook.statistics.filter((v: any) => v.title === articleData.article.title)
  }
  return []
})

const hasArticleAudio = computed(() => Boolean(articleData.article?.audioSrc || articleData.article?.audioFileId))

const articleStages = computed(() => [
  {
    name: '文章进度',
    active: true,
    percentage: articleProgress.value.percent,
    ratio: 100,
  },
])

const progressTooltip = computed(() => {
  return `第 ${articleProgress.value.currentSentence}/${articleProgress.value.totalSentences} 句 · 词数 ${statStore.total} · 累计 ${currentPractice.value.length} 次 (${msToMinute(total(currentPractice.value, 'spend'))})`
})

provide('currentPractice', currentPractice)
</script>
<template>
  <PracticeLayout v-loading="loading" panelLeft="var(--article-panel-margin-left)">
    <template v-slot:practice>
      <TypingArticle
        ref="typingArticleRef"
        @wrong="wrong"
        @next="next"
        @nextWord="nextWord"
        @play="play2"
        @play-article-text-audio="playArticleHeadAudio"
        @replay="setArticle(articleData.article)"
        @complete="complete"
        @progress="onArticleProgress"
        :article="articleData.article"
      />
    </template>
    <template v-slot:panel>
      <Panel :style="{ width: 'var(--article-panel-width)' }">
        <template v-slot:title>
          <span>{{ store.sbook.name }} ({{ store.sbook.lastLearnIndex + 1 }} / {{ articleData.list.length }})</span>
        </template>
        <div class="panel-page-item pl-4">
          <ArticleList
            :isActive="settingStore.showPanel"
            :static="false"
            :show-translate="settingStore.translate"
            @click="changeArticle"
            :active-id="articleData.article.id ?? ''"
            :list="articleData.list"
          >
          </ArticleList>
        </div>
      </Panel>
    </template>
    <template v-slot:footer>
      <div class="footer">
        <SettingDialog ref="settingDialogRef" type="article" hide-trigger />

        <!-- 桌面端：功能键收入左侧导航栏「设置」上方 -->
        <Teleport v-if="teleportReady" to="#aside-practice-tools">
          <div
            class="aside-tool-row"
            :class="{ 'is-active': settingStore.showPanel }"
            :title="`文章目录(${settingStore.shortcutKeyMap[ShortcutKey.TogglePanel]})`"
            @mousedown.prevent
            @click="settingStore.showPanel = !settingStore.showPanel"
          >
            <IconFluentTextListAbcUppercaseLtr20Regular />
            <span>目录</span>
          </div>

          <div
            class="aside-tool-row"
            :class="{ 'is-active': settingStore.dictation }"
            :title="`开关默写模式(${settingStore.shortcutKeyMap[ShortcutKey.ToggleDictation]})`"
            @mousedown.prevent
            @click="settingStore.dictation = !settingStore.dictation"
          >
            <IconFluentEyeOff16Regular v-if="settingStore.dictation" />
            <IconFluentEye16Regular v-else />
            <span>默写</span>
          </div>

          <div
            class="aside-tool-row"
            :class="{ 'is-active': settingStore.translate }"
            :title="`开关释义显示(${settingStore.shortcutKeyMap[ShortcutKey.ToggleShowTranslate]})`"
            @mousedown.prevent
            @click="settingStore.translate = !settingStore.translate"
          >
            <IconPhTranslate v-if="settingStore.translate" />
            <IconFluentTranslateOff16Regular v-else />
            <span>译文</span>
          </div>

          <div
            class="aside-tool-row"
            :title="`下一句(${settingStore.shortcutKeyMap[ShortcutKey.Next]})`"
            @mousedown.prevent
            @click="skip"
          >
            <IconFluentArrowBounce20Regular class="transform-rotate-180" />
            <span>下句</span>
          </div>

          <div
            class="aside-tool-row"
            :title="`播放当前句子(${settingStore.shortcutKeyMap[ShortcutKey.PlayWordPronunciation]})`"
            @mousedown.prevent
            @click="play"
          >
            <IconFluentReplay20Regular />
            <span>重播</span>
          </div>

          <div
            v-if="hasArticleAudio"
            class="aside-tool-row"
            :class="{ 'is-active': showAudioBar }"
            title="展开或收起原声音频条"
            @mousedown.prevent
            @click="showAudioBar = !showAudioBar"
          >
            <IconClarityVolumeUpLine />
            <span>音频</span>
          </div>

          <div
            v-else
            class="aside-tool-row"
            title="音效设置"
            @mousedown.prevent
            @click="settingDialogRef?.openSoundTab()"
          >
            <IconClarityVolumeUpLine />
            <span>音效</span>
          </div>

          <div
            class="aside-tool-row"
            :title="$t('article_settings')"
            @mousedown.prevent
            @click="settingDialogRef?.open(2)"
          >
            <IconFluentOptions20Regular />
            <span>练习设置</span>
          </div>
        </Teleport>

        <!-- 按需展开的原声音频条（始终挂载以维持句间音频播放引用） -->
        <div v-show="hasArticleAudio && showAudioBar" class="article-audio-pill">
          <div class="flex-1 min-w-0">
            <ArticleAudio
              ref="audioRef"
              :article="articleData.article"
              @update-speed="handleSpeedUpdate"
              @update-volume="handleVolumeUpdate"
            />
          </div>
          <BaseIcon title="收起音频条" @click="showAudioBar = false">
            <IconFluentDismiss20Regular />
          </BaseIcon>
        </div>

        <!-- 桌面端：右侧边竖排进度条 -->
        <div class="right-progress-rail" :class="{ 'is-hidden': !settingStore.showToolbar }">
          <Tooltip :title="progressTooltip">
            <div class="rail-stat">
              <div class="rail-count">{{ articleProgress.currentSentence }}/{{ articleProgress.totalSentences }}</div>
              <div v-if="statStore.wrong > 0" class="rail-wrong">{{ statStore.wrong }}</div>
            </div>
          </Tooltip>

          <div class="rail-bar-wrap">
            <StageProgress :stages="articleStages" vertical />
          </div>

          <Tooltip title="点击可暂停或恢复学习计时">
            <div class="rail-timer" @mousedown.prevent @click="onTimerRowClick">
              <IconFluentPause20Regular v-if="statStore.timerPaused" width="14" height="14" />
              <span v-else>{{ Math.floor(statStore.spend / 1000 / 60) }}m</span>
            </div>
          </Tooltip>
        </div>

        <!-- 移动端（<= 768px）：左侧边栏隐藏时保留底部精简条 -->
        <div class="mobile-footer-bar">
          <div class="mobile-progress">
            <StageProgress :stages="articleStages" />
          </div>
          <div class="mobile-actions">
            <span class="mobile-count">{{ articleProgress.currentSentence }}/{{ articleProgress.totalSentences }}</span>
            <BaseIcon :title="$t('article_settings')" @click="settingDialogRef?.open(2)">
              <IconFluentOptions20Regular />
            </BaseIcon>
            <BaseIcon v-if="hasArticleAudio" title="原声音频" @click="showAudioBar = !showAudioBar">
              <IconClarityVolumeUpLine />
            </BaseIcon>
            <BaseIcon :title="`下一句`" @click="skip">
              <IconFluentArrowBounce20Regular class="transform-rotate-180" />
            </BaseIcon>
            <BaseIcon :title="`重播本句`" @click="play">
              <IconFluentReplay20Regular />
            </BaseIcon>
            <BaseIcon :title="`默写模式`" @click="settingStore.dictation = !settingStore.dictation">
              <IconFluentEyeOff16Regular v-if="settingStore.dictation" />
              <IconFluentEye16Regular v-else />
            </BaseIcon>
            <BaseIcon :title="`译文显示`" @click="settingStore.translate = !settingStore.translate">
              <IconPhTranslate v-if="settingStore.translate" />
              <IconFluentTranslateOff16Regular v-else />
            </BaseIcon>
            <BaseIcon :title="`文章目录`" @click="settingStore.showPanel = !settingStore.showPanel">
              <IconFluentTextListAbcUppercaseLtr20Regular />
            </BaseIcon>
          </div>
        </div>
      </div>
    </template>
  </PracticeLayout>

  <EditSingleArticleModal v-model="showEditArticle" :article="editArticle" @save="saveArticle" />

  <ConflictNotice v-if="showConflictNotice" />
</template>

<style scoped lang="scss">
.footer {
  position: relative;
  z-index: 20;
}

@media (min-width: 769px) {
  .footer {
    width: 0;
    height: 0;
    pointer-events: none;
  }

  .mobile-footer-bar {
    display: none;
  }
}

.aside-tool-row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.36rem 0.5rem;
  margin: 0.14rem 0;
  border-radius: 0.375rem;
  cursor: pointer;
  color: var(--color-main-text);
  transition:
    background-color 0.2s ease,
    color 0.2s ease;
  user-select: none;

  svg {
    flex-shrink: 0;
    font-size: 1.125rem;
  }

  span {
    flex-shrink: 0;
    white-space: nowrap;
    transition: opacity 0.2s ease;
  }

  &:hover {
    background: var(--color-fourth);
  }

  &.is-active {
    background: var(--color-fourth);
    color: var(--color-link);
  }
}

.article-audio-pill {
  position: fixed;
  bottom: 1.25rem;
  left: calc(50% + var(--aside-width) / 2);
  transform: translateX(-50%);
  width: min(460px, calc(100vw - var(--aside-width) - 4rem));
  pointer-events: auto;
  background: var(--color-second);
  border: 1px solid var(--color-line);
  border-radius: 0.75rem;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
  padding: 0.45rem 0.65rem;
  display: flex;
  align-items: center;
  gap: 0.45rem;
  z-index: 30;
}

.right-progress-rail {
  position: fixed;
  right: 0.85rem;
  top: 50%;
  transform: translateY(-50%);
  z-index: 20;
  pointer-events: auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.55rem;
  user-select: none;
  transition:
    opacity 0.25s ease,
    transform 0.25s ease;

  &.is-hidden {
    opacity: 0;
    pointer-events: none;
    transform: translate(120%, -50%);
  }
}

.rail-stat {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.12rem;
  line-height: 1.2;
}

.rail-count {
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
  color: var(--color-font-2);
  opacity: 0.78;
}

.rail-wrong {
  font-size: 0.68rem;
  font-variant-numeric: tabular-nums;
  color: #ef4444;
  font-weight: 600;
}

.rail-bar-wrap {
  height: clamp(150px, 32vh, 250px);
  width: 6px;
  display: flex;
  justify-content: center;
}

.rail-timer {
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
  color: var(--color-font-2);
  opacity: 0.75;
  cursor: pointer;
  padding: 0.15rem 0.25rem;
  border-radius: 0.25rem;
  display: flex;
  align-items: center;
  justify-content: center;

  &:hover {
    opacity: 1;
    background: var(--color-third);
  }
}

@media (max-width: 768px) {
  .right-progress-rail {
    display: none;
  }

  .practice-article {
    padding-top: 3rem;
  }

  .typing-article {
    header {
      position: fixed;
      top: 4.5rem;
      left: 0;
      right: 0;
      z-index: 100;
      background: var(--bg-color);
      padding: 0.5rem 1rem;
      box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
      margin-bottom: 0;

      .title {
        font-size: 1rem;
        line-height: 1.4;
        word-break: break-word;

        .font-family {
          font-size: 0.9rem;
        }
      }

      .titleTranslate {
        font-size: 0.8rem;
        margin-top: 0.2rem;
        opacity: 0.8;
      }
    }

    .article-content {
      margin-top: 2rem;
    }
  }

  .footer {
    width: 100%;
    pointer-events: auto;
  }

  .article-audio-pill {
    left: 0.75rem;
    right: 0.75rem;
    width: auto;
    transform: none;
    bottom: 5rem;
  }

  .mobile-footer-bar {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    width: 100%;
    box-sizing: border-box;
    padding: 0.4rem 0.65rem calc(0.45rem + env(safe-area-inset-bottom, 0px));
    border-radius: 0.5rem;
    background: var(--color-second);
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.08);
    margin-bottom: 0.35rem;
  }

  .mobile-progress {
    width: 100%;
  }

  .mobile-actions {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.25rem;
  }

  .mobile-count {
    font-size: 0.75rem;
    font-variant-numeric: tabular-nums;
    color: var(--color-font-2);
    margin-right: auto;
  }
}

@media (prefers-reduced-motion: reduce) {
  .right-progress-rail,
  .aside-tool-row {
    transition-duration: 0.01ms;
  }
}
</style>
