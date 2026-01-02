#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内容筛选Agent

负责对采集到的文章做与AI相关性的判断，只保留AI相关内容。
当前实现使用传统的关键词匹配方式，后续可以演进为调用LLM做语义筛选。
"""

from typing import Dict, Any, Optional, Tuple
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
        """执行筛选逻辑

        参数:
            input_data: 单篇文章的数据，至少包含 `title` 和可选的 `summary` 字段。

        返回:
            一个字典，包含：
            - is_relevant: bool，是否与AI相关
            - method: str，筛选方式描述
            - reason: str，命中原因
        """
        title = (input_data.get("title") or "").strip()
        summary = (input_data.get("summary") or "").strip()

        is_ai, matched_kw = self._is_ai_related(title, summary)
        return {
            "is_relevant": is_ai,
            "method": "filtering_agent",
            "reason": f"matched keyword: {matched_kw}" if is_ai and matched_kw else "not AI related",
        }

    def _is_ai_related(self, title: str, summary: str = "") -> Tuple[bool, Optional[str]]:
        """判断一条内容是否与AI相关

        规则说明：
        1. 使用 `config.AI_RELATED_KEYWORDS` 作为关键词列表
        2. 多词英文关键词（如 "machine learning"）使用子串匹配
        3. 短英文关键词（如 "AI"、"ML"、"LLM"、"GPT"）按“单词”匹配，
           避免命中 `Jmail` / `Epstein` 等仅包含 "ai" 子串的单词
        4. 中文或较长英文关键词仍使用子串匹配

        返回:
            (is_ai, matched_keyword)
        """
        text = f"{title} {summary}".lower()
        # 抽取英文/数字 token，用于短英文关键词的精确匹配
        tokens = re.findall(r"[A-Za-z0-9]+", text)
        token_set = set(tokens)

        for kw in getattr(config, "AI_RELATED_KEYWORDS", []):
            k = kw.lower()

            # 多词关键词直接做子串匹配，例如 "machine learning", "deep learning"
            if " " in k:
                if k in text:
                    return True, kw

            # 短英文关键词按 token 匹配，避免误命中 Jmail / Epstein 等
            elif k.isalpha() and len(k) <= 4:
                if k in token_set:
                    return True, kw

            # 其他关键词（中文或较长英文）保持原来的子串匹配策略
            else:
                if k in text:
                    return True, kw

        return False, None

    def get_status(self) -> Dict[str, Any]:
        """返回Agent状态信息"""
        return {
            "name": self.name,
            "description": self.description,
            "type": "filtering",
        }