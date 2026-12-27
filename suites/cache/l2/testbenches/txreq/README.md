# txreq

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `txreq` | `TXREQ` | `TxreqDut` |

## 工作入口

- 设计规格：[docs/spec/design/txreq.md](../../docs/spec/design/txreq.md)
- 验证合同与计划：[docs/spec/verification/txreq.md](../../docs/spec/verification/txreq.md)
- 公开环境：[testbenches/txreq/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/txreq/tests](tests)
- 实现职责：[testbenches/txreq/transactions.py](transactions.py) · [testbenches/txreq/model.py](model.py) · [testbenches/txreq/checker.py](checker.py) · [testbenches/txreq/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut txreq
./scripts/ucv run l2 --dut txreq --collect-only --workers 1
./scripts/ucv run l2 --dut txreq --workers 1 -- testbenches/txreq/tests/test_api.py::test_mshr_acceptance_and_backpressure
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
