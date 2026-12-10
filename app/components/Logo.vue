<script setup lang="ts">
import { useRouter } from 'vue-router'

const router = useRouter()

function goWelcome() {
  router.push({ path: '/', query: { welcome: '1' } })
}
</script>

<template>
  <button type="button" class="brand-mark" title="回到 TypeScene 欢迎页" @click="goWelcome">
    <span class="brand-badge" aria-hidden="true">
      <span class="badge-t">t</span><span class="badge-u">_</span>
    </span>
    <span class="brand-name">TypeScene</span>
  </button>
</template>

<style scoped lang="scss">
.brand-mark {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.15rem 0.25rem;
  border: none;
  background: transparent;
  cursor: pointer;
  color: var(--color-article);
  font: inherit;
  user-select: none;

  &:hover .brand-name {
    color: var(--color-select-bg);
  }
}

.brand-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.75rem;
  height: 1.75rem;
  border-radius: 0.42rem;
  background: var(--color-card-bg);
  border: 1px solid var(--color-item-border);
  font-family: var(--word-font-family);
  font-size: 0.96rem;
  font-weight: 700;
  line-height: 1;
  letter-spacing: -0.04em;
  flex-shrink: 0;
}

.badge-t {
  color: var(--color-article);
}

.badge-u {
  color: var(--color-select-bg);
}

.brand-name {
  font-size: 1.02rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--color-article);
  transition: color 0.15s ease;
}
</style>
