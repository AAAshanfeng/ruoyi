"""通知公告接口自动化（第一批 5 条）。

对应《若依用例.xlsx》通知公告相关用例。
"""
from core.client import assert_ok


def _find_notice(notice_api, title):
    rows = notice_api.list(params={"pageNum": 1, "pageSize": 50, "noticeTitle": title}).get("rows", [])
    # noticeTitle 查询为 LIKE 模糊匹配，按字段精确过滤，避免误命中其他记录
    exact = [r for r in rows if r.get("noticeTitle") == title]
    return exact[0] if exact else None


# NOTICE-LIST-001 正常查询公告列表
def test_NOTICE_LIST_001(notice_api):
    """正常查询公告列表：返回列表及正确总数。"""
    res = assert_ok(notice_api.list(params={"pageNum": 1, "pageSize": 10}))
    assert isinstance(res["rows"], list) and isinstance(res["total"], int)
    assert res["total"] >= 1
    for row in res["rows"]:
        assert "noticeId" in row and "noticeTitle" in row


# NOTICE-LIST-006 查询公告详情
def test_NOTICE_LIST_006(notice_api, make_notice):
    """查询公告详情：返回标题、类型、内容与库中记录一致。"""
    info = make_notice()
    nid = info["noticeId"]
    data = assert_ok(notice_api.get(nid)).get("data", {})
    assert data["noticeTitle"] == info["noticeTitle"]
    assert data["noticeType"] == "1"
    assert data["noticeContent"] == "<p>自动化内容</p>"


# NOTICE-ADD-001 正常新增公告
def test_NOTICE_ADD_001(notice_api, cleanup, suffix):
    """正常新增公告：公告类型、内容、状态与提交一致。"""
    title = f"auto公告{suffix}"
    assert_ok(notice_api.add({"noticeTitle": title, "noticeType": "1",
                              "noticeContent": "<p>内容</p>", "status": "0"}))
    row = _find_notice(notice_api, title)
    assert row is not None, f"未能回查到公告 {title}"
    cleanup(lambda: notice_api.delete(row["noticeId"]))
    assert row["noticeType"] == "1" and row["status"] == "0"


# NOTICE-EDIT-001 正常修改公告
def test_NOTICE_EDIT_001(notice_api, make_notice):
    """正常修改公告：标题、类型、内容更新为提交值。"""
    info = make_notice()
    nid = info["noticeId"]
    new_title = info["noticeTitle"] + "改"
    assert_ok(notice_api.edit({"noticeId": nid, "noticeTitle": new_title, "noticeType": "2",
                               "noticeContent": "<p>修改后</p>", "status": "0"}))
    data = assert_ok(notice_api.get(nid)).get("data", {})
    assert data["noticeTitle"] == new_title and data["noticeType"] == "2"
    assert data["noticeContent"] == "<p>修改后</p>"


# NOTICE-DEL-001 删除单条公告
def test_NOTICE_DEL_001(notice_api, make_notice):
    """删除单条公告：删除后列表不再包含。"""
    info = make_notice()
    nid, title = info["noticeId"], info["noticeTitle"]
    assert_ok(notice_api.delete(nid))
    assert _find_notice(notice_api, title) is None, f"删除后公告 {title} 仍存在"
