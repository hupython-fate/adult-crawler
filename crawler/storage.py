# -*- coding: utf-8 -*-
"""结果落地：写带时间戳的 JSON + SQLite 持久化 + 成果物 git 提交。"""

import json
import logging
import os
import sqlite3
import subprocess
from datetime import datetime

from . import config
from .extractor import host_of

logger = logging.getLogger(__name__)

# 建表 SQL。字段与 sql/schema.sql（MySQL 版）保持一致，方便日后迁移。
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
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id      INTEGER NOT NULL,
    name        TEXT,
    url         TEXT    NOT NULL,
    adult_score INTEGER,
    video_score INTEGER,
    is_video    INTEGER,
    FOREIGN KEY (run_id) REFERENCES runs(id)
);
"""


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _timestamp_tag():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def init_db():
    """初始化（建表）并返回 SQLite 连接。"""
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    conn = sqlite3.connect(config.DB_FILE)
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


def load_previous_urls(conn):
    """读取历史已发现的站点网址，作为下一次运行的种子（按域名去重，一个域名只留一个代表 URL）。"""
    try:
        rows = conn.execute("SELECT DISTINCT url FROM sites").fetchall()
    except sqlite3.Error:
        return []
    urls = [r[0] for r in rows]
    best = {}
    for u in urls:
        h = host_of(u)
        if not h:
            continue
        if h not in best or len(u) < len(best[h]):
            best[h] = u
    return list(best.values())


def write_json(adult_sites, adult_meta, stats, aborted=False):
    """写带时间戳的 JSON，返回 (文件路径, 运行时间字符串)。aborted 标记本次是否中断。"""
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    run_time = now_str()
    path = os.path.join(config.OUTPUT_DIR, f"adult_sites_{_timestamp_tag()}.json")

    # 第二层筛选：从成果中挑出「视频站」子集
    video_sites = {
        name: url for name, url in adult_sites.items()
        if adult_meta.get(url, {}).get("is_video")
    }
    payload = {
        "run_time": run_time,
        "aborted": aborted,
        "pages_crawled": stats["pages_crawled"],
        "adult_count": stats["adult_count"],   # 第一层成果：成人内容总数
        "video_count": stats["video_count"],   # 第二层筛选：其中的视频站数
        "sites": adult_sites,                  # 所有成人内容 {名: 网址}
        "video_sites": video_sites,            # 视频站子集 {名: 网址}
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path, run_time


def save_to_db(conn, run_time, adult_sites, adult_meta, stats, json_file):
    """把本次运行结果写入数据库（参数化 SQL 防注入），返回 run_id。"""
    cur = conn.execute(
        "INSERT INTO runs (run_time, pages_crawled, adult_count, video_count, json_file) "
        "VALUES (?, ?, ?, ?, ?)",
        (run_time, stats["pages_crawled"], stats["adult_count"],
         stats["video_count"], json_file),
    )
    run_id = cur.lastrowid
    for name, url in adult_sites.items():
        meta = adult_meta.get(url, {})
        conn.execute(
            "INSERT INTO sites (run_id, name, url, adult_score, video_score, is_video) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (run_id, name, url, meta.get("adult_score", 0),
             meta.get("video_score", 0), 1 if meta.get("is_video") else 0),
        )
    conn.commit()
    return run_id


def commit_results(run_time, adult_count, video_count):
    """把本次成果物（output/*.json、keywords.json、blocklist.json）提交到 git（可选）。"""
    if not config.AUTO_COMMIT:
        return
    message = f"运行结果 {run_time}：发现 {adult_count} 个成人内容（{video_count} 个视频站）"
    try:
        subprocess.run(
            ["git", "add", "output", "keywords.json", "blocklist.json", "dead.json"],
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
