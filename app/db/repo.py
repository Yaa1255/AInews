# app/db/repo.py
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from email.utils import parsedate_to_datetime


@dataclass(frozen=True)
class ArticleCard:
    zh_title: str
    zh_summary: str
    primary_tags: List[str]
    secondary_tags: List[str]
    source: str
    time: str
    url: str


# 统一“事件时间”口径：published_at 优先，否则 fetched_at
EVENT_TIME_SQL = "COALESCE(published_at_utc, fetched_at_utc)"


def _iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    # 保持与现有库中字符串比较一致：ISO + Z
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _normalize_utc_iso_z(s: Optional[str]) -> Optional[str]:
    """
    将输入时间字符串尽量规范化成 UTC ISO8601（...Z）。
    - 支持 ISO 字符串（含 Z / 含偏移 / 不含偏移）
    - 支持 RFC2822（RSS 常见 pubDate）
    - 无法解析则返回 None（会自动回退到 fetched_at）
    注意：若字符串没有时区信息，会按 UTC 处理（不做本地时区猜测，避免误差扩大）。
    """
    if not s:
        return None
    raw = str(s).strip()
    if not raw:
        return None

    # 1) 处理常见 ISO：把 Z 替换成 +00:00 便于 fromisoformat
    try:
        iso_in = raw.replace("Z", "+00:00") if raw.endswith("Z") else raw
        dt = datetime.fromisoformat(iso_in)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    except Exception:
        pass

    # 2) 处理 RSS pubDate / RFC2822
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    except Exception:
        return None


def upsert_articles(
    conn: sqlite3.Connection,
    articles: List[Dict[str, Any]],
    fetched_at_utc: datetime,
) -> int:
    """
    将处理后的文章落库（以 url+source 唯一）。
    返回成功 upsert 的数量（包含 insert 与 update）。
    """
    sql = """
    INSERT INTO articles (
      url, source, title, summary, content,
      published_at_utc, fetched_at_utc,
      zh_title, zh_summary,
      primary_tags_json, secondary_tags_json,
      raw_json
    )
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(url, source) DO UPDATE SET
      title=excluded.title,
      summary=excluded.summary,
      content=excluded.content,
      published_at_utc=excluded.published_at_utc,
      fetched_at_utc=excluded.fetched_at_utc,
      zh_title=excluded.zh_title,
      zh_summary=excluded.zh_summary,
      primary_tags_json=excluded.primary_tags_json,
      secondary_tags_json=excluded.secondary_tags_json,
      raw_json=excluded.raw_json
    """
    c = conn.cursor()
    count = 0

    fetched_iso = _iso(fetched_at_utc)

    for a in articles:
        classification = (a.get("classification_result") or {}) if isinstance(a, dict) else {}
        primary_tags = classification.get("primary_tags") or []
        secondary_tags = classification.get("secondary_tags") or []
        zh_title = (classification.get("zh_title") or a.get("title") or "").strip()
        zh_summary = (classification.get("zh_summary") or "").strip()

        # 输入可能是 ISO/RSS/也可能已经是 "...Z"
        published_raw = (a.get("published_at") or "").strip() or None
        published_iso = _normalize_utc_iso_z(published_raw) if published_raw else None

        c.execute(
            sql,
            (
                (a.get("url") or "").strip(),
                (a.get("source") or "").strip(),
                (a.get("title") or "").strip(),
                (a.get("summary") or "").strip(),
                (a.get("content") or "").strip(),
                published_iso,   # 统一存 UTC ISO(...Z)，解析失败则为 None
                fetched_iso,
                zh_title,
                zh_summary,
                json.dumps(primary_tags, ensure_ascii=False),
                json.dumps(secondary_tags, ensure_ascii=False),
                json.dumps(a, ensure_ascii=False),
            ),
        )
        count += 1

    conn.commit()
    return count


def insert_pipeline_run(
    conn: sqlite3.Connection,
    run: Dict[str, Any],
) -> None:
    sql = """
    INSERT INTO pipeline_runs (
      run_id, run_time_utc, window_start_utc, window_end_utc,
      articles_in, articles_out, filtered_by_keywords, filtered_by_llm,
      failed_sources_json
    )
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    conn.execute(
        sql,
        (
            run["run_id"],
            run["run_time_utc"],
            run["window_start_utc"],
            run["window_end_utc"],
            int(run["articles_in"]),
            int(run["articles_out"]),
            int(run["filtered_by_keywords"]),
            int(run["filtered_by_llm"]),
            json.dumps(run.get("failed_sources", []), ensure_ascii=False),
        ),
    )
    conn.commit()


def query_overview(
    conn: sqlite3.Connection,
    window_start_utc_iso: str,
    window_end_utc_iso: str,
) -> Dict[str, Any]:
    """
    概览卡片（与列表同口径）：
    - articles_total：窗口内文章数（published_at 优先，否则 fetched_at）
    - sources_count：窗口内涉及来源数
    - last_updated：窗口内最新 fetched_at（用于“最后更新时间”口径）
    """
    sql_total = f"""
    SELECT COUNT(*) AS cnt
    FROM articles
    WHERE {EVENT_TIME_SQL} >= ? AND {EVENT_TIME_SQL} < ?
    """
    sql_sources = f"""
    SELECT COUNT(DISTINCT source) AS cnt
    FROM articles
    WHERE {EVENT_TIME_SQL} >= ? AND {EVENT_TIME_SQL} < ?
    """
    # last_updated 仍用 fetched_at（但只统计属于该窗口的记录）
    sql_last = f"""
    SELECT MAX(fetched_at_utc) AS last_ts
    FROM articles
    WHERE {EVENT_TIME_SQL} >= ? AND {EVENT_TIME_SQL} < ?
    """

    total = conn.execute(sql_total, (window_start_utc_iso, window_end_utc_iso)).fetchone()["cnt"]
    sources = conn.execute(sql_sources, (window_start_utc_iso, window_end_utc_iso)).fetchone()["cnt"]
    last_ts = conn.execute(sql_last, (window_start_utc_iso, window_end_utc_iso)).fetchone()["last_ts"]

    return {
        "articles_total": int(total),
        "sources_count": int(sources),
        "last_updated": last_ts or "",
    }


def query_primary_tags_top(
    conn: sqlite3.Connection,
    window_start_utc_iso: str,
    window_end_utc_iso: str,
) -> List[Dict[str, Any]]:
    """
    主标签 Top：窗口过滤口径与列表一致（published_at 优先，否则 fetched_at）。
    """
    sql = f"""
    SELECT primary_tags_json
    FROM articles
    WHERE {EVENT_TIME_SQL} >= ? AND {EVENT_TIME_SQL} < ?
    """
    rows = conn.execute(sql, (window_start_utc_iso, window_end_utc_iso)).fetchall()

    counter: Dict[str, int] = {}
    for r in rows:
        try:
            tags = json.loads(r["primary_tags_json"]) or []
        except Exception:
            tags = []
        if not isinstance(tags, list):
            continue
        for t in tags:
            if not isinstance(t, str) or not t.strip():
                continue
            counter[t] = counter.get(t, 0) + 1

    out = [{"tag": k, "count": v} for k, v in counter.items()]
    out.sort(key=lambda x: x["count"], reverse=True)
    return out


def query_articles(
    conn: sqlite3.Connection,
    window_start_utc_iso: str,
    window_end_utc_iso: str,
    primary_tag: Optional[str],
    source: Optional[str],
    q: Optional[str],
    page: int,
    page_size: int,
) -> Tuple[int, List[ArticleCard]]:
    """
    列表查询：
    - 窗口过滤：published_at 优先，否则 fetched_at（与概览/标签一致）
    - 时间排序：同上
    - primary_tag/source/q 为可选过滤
    """
    where = [f"{EVENT_TIME_SQL} >= ? AND {EVENT_TIME_SQL} < ?"]
    params: List[Any] = [window_start_utc_iso, window_end_utc_iso]

    if source:
        where.append("source = ?")
        params.append(source.strip())

    if q:
        where.append("(title LIKE ? OR zh_title LIKE ? OR zh_summary LIKE ?)")
        like = f"%{q.strip()}%"
        params.extend([like, like, like])

    # primary_tag：用 LIKE 在 json 文本里做包含匹配（简单可用）
    if primary_tag:
        where.append("primary_tags_json LIKE ?")
        params.append(f"%{primary_tag.strip()}%")

    where_sql = " AND ".join(where)

    sql_count = f"SELECT COUNT(*) AS cnt FROM articles WHERE {where_sql}"
    total = conn.execute(sql_count, params).fetchone()["cnt"]

    offset = max(page - 1, 0) * page_size
    sql = f"""
    SELECT
      url, source, zh_title, zh_summary,
      primary_tags_json, secondary_tags_json,
      published_at_utc, fetched_at_utc
    FROM articles
    WHERE {where_sql}
    ORDER BY {EVENT_TIME_SQL} DESC
    LIMIT ? OFFSET ?
    """
    rows = conn.execute(sql, params + [page_size, offset]).fetchall()

    items: List[ArticleCard] = []
    for r in rows:
        try:
            primary = json.loads(r["primary_tags_json"]) or []
        except Exception:
            primary = []
        try:
            secondary = json.loads(r["secondary_tags_json"]) or []
        except Exception:
            secondary = []

        published = (r["published_at_utc"] or "").strip()
        fetched = (r["fetched_at_utc"] or "").strip()

        # 前端显示时间：仍按方案A（published 优先，否则 fetched）
        time_str = published if published else fetched

        items.append(
            ArticleCard(
                zh_title=r["zh_title"] or "",
                zh_summary=r["zh_summary"] or "",
                primary_tags=[t for t in primary if isinstance(t, str)],
                secondary_tags=[t for t in secondary if isinstance(t, str)],
                source=r["source"] or "",
                time=time_str,
                url=r["url"] or "",
            )
        )

    return int(total), items


def query_existing_url_sources(
    conn: sqlite3.Connection,
    pairs: List[Tuple[str, str]],
) -> set[Tuple[str, str]]:
    """
    批量判断哪些 (url, source) 已存在于 articles 表中。
    注意：SQLite 不方便直接 (url,source) IN (...)，用 OR 拼接即可（每次采集量通常不大，几十/几百条足够）。
    """
    cleaned: List[Tuple[str, str]] = []
    seen = set()

    for url, source in pairs:
        u = (url or "").strip()
        s = (source or "").strip()
        if not u or not s:
            continue
        key = (u, s)
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(key)

    if not cleaned:
        return set()

    where = " OR ".join(["(url = ? AND source = ?)"] * len(cleaned))
    sql = f"SELECT url, source FROM articles WHERE {where}"

    params: List[Any] = []
    for u, s in cleaned:
        params.extend([u, s])

    rows = conn.execute(sql, params).fetchall()
    return {(r["url"], r["source"]) for r in rows}
