<script setup lang="tsx">
import {
  BackIcon,
  BaseButton,
  BaseIcon,
  BaseInput,
  BasePage,
  DeleteIcon,
  Form,
  FormItem,
  PopConfirm,
  Textarea,
  Toast,
  type FormRules,
  type FormType,
} from '@/base'
import { queryWord } from '@/core/apis/words.ts'
import EditBook from '@/components/article/EditBook.vue'
import BaseTable from '@/components/BaseTable.vue'
import PracticeSettingDialog from '@/components/word/PracticeSettingDialog.vue'
import WordItem from '@/components/word/WordItem.vue'
import { flushStatToStore, usePracticeWordPersistence } from '@/core/composables/usePracticePersistence'
import { useDataSyncPersistence } from '@/core/composables/useDataSyncPersistence'
import { DICT_LIST, LIB_JS_URL, TourConfig } from '@/core/config/env.ts'
import { getCurrentStudyWord } from '@/core/hooks/dict.ts'
import { useBaseStore } from '@/core/stores/base.ts'
import { useRuntimeStore } from '@/core/stores/runtime.ts'
import { useSettingStore } from '@/core/stores/setting.ts'
import { Sort, WordPracticeMode } from '@/core/types/enum.ts'
import { getDefaultDict, getDefaultWord } from '@/core/types/func.ts'
import type { Dict, Word } from '@/core/types/types.ts'
import {
  _getDictDataByUrl,
  _nextTick,
  applyDictWordOrder,
  convertToWord,
  createShuffleSeed,
  ensureCustomDictCopy,
  isMobile,
  isSameDictResource,
  loadJsLib,
  reverse,
  seededShuffle,
  shuffle,
  useNav,
} from '@/core/utils'
import { fetchDictListJson } from '@/core/utils/dictList'
import { getPracticeWordCacheLocal } from '@/core/utils/cache.ts'
import saveAs from 'file-saver'
import { computed, onMounted, reactive, ref, shallowReactive, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

const runtimeStore = useRuntimeStore()
const wordPersistence = usePracticeWordPersistence()
const dataSync = useDataSyncPersistence()
const base = useBaseStore()
const router = useRouter()
const route = useRoute()
const isMob = isMobile()
const { t: $t } = useI18n()
let loading = $ref(false)
let allList = $ref([])

const getDefaultFormWord = () => {
  return {
    id: '',
    word: '',
    phonetic0: '',
    phonetic1: '',
    note: '',
    trans: '',
    sentences: '',
    phrases: '',
    synos: '',
    relWords: '',
    etymology: '',
  }
}
let isOperate = $ref(false)
let wordForm = $ref(getDefaultFormWord())
let wordFormRef = $ref<FormType | null>(null)
const wordRules: FormRules = {
  word: [
    { required: true, message: '请输入单词', trigger: 'blur' },
    { max: 100, message: '名称不能超过100个字符', trigger: 'blur' },
  ],
}
let studyLoading = $ref(false)
let officialWordSnapshot = $ref<Word | null>(null)
let wordSearchLoading = $ref(false)

function resetWordForm() {
  wordForm = getDefaultFormWord()
  officialWordSnapshot = null
}

function normalizeApiWord(apiData: Record<string, any>): Word {
  const relWords = apiData.relWords ?? apiData.rel_words
  return getDefaultWord({
    ...apiData,
    id: '',
    relWords: relWords ?? { root: '', rels: [] },
    synos: apiData.synos ?? [],
    etymology: apiData.etymology ?? [],
    trans: apiData.trans ?? [],
    sentences: apiData.sentences ?? [],
    phrases: apiData.phrases ?? [],
    custom: false,
  })
}

function wordContentKey(word: Word) {
  return JSON.stringify({
    word: word.word,
    phonetic0: word.phonetic0 ?? '',
    phonetic1: word.phonetic1 ?? '',
    trans: word.trans ?? [],
    sentences: word.sentences ?? [],
    phrases: word.phrases ?? [],
    synos: word.synos ?? [],
    relWords: word.relWords ?? { root: '', rels: [] },
    etymology: word.etymology ?? [],
  })
}

function isSameWordContent(a: Word, b: Word) {
  return wordContentKey(a) === wordContentKey(b)
}

function onWordFormWordChange(value: string) {
  wordForm.word = value
  if (officialWordSnapshot && value !== officialWordSnapshot.word) {
    officialWordSnapshot = null
  }
}

async function searchOfficialWord() {
  const word = wordForm.word?.trim()
  if (!word) {
    Toast.warning('请输入单词')
    return
  }
  wordSearchLoading = true
  try {
    const res = await queryWord({ word })
    if (!res.success || !res.data) {
      officialWordSnapshot = null
      Toast.warning('单词未收录')
      return
    }
    const normalized = normalizeApiWord(res.data)
    const note = wordForm.note
    const formId = wordForm.id
    wordForm = word2Str({ ...normalized, id: formId })
    wordForm.note = note
    officialWordSnapshot = convertToWord({ ...wordForm })
  } finally {
    wordSearchLoading = false
  }
}

function syncDictInMyStudyList(study = false) {
  _nextTick(() => {
    const originalId = runtimeStore.editDict.id

    runtimeStore.editDict.words = allList
    let temp = ensureCustomDictCopy(runtimeStore.editDict)
    let rIndex = base.word.bookList.findIndex(v => v.id === originalId)
    temp.length = temp.words.length
    runtimeStore.editDict = temp
    if (rIndex > -1) {
      base.word.bookList[rIndex] = getDefaultDict(temp)
      if (study) base.word.studyIndex = rIndex
    } else {
      base.word.bookList.push(getDefaultDict(temp))
      if (study) base.word.studyIndex = base.word.bookList.length - 1
    }
    tableRef.value.getData()
  }, 100)
}

async function onSubmitWord() {
  // return console.log('wordFormRef',wordFormRef,wordFormRef.validate)
  await wordFormRef.validate(valid => {
    if (valid) {
      let data: any = convertToWord(wordForm)
      data.custom = !officialWordSnapshot || !isSameWordContent(data, officialWordSnapshot)
      // 笔记集中存储，不保存在 Word 对象内
      const noteVal = wordForm.note?.trim()
      const wordKey = wordForm.word
      if (noteVal) {
        base.noteData[wordKey] = noteVal
      } else {
        delete base.noteData[wordKey]
      }
      //todo 可以检查的更准确些，比如json对比
      if (data.id) {
        let r = allList.find(v => v.id === data.id)
        if (r) {
          Object.assign(r, data)
          Toast.success('修改成功')
        } else {
          Toast.success('修改失败，未找到单词')
          return
        }
      } else {
        data.id = allList.length + 1
        data.checked = false
        let r = allList.find(v => v.word === wordForm.word)
        if (r) {
          Toast.warning('已有相同名称单词！')
          return
        } else allList.push(data)
        Toast.success('添加成功')
        resetWordForm()
      }
      syncDictInMyStudyList()
    } else {
      Toast.warning('请填写完整')
    }
  })
}

async function batchDel(ids: (string | number)[]) {
  let localHandle = () => {
    ids.map(id => {
      let rIndex2 = allList.findIndex(v => v.id === id)
      if (rIndex2 > -1) {
        if (id === wordForm.id) {
          resetWordForm()
        }
        allList.splice(rIndex2, 1)
      }
    })
    tableRef.value.getData()
    syncDictInMyStudyList()
  }
  localHandle()
}

//把word对象的字段全转成字符串
function word2Str(word) {
  let res = getDefaultFormWord()
  res.id = word.id
  res.word = word.word
  res.phonetic1 = word.phonetic1
  res.phonetic0 = word.phonetic0
  res.note = base.noteData[word.word] ?? ''
  res.trans = word.trans.map(v => (v.pos + v.cn).replaceAll('"', '')).join('\n')
  res.sentences = word.sentences.map(v => (v.c + '\n' + v.cn).replaceAll('"', '')).join('\n\n')
  res.phrases = word.phrases.map(v => (v.c + '\n' + v.cn).replaceAll('"', '')).join('\n\n')
  res.synos = word.synos.map(v => (v.pos + v.cn + '\n' + v.ws.join('/')).replaceAll('"', '')).join('\n\n')
  res.relWords = word.relWords.root
    ? '词根:' +
      word.relWords.root +
      '\n\n' +
      word.relWords.rels
        .map(v => (v.pos + '\n' + v.words.map(v => v.c + ':' + v.cn).join('\n')).replaceAll('"', ''))
        .join('\n\n')
    : ''
  res.etymology = word.etymology.map(v => (v.t + '\n' + v.d).replaceAll('"', '')).join('\n\n')
  return res
}

function editWord(word) {
  isOperate = true
  wordForm = word2Str(word)
  officialWordSnapshot = word.custom ? null : convertToWord({ ...wordForm, id: word.id })
  if (isMob) activeTab = 'edit'
}

function addWord() {
  // setTimeout(wordListRef?.scrollToBottom, 100)
  isOperate = true
  resetWordForm()
  if (isMob) activeTab = 'edit'
}

function closeWordForm() {
  isOperate = false
  resetWordForm()
  if (isMob) activeTab = 'list'
}

let isEdit = $ref(false)
let isAdd = $ref(false)
let activeTab = $ref<'list' | 'edit'>('list') // 移动端标签页状态
let _copyData: Dict | null = null // createCopy 生成的副本数据，作为 initialData 传给 EditBook

const showBookDetail = computed(() => {
  return !(isAdd || isEdit)
})

function createCopy() {
  // 生成副本数据，不写入 store。经由 initialData 传给 EditBook，确认后才写入
  const copy = ensureCustomDictCopy(runtimeStore.editDict)
  copy.name = runtimeStore.editDict.name + ' (副本)'
  _copyData = copy
  isAdd = true
}

onMounted(async () => {
  if (route.query?.isAdd) {
    isAdd = true
    runtimeStore.editDict = getDefaultDict()
  } else {
    if (!runtimeStore.editDict.id) {
      return router.push('/words')
    } else {
      if (!runtimeStore.editDict.words.length && !runtimeStore.editDict.custom && !runtimeStore.editDict.system) {
        loading = true
        let dictList = await fetchDictListJson(DICT_LIST.WORD.ALL)
        let dict = await _getDictDataByUrl(runtimeStore.editDict)
        const existingMeta = base.word.bookList.find(v => isSameDictResource(v, runtimeStore.editDict))
        const orderMode = existingMeta?.wordOrderMode ?? runtimeStore.editDict.wordOrderMode ?? 'default'
        const orderSeed = existingMeta?.shuffleSeed ?? runtimeStore.editDict.shuffleSeed
        const orderedWords = shallowReactive(applyDictWordOrder(dict.words, { wordOrderMode: orderMode, shuffleSeed: orderSeed }))
        let r = dictList.find(v => [v.enName, v.id].includes(runtimeStore.editDict.id))
        if (r) {
          runtimeStore.editDict.words = orderedWords
          runtimeStore.editDict.id = r.id
          runtimeStore.editDict.enName = r.enName
          runtimeStore.editDict.cover = r.cover
          runtimeStore.editDict.category = r.category
          runtimeStore.editDict.tags = r.tags
          runtimeStore.editDict.url = r.url
          runtimeStore.editDict.description = r.description
          runtimeStore.editDict.name = r.name
        } else {
          dict.words = orderedWords
          runtimeStore.editDict = dict
        }
        runtimeStore.editDict.wordOrderMode = orderMode
        runtimeStore.editDict.shuffleSeed = orderSeed
        runtimeStore.editDict.length = dict.words.length
      }
      const existing = base.word.bookList.find(v => isSameDictResource(v, runtimeStore.editDict))
      if (existing) {
        runtimeStore.editDict.lastLearnIndex = Math.min(
          Math.max(0, Number(existing.lastLearnIndex) || 0),
          runtimeStore.editDict.length
        )
        runtimeStore.editDict.perDayStudyNumber = existing.perDayStudyNumber
        runtimeStore.editDict.complete = existing.complete
        runtimeStore.editDict.userDictId = existing.userDictId
        runtimeStore.editDict.statistics = existing.statistics
        runtimeStore.editDict.wordOrderMode = existing.wordOrderMode ?? runtimeStore.editDict.wordOrderMode ?? 'default'
        runtimeStore.editDict.shuffleSeed = existing.shuffleSeed ?? runtimeStore.editDict.shuffleSeed
      }
      loading = false
    }
  }

  allList = runtimeStore.editDict.words
  tableRef.value.getData()
})

function formClose() {
  if (isEdit) {
    isEdit = false
  } else if (isAdd) {
    _copyData = null
    isAdd = false
  } else {
    router.back()
  }
}

function handleSubmit() {
  _copyData = null
  isEdit = false
  isAdd = false
}

let showPracticeSettingDialog = $ref(false)

const store = useBaseStore()
const settingStore = useSettingStore()
const { nav } = useNav()

//todo 可以和首页合并
async function startPractice(query = {}) {
  if (![WordPracticeMode.Free, WordPracticeMode.System].includes(settingStore.wordPracticeMode)) {
    settingStore.wordPracticeMode = WordPracticeMode.System
  }
  // 切换词典前，先将进行中的练习统计落库，避免学习记录丢失
  const cache = await getPracticeWordCacheLocal()
  if (cache) {
    flushStatToStore((cache as any)?.statStoreData)
    await wordPersistence.clear()
  }
  await base.changeDict(runtimeStore.editDict, { syncProgress: true })
  let currentStudy = getCurrentStudyWord()
  nav('practice-words/' + store.sdict.id, query, { taskWords: currentStudy })
}

async function addMyStudyList() {
  if (!runtimeStore.editDict.words.length) {
    Toast.warning('没有单词可学习！')
    return
  }
  showPracticeSettingDialog = true
}

async function startTest() {
  loading = true
  if (![WordPracticeMode.Free, WordPracticeMode.System].includes(settingStore.wordPracticeMode)) {
    settingStore.wordPracticeMode = WordPracticeMode.System
  }
  await base.changeDict(runtimeStore.editDict)
  loading = false
  nav('words-test/' + store.sdict.id, {}, {})
}

let exportXlsxLoading = $ref(false)
let exportJsonLoading = $ref(false)

let tableRef = ref()

function goImportPage() {
  nav('/import', {
    type: 'word',
    targetId: String(runtimeStore.editDict.id),
    step: '2',
  })
}

async function exportXlsxData() {
  if (exportXlsxLoading) return
  exportXlsxLoading = true
  const XLSX = await loadJsLib('XLSX', LIB_JS_URL.XLSX)
  let list = runtimeStore.editDict.words
  let filename = runtimeStore.editDict.name
  let wb = XLSX.utils.book_new()
  let sheetData = list.map(v => {
    let t = word2Str(v)
    return {
      单词: t.word,
      '音标①': t.phonetic0,
      '音标②': t.phonetic1,
      笔记: t.note,
      翻译: t.trans,
      例句: t.sentences,
      短语: t.phrases,
      近义词: t.synos,
      同根词: t.relWords,
      词源: t.etymology,
    }
  })
  wb.Sheets['Sheet1'] = XLSX.utils.json_to_sheet(sheetData)
  wb.SheetNames = ['Sheet1']
  XLSX.writeFile(wb, `${filename}.xlsx`)
  Toast.success(filename + ' 导出成功！')
  exportXlsxLoading = false
}

async function exportJsonData() {
  if (exportJsonLoading) return
  exportJsonLoading = true
  let list = runtimeStore.editDict.words.map(w => {
    delete w.custom
    delete w.id
    return w
  })
  const blob = new Blob([JSON.stringify(list, null, 2)], { type: 'application/json' })
  saveAs(blob, `${runtimeStore.editDict.name}.json`)
  exportJsonLoading = false
}

watch(
  () => loading,
  val => {
    if (!val) return
    _nextTick(async () => {
      const Shepherd = await loadJsLib('Shepherd', LIB_JS_URL.SHEPHERD)
      const tour = new Shepherd.Tour(TourConfig)
      tour.on('cancel', () => {
        localStorage.setItem('tour-guide', '1')
      })
      tour.addStep({
        id: 'step3',
        text: '点击这里开始学习',
        attachTo: { element: '#study', on: 'bottom' },
        buttons: [
          {
            text: `下一步（3/${TourConfig.total}）`,
            action() {
              tour.next()
              addMyStudyList()
            },
          },
        ],
      })

      tour.addStep({
        id: 'step4',
        text: '这里可以选择学习模式、设置学习数量、修改学习进度',
        attachTo: { element: '#mode', on: 'bottom' },
        beforeShowPromise() {
          return new Promise(resolve => {
            const timer = setInterval(() => {
              if (document.querySelector('#mode')) {
                clearInterval(timer)
                setTimeout(resolve, 500)
              }
            }, 100)
          })
        },
        buttons: [
          {
            text: `下一步（4/${TourConfig.total}）`,
            action: async () => {
              tour.next()
              await startPractice({ guide: 1 })
            },
          },
        ],
      })

      const r = localStorage.getItem('tour-guide')
      if (settingStore.first && !r && !isMobile()) {
        tour.start()
      }
    }, 500)
  }
)

const dict = $computed(() => runtimeStore.editDict)

//获取本地单词列表
function getLocalList({ pageNo, pageSize, searchKey }) {
  let list = allList
  let total = allList.length
  if (searchKey.trim()) {
    list = allList.filter(v => v.word.toLowerCase().includes(searchKey.trim().toLowerCase()))
    total = list.length
  }
  list = list.slice((pageNo - 1) * pageSize, (pageNo - 1) * pageSize + pageSize)
  return { list, total }
}

async function requestList({ pageNo, pageSize, searchKey }) {
  if (!dict?.id) {
    return { list: [], total: 0 }
  }
  if (!dict.custom && !dict.system) {
    // 非自定义词典，直接请求json

    //如果没数据则请求
    if (!allList.length) {
      let r = await _getDictDataByUrl(dict)
      const existingMeta = base.word.bookList.find(v => isSameDictResource(v, dict))
      allList = shallowReactive(applyDictWordOrder(r.words, existingMeta ?? dict))
    }
    return getLocalList({ pageNo, pageSize, searchKey })
  } else {
    // 自定义词典
    allList = dict.words
    return getLocalList({ pageNo, pageSize, searchKey })
  }
}

async function toggleDictOrderMode(mode: 'default' | 'shuffle', forceNewSeed: boolean = false) {
  const nextSeed =
    mode === 'shuffle'
      ? forceNewSeed || !Number.isFinite(runtimeStore.editDict.shuffleSeed)
        ? createShuffleSeed()
        : runtimeStore.editDict.shuffleSeed
      : runtimeStore.editDict.shuffleSeed

  runtimeStore.editDict.wordOrderMode = mode
  if (nextSeed !== undefined) runtimeStore.editDict.shuffleSeed = nextSeed

  if (!runtimeStore.editDict.custom && !runtimeStore.editDict.system) {
    const raw = await _getDictDataByUrl(runtimeStore.editDict)
    allList = shallowReactive(applyDictWordOrder(raw.words, { wordOrderMode: mode, shuffleSeed: nextSeed }))
  } else if (mode === 'shuffle' && nextSeed !== undefined) {
    allList = shallowReactive(seededShuffle(allList, nextSeed))
  }
  runtimeStore.editDict.words = allList

  const existing = base.word.bookList.find(v => isSameDictResource(v, runtimeStore.editDict))
  if (existing) {
    existing.wordOrderMode = mode
    if (nextSeed !== undefined) existing.shuffleSeed = nextSeed
    if (isSameDictResource(base.sdict, runtimeStore.editDict)) {
      existing.words = allList
      await wordPersistence.clear()
    }
  }
  await dataSync.saveDictState()
  tableRef.value?.getData()
  Toast.success(mode === 'shuffle' ? '已切换为持久乱序' : '已切回词书原顺序')
}

async function onSort(type: Sort, pageNo: number, pageSize: number) {
  if (type === Sort.randomAll) {
    await toggleDictOrderMode('shuffle', true)
    return
  }
  let fun = reverse
  if ([Sort.reverse, Sort.reverseAll].includes(type)) {
    fun = reverse
  } else if ([Sort.random].includes(type)) {
    fun = shuffle
  }
  allList = allList
    .slice(0, pageSize * (pageNo - 1))
    .concat(fun(allList.slice(pageSize * (pageNo - 1), pageSize * (pageNo - 1) + pageSize)))
    .concat(allList.slice(pageSize * (pageNo - 1) + pageSize))
  runtimeStore.editDict.words = allList
  Toast.success('操作成功')
  tableRef.value.getData()
  syncDictInMyStudyList()
}

const editable = $computed(() => runtimeStore.editDict.custom || runtimeStore.editDict.system)

defineRender(() => {
  return (
    <BasePage>
      {showBookDetail.value ? (
        <div class="card mb-0 dict-detail-card flex flex-col">
          <div class="dict-header flex flex-wrap justify-between items-center gap-3">
            <div class="flex items-center gap-2 min-w-0 flex-1">
              <BackIcon class="dict-back shrink-0" />
              <div class="dict-title page-title truncate" title={runtimeStore.editDict.name}>
                {runtimeStore.editDict.name}
              </div>
            </div>
            <div class="dict-actions flex items-center flex-wrap gap-2 justify-end shrink-0">
              {!runtimeStore.editDict.custom && !runtimeStore.editDict.system && (
                <div class="inline-flex items-center shrink-0 whitespace-nowrap rounded-md border border-solid border-[var(--color-item-border)] bg-[var(--color-second)]/45 p-0.5 text-xs">
                  <button
                    type="button"
                    class={`px-2 py-1 rounded border-0 cursor-pointer whitespace-nowrap ${runtimeStore.editDict.wordOrderMode !== 'shuffle' ? 'bg-[var(--bg-card-primary)] text-[var(--color-main)] font-semibold' : 'bg-transparent text-[var(--color-sub-text)]'}`}
                    onClick={() => runtimeStore.editDict.wordOrderMode === 'shuffle' && toggleDictOrderMode('default')}
                  >
                    顺序
                  </button>
                  <button
                    type="button"
                    class={`px-2 py-1 rounded border-0 cursor-pointer whitespace-nowrap ${runtimeStore.editDict.wordOrderMode === 'shuffle' ? 'bg-[var(--bg-card-primary)] text-[var(--color-link)] font-semibold' : 'bg-transparent text-[var(--color-sub-text)]'}`}
                    onClick={() => runtimeStore.editDict.wordOrderMode !== 'shuffle' && toggleDictOrderMode('shuffle')}
                  >
                    持久乱序
                  </button>
                  {runtimeStore.editDict.wordOrderMode === 'shuffle' && (
                    <button
                      type="button"
                      title="使用新随机种子重新洗牌"
                      class="px-1.5 py-1 rounded border-0 bg-transparent text-[var(--color-link)] cursor-pointer whitespace-nowrap"
                      onClick={() => toggleDictOrderMode('shuffle', true)}
                    >
                      重洗
                    </button>
                  )}
                </div>
              )}
              {runtimeStore.editDict.custom ? (
                <BaseButton loading={studyLoading || loading} type="info" onClick={() => (isEdit = true)}>
                  {$t('edit')}
                </BaseButton>
              ) : (
                <BaseButton loading={studyLoading || loading} type="info" onClick={createCopy}>
                  {$t('create_copy')}
                </BaseButton>
              )}
              <BaseButton loading={studyLoading || loading} type="info" onClick={startTest}>
                {$t('test')}
              </BaseButton>
              <BaseButton id="study" loading={studyLoading || loading} onClick={addMyStudyList}>
                {$t('learn')}
              </BaseButton>
            </div>
          </div>
          {dict.description && (
            <>
              <div class="text-lg  mt-2">
                {$t('introduction')}：{dict.description}
              </div>
              <div class="line my-3"></div>
            </>
          )}

          {/* 移动端标签页导航 */}
          {isMob && isOperate && (
            <div class="tab-navigation mb-3">
              <div class={`tab-item ${activeTab === 'list' ? 'active' : ''}`} onClick={() => (activeTab = 'list')}>
                {$t('word_list')}
              </div>
              <div class={`tab-item ${activeTab === 'edit' ? 'active' : ''}`} onClick={() => (activeTab = 'edit')}>
                {wordForm.id ? $t('edit') : $t('add')}
                {$t('word')}
              </div>
            </div>
          )}

          <div class="flex flex-1 overflow-hidden content-area">
            <div class={`word-list-section ${isMob && isOperate && activeTab !== 'list' ? 'mobile-hidden' : ''}`}>
              <BaseTable
                ref={tableRef}
                class="h-full"
                request={requestList}
                onDel={batchDel}
                onSort={onSort}
                onAdd={addWord}
                onImport={goImportPage}
                onExportXlsx={exportXlsxData}
                onExportJson={exportJsonData}
                exportXlsxLoading={exportXlsxLoading}
                exportJsonLoading={exportJsonLoading}
                readonly={!editable}
                readonlyTip={$t('create_copy_to_edit')}
              >
                {val => (
                  <WordItem
                    showTransPop={false}
                    onClick={() => editable && editWord(val.item)}
                    index={val.index}
                    showCollectIcon={false}
                    showMarkIcon={false}
                    excludeDictId={String(runtimeStore.editDict.id ?? '')}
                    item={val.item}
                  >
                    {{
                      prefix: () => val.checkbox(val.item),
                      suffix: () => (
                        <div class="flex flex-col">
                          <BaseIcon
                            class="option-icon"
                            disabled={!editable}
                            title={runtimeStore.editDict.custom ? $t('edit') : $t('create_copy_to_edit')}
                            onClick={() => runtimeStore.editDict.custom && editWord(val.item)}
                          >
                            <IconFluentTextEditStyle20Regular />
                          </BaseIcon>
                          {editable ? (
                            <PopConfirm title="确认删除？" onConfirm={() => batchDel([val.item.id])}>
                              <BaseIcon class="option-icon" title={$t('delete')}>
                                <DeleteIcon />
                              </BaseIcon>
                            </PopConfirm>
                          ) : (
                            <BaseIcon class="option-icon" disabled={true} title={$t('create_copy_to_edit')}>
                              <DeleteIcon />
                            </BaseIcon>
                          )}
                        </div>
                      ),
                    }}
                  </WordItem>
                )}
              </BaseTable>
            </div>
            {isOperate ? (
              <div class={`edit-section flex-1 flex flex-col ${isMob && activeTab !== 'edit' ? 'mobile-hidden' : ''}`}>
                <div class="common-title">
                  {wordForm.id ? $t('edit') : $t('add')}
                  {$t('word')}
                </div>
                <Form
                  class="flex-1 overflow-auto pr-2"
                  ref={e => (wordFormRef = e)}
                  rules={wordRules}
                  model={wordForm}
                  label-width="7rem"
                >
                  <FormItem label="单词" prop="word">
                    <BaseInput
                      modelValue={wordForm.word}
                      onUpdate:modelValue={onWordFormWordChange}
                      searchable
                      searchLoading={wordSearchLoading}
                      clearable
                      onSearch={searchOfficialWord}
                      onEnter={searchOfficialWord}
                    />
                  </FormItem>
                  <FormItem label="英音音标">
                    <BaseInput modelValue={wordForm.phonetic0} onUpdate:modelValue={e => (wordForm.phonetic0 = e)} />
                  </FormItem>
                  <FormItem label="美音音标">
                    <BaseInput modelValue={wordForm.phonetic1} onUpdate:modelValue={e => (wordForm.phonetic1 = e)} />
                  </FormItem>
                  <FormItem label="翻译">
                    <Textarea
                      modelValue={wordForm.trans}
                      onUpdate:modelValue={e => (wordForm.trans = e)}
                      placeholder="一行一个翻译，前面词性，后面内容（如n.取消）；多个翻译请换行"
                      autosize={{ minRows: 6, maxRows: 10 }}
                    />
                  </FormItem>
                  <FormItem label="笔记">
                    <Textarea
                      modelValue={wordForm.note}
                      onUpdate:modelValue={e => (wordForm.note = e)}
                      placeholder="记录这个单词的个人笔记"
                      autosize={{ minRows: 3, maxRows: 8 }}
                    />
                  </FormItem>
                  <FormItem label="例句">
                    <Textarea
                      modelValue={wordForm.sentences}
                      onUpdate:modelValue={e => (wordForm.sentences = e)}
                      placeholder="一行原文，一行译文；多个请换两行"
                      autosize={{ minRows: 6, maxRows: 10 }}
                    />
                  </FormItem>
                  <FormItem label="短语">
                    <Textarea
                      modelValue={wordForm.phrases}
                      onUpdate:modelValue={e => (wordForm.phrases = e)}
                      placeholder="一行原文，一行译文；多个请换两行"
                      autosize={{ minRows: 6, maxRows: 10 }}
                    />
                  </FormItem>
                  <FormItem label="同义词">
                    <Textarea
                      modelValue={wordForm.synos}
                      onUpdate:modelValue={e => (wordForm.synos = e)}
                      placeholder="请参考已有单词格式"
                      autosize={{ minRows: 6, maxRows: 20 }}
                    />
                  </FormItem>
                  <FormItem label="同根词">
                    <Textarea
                      modelValue={wordForm.relWords}
                      onUpdate:modelValue={e => (wordForm.relWords = e)}
                      placeholder="请参考已有单词格式"
                      autosize={{ minRows: 6, maxRows: 20 }}
                    />
                  </FormItem>
                  <FormItem label="词源">
                    <Textarea
                      modelValue={wordForm.etymology}
                      onUpdate:modelValue={e => (wordForm.etymology = e)}
                      placeholder="请参考已有单词格式"
                      autosize={{ minRows: 6, maxRows: 10 }}
                    />
                  </FormItem>
                </Form>
                <div class="center">
                  <BaseButton type="info" onClick={closeWordForm}>
                    {$t('close')}
                  </BaseButton>
                  <BaseButton type="primary" onClick={onSubmitWord}>
                    {$t('save')}
                  </BaseButton>
                </div>
              </div>
            ) : null}
          </div>
        </div>
      ) : (
        <div class="card mb-0 dict-detail-card">
          <div class="grid grid-cols-[2.25rem_1fr_2.25rem] items-center gap-2">
            <BackIcon class="dict-back" onClick={formClose} />
            <div class="dict-title page-title text-center truncate">
              {isAdd ? $t('create_dict') : $t('edit_dict')}
            </div>
            <div aria-hidden="true"></div>
          </div>
          <div class="center">
            <EditBook
              isAdd={isAdd}
              isBook={false}
              initialData={_copyData}
              onClose={formClose}
              onSubmit={handleSubmit}
            />
          </div>
        </div>
      )}

      <PracticeSettingDialog
        showLeftOption
        modelValue={showPracticeSettingDialog}
        onUpdate:modelValue={val => (showPracticeSettingDialog = val)}
        onConfirm={startPractice}
      />
    </BasePage>
  )
})
</script>

<style scoped lang="scss">
.dict-detail-card {
  height: calc(100vh - 3rem);
}

.dict-header {
  gap: 0.5rem;
}

.dict-actions {
  flex-wrap: wrap;
}

.word-list-section {
  width: 44%;
}

.edit-section {
  margin-left: 1rem;
}

.tab-navigation {
  display: none; // 默认隐藏，移动端显示
}

.mobile-hidden {
  display: none;
}

@media (max-width: 768px) {
  .dict-detail-card {
    height: unset;
    min-height: calc(100vh - 2rem);
    margin-bottom: 0 !important;
  }

  .dict-header {
    width: 100%;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    gap: 0.75rem;
  }

  .dict-header .dict-back {
    align-self: flex-start;
  }

  .dict-header .dict-title {
    position: static !important;
    width: 100%;
  }

  .dict-header .dict-actions {
    width: 100%;
    justify-content: center;
    gap: 0.75rem;
  }

  .tab-navigation {
    display: flex;
    border-bottom: 2px solid var(--color-item-border);
    margin-bottom: 1rem;
    gap: 0;

    .tab-item {
      flex: 1;
      padding: 0.75rem 1rem;
      text-align: center;
      cursor: pointer;
      font-size: 0.95rem;
      font-weight: 500;
      color: var(--color-sub-text);
      border-bottom: 2px solid transparent;
      margin-bottom: -2px;
      transition: all 0.3s ease;
      user-select: none;

      &:active {
        transform: scale(0.98);
      }

      &.active {
        color: var(--color-icon-hightlight);
        border-bottom-color: var(--color-icon-hightlight);
      }
    }
  }

  .content-area {
    flex-direction: column;

    .word-list-section,
    .edit-section {
      width: 100% !important;
      margin-left: 0 !important;
      max-width: 100%;
    }

    .edit-section {
      margin-top: 0;
    }
  }
}

// 超小屏幕适配
@media (max-width: 480px) {
  .dict-detail-card {
    height: unset;
    min-height: calc(100vh - 1rem);
  }

  .tab-navigation {
    .tab-item {
      padding: 0.6rem 0.5rem;
      font-size: 0.9rem;
    }
  }
}
</style>
