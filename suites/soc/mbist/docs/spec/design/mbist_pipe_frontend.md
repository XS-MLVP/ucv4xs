# MbistPipeFrontend — Design spec

验证侧合同，待设计方确认。`public-9b0eeb0a5` / DefaultConfig。

## 职责与上下游

`Frontend.sv:9719` 的 `inner_mbistPl` 接在 MbistIntfFrontend 之后，向 15 条子流水和
16 个直连 SRAM 扇出命令，汇聚 ACK 和读数据。子端存储器及前级适配不在此切点内。

## 接口、配置与合法输入

上游阵列/地址/读地址/掩码/数据位宽 8/10/10/76/192。按 release 子端口和阵列译码登记以下配置；
流水阵列字段保留能表达本组最大编号的低位，直连为 8 位。单播仅选 0..245，广播 all 独立激活。

| 子端 | 阵列号（闭区间） | 地址/掩码/数据位宽 |
|---|---|---|
| 流水 0..1 | 0..3，每路 2 个 | 8/2/138 |
| 流水 2..9 | 4..35，每路 4 个 | 9/1/66 |
| 流水 10 | 36..221 | 10/38/112 |
| 流水 11 | 222..223 | 8/38/38 |
| 流水 12..14 | 224..229，每路 2 个 | 8/76/76 |
| 直连 0..13 | 230..243，每路 1 个 | 8/8/48 |
| 直连 14..15 | 244..245，每路 1 个 | 8/32/192 |

## 行为要求、时序与并发

- MP-01：异步高复位清命令寄存。每沿登记 req；all 或 req 且阵列有效才换路和更新读写使能，
  还须读或写才更新两地址、掩码和写数据。撤销 req 本身不清已登记的命令。
- MP-02：选中或广播才送地址、使能与子流水编号，否则这些字段为零。数据及掩码无条件截低位。
  直连编号不门控；直连 selectedOH 在广播、无登记请求或命中该路时为一。
- MP-03：流水 req 和直连 ack 取登记请求。上游 ack 还要求至少一个流水 ack，不限定所选路。
- MP-04：激活沿按沿前阵列采样一条流水返回，否则保持，寄存读返回不带复位。
  与当前登记阵列所选直连数据按位或，广播不等于合并所有返回。

## 依据与待确认问题

行为依据 `utility/mbist/MbistPipeline.scala:164` 的 activated、dataValid、两类 child 和返回逻辑。
配置来自 `MbistPipeFrontend.sv:46` 端口、`:403` 命中集合及 `:497` 起的分组。不由此推断 SRAM
测试协议是否允许同拍读写或任意跨阵列切换，混合返回仅作接线判定。

## 切分与硬件绑定（2026-11-16）

逻辑身份：`mbist/mbist_pipe_frontend`；生成 top：`MbistPipeFrontend`。

源码位置：`utility/src/main/scala/utility/mbist/MbistPipeline.scala:164`。

实例样本：`XSTop.core_with_l2.core.frontend.inner_mbistPl`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
