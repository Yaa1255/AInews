#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
摘要生成Agent模块
使用LLM进行智能摘要生成，支持多种模型后端
"""

import os
import requests
import json
from typing import Optional, Dict, Any

class SummaryAgent:
    def __init__(self, model_config: Optional[Dict[str, Any]] = None):
        """初始化摘要生成Agent
        
        Args:
            model_config: 模型配置，支持OpenAI API、本地模型等
        """
        self.model_config = model_config or {
            'provider': 'openai',  # openai, anthropic, local
            'api_key': os.getenv('OPENAI_API_KEY', ''),
            'model': 'gpt-3.5-turbo',
            'base_url': 'https://api.openai.com/v1'
        }
        
        # 摘要生成模板
        self.summary_prompt = """请为以下AI技术文章生成一段2-3句话的中文摘要，要求：
1. 客观准确地提炼文章的核心技术内容
2. 突出技术亮点和创新点
3. 语言简洁专业，适合技术团队阅读

文章标题：{title}
文章内容：{content}

摘要："""
    
    def generate_summary(self, title: str, content: str, use_fallback: bool = True) -> str:
        """生成智能摘要
        
        Args:
            title: 文章标题
            content: 文章内容
            use_fallback: 是否使用回退机制
            
        Returns:
            生成的摘要文本
        """
        # 如果内容过短，直接使用回退摘要
        if len(content.strip()) < 50:
            return self._generate_fallback_summary(title, content)
        
        try:
            # 尝试使用LLM生成摘要
            if self.model_config['provider'] == 'openai':
                return self._generate_with_openai(title, content)
            elif self.model_config['provider'] == 'anthropic':
                return self._generate_with_anthropic(title, content)
            elif self.model_config['provider'] == 'local':
                return self._generate_with_local(title, content)
            else:
                raise ValueError(f"不支持的模型提供商: {self.model_config['provider']}")
                
        except Exception as e:
            print(f"LLM摘要生成失败: {e}")
            if use_fallback:
                # 使用回退机制生成摘要
                return self._generate_fallback_summary(title, content)
            else:
                raise
    
    def _generate_with_openai(self, title: str, content: str) -> str:
        """使用OpenAI API生成摘要"""
        if not self.model_config.get('api_key'):
            raise ValueError("OpenAI API密钥未配置")
        
        prompt = self.summary_prompt.format(title=title, content=content[:2000])  # 限制内容长度
        
        headers = {
            'Authorization': f'Bearer {self.model_config["api_key"]}',
            'Content-Type': 'application/json'
        }
        
        data = {
            'model': self.model_config['model'],
            'messages': [{'role': 'user', 'content': prompt}],
            'max_tokens': 200,
            'temperature': 0.3
        }
        
        response = requests.post(
            f"{self.model_config['base_url']}/chat/completions",
            headers=headers,
            data=json.dumps(data),
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            return result['choices'][0]['message']['content'].strip()
        else:
            raise Exception(f"OpenAI API请求失败: {response.status_code}")
    
    def _generate_with_anthropic(self, title: str, content: str) -> str:
        """使用Anthropic Claude生成摘要（预留接口）"""
        # 实现逻辑类似OpenAI，这里简化处理
        return self._generate_fallback_summary(title, content)
    
    def _generate_with_local(self, title: str, content: str) -> str:
        """使用本地模型生成摘要（预留接口）"""
        # 实现逻辑类似OpenAI，这里简化处理
        return self._generate_fallback_summary(title, content)
    
    def _generate_fallback_summary(self, title: str, content: str) -> str:
        """生成回退摘要（当LLM不可用时使用）"""
        # 基于规则的简单摘要生成
        if len(content) > 100:
            truncated_content = content[:100] + "..."
        else:
            truncated_content = content
        
        # 根据标题关键词生成不同类型的摘要
        tech_keywords = ['AI', '机器学习', '深度学习', '模型', '算法', '框架']
        release_keywords = ['release', '版本', '更新', 'v\\d']
        
        if any(keyword.lower() in title.lower() for keyword in release_keywords):
            return f"{title}发布了新版本，包含性能优化和功能改进。"
        elif any(keyword.lower() in title.lower() for keyword in tech_keywords):
            return f"{title}探讨了相关技术进展，涉及算法优化和应用实践。"
        else:
            return f"{title}介绍了最新的技术动态，内容涵盖{truncated_content}。"
    
    def batch_generate_summaries(self, articles: list) -> list:
        """批量生成摘要
        
        Args:
            articles: 文章列表，每个元素包含title和content字段
            
        Returns:
            带摘要的文章列表
        """
        results = []
        
        for i, article in enumerate(articles):
            print(f"生成摘要进度: {i+1}/{len(articles)}")
            
            summary = self.generate_summary(
                article['title'], 
                article.get('content', article.get('summary', ''))
            )
            
            article_with_summary = article.copy()
            article_with_summary['ai_summary'] = summary
            results.append(article_with_summary)
        
        return results


def create_summary_agent(config: Optional[Dict[str, Any]] = None) -> SummaryAgent:
    """创建摘要生成Agent的工厂函数"""
    return SummaryAgent(config)


if __name__ == "__main__":
    # 测试代码
    agent = SummaryAgent()
    
    test_articles = [
        {
            'title': 'PyTorch 2.3 Release: Major Performance Improvements',
            'content': 'PyTorch 2.3 introduces significant performance optimizations for training and inference, including better GPU utilization and memory management.'
        },
        {
            'title': 'NVIDIA Announces New Blackwell GPU Architecture',
            'content': 'The Blackwell architecture represents a major leap in AI computing performance with enhanced tensor cores and energy efficiency.'
        }
    ]
    
    results = agent.batch_generate_summaries(test_articles)
    for article in results:
        print(f"标题: {article['title']}")
        print(f"摘要: {article['ai_summary']}")
        print("---")
    
    print("摘要生成Agent测试完成！")