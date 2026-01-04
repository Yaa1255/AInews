# app/services/pipeline_service.py
from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Dict, Optional

from app.core.settings import settings
from app.services.time_window import compute_day_window
from app.db.repo import insert_pipeline_run, upsert_articles, query_existing_url_sources

from agents.controller_agent import ControllerAgent
from agents.classification_agent import ClassificationAgent


def _utc_now_iso() -> str:
    return datetime.utcnow().isoformat() + "Z"


async def run_pipeline_and_persist(
    conn,
    day: date,
    max_articles_per_source: int = 100,
) -> Dict[str, Any]:
    """
    针对 day 对result = await controller.proc应窗口（08:00～08:00）跑一次流水线，并落库。
    """
    tw = compute_day_window(
        day=day,
        tz_name=settings.timezone,
        start_hour=settings.day_window_start_hour,
    )

    controller = ControllerAgent()
    # 注册富化层：标签/中文标题/中文摘要
    await controller.register_agent(ClassificationAgent(), "classification")

    input_data: Dict[str, Any] = {
        "task_type": "api_pipeline_run",
        "timestamp": _utc_now_iso(),
        "config": {
            "max_articles_per_source": int(max_articles_per_source),
            # ✅ 指定窗口（UTC）
            "start_time_utc": tw.start_utc.isoformat() + "Z",
            "end_time_utc": tw.end_utc.isoformat() + "Z",
            # 兼容旧字段：保留 24 小时
            "time_range_hours": 24,
        },
    }

    # ===== 1) 先执行采集 =====
    acquisition_result = await controller.run_data_acquisition(input_data)
    all_articles = acquisition_result.get("articles") or []
    all_count = int(acquisition_result.get("articles_count", len(all_articles)) or 0)

    # ===== 2) 采集后：按 (url,source) 去重，数据库已存在的直接跳过后续流程 =====
    pairs = [((a.get("url") or "").strip(), (a.get("source") or "").strip()) for a in all_articles]
    existing = query_existing_url_sources(conn, pairs)

    new_articles = []
    for a in all_articles:
        u = (a.get("url") or "").strip()
        s = (a.get("source") or "").strip()
        if not u or not s:
            continue
        if (u, s) in existing:
            continue
        new_articles.append(a)

    # 把“需要处理的文章”回填到采集结果中，后续内容处理只处理 new_articles
    acquisition_result = dict(acquisition_result)
    acquisition_result["articles"] = new_articles
    acquisition_result["articles_count"] = len(new_articles)

    # ===== 3) 再执行内容处理（关键词粗筛 → LLM 精筛 → 富化） =====
    processing_result = await controller.run_content_processing(acquisition_result)

    # ===== 4) 报告阶段（当前基本兜底，不影响入库） =====
    _ = await controller.run_report_generation(processing_result)

    content_processing = processing_result or {}
    processed_articles = content_processing.get("processed_articles") or []

    # 以本次 API 调用时间作为 fetched_at（入库时间）
    fetched_at_utc = datetime.utcnow()

    upsert_count = upsert_articles(conn, processed_articles, fetched_at_utc=fetched_at_utc)

    run_id = str(uuid.uuid4())
    run_record = {
        "run_id": run_id,
        "run_time_utc": fetched_at_utc.isoformat() + "Z",
        "window_start_utc": tw.start_utc.isoformat() + "Z",
        "window_end_utc": tw.end_utc.isoformat() + "Z",
        "articles_in": int(all_count),
        "articles_out": int(content_processing.get("articles_processed", len(processed_articles)) or 0),
        "filtered_by_keywords": int(content_processing.get("articles_filtered_by_keywords", 0) or 0),
        "filtered_by_llm": int(content_processing.get("articles_filtered_by_llm", 0) or 0),
        "failed_sources": (acquisition_result.get("failed_sources") or []) if isinstance(acquisition_result, dict) else [],

    }
    insert_pipeline_run(conn, run_record)

    return {
        "run_id": run_id,
        "run_time_utc": run_record["run_time_utc"],
        "time_window": {
            "start_local": tw.start_local.isoformat(),
            "end_local": tw.end_local.isoformat(),
            "timezone": tw.tz,
            "start_utc": run_record["window_start_utc"],
            "end_utc": run_record["window_end_utc"],
        },
        "stats": {
            "articles_in": run_record["articles_in"],
            "articles_out": run_record["articles_out"],
            "filtered_by_keywords": run_record["filtered_by_keywords"],
            "filtered_by_llm": run_record["filtered_by_llm"],
            "failed_sources": run_record["failed_sources"],
            "upserted": upsert_count,
        },
        "status": "success",
    }
