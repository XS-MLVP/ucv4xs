# spec_miss_a_buffer

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `spec_miss_a_buffer` | `SpecMissABuffer` | `SpecMissABufferDut` |

## 工作入口

- 设计规格：[docs/spec/design/spec_miss_a_buffer.md](../../docs/spec/design/spec_miss_a_buffer.md)
- 验证合同与计划：[docs/spec/verification/spec_miss_a_buffer.md](../../docs/spec/verification/spec_miss_a_buffer.md)
- 公开环境：[testbenches/spec_miss_a_buffer/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/spec_miss_a_buffer/tests](tests)
- 实现职责：[testbenches/spec_miss_a_buffer/transactions.py](transactions.py) · [testbenches/spec_miss_a_buffer/model.py](model.py) · [testbenches/spec_miss_a_buffer/checker.py](checker.py) · [testbenches/spec_miss_a_buffer/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut spec_miss_a_buffer
./scripts/ucv run l2 --dut spec_miss_a_buffer --collect-only --workers 1
./scripts/ucv run l2 --dut spec_miss_a_buffer --workers 1 -- testbenches/spec_miss_a_buffer/tests/test_basic_api.py::test_ordinary_load
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
