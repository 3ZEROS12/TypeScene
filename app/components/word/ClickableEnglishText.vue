<script setup lang="ts">
import { isHighlightToken, splitEnglishText } from '@/core/utils/wordLookup.ts'
import { buildSceneGlossMap } from '@/core/utils/articleGlossary.ts'
import { lookupWord } from '@/core/hooks/useWordLookup.ts'
import { usePlayWordAudio } from '@/core/hooks/sound.ts'
import { computed } from 'vue'

interface IProps {
  text: string
  dictation: boolean
  highLight?: boolean
  word: string
  showGloss?: boolean
  glossVersion?: number
}

const props = withDefaults(defineProps<IProps>(), {
  text: '',
  dictation: false,
  highLight: true,
  word: '',
  showGloss: false,
  glossVersion: 0,
})

const playWordAudio = usePlayWordAudio()

const tokens = computed(() => splitEnglishText(props.text))

const glossMap = computed(() => {
  void props.glossVersion
  if (!props.showGloss) return new Map<number, string>()
  return buildSceneGlossMap(tokens.value)
})

function onWordClick(e: MouseEvent, token: string) {
  lookupWord(e, token, playWordAudio)
}

/** 与 SentenceHightLightWord 一致：仅目标词（含变形）应用高亮 / 默写遮罩 */
function tokenClass(token: string, index: number) {
  const classes = ['clickable-word']
  if (props.showGloss && glossMap.value.has(index)) {
    classes.push('has-inline-gloss')
  }
  if (props.word && isHighlightToken(token, props.word)) {
    if (props.highLight) classes.push('highlight-word')
    if (props.dictation) classes.push('word-shadow')
  }
  return classes.join(' ')
}
</script>

<template>
  <span class="clickable-english-text" :class="{ 'has-gloss': props.showGloss && glossMap.size > 0 }">
    <template v-for="(token, index) in tokens" :key="index">
      <span v-if="token.isWord" :class="tokenClass(token.text, index)" @click="onWordClick($event, token.text)">
        <span v-if="props.showGloss && glossMap.get(index)" class="inline-word-gloss" aria-hidden="true">{{
          glossMap.get(index)
        }}</span>
        <span>{{ token.text }}</span>
      </span>
      <span v-else>{{ token.text }}</span>
    </template>
  </span>
</template>

<style scoped lang="scss">
.clickable-english-text.has-gloss {
  display: inline-block;
  line-height: 2.35;
  padding-top: 0.25rem;
}

.clickable-word {
  position: relative;
  display: inline-block;
  line-height: 1.25;
  cursor: pointer;
  border-radius: 0.15rem;
  transition: background-color 0.15s ease;

  &:hover {
    background: color-mix(in srgb, var(--color-select-bg) 18%, transparent);

    .inline-word-gloss {
      opacity: 0.92;
    }
  }
}

.inline-word-gloss {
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
</style>
