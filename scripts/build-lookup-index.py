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
        cn = (item.get('cn') or '').strip()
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
