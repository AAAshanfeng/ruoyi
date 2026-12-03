"""用户管理接口自动化（第一批 8 条）。

用例编号 / 场景 / 预期结果均严格对应《若依用例.xlsx - 接口测试用例》。
断言校验业务 code 与关键数据字段，而非仅 HTTP 状态码。
"""
import pytest

from core.client import assert_ok, assert_unauthorized


def _find_user_id(user_api, name):
    rows = user_api.list(params={"pageNum": 1, "pageSize": 50, "userName": name}).get("rows", [])
    # 若依 userName 查询为 LIKE 模糊匹配，必须按字段精确过滤，避免误命中其他记录
    exact = [r for r in rows if r.get("userName") == name]
    return exact[0]["userId"] if exact else None


# USER-LIST-001 正常查询用户列表
def test_USER_LIST_001(user_api):
    """正常查询用户列表：返回用户列表，结构正确。"""
    res = assert_ok(user_api.list(params={"pageNum": 1, "pageSize": 10}))
    assert "rows" in res and isinstance(res["rows"], list)
    assert isinstance(res["total"], int) and res["total"] >= 1
    assert len(res["rows"]) <= 10
    for row in res["rows"]:
        assert "userName" in row and "userId" in row


# USER-LIST-003 不传 Token / USER-LIST-004 无效 Token
@pytest.mark.parametrize(
    "headers, case_id",
    [
        ({}, "USER-LIST-003"),                              # 不传 Token
        ({"Authorization": "Bearer abc123"}, "USER-LIST-004"),  # 无效 Token
    ],
    ids=["USER-LIST-003_无Token", "USER-LIST-004_无效Token"],
)
def test_USER_LIST_auth_fail(user_api, headers, case_id):
    """未认证/无效 Token 查询用户列表：均返回 code=401，认证失败。"""
    # 显式传入请求头（含空 Authorization 场景），绕过 client 自动注入
    res = user_api.c.get("/system/user/list",
                         params={"pageNum": 1, "pageSize": 10},
                         headers=headers, with_token=False)
    assert_unauthorized(res, path_contains="/system/user/list")


# USER-LIST-006 按用户名查询用户
def test_USER_LIST_006(user_api):
    """按用户名 admin 查询：仅返回用户名为 admin 的用户。"""
    res = assert_ok(user_api.list(params={"pageNum": 1, "pageSize": 10, "userName": "admin"}))
    assert res["total"] >= 1
    assert all(r["userName"] == "admin" for r in res["rows"])


# USER-ADD-001 正常新增用户
def test_USER_ADD_001(user_api, cleanup, suffix):
    """正常新增用户：新增成功后回查，用户存在且昵称保存正确。"""
    name = f"auto_u{suffix}"
    res = assert_ok(user_api.add({"userName": name, "nickName": "自动化用户", "password": "123456"}))

    uid = _find_user_id(user_api, name)
    assert uid is not None, f"新增后未能回查到用户 {name}"
    cleanup(lambda: user_api.delete(uid))

    rows = user_api.list(params={"pageNum": 1, "pageSize": 10, "userName": name}).get("rows", [])
    assert len(rows) == 1 and rows[0]["nickName"] == "自动化用户"


# USER-ADD-005 用户名重复
def test_USER_ADD_005(user_api, make_user):
    """用户名重复：新增失败，提示登录账号已存在。"""
    info = make_user()
    res = user_api.add({"userName": info["userName"], "nickName": "dup", "password": "123456"})
    assert res.get("code") == 500, f"预期重复用户名失败，实际: {res}"
    assert "已存在" in res.get("msg", "")


# USER-EDIT-001 正常修改用户昵称
def test_USER_EDIT_001(user_api, make_user):
    """正常修改昵称：修改成功后回查昵称已更新。"""
    info = make_user()
    uid, name = info["userId"], info["userName"]
    new_nick = "自动化昵称改"

    res = assert_ok(user_api.edit({"userId": uid, "userName": name, "nickName": new_nick}))
    detail = assert_ok(user_api.get(uid)).get("data", {})
    assert detail.get("nickName") == new_nick, f"昵称未更新: {detail}"


# USER-DEL-001 正常删除用户
def test_USER_DEL_001(user_api, make_user):
    """正常删除用户：删除后列表不再显示该用户。"""
    info = make_user()
    uid, name = info["userId"], info["userName"]

    assert_ok(user_api.delete(uid))
    rows = user_api.list(params={"pageNum": 1, "pageSize": 10, "userName": name}).get("rows", [])
    assert all(r["userId"] != uid for r in rows), f"删除后用户 {uid} 仍存在"
