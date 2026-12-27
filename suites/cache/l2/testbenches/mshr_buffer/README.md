# mshr_buffer

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `mshr_buffer` | `MSHRBuffer` | `MshrBufferDut` |

## 工作入口

- 设计规格：[docs/spec/design/mshr_buffer.md](../../docs/spec/design/mshr_buffer.md)
- 验证合同与计划：[docs/spec/verification/mshr_buffer.md](../../docs/spec/verification/mshr_buffer.md)
- 公开环境：[testbenches/mshr_buffer/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/mshr_buffer/tests](tests)
- 实现职责：[testbenches/mshr_buffer/model.py](model.py) · [testbenches/mshr_buffer/checker.py](checker.py) · [testbenches/mshr_buffer/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut mshr_buffer
./scripts/ucv run l2 --dut mshr_buffer --collect-only --workers 1
./scripts/ucv run l2 --dut mshr_buffer --workers 1 -- testbenches/mshr_buffer/tests/test_basic_api.py::test_w1_full_write_then_read_same_id
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
