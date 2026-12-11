<script setup lang="ts">
import { BaseIcon, ToastComponent } from '@/base'
import Logo from '@/components/Logo.vue'
import useTheme, { getThemeLabel } from '@/core/hooks/theme.ts'
import { useRuntimeStore } from '@/core/stores/runtime.ts'
import { useSettingStore } from '@/core/stores/setting.ts'
import { ShortcutKey } from '@/core/types/enum.ts'
import { onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import 'vue-virtual-scroller/dist/vue-virtual-scroller.css'
import { useInit } from '@/core/composables/useInit.ts'
import WordCollectPopover from '@/components/word/WordCollectPopover.vue'
import WordLookupPopover from '@/components/word/WordLookupPopover.vue'

const router = useRouter()
const { toggleTheme, getTheme, setTheme } = useTheme()
const runtimeStore = useRuntimeStore()
const settingStore = useSettingStore()
let expand = $ref(false)
const init = useInit()

const LAST_ROUTE_STORAGE_KEY = 'typescene-last-route'
const STARTUP_PAGE_STORAGE_KEY = 'typescene-startup-page'
const LEARNING_HUB_ROUTES = ['/words', '/articles', '/scenes']

function toggleExpand(n: boolean) {
  expand = n
  document.documentElement.style.setProperty('--aside-width', n ? '14rem' : '4.5rem')
}

watch(
  () => settingStore.load,
  n => {
    if (!n) return
    toggleExpand(settingStore.sideExpand)
    setTheme(settingStore.theme)
    if (import.meta.client) {
      try {
        localStorage.setItem(STARTUP_PAGE_STORAGE_KEY, settingStore.startupPage || 'last')
      } catch {}
    }
  }
)

watch(
  () => settingStore.theme,
  n => {
    setTheme(n)
  }
)

watch(
  () => settingStore.startupPage,
  n => {
    if (import.meta.client && n) {
      try {
        localStorage.setItem(STARTUP_PAGE_STORAGE_KEY, n)
      } catch {}
    }
  }
)

const route = useRoute()
const normalizeRoutePath = (path: string) => path.replace(/\/+$/, '') || '/'

watch(
  () => route.path,
  path => {
    const normalizedPath = normalizeRoutePath(path)
    if (import.meta.client && LEARNING_HUB_ROUTES.includes(normalizedPath)) {
      try {
        localStorage.setItem(LAST_ROUTE_STORAGE_KEY, normalizedPath)
      } catch {}
    }
  },
  { immediate: true }
)

const showIcon = $computed(() => {
  return ['/words', '/articles', '/scenes', '/setting', '/help'].includes(normalizeRoutePath(route.path))
})

const currentThemeLabel = $computed(() => getThemeLabel(getTheme()))

onMounted(() => {
  if (import.meta.client) {
    document.cookie = 'i18n_redirected=; Max-Age=0; path=/'
  }
  init()
})

function onMouseEnter() {
  !settingStore.sideExpand && toggleExpand(true)
}

function onMouseLeave() {
  !settingStore.sideExpand && toggleExpand(false)
}
</script>

<template>
  <div class="layout anim">
    <!--    第一个aside 占位用-->
    <div class="aside space"></div>
    <div class="aside fixed" :class="!expand && 'hidden-span'" @mouseenter="onMouseEnter" @mouseleave="onMouseLeave">
      <div class="top p-4">
        <div v-if="expand" class="flex justify-between items-center mb-2">
          <Logo />
          <BaseIcon
            class="transform-scale-80 border border-1 border-solid border-gray"
            @click="settingStore.sideExpand = !settingStore.sideExpand"
          >
            <IconFluentPin24Filled
              v-if="settingStore.sideExpand"
              class="flex-shrink-0 -transform-rotate-45 color-gray"
            />
            <IconFluentPin20Regular v-else class="flex-shrink-0 -transform-rotate-45" />
          </BaseIcon>
        </div>
        <div v-else class="collapsed-logo-wrap">
          <NuxtLink to="/?welcome=1" class="collapsed-logo-badge" title="回到 TypeScene 欢迎页">
            <i class="badge-t">t</i><i class="badge-u">_</i>
          </NuxtLink>
        </div>
        <NuxtLink to="/words" class="row">
          <IconFluentTextUnderlineDouble20Regular />
          <span>{{ $t('words') }}</span>
        </NuxtLink>
        <NuxtLink id="article" to="/articles" class="row">
          <IconFluentBookLetter20Regular />
          <span>{{ $t('articles') }}</span>
        </NuxtLink>
        <NuxtLink id="scenes" to="/scenes" class="row">
          <IconFluentChatBubblesQuestion20Regular />
          <span>场景</span>
        </NuxtLink>
      </div>
      <div class="aside-bottom">
        <div id="aside-practice-tools" class="aside-practice-tools px-4"></div>
        <div class="px-4 pb-2 border-0 border-t-1 border-solid border-[var(--color-line)]">
          <NuxtLink to="/help" class="row">
            <IconFluentQuestionCircle20Regular />
            <span>{{ $t('help') }}</span>
          </NuxtLink>
          <NuxtLink to="/setting" class="row">
            <IconFluentSettings20Regular />
            <span>{{ $t('setting') }}</span>
            <div class="red-point" :class="!settingStore.sideExpand && 'top-1 right-0'" v-if="runtimeStore.isError"></div>
          </NuxtLink>
        </div>
      </div>
    </div>

    <!-- 移动端顶部菜单栏 -->
    <div class="mobile-top-nav" :class="{ collapsed: settingStore.mobileNavCollapsed }">
      <div class="nav-items">
        <div class="nav-item" @click="router.push('/?welcome=1')" :class="{ active: route.path === '/' }">
          <IconFluentHome20Regular />
          <span>{{ $t('home_page') }}</span>
        </div>
        <div class="nav-item" @click="router.push('/words')" :class="{ active: route.path?.includes('/words') }">
          <IconFluentTextUnderlineDouble20Regular />
          <span>{{ $t('words') }}</span>
        </div>
        <div class="nav-item" @click="router.push('/articles')" :class="{ active: route.path?.includes('/articles') }">
          <IconFluentBookLetter20Regular />
          <span>{{ $t('articles') }}</span>
        </div>
        <div
          class="nav-item"
          @click="router.push('/scenes')"
          :class="{ active: route.path?.includes('/scenes') || route.path?.includes('/practice-scene') }"
        >
          <IconFluentChatBubblesQuestion20Regular />
          <span>场景</span>
        </div>
        <div class="nav-item" @click="router.push('/setting')" :class="{ active: route.path === '/setting' }">
          <IconFluentSettings20Regular />
          <span>{{ $t('setting') }}</span>
          <div class="red-point" v-if="runtimeStore.isError"></div>
        </div>
      </div>
      <div class="nav-toggle" @click="settingStore.mobileNavCollapsed = !settingStore.mobileNavCollapsed">
        <IconFluentChevronDown20Filled v-if="!settingStore.mobileNavCollapsed" />
        <IconFluentChevronUp20Filled v-else />
      </div>
    </div>

    <div class="flex-1 z-1 relative main-content overflow-x-hidden">
      <div
        class="mt-3 center relative z-9999 pointer-events-none"
        @click="router.push('/setting?tab=data')"
        v-if="runtimeStore.isError"
      >
        <ToastComponent
          type="error"
          :duration="0"
          :shadow="false"
          :showClose="false"
          :message="$t('sync_failed_toast')"
        />
      </div>
      <router-view></router-view>

      <div class="absolute right-4 top-4 flex z-1 gap-2" v-if="showIcon">
        <BaseIcon
          :title="`切换护眼主题（当前：${currentThemeLabel}，快捷键 ${settingStore.shortcutKeyMap[ShortcutKey.ToggleTheme]}）`"
          @click="toggleTheme"
        >
          <IconFluentWeatherSunny16Regular v-if="getTheme() === 'paper'" />
          <IconFluentColor20Regular v-else-if="getTheme() === 'sage'" />
          <IconFluentWeatherMoon16Regular v-else />
        </BaseIcon>
      </div>
    </div>
    <WordCollectPopover />
    <WordLookupPopover />
  </div>
</template>

<style scoped lang="scss">
.layout {
  width: 100%;
  height: 100%;
  display: flex;
  background: var(--color-primary);
}

.aside {
  background: var(--color-second);
  height: 100vh;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  border-right: 1px solid var(--color-line);
  width: var(--aside-width);
  transition: all 0.3s;
  z-index: 2;
  overflow: hidden;

  .top {
    min-height: 0;
    overflow-y: auto;
    scrollbar-width: none;

    &::-webkit-scrollbar {
      display: none;
    }
  }

  .collapsed-logo-wrap {
    display: flex;
    justify-content: center;
    margin-bottom: 0.45rem;
  }

  .collapsed-logo-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 1.95rem;
    height: 1.95rem;
    border-radius: 0.45rem;
    background: var(--color-card-bg);
    border: 1px solid var(--color-item-border);
    font-family: var(--word-font-family);
    font-size: 0.96rem;
    font-weight: 700;
    line-height: 1;
    letter-spacing: -0.04em;
    text-decoration: none;
    transition: border-color 0.15s ease;

    i {
      font-style: normal;
    }

    .badge-t {
      color: var(--color-article);
    }

    .badge-u {
      color: var(--color-select-bg);
    }

    &:hover {
      border-color: var(--color-select-bg);
    }
  }

  .aside-bottom {
    flex-shrink: 0;
  }

  .aside-practice-tools {
    border-top: 1px solid var(--color-line);
    padding-top: 0.35rem;
    padding-bottom: 0.25rem;

    &:empty {
      display: none;
    }
  }

  &.hidden-span {
    :deep(span) {
      opacity: 0;
    }
  }
  .row {
    @apply cp rounded-md text p-2 my-2 flex items-center gap-2 relative shrink-0 hover:bg-fourth;
    transition: all 0.5s;
    color: var(--color-main-text);

    &.router-link-active {
      background: var(--color-fourth);
    }

    svg {
      @apply shrink-0 text-lg;
    }
    span {
      @apply shrink-0;
    }
  }
}

// 移动端顶部菜单栏
.mobile-top-nav {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  background: var(--color-second);
  border-bottom: 1px solid var(--color-item-border);
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.08);
  z-index: 1000;
  transition: all 0.3s ease;

  .nav-items {
    display: flex;
    justify-content: space-around;
    padding: 0.5rem 0;

    .nav-item {
      display: flex;
      flex-direction: column;
      align-items: center;
      padding: 0.5rem;
      cursor: pointer;
      transition: all 0.2s;
      min-height: 44px;
      min-width: 44px;
      justify-content: center;
      position: relative;

      svg {
        font-size: 1.2rem;
        margin-bottom: 0.2rem;
        color: var(--color-main-text);
      }

      span {
        font-size: 0.7rem;
        color: var(--color-main-text);
        text-align: center;
      }

      &.active {
        svg,
        span {
          color: var(--color-select-bg);
        }
      }

      &:active {
        transform: scale(0.95);
      }

      .red-point {
        position: absolute;
        top: 0.2rem;
        right: 0.2rem;
        width: 0.4rem;
        height: 0.4rem;
        background: #ff4444;
        border-radius: 50%;
      }
    }
  }

  .nav-toggle {
    position: absolute;
    bottom: -1.5rem;
    left: 50%;
    transform: translateX(-50%);
    background: var(--color-second);
    border: 1px solid var(--color-item-border);
    border-top: none;
    border-radius: 0 0 0.5rem 0.5rem;
    padding: 0.3rem 0.8rem;
    cursor: pointer;
    transition: all 0.3s;

    svg {
      font-size: 1rem;
      color: var(--color-main-text);
    }

    &:active {
      transform: translateX(-50%) scale(0.95);
    }
  }

  &.collapsed {
    transform: translateY(calc(-100% + 1.5rem));

    .nav-items {
      opacity: 0;
      pointer-events: none;
    }
  }
}

.main-content {
  @media (max-width: 768px) {
    padding-top: 4rem;
  }
}

@media (max-width: 768px) {
  .aside {
    display: none;
  }

  .aside.space {
    display: none;
  }

  .main-content {
    width: 100%;
    margin-left: 0;
  }
}

@media (min-width: 769px) {
  .mobile-top-nav {
    display: none;
  }
}
</style>
