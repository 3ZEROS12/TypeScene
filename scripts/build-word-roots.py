#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build-word-roots.py — 生成《英语说文解字》(Word Power Made Easy) 词根词缀数据集与精选词本

输出：
  1. public/dicts/en/word/word_roots.json   (供词卡片与查词弹窗使用)
  2. public/dicts/en/word/WPME_Roots.json   (按《英语说文解字》章节与词族顺序编排的专项词库)

质量原则（宁缺毋滥）：
  - 彻底移除易产生伪词源的 AUTO 盲目穷举拆解。
  - Layer 1 (GOLD)：《英语说文解字》原书核心词族 + 四级/雅思高频词族（含概念画面 idea、演进逻辑 l、词源故事 n、易混辨析 cmp）。
  - Layer 2 (STRICT DICT)：仅从备份原库读取“词头严格对齐”的「词根词缀：」行，且核心词根必须精确命中白名单 ROOTS ALLOMORPH，拒绝角标/残缺/原生简单词。

用法：
  python build-word-roots.py
  python build-word-roots.py --verify
"""
import itertools
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP_ROOT = HERE.parent
BASE = APP_ROOT / 'public' / 'dicts' / 'en' / 'word'
BACKUP_BASE = APP_ROOT / 'backups' / 'dicts-0011'
OUT = BASE / 'word_roots.json'
WPME_BOOK_OUT = BASE / 'WPME_Roots.json'

DICT_FILES = [
    'CET4_T.json',
    'IELTS_3_T.json',
    'Oxford5000.json',
    'Longman_Communication_3000.json',
    'IELTSVocabularyBible.json',
    'IELTSKingLu807.json',
    'Oxford5000_Advanced.json',
    'IELTS_tinglichangjing.json',
    'TOEFL_Writing_HighFreq.json',
    'IELTS_reading_test_points.json',
]
DICT_PRIORITY = {
    'WPME_Roots.json': 70,
    'CET4_T.json': 60,
    'IELTS_3_T.json': 50,
    'Oxford5000.json': 40,
    'Longman_Communication_3000.json': 30,
    'IELTSVocabularyBible.json': 20,
    'IELTSKingLu807.json': 15,
    'Oxford5000_Advanced.json': 10,
    'IELTS_tinglichangjing.json': 8,
    'TOEFL_Writing_HighFreq.json': 8,
    'IELTS_reading_test_points.json': 5,
}

# ---------------------------------------------------------------- 词根目录
# id: (forms, origin, meaning, wpme, tip, allomorphs)
W = '说文解字 · '
ROOTS = {
    # ---- WPME 性格与人际 ----
    'ego': ('ego', '拉丁语 ego', '我、自我', W + '性格类型', 'ego=我：egoist 利己，egotist 自夸，egocentric 自我中心', ['ego']),
    'alter': ('alter / altr', '拉丁语 alter', '另一个、改变', W + '性格类型', 'alter=另一个：altruist 利他，alternate 交替，altercation 争吵', ['alter', 'altr']),
    'vert': ('vert / vers', '拉丁语 vertere', '转', W + '性格类型', 'vert=转：introvert 内向，extrovert 外向，ambivert 中向，versatile 多才多艺', ['vert', 'vers']),
    'dexter': ('dexter / droit', '拉丁语 dexter / 法语 droit', '右手、灵巧', W + '性格类型', 'dexter=右手(灵巧)：ambidextrous 左右手皆灵，adroit 机敏', ['dexter', 'dext', 'droit']),
    'anthrop': ('anthrop', '希腊语 anthropos', '人类', W + '性格类型', 'anthrop=人类：anthropology 人类学，philanthropy 慈善，misanthrope 厌世者', ['anthrop']),
    'gyn': ('gyn / gynec', '希腊语 gyne', '女性', W + '性格类型', 'gyn=女性：gynecology 妇科，misogynist 厌女者', ['gyn', 'gynec']),
    'gam': ('gam', '希腊语 gamos', '婚姻', W + '性格类型', 'gam=婚姻：monogamy 一夫一妻，bigamy 重婚，polygamy 多偶', ['gam']),
    'miso': ('miso / mis', '希腊语 misein', '恨、厌恶', W + '性格类型', 'miso=恨：misanthrope 厌世，misogynist 厌女，misogamist 厌婚', ['miso']),
    'phil': ('phil / philo', '希腊语 philos', '爱', W + '性格类型', 'phil=爱：philanthropy 慈善，philosophy 哲学', ['phil', 'philo']),
    'psych': ('psych', '希腊语 psyche', '心灵、精神', W + '医疗与身心', 'psych=心灵：psychology 心理学，psychiatry 精神科，psychosomatic 心身的', ['psych']),
    'path': ('path', '希腊语 pathos', '感受、情感、疾病', W + '情感与同理', 'path=感受：sympathy 同情，empathy 共情，apathy 冷漠，pathology 病理', ['path']),
    # ---- WPME 医疗与科学 ----
    'iatr': ('iatr', '希腊语 iatros', '医治', W + '医疗与职业', 'iatr=医治：psychiatry 精神科，pediatric 儿科，podiatrist 足病医生', ['iatr']),
    'ped': ('ped', '希腊语 pais', '儿童、引导', W + '医疗与职业', 'ped=儿童：pediatric 儿科的，pedagogue 教条教师，pedagogy 教育学', ['ped']),
    'derm': ('derm / dermat', '希腊语 derma', '皮肤', W + '医疗与职业', 'derm=皮肤：dermatology 皮肤科', ['derm', 'dermat']),
    'ophthalm': ('ophthalm / ocul / opt', '希腊语 ophthalmos / 拉丁语 oculus', '眼、视力', W + '医疗与职业', 'ophthalm/ocul/opt=眼：ophthalmology 眼科，optometrist 验光师，oculist 眼科医生', ['ophthalm', 'ocul']),
    'opt': ('opt', '拉丁语 optare', '选择、愿望', W + '行为与动作', 'opt=选择：opt 选择，option 选项，optional 可选的，adopt 采用/收养', ['opt']),
    'orth': ('orth', '希腊语 orthos', '正、直', W + '医疗与职业', 'orth=正：orthopedic 骨科矫正，orthodontist 牙齿正畸，orthodox 正统', ['orth']),
    'odont': ('odont', '希腊语 odous', '牙', W + '医疗与职业', 'odont=牙：orthodontist 牙齿正畸医生', ['odont']),
    'card': ('card / cardi', '希腊语 kardia', '心脏', W + '医疗与职业', 'cardi=心：cardiology 心脏科', ['card', 'cardi']),
    'neur': ('neur', '希腊语 neuron', '神经', W + '医疗与职业', 'neur=神经：neurology 神经科，neurotic 神经质的', ['neur']),
    'osteo': ('oste / osteo', '希腊语 osteon', '骨骼', W + '医疗与职业', 'osteo=骨：osteopath 整骨师', ['oste', 'osteo']),
    'pod': ('pod', '希腊语 pous', '脚', W + '医疗与职业', 'pod=脚：podiatrist 足病医生，tripod 三脚架', ['pod']),
    'ger': ('ger / geront', '希腊语 geron', '老年', W + '医疗与职业', 'ger=老年：geriatric 老年医学的', ['ger', 'geront']),
    'soma': ('soma / somat', '希腊语 soma', '身体', W + '医疗与职业', 'soma=身：psychosomatic 身心相关的', ['soma', 'somat']),
    'graph': ('graph / gram', '希腊语 graphein', '写、画', W + '科学与学者', 'graph=写：biography 传记，graphology 笔迹学，calligraphy 书法', ['graph', 'gram']),
    'log': ('log / ology', '希腊语 logos', '言语、学科', W + '科学与学者', 'log=学科/言：biology 生物学，dialogue 对话，prologue 序言', ['log']),
    'bio': ('bio', '希腊语 bios', '生命', W + '科学与学者', 'bio=生命：biology 生物学，biography 传记，autobiography 自传', ['bio']),
    'geo': ('geo', '希腊语 ge', '土地、地球', W + '科学与学者', 'geo=地：geography 地理，geology 地质，geometry 几何', ['geo']),
    'astr': ('astr / aster', '希腊语 aster', '星辰', W + '科学与学者', 'astr=星：astronomy 天文，astrology 占星，disaster 灾难（星位不正）', ['astr', 'aster']),
    'chron': ('chron', '希腊语 chronos', '时间', W + '时间与现象', 'chron=时间：chronic 慢性的，chronology 年表，synchronize 同步，anachronism 时代错置', ['chron']),
    'tele': ('tele', '希腊语 tele', '远距离', W + '科学与学者', 'tele=远：telescope 望远镜，telepathy 心灵感应', ['tele']),
    'auto': ('auto', '希腊语 autos', '自己', W + '科学与学者', 'auto=自：autonomy 自治，autobiography 自传', ['auto']),
    'morph': ('morph', '希腊语 morphe', '形状', W + '科学与学者', 'morph=形：metamorphosis 变形，amorphous 无定形', ['morph']),
    'phon': ('phon', '希腊语 phone', '声音', W + '科学与学者', 'phon=声：symphony 交响乐，cacophony 刺耳杂音，euphony 悦耳', ['phon']),
    'photo': ('photo / phot', '希腊语 phos', '光', W + '科学与学者', 'phot=光：photograph 照片，photosynthesis 光合作用', ['photo', 'phot']),
    'therm': ('therm', '希腊语 therme', '热', W + '科学与学者', 'therm=热：thermometer 温度计，thermal 热的', ['therm']),
    'hydr': ('hydr', '希腊语 hydor', '水', W + '科学与学者', 'hydr=水：hydrogen 氢，dehydrate 脱水', ['hydr']),
    'meter': ('meter / metr', '希腊语 metron', '测量', W + '科学与学者', 'metr=量：thermometer 温度计，symmetry 对称，geometry 几何', ['meter', 'metr']),
    'scope': ('scope / scop', '希腊语 skopein', '看、观察', W + '科学与学者', 'scope=看：telescope 望远镜，microscope 显微镜', ['scope', 'scop']),
    'micro': ('micro', '希腊语 mikros', '微、小', W + '科学与学者', 'micro=小：microscope 显微镜，microbe 微生物', ['micro']),
    'macro': ('macro', '希腊语 makros', '宏、大', W + '科学与学者', 'macro=大：macroeconomics 宏观经济', ['macro']),
    'mono': ('mono', '希腊语 monos', '单一', W + '科学与学者', 'mono=单：monogamy 一夫一妻，monopoly 垄断，monologue 独白', ['mono']),
    'poly': ('poly', '希腊语 polys', '多', W + '科学与学者', 'poly=多：polygamy 多偶制，polygon 多边形', ['poly']),
    'pseudo': ('pseudo / pseud', '希腊语 pseudes', '假、伪', W + '科学与学者', 'pseudo=假：pseudonym 笔名', ['pseudo', 'pseud']),
    'neo': ('neo', '希腊语 neos', '新', W + '科学与学者', 'neo=新：neolithic 新石器时代', ['neo']),
    'nom': ('nom / nym / onym', '希腊语 nomos / onoma', '法则、名字', W + '科学与学者', 'nom/nym=法则/名：autonomy 自治，synonym 同义词，anonymous 匿名', ['nom', 'nym', 'onym']),
    'techn': ('techn', '希腊语 techne', '技艺', W + '科学与学者', 'techn=技艺：technology 技术，technique 技巧', ['techn']),
    'arch': ('arch', '希腊语 archein', '首领、统治', W + '科学与学者', 'arch=首领：hierarchy 等级制度，monarch 君主', ['arch']),
    'cracy': ('cracy / crat', '希腊语 kratos', '统治', W + '科学与学者', 'crat=统治：democracy 民主，bureaucracy 官僚制', ['cracy', 'crat']),
    'dem': ('dem / demo', '希腊语 demos', '人民', W + '科学与学者', 'dem=人民：democracy 民主，epidemic 流行病，demagogue 煽动政客', ['dem', 'demo']),
    'theo': ('theo / the', '希腊语 theos', '神', W + '科学与学者', 'theo=神：theology 神学，atheist 无神论者', ['theo']),
    'cosm': ('cosm', '希腊语 kosmos', '宇宙、秩序', W + '科学与学者', 'cosm=宇宙：cosmos 宇宙，microcosm 微观世界', ['cosm']),
    'dyn': ('dyn / dynam', '希腊语 dynamis', '力量', W + '科学与学者', 'dyn=力量：dynamic 动态的，dynamite 炸药', ['dyn', 'dynam']),
    'zoo': ('zoo', '希腊语 zoion', '动物', W + '科学与学者', 'zoo=动物：zoology 动物学', ['zoo']),
    'tom': ('tom', '希腊语 temnein', '切', W + '医疗与职业', 'tom=切：anatomy 解剖，atom 不可再切之原子', ['tom']),
    'tox': ('tox', '希腊语 toxikon', '毒', W + '医疗与职业', 'tox=毒：toxic 有毒，detox 排毒', ['tox']),
    # ---- WPME 褒贬品格、言语与信任 ----
    'bene': ('bene / bon', '拉丁语 bene', '好、善', W + '褒贬与品格', 'bene=好：benevolent 仁慈，beneficial 有益，benediction 祝福', ['bene', 'bon']),
    'mal': ('mal / male', '拉丁语 malus', '坏、恶', W + '褒贬与品格', 'mal=坏：malevolent 恶毒，malicious 恶意，malign 诽谤', ['mal', 'male']),
    'magn': ('magn / maj', '拉丁语 magnus', '大', W + '褒贬与品格', 'magn=大：magnanimous 宽宏大量，magnify 放大', ['magn', 'maj']),
    'anim': ('anim', '拉丁语 anima', '心灵、生命、精神', W + '褒贬与品格', 'anim=精神：magnanimous 大度，unanimous 一致，equanimity 沉着，animosity 敌意', ['anim']),
    'vol': ('vol / volunt', '拉丁语 voluntas', '意愿', W + '褒贬与品格', 'vol=意愿：benevolent 善意，malevolent 恶意，voluntary 自愿', ['vol', 'volunt']),
    'fid': ('fid', '拉丁语 fides', '信任、忠诚', W + '褒贬与品格', 'fid=信：confide 倾诉，confident 自信，fidelity 忠诚，diffident 怯懦', ['fid']),
    'cred': ('cred', '拉丁语 credere', '相信', W + '褒贬与品格', 'cred=信：credible 可信，credulous 轻信，incredible 难信，credential 凭证', ['cred']),
    'greg': ('greg', '拉丁语 grex', '群体', W + '褒贬与品格', 'greg=群：gregarious 爱交际，egregious 出格恶劣，congregate 聚集，segregate 隔离', ['greg']),
    'omni': ('omni', '拉丁语 omnis', '全部', W + '时间与现象', 'omni=全：omnipotent 全能，omniscient 全知，omnipresent 无所不在', ['omni']),
    'loqu': ('loqu / locut', '拉丁语 loqui', '说话', W + '言谈与逻辑', 'loqu=说：eloquent 雄辩，loquacious 话多，colloquial 口语的，soliloquy 独白', ['loqu', 'locut']),
    'tacit': ('tacit / tac', '拉丁语 tacere', '沉默', W + '言谈与逻辑', 'tacit=沉默：tacit 心照不宣的，taciturn 沉默寡言的', ['tacit', 'tac']),
    'verb': ('verb', '拉丁语 verbum', '词语', W + '言谈与逻辑', 'verb=词：verbose 冗长啰嗦，verbatim 逐字地，proverb 谚语', ['verb']),
    'voc': ('voc / vok', '拉丁语 vocare / vox', '声音、叫喊', W + '言谈与逻辑', 'voc=声：equivocal 模棱两可，advocate 倡导，provoke 激怒，vocation 职业', ['voc', 'vok']),
    'not': ('not', '拉丁语 notus', '知道、标记', W + '言谈与逻辑', 'not=知：notorious 臭名昭著，notify 通知，notoriety 恶名', ['not']),
    'cogn': ('cogn / gnos / gnor', '拉丁语 cognoscere / 希腊语 gnosis', '知道、认识', W + '言谈与逻辑', 'cogn/gnos/gnor=知：recognize 认出，cognition 认知，ignore 忽视，diagnosis 诊断', ['cogn', 'gnos', 'gnor', 'ignor']),
    'gen': ('gen / gener', '拉丁语 genus / 希腊语 genos', '出生、种类、天性', W + '褒贬与品格', 'gen=生/类：congenial 投缘，indigenous 本土的，ingenious 巧妙，ingenuous 天真', ['gen', 'gener']),
    'don': ('don / dot', '拉丁语 donare', '给予', W + '行为与动作', 'don=给：condone 宽恕，donate 捐赠，pardon 原谅', ['don']),
    'par_eq': ('par', '拉丁语 par', '平等、对等', W + '行为与动作', 'par=平等：disparage 贬低（不平等看），compare 比较，parity 平等', []),
    'cras': ('cras / crastin', '拉丁语 cras', '明天', W + '行为与动作', 'crastin=明天：procrastinate 拖延（推到明天）', ['cras', 'crastin']),
    'milit': ('milit', '拉丁语 miles', '士兵、战斗', W + '行为与动作', 'milit=兵：militant 激进好斗的，militate 起不利作用，military 军事', ['milit']),
    'cor': ('cor / cord / cour', '拉丁语 cor', '心', W + '情感与同理', 'cor/cour=心：encourage 鼓励，discourage 气馁，cordial 热忱的，accord 一致', ['cor', 'cord', 'cour']),
    'hend': ('hend / prehend / pris', '拉丁语 prehendere', '抓住', W + '言谈与逻辑', 'prehend/pris=抓：comprehend 理解，apprehend 领会/逮捕，enterprise 企业，surprise 惊奇', ['hend', 'prehend', 'prehens', 'pris']),
    # ---- 高频学术拉丁核心动词家族 ----
    'dict': ('dict / dic', '拉丁语 dicere', '说、宣告', W + '言谈与逻辑', 'dict=说：predict 预言，contradict 反驳，verdict 裁决，dictate 命令', ['dict', 'dic']),
    'spec': ('spec / spect / spic', '拉丁语 specere', '看', W + '言谈与逻辑', 'spect=看：perspective 视角，inspect 检查，respect 尊重，suspect 怀疑，prospect 前景', ['spec', 'spect', 'spic', 'specul']),
    'duc': ('duc / duct', '拉丁语 ducere', '引导', W + '高频拉丁词族', 'duc=引导：educate 教育，produce 生产，reduce 减少，induce 诱导，deduce 推论', ['duc', 'duct']),
    'fer': ('fer', '拉丁语 ferre', '带来、承受', W + '高频拉丁词族', 'fer=带：transfer 转移，refer 提及，prefer 更喜，infer 推断，confer 商议', ['fer']),
    'mit': ('mit / miss', '拉丁语 mittere', '送、放', W + '高频拉丁词族', 'mit=送：transmit 传送，submit 提交，permit 允许，admit 承认，dismiss 解散', ['mit', 'miss']),
    'pos': ('pos / pon', '拉丁语 ponere', '放置', W + '高频拉丁词族', 'pos=放：compose 组成，expose 暴露，impose 强加，oppose 反对，propose 提议', ['pos', 'pon']),
    'port': ('port', '拉丁语 portare', '搬运、港口', W + '高频拉丁词族', 'port=运：transport 运输，import 进口，export 出口，support 支持，opportunity 机会', ['port']),
    'ject': ('ject', '拉丁语 jacere', '投掷', W + '高频拉丁词族', 'ject=投：project 项目/投射，reject 拒绝，inject 注射，object 反对，subject 主题', ['ject']),
    'tract': ('tract', '拉丁语 trahere', '拉、抽', W + '高频拉丁词族', 'tract=拉：attract 吸引，contract 合同/收缩，distract 分心，extract 提取，abstract 抽象', ['tract']),
    'struct': ('struct', '拉丁语 struere', '建造', W + '高频拉丁词族', 'struct=建：construct 建造，instruct 指导，reconstruct 重建，structure 结构', ['struct']),
    'scrib': ('scrib / script', '拉丁语 scribere', '写', W + '行为与动作', 'scrib=写：describe 描述，prescribe 规定，proscribe 禁止，subscribe 订阅，manuscript 手稿', ['scrib', 'script']),
    'vid': ('vid / vis', '拉丁语 videre', '看', W + '高频拉丁词族', 'vid/vis=看：visible 可见，revise 修订，supervise 监督，provide 提供，evident 明显', ['vid', 'vis']),
    'aud': ('aud', '拉丁语 audire', '听', W + '高频拉丁词族', 'aud=听：audience 听众，audible 听得见的', ['aud']),
    'fac': ('fac / fact / fect / fic', '拉丁语 facere', '做、制造', W + '高频拉丁词族', 'fac/fect=做：manufacture 制造，efficient 高效，sufficient 充足，beneficial 有益', ['fac', 'fact', 'fect', 'fic']),
    'cap': ('cap / capt / cip / cept / ceive', '拉丁语 capere', '抓、拿', W + '高频拉丁词族', 'cap/cept=拿：accept 接受，concept 概念，perceive 察觉，receive 收到，participate 参与', ['cap', 'capt', 'cip', 'cept', 'ceive', 'cup']),
    'ten': ('ten / tain / tent / tin', '拉丁语 tenere', '握、持', W + '高频拉丁词族', 'ten/tain=持：contain 包含，maintain 维持，obtain 获得，retain 保留，sustain 支撑', ['ten', 'tain', 'tent', 'tin']),
    'ven': ('ven / vent', '拉丁语 venire', '来', W + '高频拉丁词族', 'ven=来：prevent 阻止，invent 发明，intervene 干预，convention 会议，revenue 收入', ['ven', 'vent']),
    'ced': ('ced / cess / ceed', '拉丁语 cedere', '走、让步', W + '高频拉丁词族', 'ced/cess=走：proceed 前进，succeed 成功，exceed 超过，precede 先于，concede 让步', ['ced', 'cess', 'ceed']),
    'cur': ('cur / curs / cours', '拉丁语 currere', '跑、流', W + '高频拉丁词族', 'cur=跑：current 水流，occur 发生，recur 复发，curriculum 课程', ['cur', 'curr', 'curs', 'cours']),
    'grad': ('grad / gress', '拉丁语 gradi', '步、级', W + '高频拉丁词族', 'grad/gress=步：progress 进步，congress 国会，aggressive 激进，upgrade 升级', ['grad', 'gress']),
    'stat': ('stat / stit / sist / stabl', '拉丁语 stare', '站、立', W + '高频拉丁词族', 'stat/sist=站立：assist 协助，consist 组成，insist 坚持，resist 抵抗，constitute 构成', ['stat', 'stit', 'sist', 'stabl', 'stant', 'stanc', 'stitut', 'sta', 'stan']),
    'pel': ('pel / puls', '拉丁语 pellere', '推、驱', W + '高频拉丁词族', 'pel/puls=推：compel 强迫，expel 驱逐，propel 推进，repel 击退，impulse 冲动', ['pel', 'puls']),
    'press': ('press', '拉丁语 premere', '压', W + '高频拉丁词族', 'press=压：compress 压缩，depress 压抑，express 表达，impress 印象，suppress 镇压', ['press']),
    'pend': ('pend / pens', '拉丁语 pendere', '挂、称、付', W + '高频拉丁词族', 'pend=挂/称：depend 依赖，suspend 暂停，expend 花费，compensate 补偿', ['pend', 'pens']),
    'tend': ('tend / tens / tent', '拉丁语 tendere', '伸展', W + '高频拉丁词族', 'tend=伸：extend 延伸，intend 打算，pretend 假装，contend 竞争，tension 紧张', ['tend', 'tens', 'tent']),
    'plic': ('plic / ply / plex', '拉丁语 plicare', '折叠', W + '高频拉丁词族', 'plic/ply=折：apply 应用，comply 遵从，imply 暗示，explicit 明确，implicit 含蓄，complex 复杂', ['plic', 'ply', 'plex']),
    'clud': ('clud / clus / clos', '拉丁语 claudere', '关闭', W + '高频拉丁词族', 'clud=关：include 包含，exclude 排除，conclude 结论，preclude 阻止，disclose 揭露', ['clud', 'clus', 'clos']),
    'flect': ('flect / flex', '拉丁语 flectere', '弯曲', W + '高频拉丁词族', 'flect=弯：reflect 反射/反思，deflect 偏转，flexible 灵活的', ['flect', 'flex']),
    'frag': ('frag / fract', '拉丁语 frangere', '打破', W + '高频拉丁词族', 'frag/fract=破：fragile 易碎，fragment 碎片，fracture 骨折', ['frag', 'fract']),
    'flu': ('flu / flux', '拉丁语 fluere', '流动', W + '高频拉丁词族', 'flu=流：fluent 流利，influence 影响，fluid 液体，affluent 富裕', ['flu', 'flux']),
    'fus': ('fus', '拉丁语 fundere', '倾倒、融合', W + '高频拉丁词族', 'fus=融/倒：confuse 混淆，refuse 拒绝，diffuse 扩散', ['fus']),
    'rupt': ('rupt', '拉丁语 rumpere', '破裂', W + '高频拉丁词族', 'rupt=破：interrupt 打断，disrupt 扰乱，erupt 爆发，corrupt 腐败，bankrupt 破产', ['rupt']),
    'sect': ('sect / seg', '拉丁语 secare', '切、割', W + '高频拉丁词族', 'sect=切：section 部分，sector 部门，dissect 解剖，intersect 相交', ['sect', 'seg']),
    'sed': ('sed / sess / sid', '拉丁语 sedere', '坐', W + '高频拉丁词族', 'sed/sid=坐：president 总统，resident 居民，session 会议，assess 评估，possess 拥有', ['sed', 'sess', 'sid']),
    'sens': ('sens / sent', '拉丁语 sentire', '感觉', W + '高频拉丁词族', 'sens/sent=感：sense 感觉，sensitive 敏感，consent 同意，resent 怨恨', ['sens', 'sent']),
    'ess': ('ess / sent / ent', '拉丁语 esse', '存在、本质', W + '高频拉丁词族', 'ess/sent=存在：essential 必不可少，absent 缺席，present 在场', ['ess']),
    'seq': ('seq / sequ / secut / sue', '拉丁语 sequi', '跟随', W + '高频拉丁词族', 'seq=跟随：sequence 顺序，consequence 后果，subsequent 随后，pursue 追求，execute 执行', ['seq', 'sequ', 'secut', 'sue']),
    'serv': ('serv', '拉丁语 servire', '服务、保持', W + '高频拉丁词族', 'serv=保持/服务：conserve 保护，preserve 保存，reserve 预订，observe 观察，deserve 应得', ['serv']),
    'sign': ('sign', '拉丁语 signum', '标记', W + '高频拉丁词族', 'sign=标记：design 设计，assign 分配，resign 辞职，significant 重要的', ['sign']),
    'solv': ('solv / solut', '拉丁语 solvere', '松开、解', W + '高频拉丁词族', 'solv=解：solve 解决，resolve 决心，dissolve 溶解，absolute 绝对的', ['solv', 'solut']),
    'spir': ('spir', '拉丁语 spirare', '呼吸', W + '高频拉丁词族', 'spir=呼吸：inspire 激励，aspire 渴望，conspire 共谋，expire 到期，spirit 精神', ['spir']),
    'spond': ('spond / spons', '拉丁语 spondere', '承诺、回应', W + '高频拉丁词族', 'spond=回应：respond 回应，correspond 通信/符合，responsible 负责，sponsor 赞助', ['spond', 'spons']),
    'strict': ('strict / strain', '拉丁语 stringere', '拉紧', W + '高频拉丁词族', 'strict/strain=紧：strict 严格，restrict 限制，restrain 抑制，constrain 约束', ['strict', 'strain']),
    'sum': ('sum / sumpt', '拉丁语 sumere', '拿、取', W + '高频拉丁词族', 'sum=拿取：assume 假定，consume 消耗，presume 推测，resume 恢复', ['sum', 'sumpt']),
    'tact': ('tact / tang / tag', '拉丁语 tangere', '触碰', W + '高频拉丁词族', 'tact/tang=触：contact 接触，intact 完好，tangible 有形的，contagious 传染的', ['tact', 'tang', 'tag']),
    'tort': ('tort', '拉丁语 torquere', '扭曲', W + '高频拉丁词族', 'tort=扭：distort 扭曲，torture 折磨', ['tort']),
    'trib': ('trib', '拉丁语 tribuere', '给予、分配', W + '高频拉丁词族', 'trib=给予：contribute 贡献，distribute 分配，attribute 归因于，tribute 致敬', ['trib']),
    'trud': ('trud / trus', '拉丁语 trudere', '推、闯', W + '高频拉丁词族', 'trud=推：intrude 闯入，protrude 突出', ['trud', 'trus']),
    'turb': ('turb', '拉丁语 turbare', '搅动', W + '高频拉丁词族', 'turb=搅：disturb 打扰，turbulent 动荡的', ['turb']),
    'vad': ('vad / vas', '拉丁语 vadere', '走', W + '高频拉丁词族', 'vad=走：invade 入侵，evade 逃避，pervade 弥漫', ['vad', 'vas']),
    'val': ('val / vail / valu', '拉丁语 valere', '强壮、价值', W + '高频拉丁词族', 'val=强/价：value 价值，evaluate 评估，valid 有效，prevail 盛行，equivalent 等价', ['val', 'vail', 'valu']),
    'vict': ('vict / vinc', '拉丁语 vincere', '征服', W + '高频拉丁词族', 'vict/vinc=征服：victory 胜利，convince 说服，convict 定罪，victim 受害者', ['vict', 'vinc']),
    'vit': ('vit / viv', '拉丁语 vivere', '生命', W + '高频拉丁词族', 'vit/viv=生命：vital 至关重要，vivid 生动，revive 复活，survive 幸存，vivacious 活泼', ['vit', 'viv']),
    'volv': ('volv / volut', '拉丁语 volvere', '滚、转', W + '高频拉丁词族', 'volv=转：evolve 进化，involve 涉及，revolve 旋转，revolution 革命，volume 卷/体积', ['volv', 'volut']),
    'vor': ('vor / vour', '拉丁语 vorare', '吃、吞', W + '高频拉丁词族', 'vor=吞：devour 吞噬，carnivore 食肉动物，herbivore 食草动物', ['vor', 'vour']),
    'claim': ('claim / clam', '拉丁语 clamare', '喊叫', W + '高频拉丁词族', 'claim=喊：exclaim 惊呼，proclaim 宣告，acclaim 称赞', ['claim', 'clam']),
    'plac': ('plac', '拉丁语 placare / placere', '安抚、平息', W + '行为与动作', 'plac=平息：placate 抚慰，placid 平静的，complacent 自满的', ['plac']),
    'vi': ('vi / via', '拉丁语 via', '路', W + '行为与动作', 'vi=路：obvious 明显的，obviate 排除隐患，deviate 偏离，previous 先前的，trivial 琐碎的', ['vi', 'via']),
    'fin': ('fin', '拉丁语 finis', '界限、结束', W + '高频拉丁词族', 'fin=界：final 最终，define 定义，infinite 无限，confine 限制', ['fin']),
    'mod': ('mod', '拉丁语 modus', '尺度、方式', W + '高频拉丁词族', 'mod=尺度：moderate 适度，modify 修改，accommodation 住宿/调节', ['mod']),
    'temp': ('temp / tempor', '拉丁语 tempus', '时间', W + '时间与现象', 'temp=时：temporary 暂时，contemporary 当代，temperature 温度', ['temp', 'tempor']),
    'urb': ('urb', '拉丁语 urbs', '城市', W + '褒贬与品格', 'urb=城市：urban 城市的，suburban 郊区的，urbane 彬彬有礼的', ['urb']),
    'ag': ('ag / act', '拉丁语 agere', '做、推动', W + '高频拉丁词族', 'ag/act=做/推：ambiguous 模棱两可，retroactive 追溯的，agenda 议程', ['ag', 'act']),
    'ver': ('ver', '拉丁语 verus', '真实', W + '言谈与逻辑', 'ver=真实：verify 核实，verdict 裁决', ['ver']),
    'sci': ('sci', '拉丁语 scire', '知道', W + '言谈与逻辑', 'sci=知道：science 科学，conscious 有意识，omniscient 全知', ['sci']),
    'part': ('part', '拉丁语 pars', '部分', W + '高频拉丁词族', 'part=部分：particle 微粒，partial 部分，participate 参与', ['part']),
    'norm': ('norm', '拉丁语 norma', '规范', W + '高频拉丁词族', 'norm=规范：normal 正常，enormous 巨大（超出规范）', ['norm']),
    'nov': ('nov', '拉丁语 novus', '新', W + '高频拉丁词族', 'nov=新：novel 新奇，innovate 创新，renovate 翻新', ['nov']),
    'prob': ('prob / prov', '拉丁语 probare', '测试、证明', W + '高频拉丁词族', 'prob/prov=证明：probable 可能，prove 证明，improve 改进，approve 赞成', ['prob', 'prov']),
    'quer': ('quer / quest / quir / quis', '拉丁语 quaerere', '问、寻求', W + '高频拉丁词族', 'quer/quir=寻求：question 问题，require 要求，acquire 获得，requisite 必需', ['quer', 'quest', 'quir', 'quis', 'quisit']),
    'min': ('min / mini / ministr', '拉丁语 minuere / minister', '小、服务', W + '高频拉丁词族', 'min=小/服务：minimum 最小，diminish 减少，minister 部长，administration 管理', ['min', 'mini', 'ministr']),
    'jud': ('jud / judic / just / jur', '拉丁语 judicare / jus', '判断、公正', W + '高频拉丁词族', 'jud/just=公正：judge 判断，prejudice 偏见，justify 证明正当，jury 陪审团', ['jud', 'judic', 'just', 'jur', 'juris']),
    'equ': ('equ / equi', '拉丁语 aequus', '平、相等', W + '褒贬与品格', 'equ=平等：equal 相等，equivalent 等价，equanimity 沉着，equivocal 模棱两可', ['equ', 'equi']),
    'numer': ('numer', '拉丁语 numerus', '数', W + '高频拉丁词族', 'numer=数：number 数字，numerous 众多的', ['numer']),
    'migr': ('migr', '拉丁语 migrare', '迁移', W + '高频拉丁词族', 'migr=迁：migrate 迁徙，immigrate 移入，emigrate 移出', ['migr']),
    'mort': ('mort', '拉丁语 mors', '死亡', W + '高频拉丁词族', 'mort=死：mortal 凡人，immortal 不朽', ['mort']),
    'mem': ('mem / memor', '拉丁语 memor', '记忆', W + '高频拉丁词族', 'mem=记：memory 记忆，commemorate 纪念', ['mem', 'memor']),
    'vest': ('vest', '拉丁语 vestis', '衣服', W + '高频拉丁词族', 'vest=衣：invest 投资，vest 背心', ['vest']),
    'liber': ('liber', '拉丁语 liber', '自由', W + '高频拉丁词族', 'liber=自由：liberty 自由，liberal 开明自由的', ['liber']),
    'leg': ('leg / lect', '拉丁语 legere', '读、选', W + '高频拉丁词族', 'leg/lect=选：elect 选举，select 选择，collect 收集，lecture 讲座', ['leg', 'lect']),
    'loc': ('loc', '拉丁语 locus', '地方', W + '高频拉丁词族', 'loc=地方：local 本地，locate 定位，allocate 分配', ['loc']),
    'luc': ('luc / lum / lustr', '拉丁语 lux', '光', W + '高频拉丁词族', 'luc/lustr=光：illustrate 阐明/加插图，illuminate 照亮，translucent 半透明', ['luc', 'lum', 'lustr']),
    'mob': ('mob / mot / mov', '拉丁语 movere', '移动', W + '高频拉丁词族', 'mot=动：remote 遥远，promote 促进，motion 运动，mobile 移动的', ['mob', 'mot', 'mov']),
    'nat': ('nat', '拉丁语 nasci', '出生、天生', W + '高频拉丁词族', 'nat=生：nature 自然，native 本土，nation 民族', ['nat']),
    'rect': ('rect', '拉丁语 rectus', '直、正', W + '高频拉丁词族', 'rect=正：correct 正确，direct 直接，erect 竖立', ['rect']),
    'rog': ('rog', '拉丁语 rogare', '询问、要求', W + '高频拉丁词族', 'rog=问：interrogate 审问，arrogant 傲慢', ['rog']),
    'simil': ('simil / simul', '拉丁语 similis', '相似', W + '高频拉丁词族', 'simil=似：similar 相似，simulate 模拟，resemble 相似', ['simil', 'simul', 'sembl']),
    'soci': ('soci', '拉丁语 socius', '同伴、社会', W + '高频拉丁词族', 'soci=伴/社：social 社会，sociology 社会学，associate 联系', ['soci']),
    'sol': ('sol', '拉丁语 solus / sol', '单独、太阳', W + '高频拉丁词族', 'sol=独/日：solo 独奏，isolate 隔离，solar 太阳的', ['sol']),
    'soph': ('soph', '希腊语 sophos', '智慧', W + '科学与学者', 'soph=智慧：philosophy 哲学，sophisticated 老练的', ['soph']),
    'suad': ('suad / suas', '拉丁语 suadere', '劝说', W + '高频拉丁词族', 'suad=劝：persuade 说服，dissuade 劝阻', ['suad', 'suas']),
    'term': ('term / termin', '拉丁语 terminus', '边界、结束', W + '高频拉丁词族', 'termin=界：terminal 终点，terminate 终止，determine 决定', ['term', 'termin']),
    'terr': ('terr', '拉丁语 terra', '土地', W + '高频拉丁词族', 'terr=土：territory 领土，terrain 地形', ['terr']),
    'test': ('test', '拉丁语 testis', '见证、测试', W + '高频拉丁词族', 'test=证：testify 作证，protest 抗议，contest 竞赛', ['test']),
    'text': ('text', '拉丁语 texere', '编织', W + '高频拉丁词族', 'text=编织：text 文本，context 上下文，textile 纺织品', ['text']),
    'vac': ('vac', '拉丁语 vacare', '空', W + '高频拉丁词族', 'vac=空：vacant 空的，vacation 假期，evacuate 撤离', ['vac']),
    'var': ('var / vari', '拉丁语 varius', '变化', W + '高频拉丁词族', 'var/vari=变：various 多样，variety 多样性，variable 变量', ['var', 'vari']),
    'crit': ('crit', '希腊语 krinein', '判断、区分', W + '言谈与逻辑', 'crit=判：critic 批评家，crisis 危机，criteria 标准', ['crit']),
    'eu': ('eu', '希腊语 eu', '好、美', W + '褒贬与品格', 'eu=好：euphemism 委婉语，euphoria 欣快，euphony 悦耳', ['eu']),
    'pan': ('pan', '希腊语 pan', '全部', W + '时间与现象', 'pan=全：pandemic 大流行，panorama 全景', ['pan']),
    'syn': ('syn / sym', '希腊语 syn', '一起', W + '情感与同理', 'sym/syn=一起：sympathy 同情，synchronize 同步，synonym 同义词', ['syn', 'sym']),
    'hier': ('hier', '希腊语 hieros', '神圣', W + '科学与学者', 'hier=神圣：hierarchy 等级制度', ['hier']),
    'ide': ('ide / ideo', '希腊语 idea', '观念', W + '言谈与逻辑', 'ideo=观念：ideology 意识形态，idea 想法', ['ide', 'ideo']),
    'somn': ('somn', '拉丁语 somnus', '睡眠', W + '时间与现象', 'somn=睡：insomnia 失眠', ['somn']),
    'mand': ('mand / mend', '拉丁语 mandare', '命令、委托', W + '高频拉丁词族', 'mand/mend=令/托：command 命令，demand 要求，recommend 推荐', ['mand', 'mend']),
    'calcul': ('calcul', '拉丁语 calculus', '小石子、计算', W + '科学与学者', 'calcul=小石子计数：calculate 计算，calculus 微积分', ['calcul']),
    'voc_ex': ('voc', '拉丁语 vocare', '呼唤、声音', W + '言谈与逻辑', 'voc=声：provoke 激怒，advocate 倡导', []),  # alias covered by voc
    'pol': ('pol / polit / polic', '希腊语 polis', '城邦、政治', W + '科学与学者', 'polit=城邦政治：politics 政治，policy 政策，metropolis 大都市', ['polit', 'polic', 'metropol']),
    'popul': ('popul / publ', '拉丁语 populus', '人民', W + '科学与学者', 'popul=人民：population 人口，popular 流行，public 公共', ['popul', 'publ']),
    'pot': ('pot / poss', '拉丁语 posse', '能力', W + '高频拉丁词族', 'pot=能力：omnipotent 全能，potential 潜在，possible 可能', ['pot', 'poss']),
    'prec': ('prec / preci / prais', '拉丁语 pretium', '价值、赞誉', W + '高频拉丁词族', 'preci/prais=价：precious 珍贵，appreciate 欣赏，praise 赞扬', ['prec', 'preci', 'prais']),
    'prim': ('prim', '拉丁语 primus', '第一', W + '高频拉丁词族', 'prim=首：primary 首要，primitive 原始', ['prim']),
    'priv': ('priv', '拉丁语 privus', '个人、剥夺', W + '高频拉丁词族', 'priv=私：private 私人，deprive 剥夺', ['priv']),
    'punct': ('punct', '拉丁语 punctum', '刺、点', W + '高频拉丁词族', 'punct=点：punctual 准时，punctuate 加标点', ['punct']),
    'put': ('put / putat', '拉丁语 putare', '思考、计算', W + '高频拉丁词族', 'put=算：compute 计算，reputation 名誉，dispute 争论', ['put', 'putat']),
    'rad': ('rad / radi', '拉丁语 radix / radius', '根、射线', W + '高频拉丁词族', 'rad/radi=根/射线：radical 根本，radiate 辐射，radius 半径', ['rad', 'radi']),
    'rat': ('rat', '拉丁语 ratio', '计算、理性', W + '高频拉丁词族', 'rat=理：rational 理性，rate 比率，overrate 高估', ['rat']),
    'reg': ('reg / rig', '拉丁语 regere', '统治、直', W + '高频拉丁词族', 'reg=治：regulate 管理，region 地区，rigid 僵硬', ['reg', 'rig']),
    'sacr': ('sacr', '拉丁语 sacer', '神圣', W + '高频拉丁词族', 'sacr=圣：sacred 神圣，sacrifice 牺牲', ['sacr']),
    'sat': ('sat / satis', '拉丁语 satis', '足够、满足', W + '高频拉丁词族', 'sat/satis=足：satisfy 满足，satisfaction 满意，saturate 饱和', ['sat', 'satisf', 'satur']),
    'scend': ('scend / scens / scent', '拉丁语 scandere', '攀登', W + '高频拉丁词族', 'scend=爬：ascend 上升，descend 下降，descent 下降', ['scend', 'scens', 'scent']),
    'spers': ('spers', '拉丁语 spargere', '散布', W + '高频拉丁词族', 'spers=散：disperse 驱散', ['spers']),
    'vig': ('vig', '拉丁语 vigere', '活力', W + '高频拉丁词族', 'vig=活：vigor 活力，vigilant 警觉', ['vig']),
    'civ': ('civ', '拉丁语 civis', '公民', W + '高频拉丁词族', 'civ=民：civil 公民，civilize 教化', ['civ']),
    'esthet': ('esthet / aesthet', '希腊语 aisthesis', '感觉', W + '科学与学者', 'esthet=美感：aesthetic 审美，anesthesia 麻醉', ['esthet', 'aesthet']),
    'pater': ('pater / patr', '拉丁语 pater', '父亲', W + '褒贬与品格', 'patr=父：paternal 父亲的，patriot 爱国者', ['pater', 'patr']),
    'mater': ('mater / matr', '拉丁语 mater', '母亲', W + '褒贬与品格', 'matr=母：maternal 母亲的，matrimony 婚姻', ['mater', 'matr']),
    'frater': ('frater / fratr', '拉丁语 frater', '兄弟', W + '褒贬与品格', 'fratr=兄弟：fraternity 兄弟会', ['frater', 'fratr']),
    'soror': ('soror', '拉丁语 soror', '姐妹', W + '褒贬与品格', 'soror=姐妹：sorority 女生联谊会', ['soror']),
    'prot': ('prot', '希腊语 protos', '第一', W + '科学与学者', 'prot=首：prototype 原型，protein 蛋白质', ['prot']),
    'troph': ('troph', '希腊语 trophe', '营养', W + '医疗与职业', 'troph=养：atrophy 萎缩', ['troph']),
    'stell': ('stell', '拉丁语 stella', '星', W + '科学与学者', 'stell=星：constellation 星座', ['stell']),
    'form': ('form', '拉丁语 forma', '形状', W + '高频拉丁词族', 'form=形：reform 改革，transform 变形，uniform 制服', ['form']),
    'fort': ('fort / forc', '拉丁语 fortis', '强壮、力量', W + '高频拉丁词族', 'fort/forc=强：effort 努力，comfort 安慰，force 力量，reinforce 加强', ['fort', 'forc']),
    'firm': ('firm', '拉丁语 firmus', '稳固', W + '高频拉丁词族', 'firm=固：confirm 确认，firm 坚定', ['firm']),
    'grat': ('grat', '拉丁语 gratus', '感激、喜悦', W + '高频拉丁词族', 'grat=感激：grateful 感激，congratulate 祝贺', ['grat']),
    'grav': ('grav', '拉丁语 gravis', '重', W + '高频拉丁词族', 'grav=重：gravity 重力，grave 严肃/严重', ['grav']),
    'hab': ('hab / habit', '拉丁语 habere', '拥有、居住', W + '高频拉丁词族', 'hab=住/持：inhabit 居住，habit 习惯，rehabilitate 修复', ['hab', 'habit']),
    'hum': ('hum', '拉丁语 humus', '土地、人类', W + '高频拉丁词族', 'hum=土/人：human 人类，humble 谦卑', ['hum']),
    'junct': ('junct', '拉丁语 jungere', '连接', W + '高频拉丁词族', 'junct=连：conjunction 连词，junction 交叉口', ['junct']),
    'lat': ('lat', '拉丁语 latus', '带、宽', W + '高频拉丁词族', 'lat=带：translate 翻译，relate 关联，latitude 纬度', ['lat']),
    'lev': ('lev', '拉丁语 levare', '轻、举', W + '高频拉丁词族', 'lev=举/轻：elevate 提升，relieve 减轻，alleviate 缓解', ['lev']),
    'liter': ('liter', '拉丁语 littera', '文字', W + '高频拉丁词族', 'liter=字：literature 文学，literal 字面', ['liter']),
    'ment': ('ment', '拉丁语 mens', '心智', W + '高频拉丁词族', 'ment=心智：mental 心理，mention 提及', ['ment']),
    'mir': ('mir', '拉丁语 mirari', '惊奇、看', W + '高频拉丁词族', 'mir=奇：miracle 奇迹，admire 钦佩', ['mir']),
    'ord': ('ord / ordin', '拉丁语 ordo', '秩序', W + '高频拉丁词族', 'ordin=序：order 秩序，ordinary 普通，subordinate 下属', ['ord', 'ordin']),
    'pass': ('pass', '拉丁语 passus', '步、通过', W + '高频拉丁词族', 'pass=过：passage 通道，passion 激情', ['pass']),
    'pet': ('pet', '拉丁语 petere', '寻求、冲向', W + '高频拉丁词族', 'pet=求：compete 竞争，competent 胜任，appetite 食欲，petition 请愿', ['pet']),
    'plen': ('plen / plet / ple', '拉丁语 plere', '满、充实', W + '高频拉丁词族', 'plen/plet=满：complete 完成，plenty 充足，plentiful 丰富的，implement 实施，supplement 补充', ['plen', 'plet', 'plem', 'plish', 'plent']),
    'par': ('par / parat', '拉丁语 parare', '准备、显现', W + '高频拉丁词族', 'par=备/现：prepare 准备，apparent 明显，transparent 透明，separate 分开', ['par', 'parat']),
    'cult': ('cult', '拉丁语 colere', '耕作、培养', W + '高频拉丁词族', 'cult=耕/养：culture 文化，agriculture 农业', ['cult']),
    'cycl': ('cycl', '希腊语 kyklos', '圆、环', W + '高频拉丁词族', 'cycl=圆：bicycle 自行车，recycle 回收', ['cycl']),
    'mut': ('mut', '拉丁语 mutare', '改变', W + '高频拉丁词族', 'mut=变：mutual 相互，mutation 突变', ['mut']),
    'son': ('son', '拉丁语 sonus', '声音', W + '高频拉丁词族', 'son=声：sonic 声音的，resonance 共鸣', ['son']),
    'lud': ('lud / lus', '拉丁语 ludere', '玩耍、假装', W + '高频拉丁词族', 'lud/lus=玩/假装：illusion 幻觉，delude 欺骗，prelude 前奏', ['lud', 'lus']),
    'cent': ('cent', '拉丁语 centum', '百', W + '高频拉丁词族', 'cent=百：century 世纪，percent 百分比', ['cent']),
    'corp': ('corp', '拉丁语 corpus', '身体、团体', W + '高频拉丁词族', 'corp=体：corporation 公司，incorporate 合并', ['corp']),
    'us': ('us / ut', '拉丁语 uti', '使用', W + '高频拉丁词族', 'us=用：use 使用，utilize 利用', ['us', 'ut']),
    # ---- 拓展高频古典拉丁/希腊词根（WPME 思想全词库延伸） ----
    'cre': ('cre / creas / creat', '拉丁语 creare / crescere', '创造、生长', W + '高频拉丁词族', 'cre/creas=创造生长：create 创造，increase 增加，decrease 减少，concrete 具体的', ['cre', 'creat', 'creas']),
    'lig': ('lig / leag / alli', '拉丁语 ligare', '捆绑、联结', W + '高频拉丁词族', 'lig=捆/联结：oblige 迫使，obligation 义务，religion 宗教，league 同盟，rely 依赖', ['lig', 'ligat', 'leagu']),
    'cid': ('cid / cas / cad', '拉丁语 cadere', '降落、发生', W + '高频拉丁词族', 'cid/cas=落/发生：accident 事故，incident 事件，coincide 巧合，occasion 场合，casual 随意的', ['cident', 'coincid', 'casu', 'occas', 'cadenc']),
    'cis': ('cis / cide', '拉丁语 caedere', '切、裁断', W + '高频拉丁词族', 'cis/cide=切：decide 决定，precise 精确，concise 简明，suicide 自杀，scissors 剪刀', ['precis', 'concis', 'decid', 'decis', 'suicid']),
    'merg': ('merg / mers', '拉丁语 mergere', '沉没、浸入', W + '高频拉丁词族', 'merg/mers=沉没：emerge 浮现，emergency 紧急情况，submerge 淹没，immerse 沉浸', ['merg', 'mers']),
    'gest': ('gest / ger', '拉丁语 gerere', '携带、运送', W + '高频拉丁词族', 'gest=带：gesture 手势，digest 消化，suggest 建议，register 登记，exaggerate 夸大', ['gest', 'gerat']),
    'mun': ('mun / commun', '拉丁语 munus', '公共、交换、职责', W + '高频拉丁词族', 'mun=公共/职责：community 社区，communicate 交流，immune 免疫的，municipal 市政的', ['munic', 'commun', 'immun']),
    'mon': ('mon / monit', '拉丁语 monere', '提醒、警告', W + '高频拉丁词族', 'mon=提醒：monitor 监控，monument 纪念碑，demonstrate 证明/演示，summon 召唤', ['monit', 'monum', 'demonstr', 'summon']),
    'sper': ('sper / spair', '拉丁语 sperare', '希望', W + '高频拉丁词族', 'sper=希望：prosper 繁荣，desperate 绝望的，despair 绝望', ['sper', 'spair']),
    'cert': ('cert / cern', '拉丁语 certus / cernere', '确定、分辨', W + '高频拉丁词族', 'cert/cern=确定分辨：certain 确定，certify 证明，certificate 证书，concern 关心，discern 辨别', ['cert', 'cern']),
    'pati': ('pati / pass', '拉丁语 pati', '忍受、感受', W + '高频拉丁词族', 'pati/pass=忍受/感情：patient 耐心/病人，impatient 不耐烦，passive 被动，passion 激情，compassion 同情', ['pati', 'passiv', 'passion']),
    'fess': ('fess', '拉丁语 fateri', '表白、宣称', W + '言谈与逻辑', 'fess=说/表白：confess 坦白，profess 宣称，profession 职业', ['fess']),
    'oper': ('oper', '拉丁语 opera', '工作、操作', W + '高频拉丁词族', 'oper=工作：operate 操作，cooperate 合作，operator 操作员', ['oper']),
    'neg': ('neg', '拉丁语 negare', '否认、不做', W + '言谈与逻辑', 'neg=否：negative 否定，neglect 忽视，negotiate 谈判', ['negat', 'neglect', 'negoti']),
    'medi': ('medi', '拉丁语 medius', '中间', W + '时间与现象', 'medi=中间：medium 媒介，immediate 立刻，intermediate 中级，medieval 中世纪', ['medi']),
    'thes': ('thes / thet', '希腊语 tithenai', '放置、立论', W + '科学与学者', 'thes/thet=放置立论：thesis 论文，hypothesis 假设，synthetic 合成，synthesis 综合', ['thes', 'thet']),
    'sult': ('sult / sal', '拉丁语 salire', '跳、汇集', W + '高频拉丁词族', 'sult=跳/商议：result 结果，consult 咨询，insult 侮辱，assault 袭击', ['sult', 'saul', 'salient']),
    'ident': ('ident', '拉丁语 idem', '相同、同一', W + '言谈与逻辑', 'ident=相同：identical 同一的，identity 身份，identify 识别', ['ident']),
    'sen': ('sen', '拉丁语 senex', '年老、资深', W + '褒贬与品格', 'sen=老：senior 年长/资深，senate 参议院，senator 参议员', ['seni', 'senat']),
    'sur': ('sur', '拉丁语 securus', '确定、保证', W + '高频拉丁词族', 'sur=确信：sure 确定，assure 保证，insure 保险，ensure 确保', ['assur', 'insur', 'ensur']),
    'cura': ('cur / curat', '拉丁语 cura', '照料、关心', W + '高频拉丁词族', 'cura=照料/准确：cure 治愈，curious 好奇，accurate 准确，secure 安全', ['curat', 'curi', 'secur', 'accur']),
    'vot': ('vot / vow', '拉丁语 vovere', '发誓、献身', W + '行为与动作', 'vot=发誓：vote 投票，devote 奉献，devotion 热爱', ['vot']),
    'nav': ('nav / naut', '拉丁语 navis', '船、航行', W + '高频拉丁词族', 'nav=船：navy 海军，navigate 航行，navigation 导航', ['navig', 'navy', 'naut']),
    'stinct': ('stinct / sting', '拉丁语 stinguere', '刺、区别、熄灭', W + '高频拉丁词族', 'stinct=刺/区别：instinct 本能，distinct 清晰区别，extinct 灭绝', ['stinct', 'sting']),
    'labor': ('labor', '拉丁语 labor', '劳动、工作', W + '高频拉丁词族', 'labor=劳动：labor 劳动，elaborate 详尽精制，collaborate 合作', ['labor']),
    'flict': ('flict', '拉丁语 fligere', '打击、冲突', W + '高频拉丁词族', 'flict=打：conflict 冲突，afflict 折磨，inflict 施加痛苦', ['flict']),
    'tect': ('tect / teg', '拉丁语 tegere', '掩盖、保护', W + '高频拉丁词族', 'tect/teg=盖/护：protect 保护，detect 察觉，detective 侦探，integer 整数，integrate 整合', ['tect', 'tegr', 'integ']),
    'long': ('long / leng', '拉丁语 longus', '长', W + '高频拉丁词族', 'long=长：prolong 延长，longitude 经度，belong 属于，length 长度', ['long', 'leng']),
    'medic': ('med / medic', '拉丁语 mederi', '医疗、药', W + '医疗与职业', 'medic=医：medical 医学的，medicine 药，remedy 补救/疗法', ['medic', 'remed']),
    'lic': ('lic / licit', '拉丁语 licere', '允许、引诱', W + '高频拉丁词族', 'lic=允许/引：licence 执照，delicate 精致，delicious 美味，elicit 引出', ['licen', 'delic', 'elicit', 'solicit']),
    'sert': ('sert', '拉丁语 serere', '加入、排列', W + '高频拉丁词族', 'sert=加入/说：insert 插入，assert 断言，desert 抛弃/沙漠，exert 施加', ['insert', 'desert', 'assert', 'exert']),
    'acu': ('acu / ac', '拉丁语 acus', '尖、敏锐、酸', W + '高频拉丁词族', 'acu=尖/锐：acute 敏锐/急性，acupuncture 针灸，acid 酸', ['acut', 'acupunct', 'acid']),
    'agr': ('agr', '拉丁语 ager', '田地', W + '科学与学者', 'agr=田地：agriculture 农业，acre 英亩', ['agric', 'agra']),
    'am': ('am / amat', '拉丁语 amare', '爱、友好', W + '情感与同理', 'am=爱：amateur 业余爱好者，amiable 和蔼，amity 友好', ['amateur', 'amiab', 'amity', 'amor']),
    'ann': ('ann / enn', '拉丁语 annus', '年', W + '时间与现象', 'ann/enn=年：annual 年度的，anniversary 周年，millennium 千年', ['annu', 'anniv', 'enni']),
    'auth': ('aug / auct / auth', '拉丁语 augere', '增长、权威', W + '高频拉丁词族', 'auth/aug=增长创造：author 作者，authority 权威，auction 拍卖，augment 扩大', ['author', 'auct', 'augm']),
    'barr': ('barr', '古法语 barre', '横木、障碍', W + '行为与动作', 'barr=栏/阻：barrier 障碍，barrel 桶，embarrass 使尴尬', ['barr', 'embarrass']),
    'bat': ('bat', '拉丁语 battuere', '击打', W + '高频拉丁词族', 'bat=击打：debate 辩论，combat 战斗，battle 战役', ['debat', 'combat', 'battl', 'batter']),
    'caut': ('caut', '拉丁语 cavere', '小心、防备', W + '高频拉丁词族', 'caut=小心：caution 谨慎，cautious 谨慎的，precaution 预防', ['caut', 'precaut']),
    'centr': ('centr', '希腊语 kentron', '中心', W + '科学与学者', 'centr=中心：central 中心，concentrate 集中，eccentric 古怪', ['centr']),
    'cit': ('cit', '拉丁语 citare', '呼唤、激发', W + '言谈与逻辑', 'cit=唤：cite 引用，recite 背诵，excite 兴奋，incite 煽动', ['recit', 'excite', 'incite', 'solicit']),
    'clin': ('clin', '拉丁语 clinare', '倾斜', W + '高频拉丁词族', 'clin=倾斜：decline 下降/婉拒，incline 倾向，clinic 诊所', ['clin']),
    'crim': ('crimin', '拉丁语 crimen', '区分、罪行', W + '高频拉丁词族', 'crimin=分辨/罪：crime 犯罪，criminal 罪犯，discriminate 歧视/区分', ['crimin']),
    'dent': ('dent', '拉丁语 dens', '牙', W + '医疗与职业', 'dent=牙：dental 牙科，dentist 牙医', ['dental', 'dentist', 'indent']),
    'doc': ('doc / doct', '拉丁语 docere', '教导', W + '言谈与逻辑', 'doc/doct=教：doctor 博士/医生，document 文件，doctrine 教条', ['doct', 'docum']),
    'dom': ('dom / domin', '拉丁语 domus / dominus', '房屋、统治', W + '高频拉丁词族', 'dom/domin=屋/统治：domestic 国内/家庭，domain 领域，dominate 支配，predominant 占主导', ['domes', 'domin', 'domain']),
    'dorm': ('dorm', '拉丁语 dormire', '睡眠', W + '时间与现象', 'dorm=睡：dormitory 宿舍，dormant 休眠', ['dorm']),
    'fam': ('fam', '拉丁语 fama', '名声、传言', W + '褒贬与品格', 'fam=名声：fame 名声，famous 著名，infamous 声名狼藉', ['famous', 'defam', 'infam']),
    'fat': ('fat', '拉丁语 fatum', '命运', W + '高频拉丁词族', 'fat=命运：fate 命运，fatal 致命', ['fatal']),
    'fend': ('fend / fens', '拉丁语 fendere', '抵挡、打击', W + '高频拉丁词族', 'fend/fens=打击/挡：defend 防卫，defense 防御，offend 冒犯', ['fend', 'fens']),
    'fix': ('fix', '拉丁语 figere', '固定', W + '高频拉丁词族', 'fix=固定：fix 固定，prefix 前缀，suffix 后缀', ['fix']),
    'flam': ('flam / flagr', '拉丁语 flamma', '火焰、燃烧', W + '高频拉丁词族', 'flam=火：flame 火焰，inflame 激怒/发炎，inflammable 易燃', ['flam', 'flagr']),
    'flat': ('flat', '拉丁语 flare', '吹气、膨胀', W + '高频拉丁词族', 'flat=吹：inflate 充气/膨胀，inflation 通货膨胀，deflate 放气', ['inflat', 'deflat']),
    'her': ('her / hes', '拉丁语 haerere', '粘附、停滞', W + '高频拉丁词族', 'her/hes=粘附：adhere 坚持/粘附，inherent 固有的，coherent 连贯，cohesion 凝聚，hesitate 犹豫', ['adher', 'inher', 'coher', 'cohes', 'adhes', 'hesit']),
    'herit': ('herit / heir', '拉丁语 heres', '继承', W + '高频拉丁词族', 'herit=继承：inherit 继承，heritage 遗产，heir 继承人', ['herit', 'heir']),
    'horr': ('horr', '拉丁语 horrere', '战栗、恐惧', W + '情感与同理', 'horr=怕：horror 恐怖，horrible 可怕', ['horr']),
    'insul': ('insul / isol', '拉丁语 insula', '岛、隔离', W + '高频拉丁词族', 'insul/isol=岛/隔开：insulate 绝缘/隔离，isolate 孤立，peninsula 半岛', ['insul', 'isol']),
    'journ': ('journ', '拉丁语 diurnus', '日、一天', W + '高频拉丁词族', 'journ=一天：journal 日报/期刊，journalist 记者，journey 旅程', ['journ']),
    'later': ('later', '拉丁语 latus', '边、侧', W + '高频拉丁词族', 'later=边：lateral 侧面的，bilateral 双边的，multilateral 多边的', ['later']),
    'lax': ('lax / leas', '拉丁语 laxus', '松弛', W + '行为与动作', 'lax=松：relax 放松，relaxation 消遣，lax 松懈', ['relax']),
    'leg_law': ('leg / legis', '拉丁语 lex', '法律', W + '高频拉丁词族', 'leg/legis=法律：legal 合法，illegal 非法，legislate 立法，legitimate 合法的', ['legal', 'legis', 'legit', 'privileg']),
    'limin': ('limin / limit', '拉丁语 limen / limes', '门槛、界限', W + '高频拉丁词族', 'limin/limit=界限：limit 限制，eliminate 消除，preliminary 初步', ['limin', 'limit']),
    'liqu': ('liqu', '拉丁语 liquere', '流动、液体', W + '科学与学者', 'liqu=液：liquid 液体，liquor 酒，liquidity 流动性', ['liqu']),
    'luxur': ('luxur', '拉丁语 luxus', '过剩、奢华', W + '高频拉丁词族', 'luxur=奢华：luxury 奢侈品，luxuriant 繁茂', ['luxur']),
    'machin': ('machin / mechan', '希腊语 mekhane', '机械', W + '科学与学者', 'machin/mechan=机械：machine 机器，machinery 机械，mechanic 技工，mechanism 机制', ['machin', 'mechan']),
    'main': ('main / man', '拉丁语 manere', '留、持久', W + '高频拉丁词族', 'main/man=留：remain 保持/剩余，remainder 剩余，permanent 永久', ['remain', 'perman']),
    'mens': ('mens / measur', '拉丁语 metiri', '测量、尺度', W + '科学与学者', 'mens=测量：measure 测量，dimension 维度，immense 巨大', ['immens', 'dimens', 'measur']),
    'merch': ('merc / merch', '拉丁语 merx', '货物、贸易', W + '高频拉丁词族', 'merc/merch=商：commerce 商业，commercial 商业的，merchant 商人', ['merc', 'merch']),
    'mor': ('mor', '拉丁语 mos', '习俗、道德', W + '褒贬与品格', 'mor=道德习俗：moral 道德，morality 品德，immoral 不道德', ['moral', 'immoral']),
    'mount': ('mount', '拉丁语 mons', '山、上升', W + '高频拉丁词族', 'mount=升/山：mountain 山，amount 总额，mount 登上，surmount 克服', ['mount']),
    'myst': ('myst', '希腊语 mystes', '神秘、秘密', W + '科学与学者', 'myst=秘密：mystery 神秘，mysterious 神秘的，myth 神话', ['myst']),
    'nounc': ('nounc / nunc', '拉丁语 nuntiare', '报告、宣告', W + '言谈与逻辑', 'nounc=说/报：announce 宣布，pronounce 发音/宣称，denounce 谴责', ['nounc', 'nunci']),
    'nutr': ('nutr / nour', '拉丁语 nutrire', '滋养、培育', W + '医疗与职业', 'nutr/nour=滋养：nutrition 营养，nutrient 营养物，nourish 滋养', ['nutr', 'nour']),
    'peri': ('peri / pert', '拉丁语 periri', '尝试、经历', W + '高频拉丁词族', 'peri/pert=尝试：experience 经验，experiment 实验，expert 专家，expertise 专长', ['experi', 'expert']),
    'propri': ('propri / proper', '拉丁语 proprius', '自己、恰当', W + '行为与动作', 'propri=恰当/自有：proper 恰当，property 财产，appropriate 合适', ['propri', 'proper']),
    'quant': ('quant', '拉丁语 quantus', '多少、数量', W + '科学与学者', 'quant=数量：quantity 数量，quantitative 定量的', ['quant']),
    'rap': ('rap', '拉丁语 rapere', '猛抓、急促', W + '高频拉丁词族', 'rap=急抓：rapid 迅速的，rapture 狂喜', ['rapid']),
    'simpl': ('simpl / singul', '拉丁语 simplex', '单一、简单', W + '高频拉丁词族', 'simpl/sing=一：simple 简单，simplify 简化，single 单一，singular 单数', ['simpl', 'singul', 'single']),
    'spher': ('spher', '希腊语 sphaira', '球体', W + '科学与学者', 'spher=球：sphere 球体，atmosphere 大气层，hemisphere 半球', ['spher']),
    'toler': ('toler', '拉丁语 tolerare', '忍受、容忍', W + '情感与同理', 'toler=忍受：tolerate 容忍，tolerance 宽容', ['toler']),
    'tour': ('tour', '希腊语 tornos', '转动、周游', W + '高频拉丁词族', 'tour=转：tour 旅游，tourist 游客，tourism 旅游业', ['tour']),
    'trem': ('trem', '拉丁语 tremere', '颤抖', W + '情感与同理', 'trem=抖：tremble 发抖，tremendous 巨大的', ['trem']),
    'tut': ('tut / tui', '拉丁语 tueri', '看护、指导', W + '高频拉丁词族', 'tut=看护：tutor 导师，tutorial 教程，tuition 学费，intuition 直觉', ['tutor', 'tuiti', 'intuit']),
    'veg': ('veg / veget', '拉丁语 vegere', '生长、生机', W + '科学与学者', 'veg=生机：vegetable 蔬菜，vegetarian 素食者，vegetation 植被', ['veget']),
    'viol': ('viol', '拉丁语 violare', '暴力、侵犯', W + '高频拉丁词族', 'viol=暴/力：violent 暴力，violence 暴力，violate 违背', ['viol']),
    'mar': ('mar', '拉丁语 mare', '海', W + '科学与学者', 'mar=海：marine 海洋的，submarine 潜水艇，maritime 海事的', ['marin', 'submarin', 'maritim']),
    'uni': ('uni', '拉丁语 unus', '单一、合一', W + '高频拉丁词族', 'uni=一：unit 单位，unite 联合，union 联盟，unique 独特，universe 宇宙，uniform 统一/制服', ['unit', 'uniqu', 'univ', 'unif', 'union']),
    'tail': ('tail', '古法语 tailler', '切、剪裁', W + '高频拉丁词族', 'tail=切：detail 细节，retail 零售，tailor 裁缝，entail 牵涉', ['detail', 'retail', 'tailor', 'entail']),
    'host': ('host / hospit', '拉丁语 hospes / hostis', '客人、敌人', W + '褒贬与品格', 'host/hospit=客/敌：host 主人，hostile 敌对，hospital 医院，hospitality 好客', ['host', 'hospit']),
    'it_go': ('it', '拉丁语 ire', '走、行', W + '高频拉丁词族', 'it=走：exit 出口，transit 过境，circuit 电路/巡回，ambition 野心，initiative 主动性', ['exit', 'transit', 'circuit', 'initiat', 'ambit']),
    'man_hand': ('man / manu', '拉丁语 manus', '手', W + '行为与动作', 'man/manu=手：manual 手动，manage 管理，manner 方式，manipulate 操纵，manifest 显现', ['manu', 'mani', 'manual', 'manner', 'manag']),
    'aqu': ('aqu', '拉丁语 aqua', '水', W + '科学与学者', 'aqu=水：aquarium 水族馆，aquatic 水生的', ['aquat', 'aquar']),
    'aer': ('aer', '希腊语 aer', '空气', W + '科学与学者', 'aer=空气：aerial 空中的，aerospace 航空航天', ['aer']),
    'pac': ('pac / peas', '拉丁语 pax', '和平、安抚', W + '褒贬与品格', 'pac=和：peace 和平，pacific 太平洋/温和，pacify 安抚', ['pacif', 'peace', 'appeas']),
    'bell': ('bell', '拉丁语 bellum', '战争、反抗', W + '行为与动作', 'bell=战：rebel 反叛，rebellion 叛乱', ['rebel']),
    'lys': ('lys / lyt', '希腊语 lyein', '松开、分析', W + '科学与学者', 'lys=松解：analyse 分析，analysis 分析，paralyse 使瘫痪', ['analys', 'analyt', 'paralys', 'cataly']),
    'electr': ('electr', '希腊语 elektron', '电', W + '科学与学者', 'electr=电：electric 电的，electricity 电力，electron 电子', ['electr']),
    'clar': ('clar', '拉丁语 clarus', '清楚、明亮', W + '言谈与逻辑', 'clar=清：clear 清楚，clarify 澄清，declare 宣布', ['clar', 'declar']),
    'pur': ('pur', '拉丁语 purus', '纯洁、净化', W + '高频拉丁词族', 'pur=纯：pure 纯粹，purify 净化，impure 不纯', ['purif', 'pure', 'purg', 'impure']),
    'capit': ('capit / chief', '拉丁语 caput', '头、首领', W + '高频拉丁词族', 'capit/chief=头：capital 首都/资本，captain 队长，chief 首领，achieve 实现', ['capit', 'chief', 'achiev', 'captai']),
    'ped_foot': ('ped', '拉丁语 pes', '脚、步伐', W + '行为与动作', 'ped(拉丁)=脚：pedestrian 行人，expedition 远征，impede 阻碍', ['pedestr', 'expedit', 'imped']),
    'salv': ('salv / saf', '拉丁语 salvus', '安全、拯救', W + '高频拉丁词族', 'salv/saf=救/安：save 拯救，safe 安全，salvation 拯救', ['salvat', 'saf', 'save']),
    'san': ('san', '拉丁语 sanus', '健康、清醒', W + '医疗与职业', 'san=健康：sane 理智的，insane 疯狂，sanitary 卫生的', ['sanit', 'insan']),
    'plaud': ('plaud / plod / plos', '拉丁语 plaudere', '拍击、爆裂', W + '高频拉丁词族', 'plaud/plos=爆/拍：applaud 鼓掌，explode 爆炸，explosive 爆炸性的，plausible 有理的', ['plaud', 'plaus', 'plod', 'plos']),
    'laps': ('laps', '拉丁语 labi', '滑落、失误', W + '高频拉丁词族', 'laps=滑：collapse 坍塌，elapse 逝去，relapse 复发', ['laps']),
    'err': ('err', '拉丁语 errare', '走偏、犯错', W + '言谈与逻辑', 'err=偏：error 错误，erratic 古怪，erroneous 错误的', ['error', 'erron', 'errat']),
    'fug': ('fug', '拉丁语 fugere', '逃离', W + '行为与动作', 'fug=逃：refuge 避难所，refugee 难民', ['fug']),
    'alt': ('alt', '拉丁语 altus', '高', W + '高频拉丁词族', 'alt=高：altitude 海拔，exalt 提升/赞扬', ['altit', 'exalt']),
    'brev': ('brev / brief', '拉丁语 brevis', '短', W + '高频拉丁词族', 'brev/brief=短：brief 简短，abbreviate 缩写', ['brev', 'brief']),
    'cav': ('cav', '拉丁语 cavus', '空洞', W + '高频拉丁词族', 'cav=空洞：cave 洞穴，cavity 空腔，excavate 挖掘', ['cav', 'excav']),
    'lingu': ('lingu', '拉丁语 lingua', '语言、舌', W + '科学与学者', 'lingu=语言：language 语言，linguistics 语言学，bilingual 双语的', ['lingu']),
    'govern': ('govern / cyber', '希腊语 kybernan', '掌舵、治理', W + '高频拉丁词族', 'govern=掌舵治理：govern 统治，government 政府，governor 州长/主管', ['govern', 'cyber']),
    'treat': ('treat', '拉丁语 tractare', '处理、拉引', W + '高频拉丁词族', 'treat=处理：treat 对待，treatment 治疗，retreat 撤退，treaty 条约', ['treat']),
    'circ': ('circ', '拉丁语 circus', '圆、环、周转', W + '高频拉丁词族', 'circ=圆环：circle 圆，circular 圆形的，circulate 流通，circuit 电路', ['circ']),
    'divid': ('divid / divis', '拉丁语 dividere', '分开、分配', W + '高频拉丁词族', 'divid=分：divide 分开，division 部门，individual 个体，devise 设计', ['divid', 'divis', 'devis']),
    'nect': ('nect / nex', '拉丁语 nectere', '连接、捆绑', W + '高频拉丁词族', 'nect=连：connect 连接，connection 联系，disconnect 断开，annex 兼并', ['nect', 'annex']),
    'sal': ('sal', '拉丁语 sal', '盐、薪俸', W + '高频拉丁词族', 'sal=盐：salt 盐，salary 工资（买盐津贴），salad 沙拉', ['salar', 'salt']),
    'temper': ('temper', '拉丁语 temperare', '调和、脾性、适度', W + '高频拉丁词族', 'temper=调和：temper 脾气，temperate 温和，temperament 气质，temperature 温度', ['temper']),
    'flor': ('flor / flour', '拉丁语 flos', '花、兴旺', W + '科学与学者', 'flor=花：flower 花，flour 面粉（精华），flourish 繁荣，floral 花的', ['flor', 'flour']),
}
del ROOTS['voc_ex']

# ---------------------------------------------------------------- 《英语说文解字》主题词群 (同主题跨词根串记)
# id: (title, desc, member_words)
WPME_THEMES = {
    'personality': (
        '说文解字 · 性格与社交类型',
        'WPME 第1单元：利己/利他、内向/外向、爱人/厌世对照词组',
        ['ego', 'egoist', 'egotist', 'egocentric', 'egomaniac', 'altruist', 'altruism', 'altruistic', 'introvert', 'extrovert', 'ambivert', 'misanthrope', 'misogynist', 'philanthropy', 'philanthropist'],
    ),
    'dexterity': (
        '说文解字 · 灵巧与人际规则',
        'WPME 第2单元：灵巧(右) vs 阴险(左)、婚姻制度同组词',
        ['ambidextrous', 'dexterous', 'adroit', 'sinister', 'alter', 'alternate', 'alternative', 'altercation', 'monogamy', 'bigamy', 'polygamy'],
    ),
    'doctors': (
        '说文解字 · 医生专科与身心',
        'WPME 第3单元：心理、精神、儿科、皮肤、眼科、骨科、心内、神经等临床专科群',
        ['psychology', 'psychologist', 'psychiatry', 'psychiatrist', 'psychosomatic', 'pediatric', 'dermatology', 'ophthalmology', 'optometrist', 'oculist', 'orthopedic', 'orthodontist', 'cardiology', 'neurology', 'osteopath', 'podiatrist', 'geriatric'],
    ),
    'scholars': (
        '说文解字 · 科学学科与学者',
        'WPME 第4单元：生命、地理、天文、生物、历史时间与精密观测学科群',
        ['anthropology', 'anthropologist', 'biology', 'biography', 'autobiography', 'graphology', 'geography', 'geology', 'geometry', 'astronomy', 'astrology', 'botany', 'zoology', 'ecology', 'sociology', 'technology', 'chronology', 'synchronize'],
    ),
    'empathy': (
        '说文解字 · 情感同理与心境',
        'WPME 第5单元：同情/共情/冷漠/反感、投缘与心境词组',
        ['sympathy', 'empathy', 'apathy', 'antipathy', 'telepathy', 'pathology', 'congenial', 'equanimity', 'animosity', 'magnanimous', 'unanimous'],
    ),
    'character': (
        '说文解字 · 善恶褒贬与信誉',
        'WPME 第6单元：善/恶、合群/出格、可信/轻信、诚实与怀疑对比群',
        ['benevolent', 'malevolent', 'beneficial', 'malicious', 'benign', 'malign', 'gregarious', 'egregious', 'congregate', 'segregate', 'credible', 'credulous', 'incredible', 'incredulous', 'credential'],
    ),
    'speech': (
        '说文解字 · 言谈逻辑与话风',
        'WPME 第7单元：沉默/健谈、啰嗦/逐字、含糊/断言同组词',
        ['tacit', 'taciturn', 'eloquent', 'loquacious', 'colloquial', 'verbose', 'verbatim', 'proverb', 'equivocate', 'equivocal', 'ambiguous', 'predict', 'contradict', 'verdict', 'dictate'],
    ),
    'conduct': (
        '说文解字 · 处世行为与评判',
        'WPME 第8单元：明令禁止/开方、排除障碍、托付信任与安抚拖延词组',
        ['confide', 'confident', 'confidential', 'fidelity', 'diffident', 'disparage', 'proscribe', 'prescribe', 'obviate', 'obvious', 'deviate', 'trivial', 'condone', 'placate', 'placid', 'procrastinate', 'notorious'],
    ),
    # ---- WPME 思想拓展：高频考试与日常核心概念主题群 ----
    'time_pace': (
        '说文解字 · 时间、持续与急缓',
        '从长期慢性到转瞬即逝：时间长度、前后顺序与拖延节奏词群',
        ['chronic', 'chronology', 'synchronize', 'anachronism', 'ephemeral', 'temporary', 'contemporary', 'permanent', 'annual', 'anniversary', 'procrastinate', 'subsequent', 'previous', 'preliminary', 'abbreviate', 'prolong', 'immediate', 'elapse', 'frequent'],
    ),
    'logic_evidence': (
        '说文解字 · 推理、判断与证据',
        '从假设、推论到核实驳斥：学术论证与思辨核心词群',
        ['deduce', 'infer', 'imply', 'conclude', 'verify', 'criteria', 'critical', 'hypothesis', 'thesis', 'synthesis', 'analysis', 'analyse', 'speculate', 'assume', 'presume', 'justify', 'rational', 'valid', 'invalid', 'certify', 'discern', 'identify'],
    ),
    'knowledge_mind': (
        '说文解字 · 认知、记忆与觉察',
        '大脑如何捕捉信息、形成概念、记住或忽视：认知心智词群',
        ['cognition', 'recognize', 'conscious', 'perceive', 'conceive', 'concept', 'comprehend', 'apprehend', 'agnostic', 'ignore', 'ignorance', 'memory', 'commemorate', 'mental', 'intuition', 'remind', 'aware'],
    ),
    'law_order': (
        '说文解字 · 法治、规则与约束',
        '立法、裁判、合规与禁止：规则秩序相关高频词群',
        ['legal', 'illegal', 'legislate', 'legislation', 'legitimate', 'judge', 'justice', 'prejudice', 'jurisdiction', 'verdict', 'regulate', 'regulation', 'norm', 'normal', 'comply', 'prohibit', 'oblige', 'obligation', 'commit', 'restrict', 'confine', 'privilege', 'ban', 'forbid'],
    ),
    'society_politics': (
        '说文解字 · 城市、公共与治理',
        '城邦公民、制度治理与公共事务：社会政治高频词群',
        ['democracy', 'bureaucracy', 'hierarchy', 'republic', 'policy', 'politics', 'govern', 'government', 'governor', 'citizen', 'civil', 'civilize', 'urban', 'suburban', 'urbane', 'community', 'public', 'population', 'municipal', 'senate', 'senator', 'parliament', 'reform'],
    ),
    'economy_value': (
        '说文解字 · 经济、价值与供需',
        '评估价值、制造流通、收支盈亏与市场交换词群',
        ['value', 'evaluate', 'equivalent', 'precious', 'appreciate', 'economy', 'commerce', 'commercial', 'merchant', 'manufacture', 'revenue', 'expense', 'compensate', 'deposit', 'invest', 'profit', 'import', 'export', 'consume', 'supply', 'demand', 'monopoly', 'bankrupt', 'inflation', 'salary'],
    ),
    'work_craft': (
        '说文解字 · 建造、协作与运作',
        '从打地基建造到精密机构运转、多人协同工作的词群',
        ['construct', 'structure', 'reconstruction', 'architect', 'instruct', 'operate', 'cooperate', 'collaborate', 'elaborate', 'labor', 'mechanism', 'machine', 'implement', 'manage', 'administer', 'coordinate', 'organize', 'establish', 'accomplish'],
    ),
    'growth_change': (
        '说文解字 · 创造、生长与演变',
        '出生繁衍、革新演变、扩增还是萎缩：变化与成长词群',
        ['create', 'creature', 'recreation', 'increase', 'decrease', 'evolve', 'revolution', 'transform', 'reform', 'modify', 'innovate', 'renovate', 'novel', 'mature', 'flourish', 'vital', 'survive', 'revive', 'adapt', 'progress'],
    ),
    'motion_space': (
        '说文解字 · 移动、路径与边界',
        '跨越边界、前进后退、偏离正轨与通道界限词群',
        ['transport', 'transfer', 'migrate', 'immigrate', 'emigrate', 'proceed', 'succeed', 'exceed', 'precede', 'avenue', 'circuit', 'transit', 'exit', 'ascend', 'descend', 'invade', 'evade', 'pervade', 'remote', 'limit', 'eliminate', 'territory', 'continent'],
    ),
    'conflict_defense': (
        '说文解字 · 冲突、保护与抗争',
        '冲突打击、防御反抗、危机急救与幸存词群',
        ['conflict', 'inflict', 'afflict', 'defend', 'defense', 'offend', 'protect', 'resist', 'protest', 'rebel', 'rebellion', 'combat', 'debate', 'hostile', 'aggressive', 'crisis', 'emergency', 'rescue', 'violent', 'violence'],
    ),
    'persuasion_stance': (
        '说文解字 · 态度、说服与分歧',
        '倡导劝说、赞同让步、拒绝反对与谈判妥协词群',
        ['persuade', 'dissuade', 'advocate', 'propose', 'oppose', 'object', 'reject', 'accept', 'consent', 'resent', 'agree', 'disagree', 'differ', 'dispute', 'approve', 'support', 'insist', 'persist', 'concede', 'negotiate'],
    ),
    'vision_focus': (
        '说文解字 · 观察、视角与清晰度',
        '用眼看、换视角审视、看清或含糊不清的词群',
        ['perspective', 'aspect', 'inspect', 'respect', 'suspect', 'prospect', 'retrospect', 'circumspect', 'visible', 'evident', 'revise', 'supervise', 'transparent', 'apparent', 'clarify', 'declare', 'illustrate', 'illuminate', 'vague', 'obscure'],
    ),
    'quantity_scale': (
        '说文解字 · 数量、比例与程度',
        '多少大小、充足匮乏与精准计量词群',
        ['numerous', 'number', 'multiple', 'multiply', 'quantity', 'quantitative', 'measure', 'dimension', 'immense', 'enormous', 'magnify', 'minimum', 'diminish', 'abundant', 'plenty', 'plentiful', 'sufficient', 'deficient', 'adequate', 'excess', 'proportion'],
    ),
    'nature_life': (
        '说文解字 · 自然、生态与宇宙',
        '大地海洋、气候空气、动植物与宇宙现象词群',
        ['nature', 'natural', 'ecology', 'environment', 'agriculture', 'marine', 'submarine', 'terrain', 'solar', 'cosmos', 'atmosphere', 'hemisphere', 'aquatic', 'fluid', 'flora', 'species', 'planet', 'disaster'],
    ),
    'education_culture': (
        '说文解字 · 教育、文字与传播',
        '读写记录、学术出版、文化传承与教学培养词群',
        ['education', 'pedagogy', 'academic', 'literature', 'literal', 'manuscript', 'publish', 'describe', 'transcribe', 'inscribe', 'journal', 'journalist', 'culture', 'multicultural', 'tradition', 'heritage', 'inherit', 'tutor', 'tutorial', 'scholar', 'scholarship'],
    ),
    'emotion_connection': (
        '说文解字 · 情绪、吸引与人际',
        '热爱共情、鼓舞厌烦、信赖吸引与人际纽带词群',
        ['passion', 'compassion', 'patient', 'impatient', 'inspire', 'aspire', 'attract', 'entertain', 'satisfy', 'satisfaction', 'grateful', 'cordial', 'amiable', 'associate', 'unite', 'rely', 'trust', 'embarrass', 'hesitate'],
    ),
}

# ---------------------------------------------------------------- 拒绝名单：
# 1) HARD_TRAPS：严禁在任何轨里拆解的陷阱词（含 folk etymology 与 verify 保护词）
HARD_TRAPS = set('''
pretty prey press carpet island iron inch ink inn reason read real reach red rent rest
common come cone copy cost country mother father brother sister butter letter better matter water
table book house dog cat run person planet orange apple banana coffee sugar window winter summer
spring autumn garden market silver golden finger shoulder stomach monkey donkey turkey target
pocket ticket rocket jacket bucket basket blanket exact footpath path pathway footstep
understand undergo underline undermine underwear under water weather whether
surgery adoptive comedy aside headline heroic moisture basically per tender
'''.split())

# 2) DENY：Layer 2 严格拆解黑名单（包含虚词与原生常用基础词）
DENY = HARD_TRAPS | set('''
color colour favour honor honour labour neighbour invitation considerate considering outlook champion
about above across after again against almost alone along already also although always among
another answer any anybody anyone anything around because before behind below beside besides
between beyond body both bring build built business buy call came care carry case cause certain
change child children choose city class clear close cold coming could course court cover dark
deep done door down draw during each early earth easy eight else enough even ever every
example eye face fact fall family far feel few field figure fill find fire first fish five
follow food form found four free friend from full game gave give glad good got great green
ground group grow had half hand happen hard have head hear heart help here high hold home hope
hour hundred idea keep kind knew know land large last late laugh lead learn leave left less
life light like line list little live long look lose love made make many may mean meet might
mind minute miss moment money month more most move much must name near need never new next
night nine nothing now off often once only open order other over own page paper part
people place plan play point power put question quick quite rain read ready right river road
rock room round said same saw say school sea second see seem self send sense seven shall
share short should show side since six sleep small snow some something sometimes soon sound
south speak special stand start state stay step still stop story street strong such sudden
summer sure take talk tell ten than thank that their them then there these thing think third
this those though thought three through time today together told tone took toward town travel
tree true try turn twenty under until upon used very view voice wait walk want warm watch
water week well went were what when where which while white whole whom whose wide wife will
wind wish with within without woman wonder word work world would write wrong year young
'''.split())

# 3) FUNCTION_STOPWORDS：虚词/代词/基数词（不做 Track 2/3 词族拓展）
FUNCTION_STOPWORDS = DENY - {
    'agree', 'build', 'care', 'change', 'clear', 'close', 'color', 'colour', 'consider', 'cover',
    'dark', 'deep', 'draw', 'easy', 'face', 'fair', 'fall', 'far', 'feel', 'figure', 'fill',
    'follow', 'form', 'free', 'friend', 'full', 'glad', 'good', 'great', 'grow', 'happy', 'hard',
    'help', 'high', 'hold', 'home', 'hope', 'human', 'idea', 'invitation', 'kind', 'know',
    'large', 'late', 'laugh', 'lead', 'learn', 'light', 'like', 'line', 'live', 'long', 'look',
    'love', 'make', 'mean', 'mind', 'miss', 'move', 'name', 'near', 'need', 'new', 'open', 'order',
    'outlook', 'own', 'part', 'pay', 'place', 'plan', 'play', 'point', 'power', 'question', 'quick',
    'right', 'round', 'same', 'say', 'see', 'self', 'send', 'sense', 'share', 'short', 'show', 'side',
    'small', 'sound', 'speak', 'special', 'stand', 'start', 'state', 'step', 'stop', 'story', 'strong',
    'sure', 'take', 'talk', 'tell', 'think', 'time', 'true', 'try', 'turn', 'use', 'used', 'view',
    'voice', 'wait', 'walk', 'want', 'warm', 'watch', 'wide', 'will', 'wish', 'wonder', 'word', 'work',
    'world', 'write', 'wrong', 'young',
}

# ---------------------------------------------------------------- Layer 1: GOLD《英语说文解字》精讲数据
# 元组：(word, root_id, parts_spec, idea, logic, note, cmp_list, r2)
# cmp_list: [(other_word, diff_note), ...]
GOLD = [
    # ==== 第1组：WPME Ch.3 性格类型 (Sessions 1-3) ====
    ('ego', 'ego', 'ego:我', '人对「自我」的意识与自尊心', '拉丁语第一人称代词「我」直接借入英语', 'WPME 第1节核心词根：一切自私、自大词都从 ego 长出来', [('egoist', '利己者'), ('egotist', '自大狂')], None),
    ('egoist', 'ego', 'ego:我 + -ist:人', '凡事先问「对我有什么好处」的利己主义者', '只围绕我(ego)利益转的人(-ist) → 利己主义者', '决定人生选择时，永远把自己放在第一位', [('egotist', '多了一个 t(talk)，开口闭口吹嘘自己'), ('altruist', '反义词：把别人放在第一位')], None),
    ('egotist', 'ego', 'ego:我 + t:talk助记 + -ist:人', '满嘴只谈自己、自吹自擂的自大狂', '围绕我(ego)说个不停(t=talk)的人(-ist) → 自大者', '记住中间多的 t 代表 talk：小提琴只有一根弦，永远在拉「我多厉害」', [('egoist', '心里利己，不一定天天嘴上吹嘘'), ('egocentric', '更极端：觉得自己是宇宙中心')], None),
    ('egocentric', 'ego', 'ego:我 + centr:中心 + -ic:形容词', '把自己当成全宇宙中心的自我中心者', '以自我(ego)为中心(centr) → 自我中心的', '比 egoist 更进一步：世界必须围着我转', [('egoist', '凡事利己'), ('egomaniac', '执念到了病态地步')], None),
    ('egomaniac', 'ego', 'ego:我 + mani:狂热 + -ac:人', '对自身需求痴迷到病态地步的极端利己狂', '自我(ego)陷入狂热执念(mani) → 极端自大狂', 'egoist 令人反感，egocentric 难以忍受，egomaniac 则已接近病态危险', [('egocentric', '以自我为中心'), ('egoist', '利己者')], None),
    ('altruist', 'alter', 'altr:他人 + -ist:人', '关心他人福祉胜过自己利益的利他主义者', '心里装着别人(altr)的人(-ist) → 利他主义者', 'WPME 第1节：真正幸福的秘密在于关心他人过得好不好', [('egoist', '反义词：凡事先为自己打算'), ('altruistic', '形容词：利他的')], None),
    ('altruism', 'alter', 'altr:他人 + -ism:主义', '把他人幸福放在首位的人生哲学（利他主义）', '一切指向别人(altr)的主张(-ism) → 利他主义', '', [('altruist', '利他主义者'), ('egoism', '反义：利己主义')], None),
    ('altruistic', 'alter', 'altr:他人 + -istic:形容词', '无私替别人着想的、利他的', '为他人(altr)福祉着想的(-istic) → 利他的', '', [('altruist', '名词：利他主义者'), ('benevolent', '近义：仁慈善意的')], None),
    ('alter', 'alter', 'alter:另一个', '把原来的样子变成另一种（改变、修改）', '变成另一个(alter)状态 → 改变', 'alter 是词根直接作动词，指局部调整、改动', [('alternate', '两个之间轮流切换'), ('altercation', '观点各持「另一面」而大吵')], None),
    ('alternate', 'alter', 'alter:另一个 + -ate:动词/形容词', '两件事轮流上场，选一个跳过另一个（交替）', '这个换另一个(alter)反复进行 → 轮流、交替', '', [('alternative', '二选一的替代方案'), ('alter', '单纯的改变')], None),
    ('alternative', 'alter', 'alter:另一个 + -ative:名词/形容词', '可以拿来替换的另一条路（备选方案）', '除了眼前这个之外的另一个(alter)选择 → 替代方案', '', [('alternate', '轮流、交替的'), ('alteration', '改变的结果')], None),
    ('alteration', 'alter', 'alter:另一个 + -ation:名词', '修改衣服或计划后产生的具体变动', '变成另一个(alter)状态的过程(-ation) → 改动、变更', '', [('alter', '动词：修改'), ('altercation', '拼写很像但意思是「激烈争吵」')], None),
    ('altercation', 'alter', 'alter:另一个 + -ation:名词', '各执己见互不相让、火药味十足的争吵', '你我各持另一(alter)套看法，吵到脸红脖子粗 → 激烈争执', '比普通 quarrel/dispute 情绪更火爆', [('alteration', '只是「改动」，没有吵架的意思'), ('alter', '改变')], None),
    ('introvert', 'vert', 'intro-:向内 + vert:转', '心思和精力总是向内收、爱独处的内向者', '把精力向内(intro-)转(vert) → 内向的人', '并非讨厌人，而是人一多就耗电，独处才能回血', [('extrovert', '精力向外释放的外向者'), ('ambivert', '内向与外向兼备的中向者')], None),
    ('extrovert', 'vert', 'extro-:向外 + vert:转', '越是人多越来劲、能量向外释放的外向者', '把精力向外(extro-)转(vert) → 外向的人', '', [('introvert', '精力向内收的内向者'), ('ambivert', '两者兼半的普通大多数')], None),
    ('ambivert', 'vert', 'ambi-:两边 + vert:转', '既能热闹合群又需要独处的中间性格者', '有时向内、有时向外，两边(ambi-)都能转(vert) → 中向者', '绝大多数普通人都属于 ambivert', [('introvert', '内向'), ('extrovert', '外向')], None),
    ('ambidextrous', 'dexter', 'ambi-:两边 + dextr:右手 + -ous:形容词', '左右手像两只右手一样同样灵巧的', '两只手(ambi-)都是右手(dextr)般灵巧 → 双手灵巧的', '拼写注意：t 后面是 r，而 dexterous 中 t 后面是 e', [('dexterous', '手脚/头脑灵巧的'), ('sinister', '原意左手→邪恶不祥')], None),
    ('dexterous', 'dexter', 'dexter:右手 + -ous:形容词', '动作或脑子像右手一样灵活熟练的', '像右手(dexter)一样顺溜的(-ous) → 灵巧的', '', [('ambidextrous', '双手都灵巧'), ('adroit', '法语右手词根：侧重机智应对')], None),
    ('adroit', 'dexter', 'a-:朝向 + droit:右手', '头脑转得快、很会机敏化解尴尬局面的', '法语「右手」(droit)引申为脑力上的灵巧 → 机敏的', 'WPME 对比：adroit(右手/机敏) ↔ gauche(左手/社交笨拙)', [('dexterous', '侧重手脚或技艺灵巧'), ('sinister', '拉丁语左手→险恶')], None),
    ('sinister', 'dexter', 'sinister:左手', '阴险的、不祥的、暗藏恶意的', '拉丁语原指「左手」，古人对左撇子的偏见使它演变成「邪恶不祥」', 'WPME 经典词源故事：左=偏门可疑，右(dexter)=灵巧正直', [('dexterous', '源自右手→灵巧'), ('adroit', '源自法语右手→机敏')], None),
    ('anthropology', 'anthrop', 'anthrop:人类 + -ology:学科', '研究人类起源、文化与发展的「人类学」', '研究人类(anthrop)的学问(-ology) → 人类学', '', [('philanthropy', '爱人类→慈善'), ('misanthrope', '恨人类→厌世者')], None),
    ('anthropologist', 'anthrop', 'anthrop:人类 + -olog:学科 + -ist:人', '专门研究人类演化与社会文化的「人类学家」', '钻研人类(anthrop)学问(-olog)的学者(-ist)', '', [('anthropology', '学科：人类学'), ('psychologist', '心理学家')], None),
    ('philanthropy', 'phil', 'phil:爱 + anthrop:人类 + -y:名词', '出钱出力去爱并帮助全人类的「慈善事业」', '爱(phil)人类(anthrop)之举(-y) → 慈善、博爱', '', [('misanthrope', '反义：恨人类的人'), ('philosophy', '爱智慧→哲学')], None),
    ('philanthropist', 'phil', 'phil:爱 + anthrop:人类 + -ist:人', '热心捐助公益、帮扶弱势群体的慈善家', '践行爱(phil)人类(anthrop)的人(-ist) → 慈善家', '', [('philanthropy', '慈善事业'), ('misanthrope', '厌世者')], None),
    ('misanthrope', 'miso', 'miso:恨 + anthrop:人类', '愤世嫉俗、看谁都不顺眼的「厌世者」', '恨(miso)人类(anthrop)的人 → 厌世者', '认为「大多数人都愚蠢卑鄙，甚至全部都是」', [('philanthropist', '反义：热爱并帮助人类的人'), ('misogynist', '恨女性的人')], None),
    ('misogynist', 'miso', 'miso:恨 + gyn:女性 + -ist:人', '对所有女性抱有敌意和防备的「厌女者」', '恨(miso)女性(gyn)的人(-ist) → 厌女者', '', [('gynecology', '同一词根 gyn：妇科'), ('misanthrope', '恨全人类')], None),
    ('monogamy', 'gam', 'mono-:单一 + gam:婚姻 + -y:名词', '一夫一妻制（只维持一段婚姻）', '单一(mono-)婚姻(gam)制度(-y) → 一夫一妻制', '', [('bigamy', '重婚罪(bi=二)'), ('polygamy', '一夫多妻/多偶制(poly=多)')], None),
    ('bigamy', 'gam', 'bi-:二 + gam:婚姻 + -y:名词', '没离婚又再婚的「重婚罪」', '同时有两段(bi-)婚姻(gam) → 重婚', '', [('monogamy', '一夫一妻制'), ('polygamy', '多配偶制')], None),
    ('polygamy', 'gam', 'poly-:多 + gam:婚姻 + -y:名词', '一人同时拥有多名配偶的「多偶制」', '多(poly-)段婚姻(gam)并存 → 多配偶制', '', [('monogamy', '一夫一妻'), ('bigamy', '重婚')], None),

    # ==== 第2组：WPME Ch.4-6 身心、医生与科学 (Sessions 4-13) ====
    ('psychology', 'psych', 'psych:心灵 + -ology:学科', '研究人类心理活动与行为规律的「心理学」', '研究心灵(psych)的学问(-ology) → 心理学', '', [('psychiatry', '精神医学(治疗心理疾病)'), ('psychosomatic', '心理引发身体不适的')], None),
    ('psychologist', 'psych', 'psych:心灵 + -olog:学科 + -ist:人', '专门研究心理规律或做心理疏导的心理学家', '专攻心灵(psych)学问(-olog)的人(-ist)', '', [('psychiatrist', '有处方权的精神科医生'), ('psychology', '心理学')], None),
    ('psychiatry', 'iatr', 'psych:心灵 + iatr:医治 + -y:名词', '用医学手段诊治精神与情绪疾病的「精神病学」', '医治(iatr)心灵(psych)的医学 → 精神科', 'iatr=医治；注意区别 psychology(心理学) 与 psychiatry(精神医学)', [('psychology', '研究心理规律，不一定是医生'), ('pediatric', '同一词根 iatr：治儿童→儿科')], None),
    ('psychiatrist', 'iatr', 'psych:心灵 + iatr:医治 + -ist:人', '能开药诊治心理与精神障碍的精神科医生', '医治(iatr)心灵(psych)的医生(-ist)', '', [('psychologist', '心理学家/咨询师，通常不开药'), ('psychiatry', '精神医学')], None),
    ('psychosomatic', 'soma', 'psych:心灵 + somat:身体 + -ic:形容词', '由心理焦虑直接引发躯体症状的（心身的）', '心灵(psych)牵动身体(somat) → 心身相关的', '例如紧张就胃痛、焦虑就失眠，就是心身反应', [('psychology', '心理学'), ('chronic', '长期慢性的')], None),
    ('pediatric', 'ped', 'ped:儿童 + iatr:医治 + -ic:形容词', '专门给儿童看病的（儿科的）', '医治(iatr)儿童(ped)的 → 儿科的', '', [('pedagogue', '同一词根 ped：带小孩→教师'), ('geriatric', '反方向：治老年→老年科')], None),
    ('pedagogue', 'ped', 'ped:儿童 + agogue:引导', '墨守成规、爱居高临下说教的教师', '古希腊专门接送并管教(agogue)儿童(ped)的人 → 教条教师', '', [('pedagogy', '教育学/教学法'), ('pediatric', '儿科')], None),
    ('pedagogy', 'ped', 'ped:儿童 + agog:引导 + -y:名词', '研究怎么教学与育人的「教育学、教学法」', '引导(agog)孩子(ped)学习的方法 → 教育学', '', [('pedagogue', '爱说教的老师'), ('pediatric', '儿科的')], None),
    ('dermatology', 'derm', 'dermat:皮肤 + -ology:学科', '专门诊治皮肤问题的「皮肤病学、皮肤科」', '研究皮肤(dermat)的医学(-ology) → 皮肤科', '', [('orthopedic', '骨科'), ('cardiology', '心脏科')], None),
    ('ophthalmology', 'ophthalm', 'ophthalm:眼 + -ology:学科', '专门诊断与治疗眼疾的「眼科医学」', '研究眼(ophthalm)病的医学(-ology) → 眼科', '', [('optometrist', '测视力配镜的验光师'), ('oculist', '眼科医生旧称')], None),
    ('optometrist', 'ophthalm', 'opt:眼 + metr:测量 + -ist:人', '只负责测量视力、验光配镜的「验光师」', '测量(metr)视力(opt)的人(-ist) → 验光师', '不负责开刀治眼病，治眼病看 ophthalmologist', [('ophthalmology', '眼科医学'), ('thermometer', '同一词根 metr：测量温度')], None),
    ('oculist', 'ophthalm', 'ocul:眼 + -ist:人', '专治眼睛疾病的「眼科医生」', '治眼(ocul)的人(-ist) → 眼科医生', 'ocul 同样见于 binocular（双筒望远镜，两个眼看）', [('optometrist', '验光师'), ('ophthalmology', '眼科')], None),
    ('orthopedic', 'orth', 'orth:正 + ped:儿童 + -ic:形容词', '治疗骨骼、关节畸形与损伤的「骨科的、矫形的」', '最初指把儿童(ped)长歪的骨头矫正(orth)直 → 骨科', '', [('orthodontist', '矫正牙齿→正畸医生'), ('orthodox', '想法「正统」的')], None),
    ('orthodontist', 'odont', 'orth:正 + odont:牙 + -ist:人', '帮你把歪牙排整齐的「牙齿正畸医生」', '把牙(odont)摆正(orth)的人(-ist) → 正畸医生', '', [('orthopedic', '矫正骨骼→骨科'), ('orthodox', '正统的')], None),
    ('orthodox', 'orth', 'orth:正 + dox:观点', '符合传统主流规则的（正统的、传统的）', '观点(dox)端正(orth)不偏离常规 → 正统的', '', [('orthopedic', '骨科矫正'), ('orthodontist', '牙齿正畸')], None),
    ('cardiology', 'card', 'cardi:心 + -ology:学科', '研究和治疗心脏疾病的「心脏病学、心内科」', '研究心脏(cardi)的医学(-ology) → 心脏科', '', [('neurology', '神经科'), ('dermatology', '皮肤科')], None),
    ('neurology', 'neur', 'neur:神经 + -ology:学科', '专门诊治大脑与神经系统疾病的「神经病学」', '研究神经(neur)的学科(-ology) → 神经科', '', [('cardiology', '心脏科'), ('psychology', '心理学')], None),
    ('osteopath', 'osteo', 'osteo:骨 + path:疾病', '通过推拿正骨缓解身体病痛的「整骨疗法医生」', '治骨骼(osteo)病痛(path)的人 → 整骨师', '', [('pathology', '病理学'), ('orthopedic', '骨科')], None),
    ('podiatrist', 'pod', 'pod:脚 + iatr:医治 + -ist:人', '专门医治脚部伤病的「足病医生」', '医治(iatr)脚(pod)的人(-ist) → 足病医生', '', [('pediatric', '儿科：注意 ped 在这里是儿童，pod 才是脚')], None),
    ('geriatric', 'ger', 'ger:老年 + iatr:医治 + -ic:形容词', '专门照护和治疗老年人疾病的（老年医学的）', '医治(iatr)老年人(ger)的 → 老年病科的', '', [('pediatric', '反义对照：儿科的')], None),
    ('biology', 'bio', 'bio:生命 + -ology:学科', '研究一切生命现象与生物规律的「生物学」', '研究生命(bio)的学问(-ology) → 生物学', '', [('biography', '写一个人的一生→传记'), ('ecology', '生态学')], None),
    ('biography', 'graph', 'bio:生命 + graph:写 + -y:名词', '由别人执笔记录某人一生经历的「传记」', '把一生(bio)写(graph)下来(-y) → 传记', '', [('autobiography', '自己写自己的一生→自传'), ('graphology', '笔迹学')], None),
    ('autobiography', 'auto', 'auto-:自己 + bio:生命 + graph:写 + -y:名词', '作者亲手写自己人生故事的「自传」', '自己(auto-)写(graph)自己的一生(bio) → 自传', '', [('biography', '他人写的传记'), ('autonomy', '自己定规则→自治')], None),
    ('graphology', 'graph', 'graph:写 + -ology:学科', '通过分析笔迹推断性格特征的「笔迹学」', '研究书写笔迹(graph)的学问(-ology) → 笔迹学', '', [('biography', '传记'), ('geography', '描写大地→地理')], None),
    ('geography', 'geo', 'geo:土地 + graph:写 + -y:名词', '描绘山川地形、气候与人文分布的「地理学」', '描绘(graph)大地(geo)样貌 → 地理学', '', [('geology', '研究岩石地层→地质学'), ('geometry', '测量土地→几何学')], None),
    ('geology', 'geo', 'geo:土地 + -ology:学科', '探究地球内部构造、岩石与矿藏的「地质学」', '研究土地地球(geo)的学科(-ology) → 地质学', '', [('geography', '地理(侧重表面分布)'), ('ecology', '生态学')], None),
    ('geometry', 'geo', 'geo:土地 + metr:测量 + -y:名词', '最早用于丈量尼罗河土地的「几何学」', '丈量(metr)土地(geo)的方法 → 几何学', '古埃及洪水过后要重新测量土地，由此发展出几何学', [('geography', '地理学'), ('thermometer', '同一词根 metr：测量')], None),
    ('astronomy', 'astr', 'astro:星 + nom:法则 + -y:名词', '观测星辰运行规律的严谨科学「天文学」', '探寻星辰(astro)运行法则(nom) → 天文学', '', [('astrology', '占星术(看星象算命，区别于科学)'), ('disaster', '星位不正→灾难')], None),
    ('astrology', 'astr', 'astro:星 + -ology:学说', '用星象排列预测人生命运的「占星术」', '解读星象(astro)的学说(-ology) → 占星术', '', [('astronomy', '严谨科学：天文学')], None),
    ('disaster', 'astr', 'dis-:坏 + aster:星', '如同星象逆行般的突发「灾难、祸患」', '古人认为星辰(aster)位置不对(dis-)就会降下灾祸 → 灾难', '记住 aster 是星，disaster 原意就是「厄星高照」', [('astronomy', '天文学'), ('astrology', '占星术')], None),
    ('botany', 'bio', 'botan:植物 + -y:名词', '研究花草树木分类与生长的「植物学」', '源自希腊语草木(botane) → 植物学', '', [('zoology', '动物学'), ('ecology', '生态学')], None),
    ('zoology', 'zoo', 'zoo:动物 + -ology:学科', '研究各类动物习性与结构的「动物学」', '研究动物(zoo)的学科(-ology) → 动物学', '', [('botany', '植物学'), ('biology', '生物学')], None),
    ('ecology', 'log', 'eco-:家园/环境 + -logy:学科', '研究生物与其生存环境相互关系的「生态学」', '研究自然家园(eco-)规律(logy)的学问 → 生态学', 'eco- 来自希腊语 oikos(家园/房子)，economy 也是治理家园(管账)', [('biology', '生物学'), ('geology', '地质学')], None),
    ('sociology', 'soci', 'socio:社会 + -ology:学科', '研究人类群体生活与社会结构的「社会学」', '研究社会群体(socio)的学问(-ology) → 社会学', '', [('social', '社会的'), ('associate', '结交/联系')], None),
    ('technology', 'techn', 'techn:技艺 + -ology:学科', '把科学知识落地为实用工具的「技术、工艺」', '系统研究实用技艺(techn)的学问(-ology) → 技术', '', [('technique', '具体技巧/手法')], None),
    ('chronic', 'chron', 'chron:时间 + -ic:形容词', '拖了很久好不了的（慢性的、长期缠身的）', '时间(chron)持续很久的(-ic) → 慢性的', '如 chronic cough(慢性咳嗽)；反义是 acute(急性的)', [('chronology', '按时间排的年表'), ('synchronize', '在同一时间发生→同步')], None),
    ('chronology', 'chron', 'chron:时间 + -ology:学科', '把历史事件按时间先后排成的「年代顺序、年表」', '把时间(chron)理出逻辑(logy) → 年代学、年表', '', [('chronic', '慢性的'), ('anachronism', '把东西放错年代→时代错置')], None),
    ('synchronize', 'chron', 'syn-:一起 + chron:时间 + -ize:使…', '让多台设备或步骤在同一时刻对齐（同步）', '使时间(chron)走到一起(syn-) → 同步', '', [('chronic', '拖很久的→慢性的'), ('symphony', '同源前缀 sym-：声音走到一起→交响乐')], None),
    ('anachronism', 'chron', 'ana-:向后/错位 + chron:时间 + -ism:现象', '把现代物品放进古装片里的「时代错置」', '时间(chron)错乱倒置(ana-) → 时代错误', '', [('chronology', '正确的时间顺序')], None),
    ('telescope', 'scope', 'tele-:远 + scope:看', '把远处的星星拉近看清的「望远镜」', '从远(tele-)处看(scope) → 望远镜', '', [('microscope', '看极小东西→显微镜'), ('telepathy', '远距离感通→心灵感应')], None),
    ('microscope', 'scope', 'micro-:小 + scope:看', '把微小细胞放大的「显微镜」', '看(scope)极小(micro-)物体 → 显微镜', '', [('telescope', '看远处→望远镜')], None),
    ('thermometer', 'therm', 'therm:热 + meter:测量', '用来测量冷热温度的「温度计」', '测量(meter)热量(therm)的工具 → 温度计', '', [('geometry', '测量土地→几何'), ('optometrist', '测量视力→验光师')], None),
    ('autonomy', 'auto', 'auto-:自己 + nom:法则 + -y:名词', '自己管自己、不用别人发号施令的「自治、自主权」', '自己(auto-)给自己立法则(nom) → 自治、自主', '', [('autobiography', '自己写传记→自传'), ('astronomy', '星辰法则→天文学')], None),
    ('symphony', 'phon', 'sym-:一起 + phon:声音 + -y:名词', '多种乐器同时奏出和谐之音的「交响乐」', '声音(phon)一起(sym-)响起 → 交响乐', '', [('synchronize', '时间走到一起→同步'), ('euphony', '好听的声音→悦耳')], None),

    # ==== 第3组：WPME 同情与褒贬品格 (Sessions 14-17, 28-37) ====
    ('sympathy', 'path', 'sym-:一起 + path:感情 + -y:名词', '替对方的遭遇难过，表达慰问的「同情」', '和别人一起(sym-)感受伤痛(path) → 同情', '站在自己角度替对方难受是 sympathy；钻进对方鞋子感受则是 empathy', [('empathy', '钻进对方心里的共情'), ('apathy', '毫无感受的冷漠')], None),
    ('empathy', 'path', 'em-:进入 + path:感情 + -y:名词', '真正钻进对方处境、感同身受的「共情、同理心」', '走进去(em-)体会别人的感情(path) → 共情', '', [('sympathy', '同情(站在旁观视角)'), ('apathy', '冷漠(没有感情)')], None),
    ('apathy', 'path', 'a-:无 + path:感情 + -y:名词', '对什么事都提不起兴趣、麻木冷漠的状态', '毫无(a-)情绪波动(path) → 冷漠、无动于衷', '', [('sympathy', '同情'), ('antipathy', '强烈的反感')], None),
    ('antipathy', 'path', 'anti-:反对 + path:感情 + -y:名词', '打心眼里排斥和反感的「厌恶、憎恶」', '心里泛起对抗(anti-)的情感(path) → 反感', '', [('sympathy', '同情'), ('apathy', '冷漠')], None),
    ('telepathy', 'tele', 'tele-:远 + path:感情 + -y:名词', '隔着老远不用开口就能互相感应的「心灵感应」', '远距离(tele-)传递感受(path) → 心灵感应', '', [('telescope', '远看→望远镜'), ('empathy', '共情')], None),
    ('pathology', 'path', 'path:疾病 + -ology:学科', '研究疾病成因与病变机理的「病理学」', '研究病痛(path)原因的学科(-ology) → 病理学', 'path 既有「情感」又有「病痛受苦」之意', [('sympathy', '同感/同情'), ('osteopath', '整骨师')], None),
    ('notorious', 'not', 'not:知道 + -orious:形容词', '坏事传千里、人尽皆知的（臭名昭著的）', '人人皆知(not)但专指恶名的 → 臭名昭著的', '注意：英文里 notorious 几乎只带贬义，「大名鼎鼎」不能用它', [('famous', '褒贬中性或褒义：著名的'), ('notoriety', '名词：恶名')], None),
    ('notoriety', 'not', 'not:知道 + -oriety:名词', '因为丑闻或坏名声而出名的「恶名、臭名」', '人人皆知(not)的坏名声 → 恶名昭著', '', [('notorious', '形容词：臭名昭著的')], None),
    ('congenial', 'gen', 'con-:共同 + gen:天性 + -ial:形容词', '脾气性格特别合得来、环境让人舒服惬意的', '天性(gen)相投合(con-)的 → 投缘的、适宜的', '', [('indigenous', '生于本地的→本土的'), ('ingenious', '天生聪慧→巧妙的')], None),
    ('indigenous', 'gen', 'indi-:在内 + gen:出生 + -ous:形容词', '自古就在本地出生繁衍的（本土的、土生土长的）', '生在(gen)当地里面(indi-)的 → 本土的、原产的', '', [('ingenious', '心灵手巧的'), ('ingenuous', '天真无邪的')], None),
    ('ingenious', 'gen', 'in-:向内 + gen:天赋 + -ious:形容词', '构思极为巧妙、充满天才创意的', '内在(in-)极具天赋(gen)的 → 巧妙的、有独创性的', '常考易混：ingenious(巧思妙想) vs ingenuous(天真坦率)', [('ingenuous', '少了一个 i：天真直率的'), ('indigenous', '本土的')], None),
    ('ingenuous', 'gen', 'in-:向内 + gen:天生 + -uous:形容词', '保持着天真本性、毫无心机城府的（天真的）', '保留天生(gen)纯朴本色的 → 天真直率的', '', [('ingenious', '多了一个 i：精巧有创意的')], None),
    ('gregarious', 'greg', 'greg:群体 + -arious:形容词', '特别爱扎堆热闹、天生合群爱社交的', '天性喜欢待在群体(greg)里的 → 爱交际的', '', [('egregious', '离群索居式的突出→极坏、出格的'), ('congregate', '聚集')], None),
    ('egregious', 'greg', 'e-:出 + greg:群体 + -ious:形容词', '糟糕到远远超出人群底线的（极端的、骇人听闻的）', '坏得直接突出(e-)群体(greg)底线 → 极恶劣的、过分的', '原来指「出类拔萃」，现代英语几乎专指「坏得离谱」', [('gregarious', '合群爱社交的'), ('segregate', '把群体分开→隔离')], None),
    ('congregate', 'greg', 'con-:共同 + greg:群体 + -ate:动词', '人群或鸟兽向同一处「聚集、集合」', '把大家收到同一群体(greg)里(con-) → 聚集', '', [('segregate', '把人分开隔离'), ('gregarious', '合群的')], None),
    ('segregate', 'greg', 'se-:分开 + greg:群体 + -ate:动词', '强行把某类人从大群体里「隔离、分开」', '从群体(greg)里划开(se-) → 隔离', '', [('congregate', '反义：聚集在一起')], None),
    ('benevolent', 'bene', 'bene-:好 + vol:意愿 + -ent:形容词', '心地善良、乐意施恩助人的（仁慈的）', '怀着好(bene-)意愿(vol)对待他人的 → 仁慈的', '', [('malevolent', '坏意愿→恶毒的'), ('beneficial', '做好事→有益的')], None),
    ('malevolent', 'mal', 'male-:坏 + vol:意愿 + -ent:形容词', '盼着别人倒霉、心怀恶意的（恶毒的）', '怀着坏(male-)意愿(vol)的 → 恶毒的', '', [('benevolent', '仁慈好意的'), ('malicious', '怀恶意的')], None),
    ('beneficial', 'bene', 'bene-:好 + fic:做 + -ial:形容词', '能带来好处、对健康或事情「有益的」', '做出(fic)好(bene-)结果的 → 有益的', '', [('benevolent', '形容人：仁慈的'), ('malicious', '恶意的')], None),
    ('malicious', 'mal', 'mal:坏 + -icious:形容词', '故意想伤害别人、充满恶意的', '心怀坏(mal)念头的 → 恶意的', '', [('malevolent', '恶毒的'), ('benevolent', '仁慈的')], None),
    ('malign', 'mal', 'mal:坏 + -ign:产生', '在背后说坏话中伤别人（诽谤）；或（肿瘤）恶性的', '说出坏(mal)话伤人 → 诽谤；邪恶的', '', [('benign', '反义：良性的、和善的'), ('malevolent', '恶意的')], None),
    ('benign', 'bene', 'ben:好 + -ign:产生', '（肿瘤）良性的；（人或气候）温和无害的', '产生好(ben)结果、不伤人的 → 良性的、温和的', '', [('malign', '反义：恶性的、诽谤')], None),
    ('magnanimous', 'magn', 'magn:大 + anim:精神 + -ous:形容词', '心胸宽阔到能原谅对手的（宽宏大量的）', '精神格局(anim)极大(magn)的 → 宽宏大量的', '', [('unanimous', '大家心意合一→一致的'), ('animosity', '心头敌意')], None),
    ('unanimous', 'anim', 'un-:一 + anim:精神 + -ous:形容词', '所有人想法完全一致、全票通过的', '众人只用一个(un-)心思(anim) → 一致的', '', [('magnanimous', '宽宏大量的'), ('equanimity', '心平气和')], None),
    ('equanimity', 'anim', 'equ:平 + anim:精神 + -ity:名词', '遭遇变故时依然保持心态平稳的「沉着、镇定」', '精神情绪(anim)保持水平(equ) → 沉着冷静', '', [('unanimous', '一致的'), ('equivalent', '价值相等→等价的')], None),
    ('animosity', 'anim', 'anim:精神 + -osity:名词', '长期积压在心头的强烈「敌意、怨恨」', '心气(anim)变得猛烈冲动 → 仇恨、敌意', '', [('equanimity', '心平气和')], None),
    ('credible', 'cred', 'cred:相信 + -ible:可…的', '有证据支撑、让人信服的（可信的）', '可以(ible)去相信(cred)的 → 可信的', 'WPME 重点辨析：credible(事情可信) ≠ credulous(人容易轻信)', [('credulous', '轻信的，耳根子软'), ('incredible', '难以置信的')], None),
    ('credulous', 'cred', 'cred:相信 + -ulous:倾向…的', '别人说什么都信、毫无防备心的（轻信的）', '太倾向于相信(cred)别人的 → 轻信的', '', [('credible', '事情可信'), ('incredulous', '人表示怀疑的')], None),
    ('incredible', 'cred', 'in-:不 + cred:相信 + -ible:可…的', '超出想象、好到或惊人到让人不敢相信的', '让人难以(in-)相信(cred)的 → 难以置信的', '', [('incredulous', '指人「充满怀疑的」'), ('credible', '可信的')], None),
    ('incredulous', 'cred', 'in-:不 + cred:相信 + -ulous:形容词', '皱着眉头不愿轻信的（怀疑的、不信的）', '对眼前的话不(in-)轻信(cred)的 → 怀疑的', '', [('incredible', '事情难以置信'), ('credulous', '轻信的')], None),
    ('credential', 'cred', 'cred:相信 + -ential:名词', '用来证明你身份或资历可信的「证书、资历凭证」', '让人相信(cred)你能力的凭证 → 资历、证书', '', [('credible', '可信的')], None),
    ('confide', 'fid', 'con-:完全 + fid:信任', '因为信得过对方而把心里话「倾诉、托付」出去', '完全(con-)信任(fid)对方而吐露秘密 → 倾诉、信赖', '', [('confident', '自信的'), ('diffident', '缺乏自信、怯懦的')], None),
    ('confident', 'fid', 'con-:加强 + fid:信任 + -ent:形容词', '相信自己能办成的（自信的、有把握的）', '对自己充满信任(fid)的 → 自信的', '', [('confidential', '托付心腹→机密的'), ('diffident', '怯懦胆怯的')], None),
    ('confidential', 'fid', 'con-:加强 + fid:信任 + -ential:形容词', '只敢交给信得过的人看的（机密的、秘密的）', '高度信任(fid)下才能托付的 → 机密的', '', [('confident', '自信的'), ('confide', '吐露心声')], None),
    ('fidelity', 'fid', 'fid:信任 + -elity:名词', '对伴侣、朋友或承诺始终如一的「忠诚；高保真度」', '守住信任(fid)底线的品质 → 忠诚、保真度', '', [('confide', '信任托付'), ('diffident', '不自信')], None),
    ('diffident', 'fid', 'dif-:缺乏/分开 + fid:信任 + -ent:形容词', '因为不相信自己而畏手畏脚的（怯懦的、不自信的）', '缺少(dif-)自我信任(fid)的 → 胆怯、内向羞怯的', '', [('confident', '反义：自信的')], None),
    ('omnipotent', 'omni', 'omni-:全部 + pot:能力 + -ent:形容词', '什么事都能做到、权力不受限制的（全能的）', '拥有全部(omni-)力量(pot)的 → 全能的', '', [('omniscient', '无所不知→全知的'), ('potential', '潜在能力')], None),
    ('omniscient', 'omni', 'omni-:全部 + sci:知道 + -ent:形容词', '仿佛开了上帝视角、什么都知道的（全知的）', '全部(omni-)都知道(sci)的 → 全知的', '', [('omnipotent', '全能的'), ('conscious', '有意识的')], None),
    ('ubiquitous', 'omni', 'ubiqu:处处 + -itous:形容词', '像空气或智能手机一样「无处不在的」', '拉丁语 ubique(处处、无所不在) → 随处可见的', '雅思高频高分形容词：比 everywhere 更地道书面', [('omnipotent', '全能的')], None),
    ('ephemeral', 'chron', 'epi-:在…上 + hemer:一天 + -al:形容词', '像朝露或昙花那样「转瞬即逝的、短暂的」', '只活一天(hemer)的(-al) → 短暂的、朝生暮死的', '希腊语 hemera 意为「一天」，只够存在一天的事物', [('chronic', '反义对照：拖很久的慢性的')], None),
    ('urban', 'urb', 'urb:城市 + -an:形容词', '大城市里的、都市的', '属于城市(urb)的(-an) → 城市的', '', [('suburban', '城脚下→郊区的'), ('urbane', '多一个 e：举止如都市绅士般文雅')], None),
    ('suburban', 'urb', 'sub-:在…下/边缘 + urb:城市 + -an:形容词', '紧挨着主城区边缘的「郊区的、市郊的」', '位于城市(urb)外围边缘(sub-) → 郊区的', '', [('urban', '市区的'), ('urbane', '文雅有礼的')], None),
    ('urbane', 'urb', 'urb:城市 + -ane:形容词', '见多识广、谈吐举止优雅得体的（文雅的）', '有大都市(urb)教养风度的 → 温文尔雅的', '记住末尾多了个 e，气质就从「城市地理」变成了「社交风度」', [('urban', '地理概念：城市的')], None),

    # ==== 第4组：WPME Ch.9-10 行为动作与言语表达 (Sessions 19-27) ====
    ('disparage', 'par_eq', 'dis-:不 + par:平等 + -age:动词', '把别人看低一等、出言「贬低、轻视」', '不(dis-)把人当平等(par)看 → 贬低、小看', '', [('compare', '放在一起看是否对等→比较')], None),
    ('equivocate', 'voc', 'equi-:相等 + voc:声音 + -ate:动词', '故意两头说话含糊其辞、想逃避表态（支吾搪塞）', '用相等(equi-)分量的声音(voc)两边说 → 模棱两可地说', '', [('ambiguous', '表达本身有多重解读'), ('equivocal', '形容词：含糊其辞的')], None),
    ('equivocal', 'voc', 'equi-:相等 + voc:声音 + -al:形容词', '故意留余地、听不出真正立场的（模棱两可的）', '两种意思听起来相等(equi-)一样重 → 含糊的', '', [('ambiguous', '意思本身有歧义')], None),
    ('ambiguous', 'ag', 'ambi-:两边 + ag:推动 + -ous:形容词', '一句话能往两头理解、界限不清的（有歧义的）', '意思往两边(ambi-)推(ag)都能通 → 模棱两可的', '', [('equivocal', '往往是故意说得含糊其辞')], None),
    ('proscribe', 'scrib', 'pro-:公开 + scrib:写 + -e:动词尾', '由官方公开下令「明令禁止、取缔」', '古罗马把要惩罚的名字公开(pro-)写(scrib)出来张贴 → 明令禁止', 'WPME 经典易混：proscribe(明令禁止) vs prescribe(开药方/规定)', [('prescribe', '提前写好让你照做→开处方、规定')], None),
    ('prescribe', 'scrib', 'pre-:在前 + scrib:写', '医生先写好单子让你照做（开处方；规定）', '提前(pre-)写(scrib)好规则或药单 → 开处方、规定', '', [('proscribe', '公开写出来禁止→取缔')], None),
    ('subscribe', 'scrib', 'sub-:在下面 + scrib:写', '在文件末尾签上名字（订阅、赞成、签署）', '在底部(sub-)写(scrib)下名字 → 签署、订阅', '', [('describe', '描述'), ('inscribe', '铭刻')], None),
    ('describe', 'scrib', 'de-:向下 + scrib:写', '用文字把事物的样子从头写出来（描述、描绘）', '落笔向下(de-)写(scrib)出细节 → 描述', '', [('prescribe', '开处方/规定'), ('transcribe', '抄录/转录')], None),
    ('inscribe', 'scrib', 'in-:在上面 + scrib:写', '把字一笔一划「刻写、题词」在碑石或扉页上', '写(scrib)进(in-)物体表面里 → 题写、铭刻', '', [('describe', '描述')], None),
    ('transcribe', 'scrib', 'trans-:转移 + scrib:写', '把录音或另一种文字「抄录、转录」下来', '把话转移(trans-)写(scrib)到纸上 → 转录、抄写', '', [('manuscript', '手写稿')], None),
    ('manuscript', 'scrib', 'manu-:手 + script:写', '印刷前作者一字一句手写出来的「手稿、原稿」', '用手(manu-)写(script)出来的稿件 → 手稿', '', [('manufacture', '同源 manu：手工制造→制造')], None),
    ('obviate', 'vi', 'ob-:挡在路上 + vi:路 + -ate:动词', '提前把路上的隐患扫清、省去麻烦（排除、消除）', '从路(vi)前面挡开(ob-)障碍 → 提前排除隐患', '', [('obvious', '摆在路中间一眼看见→明显的'), ('deviate', '偏离正路')], None),
    ('obvious', 'vi', 'ob-:在路上 + vi:路 + -ous:形容词', '像大石头摆在大马路正中一样「显而易见的」', '就在大路(vi)当面(ob-)摆着 → 明显的', '', [('obviate', '提前扫除障碍'), ('trivial', '三条路碰头闲聊的→琐碎的')], None),
    ('deviate', 'vi', 'de-:离开 + vi:路 + -ate:动词', '开车拐出原本路线（偏离、背离）', '离开(de-)原来的大路(vi) → 偏离', '', [('previous', '走在前面的→先前的'), ('obvious', '明显的')], None),
    ('previous', 'vi', 'pre-:在前 + vi:路 + -ous:形容词', '在时间路上走在前头的（先前的、以前的）', '走在前面(pre-)路(vi)上的 → 先前的', '', [('deviate', '偏离路线')], None),
    ('trivial', 'vi', 'tri-:三 + vi:路 + -al:形容词', '像街头巷尾闲聊一样微不足道的（琐碎的）', '古罗马三条(tri-)大路(vi)交汇的街头所聊之事 → 琐碎小事', 'WPME 趣闻：三岔路口人来人往聊的都是鸡毛蒜皮，故叫 trivial', [('obvious', '同源 vi(路)：摆在路面上→明显的')], None),
    ('condone', 'don', 'con-:加强 + don:给予', '明知不对却选择睁一只眼闭一只眼（宽恕、纵容）', '把过错当成给予(don)免罪 → 宽恕、姑息', '', [('donate', '同源 don：给予/捐赠')], None),
    ('placate', 'plac', 'plac:平息 + -ate:动词', '低声下气或真诚道歉去安抚怒火（安抚、抚慰）', '让怒气平息(plac)下来 → 安抚、慰藉', '', [('placid', '风平浪静的'), ('implacable', '根本安抚不了的→难以平息的')], None),
    ('placid', 'plac', 'plac:平息 + -id:形容词', '像无风湖面或温和性格那样「平静的、温和的」', '保持平息(plac)状态的(-id) → 平静的', '', [('placate', '把发火的人安抚平静')], None),
    ('procrastinate', 'cras', 'pro-:向前 + crastin:明天 + -ate:动词', '今天的事永远推给明天再做（拖延、耽搁）', '往前面(pro-)的明天(crastin)推 → 拖延', '记住 cras 在拉丁语里就是「明天」', [], None),
    ('militant', 'milit', 'milit:兵 + -ant:形容词/名词', '态度强硬像随时准备上战场的（激进的、好斗的）', '像士兵(milit)一样战斗状态(-ant) → 激进的', '', [('military', '军事的')], None),
    ('tacit', 'tacit', 'tacit:沉默', '不用说出口、双方心里都明白的（默许的、心照不宣的）', '拉丁语「保持沉默」(tacit) → 不言而喻的、默许的', '', [('taciturn', '天生沉默寡言的')], None),
    ('taciturn', 'tacit', 'tacit:沉默 + -urn:形容词', '习惯性少说话、让人摸不清想法的（沉默寡言的）', '天生倾向沉默(tacit)的 → 沉默寡言的', '', [('tacit', '形容事情：心照不宣的'), ('loquacious', '反义：话多唠叨的')], None),
    ('eloquent', 'loqu', 'e-:向外 + loqu:说 + -ent:形容词', '说话清晰动人、极有感染力的（雄辩的、有口才的）', '流畅地向外(e-)说出(loqu)心里话 → 雄辩的', '', [('loquacious', '只是爱唠叨废话多'), ('colloquial', '日常口语的')], None),
    ('loquacious', 'loqu', 'loqu:说 + -acious:多…的', '话匣子一打开就停不下来的（多话的、爱唠叨的）', '特别能说(loqu)且话多(-acious) → 健谈唠叨的', '', [('eloquent', '有文采感染力的雄辩'), ('taciturn', '反义：沉默寡言的')], None),
    ('colloquial', 'loqu', 'col-:共同 + loqu:说 + -ial:形容词', '平时和朋友聊天用、不上正式论文的（口语的）', '大家一起(col-)日常交谈(loqu)的话 → 口语的', '', [('eloquent', '雄辩的')], None),
    ('verbose', 'verb', 'verb:词 + -ose:多…的', '本来两句话能讲完却写了半页的（冗长啰嗦的）', '堆满词语(verb)的(-ose) → 啰嗦冗余的', '', [('verbatim', '一字不差地→逐字地'), ('proverb', '浓缩智慧之词→谚语')], None),
    ('verbatim', 'verb', 'verb:词 + -atim:逐一', '一个字都不漏也不改地（逐字地、一字不差地）', '一个词(verb)接一个词地 → 逐字照录', '', [('verbose', '废话太多啰嗦')], None),
    ('proverb', 'verb', 'pro-:公开流传 + verb:词', '代代口耳相传的简短人生智慧（谚语、格言）', '在人群面前(pro-)流传的短词(verb) → 谚语', '', [('verbose', '冗长啰嗦')], None),
    ('predict', 'dict', 'pre-:在前 + dict:说', '事情还没发生就提前说出来（预言、预测）', '提前(pre-)把结果说(dict)出来 → 预测', '', [('verdict', '陪审团说的真话→裁决'), ('contradict', '反着说→反驳')], None),
    ('contradict', 'dict', 'contra-:相反 + dict:说', '对方说东你偏说西（反驳；与……相矛盾）', '说(dict)出完全相反(contra-)的话 → 反驳、矛盾', '', [('predict', '提前说→预言'), ('dictate', '发号施令说→命令/听写')], None),
    ('verdict', 'dict', 'ver:真实 + dict:说', '陪审团听完所有证词后说出的最终结论（裁决）', '说出真实(ver)的判断(dict) → 裁决、定论', '', [('verify', '核实是否真实'), ('predict', '预测')], None),
    ('dictate', 'dict', 'dict:说 + -ate:动词', '别人低头记、你站在上面发话（口述；支配命令）', '强势地说(dict)让别人照记照做 → 口述、命令', '', [('addict', '被交付出去→上瘾者'), ('indicate', '指出来→指示')], None),
    ('indicate', 'dict', 'in-:向 + dic:说 + -ate:动词', '伸手指明方向或发出信号（指示、表明）', '向(in-)某处点明说出(dic) → 指示、表明', '', [('dedicate', '郑重宣告归属→奉献')], None),
    ('addict', 'dict', 'ad-:朝向 + dict:说/判', '像被卖身给坏习惯一样脱不开身的（上瘾者；使沉迷）', '古罗马法官判(dict)欠债人归(ad-)债主支配 → 上瘾者', '', [('dedicate', '主动把精力献给事业→奉献')], None),
    ('dedicate', 'dict', 'de-:郑重 + dic:说 + -ate:动词', '郑重立誓把时间精力献给某件事（奉献、致力于）', '郑重地说(dic)出来献出 → 奉献、题献', '', [('addict', '被动失控地上瘾')], None),
    ('unpredictable', 'dict', 'un-:不 + pre-:在前 + dict:说 + -able:可…的', '完全摸不透下一步会怎样的（不可预测的）', '不能(un-)被提前(pre-)说出(dict)的 → 无法预测的', '', [('predict', '预测')], None),
    ('recognize', 'cogn', 're-:再 + cogn:知道 + -ize:动词', '看一眼就立刻知道「以前见过」（认出；承认）', '再次(re-)知道(cogn)眼前的东西 → 认出、公认', '', [('cognition', '认知能力'), ('diagnosis', '彻底看透→诊断')], None),
    ('cognition', 'cogn', 'cogn:知道 + -ition:名词', '大脑感知、思考和理解知识的「认知能力」', '去知道理解(cogn)的过程(-ition) → 认知', '', [('recognize', '认出'), ('agnostic', '认为神不可知')], None),
    ('diagnosis', 'cogn', 'dia-:彻底 + gnos:知道 + -is:名词', '医生查清病因后下的准确判断（诊断）', '穿透表象彻底(dia-)搞清楚(gnos)病情 → 诊断', '', [('agnostic', '不可知论者'), ('recognize', '认出')], None),
    ('agnostic', 'cogn', 'a-:不 + gnos:知道 + -tic:人/形容词', '认为神存在与否人类「无法知道」的（不可知论者）', '不(a-)相信能知道(gnos)终极真相 → 不可知论者', '不要和 atheist(无神论者) 混：atheist 断言没有神，agnostic 认为不知道', [('diagnosis', '医学诊断'), ('cognition', '认知')], None),

    # ==== 第5组：高频拉丁/希腊学术核心词根族（全面覆盖雅思/四级） ====
    ('perspective', 'spec', 'per-:穿透 + spect:看 + -ive:名词/形容词', '站在高处看穿全局的「视角、透视法」', '穿透表面一直看(spect)到底(per-) → 视角、观点', '', [('prospect', '往前看→前景'), ('retrospect', '往回看→回顾')], None),
    ('inspect', 'spec', 'in-:向内 + spect:看', '凑近往里仔细看一遍以防出错（检查、视察）', '向里面(in-)仔细看(spect) → 检查', '', [('suspect', '从底下斜眼看→怀疑'), ('respect', '回头再看→尊重')], None),
    ('respect', 'spec', 're-:再 + spect:看', '因为佩服而忍不住回头多看几眼的「尊重、敬重」', '一再(re-)回头看重(spect) → 尊重、方面', '', [('inspect', '检查'), ('aspect', '看出去的一侧→方面')], None),
    ('suspect', 'spec', 'su-:在底下 + spect:看', '感觉有点不对劲、暗中起疑（怀疑；嫌疑人）', '从底下(su-)偷偷往上打量(spect) → 怀疑', '', [('inspect', '正面仔细检查'), ('expect', '向外张望→期待')], None),
    ('prospect', 'spec', 'pro-:向前 + spect:看', '抬头往前看到的未来机会与希望（前景、展望）', '向前(pro-)看(spect)出去 → 前景、前景广阔的', '', [('retrospect', '向后看→回顾'), ('perspective', '看问题的视角')], None),
    ('retrospect', 'spec', 'retro-:向后 + spect:看', '停下来回头复盘过去发生的事（回顾、回想）', '向后(retro-)回看(spect) → 回顾', '', [('prospect', '向前看→前景')], None),
    ('aspect', 'spec', 'a-:朝向 + spect:看', '事物朝你这一面露出来的「方面、外观」', '朝(a-)某个角度看(spect)到的面 → 方面', '', [('perspective', '整体视角')], None),
    ('expect', 'spec', 'ex-:向外 + spect:看', '伸长脖子往门外张望盼着来的「期待、预料」', '向外(ex-)张望(spect)等着 → 期待、预期', '', [('prospect', '前景')], None),
    ('spectacle', 'spec', 'spect:看 + -acle:物', '壮观到吸引所有人目光的「奇观、景象；（复数）眼镜」', '专门供人看(spect)的盛大场面 → 奇观', '', [('specimen', '供人看的小样本→标本')], None),
    ('specimen', 'spec', 'spec:看 + -men:物', '挑出来当代表让人观察检验的「标本、样本」', '摆出来给看(spec)的代表物 → 标本、样品', '', [('spectacle', '壮观景象')], None),
    ('circumspect', 'spec', 'circum-:四周 + spect:看', '每走一步都先环顾四周的（慎重的、周全的）', '向四周(circum-)看(spect)清楚再动手 → 谨慎的', '', [('inspect', '往里检查'), ('circumstance', '站在四周→环境')], None),

    ('education', 'duc', 'e-:向外 + duc:引导 + -ation:名词', '把学生心里的潜能一点点引导出来（教育）', '把潜能向外(e-)引导(duc)出来 → 教育', '教育不是硬塞，而是引(duc)出(e-)人内在的能力', [('produce', '向前引出→生产'), ('introduce', '引进→介绍')], None),
    ('produce', 'duc', 'pro-:向前 + duc:引导', '把东西源源不断做出来摆到台前（生产、产生）', '向前(pro-)引(duc)出成果 → 生产、农产品', '', [('reduce', '往回拉→减少'), ('conduct', '带领→行为/传导')], None),
    ('reduce', 'duc', 're-:向后 + duc:引导', '把数量或尺寸往回缩一缩（减少、降低）', '往后(re-)引(duc)回来 → 减少', '', [('produce', '生产'), ('deduce', '向下推论')], None),
    ('introduce', 'duc', 'intro-:向内 + duc:引导', '把新人或新话题带进圈子里（介绍、引入）', '往里(intro-)引导(duc)进来 → 介绍、引进', '', [('introvert', '向内转→内向'), ('induce', '诱导')], None),
    ('induce', 'duc', 'in-:向内 + duc:引导', '想办法把某人或某种反应引出来（诱导、引起）', '往里面(in-)引导(duc) → 诱发、劝诱', '', [('deduce', '往下推导→推论'), ('seduce', '把人引偏→诱惑')], None),
    ('deduce', 'duc', 'de-:向下 + duc:引导', '从已知大前提一步步往下推（推论、演绎）', '从上向下(de-)把结论引(duc)出来 → 推论', '', [('induce', '诱导/归纳')], None),
    ('conduct', 'duc', 'con-:共同 + duct:引导', '带队领跑、控制方向（引导、传导、实施；行为举止）', '把众人一起(con-)往前引导(duct) → 指挥、进行、行为', '', [('produce', '生产')], None),

    ('transfer', 'fer', 'trans-:穿过 + fer:带', '把东西或资金从一边挪到另一边（转移、转账）', '带(fer)穿过(trans-)边界到另一头 → 转移', '', [('transport', '搬运过去→运输'), ('refer', '带回去→提及/参考')], None),
    ('refer', 'fer', 're-:回 + fer:带', '说话时把某件事带回来举例子（提及、参考、指代）', '把注意力带(fer)回(re-)某个出处 → 提及、查阅', '', [('prefer', '提前摆前面→更喜欢'), ('infer', '推断')], None),
    ('prefer', 'fer', 'pre-:在前 + fer:带', '在一排选项里先把某个拿在最前头（更喜欢、宁愿）', '把心头好带(fer)到前面(pre-) → 偏爱', '', [('refer', '提及参考')], None),
    ('differ', 'fer', 'dif-:分开 + fer:带', '各朝各的方向带开去（不同于、有分歧）', '往不同方向分开(dif-)带(fer) → 相异、有分歧', '', [('confer', '带到一起→商议/授予')], None),
    ('offer', 'fer', 'of-:朝向 + fer:带', '主动把机会或帮助端到对方面前（提供、出价）', '带(fer)到对方面前(of-) → 提供', '', [('suffer', '在底下扛着→遭受')], None),
    ('suffer', 'fer', 'suf-:在底下 + fer:带', '被生活或病痛压在底下硬扛（遭受、忍受）', '在底下(suf-)负重扛着(fer) → 遭受痛苦', '', [('offer', '主动送上→提供')], None),
    ('confer', 'fer', 'con-:共同 + fer:带', '大家把各自想法带到桌上商量（商议；授予学位/荣誉）', '把意见带(fer)到一起(con-) → 商讨、授予', '', [('infer', '自己把线索带进脑子→推断')], None),
    ('infer', 'fer', 'in-:向内 + fer:带', '听人说话后自己在心里推出来的结论（推断、推论）', '把话外之音带(fer)进(in-)脑子得出结论 → 推断', 'WPME 经典区分：说话人 imply(暗示)，听话人 infer(推断)', [('imply', '说话人暗含在话里'), ('refer', '提及/参考')], None),

    ('imply', 'plic', 'im-:向内 + ply:折叠', '不明说，而是把真实意思叠在字里行间（暗示、意味着）', '把意思折(ply)进(im-)话里面不直说 → 暗示', '', [('infer', '听话人从中推断出来'), ('explicit', '彻底摊开→明确的')], None),
    ('explicit', 'plic', 'ex-:向外 + plic:折叠 + -it:形容词', '把折叠纸完全摊开给你看（明确的、直截了当的）', '向外(ex-)展开叠好的(plic)内容 → 明确的', '', [('implicit', '折在里面→含蓄的'), ('imply', '动词：暗示')], None),
    ('implicit', 'plic', 'im-:向内 + plic:折叠 + -it:形容词', '藏在话里不直说但能体会到的（含蓄的；隐含的）', '折叠(plic)在里面(im-)不挑明的 → 含蓄的', '', [('explicit', '反义：摊开直说的')], None),
    ('apply', 'plic', 'ap-:朝向 + ply:折叠', '把方法贴合到具体问题上（应用；申请）', '把东西折(ply)贴上去(ap-) → 运用、申请', '', [('comply', '折在一起顺从→遵守'), ('reply', '回复')], None),
    ('comply', 'plic', 'com-:共同 + ply:折叠', '顺着规矩折弯身段、按要求办事（遵从、服从）', '跟别人折(ply)到一块儿(com-) → 顺从、遵守', '', [('apply', '应用/申请'), ('supply', '补充供应')], None),
    ('complicate', 'plic', 'com-:共同 + plic:折叠 + -ate:动词', '把几条线全折绞在一起，弄得难以解开（使复杂化）', '层层叠折(plic)到一起(com-) → 使复杂', '', [('complex', '复杂的'), ('duplicate', '折成两份→复制')], None),
    ('duplicate', 'plic', 'du-:二 + plic:折叠 + -ate:动词/形容词', '一折为二、做出一模一样的副本（复制；完全一样的）', '折(plic)出第二(du-)份 → 复制、副件', '', [('complicate', '使复杂')], None),
    ('complex', 'plic', 'com-:共同 + plex:折叠', '结构一层套一层、盘根错节的（复杂的；综合体）', '全交织折叠(plex)在一块(com-) → 复杂的', '', [('complicate', '使复杂化')], None),

    ('transmit', 'mit', 'trans-:穿过 + mit:送', '把信号、疾病或文件远距离送过去（传输、传播）', '跨过(trans-)距离送(mit)过去 → 传送', '', [('submit', '屈服/提交'), ('emit', '散发/发射')], None),
    ('submit', 'mit', 'sub-:在下 + mit:送', '低下头交上去（提交作业/报告；屈服）', '放在对方手下(sub-)送(mit)上去 → 提交、顺从', '', [('admit', '承认/准许进'), ('omit', '漏掉省略')], None),
    ('permit', 'mit', 'per-:穿过 + mit:送', '一路放行让你通过（允许；许可证）', '放行送(mit)你穿(per-)过去 → 许可、通行证', '', [('submit', '提交/屈服')], None),
    ('admit', 'mit', 'ad-:朝向 + mit:送', '放进门里来，或者点头接纳事实（准许进入；承认）', '送(mit)进门(ad-)里面 → 接纳、承认', '', [('dismiss', '送出去解散')], None),
    ('commit', 'mit', 'com-:完全 + mit:送', '把自己彻底押上去（承诺投入；犯下错误/罪行）', '把人或责任完全(com-)送(mit)出去 → 承诺、致力于、犯罪', '', [('committee', '受托办事的一群人→委员会')], None),
    ('committee', 'mit', 'com-:共同 + mitt:送 + -ee:被委派的人', '被大家推举委派去专门办事的一组人（委员会）', '共同(com-)被派送(mitt)去管事的人(-ee) → 委员会', '', [('commit', '委派/承诺')], None),
    ('emit', 'mit', 'e-:向外 + mit:送', '从源头往外散发气味、热量或信号（排放、发出）', '往外(e-)送(mit)出去 → 散发、发射', '', [('omit', '丢到一边→省略')], None),
    ('omit', 'mit', 'o-:离开 + mit:送', '故意或不小心落下一项没写（省略、遗漏）', '把这一项送(mit)走离开(o-) → 遗漏、删去', '', [('emit', '发出/排放')], None),
    ('dismiss', 'mit', 'dis-:分开 + miss:送', '挥手散会、或不再放在心上（解散；解雇；驳回）', '把聚在一起的人分头送(miss)散(dis-) → 解散、打消', '', [('mission', '被派出去的任务→使命')], None),
    ('commission', 'mit', 'com-:共同 + miss:送 + -ion:名词', '托付给专门机构的授权或报酬（委托、委员会、佣金）', '共同(com-)托付派送(miss)出去的职责 → 委托、佣金', '', [('committee', '委员会')], None),

    ('compose', 'pos', 'com-:共同 + pos:放置', '把音符、文字或零件摆到一起构成整体（组成、创作、镇静）', '放到(pos)一块儿(com-) → 构成、谱曲创作', '', [('component', '组成零件'), ('expose', '放到外面→暴露')], None),
    ('component', 'pos', 'com-:共同 + pon:放置 + -ent:名词', '拆开机器后里面一个个起作用的「组成部分、零件」', '共同(com-)摆在(pon)里面的东西(-ent) → 构件', '', [('compose', '组成/创作')], None),
    ('expose', 'pos', 'ex-:向外 + pos:放置', '把原本盖着藏着的东西摆到阳光下（暴露、揭露、接触）', '摆(pos)到外头(ex-)去 → 暴露、接触', '', [('impose', '压在头上→强加'), ('oppose', '摆在对立面→反对')], None),
    ('impose', 'pos', 'im-:在上 + pos:放置', '把规矩或税负硬压到别人头上（强加、征税）', '放(pos)到人家头上(im-) → 强加于', '', [('propose', '摆前面提议'), ('suppose', '放底假设')], None),
    ('oppose', 'pos', 'op-:对面 + pos:放置', '站到对面去唱反调（反对、反抗）', '放(pos)在正对面(op-) → 反对', '', [('expose', '暴露'), ('compose', '组成')], None),
    ('propose', 'pos', 'pro-:向前 + pos:放置', '把计划摆到大家桌前供讨论（提议、求婚、打算）', '向前(pro-)摆(pos)出来 → 提出建议、求婚', '', [('suppose', '假定')], None),
    ('suppose', 'pos', 'sup-:在底下 + pos:放置', '先垫在底下当前提想一想（假定、推测、料想）', '垫(pos)在底下(sup-)作推演基础 → 假定', '', [('propose', '摆台面提议')], None),
    ('dispose', 'pos', 'dis-:分开 + pos:放置', '把杂物分门别类清理掉或安排好（处理、处置、倾向）', '分开放(pos)开(dis-)清走 → 处理、安排', '', [('deposit', '放下来存着→存款/押金')], None),
    ('deposit', 'pos', 'de-:向下 + pos:放置 + -it:物', '把钱放进银行柜台、或泥沙沉到水底（存款；押金；沉淀）', '往下(de-)放(pos)稳妥 → 存放、押金、沉积物', '', [('dispose', '处置/扔掉')], None),

    ('transportation', 'port', 'trans-:穿过 + port:搬运 + -ation:名词', '把人和货物从甲地跨区搬到乙地（交通运输）', '跨地界(trans-)搬运(port)的系统 → 交通、运输', '', [('import', '运进来→进口'), ('export', '运出去→出口')], None),
    ('import', 'port', 'im-:向内 + port:搬运', '把外国货物运进本国市场（进口、输入；重要意义）', '往里(im-)搬运(port) → 进口', '', [('export', '往外运→出口')], None),
    ('export', 'port', 'ex-:向外 + port:搬运', '把本地产品运到国外卖（出口、输出）', '往外(ex-)搬运(port) → 出口', '', [('import', '进口')], None),
    ('support', 'port', 'sup-:在底下 + port:搬运/扛', '从底下伸手托住不让它垮（支持、支撑、养活）', '在底下(sup-)顶着扛(port) → 支撑、支持', '', [('portable', '拿起来就走→便携的')], None),
    ('portable', 'port', 'port:搬运 + -able:可…的', '一只手就能拎着到处走的（便携式的、轻便的）', '能随手搬运(port)的(-able) → 便携的', '', [('support', '托住支持')], None),
    ('opportunity', 'port', 'op-:朝向 + port:港口 + -unity:名词', '顺风把帆船正好吹向港口的好时机（机会、良机）', '顺风吹向(op-)港口(port)的时刻 → 机会', '古代帆船全靠顺风进港(port)，顺风吹向港口的瞬间就叫 opportunity', [('import', '进口')], None),

    ('project', 'ject', 'pro-:向前 + ject:投掷', '把设想或光影投射到前方（项目、规划；投射）', '向前(pro-)抛出去(ject)的蓝图或光束 → 项目、投射', '', [('reject', '扔回去→拒绝'), ('inject', '注射')], None),
    ('reject', 'ject', 're-:向回 + ject:投掷', '别人递过来你直接扔回去（拒绝、驳回）', '朝原路扔(ject)回去(re-) → 拒绝', '', [('project', '项目/投射'), ('object', '摆在对面→反对')], None),
    ('inject', 'ject', 'in-:向内 + ject:投掷', '用针管把药水或新活力打进去（注射、注入）', '往里(in-)推射(ject)进去 → 注射', '', [('eject', '弹射出去')], None),
    ('object', 'ject', 'ob-:对面 + ject:投掷', '挡在面前的东西（物体、目标）；或跳出来顶回去（反对）', '投(ject)到正对面(ob-) → 物体、目标；反对', '', [('subject', '压在下面的主题/臣民')], None),
    ('subject', 'ject', 'sub-:在底下 + ject:投掷', '放在显微镜底下研究的东西（主题、学科；使服从）', '放在下面(sub-)被摆弄研究(ject)的 → 主题、学科；受支配的', '', [('object', '客体/物体/反对')], None),

    ('attract', 'tract', 'at-:朝向 + tract:拉', '像磁铁一样把目光或人拉过来（吸引）', '往自己这边(at-)拉(tract) → 吸引', '', [('distract', '把心拉散→分心'), ('extract', '抽出来→提取')], None),
    ('contract', 'tract', 'con-:共同 + tract:拉', '把双方拉到同一张纸上签字（合同）；或拉紧缩水（收缩）', '往一块儿(con-)拉紧(tract) → 缔结合同、收缩', '', [('abstract', '抽离具体→抽象')], None),
    ('distract', 'tract', 'dis-:分开 + tract:拉', '外界动静把你的注意力扯向别处（使分心）', '把注意力拉开(dis-)扯散(tract) → 分心', '', [('attract', '拉过来→吸引')], None),
    ('extract', 'tract', 'ex-:向外 + tract:拉', '从原料里费力把精华抽提出来（提取、摘录）', '往外(ex-)硬拉(tract)出来 → 提取、拔出', '', [('subtract', '从底下抽走→减去')], None),
    ('subtract', 'tract', 'sub-:从下 + tract:拉', '从总数底下抽掉一块（减去、扣除）', '从下面(sub-)抽拉(tract)走 → 减法、扣除', '', [('extract', '提取')], None),
    ('abstract', 'tract', 'abs-:离开 + tract:拉', '把共性从具体事物中抽离出来（抽象的；摘要）', '拉(tract)离开(abs-)具体外壳 → 抽象的、论文摘要', '', [('contract', '合同/收缩')], None),

    ('construct', 'struct', 'con-:共同 + struct:建造', '把砖瓦材料搭起来造出大厦或理论（建造、构筑）', '一块儿(con-)堆砌搭建(struct) → 建造', '', [('reconstruction', '重建'), ('instruct', '往脑里搭框架→指导')], None),
    ('reconstruction', 'struct', 're-:再 + con-:共同 + struct:建造 + -ion:名词', '在废墟或旧案上重新搭起结构（重建、还原）', '重新(re-)共同(con-)建造(struct) → 重建', '', [('construct', '建造'), ('structure', '结构')], None),
    ('instruct', 'struct', 'in-:向内 + struct:建造', '把知识系统地搭建进学生头脑里（指导、教授、指示）', '往心里(in-)建起(struct)秩序 → 教导、命令', '', [('construct', '建造')], None),
    ('structure', 'struct', 'struct:建造 + -ure:名词', '房子或文章搭好后的整体骨架（结构、建筑物）', '建造(struct)成型后的骨架(-ure) → 结构', '', [('construct', '建造')], None),

    ('visible', 'vid', 'vis:看 + -ible:可…的', '肉眼能直接看得到的（看得见的、明显的）', '能够(ible)被看(vis)见的 → 可见的', '', [('revise', '再看一遍→修订'), ('evident', '看出来的→明显的')], None),
    ('revise', 'vid', 're-:再 + vis:看', '写完文章回头再看一遍把错处改掉（修订、复习）', '再(re-)回头看(vis) → 修改、复习', '', [('supervise', '从上往下看→监督')], None),
    ('supervise', 'vid', 'super-:在上面 + vis:看', '站在高处盯着全局保进度（监督、管理）', '在上方(super-)看管(vis) → 监督', '', [('revise', '修订')], None),
    ('provide', 'vid', 'pro-:提前 + vid:看', '提前看到未来需要什么而早早备好（提供、供给）', '提前(pro-)预看(vid)到需求去准备 → 提供', '', [('evident', '明显的')], None),
    ('evident', 'vid', 'e-:向外 + vid:看 + -ent:形容词', '一眼往外就能看穿事实的（明显的、显而易见的）', '看(vid)得清清楚楚展露出来(e-) → 明显的', '', [('visible', '看得见的')], None),

    ('audience', 'aud', 'aud:听 + -ience:名词', '坐在台下专心听演讲或看演出的「听众、观众」', '坐着听(aud)的一群人(-ience) → 听众', '', [('audible', '听得见的')], None),
    ('audible', 'aud', 'aud:听 + -ible:可…的', '音量足够让人耳听清的（听得见的）', '能够(ible)听(aud)到的 → 听得见的', '', [('audience', '听众')], None),

    ('manufacture', 'fac', 'manu-:手 + fact:做 + -ure:名词', '原本指用双手制作，后来变成大批量工业「制造、生产」', '用手(manu-)做(fact)出来(-ure) → 制造', '', [('manuscript', '手写稿'), ('efficient', '能做出成果→高效的')], None),
    ('efficient', 'fac', 'ef-:向外 + fic:做 + -ient:形容词', '不浪费时间资源就能把事做成的（高效率的）', '做出(fic)实际成果(ef-)来的 → 高效的', '', [('sufficient', '做足分量→充足的'), ('deficient', '做少了→缺乏的')], None),
    ('sufficient', 'fac', 'suf-:在底下 + fic:做 + -ient:形容词', '底子做够了分量、刚好够用的（充足的、足够的）', '在下面(suf-)做(fic)满分量 → 足够的', '', [('efficient', '高效率的'), ('deficient', '不足的')], None),
    ('deficient', 'fac', 'de-:向下/缺少 + fic:做 + -ient:形容词', '做得少了缺斤少两的（缺乏的、不足的）', '做(fic)得少了下去(de-) → 缺乏的、有缺陷的', '', [('sufficient', '足够的')], None),
    ('artificial', 'fac', 'arti-:技艺 + fic:做 + -ial:形容词', '不是天然长成，而是人用工艺做出来的（人造的、虚假的）', '用人工技艺(arti-)做(fic)出来的 → 人造的', '', [('manufacture', '制造')], None),

    ('accept', 'cap', 'ac-:朝向 + cept:拿', '伸手把递过来的东西接住（接受、认可）', '朝自己(ac-)拿(cept)过来 → 接受', '', [('except', '拿出去→除…之外'), ('concept', '抓住要领→概念')], None),
    ('concept', 'cap', 'con-:共同 + cept:拿', '把零碎现象抓到一起总结成的抽象「概念、观念」', '用脑子一把抓(cept)住全局(con-) → 概念', '', [('perceive', '看透抓住→察觉')], None),
    ('except', 'cap', 'ex-:向外 + cept:拿', '从整筐里单独拿出去不算数（除……之外）', '单独拿(cept)出圈外(ex-) → 除了', '', [('accept', '拿进来→接受')], None),
    ('intercept', 'cap', 'inter-:在中间 + cept:拿', '在半道上伸手把信件或球截住（拦截、截获）', '在半路中间(inter-)一把拿(cept)住 → 拦截', '', [('perceive', '察觉')], None),
    ('perceive', 'cap', 'per-:彻底 + ceive:拿', '通过感官彻底捕捉到变化（察觉、感知、理解）', '彻底(per-)在心里抓(ceive)住 → 察觉、认为', '', [('receive', '收到'), ('deceive', '欺骗')], None),
    ('receive', 'cap', 're-:回 + ceive:拿', '把别人寄来或发出的东西拿到手（收到、接待）', '拿(ceive)回来(re-) → 收到', '', [('perceive', '察觉'), ('conceive', '构想')], None),
    ('deceive', 'cap', 'de-:向下/偏 + ceive:拿', '设套把别人骗住（欺骗、蒙蔽）', '把人引到陷阱里抓(ceive)住 → 欺骗', '', [('receive', '收到')], None),
    ('conceive', 'cap', 'con-:共同 + ceive:拿', '在脑子里把点子攒在一起孕育成形（构想、怀孕）', '把想法聚(con-)起来抓住(ceive) → 构想、设想', '', [('concept', '概念')], None),
    ('participate', 'cap', 'part:一份 + cip:拿 + -ate:动词', '走上前去领自己那一份任务（参与、参加）', '拿(cip)走属于自己的一份(part) → 参与', '', [('anticipate', '提前拿先机→预料'), ('particle', '小部分→微粒')], None),
    ('anticipate', 'cap', 'anti-:在前 + cip:拿 + -ate:动词', '事情还没落地就抢先抓到风声并准备（预料、预期）', '抢在前面(anti-)先拿(cip)住 → 预料、期待', '', [('participate', '参与')], None),
    ('comprehend', 'hend', 'com-:完全 + prehend:抓住', '把一句话背后的整张意思网牢牢抓住（理解；包含）', '用脑子彻底(com-)抓住(prehend) → 理解', '', [('concept', '抓取要点→概念')], None),

    ('contain', 'ten', 'con-:共同 + tain:握', '容器把几样东西一起兜在里面（包含、容纳、克制）', '一起(con-)握持(tain)在里面 → 包含', '', [('maintain', '手握住保持→维持'), ('retain', '往回留住→保留')], None),
    ('maintain', 'ten', 'main:手 + tain:握', '像用手始终握稳舵盘一样不让它掉链子（维持、保养；主张）', '用手(main)紧紧握住(tain)不放 → 维持、维护', '', [('sustain', '从下面托住→支撑')], None),
    ('obtain', 'ten', 'ob-:朝向 + tain:握', '伸手朝着目标抓到手（获得、取得）', '朝目标握(tain)到手(ob-) → 获得', '', [('retain', '留住保留')], None),
    ('retain', 'ten', 're-:回 + tain:握', '东西经过一轮筛选后还是自己握回来留着（保留、保持）', '握(tain)回来(re-)不送走 → 保留', '', [('detain', '扣留不让走')], None),
    ('sustain', 'ten', 'sus-:在底下 + tain:握', '在底下撑住长时间不停（维持、支撑、经受）', '在下面(sus-)一直握托着(tain) → 支撑、持续', '', [('maintain', '维持保养')], None),
    ('entertain', 'ten', 'enter-:在中间 + tain:握', '把客人或观众的心思稳稳握住（招待；使娱乐）', '握住(tain)人与人之间(enter-)的心思 → 款待、娱乐', '', [('contain', '包含')], None),
    ('continue', 'ten', 'con-:共同 + tin:握', '把前后两段动作连着握住不松手（继续、延续）', '一直串在一起(con-)握着(tin)不断 → 继续', '', [('continent', '连成一整块→大陆')], None),
    ('continent', 'ten', 'con-:共同 + tin:握 + -ent:名词', '陆地连成一大整片的大块地理区域（大陆、大洲）', '连成(tin)一体(con-)不断开的土地 → 大陆', '', [('continue', '继续不断')], None),

    ('prevent', 'ven', 'pre-:在前 + vent:来', '坏事还没发生，你先赶到现场把它拦下来（阻止、预防）', '提前(pre-)来到(vent)路口挡住 → 阻止', '', [('intervene', '走到中间插手→干预')], None),
    ('invent', 'ven', 'in-:向内/上 + vent:来', '灵光正好来到脑海里撞出新点子（发明、创造；捏造）', '点子走(vent)进(in-)脑子 → 发明、虚构', '', [('convention', '大家走到一起→会议/习俗')], None),
    ('convention', 'ven', 'con-:共同 + vent:来 + -ion:名词', '大家从四面八方走到一起开会或遵守的规矩（大会；惯例）', '众人共同(con-)来到(vent)一起 → 大会、常规惯例', '', [('intervene', '干预')], None),
    ('intervene', 'ven', 'inter-:在中间 + ven:来', '两个人吵架时你走到中间插上一脚（介入、干预）', '来到(ven)双方中间(inter-) → 干预、调停', '', [('prevent', '阻止')], None),
    ('revenue', 'ven', 're-:回 + ven:来', '投出去做生意或收税后流回账上的真金白银（收入、税收）', '回流(re-)到手里(ven)的钱 → 财政收入、营收', '', [('avenue', '通向某处的大街/途径')], None),
    ('avenue', 'ven', 'a-:朝向 + ven:来', '车马行人来来往往的宽阔通道（林荫大道；途径）', '朝向某处走(ven)来的路(a-) → 大街、途径', '', [('revenue', '流回来的收入')], None),

    ('proceed', 'ced', 'pro-:向前 + ceed:走', '停顿一下后继续往前迈步（继续进行、行进）', '向前(pro-)走(ceed)下去 → 继续进行', '', [('exceed', '走出界限→超过'), ('succeed', '接在后面→成功/继任')], None),
    ('succeed', 'ced', 'suc-:紧跟在后 + ceed:走', '接过前人的班一路走通（成功；继任、接替）', '跟在后面(suc-)走上去(ceed) → 成功、接替', '', [('precede', '走在前面→先于')], None),
    ('exceed', 'ced', 'ex-:超出 + ceed:走', '一脚迈出原本划好的框框外面去了（超过、超越）', '走(ceed)出界线外面(ex-) → 超过', '', [('proceed', '继续往前走')], None),
    ('precede', 'ced', 'pre-:在前 + ced:走', '在队列或时间轴上走在另一个人前面（先于、在……之前）', '走(ced)在前面(pre-) → 先于', '', [('succeed', '接在后面→继任')], None),
    ('concede', 'ced', 'con-:共同 + ced:走', '退一步认输或默认对方这回说得对（让步；承认）', '顺着退走(ced)同意 → 让步、承认', '', [('access', '走过去→通道/接近')], None),
    ('access', 'ced', 'ac-:朝向 + cess:走', '能让你顺畅走到目标面前的路子（通道；接触机会；存取）', '走(cess)过去靠近(ac-) → 进入通道、使用权', '', [('process', '向前走的步骤→过程')], None),
    ('process', 'ced', 'pro-:向前 + cess:走', '事情一步步往前推进的整套链条（过程、步骤；加工）', '向前(pro-)走过(cess)的每一步 → 过程、处理', '', [('access', '通道/使用权')], None),
    ('necessary', 'ced', 'ne-:不 + cess:走 + -ary:形容词', '绕不过去、走不开的硬性要求（必要的、必需的）', '不(ne-)能走(cess)开躲掉的 → 必需的', '', [('access', '通道')], None),

    ('progress', 'grad', 'pro-:向前 + gress:步', '每天向前稳稳迈出一小步（进步、进展）', '向前(pro-)迈步(gress) → 进步', '', [('aggressive', '步步紧逼→好斗/有进取心的')], None),
    ('congress', 'grad', 'con-:共同 + gress:步', '各地代表一起迈步走进议事厅（国会、代表大会）', '大家一块儿(con-)步入(gress)会场 → 大会、国会', '', [('progress', '前进进步')], None),
    ('aggressive', 'grad', 'ag-:朝向 + gress:步 + -ive:形容词', '不管不顾一个劲朝别人面前跨步逼近的（好斗的；有闯劲的）', '拼命朝前(ag-)逼近迈步(gress) → 攻击性的、积极进取的', '', [('progress', '进步')], None),
    ('graduate', 'grad', 'grad:步/级 + -uate:动词/名词', '读完所有年级迈上最后一级台阶（毕业；毕业生）', '走完规定阶级(grad)台阶 → 毕业', '', [('upgrade', '往高一级走→升级')], None),

    ('assist', 'stat', 'as-:在旁边 + sist:站', '站在旁边随时准备搭把手（协助、帮助）', '站(sist)到旁边(as-)帮忙 → 协助', '', [('insist', '站在上面不肯让→坚持'), ('resist', '站对面顶住→抵抗')], None),
    ('consist', 'stat', 'con-:共同 + sist:站', '由好几个部分站到一块儿撑起整体（由……组成；在于）', '一起(con-)站(sist)成一体 → 组成、在于', '', [('exist', '站出来→存在')], None),
    ('exist', 'stat', 'ex-:出来 + sist:站', '真真切切站在世界上看得见摸得着（存在、生存）', '站(sist)到台面上(ex-) → 存在', '', [('consist', '由…组成')], None),
    ('insist', 'stat', 'in-:在上面 + sist:站', '双脚死死钉在自己立场上不松口（坚持认为、坚决要求）', '站在原地上面(in-)不动摇(sist) → 坚持', '', [('persist', '一路站到底→坚持不懈')], None),
    ('persist', 'stat', 'per-:一直贯穿 + sist:站', '不管风吹雨打一直站到最后（坚持不懈；持续存在）', '贯穿(per-)全程站立(sist) → 持续、坚持', '', [('insist', '坚决主张')], None),
    ('resist', 'stat', 're-:相反对面 + sist:站', '站到对面双手顶住来袭之力（抵抗、抵制、忍住）', '站(sist)在对面(re-)顶住 → 抵抗、抗拒', '', [('assist', '站旁边帮忙→协助')], None),
    ('constitute', 'stat', 'con-:共同 + stitut:立', '把各个部分立到一起形成整体（构成、组成；制定）', '一起(con-)站立(stitut)成立 → 构成', '', [('institute', '设立机构→学院/研究所')], None),
    ('institute', 'stat', 'in-:在上面 + stitut:立', '正式立起牌子做研究的机构（学院、研究所；创立）', '立(stitut)起来(in-)的专门机构 → 研究所、建立', '', [('substitute', '站下面顶替→代替')], None),
    ('substitute', 'stat', 'sub-:在底下 + stitut:立', '主力下场时从替补席站出来顶上（代替；替代品）', '站(stitut)在下面(sub-)随时顶替 → 替代', '', [('constitute', '构成')], None),
    ('stable', 'stat', 'stabl:站稳', '双脚站得稳稳当当、不会轻易晃倒的（稳定的；马厩）', '站(stabl)得极其稳固的 → 稳定的', '', [('circumstance', '站在周围→环境情况')], None),
    ('circumstance', 'stat', 'circum-:周围 + st:站 + -ance:名词', '当时站立在你身边一圈的所有背景条件（情况、环境）', '站(st)在周围(circum-)的所有条件 → 境况、环境', '', [('circumspect', '向四周看→谨慎的')], None),

    ('compel', 'pel', 'com-:用力 + pel:推', '背后有股强力推着你非做不可（强迫、迫使）', '一起用力(com-)往外推(pel) → 迫使', '', [('expel', '推出去→驱逐'), ('propel', '往前推→推进')], None),
    ('expel', 'pel', 'ex-:向外 + pel:推', '犯了大错直接被推出校门或国门（开除、驱逐、排出）', '推(pel)出去(ex-) → 驱逐、开除', '', [('repel', '推回去→击退')], None),
    ('propel', 'pel', 'pro-:向前 + pel:推', '像螺旋桨或火箭推力一样推着往前跑（推进、推动）', '向前(pro-)大力推(pel) → 推进', '', [('compel', '强迫')], None),
    ('repel', 'pel', 're-:向回 + pel:推', '把攻过来的敌人或讨厌的味道推回去（击退、排斥、使厌恶）', '推(pel)回去(re-) → 击退、排斥', '', [('expel', '推出去→驱逐')], None),
    ('impulse', 'pel', 'im-:向内 + puls:推', '心里突然涌上来推你行动的一股劲（冲动；脉冲）', '从内心(im-)猛推(puls)一下 → 冲动、脉冲', '', [('pulse', '脉搏')], None),
    ('pulse', 'pel', 'puls:推', '心脏每跳一次把血液往前推一下的节奏（脉搏、脉冲）', '一推(puls)一跳的节奏 → 脉搏', '', [('impulse', '冲动')], None),

    ('compress', 'press', 'com-:共同 + press:压', '把蓬松的东西一起压实变小（压缩、浓缩）', '往一块儿(com-)压(press) → 压缩', '', [('express', '压出来→表达'), ('depress', '往下压→使沮丧')], None),
    ('depress', 'press', 'de-:向下 + press:压', '心情或经济曲线被狠狠往下压（使沮丧；使萧条）', '往下(de-)压(press) → 使消沉、压低', '', [('suppress', '镇压压住')], None),
    ('express', 'press', 'ex-:向外 + press:压', '把心里憋着的话挤出来让人听见（表达；特快；明确的）', '把心意压(press)出来(ex-) → 表达', '', [('impress', '压印进心里→印象深刻')], None),
    ('impress', 'press', 'im-:向内/在上 + press:压', '像图章一样重重压进心里留痕（给……留下深刻印象）', '压印(press)进心里(im-) → 使铭记、印象深刻', '', [('express', '表达')], None),
    ('suppress', 'press', 'sup-:在底下 + press:压', '强行把反对声音或火势按在底下不让冒头（镇压、抑制）', '压(press)在下面(sup-)不让冒出 → 抑制、镇压', '', [('depress', '使沮丧')], None),

    ('depend', 'pend', 'de-:向下 + pend:挂', '像吊灯挂在天花板上一样全靠上方撑着（依赖、取决于）', '挂(pend)在别人下面(de-) → 依赖、依靠', '', [('independent', '不挂靠他人→独立的'), ('suspend', '挂在半空→暂停')], None),
    ('independent', 'pend', 'in-:不 + de-:向下 + pend:挂 + -ent:形容词', '不挂靠任何人、自己站立得住的（独立的、自主的）', '不(in-)挂在(de-)别人下面(pend)的 → 独立的', '', [('depend', '依赖')], None),
    ('suspend', 'pend', 'sus-:在底下 + pend:挂', '把事情悬在半空先停一停（悬挂；暂停；停学）', '挂(pend)在下面(sus-)晃着 → 悬挂、暂停', '', [('compensate', '一起称量补平→补偿')], None),
    ('compensate', 'pend', 'com-:共同 + pens:称量 + -ate:动词', '天平两边称一称，少的那边给补上（补偿、赔偿）', '共同(com-)拿砝码称量(pens)补平 → 补偿', 'pend/pens 另一意是「用天平称重付钱」，所以 expense/pension 也来自它', [('dispense', '称好分发→分配')], None),

    ('attend', 'tend', 'at-:朝向 + tend:伸展', '把心思伸过去听讲，或人到场参与（出席；照料；专心）', '把注意力朝(at-)某处伸(tend)过去 → 出席、照料', '', [('attention', '注意力'), ('extend', '向外延伸')], None),
    ('contend', 'tend', 'con-:共同 + tend:伸展', '几方一起伸手抢同一块奖牌或各执一词（竞争、争夺；主张）', '一块儿(con-)伸手(tend)争 → 竞争、声称', '', [('pretend', '提前伸出假样子→假装')], None),
    ('extend', 'tend', 'ex-:向外 + tend:伸展', '把期限或手臂往外拉长一点（延伸、延长、提供）', '向外(ex-)伸展(tend) → 扩展、延长', '', [('intend', '心向内伸展→打算')], None),
    ('intend', 'tend', 'in-:向内 + tend:伸展', '心念向着目标悄悄探过去（打算、计划、意欲）', '心思往里(in-)延伸(tend)指向目标 → 打算', '', [('pretend', '假装')], None),
    ('pretend', 'tend', 'pre-:在前面 + tend:伸展', '只在表面前沿摆出一副样子给外人看（假装、佯装）', '在人前(pre-)摆伸(tend)出假架势 → 假装', '', [('attend', '出席照料')], None),

    ('conclude', 'clud', 'con-:共同 + clud:关闭', '把所有线索关门收口得出结果（得出结论；结束）', '一起(con-)关(clud)门收尾 → 结束、推断结论', '', [('include', '关进来→包含'), ('exclude', '关在门外→排除')], None),
    ('include', 'clud', 'in-:向内 + clud:关闭', '画个圈把某几项关到自己家里（包含、包括）', '关(clud)在里面(in-) → 包含', '', [('exclude', '排除在外'), ('preclude', '提前关上→阻止')], None),
    ('exclude', 'clud', 'ex-:向外 + clud:关闭', '关上门把某人或某项挡在门外（排除、不包括）', '关(clud)在门外头(ex-) → 排除', '', [('include', '包含')], None),
    ('preclude', 'clud', 'pre-:提前 + clud:关闭', '早早把门关上，让麻烦根本进不来（阻止、杜绝）', '提前(pre-)关(clud)死路 → 排除可能性、阻止', '', [('include', '包含')], None),
    ('disclose', 'clud', 'dis-:去除 + clos:关闭', '把关紧的抽屉一把拉开给人看（揭露、公开）', '把关(clos)着的东西掀开(dis-) → 揭露', '', [('enclose', '围起来/附上')], None),

    ('reflect', 'flect', 're-:回 + flect:弯曲', '光线撞到镜面弯回来，或思绪转回来复盘（反射；反映；反思）', '折弯(flect)弹回来(re-) → 反射、反思', '', [('flexible', '容易弯曲的→灵活的')], None),
    ('flexible', 'flect', 'flex:弯曲 + -ible:可…的', '像橡皮筋或好日程那样随便弯折都不折断（灵活的；有弹性的）', '可以随便弯(flex)折的(-ible) → 灵活的', '', [('reflect', '反射/反思')], None),
    ('fragile', 'frag', 'frag:打破 + -ile:易…的', '箱子上印着「小心轻放」，一磕就破的（易碎的；脆弱的）', '极容易(ile)被打破(frag)的 → 易碎的', '', [('fragment', '打碎后的小块→碎片'), ('fracture', '骨折/断裂')], None),
    ('fragment', 'frag', 'frag:打破 + -ment:物', '器皿摔碎后散落一地的「碎片、片段」', '被打破(frag)掉下来的残块 → 碎片', '', [('fragile', '易碎的')], None),
    ('influence', 'flu', 'in-:向内 + flu:流动 + -ence:名词', '像看不见的水流悄悄渗进心里改变你（影响、影响力）', '悄无声息流(flu)进来(in-)的力量 → 影响', '', [('fluent', '流利顺畅的')], None),
    ('fluent', 'flu', 'flu:流动 + -ent:形容词', '说话像河水流水一样顺溜不卡壳（流利的、流畅的）', '像水流(flu)一样顺(-ent) → 流利的', '', [('influence', '影响')], None),
    ('confuse', 'fus', 'con-:共同 + fus:倾倒融合', '把几样东西倒进同一个碗里搅混分不清（使困惑；混淆）', '倒(fus)到一起(con-)搅混 → 混淆、糊涂', '', [('diffuse', '四散倒开→扩散')], None),
    ('refuse', 'fus', 're-:向回 + fus:倾倒', '把倒过来的东西原样推回去不接（拒绝、回绝）', '倒(fus)回去(re-) → 拒绝', '', [('confuse', '混淆')], None),

    ('interrupt', 'rupt', 'inter-:在中间 + rupt:破裂', '话说到一半从中间被劈开打断（打断、中断）', '在正中间(inter-)弄破(rupt) → 打断', '', [('disrupt', '扰乱打乱'), ('erupt', '爆发')], None),
    ('disrupt', 'rupt', 'dis-:分开 + rupt:破裂', '把原本好好的秩序撕开搅乱（扰乱、使中断）', '把秩序撕裂(rupt)分开(dis-) → 扰乱', '', [('corrupt', '彻底烂掉→腐败')], None),
    ('erupt', 'rupt', 'e-:向外 + rupt:破裂', '火山岩浆或人群情绪憋不住炸开涌出（爆发、喷发）', '破(rupt)壳向外(e-)喷涌 → 爆发', '', [('bankrupt', '银行板凳砸烂→破产')], None),
    ('corrupt', 'rupt', 'cor-:完全 + rupt:破裂', '从根子上腐烂坏掉的（腐败的；使堕落；损坏数据）', '彻底(cor-)破败(rupt)变质 → 腐败的', '', [('interrupt', '打断')], None),
    ('bankrupt', 'rupt', 'bank:银行/钱桌 + rupt:破裂', '钱桌被砸烂再也还不起债的（破产的）', '早年意大利钱庄倒闭时要当众砸碎他的钱桌(bank+rupt) → 破产', '', [('erupt', '爆发')], None),

    ('president', 'sed', 'pre-:在前面 + sid:坐 + -ent:人', '开会时坐在最前面主持全局的人（总统、校长、主席）', '坐(sid)在最前面(pre-)掌舵的人 → 总统、总裁', '', [('resident', '坐下来常住→居民'), ('assess', '坐旁边估值→评估')], None),
    ('resident', 'sed', 're-:安稳 + sid:坐 + -ent:人', '在某个地方安稳坐下来长久过日子的人（居民；住院医师）', '留下来稳稳坐住(sid)的人 → 居民', '', [('president', '总统/主席')], None),
    ('assess', 'sed', 'as-:在旁边 + sess:坐', '法官或审计员坐到桌旁认真核算估值（评估、评定）', '坐(sess)到跟前(as-)仔细估算 → 评估', '', [('possess', '坐拥财产→拥有')], None),
    ('possess', 'sed', 'pos-:有能力 + sess:坐', '稳稳坐拥在自己名下的资产或特质（拥有、持有；支配）', '有力量(pos-)稳坐(sess)其上掌管 → 拥有', '', [('assess', '评估')], None),

    ('sense', 'sens', 'sens:感觉', '眼耳鼻舌或大脑捉到的直觉信号（感觉、感官、意义、理智）', '源自拉丁语「感官知觉」(sens) → 感觉、道理', '', [('sensitive', '敏感的'), ('consent', '想法同感→同意')], None),
    ('sensitive', 'sens', 'sens:感觉 + -itive:形容词', '对别人一句话或光线变化特别容易有反应的（敏感的、体贴的）', '感觉(sens)特别敏锐的 → 敏感的', '', [('sensible', '有感知力且通情达理→明智的')], None),
    ('consent', 'sens', 'con-:共同 + sent:感觉', '两个人想到一块去，点头说好（同意、准许）', '大家共同(con-)同感(sent) → 同意', '', [('resent', '反向生厌→怨恨')], None),
    ('resent', 'sens', 're-:相反 + sent:感觉', '觉得不公平而在心里反感憋屈（怨恨、愤慨）', '心里泛起相反(re-)的不快感觉(sent) → 怨恨', '', [('consent', '同意')], None),

    ('consequence', 'seq', 'con-:共同 + sequ:跟随 + -ence:名词', '做了一件事之后必然跟着发生的结果（后果、结果、重要性）', '一路紧跟(sequ)在事件后面的 → 后果', '', [('sequence', '顺序'), ('subsequent', '随后的')], None),
    ('subsequent', 'seq', 'sub-:在后面 + sequ:跟随 + -ent:形容词', '紧跟在前一件事情后面发生的（随后的、后来的）', '跟在(sequ)下面后头(sub-)来的 → 随后的', '', [('consequence', '后果')], None),

    ('conserve', 'serv', 'con-:共同 + serv:保持', '省着点用，把水电或森林资源好好护住（保护、节约）', '大家一起(con-)保持(serv)留存 → 保护、节约', '', [('preserve', '提前护住不腐→保存'), ('observe', '盯住看→观察/遵守')], None),
    ('preserve', 'serv', 'pre-:提前 + serv:保持', '在变质前提前腌制或封存保护好（保存、保护、维护）', '提前(pre-)保护守住(serv) → 保存、保护', '', [('reserve', '留到后面→预订/保留')], None),
    ('observe', 'serv', 'ob-:朝向 + serv:保持/看', '聚精会神盯着看，或者严格守着规矩做（观察；遵守；评论）', '朝(ob-)目标盯紧看守(serv) → 观察、遵守', '', [('conserve', '保护节约')], None),

    ('solve', 'solv', 'solv:松开解开', '把打死结的难题一条条解开（解决、解答）', '把死结解开(solv) → 解决', '', [('resolve', '下决心/解决'), ('dissolve', '溶解')], None),
    ('resolve', 'solv', 're-:彻底 + solv:解开', '把犹豫彻底解开下定决心，或者解决争端（决心；解决）', '再次彻底(re-)解开(solv)纠结 → 决心、解决', '', [('dissolve', '化开溶解')], None),
    ('dissolve', 'solv', 'dis-:散开 + solv:解开', '固体进水后散开化掉，或者解散机构（溶解；解散）', '解(solv)得彻底分散(dis-)开来 → 溶解、解散', '', [('absolute', '解脱所有束缚→绝对的')], None),
    ('absolute', 'solv', 'ab-:离开 + solut:松开', '解脱一切条件和束缚的（绝对的、完全的）', '解开(solut)并脱离(ab-)任何限制 → 绝对的', '', [('solution', '解决方案')], None),

    ('inspire', 'spir', 'in-:向内 + spir:呼吸/吹气', '像往胸膛里吹入一口新鲜灵感之气（激励、鼓舞、激发灵感）', '把生气(spir)吹进(in-)心里 → 激励、启发', '', [('aspire', '渴望追求'), ('expire', '呼出最后一口气→到期/逝世')], None),
    ('aspire', 'spir', 'a-:朝向 + spir:呼吸', '满心热望、呼吸都在朝着高处目标奔去（渴望、有志于）', '呼吸热气朝向(a-)高处(spir) → 渴望、追求', '', [('inspire', '激励')], None),
    ('expire', 'spir', 'ex-:向外 + spir:呼吸', '一口气彻底呼出去到了尽头（到期、失效；断气）', '呼出(spir)最后一口气(ex-) → 期满、过期', '', [('perspire', '全身透出气汗→出汗')], None),

    ('contribute', 'trib', 'con-:共同 + trib:给予', '每个人各拿出一点力量往池子里添（贡献；促成；投稿）', '共同(con-)往里给予(trib)一份 → 贡献、投稿', '', [('distribute', '分开给出去→分配'), ('attribute', '归因于')], None),
    ('distribute', 'trib', 'dis-:分开 + trib:给予', '把集中的物资拆成小份送到各处（分发、分配、分布）', '分头(dis-)把东西给出去(trib) → 分发、分布', '', [('contribute', '贡献')], None),
    ('attribute', 'trib', 'at-:朝向 + trib:给予', '把某件事的功劳或原因算到某个源头上（归因于；属性）', '把缘由给(trib)到某处(at-) → 归因于；特质属性', '', [('tribute', '敬意/贡品')], None),
    ('tribute', 'trib', 'trib:给予 + -ute:物', '满怀敬意献给英雄或前辈的礼物与赞词（致敬、颂词、贡品）', '敬献给(trib)他人的礼与赞 → 致敬', '', [('contribute', '贡献')], None),

    ('value', 'val', 'valu:价值', '值得多少分量或看重的准则（价值；重视、估价）', '源自拉丁语「强健、值多少」(val) → 价值、珍视', '', [('evaluate', '评估价值'), ('valid', '有效站得住的')], None),
    ('evaluate', 'val', 'e-:向外 + valu:价值 + -ate:动词', '把某件事值几斤几两摊出来算清楚（评估、评价）', '把真实价值(valu)测算出来(e-) → 评估', '', [('valid', '有效的')], None),
    ('valid', 'val', 'val:强壮 + -id:形容词', '有足够底气支撑、拿得出手站得住的（有效的、有根据的）', '腰杆强壮(val)站得住脚的 → 有效的、合理的', '', [('invalid', '无效的/病弱的'), ('prevail', '强过前面→盛行')], None),
    ('prevail', 'val', 'pre-:胜过 + vail:强壮', '压倒阻力一路占上风变成常态（盛行、流行、占优势）', '力量强(vail)过前方阻力(pre-) → 盛行、胜出', '', [('available', '能取到价值→可获得的')], None),

    ('vital', 'vit', 'vit:生命 + -al:形容词', '像心跳呼吸一样决定生死存亡的（至关重要的；充满活力的）', '直接关乎生命(vit)的(-al) → 极其重要的', '', [('survive', '活下来→幸存'), ('vivid', '生动的')], None),
    ('survive', 'vit', 'sur-:超越 + viv:生命', '在灾难或艰难熬炼之上活了下来（幸存、挺过）', '在危机之上(sur-)依然活着(viv) → 幸存', '', [('revive', '重新活过来→复活')], None),
    ('revive', 'vit', 're-:再 + viv:生命', '晕倒后重新醒过来，或老传统再次热起来（苏醒、复兴）', '重新(re-)焕发生命(viv) → 复活、复苏', '', [('survive', '幸存')], None),
    ('vivid', 'vit', 'viv:生命 + -id:形容词', '画面鲜活得像长了生命会动一样（生动的、鲜明的）', '充满生命(viv)感的(-id) → 生动的', '', [('vital', '至关重要的')], None),

    ('evolve', 'volv', 'e-:向外 + volv:滚动展开', '像卷轴慢慢往外展开一样逐渐变化成长（进化、演变）', '顺着时间向外(e-)滚动展开(volv) → 进化、演变', '', [('involve', '卷进去→涉及'), ('revolution', '天翻地覆转一圈→革命')], None),
    ('involve', 'volv', 'in-:向内 + volv:卷', '像漩涡一样把人或条件拉进圈子里（包含、牵涉、使参与）', '被卷(volv)进(in-)圈子里 → 涉及、包含', '', [('evolve', '进化演变')], None),
    ('revolve', 'volv', 're-:再 + volv:转', '围着一个中心一圈一圈不停转动（旋转；以……为中心）', '绕着回来(re-)一直转(volv) → 旋转', '', [('revolution', '旋转一圈/大变革')], None),
    ('volume', 'volv', 'vol:卷', '古人把一卷羊皮纸算作一册，又引申成占据的立体空间和声量（卷册；体积；音量）', '一卷(vol)一卷的书轴 → 书卷、容积、音量', '', [('revolve', '旋转')], None),

    ('revenue', 'ven', 're-:回 + ven:来', '投出去做生意或收税后流回账上的真金白银（收入、税收）', '回流(re-)到手里(ven)的钱 → 财政收入、营收', '', [('avenue', '大街/途径')], None),
    ('courage', 'cor', 'cour:心 + -age:名词', '面对困难时心里敢扛事的「勇气、胆量」', '源自内心(cour)的底气(-age) → 勇气', '', [('encourage', '注入勇气→鼓励'), ('discourage', '泄气→劝阻')], None),
    ('encourage', 'cor', 'en-:使 + cour:心 + -age:动词', '给别人心里打气注入胆量（鼓励、激励）', '把勇气(cour)送进(en-)心里 → 鼓励', '', [('discourage', '反义：使气馁、劝阻'), ('courage', '勇气')], None),
    ('discourage', 'cor', 'dis-:使失去 + cour:心 + -age:动词', '把别人的信心心气打散（使气馁、沮丧；劝阻）', '抽走心气勇气(cour) → 使灰心、劝阻', '', [('encourage', '反义：鼓励')], None),
    ('courageous', 'cor', 'cour:心 + -ageous:形容词', '内心有股不退缩胆气的（勇敢的、无畏的）', '内心(cour)充满勇气的 → 勇敢的', '', [('courage', '勇气')], None),
    ('number', 'numer', 'numer:数', '用来计数与编号的「数字、数量、号码」', '拉丁语 numerus(数) → 数字、数量', '', [('numerous', '数量众多的')], None),
    ('numerate', 'numer', 'numer:数 + -ate:形容词/动词', '能看懂数字并做算术运算的（识数的；计算）', '会数(numer)和算的 → 识数的、列举', '', [('numerous', '众多的')], None),
    ('analyse', 'lys', 'ana-:分开 + lys:松开', '把整团复杂问题拆散理清的「分析、解析」', '向上彻底(ana-)松开解开(lys) → 分析', '', [('analysis', '名词：分析'), ('paralyse', '肌肉完全松脱→瘫痪')], None),
    ('analysis', 'lys', 'ana-:分开 + lys:松开 + -is:名词', '对事物成分或原因的系统「分析、解析」', '拆散松解(lys)后的结果 → 分析', '', [('analyse', '动词：分析'), ('paralyse', '瘫痪')], None),
    ('paralyse', 'lys', 'para-:在旁 + lys:松开', '神经突然松垮动不了的「使瘫痪、使麻痹」', '在一旁彻底松软失灵(lys) → 瘫痪', '', [('analyse', '分析')], None),
    ('ratio', 'rat', 'rat:计算/比例 + -io:名词', '两个数字摆在一起对比算出的「比率、比例」', '源自拉丁语计算推理(rat) → 比率、比值', '', [('rational', '有理性的/合算理的')], None),
    ('rational', 'rat', 'rat:理性 + -ion:名词 + -al:形容词', '说话做事讲逻辑算得清道理的（理性的、合理的）', '符合计算理性(rat)的(-al) → 理性的、合理的', '', [('ratio', '比率'), ('irrational', '反义：不理性的')], None),
    ('irrational', 'rat', 'ir-:不 + rat:理性 + -ion:名词 + -al:形容词', '不按常理和逻辑出牌的（不理性的、荒谬的）', '不(ir-)合理性(rat)的 → 非理性的', '', [('rational', '理性的')], None),
    ('plenty', 'plen', 'plen:满 + -ty:名词', '容器装得满满当当不用发愁的（大量、充足）', '拉丁语 plenitas(满满当当) → 大量、富裕', '', [('plentiful', '形容词：丰富的'), ('complete', '填满→完成')], None),
    ('plentiful', 'plen', 'plent:满 + -iful:多…的', '物产丰饶、随处都很充足的（丰富的、充裕的）', '装满(plent)的大量状态 → 丰富的', '', [('plenty', '充足/大量')], None),
    ('ignore', 'cogn', 'i-:不 + gnor:知道', '明明看见却故意装作不知道（忽视、不顾）', '假装不(i-)认识不知道(gnor) → 忽视、忽略', '', [('ignorance', '不知道→无知'), ('recognize', '再次认识→认出')], None),
    ('ignorance', 'cogn', 'i-:不 + gnor:知道 + -ance:名词', '什么都不知道或不了解情况（无知、不知情）', '不知道不认识(gnor)的状态 → 无知', '', [('ignore', '忽视')], None),
    ('ignorant', 'cogn', 'i-:不 + gnor:知道 + -ant:形容词', '因没学过而不了解情况的（无知的、不知道的）', '不(i-)知晓(gnor)的 → 无知的', '', [('ignore', '忽视')], None),
    ('govern', 'govern', 'govern:掌舵/治理', '像船长掌舵控制船一样驾驭国家与事务（统治、管理）', '希腊语 kybernan(掌舵) → 统治、支配', '也是 cyber(网络控制论 cybernetics) 的同源词根', [('government', '治理机构→政府'), ('governor', '掌舵长官→州长/总督')], None),
    ('government', 'govern', 'govern:治理 + -ment:机构/名词', '掌管公共事务与国家的组织（政府、政体）', '执行治理(govern)的组织 → 政府', '', [('govern', '统治/管理'), ('governance', '治理方式')], None),
    ('governor', 'govern', 'govern:治理 + -or:人', '掌管一州或某机构最高事务的领导者（州长、理事）', '执行治理(govern)的人 → 州长/主管', '', [('govern', '管理')], None),
    ('governance', 'govern', 'govern:治理 + -ance:名词', '运行决策并管好整个系统的过程（治理、统治方式）', '行使治理(govern)权的过程 → 治理', '', [('govern', '管理')], None),
    ('revolt', 'volv', 're-:向后 + volt:翻转', '调转枪头翻过来抗争（反叛、起义；使反感）', '反(re-)着翻转(volt)抵制 → 反叛、反抗', '', [('revolution', '天翻地覆转一圈→革命'), ('revolve', '旋转')], None),
    ('relax', 'lax', 're-:向后 + lax:松弛', '把绷紧的神经弦放下来（放松、休息；放宽）', '彻底(re-)松开(lax)紧绷 → 放松', '', [('relaxation', '消遣放松')], None),
    ('relaxation', 'lax', 're-:向后 + lax:松弛 + -ation:名词', '工作之余卸下压力的「放松、消遣」', '彻底松开(lax)紧张的状态 → 放松、娱乐', '', [('relax', '动词：放松')], None),
]

# 去重保留最后一条（防止误写重复词条）
_gold_dedup = {}
for row in GOLD:
    _gold_dedup[row[0]] = row
GOLD = list(_gold_dedup.values())

# ---------------------------------------------------------------- 合法前缀与后缀（用于 DICT 复查和补全）
VALID_PREFIX_CORES = {
    'a', 'ab', 'abs', 'ac', 'ad', 'af', 'ag', 'al', 'ambi', 'an', 'ana', 'ante', 'anti', 'ap', 'apo', 'ar', 'as', 'at',
    'auto', 'be', 'bene', 'bi', 'cata', 'circum', 'co', 'col', 'com', 'con', 'contr', 'contra', 'contro', 'cor', 'counter',
    'de', 'di', 'dia', 'dif', 'dis', 'dys', 'e', 'ec', 'ef', 'em', 'en', 'epi', 'equi', 'eu', 'ex', 'extra', 'extro',
    'for', 'fore', 'hemi', 'hetero', 'homo', 'hyper', 'hypo', 'il', 'im', 'in', 'infra', 'inter', 'intra', 'intro', 'ir',
    'macro', 'mal', 'male', 'meta', 'micro', 'mid', 'mis', 'mono', 'multi', 'ne', 'neo', 'non',
    'ob', 'oc', 'of', 'omni', 'op', 'out', 'over', 'para', 'per', 'peri', 'poly', 'post', 'pre', 'pro', 'proto',
    're', 'retro', 'se', 'semi', 'sub', 'suc', 'suf', 'sug', 'sum', 'sup', 'super', 'supra', 'sur', 'sus',
    'syl', 'sym', 'syn', 'tele', 'trans', 'tri', 'ultra', 'un', 'under', 'uni', 'up',
}


def condense(cn, limit=8):
    if not cn:
        return ''
    s = re.sub(r'\[[^\]]*\]|【[^】]*】|<[^>]*>|（[^）]*）|\([^)]*\)', '', cn)
    for sep in ('；', ';', '，', ',', '、', '/'):
        if sep in s:
            s = s.split(sep)[0]
            break
    s = re.sub(r'[^\u4e00-\u9fffA-Za-z]', '', s).strip()
    return s[:limit]


def clean_seg_text(t):
    t = t.strip().strip('*').strip()
    t = re.sub(r'[()（）]', '', t)
    t = re.sub(r'[,，\s]+', '', t)
    return t.strip('-')


# 严格精确 allomorph -> root_id 映射（含单字根，仅做精确键查找，不做危险 startswith 模糊匹配）
ALLOMORPH_EXACT = {}
for _rid, _spec in ROOTS.items():
    for _a in _spec[5]:
        ALLOMORPH_EXACT.setdefault(_a.lower(), _rid)

# 仅在严格“词根词缀：”显式分段里允许的短/同形片段映射（避免污染子串桥接）
EXACT_SEGMENT_ALIASES = {
    'st': 'stat', 'senc': 'ess', 'present': 'ess',
    'it': 'it_go',
    'hibit': 'hab', 'pris': 'hend',
    'thesis': 'thes', 'cas': 'cid', 'cid': 'cid',
    'satis': 'sat', 'sim': 'simpl', 'ple': 'plen', 'ploy': 'plic',
    'nutr': 'nutr', 'pur': 'pur', 'quis': 'quer',
    'peri': 'peri', 'pert': 'peri', 'dom': 'dom', 'domin': 'dom',
    'doc': 'doc', 'doct': 'doc', 'crimin': 'crim',
    'cre': 'cre', 'creas': 'cre', 'mun': 'mun', 'monit': 'mon',
    'med': 'medic', 'lic': 'lic', 'licen': 'lic',
    'agr': 'agr', 'am': 'am', 'ann': 'ann', 'auth': 'auth',
    'fam': 'fam', 'fat': 'fat', 'flam': 'flam', 'flat': 'flat',
    'her': 'her', 'insul': 'insul', 'isol': 'insul', 'legis': 'leg_law',
    'machin': 'machin', 'main': 'main', 'mens': 'mens', 'merch': 'merch',
    'nounc': 'nounc', 'rap': 'rap', 'specul': 'spec', 'stru': 'struct',
    'tegr': 'tect', 'tut': 'tut', 'veget': 'veg', 'mar': 'mar', 'uni': 'uni',
    'li': 'lig', 'ly': 'lig', 'parat': 'par', 'judic': 'jud', 'cis': 'cis',
}


def resolve_segment_root(core, meaning_cn, word=''):
    """结合分段汉字释义精确消歧短词根/同形词根。"""
    cn = meaning_cn or ''
    if core in ('re', 'light'):
        return None
    if core == 'pol':
        return 'pol' if any(k in cn for k in ('城', '政', '邦', '治')) else None
    if core == 'volt':
        return 'volv' if any(k in cn for k in ('卷', '转', '翻')) else None
    if core == 'leg':
        return 'leg_law' if any(k in cn for k in ('法', '规', '律')) else 'leg'
    if core == 'dit':
        return 'don' if '给' in cn else None
    if core == 'sent':
        return 'ess' if ('存在' in cn or '呈' in cn or '在场' in cn) else 'sens'
    if core == 'man':
        if '手' in cn:
            return 'man_hand'
        if '留' in cn or '住' in cn:
            return 'main'
        return None
    if core == 'mon':
        return 'mono' if ('单' in cn or '一' in cn) else 'mon'
    if core == 'cur':
        return 'cura' if any(k in cn for k in ('医', '治', '护', '关心', '准', '安')) else 'cur'
    if core == 'med':
        return 'medi' if '中' in cn else 'medic'
    if core == 'cid':
        return 'cis' if any(k in cn for k in ('切', '杀', '裁', '决')) else 'cid'
    if core == 'par':
        return 'par_eq' if any(k in cn for k in ('平', '等', '对')) else 'par'
    if core == 'am':
        return None if '拿' in cn else 'am'
    if core in EXACT_SEGMENT_ALIASES:
        return EXACT_SEGMENT_ALIASES[core]
    return ALLOMORPH_EXACT.get(core)


def build_clue_from_parts(parts, idea='', logic='', root_entry=None, root_label='词根'):
    """生成零泄题的默写线索（不泄露单词任何字母拼写）。"""
    role_labels = []
    for p in parts:
        m = re.sub(r'[（(][^）)]*[）)]', '', p['m']).strip()
        m = m.split('，')[0].split(',')[0].strip()
        if not m or m in ('动词', '名词', '形容词', '副词', '动词词尾', '名词词尾', '形容词词尾', '副词词尾'):
            continue
        if p['k'] == 'p':
            role_labels.append(f"前缀[{m}]")
        elif p['k'] == 'r':
            role_labels.append(f"{root_label}[{m}]")
        else:
            role_labels.append(f"后缀[{m}]")
    formula = ' + '.join(role_labels[:4])
    if idea:
        return f"画面：{idea}" + (f" · {formula}" if formula else '')
    if formula:
        # 从 logic 中剥离所有英文字母和尾部机械释义，避免泄题或拼接生硬
        if logic and '→' in logic:
            mid = logic.split('→')[0]
            mid = re.sub(r'\([A-Za-z\-]+\)', '', mid)
            mid = re.sub(r'[A-Za-z\-]{2,}', '', mid).strip(' +')
            if mid and '+' not in mid and len(mid) >= 4:
                return f"构词：{formula}（{mid[:28]}）"
        return f"构词：{formula}"
    return ''


def load_all_dict_sources():
    """读取 10 本词库词条 + 严格词根词缀行 + 散文词源列表。"""
    words = {}
    raw_etym = {}
    raw_prose = defaultdict(list)
    gloss_candidates = defaultdict(list)
    # 词典简称优先级（Longman/CET4 给出最地道核心义，排在 Oxford 之先避免生僻词义抢首）
    GLOSS_ORDER = {
        'Longman_Communication_3000.json': 1,
        'CET4_T.json': 2,
        'Oxford5000.json': 3,
        'IELTS_3_T.json': 4,
    }
    NOISE_WORDS = (
        '顺势药物', '超自然', '买卖', '内弯', '鬼，幽灵', '神圣的鬼', '对定量供应', '音乐片', '电影短片', '自花授粉',
        '第二人称', '哞哞叫', '牛叫声', '入厩', '漆成白色', '变成蓝色', '染成蓝色',
    )
    PREFERRED_GLOSS = {
        'short': '短的；不足',
        'build': '建造；建立',
        'champion': '冠军；拥护',
        'musical': '音乐的；音乐剧',
        'ration': '定量配给',
        'plenty': '丰富；大量',
        'pine': '松树；思念',
        'play': '玩耍；戏剧',
        'self': '自己；自我',
        'fine': '好的；精细的',
        'single': '单一的',
        'ignore': '忽视；忽略',
        'utter': '说出；完全的',
        'power': '力量；权力',
        'steep': '陡峭的；浸泡',
        'mantle': '披风；覆盖',
        'stable': '稳定的；稳固的',
        'fashion': '时尚；方式',
        'dimension': '维度；尺寸',
        'value': '价值；重视',
        'miss': '错过；想念',
        'numerate': '识数；计算',
        'art': '艺术；美术',
        'sex': '性别；性',
        'low': '低的；低声',
        'white': '白色的；白色',
        'blue': '蓝色的；蓝色',
        'room': '房间；空间',
        'field': '田野；领域',
        'friend': '朋友；友人',
        'fire': '火；火灾',
        'horse': '马；骑兵',
        'man': '人；男人',
        'well': '好地；井',
        'out': '向外；外面',
        'off': '离开；关闭',
    }

    for fn in DICT_FILES:
        cur_p = BASE / fn
        if cur_p.exists():
            src_rank = GLOSS_ORDER.get(fn, 10)
            for item in json.loads(cur_p.read_text('utf-8')):
                w = (item.get('word') or '').strip().lower()
                if not w or not re.fullmatch(r'[a-z][a-z-]*', w):
                    continue
                rec = words.setdefault(w, {'gloss': '', 'prio': 0, 'item': item})
                rec['prio'] = max(rec['prio'], DICT_PRIORITY.get(fn, 0))
                if len(item.get('relWords', {}).get('rels') or []) > len(rec['item'].get('relWords', {}).get('rels') or []):
                    rec['item'] = item
                for idx, t in enumerate(item.get('trans') or []):
                    raw_cn = t.get('cn') or ''
                    g = condense(raw_cn)
                    if not g or any(bad in g for bad in NOISE_WORDS):
                        continue
                    freq = t.get('frequency') or 0
                    pos = (t.get('pos') or '').strip()
                    pos_pen = 1 if (pos == 'n.' and any((x.get('frequency') or 0) >= 2 and (x.get('pos') or '').startswith(('adj', 'v')) for x in (item.get('trans') or []))) and ('药物' in raw_cn or '片' in g) else 0
                    gloss_candidates[w].append((-freq, src_rank, pos_pen, idx, g))

        # 仅从备份读取“词头严格一致”的原始词根词缀行与词源散文（不修改备份）
        bak_p = BACKUP_BASE / fn
        src_p = bak_p if bak_p.exists() else cur_p
        if src_p.exists():
            for item in json.loads(src_p.read_text('utf-8')):
                w = (item.get('word') or '').strip().lower()
                if not w or not re.fullmatch(r'[a-z]+', w):
                    continue
                for e in item.get('etymology') or []:
                    t_full = (e.get('t') or '').strip()
                    t_head = re.split(r'[:：]', t_full)[0].strip().lower()
                    if t_head != w:
                        continue
                    d = (e.get('d') or '').strip()
                    if not d:
                        continue
                    if '词根词缀' in d:
                        if w not in raw_etym:
                            raw_etym[w] = d
                    elif len(d) >= 8:
                        raw_prose[w].append((t_full, d))

    for w, cands in gloss_candidates.items():
        if w in PREFERRED_GLOSS:
            words[w]['gloss'] = PREFERRED_GLOSS[w]
        elif cands:
            cands.sort(key=lambda x: x[:4])
            words[w]['gloss'] = cands[0][4]
    return words, raw_etym, raw_prose


SUFFIX_DEFAULT_MEANINGS = {
    'al': '形容词', 'ic': '形容词', 'ical': '形容词', 'ous': '形容词', 'ive': '形容词',
    'able': '可…的', 'ible': '可…的', 'ful': '充满…的', 'less': '无…的', 'ly': '副词',
    'er': '…者/物', 'or': '…者/物', 'ion': '名词', 'tion': '名词', 'ation': '名词',
    'ment': '名词', 'ness': '名词', 'ity': '名词', 'ence': '名词', 'ance': '名词',
    'ize': '使…', 'ise': '使…', 'ist': '…的人', 'ism': '…主义', 'ure': '名词',
    'age': '名词', 'y': '名词/形容词', 'ant': '形容词/人', 'ent': '形容词/人',
    'ary': '形容词/名词', 'ory': '形容词/名词', 'ing': '进行/名词', 'ed': '过去/形容词',
    'en': '使…', 'fy': '使…', 'ify': '使…', 'ate': '动词/使…',
    'ship': '身份/关系', 'hood': '状态', 'dom': '领域', 'ish': '像…的',
    'le': '动词/小词', 'ee': '受…者', 'ward': '向…', 'wise': '…地',
}


def load_dicts_and_raw_etym():
    words, raw_etym, _ = load_all_dict_sources()
    return words, raw_etym


GENERIC_CN = set('的地得了着过使让被把将对与和及或之其于以为在是有无不非可能会要该人者物东西事情性化度量状态行为动作进行一种某些这那们个给')


def cn_chars(s):
    return set(re.findall(r'[\u4e00-\u9fff]', s or '')) - GENERIC_CN


def core_trans(words, w, limit=6):
    rec = words.get(w) or {}
    trans = rec.get('item', {}).get('trans') or []
    return ' '.join((t.get('cn') or '') for t in trans[:limit])


def gloss_lock(words, w, other):
    return bool(cn_chars(core_trans(words, w)) & cn_chars(core_trans(words, other)))


COMPOUND_GENERIC_EXTRA = set('大小用合布好新多少')


def compound_cn_chars(words, w):
    return set(re.findall(r'[\u4e00-\u9fff]', core_trans(words, w, limit=3))) - GENERIC_CN - COMPOUND_GENERIC_EXTRA


def compound_lock(words, w, part):
    return bool(compound_cn_chars(words, w) & compound_cn_chars(words, part))


PART_GLOSS_OVERRIDE = {
    'in': '在内', 'on': '在上', 'up': '向上', 'off': '离开', 'out': '向外', 'by': '旁边', 'away': '离开',
    'over': '越过', 'down': '向下', 'back': '向后', 'through': '穿过', 'with': '和', 'after': '之后',
    'before': '之前', 'under': '在下', 'any': '任何', 'some': '一些', 'every': '每个', 'where': '哪里',
    'when': '何时', 'what': '什么', 'how': '怎样', 'ever': '曾经', 'self': '自己', 'one': '一',
    'body': '身体', 'thing': '事物', 'time': '时间', 'way': '道路', 'day': '白天', 'side': '边',
    'hand': '手', 'bed': '床', 'sun': '太阳', 'top': '顶部', 'site': '地点', 'web': '网',
    'mate': '伙伴', 'grand': '宏大的', 'free': '自由的', 'rise': '上升', 'room': '房间', 'field': '田野',
}


def part_gloss(words, w):
    if w in PART_GLOSS_OVERRIDE:
        return PART_GLOSS_OVERRIDE[w]
    rec = words.get(w) or {}
    for t in rec.get('item', {}).get('trans') or []:
        pos = (t.get('pos') or '').strip().lower()
        if pos.startswith(('n', 'adj', 'adv', 'prep', 'pron')):
            g = condense(t.get('cn') or '')
            if g:
                return g
    return rec.get('gloss', '')


ASSIM_PREFIXES = {'ad', 'in', 'con', 'com', 'ob', 'sub', 'ex', 'dis', 'syn', 'ab'}


def reconstruct_ok(word, parts, min_cover=0.7):
    """校验拆分出来的语素是否按顺序真实拼回原词（支持减 e/改 i/同化回溯匹配）。"""
    w_alpha = re.sub(r'[^a-z]', '', (word or '').lower())
    if not w_alpha or not parts:
        return False

    def _variants(idx, p, pos):
        core = re.sub(r'[^a-z]', '', (p.get('t') or '').lower())
        if not core:
            return []
        vs = [core]
        if len(core) >= 4 and core.endswith('e'):
            vs.append(core[:-1])
        if len(core) >= 4 and core.endswith('y'):
            vs.append(core[:-1] + 'i')
        if p.get('k') == 'p' and core in ASSIM_PREFIXES and pos + len(core) - 1 < len(w_alpha):
            assim = core[:-1] + w_alpha[pos + len(core) - 1]
            if assim not in vs:
                vs.append(assim)
        return vs

    def _dfs(idx, pos, matched):
        if idx == len(parts):
            return pos >= len(w_alpha) - 2 and matched >= min_cover * len(w_alpha)
        for v in _variants(idx, parts[idx], pos):
            if not v:
                continue
            if idx == 0:
                if w_alpha.startswith(v) and _dfs(1, len(v), matched + len(v)):
                    return True
            else:
                hit = w_alpha.find(v, pos, pos + len(v) + 2)
                if hit != -1 and _dfs(idx + 1, hit + len(v), matched + len(v)):
                    return True
        return False

    return _dfs(0, 0, 0)


AFFIX_PRE = [
    ('multi', 'multi-', '多'), ('inter', 'inter-', '间/互'), ('super', 'super-', '超'),
    ('under', 'under-', '不足/下'), ('anti', 'anti-', '反/抗'), ('over', 'over-', '过度'),
    ('semi', 'semi-', '半'), ('dis', 'dis-', '不/相反'), ('mis', 'mis-', '错/误'),
    ('non', 'non-', '非'), ('pre', 'pre-', '预先'), ('sub', 'sub-', '次/下'),
    ('out', 'out-', '超过'), ('un', 'un-', '不/非'), ('re', 're-', '再/重'),
    ('in', 'in-', '不/内'), ('im', 'im-', '不/内'), ('il', 'il-', '不'), ('ir', 'ir-', '不'),
    ('co', 'co-', '共同'), ('en', 'en-', '使…'), ('em', 'em-', '使…'),
]
AFFIX_SUF = [
    ('ation', '', '-ation', '名词'), ('ation', 'e', '-ation', '名词'),
    ('ition', '', '-ition', '名词'), ('ition', 'e', '-ition', '名词'),
    ('tion', '', '-tion', '名词'), ('tion', 'e', '-tion', '名词'),
    ('sion', '', '-sion', '名词'), ('ment', '', '-ment', '名词'),
    ('ness', '', '-ness', '名词'), ('ness', 'y_from_i', '-ness', '名词'),
    ('ity', '', '-ity', '名词'), ('ity', 'e', '-ity', '名词'),
    ('ance', '', '-ance', '名词'), ('ance', 'e', '-ance', '名词'),
    ('ence', '', '-ence', '名词'), ('ence', 'e', '-ence', '名词'),
    ('ship', '', '-ship', '关系/身份'), ('hood', '', '-hood', '时期/状态'),
    ('dom', '', '-dom', '领域/状态'), ('able', '', '-able', '可…的'),
    ('able', 'e', '-able', '可…的'), ('ible', '', '-ible', '可…的'),
    ('ible', 'e', '-ible', '可…的'), ('ful', '', '-ful', '充满…的'),
    ('ful', 'y_from_i', '-ful', '充满…的'), ('less', '', '-less', '无…的'),
    ('less', 'y_from_i', '-less', '无…的'), ('ious', '', '-ious', '形容词'),
    ('eous', '', '-eous', '形容词'), ('ous', '', '-ous', '形容词'),
    ('ous', 'e', '-ous', '形容词'), ('ical', 'ic', '-al', '形容词'),
    ('ic', '', '-ic', '形容词'), ('ive', '', '-ive', '形容词'),
    ('ive', 'e', '-ive', '形容词'), ('ish', '', '-ish', '像…的'),
    ('ist', '', '-ist', '…的人'), ('ism', '', '-ism', '…主义'),
    ('ize', '', '-ize', '使…'), ('ise', '', '-ise', '使…'),
    ('al', '', '-al', '形容词'), ('al', 'e', '-al', '形容词'),
    ('er', '', '-er', '…者/物'), ('or', '', '-or', '…者/物'),
    ('ly', '', '-ly', '副词'), ('ly', 'le', '-ly', '副词'), ('ly', 'y_from_i', '-ly', '副词'),
    ('y', '', '-y', '形容词'), ('y', 'e', '-y', '形容词'),
]
DERIV_PRE_EXTRA = [
    ('fore', 'fore-', '预先/前'), ('counter', 'counter-', '反/对'),
    ('trans', 'trans-', '穿越/转'), ('post', 'post-', '后'),
    ('mid', 'mid-', '中间'), ('up', 'up-', '向上'), ('self', 'self-', '自我'),
]
DERIV_SUF_EXTRA = [
    ('ization', 'ize', '-ation', '名词'),
    ('ability', 'able', '-ity', '名词'),
    ('ibility', 'ible', '-ity', '名词'),
    ('ically', 'ic', '-ally', '副词'),
    ('ility', 'le', '-ity', '名词'),
    ('ilize', 'le', '-ize', '使…'),
    ('ally', '', '-ally', '副词'),
    ('ward', '', '-ward', '向…'),
    ('wise', '', '-wise', '…地'),
    ('ial', 'y', '-ial', '名词'),
    ('ied', 'y', '-ed', '过去/形容词'),
    ('ier', 'y', '-er', '更…'),
    ('ing', '', '-ing', '进行/名词'),
    ('ing', 'e', '-ing', '进行/名词'),
    ('ing', 'double_cons', '-ing', '进行/名词'),
    ('ery', '', '-ery', '名词'),
    ('ure', '', '-ure', '名词'),
    ('ure', 'e', '-ure', '名词'),
    ('ed', '', '-ed', '过去/形容词'),
    ('ed', 'e', '-ed', '过去/形容词'),
    ('ed', 'double_cons', '-ed', '过去/形容词'),
    ('ee', '', '-ee', '受…者'),
    ('ion', '', '-ion', '名词'),
    ('ion', 'e', '-ion', '名词'),
    ('er', 'e', '-er', '…者/物'),
    ('or', 'e', '-or', '…者/物'),
]
DERIV_SUF_ALL = sorted(AFFIX_SUF + DERIV_SUF_EXTRA, key=lambda x: -len(x[0]))
DERIV_PRE_ALL = sorted(AFFIX_PRE + DERIV_PRE_EXTRA, key=lambda x: -len(x[0]))

COMPOUND_TAIL_BLOCK = {
    'age', 'ion', 'ions', 'ate', 'ant', 'ent', 'ure', 'ory', 'ary', 'ism', 'ist', 'ive', 'ous', 'ess',
    'let', 'lets', 'kin', 'ling', 'ship', 'hood', 'dom', 'ness', 'less', 'ful', 'able', 'ible',
    'ment', 'ity', 'ally', 'ance', 'ence', 'tion', 'sion', 'ward', 'wards', 'wise', 'ish',
    'hers', 'his', 'its', 'our', 'ours', 'late', 'tic', 'ics', 'ice',
    'for', 'and', 'but', 'nor', 'yet', 'not', 'per', 'via', 'non',
    'her', 'him', 'she', 'ton', 'lion', 'acre', 'oral', 'swear', 'rage', 'get', 'ore',
}
COMPOUND_HEAD_BLOCK = {
    'con', 'com', 'pro', 'pre', 'dis', 'mis', 'per', 'sub', 'sur', 'tab', 'emu', 'pum', 'bat', 'car',
    'for', 'and', 'but', 'nor', 'yet', 'not', 'via', 'non', 'anti', 'mid',
    'feat', 'rat', 'cot', 'washing', 'mass', 'bud', 'bar', 'cap',
}
COMPOUND_DENY = {
    'rebellion', 'massacre', 'sportswear', 'electoral', 'budget', 'barrage',
    'feather', 'cotton', 'rather', 'washington', 'capsize',
}
SHORT_PART_OK = {
    'sun', 'air', 'key', 'net', 'egg', 'war', 'bed', 'day', 'eye', 'sea', 'man', 'way', 'car', 'bus',
    'tea', 'ice', 'oil', 'gun', 'kid', 'art', 'hip', 'hop', 'web', 'top', 'box', 'pen', 'cup', 'dog',
    'cat', 'map', 'fan', 'job', 'law', 'end', 'age',
}
COMPOUND_FUNCTION_OK = {
    'any', 'some', 'every', 'where', 'when', 'what', 'how', 'ever', 'self', 'one', 'body', 'thing',
    'out', 'over', 'under', 'up', 'down', 'back', 'with', 'through', 'after', 'before', 'off', 'away',
    'fold', 'time', 'way', 'day', 'side',
}
# DENY 中误被归入 FUNCTION_STOPWORDS 的具体实词（允许作为合成词部件，其自身仍禁止被拆解）
COMPOUND_CONTENT_OK = {
    'apple', 'book', 'brother', 'child', 'children', 'city', 'cold', 'country', 'court', 'door',
    'early', 'earth', 'eye', 'family', 'father', 'field', 'finger', 'fire', 'fish', 'food', 'game',
    'garden', 'gold', 'golden', 'green', 'ground', 'group', 'half', 'hand', 'head', 'heart', 'hour',
    'house', 'land', 'last', 'late', 'letter', 'life', 'list', 'little', 'market', 'minute', 'money',
    'month', 'mother', 'night', 'page', 'paper', 'people', 'planet', 'rain', 'red', 'river', 'road',
    'rock', 'room', 'school', 'sea', 'second', 'shoulder', 'silver', 'sister', 'sleep', 'snow',
    'south', 'spring', 'street', 'sugar', 'summer', 'sun', 'table', 'town', 'tree', 'water', 'week',
    'well', 'white', 'whole', 'wife', 'wind', 'window', 'winter', 'woman', 'year',
}
COMPOUND_PART_OK = COMPOUND_FUNCTION_OK | COMPOUND_CONTENT_OK


def parse_strict_dict_line(line, word, gloss):
    """严格白名单解析 DICT 词根词缀行（宁缺毋滥）。"""
    if word in DENY or len(word) < 4:
        return None
    m0 = re.search(r'词根词缀[：:]', line)
    if not m0:
        return None
    body = line[m0.end():]
    body = re.split(r'\n|同源词', body)[0].strip()
    if '→' in body:
        head, _, tail = body.partition('→')
        logic_tail = tail.strip()
    else:
        head, logic_tail = body, ''

    segs = [s.strip() for s in head.split('+') if s.strip()]
    parts = []
    for seg in segs:
        seg = seg.strip().rstrip('。.,，')
        # 丢弃残缺或带数字角标/省略号的脏片段
        if re.search(r'[0-9¹²³…]', seg):
            return None
        pm = re.search(r'[（(]([^）)]*)[）)]', seg)
        if pm and len(re.sub(r'[A-Za-z\-\s=]', '', pm.group(1))) > 0 and len(pm.group(1)) > 6:
            continue
        m = re.search(r'[\u4e00-\u9fff]', seg)
        if not m:
            # 处理如 "-leg-法(规) + -al" 末尾未写中文名的纯后缀
            pure_lat = re.sub(r'[（(][^）)]*[）)]', '', seg).strip()
            pure_core = clean_seg_text(pure_lat).lower()
            if pure_lat.startswith('-') and not pure_lat.endswith('-') and pure_core in SUFFIX_DEFAULT_MEANINGS:
                latin, cn = pure_lat, SUFFIX_DEFAULT_MEANINGS[pure_core]
            else:
                continue
        else:
            latin = seg[:m.start()].strip()
            cn = seg[m.start():].strip()
        cn = re.sub(r'[（(].*?[）)]', '', cn).strip()
        latin = re.sub(r'[（(][^）)]*[）)]', '', latin).strip()
        if not latin or not cn:
            return None
        # 去掉纯无教学价值的单个连接元音 -e 尾巴
        if latin in ('-e', '-ue', '-i-', '-o-'):
            continue

        core = clean_seg_text(latin).lower()
        if not core or not re.fullmatch(r'[a-z]+', core):
            return None

        if latin.startswith('-') and latin.endswith('-'):
            if not resolve_segment_root(core, cn, word):
                return None
            k, disp = 'r', f'-{core}-'
        elif latin.endswith('-'):
            if core not in VALID_PREFIX_CORES:
                return None
            k, disp = 'p', f'{core}-'
        elif latin.startswith('-'):
            k, disp = 's', f'-{core}'
        else:
            # 无连字符片断：必须精确命中已知词根白名单（防 island->is+land 等假词源）
            if not resolve_segment_root(core, cn, word):
                return None
            k, disp = 'r', core

        parts.append({'t': disp, 'k': k, 'm': cn[:8]})

    if len(parts) < 2:
        return None
    if len({p['t'] for p in parts}) != len(parts):
        return None
    root_parts = [p for p in parts if p['k'] == 'r']
    if not root_parts:
        return None

    # 主词根精确匹配 ROOTS（区分同形异源词根，并支持短片段消歧）
    rid = None
    matched_core = ''
    for rp in root_parts:
        c = clean_seg_text(rp['t']).lower()
        hit_rid = resolve_segment_root(c, rp.get('m') or '', word)
        if hit_rid and hit_rid in ROOTS:
            rid = hit_rid
            matched_core = c
            break
    if not rid:
        return None

    # 校验主词根字母确实在单词里出现过（或常见同化变体），过滤张冠李戴
    allomorphs = [a.lower() for a in ROOTS[rid][5] if len(a) >= 3]
    if rid == 'ess':
        allomorphs = ['ess', 'sent', 'ent']
    if not ((matched_core and len(matched_core) >= 2 and matched_core in word) or any(a in word for a in allomorphs)):
        return None

    # 生成自然构词逻辑
    if logic_tail and len(logic_tail) >= 3 and not re.search(r'\b(re-|con-|de-)\b', logic_tail):
        logic = logic_tail[:72]
        if gloss and gloss not in logic:
            logic = f'{logic} → {gloss}'[:75]
    else:
        segs_str = ' + '.join(
            f"{p['m']}({p['t'].strip('-') if p['k']=='r' else p['t']})"
            for p in parts
        )
        logic = f'{segs_str} → {gloss}'[:75] if gloss else segs_str[:75]

    clue = build_clue_from_parts(parts, logic=logic, root_entry=ROOTS[rid])
    res = {'p': parts, 'r': rid, 'l': logic}
    if clue:
        res['clue'] = clue
    return res


def _format_open_logic(parts, gloss):
    segs_str = ' + '.join(
        f"{p['m']}({p['t'].strip('-') if p['k'] == 'r' else p['t']})"
        for p in parts
    )
    return f'{segs_str} → {gloss}'[:75] if gloss else segs_str[:75]


def _classify_open_parts(parts, alt_rids, word, gloss, words):
    """校验开放层解析产物，区分古典 ROOTS / 动态词根 dyn_ / 独立词 stem。"""
    if len(parts) < 2:
        return None
    if len({p['t'] for p in parts}) != len(parts):
        return None
    root_parts = [p for p in parts if p['k'] == 'r']
    if not root_parts:
        return None
    if not reconstruct_ok(word, parts):
        return None

    classical_rid = None
    dyn_candidates = []
    stems = []
    for rp in root_parts:
        core = clean_seg_text(rp['t']).lower()
        alt = alt_rids.get(rp['t'], '')
        hit = resolve_segment_root(core, rp.get('m') or '', word)
        if not hit and alt:
            hit = resolve_segment_root(alt, rp.get('m') or '', word)
        if hit and hit in ROOTS and not classical_rid:
            classical_rid = hit
        if core in words and core != word:
            stems.append((core, rp['m']))
        elif not hit:
            if len(core) < 3:
                return None
            dyn_candidates.append((core, rp['m']))

    logic = _format_open_logic(parts, gloss)
    if classical_rid:
        return {'mode': 'root', 'parts': parts, 'rid': classical_rid, 'logic': logic}
    if dyn_candidates:
        return {'mode': 'dyn', 'parts': parts, 'dyn': dyn_candidates, 'logic': logic}
    if stems:
        return {'mode': 'stem', 'parts': parts, 'stems': stems, 'logic': logic}
    return None


def parse_open_dict_line(line, word, gloss, words):
    """放开白名单限制解析 DICT「词根词缀：」行，结合拼写还原校验防止错位脏数据。"""
    if not line:
        return None
    m0 = re.search(r'词根词缀[：:]', line)
    if not m0:
        return None
    body = re.split(r'\n|同源词', line[m0.end():])[0].strip()
    head = body.partition('→')[0] if '→' in body else body
    segs = [s.strip() for s in head.split('+') if s.strip()]
    parts = []
    alt_rids = {}
    for seg in segs:
        seg = seg.strip().rstrip('。.,，')
        if re.search(r'[0-9¹²³…]', seg):
            return None
        pm = re.search(r'[（(]([^）)]*)[）)]', seg)
        alt_core = ''
        if pm:
            alt_m = re.search(r'-([a-z]{2,12})-', pm.group(1).lower())
            if alt_m:
                alt_core = alt_m.group(1)
            if len(re.sub(r'[A-Za-z\-\s=]', '', pm.group(1))) > 0 and len(pm.group(1)) > 6:
                continue
        m = re.search(r'[\u4e00-\u9fff]', seg)
        if not m:
            pure_lat = re.sub(r'[（(][^）)]*[）)]', '', seg).strip()
            pure_core = clean_seg_text(pure_lat).lower()
            if pure_lat.startswith('-') and not pure_lat.endswith('-') and pure_core in SUFFIX_DEFAULT_MEANINGS:
                latin, cn = pure_lat, SUFFIX_DEFAULT_MEANINGS[pure_core]
            else:
                continue
        else:
            latin = seg[:m.start()].strip()
            cn = seg[m.start():].strip()
        cn = re.sub(r'[（(].*?[）)]', '', cn).strip()
        latin = re.sub(r'[（(][^）)]*[）)]', '', latin).strip()
        if not latin or not cn:
            return None
        if latin in ('-e', '-ue', '-i-', '-o-'):
            continue
        core = clean_seg_text(latin).lower()
        if not core or not re.fullmatch(r'[a-z]+', core):
            return None

        if latin.startswith('-') and latin.endswith('-'):
            k, disp = 'r', f'-{core}-'
        elif latin.endswith('-'):
            if core not in VALID_PREFIX_CORES:
                return None
            k, disp = 'p', f'{core}-'
        elif latin.startswith('-'):
            k, disp = 's', f'-{core}'
        else:
            k, disp = 'r', core
        if alt_core and k == 'r':
            alt_rids[disp] = alt_core
        parts.append({'t': disp, 'k': k, 'm': cn[:8]})

    return _classify_open_parts(parts, alt_rids, word, gloss, words)


def parse_structure_prose(word, prose_entries, gloss, words):
    """解析散文中的「结构分析：word = a（义）+ b（义）...」。"""
    pat = re.compile(rf'结构分析[：:]\s*{re.escape(word)}\s*=\s*(.+?)(?:→|\n|$)', re.I)
    for _, d in prose_entries or []:
        if re.search(r'[0-9¹²³…]', d):
            continue
        m = pat.search(d)
        if not m:
            continue
        raw_segs = [s.strip() for s in m.group(1).split('+') if s.strip()]
        parsed_segs = []
        for seg in raw_segs:
            sm = re.match(r'^(-?[A-Za-z]+-?)\s*[（(]([^）)]+)[）)]', seg)
            if not sm:
                parsed_segs = []
                break
            tok, cn = sm.group(1).strip(), sm.group(2).strip()
            core = clean_seg_text(tok).lower()
            if not core or not re.fullmatch(r'[a-z]+', core):
                parsed_segs = []
                break
            parsed_segs.append((tok, core, cn))
        if len(parsed_segs) < 2:
            continue

        parts = []
        n = len(parsed_segs)
        ok = True
        for idx, (tok, core, raw_cn) in enumerate(parsed_segs):
            cn = re.sub(r'[（(].*?[）)]', '', raw_cn).replace('后缀', '').strip()[:8]
            if not cn:
                cn = SUFFIX_DEFAULT_MEANINGS.get(core, '词缀')
            if tok.endswith('-') and not tok.startswith('-'):
                if core not in VALID_PREFIX_CORES:
                    ok = False
                    break
                k, disp = 'p', f'{core}-'
            elif tok.startswith('-') and not tok.endswith('-'):
                k, disp = 's', f'-{core}'
            elif idx == 0 and core in VALID_PREFIX_CORES:
                k, disp = 'p', f'{core}-'
            elif idx == n - 1 and ('后缀' in raw_cn or core in SUFFIX_DEFAULT_MEANINGS):
                k, disp = 's', f'-{core}'
            else:
                k, disp = 'r', core
            parts.append({'t': disp, 'k': k, 'm': cn})
        if not ok:
            continue
        res = _classify_open_parts(parts, {}, word, gloss, words)
        if res:
            return res
    return None


def parse_prefix_root_prose(word, prose_entries, gloss, words):
    """解析散文中的「前缀..., ... 词根..., ... 后缀..., ...」。"""
    for _, d in prose_entries or []:
        if re.search(r'[0-9¹²³…]', d):
            continue
        pres = re.findall(r'前缀\s*([a-z]{1,10})-?\s*[,，、:：]\s*([^。.；;\n]+)', d, re.I)
        roots_m = re.findall(r'词根\s*([a-z]{2,15})-?\s*[,，、:：]\s*([^。.；;,\n]+)', d, re.I)
        sufs = re.findall(r'后缀\s*-?([a-z]{1,10})\s*[,，、:：]\s*([^。.；;\n]+)', d, re.I)
        if not roots_m:
            continue

        for r_raw, r_cn_raw in roots_m:
            r_core = r_raw.lower()
            r_cn = re.split(r'[，,；;]', re.sub(r'[（(].*?[）)]', '', r_cn_raw))[0].strip()[:8]
            if not r_cn:
                continue
            parts = []
            if pres:
                p_core = pres[0][0].lower()
                p_cn = re.split(r'[，,；;]', re.sub(r'[（(].*?[）)]', '', pres[0][1]))[0].strip()[:8]
                if p_core in VALID_PREFIX_CORES and p_cn:
                    parts.append({'t': f'{p_core}-', 'k': 'p', 'm': p_cn})
            parts.append({'t': r_core, 'k': 'r', 'm': r_cn})
            if sufs:
                s_core = sufs[0][0].lower()
                s_cn = re.split(r'[，,；;]', re.sub(r'[（(].*?[）)]', '', sufs[0][1]))[0].replace('后缀', '').strip()[:8]
                s_cn = s_cn or SUFFIX_DEFAULT_MEANINGS.get(s_core, '词缀')
                parts.append({'t': f'-{s_core}', 'k': 's', 'm': s_cn})
            else:
                idx = word.find(r_core)
                if idx != -1:
                    tail = word[idx + len(r_core):]
                    if tail in SUFFIX_DEFAULT_MEANINGS:
                        parts.append({'t': f'-{tail}', 'k': 's', 'm': SUFFIX_DEFAULT_MEANINGS[tail]})

            res = _classify_open_parts(parts, {}, word, gloss, words)
            if res:
                return res
    return None


def parse_pair_prose(word, prose_entries, gloss, words):
    """解析「token, 中文」成对散文，选出按序拼接重构原词的最优语素序列。"""
    tok_pat = re.compile(r'(?<![a-z])(-?[a-z]{1,15}-?)\s*[,，]\s*([\u4e00-\u9fff][\u4e00-\u9fff、…]{0,12})')
    for _, d in prose_entries or []:
        if re.search(r'[0-9¹²³…]', d):
            continue
        tokens = []
        seen_t = set()
        for raw_tok, raw_cn in tok_pat.findall(d):
            core = clean_seg_text(raw_tok).lower()
            if not core or len(core) < 2 and '-' not in raw_tok:
                continue
            cn = raw_cn.strip()[:8]
            if cn.startswith(('来自', '词源', '同源', '见')) or cn in ('词源同', '同源词'):
                continue
            if raw_tok.endswith('-') and not raw_tok.startswith('-'):
                if core not in VALID_PREFIX_CORES:
                    continue
                part = {'t': f'{core}-', 'k': 'p', 'm': cn}
            elif raw_tok.startswith('-') and not raw_tok.endswith('-'):
                part = {'t': f'-{core}', 'k': 's', 'm': cn}
            else:
                part = {'t': core, 'k': 'r', 'm': cn}
            if part['t'] not in seen_t:
                seen_t.add(part['t'])
                tokens.append(part)
            if len(tokens) >= 10:
                break

        if len(tokens) < 2:
            continue
        for size in (3, 4, 2):
            if len(tokens) < size:
                continue
            for combo in itertools.combinations(tokens, size):
                cand_parts = list(combo)
                if not any(p['k'] == 'r' for p in cand_parts):
                    continue
                if not reconstruct_ok(word, cand_parts, min_cover=0.8):
                    continue
                res = _classify_open_parts(cand_parts, {}, word, gloss, words)
                if res:
                    return res
    return None


def try_open_parsers(word, raw_line, prose_entries, gloss, words):
    for fn, arg in (
        (parse_open_dict_line, raw_line),
        (parse_structure_prose, prose_entries),
        (parse_prefix_root_prose, prose_entries),
        (parse_pair_prose, prose_entries),
    ):
        if arg:
            res = fn(arg, word, gloss, words) if fn is parse_open_dict_line else fn(word, arg, gloss, words)
            if res:
                return res
    return None


def build_wpme_book(words_pool, out_words):
    """按《英语说文解字》全书脉络与同根词族，生成 WPME_Roots.json。"""
    # 加载现有词库池的完整 Word 对象（按优先级取最丰富的音标/例句/释义）
    rich_pool = {}
    for fn in DICT_FILES:
        p = BASE / fn
        if not p.exists():
            continue
        for item in json.loads(p.read_text('utf-8')):
            w = (item.get('word') or '').strip().lower()
            if not w or w in rich_pool and len(rich_pool[w].get('sentences') or []) >= len(item.get('sentences') or []):
                continue
            rich_pool[w] = item

    # 补充书中经典核心词（即使原 10 本词库没收录），让《说文解字》词族完整连贯
    SUPPLEMENTAL_WORDS = {
        'egoist': {
            'phonetic0': 'ˈeɡəʊɪst', 'phonetic1': 'ˈiːɡoʊɪst',
            'trans': [{'pos': 'n.', 'cn': '利己主义者，自私自利者', 'frequency': 2}],
            'sentences': [{'c': 'An egoist always puts personal gain above everyone else.', 'cn': '利己主义者总是把个人利益凌驾于他人之上。'}],
        },
        'egotist': {
            'phonetic0': 'ˈeɡətɪst', 'phonetic1': 'ˈiːɡətɪst',
            'trans': [{'pos': 'n.', 'cn': '自大者，自吹自擂的人', 'frequency': 2}],
            'sentences': [{'c': 'He is such an egotist that he talks about himself all night.', 'cn': '他非常自大，整晚都在谈论自己。'}],
        },
        'egocentric': {
            'phonetic0': 'ˌeɡəʊˈsentrɪk', 'phonetic1': 'ˌiːɡoʊˈsentrɪk',
            'trans': [{'pos': 'adj.', 'cn': '自我中心的，利己的', 'frequency': 2}, {'pos': 'n.', 'cn': '自我中心者', 'frequency': 1}],
            'sentences': [{'c': 'An egocentric person rarely considers how others feel.', 'cn': '以自我为中心的人很少顾及他人感受。'}],
        },
        'egomaniac': {
            'phonetic0': 'ˌeɡəʊˈmeɪniæk', 'phonetic1': 'ˌiːɡoʊˈmeɪniæk',
            'trans': [{'pos': 'n.', 'cn': '极端利己狂，狂妄自大狂', 'frequency': 2}],
            'sentences': [{'c': 'Success turned the young actor into an arrogant egomaniac.', 'cn': '成功让这位年轻演员变成了傲慢的狂妄自大狂。'}],
        },
        'altruist': {
            'phonetic0': 'ˈæltruɪst', 'phonetic1': 'ˈæltruɪst',
            'trans': [{'pos': 'n.', 'cn': '利他主义者，无私助人者', 'frequency': 2}],
            'sentences': [{'c': 'A true altruist helps others without expecting any reward.', 'cn': '真正的利他主义者助人不求回报。'}],
        },
        'altruism': {
            'phonetic0': 'ˈæltruɪzəm', 'phonetic1': 'ˈæltruɪzəm',
            'trans': [{'pos': 'n.', 'cn': '利他主义，无私精神', 'frequency': 2}],
            'sentences': [{'c': 'Volunteering during the crisis was an act of pure altruism.', 'cn': '危机期间做志愿者是纯粹的利他之举。'}],
        },
        'altercation': {
            'phonetic0': 'ˌɔːltəˈkeɪʃn', 'phonetic1': 'ˌɔːltərˈkeɪʃn',
            'trans': [{'pos': 'n.', 'cn': '激烈争吵，口角争执', 'frequency': 2}],
            'sentences': [{'c': 'A heated altercation broke out between the two drivers.', 'cn': '两名司机之间爆发了激烈的争吵。'}],
        },
        'ambivert': {
            'phonetic0': 'ˈæmbɪvɜːt', 'phonetic1': 'ˈæmbɪvɜːrt',
            'trans': [{'pos': 'n.', 'cn': '中向性格者（兼具内向与外向特征）', 'frequency': 2}],
            'sentences': [{'c': 'Most people are ambiverts who enjoy both solitude and parties.', 'cn': '大多数人是既享受独处也喜欢聚会的中向性格者。'}],
        },
        'ambidextrous': {
            'phonetic0': 'ˌæmbɪˈdekstrəs', 'phonetic1': 'ˌæmbɪˈdekstrəs',
            'trans': [{'pos': 'adj.', 'cn': '双手同样灵巧的；极其熟练的', 'frequency': 2}],
            'sentences': [{'c': 'Being ambidextrous, she can write equally well with either hand.', 'cn': '她左右手同样灵巧，用哪只手都能写得一样好。'}],
        },
        'dexterous': {
            'phonetic0': 'ˈdekstrəs', 'phonetic1': 'ˈdekstrəs',
            'trans': [{'pos': 'adj.', 'cn': '灵巧的，熟练的，敏捷的', 'frequency': 2}],
            'sentences': [{'c': 'With dexterous fingers, the craftsman carved a tiny wooden bird.', 'cn': '工匠用灵巧的手指雕出了一只精致的木鸟。'}],
        },
        'adroit': {
            'phonetic0': 'əˈdrɔɪt', 'phonetic1': 'əˈdrɔɪt',
            'trans': [{'pos': 'adj.', 'cn': '机敏的，巧妙应付的，熟练的', 'frequency': 2}],
            'sentences': [{'c': 'She gave an adroit reply that calmed the angry crowd.', 'cn': '她给出了机敏的回应，安抚了愤怒的人群。'}],
        },
        'philanthropy': {
            'phonetic0': 'fɪˈlænθrəpi', 'phonetic1': 'fɪˈlænθrəpi',
            'trans': [{'pos': 'n.', 'cn': '慈善事业，博爱精神', 'frequency': 2}],
            'sentences': [{'c': 'The foundation is known for its philanthropy in rural education.', 'cn': '该基金会因其在乡村教育领域的慈善事业而闻名。'}],
        },
        'philanthropist': {
            'phonetic0': 'fɪˈlænθrəpɪst', 'phonetic1': 'fɪˈlænθrəpɪst',
            'trans': [{'pos': 'n.', 'cn': '慈善家，博爱主义者', 'frequency': 2}],
            'sentences': [{'c': 'The philanthropist donated millions to build public libraries.', 'cn': '这位慈善家捐赠数百万用于修建公共图书馆。'}],
        },
        'misanthrope': {
            'phonetic0': 'ˈmɪsənθrəʊp', 'phonetic1': 'ˈmɪsənθroʊp',
            'trans': [{'pos': 'n.', 'cn': '厌世者，愤世嫉俗的人', 'frequency': 2}],
            'sentences': [{'c': 'Old Scrooge lived alone like a bitter misanthrope.', 'cn': '老斯克鲁奇像一个满腹怨气的厌世者一样独居。'}],
        },
        'misogynist': {
            'phonetic0': 'mɪˈsɒdʒɪnɪst', 'phonetic1': 'mɪˈsɑːdʒɪnɪst',
            'trans': [{'pos': 'n.', 'cn': '厌女者，憎恨女性的人', 'frequency': 2}],
            'sentences': [{'c': 'His remarks revealed him to be a narrow-minded misogynist.', 'cn': '他的言论暴露出他是一个思想狭隘的厌女者。'}],
        },
        'monogamy': {
            'phonetic0': 'məˈnɒɡəmi', 'phonetic1': 'məˈnɑːɡəmi',
            'trans': [{'pos': 'n.', 'cn': '一夫一妻制，单配偶制', 'frequency': 2}],
            'sentences': [{'c': 'Monogamy is the legal marriage system in most countries.', 'cn': '一夫一妻制是大多数国家的法定婚姻制度。'}],
        },
        'bigamy': {
            'phonetic0': 'ˈbɪɡəmi', 'phonetic1': 'ˈbɪɡəmi',
            'trans': [{'pos': 'n.', 'cn': '重婚罪', 'frequency': 2}],
            'sentences': [{'c': 'Marrying a second spouse before divorcing is bigamy.', 'cn': '未离婚就另娶或另嫁构成重婚罪。'}],
        },
        'polygamy': {
            'phonetic0': 'pəˈlɪɡəmi', 'phonetic1': 'pəˈlɪɡəmi',
            'trans': [{'pos': 'n.', 'cn': '一夫多妻制，多配偶制', 'frequency': 2}],
            'sentences': [{'c': 'Anthropologists studied marriage customs including polygamy.', 'cn': '人类学家研究了包括多偶制在内的婚姻习俗。'}],
        },
        'psychiatry': {
            'phonetic0': 'saɪˈkaɪətri', 'phonetic1': 'saɪˈkaɪətri',
            'trans': [{'pos': 'n.', 'cn': '精神病学，精神科', 'frequency': 2}],
            'sentences': [{'c': 'Modern psychiatry combines medication with talk therapy.', 'cn': '现代精神医学结合药物与谈话治疗。'}],
        },
        'psychiatrist': {
            'phonetic0': 'saɪˈkaɪətrɪst', 'phonetic1': 'saɪˈkaɪətrɪst',
            'trans': [{'pos': 'n.', 'cn': '精神科医生', 'frequency': 2}],
            'sentences': [{'c': 'Only a licensed psychiatrist can prescribe psychiatric medication.', 'cn': '只有执业精神科医生才能开具精神类药物。'}],
        },
        'psychologist': {
            'phonetic0': 'saɪˈkɒlədʒɪst', 'phonetic1': 'saɪˈkɑːlədʒɪst',
            'trans': [{'pos': 'n.', 'cn': '心理学家，心理咨询师', 'frequency': 2}],
            'sentences': [{'c': 'The psychologist studied how sleep affects memory.', 'cn': '这位心理学家研究了睡眠如何影响记忆。'}],
        },
        'psychosomatic': {
            'phonetic0': 'ˌsaɪkəʊsəˈmætɪk', 'phonetic1': 'ˌsaɪkoʊsəˈmætɪk',
            'trans': [{'pos': 'adj.', 'cn': '心身的（心理诱发身体症状的）', 'frequency': 2}],
            'sentences': [{'c': 'Stress often causes psychosomatic headaches and stomach pain.', 'cn': '压力常常引发心身性的头痛和胃痛。'}],
        },
        'pediatric': {
            'phonetic0': 'ˌpiːdiˈætrɪk', 'phonetic1': 'ˌpiːdiˈætrɪk',
            'trans': [{'pos': 'adj.', 'cn': '儿科的，儿童医学的', 'frequency': 2}],
            'sentences': [{'c': 'She works as a nurse in the pediatric ward.', 'cn': '她在儿科病房担任护士。'}],
        },
        'pedagogue': {
            'phonetic0': 'ˈpedəɡɒɡ', 'phonetic1': 'ˈpedəɡɑːɡ',
            'trans': [{'pos': 'n.', 'cn': '教条的教师，迂腐的教育者', 'frequency': 2}],
            'sentences': [{'c': 'Students disliked the strict old pedagogue who never listened.', 'cn': '学生们不喜欢那个从不倾听的古板教师。'}],
        },
        'pedagogy': {
            'phonetic0': 'ˈpedəɡɒdʒi', 'phonetic1': 'ˈpedəɡɑːdʒi',
            'trans': [{'pos': 'n.', 'cn': '教育学，教学法', 'frequency': 2}],
            'sentences': [{'c': 'Interactive pedagogy encourages students to ask questions.', 'cn': '互动式教学法鼓励学生主动提问。'}],
        },
        'dermatology': {
            'phonetic0': 'ˌdɜːməˈtɒlədʒi', 'phonetic1': 'ˌdɜːrməˈtɑːlədʒi',
            'trans': [{'pos': 'n.', 'cn': '皮肤病学，皮肤科', 'frequency': 2}],
            'sentences': [{'c': 'She booked an appointment at the dermatology clinic.', 'cn': '她预约了皮肤科门诊。'}],
        },
        'ophthalmology': {
            'phonetic0': 'ˌɒfθælˈmɒlədʒi', 'phonetic1': 'ˌɑːfθælˈmɑːlədʒi',
            'trans': [{'pos': 'n.', 'cn': '眼科学，眼科', 'frequency': 2}],
            'sentences': [{'c': 'Advances in ophthalmology have saved millions from blindness.', 'cn': '眼科学的进步使数百万人免于失明。'}],
        },
        'orthopedic': {
            'phonetic0': 'ˌɔːθəˈpiːdɪk', 'phonetic1': 'ˌɔːrθəˈpiːdɪk',
            'trans': [{'pos': 'adj.', 'cn': '骨科的，矫形的', 'frequency': 2}],
            'sentences': [{'c': 'After the ski accident, he saw an orthopedic surgeon.', 'cn': '滑雪受伤后他看了骨科外科医生。'}],
        },
        'orthodontist': {
            'phonetic0': 'ˌɔːθəˈdɒntɪst', 'phonetic1': 'ˌɔːrθəˈdɑːntɪst',
            'trans': [{'pos': 'n.', 'cn': '牙齿正畸医生', 'frequency': 2}],
            'sentences': [{'c': 'The orthodontist adjusted her braces every month.', 'cn': '正畸医生每个月为她调整一次牙套。'}],
        },
        'cardiology': {
            'phonetic0': 'ˌkɑːdiˈɒlədʒi', 'phonetic1': 'ˌkɑːrdiˈɑːlədʒi',
            'trans': [{'pos': 'n.', 'cn': '心脏病学，心内科', 'frequency': 2}],
            'sentences': [{'c': 'He specialized in cardiology at a teaching hospital.', 'cn': '他在一家教学医院专攻心脏病学。'}],
        },
        'neurology': {
            'phonetic0': 'njʊəˈrɒlədʒi', 'phonetic1': 'nʊˈrɑːlədʒi',
            'trans': [{'pos': 'n.', 'cn': '神经病学，神经内科', 'frequency': 2}],
            'sentences': [{'c': 'Neurology focuses on disorders of the brain and nerves.', 'cn': '神经内科专注于研究大脑与神经系统疾病。'}],
        },
        'osteopath': {
            'phonetic0': 'ˈɒstiəpæθ', 'phonetic1': 'ˈɑːstiəpæθ',
            'trans': [{'pos': 'n.', 'cn': '整骨疗法医生', 'frequency': 2}],
            'sentences': [{'c': 'An osteopath treats back pain by manipulating joints and muscles.', 'cn': '整骨医生通过推拿关节和肌肉来治疗背痛。'}],
        },
        'podiatrist': {
            'phonetic0': 'pəˈdaɪətrɪst', 'phonetic1': 'pəˈdaɪətrɪst',
            'trans': [{'pos': 'n.', 'cn': '足病医生', 'frequency': 2}],
            'sentences': [{'c': 'Marathon runners sometimes visit a podiatrist for foot injuries.', 'cn': '马拉松跑者有时会因脚伤去看足病医生。'}],
        },
        'geriatric': {
            'phonetic0': 'ˌdʒeriˈætrɪk', 'phonetic1': 'ˌdʒeriˈætrɪk',
            'trans': [{'pos': 'adj.', 'cn': '老年医学的，高龄的', 'frequency': 2}],
            'sentences': [{'c': 'The hospital opened a new geriatric care center.', 'cn': '这家医院新开了一家老年医疗照护中心。'}],
        },
        'synchronize': {
            'phonetic0': 'ˈsɪŋkrənaɪz', 'phonetic1': 'ˈsɪŋkrənaɪz',
            'trans': [{'pos': 'v.', 'cn': '使同步，同时发生', 'frequency': 2}],
            'sentences': [{'c': 'Your phone can synchronize photos with your laptop automatically.', 'cn': '你的手机可以自动将照片与笔记本电脑同步。'}],
        },
        'anachronism': {
            'phonetic0': 'əˈnækrənɪzəm', 'phonetic1': 'əˈnækrənɪzəm',
            'trans': [{'pos': 'n.', 'cn': '时代错置，过时的人或物', 'frequency': 2}],
            'sentences': [{'c': 'A wristwatch in an ancient Roman movie is a classic anachronism.', 'cn': '古罗马电影里出现手表是典型的时代错误。'}],
        },
        'empathy': {
            'phonetic0': 'ˈempəθi', 'phonetic1': 'ˈempəθi',
            'trans': [{'pos': 'n.', 'cn': '共情，同理心，感同身受', 'frequency': 2}],
            'sentences': [{'c': 'Good leaders listen with genuine empathy.', 'cn': '优秀的倾听者与领导者会抱有真诚的同理心。'}],
        },
        'apathy': {
            'phonetic0': 'ˈæpəθi', 'phonetic1': 'ˈæpəθi',
            'trans': [{'pos': 'n.', 'cn': '冷漠，无动于衷，漠不关心', 'frequency': 2}],
            'sentences': [{'c': 'Voter apathy led to a very low turnout.', 'cn': '选民的冷漠导致投票率极低。'}],
        },
        'antipathy': {
            'phonetic0': 'ænˈtɪpəθi', 'phonetic1': 'ænˈtɪpəθi',
            'trans': [{'pos': 'n.', 'cn': '强烈反感，厌恶', 'frequency': 2}],
            'sentences': [{'c': 'She felt a deep antipathy toward dishonest politicians.', 'cn': '她对不诚实的政客抱有深深的反感。'}],
        },
        'telepathy': {
            'phonetic0': 'təˈlepəθi', 'phonetic1': 'təˈlepəθi',
            'trans': [{'pos': 'n.', 'cn': '心灵感应', 'frequency': 2}],
            'sentences': [{'c': 'Twins often joke that they communicate through telepathy.', 'cn': '双胞胎常开玩笑说他们靠心灵感应交流。'}],
        },
        'congenial': {
            'phonetic0': 'kənˈdʒiːniəl', 'phonetic1': 'kənˈdʒiːniəl',
            'trans': [{'pos': 'adj.', 'cn': '意气相投的，宜人的，舒适的', 'frequency': 2}],
            'sentences': [{'c': 'Working with congenial colleagues makes every day enjoyable.', 'cn': '与意气相投的同事共事让每一天都很愉快。'}],
        },
        'ingenious': {
            'phonetic0': 'ɪnˈdʒiːniəs', 'phonetic1': 'ɪnˈdʒiːniəs',
            'trans': [{'pos': 'adj.', 'cn': '巧妙的，极具独创性的', 'frequency': 2}],
            'sentences': [{'c': 'They came up with an ingenious solution to save water.', 'cn': '他们想出了一个巧妙的节水办法。'}],
        },
        'ingenuous': {
            'phonetic0': 'ɪnˈdʒenjuəs', 'phonetic1': 'ɪnˈdʒenjuəs',
            'trans': [{'pos': 'adj.', 'cn': '天真的，纯朴直率的，毫无城府的', 'frequency': 2}],
            'sentences': [{'c': 'His ingenuous smile made everyone trust him immediately.', 'cn': '他天真坦率的笑容让所有人立刻信任他。'}],
        },
        'egregious': {
            'phonetic0': 'ɪˈɡriːdʒəs', 'phonetic1': 'ɪˈɡriːdʒəs',
            'trans': [{'pos': 'adj.', 'cn': '极恶劣的，骇人听闻的，过分的', 'frequency': 2}],
            'sentences': [{'c': 'Copying an entire paper is an egregious academic violation.', 'cn': '抄袭整篇论文是极其恶劣的学术违规行为。'}],
        },
        'congregate': {
            'phonetic0': 'ˈkɒŋɡrɪɡeɪt', 'phonetic1': 'ˈkɑːŋɡrɪɡeɪt',
            'trans': [{'pos': 'v.', 'cn': '聚集，集合', 'frequency': 2}],
            'sentences': [{'c': 'Students tend to congregate in the square after class.', 'cn': '下课后学生们常聚集在广场上。'}],
        },
        'malicious': {
            'phonetic0': 'məˈlɪʃəs', 'phonetic1': 'məˈlɪʃəs',
            'trans': [{'pos': 'adj.', 'cn': '恶意的，存心伤害的', 'frequency': 2}],
            'sentences': [{'c': 'Malicious rumors can ruin a person’s reputation.', 'cn': '恶意的谣言会毁掉一个人的名声。'}],
        },
        'malign': {
            'phonetic0': 'məˈlaɪn', 'phonetic1': 'məˈlaɪn',
            'trans': [{'pos': 'v.', 'cn': '恶意中伤，诽谤', 'frequency': 2}, {'pos': 'adj.', 'cn': '恶性的，有害的', 'frequency': 1}],
            'sentences': [{'c': 'Don’t malign her work before you actually read it.', 'cn': '在真正读过她的作品前不要恶意贬低。'}],
        },
        'benign': {
            'phonetic0': 'bɪˈnaɪn', 'phonetic1': 'bɪˈnaɪn',
            'trans': [{'pos': 'adj.', 'cn': '良性的；和蔼温和的', 'frequency': 2}],
            'sentences': [{'c': 'Fortunately, the scan showed the tumor was benign.', 'cn': '幸运的是，扫描显示肿瘤是良性的。'}],
        },
        'magnanimous': {
            'phonetic0': 'mæɡˈnænɪməs', 'phonetic1': 'mæɡˈnænɪməs',
            'trans': [{'pos': 'adj.', 'cn': '宽宏大量的，大度的', 'frequency': 2}],
            'sentences': [{'c': 'He was magnanimous enough to forgive his rival.', 'cn': '他足够宽宏大量，原谅了自己的对手。'}],
        },
        'equanimity': {
            'phonetic0': 'ˌekwəˈnɪməti', 'phonetic1': 'ˌekwəˈnɪməti',
            'trans': [{'pos': 'n.', 'cn': '镇定，沉着，心平气和', 'frequency': 2}],
            'sentences': [{'c': 'She faced the sudden crisis with remarkable equanimity.', 'cn': '她极其沉着地面对突如其来的危机。'}],
        },
        'animosity': {
            'phonetic0': 'ˌænɪˈmɒsəti', 'phonetic1': 'ˌænɪˈmɑːsəti',
            'trans': [{'pos': 'n.', 'cn': '强烈敌意，憎恨', 'frequency': 2}],
            'sentences': [{'c': 'Years of competition created bitter animosity between them.', 'cn': '多年的竞争在他们之间结下了深深的敌意。'}],
        },
        'credulous': {
            'phonetic0': 'ˈkredjələs', 'phonetic1': 'ˈkredʒələs',
            'trans': [{'pos': 'adj.', 'cn': '轻信的，易受骗的', 'frequency': 2}],
            'sentences': [{'c': 'Advertisers often target credulous buyers with miracle claims.', 'cn': '广告商常常用神奇功效的噱头盯上轻信的买家。'}],
        },
        'incredulous': {
            'phonetic0': 'ɪnˈkredjələs', 'phonetic1': 'ɪnˈkredʒələs',
            'trans': [{'pos': 'adj.', 'cn': '怀疑的，不敢相信的', 'frequency': 2}],
            'sentences': [{'c': 'She gave him an incredulous look when he told the excuse.', 'cn': '听到他的借口，她露出了怀疑的神色。'}],
        },
        'confide': {
            'phonetic0': 'kənˈfaɪd', 'phonetic1': 'kənˈfaɪd',
            'trans': [{'pos': 'v.', 'cn': '吐露（秘密），倾诉，托付', 'frequency': 2}],
            'sentences': [{'c': 'He felt he could confide his worries to his closest friend.', 'cn': '他觉得可以把烦恼向最好的朋友倾诉。'}],
        },
        'fidelity': {
            'phonetic0': 'fɪˈdeləti', 'phonetic1': 'fɪˈdeləti',
            'trans': [{'pos': 'n.', 'cn': '忠诚，忠贞；高保真度', 'frequency': 2}],
            'sentences': [{'c': 'The translation preserves total fidelity to the original text.', 'cn': '这份译文对原文保持了高度忠实。'}],
        },
        'diffident': {
            'phonetic0': 'ˈdɪfɪdənt', 'phonetic1': 'ˈdɪfɪdənt',
            'trans': [{'pos': 'adj.', 'cn': '缺乏自信的，怯懦羞怯的', 'frequency': 2}],
            'sentences': [{'c': 'She was too diffident to speak up during the debate.', 'cn': '她过于怯懦，在辩论时不敢开口。'}],
        },
        'omnipotent': {
            'phonetic0': 'ɒmˈnɪpətənt', 'phonetic1': 'ɑːmˈnɪpətənt',
            'trans': [{'pos': 'adj.', 'cn': '全能的，无所不能的', 'frequency': 2}],
            'sentences': [{'c': 'No technology is omnipotent enough to solve every problem.', 'cn': '没有任何技术全能到可以解决一切问题。'}],
        },
        'omniscient': {
            'phonetic0': 'ɒmˈnɪsiənt', 'phonetic1': 'ɑːmˈnɪʃənt',
            'trans': [{'pos': 'adj.', 'cn': '全知的，无所不知的', 'frequency': 2}],
            'sentences': [{'c': 'The novel is told from an omniscient third-person viewpoint.', 'cn': '这部小说采用全知第三人称视角叙述。'}],
        },
        'ubiquitous': {
            'phonetic0': 'juːˈbɪkwɪtəs', 'phonetic1': 'juːˈbɪkwɪtəs',
            'trans': [{'pos': 'adj.', 'cn': '无处不在的，随处可见的', 'frequency': 2}],
            'sentences': [{'c': 'Smartphones have become ubiquitous in modern daily life.', 'cn': '智能手机在现代日常生活中已无处不在。'}],
        },
        'ephemeral': {
            'phonetic0': 'ɪˈfemərəl', 'phonetic1': 'ɪˈfemərəl',
            'trans': [{'pos': 'adj.', 'cn': '短暂的，朝生暮死的，转瞬即逝的', 'frequency': 2}],
            'sentences': [{'c': 'Social media trends are often intense but ephemeral.', 'cn': '社交媒体上的潮流往往来势汹汹却转瞬即逝。'}],
        },
        'urbane': {
            'phonetic0': 'ɜːˈbeɪn', 'phonetic1': 'ɜːrˈbeɪn',
            'trans': [{'pos': 'adj.', 'cn': '温文尔雅的，举止得体的', 'frequency': 2}],
            'sentences': [{'c': 'The host impressed guests with his urbane manners.', 'cn': '主人温文尔雅的谈吐给客人们留下了深刻印象。'}],
        },
        'equivocate': {
            'phonetic0': 'ɪˈkwɪvəkeɪt', 'phonetic1': 'ɪˈkwɪvəkeɪt',
            'trans': [{'pos': 'v.', 'cn': '模棱两可地说，含糊其辞', 'frequency': 2}],
            'sentences': [{'c': 'Stop trying to equivocate and give us a direct answer.', 'cn': '别再含糊其辞了，给我们一个直接的回答。'}],
        },
        'equivocal': {
            'phonetic0': 'ɪˈkwɪvəkl', 'phonetic1': 'ɪˈkwɪvəkl',
            'trans': [{'pos': 'adj.', 'cn': '模棱两可的，含糊不清的', 'frequency': 2}],
            'sentences': [{'c': 'The test produced equivocal results that needed rechecking.', 'cn': '这项测试得出了模棱两可的结果，需要复查。'}],
        },
        'proscribe': {
            'phonetic0': 'prəˈskraɪb', 'phonetic1': 'proʊˈskraɪb',
            'trans': [{'pos': 'v.', 'cn': '明令禁止，取缔', 'frequency': 2}],
            'sentences': [{'c': 'New regulations proscribe the use of banned chemicals.', 'cn': '新法规明令禁止使用违禁化学品。'}],
        },
        'obviate': {
            'phonetic0': 'ˈɒbvieɪt', 'phonetic1': 'ˈɑːbvieɪt',
            'trans': [{'pos': 'v.', 'cn': '消除（隐患），使不必要', 'frequency': 2}],
            'sentences': [{'c': 'Automated backups obviate the risk of losing work.', 'cn': '自动备份消除了丢失工作成果的风险。'}],
        },
        'placate': {
            'phonetic0': 'pləˈkeɪt', 'phonetic1': 'ˈpleɪkeɪt',
            'trans': [{'pos': 'v.', 'cn': '安抚，抚慰，平息怒气', 'frequency': 2}],
            'sentences': [{'c': 'They offered a full refund to placate the angry customer.', 'cn': '他们提出全额退款以安抚愤怒的顾客。'}],
        },
        'placid': {
            'phonetic0': 'ˈplæsɪd', 'phonetic1': 'ˈplæsɪd',
            'trans': [{'pos': 'adj.', 'cn': '平静的，温和安静的', 'frequency': 2}],
            'sentences': [{'c': 'The mountain lake looked placid in the morning mist.', 'cn': '晨雾中的高山湖泊显得十分平静。'}],
        },
        'tacit': {
            'phonetic0': 'ˈtæsɪt', 'phonetic1': 'ˈtæsɪt',
            'trans': [{'pos': 'adj.', 'cn': '心照不宣的，默许的，不言而喻的', 'frequency': 2}],
            'sentences': [{'c': 'There was a tacit agreement not to mention the mistake.', 'cn': '大家心照不宣地约定不再提起那个错误。'}],
        },
        'taciturn': {
            'phonetic0': 'ˈtæsɪtɜːn', 'phonetic1': 'ˈtæsɪtɜːrn',
            'trans': [{'pos': 'adj.', 'cn': '沉默寡言的，少语的', 'frequency': 2}],
            'sentences': [{'c': 'Though taciturn at work, he wrote warm letters to friends.', 'cn': '他在工作中沉默寡言，却常给朋友写温暖的信。'}],
        },
        'eloquent': {
            'phonetic0': 'ˈeləkwənt', 'phonetic1': 'ˈeləkwənt',
            'trans': [{'pos': 'adj.', 'cn': '雄辩的，有说服力的，动人的', 'frequency': 2}],
            'sentences': [{'c': 'She made an eloquent plea for protecting wetlands.', 'cn': '她为保护湿地发表了感人而有力的呼吁。'}],
        },
        'loquacious': {
            'phonetic0': 'ləˈkweɪʃəs', 'phonetic1': 'loʊˈkweɪʃəs',
            'trans': [{'pos': 'adj.', 'cn': '话多的，喋喋不休的', 'frequency': 2}],
            'sentences': [{'c': 'Our loquacious neighbor kept us chatting for an hour.', 'cn': '健谈的邻居拉着我们聊了一个小时。'}],
        },
        'colloquial': {
            'phonetic0': 'kəˈləʊkwiəl', 'phonetic1': 'kəˈloʊkwiəl',
            'trans': [{'pos': 'adj.', 'cn': '口语的，通俗会话的', 'frequency': 2}],
            'sentences': [{'c': 'Avoid colloquial slang when writing an IELTS essay.', 'cn': '写雅思作文时应避免使用口语俚语。'}],
        },
        'verbose': {
            'phonetic0': 'vɜːˈbəʊs', 'phonetic1': 'vɜːrˈboʊs',
            'trans': [{'pos': 'adj.', 'cn': '冗长的，啰嗦的，废话连篇的', 'frequency': 2}],
            'sentences': [{'c': 'His report was too verbose and could be cut in half.', 'cn': '他的报告过于冗长，完全可以删减一半。'}],
        },
        'verbatim': {
            'phonetic0': 'vɜːˈbeɪtɪm', 'phonetic1': 'vɜːrˈbeɪtɪm',
            'trans': [{'pos': 'adv.', 'cn': '逐字地，一字不差地', 'frequency': 2}, {'pos': 'adj.', 'cn': '逐字的', 'frequency': 1}],
            'sentences': [{'c': 'The journalist recorded the witness’s words verbatim.', 'cn': '记者逐字记录了目击者的陈述。'}],
        },
        'proverb': {
            'phonetic0': 'ˈprɒvɜːb', 'phonetic1': 'ˈprɑːvɜːrb',
            'trans': [{'pos': 'n.', 'cn': '谚语，格言', 'frequency': 2}],
            'sentences': [{'c': 'As the old proverb says, actions speak louder than words.', 'cn': '正如古谚所说，行动胜于空谈。'}],
        },
        'agnostic': {
            'phonetic0': 'æɡˈnɒstɪk', 'phonetic1': 'æɡˈnɑːstɪk',
            'trans': [{'pos': 'n.', 'cn': '不可知论者', 'frequency': 2}, {'pos': 'adj.', 'cn': '不可知论的；中立不绑定的', 'frequency': 1}],
            'sentences': [{'c': 'An agnostic believes ultimate truth about deities cannot be known.', 'cn': '不可知论者认为关于神明的终极真相无法被确知。'}],
        },
        'circumspect': {
            'phonetic0': 'ˈsɜːkəmspekt', 'phonetic1': 'ˈsɜːrkəmspekt',
            'trans': [{'pos': 'adj.', 'cn': '慎重的，小心谨慎的，周全的', 'frequency': 2}],
            'sentences': [{'c': 'Investors became circumspect before the interest rate decision.', 'cn': '利率决议公布前，投资者变得十分谨慎。'}],
        },
        'condone': {
            'phonetic0': 'kənˈdəʊn', 'phonetic1': 'kənˈdoʊn',
            'trans': [{'pos': 'v.', 'cn': '宽恕，纵容，容忍（错误行为）', 'frequency': 2}],
            'sentences': [{'c': 'The school cannot condone any form of cheating.', 'cn': '学校决不能纵容任何形式的作弊行为。'}],
        },
        'procrastinate': {
            'phonetic0': 'prəˈkræstɪneɪt', 'phonetic1': 'proʊˈkræstɪneɪt',
            'trans': [{'pos': 'v.', 'cn': '拖延，耽搁，磨蹭', 'frequency': 2}],
            'sentences': [{'c': 'Whenever a task feels hard, people tend to procrastinate.', 'cn': '每当任务看起来很难时，人们就容易拖延。'}],
        },
        'cognition': {
            'phonetic0': 'kɒɡˈnɪʃn', 'phonetic1': 'kɑːɡˈnɪʃn',
            'trans': [{'pos': 'n.', 'cn': '认知，认识能力', 'frequency': 2}],
            'sentences': [{'c': 'Sleep plays an essential role in memory and cognition.', 'cn': '睡眠对记忆力和认知能力起着至关重要的作用。'}],
        },
        'unpredictable': {
            'phonetic0': 'ˌʌnprɪˈdɪktəbl', 'phonetic1': 'ˌʌnprɪˈdɪktəbl',
            'trans': [{'pos': 'adj.', 'cn': '不可预测的，难以预料的', 'frequency': 2}],
            'sentences': [{'c': 'Mountain weather is notoriously unpredictable.', 'cn': '山区的天气向来变幻莫测。'}],
        },
        'audible': {
            'phonetic0': 'ˈɔːdəbl', 'phonetic1': 'ˈɔːdəbl',
            'trans': [{'pos': 'adj.', 'cn': '听得见的，可听清的', 'frequency': 2}],
            'sentences': [{'c': 'Her whisper was barely audible across the quiet room.', 'cn': '在安静的房间里，她的耳语几乎听不见。'}],
        },
        'deficient': {
            'phonetic0': 'dɪˈfɪʃnt', 'phonetic1': 'dɪˈfɪʃnt',
            'trans': [{'pos': 'adj.', 'cn': '缺乏的，不足的，有缺陷的', 'frequency': 2}],
            'sentences': [{'c': 'A diet deficient in vitamin D can weaken bones.', 'cn': '缺乏维生素 D 的饮食会让骨骼变弱。'}],
        },
        'intercept': {
            'phonetic0': 'ˌɪntəˈsept', 'phonetic1': 'ˌɪntərˈsept',
            'trans': [{'pos': 'v.', 'cn': '拦截，截获，截住', 'frequency': 2}],
            'sentences': [{'c': 'The goalkeeper jumped to intercept the pass.', 'cn': '守门员跃起截住了那记传球。'}],
        },
        'preclude': {
            'phonetic0': 'prɪˈkluːd', 'phonetic1': 'prɪˈkluːd',
            'trans': [{'pos': 'v.', 'cn': '阻止，排除（可能性），妨碍', 'frequency': 2}],
            'sentences': [{'c': 'Age alone does not preclude someone from learning a new skill.', 'cn': '仅凭年龄并不能阻止一个人学习新技能。'}],
        },
    }

    # 按《英语说文解字》书本章节顺序组织核心词族
    WPME_SEQUENCE = [
        # Session 1-3: 性格类型 (ego, alter, vert, dexter, anthrop, phil, miso, gyn, gam)
        'ego', 'egoist', 'egotist', 'egocentric', 'egomaniac',
        'altruist', 'altruism', 'altruistic', 'alter', 'alternate', 'alternative', 'alteration', 'altercation',
        'introvert', 'extrovert', 'ambivert', 'ambidextrous', 'dexterous', 'adroit', 'sinister',
        'anthropology', 'anthropologist', 'philanthropy', 'philanthropist', 'misanthrope', 'misogynist',
        'monogamy', 'bigamy', 'polygamy',
        # Session 4-13: 医疗、心灵与科学 (psych, iatr, ped, derm, ophthalm, orth, odont, card, neur, bio, geo, astr, chron, graph, scope, therm, auto)
        'psychology', 'psychologist', 'psychiatry', 'psychiatrist', 'psychosomatic',
        'pediatric', 'pedagogue', 'pedagogy', 'dermatology', 'ophthalmology', 'optometrist', 'oculist',
        'orthopedic', 'orthodontist', 'orthodox', 'cardiology', 'neurology', 'osteopath', 'podiatrist', 'geriatric',
        'biology', 'biography', 'autobiography', 'graphology', 'geography', 'geology', 'geometry',
        'astronomy', 'astrology', 'disaster', 'botany', 'zoology', 'ecology', 'sociology', 'technology',
        'chronic', 'chronology', 'synchronize', 'anachronism', 'telescope', 'microscope', 'thermometer', 'autonomy', 'symphony',
        # Session 14-17 & 28-37: 同理、品格与信任 (path, not, gen, greg, bene, mal, magn, anim, cred, fid, omni, urb)
        'sympathy', 'empathy', 'apathy', 'antipathy', 'telepathy', 'pathology',
        'notorious', 'notoriety', 'congenial', 'indigenous', 'ingenious', 'ingenuous',
        'gregarious', 'egregious', 'congregate', 'segregate',
        'benevolent', 'malevolent', 'beneficial', 'malicious', 'benign', 'malign',
        'magnanimous', 'unanimous', 'equanimity', 'animosity',
        'credible', 'credulous', 'incredible', 'incredulous', 'credential',
        'confide', 'confident', 'confidential', 'fidelity', 'diffident',
        'omnipotent', 'omniscient', 'ubiquitous', 'ephemeral', 'urban', 'suburban', 'urbane',
        # Session 19-27: 行为与言语 (par, voc, scrib, vi, don, plac, cras, milit, tacit, loqu, verb, dict, cogn)
        'disparage', 'equivocate', 'equivocal', 'ambiguous',
        'proscribe', 'prescribe', 'subscribe', 'describe', 'inscribe', 'transcribe', 'manuscript',
        'obviate', 'obvious', 'deviate', 'previous', 'trivial',
        'condone', 'placate', 'placid', 'procrastinate', 'militant',
        'tacit', 'taciturn', 'eloquent', 'loquacious', 'colloquial', 'verbose', 'verbatim', 'proverb',
        'predict', 'contradict', 'verdict', 'dictate', 'indicate', 'addict', 'dedicate', 'unpredictable',
        'recognize', 'cognition', 'diagnosis', 'agnostic',
        # 高频学术词根串记：看、引、带、折、送、放、拿、持、走、立、推、解、呼、传
        'perspective', 'inspect', 'respect', 'suspect', 'prospect', 'retrospect', 'aspect', 'expect', 'spectacle', 'specimen', 'circumspect',
        'education', 'produce', 'reduce', 'introduce', 'induce', 'deduce', 'conduct',
        'transfer', 'refer', 'prefer', 'differ', 'offer', 'suffer', 'confer', 'infer',
        'imply', 'explicit', 'implicit', 'apply', 'comply', 'complicate', 'duplicate', 'complex',
        'transmit', 'submit', 'permit', 'admit', 'commit', 'committee', 'emit', 'omit', 'dismiss', 'commission',
        'compose', 'component', 'expose', 'impose', 'oppose', 'propose', 'suppose', 'dispose', 'deposit',
        'accept', 'concept', 'except', 'intercept', 'perceive', 'receive', 'deceive', 'conceive', 'participate', 'anticipate', 'comprehend',
        'contain', 'maintain', 'obtain', 'retain', 'sustain', 'entertain', 'continue', 'continent',
        'prevent', 'invent', 'convention', 'intervene', 'revenue', 'avenue',
        'proceed', 'succeed', 'exceed', 'precede', 'concede', 'access', 'process', 'necessary',
        'assist', 'consist', 'exist', 'insist', 'persist', 'resist', 'constitute', 'institute', 'substitute', 'stable', 'circumstance',
        'solve', 'resolve', 'dissolve', 'absolute', 'inspire', 'aspire', 'expire',
        'contribute', 'distribute', 'attribute', 'tribute', 'evolve', 'involve', 'revolve', 'volume',
        'vital', 'survive', 'revive', 'vivid',
        'audible', 'deficient', 'preclude',
    ]

    book_words = []
    seen = set()
    for w in WPME_SEQUENCE:
        if w in seen:
            continue
        seen.add(w)
        base_item = rich_pool.get(w)
        supp = SUPPLEMENTAL_WORDS.get(w)
        if base_item:
            item = dict(base_item)
            # 补充缺失音标/例句
            if supp:
                if not item.get('phonetic0'):
                    item['phonetic0'] = supp.get('phonetic0', '')
                if not item.get('phonetic1'):
                    item['phonetic1'] = supp.get('phonetic1', '')
                if not item.get('sentences'):
                    item['sentences'] = supp.get('sentences', [])
                if not item.get('trans'):
                    item['trans'] = supp.get('trans', [])
            book_words.append(item)
        elif supp:
            book_words.append({
                'word': w,
                'phonetic0': supp.get('phonetic0', ''),
                'phonetic1': supp.get('phonetic1', ''),
                'trans': supp.get('trans', []),
                'sentences': supp.get('sentences', []),
                'phrases': [],
                'synos': [],
                'relWords': {'root': '', 'rels': []},
                'etymology': [],
            })

    WPME_BOOK_OUT.write_text(json.dumps(book_words, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    return book_words


def clean_prose_origin(word, prose_entries, gloss=''):
    """从备份散文词源中提炼干净的一句话溯源摘要与核心画面（绝不留乱码或纯释义抄录）。"""
    if not prose_entries:
        return '', ''
    best_score = -999
    best_logic = ''
    best_idea = ''
    bad_markers = ('词源有争议', '词源不详', '不详', '无从考证', '略)', '词根词缀', '¹', '²', '³')
    origin_prefixes = ('来自', '源于', '来源于', '源自', '本义', '原指', '最初', '古罗马', '古希腊')
    for t_full, d in prose_entries:
        if any(m in d for m in bad_markers) and '同源' not in d:
            continue
        cleaned = re.sub(r'^发音释义：[^\n]*\n?', '', d).strip()
        cleaned = re.sub(r'\[[^\]]*\]', '', cleaned).strip()
        # 优先取题注里的“（中文）：画面故事”（排除“词义1；词义2；...”纯释义罗列）
        t_sub = ''
        if ':' in t_full or '：' in t_full:
            parts_t = re.split(r'[:：]', t_full)
            raw_tail = '：'.join(parts_t[1:]).strip()
            has_story_prefix = bool(re.match(r'^（[^）]{1,12}）[：:]', raw_tail))
            tail_t = re.sub(r'^（[^）]{1,12}）[：:]?', '', raw_tail).strip()
            sense_sep_count = tail_t.count('；') + tail_t.count(';') + tail_t.count('，') + tail_t.count(',')
            if (
                len(tail_t) >= 6
                and (has_story_prefix or sense_sep_count <= 1)
                and not tail_t.startswith(('(', '（'))
                and re.search(r'[\u4e00-\u9fff]', tail_t)
                and not any(b in tail_t for b in bad_markers)
            ):
                t_sub = tail_t[:42]

        # 从各句里挑选真正讲来源/本义的一句（跳过纯释义列表如“(一)套，(一)副”）
        clauses = [c.strip() for c in re.split(r'[。\n；;]', cleaned) if c.strip()]
        chosen = ''
        chosen_origin = ''
        for cl in clauses:
            if any(b in cl for b in bad_markers):
                continue
            cl = re.sub(r'^词源解释[：:]\s*', '', cl).strip()
            if not re.search(r'[\u4e00-\u9fff]{3,}', cl):
                continue
            if cl.startswith(origin_prefixes) or any(k in cl for k in ('来自', '源于', '来源于', '源自', '本义', '原指')):
                chosen_origin = cl
                break
            if not chosen and not re.match(r'^[(（][一二三四五六七八九十]+[)）]', cl):
                chosen = cl
        pick = chosen_origin or chosen
        if not pick and not t_sub:
            continue
        score = 0
        if t_sub:
            score += 4
        if chosen_origin:
            score += 4
        elif any(k in pick for k in ('拉丁', '希腊', '法语', '古英语', '词根', '前缀', '同源')):
            score += 2
        if len(pick) >= 10:
            score += 1
        if 'PIE' in pick or '*' in pick:
            score -= 2
        if score > best_score:
            best_score = score
            summary = pick[:58].rstrip('，,、') if pick else t_sub
            if t_sub and len(t_sub) >= 6 and t_sub not in summary:
                summary = f'{t_sub}；{summary}'[:62]
            if gloss and gloss not in summary:
                summary = f'{summary} → {gloss}'
            best_logic = summary[:75]
            best_idea = t_sub[:50] if t_sub else ''
    return best_logic, best_idea


def extract_direct_cognates(word, prose_entries, words, rel_neighbors):
    """从散文词源中提取非 PIE/非否定的直接同源词，结合同干 relWords 补齐。"""
    direct = []
    seen = {word}
    deny_context = ('PIE', '原始印欧', '印欧语', '*', '无关', '截然不同', '并非', '区别')
    for _, d in prose_entries or []:
        clauses = re.split(r'[。\n；;]', d)
        for cl in clauses:
            if any(bad in cl for bad in deny_context) and '同源词：' not in cl:
                continue
            for m in re.finditer(r'(?:同源词|词源同|同根词)[：:\s]*([A-Za-z,\s/、]{3,40})', cl):
                for tok in re.findall(r'\b[a-z]{3,20}\b', m.group(1).lower()):
                    if tok not in seen and tok in words and tok not in HARD_TRAPS and tok not in FUNCTION_STOPWORDS:
                        seen.add(tok)
                        direct.append((1, tok))
    for sib in sorted(rel_neighbors.get(word, ())):
        if sib not in seen and sib in words and sib not in HARD_TRAPS:
            if len(os.path.commonprefix([word, sib])) >= 3:
                seen.add(sib)
                direct.append((0, sib))
    return direct


def select_family_members(scored_words, words, limit=12):
    """按得分去屈折去重组装词族 pill 列表；小词族(<5)再兜底补入重要派生词防单枪匹马。"""
    picked, seen_base, seen_words, deferred = [], set(), set(), []
    for score_tuple, w in scored_words:
        rec = words.get(w)
        if not rec or not rec['gloss']:
            continue
        base = re.sub(r'(ations?|itions?|ions?|ingly|edly|ally|ing|ed|es|s|ly|ness|ment)$', '', w)
        if base in seen_base and w != base:
            deferred.append((w, rec['gloss'][:8]))
            continue
        seen_base.add(base)
        seen_words.add(w)
        picked.append({'w': w, 'c': rec['gloss'][:8]})
        if len(picked) >= limit:
            break
    if len(picked) < min(5, limit):
        for w, g in deferred:
            if w in seen_words or w.endswith(('s', 'ed', 'ing')):
                continue
            seen_words.add(w)
            picked.append({'w': w, 'c': g})
            if len(picked) >= min(5, limit):
                break
    return picked


def build_rel_neighbors(words):
    """基于词典自带 relWords 构建去噪双向同族图。"""
    rel_neighbors = defaultdict(set)
    for w, rec in words.items():
        if w in HARD_TRAPS or len(w) < 3:
            continue
        rw = rec.get('item', {}).get('relWords') or {}
        cands = []
        rroot = (rw.get('root') or '').strip().lower()
        if rroot:
            cands.append(rroot)
        for grp in rw.get('rels') or []:
            for item_w in grp.get('words') or []:
                cw = (item_w.get('c') or '').strip().lower()
                if cw:
                    cands.append(cw)
        for cw in cands:
            if cw != w and len(cw) >= 3 and cw in words and cw not in HARD_TRAPS:
                rel_neighbors[w].add(cw)
                rel_neighbors[cw].add(w)
    return rel_neighbors


def build(print_samples=False):
    # 先读取 10 本现有词库与备份原始词根行 / 词源散文
    words, raw_etym, raw_prose = load_all_dict_sources()
    out_words = {}
    families_out = {}
    stats = defaultdict(int)

    # 先构建 WPME_Roots.json，再把它也纳入 words 索引池，确保所有词族和对比词都能 100% 查到
    wpme_book = build_wpme_book(words, out_words)
    for item in wpme_book:
        w = (item.get('word') or '').strip().lower()
        if not w:
            continue
        rec = words.setdefault(w, {'gloss': '', 'prio': 0, 'item': item})
        rec['prio'] = max(rec['prio'], DICT_PRIORITY['WPME_Roots.json'])
        if not rec['gloss']:
            trans = sorted(item.get('trans') or [], key=lambda x: -(x.get('frequency') or 0))
            for t in trans:
                g = condense(t.get('cn') or '')
                if g:
                    rec['gloss'] = g
                    break

    # Layer 1: GOLD《英语说文解字》精讲词条（不依赖易错自动猜测）
    for word, rid, spec, idea, logic, note, cmp_list, r2 in GOLD:
        if word not in words:
            stats['gold_missing'] += 1
            continue
        parts = []
        for seg in spec.split('+'):
            seg = seg.strip()
            latin, _, cn = seg.partition(':')
            latin, cn = latin.strip(), cn.strip()
            if not latin or not cn:
                continue
            if latin.endswith('-') and not latin.startswith('-'):
                k = 'p'
            elif latin.startswith('-') and latin.endswith('-'):
                k = 'r'
            elif latin.startswith('-'):
                k = 's'
            else:
                k = 'r'
            parts.append({'t': latin, 'k': k, 'm': cn})
        if not parts:
            continue

        entry = {'p': parts}
        if rid and rid in ROOTS:
            entry['r'] = rid
        if r2 and r2 in ROOTS:
            entry['r2'] = r2
        if idea:
            entry['idea'] = idea[:60]
        if logic:
            entry['l'] = logic[:75]
        if note:
            entry['n'] = note[:90]
        valid_cmp = [{'w': cw, 'diff': diff} for cw, diff in (cmp_list or []) if cw in words and cw != word]
        if valid_cmp:
            entry['cmp'] = valid_cmp[:3]
        clue = build_clue_from_parts(parts, idea=idea, logic=logic, root_entry=ROOTS.get(rid))
        if clue:
            entry['clue'] = clue[:80]
        out_words[word] = entry
        stats['gold'] += 1

    # Layer 2: STRICT DICT（严格词头对齐 + ROOTS ALLOMORPH 白名单校验，绝不引入假词源）
    for word, rec in words.items():
        if word in out_words:
            continue
        raw_line = raw_etym.get(word)
        if not raw_line:
            stats['no_raw_etym'] += 1
            continue
        parsed = parse_strict_dict_line(raw_line, word, rec['gloss'])
        if not parsed:
            stats['dict_skip'] += 1
            continue
        out_words[word] = parsed
        stats['dict'] += 1

    # Layer 2b: OPEN 开放词根（放开白名单 + 散文结构/词根解析 + 拼写还原校验）
    dyn_meanings = defaultdict(Counter)
    dyn_entries = []
    open_stem_hits = {}
    sample_buckets = defaultdict(list)
    for word, rec in words.items():
        if word in out_words or word in HARD_TRAPS or word in FUNCTION_STOPWORDS or len(word) < 4:
            continue
        if not re.fullmatch(r'[a-z]+', word):
            continue
        res = try_open_parsers(word, raw_etym.get(word), raw_prose.get(word), rec['gloss'], words)
        if not res:
            continue
        mode = res['mode']
        parts = res['parts']
        logic = res['logic']
        if mode == 'root':
            entry = {'p': parts, 'r': res['rid'], 'l': logic}
            clue = build_clue_from_parts(parts, logic=logic, root_entry=ROOTS.get(res['rid']))
            if clue:
                entry['clue'] = clue[:80]
            out_words[word] = entry
            stats['open_root'] += 1
            sample_buckets['open_root'].append(word)
        elif mode == 'dyn':
            picked_dyn = None
            for d_core, d_cn in res['dyn']:
                if d_core not in ALLOMORPH_EXACT and len(d_core) >= 3:
                    picked_dyn = (d_core, d_cn)
                    break
            if picked_dyn:
                d_core, d_cn = picked_dyn
                dyn_meanings[d_core][d_cn] += 1
                rid = f'dyn_{d_core}'
                entry = {'p': parts, 'r': rid, 'l': logic}
                clue = build_clue_from_parts(parts, logic=logic)
                if clue:
                    entry['clue'] = clue[:80]
                out_words[word] = entry
                dyn_entries.append((word, d_core))
                stats['open_dyn'] += 1
                sample_buckets['dyn'].append(word)
            elif any(clean_seg_text(p['t']).lower() in words for p in parts if p['k'] == 'r'):
                open_stem_hits[word] = {
                    'parts': parts,
                    'stems': [(clean_seg_text(p['t']).lower(), p['m']) for p in parts if p['k'] == 'r' and clean_seg_text(p['t']).lower() in words],
                    'logic': logic,
                }
        elif mode == 'stem':
            open_stem_hits[word] = res

    # 动态词根注册进 ROOTS（仅在循环结束后补充，供后续 Layer 3 BRIDGE、词族与 verify 统一消费）
    for d_core, cnt in dyn_meanings.items():
        if d_core in ALLOMORPH_EXACT or len(d_core) < 3:
            continue
        top_cn = cnt.most_common(1)[0][0][:8]
        ROOTS[f'dyn_{d_core}'] = (f'-{d_core}-', '', top_cn, '', '', [d_core])

    # ---- 为 WPME 主题词绑定 th 字段 ----
    word_theme = {}
    for tid, (_, _, members) in WPME_THEMES.items():
        for mw in members:
            word_theme.setdefault(mw, tid)
    for word, tid in word_theme.items():
        if word in out_words:
            out_words[word]['th'] = tid

    # ---- Layer 3: 安全派生词桥接（支持后缀 + 前缀两轮桥接，让派生词命中核心词族）----
    def _root_hit(w, rid):
        if not rid or rid not in ROOTS:
            return False
        allos = [a.lower() for a in ROOTS[rid][5] if len(a) >= 3 or rid in ('ag', 'vi', 'eu')]
        if rid == 'ess':
            allos = ['ess', 'sent']
        return any(a in w for a in allos)

    def _suffix_candidates(w):
        out = []
        rules = [
            ('ological', 'ology', '-ological', '…学的'),
            ('ologist', 'ology', '-ologist', '…学者'),
            ('ographical', 'ography', '-ographical', '…学的'),
            ('ographic', 'ography', '-ographic', '…的'),
            ('ability', 'able', '-ity', '名词'),
            ('ibility', 'ible', '-ity', '名词'),
            ('ational', 'ate', '-al', '形容词'),
            ('ationally', 'ate', '-ly', '副词'),
            ('ation', '', '-ation', '名词'),
            ('ation', 'e', '-ation', '名词'),
            ('ition', '', '-ition', '名词'),
            ('ition', 'e', '-ition', '名词'),
            ('tion', '', '-tion', '名词'),
            ('tion', 'e', '-tion', '名词'),
            ('sion', '', '-sion', '名词'),
            ('ion', '', '-ion', '名词'),
            ('ion', 'e', '-ion', '名词'),
            ('etical', 'y', '-etic', '形容词'),
            ('etic', 'y', '-etic', '形容词'),
            ('istical', 'ist', '-ical', '形容词'),
            ('istic', 'ist', '-ic', '形容词'),
            ('ically', 'ic', '-ally', '副词'),
            ('ical', '', '-ical', '形容词'),
            ('ic', '', '-ic', '形容词'),
            ('ic', 'y', '-ic', '形容词'),
            ('ious', '', '-ious', '形容词'),
            ('eous', '', '-eous', '形容词'),
            ('ous', '', '-ous', '形容词'),
            ('ous', 'e', '-ous', '形容词'),
            ('able', '', '-able', '可…的'),
            ('able', 'e', '-able', '可…的'),
            ('ible', '', '-ible', '可…的'),
            ('ible', 'e', '-ible', '可…的'),
            ('ative', '', '-ative', '形容词'),
            ('ive', '', '-ive', '形容词'),
            ('ive', 'e', '-ive', '形容词'),
            ('ment', '', '-ment', '名词'),
            ('ness', '', '-ness', '名词'),
            ('ity', '', '-ity', '名词'),
            ('ity', 'e', '-ity', '名词'),
            ('ance', '', '-ance', '名词'),
            ('ance', 'e', '-ance', '名词'),
            ('ence', '', '-ence', '名词'),
            ('ence', 'e', '-ence', '名词'),
            ('acy', 'ate', '-acy', '名词'),
            ('ary', '', '-ary', '形容词/名词'),
            ('ory', '', '-ory', '形容词/名词'),
            ('ist', '', '-ist', '…的人'),
            ('ist', 'y', '-ist', '…的人'),
            ('ism', '', '-ism', '…主义'),
            ('ism', 'y', '-ism', '…主义'),
            ('ize', '', '-ize', '使…'),
            ('ise', '', '-ise', '使…'),
            ('ful', '', '-ful', '形容词'),
            ('less', '', '-less', '无…的'),
            ('al', '', '-al', '形容词'),
            ('al', 'e', '-al', '形容词'),
            ('or', '', '-or', '…者/物'),
            ('er', '', '-er', '…者/物'),
            ('ly', '', '-ly', '副词'),
            ('ed', '', '-ed', '过去/形容词'),
            ('ed', 'e', '-ed', '过去/形容词'),
            ('ing', '', '-ing', '进行/名词'),
            ('ing', 'e', '-ing', '进行/名词'),
        ]
        for suf, rep, disp_suf, mean in rules:
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                out.append((w[:-len(suf)] + rep, disp_suf, mean))
        return out

    def _prefix_candidates(w):
        out = []
        prefixes = [
            ('multi', 'multi-', '多'), ('inter', 'inter-', '间/互'), ('super', 'super-', '超'),
            ('under', 'under-', '不足/下'), ('anti', 'anti-', '反/抗'), ('over', 'over-', '过度'),
            ('semi', 'semi-', '半'), ('dis', 'dis-', '不/相反'), ('mis', 'mis-', '错/误'),
            ('non', 'non-', '非'), ('pre', 'pre-', '预先'), ('sub', 'sub-', '次/下'),
            ('out', 'out-', '超过'), ('un', 'un-', '不/非'), ('re', 're-', '再/重'),
            ('in', 'in-', '不/内'), ('im', 'im-', '不/内'), ('il', 'il-', '不'), ('ir', 'ir-', '不'),
        ]
        for pre, disp_pre, mean in prefixes:
            if w.startswith(pre) and len(w) - len(pre) >= 4:
                out.append((w[len(pre):], disp_pre, mean))
        return out

    def _find_bridge_anchor(w, allow_derived_anchor=False):
        # 1) 后缀剥离
        for cand, disp_suf, suf_mean in _suffix_candidates(w):
            anchor = out_words.get(cand)
            if anchor and (allow_derived_anchor or 'base' not in anchor) and _root_hit(w, anchor.get('r')):
                return anchor.get('base', cand) if allow_derived_anchor else cand, anchor, '', '', disp_suf, suf_mean
        # 2) 前缀剥离
        for cand, disp_pre, pre_mean in _prefix_candidates(w):
            anchor = out_words.get(cand)
            if anchor and (allow_derived_anchor or 'base' not in anchor) and _root_hit(w, anchor.get('r')):
                return anchor.get('base', cand) if allow_derived_anchor else cand, anchor, disp_pre, pre_mean, '', ''
        # 3) relWords 关联定位
        rec = words.get(w)
        rw = (rec or {}).get('item', {}).get('relWords') or {}
        cands = []
        rroot = (rw.get('root') or '').strip().lower()
        if rroot:
            cands.append(rroot)
        for grp in rw.get('rels') or []:
            for item_w in grp.get('words') or []:
                cw = (item_w.get('c') or '').strip().lower()
                if cw:
                    cands.append(cw)
        for cand in cands:
            anchor = out_words.get(cand)
            if not anchor or (not allow_derived_anchor and 'base' in anchor):
                continue
            rid = anchor.get('r')
            if not _root_hit(w, rid):
                continue
            prefix_len = len(os.path.commonprefix([w, cand]))
            if prefix_len >= 4 or (len(cand) >= 3 and w.startswith(cand)):
                return anchor.get('base', cand) if allow_derived_anchor else cand, anchor, '', '', '', ''
        return None

    for allow_hop2 in (False, True):
        for word, rec in words.items():
            if word in out_words or word in DENY or len(word) < 4:
                continue
            hit = _find_bridge_anchor(word, allow_derived_anchor=allow_hop2)
            if not hit:
                continue
            base_word, anchor_entry, disp_pre, pre_mean, disp_suf, suf_mean = hit
            rid = anchor_entry.get('r')
            parts = [dict(p) for p in anchor_entry['p']]
            if disp_pre and parts[0].get('t') != disp_pre:
                parts.insert(0, {'t': disp_pre, 'k': 'p', 'm': pre_mean})
            if disp_suf and parts[-1].get('t') != disp_suf:
                if parts[-1]['k'] == 's':
                    parts[-1] = {'t': disp_suf, 'k': 's', 'm': suf_mean}
                else:
                    parts.append({'t': disp_suf, 'k': 's', 'm': suf_mean})

            if rid and rid.startswith('dyn_') and not reconstruct_ok(word, parts):
                continue

            base_gloss = words.get(base_word, {}).get('gloss', '')
            gloss = rec.get('gloss', '')
            base_tag = f'{base_word}({base_gloss})' if base_gloss else base_word
            logic = f'由核心词 {base_tag} 派生'
            if gloss:
                logic = f'{logic} → {gloss}'

            derived = {
                'p': parts,
                'r': rid,
                'base': base_word,
                'l': logic[:75],
            }
            if anchor_entry.get('r2'):
                derived['r2'] = anchor_entry['r2']
            if anchor_entry.get('idea'):
                derived['idea'] = anchor_entry['idea']
            if anchor_entry.get('cmp'):
                derived_cmp = [c for c in anchor_entry['cmp'] if c['w'] != word][:3]
                if derived_cmp:
                    derived['cmp'] = derived_cmp
            clue = build_clue_from_parts(parts, idea=derived.get('idea', ''), logic='', root_entry=ROOTS.get(rid))
            if clue:
                derived['clue'] = clue[:80]
            out_words[word] = derived
            stats['bridge'] += 1

    # ---- 构建主题索引 + 双向词族图（用于 Track 2 同源词与 Track 3 词族衍生）----
    word_theme = {}
    for tid, (_, _, members) in WPME_THEMES.items():
        for mw in members:
            word_theme.setdefault(mw, tid)
    rel_neighbors = build_rel_neighbors(words)

    # ---- Track 3: relWords 与英语前缀/后缀双锁验证的「词族衍生」（先于散文，让派生词拿到真实语素拆解）----
    prose_tokens = {}
    for w, entries in raw_prose.items():
        toks = set()
        txt = ' '.join(d for _, d in entries).lower()
        for tok in re.findall(r'\b[a-z]{3,20}\b', txt):
            toks.add(tok)
        prose_tokens[w] = (toks, txt)

    def _find_affix_parent(w):
        if len(w) < 5 or w in HARD_TRAPS or w in FUNCTION_STOPWORDS:
            return None
        ptoks, ptxt = prose_tokens.get(w, (set(), ''))
        native_prose_ok = bool(ptxt) and not any(x in ptxt for x in ('拉丁', '希腊', '词根', '古法语'))
        # 后缀优先
        for suf, rep, disp_suf, mean in AFFIX_SUF:
            if not w.endswith(suf) or (suf == 'y' and w.endswith('ly')):
                continue
            raw_stem = w[:-len(suf)]
            if rep == 'y_from_i':
                if not raw_stem.endswith('i') or len(raw_stem) < 3:
                    continue
                cand = raw_stem[:-1] + 'y'
            else:
                cand = raw_stem + rep
            min_len = 4 if len(suf) <= 2 else 3
            if cand == w or len(cand) < min_len or cand not in words or cand in HARD_TRAPS:
                continue
            in_rel = cand in rel_neighbors.get(w, ())
            in_etym = native_prose_ok and (cand in ptoks) and (suf in ptxt or '后缀' in ptxt or '词缀' in ptxt)
            if in_rel or in_etym:
                return cand, 's', disp_suf, mean
        # 前缀剥离
        for pre, disp_pre, mean in AFFIX_PRE:
            if not w.startswith(pre):
                continue
            cand = w[len(pre):]
            if cand == w or len(cand) < 4 or cand not in words or cand in HARD_TRAPS:
                continue
            in_rel = cand in rel_neighbors.get(w, ())
            in_etym = native_prose_ok and (cand in ptoks) and (pre in ptxt or '前缀' in ptxt)
            if in_rel or in_etym:
                return cand, 'p', disp_pre, mean
        return None

    direct_affix = {}
    for w in words:
        if w in HARD_TRAPS or w in FUNCTION_STOPWORDS:
            continue
        hit = _find_affix_parent(w)
        if hit:
            direct_affix[w] = hit

    # 折叠二级派生链 (e.g. unhappily -> unhappy -> happy) 到规范核心词干 hub
    hub_groups = defaultdict(set)
    word_to_hub = {}
    for w, (parent, kind, disp, mean) in direct_affix.items():
        hub = parent
        steps = 0
        while hub in direct_affix and steps < 3:
            nxt = direct_affix[hub][0]
            if nxt == hub or nxt in HARD_TRAPS:
                break
            hub = nxt
            steps += 1
        word_to_hub[w] = (hub, parent, kind, disp, mean)
        hub_groups[hub].add(w)
        if hub not in HARD_TRAPS:
            hub_groups[hub].add(hub)
        if len(hub) >= 4:
            for sib in rel_neighbors.get(hub, ()):
                if len(sib) >= 4 and sib not in HARD_TRAPS and sib.startswith(hub):
                    hub_groups[hub].add(sib)

    for hub, members in hub_groups.items():
        if len(members) < 2:
            continue
        scored = [((1 if m == hub else 0, words[m]['prio'], -len(m)), m) for m in members if m in words and m not in HARD_TRAPS]
        scored.sort(key=lambda x: x[0], reverse=True)
        fam_list = select_family_members(scored, words, limit=12)
        if len(fam_list) < 2:
            continue
        hub_gloss = words.get(hub, {}).get('gloss', '')
        gid = f'aff_{hub}'
        families_out[gid] = {
            'kind': 'affix',
            'title': f'核心词 {hub}（{hub_gloss}）' if hub_gloss else f'核心词 {hub}',
            'family': fam_list,
        }

        if hub not in out_words and hub not in HARD_TRAPS and hub not in FUNCTION_STOPWORDS and hub in words:
            hub_logic = f'核心词干 {hub}（{hub_gloss}），衍生同族关联词' if hub_gloss else f'核心词干 {hub}，衍生同族关联词'
            out_words[hub] = {
                'p': [],
                'src': 'affix',
                'g': gid,
                'l': hub_logic[:75],
            }
            stats['affix_hub'] += 1

    for w, (hub, parent, kind, disp, mean) in word_to_hub.items():
        if w in out_words or w in HARD_TRAPS or w in FUNCTION_STOPWORDS:
            continue
        gid = f'aff_{hub}'
        if gid not in families_out:
            continue
        stem_word = parent
        stem_gloss = words.get(stem_word, {}).get('gloss', '')
        stem_part = {'t': stem_word, 'k': 'r', 'm': stem_gloss or stem_word}
        if kind == 'p':
            parts = [{'t': disp, 'k': 'p', 'm': mean}, stem_part]
        else:
            parts = [stem_part, {'t': disp, 'k': 's', 'm': mean}]
        rec = words[w]
        stem_tag = f'{stem_word}({stem_gloss})' if stem_gloss else stem_word
        logic = f'由核心词 {stem_tag} 构成'
        if rec['gloss']:
            logic = f'{logic} → {rec["gloss"]}'
        entry = {
            'p': parts,
            'src': 'affix',
            'g': gid,
            'l': logic[:75],
        }
        if hub in out_words:
            entry['base'] = hub
        clue = build_clue_from_parts(parts, logic=logic)
        if clue:
            entry['clue'] = clue[:80]
        out_words[w] = entry
        stats['affix'] += 1

    # ---- Track 4: MORPH（开放独立词干派生 + 规则双锁派生 + 合成词拆分）----
    all_affix_parents = {w: val[0] for w, val in direct_affix.items()}
    morph_affix_raw = {}  # w -> (parent, parts, logic, is_open_stem)
    morph_compounds = {}  # w -> (parts, logic, part_keys)

    # 4(a) 来自 Layer 2b open_stem_hits 的独立词干拆解
    for w, res in open_stem_hits.items():
        if w in out_words or w in HARD_TRAPS or w in FUNCTION_STOPWORDS or len(w) < 4:
            continue
        parts = res['parts']
        stems = res['stems']
        if len(stems) >= 2 and all(p['k'] == 'r' for p in parts):
            part_keys = [clean_seg_text(p['t']).lower() for p in parts]
            if not any(pk in HARD_TRAPS for pk in part_keys):
                pass
            p_str = ' + '.join(f"{p['t']}({p['m']})" for p in parts)
            g_w = words[w].get('gloss', '')
            logic = f'{p_str} → {g_w}'[:75] if g_w else p_str[:75]
            morph_compounds[w] = (parts, logic, part_keys)
        elif len(stems) >= 1:
            parent = stems[0][0]
            all_affix_parents[w] = parent
            morph_affix_raw[w] = (parent, parts, res['logic'], True)

    # 4(b) 规则派生 + 中文核心义互锁 (gloss_lock，收集最优匹配防止 rating -> rat)
    def _find_deriv_hit(w):
        w_cn = cn_chars(core_trans(words, w))
        best = None
        for suf, rep, disp_suf, mean in DERIV_SUF_ALL:
            if not w.endswith(suf) or (suf == 'y' and w.endswith('ly')):
                continue
            raw_stem = w[:-len(suf)]
            if rep == 'y_from_i':
                if not raw_stem.endswith('i') or len(raw_stem) < 3:
                    continue
                cand = raw_stem[:-1] + 'y'
            elif rep == 'double_cons':
                if len(raw_stem) < 4 or raw_stem[-1] != raw_stem[-2] or raw_stem[-1] in 'aeiou':
                    continue
                cand = raw_stem[:-1]
            else:
                cand = raw_stem + rep
            min_len = 4 if (len(suf) <= 2 or suf in ('ious', 'eous')) else 3
            if cand == w or len(cand) < min_len or cand not in words or cand in HARD_TRAPS or cand in FUNCTION_STOPWORDS:
                continue
            ov = len(w_cn & cn_chars(core_trans(words, cand)))
            if ov > 0:
                score = (ov, len(cand))
                if best is None or score > best[0]:
                    best = (score, (cand, 's', disp_suf, mean))
        if best:
            return best[1]
        for pre, disp_pre, mean in DERIV_PRE_ALL:
            pre_match = pre + '-' if ('-' in w and w.startswith(pre + '-')) else (pre if ('-' not in w and w.startswith(pre)) else '')
            if not pre_match:
                continue
            cand = w[len(pre_match):]
            if cand == w or len(cand) < 4 or cand not in words or cand in HARD_TRAPS or cand in FUNCTION_STOPWORDS:
                continue
            if gloss_lock(words, w, cand):
                return cand, 'p', disp_pre, mean
        return None

    for w, rec in words.items():
        if w in out_words or w in morph_affix_raw or w in morph_compounds:
            continue
        if w in HARD_TRAPS or w in FUNCTION_STOPWORDS or len(w) < 5 or not re.fullmatch(r'[a-z-]+', w):
            continue
        hit = _find_deriv_hit(w)
        if not hit:
            continue
        cand, kind, disp, mean = hit
        stem_gloss = words[cand].get('gloss', '')
        stem_part = {'t': cand, 'k': 'r', 'm': stem_gloss or cand}
        parts = [{'t': disp, 'k': 'p', 'm': mean}, stem_part] if kind == 'p' else [stem_part, {'t': disp, 'k': 's', 'm': mean}]
        stem_tag = f'{cand}({stem_gloss})' if stem_gloss else cand
        logic = f'由核心词 {stem_tag} 构成 → {rec["gloss"]}'[:75] if rec['gloss'] else f'由核心词 {stem_tag} 构成'[:75]
        all_affix_parents[w] = cand
        morph_affix_raw[w] = (cand, parts, logic, False)

    # 折叠 Track 4 单干派生词到 hub，并入或新建 aff_<hub>
    morph_hub_members = defaultdict(set)
    morph_word_hub = {}
    for w, (parent, parts, logic, is_open) in morph_affix_raw.items():
        hub = parent
        steps = 0
        while hub in all_affix_parents and steps < 3:
            nxt = all_affix_parents[hub]
            if nxt == hub or nxt in HARD_TRAPS:
                break
            hub = nxt
            steps += 1
        morph_word_hub[w] = (hub, parts, logic, is_open)
        morph_hub_members[hub].add(w)
        if hub in words:
            morph_hub_members[hub].add(hub)

    for hub, new_members in morph_hub_members.items():
        gid = f'aff_{hub}'
        merged = set(new_members)
        if gid in families_out:
            merged.update(m['w'] for m in families_out[gid]['family'])
        for sib in rel_neighbors.get(hub, ()):
            if len(sib) >= 4 and sib not in HARD_TRAPS and sib.startswith(hub):
                merged.add(sib)
        if len(merged) < 2:
            continue
        scored = [((1 if m == hub else 0, words[m]['prio'], -len(m)), m) for m in merged if m in words and m not in HARD_TRAPS]
        scored.sort(key=lambda x: x[0], reverse=True)
        fam_list = select_family_members(scored, words, limit=12)
        if len(fam_list) < 2:
            continue
        hub_gloss = words.get(hub, {}).get('gloss', '')
        families_out[gid] = {
            'kind': 'affix',
            'title': f'核心词 {hub}（{hub_gloss}）' if hub_gloss else f'核心词 {hub}',
            'family': fam_list,
        }
        if hub not in out_words and hub not in HARD_TRAPS and hub not in FUNCTION_STOPWORDS and hub in words:
            hub_logic = f'核心词干 {hub}（{hub_gloss}），衍生同族关联词' if hub_gloss else f'核心词干 {hub}，衍生同族关联词'
            out_words[hub] = {'p': [], 'src': 'affix', 'g': gid, 'l': hub_logic[:75]}
            stats['affix_hub'] += 1

    for w, (hub, parts, logic, is_open) in morph_word_hub.items():
        if w in out_words:
            continue
        gid = f'aff_{hub}'
        entry = {'p': parts, 'src': 'affix', 'l': logic}
        if gid in families_out:
            entry['g'] = gid
        if hub in out_words:
            entry['base'] = hub
        clue = build_clue_from_parts(parts, logic=logic, root_label='词干')
        if clue:
            entry['clue'] = clue[:80]
        out_words[w] = entry
        if is_open:
            stats['morph_open_stem'] += 1
        else:
            stats['morph_deriv'] += 1
            sample_buckets['deriv'].append(w)

    # 4(c) 合成词拆解（连字符直接拆 + 高可信双部件 + 专用合成锁 + 单边短部件防误伤）
    short_ok_all = COMPOUND_PART_OK | SHORT_PART_OK
    for w, rec in words.items():
        if w in out_words or w in morph_compounds or w in COMPOUND_DENY:
            continue
        if w in HARD_TRAPS or w in FUNCTION_STOPWORDS or len(w) < 5:
            continue
        if '-' in w:
            segs = [s for s in w.split('-') if s]
            if len(segs) == 2:
                a, b = segs
                a_ok = a in words and (len(a) >= 3 or a in ('up', 'in', 'on', 'by')) and a not in COMPOUND_HEAD_BLOCK and (a not in FUNCTION_STOPWORDS or a in COMPOUND_PART_OK)
                b_ok = b in words and (len(b) >= 3 or b in ('up', 'in', 'on', 'by')) and b not in COMPOUND_TAIL_BLOCK and (b not in FUNCTION_STOPWORDS or b in COMPOUND_PART_OK)
                lock_a = compound_lock(words, w, a)
                lock_b = compound_lock(words, w, b)
                if a_ok and b_ok and (lock_a or lock_b):
                    ga = part_gloss(words, a) or a
                    gb = part_gloss(words, b) or b
                    parts = [{'t': a, 'k': 'r', 'm': ga}, {'t': b, 'k': 'r', 'm': gb}]
                    logic = f'{a}({ga}) + {b}({gb}) → {rec["gloss"]}'[:75] if rec['gloss'] else f'{a}({ga}) + {b}({gb})'[:75]
                    morph_compounds[w] = (parts, logic, [a, b])
            continue

        if not re.fullmatch(r'[a-z]+', w):
            continue
        best = None
        w_ccn = compound_cn_chars(words, w)
        if not w_ccn:
            continue
        for i in range(3, len(w) - 2):
            a, b = w[:i], w[i:]
            if a not in words or b not in words:
                continue
            if a in COMPOUND_HEAD_BLOCK or b in COMPOUND_TAIL_BLOCK:
                continue
            if (a in FUNCTION_STOPWORDS and a not in COMPOUND_PART_OK) or (b in FUNCTION_STOPWORDS and b not in COMPOUND_PART_OK):
                continue
            ova = len(w_ccn & compound_cn_chars(words, a))
            ovb = len(w_ccn & compound_cn_chars(words, b))
            if ova == 0 and ovb == 0:
                continue
            if not (ova > 0 and ovb > 0):
                # 单边锁时：两段均 ≥4 或 3 字母段在白名单内
                if (len(a) < 4 and a not in short_ok_all) or (len(b) < 4 and b not in short_ok_all):
                    continue
            score = (min(len(a), len(b)), ova + ovb, i)
            if best is None or score > best[0]:
                best = (score, a, b)
        if best:
            _, a, b = best
            ga = part_gloss(words, a) or a
            gb = part_gloss(words, b) or b
            parts = [{'t': a, 'k': 'r', 'm': ga}, {'t': b, 'k': 'r', 'm': gb}]
            logic = f'{a}({ga}) + {b}({gb}) → {rec["gloss"]}'[:75] if rec['gloss'] else f'{a}({ga}) + {b}({gb})'[:75]
            morph_compounds[w] = (parts, logic, [a, b])

    cmp_groups = defaultdict(set)
    for w, (_, _, part_keys) in morph_compounds.items():
        for pk in part_keys:
            cmp_groups[pk].add(w)
            if pk in words:
                cmp_groups[pk].add(pk)

    for pk, members in cmp_groups.items():
        if len(members) < 2:
            continue
        scored = [((1 if m == pk else 0, words[m]['prio'], -len(m)), m) for m in members if m in words]
        scored.sort(key=lambda x: x[0], reverse=True)
        fam_list = select_family_members(scored, words, limit=12)
        if len(fam_list) < 2:
            continue
        pk_gloss = words.get(pk, {}).get('gloss', '')
        gid = f'cmp_{pk}'
        families_out[gid] = {
            'kind': 'compound',
            'title': f'含 {pk}（{pk_gloss}）的合成词' if pk_gloss else f'含 {pk} 的合成词',
            'family': fam_list,
        }

    for w, (parts, logic, part_keys) in morph_compounds.items():
        if w in out_words:
            continue
        entry = {'p': parts, 'src': 'compound', 'l': logic}
        best_gid = ''
        best_cnt = -1
        for pk in part_keys:
            gid = f'cmp_{pk}'
            if gid in families_out:
                cnt = len(families_out[gid]['family'])
                if cnt >= best_cnt:  # 平局优先选后段部件 b
                    best_cnt = cnt
                    best_gid = gid
        if best_gid:
            entry['g'] = best_gid
        clue = build_clue_from_parts(parts, logic=logic, root_label='部件')
        if clue:
            entry['clue'] = clue[:80]
        out_words[w] = entry
        if w in open_stem_hits:
            stats['morph_open_stem'] += 1
        else:
            stats['morph_compound'] += 1
            sample_buckets['compound'].append(w)

    # ---- Track 2: 词源散文与同源词网络（src: 'cognate'）----
    cog_edges = defaultdict(dict)  # w -> {peer: weight}
    for w, entries in raw_prose.items():
        if w in HARD_TRAPS or w in FUNCTION_STOPWORDS:
            continue
        for wt, tok in extract_direct_cognates(w, entries, words, rel_neighbors):
            if tok != w and tok not in HARD_TRAPS and tok not in FUNCTION_STOPWORDS:
                cog_edges[w][tok] = max(cog_edges[w].get(tok, 0), wt)
                cog_edges[tok][w] = max(cog_edges[tok].get(w, 0), wt)

    prose_candidates = []
    for w, rec in words.items():
        if w in out_words or w in HARD_TRAPS or w in FUNCTION_STOPWORDS or len(w) < 3:
            continue
        entries = raw_prose.get(w) or []
        logic, idea = clean_prose_origin(w, entries, rec['gloss'])
        if not logic:
            continue
        peers = cog_edges.get(w, {})
        scored = [((wt, words[p]['prio'], -len(p)), p) for p, wt in peers.items() if p in words]
        scored.sort(key=lambda x: x[0], reverse=True)
        fam_list = select_family_members(scored, words, limit=8)
        if not fam_list and w not in word_theme:
            continue
        prose_candidates.append((w, logic, idea, fam_list))

    for w, logic, idea, fam_list in prose_candidates:
        entry = {'p': [], 'src': 'cognate', 'l': logic}
        if idea:
            entry['idea'] = idea
        if fam_list:
            gid = f'cog_{w}'
            families_out[gid] = {'kind': 'cognate', 'title': '历史词源 · 同源词', 'family': fam_list}
            entry['g'] = gid
        clue = f'词源画面：{idea}' if idea else f'溯源：{re.sub(r"[A-Za-z]+", "", logic).strip(" →；;")[:34]}'
        if clue and len(clue) >= 5:
            entry['clue'] = clue[:80]
        out_words[w] = entry
        stats['cognate'] += 1

    # ---- 为全部 WPME 主题词绑定 th 字段（跨 3 轨统一生效，缺词补轻量化主题入口）----
    for tid, (t_title, _, members) in WPME_THEMES.items():
        short_t = t_title.replace('说文解字 · ', '')
        for mw in members:
            if mw in out_words:
                out_words[mw].setdefault('th', tid)
            elif mw in words and mw not in HARD_TRAPS and words[mw]['gloss']:
                out_words[mw] = {
                    'p': [],
                    'src': 'cognate',
                    'th': tid,
                    'l': f'归属《说文解字》主题「{short_t}」→ {words[mw]["gloss"]}'[:75],
                }
                stats['theme_only'] += 1

    # ---- 组装主题词群 (themes) & 词族 (family) ----
    themes_out = {}
    for tid, (title, desc, members) in WPME_THEMES.items():
        member_items = []
        seen_t = set()
        for mw in members:
            rec = words.get(mw)
            if not rec or not rec['gloss'] or mw in seen_t:
                continue
            seen_t.add(mw)
            member_items.append({'w': mw, 'c': rec['gloss'][:8]})
        if member_items:
            themes_out[tid] = {'title': title, 'desc': desc, 'members': member_items}

    fam = defaultdict(list)
    for word, entry in out_words.items():
        if entry.get('src') in ('cognate', 'affix', 'compound'):
            continue
        rec = words.get(word)
        if not rec or not rec['gloss']:
            continue
        is_core = 1 if 'base' not in entry else 0
        for key in ('r', 'r2'):
            rid = entry.get(key)
            if rid:
                fam[rid].append(((is_core, rec['prio'], -len(word)), word))

    roots_out = {}
    for rid, spec in ROOTS.items():
        forms, origin, meaning, wpme, tip, _ = spec
        members = sorted(fam.get(rid, []), key=lambda x: x[0], reverse=True)
        picked = select_family_members(members, words, limit=12)
        entry = {'forms': forms, 'origin': origin, 'meaning': meaning, 'family': picked}
        if wpme:
            entry['wpme'] = wpme
        if tip:
            entry['tip'] = tip
        roots_out[rid] = entry

    dataset = {
        'version': 4,
        'roots': roots_out,
        'families': families_out,
        'themes': themes_out,
        'words': out_words,
    }
    OUT.write_text(json.dumps(dataset, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    size = OUT.stat().st_size
    print(f'生成完成: {OUT}')
    print(f'  体积: {size/1024:.0f} KB | WPME_Roots.json: {len(wpme_book)} 词')
    print(f'  roots: {len(roots_out)}  families: {len(families_out)}  themes: {len(themes_out)}  words: {len(out_words)}')
    print(
        f'  来源分布: GOLD={stats["gold"]} STRICT_DICT={stats["dict"]} OPEN={stats["open_root"]} DYN={stats["open_dyn"]} '
        f'BRIDGE={stats["bridge"]} AFFIX={stats["affix"]}+{stats["affix_hub"]}hub '
        f'DERIV={stats["morph_open_stem"]+stats["morph_deriv"]} COMPOUND={stats["morph_compound"]} '
        f'COGNATE={stats["cognate"]} THEME={stats["theme_only"]} '
        f'(跳过DICT={stats["dict_skip"]}, GOLD缺失={stats["gold_missing"]})'
    )
    if print_samples:
        rng = random.Random(1)
        for bname in ('open_root', 'dyn', 'deriv', 'compound'):
            pool = sample_buckets.get(bname, [])
            picks = rng.sample(pool, min(30, len(pool)))
            print(f'\n=== SAMPLES: {bname} (total={len(pool)}, show={len(picks)}) ===')
            for sw in picks:
                se = out_words[sw]
                pstr = ' + '.join(f"{p['t']}({p['m']})" for p in se.get('p') or [])
                f_items = []
                if se.get('r') and se['r'] in roots_out:
                    f_items = [m['w'] for m in roots_out[se['r']]['family'][:4]]
                elif se.get('g') and se['g'] in families_out:
                    f_items = [m['w'] for m in families_out[se['g']]['family'][:4]]
                print(f'  {sw:18s} | {pstr:38s} | fam={f_items}')
    return dataset


def verify():
    if not OUT.exists():
        print('FAIL: word_roots.json 不存在')
        return 1
    ds = json.loads(OUT.read_text('utf-8'))
    roots = ds['roots']
    families = ds.get('families', {})
    themes = ds.get('themes', {})
    wds = ds['words']
    words, _ = load_dicts_and_raw_etym()
    if WPME_BOOK_OUT.exists():
        for item in json.loads(WPME_BOOK_OUT.read_text('utf-8')):
            w = (item.get('word') or '').strip().lower()
            if w:
                words.setdefault(w, {'gloss': '', 'prio': 70, 'item': item})

    errs = []
    size = OUT.stat().st_size
    print(f'体积: {size/1024:.0f} KB | roots: {len(roots)} | families: {len(families)} | themes: {len(themes)} | words: {len(wds)}')
    if len(roots) < 120:
        errs.append(f'roots 不足 120: {len(roots)}')
    if len(themes) < 6:
        errs.append(f'themes 不足 6: {len(themes)}')
    if len(wds) < 1100:
        errs.append(f'words 不足 1100: {len(wds)}')
    if size > 3_500_000:
        errs.append(f'体积超 3.5MB: {size}')

    for w, e in wds.items():
        src = e.get('src', 'root')
        parts = e.get('p') or []
        if src == 'root' and not parts:
            errs.append(f'{w}: 古典词根词条 p 为空')
            continue
        if src == 'compound' and (len(parts) < 2 or any(p.get('k') != 'r' for p in parts)):
            errs.append(f'{w}: 合成词须 ≥2 个部件且全为 k=r: {parts}')
            continue
        if not parts and not e.get('l'):
            errs.append(f'{w}: p 与 l 同时为空')
            continue
        for p in parts:
            if not p.get('t') or p.get('k') not in ('p', 'r', 's') or not p.get('m'):
                errs.append(f'{w}: 非法语素 {p}')
                break
            if re.search(r'[0-9¹²³…]', p['t']):
                errs.append(f'{w}: 语素含脏符号 {p}')
                break
        if (src == 'compound' or (e.get('r') or '').startswith('dyn_')) and parts:
            if not reconstruct_ok(w, parts):
                errs.append(f'{w}: 拼写还原校验失败 (src={src}, r={e.get("r","")}) {parts}')
        for key in ('r', 'r2'):
            rid = e.get(key)
            if rid and rid not in roots:
                errs.append(f'{w}: {key}={rid} 不在 roots 中')
        if e.get('g') and e['g'] not in families:
            errs.append(f'{w}: g={e["g"]} 不在 families 中')
        if e.get('th') and e['th'] not in themes:
            errs.append(f'{w}: th={e["th"]} 不在 themes 中')
        if e.get('base') and e['base'] not in wds:
            errs.append(f'{w}: base={e["base"]} 不在 words 中')
        for cmp_item in e.get('cmp') or []:
            if cmp_item.get('w') not in words:
                errs.append(f'{w}: cmp {cmp_item} 不在词库中')

    for rid, r in roots.items():
        for m in r['family']:
            if m['w'] not in words:
                errs.append(f'root {rid}: family {m["w"]} 不在词库中')
    for gid, f in families.items():
        for m in f.get('family', []):
            if m['w'] not in words:
                errs.append(f'family {gid}: member {m["w"]} 不在词库中')
    for tid, th in themes.items():
        for m in th.get('members', []):
            if m['w'] not in words:
                errs.append(f'theme {tid}: member {m["w"]} 不在词库中')

    absent_traps = [
        'pretty', 'footpath', 'carpet', 'island', 'reason', 'read', 'real',
        'cat', 'water', 'table', 'inch', 'ink', 'surgery', 'comedy', 'aside',
        'per', 'tender',
    ]
    bad_absent = [t for t in absent_traps if t in wds]
    if bad_absent:
        errs.append(f'陷阱词被拆解: {bad_absent}')

    structure_traps = ['heroic', 'moisture', 'adoptive', 'basically', 'headline']
    bad_struct = []
    for st in structure_traps:
        se = wds.get(st)
        if se and (se.get('src') not in ('affix', 'compound') or se.get('r')):
            bad_struct.append((st, se.get('src'), se.get('r')))
    if bad_struct:
        errs.append(f'结构保护词来源/经典词根非法: {bad_struct}')

    false_compound = list(dict.fromkeys([
        'carpet', 'pumpkin', 'fortune', 'season', 'together', 'tablet',
        'emulate', 'bathers', 'capability', 'passage', 'message', 'manage',
    ] + sorted(COMPOUND_DENY)))
    bad_cmp = []
    for fc in false_compound:
        fe = wds.get(fc)
        if not fe:
            continue
        ts = [p.get('t', '').lower() for p in fe.get('p') or []]
        if fe.get('src') == 'compound' or ('cap' in ts and 'ability' in ts):
            bad_cmp.append((fc, fe.get('src'), ts))
    if bad_cmp:
        errs.append(f'伪合成词误拆: {bad_cmp}')

    print(f'陷阱词检查: {"PASS" if not (bad_absent or bad_struct or bad_cmp) else "FAIL"}')

    must_cover = [
        'antiseptic', 'untidy', 'stabilize', 'greenhouse', 'battlefield', 'keyboard',
        'weekend', 'newspaper', 'rainbow', 'overnight', 'crowded', 'disability',
        'rotation', 'meditation', 'amendment', 'regulator', 'outsider', 'neutral',
        'pollution', 'hasten', 'behave', 'undo', 'housewife',
    ]
    in_dict_mc = [mw for mw in must_cover if mw in words]
    miss_mc = [mw for mw in in_dict_mc if mw not in wds]
    print(f'MUST_COVER: {len(in_dict_mc)-len(miss_mc)}/{len(in_dict_mc)} 覆盖' + (f' | 缺失: {miss_mc}' if miss_mc else ''))
    if miss_mc and len(miss_mc) > len(in_dict_mc) / 3:
        errs.append(f'MUST_COVER 缺失超 1/3 ({len(miss_mc)}/{len(in_dict_mc)}): {miss_mc}')
    elif miss_mc:
        print(f'  WARN: MUST_COVER 缺失 {len(miss_mc)} 项: {miss_mc}')

    print('--- 抽查 12 个《说文解字》核心词 ---')
    for w in ['egoist', 'egotist', 'altruist', 'introvert', 'sympathy', 'empathy',
              'apathy', 'predict', 'contradict', 'credible', 'credulous', 'placate']:
        e = wds.get(w)
        if e:
            print(f'  {w:14s}', ' + '.join(f"{p['t']}({p['m']})" for p in e['p']), '| idea:', e.get('idea', ''))
        else:
            print(f'  {w:14s} —')

    if errs:
        print(f'\nFAIL: {len(errs)} 项问题')
        for e in errs[:25]:
            print('  -', e)
        return 1
    print('\nPASS')
    return 0


if __name__ == '__main__':
    if '--verify' in sys.argv:
        sys.exit(verify())
    build(print_samples='--samples' in sys.argv)
