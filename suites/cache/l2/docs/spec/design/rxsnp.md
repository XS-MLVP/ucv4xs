
# rxsnp 设计规格

## 范围、基线与输入

本规格面向 `l2/rxsnp` 的 ToffeeUT 复验。当前基线由 `baseline.json`、`ucagent-ut.yaml` 与 `ut_project/results/input_inventory.json` 绑定：公开主线 `public-9b0eeb0a5`，XiangShan commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，配置 `DefaultConfig`，生成 top `RXSNP`。本工作区只提供 RTL 与工程元数据，没有独立的设计文档、协议摘录、队列流控合同或父级消费合同；因此下文的 RTL 行为均为 `inferred` 候选，外部语义保持 `open`，不得作为独立正确性证明。

当前输入闭包为三个无显式参数模块：

| 层级与节点 | 源码 | 物理行数 | SHA-256 | 责任 |
| --- | --- | ---: | --- | --- |
| 顶层 `RXSNP` | `inputs/rtl/RXSNP.sv` | 1313 | `c5e77e6dda02c0e169003a9c7936e8f80e4e4351e3c71f0f522bc2fd1d235f90` | SNP 入口、16 槽阻断判定、释放边带生成和任务出口 |
| `RXSNP.queue`，类型 `Queue2_CHISNP` | `inputs/rtl/Queue2_CHISNP.sv` | 155 | `e21f7645febfab89f008a49da4d98aeaa6569102dfea83e5509dbd580c2f5a58` | 2 项 FIFO、入口与出队握手、保存字段选择 |
| `RXSNP.queue.ram_ext`，类型 `ram_2x98` | `inputs/rtl/ram_2x98.sv` | 92 | `f9a1c86dae1de62aaa1abfb5213742bf367297b3402b1cac996cf590858f15b3` | 2 × 98 位本地存储，无复位 |

闭包共 1560 个物理行，与 `COVERAGE-POLICY.json` 一致。构建配方在 `ucagent-ut.yaml` 中以 `RXSNP.sv` 为 source file，显式列入另外两个文件，无宏、include、timing 或参数覆盖；默认 native seed 1、单 worker。

## 来源核对与历史快照差异

`previous_project` 是只读历史资产快照，`baseline.json` 将其结论标为 `prior_verdict: INCOMPLETE`、`prior_scope: asset snapshot only`。历史设计和验证文档记载旧基线为 `public-292ba8ef6`，其闭包为 1544 行；本轮输入为 `public-9b0eeb0a5` 且闭包为 1560 行，差 16 行。`previous_project` 未包含旧 RTL 字节，因此本阶段不能给出逐行 diff，不能把历史测试、覆盖或模型结果绑定到新基线。

已核对的节点对应仅限当前源码结构：

| 历史引用或节点 | 当前对应 | 处理 |
| --- | --- | --- |
| `RXSNP` 地址、身份与出口映射，历史引用约 `RXSNP.sv:1164-1295` | 当前 `RXSNP.sv:1180-1311`，整体后移 16 行 | 需按当前 RTL 重新核对映射语义；旧行号不构成当前证据 |
| 历史 `Queue2_CHISNP` 候选队列 | 当前 `Queue2_CHISNP.sv:77-153` | 结构仍为 2 项 FIFO，但必须在新构建上重跑后才可形成当前动态证据 |
| 历史 `ram_2x98` 节点 | 当前 `ram_2x98.sv:60-91` | 结构仍为 2 × 98 位无复位存储，需随新闭包重新构建 |
| 历史 slice 0 层次路径 | 当前仅确认 DUT `l2/rxsnp` 与 top `RXSNP` | 当前输入不含 Scala 源或实例层次清单，精确系统切点保持 `open` |

历史规格、独立模型、检查器、覆盖定义、已支持场景和失败线索可作为复用候选，但必须逐项按当前 RTL、同轮原生构建和实际节点重新建立证据；旧收据、旧波形和旧包不得判新基线通过。

## 责任边界与主要风险

RXSNP 本层消费 `io_rxsnp` SNP 请求，依据 16 组 `io_msInfo_*` 当前输入及每槽上一时钟沿的 `w_replResp` 历史，决定任务交付、阻断等待和命中释放边带。队列容量、入口接收与任务出口是两个独立握手：入口许可只由队列容量产生，任务许可同时受阻断判定与 `io_task_ready` 影响。RequestArb、MSHRCtl、MainPipe 的合法状态来源、真实消费语义以及 CHI 端到端响应不在本层可观察范围内。

主要风险如下：

1. 当前没有独立规格或协议材料。全部叶级细节只能先作为 RTL 候选；缺少来源的 expected、状态合法性和端到端终态必须保持 `open`。
2. 历史快照使用不同基线且缺少旧 RTL，不能证明 16 行变化对控制或数据路径无影响，也不能继承旧覆盖、旧 PASS 或旧失败归因。
3. `io_rxsnp` 的有效载荷中 `qos`、`ns`、`doNotGoToSD`、`mpam_perfMonGroup`、`mpam_partID` 和 `mpam_mpamNS` 未进入队列保存字段；输出 `off` 只由地址低 3 位派生并补零，`addr[4:3]` 不在出口出现。其协议语义和是否应由父级承接均未确认。
4. 阻断判定组合依赖 16 个槽及其上一沿历史，且存在请求、替换、CMO 重叠。必须避免沿后采样、把当前 `w_replResp` 误当作上一沿历史，以及把入口满态、内部阻断、目标背压混为同一等待原因。
5. 释放元数据由多个匹配槽的位图归并，输出索引采用固定优先级而非唯一性证明；生产端是否保证单命中、槽复用及状态原子性尚未确认。
6. 队列指针异步复位，RAM 内容与两组 16 位替换历史寄存器不复位；热复位隔离和复位后的历史采样边界没有系统合同。
7. `tagErr`、`dataErr` 仅随释放元数据可见，当前输入不含错误源合法性、MainPipe 消费、异常优先级和原请求端恢复证据。
8. 当前输入不含 `XSCache` 生产者约束，无法仅凭端口名称判定 opcode、转发字段、属性组合或撤回窗口的合法域。

## 本层候选行为与开放责任

下表将应有行为按当前能力的可见风险拆分。`inferred` 只表示可从当前 RTL 静态推导的候选，不能替代独立 oracle；`open` 专栏说明需要上游、下游或负责人补充的合同。

| 行为族 | 本层责任与当前候选 | 主要边界或承接方 | 关联要求 |
| --- | --- | --- | --- |
| 入口到出口交接 | 以两侧独立握手记录接受和交付，按接受顺序关联身份与可观察字段 | 入口保持、撤回及目标背压规则待合同确认 | R-HANDOFF |
| 两项队列 | 非空才可交付，非满才可接收；空态不直通，满态不因同沿出队而接收，单项可同沿更新 | 进度与容量合同开放 | R-QUEUE, O-QUEUE-CONTRACT |
| 保存字段 | 只保存 `srcID/txnID/fwdNID/fwdTxnID/opcode/addr/retToSrc/traceTag` | 被省略属性由谁消费尚未确认 | R-FIELDS, O-PROTOCOL |
| 阻断门控 | 有效队首在任一槽满足请求、替换或 CMO 候选条件时不得交付；当前 `w_replResp` 只在下一边沿进入历史 | 槽生命周期、合法重叠及恢复规则开放 | R-BLOCK, O-MSHR |
| 释放边带 | 交付沿输出匹配位图归并的命中、索引、方向、带数据及完整元数据；无命中时命中位为 0 | 单命中唯一性、槽复用及父级消费开放 | R-RELEASE, O-MSHR, O-PARENT-CONSUME |
| 地址与消息映射 | 输出 `tag=addr[44:15]`、`set=addr[14:5]`、`off={addr[2:0],3'b0}`、`chiOpcode={2'b0,opcode}`，身份字段原样保存 | CHI 合法域、关键块与 opcode 语义开放 | R-ADDRESS, O-PROTOCOL, O-PARENT-CONSUME |
| 复位 | 队列占用异步清零；RAM 与历史寄存器不复位；首个新入口沿会采样当前替换响应 | 平台热复位、已交付任务隔离开放 | R-RESET, O-RESET-SYSTEM |
| 错误元数据 | 匹配槽的 `tagErr/dataErr` 随释放元数据传播，不直接形成独立错误响应 | 故障注入合法性与端到端错误恢复开放 | R-ERROR, O-PARENT-CONSUME |

## 覆盖目标与退出约定

本任务必须完成设计、验证规格、环境、事务 API、独立模型或性质、检查器、覆盖定义、场景实现、受管新构建、冒烟、定向运行、稳定全量运行、原生覆盖审阅和最终证据复核。不得用旧收据、旧构建或旧结果替代当前基线的新证据。

覆盖与功能目标保持 `COVERAGE-POLICY.json` 与 `ucagent-ut.yaml` 的原值：

- 原始原生行覆盖必须以未排除任何点的 `hit/found` 计算，达到 `>=60%` 即达成本批比例门槛，恰好 60% 合格。
- 分支与翻转必须继续采集、报告和逐项审阅，但比例为 0 只表示取消比例硬门槛，不表示可以删除计数、伪造豁免或跳过审阅。
- 每个正权重覆盖组、点和交叉继续采用 `toffee-default-goals` 的 100% 默认目标，除非验证合同有充分独立依据宣告其他目标；不得为变绿删点、缩小交叉、降低目标或扩大排除范围。
- 所有必验场景、功能目标、真实 FAIL/ERROR/XFAIL/SKIP/UNCERTAIN、Checker 诊断和逐项缺口审查必须保留。达到行覆盖比例后，只补未完成的必验义务和证据要求，不为提高百分比额外重跑。
- 可披露的残余必须给出证据、影响、承接层、关闭条件和下一动作；登记残余、完成工作流或退出码为 0 均不等于硬件行为通过。

交付分为两个不同结论：

1. **ToffeeUT 复验交付**：在受管工作流、当前基线新构建、真实执行和证据审计完成后，可交付报告。报告必须如实列出已执行与未执行场景、PASS/FAIL/ERROR/XFAIL/SKIP/UNCERTAIN 数量、原始行覆盖率、功能覆盖缺口、未确认要求及残余。满足本批行覆盖门槛和完整审阅后，存在真实设计失败或开放范围不得被改写为通过，但可以作为带证据的未完成硬件验收结果披露。
2. **硬件验收通过**：要求所有必验行为在当前基线、合法输入域和独立 oracle 下真实执行并通过，无未偿还事务、阻塞性 OPEN、未审必验覆盖缺口或设施首错。当前缺少独立规格和父级/系统合同，故本阶段不宣称硬件验收通过，也不授权在证据不足时自行扩大合法输入域。

成功条件未要求“消除所有 OPEN 或达到 100% 原生行覆盖”。若后续发现改变这一边界所必需的外部合同缺失，只保留具体 `open` 项、所需材料、影响范围与下一动作，不以猜测补成 `confirmed`。

## 顶层接口、时钟与实例边界

本轮输入没有提供 Scala 源、上层实例清单、端口 CSV 或上下游 RTL。下表的名称、方向和位宽是对当前 `RXSNP.sv` 的静态核对，只能作为 `inferred` 接口事实；精确系统切点、实例名和生产者归属仍保持 `open`。

| 端口组 | 从 `RXSNP` 看的方向与位宽 | 声明数 | 本层语义 |
| --- | --- | ---: | --- |
| `clock`、`reset` | 两个 1 位输入 | 2 | `clock` 在上升沿推进队列与历史；`reset` 高有效，只异步复位 `Queue2_CHISNP` 的三个占用寄存器 |
| `io_rxsnp_*` | `ready` 输出 1 位；`valid` 输入；载荷输入 `qos[3:0]`、`srcID[10:0]`、`txnID[11:0]`、`fwdNID[10:0]`、`fwdTxnID[11:0]`、`opcode[4:0]`、`addr[44:0]`、`ns`、`doNotGoToSD`、`retToSrc`、`traceTag`、`mpam_perfMonGroup`、`mpam_partID[8:0]`、`mpam_mpamNS` | 16 | SNP 入口。仅 `valid && ready` 的真实上升沿形成接受；`ready` 只表示队列未满，不含下游许可或阻断原因 |
| `io_task_*` | `ready` 输入 1 位；`valid` 输出；载荷输出 `set[9:0]`、`tag[29:0]`、`off[5:0]`、四类命中标志、`snpHitReleaseIdx[7:0]`、16 位拆分释放元数据、四个消息身份字段、`chiOpcode[6:0]`、`retToSrc`、`traceTag` | 27 | SNP 任务出口。仅 `valid && ready` 的真实上升沿形成交付；`valid=0` 或等待沿的裸载荷不具有任务消费语义 |
| `io_msInfo_0..15_*` | 每槽 27 个输入：`valid`、`set[9:0]`、`reqTag[29:0]`、`willFree`、`aliasTask`、`blockRefill`、`meta_dirty`、`meta_state[1:0]`、`meta_clients`、`meta_alias[1:0]`、`meta_prefetch`、`meta_prefetchSrc[3:0]`、`meta_accessed`、`meta_tagErr`、`meta_dataErr`、`meta_cdpPfDepth[1:0]`、`metaTag[29:0]`、`dirHit`、`w_grantfirst`、`s_release`、`s_cmoresp`、`s_cmometaw`、`w_releaseack`、`w_replResp`、`w_rprobeacklast`、`replaceData`、`releaseToClean` | 432 | 16 槽当前状态快照。槽上的 `valid` 是状态位，不是与 RXSNP 之间的握手；本层只读这些输入，没有对 MSHRCtl 的接受、拒绝或响应端口 |
| 合计 | 450 个输入、27 个输出 | 477 | 端口数量来自当前声明逐项计数；端口存在不证明上游生产或下游消费语义 |

当前实例闭包是 `RXSNP.queue`（`Queue2_CHISNP`）及其 `ram_ext`（`ram_2x98`）。`Queue2_CHISNP` 将 98 位项按 `{srcID[10:0], txnID[11:0], fwdNID[10:0], fwdTxnID[11:0], opcode[4:0], addr[44:0], retToSrc, traceTag}` 打包，RAM 在 `do_enq` 的上升沿写入、由读地址组合读出，解包时恢复上述八字段。`ram_2x98` 没有 `reset` 端口；`R0_en` 与 `R0_clk` 虽有端口且被连接，但当前模块的 `R0_data = Memory[R0_addr]` 不读取这两个输入，只有 `W0_clk` 上升沿且 `W0_en=1` 才写存储。该未使用读口控制是当前 RTL 的结构事实，是否有意不属于已验证协议。

上下游责任按当前可见边界分开：

| 边界 | 当前闭包内可确认的事实 | 本层责任 | 叶级之外的承接与状态 |
| --- | --- | --- | --- |
| SNP 生产者到入口 | `io_rxsnp` 有独立 `valid/ready`，`ready=~full` | RXSNP 按队列容量接受，不产生额外响应 | 历史快照把上游称为 XSCache/OpenLLC，但本轮无同基线 producer 源；保持、撤回、信用、编码与属性合法域见 O-QUEUE-CONTRACT、O-PROTOCOL |
| MSHRCtl 状态到 `io_msInfo` | 16 组输入无 ready 或逐槽响应 | RXSNP 使用当前快照和本地上一沿 `w_replResp` 计算阻断、释放 | 谁写槽、何时复用、多命中是否可达及恢复时限未随本轮输入提供，见 O-MSHR |
| 任务出口到消费者 | `io_task` 有独立 `valid/ready`，`valid=~empty && !blocked` | RXSNP 负责叶级交付、字段映射和当沿释放边带 | 历史快照把消费者称为 RequestArb SinkB/MainPipe；本轮无实际捕获、响应和原请求端证据，见 O-PARENT-CONSUME |
| 平台复位 | 顶层仅一个 `reset`，直接连到队列；RAM、历史无复位 | RXSNP 负责本地占用清除和复位采样边界 | 热复位隔离、已交付事务取消或完成及恢复路径见 O-RESET-SYSTEM |

## 候选阻断、释放与观察公式

以下符号均由当前 RTL 读写关系推导，是后续模型和检查点的候选规则，不是独立正确性证明。令 `S=task_set=addr[14:5]`、`T=task_tag=addr[44:15]`，`n=0..15`，字段名前缀 `io_msInfo_n_bits_` 省略。令 `H_block[n]` 与 `H_nest[n]` 分别表示 `replaceBlockSnpMask_REG_*`、`replaceNestSnpMask_REG_*` 中上一时钟沿保存的 `w_replResp[n]`。两个历史组无复位，当前时沿读取旧寄存器值，并在每个上升沿将当前 `w_replResp[n]` 写入两组寄存器，复位为高时也如此。

三类候选阻断逐槽计算：

```text
B_req[n]  = valid[n] & (set[n] == S) & (reqTag[n] == T)
          & (w_grantfirst[n] | (aliasTask[n] & ~w_rprobeacklast[n]))
          & (blockRefill[n] | w_releaseack[n]) & ~willFree[n]

B_repl[n] = valid[n] & (set[n] == S) & (metaTag[n] == T)
          & ~dirHit[n] & (|meta_state[n]) & s_cmoresp[n] & w_replResp[n]
          & (~w_rprobeacklast[n] | w_releaseack[n] | ~H_block[n])
          & ~willFree[n]

B_cmo[n]  = valid[n] & dirHit[n] & (|meta_state[n]) & ~s_cmoresp[n]
          & (~s_release[n] | ~w_rprobeacklast[n] | ~s_cmometaw[n])
          & ~willFree[n]

blocked   = OR_n(B_req[n] | B_repl[n] | B_cmo[n])
```

`B_cmo[n]` 不比较 `set` 或 `metaTag`，不能在独立模型中擅自加地址匹配；`B_repl[n]` 同时直接读取当前 `w_replResp[n]` 和上一沿 `H_block[n]`。队列出口连接为 `queue_deq_ready=io_task_ready & ~blocked`、`io_task_valid=(~empty) & ~blocked`；因此阻断同时压低 `io_task_valid` 和内部出队触发。空态与阻断态在出口都表现为 `io_task_valid=0`，需要与已经接受但未交付的独立账和槽输入联合区分。

释放候选逐槽使用另一组上一沿历史：

```text
M[n] = valid[n] & (set[n] == S) & (metaTag[n] == T)
     & (~dirHit[n] | ~s_cmoresp[n]) & (|meta_state[n])
     & H_nest[n] & w_rprobeacklast[n] & ~w_releaseack[n]

snpHitRelease         = |M
snpHitReleaseToInval  = |(M & ~releaseToClean)
snpHitReleaseToClean  = |(M & releaseToClean)
snpHitReleaseWithData = |(M & replaceData)
```

`snpHitReleaseIdx` 高 4 位恒为零，低 4 位在槽 0 到 14 中取最低命中索引，否则固定输出 15。因而无命中时 `Idx=15`，槽 15 命中时也为 15，必须与 `snpHitRelease` 联读。拆分元数据是对所有 `M[n]` 的按位 OR：单命中时至多一个槽参与，无命中时全零；结构上允许多个 `M[n]` 同高并由 OR 合并，生产可达性、唯一性和父级消费方式仍为 OPEN。当前沿的新 `w_replResp` 不直接进入本沿的 `M[n]`，而是在沿后更新 `H_nest[n]`。

入口有效载荷的保存与公开观察面如下：

| 输入字段 | 接受后观察 | 结论 |
| --- | --- | --- |
| `srcID[10:0]`、`txnID[11:0]`、`fwdNID[10:0]`、`fwdTxnID[11:0]` | 同宽原样进入队列并由任务输出 | 完整可观察，需绑定同一已接受身份 |
| `opcode[4:0]` | `chiOpcode[6:0] = {2'b00, opcode[4:0]}` | 5 位值可观察，高 2 位由当前绑定固定为零 |
| `addr[44:0]` | `tag[29:0]=addr[44:15]`、`set[9:0]=addr[14:5]`、`off[5:0]={addr[2:0],3'b000}` | `addr[4:3]` 不在任何任务输出中；其路由或父级重建责任未确认 |
| `retToSrc`、`traceTag` | 同宽原样输出 | 完整可观察 |
| `qos[3:0]`、`ns`、`doNotGoToSD`、`mpam_perfMonGroup`、`mpam_partID[8:0]`、`mpam_mpamNS` | 不写入 98 位项，任务输出也无对应字段 | 当前叶级未证明这些属性的后续处理，不得把未输出当作无需处理 |

`io_task_bits_*` 是组合输出，当前 RTL 没有用 `io_task_valid` 对外部载荷做门控；观察器只能在真实 `io_task_valid && io_task_ready` 的上升沿消费载荷与释放边带。`io_msInfo_*`、`reset` 或目标背压变化造成的等待沿只记录前态和原因，不能形成一次新的交付或错误消费。

## 时钟、复位与采样时序

1. 测试在 `clock` 低相驱动下一沿的输入并等待组合稳定，在紧接的上升沿之前一次性保存两侧 `valid/ready`、队首期望、当前 16 槽状态、上一沿历史、`reset` 和所有相关载荷。该沿前快照用于判定随后上升沿的接受与交付；更新后的队列占用和 `H_block/H_nest` 只用于下一沿。
2. `Queue2_CHISNP` 的 `enq_ptr_value`、`deq_ptr_value` 与 `maybe_full` 使用 `posedge clock or posedge reset`。`reset` 变高会立即把队列置为空；复位期间不把入口或出口双高记为新业务事务。由于 `do_enq=~full & io_enq_valid` 且队列在复位中为空，复位为高时的时钟上升沿仍满足 `do_enq`，RAM 可在 `W0_clk` 上写入；这些内容不会使队列变为非空，但说明“队列清空”不等于“RAM 被复位”。
3. `ram_2x98` 的写发生在 `do_enq` 对应的上升沿，读数据由 `R0_addr=deq_ptr_value` 组合给出，独立于 `R0_en`、`R0_clk`。RAM 初值与复位后残留内容没有接口复位保证，空态时不得比较读口数据；只有队列占用使一个项有效时才在真实交付沿解释。
4. `H_block` 与 `H_nest` 只在 `posedge clock` 更新，不受 `reset` 控制；上电后、首个上升沿前的历史值也不是当前接口定义的确定值。任一上升沿（包括复位保持期间）都采样当前 `w_replResp`，所以复位释放后的首个新入口接受沿也会刷新历史，该沿发生时的交付机会仍使用沿前历史，后续沿才使用该沿采样值。
5. 当前 RTL 没有固定最短交付延迟、最大等待时限或“valid 必须持续到 ready”的内部保证。前者可由队首占用和候选门控推导，后两者属于生产者、槽所有者和目标消费者合同，不能在检查器中凭实现猜测。

## 结构化设计合同

```yaml
kind: design
dut: rxsnp
behavior_groups:
  - id: G-QUEUE
    behavior: SNP 从入口队列接受后按顺序交给任务出口，并在可观察保存字段上保持身份和顺序
    source: inputs/rtl/Queue2_CHISNP.sv#L77-L153; inputs/rtl/RXSNP.sv#L1180-L1214
    responsibility: RXSNP 内的 Queue2_CHISNP 负责两项 FIFO 和字段选择；输入保持、撤回、进度及最终系统消费由上游和下游承接
    requirements:
      - R-HANDOFF
      - R-QUEUE
      - R-FIELDS
      - O-QUEUE-CONTRACT
  - id: G-BLOCK
    behavior: 非空队首在 16 槽当前状态和上一沿替换响应的候选阻断条件成立时等待，解除后继续交付
    source: inputs/rtl/RXSNP.sv#L871-L1130; inputs/rtl/RXSNP.sv#L1210
    responsibility: RXSNP 计算叶级阻断门控；MSHRCtl 提供合法槽生命周期，RequestArb 提供目标许可
    requirements:
      - R-BLOCK
      - O-MSHR
  - id: G-RELEASE
    behavior: 匹配槽集合生成释放命中位、索引、方向、带数据提示及完整元数据；错误位随该元数据传播
    source: inputs/rtl/RXSNP.sv#L596-L868; inputs/rtl/RXSNP.sv#L1214-L1310
    responsibility: RXSNP 提供交付沿边带；唯一命中、槽复用、父级采样和错误端到端处置不在叶级单独证明
    requirements:
      - R-RELEASE
      - R-ERROR
      - O-MSHR
      - O-PARENT-CONSUME
  - id: G-MAP
    behavior: SNP 身份、opcode 和编码地址映射到任务字段，并明确被省略或被裁剪的接口字段
    source: inputs/rtl/RXSNP.sv#L869-L870; inputs/rtl/RXSNP.sv#L1201-L1312
    responsibility: RXSNP 保存并映射公开字段；CHI/平台定义合法协议域，RequestArb/MainPipe 负责后续消费
    requirements:
      - R-ADDRESS
      - R-FIELDS
      - O-PROTOCOL
      - O-PARENT-CONSUME
  - id: G-RESET
    behavior: 队列在异步复位时撤销未交付占用，本地历史在时钟沿继续采样，新事务使用复位后的新采样
    source: inputs/rtl/Queue2_CHISNP.sv#L77-L100; inputs/rtl/RXSNP.sv#L1097-L1130; inputs/rtl/ram_2x98.sv#L60-L91
    responsibility: RXSNP 仅证明本地队列与历史边界；热复位隔离及已交付系统事务由平台和父级承接
    requirements:
      - R-RESET
      - O-RESET-SYSTEM
requirements:
  - id: R-HANDOFF
    statement: 当前 RTL 候选将入口容量、出口门控和两次所有权交接分开，io_rxsnp_ready 等于队列非满，io_task_valid 等于队列非空且 blocked 为假，内部 queue_deq_ready 等于 io_task_ready 且 blocked 为假；只有上升沿前两侧各自 valid 与 ready 同高才分别形成接受和交付
    precondition: reset 为低；已接受身份账、当前队首、两侧引脚和 16 槽状态在沿前已知；生产者保持或撤回与目标进展由独立的 O-QUEUE-CONTRACT 界定
    observation: 在非复位上升沿前同时采样 reset、io_rxsnp_valid/ready、io_task_valid/ready、入口全部字段、任务公开字段、当前槽状态及 H_block/H_nest，分别记账接受和交付，只从真实任务握手消费任务载荷
    timing: ready 与 valid 是沿前组合结果，事件在随后上升沿结算；空态同沿接受不得直通本次交付，入口等待与出口阻断或背压分别保留
    source: inputs/rtl/RXSNP.sv#L1180-L1214; inputs/rtl/Queue2_CHISNP.sv#L144-L145
    basis: inferred
    next_action: 取得同基线接口时序与生产者保持或撤回合同，并用新原生构建的真实事务验证两侧独立握手
  - id: R-QUEUE
    statement: Queue2_CHISNP 候选为两项 FIFO，由 1 位 enq/deq 指针与 maybe_full 表示占用并由 ram_2x98 保存 98 位项；do_enq 等于非满且入口 valid，do_deq 等于出口 ready 且队列非空。空态无直通；满态即使同沿出队也在沿前满态下拒绝新项；单项可同沿交付旧首并接受新尾
    precondition: 从 reset 后已知空态开始，覆盖空、单项、满、同沿入出、多次指针回绕、目标背压及解除；不得读取 DUT 内部指针作为期望
    observation: 每沿比较真实两侧握手与独立 FIFO 账，检查旧首先于同沿新项、顺序、无重复、无丢失、无未授权额外任务以及受控解除后的排空；空态 RAM 载荷不作比较
    timing: 入出触发和占用更新按沿前状态结算；do_enq 在 W0_clk 上升沿写 RAM，队首由 R0_addr 组合读出，更新后的占用只用于下一沿
    source: inputs/rtl/Queue2_CHISNP.sv#L77-L153
    basis: inferred
    next_action: 取得队列容量、生产者保持或撤回和进展界限合同后，用当前构建验证边界、回绕与 RAM 读写责任
  - id: R-FIELDS
    statement: 当前 RTL 仅将 srcID、txnID、fwdNID、fwdTxnID、opcode、addr、retToSrc 与 traceTag 按 98 位布局写入队列；qos、ns、doNotGoToSD、mpam_perfMonGroup、mpam_partID 与 mpam_mpamNS 不进入保存任务
    precondition: 在非复位且输入实际被接受的窗口提交来源、地址、消息身份和属性均可区分的合法输入；省略属性的协议责任仍按 O-PROTOCOL 管理
    observation: 接受沿保存完整输入快照，交付沿比较全部保存字段、组合后的 chiOpcode 与被省略字段在任务公开观察面不存在的事实；不得从 RTL 反推被省略字段无需下游处理
    timing: 接受沿将 98 位项写入 RAM，对应身份首次真实交付沿比较；等待期间未握手的组合输出与空态 RAM 数据不形成观察结论
    source: inputs/rtl/Queue2_CHISNP.sv#L126-L153
    basis: inferred
    next_action: 由 CHI、平台和父级负责人确认六组被省略属性的责任归属与消费路径
  - id: R-BLOCK
    statement: 当前 RTL 对非空队首按正文 B_req、B_repl、B_cmo 三组逐槽候选求 OR；任一 16 槽候选成立即 blocked，io_task_valid 为低且内部 queue_deq_ready 被压低；全部候选为假后仍须 io_task_ready 才形成交付
    precondition: 已接受可区分队首；当前 16 槽输入、H_block/H_nest 上一沿值、目标许可和队列占用已知；槽状态合法性、候选可达性与重叠解除不由 RTL 自证
    observation: 沿前同时计算并保留 B_req/B_repl/B_cmo 分项，采样队首身份、16 槽当前输入、w_replResp 当前值、上一沿 H_block、两侧 valid/ready，并区分空态、目标背压、三类阻断及重叠
    timing: 三类门控组合使用沿前当前槽输入；B_repl 直接使用当前 w_replResp 与上一沿 H_block；当前 w_replResp 在上升沿后同时成为下一沿 H_block 和 H_nest，B_req/B_repl/B_cmo 的解除不能早于输入沿
    source: inputs/rtl/RXSNP.sv#L871-L1130; inputs/rtl/RXSNP.sv#L1210
    basis: inferred
    next_action: 由 MSHRCtl 与 RequestArb 负责人确认槽状态转换、三类阻断公式的生产可达性、合法重叠及解除时机
  - id: R-RELEASE
    statement: 当前 RTL 按正文 M[n] 公式生成命中位图并输出 snpHitRelease、ToInval、ToClean、WithData、优先索引与 16 位拆分元数据；无命中时命中位为低且索引仍为 15，槽 15 命中时索引亦为 15，必须联读命中位
    precondition: 已接受队首并建立已知上一沿 H_nest；分别覆盖无命中、槽 0 到 15 的单命中、方向与带数据差分；多命中只作为结构候选，生产可达性保持开放
    observation: 在真实任务交付沿比较 snpHitRelease、四类命中相关信息、Idx 高四位为零与低四位优先级、全部拆分元数据，并与按 M[n] 从槽输入独立计算的结果比较；等待沿不作交付消费
    timing: M[n] 使用沿前槽输入与上升沿前已保存的 H_nest；当前沿的新 w_replResp 不直接进入本沿 M[n]，只在沿后更新 H_nest
    source: inputs/rtl/RXSNP.sv#L596-L868; inputs/rtl/RXSNP.sv#L1214-L1310
    basis: inferred
    next_action: 取得 MSHR 单命中、槽复用和父级消费合同，区分生产可达多命中与隔离结构诊断
  - id: R-ERROR
    statement: 当前 RTL 仅把被 M[n] 选中的匹配槽 meta_tagErr 与 meta_dataErr 并入释放元数据；无命中时结果为零，单命中时等于该槽值，结构上的多命中结果按位 OR
    precondition: 在同一合法队首和已知 H_nest 下成对设置匹配槽、非匹配槽及无效槽的 tagErr/dataErr，并保留单命中与多命中结构对照
    observation: 真实任务交付沿比较释放元数据中的错误位及所属身份；非匹配有效槽、无效槽和等待沿的裸错误位不得被解释为已交付错误
    timing: 错误位只随本沿 M[n] 及其任务握手形成观察；无命中或阻断等待不形成错误消费，生产侧注入与下游恢复属开放合同
    source: inputs/rtl/RXSNP.sv#L708-L868; inputs/rtl/RXSNP.sv#L1301-L1310
    basis: inferred
    next_action: 由错误链路与 MainPipe 或原请求端负责人确认合法故障注入、多命中语义、优先级、响应和恢复终态
  - id: R-ADDRESS
    statement: 当前 RTL 将保存的 45 位 SNP 地址映射为 tag[29:0]=addr[44:15]、set[9:0]=addr[14:5] 和 off[5:0]={addr[2:0],3'b000}；chiOpcode 为 7 位零扩展的 5 位输入 opcode，四个消息身份字段原样输出，addr[4:3] 不进入任务输出
    precondition: 合法 SNP 输入已实际接受；使用可区分地址位、身份和 opcode 并由独立地址模型计算公开字段；关键块、off 单位和被省略路由位的协议含义按 O-PROTOCOL 确认
    observation: 在任务真实交付沿读取 tag、set、off、chiOpcode、srcID、txnID、fwdNID、fwdTxnID，与独立映射比较，并明确记录 addr[4:3] 的无任务观察面
    timing: 输入在接受沿与身份绑定，字段只在对应任务的真实交付沿比较；目标背压和阻断等待不改变独立账
    source: inputs/rtl/RXSNP.sv#L869-L870; inputs/rtl/RXSNP.sv#L1201-L1312
    basis: inferred
    next_action: 由 CHI 协议及 RequestArb 或 MainPipe 负责人确认行号、关键块、off 单位和 addr[4:3] 的重建或消费语义
  - id: R-RESET
    statement: 当前 RTL 的高有效异步 reset 只清空队列 enq/deq 指针和 maybe_full；RAM 与两组 16 位替换响应历史不复位。reset 为高时的上升沿仍可向 RAM 写入，H_block/H_nest 仍采样当前 w_replResp
    precondition: 分别在空、未满、已满前态施加跨越与不跨越时钟沿的复位，复位期间记录引脚但不把业务握手计入接受或交付，并在复位后送与旧身份可区分的新请求
    observation: 采样 reset、io_rxsnp_ready、io_task_valid、两侧握手、新旧身份和持续空窗口；外部可观察本地队列撤销与新事务，RAM 与历史只在有可靠绑定观察或后续端口效果时检查，不为内部状态伪造读点
    timing: 队列占用由 reset 高异步清除；历史只在 clock 上升沿更新且不受 reset 控制；复位释放后的首个入口接受沿刷新历史，其交付机会仍使用该沿前历史，后续沿才使用新样本
    source: inputs/rtl/Queue2_CHISNP.sv#L77-L100; inputs/rtl/RXSNP.sv#L1097-L1130; inputs/rtl/ram_2x98.sv#L60-L91
    basis: inferred
    next_action: 结合 RXSNP.sv 的 L1097-L1130 与 ram_2x98.sv 的 L60-L91 取得平台热复位隔离和父级已交付事务合同，并在新构建上核对撤销与历史边界
  - id: O-QUEUE-CONTRACT
    statement: 入口 valid/ready 的保持、撤回、credit、无饥饿和进展时限，以及目标侧等待后恢复的合法条件尚未由独立材料定义
    precondition: 需要父级生产轨迹和队列接口合同
    observation: 结合入口与任务两侧连续沿历史及真实等待原因，区分生产可达时序与叶级端口压力
    timing: 在取得合同前不把任意保持或撤回序列声明为产品合法输入
    source: pending-parent-queue-contract
    basis: open
    next_action: 请队列/父级接口负责人提供同基线合法握手合同及可重放轨迹
  - id: O-PROTOCOL
    statement: 普通、转发和特殊 SNP 的 opcode、属性组合、地址关键块和合法 producer 约束尚未定义
    precondition: 需要锁定基线的 CHI 协议条款与缓存发送端可达规则
    observation: 同时记录原始 5 位 opcode、全部属性、地址和消息身份，区分协议允许域与当前生产者可达域
    timing: 在接受沿分类输入域，在对应任务交付沿比较输出；无独立依据的组合只能作为隔离诊断
    source: pending-chi-protocol-and-producer
    basis: open
    next_action: 请 CHI/缓存平台负责人提供可追溯协议摘录与同基线 producer 轨迹
  - id: O-MSHR
    statement: 16 个 MSHR 槽的合法状态转换、互斥/多命中、槽复用历史归属、阻断重叠和恢复时限尚未独立定义
    precondition: 需要 MSHRCtl 状态机和同基线真实槽生命周期轨迹
    observation: 联合记录槽写者、当前输入、上一沿历史、RXSNP 交付和下游捕获，逐身份核对槽归属
    timing: 合法跨越当前槽状态与上一沿历史的边界需由槽所有者合同确定
    source: pending-mshr-lifecycle-contract
    basis: open
    next_action: 请 MSHRCtl、RequestArb 与 MainPipe 负责人提供同基线状态转换和消费合同
  - id: O-RESET-SYSTEM
    statement: 当前未定义热复位时队列内未交付事务与已交付父级事务的隔离、取消和恢复终态
    precondition: 需要平台复位时序、隔离使能和父级在途任务合同
    observation: 除叶端复位外，还需采集父级接收、后续响应/回收和新旧身份边界
    timing: 复位生效、隔离起止和恢复路径均须依据系统合同，不能由叶端清空现象替代
    source: pending-system-reset-contract
    basis: open
    next_action: 请平台复位负责人与父级消费者提供同基线热复位轨迹和逐身份终态规则
  - id: O-PARENT-CONSUME
    statement: 任务字段在 RequestArb/MainPipe 中的地址重建、唯一命中消费、释放元数据、错误处理及最终 CHI 响应尚未由本层端口证明
    precondition: 需要父级实际捕获点、消费信号和端到端响应观察
    observation: 将 RXSNP 交付身份与父级实际采用字段及原请求端终态关联
    timing: 仅在叶级任务握手之后继续追踪，不以叶级交付替代系统完成
    source: pending-parent-consumer-contract
    basis: open
    next_action: 请 RequestArb、MainPipe 与原请求端负责人提供同基线消费规则和联合轨迹
checkpoints:
  - id: C-HANDOFF
    requirement: R-HANDOFF
    stimulus: 在 reset=0、已知空态和无候选阻断下用可区分 SNP 连续提交，覆盖目标背压、阻断等待及恢复，并按 O-QUEUE-CONTRACT 记录生产者保持或撤回
    observation: 同一上升沿前采样 reset、io_rxsnp_valid/ready、io_task_valid/ready、入口完整字段、任务公开字段、当前 16 槽状态及 H_block/H_nest；只在各侧真实握手消费字段
    comparison: 以独立身份账分别结算接受与交付；空态同沿接受不得形成本次交付，等待沿裸载荷不计交付，所有已接受身份必须按序兑现或按已确认复位规则取消
  - id: C-QUEUE
    requirement: R-QUEUE
    stimulus: 从 reset 后空态建立单项、满态、同沿入出、连续吞吐、目标等待、恢复和多次指针回绕，并保留真的非复位稳定输入
    observation: 每沿记录两侧 valid/ready、沿前独立占用和队首身份；不在空态比较 RAM 载荷，不从 DUT 指针抄期望
    comparison: 按沿前占用核对满态同沿仍拒绝新项、空态无直通、单项可同沿交付旧首并接受新尾；检查顺序、无重复、无丢失、无额外输出和受控解除后的排空
  - id: C-FIELDS
    requirement: R-FIELDS
    stimulus: 构造 srcID、txnID、fwdNID、fwdTxnID、opcode、addr、retToSrc、traceTag 以及 qos、ns、doNotGoToSD、mpam_perfMonGroup、mpam_partID、mpam_mpamNS 均可区分的输入，并保证输入在接受前符合其独立合法域
    observation: 在接受沿绑定完整输入快照，在对应任务真实交付沿采样上述八个保存字段以及公开任务载荷；逐一确认六组未保存属性在 io_task 端口没有观察面
    comparison: 将八个保存字段与独立接受账逐身份比较并确认组合 chiOpcode 和地址映射一致；六组省略属性的父级或平台责任保留在 O-PROTOCOL，本次已接受探测身份全部交付或按已确认复位规则取消，不把不可观察写成 PASS
  - id: C-BLOCK
    requirement: R-BLOCK
    stimulus: 在已知队首、当前槽输入与上一沿 H_block 下分别形成 B_req、B_repl、B_cmo、三者部分重叠和全部解除，并保留空态与目标背压对照
    observation: 沿前计算并记录三类分项，采样队首 set/tag、16 槽的 valid/set/reqTag/metaTag/w_grantfirst/aliasTask/w_rprobeacklast/blockRefill/w_releaseack/dirHit/s_cmoresp/s_release/s_cmometaw/meta_state/willFree/w_replResp、上一沿 H_block、两侧握手和目标许可；特别记录 B_cmo 不依赖 set/tag 匹配
    comparison: 按独立候选公式比较 blocked、io_task_valid 与内部出队触发；任一阻断存在时不得交付，全部解除且目标许可后才允许唯一交付，空态和目标背压不得误判为阻断，本次已接受探测身份全部结清
  - id: C-RELEASE
    requirement: R-RELEASE
    stimulus: 在已知 H_nest 和当前槽状态下覆盖无命中、槽 0 到 15 的单命中及方向、带数据和十组元数据字段差分；另保留多命中结构隔离样本并标明其不可达性未确认
    observation: 在任务真实交付沿采样 snpHitRelease、ToInval、ToClean、WithData、Idx 高四位与低四位，以及 Meta_dirty/state/clients/alias/prefetch/prefetchSrc/accessed/tagErr/dataErr/cdpPfDepth 的全部 16 位拆分元数据，并同步保存 H_nest 和当前 w_replResp
    comparison: 以独立 M[n] 对照命中、方向、带数据和按位 OR 元数据；无命中时 hit 为 0 且 Idx 固定 15，槽 15 命中须凭 hit 区分，确认当前 w_replResp 不直接污染本沿 M[n]，本次探测身份全部交付或按已确认复位规则取消
  - id: C-ERROR
    requirement: R-ERROR
    stimulus: 在匹配槽、非匹配有效槽和无效槽中成对扫 tagErr/dataErr 四种组合，保留无阻断、阻断和目标背压对照，并另列多命中结构样本
    observation: 在真实任务交付沿比较 meta_tagErr、meta_dataErr 和任务身份；等待沿只记录输入与 M[n] 变化而不消费错误位
    comparison: 无命中时两位为零，单命中时精确等于匹配槽；非匹配或无效槽不得进入 M[n]，结构多命中按位 OR 仅作候选诊断，不能替代端到端错误合同；本次探测身份全部交付或按已确认复位规则取消
  - id: C-ADDRESS
    requirement: R-ADDRESS
    stimulus: 使用 tag、set 和低地址可区分的输入，同时改变身份、opcode、retToSrc 与 traceTag 以检测串线，并包含 addr[4:3] 差分隔离样本
    observation: 在对应任务真实交付沿读取 tag、set、off、chiOpcode、四个消息身份字段、retToSrc 与 traceTag；记录 addr[4:3] 不在任务输出
    comparison: 与独立位域模型比较 tag=addr[44:15]、set=addr[14:5]、off 为低三位左移、chiOpcode 为 5 位零扩展；addr[4:3] 的协议和父级重建责任保持 O-PROTOCOL，本次探测身份全部交付或按已确认复位规则取消
  - id: C-RESET
    requirement: R-RESET
    stimulus: 在空、单项和满的已知前态施加不跨沿与跨时钟沿的 reset，复位保持期间改变入口和 w_replResp，释放后发送与旧事务可区分的新 SNP
    observation: 记录 reset、io_rxsnp_ready、io_task_valid、两侧握手、旧或新身份以及持续空窗口；RAM 和两组历史仅在取得可靠绑定观察时检查，否则只记录外部效果
    comparison: 复位后旧未交付身份不再交付，新身份按序完成且持续空窗口无旧身份重现；区分队列立即清空、RAM 可能在复位高沿写入、历史持续采样和首个新入口沿刷新样本四种边界
  - id: C-QUEUE-CONTRACT
    requirement: O-QUEUE-CONTRACT
    stimulus: 在合同到达后回放真实入口保持、撤回及目标恢复轨迹，并与端口压力样本分开
    observation: 记录连续沿的入口与目标 pin、接受/交付事件及等待原因
    comparison: 按版本化队列合同核对合法域、进展和取消；合同到达前不得把任意输入序列升级为产品行为
  - id: C-PROTOCOL-DOMAIN
    requirement: O-PROTOCOL
    stimulus: 从同基线 CHI 与 producer 证据构造普通、转发、特殊、属性正反和关键块样本
    observation: 保留完整原始字段、分类依据和接受/交付事件，隔离协议允许域与当前可达域
    comparison: 在接受沿绑定原始输入，在交付沿核对任务输出，并以独立协议和 producer 合同判定合法域；未知编码或翻转只作诊断，不计正常功能通过
  - id: C-MSHR-LIFECYCLE
    requirement: O-MSHR
    stimulus: 从真实槽生命周期轨迹回放唯一命中、槽复用、阻断重叠、部分解除和恢复
    observation: 联合记录 MSHRCtl 写者、槽事务标识、当前状态、上一沿历史、RXSNP 两侧握手及下游实际捕获
    comparison: 以独立槽所有者合同检查唯一性、历史归属与合法转换；未经确认的多命中不通过猜测关闭
  - id: C-RESET-SYSTEM
    requirement: O-RESET-SYSTEM
    stimulus: 按平台合同建立队列未交付与父级已交付两类旧身份后施加热复位，并继续观察恢复路径
    observation: 联合采样 reset、隔离使能、叶端握手、父级响应/回收及新旧身份
    comparison: 按系统合同逐身份确认取消、完成或恢复，禁止旧身份重现和已交付义务静默丢失
  - id: C-PARENT-CONSUME
    requirement: O-PARENT-CONSUME
    stimulus: 将同一已交付任务的 tag/set/off、身份和释放元数据追踪至 RequestArb/MainPipe 实际采用点及其响应终点
    observation: 联合叶端任务握手、父级字段重建、实际采样、响应发送和原请求端消费
    comparison: 使用同基线父级消费合同与独立地址/身份模型逐项核对；叶级端口可见不替代父级消费和系统终态
```


## 规格复核记录

本次复核对照当前输入闭包 `inputs/rtl/RXSNP.sv`、`inputs/rtl/Queue2_CHISNP.sv` 与 `inputs/rtl/ram_2x98.sv` 的实际读写关系，逐项核对 5 个行为族、13 条 requirements 与 13 个 checkpoints。当前为 derive 输入，没有可逐物理行审阅的独立协议或父级文本规格，因此不补造逐行映射；所有本层候选继续标记为 `inferred`，外部责任继续标记为 `open`。

复核确认当前公式与源码一致：`B_req` 使用 `set/reqTag`、授权、refill/release 与 `willFree` 条件；`B_repl` 直接使用当前 `w_replResp` 和上一沿 `H_block`；`B_cmo` 不比较 `set/metaTag`；`M[n]` 只使用上一沿 `H_nest`，并按最低索引优先输出命中槽。地址映射、98 位保存布局、六组未保存属性、`addr[4:3]` 缺口、异步清队列、RAM 无复位和两组历史持续采样均与当前 RTL 一致。

复核中修正了来源定位和检查点精度：

- 将 `G-QUEUE` 与 `R-HANDOFF` 的来源补到 `Queue2_CHISNP.sv` 的容量/握手逻辑；将 `G-BLOCK/R-BLOCK` 的来源补到 `io_task_valid` 出口门控。
- 将 `G-RELEASE/R-RELEASE/R-ERROR` 的来源补到释放标志、索引和元数据的输出装配段；将 `G-MAP/R-ADDRESS` 补到 `task_set/task_tag` 派生与队列输出连接段。
- 将 `G-RESET/R-RESET` 的来源补到 `RXSNP` 的历史寄存器和 `ram_2x98` 的存储写口；`C-FIELDS`、`C-BLOCK`、`C-RELEASE` 已展开实际端口字段并写明身份结清义务，`C-ERROR` 与 `C-ADDRESS` 补写同类完成义务。

仍需外部材料确认的事项保持 `O-QUEUE-CONTRACT`、`O-PROTOCOL`、`O-MSHR`、`O-RESET-SYSTEM` 与 `O-PARENT-CONSUME`；本复核只确认设计规格、功能分组、要求和检查点之间的一致性，不代表动态验证或硬件验收通过。
