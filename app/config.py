"""系统全局配置模块。"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("MALL_DB_PATH", str(BASE_DIR / "mall_system.db")))
MAX_LOGIN_FAILURES = 5
LOCK_DURATION_MINUTES = 15
APP_VERSION = (BASE_DIR / "VERSION").read_text(encoding="utf-8").strip()
