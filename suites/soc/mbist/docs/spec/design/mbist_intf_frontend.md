# MbistIntfFrontend — Design spec

验证侧合同，待设计确认。`public-9b0eeb0a5` / DefaultConfig。

## 职责与上下游

`Frontend.scala:305` 连接单路 `MbistInterface` 与 `MbistPipeFrontend`。本切点是标准接口和
流水线端之间的组合适配器，不是 MBIST 控制器或 SRAM。父级将控制器侧设为 `DontCare`，
所以直接给该侧输入是独立接口验证，不是整机可达性的证据。

## 接口、配置与合法输入

向前：阵列编号 8 位、广播/请求/写使能/读使能各 1 位、掩码 76 位、读写地址各 10 位、
写数据 192 位。反向：应答 1 位和读数据 192 位。所有信号按无符号二值检查。独立检验
全部控制组合的布线，包括未请求时的非零载荷和同时读写，不将其解释为合法存储器操作。

## 行为要求、时序与并发

- MI1：每个前向字段无损到达流水线 0，不因请求、地址、使能、掩码或应答而门控。
- MI2：单路常选中，读数据和应答无条件返回标准接口，不得依赖请求或读使能。
- MI3：无时钟、复位及握手存储。两方向独立，同次稳定后反映新值，地址和宽数据不互换。

## 依据与待确认问题

依据 `utility/src/main/scala/utility/mbist/MbistPipeline.scala:27` 的标准端口和 `:52` 的
单路选择规则、`MbistBus.scala:52` 的流水线字段。多路解码、后级锁存和阵列读写需另验。

## 切分与硬件绑定（2026-11-16）

逻辑身份：`mbist/mbist_intf_frontend`；生成 top：`MbistIntfFrontend`。

源码位置：`utility/src/main/scala/utility/mbist/MbistPipeline.scala:52`。

实例样本：`XSTop.core_with_l2.core.frontend.inner_mbistIntf`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
