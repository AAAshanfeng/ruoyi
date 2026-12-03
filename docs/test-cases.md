# 接口测试用例（代表性摘录）

> 本文档从 [`若依用例.xlsx`](../若依用例.xlsx) 的「接口测试用例」表中挑选**有代表性的用例**在线展示，
> 覆盖各核心业务模块的正常场景、异常场景与缺陷回归场景，便于 GitHub 直接浏览。
>
> - **完整用例以 Excel 为准**（共 63 条自动化实现，Excel 收录更全的手工/接口用例集），本 Markdown 不重复罗列全部用例。
> - 用例编号、场景、请求方法、参数与预期结果**均取自 Excel 原始记录**，未作改写。
> - 缺陷回归类用例在代码中以 `xfail(strict=True)` 标记，详见 [`缺陷记录.md`](../缺陷记录.md)。
> - URL 中的 `{协议名+域名}` 即被测环境入口，本项目默认 `http://localhost`（`/dev-api` 代理到后端 8080）。

图例：✅ 正常场景　⚠️ 异常场景　🐞 缺陷回归场景

---

## 一、登录认证

| 编号 | 场景 | 方法 | URL | 请求数据 | 预期结果 | 类型 |
|---|---|---|---|---|---|---|
| `LOGIN-API-001` | 登录成功 | POST | `/dev-api/login` | `username=admin, password=••••••, code=当前有效验证码, uuid=对应uuid` | 登录成功，返回有效 Token | ✅ |
| `LOGIN-API-006` | 错误验证码 | POST | `/dev-api/login` | `username=admin, password=••••••, code=错误值, uuid=对应uuid` | 登录失败，提示"验证码错误"，不返回 Token | ⚠️ |
| `LOGIN-API-007` | 验证码为空 | POST | `/dev-api/login` | `code=空` | 返回验证码校验失败信息，不允许登录 | ⚠️ |

> 说明：登录用例的真实密码通过环境变量注入，文档与代码库均不保存明文凭证。

---

## 二、用户管理

| 编号 | 场景 | 方法 | URL | 请求数据 | 预期结果 | 类型 |
|---|---|---|---|---|---|---|
| `USER-LIST-001` | 正常查询用户列表 | GET | `/dev-api/system/user/list` | `pageNum=1, pageSize=10` | `code=200`，返回用户列表与 `total` | ✅ |
| `USER-LIST-003` | 不传 Token 查询 | GET | `/dev-api/system/user/list` | 请求头为空 | `code=401`，认证失败拒绝访问 | ⚠️ |
| `USER-ADD-001` | 正常新增用户 | POST | `/dev-api/system/user` | `userName=apitest, nickName=apitest, password=••••••` | `code=200`，回查用户已新增且字段一致 | ✅ |
| `USER-ADD-005` | 用户名重复 | POST | `/dev-api/system/user` | `userName=apitest`（已存在） | `code=500`，提示"登录账号已存在" | ⚠️ |
| `USER-ADD-003` | 昵称为空 | POST | `/dev-api/system/user` | `nickName="", userName=apitest02` | **预期** `code=500` 提示昵称不能为空（实际后端未校验，触发数据库异常并暴露底层错误） | 🐞 |

---

## 三、角色管理

| 编号 | 场景 | 方法 | URL | 请求数据 | 预期结果 | 类型 |
|---|---|---|---|---|---|---|
| `ROLE-ADD-001` | 正常新增角色 | POST | `/dev-api/system/role` | `roleName=APIRole, roleKey=api_role, roleSort=5, menuIds=[100,1001]` | `code=200`，回查角色及菜单权限与提交一致 | ✅ |
| `ROLE-ASGN-003` | 正常分配用户 | PUT | `/dev-api/system/role/authUser/selectAll` | `roleId=106, userIds=111` | `code=200`，再查已分配用户列表含该用户 | ✅ |
| `ROLE-ADD-006` | 显示顺序为负数 | POST | `/dev-api/system/role` | `roleSort=-1` | **预期** 拒绝负数排序、不落库（实际 `code=200` 保存 -1 且前端显示 -1） | 🐞 |

---

## 四、菜单管理

| 编号 | 场景 | 方法 | URL | 请求数据 | 预期结果 | 类型 |
|---|---|---|---|---|---|---|
| `MENU-ADD-001` | 正常新增目录 | POST | `/dev-api/system/menu` | `menuName=APIDir, parentId=0, path=apidir, menuType=M` | `code=200`，回查目录字段与提交一致 | ✅ |
| `MENU-EDIT-002` | 上级菜单改为自身 | PUT | `/dev-api/system/menu` | `menuId=2010, parentId=2010` | `code=500`，提示上级不能选自己或子菜单，层级不变 | ⚠️ |
| `MENU-ADD-009` | 上级菜单不存在 | POST | `/dev-api/system/menu` | `parentId=999999`（不存在） | **预期** 拦截、不生成孤立菜单（实际 `code=200` 新增成功，缺父节点存在性校验） | 🐞 |

---

## 五、部门管理

| 编号 | 场景 | 方法 | URL | 请求数据 | 预期结果 | 类型 |
|---|---|---|---|---|---|---|
| `DEPT-ADD-001` | 正常新增顶级部门 | POST | `/dev-api/system/dept` | `parentId=100, deptName=APIDept, orderNum=9` | `code=200`，回查部门归属与字段一致 | ✅ |
| `DEPT-ADD-007` | 上级部门不存在 | POST | `/dev-api/system/dept` | `parentId=999999` | **预期** 业务拦截（实际 `code=500` 抛出 `SysDept.getStatus()` 空指针并暴露 Java 异常） | 🐞 |
| `DEPT-EDIT-003` | 上级部门改为子部门 | PUT | `/dev-api/system/dept` | `deptId=204, parentId=205`（205 为 204 下级） | **预期** 拒绝、不形成循环层级（实际 `code=200` 修改成功，导致部门 204 及子部门前端消失） | 🐞 |

---

## 六、岗位管理

| 编号 | 场景 | 方法 | URL | 请求数据 | 预期结果 | 类型 |
|---|---|---|---|---|---|---|
| `POST-ADD-001` | 正常新增岗位 | POST | `/dev-api/system/post` | `postCode=api_post, postName=API岗位, postSort=5` | `code=200`，回查岗位字段与提交一致 | ✅ |
| `POST-EDIT-002` | 修改为重复岗位编码 | PUT | `/dev-api/system/post` | `postId=6, postCode=ceo`（已存在） | `code=500`，提示岗位编码已存在，原信息不变 | ⚠️ |
| `POST-ADD-008` | 岗位顺序为负数 | POST | `/dev-api/system/post` | `postSort=-1` | **预期** 拒绝、提示不能小于 0（实际 `code=200` 新增成功，前端显示 -1） | 🐞 |

---

## 七、字典管理

| 编号 | 场景 | 方法 | URL | 请求数据 | 预期结果 | 类型 |
|---|---|---|---|---|---|---|
| `DICT-TYPE-006` | 正常新增字典类型 | POST | `/dev-api/system/dict/type` | `dictName=API字典, dictType=api_dict, status=0` | `code=200`，回查类型字段一致 | ✅ |
| `DICT-TYPE-009` | 新增字典类型重复 | POST | `/dev-api/system/dict/type` | `dictType=sys_user_sex`（已存在） | `code=500`，提示字典类型已存在 | ⚠️ |
| `DICT-DATA-005` | 同类型字典键值重复 | POST | `/dev-api/system/dict/data` | `dictType=sys_user_sex, dictValue=0` | `code=500`，提示该字典类型内键值已存在 | ⚠️ |

---

## 八、通知公告

| 编号 | 场景 | 方法 | URL | 请求数据 | 预期结果 | 类型 |
|---|---|---|---|---|---|---|
| `NOTICE-ADD-001` | 正常新增公告 | POST | `/dev-api/system/notice` | `noticeTitle=API公告, noticeType=1, noticeContent=<p>内容</p>` | `code=200`，回查公告类型/内容/状态一致 | ✅ |
| `NOTICE-ADD-002` | 缺少公告标题 | POST | `/dev-api/system/notice` | `noticeTitle="", noticeType=1` | `code=500`，提示公告标题不能为空 | ⚠️ |
| `NOTICE-ADD-003` | 缺少公告类型 | POST | `/dev-api/system/notice` | `noticeType=""` | **预期** 提示类型不能为空（实际 `code=500` 抛 SQL 异常 `Field 'notice_type' doesn't have a default value`） | 🐞 |

---

> 完整用例（含 UI 侧、更多边界与全部 14 条缺陷回归）见 [`若依用例.xlsx`](../若依用例.xlsx) 与代码 `testcases/`；
> 逐条缺陷的接口、实测响应与期望修复见 [`缺陷记录.md`](../缺陷记录.md)。
