# -*- coding: utf-8 -*-
"""爬取引擎：异步 BFS 链式抓取（asyncio + aiohttp）+ 去重防循环 + 排除名单 + 站内上限 + 两层筛选 + 断网看门狗 + 断点续爬。"""

import asyncio
import logging
from collections import deque

import aiohttp
from bs4 import BeautifulSoup

from . import config
from .fetcher import fetch
from .extractor import extract_links, is_crawlable, normalize_url, host_of
from .classifier import classify
from .checkpoint import save_checkpoint

logger = logging.getLogger(__name__)


async def run(seed_urls, blocked=None, checkpoint=None):
    """执行链式爬取（异步）。

    返回 (adult_meta, adult_titles, stats, domain_stats, aborted)。
    adult_meta：{url: {"name", "adult_score", "video_score", "is_video"}}，以 URL 为键去重。
    """
    if checkpoint:
        frontier = deque(checkpoint["frontier"])
        seen = set(checkpoint["seen"])
        processed = checkpoint["processed"]
        adult_meta = checkpoint["adult_meta"]
        adult_titles = checkpoint["adult_titles"]
        domain_stats = checkpoint["domain_stats"]
        # 兼容旧断点：确保每个条目有 name 字段
        for url, meta in adult_meta.items():
            meta.setdefault("name", host_of(url) or url)
    else:
        frontier = deque()
        seen = set()
        processed = 0
        adult_meta = {}
        adult_titles = []
        domain_stats = {}

    blocked = blocked or set()

    def _stat(host):
        st = domain_stats.setdefault(
            host, {"fetched": 0, "fail": 0, "adult": 0, "zero": 0}
        )
        for k in ("fetched", "fail", "adult", "zero"):
            st.setdefault(k, 0)
        return st

    def enqueue(url, depth, high_priority=False):
        nurl = normalize_url(url)
        if nurl in seen:
            return
        host = host_of(url)
        if host in blocked:
            return
        st = domain_stats.get(host)
        if st and st["fetched"] >= config.MAX_PAGES_PER_DOMAIN and st["zero"] == st["fetched"]:
            return
        seen.add(nurl)
        if high_priority:
            frontier.appendleft((url, depth))
        else:
            frontier.append((url, depth))

    if checkpoint is None:
        for u in seed_urls:
            enqueue(u, 0)

    depth_limit = None if config.UNLIMITED_DEPTH else config.MAX_DEPTH
    logger.info("层数上限：%s", "无限（爬到底）" if depth_limit is None else depth_limit)
    logger.info("异步并发数：%d", config.CONCURRENCY)
    logger.info("排除名单域名：%d 个", len(blocked))
    if checkpoint:
        logger.info("从断点续爬：已抓 %d 页，队列余 %d 个 URL", processed, len(frontier))

    session = aiohttp.ClientSession()
    consecutive_failures = 0
    network_pauses = 0
    aborted = False

    def _current_state():
        return {
            "frontier": frontier,
            "seen": seen,
            "processed": processed,
            "adult_meta": adult_meta,
            "adult_titles": adult_titles,
            "domain_stats": domain_stats,
        }

    try:
        while frontier and processed < config.MAX_PAGES:
            batch = []
            while frontier and len(batch) < config.CONCURRENCY:
                batch.append(frontier.popleft())

            urls = [u for u, _ in batch]
            results = await asyncio.gather(*(fetch(u, session) for u in urls))

            for (url, depth), result in zip(batch, results):
                processed += 1
                if processed % config.PROGRESS_INTERVAL == 0:
                    logger.info("进度：已抓取 %d 页，当前成果 %d 个", processed, len(adult_meta))

                host = host_of(url)

                if result.network_error:
                    _stat(host)["fail"] += 1
                    consecutive_failures += 1
                    if consecutive_failures >= config.MAX_CONSECUTIVE_FAILURES:
                        network_pauses += 1
                        if network_pauses > config.MAX_NETWORK_PAUSES:
                            logger.error("连续断网 %d 次，放弃本次运行，已保存断点", network_pauses)
                            aborted = True
                            save_checkpoint(_current_state())
                            break
                        logger.warning(
                            "疑似断网：连续 %d 次抓取失败，暂停 %d 秒后重试（第 %d/%d 次）",
                            consecutive_failures, config.NETWORK_PAUSE,
                            network_pauses, config.MAX_NETWORK_PAUSES,
                        )
                        await asyncio.sleep(config.NETWORK_PAUSE)
                        consecutive_failures = 0
                    else:
                        logger.warning("抓取失败（网络）：%s", url)
                    continue

                consecutive_failures = 0

                if result.html is None:
                    _stat(host)["fail"] += 1
                    logger.debug("[跳过] %s", url)
                    continue

                try:
                    soup = BeautifulSoup(result.html, config.HTML_PARSER)
                    c = classify(url, soup)

                    st = _stat(host)
                    st["fetched"] += 1
                    if c.is_adult:
                        st["adult"] += 1
                    if c.adult_score == 0:
                        st["zero"] += 1

                    if c.is_adult:
                        adult_meta[url] = {
                            "name": c.name,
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

                    if depth_limit is None or depth < depth_limit:
                        for link in extract_links(soup, url):
                            if is_crawlable(link):
                                enqueue(link, depth + 1, high_priority=c.is_adult)
                except Exception as e:
                    # 单个页面解析/分类异常不应中断整个爬取
                    _stat(host)["fail"] += 1
                    logger.warning("处理页面异常（跳过）：%s -> %s", url, e)

            if aborted:
                break

            if processed % config.CHECKPOINT_INTERVAL == 0:
                save_checkpoint(_current_state())

            await asyncio.sleep(config.REQUEST_DELAY)

    except KeyboardInterrupt:
        logger.warning("收到 Ctrl+C，正在保存断点后退出…")
        aborted = True
        save_checkpoint(_current_state())
    finally:
        await session.close()

    stats = {
        "pages_crawled": processed,
        "adult_count": len(adult_meta),
        "video_count": sum(1 for m in adult_meta.values() if m["is_video"]),
        "depth_limit": depth_limit,
    }
    return adult_meta, adult_titles, stats, domain_stats, aborted
