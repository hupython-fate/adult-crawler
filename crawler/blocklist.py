# -*- coding: utf-8 -*-
"""排除名单：记录「明确非成人站点」的域名，爬取时直接跳过，只增不减（存数据库）。"""

from datetime import datetime

from . import config


def load_blocklist(conn):
    """从数据库读取排除域名，返回集合。"""
    try:
        return {r[0] for r in conn.execute("SELECT domain FROM blocklist")}
    except Exception:
        return set()


def save_blocklist(conn, domains):
    """把域名集合写入数据库（只增不减）。"""
    added_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for d in domains:
        d = (d or "").strip().lower()
        if d:
            conn.execute(
                "INSERT OR IGNORE INTO blocklist (domain, added_at) VALUES (?, ?)",
                (d, added_at),
            )
    conn.commit()


def select_new_blocks(domain_stats):
    """从本次抓取的域名统计中，挑出「多次出现且始终无成人信号」的域名。"""
    new_blocks = []
    for host, st in domain_stats.items():
        if (
            st["fetched"] >= config.MIN_BLOCK_OCCURRENCE
            and st["adult"] == 0
            and st["zero"] == st["fetched"]
        ):
            new_blocks.append(host)
    return new_blocks
