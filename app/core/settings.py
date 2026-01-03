# app/core/settings.py
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AppSettings:
    app_name: str = "AI 资讯后端"
    api_prefix: str = "/api/v1"

    # 时区与“按天窗口”定义（08:00～次日 08:00）
    timezone: str = "Asia/Shanghai"
    day_window_start_hour: int = 8

    # SQLite 文件路径
    sqlite_path: str = "outputs/ai_news.sqlite3"


settings = AppSettings()
