# -*- coding: utf-8 -*-
"""识别核心：成人信号（第一层成果筛选）+ 视频信号（第二层筛选/打标签）。

两层逻辑：
    第一层：成人信号达标 -> 判定为「成人内容」，记录为成果；
    第二层：视频信号达标 -> 在成果之上打「视频站」标签，供二次筛选，
            但不影响其是否被记录（成人但非视频，如导航站/图集，也会被记录）。
"""

from collections import namedtuple
from urllib.parse import urlparse

from . import config

# 分类结果：是否成人内容 / 是否视频站 / 成人分 / 视频分 / 网站名 / 命中原因
Classification = namedtuple(
    "Classification",
    "is_adult is_video adult_score video_score name reasons",
)


def _title(soup):
    if soup.title and soup.title.string:
        return soup.title.string.strip()
    return ""


def _adult_score(url, soup):
    """成人内容信号打分。"""
    score = 0
    reasons = []

    def hit_one(text, signal):
        nonlocal score
        for kw in config.DETECT_KEYWORDS:
            if kw in text:
                score += config.SIGNAL_WEIGHTS[signal]
                reasons.append(f"adult.{signal}:{kw}")
                return

    hit_one(url.lower(), "url")
    title = _title(soup)
    hit_one(title.lower(), "title")
    meta_text = " ".join(
        m.get("content", "") for m in soup.find_all("meta")
    ).lower()
    hit_one(meta_text, "meta")
    heading_text = " ".join(
        h.get_text() for h in soup.find_all(["h1", "h2"])
    ).lower()
    hit_one(heading_text, "heading")

    body_text = soup.get_text(" ", strip=True).lower()
    body_hits = sum(body_text.count(kw) for kw in config.DETECT_KEYWORDS)
    if body_hits >= 5:
        score += config.SIGNAL_WEIGHTS["body"]
        reasons.append(f"adult.body:{body_hits}")

    return score, reasons


def _video_score(url, soup):
    """视频站信号打分（用于二次筛选打标签）。"""
    score = 0
    reasons = []

    def hit_one(text, signal):
        nonlocal score
        for kw in config.VIDEO_CONTENT_KEYWORDS:
            if kw in text:
                score += config.SIGNAL_WEIGHTS[signal]
                reasons.append(f"video.{signal}:{kw}")
                return

    # 1) URL 路径含视频段
    path = urlparse(url).path.lower()
    for seg in config.VIDEO_URL_SEGMENTS:
        if seg in path:
            score += config.SIGNAL_WEIGHTS["url"]
            reasons.append(f"video.url:{seg}")
            break

    # 2) <video> 标签
    if soup.find("video") is not None:
        score += 3
        reasons.append("video.tag:video")

    # 3) <video>/<source> 播放源指向 m3u8 / mp4
    for tag in soup.find_all(["video", "source"]):
        src = (tag.get("src") or "") + (tag.get("data-src") or "")
        if "m3u8" in src.lower() or ".mp4" in src.lower():
            score += 3
            reasons.append("video.src:m3u8/mp4")
            break

    # 4) 标题 / meta / 标题标签 / 正文密度
    title = _title(soup)
    hit_one(title.lower(), "title")
    meta_text = " ".join(
        m.get("content", "") for m in soup.find_all("meta")
    ).lower()
    hit_one(meta_text, "meta")
    heading_text = " ".join(
        h.get_text() for h in soup.find_all(["h1", "h2"])
    ).lower()
    hit_one(heading_text, "heading")

    body_text = soup.get_text(" ", strip=True).lower()
    body_hits = sum(body_text.count(kw) for kw in config.VIDEO_CONTENT_KEYWORDS)
    if body_hits >= 5:
        score += config.SIGNAL_WEIGHTS["body"]
        reasons.append(f"video.body:{body_hits}")

    return score, reasons


def classify(url, soup):
    """两层判定：
    - is_adult：成人内容达标（第一层，决定是否记录为成果）；
    - is_video：视频站达标（第二层，只是给成果打标签，不剔除成果）。
    """
    a_score, a_reasons = _adult_score(url, soup)
    v_score, v_reasons = _video_score(url, soup)

    is_adult = a_score >= config.ADULT_THRESHOLD
    is_video = v_score >= config.VIDEO_THRESHOLD
    name = _title(soup) or urlparse(url).netloc

    return Classification(
        is_adult, is_video, a_score, v_score, name, a_reasons + v_reasons,
    )
