# issue_queue

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `iq_falu_fmul_fcvt_fcmp` | `IssueQueueFaluFmulFcvtFcmp` | `IssueQueueDut` |

## 工作入口

- 设计规格：[docs/spec/design/iq_falu_fmul_fcvt_fcmp.md](../../docs/spec/design/iq_falu_fmul_fcvt_fcmp.md)
- 验证合同与计划：[docs/spec/verification/iq_falu_fmul_fcvt_fcmp.md](../../docs/spec/verification/iq_falu_fmul_fcvt_fcmp.md)
- 公开环境：[testbenches/iq_falu_fmul_fcvt_fcmp/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/iq_falu_fmul_fcvt_fcmp/tests](tests)
- 实现职责：[testbenches/iq_falu_fmul_fcvt_fcmp/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info fp_region --dut iq_falu_fmul_fcvt_fcmp
./scripts/ucv run fp_region --dut iq_falu_fmul_fcvt_fcmp --collect-only --workers 1
./scripts/ucv run fp_region --dut iq_falu_fmul_fcvt_fcmp --workers 1 -- testbenches/iq_falu_fmul_fcvt_fcmp/tests/test_iq_falu_fmul_fcvt_fcmp_basic_api.py
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
