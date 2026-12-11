# txdat

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `txdat` | `TXDAT` | `TxdatDut` |

## 工作入口

- 设计规格：[docs/spec/design/txdat.md](../../docs/spec/design/txdat.md)
- 验证合同与计划：[docs/spec/verification/txdat.md](../../docs/spec/verification/txdat.md)
- 公开环境：[testbenches/txdat/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/txdat/tests](tests)
- 实现职责：[testbenches/txdat/transactions.py](transactions.py) · [testbenches/txdat/model.py](model.py) · [testbenches/txdat/checker.py](checker.py) · [testbenches/txdat/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut txdat
./scripts/ucv run l2 --dut txdat --collect-only --workers 1
./scripts/ucv run l2 --dut txdat --workers 1 -- testbenches/txdat/tests/test_txdat_smoke.py::test_smoke
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->

## 当前验证证据

2026-12-06，UCAgent task82 工作流正常完成，Master 为 succeeded/accepted。仓库重新构建和完整 seed 1 回归为116 PASS，保留原110节点，六个功能覆盖组100%；原生 branch60/60，line103/105、toggle7314/7328 的零点逐项绑定生成终止入口和固定常量位，经审阅有效覆盖均100%。[来源与验收索引](../../manifest/txdat-ucagent-v2.json)保存原签名、当前 build、节点映射、精确处置和历史失败。五项独立合同 OPEN 和生产/系统验收 INCOMPLETE 继续保留。
