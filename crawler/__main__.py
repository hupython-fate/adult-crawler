# -*- coding: utf-8 -*-
"""命令行入口：python -m crawler（无需任何输入）。"""

import time

from . import config
from .keywords import load_seed_keywords, extract_top_terms, evolve
from .seeder import generate_seeds
from .engine import run
from .storage import init_db, write_json, save_to_db


def main():
    print("=" * 60)
    print("链式成人网站发现爬虫（无输入版）")
    print("=" * 60)

    # 1) 载入种子关键词
    seed_keywords = load_seed_keywords()
    print(f"载入种子关键词 {len(seed_keywords)} 个\n")

    # 2) 搜索生成动态种子
    print("== 第 1 步：搜索生成种子网址 ==\n")
    seeds = generate_seeds(seed_keywords)
    time.sleep(config.REQUEST_DELAY)
    print(f"\n共生成 {len(seeds)} 个候选种子。\n")

    # 3) 链式爬取
    print("== 第 2 步：链式抓取与识别 ==\n")
    adult_sites, adult_scores, adult_titles, stats = run(seeds)

    # 4) 写 JSON + 入库
    json_file, run_time = write_json(adult_sites, adult_scores, stats)
    conn = init_db()
    run_id = save_to_db(conn, run_time, adult_sites, adult_scores, stats, json_file)
    conn.close()

    # 5) 关键词自进化：高频词回写
    top_terms = extract_top_terms(adult_titles, top_n=3)
    added = evolve(top_terms)
    if added:
        print(f"\n关键词自进化：新增高频词 {added}")
    else:
        print("\n关键词自进化：本轮无新增（高频词已在列表中）")

    # 6) 汇总
    print("\n" + "=" * 60)
    print(f"本次运行时间：{run_time}")
    print(f"抓取页面：{stats['pages_crawled']}，识别成人站：{stats['adult_count']}")
    print(f"JSON 已写入：{json_file}")
    print(f"数据库记录 run_id={run_id}（{config.DB_FILE}）")
    print("=" * 60)


if __name__ == "__main__":
    main()
