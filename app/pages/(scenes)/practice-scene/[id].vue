<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { BaseButton, Progress, Toast, VolumeIcon } from '@/base'
import ClickableEnglishText from '@/components/word/ClickableEnglishText.vue'
import SettingDialog from '@/components/setting/SettingDialog.vue'
import { APP_NAME } from '@/core/config/env.ts'
import { withAppBaseURL } from '@/core/utils/base-url.ts'
import { getShortcutKey } from '@/core/hooks/event.ts'
import { ShortcutKey } from '@/core/types/enum.ts'
import { useRuntimeStore } from '@/core/stores/runtime.ts'
import {
  cancelWordPracticeAudio,
  usePlayBeep,
  usePlayCorrect,
  usePlayKeyboardAudio,
  usePlayWordAudio,
  useTTsPlayAudio,
} from '@/core/hooks/sound.ts'
import { lookupWord, wordLookupState } from '@/core/hooks/useWordLookup.ts'
import { buildSceneGlossMap } from '@/core/utils/articleGlossary.ts'
import { ensureLocalWordIndex } from '@/core/utils/wordLookup.ts'
import { useSettingStore } from '@/core/stores/setting.ts'
import {
  type CampusScene,
  type NotebookEntry,
  type ResolvedSceneOutcome,
  type SceneChoice,
  type SceneEnding,
  type SceneNode,
  type SceneTip,
  type SceneTrait,
  type SceneTypingMode,
  autoCollectTurnTips,
  getValidUnlockedEndingIds,
  listSceneEndings,
  loadCampusScenes,
  loadSceneNotebook,
  loadSceneProgress,
  loadSceneTypingMode,
  normalizePhraseId,
  pickSceneTrait,
  recordSceneEnding,
  resolveSceneOutcome,
  saveSceneTypingMode,
  toggleSavePhrase,
} from '@/core/utils/scenes.ts'
import {
  advanceOverSymbols,
  buildSceneRenderTokens,
  findMatchingChoiceByKey,
  isCharMaskedAt,
  isSentenceComplete,
  matchSceneKey,
  stepBackSceneIndex,
  type RenderToken,
} from '@/core/utils/sceneTyping.ts'

interface HistoryTurn {
  nodeId: string
  stage: string
  speaker?: string
  npcText?: string
  npcCn?: string
  npcLiteralCn?: string
  prevTension: number
  prevLeverage: number
  prevProfaneCount: number
  prevFirmOrProfaneCount: number
  choice: SceneChoice
}

interface ReviewTipItem {
  tip: SceneTip
  choice: SceneChoice
}

const MODE_OPTIONS: { value: SceneTypingMode; label: string; hint: string; dockHint: string }[] = [
  {
    value: 'full',
    label: '跟打',
    hint: '全句显示，先熟悉剧情与情绪节奏',
    dockHint: '敲首字母跟打 · Alt+1~4 直发 · Ctrl+Z 撤回 · Esc 重选',
  },
  {
    value: 'cloze',
    label: '挖空',
    hint: '核心地道块挖空（按 Tab 可偷看 2.5 秒）',
    dockHint: '敲首字母跟打 · Tab 偷看 · Alt+1~4 直发 · Ctrl+Z 撤回',
  },
  {
    value: 'blind',
    label: '盲打',
    hint: '只看中文心声 + 首字母提示盲打回忆（Tab 偷看）',
    dockHint: '敲首字母盲打 · Tab 偷看 · Alt+1~4 直发 · Ctrl+Z 撤回',
  },
]

const route = useRoute()
const router = useRouter()
const settingStore = useSettingStore()
const runtimeStore = useRuntimeStore()
const playBeep = usePlayBeep()
const playCorrect = usePlayCorrect()
const playKeyboardAudio = usePlayKeyboardAudio()
const playWordAudio = usePlayWordAudio()
const ttsPlay = useTTsPlayAudio()

const scenes = ref<CampusScene[]>([])
const notebook = ref<NotebookEntry[]>([])
const loading = ref(true)
const glossaryVersion = ref(0)
const teleportReady = ref(false)
const settingDialogRef = ref<InstanceType<typeof SettingDialog> | null>(null)
const typingMode = ref<SceneTypingMode>('full')
const isPeeking = ref(false)

const currentNodeId = ref('')
const tension = ref(50)
const leverage = ref(50)
const activeTrait = ref<SceneTrait | null>(null)
const profaneCount = ref(0)
const firmOrProfaneCount = ref(0)
const resolvedOutcome = ref<ResolvedSceneOutcome | null>(null)
const history = ref<HistoryTurn[]>([])
const unlockedEndingIds = ref<string[]>([])

const activeChoiceId = ref<string | null>(null)
const typedIndex = ref(0)
const wrongChar = ref('')
const wrongTip = ref('')
const wrongPulseChoiceId = ref<string | null>(null)
const isReadyToSend = ref(false)
const transcriptEndRef = ref<HTMLDivElement | null>(null)

let wrongTimer: ReturnType<typeof setTimeout> | null = null
let sendTimer: ReturnType<typeof setTimeout> | null = null
let peekTimer: ReturnType<typeof setTimeout> | null = null

const scene = computed<CampusScene | null>(
  () => scenes.value.find(item => item.id === String(route.params.id ?? '')) ?? null
)

const nextScene = computed<CampusScene | null>(() => {
  if (!scene.value || scenes.value.length <= 1) return null
  const idx = scenes.value.findIndex(item => item.id === scene.value!.id)
  return scenes.value[(idx + 1) % scenes.value.length] ?? null
})

useSeoMeta({
  title: () => (scene.value ? `${scene.value.title}｜${APP_NAME}` : `情景实战｜${APP_NAME}`),
})

const currentNode = computed<SceneNode | null>(() => {
  if (!scene.value) return null
  return scene.value.nodes[currentNodeId.value] ?? null
})

const rawChoices = computed<SceneChoice[]>(() => currentNode.value?.choices ?? [])

const choices = computed<SceneChoice[]>(() => {
  const list = rawChoices.value
  if (settingStore.sceneAllowProfane) return list
  const filtered = list.filter(c => c.tone !== 'profane')
  return filtered.length ? filtered : list
})

const activeChoice = computed<SceneChoice | null>(
  () => choices.value.find(c => c.id === activeChoiceId.value) ?? null
)

const allEndings = computed<SceneEnding[]>(() => (scene.value ? listSceneEndings(scene.value) : []))

const collectedTips = computed<ReviewTipItem[]>(() => {
  const seen = new Set<string>()
  const out: ReviewTipItem[] = []
  for (const turn of history.value) {
    for (const tip of turn.choice.tips) {
      const id = normalizePhraseId(tip.expr)
      if (!seen.has(id)) {
        seen.add(id)
        out.push({ tip, choice: turn.choice })
      }
    }
  }
  return out
})

const starredIdSet = computed(() => {
  const set = new Set<string>()
  for (const item of notebook.value) {
    if (item.savedByUser) set.add(item.id)
  }
  return set
})

const currentModeMeta = computed(
  () => MODE_OPTIONS.find(m => m.value === typingMode.value) ?? MODE_OPTIONS[0]!
)

const tensionColor = computed(() => {
  if (tension.value >= 75) return 'var(--scene-profane)'
  if (tension.value >= 45) return 'var(--scene-sarcastic)'
  return 'var(--scene-standoff)'
})

const leverageColor = computed(() => {
  if (leverage.value >= 70) return 'var(--scene-calm)'
  if (leverage.value >= 45) return 'var(--scene-sarcastic)'
  return 'var(--scene-bad)'
})

const roundText = computed(() => {
  if (!scene.value) return ''
  if (resolvedOutcome.value) return '终局'
  const cur = Math.min(history.value.length + 1, scene.value.maxTurns)
  return `第 ${cur}/${scene.value.maxTurns} 轮`
})

function formatRegisterTag(tag?: string): string {
  return (tag ?? '').replace(/^\[|\]$/g, '')
}

function clearPeek() {
  if (peekTimer) {
    clearTimeout(peekTimer)
    peekTimer = null
  }
  isPeeking.value = false
}

function triggerPeek() {
  if (typingMode.value === 'full') return
  if (peekTimer) clearTimeout(peekTimer)
  isPeeking.value = true
  peekTimer = setTimeout(() => {
    peekTimer = null
    isPeeking.value = false
  }, 2500)
}

function setMode(mode: SceneTypingMode) {
  typingMode.value = mode
  saveSceneTypingMode(mode)
  clearPeek()
  wrongTip.value = ''
}

function isStarred(expr: string): boolean {
  return starredIdSet.value.has(normalizePhraseId(expr))
}

function handleToggleStar(tip: SceneTip, choice: SceneChoice) {
  if (!scene.value) return
  const res = toggleSavePhrase({
    expr: tip.expr,
    chinglish: tip.chinglish,
    note: tip.note,
    transfer: tip.transfer,
    sentence: choice.text,
    sentenceCn: choice.cn,
    tone: choice.tone,
    toneLabel: choice.toneLabel,
    registerTag: choice.registerTag,
    sceneId: scene.value.id,
    sceneTitle: scene.value.title,
  })
  notebook.value = res.list
  Toast.success(res.saved ? '已收藏进我的素材本' : '已取消星标收藏')
}

function resetInputState() {
  if (sendTimer) {
    clearTimeout(sendTimer)
    sendTimer = null
  }
  clearPeek()
  activeChoiceId.value = null
  typedIndex.value = 0
  wrongChar.value = ''
  wrongTip.value = ''
  wrongPulseChoiceId.value = null
  isReadyToSend.value = false
}

watch(
  () => settingStore.sceneAllowProfane,
  allow => {
    if (!allow && activeChoiceId.value && !choices.value.some(c => c.id === activeChoiceId.value)) {
      resetInputState()
    }
  }
)

function speakLine(text?: string) {
  if (!text) return
  ttsPlay(text, {
    volume: settingStore.sentenceSoundVolume / 100,
    rate: settingStore.sentenceSoundSpeed,
  })
}

function clampStat(val: number): number {
  return Math.max(0, Math.min(100, val))
}

function initSceneState(target: CampusScene | null, forcedTraitId?: string) {
  cancelWordPracticeAudio()
  resetInputState()
  history.value = []
  resolvedOutcome.value = null
  profaneCount.value = 0
  firmOrProfaneCount.value = 0
  if (!target) return
  const pickedTrait =
    (forcedTraitId ? target.traits?.find(t => t.id === forcedTraitId) : null) ??
    pickSceneTrait(target, activeTrait.value?.id)
  activeTrait.value = pickedTrait ?? null
  currentNodeId.value = target.startNodeId
  tension.value = clampStat(target.initialTension + (pickedTrait?.tensionOffset ?? 0))
  leverage.value = clampStat((target.initialLeverage ?? 50) + (pickedTrait?.leverageOffset ?? 0))
  const progress = loadSceneProgress()
  unlockedEndingIds.value = getValidUnlockedEndingIds(target, progress)
  const startNode = target.nodes[target.startNodeId]
  if (settingStore.sceneAutoSpeak && startNode?.npcText) {
    speakLine(startNode.npcText)
  }
}

watch(scene, val => {
  if (val) initSceneState(val)
})

function scrollTranscriptToBottom() {
  nextTick(() => {
    transcriptEndRef.value?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  })
}

function triggerWrong(char: string, choiceId: string | null, tipMsg: string) {
  playBeep()
  wrongChar.value = char
  wrongTip.value = tipMsg
  wrongPulseChoiceId.value = choiceId ?? '__none__'
  if (wrongTimer) clearTimeout(wrongTimer)
  wrongTimer = setTimeout(() => {
    wrongChar.value = ''
    wrongPulseChoiceId.value = null
  }, 420)
}

function commitChoice(choice: SceneChoice) {
  const curScene = scene.value
  const node = currentNode.value
  if (!curScene || !node) return

  history.value.push({
    nodeId: node.id,
    stage: node.stage,
    speaker: node.speaker,
    npcText: node.npcText,
    npcCn: node.npcCn,
    npcLiteralCn: node.npcLiteralCn,
    prevTension: tension.value,
    prevLeverage: leverage.value,
    prevProfaneCount: profaneCount.value,
    prevFirmOrProfaneCount: firmOrProfaneCount.value,
    choice,
  })

  notebook.value = autoCollectTurnTips(curScene, choice)
  tension.value = clampStat(tension.value + choice.tensionDelta)
  leverage.value = clampStat(leverage.value + (choice.leverageDelta ?? 0))
  if (choice.tone === 'profane') profaneCount.value += 1
  if (choice.tone === 'firm' || choice.tone === 'profane') firmOrProfaneCount.value += 1
  currentNodeId.value = choice.next
  resetInputState()

  const nextNode = curScene.nodes[choice.next]
  if (nextNode && (nextNode.outcomeRules?.length || nextNode.ending)) {
    const outcome = resolveSceneOutcome(curScene, nextNode, {
      traitId: activeTrait.value?.id,
      tension: tension.value,
      leverage: leverage.value,
      profaneCount: profaneCount.value,
      firmOrProfaneCount: firmOrProfaneCount.value,
    })
    resolvedOutcome.value = outcome
    if (outcome) {
      const updated = recordSceneEnding(curScene.id, outcome.ending.id)
      unlockedEndingIds.value = getValidUnlockedEndingIds(curScene, updated)
    }
  } else if (settingStore.sceneAutoSpeak && nextNode?.npcText) {
    speakLine(nextNode.npcText)
  }

  scrollTranscriptToBottom()
}

function sendActiveChoice() {
  const choice = activeChoice.value
  if (!choice || !isReadyToSend.value) return
  commitChoice(choice)
}

function quickSendChoice(choice: SceneChoice) {
  cancelWordPracticeAudio()
  playCorrect()
  commitChoice(choice)
}

function skipCurrentTurn() {
  if (!choices.value.length) return
  const target = activeChoice.value ?? choices.value[0]
  if (target) {
    quickSendChoice(target)
  }
}

function rewindToTurn(turnIndex: number) {
  if (turnIndex < 0 || turnIndex >= history.value.length) return
  const target = history.value[turnIndex]!
  cancelWordPracticeAudio()
  resetInputState()
  history.value = history.value.slice(0, turnIndex)
  currentNodeId.value = target.nodeId
  tension.value = target.prevTension
  leverage.value = target.prevLeverage
  profaneCount.value = target.prevProfaneCount
  firmOrProfaneCount.value = target.prevFirmOrProfaneCount
  resolvedOutcome.value = null
  const node = currentNode.value
  if (settingStore.sceneAutoSpeak && node?.npcText) {
    speakLine(node.npcText)
  }
  Toast.success(`已退回第 ${turnIndex + 1} 轮重选`)
}

function undoLastTurn() {
  if (!history.value.length) return
  rewindToTurn(history.value.length - 1)
}

function selectLaneByMouse(choice: SceneChoice) {
  if (activeChoiceId.value === choice.id) return
  resetInputState()
  activeChoiceId.value = choice.id
}

function replayScene() {
  if (!scene.value) return
  initSceneState(scene.value)
}

function replayWithTrait(traitId: string) {
  if (!scene.value) return
  initSceneState(scene.value, traitId)
}

function switchModeAndReplay(nextMode: SceneTypingMode) {
  setMode(nextMode)
  replayScene()
}

function goNextScene() {
  if (!nextScene.value) return
  router.push(`/practice-scene/${nextScene.value.id}`)
}

function shouldShowLiteral(cn?: string, literalCn?: string): boolean {
  if (!settingStore.sceneLiteralTrans) return false
  const lit = (literalCn ?? '').trim()
  if (!lit) return false
  return lit !== (cn ?? '').trim()
}

function getChoiceTokenDisplay(choice: SceneChoice): {
  tokens: RenderToken[]
  glossMap: Map<number, string>
  hasGloss: boolean
} {
  void glossaryVersion.value
  const isActive = activeChoiceId.value === choice.id
  const tokens = buildSceneRenderTokens(
    choice.text,
    isActive ? typedIndex.value : 0,
    typingMode.value,
    isActive,
    isPeeking.value,
    choice.cloze
  )
  const allowGloss = settingStore.sceneWordGloss && (typingMode.value !== 'blind' || isPeeking.value)
  if (!allowGloss) {
    return { tokens, glossMap: new Map(), hasGloss: false }
  }
  const rawGlossMap = buildSceneGlossMap(tokens)
  const glossMap = new Map<number, string>()
  rawGlossMap.forEach((gloss, idx) => {
    if (!tokens[idx]?.isMasked) {
      glossMap.set(idx, gloss)
    }
  })
  return { tokens, glossMap, hasGloss: glossMap.size > 0 }
}

const choiceDisplays = computed(() => {
  const map = new Map<string, ReturnType<typeof getChoiceTokenDisplay>>()
  for (const ch of choices.value) {
    map.set(ch.id, getChoiceTokenDisplay(ch))
  }
  return map
})

function onChoiceWordClick(e: MouseEvent, token: RenderToken) {
  if (!token.isWord || token.isMasked) return
  e.stopPropagation()
  lookupWord(e, token.text, playWordAudio)
}

function onKeyDown(e: KeyboardEvent) {
  if (runtimeStore.disableEventListener) return
  const target = e.target as HTMLElement | null
  if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable)) {
    return
  }

  const shortcut = getShortcutKey(e)
  if (shortcut && shortcut === settingStore.shortcutKeyMap[ShortcutKey.ToggleToolbar]) {
    e.preventDefault()
    settingStore.showToolbar = !settingStore.showToolbar
    return
  }

  if ((e.ctrlKey || e.metaKey) && !e.altKey) {
    if (e.key.toLowerCase() === 'z' && history.value.length) {
      e.preventDefault()
      undoLastTurn()
      return
    }
    if (e.key === 'Enter' && choices.value.length) {
      e.preventDefault()
      skipCurrentTurn()
      return
    }
    return
  }

  if (e.altKey && !e.ctrlKey && !e.metaKey) {
    if (['1', '2', '3', '4'].includes(e.key) && choices.value.length) {
      const pick = choices.value[Number(e.key) - 1]
      if (pick) {
        e.preventDefault()
        quickSendChoice(pick)
      }
      return
    }
    return
  }

  if (e.ctrlKey || e.metaKey || e.altKey) return
  if (!choices.value.length) return

  if (e.key === 'Tab') {
    e.preventDefault()
    if (typingMode.value !== 'full') {
      triggerPeek()
    }
    return
  }

  if (e.key === 'Escape') {
    if (wordLookupState.visible) return
    e.preventDefault()
    resetInputState()
    return
  }

  if (e.key === 'Backspace') {
    e.preventDefault()
    if (!activeChoice.value) return
    if (wrongChar.value) {
      wrongChar.value = ''
      return
    }
    const prevIdx = stepBackSceneIndex(activeChoice.value.text, typedIndex.value, settingStore.ignoreSymbol)
    typedIndex.value = prevIdx
    isReadyToSend.value = false
    if (prevIdx === 0) {
      activeChoiceId.value = null
      wrongTip.value = ''
    }
    return
  }

  if (isReadyToSend.value && (e.key === ' ' || e.key === 'Enter')) {
    e.preventDefault()
    sendActiveChoice()
    return
  }

  // 未输入任何字母前，可用 1/2/3/4 预先瞄准某一条路线
  if (!activeChoice.value && ['1', '2', '3', '4'].includes(e.key)) {
    const pick = choices.value[Number(e.key) - 1]
    if (pick) {
      e.preventDefault()
      activeChoiceId.value = pick.id
      wrongTip.value = ''
      return
    }
  }

  if (e.key.length !== 1) return
  if (e.key === ' ') e.preventDefault()

  if (!activeChoice.value) {
    const matched = findMatchingChoiceByKey(
      choices.value,
      e.key,
      settingStore.ignoreCase,
      settingStore.ignoreSymbol
    )
    if (!matched) {
      triggerWrong(e.key, null, '按键不匹配任何一条路线的开头字母')
      return
    }
    activeChoiceId.value = matched.choice.id
    typedIndex.value = matched.nextIndex
    wrongChar.value = ''
    wrongTip.value = ''
    playKeyboardAudio()
    return
  }

  if (isReadyToSend.value) {
    triggerWrong(e.key, activeChoice.value.id, '已输完，按空格或 Enter 发送')
    return
  }

  const res = matchSceneKey(
    activeChoice.value.text,
    typedIndex.value,
    e.key,
    settingStore.ignoreCase,
    settingStore.ignoreSymbol
  )
  if (!res.ok) {
    const expectedIdx = advanceOverSymbols(activeChoice.value.text, typedIndex.value, settingStore.ignoreSymbol)
    const expected = activeChoice.value.text[expectedIdx] ?? ''
    const hiddenChar = isCharMaskedAt(
      activeChoice.value.text,
      expectedIdx,
      typingMode.value,
      isPeeking.value,
      activeChoice.value.cloze
    )
    if (expected === ' ') {
      triggerWrong(e.key, activeChoice.value.id, '此处需要空格')
    } else if (hiddenChar) {
      triggerWrong(e.key, activeChoice.value.id, '输错了，按 Tab 可偷看')
    } else {
      triggerWrong(e.key, activeChoice.value.id, `期望「${expected}」`)
    }
    return
  }

  wrongChar.value = ''
  wrongTip.value = ''
  typedIndex.value = res.nextIndex
  playKeyboardAudio()

  if (isSentenceComplete(activeChoice.value.text, res.nextIndex, settingStore.ignoreSymbol)) {
    isReadyToSend.value = true
    playCorrect()
    if (settingStore.autoNextWord) {
      sendTimer = setTimeout(() => {
        sendTimer = null
        sendActiveChoice()
      }, 320)
    }
  }
}

onMounted(async () => {
  teleportReady.value = Boolean(document.getElementById('aside-practice-tools'))
  typingMode.value = loadSceneTypingMode()
  notebook.value = loadSceneNotebook()
  window.addEventListener('keydown', onKeyDown)
  void ensureLocalWordIndex().then(() => {
    glossaryVersion.value++
  })
  try {
    scenes.value = await loadCampusScenes()
    if (scene.value) initSceneState(scene.value)
  } catch (err) {
    console.error('[practice-scene] 加载剧本失败', err)
    Toast.error('剧本加载失败，请返回重试')
  } finally {
    loading.value = false
  }
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeyDown)
  if (wrongTimer) clearTimeout(wrongTimer)
  if (sendTimer) clearTimeout(sendTimer)
  clearPeek()
  cancelWordPracticeAudio()
})
</script>

<template>
  <div class="scene-theater" v-loading="loading">
    <template v-if="scene && currentNode">
      <!-- 顶部栏 -->
      <header class="scene-header card">
        <div class="header-left">
          <button type="button" class="back-btn" @mousedown.prevent @click="router.push('/scenes')">
            <IconFluentArrowLeft16Regular />
            <span>返回</span>
          </button>
          <div class="header-title-group">
            <div class="header-title">{{ scene.title }}</div>
            <div class="header-submeta">
              <span>{{ roundText }}</span>
              <span v-if="activeTrait" class="trait-note" :title="activeTrait.hint">
                · 临场：{{ activeTrait.label }}
              </span>
            </div>
          </div>
        </div>

        <div class="header-meters">
          <div class="header-tension">
            <div class="tension-label-row">
              <span>火药味</span>
              <span>{{ tension }}%</span>
            </div>
            <Progress :percentage="tension" :stroke-width="4" :color="tensionColor" :show-text="false" />
          </div>
          <div class="header-tension">
            <div class="tension-label-row">
              <span>筹码</span>
              <span>{{ leverage }}%</span>
            </div>
            <Progress :percentage="leverage" :stroke-width="4" :color="leverageColor" :show-text="false" />
          </div>
        </div>

        <div class="header-right">
          <div class="mode-switch" role="group" aria-label="练习强度模式">
            <button
              v-for="opt in MODE_OPTIONS"
              :key="opt.value"
              type="button"
              class="mode-btn"
              :class="{ active: typingMode === opt.value }"
              :title="opt.hint"
              @mousedown.prevent
              @click="setMode(opt.value)"
            >
              {{ opt.label }}
            </button>
          </div>

          <div class="mobile-scene-tools">
            <button
              type="button"
              class="tool-btn"
              :disabled="!history.length"
              title="撤回上一轮 (Ctrl+Z)"
              @mousedown.prevent
              @click="undoLastTurn"
            >
              <span>撤回</span>
            </button>
            <button
              v-if="choices.length"
              type="button"
              class="tool-btn"
              title="跳过本轮直发 (Ctrl+Enter)"
              @mousedown.prevent
              @click="skipCurrentTurn"
            >
              <span>跳过</span>
            </button>
            <button
              type="button"
              class="tool-btn"
              title="情景与音效设置"
              @mousedown.prevent
              @click="settingDialogRef?.open(4)"
            >
              <IconFluentOptions20Regular />
            </button>
            <button type="button" class="tool-btn" title="重玩本幕" @mousedown.prevent @click="replayScene">
              <IconFluentArrowClockwise20Regular />
            </button>
          </div>
        </div>
      </header>

      <!-- 对话剧情流 -->
      <div class="scene-transcript">
        <div v-for="(turn, idx) in history" :key="`h-${idx}`" class="turn-block">
          <div class="stage-beat">{{ turn.stage }}</div>

          <div v-if="turn.npcText" class="bubble-row is-npc">
            <div class="bubble npc-bubble">
              <div class="bubble-meta">
                <span class="speaker">{{ turn.speaker || '对方' }}</span>
                <span @mousedown.prevent>
                  <VolumeIcon :simple="false" title="朗读" @click.stop="speakLine(turn.npcText)" />
                </span>
              </div>
              <div class="bubble-en en" @mousedown.prevent>
                <ClickableEnglishText
                  :text="turn.npcText"
                  :dictation="false"
                  word=""
                  :show-gloss="settingStore.sceneWordGloss"
                  :gloss-version="glossaryVersion"
                />
              </div>
              <div v-if="turn.npcCn" class="bubble-cn">{{ turn.npcCn }}</div>
              <div v-if="shouldShowLiteral(turn.npcCn, turn.npcLiteralCn)" class="literal-cn">
                <span class="literal-tag">直译</span>
                <span>{{ turn.npcLiteralCn }}</span>
              </div>
            </div>
          </div>

          <div class="bubble-row is-player">
            <div class="bubble player-bubble">
              <div class="bubble-meta">
                <span class="tone-tag" :class="`tone-${turn.choice.tone}`">
                  <span class="tone-dot"></span>
                  <span>{{ turn.choice.toneLabel }}</span>
                </span>
                <span class="meta-muted">{{ formatRegisterTag(turn.choice.registerTag) }}</span>
                <span @mousedown.prevent>
                  <VolumeIcon :simple="false" title="朗读" @click.stop="speakLine(turn.choice.text)" />
                </span>
              </div>
              <div class="bubble-en en" @mousedown.prevent>
                <ClickableEnglishText
                  :text="turn.choice.text"
                  :dictation="false"
                  word=""
                  :show-gloss="settingStore.sceneWordGloss"
                  :gloss-version="glossaryVersion"
                />
              </div>
              <div class="bubble-cn">{{ turn.choice.cn }}</div>
              <div v-if="shouldShowLiteral(turn.choice.cn, turn.choice.literalCn)" class="literal-cn">
                <span class="literal-tag">直译</span>
                <span>{{ turn.choice.literalCn }}</span>
              </div>

              <div v-if="turn.choice.tips.length" class="bubble-tips">
                <div v-for="t in turn.choice.tips" :key="t.expr" class="tip-row">
                  <div class="tip-contrast-line">
                    <div class="tip-contrast-exprs">
                      <span v-if="t.chinglish" class="tip-bad en">
                        <IconFluentDismiss16Regular class="contrast-ico" />
                        <span class="strike-text">{{ t.chinglish }}</span>
                      </span>
                      <span v-if="t.chinglish" class="tip-arrow">→</span>
                      <strong class="tip-good en">
                        <IconFluentCheckmark16Regular class="contrast-ico" />
                        <span>{{ t.expr }}</span>
                      </strong>
                    </div>
                    <button
                      type="button"
                      class="star-icon-btn"
                      :class="{ active: isStarred(t.expr) }"
                      title="收藏"
                      @mousedown.prevent
                      @click="handleToggleStar(t, turn.choice)"
                    >
                      <IconFluentStar16Filled v-if="isStarred(t.expr)" />
                      <IconFluentStar16Regular v-else />
                    </button>
                  </div>
                  <div class="tip-note">{{ t.note }}</div>
                  <div v-if="settingStore.sceneShowFormula && t.pattern" class="tip-formula-box">
                    <div class="formula-head">
                      <span class="formula-tag">公式</span>
                      <code class="formula-code en">{{ t.pattern }}</code>
                    </div>
                    <div v-if="t.patternMeaning" class="formula-meaning">{{ t.patternMeaning }}</div>
                    <div v-if="t.swaps?.length" class="formula-swaps">
                      <span class="swap-tag">套用</span>
                      <div class="swap-list">
                        <div v-for="(sw, sIdx) in t.swaps" :key="sIdx" class="swap-item">
                          <div class="swap-en-row" @mousedown.prevent>
                            <ClickableEnglishText :text="sw.en" :dictation="false" word="" class="swap-en en" />
                            <VolumeIcon :simple="true" title="朗读" @click.stop="speakLine(sw.en)" />
                          </div>
                          <div class="swap-cn">{{ sw.cn }}</div>
                        </div>
                      </div>
                    </div>
                  </div>
                  <div v-if="t.transfer" class="tip-transfer">
                    <span class="transfer-tag">举一反三</span>{{ t.transfer }}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- 当前幕状态 -->
        <div class="turn-block is-current">
          <div v-if="currentNode.stage" class="stage-beat">{{ currentNode.stage }}</div>
          <div v-if="resolvedOutcome?.ending.stage" class="stage-beat is-ending-beat">
            {{ resolvedOutcome.ending.stage }}
          </div>
          <div v-if="currentNode.npcText" class="bubble-row is-npc">
            <div class="bubble npc-bubble">
              <div class="bubble-meta">
                <span class="speaker">{{ currentNode.speaker || '对方' }}</span>
                <span @mousedown.prevent>
                  <VolumeIcon :simple="false" title="朗读" @click.stop="speakLine(currentNode.npcText)" />
                </span>
              </div>
              <div class="bubble-en en" @mousedown.prevent>
                <ClickableEnglishText
                  :text="currentNode.npcText"
                  :dictation="false"
                  word=""
                  :show-gloss="settingStore.sceneWordGloss"
                  :gloss-version="glossaryVersion"
                />
              </div>
              <div v-if="currentNode.npcCn" class="bubble-cn">{{ currentNode.npcCn }}</div>
              <div v-if="shouldShowLiteral(currentNode.npcCn, currentNode.npcLiteralCn)" class="literal-cn">
                <span class="literal-tag">直译</span>
                <span>{{ currentNode.npcLiteralCn }}</span>
              </div>
            </div>
          </div>
        </div>

        <div ref="transcriptEndRef"></div>
      </div>

      <!-- 底部打字分支输入区 -->
      <section v-if="choices.length" class="choice-dock card">
        <div class="dock-hint-row">
          <span class="dock-hint">{{ currentModeMeta.dockHint }}</span>
          <div class="dock-right-tools">
            <button
              v-if="typingMode !== 'full'"
              type="button"
              class="peek-btn"
              :class="{ active: isPeeking }"
              @mousedown.prevent
              @click="triggerPeek"
            >
              {{ isPeeking ? '显露中…' : '偷看 (Tab)' }}
            </button>
            <span v-if="wrongTip" class="dock-error">{{ wrongTip }}</span>
          </div>
        </div>

        <div class="choice-list" :class="{ 'is-wrong': wrongPulseChoiceId === '__none__', 'is-compact': choices.length >= 4 }">
          <div
            v-for="(choice, idx) in choices"
            :key="choice.id"
            class="scene-choice-card"
            :class="[
              `tone-lane-${choice.tone}`,
              activeChoiceId === choice.id && 'is-active',
              activeChoiceId && activeChoiceId !== choice.id && 'is-dimmed',
              activeChoiceId === choice.id && isReadyToSend && 'is-ready',
              wrongPulseChoiceId === choice.id && 'is-wrong',
              typingMode === 'blind' && 'is-blind-mode',
            ]"
            @mousedown.prevent
            @click="selectLaneByMouse(choice)"
          >
            <div class="choice-top">
              <div class="choice-badges">
                <span class="key-hint">{{ idx + 1 }}</span>
                <span class="tone-tag" :class="`tone-${choice.tone}`">
                  <span class="tone-dot"></span>
                  <span>{{ choice.toneLabel }}</span>
                </span>
                <span class="meta-muted">{{ formatRegisterTag(choice.registerTag) }}</span>
              </div>
              <div class="choice-right-actions" @mousedown.prevent>
                <button
                  type="button"
                  class="quick-send-btn"
                  :title="`跳过打字直接发送 (Alt+${idx + 1})`"
                  @click.stop="quickSendChoice(choice)"
                >
                  直发
                </button>
                <VolumeIcon :simple="false" title="朗读" @click.stop="speakLine(choice.text)" />
              </div>
            </div>

            <div
              class="choice-typing-line en"
              :class="{ 'is-peeking': isPeeking, 'has-gloss': choiceDisplays.get(choice.id)?.hasGloss }"
            >
              <template
                v-for="(tok, tIdx) in choiceDisplays.get(choice.id)?.tokens ?? []"
                :key="`${choice.id}-tok-${tIdx}`"
              >
                <span
                  v-if="tok.isWord"
                  class="scene-word-token"
                  :class="{
                    'is-lookupable': !tok.isMasked,
                    'has-word-gloss': !tok.isMasked && choiceDisplays.get(choice.id)?.glossMap.get(tIdx),
                  }"
                  :title="!tok.isMasked ? '点击查看词义与词根' : undefined"
                  @click="onChoiceWordClick($event, tok)"
                >
                  <span
                    v-if="!tok.isMasked && choiceDisplays.get(choice.id)?.glossMap.get(tIdx)"
                    class="scene-word-gloss"
                    aria-hidden="true"
                  >{{ choiceDisplays.get(choice.id)?.glossMap.get(tIdx) }}</span>
                  <template v-for="(item, cIdx) in tok.chars" :key="`${choice.id}-${tIdx}-${cIdx}`">
                    <span v-if="item.isCursor && !isReadyToSend && wrongChar" class="ch-wrong">{{ wrongChar }}</span>
                    <span v-if="item.isCursor && !isReadyToSend" class="ch-caret"></span>
                    <span
                      class="ch-char"
                      :class="[
                        `is-${item.state}`,
                        item.isCursor && activeChoiceId === choice.id && 'is-active-char',
                      ]"
                    >{{ item.char }}</span>
                  </template>
                </span>
                <template v-else>
                  <template v-for="(item, cIdx) in tok.chars" :key="`${choice.id}-${tIdx}-${cIdx}`">
                    <span v-if="item.isCursor && !isReadyToSend && wrongChar" class="ch-wrong">{{ wrongChar }}</span>
                    <span v-if="item.isCursor && !isReadyToSend" class="ch-caret"></span>
                    <span
                      class="ch-char"
                      :class="[
                        `is-${item.state}`,
                        item.isCursor && activeChoiceId === choice.id && 'is-active-char',
                      ]"
                    >{{ item.char }}</span>
                  </template>
                </template>
              </template>
            </div>

            <div class="choice-cn-row">
              <div class="choice-cn-stack">
                <div class="choice-cn">{{ choice.cn }}</div>
                <div v-if="shouldShowLiteral(choice.cn, choice.literalCn)" class="literal-cn">
                  <span class="literal-tag">直译</span>
                  <span>{{ choice.literalCn }}</span>
                </div>
              </div>
              <span v-if="activeChoiceId === choice.id && isReadyToSend" class="ready-pill">
                <IconFluentCheckmark16Regular class="ready-ico" />
                <span>输入完成，按空格或 Enter 发送</span>
              </span>
            </div>
          </div>
        </div>
      </section>

      <!-- 结局结算与表达复盘 -->
      <section v-else-if="resolvedOutcome" class="ending-card card">
        <div class="ending-top">
          <img
            :src="withAppBaseURL('/imgs/brand/pixel-rose.png')"
            alt=""
            aria-hidden="true"
            class="ending-rose-mark"
          />
          <span class="ending-code" :class="`badge-${resolvedOutcome.ending.badge}`">
            {{ resolvedOutcome.ending.code }} · {{ resolvedOutcome.ending.badgeLabel }}
          </span>
          <h2 class="ending-title">{{ resolvedOutcome.ending.title }}</h2>
          <span class="ending-progress">
            已解锁 {{ unlockedEndingIds.length }}/{{ scene.endingsCount }} 结局
          </span>
        </div>

        <p class="ending-summary">{{ resolvedOutcome.ending.summary }}</p>

        <div class="ending-verdict">
          <span class="verdict-tag">结局判定</span>
          <span>{{ resolvedOutcome.reason }}</span>
          <span class="verdict-stats">
            （临场：{{ activeTrait?.label ?? '默认' }} · 火药味 {{ tension }}% · 筹码 {{ leverage }}%）
          </span>
        </div>

        <div class="ending-collection">
          <span
            v-for="end in allEndings"
            :key="end.id"
            class="ending-chip"
            :class="{ unlocked: unlockedEndingIds.includes(end.id), current: end.id === resolvedOutcome.ending.id }"
          >
            <span v-if="unlockedEndingIds.includes(end.id)" class="ending-chip-dot" :class="`badge-${end.badge}`"></span>
            <span>{{ end.code }} · {{ unlockedEndingIds.includes(end.id) ? end.title : '未解锁' }}</span>
          </span>
        </div>

        <div v-if="scene.traits?.length" class="trait-replay-bar">
          <span class="trait-replay-label">换个临场变数重玩：</span>
          <button
            v-for="tr in scene.traits"
            :key="tr.id"
            type="button"
            class="trait-replay-btn"
            :class="{ active: activeTrait?.id === tr.id }"
            :title="tr.hint"
            @mousedown.prevent
            @click="replayWithTrait(tr.id)"
          >
            {{ tr.label }}
          </button>
        </div>

        <div v-if="collectedTips.length" class="review-box">
          <div class="review-header">
            <span class="review-title">本幕表达对比与举一反三</span>
            <span class="review-sub">已自动收入素材本</span>
          </div>
          <div class="review-list">
            <div v-for="entry in collectedTips" :key="entry.tip.expr" class="review-row">
              <div class="review-item-head">
                <div class="tip-contrast-exprs">
                  <span v-if="entry.tip.chinglish" class="tip-bad en">
                    <IconFluentDismiss16Regular class="contrast-ico" />
                    <span class="strike-text">{{ entry.tip.chinglish }}</span>
                  </span>
                  <span v-if="entry.tip.chinglish" class="tip-arrow">→</span>
                  <span class="review-expr en">
                    <IconFluentCheckmark16Regular class="contrast-ico" />
                    <span>{{ entry.tip.expr }}</span>
                  </span>
                </div>
                <div class="review-item-tools" @mousedown.prevent>
                  <VolumeIcon :simple="false" title="朗读" @click.stop="speakLine(entry.tip.expr)" />
                  <button
                    type="button"
                    class="star-icon-btn"
                    :class="{ active: isStarred(entry.tip.expr) }"
                    title="收藏"
                    @mousedown.prevent
                    @click="handleToggleStar(entry.tip, entry.choice)"
                  >
                    <IconFluentStar16Filled v-if="isStarred(entry.tip.expr)" />
                    <IconFluentStar16Regular v-else />
                  </button>
                </div>
              </div>
              <div class="review-note">{{ entry.tip.note }}</div>
              <div v-if="settingStore.sceneShowFormula && entry.tip.pattern" class="tip-formula-box">
                <div class="formula-head">
                  <span class="formula-tag">公式</span>
                  <code class="formula-code en">{{ entry.tip.pattern }}</code>
                </div>
                <div v-if="entry.tip.patternMeaning" class="formula-meaning">{{ entry.tip.patternMeaning }}</div>
                <div v-if="entry.tip.swaps?.length" class="formula-swaps">
                  <span class="swap-tag">套用</span>
                  <div class="swap-list">
                    <div v-for="(sw, sIdx) in entry.tip.swaps" :key="sIdx" class="swap-item">
                      <div class="swap-en-row" @mousedown.prevent>
                        <ClickableEnglishText :text="sw.en" :dictation="false" word="" class="swap-en en" />
                        <VolumeIcon :simple="true" title="朗读" @click.stop="speakLine(sw.en)" />
                      </div>
                      <div class="swap-cn">{{ sw.cn }}</div>
                    </div>
                  </div>
                </div>
              </div>
              <div v-if="entry.tip.transfer" class="tip-transfer">
                <span class="transfer-tag">举一反三</span>{{ entry.tip.transfer }}
              </div>
            </div>
          </div>
        </div>

        <div class="ending-actions">
          <BaseButton v-if="typingMode === 'full'" @click="switchModeAndReplay('cloze')">
            用挖空再刷
          </BaseButton>
          <BaseButton v-else-if="typingMode === 'cloze'" @click="switchModeAndReplay('blind')">
            挑战盲打再刷
          </BaseButton>
          <BaseButton v-else @click="replayScene">
            重玩本幕
          </BaseButton>
          <BaseButton v-if="typingMode !== 'blind'" type="info" @click="replayScene">
            换路线重玩
          </BaseButton>
          <BaseButton v-if="nextScene" type="info" :title="nextScene.title" @click="goNextScene">
            下一幕
          </BaseButton>
          <BaseButton type="info" @click="router.push('/scenes#notebook')">
            去素材本速刷
          </BaseButton>
          <BaseButton type="info" @click="router.push('/scenes')">
            返回场景
          </BaseButton>
        </div>
      </section>
    </template>

    <div v-else-if="!loading" class="card">
      <p>没有找到这个校园情景。</p>
      <BaseButton @click="router.push('/scenes')">返回场景列表</BaseButton>
    </div>

    <SettingDialog ref="settingDialogRef" type="scene" hide-trigger />

    <!-- 桌面端：功能键统一收入左侧导航栏「设置」上方，对齐文章与单词模块 -->
    <Teleport v-if="teleportReady" to="#aside-practice-tools">
      <div
        class="aside-tool-row"
        :class="{ 'is-disabled': !history.length }"
        title="撤回上一轮重选 (Ctrl+Z)"
        @mousedown.prevent
        @click="undoLastTurn"
      >
        <IconFluentArrowLeft16Regular />
        <span>撤回上轮</span>
      </div>

      <div
        class="aside-tool-row"
        :class="{ 'is-disabled': !choices.length }"
        title="跳过打字直接推进当前轮 (Ctrl+Enter)"
        @mousedown.prevent
        @click="skipCurrentTurn"
      >
        <IconFluentArrowBounce20Regular class="transform-rotate-180" />
        <span>跳过本轮</span>
      </div>

      <div
        class="aside-tool-row"
        :class="{ 'is-active': isPeeking, 'is-disabled': typingMode === 'full' || !choices.length }"
        title="挖空/盲打时临时偷看 2.5 秒 (Tab)"
        @mousedown.prevent
        @click="triggerPeek"
      >
        <IconFluentEye16Regular />
        <span>偷看原句</span>
      </div>

      <div
        class="aside-tool-row"
        :class="{ 'is-active': settingStore.sceneWordGloss }"
        title="开关英文内容词浅色微注"
        @mousedown.prevent
        @click="settingStore.sceneWordGloss = !settingStore.sceneWordGloss"
      >
        <IconFluentTextAlignLeft16Regular />
        <span>词注</span>
      </div>

      <div
        class="aside-tool-row"
        :class="{ 'is-active': settingStore.sceneLiteralTrans }"
        title="开关意译与字面直译双语对照"
        @mousedown.prevent
        @click="settingStore.sceneLiteralTrans = !settingStore.sceneLiteralTrans"
      >
        <IconPhTranslate v-if="settingStore.sceneLiteralTrans" />
        <IconFluentTranslateOff16Regular v-else />
        <span>直译</span>
      </div>

      <div
        class="aside-tool-row"
        :class="{ 'is-active': settingStore.sceneShowFormula }"
        title="开关可泛化句式骨架与换词套用"
        @mousedown.prevent
        @click="settingStore.sceneShowFormula = !settingStore.sceneShowFormula"
      >
        <IconFluentSparkle20Regular />
        <span>公式</span>
      </div>

      <div
        class="aside-tool-row"
        :class="{ 'is-active': settingStore.sceneAutoSpeak }"
        title="开关每轮自动朗读对方台词"
        @mousedown.prevent
        @click="settingStore.sceneAutoSpeak = !settingStore.sceneAutoSpeak"
      >
        <IconClarityVolumeUpLine />
        <span>{{ settingStore.sceneAutoSpeak ? '自动朗读' : '静音模式' }}</span>
      </div>

      <div
        class="aside-tool-row"
        title="情景设置（微注 / 直译 / 公式 / 朗读）"
        @mousedown.prevent
        @click="settingDialogRef?.open(4)"
      >
        <IconFluentOptions20Regular />
        <span>情景设置</span>
      </div>

      <div
        class="aside-tool-row"
        title="重玩本幕"
        @mousedown.prevent
        @click="replayScene"
      >
        <IconFluentArrowClockwise20Regular />
        <span>重玩本幕</span>
      </div>
    </Teleport>

    <!-- 桌面端：右侧竖排情景进度与回退条（按 Ctrl+B 可显隐） -->
    <div
      v-if="scene && currentNode"
      class="right-progress-rail"
      :class="{ 'is-hidden': !settingStore.showToolbar }"
    >
      <div class="rail-stat">
        <div class="rail-count">{{ roundText }}</div>
      </div>

      <div class="rail-segments" role="navigation" aria-label="情景轮次进度条">
        <button
          v-for="segIdx in scene.maxTurns"
          :key="`seg-${segIdx}`"
          type="button"
          class="rail-seg"
          :class="{
            'is-done': segIdx - 1 < history.length,
            'is-current': !resolvedOutcome && segIdx - 1 === history.length,
            'is-pending': segIdx - 1 > history.length || (resolvedOutcome && segIdx - 1 >= history.length),
            [`tone-${history[segIdx - 1]?.choice.tone ?? ''}`]: segIdx - 1 < history.length,
          }"
          :disabled="segIdx - 1 >= history.length"
          :title="
            segIdx - 1 < history.length
              ? `第 ${segIdx} 轮（${history[segIdx - 1]?.choice.toneLabel}）· 点击退回重选`
              : !resolvedOutcome && segIdx - 1 === history.length
                ? `正在第 ${segIdx} 轮`
                : `第 ${segIdx} 轮（待解锁）`
          "
          @mousedown.prevent
          @click="rewindToTurn(segIdx - 1)"
        ></button>
      </div>

      <div class="rail-meters-mini">
        <span :style="{ color: tensionColor }" title="当前火药味">火{{ tension }}</span>
        <span :style="{ color: leverageColor }" title="当前主动筹码">筹{{ leverage }}</span>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.scene-theater {
  --scene-bad: #b84a4a;
  --scene-good: #1d6f42;
  --scene-calm: #0f766e;
  --scene-sarcastic: #b45309;
  --scene-firm: #c2410c;
  --scene-profane: #991b1b;
  --scene-standoff: #475569;
  --scene-star: #d97706;
  --scene-transfer: #3b6ea5;

  width: 100%;
  max-width: 56rem;
  margin: 0 auto;
  padding: 1rem 1.25rem 2.5rem;
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
  box-sizing: border-box;
}

:global(html.dark) .scene-theater {
  --scene-bad: #e07a7a;
  --scene-good: #52b788;
  --scene-calm: #5eead4;
  --scene-sarcastic: #f59e0b;
  --scene-firm: #fb923c;
  --scene-profane: #f87171;
  --scene-standoff: #94a3b8;
  --scene-star: #fbbf24;
  --scene-transfer: #7aa7d9;
}

.scene-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem 1rem;
  padding: 0.72rem 1.1rem;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.back-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  border: 1px solid var(--color-item-border);
  background: var(--color-second);
  color: var(--color-main-text);
  padding: 0.26rem 0.6rem;
  border-radius: 0.4rem;
  font-size: 0.8rem;
  cursor: pointer;

  &:hover {
    border-color: var(--color-main-text);
  }
}

.header-title-group {
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
}

.header-title {
  font-size: 1rem;
  font-weight: 700;
  color: var(--color-main-text);
}

.header-submeta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.28rem;
  font-size: 0.74rem;
  color: var(--color-sub-text);
}

.trait-note {
  cursor: help;
}

.header-meters {
  display: flex;
  align-items: center;
  gap: 0.85rem;
  flex: 1;
  min-width: 11.5rem;
  max-width: 17.5rem;
}

.header-tension {
  flex: 1;
  min-width: 4.8rem;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.tension-label-row {
  display: flex;
  justify-content: space-between;
  font-size: 0.74rem;
  color: var(--color-sub-text);
}

.header-right {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.45rem;
}

.mode-switch {
  display: inline-flex;
  align-items: center;
  padding: 0.14rem;
  border-radius: 0.45rem;
  border: 1px solid var(--color-item-border);
  background: var(--color-second);
}

.mode-btn {
  border: none;
  background: transparent;
  color: var(--color-sub-text);
  padding: 0.2rem 0.55rem;
  border-radius: 0.32rem;
  font-size: 0.76rem;
  cursor: pointer;
  transition: color 0.15s ease, background-color 0.15s ease;

  &:hover {
    color: var(--color-main-text);
  }

  &.active {
    background: var(--color-card-bg);
    color: var(--color-main-text);
    font-weight: 600;
  }
}

.tool-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.28rem;
  border: 1px solid var(--color-item-border);
  background: transparent;
  color: var(--color-sub-text);
  padding: 0.24rem 0.56rem;
  border-radius: 0.4rem;
  font-size: 0.76rem;
  cursor: pointer;

  &:hover,
  &.active {
    color: var(--color-main-text);
    border-color: var(--color-main-text);
  }
}

.scene-transcript {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
}

.turn-block {
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
}

.stage-beat {
  align-self: center;
  max-width: 44rem;
  padding: 0.38rem 0.85rem;
  border-radius: 0.45rem;
  background: var(--color-second);
  color: var(--color-font-2);
  font-size: 0.84rem;
  line-height: 1.55;
  text-align: center;
}

.bubble-row {
  display: flex;

  &.is-npc {
    justify-content: flex-start;
  }

  &.is-player {
    justify-content: flex-end;
  }
}

.bubble {
  max-width: 85%;
  padding: 0.75rem 1rem;
  border-radius: 0.65rem;
  display: flex;
  flex-direction: column;
  gap: 0.28rem;
}

.npc-bubble {
  background: var(--color-card-bg);
  border: 1px solid var(--color-item-border);
}

.player-bubble {
  background: var(--color-second);
  border: 1px solid var(--color-item-border);
}

.bubble-meta {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.75rem;
  color: var(--color-sub-text);
}

.speaker {
  font-weight: 600;
  color: var(--color-main-text);
}

.tone-tag {
  display: inline-flex;
  align-items: center;
  gap: 0.28rem;
  font-size: 0.74rem;
  font-weight: 600;
  background: transparent;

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

.meta-muted {
  font-size: 0.74rem;
  color: var(--color-sub-text);
}

.bubble-en {
  font-size: 1.04rem;
  line-height: 1.5;
  font-weight: 500;
  color: var(--color-main-text);
}

.bubble-cn {
  font-size: 0.85rem;
  color: var(--color-font-2);
}

.literal-cn {
  display: flex;
  align-items: baseline;
  gap: 0.35rem;
  font-size: 0.77rem;
  line-height: 1.45;
  color: var(--color-sub-text);
  margin-top: 0.08rem;
}

.literal-tag {
  flex-shrink: 0;
  font-size: 0.68rem;
  font-weight: 600;
  padding: 0.02rem 0.3rem;
  border-radius: 0.25rem;
  border: 1px solid var(--color-line);
  background: var(--color-third);
  color: var(--color-sub-text);
}

.bubble-tips {
  margin-top: 0.35rem;
  display: flex;
  flex-direction: column;
}

.tip-row {
  padding-top: 0.45rem;
  margin-top: 0.45rem;
  border-top: 1px solid var(--color-line);
  display: flex;
  flex-direction: column;
  gap: 0.18rem;
  font-size: 0.78rem;
}

.tip-contrast-line {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.5rem;
}

.tip-contrast-exprs {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.25rem 0.48rem;
}

.contrast-ico {
  flex-shrink: 0;
  width: 0.85em;
  height: 0.85em;
}

.tip-bad {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  color: var(--scene-bad);
  font-size: 0.8rem;

  .strike-text {
    text-decoration: line-through;
  }
}

.tip-arrow {
  color: var(--color-sub-text);
  font-size: 0.76rem;
}

.tip-good {
  display: inline-flex;
  align-items: center;
  gap: 0.22rem;
  color: var(--scene-good);
  font-weight: 700;
  font-size: 0.88rem;
}

.tip-note {
  color: var(--color-font-2);
  line-height: 1.45;
}

.tip-transfer {
  color: var(--color-font-2);
  font-size: 0.76rem;
  line-height: 1.45;
}

.tip-formula-box {
  margin-top: 0.25rem;
  margin-bottom: 0.15rem;
  padding: 0.45rem 0.65rem;
  border-radius: 0.45rem;
  background: var(--color-card-bg);
  border: 1px dashed var(--color-line);
  display: flex;
  flex-direction: column;
  gap: 0.22rem;
  font-size: 0.76rem;
}

.formula-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.36rem;
}

.formula-tag,
.swap-tag {
  flex-shrink: 0;
  font-size: 0.68rem;
  font-weight: 700;
  padding: 0.03rem 0.34rem;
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
  line-height: 1.46;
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
  gap: 0.2rem;
}

.swap-item {
  display: flex;
  flex-direction: column;
  gap: 0.02rem;
}

.swap-en-row {
  display: flex;
  align-items: center;
  gap: 0.32rem;
  flex-wrap: wrap;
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
  margin-right: 0.38rem;
}

.star-icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.6rem;
  height: 1.6rem;
  padding: 0;
  border: none;
  border-radius: 0.35rem;
  background: transparent;
  color: var(--color-sub-text);
  cursor: pointer;
  flex-shrink: 0;
  transition: color 0.15s ease, background-color 0.15s ease;

  &:hover {
    color: var(--color-main-text);
    background: var(--color-third);
  }

  &.active {
    color: var(--scene-star);
  }
}

.choice-dock {
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
  padding: 0.9rem 1.05rem;
}

.dock-hint-row {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 0.4rem 0.75rem;
  font-size: 0.76rem;
}

.dock-hint {
  color: var(--color-sub-text);
}

.dock-right-tools {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  flex-wrap: wrap;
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

.dock-error {
  color: var(--scene-bad);
  font-weight: 600;
}

.choice-list {
  display: flex;
  flex-direction: column;
  gap: 0.55rem;

  &.is-compact {
    gap: 0.42rem;

    .scene-choice-card {
      padding: 0.56rem 0.88rem;
      gap: 0.24rem;
    }

    .choice-typing-line {
      font-size: 1rem;
      line-height: 1.42;

      &.has-gloss {
        line-height: 2.25;
        padding-top: 0.22rem;
      }
    }
  }

  &.is-wrong {
    animation: shake 0.45s cubic-bezier(0.36, 0.07, 0.19, 0.97) both;
  }
}

.scene-choice-card {
  border: 1px solid var(--color-item-border);
  border-left-width: 3px;
  background: var(--color-second);
  border-radius: 0.6rem;
  padding: 0.75rem 0.95rem;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  cursor: pointer;
  transition:
    border-color 0.18s ease,
    opacity 0.18s ease,
    background-color 0.18s ease;

  &.tone-lane-calm {
    border-left-color: color-mix(in srgb, var(--scene-calm) 38%, var(--color-item-border));

    &:hover,
    &.is-active {
      border-left-color: var(--scene-calm);
    }
  }

  &.tone-lane-sarcastic {
    border-left-color: color-mix(in srgb, var(--scene-sarcastic) 38%, var(--color-item-border));

    &:hover,
    &.is-active {
      border-left-color: var(--scene-sarcastic);
    }
  }

  &.tone-lane-firm {
    border-left-color: color-mix(in srgb, var(--scene-firm) 42%, var(--color-item-border));

    &:hover,
    &.is-active {
      border-left-color: var(--scene-firm);
    }
  }

  &.tone-lane-profane {
    border-left-color: color-mix(in srgb, var(--scene-profane) 46%, var(--color-item-border));

    &:hover,
    &.is-active {
      border-left-color: var(--scene-profane);
    }
  }

  &:hover {
    border-top-color: var(--color-font-2);
    border-right-color: var(--color-font-2);
    border-bottom-color: var(--color-font-2);
  }

  &.is-active {
    border-top-color: var(--color-main-text);
    border-right-color: var(--color-main-text);
    border-bottom-color: var(--color-main-text);
    background: var(--color-card-bg);
  }

  &.is-ready {
    border-top-color: var(--scene-good);
    border-right-color: var(--scene-good);
    border-bottom-color: var(--scene-good);
  }

  &.is-dimmed {
    opacity: 0.5;
  }

  &.is-wrong {
    border-color: var(--scene-bad);
    animation: shake 0.45s cubic-bezier(0.36, 0.07, 0.19, 0.97) both;
  }

  &.is-blind-mode .choice-cn {
    color: var(--color-main-text);
    font-weight: 600;
    font-size: 0.92rem;
  }
}

.choice-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.choice-right-actions {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

.quick-send-btn {
  border: 1px solid var(--color-item-border);
  background: transparent;
  color: var(--color-sub-text);
  padding: 0.08rem 0.42rem;
  border-radius: 0.3rem;
  font-size: 0.7rem;
  line-height: 1.4;
  cursor: pointer;
  transition: color 0.15s ease, border-color 0.15s ease, background-color 0.15s ease;

  &:hover {
    color: var(--color-main-text);
    border-color: var(--color-select-bg);
    background: var(--color-third);
  }
}

.choice-badges {
  display: flex;
  align-items: center;
  gap: 0.48rem;
}

.key-hint {
  width: 1.2rem;
  height: 1.2rem;
  border-radius: 0.25rem;
  border: 1px solid var(--color-item-border);
  font-size: 0.72rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--color-sub-text);
}

.choice-typing-line {
  font-family: var(--word-font-family);
  font-size: 1.08rem;
  line-height: 1.55;
  word-break: break-word;

  &.has-gloss {
    line-height: 2.35;
    padding-top: 0.25rem;
  }

  &.is-peeking .ch-char.is-visible {
    background: var(--color-third);
    border-radius: 2px;
  }
}

.scene-word-token {
  position: relative;
  display: inline-block;
  line-height: 1.25;
  border-radius: 0.18rem;
  transition: background-color 0.15s ease;

  &.is-lookupable {
    cursor: pointer;

    &:hover {
      background: color-mix(in srgb, var(--color-select-bg) 16%, transparent);

      .scene-word-gloss {
        opacity: 0.92;
      }
    }
  }
}

.scene-word-gloss {
  position: absolute;
  left: 50%;
  bottom: calc(100% + 0.06rem);
  transform: translateX(-50%);
  font-family: var(--font-family);
  font-size: 0.66rem;
  font-weight: 400;
  line-height: 1.1;
  white-space: nowrap;
  max-width: 6.5rem;
  overflow: hidden;
  text-overflow: ellipsis;
  color: var(--color-sub-text);
  opacity: 0.62;
  pointer-events: none;
  user-select: none;
  transition: opacity 0.15s ease;
}

.ch-char {
  &.is-typed {
    color: rgb(22, 163, 74);
    font-weight: 600;
  }

  &.is-visible {
    color: var(--color-main-text);
  }

  &.is-masked {
    color: var(--color-sub-text);
    opacity: 0.75;
    padding: 0 0.04em;
  }

  &.is-hint-first {
    color: var(--color-main-text);
    font-weight: 600;
  }

  &.is-active-char:not(.is-masked) {
    color: var(--color-main-text);
    text-decoration: underline;
    text-underline-offset: 4px;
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

.choice-cn-row {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 0.5rem;
}

.choice-cn-stack {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
}

.choice-cn {
  font-size: 0.84rem;
  color: var(--color-font-2);
}

.ready-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.22rem;
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--scene-good);
}

.ready-ico {
  width: 0.9em;
  height: 0.9em;
}

.ending-card {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
}

.ending-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.55rem;
}

.ending-rose-mark {
  width: 20px;
  height: 20px;
  object-fit: contain;
  image-rendering: pixelated;
  flex-shrink: 0;
}

.ending-code {
  font-size: 0.74rem;
  font-weight: 600;
  padding: 0.12rem 0.5rem;
  border-radius: 0.35rem;
  border: 1px solid var(--color-item-border);
  background: transparent;
  color: var(--color-main-text);

  &.badge-win {
    color: var(--scene-calm);
    border-color: color-mix(in srgb, var(--scene-calm) 45%, var(--color-item-border));
  }

  &.badge-pyrrhic {
    color: var(--scene-sarcastic);
    border-color: color-mix(in srgb, var(--scene-sarcastic) 45%, var(--color-item-border));
  }

  &.badge-standoff {
    color: var(--scene-standoff);
    border-color: color-mix(in srgb, var(--scene-standoff) 45%, var(--color-item-border));
  }

  &.badge-bitter {
    color: var(--scene-firm);
    border-color: color-mix(in srgb, var(--scene-firm) 45%, var(--color-item-border));
  }

  &.badge-backfire {
    color: var(--scene-profane);
    border-color: color-mix(in srgb, var(--scene-profane) 45%, var(--color-item-border));
  }
}

.ending-title {
  margin: 0;
  font-size: 1.15rem;
  font-weight: 700;
  color: var(--color-main-text);
}

.ending-progress {
  margin-left: auto;
  font-size: 0.8rem;
  color: var(--color-sub-text);
}

.ending-summary {
  margin: 0;
  font-size: 0.9rem;
  line-height: 1.55;
  color: var(--color-font-2);
}

.ending-verdict {
  font-size: 0.8rem;
  line-height: 1.5;
  color: var(--color-font-2);
  padding: 0.48rem 0.72rem;
  border-radius: 0.45rem;
  background: var(--color-second);
  border: 1px solid var(--color-line);
}

.verdict-tag {
  font-weight: 700;
  color: var(--color-main-text);
  margin-right: 0.42rem;
}

.verdict-stats {
  color: var(--color-sub-text);
}

.ending-collection {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.ending-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
  font-size: 0.75rem;
  padding: 0.18rem 0.52rem;
  border-radius: 0.35rem;
  border: 1px solid var(--color-item-border);
  color: var(--color-sub-text);

  &.unlocked {
    color: var(--color-font-2);
    background: var(--color-second);
  }

  &.current {
    border-color: var(--color-main-text);
    color: var(--color-main-text);
    font-weight: 600;
  }
}

.ending-chip-dot {
  width: 6px;
  height: 6px;
  border-radius: 999px;
  flex-shrink: 0;

  &.badge-win {
    background: var(--scene-calm);
  }

  &.badge-pyrrhic {
    background: var(--scene-sarcastic);
  }

  &.badge-standoff {
    background: var(--scene-standoff);
  }

  &.badge-bitter {
    background: var(--scene-firm);
  }

  &.badge-backfire {
    background: var(--scene-profane);
  }
}

.trait-replay-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.76rem;
}

.trait-replay-label {
  color: var(--color-sub-text);
}

.trait-replay-btn {
  border: 1px solid var(--color-item-border);
  background: transparent;
  color: var(--color-font-2);
  padding: 0.15rem 0.5rem;
  border-radius: 999px;
  font-size: 0.74rem;
  cursor: pointer;

  &:hover,
  &.active {
    border-color: var(--color-main-text);
    color: var(--color-main-text);
  }
}

.review-box {
  padding-top: 0.65rem;
  border-top: 1px solid var(--color-line);
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}

.review-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.5rem;
}

.review-title {
  font-size: 0.88rem;
  font-weight: 700;
  color: var(--color-main-text);
}

.review-sub {
  font-size: 0.76rem;
  color: var(--color-sub-text);
}

.review-list {
  display: flex;
  flex-direction: column;
}

.review-row {
  border-top: 1px solid var(--color-line);
  padding: 0.68rem 0;
  background: transparent;
  display: flex;
  flex-direction: column;
  gap: 0.24rem;
  font-size: 0.82rem;

  &:first-child {
    border-top: none;
    padding-top: 0.25rem;
  }
}

.review-item-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.5rem;
}

.review-item-tools {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  flex-shrink: 0;
}

.review-expr {
  display: inline-flex;
  align-items: center;
  gap: 0.22rem;
  font-weight: 700;
  color: var(--scene-good);
  font-size: 0.94rem;
}

.review-note {
  color: var(--color-font-2);
  line-height: 1.48;
}

.ending-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
  padding-top: 0.35rem;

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

.mobile-scene-tools {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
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

  &.is-disabled {
    opacity: 0.42;
    pointer-events: none;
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
  gap: 0.5rem;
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
  line-height: 1.2;
}

.rail-count {
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
  color: var(--color-font-2);
  opacity: 0.82;
}

.rail-segments {
  display: flex;
  flex-direction: column;
  gap: 0.32rem;
  padding: 0.25rem 0;
}

.rail-seg {
  width: 7px;
  height: 26px;
  padding: 0;
  border: none;
  border-radius: 999px;
  background: var(--color-third);
  transition:
    transform 0.15s ease,
    background-color 0.15s ease,
    opacity 0.15s ease;

  &.is-done {
    cursor: pointer;
    background: var(--color-select-bg);

    &.tone-calm {
      background: var(--scene-calm);
    }

    &.tone-sarcastic {
      background: var(--scene-sarcastic);
    }

    &.tone-firm {
      background: var(--scene-firm);
    }

    &.tone-profane {
      background: var(--scene-profane);
    }

    &:hover {
      transform: scaleX(1.35);
    }
  }

  &.is-current {
    cursor: default;
    background: var(--color-main-text);
  }

  &.is-pending {
    cursor: default;
    opacity: 0.45;
  }
}

.rail-meters-mini {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.1rem;
  font-size: 0.66rem;
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

@media (min-width: 769px) {
  .mobile-scene-tools {
    display: none;
  }
}

@media (max-width: 768px) {
  .right-progress-rail {
    display: none;
  }
}
</style>
