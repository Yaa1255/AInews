# app/schemas/dashboard.py
from __future__ import annotations

from typing import List
from pydantic import BaseModel, Field


class TimeWindowOut(BaseModel):
    start_local: str
    end_local: str
    timezone: str
    start_utc: str
    end_utc: str


class OverviewOut(BaseModel):
    day: str
    time_window: TimeWindowOut
    articles_total: int
    sources_count: int
    last_updated: str


class TagCount(BaseModel):
    tag: str
    count: int = Field(ge=0)


class PrimaryTagsTopOut(BaseModel):
    day: str
    time_window: TimeWindowOut
    items: List[TagCount]
