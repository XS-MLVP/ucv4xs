# sink_a

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `sink_a` | `SinkA` | `SinkADut` |

## 工作入口

- 设计规格：[docs/spec/design/sink_a.md](../../docs/spec/design/sink_a.md)
- 验证合同与计划：[docs/spec/verification/sink_a.md](../../docs/spec/verification/sink_a.md)
- 公开环境：[testbenches/sink_a/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/sink_a/tests](tests)
- 实现职责：[testbenches/sink_a/transactions.py](transactions.py) · [testbenches/sink_a/model.py](model.py) · [testbenches/sink_a/checker.py](checker.py) · [testbenches/sink_a/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut sink_a
./scripts/ucv run l2 --dut sink_a --collect-only --workers 1
./scripts/ucv run l2 --dut sink_a --workers 1 -- testbenches/sink_a/tests/test_api.py::test_dual_valid_accepts_only_a_and_returns_first_a_response
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
