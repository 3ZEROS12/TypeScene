<script setup lang="ts">
import { Switch, Textarea } from '@/base'
import SettingItem from './SettingItem.vue'
import { useSettingStore } from '@/core/stores/setting.ts'
import { useBaseStore } from '@/core/stores/base.ts'
import useTheme, { normalizeTheme, THEME_OPTIONS, type ThemePreference } from '@/core/hooks/theme.ts'

const settingStore = useSettingStore()
const store = useBaseStore()
const { applyTheme } = useTheme()

const STARTUP_PAGE_OPTIONS = [
  { value: 'last', label: '继续上次学习' },
  { value: 'words', label: '单词练习' },
  { value: 'scenes', label: '情景实战' },
  { value: 'articles', label: '文章精读' },
  { value: 'welcome', label: '极简欢迎页' },
] as const

const currentTheme = $computed(() => normalizeTheme(settingStore.theme))
const currentStartupPage = $computed(() => settingStore.startupPage || 'last')

function handleThemeSelect(theme: ThemePreference) {
  applyTheme(theme)
}

function handleStartupSelect(val: 'last' | 'words' | 'scenes' | 'articles' | 'welcome') {
  settingStore.startupPage = val
  if (import.meta.client) {
    try {
      localStorage.setItem('typescene-startup-page', val)
    } catch {}
  }
}

const simpleWords = $computed({
  get: () => store.simpleWords.join(','),
  set: v => {
    try {
      store.simpleWords = v.split(',')
    } catch (e) {}
  },
})
</script>

<template>
  <div class="ts-setting-sections">
    <section class="ts-setting-group">
      <div class="ts-setting-group-title">外观与启动</div>
      <div class="ts-setting-card">
        <SettingItem
          stacked
          title="护眼主题"
          desc="暖纸白、护眼灰绿、柔雾深炭三套低疲劳纸墨配色，支持随系统切换"
        >
          <div class="theme-picker">
            <button
              v-for="opt in THEME_OPTIONS"
              :key="opt.value"
              type="button"
              class="theme-pill"
              :class="{ active: currentTheme === opt.value }"
              :title="opt.hint"
              @click="handleThemeSelect(opt.value)"
            >
              <span
                class="theme-swatch"
                :style="{
                  background: opt.bg,
                  borderColor: opt.ink,
                }"
              >
                <span class="theme-swatch-dot" :style="{ background: opt.accent }"></span>
              </span>
              <span>{{ opt.label }}</span>
            </button>
          </div>
        </SettingItem>

        <SettingItem
          stacked
          title="启动页偏好"
          desc="决定每次打开 TypeScene 时默认进入的页面，也可随时通过侧边栏左上角图标回到欢迎页"
        >
          <div class="startup-picker">
            <button
              v-for="item in STARTUP_PAGE_OPTIONS"
              :key="item.value"
              type="button"
              class="startup-pill"
              :class="{ active: currentStartupPage === item.value }"
              @click="handleStartupSelect(item.value)"
            >
              {{ item.label }}
            </button>
          </div>
        </SettingItem>

        <SettingItem
          title="侧边栏默认展开"
          desc="开启后左侧导航栏常驻展开，关闭后仅保留图标并在鼠标移入时滑出"
        >
          <Switch v-model="settingStore.sideExpand" />
        </SettingItem>
      </div>
    </section>

    <section class="ts-setting-group">
      <div class="ts-setting-group-title">输入与词库过滤</div>
      <div class="ts-setting-card">
        <SettingItem
          :title="$t('ignore_case')"
          desc="开启后，输入时不区分大小写，如输入“hello”和“Hello”都会被认为是正确的"
        >
          <Switch v-model="settingStore.ignoreCase" />
        </SettingItem>

        <SettingItem :title="$t('simple_word_filter')" :desc="$t('simple_word_filter_desc')">
          <Switch v-model="settingStore.ignoreSimpleWord" />
        </SettingItem>

        <SettingItem
          v-if="settingStore.ignoreSimpleWord"
          stacked
          :title="$t('simple_word_list')"
          desc="多个单词用英文逗号分隔，文章与练习统计时将跳过以下简单词"
        >
          <Textarea
            :placeholder="$t('words_comma_separated')"
            v-model="simpleWords"
            :autosize="{ minRows: 5, maxRows: 10 }"
          />
        </SettingItem>
      </div>
    </section>
  </div>
</template>

<style scoped lang="scss">
.theme-picker,
.startup-picker {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-start;
  gap: 0.45rem;
}

.theme-pill,
.startup-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.42rem;
  padding: 0.36rem 0.72rem;
  border-radius: 0.5rem;
  border: 1px solid var(--color-line);
  background: var(--color-second);
  color: var(--color-main-text);
  font-size: 0.85rem;
  line-height: 1.25;
  cursor: pointer;
  transition:
    border-color 0.15s ease,
    background-color 0.15s ease,
    color 0.15s ease;

  &:hover {
    border-color: var(--color-select-bg);
    background: var(--color-third);
  }

  &.active {
    border-color: var(--color-select-bg);
    background: var(--color-card-active);
    color: var(--color-article);
    font-weight: 600;
  }
}

.theme-swatch {
  position: relative;
  width: 0.95rem;
  height: 0.95rem;
  border-radius: 999px;
  border: 1px solid;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.theme-swatch-dot {
  width: 0.35rem;
  height: 0.35rem;
  border-radius: 999px;
}
</style>
