# prefetch_receiver

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `prefetch_receiver` | `PrefetchReceiver` | `PrefetchReceiverDut` |

## 工作入口

- 设计规格：[docs/spec/design/prefetch_receiver.md](../../docs/spec/design/prefetch_receiver.md)
- 验证合同与计划：[docs/spec/verification/prefetch_receiver.md](../../docs/spec/verification/prefetch_receiver.md)
- 公开环境：[testbenches/prefetch_receiver/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/prefetch_receiver/tests](tests)
- 实现职责：[testbenches/prefetch_receiver/transactions.py](transactions.py) · [testbenches/prefetch_receiver/model.py](model.py) · [testbenches/prefetch_receiver/checker.py](checker.py) · [testbenches/prefetch_receiver/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut prefetch_receiver
./scripts/ucv run l2 --dut prefetch_receiver --collect-only --workers 1
./scripts/ucv run l2 --dut prefetch_receiver --workers 1 -- testbenches/prefetch_receiver/tests/test_prefetch_receiver_api.py::test_concurrent_first_stable_windows
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
