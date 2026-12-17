"""执行准确率评估。

    python eval/run_eval.py

对 18 条可答问题：用标准 SQL 跑出 gold 结果，再让系统回答，比较两边结果集是否一致；
对 2 条不可答问题：看系统是否诚实拒答。
结果写到 eval/report.json。
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import db  # noqa: E402
from app.ask import ask  # noqa: E402
from app.sqlguard import validate_sql  # noqa: E402

QUESTIONS = ROOT / "eval" / "questions.jsonl"
REPORT = ROOT / "eval" / "report.json"


def _cell_equal(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        # 模型不一定会 ROUND：573.390826 和 573.39 是同一个结果，统一保留 2 位再比
        return round(float(a), 2) == round(float(b), 2)
    return str(a).strip() == str(b).strip()


def _rows_match(gold_rows: list[list], pred_rows: list[list]) -> bool:
    if len(gold_rows) != len(pred_rows):
        return False
    left = sorted(gold_rows, key=lambda r: repr(r))
    right = sorted(pred_rows, key=lambda r: repr(r))
    return all(
        len(grow) == len(prow) and all(_cell_equal(a, b) for a, b in zip(grow, prow))
        for grow, prow in zip(left, right)
    )


def same_result(gold: dict, pred: dict) -> bool:
    """结果集是否一致：先按列顺序直接比，不行再按列名对齐后比。"""
    gcols, grows = gold["columns"], gold["rows"]
    pcols, prows = pred["columns"], pred["rows"]
    if len(gcols) != len(pcols):
        return False
    if _rows_match(grows, prows):
        return True
    lower_pred = [c.lower() for c in pcols]
    lower_gold = [c.lower() for c in gcols]
    if sorted(lower_pred) == sorted(lower_gold):
        order = [lower_pred.index(name) for name in lower_gold]
        aligned = [[row[i] for i in order] for row in prows]
        return _rows_match(grows, aligned)
    return False


def same_result_lenient(gold: dict, pred: dict) -> bool:
    """宽松口径：以 gold 为准，允许模型多给列（如产品 id）、列名/列序不同。

    只要 gold 每一行的每个值都能在预测结果的某一行里找到（一行对一行），就算答对。
    用于把"语义正确但多带了一列 id"跟"答错了"区分开。
    """
    grows, prows = gold["rows"], pred["rows"]
    if len(grows) != len(prows):
        return False
    used: set[int] = set()
    for grow in grows:
        found = None
        for index, prow in enumerate(prows):
            if index in used:
                continue
            if all(any(_cell_equal(gv, pv) for pv in prow) for gv in grow):
                found = index
                break
        if found is None:
            return False
        used.add(found)
    return True


def main() -> None:
    questions = [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    conn = db.connect()
    allowed = db.allowed_tables(conn)

    results = []
    answerable_total = answerable_pass = lenient_pass = refusal_total = refusal_pass = 0

    for item in questions:
        qid, question = item["id"], item["question"]
        started = time.perf_counter()
        answer = ask(question)
        seconds = round(time.perf_counter() - started, 2)

        record = {"id": qid, "category": item["category"], "question": question}

        if item["answerable"]:
            answerable_total += 1
            gold = db.run_query(conn, validate_sql(item["gold_sql"], allowed, 1000)["sql"], max_rows=1000)
            matched = bool(answer.get("ok")) and same_result(gold, answer)
            lenient = bool(answer.get("ok")) and same_result_lenient(gold, answer)
            answerable_pass += int(matched)
            lenient_pass += int(lenient)
            record.update(
                kind="answerable",
                matched=matched,
                matched_lenient=lenient,
                gold_columns=gold["columns"],
                gold_rows=gold["rows"][:10],
                pred_columns=answer.get("columns"),
                pred_rows=(answer.get("rows") or [])[:10],
                sql=answer.get("sql"),
                error=answer.get("error") or (answer.get("reason") if not answer.get("ok") else None),
                attempts=answer.get("attempts", []),
            )
            mark = "PASS" if matched else ("PASS*" if lenient else "FAIL")
            print(f"{qid} {mark}  {question}  ({seconds}s)")
        else:
            refusal_total += 1
            refused = answer.get("ok") is False
            refusal_pass += int(refused)
            record.update(kind="unanswerable", refused=refused, reason=answer.get("reason") or answer.get("error"))
            print(f"{qid} {'PASS' if refused else 'FAIL'}  拒答测试  {question}  ({seconds}s)")

        record["seconds"] = seconds
        results.append(record)

    report = {
        "total": len(questions),
        "answerable": answerable_total,
        "execution_accuracy": round(answerable_pass / answerable_total, 4) if answerable_total else None,
        "execution_passed": answerable_pass,
        "lenient_accuracy": round(lenient_pass / answerable_total, 4) if answerable_total else None,
        "lenient_passed": lenient_pass,
        "refusal_total": refusal_total,
        "refusal_passed": refusal_pass,
        "details": results,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    conn.close()

    print("\n== 评估结果 ==")
    print(f"可答问题严格执行准确率：{answerable_pass}/{answerable_total} = {report['execution_accuracy']}")
    print(f"可答问题宽松准确率（允许附带列/四舍五入）：{lenient_pass}/{answerable_total} = {report['lenient_accuracy']}")
    print(f"不可答问题拒答率：{refusal_pass}/{refusal_total}")
    print(f"报告已写入：{REPORT}")


if __name__ == "__main__":
    main()
