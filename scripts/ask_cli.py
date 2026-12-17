"""命令行版问答，用来验证后端链路（W1）。

    python scripts/ask_cli.py "哪个地区订单最多？"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.ask import ask  # noqa: E402


def main() -> None:
    question = " ".join(sys.argv[1:]).strip() or input("问题：").strip()
    result = ask(question)

    if not result.get("ok"):
        print("无法回答：", result.get("reason") or result.get("error"))
        for item in result.get("attempts", []):
            print("  失败尝试：", item["sql"][:120], "|", item["error"][:160])
        return

    print("解释：", result.get("explanation") or "（无）")
    print("SQL：\n" + result["sql"])
    print("结果：", result["row_count"], "行" + ("（已截断）" if result["truncated"] else ""))
    print(" | ".join(result["columns"]))
    for row in result["rows"]:
        print(" | ".join(str(cell) for cell in row))
    if result["attempts"]:
        print("重试过程：", json.dumps(result["attempts"], ensure_ascii=False)[:400])


if __name__ == "__main__":
    main()
