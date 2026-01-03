# app/db/sqlite.py
from __future__ import annotations

import os
import sqlite3
from typing import Iterator, Optional


SCHEMA_SQL = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS pipeline_runs (
  run_id TEXT PRIMARY KEY,
  run_time_utc TEXT NOT NULL,
  window_start_utc TEXT NOT NULL,
  window_end_utc TEXT NOT NULL,
  articles_in INTEGER NOT NULL,
  articles_out INTEGER NOT NULL,
  filtered_by_keywords INTEGER NOT NULL,
  filtered_by_llm INTEGER NOT NULL,
  failed_sources_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS articles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  url TEXT NOT NULL,
  source TEXT NOT NULL,

  title TEXT NOT NULL,
  summary TEXT NOT NULL,
  content TEXT NOT NULL,

  published_at_utc TEXT,
  fetched_at_utc TEXT NOT NULL,

  zh_title TEXT NOT NULL,
  zh_summary TEXT NOT NULL,

  primary_tags_json TEXT NOT NULL,
  secondary_tags_json TEXT NOT NULL,

  raw_json TEXT NOT NULL,

  UNIQUE(url, source)
);

CREATE INDEX IF NOT EXISTS idx_articles_time ON articles(published_at_utc, fetched_at_utc);
CREATE INDEX IF NOT EXISTS idx_articles_source ON articles(source);
"""


def ensure_parent_dir(db_path: str) -> None:
    parent = os.path.dirname(db_path)
    if parent:
        os.makedirs(parent, exist_ok=True)


def get_conn(db_path: str) -> sqlite3.Connection:
    ensure_parent_dir(db_path)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_SQL)
    conn.commit()
