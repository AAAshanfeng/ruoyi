"""Pytest 全局 fixture。

职责：
  - 管理登录 Token（session 级，基于 Redis 读取验证码答案登录，不硬编码 Token）
  - 提供各模块接口对象
  - 提供“数据工厂”fixture：运行时创建独立测试数据，用例结束后自动清理，
    保证用例数据互不污染、可重复执行。

Allure 报告功能由 allure-pytest 插件 + pytest.ini 的 --alluredir 提供，
用例结果（含 xfail）自动进入报告，无需在 fixture 中手动打标。
"""
import itertools
import threading
import time

import pytest

from config import CONFIG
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


# ---------------- 基础客户端 / Token ----------------
@pytest.fixture(scope="session")
def client():
    c = RuoYiClient(CONFIG["env"]["base_url"], CONFIG["env"]["timeout"])
    c.token = TokenProvider(CONFIG).login()
    yield c
    c.close()


@pytest.fixture(scope="session")
def anon_client():
    """未注入 Token 的客户端，用于认证失败类用例。"""
    c = RuoYiClient(CONFIG["env"]["base_url"], CONFIG["env"]["timeout"])
    yield c
    c.close()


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


# ---------------- 清理机制 ----------------
def _exec_cleanup(items, context):
    """按登记顺序【逆序】执行清理动作并校验删除接口业务返回码。

    items: [(desc, callable), ...] 或 [(desc, callable, exists_fn), ...]。
      - callable 返回接口结果 dict（或 None / [dict, ...]）；
      - exists_fn（可选）返回该数据当前是否仍存在。
    不用 try/except: pass 静默吞异常：
      - 动作抛异常 → 记为清理错误；
      - 删除返回 code 非 200 → 先复查目标是否仍存在：
          * 已不存在（如用例正文已主动删除同一记录）→ 视为无需清理，不算失败；
          * 仍存在 → 记为清理错误（真实残留风险）。
    存在错误时抛出 RuntimeError 明确报告，避免残留数据被忽略。
    """
    errors = []
    for item in reversed(items):
        desc, fn = item[0], item[1]
        exists = item[2] if len(item) > 2 else None
        try:
            res = fn()
        except Exception as exc:  # 收集所有清理错误后统一上报，不掩盖失败
            errors.append(f"{desc}: 清理调用异常 {exc!r}")
            continue
        results = res if isinstance(res, (list, tuple)) else [res]
        for r in results:
            if isinstance(r, dict) and r.get("code") not in (200, None):
                # 删除返回非 200：若目标其实已不存在（用例已删），不当作残留
                if exists is not None and not exists():
                    continue
                errors.append(f"{desc}: 删除返回 code={r.get('code')} msg={r.get('msg')}")
    if errors:
        raise RuntimeError(
            f"测试数据清理失败（{context}），环境可能存在残留：\n  " + "\n  ".join(errors)
        )


def _items(created, delete_fn, exists_fn, label):
    """把工厂记录的 [(记录id, 唯一键), ...] 统一转成清理任务列表。

    exists_fn(唯一键) -> bool，用于删除失败时复查记录是否真实残留。
    """
    return [(f"删除{label} id={rid}",
             lambda x=rid: delete_fn(x),
             lambda k=key: exists_fn(k))
            for rid, key in created if rid]


# ---------------- 唯一字段存在性探测 ----------------
# 说明：若依列表查询为 LIKE 模糊匹配，存在性判断必须按唯一字段精确匹配。
def _user_exists(user_api, name):
    rows = user_api.list(params={"pageNum": 1, "pageSize": 50, "userName": name}).get("rows", [])
    return any(r.get("userName") == name for r in rows)


def _role_exists(role_api, name):
    rows = role_api.list(params={"pageNum": 1, "pageSize": 50, "roleName": name}).get("rows", [])
    return any(r.get("roleName") == name for r in rows)


def _post_exists(post_api, code):
    rows = post_api.list(params={"pageNum": 1, "pageSize": 50, "postCode": code}).get("rows", [])
    return any(r.get("postCode") == code for r in rows)


def _notice_exists(notice_api, title):
    rows = notice_api.list(params={"pageNum": 1, "pageSize": 50, "noticeTitle": title}).get("rows", [])
    return any(r.get("noticeTitle") == title for r in rows)


def _dict_type_exists(dict_api, dtype):
    rows = dict_api.type_list(params={"pageNum": 1, "pageSize": 50, "dictType": dtype}).get("rows", [])
    return any(r.get("dictType") == dtype for r in rows)


def _dict_data_exists(dict_api, dtype, value):
    rows = dict_api.data_list(params={"pageNum": 1, "pageSize": 50, "dictType": dtype}).get("rows", [])
    return any(r.get("dictType") == dtype and str(r.get("dictValue")) == str(value) for r in rows)


def _dept_exists(dept_api, name):
    return find_by(dept_api.list(params={"deptName": name}).get("data", []), "deptName", name) is not None


def _menu_exists(menu_api, name):
    return find_by(menu_api.list(params={"menuName": name}).get("data", []), "menuName", name) is not None


# ---------------- 通用清理登记 ----------------
@pytest.fixture
def cleanup():
    """登记需要在用例结束后执行的反向操作（用于“新增即被测动作”的用例）。
    teardown 逆序执行并校验删除结果，失败会明确报错而非静默忽略。"""
    items = []

    def _register(fn, desc=None):
        items.append((desc or getattr(fn, "__name__", "清理动作"), fn))

    yield _register
    _exec_cleanup(items, "cleanup fixture")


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
        created.append((uid, name))
        return {"userId": uid, "userName": name, "payload": payload}

    yield _make
    _exec_cleanup(_items(created, user_api.delete,
                         lambda n: _user_exists(user_api, n), "用户"), "make_user")


@pytest.fixture
def make_role(role_api, suffix):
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
        created.append((rid, name))
        return {"roleId": rid, "roleName": name, "payload": payload}

    yield _make
    _exec_cleanup(_items(created, role_api.delete,
                         lambda n: _role_exists(role_api, n), "角色"), "make_role")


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
        created.append((did, name))
        return {"deptId": did, "deptName": name, "payload": payload}

    yield _make
    # _exec_cleanup 内部逆序 → 后建的子部门先删，避免父部门删不掉
    _exec_cleanup(_items(created, dept_api.delete,
                         lambda n: _dept_exists(dept_api, n), "部门"), "make_dept")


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
        created.append((mid, name))
        return {"menuId": mid, "menuName": name, "payload": payload}

    yield _make
    _exec_cleanup(_items(created, menu_api.delete,
                         lambda n: _menu_exists(menu_api, n), "菜单"), "make_menu")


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
        created.append((pid, code))
        return {"postId": pid, "postCode": code, "payload": payload}

    yield _make
    _exec_cleanup(_items(created, post_api.delete,
                         lambda c: _post_exists(post_api, c), "岗位"), "make_post")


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
        rows = dict_api.type_list(params={"pageNum": 1, "pageSize": 50, "dictType": dtype}).get("rows", [])
        exact = [r for r in rows if r.get("dictType") == dtype]
        did = exact[0]["dictId"] if exact else None
        created.append((did, dtype))
        return {"dictId": did, "dictType": dtype, "payload": payload}

    yield _make
    _exec_cleanup(_items(created, dict_api.type_delete,
                         lambda d: _dict_type_exists(dict_api, d), "字典类型"), "make_dict_type")


@pytest.fixture
def make_dict_data(dict_api, make_dict_type, suffix):
    """创建字典数据；依赖一个独立的字典类型（由 make_dict_type 自动清理）。"""
    created = []  # [(dictCode, dictType, dictValue), ...]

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
        created.append((code, dtype, payload["dictValue"]))
        return {"dictCode": code, "dictType": dtype, "payload": payload}

    yield _make
    # 字典数据需同时按 dictType + dictValue 复查存在性，故不走 _items 通用格式
    _exec_cleanup(
        [(f"删除字典数据 code={code}",
          lambda x=code: dict_api.data_delete(x),
          lambda d=dtype, v=value: _dict_data_exists(dict_api, d, v))
         for code, dtype, value in created if code],
        "make_dict_data")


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
        created.append((nid, title))
        return {"noticeId": nid, "noticeTitle": title, "payload": payload}

    yield _make
    _exec_cleanup(_items(created, notice_api.delete,
                         lambda t: _notice_exists(notice_api, t), "公告"), "make_notice")
