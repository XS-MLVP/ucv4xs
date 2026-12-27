
# rxsnp 验证规格

本规格绑定公开主线 `public-9b0eeb0a5`、XiangShan commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`、`DefaultConfig` 和当前三模块闭包 `RXSNP`、`Queue2_CHISNP`、`ram_2x98`。行为依据来自[设计规格](../design/rxsnp.md)、`baseline.json` 和当前 RTL 指纹；本轮 `derive` 输入没有独立协议、队列流控、MSHR 生命周期或父级消费文档，因此本规格中的本层细节仍是 `inferred` 候选，外部语义保持 `open`。

本阶段只维护计划中的场景、合法边界、独立判据、完成义务和结果域处置。结构化状态只使用 `planned`、`gap`、`na`、`out-of-domain`，场景处置只使用 `active`、`deferred`、`out-of-domain`。`planned` 表示后续需要执行和比较的计划，不表示已经观察到硬件行为；本文件不预写任何尚未执行的执行结论。

## 范围、结果域与责任

| 行为族 | 本层可观察结果域 | 关联要求 | 本层之外或尚未证明 |
| --- | --- | --- | --- |
| 入口到出口交接 | 接受事件、等待保持、目标背压、唯一交付、复位取消、持续空窗 | R-HANDOFF | 生产者保持/撤回策略、进展时限由 O-QUEUE-CONTRACT 承接 |
| 两项队列 | 空态、单项、满态、同沿入出、回绕、顺序、重复或丢失 | R-QUEUE | 队列容量与进展的独立合同仍待确认 |
| 保存字段与地址映射 | 八个保存字段、身份、opcode 零扩展、tag/set/off 切分、省略字段的本地观察面 | R-FIELDS, R-ADDRESS | CHI 合法域、关键块、`addr[4:3]` 和六组省略属性的消费责任由 O-PROTOCOL、O-PARENT-CONSUME 承接 |
| 阻断门控 | 空态、目标背压、B_req、B_repl、B_cmo、重叠、部分解除和全部解除 | R-BLOCK | 槽状态合法性、生产可达性和恢复时限由 O-MSHR 承接 |
| 释放与错误元数据 | 无命中、槽 0 到 15 单命中、方向、带数据、索引、十组元数据、错误位 00/01/10/11 | R-RELEASE, R-ERROR | 单命中唯一性、槽复用、多命中生产可达性、父级消费和端到端错误恢复仍开放 |
| 复位 | 异步清队列、复位高跨沿、旧身份取消、新身份交付、历史继续采样、RAM 空态不比较 | R-RESET | 平台热复位隔离、已交付父级事务终态和系统恢复由 O-RESET-SYSTEM 承接 |

响应结果域只取本 DUT 实际存在的边界：入口接受与拒绝、任务交付与等待、空态与阻断及目标背压的区分、释放无命中与单命中、错误位四种组合、复位取消和新身份完成。RXSNP 没有 CHI 响应端口、原请求端完成端口、MSHR 写回端口或父级消费观察端口，这些结果不能在叶级自证。

## 硬件事务与采样约定

1. **源事务。** 测试中的源角色在 `clock` 低相驱动 `io_rxsnp_valid` 和 `io_rxsnp_bits_*` 的完整 14 个输入字段，并在组合稳定后等待下一个 `clock` 上升沿。只有 `reset=0` 且沿前 `io_rxsnp_valid && io_rxsnp_ready` 同时为高时，才记一次入口接受；`io_rxsnp_ready` 是队列非满的组合电平，不是单独的事务。计划中的本地场景只在等待期间保持 valid 和载荷不变；生产者撤回、信用和保持合同仍由 O-QUEUE-CONTRACT 管理，不把任意撤回序列当作产品合法反例。

2. **目标事务。** 测试中的接收端角色在低相驱动 `io_task_ready`，在上升沿前读取组合输出 `io_task_valid`、`io_task_bits_*`。只有 `reset=0` 且沿前 `io_task_valid && io_task_ready` 同时为高时，才记一次交付；`io_task_valid` 与 `io_task_ready` 是电平，真实事件是上升沿握手。`io_task_valid=0`、目标背压、阻断等待或复位保持期间出现的裸组合载荷都不构成交付，也不消费错误位或释放元数据。当前 RTL 没有固定最短交付延迟，也不提供无限等待或进展时限的内部证明。

3. **MSHR 状态角色。** 测试中的 MSHRCtl 角色把 `io_msInfo_0_*` 到 `io_msInfo_15_*` 当作当前槽状态输入，其中 `io_msInfo_n_valid` 是状态位而不是握手。每个上升沿前保存全部 16 槽的当前 `valid/set/reqTag/metaTag`、阻断相关控制位和元数据；`w_replResp` 的上一沿样本由检查器独立保存为 `H_block[n]` 与 `H_nest[n]`，不得读取 DUT 内部 `replaceBlockSnpMask_REG_*` 或 `replaceNestSnpMask_REG_*` 作为期望。当前沿比较完成后，才把当前 `w_replResp` 写入下一沿历史；复位为高时历史仍按每个 `clock` 上升沿更新。

4. **阻断候选。** 令队首的 `S=io_task_bits_set`、`T=io_task_bits_tag`，检查器对 16 个槽独立计算：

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

这些公式只从当前 RTL 推导，属于候选刻画；场景用它们生成可区分的门控样本和等待原因，不把公式本身当成已确认的外部协议。

5. **释放与错误候选。** 同一队首和上一沿 `H_nest[n]` 下，检查器独立计算 `M[n] = valid[n] & (set[n] == S) & (metaTag[n] == T) & (~dirHit[n] | ~s_cmoresp[n]) & (|meta_state[n]) & H_nest[n] & w_rprobeacklast[n] & ~w_releaseack[n]`。命中、方向、带数据、优先索引和十组元数据只在真实 `io_task_valid && io_task_ready` 的上升沿与任务身份一起比较；无命中时命中位为低且索引仍为 15，槽 15 命中时索引也为 15，必须联读命中位。结构多命中按位 OR 只作隔离诊断，不替代单命中唯一性或父级消费合同。

6. **复位与沿相位。** `reset` 是异步高有效输入；它立即清空队列的占用寄存器，但不复位 RAM 内容或两组历史。检查器在低相施加复位，分别覆盖不跨时钟沿和跨一个或多个时钟上升沿的情况；`reset=1` 时不把任何入口或出口握手记成业务接受或交付。复位释放后，第一个新入口接受沿仍使用沿前历史，当前 `w_replResp` 在该沿之后才成为下一沿历史。空态不得比较 RAM 裸读数据，也不能从内部读口推断复位前残留内容。

7. **沿前快照。** 每个场景在低相改变输入，等待组合稳定，并在紧邻的上升沿之前一次性记录 `reset`、两侧 `valid/ready`、完整入口载荷、任务公开输出、16 槽当前输入和检查器自己的上一沿历史。先按沿前独立账判定本沿交付的旧首，再结算同沿新接受；沿后的寄存器变化只供下一沿使用。检查器不以 DUT 内部指针、RAM 数组、历史寄存器或覆盖率命中作为期望。

## 独立 oracle、合法边界与完成义务

| Oracle ID | 独立输入与比较方式 | 适用要求 | 适用范围与限制 |
| --- | --- | --- | --- |
| O-LEDGER | 仅由真实接受沿的入口快照建立按序身份账，记录复位段、待交付、已交付和取消 | R-HANDOFF, R-QUEUE, R-FIELDS, R-ADDRESS, R-RESET | 证明本层顺序、唯一性和身份结清；不证明生产者保持、信用或父级消费 |
| O-BITFIELD | 独立位域模型计算 `tag=addr[44:15]`、`set=addr[14:5]`、`off={addr[2:0],3'b000}`、`chiOpcode={2'b0,opcode}`，逐身份比较四个消息身份字段、`retToSrc` 和 `traceTag` | R-FIELDS, R-ADDRESS | 位域规则来源是当前候选规格，仍需 O-PROTOCOL 和 O-PARENT-CONSUME 确认协议与消费语义 |
| O-GATE | 由沿前 16 槽快照、队首 S/T 和检查器上一沿 `H_block` 独立计算 B_req/B_repl/B_cmo，再与 `io_task_valid`、目标许可和交付事件比较 | R-BLOCK | 是 RTL 候选刻画，不是已确认的 MSHRCtl/RequestArb 生产合同；槽生命周期归 O-MSHR |
| O-RELEASE | 由沿前 16 槽快照、队首 S/T 和检查器上一沿 `H_nest` 独立计算 M[n]、标志、优先索引、十组元数据和错误位 | R-RELEASE, R-ERROR | 单命中结果可做本地区分；多命中、错误注入合法性、消费和恢复仍为开放范围 |
| O-RESET | 按复位时间戳、真实握手、旧身份和新身份账检查取消、重新交付、历史相位与持续空窗 | R-RESET | 只覆盖叶端可观察效果；RAM 内容和平台热复位终态需外部观察 |
| O-EXT | 尚无独立材料 | O-QUEUE-CONTRACT, O-PROTOCOL, O-MSHR, O-RESET-SYSTEM, O-PARENT-CONSUME | 保留 `gap` 或 `out-of-domain`，不得用 DUT 自身行为制造 expected |

## 独立模型落点与性质自检

`ut_project/model.py` 只从已登记或已接受公开输入的规范化快照建立 expected：`Snoop` 以 48 位物理字节地址和测试台 UID 建立身份，输入线网保存 `address >> 3` 的 45 位字地址；任务坐标以字节为单位，按 `tag=wire_addr[29:15]`、`set=wire_addr[14:5]`、`off={wire_addr[2:0],3'b0}` 和 `chiOpcode={2'b0,opcode}` 独立计算。`RxsnpModel` 仅维护 offered、accepted、delivered、withdrawn、cancelled 与待交付队列，并显式约束队列容量为 2；满态即使同沿目标交付也不接收新入口。它不读取 DUT 内部指针、RAM、历史寄存器或任务实际输出。

`ut_project/checker.py` 只消费沿前公开快照和检查器自己上一沿保存的 `H_block`/`H_nest`。阻断和释放分别按 O-GATE/O-RELEASE 的公开字段计算；任务载荷只在 `io_task_valid && io_task_ready` 的真实沿结算，错误元数据只从匹配槽的位图归并。实际值仅作为被比较对象，不能反向生成 expected。复位路径分别记录已接受项取消和未接受 offer 撤回，并把“叶级队列清空”与 O-RESET-SYSTEM 的系统终态分开。

固定已知样本与单位边界如下，答案均由独立字面量给出，不调用被测投影函数生成：

| 样本 | 48 位字节地址 | 独立任务坐标（src/txn/opcode/tag/set/off） | 目的 |
| --- | --- | --- | --- |
| A | `0x004AB300` | `0x123/0xE56/0x1B/0x12/0x2B3/0x00` | 12 位 txn、5 位 opcode 零扩展与一般地址 |
| B | `0x00800200` | `0x234/0x678/0x08/0x20/0x002/0x00` | 不同 tag/set 与低偏移零值 |
| C | `0x00C00328` | `0x345/0xFAB/0x09/0x30/0x003/0x28` | 非零字节偏移和身份字段差分 |
| A-offset | `0x004AB320` | `0x123/0xE56/0x1B/0x12/0x2B3/0x20` | 字地址到字节偏移的单位换算 |
| A-alt-address | `0x004AB3C0` | 与 A 的本地任务映射相同 | 区分未进入任务端口的字地址低两位与已观察字段 |

模型与比较链自检位于 `ut_project/tests/test_rxsnp_model.py`，标记为 `selftest + modelcheck`，不构造 native DUT、不采样功能覆盖。根 `ut_project/conftest.py` 的 `reference_model` fixture 为每个请求用例创建独立的 `RxsnpModel`，并在正常完成或异常退出时通过 `finally` 清理账本；`reference_expected` 提供同一独立源事务到 expected 的答案入口。自检专门以跨参数化案例复用 UID 的方式验证状态隔离，并验证 `close()` 幂等清空全部账本视图。正向控制验证按序接受/同沿旧首交付、满态拒绝、撤回与取消分离、安静窗口、三类阻断、上一沿 `H_nest` 命中、边界槽 15、无命中索引 15 与多命中隔离归并。错误算法控制与正向样本使用相同前态，并逐项要求被预定 Scoreboard 拒绝：

| 错误算法 | 对应正确规则 | 预期拒绝点 |
| --- | --- | --- |
| 把 45 位字地址直接当字节偏移、强制 offset 为 0、把 offset 折入 set | `off={addr[2:0],3'b0}` 且 set 仅取 `addr[14:5]` | `rxsnp task mapping` |
| 将 5 位 opcode 符号扩展、把 12 位 txn 截断为 11 位、交换 src/txn | 零扩展且四个消息身份字段按原身份保存 | `rxsnp task mapping` |
| 无命中时输出索引 0、虚报命中或把非匹配错误位传播到任务 | 无命中索引 15、命中与元数据只由匹配槽归并 | `rxsnp release metadata` |
| 把当前 `w_replResp` 当作上一沿 `H_nest` | 本沿释放只看沿前历史，当前值仅提交给下一沿 | `rxsnp release metadata` |
| 满两项时仍报告 `io_rxsnp_ready=1` | 容量 2 且满态不因同沿交付而接收 | `rxsnp queue handshake` |

每次错误对照被拒绝后，检查器必须保留旧首待交付状态；随后在同一前态输入正确样本应通过并只交付一次。该成对控制只证明独立模型与比较链能识别所列错误规则，不能证明这些候选规则本身已获独立协议确认，也不构成 RTL mutation coverage、MSHR 生命周期、父级消费或系统复位通过证据。所有 O-* 外部缺口继续保留。

合法边界按保守方式构造：本地 active 场景从复位后的已知空态开始，或在明确指定的单项/满项前态开始；等待中的源载荷保持不变，目标许可由接收端角色显式驱动。单槽定向场景把其他槽置为无效或不匹配，不把任意 16 槽组合宣称为生产可达；多命中样本只用于隔离诊断，不纳入产品行为完成结论。输入地址、opcode、属性和身份使用可控的边界与单比特差分值，但不凭端口存在推断协议合法域。复位场景只改变 `reset` 和受控槽/入口引脚，不假定平台隔离已经存在。

每个 active 场景的 completion 都要求：停止发新后，先解除本场景制造的受控阻断或目标背压，再在有限观察窗口内把每个实收身份结清为恰好一次交付，或按已声明的复位规则取消；不得有重复、越序、额外任务或未结清旧身份。阻断等待和释放诊断场景还要在解除后保留至少一个安静沿，核对没有把等待沿误算成交付。时间窗口用于实验完成性检查，不宣称 DUT 具有固定的无饥饿时限。

## 等价类、结果域和定向抽样

| 行为族 | 正常完成域 | 等待、阻断或背压域 | 释放、错误或映射域 | 复位或取消域 | 外部或未证明域 |
| --- | --- | --- | --- | --- | --- |
| G-QUEUE | S-HANDOFF-EDGE、S-QUEUE-EDGE、S-QUEUE-WRAP (`planned`) | S-HANDOFF-WAIT (`planned`)；S-QUEUE-CONTRACT (`gap`) | S-FIELDS-SAVE、S-FIELDS-OMIT、S-ADDRESS-MAP (`planned`/`gap`) | S-RESET-QUEUE (`planned`) | S-QUEUE-PRODUCER-POLICY (`out-of-domain`) |
| G-BLOCK | S-BLOCK-REQ/REPL/CMO 的解除后交付 (`planned`) | S-BLOCK-REQ/REPL/CMO/OVERLAP (`planned`)；S-MSHR-LIFECYCLE (`gap`) | S-RELEASE-NOHIT/SINGLE (`planned`) | S-RESET-HISTORY (`planned`) | S-MSHR-OWNER (`out-of-domain`) |
| G-RELEASE | S-RELEASE-NOHIT/SINGLE、S-ERROR-SINGLE (`planned`) | S-ERROR-MASK 的阻断等待 (`planned`) | S-RELEASE-HISTORY、S-RELEASE-MULTI、S-ERROR-MULTI (`planned` 诊断与 `gap` 合法性) | S-RESET-QUEUE (`planned`) | S-MSHR-OWNER、S-CHI-END-TO-END (`out-of-domain`) |
| G-MAP | S-FIELDS-SAVE、S-ADDRESS-MAP (`planned`) | 等待后保持旧首字段 (`planned`) | S-FIELDS-OMIT (`planned` 本地观察与 `gap` 语义) | S-RESET-HISTORY (`planned`) | S-PRODUCER-LEGALITY、S-CHI-END-TO-END (`out-of-domain`) |
| G-RESET | S-RESET-QUEUE (`planned`) | 复位保持期间无业务事件 (`planned`) | S-RESET-HISTORY、S-RESET-RAM (`planned`/`gap`) | S-RESET-QUEUE、S-RESET-HISTORY (`planned`) | S-SYSTEM-RESET-OWNER (`out-of-domain`) |

大空间不要求全笛卡尔积。队列维度用空、单项、满、同沿入出、目标背压和多次回绕覆盖状态等价类；阻断维度用单槽单条件、边界槽 0/7/15、三类阻断的两两与三者重叠、部分解除和全部解除覆盖高风险交叉；释放维度用无命中、槽 0 到 15 的逐槽单命中、方向/带数据差分、四类 `w_replResp` 历史转移和十组元数据的单字段与全字段差分覆盖；映射维度用字段边界值、全零/全一、单比特差分和 `addr[4:3]` 差分覆盖。后续随机场景只能补充上述等价类，不能替代独立预期、完成义务或必验边界。

## 未分类项、缺口和残余

| 缺口 | 当前影响 | 承接方与关闭条件 |
| --- | --- | --- |
| 生产者保持、撤回、信用和进展时限未定义 | 不能把任意 valid 撤回或长等待升级为产品合法行为 | 队列/父级接口负责人提供同基线握手合同和可重放轨迹；关闭 O-QUEUE-CONTRACT |
| opcode、属性和地址关键块合法域未定义 | 不能把当前可控差分输入宣称为完整协议合法域 | CHI/平台负责人提供版本化协议摘录与 producer 可达性证据；关闭 O-PROTOCOL |
| 六组未保存属性与 `addr[4:3]` 的后续责任未定义 | 本地只能证明任务端口没有对应字段，不能证明父级无需消费或如何重建 | RequestArb/MainPipe 与协议负责人提供消费和重建规则；关闭 O-PROTOCOL、O-PARENT-CONSUME |
| 多命中、槽复用和单命中唯一性未证明 | 多命中只作结构诊断，不能计为正常产品结果 | MSHRCtl/父级提供槽生命周期、唯一性和恢复合同；关闭 O-MSHR |
| 热复位隔离及已交付父级事务终态未定义 | 叶级队列清空不能证明系统取消或恢复完整 | 平台/父级提供隔离使能、在途事务和恢复轨迹；关闭 O-RESET-SYSTEM |
| 父级消费、错误恢复和 CHI 响应终态未观察 | 叶级任务握手和边带输出不能替代系统完成 | RequestArb/MainPipe/原请求端提供联合捕获与终态证据；关闭 O-PARENT-CONSUME |

上述缺口在后续运行中继续保留为 `gap` 或 `out-of-domain`，不会因场景标签命中、覆盖率或工作流完成而变成已验证行为。实际执行后的节点、波形窗口、原始覆盖和未结清项由后续阶段写入同轮证据，不回填到本阶段的计划状态。

## 事务 API 与阶段边界

事务 API 以完整快照而不是物理引脚作为输入。`Snoop` 必须显式提供当前源端口的全部 14 个字段，`SlotState` 必须显式提供单槽的全部 27 个字段，`DriveFrame` 必须携带目标许可和完整 16 槽状态；未知字段、缺失字段、非布尔控制位、越界位宽和未按 8 字节对齐的源地址在构造边界失败。`SlotState.idle()` 是显式声明的全零非有效槽值，不用于静默补全部分输入。这里的位宽和对齐检查不等于协议合法域；opcode、属性、关键块和 producer 可达性仍由 O-PROTOCOL 保持 `open`。

API 生命周期必须区分四个事件：`RxsnpEnv.offer(snoop)` 只登记下一沿待发射请求，不直接驱动引脚，也不代表 DUT 接受；`await RxsnpEnv.step(...)` 在低相驱动一帧、采样沿前快照并推进恰好一个上升沿，只有 `CheckedEdge.accepted` 对应非复位的源侧真实握手，`CheckedEdge.delivered` 对应非复位的目标侧真实握手，`target_valid=1` 而 `target_ready=0` 只表示等待；`await RxsnpEnv.finish(...)` 只结清本地接受/交付/取消账本并核对安静窗口，不制造响应或复位，也不调用原生 `DUT.Finish()`；原生 cosim 结束仍由根 fixture 在会话退出后执行。

后续基础 API 测试所需的最小合法事务是一个完整 `Snoop`（48 位、8 字节对齐地址，显式给出全部属性）和 16 个显式空闲槽。独立预期不依赖参考模型或 DUT 实际输出：目标先保持 `ready=0` 时，第一沿只接受该 UID 且不得直通交付；下一沿释放 `ready=1` 后，同一 UID 只交付一次，任务身份、`chiOpcode` 和地址 `tag/set/off` 由已知输入字面量直接计算，空槽释放结果应为无命中且索引 15。该最小判据只用于核验 API 的发射、接受、响应和本地结束边界，不替代后续场景模板或覆盖完整功能矩阵。

```yaml
kind: verification
dut: rxsnp
behavior_matrix:
- scenario: S-HANDOFF-EDGE
  outcome: 空态同沿只接受，不直通本次交付
  status: planned
- scenario: S-HANDOFF-EDGE
  outcome: 目标背压期间不交付
  status: planned
- scenario: S-HANDOFF-EDGE
  outcome: 目标许可后队首唯一交付
  status: planned
- scenario: S-HANDOFF-EDGE
  outcome: 无真实握手不形成接受或交付
  status: planned
- scenario: S-HANDOFF-WAIT
  outcome: 空态、阻断和目标背压三类等待可区分
  status: planned
- scenario: S-HANDOFF-WAIT
  outcome: 解除阻断与背压后按序交付
  status: planned
- scenario: S-QUEUE-EDGE
  outcome: 空态无直通且只接受新项
  status: planned
- scenario: S-QUEUE-EDGE
  outcome: 单项同沿交付旧首并接受新尾
  status: planned
- scenario: S-QUEUE-EDGE
  outcome: 满态同沿只交付、不接受新入口
  status: planned
- scenario: S-QUEUE-EDGE
  outcome: 满态目标背压时不交付也不接收
  status: planned
- scenario: S-QUEUE-WRAP
  outcome: 多次指针回绕保持接受顺序
  status: planned
- scenario: S-QUEUE-WRAP
  outcome: 源无效时改变裸载荷不覆盖已保存项
  status: planned
- scenario: S-QUEUE-WRAP
  outcome: 部分身份相同仍按完整身份结清
  status: planned
- scenario: S-FIELDS-SAVE
  outcome: 八个保存字段在接受后逐项保持
  status: planned
- scenario: S-FIELDS-SAVE
  outcome: 四个消息身份字段无串线
  status: planned
- scenario: S-FIELDS-SAVE
  outcome: 目标等待后仍交付旧首保存字段
  status: planned
- scenario: S-FIELDS-OMIT
  outcome: 六组省略属性不出现在任务端口
  status: planned
- scenario: S-FIELDS-OMIT
  outcome: 省略属性下游消费责任
  status: gap
  reason: 缺少独立协议和父级消费合同，不能由任务端口无字段推断无需处理；由 O-PROTOCOL、O-PARENT-CONSUME 承接。
- scenario: S-FIELDS-OMIT
  outcome: 任务端口省略属性值比较
  status: na
  reason: io_task 端口没有 qos、ns、doNotGoToSD、mpam_perfMonGroup、mpam_partID、mpam_mpamNS 对应字段，不能构造任务侧值比较。
- scenario: S-ADDRESS-MAP
  outcome: tag、set、off 独立位域映射
  status: planned
- scenario: S-ADDRESS-MAP
  outcome: chiOpcode 为 5 位 opcode 零扩展
  status: planned
- scenario: S-ADDRESS-MAP
  outcome: 身份、retToSrc 和 traceTag 保持
  status: planned
- scenario: S-ADDRESS-MAP
  outcome: addr[4:3] 差分不改变本地任务可见映射
  status: planned
- scenario: S-ADDRESS-MAP
  outcome: addr[4:3] 的路由、关键块和父级重建语义
  status: gap
  reason: 当前端口没有 addr[4:3] 观察面，且缺少独立协议与父级重建合同；由 O-PROTOCOL、O-PARENT-CONSUME 承接。
- scenario: S-BLOCK-REQ
  outcome: B_req 全条件成立时阻断交付
  status: planned
- scenario: S-BLOCK-REQ
  outcome: 任一必要项解除或 willFree 后放行
  status: planned
- scenario: S-BLOCK-REQ
  outcome: 非匹配 set/reqTag 不形成 B_req
  status: planned
- scenario: S-BLOCK-REQ
  outcome: 槽 0、7、15 的边界行为一致
  status: planned
- scenario: S-BLOCK-REPL
  outcome: 当前 w_replResp 直接参与 B_repl
  status: planned
- scenario: S-BLOCK-REPL
  outcome: 上一沿 H_block 与当前值四类组合可区分
  status: planned
- scenario: S-BLOCK-REPL
  outcome: probe、releaseAck 和 willFree 条件解除后放行
  status: planned
- scenario: S-BLOCK-CMO
  outcome: 异址 CMO 条件成立时仍阻断
  status: planned
- scenario: S-BLOCK-CMO
  outcome: s_release、w_rprobeacklast、s_cmometaw 三项解除
  status: planned
- scenario: S-BLOCK-CMO
  outcome: dirHit、meta_state、s_cmoresp 负对照不阻断
  status: planned
- scenario: S-BLOCK-OVERLAP
  outcome: 双阻断部分解除仍保持等待
  status: planned
- scenario: S-BLOCK-OVERLAP
  outcome: 三类阻断重叠全部解除后交付
  status: planned
- scenario: S-BLOCK-OVERLAP
  outcome: 空态与目标背压不误报为阻断
  status: planned
- scenario: S-BLOCK-OVERLAP
  outcome: 槽生命周期和阻断重叠生产可达性
  status: gap
  reason: 缺少 MSHRCtl 合法状态转换和重叠可达性合同；由 O-MSHR 承接。
- scenario: S-RELEASE-NOHIT
  outcome: 无命中时 hit 与方向/带数据标志全零
  status: planned
- scenario: S-RELEASE-NOHIT
  outcome: 无命中与槽 15 命中需联读索引和 hit
  status: planned
- scenario: S-RELEASE-NOHIT
  outcome: 无命中时十组释放元数据全零
  status: planned
- scenario: S-RELEASE-SINGLE
  outcome: 槽 0 到 15 单命中索引正确
  status: planned
- scenario: S-RELEASE-SINGLE
  outcome: ToInval、ToClean、WithData 差分正确
  status: planned
- scenario: S-RELEASE-SINGLE
  outcome: 十组元数据按位宽传播
  status: planned
- scenario: S-RELEASE-SINGLE
  outcome: 槽 15 命中与无命中不混淆
  status: planned
- scenario: S-RELEASE-HISTORY
  outcome: M[n] 只使用上一沿 H_nest
  status: planned
- scenario: S-RELEASE-HISTORY
  outcome: 当前 w_replResp 不提前进入本沿 M
  status: planned
- scenario: S-RELEASE-HISTORY
  outcome: 四类历史转移的相位与结果一致
  status: planned
- scenario: S-RELEASE-MULTI
  outcome: 多命中结构位图按位 OR 并取最低索引
  status: planned
- scenario: S-RELEASE-MULTI
  outcome: 多命中生产可达性、唯一性和父级消费
  status: gap
  reason: 多命中可能只是结构路径，缺少 MSHRCtl 唯一性和父级消费合同；由 O-MSHR、O-PARENT-CONSUME 承接。
- scenario: S-ERROR-SINGLE
  outcome: 单命中 tagErr/dataErr 00/01/10/11 精确传播
  status: planned
- scenario: S-ERROR-SINGLE
  outcome: 错误位不改变任务交付资格
  status: planned
- scenario: S-ERROR-SINGLE
  outcome: 错误元数据与任务身份绑定
  status: planned
- scenario: S-ERROR-MASK
  outcome: 非匹配有效槽的错误位不污染任务
  status: planned
- scenario: S-ERROR-MASK
  outcome: 无效槽的错误位不污染任务
  status: planned
- scenario: S-ERROR-MASK
  outcome: 阻断等待沿不消费裸错误位
  status: planned
- scenario: S-ERROR-MASK
  outcome: 阻断解除后只传播匹配槽错误
  status: planned
- scenario: S-ERROR-MULTI
  outcome: 多匹配槽错误位按位 OR 的结构结果
  status: planned
- scenario: S-ERROR-MULTI
  outcome: 多命中故障注入合法性、优先级和恢复语义
  status: gap
  reason: 缺少独立故障注入和端到端错误恢复合同；由 O-MSHR、O-PARENT-CONSUME 承接。
- scenario: S-RESET-QUEUE
  outcome: 空态、单项、满态均异步清队列
  status: planned
- scenario: S-RESET-QUEUE
  outcome: 复位高跨时钟沿不形成业务接受或交付
  status: planned
- scenario: S-RESET-QUEUE
  outcome: 旧身份取消且复位后新身份交付
  status: planned
- scenario: S-RESET-QUEUE
  outcome: 持续安静窗口无旧身份重现
  status: planned
- scenario: S-RESET-HISTORY
  outcome: 复位不清历史且首沿使用沿前历史
  status: planned
- scenario: S-RESET-HISTORY
  outcome: 首沿后历史更新为当前 w_replResp
  status: planned
- scenario: S-RESET-HISTORY
  outcome: 复位窗内两组历史和 RAM 的直接内部读点
  status: gap
  reason: 公开端口无法单独绑定内部历史寄存器或 RAM 内容，缺少授权且可靠的内部分析读点；保留为观察缺口。
- scenario: S-RESET-RAM
  outcome: 复位后空态不产生任务或把 RAM 裸值当任务
  status: planned
- scenario: S-RESET-RAM
  outcome: 复位后新身份按自身保存字段正确读出
  status: planned
- scenario: S-RESET-RAM
  outcome: 复位高沿 RAM 写入及残留内容的内部可见性
  status: gap
  reason: ram_2x98 无复位但内部数组不在 DUT 公开端口上，空态不能以裸读口判定；需授权且有依据的内部观察。
- scenario: S-QUEUE-CONTRACT
  outcome: 生产者 valid 保持与撤回规则
  status: gap
  reason: 缺少同基线 producer 与队列接口合同，不能把任意保持或撤回序列升级为合法行为。
- scenario: S-QUEUE-CONTRACT
  outcome: 信用、无饥饿与进展时限
  status: gap
  reason: 当前没有独立队列进展合同，有限实验窗口不能替代无饥饿或最大等待时限要求。
- scenario: S-QUEUE-CONTRACT
  outcome: 满态同沿出队是否允许接受的外部合同
  status: gap
  reason: 当前只把 RTL 候选作为本地刻画，容量和同沿许可仍需队列/父级负责人独立确认。
- scenario: S-QUEUE-PRODUCER-POLICY
  outcome: 上游调度、信用和撤回策略
  status: out-of-domain
  reason: 由上游 producer/arbiter 负责，RXSNP 没有策略控制或拒绝响应端口；叶级接口合同仍由 S-QUEUE-CONTRACT 跟踪。
- scenario: S-PROTOCOL-DOMAIN
  outcome: opcode 合法域与保留/特殊编码
  status: gap
  reason: 缺少同基线 CHI/平台协议摘录和 producer 可达性证据。
- scenario: S-PROTOCOL-DOMAIN
  outcome: 属性合法组合与省略属性处理
  status: gap
  reason: 缺少协议属性规则及 RequestArb/MainPipe 对六组省略属性的消费证据。
- scenario: S-PROTOCOL-DOMAIN
  outcome: 地址关键块与 addr[4:3] 协议语义
  status: gap
  reason: 当前叶级端口没有 addr[4:3] 观察面，缺少独立协议和父级重建合同。
- scenario: S-PRODUCER-LEGALITY
  outcome: 上游 opcode、属性和地址编码生成
  status: out-of-domain
  reason: 由 XSCache/CHI producer 负责，RXSNP 无协议拒绝端口；叶级协议判定缺口仍由 S-PROTOCOL-DOMAIN 跟踪。
- scenario: S-MSHR-LIFECYCLE
  outcome: 16 槽合法状态转换与阻断重叠
  status: gap
  reason: 缺少 MSHRCtl 状态机和同基线槽写入轨迹，当前驱动只构造隔离样本。
- scenario: S-MSHR-LIFECYCLE
  outcome: 单命中唯一性与多命中可达性
  status: gap
  reason: 缺少槽所有者对唯一命中、多命中和恢复的合同。
- scenario: S-MSHR-LIFECYCLE
  outcome: 槽复用历史归属与恢复时限
  status: gap
  reason: 缺少跨请求槽复用和 w_replResp 历史归属的独立联合轨迹。
- scenario: S-MSHR-OWNER
  outcome: MSHRCtl 槽分配、状态写入、复用和退役
  status: out-of-domain
  reason: 由 MSHRCtl 槽所有者负责，RXSNP 只读快照且无写回端口；叶级生命周期验证缺口仍由 S-MSHR-LIFECYCLE 跟踪。
- scenario: S-RESET-SYSTEM
  outcome: 热复位隔离起止与历史可用窗口
  status: gap
  reason: 缺少平台复位隔离合同和父级在途事务观察。
- scenario: S-RESET-SYSTEM
  outcome: 已交付父级事务的取消、完成或恢复终态
  status: gap
  reason: 叶级队列清空不能证明已交付父级事务终态，缺少跨层联合轨迹。
- scenario: S-RESET-SYSTEM
  outcome: 复位后新身份和系统恢复路径
  status: gap
  reason: 缺少平台/父级恢复合同和逐身份终态证据。
- scenario: S-SYSTEM-RESET-OWNER
  outcome: 平台热复位隔离及父级恢复责任
  status: out-of-domain
  reason: 由平台和 RequestArb/MainPipe 系统所有者负责，超出 RXSNP 单层可观察范围；叶级验证缺口仍由 S-RESET-SYSTEM 跟踪。
- scenario: S-PARENT-CONSUME
  outcome: RequestArb/MainPipe 对 tag/set/off 与身份的采用
  status: gap
  reason: 缺少同基线父级实际捕获点、字段重建规则和消费观察。
- scenario: S-PARENT-CONSUME
  outcome: 释放与错误元数据的下游消费和响应
  status: gap
  reason: 叶级边带输出不证明父级消费、错误优先级或响应结果。
- scenario: S-PARENT-CONSUME
  outcome: 原请求端端到端终态
  status: gap
  reason: 缺少 CHI 响应和原请求端完成观察，当前无法由 RXSNP 任务握手证明系统完成。
- scenario: S-CHI-END-TO-END
  outcome: CHI 响应发送与原请求端完成
  status: out-of-domain
  reason: 由 RequestArb/MainPipe、CHI 链路和系统负责，RXSNP 没有响应或请求端端口；叶级消费缺口仍由 S-PARENT-CONSUME 跟踪。
scenarios:
- id: S-HANDOFF-EDGE
  requirement: R-HANDOFF
  stimulus: 从 reset=0 的已知空态开始，源角色在低相驱动 io_rxsnp_valid=1 和可区分的 A 完整 io_rxsnp_bits_*，接收端先令 io_task_ready=0；下一沿保持目标背压并观察 io_task_valid/ready，随后释放
    io_task_ready=1。另从空态做 A 与目标 ready 同沿、源 valid=0 且目标 ready=1、以及单项状态源 B valid=1 且目标 ready=1 的对照；16 槽均置无效。
  expected: 仅在非复位上升沿前 io_rxsnp_valid && io_rxsnp_ready 时接受 A/B，仅在 io_task_valid && io_task_ready 时交付。空态同沿接受不得在本次沿形成任务；目标 ready=0
    时不得交付；空态只有目标 ready 不产生任务；单项同沿只交付旧首并接受新项。等待沿出现的组合载荷不得被消费。
  oracle: O-LEDGER 由实收沿的入口快照建立身份账，独立于 DUT 指针和 RAM；两侧事件规则来自当前 R-HANDOFF 候选，属于 inferred 刻画。
  completion: 停止发新并保持 io_task_ready=1，确认每个实收身份恰好交付一次且顺序与账本一致；再保留至少一个安静上升沿，确认无重复、无未接受身份和额外交付。
  status: active
- id: S-HANDOFF-WAIT
  requirement: R-HANDOFF
  stimulus: 从空态实收 A 后，接收端以 io_task_ready=0 保持目标背压，再由 MSHRCtl 角色通过 io_msInfo_n_* 制造一个 B_req 或 B_cmo 阻断并保持多沿；分别记录 io_task_valid=0
    与目标 ready 原因。解除槽阻断但继续保持目标背压，最后释放 io_task_ready=1。另保留无队列项的空态对照。
  expected: 空态、阻断等待和目标背压三种原因都表现为当前沿没有 io_task_valid && io_task_ready 交付，但检查器必须依据独立账和沿前槽输入区分它们。解除阻断但目标仍不许可时继续等待；只有队首存在、blocked=0
    且 io_task_ready=1 时才交付 A 一次。
  oracle: O-LEDGER 结算接受和交付；O-GATE 依据沿前槽快照计算 blocked；不读取 DUT 内部 queue_deq_ready 或空标志作为期望。
  completion: 清除受控阻断并保持 io_task_ready=1，直到 A 唯一交付；随后在无新输入的安静窗口确认没有额外任务和未结清身份。
  status: active
- id: S-QUEUE-EDGE
  requirement: R-QUEUE
  stimulus: 在无槽阻断下从复位空态构造沿前占用 0、1、2：源分别以 io_rxsnp_valid=0/1 驱动可区分 A/B/C，接收端分别以 io_task_ready=0/1 驱动目标；每格在低相设定、组合稳定后于同一上升沿采样两侧握手。重点保留空态源有效且目标
    ready=1、单项源有效且目标 ready=1、满态源有效且目标 ready=1 以及满态目标 ready=0。
  expected: 空态无直通，只接受源项；单项可同沿交付旧首并接受新尾；满态即使同沿交付旧首，沿前 ready=0 也拒绝新入口，新项须等待下一许可沿；空态无入口时目标 ready 不产生交付。独立账必须按先旧首后新项结算，不得越序、重复或丢失。
  oracle: O-LEDGER 仅由实际 io_rxsnp_valid && io_rxsnp_ready 接受沿建账，并按 io_task_valid && io_task_ready 交付沿核销；容量和同沿时序是当前 R-QUEUE
    的 inferred 候选。
  completion: 覆盖所有沿前占用格后停止发新，保持 io_task_ready=1 排空；逐身份确认恰好一次交付，并在持续安静窗口检查无额外任务。
  status: active
- id: S-QUEUE-WRAP
  requirement: R-QUEUE
  stimulus: 从复位空态用源与接收端独立许可交错接受并交付至少四笔可区分 SNP，覆盖两项地址的多次写入/读出回绕、一次满态等待及恢复；中间在源 valid=0 时改变裸 io_rxsnp_bits_* 作为负对照，并让两笔共享部分身份字段但整体可区分。所有槽保持无效。
  expected: 每个真实接受身份按接受顺序交付一次，回绕不得覆盖未交付旧首；满态等待时源载荷保持，目标恢复后按序排空；源 valid=0 时变化的裸入口字段不得改写已保存项；仅凭部分身份字段匹配不能造成错序或重复。
  oracle: O-LEDGER 维护接受顺序和完整输入快照，O-BITFIELD 逐身份核对保存字段；不从 DUT 指针或 RAM 读口反推队列内容。
  completion: 停止发新、保持 io_task_ready=1 直到账本清空，确认每个实收身份仅交付一次；在至少两个无新交付的安静沿检查无旧身份重现。
  status: active
- id: S-FIELDS-SAVE
  requirement: R-FIELDS
  stimulus: 从复位空态由源角色在 io_rxsnp_bits_* 送入两笔 srcID、txnID、fwdNID、fwdTxnID、opcode、addr、retToSrc、traceTag 均可区分的 SNP；先让目标 io_task_ready=0
    保持队首，再允许交付，同时保留六组未保存属性为固定可控值。16 槽保持无效。
  expected: 每笔输入在接受沿绑定完整快照，在对应真实任务交付沿，io_task_bits_srcID、txnID、fwdNID、fwdTxnID、chiOpcode、tag/set/off、retToSrc、traceTag 必须与独立位域模型和该身份快照一致；目标等待不改变已保存队首，也不得把第二笔字段串入第一笔。
  oracle: O-LEDGER 提供身份顺序，O-BITFIELD 独立计算 opcode 零扩展和地址映射；不读取 DUT 内部 98 位 RAM 作为期望。
  completion: 释放 io_task_ready 并交付全部已接受身份，逐字段比较后保持安静窗口，确认无重复、无串线身份和未结清项。
  status: active
- id: S-FIELDS-OMIT
  requirement: R-FIELDS
  stimulus: 从复位空态送两笔 SNP，保持八个保存字段和身份可区分，同时分别改变 io_rxsnp_bits_qos、ns、doNotGoToSD、mpam_perfMonGroup、mpam_partID、mpam_mpamNS；接收端在目标等待后采样
    io_task_valid、全部 io_task_bits_* 和真实交付事件。
  expected: 本地观察应确认任务接口没有上述六组属性的对应端口，且八个保存字段按各自身份保持不变；不能仅因任务端口无字段就推断属性无需下游消费。六组属性的协议许可、省略依据和父级处理仍保持 gap，不纳入本层完成结论。
  oracle: O-LEDGER 与 O-BITFIELD 核对已保存字段；省略属性没有独立 oracle，依据 O-PROTOCOL 和 O-PARENT-CONSUME 仍缺失，禁止由 DUT 自证语义。
  completion: 交付全部探测身份并确认已保存字段结清、无额外任务；省略属性的下游责任保持 gap，须由协议及父级负责人提供材料后才能关闭。
  status: active
- id: S-ADDRESS-MAP
  requirement: R-ADDRESS
  stimulus: 从复位空态接受多笔 SNP，分别覆盖 addr=0、全 1、字段边界单比特、低三位组合、addr[4:3] 的单比特差分，以及不同的 srcID、txnID、fwdNID、fwdTxnID、opcode、retToSrc、traceTag；接收端在目标许可的真实上升沿采样
    io_task_bits_tag、set、off、chiOpcode、四个身份字段、retToSrc 和 traceTag。
  expected: 按当前 inferred 映射，tag=addr[44:15]、set=addr[14:5]、off={addr[2:0],3'b000}、chiOpcode={2'b0,opcode}，四个身份字段、retToSrc
    和 traceTag 与同一实收身份一致。改变 addr[4:3] 不改变这些任务可见位，但其路由、关键块或父级重建语义保持 gap。
  oracle: O-BITFIELD 用独立整数位域计算 tag/set/off/opcode，O-LEDGER 绑定身份；位域语义来源仍是当前 inferred 规格，外部协议与父级重建由 O-PROTOCOL、O-PARENT-CONSUME
    承接。
  completion: 停止发新并交付全部探测身份，逐字段确认无串线、无额外任务；保留 addr[4:3] 与协议/父级语义为 gap，不以本地差分关闭外部要求。
  status: active
- id: S-BLOCK-REQ
  requirement: R-BLOCK
  stimulus: 实收可区分队首并令 io_task_ready=1；MSHRCtl 角色在槽 0、7、15 分别构造与队首 set/reqTag 匹配的当前槽，逐项设置和撤除 io_msInfo_n_valid、w_grantfirst、aliasTask、w_rprobeacklast、blockRefill、w_releaseack、willFree，并保留一个
    set/reqTag 不匹配的对照。每沿在低相改变槽输入并在上升沿前采样 io_task_valid、目标 ready 和交付事件。
  expected: 仅在独立 B_req[n] 全条件成立时阻断队首，io_task_valid=0 且无交付；任一必要项解除或 willFree=1 后阻断解除，队首在目标 ready=1 时唯一交付。非匹配 set/reqTag 不形成
    B_req；槽 0/7/15 的 OR 行为一致。B_req 为当前 RTL 候选刻画，不宣称槽状态生产合法。
  oracle: O-GATE 从沿前槽快照和队首 S/T 独立计算 B_req；O-LEDGER 核销任务身份。候选公式属于 inferred，槽生命周期和合法重叠由 O-MSHR 承接。
  completion: 先保持阻断并记录无交付，再解除全部受控条件并保持 io_task_ready=1，确认队首恰好交付一次；安静窗口无重复或额外任务，未确认槽合法性保持 gap。
  status: active
- id: S-BLOCK-REPL
  requirement: R-BLOCK
  stimulus: 实收队首并令目标 ready=1，令槽 n 的 valid、set、metaTag 与队首匹配，并设置 ~dirHit、非零 meta_state、s_cmoresp 和 ~willFree；在连续沿上遍历当前 io_msInfo_n_bits_w_replResp
    与检查器上一沿 H_block 的 0→0、0→1、1→0、1→1 四种组合，再逐项改变 w_rprobeacklast、w_releaseack 和 willFree。每沿保存当前槽输入及上一沿历史。
  expected: 独立 B_repl 必须直接使用当前 w_replResp 和上一沿 H_block；四种历史组合中只有满足公式的组合阻断，当前值与上一沿相反时必须按公式区分等待或交付。解除 probe/releaseAck/willFree
    条件后放行。不得把当前 w_replResp 当作本沿 H_block。
  oracle: O-GATE 保存上一沿 w_replResp 样本并独立计算 B_repl，不读取 DUT 内部历史寄存器；该规则是 inferred 候选，生产可达性仍归 O-MSHR。
  completion: 覆盖四种历史组合后清除所有受控阻断，保持目标许可直到队首唯一交付；安静窗口检查无额外交付并保留槽合法性 gap。
  status: active
- id: S-BLOCK-CMO
  requirement: R-BLOCK
  stimulus: 实收队首并令目标 ready=1，选择一个 set/metaTag 故意与队首不同的槽，构造 valid、dirHit、非零 meta_state、~s_cmoresp 和 ~willFree；分别逐项设置和撤除 s_release、w_rprobeacklast、s_cmometaw，并增加
    dirHit=0、meta_state=0、s_cmoresp=1 的负对照。
  expected: 独立 B_cmo 不比较 set 或 metaTag，因此异址 CMO 条件成立时仍阻断队首；仅当 s_release、w_rprobeacklast、s_cmometaw 三项都使解除表达式成立或 willFree=1
    时阻断消失。负对照不形成 B_cmo；阻断期间无交付，解除且目标 ready 时唯一交付。
  oracle: O-GATE 按沿前槽快照独立计算 B_cmo；O-LEDGER 核销队首。公式为 inferred 候选，CMO 状态可达性由 O-MSHR 承接。
  completion: 清除受控 CMO 阻断并保持目标许可，确认队首唯一交付；持续安静窗口无额外任务，槽状态合法性保持 gap。
  status: active
- id: S-BLOCK-OVERLAP
  requirement: R-BLOCK
  stimulus: 实收队首并令目标 ready=1；在槽 0、7、15 同时构造 B_req、B_repl、B_cmo，覆盖两两重叠和三者重叠。先逐项解除一个或两个来源并记录仍存在的阻断，再全部解除；另做空态和只有目标背压的对照，以及多笔已接受项在阻断期间等待、解除后按序交付的轨迹。
  expected: 任一类阻断存在时 io_task_valid=0 且不得交付；部分解除仍由剩余 B_req/B_repl/B_cmo 阻止，全部解除且目标许可后才交付最早实收身份。空态和目标背压不能误报为 B_* 阻断；阻断期间后续入口只按独立容量接受，不改变队首顺序。
  oracle: O-GATE 保存每个槽的三类分项及上一沿历史，O-LEDGER 维护接受和交付顺序；所有精确门控仍是 inferred 刻画，生产可达性归 O-MSHR。
  completion: 解除所有受控阻断并保持目标许可，按序交付阻断期间已接受的全部身份；至少一个安静沿无额外任务，未确认槽生命周期保持 gap。
  status: active
- id: S-RELEASE-NOHIT
  requirement: R-RELEASE
  stimulus: 实收队首并令目标 ready=1；令所有槽无匹配 M[n]，其中分别包含当前 w_replResp=1 但上一沿 H_nest=0、以及匹配槽但 w_releaseack=1 或 w_rprobeacklast=0 的对照。另将槽
    15 设为命中 M[15]=1，与无命中的同索引输出比较。
  expected: 无命中时 io_task_bits_snpHitRelease 及 ToInval/ToClean/WithData 均为 0，io_task_bits_snpHitReleaseIdx=15，十组释放元数据全零。槽 15
    命中时 hit=1、索引仍为 15，必须联读 hit 与索引区分。当前 w_replResp 不得绕过上一沿 H_nest。
  oracle: O-RELEASE 按沿前槽快照和检查器上一沿 H_nest 独立计算 M、标志、索引与元数据；O-LEDGER 绑定任务身份。规则属于 inferred 候选。
  completion: 让无命中和槽 15 命中两笔探测身份分别在真实任务握手沿比较并结清；安静窗口无额外交付，父级消费保持 gap。
  status: active
- id: S-RELEASE-SINGLE
  requirement: R-RELEASE
  stimulus: 从复位后建立已知 H_nest，逐槽令 M[n]=1 并覆盖槽 0 到 15 的单命中；对每个边界槽分别改变 releaseToClean 和 replaceData 以区分 ToInval、ToClean 与 WithData，并对
    meta_dirty、meta_state、meta_clients、meta_alias、meta_prefetch、meta_prefetchSrc、meta_accessed、meta_tagErr、meta_dataErr、meta_cdpPfDepth
    做单字段和宽度边界差分。
  expected: 每次单命中时 snpHitRelease=1，四个方向/带数据标志与独立 M 和槽字段一致，Idx 高四位为 0、低四位等于唯一命中槽；十组元数据按位宽原样传播。多槽无效或不匹配时不污染结果；所有比较只在真实 io_task_valid
    && io_task_ready 沿发生。
  oracle: O-RELEASE 由当前槽快照和上一沿 H_nest 独立计算单命中及十组元数据，O-LEDGER 绑定对应任务身份；单命中唯一性仍需 O-MSHR 确认，不能由本场景外推。
  completion: 逐槽完成真实交付并核销全部探测身份，确认无重复、无串槽、无额外任务；父级如何消费这些元数据继续保留 O-PARENT-CONSUME。
  status: active
- id: S-RELEASE-HISTORY
  requirement: R-RELEASE
  stimulus: 在连续上升沿上控制槽 n 的当前 io_msInfo_n_bits_w_replResp 与检查器保存的上一沿 H_nest，遍历 0→0、0→1、1→0、1→1 四种转移，同时保持 M[n] 的其他条件稳定；在真实任务交付沿采样
    snpHitRelease、方向、索引和元数据，并记录当前 w_replResp 与 H_nest。
  expected: M[n] 只使用沿前 H_nest；当前 w_replResp 在本次沿后更新为下一沿历史。只有 H_nest=1 且其余 M 条件成立的交付沿才报告命中；当前值变化不得提前污染本沿结果，复位高时历史仍按上升沿更新但不产生业务交付。
  oracle: O-RELEASE 独立维护上一沿 w_replResp 历史，不读取 DUT 内部 replaceNestSnpMask_REG_*；该历史规则为 inferred 候选。
  completion: 完成四种历史转移后停止发新并交付全部探测身份，确认每个命中只在正确相位出现一次；安静窗口无旧历史造成的额外命中或交付。
  status: active
- id: S-RELEASE-MULTI
  requirement: R-RELEASE
  stimulus: 作为隔离诊断，在已知 H_nest=1 下令两个或三个槽同时满足 M[n]，分别改变 releaseToClean、replaceData 和十组元数据；目标 ready=1，接收端只在真实任务握手沿读取 hit、方向、Idx
    和元数据，并保留单命中对照。
  expected: 按当前候选结构，多命中按位 OR 合并命中、方向、带数据与元数据，Idx 取最低命中槽；但多命中的 MSHR 生产可达性、唯一性和父级消费尚未确认，不能计为正常产品通过或替代单命中义务。
  oracle: O-RELEASE 可计算结构 OR 和最低索引作为隔离刻画；没有独立多命中生命周期 oracle，相关生产语义保持 O-MSHR、O-PARENT-CONSUME 开放。
  completion: 仅要求诊断身份在目标许可后各交付一次并核对结构 OR；保留多命中可达性与消费为 gap，不得用本诊断关闭 O-MSHR 或 O-PARENT-CONSUME。
  status: active
- id: S-ERROR-SINGLE
  requirement: R-ERROR
  stimulus: 实收可区分队首并在无额外阻断、已知 H_nest 的单命中前态，由 MSHRCtl 角色对匹配槽的 io_msInfo_n_bits_meta_tagErr 与 meta_dataErr 扫 00、01、10、11；保持任务身份、地址、方向和其余槽稳定，接收端在真实
    io_task_valid && io_task_ready 沿采样两个错误位及命中元数据。
  expected: 四种错误组合分别传播到 io_task_bits_snpHitReleaseMeta_tagErr 和 dataErr，与匹配槽输入一一对应；错误位本身不抑制交付、不改变任务身份或索引。非交付沿出现的裸位不构成错误消费。
  oracle: O-RELEASE 将匹配槽的两位作为独立输入传播模型，O-LEDGER 绑定任务身份；错误注入合法性和端到端恢复没有独立 oracle，保持 O-PARENT-CONSUME 开放。
  completion: 四笔探测身份都在真实握手沿完成比较并结清；安静窗口无额外错误消费，端到端错误响应继续保留 gap。
  status: active
- id: S-ERROR-MASK
  requirement: R-ERROR
  stimulus: 在同一可区分队首和已知历史下，先让带 tagErr/dataErr 的槽满足 valid 但 set/metaTag 不匹配 M[n]，再令匹配槽 valid=0；随后用匹配带错槽叠加另一个 B_req/B_cmo 阻断并保持目标
    ready=1，等待后解除阻断。每沿采样槽输入、io_task_valid、目标 ready、命中位和交付元数据。
  expected: 非匹配有效槽和无效槽的错误位不得进入任务释放元数据；额外阻断期间没有真实交付，不能消费或解释裸错误位；阻断解除后才比较匹配槽错误位与同一任务身份，并确认无污染。
  oracle: O-RELEASE 只把满足 M[n] 的槽并入错误元数据，O-GATE 区分阻断等待，O-LEDGER 核销任务；错误源合法性与系统恢复仍开放。
  completion: 解除受控阻断和目标背压后，使所有已接受身份各交付一次；确认等待沿未形成错误消费，安静窗口无额外任务，端到端错误处置保留 gap。
  status: active
- id: S-ERROR-MULTI
  requirement: R-ERROR
  stimulus: 作为隔离诊断，令两个匹配槽同时满足 M[n] 并给两槽设置不同的 tagErr/dataErr 组合，保持任务身份和其余字段稳定；接收端在真实任务交付沿读取两个错误位及命中索引，并保留单命中带错对照。
  expected: 按当前候选结构，多命中错误位按位 OR 合并；但多命中是否可由 MSHRCtl 生产、故障注入是否合法以及下游如何处置均未确认，不能据此关闭端到端错误语义。
  oracle: O-RELEASE 只能提供结构 OR 刻画；缺少独立故障注入与错误恢复合同，O-MSHR 和 O-PARENT-CONSUME 仍为 open。
  completion: 只结清诊断任务身份并记录结构 OR；多命中合法性、错误优先级、响应和恢复继续保留 gap。
  status: active
- id: S-RESET-QUEUE
  requirement: R-RESET
  stimulus: 分别在复位后空态、实收一项和实收两项且目标背压的前态，由复位角色在低相拉高 reset，覆盖不跨时钟沿和跨一个或多个时钟上升沿两种时序；复位高时保持 io_rxsnp_valid/io_task_ready 的受控组合并改变载荷，释放
    reset 后再送与旧身份可区分的新 SNP。
  expected: reset 变高立即清空队列占用，复位期间 io_rxsnp_ready/io_task_valid 和两侧引脚变化不得记成业务接受或交付；旧未交付身份不得在复位后重现，释放后新身份按序交付。空态 RAM 裸读数据不作比较。
  oracle: O-RESET 使用复位时间戳、真实握手和独立身份账确认旧身份取消及新身份唯一交付；复位与队列清除规则为 inferred 候选，系统热复位终态归 O-RESET-SYSTEM。
  completion: 释放 reset 后交付全部新身份，确认旧身份在持续安静窗口不重现；保留平台隔离和已交付父级事务终态为 gap。
  status: active
- id: S-RESET-HISTORY
  requirement: R-RESET
  stimulus: 在复位前通过至少一个非业务或受控上升沿建立已知的上一沿 w_replResp 向量，然后拉高 reset 并跨越一个或多个时钟上升沿，在复位窗内改变 io_msInfo_n_bits_w_replResp；释放后首个新入口接受沿同时观察
    B_repl 与 M[n] 相关任务输出，并在下一沿观察新采样值的效果。
  expected: 按当前候选，reset 不清除 H_block/H_nest，复位高期间的历史寄存器仍在上升沿采样；释放后的首个新入口接受沿使用沿前历史，当前 w_replResp 在该沿后成为下一沿历史。首个新入口不得因复位被错误当作历史为零。
  oracle: O-GATE 与 O-RELEASE 独立保存跨复位上一沿历史，O-LEDGER 绑定新旧身份；上电初始历史不可依赖，只用已建立的前态。历史不复位规则为 inferred，内部直接读点没有独立观察。
  completion: 在首沿及下一沿分别核清阻断/释放相位并交付新身份；持续安静窗口无旧身份或旧历史造成的额外任务，复位窗内部直接读点保留 gap。
  status: active
- id: S-RESET-RAM
  requirement: R-RESET
  stimulus: 先实收并交付或暂存可区分旧项，使两项 RAM 地址都被访问过；在空态和满态分别施加 reset，复位高时保留一个 io_rxsnp_valid=1 的入口输入跨上升沿，释放后停止新输入并观察空态任务口，再接受全新身份并使其经过等待后交付。
  expected: 复位后外部队列保持空态，空态 io_task_valid=0 且不得把 RAM 裸数据当作任务；复位高沿的入口不形成业务接受，后续新身份必须按其自身保存字段正确读出。内部 RAM 是否在复位高沿写入、残留内容是否可观察保持
    gap，不从读口猜期望。
  oracle: O-LEDGER 只对复位后真实接受的完整新身份建账，O-BITFIELD 核对新身份字段；RAM 内部内容没有独立观察，R-RESET 只提供无复位候选刻画。
  completion: 确认复位后空态无任务、新身份在真实握手沿唯一交付；安静窗口无旧项重现，RAM 内部写入和残留可见性继续保留 gap。
  status: active
- id: S-QUEUE-CONTRACT
  requirement: O-QUEUE-CONTRACT
  stimulus: 待取得同基线队列/父级接口合同后，回放真实生产者在 io_rxsnp_valid/ready 上的保持、撤回、信用和等待轨迹，并构造目标恢复前后的边界样本；当前不以任意撤销或无限等待作为合法激励。
  expected: 由独立合同定义 valid 保持/撤回条件、信用、满态同沿出队许可、无饥饿和进展时限，再与两侧真实握手和队首事件逐沿比较；当前尚无独立 expected。
  oracle: 尚无同基线队列流控或父级生产者合同，不能以 RXSNP 端口行为自证；由上游生产者与队列/仲裁负责人提供版本化材料和可重放轨迹。
  completion: 合同到达后逐条核对合法轨迹、等待原因、进展和取消终态，确认所有实收身份结清；在此之前本场景保持 deferred，不形成功能完成结论。
  status: deferred
  reason: 缺少同基线生产者保持/撤回、信用与进展时限合同；需要队列/父级接口负责人提供独立材料和可重放轨迹后才能执行。
- id: S-PROTOCOL-DOMAIN
  requirement: O-PROTOCOL
  stimulus: 待取得锁定基线的 CHI/协议与 producer 规则后，在 io_rxsnp_bits_* 上构造普通、转发、特殊 opcode、属性正反、关键块和 addr[4:3] 差分样本，保留原始字段、分类依据、接受沿和交付沿。
  expected: 由独立协议和 producer 合同判定合法 opcode、属性组合、地址关键块、保留编码及六组省略属性的处理；当前只能观察本地保存和映射，不能判定完整协议合法域。
  oracle: 缺少版本化 CHI/平台协议摘录及同基线 producer 可达性证据；不得用 RTL 或当前测试输入自证合法域。
  completion: 协议材料到达后逐字段核验合法域、关键块和省略属性责任，并把可重放样本接入真实运行；在此之前保留 gap，不扩大合法输入域。
  status: deferred
  reason: 缺少独立协议和同基线 producer 合同，无法确认 opcode、属性、关键块、addr[4:3] 与省略属性的合法域和消费语义。
- id: S-MSHR-LIFECYCLE
  requirement: O-MSHR
  stimulus: 待取得 MSHRCtl 槽生命周期合同后，回放 16 槽的合法状态转换、单命中、槽复用、阻断重叠、部分解除和恢复轨迹；联合记录槽写者、当前状态、上一沿 w_replResp、io_task 握手及下游实际捕获。
  expected: 由独立槽所有者合同定义唯一命中、状态转换、槽复用历史归属、多命中可达性和恢复时限，并核对 RXSNP 输入快照与下游消费；当前不得猜测这些规则。
  oracle: 缺少 MSHRCtl 生命周期和 RequestArb/MainPipe 捕获合同；静态公式只作候选刻画，不构成独立 oracle。
  completion: 取得合同和联合轨迹后逐槽、逐身份核对合法性、重叠解除和恢复终态；在此之前保留 gap，并禁止把结构多命中升级为产品结果。
  status: deferred
  reason: 缺少 MSHRCtl 槽生命周期、唯一性、复用和恢复合同及同基线联合轨迹。
- id: S-RESET-SYSTEM
  requirement: O-RESET-SYSTEM
  stimulus: 待取得平台热复位合同后，在同次轨迹中建立队列未交付和已由 RequestArb 接收两类旧身份，施加允许的 reset 序列，并联合记录隔离使能、叶端两侧握手、父级响应/回收、历史采样窗口和新入口。
  expected: 由平台/系统合同区分应取消、应继续完成或应恢复的旧身份，核实隔离起止、历史可用窗口和恢复路径；叶端清空不能代替系统终态。
  oracle: 缺少平台热复位隔离和父级在途事务合同及跨层观察；当前没有独立 expected。
  completion: 合同到达后逐身份确认未交付与已交付事务的取消、完成或恢复终态，确认无静默丢失和旧身份重现；在此之前保持 deferred。
  status: deferred
  reason: 缺少平台热复位隔离、父级已交付事务终态和恢复路径合同。
- id: S-PARENT-CONSUME
  requirement: O-PARENT-CONSUME
  stimulus: 待取得 RequestArb/MainPipe 与 CHI 消费合同后，将同一实收任务经真实 io_task 握手送入父级，联合记录 tag/set/off、身份、释放边带、错误元数据、父级实际采用点、响应发送和原请求端消费。
  expected: 以同基线父级和协议合同核对地址重建、单命中释放、错误处理、响应和原请求端终态；叶级字段可见或任务握手不证明父级消费正确。
  oracle: 缺少 RequestArb/MainPipe 实际采用点、CHI 响应和原请求端观察及独立消费合同；当前没有系统级 oracle。
  completion: 取得联合轨迹后逐身份追踪到父级采用和原请求端终态，核对所有字段、边带、错误和响应；在此之前保持 deferred。
  status: deferred
  reason: 缺少 RequestArb/MainPipe/CHI 消费合同和端到端观察，无法把叶级任务握手提升为系统完成。
- id: S-QUEUE-PRODUCER-POLICY
  requirement: O-QUEUE-CONTRACT
  stimulus: 由上游 producer/arbiter 的真实调度和信用逻辑决定何时驱动 io_rxsnp_valid 及何时撤回未接受请求，并记录其内部调度依据、信用状态和本层引脚。
  expected: 这是上游生产策略责任，不属于 RXSNP 叶级端口可观察行为；本层只按真实 valid&&ready 事件记账，不能代替 producer 策略证明。
  oracle: 生产者调度与信用合同由上游负责，RXSNP 没有接受/拒绝响应端口；本场景作为范围承接，不产生叶级 oracle。
  completion: 上游负责人以同基线 producer 轨迹证明调度和信用策略；RXSNP 场景只复用其已确认合法激励，当前标记为 out-of-domain。
  status: out-of-domain
  reason: producer 调度、信用和撤回策略由上游负责，超出 RXSNP 单层接口观察范围；叶级所需接口合同仍由 S-QUEUE-CONTRACT 保持 gap。
- id: S-PRODUCER-LEGALITY
  requirement: O-PROTOCOL
  stimulus: 由 XSCache/CHI producer 依据其真实请求状态生成 opcode、属性和地址关键块，并记录原请求类型、可达性条件及发送到 io_rxsnp_bits_* 的原始值。
  expected: 合法编码和可达性由上游协议实现负责；RXSNP 没有协议拒绝或响应端口，不能从端口接受反推协议合法性。
  oracle: CHI/平台和 producer 合同属于外部权威；本场景只承接上游生成责任，不提供叶级独立 oracle。
  completion: 上游负责人提供版本化规则和可重放合法轨迹后，供 S-PROTOCOL-DOMAIN 与本地场景使用；当前标记为 out-of-domain。
  status: out-of-domain
  reason: producer 编码和可达性由 XSCache/CHI 上游负责，RXSNP 无协议拒绝端口；叶级协议判定缺口由 S-PROTOCOL-DOMAIN 承接。
- id: S-MSHR-OWNER
  requirement: O-MSHR
  stimulus: 由 MSHRCtl 槽所有者执行槽分配、状态写入、槽复用和退役，并记录每次写入与当前 io_msInfo_* 快照及对应请求身份。
  expected: 槽状态机和唯一所有者语义属于 MSHRCtl，RXSNP 只读取 16 槽快照且没有写回或接受端口；不能把 RXSNP 的输入压力当作槽状态合法证明。
  oracle: 槽状态机合同和写者为外部所有者；本场景只承接责任，不提供 RXSNP 叶级 oracle。
  completion: MSHRCtl/父级提供合法状态转换和可重放槽轨迹后，供 S-MSHR-LIFECYCLE 使用；当前标记为 out-of-domain。
  status: out-of-domain
  reason: 槽分配、状态转换和复用由 MSHRCtl 负责，RXSNP 只读快照且无写回端口；叶级精确判定仍由 S-MSHR-LIFECYCLE 保持 gap。
- id: S-SYSTEM-RESET-OWNER
  requirement: O-RESET-SYSTEM
  stimulus: 由平台复位控制器和 RequestArb/MainPipe 决定热复位隔离起止、父级在途事务恢复和外部响应，并联合记录这些状态与 RXSNP 的 reset 及叶端引脚。
  expected: 平台隔离、已交付事务保留或取消以及系统恢复由父级/平台负责；RXSNP 叶端队列清空不是系统终态证明。
  oracle: 平台热复位和父级恢复合同由外部系统所有者提供；本场景只界定责任，不产生叶级独立 oracle。
  completion: 平台/父级负责人提供热复位隔离和恢复轨迹后，供 S-RESET-SYSTEM 关闭 gap；当前标记为 out-of-domain。
  status: out-of-domain
  reason: 平台热复位隔离及父级恢复不在 RXSNP 单层可观察范围，由平台/父级系统所有者承接；叶级验证缺口仍由 S-RESET-SYSTEM 保持 gap。
- id: S-CHI-END-TO-END
  requirement: O-PARENT-CONSUME
  stimulus: 在真实父级链路中由 RequestArb/MainPipe 接收 io_task，生成 CHI 响应并最终由原请求端消费，记录父级采用点、响应通道和请求端完成。
  expected: CHI 响应、错误恢复和原请求端完成属于父级与系统范围；RXSNP 没有响应或请求端端口，叶级任务交付不能证明系统完成。
  oracle: 父级消费合同、CHI 响应观察和原请求端终态由外部系统负责人提供；本场景只承接端到端责任，不提供 RXSNP 叶级 oracle。
  completion: 系统负责人提供同基线端到端轨迹并逐身份核对父级采用和原请求端完成；当前标记为 out-of-domain，叶级消费缺口由 S-PARENT-CONSUME 保持 gap。
  status: out-of-domain
  reason: CHI 响应和原请求端完成由 RequestArb/MainPipe 及系统链路负责，超出 RXSNP 单层端口观察范围。
```
