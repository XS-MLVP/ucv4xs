# slice2

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `slice2` | `Slice_2` | `Slice_2Dut` |

## 工作入口

- 设计规格：[docs/spec/design/slice2.md](../../docs/spec/design/slice2.md)
- 验证合同与计划：[docs/spec/verification/slice2.md](../../docs/spec/verification/slice2.md)
- 公开环境：[testbenches/slice2/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/slice2/tests](tests)
- 实现职责：[testbenches/slice2/transactions.py](transactions.py) · [testbenches/slice2/model.py](model.py) · [testbenches/slice2/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut slice2
./scripts/ucv run l2 --dut slice2 --collect-only --workers 1
./scripts/ucv run l2 --dut slice2 --workers 1 -- testbenches/slice2/tests/test_slice2_api.py::test_api_send_bore_minimum_directory_transaction
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
