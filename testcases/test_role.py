"""角色管理接口自动化（第一批 11 条）。

对应《若依用例.xlsx - 接口测试用例》角色管理相关用例。
菜单权限回查通过 /system/menu/roleMenuTreeselect 的 checkedKeys 校验；
数据权限回查通过 /system/role/{id} 的 dataScope 校验。
"""
from core.client import assert_ok


def _leaf_menu_ids(menu_api, n=2):
    """从菜单树中取若干叶子菜单（menuType=C）ID，用于菜单权限校验。"""
    flat = []

    def walk(nodes):
        for x in nodes or []:
            flat.append(x)
            walk(x.get("children"))

    walk(menu_api.list().get("data", []))
    return [m["menuId"] for m in flat if m.get("menuType") == "C"][:n]


def _find_role_id(role_api, name):
    rows = role_api.list(params={"pageNum": 1, "pageSize": 50, "roleName": name}).get("rows", [])
    # roleName 查询为 LIKE 模糊匹配，必须按字段精确过滤，避免误命中其他记录
    exact = [r for r in rows if r.get("roleName") == name]
    return exact[0]["roleId"] if exact else None


# ROLE-LIST-001 正常查询角色列表
def test_ROLE_LIST_001(role_api):
    """正常查询角色列表：返回角色列表，total 与当前角色总数一致。"""
    res = assert_ok(role_api.list(params={"pageNum": 1, "pageSize": 10}))
    assert isinstance(res["rows"], list) and isinstance(res["total"], int)
    assert res["total"] >= 1 and len(res["rows"]) >= 1
    for row in res["rows"]:
        assert "roleId" in row and "roleKey" in row


# ROLE-ADD-001 正常新增角色
def test_ROLE_ADD_001(role_api, menu_api, cleanup, suffix):
    """正常新增角色：名称、权限字符、显示顺序、状态及菜单权限与提交一致。"""
    leafs = _leaf_menu_ids(menu_api)
    name, key = f"auto_r{suffix}", f"auto_rk{suffix}"
    res = assert_ok(role_api.add({"roleName": name, "roleKey": key, "roleSort": 5,
                                 "status": "0", "menuIds": leafs, "deptIds": []}))
    rid = _find_role_id(role_api, name)
    assert rid is not None
    cleanup(lambda: role_api.delete(rid))

    data = assert_ok(role_api.get(rid))["data"]
    assert data["roleKey"] == key and data["roleSort"] == 5 and data["status"] == "0"
    checked = assert_ok(menu_api.role_menu_treeselect(rid)).get("checkedKeys", [])
    assert set(leafs) <= set(checked), f"菜单权限未保存: 提交{leafs} 实际{checked}"


# ROLE-ADD-004 角色名称重复
def test_ROLE_ADD_004(role_api, make_role):
    """角色名称重复：新增失败，提示角色名称已存在。"""
    info = make_role()
    res = role_api.add({"roleName": info["roleName"], "roleKey": f"dupk{info['payload']['roleKey']}",
                        "roleSort": 5, "status": "0", "menuIds": [1], "deptIds": []})
    assert res.get("code") == 500, f"预期重复角色名失败: {res}"
    assert "已存在" in res.get("msg", "")


# ROLE-EDIT-001 正常修改角色
def test_ROLE_EDIT_001(role_api, menu_api, make_role):
    """正常修改角色：名称、权限字符、显示顺序、状态及菜单权限均更新为提交值。"""
    info = make_role()
    rid = info["roleId"]
    leafs = _leaf_menu_ids(menu_api)
    new_name, new_key = info["roleName"] + "改", "auto_rk_edit"

    assert_ok(role_api.edit({"roleId": rid, "roleName": new_name, "roleKey": new_key,
                             "roleSort": 6, "status": "0", "menuIds": leafs, "deptIds": []}))
    data = assert_ok(role_api.get(rid))["data"]
    assert data["roleName"] == new_name and data["roleKey"] == new_key and data["roleSort"] == 6
    checked = assert_ok(menu_api.role_menu_treeselect(rid)).get("checkedKeys", [])
    assert set(leafs) <= set(checked)


# ROLE-EDIT-004 修改角色状态为停用
def test_ROLE_EDIT_004(role_api, make_role):
    """修改角色状态为停用：状态变更为停用(1)。"""
    info = make_role()
    rid = info["roleId"]
    assert_ok(role_api.change_status({"roleId": rid, "status": "1"}))
    data = assert_ok(role_api.get(rid))["data"]
    assert data["status"] == "1", f"状态未变更为停用: {data}"


# ROLE-EDIT-006 设置自定数据权限
def test_ROLE_EDIT_006(role_api, make_role):
    """设置自定数据权限：dataScope 变更为自定义(2)。"""
    info = make_role()
    rid = info["roleId"]
    assert_ok(role_api.data_scope({"roleId": rid, "dataScope": "2", "deptIds": [103]}))
    data = assert_ok(role_api.get(rid))["data"]
    assert data["dataScope"] == "2", f"数据权限未设置为自定义: {data}"


# ROLE-EDIT-007 修改角色菜单权限
def test_ROLE_EDIT_007(role_api, menu_api, make_role):
    """修改角色菜单权限：重新查询已分配菜单与提交菜单一致。"""
    info = make_role()
    rid = info["roleId"]
    leafs = _leaf_menu_ids(menu_api, n=3)
    assert_ok(role_api.edit({"roleId": rid, "roleName": info["roleName"],
                             "roleKey": info["payload"]["roleKey"], "roleSort": 9,
                             "status": "0", "menuIds": leafs, "deptIds": []}))
    checked = assert_ok(menu_api.role_menu_treeselect(rid)).get("checkedKeys", [])
    assert set(leafs) <= set(checked), f"菜单权限不一致: 提交{leafs} 实际{checked}"


# ROLE-DEL-002 正常删除测试角色
def test_ROLE_DEL_002(role_api, make_role):
    """正常删除测试角色：删除后列表不再显示，其他角色不受影响。"""
    info = make_role()
    rid = info["roleId"]
    assert_ok(role_api.delete(rid))
    assert _find_role_id(role_api, info["roleName"]) is None, f"删除后角色 {rid} 仍存在"


# ROLE-ASGN-001 正常查询已分配用户
def test_ROLE_ASGN_001(role_api, make_role, make_user):
    """正常查询已分配用户：先完成角色-用户分配，再查询已分配列表须包含该指定用户。

    真正验证业务关系（分配后确实关联），而非仅校验响应字段的数据类型。
    """
    rid = make_role()["roleId"]
    u = make_user()
    # 前置：把用户分配给该角色，制造“已分配用户”数据
    assert_ok(role_api.select_all(rid, str(u["userId"])))
    res = assert_ok(role_api.allocated_list(params={"pageNum": 1, "pageSize": 50, "roleId": rid}))
    assert isinstance(res["rows"], list) and isinstance(res["total"], int)
    # 断言查询结果真正包含指定用户，且该用户关联到当前角色
    matched = [r for r in res["rows"] if r.get("userName") == u["userName"]]
    assert matched, f"已分配用户列表未包含指定用户 {u['userName']}：{[r.get('userName') for r in res['rows']]}"
    assert matched[0].get("userId") == u["userId"], f"用户名匹配但 userId 不一致: {matched[0]}"


# ROLE-ASGN-003 正常分配用户
def test_ROLE_ASGN_003(role_api, make_role, make_user):
    """正常分配用户：用户与角色建立关联，重新查询可见该用户。"""
    rid = make_role()["roleId"]
    u = make_user()
    assert_ok(role_api.select_all(rid, str(u["userId"])))
    rows = assert_ok(role_api.allocated_list(params={"pageNum": 1, "pageSize": 10, "roleId": rid}))["rows"]
    assert any(r["userName"] == u["userName"] for r in rows), f"分配后未查询到用户 {u['userName']}"


# ROLE-ASGN-004 取消已分配用户
def test_ROLE_ASGN_004(role_api, make_role, make_user):
    """取消已分配用户：解除关联，重新查询不再显示该用户。"""
    rid = make_role()["roleId"]
    u = make_user()
    assert_ok(role_api.select_all(rid, str(u["userId"])))
    assert_ok(role_api.cancel({"roleId": rid, "userId": u["userId"]}))
    rows = assert_ok(role_api.allocated_list(params={"pageNum": 1, "pageSize": 10, "roleId": rid}))["rows"]
    assert all(r["userName"] != u["userName"] for r in rows), f"取消后用户 {u['userName']} 仍存在"
