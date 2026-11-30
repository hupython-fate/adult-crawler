# -*- coding: utf-8 -*-
"""种子生成：用关键词向搜索引擎发起搜索（并发），返回候选网址。"""

import logging
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from . import config
from .fetcher import random_ua

logger = logging.getLogger(__name__)


def search_bing(query, count=None):
    """用 Bing 搜索关键词，返回结果网址列表。"""
    count = count or config.SEARCH_RESULT_COUNT
    urls = []
    try:
        resp = requests.get(
            "https://cn.bing.com/search",
            params={"q": query, "count": count},
            headers={"User-Agent": random_ua()},
            timeout=config.REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, config.HTML_PARSER)
        for a in soup.select("li.b_algo h2 a"):
            href = a.get("href")
            if href and href.startswith("http"):
                urls.append(href)
    except requests.RequestException as e:
        logger.warning("搜索失败 %s: %s", query, e.__class__.__name__)
    return urls


def search_baidu(query, count=None):
    """用百度搜索关键词（反爬较严，可能被安全验证拦截，仅供备选）。"""
    count = count or config.SEARCH_RESULT_COUNT
    urls = []
    try:
        resp = requests.get(
            "https://www.baidu.com/s",
            params={"wd": query, "rn": count},
            headers={"User-Agent": random_ua()},
            timeout=config.REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, config.HTML_PARSER)
        for a in soup.select("h3.t a"):
            href = a.get("href")
            if href and href.startswith("http"):
                urls.append(href)
    except requests.RequestException as e:
        logger.warning("搜索失败 %s: %s", query, e.__class__.__name__)
    return urls


def _clean_seed_url(url):
    """过滤掉搜索引擎自身的跳转链接等无效结果。"""
    netloc = urlparse(url).netloc.lower()
    for bad in ("bing.com", "baidu.com", "microsoft.com", "google.com"):
        if bad in netloc:
            return None
    return url


def _search_one(kw):
    """搜索单个关键词，返回 (关键词, 结果列表)。"""
    if config.SEARCH_ENGINE == "baidu":
        return kw, search_baidu(kw)
    return kw, search_bing(kw)


def generate_seeds(keywords):
    """并发搜索所有关键词，汇总去重，返回种子网址集合。"""
    seeds = set()
    workers = max(1, min(len(keywords), config.SEARCH_CONCURRENCY))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for kw, urls in pool.map(_search_one, keywords):
            logger.info("[关键词] %s -> %d 个结果", kw, len(urls))
            for u in urls:
                u = _clean_seed_url(u)
                if u:
                    seeds.add(u)
    return seeds
