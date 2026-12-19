# TraceLab 工程目录结构与核心接口契约 (`API_SPEC.md`)

> **多 AI 协同使用说明（重要）**
> 本文件是整个项目开发的**单一事实源（Single Source of Truth）**。
> 当你让不同的 AI 分别编写前端页面、后端接口、Python 捕获钩子或平板画布组件时，**务必将本文件对应的目录规范、表结构与接口 JSON 契约贴入提示词中**，确保不同 AI 生成的代码字段完全对齐、零冲突联调。

---

## 零、全系统代码模块难度分级与 AI 分工总表

| 编号 | 代码模块 | 难度 | 预计耗时 | AI 可直接生成比例 | 推荐交给哪类 AI | 建议阶段 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **M1** | 后端脚手架与数据库模型 | ⭐ | 0.5 天 | ~95% | 任意代码补全 / 通用编程 AI | 初赛前 |
| **M2** | Python/Jupyter 异常与指标捕获 SDK | ⭐⭐ | 1 天 | ~85% | 擅长 Python 底层/调试的 AI | 初赛前 |
| **M3** | 手机端轻量采集页（拍照+录音） | ⭐⭐ | 1~2 天 | ~90% | 擅长前端组件/UI 生成的 AI | 初赛前 |
| **M8** | 流量/延迟埋点与统计评测脚本 | ⭐⭐ | 1 天 | ~95% | 擅长 Python 数据分析的 AI | 复赛前 |
| **M4** | 三端 WebSocket 实时同步与离线缓存 | ⭐⭐⭐ | 2~3 天 | ~80% | 强逻辑/架构推理型 AI | 寒假 |
| **M5** | 电脑端控制台 UI + 溯源与报告导出 | ⭐⭐⭐ | 2~3 天 | ~85% | 带“看图写前端”能力的视觉 AI | 初赛前出极简版，寒假完善 |
| **M6** | 多模态对齐、向量检索与分级 Prompt 引擎 | ⭐⭐⭐⭐ | 3~4 天 | ~70% | 高阶推理型 AI（你需把控业务规则） | 初赛前出基础版，寒假调优 |
| **M7** | 平板端手写画布 + 虚线纠偏 + 埋雷批改 | ⭐⭐⭐⭐⭐ | 4~6 天 | ~60% | 强编程 AI（需喂官方文档防 API 过时） | 寒假攻坚 |

---

## 一、推荐工程目录结构（单人全栈最易维护）

采用前后端分离但同仓管理（Monorepo）的结构，全部核心代码仅依赖 **Python + TypeScript**：

```text
tracelab/
├── docs/                           # 赛题文档与接口规范
│   ├── API_SPEC.md                 # 本接口契约文件
│   └── 问卷与原型/                  # 队友产出的 UI 图、问卷数据
├── ai_logs/                        # 留存各模块关键 Prompt 与排错记录（复赛可选提交材料）
│   ├── M1_backend_prompt.md
│   ├── M6_prompt_eval.md
│   └── M7_canvas_debug.md
├── backend/                        # Python FastAPI 后端（M1, M4, M6, M8）
│   ├── app/
│   │   ├── main.py                 # FastAPI 入口、CORS 与静态资源挂载
│   │   ├── config.py               # 环境变量（API Key、存储路径、端口）
│   │   ├── database.py             # SQLite 连接与 Session 管理
│   │   ├── models.py               # SQLAlchemy 数据表模型（M1）
│   │   ├── schemas.py              # Pydantic 请求/响应校验模型（严格对齐本契约）
│   │   ├── middleware/
│   │   │   └── telemetry.py        # 流量字节数（KB）与响应耗时统计中间件（M8）
│   │   ├── routers/
│   │   │   ├── projects.py         # 项目管理接口
│   │   │   ├── assets.py           # 手机/平板素材上传与人工纠偏接口（M3, M7）
│   │   │   ├── traces.py           # 报错捕获、L1~L3 分级提示与溯源接口（M2, M6）
│   │   │   ├── experiments.py      # 实验指标记录与报告导出接口
│   │   │   ├── reviews.py          # 埋雷逆向自测生成与红笔批改判分接口（M7）
│   │   │   └── ws.py               # 三端 WebSocket 实时广播与接续（M4）
│   │   └── services/
│   │       ├── vision_asr.py       # 多模态板书/手写识别与语音转写封装（M6）
│   │       ├── rag_align.py        # Chroma 向量入库与跨模态检索对齐（M6）
│   │       ├── scaffold_llm.py     # L1~L3 可控脚手架与埋雷出题状态机（M6）
│   │       └── report_gen.py       # 实验证据链 Markdown/PDF 导出（M5）
│   ├── data/                       # 本地 SQLite 文件、Chroma 向量库、上传图片/音频（加入 .gitignore）
│   └── requirements.txt
├── sdk/                            # 电脑端轻量捕获脚本（M2）
│   ├── tracelab_hook.py            # Python/Jupyter 异常拦截与 @track_exp 装饰器
│   └── demo_bug.py                 # 用于验证维度报错与数据泄露捕获的测试脚本
└── frontend/                       # 三端自适应 Web/PWA（React + Vite + Tailwind CSS）（M3, M5, M7）
    ├── src/
    │   ├── api/                    # 统一 HTTP 与 WebSocket 客户端（含 IndexedDB 离线缓存）
    │   ├── pages/
    │   │   ├── PhoneCapture.tsx    # 手机端视图：拍照增强、录音切片、碎片排雷卡（M3）
    │   │   ├── TabletCanvas.tsx    # 平板端视图：tldraw/Excalidraw 纠偏与红笔批改（M7）
    │   │   └── PcWorkbench.tsx     # 电脑端视图：报错时间线、L1~L3 面板、溯源对比与导出（M5）
    │   └── components/             # 公共组件（依据溯源卡片、置信度标定弹窗等）
    └── package.json
```

> **前端落地说明（更新）**：M3 已接入现有「知序」Vue 3 工程，页面为 `知序/src/views/ExperimentCaptureView.vue`，路由 `/capture`，接口客户端为 `知序/src/api/tracelab.ts`。下面的 `frontend/` React 目录树只作早期方案参考，不再新建。

---

## 二、数据库表结构设计（SQLite / SQLAlchemy）

> 以下表结构可直接交给 AI 生成 `backend/app/models.py`（建议使用 `SQLAlchemy 2.0` 或 `SQLModel`）。

```sql
-- 1. 学习与实验项目表（按课程或实验主题划分，如“机器学习-线性回归实验”）
CREATE TABLE projects (
    id TEXT PRIMARY KEY,                    -- UUID 字符串
    title TEXT NOT NULL,                    -- 项目/课程实验名称
    course_name TEXT NOT NULL,              -- 所属课程（如：机器学习、大数据技术）
    description TEXT DEFAULT '',            -- 实验目标描述
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 2. 多端学习资产表（手机拍的板书/录音、平板手写草图、PPT 页）
CREATE TABLE study_assets (
    id TEXT PRIMARY KEY,                    -- UUID
    project_id TEXT NOT NULL,               -- 关联 projects.id
    device_source TEXT NOT NULL,            -- 'phone' | 'tablet' | 'pc'
    asset_type TEXT NOT NULL,               -- 'blackboard_photo' | 'audio_clip' | 'handwriting' | 'slide_page'
    file_path TEXT NOT NULL,                -- 本地存储相对路径
    raw_content TEXT DEFAULT '',            -- AI 初始识别文本/LaTeX/转写稿
    corrected_content TEXT DEFAULT '',      -- 用户人工纠偏后的确认文本（优先用于检索）
    confidence REAL DEFAULT 1.0,            -- 识别综合置信度 (0.0 ~ 1.0)
    uncertain_boxes TEXT DEFAULT '[]',      -- JSON 字符串：低置信度区域坐标及候选词 [{"x":..,"y":..,"w":..,"h":..,"text":..,"conf":0.62}]
    audio_timestamp_sec REAL DEFAULT 0.0,   -- 若为录音/对齐片段，记录起始秒数
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id)
);

-- 3. 电脑端代码报错捕获与溯源提示表
CREATE TABLE error_traces (
    id TEXT PRIMARY KEY,                    -- UUID
    project_id TEXT NOT NULL,
    error_type TEXT NOT NULL,               -- 如 'RuntimeError', 'ValueError', 'KeyError'
    error_message TEXT NOT NULL,            -- 原始报错摘要
    code_snippet TEXT NOT NULL,             -- 脱敏后的出错代码上下文（前后各 5 行）
    tensor_summary TEXT DEFAULT '{}',       -- JSON：局部变量形状/类型摘要 {"X_train": "ndarray(800, 12)", "W": "Tensor(10, 64)"}
    matched_concept TEXT DEFAULT '',        -- 识别出的核心错误概念标签（如：矩阵维度不匹配 / 数据泄露）
    evidence_ids TEXT DEFAULT '[]',         -- JSON 数组：关联到的 study_assets.id 列表
    hint_l1 TEXT DEFAULT '',                -- L1：原理与思路点拨（默认可见）
    hint_l2 TEXT DEFAULT '',                -- L2：变量与行级定位提示
    hint_l3 TEXT DEFAULT '',                -- L3：局部修复示范（严禁全量重写）
    unlocked_level INTEGER DEFAULT 1,       -- 用户当前解锁到的提示等级 (1 | 2 | 3)
    is_resolved BOOLEAN DEFAULT FALSE,      -- 用户是否已独立修复通过
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id)
);

-- 4. 实验超参与指标记录表（用于生成实验成长证据链）
CREATE TABLE experiment_logs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    run_name TEXT NOT NULL,                 -- 第 N 次实验命名（如：exp_03_lr_0.001）
    hyperparams TEXT DEFAULT '{}',          -- JSON：{"lr": 0.001, "batch_size": 32, "scaler": "StandardScaler"}
    metrics TEXT DEFAULT '{}',              -- JSON：{"train_loss": 0.21, "val_acc": 0.89}
    hypothesis_note TEXT DEFAULT '',        -- 用户/语音记录的本次调参假设
    linked_asset_ids TEXT DEFAULT '[]',     -- 关联的手写草图/板书 ID
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id)
);

-- 5. 逆向“埋雷”自测任务表（平板红笔批改 AI 错误）
CREATE TABLE review_challenges (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    source_trace_id TEXT DEFAULT '',        -- 基于哪次历史报错生成的针对性题目
    flawed_content TEXT NOT NULL,           -- 故意埋入隐蔽错误的推导步骤/伪代码（Markdown/LaTeX）
    planted_flaw_truth TEXT NOT NULL,       -- 标准答案：真实埋雷位置与错因说明（仅后端判分用）
    student_annotation_path TEXT DEFAULT '',-- 平板提交的红笔圈画合并图路径
    student_voice_explain TEXT DEFAULT '',  -- 学生口述的纠错原因转写
    passed BOOLEAN DEFAULT FALSE,           -- 是否精准找出并解释了核心错误
    feedback TEXT DEFAULT '',               -- 判分反馈
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id)
);

-- 6. 运行时流量与性能埋点表（复赛《测试文档》数据来源）
CREATE TABLE telemetry_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint TEXT NOT NULL,
    method TEXT NOT NULL,
    request_bytes INTEGER DEFAULT 0,        -- 上行请求字节数
    response_bytes INTEGER DEFAULT 0,       -- 下行响应字节数
    latency_ms REAL DEFAULT 0.0,            -- 总响应耗时（毫秒）
    llm_tokens INTEGER DEFAULT 0,           -- 本次消耗大模型 Token 数（如有）
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

---

## 三、核心 REST API 接口契约

所有接口统一前缀 `/api/v1`，统一 JSON 响应格式：

```json
{
  "code": 0,
  "message": "ok",
  "data": {}
}
```
*(约定：`code == 0` 表示成功；非 0 表示业务错误，`message` 为可读错误提示)*

> **M1～M3 实现状态（2026-12-12）**
> 项目、素材、异常、实验日志四类接口已在 `tracelab/backend` 用 FastAPI + SQLAlchemy + SQLite 落地，前端采集页在知序 Vue 工程内。所有接口成功时 HTTP 状态为 `200`，请以 `code` 判断业务结果。
>
> | 错误码 | 含义 |
> | :--- | :--- |
> | `40001` | 参数不合法（缺字段、类型不对、数值越界） |
> | `40401` | 项目不存在 |
> | `40402` | 异常记录等资源不存在 |
> | `41301` | 上传文件超过大小上限 |
> | `41501` | 文件类型不支持（如图片接口传了 txt） |
> | `50000` | 服务内部错误，详情看后端日志 |

### 3.1 项目管理
- **`POST /api/v1/projects`** — 新建学习/实验项目
  - Request: `{"title": "线性回归与梯度下降实验", "course_name": "机器学习", "description": "..."}`
  - Response `data`: `{"id": "proj_01", "title": "...", "created_at": "..."}`
- **`GET /api/v1/projects`** — 获取项目列表
  - Response `data`: `{"total": 3, "projects": [{"id": "proj_01", "title": "...", "course_name": "...", "counts": {"assets": 2, "traces": 1, "experiments": 0}}]}`
- **`GET /api/v1/projects/{project_id}`** — 项目详情，`data.counts` 返回该项目的素材、异常、实验数量
- **`DELETE /api/v1/projects/{project_id}`** — 删除项目及关联记录（素材文件一并清理），用于联调时清理测试数据

### 3.2 多端资产采集与“人机互纠”（M3 + M7）

#### M6.2 课堂录音转写

- 上传只保存原音。手动确认后使用 `POST /api/v1/projects/{project_id}/assets/{asset_id}/transcribe`，首次传 `{"consent":true,"ticket":""}`，重试使用最新 ticket。只接受布尔值 true。返回当前素材，后台异步处理，开始和结束发送项目内 RECOGNITION_CHANGED。处理中可重新获取项目素材。
- 录音新增 `transcription` 对象，其他素材为 null。字段包括 state（off、idle、running、failed、ready）、ticket、note、duration_ms、cached、segments。每段包含 start_ms、end_ms、text。时间区间左闭右开，从单条原始录音的零点起算，独立于 audio_timestamp_sec 和人工证据定位。空文本表示本段未识别到文字。
- 完成后按段合并写入 raw_content，保留 corrected_content。中断时 segments 保留已完成的片段。旧批次重试返回 409，跨项目返回 404，未确认或类型错误返回 400，服务关闭返回 503。配置和验收见[录音转写与回听](./tracelab/docs/M6.2_录音转写与回听.md)。
- 裸 `.aac` 的素材额外返回 `playback_url`，指向原素材路径加 `?playback=wav`。播放器优先使用该字段，其他格式继续用 `file_url`。原始文件地址和字节保持不变。回听支持 GET、HEAD 和 Range。副本在本机首次访问时生成，解码失败返回 422，无需启用转写，不发送云端请求。
- 同项目相同字节的录音优先复用已完成结果，其次加入有效批次。合并时保留最远已保存断点。旧任务已有完整连续片段时，经校验后可本地恢复完成，不重复发送。保留原有扣费记录及人工稿。
- 每个后端进程最多同时发送 4 个转写请求。排队不扣费，发送前复核任务、密钥及项目额度，每段按秒向上取整。已经发出的请求无法撤回。多进程部署不共享并发上限。

#### M6.2 已实现的板书识别

- 上传、项目素材列表和工作台中的板书素材增加 `recognition`。其他素材返回 null。接口默认关闭云端上传，启用方式见[本机说明](./tracelab/docs/M6.2_板书识别与验收.md)。
- 手动识别使用 `POST /api/v1/projects/{project_id}/assets/{asset_id}/recognize`。请求示例为 `{"mode":"ocr","ticket":""}`。mode 必须与服务端通告的 ocr 或 ocr_flash 一致，失败重试时带最新 ticket。返回当前素材，后台完成后发送项目内 RECOGNITION_CHANGED 通知，客户端重新读取。
- recognition.state 取 off、idle、running、ready、failed。另含 mode、ticket、note、regions、review_text、cached、pages 和 tokens。重复调用已成功或进行中的任务不重发。模式冲突或过期重试返回 409，跨项目访问返回 404，识别关闭返回 503。
- raw_content 保存去除版面标记的 OCR 文字。review_text 单独保存可选复核稿，corrected_content 仍由人工确认。regions 项为 `{x,y,w,h,text,review}`，左上角为原点，坐标和宽高都按图片尺寸归一化到 0～1。uncertain_boxes 仅包含待核对区域。新识别任务的 confidence 为 null。以下早期设计示例中的置信度仅作示意。

- **`POST /api/v1/assets/upload`** (`multipart/form-data`) — 手机/平板上传板书图、录音或手写草图
  - Form 字段：`project_id`, `device_source` (`phone`/`tablet`/`pc`), `asset_type` (`blackboard_photo`/`audio_clip`/`handwriting`/`slide_page`), `file` (二进制文件), `audio_timestamp_sec` (可选，录音起点 Unix 秒；本地文件上传填 0)
  - 后端保存原文件，向同项目客户端广播 `ASSET_ADDED`。录音需要单独确认后才会转写，板书是否自动识别取决于后端配置。
  - Response `data`:
    ```json
    {
      "asset_id": "ast_101",
      "file_url": "/static/uploads/proj_01/ast_101.jpg",
      "raw_content": "L(\\theta) = \\frac{1}{2m} \\sum (h_\\theta(x) - y)^2",
      "confidence": 0.78,
      "uncertain_boxes": [
        {"box_id": "b1", "x": 120, "y": 45, "w": 60, "h": 35, "text": "2m", "conf": 0.58}
      ]
    }
    ```
- **`PATCH /api/v1/assets/{asset_id}/correct`** — 用户在平板点击虚线框后提交纠偏结果
  - Request:
    ```json
    {
      "corrected_content": "L(\\theta) = \\frac{1}{2n} \\sum (h_\\theta(x) - y)^2",
      "resolved_box_ids": ["b1"]
    }
    ```
  - 后端动作：更新 `corrected_content` → 局部刷新向量索引 → 广播 `ASSET_CORRECTED`。
- **`GET /api/v1/projects/{project_id}/assets`** — 按项目读取素材（M3 刷新后回看、MiniMax 验证落库用）
  - Query：`asset_type`（可选，按类型筛选）、`limit`（默认 50）、`offset`
  - Response `data`: `{"total": 2, "assets": [{"asset_id": "ast_101", "asset_type": "blackboard_photo", "file_url": "/static/uploads/proj_01/ast_101.jpg", "raw_content": "", "confidence": 1.0, "uncertain_boxes": [], "audio_timestamp_sec": 0.0, "created_at": "..."}]}`
  - **M1 实际行为**：只保存原文件与元数据，`raw_content`、`uncertain_boxes`、`corrected_content` 为空，视觉识别由 M6、纠偏由 M7 补齐；`file_url` 是相对路径，前端拼上 API 地址即可预览。

### 3.3 电脑端报错捕获与 L1~L3 溯源提示（M2 + M6）
- **`POST /api/v1/traces/capture`** — Python/Jupyter Hook 自动上报报错现场
  - Request:
    ```json
    {
      "project_id": "proj_01",
      "error_type": "RuntimeError",
      "error_message": "mat1 and mat2 shapes cannot be multiplied (64x128 and 64x10)",
      "code_snippet": "14: x = self.fc1(x)\n15: out = torch.matmul(x, self.W2)  # <-- Error",
      "tensor_summary": {
        "x": "Tensor(shape=[64, 128], dtype=float32)",
        "self.W2": "Tensor(shape=[64, 10], dtype=float32)"
      }
    }
    ```
  - 后端动作：向量检索匹配最相关的板书/平板笔记 `evidence_ids` → 生成 L1~L3 分级提示（默认只激活 `unlocked_level = 1`）→ WebSocket 广播 `ERROR_CAPTURED` 通知电脑控制台与平板端联动跳转。
  - Response `data`:
    ```json
    {
      "trace_id": "tr_205",
      "matched_concept": "矩阵乘法维度对齐与转置",
      "unlocked_level": 1,
      "hint_l1": "矩阵相乘要求前者的列数等于后者的行数。请对照你平板笔记中记录的权重矩阵维度定义，检查 W2 的行列方向。",
      "evidences": [
        {
          "asset_id": "ast_101",
          "asset_type": "blackboard_photo",
          "file_url": "/static/uploads/proj_01/ast_101.jpg",
          "excerpt": "第 3 讲板书：W^(l) 维度应为 (d_in, d_out)"
        }
      ]
    }
    ```
- **`GET /api/v1/traces/{trace_id}/hint?level=2`** — 学生主动点击解锁更深一级提示（`level` 为 `2` 或 `3`）
  - Response `data`: `{"trace_id": "tr_205", "unlocked_level": 2, "hint_text": "..."}`
- **`PATCH /api/v1/traces/{trace_id}/resolve`** — 标记本次报错已独立修复（后续同类代码正常跑通时由 SDK 自动触发或手动确认）
- **`GET /api/v1/projects/{project_id}/traces`** — 按项目读取异常（`limit`/`offset`），`data`: `{"total": 1, "traces": [...]}`
- **`GET /api/v1/traces/{trace_id}`** — 单条异常详情
- **当前行为**：`capture` 落库异常类型、消息、脱敏代码片段与变量形状。初始 `matched_concept` 为空、`unlocked_level = 1`、`evidence_ids = []`。异常创建、列表、详情、修复响应和工作台只返回已解锁的提示字段，未解锁的键不出现在响应中。报告不导出分级提示。工作台自查步骤不会修改后端解锁等级，`GET /traces/{id}/hint` 留给 M6。

### 3.4 实验日志与证据链报告导出（M2 + M5）
- **`POST /api/v1/experiments/log`** — 记录一次调参运行
  - 可选字段 `linked_asset_ids` 默认为空数组。接受素材 ID 字符串数组和旧客户端传入的 JSON 数组字符串，按首次出现顺序去重。格式非法、ID 为空或带首尾空白返回 HTTP 400 / 40001。素材不存在或属于其他项目返回 HTTP 404 / 40402，整条实验不写入。
  - Request: `{"project_id": "proj_01", "run_name": "exp_04", "hyperparams": {"lr": 0.001}, "metrics": {"val_acc": 0.912}, "hypothesis_note": "加入标准化后收敛更稳"}`
- **`GET /api/v1/projects/{project_id}/report`** — 导出“推演—试错—指标”完整 Markdown 实验报告
  - Response `data`: `{"markdown": "# 实验报告证据链\n...", "stats": {"total_runs": 6, "resolved_errors": 4}}`
- **`GET /api/v1/projects/{project_id}/experiments`** — 按项目读取实验记录，`data`: `{"total": 2, "experiments": [{"experiment_id": "exp_01", "run_name": "...", "hyperparams": {...}, "metrics": {...}, "created_at": "..."}]}`
- **M5 实际行为**：报告按时间正序包含素材 ID、原文件相对路径、定位、报错和修复状态、实验参数、指标与相邻实验差值。统计包含 `total_runs`、`total_errors`、`resolved_errors`、`total_assets`。前端使用同一份 Markdown 下载和打印为 PDF。
- `GET /api/v1/projects/{project_id}/workbench` 返回 `{project, stats, events}`。事件按创建时间倒序，含 `kind`（trace/run/asset）、`id`、`at` 和 `data`。报错与实验还含 `positions`，按素材 ID 索引。仅展示属于本项目的素材关联。
- `PUT /api/v1/projects/{project_id}/records/{record_id}/evidence/{asset_id}` 关联报错或实验与素材。可省略请求体保留原标记，或传 `{"box":[0.1,0.2,0.8,0.9]}`（原图左、上、右、下的比例，范围 0～1）或 `{"seconds":12.5}`（音频内播放位置）。同一路径 DELETE 解除关联及其定位。记录或素材不属于此项目返回 404，类型不匹配或位置无效返回 400。有效变化提交后广播 `EVIDENCE_CHANGED`，只包含 `record_id`。
- 工作台调用原有修复接口时携带 `?project_id=...` 以验证归属。旧客户端仍可省略参数。项目归属检查不能替代用户鉴权。
- 历史关联字段无法解析为字符串数组时，关联和解除请求返回 HTTP 409 / 40902，避免覆盖原记录。管理员可参考 [M5 说明](./tracelab/docs/M5_工作台与验收.md) 在本地预览和修复单条记录。

### 3.5 “逆向埋雷”自测与红笔批改（M7）
- **`POST /api/v1/reviews/generate`** — 根据历史高频错因生成 1 道“埋雷”推导/伪代码卡片
  - Request: `{"project_id": "proj_01", "target_trace_id": "tr_205"}`
  - Response `data`: `{"challenge_id": "rev_09", "flawed_content": "步骤1：对全量数据集 X 做 StandardScaler...\n步骤2：train_test_split 划分训练集..."}`
- **`POST /api/v1/reviews/{challenge_id}/grade`** (`multipart/form-data`) — 平板提交红笔圈画合并图 + 语音解释
  - Form 字段：`annotation_image` (文件), `voice_explain` (文本或音频文件)
  - Response `data`: `{"passed": true, "feedback": "找得很准！先整体标准化再划分数据集会导致测试集均值方差泄露到训练集中。"}`

### 3.6 运行时流量与性能统计（M8）
- **`GET /api/v1/telemetry/summary`** — 获取用于《测试文档》的聚合统计指标
  - Response `data`: `{"total_requests": 142, "avg_latency_ms": 485.2, "total_upload_kb": 1840.5, "total_download_kb": 312.0, "avg_tokens_per_trace": 620}`

### 3.7 健康检查（本轮新增）
- **`GET /api/v1/health`** — 联调时确认服务、数据库状态与上传限制
  - Response `data`: `{"status": "ok", "db": "ok", "version": "0.1.0", "max_upload_mb": 25}`
  - `status` 为 `degraded` 时 `db` 字段会带上失败原因，便于排查数据库文件被占用或路径无权限。

### 3.8 前端接入约定（知序）
- 前端只通过 `知序/src/api/tracelab.ts` 访问后端，API 地址读 `VITE_TRACELAB_API_BASE`（默认 `http://127.0.0.1:8000`）。
- 图片/音频预览地址由 `file_url` 拼上 API 前缀生成，不把这个前缀写死在数据库里。
- 上传用 `XMLHttpRequest` 以便展示真实进度；`fetch` 负责其余 JSON 接口。

---

## 四、三端实时同步 WebSocket 协议（M4）

- **连接地址**：`ws://<server_ip>:8000/ws/{project_id}?device=phone|tablet|pc`
- **统一消息信封**：
  ```json
  {
    "event": "事件名",
    "sender": "phone | tablet | pc | server",
    "timestamp": 1796560000,
    "payload": {}
  }
  ```
- **核心事件列表**：
  1. `ASSET_ADDED`：手机拍完板书或平板新建手写后广播，`payload` 携带 `asset_id` 与预览 URL，其余设备自动刷新时间线。
  2. `ASSET_CORRECTED`：平板纠偏识别文本后广播，电脑端联动更新依据卡片内容。
  3. `ERROR_CAPTURED`：电脑端代码报错后广播，`payload` 携带 `trace_id` 与匹配的 `evidence_ids`，平板端可一键弹出对应的参考公式高亮视图。
  4. `HANDOFF_FOCUS`：状态接续事件（如用户在平板点击“推到电脑继续写实验”），`payload` 为 `{"target_device": "pc", "focus_type": "trace", "target_id": "tr_205"}`。
  5. `PING` / `PONG`：每 20 秒心跳保活，防止手机/平板息屏断连后状态丢失。

---

### M4 实现约定

通信范围是单个 FastAPI 进程内的项目房间。浏览器来源沿用 `TRACELAB_CORS_ORIGINS`，设备只能取 `phone`、`tablet`、`pc`。未知项目、设备或未允许的浏览器来源拒绝连接。项目房间隔离消息，当前没有用户级鉴权。

- 浏览器登录后在 `/#/capture` 选择项目，先订阅，再按项目重读 REST 快照。每 20 秒发 `PING`，服务端答 `PONG`，65 秒未收到消息则关闭。断线采用有上限的指数退避并加随机延迟。设备更换或项目切换会关闭上个连接。
- 连接或离开触发 `ROOM_STATE`，例如 `{"devices":{"pc":1,"tablet":1,"phone":2}}`。数字表示连接数，同类型多个窗口分别计数。
- 服务端仅在数据提交成功后发布通知。客户端使用对应项目的 REST 数据刷新，不将事件当作记录追加。断线错过的通知由重连后的快照补齐。通知不携带完整学生代码或素材内容。
- `ASSET_ADDED` 携带 `asset_id` 和 `file_url`。`ERROR_CAPTURED` 携带 `trace_id` 和 `evidence_ids`。`TRACE_RESOLVED` 携带 `trace_id`，`EXPERIMENT_LOGGED` 携带 `experiment_id`。M4 已支持接收 `ASSET_CORRECTED` 刷新，实际纠偏操作与广播触发点归 M7。
- 客户端只发送 `PING` 和 `HANDOFF_FOCUS`。接续的 `focus_type` 可为 `asset` 或 `trace`，校验记录属于此项目，真实发送角色取自连接。仅同项目指定的其他设备类型收到，目标类型有多个窗口时均接收。发送方收到 `HANDOFF_RESULT`，包含原三字段及 `sent`，表示发送成功的连接数，不能证明用户已阅读。无人在线时为 0，不排队。无法定位或消息格式有误返回 `ERROR`，载荷为 `{"message":"原因"}`。项目删除后关闭连接，关闭码 4404。
- `POST /api/v1/assets/upload` 增加可选表单字段 `operation_id`，长度 1 至 80，限字母、数字、下划线和连字符。相同项目、相同标识、相同文件字节及设备、类型、录制时间的重试返回同一素材，不再广播。同标识不同内容返回 HTTP 409，业务码 40901。不同项目独立计数。旧客户端省略标识时沿用每次新建的行为。
- 显式传空或重复提供 `operation_id` 返回 HTTP 400 / 40001。`audio_timestamp_sec` 必须为有限非负数。实验参数、指标和异常摘要中的数值也必须有限。历史非法时间戳读取时按 0 秒展示，历史 JSON 中的非有限数值读取为 `null`，原记录不变。
- 创建项目的 `title` 和 `course_name` 都必填，去掉首尾空白后不能为空。历史素材的非有限 `confidence` 按 0 返回。Python SDK 发送实验参数和指标前将 NaN 和正负无穷转换为 `null`，并在标准错误流提示，原始实验返回值保持不变。
- 上传时先在数据目录暂存并计算摘要，持有写锁后重新确认项目存在。SQLite 写锁超时返回 HTTP 503 / 50301，附 `Retry-After: 2`。重试上传沿用原操作标识。
- 删除项目时一起删除复习挑战记录，并登记文件清理任务。素材下载按数据库记录校验，删除后新请求返回 404。若文件暂时被占用，删除响应的 `data.cleanup_pending` 为 true。服务启动时及每 15 秒会重试未完成的任务。
- 新表 `upload_receipts` 以 `(project_id, operation_id)` 为主键，同一事务记录素材 ID 和内容摘要。后端启动创建缺表，保留既有数据。删除项目时一起清理回执。删除与写入并发时，先提交的写入由删除请求一并清理，删除后到达的写入返回 404。
- 若断线时错过 4404，客户端通过项目详情接口核实。仅 HTTP 404 且业务码 40401 确认项目不存在。1008 表示连接被拒绝，等待手动重连。无法确认原因的连接失败按退避策略重试，连续失败三次显示诊断提示。

## 五、电脑端 Python/Jupyter Hook 最小示例（供 M2 开发参考）

```python
# sdk/tracelab_hook.py 核心接入方式（写进你的实验 Notebook 第一行即可）
# import tracelab_hook
# tracelab_hook.init(project_id="proj_01", server_url="http://127.0.0.1:8000")
```

**约定安全脱敏原则**（写给 AI 生成 M2 时必须遵守）：
1. 绝不读取 `torch.Tensor` 或 `pd.DataFrame` 的具体数值内容，**只提取 `.shape`、`.dtype` 和 `df.columns.tolist()`**。
2. 只截取引发异常的当前用户工作目录文件上下 5 行代码，忽略第三方库（`site-packages`）内部冗长源码。
3. 上报请求设置 `timeout=2.0` 秒且包在 `try...except` 内，**后端未启动时绝不能影响学生本地代码正常运行**。

> **M2 已实现**：`tracelab/sdk/tracelab_hook.py` 同时接管 `sys.excepthook` 与 IPython `set_custom_exc`，`@track_exp` / `log_experiment` 按 `POST /api/v1/experiments/log` 记账；示例见 `tracelab/sdk/demo_bug.py` 与 `tracelab/sdk/notebook_usage.md`。`init(..., dry_run=True)` 可只打印上报 JSON，便于核对脱敏结果。

---

## 六、给不同 AI 派活的提示词模板（M1~M8，直接复制使用）

> **派活方法**：每次把下方对应模块的提示词 + 上文 `API_SPEC.md` 的对应表结构/接口 JSON 一起发给对应的 AI，并要求它把关键交互存进 `ai_logs/` 目录。

1. **派给通用编程 AI（M1 后端脚手架）**：
   > “请严格按照下面 `API_SPEC.md` 第一、二、三节的目录结构、SQLite 表结构和 REST 接口格式，使用 Python FastAPI + SQLAlchemy 2.0 + Pydantic v2 生成 `backend/app/database.py`、`models.py`、`schemas.py`、`main.py` 和 `routers/projects.py`。要求代码注释使用简体中文，响应统一包装为 `{code, message, data}`。”

2. **派给 Python 专长 AI（M2 捕获 SDK）**：
   > “请帮我编写 `sdk/tracelab_hook.py` 和测试脚本 `sdk/demo_bug.py`。要求同时兼容标准 Python（`sys.excepthook`）和 Jupyter Notebook（`IPython.get_ipython().set_custom_exc`），发生异常时提取当前工作目录代码上下 5 行与局部变量 `Tensor`/`ndarray`/`DataFrame` 的 `.shape`、`.dtype`、列名摘要，通过 `requests.post(..., timeout=2.0)` 发送到 `POST /api/v1/traces/capture`（接口格式见下），并保证钩子内部绝不抛出二次异常影响原程序。”

3. **派给前端 UI AI（M3 手机采集页 + M5 电脑控制台）**：
   > “这是我们队友画的界面原型图（附截图）和后端接口规范（附 `API_SPEC.md` 第三节）。请用 React + TypeScript + Tailwind CSS 实现 `PhoneCapture.tsx`（含原生相机拍照兜底、语音录制与上传进度展示）和 `PcWorkbench.tsx`（三栏布局：报错时间线、L1/L2/L3 渐进解锁提示面板、右侧证据原图高亮与 Markdown 报告导出）。”

4. **派给强逻辑架构 AI（M4 实时同步）**：
   > “请基于 `API_SPEC.md` 第四节 WebSocket 协议，编写 FastAPI `routers/ws.py` 连接管理器（按 `project_id` 广播）以及前端 `useProjectSync.ts` Hook（含 20 秒 Ping/Pong 心跳、断线指数退避重连、断网期间用 `IndexedDB` 暂存待上传请求并在重连后自动补发）。”

5. **派给高阶推理 AI（M6 多模态与脚手架引擎）**：
   > “请编写 `backend/app/services/vision_asr.py`、`rag_align.py` 和 `scaffold_llm.py`。要求调用视觉模型识别板书/手写图返回结构化文本与存疑框坐标，存入 Chroma 向量库；当收到 `POST /api/v1/traces/capture` 时检索关联课堂资料，并使用 Pydantic 严格约束输出 `hint_l1`、`hint_l2`、`hint_l3` 与 `evidence_ids`，严禁越级输出完整代码答案。”

6. **派给强编程 AI（M7 平板手写纠偏与埋雷画布，务必附最新画板文档）**：
   > “这是当前版本 `tldraw` / `Excalidraw` 的官方 API 示例文档（粘贴文档片段）。请基于它编写 `TabletCanvas.tsx`：1) 支持加载手写识别后返回的高亮/虚线 `uncertain_boxes` 浮层，点击弹窗修改 `corrected_content` 并调用 `PATCH /api/v1/assets/{id}/correct`；2) 实现‘埋雷批改’模式，展示含错推导卡片并允许用红笔圈画，提交时把底图与红笔批注合并导出为 PNG 上传至 `POST /api/v1/reviews/{id}/grade`。”

7. **派给数据分析 AI（M8 埋点统计与评测）**：
   > “请编写 FastAPI 统计中间件 `middleware/telemetry.py` 记录每次请求的上行/下行字节数和耗时（ms）存入 `telemetry_logs` 表，并编写一个 Python 数据分析脚本，连接 SQLite 读取实验统计表和对照组试用数据，用 `matplotlib`/`seaborn` 画出端云流量对比图、响应延迟箱线图和对照组独立改错率显著性检验图（300 DPI，支持中文显示）。”
