"""问答主流程：问题 → 提示词 → 模型生成 SQL → 安全校验 → 只读执行 → （出错则带错误重写）。

这是一个有次数上限的循环：最多 settings.max_attempts 轮，避免模型反复生成错误 SQL 烧钱。
"""

from __future__ import annotations

from . import db, llm
from .config import settings
from .prompt import build_system_prompt, build_user_prompt, parse_model_reply
from .sqlguard import UnsafeSQL, validate_sql


def ask(question: str, conn=None) -> dict:
    """对外入口。传入 conn 方便测试复用连接，不传则自己开只读连接。"""
    own_conn = conn is None
    if own_conn:
        conn = db.connect()
    try:
        return _ask_once(conn, question)
    finally:
        if own_conn:
            conn.close()


def _ask_once(conn, question: str) -> dict:
    allowed = db.allowed_tables(conn)
    system_prompt = build_system_prompt(db.schema_description(conn))

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": build_user_prompt(question)},
    ]
    attempts: list[dict] = []

    for attempt in range(1, settings.max_attempts + 1):
        reply = llm.send(messages)

        # 模型明确说现有表回答不了：直接返回，不重试
        if "NO_SQL" in reply:
            return {
                "ok": False,
                "question": question,
                "reason": "现有数据表无法回答这个问题",
                "attempts": attempts,
            }

        explanation, sql = parse_model_reply(reply)

        try:
            prepared = validate_sql(sql, allowed, settings.max_rows)
        except UnsafeSQL as error:
            attempts.append({"attempt": attempt, "sql": sql, "error": str(error)})
            messages.append({"role": "assistant", "content": reply})
            messages.append(
                {
                    "role": "user",
                    "content": f"上一条 SQL 未通过安全检查：{error}。请修正后只输出一条 SELECT 查询。",
                }
            )
            continue

        try:
            result = db.run_query(conn, prepared["sql"])
        except Exception as error:  # 执行报错：把错误信息带回去让模型改
            attempts.append({"attempt": attempt, "sql": sql, "error": str(error)})
            messages.append({"role": "assistant", "content": reply})
            messages.append(
                {
                    "role": "user",
                    "content": f"SQL 执行出错：{error}\n请修正 SQL，只输出一条 SELECT 查询。",
                }
            )
            continue

        return {
            "ok": True,
            "question": question,
            "explanation": explanation,
            "sql": prepared["raw"],
            "attempts": attempts,
            **result,
        }

    return {
        "ok": False,
        "question": question,
        "error": f"重试 {settings.max_attempts} 次后仍未能生成可执行的 SQL",
        "attempts": attempts,
    }
