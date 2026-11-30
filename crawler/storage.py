# -*- coding: utf-8 -*-
"""数据落地：SQLite 持久化。域名三分类：黑（成人站）/ 白（非成人站）/ 灰（待判断）。"""

import json
import logging
import os
import sqlite3
import subprocess
from datetime import datetime

from . import config
from .extractor import host_of

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS domains (
    domain      TEXT PRIMARY KEY,
    name        TEXT,
    url         TEXT,
    status      TEXT DEFAULT 'gray',
    first_seen  TEXT,
    last_seen   TEXT
);
"""


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _migrate_from_old(conn):
    """首次使用新模型时，把旧的 sites / blocklist / dead 迁移进 domains 表。"""
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    if "sites" in tables:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(sites)").fetchall()]
        confirmed_col = "confirmed" if "confirmed" in cols else "0"
        for name, url, confirmed in conn.execute(f"SELECT name, url, {confirmed_col} FROM sites").fetchall():
            host = host_of(url or "")
            if not host:
                continue
            status = "black" if confirmed else "gray"
            conn.execute(
                "INSERT OR IGNORE INTO domains (domain, name, url, status, first_seen) VALUES (?,?,?,?,?)",
                (host, name, url, status, now_str()),
            )
        conn.execute("DROP TABLE sites")
        logger.info("已将旧 sites 表迁移为域名（去重）")
    if "blocklist" in tables:
        for (d,) in conn.execute("SELECT domain FROM blocklist").fetchall():
            conn.execute(
                "INSERT OR IGNORE INTO domains (domain, status, first_seen) VALUES (?, 'white', ?)",
                (d, now_str()),
            )
        conn.execute("DROP TABLE blocklist")
        logger.info("已将旧 blocklist 表迁移为白名单")
    if "dead" in tables:
        conn.execute("DROP TABLE dead")
    if "runs" in tables:
        conn.execute("DROP TABLE runs")
    conn.commit()


def init_db():
    """初始化数据库（建表 + 迁移旧数据），返回连接。"""
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    conn = sqlite3.connect(config.DB_FILE)
    existed = conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='domains'"
    ).fetchone()[0] > 0
    conn.executescript(SCHEMA)
    if not existed:
        _migrate_from_old(conn)
    conn.commit()
    return conn


def load_black(conn):
    """黑名单域名（已确认成人站，作为种子）。"""
    return [r[0] for r in conn.execute("SELECT domain FROM domains WHERE status='black'")]


def load_white(conn):
    """白名单域名（已确认非成人站，爬取时跳过）。"""
    return {r[0] for r in conn.execute("SELECT domain FROM domains WHERE status='white'")}


def list_domains(conn, status):
    """列出某种状态的域名，返回 [(domain, name, url), ...]。"""
    return conn.execute(
        "SELECT domain, name, url FROM domains WHERE status=? ORDER BY domain", (status,)
    ).fetchall()


def count_stats(conn):
    """统计黑 / 白 / 灰数量。"""
    def c(s):
        return conn.execute("SELECT COUNT(*) FROM domains WHERE status=?", (s,)).fetchone()[0]
    return {"black": c("black"), "white": c("white"), "gray": c("gray")}


def save_collected(conn, collected):
    """把本次收集到的域名写入数据库（黑/白已有则跳过，其余作灰名单）。返回新增数量。"""
    now = now_str()
    new = 0
    for domain, meta in collected.items():
        if not domain:
            continue
        cur = conn.execute("SELECT status FROM domains WHERE domain=?", (domain,))
        row = cur.fetchone()
        if row is not None:
            # 已存在（黑/白/灰），只更新 last_seen，不覆盖人工分类
            conn.execute("UPDATE domains SET last_seen=? WHERE domain=?", (now, domain))
            continue
        conn.execute(
            "INSERT INTO domains (domain, name, url, status, first_seen, last_seen) "
            "VALUES (?, ?, ?, 'gray', ?, ?)",
            (domain, meta.get("name", ""), meta.get("url", ""), now, now),
        )
        new += 1
    conn.commit()
    return new


def set_domain_status(conn, domain, status):
    """把某域名设为指定状态（black / white / gray）。"""
    conn.execute("UPDATE domains SET status=? WHERE domain=?", (status, domain))
    conn.commit()


def write_json(collected, run_time):
    """写本次新收集名单的 JSON 快照（域名 -> 代表标题），返回文件路径。"""
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(config.OUTPUT_DIR, f"candidates_{ts}.json")
    new_domains = {d: m.get("name", "") for d, m in collected.items()}
    payload = {"run_time": run_time, "new_count": len(new_domains), "new_domains": new_domains}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path


def commit_results(run_time, new_count):
    """把成果物提交到 git（可选）。"""
    if not config.AUTO_COMMIT:
        return
    message = f"运行 {run_time}：新收集 {new_count} 个域名（待人工判断）"
    try:
        subprocess.run(["git", "add", "-A"], cwd=config.BASE_DIR, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["git", "commit", "-m", message], cwd=config.BASE_DIR, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        logger.info("成果物已提交到 git：%s", message)
    except Exception as e:
        logger.warning("git 提交失败（忽略）：%s", e)
