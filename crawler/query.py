# -*- coding: utf-8 -*-
"""交互式数据查询：查看候选 / 已确认站点，人工筛查候选。"""

from . import config


def interactive(conn):
    """进入交互式查询循环。"""
    while True:
        print("\n=== 数据查询 ===")
        print("1. 候选站点（待人工确认）")
        print("2. 已确认站点")
        print("3. 排除名单")
        print("4. 死链名单")
        print("5. 统计概览")
        print("6. 人工筛查（确认 / 删除候选）")
        print("（直接回车退出）")
        try:
            choice = input("请选择: ").strip()
        except EOFError:
            break
        if choice == "":
            break
        elif choice == "1":
            _show(conn, confirmed=0)
        elif choice == "2":
            _show(conn, confirmed=1)
        elif choice == "3":
            _show_blocklist(conn)
        elif choice == "4":
            _show_dead(conn)
        elif choice == "5":
            _show_stats(conn)
        elif choice == "6":
            _manual_review(conn)
        else:
            print("无效选择")
    print("已退出查询。")


def _show(conn, confirmed):
    label = "已确认" if confirmed else "候选（待确认）"
    rows = conn.execute(
        "SELECT name, url, is_video, adult_score, video_score FROM sites "
        "WHERE confirmed=? ORDER BY id DESC LIMIT 200",
        (confirmed,),
    ).fetchall()
    print(f"\n{label}站点（最多显示 200）")
    for name, url, is_video, a, v in rows:
        tag = "视频" if is_video else "非视频"
        print(f"  [{tag}] {name} -> {url}")


def _show_blocklist(conn):
    rows = conn.execute("SELECT domain FROM blocklist ORDER BY domain").fetchall()
    print(f"\n排除名单共 {len(rows)} 个域名")
    for (d,) in rows:
        print(f"  {d}")


def _show_dead(conn):
    rows = conn.execute(
        "SELECT domain, failures FROM dead WHERE failures >= ? ORDER BY failures DESC",
        (config.MAX_DEAD_FAILURES,),
    ).fetchall()
    print(f"\n死链名单共 {len(rows)} 个域名")
    for d, n in rows:
        print(f"  {d}  (连续失败 {n} 次)")


def _show_stats(conn):
    total = conn.execute("SELECT COUNT(*) FROM sites").fetchone()[0]
    confirmed = conn.execute("SELECT COUNT(*) FROM sites WHERE confirmed=1").fetchone()[0]
    runs = conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
    blocks = conn.execute("SELECT COUNT(*) FROM blocklist").fetchone()[0]
    dead = conn.execute(
        "SELECT COUNT(*) FROM dead WHERE failures >= ?", (config.MAX_DEAD_FAILURES,)
    ).fetchone()[0]
    print(f"\n站点总数：{total}（已确认 {confirmed}，待确认 {total - confirmed}）")
    print(f"运行次数：{runs}")
    print(f"排除名单：{blocks} 个域名")
    print(f"死链名单：{dead} 个域名")


def _manual_review(conn):
    """人工筛查：把候选站点逐个呈现，由人确认为「真正的站点」或删除。"""
    rows = conn.execute(
        "SELECT id, name, url, is_video, adult_score, video_score FROM sites "
        "WHERE confirmed=0 ORDER BY id"
    ).fetchall()
    if not rows:
        print("\n没有待确认的候选站点。")
        return
    print(f"\n待人工筛查：{len(rows)} 个候选")
    for sid, name, url, is_video, a, v in rows:
        tag = "视频" if is_video else "非视频"
        print(f"\n  [{tag}] {name} -> {url}  (成人分={a}, 视频分={v})")
        act = input("  [y]确认为站点 / [d]删除 / [回车]跳过 / [q]退出: ").strip().lower()
        if act == "y":
            conn.execute("UPDATE sites SET confirmed=1 WHERE id=?", (sid,))
            conn.commit()
            print("    已确认为站点")
        elif act == "d":
            conn.execute("DELETE FROM sites WHERE id=?", (sid,))
            conn.commit()
            print("    已删除")
        elif act == "q":
            break
