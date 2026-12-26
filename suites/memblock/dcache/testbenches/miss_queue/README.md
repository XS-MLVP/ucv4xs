# miss_queue

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `miss_queue` | `MissQueue` | `MissQueueDut` |

## 工作入口

- 设计规格：[docs/spec/design/functional-points-miss-queue.md](../../docs/spec/design/functional-points-miss-queue.md) · [docs/spec/design/README.md](../../docs/spec/design/README.md) · [docs/spec/design/miss_queue-ucagent.md](../../docs/spec/design/miss_queue-ucagent.md)
- 验证合同与计划：[docs/spec/verification/README.md](../../docs/spec/verification/README.md) · [docs/spec/verification/evidence/miss-queue-20261025.md](../../docs/spec/verification/evidence/miss-queue-20261025.md) · [docs/spec/verification/miss_queue-ucagent.md](../../docs/spec/verification/miss_queue-ucagent.md)
- 公开环境：[testbenches/miss_queue/env/__init__.py](env/__init__.py) · [testbenches/miss_queue/env/ucagent/__init__.py](env/ucagent/__init__.py)
- 用例与自检：[testbenches/miss_queue/tests](tests)
- 实现职责：[testbenches/miss_queue/coverage](coverage)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info dcache --dut miss_queue
./scripts/ucv run dcache --dut miss_queue --collect-only --workers 1
./scripts/ucv run dcache --dut miss_queue --workers 1
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
