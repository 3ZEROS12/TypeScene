#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
refine-dicts.py — 清洗并分层 10 本词库的释义(trans)与旧词源(etymology)

原则：
1. 保持每个词库数组长度与词序 100% 不变（兼容 IndexedDB 的 lastLearnIndex）。
2. 不改动 backups/、sentences、phrases、relWords、synos。
3. 清理牛津/朗文等词库残留的英文大段爬虫废料、错乱缩写(ARTabbr.)、空壳词性标签与缺漏释义。
4. 通过 trans[].frequency (2=核心常用义, 1=常见延伸义, 0=次要/冷僻义) 实现主次分层，
   供 TranslationList.vue「核心义大字突出 + 次要义折叠」直接消费。
5. 去重压缩冗余的旧 etymology 多段网文，每词最多保留 1 条精炼条目。
"""
import json
import os
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / 'public' / 'dicts' / 'en' / 'word'

DICT_FILES = [
    'CET4_T.json',
    'IELTS_3_T.json',
    'IELTSVocabularyBible.json',
    'IELTSKingLu807.json',
    'IELTS_reading_test_points.json',
    'IELTS_tinglichangjing.json',
    'Longman_Communication_3000.json',
    'Oxford5000.json',
    'Oxford5000_Advanced.json',
    'TOEFL_Writing_HighFreq.json',
]

# 明确手工补充 / 纠偏（针对全库查不到或上游残破严重的条目）
MANUAL_TRANS = {
    'methane': [{'pos': 'n.', 'cn': '甲烷，沼气'}],
    'moderation': [{'pos': 'n.', 'cn': '适度，节制；温和，克制'}],
    'semantic': [{'pos': 'adj.', 'cn': '语义的，词义的'}],
    'rehabilitate': [{'pos': 'v.', 'cn': '使恢复（健康/正常生活）；修复；恢复名誉'}],
    'condone': [{'pos': 'v.', 'cn': '宽恕，纵容，容忍（错误行为）'}],
    'overlapping': [{'pos': 'adj.', 'cn': '重叠的，交叉的'}, {'pos': 'v.', 'cn': '重叠（overlap 的现在分词）'}],
    'cognition': [{'pos': 'n.', 'cn': '认知，认识能力'}],
    'fieldwork': [{'pos': 'n.', 'cn': '实地调查，野外考察'}],
    'verification': [{'pos': 'n.', 'cn': '核实，验证，查证'}],
    'swivel': [{'pos': 'v.', 'cn': '旋转，转动'}, {'pos': 'n.', 'cn': '旋转接头，转环'}],
    'solidify': [{'pos': 'v.', 'cn': '凝固，固化；使稳固，巩固'}],
    'corpus': [{'pos': 'n.', 'cn': '语料库；文集，汇编'}],
    'prowess': [{'pos': 'n.', 'cn': '高超技艺，非凡本领；英勇'}],
    'gloss': [{'pos': 'n.', 'cn': '光泽；注释，简注'}, {'pos': 'v.', 'cn': '掩饰，粉饰；加光泽'}],
    'truce': [{'pos': 'n.', 'cn': '休战，停战协议'}],
    'smother': [{'pos': 'v.', 'cn': '使窒息；闷熄；抑制，掩盖；厚厚地覆盖'}],
    'onslaught': [{'pos': 'n.', 'cn': '猛攻，猛烈冲击'}],
    'campfire': [{'pos': 'n.', 'cn': '篝火，营火'}],
    'seismic': [{'pos': 'adj.', 'cn': '地震的；重大的，撼动格局的'}],
    'frigid': [{'pos': 'adj.', 'cn': '严寒的，冰冷的；冷淡的'}],
    'gush': [{'pos': 'v.', 'cn': '涌出，喷出；滔滔不绝地说'}, {'pos': 'n.', 'cn': '涌流，迸发'}],
    'ecologist': [{'pos': 'n.', 'cn': '生态学家'}],
    'throng': [{'pos': 'n.', 'cn': '人群，大群'}, {'pos': 'v.', 'cn': '群集，挤满'}],
    'beak': [{'pos': 'n.', 'cn': '鸟喙，鸟嘴'}],
    'bristle': [{'pos': 'n.', 'cn': '短而硬的毛；猪鬃'}, {'pos': 'v.', 'cn': '发怒；竖起；布满'}],
    'craftsman': [{'pos': 'n.', 'cn': '工匠，手艺人，能工巧匠'}],
    'arabian': [{'pos': 'adj.', 'cn': '阿拉伯的，阿拉伯人的'}, {'pos': 'n.', 'cn': '阿拉伯人'}],
    'ooze': [{'pos': 'v.', 'cn': '渗出，缓缓流出；洋溢着'}, {'pos': 'n.', 'cn': '淤泥，软泥'}],
    'ignition': [{'pos': 'n.', 'cn': '点火，点燃；汽车点火开关'}],
    'around the corner to theright': [{'pos': 'phr.', 'cn': '在拐角右转处'}],
    'mommy': [{'pos': 'n.', 'cn': '妈咪，妈妈'}],
    'decapitate': [{'pos': 'v.', 'cn': '斩首，杀头；取消（领导层）'}],
    'collate': [{'pos': 'v.', 'cn': '核对，校勘；整理（资料/书页）'}],
    'demerit': [{'pos': 'n.', 'cn': '缺点，短处；过失，记过处分'}],
    'cd-rom': [{'pos': 'n.', 'cn': '只读光盘'}],
    'cheat of': [{'pos': 'phr.', 'cn': '骗取某人的（钱财/权利）'}],
    'disagree with doing': [{'pos': 'phr.', 'cn': '反对做某事；不赞成做'}],
    'limit to': [{'pos': 'phr.', 'cn': '把……限制在……'}],
    'look on with': [{'pos': 'phr.', 'cn': '带着……（态度）旁观'}],
    'stay out of': [{'pos': 'phr.', 'cn': '不介入，避开，待在……之外'}],
    'the unexpected': [{'pos': 'n.', 'cn': '意外的事情，意想不到的情况'}],
    "o'clock": [{'pos': 'adv.', 'cn': '……点钟'}],
    'a couple': [{'pos': 'phr.', 'cn': '几个，一对，两三个'}],
    'add on': [{'pos': 'phr.', 'cn': '添加，附加'}, {'pos': 'n.', 'cn': '附件，附加装置'}],
    'add up': [{'pos': 'phr.', 'cn': '加起来；合计；说得通，合乎情理'}],
    'aside-from': [{'pos': 'phr.', 'cn': '除……之外（还）'}],
    'attend-to': [{'pos': 'phr.', 'cn': '处理，照料；专心于'}],
    'base-on': [{'pos': 'phr.', 'cn': '以……为基础，基于'}],
    'be left over': [{'pos': 'phr.', 'cn': '剩余，留下'}],
    'beat up': [{'pos': 'phr.', 'cn': '痛打，殴打'}, {'pos': 'adj.', 'cn': '破旧的，损毁的（beat-up）'}],
    'change round': [{'pos': 'phr.', 'cn': '对调，互换；改变（顺序/计划）'}],
    'chop down': [{'pos': 'phr.', 'cn': '砍倒，伐倒'}],
    'eat out': [{'pos': 'phr.', 'cn': '出去吃，下馆子'}],
    'fit in': [{'pos': 'phr.', 'cn': '适应，融洽相处；挤出时间'}],
    'function as': [{'pos': 'phr.', 'cn': '充当，起到……的作用'}],
    'get round': [{'pos': 'phr.', 'cn': '四处走动；传开；避开，绕过'}],
    'get round to': [{'pos': 'phr.', 'cn': '终于抽出时间做某事'}],
    'go out with': [{'pos': 'phr.', 'cn': '与……交往，约会'}],
    'go through with': [{'pos': 'phr.', 'cn': '坚持把……做完'}],
    'hand round': [{'pos': 'phr.', 'cn': '依次传递，分发'}],
    'hang on to': [{'pos': 'phr.', 'cn': '紧握住，抓牢；保留，不放弃'}],
    'long standing': [{'pos': 'adj.', 'cn': '长期存在的，由来已久的'}],
    'match up': [{'pos': 'phr.', 'cn': '相配，吻合；使匹配'}],
    'meet up': [{'pos': 'phr.', 'cn': '碰面，相聚'}],
    'mistake for': [{'pos': 'phr.', 'cn': '把……误认为……'}],
    'pass round': [{'pos': 'phr.', 'cn': '传阅，分发'}],
    'play about': [{'pos': 'phr.', 'cn': '嬉闹，摆弄，不认真对待'}],
    'push about': [{'pos': 'phr.', 'cn': '推搡，摆布，欺负'}],
    'show round': [{'pos': 'phr.', 'cn': '带领……参观'}],
    'so called': [{'pos': 'adj.', 'cn': '所谓的，号称的'}],
    'think of as': [{'pos': 'phr.', 'cn': '把……看作，认为……是'}],
    'well being': [{'pos': 'n.', 'cn': '幸福，安康，福祉'}],
    'well known': [{'pos': 'adj.', 'cn': '众所周知的，出名的'}],
    'ad': [{'pos': 'n.', 'cn': '广告'}, {'pos': 'abbr.', 'cn': '公元（A.D.）'}],
    'across': [
        {'pos': 'prep.', 'cn': '穿过，横过；在……对面；遍及'},
        {'pos': 'adv.', 'cn': '横过，在对面；宽'},
    ],
    'fall': [
        {'pos': 'v.', 'cn': '落下，跌倒；下降；变成（连系动词）'},
        {'pos': 'n.', 'cn': '落下；下降；秋天（美）'},
    ],
    'feel': [
        {'pos': 'v.', 'cn': '感觉，觉得；触摸；认为（连系动词）'},
        {'pos': 'n.', 'cn': '感觉；触觉；氛围'},
    ],
    'keep': [
        {'pos': 'v.', 'cn': '保持，保留；继续；遵守（连系动词）'},
        {'pos': 'n.', 'cn': '生计，生活费'},
    ],
    'smell': [
        {'pos': 'v.', 'cn': '闻到，嗅；发出……气味（连系动词）'},
        {'pos': 'n.', 'cn': '气味，臭味；嗅觉'},
    ],
    'stand': [
        {'pos': 'v.', 'cn': '站立；忍受；位于；处于（某种状态）'},
        {'pos': 'n.', 'cn': '立场；看台；摊位'},
    ],
    'stay': [
        {'pos': 'v.', 'cn': '停留，待；保持（连系动词）'},
        {'pos': 'n.', 'cn': '停留，逗留'},
    ],
    'remain': [
        {'pos': 'v.', 'cn': '保持，仍然是；留下，剩余'},
    ],
    'save': [
        {'pos': 'v.', 'cn': '拯救；节省；保存，储存'},
        {'pos': 'prep.', 'cn': '除……之外'},
    ],
    'work out': [
        {'pos': 'phr.', 'cn': '解决，算出；锻炼身体；结果顺利'}],
    'halfway': [
        {'pos': 'adv.', 'cn': '在半途，到一半；部分地'},
        {'pos': 'adj.', 'cn': '中途的，不彻底的'},
    ],
    'nationwide': [
        {'pos': 'adj.', 'cn': '全国性的，全国范围的'},
        {'pos': 'adv.', 'cn': '在全国范围内'},
    ],
    'tenth': [
        {'pos': 'num.', 'cn': '第十；十分之一'},
    ],
    'twelfth': [
        {'pos': 'num.', 'cn': '第十二；十二分之一'},
    ],
    'thanks': [
        {'pos': 'n.', 'cn': '感谢，谢意'},
        {'pos': 'int.', 'cn': '谢谢'},
    ],
    'ok': [
        {'pos': 'adj.', 'cn': '可以的，还好的；安全的'},
        {'pos': 'adv.', 'cn': '行，好'},
        {'pos': 'int.', 'cn': '好，行（表示同意）'},
    ],
    'frequent': [
        {'pos': 'adj.', 'cn': '频繁的，经常发生的'},
        {'pos': 'v.', 'cn': '常去，常到（某地）'},
    ],
    'harbour': [{'pos': 'n.', 'cn': '海港，港口；避难所'}, {'pos': 'v.', 'cn': '怀有（想法）；庇护'}],
    'foster': [{'pos': 'v.', 'cn': '培养，促进；抚养，领养'}, {'pos': 'adj.', 'cn': '收养的，代养的'}],
    'fahrenheit': [{'pos': 'adj.', 'cn': '华氏的，华氏温标的'}, {'pos': 'n.', 'cn': '华氏温度计'}],
    'best': [
        {'pos': 'adj.', 'cn': '最好的；最愉快的；最合适的'},
        {'pos': 'adv.', 'cn': '最好地，最出色地；最高程度地'},
        {'pos': 'n.', 'cn': '最好的人（或事物）；最佳状态'},
        {'pos': 'v.', 'cn': '打败，胜过'},
    ],
    'chop off': [{'pos': 'phr.', 'cn': '切下，剪掉，砍掉'}],
    'curl up': [{'pos': 'phr.', 'cn': '蜷缩，蜷卧'}],
    'date back': [{'pos': 'phr.', 'cn': '追溯到，始于（某个年代）'}],
    'decide on': [{'pos': 'phr.', 'cn': '选定，决定采用'}],
    'do up': [{'pos': 'phr.', 'cn': '装饰，修缮；系紧，扣好；梳拢'}],
    'frighten away/off': [{'pos': 'phr.', 'cn': '吓走，吓跑'}],
    'go away': [{'pos': 'phr.', 'cn': '离开，走开；消失，结束'}],
    'go to': [{'pos': 'phr.', 'cn': '前往；进入（某种状态）；归属，授予'}],
    'hand back': [{'pos': 'phr.', 'cn': '退回，交还'}],
    'hang about with': [{'pos': 'phr.', 'cn': '与……常待在一起，结伴闲逛'}],
    'hang around with': [{'pos': 'phr.', 'cn': '与……常待在一起，结伴闲逛'}],
    'happen to': [{'pos': 'phr.', 'cn': '发生在……身上，降临到'}],
    'have back': [{'pos': 'phr.', 'cn': '收回；欢迎回来，重聚'}],
    'heat up': [{'pos': 'phr.', 'cn': '变热，加热；激烈起来'}],
    'hire out': [{'pos': 'phr.', 'cn': '出租；受雇，外派工作'}],
    'identify with': [{'pos': 'phr.', 'cn': '产生共鸣，认同；把……等同于'}],
    'insist on doing': [{'pos': 'phr.', 'cn': '坚持要做某事，执意'}],
    'lie around': [{'pos': 'phr.', 'cn': '闲散地待着；凌乱地摊放'}],
    'live together': [{'pos': 'phr.', 'cn': '同居，一起生活'}],
    'look out for': [{'pos': 'phr.', 'cn': '留心，提防；照看'}],
    'meet with': [{'pos': 'phr.', 'cn': '遇到，遭到（反应）；与……会面'}],
    'miss out': [{'pos': 'phr.', 'cn': '错过（机会），遗漏'}],
    'move in': [{'pos': 'phr.', 'cn': '搬进（新居）；逼近'}],
    'note down': [{'pos': 'phr.', 'cn': '记下，记录'}],
    'old fashioned': [{'pos': 'adj.', 'cn': '老式的，守旧的，过时的'}],
    'own up': [{'pos': 'phr.', 'cn': '坦白，承认（犯错）'}],
    'pack up': [{'pos': 'phr.', 'cn': '收拾行李，打包；停止工作'}],
    'pay out': [{'pos': 'phr.', 'cn': '支付，支出（大笔款项）'}],
    'plug in': [{'pos': 'phr.', 'cn': '接通电源，插上插头；填入'}, {'pos': 'n.', 'cn': '插件（plug-in）'}],
    'print off': [{'pos': 'phr.', 'cn': '打印出来'}],
    'read out': [{'pos': 'phr.', 'cn': '大声读出，宣读'}, {'pos': 'n.', 'cn': '读数，显示内容（readout）'}],
    'read over': [{'pos': 'phr.', 'cn': '通读，仔细审阅'}],
    'remind of': [{'pos': 'phr.', 'cn': '使想起，提醒'}],
    'rule out': [{'pos': 'phr.', 'cn': '排除（可能性），否决'}],
    'run out': [{'pos': 'phr.', 'cn': '用完，耗尽；到期，结束'}],
    'scare off': [{'pos': 'phr.', 'cn': '吓跑，吓退'}],
    'seal off': [{'pos': 'phr.', 'cn': '封锁，封闭（区域）'}],
    'see about': [{'pos': 'phr.', 'cn': '处理，着手安排'}],
    'sell off': [{'pos': 'phr.', 'cn': '低价抛售，甩卖；清仓'}],
    'shut in': [{'pos': 'phr.', 'cn': '把……关在里面；围住'}],
    'start up': [{'pos': 'phr.', 'cn': '创办，开办；发动，启动'}, {'pos': 'n.', 'cn': '初创企业（start-up）'}],
    'stressed': [{'pos': 'adj.', 'cn': '紧张的，焦虑的，承受压力的'}],
    'tell off': [{'pos': 'phr.', 'cn': '责骂，训斥'}],
    'think up': [{'pos': 'phr.', 'cn': '想出，发明，虚构出'}],
    'tie up': [{'pos': 'phr.', 'cn': '捆绑；占用（时间/资金）；使忙得不可开交'}],
    'tip over': [{'pos': 'phr.', 'cn': '打翻，倾倒'}],
    'the unemployed': [{'pos': 'n.', 'cn': '失业人员，无业者'}],
    'walk out': [{'pos': 'phr.', 'cn': '罢工，退席；离弃'}, {'pos': 'n.', 'cn': '罢工，退席抗议（walkout）'}],
    'walk up': [{'pos': 'phr.', 'cn': '走近，走上前'}],
    'wash off': [{'pos': 'phr.', 'cn': '洗掉，冲去'}],
    'wash out': [{'pos': 'phr.', 'cn': '洗净；冲毁；（因雨）取消'}, {'pos': 'n.', 'cn': '彻底失败（washout）'}],
    'write back': [{'pos': 'phr.', 'cn': '回信，回复'}],
}

# 常见的冷僻 / 行业 / 古旧标签（命中的子义项优先降级为次要义）
RARE_TAG_RE = re.compile(
    r'[<\[](?:史|古|旧|俚|法律|法|医|生|化|物|数|天|地|矿|宗|哲|音|建|农|军|体|气|航|印|电|计|纺|澳新|美|英|苏格兰|西印度|罕|书|文|委婉|忌|非正|非正式)[^>\]]*[>\]]'
    r'|【(?:史|古|天|数|物|化|医|计|法|军|音|体|地|地物|环境|生|植|动|宗|语|文|正式|非正式|俚|罕)】'
)

# 上游爬虫粘连的大写缩写后缀垃圾（如 AGEabbr. Aerospace..., cAMP(=...), Superlative of good）
ABBR_TAIL_RE = re.compile(
    r'(?:\s*[A-Za-z0-9\-/]+\s*abbr\.|(?<![a-z])[A-Z]{2,}[a-z]*abbr\.)[\s\S]*$'
)
OX_PREFIX_DUMP_RE = re.compile(r'\([a-zA-Z]{2,}\)\s*[\u4e00-\u9fff]')
TAG_ONLY_RE = re.compile(r'^(?:【[^】]{1,8}】|<[^>]{1,10}>|\[[^\]]{1,10}\]|\s)+$')
BAD_FRAGMENT_RE = re.compile(r'^(?:&.*|n\.|v\.|vt\.|vi\.|adj\.|adv\.|prep\.|art\.|pron\.|abbr\.|nou|ad|Ⅰ|Ⅱ|Ⅲ|also)$', re.I)

POS_NORM = {
    'a': 'adj.',
    'a.': 'adj.',
    'adj': 'adj.',
    'adv': 'adv.',
    'n': 'n.',
    'v': 'v.',
    'vt': 'vt.',
    'vi': 'vi.',
    'vt.&vi.': 'v.',
    'vt. & vi.': 'v.',
    'vi.&vt.': 'v.',
    'prep': 'prep.',
    'conj': 'conj.',
    'pron': 'pron.',
    'int': 'int.',
    'interj': 'int.',
    'num': 'num.',
    'art': 'art.',
    'aux': 'aux.',
    'abbr': 'abbr.',
    'phr': 'phr.',
}


def norm_pos(pos: str) -> str:
    p = (pos or '').strip()
    if not p:
        return ''
    return POS_NORM.get(p.lower(), p)


def clean_cn_text(cn: str) -> str:
    if not cn:
        return ''
    s = cn.strip()

    # 0) 去掉已知软件/人名百科废料
    if '由Microsoft公司研制的' in s:
        s = re.sub(r'\s*Outlook由Microsoft公司研制的.*$', '', s).strip()
        if not s:
            return ''
    if re.search(r'[（(]①姓氏|生于[\u4e00-\u9fff]+的[\u4e00-\u9fff]+学家', s):
        return ''

    # 1) 丢弃牛津爬虫错位片段（整段英文或 ENTRIES FOUND）
    if 'ENTRIES FOUND' in s or "Learner's definition of" in s or 'Definition of ' in s:
        return ''
    if re.match(r'^(?:n\.|v\.|adj\.|adv\.|=|informal1:)\s*[A-Za-z]', s):
        en_words = re.findall(r'[A-Za-z]+', s)
        zh_chars = re.findall(r'[\u4e00-\u9fff]', s)
        if len(en_words) > len(zh_chars):
            return ''

    # 2) 剥离粘连的缩写垃圾尾巴（如 ...AGEabbr. Aerospace Ground Equipment ...）
    s = ABBR_TAIL_RE.sub('', s).strip()
    # 剥离 cAMP(=...), Superlative of ... , Cap摩羯座 , 尾随大写人名Bell
    s = re.sub(r'[A-Za-z]{2,}\([^)]*\)\s*[\u4e00-\u9fff]+.*$', '', s).strip()
    s = re.sub(r'Superlative of\s+[A-Za-z]+\s*$', '', s, flags=re.I).strip()
    s = re.sub(r'[〈<]?[英美]?[〉>]?[A-Z][a-z]+[\u4e00-\u9fff·]+[(（]姓氏[)）].*$', '', s).strip()
    s = re.sub(r'[A-Z][a-z]+[\u4e00-\u9fff·]{1,12}[(（]{1,2}\d{4}.*$', '', s).strip()
    s = re.sub(r'(?<=[\u4e00-\u9fff])[A-Z][a-z]{1,15}(?:[\u4e00-\u9fff]{2,6}座)?$', '', s).strip()
    # 修复常见误写 POS 粘连，例如 best -> 最高程度地；最好地，最出色地；最适合地
    s = re.sub(r'；+$', '', s).strip()

    # 3) 处理 ad 这种 "(adaptor) 改编者(addenda) 补遗..." 串接错词头垃圾
    if len(re.findall(r'\([a-zA-Z]{3,}\)\s*[\u4e00-\u9fff]', s)) >= 3:
        # 只保留第一个英文括号之前的中文部分（如果有的话）
        first_m = OX_PREFIX_DUMP_RE.search(s)
        if first_m:
            head = s[:first_m.start()].strip()
            s = head if re.search(r'[\u4e00-\u9fff]', head) else ''

    # 4) 如果英文单词数异常多且中文很少，基本是爬虫例句/英语解释漏网（排除括号里的英文全称如 atm）
    s_no_paren = re.sub(r'[（(][^）)]*[）)]', '', s)
    en_words = re.findall(r'[A-Za-z]+', s_no_paren)
    zh_chars = re.findall(r'[\u4e00-\u9fff]', s_no_paren) or re.findall(r'[\u4e00-\u9fff]', s)
    if not zh_chars:
        return ''
    if len(en_words) >= 10 and len(zh_chars) < len(en_words) * 2:
        return ''

    # 修复 "成为……的；动机" / "激发…的；积极性" 断句错位
    s = re.sub(r'([…\.]+)的[；;]\s*(?=[\u4e00-\u9fff])', r'\1的', s)
    # 5) 清理尾部残缺标点、孤立领域标签
    if TAG_ONLY_RE.match(s) or BAD_FRAGMENT_RE.match(s):
        return ''

    # 把被空格粘连的【标签】前补上分号
    s = re.sub(r'(?<=[\u4e00-\u9fff）)])\s+(?=【|<)', '；', s)
    # 清理类似 "（不顾…）离弃，遗弃（不得已而）舍弃" 这种缺分号的粘连括注
    s = re.sub(r'(?<=[\u4e00-\u9fff])\s*(?=[（(][^）)]{4,}[）)][\u4e00-\u9fff])', '；', s)
    # 多余空白压成顿号或分号（避免英文词组内部空格被删）
    s = re.sub(r'(?<=[\u4e00-\u9fff）)])\s{2,}(?=[\u4e00-\u9fff（(])', '；', s)
    s = re.sub(r'(?<=[\u4e00-\u9fff）)])\s+(?=[\u4e00-\u9fff])', '；', s)
    s = re.sub(r'[；;]{2,}', '；', s)
    s = s.strip(' ；;，,')
    return s


def strip_long_parens(clause: str) -> str:
    """提炼核心释义用的轻度去括注：保留 <= 4 字短括注，去掉冗长补充说明。"""
    def _repl(m):
        inner = m.group(1)
        # 保留“（使）”、“（人）”等极短语法括注，其余长说明折叠到次要义
        if len(inner) <= 3 and not re.search(r'[A-Za-z=…]', inner):
            return m.group(0)
        return ''

    res = re.sub(r'[（(]([^）)]*)[）)]', _repl, clause)
    res = re.sub(r'^[（(][^）)]*[）)]\s*', lambda m: m.group(0) if len(m.group(0)) <= 5 else '', res)
    res = re.sub(r'^(?:【[^】]+】|<[^>]+>)\s*', '', res)
    res = re.sub(r'[，,]{2,}', '，', res).strip(' ；;，,、')
    return res


def split_clauses(cn: str) -> list[str]:
    # 先按 ； / ; 切分，只在括号外部切分
    clauses = []
    buf = []
    depth = 0
    for ch in cn:
        if ch in '（(<【[':
            depth += 1
        elif ch in '）)>】]' and depth > 0:
            depth -= 1
        if ch in '；;' and depth == 0:
            part = ''.join(buf).strip(' ；;，,')
            if part:
                clauses.append(part)
            buf = []
        else:
            buf.append(ch)
    tail = ''.join(buf).strip(' ；;，,')
    if tail:
        clauses.append(tail)
    return clauses


def tier_trans_list(trans_list: list[dict], word: str) -> list[dict]:
    """把同一词条的 trans 清洗并按 POS 合并、分出核心(2)与次要(0/1)。"""
    key = word.strip().lower()
    if key in MANUAL_TRANS:
        base = MANUAL_TRANS[key]
        out = []
        for idx, item in enumerate(base):
            out.append({
                'pos': norm_pos(item.get('pos', '')),
                'cn': item['cn'],
                'frequency': 2 if idx < 2 else 1,
            })
        return out

    # 1. 按词性收集所有干净子句
    pos_order = []
    pos_clauses: dict[str, list[str]] = {}
    for item in trans_list or []:
        pos = norm_pos(item.get('pos', ''))
        raw_cn = (item.get('cn') or '').strip()
        if not pos:
            m_pos = re.match(r'^(vt\.|vi\.|v\.|adj\.|adv\.|n\.|prep\.|conj\.|pron\.|int\.|num\.)\s*(.+)$', raw_cn)
            if m_pos and re.search(r'[\u4e00-\u9fff]', m_pos.group(2)):
                pos = norm_pos(m_pos.group(1))
                raw_cn = m_pos.group(2)
        cn = clean_cn_text(raw_cn)
        if not cn:
            continue
        for c in split_clauses(cn):
            if not c or TAG_ONLY_RE.match(c) or BAD_FRAGMENT_RE.match(c):
                continue
            if pos not in pos_clauses:
                pos_order.append(pos)
                pos_clauses[pos] = []
            if c not in pos_clauses[pos]:
                pos_clauses[pos].append(c)

    if not pos_order:
        return []

    # 如果某词既有有词性的又有空词性的，且空词性只是无意义的补丁，保留；若全空保持空
    # 对词性排序：常用整词词性(v./n./adj./adv.)保持原词典顺位；全为[古]/[罕]的词性排后；vt./vi. 排在常用主词性之后
    POS_RANK = {'n.': 0, 'v.': 0, 'adj.': 0, 'adv.': 0, 'vt.': 2, 'vi.': 3, 'prep.': 4, 'conj.': 5, 'pron.': 6, 'phr.': 7, '': 8, 'num.': 8, 'art.': 8, 'int.': 9, 'abbr.': 10}
    pos_idx_map = {p: i for i, p in enumerate(pos_order)}
    def pos_sort_key(p):
        clauses = pos_clauses[p]
        all_rare = all(bool(RARE_TAG_RE.search(c)) for c in clauses)
        return (1 if all_rare else 0, POS_RANK.get(p, 8), pos_idx_map[p])

    pos_order = sorted(pos_order, key=pos_sort_key)

    result = []
    primary_pos_budget = 2
    for pos_idx, pos in enumerate(pos_order):
        clauses = pos_clauses[pos]
        # 把不带冷僻标签的排前面
        normal = [c for c in clauses if not RARE_TAG_RE.search(c)]
        rare = [c for c in clauses if RARE_TAG_RE.search(c)]
        ordered = normal + rare

        is_primary_pos = pos_idx < primary_pos_budget and pos not in ('abbr.',) and bool(normal)
        core_parts = []
        extra_parts = []

        for c in ordered:
            is_rare_clause = bool(RARE_TAG_RE.search(c))
            short = strip_long_parens(c)
            if (
                is_primary_pos
                and not is_rare_clause
                and len(core_parts) < 2
                and short
                and sum(len(x) for x in core_parts) + len(short) <= 28
            ):
                core_parts.append(short)
                # 如果核心提炼去掉了较长的具体搭配/括注，把原句留到次要层以免信息丢失
                if len(c) - len(short) >= 8:
                    extra_parts.append(c)
            else:
                extra_parts.append(c)

        # 保底：如果主词性全被标成 rare（如专业词汇），至少抬第一个成 core
        if not core_parts and ordered:
            first = ordered[0]
            short_first = strip_long_parens(first) or first
            core_parts.append(short_first[:28])
            if first in extra_parts:
                extra_parts.remove(first)
            if len(first) - len(short_first) >= 8:
                extra_parts.insert(0, first)

        if core_parts:
            result.append({
                'pos': pos,
                'cn': '；'.join(core_parts),
                'frequency': 2 if is_primary_pos else 1,
            })
        if extra_parts:
            # 去重且避免和 core 完全一样
            core_str = '；'.join(core_parts)
            dedup_extra = [e for e in extra_parts if e != core_str]
            if dedup_extra:
                result.append({
                    'pos': pos,
                    'cn': '；'.join(dedup_extra),
                    'frequency': 0,
                })

    return result


def clean_etymology(etyms: list[dict]) -> list[dict]:
    """保留最多 1 条最清晰、去除了重复音标行与引流模板的原始词源。"""
    if not etyms:
        return []
    candidates = []
    for e in etyms:
        t = (e.get('t') or '').strip()
        d = (e.get('d') or '').strip()
        if not d:
            continue
        # 跳过纯互相引用的空壳条目
        if re.match(r'^词源解释见\s*[A-Za-z\-]+\s*词条', d):
            continue
        # 跳过只写“词根词缀：...”的（已由 word_roots.json 更好承担）
        lines = [ln.strip() for ln in d.splitlines() if ln.strip()]
        filtered_lines = []
        for ln in lines:
            if ln.startswith('词根词缀：') or ln.startswith('词根词缀:'):
                continue
            if ln.startswith('发音释义：') or re.match(r"^[a-zA-Z\-]+：\s*\[", ln):
                continue
            filtered_lines.append(ln)
        cleaned = '\n'.join(filtered_lines).strip()
        if len(cleaned) < 12:
            continue
        # 偏爱简洁、解释清晰的段落（18~240 字得分高）
        score = 100 - abs(len(cleaned) - 90) * 0.25
        if '同源' in cleaned or '拉丁' in cleaned or '希腊' in cleaned:
            score += 15
        candidates.append((score, {'t': t, 'd': cleaned[:280]}))

    if not candidates:
        return []
    candidates.sort(key=lambda x: -x[0])
    return [candidates[0][1]]


def build_cross_dict_pool():
    pool = {}
    for fn in DICT_FILES:
        p = BASE / fn
        if not p.exists():
            continue
        for item in json.loads(p.read_text('utf-8')):
            w = (item.get('word') or '').strip().lower()
            if not w:
                continue
            ts = item.get('trans') or []
            cleaned = tier_trans_list(ts, w)
            if cleaned:
                cur_best = pool.get(w)
                if not cur_best or sum(len(x['cn']) for x in cleaned) > sum(len(x['cn']) for x in cur_best):
                    pool[w] = cleaned
    return pool


def main():
    pool = build_cross_dict_pool()
    for fn in DICT_FILES:
        p = BASE / fn
        data = json.loads(p.read_text('utf-8'))
        before_no_trans = sum(1 for w in data if not w.get('trans'))
        before_multi_etym = sum(1 for w in data if len(w.get('etymology') or []) > 1)

        for item in data:
            w = (item.get('word') or '').strip()
            low = w.lower()
            tiered = tier_trans_list(item.get('trans') or [], w)
            if not tiered:
                # 处理 Oxford5000 "bid 1" / "can 2" 这类同形标号词
                m = re.match(r'^(.+?)\s+[123]$', low)
                lookup_key = m.group(1) if m else low
                if lookup_key in pool:
                    tiered = [dict(x) for x in pool[lookup_key]]
            if tiered:
                item['trans'] = tiered
            if item.get('etymology'):
                item['etymology'] = clean_etymology(item['etymology'])

        after_no_trans = sum(1 for w in data if not w.get('trans'))
        after_multi_etym = sum(1 for w in data if len(w.get('etymology') or []) > 1)
        after_has_freq = sum(1 for w in data if any('frequency' in t for t in w.get('trans', [])))
        p.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        print(
            f'{fn:32s} n={len(data):4d} | no_trans: {before_no_trans:2d}->{after_no_trans:2d} '
            f'| multi_etym: {before_multi_etym:4d}->{after_multi_etym:2d} | tiered={after_has_freq:4d}'
        )


if __name__ == '__main__':
    main()
