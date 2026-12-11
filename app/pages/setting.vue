<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onMounted, ref, watch } from 'vue'
import dayjs from 'dayjs'
import { useSettingStore } from '@/core/stores/setting'
import { getShortcutKey, useEventListener } from '@/core/hooks/event'
import { checkAndUpgradeSaveDict, checkAndUpgradeSaveSetting, cloneDeep, isEmpty, loadJsLib } from '@/core/utils'
import { BaseButton, BaseInput, BasePage, Form, FormItem, type FormType, PopConfirm, Toast, UploadButton } from '@/base'
import { useBaseStore } from '@/core/stores/base'
import {
  APP_NAME,
  APP_VERSION,
  BACKUP_INDEX_KEY,
  DefaultShortcutKeyMap,
  DictId,
  LIB_JS_URL,
  LOCAL_FILE_KEY,
  Origin,
} from '@/core/config/env'
import { get, set } from 'idb-keyval'
import { useRuntimeStore } from '@/core/stores/runtime'
import { useExport } from '@/core/hooks/export'
import Log from '@/components/setting/Log.vue'
import About from '@/components/About.vue'
import CommonSetting from '@/components/setting/CommonSetting.vue'
import FsrsSetting from '@/components/setting/FsrsSetting.vue'
import ArticleSetting from '@/components/setting/ArticleSetting.vue'
import SceneSetting from '@/components/setting/SceneSetting.vue'
import WordSetting from '@/components/setting/WordSetting.vue'
import SoundSetting from '@/components/setting/SoundSetting.vue'
import { checkAndUpgradePracticeWordCache, PRACTICE_ARTICLE_CACHE, PRACTICE_WORD_CACHE } from '@/core/utils/cache'
import { useDataSyncPersistence } from '@/core/composables/useDataSyncPersistence'
import { exportSceneStorageSnapshot, restoreSceneStorageSnapshot } from '@/core/utils/scenes.ts'
import { formatBytes, getLastBackupAt, inspectStorageHealth, type StorageHealthInfo } from '@/core/utils/backupMeta.ts'
import { setTheme } from '@/core/hooks/theme.ts'
import { withAppBaseURL } from '@/core/utils/base-url.ts'
import SettingItem from '@/components/setting/SettingItem.vue'
import { Supabase } from '@/core/utils/supabase.ts'
import BackupGateDialog from '@/components/dialog/BackupGateDialog.vue'
import { createClient } from '@supabase/supabase-js'
import { useRoute } from 'vue-router'
import type { BackupData, Snapshot } from '@/core'

const Dialog = defineAsyncComponent(() => import('@/base/dialog/Dialog.vue'))

type SettingTabKey = 'general' | 'word' | 'article' | 'scene' | 'fsrs' | 'sound' | 'shortcuts' | 'data' | 'about'

type HistoryBackupIndexItem = {
  hash: string
  key: string
  createdAt: number
}

type HistoryBackupMeta = HistoryBackupIndexItem & {
  previousHash?: string | null
}

const route = useRoute()
const { t } = useI18n()
const title = APP_NAME + t('setting_page_title_suffix')
useSeoMeta({
  title,
  description: title,
  ogTitle: title,
  ogDescription: title,
  ogUrl: Origin + route.fullPath,
  twitterTitle: title,
  twitterDescription: title,
})

const settingStore = useSettingStore()
const runtimeStore = useRuntimeStore()
const store = useBaseStore()
const dataSyncPersistence = useDataSyncPersistence()

const config = useRuntimeConfig()
const gitLastCommitHash = ref(config?.public?.latestCommitHash)
const gitLastCommitTime = ref(config?.public?.latestCommitTime)

const activeTab = ref<SettingTabKey>('general')
const legacyToolsOpen = ref(Boolean(Supabase.check() || runtimeStore.isError))
const aboutLogOpen = ref(false)

function applyRouteQuery(q: typeof route.query) {
  const tabParam = typeof q.tab === 'string' ? q.tab : ''
  const subParam = typeof q.sub === 'string' ? q.sub : ''
  const indexParam = typeof q.index === 'string' ? q.index : ''

  if (tabParam === 'practice') {
    activeTab.value = subParam === 'article' || subParam === 'fsrs' ? subParam : 'word'
    return
  }

  if (
    tabParam &&
    ['general', 'word', 'article', 'scene', 'fsrs', 'sound', 'shortcuts', 'data', 'about'].includes(tabParam)
  ) {
    activeTab.value = tabParam as SettingTabKey
    return
  }

  switch (indexParam) {
    case '0':
      activeTab.value = 'general'
      break
    case '1':
      activeTab.value = 'fsrs'
      break
    case '2':
      activeTab.value = 'word'
      break
    case '3':
      activeTab.value = 'article'
      break
    case '4':
      activeTab.value = 'sound'
      break
    case '5':
      activeTab.value = 'data'
      break
    case '6':
      activeTab.value = 'data'
      legacyToolsOpen.value = true
      break
    case '7':
      activeTab.value = 'shortcuts'
      break
    case '8':
      activeTab.value = 'about'
      aboutLogOpen.value = true
      break
    case '9':
      activeTab.value = 'about'
      break
  }
}

watch(
  () => route.query,
  q => applyRouteQuery(q),
  { immediate: true }
)

let editShortcutKey = $ref('')

const disabledDefaultKeyboardEvent = $computed(() => {
  return Boolean(editShortcutKey && activeTab.value === 'shortcuts')
})

watch(
  () => editShortcutKey,
  newVal => {
    if (newVal) {
      nextTick(() => {
        focusShortcutInput()
      })
    }
  }
)

useEventListener('keydown', (e: KeyboardEvent) => {
  if (!disabledDefaultKeyboardEvent) return

  e.preventDefault()
  e.stopPropagation()

  const shortcutKey = getShortcutKey(e)

  if (editShortcutKey) {
    if (shortcutKey === 'Delete') {
      settingStore.shortcutKeyMap[editShortcutKey] = ''
    } else {
      if (
        shortcutKey === 'Ctrl+' ||
        shortcutKey === 'Alt+' ||
        shortcutKey === 'Shift+' ||
        e.key === 'Control' ||
        e.key === 'Alt' ||
        e.key === 'Shift'
      ) {
        return
      }

      for (const [k, v] of Object.entries(settingStore.shortcutKeyMap)) {
        if (v === shortcutKey && k !== editShortcutKey) {
          settingStore.shortcutKeyMap[editShortcutKey] = DefaultShortcutKeyMap[editShortcutKey]
          return Toast.warning(t('shortcut_key_duplicate'))
        }
      }
      settingStore.shortcutKeyMap[editShortcutKey] = shortcutKey
    }
  }
})

function handleInputBlur() {
  editShortcutKey = ''
}

function focusShortcutInput() {
  const inputElements = document.querySelectorAll('.set-key input')
  if (inputElements && inputElements.length > 0) {
    const inputElement = inputElements[0] as HTMLInputElement
    inputElement.focus()
  }
}

function getShortcutKeyName(key: string): string {
  const shortcutKeyNameMap: Record<string, string> = {
    ShowWord: t('shortcut_show_word'),
    EditArticle: t('shortcut_edit_article'),
    Next: t('shortcut_next'),
    Previous: t('shortcut_previous'),
    Ignore: t('shortcut_ignore'),
    ToggleSimple: t('shortcut_toggle_simple'),
    ToggleCollect: t('shortcut_toggle_collect'),
    CollectToDict: t('collect_to_dict'),
    NextChapter: t('shortcut_next_chapter'),
    PreviousChapter: t('shortcut_previous_chapter'),
    NextStep: t('shortcut_next_step'),
    RepeatChapter: t('shortcut_repeat_chapter'),
    DictationChapter: t('shortcut_dictation_chapter'),
    PlayWordPronunciation: t('shortcut_play_word_pronunciation'),
    ToggleShowTranslate: t('shortcut_toggle_show_translate'),
    ToggleDictation: t('shortcut_toggle_dictation'),
    ToggleTheme: t('shortcut_toggle_theme'),
    ToggleConciseMode: t('shortcut_toggle_concise_mode'),
    ToggleToolbar: t('shortcut_toggle_toolbar'),
    TogglePanel: t('shortcut_toggle_panel'),
    RandomWrite: t('shortcut_random_write'),
    KnowWord: t('shortcut_know_word'),
    FuzzyWord: '模糊 / 有印象（自测）',
    UnknownWord: t('shortcut_unknown_word'),
    MasteredWord: t('shortcut_mastered_word'),
    ChooseA: t('shortcut_choose_a'),
    ChooseB: t('shortcut_choose_b'),
    ChooseC: t('shortcut_choose_c'),
    ChooseD: t('shortcut_choose_d'),
    WordTestingNext: '单词测试下一个',
    SelfTestingChooseA: t('shortcut_self_testing_choose_a'),
    SelfTestingChooseB: t('shortcut_self_testing_choose_b'),
    SelfTestingChooseC: t('shortcut_self_testing_choose_c'),
    SelfTestingChooseD: t('shortcut_self_testing_choose_d'),
    PlaySentence1: t('shortcut_play_sentence_1'),
    PlaySentence2: t('shortcut_play_sentence_2'),
    PlaySentence3: t('shortcut_play_sentence_3'),
    PlaySentence4: t('shortcut_play_sentence_4'),
    PlaySentence5: t('shortcut_play_sentence_5'),
    PlaySentence6: t('shortcut_play_sentence_6'),
    PlaySentence7: t('shortcut_play_sentence_7'),
    PlaySentence8: t('shortcut_play_sentence_8'),
    PlaySentence9: t('shortcut_play_sentence_9'),
  }

  return shortcutKeyNameMap[key] || key
}

const SHORTCUT_NAV_KEYS = [
  'Next',
  'Previous',
  'NextStep',
  'NextChapter',
  'PreviousChapter',
  'RepeatChapter',
  'DictationChapter',
  'PlayWordPronunciation',
  'EditArticle',
]

const SHORTCUT_VIEW_KEYS = [
  'ShowWord',
  'ToggleShowTranslate',
  'ToggleDictation',
  'ToggleTheme',
  'ToggleConciseMode',
  'ToggleToolbar',
  'TogglePanel',
  'RandomWrite',
]

const SHORTCUT_REVIEW_KEYS = [
  'KnowWord',
  'FuzzyWord',
  'UnknownWord',
  'MasteredWord',
  'Ignore',
  'ToggleSimple',
  'ToggleCollect',
  'CollectToDict',
  'ChooseA',
  'ChooseB',
  'ChooseC',
  'ChooseD',
  'WordTestingNext',
  'SelfTestingChooseA',
  'SelfTestingChooseB',
  'SelfTestingChooseC',
  'SelfTestingChooseD',
]

const SHORTCUT_SENTENCE_KEYS = [
  'PlaySentence1',
  'PlaySentence2',
  'PlaySentence3',
  'PlaySentence4',
  'PlaySentence5',
  'PlaySentence6',
  'PlaySentence7',
  'PlaySentence8',
  'PlaySentence9',
]

function pickShortcutEntries(keys: string[]): [string, string][] {
  const map = settingStore.shortcutKeyMap ?? {}
  return keys.filter(k => k in map).map(k => [k, map[k] ?? ''])
}

const shortcutGroups = computed(() => {
  const known = new Set([
    ...SHORTCUT_NAV_KEYS,
    ...SHORTCUT_VIEW_KEYS,
    ...SHORTCUT_REVIEW_KEYS,
    ...SHORTCUT_SENTENCE_KEYS,
  ])
  const extraEntries = Object.entries(settingStore.shortcutKeyMap ?? {}).filter(([k]) => !known.has(k))
  const groups = [
    { title: '练习导航与章节', entries: pickShortcutEntries(SHORTCUT_NAV_KEYS) },
    { title: '模式与视图切换', entries: pickShortcutEntries(SHORTCUT_VIEW_KEYS) },
    { title: '单词自测与标记', entries: pickShortcutEntries(SHORTCUT_REVIEW_KEYS) },
  ].filter(g => g.entries.length > 0)

  if (extraEntries.length > 0) {
    groups.push({ title: '其他快捷键', entries: extraEntries as [string, string][] })
  }
  return groups
})

const sentenceShortcutEntries = computed(() => pickShortcutEntries(SHORTCUT_SENTENCE_KEYS))

function resetShortcutKeyMap() {
  editShortcutKey = ''
  settingStore.shortcutKeyMap = cloneDeep(DefaultShortcutKeyMap)
  Toast.success(t('restore_success'))
}

let importLoading = $ref(false)
let configLoading = $ref(false)

const { loading: exportLoading, exportData, getExportedData } = useExport()

let storageHealth = $ref<StorageHealthInfo>({ persisted: 'unsupported', usageBytes: null, quotaBytes: null })
let lastBackupAt = $ref<number | null>(null)
let sceneEndingCount = $ref(0)

async function refreshStorageHealth() {
  lastBackupAt = getLastBackupAt()
  try {
    const snap = exportSceneStorageSnapshot()
    sceneEndingCount = Object.values(snap.progress ?? {}).reduce(
      (sum, list) => sum + (Array.isArray(list) ? list.length : 0),
      0
    )
  } catch {
    sceneEndingCount = 0
  }
  storageHealth = await inspectStorageHealth()
}

async function handleExportData() {
  await exportData()
  await refreshStorageHealth()
}

const persistedStatusLabel = $computed(() => {
  if (storageHealth.persisted === 'granted') return '已获持久化保护'
  if (storageHealth.persisted === 'ungranted') return '默认本地存储'
  return '本地存储'
})

const storageUsageLabel = $computed(() => {
  if (storageHealth.usageBytes === null) return persistedStatusLabel
  return `${persistedStatusLabel} · 已用 ${formatBytes(storageHealth.usageBytes)}`
})

const lastBackupLabel = $computed(() => {
  if (!lastBackupAt) return '尚未手动备份'
  return dayjs(lastBackupAt).format('YYYY-MM-DD HH:mm')
})

const localRecordSummary = $computed(() => {
  const fsrsCount = Object.keys(store.fsrsData ?? {}).length
  const studyDaySet = new Set<string>()
  for (const book of store.word.bookList ?? []) {
    for (const stat of book.statistics ?? []) {
      if (stat?.startDate) studyDaySet.add(dayjs(stat.startDate).format('YYYY-MM-DD'))
    }
  }
  return `FSRS 记忆卡片 ${fsrsCount} 条 · 累计学习 ${studyDaySet.size} 天 · 情景结局解锁 ${sceneEndingCount} 个`
})

onMounted(() => {
  refreshStorageHealth()
})

function upgradeImportedPracticeWordCache(data: BackupData['val']) {
  data[PRACTICE_WORD_CACHE.key] = checkAndUpgradePracticeWordCache(data[PRACTICE_WORD_CACHE.key], data.setting.val)
}

async function importJson(str: string) {
  importLoading = true
  let obj: BackupData = {
    version: -1,
    val: {
      setting: { val: {}, version: 0 },
      dict: { val: {}, version: 0 },
      [PRACTICE_WORD_CACHE.key]: null,
      [PRACTICE_ARTICLE_CACHE.key]: null,
      [APP_VERSION.key]: null,
    },
  }
  try {
    obj = JSON.parse(str)
    const data = obj.val
    data.dict.val = await checkAndUpgradeSaveDict(data.dict)
    data.setting.val = await checkAndUpgradeSaveSetting(data.setting)
    upgradeImportedPracticeWordCache(data)
    if (obj.version === 4) {
      if (!isEmpty(data?.[APP_VERSION.key])) {
        data.setting.val.webAppVersion = data?.[APP_VERSION.key]
      }
    }
    const hasRemote = Supabase.check()
    runtimeStore.globalLoading = true
    const pushOk = await dataSyncPersistence.forcePushLocalDataToRemote(data)
    runtimeStore.globalLoading = false
    if (pushOk) {
      Toast.success(t('import_success_overwrite_remote'))
    } else {
      Toast.success(hasRemote ? t('import_success_push_failed') : t('import_success'))
    }
    runtimeStore.isNew = APP_VERSION.version > Number(data.setting?.val?.webAppVersion ?? APP_VERSION.version)
    data.setting.val.load = true
    settingStore.setState(data.setting.val)
    setTheme(data.setting.val.theme)
    data.dict.val.load = true
    store.setState(data.dict.val)
    if (data?.scenes?.val) {
      restoreSceneStorageSnapshot(data.scenes.val)
    }
    showBackupGate = false
  } catch (err) {
    return Toast.error(t('import_failed'))
  } finally {
    importLoading = false
  }
}

async function importData(e) {
  importLoading = true
  const file = e.target.files[0]
  if (!file) return (importLoading = false)
  if (file.name.endsWith('.json')) {
    const reader = new FileReader()
    reader.onload = function (v) {
      const str: any = v.target.result
      if (str) {
        importJson(str)
      }
    }
    reader.readAsText(file)
  } else if (file.name.endsWith('.zip')) {
    try {
      const JSZip = await loadJsLib('JSZip', LIB_JS_URL.JSZIP)
      const zip = await JSZip.loadAsync(file)

      const dataFile = zip.file('data.json')
      if (!dataFile) {
        return Toast.error(t('missing_data_json'))
      }

      const mp3Folder = zip.folder('mp3')
      if (mp3Folder) {
        const records: { id: string; file: Blob }[] = []
        for (const filename in zip.files) {
          if (filename.startsWith('mp3/') && filename.endsWith('.mp3')) {
            const entry = zip.file(filename)
            if (!entry) continue
            const blob = await entry.async('blob')
            const id = filename.replace(/^mp3\//, '').replace(/\.mp3$/, '')
            records.push({ id, file: blob })
          }
        }
        await set(LOCAL_FILE_KEY, records)
      }

      const str = await dataFile.async('string')
      await importJson(str)
    } catch (e) {
      Toast.error(e?.message || e || t('import_failed'))
    } finally {
      importLoading = false
    }
  } else {
    Toast.error(t('unsupported_file_type'))
  }
  importLoading = false
}

let showBackupGate = $ref(false)
let showHistoryDialog = $ref(false)
let pendingNextAction = $ref<'import' | 'supabase_save' | 'restore_history' | ''>('')
let historyBackups = $ref<HistoryBackupMeta[]>([])
let restoreTarget = $ref<HistoryBackupMeta | null>(null)
let restoreLoading = $ref(false)
let showSbFirstSyncChoiceDialog = $ref(false)
let sbSyncChoiceLoading = $ref(false)

function openGate(type) {
  pendingNextAction = type
  showBackupGate = true
}

async function openHistoryDialog() {
  const raw = (await get(BACKUP_INDEX_KEY)) as HistoryBackupIndexItem[] | undefined
  const index = Array.isArray(raw)
    ? raw.filter(item => item && typeof item.hash === 'string' && typeof item.key === 'string')
    : []
  const items: HistoryBackupMeta[] = []
  for (const item of index) {
    const snapshot = (await get(item.key)) as { meta?: { previousHash?: string | null } } | undefined
    items.push({
      ...item,
      previousHash: snapshot?.meta?.previousHash ?? null,
    })
  }
  historyBackups = items.sort((a, b) => b.createdAt - a.createdAt)
  showHistoryDialog = true
}

function formatHistoryTime(timestamp: number): string {
  return new Date(timestamp).toLocaleString()
}

function openHistoryRestoreGate(item: HistoryBackupMeta) {
  restoreTarget = item
  openGate('restore_history')
}

function openSupabaseSaveGate() {
  sbFormRef?.validate(valid => {
    if (!valid) return
    openGate('supabase_save')
  })
}

async function restoreHistoryData() {
  if (!restoreTarget) return
  if (restoreLoading) return
  restoreLoading = true
  try {
    const { data: val }: Snapshot = await get(restoreTarget.key)
    const data: BackupData['val'] = {
      setting: JSON.parse(String(val.setting)),
      dict: JSON.parse(String(val.dict)),
      [PRACTICE_WORD_CACHE.key]: JSON.parse(String(val[PRACTICE_WORD_CACHE.key])),
      [PRACTICE_ARTICLE_CACHE.key]: JSON.parse(String(val[PRACTICE_ARTICLE_CACHE.key])),
    }
    data.dict.val = await checkAndUpgradeSaveDict(data.dict)
    data.setting.val = await checkAndUpgradeSaveSetting(data.setting)
    upgradeImportedPracticeWordCache(data)

    const hasRemote = Supabase.check()
    runtimeStore.globalLoading = true
    const pushOk = await dataSyncPersistence.forcePushLocalDataToRemote(data)
    runtimeStore.globalLoading = false
    if (pushOk) {
      Toast.success(t('history_restore_success_overwrite_remote'))
    } else {
      Toast.success(hasRemote ? t('history_restore_success_push_failed') : t('restore_success_short'))
    }
    runtimeStore.isNew = APP_VERSION.version > Number(data.setting?.val?.webAppVersion ?? APP_VERSION.version)
    data.setting.val.load = true
    settingStore.setState(data.setting.val)
    setTheme(data.setting.val.theme)
    data.dict.val.load = true
    store.setState(data.dict.val)
    showBackupGate = false
    showHistoryDialog = false
  } catch (error) {
    Toast.error(t('restore_failed') + ((error as Error)?.message ?? String(error)))
  } finally {
    restoreLoading = false
  }
}

let tempSbInstance = null

async function onSbFirstSyncChoice(action: 'push_local' | 'pull_remote') {
  if (sbSyncChoiceLoading) return
  sbSyncChoiceLoading = true
  try {
    if (action === 'push_local') {
      const localData = await getExportedData()
      const ok = await dataSyncPersistence.forcePushLocalDataToRemote(localData.val, tempSbInstance)
      if (!ok) throw new Error(t('push_local_failed'))
      Toast.success(t('push_local_success'))
    } else {
      const ok = await dataSyncPersistence.pullAllRemoteToLocal(tempSbInstance)
      if (!ok) throw new Error(t('pull_remote_failed'))
      Toast.success(t('pull_remote_success'))
    }
    Supabase.setStatus('success')
    sbStatus = Supabase.getStatus()
    Supabase.saveConfig(sbForm?.url, sbForm?.key)
    showSbFirstSyncChoiceDialog = false
  } catch (error) {
    const msg = (error as Error)?.message ?? String(error)
    Supabase.setStatus('error', msg)
    sbStatus = Supabase.getStatus()
    Toast.error(t('sync_error_with_msg') + msg)
  } finally {
    sbSyncChoiceLoading = false
  }
}

function transferOk() {
  setTimeout(() => {
    window.location.href = withAppBaseURL('/words')
  }, 1500)
}

async function clearAllData() {
  await dataSyncPersistence.clear()
  Supabase.removeConfig()
  sbForm.url = ''
  sbForm.key = ''
  sbStatus = { status: 'idle', statusMessage: undefined }
  Toast.success(t('clear_success'))
}

let sbFormRef = $ref<FormType>()
const initialSbConfig = Supabase.getConfig()
let sbForm = $ref({
  url: initialSbConfig?.url ?? '',
  key: initialSbConfig?.key ?? '',
})
let sbStatus = $ref(Supabase.getStatus())
watch(
  () => activeTab.value,
  tab => {
    if (tab === 'data') {
      sbStatus = Supabase.getStatus()
      refreshStorageHealth()
    }
  }
)

const sbFormRules = {
  url: [{ required: true, message: t('supabase_url_required'), trigger: 'blur' }],
  key: [{ required: true, message: t('supabase_key_required'), trigger: 'blur' }],
}

const canSyncToServe = $computed(() => {
  const bookList = store.article.bookList.filter(v => v.custom || String(v.id) === DictId.articleCollect)
  const audioFileIdList = []
  bookList.forEach(v => {
    v.articles
      .filter(s => !s.audioSrc && s.audioFileId)
      .forEach(a => {
        audioFileIdList.push(a.audioFileId)
      })
  })
  return audioFileIdList.length === 0
})

async function doSaveSbConfig() {
  if (configLoading) return
  showBackupGate = false
  configLoading = true
  tempSbInstance = createClient(sbForm?.url, sbForm?.key)
  try {
    const { data: existingData, error: checkError } = await tempSbInstance.from('typewords_data').select('type')
    if (checkError) {
      Supabase.setStatus('error', checkError?.message ?? t('table_not_exist'))
      sbStatus = Supabase.getStatus()
      Toast.error(t('table_not_exist'))
    } else {
      const rows = (existingData ?? []) as { type: string }[]
      const existingTypes = rows.map(d => d.type)
      const defaultData = [
        { type: 'dict', data: {} },
        { type: 'setting', data: {} },
        { type: 'practice_word', data: {} },
        { type: 'practice_article', data: {} },
      ]
      for (const item of defaultData) {
        if (!existingTypes.includes(item.type)) {
          await (tempSbInstance as any).from('typewords_data').insert(item)
        }
      }
      const { data: hasVersionData, error: versionError } = await (tempSbInstance as any)
        .from('typewords_data')
        .select('type, data_version')
        .in('type', ['dict', 'setting', 'practice_word', 'practice_article'])
        .not('data_version', 'is', null)
      if (versionError) {
        throw new Error(versionError?.message ?? String(versionError))
      }
      const hasRemoteVersionData = Array.isArray(hasVersionData) && hasVersionData.length > 0

      if (hasRemoteVersionData) {
        showSbFirstSyncChoiceDialog = true
      } else {
        Supabase.setStatus('success')
        sbStatus = Supabase.getStatus()
        await onSbFirstSyncChoice('push_local')
        Toast.success(t('save_success'))
        Supabase.saveConfig(sbForm?.url, sbForm?.key)
        transferOk()
      }
    }
  } catch (error) {
    const msg = (error as Error)?.message ?? String(error)
    Supabase.setStatus('error', msg)
    sbStatus = Supabase.getStatus()
    Toast.error(t('error_occurred') + msg)
  } finally {
    configLoading = false
  }
}

function removeSbConfig() {
  sbFormRef?.validate(async valid => {
    if (valid) {
      Supabase.removeConfig()
      sbForm.url = ''
      sbForm.key = ''
      sbStatus = { status: 'idle', statusMessage: undefined }
      Toast.success(t('clear_success'))
      setTimeout(() => {
        location.href = withAppBaseURL('/words')
      }, 1000)
    }
  })
}

function disable360() {
  const disabled = localStorage.getItem('disable360')
  if (disabled) {
    localStorage.removeItem('disable360')
    Toast.success('已清除')
  } else {
    localStorage.setItem('disable360', '1')
    Toast.success('已设置')
  }
}
</script>

<template>
  <BasePage>
    <div class="setting text-md card flex flex-col" style="height: calc(100vh - 3rem)">
      <div class="setting-header">
        <div class="page-title">{{ $t('setting') }}</div>
      </div>

      <div class="flex flex-1 overflow-hidden gap-5">
        <div class="left">
          <div class="tabs">
            <div class="tab-group-label">基础</div>
            <div class="tab" :class="activeTab === 'general' && 'active'" @click="activeTab = 'general'">
              <IconFluentSettings20Regular />
              <span>外观与通用</span>
            </div>

            <div class="tab-group-label">学习模块</div>
            <div class="tab" :class="activeTab === 'word' && 'active'" @click="activeTab = 'word'">
              <IconFluentTextUnderlineDouble20Regular />
              <span>{{ $t('word_settings') }}</span>
            </div>
            <div class="tab" :class="activeTab === 'article' && 'active'" @click="activeTab = 'article'">
              <IconFluentBookLetter20Regular />
              <span>{{ $t('article_settings') }}</span>
            </div>
            <div class="tab" :class="activeTab === 'scene' && 'active'" @click="activeTab = 'scene'">
              <IconFluentChatBubblesQuestion20Regular />
              <span>情景实战</span>
            </div>
            <div class="tab" :class="activeTab === 'fsrs' && 'active'" @click="activeTab = 'fsrs'">
              <IconFluentBot20Regular />
              <span>记忆曲线</span>
            </div>
            <div class="tab" :class="activeTab === 'sound' && 'active'" @click="activeTab = 'sound'">
              <IconClarityVolumeUpLine />
              <span>声音与音效</span>
            </div>

            <div class="tab-group-label">系统</div>
            <div class="tab" :class="activeTab === 'shortcuts' && 'active'" @click="activeTab = 'shortcuts'">
              <IconFluentKeyboardLayoutFloat20Regular />
              <span>{{ $t('shortcut_settings') }}</span>
            </div>
            <div class="tab" :class="activeTab === 'data' && 'active'" @click="activeTab = 'data'">
              <IconFluentDatabasePerson20Regular />
              <span>数据与备份</span>
              <div class="red-point" v-if="runtimeStore.isError"></div>
            </div>
            <div class="tab" :class="activeTab === 'about' && 'active'" @click="activeTab = 'about'">
              <IconFluentPerson20Regular />
              <span>{{ $t('about') }}</span>
            </div>
          </div>
        </div>

        <div class="col-line"></div>

        <div class="flex-1 overflow-y-auto overflow-x-hidden pr-3 content">
          <CommonSetting v-if="activeTab === 'general'" />
          <WordSetting v-else-if="activeTab === 'word'" />
          <ArticleSetting v-else-if="activeTab === 'article'" />
          <SceneSetting v-else-if="activeTab === 'scene'" />
          <FsrsSetting v-else-if="activeTab === 'fsrs'" />
          <SoundSetting v-else-if="activeTab === 'sound'" />

          <!-- 4. 快捷键 -->
          <div v-else-if="activeTab === 'shortcuts'" class="ts-setting-sections">
            <div class="shortcut-toolbar">
              <span class="text-xs text-[var(--color-sub-text)]">
                点击任意快捷键即可重新录入（按 Delete 清空）
              </span>
              <BaseButton size="small" @click="resetShortcutKeyMap">{{ $t('restore_default') }}</BaseButton>
            </div>

            <section v-for="group in shortcutGroups" :key="group.title" class="ts-setting-group">
              <div class="ts-setting-group-title">{{ group.title }}</div>
              <div class="ts-setting-card">
                <div v-for="[keyName, keyVal] in group.entries" :key="keyName" class="shortcut-row">
                  <span class="shortcut-label">{{ getShortcutKeyName(keyName) }}</span>
                  <div class="shortcut-control" @click="editShortcutKey = keyName">
                    <div class="set-key" v-if="editShortcutKey === keyName">
                      <input
                        ref="shortcutInput"
                        :value="keyVal ? keyVal : $t('no_shortcut_set')"
                        readonly
                        type="text"
                        @blur="handleInputBlur"
                      />
                      <span class="shortcut-hint" @click.stop="editShortcutKey = ''">
                        {{ $t('press_key_to_set') }} ·
                        <span class="text-red! cursor-pointer">{{ $t('click_here_when_done') }}</span>
                      </span>
                    </div>
                    <kbd v-else-if="keyVal" class="shortcut-kbd">{{ keyVal }}</kbd>
                    <span v-else class="shortcut-empty">{{ $t('no_shortcut_set') }}</span>
                  </div>
                </div>
              </div>
            </section>

            <details v-if="sentenceShortcutEntries.length" class="ts-setting-foldout">
              <summary>例句播报快捷键（Ctrl+1~9，默认折叠）</summary>
              <div class="mt-2">
                <div
                  v-for="([keyName, keyVal], idx) in sentenceShortcutEntries"
                  :key="keyName"
                  class="shortcut-row"
                  :class="{ 'ts-setting-card-divider': idx > 0 }"
                >
                  <span class="shortcut-label">{{ getShortcutKeyName(keyName) }}</span>
                  <div class="shortcut-control" @click="editShortcutKey = keyName">
                    <div class="set-key" v-if="editShortcutKey === keyName">
                      <input
                        ref="shortcutInput"
                        :value="keyVal ? keyVal : $t('no_shortcut_set')"
                        readonly
                        type="text"
                        @blur="handleInputBlur"
                      />
                      <span class="shortcut-hint" @click.stop="editShortcutKey = ''">
                        {{ $t('press_key_to_set') }} ·
                        <span class="text-red! cursor-pointer">{{ $t('click_here_when_done') }}</span>
                      </span>
                    </div>
                    <kbd v-else-if="keyVal" class="shortcut-kbd">{{ keyVal }}</kbd>
                    <span v-else class="shortcut-empty">{{ $t('no_shortcut_set') }}</span>
                  </div>
                </div>
              </div>
            </details>
          </div>

          <!-- 5. 数据与备份 -->
          <div v-else-if="activeTab === 'data'" class="ts-setting-sections">
            <section class="ts-setting-group">
              <div class="ts-setting-group-title">本地存储状态</div>
              <div class="ts-setting-card">
                <SettingItem
                  title="存储位置与持久化"
                  desc="所有词书、记忆曲线与情景进度均存在当前浏览器本地（IndexedDB）；网页版与 Windows 便携版可通过 .zip 备份互通"
                >
                  <span
                    class="data-status-pill"
                    :class="{ 'is-protected': storageHealth.persisted === 'granted' }"
                  >
                    {{ storageUsageLabel }}
                  </span>
                </SettingItem>

                <SettingItem title="当前已保存记录" :desc="localRecordSummary" />

                <SettingItem
                  title="上次手动备份"
                  desc="清空浏览器网站数据、使用无痕窗口或更换设备前，建议先导出一次备份"
                >
                  <span class="data-status-text">{{ lastBackupLabel }}</span>
                </SettingItem>
              </div>
            </section>

            <section class="ts-setting-group">
              <div class="ts-setting-group-title">本地备份与恢复</div>
              <div class="ts-setting-card">
                <SettingItem
                  :title="$t('export_data_title')"
                  :desc="`${$t('data_saved_locally')}${$t('export_data_desc_suffix', { appName: APP_NAME })}（${$t('export_zip_hint')}）`"
                >
                  <BaseButton size="small" :loading="exportLoading" @click="handleExportData">
                    {{ $t('export_data_backup') }}
                  </BaseButton>
                </SettingItem>

                <SettingItem
                  :title="$t('import_data_title')"
                  desc="从导出的 .json 或 .zip 备份恢复全部词书、设置与进度，导入后将覆盖当前本地数据"
                >
                  <BaseButton size="small" @click="openGate('import')" :loading="importLoading">
                    {{ $t('import_data_restore') }}
                  </BaseButton>
                </SettingItem>

                <SettingItem
                  :title="$t('history_data')"
                  desc="查看系统自动保留的本地快照，可在误操作后快速回滚"
                >
                  <BaseButton size="small" type="info" @click="openHistoryDialog">
                    查看历史快照
                  </BaseButton>
                </SettingItem>
              </div>
            </section>

            <section class="ts-setting-group">
              <div class="ts-setting-group-title">重置本地数据</div>
              <div class="ts-setting-card">
                <SettingItem
                  :title="$t('clear_all_data')"
                  desc="清空当前设备中的词典进度、情景结局解锁、素材本及全部设置（不可撤销，建议先导出备份）"
                >
                  <PopConfirm :title="$t('clear_all_data_confirm')" @confirm="clearAllData">
                    <BaseButton size="small" type="orange">{{ $t('clear_all_data') }}</BaseButton>
                  </PopConfirm>
                </SettingItem>
              </div>
            </section>

            <details class="ts-setting-foldout" :open="legacyToolsOpen">
              <summary>旧版与兼容工具（Supabase 同步 / 360 兼容开关）</summary>
              <div class="legacy-tools-body">
                <div class="legacy-warning">
                  提示：Supabase 为上游遗留实验同步通道，较易失败；日常跨设备迁移建议优先使用上方「导出数据 / 导入数据」。
                </div>

                <SettingItem :title="$t('supabase_config')" :desc="$t('supabase_config_desc')">
                  <div v-if="sbStatus.status !== 'idle'" class="text-xs">
                    <span v-if="sbStatus.status === 'success'" class="text-green">{{ $t('sync_status_running') }}</span>
                    <span v-else-if="sbStatus.status === 'error'" class="text-red">
                      {{ $t('sync_status_failed') }}{{ sbStatus.statusMessage ? `（${sbStatus.statusMessage}）` : '' }}
                    </span>
                    <span v-else-if="sbStatus.status === 'syncing'">{{ $t('sync_status_syncing') }}</span>
                  </div>
                </SettingItem>

                <div class="text-xs text-[var(--color-sub-text)] space-y-1 mb-3">
                  <div>
                    {{ $t('supabase_website') }}
                    <a href="https://supabase.com/" target="_blank" rel="noopener noreferrer">https://supabase.com/</a>
                  </div>
                  <div>{{ $t('supabase_intro', { appName: APP_NAME }) }}</div>
                </div>

                <div class="relative">
                  <Form ref="sbFormRef" :rules="sbFormRules" :model="sbForm">
                    <FormItem label="Url" prop="url">
                      <BaseInput v-model="sbForm.url" />
                    </FormItem>
                    <FormItem label="Key" prop="key">
                      <BaseInput v-model="sbForm.key" />
                    </FormItem>
                  </Form>
                  <div class="flex justify-end gap-2">
                    <BaseButton size="small" @click="removeSbConfig" :disabled="!canSyncToServe">
                      {{ $t('delete_config') }}
                    </BaseButton>
                    <BaseButton
                      size="small"
                      @click="openSupabaseSaveGate"
                      :loading="configLoading"
                      :disabled="!canSyncToServe"
                    >
                      {{ runtimeStore.isError ? $t('retry') : $t('save_config') }}
                    </BaseButton>
                  </div>
                  <div class="sb-disabled-overlay" v-if="!canSyncToServe">
                    <div class="text-red text-sm">{{ $t('custom_audio_sync_disabled') }}</div>
                  </div>
                </div>

                <div class="ts-setting-card-divider mt-4 pt-2">
                  <SettingItem
                    title="Mac 版 360 极速浏览器导出兼容"
                    desc="仅适用于 Mac 端 360 极速浏览器卡死导出弹窗时使用；开启后会禁用常规导出"
                  >
                    <PopConfirm
                      title="仅适用于 Mac 版 360 极速浏览器，开启后会使导出功能失效，确认切换吗？"
                      @confirm="disable360"
                    >
                      <BaseButton size="small" type="info">切换跳过导出</BaseButton>
                    </PopConfirm>
                  </SettingItem>
                </div>
              </div>
            </details>
          </div>

          <!-- 6. 关于 -->
          <div v-else-if="activeTab === 'about'" class="ts-setting-sections">
            <About />

            <details class="ts-setting-foldout" :open="aboutLogOpen">
              <summary>TypeScene 版本更新记录</summary>
              <div class="mt-3">
                <Log />
              </div>
            </details>

            <div class="text-xs text-[var(--color-sub-text)]">Build {{ gitLastCommitHash }} {{ gitLastCommitTime }}</div>
          </div>
        </div>
      </div>
    </div>
  </BasePage>

  <BackupGateDialog v-model="showBackupGate">
    <template v-slot="{ disabled }">
      <BaseButton
        size="large"
        @click="doSaveSbConfig"
        :disabled="disabled"
        v-if="pendingNextAction === 'supabase_save'"
        >{{ runtimeStore.isError ? $t('retry') : $t('save_config') }}</BaseButton
      >
      <BaseButton
        size="large"
        v-else-if="pendingNextAction === 'restore_history'"
        @click="restoreHistoryData"
        :disabled="disabled"
        :loading="restoreLoading"
      >
        {{ $t('restore_history_data') }}
      </BaseButton>

      <UploadButton
        @change="importData"
        :disabled="disabled"
        :loading="importLoading"
        accept="application/json,.zip,application/zip"
        v-else
      >
        {{ $t('import_data_restore') }}
      </UploadButton>
    </template>
  </BackupGateDialog>

  <Dialog v-model="showHistoryDialog" :title="$t('history_data_dialog_title')">
    <div class="p-4 w-120 max-h-100 overflow-auto">
      <div v-if="!historyBackups.length" class="color-gray">{{ $t('no_history_data') }}</div>
      <div v-else class="flex flex-col gap-3">
        <div>{{ $t('history_data_desc', { appName: APP_NAME }) }}</div>
        <div
          v-for="(item, i) in historyBackups"
          :key="item.key"
          class="border border-[var(--color-line)] rounded-md p-2 flex justify-between items-center gap-2"
        >
          <div>
            <div>{{ i + 1 }}{{ $t('index_version_label') }}{{ item.hash }}</div>
            <div class="text-xs text-[var(--color-sub-text)]">
              {{ $t('auto_backup_time') }}{{ formatHistoryTime(item.createdAt) }}
            </div>
          </div>
          <BaseButton size="small" @click="openHistoryRestoreGate(item)" :disabled="restoreLoading">
            {{ $t('restore_this_version') }}
          </BaseButton>
        </div>
      </div>
    </div>
  </Dialog>

  <Dialog v-model="showSbFirstSyncChoiceDialog" :title="$t('remote_data_detected_title')">
    <div class="p-4 w-120">
      <div>{{ $t('remote_data_detected_desc') }}</div>
      <div class="color-gray mt-2">{{ $t('push_local_desc') }}</div>
      <div class="color-gray">{{ $t('pull_remote_desc') }}</div>
      <div class="flex justify-end gap-2 mt-4">
        <BaseButton size="large" :loading="sbSyncChoiceLoading" @click="onSbFirstSyncChoice('push_local')">{{
          $t('push_local')
        }}</BaseButton>
        <BaseButton size="large" :loading="sbSyncChoiceLoading" @click="onSbFirstSyncChoice('pull_remote')">{{
          $t('pull_remote')
        }}</BaseButton>
      </div>
    </div>
  </Dialog>
</template>

<style scoped lang="scss">
.col-line {
  border-right: 1px solid var(--color-line);
}

.setting {
  .setting-header {
    display: flex;
    align-items: center;
    justify-content: center;
    padding-bottom: 0.75rem;
    margin-bottom: 0.5rem;
    border-bottom: 1px solid var(--color-line);
  }

  .left {
    display: flex;
    flex-direction: column;
    align-items: center;

    .tabs {
      padding: 0.25rem 0;
      display: flex;
      flex-direction: column;
      gap: 0.25rem;

      .tab-group-label {
        padding: 0.55rem 0.65rem 0.2rem;
        font-size: 0.72rem;
        font-weight: 600;
        color: var(--color-sub-text);
        letter-spacing: 0.04em;

        &:first-child {
          padding-top: 0.15rem;
        }

        @media (max-width: 1024px) {
          display: none;
        }
      }

      .tab {
        @apply cursor-pointer flex items-center relative;
        border-radius: 0.5rem;
        @apply w-auto px-2.5 py-2 lg:w-40;
        gap: 0.55rem;
        font-size: 0.92rem;
        color: var(--color-main-text);
        transition:
          background-color 0.15s ease,
          color 0.15s ease;

        svg {
          @apply text-lg shrink-0;
        }

        &:hover {
          background: var(--color-fourth);
        }

        &.active {
          background: var(--color-fourth);
          color: var(--color-article);
          font-weight: 600;
        }
      }
    }
  }

  .content {
    .shortcut-toolbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
      flex-wrap: wrap;
    }

    .shortcut-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 1rem;
      min-height: 2.65rem;
      padding: 0.35rem 0;

      & + .shortcut-row {
        border-top: 1px solid var(--color-line);
      }
    }

    .shortcut-label {
      font-size: 0.92rem;
      color: var(--color-main-text);
    }

    .shortcut-control {
      display: flex;
      align-items: center;
      justify-content: flex-end;
      cursor: pointer;
    }

    .shortcut-kbd {
      display: inline-flex;
      align-items: center;
      padding: 0.18rem 0.55rem;
      border-radius: 0.38rem;
      border: 1px solid var(--color-line);
      background: var(--color-second);
      color: var(--color-article);
      font-family: var(--word-font-family);
      font-size: 0.82rem;
      line-height: 1.3;
    }

    .shortcut-empty {
      font-size: 0.82rem;
      color: var(--color-sub-text);
    }

    .set-key {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      justify-content: flex-end;
      gap: 0.4rem;

      input {
        width: 8.5rem;
        box-sizing: border-box;
        height: 1.85rem;
        outline: none;
        font-size: 0.88rem;
        border: 1px solid var(--color-select-bg);
        border-radius: 0.35rem;
        padding: 0 0.45rem;
        background: var(--color-second);
        color: var(--color-main-text);
      }
    }

    .shortcut-hint {
      font-size: 0.78rem;
      color: var(--color-sub-text);
    }

    .legacy-tools-body {
      margin-top: 0.75rem;
    }

    .data-status-pill {
      display: inline-flex;
      align-items: center;
      padding: 0.2rem 0.6rem;
      border-radius: 999px;
      border: 1px solid var(--color-line);
      background: var(--color-second);
      color: var(--color-sub-text);
      font-size: 0.78rem;
      white-space: nowrap;

      &.is-protected {
        color: var(--color-article);
        border-color: var(--color-select-bg);
      }
    }

    .data-status-text {
      font-size: 0.82rem;
      color: var(--color-sub-text);
      white-space: nowrap;
    }

    .legacy-warning {
      font-size: 0.82rem;
      color: var(--color-sub-text);
      background: var(--color-second);
      border: 1px solid var(--color-line);
      border-radius: 0.5rem;
      padding: 0.55rem 0.75rem;
      margin-bottom: 0.4rem;
    }

    .sb-disabled-overlay {
      position: absolute;
      inset: 0;
      background: var(--color-card-bg);
      opacity: 0.92;
      cursor: not-allowed;
      z-index: 10;
      display: flex;
      align-items: center;
      justify-content: center;
      border-radius: 0.5rem;
    }
  }
}
</style>
