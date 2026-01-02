#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Agent基类定义

为 AI TechTracker 系统提供统一的 Agent 抽象。所有具体 Agent（数据采集、筛选、分类、摘要、报告等）
都应继承自 `BaseAgent`，并实现 `process` 方法。

本文件只负责基础抽象，不再混入任何具体业务 Agent（例如旧版的 ControllerAgent），
避免层级耦合，便于项目架构的清晰划分。
"""

from abc import ABC, abstractmethod
from typing import Dict, Any
import logging


class BaseAgent(ABC):
    """Agent 基类，定义所有 Agent 的通用接口和生命周期钩子。"""

    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description
        self.logger = logging.getLogger(f"agent.{name}")
        self._is_initialized = False

    @abstractmethod
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """处理输入数据并返回结果

        Args:
            input_data: 输入数据字典（由上游约定结构）
        Returns:
            处理结果字典
        """
        raise NotImplementedError

    async def initialize(self) -> bool:
        """初始化 Agent

        默认仅设置初始化标记并打印日志。子类可以重写该方法执行：
        - 模型加载 / 客户端初始化
        - 缓存预热
        - 连接检查等
        """
        if not self._is_initialized:
            self.logger.info(f"初始化Agent: {self.name}")
            self._is_initialized = True
        return True

    async def validate_input(self, input_data: Dict[str, Any]) -> bool:
        """验证输入数据格式（可由子类重写）"""
        return True

    async def validate_output(self, output_data: Dict[str, Any]) -> bool:
        """验证输出数据格式（可由子类重写）"""
        return True

    def get_status(self) -> Dict[str, Any]:
        """获取 Agent 状态信息，用于系统监控与调试。"""
        return {
            "name": self.name,
            "description": self.description,
            "initialized": self._is_initialized,
        }