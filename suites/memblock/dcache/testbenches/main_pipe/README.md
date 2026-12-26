# main_pipe

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `main_pipe` | `MainPipe` | `MainPipeDut` |

## 工作入口

- 设计规格：[docs/spec/design/functional-points-main-pipe.md](../../docs/spec/design/functional-points-main-pipe.md) · [docs/spec/design/README.md](../../docs/spec/design/README.md) · [docs/spec/design/main_pipe-ucagent.md](../../docs/spec/design/main_pipe-ucagent.md)
- 验证合同与计划：[docs/spec/verification/README.md](../../docs/spec/verification/README.md) · [docs/spec/verification/evidence/main-pipe-20261025.md](../../docs/spec/verification/evidence/main-pipe-20261025.md) · [docs/spec/verification/main_pipe-ucagent.md](../../docs/spec/verification/main_pipe-ucagent.md)
- 公开环境：[testbenches/main_pipe/env/__init__.py](env/__init__.py) · [testbenches/main_pipe/env/ucagent/__init__.py](env/ucagent/__init__.py)
- 用例与自检：[testbenches/main_pipe/tests](tests)
- 实现职责：[testbenches/main_pipe/transactions](transactions) · [testbenches/main_pipe/model](model) · [testbenches/main_pipe/coverage](coverage)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info dcache --dut main_pipe
./scripts/ucv run dcache --dut main_pipe --collect-only --workers 1
./scripts/ucv run dcache --dut main_pipe --workers 1
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
