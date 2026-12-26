# duplicated_tag_array

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `duplicated_tag_array` | `DuplicatedTagArray` | `DuplicatedTagArrayDut` |

## 工作入口

- 设计规格：[docs/spec/design/functional-points-duplicated-tag-array.md](../../docs/spec/design/functional-points-duplicated-tag-array.md) · [docs/spec/design/README.md](../../docs/spec/design/README.md) · [docs/spec/design/duplicated_tag_array-ucagent.md](../../docs/spec/design/duplicated_tag_array-ucagent.md)
- 验证合同与计划：[docs/spec/verification/README.md](../../docs/spec/verification/README.md) · [docs/spec/verification/evidence/duplicated-tag-array-20261024.md](../../docs/spec/verification/evidence/duplicated-tag-array-20261024.md) · [docs/spec/verification/duplicated_tag_array-ucagent.md](../../docs/spec/verification/duplicated_tag_array-ucagent.md)
- 公开环境：[testbenches/duplicated_tag_array/env/__init__.py](env/__init__.py) · [testbenches/duplicated_tag_array/env/ucagent/__init__.py](env/ucagent/__init__.py)
- 用例与自检：[testbenches/duplicated_tag_array/tests](tests)
- 实现职责：[testbenches/duplicated_tag_array/transactions](transactions) · [testbenches/duplicated_tag_array/model](model) · [testbenches/duplicated_tag_array/coverage](coverage)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info dcache --dut duplicated_tag_array
./scripts/ucv run dcache --dut duplicated_tag_array --collect-only --workers 1
./scripts/ucv run dcache --dut duplicated_tag_array --workers 1
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
