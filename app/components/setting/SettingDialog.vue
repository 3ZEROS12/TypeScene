<script setup lang="ts">
import { defineAsyncComponent } from 'vue'
import { BaseIcon } from '@/base'
import CommonSetting from './CommonSetting.vue'
import WordSetting from './WordSetting.vue'
import ArticleSetting from './ArticleSetting.vue'
import SceneSetting from './SceneSetting.vue'
import SoundSetting from './SoundSetting.vue'
import { useDisableEventListener } from '@/core/hooks/event'

const Dialog = defineAsyncComponent(() => import('@/base/dialog/Dialog.vue'))

const props = defineProps<{
  type: 'article' | 'word' | 'scene'
  /** 外部传入时直接打开到指定 tab（3 = 音效设置） */
  initialTab?: number
  hideTrigger?: boolean
}>()

const emit = defineEmits<{
  (e: 'open'): void
}>()

const getDefaultTab = () => (props.type === 'word' ? 1 : props.type === 'article' ? 2 : 4)

let tabIndex = $ref(getDefaultTab())
let show = $ref(false)

useDisableEventListener(() => show)

/** 供外部调用：打开弹框并跳转到指定 tab */
function open(tab?: number) {
  tabIndex = tab ?? props.initialTab ?? getDefaultTab()
  show = true
}

/** 供外部调用：打开弹框并跳转到音效设置 tab */
function openSoundTab() {
  tabIndex = 3
  show = true
}

defineExpose({ open, openSoundTab })
</script>

<template>
  <Dialog v-model="show" :title="$t('settings')" padding>
    <div class="setting text-md w-210 max-w-[92vw] h-[64vh] flex flex-col">
      <div class="flex flex-1 overflow-hidden">
        <div class="left">
          <div class="tabs">
            <div class="tab" :class="tabIndex === 1 && 'active'" @click="tabIndex = 1" v-if="type === 'word'">
              <IconFluentTextUnderlineDouble20Regular width="20" />
              <span>{{ $t('word_settings') }}</span>
            </div>
            <div class="tab" :class="tabIndex === 2 && 'active'" @click="tabIndex = 2" v-if="type === 'article'">
              <IconFluentBookLetter20Regular width="20" />
              <span>{{ $t('article_settings') }}</span>
            </div>
            <div class="tab" :class="tabIndex === 4 && 'active'" @click="tabIndex = 4" v-if="type === 'scene'">
              <IconFluentChatBubblesQuestion20Regular width="20" />
              <span>情景设置</span>
            </div>
            <div class="tab" :class="tabIndex === 0 && 'active'" @click="tabIndex = 0">
              <IconFluentSettings20Regular width="20" />
              <span>{{ $t('general_settings') }}</span>
            </div>
            <div class="tab" :class="tabIndex === 3 && 'active'" @click="tabIndex = 3">
              <IconClarityVolumeUpLine width="20" />
              <span>音效设置</span>
            </div>
          </div>
        </div>
        <div class="content">
          <CommonSetting v-if="tabIndex === 0" />
          <WordSetting v-if="tabIndex === 1" />
          <ArticleSetting v-if="tabIndex === 2" />
          <SceneSetting v-if="tabIndex === 4" />
          <SoundSetting v-if="tabIndex === 3" />
        </div>
      </div>
    </div>
  </Dialog>
  <BaseIcon
    v-if="!props.hideTrigger"
    :title="$t('settings')"
    @click="
      () => {
        show = true
        tabIndex = props.initialTab ?? getDefaultTab()
      }
    "
  >
    <IconFluentSettings20Regular />
  </BaseIcon>
</template>

<style scoped lang="scss">
.setting {
  .left {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
    border-right: 1px solid var(--color-line);

    .tabs {
      padding: 0.5rem 1rem 0.5rem 0;
      display: flex;
      flex-direction: column;
      gap: 0.45rem;

      .tab {
        @apply cursor-pointer flex items-center relative;
        padding: 0.55rem 0.85rem;
        border-radius: 0.5rem;
        width: 8rem;
        gap: 0.55rem;
        font-size: 0.92rem;
        color: var(--color-main-text);
        transition:
          background-color 0.15s ease,
          color 0.15s ease;

        &:hover {
          background: var(--color-fourth);
        }

        &.active {
          background: var(--color-fourth);
          color: var(--color-article);
          font-weight: 600;
        }
      }
    }
  }

  .content {
    flex: 1;
    height: 100%;
    overflow: auto;
    padding: 0 1.25rem;
  }
}
</style>
