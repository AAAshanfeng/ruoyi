"""Pytest 全局 fixture。

职责：
  - 管理登录 Token（session 级，基于 Redis 读取验证码答案登录，不硬编码 Token）
  - 提供各模块接口对象
  - 提供“数据工厂”fixture：运行时创建独立测试数据，用例结束后自动清理，
    保证用例数据互不污染、可重复执行。

Allure 报告由 allure-pytest 插件 + pytest.ini 的 --alluredir 自动生成，无需手动打标。
"""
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

# 用例执行序号（pytest 顺序执行，普通列表计数即可，无需加锁）
_seq = [0]
# 会话起始时间戳，配合序号保证测试数据命名唯一
_start = int(time.time())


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
    _seq[0] += 1
    return f"{_start}{_seq[0]:03d}"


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


# ---------------- 测试数据清理 ----------------
def _run_cleanup(tasks, context):
    """执行清理任务，失败必须明确报告，绝不静默忽略。

    tasks: [(描述, 删除函数, 存在检查函数或 None), ...]，按登记的【逆序】执行
    （后创建的数据先删除，避免外键/层级依赖导致删不掉）。

    - 删除函数抛异常 → 记为清理错误（继续清剩余数据，最后一起上报）；
    - 删除返回 code 非 200 → 用存在检查函数复查记录是否还在：
        * 已不存在（用例正文已主动删过同一条数据）→ 无需处理，不算失败；
        * 仍然存在 → 记为清理错误（真实残留风险）。
    有错误时抛 RuntimeError，明确指出哪个数据没清掉、环境有残留。
    """
    errors = []
    for desc, delete_fn, exists_fn in reversed(tasks):
        try:
            result = delete_fn()
        except Exception as exc:
            errors.append(f"{desc}: 清理调用异常 {exc!r}")
            continue
        # 删除函数也可以返回结果列表（一次清理多条数据）
        results = result if isinstance(result, list) else [result]
        for r in results:
            if isinstance(r, dict) and r.get("code") not in (200, None):
                if exists_fn is None or exists_fn():
                    errors.append(f"{desc}: 删除返回 code={r.get('code')} msg={r.get('msg')}")
    if errors:
        raise RuntimeError(
            f"测试数据清理失败（{context}），环境可能存在残留：\n  " + "\n  ".join(errors)
        )


def _cleanup_tasks(created, delete_fn, exists_fn, label):
    """把数据工厂记录的 [(记录id, 唯一名), ...] 转成 _run_cleanup 用的任务三元组。

    说明：lambda 的默认参数（x=rid、k=key）是把循环变量当前的值“定住”，
    否则循环结束后所有 lambda 拿到的都会是最后一个值。
    """
    tasks = []
    for rid, key in created:
        if rid:
            tasks.append((
                f"删除{label} id={rid}",
                lambda x=rid: delete_fn(x),
                lambda k=key: exists_fn(k),
            ))
    return tasks


# ---------------- 唯一字段存在性探测 ----------------
# 若依列表查询是 LIKE 模糊匹配，存在性判断必须按唯一字段“精确”比对，防止误判。
def _rows_contains(rows, field, value):
    """普通列表遍历：rows 中是否存在 field 精确等于 value 的记录。"""
    for row in rows:
        if row.get(field) == value:
            return True
    return False


def _user_exists(user_api, name):
    rows = user_api.list(params={"pageNum": 1, "pageSize": 50, "userName": name}).get("rows", [])
    return _rows_contains(rows, "userName", name)


def _role_exists(role_api, name):
    rows = role_api.list(params={"pageNum": 1, "pageSize": 50, "roleName": name}).get("rows", [])
    return _rows_contains(rows, "roleName", name)


def _post_exists(post_api, code):
    rows = post_api.list(params={"pageNum": 1, "pageSize": 50, "postCode": code}).get("rows", [])
    return _rows_contains(rows, "postCode", code)


def _notice_exists(notice_api, title):
    rows = notice_api.list(params={"pageNum": 1, "pageSize": 50, "noticeTitle": title}).get("rows", [])
    return _rows_contains(rows, "noticeTitle", title)


def _dict_type_exists(dict_api, dtype):
    rows = dict_api.type_list(params={"pageNum": 1, "pageSize": 50, "dictType": dtype}).get("rows", [])
    return _rows_contains(rows, "dictType", dtype)


def _dict_data_exists(dict_api, dtype, value):
    # 字典数据要靠 dictType + dictValue 两个字段才能唯一定位
    rows = dict_api.data_list(params={"pageNum": 1, "pageSize": 50, "dictType": dtype}).get("rows", [])
    for row in rows:
        if row.get("dictType") == dtype and str(row.get("dictValue")) == str(value):
            return True
    return False


def _dept_exists(dept_api, name):
    tree = dept_api.list(params={"deptName": name}).get("data", [])
    return find_by(tree, "deptName", name) is not None


def _menu_exists(menu_api, name):
    tree = menu_api.list(params={"menuName": name}).get("data", [])
    return find_by(tree, "menuName", name) is not None


# ---------------- 通用清理登记 ----------------
@pytest.fixture
def cleanup():
    """登记用例自定义的清理动作：cleanup(函数, "描述")。

    用于“新增本身就是被测动作”的用例（不能走 make_* 工厂）。
    teardown 逆序执行并校验删除结果，失败明确报错。
    """
    tasks = []

    def register(fn, desc=""):
        tasks.append((desc or getattr(fn, "__name__", "清理动作"), fn, None))

    yield register
    _run_cleanup(tasks, "cleanup")


# ---------------- 数据工厂（建-用-清） ----------------
@pytest.fixture
def make_user(user_api, suffix):
    created = []  # [(userId, userName), ...]

    def make(**over):
        name = over.get("userName", f"auto_u{suffix}")
        payload = {"userName": name, "nickName": over.get("nickName", "自动化用户"),
                   "password": over.get("password", "123456")}
        payload.update(over)
        res = user_api.add(payload)
        assert res.get("code") == 200, f"前置创建用户失败: {res}"
        # 列表查询是模糊匹配，须按 userName 精确找回真实 userId
        rows = user_api.list(params={"pageNum": 1, "pageSize": 50, "userName": name}).get("rows", [])
        uid = None
        for row in rows:
            if row.get("userName") == name:
                uid = row["userId"]
                break
        created.append((uid, name))
        return {"userId": uid, "userName": name, "payload": payload}

    yield make
    tasks = _cleanup_tasks(created, user_api.delete,
                           lambda name: _user_exists(user_api, name), "用户")
    _run_cleanup(tasks, "make_user")


@pytest.fixture
def make_role(role_api, suffix):
    created = []  # [(roleId, roleName), ...]

    def make(**over):
        name = over.get("roleName", f"auto_r{suffix}")
        payload = {"roleName": name, "roleKey": over.get("roleKey", f"auto_rk{suffix}"),
                   "roleSort": over.get("roleSort", 9), "status": over.get("status", "0"),
                   "menuIds": over.get("menuIds", [1]), "deptIds": over.get("deptIds", [])}
        payload.update(over)
        res = role_api.add(payload)
        assert res.get("code") == 200, f"前置创建角色失败: {res}"
        rows = role_api.list(params={"pageNum": 1, "pageSize": 50, "roleName": name}).get("rows", [])
        rid = None
        for row in rows:
            if row.get("roleName") == name:
                rid = row["roleId"]
                break
        created.append((rid, name))
        return {"roleId": rid, "roleName": name, "payload": payload}

    yield make
    tasks = _cleanup_tasks(created, role_api.delete,
                           lambda name: _role_exists(role_api, name), "角色")
    _run_cleanup(tasks, "make_role")


@pytest.fixture
def make_dept(dept_api, suffix):
    created = []  # [(deptId, deptName), ...]

    def make(**over):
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

    yield make
    # _run_cleanup 逆序执行 → 后建的子部门先删，避免父部门删不掉
    tasks = _cleanup_tasks(created, dept_api.delete,
                           lambda name: _dept_exists(dept_api, name), "部门")
    _run_cleanup(tasks, "make_dept")


@pytest.fixture
def make_menu(menu_api, suffix):
    created = []  # [(menuId, menuName), ...]

    def make(**over):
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

    yield make
    tasks = _cleanup_tasks(created, menu_api.delete,
                           lambda name: _menu_exists(menu_api, name), "菜单")
    _run_cleanup(tasks, "make_menu")


@pytest.fixture
def make_post(post_api, suffix):
    created = []  # [(postId, postCode), ...]

    def make(**over):
        code = over.get("postCode", f"auto_p{suffix}")
        payload = {"postCode": code, "postName": over.get("postName", f"auto岗位{suffix}"),
                   "postSort": over.get("postSort", 9), "status": over.get("status", "0")}
        payload.update(over)
        res = post_api.add(payload)
        assert res.get("code") == 200, f"前置创建岗位失败: {res}"
        rows = post_api.list(params={"pageNum": 1, "pageSize": 50, "postCode": code}).get("rows", [])
        pid = None
        for row in rows:
            if row.get("postCode") == code:
                pid = row["postId"]
                break
        created.append((pid, code))
        return {"postId": pid, "postCode": code, "payload": payload}

    yield make
    tasks = _cleanup_tasks(created, post_api.delete,
                           lambda code: _post_exists(post_api, code), "岗位")
    _run_cleanup(tasks, "make_post")


@pytest.fixture
def make_dict_type(dict_api, suffix):
    created = []  # [(dictId, dictType), ...]

    def make(**over):
        dtype = over.get("dictType", f"auto_dt{suffix}")
        payload = {"dictName": over.get("dictName", f"auto字典{suffix}"), "dictType": dtype,
                   "status": over.get("status", "0")}
        payload.update(over)
        res = dict_api.type_add(payload)
        assert res.get("code") == 200, f"前置创建字典类型失败: {res}"
        rows = dict_api.type_list(params={"pageNum": 1, "pageSize": 50, "dictType": dtype}).get("rows", [])
        did = None
        for row in rows:
            if row.get("dictType") == dtype:
                did = row["dictId"]
                break
        created.append((did, dtype))
        return {"dictId": did, "dictType": dtype, "payload": payload}

    yield make
    tasks = _cleanup_tasks(created, dict_api.type_delete,
                           lambda dtype: _dict_type_exists(dict_api, dtype), "字典类型")
    _run_cleanup(tasks, "make_dict_type")


@pytest.fixture
def make_dict_data(dict_api, make_dict_type, suffix):
    """创建字典数据；未指定 dictType 时自动依赖一个独立的字典类型（随工厂清理）。"""
    created = []  # [(dictCode, dictType, dictValue), ...]

    def make(**over):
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
        code = None
        for row in rows:
            if str(row.get("dictValue")) == str(payload["dictValue"]):
                code = row["dictCode"]
                break
        created.append((code, dtype, payload["dictValue"]))
        return {"dictCode": code, "dictType": dtype, "payload": payload}

    yield make
    # 字典数据要靠 dictType + dictValue 两字段复查存在性，与 _cleanup_tasks 的单键格式不同，手工组装
    tasks = []
    for code, dtype, value in created:
        if code:
            tasks.append((
                f"删除字典数据 code={code}",
                lambda x=code: dict_api.data_delete(x),
                lambda d=dtype, v=value: _dict_data_exists(dict_api, d, v),
            ))
    _run_cleanup(tasks, "make_dict_data")


@pytest.fixture
def make_notice(notice_api, suffix):
    created = []  # [(noticeId, noticeTitle), ...]

    def make(**over):
        title = over.get("noticeTitle", f"auto公告{suffix}")
        payload = {"noticeTitle": title, "noticeType": over.get("noticeType", "1"),
                   "noticeContent": over.get("noticeContent", "<p>自动化内容</p>"),
                   "status": over.get("status", "0")}
        payload.update(over)
        res = notice_api.add(payload)
        assert res.get("code") == 200, f"前置创建公告失败: {res}"
        rows = notice_api.list(params={"pageNum": 1, "pageSize": 50, "noticeTitle": title}).get("rows", [])
        nid = None
        for row in rows:
            if row.get("noticeTitle") == title:
                nid = row["noticeId"]
                break
        created.append((nid, title))
        return {"noticeId": nid, "noticeTitle": title, "payload": payload}

    yield make
    tasks = _cleanup_tasks(created, notice_api.delete,
                           lambda title: _notice_exists(notice_api, title), "公告")
    _run_cleanup(tasks, "make_notice")
