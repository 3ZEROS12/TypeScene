<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { BaseButton, BasePage, Progress, Toast, VolumeIcon } from '@/base'
import ClickableEnglishText from '@/components/word/ClickableEnglishText.vue'
import ScenePhraseDrill from '@/components/scenes/ScenePhraseDrill.vue'
import { APP_NAME } from '@/core/config/env.ts'
import { useTTsPlayAudio } from '@/core/hooks/sound.ts'
import { useSettingStore } from '@/core/stores/setting.ts'
import {
  type CampusScene,
  type NotebookEntry,
  type SceneCategory,
  type SceneProgressMap,
  type SceneTone,
  getValidUnlockedEndingIds,
  launchEmotionDictPractice,
  loadCampusScenes,
  loadSceneNotebook,
  loadSceneProgress,
  normalizeLegacyTone,
  removeNotebookEntry,
  seedStarterNotebook,
  toggleSavePhrase,
} from '@/core/utils/scenes.ts'

type NotebookFilter = 'all' | 'starred' | SceneTone
type SceneCategoryFilter = 'all' | SceneCategory

useSeoMeta({
  title: `情景实战｜${APP_NAME}`,
  description: '在校园真实分支里敲出地道英文，避开中式直译并沉淀随身素材本。',
})

const router = useRouter()
const settingStore = useSettingStore()
const ttsPlay = useTTsPlayAudio()

const scenes = ref<CampusScene[]>([])
const progressMap = ref<SceneProgressMap>({})
const notebook = ref<NotebookEntry[]>([])
const sceneCategoryFilter = ref<SceneCategoryFilter>('all')
const notebookFilter = ref<NotebookFilter>('all')
const loading = ref(true)
const launchingDict = ref(false)
const showDrill = ref(false)

onMounted(async () => {
  progressMap.value = loadSceneProgress()
  notebook.value = loadSceneNotebook()
  try {
    scenes.value = await loadCampusScenes()
  } catch (err) {
    console.error('[scenes] 加载校园情景失败', err)
    Toast.error('校园情景加载失败，请刷新重试')
  } finally {
    loading.value = false
  }
})

const totalEndings = computed(() => scenes.value.reduce((acc, s) => acc + s.endingsCount, 0))
const unlockedEndings = computed(() =>
  scenes.value.reduce(
    (acc, s) => acc + Math.min(s.endingsCount, getValidUnlockedEndingIds(s, progressMap.value).length),
    0
  )
)
const unlockedPercent = computed(() =>
  totalEndings.value ? Math.round((unlockedEndings.value / totalEndings.value) * 100) : 0
)

const categoryTabs = computed<{ key: SceneCategoryFilter; label: string; count: number }[]>(() => {
  const counts: Record<SceneCategory, number> = {
    campus: 0,
    'study-work': 0,
    'daily-life': 0,
  }
  for (const s of scenes.value) {
    if (s.category in counts) counts[s.category] += 1
  }
  return [
    { key: 'all', label: '全部', count: scenes.value.length },
    { key: 'campus', label: '校园日常', count: counts.campus },
    { key: 'study-work', label: '学业职场', count: counts['study-work'] },
    { key: 'daily-life', label: '生活消费', count: counts['daily-life'] },
  ]
})

const filteredScenes = computed(() => {
  if (sceneCategoryFilter.value === 'all') return scenes.value
  return scenes.value.filter(s => s.category === sceneCategoryFilter.value)
})

const recommendedScene = computed(() => {
  const uncollected = scenes.value.find(
    s => getValidUnlockedEndingIds(s, progressMap.value).length < s.endingsCount
  )
  return uncollected ?? scenes.value[0] ?? null
})

const visibleNotebook = computed(() => {
  if (settingStore.sceneAllowProfane) return notebook.value
  return notebook.value.filter(item => normalizeLegacyTone(item.tone, item.registerTag, item.expr) !== 'profane')
})

const starredCount = computed(() => visibleNotebook.value.filter(item => item.savedByUser).length)

const filteredNotebook = computed(() => {
  if (notebookFilter.value === 'all') return visibleNotebook.value
  if (notebookFilter.value === 'starred') return visibleNotebook.value.filter(item => item.savedByUser)
  return visibleNotebook.value.filter(item => item.tone === notebookFilter.value)
})

const drillSourceEntries = computed(() =>
  filteredNotebook.value.length ? filteredNotebook.value : visibleNotebook.value
)

const filterTabs = computed<{ key: NotebookFilter; label: string }[]>(() => {
  const tabs: { key: NotebookFilter; label: string }[] = [
    { key: 'all', label: '全部' },
    { key: 'starred', label: starredCount.value > 0 ? `收藏 ${starredCount.value}` : '收藏' },
    { key: 'calm', label: '冷静克制' },
    { key: 'sarcastic', label: '阴阳反讽' },
    { key: 'firm', label: '硬气轻躁' },
  ]
  if (settingStore.sceneAllowProfane) {
    tabs.push({ key: 'profane', label: '暴躁粗口' })
  }
  return tabs
})

watch(
  () => settingStore.sceneAllowProfane,
  allow => {
    if (!allow && notebookFilter.value === 'profane') {
      notebookFilter.value = 'all'
    }
  }
)

function openScene(id: string) {
  router.push(`/practice-scene/${id}`)
}

function startRecommendedScene() {
  if (!recommendedScene.value) return
  openScene(recommendedScene.value.id)
}

async function startEmotionDict() {
  if (launchingDict.value) return
  launchingDict.value = true
  try {
    await launchEmotionDictPractice(router)
  } catch (err) {
    console.error('[scenes] 打开情绪词典失败', err)
    Toast.error('打开情绪词典失败，请稍后重试')
  } finally {
    launchingDict.value = false
  }
}

function speakText(text: string) {
  ttsPlay(text, {
    volume: settingStore.sentenceSoundVolume / 100,
    rate: settingStore.sentenceSoundSpeed,
  })
}

function handleSeedStarter() {
  if (!scenes.value.length) return
  notebook.value = seedStarterNotebook(scenes.value)
  notebookFilter.value = 'all'
  Toast.success(`已导入 ${notebook.value.length} 条示例`)
}

function handleToggleStar(item: NotebookEntry) {
  const res = toggleSavePhrase({
    expr: item.expr,
    chinglish: item.chinglish,
    note: item.note,
    transfer: item.transfer,
    sentence: item.sentence,
    sentenceCn: item.sentenceCn,
    tone: item.tone,
    toneLabel: item.toneLabel,
    registerTag: item.registerTag,
    sceneId: item.sceneId,
    sceneTitle: item.sceneTitle,
  })
  notebook.value = res.list
}

function handleRemoveEntry(id: string) {
  notebook.value = removeNotebookEntry(id)
}

function handleDrillPracticed(updatedList: NotebookEntry[]) {
  notebook.value = updatedList
}
</script>

<template>
  <BasePage>
    <div class="scenes-hub" v-loading="loading">
      <!-- 顶部入口卡片：情景实战 + 情绪词典 -->
      <div class="card hero-card">
        <div class="hero-main">
          <div>
            <h1 class="hero-title">情景实战</h1>
            <p class="hero-subtitle">在校园真实分支里敲出地道英文，避开中式直译并沉淀随身素材本。</p>
          </div>
          <div class="hero-progress-wrap">
            <Progress size="large" :percentage="unlockedPercent" color="var(--btn-primary)" :show-text="false" />
            <div class="hero-progress-meta">
              <span>已解锁结局 {{ unlockedEndings }}/{{ totalEndings }} · 素材本 {{ notebook.length }} 条</span>
            </div>
          </div>
        </div>

        <div class="hero-actions">
          <BaseButton size="large" :disabled="!recommendedScene" @click="startRecommendedScene">
            开始实战{{ recommendedScene ? ` · ${recommendedScene.title}` : '' }}
          </BaseButton>
          <BaseButton size="large" type="info" :loading="launchingDict" @click="startEmotionDict">
            情绪词典 · 200词
          </BaseButton>
        </div>
      </div>

      <!-- 10 幕真实情景列表 -->
      <div class="card">
        <div class="section-header">
          <div class="section-title">
            情景列表 <span class="title-count">{{ filteredScenes.length }}/{{ scenes.length }}</span>
          </div>
          <div class="category-filters">
            <button
              v-for="tab in categoryTabs"
              :key="tab.key"
              type="button"
              class="filter-pill"
              :class="{ active: sceneCategoryFilter === tab.key }"
              @click="sceneCategoryFilter = tab.key"
            >
              {{ tab.label }} {{ tab.count }}
            </button>
          </div>
        </div>

        <div class="scene-grid">
          <div
            v-for="scene in filteredScenes"
            :key="scene.id"
            class="scene-item"
            @click="openScene(scene.id)"
          >
            <div class="scene-item-top">
              <span class="scene-location">{{ scene.location }}</span>
              <span class="scene-count">{{ getValidUnlockedEndingIds(scene, progressMap).length }}/{{ scene.endingsCount }} 结局</span>
            </div>
            <div class="scene-item-title">{{ scene.title }}</div>
            <p class="scene-item-hook">{{ scene.hook }}</p>
            <div class="scene-item-foot">
              <span>
                {{ scene.minTurns === scene.maxTurns ? `${scene.minTurns} 轮` : `${scene.minTurns}~${scene.maxTurns} 轮` }} · {{ scene.categoryLabel }}
              </span>
              <div class="scene-foot-tags">
                <span v-if="scene.isCustom" class="scene-custom-tag">{{ scene.author ? `自建 · ${scene.author}` : '自建' }}</span>
                <span v-if="scene.hasNoGoodEnding" class="scene-nowin-tag">无完美解</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 我的素材本 + 盲打速刷 -->
      <div id="notebook" class="card">
        <div class="notebook-header">
          <div class="section-title">
            素材本 <span class="title-count">{{ notebook.length }}</span>
          </div>

          <BaseButton :disabled="!notebook.length" @click="showDrill = true">
            盲打速刷
          </BaseButton>
        </div>

        <div v-if="notebook.length" class="notebook-filters">
          <button
            v-for="tab in filterTabs"
            :key="tab.key"
            type="button"
            class="filter-pill"
            :class="{ active: notebookFilter === tab.key }"
            @click="notebookFilter = tab.key"
          >
            {{ tab.label }}
          </button>
        </div>

        <div v-if="!notebook.length" class="notebook-empty">
          <p class="empty-text">完成情景对话会自动收录地道表达，也可先导入示例直接体验盲打速刷。</p>
          <div class="empty-actions">
            <BaseButton @click="handleSeedStarter">导入示例素材</BaseButton>
            <BaseButton type="info" :disabled="!recommendedScene" @click="startRecommendedScene">
              进入场景
            </BaseButton>
          </div>
        </div>

        <div v-else-if="!filteredNotebook.length" class="notebook-empty">
          <p class="empty-text">当前分类下暂无表达。</p>
        </div>

        <div v-else class="notebook-list">
          <div v-for="item in filteredNotebook" :key="item.id" class="phrase-row">
            <div class="phrase-head">
              <div class="phrase-contrast">
                <span v-if="item.chinglish" class="contrast-bad en">
                  <IconFluentDismiss16Regular class="contrast-ico" />
                  <span class="strike-text">{{ item.chinglish }}</span>
                </span>
                <span v-if="item.chinglish" class="contrast-arrow">→</span>
                <span class="contrast-good en">
                  <IconFluentCheckmark16Regular class="contrast-ico" />
                  <ClickableEnglishText :text="item.expr" :dictation="false" word="" />
                </span>
              </div>
              <div class="phrase-tools">
                <VolumeIcon :simple="false" title="朗读" @click.stop="speakText(item.expr)" />
                <button
                  type="button"
                  class="icon-action-btn star-btn"
                  :class="{ active: item.savedByUser }"
                  title="收藏"
                  @click="handleToggleStar(item)"
                >
                  <IconFluentStar16Filled v-if="item.savedByUser" />
                  <IconFluentStar16Regular v-else />
                </button>
                <button
                  type="button"
                  class="icon-action-btn remove"
                  title="移除"
                  @click="handleRemoveEntry(item.id)"
                >
                  <IconFluentDismiss16Regular />
                </button>
              </div>
            </div>

            <span class="phrase-note">{{ item.note }}</span>

          <div v-if="item.pattern" class="phrase-formula-box">
            <div class="formula-head">
              <span class="formula-tag">公式</span>
              <code class="formula-code en">{{ item.pattern }}</code>
            </div>
            <div v-if="item.patternMeaning" class="formula-meaning">{{ item.patternMeaning }}</div>
            <div v-if="item.swaps?.length" class="formula-swaps">
              <span class="swap-tag">套用</span>
              <div class="swap-list">
                <div v-for="(sw, sIdx) in item.swaps" :key="sIdx" class="swap-item">
                  <ClickableEnglishText :text="sw.en" :dictation="false" word="" class="swap-en en" />
                  <span class="swap-cn">{{ sw.cn }}</span>
                </div>
              </div>
            </div>
          </div>

          <div class="phrase-meta-line">
              <span v-if="item.transfer" class="phrase-transfer">
                <span class="transfer-tag">举一反三</span>{{ item.transfer }}
              </span>
              <span class="phrase-meta-right">
                <span class="tone-text" :class="`tone-${item.tone}`">
                  <span class="tone-dot"></span>
                  <span>{{ item.toneLabel }}</span>
                </span>
                <span>· {{ item.sceneTitle }} · 练 {{ item.practicedCount }} 次</span>
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <ScenePhraseDrill
      v-model="showDrill"
      :entries="drillSourceEntries"
      @practiced="handleDrillPracticed"
    />
  </BasePage>
</template>

<style scoped lang="scss">
.scenes-hub {
  --scene-bad: #b84a4a;
  --scene-good: #1d6f42;
  --scene-calm: #0f766e;
  --scene-sarcastic: #b45309;
  --scene-firm: #c2410c;
  --scene-profane: #991b1b;
  --scene-star: #d97706;
  --scene-transfer: #3b6ea5;

  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding-bottom: 2rem;
}

:global(html.dark) .scenes-hub {
  --scene-bad: #e07a7a;
  --scene-good: #52b788;
  --scene-calm: #5eead4;
  --scene-sarcastic: #f59e0b;
  --scene-firm: #fb923c;
  --scene-profane: #f87171;
  --scene-star: #fbbf24;
  --scene-transfer: #7aa7d9;
}

.hero-card {
  display: flex;
  flex-direction: column;
  gap: 1rem;

  @media (min-width: 900px) {
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
  }
}

.hero-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.7rem;
}

.hero-title {
  margin: 0;
  font-size: 1.25rem;
  font-weight: 700;
  color: var(--color-main-text);
}

.hero-subtitle {
  margin: 0.25rem 0 0;
  font-size: 0.86rem;
  line-height: 1.5;
  color: var(--color-font-2);
}

.hero-progress-wrap {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  max-width: 28rem;
}

.hero-progress-meta {
  font-size: 0.8rem;
  color: var(--color-sub-text);
}

.hero-actions {
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
  flex-shrink: 0;

  @media (min-width: 900px) {
    min-width: 15.5rem;
  }

  :deep(.base-button) {
    margin-left: 0;
  }
}

.section-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.6rem 1rem;
  margin-bottom: 0.85rem;
}

.category-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.section-title {
  font-size: 1.1rem;
  font-weight: 700;
  color: var(--color-main-text);
  display: inline-flex;
  align-items: baseline;
  gap: 0.4rem;
}

.title-count {
  font-size: 0.82rem;
  font-weight: 500;
  color: var(--color-sub-text);
}

.scene-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(18rem, 1fr));
  gap: 0.8rem;
}

.scene-item {
  border: 1px solid var(--color-item-border);
  background: var(--color-second);
  border-radius: 0.65rem;
  padding: 0.9rem 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  cursor: pointer;
  transition: border-color 0.18s ease;

  &:hover {
    border-color: var(--color-main-text);
  }
}

.scene-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  font-size: 0.75rem;
  color: var(--color-sub-text);
}

.scene-location {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.scene-count {
  flex-shrink: 0;
}

.scene-item-title {
  font-size: 1.02rem;
  font-weight: 700;
  color: var(--color-main-text);
}

.scene-item-hook {
  margin: 0;
  font-size: 0.84rem;
  line-height: 1.5;
  color: var(--color-font-2);
}

.scene-item-foot {
  margin-top: auto;
  padding-top: 0.35rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  font-size: 0.74rem;
  color: var(--color-sub-text);
}

.scene-foot-tags {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  flex-shrink: 0;
}

.scene-custom-tag {
  font-size: 0.7rem;
  font-weight: 600;
  padding: 0.05rem 0.36rem;
  border-radius: 0.28rem;
  border: 1px solid color-mix(in srgb, var(--color-select-bg) 32%, transparent);
  background: color-mix(in srgb, var(--color-select-bg) 10%, transparent);
  color: var(--color-select-bg);
}

.scene-nowin-tag {
  color: var(--scene-firm);
  font-weight: 600;
}

.notebook-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem 1rem;
  margin-bottom: 0.75rem;

  :deep(.base-button) {
    margin-left: 0;
  }
}

.notebook-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  margin-bottom: 0.75rem;
}

.filter-pill {
  border: 1px solid var(--color-item-border);
  background: transparent;
  color: var(--color-sub-text);
  padding: 0.2rem 0.68rem;
  border-radius: 999px;
  font-size: 0.78rem;
  cursor: pointer;
  transition:
    color 0.15s ease,
    border-color 0.15s ease,
    background-color 0.15s ease;

  &:hover {
    color: var(--color-main-text);
  }

  &.active {
    border-color: var(--color-main-text);
    color: var(--color-main-text);
    background: var(--color-third);
    font-weight: 600;
  }
}

.notebook-empty {
  padding: 0.9rem 1rem;
  border-radius: 0.55rem;
  border: 1px dashed var(--color-item-border);
  background: var(--color-second);
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
}

.empty-text {
  margin: 0;
  font-size: 0.85rem;
  color: var(--color-font-2);
  line-height: 1.5;
}

.empty-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;

  :deep(.base-button) {
    margin-left: 0;
  }
}

.notebook-list {
  display: flex;
  flex-direction: column;
}

.phrase-row {
  padding: 0.75rem 0;
  border-top: 1px solid var(--color-line);
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.phrase-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.6rem;
}

.phrase-contrast {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.25rem 0.48rem;
}

.contrast-ico {
  flex-shrink: 0;
  width: 0.85em;
  height: 0.85em;
}

.contrast-bad {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  font-size: 0.82rem;
  color: var(--scene-bad);

  .strike-text {
    text-decoration: line-through;
  }
}

.contrast-arrow {
  font-size: 0.78rem;
  color: var(--color-sub-text);
}

.contrast-good {
  display: inline-flex;
  align-items: center;
  gap: 0.22rem;
  font-size: 0.96rem;
  font-weight: 700;
  color: var(--scene-good);
}

.phrase-tools {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  flex-shrink: 0;
}

.icon-action-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.65rem;
  height: 1.65rem;
  padding: 0;
  border: none;
  border-radius: 0.35rem;
  background: transparent;
  color: var(--color-sub-text);
  cursor: pointer;
  transition:
    color 0.15s ease,
    background-color 0.15s ease;

  &:hover {
    color: var(--color-main-text);
    background: var(--color-third);
  }

  &.star-btn.active {
    color: var(--scene-star);
  }
}

.phrase-note {
  font-size: 0.82rem;
  color: var(--color-font-2);
  line-height: 1.48;
}

.phrase-formula-box {
  margin-top: 0.2rem;
  padding: 0.45rem 0.65rem;
  border-radius: 0.45rem;
  background: var(--color-second);
  border: 1px dashed var(--color-line);
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  font-size: 0.77rem;
}

.formula-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.38rem;
}

.formula-tag,
.swap-tag {
  flex-shrink: 0;
  font-size: 0.68rem;
  font-weight: 700;
  padding: 0.04rem 0.34rem;
  border-radius: 0.25rem;
  background: color-mix(in srgb, var(--color-select-bg) 14%, transparent);
  color: var(--color-select-bg);
}

.formula-code {
  font-family: var(--word-font-family);
  font-size: 0.82rem;
  font-weight: 700;
  color: var(--color-main-text);
}

.formula-meaning {
  color: var(--color-font-2);
  line-height: 1.45;
}

.formula-swaps {
  display: flex;
  align-items: flex-start;
  gap: 0.4rem;
  margin-top: 0.1rem;
}

.swap-list {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}

.swap-item {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.15rem 0.5rem;
}

.swap-en {
  font-weight: 600;
  color: var(--color-main-text);
}

.swap-cn {
  color: var(--color-sub-text);
}

.phrase-meta-line {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.25rem 0.75rem;
  font-size: 0.76rem;
  color: var(--color-sub-text);
  line-height: 1.45;
}

.phrase-transfer {
  flex: 1;
  min-width: 0;
  color: var(--color-font-2);
}

.transfer-tag {
  font-size: 0.74rem;
  font-weight: 600;
  color: var(--scene-transfer);
  margin-right: 0.38rem;
}

.phrase-meta-right {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
  flex-shrink: 0;
}

.tone-text {
  display: inline-flex;
  align-items: center;
  gap: 0.26rem;
  font-weight: 600;

  &.tone-calm {
    color: var(--scene-calm);

    .tone-dot {
      background: var(--scene-calm);
    }
  }

  &.tone-sarcastic {
    color: var(--scene-sarcastic);

    .tone-dot {
      background: var(--scene-sarcastic);
    }
  }

  &.tone-firm {
    color: var(--scene-firm);

    .tone-dot {
      background: var(--scene-firm);
    }
  }

  &.tone-profane {
    color: var(--scene-profane);

    .tone-dot {
      background: var(--scene-profane);
    }
  }
}

.tone-dot {
  width: 6px;
  height: 6px;
  border-radius: 999px;
  flex-shrink: 0;
}
</style>
