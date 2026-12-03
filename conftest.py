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
    "test_login": "登录认证",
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


# ---------------- 清理执行工具 ----------------
def _exec_cleanup(items, context):
    """按登记顺序【逆序】执行清理动作并校验删除接口业务返回码。

    items: [(desc, callable), ...] 或 [(desc, callable, exists_fn), ...]。
      - callable 返回接口结果 dict（或 None / [dict, ...]）；
      - exists_fn（可选）返回该数据当前是否仍存在。
    不再用 try/except: pass 静默吞异常：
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


# ---------------- 唯一字段存在性探测（供清理时判断“是否已不存在”） ----------------
# 说明：若依列表查询为 LIKE 模糊匹配，存在性判断同样需按唯一字段精确匹配。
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


def _dept_exists(dept_api, name):
    return find_by(dept_api.list(params={"deptName": name}).get("data", []), "deptName", name) is not None


def _menu_exists(menu_api, name):
    return find_by(menu_api.list(params={"menuName": name}).get("data", []), "menuName", name) is not None


def _dict_data_exists(dict_api, dtype, value):
    rows = dict_api.data_list(params={"pageNum": 1, "pageSize": 50, "dictType": dtype}).get("rows", [])
    return any(r.get("dictType") == dtype and str(r.get("dictValue")) == str(value) for r in rows)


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
    _exec_cleanup(
        [(f"删除用户 id={uid}",
          lambda u=uid: user_api.delete(u),
          lambda n=name: _user_exists(user_api, n))
         for uid, name in created if uid],
        "make_user")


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
        created.append((rid, name))
        return {"roleId": rid, "roleName": name, "payload": payload}

    yield _make
    _exec_cleanup(
        [(f"删除角色 id={rid}",
          lambda x=rid: role_api.delete(x),
          lambda n=name: _role_exists(role_api, n))
         for rid, name in created if rid],
        "make_role")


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
    # _exec_cleanup 内部逆序→先子后父删除
    _exec_cleanup(
        [(f"删除部门 id={did}",
          lambda x=did: dept_api.delete(x),
          lambda n=name: _dept_exists(dept_api, n))
         for did, name in created if did],
        "make_dept")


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
    _exec_cleanup(
        [(f"删除菜单 id={mid}",
          lambda x=mid: menu_api.delete(x),
          lambda n=name: _menu_exists(menu_api, n))
         for mid, name in created if mid],
        "make_menu")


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
    _exec_cleanup(
        [(f"删除岗位 id={pid}",
          lambda x=pid: post_api.delete(x),
          lambda c=code: _post_exists(post_api, c))
         for pid, code in created if pid],
        "make_post")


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
    _exec_cleanup(
        [(f"删除字典类型 id={did}",
          lambda x=did: dict_api.type_delete(x),
          lambda d=dtype: _dict_type_exists(dict_api, d))
         for did, dtype in created if did],
        "make_dict_type")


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
        created_codes.append((code, dtype, payload["dictValue"]))
        return {"dictCode": code, "dictType": dtype, "payload": payload}

    yield _make
    _exec_cleanup(
        [(f"删除字典数据 code={code}",
          lambda x=code: dict_api.data_delete(x),
          lambda d=dtype, v=value: _dict_data_exists(dict_api, d, v))
         for code, dtype, value in created_codes if code],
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
    _exec_cleanup(
        [(f"删除公告 id={nid}",
          lambda x=nid: notice_api.delete(x),
          lambda t=title: _notice_exists(notice_api, t))
         for nid, title in created if nid],
        "make_notice")
