"""数据层：只读连接、表结构描述、带超时的查询执行、结果序列化。"""

from __future__ import annotations

import json
import threading
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import duckdb

from .config import settings


class DatasetError(RuntimeError):
    """数据库文件不存在或读不出来。"""


def connect(db_path: Path | None = None, read_only: bool = True) -> duckdb.DuckDBPyConnection:
    """打开数据库。只读是默认——执行用户/模型生成的 SQL 时必须是只读连接。"""
    path = db_path or settings.db_path
    if not Path(path).exists():
        raise DatasetError(f"数据库不存在：{path}（先运行 python scripts/generate_data.py）")
    return duckdb.connect(str(path), read_only=read_only)


def allowed_tables(conn: duckdb.DuckDBPyConnection) -> set[str]:
    rows = conn.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
    ).fetchall()
    return {row[0].lower() for row in rows}


def schema_description(conn: duckdb.DuckDBPyConnection) -> str:
    """把表结构压成一行一张表的文本，直接放进提示词。"""
    rows = conn.execute(
        """
        SELECT table_name, column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'main'
        ORDER BY table_name, ordinal_position
        """
    ).fetchall()

    tables: dict[str, list[str]] = {}
    for table, column, dtype in rows:
        tables.setdefault(table, []).append(f"{column} {dtype}")

    return "\n".join(f"{table}({', '.join(columns)})" for table, columns in tables.items())


def _jsonable(value):
    """DuckDB 会返回 Decimal / date / datetime，JSON 序列化前要转。"""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def run_query(
    conn: duckdb.DuckDBPyConnection,
    sql: str,
    *,
    max_rows: int | None = None,
    timeout: float | None = None,
) -> dict:
    """执行一条只读查询，返回列名、行、行数、是否被截断。

    超时用 duckdb 的 interrupt()：另开一个定时线程，到点打断正在跑的查询。
    没有这个机制，模型可以生成一个把 CPU 吃满的笛卡尔积，服务就挂在那了。
    """
    max_rows = max_rows or settings.max_rows
    timeout = timeout or settings.sql_timeout

    timer = threading.Timer(timeout, conn.interrupt)
    timer.start()
    try:
        cursor = conn.execute(sql)
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        fetched = cursor.fetchmany(max_rows + 1) if columns else []
    finally:
        timer.cancel()

    truncated = len(fetched) > max_rows
    rows = [[_jsonable(cell) for cell in row] for row in fetched[:max_rows]]
    return {
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "truncated": truncated,
    }


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, default=_jsonable)
