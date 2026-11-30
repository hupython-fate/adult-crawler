# -*- coding: utf-8 -*-
"""命令行入口：python -m crawler（无需任何输入）。"""

import time

from . import config
from .keywords import load_seed_keywords, extract_top_terms, evolve
from .seeder import generate_seeds
from .engine import run
from .storage import (
    init_db, load_previous_urls, write_json, save_to_db, commit_results,
)


def main():
    print("=" * 60)
    print("链式成人视频网站发现爬虫（无输入版）")
    print("=" * 60)

    # 1) 初始化数据库，读取历史发现的网址作为种子（种子自进化：URL 通道）
    conn = init_db()
    prev_urls = load_previous_urls(conn)
    print(f"从历史结果载入种子网址 {len(prev_urls)} 个\n")

    # 2) 载入种子关键词并搜索生成新种子（种子自进化：词通道）
    seed_keywords = load_seed_keywords()
    print(f"载入种子关键词 {len(seed_keywords)} 个")
    print("== 第 1 步：搜索生成种子网址 ==\n")
    searched = generate_seeds(seed_keywords)
    time.sleep(config.REQUEST_DELAY)
    print(f"搜索得到 {len(searched)} 个候选种子。\n")

    seeds = set(prev_urls) | searched
    print(f"合并后种子总数：{len(seeds)}\n")

    # 3) 链式爬取（含视频站过滤）
    print("== 第 2 步：链式抓取与识别 ==\n")
    target_sites, target_scores, target_titles, stats = run(seeds)

    # 4) 写 JSON + 入库
    json_file, run_time = write_json(target_sites, target_scores, stats)
    run_id = save_to_db(conn, run_time, target_sites, target_scores, stats, json_file)
    conn.close()

    # 5) 关键词自进化：高频词回写
    top_terms = extract_top_terms(target_titles, top_n=3)
    added = evolve(top_terms)
    if added:
        print(f"\n关键词自进化：新增高频词 {added}")
    else:
        print("\n关键词自进化：本轮无新增（高频词已在列表中）")

    # 6) 成果物提交到 git
    commit_results(run_time, stats["adult_count"])

    # 7) 汇总
    print("\n" + "=" * 60)
    print(f"本次运行时间：{run_time}")
    print(f"抓取页面：{stats['pages_crawled']}，识别成人视频站：{stats['adult_count']}")
    print(f"JSON 已写入：{json_file}")
    print(f"数据库记录 run_id={run_id}（{config.DB_FILE}）")
    print("=" * 60)


if __name__ == "__main__":
    main()
