# -*- coding: utf-8 -*-
"""结果落地：写带时间戳的 JSON + SQLite 持久化 + 成果物 git 提交。"""

import json
import os
import sqlite3
import subprocess
from datetime import datetime

from . import config

# 建表 SQL。字段与 sql/schema.sql（MySQL 版）保持一致，方便日后迁移。
SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    run_time       TEXT    NOT NULL,
    pages_crawled  INTEGER,
    adult_count    INTEGER,
    json_file      TEXT
);

CREATE TABLE IF NOT EXISTS sites (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id      INTEGER NOT NULL,
    name        TEXT,
    url         TEXT    NOT NULL,
    adult_score INTEGER,
    video_score INTEGER,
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
    """读取历史已发现的站点网址，作为下一次运行的种子（种子自进化）。"""
    try:
        rows = conn.execute("SELECT DISTINCT url FROM sites").fetchall()
        return [r[0] for r in rows]
    except sqlite3.Error:
        return []


def write_json(target_sites, target_scores, stats):
    """写带时间戳的 JSON，返回 (文件路径, 运行时间字符串)。"""
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    run_time = now_str()
    path = os.path.join(config.OUTPUT_DIR, f"adult_sites_{_timestamp_tag()}.json")
    payload = {
        "run_time": run_time,
        "pages_crawled": stats["pages_crawled"],
        "adult_count": stats["adult_count"],
        "sites": target_sites,   # {网站名: 网址}
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path, run_time


def save_to_db(conn, run_time, target_sites, target_scores, stats, json_file):
    """把本次运行结果写入数据库（参数化 SQL 防注入），返回 run_id。"""
    cur = conn.execute(
        "INSERT INTO runs (run_time, pages_crawled, adult_count, json_file) "
        "VALUES (?, ?, ?, ?)",
        (run_time, stats["pages_crawled"], stats["adult_count"], json_file),
    )
    run_id = cur.lastrowid
    for name, url in target_sites.items():
        adult_score, video_score = target_scores.get(url, (0, 0))
        conn.execute(
            "INSERT INTO sites (run_id, name, url, adult_score, video_score) "
            "VALUES (?, ?, ?, ?, ?)",
            (run_id, name, url, adult_score, video_score),
        )
    conn.commit()
    return run_id


def commit_results(run_time, adult_count):
    """把本次成果物（output/*.json、keywords.json）提交到 git（可选）。"""
    if not config.AUTO_COMMIT:
        return
    message = f"运行结果 {run_time}：发现 {adult_count} 个成人视频网站"
    try:
        subprocess.run(
            ["git", "add", "output", "keywords.json"],
            cwd=config.BASE_DIR, check=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            ["git", "commit", "-m", message],
            cwd=config.BASE_DIR, check=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        print(f"成果物已提交到 git：{message}")
    except Exception as e:
        print(f"[git 提交失败（忽略）] {e}")
