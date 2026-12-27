# queue

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `queue` | `Queue4_PrefetchTrain` | `QueueDut` |

## 工作入口

- 设计规格：[docs/spec/design/queue.md](../../docs/spec/design/queue.md)
- 验证合同与计划：[docs/spec/verification/queue.md](../../docs/spec/verification/queue.md)
- 公开环境：[testbenches/queue/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/queue/tests](tests)
- 实现职责：[testbenches/queue/transactions.py](transactions.py) · [testbenches/queue/model.py](model.py) · [testbenches/queue/checker.py](checker.py) · [testbenches/queue/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut queue
./scripts/ucv run l2 --dut queue --collect-only --workers 1
./scripts/ucv run l2 --dut queue --workers 1 -- testbenches/queue/tests/test_queue_api.py::test_same_edge_offer_delivers_old_head
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
