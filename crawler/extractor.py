# -*- coding: utf-8 -*-
"""链接提取 / URL 规范化（防循环）/ 可注册域名提取 / 下载地址识别。"""

from urllib.parse import urljoin, urldefrag, urlparse, urlunparse

import tldextract

from . import config

# 离线模式：只用内置的公共后缀表快照，不联网拉取
_extract = tldextract.TLDExtract(suffix_list_urls=())

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "from", "spm", "ref", "src",
}


def normalize_url(url):
    """规范化 URL：小写主机名、去默认端口、去锚点、去尾部斜杠、去跟踪参数。"""
    u = urlparse(url)
    scheme = u.scheme.lower()
    host = (u.hostname or "").lower()
    try:
        port = u.port
    except ValueError:
        port = None   # 端口非法时按无端口处理，避免崩溃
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
    """返回主机名（小写、不含端口）。"""
    return (urlparse(url).hostname or "").lower()


def registrable_domain(host_or_url):
    """返回可注册域名（eTLD+1），如 www.3dmgame.com -> 3dmgame.com。"""
    ext = _extract(host_or_url)
    if ext.domain and ext.suffix:
        return f"{ext.domain}.{ext.suffix}".lower()
    return (urlparse(host_or_url).hostname or host_or_url).lower()


def is_download_link(url):
    """判断是否为下载地址（APK / 下载链接等）。"""
    u = url.lower()
    return any(h in u for h in config.DOWNLOAD_HINTS)
