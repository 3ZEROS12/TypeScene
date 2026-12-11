#!/usr/bin/env python3
"""Build a unified, compact lookup & glossary index (lookup_index.json) for TypeScene."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORD_DICT_DIR = ROOT / 'public' / 'dicts' / 'en' / 'word'
OUT_FILE = WORD_DICT_DIR / 'lookup_index.json'
LOCAL_OUT_FILE = WORD_DICT_DIR / 'lookup_index.local.json'

SOURCE_FILES = [
    'WPME_Roots.json',
    'Oxford5000.json',
    'IELTS_3_T.json',
    'IELTSVocabularyBible.json',
    'TOEFL_Writing_HighFreq.json',
    'CET4_T.json',
    'Longman_Communication_3000.json',
]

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


def main() -> None:
    best_by_key: dict[str, tuple[float, dict]] = {}
    common_words: set[str] = set()

    for filename in SOURCE_FILES:
        path = WORD_DICT_DIR / filename
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, list):
            continue
        is_common = filename == 'Longman_Communication_3000.json'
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

    words_list = [best_by_key[k][1] for k in sorted(best_by_key.keys())]
    apply_curated_overrides(words_list)
    common_list = sorted(common_words)

    local_payload = {
        'version': 1,
        'words': words_list,
        'common': common_list,
    }
    local_encoded = json.dumps(local_payload, ensure_ascii=False, separators=(',', ':'))
    LOCAL_OUT_FILE.write_text(local_encoded, encoding='utf-8')
    local_mb = LOCAL_OUT_FILE.stat().st_size / (1024 * 1024)
    print(f'Built {LOCAL_OUT_FILE}: {len(words_list)} unique words, {len(common_list)} common words, {local_mb:.2f} MB')

    # Public lean index: headword, phonetics, short trans only (no phrases/sentences)
    public_words = []
    for item in words_list:
        lean: dict = {'word': item['word'], 'trans': item.get('trans') or []}
        if item.get('phonetic0'):
            lean['phonetic0'] = item['phonetic0']
        if item.get('phonetic1'):
            lean['phonetic1'] = item['phonetic1']
        public_words.append(lean)

    public_payload = {
        'version': 1,
        'words': public_words,
        'common': common_list,
    }
    public_encoded = json.dumps(public_payload, ensure_ascii=False, separators=(',', ':'))
    OUT_FILE.write_text(public_encoded, encoding='utf-8')
    public_mb = OUT_FILE.stat().st_size / (1024 * 1024)
    print(f'Built {OUT_FILE}: {len(public_words)} unique words, {len(common_list)} common words, {public_mb:.2f} MB')


if __name__ == '__main__':
    main()
