<script setup lang="ts">
import { BaseIcon, Close, VolumeIcon } from '@/base'
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useSettingStore } from '@/core/stores/setting.ts'
import { usePlayWordAudio } from '@/core/hooks/sound.ts'
import { closeWordLookup, wordLookupState } from '@/core/hooks/useWordLookup.ts'
import { openWordCollectPicker } from '@/core/hooks/useWordCollectPicker.ts'
import { getDefaultWord } from '@/core/types/func.ts'
import { ensureLocalWordIndex, resolveWordLookup, stripWordPunctuation } from '@/core/utils/wordLookup.ts'
import {
  ensureWordRootsIndex,
  isWordRootsLoaded,
  MORPHEME_ROLE_CLASS,
  peekWordRoot,
  ROOT_SOURCE_META,
} from '@/core/utils/wordRoots.ts'
import TranslationList from './TranslationList.vue'

const { t: $t } = useI18n()
const settingStore = useSettingStore()
const playWordAudio = usePlayWordAudio()
const popover = ref<HTMLElement | null>(null)
const dictionaryTabs = [
  { value: 'bing', label: '必应词典' },
  { value: 'iciba', label: '金山词霸' },
] as const
const activeDictionary = ref<(typeof dictionaryTabs)[number]['value']>('bing')
const dictionaryLabel = computed(() => dictionaryTabs.find(tab => tab.value === activeDictionary.value)!.label)
const encodedQueryWord = computed(() => encodeURIComponent(wordLookupState.queryWord))
const dictionaryUrl = computed(() => {
  return activeDictionary.value === 'iciba'
    ? `https://www.iciba.com/word?w=${encodedQueryWord.value}`
    : `https://cn.bing.com/dict/search?q=${encodedQueryWord.value}`
})
const youdaoExternalUrl = computed(() => `https://www.youdao.com/result?word=${encodedQueryWord.value}&lang=en`)

const showExternalFrame = ref(false)
const isExternalLookup = computed(
  () => !wordLookupState.loading && (wordLookupState.notFound || showExternalFrame.value)
)
const style = computed(() => ({
  left: isExternalLookup.value ? '50%' : `${wordLookupState.x}px`,
  top: isExternalLookup.value ? '50%' : `${wordLookupState.y}px`,
}))

const collectTarget = computed(() => {
  if (wordLookupState.data) return wordLookupState.data
  if (wordLookupState.queryWord) return getDefaultWord({ word: wordLookupState.queryWord })
  return null
})

const rootsVersion = ref(0)
const lookupWordRoot = computed(() => {
  void rootsVersion.value
  if (!settingStore.showWordRoots && !settingStore.showCrossBookGroupBar) return null
  const word = wordLookupState.data?.word || wordLookupState.queryWord
  return word ? peekWordRoot(word) : null
})
const lookupSourceMeta = computed(() => ROOT_SOURCE_META[lookupWordRoot.value?.source ?? 'root'])

function toggleExternalFrame() {
  showExternalFrame.value = !showExternalFrame.value
  if (!showExternalFrame.value) nextTick(updatePopoverPosition)
}

function openCollect(e: MouseEvent) {
  e.stopPropagation()
  const target = collectTarget.value
  if (target) openWordCollectPicker(target, e.currentTarget as HTMLElement)
}

function onDocumentClick(e: MouseEvent) {
  const popover = document.querySelector('.word-lookup-popover')
  if (popover && !popover.contains(e.target as Node)) {
    closeWordLookup()
  }
}

/** 在弹层内直接查看同根词，不移动弹层位置（根节点 @click.stop 已阻止冒泡关闭） */
async function lookupFamilyWord(word: string) {
  const token = stripWordPunctuation(word)
  if (!token) return
  wordLookupState.visible = true
  wordLookupState.loading = true
  wordLookupState.notFound = false
  wordLookupState.data = null
  wordLookupState.queryWord = token
  const result = await resolveWordLookup(token)
  if (wordLookupState.queryWord !== token) return
  wordLookupState.queryWord = result.query || token
  wordLookupState.data = result.data
  wordLookupState.notFound = !result.data
  wordLookupState.loading = false
  nextTick(updatePopoverPosition)
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && wordLookupState.visible) {
    e.preventDefault()
    e.stopPropagation()
    closeWordLookup()
  }
}

function onDictionaryTabKeydown(e: KeyboardEvent) {
  const index = dictionaryTabs.findIndex(tab => tab.value === activeDictionary.value)
  let nextIndex: number
  switch (e.key) {
    case 'ArrowRight':
      nextIndex = (index + 1) % dictionaryTabs.length
      break
    case 'ArrowLeft':
      nextIndex = (index - 1 + dictionaryTabs.length) % dictionaryTabs.length
      break
    case 'Home':
      nextIndex = 0
      break
    case 'End':
      nextIndex = dictionaryTabs.length - 1
      break
    default:
      return
  }
  e.preventDefault()
  activeDictionary.value = dictionaryTabs[nextIndex].value
  const tabList = (e.currentTarget as HTMLElement).parentElement
  nextTick(() => tabList?.querySelectorAll<HTMLButtonElement>('[role="tab"]')[nextIndex]?.focus())
}

function updatePopoverPosition() {
  if (!wordLookupState.visible || !popover.value || isExternalLookup.value) return
  const el = popover.value
  const rect = el.getBoundingClientRect()
  const padding = 8
  const left = Math.max(padding, Math.min(wordLookupState.x - rect.width / 2, window.innerWidth - rect.width - padding))
  let top = wordLookupState.y
  if (top + rect.height > window.innerHeight - padding) {
    top = wordLookupState.y - rect.height - 16
  }
  top = Math.max(padding, Math.min(top, window.innerHeight - rect.height - padding))
  el.style.left = `${left}px`
  el.style.top = `${top}px`
}

onMounted(() => {
  const warmIndex = () => void ensureLocalWordIndex()
  if (typeof requestIdleCallback === 'function') requestIdleCallback(warmIndex, { timeout: 4000 })
  else setTimeout(warmIndex, 1500)
  if (!isWordRootsLoaded()) {
    void ensureWordRootsIndex().then(ds => {
      if (!ds) return
      rootsVersion.value++
      if (wordLookupState.visible) nextTick(updatePopoverPosition)
    })
  }
  document.addEventListener('click', onDocumentClick)
  document.addEventListener('keydown', onKeydown)
  window.addEventListener('resize', updatePopoverPosition)
})

onUnmounted(() => {
  document.removeEventListener('click', onDocumentClick)
  document.removeEventListener('keydown', onKeydown)
  window.removeEventListener('resize', updatePopoverPosition)
})

watch(
  () => [wordLookupState.visible, wordLookupState.loading, wordLookupState.queryWord],
  () => {
    activeDictionary.value = 'bing'
    showExternalFrame.value = false
  }
)

watch(
  () => [
    wordLookupState.visible,
    wordLookupState.x,
    wordLookupState.y,
    wordLookupState.loading,
    wordLookupState.notFound,
  ],
  () => {
    if (!wordLookupState.visible) return
    nextTick(updatePopoverPosition)
  }
)
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div
        v-if="wordLookupState.visible"
        ref="popover"
        class="word-lookup-popover"
        :class="{ 'word-lookup-popover--external': isExternalLookup }"
        :style="style"
        @click.stop
      >
        <Close class="close-btn" :title="$t('close')" @click="closeWordLookup" />

        <template v-if="wordLookupState.loading">
          <div class="text-sm color-gray py-2 pr-5">查询中...</div>
        </template>
        <template v-else-if="wordLookupState.notFound">
          <div class="flex items-center gap-2 flex-wrap pr-5">
            <span class="text-lg font-medium">{{ wordLookupState.queryWord }}</span>
            <VolumeIcon :simple="true" :cb="() => playWordAudio(wordLookupState.queryWord)" />
            <BaseIcon v-if="collectTarget" @click="openCollect" :title="$t('collect_to_dict')">
              <IconFluentStarAdd16Regular />
            </BaseIcon>
          </div>
          <div class="mt-1 mb-3 flex items-center gap-3 flex-wrap text-sm">
            <span class="color-gray">暂未收录</span>
            <div role="tablist" aria-label="查词词典" class="dictionary-tabs ml-auto">
              <button
                v-for="tab in dictionaryTabs"
                :id="`word-lookup-tab-${tab.value}`"
                :key="tab.value"
                type="button"
                role="tab"
                :aria-selected="activeDictionary === tab.value"
                aria-controls="word-lookup-dictionary-panel"
                :tabindex="activeDictionary === tab.value ? 0 : -1"
                class="dictionary-tab"
                @click="activeDictionary = tab.value"
                @keydown="onDictionaryTabKeydown"
              >
                {{ tab.label }}
              </button>
            </div>
            <a :href="dictionaryUrl" target="_blank" rel="noopener noreferrer" class="color-link">在新窗口打开</a>
            <a :href="youdaoExternalUrl" target="_blank" rel="noopener noreferrer" class="color-link">有道词典 ↗</a>
          </div>
          <div
            id="word-lookup-dictionary-panel"
            role="tabpanel"
            :aria-labelledby="`word-lookup-tab-${activeDictionary}`"
          >
            <iframe
              :key="dictionaryUrl"
              :src="dictionaryUrl"
              :title="`${dictionaryLabel}：${wordLookupState.queryWord}`"
              class="dictionary-frame"
              sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox"
              referrerpolicy="no-referrer"
            />
          </div>
        </template>
        <template v-else-if="wordLookupState.data">
          <div class="flex items-center gap-1 flex-wrap pr-7">
            <span class="text-lg font-medium">{{ wordLookupState.data.word }}</span>
            <span v-if="settingStore.soundType === 'uk' && wordLookupState.data.phonetic0" class="text-sm color-gray">
              /{{ wordLookupState.data.phonetic0 }}/
            </span>
            <span v-if="settingStore.soundType === 'us' && wordLookupState.data.phonetic1" class="text-sm color-gray">
              /{{ wordLookupState.data.phonetic1 }}/
            </span>
            <VolumeIcon :cb="() => playWordAudio(wordLookupState.data!.word)" />
            <BaseIcon @click="openCollect" :title="$t('collect_to_dict')">
              <IconFluentStarAdd16Regular />
            </BaseIcon>
          </div>
          <TranslationList
            v-if="wordLookupState.data.trans?.length"
            class="mt-2"
            :word="wordLookupState.data"
            :show-full="true"
            :pos-space="false"
            collapsible
            @toggle="() => nextTick(updatePopoverPosition)"
          />
          <div v-if="lookupWordRoot" class="lookup-root">
            <div v-if="lookupWordRoot.idea" class="lookup-root-idea">
              <span class="lookup-root-label">画面：</span>{{ lookupWordRoot.idea }}
            </div>
            <div v-if="lookupWordRoot.parts.length" class="lookup-root-chips">
              <template v-for="(part, index) in lookupWordRoot.parts" :key="`${part.t}-${index}`">
                <span v-if="index > 0" class="lookup-root-plus">+</span>
                <span class="lookup-root-chip" :class="MORPHEME_ROLE_CLASS[part.k]">
                  <span class="lookup-root-text">{{ part.t }}</span>
                  <span class="lookup-root-meaning">{{ part.m }}</span>
                </span>
              </template>
            </div>
            <div v-if="lookupWordRoot.logic" class="lookup-root-logic">{{ lookupWordRoot.logic }}</div>
            <div v-if="lookupWordRoot.cmp.length" class="lookup-root-cmp">
              <span class="lookup-root-label">辨析：</span>
              <span v-for="item in lookupWordRoot.cmp.slice(0, 2)" :key="item.w" class="lookup-root-cmp-item">
                <button type="button" class="lookup-root-word" @click="lookupFamilyWord(item.w)">
                  {{ item.w }}
                </button>
                <span class="lookup-root-cmp-diff">({{ item.diff }})</span>
              </span>
            </div>
            <div v-if="lookupWordRoot.family.length" class="lookup-root-family">
              <span class="lookup-root-label">{{ lookupSourceMeta.shortLabel }}：</span>
              <button
                v-for="item in lookupWordRoot.family.slice(0, 4)"
                :key="item.w"
                type="button"
                class="lookup-root-word"
                :title="item.c"
                @click="lookupFamilyWord(item.w)"
              >
                {{ item.w }}
              </button>
            </div>
            <div v-else-if="lookupWordRoot.themePeers.length" class="lookup-root-family">
              <span class="lookup-root-label">同主题：</span>
              <button
                v-for="item in lookupWordRoot.themePeers.slice(0, 4)"
                :key="item.w"
                type="button"
                class="lookup-root-word"
                :title="item.c"
                @click="lookupFamilyWord(item.w)"
              >
                {{ item.w }}
              </button>
            </div>
          </div>
          <div class="mt-2 flex items-center gap-3 flex-wrap text-sm">
            <button type="button" class="dictionary-toggle" @click="toggleExternalFrame">
              {{ showExternalFrame ? '收起外部词典' : '更多释义 (必应 / 词霸)' }}
            </button>
            <a
              :href="`https://cn.bing.com/dict/search?q=${encodedQueryWord}`"
              target="_blank"
              rel="noopener noreferrer"
              class="color-link"
            >
              必应 ↗
            </a>
            <a :href="youdaoExternalUrl" target="_blank" rel="noopener noreferrer" class="color-link">有道 ↗</a>
          </div>
          <template v-if="showExternalFrame">
            <div role="tablist" aria-label="查词词典" class="dictionary-tabs mt-2">
              <button
                v-for="tab in dictionaryTabs"
                :id="`word-lookup-tab-${tab.value}`"
                :key="tab.value"
                type="button"
                role="tab"
                :aria-selected="activeDictionary === tab.value"
                aria-controls="word-lookup-dictionary-panel"
                :tabindex="activeDictionary === tab.value ? 0 : -1"
                class="dictionary-tab"
                @click="activeDictionary = tab.value"
                @keydown="onDictionaryTabKeydown"
              >
                {{ tab.label }}
              </button>
            </div>
            <div
              id="word-lookup-dictionary-panel"
              role="tabpanel"
              :aria-labelledby="`word-lookup-tab-${activeDictionary}`"
            >
              <iframe
                :key="dictionaryUrl"
                :src="dictionaryUrl"
                :title="`${dictionaryLabel}：${wordLookupState.queryWord}`"
                class="dictionary-frame"
                sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox"
                referrerpolicy="no-referrer"
              />
            </div>
          </template>
        </template>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped lang="scss">
.word-lookup-popover {
  position: fixed;
  z-index: 10000;
  box-sizing: border-box;
  width: max-content;
  max-width: min(22rem, calc(100vw - 16px));
  min-width: min(15rem, calc(100vw - 16px));
  max-height: calc(100dvh - 16px);
  overflow: auto;
  background: var(--color-tooltip-bg);
  border: 1px solid var(--color-item-border);
  border-radius: 0.5rem;
  padding: 0.75rem 1rem;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
  pointer-events: auto;
}

.word-lookup-popover--external {
  transform: translate(-50%, -50%);
  width: min(64rem, calc(100vw - 16px));
  max-width: min(64rem, calc(100vw - 16px));
}

.dictionary-toggle {
  padding: 0;
  border: 0;
  background: transparent;
  color: inherit;
  cursor: pointer;
  text-decoration: underline;

  &:focus-visible {
    outline: 2px solid currentColor;
    outline-offset: 2px;
  }
}

.dictionary-tabs {
  display: flex;
  gap: 0.25rem;
  padding: 0.25rem;
  border: 1px solid var(--color-item-border);
  border-radius: 0.5rem;
}

.dictionary-tab {
  padding: 0.25rem 0.75rem;
  border: 0;
  border-radius: 0.25rem;
  background: transparent;
  color: inherit;
  cursor: pointer;

  &[aria-selected='true'] {
    background: var(--color-item-border);
    color: var(--color-main-text);
  }

  &:focus-visible {
    outline: 2px solid currentColor;
    outline-offset: 2px;
  }
}

.dictionary-frame {
  display: block;
  width: 100%;
  height: min(32rem, calc(100dvh - 10rem));
  border: 0;
  border-radius: 0.25rem;
  background: #fff;
}

.close-btn {
  position: absolute;
  top: 1.1rem;
  right: 1rem;
  z-index: 1;
}

.lookup-root {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin-top: 0.5rem;
  padding-top: 0.4rem;
  border-top: 1px dashed var(--color-item-border);
  font-size: 0.78rem;
  line-height: 1.45;
}

.lookup-root-chips {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.2rem;
}

.lookup-root-chip {
  display: inline-flex;
  align-items: baseline;
  gap: 0.2rem;
  padding: 0 0.35rem;
  border: 1px solid var(--color-item-border);
  border-radius: 0.3rem;
  background: color-mix(in srgb, var(--color-link) 4%, transparent);
  white-space: nowrap;

  &.is-prefix {
    border-color: color-mix(in srgb, var(--color-link) 30%, var(--color-item-border));
    background: color-mix(in srgb, var(--color-link) 8%, transparent);
  }

  &.is-root {
    border-color: color-mix(in srgb, var(--color-link) 45%, var(--color-item-border));
    background: color-mix(in srgb, var(--color-link) 14%, transparent);
  }

  &.is-suffix {
    border-color: color-mix(in srgb, var(--color-font-2) 25%, var(--color-item-border));
    background: color-mix(in srgb, var(--color-font-2) 6%, transparent);
  }
}

.lookup-root-text {
  font-weight: 600;
  color: var(--color-link);
}

.lookup-root-meaning {
  color: var(--color-font-2);
  opacity: 0.9;
}

.lookup-root-plus {
  color: var(--color-font-2);
  opacity: 0.5;
}

.lookup-root-logic {
  color: var(--color-main-text);
  word-break: break-word;
}

.lookup-root-idea {
  color: var(--color-main-text);
  font-weight: 500;
  word-break: break-word;
}

.lookup-root-cmp {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.2rem 0.45rem;
}

.lookup-root-cmp-item {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.2rem;
}

.lookup-root-cmp-diff {
  color: var(--color-font-2);
  font-size: 0.74rem;
}

.lookup-root-family {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.15rem 0.4rem;
}

.lookup-root-label {
  color: var(--color-font-2);
  opacity: 0.65;
}

.lookup-root-word {
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--color-link);
  font: inherit;
  cursor: pointer;

  &:hover {
    text-decoration: underline;
  }

  &:focus-visible {
    outline: 2px solid currentColor;
    outline-offset: 2px;
  }
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.15s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
