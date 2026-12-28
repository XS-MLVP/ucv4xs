# region

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `region` | `Region` | `RegionDut` |

## 工作入口

- 设计规格：[docs/spec/design/region.md](../../docs/spec/design/region.md)
- 验证合同与计划：[docs/spec/verification/region.md](../../docs/spec/verification/region.md)
- 公开环境：[testbenches/region/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/region/tests](tests)
- 实现职责：[testbenches/region/transactions.py](transactions.py) · [testbenches/region/model.py](model.py) · [testbenches/region/checker.py](checker.py) · [testbenches/region/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info int_region --dut region
./scripts/ucv run int_region --dut region --collect-only --workers 1
./scripts/ucv run int_region --dut region --workers 1 -- testbenches/region/tests/test_environment_selftest.py::test_checker_accepts_independent_legal_sample
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
