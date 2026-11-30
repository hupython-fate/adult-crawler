# -*- coding: utf-8 -*-
"""动态渲染：用 Playwright 无头浏览器渲染 JS 后再取 HTML，捕获广告/动态链接。

依赖：pip install playwright && playwright install chromium
"""

import asyncio
import logging

from .fetcher import FetchResult

logger = logging.getLogger(__name__)


async def launch_browser():
    """启动无头浏览器。"""
    from playwright.async_api import async_playwright
    p = await async_playwright().start()
    browser = await p.chromium.launch(headless=True)
    return p, browser


async def close_browser(p, browser):
    await browser.close()
    await p.stop()


async def render_fetch(browser, url, timeout=15000, settle_ms=2500):
    """用无头浏览器渲染页面，返回 FetchResult(html, network_error, error)。"""
    page = await browser.new_page()
    try:
        await page.goto(url, timeout=timeout, wait_until="domcontentloaded")
        await page.wait_for_timeout(settle_ms)  # 等 JS / 广告渲染
        html = await page.content()
        return FetchResult(html, False, "")
    except Exception as e:
        return FetchResult(None, True, f"渲染失败({e.__class__.__name__})")
    finally:
        try:
            await page.close()
        except Exception:
            pass
