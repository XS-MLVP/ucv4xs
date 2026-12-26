# MbistIntfFrontend — Verification spec

负责人：吴天择。`M-54ac36fa2b70`，对应[设计合同](../design/mbist_intf_frontend.md)。

## 范围与假设

`Transfer` 同时给出标准端命令和流水线端返回。模型是单路恒等映射，期望只取自事务。
独立绑定两端物理字段，逐字段校验位宽，刷新组合逻辑后比较，出错报告差异位掩码。

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| MI1–2 | 写→读→空闲 | 当前命令和返回本身 | 每笔核对全部字段 | `test_smoke` |
| MI1–3 | 请求、应答、广播、读写使能交叉 | 任何组合均不门控 | 核对后采样 | `test_control_cross`，32 个 bin |
| MI3 | 全零背景逐位走一，全一背景逐位走零 | 其余位不变 | 检查两方向全部 493 位 | `test_walk_each_bit_in_both_directions` |

## 完成条件与缺口

覆盖 32 种控制组合、493×2 个单比特扰动及定向读写。自检注入高位截断和应答丢失，
并拒绝超宽事务。下一步单独检查流水线延迟、阵列选择与返回路径，不声明端到端存储器覆盖。

### 基线复验（2026-12-26 UTC）

`public-9b0eeb0a5` / DefaultConfig，UCAgent 自定义检查器核对源码与模块绑定后执行：

```sh
ucv build mbist --dut mbist_intf_frontend --rtl-source release --require-unified-baseline
ucv run mbist --dut mbist_intf_frontend --seed 1 --workers 1 --require-unified-baseline
ucv report <run-dir>
```

`run-20261226T010758388634Z`：独立构建及原生冒烟通过，功能 4 PASS、自检 6 PASS，
`hardware_verdict=PASS`。Toffee 控制交叉 32/32，`MbistIntfFrontend.sv` 原生双向翻转点 1972/1972（493 位 × 两端 × 两方向）。LCOV 未列本体行，不以包装层代替。

## 接入状态（2026-11-16）

`mbist/mbist_intf_frontend` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
