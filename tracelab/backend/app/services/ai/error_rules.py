"""M6.4-A 数据科学常见错误规则库（纯本地、可解释、不调用大模型）。

定位：
- 基于现有异常类型、错误消息、脱敏代码片段、变量 shape/dtype 以及可选
  的 metrics/notes 做初筛，不执行任何用户代码，不修改原始数据；
- 规则返回稳定 rule_id、知识类别、命中证据、所需上下文与建议检查方向，
  供后续向量检索与 M6 提示编排复用；
- 置信度使用 high / medium / low / insufficient 等级，不输出虚假的精确概率；
- 数据泄露、过拟合、梯度爆炸属于“风险”而不是可由普通报错直接坐实的问题：
  只有存在额外证据时才返回 suspected，证据不足时返回 needs_more_evidence，
  绝不返回 matched。
"""

from __future__ import annotations

import ast
import copy
import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

# 规则使用的启发式阈值：只用于判断“是否值得作为风险提示”，不是概率或精确结论。
OVERFIT_ACC_GAP_THRESHOLD = 0.10
OVERFIT_LOSS_RATIO_THRESHOLD = 1.5
OVERFIT_LOSS_GAP_THRESHOLD = 0.05
GRAD_NORM_EXPLOSION_THRESHOLD = 100.0


class ConfidenceLevel(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INSUFFICIENT = "insufficient"


class RuleStatus(StrEnum):
    MATCHED = "matched"
    SUSPECTED = "suspected"
    NEEDS_MORE_EVIDENCE = "needs_more_evidence"


class AnalysisStatus(StrEnum):
    MATCHED = "matched"
    SUSPECTED = "suspected"
    NEEDS_MORE_EVIDENCE = "needs_more_evidence"
    UNKNOWN = "unknown"


class ErrorCategory(StrEnum):
    MATRIX_DIMENSION = "matrix_dimension_mismatch"
    TENSOR_SHAPE = "tensor_shape_error"
    ARRAY_INDEX = "array_index_out_of_bounds"
    DATA_TYPE = "data_type_mismatch"
    NULL_MISSING = "null_missing_value"
    DIVISION_ZERO = "division_by_zero"
    UNDEFINED_VARIABLE = "undefined_variable"
    MODULE_IMPORT = "module_import_failure"
    DICT_KEY = "dictionary_key_missing"
    PANDAS_COLUMN = "pandas_column_missing"
    BROADCAST = "broadcast_failure"
    DEVICE_MISMATCH = "device_mismatch"
    CUDA_OOM = "cuda_out_of_memory"
    LOSS_INPUT = "loss_input_dimension"
    SQL_GROUPING = "sql_aggregation_grouping"
    DATA_LEAKAGE = "data_leakage_risk"
    OVERFITTING = "overfitting_risk"
    GRADIENT_EXPLOSION = "gradient_explosion_risk"
    TRAIN_TEST_SHAPE = "train_test_shape_mismatch"
    LABEL_CATEGORY = "label_category_mismatch"


class ErrorContext(BaseModel):
    """规则库输入。可直接传现有异常字段，也可附带 metrics/notes 作为额外证据。"""

    model_config = ConfigDict(extra="ignore", frozen=True)

    error_type: str = ""
    error_message: str = ""
    code_snippet: str = ""
    tensor_summary: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, Any] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)

    @field_validator("error_type", "error_message", "code_snippet", mode="before")
    @classmethod
    def _text(cls, value: Any) -> str:
        return "" if value is None else str(value)

    @field_validator("tensor_summary", "metrics", mode="before")
    @classmethod
    def _mapping(cls, value: Any) -> dict[str, Any]:
        if value is None:
            return {}
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
            except (ValueError, RecursionError):
                return {}
            return parsed if isinstance(parsed, dict) else {}
        return dict(value) if isinstance(value, Mapping) else {}

    @field_validator("notes", mode="before")
    @classmethod
    def _notes(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        if isinstance(value, (list, tuple)):
            return [str(item) for item in value]
        return []

    @classmethod
    def from_trace(cls, trace: Any) -> "ErrorContext":
        """从现有 ErrorTrace 对象/字典构造，忽略无关字段；不修改来源。"""
        if isinstance(trace, Mapping):
            get = trace.get
        else:
            get = lambda key, default=None: getattr(trace, key, default)  # noqa: E731
        return cls(
            error_type=get("error_type", ""),
            error_message=get("error_message", ""),
            code_snippet=get("code_snippet", ""),
            tensor_summary=get("tensor_summary", {}),
            metrics=get("metrics", {}),
            notes=get("notes", []),
        )


class RuleDefinition(BaseModel):
    """规则元数据；rule_id 稳定，供向量检索与后续模型调用引用。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_id: str
    error_category: ErrorCategory
    category_label: str
    concept: str
    description: str
    keywords: list[str]
    match_conditions: list[str]
    confidence: ConfidenceLevel
    required_context: list[str]
    suggested_checks: list[str]


class RuleMatch(BaseModel):
    """一次候选匹配；confidence 是等级而不是概率。"""

    model_config = ConfigDict(extra="forbid")

    rule_id: str
    error_category: ErrorCategory
    category_label: str
    concept: str
    description: str
    keywords: list[str]
    match_conditions: list[str]
    confidence: ConfidenceLevel
    status: RuleStatus
    evidence: list[str]
    matched_conditions: list[str]
    required_context: list[str]
    suggested_checks: list[str]


class RuleAnalysis(BaseModel):
    """规则库分析结果。未知错误返回 status=unknown 且 candidates 为空。"""

    model_config = ConfigDict(extra="forbid")

    status: AnalysisStatus
    summary: str
    primary: RuleMatch | None = None
    candidates: list[RuleMatch] = Field(default_factory=list)
    unknown_reason: str | None = None
    suggested_checks: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- 规则定义
def _rule(
    rule_id: str,
    category: ErrorCategory,
    label: str,
    concept: str,
    description: str,
    keywords: list[str],
    conditions: list[str],
    confidence: ConfidenceLevel,
    required: list[str],
    checks: list[str],
) -> RuleDefinition:
    return RuleDefinition(
        rule_id=rule_id,
        error_category=category,
        category_label=label,
        concept=concept,
        description=description,
        keywords=keywords,
        match_conditions=conditions,
        confidence=confidence,
        required_context=required,
        suggested_checks=checks,
    )


RULES: tuple[RuleDefinition, ...] = (
    _rule(
        "DS-MATRIX-001", ErrorCategory.MATRIX_DIMENSION, "矩阵维度不匹配",
        "矩阵乘法与线性层维度对齐",
        "参与矩阵乘法、线性层或内积运算的两个张量内维不一致，常见于忘记转置、特征维与输出维写反。",
        ["矩阵乘法", "矩阵维度不匹配", "维度不匹配", "mat1 and mat2", "not aligned", "matmul", "Linear", "size mismatch", "shape"],
        ["错误类型/消息/代码中出现矩阵乘法、线性层或 mat1/mat2 等矩阵上下文",
         "消息或变量摘要给出两个不兼容的 shape，或明确提示矩阵维度不匹配"],
        ConfidenceLevel.HIGH,
        ["参与矩阵乘法的两个张量 shape 或 ndim", "触发矩阵乘法的代码位置（@、matmul、Linear 等）"],
        ["核对左矩阵列数是否等于右矩阵行数，确认权重矩阵的 (输入维, 输出维) 方向",
         "检查是否忘记转置，或把样本维与特征维写反",
         "对照变量摘要检查输入层、隐藏层、输出层的维度链"],
    ),
    _rule(
        "DS-TENSOR-002", ErrorCategory.TENSOR_SHAPE, "张量形状错误",
        "张量 reshape/view、转置与形状对齐",
        "张量在 view/reshape、转置、拼接或逐元素运算时形状不匹配；不等同于矩阵乘法内维错误。",
        ["张量形状", "tensor shape", "size mismatch", "reshape", "view size", "shape invalid", "形状错误", "尺寸不匹配"],
        ["错误类型/消息/代码出现 Tensor/torch/张量、reshape/view 或 size mismatch 等张量形状上下文",
         "消息给出具体张量形状、目标 shape 或输入元素总数，或变量摘要含张量 shape"],
        ConfidenceLevel.HIGH,
        ["出错张量的当前 shape、目标 shape 与元素总数", "对应 reshape/view/转置/拼接代码"],
        ["核对 reshape/view 的目标形状与元素总数是否一致",
         "检查 batch、通道、时间步等维度的排列顺序",
         "打印参与运算张量的 shape 与 ndim，逐维比较"],
    ),
    _rule(
        "DS-INDEX-003", ErrorCategory.ARRAY_INDEX, "数组下标越界",
        "数组、列表与 DataFrame 下标范围",
        "索引值超出数组/列表当前维度范围，或传入的索引维数多于数组维度。",
        ["IndexError", "下标越界", "索引越界", "out of bounds", "index out of range", "list index out of range", "too many indices"],
        ["错误类型为 IndexError 或消息明确指出下标/索引越界",
         "消息给出索引值或轴大小，或代码存在循环/偏移索引访问"],
        ConfidenceLevel.HIGH,
        ["出错数组/列表的长度与维度", "访问时的索引表达式与循环边界"],
        ["核对索引是否从 0 开始、循环上界是否越界",
         "检查负索引或切片是否超出数组长度",
         "确认数组维度数与索引个数一致"],
    ),
    _rule(
        "DS-DTYPE-004", ErrorCategory.DATA_TYPE, "数据类型不匹配",
        "NumPy/Pandas/PyTorch 类型与显式转换",
        "运算或转换涉及不兼容的 dtype/对象类型，例如字符串与数值直接相加、整型张量输入浮点模型。",
        ["TypeError", "数据类型不匹配", "dtype", "unsupported operand type", "ufunc", "cannot cast", "类型错误", "类型不匹配"],
        ["错误类型为 TypeError/UFuncTypeError 或消息含类型/转换/dtype 上下文",
         "排除 None/NaN 缺失值、CPU/GPU 设备不一致等更具体原因"],
        ConfidenceLevel.MEDIUM,
        ["参与运算的变量类型/dtype", "触发转换或运算的表达式"],
        ["打印或查看变量的 dtype/type，确认数值列没有被字符串污染",
         "检查显式 astype/torch.tensor 是否指定了正确类型",
         "确认模型输入类型（如 LongTensor 与 FloatTensor）与损失函数要求一致"],
    ),
    _rule(
        "DS-NULL-005", ErrorCategory.NULL_MISSING, "空值与缺失值处理异常",
        "NaN、None、缺失值与空数据处理",
        "数据中存在 NaN/None/缺失值或空数据，导致转换、运算或模型输入失败。",
        ["NaN", "NoneType", "缺失值", "空值", "missing values", "NaT", "isnull", "fillna", "contains NaN"],
        ["错误消息出现 NoneType、NaN/NaT、missing/缺失/空值 等明确空值上下文",
         "或错误类型为 AttributeError/TypeError/ValueError 且消息含明确的空对象/缺失值描述"],
        ConfidenceLevel.MEDIUM,
        ["哪一列/变量含空值以及空值数量", "前序 fillna/dropna/imputer 的处理位置"],
        ["统计每列缺失值数量与比例，确认是否在划分/编码前处理",
         "检查空值处理是否只在训练集 fit，避免验证集信息泄露",
         "核对除法、索引、模型输入前的 None/NaN 检查"],
    ),
    _rule(
        "DS-ZERO-006", ErrorCategory.DIVISION_ZERO, "除零错误",
        "除法/取模的分母检查",
        "除法或取模运算的分母为 0，或浮点/整数除法中出现了零分母。",
        ["ZeroDivisionError", "除零", "除以零", "division by zero", "divide by zero", "modulo by zero", "分母为零"],
        ["错误类型为 ZeroDivisionError 或消息明确提示除零/分母为零",
         "可选：提供触发除法的表达式与分母取值"],
        ConfidenceLevel.HIGH,
        ["触发除法的表达式与分母取值", "分母是否来自统计量、类别计数或用户输入"],
        ["确认分母是否可能为 0，并在计算前做显式校验",
         "检查分组计数、长度、标准差等统计量在空数据时的取值",
         "区分整数除法、浮点除法与取模运算"],
    ),
    _rule(
        "DS-NAME-007", ErrorCategory.UNDEFINED_VARIABLE, "未定义变量",
        "变量命名、作用域与赋值顺序",
        "使用了当前作用域中尚未定义或未赋值的变量，常见于拼写错误、导入别名遗漏或函数内赋值顺序错误。",
        ["NameError", "未定义", "is not defined", "UnboundLocalError", "referenced before assignment", "未声明"],
        ["错误类型为 NameError/UnboundLocalError 或消息明确提示名称未定义",
         "消息包含未定义的名称或局部变量在赋值前被引用"],
        ConfidenceLevel.HIGH,
        ["未定义的名称及应定义它的位置", "相关 import、参数或赋值语句"],
        ["核对变量名拼写、大小写与 import 别名",
         "确认变量在使用前已赋值，注意函数内局部变量作用域",
         "检查是否把模块/函数名写成了变量名"],
    ),
    _rule(
        "DS-IMPORT-008", ErrorCategory.MODULE_IMPORT, "模块导入失败",
        "第三方库安装、模块路径与导入名称",
        "Python 找不到模块或无法从模块导入指定名称，常见于未安装依赖、虚拟环境不一致或导出名写错。",
        ["ModuleNotFoundError", "ImportError", "No module named", "cannot import name", "导入失败", "找不到模块", "模块不存在"],
        ["错误类型为 ModuleNotFoundError/ImportError 或消息明确指出找不到模块/导入名",
         "可选：报错模块名、当前解释器与 import 语句"],
        ConfidenceLevel.HIGH,
        ["缺失的模块名或导入名称", "当前 Python 解释器/虚拟环境与安装命令"],
        ["确认当前使用的是项目虚拟环境，并核对依赖是否安装",
         "核对 import 语句中的包名与模块内实际导出名",
         "区分包未安装与包内名称/子模块路径错误"],
    ),
    _rule(
        "DS-KEY-009", ErrorCategory.DICT_KEY, "字典键不存在",
        "字典键存在性与默认值",
        "通过不存在的键访问字典；若上下文明确是 Pandas 列访问，应优先归入 Pandas 列名不存在。",
        ["KeyError", "键不存在", "key not found", "missing key", "字典键"],
        ["错误类型为 KeyError 或消息明确提示键不存在",
         "上下文没有 DataFrame/Pandas 列访问信号，排除 Pandas 列名缺失"],
        ConfidenceLevel.MEDIUM,
        ["出错的字典键名与字典实际键集合", "访问代码中键的来源"],
        ["核对键名拼写与数据类型（字符串/整数键）",
         "确认该键是否可能缺失，必要时使用默认值或显式校验",
         "检查数据加载/清洗后键集合是否发生变化"],
    ),
    _rule(
        "DS-PANDAS-010", ErrorCategory.PANDAS_COLUMN, "Pandas 列名不存在",
        "DataFrame 列名、索引与字段访问",
        "通过列名访问 DataFrame/Series 时找不到列，常见于列名空格、大小写、派生列未生成或 not in index。",
        ["KeyError", "列名不存在", "列不存在", "找不到列", "not in index", "DataFrame", "columns", "列"],
        ["消息/代码/变量摘要出现 DataFrame、columns、列名访问或 not in index 等 Pandas 上下文",
         "错误为 KeyError/AttributeError 或列访问失败，且能排除普通字典键访问"],
        ConfidenceLevel.HIGH,
        ["DataFrame 实际 columns 列表（或变量摘要）", "访问的列名与代码片段"],
        ["核对列名的空格、大小写与中英文标点",
         "确认前序特征工程确实生成了该列，必要时打印 columns",
         "检查是否把列名当作属性访问，或误用了索引/列标签"],
    ),
    _rule(
        "DS-BCAST-011", ErrorCategory.BROADCAST, "数据广播失败",
        "NumPy/PyTorch 广播规则与形状对齐",
        "逐元素运算的两个数组/张量无法按广播规则对齐；与矩阵乘法内维不匹配不同。",
        ["broadcast", "could not be broadcast", "not broadcastable", "广播失败", "无法广播", "形状不兼容"],
        ["错误消息明确出现 broadcast/广播/not broadcastable 等广播语义",
         "或给出两个按广播规则不兼容的 shape，且不是矩阵乘法/线性层错误"],
        ConfidenceLevel.HIGH,
        ["参与逐元素运算的两个 shape", "触发运算的表达式与期望结果 shape"],
        ["从右向左比较两个 shape，确认每一维相等或其中一个为 1",
         "检查是否需要对某一维做 reshape、squeeze 或显式扩展",
         "区分逐元素运算与矩阵乘法，不要混用两套维度规则"],
    ),
    _rule(
        "DS-DEVICE-012", ErrorCategory.DEVICE_MISMATCH, "CPU 与 GPU 设备不一致",
        "PyTorch 张量与模型设备一致性",
        "模型、输入或目标张量位于不同设备（CPU/CUDA），导致运算无法执行。",
        ["device mismatch", "same device", "Expected all tensors", "CPU", "CUDA", "设备不一致", "GPU"],
        ["错误消息明确出现 CPU 与 CUDA/GPU 同时存在、same device 或设备不一致",
         "或变量/代码上下文给出模型与张量分处不同设备"],
        ConfidenceLevel.HIGH,
        ["模型与各输入/目标张量所在 device", "设备迁移代码位置（to/device）"],
        ["确认模型、输入、标签和损失函数都在同一设备",
         "检查 DataLoader 或 collate 是否把张量留在 CPU",
         "在模型初始化后统一迁移设备，并避免在循环里反复创建 CPU 张量"],
    ),
    _rule(
        "DS-CUDA-013", ErrorCategory.CUDA_OOM, "CUDA 显存不足",
        "GPU 显存、批大小与序列长度",
        "GPU 显存不足以容纳当前批大小、序列长度、模型参数或中间激活。",
        ["CUDA out of memory", "OutOfMemoryError", "显存不足", "显存溢出", "GPU memory", "CUDNN_STATUS_ALLOC_FAILED"],
        ["错误消息/错误类型明确出现 CUDA/显存/GPU OOM 或 OutOfMemoryError",
         "可选：批大小、序列长度、模型规模与显存占用"],
        ConfidenceLevel.HIGH,
        ["批大小、序列长度、模型规模", "当前显存占用与可用显存"],
        ["先减小批大小或序列长度，确认是否能稳定运行",
         "检查是否在推理/评估中未释放计算图或缓存",
         "考虑梯度累积、混合精度或分块处理，但不要直接删除必要校验"],
    ),
    _rule(
        "DS-LOSS-014", ErrorCategory.LOSS_INPUT, "损失函数输入维度错误",
        "损失函数输入、目标形状与类别数",
        "损失函数期望的输出/目标形状不匹配，例如 batch_size 不一致、交叉熵目标不是 1D 或类别数不符。",
        ["Expected input batch_size", "target batch_size", "1D target tensor", "multi-target not supported", "Target size", "CrossEntropyLoss", "NLLLoss", "损失函数输入", "损失函数维度", "criterion"],
        ["错误类型/消息/代码出现损失函数（CrossEntropy/NLL/BCE/MSE/criterion）或目标形状上下文",
         "消息给出输出与 target 的 batch_size/形状/类别数不匹配"],
        ConfidenceLevel.HIGH,
        ["模型输出与 target 的 shape 及 dtype", "使用的损失函数与是否已做 softmax/squeeze"],
        ["核对输出 (batch, classes) 与 target (batch,) 的形状和类型",
         "检查是否重复 softmax 或未对输出做维度压缩",
         "确认类别数与 target 的类别编码范围一致"],
    ),
    _rule(
        "DS-SQL-015", ErrorCategory.SQL_GROUPING, "SQL 聚合或分组错误",
        "SQL GROUP BY、聚合函数与 HAVING 语义",
        "SQL 查询中非聚合列未出现在 GROUP BY、聚合函数嵌套或 HAVING/WHERE 使用不当。",
        ["GROUP BY", "GroupingError", "aggregate", "aggregation", "聚合", "分组", "ONLY_FULL_GROUP_BY", "HAVING", "SELECT"],
        ["错误类型/消息出现 SQL、GROUP BY、聚合函数、分组列或 GroupingError 等 SQL 语义",
         "或 SQL 查询代码与聚合/分组报错同时出现"],
        ConfidenceLevel.MEDIUM,
        ["完整 SQL 查询与数据库类型", "SELECT 中非聚合列与 GROUP BY 列清单"],
        ["检查 SELECT 中每个非聚合列是否都出现在 GROUP BY 中",
         "确认过滤条件应放在 WHERE 还是 HAVING，以及聚合函数是否被嵌套",
         "核对分组键的数据类型与 NULL 处理是否符合预期"],
    ),
    _rule(
        "DS-LEAK-016", ErrorCategory.DATA_LEAKAGE, "数据泄露风险",
        "训练/验证划分与预处理顺序、目标泄漏",
        "数据泄露/目标泄漏风险不能仅凭普通报错文本断定；需要预处理顺序、特征列或实验备注等额外证据。",
        ["data leakage", "数据泄露", "数据泄漏", "target leakage", "train_test_split", "StandardScaler", "fit_transform", "全量数据"],
        ["存在额外证据：预处理/编码/填充在全量数据上先于划分，或备注/指标明确记录泄露",
         "仅报错文本提到 leakage 时证据不足，必须返回 needs_more_evidence"],
        ConfidenceLevel.LOW,
        ["预处理/编码/填充与 train_test_split 的先后顺序", "特征列清单与目标列", "实验备注或指标中的复核记录"],
        ["确认标准化、填充、特征选择是否只在训练集上 fit，再 transform 验证/测试集",
         "列出特征列，确认目标列或目标派生列没有进入特征",
         "结合划分代码与实验备注交叉核对，不要仅凭报错文本下结论"],
    ),
    _rule(
        "DS-OVERFIT-017", ErrorCategory.OVERFITTING, "过拟合风险",
        "训练集/验证集指标差距与泛化能力",
        "过拟合风险需要训练集与验证集指标、训练轮次等额外证据；普通报错文本不足以判断。",
        ["overfitting", "过拟合", "train_loss", "val_loss", "train_acc", "val_acc", "泛化", "验证集"],
        ["存在额外证据：训练与验证指标出现持续且明显的差距，或备注明确记录过拟合现象",
         "仅报错文本提到 overfitting 时证据不足，必须返回 needs_more_evidence"],
        ConfidenceLevel.LOW,
        ["训练集与验证集指标（如 train/val 的 loss、accuracy）", "训练轮次、模型复杂度与数据量", "验证集是否参与调参/特征选择"],
        ["对比同一轮次的训练与验证指标，确认差距是否随训练持续扩大",
         "检查验证集是否被用于调参或特征选择，导致评估偏乐观",
         "结合学习曲线、早停与正则化策略判断，不要只凭单个指标下结论"],
    ),
    _rule(
        "DS-GRAD-018", ErrorCategory.GRADIENT_EXPLOSION, "梯度爆炸风险",
        "梯度范数、损失非有限与学习率",
        "梯度爆炸风险需要梯度范数、损失历史或明确实验备注等额外证据；普通报错文本不足以确认。",
        ["gradient explosion", "梯度爆炸", "grad_norm", "gradient norm", "梯度范数", "nan loss", "loss nan", "exploding gradient"],
        ["存在额外证据：梯度范数超阈值/非有限、损失变为 NaN/Inf 且带梯度上下文，或备注明确记录梯度爆炸",
         "仅报错文本提到梯度爆炸/grad_norm 时证据不足，必须返回 needs_more_evidence"],
        ConfidenceLevel.LOW,
        ["梯度范数（grad_norm/gradient_norm）与损失历史", "学习率、批大小与是否使用梯度裁剪", "模型结构与初始化方式"],
        ["记录若干步的梯度范数与损失，确认是否存在持续上升或非有限值",
         "检查学习率、批大小与输入尺度，必要时加入梯度裁剪/归一化",
         "若损失为 NaN，先定位首次出现非有限值的步骤，不要直接归因于单一原因"],
    ),
    _rule(
        "DS-SPLIT-019", ErrorCategory.TRAIN_TEST_SHAPE, "训练集与测试集形状不一致",
        "训练/测试划分、特征维与样本数一致性",
        "训练集与测试集的特征维不一致，或 X/y 的样本数不一致；与单个张量 reshape 错误不同。",
        ["训练集", "测试集", "X_train", "X_test", "inconsistent numbers of samples", "train_test_split", "样本数不一致", "特征维不一致"],
        ["消息/代码/变量摘要出现训练集、测试集或 X_train/X_test 与形状/样本数不一致",
         "或变量摘要中 X_train/X_test 特征维不同、X 与 y 样本数不匹配"],
        ConfidenceLevel.HIGH,
        ["X_train/X_test/y_train/y_test 的 shape", "train_test_split 与后续特征处理代码"],
        ["核对训练集与测试集的特征维（除样本维外的维度）是否一致",
         "核对 X 与 y 的样本数，以及划分后是否对其中一边单独做了额外处理",
         "确认特征工程/编码在划分后对两边使用同一套列与顺序"],
    ),
    _rule(
        "DS-LABEL-020", ErrorCategory.LABEL_CATEGORY, "标签编码与类别数量不匹配",
        "标签编码、类别集合与模型输出类别数",
        "标签编码器遇到未见类别、类别数不一致、y 形状或类别范围与模型输出不匹配。",
        ["标签编码", "类别数量", "类别数", "LabelEncoder", "OneHotEncoder", "unseen labels", "unknown categories", "n_classes", "num_classes", "class"],
        ["错误消息/代码/指标出现标签编码、类别数、unseen labels 或 n_classes 等标签语义",
         "或训练/测试/预测阶段的类别数与标签编码范围不一致"],
        ConfidenceLevel.HIGH,
        ["类别集合、编码器 fit 范围与模型输出类别数", "y 的形状/编码方式（整数标签或 one-hot）"],
        ["确认编码器只在训练集 fit，并显式处理验证/测试中的未知类别",
         "核对模型输出维度与类别数、标签范围是否一致",
         "检查 y 是整数标签还是 one-hot，与损失函数要求匹配"],
    ),
)

RULE_REGISTRY: dict[str, RuleDefinition] = {rule.rule_id: rule for rule in RULES}
_RULE_ORDER: dict[str, int] = {rule.rule_id: index for index, rule in enumerate(RULES)}


def list_rules() -> tuple[RuleDefinition, ...]:
    """按稳定顺序返回全部规则定义。"""
    return RULES


def get_rule(rule_id: str) -> RuleDefinition | None:
    """按稳定 rule_id 获取规则定义；不存在返回 None。"""
    return RULE_REGISTRY.get(rule_id)


# --------------------------------------------------------------------------- 解析辅助
@dataclass(frozen=True)
class _Tensor:
    name: str
    raw: str
    shape: tuple[int, ...] | None = None
    dtype: str | None = None
    columns: tuple[str, ...] = ()
    length: int | None = None


@dataclass(frozen=True)
class _Outcome:
    status: RuleStatus
    confidence: ConfidenceLevel
    matched_conditions: list[str]
    evidence: list[str]
    required_context: list[str] | None = None


@dataclass
class _Normalized:
    context: ErrorContext
    raw_error_type: str
    error_type: str
    message: str
    message_lower: str
    code: str
    code_lower: str
    notes: list[str]
    notes_lower: str
    tensors: list[_Tensor]
    tensor_text: str
    metrics: dict[str, Any]
    flat_metrics: list[tuple[str, Any]]
    message_pairs: list[tuple[tuple[int, ...], tuple[int, ...]]]
    message_shapes: list[tuple[int, ...]]
    has_error: bool


_KNOWN_ERROR_TYPES = {
    "nameerror", "unboundlocalerror", "importerror", "modulenotfounderror", "indexerror",
    "keyerror", "zerodivisionerror", "typeerror", "valueerror", "runtimeerror",
    "attributeerror", "operationalerror", "programmingerror", "databaseerror",
    "outofmemoryerror", "ufunctyperror", "_ufuncnolooperror", "groupingerror",
}


def _clip(text: Any, limit: int = 96) -> str:
    value = " ".join(str(text).split())
    return value if len(value) <= limit else value[: limit - 1] + "…"


def _shape_from_text(text: Any) -> tuple[int, ...] | None:
    if text is None:
        return None
    numbers = [int(item) for item in re.findall(r"-?\d+", str(text))]
    return tuple(numbers) if numbers else None


def _shape_desc(shape: tuple[int, ...] | None) -> str:
    return "?" if shape is None else "[" + ", ".join(str(item) for item in shape) + "]"


def _parse_tensor(name: str, value: Any) -> _Tensor:
    shape: tuple[int, ...] | None = None
    dtype: str | None = None
    columns: tuple[str, ...] = ()
    length: int | None = None
    if isinstance(value, Mapping):
        shape = _shape_from_text(value.get("shape"))
        raw_dtype = value.get("dtype")
        if raw_dtype is not None:
            dtype = str(raw_dtype).strip().lower() or None
        raw_columns = value.get("columns")
        if isinstance(raw_columns, (list, tuple)):
            columns = tuple(str(item) for item in raw_columns[:30])
        length = value.get("len") if isinstance(value.get("len"), int) else None
        raw = json.dumps(value, ensure_ascii=False)
    else:
        raw = "" if value is None else str(value)
        shape_match = re.search(r"shape\s*=\s*[\[\(]([0-9][0-9,\s]*)[\]\)]", raw, re.I)
        if shape_match is None:
            shape_match = re.search(r"(?:ndarray|Tensor)\(\s*([0-9][0-9,\s]*)\s*\)", raw, re.I)
        if shape_match is None:
            shape_match = re.search(r"shape\s*[\[\(]([0-9][0-9,\s]*)[\]\)]", raw, re.I)
        if shape_match is not None:
            shape = _shape_from_text(shape_match.group(1))
        dtype_match = re.search(r"dtype\s*=\s*([A-Za-z0-9_.]+)", raw, re.I)
        if dtype_match is None:
            dtype_match = re.search(r"·\s*([A-Za-z0-9_.]+)", raw)
        if dtype_match is None:
            dtype_match = re.search(
                r"\b(float16|float32|float64|float|double|int8|int16|int32|int64|uint8|uint16|uint32|uint64|bool|bfloat16)\b",
                raw, re.I,
            )
        if dtype_match is not None:
            dtype = dtype_match.group(1).lower()
        column_match = re.search(r"columns\s*=\s*\[(.*?)\]", raw, re.I | re.S)
        if column_match is not None:
            columns = tuple(re.findall(r"['\"]([^'\"]+)['\"]", column_match.group(1))[:30])
        length_match = re.search(r"len\s*=\s*(\d+)", raw, re.I)
        if length_match is not None:
            length = int(length_match.group(1))
        if length is not None and shape is None and raw.lower().startswith("series"):
            shape = (length,)
    return _Tensor(name=name, raw=_clip(raw, 200), shape=shape, dtype=dtype, columns=columns, length=length)


def _extract_shape_pairs(text: str) -> list[tuple[tuple[int, ...], tuple[int, ...]]]:
    pairs: list[tuple[tuple[int, ...], tuple[int, ...]]] = []

    def add(a: str, b: str) -> None:
        first, second = _shape_from_text(a), _shape_from_text(b)
        if first and second and (first, second) not in pairs:
            pairs.append((first, second))

    for match in re.finditer(
        r"shapes?\s*[\(\[]\s*([0-9][0-9,\s]*)\s*[\)\]]\s*(?:and|与|vs|×|x)\s*[\(\[]\s*([0-9][0-9,\s]*)\s*[\)\]]",
        text, re.I | re.S,
    ):
        add(match.group(1), match.group(2))
    for match in re.finditer(
        r"\((\d+)\s*[x×]\s*(\d+)\)\s*(?:and|与|×|x)\s*\((\d+)\s*[x×]\s*(\d+)\)", text, re.I,
    ):
        pairs.append(((int(match.group(1)), int(match.group(2))),
                      (int(match.group(3)), int(match.group(4)))))
    for match in re.finditer(
        r"m1:\s*\[(\d+)\s*[x×]\s*(\d+)\]\s*,?\s*m2:\s*\[(\d+)\s*[x×]\s*(\d+)\]", text, re.I,
    ):
        pairs.append(((int(match.group(1)), int(match.group(2))),
                      (int(match.group(3)), int(match.group(4)))))
    for match in re.finditer(
        r"mat1 and mat2 shapes cannot be multiplied\s*\((\d+)\s*[x×]\s*(\d+)\s+and\s+(\d+)\s*[x×]\s*(\d+)\)",
        text, re.I,
    ):
        pairs.append(((int(match.group(1)), int(match.group(2))),
                      (int(match.group(3)), int(match.group(4)))))
    for match in re.finditer(
        r"shapes?\s*[\(\[]\s*([0-9][0-9,\s]*)\s*[\)\]]\s*[\(\[]\s*([0-9][0-9,\s]*)\s*[\)\]]",
        text, re.I | re.S,
    ):
        add(match.group(1), match.group(2))
    for match in re.finditer(
        r"[\(\[]\s*([0-9][0-9,\s]*)\s*[\)\]]\s*(?:and|与|vs|×|x)\s*[\(\[]\s*([0-9][0-9,\s]*)\s*[\)\]]",
        text, re.I | re.S,
    ):
        add(match.group(1), match.group(2))
    # 去重并保持顺序
    unique: list[tuple[tuple[int, ...], tuple[int, ...]]] = []
    for pair in pairs:
        if pair not in unique:
            unique.append(pair)
    return unique


def _extract_shapes(text: str) -> list[tuple[int, ...]]:
    shapes: list[tuple[int, ...]] = []
    for match in re.finditer(
        r"(?:shape\s*[=:：]?\s*|into shape\s*|shape\s*['\"]?)[\[\(]\s*([0-9][0-9,\s]*)\s*[\]\)]",
        text, re.I,
    ):
        shape = _shape_from_text(match.group(1))
        if shape and shape not in shapes:
            shapes.append(shape)
    for match in re.finditer(r"tensor a \((\d+)\) must match the size of tensor b \((\d+)\)", text, re.I):
        if (int(match.group(1)),) not in shapes:
            shapes.append((int(match.group(1)),))
        if (int(match.group(2)),) not in shapes:
            shapes.append((int(match.group(2)),))
    return shapes


def _flatten_metrics(metrics: Mapping[str, Any], prefix: str = "", depth: int = 0) -> list[tuple[str, Any]]:
    rows: list[tuple[str, Any]] = []
    for key, value in metrics.items():
        name = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, Mapping) and depth < 3:
            rows.extend(_flatten_metrics(value, name, depth + 1))
        else:
            rows.append((name, value))
    return rows


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        raw = value.strip().lower()
        if raw in {"nan", "+nan", "-nan"}:
            return math.nan
        if raw in {"inf", "+inf", "infinity", "+infinity"}:
            return math.inf
        if raw in {"-inf", "-infinity"}:
            return -math.inf
        try:
            return float(raw)
        except ValueError:
            return None
    return None


def _last_number(value: Any) -> float | None:
    if isinstance(value, (list, tuple)):
        for item in reversed(value):
            number = _number(item)
            if number is not None:
                return number
        return None
    return _number(value)


def _first_match(text: str, *patterns: str) -> re.Match[str] | None:
    for pattern in patterns:
        match = re.search(pattern, text, re.I | re.S)
        if match:
            return match
    return None


def _type_is(norm: _Normalized, *names: str) -> bool:
    return norm.error_type in names


def _type_contains(norm: _Normalized, *parts: str) -> bool:
    return any(part in norm.error_type for part in parts)


def _tensor_by_name(norm: _Normalized, *names: str) -> _Tensor | None:
    wanted = {name.lower() for name in names}
    for tensor in norm.tensors:
        if tensor.name.lower() in wanted:
            return tensor
    return None


def _all_tensor_shapes(norm: _Normalized) -> list[tuple[str, tuple[int, ...]]]:
    return [(tensor.name, tensor.shape) for tensor in norm.tensors if tensor.shape]


def _matrix_mismatch(first: tuple[int, ...], second: tuple[int, ...]) -> bool:
    if not first or not second:
        return False
    # 右侧向量按列向量参与乘法，无论左侧是向量、矩阵还是批量矩阵。
    right_inner = second[0] if len(second) == 1 else second[-2]
    return first[-1] != right_inner


def _broadcastable(first: tuple[int, ...], second: tuple[int, ...]) -> bool:
    a, b = list(reversed(first)), list(reversed(second))
    size = max(len(a), len(b))
    a += [1] * (size - len(a))
    b += [1] * (size - len(b))
    return all(x == y or x == 1 or y == 1 for x, y in zip(a, b))


def _has_broadcast_message(norm: _Normalized) -> bool:
    return bool(re.search(
        r"could not be broadcast|can(?:not|'t) be broadcast|not broadcastable|broadcast(?:ing)? (?:failed|error|mismatch)|"
        r"could not broadcast input array|broadcast input array|无法广播|广播失败|广播.{0,8}(?:形状|错误|失败)",
        norm.message, re.I,
    ))


def _has_matrix_context(norm: _Normalized) -> bool:
    return _first_match(
        norm.message,
        r"mat1\s+and\s+mat2", r"matrices? are not aligned", r"matrix multiplication", r"matmul",
        r"linear layer", r"in_features", r"out_features", r"矩阵乘法", r"矩阵维度", r"矩阵形状",
        r"线性层.{0,12}(?:维度|形状|输入)", r"全连接.{0,12}(?:维度|形状)",
        r"内积维度", r"点积维度", r"shapes?.{0,80}not aligned", r"m1:\s*\[", r"mat1\b",
    ) is not None


def _has_device_message(norm: _Normalized) -> bool:
    return _first_match(
        norm.message,
        r"expected all tensors to be on the same device", r"found both cpu and cuda",
        r"device\s*(?:mismatch|不一致)", r"same device", r"input type .*weight type .*should be the same",
        r"cpu.{0,30}cuda", r"cuda.{0,30}cpu", r"cpu.{0,20}gpu", r"gpu.{0,20}cpu",
        r"设备不一致", r"cpu.{0,20}显存", r"模型.{0,20}gpu.{0,20}数据.{0,20}cpu",
    ) is not None


def _has_dtype_priority_message(norm: _Normalized) -> bool:
    """明确的 dtype/类型转换错误应优先于仅出现 mat1/mat2 字样的维度提示。"""
    return _first_match(
        norm.message,
        r"same dtype", r"must have the same dtype", r"same\s+(?:scalar\s+)?type",
        r"must have the same\s+(?:scalar\s+)?type",
        r"expected scalar type",
        r"unsupported operand type", r"did not contain a loop with signature",
        r"cannot cast", r"can'?t convert", r"cannot convert", r"could not convert",
        r"\bdtype\b", r"data type", r"类型不匹配", r"数据类型", r"类型错误",
        r"longtensor|floattensor|doubletensor",
    ) is not None


def _has_tensor_operation_message(norm: _Normalized) -> bool:
    """明确的张量逐元素/形状操作错误；避免代码中的 @ 把它误判为矩阵维度问题。"""
    return _first_match(
        norm.message,
        r"the size of tensor a", r"size of tensor b", r"expanded size of the tensor",
        r"view size is not compatible", r"doesn't match the broadcast shape",
        r"y should be a 1d array", r"expected 2d array", r"cannot reshape",
        r"could not reshape", r"invalid for input of size",
    ) is not None


def _matrix_dimension_statement(norm: _Normalized) -> bool:
    """消息本身是否在陈述矩阵维度冲突；仅出现 mat1/mat2 或 '矩阵乘法' 不算。"""
    return _first_match(
        norm.message,
        r"mat1\s+and\s+mat2\s+shapes?\s+(?:cannot|can't|do not|don't|not)\s+(?:be\s+multiplied|match)",
        r"mat1\s+and\s+mat2\s+shapes?\s+mismatch",
        r"mat1\s+and\s+mat2\s+(?:cannot|can't)\s+be\s+multiplied",
        r"mismatch\s+in\s+its\s+core\s+dimension", r"core\s+dimension", r"gufunc\s+signature",
        r"matrices?\s+are\s+not\s+aligned",
        r"shapes?.{0,80}not\s+aligned",
        r"矩阵乘法.{0,12}(?:维度|形状|列数|行数|不匹配)",
        r"矩阵(?:维度|形状).{0,8}(?:不匹配|错误|不一致)",
        r"线性层.{0,12}(?:维度|形状|不匹配|不一致)",
        r"全连接.{0,12}(?:维度|形状|不匹配|不一致)",
        r"内积维度", r"点积维度",
    ) is not None


@dataclass(frozen=True)
class _MatrixOperation:
    left_raw: str
    right_raw: str
    left_shape: tuple[int, ...]
    right_shape: tuple[int, ...]


def _matrix_source(code: str) -> str:
    """SDK 带行号的快照只分析 >> 标记行。普通片段保留原文交给解析器。"""
    marked = re.search(r"^[ \t]*>>[ \t]*(?:\d+:[ \t]*)?(.*)$", code, re.M)
    if marked:
        return marked[1].strip()
    # 旧版快照没有 >>，仅通过行号和行末注释标注。
    legacy = re.search(r"^[ \t]*\d+:[ \t]*(.*#[ \t]*(?:<--[ \t]*)?Error[ \t]*)$", code, re.M | re.I)
    if legacy:
        return legacy[1].strip()
    # M1 单行快照只有行号。未标记的多行片段不猜测报错行。
    source = code.strip()
    numbered = re.fullmatch(r"\d+:[ \t]*(.+)", source)
    return numbered[1] if numbered else source


def _axis(node: ast.expr, rank: int) -> int | None:
    """只认可静态整数轴，支持负号，绝不求值用户表达式。"""
    negative = isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub)
    if negative:
        node = node.operand
    if not isinstance(node, ast.Constant) or type(node.value) is not int:
        return None
    index = -node.value if negative else node.value
    return index % rank if -rank <= index < rank else None


def _operand_shape(node: ast.expr, tensors: dict[str, _Tensor]) -> tuple[int, ...] | None:
    method = ""
    args = []
    if isinstance(node, ast.Attribute) and node.attr == "T":
        method, node = "T", node.value
    elif isinstance(node, ast.Call):
        if node.keywords or not isinstance(node.func, ast.Attribute):
            return None
        method, args, node = node.func.attr, node.args, node.func.value

    # 按 Python 标识符精确匹配。self.W 和局部变量 W 未必是同一个对象。
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    tensor = tensors.get(".".join([node.id, *reversed(parts)]))
    if not tensor or not tensor.shape:
        return None
    shape = tensor.shape
    rank = len(shape)
    if not method:
        return shape
    if method == "T" or (method == "t" and not args and rank <= 2):
        return shape[::-1]
    if method != "transpose":
        return None

    # NumPy 指定所有轴的新顺序；PyTorch 只交换两个轴。
    if tensor.raw.startswith("ndarray"):
        if not args:
            return shape[::-1]
        if len(args) == 1 and isinstance(args[0], (ast.Tuple, ast.List)):
            args = args[0].elts
        axes = [_axis(arg, rank) for arg in args]
        if len(axes) == rank and set(axes) == set(range(rank)):
            return tuple(shape[i] for i in axes)
    elif tensor.raw.startswith(("Tensor", "torch.Tensor")) and len(args) == 2:
        i, j = (_axis(arg, rank) for arg in args)
        if i is not None and j is not None:
            dims = list(shape)
            dims[i], dims[j] = dims[j], dims[i]
            return tuple(dims)
    return None


def _matrix_expression(norm: _Normalized) -> tuple[bool, _MatrixOperation | None]:
    """静态查找实际乘法。缺失操作数或有多处候选时不猜测参与运算的变量。"""
    source = _matrix_source(norm.code)
    if not source or len(source) > 16384:
        return False, None
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, OverflowError):
        return False, None

    pair = None
    linear = False
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.MatMult):
            operands = (node.left, node.right)
        elif isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute)):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else func.attr
            if name in ("Linear", "Dense"):
                linear = True
            if name not in ("matmul", "dot", "mm", "bmm"):
                continue
            if len(node.args) == 2:
                operands = tuple(node.args)
            elif len(node.args) == 1 and isinstance(func, ast.Attribute):
                operands = (func.value, node.args[0])
            else:
                return True, None
        else:
            continue
        if pair is not None:
            return True, None
        pair = operands

    if pair is None:
        return linear, None
    tensors = {t.name: t for t in norm.tensors}
    left, right = (_operand_shape(expr, tensors) for expr in pair)
    if not left or not right:
        return True, None
    return True, _MatrixOperation(
        ast.get_source_segment(source, pair[0]), ast.get_source_segment(source, pair[1]), left, right,
    )


def _has_null_signal(norm: _Normalized) -> bool:
    return _first_match(
        norm.message,
        r"nonetype", r"null\s*value", r"missing\s+values?", r"has\s+missing", r"contains?\s+nan",
        r"contains?\s+(?:inf|infinity)|infinity or a value too large|non-?finite",
        r"nan\s*(?:detected|found|values?|to integer)", r"cannot convert float nan", r"\bnat\b",
        r"isnull", r"空值", r"缺失值", r"数据缺失", r"存在缺失", r"包含.{0,6}nan", r"nan.{0,6}值",
        r"(?<!\d)0\s+sample", r"empty\s+(?:data|dataset)", r"空数据", r"样本为空",
    ) is not None


def _has_pandas_signal(norm: _Normalized) -> bool:
    if re.search(
        r"pandas|dataframe|series|not in index|列名|列不存在|找不到列|df\s*\[|\.loc\b|\.iloc\b|"
        r"column.{0,16}(?:not found|missing|does not exist|不存在)|columns?.{0,16}(?:not found|missing|does not exist|不存在)",
        norm.message, re.I,
    ):
        return True
    if re.search(r"dataframe|\.columns\b|df\s*\[|\.loc\b|\.iloc\b|columns\s*=", norm.code, re.I):
        return True
    return any(t.columns or "dataframe" in t.raw.lower() or "series" in t.raw.lower() for t in norm.tensors)


def _has_grad_hint(norm: _Normalized) -> bool:
    return bool(re.search(
        r"gradient explosion|exploding gradient|gradient norm|grad_norm|gradient_norm|nan loss|"
        r"loss\s*(?:is|=|:|：)?\s*(?:nan|inf)|inf\s+loss|梯度爆炸|梯度范数|梯度.{0,8}(?:nan|inf|爆炸)|"
        r"损失.{0,8}(?:nan|inf|爆炸)",
        norm.message, re.I,
    ))


def _has_explicit_gradient_hint(norm: _Normalized) -> bool:
    """明确出现梯度爆炸/梯度范数等梯度语义；普通 loss NaN 文本不算。"""
    return bool(re.search(
        r"gradient explosion|exploding gradient|gradient norm|grad_norm|gradient_norm|"
        r"梯度爆炸|梯度范数|梯度.{0,8}(?:nan|inf|爆炸)",
        norm.message, re.I,
    ))


def _has_overfit_hint(norm: _Normalized) -> bool:
    return bool(re.search(
        r"overfit(?:ting)?|过拟合|泛化(?:能力)?(?:差|不足|下降)|验证集(?:表现|效果|准确率|损失).{0,8}(?:差|变差|下降|升高)|"
        r"validation\s+(?:loss|error).{0,20}(?:high|rising|increase)|val_loss.{0,20}(?:high|rising|increase)",
        norm.message, re.I,
    ))


def _has_leak_hint(norm: _Normalized) -> bool:
    return bool(re.search(
        r"data\s+leakage|target\s+leakage|\bleakage\b|数据泄露|数据泄漏|目标泄漏|目标泄露",
        norm.message, re.I,
    ))


def _normalize(context: ErrorContext) -> _Normalized:
    raw_error_type = context.error_type.strip()
    error_type = raw_error_type.lower().rsplit(".", 1)[-1]
    message = context.error_message.strip()
    if not error_type and message:
        detected = re.match(r"^\s*([A-Za-z_][\w.]*)\s*:", message)
        if detected:
            candidate = detected.group(1).lower().rsplit(".", 1)[-1]
            if candidate in _KNOWN_ERROR_TYPES:
                error_type = candidate
    code = context.code_snippet
    notes = context.notes
    tensors = [_parse_tensor(str(name), value) for name, value in context.tensor_summary.items()]
    tensor_text = "\n".join(t.raw for t in tensors)
    flat_metrics = _flatten_metrics(context.metrics)
    return _Normalized(
        context=context,
        raw_error_type=raw_error_type,
        error_type=error_type,
        message=message,
        message_lower=message.lower(),
        code=code,
        code_lower=code.lower(),
        notes=notes,
        notes_lower="\n".join(notes).lower(),
        tensors=tensors,
        tensor_text=tensor_text,
        metrics=context.metrics,
        flat_metrics=flat_metrics,
        message_pairs=_extract_shape_pairs(message),
        message_shapes=_extract_shapes(message),
        has_error=bool(raw_error_type or message),
    )


# --------------------------------------------------------------------------- 硬错误规则
def _match_matrix(norm: _Normalized) -> _Outcome | None:
    # 明确 dtype / 设备错误优先；仅出现 mat1/mat2 字样不能证明维度冲突。
    if _has_device_message(norm) or _has_dtype_priority_message(norm):
        return None
    dim_statement = _matrix_dimension_statement(norm)
    if _has_tensor_operation_message(norm) and not dim_statement:
        return None
    broadcast_only = _has_broadcast_message(norm) and not re.search(
        r"mat1|mat2|matmul|matrix|矩阵|线性层|not aligned", norm.message, re.I
    )
    if broadcast_only:
        return None
    pairs = list(norm.message_pairs)
    matrix_code, op = _matrix_expression(norm)
    matrix_ctx = _has_matrix_context(norm) or matrix_code
    message_mismatch = next((p for p in pairs if _matrix_mismatch(*p)), None)

    # 仅按代码中的实际矩阵运算（含操作数、方向、转置）判断维度冲突；
    # 摘要中变量顺序、未参与运算的多余变量不应导致误报。
    if op and _matrix_mismatch(op.left_shape, op.right_shape):
        evidence = [
            f"代码表达式 {_clip(op.left_raw, 60)} @ {_clip(op.right_raw, 60)} 的实际 shape "
            f"{_shape_desc(op.left_shape)} 与 {_shape_desc(op.right_shape)} 内维不一致",
        ]
        if dim_statement:
            evidence.append(f"错误消息命中矩阵维度冲突：{_clip(norm.message, 100)}")
        if message_mismatch:
            evidence.append(
                f"消息中的 shape：{_shape_desc(message_mismatch[0])} 与 {_shape_desc(message_mismatch[1])} 内维不一致"
            )
        conditions = ["代码中的实际矩阵乘法操作数 shape 内维不一致"]
        if dim_statement or message_mismatch:
            conditions.append("错误消息给出矩阵维度冲突")
        confidence = ConfidenceLevel.HIGH if (
            dim_statement or message_mismatch or _has_matrix_context(norm)
        ) else ConfidenceLevel.MEDIUM
        return _Outcome(RuleStatus.MATCHED, confidence, conditions, evidence)
    if op:
        # 所有可解析的实际运算均满足内维要求：合法的 X @ W / X @ W.T 不应误报。
        if dim_statement or message_mismatch:
            evidence = [
                "代码中的实际矩阵运算 shape 内维相容："
                f"{op.left_raw}@{op.right_raw} {_shape_desc(op.left_shape)}/{_shape_desc(op.right_shape)}",
                f"但错误消息声称维度冲突：{_clip(norm.message, 100)}",
            ]
            return _Outcome(
                RuleStatus.NEEDS_MORE_EVIDENCE, ConfidenceLevel.INSUFFICIENT,
                ["代码实际运算与报错消息的维度信息矛盾", "需要确认报错对应的具体运算行与操作数"],
                evidence,
            )
        return None

    # 无法从代码/摘要确定实际操作对象时，只接受消息里明确的维度冲突证据。
    if dim_statement:
        evidence = [f"错误消息命中矩阵维度冲突：{_clip(norm.message, 100)}"]
        if message_mismatch:
            evidence.append(
                f"消息中的 shape：{_shape_desc(message_mismatch[0])} 与 {_shape_desc(message_mismatch[1])} 内维不一致"
            )
        if matrix_code:
            evidence.append("代码出现矩阵乘法/线性层调用，但无法解析出完整的操作数 shape")
        return _Outcome(
            RuleStatus.MATCHED, ConfidenceLevel.HIGH,
            ["错误消息/代码出现矩阵乘法或线性层维度上下文", "错误消息明确给出矩阵维度冲突"],
            evidence,
        )
    if message_mismatch and matrix_ctx:
        evidence = [
            f"消息给出内维不一致的 shape：{_shape_desc(message_mismatch[0])} 与 {_shape_desc(message_mismatch[1])}",
        ]
        if _has_matrix_context(norm):
            evidence.append(f"错误消息含矩阵/线性层上下文：{_clip(norm.message, 80)}")
        elif matrix_code:
            evidence.append("代码出现矩阵乘法调用")
        return _Outcome(
            RuleStatus.MATCHED,
            ConfidenceLevel.HIGH if _has_matrix_context(norm) else ConfidenceLevel.MEDIUM,
            ["消息给出不兼容 shape", "错误/代码具有矩阵或线性层上下文"], evidence,
        )
    vague = _first_match(norm.message, r"维度不匹配", r"形状不匹配", r"shape\s*mismatch", r"dimension\s*mismatch")
    if vague is not None and (matrix_code or re.search(r"矩阵|线性层|matrix|linear", norm.message, re.I)):
        return _Outcome(
            RuleStatus.NEEDS_MORE_EVIDENCE, ConfidenceLevel.INSUFFICIENT,
            ["错误信息提到维度/形状不匹配", "尚未提供两个参与矩阵运算的 shape"],
            [f"错误消息命中泛化维度描述：{_clip(vague.group(0), 60)}"],
        )
    return None


def _match_broadcast(norm: _Normalized) -> _Outcome | None:
    explicit = _first_match(
        norm.message,
        r"could not be broadcast", r"cannot be broadcast", r"can't be broadcast", r"not broadcastable",
        r"broadcast(?:ing)? (?:failed|error|mismatch)", r"could not broadcast input array",
        r"broadcast input array", r"无法广播", r"广播失败", r"广播.{0,8}(?:形状|错误|失败)",
    )
    if explicit is None:
        return None
    evidence = [f"错误消息命中广播语境：{_clip(explicit.group(0), 80)}"]
    pair = None
    for candidate in norm.message_pairs:
        if not _broadcastable(*candidate):
            pair = candidate
            break
    if pair:
        evidence.append(f"两个 shape 无法广播：{_shape_desc(pair[0])} 与 {_shape_desc(pair[1])}")
    else:
        shapes = [s for _, s in _all_tensor_shapes(norm)]
        if len(shapes) >= 2:
            evidence.append("变量摘要中的 shape：" + "、".join(_shape_desc(s) for s in shapes[:2]))
    return _Outcome(
        RuleStatus.MATCHED, ConfidenceLevel.HIGH,
        ["错误消息明确出现广播/广播失败语义", "可选：给出两个按广播规则不兼容的 shape"],
        evidence,
    )


def _match_tensor(norm: _Normalized) -> _Outcome | None:
    if _has_broadcast_message(norm) or _has_matrix_context(norm):
        return None
    direct = _first_match(
        norm.message,
        r"size mismatch", r"shape\s*['\"][^\n]*['\"]\s*is invalid", r"invalid for input of size",
        r"view size is not compatible", r"cannot reshape", r"could not reshape", r"shape\s*mismatch",
        r"dimension\s*mismatch", r"expected.{0,30}(?:size|shape)", r"tensor a \(\d+\).{0,80}tensor b",
        r"expanded size of the tensor", r"doesn't match the broadcast shape", r"y should be a 1d array",
        r"expected 2d array, got 1d array", r"expected .{0,20}array.{0,20}got",
        r"张量.{0,8}(?:形状|尺寸|维度)", r"形状.{0,6}(?:不匹配|错误|不一致)", r"尺寸.{0,6}(?:不匹配|错误|不一致)",
        r"维度.{0,6}(?:不匹配|不一致)",
    )
    if direct is None:
        return None
    tensor_context = bool(re.search(r"tensor|torch|张量|reshape|view|ndarray", norm.message + " " + norm.code + " " + norm.tensor_text, re.I))
    evidence = [f"错误消息命中张量形状语境：{_clip(direct.group(0), 90)}"]
    pairs = list(norm.message_pairs)
    shapes = norm.message_shapes or [s for _, s in _all_tensor_shapes(norm)]
    strong_direct = bool(re.search(
        r"size mismatch|invalid for input|reshape|view size|tensor a|shape\s*['\"][^\n]*['\"]|"
        r"expanded size of the tensor|doesn't match the broadcast shape|y should be a 1d array|expected 2d array",
        norm.message, re.I,
    ))
    if pairs:
        evidence.append("相关 shape：" + "；".join(f"{_shape_desc(a)} / {_shape_desc(b)}" for a, b in pairs[:2]))
    elif shapes:
        evidence.append("相关 shape：" + "、".join(_shape_desc(s) for s in shapes[:3]))
    if not pairs and not shapes and not tensor_context and not strong_direct:
        return _Outcome(
            RuleStatus.NEEDS_MORE_EVIDENCE, ConfidenceLevel.INSUFFICIENT,
            ["错误信息只给出泛化的形状/维度不匹配", "尚无具体 shape、张量类型或变换操作"],
            evidence,
        )
    confidence = ConfidenceLevel.HIGH if (pairs or shapes or strong_direct) else ConfidenceLevel.MEDIUM
    return _Outcome(
        RuleStatus.MATCHED, confidence,
        ["错误信息/代码/变量摘要出现张量形状或 reshape/view 上下文", "给出具体形状、元素总数或张量类型"],
        evidence,
    )


def _match_index(norm: _Normalized) -> _Outcome | None:
    direct = _first_match(
        norm.message,
        r"index .* out of bounds", r"index .* out of range", r"list index out of range", r"too many indices",
        r"axis.{0,10}out of (?:bounds|range)", r"下标越界", r"索引越界", r"索引.{0,6}超出", r"数组下标",
    )
    if direct is None and not _type_is(norm, "indexerror"):
        return None
    evidence = []
    if _type_is(norm, "indexerror"):
        evidence.append("error_type=IndexError")
    if direct:
        evidence.append(f"错误消息命中索引越界：{_clip(direct.group(0), 90)}")
    if not evidence:
        evidence.append("error_type=IndexError")
    confidence = ConfidenceLevel.HIGH if (direct or _type_is(norm, "indexerror")) else ConfidenceLevel.MEDIUM
    return _Outcome(
        RuleStatus.MATCHED, confidence,
        ["错误类型/消息明确指向数组下标越界", "可选：索引值与数组长度"],
        evidence,
    )


def _match_dtype(norm: _Normalized) -> _Outcome | None:
    if _has_device_message(norm) or _has_null_signal(norm):
        return None
    direct = _first_match(
        norm.message,
        r"unsupported operand type", r"can'?t multiply sequence", r"can'?t convert", r"cannot convert",
        r"could not convert", r"did not contain a loop with signature", r"cannot cast", r"incompatible type",
        r"expected scalar type", r"expected.{0,20}(?:dtype|longtensor|floattensor|doubletensor)",
        r"same\s+(?:scalar\s+)?type", r"must have the same\s+(?:scalar\s+)?type",
        r"dtype", r"data type", r"类型不匹配", r"数据类型", r"类型错误", r"数据类型不匹配",
        r"object of type .* is not", r"not supported between instances",
    )
    ufunc_type = _type_contains(norm, "ufunctyperror", "_ufuncnolooperror")
    if direct is None and not ufunc_type and not _type_is(norm, "typeerror"):
        return None
    evidence = []
    if _type_is(norm, "typeerror") or ufunc_type:
        evidence.append(f"error_type={norm.raw_error_type or norm.error_type}")
    if direct:
        evidence.append(f"错误消息命中类型/dtype 语境：{_clip(direct.group(0), 90)}")
    if not evidence:
        return None
    # 仅凭 TypeError 且没有任何消息/上下文时保持中等置信，不作为高置信结论。
    confidence = ConfidenceLevel.HIGH if direct and re.search(r"dtype|类型|dtype|operand|convert|cast|ufunc|tensor", direct.group(0), re.I) else ConfidenceLevel.MEDIUM
    return _Outcome(
        RuleStatus.MATCHED, confidence,
        ["错误类型/消息出现类型或 dtype 语境", "排除 None/NaN 与 CPU/GPU 设备不一致"],
        evidence,
    )


def _match_null(norm: _Normalized) -> _Outcome | None:
    direct = _first_match(
        norm.message,
        r"nonetype", r"null\s*value", r"missing\s+values?", r"has\s+missing", r"contains?\s+nan",
        r"contains?\s+(?:inf|infinity)|infinity or a value too large|non-?finite",
        r"nan\s*(?:detected|found|values?|to integer)", r"cannot convert float nan", r"\bnat\b",
        r"isnull", r"空值", r"缺失值", r"数据缺失", r"存在缺失", r"包含.{0,6}nan", r"nan.{0,6}值",
        r"(?<!\d)0\s+sample", r"empty\s+(?:data|dataset)", r"空数据", r"样本为空",
    )
    if direct is None:
        # 仅当脱离 loss/grad 语境时，才把泛化的 NaN/null 当作空值候选。
        if re.search(r"\b(?:nan|null)\b", norm.message, re.I) and not re.search(
            r"loss|grad|梯度|爆炸", norm.message, re.I
        ) and (_type_is(norm, "valueerror", "typeerror", "attributeerror") or re.search(r"\b(?:nan|null)\b", norm.error_type, re.I)):
            direct = re.search(r"\b(?:nan|null)\b", norm.message, re.I)
    if direct is None:
        return None
    evidence = [f"错误消息命中空值/缺失语境：{_clip(direct.group(0), 90)}"]
    strong = bool(re.search(
        r"nonetype|contains?\s+(?:nan|inf|infinity)|infinity or a value too large|non-?finite|missing|空值|缺失|"
        r"nan\s*(?:detected|found|to integer)|(?<!\d)0\s+sample|empty|空数据",
        norm.message, re.I,
    ))
    if not strong:
        evidence.append("消息只含泛化 null/NaN，需结合上下文确认")
    return _Outcome(
        RuleStatus.MATCHED, ConfidenceLevel.HIGH if strong else ConfidenceLevel.MEDIUM,
        ["错误消息出现 NoneType、NaN/NaT 或缺失/空值描述", "可选：缺失列与空值数量"],
        evidence,
    )


def _match_zero(norm: _Normalized) -> _Outcome | None:
    direct = _first_match(
        norm.message,
        r"division by zero", r"divide by zero", r"integer division or modulo by zero", r"float division by zero",
        r"modulo by zero", r"除零", r"除以零", r"分母为零", r"分母为\s*0",
    )
    if direct is None and not _type_is(norm, "zerodivisionerror"):
        return None
    evidence = []
    if _type_is(norm, "zerodivisionerror"):
        evidence.append("error_type=ZeroDivisionError")
    if direct:
        evidence.append(f"错误消息命中除零：{_clip(direct.group(0), 90)}")
    return _Outcome(
        RuleStatus.MATCHED, ConfidenceLevel.HIGH,
        ["错误类型/消息明确指向除零或分母为零", "可选：除法表达式与分母来源"],
        evidence,
    )


def _match_undefined(norm: _Normalized) -> _Outcome | None:
    direct = _first_match(
        norm.message,
        r"is not defined", r"未定义", r"未声明", r"referenced before assignment", r"local variable .* referenced",
    )
    if direct is None and not _type_is(norm, "nameerror", "unboundlocalerror"):
        return None
    evidence = []
    if _type_is(norm, "nameerror", "unboundlocalerror"):
        evidence.append(f"error_type={norm.raw_error_type or norm.error_type}")
    if direct:
        evidence.append(f"错误消息命中未定义名称：{_clip(direct.group(0), 90)}")
    return _Outcome(
        RuleStatus.MATCHED, ConfidenceLevel.HIGH,
        ["错误类型/消息明确指向未定义名称或赋值前引用", "可选：变量名与定义/导入位置"],
        evidence,
    )


def _match_import(norm: _Normalized) -> _Outcome | None:
    direct = _first_match(
        norm.message,
        r"no module named", r"cannot import name", r"dll load failed", r"导入失败", r"找不到模块",
        r"模块不存在", r"模块.{0,6}找不到",
    )
    if direct is None and not _type_is(norm, "modulenotfounderror", "importerror"):
        return None
    evidence = []
    if _type_is(norm, "modulenotfounderror", "importerror"):
        evidence.append(f"error_type={norm.raw_error_type or norm.error_type}")
    if direct:
        evidence.append(f"错误消息命中导入失败：{_clip(direct.group(0), 90)}")
    return _Outcome(
        RuleStatus.MATCHED, ConfidenceLevel.HIGH,
        ["错误类型/消息明确指向模块或导入名缺失", "可选：模块名、虚拟环境与 import 语句"],
        evidence,
    )


def _match_dict_key(norm: _Normalized) -> _Outcome | None:
    if _has_pandas_signal(norm):
        return None
    direct = _first_match(norm.message, r"keyerror", r"key not found", r"missing key", r"键不存在", r"字典.{0,6}键")
    if direct is None and not _type_is(norm, "keyerror"):
        return None
    evidence = []
    if _type_is(norm, "keyerror"):
        evidence.append("error_type=KeyError")
    if direct and not _type_is(norm, "keyerror"):
        evidence.append(f"错误消息命中键不存在：{_clip(direct.group(0), 80)}")
    return _Outcome(
        RuleStatus.MATCHED, ConfidenceLevel.HIGH if _type_is(norm, "keyerror") else ConfidenceLevel.MEDIUM,
        ["错误类型/消息明确指向键不存在", "上下文没有 Pandas/DataFrame 列访问信号"],
        evidence + ["上下文未出现 DataFrame/columns 等 Pandas 信号，按字典键处理"],
    )


def _match_pandas_column(norm: _Normalized) -> _Outcome | None:
    if not _has_pandas_signal(norm):
        return None
    direct = _first_match(
        norm.message,
        r"keyerror", r"not in index", r"column.{0,12}(?:not found|does not exist|missing|不存在)",
        r"columns?.{0,12}(?:not found|missing|does not exist|不存在)", r"no attribute", r"列名.{0,6}不存在",
        r"列.{0,6}不存在", r"找不到列",
    )
    is_key_error = _type_is(norm, "keyerror") or bool(re.search(r"keyerror", norm.message, re.I))
    if direct is None and not is_key_error:
        return None
    evidence = []
    if is_key_error:
        evidence.append("错误类型/消息为 KeyError")
    if direct is not None:
        evidence.append(f"消息/代码/变量摘要具有 Pandas 列访问信号：{_clip(direct.group(0), 80)}")
    else:
        evidence.append("上下文具有 DataFrame/columns/列访问等 Pandas 信号")
    tensor = next((t for t in norm.tensors if t.columns), None)
    requested = re.search(r"['\"]([^'\"]+)['\"]", norm.message)
    if tensor is not None:
        evidence.append(f"变量摘要 {tensor.name} 的 columns={list(tensor.columns)[:10]}")
        if requested and requested.group(1) not in tensor.columns:
            evidence.append(f"访问的列 {requested.group(1)!r} 不在已列出的 columns 中")
    confidence = ConfidenceLevel.HIGH if (re.search(r"not in index|列名|列不存在|找不到列|dataframe|columns", norm.message + " " + norm.code, re.I) or tensor is not None) else ConfidenceLevel.MEDIUM
    return _Outcome(
        RuleStatus.MATCHED, confidence,
        ["上下文出现 DataFrame/columns/列访问等 Pandas 信号", "错误为 KeyError/列访问失败且能排除普通字典"],
        evidence,
    )


def _match_device(norm: _Normalized) -> _Outcome | None:
    if not _has_device_message(norm):
        return None
    evidence = [f"错误消息命中设备不一致语境：{_clip(norm.message, 100)}"]
    if re.search(r"cuda", norm.message + " " + norm.code, re.I):
        evidence.append("上下文包含 CUDA/GPU 设备信息")
    return _Outcome(
        RuleStatus.MATCHED, ConfidenceLevel.HIGH,
        ["错误消息明确出现 CPU 与 CUDA/GPU 不一致或 same device", "可选：模型与张量设备信息"],
        evidence,
    )


def _match_cuda(norm: _Normalized) -> _Outcome | None:
    direct = _first_match(
        norm.message,
        r"cuda out of memory", r"cuda.{0,30}out of memory", r"outofmemoryerror", r"cudnn_status_alloc_failed",
        r"cublas_status_alloc_failed", r"cuda.{0,20}alloc.{0,20}failed",
        r"显存不足", r"显存溢出", r"gpu.{0,12}(?:memory|显存).{0,12}(?:不足|溢出)", r"cuda.{0,20}memory",
    )
    if direct is None and not _type_contains(norm, "outofmemoryerror"):
        return None
    evidence = []
    if direct:
        evidence.append(f"错误消息命中显存/OOM：{_clip(direct.group(0), 90)}")
    if _type_contains(norm, "outofmemoryerror"):
        evidence.append(f"error_type={norm.raw_error_type or norm.error_type}")
    return _Outcome(
        RuleStatus.MATCHED, ConfidenceLevel.HIGH,
        ["错误类型/消息明确指向 CUDA/GPU 显存不足", "可选：批大小、序列长度、模型规模"],
        evidence,
    )


def _match_loss(norm: _Normalized) -> _Outcome | None:
    direct = _first_match(
        norm.message,
        r"expected input batch_size", r"target batch_size", r"1d target tensor", r"multi-target not supported",
        r"target size.{0,40}(?:input size|must be)", r"target.{0,20}(?:shape|size).{0,30}(?:match|same)",
        r"crossentropyloss", r"nllloss", r"bceloss", r"mseloss", r"criterion", r"loss function",
        r"损失函数.{0,10}(?:输入|维度|形状|目标)", r"损失.{0,10}(?:输入|维度|形状|目标)",
        r"输入.{0,10}target.{0,10}形状", r"target.{0,10}输入.{0,10}(?:不一致|不匹配)",
    )
    loss_code = bool(re.search(r"cross_entropy|CrossEntropyLoss|NLLLoss|BCELoss|MSELoss|criterion\s*\(|loss_fn\s*\(", norm.code, re.I))
    if direct is None and not loss_code:
        return None
    if direct is None and not re.search(r"target|loss|batch|shape|形状|维度|size", norm.message, re.I):
        return None
    evidence = []
    if direct:
        evidence.append(f"错误消息命中损失函数/目标形状语境：{_clip(direct.group(0), 90)}")
    if loss_code:
        evidence.append("代码出现损失函数或 criterion/loss_fn 调用")
    shapes = [s for _, s in _all_tensor_shapes(norm)]
    if shapes:
        evidence.append("相关 shape：" + "、".join(_shape_desc(s) for s in shapes[:4]))
    confidence = ConfidenceLevel.HIGH if (direct and re.search(r"batch_size|target|1d|criterion|loss|损失", direct.group(0), re.I)) else ConfidenceLevel.MEDIUM
    return _Outcome(
        RuleStatus.MATCHED, confidence,
        ["错误消息/代码出现损失函数或目标/输出形状不匹配", "可选：输出与 target 的 shape、dtype"],
        evidence,
    )


def _match_sql(norm: _Normalized) -> _Outcome | None:
    direct = _first_match(
        norm.message,
        r"group by", r"groupingerror", r"must appear in the group by", r"only_full_group_by",
        r"misuse of aggregate", r"aggregate", r"aggregation", r"having", r"\bsql\b",
        r"聚合", r"分组", r"grouping",
    )
    if direct is None:
        return None
    if re.search(r"pandas|dataframe|groupby\s*\(", norm.message + " " + norm.code, re.I) and not re.search(
        r"\bsql\b|group by|groupingerror|aggregate|聚合|分组", norm.message, re.I
    ):
        return None
    evidence = [f"错误消息/代码命中 SQL 聚合/分组语境：{_clip(direct.group(0), 80)}"]
    if _type_contains(norm, "operationalerror", "programmingerror", "databaseerror", "groupingerror"):
        evidence.append(f"error_type={norm.raw_error_type or norm.error_type}")
    return _Outcome(
        RuleStatus.MATCHED, ConfidenceLevel.HIGH if re.search(r"group by|groupingerror|aggregate|must appear|聚合|分组", norm.message, re.I) else ConfidenceLevel.MEDIUM,
        ["错误消息/代码出现 SQL、GROUP BY 或聚合/分组语境", "可选：完整 SQL 与分组列清单"],
        evidence,
    )


def _match_split(norm: _Normalized) -> _Outcome | None:
    direct = _first_match(
        norm.message,
        r"inconsistent numbers of samples", r"inconsistent.{0,20}samples", r"x and y.{0,30}inconsistent",
        r"训练集.{0,12}测试集.{0,12}(?:不一致|不匹配|形状|样本)",
        r"训练/测试.{0,12}(?:不一致|不匹配)", r"train.{0,12}test.{0,20}(?:shape|mismatch|inconsistent|dimension|样本)",
        r"has\s+\d+\s+features?.{0,60}expect(?:s|ing)?\s+\d+\s+features?", r"different numbers? of features",
        r"(?:x|y).{0,15}(?:has|have)\s+\d+\s+samples", r"same number of samples",
        r"x_train.{0,25}x_test.{0,40}(?:different|mismatch|不一致|不匹配|形状|feature)",
        r"特征维.{0,10}(?:不一致|不匹配)", r"样本数.{0,10}(?:不一致|不匹配)",
    )
    x_train = _tensor_by_name(norm, "x_train", "xtrain", "x-train", "训练集x", "训练集 x")
    x_test = _tensor_by_name(norm, "x_test", "xtest", "x-test", "测试集x", "测试集 x")
    y_train = _tensor_by_name(norm, "y_train", "ytrain", "y-train", "训练集y", "训练集 y")
    y_test = _tensor_by_name(norm, "y_test", "ytest", "y-test", "测试集y", "测试集 y")
    mismatch_evidence: list[str] = []
    if x_train and x_test and x_train.shape and x_test.shape and len(x_train.shape) >= 2 and len(x_test.shape) >= 2:
        if x_train.shape[1:] != x_test.shape[1:]:
            mismatch_evidence.append(
                f"X_train 特征维 {_shape_desc(x_train.shape[1:])} 与 X_test 特征维 {_shape_desc(x_test.shape[1:])} 不一致"
            )
    if x_train and y_train and x_train.shape and y_train.shape:
        if len(y_train.shape) >= 1 and x_train.shape[0] != y_train.shape[0]:
            mismatch_evidence.append(f"X_train 样本数 {x_train.shape[0]} 与 y_train 样本数 {y_train.shape[0]} 不一致")
    if x_test and y_test and x_test.shape and y_test.shape:
        if len(y_test.shape) >= 1 and x_test.shape[0] != y_test.shape[0]:
            mismatch_evidence.append(f"X_test 样本数 {x_test.shape[0]} 与 y_test 样本数 {y_test.shape[0]} 不一致")
    code_train_test = bool(re.search(r"x_train|x_test|y_train|y_test|train_test_split", norm.code, re.I))
    if direct is None and not mismatch_evidence and not (code_train_test and re.search(r"shape|形状|维度|样本|sample|mismatch|不一致", norm.message, re.I)):
        return None
    if direct is None and code_train_test and not mismatch_evidence and not norm.has_error:
        return None
    evidence = []
    if direct:
        evidence.append(f"错误消息命中训练/测试划分不一致：{_clip(direct.group(0), 90)}")
    evidence.extend(mismatch_evidence)
    if code_train_test:
        evidence.append("代码包含 train_test_split / X_train / X_test / y_train / y_test")
    if x_train and x_test:
        evidence.append(f"X_train={_shape_desc(x_train.shape)}，X_test={_shape_desc(x_test.shape)}")
    if y_train:
        evidence.append(f"y_train={_shape_desc(y_train.shape)}")
    if not mismatch_evidence and direct is None:
        return _Outcome(
            RuleStatus.NEEDS_MORE_EVIDENCE, ConfidenceLevel.INSUFFICIENT,
            ["错误信息/代码涉及训练集测试集或形状，但缺少可比较的 shape"],
            evidence,
        )
    confidence = ConfidenceLevel.HIGH if (direct or mismatch_evidence) else ConfidenceLevel.MEDIUM
    return _Outcome(
        RuleStatus.MATCHED, confidence,
        ["错误消息/变量摘要给出训练集与测试集形状或样本数不一致", "可选：X_train/X_test/y_train/y_test 的 shape"],
        evidence,
    )


def _match_label(norm: _Normalized) -> _Outcome | None:
    direct = _first_match(
        norm.message,
        r"unseen labels?", r"previously unseen", r"unknown categories", r"found unknown categories",
        r"number of classes", r"n_classes", r"num_classes", r"n_outputs", r"classes?.{0,20}(?:not in|mismatch|不一致|不匹配)",
        r"classes?.{0,20}(?:but|expects?|expected|数量)", r"y has.{0,20}classes?", r"unknown label type",
        r"number of labels",
        r"invalid classes", r"y contains.{0,24}(?:label|class|categor|unseen|未知|类别)", r"labelencoder",
        r"onehotencoder", r"multilabelbinarizer",
        r"标签编码", r"类别数量", r"类别数", r"标签.{0,8}(?:类别|编码)", r"类别.{0,8}(?:数量|数|不匹配|不一致)",
        r"class labels?", r"y should be a 1d array",
    )
    encoder_code = bool(re.search(r"LabelEncoder|OneHotEncoder|MultiLabelBinarizer|to_categorical|one_hot|n_classes|num_classes", norm.code, re.I))
    if direct is None and not encoder_code:
        return None
    if direct is None and not re.search(r"class|label|target|类别|标签", norm.message, re.I):
        return None
    class_counts: list[tuple[str, int]] = []
    for key, value in norm.flat_metrics:
        lowered = key.lower().replace(" ", "")
        if lowered in {"n_classes", "num_classes", "nclasses", "numclasses", "class_count", "num_labels", "n_labels"}:
            number = _number(value)
            if number is not None and math.isfinite(number) and number.is_integer():
                class_counts.append((key, int(number)))
    count_mismatch = len({count for _, count in class_counts}) > 1
    evidence = []
    if direct:
        evidence.append(f"错误消息命中标签编码/类别语境：{_clip(direct.group(0), 90)}")
    if encoder_code:
        evidence.append("代码出现标签编码/类别数相关操作")
    if class_counts:
        evidence.append("metrics 类别数：" + "、".join(f"{key}={count}" for key, count in class_counts))
    if count_mismatch:
        evidence.append("metrics 中不同类别数字段不一致")
    if direct is None and not encoder_code and not count_mismatch:
        return _Outcome(
            RuleStatus.NEEDS_MORE_EVIDENCE, ConfidenceLevel.INSUFFICIENT,
            ["涉及类别/标签关键词，但缺少编码器、类别集合或类别数证据"],
            evidence,
        )
    # y 形状类报错需要标签/编码器上下文，避免与普通张量形状错误混淆。
    if direct is not None and re.fullmatch(r"y should be a 1d array.*", norm.message.strip(), re.I) and not encoder_code:
        return None
    return _Outcome(
        RuleStatus.MATCHED, ConfidenceLevel.HIGH if direct or count_mismatch else ConfidenceLevel.MEDIUM,
        ["错误消息/代码/指标出现标签编码、类别数或未见类别上下文", "可选：类别集合、编码器 fit 范围与输出类别数"],
        evidence,
    )


# --------------------------------------------------------------------------- 风险规则
def _leakage_code_evidence(norm: _Normalized) -> list[str]:
    if not norm.code:
        return []
    evidence: list[str] = []
    split = re.search(r"train_test_split\s*\(", norm.code, re.I)
    has_split = split is not None or bool(re.search(r"\bx_test\b|\by_test\b", norm.code, re.I))
    full_fit = bool(
        re.search(r"(?:fit_transform|fit)\s*\(\s*X\s*[,)]", norm.code)
        or re.search(r"\bX\s*=\s*X\.fillna\s*\(", norm.code)
        or re.search(r"(?:StandardScaler|MinMaxScaler|RobustScaler|SimpleImputer|OneHotEncoder|LabelEncoder|SelectKBest|PCA)\s*\([^)]*\)\s*\.fit(?:_transform)?\s*\(\s*X\s*[,)]", norm.code, re.I)
    )
    if has_split and full_fit:
        evidence.append("代码对全量 X 执行 fit/fit_transform/fillna，同时存在 train_test_split 或 X_test/y_test")
    return evidence


def _leakage_metric_evidence(norm: _Normalized) -> list[str]:
    evidence: list[str] = []
    truthy = {"true", "yes", "1", "high", "likely", "suspected", "high_risk", "是", "存在", "疑似"}
    for key, value in norm.flat_metrics:
        normalized = re.sub(r"[\s_-]", "", key).lower()
        if normalized in {"dataleakage", "leakage", "targetleakage", "leakagerisk", "数据泄露", "数据泄漏", "目标泄漏", "目标泄露"}:
            numeric_one = isinstance(value, (int, float)) and not isinstance(value, bool) and value == 1
            if value is True or numeric_one or (isinstance(value, str) and value.strip().lower() in truthy):
                evidence.append(f"metrics.{key}={value!r}")
    return evidence


def _match_leakage(norm: _Normalized) -> _Outcome | None:
    code_evidence = _leakage_code_evidence(norm)
    metric_evidence = _leakage_metric_evidence(norm)
    note_match = _first_match(
        norm.notes_lower,
        r"data\s+leakage|target\s+leakage|leakage|数据泄露|数据泄漏|目标泄漏|目标泄露|先标准化再划分|全量数据.{0,20}(?:标准化|编码|填充)|预处理.{0,10}(?:先于|之前).{0,10}划分",
    )
    hint = _has_leak_hint(norm)
    note_evidence = [f"notes 命中泄露线索：{_clip(note_match.group(0), 80)}"] if note_match else []
    extra = code_evidence + metric_evidence + note_evidence
    if not extra and not hint:
        return None
    evidence = list(extra)
    if hint:
        evidence.append(f"错误消息提到泄露线索：{_clip(norm.message, 80)}")
    if not extra:
        return _Outcome(
            RuleStatus.NEEDS_MORE_EVIDENCE, ConfidenceLevel.INSUFFICIENT,
            ["错误文本提到数据泄露，但尚无预处理顺序、特征列或备注证据"],
            evidence,
        )
    confidence = ConfidenceLevel.MEDIUM if (code_evidence or metric_evidence) else ConfidenceLevel.LOW
    conditions = ["存在额外证据：预处理顺序/特征列/备注或指标记录泄露线索"]
    if hint:
        conditions.append("错误文本提到泄露线索")
    return _Outcome(RuleStatus.SUSPECTED, confidence, conditions, evidence)


def _last_raw(value: Any) -> Any:
    if isinstance(value, (list, tuple)):
        return value[-1] if value else None
    return value


def _accuracy_fraction(value: Any) -> tuple[float, str] | None:
    """把准确率统一为 0~1，并返回单位（fraction/percent）。

    - 带 %/％ 的字符串：按百分数解释并除以 100；
    - 无符号数值/字符串：0~1 视为小数；1~100 视为百分数；
    - 超出 0~100、非有限或无法解析：返回 None（证据不足，不进行比较）。
    """
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        percent_sign = text.endswith(("%", "％"))
        numeric_text = text[:-1].strip() if percent_sign else text
        number = _number(numeric_text)
        if number is None or not math.isfinite(number):
            return None
        if percent_sign:
            return (number / 100.0, "percent") if 0 <= number <= 100 else None
        if 0 <= number <= 1:
            return float(number), "fraction"
        if 1 < number <= 100:
            return number / 100.0, "percent"
        return None
    number = _number(value)
    if number is None or not math.isfinite(number):
        return None
    if 0 <= number <= 1:
        return float(number), "fraction"
    if 1 < number <= 100:
        return number / 100.0, "percent"
    return None


def _accuracy_gap_fraction(value: Any) -> float | None:
    """把准确率差距指标统一为小数差值；百分号/大于 1 的数值按百分点解释。"""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        percent_sign = text.endswith(("%", "％"))
        numeric_text = text[:-1].strip() if percent_sign else text
        number = _number(numeric_text)
        if number is None or not math.isfinite(number):
            return None
        magnitude = abs(number)
        if percent_sign:
            return magnitude / 100.0 if magnitude <= 100 else None
        if magnitude == 1:
            # 无单位差值恰为 1：可能是 1 个百分点，也可能是 1.0（100 个百分点），保守跳过。
            return None
        if magnitude < 1:
            return magnitude
        return magnitude / 100.0 if magnitude <= 100 else None
    number = _number(value)
    if number is None or not math.isfinite(number):
        return None
    magnitude = abs(number)
    if magnitude == 1:
        return None
    if magnitude < 1:
        return magnitude
    return magnitude / 100.0 if magnitude <= 100 else None


def _reaches_accuracy_gap_threshold(gap: float) -> bool:
    # 直接传入差值或在这里相减都可能出现 0.90 - 0.80 略小于 0.10 的舍入误差。
    return gap >= OVERFIT_ACC_GAP_THRESHOLD or math.isclose(
        gap, OVERFIT_ACC_GAP_THRESHOLD, rel_tol=0.0, abs_tol=1e-15
    )


def _extract_overfit_metrics(
    norm: _Normalized,
) -> tuple[dict[str, float], dict[str, tuple[str, Any]], dict[str, str]]:
    values: dict[str, float] = {}
    origin: dict[str, tuple[str, Any]] = {}
    units: dict[str, str] = {}
    for key, raw in norm.flat_metrics:
        normalized = key.lower().replace(" ", "")
        if any(marker in normalized for marker in ("gap", "diff", "差距", "差值")):
            continue
        is_train = "train" in normalized or "训练" in normalized
        is_val = any(marker in normalized for marker in ("val", "valid", "validation", "dev", "test", "验证", "测试"))
        if is_train and is_val:
            continue
        is_acc = "acc" in normalized or "accuracy" in normalized or "准确率" in normalized
        is_loss = "loss" in normalized or "损失" in normalized
        if not is_acc and not is_loss:
            continue
        if is_acc:
            info = _accuracy_fraction(_last_raw(raw))
            if info is None:
                continue
            number, unit = info
        else:
            number = _last_number(raw)
            if number is None or not math.isfinite(number):
                continue
            unit = ""
        if is_train:
            if is_acc:
                values.setdefault("train_acc", number)
                origin.setdefault("train_acc", (key, raw))
                units.setdefault("train_acc", unit)
            else:
                values.setdefault("train_loss", number)
                origin.setdefault("train_loss", (key, raw))
        elif is_val:
            if is_acc:
                values.setdefault("val_acc", number)
                origin.setdefault("val_acc", (key, raw))
                units.setdefault("val_acc", unit)
            else:
                values.setdefault("val_loss", number)
                origin.setdefault("val_loss", (key, raw))
    return values, origin, units


def _match_overfitting(norm: _Normalized) -> _Outcome | None:
    values, origin, units = _extract_overfit_metrics(norm)
    metric_evidence: list[str] = []
    train_acc, val_acc = values.get("train_acc"), values.get("val_acc")
    train_loss, val_loss = values.get("train_loss"), values.get("val_loss")
    if train_acc is not None and val_acc is not None:
        # 只有 train/val 准确率单位一致时才比较；单位混用（如 0.97 与 64）保守忽略差距。
        if units.get("train_acc") == units.get("val_acc"):
            acc_gap = train_acc - val_acc
            if _reaches_accuracy_gap_threshold(acc_gap):
                metric_evidence.append(
                    f"训练/验证准确率差距 {acc_gap:.4g}（归一化后；{origin['train_acc'][0]}={origin['train_acc'][1]!r}，"
                    f"{origin['val_acc'][0]}={origin['val_acc'][1]!r}；启发式阈值 {OVERFIT_ACC_GAP_THRESHOLD}）"
                )
    if (
        train_loss is not None and val_loss is not None and train_loss >= 0 and val_loss >= 0
        and val_loss > train_loss * OVERFIT_LOSS_RATIO_THRESHOLD
        and val_loss - train_loss >= OVERFIT_LOSS_GAP_THRESHOLD
    ):
        metric_evidence.append(
            f"验证损失明显高于训练损失（{origin['train_loss'][0]}={origin['train_loss'][1]!r}，{origin['val_loss'][0]}={origin['val_loss'][1]!r}；启发式阈值 ratio>{OVERFIT_LOSS_RATIO_THRESHOLD} 且差值≥{OVERFIT_LOSS_GAP_THRESHOLD}）"
        )
    truthy = {"true", "yes", "1", "high", "likely", "suspected", "是", "存在"}
    for key, raw in norm.flat_metrics:
        normalized = re.sub(r"[\s_-]", "", key).lower()
        if normalized in {"overfit", "overfitting", "isoverfit", "过拟合"}:
            if raw is True or (isinstance(raw, str) and raw.strip().lower() in truthy):
                metric_evidence.append(f"metrics.{key} 标记为过拟合风险线索")
        if any(marker in normalized for marker in ("gap", "差距", "差值")):
            if "acc" in normalized or "准确" in normalized:
                gap = _accuracy_gap_fraction(raw)
                if gap is not None and _reaches_accuracy_gap_threshold(gap):
                    metric_evidence.append(f"metrics.{key}={raw!r} 达到准确率差距启发式阈值 {OVERFIT_ACC_GAP_THRESHOLD}")
            elif "loss" in normalized or "损失" in normalized:
                number = _last_number(raw)
                if number is not None and math.isfinite(number) and abs(number) >= OVERFIT_LOSS_GAP_THRESHOLD:
                    metric_evidence.append(f"metrics.{key}={raw!r} 达到损失差距启发式阈值 {OVERFIT_LOSS_GAP_THRESHOLD}")
    note_match = _first_match(
        norm.notes_lower,
        r"overfit(?:ting)?|过拟合|验证集.{0,12}(?:差|变差|下降|损失升高)|train.{0,20}val.{0,20}(?:gap|差距|背离)",
    )
    hint = _has_overfit_hint(norm)
    note_evidence = [f"notes 命中过拟合线索：{_clip(note_match.group(0), 80)}"] if note_match else []
    evidence = metric_evidence + note_evidence
    if hint:
        evidence.append(f"错误消息提到过拟合线索：{_clip(norm.message, 80)}")
    if not evidence and not hint:
        return None
    if not metric_evidence and not note_evidence:
        return _Outcome(
            RuleStatus.NEEDS_MORE_EVIDENCE, ConfidenceLevel.INSUFFICIENT,
            ["错误文本提到过拟合，但没有训练/验证指标或额外备注"],
            evidence,
        )
    confidence = ConfidenceLevel.MEDIUM if metric_evidence else ConfidenceLevel.LOW
    conditions = ["存在额外证据：训练/验证指标差距或额外备注/实验记录"]
    if hint:
        conditions.append("错误文本提到过拟合线索")
    return _Outcome(RuleStatus.SUSPECTED, confidence, conditions, evidence)


def _gradient_metric_evidence(norm: _Normalized) -> tuple[list[str], bool]:
    evidence: list[str] = []
    strong = False
    for key, raw in norm.flat_metrics:
        normalized = key.lower().replace(" ", "")
        if ("grad" in normalized and "norm" in normalized) or "梯度范数" in normalized:
            candidates = raw if isinstance(raw, (list, tuple)) else [raw]
            for item in candidates:
                number = _number(item)
                if number is None:
                    continue
                if not math.isfinite(number) or number >= GRAD_NORM_EXPLOSION_THRESHOLD:
                    evidence.append(f"metrics.{key} 梯度范数={item!r}（启发式阈值≥{GRAD_NORM_EXPLOSION_THRESHOLD:g} 或非有限）")
                    strong = True
                    break
    return evidence, strong


def _match_gradient(norm: _Normalized) -> _Outcome | None:
    metric_evidence, strong = _gradient_metric_evidence(norm)
    explicit_gradient_hint = _has_explicit_gradient_hint(norm)
    loss_nonfinite_text = _first_match(
        norm.message,
        r"loss\s*(?:is|=|:|：)?\s*(?:nan|inf)", r"(?:nan|inf)\s*loss", r"损失.{0,8}(?:nan|inf)",
    )
    gradient_and_loss_text = bool(explicit_gradient_hint and loss_nonfinite_text)
    flag_evidence: list[str] = []
    truthy = {"true", "yes", "1", "high", "likely", "suspected", "是", "存在"}
    for key, raw in norm.flat_metrics:
        normalized = re.sub(r"[\s_-]", "", key).lower()
        if normalized in {"gradientexplosion", "explodinggradient", "gradientexplosionrisk", "梯度爆炸"}:
            if raw is True or (isinstance(raw, str) and raw.strip().lower() in truthy):
                flag_evidence.append(f"metrics.{key} 标记为梯度爆炸风险线索")
    text = norm.message + "\n" + "\n".join(norm.notes)
    grad_text_match = _first_match(
        text,
        r"grad(?:ient)?[ _-]?norm\s*[=:：]?\s*(nan|inf|[+-]?[0-9.]+(?:e[+-]?\d+)?)",
    )
    loss_text_match = _first_match(
        text,
        r"loss\s*(?:is|=|:|：)?\s*(nan|inf)", r"(?:nan|inf)\s*loss", r"梯度.{0,8}(?:nan|inf|爆炸)",
        r"gradient explosion", r"exploding gradient", r"梯度爆炸", r"梯度范数", r"损失.{0,8}(?:nan|inf|爆炸)",
    )
    text_evidence: list[str] = []
    if grad_text_match:
        value = grad_text_match.group(1)
        number = _number(value)
        if number is not None and (not math.isfinite(number) or number >= GRAD_NORM_EXPLOSION_THRESHOLD):
            text_evidence.append(f"消息/备注中梯度范数={_clip(value, 40)}（非有限或≥{GRAD_NORM_EXPLOSION_THRESHOLD:g}）")
            strong = True
        else:
            text_evidence.append(f"消息/备注中梯度范数={_clip(value, 40)}，未达启发式阈值")
    if loss_text_match:
        # loss 为 NaN/Inf 或显式出现梯度爆炸字样只是线索；没有梯度范数/损失历史/额外备注时不足以判定。
        text_evidence.append(f"消息/备注命中梯度/损失异常线索：{_clip(loss_text_match.group(0), 80)}")
    note_match = _first_match(
        norm.notes_lower,
        r"gradient explosion|exploding gradient|梯度爆炸|梯度范数|grad_norm|gradient_norm|nan loss|loss.{0,10}nan",
    )
    note_evidence = [f"notes 命中梯度爆炸线索：{_clip(note_match.group(0), 80)}"] if note_match else []
    hint = _has_grad_hint(norm)
    # 只有 loss 为 NaN/Inf 且带梯度/爆炸语境时，才把它作为风险线索。
    loss_nonfinite = False
    if hint or note_match:
        for key, raw in norm.flat_metrics:
            normalized = key.lower()
            if "loss" in normalized or "损失" in normalized:
                number = _last_number(raw)
                if number is not None and not math.isfinite(number):
                    loss_nonfinite = True
                    metric_evidence.append(f"metrics.{key} 为非有限值={raw!r}，且存在梯度/爆炸语境")
                    break
    evidence = metric_evidence + text_evidence + note_evidence + flag_evidence
    if hint and not text_evidence:
        evidence.append(f"错误消息提到梯度/损失异常线索：{_clip(norm.message, 80)}")
    if gradient_and_loss_text:
        evidence.append("错误消息同时提到梯度异常与 loss/损失非有限")
    if not evidence and not hint:
        return None
    if not strong and not loss_nonfinite and not note_evidence and not flag_evidence and not gradient_and_loss_text:
        return _Outcome(
            RuleStatus.NEEDS_MORE_EVIDENCE, ConfidenceLevel.INSUFFICIENT,
            ["错误文本提到梯度爆炸/grad_norm/NaN loss，但没有梯度范数、损失历史或额外备注"],
            evidence,
        )
    if strong or loss_nonfinite:
        confidence = ConfidenceLevel.MEDIUM
    else:
        confidence = ConfidenceLevel.LOW
    conditions = ["存在额外证据：梯度范数超阈值/非有限、损失非有限或额外备注记录"]
    if hint:
        conditions.append("错误文本提到梯度/损失异常线索")
    if gradient_and_loss_text:
        conditions.append("错误文本同时提到梯度异常与损失非有限")
    return _Outcome(RuleStatus.SUSPECTED, confidence, conditions, evidence)


_MATCHERS = {
    "DS-MATRIX-001": _match_matrix,
    "DS-TENSOR-002": _match_tensor,
    "DS-INDEX-003": _match_index,
    "DS-DTYPE-004": _match_dtype,
    "DS-NULL-005": _match_null,
    "DS-ZERO-006": _match_zero,
    "DS-NAME-007": _match_undefined,
    "DS-IMPORT-008": _match_import,
    "DS-KEY-009": _match_dict_key,
    "DS-PANDAS-010": _match_pandas_column,
    "DS-BCAST-011": _match_broadcast,
    "DS-DEVICE-012": _match_device,
    "DS-CUDA-013": _match_cuda,
    "DS-LOSS-014": _match_loss,
    "DS-SQL-015": _match_sql,
    "DS-LEAK-016": _match_leakage,
    "DS-OVERFIT-017": _match_overfitting,
    "DS-GRAD-018": _match_gradient,
    "DS-SPLIT-019": _match_split,
    "DS-LABEL-020": _match_label,
}


def _apply_precedence(outcomes: dict[str, _Outcome]) -> None:
    """抑制更宽泛规则对具体语义的重复/误判（保留多候选与风险候选）。"""

    def matched(rule_id: str) -> bool:
        outcome = outcomes.get(rule_id)
        return outcome is not None and outcome.status == RuleStatus.MATCHED

    if matched("DS-BCAST-011"):
        outcomes.pop("DS-MATRIX-001", None)
        outcomes.pop("DS-TENSOR-002", None)
    elif matched("DS-MATRIX-001"):
        outcomes.pop("DS-TENSOR-002", None)
    if matched("DS-LOSS-014"):
        outcomes.pop("DS-TENSOR-002", None)
    if matched("DS-SPLIT-019"):
        outcomes.pop("DS-TENSOR-002", None)
    if matched("DS-LABEL-020"):
        outcomes.pop("DS-TENSOR-002", None)
    if matched("DS-PANDAS-010"):
        outcomes.pop("DS-KEY-009", None)
    if matched("DS-DTYPE-004"):
        outcomes.pop("DS-MATRIX-001", None)
    if matched("DS-DEVICE-012"):
        outcomes.pop("DS-DTYPE-004", None)
        outcomes.pop("DS-MATRIX-001", None)
        outcomes.pop("DS-TENSOR-002", None)
    if matched("DS-NULL-005"):
        outcomes.pop("DS-DTYPE-004", None)


_STATUS_RANK = {
    RuleStatus.MATCHED: 3,
    RuleStatus.SUSPECTED: 2,
    RuleStatus.NEEDS_MORE_EVIDENCE: 1,
}
_CONFIDENCE_RANK = {
    ConfidenceLevel.HIGH: 3,
    ConfidenceLevel.MEDIUM: 2,
    ConfidenceLevel.LOW: 1,
    ConfidenceLevel.INSUFFICIENT: 0,
}


def _to_match(rule: RuleDefinition, outcome: _Outcome) -> RuleMatch:
    return RuleMatch(
        rule_id=rule.rule_id,
        error_category=rule.error_category,
        category_label=rule.category_label,
        concept=rule.concept,
        description=rule.description,
        keywords=list(rule.keywords),
        match_conditions=list(rule.match_conditions),
        confidence=outcome.confidence,
        status=outcome.status,
        evidence=outcome.evidence,
        matched_conditions=outcome.matched_conditions,
        required_context=outcome.required_context or list(rule.required_context),
        suggested_checks=list(rule.suggested_checks),
    )


_UNKNOWN_SUGGESTIONS = [
    "补充完整异常类型、错误消息与报错行代码后重试",
    "若涉及数组/张量运算，请提供相关变量的 shape 与 dtype 摘要",
    "若怀疑数据泄露、过拟合或梯度爆炸，请提供数据划分顺序、训练/验证指标或梯度范数等额外证据",
]


def analyze_error(context: ErrorContext | Mapping[str, Any] | Any) -> RuleAnalysis:
    """分析一个异常/实验上下文，返回排序后的候选规则；纯本地、无副作用。"""
    if isinstance(context, ErrorContext):
        model = context
    elif isinstance(context, Mapping):
        model = ErrorContext.model_validate(context)
    else:
        model = ErrorContext.from_trace(context)
    # 不修改调用方传入的原始对象；后续匹配只读取规范化副本。
    normalized = _normalize(copy.deepcopy(model))

    outcomes: dict[str, _Outcome] = {}
    for rule in RULES:
        outcome = _MATCHERS[rule.rule_id](normalized)
        if outcome is not None:
            outcomes[rule.rule_id] = outcome
    _apply_precedence(outcomes)

    matches = [_to_match(RULE_REGISTRY[rule_id], outcome) for rule_id, outcome in outcomes.items()]
    matches.sort(key=lambda item: (
        -_STATUS_RANK[item.status],
        -_CONFIDENCE_RANK[item.confidence],
        -len(item.evidence),
        _RULE_ORDER[item.rule_id],
    ))

    if not matches:
        return RuleAnalysis(
            status=AnalysisStatus.UNKNOWN,
            summary="未知错误：未匹配到规则库中的已知模式，请补充更多上下文。",
            primary=None,
            candidates=[],
            unknown_reason="规则库没有命中异常类型、错误消息、代码片段、shape 或额外证据中的任何已知模式。",
            suggested_checks=list(_UNKNOWN_SUGGESTIONS),
        )

    primary = matches[0]
    status = AnalysisStatus(primary.status.value)
    if status == AnalysisStatus.MATCHED:
        summary = f"命中规则 {primary.rule_id}（{primary.category_label}，置信等级 {primary.confidence.value}），共 {len(matches)} 个候选。"
    elif status == AnalysisStatus.SUSPECTED:
        summary = f"疑似 {primary.rule_id}（{primary.category_label}），证据尚不足以确认；共 {len(matches)} 个候选，建议补充上下文复核。"
    else:
        summary = f"信息不足：{primary.rule_id}（{primary.category_label}）需要补充上下文；共 {len(matches)} 个候选。"
    return RuleAnalysis(
        status=status,
        summary=summary,
        primary=primary,
        candidates=matches,
        unknown_reason=None,
        suggested_checks=list(primary.suggested_checks),
    )


__all__ = [
    "ConfidenceLevel",
    "RuleStatus",
    "AnalysisStatus",
    "ErrorCategory",
    "ErrorContext",
    "RuleDefinition",
    "RuleMatch",
    "RuleAnalysis",
    "RULES",
    "RULE_REGISTRY",
    "list_rules",
    "get_rule",
    "analyze_error",
    "OVERFIT_ACC_GAP_THRESHOLD",
    "OVERFIT_LOSS_RATIO_THRESHOLD",
    "OVERFIT_LOSS_GAP_THRESHOLD",
    "GRAD_NORM_EXPLOSION_THRESHOLD",
]
