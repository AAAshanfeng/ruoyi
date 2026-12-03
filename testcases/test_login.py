"""登录接口（/captchaImage、/login）专项测试。

与 conftest 中作为“前置认证基础设施”的 session Token fixture 不同：
  - Token fixture（core/auth.TokenProvider）只为其他接口用例提供已登录身份，
    其 login() 仅在“成功”时返回 token，不覆盖失败场景；
  - 本文件验证“登录”这一业务功能本身：正确凭证登录成功、错误密码/错误验证码被拒绝。

约束：验证码 code 与 uuid 均【动态】获取（验证码答案从后端 Redis 读取），
不硬编码验证码或 Token；账号密码来自环境变量（见根目录 config.py）。
"""
import json

import pytest
import redis
import requests

from config import CONFIG


class LoginClient:
    """登录场景专用客户端：动态取码、直接调用 /login 并返回原始业务响应。

    不复用 RuoYiClient（后者会自动注入 Token，且面向已认证接口）。
    """

    def __init__(self, config):
        env = config["env"]
        self.base_url = env["base_url"].rstrip("/")
        self.timeout = env.get("timeout", 15)
        self.username = config["auth"]["username"]
        self.password = config["auth"]["password"]
        rc = config["redis"]
        self.key_prefix = rc.get("captcha_key_prefix", "captcha_codes:")
        self.redis = redis.Redis(
            host=rc["host"], port=rc["port"], db=rc.get("db", 0),
            password=rc.get("password") or None,
            socket_connect_timeout=5, decode_responses=True,
        )

    def fetch_captcha(self):
        """动态获取验证码：返回 (uuid, captchaEnabled)。"""
        data = requests.get(f"{self.base_url}/captchaImage", timeout=self.timeout).json()
        return data.get("uuid"), data.get("captchaEnabled", True)

    def read_code(self, uuid):
        """从 Redis 读取该 uuid 对应的真实验证码答案（去 JSON 引号）。"""
        raw = self.redis.get(f"{self.key_prefix}{uuid}")
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return raw

    def login(self, username, password, code=None, uuid=None):
        payload = {"username": username, "password": password}
        if code is not None:
            payload["code"] = code
        if uuid is not None:
            payload["uuid"] = uuid
        return requests.post(f"{self.base_url}/login", json=payload, timeout=self.timeout).json()


@pytest.fixture
def login_client():
    return LoginClient(CONFIG)


# LOGIN-001 使用正确账号、密码、验证码登录成功
def test_LOGIN_001(login_client):
    """正确凭证登录：返回 code=200 且携带 token。"""
    uuid, enabled = login_client.fetch_captcha()
    if enabled:
        code = login_client.read_code(uuid)
        assert code is not None, "未能从 Redis 读取到验证码答案，环境可能异常"
        res = login_client.login(login_client.username, login_client.password, code=code, uuid=uuid)
    else:
        res = login_client.login(login_client.username, login_client.password)
    assert res.get("code") == 200, f"正确凭证应登录成功，实际: {res}"
    assert res.get("token"), f"登录成功应返回 token，实际: {res}"


# LOGIN-002 密码错误
def test_LOGIN_002(login_client):
    """密码错误：登录失败（code=500、无 token），并提示用户名或密码错误。"""
    uuid, enabled = login_client.fetch_captcha()
    bad_pwd = "wrong_pwd_" + str(uuid)
    if enabled:
        code = login_client.read_code(uuid)
        assert code is not None, "未能从 Redis 读取到验证码答案，环境可能异常"
        res = login_client.login(login_client.username, bad_pwd, code=code, uuid=uuid)
    else:
        res = login_client.login(login_client.username, bad_pwd)
    assert res.get("code") == 500, f"错误密码应登录失败，实际: {res}"
    assert not res.get("token"), f"错误密码不应返回 token，实际: {res}"
    assert "密码" in res.get("msg", "") or "用户" in res.get("msg", ""), (
        f"预期提示与账号/密码相关，实际 msg: {res.get('msg')}"
    )


# LOGIN-003 验证码错误
def test_LOGIN_003(login_client):
    """验证码错误：登录失败（code=500、无 token）。

    动态取 uuid，但故意提交一个与该 uuid 真实答案不同的验证码，
    以隔离“验证码校验”环节（保证不硬编码正确 code）。
    """
    uuid, enabled = login_client.fetch_captcha()
    if not enabled:
        pytest.skip("当前环境已关闭验证码，跳过验证码错误场景")
    real = login_client.read_code(uuid)
    assert real is not None, "未能从 Redis 读取到验证码答案，环境可能异常"
    # 构造一个必然与真实答案不同的错误验证码（不硬编码正确值）
    wrong = f"{real}9"
    res = login_client.login(login_client.username, login_client.password, code=wrong, uuid=uuid)
    assert res.get("code") == 500, f"错误验证码应登录失败，实际: {res}"
    assert not res.get("token"), f"错误验证码不应返回 token，实际: {res}"
    assert "验证码" in res.get("msg", ""), f"预期提示验证码错误，实际 msg: {res.get('msg')}"


# LOGIN-004 验证码为空（必填校验）
def test_LOGIN_004(login_client):
    """开启验证码时，不提交 code：应被拦截（code=500、无 token）。"""
    uuid, enabled = login_client.fetch_captcha()
    if not enabled:
        pytest.skip("当前环境已关闭验证码，跳过验证码必填场景")
    res = login_client.login(login_client.username, login_client.password, code="", uuid=uuid)
    assert res.get("code") == 500, f"验证码为空应登录失败，实际: {res}"
    assert not res.get("token"), f"验证码为空不应返回 token，实际: {res}"
