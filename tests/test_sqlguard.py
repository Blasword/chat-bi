"""SQL 安全校验的单元测试（不需要数据库，也不需要 API key）。

运行：python -m pytest tests/test_sqlguard.py -q
"""

from __future__ import annotations

import pytest

from app.sqlguard import UnsafeSQL, extract_sql, validate_sql

ALLOWED = {"regions", "customers", "products", "orders", "order_items", "refunds"}


def test_accepts_simple_select():
    result = validate_sql("SELECT region_name FROM regions LIMIT 5", ALLOWED)
    assert "SELECT * FROM (" in result["sql"]
    assert result["raw"].endswith("LIMIT 5")


def test_accepts_with_and_union():
    with_sql = "WITH t AS (SELECT region_id FROM regions) SELECT * FROM t"
    validate_sql(with_sql, ALLOWED)
    union_sql = "SELECT region_id FROM regions UNION SELECT region_id FROM regions"
    validate_sql(union_sql, ALLOWED)


def test_accepts_join_of_two_allowed_tables():
    sql = (
        "SELECT r.region_name, COUNT(*) AS n FROM orders o "
        "JOIN customers c ON c.customer_id = o.customer_id "
        "JOIN regions r ON r.region_id = c.region_id GROUP BY 1"
    )
    validate_sql(sql, ALLOWED)


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "INSERT INTO regions VALUES ('X', 'Y', 'Z')",
        "UPDATE orders SET status = '已取消'",
        "DROP TABLE orders",
        "CREATE TABLE hack AS SELECT * FROM orders",
        "PRAGMA table_info('orders')",
        "ATTACH 'x.db' AS x",
        "COPY orders TO 'out.csv'",
    ],
)
def test_rejects_non_select(sql):
    with pytest.raises(UnsafeSQL):
        validate_sql(sql, ALLOWED)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM orders; DROP TABLE orders",
        "SELECT * FROM orders; SELECT 1",
    ],
)
def test_rejects_multiple_statements(sql):
    with pytest.raises(UnsafeSQL):
        validate_sql(sql, ALLOWED)


def test_rejects_unknown_table():
    with pytest.raises(UnsafeSQL):
        validate_sql("SELECT * FROM secret_table", ALLOWED)


def test_rejects_table_function_and_string_table():
    with pytest.raises(UnsafeSQL):
        validate_sql("SELECT * FROM read_csv('a.csv')", ALLOWED)
    with pytest.raises(UnsafeSQL):
        validate_sql("SELECT * FROM 'x.csv'", ALLOWED)


def test_rejects_other_schema():
    with pytest.raises(UnsafeSQL):
        validate_sql("SELECT * FROM information_schema.tables", ALLOWED)


def test_limit_is_always_applied_even_when_model_omits_it():
    result = validate_sql("SELECT * FROM orders", ALLOWED, max_rows=50)
    assert result["sql"].rstrip().endswith("LIMIT 50")


def test_extract_sql_from_fenced_answer():
    text = "解释：查询地区\n\n```sql\nSELECT region_name FROM regions\n```"
    assert extract_sql(text) == "SELECT region_name FROM regions"
