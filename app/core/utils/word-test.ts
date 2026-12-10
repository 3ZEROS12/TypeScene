import { get } from "idb-keyval";
import type { Candidate, Question, Word } from "../types";
import { shuffle } from "../utils";

const CHARS_CONTAIN_SCORE = 1 << 2;
const CHARS_NOT_CONTAIN_SCORE = -1;
const TRAN_EQUALS_BASE_SCORE = 1 << 16;
const TRANS_CHARS_COMMON_FACTOR = 1;
const WORD_COMMON_FACTOR = 1 << 16;
const WORD_CONTAIN_SCORE = 1 << 20;
const FUZZ_SCORE_BASE = 1 << 18;

function getCoreTransSignature(word: Word): string {
    const trans = word.trans ?? []
    const core = trans.filter(t => (t.frequency ?? 2) >= 1)
    const picked = core.length ? core : trans.slice(0, 1)
    return picked.map(t => t.cn).join('')
}

function getTrans(word: Word): { cn: string, freq: number }[] {
    let rsMap = new Map<string, { cn: string, freq: number }>();
    (word.trans ?? []).forEach(item => {
        const freq = item.frequency ?? 1;
        let target = rsMap.get(item.cn);
        if (target) {
            target.freq += freq;
            rsMap.set(item.cn, target);
        } else {
            rsMap.set(item.cn, { cn: item.cn, freq });
        }
    })
    return Array.from(rsMap.values());
}

function calCommon(str1: string, str2: string): number {
    str1 = str1.toLowerCase().replace(/[\s,，;；。、（）().·/]/g, '');
    str2 = str2.toLowerCase().replace(/[\s,，;；。、（）().·/]/g, '');
    let rs = 0;
    let set1 = new Set(str1.split(''));
    let set2 = new Set(str2.split(''));
    for (let char of set1) {
        if (set2.has(char)) {
            rs += CHARS_CONTAIN_SCORE;
        } else {
            rs += CHARS_NOT_CONTAIN_SCORE;
        }
    }
    for (let char of set2) {
        if (set1.has(char)) {
            rs += CHARS_CONTAIN_SCORE;
        } else {
            rs += CHARS_NOT_CONTAIN_SCORE;
        }
    }
    return rs;
}

function calSimilarity(word1: Word, word2: Word): number {
    if (word2.trans.length < word1.trans.length) {
        [word1, word2] = [word2, word1];
    }
    let word1Trans = getTrans(word1);
    let word2Trans = getTrans(word2);
    let word2TransMap = new Map(word2Trans.map(item => [item.cn, item]));

    let similarity = 0;
    word1Trans.forEach((item) => {
        let item2 = word2TransMap.get(item.cn);
        if (item2) {
            const freq1 = item.freq;
            const freq2 = item2.freq;
            similarity += (freq1 * freq2) * TRAN_EQUALS_BASE_SCORE;
        }
    })

    similarity += calCommon(getCoreTransSignature(word1), getCoreTransSignature(word2)) * TRANS_CHARS_COMMON_FACTOR;
    similarity += calCommon(word1.word, word2.word) * WORD_COMMON_FACTOR;
    if (
        word1.word.includes(word2.word) ||
        word2.word.includes(word1.word)
    ) {
        similarity += WORD_CONTAIN_SCORE;
    }
    if (
        (word1.relWords?.rels ?? []).findIndex(rel => rel.words.findIndex(word => word.c === word2.word) !== -1) !== -1 ||
        (word2.relWords?.rels ?? []).findIndex(rel => rel.words.findIndex(word => word.c === word1.word) !== -1) !== -1
    ) {
        similarity += WORD_CONTAIN_SCORE;
    }
    return similarity + Math.pow(Math.random(), 2) * FUZZ_SCORE_BASE;
}

export function buildQuestion(word: Word, list: Word[], maxCount: number = 4): Question {
    const wordCoreSig = getCoreTransSignature(word)
    const wordAllSig = (word.trans ?? []).map(t => t.cn).join('')
    let similarityList: { word: Word, similarity: number }[] = []
    for (let i = 0; i < list.length; i++) {
        const item = list[i]

        const wordStr = word.word.toLowerCase()
        const itemStr = item.word.toLowerCase()
        if (wordStr === itemStr) continue

        if (wordAllSig === (item.trans ?? []).map(t => t.cn).join('')) continue
        if (wordCoreSig && wordCoreSig === getCoreTransSignature(item)) continue

        const similarity = calSimilarity(word, item)
        similarityList.push({ word: item, similarity })
    }
    similarityList.sort((a, b) => a.similarity - b.similarity)

    let candidates = similarityList.slice(-(Math.min(maxCount - 1, similarityList.length))).map(v => ({ word: v.word, similarity: v.similarity }))
    candidates.push({ word: word, similarity: Infinity })
    candidates = shuffle(candidates)
    // console.log(candidates)
    const correctIndex = candidates.findIndex(v => v.word === word)
    return {
        candidates,
        correctIndex,
    }
}
