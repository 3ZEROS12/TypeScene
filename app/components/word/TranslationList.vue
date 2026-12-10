<script setup lang="ts">
import type { Word } from '@/core/types'
import { computed, ref, watch } from 'vue'
import { useSettingStore } from '@/core/stores/setting.ts'
import SentenceHightLightWord from './SentenceHightLightWord.vue'

interface TranEntry {
  pos?: string
  cn: string
  frequency?: number
}

const props = withDefaults(
  defineProps<{
    word: Word
    showFull: boolean
    posSpace?: boolean // 词性是否需要固定占位
    collapsible?: boolean // 是否默认折叠次要/低频释义
    coreOnly?: boolean // 仅展示最精炼核心释义（用于4选1选项等紧凑场景）
  }>(),
  {
    posSpace: true,
    collapsible: false,
    coreOnly: false,
  }
)

const emit = defineEmits<{
  toggle: [expanded: boolean]
}>()

const settingStore = useSettingStore()
const expanded = ref(false)

watch(
  () => props.word.word,
  () => {
    expanded.value = false
  }
)

function buildGroups(items: TranEntry[]) {
  const posMap = new Map<string, { trans: TranEntry[]; totalFreq: number }>()
  const emptyPos: TranEntry[] = []
  for (const item of items) {
    if (item.cn.includes('【名】') || item.cn.includes('（人名）')) continue
    if (!item.pos) {
      emptyPos.push(item)
      continue
    }
    const existing = posMap.get(item.pos)
    if (existing) {
      existing.trans.push(item)
    } else {
      posMap.set(item.pos, { trans: [item], totalFreq: 0 })
    }
  }
  const list = Array.from(posMap, ([pos, bucket]) => {
    const sorted = [...bucket.trans].sort((a, b) => (b.frequency ?? 2) - (a.frequency ?? 2))
    const totalFreq = sorted.reduce((acc, tran) => acc + (tran.frequency ?? 0), 0)
    return { pos, trans: sorted, totalFreq }
  }).sort((a, b) => b.totalFreq - a.totalFreq)
  return { posList: list, noposTrans: emptyPos }
}

const grouped = computed(() => {
  const all = (props.word.trans ?? []).filter(item => !item.cn.includes('【名】') && !item.cn.includes('（人名）'))
  if (!all.length) {
    return { posList: [], noposTrans: [], hiddenCount: 0 }
  }

  const shouldFilter =
    props.coreOnly || (props.collapsible && !settingStore.alwaysShowAllTrans && !expanded.value)

  if (!shouldFilter) {
    return { ...buildGroups(all), hiddenCount: 0 }
  }

  let coreItems = all.filter(item => (item.frequency ?? 2) >= 1)
  if (!coreItems.length) {
    coreItems = [all[0]!]
  }

  if (props.coreOnly) {
    // 四选一测验选项最多保留 2 个高频释义，避免长释义淹没视线
    const prioritized = [...coreItems].sort((a, b) => (b.frequency ?? 2) - (a.frequency ?? 2)).slice(0, 2)
    return { ...buildGroups(prioritized), hiddenCount: 0 }
  }

  const hiddenCount = Math.max(0, all.length - coreItems.length)
  return { ...buildGroups(coreItems), hiddenCount }
})

const canCollapse = computed(
  () => !props.coreOnly && props.collapsible && !settingStore.alwaysShowAllTrans
)

const totalTransCount = computed(
  () => (props.word.trans ?? []).filter(item => !item.cn.includes('【名】') && !item.cn.includes('（人名）')).length
)

const showCollapseButton = computed(() => {
  if (!canCollapse.value) return false
  if (grouped.value.hiddenCount > 0) return true
  if (!expanded.value) return false
  const coreCount = (props.word.trans ?? []).filter(
    item => !item.cn.includes('【名】') && !item.cn.includes('（人名）') && (item.frequency ?? 2) >= 1
  ).length
  return totalTransCount.value > Math.max(1, coreCount)
})

function toggleExpanded() {
  expanded.value = !expanded.value
  emit('toggle', expanded.value)
}

function getTierClass(frequency?: number) {
  const tier = frequency ?? 2
  const classes = ['rare', 'uncommon', 'common']
  const base = classes[tier] ?? 'common'
  return props.collapsible && tier >= 2 ? `${base} core-emphasis` : base
}
</script>
<template>
  <div class="translation-list">
    <div v-if="grouped.noposTrans.length" class="flex gap-3 flex-wrap items-end">
      <span v-for="(tran, index) in grouped.noposTrans" :key="`nopos-${index}-${tran.cn}`">
        <SentenceHightLightWord
          :class="getTierClass(tran.frequency)"
          :text="tran.cn"
          :word="word.word"
          :dictation="!props.showFull"
          :high-light="false"
        />
      </span>
    </div>
    <div class="flex" v-for="pos in grouped.posList" :key="pos.pos">
      <div class="shrink-0 pos" :class="!posSpace && 'min-w-unset pr-0'">{{ pos.pos }}&nbsp;</div>
      <div class="flex gap-3 flex-wrap items-end">
        <span v-for="(tran, index) in pos.trans" :key="`${pos.pos}-${index}-${tran.cn}`">
          <SentenceHightLightWord
            :class="getTierClass(tran.frequency)"
            :text="tran.cn"
            :word="word.word"
            :dictation="!props.showFull"
            :high-light="false"
          />
        </span>
      </div>
    </div>
    <div v-if="showCollapseButton" class="trans-toggle-row">
      <button type="button" class="trans-toggle-btn" @click.stop="toggleExpanded">
        {{ expanded ? '收起次要释义' : `+ ${grouped.hiddenCount} 项延伸/次要释义` }}
      </button>
    </div>
  </div>
</template>
<style scoped lang="scss">
.translation-list {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}

.rare {
  opacity: 0.65;
  font-size: 0.88em;
  font-weight: 300;
}

.uncommon {
  opacity: 0.86;
  font-size: 0.94em;
  font-weight: 400;
}

.common {
  opacity: 1;
}

.core-emphasis {
  font-size: 1.06em;
  font-weight: 600;
  color: var(--color-main-text);
}

.trans-toggle-row {
  margin-top: 0.25rem;
}

.trans-toggle-btn {
  padding: 0.08rem 0.5rem;
  border: 1px dashed var(--color-item-border);
  border-radius: 999px;
  background: transparent;
  color: var(--color-font-2);
  font-size: 0.75rem;
  line-height: 1.5;
  cursor: pointer;
  opacity: 0.85;
  transition: opacity 0.15s ease, border-color 0.15s ease, color 0.15s ease;

  &:hover {
    opacity: 1;
    color: var(--color-link);
    border-color: color-mix(in srgb, var(--color-link) 45%, var(--color-item-border));
  }
}
</style>
