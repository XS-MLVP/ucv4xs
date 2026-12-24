# rename

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `rename` | `Rename` | `RenameDut` |

## 工作入口

- 设计规格：[docs/spec/design/rename.md](../../docs/spec/design/rename.md)
- 验证合同与计划：[docs/spec/verification/rename.md](../../docs/spec/verification/rename.md)
- 公开环境：[testbenches/rename/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/rename/tests](tests)
- 实现职责：[testbenches/rename/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info ctrl --dut rename
./scripts/ucv run ctrl --dut rename --collect-only --workers 1
./scripts/ucv run ctrl --dut rename --workers 1 -- testbenches/rename/tests/test_rename_basic_api_functional.py
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
