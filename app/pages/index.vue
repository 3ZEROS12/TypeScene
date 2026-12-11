<script setup lang="ts">
import { onBeforeMount, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { APP_NAME, UPSTREAM_GITHUB } from '@/core/config/env.ts'
import { withAppBaseURL } from '@/core/utils/base-url.ts'
import { useInit } from '@/core/composables/useInit.ts'
import useTheme, { normalizeTheme, setTheme, THEME_OPTIONS, THEME_STORAGE_KEY, type ThemePreference } from '@/core/hooks/theme.ts'
import { ROSE_BLOOM_STAGES, getRoseStageByIndex } from '@/core/utils/roseBloom.ts'
import { useSettingStore } from '@/core/stores/setting.ts'

definePageMeta({ layout: 'empty' })

useSeoMeta({
  title: `${APP_NAME} — 纸墨护眼英语学习工具`,
  description: 'TypeWords 深度重构版：免配置解压即用 · 重写 FSRS-6 记忆曲线（Anki/墨墨同款算法）与持久真乱序 · 真实场景口语盲打、词根拆解与长文行间生词提示。',
  ogTitle: `${APP_NAME} — 纸墨护眼英语学习工具`,
  ogDescription: 'TypeWords 深度重构版：免配置解压即用 · 重写 FSRS-6 记忆曲线（Anki/墨墨同款算法）与持久真乱序 · 真实场景口语盲打、词根拆解与长文行间生词提示。',
})

const LAST_ROUTE_STORAGE_KEY = 'typescene-last-route'
const STARTUP_PAGE_STORAGE_KEY = 'typescene-startup-page'
const LEARNING_HUB_ROUTES = ['/words', '/articles', '/scenes']

const route = useRoute()
const router = useRouter()
const settingStore = useSettingStore()
const { applyTheme } = useTheme()
const init = useInit()

let ready = $ref(false)
let activeTheme = $ref<ThemePreference>('sage')
let skipWelcomeOnBoot = $ref(true)

// type___ 填空动画：words -> roots -> scenes -> Scene（定格），同步带动像素玫瑰五段绽放
const TYPE_SEQUENCE = ['words', 'roots', 'scenes', 'Scene']
let blankText = $ref('Scene')
let isSettled = $ref(false)
let roseStage = $ref(1)
let rosePulse = $ref(false)
const currentRose = $computed(() => getRoseStageByIndex(roseStage))
let animTimer: ReturnType<typeof setTimeout> | null = null
let roseReplayTimer: ReturnType<typeof setTimeout> | null = null
let rosePulseTimer: ReturnType<typeof setTimeout> | null = null

function clearAnimTimer() {
  if (animTimer) {
    clearTimeout(animTimer)
    animTimer = null
  }
}

function clearRoseTimers() {
  if (roseReplayTimer) {
    clearTimeout(roseReplayTimer)
    roseReplayTimer = null
  }
  if (rosePulseTimer) {
    clearTimeout(rosePulseTimer)
    rosePulseTimer = null
  }
}

function triggerRosePulse() {
  if (rosePulseTimer) clearTimeout(rosePulseTimer)
  rosePulse = false
  requestAnimationFrame(() => {
    rosePulse = true
    rosePulseTimer = setTimeout(() => {
      rosePulse = false
      rosePulseTimer = null
    }, 360)
  })
}

function replayRoseBloom() {
  clearRoseTimers()
  if (import.meta.client && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    roseStage = 5
    return
  }
  let step = 1
  roseStage = step
  const advance = () => {
    step++
    roseStage = step
    if (step < 5) {
      roseReplayTimer = setTimeout(advance, 240)
    } else {
      roseReplayTimer = null
      triggerRosePulse()
    }
  }
  roseReplayTimer = setTimeout(advance, 220)
}

function startTypeBlankAnimation() {
  clearAnimTimer()
  clearRoseTimers()
  if (import.meta.client && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    blankText = 'Scene'
    isSettled = true
    roseStage = 5
    return
  }

  let wordIndex = 0
  let charIndex = 0
  let deleting = false
  isSettled = false
  blankText = ''
  roseStage = 1

  const step = () => {
    const target = TYPE_SEQUENCE[wordIndex]
    const isFinalWord = wordIndex === TYPE_SEQUENCE.length - 1

    if (!deleting) {
      charIndex++
      blankText = target.slice(0, charIndex)
      if (charIndex >= target.length) {
        roseStage = Math.min(5, wordIndex + 2)
        if (isFinalWord) {
          isSettled = true
          triggerRosePulse()
          return
        }
        deleting = true
        animTimer = setTimeout(step, 950)
        return
      }
      animTimer = setTimeout(step, 85)
    } else {
      charIndex--
      blankText = target.slice(0, charIndex)
      if (charIndex <= 0) {
        deleting = false
        wordIndex++
        animTimer = setTimeout(step, 180)
        return
      }
      animTimer = setTimeout(step, 45)
    }
  }

  animTimer = setTimeout(step, 260)
}

onBeforeMount(() => {
  if (!import.meta.client) return
  const forceWelcome = route.query.welcome === '1'
  if (!forceWelcome) {
    try {
      const pref = localStorage.getItem(STARTUP_PAGE_STORAGE_KEY) || 'last'
      const lastRoute = localStorage.getItem(LAST_ROUTE_STORAGE_KEY)
      if (pref === 'words' || pref === 'scenes' || pref === 'articles') {
        router.replace(`/${pref}`)
        return
      }
      if (pref === 'last' && lastRoute && LEARNING_HUB_ROUTES.includes(lastRoute)) {
        router.replace(lastRoute)
        return
      }
    } catch {}
  }

  try {
    activeTheme = normalizeTheme(localStorage.getItem(THEME_STORAGE_KEY) || 'sage')
    setTheme(activeTheme)
    const savedStartup = localStorage.getItem(STARTUP_PAGE_STORAGE_KEY)
    skipWelcomeOnBoot = savedStartup !== 'welcome'
  } catch {}
  ready = true
})

onMounted(async () => {
  if (!ready) return
  if (import.meta.client) {
    for (const s of ROSE_BLOOM_STAGES) {
      const img = new Image()
      img.src = withAppBaseURL(s.src)
    }
  }
  startTypeBlankAnimation()
  if (!settingStore.load) {
    await init()
  }
  activeTheme = normalizeTheme(settingStore.theme)
  skipWelcomeOnBoot = (settingStore.startupPage || 'last') !== 'welcome'
})

onUnmounted(() => {
  clearAnimTimer()
  clearRoseTimers()
})

const themeButtons = THEME_OPTIONS.filter(opt => opt.value !== 'auto')

function selectTheme(pref: ThemePreference) {
  activeTheme = pref
  applyTheme(pref)
}

function toggleAutoEnter() {
  const nextPref = skipWelcomeOnBoot ? 'welcome' : 'last'
  skipWelcomeOnBoot = !skipWelcomeOnBoot
  settingStore.startupPage = nextPref
  if (import.meta.client) {
    try {
      localStorage.setItem(STARTUP_PAGE_STORAGE_KEY, nextPref)
    } catch {}
  }
}

function enterModule(path: '/words' | '/articles' | '/scenes') {
  if (import.meta.client) {
    try {
      localStorage.setItem(LAST_ROUTE_STORAGE_KEY, path)
    } catch {}
  }
  router.push(path)
}

const modules = [
  {
    path: '/words' as const,
    tag: 'WORDS',
    title: '单词练习',
    desc: 'Anki / 墨墨同款 FSRS-6 记忆曲线与刷新不还原真乱序，搭配 5,514 词根拆解、错词测试重练与情绪词典。',
  },
  {
    path: '/articles' as const,
    tag: 'ARTICLES',
    title: '文章精读',
    desc: '经典篇目逐句跟打，行间淡色微注生僻与进阶词义，读文章不打断视线。',
  },
  {
    path: '/scenes' as const,
    tag: 'SCENES',
    title: '情景实战',
    desc: '校园与日常 4–5 轮分支对话，冷静到粗口四档语气实时影响火药味与结局。',
  },
]
</script>

<template>
  <div v-if="ready" class="welcome-shell anim">
    <header class="welcome-top">
      <div class="brand-lockup">
        <span class="brand-badge" aria-hidden="true"><span>t</span><span class="accent">_</span></span>
        <span class="brand-title">{{ APP_NAME }}</span>
      </div>

      <div class="top-actions">
        <div class="theme-group" role="group" aria-label="切换护眼主题">
          <button
            v-for="opt in themeButtons"
            :key="opt.value"
            type="button"
            class="theme-chip"
            :class="{ active: activeTheme === opt.value }"
            :title="opt.hint"
            @click="selectTheme(opt.value)"
          >
            <span class="chip-dot" :style="{ background: opt.bg, borderColor: opt.ink }"></span>
            <span>{{ opt.label }}</span>
          </button>
        </div>

        <NuxtLink to="/setting" class="top-link">设置</NuxtLink>
      </div>
    </header>

    <main class="welcome-main">
      <div class="hero-block">
        <div class="hero-eyebrow">
          <button
            type="button"
            class="hero-rose-btn"
            :title="`点击重看绽放过程（当前：${currentRose.label}）`"
            aria-label="重看像素玫瑰绽放动画"
            @click="replayRoseBloom"
          >
            <img
              :src="withAppBaseURL(currentRose.src)"
              alt=""
              aria-hidden="true"
              class="hero-rose-mark"
              :class="{ 'is-pulsing': rosePulse }"
            />
          </button>
          <span>纸墨护眼 · 本地离线 · 开箱即用</span>
        </div>
        <h1 class="type-blank-heading" aria-label="TypeScene">
          <span class="type-prefix">type</span><span class="type-slot" :class="{ settled: isSettled }">
            <span class="slot-text">{{ blankText }}</span><span class="slot-caret" aria-hidden="true"></span>
          </span>
        </h1>
        <p class="hero-tagline">
          FSRS-6 科学记忆曲线 · 持久真乱序 · 真实场景口语盲打 · 纸墨护眼
        </p>
      </div>

      <section class="module-grid" aria-label="核心学习模块">
        <button
          v-for="item in modules"
          :key="item.path"
          type="button"
          class="module-card"
          @click="enterModule(item.path)"
        >
          <div class="card-head">
            <span class="card-tag">{{ item.tag }}</span>
            <span class="card-arrow">进入 &rarr;</span>
          </div>
          <div class="card-title">{{ item.title }}</div>
          <p class="card-desc">{{ item.desc }}</p>
        </button>
      </section>

      <div class="startup-toggle-row">
        <label class="startup-checkbox">
          <input type="checkbox" :checked="skipWelcomeOnBoot" @change="toggleAutoEnter" />
          <span>下次启动直接进入上次学习页（可在「设置 → 外观与通用」随时改回）</span>
        </label>
      </div>
    </main>

    <footer class="welcome-footer">
      <span>
        {{ APP_NAME }} · 基于
        <a :href="UPSTREAM_GITHUB" target="_blank" rel="noopener noreferrer">TypeWords (GPL-3.0)</a>
        深度重构 · 数据全存本地 · 零广告零追踪
      </span>
      <div class="footer-links">
        <NuxtLink to="/help">帮助与常见问题</NuxtLink>
        <NuxtLink to="/setting?tab=about">关于与协议</NuxtLink>
      </div>
    </footer>
  </div>
</template>

<style scoped lang="scss">
.welcome-shell {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  background: var(--color-primary);
  color: var(--color-main-text);
  padding: 1.4rem clamp(1.2rem, 4vw, 3rem);
  box-sizing: border-box;
}

.welcome-top {
  max-width: 64rem;
  width: 100%;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
}

.brand-lockup {
  display: inline-flex;
  align-items: center;
  gap: 0.65rem;
}

.brand-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.95rem;
  height: 1.95rem;
  border-radius: 0.45rem;
  background: var(--color-card-bg);
  border: 1px solid var(--color-line);
  font-family: var(--word-font-family);
  font-size: 1.05rem;
  font-weight: 700;
  color: var(--color-article);

  .accent {
    color: var(--color-select-bg);
  }
}

.brand-title {
  font-size: 1.08rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--color-article);
}

.top-actions {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.theme-group {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.25rem;
  border-radius: 0.65rem;
  border: 1px solid var(--color-line);
  background: var(--color-second);
}

.theme-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.38rem;
  padding: 0.3rem 0.62rem;
  border-radius: 0.45rem;
  border: 1px solid transparent;
  background: transparent;
  color: var(--color-main-text);
  font-size: 0.82rem;
  cursor: pointer;
  transition: background-color 0.15s ease, border-color 0.15s ease;

  &:hover {
    background: var(--color-third);
  }

  &.active {
    background: var(--color-card-bg);
    border-color: var(--color-line);
    color: var(--color-article);
    font-weight: 600;
  }
}

.chip-dot {
  width: 0.68rem;
  height: 0.68rem;
  border-radius: 999px;
  border: 1px solid;
  flex-shrink: 0;
}

.top-link {
  font-size: 0.86rem;
  color: var(--color-sub-text);
  padding: 0.35rem 0.65rem;
  border-radius: 0.45rem;
  border: 1px solid var(--color-line);
  background: var(--color-card-bg);
  transition: border-color 0.15s ease, color 0.15s ease;

  &:hover {
    color: var(--color-article);
    border-color: var(--color-select-bg);
  }
}

.welcome-main {
  max-width: 60rem;
  width: 100%;
  margin: 0 auto;
  padding: 2rem 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.hero-block {
  margin-bottom: 2.4rem;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.hero-eyebrow {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.42rem;
  font-size: 0.8rem;
  letter-spacing: 0.1em;
  color: var(--color-sub-text);
  margin-bottom: 1rem;
}

.hero-rose-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  margin: 0;
  border: none;
  background: transparent;
  cursor: pointer;
}

.hero-rose-mark {
  width: 22px;
  height: 22px;
  object-fit: contain;
  image-rendering: pixelated;
  transition: transform 0.25s ease;

  &.is-pulsing {
    transform: scale(1.18);
  }
}

.hero-rose-btn:hover .hero-rose-mark {
  transform: rotate(-8deg) scale(1.08);
}

.type-blank-heading {
  margin: 0 0 1rem;
  font-family: var(--word-font-family);
  font-size: clamp(2.6rem, 6vw, 4.2rem);
  font-weight: 700;
  letter-spacing: -0.03em;
  line-height: 1.15;
  color: var(--color-article);
  display: inline-flex;
  align-items: baseline;
  justify-content: center;
}

.type-prefix {
  color: var(--color-article);
}

.type-slot {
  display: inline-flex;
  align-items: baseline;
  min-width: 6.2ch;
  padding: 0 0.18em 0.04em;
  margin-left: 0.06em;
  border-bottom: 3px solid var(--color-select-bg);
  color: var(--color-select-bg);
  text-align: left;
  transition: border-color 0.25s ease;

  &.settled {
    min-width: auto;
    padding-right: 0.12em;
  }
}

.slot-caret {
  display: inline-block;
  width: 2px;
  height: 0.85em;
  margin-left: 2px;
  background: var(--color-select-bg);
  vertical-align: -0.06em;
  animation: blink-caret 1s steps(1, end) infinite;
}

.type-slot.settled .slot-caret {
  opacity: 0.55;
}

@keyframes blink-caret {
  0%,
  49% {
    opacity: 1;
  }
  50%,
  100% {
    opacity: 0;
  }
}

.hero-tagline {
  margin: 0;
  font-size: clamp(0.96rem, 1.8vw, 1.12rem);
  color: var(--color-sub-text);
  line-height: 1.6;
}

.module-grid {
  width: 100%;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1rem;
  text-align: left;

  @media (max-width: 820px) {
    grid-template-columns: 1fr;
  }
}

.module-card {
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
  padding: 1.25rem 1.3rem;
  border-radius: 0.85rem;
  border: 1px solid var(--color-line);
  background: var(--color-card-bg);
  color: var(--color-main-text);
  cursor: pointer;
  text-align: left;
  font: inherit;
  transition: border-color 0.18s ease, background-color 0.18s ease, transform 0.18s ease;

  &:hover {
    border-color: var(--color-select-bg);
    background: var(--color-second);
    transform: translateY(-2px);

    .card-arrow {
      color: var(--color-select-bg);
      transform: translateX(2px);
    }
  }
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.card-tag {
  font-family: var(--word-font-family);
  font-size: 0.72rem;
  letter-spacing: 0.08em;
  color: var(--color-select-bg);
  font-weight: 700;
}

.card-arrow {
  font-size: 0.82rem;
  color: var(--color-sub-text);
  transition: color 0.18s ease, transform 0.18s ease;
}

.card-title {
  font-size: 1.16rem;
  font-weight: 700;
  color: var(--color-article);
}

.card-desc {
  margin: 0;
  font-size: 0.88rem;
  line-height: 1.6;
  color: var(--color-sub-text);
}

.startup-toggle-row {
  margin-top: 1.65rem;
}

.startup-checkbox {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.86rem;
  color: var(--color-sub-text);
  cursor: pointer;
  user-select: none;

  input {
    accent-color: var(--color-select-bg);
    cursor: pointer;
    width: 0.95rem;
    height: 0.95rem;
  }

  &:hover {
    color: var(--color-article);
  }
}

.welcome-footer {
  max-width: 64rem;
  width: 100%;
  margin: 0 auto;
  padding-top: 1rem;
  border-top: 1px solid var(--color-line);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.8rem;
  flex-wrap: wrap;
  font-size: 0.8rem;
  color: var(--color-sub-text);

  a {
    color: var(--color-link);
  }
}

.footer-links {
  display: flex;
  gap: 1rem;
}

@media (prefers-reduced-motion: reduce) {
  .slot-caret {
    animation: none;
  }
}
</style>
