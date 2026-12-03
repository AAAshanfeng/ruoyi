"""Pytest 全局 fixture。

职责：
  - 管理登录 Token（session 级，基于 Redis 读取验证码答案登录，不硬编码 Token）
  - 提供各模块接口对象
  - 提供“数据工厂”fixture：运行时创建独立测试数据，用例结束后自动清理，
    保证用例数据互不污染、可重复执行。
"""
import itertools
import re
import threading
import time

import allure
import pytest

from config.settings import CONFIG
from core.auth import TokenProvider
from core.client import RuoYiClient
from apis.user_api import UserApi
from apis.role_api import RoleApi
from apis.menu_api import MenuApi
from apis.dept_api import DeptApi
from apis.post_api import PostApi
from apis.dict_api import DictApi
from apis.notice_api import NoticeApi
from utils.tree import find_by

_lock = threading.Lock()
_counter = itertools.count(1)
_START = int(time.time())  # 会话起始时间戳，配合自增序号保证数据命名唯一


# ---------------- Allure 报告自动打标 ----------------
# 按测试文件模块归类的功能域（feature）
_ALLURE_FEATURE = {
    "test_user": "用户管理",
    "test_role": "角色管理",
    "test_menu": "菜单管理",
    "test_dept": "部门管理",
    "test_post": "岗位管理",
    "test_dict": "字典管理",
    "test_notice": "通知公告",
    "test_defect_regression": "缺陷回归（第二批）",
}
# 用例编号中段 -> 操作类型（story）
_ALLURE_ACTION = {
    "LIST": "列表/查询", "QUERY": "查询", "ADD": "新增", "CREATE": "新增",
    "EDIT": "修改", "UPDATE": "修改", "DEL": "删除", "DELETE": "删除",
    "STATUS": "状态变更", "SCOPE": "数据权限", "TREE": "树结构",
}


def _case_id(node):
    """从用例名提取可读的用例编号：优先参数化 id，否则函数名转 XXX-YYY-ZZZ。"""
    m = re.search(r"\[(.+)\]$", node.name)  # 参数化用例的 id（如 USER-LIST-003_无Token）
    if m:
        return m.group(1)
    base = node.name[5:] if node.name.startswith("test_") else node.name
    return base.replace("_", "-")


@pytest.fixture(autouse=True)
def _allure_label(request):
    """为每条用例自动写入 Allure 的 feature / story / title / description，
    集中维护，避免逐个测试函数重复装饰。"""
    node = request.node
    module = node.module.__name__.split(".")[-1]
    feature = _ALLURE_FEATURE.get(module, module)
    cid = _case_id(node)
    # story：按用例编号的操作段归类，无法识别时回退为功能域
    parts = cid.split("-")
    story = _ALLURE_ACTION.get(parts[1].upper(), feature) if len(parts) > 1 else feature
    doc = (node.function.__doc__ or "").strip() if hasattr(node, "function") else ""
    brief = doc.splitlines()[0].strip() if doc else ""
    title = f"{cid}｜{brief}" if brief and brief != cid else cid

    allure.dynamic.feature(feature)
    allure.dynamic.story(story)
    allure.dynamic.title(title)
    allure.dynamic.label("framework", "pytest")
    allure.dynamic.label("owner", "接口自动化")


# ---------------- 基础客户端 / Token ----------------
@pytest.fixture(scope="session")
def client():
    c = RuoYiClient(CONFIG["env"]["base_url"], CONFIG["env"]["timeout"])
    c.token = TokenProvider(CONFIG).login()
    return c


@pytest.fixture(scope="session")
def anon_client():
    """未注入 Token 的客户端，用于认证失败类用例。"""
    return RuoYiClient(CONFIG["env"]["base_url"], CONFIG["env"]["timeout"])


@pytest.fixture
def suffix():
    """每个用例唯一后缀，保证测试数据命名独立、互不冲突。"""
    with _lock:
        n = next(_counter)
    return f"{_START}{n:03d}"


# ---------------- 接口对象 ----------------
@pytest.fixture
def user_api(client):
    return UserApi(client)


@pytest.fixture
def role_api(client):
    return RoleApi(client)


@pytest.fixture
def menu_api(client):
    return MenuApi(client)


@pytest.fixture
def dept_api(client):
    return DeptApi(client)


@pytest.fixture
def post_api(client):
    return PostApi(client)


@pytest.fixture
def dict_api(client):
    return DictApi(client)


@pytest.fixture
def notice_api(client):
    return NoticeApi(client)


# ---------------- 通用清理登记 ----------------
@pytest.fixture
def cleanup():
    """登记需要在用例结束后执行的反向操作（用于“新增即被测动作”的用例）。"""
    actions = []

    def _register(fn):
        actions.append(fn)

    yield _register
    for fn in reversed(actions):
        try:
            fn()
        except Exception:
            pass


# ---------------- 数据工厂（建-用-清） ----------------
@pytest.fixture
def make_user(user_api, suffix):
    created = []

    def _make(**over):
        name = over.get("userName", f"auto_u{suffix}")
        payload = {"userName": name, "nickName": over.get("nickName", "自动化用户"),
                   "password": over.get("password", "123456")}
        payload.update(over)
        res = user_api.add(payload)
        assert res.get("code") == 200, f"前置创建用户失败: {res}"
        rows = user_api.list(params={"pageNum": 1, "pageSize": 50, "userName": name}).get("rows", [])
        exact = [r for r in rows if r.get("userName") == name]
        uid = exact[0]["userId"] if exact else None
        created.append(uid)
        return {"userId": uid, "userName": name, "payload": payload}

    yield _make
    for uid in created:
        if uid:
            user_api.delete(uid)


@pytest.fixture
def make_role(role_api, menu_api, suffix):
    created = []

    def _make(**over):
        name = over.get("roleName", f"auto_r{suffix}")
        payload = {"roleName": name, "roleKey": over.get("roleKey", f"auto_rk{suffix}"),
                   "roleSort": over.get("roleSort", 9), "status": over.get("status", "0"),
                   "menuIds": over.get("menuIds", [1]), "deptIds": over.get("deptIds", [])}
        payload.update(over)
        res = role_api.add(payload)
        assert res.get("code") == 200, f"前置创建角色失败: {res}"
        rows = role_api.list(params={"pageNum": 1, "pageSize": 50, "roleName": name}).get("rows", [])
        exact = [r for r in rows if r.get("roleName") == name]
        rid = exact[0]["roleId"] if exact else None
        created.append(rid)
        return {"roleId": rid, "roleName": name, "payload": payload}

    yield _make
    for rid in created:
        if rid:
            role_api.delete(rid)


@pytest.fixture
def make_dept(dept_api, suffix):
    created = []

    def _make(**over):
        name = over.get("deptName", f"auto_d{suffix}")
        payload = {"parentId": over.get("parentId", 100), "deptName": name,
                   "orderNum": over.get("orderNum", 9), "status": over.get("status", "0")}
        payload.update(over)
        res = dept_api.add(payload)
        assert res.get("code") == 200, f"前置创建部门失败: {res}"
        node = find_by(dept_api.list(params={"deptName": name}).get("data", []), "deptName", name)
        did = node["deptId"] if node else None
        created.append(did)
        return {"deptId": did, "deptName": name, "payload": payload}

    yield _make
    # 逆序删除（先子后父）
    for did in reversed(created):
        if did:
            dept_api.delete(did)


@pytest.fixture
def make_menu(menu_api, suffix):
    created = []

    def _make(**over):
        name = over.get("menuName", f"auto_m{suffix}")
        payload = {"menuName": name, "parentId": over.get("parentId", 0),
                   "orderNum": over.get("orderNum", 9), "path": over.get("path", f"autom{suffix}"),
                   "menuType": over.get("menuType", "M"), "status": over.get("status", "0")}
        payload.update(over)
        res = menu_api.add(payload)
        assert res.get("code") == 200, f"前置创建菜单失败: {res}"
        node = find_by(menu_api.list(params={"menuName": name}).get("data", []), "menuName", name)
        mid = node["menuId"] if node else None
        created.append(mid)
        return {"menuId": mid, "menuName": name, "payload": payload}

    yield _make
    for mid in reversed(created):
        if mid:
            menu_api.delete(mid)


@pytest.fixture
def make_post(post_api, suffix):
    created = []

    def _make(**over):
        code = over.get("postCode", f"auto_p{suffix}")
        payload = {"postCode": code, "postName": over.get("postName", f"auto岗位{suffix}"),
                   "postSort": over.get("postSort", 9), "status": over.get("status", "0")}
        payload.update(over)
        res = post_api.add(payload)
        assert res.get("code") == 200, f"前置创建岗位失败: {res}"
        rows = post_api.list(params={"pageNum": 1, "pageSize": 50, "postCode": code}).get("rows", [])
        exact = [r for r in rows if r.get("postCode") == code]
        pid = exact[0]["postId"] if exact else None
        created.append(pid)
        return {"postId": pid, "postCode": code, "payload": payload}

    yield _make
    for pid in created:
        if pid:
            post_api.delete(pid)


@pytest.fixture
def make_dict_type(dict_api, suffix):
    created = []

    def _make(**over):
        dtype = over.get("dictType", f"auto_dt{suffix}")
        payload = {"dictName": over.get("dictName", f"auto字典{suffix}"), "dictType": dtype,
                   "status": over.get("status", "0")}
        payload.update(over)
        res = dict_api.type_add(payload)
        assert res.get("code") == 200, f"前置创建字典类型失败: {res}"
        rows = dict_api.type_list(params={"pageNum": 1, "pageSize": 10, "dictType": dtype}).get("rows", [])
        did = rows[0]["dictId"] if rows else None
        created.append(did)
        return {"dictId": did, "dictType": dtype, "payload": payload}

    yield _make
    for did in created:
        if did:
            dict_api.type_delete(did)


@pytest.fixture
def make_dict_data(dict_api, make_dict_type, suffix):
    """创建字典数据；依赖一个独立的字典类型（自动清理）。"""
    created_codes = []

    def _make(**over):
        dtype = over.get("dictType")
        if not dtype:
            dtype = make_dict_type()["dictType"]
        payload = {"dictType": dtype, "dictLabel": over.get("dictLabel", f"auto标签{suffix}"),
                   "dictValue": over.get("dictValue", "9"), "dictSort": over.get("dictSort", 9),
                   "status": over.get("status", "0")}
        payload.update(over)
        res = dict_api.data_add(payload)
        assert res.get("code") == 200, f"前置创建字典数据失败: {res}"
        rows = dict_api.data_list(params={"pageNum": 1, "pageSize": 50, "dictType": dtype}).get("rows", [])
        match = [r for r in rows if str(r.get("dictValue")) == str(payload["dictValue"])]
        code = match[0]["dictCode"] if match else None
        created_codes.append(code)
        return {"dictCode": code, "dictType": dtype, "payload": payload}

    yield _make
    for code in created_codes:
        if code:
            dict_api.data_delete(code)


@pytest.fixture
def make_notice(notice_api, suffix):
    created = []

    def _make(**over):
        title = over.get("noticeTitle", f"auto公告{suffix}")
        payload = {"noticeTitle": title, "noticeType": over.get("noticeType", "1"),
                   "noticeContent": over.get("noticeContent", "<p>自动化内容</p>"),
                   "status": over.get("status", "0")}
        payload.update(over)
        res = notice_api.add(payload)
        assert res.get("code") == 200, f"前置创建公告失败: {res}"
        rows = notice_api.list(params={"pageNum": 1, "pageSize": 50, "noticeTitle": title}).get("rows", [])
        exact = [r for r in rows if r.get("noticeTitle") == title]
        nid = exact[0]["noticeId"] if exact else None
        created.append(nid)
        return {"noticeId": nid, "noticeTitle": title, "payload": payload}

    yield _make
    for nid in created:
        if nid:
            notice_api.delete(nid)
