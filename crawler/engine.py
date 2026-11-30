# -*- coding: utf-8 -*-
"""爬取引擎：BFS 链式抓取 + 去重防循环 + 层数控制。"""

import time
from collections import deque

from bs4 import BeautifulSoup

from . import config
from .fetcher import fetch
from .extractor import extract_links, is_crawlable, normalize_url
from .classifier import classify


def run(seed_urls, log=print):
    """执行链式爬取，返回 (adult_sites, adult_scores, adult_titles, stats)。"""
    frontier = deque()     # 待抓取队列，元素为 (url, depth)
    seen = set()           # 所有已入队的规范化 URL，防重复入队 / 防循环
    processed = 0          # 已抓取页数
    adult_sites = {}       # name -> url
    adult_scores = {}      # url -> score
    adult_titles = []      # 成人站标题（供关键词自进化用）

    def enqueue(url, depth, high_priority=False):
        nurl = normalize_url(url)
        if nurl in seen:
            return
        seen.add(nurl)
        if high_priority:
            frontier.appendleft((url, depth))
        else:
            frontier.append((url, depth))

    for u in seed_urls:
        enqueue(u, 0)

    depth_limit = None if config.UNLIMITED_DEPTH else config.MAX_DEPTH
    log(f"层数上限：{'无限（爬到底）' if depth_limit is None else depth_limit}")

    while frontier and processed < config.MAX_PAGES:
        url, depth = frontier.popleft()
        processed += 1

        html = fetch(url)
        if html is None:
            log(f"[跳过] {url}")
            time.sleep(config.REQUEST_DELAY)
            continue

        soup = BeautifulSoup(html, "html.parser")
        is_adult, score, name, reasons = classify(url, soup)

        if is_adult:
            adult_sites[name] = url
            adult_scores[url] = score
            adult_titles.append(name)
            log(f"[成人] {name} -> {url}  (score={score}, {reasons})")
        else:
            log(f"[普通] {url}  (score={score})")

        # 链式扩展：成人页的链接更可能是成人站 -> 优先抓取（滚雪球）
        if depth_limit is None or depth < depth_limit:
            for link in extract_links(soup, url):
                if is_crawlable(link):
                    enqueue(link, depth + 1, high_priority=is_adult)

        time.sleep(config.REQUEST_DELAY)

    stats = {
        "pages_crawled": processed,
        "adult_count": len(adult_sites),
        "depth_limit": depth_limit,
    }
    return adult_sites, adult_scores, adult_titles, stats
