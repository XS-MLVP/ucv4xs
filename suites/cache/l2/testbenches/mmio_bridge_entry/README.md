# mmio_bridge_entry

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `mmio_bridge_entry` | `MMIOBridgeEntry` | `MmioBridgeEntryDut` |

## 工作入口

- 设计规格：[docs/spec/design/mmio_bridge_entry.md](../../docs/spec/design/mmio_bridge_entry.md)
- 验证合同与计划：[docs/spec/verification/mmio_bridge_entry.md](../../docs/spec/verification/mmio_bridge_entry.md)
- 公开环境：[testbenches/mmio_bridge_entry/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/mmio_bridge_entry/tests](tests)
- 实现职责：[testbenches/mmio_bridge_entry/transactions.py](transactions.py) · [testbenches/mmio_bridge_entry/model.py](model.py) · [testbenches/mmio_bridge_entry/checker.py](checker.py) · [testbenches/mmio_bridge_entry/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut mmio_bridge_entry
./scripts/ucv run l2 --dut mmio_bridge_entry --collect-only --workers 1
./scripts/ucv run l2 --dut mmio_bridge_entry --workers 1 -- testbenches/mmio_bridge_entry/tests/test_mmio_bridge_entry_smoke.py::test_smoke
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->

## 当前验证证据

2026-12-07，UCAgent task77 工作流由 Master 正常完成并接受。仓库独立重建后的完整 seed 1 回归为 184 PASS，原任务 181 个节点及判定全部保留；8 个功能覆盖组均为 100%，原生 line 102/104 的两个零点为生成 wrapper 的 DPI 终止入口，branch 28/28，toggle 4993/5462（91.41%），达到 line99/branch99/toggle90 目标。原始 toggle 零点继续保留，未声明为 100%。

[来源与验收索引](../../manifest/mmio-bridge-entry-ucagent-v2.json)保存 Master 接受状态、原签名、仓库 build、节点映射、覆盖原始计数和精确处置；[设计规格](../../docs/spec/design/mmio_bridge_entry.md)与[验证规格](../../docs/spec/verification/mmio_bridge_entry.md)保留合同和场景边界。该结果证明当前叶级 schema2 集成、回归和覆盖门槛通过，不关闭 `MMIO-LEGAL-INPUT`、`MMIO-PARENT-RETURN`、`MMIO-PARENT-CREDIT-ID`、`MMIO-PROTOCOL-FIELDS`、`MMIO-PARENT-PROGRESS`、`MMIO-RESET-ISOLATION` 六项独立合同，产品和系统硬件验收仍为 `INCOMPLETE`。
