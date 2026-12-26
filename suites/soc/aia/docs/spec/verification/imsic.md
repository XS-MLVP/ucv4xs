# IMSIC — Verification spec

负责人：吴天择，`M-6346fcd41f21`。见[中断文件合同](../design/imsic.md)。

## 范围与假设

九份独立寄存器表，用最低置位位号计算优先级，用同步请求队列推算 MSI 到达；每沿比较读数据、
valid、illegal、九位 pending、M/S/选中 VS 的 top 与 ack。模型不使用实际应答更新状态。

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| IM-01 | 各文件全地址读与三种写、最高位和零号 | 64 位掩码语义 | 旧值和后继读 | test_indirect_csr_matrix，9×10×4 |
| IM-02 | 非法特权、VGEIN、奇地址和写 op | 映射及权限 | 拒绝后逐文件回读 | test_illegal_access_preserves_files |
| IM-03 | 九文件全 ID 排空、阈值边缘、并行 claim | ID 递增字面量、独立最低位算法 | pending 与三路 top | test_full_priority_drain、test_threshold_priority_and_delivery、test_guest_isolation_and_parallel_claim |
| IM-04 | 各文件八个字边界、持续请求、撤销再发、同字竞争 | 同步间隔、位更新优先序 | ack、EIP 与 top 的逐拍轨迹 | test_file_routing_and_word_boundaries、test_held_message_is_only_captured_once、test_message_and_claim_word_priority |

## 完成条件与缺口

访问矩阵在检查后采样且要求全中，逐一污染六类响应作负对照。全 ID 通过 CSR 置位后排空，
不等于所有 ID 都跑过 MSI。并发场景是本切点的优先级检查，不推断父级会同拍发出这些请求。
未覆盖非法 MSI 编码、异步时钟相位和总线桥。

### 基线复验（2026-12-26 UTC）

`public-9b0eeb0a5` / DefaultConfig，UCAgent 自定义检查器核对源码与模块绑定后执行：

```sh
ucv build aia --dut imsic --rtl-source release --require-unified-baseline
ucv run aia --dut imsic --seed 1 --workers 1 --require-unified-baseline
ucv report <run-dir>
```

`run-20261226T020816720919Z`：独立构建及原生冒烟通过，功能 17 PASS、自检 6 PASS，
`hardware_verdict=PASS`。访问矩阵 360/360，九文件各排空 255 个 ID，顶层行 61/61、分支 17/20、翻转 1694/1798。top 半字保留高位不翻转；未将顶层数字外推为所有子模块覆盖。

## 接入状态（2026-11-16）

`aia/imsic` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
