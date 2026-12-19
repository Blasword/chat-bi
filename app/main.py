"""HTTP 入口：/api/health /api/schema /api/ask，以及托管前端构建产物。

W2：这一层只做「收参数 → 调 ask() → 返回 JSON」，业务逻辑都在 app/ 里。
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware

from . import db
from .ask import ask
from .config import BASE_DIR, settings
from .labels import display_columns

WEB_DIST = BASE_DIR / "web" / "dist"

app = FastAPI(title="chat-bi", version="0.1.0")


class TokenAuthMiddleware(BaseHTTPMiddleware):
    """访问口令：配置了 ACCESS_TOKEN 后，页面与接口都要带口令。

    第一次用 /?token=xxx 打开 → 种 HttpOnly cookie（30 天）→ 地址栏去掉 token；
    之后页面里的 fetch 会自动带 cookie。留空则关闭鉴权（本地开发）。
    """

    async def dispatch(self, request, call_next):
        token = settings.access_token
        if not token:
            return await call_next(request)

        if request.cookies.get("bi_token") == token:
            return await call_next(request)

        if request.query_params.get("token") == token:
            if request.url.path.startswith("/api/"):
                response = await call_next(request)
            else:
                response = RedirectResponse(url=request.url.path or "/", status_code=303)
            response.set_cookie("bi_token", token, httponly=True, samesite="lax", max_age=30 * 24 * 3600)
            return response

        return JSONResponse(
            {"ok": False, "error": "需要访问口令：请在地址后加 ?token=你的口令"},
            status_code=401,
        )


app.add_middleware(TokenAuthMiddleware)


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
        # 数据来源要说清楚：这是脚本生成的模拟数据，不是真实经营数据
        "dataset": "山野优选电商 · 演示数据（脚本生成，非真实经营数据）",
        "demo_data": True,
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
    result = ask(question)
    if result.get("ok"):
        # 给前端的中文列名（不改 SQL，不改评估用的 columns）
        result["display_columns"] = display_columns(result.get("columns") or [])
    return result


# 前端构建产物存在才挂载：开发时跑 vite dev，生产由 FastAPI 直接托管
if WEB_DIST.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIST), html=True), name="web")
