# -*- coding: utf-8 -*-
"""死链清理：跟踪「历史发现站点」的连续失败次数，把反复打不开的域名从种子中排除。

机制：
    每次运行结束后，统计历史种子域名的抓取结果——「尝试了却全部失败」则失败次数 +1，
    成功抓到过内容则清零（复活）。连续失败达 MAX_DEAD_FAILURES 次的域名视为死链，
    下次不再作为种子。
"""

import json

from . import config


def load_dead():
    """读取 dead.json，返回 {host: 连续失败次数}。"""
    try:
        with open(config.DEAD_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("streaks", {})
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_dead(streaks):
    """把连续失败次数写回 dead.json。"""
    with open(config.DEAD_FILE, "w", encoding="utf-8") as f:
        json.dump({"streaks": streaks}, f, ensure_ascii=False, indent=2)


def dead_domains(streaks):
    """连续失败达到阈值的域名集合（视为死链，从种子中排除）。"""
    return {h for h, n in streaks.items() if n >= config.MAX_DEAD_FAILURES}


def update_dead(streaks, seed_hosts, domain_stats):
    """根据本次抓取结果更新连续失败次数。

    - 历史种子域名本次「尝试了但全部失败」-> 次数 +1；
    - 本次成功抓到过内容的域名 -> 次数清零（复活 / 正常重置）。
    """
    for h in seed_hosts:
        st = domain_stats.get(h)
        if st and st["fetched"] == 0 and st["fail"] > 0:
            streaks[h] = streaks.get(h, 0) + 1
    for h, st in domain_stats.items():
        if st["fetched"] > 0:
            streaks[h] = 0
    return streaks
