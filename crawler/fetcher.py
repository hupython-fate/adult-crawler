# -*- coding: utf-8 -*-
"""HTTP 抓取：下载网页 HTML（支持共享 Session 以复用连接）。"""

import requests

from . import config


def fetch(url, session=None):
    """抓取网页，返回 HTML 文本；失败或非网页返回 None。

    session：可传入 requests.Session，复用连接池（多线程并发时更高效）。
    """
    try:
        if session is not None:
            resp = session.get(
                url, timeout=config.REQUEST_TIMEOUT, allow_redirects=True
            )
        else:
            resp = requests.get(
                url,
                headers={"User-Agent": config.USER_AGENT},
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
