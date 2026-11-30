# -*- coding: utf-8 -*-
"""
程序入口：python main.py（无任何输入）

本文件只负责「编排」——把下面的步骤按顺序串起来，每个步骤的具体实现
都在 crawler/ 包里（各模块各司其职）。

    步骤 0  配置日志 + 载入排除名单 / 死链名单 / 断点               -> crawler/logger.py, blocklist.py, dead.py, checkpoint.py
    步骤 1  初始化数据库，读取「上次发现的网址」作为种子（去重）    -> crawler/storage.py
    步骤 2  用「关键词」搜索，生成新的候选种子                      -> crawler/seeder.py
    步骤 3  链式抓取 + 两层筛选（成人成果 + 视频标签）              -> crawler/engine.py
    步骤 4  结果写入带时间戳的 JSON + SQLite 数据库                 -> crawler/storage.py
    步骤 5  关键词自进化（高频词回写 keywords.json）                -> crawler/keywords.py
    步骤 6  排除名单自进化 + 死链名单更新                           -> crawler/blocklist.py, dead.py
    步骤 7  成果物自动提交到 git                                    -> crawler/storage.py

建议学习顺序：main.py（本文件，看整体流程）-> engine.py（爬取主循环）
           -> classifier.py（两层识别）-> extractor.py（防循环）-> 其余。
"""

import asyncio
import logging
import time

from crawler import config
from crawler.logger import setup_logging
from crawler.keywords import load_seed_keywords, extract_top_terms, evolve
from crawler.seeder import generate_seeds
from crawler.engine import run
from crawler.extractor import host_of
from crawler.blocklist import load_blocklist, save_blocklist, select_new_blocks
from crawler.dead import load_dead, save_dead, dead_domains, update_dead
from crawler.checkpoint import load_checkpoint, clear_checkpoint
from crawler.storage import (
    init_db, load_previous_urls, write_json, save_to_db, commit_results,
)

logger = logging.getLogger(__name__)


def main():
    setup_logging()
    logger.info("=" * 60)
    logger.info("链式成人网站发现爬虫（无输入版）")
    logger.info("=" * 60)

    # 步骤 0：载入排除名单 + 死链名单
    blocked = load_blocklist()
    logger.info("载入排除名单 %d 个域名", len(blocked))

    strikes = load_dead()
    dead = dead_domains(strikes)
    if dead:
        logger.info("载入死链名单 %d 个域名", len(dead))

    conn = init_db()
    seed_hosts = set()

    # 检测断点：有则续爬（跳过搜索），无则全新开始
    checkpoint = load_checkpoint()
    if checkpoint:
        logger.info("检测到断点文件，将从上次中断处继续")
        adult_sites, adult_meta, adult_titles, stats, domain_stats, aborted = asyncio.run(
            run([], blocked=blocked, checkpoint=checkpoint))
    else:
        # 步骤 1：历史成果作为种子（域名去重 + 排除死链）
        prev_urls = [u for u in load_previous_urls(conn) if host_of(u) not in dead]
        seed_hosts = {host_of(u) for u in prev_urls}
        logger.info("从历史结果载入种子网址 %d 个（已排除死链 %d 个）", len(prev_urls), len(dead))

        # 步骤 2：关键词搜索生成新种子
        seed_keywords = load_seed_keywords()
        logger.info("载入种子关键词 %d 个", len(seed_keywords))
        logger.info("== 第 1 步：搜索生成种子网址 ==")
        searched = generate_seeds(seed_keywords)
        time.sleep(config.REQUEST_DELAY)
        logger.info("搜索得到 %d 个候选种子", len(searched))

        # 种子优先级：关键词种子在前，历史成果在后
        seeds = list(searched) + [u for u in prev_urls if u not in searched]
        logger.info("合并后种子总数：%d（关键词优先）", len(seeds))

        # 步骤 3：链式抓取
        logger.info("== 第 2 步：链式抓取与识别 ==")
        adult_sites, adult_meta, adult_titles, stats, domain_stats, aborted = asyncio.run(
            run(seeds, blocked=blocked))

    # 步骤 4：落地（无论是否中断，都先把已有成果写出来，避免丢失）
    json_file, run_time = write_json(adult_sites, adult_meta, stats, aborted=aborted)
    run_id = save_to_db(conn, run_time, adult_sites, adult_meta, stats, json_file)
    conn.close()

    if aborted:
        logger.warning("本次运行因网络问题中断，已保存断点与部分成果，下次运行将自动续爬")
        commit_results(run_time, stats["adult_count"], stats["video_count"])
        logger.info("=" * 60)
        logger.info("中断运行：抓取页面 %d，成人内容 %d，其中视频站 %d",
                    stats["pages_crawled"], stats["adult_count"], stats["video_count"])
        logger.info("JSON 已写入：%s", json_file)
        logger.info("=" * 60)
        return

    # 步骤 5：关键词自进化
    top_terms = extract_top_terms(adult_titles, top_n=3)
    added = evolve(top_terms)
    if added:
        logger.info("关键词自进化：新增 %s", added)
    else:
        logger.info("关键词自进化：本轮无新增")

    # 步骤 6：排除名单自进化 + 死链名单更新
    new_blocks = [d for d in select_new_blocks(domain_stats) if d not in blocked]
    if new_blocks:
        blocked |= set(new_blocks)
        save_blocklist(blocked)
        logger.info("排除名单新增 %d 个非目标域名：%s", len(new_blocks), new_blocks)
    else:
        logger.info("排除名单本轮无新增")

    update_dead(strikes, seed_hosts, domain_stats)
    save_dead(strikes)

    # 正常完成：清理断点
    clear_checkpoint()

    # 步骤 7：提交到 git
    commit_results(run_time, stats["adult_count"], stats["video_count"])

    # 汇总
    logger.info("=" * 60)
    logger.info("本次运行时间：%s", run_time)
    logger.info("抓取页面：%d", stats["pages_crawled"])
    logger.info("成人内容（成果）：%d，其中视频站：%d", stats["adult_count"], stats["video_count"])
    logger.info("JSON 已写入：%s", json_file)
    logger.info("数据库记录 run_id=%d（%s）", run_id, config.DB_FILE)
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
