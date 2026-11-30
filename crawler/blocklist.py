# -*- coding: utf-8 -*-
"""排除名单：记录「明确非成人站点」的域名，爬取时直接跳过，只增不减。

机制：
    爬取时对每个域名统计（抓取次数 / 成人页数 / 无成人信号页数），运行结束后，
    把「抓取 >= MIN_BLOCK_OCCURRENCE 次，且所有页面成人信号都为 0」的域名
    （典型如新闻站、门户站）写入 blocklist.json。下次运行入队前直接跳过这些域名。
"""

import json

from . import config


def load_blocklist():
    """从 blocklist.json 读取已排除域名，返回集合。"""
    try:
        with open(config.BLOCKLIST_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return set(data.get("domains", []))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def save_blocklist(domains):
    """把域名集合写回 blocklist.json（去重、排序，只增不减）。"""
    unique = sorted({d.strip().lower() for d in domains if d and d.strip()})
    with open(config.BLOCKLIST_FILE, "w", encoding="utf-8") as f:
        json.dump(
            {"domains": unique, "note": "明确非成人站点域名，只增不减，爬取时跳过"},
            f, ensure_ascii=False, indent=2,
        )
    return unique


def select_new_blocks(domain_stats):
    """从本次抓取的域名统计中，挑出「多次出现且始终无成人信号」的域名。

    domain_stats: {host: {"fetched": n, "adult": n, "zero": n}}
    返回需要新增排除的域名列表。
    """
    new_blocks = []
    for host, st in domain_stats.items():
        if (
            st["fetched"] >= config.MIN_BLOCK_OCCURRENCE
            and st["adult"] == 0
            and st["zero"] == st["fetched"]
        ):
            new_blocks.append(host)
    return new_blocks
