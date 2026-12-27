# connect_variant

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `connect_variant` | `NewPipelineConnectPipe` | `NewPipelineConnectPipeDut` |

## 工作入口

- 设计规格：[docs/spec/design/connect_variant.md](../../docs/spec/design/connect_variant.md)
- 验证合同与计划：[docs/spec/verification/connect_variant.md](../../docs/spec/verification/connect_variant.md)
- 公开环境：[testbenches/connect_variant/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/connect_variant/tests](tests)
- 实现职责：[testbenches/connect_variant/transactions.py](transactions.py) · [testbenches/connect_variant/model.py](model.py) · [testbenches/connect_variant/checker.py](checker.py) · [testbenches/connect_variant/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info int_region --dut connect_variant
./scripts/ucv run int_region --dut connect_variant --collect-only --workers 1
./scripts/ucv run int_region --dut connect_variant --workers 1 -- testbenches/connect_variant/tests/test_controls.py::test_controls
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
