# -*- coding: utf-8 -*-
"""爬取引擎：BFS 链式抓取 + 去重防循环 + 层数控制 + 视频站过滤。"""

import time
from collections import deque

from bs4 import BeautifulSoup

from . import config
from .fetcher import fetch
from .extractor import extract_links, is_crawlable, normalize_url
from .classifier import classify


def run(seed_urls, log=print):
    """执行链式爬取，返回 (target_sites, target_scores, target_titles, stats)。"""
    frontier = deque()     # 待抓取队列，元素为 (url, depth)
    seen = set()           # 所有已入队的规范化 URL，防重复入队 / 防循环
    processed = 0          # 已抓取页数
    target_sites = {}      # name -> url（仅成人视频站）
    target_scores = {}     # url -> (adult_score, video_score)
    target_titles = []     # 目标站标题（供关键词自进化用）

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
        c = classify(url, soup)

        if c.is_target:
            target_sites[c.name] = url
            target_scores[url] = (c.adult_score, c.video_score)
            target_titles.append(c.name)
            log(f"[视频站] {c.name} -> {url}  (成人分={c.adult_score}, 视频分={c.video_score}, {c.reasons})")
        elif c.is_adult:
            log(f"[成人·非视频] {url}  (成人分={c.adult_score}, 视频分={c.video_score})")
        else:
            log(f"[普通] {url}  (成人分={c.adult_score}, 视频分={c.video_score})")

        # 链式扩展：成人页的链接更可能是成人内容 -> 优先抓取（滚雪球）
        if depth_limit is None or depth < depth_limit:
            for link in extract_links(soup, url):
                if is_crawlable(link):
                    enqueue(link, depth + 1, high_priority=c.is_adult)

        time.sleep(config.REQUEST_DELAY)

    stats = {
        "pages_crawled": processed,
        "adult_count": len(target_sites),
        "depth_limit": depth_limit,
    }
    return target_sites, target_scores, target_titles, stats
