#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""数据采集Agent

负责从多个数据源（Hacker News API + 各类RSS源）中获取最近一定时间范围内的AI相关资讯。
数据源配置复用 `config.DATA_SOURCES`，数据结构与传统MVP版本保持兼容，便于后续内容处理和摘要生成。
"""

import asyncio
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import feedparser
import requests
import logging

import config
from .base_agent import BaseAgent


class DataAcquisitionAgent(BaseAgent):
    """数据采集Agent

    主要职责：
    - 根据 `config.DATA_SOURCES` 中的配置，从图片中列出的各数据源拉取内容
    - 支持两类数据源：
      - `Hacker News`：通过 Firebase API 获取
      - 其他博客：通过 RSS(feedparser) 获取
    - 按输入配置的时间范围（默认24小时）筛选文章
    - 返回统一结构的数据，供后续筛选、分类、摘要等Agent使用
    """

    def __init__(self, data_sources: Optional[List[Dict[str, Any]]] = None) -> None:
        super().__init__(
            name="DataAcquisitionAgent",
            description="从Hacker News和多个RSS源采集AI资讯的数据采集Agent",
        )
        self.data_sources = data_sources or config.DATA_SOURCES
        self.session = requests.Session()

    def _is_ai_related(self, title: str, summary: str = "") -> bool:
        """判断一条内容是否与AI相关

        当前逻辑：
        - 使用 `config.AI_RELATED_KEYWORDS` 进行关键词匹配
        - 在标题和摘要中查找任意一个关键词即可
        后续如果需要更精细的分类，可以在这里扩展，而不影响调用方。
        """
        text = f"{title} {summary}".lower()
        for kw in getattr(config, "AI_RELATED_KEYWORDS", []):
            if kw.lower() in text:
                return True
        return False

    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行数据采集

        Args:
            input_data: 上游传入的配置数据，约定结构示例：
                {
                    "task_type": "daily_update",
                    "timestamp": "...",
                    "config": {
                        "time_range_hours": 24,
                        "max_articles_per_source": 50
                    }
                }
        Returns:
            包含采集结果的字典：
                {
                    "status": "completed",
                    "time_range_hours": 24,
                    "articles_count": 12,
                    "articles": [ ... ],
                    "failed_sources": [ ... ],
                    "time_window": {"start": "...", "end": "..."}
                }
        """
        await self.initialize()

        config_data = input_data.get("config", {}) or {}
        time_range_hours = int(config_data.get("time_range_hours", 24))
        max_per_source = int(config_data.get("max_articles_per_source", 50))

        # 统一使用UTC时间窗口，便于后续处理
        now = datetime.utcnow()
        cutoff = now - timedelta(hours=time_range_hours)

        self.logger.info(
            f"开始数据采集，窗口：最近 {time_range_hours} 小时，单源最多 {max_per_source} 条"
        )

        all_articles: List[Dict[str, Any]] = []
        failed_sources: List[str] = []

        # 为了不阻塞事件循环，将同步网络请求放到线程池中执行
        tasks = [
            asyncio.to_thread(
                self._fetch_single_source,
                source,
                cutoff,
                max_per_source,
            )
            for source in self.data_sources
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for source, result in zip(self.data_sources, results):
            if isinstance(result, Exception):
                self.logger.error(
                    f"采集数据源失败: {source.get('name')} - {result}", exc_info=True
                )
                failed_sources.append(source.get("name", "unknown"))
                continue

            source_articles, error = result
            if error:
                self.logger.error(
                    f"采集数据源失败: {source.get('name')} - {error}", exc_info=False
                )
                failed_sources.append(source.get("name", "unknown"))
                continue

            all_articles.extend(source_articles)

        self.logger.info(
            f"数据采集完成，共获取 {len(all_articles)} 篇文章，失败数据源数量: {len(failed_sources)}"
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

    # ---------------------- 内部实现 ----------------------

    def _fetch_single_source(
        self,
        source: Dict[str, Any],
        cutoff: datetime,
        max_per_source: int,
    ) -> (List[Dict[str, Any]], Optional[str]):
        """采集单个数据源

        返回 (articles, error)，其中 error 为错误信息字符串或 None
        """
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

    def _fetch_rss_source(
        self,
        source: Dict[str, Any],
        cutoff: datetime,
        max_per_source: int,
    ) -> List[Dict[str, Any]]:
        """采集RSS数据源

        支持的源（来自配置/图片）：
        - OpenAI Blog: https://openai.com/news/rss
        - Google AI Blog: https://blog.google/technology/ai/rss/
        - Anthropic Engineering: https://raw.githubusercontent.com/anthropics/anthropic-rss/main/engineering.xml
        - Hugging Face Blog: https://huggingface.co/blog/rss
        - MIT Technology Review (AI): https://www.technologyreview.com/topics/artificial-intelligence/feed/
        - TechCrunch: https://techcrunch.com/feed/
        """
        url = source.get("url")
        name = source.get("name", "unknown")

        # 这里不用 feedparser 直接拉取URL，而是先用 requests
        # 这样可以复用与 Hacker News 相同的网络配置/证书/代理，避免某些环境下urllib无法访问的问题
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
        self.logger.info(
            f"RSS源 {name} HTTP状态: {resp.status_code}, 解析到 {len(entries)} 条entries"
        )

        articles: List[Dict[str, Any]] = []

        for entry in entries:
            published_at = self._get_rss_entry_datetime(entry)
            if published_at and published_at < cutoff:
                # 超出时间窗口，直接跳过
                continue

            # 序列化 feedparser 条目，尽量保留“最初的 RSS 内容”的所有字段，供后续调试使用
            raw_entry = self._serialize_feedparser_entry(entry)

            # 有些源可能没有时间信息，这里选择保留（由后续阶段决定是否使用）
            article = {
                "title": getattr(entry, "title", ""),
                "url": getattr(entry, "link", ""),
                "summary": getattr(entry, "summary", ""),
                "published_at": published_at.isoformat() + "Z" if published_at else None,
                "source": name,
                "source_type": "rss",
                # 保留原始 RSS 条目内容（已转换为可 JSON 序列化的结构）
                "raw_rss_entry": raw_entry,
            }
            articles.append(article)

            if len(articles) >= max_per_source:
                break

        return articles

    def _serialize_feedparser_entry(self, entry: Any) -> Dict[str, Any]:
        """将 feedparser 条目转换为可 JSON 序列化的结构，尽量保留所有字段

        - dict / list / tuple: 递归展开
        - time.struct_time: 转为 ISO8601 字符串，避免 json.dumps 报错
        - 其他无法直接序列化的类型：使用字符串形式保留
        """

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
            # FeedParserDict 是 dict 的子类，直接 dict(entry) 即可
            return convert(dict(entry))
        except Exception:
            return {"__raw_repr__": str(entry)}

    def _get_rss_entry_datetime(self, entry: Any) -> Optional[datetime]:
        """从RSS条目中解析发布时间"""
        time_struct = getattr(entry, "published_parsed", None) or getattr(
            entry, "updated_parsed", None
        )
        if not time_struct:
            return None

        try:
            # feedparser 的时间为 time.struct_time，这里只取前6位构造 naive datetime
            return datetime(*time_struct[:6])
        except Exception:
            return None

    def _fetch_hacker_news(
        self,
        source: Dict[str, Any],
        cutoff: datetime,
        max_per_source: int,
    ) -> List[Dict[str, Any]]:
        """从 Hacker News Firebase API 获取内容

        对应图片中的配置：
        - 名称: Hacker News
        - 类型: API
        - URL/API: https://hacker-news.firebaseio.com/v0/
        - 采集方式: Firebase API
        """
        base_url = source.get("url", "https://hacker-news.firebaseio.com/v0/").rstrip("/")
        top_stories_url = f"{base_url}/topstories.json"

        self.logger.debug(f"请求 Hacker News top stories: {top_stories_url}")
        resp = self.session.get(top_stories_url, timeout=15)
        resp.raise_for_status()

        # 多取一些，再按时间窗口过滤
        story_ids = resp.json()[: max_per_source * 2]
        articles: List[Dict[str, Any]] = []

        for story_id in story_ids:
            item_url = f"{base_url}/item/{story_id}.json"
            item_resp = self.session.get(item_url, timeout=10)
            if item_resp.status_code != 200:
                continue

            data = item_resp.json() or {}

            # 只保留正常的 story 类型内容，过滤 job / poll 等
            if data.get("type") != "story":
                continue

            unix_time = data.get("time")
            if not unix_time:
                continue

            story_time = datetime.utcfromtimestamp(unix_time)
            if story_time < cutoff:
                # 已经早于时间窗口，可以提前结束循环
                continue

            title = data.get("title", "")
            summary = data.get("text", "") or ""

            article = {
                "title": title,
                "url": data.get(
                    "url", f"https://news.ycombinator.com/item?id={story_id}"
                ),
                "summary": summary,
                "published_at": story_time.isoformat() + "Z",
                "score": data.get("score", 0),
                "source": source.get("name", "Hacker News"),
                "source_type": "api",
            }
            articles.append(article)

            if len(articles) >= max_per_source:
                break

        return articles