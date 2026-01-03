#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据采集 Agent：
- RSS 源：feedparser 解析
- Hacker News：Firebase API 拉取 item JSON
  - 有 text：直接用（站内帖）
  - 无 text：抓外链正文（外站）
"""

import asyncio
import logging
import re
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import feedparser
import requests

import config
from .base_agent import BaseAgent
from datetime import datetime
from typing import Optional

def _parse_iso_utc(s: Optional[str]) -> Optional[datetime]:
    """
    解析类似 '2026-01-02T23:00:00Z' / '2026-01-02T23:00:00' 的 UTC 时间字符串为 naive datetime（UTC）。
    解析失败返回 None。
    """
    if not s or not isinstance(s, str):
        return None
    t = s.strip()
    if not t:
        return None
    # 兼容末尾 Z
    if t.endswith("Z"):
        t = t[:-1]
    try:
        return datetime.fromisoformat(t)
    except Exception:
        return None


class DataAcquisitionAgent(BaseAgent):
    """数据采集Agent"""

    def __init__(self, data_sources: Optional[List[Dict[str, Any]]] = None) -> None:
        super().__init__(
            name="DataAcquisitionAgent",
            description="从Hacker News和多个RSS源采集资讯的数据采集Agent",
        )
        self.data_sources = data_sources or config.DATA_SOURCES
        self.session = requests.Session()

    # ---------------------- 工具：清理/提取 ----------------------

    def _strip_html(self, text: str) -> str:
        """轻量清理 HTML 标签，适用于 RSS summary / HN text 等字段。"""
        if not isinstance(text, str) or not text:
            return ""
        text = re.sub(r"<[^>]+>", " ", text)
        text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        text = text.replace("&quot;", '"').replace("&#39;", "'")
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _extract_rss_entry_summary(self, entry: Any) -> str:
        """从 RSS/Atom 条目中尽量提取摘要。"""
        s = getattr(entry, "summary", None) or getattr(entry, "description", None)
        if isinstance(s, str) and s.strip():
            return self._strip_html(s)

        s = getattr(entry, "subtitle", None)
        if isinstance(s, str) and s.strip():
            return self._strip_html(s)

        content = getattr(entry, "content", None)
        if isinstance(content, list) and content:
            first = content[0]
            if isinstance(first, dict):
                v = first.get("value")
                if isinstance(v, str) and v.strip():
                    return self._strip_html(v)

        return ""

    def _get_rss_entry_datetime(self, entry: Any) -> Optional[datetime]:
        """解析 RSS 条目发布时间（UTC naive datetime）"""
        time_struct = getattr(entry, "published_parsed", None) or getattr(entry, "updated_parsed", None)
        if not time_struct:
            return None
        try:
            return datetime(*time_struct[:6])
        except Exception:
            return None

    def _serialize_feedparser_entry(self, entry: Any) -> Dict[str, Any]:
        """将 feedparser entry 转为 JSON 可序列化结构"""

        def convert(value: Any) -> Any:
            if isinstance(value, dict):
                return {k: convert(v) for k, v in value.items()}
            if isinstance(value, (list, tuple)):
                return [convert(v) for v in value]
            if isinstance(value, time.struct_time):
                try:
                    return datetime(*value[:6]).isoformat() + "Z"
                except Exception:
                    return str(value)
            if isinstance(value, (str, int, float, bool)) or value is None:
                return value
            return str(value)

        try:
            return convert(dict(entry))
        except Exception:
            return {"__raw_repr__": str(entry)}

    # ---------------------- 外站正文抓取（trafilatura） ----------------------

    def _load_trafilatura(self):
        """延迟导入 trafilatura；失败打印真实原因"""
        try:
            import trafilatura  # type: ignore
            return trafilatura
        except ImportError as e:
            self.logger.warning(
                f"trafilatura 导入失败（ImportError）。请确认已安装 trafilatura 与 lxml_html_clean。错误: {e}"
            )
            return None
        except Exception as e:
            self.logger.exception(
                f"trafilatura 导入失败（非 ImportError，可能为依赖冲突/同名遮蔽）。错误: {e}"
            )
            return None

    def _fetch_article_fulltext(self, url: str) -> str:
        """抓取网页 HTML 并抽取正文，失败返回空串"""
        trafilatura = self._load_trafilatura()
        if trafilatura is None:
            return ""

        timeout = int(getattr(config, "FULLTEXT_FETCH_TIMEOUT_SECONDS", 20) or 20)

        try:
            resp = self.session.get(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; AINewsBot/1.0; +https://example.com)",
                },
                timeout=timeout,
            )
            resp.raise_for_status()
        except Exception as e:
            self.logger.debug(f"抓取网页失败: {url} - {e}")
            return ""

        try:
            text = trafilatura.extract(
                resp.text,
                include_comments=False,
                include_tables=False,
                favor_precision=True,
            )
            return (text or "").strip()
        except Exception as e:
            self.logger.debug(f"正文抽取失败: {url} - {e}")
            return ""

    # ---------------------- 主流程 ----------------------

    # agent/data_acquisition_agent.py

    from datetime import datetime, timedelta
    from typing import Dict, Any, Optional

    def _parse_iso_utc(s: Optional[str]) -> Optional[datetime]:
        if not s or not isinstance(s, str):
            return None
        t = s.strip()
        if not t:
            return None
        # 兼容形如 2026-01-03T00:00:00Z
        if t.endswith("Z"):
            t = t[:-1]
        try:
            return datetime.fromisoformat(t)
        except Exception:
            return None

    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行数据采集（支持指定 UTC 窗口）"""
        await self.initialize()

        config_data = input_data.get("config", {}) or {}

        time_range_hours = int(config_data.get("time_range_hours", 24))
        max_per_source = int(config_data.get("max_articles_per_source", 50))

        # ✅ 新增：允许外部指定窗口（UTC ISO）
        end_time_utc = _parse_iso_utc(config_data.get("end_time_utc"))
        start_time_utc = _parse_iso_utc(config_data.get("start_time_utc"))

        now = end_time_utc or datetime.utcnow()
        cutoff = start_time_utc or (now - timedelta(hours=time_range_hours))

        self.logger.info(
            "开始数据采集，窗口：%s ～ %s（UTC），单源最多 %s 条",
            cutoff.isoformat() + "Z",
            now.isoformat() + "Z",
            max_per_source,
        )

        all_articles = []
        failed_sources = []

        tasks = [
            asyncio.to_thread(self._fetch_single_source, source, cutoff, max_per_source)
            for source in self.data_sources
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for source, result in zip(self.data_sources, results):
            name = source.get("name", "unknown")
            if isinstance(result, Exception):
                self.logger.error("采集数据源失败: %s - %s", name, result, exc_info=True)
                failed_sources.append(name)
                continue

            source_articles, error = result
            if error:
                self.logger.error("采集数据源失败: %s - %s", name, error, exc_info=False)
                failed_sources.append(name)
                continue

            all_articles.extend(source_articles)

        self.logger.info(
            "数据采集完成，共获取 %s 篇文章，失败数据源数量: %s",
            len(all_articles),
            len(failed_sources),
        )

        return {
            "status": "completed",
            "time_range_hours": time_range_hours,
            "articles_count": len(all_articles),
            "articles": all_articles,
            "failed_sources": failed_sources,
            "time_window": {
                "start": cutoff.isoformat() + "Z",
                "end": now.isoformat() + "Z",
            },
        }

    def _fetch_single_source(
        self,
        source: Dict[str, Any],
        cutoff: datetime,
        max_per_source: int,
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """采集单个数据源"""
        name = source.get("name", "unknown")
        source_type = source.get("type")
        self.logger.info(f"采集数据源: {name} ({source_type})")

        try:
            if source_type == "rss":
                articles = self._fetch_rss_source(source, cutoff, max_per_source)
            elif source_type == "api" and source.get("api_type") == "firebase":
                articles = self._fetch_hacker_news(source, cutoff, max_per_source)
            else:
                return [], f"未知的数据源类型: {source_type}"
            self.logger.info(f"数据源 {name} 采集完成，获取 {len(articles)} 篇文章")
            return articles, None
        except Exception as e:
            logging.exception(f"采集数据源 {name} 发生异常")
            return [], str(e)

    # ---------------------- RSS 采集 ----------------------

    def _fetch_rss_source(
        self,
        source: Dict[str, Any],
        cutoff: datetime,
        max_per_source: int,
    ) -> List[Dict[str, Any]]:
        url = source.get("url")
        name = source.get("name", "unknown")

        self.logger.debug(f"请求RSS源: {name} - {url}")
        try:
            resp = self.session.get(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; AINewsBot/1.0; +https://example.com)",
                },
                timeout=15,
            )
            resp.raise_for_status()
        except Exception as e:
            self.logger.error(f"请求RSS源 {name} 失败: {e}")
            return []

        feed = feedparser.parse(resp.text)
        entries = getattr(feed, "entries", [])

        bozo = getattr(feed, "bozo", 0)
        if bozo:
            self.logger.warning(
                f"RSS源 {name} 解析存在异常 bozo={bozo}, exception={getattr(feed, 'bozo_exception', None)}"
            )

        articles: List[Dict[str, Any]] = []

        for entry in entries:
            published_at = self._get_rss_entry_datetime(entry)
            if published_at and published_at < cutoff:
                continue

            raw_entry = self._serialize_feedparser_entry(entry)

            title = getattr(entry, "title", "") or ""
            link = getattr(entry, "link", "") or ""
            summary = self._extract_rss_entry_summary(entry)

            # RSS 是否抓正文：这里保持你现有策略（只要你愿意也可在此处加“summary为空抓正文”）
            # 目前不强制抓全文，避免对所有 RSS 站点造成大量请求。
            content = ""

            article = {
                "title": title,
                "url": link,
                "summary": summary,
                "content": content,
                "published_at": published_at.isoformat() + "Z" if published_at else None,
                "source": name,
                "source_type": "rss",
                "raw_rss_entry": raw_entry,
            }
            articles.append(article)

            if len(articles) >= max_per_source:
                break

        return articles

    # ---------------------- Hacker News 采集（新策略） ----------------------

    def _fetch_hacker_news(
        self,
        source: Dict[str, Any],
        cutoff: datetime,
        max_per_source: int,
    ) -> List[Dict[str, Any]]:
        """从 Hacker News Firebase API 获取内容（新策略）

        策略：
        - 先用 Firebase API 获取 item 原始 JSON
        - 若 item.text 有内容（Ask/Show 等站内帖），直接使用 text（去 HTML 后）作为 summary/content，不抓外站
        - 若 item.text 为空（大多数外链 story），再抓取 data.url 对应外站网页正文抽取为 content
        """
        base_url = source.get("url", "https://hacker-news.firebaseio.com/v0/").rstrip("/")
        name = source.get("name", "Hacker News")

        top_stories_url = f"{base_url}/topstories.json"
        self.logger.debug(f"请求 Hacker News top stories: {top_stories_url}")

        resp = self.session.get(top_stories_url, timeout=15)
        resp.raise_for_status()

        # 多取一些，再按时间窗口过滤（topstories 不保证按时间排序）
        story_ids = (resp.json() or [])[: max_per_source * 5]
        articles: List[Dict[str, Any]] = []

        for story_id in story_ids:
            item_url = f"{base_url}/item/{story_id}.json"
            try:
                item_resp = self.session.get(item_url, timeout=10)
            except Exception as e:
                self.logger.debug(f"HN item 请求异常: id={story_id} err={e}")
                continue

            if item_resp.status_code != 200:
                continue

            data = item_resp.json() or {}

            # 只保留 story（过滤 job / poll 等）
            if data.get("type") != "story":
                continue

            unix_time = data.get("time")
            if not unix_time:
                continue

            story_time = datetime.utcfromtimestamp(unix_time)
            if story_time < cutoff:
                continue

            title = data.get("title", "") or ""

            # 站内正文（Ask/Show 等）通常在 text 字段（HTML）
            hn_text_html = data.get("text", "") or ""
            hn_text = self._strip_html(hn_text_html) if hn_text_html else ""

            # 外链 story 的 URL；Ask HN 往往没有 url（此时回落到 HN item 页）
            url = data.get("url") or f"https://news.ycombinator.com/item?id={story_id}"

            # summary：站内帖用 text；外链保持为空（不再用“标题+链接”伪摘要）
            summary = hn_text

            # content：
            # - 若 hn_text 存在：直接用（不抓外站）
            # - 若 hn_text 为空：仅当 data.url 存在（外链）时抓外站正文
            content = hn_text
            if not content:
                external_url = data.get("url")  # 只有真正外链才抓
                if external_url:
                    content = self._fetch_article_fulltext(external_url)
                else:
                    content = ""

            article = {
                "title": title,
                "url": url,
                "summary": summary,
                "content": content,
                "published_at": story_time.isoformat() + "Z",
                "score": data.get("score", 0),
                "source": name,
                "source_type": "api",
                # 额外HN元信息（方便排查）
                "hn_item_id": story_id,
                "hn_by": data.get("by", ""),
                "hn_descendants": data.get("descendants", 0),
            }

            articles.append(article)

            if len(articles) >= max_per_source:
                break

        return articles
