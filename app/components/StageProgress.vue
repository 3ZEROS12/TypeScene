<template>
  <div v-if="props.vertical" class="stage-progress-vertical">
    <template v-for="(i, idx) of props.stages" :key="idx">
      <div
        v-if="i?.children?.length && i.active"
        class="v-group"
        :style="{ height: i.ratio + '%' }"
      >
        <template v-for="(j, cIdx) of i.children" :key="cIdx">
          <Tooltip :title="j.name">
            <div class="v-seg" :style="{ height: j.ratio + '%', opacity: j.active ? 1 : 0.4 }">
              <div
                class="v-fill"
                :style="{
                  height: j.percentage + '%',
                  backgroundColor: j.active ? '#72c240' : '#69b1ff',
                }"
              ></div>
            </div>
          </Tooltip>
        </template>
      </div>
      <Tooltip v-else :title="i.name">
        <div class="v-seg" :style="{ height: i.ratio + '%', opacity: i.active ? 1 : 0.4 }">
          <div
            class="v-fill"
            :style="{
              height: i.percentage + '%',
              backgroundColor: i.active && props.stages.length > 1 ? '#72c240' : '#69b1ff',
            }"
          ></div>
        </div>
      </Tooltip>
    </template>
  </div>
  <div v-else class="flex gap-5 w-full h-3">
    <template v-for="i of props.stages">
      <template v-if="i?.children?.length && i.active">
        <div class="flex gap-1" :style="{ width: i.ratio + '%' }">
          <template v-for="j of i.children">
            <Tooltip :title="j.name">
              <Progress
                :style="{ width: j.ratio + '%' }"
                :percentage="j.percentage"
                :stroke-width="8"
                :color="j.active ? '#72c240' : '#69b1ff'"
                :active="j.active"
                :show-text="false"
              />
            </Tooltip>
          </template>
        </div>
      </template>
      <template v-else>
        <Tooltip :title="i.name">
          <Progress
            :style="{ width: i.ratio + '%' }"
            :percentage="i.percentage"
            :stroke-width="8"
            :color="i.active && props.stages.length > 1 ? '#72c240' : '#69b1ff'"
            :active="i.active"
            :show-text="false"
          />
        </Tooltip>
      </template>
    </template>
  </div>
</template>
<script setup lang="ts">
import { Tooltip, Progress } from '@/base'

const props = defineProps<{
  vertical?: boolean
  stages: {
    name: string
    active?: boolean
    percentage: number
    ratio: number
    children?: {
      active: boolean
      name: string
      percentage: number
      ratio: number
    }[]
  }[]
}>()
</script>
<style scoped lang="scss">
.stage-progress-vertical {
  width: 6px;
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.v-group {
  display: flex;
  flex-direction: column;
  gap: 3px;
  width: 100%;
  min-height: 0;
}

.v-seg {
  width: 100%;
  min-height: 4px;
  border-radius: 999px;
  background-color: var(--color-progress-bar);
  overflow: hidden;
  position: relative;
}

.v-fill {
  width: 100%;
  border-radius: 999px;
  transition: height 0.5s ease;
}
</style>
