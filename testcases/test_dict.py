"""字典管理接口自动化（第一批 7 条）。

对应《若依用例.xlsx》字典管理相关用例（字典类型 4 条 + 字典数据 3 条）。
"""
from core.client import assert_ok


def _find_type(dict_api, dtype):
    rows = dict_api.type_list(params={"pageNum": 1, "pageSize": 50, "dictType": dtype}).get("rows", [])
    # dictType 查询为 LIKE 模糊匹配，按字段精确过滤，避免误命中其他记录
    exact = [r for r in rows if r.get("dictType") == dtype]
    return exact[0] if exact else None


def _find_data(dict_api, dtype, dvalue):
    rows = dict_api.data_list(params={"pageNum": 1, "pageSize": 50, "dictType": dtype}).get("rows", [])
    for r in rows:
        # dictType 也为 LIKE 匹配，需同时精确匹配类型与值
        if r.get("dictType") == dtype and str(r.get("dictValue")) == str(dvalue):
            return r
    return None


# DICT-TYPE-001 正常查询字典类型列表
def test_DICT_TYPE_001(dict_api):
    """正常查询字典类型列表：返回列表及正确总数。"""
    res = assert_ok(dict_api.type_list(params={"pageNum": 1, "pageSize": 10}))
    assert isinstance(res["rows"], list) and isinstance(res["total"], int)
    assert res["total"] >= 1
    for row in res["rows"]:
        assert "dictId" in row and "dictType" in row


# DICT-TYPE-006 正常新增字典类型
def test_DICT_TYPE_006(dict_api, cleanup, suffix):
    """正常新增字典类型：dictName/status 与提交一致。"""
    dtype = f"auto_dt{suffix}"
    assert_ok(dict_api.type_add({"dictName": "auto字典", "dictType": dtype, "status": "0"}))
    row = _find_type(dict_api, dtype)
    assert row is not None, f"未能回查到字典类型 {dtype}"
    cleanup(lambda: dict_api.type_delete(row["dictId"]))
    assert row["dictName"] == "auto字典" and row["status"] == "0"


# DICT-TYPE-011 正常修改字典类型
def test_DICT_TYPE_011(dict_api, make_dict_type):
    """正常修改字典类型：dictName/dictType 更新为提交值。"""
    info = make_dict_type()
    did = info["dictId"]
    new_type = info["dictType"] + "_edit"
    assert_ok(dict_api.type_edit({"dictId": did, "dictName": "auto字典改",
                                  "dictType": new_type, "status": "0"}))
    row = _find_type(dict_api, new_type)
    assert row is not None and row["dictName"] == "auto字典改"


# DICT-TYPE-015 删除无字典数据的类型
def test_DICT_TYPE_015(dict_api, make_dict_type):
    """删除无字典数据的类型：删除后列表不再包含。"""
    info = make_dict_type()
    did, dtype = info["dictId"], info["dictType"]
    assert_ok(dict_api.type_delete(did))
    assert _find_type(dict_api, dtype) is None, f"删除后字典类型 {dtype} 仍存在"


# DICT-DATA-001 正常查询字典数据列表
def test_DICT_DATA_001(dict_api):
    """正常查询字典数据列表：返回列表及正确总数。"""
    res = assert_ok(dict_api.data_list(params={"pageNum": 1, "pageSize": 10}))
    assert isinstance(res["rows"], list) and isinstance(res["total"], int)
    assert res["total"] >= 1
    for row in res["rows"]:
        assert "dictCode" in row and "dictType" in row


# DICT-DATA-003 正常新增字典数据
def test_DICT_DATA_003(dict_api, make_dict_type, cleanup, suffix):
    """正常新增字典数据：dictLabel/dictValue/dictSort/status 与提交一致。"""
    dtype = make_dict_type()["dictType"]  # 独立字典类型作为前置
    assert_ok(dict_api.data_add({"dictType": dtype, "dictLabel": "auto标签",
                                 "dictValue": "9", "dictSort": 9, "status": "0"}))
    row = _find_data(dict_api, dtype, "9")
    assert row is not None, f"未能回查到字典数据 (type={dtype})"
    cleanup(lambda: dict_api.data_delete(row["dictCode"]))
    assert row["dictLabel"] == "auto标签" and row["dictSort"] == 9 and row["status"] == "0"


# DICT-DATA-007 正常修改字典数据
def test_DICT_DATA_007(dict_api, make_dict_data):
    """正常修改字典数据：dictLabel/dictSort 更新为提交值。"""
    info = make_dict_data()
    code, dtype = info["dictCode"], info["dictType"]
    assert_ok(dict_api.data_edit({"dictCode": code, "dictType": dtype, "dictLabel": "auto标签改",
                                  "dictValue": info["payload"]["dictValue"], "dictSort": 3, "status": "0"}))
    row = _find_data(dict_api, dtype, info["payload"]["dictValue"])
    assert row["dictLabel"] == "auto标签改" and row["dictSort"] == 3
