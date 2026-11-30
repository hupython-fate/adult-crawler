# -*- coding: utf-8 -*-
"""爬取引擎：BFS 链式抓取 + 多线程并发 + 去重防循环 + 排除名单 + 两层筛选。"""

import logging
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup

from . import config
from .fetcher import fetch
from .extractor import extract_links, is_crawlable, normalize_url, host_of
from .classifier import classify

logger = logging.getLogger(__name__)


def run(seed_urls, blocked=None):
    """执行链式爬取，返回 (adult_sites, adult_meta, adult_titles, stats, domain_stats)。"""
    frontier = deque()     # 待抓取队列，元素为 (url, depth)
    seen = set()           # 所有已入队的规范化 URL，防重复入队 / 防循环
    processed = 0          # 已抓取页数
    adult_sites = {}       # name -> url（成人内容，第一层成果）
    adult_meta = {}        # url -> {"adult_score", "video_score", "is_video"}
    adult_titles = []      # 成人内容标题（供关键词自进化用）
    domain_stats = {}      # host -> {"fetched", "adult", "zero"}
    blocked = blocked or set()

    def enqueue(url, depth, high_priority=False):
        nurl = normalize_url(url)
        if nurl in seen:
            return
        if host_of(url) in blocked:
            return
        seen.add(nurl)
        if high_priority:
            frontier.appendleft((url, depth))
        else:
            frontier.append((url, depth))

    for u in seed_urls:
        enqueue(u, 0)

    depth_limit = None if config.UNLIMITED_DEPTH else config.MAX_DEPTH
    logger.info("层数上限：%s", "无限（爬到底）" if depth_limit is None else depth_limit)
    logger.info("并发线程数：%d", config.CONCURRENCY)
    logger.info("排除名单域名：%d 个", len(blocked))

    # 复用连接池，避免每个请求都做一次 TCP/TLS 握手（UA 在 fetch 里逐请求轮换）
    session = requests.Session()

    with ThreadPoolExecutor(max_workers=config.CONCURRENCY) as pool:
        while frontier and processed < config.MAX_PAGES:
            # 从队首取一批（最多 CONCURRENCY 个）URL
            batch = []
            while frontier and len(batch) < config.CONCURRENCY:
                batch.append(frontier.popleft())

            # 并发抓取这一批（fetch 内部已捕获网络异常，失败返回 None）
            urls = [u for u, _ in batch]
            htmls = list(pool.map(lambda u: fetch(u, session=session), urls))

            # 结果处理保持单线程，共享结构无需加锁
            for (url, depth), html in zip(batch, htmls):
                processed += 1
                if processed % config.PROGRESS_INTERVAL == 0:
                    logger.info("进度：已抓取 %d 页，当前成果 %d 个", processed, len(adult_sites))

                if html is None:
                    logger.debug("[跳过] %s", url)
                    continue

                soup = BeautifulSoup(html, config.HTML_PARSER)
                c = classify(url, soup)

                # 域名统计（用于运行后更新排除名单）
                host = host_of(url)
                st = domain_stats.setdefault(host, {"fetched": 0, "adult": 0, "zero": 0})
                st["fetched"] += 1
                if c.is_adult:
                    st["adult"] += 1
                if c.adult_score == 0:
                    st["zero"] += 1

                if c.is_adult:
                    adult_sites[c.name] = url
                    adult_meta[url] = {
                        "adult_score": c.adult_score,
                        "video_score": c.video_score,
                        "is_video": c.is_video,
                    }
                    adult_titles.append(c.name)
                    tag = "视频" if c.is_video else "非视频"
                    logger.info("[成人·%s] %s -> %s (成人分=%d, 视频分=%d, %s)",
                                tag, c.name, url, c.adult_score, c.video_score, c.reasons)
                else:
                    logger.debug("[普通] %s (成人分=%d, 视频分=%d)",
                                 url, c.adult_score, c.video_score)

                # 链式扩展：成人页的链接更可能是成人内容 -> 优先抓取（滚雪球）
                if depth_limit is None or depth < depth_limit:
                    for link in extract_links(soup, url):
                        if is_crawlable(link):
                            enqueue(link, depth + 1, high_priority=c.is_adult)

            # 每批之间休息一下，避免给目标服务器造成过大压力
            time.sleep(config.REQUEST_DELAY)

    stats = {
        "pages_crawled": processed,
        "adult_count": len(adult_sites),
        "video_count": sum(1 for m in adult_meta.values() if m["is_video"]),
        "depth_limit": depth_limit,
    }
    return adult_sites, adult_meta, adult_titles, stats, domain_stats
