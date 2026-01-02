#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分类与标签Agent

负责在筛选之后，对单篇文章调用LLM进行：
- 中文标签化：判断资讯主要与哪些技术 / 产业 / 场景 / 地区相关
- 本土化标题：生成一条适合技术日报导读的中文标题
- 中文导读摘要：生成2-3句的中文摘要，方便用户快速了解要点

输出结果会作为 `classification_result` 合并进文章结构，供后续日志与报告使用。
"""

import json
import re
from typing import Dict, Any, Optional, List

import requests
from setting import get_deepseek_client_config

from .base_agent import BaseAgent


class ClassificationAgent(BaseAgent):
    """LLM 驱动的分类与标签 + 摘要 Agent"""

    def __init__(self, model_config: Optional[Dict[str, Any]] = None):
        super().__init__(
            name="ClassificationAgent",
            description="负责为文章生成中文标签、本土化标题和导读摘要的分类Agent",
        )
        cfg = model_config or get_deepseek_client_config()
        self.model_config = cfg
        # 使用 HTTP 接口直接调用 DeepSeek，避免 openai/httpx 依赖问题
        self.model_name = cfg.get("default_model", "deepseek-chat")
        self.base_url = cfg.get("base_url", "https://api.deepseek.com")
        # 如未在配置中指定，则默认超时时间为 30 秒
        self.request_timeout = cfg.get("timeout", 30)

        # 提示词：要求输出严格 JSON，用于标签化 + 本土化标题 + 中文摘要
        self.classification_prompt = (
            "你是一名资深 AI/科技产业分析师，请根据下面的资讯进行标签化、本土化标题撰写，以及中文导读摘要生成。\n"  # noqa: E501
            "\n"
            "要求：\n"
            "1. 判断这条资讯主要与哪些『技术 / 产业 / 场景 / 地区 / 公司』相关。\n"
            "2. 使用简体中文给出 3~6 个标签，每个标签尽量简短（2~8 个字），例如：['半导体', '日本产业政策', 'Hokkaido Valley']。\n"  # noqa: E501
            "3. 给出 1 条适合技术日报导读的中文标题，要求简洁、准确。\n"
            "4. 可选地给出 1~3 个更高层级的分类（如：'基础设施', '大模型', '芯片', '产业政策'）。\n"
            "5. 生成一段 2~3 句话的中文摘要，客观准确地提炼核心技术内容和产业要点，适合技术从业者快速了解重点。\n"
            "6. 严格按照 JSON 输出，不要添加任何额外说明、注释或前后缀。\n"
            "\n"
            "输出 JSON 结构：\n"
            "{\n"
            "  \"tags\": [\"标签1\", \"标签2\", ...],\n"
            "  \"categories\": [\"可选大类1\", \"可选大类2\"],\n"
            "  \"zh_title\": \"中文标题\",\n"
            "  \"zh_summary\": \"2-3句中文摘要\"\n"
            "}\n"
            "\n"
            "资讯原始标题：{title}\n"
            "资讯正文或摘要：{content}\n"
        )

    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行分类、标签与摘要逻辑

        参数：
            input_data: 一般为 Controller 传入的：
                {"article": article, "filtering_result": {...}}
                也兼容直接传入 article 字段的简化形式。
        返回：
            一个 dict，包含：
            - tags: List[str] 中文标签
            - categories: List[str] 高层级分类
            - zh_title: str 本土化中文标题
            - zh_summary: str 中文导读摘要
            - method: str 标记使用的实现方式
        """
        # 兼容两种输入结构
        article = input_data.get("article") if isinstance(input_data, dict) else None
        if not article:
            article = input_data

        title = (article.get("title") or "").strip()
        content = (article.get("content") or article.get("summary") or "").strip()

        if not title and not content:
            self.logger.warning("ClassificationAgent 收到空文章内容，返回默认分类")
            return self._fallback_classification(title, content)

        # 内容太短时直接走回退逻辑，避免白白调用 LLM
        if len(content) < 30 and len(title) < 10:
            return self._fallback_classification(title, content)

        try:
            # 使用 DeepSeek 完成标签 + 本土化标题 + 中文摘要
            result = self._classify_with_deepseek(title, content)

            return {
                "tags": result.get("tags", []),
                "categories": result.get("categories", []),
                "zh_title": result.get("zh_title") or title,
                "zh_summary": result.get("zh_summary") or "",
                "method": "classification_agent_deepseek",
            }
        except Exception as e:
            self.logger.error(f"LLM 分类失败，使用回退逻辑: {e}")
            return self._fallback_classification(title, content)

    # ===== 内部实现 =====

    def _classify_with_deepseek(self, title: str, content: str) -> Dict[str, Any]:
        """使用 DeepSeek HTTP API 完成分类与摘要。"""
        api_key = self.model_config.get("api_key")
        if not api_key:
            raise ValueError("DeepSeek API密钥未配置 (DEEPSEEK_API_KEY)")

        # 注意：不能使用 str.format 来格式化包含 JSON 示例的提示词，否则 JSON 中的花括号会被误认为占位符
        # 这里仅对 {title} 和 {content} 做简单的字符串替换，避免 KeyError('\n  "tags"') 这类错误
        prompt = (
            self.classification_prompt
            .replace("{title}", title)
            .replace("{content}", content[:2000])
        )

        # DeepSeek 的 OpenAI 兼容接口路径（当前官网示例）为 /chat/completions
        url = self.base_url.rstrip("/") + "/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        }
        payload = {
            "model": self.model_name or "deepseek-chat",
            "messages": [
                {"role": "user", "content": prompt},
            ],
            # "temperature": 0.2,
            # "max_tokens": 320,
            # "stream": False,
            # # 要求服务端直接返回 JSON 对象，减少解析失败概率
            # "response_format": {"type": "json_object"},
        }

        response = requests.post(url, headers=headers, json=payload, timeout=self.request_timeout)
        response.raise_for_status()
        data = response.json()

        choices = data.get("choices") or []
        if not choices or "message" not in choices[0] or "content" not in choices[0]["message"]:
            raise RuntimeError(f"DeepSeek 返回内容异常: {data}")

        content_text = choices[0]["message"]["content"].strip()
        return self._safe_parse_json(content_text)

    def _safe_parse_json(self, text: str) -> Dict[str, Any]:
        """尽量从模型返回中解析出 JSON 结构。

        DeepSeek 有时会在 JSON 前后附带说明文字或代码块包装，这里做多轮容错：
        1. 直接尝试 json.loads
        2. 失败时从整段文本中用正则提取第一个 {...} 片段再解析
        3. 仍失败则返回默认结构并打印部分原始内容，避免中断流程
        """
        # 去掉可能的代码块包装
        text = text.strip()
        if text.startswith("```"):
            # 去掉 ```json / ``` 包裹
            text = re.sub(r"^```[a-zA-Z]*", "", text)
            text = re.sub(r"```$", "", text).strip()

        # 第一轮：直接尝试解析完整文本
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError as e:
            # 记录一次简要的解析失败原因
            self.logger.warning(f"LLM 输出非纯 JSON，尝试从中提取对象重试: {e}")
            # 尝试从文本中提取第一个 JSON 对象
            match = re.search(r"\{.*\}", text, re.S)
            if match:
                candidate = match.group(0)
                try:
                    data = json.loads(candidate)
                    if isinstance(data, dict):
                        return data
                except Exception as e2:
                    self.logger.warning(f"从 LLM 输出中提取 JSON 失败: {e2}")
        except Exception as e:
            self.logger.warning(f"解析 JSON 时出现异常: {e}")

        # 解析失败时给出最小结构，避免中断流程
        preview = text[:200].replace("\n", " ")
        self.logger.warning(f"无法将LLM输出解析为JSON，返回默认结构，原始内容片段: {preview}")
        return {"tags": [], "categories": [], "zh_title": "", "zh_summary": ""}

    def _fallback_classification(self, title: str, content: str) -> Dict[str, Any]:
        """回退分类逻辑：不依赖LLM，给出一个尽量合理的默认结果。"""
        tags: List[str] = []
        text = f"{title} {content}".lower()

        # 非严格的简单关键词映射，仅作为兜底
        keyword_mapping = {
            "chip": "芯片",
            "semiconductor": "半导体",
            "gpu": "GPU",
            "nvidia": "NVIDIA",
            "pytorch": "PyTorch",
            "transformer": "Transformer",
            "llm": "大模型",
            "foundation model": "基础模型",
            "policy": "产业政策",
        }
        for en, zh in keyword_mapping.items():
            if en in text:
                tags.append(zh)

        if not tags:
            tags.append("AI 技术动态")

        # 简单的中文摘要兜底逻辑
        if content:
            snippet = content
            if len(snippet) > 80:
                snippet = snippet[:80] + "..."
            zh_summary = f"这篇文章主要介绍：{snippet}"
        else:
            zh_summary = title or "一则AI相关技术动态。"

        return {
            "tags": tags,
            "categories": ["general"],
            "zh_title": title or "AI 技术资讯",
            "zh_summary": zh_summary,
            "method": "classification_agent_fallback",
        }

    def get_status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "type": "classification",
        }