"""菜单管理接口自动化（第一批 5 条）。

对应《若依用例.xlsx》菜单管理相关用例。菜单列表 /system/menu/list 返回 data 扁平列表，
回查通过 menuName 精确定位新建菜单。
"""
from core.client import assert_ok
from utils.tree import find_by


def _find_menu(menu_api, name):
    return find_by(menu_api.list(params={"menuName": name}).get("data", []), "menuName", name)


# MENU-LIST-001 正常查询菜单列表
def test_MENU_LIST_001(menu_api):
    """正常查询菜单列表：返回菜单列表，含菜单层级字段。"""
    res = assert_ok(menu_api.list())
    data = res.get("data")
    assert isinstance(data, list) and len(data) >= 1
    for node in data:
        assert "menuId" in node and "menuName" in node and "parentId" in node
    # 已知顶级菜单“系统管理”应存在
    assert find_by(data, "menuName", "系统管理") is not None


# MENU-ADD-001 正常新增目录
def test_MENU_ADD_001(menu_api, cleanup, suffix):
    """正常新增目录：parentId/path/orderNum/status 与提交一致。"""
    name, path = f"auto_dir{suffix}", f"autodir{suffix}"
    assert_ok(menu_api.add({"menuName": name, "parentId": 0, "orderNum": 9,
                            "path": path, "menuType": "M", "status": "0"}))
    node = _find_menu(menu_api, name)
    assert node is not None, f"未能回查到目录 {name}"
    cleanup(lambda: menu_api.delete(node["menuId"]))

    detail = assert_ok(menu_api.get(node["menuId"]))["data"]
    assert detail["parentId"] == 0 and detail["path"] == path
    assert detail["orderNum"] == 9 and detail["menuType"] == "M" and detail["status"] == "0"


# MENU-ADD-002 正常新增菜单
def test_MENU_ADD_002(menu_api, cleanup, suffix):
    """正常新增菜单：path/component/menuType/status 与提交一致。"""
    name, path = f"auto_menu{suffix}", f"automenu{suffix}"
    assert_ok(menu_api.add({"menuName": name, "parentId": 0, "orderNum": 9, "path": path,
                            "component": "system/test/index", "menuType": "C", "status": "0"}))
    node = _find_menu(menu_api, name)
    assert node is not None, f"未能回查到菜单 {name}"
    cleanup(lambda: menu_api.delete(node["menuId"]))

    detail = assert_ok(menu_api.get(node["menuId"]))["data"]
    assert detail["path"] == path and detail["component"] == "system/test/index"
    assert detail["menuType"] == "C" and detail["status"] == "0"


# MENU-EDIT-001 正常修改菜单
def test_MENU_EDIT_001(menu_api, make_menu):
    """正常修改菜单：menuName/path/orderNum 更新为提交值。"""
    node = make_menu(menuType="C", component="system/test/index")
    mid = node["menuId"]
    new_name, new_path = node["menuName"] + "改", node["payload"]["path"] + "_edit"

    assert_ok(menu_api.edit({"menuId": mid, "menuName": new_name, "parentId": 0,
                             "orderNum": 2, "path": new_path, "menuType": "C",
                             "component": "system/test/index", "status": "0"}))
    detail = assert_ok(menu_api.get(mid))["data"]
    assert detail["menuName"] == new_name and detail["path"] == new_path and detail["orderNum"] == 2


# MENU-DEL-003 删除无子菜单的菜单
def test_MENU_DEL_003(menu_api, make_menu):
    """删除无子菜单的菜单：删除后菜单列表不再包含该菜单。"""
    node = make_menu(menuType="C", component="system/test/index")
    mid, name = node["menuId"], node["menuName"]
    assert_ok(menu_api.delete(mid))
    assert _find_menu(menu_api, name) is None, f"删除后菜单 {name} 仍存在"
