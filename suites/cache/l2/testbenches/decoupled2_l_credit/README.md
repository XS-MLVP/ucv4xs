# decoupled2_l_credit

- [Design specification](../../docs/spec/design/decoupled2_l_credit.md)
- [Verification specification](../../docs/spec/verification/decoupled2_l_credit.md)
- [Source manifest](../../manifest/decoupled2_l_credit-ucagent.json)

`./scripts/ucv run l2 --dut decoupled2_l_credit --workers 1 --seed 1 --require-unified-baseline`

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `decoupled2_l_credit` | `Decoupled2LCredit` | `Decoupled2LCreditDut` |

## 工作入口

- 设计规格：[docs/spec/design/decoupled2_l_credit.md](../../docs/spec/design/decoupled2_l_credit.md)
- 验证合同与计划：[docs/spec/verification/decoupled2_l_credit.md](../../docs/spec/verification/decoupled2_l_credit.md)
- 公开环境：[testbenches/decoupled2_l_credit/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/decoupled2_l_credit/tests](tests)
- 实现职责：[testbenches/decoupled2_l_credit/transactions.py](transactions.py) · [testbenches/decoupled2_l_credit/model.py](model.py) · [testbenches/decoupled2_l_credit/checker.py](checker.py) · [testbenches/decoupled2_l_credit/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info l2 --dut decoupled2_l_credit
./scripts/ucv run l2 --dut decoupled2_l_credit --collect-only --workers 1
./scripts/ucv run l2 --dut decoupled2_l_credit --workers 1 -- testbenches/decoupled2_l_credit/tests/test_api.py::test_public_api_one_credit_transaction
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
