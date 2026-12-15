"""M6.4-A 数据科学错误规则库自动化测试。

运行：在 tracelab/backend 下执行
    .venv\\Scripts\\python.exe tests\\test_error_rules.py

规则库不调用大模型、不访问网络、不执行用户代码。
"""

from __future__ import annotations

import copy
import json
import re
import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.services.ai.error_rules import (  # noqa: E402
    RULES,
    RULE_REGISTRY,
    AnalysisStatus,
    ConfidenceLevel,
    ErrorCategory,
    ErrorContext,
    RuleStatus,
    analyze_error,
    get_rule,
    list_rules,
)

EXPECTED_RULES = {
    "DS-MATRIX-001": ErrorCategory.MATRIX_DIMENSION,
    "DS-TENSOR-002": ErrorCategory.TENSOR_SHAPE,
    "DS-INDEX-003": ErrorCategory.ARRAY_INDEX,
    "DS-DTYPE-004": ErrorCategory.DATA_TYPE,
    "DS-NULL-005": ErrorCategory.NULL_MISSING,
    "DS-ZERO-006": ErrorCategory.DIVISION_ZERO,
    "DS-NAME-007": ErrorCategory.UNDEFINED_VARIABLE,
    "DS-IMPORT-008": ErrorCategory.MODULE_IMPORT,
    "DS-KEY-009": ErrorCategory.DICT_KEY,
    "DS-PANDAS-010": ErrorCategory.PANDAS_COLUMN,
    "DS-BCAST-011": ErrorCategory.BROADCAST,
    "DS-DEVICE-012": ErrorCategory.DEVICE_MISMATCH,
    "DS-CUDA-013": ErrorCategory.CUDA_OOM,
    "DS-LOSS-014": ErrorCategory.LOSS_INPUT,
    "DS-SQL-015": ErrorCategory.SQL_GROUPING,
    "DS-LEAK-016": ErrorCategory.DATA_LEAKAGE,
    "DS-OVERFIT-017": ErrorCategory.OVERFITTING,
    "DS-GRAD-018": ErrorCategory.GRADIENT_EXPLOSION,
    "DS-SPLIT-019": ErrorCategory.TRAIN_TEST_SHAPE,
    "DS-LABEL-020": ErrorCategory.LABEL_CATEGORY,
}


def analyze(context):
    return analyze_error(context)


def assert_primary(test: unittest.TestCase, context, rule_id: str, *, status: str = "matched",
                   confidence: set[str] | None = None):
    result = analyze(context)
    test.assertIsNotNone(result.primary, result.model_dump())
    primary = result.primary
    test.assertEqual(primary.rule_id, rule_id, result.model_dump())
    test.assertEqual(primary.error_category, EXPECTED_RULES[rule_id])
    test.assertEqual(primary.status, status)
    if confidence is not None:
        test.assertIn(primary.confidence, confidence)
    test.assertEqual(result.status, status)
    test.assertTrue(primary.evidence, primary.model_dump())
    test.assertTrue(primary.matched_conditions, primary.model_dump())
    test.assertTrue(primary.required_context, primary.model_dump())
    test.assertTrue(primary.suggested_checks, primary.model_dump())
    return result


class RuleCatalogTests(unittest.TestCase):
    def test_exactly_twenty_stable_rules_and_metadata_complete(self):
        rules = list_rules()
        self.assertEqual(len(rules), 20)
        self.assertEqual({rule.rule_id: rule.error_category for rule in rules}, EXPECTED_RULES)
        self.assertEqual(set(RULE_REGISTRY), set(EXPECTED_RULES))
        for rule in rules:
            with self.subTest(rule=rule.rule_id):
                self.assertTrue(rule.category_label)
                self.assertTrue(rule.concept)
                self.assertTrue(rule.description)
                self.assertTrue(rule.keywords)
                self.assertTrue(rule.match_conditions)
                self.assertIn(rule.confidence, {item.value for item in ConfidenceLevel})
                self.assertTrue(rule.required_context)
                self.assertTrue(rule.suggested_checks)
                # 中英文关键词都要有，便于检索与后续双语匹配。
                self.assertTrue(any(re.search(r"[A-Za-z]", item) for item in rule.keywords), rule.keywords)
                self.assertTrue(any(re.search(r"[\u4e00-\u9fff]", item) for item in rule.keywords), rule.keywords)
                # 建议方向不直接给完整作业代码。
                joined = " ".join(rule.suggested_checks)
                self.assertNotIn("```", joined)
                self.assertNotIn("def ", joined)
                self.assertNotIn("完整代码", joined)

    def test_get_rule_and_list_order_are_stable(self):
        self.assertIs(get_rule("DS-MATRIX-001"), RULE_REGISTRY["DS-MATRIX-001"])
        self.assertIsNone(get_rule("DS-NOT-EXISTS"))
        self.assertEqual([rule.rule_id for rule in list_rules()], [rule.rule_id for rule in RULES])
        self.assertEqual(list_rules(), RULES)

    def test_definition_confidence_is_level_not_probability(self):
        for rule in RULES:
            self.assertIsInstance(rule.confidence, str)
            self.assertNotIsInstance(rule.confidence, (int, float))
            self.assertIn(rule.confidence, {"high", "medium", "low", "insufficient"})


class EnglishCategoriesTests(unittest.TestCase):
    def test_matrix_dimension(self):
        result = assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "mat1 and mat2 shapes cannot be multiplied (64x128 and 64x10)",
            "code_snippet": "out = x @ W",
            "tensor_summary": {
                "x": "ndarray(shape=[64, 128], dtype=float32)",
                "W": "Tensor(shape=[64, 10], dtype=float32)",
            },
        }, "DS-MATRIX-001", confidence={"high"})
        self.assertTrue(any("内维不一致" in item or "mat1 and mat2" in item for item in result.primary.evidence))

    def test_numpy_not_aligned_message(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "shapes (64,128) and (64,10) not aligned: 128 (dim 1) != 64 (dim 0)",
            "code_snippet": "np.dot(x, W)",
        }, "DS-MATRIX-001", confidence={"high"})

    def test_pytorch_size_mismatch_m1_m2_is_matrix(self):
        result = assert_primary(self, {
            "error_type": "RuntimeError",
            "error_message": "size mismatch, m1: [64 x 128], m2: [64 x 10]",
        }, "DS-MATRIX-001", confidence={"high"})
        self.assertNotIn("DS-TENSOR-002", {item.rule_id for item in result.candidates})

    def test_tensor_shape(self):
        assert_primary(self, {
            "error_type": "RuntimeError",
            "error_message": "The size of tensor a (64) must match the size of tensor b (10) at non-singleton dimension 1",
            "tensor_summary": {"a": "Tensor(shape=[64, 128], dtype=float32)"},
        }, "DS-TENSOR-002", confidence={"high"})

    def test_tensor_reshape(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "cannot reshape array of size 100 into shape (10, 20)",
            "code_snippet": "X.reshape(10, 20)",
        }, "DS-TENSOR-002", confidence={"high"})

    def test_array_index(self):
        assert_primary(self, {
            "error_type": "IndexError",
            "error_message": "index 5 is out of bounds for axis 0 with size 3",
            "code_snippet": "row = data[5]",
        }, "DS-INDEX-003", confidence={"high"})

    def test_data_type(self):
        assert_primary(self, {
            "error_type": "TypeError",
            "error_message": "unsupported operand type(s) for +: 'int' and 'str'",
            "code_snippet": "x + y",
        }, "DS-DTYPE-004", confidence={"high", "medium"})

    def test_null_missing(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "Input X contains NaN.",
            "tensor_summary": {"X": "ndarray(shape=[100, 5], dtype=float64)"},
        }, "DS-NULL-005", confidence={"high"})

    def test_division_by_zero(self):
        assert_primary(self, {
            "error_type": "ZeroDivisionError",
            "error_message": "division by zero",
            "code_snippet": "rate = total / count",
        }, "DS-ZERO-006", confidence={"high"})

    def test_undefined_variable(self):
        assert_primary(self, {
            "error_type": "NameError",
            "error_message": "name 'W2' is not defined",
            "code_snippet": "out = x @ W2",
        }, "DS-NAME-007", confidence={"high"})

    def test_module_import(self):
        assert_primary(self, {
            "error_type": "ModuleNotFoundError",
            "error_message": "No module named 'torch'",
        }, "DS-IMPORT-008", confidence={"high"})

    def test_dictionary_key(self):
        assert_primary(self, {
            "error_type": "KeyError",
            "error_message": "'foo'",
            "code_snippet": "value = config['foo']",
        }, "DS-KEY-009", confidence={"high", "medium"})

    def test_pandas_column_with_columns_evidence(self):
        result = assert_primary(self, {
            "error_type": "KeyError",
            "error_message": "'price'",
            "code_snippet": "df['price']",
            "tensor_summary": {"df": "DataFrame(shape=[100, 5], columns=['age', 'name'])"},
        }, "DS-PANDAS-010", confidence={"high"})
        self.assertTrue(any("columns" in item for item in result.primary.evidence))

    def test_pandas_not_in_index(self):
        assert_primary(self, {
            "error_type": "KeyError",
            "error_message": "'['price'] not in index'",
            "code_snippet": "df[['price']]",
        }, "DS-PANDAS-010", confidence={"high"})

    def test_broadcast(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "operands could not be broadcast together with shapes (3,4) (2,4)",
            "code_snippet": "z = a + b",
        }, "DS-BCAST-011", confidence={"high"})

    def test_device_mismatch(self):
        assert_primary(self, {
            "error_type": "RuntimeError",
            "error_message": "Expected all tensors to be on the same device, but found at least two devices, cuda:0 and cpu!",
        }, "DS-DEVICE-012", confidence={"high"})

    def test_cuda_oom(self):
        assert_primary(self, {
            "error_type": "RuntimeError",
            "error_message": "CUDA out of memory. Tried to allocate 2.00 GiB",
        }, "DS-CUDA-013", confidence={"high"})

    def test_loss_input_dimension(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "Expected input batch_size (16) to match target batch_size (8).",
            "code_snippet": "loss = criterion(output, target)",
        }, "DS-LOSS-014", confidence={"high"})

    def test_loss_target_size(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "Target size (torch.Size([16, 1])) must be the same as input size (torch.Size([16, 10]))",
        }, "DS-LOSS-014", confidence={"high"})

    def test_sql_grouping(self):
        assert_primary(self, {
            "error_type": "OperationalError",
            "error_message": "misuse of aggregate: count()",
        }, "DS-SQL-015", confidence={"high"})

    def test_sql_group_by(self):
        assert_primary(self, {
            "error_type": "ProgrammingError",
            "error_message": 'column "course" must appear in the GROUP BY clause or be used in an aggregate function',
        }, "DS-SQL-015", confidence={"high"})

    def test_train_test_shape(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "X_train and X_test feature dimension mismatch",
            "tensor_summary": {
                "X_train": "ndarray(shape=[100, 10], dtype=float64)",
                "X_test": "ndarray(shape=[20, 8], dtype=float64)",
            },
        }, "DS-SPLIT-019", confidence={"high"})

    def test_train_test_inconsistent_samples(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "Found input variables with inconsistent numbers of samples: [100, 90]",
            "code_snippet": "X_train, X_test, y_train, y_test = train_test_split(X, y)",
        }, "DS-SPLIT-019", confidence={"high"})

    def test_label_category(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "y contains previously unseen labels: [5]",
            "code_snippet": "y_enc = LabelEncoder().fit_transform(y)",
        }, "DS-LABEL-020", confidence={"high"})

    def test_label_class_count_metrics(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "class label mismatch during evaluation",
            "metrics": {"n_classes": 3, "num_classes": 5},
        }, "DS-LABEL-020", confidence={"high"})


class ChineseCategoriesTests(unittest.TestCase):
    CASES = [
        ("DS-MATRIX-001", "matched", {
            "error_type": "ValueError", "error_message": "矩阵乘法维度不匹配：左矩阵列数 128，右矩阵行数 64",
            "tensor_summary": {"X": "ndarray(shape=[64, 128], dtype=float32)", "W": "Tensor(shape=[64, 10], dtype=float32)"},
        }),
        ("DS-TENSOR-002", "matched", {
            "error_type": "RuntimeError", "error_message": "张量形状不匹配，无法 reshape 为 [64, 10]",
            "tensor_summary": {"X": "Tensor(shape=[64, 128], dtype=float32)"},
        }),
        ("DS-INDEX-003", "matched", {
            "error_type": "IndexError", "error_message": "数组下标越界：索引 5 超出长度 3",
        }),
        ("DS-DTYPE-004", "matched", {
            "error_type": "TypeError", "error_message": "数据类型不匹配：int 与 str 不能直接相加",
        }),
        ("DS-NULL-005", "matched", {
            "error_type": "ValueError", "error_message": "输入数据存在空值，请先处理缺失值",
        }),
        ("DS-ZERO-006", "matched", {
            "error_type": "ZeroDivisionError", "error_message": "除零错误：分母不能为 0",
        }),
        ("DS-NAME-007", "matched", {
            "error_type": "NameError", "error_message": "变量 W2 未定义",
        }),
        ("DS-IMPORT-008", "matched", {
            "error_type": "ModuleNotFoundError", "error_message": "模块导入失败：找不到模块 sklearn",
        }),
        ("DS-KEY-009", "matched", {
            "error_type": "KeyError", "error_message": "字典键不存在：'learning_rate'", "code_snippet": "cfg['learning_rate']",
        }),
        ("DS-PANDAS-010", "matched", {
            "error_type": "KeyError", "error_message": "列名不存在：'price'", "code_snippet": "df['price']",
            "tensor_summary": {"df": "DataFrame(shape=[100, 5], columns=['age', 'name'])"},
        }),
        ("DS-BCAST-011", "matched", {
            "error_type": "ValueError", "error_message": "数据广播失败：形状 (3, 4) 与 (2, 4) 无法广播", "code_snippet": "z = a + b",
        }),
        ("DS-DEVICE-012", "matched", {
            "error_type": "RuntimeError", "error_message": "CPU 与 GPU 设备不一致，张量不在同一设备",
        }),
        ("DS-CUDA-013", "matched", {
            "error_type": "RuntimeError", "error_message": "CUDA 显存不足，无法分配 2GB",
        }),
        ("DS-LOSS-014", "matched", {
            "error_type": "ValueError", "error_message": "损失函数输入维度错误：输出批次 16 与目标批次 8 不一致",
            "code_snippet": "loss = criterion(output, target)",
        }),
        ("DS-SQL-015", "matched", {
            "error_type": "OperationalError", "error_message": "SQL 聚合或分组错误：非聚合列必须出现在 GROUP BY 中",
        }),
        ("DS-LEAK-016", "suspected", {
            "error_type": "ValueError", "error_message": "训练过程异常",
            "notes": ["先对全量数据做标准化，再划分训练测试集，疑似数据泄露"],
        }),
        ("DS-OVERFIT-017", "suspected", {
            "error_type": "ValueError", "error_message": "训练过程异常",
            "metrics": {"train_acc": 0.99, "val_acc": 0.65},
        }),
        ("DS-GRAD-018", "suspected", {
            "error_type": "RuntimeError", "error_message": "训练过程异常",
            "notes": ["损失变成 NaN，梯度范数持续增大，疑似梯度爆炸"],
        }),
        ("DS-SPLIT-019", "matched", {
            "error_type": "ValueError", "error_message": "训练集与测试集形状不一致：特征维 10 与 8",
            "tensor_summary": {
                "X_train": "ndarray(shape=[100, 10], dtype=float64)",
                "X_test": "ndarray(shape=[20, 8], dtype=float64)",
            },
        }),
        ("DS-LABEL-020", "matched", {
            "error_type": "ValueError", "error_message": "标签编码与类别数量不匹配：训练集 3 类，预测输出 2 类",
        }),
    ]

    def test_all_twenty_categories_recognize_chinese_messages(self):
        for rule_id, status, context in self.CASES:
            with self.subTest(rule_id=rule_id):
                assert_primary(self, context, rule_id, status=status)


class RiskRuleTests(unittest.TestCase):
    def test_leakage_hint_only_returns_needs_more_evidence(self):
        result = assert_primary(self, {
            "error_type": "ValueError", "error_message": "possible data leakage detected",
        }, "DS-LEAK-016", status="needs_more_evidence", confidence={"insufficient"})
        self.assertEqual(result.status, AnalysisStatus.NEEDS_MORE_EVIDENCE)
        self.assertTrue(any(
            "预处理" in item or "train_test_split" in item or "目标列" in item
            for item in result.primary.required_context
        ))

    def test_leakage_suspicious_code_is_suspected_not_confirmed(self):
        result = assert_primary(self, {
            "error_type": "ValueError", "error_message": "training failed",
            "code_snippet": "X_scaled = StandardScaler().fit_transform(X)\nX_train, X_test, y_train, y_test = train_test_split(X_scaled, y)",
        }, "DS-LEAK-016", status="suspected", confidence={"medium"})
        self.assertNotEqual(result.primary.status, RuleStatus.MATCHED)
        self.assertNotEqual(result.primary.confidence, ConfidenceLevel.HIGH)
        self.assertTrue(any("全量 X" in item for item in result.primary.evidence))

    def test_leakage_notes_or_metric_is_suspected(self):
        assert_primary(self, {
            "error_type": "ValueError", "error_message": "training failed", "notes": ["怀疑数据泄露"],
        }, "DS-LEAK-016", status="suspected", confidence={"low"})
        assert_primary(self, {
            "error_type": "ValueError", "error_message": "training failed", "metrics": {"data_leakage": True},
        }, "DS-LEAK-016", status="suspected", confidence={"medium"})

    def test_overfit_hint_only_needs_more_evidence(self):
        assert_primary(self, {
            "error_type": "ValueError", "error_message": "model is overfitting",
            "metrics": {"train_acc": 0.95, "val_acc": 0.93, "train_loss": 0.1, "val_loss": 0.12},
        }, "DS-OVERFIT-017", status="needs_more_evidence", confidence={"insufficient"})

    def test_overfit_metric_gap_is_suspected(self):
        result = assert_primary(self, {
            "error_type": "ValueError", "error_message": "training failed",
            "metrics": {"train_acc": 0.99, "val_acc": 0.72},
        }, "DS-OVERFIT-017", status="suspected", confidence={"medium"})
        self.assertNotEqual(result.primary.confidence, ConfidenceLevel.HIGH)
        self.assertTrue(any("0.27" in item or "差距" in item for item in result.primary.evidence))

    def test_overfit_loss_ratio_is_suspected(self):
        assert_primary(self, {
            "error_type": "ValueError", "error_message": "training failed",
            "metrics": {"train_loss": 0.10, "val_loss": 0.30},
        }, "DS-OVERFIT-017", status="suspected", confidence={"medium"})

    def test_overfit_notes_only_is_low_confidence_suspected(self):
        assert_primary(self, {
            "error_type": "ValueError", "error_message": "training failed",
            "notes": ["验证集准确率明显下降，疑似过拟合"],
        }, "DS-OVERFIT-017", status="suspected", confidence={"low"})

    def test_overfit_error_with_extra_note_is_suspected(self):
        assert_primary(self, {
            "error_type": "ValueError", "error_message": "model is overfitting",
            "notes": ["验证集表现明显变差，疑似过拟合"],
        }, "DS-OVERFIT-017", status="suspected", confidence={"low"})

    def test_gradient_hint_only_needs_more_evidence(self):
        assert_primary(self, {
            "error_type": "RuntimeError", "error_message": "gradient explosion",
        }, "DS-GRAD-018", status="needs_more_evidence", confidence={"insufficient"})

    def test_gradient_loss_nan_only_is_insufficient(self):
        result = assert_primary(self, {
            "error_type": "RuntimeError", "error_message": "loss is nan",
        }, "DS-GRAD-018", status="needs_more_evidence", confidence={"insufficient"})
        categories = {item.error_category for item in result.candidates}
        self.assertNotIn(ErrorCategory.NULL_MISSING, categories)

    def test_explicit_gradient_hint_with_nonfinite_loss_is_suspected(self):
        result = assert_primary(self, {
            "error_type": "RuntimeError", "error_message": "gradient explosion: loss is nan",
        }, "DS-GRAD-018", status="suspected", confidence={"low"})
        self.assertTrue(any("同时提到梯度" in item for item in result.primary.evidence))

    def test_gradient_metric_is_suspected(self):
        result = assert_primary(self, {
            "error_type": "RuntimeError", "error_message": "training failed",
            "metrics": {"grad_norm": 1.2e5, "train_loss": [0.5, float("nan")]},
        }, "DS-GRAD-018", status="suspected", confidence={"medium"})
        self.assertNotEqual(result.primary.confidence, ConfidenceLevel.HIGH)
        self.assertTrue(any("120000" in item or "grad_norm" in item for item in result.primary.evidence))

    def test_gradient_notes_only_is_low_confidence_suspected(self):
        assert_primary(self, {
            "error_type": "RuntimeError", "error_message": "training failed", "notes": ["梯度爆炸"],
        }, "DS-GRAD-018", status="suspected", confidence={"low"})

    def test_gradient_nonfinite_loss_with_context_is_suspected(self):
        assert_primary(self, {
            "error_type": "RuntimeError", "error_message": "loss is nan",
            "metrics": {"train_loss": float("inf")},
        }, "DS-GRAD-018", status="suspected", confidence={"low", "medium"})

    def test_explicit_risk_flags_are_suspected_but_not_confirmed(self):
        cases = [
            ("DS-LEAK-016", {"error_type": "ValueError", "error_message": "x", "metrics": {"data_leakage": True}}),
            ("DS-OVERFIT-017", {"error_type": "ValueError", "error_message": "x", "metrics": {"overfit": True}}),
            ("DS-GRAD-018", {"error_type": "RuntimeError", "error_message": "x",
                             "metrics": {"gradient_explosion": True}}),
        ]
        for rule_id, context in cases:
            with self.subTest(rule=rule_id):
                result = assert_primary(self, context, rule_id, status="suspected",
                                        confidence={"low", "medium"})
                self.assertNotEqual(result.primary.confidence, ConfidenceLevel.HIGH)

    def test_gap_metric_is_supported(self):
        assert_primary(self, {
            "error_type": "ValueError", "error_message": "training failed",
            "metrics": {"train_val_acc_gap": 0.21},
        }, "DS-OVERFIT-017", status="suspected", confidence={"medium"})

    def test_validation_loss_and_chinese_loss_nan_are_hints(self):
        assert_primary(self, {
            "error_type": "ValueError", "error_message": "validation loss is high",
        }, "DS-OVERFIT-017", status="needs_more_evidence", confidence={"insufficient"})
        assert_primary(self, {
            "error_type": "RuntimeError", "error_message": "训练损失变成 NaN",
        }, "DS-GRAD-018", status="needs_more_evidence", confidence={"insufficient"})

    def test_bare_leakage_hint_needs_more_evidence(self):
        assert_primary(self, {
            "error_type": "ValueError", "error_message": "leakage detected",
        }, "DS-LEAK-016", status="needs_more_evidence", confidence={"insufficient"})


class SimilarErrorTests(unittest.TestCase):
    def test_broadcast_is_not_misclassified_as_matrix(self):
        result = assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "operands could not be broadcast together with shapes (64,128) (64,10)",
            "code_snippet": "z = a + b",
        }, "DS-BCAST-011", confidence={"high"})
        self.assertNotIn("DS-MATRIX-001", {item.rule_id for item in result.candidates})

    def test_matrix_is_not_misclassified_as_broadcast_or_tensor(self):
        result = assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "mat1 and mat2 shapes cannot be multiplied (64x128 and 64x10)",
            "code_snippet": "out = x @ W",
            "tensor_summary": {
                "x": "ndarray(shape=[64, 128], dtype=float32)",
                "W": "Tensor(shape=[64, 10], dtype=float32)",
            },
        }, "DS-MATRIX-001", confidence={"high"})
        categories = {item.error_category for item in result.candidates}
        self.assertNotIn(ErrorCategory.BROADCAST, categories)
        self.assertNotIn(ErrorCategory.TENSOR_SHAPE, categories)

    def test_tensor_reshape_is_not_misclassified_as_matrix(self):
        result = assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "cannot reshape array of size 100 into shape (10, 20)",
            "code_snippet": "X.reshape(10, 20)",
        }, "DS-TENSOR-002", confidence={"high"})
        self.assertNotIn("DS-MATRIX-001", {item.rule_id for item in result.candidates})

    def test_pandas_column_is_not_misclassified_as_dict_key(self):
        result = assert_primary(self, {
            "error_type": "KeyError", "error_message": "'price'", "code_snippet": "df['price']",
            "tensor_summary": {"df": "DataFrame(shape=[100, 5], columns=['age', 'name'])"},
        }, "DS-PANDAS-010", confidence={"high"})
        self.assertNotIn("DS-KEY-009", {item.rule_id for item in result.candidates})

    def test_dict_key_is_not_misclassified_as_pandas_column(self):
        result = assert_primary(self, {
            "error_type": "KeyError", "error_message": "'learning_rate'", "code_snippet": "cfg['learning_rate']",
        }, "DS-KEY-009", confidence={"high"})
        self.assertNotIn("DS-PANDAS-010", {item.rule_id for item in result.candidates})

    def test_null_is_not_misclassified_as_dtype(self):
        result = assert_primary(self, {
            "error_type": "TypeError", "error_message": "unsupported operand type(s) for +: 'NoneType' and 'int'",
        }, "DS-NULL-005", confidence={"high"})
        self.assertNotIn("DS-DTYPE-004", {item.rule_id for item in result.candidates})

    def test_device_mismatch_is_not_misclassified_as_dtype(self):
        result = assert_primary(self, {
            "error_type": "RuntimeError",
            "error_message": "Input type (torch.cuda.FloatTensor) and weight type (torch.FloatTensor) should be the same",
        }, "DS-DEVICE-012", confidence={"high"})
        self.assertNotIn("DS-DTYPE-004", {item.rule_id for item in result.candidates})

    def test_loss_is_not_misclassified_as_tensor(self):
        result = assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "Target size (torch.Size([16, 1])) must be the same as input size (torch.Size([16, 10]))",
            "code_snippet": "loss = criterion(output, target)",
        }, "DS-LOSS-014", confidence={"high"})
        self.assertNotIn("DS-TENSOR-002", {item.rule_id for item in result.candidates})

    def test_split_is_not_misclassified_as_tensor(self):
        result = assert_primary(self, {
            "error_type": "ValueError", "error_message": "X_train and X_test feature dimension mismatch",
            "tensor_summary": {
                "X_train": "ndarray(shape=[100, 10], dtype=float64)",
                "X_test": "ndarray(shape=[20, 8], dtype=float64)",
            },
        }, "DS-SPLIT-019", confidence={"high"})
        self.assertNotIn("DS-TENSOR-002", {item.rule_id for item in result.candidates})

    def test_label_is_not_misclassified_as_tensor(self):
        result = assert_primary(self, {
            "error_type": "ValueError", "error_message": "y contains previously unseen labels: [5]",
            "code_snippet": "y_enc = LabelEncoder().fit_transform(y)",
        }, "DS-LABEL-020", confidence={"high"})
        self.assertNotIn("DS-TENSOR-002", {item.rule_id for item in result.candidates})

    def test_decorator_at_sign_does_not_trigger_matrix_rule(self):
        result = analyze_error({
            "error_type": "ValueError", "error_message": "shape mismatch", "code_snippet": "@app.route('/x')\ndef f():\n    return x",
        })
        self.assertNotIn("DS-MATRIX-001", {item.rule_id for item in result.candidates})
        self.assertEqual(result.status, AnalysisStatus.NEEDS_MORE_EVIDENCE)

    def test_y_contains_nan_is_null_not_label(self):
        result = assert_primary(self, {
            "error_type": "ValueError", "error_message": "y contains NaN",
        }, "DS-NULL-005", confidence={"high"})
        self.assertNotIn("DS-LABEL-020", {item.rule_id for item in result.candidates})

    def test_json_decode_column_word_is_not_pandas(self):
        result = analyze_error({
            "error_type": "json.decoder.JSONDecodeError",
            "error_message": "Expecting value: line 1 column 1 (char 0)",
        })
        self.assertEqual(result.status, AnalysisStatus.UNKNOWN)
        self.assertNotIn("DS-PANDAS-010", {item.rule_id for item in result.candidates})


class MatrixOperationRegressionTests(unittest.TestCase):
    """复审问题 2/3：按实际运算对象、方向与转置判断矩阵维度，dtype/设备优先。"""

    @staticmethod
    def classify(shapes, *, message="", code="Y = X @ W", dtypes=None):
        dtypes = dtypes or {}
        summary = {
            name: f"ndarray(shape={shape}, dtype={dtypes.get(name, 'float32')})"
            for name, shape in shapes.items()
        }
        return analyze_error({
            "error_type": "RuntimeError" if message else "",
            "error_message": message,
            "code_snippet": code,
            "tensor_summary": summary,
        })

    def assert_no_matrix(self, result):
        self.assertFalse(
            any(item.rule_id == "DS-MATRIX-001" and item.status == "matched" for item in result.candidates),
            result.model_dump(),
        )

    def test_dtype_error_takes_priority_over_mat1_mat2(self):
        result = self.classify(
            {"X": [32, 128], "W": [128, 64]},
            message="mat1 and mat2 must have the same dtype, but got Float and Double",
            dtypes={"W": "float64"},
        )
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.primary.rule_id, "DS-DTYPE-004")
        self.assert_no_matrix(result)
        self.assertNotIn("DS-TENSOR-002", {item.rule_id for item in result.candidates})

    def test_same_type_phrase_also_prioritizes_dtype(self):
        result = self.classify(
            {"X": [32, 128], "W": [128, 64]},
            message="mat1 and mat2 must have the same type, but got Float and Double",
        )
        self.assertEqual(result.primary.rule_id, "DS-DTYPE-004")
        self.assert_no_matrix(result)

    def test_device_error_takes_priority_over_matrix_and_unrelated_tensor(self):
        result = self.classify(
            {"X": [32, 128], "W": [128, 64], "Y": [32, 64]},
            message="Expected all tensors to be on the same device, but found at least two devices, cuda:0 and cpu!",
        )
        self.assertEqual(result.primary.rule_id, "DS-DEVICE-012")
        self.assert_no_matrix(result)
        self.assertNotIn("DS-TENSOR-002", {item.rule_id for item in result.candidates})

    def test_legal_matmul_is_not_flagged_when_summary_order_differs(self):
        result = self.classify({"W": [128, 64], "X": [32, 128]})
        self.assert_no_matrix(result)
        self.assertEqual(result.status, AnalysisStatus.UNKNOWN)

    def test_legal_matmul_is_not_flagged_with_extra_unrelated_tensor(self):
        result = self.classify({"X": [32, 128], "W": [128, 64], "Z": [8, 8]})
        self.assert_no_matrix(result)
        self.assertEqual(result.status, AnalysisStatus.UNKNOWN)

    def test_legal_transpose_strategies_are_not_flagged(self):
        for code in (
            "Y = X @ W.T",
            "Y = np.dot(X, W.T)",
            "Y = torch.matmul(X, W.T)",
            "Y = X.dot(W.T)",
            "Y = X @ (W.T)",
            "Y = (X @ W.T)",
        ):
            with self.subTest(code=code):
                result = self.classify({"X": [32, 128], "W": [64, 128]}, code=code)
                self.assert_no_matrix(result)

    def test_left_transpose_and_self_attribute_operands(self):
        left_t = self.classify({"X": [128, 32], "W": [128, 64]}, code="Y = X.T @ W")
        self.assert_no_matrix(left_t)
        right_t = self.classify({"X": [32, 128], "W": [64, 128]}, code="Y = X @ self.W.T")
        self.assert_no_matrix(right_t)

    def test_matrix_like_text_is_not_executable_evidence(self):
        for code in (
            'print("X @ W")', '# np.dot(X, W)', 's = "torch.matmul(X, W)"',
            '>>   12: Y = X @ W.T  # old version: X @ W  # <-- Error',
            'Y = X @ W.T\n# X @ W',
        ):
            with self.subTest(code=code):
                self.assert_no_matrix(self.classify({"X": [32, 128], "W": [64, 128]}, code=code))

    def test_case_sensitive_operands(self):
        shapes = {"x": [8, 8], "X": [32, 128], "W": [128, 64]}
        self.assert_no_matrix(self.classify(shapes))
        lower = self.classify(shapes, code="out = x @ W")
        self.assertEqual(lower.primary.rule_id, "DS-MATRIX-001")
        self.assertEqual(lower.primary.status, "matched")

    def test_numpy_transpose_axes(self):
        shapes = {"X": [32, 128], "W": [128, 64]}
        for axes in ("0, 1", "(0, 1)", "-2, -1"):
            with self.subTest(axes=axes):
                self.assert_no_matrix(self.classify(shapes, code=f"Y = X @ W.transpose({axes})"))
        for axes in ("1, 0", "(-1, -2)", ""):
            with self.subTest(axes=axes):
                r = self.classify(shapes, code=f"Y = X @ W.transpose({axes})")
                self.assertEqual(r.primary.rule_id, "DS-MATRIX-001")
                self.assertEqual(r.primary.status, "matched")

    def test_torch_transpose_swaps_axes(self):
        for shape, mismatch in (([64, 128], False), ([128, 64], True)):
            result = analyze_error({
                "code_snippet": "Y = X @ W.transpose(0, 1)",
                "tensor_summary": {"X": "Tensor(shape=[32, 128], dtype=torch.float32)",
                                   "W": f"Tensor(shape={shape}, dtype=torch.float32)"},
            })
            if mismatch:
                self.assertEqual(result.primary.rule_id, "DS-MATRIX-001")
            else:
                self.assert_no_matrix(result)

    def test_ambiguous_operands_are_not_guessed(self):
        for code in ("X @ W.transpose(i, j)", "X @ W.transpose(0,0)",
                     "X @ W\nX @ W.T", "X @ other.W", "Y = X @ ("):
            with self.subTest(code=code):
                self.assert_no_matrix(self.classify({"X": [32, 128], "W": [64, 128]}, code=code))

    def test_matrix_vector_inner_dimensions(self):
        for code in ("X @ w", "np.dot(X, w)", "torch.matmul(X, w)"):
            for left in ([128], [32, 128], [3, 32, 128]):
                with self.subTest(code=code, left=left):
                    bad = self.classify({"X": left, "w": [64]}, code=code)
                    self.assertEqual(bad.status, AnalysisStatus.MATCHED)
                    self.assertEqual(bad.primary.rule_id, "DS-MATRIX-001")
                    self.assertIn("内维不一致", " ".join(bad.primary.evidence))
                    self.assert_no_matrix(self.classify({"X": left, "w": [128]}, code=code))

    def test_matrix_vector_numpy_error_preserves_correct_evidence(self):
        for left in ([32, 128], [3, 32, 128]):
            with self.subTest(left=left):
                result = self.classify(
                    {"X": left, "w": [64]}, code="Y = X @ w",
                    message="matmul: Input operand 1 has a mismatch in its core dimension 0, "
                            "with gufunc signature (n?,k),(k,m?)->(n?,m?) (size 64 is different from 128)",
                )
                self.assertEqual(result.status, AnalysisStatus.MATCHED)
                self.assertEqual(result.primary.rule_id, "DS-MATRIX-001")
                self.assertEqual(result.primary.confidence, ConfidenceLevel.HIGH)
                evidence = " ".join(result.primary.evidence)
                self.assertIn("内维不一致", evidence)
                self.assertNotIn("内维相容", evidence)

    def test_vector_matrix_uses_right_penultimate_axis(self):
        self.assert_no_matrix(self.classify({"X": [32], "W": [32, 128]}))
        bad = self.classify({"X": [128], "W": [32, 128]})
        self.assertEqual(bad.status, AnalysisStatus.MATCHED)
        self.assertEqual(bad.primary.rule_id, "DS-MATRIX-001")

    def test_m1_numbered_line_preserves_matrix_evidence(self):
        shapes = {"x": [64, 128], "self.W2": [64, 10]}
        code = "out = torch.matmul(x, self.W2)"
        raw = self.classify(shapes, code=code)
        self.assertEqual(raw.status, AnalysisStatus.MATCHED)
        self.assertEqual(raw.primary.rule_id, "DS-MATRIX-001")
        for prefix in ("15: ", "  15:\t", "15:"):
            with self.subTest(prefix=prefix):
                numbered = self.classify(shapes, code=prefix + code)
                self.assertEqual(numbered.primary, raw.primary)
        self.assert_no_matrix(self.classify(shapes, code="15: # " + code))
        self.assert_no_matrix(self.classify(shapes, code=f'15: print("{code}")'))

    def test_wrong_direction_is_flagged(self):
        result = self.classify({"X": [32, 128], "W": [128, 64]}, code="Y = W @ X")
        self.assertEqual(result.primary.rule_id, "DS-MATRIX-001")
        self.assertEqual(result.primary.status, "matched")

    def test_error_line_marker_scopes_matrix_analysis(self):
        result = self.classify(
            {"A": [9, 9], "B": [8, 8], "X": [32, 128], "W": [64, 128]},
            code="      1: Z = A @ B\n>>    2: Y = X @ W.T  # <-- Error",
        )
        self.assert_no_matrix(result)

    def test_real_trace_snapshot_legacy_shapes_and_error_marker(self):
        result = analyze_error({
            "error_type": "ValueError",
            "error_message": "矩阵乘法维度不匹配 (64,128) × (64,10)",
            "code_snippet": "  13: def forward(x, W):\n  14:     x = scale(x)\n"
                            ">> 15:     out = x @ W  # <-- Error\n  16:     return out",
            "tensor_summary": {
                "x": "ndarray(64, 128) · float32",
                "W": "ndarray(64, 10) · float32",
            },
        })
        self.assertEqual(result.primary.rule_id, "DS-MATRIX-001")
        self.assertEqual(result.primary.status, "matched")
        self.assertEqual(result.primary.confidence, "high")
        self.assertTrue(any("内维不一致" in item for item in result.primary.evidence))

    def test_numpy_core_dimension_message_without_weight_shape(self):
        result = assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "matmul: Input operand 1 has a mismatch in its core dimension 0, "
                             "with gufunc signature (n?,k),(k,m?)->(n?,m?) (size 64 is different from 128)",
            "code_snippet": ">>    9:     out = x @ w  # <-- Error",
            "tensor_summary": {"x": "ndarray(shape=[64, 128], dtype=float32)"},
        }, "DS-MATRIX-001", confidence={"high"})
        self.assertNotIn("DS-TENSOR-002", {item.rule_id for item in result.candidates})

    def test_missing_transpose_is_flagged(self):
        result = self.classify({"X": [32, 128], "W": [64, 128]}, code="Y = X @ W")
        self.assertEqual(result.primary.rule_id, "DS-MATRIX-001")
        self.assertEqual(result.primary.status, "matched")

    def test_actual_operation_mismatch_without_message_is_flagged(self):
        result = self.classify({"X": [32, 128], "W": [64, 10]})
        self.assertEqual(result.primary.rule_id, "DS-MATRIX-001")
        self.assertEqual(result.primary.status, "matched")
        self.assertEqual(result.primary.confidence, "medium")
        self.assertTrue(any("内维不一致" in item for item in result.primary.evidence))

    def test_true_mismatch_with_message_stays_matrix(self):
        result = assert_primary(self, {
            "error_type": "RuntimeError",
            "error_message": "mat1 and mat2 shapes cannot be multiplied (32x128 and 64x10)",
            "code_snippet": "Y = X @ W",
            "tensor_summary": {
                "X": "ndarray(shape=[32, 128], dtype=float32)",
                "W": "ndarray(shape=[64, 10], dtype=float32)",
            },
        }, "DS-MATRIX-001", confidence={"high"})
        self.assertNotIn("DS-TENSOR-002", {item.rule_id for item in result.candidates})

    def test_legal_operation_contradicting_message_is_not_forced_to_matrix(self):
        result = self.classify(
            {"X": [32, 128], "W": [128, 64]},
            message="mat1 and mat2 shapes cannot be multiplied (32x128 and 64x10)",
        )
        self.assert_no_matrix(result)
        self.assertEqual(result.status, AnalysisStatus.NEEDS_MORE_EVIDENCE)


class AccuracyUnitRegressionTests(unittest.TestCase):
    """复审问题 4：准确率小数、百分数、百分号字符串与单位混用的保守处理。"""

    def test_accuracy_gap_inclusive_boundary(self):
        for train, val, expected in (
            (90, 80.01, False), (90, 80, True), (90, 79.99, True),
            (0.95, 0.85, True), ("90%", "80%", True), ("90%", "80.01%", False),
        ):
            with self.subTest(train=train, val=val):
                result = analyze_error({"metrics": {"train_acc": train, "val_acc": val}})
                self.assertEqual(result.status == AnalysisStatus.SUSPECTED, expected)

    def test_integer_percent_values_do_not_trigger(self):
        result = analyze_error({"metrics": {"train_acc": 95, "val_acc": 94}})
        self.assertNotEqual(result.status, "suspected")
        self.assertEqual(result.status, AnalysisStatus.UNKNOWN)
        self.assertNotIn("DS-OVERFIT-017", {item.rule_id for item in result.candidates})

    def test_percent_values_with_large_gap_trigger(self):
        result = analyze_error({"metrics": {"train_acc": 97, "val_acc": 64}})
        self.assertEqual(result.status, AnalysisStatus.SUSPECTED)
        self.assertEqual(result.primary.rule_id, "DS-OVERFIT-017")
        self.assertEqual(result.primary.confidence, "medium")
        joined = " ".join(result.primary.evidence)
        self.assertIn("0.33", joined)

    def test_percent_sign_strings_are_normalized(self):
        close = analyze_error({"metrics": {"train_acc": "95%", "val_acc": "94%"}})
        self.assertNotEqual(close.status, "suspected")
        wide = analyze_error({"metrics": {"train_acc": "97%", "val_acc": "64%"}})
        self.assertEqual(wide.status, AnalysisStatus.SUSPECTED)
        self.assertEqual(wide.primary.rule_id, "DS-OVERFIT-017")

    def test_numeric_strings_and_fractions_are_normalized(self):
        wide = analyze_error({"metrics": {"train_acc": "0.97", "val_acc": "0.64"}})
        self.assertEqual(wide.status, AnalysisStatus.SUSPECTED)
        wide_percent_strings = analyze_error({"metrics": {"train_acc": "97", "val_acc": "64"}})
        self.assertEqual(wide_percent_strings.status, AnalysisStatus.SUSPECTED)
        close = analyze_error({"metrics": {"train_acc": "0.95", "val_acc": "0.94"}})
        self.assertNotEqual(close.status, "suspected")

    def test_fraction_big_gap_is_preserved(self):
        result = analyze_error({"metrics": {"train_acc": 0.97, "val_acc": 0.64}})
        self.assertEqual(result.status, AnalysisStatus.SUSPECTED)
        self.assertEqual(result.primary.rule_id, "DS-OVERFIT-017")

    def test_mixed_accuracy_units_are_conservative(self):
        for metrics in (
            {"train_acc": 0.97, "val_acc": 64},
            {"train_acc": 97, "val_acc": 0.64},
            {"train_acc": "97%", "val_acc": "0.64"},
        ):
            with self.subTest(metrics=metrics):
                result = analyze_error({"metrics": metrics})
                self.assertNotEqual(result.status, "suspected")
                self.assertNotIn("DS-OVERFIT-017", {item.rule_id for item in result.candidates})

    def test_unparseable_or_out_of_range_accuracy_is_ignored(self):
        for metrics in (
            {"train_acc": "high", "val_acc": "low"},
            {"train_acc": 150, "val_acc": 20},
            {"train_acc": -0.5, "val_acc": 0.2},
        ):
            with self.subTest(metrics=metrics):
                result = analyze_error({"metrics": metrics})
                self.assertNotEqual(result.status, "suspected")

    def test_precomputed_accuracy_gap_matches_paired_boundary(self):
        for val, expected in ((0.8001, False), (0.8, True), (0.7999, True)):
            paired = analyze_error({"metrics": {"train_acc": 0.9, "val_acc": val}})
            self.assertEqual(paired.status == AnalysisStatus.SUSPECTED, expected)
            gap = 0.9 - val
            for raw in (gap, str(gap), gap * 100, f"{gap * 100}%", f"{gap * 100}％"):
                with self.subTest(gap=raw):
                    direct = analyze_error({"metrics": {"train_val_acc_gap": raw}})
                    self.assertEqual(direct.status, paired.status)
                    if expected:
                        self.assertEqual(direct.primary.rule_id, "DS-OVERFIT-017")
                        self.assertNotEqual(direct.primary.confidence, ConfidenceLevel.HIGH)

    def test_accuracy_gap_metric_units_are_normalized(self):
        for gap in (0.21, 21, "21%"):
            with self.subTest(gap=gap):
                result = analyze_error({"metrics": {"train_val_acc_gap": gap}})
                self.assertEqual(result.status, AnalysisStatus.SUSPECTED)
                self.assertEqual(result.primary.rule_id, "DS-OVERFIT-017")
        close = analyze_error({"metrics": {"train_val_acc_gap": 1}})
        self.assertNotEqual(close.status, "suspected")

    def test_accuracy_scale_does_not_affect_loss_ratio_rule(self):
        result = analyze_error({
            "metrics": {"train_loss": 0.10, "val_loss": 0.30, "train_acc": 95, "val_acc": 94},
        })
        self.assertEqual(result.status, AnalysisStatus.SUSPECTED)
        self.assertTrue(any("验证损失" in item for item in result.primary.evidence))


class MultiCandidateTests(unittest.TestCase):
    def test_oom_and_gradient_can_both_be_reported(self):
        result = analyze_error({
            "error_type": "RuntimeError", "error_message": "CUDA out of memory",
            "metrics": {"grad_norm": 1e5},
        })
        self.assertEqual(result.status, AnalysisStatus.MATCHED)
        self.assertEqual(result.primary.rule_id, "DS-CUDA-013")
        self.assertGreaterEqual(len(result.candidates), 2)
        gradient = next(item for item in result.candidates if item.rule_id == "DS-GRAD-018")
        self.assertEqual(gradient.status, RuleStatus.SUSPECTED)
        self.assertNotEqual(gradient.confidence, ConfidenceLevel.HIGH)

    def test_leakage_and_overfit_can_both_be_suspected(self):
        result = analyze_error({
            "error_type": "ValueError", "error_message": "training failed",
            "notes": ["数据泄露", "过拟合"],
            "tensor_summary": {"train_acc": 0.99, "val_acc": 0.6},
            "code_snippet": "X_scaled = StandardScaler().fit_transform(X)\nX_train, X_test, y_train, y_test = train_test_split(X_scaled, y)",
        })
        self.assertEqual(result.status, AnalysisStatus.SUSPECTED)
        self.assertGreaterEqual(len(result.candidates), 2)
        self.assertTrue({"DS-LEAK-016", "DS-OVERFIT-017"}.issubset({item.rule_id for item in result.candidates}))
        for item in result.candidates:
            self.assertNotEqual(item.status, RuleStatus.MATCHED)
            self.assertNotEqual(item.confidence, ConfidenceLevel.HIGH)


class CommonPhraseVariantTests(unittest.TestCase):
    """覆盖常见库/教材里与代表例不同、但语义相同的报错措辞。"""

    def test_axis_out_of_bounds_is_index(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "axis 1 is out of bounds for array of dimension 2",
        }, "DS-INDEX-003", confidence={"high"})

    def test_expanded_size_is_tensor_shape(self):
        result = assert_primary(self, {
            "error_type": "RuntimeError",
            "error_message": "The expanded size of the tensor (64) must match the existing size (10) at non-singleton dimension 1",
        }, "DS-TENSOR-002", confidence={"high"})
        self.assertNotIn("DS-BCAST-011", {item.rule_id for item in result.candidates})

    def test_contains_infinity_is_null(self):
        result = assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "Input X contains infinity or a value too large for dtype('float64')",
        }, "DS-NULL-005", confidence={"high"})
        self.assertNotIn("DS-DTYPE-004", {item.rule_id for item in result.candidates})

    def test_could_not_broadcast_input_array(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "could not broadcast input array from shape (3,4) into shape (2,4)",
        }, "DS-BCAST-011", confidence={"high"})

    def test_feature_count_mismatch_is_split(self):
        result = assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "X has 10 features, but StandardScaler is expecting 8 features as input",
        }, "DS-SPLIT-019", confidence={"high"})
        self.assertNotIn("DS-TENSOR-002", {item.rule_id for item in result.candidates})

    def test_x_y_sample_count_phrase_is_split(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "y has 100 samples, X has 90 samples",
        }, "DS-SPLIT-019", confidence={"high"})

    def test_unknown_label_type_is_label(self):
        assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "Unknown label type: 'continuous'",
        }, "DS-LABEL-020", confidence={"high"})

    def test_y_1d_without_encoder_is_tensor_shape(self):
        result = assert_primary(self, {
            "error_type": "ValueError",
            "error_message": "y should be a 1d array, got an array of shape (100, 3) instead",
        }, "DS-TENSOR-002", confidence={"high"})
        self.assertNotIn("DS-LABEL-020", {item.rule_id for item in result.candidates})

    def test_cublas_alloc_failure_is_cuda(self):
        assert_primary(self, {
            "error_type": "RuntimeError",
            "error_message": "CUDA error: CUBLAS_STATUS_ALLOC_FAILED",
        }, "DS-CUDA-013", confidence={"high"})


class ContextInsufficientTests(unittest.TestCase):
    def test_vague_shape_message_needs_more_evidence(self):
        result = assert_primary(self, {
            "error_type": "ValueError", "error_message": "形状不匹配",
        }, "DS-TENSOR-002", status="needs_more_evidence", confidence={"insufficient"})
        self.assertTrue(result.primary.required_context)
        self.assertEqual(result.status, AnalysisStatus.NEEDS_MORE_EVIDENCE)

    def test_vague_dimension_with_matrix_code_needs_more_evidence(self):
        assert_primary(self, {
            "error_type": "ValueError", "error_message": "维度不匹配", "code_snippet": "out = x @ W",
        }, "DS-MATRIX-001", status="needs_more_evidence", confidence={"insufficient"})

    def test_vague_shape_in_english_needs_more_evidence(self):
        result = assert_primary(self, {
            "error_type": "ValueError", "error_message": "shape mismatch",
        }, "DS-TENSOR-002", status="needs_more_evidence", confidence={"insufficient"})
        self.assertTrue(result.primary.evidence)

    def test_risk_hints_without_extra_evidence_are_never_matched(self):
        cases = [
            ("DS-LEAK-016", {"error_type": "ValueError", "error_message": "data leakage"}),
            ("DS-OVERFIT-017", {"error_type": "ValueError", "error_message": "overfitting"}),
            ("DS-GRAD-018", {"error_type": "RuntimeError", "error_message": "梯度爆炸"}),
        ]
        for rule_id, context in cases:
            with self.subTest(rule=rule_id):
                result = assert_primary(self, context, rule_id, status="needs_more_evidence",
                                        confidence={"insufficient"})
                self.assertNotEqual(result.primary.status, RuleStatus.MATCHED)
                self.assertNotEqual(result.primary.confidence, ConfidenceLevel.HIGH)


class NormalCodeAndUnknownTests(unittest.TestCase):
    def test_unknown_error_returns_explicit_unknown(self):
        result = analyze_error({
            "error_type": "ValueError", "error_message": "invalid literal for int() with base 10: 'abc'",
            "code_snippet": "int('abc')",
        })
        self.assertEqual(result.status, AnalysisStatus.UNKNOWN)
        self.assertIsNone(result.primary)
        self.assertEqual(result.candidates, [])
        self.assertTrue(result.unknown_reason)
        self.assertEqual(result.suggested_checks, [
            "补充完整异常类型、错误消息与报错行代码后重试",
            "若涉及数组/张量运算，请提供相关变量的 shape 与 dtype 摘要",
            "若怀疑数据泄露、过拟合或梯度爆炸，请提供数据划分顺序、训练/验证指标或梯度范数等额外证据",
        ])
        dumped = json.dumps(result.model_dump(), ensure_ascii=False)
        self.assertIn('"status": "unknown"', dumped)

    def test_benign_errors_are_unknown(self):
        for context in (
            {"error_type": "FileNotFoundError", "error_message": "No such file or directory: 'data.csv'"},
            {"error_type": "RuntimeError", "error_message": "loss of connection"},
            {"error_type": "ValueError", "error_message": "invalid literal for int() with base 10: 'x'"},
            {"error_type": "", "error_message": ""},
        ):
            with self.subTest(context=context):
                self.assertEqual(analyze_error(context).status, AnalysisStatus.UNKNOWN)

    def test_normal_training_code_is_not_flagged_as_risk(self):
        result = analyze_error({
            "error_type": "", "error_message": "",
            "code_snippet": "X_train, X_test, y_train, y_test = train_test_split(X, y)\n"
                            "scaler = StandardScaler().fit(X_train)\n"
                            "X_train_s = scaler.transform(X_train)\nX_test_s = scaler.transform(X_test)\n"
                            "model.fit(X_train_s, y_train)",
            "tensor_summary": {
                "X_train": "ndarray(shape=[80, 10], dtype=float64)",
                "X_test": "ndarray(shape=[20, 10], dtype=float64)",
                "y_train": "Series(len=80, dtype=int64)",
                "y_test": "Series(len=20, dtype=int64)",
            },
            "metrics": {"train_acc": 0.95, "val_acc": 0.93, "train_loss": 0.11, "val_loss": 0.13, "grad_norm": 0.8},
        })
        self.assertEqual(result.status, AnalysisStatus.UNKNOWN)
        self.assertEqual(result.candidates, [])

    def test_normal_error_without_risk_context_is_not_flagged_for_risk(self):
        result = analyze_error({
            "error_type": "ValueError", "error_message": "some application specific validation failed",
            "code_snippet": "if not value:\n    raise ValueError('invalid value')",
            "metrics": {"grad_norm": 0.5, "train_acc": 0.95, "val_acc": 0.93},
        })
        self.assertEqual(result.status, AnalysisStatus.UNKNOWN)

    def test_code_is_never_executed(self):
        result = analyze_error({
            "error_type": "ValueError", "error_message": "bad", "code_snippet": "raise SystemExit(99)\nimport os\nos.system('echo should-not-run')",
        })
        # 规则库只做字符串匹配；若执行了代码会抛 SystemExit 或产生副作用。
        self.assertIn(result.status, set(AnalysisStatus))
        self.assertNotIn("DS-MATRIX-001", {item.rule_id for item in result.candidates})


class ContextAndSerializationTests(unittest.TestCase):
    def test_error_context_from_mapping_and_trace_object(self):
        class FakeTrace:
            error_type = "NameError"
            error_message = "name 'x' is not defined"
            code_snippet = "y = x + 1"
            tensor_summary = {}
            metrics = {}
            notes = []

        from_trace = ErrorContext.from_trace(FakeTrace())
        self.assertEqual(from_trace.error_type, "NameError")
        self.assertEqual(analyze_error(FakeTrace()).primary.rule_id, "DS-NAME-007")
        mapped = analyze_error({"error_type": "NameError", "error_message": "name 'x' is not defined",
                                "ignored_extra": 1})
        self.assertEqual(mapped.primary.rule_id, "DS-NAME-007")

    def test_string_encoded_tensor_summary_and_notes_are_accepted(self):
        result = analyze_error({
            "error_type": "KeyError", "error_message": "'price'", "code_snippet": "df['price']",
            "tensor_summary": json.dumps({"df": "DataFrame(shape=[100, 5], columns=['age', 'name'])"}),
            "notes": "列名缺失",
        })
        self.assertEqual(result.primary.rule_id, "DS-PANDAS-010")

    def test_analysis_does_not_mutate_input(self):
        context = {
            "error_type": "RuntimeError", "error_message": "CUDA out of memory",
            "tensor_summary": {"x": "Tensor(shape=[64, 128], dtype=float32)"},
            "metrics": {"grad_norm": 1e5, "history": [1, 2, 3]},
            "notes": ["note"],
        }
        snapshot = copy.deepcopy(context)
        analyze_error(context)
        self.assertEqual(context, snapshot)
        model = ErrorContext.model_validate(context)
        model_snapshot = copy.deepcopy(model)
        analyze_error(model)
        self.assertEqual(model, model_snapshot)

    def test_analysis_is_deterministic_and_json_serializable(self):
        context = {
            "error_type": "RuntimeError", "error_message": "CUDA out of memory",
            "metrics": {"grad_norm": 1e5}, "notes": ["梯度爆炸"],
        }
        first = analyze_error(context)
        second = analyze_error(context)
        self.assertEqual(first.model_dump(), second.model_dump())
        encoded = json.dumps(first.model_dump(), ensure_ascii=False)
        self.assertIn('"status": "matched"', encoded)
        self.assertIn("DS-CUDA-013", encoded)

    def test_evidence_comes_from_actual_context(self):
        result = analyze_error({
            "error_type": "ValueError", "error_message": "shapes (64,128) and (64,10) not aligned",
            "tensor_summary": {"X": "ndarray(shape=[64, 128], dtype=float32)"},
        })
        joined = " ".join(result.primary.evidence)
        self.assertIn("64", joined)
        self.assertIn("128", joined)
        self.assertIn("10", joined)

    def test_risk_results_never_use_high_confidence_or_numeric_probability(self):
        cases = [
            {"error_type": "ValueError", "error_message": "data leakage", "notes": ["数据泄露"]},
            {"error_type": "ValueError", "error_message": "x", "metrics": {"train_acc": 0.99, "val_acc": 0.7}},
            {"error_type": "RuntimeError", "error_message": "x", "metrics": {"grad_norm": 1e5}},
        ]
        for context in cases:
            with self.subTest(context=context):
                result = analyze_error(context)
                for item in result.candidates:
                    if item.rule_id in {"DS-LEAK-016", "DS-OVERFIT-017", "DS-GRAD-018"}:
                        self.assertIn(item.status, {RuleStatus.SUSPECTED, RuleStatus.NEEDS_MORE_EVIDENCE})
                        self.assertIn(item.confidence, {"low", "medium", "insufficient"})
                        self.assertNotIsInstance(item.confidence, (int, float))


if __name__ == "__main__":
    unittest.main(verbosity=2)
