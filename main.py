# -*- coding: utf-8 -*-
"""
程序入口：python main.py

流程：问层数 -> 爬取收集域名（不判断）-> 域名去重入库 -> 对照黑白名单过滤
      -> 人工判断（黑/白/灰）-> 从黑名单提取关键词 -> 查询菜单。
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
    init_db, load_black, load_white, save_collected, list_domains,
    count_stats, write_json, commit_results, now_str,
)
from crawler.query import interactive, review_gray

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


def main():
    setup_logging()
    logger.info("=" * 60)
    logger.info("链式成人网站发现爬虫")
    logger.info("=" * 60)

    conn = init_db()

    # 1) 询问层数
    depth = ask_depth()

    # 2) 加载黑白名单
    black = load_black(conn)
    white = load_white(conn)
    logger.info("黑名单（成人站）%d 个，白名单（非成人站）%d 个", len(black), len(white))

    # 3) 种子：关键词搜索 + 黑名单域名
    seed_keywords = load_seed_keywords()
    logger.info("载入种子关键词 %d 个", len(seed_keywords))
    searched = generate_seeds(seed_keywords)
    black_seeds = [(d if d.startswith("http") else "https://" + d) for d in black]
    seed_urls = list(searched) + black_seeds
    logger.info("种子总数：%d（关键词 %d + 黑名单 %d）", len(seed_urls), len(searched), len(black))

    # 4) 爬取收集域名（不判断）
    checkpoint = load_checkpoint()
    if checkpoint:
        logger.info("检测到断点，续爬")
        collected, stats, aborted = asyncio.run(collect([], white, depth, checkpoint=checkpoint))
    else:
        collected, stats, aborted = asyncio.run(collect(seed_urls, white, depth))

    # 5) 去重入库（黑/白已有则跳过，其余作灰名单）
    new_count = save_collected(conn, collected)
    run_time = now_str()
    json_file = write_json(collected, run_time)

    if aborted:
        logger.warning("运行中断，已保存断点与部分域名")
    else:
        clear_checkpoint()

    logger.info("本次收集 %d 个域名，新增 %d 个", len(collected), new_count)
    logger.info("JSON 快照：%s", json_file)

    # 6) 人工判断（灰名单 -> 黑/白）
    try:
        ans = input("\n是否现在进行人工判断？(Y/n): ").strip().lower()
    except EOFError:
        ans = ""
    if ans != "n":
        review_gray(conn)

    # 7) 从黑名单提取关键词
    titles = [r[1] for r in list_domains(conn, "black") if r[1]]
    top = extract_top_terms(titles, top_n=3)
    added = evolve(top)
    logger.info("关键词自进化：%s", "新增 " + str(added) if added else "无新增")

    # 8) 查询菜单
    try:
        ans = input("\n是否查看数据？(y/N): ").strip().lower()
    except EOFError:
        ans = ""
    if ans == "y":
        interactive(conn)

    # 9) 汇总
    s = count_stats(conn)
    logger.info("=" * 60)
    logger.info("黑名单（成人站）：%d，白名单（非成人站）：%d，灰名单（待判断）：%d",
                s["black"], s["white"], s["gray"])
    logger.info("=" * 60)

    commit_results(run_time, new_count)
    conn.close()


if __name__ == "__main__":
    main()
