"""Token 获取与管理。

若依登录流程：
  1) GET /captchaImage -> {code, img(base64), uuid, captchaEnabled}
  2) 验证码答案由后端计算并存入 Redis: key = captcha_codes::{uuid}
  3) POST /login {username, password, code, uuid} -> {code:200, token}

本模块从 Redis 读取真实验证码答案（而非 OCR 猜测），保证登录稳定可重复。
Token 不硬编码；账号密码由根目录 config.py 从环境变量读取。
"""
import json

import redis
import requests


class TokenProvider:

    def __init__(self, config):
        env = config["env"]
        self.base_url = env["base_url"].rstrip("/")
        self.timeout = env.get("timeout", 15)

        auth = config["auth"]
        self.username = auth["username"]
        self.password = auth["password"]

        rc = config["redis"]
        self.key_prefix = rc.get("captcha_key_prefix", "captcha_codes:")
        self.redis = redis.Redis(
            host=rc["host"],
            port=rc["port"],
            db=rc.get("db", 0),
            password=rc.get("password") or None,
            socket_connect_timeout=5,
            decode_responses=True,
        )

    def _get_captcha(self):
        data = requests.get(f"{self.base_url}/captchaImage", timeout=self.timeout).json()
        return data.get("uuid"), data.get("captchaEnabled", True)

    def _read_code(self, uuid):
        raw = self.redis.get(f"{self.key_prefix}{uuid}")
        if raw is None:
            return None
        # 若依使用 JSON 序列化字符串，值形如 '"3"'，需去引号
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return raw

    def login(self, max_retry=5):
        last = None
        for _ in range(max_retry):
            uuid, enabled = self._get_captcha()
            if not enabled:
                # 环境已关闭验证码，直接登录
                resp = requests.post(
                    f"{self.base_url}/login",
                    json={"username": self.username, "password": self.password},
                    timeout=self.timeout,
                ).json()
            else:
                code = self._read_code(uuid)
                if code is None:
                    last = "Redis 未取到验证码答案"
                    continue
                resp = requests.post(
                    f"{self.base_url}/login",
                    json={
                        "username": self.username,
                        "password": self.password,
                        "code": code,
                        "uuid": uuid,
                    },
                    timeout=self.timeout,
                ).json()

            if resp.get("code") == 200 and resp.get("token"):
                return resp["token"]
            last = resp.get("msg")
        raise RuntimeError(f"登录失败（重试 {max_retry} 次）：{last}")
