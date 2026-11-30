# -*- coding: utf-8 -*-
"""数据落地：SQLite 持久化（站点/运行/排除名单/死链）+ 带时间戳 JSON + git 提交。"""

import json
import logging
import os
import sqlite3
import subprocess
from datetime import datetime

from . import config
from .extractor import host_of

logger = logging.getLogger(__name__)

# 站点表按 url 唯一去重；排除名单、死链也都入数据库，方便增删查改。
SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    run_time       TEXT    NOT NULL,
    pages_crawled  INTEGER,
    adult_count    INTEGER,
    video_count    INTEGER,
    json_file      TEXT
);

CREATE TABLE IF NOT EXISTS sites (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT,
    url             TEXT    NOT NULL UNIQUE,
    adult_score     INTEGER,
    video_score     INTEGER,
    is_video        INTEGER,
    first_seen      TEXT,
    last_seen       TEXT,
    confirmed_count INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS blocklist (
    domain   TEXT PRIMARY KEY,
    added_at TEXT
);

CREATE TABLE IF NOT EXISTS dead (
    domain   TEXT PRIMARY KEY,
    failures INTEGER DEFAULT 0
);
"""


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _timestamp_tag():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _migrate(conn):
    """兼容迁移：旧版 sites 表 -> 按 url 去重的新表；runs 表补 video_count 列。"""
    cols = [r[1] for r in conn.execute("PRAGMA table_info(sites)").fetchall()]
    if "confirmed_count" not in cols:
        logger.info("检测到旧版 sites 表，正在去重迁移…")
        # 清理上次迁移可能残留的临时表（幂等，防止 sites_new 已存在报错）
        conn.execute("DROP TABLE IF EXISTS sites_new")
        conn.execute("""
            CREATE TABLE sites_new (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                name            TEXT,
                url             TEXT    NOT NULL UNIQUE,
                adult_score     INTEGER,
                video_score     INTEGER,
                is_video        INTEGER,
                first_seen      TEXT,
                last_seen       TEXT,
                confirmed_count INTEGER DEFAULT 1
            )
        """)
        # 根据旧表实际有的列动态选择，避免引用不存在的列报错
        adult_sel = "MAX(adult_score)" if "adult_score" in cols else ("MAX(score)" if "score" in cols else "0")
        video_sel = "MAX(video_score)" if "video_score" in cols else "0"
        is_video_sel = "MAX(is_video)" if "is_video" in cols else "0"
        conn.execute(f"""
            INSERT OR IGNORE INTO sites_new
                (name, url, adult_score, video_score, is_video, first_seen, last_seen, confirmed_count)
            SELECT MAX(name), url, {adult_sel}, {video_sel}, {is_video_sel}, '', '', COUNT(*)
            FROM sites WHERE url IS NOT NULL GROUP BY url
        """)
        conn.execute("DROP TABLE sites")
        conn.execute("ALTER TABLE sites_new RENAME TO sites")

    # runs 表旧版没有 video_count 列，补上
    run_cols = [r[1] for r in conn.execute("PRAGMA table_info(runs)").fetchall()]
    if "video_count" not in run_cols:
        conn.execute("ALTER TABLE runs ADD COLUMN video_count INTEGER")
        logger.info("已为 runs 表补充 video_count 列")

    conn.commit()


def _import_json(conn):
    """把旧的 blocklist.json / dead.json 数据导入数据库（一次性，随后删除旧文件）。"""
    if os.path.exists(config.BLOCKLIST_FILE):
        try:
            with open(config.BLOCKLIST_FILE, "r", encoding="utf-8") as f:
                domains = json.load(f).get("domains", [])
            for d in domains:
                conn.execute("INSERT OR IGNORE INTO blocklist (domain, added_at) VALUES (?, ?)", (d, now_str()))
            os.remove(config.BLOCKLIST_FILE)
            logger.info("已将 blocklist.json 迁移到数据库")
        except (json.JSONDecodeError, OSError):
            pass
    if os.path.exists(config.DEAD_FILE):
        try:
            with open(config.DEAD_FILE, "r", encoding="utf-8") as f:
                streaks = json.load(f).get("streaks", {})
            for d, n in streaks.items():
                conn.execute("INSERT OR IGNORE INTO dead (domain, failures) VALUES (?, ?)", (d, n))
            os.remove(config.DEAD_FILE)
            logger.info("已将 dead.json 迁移到数据库")
        except (json.JSONDecodeError, OSError):
            pass
    conn.commit()


def init_db():
    """初始化数据库（建表 + 迁移旧数据），返回连接。"""
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    conn = sqlite3.connect(config.DB_FILE)
    conn.executescript(SCHEMA)
    _migrate(conn)
    _import_json(conn)
    conn.commit()
    return conn


def load_previous_urls(conn):
    """读取历史已发现的站点网址（排除死链域名），按域名去重，作为下次运行的种子。"""
    dead = {r[0] for r in conn.execute(
        "SELECT domain FROM dead WHERE failures >= ?", (config.MAX_DEAD_FAILURES,))}
    rows = conn.execute("SELECT url FROM sites").fetchall()
    best = {}
    for (u,) in rows:
        h = host_of(u)
        if not h or h in dead:
            continue
        if h not in best or len(u) < len(best[h]):
            best[h] = u
    return list(best.values())


def write_json(adult_meta, stats, aborted=False):
    """写带时间戳的 JSON，返回 (文件路径, 运行时间字符串)。"""
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    run_time = now_str()
    path = os.path.join(config.OUTPUT_DIR, f"adult_sites_{_timestamp_tag()}.json")
    adult_sites = {m.get("name", ""): url for url, m in adult_meta.items()}
    video_sites = {m.get("name", ""): url for url, m in adult_meta.items() if m.get("is_video")}
    payload = {
        "run_time": run_time,
        "aborted": aborted,
        "pages_crawled": stats["pages_crawled"],
        "adult_count": stats["adult_count"],
        "video_count": stats["video_count"],
        "sites": adult_sites,
        "video_sites": video_sites,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path, run_time


def save_run(conn, run_time, adult_meta, stats, json_file):
    """写入一条运行记录 + 去重后的站点（按 URL 去重，重复发现则更新）。"""
    conn.execute(
        "INSERT INTO runs (run_time, pages_crawled, adult_count, video_count, json_file) "
        "VALUES (?, ?, ?, ?, ?)",
        (run_time, stats["pages_crawled"], stats["adult_count"], stats["video_count"], json_file),
    )
    for url, meta in adult_meta.items():
        conn.execute("""
            INSERT INTO sites (name, url, adult_score, video_score, is_video, first_seen, last_seen, confirmed_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            ON CONFLICT(url) DO UPDATE SET
                last_seen = excluded.last_seen,
                confirmed_count = confirmed_count + 1,
                adult_score = MAX(adult_score, excluded.adult_score),
                video_score = MAX(video_score, excluded.video_score),
                is_video = MAX(is_video, excluded.is_video)
        """, (
            meta.get("name", ""), url,
            meta.get("adult_score", 0), meta.get("video_score", 0),
            1 if meta.get("is_video") else 0,
            run_time, run_time,
        ))
    conn.commit()


def commit_results(run_time, adult_count, video_count):
    """把本次成果物（output/*.json、keywords.json）提交到 git（可选）。"""
    if not config.AUTO_COMMIT:
        return
    message = f"运行结果 {run_time}：发现 {adult_count} 个成人内容（{video_count} 个视频站）"
    try:
        subprocess.run(
            ["git", "add", "-A"],
            cwd=config.BASE_DIR, check=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            ["git", "commit", "-m", message],
            cwd=config.BASE_DIR, check=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        logger.info("成果物已提交到 git：%s", message)
    except Exception as e:
        logger.warning("git 提交失败（忽略）：%s", e)
