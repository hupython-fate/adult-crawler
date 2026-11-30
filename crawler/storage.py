# -*- coding: utf-8 -*-
"""数据落地：SQLite 持久化。域名三分类（黑/白/灰）+ 下载地址表。"""

import logging
import os
import sqlite3
import subprocess
from datetime import datetime

from . import config
from .extractor import registrable_domain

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

CREATE TABLE IF NOT EXISTS downloads (
    url       TEXT PRIMARY KEY,
    domain    TEXT,
    found_at  TEXT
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
            reg = registrable_domain(url or "")
            if not reg:
                continue
            status = "black" if confirmed else "gray"
            conn.execute(
                "INSERT OR IGNORE INTO domains (domain, name, url, status, first_seen) VALUES (?,?,?,?,?)",
                (reg, name, url, status, now_str()),
            )
        conn.execute("DROP TABLE sites")
        logger.info("已将旧 sites 表迁移为域名（可注册域名去重）")
    if "blocklist" in tables:
        for (d,) in conn.execute("SELECT domain FROM blocklist").fetchall():
            reg = registrable_domain(d)
            if reg:
                conn.execute(
                    "INSERT OR IGNORE INTO domains (domain, status, first_seen) VALUES (?, 'white', ?)",
                    (reg, now_str()),
                )
        conn.execute("DROP TABLE blocklist")
        logger.info("已将旧 blocklist 表迁移为白名单")
    if "dead" in tables:
        conn.execute("DROP TABLE dead")
    if "runs" in tables:
        conn.execute("DROP TABLE runs")
    conn.commit()


def _needs_registrable_migration(conn):
    """检查是否有域名还是完整主机名形式（如 www.x.com），需要合并成可注册域名。"""
    for (d,) in conn.execute("SELECT domain FROM domains LIMIT 500").fetchall():
        if d and registrable_domain(d) != d:
            return True
    return False


def _migrate_registrable(conn):
    """把 domains 表里的域名统一成可注册域名（eTLD+1），合并重复。"""
    logger.info("正在把域名合并为可注册域名（加强去重）…")
    rows = conn.execute("SELECT domain, name, url, status, first_seen, last_seen FROM domains").fetchall()
    priority = {"black": 3, "white": 2, "gray": 1}
    merged = {}
    for domain, name, url, status, first_seen, last_seen in rows:
        reg = registrable_domain(domain)
        if reg not in merged:
            merged[reg] = {"name": name, "url": url, "status": status,
                           "first_seen": first_seen, "last_seen": last_seen}
        else:
            m = merged[reg]
            if priority.get(status, 0) > priority.get(m["status"], 0):
                m["status"] = status
            if not m["name"] and name:
                m["name"] = name
            if not m["url"] and url:
                m["url"] = url
            if last_seen and (not m["last_seen"] or last_seen > m["last_seen"]):
                m["last_seen"] = last_seen
    conn.execute("DELETE FROM domains")
    for reg, m in merged.items():
        conn.execute(
            "INSERT INTO domains (domain, name, url, status, first_seen, last_seen) VALUES (?,?,?,?,?,?)",
            (reg, m["name"], m["url"], m["status"], m["first_seen"], m["last_seen"]),
        )
    conn.commit()
    logger.info("合并后域名 %d 个", len(merged))


def init_db():
    """初始化数据库（建表 + 迁移），返回连接。"""
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    conn = sqlite3.connect(config.DB_FILE)
    existed = conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='domains'"
    ).fetchone()[0] > 0
    conn.executescript(SCHEMA)
    if not existed:
        _migrate_from_old(conn)
    elif _needs_registrable_migration(conn):
        _migrate_registrable(conn)
    conn.commit()
    return conn


def load_black(conn):
    return [r[0] for r in conn.execute("SELECT domain FROM domains WHERE status='black'")]


def load_white(conn):
    return {r[0] for r in conn.execute("SELECT domain FROM domains WHERE status='white'")}


def list_domains(conn, status):
    return conn.execute(
        "SELECT domain, name, url FROM domains WHERE status=? ORDER BY domain", (status,)
    ).fetchall()


def count_stats(conn):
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
        row = conn.execute("SELECT status FROM domains WHERE domain=?", (domain,)).fetchone()
        if row is not None:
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
    conn.execute("UPDATE domains SET status=? WHERE domain=?", (status, domain))
    conn.commit()


def save_downloads(conn, downloads):
    """把下载地址写入 downloads 表（按 URL 去重）。返回新增数量。"""
    now = now_str()
    new = 0
    for url, source_domain in downloads.items():
        if not url:
            continue
        cur = conn.execute("INSERT OR IGNORE INTO downloads (url, domain, found_at) VALUES (?,?,?)",
                            (url, source_domain, now))
        if cur.rowcount:
            new += 1
    conn.commit()
    return new


def list_downloads(conn):
    return conn.execute("SELECT url, domain, found_at FROM downloads ORDER BY found_at DESC").fetchall()


def commit_results(run_time, new_count):
    """把成果物（关键词文件等）提交到 git（可选）。"""
    if not config.AUTO_COMMIT:
        return
    message = f"运行 {run_time}：新收集 {new_count} 个域名"
    try:
        subprocess.run(["git", "add", "-A"], cwd=config.BASE_DIR, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["git", "commit", "-m", message], cwd=config.BASE_DIR, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        logger.info("成果物已提交到 git：%s", message)
    except Exception as e:
        logger.warning("git 提交失败（忽略）：%s", e)
