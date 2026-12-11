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
./scripts/ucv run l2 --dut queue --workers 1 -- testbenches/queue/tests/test_queue_smoke.py::test_smoke
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->

## 当前验收

2026-12-09，UCAgent task88 已完成 39/39 阶段并由 Master 接受，原签名完整选择为
74 PASS。仓库按 schema2 保留全部原节点并增加一个公开事务 smoke；受管 build + smoke
通过，`results/queue-task88-integration-final-20261209` 重新执行为 75 PASS。任务来源、
构建身份、运行哈希、覆盖处置、缺失波形和未确认合同见
[来源与验收索引](../../manifest/queue-ucagent-v2.json)。这些结果证明当前叶级接入和所选
回归通过，不关闭父级策略、合法编码、复位/RAM 物理语义和系统签核，语义结论仍为
`INCOMPLETE`。
