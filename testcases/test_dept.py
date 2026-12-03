"""部门管理接口自动化（第一批 5 条）。

对应《若依用例.xlsx》部门管理相关用例。部门列表 /system/dept/list 返回 data 树形结构，
回查通过 deptName 在展平后的树中精确定位。
"""
from core.client import assert_ok
from utils.tree import find_by


def _find_dept(dept_api, name):
    return find_by(dept_api.list(params={"deptName": name}).get("data", []), "deptName", name)


# DEPT-LIST-001 正常查询部门列表
def test_DEPT_LIST_001(dept_api):
    """正常查询部门列表：返回部门树，层级及父子关系正确。"""
    res = assert_ok(dept_api.list())
    data = res.get("data")
    assert isinstance(data, list) and len(data) >= 1
    # 根部门（deptId=100）应存在
    assert find_by(data, "deptId", 100) is not None
    for node in data:
        assert "deptId" in node and "deptName" in node and "parentId" in node


# DEPT-ADD-001 正常新增顶级部门
def test_DEPT_ADD_001(dept_api, cleanup, suffix):
    """正常新增顶级部门：parentId 归属正确，其他字段与提交一致。"""
    name = f"auto_d{suffix}"
    assert_ok(dept_api.add({"parentId": 100, "deptName": name, "orderNum": 9, "status": "0"}))
    node = _find_dept(dept_api, name)
    assert node is not None, f"未能回查到部门 {name}"
    cleanup(lambda: dept_api.delete(node["deptId"]))
    assert node["parentId"] == 100 and node["orderNum"] == 9 and node["status"] == "0"


# DEPT-ADD-002 正常新增子部门
def test_DEPT_ADD_002(dept_api, make_dept):
    """正常新增子部门：子部门归属于指定上级部门。"""
    parent = make_dept()
    child = make_dept(parentId=parent["deptId"], deptName=parent["deptName"] + "_c")
    node = _find_dept(dept_api, child["deptName"])
    assert node is not None
    assert node["parentId"] == parent["deptId"], "子部门未正确归属上级"


# DEPT-EDIT-001 正常修改部门
def test_DEPT_EDIT_001(dept_api, make_dept):
    """正常修改部门：deptName/orderNum 更新为提交值。"""
    node = make_dept()
    did = node["deptId"]
    new_name = node["deptName"] + "改"

    assert_ok(dept_api.edit({"deptId": did, "parentId": 100, "deptName": new_name,
                             "orderNum": 3, "status": "0"}))
    updated = _find_dept(dept_api, new_name)
    assert updated is not None and updated["orderNum"] == 3


# DEPT-DEL-004 正常删除无下级且无用户的测试部门
def test_DEPT_DEL_004(dept_api, make_dept):
    """正常删除无下级且无用户的测试部门：删除后列表不再包含。"""
    node = make_dept()
    did, name = node["deptId"], node["deptName"]
    assert_ok(dept_api.delete(did))
    assert _find_dept(dept_api, name) is None, f"删除后部门 {name} 仍存在"
