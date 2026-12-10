#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared builders and constants for Scenes v4 generation."""
from __future__ import annotations

CATEGORY_LABELS: dict[str, str] = {
    'campus': '校园日常',
    'study-work': '学业职场',
    'daily-life': '生活消费',
}

TONE_REGISTERS: dict[str, str] = {
    'calm': '[零粗口·通用]',
    'sarcastic': '[无脏字·带刺]',
    'firm': '[轻躁·非脏话]',
    'profane': '[强粗口·慎用]',
}

BADGE_LABELS: dict[str, str] = {
    'win': '体面拿下',
    'pyrrhic': '代价惨胜',
    'standoff': '僵局止损',
    'bitter': '憋屈无解',
    'backfire': '情绪反噬',
}


def tip(
    expr: str,
    chinglish: str,
    note: str,
    transfer: str,
    pattern: str | None = None,
    pattern_meaning: str | None = None,
    swaps: list[dict] | None = None,
) -> dict:
    res: dict = {
        'expr': expr,
        'chinglish': chinglish,
        'note': note,
        'transfer': transfer,
    }
    if pattern is not None:
        res['pattern'] = pattern
    if pattern_meaning is not None:
        res['patternMeaning'] = pattern_meaning
    if swaps is not None:
        res['swaps'] = swaps
    return res


def choice(
    cid: str,
    tone: str,
    tone_label: str,
    text: str,
    cn: str,
    nxt: str,
    tension_delta: int,
    leverage_delta: int,
    cloze: list[str],
    tips: list[dict],
    literal_cn: str | None = None,
) -> dict:
    if tone not in TONE_REGISTERS:
        raise ValueError(f'Unknown tone {tone!r} in choice {cid!r}')
    res: dict = {
        'id': cid,
        'tone': tone,
        'toneLabel': tone_label,
        'registerTag': TONE_REGISTERS[tone],
        'text': text,
        'cn': cn,
        'next': nxt,
        'tensionDelta': tension_delta,
        'leverageDelta': leverage_delta,
        'cloze': cloze,
        'tips': tips,
    }
    if literal_cn is not None:
        res['literalCn'] = literal_cn
    return res


def node(
    nid: str,
    stage: str,
    speaker: str | None = None,
    npc_text: str | None = None,
    npc_cn: str | None = None,
    choices: list[dict] | None = None,
    npc_literal_cn: str | None = None,
) -> dict:
    res: dict = {'id': nid, 'stage': stage}
    if speaker is not None:
        res['speaker'] = speaker
    if npc_text is not None:
        res['npcText'] = npc_text
    if npc_cn is not None:
        res['npcCn'] = npc_cn
    if npc_literal_cn is not None:
        res['npcLiteralCn'] = npc_literal_cn
    if choices is not None:
        res['choices'] = choices
    return res


def terminal(nid: str, stage: str, outcome_rules: list[dict]) -> dict:
    return {
        'id': nid,
        'stage': stage,
        'outcomeRules': outcome_rules,
    }


def rule(
    ending_id: str,
    reason: str,
    *,
    traits: list[str] | None = None,
    min_tension: int | None = None,
    max_tension: int | None = None,
    min_leverage: int | None = None,
    max_leverage: int | None = None,
    min_profane: int | None = None,
    max_profane: int | None = None,
    min_firm_or_profane: int | None = None,
    max_firm_or_profane: int | None = None,
) -> dict:
    res: dict = {'endingId': ending_id, 'reason': reason}
    if traits is not None:
        res['traits'] = traits
    if min_tension is not None:
        res['minTension'] = min_tension
    if max_tension is not None:
        res['maxTension'] = max_tension
    if min_leverage is not None:
        res['minLeverage'] = min_leverage
    if max_leverage is not None:
        res['maxLeverage'] = max_leverage
    if min_profane is not None:
        res['minProfane'] = min_profane
    if max_profane is not None:
        res['maxProfane'] = max_profane
    if min_firm_or_profane is not None:
        res['minFirmOrProfane'] = min_firm_or_profane
    if max_firm_or_profane is not None:
        res['maxFirmOrProfane'] = max_firm_or_profane
    return res


def ending(eid: str, code: str, title: str, badge: str, stage: str, summary: str) -> dict:
    if badge not in BADGE_LABELS:
        raise ValueError(f'Unknown badge {badge!r} in ending {eid!r}')
    return {
        'id': eid,
        'code': code,
        'title': title,
        'badge': badge,
        'badgeLabel': BADGE_LABELS[badge],
        'stage': stage,
        'summary': summary,
    }


def trait(tid: str, label: str, hint: str, tension_offset: int = 0, leverage_offset: int = 0) -> dict:
    return {
        'id': tid,
        'label': label,
        'hint': hint,
        'tensionOffset': tension_offset,
        'leverageOffset': leverage_offset,
    }


def scene(
    *,
    sid: str,
    category: str,
    title: str,
    location: str,
    hook: str,
    difficulty: str,
    tags: list[str],
    initial_tension: int,
    initial_leverage: int,
    min_turns: int,
    max_turns: int,
    start_node_id: str,
    traits: list[dict],
    endings: dict[str, dict],
    nodes: dict[str, dict],
) -> dict:
    if category not in CATEGORY_LABELS:
        raise ValueError(f'Unknown category {category!r} in scene {sid!r}')
    has_no_good = not any(e['badge'] == 'win' for e in endings.values())
    return {
        'id': sid,
        'category': category,
        'categoryLabel': CATEGORY_LABELS[category],
        'title': title,
        'location': location,
        'hook': hook,
        'difficulty': difficulty,
        'tags': tags,
        'initialTension': initial_tension,
        'initialLeverage': initial_leverage,
        'minTurns': min_turns,
        'maxTurns': max_turns,
        'hasNoGoodEnding': has_no_good,
        'endingsCount': len(endings),
        'startNodeId': start_node_id,
        'traits': traits,
        'endings': endings,
        'nodes': nodes,
    }
