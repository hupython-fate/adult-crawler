# -*- coding: utf-8 -*-
"""爬取引擎：BFS 链式抓取 + 多线程并发 + 去重防循环 + 排除名单 + 站内上限 + 两层筛选 + 断网看门狗 + 断点续爬。"""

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
from .checkpoint import save_checkpoint

logger = logging.getLogger(__name__)


def run(seed_urls, blocked=None, checkpoint=None):
    """执行链式爬取。

    返回 (adult_sites, adult_meta, adult_titles, stats, domain_stats, aborted)。

    checkpoint：传入上次保存的断点状态则续爬；None 则全新开始。
    aborted：True 表示因断网或用户 Ctrl+C 提前结束（已保存断点，下次可续爬）。
    """
    if checkpoint:
        frontier = deque(checkpoint["frontier"])
        seen = set(checkpoint["seen"])
        processed = checkpoint["processed"]
        adult_sites = checkpoint["adult_sites"]
        adult_meta = checkpoint["adult_meta"]
        adult_titles = checkpoint["adult_titles"]
        domain_stats = checkpoint["domain_stats"]
    else:
        frontier = deque()
        seen = set()
        processed = 0
        adult_sites = {}
        adult_meta = {}
        adult_titles = []
        domain_stats = {}

    blocked = blocked or set()

    def _stat(host):
        """取（或建）某域名的统计项，并补齐字段（兼容旧断点）。"""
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
        # 站内页面上限：该域名已抓满 N 页且始终无成人信号，则不再入队
        st = domain_stats.get(host)
        if st and st["fetched"] >= config.MAX_PAGES_PER_DOMAIN and st["zero"] == st["fetched"]:
            return
        seen.add(nurl)
        if high_priority:
            frontier.appendleft((url, depth))
        else:
            frontier.append((url, depth))

    # 全新开始才播种；续爬时 frontier 已从断点恢复
    if checkpoint is None:
        for u in seed_urls:
            enqueue(u, 0)

    depth_limit = None if config.UNLIMITED_DEPTH else config.MAX_DEPTH
    logger.info("层数上限：%s", "无限（爬到底）" if depth_limit is None else depth_limit)
    logger.info("并发线程数：%d", config.CONCURRENCY)
    logger.info("排除名单域名：%d 个", len(blocked))
    if checkpoint:
        logger.info("从断点续爬：已抓 %d 页，队列余 %d 个 URL", processed, len(frontier))

    session = requests.Session()
    consecutive_failures = 0   # 连续网络失败计数
    network_pauses = 0         # 已进行的断网暂停次数
    aborted = False

    def _current_state():
        return {
            "frontier": frontier,
            "seen": seen,
            "processed": processed,
            "adult_sites": adult_sites,
            "adult_meta": adult_meta,
            "adult_titles": adult_titles,
            "domain_stats": domain_stats,
        }

    try:
        with ThreadPoolExecutor(max_workers=config.CONCURRENCY) as pool:
            while frontier and processed < config.MAX_PAGES:
                batch = []
                while frontier and len(batch) < config.CONCURRENCY:
                    batch.append(frontier.popleft())

                urls = [u for u, _ in batch]
                results = list(pool.map(lambda u: fetch(u, session=session), urls))

                for (url, depth), result in zip(batch, results):
                    processed += 1
                    if processed % config.PROGRESS_INTERVAL == 0:
                        logger.info("进度：已抓取 %d 页，当前成果 %d 个", processed, len(adult_sites))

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
                            time.sleep(config.NETWORK_PAUSE)
                            consecutive_failures = 0
                        else:
                            logger.warning("抓取失败（网络）：%s", url)
                        continue

                    consecutive_failures = 0

                    if result.html is None:
                        _stat(host)["fail"] += 1
                        logger.debug("[跳过] %s", url)
                        continue

                    soup = BeautifulSoup(result.html, config.HTML_PARSER)
                    c = classify(url, soup)

                    st = _stat(host)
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

                if aborted:
                    break

                # 周期性保存断点
                if processed % config.CHECKPOINT_INTERVAL == 0:
                    save_checkpoint(_current_state())

                # 每批之间休息一下，避免给目标服务器造成过大压力
                time.sleep(config.REQUEST_DELAY)

    except KeyboardInterrupt:
        logger.warning("收到 Ctrl+C，正在保存断点后退出…")
        aborted = True
        save_checkpoint(_current_state())

    stats = {
        "pages_crawled": processed,
        "adult_count": len(adult_sites),
        "video_count": sum(1 for m in adult_meta.values() if m["is_video"]),
        "depth_limit": depth_limit,
    }
    return adult_sites, adult_meta, adult_titles, stats, domain_stats, aborted
