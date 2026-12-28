# iq_std_moud

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `iq_std_moud` | `IssueQueueStdMoud` | `IssueQueueStdMoudDut` |

## 工作入口

- 设计规格：[docs/spec/design/iq_std_moud.md](../../docs/spec/design/iq_std_moud.md)
- 验证合同与计划：[docs/spec/verification/iq_std_moud.md](../../docs/spec/verification/iq_std_moud.md)
- 公开环境：[testbenches/iq_std_moud/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/iq_std_moud/tests](tests)
- 实现职责：[testbenches/iq_std_moud/transactions.py](transactions.py) · [testbenches/iq_std_moud/checker.py](checker.py) · [testbenches/iq_std_moud/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info int_region --dut iq_std_moud
./scripts/ucv run int_region --dut iq_std_moud --collect-only --workers 1
./scripts/ucv run int_region --dut iq_std_moud --workers 1 -- testbenches/iq_std_moud/tests/test_basic_api.py::test_basic_enq0_to_deq_transaction
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
