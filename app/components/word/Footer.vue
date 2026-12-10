<script setup lang="ts">
import { usePracticeStore } from '@/core/stores/practice.ts'
import { useSettingStore } from '@/core/stores/setting.ts'
import type { PracticeData } from '@/core/composables/practice-words/practice-word-session.ts'
import { ShortcutKey } from '@/core/types/enum.ts'
import type { PracticeFlowConfig, PracticeFlowCursor } from '@/core/composables/practice-words/practice-flow-types.ts'
import { BaseIcon, Tooltip } from '@/base'
import SettingDialog from '@/components/setting/SettingDialog.vue'
import VolumeSettingMiniDialog from '@/components/word/VolumeSettingMiniDialog.vue'
import StageProgress from '@/components/StageProgress.vue'
import { useI18n } from 'vue-i18n'
import {
  useInjectedDisplayActions,
  useInjectedDisplayPolicy,
} from '@/core/composables/practice-words/usePracticeDisplayPolicy.ts'
import { computed, inject, onMounted, ref, type Ref } from 'vue'
import { getPracticeFlowDisplayState } from '@/core/composables/practice-words/practice-flow-display.ts'

const statStore = usePracticeStore()
const settingStore = useSettingStore()
const { t: $t } = useI18n()
const displayActions = useInjectedDisplayActions()
const effective = useInjectedDisplayPolicy()

const emit = defineEmits<{
  skipStep: []
}>()

const practiceData = inject<PracticeData>('practiceData')!
const activeCursor = inject<Ref<PracticeFlowCursor>>('practiceFlowCursor')!
const activeFlowConfig = inject<Ref<PracticeFlowConfig>>('practiceFlowConfig')!
const bumpPracticeTimerActivity = inject<(() => void) | undefined>('bumpPracticeTimerActivity', undefined)

const settingDialogRef = ref<InstanceType<typeof SettingDialog> | null>(null)
const teleportReady = ref(false)

onMounted(() => {
  teleportReady.value = !!document.getElementById('aside-practice-tools')
})

function onTimerRowClick() {
  if (statStore.timerPaused) {
    statStore.resumeTimer()
    bumpPracticeTimerActivity?.()
  } else {
    statStore.pauseTimer('manual')
  }
}

const flowDisplay = computed(() =>
  getPracticeFlowDisplayState({
    config: activeFlowConfig.value,
    cursor: activeCursor.value,
    wordIndex: practiceData.index,
    wordCount: practiceData.words.length,
    translate: $t,
  })
)
const status = computed(() => flowDisplay.value.status)
const stages = computed(() => flowDisplay.value.stages)
const showSkipStep = computed(() => flowDisplay.value.showSkipStep)

const progressTooltip = computed(() => {
  const cur = practiceData.index + 1
  const total = practiceData.words.length
  const wrong = practiceData.wrongWords.length
  const allWrong = practiceData.allWrongWords.length
  return `${status.value} · 进度 ${cur}/${total} · 本轮错 ${wrong} · 累计错 ${allWrong}/${statStore.total}`
})
</script>

<template>
  <div class="footer">
    <SettingDialog ref="settingDialogRef" type="word" hide-trigger />

    <!-- 桌面端：功能键收入左侧导航栏「设置」上方 -->
    <Teleport v-if="teleportReady" to="#aside-practice-tools">
      <div
        class="aside-tool-row"
        :class="{ 'is-active': settingStore.showPanel }"
        :title="`${$t('word_list')}(${settingStore.shortcutKeyMap[ShortcutKey.TogglePanel]})`"
        @mousedown.prevent
        @click="settingStore.showPanel = !settingStore.showPanel"
      >
        <IconFluentTextListAbcUppercaseLtr20Regular />
        <span>词表</span>
      </div>

      <div
        class="aside-tool-row"
        :class="{ 'is-active': effective.isWordMasked }"
        :title="`${$t('toggle_dictation_mode')}(${settingStore.shortcutKeyMap[ShortcutKey.ToggleDictation]})`"
        @mousedown.prevent
        @click="displayActions.toggleDictation()"
      >
        <IconFluentEyeOff16Regular v-if="effective.isWordMasked" />
        <IconFluentEye16Regular v-else />
        <span>默写</span>
      </div>

      <div
        class="aside-tool-row"
        :class="{ 'is-active': effective.isShowTranslate }"
        :title="`${$t('toggle_translation')}(${settingStore.shortcutKeyMap[ShortcutKey.ToggleShowTranslate]})`"
        @mousedown.prevent
        @click="displayActions.toggleTranslate()"
      >
        <IconPhTranslate v-if="effective.isShowTranslate" />
        <IconFluentTranslateOff16Regular v-else />
        <span>释义</span>
      </div>

      <div
        v-if="showSkipStep"
        class="aside-tool-row"
        :title="`${$t('skip_to_next_stage')}(${settingStore.shortcutKeyMap[ShortcutKey.NextStep]})`"
        @mousedown.prevent
        @click="emit('skipStep')"
      >
        <IconFluentArrowRight16Regular />
        <span>跳过</span>
      </div>

      <div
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
        :title="$t('word_settings')"
        @mousedown.prevent
        @click="settingDialogRef?.open(1)"
      >
        <IconFluentOptions20Regular />
        <span>练习设置</span>
      </div>
    </Teleport>

    <!-- 桌面端：右侧边竖排进度条 -->
    <div class="right-progress-rail" :class="{ 'is-hidden': !settingStore.showToolbar }">
      <Tooltip :title="progressTooltip">
        <div class="rail-stat">
          <div class="rail-count">{{ practiceData.index + 1 }}/{{ practiceData.words.length }}</div>
          <div v-if="practiceData.wrongWords.length > 0" class="rail-wrong">
            {{ practiceData.wrongWords.length }}
          </div>
        </div>
      </Tooltip>

      <div class="rail-bar-wrap">
        <StageProgress :stages="stages" vertical />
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
        <StageProgress :stages="stages" />
      </div>
      <div class="mobile-actions">
        <span class="mobile-count">{{ practiceData.index + 1 }}/{{ practiceData.words.length }}</span>
        <BaseIcon :title="$t('word_settings')" @click="settingDialogRef?.open(1)">
          <IconFluentOptions20Regular />
        </BaseIcon>
        <VolumeSettingMiniDialog />
        <BaseIcon v-if="showSkipStep" :title="$t('skip_to_next_stage')" @click="emit('skipStep')">
          <IconFluentArrowRight16Regular />
        </BaseIcon>
        <BaseIcon :title="$t('toggle_dictation_mode')" @click="displayActions.toggleDictation()">
          <IconFluentEyeOff16Regular v-if="effective.isWordMasked" />
          <IconFluentEye16Regular v-else />
        </BaseIcon>
        <BaseIcon :title="$t('toggle_translation')" @click="displayActions.toggleTranslate()">
          <IconPhTranslate v-if="effective.isShowTranslate" />
          <IconFluentTranslateOff16Regular v-else />
        </BaseIcon>
        <BaseIcon :title="$t('word_list')" @click="settingStore.showPanel = !settingStore.showPanel">
          <IconFluentTextListAbcUppercaseLtr20Regular />
        </BaseIcon>
      </div>
    </div>
  </div>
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
  padding: 0.42rem 0.5rem;
  margin: 0.18rem 0;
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

  .footer {
    width: 100%;
    pointer-events: auto;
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
