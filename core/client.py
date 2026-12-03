"""公共请求封装：统一处理请求头、Token、响应解析与断言。

若依后端约定：HTTP 状态码恒为 200，真实结果在业务字段 code 中
（200=成功，500=业务失败，401=未认证）。因此断言必须校验 code 及业务数据，
而不能只看 HTTP 状态码。
"""
import requests


class RuoYiClient:

    def __init__(self, base_url, timeout=15):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.token = None  # 由 Token fixture 注入

    # ---------------- 底层请求 ----------------
    def request(self, method, path, params=None, json=None, headers=None,
                with_token=True):
        url = f"{self.base_url}{path}"
        h = dict(headers) if headers else {}
        if with_token and self.token and "Authorization" not in h:
            h["Authorization"] = f"Bearer {self.token}"

        resp = requests.request(
            method=method,
            url=url,
            params=params,
            json=json,
            headers=h,
            timeout=self.timeout,
        )
        # 若依接口始终返回 JSON 信封
        try:
            return resp.json()
        except ValueError:
            resp.raise_for_status()
            raise AssertionError(f"接口未返回 JSON: {method} {path} -> {resp.text[:200]}")

    def get(self, path, params=None, headers=None, with_token=True):
        return self.request("GET", path, params=params, headers=headers, with_token=with_token)

    def post(self, path, json=None, params=None, headers=None, with_token=True):
        return self.request("POST", path, params=params, json=json, headers=headers, with_token=with_token)

    def put(self, path, json=None, params=None, headers=None, with_token=True):
        return self.request("PUT", path, params=params, json=json, headers=headers, with_token=with_token)

    def delete(self, path, json=None, headers=None, with_token=True):
        return self.request("DELETE", path, json=json, headers=headers, with_token=with_token)


# ---------------- 断言辅助 ----------------
def assert_ok(result, msg_prefix=""):
    """断言业务成功（code==200）。"""
    assert result.get("code") == 200, f"{msg_prefix}预期 code=200，实际: {result}"
    return result


def assert_biz_error(result, expect_msg_contains=None, msg_prefix=""):
    """断言业务失败（code==500），并可校验提示文案包含关键字。"""
    assert result.get("code") == 500, f"{msg_prefix}预期 code=500，实际: {result}"
    if expect_msg_contains:
        assert expect_msg_contains in result.get("msg", ""), (
            f"{msg_prefix}预期提示包含 '{expect_msg_contains}'，实际: {result.get('msg')}"
        )
    return result


def assert_unauthorized(result, path_contains=None, msg_prefix=""):
    """断言未认证（code==401）。"""
    assert result.get("code") == 401, f"{msg_prefix}预期 code=401，实际: {result}"
    if path_contains:
        assert "认证失败" in result.get("msg", ""), (
            f"{msg_prefix}预期认证失败提示，实际: {result.get('msg')}"
        )
    return result
