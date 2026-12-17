"""HTTP 入口：/api/health /api/schema /api/ask，以及托管前端构建产物。

W2：这一层只做「收参数 → 调 ask() → 返回 JSON」，业务逻辑都在 app/ 里。
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db
from .ask import ask
from .config import BASE_DIR, settings

WEB_DIST = BASE_DIR / "web" / "dist"

app = FastAPI(title="chat-bi", version="0.1.0")


class AskRequest(BaseModel):
    question: str


@app.get("/api/health")
def health():
    try:
        conn = db.connect()
        try:
            tables = sorted(db.allowed_tables(conn))
            docs = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
        finally:
            conn.close()
    except Exception as error:  # 数据库没生成时给出可读的错误
        return JSONResponse({"ok": False, "error": str(error)}, status_code=503)

    return {
        "ok": True,
        "model": settings.model,
        "mock": settings.mock,
        "tables": docs,
    }


@app.get("/api/schema")
def schema():
    conn = db.connect()
    try:
        return {"schema": db.schema_description(conn), "tables": sorted(db.allowed_tables(conn))}
    finally:
        conn.close()


@app.post("/api/ask")
def api_ask(request: AskRequest):
    question = (request.question or "").strip()
    if not question:
        return JSONResponse({"ok": False, "error": "问题不能为空"}, status_code=400)
    if len(question) > 500:
        return JSONResponse({"ok": False, "error": "问题太长（最多 500 字）"}, status_code=400)
    return ask(question)


# 前端构建产物存在才挂载：开发时跑 vite dev，生产由 FastAPI 直接托管
if WEB_DIST.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIST), html=True), name="web")
