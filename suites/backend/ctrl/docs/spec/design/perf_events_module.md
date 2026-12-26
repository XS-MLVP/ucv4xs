# perfEventsModule — Design spec

验证侧合同，待设计方确认。基线：`public-9b0eeb0a5` / DefaultConfig。

## 职责与上下游

`NewCSR/PFEvent.scala:18` 并列实例化 24 个本地事件配置镜像。父级比较分发地址并形成写使能，
本模块保存一项配置、连续输出读值，不解码地址、不累加事件，也不自行提交溢出。

## 接口、配置与合法输入

`clock` 上升沿写入，`reset` 异步高有效；`w_wen` 选择是否写入 `w_wdata[63:0]`。
`rdata[63:0]` 无握手。任意 64 位均可作为写数据，非法算子是有定义的 WARL 输入。

## 行为要求、时序与并发

- PE-01：复位立即清零，优先于写；非复位且写禁止时保持；写数据不旁路到读口。
- PE-02：写 OF/五个 inhibit 位 [63:58] 和四个 10 位 EVENT [39:0]；[57:55] 始终读零。
- PE-03：OPTYPE0/1/2 分别占 [44:40]、[49:45]、[54:50]。0/1/2/4 表示 OR/AND/XOR/ADD，
  其余编码只保留该字段前值，不能阻止其余字段更新。

## 依据与待确认问题

`NewCSR/MachineLevel.scala:862` 的 MhpmeventBundle 和 OPTYPE 定义位域及值集，
`NewCSR/CSRModule.scala:10` 规定按字段独立更新；复位类型取自 release 端口与敏感列表。
本合同不推断各事件编号在特定监视器中是否可选。

## 切分与硬件绑定（2026-11-16）

逻辑身份：`ctrl/perf_events_module`；生成 top：`perfEventsModule`。

源码位置：`src/main/scala/xiangshan/backend/fu/NewCSR/CSRModule.scala:10`。

实例样本：`XSTop.core_with_l2.core.frontend.inner_pfevent.perfEvents_0`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
