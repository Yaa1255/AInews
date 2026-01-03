# app/api/v1/dashboard.py
from __future__ import annotations

from datetime import datetime, date
from fastapi import APIRouter, HTTPException
from app.core.settings import settings
from app.db.sqlite import get_conn
from app.db.repo import query_overview, query_primary_tags_top
from app.schemas.dashboard import OverviewOut, PrimaryTagsTopOut, TimeWindowOut, TagCount
from app.services.time_window import compute_day_window

router = APIRouter(tags=["dashboard"])


def _parse_day(s: str) -> date:
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except Exception as e:
        raise ValueError(f"day 格式错误，应为 YYYY-MM-DD: {s}") from e


@router.get("/dashboard/overview", response_model=OverviewOut)
async def overview(day: str) -> OverviewOut:
    try:
        d = _parse_day(day)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    tw = compute_day_window(d, settings.timezone, settings.day_window_start_hour)

    conn = get_conn(settings.sqlite_path)
    try:
        data = query_overview(
            conn,
            window_start_utc_iso=tw.start_utc.isoformat() + "Z",
            window_end_utc_iso=tw.end_utc.isoformat() + "Z",
        )
        return OverviewOut(
            day=day,
            time_window=TimeWindowOut(
                start_local=tw.start_local.isoformat(),
                end_local=tw.end_local.isoformat(),
                timezone=tw.tz,
                start_utc=tw.start_utc.isoformat() + "Z",
                end_utc=tw.end_utc.isoformat() + "Z",
            ),
            articles_total=data["articles_total"],
            sources_count=data["sources_count"],
            last_updated=data["last_updated"],
        )
    finally:
        conn.close()


@router.get("/dashboard/tags/primary", response_model=PrimaryTagsTopOut)
async def primary_tags(day: str) -> PrimaryTagsTopOut:
    try:
        d = _parse_day(day)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    tw = compute_day_window(d, settings.timezone, settings.day_window_start_hour)

    conn = get_conn(settings.sqlite_path)
    try:
        items_raw = query_primary_tags_top(
            conn,
            window_start_utc_iso=tw.start_utc.isoformat() + "Z",
            window_end_utc_iso=tw.end_utc.isoformat() + "Z",
        )
        items = [TagCount(**x) for x in items_raw]
        return PrimaryTagsTopOut(
            day=day,
            time_window=TimeWindowOut(
                start_local=tw.start_local.isoformat(),
                end_local=tw.end_local.isoformat(),
                timezone=tw.tz,
                start_utc=tw.start_utc.isoformat() + "Z",
                end_utc=tw.end_utc.isoformat() + "Z",
            ),
            items=items,
        )
    finally:
        conn.close()
