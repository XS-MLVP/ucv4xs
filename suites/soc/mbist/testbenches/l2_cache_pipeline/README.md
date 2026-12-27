# l2_cache

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `l2_cache_pipeline` | `L2Cache` | `L2CacheDut` |

## 工作入口

- 设计规格：[docs/spec/design/l2_cache_pipeline.md](../../docs/spec/design/l2_cache_pipeline.md)
- 验证合同与计划：[docs/spec/verification/l2_cache_pipeline.md](../../docs/spec/verification/l2_cache_pipeline.md)
- 公开环境：[testbenches/l2_cache_pipeline/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/l2_cache_pipeline/tests](tests)
- 实现职责：[testbenches/l2_cache_pipeline/model.py](model.py) · [testbenches/l2_cache_pipeline/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info mbist --dut l2_cache_pipeline
./scripts/ucv run mbist --dut l2_cache_pipeline --collect-only --workers 1
./scripts/ucv run mbist --dut l2_cache_pipeline --workers 1 -- testbenches/l2_cache_pipeline/tests/test_basic_api_functional.py::test_single_request_first_rise_and_hold
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
