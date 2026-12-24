# pipe_vstd

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `pipe_vstd` | `IssuePipeVstd` | `IssuePipeVstdDut` |

## 工作入口

- 设计规格：[docs/spec/design/pipe_vstd.md](../../docs/spec/design/pipe_vstd.md)
- 验证合同与计划：[docs/spec/verification/pipe_vstd.md](../../docs/spec/verification/pipe_vstd.md)
- 公开环境：[testbenches/pipe_vstd/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/pipe_vstd/tests](tests)
- 实现职责：[testbenches/pipe_vstd/transactions.py](transactions.py) · [testbenches/pipe_vstd/model.py](model.py) · [testbenches/pipe_vstd/checker.py](checker.py) · [testbenches/pipe_vstd/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info vec_region --dut pipe_vstd
./scripts/ucv run vec_region --dut pipe_vstd --collect-only --workers 1
./scripts/ucv run vec_region --dut pipe_vstd --workers 1 -- testbenches/pipe_vstd/tests/test_pipe_vstd_api_contract.py
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
