# -*- coding: utf-8 -*-
"""全局配置：抓取范围、礼貌抓取、鲁棒性、路径等。"""

import os

# ---- 抓取范围 ----
DEFAULT_DEPTH = 5        # 默认递归层数（用户回车时使用）
MIN_DEPTH = 2            # 最小层数
MAX_DEPTH_CAP = 1000     # 最大层数
MAX_PAGES = 5000         # 安全阀：单次运行最多抓取的页面总数
MAX_PAGES_PER_DOMAIN = 3  # 同一域名最多抓取这么多页（收集域名，无需抓太多）

# 直接跳过的非网页扩展名
SKIP_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".avi", ".mkv",
    ".zip", ".rar", ".7z", ".pdf", ".css", ".js", ".mp3", ".torrent",
)

# 下载地址关键词（用于识别 APK / 下载链接）
DOWNLOAD_HINTS = (".apk", "download", "下载", "apk", "安卓")

# 动态渲染：True 时用 Playwright 渲染 JS 后再提取链接（慢但更全）
USE_DYNAMIC = False
DYNAMIC_CONCURRENCY = 8   # 动态渲染的并发页数（浏览器页签，不宜太高）

# ---- 礼貌抓取 ----
CONCURRENCY = 64         # 异步并发连接数
REQUEST_DELAY = 0.15     # 每批抓取之间的间隔（秒）
REQUEST_TIMEOUT = 8      # 单次请求超时（秒）
PROGRESS_INTERVAL = 50   # 每抓取这么多页打印一次进度
SEARCH_CONCURRENCY = 6   # 种子搜索并发数
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36",
]

# ---- 网络鲁棒性 ----
MAX_RETRIES = 3
RETRY_BACKOFF = 1.0
MAX_CONSECUTIVE_FAILURES = 10
NETWORK_PAUSE = 30
MAX_NETWORK_PAUSES = 3
CHECKPOINT_INTERVAL = 100

# ---- 其它 ----
SEARCH_ENGINE = "bing"
SEARCH_RESULT_COUNT = 20
HTML_PARSER = "lxml"
LOG_LEVEL = "INFO"
AUTO_COMMIT = True

# ---- 路径 ----
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYWORDS_FILE = os.path.join(BASE_DIR, "keywords.json")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
DB_FILE = os.path.join(OUTPUT_DIR, "adult_sites.db")
CHECKPOINT_FILE = os.path.join(OUTPUT_DIR, "checkpoint.json")
