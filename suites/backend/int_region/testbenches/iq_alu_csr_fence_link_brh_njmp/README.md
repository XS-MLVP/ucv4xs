# iq_alu_csr_fence_link_brh_njmp

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；基线与执行状态通过 `ucv info/run/report` 查询。

| DUT 键 | RTL top | Python 导出名 |
|---|---|---|
| `iq_alu_csr_fence_link_brh_njmp` | `IssueQueueAluCsrFenceLinkBrhNjmp` | `IssueQueueAluCsrFenceLinkBrhNjmpDut` |

## 工作入口

- 设计规格：[docs/spec/design/iq_alu_csr_fence_link_brh_njmp.md](../../docs/spec/design/iq_alu_csr_fence_link_brh_njmp.md)
- 验证合同与计划：[docs/spec/verification/iq_alu_csr_fence_link_brh_njmp.md](../../docs/spec/verification/iq_alu_csr_fence_link_brh_njmp.md)
- 公开环境：[testbenches/iq_alu_csr_fence_link_brh_njmp/env/__init__.py](env/__init__.py)
- 用例与自检：[testbenches/iq_alu_csr_fence_link_brh_njmp/tests](tests)
- 实现职责：[testbenches/iq_alu_csr_fence_link_brh_njmp/transactions.py](transactions.py) · [testbenches/iq_alu_csr_fence_link_brh_njmp/model.py](model.py) · [testbenches/iq_alu_csr_fence_link_brh_njmp/coverage.py](coverage.py)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

## 从仓库根操作

```sh
./scripts/ucv info int_region --dut iq_alu_csr_fence_link_brh_njmp
./scripts/ucv run int_region --dut iq_alu_csr_fence_link_brh_njmp --collect-only --workers 1
./scripts/ucv run int_region --dut iq_alu_csr_fence_link_brh_njmp --workers 1 -- testbenches/iq_alu_csr_fence_link_brh_njmp/tests/test_api_basic.py::test_basic_alu_enqueue_dequeue_payload
./scripts/ucv report
```

源码、RTL 获取和构建命令见 `ucv info`；运行前完成对应构建。

<!-- ucv:module:end -->
