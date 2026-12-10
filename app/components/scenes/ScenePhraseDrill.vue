<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { BaseButton, Progress, VolumeIcon } from '@/base'
import ClickableEnglishText from '@/components/word/ClickableEnglishText.vue'
import {
  cancelWordPracticeAudio,
  usePlayBeep,
  usePlayCorrect,
  usePlayKeyboardAudio,
  useTTsPlayAudio,
} from '@/core/hooks/sound.ts'
import { useSettingStore } from '@/core/stores/setting.ts'
import { type NotebookEntry, normalizeLegacyTone, recordNotebookPractice } from '@/core/utils/scenes.ts'
import {
  advanceOverSymbols,
  buildSceneRenderChars,
  isSentenceComplete,
  matchSceneKey,
  stepBackSceneIndex,
} from '@/core/utils/sceneTyping.ts'

const props = defineProps<{
  modelValue: boolean
  entries: NotebookEntry[]
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  practiced: [list: NotebookEntry[]]
}>()

const settingStore = useSettingStore()
const playBeep = usePlayBeep()
const playCorrect = usePlayCorrect()
const playKeyboardAudio = usePlayKeyboardAudio()
const ttsPlay = useTTsPlayAudio()

const queue = ref<NotebookEntry[]>([])
const cursor = ref(0)
const typedIndex = ref(0)
const wrongChar = ref('')
const wrongTip = ref('')
const isWrongPulse = ref(false)
const isPeeking = ref(false)
const cardDone = ref(false)
const finishedRound = ref(false)
const masteredCount = ref(0)
const autoSpeakAnswer = ref(true)

let wrongTimer: ReturnType<typeof setTimeout> | null = null
let peekTimer: ReturnType<typeof setTimeout> | null = null

const currentEntry = computed<NotebookEntry | null>(() => queue.value[cursor.value] ?? null)

const progressPercent = computed(() => {
  if (!queue.value.length) return 0
  const done = finishedRound.value ? queue.value.length : cursor.value + (cardDone.value ? 1 : 0)
  return Math.round((done / queue.value.length) * 100)
})

const renderChars = computed(() => {
  const entry = currentEntry.value
  if (!entry) return []
  return buildSceneRenderChars(
    entry.expr,
    typedIndex.value,
    'blind',
    !cardDone.value,
    isPeeking.value || cardDone.value,
    undefined,
    true
  )
})

function formatRegisterTag(tag?: string): string {
  return (tag ?? '').replace(/^\[|\]$/g, '')
}

function clearTimers() {
  if (wrongTimer) {
    clearTimeout(wrongTimer)
    wrongTimer = null
  }
  if (peekTimer) {
    clearTimeout(peekTimer)
    peekTimer = null
  }
}

function speakText(text?: string) {
  if (!text) return
  ttsPlay(text, {
    volume: settingStore.sentenceSoundVolume / 100,
    rate: settingStore.sentenceSoundSpeed,
  })
}

function buildQueue() {
  const source = settingStore.sceneAllowProfane
    ? props.entries
    : props.entries.filter(item => normalizeLegacyTone(item.tone, item.registerTag, item.expr) !== 'profane')
  const baseList = source.length ? source : props.entries
  const sorted = [...baseList]
    .sort((a, b) => {
      const diff = (a.practicedCount || 0) - (b.practicedCount || 0)
      if (diff !== 0) return diff
      if (a.savedByUser !== b.savedByUser) return a.savedByUser ? -1 : 1
      return b.updatedAt - a.updatedAt
    })
    .map(item => ({ ...item }))
  queue.value = sorted.slice(0, 10)
  cursor.value = 0
  masteredCount.value = 0
  finishedRound.value = queue.value.length === 0
  resetCardState()
}

function resetCardState() {
  clearTimers()
  typedIndex.value = 0
  wrongChar.value = ''
  wrongTip.value = ''
  isWrongPulse.value = false
  isPeeking.value = false
  cardDone.value = false
}

function triggerPeek() {
  if (!currentEntry.value || cardDone.value) return
  if (peekTimer) clearTimeout(peekTimer)
  isPeeking.value = true
  peekTimer = setTimeout(() => {
    peekTimer = null
    isPeeking.value = false
  }, 2500)
}

function triggerWrong(char: string, msg: string) {
  playBeep()
  wrongChar.value = char
  wrongTip.value = msg
  isWrongPulse.value = true
  if (wrongTimer) clearTimeout(wrongTimer)
  wrongTimer = setTimeout(() => {
    wrongChar.value = ''
    isWrongPulse.value = false
  }, 420)
}

function nextCard() {
  if (cursor.value + 1 >= queue.value.length) {
    finishedRound.value = true
    return
  }
  cursor.value += 1
  resetCardState()
}

function skipCard() {
  nextCard()
}

function restartRound() {
  buildQueue()
}

function closeModal() {
  emit('update:modelValue', false)
}

function onKeyDown(e: KeyboardEvent) {
  if (!props.modelValue) return
  if (e.ctrlKey || e.metaKey || e.altKey) return
  const target = e.target as HTMLElement | null
  if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable)) {
    return
  }

  if (e.key === 'Escape') {
    e.preventDefault()
    closeModal()
    return
  }

  if (finishedRound.value) {
    if (e.key === ' ' || e.key === 'Enter') {
      e.preventDefault()
      closeModal()
    }
    return
  }

  const entry = currentEntry.value
  if (!entry) return

  if (cardDone.value) {
    if (e.key === ' ' || e.key === 'Enter') {
      e.preventDefault()
      nextCard()
    }
    return
  }

  if (e.key === 'Tab') {
    e.preventDefault()
    triggerPeek()
    return
  }

  if (e.key === 'Backspace') {
    e.preventDefault()
    if (wrongChar.value) {
      wrongChar.value = ''
      return
    }
    typedIndex.value = stepBackSceneIndex(entry.expr, typedIndex.value, settingStore.ignoreSymbol)
    return
  }

  if (e.key.length !== 1) return
  if (e.key === ' ') e.preventDefault()

  const res = matchSceneKey(entry.expr, typedIndex.value, e.key, settingStore.ignoreCase, settingStore.ignoreSymbol)
  if (!res.ok) {
    const expectedIdx = advanceOverSymbols(entry.expr, typedIndex.value, settingStore.ignoreSymbol)
    const expected = entry.expr[expectedIdx] ?? ''
    triggerWrong(e.key, expected === ' ' ? '此处需要空格' : '输错了，按 Tab 可偷看')
    return
  }

  wrongChar.value = ''
  wrongTip.value = ''
  typedIndex.value = res.nextIndex
  playKeyboardAudio()

  if (isSentenceComplete(entry.expr, res.nextIndex, settingStore.ignoreSymbol)) {
    cardDone.value = true
    masteredCount.value += 1
    entry.practicedCount = (entry.practicedCount || 0) + 1
    playCorrect()
    if (autoSpeakAnswer.value) {
      speakText(entry.expr)
    }
    const updatedList = recordNotebookPractice(entry.id)
    emit('practiced', updatedList)
  }
}

watch(
  () => props.modelValue,
  open => {
    if (open) {
      buildQueue()
      window.addEventListener('keydown', onKeyDown)
    } else {
      window.removeEventListener('keydown', onKeyDown)
      clearTimers()
      cancelWordPracticeAudio()
    }
  }
)

onUnmounted(() => {
  window.removeEventListener('keydown', onKeyDown)
  clearTimers()
  cancelWordPracticeAudio()
})
</script>

<template>
  <Teleport to="body">
    <div v-if="modelValue" class="drill-overlay" @mousedown.self="closeModal">
      <div class="drill-dialog card" role="dialog" aria-modal="true" aria-label="心声速刷 · 盲打">
        <header class="drill-header">
          <div>
            <div class="drill-title">心声速刷 · 盲打</div>
            <div class="drill-subtitle" v-if="!finishedRound && currentEntry">
              第 {{ cursor + 1 }} / {{ queue.length }} 条 · {{ currentEntry.sceneTitle }}
            </div>
            <div class="drill-subtitle" v-else>本轮已完成</div>
          </div>

          <div class="drill-header-tools">
            <button
              type="button"
              class="drill-tool-btn"
              :class="{ active: autoSpeakAnswer }"
              @mousedown.prevent
              @click="autoSpeakAnswer = !autoSpeakAnswer"
            >
              <VolumeIcon :simple="true" />
              <span>{{ autoSpeakAnswer ? '朗读' : '静音' }}</span>
            </button>
            <button
              type="button"
              class="drill-close-btn"
              title="关闭 (Esc)"
              @mousedown.prevent
              @click="closeModal"
            >
              <IconFluentDismiss16Regular />
            </button>
          </div>
        </header>

        <Progress :percentage="progressPercent" :stroke-width="4" color="var(--btn-primary)" :show-text="false" />

        <!-- 完成一轮结算 -->
        <div v-if="finishedRound" class="drill-summary">
          <div class="summary-badge">
            <IconFluentCheckmark16Regular class="contrast-ico" />
            <span>本轮完成 {{ masteredCount }} / {{ queue.length }} 条</span>
          </div>
          <p class="summary-sub">已计入素材本熟练度，下次将优先抽测薄弱项。</p>
          <div class="summary-actions">
            <BaseButton v-if="entries.length" @click="restartRound">再刷一轮</BaseButton>
            <BaseButton type="info" @click="closeModal">回到素材本</BaseButton>
          </div>
        </div>

        <!-- 单条盲打卡片 -->
        <div v-else-if="currentEntry" class="drill-body">
          <div class="drill-meta-row">
            <span class="meta-text">
              <span class="tone-text" :class="`tone-${currentEntry.tone}`">
                <span class="tone-dot"></span>
                <span>{{ currentEntry.toneLabel }}</span>
              </span>
              <span class="meta-sep">·</span>
              <span>{{ formatRegisterTag(currentEntry.registerTag) }}</span>
            </span>
            <span class="practice-badge">已练 {{ currentEntry.practicedCount }} 次</span>
          </div>

          <div class="drill-prompt-box">
            <div class="prompt-label">想表达的心声</div>
            <div class="prompt-cn">{{ currentEntry.sentenceCn }}</div>
            <div v-if="currentEntry.chinglish" class="prompt-trap">
              <span class="trap-tag">避开直译</span>
              <span class="trap-bad en">
                <IconFluentDismiss16Regular class="contrast-ico" />
                <span class="strike-text">{{ currentEntry.chinglish }}</span>
              </span>
            </div>
            <div class="prompt-note">{{ currentEntry.note }}</div>
          </div>

          <div class="drill-typing-box" :class="{ 'is-wrong': isWrongPulse, 'is-done': cardDone }">
            <div class="typing-label">
              <span>盲打核心表达</span>
              <button
                v-if="!cardDone"
                type="button"
                class="peek-btn"
                :class="{ active: isPeeking }"
                @mousedown.prevent
                @click="triggerPeek"
              >
                {{ isPeeking ? '显露中…' : '偷看 (Tab)' }}
              </button>
            </div>

            <div class="typing-slots en">
              <template v-for="(item, idx) in renderChars" :key="`d-${cursor}-${idx}`">
                <span v-if="item.isCursor && !cardDone && wrongChar" class="ch-wrong">{{ wrongChar }}</span>
                <span v-if="item.isCursor && !cardDone" class="ch-caret"></span>
                <span class="ch-char" :class="`is-${item.state}`">{{ item.char }}</span>
              </template>
            </div>

            <div v-if="wrongTip && !cardDone" class="drill-error">{{ wrongTip }}</div>
          </div>

          <div v-if="cardDone" class="drill-answer-card">
            <div class="answer-top">
              <span class="answer-ok">
                <IconFluentCheckmark16Regular class="contrast-ico" />
                <span>脱口而出 · 完整句</span>
              </span>
              <span @mousedown.prevent>
                <VolumeIcon :simple="false" title="朗读整句" @click.stop="speakText(currentEntry.sentence)" />
              </span>
            </div>
            <div class="answer-sentence en" @mousedown.prevent>
              <ClickableEnglishText :text="currentEntry.sentence" :dictation="false" word="" />
            </div>
            <div v-if="currentEntry.pattern" class="answer-formula-box">
              <div class="formula-head">
                <span class="formula-tag">公式</span>
                <code class="formula-code en">{{ currentEntry.pattern }}</code>
              </div>
              <div v-if="currentEntry.patternMeaning" class="formula-meaning">{{ currentEntry.patternMeaning }}</div>
              <div v-if="currentEntry.swaps?.length" class="formula-swaps">
                <span class="swap-tag">套用</span>
                <div class="swap-list">
                  <div v-for="(sw, sIdx) in currentEntry.swaps" :key="sIdx" class="swap-item">
                    <ClickableEnglishText :text="sw.en" :dictation="false" word="" class="swap-en en" />
                    <span class="swap-cn">{{ sw.cn }}</span>
                  </div>
                </div>
              </div>
            </div>
            <div v-if="currentEntry.transfer" class="answer-transfer">
              <span class="transfer-tag">举一反三</span>{{ currentEntry.transfer }}
            </div>
          </div>

          <div class="drill-footer">
            <span class="footer-hint">
              {{
                cardDone
                  ? cursor + 1 >= queue.length
                    ? '按空格或 Enter 结算'
                    : '按空格或 Enter 下一条'
                  : 'Tab 偷看 · Backspace 退格'
              }}
            </span>
            <div class="footer-btns">
              <BaseButton v-if="!cardDone" type="info" @click="skipCard">跳过</BaseButton>
              <BaseButton v-else @click="nextCard">
                {{ cursor + 1 >= queue.length ? '结算' : '下一条' }}
              </BaseButton>
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped lang="scss">
.drill-overlay {
  position: fixed;
  inset: 0;
  z-index: 999;
  background: rgba(15, 23, 42, 0.42);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
  box-sizing: border-box;
}

.drill-dialog {
  --scene-bad: #b84a4a;
  --scene-good: #1d6f42;
  --scene-calm: #0f766e;
  --scene-sarcastic: #b45309;
  --scene-firm: #c2410c;
  --scene-profane: #991b1b;
  --scene-transfer: #3b6ea5;

  width: 100%;
  max-width: 42rem;
  max-height: 90vh;
  overflow-y: auto;
  padding: 1.2rem 1.35rem;
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
}

:global(html.dark) .drill-dialog {
  --scene-bad: #e07a7a;
  --scene-good: #52b788;
  --scene-calm: #5eead4;
  --scene-sarcastic: #f59e0b;
  --scene-firm: #fb923c;
  --scene-profane: #f87171;
  --scene-transfer: #7aa7d9;
}

.drill-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
}

.drill-title {
  font-size: 1.1rem;
  font-weight: 700;
  color: var(--color-main-text);
}

.drill-subtitle {
  font-size: 0.8rem;
  color: var(--color-sub-text);
  margin-top: 0.15rem;
}

.drill-header-tools {
  display: flex;
  align-items: center;
  gap: 0.4rem;
}

.drill-tool-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.28rem;
  border: 1px solid var(--color-item-border);
  background: transparent;
  color: var(--color-sub-text);
  padding: 0.22rem 0.55rem;
  border-radius: 0.38rem;
  font-size: 0.76rem;
  cursor: pointer;

  &:hover,
  &.active {
    border-color: var(--color-main-text);
    color: var(--color-main-text);
  }
}

.drill-close-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.75rem;
  height: 1.75rem;
  padding: 0;
  border: none;
  border-radius: 0.35rem;
  background: transparent;
  color: var(--color-sub-text);
  cursor: pointer;

  &:hover {
    color: var(--color-main-text);
    background: var(--color-third);
  }
}

.drill-body {
  display: flex;
  flex-direction: column;
  gap: 0.8rem;
}

.drill-meta-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  font-size: 0.76rem;
  color: var(--color-sub-text);
}

.meta-text {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
}

.meta-sep {
  opacity: 0.7;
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

.drill-prompt-box {
  border: 1px solid var(--color-item-border);
  background: var(--color-second);
  border-radius: 0.6rem;
  padding: 0.85rem 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.32rem;
}

.prompt-label {
  font-size: 0.74rem;
  color: var(--color-sub-text);
}

.prompt-cn {
  font-size: 1.04rem;
  font-weight: 700;
  color: var(--color-main-text);
  line-height: 1.45;
}

.prompt-trap {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.38rem;
  font-size: 0.82rem;
}

.trap-tag {
  font-size: 0.74rem;
  font-weight: 600;
  color: var(--color-font-2);
}

.contrast-ico {
  flex-shrink: 0;
  width: 0.85em;
  height: 0.85em;
}

.trap-bad {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  color: var(--scene-bad);

  .strike-text {
    text-decoration: line-through;
  }
}

.prompt-note {
  font-size: 0.82rem;
  color: var(--color-font-2);
  line-height: 1.45;
}

.drill-typing-box {
  border: 1px solid var(--color-main-text);
  background: var(--color-card-bg);
  border-radius: 0.6rem;
  padding: 0.8rem 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.45rem;

  &.is-wrong {
    border-color: var(--scene-bad);
    animation: shake 0.45s cubic-bezier(0.36, 0.07, 0.19, 0.97) both;
  }

  &.is-done {
    border-color: var(--scene-good);
  }
}

.typing-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  font-size: 0.76rem;
  color: var(--color-sub-text);
}

.peek-btn {
  border: 1px solid var(--color-item-border);
  background: var(--color-second);
  color: var(--color-main-text);
  padding: 0.15rem 0.52rem;
  border-radius: 0.35rem;
  font-size: 0.74rem;
  cursor: pointer;

  &:hover,
  &.active {
    border-color: var(--color-main-text);
  }
}

.typing-slots {
  font-family: var(--word-font-family);
  font-size: 1.32rem;
  line-height: 1.5;
  letter-spacing: 0.02em;
  word-break: break-word;
}

.ch-char {
  &.is-typed {
    color: var(--scene-good);
    font-weight: 700;
  }

  &.is-visible {
    color: var(--color-main-text);
  }

  &.is-masked {
    color: var(--color-sub-text);
    opacity: 0.75;
    padding: 0 0.05em;
  }
}

.ch-wrong {
  color: var(--scene-bad);
  background: color-mix(in srgb, var(--scene-bad) 12%, transparent);
  border-radius: 0.2rem;
  padding: 0 0.08rem;
  font-weight: 700;
}

.ch-caret {
  display: inline-block;
  width: 2px;
  height: 1.05em;
  background: var(--color-main-text);
  vertical-align: -0.15em;
  margin: 0 1px;
  animation: blink 1s step-end infinite;
}

.drill-error {
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--scene-bad);
}

.drill-answer-card {
  border-radius: 0.6rem;
  padding: 0.75rem 0.95rem;
  background: var(--color-second);
  border: 1px solid var(--color-item-border);
  border-left: 3px solid var(--scene-good);
  display: flex;
  flex-direction: column;
  gap: 0.28rem;
}

.answer-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.answer-ok {
  display: inline-flex;
  align-items: center;
  gap: 0.24rem;
  font-size: 0.78rem;
  font-weight: 700;
  color: var(--scene-good);
}

.answer-sentence {
  font-size: 0.96rem;
  font-weight: 600;
  color: var(--color-main-text);
}

.answer-transfer {
  font-size: 0.76rem;
  color: var(--color-font-2);
  line-height: 1.45;
}

.answer-formula-box {
  margin-top: 0.25rem;
  padding: 0.45rem 0.65rem;
  border-radius: 0.45rem;
  background: var(--color-card-bg);
  border: 1px dashed var(--color-line);
  display: flex;
  flex-direction: column;
  gap: 0.24rem;
  font-size: 0.76rem;
}

.formula-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem;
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
  gap: 0.38rem;
  margin-top: 0.08rem;
}

.swap-list {
  display: flex;
  flex-direction: column;
  gap: 0.18rem;
}

.swap-item {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.12rem 0.45rem;
}

.swap-en {
  font-weight: 600;
  color: var(--color-main-text);
}

.swap-cn {
  color: var(--color-sub-text);
}

.transfer-tag {
  font-size: 0.74rem;
  font-weight: 600;
  color: var(--scene-transfer);
  margin-right: 0.35rem;
}

.drill-footer {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.6rem;
}

.footer-hint {
  font-size: 0.76rem;
  color: var(--color-sub-text);
}

.footer-btns {
  display: flex;
  gap: 0.5rem;

  :deep(.base-button) {
    margin-left: 0;
  }
}

.drill-summary {
  padding: 0.75rem 0.2rem 0.2rem;
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
  align-items: flex-start;
}

.summary-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.28rem;
  font-size: 1.04rem;
  font-weight: 700;
  color: var(--scene-good);
}

.summary-sub {
  margin: 0;
  font-size: 0.84rem;
  color: var(--color-font-2);
  line-height: 1.45;
}

.summary-actions {
  display: flex;
  gap: 0.55rem;
  padding-top: 0.25rem;

  :deep(.base-button) {
    margin-left: 0;
  }
}

@keyframes blink {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0;
  }
}
</style>
