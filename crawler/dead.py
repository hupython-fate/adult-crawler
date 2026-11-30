# -*- coding: utf-8 -*-
"""死链清理：跟踪历史站点的连续失败次数（存数据库），反复打不开的域名从种子排除。"""

from . import config


def load_dead(conn):
    """从数据库读取 {domain: 连续失败次数}。"""
    try:
        return {r[0]: r[1] for r in conn.execute("SELECT domain, failures FROM dead")}
    except Exception:
        return {}


def save_dead(conn, streaks):
    """把 {domain: 连续失败次数} 写回数据库（0 次的删除，>0 的更新）。"""
    for d, n in streaks.items():
        if n <= 0:
            conn.execute("DELETE FROM dead WHERE domain = ?", (d,))
        else:
            conn.execute(
                "INSERT INTO dead (domain, failures) VALUES (?, ?) "
                "ON CONFLICT(domain) DO UPDATE SET failures = excluded.failures",
                (d, n),
            )
    conn.commit()


def dead_domains(streaks):
    """连续失败达到阈值的域名集合（视为死链）。"""
    return {h for h, n in streaks.items() if n >= config.MAX_DEAD_FAILURES}


def update_dead(streaks, seed_hosts, domain_stats):
    """根据本次抓取结果更新连续失败次数。

    - 历史种子域名本次「尝试了但全部失败」-> 次数 +1；
    - 本次成功抓到过内容的域名 -> 次数清零（复活）。
    """
    for h in seed_hosts:
        st = domain_stats.get(h)
        if st and st["fetched"] == 0 and st["fail"] > 0:
            streaks[h] = streaks.get(h, 0) + 1
    for h, st in domain_stats.items():
        if st["fetched"] > 0:
            streaks[h] = 0
    return streaks
