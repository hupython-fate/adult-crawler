# -*- coding: utf-8 -*-
"""全局配置：层数、限速、阈值、路径等。所有模块从这里读取。"""

import os

# ---- 爬取范围 ----
MAX_DEPTH = 5            # 默认爬取层数（写死，老师要求）
UNLIMITED_DEPTH = False  # 改为 True 则无视 MAX_DEPTH，一直爬到没有新链接为止
MAX_PAGES = 1000         # 安全阀：无论层数如何，最多抓取的页面总数

# ---- 礼貌抓取 ----
# 并发越高越快，但对目标服务器压力越大，过高会被封 IP。
# 异步并发：64 是「快且尚属礼貌」的平衡点，可调到 100~200；不建议超过 300。
CONCURRENCY = 64         # 异步并发连接数（asyncio + aiohttp）
REQUEST_DELAY = 0.15     # 每批抓取之间的间隔（秒），给目标服务器喘息
REQUEST_TIMEOUT = 8      # 单次请求超时（秒）
PROGRESS_INTERVAL = 50   # 每抓取这么多页打印一次进度
SEARCH_CONCURRENCY = 6   # 种子搜索并发数（并发搜索缩短启动时间）

# 多端 User-Agent：PC / iPhone / Android，抓取时随机轮换。
# 很多站点对移动端返回更简单、更好解析的页面，且成人站本就主打移动端。
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36",
]

# 解析器：lxml 比默认 html.parser 快 2~5 倍（需 pip install lxml）
HTML_PARSER = "lxml"

# 日志级别：INFO 只看关键信息与进度；DEBUG 显示每一页的抓取细节
LOG_LEVEL = "INFO"

# ---- 种子生成 ----
SEARCH_ENGINE = "bing"       # "bing" 或 "baidu"
SEARCH_RESULT_COUNT = 20

# ---- 识别打分 ----
ADULT_THRESHOLD = 5   # 成人信号阈值
VIDEO_THRESHOLD = 4   # 视频信号阈值；两者同时达标才算「成人视频站」
SIGNAL_WEIGHTS = {"url": 3, "title": 3, "meta": 2, "heading": 2, "body": 1}

# 成人内容检测词（URL / 标题 / meta / 正文）
DETECT_KEYWORDS = [
    "porn", "xxx", "adult", "sex", "hentai", "jav", "nsfw", "18+",
    "18禁", "成人", "色情", "黄色", "黄片", "福利",
]

# 视频网址路径段：命中说明该页很可能是视频播放/详情页
VIDEO_URL_SEGMENTS = (
    "videoplay", "vodplay", "video", "play", "vod", "movie",
    "detail", "watch", "shipin",
)

# 视频内容关键词：命中说明该页是视频站而非文章/图片站
VIDEO_CONTENT_KEYWORDS = [
    "播放", "视频", "在线观看", "在线播放", "高清", "中文字幕", "无码", "有码",
    "片长", "时长", "上映", "更新", "集数", "线路", "播放器", "m3u8", ".mp4",
    "vodplay", "videoplay",
]

# ---- 成果物版本管理 ----
AUTO_COMMIT = True       # 每次运行结束后，把 output/ 与 keywords.json 提交到 git

# ---- 排除名单（非目标站点，只增不减） ----
MIN_BLOCK_OCCURRENCE = 3  # 域名抓取次数达到该值且始终无成人信号，才加入排除名单

# ---- 网络鲁棒性 ----
MAX_RETRIES = 3                # 瞬时网络失败（超时/连接错误/5xx）的重试次数
RETRY_BACKOFF = 1.0            # 退避基数（秒）：第 n 次重试前等待 backoff * 2^(n-1)
MAX_CONSECUTIVE_FAILURES = 10  # 连续网络失败达到该值判定为断网
NETWORK_PAUSE = 30             # 判定断网后暂停等待（秒）
MAX_NETWORK_PAUSES = 3         # 断网重试次数，超过则放弃本次运行
CHECKPOINT_INTERVAL = 100      # 每抓取这么多页保存一次断点

# ---- 算法去重 ----
MAX_PAGES_PER_DOMAIN = 5       # 单次运行内，非成人域名最多抓取这么多页
MAX_DEAD_FAILURES = 3          # 历史站点连续失败达该次数视为死链，从种子中排除

# ---- 路径 ----
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYWORDS_FILE = os.path.join(BASE_DIR, "keywords.json")
BLOCKLIST_FILE = os.path.join(BASE_DIR, "blocklist.json")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
DB_FILE = os.path.join(OUTPUT_DIR, "adult_sites.db")
CHECKPOINT_FILE = os.path.join(OUTPUT_DIR, "checkpoint.json")
DEAD_FILE = os.path.join(BASE_DIR, "dead.json")

# 直接跳过的非网页扩展名
SKIP_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".avi", ".mkv",
    ".zip", ".rar", ".7z", ".pdf", ".css", ".js", ".mp3", ".torrent",
)
