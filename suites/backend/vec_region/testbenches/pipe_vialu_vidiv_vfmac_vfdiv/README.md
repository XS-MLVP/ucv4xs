# pipe_vialu_vidiv_vfmac_vfdiv

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `pipe_vialu_vidiv_vfmac_vfdiv` | `IssuePipeVialuVidivVfmacVfdiv` | `IssuePipeVialuVidivVfmacVfdivDut` |

## 工作入口

- 设计规格：[docs/spec/design/pipe_vialu_vidiv_vfmac_vfdiv.md](../../docs/spec/design/pipe_vialu_vidiv_vfmac_vfdiv.md)
- 验证合同与计划：[docs/spec/verification/pipe_vialu_vidiv_vfmac_vfdiv.md](../../docs/spec/verification/pipe_vialu_vidiv_vfmac_vfdiv.md)
- 公开环境：[testbenches/pipe_vialu_vidiv_vfmac_vfdiv/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/pipe_vialu_vidiv_vfmac_vfdiv/tests](tests)
- 实现职责：[testbenches/pipe_vialu_vidiv_vfmac_vfdiv/transactions.py](transactions.py) · [testbenches/pipe_vialu_vidiv_vfmac_vfdiv/checker.py](checker.py) · [testbenches/pipe_vialu_vidiv_vfmac_vfdiv/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info vec_region --dut pipe_vialu_vidiv_vfmac_vfdiv
./scripts/ucv run vec_region --dut pipe_vialu_vidiv_vfmac_vfdiv --collect-only --workers 1
./scripts/ucv run vec_region --dut pipe_vialu_vidiv_vfmac_vfdiv --workers 1 -- testbenches/pipe_vialu_vidiv_vfmac_vfdiv/tests/test_pipe_vialu_vidiv_vfmac_vfdiv_env_fixture_smoke.py
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
