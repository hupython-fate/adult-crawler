# -*- coding: utf-8 -*-
"""HTTP 抓取：下载网页 HTML（支持共享 Session、多端 UA 轮换、失败重试退避）。"""

import random
import time
from collections import namedtuple

import requests

from . import config

# fetch 的返回结果：
#   html          成功抓到的正文（失败 / 跳过时为 None）
#   network_error 是否「网络级失败」（超时 / 连接错误 / 5xx 重试后仍失败）
# 用 network_error 把「网络问题」和「页面不存在 / 非网页」区分开，
# 供上层看门狗判断是否断网。
FetchResult = namedtuple("FetchResult", ["html", "network_error"])


def random_ua():
    """随机返回一个 User-Agent（PC / iPhone / Android），实现多端轮换。"""
    return random.choice(config.USER_AGENTS)


def _get(url, session):
    if session is not None:
        return session.get(
            url,
            headers={"User-Agent": random_ua()},
            timeout=config.REQUEST_TIMEOUT,
            allow_redirects=True,
        )
    return requests.get(
        url,
        headers={"User-Agent": random_ua()},
        timeout=config.REQUEST_TIMEOUT,
        allow_redirects=True,
    )


def fetch(url, session=None):
    """抓取网页，返回 FetchResult(html, network_error)。

    - 成功且是网页：FetchResult(html, False)
    - 非网页（图片 / 视频等）或 4xx 等永久性错误：FetchResult(None, False)
    - 网络级失败（超时 / 连接错误 / 5xx）重试耗尽：FetchResult(None, True)
    """
    last_exc = None
    for attempt in range(config.MAX_RETRIES):
        try:
            resp = _get(url, session)
            resp.raise_for_status()
            ctype = resp.headers.get("Content-Type", "")
            if "text/html" not in ctype and "text/plain" not in ctype:
                return FetchResult(None, False)
            resp.encoding = resp.apparent_encoding
            return FetchResult(resp.text, False)
        except requests.HTTPError as e:
            status = e.response.status_code if e.response is not None else None
            if status is not None and 500 <= status < 600:
                last_exc = e          # 5xx 属瞬时错误，可重试
            else:
                return FetchResult(None, False)   # 4xx 永久性，不重试
        except (requests.Timeout, requests.ConnectionError) as e:
            last_exc = e              # 超时 / 连接错误，可重试
        except requests.RequestException:
            return FetchResult(None, False)       # 其它请求错误，不重试

        # 指数退避：1s, 2s, 4s ...（最后一次重试后不再等待）
        if attempt < config.MAX_RETRIES - 1:
            time.sleep(config.RETRY_BACKOFF * (2 ** attempt))

    return FetchResult(None, True)
