# ptwfilter_entry_store

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `ptwfilter_entry_store` | `PTWFilterEntry_2` | `PtwfilterEntryStoreDut` |

## 工作入口

- 设计规格：[docs/spec/design/ptwfilter_entry_store.md](../../docs/spec/design/ptwfilter_entry_store.md)
- 验证合同与计划：[docs/spec/verification/ptwfilter_entry_store.md](../../docs/spec/verification/ptwfilter_entry_store.md)
- 公开环境：[testbenches/ptwfilter_entry_store/env/ucagent/__init__.py](env/ucagent/__init__.py)
- 用例与自检：[testbenches/ptwfilter_entry_store/tests](tests)
- 实现职责：[testbenches/ptwfilter_entry_store/transactions.py](transactions.py) · [testbenches/ptwfilter_entry_store/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info mmu --dut ptwfilter_entry_store
./scripts/ucv run mmu --dut ptwfilter_entry_store --collect-only --workers 1
./scripts/ucv run mmu --dut ptwfilter_entry_store --workers 1 -- testbenches/ptwfilter_entry_store/tests/test_ptwfilter_entry_store_ucagent_basic_api.py::test_alloc_first_attr
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
