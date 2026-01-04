# app/services/time_window.py
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class TimeWindow:
    start_utc: datetime
    end_utc: datetime
    start_local: datetime
    end_local: datetime
    tz: str


def compute_day_window(
    day: date,
    tz_name: str,
    start_hour: int,
) -> TimeWindow:
    """
    计算“day 作为窗口结束日”的窗口（北京时间口径）：
      day-1 08:00（本地） ～ day 08:00（本地）

    例如 day=2026-01-04, start_hour=8：
      2026-01-03 08:00 ～ 2026-01-04 08:00（Asia/Shanghai）
    """
    tz = ZoneInfo(tz_name)

    end_local = datetime.combine(day, time(hour=start_hour, minute=0, second=0), tzinfo=tz)
    start_local = end_local - timedelta(days=1)

    start_utc = start_local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
    end_utc = end_local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)

    return TimeWindow(
        start_utc=start_utc,
        end_utc=end_utc,
        start_local=start_local,
        end_local=end_local,
        tz=tz_name,
    )

BJ_TZ_NAME = "Asia/Shanghai"
BJ_START_HOUR = 8


def resolve_day_beijing(day_str: str | None) -> date:
    """
    day_str: 'YYYY-MM-DD' 或 None
    None 时以北京时间的“今天”为准（不是服务器本地时间，也不是东京时间）。
    """
    if day_str:
        return date.fromisoformat(day_str)
    return datetime.now(ZoneInfo(BJ_TZ_NAME)).date()


def compute_beijing_window(day_str: str | None, start_hour: int = BJ_START_HOUR) -> TimeWindow:
    """
    北京时间窗口：当天 08:00 ～ 次日 08:00
    """
    return compute_day_window(
        day=resolve_day_beijing(day_str),
        tz_name=BJ_TZ_NAME,
        start_hour=start_hour,
    )
def compute_beijing_window(
    day: date,
    tz_name: str,
    start_hour: int,
) -> TimeWindow:
    """
    计算“day 作为窗口结束日”的窗口：
      day-1 08:00（本地） ～ day 08:00（本地）
    并同时返回 UTC 时间。
    """
    tz = ZoneInfo(tz_name)

    end_local = datetime.combine(day, time(hour=start_hour, minute=0, second=0), tzinfo=tz)
    start_local = end_local - timedelta(days=1)

    start_utc = start_local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
    end_utc = end_local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)

    return TimeWindow(
        start_utc=start_utc,
        end_utc=end_utc,
        start_local=start_local,
        end_local=end_local,
        tz=tz_name,
    )
