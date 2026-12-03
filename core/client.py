"""公共请求封装：统一处理请求头、Token、响应解析与断言。

若依后端约定：HTTP 状态码恒为 200，真实结果在业务字段 code 中
（200=成功，500=业务失败，401=未认证）。因此断言必须校验 code 及业务数据，
而不能只看 HTTP 状态码。

实现要点：
  - 使用 requests.Session() 复用 TCP 连接（keep-alive），减少握手开销。
  - 每次请求把 HTTP 状态码、响应头、响应体预览等非敏感元信息附加到返回结果的
    `_http` 字段，并保留 last_response，便于定位异常（业务断言仍只读 code 等字段）。
"""
import requests


class RuoYiClient:

    def __init__(self, base_url, timeout=15):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.token = None  # 由 Token fixture 注入
        self.session = requests.Session()  # 连接复用
        self.last_response = None  # 最近一次原始 Response，便于调试

    # ---------------- 底层请求 ----------------
    def request(self, method, path, params=None, json=None, headers=None,
                with_token=True):
        url = f"{self.base_url}{path}"
        h = dict(headers) if headers else {}
        if with_token and self.token and "Authorization" not in h:
            h["Authorization"] = f"Bearer {self.token}"

        resp = self.session.request(
            method=method,
            url=url,
            params=params,
            json=json,
            headers=h,
            timeout=self.timeout,
        )
        self.last_response = resp
        return self._parse(resp, method, path)

    def _parse(self, resp, method, path):
        """解析响应为业务字典，并附加 HTTP 元信息用于定位异常。"""
        http_meta = {
            "status": resp.status_code,
            "url": resp.url,
            "headers": dict(resp.headers),
            "elapsed_ms": round(resp.elapsed.total_seconds() * 1000, 1) if resp.elapsed else None,
            "body": resp.text[:1000],
        }
        try:
            body = resp.json()
        except ValueError:
            # 非 JSON 响应：HTTP 层错误优先抛出，其余给出可定位的断言错误
            if resp.status_code >= 400:
                resp.raise_for_status()
            raise AssertionError(
                f"接口未返回 JSON: {method} {path} HTTP={resp.status_code} "
                f"响应体={resp.text[:200]}"
            )
        if not isinstance(body, dict):
            body = {"data": body}
        body["_http"] = http_meta
        return body

    def get(self, path, params=None, headers=None, with_token=True):
        return self.request("GET", path, params=params, headers=headers, with_token=with_token)

    def post(self, path, json=None, params=None, headers=None, with_token=True):
        return self.request("POST", path, params=params, json=json, headers=headers, with_token=with_token)

    def put(self, path, json=None, params=None, headers=None, with_token=True):
        return self.request("PUT", path, params=params, json=json, headers=headers, with_token=with_token)

    def delete(self, path, json=None, headers=None, with_token=True):
        return self.request("DELETE", path, json=json, headers=headers, with_token=with_token)

    def close(self):
        self.session.close()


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
    """断言未认证（code==401）。

    若依 401 响应 msg 形如：“请求访问:/system/user/list，认证失败，无法访问系统资源”。
    当传入 path_contains 时，校验该请求路径确实出现在认证失败提示中（参数实际参与断言）。
    """
    assert result.get("code") == 401, f"{msg_prefix}预期 code=401，实际: {result}"
    msg = result.get("msg", "")
    assert "认证失败" in msg, f"{msg_prefix}预期认证失败提示，实际 msg: {msg}"
    if path_contains:
        assert path_contains in msg, (
            f"{msg_prefix}预期错误信息包含请求路径 '{path_contains}'，实际 msg: {msg}"
        )
    return result
