# iq_ldu

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `iq_ldu` | `IssueQueueLdu` | `IssueQueueLduDut` |

## 工作入口

- 设计规格：[docs/spec/design/iq_ldu.md](../../docs/spec/design/iq_ldu.md)
- 验证合同与计划：[docs/spec/verification/iq_ldu.md](../../docs/spec/verification/iq_ldu.md)
- 公开环境：[testbenches/iq_ldu/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/iq_ldu/tests](tests)
- 实现职责：[testbenches/iq_ldu/transactions.py](transactions.py) · [testbenches/iq_ldu/model.py](model.py) · [testbenches/iq_ldu/checker.py](checker.py) · [testbenches/iq_ldu/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info int_region --dut iq_ldu
./scripts/ucv run int_region --dut iq_ldu --collect-only --workers 1
./scripts/ucv run int_region --dut iq_ldu --workers 1 -- testbenches/iq_ldu/tests/test_basic.py::test_single_uop_roundtrip
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
