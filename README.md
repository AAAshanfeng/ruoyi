# 若依 Vue 项目 · 接口自动化测试

基于 **Python + Requests + Pytest** 的若依（RuoYi）后台接口自动化项目：

- **第一批 45 条**常规接口用例（登录与用户 8、角色 11、菜单 5、部门 5、岗位 4、字典 7、公告 5），全部断言修复前的正常业务预期并**通过**。
- **登录专项 4 条**（`test_login.py`）：正确登录 / 错误密码 / 错误验证码 / 验证码为空，动态取码、不硬编码。
- **第二批 14 条**缺陷回归用例，按**修复后的正确预期**断言（既校验接口拒绝、也回查数据未被错误新增/修改），用 `xfail(strict=True)` 标记当前已知缺陷。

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
Token 不硬编码。全部环境配置集中在根目录 `config.py`：Base URL / 超时 / Redis 提供本地开发默认值，
**登录账号密码只从环境变量 `RUOYI_USERNAME` / `RUOYI_PASSWORD` 读取，明文凭证不进代码库**。

---

## 二、项目结构

```
ruoyi/
├── config.py            # 唯一配置入口：base_url/超时/Redis 模块级常量（环境变量可覆盖）+ 凭证仅从环境变量读取（无明文凭证，可安全入库）
├── core/
│   ├── client.py         # RuoYiClient：Session 复用 + 显式 get/post/put/delete + 三个断言辅助函数
│   └── auth.py           # TokenProvider：取验证码 → Redis 读答案 → 登录换 Token（带重试）
├── apis/                 # 各模块接口封装（user/role/menu/dept/post/dict/notice），方法=URL+参数
├── utils/tree.py         # 树形遍历与查找：walk / find_by / exists（普通递归，非生成器）
├── conftest.py           # Token/接口对象/suffix fixture、数据工厂（建-用-清）、严格清理校验
├── testcases/            # 第一批 45 条 + 登录专项 4 条 + 第二批 14 条缺陷回归用例
├── allure-results/       # pytest 运行自动产出的 Allure 结果数据（不入库）
├── allure-report/        # allure generate 渲染出的静态 HTML 报告（不入库）
├── 若依用例.xlsx / 自动化用例.txt   # 原始用例输入
├── 缺陷记录.md          # 逐条缺陷实测记录
├── pytest.ini
└── requirements.txt
```

### 核心模块当前实现

- **`core/client.py`**：`RuoYiClient` 使用 `requests.Session()` 复用连接；get/post/put/delete 四个方法各自直接调用对应动词，支持 `params/json/headers/with_token`；`with_token=False` 可发匿名请求（401 类用例）；保留 `last_response` 供调试。断言辅助为普通函数：`assert_ok`（code=200）、`assert_biz_error`（code=500+文案关键字）、`assert_unauthorized`（code=401，`path_contains` 参数真实参与断言，校验认证失败提示中包含请求路径）。
- **`core/auth.py`**：`TokenProvider.login()` 直线流程——`_get_captcha()` 取 uuid → `_read_code()` 从 Redis 读验证码答案（去 JSON 引号）→ `_post_login()` 提交登录；最多重试 5 次（应对 Redis 偶发读不到）；`captchaEnabled=false` 时自动降级免验证码登录；失败抛 `RuntimeError`。
- **`conftest.py`**：session 级 `client`/`anon_client`（结束关闭 Session）；`suffix` 用时间戳+列表计数保证数据命名唯一；七个接口对象 fixture；`cleanup(函数, "描述")` 登记用例自定义清理；`make_user/role/dept/menu/post/dict_type/dict_data/notice` 八个数据工厂（建-用-清）。清理统一由 `_run_cleanup` 执行固定三元组任务 `（描述, 删除函数, 存在检查函数）`，逆序、校验业务 code、失败汇总报错。
- **`utils/tree.py`**：`walk()` 用普通列表递归把树形 children 展平（兼容部门树/菜单扁平两种形态），`find_by()`/`exists()` 在其基础上按字段精确查找；供 conftest 与用例复用。

---

## 三、测试数据与独立性

- 新增/修改/删除类用例**运行时自造独立数据**（命名带唯一时间戳后缀 `auto_*`），
  使用生成的真实 ID 操作，**不依赖**用例表中手动遗留的固定 ID。
- 每条用例结束由 fixture `cleanup` / `make_*` 自动删除本次创建的数据；树形数据按“先子后父”逆序清理。
- **清理不静默吞异常**：`_run_cleanup` 按登记顺序逆序执行并校验删除接口业务 `code`；删除失败且复查发现数据仍存在时抛出 `RuntimeError` 明确报告残留（若记录已被用例正文删除则视为无需清理，不算失败）。
- **数据查找均按唯一字段精确匹配**（userName/roleName/postCode/noticeTitle/dictType 及菜单/部门名称）：因若依列表查询为 LIKE 模糊匹配，避免误命中同名子串记录。
- 字典数据依赖自造的独立字典类型；角色分配用户依赖自造的独立角色与用户。
- 执行后环境中不残留 `auto_*` 数据（已实测校验）。

---

## 四、运行方式

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 设置登录凭证（必需，仅环境变量，不写入代码）
# PowerShell：
$env:RUOYI_USERNAME = "admin"
$env:RUOYI_PASSWORD = "admin123"
# Linux/macOS： export RUOYI_USERNAME=admin RUOYI_PASSWORD=admin123

# 3. 运行全部用例（45 常规 + 4 登录 通过，14 已知缺陷 xfail）
#    pytest.ini 已配置 --alluredir，运行时自动生成 allure-results/
python -m pytest

# 4. 运行单个模块 / 登录专项 / 仅第二批回归
python -m pytest testcases/test_user.py -v
python -m pytest testcases/test_login.py -v
python -m pytest testcases/test_defect_regression.py -v

# 5. 生成并查看 Allure 报告（需 allure 命令行）
allure generate allure-results -o allure-report --clean
allure open allure-report
#   或直接： allure serve allure-results
```

> 前置条件：若依后端（8080）、前端（dev-api 代理）与 Redis（localhost:6379/db0）均已启动。
> 换环境执行可用环境变量覆盖非敏感项：`RUOYI_BASE_URL` / `RUOYI_TIMEOUT` / `RUOYI_REDIS_HOST` 等（见 `config.py`）。
> 若环境已关闭验证码（`captchaEnabled=false`），`TokenProvider` 会自动降级为免验证码登录。

---

## 五、执行结果

全量 63 条用例**真实运行**结果（最近一次全量执行，非虚构）：

```
49 passed, 14 xfailed in 521.43s (0:08:41)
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
| 登录专项 | 登录接口 | 4 | 通过（正确登录/错密码/错验证码/验证码为空） |
| 第二批 | 缺陷回归 | 14 | xfail（已知缺陷，均按修复后正确预期断言） |

Allure 报告统计：`failed:0, broken:0, passed:49, skipped(已知缺陷):14, total:63`。

---

## 六、第二批缺陷回归说明

`testcases/test_defect_regression.py` 覆盖以下 14 条**当前存在真实后端缺陷**的用例：
`USER-ADD-003/004/006/009`、`USER-EDIT-005`、`ROLE-ADD-006`、`ROLE-EDIT-005`、
`MENU-ADD-005/009`、`DEPT-ADD-007`、`DEPT-EDIT-003`、`POST-ADD-008`、`NOTICE-ADD-003/004`。

原则（遵守需求，不固化错误行为）：

- 断言写的是**修复后的正确预期**：不仅校验接口返回 `code=500` 且提示为业务文案（而非暴露 Java/SQL 异常），
  还**回查数据未被错误新增/修改**（如角色非法状态、负数排序、菜单/部门上级不存在、部门循环层级、岗位负数排序、公告非法类型均补充了“确认未落库/状态未变”的回查断言）。
- 用 `@pytest.mark.xfail(strict=True, reason="已知缺陷...")` 标记：缺陷未修复时判为 `xfail`（符合预期）；
  **一旦开发修复，用例会变为 `xpass`，strict 模式下报失败**，提醒维护者将其转正为常规通过用例。
- 断言刻意区分“校验被正确拒绝”与“偶然冲突导致的 500”（如手机号唯一性冲突、用户名“已存在”），
  避免因环境遗留数据产生假通过。
- 缺陷下若误创建脏数据，用例结束前按精确匹配清理；`DEPT-EDIT-003` 的循环层级先破环再逆序删除，
  执行后环境不残留 `auto_*` 数据（已实测校验）。

> 逐条缺陷的接口、实测响应、当前错误行为与期望修复行为，详见 [`缺陷记录.md`](./缺陷记录.md)。
