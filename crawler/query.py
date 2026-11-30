# -*- coding: utf-8 -*-
"""交互式数据查询：查看 / 人工筛查数据库里的成果。"""

from . import config


def interactive(conn):
    """进入交互式查询循环。"""
    while True:
        print("\n=== 数据查询 ===")
        print("1. 站点库（全部 / 视频 / 非视频）")
        print("2. 排除名单（非目标站点）")
        print("3. 死链名单")
        print("4. 统计概览")
        print("5. 人工筛查（成人但非视频的站点）")
        print("（直接回车退出）")
        try:
            choice = input("请选择: ").strip()
        except EOFError:
            break
        if choice == "":
            break
        elif choice == "1":
            _show_sites(conn)
        elif choice == "2":
            _show_blocklist(conn)
        elif choice == "3":
            _show_dead(conn)
        elif choice == "4":
            _show_stats(conn)
        elif choice == "5":
            _manual_review(conn)
        else:
            print("无效选择")
    print("已退出查询。")


def _show_sites(conn):
    mode = input("筛选 (a=全部 / v=视频 / n=非视频，默认 a): ").strip().lower()
    sql = "SELECT name, url, is_video, adult_score, video_score FROM sites"
    if mode == "v":
        sql += " WHERE is_video = 1"
    elif mode == "n":
        sql += " WHERE is_video = 0"
    sql += " ORDER BY id DESC LIMIT 200"
    rows = conn.execute(sql).fetchall()
    print(f"\n共 {len(rows)} 条（最多显示 200）")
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
    video = conn.execute("SELECT COUNT(*) FROM sites WHERE is_video=1").fetchone()[0]
    runs = conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
    blocks = conn.execute("SELECT COUNT(*) FROM blocklist").fetchone()[0]
    dead = conn.execute(
        "SELECT COUNT(*) FROM dead WHERE failures >= ?", (config.MAX_DEAD_FAILURES,)
    ).fetchone()[0]
    print(f"\n站点总数：{total}（其中视频站 {video}，非视频 {total - video}）")
    print(f"运行次数：{runs}")
    print(f"排除名单：{blocks} 个域名")
    print(f"死链名单：{dead} 个域名")


def _manual_review(conn):
    """人工筛查：把「成人但非视频」的站点逐个呈现，由人判断标记为视频或删除。"""
    rows = conn.execute(
        "SELECT id, name, url, adult_score, video_score FROM sites WHERE is_video=0 ORDER BY id"
    ).fetchall()
    if not rows:
        print("\n没有「成人但非视频」的站点。")
        return
    print(f"\n待人工筛查：{len(rows)} 个（成人但非视频）")
    for sid, name, url, a, v in rows:
        print(f"\n  {name} -> {url}  (成人分={a}, 视频分={v})")
        act = input("  [v]标记为视频站 / [d]删除 / [回车]跳过 / [q]退出: ").strip().lower()
        if act == "v":
            conn.execute("UPDATE sites SET is_video=1 WHERE id=?", (sid,))
            conn.commit()
            print("    已标记为视频站")
        elif act == "d":
            conn.execute("DELETE FROM sites WHERE id=?", (sid,))
            conn.commit()
            print("    已删除")
        elif act == "q":
            break
