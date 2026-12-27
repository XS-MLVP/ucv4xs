# p_best_offset_prefetch

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `p_best_offset_prefetch` | `PBestOffsetPrefetch` | `PBestOffsetPrefetchDut` |

## 工作入口

- 设计规格：[docs/spec/design/p_best_offset_prefetch.md](../../docs/spec/design/p_best_offset_prefetch.md)
- 验证合同与计划：[docs/spec/verification/p_best_offset_prefetch.md](../../docs/spec/verification/p_best_offset_prefetch.md)
- 公开环境：[testbenches/p_best_offset_prefetch/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/p_best_offset_prefetch/tests](tests)
- 实现职责：[testbenches/p_best_offset_prefetch/transactions.py](transactions.py) · [testbenches/p_best_offset_prefetch/model.py](model.py) · [testbenches/p_best_offset_prefetch/checker.py](checker.py) · [testbenches/p_best_offset_prefetch/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut p_best_offset_prefetch
./scripts/ucv run l2 --dut p_best_offset_prefetch --collect-only --workers 1
./scripts/ucv run l2 --dut p_best_offset_prefetch --workers 1 -- testbenches/p_best_offset_prefetch/tests/test_api.py::test_train_accepts_with_sending_disabled
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
