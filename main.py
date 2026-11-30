# -*- coding: utf-8 -*-
"""
程序入口：python main.py

流程：问层数 -> 爬取收集域名/下载地址（不判断）-> 去重入库 -> 人工判断/查看/管理（交互）
      -> 从黑名单提取关键词 -> 汇总。
"""

import asyncio
import logging

from crawler import config
from crawler.logger import setup_logging
from crawler.keywords import load_seed_keywords, extract_top_terms, evolve
from crawler.seeder import generate_seeds
from crawler.engine import collect
from crawler.checkpoint import load_checkpoint, clear_checkpoint
from crawler.storage import (
    init_db, load_black, load_white, save_collected, save_downloads, list_domains,
    count_stats, commit_results, now_str,
)
from crawler.query import interactive

logger = logging.getLogger(__name__)


def ask_depth():
    """询问递归层数：回车默认 5，范围 2~1000。"""
    try:
        s = input("递归层数（回车默认 5，范围 2-1000）: ").strip()
    except EOFError:
        return config.DEFAULT_DEPTH
    if not s:
        return config.DEFAULT_DEPTH
    try:
        d = int(s)
    except ValueError:
        logger.warning("输入无效，使用默认 %d", config.DEFAULT_DEPTH)
        return config.DEFAULT_DEPTH
    return max(config.MIN_DEPTH, min(config.MAX_DEPTH_CAP, d))


def run_collect(seed_urls, white, depth, checkpoint):
    """运行异步收集，捕获 Ctrl+C 并优雅退出。"""
    try:
        return asyncio.run(collect(seed_urls, white, depth, checkpoint=checkpoint))
    except KeyboardInterrupt:
        logger.warning("已收到退出指令（Ctrl+C）")
        cp = load_checkpoint()
        if cp:
            collected = cp.get("collected", {})
            downloads = cp.get("downloads", {})
            stats = {"pages_crawled": cp.get("processed", 0), "collected": len(collected), "depth": depth}
            return collected, downloads, stats, True
        return {}, {}, {"pages_crawled": 0, "collected": 0, "depth": depth}, True


def main():
    setup_logging()
    logger.info("=" * 60)
    logger.info("链式成人网站发现爬虫")
    logger.info("=" * 60)

    conn = init_db()

    depth = ask_depth()

    black = load_black(conn)
    white = load_white(conn)
    logger.info("黑名单（成人站）%d 个，白名单（非成人站）%d 个", len(black), len(white))

    # 断点：先问用户是否续爬
    checkpoint = load_checkpoint()
    resume = False
    if checkpoint:
        try:
            ans = input("检测到上次未完成的断点，是否续爬？(Y/n): ").strip().lower()
        except EOFError:
            ans = ""
        if ans == "n":
            clear_checkpoint()
            checkpoint = None
            logger.info("已删除断点，重新开始")
        else:
            resume = True

    if resume:
        collected, downloads, stats, aborted = run_collect([], white, depth, checkpoint)
    else:
        seed_keywords = load_seed_keywords()
        logger.info("载入种子关键词 %d 个", len(seed_keywords))
        searched = generate_seeds(seed_keywords)
        black_seeds = [(d if d.startswith("http") else "https://" + d) for d in black]
        seed_urls = list(searched) + black_seeds
        logger.info("种子总数：%d（关键词 %d + 黑名单 %d）", len(seed_urls), len(searched), len(black))
        collected, downloads, stats, aborted = run_collect(seed_urls, white, depth, None)

    # 去重入库（域名 + 下载地址）
    new_count = save_collected(conn, collected)
    new_dl = save_downloads(conn, downloads)
    logger.info("本次收集 %d 个域名（新增 %d），下载地址 %d 条（新增 %d）",
                len(collected), new_count, len(downloads), new_dl)

    if aborted:
        logger.warning("运行中断：已保存部分结果，断点已保留，下次可续爬")
        conn.close()
        return

    clear_checkpoint()

    # 交互：判断 / 查看 / 管理 / 退出
    interactive(conn)

    # 从黑名单提取关键词
    titles = [r[1] for r in list_domains(conn, "black") if r[1]]
    top = extract_top_terms(titles, top_n=3)
    added = evolve(top)
    logger.info("关键词自进化：%s", "新增 " + str(added) if added else "无新增")

    s = count_stats(conn)
    logger.info("=" * 60)
    logger.info("黑名单（成人站）：%d，白名单（非成人站）：%d，灰名单（待判断）：%d",
                s["black"], s["white"], s["gray"])
    logger.info("=" * 60)

    commit_results(now_str(), new_count)
    conn.close()


if __name__ == "__main__":
    main()
