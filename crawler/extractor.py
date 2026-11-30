# -*- coding: utf-8 -*-
"""链接提取与 URL 规范化（防循环的关键）。"""

from urllib.parse import urljoin, urldefrag, urlparse, urlunparse

from . import config

# 常见的跟踪参数，去掉它们可减少「同一页面不同 URL」造成的重复抓取
TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "from", "spm", "ref", "src",
}


def normalize_url(url):
    """规范化 URL：小写主机名、去默认端口、去锚点、去尾部斜杠、去跟踪参数。

    这样 http://A.com、http://a.com:80、http://A.com/#x 会被判为同一页面，
    避免 A→B→A 之类的循环抓取。
    """
    u = urlparse(url)
    scheme = u.scheme.lower()
    host = (u.hostname or "").lower()
    try:
        port = u.port
    except ValueError:
        port = None   # 端口非法（如 http://h:abc/）时按无端口处理，避免崩溃
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        port = None
    netloc = host if port is None else f"{host}:{port}"
    path = u.path.rstrip("/") or "/"

    parts = []
    for p in u.query.split("&"):
        if not p:
            continue
        key = p.split("=", 1)[0].lower()
        if key not in TRACKING_PARAMS:
            parts.append(p)
    query = "&".join(parts)

    return urlunparse((scheme, netloc, path, u.params, query, ""))


def is_crawlable(url):
    """只抓 http/https，且不是图片/视频/压缩包等非网页资源。"""
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.netloc:
        return False
    return not u.path.lower().endswith(config.SKIP_EXTENSIONS)


def extract_links(soup, base_url):
    """提取页面中所有 <a> 链接，转成绝对地址并去掉 # 锚点。"""
    links = []
    for a in soup.find_all("a", href=True):
        absolute = urljoin(base_url, a["href"])
        absolute, _ = urldefrag(absolute)
        links.append(absolute)
    return links


def host_of(url):
    """返回 URL 的主机名（小写、不含端口），用于域名级统计与排除。"""
    return (urlparse(url).hostname or "").lower()
