# load_pipe

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `load_pipe` | `LoadPipe` | `LoadPipeDut` |

## 工作入口

- 设计规格：[docs/spec/design/functional-points-load-pipe.md](../../docs/spec/design/functional-points-load-pipe.md) · [docs/spec/design/README.md](../../docs/spec/design/README.md) · [docs/spec/design/load_pipe-ucagent.md](../../docs/spec/design/load_pipe-ucagent.md)
- 验证合同与计划：[docs/spec/verification/README.md](../../docs/spec/verification/README.md) · [docs/spec/verification/evidence/load-pipe-20261024.md](../../docs/spec/verification/evidence/load-pipe-20261024.md) · [docs/spec/verification/load_pipe-ucagent.md](../../docs/spec/verification/load_pipe-ucagent.md)
- 公开环境：[testbenches/load_pipe/env/__init__.py](env/__init__.py) · [testbenches/load_pipe/env/ucagent/__init__.py](env/ucagent/__init__.py)
- 用例与自检：[testbenches/load_pipe/tests](tests)
- 实现职责：[testbenches/load_pipe/model](model) · [testbenches/load_pipe/checker](checker) · [testbenches/load_pipe/coverage](coverage)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info dcache --dut load_pipe
./scripts/ucv run dcache --dut load_pipe --collect-only --workers 1
./scripts/ucv run dcache --dut load_pipe --workers 1
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
