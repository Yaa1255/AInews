# app/schemas/article.py
from __future__ import annotations

from typing import List
from pydantic import BaseModel, Field


class ArticleCardOut(BaseModel):
    zh_title: str
    zh_summary: str
    primary_tags: List[str]
    secondary_tags: List[str]
    source: str
    time: str
    url: str


class ArticleListOut(BaseModel):
    day: str
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=200)
    items: List[ArticleCardOut]
