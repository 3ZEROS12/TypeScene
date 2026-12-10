<script setup lang="ts">
import { onBeforeMount } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()

onBeforeMount(() => {
  router.replace('/words')
})
</script>

<template>
  <div class="p-8 text-center text-sm opacity-70">正在跳转到单词练习...</div>
</template>
