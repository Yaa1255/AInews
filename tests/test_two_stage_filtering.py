# -*- coding: utf-8 -*-
import asyncio
import json
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s"
)

from agent.controller_agent import ControllerAgent

async def main():
    controller = ControllerAgent()

    # 模拟采集结果（你也可以替换成真实采集 agent 的输出）
    acquisition_result = {
        "articles": [
            {"title": "OpenAI 发布 GPT-5 新能力", "summary": "涉及 LLM 与推理优化"},
            # 这条：关键词会通过（model+training），但 LLM 应该会判不相关（商业培训）
            {"title": "New business model training program launched",
             "summary": "Sales team training and business model innovation"},
            {"title": "Company vision update", "summary": "mission statement 2026 roadmap"},
            {"title": "Fashion model training tips for runway", "summary": ""},
        ]
    }

    r = await controller._execute_content_processing(acquisition_result)
    print("\n=== FINAL RESULT ===")
    print(json.dumps(r, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
