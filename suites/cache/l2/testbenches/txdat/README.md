# txdat

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `txdat` | `TXDAT` | `TxdatDut` |

## 工作入口

- 设计规格：[docs/spec/design/txdat.md](../../docs/spec/design/txdat.md)
- 验证合同与计划：[docs/spec/verification/txdat.md](../../docs/spec/verification/txdat.md)
- 公开环境：[testbenches/txdat/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/txdat/tests](tests)
- 实现职责：[testbenches/txdat/model.py](model.py) · [testbenches/txdat/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut txdat
./scripts/ucv run l2 --dut txdat --collect-only --workers 1
./scripts/ucv run l2 --dut txdat --workers 1 -- testbenches/txdat/tests/test_transaction_api.py::test_api_concurrent_accept_and_deliver
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
