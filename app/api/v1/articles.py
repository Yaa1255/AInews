# app/api/v1/articles.py
from __future__ import annotations

from datetime import datetime, date
from fastapi import APIRouter, HTTPException, Query
from app.core.settings import settings
from app.db.sqlite import get_conn
from app.db.repo import query_articles
from app.schemas.article import ArticleListOut, ArticleCardOut
from app.services.time_window import compute_day_window

router = APIRouter(tags=["articles"])


def _parse_day(s: str) -> date:
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except Exception as e:
        raise ValueError(f"day 格式错误，应为 YYYY-MM-DD: {s}") from e


@router.get("/articles", response_model=ArticleListOut)
async def list_articles(
    day: str,
    primary_tag: str | None = None,
    source: str | None = None,
    q: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
) -> ArticleListOut:
    try:
        d = _parse_day(day)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    tw = compute_day_window(d, settings.timezone, settings.day_window_start_hour)

    conn = get_conn(settings.sqlite_path)
    try:
        total, items = query_articles(
            conn=conn,
            window_start_utc_iso=tw.start_utc.isoformat() + "Z",
            window_end_utc_iso=tw.end_utc.isoformat() + "Z",
            primary_tag=primary_tag,
            source=source,
            q=q,
            page=page,
            page_size=page_size,
        )
        return ArticleListOut(
            day=day,
            total=total,
            page=page,
            page_size=page_size,
            items=[ArticleCardOut(**i.__dict__) for i in items],
        )
    finally:
        conn.close()
