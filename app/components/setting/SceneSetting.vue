<script setup lang="ts">
import { Switch } from '@/base'
import SettingItem from './SettingItem.vue'
import { useSettingStore } from '@/core/stores/setting.ts'

const settingStore = useSettingStore()
</script>

<template>
  <div class="ts-setting-sections">
    <section class="ts-setting-group">
      <div class="ts-setting-group-title">情景实战</div>
      <div class="ts-setting-card">
        <SettingItem
          title="显示强粗口表达"
          desc="默认开启；关闭后，情景实战候选路线与素材本速刷中将隐藏「暴躁粗口」档台词（情绪词典词书不受影响，公共场合演示时可随时切换）"
        >
          <Switch v-model="settingStore.sceneAllowProfane" />
        </SettingItem>

        <SettingItem
          title="单词浅色微注"
          desc="在情景对话与候选台词上方以极淡小字标注内容词首义，降低生词理解门槛；挖空/盲打模式下自动隐藏被遮罩词"
        >
          <Switch v-model="settingStore.sceneWordGloss" />
        </SettingItem>

        <SettingItem
          title="双语对照（意译 + 直译）"
          desc="同时展示「想表达的意思」与「字面直译」，方便对照中英文表达差异；任意英文单词均可直接点击查词"
        >
          <Switch v-model="settingStore.sceneLiteralTrans" />
        </SettingItem>

        <SettingItem
          title="可泛化句式公式与套用"
          desc="在每轮表达对照下方展示句式骨架（如 Fuck + [借口/规则]）与 2 组换词例句，学会举一反三而不是死记整句"
        >
          <Switch v-model="settingStore.sceneShowFormula" />
        </SettingItem>

        <SettingItem
          title="自动朗读对方台词"
          desc="开场与进入每一新轮对话时自动朗读对方英文台词，便于带入真实交锋语境"
        >
          <Switch v-model="settingStore.sceneAutoSpeak" />
        </SettingItem>
      </div>
    </section>
  </div>
</template>

<style scoped lang="scss"></style>
