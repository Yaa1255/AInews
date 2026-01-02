#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI TechTracker 配置文件
"""

# 数据源配置
DATA_SOURCES = [
    # API类型数据源
    # {
    #     'name': 'Hacker News',
    #     'url': 'https://hacker-news.firebaseio.com/v0/',
    #     'type': 'api',
    #     'api_type': 'firebase'
    # },
    {
        'name': 'Hacker News',
        'url': 'https://news.ycombinator.com/rss',
        'type': 'rss'
    },
    # RSS类型数据源
    {
        'name': 'OpenAI Blog',
        'url': 'https://openai.com/news/rss.xml',
        'type': 'rss'
    },
    {
        'name': 'Google AI Blog',
        'url': 'https://blog.google/technology/ai/rss/',
        'type': 'rss'
    },
    {
        'name': 'Anthropic Engineering',
        'url': 'https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_anthropic_engineering.xml',
        'type': 'rss'
    },
    {
        'name': 'Hugging Face Blog',
        'url': 'https://huggingface.co/blog/feed.xml',
        'type': 'rss'
    },
    {
        'name': 'MIT Technology Review',
        'url': 'https://www.technologyreview.com/feed/',
        'type': 'rss'
    },
    {
        'name': 'TechCrunch',
        'url': 'https://techcrunch.com/feed/',
        'type': 'rss'
    }
]

# 内容筛选关键词
FILTER_KEYWORDS = {
    'performance': [
        '训练加速', '推理加速', '模型优化', '量化', '剪枝', '蒸馏',
        '分布式训练', 'HPC', 'TensorRT', 'ONNX', 'TVM', 'Triton', 'JAX',
        '性能调优', '推荐系统', 'RecSys', '生成式推荐'
    ],
    'nvidia': [
        'NVIDIA', 'GPU', 'CUDA', 'cuDNN', 'Hopper', 'Blackwell',
        'Ampere', 'Tensor Core', 'DGX', 'A100', 'H100', 'RTX', '深度学习硬件'
    ],
    'release': [
        'release', 'v\\d+\\.\\d+\\.\\d+', '版本', '更新'
    ],
    'major_news': [
        'OpenAI', 'DeepMind', 'Anthropic', 'Meta AI', 'SOTA', '突破', '重磅'
    ]
}

AI_RELATED_KEYWORDS = [
    # English
    "ai", "artificial intelligence", "machine learning", "ml",
    "deep learning", "neural network", "llm", "large language model",
    "gpt", "transformer", "diffusion model", "stable diffusion",
    "reinforcement learning", "rl", "computer vision",
    "nlp", "language model", "generative ai", "genai",
    # Chinese
    "人工智能", "机器学习", "深度学习", "大模型", "大语言模型", "强化学习",
]

# Webhook配置（MVP版本暂不使用）
WEBHOOK_URL = ""  # 企业微信机器人Webhook地址

# 时间配置
UPDATE_INTERVAL_HOURS = 24  # 更新间隔（小时）

# 输出配置
OUTPUT_FORMAT = "markdown"  # 输出格式：markdown, html, text