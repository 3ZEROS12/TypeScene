<script setup lang="ts">
import { InputNumber, Radio, RadioGroup, Slider, Switch } from '@/base'
import SettingItem from './SettingItem.vue'
import { useSettingStore } from '@/core/stores/setting.ts'

const settingStore = useSettingStore()
</script>

<template>
  <div class="ts-setting-sections">
    <section class="ts-setting-group">
      <div class="ts-setting-group-title">构词与释义显示</div>
      <div class="ts-setting-card">
        <SettingItem title="显示构词拆解" desc="在释义下方以简洁排版直接展示词根拆解、核心画面、溯源与易混辨析">
          <Switch v-model="settingStore.showWordRoots" />
        </SettingItem>

        <SettingItem
          title="同组词拓展"
          desc="在构词区内一并平铺展示同根、同源、词族衍生、合成词与同主题关联词，点击即可查词"
        >
          <Switch v-model="settingStore.showCrossBookGroupBar" />
        </SettingItem>

        <SettingItem
          v-if="settingStore.showWordRoots"
          title="回想/默写时显示构词线索"
          desc="在遮罩拼写或听写回想时，提供不剧透英文字母的概念与语素含义线索，减轻死记硬背负担"
        >
          <Switch v-model="settingStore.showMaskedRootClues" />
        </SettingItem>

        <SettingItem title="总是展开全部次要释义" desc="关闭后优先大字突出核心常用义，生僻或低频延伸义自动折叠收起">
          <Switch v-model="settingStore.alwaysShowAllTrans" />
        </SettingItem>

        <SettingItem title="显示词源和相关词" desc="显示词库原始词源说明与派生词表（已清洗错位词条）">
          <Switch v-model="settingStore.showEtymologyAndRelWords" />
        </SettingItem>

        <SettingItem title="总是显示笔记" desc="关闭后，只会在跟写时显示">
          <Switch v-model="settingStore.alwaysShowNote" />
        </SettingItem>
      </div>
    </section>

    <section class="ts-setting-group">
      <div class="ts-setting-group-title">练习节奏与复习</div>
      <div class="ts-setting-card">
        <SettingItem
          title="精简说文记忆流"
          :desc="`智能模式下保留「跟写 + ${settingStore.wordLoopGroupSize}词即拼 + 最终默写」，跳过冗余的整轮盲听打字以提升专注效率`"
        >
          <Switch v-model="settingStore.streamlinedNewWordFlow" />
        </SettingItem>

        <SettingItem
          title="每组即拼词数"
          desc="每跟写完一组词后立即进入遮罩拼写巩固；推荐 5 词，短时记忆负担适中且反馈及时"
        >
          <RadioGroup v-model="settingStore.wordLoopGroupSize">
            <Radio :value="3" size="default">3 词</Radio>
            <Radio :value="5" size="default">5 词(推荐)</Radio>
            <Radio :value="7" size="default">7 词</Radio>
            <Radio :value="10" size="default">10 词</Radio>
          </RadioGroup>
        </SettingItem>

        <SettingItem
          title="分组即拼乱序测试"
          desc="进入每组遮罩拼写测试时自动打乱本组词序，避免靠先后位置顺推"
        >
          <Switch v-model="settingStore.wordLoopShuffle" />
        </SettingItem>

        <SettingItem :title="$t('word_repeat_setting')">
          <div class="flex flex-wrap items-center justify-end gap-2">
            <RadioGroup v-model="settingStore.repeatCount">
              <Radio :value="1" size="default">1</Radio>
              <Radio :value="2" size="default">2</Radio>
              <Radio :value="3" size="default">3</Radio>
              <Radio :value="5" size="default">5</Radio>
              <Radio :value="100" size="default">{{ $t('custom') }}</Radio>
            </RadioGroup>
            <div v-if="settingStore.repeatCount === 100" class="flex items-center gap-2">
              <span class="text-xs text-[var(--color-sub-text)]">{{ $t('repeat_count') }}</span>
              <InputNumber v-model="settingStore.repeatCustomCount" :min="6" :max="15" type="number" />
            </div>
          </div>
        </SettingItem>

        <SettingItem :title="$t('review_ratio')" :desc="$t('review_ratio_desc')">
          <InputNumber :min="0" :max="10" v-model="settingStore.wordReviewRatio" />
        </SettingItem>

        <SettingItem title="无到期词时加入随机复习" desc="开启后，智能学习没有到期复习词时，会从已学单词中随机补充复习词">
          <Switch v-model="settingStore.autoAddRandomReviewWhenNoDue" />
        </SettingItem>

        <SettingItem :title="$t('clear_input_on_error')">
          <Switch v-model="settingStore.inputWrongClear" />
        </SettingItem>

        <SettingItem :title="$t('practice_sentence')">
          <Switch v-model="settingStore.practiceSentence" />
        </SettingItem>

        <SettingItem :title="$t('auto_play_first_sentence')" :desc="$t('auto_play_first_sentence_desc')">
          <Switch v-model="settingStore.autoPlayFirstSentence" />
        </SettingItem>

        <SettingItem :title="$t('show_prev_next_word')" :desc="$t('show_prev_next_word_desc')">
          <Switch v-model="settingStore.showNearWord" />
        </SettingItem>

        <SettingItem title="显示练习引导">
          <Switch v-model="settingStore.showUsageTips" />
        </SettingItem>
      </div>
    </section>

    <section class="ts-setting-group">
      <div class="ts-setting-group-title">{{ $t('auto_switch') }}</div>
      <div class="ts-setting-card">
        <SettingItem :title="$t('auto_next_word')" :desc="$t('auto_next_word_desc')">
          <Switch v-model="settingStore.autoNextWord" />
        </SettingItem>

        <SettingItem
          v-if="settingStore.autoNextWord"
          :title="$t('auto_next_word_time')"
          :desc="$t('auto_next_word_time_desc')"
        >
          <div class="flex items-center gap-2">
            <InputNumber v-model="settingStore.waitTimeForChangeWord" :min="0" :max="10000" :step="50" type="number" />
            <span class="text-sm text-[var(--color-sub-text)]">{{ $t('milliseconds') }}</span>
          </div>
        </SettingItem>

        <SettingItem
          v-else
          title="空格冷却时间"
          desc="手动模式下，单词完成后为避免同时按下最后一个字母和空格键时跳过，忽略空格键的时间"
        >
          <div class="flex items-center gap-2">
            <InputNumber
              v-model="settingStore.spaceCooldownTime"
              :disabled="settingStore.autoNextWord"
              :min="0"
              :max="10000"
              :step="50"
              type="number"
            />
            <span class="text-sm text-[var(--color-sub-text)]">{{ $t('milliseconds') }}</span>
          </div>
        </SettingItem>
      </div>
    </section>

    <section class="ts-setting-group">
      <div class="ts-setting-group-title">{{ $t('font_setting') }}</div>
      <div class="ts-setting-card">
        <SettingItem :title="$t('foreign_font')">
          <div class="ts-setting-slider">
            <Slider :min="10" :max="100" v-model="settingStore.fontSize.wordForeignFontSize" showText showValue unit="px" />
          </div>
        </SettingItem>
        <SettingItem :title="$t('chinese_font')">
          <div class="ts-setting-slider">
            <Slider :min="10" :max="100" v-model="settingStore.fontSize.wordTranslateFontSize" showText showValue unit="px" />
          </div>
        </SettingItem>
      </div>
    </section>
  </div>
</template>

<style scoped lang="scss"></style>
