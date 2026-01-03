#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内容筛选Agent

负责对采集到的文章做与AI相关性的判断，只保留AI相关内容。

两段式筛选策略：
1) 关键词粗筛（本文件）：高吞吐、低成本，目标偏召回。
2) LLM 精筛（AIRelevanceAgent）：高准确，成本可控。

本 Agent 负责第 1 段：
- 强信号关键词：命中任意一个即可通过
- 弱信号关键词：命中达到阈值才通过
- 负面关键词：当仅命中弱信号且命中负面词时否决
"""

from typing import Dict, Any, Optional, Tuple, List
import re

from .base_agent import BaseAgent
import config


class FilteringAgent(BaseAgent):
    """内容筛选Agent，只保留与AI相关的内容"""

    def __init__(self):
        super().__init__(
            name="FilteringAgent",
            description="内容筛选Agent，负责判断文章是否与AI相关"
        )

    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行筛选逻辑"""
        title = (input_data.get("title") or "").strip()
        summary = (input_data.get("summary") or "").strip()

        is_ai, reason = self._is_ai_related(title, summary)
        return {
            "is_relevant": is_ai,
            "method": "filtering_agent_keywords_strong_weak",
            "reason": reason or "not AI related",
        }

    def _is_ai_related(self, title: str, summary: str = "") -> Tuple[bool, Optional[str]]:
        """判断一条内容是否与 AI 相关（关键词粗筛）"""
        text_raw = f"{title} {summary}".strip()
        text = text_raw.lower()

        # 抽取英文/数字 token，用于短英文关键词的精确匹配
        tokens = re.findall(r"[A-Za-z0-9]+", text)
        token_set = set(tokens)

        strong_keywords: List[str] = getattr(config, "AI_STRONG_KEYWORDS", [])
        weak_keywords: List[str] = getattr(config, "AI_WEAK_KEYWORDS", [])
        weak_threshold: int = int(getattr(config, "AI_WEAK_HIT_THRESHOLD", 2) or 2)

        # 若新配置不存在，兼容旧逻辑
        if not strong_keywords and not weak_keywords:
            return self._is_ai_related_legacy(text, token_set)

        matched_strong: List[str] = []
        matched_weak: List[str] = []

        # 1) 强信号：命中任意一个即可通过
        for kw in strong_keywords:
            if self._keyword_match(kw, text, token_set):
                matched_strong.append(kw)

        if matched_strong:
            preview = ", ".join(matched_strong[:4])
            more = "" if len(matched_strong) <= 4 else f" (+{len(matched_strong) - 4})"
            return True, f"matched strong keywords: {preview}{more}"

        # 2) 弱信号：计数达到阈值
        for kw in weak_keywords:
            if self._keyword_match(kw, text, token_set):
                matched_weak.append(kw)

        # 弱信号命中数达到阈值才通过
        if len(set([k.lower() for k in matched_weak])) >= weak_threshold:
            preview = ", ".join(matched_weak[:4])
            more = "" if len(matched_weak) <= 4 else f" (+{len(matched_weak) - 4})"
            return True, f"matched weak keywords >= {weak_threshold}: {preview}{more}"

        return False, None

    def _keyword_match(self, kw: str, text: str, token_set: set) -> bool:
        """统一关键词匹配规则

        - 多词英文短语：子串匹配
        - 纯英文且较短（<=4）：token 精确匹配（避免 'jmail' 误命中 'ai'）
        - 其他：子串匹配（中文/较长英文）
        """
        k = (kw or "").strip().lower()
        if not k:
            return False
        if " " in k:
            return k in text
        if k.isalpha() and len(k) <= 4:
            return k in token_set
        return k in text

    def _is_ai_related_legacy(self, text: str, token_set: set) -> Tuple[bool, Optional[str]]:
        """兼容旧版：仅使用 AI_RELATED_KEYWORDS 的匹配策略。"""
        for kw in getattr(config, "AI_RELATED_KEYWORDS", []):
            if self._keyword_match(kw, text, token_set):
                return True, f"matched legacy keyword: {kw}"
        return False, None

    def get_status(self) -> Dict[str, Any]:
        """返回Agent状态信息"""
        return {
            "name": self.name,
            "description": self.description,
            "type": "filtering",
        }
