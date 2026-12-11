<script setup lang="ts"></script>

<template>
  <div class="flex box-border cp">
    <div class="option-wrap">
      <slot></slot>
    </div>
    <div class="relative group">
      <div class="more w-9.5 rounded-r-[0.55rem] h-full center box-border transition-colors duration-200">
        <IconFluentChevronDown20Regular class="more-icon text-base" />
      </div>
      <div
        class="pt-1.5 absolute top-full right-0 z-30 opacity-0 scale-95 group-hover:opacity-100 group-hover:scale-100 transition-all duration-150 pointer-events-none group-hover:pointer-events-auto"
      >
        <div
          class="option-menu min-w-44 p-1.5 rounded-xl bg-[var(--color-card-bg)] border border-solid border-[var(--color-line)] shadow-lg flex flex-col gap-1 btn-no-margin"
        >
          <slot name="options"></slot>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.option-wrap {
  width: 100%;
  display: flex;
  :deep(.base-button) {
    width: 100%;
    border-top-right-radius: 0 !important;
    border-bottom-right-radius: 0 !important;
  }
}

.option-menu {
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.12);

  :deep(.base-button) {
    width: 100%;
    justify-content: flex-start;
    height: 2.2rem;
    padding: 0 0.75rem;
    background: transparent !important;
    color: var(--color-main-text) !important;
    border: none !important;
    border-radius: 0.45rem;
    font-size: 0.86rem;
    font-weight: 400;

    &:hover:not(.disabled) {
      background: var(--color-second) !important;
      color: var(--color-main-text) !important;
    }

    &.disabled {
      opacity: 0.42 !important;
      color: var(--color-sub-text) !important;
      background: transparent !important;
    }
  }
}

.primary-btn {
  .more {
    background: var(--btn-primary);
    color: var(--btn-primary-text);
    border: 1px solid transparent;
    border-left: 1px solid rgba(255, 255, 255, 0.22);
    &:hover {
      background: var(--btn-primary-hover);
    }
  }
}

.orange-btn {
  .more {
    background: var(--btn-orange);
    color: var(--btn-orange-text);
    border: 1px solid transparent;
    border-left: 1px solid rgba(0, 0, 0, 0.12);
    &:hover {
      background: var(--btn-orange-hover);
    }
  }
}
</style>
