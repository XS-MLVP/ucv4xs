# GetE8OffsetInVreg — Verification spec

负责人：吴天择。`M-32162f3bb9fb`，对应[设计合同](../design/get_e8_offset_in_vreg.md)。

## 范围与假设

`Element` 只接受 7 位索引和 1/2/4/8 字节宽度。驱动用字节数编码独热输入，组合刷新后
比较。模型按连续字节地址除以 16 取余，不读 RTL 内部信号，不照搬独热移位与选择网络。

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| EO1 | 固定索引轮换宽度 | 索引 127 的结果为 15/14/12/8 | `check_offset` 比较字节位置 | `test_smoke` |
| EO2 | 32 位元素跨 3→4，全部宽度 × 索引 | 跨界后归零，下一项为 4 | 每次比较通过才采样 | `test_all_elements`，512 个 bin |

## 完成条件与缺口

自检拒绝越界、零/多热宽度以及未回绕、单位混淆等错误响应。下一步由父级验证宽度来源、
异常合并和对齐判断；本切点不把全部端口组合等同于全指令可达性。

### 基线复验（2026-12-26 UTC）

`public-9b0eeb0a5` / DefaultConfig，UCAgent 自定义检查器核对源码与模块绑定后执行：

```sh
ucv build vec_region --dut get_e8_offset_in_vreg --rtl-source release --require-unified-baseline
ucv run vec_region --dut get_e8_offset_in_vreg --seed 1 --workers 1 --require-unified-baseline
ucv report <run-dir>
```

`run-20261226T010145666022Z`：独立构建及原生冒烟通过，功能 2 PASS、自检 7 PASS，
`hardware_verdict=PASS`。Toffee 功能覆盖 512/512，增加最大索引跳回零后，`GetE8OffsetInVreg.sv` 的双向翻转点从 29/30 提高至 30/30。LCOV 仅列出仿真包装层，不作为该组合模块的行或分支覆盖。

## 接入状态（2026-11-16）

`vec_region/get_e8_offset_in_vreg` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
