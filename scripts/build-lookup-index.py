#!/usr/bin/env python3
"""Build a unified, compact lookup & glossary index (lookup_index.json) for TypeScene.

公开索引 `lookup_index.json` 仅由以下可开源分发来源生成：
  * MIT 许可的 ECDICT（https://github.com/skywind3000/ECDICT）ecdict.csv
  * 仓库自有词库 CET4_T.json / WPME_Roots.json
  * 下方人工校准的 CURATED_PRIMARY_TRANS

可选本地叠加索引 `lookup_index.local.json` 会把本机私有词库（Oxford5000、IELTS_3_T、
Longman_Communication_3000 等）合并进公开索引，并保留短语/例句；该文件已被 .gitignore 排除。

用法：
  python scripts/build-lookup-index.py                # 生成公开索引（发现本机私有词书时同时生成 local）
  python scripts/build-lookup-index.py --local        # 强制生成 lookup_index.local.json
  python scripts/build-lookup-index.py --no-local     # 仅生成公开索引
  python scripts/build-lookup-index.py --ecdict PATH  # 指定 ECDICT csv 路径

ECDICT csv 查找顺序：--ecdict、环境变量 ECDICT_CSV、$TEMP/ecdict-src/ecdict.csv。
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORD_DICT_DIR = ROOT / 'public' / 'dicts' / 'en' / 'word'
OUT_FILE = WORD_DICT_DIR / 'lookup_index.json'
LOCAL_OUT_FILE = WORD_DICT_DIR / 'lookup_index.local.json'

ECDICT_URL = 'https://raw.githubusercontent.com/skywind3000/ECDICT/master/ecdict.csv'

# 公开索引始终合并的仓库自有词库
OWN_PUBLIC_FILES = [
    'CET4_T.json',
    'WPME_Roots.json',
]

# 本机私有词库（存在时合并进 lookup_index.local.json）
LOCAL_SOURCE_FILES = [
    'WPME_Roots.json',
    'Oxford5000.json',
    'IELTS_3_T.json',
    'IELTSVocabularyBible.json',
    'TOEFL_Writing_HighFreq.json',
    'CET4_T.json',
    'Longman_Communication_3000.json',
]
LOCAL_COMMON_FILE = 'Longman_Communication_3000.json'

# ECDICT 选词阈值：Oxford 3000 / 柯林斯星级 / 考试标签 / BNC+FRQ 词频前 1.5 万
ECDICT_EXAM_TAGS = {'zk', 'gk', 'cet4', 'cet6', 'ky', 'ielts', 'toefl', 'gre'}
ECDICT_SELECT_RANK = 15000
ECDICT_COMMON_RANK = 2500
MAX_SENSES_PER_WORD = 6
MAX_CN_LENGTH = 72

WORD_RE = re.compile(r"^[a-z]+(?:'[a-z]+)?$")
HYPHEN_RE = re.compile(r'^[a-z]+(?:-[a-z]+)+$')

# 全大写但应保留的常见缩写（其余全大写条目如 AA/ABC/ADA 视为缩写垃圾并跳过）
ACRONYMS_KEEP = {
    'ok', 'tv', 'cd', 'cd-rom', 'aids', 'id', 'dna', 'rna', 'us', 'uk', 'un', 'eu',
    'ceo', 'pdf', 'url', 'faq', 'diy', 'gps', 'it',
}

ECDICT_POS_MAP = {
    'n': 'n.',
    'v': 'v.',
    'vt': 'vt.',
    'vi': 'vi.',
    'a': 'adj.',
    'adj': 'adj.',
    'adv': 'adv.',
    'ad': 'adv.',
    'int': 'int.',
    'interj': 'int.',
    'prep': 'prep.',
    'pron': 'pron.',
    'conj': 'conj.',
    'num': 'num.',
    'art': 'art.',
    'aux': 'aux.',
    'abbr': 'abbr.',
    'pl': 'n.',
    'na': 'n.',
    'vbl': 'v.',
    'det': 'det.',
}
ECDICT_POS_RE = re.compile(r'^([A-Za-z]+)\.\s*')
ECDICT_DOMAIN_RE = re.compile(r'^\[[^\]]+\]\s*')

PUNCT_RE = re.compile(r"^[^a-zA-Z]+|[^a-zA-Z]+$")
BROKEN_CN_RE = re.compile(r'的问句时|只能用be|【同根】|【派生】')
LEADING_POS_RE = re.compile(r'^(?:/?(?:n|v|vt|vi|adj|adv|int|prep|conj)\.)+\s*', re.IGNORECASE)
EMBEDDED_POS_SPLIT_RE = re.compile(r'[\s,;；，]+(?:adj|vt|vi|v|adv|int|prep|conj)\.\s*')

# 高频多义词优先释义校正表：修正上游词典把冷门义/错位词性排在首位并标高 frequency 的问题
CURATED_PRIMARY_TRANS: dict[str, list[dict]] = {
    'fast': [{'cn': '快速的，迅速的', 'pos': 'adj.', 'frequency': 2}, {'cn': '快速地，迅速地', 'pos': 'adv.', 'frequency': 2}, {'cn': '禁食，斋戒', 'pos': 'n.', 'frequency': 0}],
    'away': [{'cn': '离开；在远处；掉头', 'pos': 'adv.', 'frequency': 2}, {'cn': '不在；客场的', 'pos': 'adj.', 'frequency': 1}],
    'why': [{'cn': '为什么，为何', 'pos': 'adv.', 'frequency': 2}, {'cn': '理由，原因', 'pos': 'n.', 'frequency': 1}],
    'ride': [{'cn': '骑（车/马）；乘坐', 'pos': 'v.', 'frequency': 2}, {'cn': '骑；乘车兜风', 'pos': 'n.', 'frequency': 1}],
    'riding': [{'cn': '骑；骑车；骑行', 'pos': 'v.', 'frequency': 2}, {'cn': '骑马；骑术', 'pos': 'n.', 'frequency': 1}],
    'hard': [{'cn': '困难的；硬的；努力的', 'pos': 'adj.', 'frequency': 2}, {'cn': '努力地；猛烈地', 'pos': 'adv.', 'frequency': 2}],
    'well': [{'cn': '好地，充分地', 'pos': 'adv.', 'frequency': 2}, {'cn': '健康的；良好的', 'pos': 'adj.', 'frequency': 2}, {'cn': '水井', 'pos': 'n.', 'frequency': 0}],
    'right': [{'cn': '正确的；对的；右边的', 'pos': 'adj.', 'frequency': 2}, {'cn': '恰好；向右', 'pos': 'adv.', 'frequency': 2}, {'cn': '权利；右边', 'pos': 'n.', 'frequency': 1}],
    'left': [{'cn': '离开；留下（leave 过去式）', 'pos': 'v.', 'frequency': 2}, {'cn': '左边的', 'pos': 'adj.', 'frequency': 2}, {'cn': '左边，左侧', 'pos': 'n.', 'frequency': 1}],
    'still': [{'cn': '仍然，还', 'pos': 'adv.', 'frequency': 2}, {'cn': '静止的，平静的', 'pos': 'adj.', 'frequency': 1}],
    'just': [{'cn': '刚刚；只是；正好', 'pos': 'adv.', 'frequency': 2}, {'cn': '公正的，合理的', 'pos': 'adj.', 'frequency': 1}],
    'back': [{'cn': '回到原处；向后', 'pos': 'adv.', 'frequency': 2}, {'cn': '背部；后面', 'pos': 'n.', 'frequency': 2}, {'cn': '后面的', 'pos': 'adj.', 'frequency': 1}, {'cn': '支持；后退', 'pos': 'v.', 'frequency': 1}],
    'fine': [{'cn': '好的，健康的；晴朗的', 'pos': 'adj.', 'frequency': 2}, {'cn': '罚款，罚金', 'pos': 'n.', 'frequency': 1}, {'cn': '处以罚金', 'pos': 'v.', 'frequency': 1}],
    'fair': [{'cn': '公平的，公正的；相当的', 'pos': 'adj.', 'frequency': 2}, {'cn': '集市，展览会', 'pos': 'n.', 'frequency': 1}],
    'kind': [{'cn': '友好的，善良的', 'pos': 'adj.', 'frequency': 2}, {'cn': '种类，性质', 'pos': 'n.', 'frequency': 2}],
    'sound': [{'cn': '声音，响声', 'pos': 'n.', 'frequency': 2}, {'cn': '听起来；发声', 'pos': 'v.', 'frequency': 2}, {'cn': '健康的；合理的', 'pos': 'adj.', 'frequency': 1}],
    'cool': [{'cn': '凉爽的；冷静的；酷的', 'pos': 'adj.', 'frequency': 2}, {'cn': '冷却；冷静下来', 'pos': 'v.', 'frequency': 1}],
    'clear': [{'cn': '清楚的；清澈的；晴朗的', 'pos': 'adj.', 'frequency': 2}, {'cn': '清除；放晴', 'pos': 'v.', 'frequency': 2}],
    'free': [{'cn': '免费的；自由的；空闲的', 'pos': 'adj.', 'frequency': 2}, {'cn': '释放；使解脱', 'pos': 'v.', 'frequency': 1}],
    'real': [{'cn': '真实的，实际的', 'pos': 'adj.', 'frequency': 2}],
    'long': [{'cn': '长的；长久的', 'pos': 'adj.', 'frequency': 2}, {'cn': '长久地', 'pos': 'adv.', 'frequency': 2}, {'cn': '渴望', 'pos': 'v.', 'frequency': 1}],
    'short': [{'cn': '短的；短暂的；缺少的', 'pos': 'adj.', 'frequency': 2}, {'cn': '短片；短裤', 'pos': 'n.', 'frequency': 1}],
    'high': [{'cn': '高的；高级的', 'pos': 'adj.', 'frequency': 2}, {'cn': '高高地', 'pos': 'adv.', 'frequency': 2}],
    'low': [{'cn': '低的，矮的；消沉的', 'pos': 'adj.', 'frequency': 2}, {'cn': '低谷，低点', 'pos': 'n.', 'frequency': 1}],
    'near': [{'cn': '近的，靠近的', 'pos': 'adj.', 'frequency': 2}, {'cn': '在附近；接近', 'pos': 'prep.', 'frequency': 2}, {'cn': '接近，靠近', 'pos': 'v.', 'frequency': 1}],
    'deep': [{'cn': '深的；深厚的', 'pos': 'adj.', 'frequency': 2}, {'cn': '深深地', 'pos': 'adv.', 'frequency': 2}],
    'flat': [{'cn': '平坦的；扁平的；泄气的', 'pos': 'adj.', 'frequency': 2}, {'cn': '公寓；平面', 'pos': 'n.', 'frequency': 1}],
    'sharp': [{'cn': '锋利的；敏锐的；急剧的', 'pos': 'adj.', 'frequency': 2}, {'cn': '整，准时地', 'pos': 'adv.', 'frequency': 1}],
    'rough': [{'cn': '粗糙的；粗略的；艰难的', 'pos': 'adj.', 'frequency': 2}, {'cn': '草稿', 'pos': 'n.', 'frequency': 0}],
    'smooth': [{'cn': '光滑的；平稳的；流畅的', 'pos': 'adj.', 'frequency': 2}, {'cn': '抚平；使顺利', 'pos': 'v.', 'frequency': 1}],
    'loose': [{'cn': '松的，宽松的；散开的', 'pos': 'adj.', 'frequency': 2}, {'cn': '释放，解开', 'pos': 'v.', 'frequency': 1}],
    'plain': [{'cn': '朴素的；明显的；清楚的', 'pos': 'adj.', 'frequency': 2}, {'cn': '平原', 'pos': 'n.', 'frequency': 1}],
    'raw': [{'cn': '生的；未加工的；原始的', 'pos': 'adj.', 'frequency': 2}],
    'safe': [{'cn': '安全的，平安的', 'pos': 'adj.', 'frequency': 2}, {'cn': '保险箱', 'pos': 'n.', 'frequency': 1}],
    'sick': [{'cn': '生病的；厌倦的', 'pos': 'adj.', 'frequency': 2}],
    'slow': [{'cn': '慢的，缓慢的', 'pos': 'adj.', 'frequency': 2}, {'cn': '放慢，减速', 'pos': 'v.', 'frequency': 2}],
    'smart': [{'cn': '聪明的；整洁的；智能的', 'pos': 'adj.', 'frequency': 2}],
    'soft': [{'cn': '柔软的；轻柔的；温和的', 'pos': 'adj.', 'frequency': 2}],
    'solid': [{'cn': '固体的；结实的；可靠的', 'pos': 'adj.', 'frequency': 2}, {'cn': '固体', 'pos': 'n.', 'frequency': 1}],
    'sore': [{'cn': '疼痛的，酸痛的；恼火的', 'pos': 'adj.', 'frequency': 2}],
    'sour': [{'cn': '酸的；脾气坏的', 'pos': 'adj.', 'frequency': 2}, {'cn': '变酸；恶化', 'pos': 'v.', 'frequency': 1}],
    'steep': [{'cn': '陡峭的；过高的', 'pos': 'adj.', 'frequency': 2}],
    'stiff': [{'cn': '僵硬的；严厉的；生硬的', 'pos': 'adj.', 'frequency': 2}],
    'straight': [{'cn': '直的，笔直的；直接的', 'pos': 'adj.', 'frequency': 2}, {'cn': '直接地；笔直地', 'pos': 'adv.', 'frequency': 2}],
    'strong': [{'cn': '强壮的；强烈的；坚固的', 'pos': 'adj.', 'frequency': 2}],
    'sweet': [{'cn': '甜的；可爱的；悦耳的', 'pos': 'adj.', 'frequency': 2}, {'cn': '糖果，甜食', 'pos': 'n.', 'frequency': 1}],
    'thick': [{'cn': '厚的；粗的；浓密的', 'pos': 'adj.', 'frequency': 2}],
    'thin': [{'cn': '薄的；瘦的；稀薄的', 'pos': 'adj.', 'frequency': 2}, {'cn': '变薄；使变稀', 'pos': 'v.', 'frequency': 1}],
    'tough': [{'cn': '艰难的；坚强的；强硬的', 'pos': 'adj.', 'frequency': 2}],
    'true': [{'cn': '真实的；正确的；忠诚的', 'pos': 'adj.', 'frequency': 2}],
    'warm': [{'cn': '温暖的；热情的', 'pos': 'adj.', 'frequency': 2}, {'cn': '使温暖；变暖', 'pos': 'v.', 'frequency': 1}],
    'weak': [{'cn': '虚弱的；薄弱的', 'pos': 'adj.', 'frequency': 2}],
    'weird': [{'cn': '奇怪的，诡异的', 'pos': 'adj.', 'frequency': 2}],
    'wet': [{'cn': '湿的；下雨的', 'pos': 'adj.', 'frequency': 2}, {'cn': '弄湿', 'pos': 'v.', 'frequency': 1}],
    'wide': [{'cn': '宽的，广阔的；广泛的', 'pos': 'adj.', 'frequency': 2}, {'cn': '充分地；远远地', 'pos': 'adv.', 'frequency': 1}],
    'wild': [{'cn': '野生的；狂野的；荒凉的', 'pos': 'adj.', 'frequency': 2}],
    'wise': [{'cn': '明智的，聪明的', 'pos': 'adj.', 'frequency': 2}],
    'wrong': [{'cn': '错误的；不对的；有毛病的', 'pos': 'adj.', 'frequency': 2}, {'cn': '错误地', 'pos': 'adv.', 'frequency': 1}, {'cn': '冤枉，委屈', 'pos': 'v.', 'frequency': 0}],
    'even': [{'cn': '甚至；即使', 'pos': 'adv.', 'frequency': 2}, {'cn': '平坦的；偶数的', 'pos': 'adj.', 'frequency': 1}],
    'ever': [{'cn': '曾经；在任何时候；究竟', 'pos': 'adv.', 'frequency': 2}],
    'over': [{'cn': '在……上方；越过；超过', 'pos': 'prep.', 'frequency': 2}, {'cn': '结束的；翻转', 'pos': 'adv.', 'frequency': 2}],
    'down': [{'cn': '向下；在下方', 'pos': 'adv.', 'frequency': 2}, {'cn': '沿着', 'pos': 'prep.', 'frequency': 2}, {'cn': '羽绒', 'pos': 'n.', 'frequency': 0}],
    'off': [{'cn': '离开；关掉；休假', 'pos': 'adv.', 'frequency': 2}, {'cn': '从……离开', 'pos': 'prep.', 'frequency': 2}],
    'out': [{'cn': '向外；出来；不在家', 'pos': 'adv.', 'frequency': 2}],
    'up': [{'cn': '向上；起来；完全', 'pos': 'adv.', 'frequency': 2}, {'cn': '提高，增加', 'pos': 'v.', 'frequency': 0}],
    'second': [{'cn': '第二的；次要的', 'pos': 'num.', 'frequency': 2}, {'cn': '秒；片刻', 'pos': 'n.', 'frequency': 2}],
    'ring': [{'cn': '按铃；响；打电话', 'pos': 'v.', 'frequency': 2}, {'cn': '戒指；圆环；铃声', 'pos': 'n.', 'frequency': 2}],
    'hot': [{'cn': '热的；辣的；热门的', 'pos': 'adj.', 'frequency': 2}],
    'cold': [{'cn': '寒冷的；冷淡的', 'pos': 'adj.', 'frequency': 2}, {'cn': '感冒；寒冷', 'pos': 'n.', 'frequency': 2}],
    'lean': [{'cn': '倾斜；倚靠', 'pos': 'v.', 'frequency': 2}, {'cn': '瘦的；精干的', 'pos': 'adj.', 'frequency': 1}],
    'mean': [{'cn': '意思是；意味着；打算', 'pos': 'v.', 'frequency': 2}, {'cn': '刻薄的；吝啬的；平均的', 'pos': 'adj.', 'frequency': 2}],
    'book': [{'cn': '书，书籍', 'pos': 'n.', 'frequency': 2}, {'cn': '预订，预约', 'pos': 'v.', 'frequency': 2}],
    'park': [{'cn': '公园；园区', 'pos': 'n.', 'frequency': 2}, {'cn': '停车，泊车', 'pos': 'v.', 'frequency': 2}],
    'spot': [{'cn': '地点，场所；斑点', 'pos': 'n.', 'frequency': 2}, {'cn': '发现，认出', 'pos': 'v.', 'frequency': 2}],
    'suit': [{'cn': '套装，西装', 'pos': 'n.', 'frequency': 2}, {'cn': '适合，相配', 'pos': 'v.', 'frequency': 2}],
    'tip': [{'cn': '小费；提示，建议；尖端', 'pos': 'n.', 'frequency': 2}, {'cn': '倾斜；给小费', 'pos': 'v.', 'frequency': 1}],
    'light': [{'cn': '光，光线；灯', 'pos': 'n.', 'frequency': 2}, {'cn': '轻的；浅色的', 'pos': 'adj.', 'frequency': 2}, {'cn': '点亮，点燃', 'pos': 'v.', 'frequency': 2}],
    'fix': [{'cn': '修理；解决；搞定', 'pos': 'v.', 'frequency': 2}, {'cn': '困境；维修', 'pos': 'n.', 'frequency': 1}],
    'affect': [{'cn': '影响；打动', 'pos': 'v.', 'frequency': 2}, {'cn': '情感，情绪', 'pos': 'n.', 'frequency': 0}],
    'intake': [{'cn': '摄入量；摄入', 'pos': 'n.', 'frequency': 2}],
    'dairy': [{'cn': '乳制品，奶制品', 'pos': 'n.', 'frequency': 2}, {'cn': '乳制的，奶制品的', 'pos': 'adj.', 'frequency': 2}],
    'diet': [{'cn': '日常饮食；节食', 'pos': 'n.', 'frequency': 2}, {'cn': '节食', 'pos': 'v.', 'frequency': 1}],
    'pattern': [{'cn': '模式，规律；图案', 'pos': 'n.', 'frequency': 2}, {'cn': '仿制；装饰', 'pos': 'v.', 'frequency': 1}],
    'saturate': [{'cn': '使饱和；使浸透', 'pos': 'v.', 'frequency': 2}],
    'saturated': [{'cn': '饱和的；浸透的', 'pos': 'adj.', 'frequency': 2}],
    'interested': [{'cn': '感兴趣的', 'pos': 'adj.', 'frequency': 2}],
    'interesting': [{'cn': '有趣的，吸引人的', 'pos': 'adj.', 'frequency': 2}],
    'less': [{'cn': '更少的，较少的', 'pos': 'adj.', 'frequency': 2}, {'cn': '更少地', 'pos': 'adv.', 'frequency': 2}],
    'theatre': [{'cn': '戏院，剧院', 'pos': 'n.', 'frequency': 2}],
    'theater': [{'cn': '戏院，剧院', 'pos': 'n.', 'frequency': 2}],
    'actor': [{'cn': '演员', 'pos': 'n.', 'frequency': 2}],
    'business': [{'cn': '事情，事务；生意', 'pos': 'n.', 'frequency': 2}],
    'bit': [{'cn': '一点，稍微；小块', 'pos': 'n.', 'frequency': 2}],
    'adult': [{'cn': '成年人', 'pos': 'n.', 'frequency': 2}, {'cn': '成年的', 'pos': 'adj.', 'frequency': 2}],
    'expert': [{'cn': '专家，行家', 'pos': 'n.', 'frequency': 2}, {'cn': '内行的，熟练的', 'pos': 'adj.', 'frequency': 1}],
    'grain': [{'cn': '谷物，粮食；颗粒', 'pos': 'n.', 'frequency': 2}],
    'type': [{'cn': '类型，种类', 'pos': 'n.', 'frequency': 2}, {'cn': '打字', 'pos': 'v.', 'frequency': 2}],
    'bark': [{'cn': '犬吠；咆哮；树皮', 'pos': 'v.', 'frequency': 2}],
    'crazy': [{'cn': '疯狂的；着迷的', 'pos': 'adj.', 'frequency': 2}],
    'young': [{'cn': '年轻的，幼小的', 'pos': 'adj.', 'frequency': 2}, {'cn': '年轻人；幼崽', 'pos': 'n.', 'frequency': 0}],
    'small': [{'cn': '小的，小型的', 'pos': 'adj.', 'frequency': 2}],
    'nice': [{'cn': '好的，愉快的；友好的', 'pos': 'adj.', 'frequency': 2}],
    'mark': [{'cn': '分数；记号；痕迹', 'pos': 'n.', 'frequency': 2}, {'cn': '标记；打分', 'pos': 'v.', 'frequency': 2}],
    'quick': [{'cn': '快的，迅速的', 'pos': 'adj.', 'frequency': 2}],
    'funny': [{'cn': '滑稽的，好笑的；奇怪的', 'pos': 'adj.', 'frequency': 2}],
    'folder': [{'cn': '文件夹，目录', 'pos': 'n.', 'frequency': 2}],
    'channel': [{'cn': '频道；渠道；海峡', 'pos': 'n.', 'frequency': 2}],
    'base': [{'cn': '基础；底座；基地', 'pos': 'n.', 'frequency': 2}, {'cn': '以……为基础', 'pos': 'v.', 'frequency': 2}],
    'age': [{'cn': '年龄；时代', 'pos': 'n.', 'frequency': 2}, {'cn': '变老', 'pos': 'v.', 'frequency': 1}],
    'air': [{'cn': '空气；神态', 'pos': 'n.', 'frequency': 2}, {'cn': '晾晒；播送', 'pos': 'v.', 'frequency': 1}],
    'break': [{'cn': '打破；弄坏；中断', 'pos': 'v.', 'frequency': 2}, {'cn': '休息；裂缝', 'pos': 'n.', 'frequency': 2}],
    'broke': [{'cn': '弄坏；打破（break过去式）；破产的', 'pos': 'v.', 'frequency': 2}, {'cn': '身无分文的', 'pos': 'adj.', 'frequency': 2}],
    'buck': [{'cn': '美元，块钱', 'pos': 'n.', 'frequency': 2}],
    'buddy': [{'cn': '哥们，伙伴', 'pos': 'n.', 'frequency': 2}],
    'chicken': [{'cn': '鸡肉；胆小鬼', 'pos': 'n.', 'frequency': 2}],
    'course': [{'cn': '课程；过程；路线', 'pos': 'n.', 'frequency': 2}],
    'dinner': [{'cn': '晚餐，晚饭；正餐', 'pos': 'n.', 'frequency': 2}],
    'door': [{'cn': '门，门口', 'pos': 'n.', 'frequency': 2}],
    'fit': [{'cn': '适合；合身；安装', 'pos': 'v.', 'frequency': 2}, {'cn': '健康的；合适的', 'pos': 'adj.', 'frequency': 2}],
    'floor': [{'cn': '地板；楼层', 'pos': 'n.', 'frequency': 2}],
    'general': [{'cn': '一般的，普遍的；总的', 'pos': 'adj.', 'frequency': 2}, {'cn': '将军', 'pos': 'n.', 'frequency': 0}],
    'hair': [{'cn': '头发，毛发', 'pos': 'n.', 'frequency': 2}],
    'hand': [{'cn': '手；指针', 'pos': 'n.', 'frequency': 2}, {'cn': '递，交给', 'pos': 'v.', 'frequency': 2}],
    'issue': [{'cn': '问题，争议；期号', 'pos': 'n.', 'frequency': 2}, {'cn': '发布，签发', 'pos': 'v.', 'frequency': 2}],
    'leave': [{'cn': '离开；留下；把……留给', 'pos': 'v.', 'frequency': 2}, {'cn': '假期，休假', 'pos': 'n.', 'frequency': 1}],
    'leg': [{'cn': '腿，腿部', 'pos': 'n.', 'frequency': 2}],
    'log': [{'cn': '记录；日志；原木', 'pos': 'n.', 'frequency': 2}, {'cn': '登录；记录', 'pos': 'v.', 'frequency': 2}],
    'lose': [{'cn': '丢失；输掉；失去', 'pos': 'v.', 'frequency': 2}],
    'luck': [{'cn': '运气，好运', 'pos': 'n.', 'frequency': 2}],
    'match': [{'cn': '匹配；相配', 'pos': 'v.', 'frequency': 2}, {'cn': '比赛；火柴', 'pos': 'n.', 'frequency': 2}],
    'minute': [{'cn': '分钟；片刻', 'pos': 'n.', 'frequency': 2}, {'cn': '微小的', 'pos': 'adj.', 'frequency': 0}],
    'people': [{'cn': '人们；人；民族', 'pos': 'n.', 'frequency': 2}],
    'pass': [{'cn': '通过；及格；递给', 'pos': 'v.', 'frequency': 2}, {'cn': '通行证；及格', 'pos': 'n.', 'frequency': 1}],
    'person': [{'cn': '人，个人', 'pos': 'n.', 'frequency': 2}],
    'rider': [{'cn': '骑手；骑车人', 'pos': 'n.', 'frequency': 2}],
    'screw': [{'cn': '拧，旋；搞砸', 'pos': 'v.', 'frequency': 2}, {'cn': '螺丝', 'pos': 'n.', 'frequency': 1}],
    'send': [{'cn': '发送；寄；派送', 'pos': 'v.', 'frequency': 2}],
    'sit': [{'cn': '坐，坐下', 'pos': 'v.', 'frequency': 2}],
    'slave': [{'cn': '奴隶；像奴隶般苦干', 'pos': 'n.', 'frequency': 2}],
    'stare': [{'cn': '盯着看，凝视', 'pos': 'v.', 'frequency': 2}],
    'strange': [{'cn': '奇怪的，陌生的', 'pos': 'adj.', 'frequency': 2}],
    'swear': [{'cn': '发誓；骂脏话', 'pos': 'v.', 'frequency': 2}],
    'team': [{'cn': '团队，小组，队', 'pos': 'n.', 'frequency': 2}, {'cn': '协作，组队', 'pos': 'v.', 'frequency': 1}],
    'texture': [{'cn': '质地，手感，纹理', 'pos': 'n.', 'frequency': 2}],
    'version': [{'cn': '版本；说法', 'pos': 'n.', 'frequency': 2}],
    'video': [{'cn': '视频，录像', 'pos': 'n.', 'frequency': 2}],
    'volume': [{'cn': '音量；体积；卷', 'pos': 'n.', 'frequency': 2}],
    'voucher': [{'cn': '代金券，凭证', 'pos': 'n.', 'frequency': 2}],
    'wrap': [{'cn': '包裹，包起来；收尾', 'pos': 'v.', 'frequency': 2}],
    'year': [{'cn': '年，年份', 'pos': 'n.', 'frequency': 2}],
    'quit': [{'cn': '退出，放弃，停止', 'pos': 'v.', 'frequency': 2}],
    'desk': [{'cn': '书桌；办公桌；前台', 'pos': 'n.', 'frequency': 2}],
    'delivery': [{'cn': '外卖，递送，交付', 'pos': 'n.', 'frequency': 2}],
    'according': [{'cn': '按照，根据（常用于 according to）', 'pos': 'prep.', 'frequency': 2}],
    'staring': [{'cn': '盯着看，凝视（stare 的现在分词）', 'pos': 'v.', 'frequency': 2}, {'cn': '凝视的，瞪大眼睛的', 'pos': 'adj.', 'frequency': 1}],
}


def clean_cn_text(raw_cn: str) -> str:
    cn = (raw_cn or '').strip()
    if not cn or BROKEN_CN_RE.search(cn):
        return ''
    cn = LEADING_POS_RE.sub('', cn).strip()
    if EMBEDDED_POS_SPLIT_RE.search(cn):
        prefix = EMBEDDED_POS_SPLIT_RE.split(cn, maxsplit=1)[0].strip(' ,;；，、')
        cn = prefix
    return cn.strip()


def normalize_cn_punctuation(text: str) -> str:
    cn = (text or '').strip()
    cn = cn.replace('...', '…').replace('……', '…')
    cn = re.sub(r'\s*[,，]\s*', '，', cn)
    cn = re.sub(r'\s*;\s*', '；', cn)
    cn = re.sub(r'，+', '，', cn)
    cn = re.sub(r'^[，；、。.\s]+|[，；、。.\s]+$', '', cn)
    return cn.strip()


def truncate_cn(cn: str, limit: int = MAX_CN_LENGTH) -> str:
    if len(cn) <= limit:
        return cn
    cut = cn[:limit]
    idx = max(cut.rfind('，'), cut.rfind('；'), cut.rfind('、'))
    if idx >= max(6, limit // 3):
        cut = cut[:idx]
    return cut.rstrip('，；、 ') + '…'


def normalize_phonetic(raw: str) -> str:
    p = (raw or '').strip()
    if not p:
        return ''
    p = p.replace("'", 'ˈ').replace(':', 'ː').replace('ә', 'ə').replace(',', 'ˌ')
    p = p.replace('^', '').strip()
    return p


def parse_ecdict_translation(raw: str) -> list[dict]:
    """把 ECDICT translation 字段（多行词性释义）转为 TypeScene trans 数组。"""
    lines = [ln.strip() for ln in re.split(r'(?:\\r)?\\n|\r?\n', raw or '') if ln.strip()]
    regular: list[tuple[str | None, str]] = []
    domain_only: list[tuple[str | None, str]] = []
    for line in lines:
        line = line.replace('\r', '').strip()
        if not line:
            continue
        pos: str | None = None
        rest = line
        m = ECDICT_POS_RE.match(line)
        if m:
            mapped = ECDICT_POS_MAP.get(m.group(1).lower())
            if mapped:
                pos = mapped
                rest = line[m.end():].strip()
        has_domain = False
        if rest.startswith('['):
            dm = ECDICT_DOMAIN_RE.match(rest)
            if dm:
                has_domain = True
                rest = rest[dm.end():].strip()
        if not rest:
            continue
        cn = clean_cn_text(rest)
        if not cn:
            continue
        if has_domain:
            domain_only.append((pos, cn))
        else:
            regular.append((pos, cn))

    chosen = regular if regular else domain_only
    out: list[dict] = []
    seen: set[tuple[str | None, str]] = set()
    for pos, cn in chosen:
        cn = truncate_cn(normalize_cn_punctuation(cn))
        if not cn:
            continue
        dedup_key = (pos, cn)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        if len(out) >= MAX_SENSES_PER_WORD:
            break
        entry: dict = {'cn': cn}
        if pos:
            entry['pos'] = pos
        if len(out) < 2:
            entry['frequency'] = 2
        elif len(out) < 4:
            entry['frequency'] = 1
        else:
            entry['frequency'] = 0
        out.append(entry)
    return out


def parse_int(value: str | None) -> int:
    try:
        return int((value or '').strip())
    except ValueError:
        return 0


def ecdict_min_rank(row: dict) -> int:
    ranks = [r for r in (parse_int(row.get('bnc')), parse_int(row.get('frq'))) if r > 0]
    return min(ranks) if ranks else 999999


def ecdict_is_selected(row: dict) -> bool:
    if (row.get('oxford') or '').strip() == '1':
        return True
    if parse_int(row.get('collins')) >= 2:
        return True
    tags = set((row.get('tag') or '').split())
    if tags & ECDICT_EXAM_TAGS:
        return True
    return ecdict_min_rank(row) <= ECDICT_SELECT_RANK


def ecdict_is_common(row: dict) -> bool:
    if (row.get('oxford') or '').strip() == '1':
        return True
    tags = set((row.get('tag') or '').split())
    if (tags & {'zk', 'gk'}) and parse_int(row.get('collins')) >= 2:
        return True
    return ecdict_min_rank(row) <= ECDICT_COMMON_RANK


def index_key(word: str | None) -> str:
    if not word:
        return ''
    return PUNCT_RE.sub('', word.strip()).lower()


def word_richness(entry: dict) -> float:
    score = 0.0
    if (entry.get('phonetic0') or '').strip():
        score += 4
    if (entry.get('phonetic1') or '').strip():
        score += 4
    trans = entry.get('trans')
    if isinstance(trans, list):
        score += sum(2 for item in trans if isinstance(item, dict) and (item.get('cn') or '').strip())
    phrases = entry.get('phrases')
    if isinstance(phrases, list):
        score += len(phrases)
    sentences = entry.get('sentences')
    if isinstance(sentences, list):
        score += len(sentences) * 0.5
    return score


def trim_entry(entry: dict) -> dict:
    out: dict = {'word': str(entry.get('word', '')).strip()}
    p0 = (entry.get('phonetic0') or '').strip()
    p1 = (entry.get('phonetic1') or '').strip()
    if p0:
        out['phonetic0'] = p0
    if p1:
        out['phonetic1'] = p1

    trans = []
    for item in entry.get('trans') or []:
        if not isinstance(item, dict):
            continue
        cn = clean_cn_text(item.get('cn') or '')
        if not cn:
            continue
        t: dict = {'cn': cn}
        pos = (item.get('pos') or '').strip()
        if pos:
            t['pos'] = pos
        if 'frequency' in item and item['frequency'] is not None:
            t['frequency'] = item['frequency']
        trans.append(t)
    out['trans'] = trans

    phrases = []
    for ph in (entry.get('phrases') or [])[:3]:
        if isinstance(ph, dict) and (ph.get('c') or '').strip():
            phrases.append({'c': ph.get('c', ''), 'cn': ph.get('cn', '')})
    if phrases:
        out['phrases'] = phrases

    sentences = []
    for st in (entry.get('sentences') or [])[:1]:
        if isinstance(st, dict) and (st.get('c') or '').strip():
            sentences.append({'c': st.get('c', ''), 'cn': st.get('cn', '')})
    if sentences:
        out['sentences'] = sentences

    return out


def merge_entries(richer: dict, other: dict) -> dict:
    base_trans = list(richer.get('trans') or [])
    extra_trans = list(other.get('trans') or [])
    if not extra_trans:
        return richer
    seen_pos = {str(t.get('pos') or '').strip().lower() for t in base_trans}
    for item in extra_trans:
        if not (item.get('cn') or '').strip():
            continue
        pos_key = str(item.get('pos') or '').strip().lower()
        if pos_key not in seen_pos:
            seen_pos.add(pos_key)
            base_trans.append(item)
    return {**richer, 'trans': base_trans}


def apply_curated_overrides(words_list: list[dict]) -> None:
    by_key = {index_key(item.get('word')): item for item in words_list}
    for key, curated in CURATED_PRIMARY_TRANS.items():
        entry = by_key.get(key)
        if not entry:
            continue
        curated_pos = {str(t.get('pos') or '').lower() for t in curated}
        remaining = []
        for t in entry.get('trans') or []:
            pos = str(t.get('pos') or '').lower()
            cloned = dict(t)
            if pos in curated_pos and cloned.get('frequency', 0) >= 2:
                cloned['frequency'] = 1
            elif cloned.get('frequency', 0) >= 2 and pos not in curated_pos:
                cloned['frequency'] = 1
            remaining.append(cloned)
        entry['trans'] = [dict(t) for t in curated] + remaining


def resolve_ecdict_path(explicit: str | None) -> Path | None:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env_path = os.environ.get('ECDICT_CSV')
    if env_path:
        candidates.append(Path(env_path))
    candidates.append(Path(tempfile.gettempdir()) / 'ecdict-src' / 'ecdict.csv')
    for path in candidates:
        if path.is_file():
            return path
    return None


def normalize_ecdict_word(raw_word: str) -> tuple[str, str, bool] | None:
    """返回 (索引键, 展示词头, 是否为全大写缩写)。"""
    w = (raw_word or '').strip()
    if not w:
        return None
    lower = w.lower()
    if not (WORD_RE.match(lower) or HYPHEN_RE.match(lower)):
        return None
    if len(lower) == 1 and lower not in ('a', 'i'):
        return None
    if w.isupper() and len(w) > 1:
        if lower in ACRONYMS_KEEP:
            return lower, w, True
        return None
    if w != lower:
        if len(w) == 1 and w == 'I':
            return lower, w, False
        if w[0].isupper() and w[1:].islower():
            return lower, w, False
        return None
    return lower, w, False


def build_ecdict_entry(row: dict, display: str) -> dict | None:
    trans = parse_ecdict_translation(row.get('translation') or '')
    if not trans:
        return None
    entry: dict = {'word': display, 'trans': trans}
    phonetic = normalize_phonetic(row.get('phonetic') or '')
    if phonetic:
        entry['phonetic0'] = phonetic
        entry['phonetic1'] = phonetic
    return entry


def load_ecdict(ecdict_path: Path, force_keys: set[str], hyphen_keys: set[str]) -> tuple[dict[str, dict], set[str], int]:
    csv.field_size_limit(sys.maxsize)
    selected_rows: dict[str, dict] = {}
    row_count = 0

    with ecdict_path.open('r', encoding='utf-8', newline='') as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            row_count += 1
            parsed = normalize_ecdict_word(row.get('word') or '')
            if not parsed:
                continue
            key, display, is_acronym = parsed
            if '-' in key and key not in hyphen_keys:
                continue
            raw_word = row.get('word') or ''
            if display != key and not is_acronym:
                # 首字母大写专名：仅保留考试/牛津/高频柯林斯词，过滤人名地名等噪声
                tags = set((row.get('tag') or '').split())
                strong = (
                    (row.get('oxford') or '').strip() == '1'
                    or bool(tags & ECDICT_EXAM_TAGS)
                    or parse_int(row.get('collins')) >= 3
                )
                if not strong:
                    continue
                if re.search(r'人名|姓氏|地名', row.get('translation') or ''):
                    continue

            must_keep = key in force_keys
            if not must_keep:
                if not ecdict_is_selected(row):
                    continue
                translation = row.get('translation') or ''
                if re.search(r'人名|男子名|女子名|男性名|女性名|姓氏|地名', translation):
                    continue

            prev = selected_rows.get(key)
            if prev is not None:
                prev_display = prev['display']
                # 小写词头优先于首字母大写/全大写形式
                if prev_display == key:
                    continue
                if display == key:
                    pass
                elif prev_display.isupper() and not display.isupper():
                    pass
                else:
                    continue

            entry = build_ecdict_entry(row, display)
            if entry is None:
                continue
            if not must_keep and all(t.get('pos') == 'abbr.' for t in entry.get('trans') or []):
                continue
            selected_rows[key] = {
                'display': display,
                'entry': entry,
                'common': ecdict_is_common(row),
            }

    entries: dict[str, dict] = {}
    common: set[str] = set()
    for key, item in selected_rows.items():
        entries[key] = item['entry']
        if item['common']:
            common.add(key)
    return entries, common, row_count


def load_word_files(files: list[str]) -> tuple[dict[str, tuple[float, dict]], set[str]]:
    best_by_key: dict[str, tuple[float, dict]] = {}
    common_words: set[str] = set()
    for filename in files:
        path = WORD_DICT_DIR / filename
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, list):
            continue
        is_common = filename == LOCAL_COMMON_FILE
        for raw in data:
            if not isinstance(raw, dict):
                continue
            k = index_key(raw.get('word'))
            if not k:
                continue
            if is_common:
                common_words.add(k)
            score = word_richness(raw)
            trimmed = trim_entry(raw)
            prev = best_by_key.get(k)
            if prev is None:
                best_by_key[k] = (score, trimmed)
            elif score > prev[0]:
                best_by_key[k] = (score, merge_entries(trimmed, prev[1]))
            else:
                best_by_key[k] = (prev[0], merge_entries(prev[1], trimmed))
    return best_by_key, common_words


def lean_entry(entry: dict) -> dict:
    lean: dict = {'word': entry['word'], 'trans': entry.get('trans') or []}
    if entry.get('phonetic0'):
        lean['phonetic0'] = entry['phonetic0']
    if entry.get('phonetic1'):
        lean['phonetic1'] = entry['phonetic1']
    return lean


def merge_ecdict_into(base: dict, ecdict_entry: dict) -> dict:
    out = dict(base)
    if not out.get('phonetic0') and ecdict_entry.get('phonetic0'):
        out['phonetic0'] = ecdict_entry['phonetic0']
    if not out.get('phonetic1') and ecdict_entry.get('phonetic1'):
        out['phonetic1'] = ecdict_entry['phonetic1']
    extra = [t for t in (ecdict_entry.get('trans') or []) if (t.get('cn') or '').strip()]
    out['trans'] = merge_entries(out, {'trans': extra}).get('trans') or []
    return out


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Build TypeScene lookup_index.json from MIT ECDICT')
    parser.add_argument('--local', action='store_true', help='强制生成 lookup_index.local.json')
    parser.add_argument('--no-local', action='store_true', help='不生成 lookup_index.local.json')
    parser.add_argument('--ecdict', default=None, help='ECDICT ecdict.csv 路径')
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args(sys.argv[1:])
    ecdict_path = resolve_ecdict_path(args.ecdict)
    if ecdict_path is None:
        expected = Path(tempfile.gettempdir()) / 'ecdict-src' / 'ecdict.csv'
        print('未找到 MIT 许可的 ECDICT 数据文件 ecdict.csv。', file=sys.stderr)
        print(f'请下载到 {expected}（或用 --ecdict / 环境变量 ECDICT_CSV 指定）：', file=sys.stderr)
        print(f'  curl -L --fail --create-dirs -o "{expected}" {ECDICT_URL}', file=sys.stderr)
        sys.exit(1)

    own_best, _ = load_word_files(OWN_PUBLIC_FILES)
    own_keys = set(own_best.keys())
    force_keys = set(CURATED_PRIMARY_TRANS.keys()) | own_keys
    hyphen_keys = {k for k in own_keys if '-' in k}

    ecdict_entries, ecdict_common, row_count = load_ecdict(ecdict_path, force_keys, hyphen_keys)

    # 公开词表：ECDICT 为主体，仓库自有词库（CET4_T / WPME_Roots）覆盖同词头并补充 ECDICT 缺失词
    public_full: dict[str, dict] = {}
    for key, entry in ecdict_entries.items():
        public_full[key] = entry
    for key, (_score, own_entry) in own_best.items():
        if key in ecdict_entries:
            public_full[key] = merge_ecdict_into(own_entry, ecdict_entries[key])
        else:
            public_full[key] = own_entry

    public_words_list = [public_full[k] for k in sorted(public_full.keys())]
    apply_curated_overrides(public_words_list)
    public_full = {index_key(item.get('word')): item for item in public_words_list}

    public_common = sorted(k for k in ecdict_common if k in public_full)

    public_payload = {
        'version': 1,
        'words': [lean_entry(item) for item in public_words_list],
        'common': public_common,
    }
    public_encoded = json.dumps(public_payload, ensure_ascii=False, separators=(',', ':'))
    OUT_FILE.write_text(public_encoded, encoding='utf-8')
    public_mb = OUT_FILE.stat().st_size / (1024 * 1024)
    print(
        f'Loaded ECDICT {ecdict_path}: {row_count} rows -> '
        f'{len(ecdict_entries)} selected entries, {len(ecdict_common)} common'
    )
    print(
        f'Built {OUT_FILE}: {len(public_words_list)} unique words, '
        f'{len(public_common)} common words, {public_mb:.2f} MB'
    )

    has_local_dicts = any(
        (WORD_DICT_DIR / name).exists()
        for name in LOCAL_SOURCE_FILES
        if name not in OWN_PUBLIC_FILES
    )
    want_local = args.local or (has_local_dicts and not args.no_local)
    if not want_local:
        return

    local_best, local_common = load_word_files(LOCAL_SOURCE_FILES)
    local_full: dict[str, dict] = {k: dict(v) for k, v in public_full.items()}
    for key, (score, local_entry) in local_best.items():
        prev = local_full.get(key)
        if prev is None:
            local_full[key] = local_entry
        elif score >= word_richness(prev):
            local_full[key] = merge_entries(local_entry, prev)
        else:
            local_full[key] = merge_entries(prev, local_entry)

    local_words_list = [local_full[k] for k in sorted(local_full.keys())]
    apply_curated_overrides(local_words_list)
    local_common_list = sorted(set(public_common) | local_common)
    local_payload = {
        'version': 1,
        'words': local_words_list,
        'common': local_common_list,
    }
    local_encoded = json.dumps(local_payload, ensure_ascii=False, separators=(',', ':'))
    LOCAL_OUT_FILE.write_text(local_encoded, encoding='utf-8')
    local_mb = LOCAL_OUT_FILE.stat().st_size / (1024 * 1024)
    print(
        f'Built {LOCAL_OUT_FILE}: {len(local_words_list)} unique words, '
        f'{len(local_common_list)} common words, {local_mb:.2f} MB'
    )


if __name__ == '__main__':
    main()
