#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI TechTracker 配置文件
"""

# 数据源配置
DATA_SOURCES = [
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


# ===== AI 相关性筛选关键词（两段式：关键词粗筛 + LLM 精筛） =====
# 设计目标：
# - 强信号：命中任意一个即可通过（偏召回）
# - 弱信号：命中达到阈值才通过（降低噪声）
# - 负面词：当仅命中弱信号且命中负面词时，直接否决（抑制误判）

# 弱信号阈值：仅命中弱信号时，至少命中多少个不同关键词才算通过
AI_WEAK_HIT_THRESHOLD = 2

# 强信号关键词（命中任意一个基本可判为 AI 相关）
AI_STRONG_KEYWORDS = [
    # 核心术语
    "人工智能", "生成式AI", "生成式", "AIGC", "大模型", "基础模型", "通用人工智能", "AGI",
    "多模态", "视觉语言", "VLM", "mLLM", "LLM", "RAG", "检索增强", "向量数据库", "Embedding", "嵌入",
    "智能体", "Agent", "工具调用", "Function Calling", "MCP",
    "Transformer", "注意力", "FlashAttention", "扩散模型", "Diffusion", "MoE", "混合专家",
    "微调", "指令微调", "LoRA", "量化", "蒸馏", "对齐", "RLHF", "RLAIF", "DPO", "SFT",

    # 常见模型/产品/组织
    "OpenAI", "ChatGPT", "GPT", "GPT-4", "GPT-4o", "GPT-5",
    "Anthropic", "Claude",
    "Google Gemini", "Gemini",
    "Meta Llama", "Llama", "LLaMA",
    "Mistral", "Mixtral",
    "Qwen", "通义千问",
    "DeepSeek", "深度求索",
    "智谱", "ChatGLM", "GLM",
    "Phi", "Whisper",

    # 生态与推理/部署基础设施
    "PyTorch", "TensorFlow", "JAX", "ONNX", "ONNX Runtime",
    "CUDA", "cuDNN", "TensorRT", "TensorRT-LLM", "vLLM", "Triton",
    "LangChain", "LlamaIndex",
    "FAISS", "Milvus", "Weaviate", "Pinecone", "Chroma", "LanceDB",
    "Text Generation Inference", "TGI",

    # 生成模型生态
    "Stable Diffusion", "SDXL", "ControlNet", "DreamBooth", "DALL·E", "DALL-E", "Midjourney",
]

# 弱信号关键词（容易误判：不做“命中即通过”，而是计数达阈值再通过）
AI_WEAK_KEYWORDS = [
    "machine learning", "deep learning", "neural", "neural network",
    "model", "training", "train", "fine-tune", "finetune", "inference", "serving", "deploy",
    "vision", "language", "speech", "recommendation", "recsys",
    "benchmark", "eval", "evaluation", "reasoning", "prompt", "token",
    "data science", "predict", "automation",
]

# 兼容旧代码：保留 AI_RELATED_KEYWORDS
# FilteringAgent 新实现会优先使用 AI_STRONG_KEYWORDS / AI_WEAK_KEYWORDS / AI_NEGATIVE_KEYWORDS。
AI_RELATED_KEYWORDS = list({*(kw.lower() for kw in AI_STRONG_KEYWORDS), *(kw.lower() for kw in AI_WEAK_KEYWORDS)})

# Webhook配置（MVP版本暂不使用）
WEBHOOK_URL = ""  # 企业微信机器人Webhook地址

# 时间配置
UPDATE_INTERVAL_HOURS = 24  # 更新间隔（小时）

# 输出配置
OUTPUT_FORMAT = "markdown"  # 输出格式：markdown, html, text
