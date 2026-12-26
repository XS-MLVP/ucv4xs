# ptwfilter_dtlb

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `ptwfilter_dtlb` | `PTWFilter_1` | `PtwFilterDtLbDut` |

## 工作入口

- 设计规格：[docs/spec/design/ptwfilter_dtlb.md](../../docs/spec/design/ptwfilter_dtlb.md)
- 验证合同与计划：[docs/spec/verification/ptwfilter_dtlb.md](../../docs/spec/verification/ptwfilter_dtlb.md)
- 公开环境：[testbenches/ptwfilter_dtlb/env/ucagent/__init__.py](env/ucagent/__init__.py)
- 用例与自检：[testbenches/ptwfilter_dtlb/tests](tests)
- 实现职责：[testbenches/ptwfilter_dtlb/transactions.py](transactions.py) · [testbenches/ptwfilter_dtlb/checker.py](checker.py) · [testbenches/ptwfilter_dtlb/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info mmu --dut ptwfilter_dtlb
./scripts/ucv run mmu --dut ptwfilter_dtlb --collect-only --workers 1
./scripts/ucv run mmu --dut ptwfilter_dtlb --workers 1 -- testbenches/ptwfilter_dtlb/tests/test_ptwfilter_dtlb_ucagent_api_basic.py::test_api_basic_mode0_level3_transaction
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
