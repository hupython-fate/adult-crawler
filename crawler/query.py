# -*- coding: utf-8 -*-
"""交互式查询 / 人工判断 / 名单管理：黑名单（成人站）/ 白名单（非成人站）/ 灰名单（待判断）。"""

from .storage import list_domains, count_stats, set_domain_status, list_downloads


def interactive(conn):
    """交互式主菜单。"""
    while True:
        print("\n=== 数据查询 ===")
        print("1. 查看黑名单（成人站）")
        print("2. 查看白名单（非成人站）")
        print("3. 查看灰名单（待判断）")
        print("4. 人工判断（灰名单 -> 黑/白）")
        print("5. 管理名单（黑/白改回灰）")
        print("6. 查看下载地址")
        print("7. 统计概览")
        print("0. 退出")
        try:
            choice = input("请选择: ").strip()
        except EOFError:
            choice = "0"
        if choice == "0":
            print("已退出。")
            return
        elif choice == "1":
            _show(conn, "black")
        elif choice == "2":
            _show(conn, "white")
        elif choice == "3":
            _show(conn, "gray")
        elif choice == "4":
            if review_gray(conn):
                print("已退出。")
                return
        elif choice == "5":
            manage(conn)
        elif choice == "6":
            _show_downloads(conn)
        elif choice == "7":
            _show_stats(conn)
        else:
            print("无效选择")


def review_gray(conn):
    """人工判断灰名单。返回 True 表示用户选择退出程序。"""
    rows = list_domains(conn, "gray")
    if not rows:
        print("\n没有待判断的灰名单域名。")
        return False
    print(f"\n待判断：{len(rows)} 个域名")
    for domain, name, url in rows:
        print(f"\n  {domain}")
        if name:
            print(f"    标题: {name}")
        if url:
            print(f"    示例: {url}")
        act = input("  [b]黑名单(成人站) / [w]白名单(非成人站) / [回车]跳过 / [q]退出程序: ").strip().lower()
        if act == "b":
            set_domain_status(conn, domain, "black")
            print("    已加入黑名单")
        elif act == "w":
            set_domain_status(conn, domain, "white")
            print("    已加入白名单")
        elif act == "q":
            return True
    return False


def manage(conn):
    """把黑白名单中的项改回灰名单（纠正误判）。"""
    rows = conn.execute(
        "SELECT domain, status FROM domains WHERE status IN ('black','white') ORDER BY status, domain"
    ).fetchall()
    if not rows:
        print("\n黑白名单为空。")
        return
    print("\n黑白名单（可改回灰）：")
    for i, (domain, status) in enumerate(rows, 1):
        tag = "黑" if status == "black" else "白"
        print(f"  {i}. [{tag}] {domain}")
    sel = input("输入序号改回灰名单（回车返回）: ").strip()
    if sel.isdigit():
        idx = int(sel) - 1
        if 0 <= idx < len(rows):
            domain = rows[idx][0]
            set_domain_status(conn, domain, "gray")
            print(f"已将 {domain} 改回灰名单")


def _show(conn, status):
    label = {"black": "黑名单（成人站）", "white": "白名单（非成人站）", "gray": "灰名单（待判断）"}[status]
    rows = list_domains(conn, status)
    print(f"\n{label}共 {len(rows)} 个域名")
    for domain, name, url in rows:
        print(f"  {domain}")
        if name:
            print(f"    标题: {name}")
        if url:
            print(f"    示例: {url}")


def _show_stats(conn):
    s = count_stats(conn)
    d = conn.execute("SELECT COUNT(*) FROM downloads").fetchone()[0]
    print(f"\n黑名单（成人站）：{s['black']} 个")
    print(f"白名单（非成人站）：{s['white']} 个")
    print(f"灰名单（待判断）：{s['gray']} 个")
    print(f"下载地址：{d} 条")


def _show_downloads(conn):
    rows = list_downloads(conn)
    print(f"\n下载地址共 {len(rows)} 条（最多显示 100）")
    for url, domain, found_at in rows[:100]:
        print(f"  {url}")
        print(f"    来源域名: {domain}")
