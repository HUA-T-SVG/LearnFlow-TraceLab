# 知序 · LearnFlow × TraceLab

知序提供知识图谱、复习计划、题目练习和仿真实验。TraceLab 将课堂板书、录音、Python 或 Jupyter 异常及实验指标归入同一个项目，方便回看实验过程。

当前版本包含 M1 至 M5。前端位于 [知序](./知序)，后端和捕获工具位于 [tracelab](./tracelab)。接口规划见 [API_SPEC.md](./API_SPEC.md)，当前可用的接口和测试命令见 [运行与联调说明](./tracelab/README.md)。

M5 在「仿真实验 → 实验工作台」中集中展示报错现场、实验对比与课堂证据。在板书上拖动框选，或记录音频播放位置，然后导出 Markdown 或使用浏览器打印为 PDF。详见 [工作台演示与验收](./tracelab/docs/M5_工作台与验收.md)。

M4 在「实验采集」中加入同项目实时同步、跨设备定位和离线待传。测试断网后重新打开页面时，请使用生产构建，先完成一次在线加载。详见 [三端演示步骤与验收](./tracelab/docs/M4_三端同步与验收.md)。

## 本地启动

准备 Python 3.11 和 Node.js 20 或更高版本。从仓库根目录打开两个 PowerShell 终端。

**终端一 · 启动后端**

```powershell
cd .\tracelab\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**终端二 · 启动前端**

```powershell
cd .\知序
npm.cmd ci
npm.cmd run dev
```

打开 [知序](http://127.0.0.1:5173)，用演示账号 `林知序` 和演示密码 `learnflow` 进入「仿真实验 → 实验采集」。创建一个项目，上传图片和音频，然后刷新页面确认素材仍可查看。

## 在同一项目里验证异常捕获

复制页面上的项目 ID，在仓库根目录打开第三个终端，将命令中的 `proj_xxx` 换成实际 ID。

```powershell
.\tracelab\backend\.venv\Scripts\python.exe .\tracelab\sdk\demo_bug.py --project-id proj_xxx --case shape
```

示例会故意触发一次矩阵维度错误。终端显示 `ValueError` 后刷新采集页，应能看到出错行和变量形状。使用 Notebook 请参考 [Jupyter 接入说明](./tracelab/sdk/notebook_usage.md)。

## 数据与访问范围

- 当前版本用于本地演示。登录状态仅保存在浏览器中，后端尚未实现用户鉴权或项目权限控制，请勿直接暴露到公网。
- SDK 会发送报错附近的源码和异常消息。请用示例数据测试，避免把密钥和个人信息写在源码或异常消息中。
- 数据库和上传素材默认保存在 `tracelab/backend/data/`，每次新克隆会从空库开始。仓库只提供环境变量示例。
