# IMSIC — Design spec

验证侧合同，待设计确认。`public-9b0eeb0a5` / DefaultConfig。

## 职责与上下游

`ChiselAIA/src/main/scala/IMSIC.scala:163` 管理 M、S 和七个 VS 文件。`IMSIC_WRAP.sv:27`
直接接入本体。此切点接收 CSR 事务与已编码 MSI，不验证外设寻址、AXI 或软件特权译码。

## 接口、配置与合法输入

本 release 的 `IMSICGateWay.sv:61` 选择 [11:8] 文件号 0..8，低八位是 ID 1..255，
不是参数声明的默认九位。M/S 用非虚拟特权 3/1，VS 用虚拟 S 且 VGEIN 1..7；
虚拟文件号为 VGEIN+1。64 位 CSR 请求同拍给地址与可选写入，地址为间接选择值。
MSI 数据在握手期间稳定，撤销后等待 ack 拉低才能再发。每个用例先复位并保持总线空闲。

## 行为要求、时序与并发

- IM-01：读返回登记沿前值。0x70 仅写 delivery 位 0，0x72 为 64 位 threshold，
  EIP/EIE 各四字从 0x80/0xc0 步进 2，ID 0 对应位写后读零。op 1/2/3 为覆盖/置位/清位。
- IM-02：错误特权、非法虚拟选择、0x80..0xff 奇数地址或写 op 0 登记 illegal，不改目标状态。
  不将所有未映射偶地址都定义成非法。
- IM-03：按 EIP 与 EIE 交集的最小非零 ID 决定最高优先级；非零阈值严格大于该 ID 才可见。
  top 两个 16 位半字皆为 ID；delivery 只门控 pending。claim 清除当前对应文件的最高优先级项。
- IM-04：三沿同步后第四沿应答并捕获消息，后两沿分别收到置位使能。持续高请求不重复捕获。
  同文件同一 EIP 字并发时 claim 优先于 MSI，MSI 优先于 CSR 写，返回读数据为沿前值。

## 依据与待确认问题

`IMSIC.scala:17,233` 的寄存器映射、`:163` 起的网关、IntFile 与文件选择；
`IntFile.sv:714` 的同字优先序与 `AsyncResetSynchronizerPrimitiveShiftReg_d3_i0.sv` 的三级同步。
同步时延是数字模型合同，不证明亚稳态安全。无 TEE 端口，不外推双实例配置。

## 切分与硬件绑定（2026-11-16）

逻辑身份：`aia/imsic`；生成 top：`IMSIC`。

源码位置：`ChiselAIA/src/main/scala/IMSIC.scala:163`。

实例样本：`XSTop.core_with_l2.core.backend.inner_intRegion.intExuBlock.exuALU0_AluCsrFenceLink.csr.imsic.imsic`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
