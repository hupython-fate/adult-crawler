# -*- coding: utf-8 -*-
"""断点续爬：把爬取状态（待抓队列、去重集合、已有成果等）落盘，供断网/崩溃后恢复。"""

import json
import os
from collections import deque

from . import config


def save_checkpoint(state):
    """把爬取状态写入 output/checkpoint.json。"""
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    data = {
        "frontier": [list(item) for item in state["frontier"]],
        "seen": list(state["seen"]),
        "processed": state["processed"],
        "adult_sites": state["adult_sites"],
        "adult_meta": state["adult_meta"],
        "adult_titles": state["adult_titles"],
        "domain_stats": state["domain_stats"],
    }
    with open(config.CHECKPOINT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def load_checkpoint():
    """读取 checkpoint.json，返回状态字典；不存在或损坏返回 None。"""
    if not os.path.exists(config.CHECKPOINT_FILE):
        return None
    try:
        with open(config.CHECKPOINT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        data["frontier"] = deque(tuple(item) for item in data["frontier"])
        data["seen"] = set(data["seen"])
        return data
    except (json.JSONDecodeError, OSError, KeyError, TypeError):
        return None


def clear_checkpoint():
    """删除 checkpoint.json（正常运行结束后调用）。"""
    if os.path.exists(config.CHECKPOINT_FILE):
        os.remove(config.CHECKPOINT_FILE)
