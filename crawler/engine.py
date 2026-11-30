# -*- coding: utf-8 -*-
"""爬取引擎：异步 BFS 收集域名（不判断）+ 去重 + 白名单跳过 + 断网看门狗 + 断点续爬。"""

import asyncio
import logging
from collections import deque

import aiohttp
from bs4 import BeautifulSoup

from . import config
from .fetcher import fetch
from .extractor import extract_links, is_crawlable, normalize_url, host_of
from .checkpoint import save_checkpoint

logger = logging.getLogger(__name__)


async def collect(seed_urls, white_domains, depth, checkpoint=None):
    """链式爬取并收集域名（不做判断）。返回 (collected, stats, aborted)。"""
    if checkpoint:
        frontier = deque(checkpoint["frontier"])
        seen = set(checkpoint["seen"])
        processed = checkpoint["processed"]
        collected = checkpoint["collected"]
    else:
        frontier = deque()
        seen = set()
        processed = 0
        collected = {}

    white_domains = white_domains or set()
    per_domain_fetched = {}

    def enqueue(url, d):
        nurl = normalize_url(url)
        if nurl in seen:
            return
        host = host_of(url)
        if host in white_domains:
            return
        if per_domain_fetched.get(host, 0) >= config.MAX_PAGES_PER_DOMAIN:
            return
        seen.add(nurl)
        frontier.append((url, d))

    if checkpoint is None:
        for u in seed_urls:
            enqueue(u, 0)

    logger.info("收集层数：%d", depth)
    logger.info("并发数：%d", config.CONCURRENCY)
    logger.info("白名单域名：%d 个", len(white_domains))
    if checkpoint:
        logger.info("从断点续爬：已抓 %d 页，已收集 %d 个域名", processed, len(collected))

    session = aiohttp.ClientSession()
    consecutive_failures = 0
    network_pauses = 0
    aborted = False

    def _state():
        return {"frontier": frontier, "seen": seen, "processed": processed, "collected": collected}

    try:
        while frontier and processed < config.MAX_PAGES:
            batch = []
            while frontier and len(batch) < config.CONCURRENCY:
                batch.append(frontier.popleft())

            urls = [u for u, _ in batch]
            results = await asyncio.gather(*(fetch(u, session) for u in urls))

            for (url, d), result in zip(batch, results):
                processed += 1
                if processed % config.PROGRESS_INTERVAL == 0:
                    logger.info("进度：已抓取 %d 页，已收集 %d 个域名", processed, len(collected))

                host = host_of(url)

                if result.network_error:
                    consecutive_failures += 1
                    if consecutive_failures >= config.MAX_CONSECUTIVE_FAILURES:
                        network_pauses += 1
                        if network_pauses > config.MAX_NETWORK_PAUSES:
                            logger.error("连续断网，放弃本次运行，已保存断点")
                            aborted = True
                            save_checkpoint(_state())
                            break
                        logger.warning("疑似断网：暂停 %d 秒后重试（第 %d/%d 次）",
                                       config.NETWORK_PAUSE, network_pauses, config.MAX_NETWORK_PAUSES)
                        await asyncio.sleep(config.NETWORK_PAUSE)
                        consecutive_failures = 0
                    else:
                        logger.warning("抓取失败（%s）：%s", result.error, url)
                    continue

                consecutive_failures = 0

                if result.html is None:
                    logger.debug("跳过（%s）：%s", result.error, url)
                    continue

                per_domain_fetched[host] = per_domain_fetched.get(host, 0) + 1

                soup = None
                title = ""
                links = []
                need_title = host and host not in collected and host not in white_domains
                if need_title or d < depth:
                    try:
                        soup = BeautifulSoup(result.html, config.HTML_PARSER)
                        if soup.title and soup.title.string:
                            title = soup.title.string.strip()
                        if d < depth:
                            links = extract_links(soup, url)
                    except Exception:
                        pass

                if need_title:
                    collected[host] = {"name": title, "url": url}

                for link in links:
                    if is_crawlable(link):
                        enqueue(link, d + 1)

            if aborted:
                break
            if processed % config.CHECKPOINT_INTERVAL == 0:
                save_checkpoint(_state())
            await asyncio.sleep(config.REQUEST_DELAY)

    except (KeyboardInterrupt, asyncio.CancelledError):
        logger.warning("收到退出指令，保存断点后退出")
        aborted = True
        save_checkpoint(_state())
    finally:
        try:
            await session.close()
        except (Exception, asyncio.CancelledError):
            pass

    stats = {"pages_crawled": processed, "collected": len(collected), "depth": depth}
    return collected, stats, aborted
