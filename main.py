# -*- coding: utf-8 -*-
"""
程序入口：python main.py（无任何输入）

本文件只负责「编排」——把下面的步骤按顺序串起来，每个步骤的具体实现
都在 crawler/ 包里（各模块各司其职）。

    步骤 0  配置日志 + 载入排除名单（非目标站点域名，只增不减）       -> crawler/logger.py, blocklist.py
    步骤 1  初始化数据库，读取「上次发现的网址」作为种子              -> crawler/storage.py
    步骤 2  用「关键词」搜索，生成新的候选种子                       -> crawler/seeder.py
    步骤 3  链式抓取 + 两层筛选（成人成果 + 视频标签）               -> crawler/engine.py
    步骤 4  结果写入带时间戳的 JSON + SQLite 数据库                  -> crawler/storage.py
    步骤 5  关键词自进化（高频词回写 keywords.json）                 -> crawler/keywords.py
    步骤 6  排除名单自进化（新增明显非成人的高频域名）                -> crawler/blocklist.py
    步骤 7  成果物自动提交到 git                                    -> crawler/storage.py

建议学习顺序：main.py（本文件，看整体流程）-> engine.py（爬取主循环）
           -> classifier.py（两层识别）-> extractor.py（防循环）-> blocklist.py -> 其余。
"""

import logging
import time

from crawler import config
from crawler.logger import setup_logging
from crawler.keywords import load_seed_keywords, extract_top_terms, evolve
from crawler.seeder import generate_seeds
from crawler.engine import run
from crawler.blocklist import load_blocklist, save_blocklist, select_new_blocks
from crawler.storage import (
    init_db, load_previous_urls, write_json, save_to_db, commit_results,
)

logger = logging.getLogger(__name__)


def main():
    setup_logging()
    logger.info("=" * 60)
    logger.info("链式成人网站发现爬虫（无输入版）")
    logger.info("=" * 60)

    # ---------------------------------------------------------------
    # 步骤 0：载入排除名单（明显非成人的站点域名，只增不减）。
    # ---------------------------------------------------------------
    blocked = load_blocklist()
    logger.info("载入排除名单 %d 个域名", len(blocked))

    # ---------------------------------------------------------------
    # 步骤 1：初始化数据库，并把「历史已发现的网址」读出来当种子。
    # ---------------------------------------------------------------
    conn = init_db()
    prev_urls = load_previous_urls(conn)
    logger.info("从历史结果载入种子网址 %d 个", len(prev_urls))

    # ---------------------------------------------------------------
    # 步骤 2：用关键词搜索，生成「新的候选种子」。
    # ---------------------------------------------------------------
    seed_keywords = load_seed_keywords()
    logger.info("载入种子关键词 %d 个", len(seed_keywords))
    logger.info("== 第 1 步：搜索生成种子网址 ==")
    searched = generate_seeds(seed_keywords)
    time.sleep(config.REQUEST_DELAY)
    logger.info("搜索得到 %d 个候选种子", len(searched))

    # 种子优先级：关键词种子在前，历史成果在后（保证新发现不被旧种子挤掉）
    seeds = list(searched) + [u for u in prev_urls if u not in searched]
    logger.info("合并后种子总数：%d（关键词优先）", len(seeds))

    # ---------------------------------------------------------------
    # 步骤 3：链式抓取。第一层筛「成人内容」为成果，第二层打「视频站」标签。
    # ---------------------------------------------------------------
    logger.info("== 第 2 步：链式抓取与识别 ==")
    adult_sites, adult_meta, adult_titles, stats, domain_stats = run(seeds, blocked=blocked)

    # ---------------------------------------------------------------
    # 步骤 4：落地。写 JSON（带时间戳）+ 存 SQLite。
    # ---------------------------------------------------------------
    json_file, run_time = write_json(adult_sites, adult_meta, stats)
    run_id = save_to_db(conn, run_time, adult_sites, adult_meta, stats, json_file)
    conn.close()

    # ---------------------------------------------------------------
    # 步骤 5：关键词自进化。对成果标题分词，高频词 top3 回写。
    # ---------------------------------------------------------------
    top_terms = extract_top_terms(adult_titles, top_n=3)
    added = evolve(top_terms)
    if added:
        logger.info("关键词自进化：新增 %s", added)
    else:
        logger.info("关键词自进化：本轮无新增")

    # ---------------------------------------------------------------
    # 步骤 6：排除名单自进化。新增「多次出现且明显非成人」的域名。
    # ---------------------------------------------------------------
    new_blocks = [d for d in select_new_blocks(domain_stats) if d not in blocked]
    if new_blocks:
        blocked |= set(new_blocks)
        save_blocklist(blocked)
        logger.info("排除名单新增 %d 个非目标域名：%s", len(new_blocks), new_blocks)
    else:
        logger.info("排除名单本轮无新增")

    # ---------------------------------------------------------------
    # 步骤 7：把成果物提交到 git（可在 config.py 关掉 AUTO_COMMIT）。
    # ---------------------------------------------------------------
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
