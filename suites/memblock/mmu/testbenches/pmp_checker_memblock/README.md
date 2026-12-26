# pmp_checker_memblock

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `pmp_checker_memblock` | `PMPChecker_9` | `PmpCheckerMemblockDut` |

## 工作入口

- 设计规格：[docs/spec/design/pmp_checker_memblock.md](../../docs/spec/design/pmp_checker_memblock.md)
- 验证合同与计划：[docs/spec/verification/pmp_checker_memblock.md](../../docs/spec/verification/pmp_checker_memblock.md)
- 公开环境：[testbenches/pmp_checker_memblock/env/ucagent/__init__.py](env/ucagent/__init__.py)
- 用例与自检：[testbenches/pmp_checker_memblock/tests](tests)
- 实现职责：[testbenches/pmp_checker_memblock/transactions.py](transactions.py) · [testbenches/pmp_checker_memblock/model.py](model.py) · [testbenches/pmp_checker_memblock/checker.py](checker.py) · [testbenches/pmp_checker_memblock/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info mmu --dut pmp_checker_memblock
./scripts/ucv run mmu --dut pmp_checker_memblock --collect-only --workers 1
./scripts/ucv run mmu --dut pmp_checker_memblock --workers 1 -- testbenches/pmp_checker_memblock/tests/test_pmp_checker_memblock_ucagent_basic_api_interface.py::test_public_transaction_lifecycle_fixed_answer_and_finish
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
