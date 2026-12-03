"""第二批：缺陷修复后的回归自动化（14 条）。

这些接口当前存在后端校验缺失/异常暴露等**真实业务缺陷**。本文件严格按“修复后的正确预期”
编写断言（而非固化当前错误行为），并用 xfail(strict=True) 标记为“已知缺陷”。

含义：
  - 缺陷未修复时，断言失败 → 结果为 xfail（符合预期，用例不算失败）；
  - 缺陷修复后，断言应通过 → 变为 xpass，strict 模式下会报失败，提醒回归维护者
    将其转为正式通过用例。

用例编号、场景、修复后预期结果均对应《若依用例.xlsx》。
"""
import pytest

from utils.tree import find_by


def defect(case, desc):
    return pytest.mark.xfail(
        strict=True,
        reason=f"已知缺陷（{case}）：{desc}。本用例断言修复后的正确预期，缺陷修复后应转为通过。",
    )


# ---------------- 查找辅助（定位缺陷下可能被误创建的数据以便清理） ----------------
# 注：若依列表查询为 LIKE 模糊匹配，必须按字段精确过滤，否则会命中同名子串的其他记录。
def _user_id(user_api, name):
    rows = user_api.list(params={"pageNum": 1, "pageSize": 50, "userName": name}).get("rows", [])
    exact = [r for r in rows if r.get("userName") == name]
    return exact[0]["userId"] if exact else None


def _role_id(role_api, name):
    rows = role_api.list(params={"pageNum": 1, "pageSize": 50, "roleName": name}).get("rows", [])
    exact = [r for r in rows if r.get("roleName") == name]
    return exact[0]["roleId"] if exact else None


def _menu_id(menu_api, name):
    node = find_by(menu_api.list(params={"menuName": name}).get("data", []), "menuName", name)
    return node["menuId"] if node else None


def _dept_id(dept_api, name):
    node = find_by(dept_api.list(params={"deptName": name}).get("data", []), "deptName", name)
    return node["deptId"] if node else None


def _post_id(post_api, code):
    rows = post_api.list(params={"pageNum": 1, "pageSize": 50, "postCode": code}).get("rows", [])
    exact = [r for r in rows if r.get("postCode") == code]
    return exact[0]["postId"] if exact else None


def _notice_id(notice_api, title):
    rows = notice_api.list(params={"pageNum": 1, "pageSize": 50, "noticeTitle": title}).get("rows", [])
    exact = [r for r in rows if r.get("noticeTitle") == title]
    return exact[0]["noticeId"] if exact else None


# ================= 用户管理 =================
@defect("USER-ADD-003", "后端未校验昵称非空，直接落库触发数据库异常并暴露底层错误")
def test_USER_ADD_003(user_api, cleanup, suffix):
    """昵称为空：修复后应新增失败并提示“昵称不能为空”，且不产生脏数据。"""
    name = f"auto_d3_{suffix}"
    res = user_api.add({"userName": name, "nickName": "", "password": "123456"})
    created_id = _user_id(user_api, name)
    if created_id:  # 仅当因缺陷被误创建时才登记清理
        cleanup(lambda: user_api.delete(created_id), f"删除误创建的用户 id={created_id}")
    # 修复后正确预期：接口拒绝 + 回查确认数据未被错误新增
    assert res.get("code") == 500 and "昵称不能为空" in res.get("msg", ""), f"实际: {res}"
    assert created_id is None, f"昵称为空仍被错误新增（userId={created_id}）"


@defect("USER-ADD-004", "后端未校验密码非空，仍返回 200 新增成功，产生无法登录的脏数据")
def test_USER_ADD_004(user_api, cleanup, suffix):
    """密码为空：修复后应新增失败并提示“密码不能为空”，且不产生脏数据。"""
    name = f"auto_d4_{suffix}"
    res = user_api.add({"userName": name, "nickName": "auto", "password": ""})
    created_id = _user_id(user_api, name) if res.get("code") == 200 else None
    if created_id:  # 仅当因缺陷被误创建时才登记清理
        cleanup(lambda: user_api.delete(created_id), f"删除误创建的用户 id={created_id}")
    # 修复后正确预期：接口拒绝 + 回查确认数据未被错误新增
    assert res.get("code") == 500 and "密码不能为空" in res.get("msg", ""), f"实际: {res}"
    assert created_id is None, f"密码为空仍被错误新增（userId={created_id}）"


@defect("USER-ADD-006", "后端缺少用户名最小长度校验（仅前端限制），长度 1 被成功新增")
def test_USER_ADD_006(user_api, cleanup, suffix):
    """用户名长度为 1：修复后应新增失败并提示用户名长度不符合要求，且不落库。"""
    name = "a"
    res = user_api.add({"userName": name, "nickName": "auto", "password": "123456"})
    # 仅当本次因缺陷被真正创建时才登记清理，避免误删环境中已存在的同名用户
    created_id = _user_id(user_api, name) if res.get("code") == 200 else None
    if created_id:
        cleanup(lambda: user_api.delete(created_id), f"删除误创建的用户 id={created_id}")
    # 正确预期：因“长度不合法”被拒绝（code=500），而非因“账号已存在”的偶然冲突
    assert res.get("code") == 500 and "已存在" not in res.get("msg", ""), f"实际: {res}"
    assert created_id is None, f"长度为 1 的用户名仍被错误新增（userId={created_id}）"


@defect("USER-ADD-009", "后端缺少用户名长度上限校验，长度 21 被成功新增（超出 20 位限制）")
def test_USER_ADD_009(user_api, cleanup, suffix):
    """用户名长度为 21：修复后应新增失败并提示用户名长度不符合要求，且不落库。"""
    name = "abcdefghijabcdefghija"  # 21 位
    res = user_api.add({"userName": name, "nickName": "auto", "password": "123456"})
    # 仅当本次因缺陷被真正创建时才登记清理，避免误删环境中已存在的同名用户
    created_id = _user_id(user_api, name) if res.get("code") == 200 else None
    if created_id:
        cleanup(lambda: user_api.delete(created_id), f"删除误创建的用户 id={created_id}")
    # 正确预期：因“长度超限”被拒绝（code=500），而非因“账号已存在”的偶然冲突
    assert res.get("code") == 500 and "已存在" not in res.get("msg", ""), f"实际: {res}"
    assert created_id is None, f"长度为 21 的用户名仍被错误新增（userId={created_id}）"


@defect("USER-EDIT-005", "后端仅有手机号长度(≤11)校验、无正则格式校验，'1234567' 等非法格式仍保存成功并返回 200")
def test_USER_EDIT_005(user_api, make_user):
    """手机号格式错误：修复后应拒绝修改、且数据库中的手机号不被非法值覆盖。

    用长度合法(≤11)但格式非法的号码 '1234567' 隔离出“格式正则校验”（避开长度校验与号码唯一性冲突干扰）。
    """
    info = make_user()
    uid = info["userId"]
    bad_phone = "1234567"  # 7 位，长度合规但非合法手机号
    res = user_api.edit({"userId": uid, "userName": info["userName"], "phonenumber": bad_phone})
    # 正确预期：因格式非法被拒绝（code=500），而非因“已存在”的偶然冲突
    assert res.get("code") == 500 and "已存在" not in res.get("msg", ""), f"实际: {res}"
    # 回查：非法手机号不应被写入数据库（新建用户默认无手机号）
    detail = user_api.get(uid).get("data", {})
    assert str(detail.get("phonenumber") or "") != bad_phone, f"非法手机号被错误保存: {detail}"


# ================= 角色管理 =================
@defect("ROLE-ADD-006", "接口未校验显示顺序不能为负数，返回操作成功并保存 -1")
def test_ROLE_ADD_006(role_api, cleanup, suffix):
    """显示顺序为负数：修复后应新增失败并提示显示顺序不能小于 0，且不落库。"""
    name = f"auto_r6_{suffix}"
    res = role_api.add({"roleName": name, "roleKey": f"auto_rk6_{suffix}",
                        "roleSort": -1, "status": "0", "menuIds": [1], "deptIds": []})
    created_id = _role_id(role_api, name) if res.get("code") == 200 else None
    if created_id:  # 仅当因缺陷被误创建时才登记清理
        cleanup(lambda: role_api.delete(created_id), f"删除误创建的角色 id={created_id}")
    # 修复后正确预期：接口拒绝 + 回查确认负数排序角色未被错误新增
    assert res.get("code") == 500 and "显示顺序" in res.get("msg", ""), f"实际: {res}"
    assert created_id is None, f"显示顺序为 -1 仍被错误新增（roleId={created_id}）"


@defect("ROLE-EDIT-005", "非法状态值 2 未被拦截，返回 200 且数据库保存 status=2")
def test_ROLE_EDIT_005(role_api, make_role):
    """修改角色状态为非法值：修复后应修改失败，且数据库中状态保持不变。"""
    info = make_role()
    rid = info["roleId"]
    res = role_api.change_status({"roleId": rid, "status": "2"})
    assert res.get("code") == 500, f"预期非法状态被拒绝，实际: {res}"
    # 回查：非法状态不应被写入，角色 status 应仍为创建时的 "0"
    data = role_api.get(rid).get("data", {})
    assert str(data.get("status")) == "0", f"非法状态被错误保存：status={data.get('status')}"


# ================= 菜单管理 =================
@defect("MENU-ADD-005", "路由地址为空仍新增成功，未做必填校验")
def test_MENU_ADD_005(menu_api, cleanup, suffix):
    """路由地址为空：修复后应新增失败并提示路由地址不能为空，且不落库。"""
    name = f"auto_m5_{suffix}"
    res = menu_api.add({"menuName": name, "parentId": 0, "orderNum": 1,
                        "path": "", "menuType": "M", "status": "0"})
    created_id = _menu_id(menu_api, name) if res.get("code") == 200 else None
    if created_id:  # 仅当因缺陷被误创建时才登记清理
        cleanup(lambda: menu_api.delete(created_id), f"删除误创建的菜单 id={created_id}")
    # 修复后正确预期：接口拒绝 + 回查确认空路由地址菜单未被错误新增
    assert res.get("code") == 500 and "路由地址" in res.get("msg", ""), f"实际: {res}"
    assert created_id is None, f"路由地址为空仍被错误新增（menuId={created_id}）"


@defect("MENU-ADD-009", "上级菜单不存在仍新增成功，产生孤立菜单节点，未做父节点存在性校验")
def test_MENU_ADD_009(menu_api, cleanup, suffix):
    """上级菜单不存在：修复后应被业务规则拦截，不生成孤立菜单。"""
    name = f"auto_m9_{suffix}"
    res = menu_api.add({"menuName": name, "parentId": 999999, "orderNum": 1,
                        "path": f"autom9{suffix}", "menuType": "C",
                        "component": "system/test/index", "status": "0"})
    created_id = _menu_id(menu_api, name) if res.get("code") == 200 else None
    if created_id:  # 仅当因缺陷被误创建时才登记清理
        cleanup(lambda: menu_api.delete(created_id), f"删除误创建的菜单 id={created_id}")
    # 修复后正确预期：接口拒绝 + 回查确认孤立菜单未被错误新增
    assert res.get("code") == 500, f"预期上级不存在被拦截，实际: {res}"
    assert created_id is None, f"上级不存在仍被错误新增孤立菜单（menuId={created_id}）"


# ================= 部门管理 =================
@defect("DEPT-ADD-007", "上级部门不存在时抛出 SysDept 空指针异常，未做业务拦截且暴露 Java 异常")
def test_DEPT_ADD_007(dept_api, cleanup, suffix):
    """上级部门不存在：修复后应业务拦截返回失败，不暴露 Java 异常，且不落库。"""
    name = f"auto_d7_{suffix}"
    res = dept_api.add({"parentId": 999999, "deptName": name, "orderNum": 10, "status": "0"})
    created_id = _dept_id(dept_api, name) if res.get("code") == 200 else None
    if created_id:  # 仅当因缺陷被误创建时才登记清理
        cleanup(lambda: dept_api.delete(created_id), f"删除误创建的部门 id={created_id}")
    msg = res.get("msg", "")
    # 正确预期：返回失败，提示为业务文案而非 Java 异常堆栈，且部门未被创建
    assert res.get("code") == 500 and "Cannot invoke" not in msg and "Exception" not in msg, f"实际: {res}"
    assert created_id is None, f"上级不存在仍被错误新增部门（deptId={created_id}）"


@defect("DEPT-EDIT-003", "上级部门设为下级部门仍修改成功，形成循环层级，导致部门在前端消失")
def test_DEPT_EDIT_003(dept_api, cleanup, suffix):
    """修改上级部门为子部门：修复后应拒绝，部门层级不形成循环。

    缺陷下 parent 与 child 互为上下级形成循环，直接删除会被“存在下级部门”拦截，
    因此清理时先将 parent 重挂回根部门(100)打破循环，再逐个删除。
    """
    pname, cname = f"auto_e3p{suffix}", f"auto_e3c{suffix}"
    dept_api.add({"parentId": 100, "deptName": pname, "orderNum": 1, "status": "0"})
    pid = _dept_id(dept_api, pname)
    dept_api.add({"parentId": pid, "deptName": cname, "orderNum": 1, "status": "0"})
    cid = _dept_id(dept_api, cname)

    def _clean():
        # 先把 parent 重挂回根部门(100)打破可能的循环层级，再先子后父删除；
        # 返回删除结果列表，由 cleanup fixture 统一校验，清理失败不会被掩盖
        dept_api.edit({"deptId": pid, "parentId": 100, "deptName": pname,
                       "orderNum": 1, "status": "0"})
        results = []
        for did in (cid, pid):
            if did:
                results.append(dept_api.delete(did))
        return results

    cleanup(_clean, "打破循环层级并删除测试部门")
    res = dept_api.edit({"deptId": pid, "parentId": cid, "deptName": pname, "orderNum": 1, "status": "0"})
    assert res.get("code") == 500, f"预期禁止将上级设为下级，实际: {res}"
    # 回查：parent 的上级不应被改为自己的子部门（未形成循环层级）
    node = dept_api.get(pid).get("data", {})
    assert str(node.get("parentId")) != str(cid), f"已形成循环层级：parent 上级被改为子部门 {cid}"


# ================= 岗位管理 =================
@defect("POST-ADD-008", "岗位顺序 -1 仍新增成功，未校验岗位顺序不能小于 0")
def test_POST_ADD_008(post_api, cleanup, suffix):
    """岗位顺序为负数：修复后应新增失败并提示岗位顺序不能小于 0，且不落库。"""
    code = f"auto_p8_{suffix}"
    res = post_api.add({"postCode": code, "postName": f"auto岗位8{suffix}",
                        "postSort": -1, "status": "0"})
    created_id = _post_id(post_api, code) if res.get("code") == 200 else None
    if created_id:  # 仅当因缺陷被误创建时才登记清理
        cleanup(lambda: post_api.delete(created_id), f"删除误创建的岗位 id={created_id}")
    # 修复后正确预期：接口拒绝 + 回查确认负数岗位未被错误新增
    assert res.get("code") == 500, f"预期负数顺序被拒绝，实际: {res}"
    assert created_id is None, f"岗位顺序为 -1 仍被错误新增（postId={created_id}）"


# ================= 通知公告 =================
@defect("NOTICE-ADD-003", "公告类型为空时抛出 SQL 异常（notice_type 无默认值），未做参数校验且暴露底层错误")
def test_NOTICE_ADD_003(notice_api, cleanup, suffix):
    """公告类型为空：修复后应新增失败并提示“公告类型不能为空”，不暴露 SQL 异常，且不落库。"""
    title = f"auto_n3_{suffix}"
    res = notice_api.add({"noticeTitle": title, "noticeType": "", "noticeContent": "内容"})
    created_id = _notice_id(notice_api, title) if res.get("code") == 200 else None
    if created_id:  # 仅当因缺陷被误创建时才登记清理
        cleanup(lambda: notice_api.delete(created_id), f"删除误创建的公告 id={created_id}")
    # 修复后正确预期：接口拒绝且不落库
    assert res.get("code") == 500 and "公告类型不能为空" in res.get("msg", ""), f"实际: {res}"
    assert created_id is None, f"公告类型为空仍被错误新增（noticeId={created_id}）"


@defect("NOTICE-ADD-004", "非法公告类型 3 仍新增成功，未做类型合法性校验")
def test_NOTICE_ADD_004(notice_api, cleanup, suffix):
    """公告类型为非法值：修复后应新增失败并提示公告类型不合法，且不落库。"""
    title = f"auto_n4_{suffix}"
    res = notice_api.add({"noticeTitle": title, "noticeType": "3", "noticeContent": "内容"})
    created_id = _notice_id(notice_api, title) if res.get("code") == 200 else None
    if created_id:  # 仅当因缺陷被误创建时才登记清理
        cleanup(lambda: notice_api.delete(created_id), f"删除误创建的公告 id={created_id}")
    # 修复后正确预期：接口拒绝 + 回查确认非法类型公告未被错误新增
    assert res.get("code") == 500, f"预期非法类型被拒绝，实际: {res}"
    assert created_id is None, f"非法公告类型仍被错误新增（noticeId={created_id}）"
