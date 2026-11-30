# -*- coding: utf-8 -*-
"""
程序入口：python main.py

爬取全程无输入（自动运行）；爬完后可选择性进入交互式数据查询。

编排流程：
    步骤 0  配置日志 + 初始化数据库 + 载入排除名单 / 死链 / 断点
    步骤 1  历史成果 + 关键词搜索生成种子
    步骤 2  异步链式抓取 + 两层筛选
    步骤 3  结果写入数据库（去重）+ 带时间戳 JSON
    步骤 4  关键词 / 排除名单 / 死链自进化
    步骤 5  交互式数据查询（可选）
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
from crawler.storage import init_db, get_existing_urls, load_previous_urls, write_json, save_run, commit_results
from crawler.query import interactive

logger = logging.getLogger(__name__)


def main():
    setup_logging()
    logger.info("=" * 60)
    logger.info("链式成人网站发现爬虫")
    logger.info("=" * 60)

    # 步骤 0：初始化数据库（含迁移）+ 载入排除名单 / 死链
    conn = init_db()
    blocked = load_blocklist(conn)
    logger.info("载入排除名单 %d 个域名", len(blocked))

    strikes = load_dead(conn)
    dead = dead_domains(strikes)
    if dead:
        logger.info("载入死链名单 %d 个域名", len(dead))

    seed_hosts = set()

    # 检测断点：有则续爬（跳过搜索），无则全新开始
    checkpoint = load_checkpoint()
    if checkpoint:
        logger.info("检测到断点文件，将从上次中断处继续")
        adult_meta, adult_titles, stats, domain_stats, aborted = asyncio.run(
            run([], blocked=blocked, checkpoint=checkpoint))
    else:
        # 步骤 1：历史成果（去重 + 排除死链）作为种子
        prev_urls = load_previous_urls(conn)
        seed_hosts = {host_of(u) for u in prev_urls}
        logger.info("从历史结果载入种子网址 %d 个", len(prev_urls))

        seed_keywords = load_seed_keywords()
        logger.info("载入种子关键词 %d 个", len(seed_keywords))
        logger.info("== 第 1 步：搜索生成种子网址 ==")
        searched = generate_seeds(seed_keywords)
        time.sleep(config.REQUEST_DELAY)
        logger.info("搜索得到 %d 个候选种子", len(searched))

        seeds = list(searched) + [u for u in prev_urls if u not in searched]
        logger.info("合并后种子总数：%d（关键词优先）", len(seeds))

        # 步骤 2：异步链式抓取
        logger.info("== 第 2 步：链式抓取与识别 ==")
        adult_meta, adult_titles, stats, domain_stats, aborted = asyncio.run(
            run(seeds, blocked=blocked))

    # 步骤 3：落地（数据库去重 + 不重复的新候选名单 JSON）
    existing = get_existing_urls(conn)
    new_urls = {url for url in adult_meta if url not in existing}
    json_file, run_time = write_json(adult_meta, stats, new_urls, aborted=aborted)
    save_run(conn, run_time, adult_meta, stats, json_file)

    if aborted:
        logger.warning("本次运行因网络问题中断，已保存断点与部分成果，下次运行将自动续爬")
    else:
        # 步骤 4：自进化
        top_terms = extract_top_terms(adult_titles, top_n=3)
        added = evolve(top_terms)
        logger.info("关键词自进化：%s", "新增 " + str(added) if added else "本轮无新增")

        new_blocks = [d for d in select_new_blocks(domain_stats) if d not in blocked]
        if new_blocks:
            blocked |= set(new_blocks)
            save_blocklist(conn, blocked)
            logger.info("排除名单新增 %d 个非目标域名：%s", len(new_blocks), new_blocks)
        else:
            logger.info("排除名单本轮无新增")

        update_dead(strikes, seed_hosts, domain_stats)
        save_dead(conn, strikes)

        clear_checkpoint()

    commit_results(run_time, stats["adult_count"], stats["video_count"])

    logger.info("=" * 60)
    logger.info("本次运行时间：%s", run_time)
    logger.info("抓取页面：%d", stats["pages_crawled"])
    logger.info("成人候选：%d（本次新发现 %d 个，其中疑似视频站 %d）", stats["adult_count"], len(new_urls), stats["video_count"])
    logger.info("JSON 已写入：%s", json_file)
    logger.info("数据库：%s", config.DB_FILE)
    logger.info("=" * 60)

    # 步骤 5：交互式查询（可选）
    try:
        ans = input("\n是否进入数据查询？(y/N): ").strip().lower()
    except EOFError:
        ans = ""
    if ans == "y":
        interactive(conn)

    conn.close()


if __name__ == "__main__":
    main()
