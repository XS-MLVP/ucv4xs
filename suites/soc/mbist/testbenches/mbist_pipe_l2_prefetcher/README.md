# mbist_pipe_l2_prefetcher

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `mbist_pipe_l2_prefetcher` | `MbistPipeL2Prefetcher` | `MbistPipeL2PrefetcherDut` |

## 工作入口

- 设计规格：[docs/spec/design/mbist_pipe_l2_prefetcher.md](../../docs/spec/design/mbist_pipe_l2_prefetcher.md)
- 验证合同与计划：[docs/spec/verification/mbist_pipe_l2_prefetcher.md](../../docs/spec/verification/mbist_pipe_l2_prefetcher.md)
- 公开环境：[testbenches/mbist_pipe_l2_prefetcher/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/mbist_pipe_l2_prefetcher/tests](tests)
- 实现职责：[testbenches/mbist_pipe_l2_prefetcher/transactions.py](transactions.py) · [testbenches/mbist_pipe_l2_prefetcher/model.py](model.py) · [testbenches/mbist_pipe_l2_prefetcher/checker.py](checker.py) · [testbenches/mbist_pipe_l2_prefetcher/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info mbist --dut mbist_pipe_l2_prefetcher
./scripts/ucv run mbist --dut mbist_pipe_l2_prefetcher --collect-only --workers 1
./scripts/ucv run mbist --dut mbist_pipe_l2_prefetcher --workers 1 -- testbenches/mbist_pipe_l2_prefetcher/tests/test_api_idle.py::test_production_idle_re_we
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
