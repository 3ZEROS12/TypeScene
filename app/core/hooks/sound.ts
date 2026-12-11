import { onMounted, watchEffect } from 'vue'
import { useSettingStore } from '../stores/setting'
import { ref } from 'vue'

import { ENV, PronunciationApi, SoundFileOptions } from '../config/env'
import { withAppBaseURL } from '@/core/utils/base-url.ts'
import { Toast } from '@/base'

/**
 * 获取当前浏览器的 OS+浏览器 组合 key，用于 ttsVoiceMap 的索引
 * 返回如 "mac+chrome" / "windows+edge" / "ios+safari" 等固定组合
 */
export function getBrowserKey(): string {
  if (typeof navigator === 'undefined') return 'unknown+unknown'
  const ua = navigator.userAgent

  let os = 'unknown'
  if (/iPad|iPhone|iPod/.test(ua)) {
    os = 'ios'
  } else if (/Android/.test(ua)) {
    os = 'android'
  } else if (/Macintosh|Mac OS X/.test(ua)) {
    os = 'mac'
  } else if (/Windows/.test(ua)) {
    os = 'windows'
  } else if (/Linux/.test(ua)) {
    os = 'linux'
  }

  let browser = 'unknown'
  if (/Edg\//.test(ua)) {
    browser = 'edge'
  } else if (/OPR\/|Opera/.test(ua)) {
    browser = 'opera'
  } else if (/Chrome\//.test(ua)) {
    browser = 'chrome'
  } else if (/Firefox\//.test(ua)) {
    browser = 'firefox'
  } else if (/Safari\//.test(ua)) {
    browser = 'safari'
  }

  return `${os}+${browser}`
}

export function useSound(audioSrcList?: string[], audioFileLength?: number) {
  let audioList = ref<HTMLAudioElement[]>([])
  let audioLength = ref(1)
  let index = ref(0)

  onMounted(() => {
    if (audioSrcList) setAudio(audioSrcList, audioFileLength)
  })

  //这里同一个音频弄好几份是为了快速打字是，可同时发音
  function setAudio(audioSrcList2: string[], audioFileLength2?: number) {
    //@ts-ignore
    if (import.meta.server) return
    if (audioFileLength2) audioLength.value = audioFileLength2
    audioList.value = []
    for (let i = 0; i < audioLength.value; i++) {
      audioSrcList2.map(src => audioList.value.push(new Audio(withAppBaseURL(ENV.RESOURCE_URL + src))))
    }
    index.value = 0
  }

  function play(volume: number = 100) {
    index.value++
    if (audioList.value.length > 1 && audioList.value.length !== audioLength.value) {
      let htmlAudioElement = audioList.value[index.value % audioList.value.length]
      if (htmlAudioElement) {
        htmlAudioElement.volume = volume / 100
        void htmlAudioElement.play().catch(() => {})
      }
    } else {
      let htmlAudioElement1 = audioList.value[index.value % audioLength.value]
      if (htmlAudioElement1) {
        htmlAudioElement1.volume = volume / 100
        void htmlAudioElement1.play().catch(() => {})
      }
    }
  }

  return { play, setAudio }
}

let keyboardPlayFn: ((volume: number) => void) | null = null
export function usePlayKeyboardAudio() {
  const settingStore = useSettingStore()

  if (!keyboardPlayFn) {
    const { play, setAudio } = useSound()

    watchEffect(() => {
      if (!settingStore.keyboardSound) return
      if (!SoundFileOptions.find(v => v.label === settingStore.keyboardSoundFile)) {
        settingStore.keyboardSoundFile = '机械键盘2'
      }
      let urlList = getAudioFileUrl(settingStore.keyboardSoundFile)
      setAudio(urlList, urlList.length === 1 ? 4 : 1)
    })

    keyboardPlayFn = play
  }

  function playAudio() {
    if (settingStore.keyboardSound) {
      keyboardPlayFn!(settingStore.keyboardSoundVolume)
    }
  }

  return playAudio
}

let playBeep = null
export function usePlayBeep() {
  const settingStore = useSettingStore()
  if (!playBeep) {
    const { play } = useSound([`/sound/beep.wav`], 1)
    playBeep = play
  }

  function playAudio() {
    if (settingStore.effectSound) {
      playBeep(settingStore.effectSoundVolume)
    }
  }

  return playAudio
}

export function usePlayCorrect() {
  const settingStore = useSettingStore()
  const { play } = useSound([`/sound/correct.wav`], 1)

  function playAudio() {
    if (settingStore.effectSound) {
      play(settingStore.effectSoundVolume)
    }
  }

  return playAudio
}

const activeWordPlayCountMap = new Map<string, number>()
let resetWordPlayCountTimer: ReturnType<typeof setTimeout> | null = null

export function resetActiveWordPlayCount(word: string) {
  if (!word) return
  activeWordPlayCountMap.delete(word.trim().toLowerCase())
}

let cachedWordAudio: HTMLAudioElement | null = null
let cachedTtsAudio: HTMLAudioElement | null = null
let ttsAbortController: AbortController | null = null
let wordPlaybackGeneration = 0
let ttsPlaybackGeneration = 0
const brokenVoiceNames = new Set<string>()
let ttsFailureToastShown = false
let customTtsErrorToastShown = false
const customTtsAudioCache = new Map<string, string>()
const MAX_CUSTOM_TTS_CACHE = 40

function getCachedWordAudio(): HTMLAudioElement | null {
  if (!cachedWordAudio && typeof Audio !== 'undefined') {
    cachedWordAudio = new Audio()
  }
  return cachedWordAudio
}

function getCachedTtsAudio(): HTMLAudioElement | null {
  if (!cachedTtsAudio && typeof Audio !== 'undefined') {
    cachedTtsAudio = new Audio()
  }
  return cachedTtsAudio
}

function resetAudioElement(audio: HTMLAudioElement | null, clearSource = false) {
  if (!audio) return
  audio.onended = null
  audio.onerror = null
  audio.onplay = null
  audio.pause()
  audio.currentTime = 0
  if (clearSource) {
    audio.removeAttribute('src')
    audio.load()
  }
}

export function normalizeTextForTts(raw: string): string {
  return raw
    .replace(/\s*[=;/|]+\s*/g, ', ')
    .replace(/\s+/g, ' ')
    .trim()
}

function shouldRouteWordDirectlyToTts(trimmed: string): boolean {
  if (!trimmed) return false
  if (/[=;/|]/.test(trimmed)) return true
  return trimmed.split(/\s+/).length >= 3
}

function cacheCustomTtsUrl(key: string, objectUrl: string) {
  if (customTtsAudioCache.has(key)) {
    const prev = customTtsAudioCache.get(key)
    customTtsAudioCache.delete(key)
    if (prev && prev !== objectUrl) URL.revokeObjectURL(prev)
  } else if (customTtsAudioCache.size >= MAX_CUSTOM_TTS_CACHE) {
    const oldestKey = customTtsAudioCache.keys().next().value
    if (oldestKey !== undefined) {
      const oldestUrl = customTtsAudioCache.get(oldestKey)
      customTtsAudioCache.delete(oldestKey)
      if (oldestUrl) URL.revokeObjectURL(oldestUrl)
    }
  }
  customTtsAudioCache.set(key, objectUrl)
}

export function cancelWordPracticeAudio() {
  wordPlaybackGeneration++
  ttsPlaybackGeneration++
  if (ttsAbortController) {
    ttsAbortController.abort()
    ttsAbortController = null
  }
  if (typeof speechSynthesis !== 'undefined') {
    speechSynthesis.cancel()
  }
  resetAudioElement(getCachedWordAudio())
  resetAudioElement(getCachedTtsAudio())
}

export function usePlayWordAudio() {
  const settingStore = useSettingStore()

  onMounted(() => {
    // @ts-ignore SSR guard
    if (import.meta.server) return
    getCachedWordAudio()
  })

  function playAudio(word: string, handle: boolean = true, onEnd?: () => void, onPlay?: () => void) {
    const wordAudio = getCachedWordAudio()
    const trimmed = word?.trim() ?? ''
    if (!trimmed || !wordAudio) return
    cancelWordPracticeAudio()
    const generation = ++wordPlaybackGeneration
    let playbackRate = settingStore.wordSoundSpeed
    if (handle) {
      const key = trimmed.toLowerCase()
      const count = activeWordPlayCountMap.get(key) ?? 0
      if (count % 3 !== 0) {
        playbackRate = playbackRate * 0.75
        Toast.success('0.75倍速播放')
      } else {
        Toast.closeAll()
      }
      activeWordPlayCountMap.set(key, count + 1)

      //5秒后重置，以免隔了很久播放，还是0.75倍
      if (resetWordPlayCountTimer) clearTimeout(resetWordPlayCountTimer)
      resetWordPlayCountTimer = setTimeout(() => {
        activeWordPlayCountMap.set(key, 0)
      }, 5000)
    }
    const onended = () => {
      if (generation !== wordPlaybackGeneration) return
      onEnd?.()
    }
    const ttsText = normalizeTextForTts(trimmed)
    let fellBack = false
    const fallbackToTts = () => {
      if (fellBack || generation !== wordPlaybackGeneration) return
      fellBack = true
      resetAudioElement(wordAudio, true)
      const ttsPlay = useTTsPlayAudio()
      ttsPlay(ttsText || trimmed, { rate: playbackRate, onEnd: onended })
    }

    if (shouldRouteWordDirectlyToTts(trimmed)) {
      onPlay?.()
      fallbackToTts()
      return
    }

    // console.log('playAudio-handle', handle, playbackRate)
    const encodedWord = encodeURIComponent(trimmed)
    let url = `${PronunciationApi}${encodedWord}&type=2`
    if (settingStore.soundType === 'uk') {
      url = `${PronunciationApi}${encodedWord}&type=1`
    }
    wordAudio.onended = onended
    wordAudio.onplay = () => onPlay?.()
    wordAudio.onerror = fallbackToTts
    wordAudio.src = url
    wordAudio.volume = settingStore.wordSoundVolume / 100
    wordAudio.playbackRate = playbackRate
    void wordAudio.play().catch(err => {
      if (err && err.name === 'AbortError') return
      fallbackToTts()
    })
  }

  return playAudio
}

function getVoicesAsync() {
  return new Promise<SpeechSynthesisVoice[]>(resolve => {
    const voices = speechSynthesis.getVoices()
    if (voices.length) return resolve(voices)

    let settled = false
    let timer: ReturnType<typeof setTimeout> | null = null
    const finish = () => {
      if (settled) return
      settled = true
      if (timer) clearTimeout(timer)
      speechSynthesis.onvoiceschanged = null
      resolve(speechSynthesis.getVoices())
    }

    speechSynthesis.onvoiceschanged = finish
    timer = setTimeout(finish, 800)
  })
}

function voicePreferenceScore(voice: SpeechSynthesisVoice): number {
  let score = 0
  if (voice.localService) score += 100
  const lang = voice.lang.toLowerCase()
  if (lang === 'en-us') score += 20
  else if (lang === 'en-gb') score += 18
  else if (lang.startsWith('en')) score += 10
  if (/(emma|aria|jenny|david|zira|mark|samantha|daniel|google us|us)/i.test(voice.name)) score += 6
  return score
}

function pickCandidateVoices(voices: SpeechSynthesisVoice[], savedVoiceName?: string): SpeechSynthesisVoice[] {
  const candidates: SpeechSynthesisVoice[] = []
  const seen = new Set<string>()
  const push = (voice?: SpeechSynthesisVoice) => {
    if (!voice || brokenVoiceNames.has(voice.name) || seen.has(voice.name)) return
    seen.add(voice.name)
    candidates.push(voice)
  }

  if (savedVoiceName) {
    push(voices.find(v => v.name === savedVoiceName))
  }

  const enVoices = voices
    .filter(v => v.lang.toLowerCase().startsWith('en') && !brokenVoiceNames.has(v.name))
    .sort((a, b) => voicePreferenceScore(b) - voicePreferenceScore(a))

  for (const voice of enVoices) push(voice)
  return candidates
}

export interface TTsPlayOptions {
  rate?: number
  volume?: number
  pitch?: number
  lang?: string
  onEnd?: () => void
}

function playAudioUrlForTts(
  url: string,
  options: { volume: number; rate: number; generation: number; onEnd?: () => void; onError?: () => void }
) {
  const ttsAudio = getCachedTtsAudio()
  if (!ttsAudio) {
    options.onError?.()
    return
  }
  resetAudioElement(ttsAudio)
  let handledError = false
  const handleError = () => {
    if (handledError || options.generation !== ttsPlaybackGeneration) return
    handledError = true
    resetAudioElement(ttsAudio, true)
    options.onError?.()
  }
  ttsAudio.onended = () => {
    if (options.generation !== ttsPlaybackGeneration) return
    options.onEnd?.()
  }
  ttsAudio.onerror = handleError
  ttsAudio.src = url
  ttsAudio.volume = Math.max(0, Math.min(1, options.volume))
  ttsAudio.playbackRate = Math.max(0.25, Math.min(4, options.rate))
  void ttsAudio.play().catch(err => {
    if (err && err.name === 'AbortError') return
    handleError()
  })
}

export function useTTsPlayAudio() {
  const settingStore = useSettingStore()

  function notifyTtsUnavailableOnce() {
    if (ttsFailureToastShown) return
    ttsFailureToastShown = true
    Toast.warning('当前浏览器语音合成不可用，可在「设置 → 音效设置」切换本地音色或配置自定义 TTS', {
      duration: 6000,
    })
  }

  function tryShortYoudaoFallback(text: string, rate: number, volume: number, generation: number, onEnd?: () => void) {
    const clean = text.trim()
    if (!clean || clean.length > 80 || /\r|\n/.test(clean)) {
      notifyTtsUnavailableOnce()
      onEnd?.()
      return
    }
    const accentType = settingStore.soundType === 'uk' ? 1 : 2
    const url = `${PronunciationApi}${encodeURIComponent(clean)}&type=${accentType}`
    playAudioUrlForTts(url, {
      volume,
      rate,
      generation,
      onEnd,
      onError: () => {
        notifyTtsUnavailableOnce()
        onEnd?.()
      },
    })
  }

  function speakWithBrowserTts(text: string, options: TTsPlayOptions, generation: number) {
    const rate = options.rate ?? settingStore.wordSoundSpeed
    const volume = options.volume ?? settingStore.wordSoundVolume / 100
    if (typeof speechSynthesis === 'undefined') {
      tryShortYoudaoFallback(text, rate, volume, generation, options.onEnd)
      return
    }
    speechSynthesis.cancel() // 防止 Chrome/Edge 队列卡死
    getVoicesAsync().then(voices => {
      if (generation !== ttsPlaybackGeneration) return
      const browserKey = getBrowserKey()
      const savedVoiceName = settingStore?.ttsVoiceMap?.find(v => v.key === browserKey)?.voice
      const candidates = pickCandidateVoices(voices, savedVoiceName)
      let attemptIndex = 0

      const speakNext = () => {
        if (generation !== ttsPlaybackGeneration) return
        const selectedVoice = candidates[attemptIndex]
        // 若没有可用英文音色（且是第一次兜底），仍尝试不指定 voice 播放一次，若再报错就进兜底
        if (!selectedVoice && attemptIndex > 0) {
          tryShortYoudaoFallback(text, rate, volume, generation, options.onEnd)
          return
        }

        const msg = new SpeechSynthesisUtterance(text)
        msg.rate = rate
        msg.volume = volume
        msg.pitch = options.pitch ?? 1
        msg.lang = selectedVoice?.lang || options.lang || 'en-US'
        if (selectedVoice) msg.voice = selectedVoice

        msg.onend = () => {
          if (generation !== ttsPlaybackGeneration) return
          options.onEnd?.()
        }
        msg.onerror = ev => {
          if (generation !== ttsPlaybackGeneration) return
          const errCode = (ev as SpeechSynthesisErrorEvent)?.error
          if (errCode === 'interrupted' || errCode === 'canceled') return
          if (selectedVoice) {
            brokenVoiceNames.add(selectedVoice.name)
            attemptIndex++
            if (attemptIndex < candidates.length) {
              speakNext()
              return
            }
          }
          tryShortYoudaoFallback(text, rate, volume, generation, options.onEnd)
        }

        speechSynthesis.speak(msg)
      }

      speakNext()
    })
  }

  async function speakWithCustomTts(text: string, options: TTsPlayOptions, generation: number) {
    const apiUrl = settingStore.ttsApiUrl.trim()
    if (!apiUrl) {
      speakWithBrowserTts(text, options, generation)
      return
    }

    const rate = Math.max(0.25, Math.min(4, options.rate ?? settingStore.wordSoundSpeed))
    const volume = options.volume ?? settingStore.wordSoundVolume / 100
    const model = settingStore.ttsModel.trim() || 'tts-1'
    const voice = settingStore.ttsVoice.trim() || 'en-US-AriaNeural'
    const cacheKey = `${apiUrl}|${model}|${voice}|${rate.toFixed(2)}|${text}`
    const cachedUrl = customTtsAudioCache.get(cacheKey)

    if (cachedUrl) {
      playAudioUrlForTts(cachedUrl, {
        volume,
        rate: 1,
        generation,
        onEnd: options.onEnd,
        onError: () => {
          customTtsAudioCache.delete(cacheKey)
          speakWithBrowserTts(text, options, generation)
        },
      })
      return
    }

    if (ttsAbortController) ttsAbortController.abort()
    const controller = new AbortController()
    ttsAbortController = controller

    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' }
      const apiKey = settingStore.ttsApiKey.trim()
      if (apiKey) headers.Authorization = `Bearer ${apiKey}`

      const res = await fetch(apiUrl, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          model,
          input: text,
          voice,
          speed: rate,
          response_format: 'mp3',
        }),
        signal: controller.signal,
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)

      const blob = await res.blob()
      if (generation !== ttsPlaybackGeneration || controller.signal.aborted) return

      const objectUrl = URL.createObjectURL(blob)
      cacheCustomTtsUrl(cacheKey, objectUrl)
      playAudioUrlForTts(objectUrl, {
        volume,
        rate: 1,
        generation,
        onEnd: options.onEnd,
        onError: () => speakWithBrowserTts(text, options, generation),
      })
    } catch (err: any) {
      if (err?.name === 'AbortError' || generation !== ttsPlaybackGeneration) return
      console.warn('[TypeScene TTS] 自定义 TTS 请求失败，已回退至浏览器语音:', err)
      if (!customTtsErrorToastShown) {
        customTtsErrorToastShown = true
        Toast.warning('自定义 TTS 请求失败，已自动回退至浏览器语音', { duration: 4000 })
      }
      speakWithBrowserTts(text, options, generation)
    } finally {
      if (ttsAbortController === controller) ttsAbortController = null
    }
  }

  function play(text: string, options: TTsPlayOptions = {}) {
    const normalized = text?.trim()
    if (!normalized) return
    const generation = ++ttsPlaybackGeneration
    if (ttsAbortController) {
      ttsAbortController.abort()
      ttsAbortController = null
    }
    resetAudioElement(getCachedTtsAudio())

    if (settingStore.ttsProvider === 'openai' && settingStore.ttsApiUrl.trim()) {
      void speakWithCustomTts(normalized, options, generation)
      return
    }
    speakWithBrowserTts(normalized, options, generation)
  }

  return play
}

export function usePlayAudio(url: string) {
  const resolvedUrl = url.startsWith('/') ? withAppBaseURL(url) : url
  void new Audio(resolvedUrl).play().catch(() => {})
}

export function getAudioFileUrl(name: string) {
  if (name === '机械键盘') {
    return [
      `/sound/key-sounds/jixie/机械0.mp3`,
      `/sound/key-sounds/jixie/机械1.mp3`,
      `/sound/key-sounds/jixie/机械2.mp3`,
      `/sound/key-sounds/jixie/机械3.mp3`,
    ]
  } else {
    return [`/sound/key-sounds/${name}.mp3`]
  }
}
