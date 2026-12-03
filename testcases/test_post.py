"""岗位管理接口自动化（第一批 4 条）。

对应《若依用例.xlsx》岗位管理相关用例。
"""
from core.client import assert_ok


def _find_post(post_api, code):
    rows = post_api.list(params={"pageNum": 1, "pageSize": 50, "postCode": code}).get("rows", [])
    # postCode 查询为 LIKE 模糊匹配，按字段精确过滤，避免误命中其他记录
    exact = [r for r in rows if r.get("postCode") == code]
    return exact[0] if exact else None


# POST-LIST-001 正常查询岗位列表
def test_POST_LIST_001(post_api):
    """正常查询岗位列表：返回岗位列表及正确总数。"""
    res = assert_ok(post_api.list(params={"pageNum": 1, "pageSize": 10}))
    assert isinstance(res["rows"], list) and isinstance(res["total"], int)
    assert res["total"] >= 1
    for row in res["rows"]:
        assert "postId" in row and "postCode" in row and "postName" in row


# POST-ADD-001 正常新增岗位
def test_POST_ADD_001(post_api, cleanup, suffix):
    """正常新增岗位：postName/postSort/status 与提交一致。"""
    code = f"auto_p{suffix}"
    assert_ok(post_api.add({"postCode": code, "postName": "auto岗位", "postSort": 5, "status": "0"}))
    row = _find_post(post_api, code)
    assert row is not None, f"未能回查到岗位 {code}"
    cleanup(lambda: post_api.delete(row["postId"]))
    assert row["postName"] == "auto岗位" and row["postSort"] == 5 and row["status"] == "0"


# POST-EDIT-001 正常修改岗位
def test_POST_EDIT_001(post_api, make_post):
    """正常修改岗位：postName/postSort 更新为提交值。"""
    info = make_post()
    pid, code = info["postId"], info["postCode"]
    assert_ok(post_api.edit({"postId": pid, "postCode": code, "postName": "auto岗位改",
                             "postSort": 6, "status": "0"}))
    row = _find_post(post_api, code)
    assert row["postName"] == "auto岗位改" and row["postSort"] == 6


# POST-DEL-002 正常删除未分配用户的测试岗位
def test_POST_DEL_002(post_api, make_post):
    """正常删除未分配用户的测试岗位：删除后列表不再包含。"""
    info = make_post()
    pid, code = info["postId"], info["postCode"]
    assert_ok(post_api.delete(pid))
    assert _find_post(post_api, code) is None, f"删除后岗位 {code} 仍存在"
