<script setup lang="ts">
import BaseIcon from '../BaseIcon.vue'
import { useRouter } from 'vue-router'

const props = defineProps<{
  onClick?: () => void
}>()

const router = useRouter()

function handleClick() {
  if (props.onClick) {
    props.onClick()
  } else {
    router.back()
  }
}
</script>

<template>
  <BaseIcon :title="$t('back')" @click="handleClick">
    <IconFluentChevronLeft28Filled />
  </BaseIcon>
</template>

<style scoped lang="scss"></style>
