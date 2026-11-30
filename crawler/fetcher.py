# -*- coding: utf-8 -*-
"""HTTP 抓取：下载网页 HTML。"""

import requests

from . import config


def fetch(url):
    """抓取网页，返回 HTML 文本；失败或非网页返回 None。"""
    try:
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
