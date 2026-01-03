# app/schemas/pipeline.py
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class PipelineRunIn(BaseModel):
    day: Optional[str] = Field(default=None, description="YYYY-MM-DD，不传则默认取今天对应窗口")
    max_articles_per_source: int = Field(default=100, ge=1, le=500)


class PipelineRunOut(BaseModel):
    run_id: str
    run_time_utc: str
    time_window: Dict[str, Any]
    stats: Dict[str, Any]
    status: str
