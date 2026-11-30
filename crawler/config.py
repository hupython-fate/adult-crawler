# -*- coding: utf-8 -*-
"""全局配置：层数、限速、阈值、路径等。所有模块从这里读取。"""

import os

# ---- 爬取范围 ----
MAX_DEPTH = 5            # 默认爬取层数（写死，老师要求）
UNLIMITED_DEPTH = False  # 改为 True 则无视 MAX_DEPTH，一直爬到没有新链接为止
MAX_PAGES = 1000         # 安全阀：无论层数如何，最多抓取的页面总数

# ---- 礼貌抓取 ----
REQUEST_DELAY = 1.0      # 每次请求间隔（秒）
REQUEST_TIMEOUT = 10     # 单次请求超时（秒）
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

# ---- 种子生成 ----
SEARCH_ENGINE = "bing"       # "bing" 或 "baidu"
SEARCH_RESULT_COUNT = 20

# ---- 识别打分 ----
THRESHOLD = 5
SIGNAL_WEIGHTS = {"url": 3, "title": 3, "meta": 2, "heading": 2, "body": 1}
DETECT_KEYWORDS = [
    "porn", "xxx", "adult", "sex", "hentai", "jav", "nsfw", "18+",
    "18禁", "成人", "色情", "黄色", "黄片", "福利",
]

# ---- 路径 ----
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYWORDS_FILE = os.path.join(BASE_DIR, "keywords.json")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
DB_FILE = os.path.join(OUTPUT_DIR, "adult_sites.db")

# 直接跳过的非网页扩展名
SKIP_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".avi", ".mkv",
    ".zip", ".rar", ".7z", ".pdf", ".css", ".js", ".mp3", ".torrent",
)
