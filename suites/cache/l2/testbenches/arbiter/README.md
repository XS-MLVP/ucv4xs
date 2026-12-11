# arbiter

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `arbiter` | `Arbiter16_CHIDAT` | `ArbiterDut` |

## 工作入口

- 设计规格：[docs/spec/design/arbiter.md](../../docs/spec/design/arbiter.md)
- 验证合同与计划：[docs/spec/verification/arbiter.md](../../docs/spec/verification/arbiter.md)
- 公开环境：[testbenches/arbiter/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/arbiter/tests](tests)
- 实现职责：[testbenches/arbiter/transactions.py](transactions.py) · [testbenches/arbiter/model.py](model.py) · [testbenches/arbiter/checker.py](checker.py) · [testbenches/arbiter/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut arbiter
./scripts/ucv run l2 --dut arbiter --collect-only --workers 1
./scripts/ucv run l2 --dut arbiter --workers 1 -- testbenches/arbiter/tests/test_arbiter_smoke.py::test_smoke
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->

任务来源、当前仓库完整运行和覆盖处置见[验收索引](../../manifest/arbiter-ucagent-v2.json)及[验证合同](../../docs/spec/verification/arbiter.md)。原任务中的设施误报、实际修正和外来析构对照均保留；叶级运行结果与独立生产合同及系统签核分别记录。
