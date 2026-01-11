#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DeepSeek API 配置

用于集中管理 DeepSeek 接口调用所需的关键信息：
- API Key
- 基础 URL
- 默认模型名称

说明：
- 优先从环境变量中读取配置，便于在不同环境中部署；
- 若环境变量缺失，则回退到本文件中的默认值（仅用于本地开发）。
"""

import os
from typing import Dict, Any

# === 基础配置（可通过环境变量覆盖） ===

# API Key：使用环境变量 DEEPSEEK_API_KEY，

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")

# 基础 URL 与默认模型，可按需通过环境变量覆盖
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_API_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_DEFAULT_MODEL = os.getenv("DEEPSEEK_DEFAULT_MODEL", "deepseek-chat")


def get_deepseek_client_config() -> Dict[str, Any]:
    """返回 DeepSeek 客户端所需的配置字典。

    返回值示例：
    {
        "api_key": "...",
        "base_url": "https://api.deepseek.com",
        "default_model": "deepseek-chat",
    }
    """

    return {
        "api_key": DEEPSEEK_API_KEY,
        "base_url": DEEPSEEK_BASE_URL,
        "default_model": DEEPSEEK_DEFAULT_MODEL,
    }