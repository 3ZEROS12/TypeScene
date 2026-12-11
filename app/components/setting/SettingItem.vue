<script setup lang="ts">
defineProps<{
  mainTitle?: string
  title?: string
  desc?: string
  stacked?: boolean
}>()
</script>

<template>
  <div v-if="mainTitle" class="setting-section-heading" v-bind="$attrs">{{ mainTitle }}</div>
  <div v-else class="setting-item" :class="{ 'is-stacked': stacked }" v-bind="$attrs">
    <div class="setting-item__meta">
      <div v-if="title" class="setting-item__title">{{ title }}</div>
      <div v-if="desc" class="setting-item__desc">{{ desc }}</div>
    </div>
    <div class="setting-item__control">
      <slot></slot>
    </div>
  </div>
</template>

<style scoped lang="scss">
.setting-section-heading {
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--color-sub-text);
  letter-spacing: 0.02em;
  margin: 1.1rem 0 0.4rem;
}

.setting-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1.5rem;
  padding: 0.75rem 0;
  width: 100%;
  box-sizing: border-box;

  &.is-stacked {
    flex-direction: column;
    align-items: stretch;
    gap: 0.65rem;

    .setting-item__control {
      width: 100%;
      justify-content: flex-start;
    }
  }
}

.setting-item__meta {
  flex: 1;
  min-width: 11rem;
  display: flex;
  flex-direction: column;
  gap: 0.22rem;
}

.setting-item__title {
  font-size: 0.96rem;
  font-weight: 500;
  line-height: 1.4;
  color: var(--color-main-text);
}

.setting-item__desc {
  font-size: 0.83rem;
  color: var(--color-sub-text);
  line-height: 1.55;
}

.setting-item__control {
  flex: 0 1 auto;
  min-width: 0;
  max-width: 100%;
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

@media (max-width: 768px) {
  .setting-item {
    flex-direction: column;
    align-items: stretch;
    gap: 0.6rem;
    padding: 0.7rem 0;
  }

  .setting-item__meta {
    min-width: auto;
    width: 100%;
  }

  .setting-item__control {
    width: 100%;
    justify-content: flex-start;
  }
}
</style>
