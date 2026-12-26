# IMSIC_WRAP — Design spec

验证侧合同，待设计确认。`public-9b0eeb0a5` / DefaultConfig。

## 职责与上下游

`CSR.sv:1457` 的 `imsic` 与 `IMSIC_WRAP.sv:27` 的单一 IMSIC 之间是直接连线。
本版无 TEE、cmode 和 notice_pending，包装不能改变时序、文件选择或数据位序。

## 接口、配置与合法输入

间接地址 12 位，数据 64 位；非虚拟 M/S 对应文件 0/1，虚拟 S 的 VGEIN 1..7 对应 2..8。
MSI 为 4 位文件号和 8 位非零 ID，保持至应答并在应答撤销后才允许下一条。claim 分 M、S、VS。

## 行为要求、时序与并发

- IW-01：读旧值及 illegal 的登记时序不增拍；写、置位、清位及各文件读回互不串扰。
- IW-02：第一次采入请求算第一沿，第四沿 ACK，第五沿已使能消息可见；撤销后的第四沿应答为低。
  只允许目标 pending 和相应的 top 半字对出现，claim 后读回 EIP 为零。
- IW-03：VGEIN 切换不额外登记，VS claim 不消除另一访客。传输中复位清除握手及文件，不泄漏迟到事件。

## 依据与待确认问题

`ChiselAIA/src/main/scala/IMSIC.scala:461` 为包装选择，`:163` 起的网关与文件定义端到端可见时延；
`backend/fu/wrapper/CSR.scala:231` 指定三路 claim 次序。多实例安全域切换不在此配置。

## 切分与硬件绑定（2026-11-16）

逻辑身份：`aia/imsic_wrap`；生成 top：`IMSIC_WRAP`。

源码位置：`ChiselAIA/src/main/scala/IMSIC.scala:461`。

实例样本：`XSTop.core_with_l2.core.backend.inner_intRegion.intExuBlock.exuALU0_AluCsrFenceLink.csr.imsic`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
