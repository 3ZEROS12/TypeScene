#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build-campus-scenes.py — 生成《真实情绪输出 · 情景实战 v4 分支剧本》与完备图状态机校验

输出：
  public/dicts/en/scenes/campus_scenes.json

校验不变量（--verify）：
  1. 共 10 幕情景（campus: 4, study-work: 3, daily-life: 3），每幕 4~6 轮玩家交互。
  2. 每个对话节点 choices 数量 2~4，且首字母严格互不相同（大小写不敏感）。
  3. 穷举所有 (路径, 临场变数 trait) 组合仿真：
     - DAG 无环、无断链、无孤立节点，所有路径 4 <= depth <= 6 到达终局节点。
     - 100% of scene.endings 可达（零死结局）。
     - 每幕至少 1 个终局节点能随前面选择+临场变数动态判定出 >=2 种不同结局（非固定结局）。
  4. 4 档情绪与粗口纯度隔离：
     - calm / sarcastic: 不含任何重粗口或轻粗口。
     - firm: 不含任何重粗口。
     - profane: 必须含重粗口且 registerTag == '[强粗口·慎用]'。
     - 每幕覆盖全部 4 档 tone。
  5. 现实主义结局配比：非 win 结局占比 >= 65%，且至少 4 幕完全没有 win 结局（hasNoGoodEnding）。
  6. 纯净 ASCII、cloze 匹配与中式对比/举一反三 tips 完整。

用法：
  python build-campus-scenes.py
  python build-campus-scenes.py --verify
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from scene_data import TONE_REGISTERS
from scene_data.campus import build_campus_scenes
from scene_data.daily_life import build_daily_life_scenes
from scene_data.literals import CHOICE_LITERALS, NPC_LITERALS
from scene_data.patterns import TIP_PATTERNS
from scene_data.study_work import build_study_work_scenes

HERE = Path(__file__).resolve().parent
APP_ROOT = HERE.parent
OUT_FILE = APP_ROOT / 'public' / 'dicts' / 'en' / 'scenes' / 'campus_scenes.json'

TEXT_RE = re.compile(r"^[A-Za-z0-9 ',.?!-]+$")
HEAVY_PROFANITY_RE = re.compile(
    r"\b(fuck\w*|shit\w*|bullshit|ass|asshole\w*|bitch\w*|dickhead\w*|piss\s+off|screw\s+you)\b",
    re.I,
)
MILD_SWEAR_RE = re.compile(r"\b(hell|crap|damn\w*|screw\w*|piss\w*)\b", re.I)


def clamp_stat(val: int) -> int:
    return max(0, min(100, val))


def eval_outcome_rules(node: dict, state: dict) -> str | None:
    rules = node.get('outcomeRules') or []
    for r in rules:
        traits = r.get('traits')
        if traits is not None and state['traitId'] not in traits:
            continue
        if r.get('minTension') is not None and state['tension'] < r['minTension']:
            continue
        if r.get('maxTension') is not None and state['tension'] > r['maxTension']:
            continue
        if r.get('minLeverage') is not None and state['leverage'] < r['minLeverage']:
            continue
        if r.get('maxLeverage') is not None and state['leverage'] > r['maxLeverage']:
            continue
        if r.get('minProfane') is not None and state['profaneCount'] < r['minProfane']:
            continue
        if r.get('maxProfane') is not None and state['profaneCount'] > r['maxProfane']:
            continue
        if r.get('minFirmOrProfane') is not None and state['firmOrProfaneCount'] < r['minFirmOrProfane']:
            continue
        if r.get('maxFirmOrProfane') is not None and state['firmOrProfaneCount'] > r['maxFirmOrProfane']:
            continue
        return r.get('endingId')
    return None


def verify_scene(sc: dict) -> tuple[list[str], dict]:
    errs: list[str] = []
    sid = sc.get('id', '?')
    nodes = sc.get('nodes') or {}
    endings = sc.get('endings') or {}
    traits = sc.get('traits') or []
    start_id = sc.get('startNodeId')

    if start_id not in nodes:
        errs.append(f'{sid}: startNodeId {start_id!r} missing')
        return errs, {}

    if len(traits) < 2:
        errs.append(f'{sid}: expected >= 2 traits, got {len(traits)}')
    if not endings:
        errs.append(f'{sid}: missing endings map')
        return errs, {}

    # Check static structure & tone hygiene on every node
    visited_nodes: set[str] = set()
    checked_static: set[str] = set()
    tones_used: set[str] = set()
    min_depth_seen = 999
    max_depth_seen = 0
    terminal_outcomes: dict[str, set[str]] = defaultdict(set)
    endings_reached: set[str] = set()

    def check_node_static(nid: str, depth: int, stack: set[str]) -> None:
        nonlocal min_depth_seen, max_depth_seen
        if nid in stack:
            errs.append(f'{sid}: cycle detected at {nid!r}')
            return
        visited_nodes.add(nid)
        n = nodes[nid]
        already_checked = nid in checked_static
        checked_static.add(nid)
        if 'outcomeRules' in n:
            if not already_checked:
                if n.get('choices'):
                    errs.append(f'{sid}: terminal node {nid!r} also has choices')
                rules = n.get('outcomeRules') or []
                if not rules:
                    errs.append(f'{sid}: terminal node {nid!r} has empty outcomeRules')
                for idx_r, r in enumerate(rules):
                    eid = r.get('endingId')
                    if eid not in endings:
                        errs.append(f'{sid}/{nid}/rule[{idx_r}]: unknown endingId {eid!r}')
                    if not r.get('reason'):
                        errs.append(f'{sid}/{nid}/rule[{idx_r}]: missing reason')
            min_depth_seen = min(min_depth_seen, depth)
            max_depth_seen = max(max_depth_seen, depth)
            if not (4 <= depth <= 6):
                errs.append(f'{sid}: terminal {nid!r} reached at turn depth {depth} (expected 4..6)')
            return

        ch_list = n.get('choices') or []
        if not already_checked:
            if n.get('npcText') and not (n.get('npcLiteralCn') or '').strip():
                errs.append(f'{sid}/{nid}: missing npcLiteralCn')
            if not (2 <= len(ch_list) <= 4):
                errs.append(f'{sid}/{nid}: expected 2..4 choices, got {len(ch_list)}')
            first_letters: set[str] = set()
            for c in ch_list:
                cid = c.get('id')
                tone = c.get('tone', '')
                reg = c.get('registerTag', '')
                txt = c.get('text', '')
                tones_used.add(tone)

                if tone not in TONE_REGISTERS:
                    errs.append(f'{sid}/{nid}/{cid}: invalid tone {tone!r}')
                elif reg != TONE_REGISTERS[tone]:
                    errs.append(f'{sid}/{nid}/{cid}: registerTag {reg!r} != expected {TONE_REGISTERS[tone]!r}')

                has_heavy = bool(HEAVY_PROFANITY_RE.search(txt))
                has_mild = bool(MILD_SWEAR_RE.search(txt))
                if tone in ('calm', 'sarcastic') and (has_heavy or has_mild):
                    errs.append(f'{sid}/{nid}/{cid}: {tone} line contains profanity/mild swear: {txt!r}')
                elif tone == 'firm' and has_heavy:
                    errs.append(f'{sid}/{nid}/{cid}: firm line contains heavy profanity: {txt!r}')
                elif tone == 'profane' and not has_heavy:
                    errs.append(f'{sid}/{nid}/{cid}: profane line lacks heavy profanity marker: {txt!r}')

                if not TEXT_RE.match(txt) or len(txt) < 5:
                    errs.append(f'{sid}/{nid}/{cid}: invalid choice.text {txt!r}')
                if not (c.get('literalCn') or '').strip():
                    errs.append(f'{sid}/{nid}/{cid}: missing literalCn')
                fl = txt[0].lower() if txt else ''
                if fl in first_letters:
                    errs.append(f'{sid}/{nid}: duplicate opening letter {fl!r} among choices!')
                first_letters.add(fl)

                cloze_list = c.get('cloze') or []
                if not cloze_list:
                    errs.append(f'{sid}/{nid}/{cid}: missing non-empty cloze list')
                else:
                    low_txt = txt.lower()
                    for span in cloze_list:
                        if not isinstance(span, str) or len(span.strip()) < 3:
                            errs.append(f'{sid}/{nid}/{cid}: invalid cloze span {span!r}')
                        elif span.lower() not in low_txt:
                            errs.append(f'{sid}/{nid}/{cid}: cloze {span!r} not found in text {txt!r}')

                tips_list = c.get('tips') or []
                if not tips_list:
                    errs.append(f'{sid}/{nid}/{cid}: missing tips')
                for idx_t, t in enumerate(tips_list):
                    expr = t.get('expr', '')
                    chinglish = t.get('chinglish', '')
                    note = t.get('note', '')
                    transfer = t.get('transfer', '')
                    if not expr or '..' in expr or not TEXT_RE.match(expr):
                        errs.append(f'{sid}/{nid}/{cid}/tip[{idx_t}]: invalid expr {expr!r}')
                    if not chinglish or not chinglish.strip():
                        errs.append(f'{sid}/{nid}/{cid}/tip[{idx_t}]: missing chinglish')
                    if not note or not note.strip():
                        errs.append(f'{sid}/{nid}/{cid}/tip[{idx_t}]: missing note')
                    if not transfer or not transfer.strip():
                        errs.append(f'{sid}/{nid}/{cid}/tip[{idx_t}]: missing transfer')

        for c in ch_list:
            nxt = c.get('next')
            if nxt not in nodes:
                if not already_checked:
                    errs.append(f'{sid}/{nid}/{c.get("id")}: broken next {nxt!r}')
                continue
            check_node_static(nxt, depth + 1, stack | {nid})

    check_node_static(start_id, 0, set())

    orphans = set(nodes.keys()) - visited_nodes
    if orphans:
        errs.append(f'{sid}: unreachable nodes {sorted(orphans)}')
    if tones_used != set(TONE_REGISTERS.keys()):
        errs.append(f'{sid}: missing tones {sorted(set(TONE_REGISTERS.keys()) - tones_used)}')

    # Check Turn 1 includes all 4 tones
    start_tones = {c.get('tone') for c in (nodes[start_id].get('choices') or [])}
    if start_tones != set(TONE_REGISTERS.keys()):
        errs.append(f'{sid}: Turn 1 should offer all 4 tones, got {sorted(start_tones)}')

    # Exhaustive (path x trait) simulation
    total_runs = 0

    def sim_dfs(nid: str, state: dict) -> None:
        nonlocal total_runs
        n = nodes[nid]
        if 'outcomeRules' in n:
            total_runs += 1
            eid = eval_outcome_rules(n, state)
            if not eid or eid not in endings:
                errs.append(f'{sid}/{nid}: outcomeRules failed to match for state {state}')
                return
            terminal_outcomes[nid].add(eid)
            endings_reached.add(eid)
            return

        for c in n.get('choices') or []:
            nxt = c.get('next')
            if nxt not in nodes:
                continue
            tone = c.get('tone')
            next_state = {
                'traitId': state['traitId'],
                'tension': clamp_stat(state['tension'] + c.get('tensionDelta', 0)),
                'leverage': clamp_stat(state['leverage'] + c.get('leverageDelta', 0)),
                'profaneCount': state['profaneCount'] + (1 if tone == 'profane' else 0),
                'firmOrProfaneCount': state['firmOrProfaneCount'] + (1 if tone in ('firm', 'profane') else 0),
            }
            sim_dfs(nxt, next_state)

    for tr in traits:
        init_state = {
            'traitId': tr['id'],
            'tension': clamp_stat(sc.get('initialTension', 50) + tr.get('tensionOffset', 0)),
            'leverage': clamp_stat(sc.get('initialLeverage', 50) + tr.get('leverageOffset', 0)),
            'profaneCount': 0,
            'firmOrProfaneCount': 0,
        }
        sim_dfs(start_id, init_state)

    dead_endings = set(endings.keys()) - endings_reached
    if dead_endings:
        errs.append(f'{sid}: dead unreachable endings {sorted(dead_endings)}')

    if not any(len(v) >= 2 for v in terminal_outcomes.values()):
        errs.append(f'{sid}: no terminal node produces >=2 dynamic outcomes across runs')

    non_win = [e for e in endings.values() if e.get('badge') != 'win']
    bitter_or_backfire = [e for e in endings.values() if e.get('badge') in ('bitter', 'backfire')]
    if len(non_win) < 2:
        errs.append(f'{sid}: expected >= 2 non-win endings, got {len(non_win)}')
    if not bitter_or_backfire:
        errs.append(f'{sid}: expected >= 1 bitter/backfire ending')

    if min_depth_seen != sc.get('minTurns') or max_depth_seen != sc.get('maxTurns'):
        errs.append(
            f'{sid}: declared turns {sc.get("minTurns")}..{sc.get("maxTurns")} != actual {min_depth_seen}..{max_depth_seen}'
        )

    stats = {
        'runs': total_runs,
        'endings': len(endings),
        'non_win': len(non_win),
        'no_win_scene': len(non_win) == len(endings),
        'min_turns': min_depth_seen,
        'max_turns': max_depth_seen,
    }
    return errs, stats


def verify() -> int:
    if not OUT_FILE.exists():
        print(f'ERROR: missing {OUT_FILE}')
        return 1
    scenes = json.loads(OUT_FILE.read_text(encoding='utf-8'))
    errors: list[str] = []
    if not isinstance(scenes, list) or len(scenes) != 10:
        errors.append(f'Expected 10 scenes, got {len(scenes) if isinstance(scenes, list) else type(scenes)}')

    cat_counts: Counter[str] = Counter()
    badge_counts: Counter[str] = Counter()
    tone_counts: Counter[str] = Counter()
    total_choices = 0
    total_tips = 0
    total_endings = 0
    total_non_win = 0
    no_win_scenes = 0
    total_sim_runs = 0

    for sc in scenes:
        cat_counts[sc.get('category', '?')] += 1
        sc_errs, stats = verify_scene(sc)
        errors.extend(sc_errs)
        total_sim_runs += stats.get('runs', 0)
        total_endings += stats.get('endings', 0)
        total_non_win += stats.get('non_win', 0)
        if stats.get('no_win_scene'):
            no_win_scenes += 1
        for e in (sc.get('endings') or {}).values():
            badge_counts[e.get('badge', '?')] += 1
        for n in (sc.get('nodes') or {}).values():
            for c in n.get('choices') or []:
                total_choices += 1
                tone_counts[c.get('tone', '?')] += 1
                total_tips += len(c.get('tips') or [])

    used_npc_keys: set[tuple[str, str]] = set()
    used_choice_keys: set[tuple[str, str, str]] = set()
    used_pattern_keys: set[tuple[str, str]] = set()
    for sc in scenes:
        sid = sc.get('id', '?')
        for nid, n in (sc.get('nodes') or {}).items():
            if n.get('npcText'):
                k = (sid, nid)
                used_npc_keys.add(k)
            for c in n.get('choices') or []:
                cid = c.get('id', '?')
                used_choice_keys.add((sid, nid, cid))
                used_pattern_keys.add((sid, cid))
                tips = c.get('tips') or []
                if not tips:
                    errors.append(f'{sid}/{cid}: missing tips')
                else:
                    t0 = tips[0]
                    if not (t0.get('pattern') or '').strip():
                        errors.append(f'{sid}/{cid}: missing tip pattern')
                    if not (t0.get('patternMeaning') or '').strip():
                        errors.append(f'{sid}/{cid}: missing tip patternMeaning')
                    swaps = t0.get('swaps') or []
                    if len(swaps) < 2 or any(not (s.get('en') and s.get('cn')) for s in swaps):
                        errors.append(f'{sid}/{cid}: expected >=2 valid swaps')

    orphan_npc = sorted(set(NPC_LITERALS.keys()) - used_npc_keys)
    orphan_choice = sorted(set(CHOICE_LITERALS.keys()) - used_choice_keys)
    orphan_patterns = sorted(set(TIP_PATTERNS.keys()) - used_pattern_keys)
    if orphan_npc:
        errors.append(f'Orphan NPC_LITERALS keys: {orphan_npc[:5]}')
    if orphan_choice:
        errors.append(f'Orphan CHOICE_LITERALS keys: {orphan_choice[:5]}')
    if orphan_patterns:
        errors.append(f'Orphan TIP_PATTERNS keys: {orphan_patterns[:5]}')

    if cat_counts != Counter({'campus': 4, 'study-work': 3, 'daily-life': 3}):
        errors.append(f'Unexpected category counts: {dict(cat_counts)}')
    non_win_ratio = (total_non_win / total_endings) if total_endings else 0.0
    if non_win_ratio < 0.65:
        errors.append(f'Non-win ending ratio {non_win_ratio:.1%} < 65%')
    if no_win_scenes < 4:
        errors.append(f'No-win scenes {no_win_scenes} < 4')

    print(
        f'Scenes: {len(scenes)} ({dict(cat_counts)}) | Endings: {total_endings} '
        f'(non-win {total_non_win}/{total_endings} = {non_win_ratio:.1%}, no-win scenes: {no_win_scenes})'
    )
    print(
        f'Badge mix: {dict(badge_counts)} | Choices: {total_choices} {dict(tone_counts)} | '
        f'Tips: {total_tips} | Simulated runs: {total_sim_runs}'
    )
    if errors:
        print('FAIL:', len(errors), 'error(s):')
        for e in errors:
            print(' -', e)
        return 1
    print('PASS: all 10 scenes, 4-tier tones, 4-5 turn DAGs, and non-happy dynamic endings verified!')
    return 0


def attach_literal_translations(scenes: list[dict]) -> None:
    for sc in scenes:
        sid = sc['id']
        for nid, n in sc['nodes'].items():
            if n.get('npcText'):
                lit = NPC_LITERALS.get((sid, nid))
                if lit:
                    n['npcLiteralCn'] = lit
            for c in n.get('choices') or []:
                lit = CHOICE_LITERALS.get((sid, nid, c['id']))
                if lit:
                    c['literalCn'] = lit
                pat = TIP_PATTERNS.get((sid, c['id']))
                if pat and c.get('tips'):
                    c['tips'][0]['pattern'] = pat['pattern']
                    c['tips'][0]['patternMeaning'] = pat['patternMeaning']
                    c['tips'][0]['swaps'] = pat['swaps']


def main() -> int:
    if '--verify' in sys.argv:
        return verify()
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    scenes = build_campus_scenes() + build_study_work_scenes() + build_daily_life_scenes()
    attach_literal_translations(scenes)
    OUT_FILE.write_text(json.dumps(scenes, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Wrote {len(scenes)} scenes to {OUT_FILE}')
    return verify()


if __name__ == '__main__':
    raise SystemExit(main())
