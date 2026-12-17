"""问答主流程测试：用假模型（monkeypatch llm.send）覆盖三条路径。

1. 正常生成 → 执行成功
2. 第一轮给了非法 SQL → 带错误信息重写 → 第二轮成功
3. 模型输出 NO_SQL → 明确返回"无法回答"
"""

from __future__ import annotations

from app import llm
from app.ask import ask


def test_ask_end_to_end_with_mock_model(monkeypatch):
    monkeypatch.setattr(llm, "send", lambda messages: (
        "解释：按地区统计订单数\n```sql\nSELECT r.region_name, COUNT(*) AS order_count "
        "FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
        "JOIN regions r ON r.region_id = c.region_id GROUP BY r.region_name ORDER BY order_count DESC\n```"
    ))
    result = ask("哪个地区订单最多？")
    assert result["ok"] is True
    assert result["columns"] == ["region_name", "order_count"]
    assert result["rows"][0][1] >= result["rows"][-1][1]  # 降序
    assert result["attempts"] == []


def test_ask_retries_after_unsafe_sql(monkeypatch):
    replies = iter([
        "解释：清空订单\n```sql\nDELETE FROM orders\n```",
        "解释：订单总数\n```sql\nSELECT COUNT(*) AS n FROM orders\n```",
    ])
    monkeypatch.setattr(llm, "send", lambda messages: next(replies))
    result = ask("一共有多少订单？")
    assert result["ok"] is True
    assert len(result["attempts"]) == 1
    assert "只允许 SELECT" in result["attempts"][0]["error"]
    assert result["rows"][0][0] == 5000


def test_ask_returns_refusal_when_model_says_no_sql(monkeypatch):
    monkeypatch.setattr(llm, "send", lambda messages: "NO_SQL")
    result = ask("供应商都有哪几家？")
    assert result["ok"] is False
    assert "无法回答" in result["reason"]
