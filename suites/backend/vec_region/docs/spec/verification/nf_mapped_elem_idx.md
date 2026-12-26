# NfMappedElemIdx — Verification spec

负责人：吴天择。`M-3769cf941700`，对应[设计合同](../design/nf_mapped_elem_idx.md)。

## 范围与假设

`Segment` 使用实际字段数和元素字节数。环境编码 NF 与独热宽度，组合刷新后比较全部 16 个端点。
模型按组顺序分配空间并复制区间，不使用 RTL 查表或按独热位移动边界。

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| NF1 | 单字段 8 位与八字段 64 位 | 最后上界为 128 或所有槽为 [0,2) | 两端逐槽核对 | `test_smoke` |
| NF2 | 三字段 32 位，含不完整末组 | 每组三个相同区间，最后两个均为 [8,12) | 检查槽序 | `test_smoke` |
| NF1–2 | 8 字段数 × 4 宽度 | 分组分配模型 | 对全向量检查后采样 | `test_all_field_counts_and_widths` |

## 完成条件与缺口

32 个输入组合必须全部命中。自检包含错误上界、128 截断、槽复用、漏槽及非法输入。
不证明指令合法性或 `vstart` 在父级的优先编码；下一步在父级核查整寄存器和掩码路径。

### 基线复验（2026-12-26 UTC）

`public-9b0eeb0a5` / DefaultConfig，UCAgent 自定义检查器核对源码与模块绑定后执行：

```sh
ucv build vec_region --dut nf_mapped_elem_idx --rtl-source release --require-unified-baseline
ucv run vec_region --dut nf_mapped_elem_idx --seed 1 --workers 1 --require-unified-baseline
ucv report <run-dir>
```

`run-20261226T010401958719Z`：独立构建及原生冒烟通过，功能 2 PASS、自检 7 PASS，
`hardware_verdict=PASS`。Toffee 功能覆盖 32/32。`NfMappedElemIdx.sv` 翻转点 180/270；逐点按 `边界=(槽号整除字段数+上界标志)×寄存器容量` 复核全部合法输入，未命中的 90 点均是恒零端点位的双向翻转。保留原始分母，不计包装层行覆盖。

## 接入状态（2026-11-16）

`vec_region/nf_mapped_elem_idx` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
