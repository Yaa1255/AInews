# app/services/pipeline_service.py
from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Dict, Optional

from app.core.settings import settings
from app.services.time_window import compute_day_window
from app.db.repo import insert_pipeline_run, upsert_articles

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
    针对 day 对应窗口（08:00～08:00）跑一次流水线，并落库。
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

    result = await controller.process(input_data)

    content_processing = result.get("content_processing") or {}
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
        "articles_in": int((result.get("data_acquisition") or {}).get("articles_count", 0) or 0),
        "articles_out": int(content_processing.get("articles_processed", len(processed_articles)) or 0),
        "filtered_by_keywords": int(content_processing.get("articles_filtered_by_keywords", 0) or 0),
        "filtered_by_llm": int(content_processing.get("articles_filtered_by_llm", 0) or 0),
        "failed_sources": (result.get("data_acquisition") or {}).get("failed_sources", []) or [],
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
        "status": result.get("status", "unknown"),
    }
