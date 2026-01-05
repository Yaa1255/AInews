#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
摘要生成Agent模块
使用LLM进行智能摘要生成，支持多种模型后端

新规则（按字符长度）：
- 若原始数据有 summary：摘要时只用 summary（不使用抓取正文）
- 否则使用 content：
  - content <= 3000：传全文
  - content > 3000：传开头2000 + 结尾1000
"""

import os
import requests
import json
from typing import Optional, Dict, Any

from app.utils.text_budget import build_summary_input


class SummaryAgent:
    def __init__(self, model_config: Optional[Dict[str, Any]] = None):
        self.model_config = model_config or {
            "provider": "openai",  # openai, anthropic, local
            "api_key": os.getenv("OPENAI_API_KEY", ""),
            "model": "gpt-3.5-turbo",
            "base_url": "https://api.openai.com/v1",
        }

        self.summary_prompt = (
            "请为以下文章生成一段2-3句话的中文摘要，要求：\n"
            "1. 客观准确地提炼文章的核心技术内容\n"
            "2. 突出技术亮点和创新点（如有）\n"
            "3. 语言简洁专业，适合技术团队阅读\n\n"
            "文章标题：{title}\n"
            "文章内容（可能是 summary 或正文片段）：\n{content}\n\n"
            "摘要："
        )

    def generate_summary(
        self,
        title: str,
        content: str = "",
        summary: str = "",
        use_fallback: bool = True,
    ) -> str:
        """
        生成智能摘要

        注意：为了兼容旧调用方式，保留 content 参数。
        但内部会遵循新规则：summary 有值则只用 summary，否则用 content（含裁剪）。
        """
        article = {"title": title, "summary": summary, "content": content}
        budget = build_summary_input(article)
        used_text = budget.used_text

        # 内容过短：直接回退
        if len(used_text.strip()) < 50:
            return self._generate_fallback_summary(title, used_text)

        try:
            if self.model_config["provider"] == "openai":
                return self._generate_with_openai(title, used_text)
            elif self.model_config["provider"] == "anthropic":
                return self._generate_with_anthropic(title, used_text)
            elif self.model_config["provider"] == "local":
                return self._generate_with_local(title, used_text)
            else:
                raise ValueError(f"不支持的模型提供商: {self.model_config['provider']}")
        except Exception as e:
            print(f"LLM摘要生成失败: {e}")
            if use_fallback:
                return self._generate_fallback_summary(title, used_text)
            raise

    def _generate_with_openai(self, title: str, prepared_text: str) -> str:
        if not self.model_config.get("api_key"):
            raise ValueError("OpenAI API密钥未配置")

        prompt = self.summary_prompt.format(title=title, content=prepared_text)

        headers = {
            "Authorization": f"Bearer {self.model_config['api_key']}",
            "Content-Type": "application/json",
        }

        data = {
            "model": self.model_config["model"],
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 220,
            "temperature": 0.3,
        }

        response = requests.post(
            f"{self.model_config['base_url']}/chat/completions",
            headers=headers,
            data=json.dumps(data),
            timeout=30,
        )

        if response.status_code == 200:
            result = response.json()
            return result["choices"][0]["message"]["content"].strip()
        raise Exception(f"OpenAI API请求失败: {response.status_code} - {response.text}")

    def _generate_with_anthropic(self, title: str, prepared_text: str) -> str:
        # 预留：你后续接 Claude 的时候把 prepared_text 直接喂进去即可
        return self._generate_fallback_summary(title, prepared_text)

    def _generate_with_local(self, title: str, prepared_text: str) -> str:
        # 预留：你后续接本地模型的时候把 prepared_text 直接喂进去即可
        return self._generate_fallback_summary(title, prepared_text)

    def _generate_fallback_summary(self, title: str, content: str) -> str:
        """
        兜底摘要：只返回标题。
        触发场景：LLM失败/不可用、或输入过短等。
        """
        t = (title or "").strip()
        return t if t else "（无标题）"

    def batch_generate_summaries(self, articles: list) -> list:
        """
        批量生成摘要：
        - 如果 article 有 summary：只用 summary
        - 否则用 content（并按规则裁剪）
        """
        results = []
        for i, article in enumerate(articles):
            print(f"生成摘要进度: {i+1}/{len(articles)}")

            title = article.get("title", "")
            summary = article.get("summary", "") or ""
            content = article.get("content", "") or ""

            zh_summary = self.generate_summary(title=title, content=content, summary=summary)

            out = article.copy()
            out["ai_summary"] = zh_summary
            results.append(out)

        return results


def create_summary_agent(config: Optional[Dict[str, Any]] = None) -> SummaryAgent:
    return SummaryAgent(config)
