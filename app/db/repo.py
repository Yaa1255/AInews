# app/db/repo.py
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple


@dataclass(frozen=True)
class ArticleCard:
    zh_title: str
    zh_summary: str
    primary_tags: List[str]
    secondary_tags: List[str]
    source: str
    time: str
    url: str


def _iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    return dt.isoformat() + "Z"


def upsert_articles(
    conn: sqlite3.Connection,
    articles: List[Dict[str, Any]],
    fetched_at_utc: datetime,
) -> int:
    """
    将处理后的文章落库（以 url+source 唯一）。
    返回成功 upsert 的数量（包含 insert 与 replace）。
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

        published_at = (a.get("published_at") or "").strip() or None

        c.execute(
            sql,
            (
                (a.get("url") or "").strip(),
                (a.get("source") or "").strip(),
                (a.get("title") or "").strip(),
                (a.get("summary") or "").strip(),
                (a.get("content") or "").strip(),
                published_at,              # 已是 "...Z" 的字符串也可以直接存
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
    概览卡片：
    - articles_total：窗口内文章数（以 fetched_at 作为入库时间口径）
    - sources_count
    - last_updated：窗口内最新 fetched_at
    """
    sql_total = """
    SELECT COUNT(*) AS cnt
    FROM articles
    WHERE fetched_at_utc >= ? AND fetched_at_utc < ?
    """
    sql_sources = """
    SELECT COUNT(DISTINCT source) AS cnt
    FROM articles
    WHERE fetched_at_utc >= ? AND fetched_at_utc < ?
    """
    sql_last = """
    SELECT MAX(fetched_at_utc) AS last_ts
    FROM articles
    WHERE fetched_at_utc >= ? AND fetched_at_utc < ?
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
    主标签 Top：在 SQLite 中存 json 数组，需要取出后在 Python 聚合。
    数据量通常不大（一天几十/几百条），这样做足够稳定易维护。
    """
    sql = """
    SELECT primary_tags_json
    FROM articles
    WHERE fetched_at_utc >= ? AND fetched_at_utc < ?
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
    - 时间排序：优先 published_at，否则 fetched_at
    - primary_tag/source/q 为可选过滤
    """
    where = ["fetched_at_utc >= ? AND fetched_at_utc < ?"]
    params: List[Any] = [window_start_utc_iso, window_end_utc_iso]

    if source:
        where.append("source = ?")
        params.append(source.strip())

    if q:
        where.append("(title LIKE ? OR zh_title LIKE ? OR zh_summary LIKE ?)")
        like = f"%{q.strip()}%"
        params.extend([like, like, like])

    # primary_tag：用 LIKE 在 json 文本里做包含匹配（简单可用；如需严格可改成 JSON1 扩展）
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
    ORDER BY
      COALESCE(published_at_utc, fetched_at_utc) DESC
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
