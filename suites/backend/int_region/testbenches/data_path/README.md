# data_path

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `data_path` | `DataPath` | `DataPathDut` |

## 工作入口

- 设计规格：[docs/spec/design/data_path.md](../../docs/spec/design/data_path.md)
- 验证合同与计划：[docs/spec/verification/data_path.md](../../docs/spec/verification/data_path.md)
- 公开环境：[testbenches/data_path/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/data_path/tests](tests)
- 实现职责：[testbenches/data_path/model.py](model.py) · [testbenches/data_path/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info int_region --dut data_path
./scripts/ucv run int_region --dut data_path --collect-only --workers 1
./scripts/ucv run int_region --dut data_path --workers 1 -- testbenches/data_path/tests/test_coverage_sweep.py::test_int_regfile_full_address_sweep
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
