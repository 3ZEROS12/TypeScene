<script setup lang="ts">
import { BaseButton, InputNumber, Switch } from '@/base'
import SettingItem from './SettingItem.vue'
import { useSettingStore } from '@/core/stores/setting.ts'
import { useRouter } from 'vue-router'

const settingStore = useSettingStore()
const router = useRouter()
</script>

<template>
  <div class="ts-setting-sections">
    <section class="ts-setting-group">
      <div class="ts-setting-group-title">FSRS 记忆曲线</div>
      <div class="ts-setting-card">
        <SettingItem title="算法调度与记录" :desc="$t('fsrs_desc')">
          <BaseButton size="small" type="info" @click="router.push('/fsrs')">查看学习记录</BaseButton>
        </SettingItem>

        <SettingItem :title="$t('fsrs_easy_limit')" :desc="$t('fsrs_limit_desc')">
          <div class="flex items-center gap-1.5 text-sm">
            <span>{{ $t('less_or_equals') }}</span>
            <InputNumber :min="0" :max="settingStore.fsrsGoodLimit" v-model="settingStore.fsrsEasyLimit" />
            <span>{{ $t('times') }} {{ $t('wrong') }}</span>
          </div>
        </SettingItem>

        <SettingItem :title="$t('fsrs_good_limit')">
          <div class="flex items-center gap-1.5 text-sm">
            <span>{{ $t('less_or_equals') }}</span>
            <InputNumber
              :min="settingStore.fsrsEasyLimit"
              :max="settingStore.fsrsHardLimit"
              v-model="settingStore.fsrsGoodLimit"
            />
            <span>{{ $t('times') }} {{ $t('wrong') }}</span>
          </div>
        </SettingItem>

        <SettingItem :title="$t('fsrs_hard_limit')">
          <div class="flex items-center gap-1.5 text-sm">
            <span>{{ $t('less_or_equals') }}</span>
            <InputNumber :min="settingStore.fsrsGoodLimit" :max="10" v-model="settingStore.fsrsHardLimit" />
            <span>{{ $t('times') }} {{ $t('wrong') }}</span>
          </div>
        </SettingItem>
      </div>
    </section>

    <details class="ts-setting-foldout">
      <summary>{{ $t('fsrs_advanced') }}</summary>
      <div class="fsrs-advanced-body">
        <SettingItem :title="$t('fsrs_advanced_enable_fuzz')" :desc="$t('fsrs_advanced_enable_fuzz_desc')">
          <Switch v-model="settingStore.fsrsParameters.enable_fuzz" />
        </SettingItem>

        <div class="ts-setting-card-divider"></div>

        <SettingItem :title="$t('fsrs_advanced_request_retention')">
          <InputNumber v-model="settingStore.fsrsParameters.request_retention" :min="0" :max="1" />
        </SettingItem>

        <div class="ts-setting-card-divider"></div>

        <SettingItem :title="$t('fsrs_advanced_maximum_interval')">
          <InputNumber v-model="settingStore.fsrsParameters.maximum_interval" :min="0" />
        </SettingItem>

        <details class="mt-3 pt-3 border-0 border-t border-solid border-[var(--color-line)]">
          <summary class="cursor-pointer text-sm font-medium text-[var(--color-sub-text)]">
            {{ $t('fsrs_advanced_weight') }}
          </summary>
          <div class="fsrs-weight-grid">
            <div v-for="(_, index) in settingStore.fsrsParameters.w" :key="index" class="fsrs-weight-cell">
              <span class="fsrs-weight-label">w{{ index }}</span>
              <InputNumber v-model="settingStore.fsrsParameters.w[index]" />
            </div>
          </div>
        </details>
      </div>
    </details>
  </div>
</template>

<style scoped lang="scss">
.fsrs-advanced-body {
  margin-top: 0.65rem;
}

.fsrs-weight-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(11rem, 1fr));
  gap: 0.65rem;
  margin-top: 0.75rem;
}

.fsrs-weight-cell {
  display: flex;
  align-items: center;
  gap: 0.45rem;
}

.fsrs-weight-label {
  font-size: 0.78rem;
  color: var(--color-sub-text);
  min-width: 1.8rem;
  font-variant-numeric: tabular-nums;
}
</style>
