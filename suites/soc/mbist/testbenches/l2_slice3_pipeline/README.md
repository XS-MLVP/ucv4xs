# l2_slice3_pipeline

- [Design specification](../../docs/spec/design/l2_slice3_pipeline.md)
- [Verification specification](../../docs/spec/verification/l2_slice3_pipeline.md)
- [Source manifest](../../manifest/l2_slice3_pipeline-ucagent.json)

`./scripts/ucv run mbist --dut l2_slice3_pipeline --workers 1 --seed 1 --require-unified-baseline`

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `l2_slice3_pipeline` | `L2Slice_3` | `L2Slice_3Dut` |

## 工作入口

- 设计规格：[docs/spec/design/l2_slice3_pipeline.md](../../docs/spec/design/l2_slice3_pipeline.md)
- 验证合同与计划：[docs/spec/verification/l2_slice3_pipeline.md](../../docs/spec/verification/l2_slice3_pipeline.md)
- 公开环境：[testbenches/l2_slice3_pipeline/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/l2_slice3_pipeline/tests](tests)
- 实现职责：[testbenches/l2_slice3_pipeline/transactions.py](transactions.py) · [testbenches/l2_slice3_pipeline/model.py](model.py) · [testbenches/l2_slice3_pipeline/checker.py](checker.py) · [testbenches/l2_slice3_pipeline/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info mbist --dut l2_slice3_pipeline
./scripts/ucv run mbist --dut l2_slice3_pipeline --collect-only --workers 1
./scripts/ucv run mbist --dut l2_slice3_pipeline --workers 1 -- testbenches/l2_slice3_pipeline/tests/test_active_scenarios.py::test_ack_live_complete_truth_table_with_withdrawal_and_wait_controls
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
