# IMSIC_WRAP — Verification spec

负责人：吴天择，`M-e5ee6c7e4cbe`。见[单实例包装合同](../design/imsic_wrap.md)。

## 范围与假设

只加载 IMSIC_WRAP，通过预定的逐沿外部轨迹检查八个输出字段。每条消息轨迹从复位、使能、
握手到回读、claim 和二次回读，全部匹配才采样；不使用子模块输出作为参考。

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| IW-01 | 九文件带标记读回、64 位走一、非法 op 与奇地址 | 沿前值和下次读 | Snapshot 全比较 | test_csr_bus_order_and_isolation |
| IW-02 | 9 个文件 × ID 走一及 255 | 单事件 EIP 位号、文件独热位及绝对沿号 | 延迟、屏蔽及换路均报错 | test_smoke、test_msi_route_and_latency |
| IW-03 | 访客 1/7 交替，传输第 1..5 沿后复位 | 预置不同 ID，复位后空闲 | VS 选择、ack 及 EIP | test_guest_selection_without_extra_cycle、test_reset_during_message |

## 完成条件与缺口

要求 81 个路由轨迹全中，七种输出污染均被拒绝。未仿真 TEE 分支、异步亚稳态或 CSR 全权限矩阵；
不以本包装的覆盖率替代本体或总线桥的验收。

### 基线复验（2026-12-26 UTC）

`public-9b0eeb0a5` / DefaultConfig，UCAgent 自定义检查器核对源码与模块绑定后执行：

```sh
ucv build aia --dut imsic_wrap --rtl-source release --require-unified-baseline
ucv run aia --dut imsic_wrap --seed 1 --workers 1 --require-unified-baseline
ucv report <run-dir>
```

`run-20261226T021042561621Z`：独立构建及原生冒烟通过，功能 5 PASS、自检 7 PASS，
`hardware_verdict=PASS`。路由 81/81，包装层翻转 445/558；该层仅连线，原生报告没有独立的行或分支记录。

## 接入状态（2026-11-16）

`aia/imsic_wrap` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
