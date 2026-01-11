#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _norm(s: Any) -> str:
    return s.strip() if isinstance(s, str) else ""


def _strip_html(text: str) -> str:
    if not text:
        return ""
    t = re.sub(r"<[^>]+>", " ", text)
    t = t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    t = t.replace("&quot;", '"').replace("&#39;", "'")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _is_url_like(text: str) -> bool:
    t = _norm(text)
    if not t:
        return True
    # 基本就是一个链接或“标题 + 链接”那种
    if re.fullmatch(r"https?://\S+", t):
        return True
    if "http://" in t or "https://" in t:
        # 去掉链接后剩余内容很少 -> 也算“伪摘要”
        rest = re.sub(r"https?://\S+", " ", t)
        rest = re.sub(r"\s+", " ", rest).strip()
        return len(rest) < 30
    return False


def _summary_low_quality(article: Dict[str, Any]) -> bool:
    """
    判断 summary 是否不足以支撑后续（需要抓正文）
    说明：
    - MIT Technology Review 的 summary 可能非常长（近似正文），这种就不需要抓正文
    - Hacker News 外链 story 的 summary(text) 常为空/很短，通常需要抓正文（但要放到关键词粗筛后）
    """
    s = _strip_html(_norm(article.get("summary")))
    if not s:
        return True
    if len(s) < 80:
        return True
    if _is_url_like(s):
        return True
    return False


class FulltextFetchAgent:
    """
    在关键词粗筛之后抓正文（全文）
    - 默认只对“确实需要正文”的文章抓（summary 为空/很短/伪摘要）
    - 对 Hacker News：若 API 返回 text（summary 非空且够长），就不抓；否则抓外链正文
    """

    def __init__(self, session: Optional[requests.Session] = None) -> None:
        self.logger = logging.getLogger("agent.FulltextFetchAgent")
        self.session = session or requests.Session()
        self._trafilatura_ok: Optional[bool] = None  # 懒加载探测 trafilatura 是否可用

    def _ensure_trafilatura(self) -> bool:
        if self._trafilatura_ok is not None:
            return self._trafilatura_ok

        try:
            import trafilatura  # noqa: F401
            self._trafilatura_ok = True
        except Exception as e:
            self._trafilatura_ok = False
            self.logger.warning(
                f"trafilatura 不可用，无法抓正文（需要安装依赖，例如 lxml_html_clean）。错误: {e}"
            )
        return self._trafilatura_ok

    def _extract_with_trafilatura(self, url: str) -> str:
        if not self._ensure_trafilatura():
            return ""

        try:
            import trafilatura

            resp = self.session.get(
                url,
                timeout=20,
                headers={
                    "User-Agent": "Mozilla/5.0 (AInews FulltextFetchAgent)",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                },
            )
            if resp.status_code != 200:
                return ""
            html = resp.text
            text = trafilatura.extract(
                html,
                include_comments=False,
                include_tables=False,
                favor_recall=True,
            )
            return (text or "").strip()
        except Exception as e:
            self.logger.debug(f"trafilatura 抓取失败 url={url}, err={e}")
            return ""

    def _should_fetch(self, article: Dict[str, Any]) -> bool:
        # 已有正文就不抓
        if _norm(article.get("content")):
            return False

        url = _norm(article.get("url"))
        if not url:
            return False

        source = _norm(article.get("source"))
        # HN：如果 API 的 text（我们存在 summary）足够，就不抓；否则抓外链
        if source.lower() == "hacker news":
            s = _strip_html(_norm(article.get("summary")))
            if s and len(s) >= 80:
                return False
            # 外链 story / text 为空：需要抓正文
            return True

        # 其他源：只有当 summary 不足时才抓正文（避免无意义抓取）
        return _summary_low_quality(article)

    def enrich_after_keyword_filter(self, articles: List[Dict[str, Any]]) -> Dict[str, int]:
        """
        对关键词粗筛通过的文章进行正文抓取（仅抓需要的）
        返回统计信息：attempted/success/failed/skipped
        """
        stats = {"attempted": 0, "success": 0, "failed": 0, "skipped": 0}

        for a in articles:
            if not self._should_fetch(a):
                stats["skipped"] += 1
                continue

            url = _norm(a.get("url"))
            stats["attempted"] += 1

            text = self._extract_with_trafilatura(url)
            if text:
                a["content"] = text
                a["content_fetched_at"] = utc_now_iso()
                a["content_method"] = "trafilatura"
                stats["success"] += 1
                self.logger.debug(f"抓正文成功 len={len(text)} url={url}")
            else:
                a["content"] = a.get("content", "") or ""
                a["content_fetched_at"] = utc_now_iso()
                a["content_method"] = "trafilatura_failed_or_unavailable"
                stats["failed"] += 1
                self.logger.debug(f"抓正文失败 url={url}")

        return stats
