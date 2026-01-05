#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LLM 精筛 Agent（第二道筛选门）

在关键词粗筛之后，用 LLM 做一次更语义化、更精准的相关性判断。

输出：
{
  "is_relevant": bool,
  "confidence": float,  # 0~1
  "reason": str,
  "method": str
}

回退策略：
- 若 LLM 不可用（未配置 key / 网络错误 / 解析失败），保守放行（不误杀），但降低 confidence。
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any, Dict, Optional

import requests

from setting import get_deepseek_client_config
from .base_agent import BaseAgent


class AIRelevanceAgent(BaseAgent):
    """使用 LLM 对文章做 AI 相关性精筛"""

    def __init__(self, model_config: Optional[Dict[str, Any]] = None):
        super().__init__(
            name="AIRelevanceAgent",
            description="LLM 精筛：在关键词粗筛后判断文章是否真正与 AI 相关",
        )
        cfg = model_config or get_deepseek_client_config()
        self.model_config = cfg
        self.model_name = cfg.get("default_model", "deepseek-chat")
        self.base_url = cfg.get("base_url", "https://api.deepseek.com")
        self.request_timeout = cfg.get("timeout", 30)

        self.prompt_template = (
            "你是一名严谨的 AI/科技资讯编辑。请判断下面这条资讯是否与 AI（包含但不限于：机器学习/深度学习/大模型/多模态/生成式AI/模型训练与推理/AI基础设施/AI产品与公司动态）密切相关。\n"
            "\n"
            "判断标准：\n"
            "- 若主体内容是 AI 技术、模型、训练/推理、AI 产品/公司、AI 芯片/框架/工具链等，则为相关。\n"
            "- 若只是泛泛提到‘智能/模型/自动化’但主体与 AI 无关（例如商业模式、时装模特、房产中介、公司愿景等），则为不相关。\n"
            "- 若难以判断，请给出较低置信度。\n"
            "\n"
            "请严格输出 JSON，不要任何额外文字：\n"
            "{{\n"
            "  \"is_relevant\": true/false,\n"
            "  \"confidence\": 0到1之间的小数,\n"
            "  \"reason\": \"1-2句中文理由\"\n"
            "}}\n"
            "\n"
            "资讯标题：{title}\n"
            "资讯正文或摘要：{content}\n"
        )

    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        # 兼容两种输入结构：{"article": {...}} 或直接 article
        article = input_data.get("article") if isinstance(input_data, dict) else None
        if not article:
            article = input_data

        title = (article.get("title") or "").strip()
        content = (article.get("content") or article.get("summary") or "").strip()

        if not title and not content:
            return {
                "is_relevant": True,
                "confidence": 0.2,
                "reason": "文章内容为空，无法精筛，保守放行",
                "method": "ai_relevance_agent_fallback_empty",
            }

        try:
            # requests 是同步 I/O：丢到线程池，避免阻塞事件循环
            result = await asyncio.to_thread(self._judge_with_deepseek, title, content)
            return {
                "is_relevant": bool(result.get("is_relevant", False)),
                "confidence": self._clamp_confidence(result.get("confidence")),
                "reason": (result.get("reason") or "").strip() or "LLM 未给出理由",
                "method": "ai_relevance_agent_deepseek",
            }
        except Exception as e:
            self.logger.warning(f"LLM 精筛失败，保守放行: {e}")
            return {
                "is_relevant": True,
                "confidence": 0.3,
                "reason": f"LLM 精筛不可用，保守放行（错误: {e}）",
                "method": "ai_relevance_agent_fallback_error",
            }

    def _judge_with_deepseek(self, title: str, content: str) -> Dict[str, Any]:
        api_key = (self.model_config.get("api_key") or "").strip()
        if not api_key:
            raise ValueError("DeepSeek API密钥未配置 (DEEPSEEK_API_KEY)")

        prompt = self.prompt_template.format(title=title, content=content[:1600])

        url = self.base_url.rstrip("/") + "/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        }
        payload = {
            "model": self.model_name or "deepseek-chat",
            "messages": [{"role": "user", "content": prompt}],
        }

        resp = requests.post(url, headers=headers, json=payload, timeout=self.request_timeout)
        resp.raise_for_status()
        data = resp.json()

        choices = data.get("choices") or []
        if not choices or "message" not in choices[0] or "content" not in choices[0]["message"]:
            raise RuntimeError(f"DeepSeek 返回内容异常: {data}")

        text = (choices[0]["message"]["content"] or "").strip()
        return self._safe_parse_json(text)

    def _safe_parse_json(self, text: str) -> Dict[str, Any]:
        text = (text or "").strip()

        # 去掉 ```json ... ``` 包裹
        if text.startswith("```"):
            text = re.sub(r"^```[a-zA-Z]*", "", text)
            text = re.sub(r"```$", "", text).strip()

        try:
            data = json.loads(text)
            if isinstance(data, dict):
                return data
        except Exception:
            # 尝试提取第一个 JSON 对象
            m = re.search(r"\{.*\}", text, re.S)
            if m:
                data = json.loads(m.group(0))
                if isinstance(data, dict):
                    return data

        preview = text[:200].replace("\n", " ")
        raise ValueError(f"无法解析 LLM 输出为 JSON，片段: {preview}")

    @staticmethod
    def _clamp_confidence(v: Any) -> float:
        try:
            f = float(v)
        except Exception:
            return 0.5
        if f < 0:
            return 0.0
        if f > 1:
            return 1.0
        return f

    def get_status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "type": "ai_relevance",
        }
