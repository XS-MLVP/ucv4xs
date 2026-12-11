# L2Slice 0 — MBIST 命令与应答边界

适用对象：`mbist/l2_slice0_pipeline`，`public-292ba8ef6 / DefaultConfig`，
top `L2Slice`，实例 `XSTop.core_with_l2.l2top.inner_l2cache.slices_0.mbistPl`。
本说明是对应 release 的结构旁证，不是控制器协议或 SRAM 操作签核。

| 边界 | 当前基线连线 | 可以判定、不可以判定 |
|---|---|---|
| 控制器至 L2Cache | `CoupledL2.sv:6353–6376` 将 MbistIntfL2 的九个命令输入绑零，控制侧 ACK 与读回无消费者；`6279–6292` 接入 L2Cache 流水 | 可定位正常基线没有这条活动控制命令入口；不能把独立叶端测试改成只测零，也不能据此签核启用 MBIST 的其他配置。 |
| L2Cache 至 Slice 0 | `CoupledL2.sv:6304–6314,3563–3573` 的 L2Cache 路 1 接 Slice 0 的 MBIST 总线，`Slice.sv:10593–10606` 将总线接到本 DUT | 本 DUT 是一个 Slice 的局部流水级，不是 L2Cache 的五路分发级或 MbistIntfL2 的直通层。 |
| Slice 0 至 Directory | `Slice.sv:10607–10617,4584–4594`，路 0 接 Directory；`Directory.sv:2716,3070–3071` 给出局部流水和返回路径 | L2Slice 路 0 选择数组 `0x11–0x1a`；ACK 属于局部返回电平，不证明已执行目标存储操作。 |
| Slice 0 至 DataStorage | `Slice.sv:10618–10628,4686–4696`，路 1 接 DataStorage；`DataStorage.sv:652,923–924` 给出局部流水和返回路径 | L2Slice 路 1 选择数组 `0x1b–0x22`；返回 137 位，本级按沿前选择采样并补零到 148 位，不承诺此时请求方已消费。 |

`L2Slice.sv:196–215` 将采样后的 req 送两路，并以
`reqReg && (ack0 || ack1)` 汇聚。实际下一层的
`L2Directory.sv:236,290` 和 `L2DataStorage.sv:205,266` 都每沿采样 req，
并由 reqReg 产生 ACK；这个表达式没有保留目标阵列写读完成或请求身份。
因此，独立叶级的 ACK 测试可验证组合汇聚；父级验证则须另行观察阵列选择、
写使能或可区分读回，不将 ACK 电平作为完成 oracle。当前基线没有可从
控制侧注入的正常活动命令，对其他启用配置仍需明确协议、复位和合法激励。

哈希：`L2Slice.sv`
`bee598806e028be9fde6fb8749e6d8173b1d7c7c518a840eb853bcf8a5e37cbd`；
`CoupledL2.sv`
`ff61fd5984cae38c6fcf79c80df19417f2976a3c72f5777cbfc684c966eec4d7`。
