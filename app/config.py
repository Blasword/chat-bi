"""配置层：模型、数据库路径、查询限制都集中在这里。"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def _load_dotenv() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


_load_dotenv()


class Settings:
    api_key: str = os.getenv("DEEPSEEK_API_KEY", "")
    base_url: str = os.getenv("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
    model: str = os.getenv("LLM_MODEL", "deepseek-chat")
    timeout: float = float(os.getenv("LLM_TIMEOUT", "60"))

    # 没有 key 时自动走 mock，便于不花钱跑通链路
    mock: bool = (os.getenv("MOCK", "").lower() in {"1", "true", "yes"}) or not os.getenv("DEEPSEEK_API_KEY", "")

    db_path: Path = Path(os.getenv("DB_PATH", str(DATA_DIR / "smartshop.duckdb")))

    # 单次查询最多返回多少行；超出会被截断并在响应里标记
    max_rows: int = int(os.getenv("MAX_ROWS", "200"))
    # 单次 SQL 执行超时（秒）
    sql_timeout: float = float(os.getenv("SQL_TIMEOUT", "5"))
    # 生成 → 执行 → 出错后重写的最大轮数
    max_attempts: int = int(os.getenv("MAX_ATTEMPTS", "3"))

    # 告诉模型今天的日期，它才能理解"上个月"这类相对时间
    today: str = date.today().isoformat()

    # 访问口令：留空 = 不限制（本地开发）；填了之后页面与接口都要口令
    access_token: str = os.getenv("ACCESS_TOKEN", "").strip()


settings = Settings()
