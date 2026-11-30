# -*- coding: utf-8 -*-
"""断点续爬：把爬取状态（队列、去重集合、已收集域名）落盘，供断网/崩溃后恢复。"""

import json
import os
from collections import deque

from . import config


def save_checkpoint(state):
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    data = {
        "frontier": [list(item) for item in state["frontier"]],
        "seen": list(state["seen"]),
        "processed": state["processed"],
        "collected": state["collected"],
        "downloads": state.get("downloads", {}),
    }
    with open(config.CHECKPOINT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def load_checkpoint():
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
    if os.path.exists(config.CHECKPOINT_FILE):
        os.remove(config.CHECKPOINT_FILE)
