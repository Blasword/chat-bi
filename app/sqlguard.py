"""SQL 安全校验。

模型生成的 SQL 不能直接丢给数据库执行——它可能是 DELETE、可能是多语句、可能读系统表，
也可能用 `read_csv('/etc/passwd')` 这种表函数绕过表名限制。这里用 sqlglot 把 SQL 解析成
语法树（AST）再检查，而不是用字符串包含去判断——字符串匹配很容易被注释和分号绕过。

规则：
    1. 只允许一条语句
    2. 顶层只允许 SELECT（含 UNION / INTERSECT / EXCEPT / CTE / 括号子查询）
    3. 所有表名必须在白名单内（CTE 定义的名字除外）
    4. 不允许带 catalog / 非 main 的 schema 限定（防止摸系统库）
    5. 不管模型写没写 LIMIT，最后统一包一层 LIMIT，防止返回海量数据
"""

from __future__ import annotations

import re

import sqlglot
from sqlglot import exp

ALLOWED_STATEMENTS = (exp.Select, exp.Union, exp.Intersect, exp.Except, exp.Subquery)
FENCE = re.compile(r"```(?:sql)?\s*(.*?)```", re.S | re.I)


class UnsafeSQL(ValueError):
    """生成的 SQL 违反了上述规则。"""


def extract_sql(text: str) -> str:
    """从模型回答里取出 SQL：优先取 ```sql 代码块，没有就整段当 SQL。"""
    match = FENCE.search(text or "")
    body = match.group(1) if match else (text or "")
    return body.strip().strip("`").strip()


def validate_sql(sql: str, allowed_tables: set[str], max_rows: int = 200) -> dict:
    """检查并包装 SQL，返回 {"sql": 可执行的包装后 SQL, "raw": 原始 SQL}。"""
    cleaned = (sql or "").strip()
    if not cleaned:
        raise UnsafeSQL("SQL 为空")

    try:
        statements = [s for s in sqlglot.parse(cleaned, read="duckdb") if s is not None]
    except Exception as error:
        raise UnsafeSQL(f"SQL 语法无法解析：{error}") from error

    if len(statements) != 1:
        raise UnsafeSQL(f"只允许一条语句，实际 {len(statements)} 条")
    statement = statements[0]

    if not isinstance(statement, ALLOWED_STATEMENTS):
        raise UnsafeSQL(f"只允许 SELECT 查询，这是 {type(statement).__name__}")

    # CTE 定义的名字不是真实表，不应参与白名单检查
    cte_names = {cte.alias_or_name.lower() for cte in statement.find_all(exp.CTE)}

    for table in statement.find_all(exp.Table):
        name = (table.name or "").lower()
        if not name:
            raise UnsafeSQL("不允许查询表函数或字符串表（如 read_csv、'文件.csv'）")
        if name in cte_names:
            continue
        if (table.catalog or "").lower() not in {"", "main"}:
            raise UnsafeSQL(f"不允许带 catalog 限定：{table.catalog}")
        if (table.db or "").lower() not in {"", "main"}:
            raise UnsafeSQL(f"不允许访问系统库：{table.db}")
        if name not in allowed_tables:
            raise UnsafeSQL(f"表不在白名单内：{name}")

    raw = cleaned.rstrip(";").strip()
    wrapped = f"SELECT * FROM (\n{raw}\n) AS _chat_bi_q LIMIT {int(max_rows)}"
    return {"sql": wrapped, "raw": raw}
