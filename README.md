<p align="center">
  <h1 align="center">若依 RuoYi · 后台接口自动化测试</h1>
  <p align="center">基于 pytest + requests + Redis + Allure 的接口测试与缺陷回归实践</p>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11-blue">
  <img alt="pytest" src="https://img.shields.io/badge/pytest-9.x-007acc">
  <img alt="requests" src="https://img.shields.io/badge/HTTP-requests-28a745">
  <img alt="redis" src="https://img.shields.io/badge/Captcha-redis-d03838">
  <img alt="Allure" src="https://img.shields.io/badge/report-Allure-00a8a8">
</p>

> 📊 **测试报告**：在线（配置 GitHub Pages 后）<https://aaashanfeng.github.io/ruoyi/>　|　本地：双击 `docs/index.html`，或 `allure open allure-report`
>
> 📋 **测试用例**：完整用例见 [`若依用例.xlsx`](./若依用例.xlsx)　|　代表性用例在线浏览见 [`docs/test-cases.md`](./docs/test-cases.md)　|　手工测试总结见 [`docs/manual-api-testing.md`](./docs/manual-api-testing.md)

---

## 一、项目简介

以开源后台管理系统 **RuoYi-Vue（若依）** 的 system 模块接口为被测对象，搭建的接口自动化测试工程：

- **被测系统**：`http://localhost/dev-api`（本地 nginx 代理 → 若依后端 8080），未改动任何后端源码与数据库。
- **测试目标**：验证用户/角色/菜单/部门/岗位/字典/公告等核心后台模块的接口契约与业务规则；对执行中发现的后端校验缺失类缺陷建立可持续运行的回归用例集。
- **用例规模**：**63 条** —— 第一批常规用例 45 条（全部通过）+ 登录专项 4 条 + 第二批缺陷回归 14 条（`xfail(strict=True)` 钉住）。用例编号、场景、预期严格对应《若依用例.xlsx》。
- **用例文档**：Excel《若依用例.xlsx》为**完整用例库**（登录验证/用户/角色/菜单/部门/岗位/字典/公告多个 Sheet）；[`docs/test-cases.md`](./docs/test-cases.md) 为按模块挑选的**代表性用例在线展示**（含正常/异常/缺陷回归）。
- **关键设计**：响应断言基于业务 `code` 而非 HTTP 状态码；验证码答案从后端 Redis 直读实现全自动登录；测试数据运行时自造、结束精确清理、环境零残留。

---

## 二、技术栈

| 类别 | 选型 | 版本 |
|---|---|---|
| 测试框架 | pytest | 9.0.2 |
| HTTP 请求 | requests（Session 复用） | 2.34.2 |
| 验证码直读 | redis（仅读 `captcha_codes:*`） | 8.2.0 |
| 测试报告 | allure-pytest + Allure CLI | 2.16.2 / 2.46.1 |
| 运行环境 | Python | 3.11.5 |

依赖全部固化在 `requirements.txt`，无其他第三方库（不直连 MySQL，数据库校验一律通过查询接口回查完成）。

---

## 三、测试范围与用例覆盖

| 业务模块 | 文件 | 用例数 | 覆盖内容 |
|---|---|---:|---|
| 用户管理 | `test_user.py` | 8 | 列表/详情/新增/修改/删除、无 Token、无效 Token、用户名重复 |
| 角色管理 | `test_role.py` | 11 | 列表/新增/修改/删除、状态变更、数据权限、菜单权限回查、分配/取消/查询已分配用户 |
| 菜单管理 | `test_menu.py` | 5 | 列表/新增/修改/删除、树结构 |
| 部门管理 | `test_dept.py` | 5 | 列表/新增/修改/删除、树结构 |
| 岗位管理 | `test_post.py` | 4 | 列表/新增/修改/删除 |
| 字典管理 | `test_dict.py` | 7 | 字典类型与字典数据的增删改查 |
| 通知公告 | `test_notice.py` | 5 | 列表/新增/修改/删除 |
| 登录专项 | `test_login.py` | 4 | 正确登录 / 密码错误 / 验证码错误 / 验证码为空 |
| 缺陷回归 | `test_defect_regression.py` | 14 | 后端校验缺失类缺陷，按修复后正确预期断言（见第九节） |
| **合计** | | **63** | 常规 45 + 登录 4 + 缺陷回归 14 |

> 按模块挑选的代表性用例（含请求方法/参数/预期）见 [`docs/test-cases.md`](./docs/test-cases.md)；完整用例以 [`若依用例.xlsx`](./若依用例.xlsx) 为准。

---

## 四、目录结构

```text
.
├── config.py                 # 唯一配置入口：base_url/超时/Redis 默认值，凭证仅从环境变量读取
├── core/
│   ├── client.py             # RuoYiClient：Session 复用 + get/post/put/delete + 断言辅助函数
│   └── auth.py               # TokenProvider：取验证码 → Redis 读答案 → 登录换 Token（带重试）
├── apis/                     # 接口封装，方法=URL+参数（user/role/menu/dept/post/dict/notice）
├── utils/tree.py             # 树形遍历查找：walk / find_by / exists（部门树、菜单兼容）
├── conftest.py               # fixture：Token、接口对象、suffix、cleanup、8 个数据工厂、严格清理
├── testcases/                # 63 条用例（按业务模块拆分，见第三节）
├── docs/test-cases.md        # 代表性接口用例展示（源自 Excel，GitHub 网页可直接阅读）
├── docs/manual-api-testing.md # 手工接口测试总结（范围/方法/工具/代表缺陷/与自动化关系）
├── docs/index.html           # Allure 单文件在线报告（GitHub Pages 发布源，随本地重跑手动更新）
├── allure-results/           # pytest 运行产物（不入库）
├── allure-report/            # Allure HTML 报告（不入库）
├── 若依用例.xlsx             # 完整用例库（原始输入）
├── 缺陷记录.md               # 14 条缺陷逐条实测记录
├── pytest.ini                # testpaths / -v / --alluredir / --clean-alluredir
└── requirements.txt
```

---

## 五、核心实现

### 1. 接口分层封装（`apis/` + `core/client.py`）

`RuoYiClient` 基于 `requests.Session()` 复用连接，四个显式方法支持 `params/json/headers/with_token`；`apis/` 每个模块一个类，用例只表达业务意图，URL 细节不外溢。

**关键实测结论**：若接口的 HTTP 状态码恒为 200，真实结果在响应体 `code`（200 成功 / 500 业务失败 / 401 未认证），因此断言辅助 `assert_ok` / `assert_biz_error` / `assert_unauthorized` 全部围绕业务 `code` 与 msg 文案编写；`assert_unauthorized(path_contains=...)` 会校验认证失败提示中确实包含被请求路径。

### 2. 动态验证码与 Token（`core/auth.py`）

若依算术型验证码 OCR 实测 0/20 成功，无法支撑稳定回归。方案改为**读后端 Redis**：

```text
GET /captchaImage → uuid ─→ GET redis: captcha_codes::{uuid} 取真实答案
                          └→ POST /login {username,password,code,uuid} → token
```

`TokenProvider.login()` 最多重试 5 次，`captchaEnabled=false` 时自动降级免验证码登录；Token 由 session 级 `client` fixture 注入，测试代码中不出现任何硬编码 Token。

### 3. Fixture 与测试数据管理（`conftest.py`）

- **命名唯一**：`suffix`（时间戳+计数）派生 `auto_u{suffix}` 等独立数据，用例互不冲突；
- **数据工厂**：`make_user/role/dept/menu/post/dict_type/dict_data/notice` 八个工厂「建-用-清」一体，创建后按唯一字段精确回查真实 ID；
- **精确匹配**：若依列表查询是 LIKE 模糊匹配，所有取 ID / 存在性判断都按唯一字段（userName/roleName/postCode/dictType…）精确比对，避免误删错判；
- **严格清理**：`cleanup` 与工厂 teardown 统一走 `_run_cleanup` —— 按登记**逆序**执行（先子后父）、校验删除接口业务 `code`、删除失败时复查记录是否真实存在（已被用例正文删过则不误报），任何真实失败汇总后抛 `RuntimeError`，不静默吞异常。

### 4. 缺陷回归（`test_defect_regression.py`）

14 条用例按**修复后的正确预期**编写断言：既校验接口应拒绝（`code=500` + 业务文案，而非暴露 Java/SQL 异常），又**回查数据未被错误新增/修改**（如非法状态未落库、循环层级未形成）。用 `xfail(strict=True)` 标记：未修复计 xfail，修复后自动转 XPASS 提醒摘除标记，不固化错误行为。

---

## 六、环境要求与配置

| 依赖 | 要求 | 说明 |
|---|---|---|
| 若依后端 | `localhost:8080` 已启动 | RuoYi-Vue 单体版 |
| 前端代理 | nginx `localhost`，`/dev-api` 转发 | 与用例表入口一致 |
| MySQL | 后端正常连接即可 | 本项目不直连数据库 |
| Redis | `localhost:6379` / db0 | 仅读取验证码 key，不写入 |
| Allure CLI | 报告生成用 | `npm install -g allure-commandline` 或 scoop |

配置集中在根目录 `config.py`，全部支持环境变量覆盖：

| 环境变量 | 用途 | 默认值 |
|---|---|---|
| `RUOYI_USERNAME` / `RUOYI_PASSWORD` | 登录凭证（**必填，只从环境变量读取，不落盘**） | 无 |
| `RUOYI_BASE_URL` / `RUOYI_TIMEOUT` | 接口入口 / 超时 | `http://localhost/dev-api` / 15s |
| `RUOYI_REDIS_HOST` / `PORT` / `DB` / `PASSWORD` | 验证码读取来源 | localhost / 6379 / 0 / 无密码 |

---

## 七、快速开始

```bash
# 1. 安装依赖
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# 2. 配置运行环境与凭证（不写入代码）
# PowerShell：
$env:RUOYI_USERNAME = "<登录账号>"
$env:RUOYI_PASSWORD = "<登录密码>"

# 3. 运行
python -m pytest                                        # 全量 63 条
python -m pytest testcases/test_role.py -v              # 单模块
python -m pytest testcases/test_defect_regression.py    # 仅缺陷回归
```

> 未设置凭证环境变量时，`config.py` 会在启动阶段直接给出中文提示报错。

---

## 八、测试执行结果与报告

最近一次全量执行（本机实测记录）：

```text
================= 49 passed, 14 xfailed in 523.24s (0:08:43) ==================
```

| 结果 | 数量 | 说明 |
|---|---:|---|
| PASS | 49 | 常规 45 + 登录专项 4 |
| XFAIL | 14 | 已知后端缺陷，按修复后预期断言 |
| FAIL / XPASS | 0 | — |

运行后环境零 `auto_*` 残留（对 7 个模块逐一查询校验）。Allure 统计与之一致：`passed:49, failed:0, broken:0, skipped(已知缺陷):14, total:63`。

### 报告查看

运行 pytest 后本地生成并查看：

```bash
pytest                                              # 自动生成 ./allure-results
allure generate allure-results -o allure-report --clean
allure open allure-report                           # 或： allure serve allure-results
```

### 发布为在线报告（GitHub Pages · 静态 docs 目录）

采用与参考项目一致的**静态单文件**方案：不用 GitHub Actions、不配 Self-hosted Runner，本机生成后提交 `docs/index.html` 即可。报告为自包含单文件（JS/CSS/数据全部内联），本地双击与在线托管都能打开。

1. 本机执行用例生成结果：`pytest`；
2. 用 `--single-file` 生成自包含报告到 `docs/`：
   ```bash
   allure.cmd generate ./allure-results -o ./docs --single-file
   ```
   > **不加 `--clean`**：否则会清空 `docs/` 内的 `test-cases.md`、`manual-api-testing.md`、`screenshots/` 等文档。
   > Windows PowerShell 若报 `allure.ps1` 被执行策略拦截，改用 `allure.cmd`（或直接在 cmd.exe 里运行 `allure`）。
3. 提交并推送 `docs/index.html`；
4. 仓库 **Settings → Pages → Source 选 `Deploy from a branch`，Branch 选 `main`、Folder 选 `/docs` → Save**（GitHub Pages 支持用默认分支的 `docs` 文件夹作为发布源）；
5. 访问 <https://aaashanfeng.github.io/ruoyi/>。

> ⚠️ 在线报告是**静态快照**：只有在本机重新执行 `pytest`、重新生成 `docs/index.html` 并提交推送后，线上内容才会更新；它不会自动反映最新一次运行，也不保证已部署（需先完成上述 Pages 设置）。

### 报告预览

> 以下截图基于最新一次全量执行结果（63 条用例：**49 passed / 14 xfailed**，总时长约 8m 34s）。

![Allure 报告总览](./docs/screenshots/allure_overview.png)

![用例详情：USER-LIST-004 无效 Token](./docs/screenshots/allure_case_detail.png)

---

## 九、代表性缺陷案例

14 条钉住缺陷的完整实测记录见 [`缺陷记录.md`](./缺陷记录.md)，此处摘 4 类典型：

| 用例 | 现象（实测） | 期望（修复后） |
|---|---|---|
| `USER-ADD-003` | 昵称为空仍新增成功，直接触发数据库异常并把 Java 报错暴露给前端 | `code=500` 提示"昵称不能为空"，不落库 |
| `ROLE-ADD-006` | 显示顺序 `-1` 保存成功 | 拒绝负数排序，不落库 |
| `DEPT-EDIT-003` | 部门上级改为自己的子部门成功，形成**循环层级**，该部门在前端消失 | 业务规则拦截；用例回查 `parentId` 未被子部门覆盖 |
| `NOTICE-ADD-003` | 公告类型为空抛 SQL 异常（`notice_type` 无默认值） | 参数校验先行，返回业务文案而非底层异常 |

缺陷回归断言的共同特点：**拒绝 + 回查**双校验——不仅断接口返回，还按唯一字段精确回查确认脏数据未落库/原数据未被错误修改，避免"偶然冲突 500"造成假通过。

---

## 十、说明

- 本项目为软件测试学习与求职展示用途，重点展示：接口分析与封装、可自动化的登录方案设计、独立数据管理、严格清理、缺陷定位与回归钉住、Allure 报告接入。
- 仓库不包含任何真实凭据：登录账号密码只从环境变量读取，`config.py` 可直接入库。
- 被测系统为本地部署的 RuoYi-Vue 默认环境，测试过程未修改后端源码、数据库结构及既有业务数据。
