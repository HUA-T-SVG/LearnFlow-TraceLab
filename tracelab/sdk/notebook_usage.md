# Jupyter / Notebook 接入

在 Notebook 第一个单元执行下面几行，之后任何一个单元报错都会自动上报，
IPython 的红色 traceback 保持不变。

## 单元 1：初始化

```python
import sys
sys.path.insert(0, r"D:\软件创新大赛\tracelab\sdk")  # 按实际路径改
import tracelab_hook

tracelab_hook.init(
    project_id="proj_xxx",                 # 用知序「实验采集」页里选中的项目 ID
    server_url="http://127.0.0.1:8000",     # 后端地址，局域网演示时换成电脑的 IP
)
```

`init` 会自动识别当前是否运行在 Jupyter 里：普通 Python 走 `sys.excepthook`，
Notebook 走 IPython 的 `set_custom_exc`。

## 单元 2：制造一次真实的维度错误

```python
import numpy as np

X = np.zeros((64, 128), dtype=np.float32)
W = np.zeros((64, 10), dtype=np.float32)
X @ W      # ValueError: matmul ... 单元下方照常显示红色报错
```

后端会收到 `error_type=ValueError`、出错行源码和 `X / W` 的 shape，
不会收到数组里的数值。

## 单元 3：记录一次调参（可选）

```python
@tracelab_hook.track_exp(run_name="exp_02_lr_0.001", hyperparams={"lr": 0.001}, hypothesis_note="降学习率看是否更稳")
def train(lr: float, epochs: int = 5):
    # 这里放你的训练代码
    return {"val_acc": 0.912, "train_loss": 0.21}

train(lr=0.001)
```

参数 `lr / epochs` 会进 `hyperparams`，返回的 dict 会进 `metrics`。
不想用装饰器时直接调：

```python
tracelab_hook.log_experiment(
    "exp_03_standardized",
    hyperparams={"scaler": "StandardScaler", "lr": 0.001},
    metrics={"val_acc": 0.925},
    hypothesis_note="先标准化再划分数据集",
)
```

## 常见问题

- **后端没开**：上报最多等 2 秒后放弃，Notebook 报错照常显示；不会影响接下来的单元。
- **想核对上报内容**：`tracelab_hook.init(..., dry_run=True)`，或脚本里加 `--dry-run`，会把 JSON 打到终端。
- **换项目**：重新 `init(project_id="proj_yyy")` 即可，钩子不会重复安装。
- **关闭钩子**：`tracelab_hook.shutdown()`。
- **局域网真机**：`server_url` 用电脑的局域网地址（如 `http://192.168.1.8:8000`），后端启动时加 `--host 0.0.0.0`。
- **隐私边界**：上报的 `code_snippet` 是出错行上下 5 行的**源码**。如果学号、姓名、成绩这类敏感字面量就写在出错行附近，会随代码片段一起上传。敏感数据请从文件或环境变量读取，不要直接写成字面量。
- **Notebook 变量太多**：摘要最多 12 项，出错行里出现过的变量优先保留；IPython 自己的 `_ih/In/Out` 等不会占用名额。
