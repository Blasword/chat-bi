"""模型调用层：只负责把提示词发给 DeepSeek，把回答文本拿回来。"""

from __future__ import annotations

import httpx

from .config import settings


def send(messages: list[dict]) -> str:
    """非流式调用。SQL 生成要完整结构，不适合边生成边解析。"""
    if settings.mock:
        return _mock_reply(messages)

    payload = {
        "model": settings.model,
        "messages": messages,
        "temperature": 0,
    }
    headers = {"Authorization": f"Bearer {settings.api_key}"}

    with httpx.Client(timeout=settings.timeout) as client:
        response = client.post(
            f"{settings.base_url}/chat/completions", json=payload, headers=headers
        )
        response.raise_for_status()
        data = response.json()

    return data["choices"][0]["message"]["content"]


def _mock_reply(messages: list[dict]) -> str:
    """没有 key 时的假模型：返回固定 SQL，用来验证「生成→校验→执行」链路。"""
    question = messages[-1]["content"] if messages else ""
    if "退款" in question:
        sql = (
            "SELECT reason, SUM(refund_amount) AS amount FROM refunds "
            "GROUP BY reason ORDER BY amount DESC"
        )
    elif "地区" in question or "省份" in question:
        sql = (
            "SELECT r.region_name, COUNT(*) AS order_count "
            "FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
            "JOIN regions r ON r.region_id = c.region_id GROUP BY r.region_name ORDER BY order_count DESC"
        )
    else:
        sql = "SELECT COUNT(*) AS n FROM orders"

    return "解释：示例查询（mock 模式，未真实调用模型）\n```sql\n" + sql + "\n```"
