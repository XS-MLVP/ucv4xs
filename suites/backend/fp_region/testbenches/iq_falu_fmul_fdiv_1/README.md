# iq_falu_fmul_fdiv_1

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `iq_falu_fmul_fdiv_1` | `IssueQueueFaluFmulFdiv_1` | `IssueQueueFaluFmulFdiv_1Dut` |

## 工作入口

- 设计规格：[docs/spec/design/iq_falu_fmul_fdiv_1.md](../../docs/spec/design/iq_falu_fmul_fdiv_1.md)
- 验证合同与计划：[docs/spec/verification/iq_falu_fmul_fdiv_1.md](../../docs/spec/verification/iq_falu_fmul_fdiv_1.md)
- 公开环境：[testbenches/iq_falu_fmul_fdiv_1/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/iq_falu_fmul_fdiv_1/tests](tests)
- 实现职责：[testbenches/iq_falu_fmul_fdiv_1/transactions.py](transactions.py) · [testbenches/iq_falu_fmul_fdiv_1/checker.py](checker.py) · [testbenches/iq_falu_fmul_fdiv_1/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info fp_region --dut iq_falu_fmul_fdiv_1
./scripts/ucv run fp_region --dut iq_falu_fmul_fdiv_1 --collect-only --workers 1
./scripts/ucv run fp_region --dut iq_falu_fmul_fdiv_1 --workers 1 -- testbenches/iq_falu_fmul_fdiv_1/tests/test_iq_falu_fmul_fdiv_1_native_dut_smoke.py
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
