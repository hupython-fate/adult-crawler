# -*- coding: utf-8 -*-
"""HTTP 抓取：异步下载网页 HTML（aiohttp，多端 UA 轮换、失败重试、错误详情）。"""

import asyncio
import random
from collections import namedtuple

import aiohttp

from . import config

# html          成功抓到的正文（失败/跳过时为 None）
# network_error 是否网络级失败（超时/连接错误/5xx 重试耗尽）
# error         错误描述（供日志具体化，如 HTTP 404 / 超时 / 连接错误）
FetchResult = namedtuple("FetchResult", ["html", "network_error", "error"])


def random_ua():
    """随机返回一个 User-Agent（PC / iPhone / Android），实现多端轮换。"""
    return random.choice(config.USER_AGENTS)


async def fetch(url, session):
    """异步抓取网页，返回 FetchResult(html, network_error, error)。"""
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    last_err = "未知错误"
    for attempt in range(config.MAX_RETRIES):
        try:
            async with session.get(
                url,
                headers={"User-Agent": random_ua()},
                timeout=timeout,
                allow_redirects=True,
            ) as resp:
                if resp.status >= 500:
                    last_err = f"HTTP {resp.status}"   # 5xx 瞬时，重试
                elif resp.status >= 400:
                    return FetchResult(None, False, f"HTTP {resp.status}")  # 4xx 永久
                else:
                    ctype = resp.headers.get("Content-Type", "")
                    if "text/html" not in ctype and "text/plain" not in ctype:
                        return FetchResult(None, False, f"非网页({ctype})")
                    data = await resp.read()
                    charset = resp.charset or "utf-8"
                    try:
                        text = data.decode(charset, errors="replace")
                    except LookupError:
                        text = data.decode("utf-8", errors="replace")
                    return FetchResult(text, False, "")
        except asyncio.TimeoutError:
            last_err = "超时"
        except aiohttp.ClientConnectionError as e:
            last_err = f"连接错误({e.__class__.__name__})"
        except aiohttp.ClientError as e:
            return FetchResult(None, False, f"请求错误({e.__class__.__name__})")

        if attempt < config.MAX_RETRIES - 1:
            await asyncio.sleep(config.RETRY_BACKOFF * (2 ** attempt))

    return FetchResult(None, True, last_err)
