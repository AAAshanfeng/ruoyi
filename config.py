"""全局环境配置（唯一配置入口）。

管理：Base URL、超时、登录账号密码、Redis 连接。

安全约定：
  - 账号密码【只从环境变量读取】，本文件不含明文凭证，可安全提交到 Git；
  - 运行前先设置环境变量（PowerShell 示例，填写你所连环境的真实登录账号，勿写入代码）：
      $env:RUOYI_USERNAME = "<登录账号>"
      $env:RUOYI_PASSWORD = "<登录密码>"
  - 非敏感项（URL/超时/Redis）也有默认值（本地开发环境），换环境时
    用环境变量覆盖：RUOYI_BASE_URL / RUOYI_TIMEOUT / RUOYI_REDIS_HOST /
    RUOYI_REDIS_PORT / RUOYI_REDIS_DB / RUOYI_REDIS_PASSWORD
"""
import os

# ---------------- 非敏感配置：默认值即本地开发环境 ----------------
# 前端 nginx 代理入口（与用例表 URL 一致，走 /dev-api 前缀）
BASE_URL = os.environ.get("RUOYI_BASE_URL", "http://localhost/dev-api")
TIMEOUT = int(os.environ.get("RUOYI_TIMEOUT", "15"))

REDIS_HOST = os.environ.get("RUOYI_REDIS_HOST", "localhost")
REDIS_PORT = int(os.environ.get("RUOYI_REDIS_PORT", "6379"))
REDIS_DB = int(os.environ.get("RUOYI_REDIS_DB", "0"))
REDIS_PASSWORD = os.environ.get("RUOYI_REDIS_PASSWORD") or None
# 验证码答案在 Redis 中的 key 前缀（若依固定约定：captcha_codes::{uuid}）
CAPTCHA_KEY_PREFIX = "captcha_codes:"

# ---------------- 登录凭证：只从环境变量读取，不落盘 ----------------
USERNAME = os.environ.get("RUOYI_USERNAME")
PASSWORD = os.environ.get("RUOYI_PASSWORD")
if not USERNAME or not PASSWORD:
    raise RuntimeError(
        "缺少登录凭证：请先设置环境变量 RUOYI_USERNAME / RUOYI_PASSWORD"
        "（见 config.py 顶部说明），凭证不写入代码库。"
    )

# ---------------- 统一配置字典（auth.py / conftest.py / test_login.py 使用） ----------------
CONFIG = {
    "env": {"base_url": BASE_URL, "timeout": TIMEOUT},
    "auth": {"username": USERNAME, "password": PASSWORD},
    "redis": {
        "host": REDIS_HOST,
        "port": REDIS_PORT,
        "db": REDIS_DB,
        "password": REDIS_PASSWORD,
        "captcha_key_prefix": CAPTCHA_KEY_PREFIX,
    },
}
