# -*- coding: utf-8 -*-
"""种子关键词的加载与「自进化」：每次运行后把高频词回写到关键词文件。"""

import json
from collections import Counter

import jieba

from . import config

# 停用词，避免把「的/了/是」这类无意义词当关键词
STOPWORDS = {
    "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都",
    "一", "一个", "上", "也", "很", "到", "说", "要", "去", "你",
    "会", "着", "没有", "看", "好", "自己", "这", "那", "与", "及",
}


def load_seed_keywords():
    """从 keywords.json 读取种子关键词，文件缺失时返回空列表。"""
    try:
        with open(config.KEYWORDS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("seed_keywords", [])
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_seed_keywords(keywords):
    """把种子关键词写回 keywords.json（去重、保序）。"""
    seen = set()
    unique = []
    for kw in keywords:
        kw = kw.strip()
        if kw and kw not in seen:
            seen.add(kw)
            unique.append(kw)
    with open(config.KEYWORDS_FILE, "w", encoding="utf-8") as f:
        json.dump({"seed_keywords": unique}, f, ensure_ascii=False, indent=2)
    return unique


def extract_top_terms(titles, top_n=3):
    """对成人站标题做分词，统计词频，返回出现最多的 top_n 个词。"""
    counter = Counter()
    for title in titles:
        for word in jieba.cut(title):
            word = word.strip().lower()
            if len(word) >= 2 and word not in STOPWORDS and not word.isdigit():
                counter[word] += 1
    return [w for w, _ in counter.most_common(top_n)]


def evolve(top_terms):
    """把高频词追加到种子关键词文件，返回新增的词。"""
    current = load_seed_keywords()
    added = [t for t in top_terms if t not in current]
    if added:
        save_seed_keywords(current + added)
    return added
