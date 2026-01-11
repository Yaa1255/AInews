#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""主控Agent实现

负责协调 AI TechTracker 系统完整工作流程的编排，不直接承担具体业务逻辑。

架构分层：
- 采集层（data_acquisition）：DataAcquisitionAgent
- 筛选层（filtering）：FilteringAgent（关键词粗筛）
- 抓正文（fulltext_fetch）：在关键词粗筛之后进行（本文件内置实现）
- 精筛层（ai_relevance）：AIRelevanceAgent（LLM 精筛）
- 富化层（classification）：ClassificationAgent（标签 + 本土化标题 + 中文摘要）
- 报告层（report_generation）：后续可扩展为独立 Agent
"""

from datetime import datetime
from typing import Dict, Any, Optional
import re

from .base_agent import BaseAgent
from .data_acquisition_agent import DataAcquisitionAgent
from .filtering_agent import FilteringAgent
from .topic_relevance_agent import AIRelevanceAgent
import config


class ControllerAgent(BaseAgent):
    """主控Agent - 系统的大脑和指挥中心"""

    def __init__(self):
        super().__init__(
            name="ControllerAgent",
            description="主控Agent，负责协调数据采集、内容处理和报告生成的全流程",
        )
        self.sub_agents: Dict[str, BaseAgent] = {}
        self.workflow_history = []
        self.current_stage = "idle"

        self.workflow_config = {
            "data_acquisition_timeout": 300,
            "content_processing_timeout": 600,
            "max_retries": 3,
            "parallel_processing": True,
        }

        # 默认注册采集 + 关键词粗筛 + LLM 精筛
        self.sub_agents["data_acquisition"] = DataAcquisitionAgent()
        self.sub_agents["filtering"] = FilteringAgent()
        self.sub_agents["ai_relevance"] = AIRelevanceAgent()

        # 抓正文：不要求你额外注册 agent，这里直接在 controller 内置实现
        # 若你未来想抽成独立 Agent，再通过 self.sub_agents["fulltext_fetch"] 接入即可

    async def register_agent(self, agent: BaseAgent, agent_type: str):
        """注册子Agent到系统中"""
        if agent_type in self.sub_agents:
            self.logger.warning(f"Agent类型 {agent_type} 已存在，将被替换")

        self.sub_agents[agent_type] = agent
        await agent.initialize()
        self.logger.info(f"成功注册Agent: {agent_type} - {agent.name}")

    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行完整工作流程"""
        self.logger.info("=== AI TechTracker Agent系统开始执行 ===")

        start_time = datetime.now()
        self.current_stage = "starting"

        try:
            # 1) 数据采集
            self.current_stage = "data_acquisition"
            acquisition_result = await self._execute_data_acquisition(input_data)

            # 2) 内容处理（关键词粗筛 → 抓正文（新增）→ LLM 精筛 → 富化）
            self.current_stage = "content_processing"
            processing_result = await self._execute_content_processing(acquisition_result)

            # 3) 报告生成
            self.current_stage = "report_generation"
            report_result = await self._execute_report_generation(processing_result)

            execution_time = (datetime.now() - start_time).total_seconds()
            workflow_record = {
                "timestamp": start_time.isoformat(),
                "execution_time": execution_time,
                "stages": {
                    "data_acquisition": acquisition_result.get("status"),
                    "content_processing": processing_result.get("status"),
                    "report_generation": report_result.get("status"),
                },
                "summary": {
                    "articles_processed": processing_result.get("articles_processed", 0),
                    "articles_filtered": processing_result.get("articles_filtered", 0),
                },
            }
            self.workflow_history.append(workflow_record)

            self.current_stage = "completed"
            self.logger.info(f"工作流程完成，总耗时: {execution_time:.2f}秒")

            return {
                "status": "success",
                "execution_time": execution_time,
                "data_acquisition": acquisition_result,
                "content_processing": processing_result,
                "report_generation": report_result,
                "workflow_record": workflow_record,
            }

        except Exception as e:
            self.current_stage = "error"
            self.logger.error(f"工作流程执行失败: {e}")
            return {"status": "error", "error": str(e), "current_stage": self.current_stage}

    async def run_data_acquisition(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """仅执行采集阶段（供后端做增量去重后再进入后续处理）"""
        return await self._execute_data_acquisition(input_data)

    async def run_content_processing(self, acquisition_result: Dict[str, Any]) -> Dict[str, Any]:
        """执行内容处理阶段（关键词粗筛 → 抓正文（新增）→ LLM 精筛 → 富化）"""
        return await self._execute_content_processing(acquisition_result)

    async def run_report_generation(self, processing_result: Dict[str, Any]) -> Dict[str, Any]:
        """执行报告阶段（目前多为兜底逻辑）"""
        return await self._execute_report_generation(processing_result)

    # ===== 阶段 1：数据采集 =====

    async def _execute_data_acquisition(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        self.logger.info("开始数据采集阶段")

        if "data_acquisition" not in self.sub_agents:
            self.logger.warning("数据采集Agent未注册，使用传统方式采集")
            return await self._fallback_data_acquisition(input_data)

        try:
            agent = self.sub_agents["data_acquisition"]
            result = await agent.process(input_data)
            self.logger.info(f"数据采集完成，获取到 {result.get('articles_count', 0)} 篇文章")
            return result
        except Exception as e:
            self.logger.error(f"数据采集Agent执行失败: {e}")
            return await self._fallback_data_acquisition(input_data)

    # ===== 阶段 2：内容处理（筛选 → 抓正文 → 精筛 → 富化） =====

    async def _execute_content_processing(self, acquisition_result: Dict[str, Any]) -> Dict[str, Any]:
        self.logger.info("开始内容处理阶段")

        articles = acquisition_result.get("articles", [])
        if not articles:
            self.logger.info("没有需要处理的内容")
            return {"status": "skipped", "message": "无内容需要处理"}

        processed_articles = []
        keyword_filtered = 0
        llm_filtered = 0

        # ✅ 新增：正文抓取统计（只对粗筛通过的文章执行）
        fulltext_stats = {
            "attempted": 0,
            "success": 0,
            "failed": 0,
            "skipped": 0,
        }

        for article in articles:
            try:
                # 2.1 关键词粗筛
                filtering_result = await self._execute_filtering(article)
                if not filtering_result.get("is_relevant", False):
                    keyword_filtered += 1
                    continue

                # ✅ 2.1.5 抓正文整体（放在关键词粗筛之后）
                # 只对粗筛通过的文章执行；抓到的正文写回 article["content"]
                fulltext_result = await self._execute_fulltext_fetch(article)
                fulltext_stats[fulltext_result.get("stat", "skipped")] += 1

                # 2.2 LLM 精筛（第二道门）
                ai_relevance_result = await self._execute_ai_relevance(article, filtering_result)
                if not ai_relevance_result.get("is_relevant", False):
                    llm_filtered += 1
                    continue

                # 2.3 富化（可选：若你未注册 classification，则走传统兜底）
                classification_result = await self._execute_classification(article, filtering_result)

                # 2.4 摘要：直接复用 classification 的 zh_summary
                zh_summary = (classification_result.get("zh_summary") or "").strip()
                summarization_result = {
                    "summary": zh_summary,
                    "lang": "zh" if zh_summary else "",
                    "method": "from_classification_only",
                }

                processed_article = {
                    **article,
                    "filtering_result": filtering_result,
                    "fulltext_result": fulltext_result,  # ✅ 新增：记录本条正文抓取结果
                    "ai_relevance_result": ai_relevance_result,
                    "classification_result": classification_result,
                    "summarization_result": summarization_result,
                    "processed_at": datetime.now().isoformat(),
                }
                processed_articles.append(processed_article)

            except Exception as e:
                self.logger.error(f"处理文章失败: {article.get('title', 'Unknown')} - {e}")

        self.logger.info(
            f"内容处理完成: {len(processed_articles)}篇文章通过筛选，"
            f"关键词过滤 {keyword_filtered} 篇，LLM 精筛过滤 {llm_filtered} 篇"
        )

        return {
            "status": "completed",
            "articles_processed": len(processed_articles),
            "articles_filtered": keyword_filtered + llm_filtered,
            "articles_filtered_by_keywords": keyword_filtered,
            "articles_filtered_by_llm": llm_filtered,
            "fulltext_fetch": fulltext_stats,  # ✅ 新增：本次运行正文抓取统计
            "processed_articles": processed_articles,
        }

    async def _execute_filtering(self, article: Dict[str, Any]) -> Dict[str, Any]:
        if "filtering" in self.sub_agents:
            try:
                return await self.sub_agents["filtering"].process(article)
            except Exception as e:
                self.logger.warning(f"筛选Agent执行失败，使用传统方式: {e}")
        return self._traditional_filtering(article)

    async def _execute_ai_relevance(self, article: Dict[str, Any], filtering_result: Dict[str, Any]) -> Dict[str, Any]:
        """关键词粗筛后，用 LLM 再做一次精筛。若未启用则默认放行。"""
        if "ai_relevance" in self.sub_agents:
            try:
                input_data = {"article": article, "filtering_result": filtering_result}
                return await self.sub_agents["ai_relevance"].process(input_data)
            except Exception as e:
                self.logger.warning(f"LLM 精筛Agent执行失败，默认放行: {e}")

        return {
            "is_relevant": True,
            "confidence": 0.3,
            "reason": "ai_relevance agent not enabled; pass",
            "method": "traditional_pass",
        }

    async def _execute_classification(self, article: Dict[str, Any], filtering_result: Dict[str, Any]) -> Dict[str, Any]:
        if "classification" in self.sub_agents:
            try:
                input_data = {"article": article, "filtering_result": filtering_result}
                return await self.sub_agents["classification"].process(input_data)
            except Exception as e:
                self.logger.warning(f"分类Agent执行失败，使用传统方式: {e}")
        return self._traditional_classification(article)

    # ===== 阶段 2.1.5：抓正文（新增，放在关键词粗筛之后） =====

    def _strip_html(self, text: str) -> str:
        if not text:
            return ""
        t = re.sub(r"<[^>]+>", " ", text)
        t = t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        t = t.replace("&quot;", '"').replace("&#39;", "'")
        t = re.sub(r"\s+", " ", t).strip()
        return t

    def _summary_low_quality(self, article: Dict[str, Any]) -> bool:
        """
        判断 summary 是否不足以支撑后续（需要抓正文）。
        - MIT 这类如果 summary 很长（疑似正文），则不抓
        - HN 外链 story 通常 summary 很短/为空，需要抓（但在粗筛之后）
        """
        s = self._strip_html(article.get("summary", "") or "")
        if not s:
            return True
        if len(s) >= 1200:
            # summary 已经很长了，基本可当正文，不再抓
            return False
        if len(s) < 80:
            return True
        # 只有链接/几乎是链接
        if re.fullmatch(r"https?://\S+", s):
            return True
        if "http://" in s or "https://" in s:
            rest = re.sub(r"https?://\S+", " ", s)
            rest = re.sub(r"\s+", " ", rest).strip()
            if len(rest) < 30:
                return True
        return False

    def _should_fetch_fulltext(self, article: Dict[str, Any]) -> bool:
        # 已有正文就不抓
        if (article.get("content") or "").strip():
            return False

        url = (article.get("url") or "").strip()
        if not url:
            return False

        source = (article.get("source") or "").strip().lower()

        # Hacker News：如果 API 返回 text（summary）足够长就不抓；否则抓外链正文
        if source == "hacker news":
            s = self._strip_html(article.get("summary", "") or "")
            if s and len(s) >= 80:
                return False
            return True

        # 其他源：summary 不足才抓（避免浪费）
        return self._summary_low_quality(article)

    def _fetch_fulltext_with_trafilatura(self, url: str) -> str:
        """
        用 trafilatura 抓正文。
        注意：如果你环境缺 lxml_html_clean，会 ImportError，此处会捕获并返回空串。
        """
        try:
            import requests
            import trafilatura

            resp = requests.get(
                url,
                timeout=20,
                headers={
                    "User-Agent": "Mozilla/5.0 (AInews ControllerAgent)",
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
            # 这里不抛出，避免影响主流程
            self.logger.debug(f"trafilatura 抓正文失败 url={url}, err={e}")
            return ""

    async def _execute_fulltext_fetch(self, article: Dict[str, Any]) -> Dict[str, Any]:
        """
        抓正文执行器：在关键词粗筛通过后调用。
        返回：
        - stat: attempted/success/failed/skipped
        - method/reason/len
        """
        url = (article.get("url") or "").strip()

        if not self._should_fetch_fulltext(article):
            return {
                "stat": "skipped",
                "method": "no_need_or_no_url",
                "reason": "已有content或summary足够，或无url",
                "content_len": len((article.get("content") or "").strip()),
            }

        # 如果你未来注册了 fulltext_fetch agent，这里也可以优先走 agent
        if "fulltext_fetch" in self.sub_agents:
            try:
                out = await self.sub_agents["fulltext_fetch"].process({"article": article})
                # 约定 out 里含 content
                content = (out.get("content") or "").strip()
                if content:
                    article["content"] = content
                    article["content_method"] = out.get("method", "agent_fulltext_fetch")
                    return {
                        "stat": "success",
                        "method": article.get("content_method"),
                        "reason": out.get("reason", "fetched by agent"),
                        "content_len": len(content),
                    }
                return {
                    "stat": "failed",
                    "method": out.get("method", "agent_fulltext_fetch"),
                    "reason": out.get("reason", "agent returned empty content"),
                    "content_len": 0,
                }
            except Exception as e:
                self.logger.warning(f"fulltext_fetch agent 执行失败，改用内置抓取: {e}")

        # 内置抓取（trafilatura）
        if not url:
            return {"stat": "skipped", "method": "no_url", "reason": "no url", "content_len": 0}

        content = self._fetch_fulltext_with_trafilatura(url)
        if content:
            article["content"] = content
            article["content_method"] = "trafilatura"
            return {"stat": "success", "method": "trafilatura", "reason": "ok", "content_len": len(content)}

        return {"stat": "failed", "method": "trafilatura", "reason": "empty_or_failed", "content_len": 0}

    # ===== 阶段 3：报告生成 =====

    async def _execute_report_generation(self, processing_result: Dict[str, Any]) -> Dict[str, Any]:
        self.logger.info("开始报告生成阶段")

        if "report_generation" in self.sub_agents:
            try:
                return await self.sub_agents["report_generation"].process(processing_result)
            except Exception as e:
                self.logger.warning(f"报告生成Agent执行失败，使用传统方式: {e}")

        return self._traditional_report_generation(processing_result)

    # ===== 兜底实现 =====

    async def _fallback_data_acquisition(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        self.logger.info("使用传统数据采集方式")
        return {
            "status": "completed",
            "method": "traditional",
            "articles": [],
            "message": "传统数据采集方式（待集成现有逻辑）",
        }

    def _traditional_filtering(self, article: Dict[str, Any]) -> Dict[str, Any]:
        title = article.get("title", "") or ""
        summary = article.get("summary", "") or ""
        text = f"{title} {summary}".lower()

        is_ai = False
        for kw in getattr(config, "AI_RELATED_KEYWORDS", []):
            if kw.lower() in text:
                is_ai = True
                break

        return {
            "is_relevant": is_ai,
            "method": "traditional",
            "reason": "matched AI_RELATED_KEYWORDS" if is_ai else "not AI related",
        }

    def _traditional_classification(self, article: Dict[str, Any]) -> Dict[str, Any]:
        return {"categories": ["general"], "method": "traditional"}

    def _traditional_report_generation(self, processing_result: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "status": "completed",
            "format": "markdown",
            "content": "## AI Tech Daily Digest\n传统方式生成的报告",
            "method": "traditional",
        }

    # ===== 系统状态 =====

    def get_system_status(self) -> Dict[str, Any]:
        return {
            "controller": {
                "name": self.name,
                "current_stage": self.current_stage,
                "workflow_history_count": len(self.workflow_history),
            },
            "sub_agents": {
                agent_type: agent.get_status()
                for agent_type, agent in self.sub_agents.items()
            },
            "workflow_config": self.workflow_config,
        }
