# l2_cache

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `l2_cache_pipeline` | `L2Cache` | `L2CacheDut` |

## 工作入口

- 设计规格：[docs/spec/design/l2_cache_pipeline.md](../../docs/spec/design/l2_cache_pipeline.md)
- 验证合同与计划：[docs/spec/verification/l2_cache_pipeline.md](../../docs/spec/verification/l2_cache_pipeline.md)
- 公开环境：[testbenches/l2_cache_pipeline/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/l2_cache_pipeline/tests](tests)
- 实现职责：[testbenches/l2_cache_pipeline/transactions.py](transactions.py) · [testbenches/l2_cache_pipeline/model.py](model.py) · [testbenches/l2_cache_pipeline/checker.py](checker.py) · [testbenches/l2_cache_pipeline/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info mbist --dut l2_cache_pipeline
./scripts/ucv run mbist --dut l2_cache_pipeline --collect-only --workers 1
./scripts/ucv run mbist --dut l2_cache_pipeline --workers 1 -- testbenches/l2_cache_pipeline/tests/test_l2_cache_smoke.py::test_smoke
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->

## 当前验证证据

2026-12-06，UCAgent task64 的完整工作流交付由 Master 接受。仓库重新构建、冒烟和完整 seed 1 回归为 47 PASS，8 个功能覆盖组均达 100%。源码迁移、全部原节点保留、原生覆盖与两个 wrapper 终止行的精确处置见[来源与验收索引](../../manifest/l2-cache-pipeline-ucagent-v2.json)。六项独立生产/系统合同仍为 OPEN，叶级结果不替代系统签核。
