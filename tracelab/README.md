# TraceLab × 知序本地运行与联调

M6.2 的[板书识别与验收](./docs/M6.2_板书识别与验收.md) 包含 Windows 本机密钥保存、手动识别、可选 Flash 复核和离线测试。云端识别默认关闭。

[录音转写与回听](./docs/M6.2_录音转写与回听.md) 使用独立的 `-EnableASR` 开关。录音需要在工作台手动确认，支持搜索文字、分段回听和中断续传。

M5 入口为 `/#/workbench`，也可以在「实验采集」中选好项目后点击「实验工作台」。[工作台演示与验收](./docs/M5_工作台与验收.md) 包含项目准备、交互步骤和测试命令。

在知序中选择实验项目，手机上传板书和录音，电脑端 Python/Jupyter 钩子上报真实报错，同项目的其他窗口自动更新。M4 增加跨端定位、自动重连和离线待传。详见 [三端同步与验收](./docs/M4_三端同步与验收.md)。

| 位置 | 内容 |
| --- | --- |
| [`tracelab/backend`](./backend) | FastAPI、SQLAlchemy 2.0、SQLite；项目 / 素材 / 异常 / 实验日志接口 |
| [`tracelab/sdk`](./sdk) | `tracelab_hook`：标准 Python 与 Jupyter 异常捕获、`@track_exp` |
| [`知序`](../知序) | 现有 Vue 3 工程，新增 `/capture`「实验采集」页 |
| [`tracelab/tests`](./tests) | 浏览器端到端脚本与测试素材 |
| [`API_SPEC.md`](../API_SPEC.md) | 接口契约（新增读取接口已同步进去） |

## 一、后端 M1

以下 PowerShell 示例从仓库根目录开始。使用 Python 3.11+，开发环境安装后端、SDK 示例和测试依赖。仅运行后端时可将 `requirements-dev.txt` 换成 `requirements.txt`。

```powershell
cd .\tracelab\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

启动（日常只需这两行）：

```powershell
cd .\tracelab\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- 接口文档：<http://127.0.0.1:8000/docs>
- 健康检查：<http://127.0.0.1:8000/api/v1/health>
- 数据文件在 `backend/data/tracelab.db`，素材在 `backend/data/uploads/<project_id>/`。备份时请一起保存。
- 仅在可信局域网用演示数据测试手机访问。把 `--host 127.0.0.1` 换成 `--host 0.0.0.0`，启动前将手机访问的前端地址加入 `TRACELAB_CORS_ORIGINS`，前端 API 地址填电脑的局域网 IP 和后端端口。当前后端没有用户鉴权。

配置走环境变量，均有默认值，示例见 [`backend/.env.example`](./backend/.env.example)：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `TRACELAB_DATA_DIR` | `backend/data` | 数据库与上传文件的根目录 |
| `TRACELAB_DB_PATH` | `<DATA_DIR>/tracelab.db` | 单独指定 SQLite 文件 |
| `TRACELAB_DATABASE_URL` | 由上一项推导 | 换成 PostgreSQL 时用 |
| `TRACELAB_MAX_UPLOAD_MB` | `25` | 单文件上限 |
| `TRACELAB_CORS_ORIGINS` | `127.0.0.1:5173` 等四条 | 允许的前端来源，逗号分隔 |

## 二、捕获 SDK M2

```powershell
cd .\tracelab\sdk
..\backend\.venv\Scripts\python.exe demo_bug.py --project-id proj_xxx --case shape
```

- `--case shape`：真实 numpy 矩阵乘法维度错误；`--case privacy`：带学号、成绩、花名册的错误，用来核对脱敏。
- 加 `--dry-run` 只打印将要上报的 JSON，不发请求。
- 后端没启动也能跑：终端照常打印原 traceback，最多等 2 秒放弃上报。
- Notebook 接入见 [`sdk/notebook_usage.md`](./sdk/notebook_usage.md)；IPython 注入的 `_ih/In/Out` 等不会占用变量摘要名额，出错行里的变量优先保留。
- 上报的代码片段是出错行上下 5 行源码，敏感字面量不要写在报错行附近（见 notebook_usage 的隐私边界）。

## 三、前端 M3

```powershell
cd .\知序
npm.cmd ci             # 已装过可跳过
npm.cmd run dev
```

打开 <http://127.0.0.1:5173>，登录后左侧「仿真实验 → 实验采集」；页面里新建项目、拍照/选图、录音/选音频，
素材列表和异常列表都按项目隔离，刷新后仍在。

- API 地址通过 `VITE_TRACELAB_API_BASE` 配置，默认 `http://127.0.0.1:8000`，参考 [`知序/.env.example`](../知序/.env.example)。
- 真机访问：`npm.cmd run dev -- --host 0.0.0.0`，手机打开 `http://<电脑IP>:5173`；
  浏览器的相机/麦克风在非 HTTPS 的局域网地址下会被限制，此时页面会退回到「选择图片 / 选择录音文件」。
- 生产构建：`npm.cmd run build`，产物在 `知序/dist/`。

## 四、自检命令

| 目的 | 命令 | 需要 |
| --- | --- | --- |
| M1 接口冒烟（20 项） | `.venv\Scripts\python.exe tests\smoke_m1.py`（在 `backend/`） | 后端已启动 |
| M2 钩子自检（29 项） | `.venv\Scripts\python.exe ..\sdk\tests\verify_m2.py`（在 `backend/`） | 无需真实后端，脚本自带假服务端 |
| M2 真实 Jupyter 回归（10 项） | `.venv\Scripts\python.exe ..\sdk\tests\verify_jupyter.py`（在 `backend/`） | 后端已启动，已安装开发依赖 |
| 浏览器全链路（19 项） | `npm.cmd test`（在 `tracelab/tests/`） | 后端 8000 + 前端 5173 |
| M4 三端专项与旧版回归 | `.venv\Scripts\python.exe ..\tests\run_m4.py --full`（在 `backend/`） | 已装开发、前端和浏览器测试依赖，自动启动临时服务 |
| 项目隔离与读写（13 项） | `.venv\Scripts\python.exe tests\verify_isolation.py --project-id proj_xxx`（在 `backend/`） | 使用浏览器测试输出的项目 ID |

首次运行浏览器测试前，在仓库根目录执行以下命令。测试会新建项目并上传登录页截图与合成音频，建议使用独立的测试数据目录。

```powershell
cd .\tracelab\tests
npm.cmd ci
npx.cmd playwright install chromium
```

自定义端口时，设置 `ZHIXU_URL` 为前端地址、`TRACELAB_SERVER_URL` 为后端地址，确保与前端的 `VITE_TRACELAB_API_BASE` 一致。可用 `TRACELAB_PYTHON` 指定 Python 解释器。

## 五、本轮接口

WebSocket 地址为 `/ws/{project_id}?device=phone|tablet|pc`。房间只在单进程内共享。事件与上传幂等约定详见 [接口契约第四节](../API_SPEC.md)。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/api/v1/health` | 服务、数据库状态与上传限制 |
| POST / GET | `/api/v1/projects` | 新建项目 / 项目列表（带各项目计数） |
| GET / DELETE | `/api/v1/projects/{project_id}` | 项目详情 / 删除项目及关联数据 |
| POST | `/api/v1/assets/upload` | 板书、录音等素材上传 |
| GET | `/api/v1/projects/{project_id}/assets` | 按项目读素材，刷新回看用 |
| POST | `/api/v1/traces/capture` | SDK 上报异常 |
| GET | `/api/v1/projects/{project_id}/traces` | 按项目读异常 |
| GET | `/api/v1/traces/{trace_id}` | 单条异常详情 |
| PATCH | `/api/v1/traces/{trace_id}/resolve` | 标记已独立修复 |
| POST | `/api/v1/experiments/log` | 记录超参与指标 |
| GET | `/api/v1/projects/{project_id}/experiments` | 按项目读实验记录 |
| GET | `/api/v1/projects/{project_id}/workbench` | 工作台时间线、证据和统计 |
| PUT / DELETE | `/api/v1/projects/{project_id}/records/{record_id}/evidence/{asset_id}` | 关联、标记或解除课堂依据 |
| GET | `/api/v1/projects/{project_id}/report` | Markdown 实验报告、统计 |

统一响应 `{"code": 0, "message": "ok", "data": ...}`；错误码见 `API_SPEC.md` 第三节开头。

## 六、留给后续模块的接入点

- **M4 WebSocket** 已接入。后续在 M7 纠偏提交成功后调用 `app.routers.ws.broadcast` 发布 `ASSET_CORRECTED`，前端已监听此事件。
- **M6 视觉识别 / 检索 / L1~L3** 在上传或异常事务提交后接入，避免在写锁内等待模型。保留手动关联与定位数据，并区分模型生成的建议和学生已确认的证据。
- **M7 平板纠偏 / 埋雷**：`PATCH /assets/{asset_id}/correct` 与 `review_challenges` 表已预留，接口未实现。
- **M8 埋点**：`telemetry_logs` 表已建，中间件未写，可在 `main.py` 挂 `middleware/telemetry.py`。

M4 增加 `upload_receipts` 和 `pending_upload_cleanup`，M5 增加 `evidence_marks`。服务启动时自动创建缺少的表。
