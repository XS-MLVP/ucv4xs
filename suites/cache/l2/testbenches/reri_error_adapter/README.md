# reri_error_adapter

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `reri_error_adapter` | `TLRERIErrorAdapter` | `TLRERIErrorAdapterDut` |

## 工作入口

- 设计规格：[docs/spec/design/reri_error_adapter.md](../../docs/spec/design/reri_error_adapter.md)
- 验证合同与计划：[docs/spec/verification/reri_error_adapter.md](../../docs/spec/verification/reri_error_adapter.md)
- 公开环境：[testbenches/reri_error_adapter/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/reri_error_adapter/tests](tests)
- 实现职责：[testbenches/reri_error_adapter/transactions.py](transactions.py) · [testbenches/reri_error_adapter/model.py](model.py) · [testbenches/reri_error_adapter/checker.py](checker.py) · [testbenches/reri_error_adapter/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut reri_error_adapter
./scripts/ucv run l2 --dut reri_error_adapter --collect-only --workers 1
./scripts/ucv run l2 --dut reri_error_adapter --workers 1 -- testbenches/reri_error_adapter/tests/test_basic_api.py::test_basic_read_checks_acceptance_and_first_response
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
