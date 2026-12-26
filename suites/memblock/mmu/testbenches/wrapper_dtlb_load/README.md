# wrapper_dtlb_load

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `wrapper_dtlb_load` | `TlbStorageWrapper_1` | `TlbStorageWrapperLoadDut` |

## 工作入口

- 设计规格：[docs/spec/design/wrapper_dtlb_load.md](../../docs/spec/design/wrapper_dtlb_load.md)
- 验证合同与计划：[docs/spec/verification/wrapper_dtlb_load.md](../../docs/spec/verification/wrapper_dtlb_load.md)
- 公开环境：[testbenches/wrapper_dtlb_load/env/ucagent/__init__.py](env/ucagent/__init__.py)
- 用例与自检：[testbenches/wrapper_dtlb_load/tests](tests)
- 实现职责：[testbenches/wrapper_dtlb_load/transactions.py](transactions.py) · [testbenches/wrapper_dtlb_load/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info mmu --dut wrapper_dtlb_load
./scripts/ucv run mmu --dut wrapper_dtlb_load --collect-only --workers 1
./scripts/ucv run mmu --dut wrapper_dtlb_load --workers 1 -- testbenches/wrapper_dtlb_load/tests/test_wrapper_dtlb_load_ucagent_api_functional.py::test_api_cold_perport_read_misses
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
