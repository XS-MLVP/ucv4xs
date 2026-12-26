# tlbfa_dtlb_prefetch

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `tlbfa_dtlb_prefetch` | `TLBFA_3` | `TlbfaPrefetchDut` |

## 工作入口

- 设计规格：[docs/spec/design/tlbfa_dtlb_prefetch.md](../../docs/spec/design/tlbfa_dtlb_prefetch.md)
- 验证合同与计划：[docs/spec/verification/tlbfa_dtlb_prefetch.md](../../docs/spec/verification/tlbfa_dtlb_prefetch.md)
- 公开环境：[testbenches/tlbfa_dtlb_prefetch/env/ucagent/__init__.py](env/ucagent/__init__.py)
- 用例与自检：[testbenches/tlbfa_dtlb_prefetch/tests](tests)
- 实现职责：[testbenches/tlbfa_dtlb_prefetch/transactions.py](transactions.py) · [testbenches/tlbfa_dtlb_prefetch/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info mmu --dut tlbfa_dtlb_prefetch
./scripts/ucv run mmu --dut tlbfa_dtlb_prefetch --collect-only --workers 1
./scripts/ucv run mmu --dut tlbfa_dtlb_prefetch --workers 1 -- testbenches/tlbfa_dtlb_prefetch/tests/test_tlbfa_dtlb_prefetch_ucagent_api_basic.py::test_api_cold_empty_read_miss
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
