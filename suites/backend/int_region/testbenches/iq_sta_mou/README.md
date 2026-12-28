# iq_sta_mou

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `iq_sta_mou` | `IssueQueueStaMou` | `IssueQueueStaMouDut` |

## 工作入口

- 设计规格：[docs/spec/design/iq_sta_mou.md](../../docs/spec/design/iq_sta_mou.md)
- 验证合同与计划：[docs/spec/verification/iq_sta_mou.md](../../docs/spec/verification/iq_sta_mou.md)
- 公开环境：[testbenches/iq_sta_mou/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/iq_sta_mou/tests](tests)
- 实现职责：[testbenches/iq_sta_mou/transactions.py](transactions.py) · [testbenches/iq_sta_mou/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info int_region --dut iq_sta_mou
./scripts/ucv run int_region --dut iq_sta_mou --collect-only --workers 1
./scripts/ucv run int_region --dut iq_sta_mou --workers 1 -- testbenches/iq_sta_mou/tests/test_basic_api.py::test_single_enqueue_dequeue_api
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
