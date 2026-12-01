"""用户认证与验证码服务模块。"""
from __future__ import annotations

import random
import secrets
from datetime import datetime, timedelta
from typing import Dict, Tuple

from app.config import LOCK_DURATION_MINUTES, MAX_LOGIN_FAILURES
from app.database import get_connection

# 内存会话与验证码存储（适用于单机实验环境）
CAPTCHA_STORE: Dict[str, str] = {}
SESSION_STORE: Dict[str, dict] = {}


def generate_captcha() -> Tuple[str, str, str]:
    """生成 4 位纯数字验证码及其内联 SVG 图像。"""
    captcha_id = secrets.token_hex(8)
    code = "".join(str(random.randint(0, 9)) for _ in range(4))
    CAPTCHA_STORE[captcha_id] = code

    colors = ["#1d4ed8", "#0f766e", "#b45309", "#6d28d9"]
    chars_svg = []
    for i, ch in enumerate(code):
        x = 18 + i * 24
        y = 29 + random.randint(-3, 3)
        rot = random.randint(-12, 12)
        color = colors[i % len(colors)]
        chars_svg.append(
            f'<text x="{x}" y="{y}" fill="{color}" font-size="22" font-weight="700" '
            f'font-family="monospace" transform="rotate({rot} {x} {y})">{ch}</text>'
        )

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="116" height="40" viewBox="0 0 116 40">'
        '<rect width="116" height="40" rx="6" fill="#f1f5f9" stroke="#cbd5e1"/>'
        '<line x1="8" y1="12" x2="108" y2="30" stroke="#94a3b8" stroke-width="1" stroke-dasharray="3,2"/>'
        '<line x1="12" y1="32" x2="104" y2="10" stroke="#cbd5e1" stroke-width="1"/>'
        + "".join(chars_svg)
        + "</svg>"
    )
    return captcha_id, code, svg


def authenticate_user(
    username: str,
    password: str,
    captcha_id: str,
    captcha_input: str,
) -> Tuple[bool, str, dict | None]:
    """执行登录认证，含必填校验、验证码校验与连续失败锁定逻辑。"""
    if username == "":
        return False, "请输入用户名", None
    if password == "":
        return False, "请输入密码", None
    if not captcha_id or captcha_id not in CAPTCHA_STORE:
        return False, "验证码已失效，请点击刷新", None

    expected_code = CAPTCHA_STORE.get(captcha_id, "")
    # 严格比对验证码（不忽略尾随空格）
    if captcha_input != expected_code:
        return False, "验证码不正确", None

    conn = get_connection()
    try:
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        if user is None:
            return False, f"用户名 {username} 不存在", None

        now = datetime.now()
        if user["locked_until"]:
            locked_until = datetime.fromisoformat(user["locked_until"])
            if now < locked_until:
                return False, "您已经被锁定，请15分钟后再试", None
            # 锁定时间已过，自动清零
            conn.execute(
                "UPDATE users SET failed_attempts = 0, locked_until = NULL WHERE id = ?",
                (user["id"],),
            )
            conn.commit()
            failed = 0
        else:
            failed = user["failed_attempts"]

        # 密码严格区分大小写
        if password != user["password"]:
            failed += 1
            if failed >= MAX_LOGIN_FAILURES:
                lock_time = (now + timedelta(minutes=LOCK_DURATION_MINUTES)).isoformat()
                conn.execute(
                    "UPDATE users SET failed_attempts = ?, locked_until = ? WHERE id = ?",
                    (failed, lock_time, user["id"]),
                )
                conn.commit()
                return False, "密码错误，您已经被锁定，请15分钟后再试", None
            conn.execute(
                "UPDATE users SET failed_attempts = ? WHERE id = ?",
                (failed, user["id"]),
            )
            conn.commit()
            remain = MAX_LOGIN_FAILURES - failed
            return False, f"密码错误，您还可以尝试{remain}次", None

        # 登录成功：重置失败计数并签发令牌
        conn.execute(
            "UPDATE users SET failed_attempts = 0, locked_until = NULL WHERE id = ?",
            (user["id"],),
        )
        conn.commit()
        CAPTCHA_STORE.pop(captcha_id, None)

        token = secrets.token_hex(16)
        user_info = {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"],
            "display_name": user["display_name"],
            "token": token,
        }
        SESSION_STORE[token] = user_info
        return True, "登录成功", user_info
    finally:
        conn.close()
