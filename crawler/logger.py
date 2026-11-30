# -*- coding: utf-8 -*-
"""日志子系统：统一用 logging，同时输出到控制台与滚动文件。"""

import logging
import os
from logging.handlers import RotatingFileHandler

from . import config

_configured = False


def setup_logging():
    """配置根 logger：控制台 + 滚动文件（2MB 一份，保留 5 份）。进程内只做一次。"""
    global _configured
    if _configured:
        return

    level = getattr(logging, config.LOG_LEVEL.upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(level)

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        "%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    root.addHandler(console)

    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    file_handler = RotatingFileHandler(
        os.path.join(config.OUTPUT_DIR, "crawler.log"),
        maxBytes=2 * 1024 * 1024, backupCount=5, encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    root.addHandler(file_handler)

    _configured = True
