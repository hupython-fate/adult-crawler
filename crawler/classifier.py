# -*- coding: utf-8 -*-
"""识别核心：多信号关键词打分。"""

from urllib.parse import urlparse

from . import config


def classify(url, soup):
    """
    根据 URL、标题、meta、标题标签、正文密度给页面打分。
    返回 (是否成人站, 总分, 网站名, 命中原因列表)。
    """
    score = 0
    reasons = []

    def hit_one(text, signal):
        """text 命中任一检测词则累加对应权重（每个信号只加一次）。"""
        nonlocal score
        for kw in config.DETECT_KEYWORDS:
            if kw in text:
                score += config.SIGNAL_WEIGHTS[signal]
                reasons.append(f"{signal}:{kw}")
                return

    # 1) URL / 域名
    hit_one(url.lower(), "url")

    # 2) <title>
    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    hit_one(title.lower(), "title")

    # 3) meta 标签内容
    meta_text = " ".join(
        m.get("content", "") for m in soup.find_all("meta")
    ).lower()
    hit_one(meta_text, "meta")

    # 4) h1/h2 标题
    heading_text = " ".join(
        h.get_text() for h in soup.find_all(["h1", "h2"])
    ).lower()
    hit_one(heading_text, "heading")

    # 5) 正文关键词密度
    body_text = soup.get_text(" ", strip=True).lower()
    body_hits = sum(body_text.count(kw) for kw in config.DETECT_KEYWORDS)
    if body_hits >= 5:
        score += config.SIGNAL_WEIGHTS["body"]
        reasons.append(f"body:{body_hits}")

    is_adult = score >= config.THRESHOLD
    name = title or urlparse(url).netloc
    return is_adult, score, name, reasons
