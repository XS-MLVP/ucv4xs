# vec_region shared

Shared Picker DUT loader for `suites/backend/vec_region`.

<!-- ucv:module:start -->

由 `ucv docs --write` 更新；跨 testbench 共享实现与自检入口。

shared 是保留的共享包，不对应 RTL top；实现按实际职责组织，自检归 tests/。

## 工作入口

- 设计规格：[docs/spec/design/README.md](../../docs/spec/design/README.md)
- 验证合同：[docs/spec/verification/README.md](../../docs/spec/verification/README.md)
- env：[testbenches/shared/env](env)
- 问题：[docs/bugs/README.md](../../docs/bugs/README.md)

<!-- ucv:module:end -->
