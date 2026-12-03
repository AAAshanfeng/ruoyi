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
        self.base_url = config["env"]["base_url"].rstrip("/")
        self.timeout = config["env"].get("timeout", 15)
        self.username = config["auth"]["username"]
        self.password = config["auth"]["password"]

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
        """取验证码，返回 (uuid, captchaEnabled)。"""
        data = requests.get(f"{self.base_url}/captchaImage", timeout=self.timeout).json()
        return data.get("uuid"), data.get("captchaEnabled", True)

    def _read_code(self, uuid):
        """从 Redis 读该 uuid 的验证码答案；若依存的是 JSON 字符串（如 '"3"'），需去引号。"""
        raw = self.redis.get(f"{self.key_prefix}{uuid}")
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return raw

    def _post_login(self, code=None, uuid=None):
        """调 /login 并返回业务响应字典。"""
        payload = {"username": self.username, "password": self.password}
        if code is not None:
            payload["code"] = code
            payload["uuid"] = uuid
        resp = requests.post(f"{self.base_url}/login", json=payload, timeout=self.timeout)
        return resp.json()

    def login(self, max_retry=5):
        """登录成功返回 token；最多重试 max_retry 次（应对 Redis 偶发读不到答案）。"""
        last_error = None
        for _ in range(max_retry):
            uuid, enabled = self._get_captcha()
            if not enabled:
                # 环境已关闭验证码：不带 code/uuid 直接登录
                resp = self._post_login()
            else:
                code = self._read_code(uuid)
                if code is None:
                    last_error = "Redis 未取到验证码答案"
                    continue
                resp = self._post_login(code, uuid)

            if resp.get("code") == 200 and resp.get("token"):
                return resp["token"]
            last_error = resp.get("msg")
        raise RuntimeError(f"登录失败（重试 {max_retry} 次）：{last_error}")
