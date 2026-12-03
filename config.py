"""全局环境配置（唯一配置入口）。

管理：Base URL、超时、登录账号密码、Redis 连接。

安全约定：
  - 账号密码【只从环境变量读取】，本文件不含明文凭证，可安全提交到 Git；
  - 运行前先设置环境变量（PowerShell 示例）：
      $env:RUOYI_USERNAME = "admin"
      $env:RUOYI_PASSWORD = "admin123"
  - 非敏感项（URL/超时/Redis）也支持环境变量覆盖，便于换环境执行：
      RUOYI_BASE_URL / RUOYI_TIMEOUT / RUOYI_REDIS_HOST / RUOYI_REDIS_PORT /
      RUOYI_REDIS_DB / RUOYI_REDIS_PASSWORD
"""
import os


def _env_int(key, default):
    """读取整型环境变量，未设置或非法时回退默认值。"""
    try:
        return int(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


# 非敏感默认值即本地开发环境（若依 nginx 代理入口，走 /dev-api 前缀）
CONFIG = {
    "env": {
        "base_url": os.environ.get("RUOYI_BASE_URL", "http://localhost/dev-api"),
        "timeout": _env_int("RUOYI_TIMEOUT", 15),
    },
    "auth": {
        # 凭证不落盘：仅从环境变量读取，不设默认值
        "username": os.environ.get("RUOYI_USERNAME"),
        "password": os.environ.get("RUOYI_PASSWORD"),
    },
    "redis": {
        "host": os.environ.get("RUOYI_REDIS_HOST", "localhost"),
        "port": _env_int("RUOYI_REDIS_PORT", 6379),
        "db": _env_int("RUOYI_REDIS_DB", 0),
        "password": os.environ.get("RUOYI_REDIS_PASSWORD") or None,
        # 验证码答案 key 前缀：captcha_codes::{uuid}（若依固定约定，一般无需改）
        "captcha_key_prefix": "captcha_codes:",
    },
}

if not CONFIG["auth"]["username"] or not CONFIG["auth"]["password"]:
    raise RuntimeError(
        "缺少登录凭证：请先设置环境变量 RUOYI_USERNAME / RUOYI_PASSWORD "
        "（见 config.py 顶部说明），凭证不写入代码库。"
    )
