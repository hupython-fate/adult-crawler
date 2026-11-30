# -*- coding: utf-8 -*-
"""HTTP 抓取：异步下载网页 HTML（aiohttp，支持多端 UA 轮换、失败重试退避）。"""

import asyncio
import random
from collections import namedtuple

import aiohttp

from . import config

# fetch 的返回结果：
#   html          成功抓到的正文（失败 / 跳过时为 None）
#   network_error 是否「网络级失败」（超时 / 连接错误 / 5xx 重试后仍失败）
FetchResult = namedtuple("FetchResult", ["html", "network_error"])


def random_ua():
    """随机返回一个 User-Agent（PC / iPhone / Android），实现多端轮换。"""
    return random.choice(config.USER_AGENTS)


async def fetch(url, session):
    """异步抓取网页，返回 FetchResult(html, network_error)。

    - 成功且是网页：FetchResult(html, False)
    - 非网页（图片 / 视频等）或 4xx：FetchResult(None, False)
    - 网络级失败（超时 / 连接错误 / 5xx）重试耗尽：FetchResult(None, True)
    """
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    for attempt in range(config.MAX_RETRIES):
        try:
            async with session.get(
                url,
                headers={"User-Agent": random_ua()},
                timeout=timeout,
                allow_redirects=True,
            ) as resp:
                if resp.status >= 500:
                    pass  # 5xx 瞬时错误，走下方重试
                elif resp.status >= 400:
                    return FetchResult(None, False)  # 4xx 永久性，不重试
                else:
                    ctype = resp.headers.get("Content-Type", "")
                    if "text/html" not in ctype and "text/plain" not in ctype:
                        return FetchResult(None, False)
                    data = await resp.read()
                    charset = resp.charset or "utf-8"
                    try:
                        text = data.decode(charset, errors="replace")
                    except LookupError:
                        text = data.decode("utf-8", errors="replace")
                    return FetchResult(text, False)
        except (asyncio.TimeoutError, aiohttp.ClientConnectionError):
            pass  # 超时 / 连接错误，走下方重试
        except aiohttp.ClientError:
            return FetchResult(None, False)

        # 指数退避：1s, 2s, 4s ...（最后一次重试后不再等待）
        if attempt < config.MAX_RETRIES - 1:
            await asyncio.sleep(config.RETRY_BACKOFF * (2 ** attempt))
        else:
            return FetchResult(None, True)
    return FetchResult(None, True)
