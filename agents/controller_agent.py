#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""主控Agent实现

负责协调 AI TechTracker 系统完整工作流程的编排，不直接承担具体业务逻辑。

架构分层：
- 采集层（data_acquisition）：DataAcquisitionAgent
- 筛选层（filtering）：FilteringAgent（关键词粗筛）
- 精筛层（ai_relevance）：AIRelevanceAgent（LLM 精筛）
- 富化层（classification）：ClassificationAgent（标签 + 本土化标题 + 中文摘要）
- 报告层（report_generation）：后续可扩展为独立 Agent
"""

from datetime import datetime
from typing import Dict, Any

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

            # 2) 内容处理（关键词粗筛 → LLM 精筛 → 富化）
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
        """执行内容处理阶段（关键词粗筛 → LLM 精筛 → 富化）"""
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

    # ===== 阶段 2：内容处理（筛选 → 精筛 → 富化） =====

    async def _execute_content_processing(self, acquisition_result: Dict[str, Any]) -> Dict[str, Any]:
        self.logger.info("开始内容处理阶段")

        articles = acquisition_result.get("articles", [])
        if not articles:
            self.logger.info("没有需要处理的内容")
            return {"status": "skipped", "message": "无内容需要处理"}

        processed_articles = []
        keyword_filtered = 0
        llm_filtered = 0

        for article in articles:
            try:
                # 2.1 关键词粗筛
                filtering_result = await self._execute_filtering(article)
                if not filtering_result.get("is_relevant", False):
                    keyword_filtered += 1
                    continue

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
