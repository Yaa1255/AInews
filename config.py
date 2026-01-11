#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI News 配置文件
"""


# =========================
# 数据源配置
# =========================
DATA_SOURCES = [
    # Hacker News：使用 Firebase API
    {
        "name": "Hacker News",
        "url": "https://hacker-news.firebaseio.com/v0/",
        "type": "api",
        "api_type": "firebase",
    },

    # RSS 数据源
    {
        "name": "OpenAI Blog",
        "url": "https://openai.com/news/rss.xml",
        "type": "rss",
    },
    {
        "name": "Google AI Blog",
        "url": "https://blog.google/technology/ai/rss/",
        "type": "rss",
    },
    {
        "name": "Anthropic Engineering",
        "url": "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_anthropic_engineering.xml",
        "type": "rss",
    },
    {
        "name": "Hugging Face Blog",
        "url": "https://huggingface.co/blog/feed.xml",
        "type": "rss",
    },
    {
        "name": "MIT Technology Review",
        "url": "https://www.technologyreview.com/feed/",
        "type": "rss",
    },
    {
        "name": "TechCrunch",
        "url": "https://techcrunch.com/feed/",
        "type": "rss",
    },
]

# =========================
# 关键词（用于你后续筛选/分类等）
# =========================
FILTER_KEYWORDS = {
    "performance": [
        "训练加速", "推理加速", "模型优化", "量化", "剪枝", "蒸馏",
        "分布式训练", "HPC", "TensorRT", "ONNX", "TVM", "Triton", "JAX",
        "性能调优",
    ],
    "nvidia": [
        "NVIDIA", "GPU", "CUDA", "cuDNN", "Hopper", "Blackwell",
        "Ampere", "Tensor Core", "DGX", "A100", "H100", "RTX",
    ],
    "release": [
        "release", "版本", "更新",
    ],
    "major_news": [
        "OpenAI", "DeepMind", "Anthropic", "Meta AI", "SOTA", "突破", "重磅",
    ],
}

AI_RELATED_KEYWORDS = [
    # English
    "ai", "artificial intelligence", "machine learning", "ml",
    "deep learning", "neural network", "llm", "large language model",
    "gpt", "transformer", "diffusion model",
    "reinforcement learning", "computer vision",
    "nlp", "language model", "generative ai", "genai",
    # Chinese
    "人工智能", "机器学习", "深度学习", "大模型", "大语言模型", "强化学习",
]

# =========================
# 时间与输出
# =========================
UPDATE_INTERVAL_HOURS = 24
OUTPUT_FORMAT = "markdown"  # markdown/html/text

# =========================
# 抓取网页正文（外站全文）
# =========================
# HN 策略说明：
# - 先用 Firebase API 拉 item JSON
# - 如果 item.text 非空（站内帖），直接用 text（清理 HTML 后）作为 summary/content，不抓外站
# - 如果 item.text 为空（外链 story），再抓 data.url 对应外站网页正文 -> content
FULLTEXT_FETCH_TIMEOUT_SECONDS = 20
