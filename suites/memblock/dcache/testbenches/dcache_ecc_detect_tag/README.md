# dcache_ecc_detect_tag

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `dcache_ecc_detect_tag` | `DCacheEccDetect_160` | `DCacheEccDetectTagDut` |

## 工作入口

- 设计规格：[docs/spec/design/dcache_ecc_detect_tag.md](../../docs/spec/design/dcache_ecc_detect_tag.md) · [docs/spec/design/dcache_ecc_detect_tag-ucagent.md](../../docs/spec/design/dcache_ecc_detect_tag-ucagent.md)
- 验证合同与计划：[docs/spec/verification/dcache_ecc_detect_tag.md](../../docs/spec/verification/dcache_ecc_detect_tag.md) · [docs/spec/verification/dcache_ecc_detect_tag-ucagent.md](../../docs/spec/verification/dcache_ecc_detect_tag-ucagent.md)
- 公开环境：[testbenches/dcache_ecc_detect_tag/env/__init__.py](env/__init__.py) · [testbenches/dcache_ecc_detect_tag/env/ucagent/__init__.py](env/ucagent/__init__.py)
- 用例与自检：[testbenches/dcache_ecc_detect_tag/tests](tests)
- 实现职责：[testbenches/dcache_ecc_detect_tag/transactions](transactions) · [testbenches/dcache_ecc_detect_tag/model](model) · [testbenches/dcache_ecc_detect_tag/checker](checker) · [testbenches/dcache_ecc_detect_tag/coverage](coverage)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info dcache --dut dcache_ecc_detect_tag
./scripts/ucv run dcache --dut dcache_ecc_detect_tag --collect-only --workers 1
./scripts/ucv run dcache --dut dcache_ecc_detect_tag --workers 1 -- testbenches/dcache_ecc_detect_tag/tests/test_dcache_ecc_detect_tag_smoke.py::test_smoke
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
