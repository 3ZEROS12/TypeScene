<script setup lang="ts">
import Tooltip from './Tooltip.vue'
import type { ButtonProps } from './types.ts'

withDefaults(defineProps<ButtonProps>(), {
  type: 'primary',
  size: 'normal',
})

defineEmits(['click'])
</script>

<template>
  <Tooltip :disabled="!keyboard" :title="`${keyboard}`">
    <div
      class="base-button"
      v-bind="$attrs"
      @click="e => !disabled && !loading && $emit('click', e)"
      :class="[active && 'active', size, type, (disabled || loading) && 'disabled']"
    >
      <span :style="{ opacity: loading ? 0 : 1 }"><slot></slot></span>
      <IconEosIconsLoading
        v-if="loading"
        class="loading"
        width="18"
        :color="type === 'info' || type === 'orange' ? 'var(--color-main-text)' : 'var(--btn-primary-text)'"
      />
    </div>
  </Tooltip>
</template>

<style>
:root,
html.paper {
  --btn-primary: #2F6F6D;
  --btn-primary-disabled: #9FB5B3;
  --btn-primary-hover: #255A58;
  --btn-primary-text: #FCFBF7;
  --btn-info: var(--color-card-bg);
  --btn-info-hover: var(--color-second);
  --btn-info-border: var(--color-item-border);
  --btn-info-border-hover: var(--color-sub-gray);
  --btn-orange: #D9A234;
  --btn-orange-hover: #C58F24;
  --btn-orange-text: #1F1C16;
}

html.sage {
  --btn-primary: #2E6F5E;
  --btn-primary-disabled: #99B5AC;
  --btn-primary-hover: #245A4C;
  --btn-primary-text: #F6F9F5;
  --btn-info: var(--color-card-bg);
  --btn-info-hover: var(--color-second);
  --btn-info-border: var(--color-item-border);
  --btn-info-border-hover: var(--color-sub-gray);
  --btn-orange: #D49D35;
  --btn-orange-hover: #BF8B28;
  --btn-orange-text: #1A231D;
}

html.dark {
  --btn-primary: #4E8B87;
  --btn-primary-disabled: #3D4A4C;
  --btn-primary-hover: #5E9E99;
  --btn-primary-text: #F5F7FA;
  --btn-info: var(--color-card-bg);
  --btn-info-hover: var(--color-third);
  --btn-info-border: var(--color-line);
  --btn-info-border-hover: #4B5362;
  --btn-orange: #C7963B;
  --btn-orange-hover: #D6A549;
  --btn-orange-text: #14171A;
}
</style>

<style scoped lang="scss">
.base-button {
  position: relative;
  cursor: pointer;
  box-sizing: border-box;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  outline: none;
  text-align: center;
  transition: background-color 0.2s, border-color 0.2s, color 0.2s, opacity 0.2s;
  user-select: none;
  vertical-align: middle;
  white-space: nowrap;
  border-radius: 0.45rem;
  padding: 0 0.9rem;
  font-size: 0.9rem;
  height: 2rem;
  color: var(--btn-primary-text);

  & + .base-button {
    margin-left: 1rem;
  }

  &.disabled {
    opacity: 0.55;
    cursor: not-allowed;
    user-select: none;
    pointer-events: none;
  }

  .loading {
    position: absolute;
  }

  &.small {
    border-radius: 0.38rem;
    padding: 0 0.65rem;
    height: 1.65rem;
    font-size: 0.8rem;
  }

  &.large {
    padding: 0 1.3rem;
    height: 2.45rem;
    font-size: 0.92rem;
    border-radius: 0.55rem;
  }

  & > span {
    line-height: 1;
    transform: translateY(-3%);

    :deep(a) {
      color: inherit;
    }
  }

  &.primary {
    background: var(--btn-primary);
    border: 1px solid transparent;
    color: var(--btn-primary-text);

    &.disabled {
      opacity: 0.72;
      background: var(--btn-primary-disabled);
    }

    &:hover:not(.disabled) {
      background: var(--btn-primary-hover);
    }
  }

  &.info {
    background: var(--btn-info);
    border: 1px solid var(--btn-info-border);
    color: var(--color-main-text);

    &:hover:not(.disabled) {
      background: var(--btn-info-hover);
      border-color: var(--btn-info-border-hover);
    }
  }

  &.text {
    border: 1px solid var(--color-line);
    color: var(--color-main-text);

    &:hover:not(.disabled) {
      background: var(--btn-info-hover);
    }
  }

  &.orange {
    background: var(--btn-orange);
    border: 1px solid transparent;
    color: var(--btn-orange-text);
    font-weight: 600;

    &:hover:not(.disabled) {
      background: var(--btn-orange-hover);
      color: var(--btn-orange-text);
    }
  }

  &.active {
    opacity: 0.45;
  }
}
</style>
