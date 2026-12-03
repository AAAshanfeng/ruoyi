# 若依 Vue 项目 · 接口自动化测试

基于 **Python + Requests + Pytest** 的若依（RuoYi）后台接口自动化项目：

- **第一批 45 条**常规接口用例（登录与用户 8、角色 11、菜单 5、部门 5、岗位 4、字典 7、公告 5），全部断言修复前的正常业务预期并**通过**。
- **第二批 14 条**缺陷回归用例，按**修复后的正确预期**断言，用 `xfail(strict=True)` 标记当前已知缺陷。

用例编号、测试场景与预期结果均严格保留原始用例语义；报告已接入 **Allure**。

---

## 一、环境与接口分析（实测，非猜测）

- 入口：`http://localhost/dev-api`（前端 nginx 代理，与用例表 URL 一致）
- 响应信封：`{"code": <业务码>, "msg": "...", "data/rows/total/token": ...}`
  - ⚠️ **HTTP 状态码恒为 200**，真实结果在业务字段 `code`：`200` 成功、`500` 业务失败、`401` 未认证。
  - 因此所有断言均校验 `code` + 关键业务字段，而非仅 HTTP 状态码。
- 登录：`GET /captchaImage` 取算术型验证码 → 后端把答案写入 Redis `captcha_codes::{uuid}`
  → `POST /login {username,password,code,uuid}` 返回 `token`。

### Token 获取方式（关键设计）
若依默认验证码为**算术型**（如 `0+5=?`），OCR 实测极不稳定（0/20 成功），无法支撑可重复执行。
本项目采用**从后端 Redis 读取真实验证码答案**的方式登录：稳定、不修改源码/数据库/业务数据，
Token 不硬编码，账号密码与 Redis 连接信息均来自 `config/config.yaml`。

---

## 二、项目结构

```
ruoyi/
├── config/
│   ├── config.yaml       # base_url、账号、Redis、超时等环境配置（不硬编码）
│   └── settings.py       # 配置加载
├── core/
│   ├── client.py         # RuoYiClient 统一请求 + 响应解析 + 断言辅助
│   └── auth.py           # TokenProvider：Redis 读验证码 → 登录 → Token
├── apis/                 # 各模块接口封装（user/role/menu/dept/post/dict/notice）
├── utils/tree.py         # 部门/菜单树形结构遍历与查找
├── conftest.py           # Token fixture、接口对象、数据工厂（建-用-清）、Allure 自动打标
├── testcases/            # 第一批 45 条 + 第二批 14 条缺陷回归用例
├── allure-results/       # pytest 运行自动产出的 Allure 结果数据
├── allure-report/        # allure generate 渲染出的静态 HTML 报告
├── pytest.ini
└── requirements.txt
```

---

## 三、测试数据与独立性

- 新增/修改/删除类用例**运行时自造独立数据**（命名带唯一时间戳后缀 `auto_*`），
  使用生成的真实 ID 操作，**不依赖**用例表中手动遗留的固定 ID。
- 每条用例结束由 fixture `cleanup` / `make_*` 自动删除本次创建的数据；树形数据按“先子后父”逆序清理。
- 字典数据依赖自造的独立字典类型；角色分配用户依赖自造的独立角色与用户。
- 执行后环境中不残留 `auto_*` 数据（已实测校验）。

---

## 四、运行方式

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 运行全部用例（45 通过 + 14 已知缺陷 xfail）
#    pytest.ini 已配置 --alluredir，运行时自动生成 allure-results/
python -m pytest

# 3. 运行单个模块 / 仅第二批回归
python -m pytest testcases/test_user.py -v
python -m pytest testcases/test_defect_regression.py -v

# 4. 生成并查看 Allure 报告（需 allure 命令行）
allure generate allure-results -o allure-report --clean
allure open allure-report
#   或直接： allure serve allure-results
```

> 前置条件：若依后端（8080）、前端（dev-api 代理）与 Redis（localhost:6379/db0）均已启动。
> 若环境已关闭验证码（`captchaEnabled=false`），`TokenProvider` 会自动降级为免验证码登录。

---

## 五、执行结果

全量 59 条用例**真实运行**结果（非虚构）：

```
45 passed, 14 xfailed in 485.23s (0:08:05)
```

| 批次 | 模块 | 用例数 | 结果 |
|------|------|--------|------|
| 第一批 | 登录与用户管理 | 8 | 通过 |
| 第一批 | 角色管理 | 11 | 通过 |
| 第一批 | 菜单管理 | 5 | 通过 |
| 第一批 | 部门管理 | 5 | 通过 |
| 第一批 | 岗位管理 | 4 | 通过 |
| 第一批 | 字典管理 | 7 | 通过 |
| 第一批 | 通知公告 | 5 | 通过 |
| 第二批 | 缺陷回归 | 14 | xfail（已知缺陷，均按修复后正确预期断言） |

Allure 报告统计：`failed:0, broken:0, passed:45, skipped(已知缺陷):14, total:59`。

---

## 六、第二批缺陷回归说明

`testcases/test_defect_regression.py` 覆盖以下 14 条**当前存在真实后端缺陷**的用例：
`USER-ADD-003/004/006/009`、`USER-EDIT-005`、`ROLE-ADD-006`、`ROLE-EDIT-005`、
`MENU-ADD-005/009`、`DEPT-ADD-007`、`DEPT-EDIT-003`、`POST-ADD-008`、`NOTICE-ADD-003/004`。

原则（遵守需求，不固化错误行为）：

- 断言写的是**修复后的正确预期**（如返回 `code=500` 且提示为业务文案而非暴露 Java/SQL 异常），
  **不是**当前的错误行为（如 `code=200` 保存成功）。
- 用 `@pytest.mark.xfail(strict=True, reason="已知缺陷...")` 标记：缺陷未修复时判为 `xfail`（符合预期）；
  **一旦开发修复，用例会变为 `xpass`，strict 模式下报失败**，提醒维护者将其转正为常规通过用例。
- 断言刻意区分“校验被正确拒绝”与“偶然冲突导致的 500”（如手机号唯一性冲突、用户名“已存在”），
  避免因环境遗留数据产生假通过。
- 缺陷下若误创建脏数据，用例结束前按精确匹配清理；`DEPT-EDIT-003` 的循环层级先破环再逆序删除，
  执行后环境不残留 `auto_*` 数据（已实测校验）。

> 逐条缺陷的接口、实测响应、当前错误行为与期望修复行为，详见 [`缺陷记录.md`](./缺陷记录.md)。
