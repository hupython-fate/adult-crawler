# -*- coding: utf-8 -*-
"""交互式查询与人工判断：黑名单（成人站）/ 白名单（非成人站）/ 灰名单（待判断）。"""

from . import config
from .storage import list_domains, count_stats, set_domain_status


def review_gray(conn):
    """人工判断灰名单：逐个标记为黑（成人站）或白（非成人站）。"""
    rows = list_domains(conn, "gray")
    if not rows:
        print("\n没有待判断的灰名单域名。")
        return
    print(f"\n待判断：{len(rows)} 个域名")
    for domain, name, url in rows:
        print(f"\n  {domain}")
        if name:
            print(f"    标题: {name}")
        if url:
            print(f"    示例: {url}")
        act = input("  [b]黑名单(成人站) / [w]白名单(非成人站) / [回车]跳过 / [q]退出: ").strip().lower()
        if act == "b":
            set_domain_status(conn, domain, "black")
            print("    已加入黑名单")
        elif act == "w":
            set_domain_status(conn, domain, "white")
            print("    已加入白名单")
        elif act == "q":
            break


def interactive(conn):
    """交互式查询循环。"""
    while True:
        print("\n=== 数据查询 ===")
        print("1. 黑名单（成人站）")
        print("2. 白名单（非成人站）")
        print("3. 灰名单（待判断）")
        print("4. 继续人工判断")
        print("5. 统计概览")
        print("（直接回车退出）")
        try:
            choice = input("请选择: ").strip()
        except EOFError:
            break
        if choice == "":
            break
        elif choice == "1":
            _show(conn, "black")
        elif choice == "2":
            _show(conn, "white")
        elif choice == "3":
            _show(conn, "gray")
        elif choice == "4":
            review_gray(conn)
        elif choice == "5":
            _show_stats(conn)
        else:
            print("无效选择")
    print("已退出查询。")


def _show(conn, status):
    label = {"black": "黑名单（成人站）", "white": "白名单（非成人站）", "gray": "灰名单（待判断）"}[status]
    rows = list_domains(conn, status)
    print(f"\n{label}共 {len(rows)} 个域名")
    for domain, name, url in rows:
        print(f"  {domain}")


def _show_stats(conn):
    s = count_stats(conn)
    print(f"\n黑名单（成人站）：{s['black']} 个")
    print(f"白名单（非成人站）：{s['white']} 个")
    print(f"灰名单（待判断）：{s['gray']} 个")
