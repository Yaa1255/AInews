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


# ===== 双层标签：主标签（固定集合）+ 副标签（自由生成） =====
# 说明：
# - primary_tags：用于仪表盘快速筛选，必须从固定集合中选择（允许 1~2 个）
# - secondary_tags：用于卡片展示细节，允许自由生成
# - 若模型输出的主标签不在集合内，将在代码层强制归为“其他未分类”
ALLOWED_PRIMARY_TAGS: List[str] = [
    "模型发布",
    "产品更新",
    "开源",
    "论文研究",
    "评测对比",
    "推理优化",
    "训练微调",
    "数据与检索",
    "Agent与自动化",
    "多模态",
    "硬件算力",
    "安全对齐",
    "产业商业",
    "融资并购",
    "政策合规",
    "其他未分类",
]


class ClassificationAgent(BaseAgent):
    """LLM 驱动的分类与标签 + 摘要 Agent"""

    def __init__(self, model_config: Optional[Dict[str, Any]] = None):
        super().__init__(
            name="ClassificationAgent",
            description="负责为文章生成中文标签、本土化标题和导读摘要的分类Agent",
        )
        cfg = model_config or get_deepseek_client_config()
        self.model_config = cfg
        self.model_name = cfg.get("default_model", "deepseek-chat")
        self.base_url = cfg.get("base_url", "https://api.deepseek.com")
        self.request_timeout = cfg.get("timeout", 30)

        # 提示词：在尽量少改动原结构的前提下，新增双层标签字段 primary_tags / secondary_tags
        self.classification_prompt = (
            "你是一名资深 AI/科技产业分析师，请根据下面的资讯进行标签化、本土化标题撰写，以及中文导读摘要生成。\n"
            "\n"
            "要求：\n"
            "1. 判断这条资讯主要与哪些『技术 / 产业 / 场景 / 地区 / 公司』相关。\n"
            "2. 生成『主标签（primary_tags）』：1~2 个，用于仪表盘快速筛选；必须从固定集合中选择；不确定请输出『其他未分类』。\n"
            "   固定主标签集合：模型发布、产品更新、开源、论文研究、评测对比、推理优化、训练微调、数据与检索、Agent与自动化、多模态、硬件算力、安全对齐、产业商业、融资并购、政策合规、其他未分类。\n"
            "3. 生成『副标签（secondary_tags）』：3~8 个，用于展示细节（技术点、公司/产品、事件类型等），允许自由生成。\n"
            "4. 标签均使用简体中文，尽量简短（2~8 个字）；避免句子式标签；不要重复。\n"
            "5. 给出 1 条适合技术日报导读的中文标题，要求简洁、准确。\n"
            "6. 可选地给出 1~3 个更高层级的分类（如：'基础设施', '大模型', '芯片', '产业政策'）。\n"
            "7. 生成一段 2~3 句话的中文摘要，客观准确地提炼核心技术内容和产业要点。\n"
            "8. 严格按照 JSON 输出，不要添加任何额外说明、注释或前后缀。\n"
            "\n"
            "输出 JSON 结构：\n"
            "{\n"
            "  \"primary_tags\": [\"主标签1\", \"主标签2\"],\n"
            "  \"secondary_tags\": [\"副标签1\", \"副标签2\", ...],\n"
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
        """执行分类、标签与摘要逻辑"""
        article = input_data.get("article") if isinstance(input_data, dict) else None
        if not article:
            article = input_data

        title = (article.get("title") or "").strip()
        content = (article.get("content") or article.get("summary") or "").strip()

        if not title and not content:
            self.logger.warning("ClassificationAgent 收到空文章内容，返回默认分类")
            return self._fallback_classification(title, content)

        if len(content) < 30 and len(title) < 10:
            return self._fallback_classification(title, content)

        try:
            result = self._classify_with_deepseek(title, content)

            raw_primary = result.get("primary_tags") or []
            raw_secondary = result.get("secondary_tags") or []

            # 副标签：自由生成，仅做最小清洗与数量限制
            secondary_tags = self._normalize_tags(raw_secondary, max_count=8)

            # 主标签：只允许落在固定集合内；否则强制归为“其他未分类”
            primary_tags = self._normalize_primary_tags(raw_primary)

            # 去重：主/副不重复
            primary_set = set(primary_tags)
            secondary_tags = [t for t in secondary_tags if t not in primary_set]

            # tags：用于展示（不做旧逻辑兼容）。默认返回“主+副”合并，便于直接渲染。
            tags = self._normalize_tags(primary_tags + secondary_tags, max_count=12)

            if not primary_tags:
                primary_tags = ["其他未分类"]

            return {
                "primary_tags": primary_tags,
                "secondary_tags": secondary_tags,
                "tags": tags,
                "categories": result.get("categories", []),
                "zh_title": result.get("zh_title") or title,
                "zh_summary": result.get("zh_summary") or "",
                "method": "classification_agent_deepseek",
            }
        except Exception as e:
            self.logger.error(f"LLM 分类失败，使用回退逻辑: {e}")
            return self._fallback_classification(title, content)

    def _classify_with_deepseek(self, title: str, content: str) -> Dict[str, Any]:
        api_key = self.model_config.get("api_key")
        if not api_key:
            raise ValueError("DeepSeek API密钥未配置 (DEEPSEEK_API_KEY)")

        prompt = (
            self.classification_prompt
            .replace("{title}", title)
            .replace("{content}", content[:2000])
        )

        url = self.base_url.rstrip("/") + "/chat/completions"
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}
        payload = {
            "model": self.model_name or "deepseek-chat",
            "messages": [{"role": "user", "content": prompt}],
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
        text = text.strip()
        if text.startswith("```"):
            text = re.sub(r"^```[a-zA-Z]*", "", text)
            text = re.sub(r"```$", "", text).strip()

        try:
            data = json.loads(text)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError as e:
            self.logger.warning(f"LLM 输出非纯 JSON，尝试从中提取对象重试: {e}")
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

        preview = text[:200].replace("\n", " ")
        self.logger.warning(f"无法将LLM输出解析为JSON，返回默认结构，原始内容片段: {preview}")
        return {
            "primary_tags": [],
            "secondary_tags": [],
            "tags": [],
            "categories": [],
            "zh_title": "",
            "zh_summary": "",
        }

    def _fallback_classification(self, title: str, content: str) -> Dict[str, Any]:
        secondary_tags: List[str] = []
        text = f"{title} {content}".lower()

        primary_tag = "其他未分类"
        if any(k in text for k in ["open source", "opensource", "github", "apache", "mit license", "gpl", "bsd"]):
            primary_tag = "开源"
        elif any(k in text for k in ["funding", "financing", "raised", "series a", "series b", "acquisition", "merger"]):
            primary_tag = "融资并购"
        elif any(k in text for k in ["policy", "regulation", "regulatory", "compliance", "law", "ban", "export control"]):
            primary_tag = "政策合规"
        elif any(k in text for k in ["benchmark", "eval", "evaluation", "mmlu", "gpqa", "swe-bench", "arena"]):
            primary_tag = "评测对比"
        elif any(k in text for k in ["gpu", "chip", "semiconductor", "nvidia", "cuda", "h100", "b100", "amd", "tpu"]):
            primary_tag = "硬件算力"
        elif any(k in text for k in ["rag", "retrieval", "vector", "embedding", "knowledge base", "knowledgebase"]):
            primary_tag = "数据与检索"
        elif any(k in text for k in ["agent", "workflow", "tool calling", "function calling"]):
            primary_tag = "Agent与自动化"
        elif any(k in text for k in ["multimodal", "image", "video", "audio", "diffusion", "text-to-image", "text-to-video", "text-to-audio"]):
            primary_tag = "多模态"
        elif any(k in text for k in ["inference", "latency", "throughput", "quantization", "kv cache", "speculative"]):
            primary_tag = "推理优化"
        elif any(k in text for k in ["finetune", "fine-tune", "lora", "sft", "rlhf", "training"]):
            primary_tag = "训练微调"
        elif any(k in text for k in ["paper", "arxiv", "preprint", "neurips", "icml", "iclr", "acl"]):
            primary_tag = "论文研究"
        elif any(k in text for k in ["release", "launch", "announce", "new model", "model", "llm"]):
            primary_tag = "模型发布"

        if not secondary_tags:
            secondary_tags.append("AI 技术动态")

        secondary_tags = self._normalize_tags(secondary_tags)
        primary_tags = self._normalize_primary_tags([primary_tag])
        tags = self._normalize_tags(primary_tags + secondary_tags, max_count=12)

        if content:
            snippet = content[:80] + ("..." if len(content) > 80 else "")
            zh_summary = f"这篇文章主要介绍：{snippet}"
        else:
            zh_summary = title or "一则AI相关技术动态。"

        return {
            "primary_tags": primary_tags,
            "secondary_tags": secondary_tags,
            "tags": tags,
            "categories": ["general"],
            "zh_title": title or "AI 技术资讯",
            "zh_summary": zh_summary,
            "method": "classification_agent_fallback",
        }

    def _normalize_primary_tags(self, tags: Any) -> List[str]:
        raw = self._normalize_tags(tags, max_count=6)
        cleaned: List[str] = []
        seen = set()

        for t in raw:
            if t not in ALLOWED_PRIMARY_TAGS:
                continue
            if t in seen:
                continue
            seen.add(t)
            cleaned.append(t)
            if len(cleaned) >= 2:
                break

        if not cleaned:
            return ["其他未分类"]
        return cleaned

    def _normalize_tags(self, tags: Any, max_count: int = 0) -> List[str]:
        if tags is None:
            return []
        if isinstance(tags, str):
            tags = [tags]
        if not isinstance(tags, list):
            return []

        cleaned: List[str] = []
        seen = set()
        for t in tags:
            if not isinstance(t, str):
                continue
            s = t.strip()
            if not s:
                continue
            if len(s) > 12:
                s = s[:12]
            if len(s) < 2:
                continue
            if s in seen:
                continue
            seen.add(s)
            cleaned.append(s)

        if max_count and max_count > 0:
            return cleaned[:max_count]
        return cleaned

    def get_status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "type": "classification",
        }
