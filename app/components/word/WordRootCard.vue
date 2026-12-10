<script setup lang="ts">
/**
 * WordRootCard — 与原版 TypeWords 风格一致的极简平铺「说文解字」区块
 *
 * 将语素拆解、核心画面、溯源逻辑、易混辨析与同组词直接平铺在同一区块内，
 * 不设卡片外框或二级点击折叠，复用原版分割线、左栏标签与 ClickableWord 交互。
 */
import { computed } from 'vue'
import ClickableWord from '@/components/word/ClickableWord.vue'
import { ROOT_SOURCE_META } from '@/core/utils/wordRoots.ts'
import type { ResolvedWordRoot, RootFamilyMember } from '@/core/utils/wordRoots.ts'

const THEME_PEER_CAP = 6

const props = defineProps<{
  wordRoot: ResolvedWordRoot
  isCrossBook?: boolean
  showBreakdown: boolean
  showGroup: boolean
}>()

const sourceMeta = computed(() => ROOT_SOURCE_META[props.wordRoot.source])

const originText = computed(() => {
  const current = props.wordRoot
  const primary = current.primaryRoot
  let baseText = ''
  if (primary) {
    const secondary = current.secondaryRoot
    const origin = primary.origin ? `（${primary.origin}）` : ''
    const secondaryPart = secondary ? ` / ${secondary.forms} = ${secondary.meaning}` : ''
    baseText = `词根 ${primary.forms}${origin} = ${primary.meaning}${secondaryPart}`
  } else if (current.source === 'affix' && current.familyTitle) {
    baseText = current.familyTitle
  } else {
    baseText = sourceMeta.value.sourceBadge
  }

  if (current.base) {
    const baseLower = current.base.toLowerCase()
    const inParts = current.parts.some(
      p => p.t.replace(/^-|-$/g, '').toLowerCase() === baseLower
    )
    if (!inParts) {
      baseText += ` · 源自 ${current.base}`
    }
  }
  return baseText
})

const extraLogic = computed(() => {
  const { logic, idea, parts } = props.wordRoot
  if (!logic || logic === idea) return ''
  if (!parts.length) {
    // 无语素行时，若已直接把 logic 作为主内容展示则不再复读
    if (!idea) return ''
    return logic.startsWith(idea)
      ? logic.slice(idea.length).replace(/^[，,：:；;。\s]+/, '')
      : logic
  }
  if (/^由核心词\s/.test(logic) || logic.includes(' + ')) return ''
  return logic
})

const memoryHook = computed(() => {
  const { note, idea, primaryRoot } = props.wordRoot
  const candidate = note || (!idea ? primaryRoot?.tip : '') || ''
  return candidate && candidate !== idea ? candidate : ''
})

const visibleThemePeers = computed<RootFamilyMember[]>(() =>
  props.wordRoot.themePeers.slice(0, THEME_PEER_CAP)
)

const shortThemeLabel = computed(() => {
  const title = props.wordRoot.theme?.title?.replace(/^说文解字\s*·\s*/, '')
  return title ? `同主题 · ${title}` : '同主题'
})
</script>

<template>
  <div class="word-root-section">
    <div class="line-white my-2"></div>
    <div class="flex">
      <div class="label">构词</div>
      <div class="rc-body flex-1 min-w-0">
        <!-- 1. 拆解与溯源行 -->
        <template v-if="showBreakdown">
          <div v-if="wordRoot.parts.length" class="rc-line rc-morpheme-line">
            <span class="rc-morphemes">
              <template v-for="(part, index) in wordRoot.parts" :key="`${part.t}-${index}`">
                <span v-if="index > 0" class="rc-plus">+</span>
                <span class="rc-seg">
                  <span class="en rc-seg-t" :class="{ 'is-root': part.k === 'r' }">{{ part.t }}</span>
                  <span v-if="part.m" class="rc-seg-m">{{ part.m }}</span>
                </span>
              </template>
            </span>
            <span v-if="originText" class="rc-dot">·</span>
            <span v-if="originText" class="rc-muted">{{ originText }}</span>
          </div>

          <div v-else-if="wordRoot.idea || wordRoot.logic" class="rc-line">
            <span class="rc-sub-label">{{ sourceMeta.sourceBadge }}：</span>
            <span class="rc-main">{{ wordRoot.idea || wordRoot.logic }}</span>
          </div>

          <!-- 2. 核心画面 / 补充逻辑 / 记忆贴士 -->
          <div v-if="wordRoot.parts.length && wordRoot.idea" class="rc-main">
            {{ wordRoot.idea }}
          </div>
          <div v-if="extraLogic" class="rc-sub-text">{{ extraLogic }}</div>
          <div v-if="memoryHook" class="rc-hook">{{ memoryHook }}</div>

          <!-- 3. 易混辨析行 -->
          <div v-if="wordRoot.cmp.length" class="rc-line rc-inline-group">
            <span class="rc-sub-label">辨析</span>
            <template v-for="(item, index) in wordRoot.cmp" :key="item.w">
              <span v-if="index > 0" class="rc-dot">·</span>
              <span class="rc-cmp-item" @mousedown.prevent>
                <ClickableWord class="en font-medium" :word="item.w" />
                <span class="rc-muted">（{{ item.diff }}）</span>
              </span>
            </template>
          </div>
        </template>

        <!-- 4. 同组词行（同根 / 同源 / 词族 / 合成） -->
        <div v-if="showGroup && wordRoot.family.length" class="rc-line rc-inline-group">
          <span class="rc-sub-label" :class="sourceMeta.pillClass">{{ sourceMeta.shortLabel }}</span>
          <template v-for="(item, index) in wordRoot.family" :key="`f-${item.w}`">
            <span v-if="index > 0" class="rc-dot">·</span>
            <span class="rc-peer" @mousedown.prevent>
              <ClickableWord class="en rc-peer-w" :word="item.w" />
              <span v-if="item.c" class="rc-peer-cn">{{ item.c }}</span>
            </span>
          </template>
        </div>

        <!-- 5. 同主题关联词行 -->
        <div v-if="showGroup && visibleThemePeers.length" class="rc-line rc-inline-group">
          <span class="rc-sub-label">{{ shortThemeLabel }}</span>
          <template v-for="(item, index) in visibleThemePeers" :key="`t-${item.w}`">
            <span v-if="index > 0" class="rc-dot">·</span>
            <span class="rc-peer" @mousedown.prevent>
              <ClickableWord class="en rc-peer-w" :word="item.w" />
              <span v-if="item.c" class="rc-peer-cn">{{ item.c }}</span>
            </span>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.word-root-section {
  width: 100%;

  .label {
    width: 7rem;
    padding-top: 0.15rem;
    flex-shrink: 0;
  }
}

.rc-body {
  display: flex;
  flex-direction: column;
  gap: 0.28rem;
  line-height: 1.55;
}

.rc-line {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.15rem 0.35rem;
}

.rc-morphemes {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.2rem 0.25rem;
}

.rc-seg {
  display: inline-flex;
  align-items: baseline;
  gap: 0.2rem;
  padding: 0 0.32rem;
  border-radius: 0.25rem;
  border: 1px solid color-mix(in srgb, var(--color-item-border) 80%, transparent);
  background: transparent;
}

.rc-seg-t {
  font-size: 0.88rem;
  font-weight: 600;
  color: var(--color-main-text);

  &.is-root {
    color: var(--color-link);
  }
}

.rc-seg-m {
  font-size: 0.78rem;
  color: var(--color-font-2);
  opacity: 0.88;
}

.rc-plus {
  color: var(--color-font-2);
  opacity: 0.55;
  font-size: 0.82rem;
}

.rc-dot {
  color: var(--color-font-2);
  opacity: 0.45;
  font-size: 0.8rem;
  user-select: none;
}

.rc-main {
  font-size: 0.92rem;
  color: var(--color-main-text);
  word-break: break-word;
}

.rc-sub-text {
  font-size: 0.86rem;
  color: var(--color-font-2);
  opacity: 0.9;
  word-break: break-word;
}

.rc-hook {
  font-size: 0.82rem;
  color: var(--color-font-2);
  opacity: 0.78;
  word-break: break-word;
}

.rc-muted {
  font-size: 0.8rem;
  color: var(--color-font-2);
  opacity: 0.82;
}

.rc-sub-label {
  flex-shrink: 0;
  font-size: 0.76rem;
  font-weight: 600;
  color: var(--color-font-2);
  opacity: 0.8;
  margin-right: 0.1rem;

  &.is-cognate {
    color: #b45309;
    opacity: 0.9;
  }

  &.is-affix {
    color: #0f766e;
    opacity: 0.9;
  }

  &.is-compound {
    color: #6d28d9;
    opacity: 0.9;
  }
}

:global(html.dark) .rc-sub-label {
  &.is-cognate {
    color: #f59e0b;
  }

  &.is-affix {
    color: #5eead4;
  }

  &.is-compound {
    color: #c4b5fd;
  }
}

.rc-cmp-item,
.rc-peer {
  display: inline-flex;
  align-items: baseline;
  gap: 0.22rem;
}

.rc-peer-w {
  font-weight: 500;
  color: var(--color-main-text);
}

.rc-peer-cn {
  font-size: 0.76rem;
  color: var(--color-font-2);
  opacity: 0.78;
}

@media (max-width: 768px) {
  .word-root-section .label {
    @apply w-unset mr-2;
  }
}
</style>
