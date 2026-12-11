# stash_prefetcher

- [Design specification](../../docs/spec/design/stash_prefetcher.md)
- [Verification specification](../../docs/spec/verification/stash_prefetcher.md)
- [Source manifest](../../manifest/stash_prefetcher-ucagent.json)

`./scripts/ucv run l2 --dut stash_prefetcher --workers 1 --seed 1 --require-unified-baseline`

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `stash_prefetcher` | `StashPrefetcher` | `StashPrefetcherDut` |

## 工作入口

- 设计规格：[docs/spec/design/stash_prefetcher.md](../../docs/spec/design/stash_prefetcher.md)
- 验证合同与计划：[docs/spec/verification/stash_prefetcher.md](../../docs/spec/verification/stash_prefetcher.md)
- 公开环境：[testbenches/stash_prefetcher/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/stash_prefetcher/tests](tests)
- 实现职责：[testbenches/stash_prefetcher/transactions.py](transactions.py) · [testbenches/stash_prefetcher/model.py](model.py) · [testbenches/stash_prefetcher/checker.py](checker.py) · [testbenches/stash_prefetcher/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut stash_prefetcher
./scripts/ucv run l2 --dut stash_prefetcher --collect-only --workers 1
./scripts/ucv run l2 --dut stash_prefetcher --workers 1 -- testbenches/stash_prefetcher/tests/test_api.py::test_isolated_hint_request_response
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
