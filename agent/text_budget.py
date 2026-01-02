#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Any, Optional
import re


def _strip_html(text: str) -> str:
    """轻量清理 HTML（适用于 HN text / RSS summary 中夹 HTML 的情况）"""
    if not isinstance(text, str) or not text:
        return ""
    t = re.sub(r"<[^>]+>", " ", text)
    t = t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    t = t.replace("&quot;", '"').replace("&#39;", "'")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _norm(text: Optional[str]) -> str:
    if not isinstance(text, str):
        return ""
    return text.strip()


def _slice_head_tail(text: str, head: int, tail: int) -> str:
    """
    返回 头+尾（中间用分隔提示），避免重叠。
    注意：会额外插入 "\n...\n"，所以长度可能略大于 head+tail。
    """
    t = _norm(text)
    if not t:
        return ""

    if head < 0 or tail < 0:
        return t

    if len(t) <= head + tail:
        return t

    h = t[:head]
    r = t[-tail:] if tail > 0 else ""
    return f"{h}\n...\n{r}" if r else h


def _is_low_quality_summary(summary: str, title: str = "", url: str = "") -> bool:
    """
    判断 summary 是否像“伪摘要/低质量摘要”：
    - 很短（默认 < 80）
    - 基本等于 title
    - 主要由 URL 构成（包含 URL 且除 URL 外几乎没信息）
    """
    s = _norm(summary)
    if not s:
        return True

    # 太短：对筛选/摘要信息量不够（尤其是“标题+链接”那种）
    if len(s) < 80:
        # 但如果它确实是 HN Ask/Show 的一小段正文，也可能有用；
        # 这里保守认为“短 summary 在 content 存在时优先 content”
        return True

    t = _norm(title)

    # 等于标题/几乎等于标题
    if t and (s == t or (s.startswith(t) and len(s) <= len(t) + 10)):
        return True

    # 主要由 URL 构成：包含 URL 且除 URL 外的信息很少
    u = _norm(url)
    if u and (u in s):
        # 把 url 去掉后，剩下字符太少 -> 认为是伪摘要
        rest = s.replace(u, "").strip()
        if len(rest) < 30:
            return True

    return False


@dataclass
class BudgetResult:
    used_text: str
    used_field: str      # "summary" / "content" / "empty"
    stage: str           # "filter" / "summary"
    strategy: str        # 详细策略，方便日志/统计


def _choose_base_text(article: Dict[str, Any]) -> tuple[str, str, str]:
    """
    选择基础文本来源（summary vs content）
    返回 (text, used_field, choose_reason)
    """
    title = _norm(article.get("title"))
    url = _norm(article.get("url"))
    source = _norm(article.get("source"))

    raw_summary = _norm(article.get("summary"))
    raw_content = _norm(article.get("content"))

    clean_summary = _strip_html(raw_summary) if raw_summary else ""
    content = raw_content

    # 1) summary 和 content 都空
    if not clean_summary and not content:
        return "", "empty", "no_summary_no_content"

    # 2) summary 为空，有 content（典型 Hugging Face 抓正文）
    if not clean_summary and content:
        return content, "content", "summary_empty_use_content"

    # 3) summary 有内容，content 为空（典型 RSS 仅有摘要；MIT 可能是“全文摘要”）
    if clean_summary and not content:
        return clean_summary, "summary", "content_empty_use_summary"

    # 4) summary 与 content 都有：需要判定 summary 是否低质量
    #    - 若 summary 低质量（短/伪摘要） -> 用 content
    #    - 否则 -> 用 summary（因为 summary 往往更干净、更聚焦）
    if _is_low_quality_summary(clean_summary, title=title, url=url):
        return content, "content", f"summary_low_quality_use_content(source={source or 'unknown'})"

    return clean_summary, "summary", f"summary_good_use_summary(source={source or 'unknown'})"


def build_filter_input(article: Dict[str, Any]) -> BudgetResult:
    """
    筛选阶段输入构造（新规则）
    - 先选 base_text（summary vs content）
    - 再按：>1200 -> 头900+尾300 裁剪
    """
    base_text, used_field, reason = _choose_base_text(article)
    if not base_text:
        return BudgetResult("", "empty", "filter", "filter_empty")

    if len(base_text) <= 1200:
        return BudgetResult(
            used_text=base_text,
            used_field=used_field,
            stage="filter",
            strategy=f"filter_full_le_1200|{reason}",
        )

    return BudgetResult(
        used_text=_slice_head_tail(base_text, head=900, tail=300),
        used_field=used_field,
        stage="filter",
        strategy=f"filter_head900_tail300_gt_1200|{reason}",
    )


def build_summary_input(article: Dict[str, Any]) -> BudgetResult:
    """
    摘要阶段输入构造（新规则）
    - 先选 base_text（summary vs content）
    - 再按：>3000 -> 头2000+尾1000 裁剪
    """
    base_text, used_field, reason = _choose_base_text(article)
    if not base_text:
        return BudgetResult("", "empty", "summary", "summary_empty")

    if len(base_text) <= 3000:
        return BudgetResult(
            used_text=base_text,
            used_field=used_field,
            stage="summary",
            strategy=f"summary_full_le_3000|{reason}",
        )

    return BudgetResult(
        used_text=_slice_head_tail(base_text, head=2000, tail=1000),
        used_field=used_field,
        stage="summary",
        strategy=f"summary_head2000_tail1000_gt_3000|{reason}",
    )
