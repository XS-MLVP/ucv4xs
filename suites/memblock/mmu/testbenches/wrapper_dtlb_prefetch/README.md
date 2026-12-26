# wrapper_dtlb_prefetch

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `wrapper_dtlb_prefetch` | `TlbStorageWrapper_3` | `TlbStorageWrapperPrefetchDut` |

## 工作入口

- 设计规格：[docs/spec/design/wrapper_dtlb_prefetch.md](../../docs/spec/design/wrapper_dtlb_prefetch.md)
- 验证合同与计划：[docs/spec/verification/wrapper_dtlb_prefetch.md](../../docs/spec/verification/wrapper_dtlb_prefetch.md)
- 公开环境：[testbenches/wrapper_dtlb_prefetch/env/ucagent/__init__.py](env/ucagent/__init__.py)
- 用例与自检：[testbenches/wrapper_dtlb_prefetch/tests](tests)
- 实现职责：[testbenches/wrapper_dtlb_prefetch/transactions.py](transactions.py) · [testbenches/wrapper_dtlb_prefetch/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info mmu --dut wrapper_dtlb_prefetch
./scripts/ucv run mmu --dut wrapper_dtlb_prefetch --collect-only --workers 1
./scripts/ucv run mmu --dut wrapper_dtlb_prefetch --workers 1 -- testbenches/wrapper_dtlb_prefetch/tests/test_wrapper_dtlb_prefetch_ucagent_basic_api.py::test_basic_cold_query_api
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
