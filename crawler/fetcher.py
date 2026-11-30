# -*- coding: utf-8 -*-
"""HTTP 抓取：下载网页 HTML（支持共享 Session、多端 UA 轮换）。"""

import random

import requests

from . import config


def random_ua():
    """随机返回一个 User-Agent（PC / iPhone / Android），实现多端轮换。"""
    return random.choice(config.USER_AGENTS)


def fetch(url, session=None):
    """抓取网页，返回 HTML 文本；失败或非网页返回 None。

    session：可传入 requests.Session，复用连接池（多线程并发时更高效）。
    """
    try:
        if session is not None:
            resp = session.get(
                url,
                headers={"User-Agent": random_ua()},
                timeout=config.REQUEST_TIMEOUT,
                allow_redirects=True,
            )
        else:
            resp = requests.get(
                url,
                headers={"User-Agent": random_ua()},
                timeout=config.REQUEST_TIMEOUT,
                allow_redirects=True,
            )
        resp.raise_for_status()
        ctype = resp.headers.get("Content-Type", "")
        if "text/html" not in ctype and "text/plain" not in ctype:
            return None
        resp.encoding = resp.apparent_encoding
        return resp.text
    except requests.RequestException:
        return None
