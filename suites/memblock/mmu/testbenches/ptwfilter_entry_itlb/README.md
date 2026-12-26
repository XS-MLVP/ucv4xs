# ptwfilter_entry_itlb

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `ptwfilter_entry_itlb` | `PTWFilterEntry` | `PtwfilterEntryItlbDut` |

## 工作入口

- 设计规格：[docs/spec/design/ptwfilter_entry_itlb.md](../../docs/spec/design/ptwfilter_entry_itlb.md)
- 验证合同与计划：[docs/spec/verification/ptwfilter_entry_itlb.md](../../docs/spec/verification/ptwfilter_entry_itlb.md)
- 公开环境：[testbenches/ptwfilter_entry_itlb/env/ucagent/__init__.py](env/ucagent/__init__.py)
- 用例与自检：[testbenches/ptwfilter_entry_itlb/tests](tests)
- 实现职责：[testbenches/ptwfilter_entry_itlb/transactions.py](transactions.py) · [testbenches/ptwfilter_entry_itlb/model.py](model.py) · [testbenches/ptwfilter_entry_itlb/checker.py](checker.py) · [testbenches/ptwfilter_entry_itlb/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info mmu --dut ptwfilter_entry_itlb
./scripts/ucv run mmu --dut ptwfilter_entry_itlb --collect-only --workers 1
./scripts/ucv run mmu --dut ptwfilter_entry_itlb --workers 1 -- testbenches/ptwfilter_entry_itlb/tests/test_ptwfilter_entry_itlb_ucagent_basic_api.py::test_api_offer_walk_finish
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
