#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试脚本：数据采集 + 筛选 +（可选）标签化/中文摘要 全流程 + 输出报告（含示例文章全量输出）

使用方式（在项目根目录运行）：

    python test_full_pipeline_report.py

脚本会：
- 调用 ControllerAgent 跑完整流水线（采集 -> 关键词筛 -> LLM 精筛 -> 分类 -> 摘要）
- 若存在 ClassificationAgent，则注册它用于标签/本土化标题/中文摘要
- 在终端打印处理统计、文章列表、示例文章（前 5 篇“全量字段”输出）并把整份报告保存到 outputs/result_YYYYMMDD_HHMMSS.txt
"""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional


def utc_now_iso() -> str:
    return datetime.utcnow().isoformat() + "Z"


def safe_get(d: Dict[str, Any], path: str, default=None):
    """用 'a.b.c' 取嵌套字段"""
    cur = d
    for k in path.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur


def pretty_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=False)


async def run_full_pipeline(config: Optional[Dict[str, Any]] = None) -> None:
    # 这里按你项目日志推断：包名是 agent（不是 agents）
    from agents.controller_agent import ControllerAgent

    controller = ControllerAgent()

    # 尝试注册富化层（标签/本土化标题/中文摘要）
    classification_registered = False
    reg_error = ""
    try:
        from agents.classification_agent import ClassificationAgent  # 若你的项目有这个类

        await controller.register_agent(ClassificationAgent(), "classification")
        classification_registered = True
    except Exception as e:
        classification_registered = False
        reg_error = str(e)

    # 用于同时打印到终端并累积输出内容，后续写入文件
    output_lines = []

    def log(line: str = "") -> None:
        output_lines.append(line)
        print(line)

    def save_output_to_file() -> None:
        """将本次运行的输出结果写入带时间戳的文件"""
        timestamp_str = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        output_dir = Path("outputs")
        output_dir.mkdir(exist_ok=True)
        file_path = output_dir / f"result_{timestamp_str}.txt"
        file_path.write_text("\n".join(output_lines), encoding="utf-8")
        print(f"\n结果已保存到文件: {file_path}")

    # 默认配置：最近24小时，每个数据源最多100篇
    input_data: Dict[str, Any] = {
        "task_type": "test_full_pipeline_report",
        "timestamp": utc_now_iso(),
        "config": {
            "time_range_hours": 24,
            "max_articles_per_source": 100,
        },
    }
    if config:
        input_data["config"].update(config)

    log("")
    log("==== 运行信息 ====")
    log(f"开始时间(UTC): {input_data['timestamp']}")
    log(f"时间窗口: 最近 {input_data['config']['time_range_hours']} 小时")
    log(f"每源最多采集: {input_data['config']['max_articles_per_source']} 篇")
    log(f"ClassificationAgent 注册状态: {'成功' if classification_registered else '未注册/失败'}")
    if not classification_registered:
        log(f"ClassificationAgent 注册失败原因: {reg_error}")

    # 跑完整流程
    result = await controller.process(input_data)

    # 兼容不同 controller 输出结构
    content_processing = result.get("content_processing") or result.get("content_processing_result") or {}
    processed_articles = content_processing.get("processed_articles") or []

    # 统计字段（尽量兼容）
    status = result.get("status", "unknown")
    exec_time = result.get("execution_time", 0)

    articles_processed = content_processing.get("articles_processed", len(processed_articles))
    articles_filtered = content_processing.get("articles_filtered", 0)
    filtered_by_keywords = content_processing.get("articles_filtered_by_keywords", 0)
    filtered_by_llm = content_processing.get("articles_filtered_by_llm", 0)

    log("")
    log("==== 全流程执行结果 ====")
    log(f"状态: {status}")
    try:
        log(f"总耗时: {float(exec_time):.2f} 秒")
    except Exception:
        log(f"总耗时: {exec_time} 秒")

    log(
        f"通过筛选文章数: {articles_processed} | "
        f"被过滤文章数: {articles_filtered} | "
        f"关键词过滤: {filtered_by_keywords} | "
        f"LLM 精筛过滤: {filtered_by_llm}"
    )

    # 如果没文章通过筛选
    if not processed_articles:
        log("")
        log("当前没有通过筛选的文章，可能原因：")
        log("- 时间窗口内 AI 相关内容较少")
        log("- 关键词筛选过严")
        log("- LLM 精筛策略偏保守")
        save_output_to_file()
        return

    # 输出“简要目录”
    log("")
    log("==== 通过筛选文章列表（最多前 30 篇，便于快速扫一眼） ====")
    for i, a in enumerate(processed_articles[:30], start=1):
        src = a.get("source", "")
        title = a.get("title", "")
        url = a.get("url", "")
        log(f"[{i:02d}] [{src}] {title} | {url}")

    # ✅ 示例详情（前 5 篇）——全量输出（不截断、不挑字段）
    log("")
    log("==== 示例文章（前 5 篇，完整字段全量输出） ====")
    for idx, article in enumerate(processed_articles[:5], start=1):
        log("=" * 120)
        log(f"[示例 {idx}] FULL ARTICLE OBJECT (ALL FIELDS)")
        log(pretty_json(article))

    # 全量明细（每篇文章写核心字段，便于存档快速检索；如你也要全量，可把这里也改成 pretty_json）
    log("")
    log("==== 全量明细（每篇文章一段，便于存档检索） ====")
    for idx, article in enumerate(processed_articles, start=1):
        classification = article.get("classification_result", {}) or {}
        summarization = article.get("summarization_result", {}) or {}
        tags = classification.get("tags") or classification.get("categories") or []
        zh_title = classification.get("zh_title") or article.get("title", "")
        zh_summary = summarization.get("summary", "") or summarization.get("zh_summary", "")

        log("-" * 100)
        log(f"[{idx}] 源: {article.get('source')}")
        log(f"原始标题: {article.get('title')}")
        log(f"本土化标题: {zh_title}")
        log(f"标签: {tags}")
        log(f"发布时间: {article.get('published_at')}")
        log(f"URL: {article.get('url')}")
        log(f"中文摘要: {zh_summary}")

    save_output_to_file()


def main() -> None:
    asyncio.run(run_full_pipeline())


if __name__ == "__main__":
    main()
