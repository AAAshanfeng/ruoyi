"""公共请求封装：统一处理请求头、Token、响应解析与断言。

若依后端约定：HTTP 状态码恒为 200，真实结果在业务字段 code 中
（200=成功，500=业务失败，401=未认证）。因此断言必须校验 code 及业务数据，
而不能只看 HTTP 状态码。

实现要点：
  - 使用 requests.Session() 复用 TCP 连接（keep-alive）；
  - get / post / put / delete 四个方法各自直接调用 requests 对应动词，直观好懂；
  - 断言辅助为普通函数（assert_ok / assert_biz_error / assert_unauthorized）。
"""
import requests


class RuoYiClient:

    def __init__(self, base_url, timeout=15):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.token = None  # 由 conftest 的 client fixture 注入
        self.session = requests.Session()  # 连接复用
        self.last_response = None  # 最近一次原始 Response，便于调试

    def _url(self, path):
        return f"{self.base_url}{path}"

    def _headers(self, headers, with_token):
        """组装请求头：需要时自动带上 Bearer Token。"""
        h = dict(headers) if headers else {}
        if with_token and self.token and "Authorization" not in h:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def _parse(self, resp):
        """解析响应为业务字典；非 JSON 时给出可定位的错误信息。"""
        self.last_response = resp
        try:
            body = resp.json()
        except ValueError:
            if resp.status_code >= 400:
                resp.raise_for_status()
            raise AssertionError(
                f"接口未返回 JSON: HTTP={resp.status_code} 响应体={resp.text[:200]}"
            )
        if not isinstance(body, dict):
            body = {"data": body}
        return body

    # ---------------- 四个基本请求方法 ----------------
    def get(self, path, params=None, headers=None, with_token=True):
        resp = self.session.get(self._url(path), params=params,
                                headers=self._headers(headers, with_token),
                                timeout=self.timeout)
        return self._parse(resp)

    def post(self, path, json=None, params=None, headers=None, with_token=True):
        resp = self.session.post(self._url(path), json=json, params=params,
                                 headers=self._headers(headers, with_token),
                                 timeout=self.timeout)
        return self._parse(resp)

    def put(self, path, json=None, params=None, headers=None, with_token=True):
        resp = self.session.put(self._url(path), json=json, params=params,
                                headers=self._headers(headers, with_token),
                                timeout=self.timeout)
        return self._parse(resp)

    def delete(self, path, json=None, headers=None, with_token=True):
        resp = self.session.delete(self._url(path), json=json,
                                   headers=self._headers(headers, with_token),
                                   timeout=self.timeout)
        return self._parse(resp)

    def close(self):
        self.session.close()


# ---------------- 断言辅助（普通函数） ----------------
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
    传入 path_contains 时，校验该请求路径确实出现在提示中（参数真正参与断言）。
    """
    assert result.get("code") == 401, f"{msg_prefix}预期 code=401，实际: {result}"
    msg = result.get("msg", "")
    assert "认证失败" in msg, f"{msg_prefix}预期认证失败提示，实际 msg: {msg}"
    if path_contains:
        assert path_contains in msg, (
            f"{msg_prefix}预期错误信息包含请求路径 '{path_contains}'，实际 msg: {msg}"
        )
    return result
