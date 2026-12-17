"""数据层测试：库能不能开、表结构能不能描述、查询结果能不能变成 JSON。

运行：python -m pytest tests/test_db.py -q
"""

from __future__ import annotations

import json

from app import db


def test_database_has_expected_tables_and_rows():
    conn = db.connect()
    tables = db.allowed_tables(conn)
    assert {"regions", "customers", "products", "orders", "order_items", "refunds"} <= tables
    assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] > 1000
    assert conn.execute("SELECT COUNT(*) FROM refunds").fetchone()[0] > 0
    conn.close()


def test_schema_description_lists_tables_and_columns():
    conn = db.connect()
    text = db.schema_description(conn)
    assert "orders(order_id" in text
    assert "reason VARCHAR" in text
    conn.close()


def test_query_result_is_json_serializable():
    conn = db.connect()
    result = db.run_query(
        conn,
        "SELECT refund_date, SUM(refund_amount) AS amount FROM refunds GROUP BY 1 ORDER BY 1",
    )
    assert result["columns"] == ["refund_date", "amount"]
    assert result["row_count"] > 0
    json.dumps(result, ensure_ascii=False)  # date / Decimal 都应已转换
    conn.close()


def test_query_truncates_to_max_rows():
    conn = db.connect()
    result = db.run_query(conn, "SELECT * FROM orders ORDER BY order_id", max_rows=10)
    assert result["row_count"] == 10
    assert result["truncated"] is True
    conn.close()
