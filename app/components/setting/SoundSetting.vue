<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { BaseButton, BaseInput, Option, Select, Slider, Switch, Toast, VolumeIcon } from '@/base'
import SettingItem from './SettingItem.vue'
import SoundMasterControl from './SoundMasterControl.vue'
import { useSettingStore } from '@/core/stores/setting.ts'
import { ENV, SoundFileOptions } from '@/core/config/env.ts'
import { getBrowserKey, getAudioFileUrl, usePlayAudio, useTTsPlayAudio } from '@/core/hooks/sound.ts'
import {
  useSoundMasterSettings,
  SOUND_VOLUME_ITEMS,
  SOUND_SPEED_ITEMS,
} from '@/core/composables/useSoundMasterSettings.ts'

const settingStore = useSettingStore()
const ttsPlayAudio = useTTsPlayAudio()
const {
  volumeExpanded,
  volumeIsUnified,
  volumeMaster,
  volumeToggleExpanded,
  speedExpanded,
  speedIsUnified,
  speedMaster,
  speedToggleExpanded,
} = useSoundMasterSettings()

const showVolumeSubsInSections = computed(() => !volumeIsUnified.value && !volumeExpanded.value)
const showSpeedSubsInSections = computed(() => !speedIsUnified.value && !speedExpanded.value)
const showVolumeSubsInMaster = computed(() => volumeExpanded.value)
const showSpeedSubsInMaster = computed(() => speedExpanded.value)

// ---- TTS 声色 ----
const ttsVoiceList = ref<SpeechSynthesisVoice[]>([])
const ttsSelectKey = ref(0)

onMounted(() => {
  if (typeof speechSynthesis === 'undefined') return
  const load = () => {
    ttsVoiceList.value = speechSynthesis
      .getVoices()
      .filter(v => v.lang.startsWith('en'))
      .sort((a, b) => (a.localService ? 0 : 1) - (b.localService ? 0 : 1))
    ttsSelectKey.value++
  }
  load()
  speechSynthesis.onvoiceschanged = load
})

const browserKey = getBrowserKey()

const currentTtsVoice = computed({
  get() {
    return settingStore.ttsVoiceMap?.find(v => v.key === browserKey)?.voice ?? ''
  },
  set(voiceName: string) {
    const map = settingStore.ttsVoiceMap ? [...settingStore.ttsVoiceMap] : []
    const idx = map.findIndex(v => v.key === browserKey)
    if (idx >= 0) {
      map[idx] = { key: browserKey, voice: voiceName }
    } else {
      map.push({ key: browserKey, voice: voiceName })
    }
    settingStore.ttsVoiceMap = map
  },
})

const exampleText = 'How are you? I am fine, thank you. And you?'

const previewTesting = ref(false)

function previewTtsVoice(voiceName: string) {
  if (typeof speechSynthesis === 'undefined') return
  speechSynthesis.cancel()
  const msg = new SpeechSynthesisUtterance(exampleText)
  msg.lang = 'en-US'
  msg.volume = settingStore.sentenceSoundVolume / 100
  msg.rate = settingStore.sentenceSoundSpeed
  const voice = ttsVoiceList.value.find(v => v.name === voiceName)
  if (voice) msg.voice = voice
  msg.onerror = ev => {
    const errCode = (ev as SpeechSynthesisErrorEvent)?.error
    if (errCode === 'interrupted' || errCode === 'canceled') return
    Toast.warning('当前浏览器无法合成该音色，请换选「本地」音色或改用自定义 TTS')
  }
  speechSynthesis.speak(msg)
}

function previewCustomTts() {
  if (!settingStore.ttsApiUrl.trim()) {
    Toast.warning('请先填写自定义 TTS 接口地址（例如 https://.../v1/audio/speech）')
    return
  }
  previewTesting.value = true
  ttsPlayAudio(exampleText, {
    volume: settingStore.sentenceSoundVolume / 100,
    rate: settingStore.sentenceSoundSpeed,
    onEnd: () => {
      previewTesting.value = false
    },
  })
  setTimeout(() => {
    previewTesting.value = false
  }, 4000)
}
</script>

<template>
  <div class="ts-setting-sections">
    <section class="ts-setting-group">
      <div class="ts-setting-group-title">全局总控</div>
      <div class="ts-setting-card">
        <SoundMasterControl
          v-model="volumeMaster"
          type="volume"
          :is-unified="volumeIsUnified"
          :expanded="volumeExpanded"
          :show-subs-in-master="showVolumeSubsInMaster"
          :items="SOUND_VOLUME_ITEMS"
          @toggle-expanded="volumeToggleExpanded()"
        />
        <SoundMasterControl
          v-model="speedMaster"
          type="speed"
          :is-unified="speedIsUnified"
          :expanded="speedExpanded"
          :show-subs-in-master="showSpeedSubsInMaster"
          :items="SOUND_SPEED_ITEMS"
          @toggle-expanded="speedToggleExpanded()"
        />
      </div>
    </section>

    <section class="ts-setting-group">
      <div class="ts-setting-group-title">单词与例句发音</div>
      <div class="ts-setting-card">
        <SettingItem :title="$t('word_auto_pronunciation')">
          <Switch v-model="settingStore.wordSound" />
        </SettingItem>

        <SettingItem :title="$t('pronunciation_accent')" :desc="$t('pronunciation_accent_desc')">
          <Select v-model="settingStore.soundType" :placeholder="$t('please_select')" class="w-48!">
            <Option :label="$t('us_accent')" value="us" />
            <Option :label="$t('uk_accent')" value="uk" />
          </Select>
        </SettingItem>

        <SettingItem v-if="showVolumeSubsInSections" :title="`单词${$t('volume')}`">
          <div class="ts-setting-slider">
            <Slider v-model="settingStore.wordSoundVolume" showText showValue unit="%" />
          </div>
        </SettingItem>

        <SettingItem v-if="showSpeedSubsInSections" :title="`单词${$t('speed')}`">
          <div class="ts-setting-slider">
            <Slider v-model="settingStore.wordSoundSpeed" :step="0.1" :min="0.5" :max="3" showText showValue />
          </div>
        </SettingItem>

        <SettingItem :title="$t('auto_play_first_sentence')" :desc="$t('auto_play_first_sentence_desc')">
          <Switch v-model="settingStore.autoPlayFirstSentence" />
        </SettingItem>

        <SettingItem v-if="showVolumeSubsInSections" :title="$t('sentence_volume')">
          <div class="ts-setting-slider">
            <Slider v-model="settingStore.sentenceSoundVolume" showText showValue unit="%" />
          </div>
        </SettingItem>

        <SettingItem v-if="showSpeedSubsInSections" :title="$t('sentence_speed')">
          <div class="ts-setting-slider">
            <Slider v-model="settingStore.sentenceSoundSpeed" :step="0.1" :min="0.5" :max="3" showText showValue />
          </div>
        </SettingItem>

        <SettingItem title="TTS 语音引擎" desc="例句与情景台词朗读引擎；浏览器在线音色若受限可切换为 OpenAI 兼容接口">
          <Select v-model="settingStore.ttsProvider" class="w-64! max-w-full">
            <Option label="浏览器内置 TTS（自动优先本地）" value="browser" />
            <Option label="自定义 TTS（OpenAI 兼容）" value="openai" />
          </Select>
        </SettingItem>

        <template v-if="settingStore.ttsProvider === 'openai'">
          <SettingItem title="接口地址" desc="POST OpenAI 兼容 /v1/audio/speech 端点">
            <BaseInput
              v-model="settingStore.ttsApiUrl"
              placeholder="https://api.example.com/v1/audio/speech"
              class="w-72! max-w-full"
            />
          </SettingItem>

          <SettingItem title="API Key（可选）" desc="自建 edge-tts 无鉴权可留空">
            <BaseInput
              v-model="settingStore.ttsApiKey"
              type="password"
              placeholder="sk-..."
              class="w-72! max-w-full"
            />
          </SettingItem>

          <SettingItem title="模型 / 音色" desc="分别对应 OpenAI TTS 请求体的 model 与 voice 字段">
            <div class="flex gap-2 w-72! max-w-full">
              <BaseInput v-model="settingStore.ttsModel" placeholder="tts-1" />
              <BaseInput v-model="settingStore.ttsVoice" placeholder="en-US-AriaNeural" />
            </div>
          </SettingItem>

          <div class="setting-tts-note">
            <div class="flex items-center justify-between gap-3">
              <span class="text-xs text-[var(--color-sub-text)]">{{ $t('tts_voice_preview_sentence') }}{{ exampleText }}</span>
              <BaseButton size="small" :loading="previewTesting" @click="previewCustomTts">试听测试</BaseButton>
            </div>
          </div>
        </template>

        <template v-else>
          <SettingItem :title="$t('tts_voice_setting_title')" :desc="$t('tts_voice_setting_desc')">
            <Select
              :key="ttsSelectKey"
              v-model="currentTtsVoice"
              :placeholder="ttsVoiceList.length ? $t('tts_select_placeholder') : $t('tts_no_voice_available')"
              class="w-72! max-w-full"
            >
              <Option v-for="voice in ttsVoiceList" :key="voice.name" :label="voice.name" :value="voice.name">
                <div class="flex justify-between items-center w-full">
                  <span class="truncate">{{
                    voice.name + `（${voice.localService ? $t('tts_local_voice') : $t('tts_network_voice')}）`
                  }}</span>
                  <VolumeIcon :time="100" @click="previewTtsVoice(voice.name)" />
                </div>
              </Option>
            </Select>
          </SettingItem>

          <div class="setting-tts-note">
            <span class="text-xs text-[var(--color-sub-text)]">{{ $t('tts_voice_preview_sentence') }}{{ exampleText }}</span>
            <span v-if="ttsVoiceList.length === 0" class="text-xs text-[var(--color-sub-text)]">
              当前浏览器未检测到可用英文语音包，可安装系统英文语音或上方切换「自定义 TTS（OpenAI 兼容）」。
            </span>
          </div>
        </template>
      </div>
    </section>

    <section class="ts-setting-group">
      <div class="ts-setting-group-title">{{ $t('article_sound_settings') }}</div>
      <div class="ts-setting-card">
        <SettingItem :title="$t('auto_play_sentence')">
          <Switch v-model="settingStore.articleSound" />
        </SettingItem>

        <SettingItem :title="$t('play_next_after_end')">
          <Switch v-model="settingStore.articleAutoPlayNext" />
        </SettingItem>

        <SettingItem v-if="showVolumeSubsInSections" :title="$t('article_volume')">
          <div class="ts-setting-slider">
            <Slider v-model="settingStore.articleSoundVolume" showText showValue unit="%" />
          </div>
        </SettingItem>

        <SettingItem v-if="showSpeedSubsInSections" :title="$t('article_speed')">
          <div class="ts-setting-slider">
            <Slider v-model="settingStore.articleSoundSpeed" :step="0.1" :min="0.5" :max="3" showText showValue />
          </div>
        </SettingItem>
      </div>
    </section>

    <section class="ts-setting-group">
      <div class="ts-setting-group-title">键盘与提示音</div>
      <div class="ts-setting-card">
        <SettingItem :title="$t('keyboard_sound')">
          <Switch v-model="settingStore.keyboardSound" />
        </SettingItem>

        <SettingItem :title="$t('keyboard_sound_effect')">
          <Select v-model="settingStore.keyboardSoundFile" :placeholder="$t('please_select')" class="w-48!">
            <Option v-for="item in SoundFileOptions" :key="item.value" :label="item.label" :value="item.value">
              <div class="flex justify-between items-center w-full">
                <span>{{ item.label }}</span>
                <VolumeIcon :time="100" @click="usePlayAudio(ENV.RESOURCE_URL + getAudioFileUrl(item.value)[0])" />
              </div>
            </Option>
          </Select>
        </SettingItem>

        <SettingItem v-if="showVolumeSubsInSections" :title="`按键${$t('volume')}`">
          <div class="ts-setting-slider">
            <Slider v-model="settingStore.keyboardSoundVolume" showText showValue unit="%" />
          </div>
        </SettingItem>

        <SettingItem :title="$t('effect_sound')">
          <Switch v-model="settingStore.effectSound" />
        </SettingItem>

        <SettingItem v-if="showVolumeSubsInSections" :title="$t('effect_volume')">
          <div class="ts-setting-slider">
            <Slider v-model="settingStore.effectSoundVolume" showText showValue unit="%" />
          </div>
        </SettingItem>
      </div>
    </section>
  </div>
</template>

<style scoped lang="scss">
.setting-tts-note {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  padding: 0 0 0.75rem;
}
</style>
