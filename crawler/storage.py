# -*- coding: utf-8 -*-
"""结果落地：写带时间戳的 JSON + 存入 SQLite（标准 SQL，便于日后迁 MySQL）。"""

import json
import os
import sqlite3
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
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id  INTEGER NOT NULL,
    name    TEXT,
    url     TEXT    NOT NULL,
    score   INTEGER,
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


def write_json(adult_sites, adult_scores, stats):
    """写带时间戳的 JSON，返回 (文件路径, 运行时间字符串)。"""
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    run_time = now_str()
    path = os.path.join(config.OUTPUT_DIR, f"adult_sites_{_timestamp_tag()}.json")
    payload = {
        "run_time": run_time,
        "pages_crawled": stats["pages_crawled"],
        "adult_count": stats["adult_count"],
        "sites": adult_sites,   # {网站名: 网址}
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path, run_time


def save_to_db(conn, run_time, adult_sites, adult_scores, stats, json_file):
    """把本次运行结果写入数据库（参数化 SQL 防注入），返回 run_id。"""
    cur = conn.execute(
        "INSERT INTO runs (run_time, pages_crawled, adult_count, json_file) "
        "VALUES (?, ?, ?, ?)",
        (run_time, stats["pages_crawled"], stats["adult_count"], json_file),
    )
    run_id = cur.lastrowid
    for name, url in adult_sites.items():
        conn.execute(
            "INSERT INTO sites (run_id, name, url, score) VALUES (?, ?, ?, ?)",
            (run_id, name, url, adult_scores.get(url, 0)),
        )
    conn.commit()
    return run_id
