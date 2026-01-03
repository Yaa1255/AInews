# app/api/v1/pipeline.py
from __future__ import annotations

from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException
from app.schemas.pipeline import PipelineRunIn, PipelineRunOut
from app.db.sqlite import get_conn
from app.core.settings import settings
from app.services.pipeline_service import run_pipeline_and_persist

router = APIRouter(tags=["pipeline"])


def _parse_day(s: str) -> date:
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except Exception as e:
        raise ValueError(f"day 格式错误，应为 YYYY-MM-DD: {s}") from e


@router.post("/pipeline/run", response_model=PipelineRunOut)
async def run_pipeline(payload: PipelineRunIn) -> PipelineRunOut:
    # day：不传则默认今天（按东京时区含义：你前端选择“今天”时本质是“昨天08:00～今天08:00”）
    if payload.day:
        try:
            d = _parse_day(payload.day)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    else:
        # 默认：以服务器当前日期（UTC）不合适，因此这里用东京时区的“本地今天”
        from zoneinfo import ZoneInfo
        d = datetime.now(ZoneInfo(settings.timezone)).date()

    conn = get_conn(settings.sqlite_path)
    try:
        from app.db.sqlite import init_db
        init_db(conn)
        out = await run_pipeline_and_persist(
            conn=conn,
            day=d,
            max_articles_per_source=payload.max_articles_per_source,
        )
        return PipelineRunOut(**out)
    finally:
        conn.close()
