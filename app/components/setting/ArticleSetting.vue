<script setup lang="ts">
import { Switch } from '@/base'
import SettingItem from './SettingItem.vue'
import { useSettingStore } from '@/core/stores/setting.ts'

const settingStore = useSettingStore()
</script>

<template>
  <div class="ts-setting-sections">
    <section class="ts-setting-group">
      <div class="ts-setting-group-title">文章精读</div>
      <div class="ts-setting-card">
        <SettingItem
          title="行间生僻词微注"
          desc="在文章上下行间隙以淡色小字标注生僻/进阶词核心释义，辅助阅读理解"
        >
          <Switch v-model="settingStore.articleExtension" />
        </SettingItem>

        <SettingItem :title="$t('ignore_symbols_numbers_names')" desc="练习文章正文时自动跳过标点符号、数字与常见人名">
          <Switch v-model="settingStore.ignoreSymbol" />
        </SettingItem>
      </div>
    </section>
  </div>
</template>

<style scoped lang="scss"></style>
