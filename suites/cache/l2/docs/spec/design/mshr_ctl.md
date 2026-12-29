# mshr_ctl 设计规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `MSHRCtl` · [来源与回归证据](../../../manifest/mshr_ctl.json)

MSHR 接收合并任务的 isKeyword。增加输入绑定和宽度校验，在无效合并请求上驱动高电平检查隔离。旧轨迹校验 198 个原输入后只将新增位补零。保留 SourceB 探测、背压与容量回放。有效合并的全链路关键字传递仍待独立证明。

## 历史合同与证据范围（task-000014）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

依据实际输入填写；来源于 RTL 的行为保持 inferred，不能自动视为独立要求。
confirmed 引用启动时已提供且未变化的独立输入文件；URL 或本轮自写文档不构成确认依据。
完整规范与例子见运行指南 `guide_doc/ut_contracts.md`。
正文保留行为族的来源、本层/出域/未证明责任及观察精度，不能用现有用例充当需求全集。

## 验证对象与固定配置

本次验证对象为 `dut:l2/mshr_ctl`（模块 ID `M-10306e133a94`），工程 DUT 键为 `mshr_ctl`，生成 RTL 顶层为 `MSHRCtl`。硬件基线为 `public-292ba8ef6 / DefaultConfig`，香山完整 commit 为 `292ba8ef6aa8095595a480d08030cbfbd1947259`。`Generic` 是 RTL2Spec 工件的流程标签。样本实例为 `XSTop.core_with_l2.l2top.inner_l2cache.slices_0.mshrCtl`。已接受的父级静态复核记录将 `Slice`、`Slice_2` 绑定到 `MainPipe_1 / MSHRCtl`，将 `Slice_1`、`Slice_3` 绑定到 `MainPipe_2 / MSHRCtl_1`。父级集成及 `MSHRCtl_1` 变体超出本闭包的执行范围。旧 `public-e716c7658` 绑定与历史 Excel 状态只作上下文。 [派工](../../../manifest/mshr_ctl.json) · [基线](../../../manifest/mshr_ctl.json) · [RTL2Spec 复核](../../../manifest/mshr_ctl.json)

顶层闭包有 16 个 `MSHR` 实例、一个选择器、四条独立的入口仲裁及一个带槽位仲裁的 `SourceB`。入口仲裁各为两组八路，`SourceB` 有四个待发槽和 16 路 grant 状态输入。端口表共 992 个顶层信号，含 199 个输入和 793 个输出。入口索引取 0–15。分配任务端口含 10 位 set、30 位 tag 和 12 位 CHI txnID，应按各接口实际宽度记录，入口槽、事务代际、地址字段及协议事务 ID 分账。物理入口占用与两路流水状态分别观察。占用加 S2/S3 状态的合计可达 18 是静态表达范围，A/B 的 15/16 阈值用途及这些组合的父级可达性分开复核。 [生成 RTL](../../../manifest/mshr_ctl.json) · [端口证据](../../../manifest/mshr_ctl.json)

## 输入盘点与工程入口

`UTProject` 以 `provided` 模式盘点两份 RTL2Spec 文档和 14 个固定 SystemVerilog 编译单元，共 24,102 源文件物理行。RTL 摘要与启动来源清单、原 RTL2Spec manifest 及当前 inventory 一致，捕获顶层与编译顶层字节相同。两份文档、语义复核、端口证据、捕获和预处理副本、源码映射及 manifest 的摘要均与启动包内 `validation.json` 的工件清单一致，五份上下文与原 manifest 一致。原 manifest 另引用上游 `rtl2spec.json`，该文件属于历史编制记录，当前受管构建使用已登记配方。 [启动来源](../../../manifest/mshr_ctl.json) · [当前盘点](../../../manifest/mshr_ctl.json) · [RTL2Spec 验收记录](../../../manifest/mshr_ctl.json)

已登记的构建配方以 `inputs/rtl/MSHRCtl.sv` 为源文件，top 为 `MSHRCtl`，显式列出其余 13 个编译单元，宏和 include 目录列表为空，`timing=false`，2 个构建作业，预算 1,800 秒。回归配置为默认原生种子 1、单 worker。待构建阶段以当前包和其回执确认实际导出及身份。 [受管配方](../../../manifest/mshr_ctl.json)

脚手架生成独立的 schema2 `ut_project`，DUT 验证根为该工程目录，选择入口为 `ut_project/tests`，fixture 登记为 `ut_project/conftest.py`，环境入口为 `ut_project/env/__init__.py`。两项 Python 入口此时尚未实现，其实现归后续授权步骤。仓库快照记录 `testbenches/mshr_ctl/` 和 `MshrCtlDut` 供项目追溯。本轮以受管工程的登记为执行入口。 [受管 workspace](../../../manifest/mshr_ctl.json) · [仓库绑定快照](../../../manifest/mshr_ctl.json)

## 职责、合法前态与观察

验证事务沿 MainPipe 分配、入口跟踪、目标交付、响应或补充反馈及回收的历史组织。输入由真实生产者语义约束。MainPipe 提供目录、请求和待办字段，ReqArb/MainPipe 提供 S2/S3 状态，SinkC、CHI 接收端、信用端及其他父级反馈各自凭有效事务历史产生输入。分配为单向 valid，测合法分配时先建立有空闲目标的前态。满表预警可以观察，强制满表分配只保留为叶级压力诊断。无 ready 的反馈依有效条件和各自身份消费。公开 `tx.req`、`tx.rsp`、`pipe.task`、`probe.out` 分路以同拍 valid/ready 采样，SourceB 内部入槽另立义务。沿前记录各通道和实时组合值，沿后观察状态变化，无效载荷按各自有效条件屏蔽。 [接口和事务模型](../../../manifest/mshr_ctl.json)

| 行为范围 | 高风险边界与观测 | 外部责任或现有缺口 |
| --- | --- | --- |
| 分配、预警、回收、复用 | 区分候选位、实际写入和占用。仅槽 15 空与满表候选可能相同。分账 S2/S3、A/B 预警、同沿回收及后续代际。 | ReqArb 的 S1 准入到 MainPipe S3 分配的容量保证，以及目录和待办字段合法域待确认（`OPEN-ALLOC-ENV`）。 |
| 仲裁、反压、probe 等待 | 逐路检查无交付、真实等待及解阻后的交付，检测同拍串路、漏收和重复。分账 grant 冲突、内部入槽及公开出槽。 | 对端稳定与公平界、grant 地址唯一性及索引复用需对端合同。顶层缺部分内部仲裁与槽位观察（`OPEN-STALL-RESET`、`OPEN-PROBE-ENV`、`OPEN-OBSERVE`）。 |
| 响应、信用、替换、合并 | 使用完整 ID、沿前活跃身份、期望拍序和入账条件。分开记录响应到达、消费、信用查询、授权及实际重发。区分组合 release 索引与有效 SinkC 消费。 | CHI/TL 编码、重复与并发、陈旧代际隔离和 SinkC 单目标约束待协议确认。退避的直接观察受限（`OPEN-RSP-ENV`、`OPEN-OBSERVE`）。 |
| 旁路、嵌套回写、错误 | 核对可见索引、有效元数据、任务控制与 denied/corrupt，并观察非目标入口无副作用。 | 父级阵列和缓冲实际读写、最终协议消费、同时操作合法性和错误处置由父级承接（`OPEN-BYPASS-ENV`、`OPEN-ERROR-ENV`）。 |
| 复位与事件 | 分开观察异步高有效复位后的清空、实时流水输入、恢复后新事务，以及 refill、miss、性能事件的各自时序。按历史屏蔽无显式复位的字段。 | 父级停发、恢复与旧流量隔离，以及事件含义和并发可达性仍待确认（`OPEN-STALL-RESET`、`OPEN-RSP-ENV`、`OPEN-TELEMETRY`）。 |

## 依据与退出约定

启动时签收的 RTL2Spec 文档、源码复核和端口映射用于识别实现行为、观察点和风险，并保留其 P、CK、COV、CASE 标识供下一阶段追溯。RTL2Spec 的文档验收完成，验收记录中的语义证明、仿真和形式化为 Unrun。外部 Yosys selector 证明在复核中仅有历史摘要，适用域限 15 位已定义空闲输入的组合映射。独立协议和生产者/消费者合同需要按要求另行核对，只有启动时已提供且未变化的独立依据可用于 `confirmed`。源于实现的预期保持 `inferred`，未确定的语义和合法输入域保持 `open`。九项 OPEN 沿用 RTL2Spec 的影响和关闭动作，含本阶段仍未执行的 `OPEN-EXECUTION`。 [开放项及证据边界](../../../manifest/mshr_ctl.json)

原生覆盖目标为 line 99%、branch 99%、toggle 90%。功能覆盖对每个正权重 group、point 和 cross 默认要求 100%，仅采用验证合同明确声明的例外。覆盖按实际观测事件及对应检查采样。区分已触达、已比较、独立判据成立和事务义务结清，等待与接受分别记账。覆盖缺口要结合具体行为和点位区分待补场景、缺合同、缺观察及有独立依据的不适用，保留原有目标和必验场景。 [覆盖政策](../../../manifest/mshr_ctl.json)

工作流可按原验收门槛交付披露残余的报告。报告将工作流验收、当前 RTL 构建、冒烟、功能判定、覆盖和硬件验收分别记录，绑定实际构建、种子、精确用例、签名运行和覆盖证据。真实 FAIL、ERROR、UNCERTAIN 保留原判。必验项需有合法激励、独立判据、实际比较和有界完成证据，关键行为需有能检出对应错误的对照。缺项、OPEN 和未达覆盖均保留其影响、承接方与关闭条件，阻塞对应硬件通过结论。本阶段交付输入盘点与计划，当前构建和动态验证待后续步骤产生证据。


## 来源与观察复核

原始两份 Markdown 与本规格的 19 项要求、12 项分组和 31 个检查点逐项对账。功能分组按事务责任划分，并保留一组当前执行证据的义务。文档原有 CK 保留主映射，同一物理行包含的其他义务在逐行映射正文关联。附录 A 的 992 条记录逐项对照 ports.csv 的端口名、方向、位宽和声明位置。 [逐行追溯](../../../manifest/mshr_ctl.json) · [端口原件](../../../manifest/mshr_ctl.json)

| 核对范围 | 实际观察与关闭条件 |
| --- | --- |
| 本层生命周期 | 同一代际的待发、回执、回收和后续分配用独立时点记账。CK-ENTRY-GUARDS 覆盖 needRelease、blockRefill 与释放/替换分类快照。需由 MainPipe 确认消费和阻塞窗口。 |
| 本层反馈与数据控制 | CK-RSP-FIELDS 将 trace 和确认 ID 分开核对。CK-NESTED 将置 tip、置 dirty、权限降级与失效拆出对照。旁路的真实数据来源与读写由父级完成，合法并发和投影规则待独立合同。 |
| 父级容量与外部证明 | 原文附录 C 的两组父级绑定属于历史静态摘要，父级产物和 proof harness、Yosys 日志的原件未随启动包提供。保留 S1 至 S3 的独立容量义务及 15 位 selector 组合结论的适用域。 |
| 可见精度与独立预期 | 8 位入口 ID、4 位槽编码与环境代际分别维护。64→16 位时间、4→3 位合并 opcode、性能计数和 probe 地址/alias 仍需实际消费者确认。内部绑定只能提供观测值。 |
| 尚待完成 | 当前基线的可执行合法域、独立 oracle、内部观察、真实构建与回归留待相应步骤。九项 OPEN 保留关闭条件，端口压力和历史工件不计行为通过。 |

```yaml
kind: design
dut: mshr_ctl
behavior_groups:
- id: G-ALLOC
  behavior: S3 合法请求分配、候选选择及 S2/S3 容量预警
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#L115-L131
  responsibility: 本层按沿前占用选候选、按 S3 valid 写一槽、按入口及两级实时 valid 产生预警。ReqArb 承接 S1 分类准入，MainPipe 承接预留及目录/待办编码。两组父级绑定与满表安全尚待独立证据。
  requirements:
  - P-ALLOC
  - OPEN-ALLOC-ENV
- id: G-LIFETIME
  behavior: 活动入口待发与待回结清、回收和下一代复用
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#L133-L147
  responsibility: 本层根据每入口义务与沿前 active/willFree 回收，验证同沿只可向另一个沿前空闲槽合法分配。父级响应生产者承担旧代际隔离，物理槽编码不携带代际。
  requirements:
  - P-FREE
  - OPEN-RSP-ENV
- id: G-DISPATCH
  behavior: 四路合资格任务的独立交付、历史与阻塞恢复
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#L149-L163
  responsibility: 本层维护每路接受历史与唯一交付，SourceB 入槽另计。CHI TX、MainPipe 和 probe 下游承接接收、稳定性和进度合同；内部候选和组内授权仍需观察。
  requirements:
  - P-ARB
  - OPEN-STALL-RESET
  - OPEN-OBSERVE
- id: G-PROBE
  behavior: SourceB 排队、grant 依赖与公开 probe 发送
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#L165-L179
  responsibility: 本层承担选空槽、保存载荷、等待依赖及公开接受后清槽。GrantBuffer 承担索引生命期和地址唯一性，TL 对端承担 probe 解码和实际返回 C。内部状态未直接导出。
  requirements:
  - P-PROBE
  - OPEN-PROBE-ENV
  - OPEN-OBSERVE
- id: G-RESP
  behavior: CHI RSP/DAT 完整 ID 与 SinkC 地址反馈的归属和消费
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#L181-L195
  responsibility: 本层按沿前活跃身份或合资格地址路由、更新适用字段、生成 release 索引。CHI/TL/SinkC 生产者承担代际映射、拍序、合法编码和并发，release 缓冲承担实际消费。
  requirements:
  - P-RSP
  - OPEN-RSP-ENV
- id: G-CREDIT
  behavior: RetryAck、信用查询及授权驱动同事务重发
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#L197-L211
  responsibility: 本层保存适用 Ack 和授权并在实际 TXREQ 接受时推进。信用管理及 CHI TX/RX 承担映射、归属与合法并发，保留无查询等待窗的同沿候选。
  requirements:
  - P-RETRY
  - OPEN-RSP-ENV
- id: G-PIPE-FEEDBACK
  behavior: MainPipe 替换结果和上游合并改变待发事务
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#L197-L211
  responsibility: 本层按替换完整 ID 或合并位图写入，维护退避和任务投影。MainPipe 与合并生产者承接有效对象、操作码、同沿组合及消费者解释。退避观察待绑定。
  requirements:
  - P-RETRY
  - OPEN-RSP-ENV
  - OPEN-OBSERVE
- id: G-DATA-SOURCE
  behavior: 分配时 release 属性交接及实时嵌套写回
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#L213-L227
  responsibility: 本层锁存 release 控制、发数据来源标记及索引并更新入口元数据。父级缓冲与 MainPipe 承担实际数据与阵列访问、合法操作冲突及优先级。
  requirements:
  - P-BYPASS
  - OPEN-BYPASS-ENV
- id: G-RESET
  behavior: 安静或在途历史的异步清有效、等待隔离和恢复
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#L229-L243
  responsibility: 本层清带复位的入口、队列及仲裁状态，在容许窗口恢复新分配。复位控制器与各生产者承接停发、解除及旧响应隔离，没有通用取消接口。
  requirements:
  - P-RESET
  - OPEN-STALL-RESET
  - OPEN-RSP-ENV
- id: G-ERROR
  behavior: 目录或反馈错误的入口记录与任务写控制
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#L245-L259
  responsibility: 本层区分目录错误快照、本地标签错误和任务 denied/corrupt，生成适用使能。协议适配与 MainPipe 承担错误映射和实际写/对端处置；本地寄存器仅间接可见。
  requirements:
  - P-ERROR
  - OPEN-ERROR-ENV
  - OPEN-OBSERVE
- id: G-MONITOR
  behavior: 合法数据末拍、活跃 miss 与回收性能事件的发布
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#L261-L275
  responsibility: 本层发布组合回填及 miss 和流水性能计数。父级监视器承接事件解释、裁剪和源身份，合法多入口同沿回收须另证明。
  requirements:
  - P-TELEMETRY
  - OPEN-TELEMETRY
- id: G-EVIDENCE
  behavior: 固定配置的当前验证证据义务
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#L398-L420
  responsibility: 构建、接口比较、覆盖及适用断言与证明由验证阶段交付，父级和切点外事务由相应集成验证承接。历史静态记录仅定位边界，当前尚未执行。
  requirements:
  - OPEN-EXECUTION
requirements:
- id: P-ALLOC
  statement: 叶级用沿前空闲状态为 MainPipe 的每个合法 S3 分配选择一个入口。0–14 有空槽时选最低项，否则候选为 15。沿后只向目标入口建立新请求身份和初始目录、待办状态，其他入口按自身事件变化。ReqArb 的 S1
    容量预警独立按物理占用加 S2/S3 两路状态计算，合计达到 15 阻塞 A，达到 16 同时阻塞 A 和 B。
  precondition: MainPipe 产生有效、稳定且编码合法的请求、目录与待办字段，生产者保证沿前至少一个槽空闲。S2/S3 状态各来自实际流水任务。已复核的父级连线表明 S3 分配 valid 蕴含 S3 状态 valid，命中和合条件的重放也可计入
    S3。该容量反馈作用于 S1 的 A/B，父级 C 的对应容量阻塞接低。
  observation: 读 16 路 entry.info.valid、两路 1 位流水状态输入 io_pipeStatusVec_0/1_valid、两路 1 位 block 输出、8 位 alloc.index 及分配后的目标快照。索引高
    4 位为零，内部 16 位 one-hot 写使能须由绑定直接观察或以可区分的入口变化间接核对。目录与请求地址分别为 set 10 位、tag 30 位，目录 way 为 3 位。仅槽 15 空和全满均可给出候选 15，须对账物理占用与目标变化。
  timing: 候选和 block 为当拍组合电平。S3 alloc 只有输入 valid，采样沿无 ready 或 block 门控。S1 的外部接受、S2/S3 状态和 S3 实际写入各自采样。沿前容量计数静态范围为 0–18。满表强送叶级分配会选中槽
    15，仅作隔离诊断。
  source: inputs/rtl/MSHRCtl.sv#L2874-L3031
  basis: inferred
  next_action: 由 ReqArb/MainPipe 负责人补本基线准入和请求/目录/待办字段合同，并用 OPEN-ALLOC-ENV 的父级历史或证明核对可达性和 S3 空闲保证。候选映射可用对应复核的 selector 范围对照。
- id: P-FREE
  statement: 活跃入口在待发和待回义务达成时进入可回收状态。沿前 valid 与 willFree 同真使该入口清占用和请求计时，其他入口按各自义务保持或更新。下一次写入同一物理槽时建立新的分配代际。 活动快照将 release 回执尚待、refill
    阻塞和释放/替换分类分别投影；这些标志不代表接受或终止事件。
  precondition: 由先前 S3 分配和真实任务接受及反馈建立待发、待回或待回收的入口历史。未完成的同地址或邻槽入口保有各自历史。
  observation: MainPipe 使用以端口下标标识的 entry.info 快照。读 1 位 valid、1 位 willFree 和 16 位 reqTimer 可见片段，结合沿后占用、再次候选与可区分的请求字段。单个任务接受、单个结束拍或无效槽的
    willFree 无法独立证明义务结清。 单独观察有效快照的 1 位 needRelease、blockRefill、s_release、w_releaseack、replaceData 和 releaseToClean，按事务类别分辨。
  timing: 本沿以沿前 valid 与 willFree 判定回收。从沿后才可将该槽用于新的选择。另一个沿前空槽可同沿分配。非法满表强送且槽 15 同沿回收时，回收优先清有效和计时，部分请求寄存仍可能写入，无效字段仅作诊断。 释放接受沿后与回执沿后分别观察。blockRefill
    还受前两拍 release 历史影响，在事务仍有效时比较释放前和后续各沿。
  source: inputs/rtl/MSHR.sv#L603-L607
  basis: inferred
  next_action: 由入口合同负责人核对各类事务真正结清的待办与结束拍，并由 CHI/TL 适配层按 OPEN-RSP-ENV 证明复用后的陈旧响应隔离。 由 MainPipe 确认这些标志的消费窗口、额外阻塞时长和类别映射。仅用输入及接受历史建立候选对照，独立合同缺失时保留
    inferred。静态写者和投影见 inputs/rtl/MSHR.sv#L1194-L1196、#L1462-L1496。
- id: P-ARB
  statement: TXREQ、TXRSP、MSHR 至 SourceB、MSHR 至 MainPipe 独立选择和交付，每路每沿至多一个获选入口。候选分 0–7 与 8–15 两组。复位后首次双组竞争偏向高组，双组接受后偏向另一组，单组接受保存该组偏好。组内从上次已交付时保存的未选候选中取高于上次胜者的最低项，历史首选失效时退到当前最低有效。入口内
    MainPipe 任务按 grant/回填、release、写回数据、probe 应答、转发、仅元数据更新的顺序选取。
  precondition: 候选从合法入口任务历史产生。CHI 发送端、MainPipe 和 probe 接收端各驱动自己的 1 位 ready。SourceB 入口 ready 由其自身预态空槽给出。
  observation: 公开 tx.req、tx.rsp、pipe.task、probe.out 的 valid 与 payload 是输出，ready 是输入。比较实际握手所获载荷。TXREQ 的 12 位 txnID 源自获选入口编码，TXRSP
    的 12 位 txnID 源自先前收到的 DBID，11 位 tgtID 随确认历史。MainPipe 的 8 位 mshrId 为四位槽号零扩展。SourceB 的入口授权独立于公开 probe 握手，内部候选、组内授权及历史须由绑定观察或由隔离历史间接对照。
  timing: 组合选择在本路 valid 和 ready 同为 1 的非复位上升沿才交付、推进本路历史和相应任务状态。零候选或本路受阻无交付，其他路可同沿推进。当前组合仲裁在阻塞时可能因候选变化改选，公开接收使用握手当拍 payload。
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#p-arb四路独立仲裁与反压
  basis: inferred
  next_action: 用 OPEN-STALL-RESET 确认下游稳定性和公平界，按 OPEN-OBSERVE 为内部授权补只读证据。由各下游合同核对 ID/地址与任务字段的实际消费。
- id: P-PROBE
  statement: SourceB 接受入口 probe 任务后将载荷存入最低空槽，入口本次派发义务结束，所需 C 响应仍待返回。入槽时按 set/tag 对比 16 路实时 grant，无冲突可参与后续发送，单匹配记住 grant 索引，等待该索引
    valid 采到低。公开 probe 接受释放被选槽。
  precondition: 入口 probe 任务由已分配的活跃事务产生。单匹配样本须由 GrantBuffer 合法历史建立。grant 状态为 16 路输入，每路 valid 1 位、set 10 位及 tag 30 位。重复地址或提前换用索引仅作诊断，待
    OPEN-PROBE-ENV 确认。
  observation: SourceB 写槽与公开 probe 握手分账。公开输出有 3 位 opcode、2 位 param、48 位地址和 256 位 data。地址表现为两位零、30 位 tag、10 位 set、六位零，data
    的 [2:1] 承载 2 位 alias，其余位为零。该端口可检查编码及是否发出。内部任务握手、槽号、等待索引及状态无顶层直接信号。
  timing: 无冲突任务在第 c 沿入槽后最早 c+1 沿公开接受。沿前全满时即使本沿出槽也无法同沿入槽，部分占用时可异槽入与出。等待看已记索引的实时 valid，沿上采到低才解阻。后续地址变动或新增 grant 不重新选择等待索引。
  source: inputs/rtl/SourceB.sv#L151-L362
  basis: inferred
  next_action: 向 GrantBuffer 和 probe 对端取得地址唯一性、索引有效期及复用合同，证明 48 位地址和 alias 编码对消费者完整。内部入槽、解阻、清槽按 OPEN-OBSERVE 增加绑定或父级监视。
- id: P-RSP
  statement: RXRSP 与 RXDAT 按输入 valid、完整 8 位入口 ID 和沿前活跃位单目标路由。SinkC 按等待 C 响应的活跃入口、set 和适用 tag 匹配，待替换比较目录 tag，否则比较请求 tag。每个命中入口可独立消费有效
    SinkC 通知。路由后的消费由各 opcode、响应码和既有拍序限定。
  precondition: 按当前已交付请求或公开已接受的 probe 历史形成反馈。CHI/TL 生产者守住在途代际、合法 opcode、拍序、地址和并发规则。完整规则仍见 OPEN-RSP-ENV。尽量用不同目标和区分性 payload
    核对非目标入口。
  observation: 三路反馈均为输入 valid，无 ready。核对 8 位 mshrId 的高位和有效槽，不能只比低 4 位，不能与 12 位协议 txnID/DBID 混用。SinkC 比较 10 位 set 与 30 位 tag。通过有效快照、当拍
    refill 和后续 TXRSP 握手观察消费结果，包括 11 位确认目标和 12 位 DBID 对应的 txnID。8 位 release.index 组合取 0–14 的最低匹配或兜底 15，无独立 valid，不能从索引 15 判断是否命中。
  timing: 沿前为空的槽同沿新分配也不能旁路接受来自 RX 的响应。SinkC 的组合 release.index 可在 valid 低时变化，实际消费仍须 valid 和匹配。入口在采样沿按响应类型更新，沿后看结果。适用 RXRSP
    的 srcID/DBID 优先写读确认，另一读确认来源是 opcode 0x4 的 RXDAT homeNID/DBID。trace 按自身资格选择，写确认取符合条件的 RXRSP。RXDAT 的末拍资格用 opcode、首拍历史及适用
    beat 计数，输入 last 另用于性能采样。
  source: inputs/rtl/MSHRCtl.sv#L3634-L3670
  basis: inferred
  next_action: 由 CHI/TL 适配层按 OPEN-RSP-ENV 补端到端 ID 变换、代际隔离、SinkC 单目标与合法并发依据，保留同低位高位异号、空槽和旧代际的区分性对照。
- id: P-RETRY
  statement: 信用路径分别处理 有效且匹配的 RetryAck（RXRSP opcode 0x3）留存、查询等待、授权及实际重发。符合资格的重发保留原入口身份。MainPipe 的替换非 retry 可更新 tag、way、元数据与完成状态，retry
    也可写 way，并清退避计时。累计重试达 3 后，待发的 grant 类任务按资格累计到 20 个沿后恢复候选。合并仅投递至全局 valid 与入口位图各自相应位同时有效的入口，保留合并标记及适用载荷。
  precondition: 由活动入口的原发送、替换或合并历史确定每个反馈的归属。信用 grant 按入口端口下标，替换反馈用完整 8 位 mshrId，合并用 16 位 idOH。叶级未给这些输入统一加占用门控，向空槽投递的隔离诊断不能用于宣称接口会拒收。
  observation: 逐入口 query.valid、11 位 srcID 和 4 位 pCrdType 为输出，grant 为独立 1 位输入，两者无共同握手。实际重发核对 tx.req 的接受、身份与信用相关字段。替换比较沿后快照及后续任务资格。合并在适用
    pipe.task 核对标记、44 位 vaddr、8 位 sourceId 和输出字段。合并 opcode 输入 4 位，输出 3 位且经过映射，消费者编码完整性待确认。退避计数无顶层直读。
  timing: 采样沿保存信用、替换与合并反馈。Ack 与 grant 同沿可能无查询等待窗，新取得的授权沿后影响候选。重发在公开 TXREQ 握手沿单独记账。退避只数满足资格的采样沿。匹配的合并可在分配同沿保存，普通任务接受本身不清除该标记。
  source: inputs/rtl/MSHR.sv#L1146-L1193
  basis: inferred
  next_action: 由信用管理、MainPipe 及合并生产者按 OPEN-RSP-ENV 确认归属、重复、并发和 opcode 投影，按 OPEN-OBSERVE 为退避资格与计数复核补只读观测。
- id: P-BYPASS
  statement: MSHR 保留分配携带的 release 命中、数据存在、索引和相关元数据。适用任务基于这些属性与当前请求、目录历史选择数据来源控制。实时嵌套写回按活跃入口地址、目录/替换条件及操作位更新各命中入口。置 dirty 可发布索引，匹配的
    clean 或失效条件仍可优先改变最终元数据。
  precondition: MainPipe 提供有交接历史的 release 属性。父级嵌套写回输入以 10 位 set、30 位 tag 与各操作位表示，无总 valid。依据相应任务类型、命中且带数据或命中无数据、目录状态及已确认的并发域解释控制。
  observation: 公开 pipe.task 握手核对 useProbeData、readProbeDataDown、release 命中/有数据及 8 位索引。父级数据缓冲控制使用 nested.dataIndex.valid 与
    8 位索引，接口无 ready。多个符合条件时取最低入口。分别读各有效入口的沿后元数据。端口公开控制与索引，父级阵列及 release/probe 缓冲实际数据须从其读写路径取得。
  timing: release 属性在分配沿锁存。嵌套索引由沿前入口和实时操作组合产生，匹配入口的元数据在沿上更新。置 dirty 的索引事件与最终 dirty 位分别比较，复位分支优先于寄存更新。
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#p-bypass数据来源选择与嵌套回写旁路
  basis: inferred
  next_action: 由 MainPipe 与 release/probe 数据缓冲负责人按 OPEN-BYPASS-ENV 核对数据来源优先级、同沿操作位组合及最终数据本体，保留对照读写证据。
- id: P-RESET
  statement: 外部高有效异步复位清入口占用、SourceB 槽有效、仲裁历史和带复位的计时状态，释放后从合法新分配恢复。安静输入下预期入口、公开待发、信用查询和索引/回填有效标志清空，候选为 0，miss 低。预警继续由实时流水状态组合产生，空
    SourceB 的内部任务 ready 可为高。
  precondition: 时钟和复位为各 1 位输入。覆盖空闲及有在途入口或排队 probe 的前态。使用父级停发与隔离旧反馈的安静窗口比较复位，开放域见 OPEN-STALL-RESET 与 OPEN-RSP-ENV。
  observation: 分别读取入口和公开通道 valid、候选、预警、信用查询、嵌套索引、回填和 miss，并观察释放后的首个合法新身份。无效快照及无有效任务的载荷按有效性屏蔽。确认 ID、性能流水等字段无显式异步复位，按各自产生历史解释。
  timing: 复位断言组合稳定后即可看清空。有复位分支的沿上写入由复位优先。释放稳定后在后续上升沿接受新任务。性能流水用已知事件的两次采样沿建立可比较历史。端口无复位完成或通用 flush/cancel 握手。
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#p-reset复位隔离与恢复
  basis: inferred
  next_action: 由复位与各反馈生产者补停发、解除时序、旧响应隔离及取消终态合同。通过父级恢复历史核对端口外义务。
- id: P-ERROR
  statement: 目录命中时输入 meta.tagErr 或目录 error 可建立本地标签错误并影响适用 probe 应答的控制。有效入口目录错误快照按非 retry 替换或合条件 SinkC 反馈更新。任务 denied 与 corrupt
    分别跟踪。适用 RXRSP（opcode 0x4 或 0xB 及入口条件）在 denied 的同沿选择中优先，RespErr 0x3 可置 denied，corrupt 可由适用 RXDAT 的 RespErr 0x2/0x3 或 corrupt
    位更新，也有独立的匹配 SinkC 路径。适用 grant 类的 denied 抑制 metaWen、tagWen、dsWen，corrupt 独立保留各使能的原有任务条件。
  precondition: 目录来源、响应 ID/地址、opcode、响应码、历史及任务类别须匹配。SinkC、CHI 接收端和 MainPipe 负责各自错误编码及后续合法处置。需要健康、标签错、仅 denied、仅 corrupt 与组合的同类任务对照和非目标入口。
  observation: 分开读有效 entry.info.meta.tagErr/dataErr、pipe.task 实际握手的 denied/corrupt 和三个写使能，以及标签错误对数据响应/元数据控制的间接影响。阻止使能的任务字段是本切点输出，父级是否实际写入须经阵列/缓冲消费者观察。本地标签错误寄存器无直接端口。
  timing: 当前沿任务握手可消费沿前已形成的字段。响应更新在沿后看快照并在后续适用任务握手比较。错误本身无额外应答或完成握手。
  source: inputs/rtl/MSHR.sv#L1165-L1179
  basis: inferred
  next_action: 由协议及 MainPipe 负责人按 OPEN-ERROR-ENV 确认错误映射、合法并发和处置矩阵。按 OPEN-OBSERVE 对本地标签错误加只读观察或保留间接结论。
- id: P-TELEMETRY
  statement: 回填事件由已路由 RXDAT、已有首拍历史及末拍资格共同限定。末拍资格为 opcode 0x4，或 opcode 0xB 且沿前 beat 计数为 1。miss 汇合活跃、channel 低位为 1 且 reqSource
    为 2 或 3 的入口。性能 0/1 采原始 RXDAT valid 与 last，性能 3 计活跃且回收、独立 10 位计时严格大于 200 的入口。
  precondition: 按真实分配、路由、数据拍和回收历史解释活动入口的事件。用于区分入口消费与原始输入观察的错 ID 载荷仅作隔离诊断，大量同拍回收的合法可达性待确认。
  observation: refill.valid 修饰 16 位 latency，为入口 64 位 timer 的低 16 位，entry.info.reqTimer 同宽。单路完整 ID 使同拍至多一个可报告入口。miss 为 1 位组合电平。性能三路为
    6 位输出，0/1 有效 1 位，3 有效 4 位，16 项同拍成立时模 16 得零。公开端口无法支持全精度延迟、计数或最终数据消费结论。
  timing: 回填和 miss 为当拍组合观察。性能在第 c 沿采事件，c+1 沿后可见，需已知输入历史。10 位性能计时在选中分配沿置 1，其他非复位沿递增回绕。性能 0/1 可由未路由消费的输入触发。
  source: inputs/rtl/MSHRCtl.sv#L3076-L3170
  basis: inferred
  next_action: 由父级性能及 refill 消费者按 OPEN-TELEMETRY 补事件语义、位宽和溢出约定，并以边界及合法可达历史核对。如需高位或源身份须补消费者证据或观测。
- id: OPEN-ALLOC-ENV
  statement: 父级 S1 准入到 S3 的端到端预留、合法目录/待办编码与入口容量安全仍待独立确认。
  precondition: 有 A/B/C 请求、同时存在流水任务和活动入口，含释放、非分配 S3 任务、重放及复位历史。
  observation: 父级分别关联外部接受、S2/S3 有效、S3 分配、内部 one-hot、16 槽占用及真实写目标，区分仅 15 空与满表。
  timing: 按逐事务路径对齐 S1、两级状态、S3 采样沿和沿后状态。核对容量阈值 15/16、C 通路和回收后复用。
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#sign-off-与开放项
  basis: open
  next_action: 由 ReqArb/MainPipe 负责人提供本基线独立准入及字段合法域，复核两组 slice 绑定并给出走通的历史或安全证明。否则叶级观察无法签核系统容量。
- id: OPEN-RSP-ENV
  statement: 活动事务代际、合法 opcode 与拍序、早到/重复/过期/并发响应、SinkC 单目标和替换/合并/信用的投递规则待确认，含合并 opcode 的实际消费者约定。
  precondition: 至少一个当前或刚回收后复用的身份，另含先前发送任务与父级反馈历史。
  observation: 将 8 位完整入口 ID、入口代际、10/30 位地址、协议 txnID/DBID 和源或目标节点分别对账。关联对端历史、实际控制消费、入口快照和后续接受。
  timing: 覆盖分配前后、复用前后和同沿反馈优先级。在 valid 的采样沿与前态对齐有效域。
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#sign-off-与开放项
  basis: open
  next_action: 由 CHI/TL 协议适配、SinkC、信用管理及 MainPipe 负责人提供本基线合同和有区分性的迟到、重复、高位异号、并发及地址重叠样本，明确对端如何隔离旧代际。
- id: OPEN-PROBE-ENV
  statement: 同地址 grant 的唯一性、清 valid 前索引的生命期和复用条件，以及消费者对地址和 alias 精度的要求待确认。
  precondition: SourceB 有合法待发 probe，GrantBuffer 有无冲突、单冲突或待裁定的同地址重叠历史。
  observation: 关联 GrantBuffer 索引、地址、valid 与 SourceB 入槽、解阻、公开输出接受。以隔离历史区分同索引换地址与 valid 清零。
  timing: 分别跟踪入槽沿选依赖、后续采样沿解阻和出口实际握手。
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#sign-off-与开放项
  basis: open
  next_action: 由 GrantBuffer 与 TL probe 消费者提供当前合同和单匹配、重叠、索引复用对照，裁定合法域及及时发出要求。
- id: OPEN-STALL-RESET
  statement: 对端背压期间的 payload 约束、持续候选下的公平与进度界、父级复位停发、释放和旧流量隔离待确认。
  precondition: 公开消费者暂不 ready、候选改变或持续竞争，或在途任务期间复位。
  observation: 分别记录各路握手、候选和待办历史、复位断言与释放、恢复后的新旧事务账。内部候选观察依赖 OPEN-OBSERVE。
  timing: 按阻塞窗口及复位前后采样、区分组合变化和真实交付。业务公平界和复位恢复界需对端依据。
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#sign-off-与开放项
  basis: open
  next_action: 由 CHI/MainPipe/probe 消费者及复位负责人给出稳定性、持续竞争、停发和恢复规则，补有界合法对照与取消/旧流量证据。
- id: OPEN-BYPASS-ENV
  statement: 旁路数据来源优先级、嵌套操作位合法组合及最终实际缓冲/阵列读写待父级确认。
  precondition: 请求或 probe 处理与 release 缓冲或嵌套写回可能相关，且存在有效入口和对应地址历史。
  observation: 对账本层接受任务的选择控制、嵌套索引和入口状态，以及父级缓冲和阵列索引、写掩码、实际数据与最终消费。
  timing: 分别核对锁存 release 属性、实时嵌套操作、采样沿更新和父级实际读写。包括合法同沿冲突。
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#sign-off-与开放项
  basis: open
  next_action: 由 release/probe 数据缓冲和 MainPipe 负责人提供独立数据来源合同与读写证据。在父级消费端以可区分的数据检查错误源选择。
- id: OPEN-ERROR-ENV
  statement: 错误编码的协议合法性、跨协议映射、合法组合和父级写入/机器处置待确认。
  precondition: 构造匹配活跃历史的目录错误、CHI/TL 错误与健康对照。
  observation: 分别核对错误快照、本地错误影响、任务 denied/corrupt、写使能及父级实际处置。
  timing: 依据各层反馈沿、后续任务接受与父级消费窗口验证严重性、优先级和写入抑制。
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#sign-off-与开放项
  basis: open
  next_action: 由协议适配以及 MainPipe 负责人提供错误传播矩阵、合法编码及健康/错误同类对照，核对父级阵列和对端结果。
- id: OPEN-OBSERVE
  statement: SourceB 的内部任务接受、入槽/解阻/出槽状态、各路候选与组内授权、替换退避和本地标签错误缺少顶层直读。现有公开字段仅覆盖其部分可区分的后果。
  precondition: 有相应的合法候选、grant 冲突、退避或错误历史，旁观入口与任务载荷可区分。
  observation: 现有端口可对账公开握手和快照，也可用隔离历史推断部分因果。逐内部事件及同拍来源需绑定。代际由环境历史建立，响应引脚无 epoch 字段。数据本体留父级观察。
  timing: 只读绑定用沿前候选/身份及沿后状态对齐，同一沿区分 SourceB 内外接受。单个公开结果不足以复原内部仲裁或等待边界。
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#sign-off-与开放项
  basis: open
  next_action: 由验证负责人及父级集成人员审阅只读绑定或监视器，逐项给出源码读写者、精度、采样窗口和正反样本，以及端到端代际和实际消费证据。此前不能声称穷尽内部义务。
- id: OPEN-TELEMETRY
  statement: 父级消费的 refill 延迟口径、性能聚合、计数裁剪及多入口同拍回收可达性尚待确认。
  precondition: 有合法回填、miss 分类或待回收历史，包含阈值两侧以及可能回绕的计时。
  observation: 对账已路由回填、16 位延迟、活跃 miss 状态、原始 RXDAT valid/last、回收条件与实际性能消费者。确认父级能否接受 16 位延迟截取、4 位计数及事件本身无显式源 ID。
  timing: 区分当拍组合事件和两级性能流水，用合法轨迹核对 >200、计时回绕及同时回收。
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#sign-off-与开放项
  basis: open
  next_action: 由 refill 和性能消费者为事件单位、位宽、关联身份、溢出给出合同并证明或演示可达并发。当前静态表达范围不能证明端到端读数正确。
- id: OPEN-EXECUTION
  statement: 当前阶段提供静态设计合同，当前构建、冒烟、功能比较、覆盖、断言和形式化处置仍待证据。
  precondition: 固定 public-292ba8ef6 / DefaultConfig 的 14 单元闭包和已登记 schema2 工程。
  observation: 分别挂接实际构建回执、精确用例/完整运行、覆盖证据及适用断言/证明记录。既有外部 selector 摘要仅覆盖 15 位已定义输入的组合映射。
  timing: 按实际采样与检查完成的阶段登记，执行结果生成后再更新状态。
  source: inputs/rtl2spec/MSHRCtl_design_document_zh.md#sign-off-与开放项
  basis: open
  next_action: 由后续已授权验证阶段实现独立 oracle、真实 DUT 环境和场景，保留有签名的当前构建/运行/覆盖及适用验证记录，按原目标对账且保留真实失败与尚未证明范围。
checkpoints:
- id: CK-ALLOC
  requirement: P-ALLOC
  stimulus: 由 MainPipe 合法请求和目录/待办前态建立两个洞、边界槽 0/7/8/14/15 及仅 15 空。以不同 set、tag、目录 way 标记新旧条目。满表只读候选与预警。强制满表写入另作隔离诊断。
  observation: c 沿前取 16 位物理占用、8 位 alloc.index（高 4 位）和 alloc.valid。若有只读绑定，同步取 16 位 one-hot。c 沿后在选槽快照有效时比较请求 set 10、tag 30 与目录
    tag 30、way 3 及适用元数据，旁观槽单独成对。
  comparison: 输入账本的既有分配/回收与请求原值可独立检查身份保全和无重复建立。最低空槽策略仍 inferred，历史 selector 摘要仅支持 15 位组合候选，当前缺原证明和独立设计合同。每个合法输入只记一次新代际和后续义务，不能在其他槽产生同一身份。
- id: CK-CAPACITY
  requirement: P-ALLOC
  stimulus: 先以合法请求建立占用，再独立改变 S2/S3 状态，覆盖合计 14/15/16/18、仅槽 15 空、满表及计入 S3 但未分配的前态。界限外合成状态仅诊断。
  observation: 在 c 沿前用 16 个 1 位 entry.info.valid、两个 1 位 pipe.status.valid 对照 1 位 blockA/blockB。分开记录 alloc.valid、候选和沿后占用变化。父级
    S1 A/B/C 接受需另外采集。
  comparison: 从已入账的事务和流水历史计算合计。A 在 15、B 在 16 起预警是待独立确认的诊断边界，C 对应容量门控由父级证据裁定。切换两级状态不得凭空创建入口代际。父级每个准入身份须关联至合法分配或明确非分配去向。
- id: CK-FREE
  requirement: P-FREE
  stimulus: 两个可区分活动身份分别处于待回和已完成历史，另有沿前空槽接受分配；随后以不同请求重用回收槽。区分单任务已发、尚缺最后一拍和全部义务结清。
  observation: c 沿前取每槽 valid/willFree 与相关通道真实接受，c 沿后看清占用，再看下一沿候选与后续写入。reqTimer 只见低 16 位，失效载荷作诊断。
  comparison: 根据输入事件和拟确认的类别义务表判断可回收，willFree 只作实际值。旧代际结清前不得复用，回收本沿不能旁路复用，旁观等待不清空。按身份分别结清已完成、仍等待与新代际，陈旧反馈隔离留 OPEN-RSP-ENV。
- id: CK-ARB
  requirement: P-ARB
  stimulus: 按已分配事务的合法候选历史覆盖无候选、单路、同组/跨组竞争、组内历史候选消失、入口内多类优先级和交错 ready。用互异身份及字段区分输赢。
  observation: 在同一 c 沿前采所有路。TXREQ/TXRSP/MainPipe 在各自 valid && ready 沿交付，SourceB 以内部任务握手为准。可绑定时采两组候选、授权及沿后历史。
  comparison: 按输入与已比较的交付维护每路独立义务，任何被阻塞路不得清待办、空候选不得交付、旁路可并行推进。复位首选高组、双组翻转、单组保留及入口内优先级是候选，等独立策略，禁止用实际 winner 生成 expected。恢复后逐身份核对无遗漏或重复；公平上界仍开放。
- id: CK-TX-FIELDS
  requirement: P-ARB
  stimulus: 让多候选有可区分的 48 位地址、入口身份与 12 位反馈 DBID，并包含读/写确认历史，选择能识别错接的高位值。
  observation: 在实际接受沿采 TXREQ 12 位 txnID、11 位 tgtID、7 位 opcode、48 位 addr、4 位 QoS 与 pCrdType 及属性，TXRSP 12 位 txnID、11 位 tgtID、5
    位 opcode、1 位 traceTag，MainPipe 8 位 mshrId 及适用任务字段。
  comparison: 用原事务/反馈账本验证可见身份和原字段；候选的零扩展、固定 QoS 0xe、size 6、order 0、cacheable/EWA/snpAttr 1、device 0 与 TXRSP opcode 2 需消费者确认。各路只消费本路已比较的任务，反馈
    DBID 不得与槽号或原 CHI txnID 串用。
- id: CK-WAIT
  requirement: P-ARB
  stimulus: 独立建立零候选、候选 valid 但对端阻塞、SourceB grant/满槽等待，再释放阻塞。选择候选固定及变化两种历史。
  observation: 沿前将四种谓词分记，公开 valid && !ready、可判定空选择、内部冲突或满槽、实际恢复握手。公开路和内部任务不互相代替。
  comparison: 以逐路未交付账本区分等待和无请求，阻塞不得消掉待交付义务。恢复后按接受当拍载荷结清，检查未生出额外任务。稳定性和有界公平等待消费者条款，内部等待缺绑定保持 OPEN-OBSERVE。
- id: CK-PROBE
  requirement: P-PROBE
  stimulus: 从合法入口事务产生地址和 alias 可区分的 probe，形成 0/1/3/4 槽并施加公开背压。安排满槽仅出、部分占用异槽出入及无冲突的正对照。
  observation: 如有只读绑定在 c 沿前采 SourceB 内部 valid/ready、空槽和所选槽，沿后看占用。公开握手采 3 位 opcode、2 位 param、48 位地址、256 位 data，后续 SinkC 另采。
  comparison: 按原任务和实际交付的逐身份账本核对既无提前发送亦无重复。零扩展地址、六位对齐和 alias 数据 [2:1] 待 TL 消费者确认。内部接受结束派发，公开握手结束排队，C 响应义务仍待回。无内部观察只给公开顺序与编码的有限诊断。
    满槽在出槽沿不增加入槽接受，部分占用的同拍事件分别绑定到已有槽与空槽；无冲突入槽的同沿不得出现该笔公开交付。以上时序候选等待独立确认。
- id: CK-PROBE-GRANT
  requirement: P-PROBE
  stimulus: GrantBuffer 合法历史中建立无冲突或一个匹配（含索引 0/15），保持有效后清同索引 valid。改索引地址仍 valid、新增同址 grant 及多匹配独立隔离。
  observation: 在入槽沿取所有 grant 的 1/10/30 位 valid/set/tag 和可绑定的依赖索引，记录采到低 valid 的解阻采样沿及实际公开接受沿。
  comparison: 按输入 GrantBuffer 账本和待确认的索引生命规则比较，区分延期与丢失，依赖清除前无该笔公开交付，清除后按已确认许可结清一次。多匹配或索引复用不作为合法延迟与优先级判据。
- id: CK-RSP
  requirement: P-RSP
  stimulus: 由已交付请求建立当前在途身份，选 0/15 和旁观槽。另构造无 valid、同低位高位异号、空槽同沿分配和旧代际诊断，对照合法单拍及多拍。
  observation: 各 RX 路在 c 沿前采 valid、完整 8 位 mshrId、7 位 opcode 和沿前活动历史，c 沿后看有资格的入口快照，保留同沿回填与后续应答。
  comparison: 以环境记录的分配代际和已发请求映射按身份比较，错完整 ID 或沿前无所有者不得引发更新、回填或确认。完整协议映射、合法重复/并发及旧代际排除仍开放。各终止反馈与对应待回义务分别结清。
- id: CK-SINKC
  requirement: P-RSP
  stimulus: 合法公开 probe 已接受且等待 C，在不同请求/目录 tag 的前态分别送匹配地址、错误地址、匹配无 valid 及首末拍。取槽 15 与真正无命中对照。
  observation: 沿前取 10 位 set、30 位 tag、3 位 opcode/param、1 位 valid/last 与 8 位组合 release.index，沿后观察有效目录及待回来历可辨认的结果。
  comparison: 按父级待回地址账本区分哪一请求或目录地址归属，比较无关入口不改变。索引读取不结束义务，只有独立判定归属的有效响应才能结清对应拍。最低匹配、15 兜底、opcode 4/5 及多个入口可消费是待确认观察，真实 release
    缓冲消费留父级。
- id: CK-RSP-FIELDS
  requirement: P-RSP
  stimulus: 以真实先发和不同已接收字段构造读/写确认，分别送 RSP 或 DAT，合法时再交叉同一/不同入口并发。准备 srcID/homeNID、DBID 和 trace 互异的对照。
  observation: 在响应有效沿取 11 位 srcID 或 homeNID、12 位 DBID、3 位 resp、2 位 RespErr 和 1 位 trace，在后续 TXRSP 接受沿取 11 位 tgtID、12 位 txnID、1
    位 trace 与 opcode。
  comparison: 由独立 CHI 映射加前序输入账本逐字段计算。候选的适用 RXRSP 优先及 RXDAT opcode 4 补位须按各字段各自资格确认。禁止提前确认、错将 DBID 当槽 ID 或覆盖其他在途项。每个适用确认按实际接受结清。
    用分配 trace、RSP trace、DAT trace 互异的样本分别区分覆盖、保留和合并。MSHR.sv 的 L882–L887、L1200–L1210 与 L1514–L1517 分别写 trace、读/写确认 ID 和出口，不能用一套字段选择代替三者。
- id: CK-RETRY
  requirement: P-RETRY
  stimulus: 活跃请求已实际 TXREQ 交付才引入匹配 RetryAck，覆盖只 Ack、延后 grant、合同允许的同沿 Ack/grant 以及重发反压。旁观入口有独立不同信用。
  observation: 沿前记录完整 RX ID、RetryAck 源 11 位及类型 4 位，采各入口 query.valid/srcID/type 及独立 grant，TXREQ 握手时采 txnID、tgtID、pCrdType、allowRetry
    等适用字段。
  comparison: 由原发请求历史和待确认的信用合同建账。查询不是授权，授权也不清重发义务。无授权不应提前重发、同沿授权允许无查询窗、其他入口不得借信用；按每个原发代际的真实重发接受结清一次。
- id: CK-REPLACE
  requirement: P-RETRY
  stimulus: 依据 MainPipe 接受的替换任务，给匹配 8 位 ID 的非 retry、retry 1/2/3 和合资格等待，再以非目标独立入口对照。
  observation: 反馈 c 沿取 valid/ID/retry、30 位 tag、3 位 way 和有效元数据，沿后看相同身份快照及后续主流水握手。退避 5 位计时与 2 位重试数如需具体验证须只读观测。
  comparison: 以父级替换反馈和独立交付历史追踪写入。非 retry 与 retry 的实际快照和待办不同，3/20 及满足资格的计时规则保持 inferred。不得记错入口、让无资格计时或提前交付。以任务接受和相应替换义务最终清偿为完成。
- id: CK-MERGE
  requirement: P-RETRY
  stimulus: 对合法活动历史送 valid/零位图、单目标及反向的无 valid 非零位图，区分 offset/alias/vaddr/source；多目标和同沿分配需另确认。
  observation: 沿前取 valid、16 位 idOH 与输入 6 位 off、2 位 alias、44 位 vaddr、4 位 opcode、3 位 param、8 位 sourceId。沿后在适用 pipe.task 接受采
    mergeA 及各字段，输出 opcode 仅 3 位。
  comparison: 从已发的合并事务账本核对目标与内容，逐目标无重复或旁观污染。独立消费者须确认 opcode 映射、保留标记及消费时点。按目标代际确认适用 MainPipe 任务实际接受，普通任务不能代偿。
- id: CK-BYPASS
  requirement: P-BYPASS
  stimulus: 从 MainPipe 可追踪的 release 先前历史内构造同类任务的命中带数据、命中无数据与未命中对照，区分缓冲索引及 probe/目录条件。
  observation: 从分配接受保留 hit/withData、clean/inval、8 位索引和元数据，再在 pipe.task 接受沿采 useProbeData/readProbeDataDown、各 release 标志及索引。
  comparison: 以独立上游数据来源账本和待确认的任务优先级比较。仅对适用任务认领控制，不允许数据源错误或影响无关任务。逐身份关闭本层控制交付，实际缓冲读取与数据写入由 OPEN-BYPASS-ENV 承接。
- id: CK-NESTED
  requirement: P-BYPASS
  stimulus: 有效入口采用同址/异址、无操作、c_set_dirty、c_set_tip、b_inv_dirty、b_toB、b_toN、b_toClean 单独对照，区分目录匹配、目录命中及请求类别。合同允许时再叠加替换和多匹配并保留旁观入口。
  observation: 沿前采 10/30 位地址与每个 1 位操作、nested.dataIndex valid 和 8 位 index，沿后读有效入口 hit、dirty/状态等元数据。无总输入 valid。
  comparison: 从父级操作账本核对匹配和状态，索引发布与元数据更新是独立义务。无操作、无匹配及无关入口不得因嵌套输入更新。最低索引与重叠优先级仍候选。分别结清本层事件和入口状态；实际读写仍需父级证据。 分开检查 c_set_tip
    和 c_set_dirty、b_toB 和 b_toN，观测各自对权限状态与 dirty 的影响。MSHR.sv L611–L616、L695–L703、L918–L936、L1820 提供静态读写线索；具体取值及操作并发依父级合同。
- id: CK-RESET
  requirement: P-RESET
  stimulus: 在停发隔离的空闲、有效入口及 probe 排队前态拉高 reset，并在释放稳定后发送全新请求。实时流水 valid 与已知性能事件分别加对照。
  observation: 断言后至时钟沿前的稳定窗口读 16 槽与四个公开 valid、query、nested/refill valid、miss 和 alloc 候选/预警；解除后取第一次合法写入及后续任务。无效 payload 不采作期望。
  comparison: 以复位前的义务账本记录清有效和恢复新代际，禁止旧可见任务泄漏，按实时输入独立检查预警。无显式复位的流水待两次已知采样。端到端取消、释放时序与同 ID 旧反馈隔离继续 OPEN。
- id: CK-ERROR
  requirement: P-ERROR
  stimulus: 从合法目录与反馈历史构造同类健康、仅目录 tagErr、仅目录 error、仅 denied、仅 corrupt 及可确认的组合；加入无 valid、错 ID/地址及无关任务。
  observation: 沿前取目录标志、适用 RX 2 位 RespErr 及 1 位 corrupt 或 SinkC 1 位 denied/corrupt，沿后读有效目录 meta.tagErr/dataErr。实际 pipe.task
    接受读 1 位 denied/corrupt 与 metaWen/tagWen/dsWen 各 1 位。
  comparison: 比较以独立错误矩阵和同类健康基准为依据。将公开元数据、本地标签错误间接效果、任务旗标与写控制分别核对，防止串错入口或把仅 corrupt 当作 denied。先前形成的同沿任务按旧值观察，适用新任务逐身份交付，阵列/机器处置留父级。
- id: CK-REFILL
  requirement: P-TELEMETRY
  stimulus: 由真正已发请求建立不同首末拍历史，若合同许可覆盖 opcode 4 与 B 的适用轨迹、错误 ID、仅 last 和未见首拍对照。
  observation: 在反馈采样沿前采 RXDAT valid/8 位 ID/7 位 opcode、先前拍史、refill.valid 及 16 位 latency；并与性能流水独立保留。
  comparison: 以独立拍序和分配/事件时间账本检查每个合资格活动身份至多一个回填通知，错误完整 ID 不能产生回填。16 位为 64 位计时片段，截取语义、绝对计时口径和父级回填消费仍待确认。
- id: CK-MISS
  requirement: P-TELEMETRY
  stimulus: 建立活动或回收的不同请求，配对 channel 低位和 reqSource 2/3/其他，包含两个符合条件入口中仅一个退出。
  observation: 组合采 1 位 miss，环绕分配/回收各沿保留活动快照与原来的 3 位 channel / 5 位 reqSource 入账值。
  comparison: 用输入身份和生命周期账本对照集合空/非空及旁观保持。分类公式为 inferred，监视器必须确认语义。义务为各身份加入和移除时的电平核对，无数据消费或握手。
- id: CK-TELEMETRY
  requirement: P-TELEMETRY
  stimulus: 给出可区分 RXDAT valid/last 历史、合法活动回收计时 199/200/201 及可达回绕。隔离错误 ID 仅说明原始事件和入口消费分离，16 路回收待证。
  observation: c 沿前采有效原始输入和活动回收集合，c+1 沿后采三路 6 位 perf 输出。0/1 有效宽度 1，3 有效宽度 4。记录每代际分配和时钟沿。
  comparison: 以独立事件与时间账本检查每次投影、严格阈值和流水相位，要求已知两级历史。事件计数不偿还事务义务，不允许多记漏记。10 位计时回绕、结果模 16 及并发合法性留 OPEN-TELEMETRY。
- id: CK-ENV
  requirement: OPEN-ALLOC-ENV
  stimulus: 在父级追踪实际 S1 接受的 A/B/C 请求和相应 S2/S3、回收复位历史。
  observation: 逐身份保留连线、S3 两类 valid、沿前占用及目标。
  comparison: 取得本基线独立准入/编码合同及两组绑定轨迹后关闭。 每个 S1 身份在父级账本结清为合法 S3 分配或独立的非分配去向。两组绑定分别核对 15/16、C、复位与复用。叶级空槽前提不作为父级安全证明。
- id: CK-OPEN-RSP
  requirement: OPEN-RSP-ENV
  stimulus: 按独立合同选择过期、重复、并发、跨代及地址重叠对照。
  observation: 保留路径与代际、ID、拍序、投影和下游消费。
  comparison: 由 CHI/TL/SinkC/信用及 MainPipe 合同裁定；缺合同维持 OPEN。 关闭前要取得可审计条款与生产者轨迹，分开完整 8 位入口 ID、4 位编码位置及运行代际、12 位协议 txnID/DBID
    和 11 位节点 ID。合法反馈逐消费或拒收原因结账；没有代际位，过期 UID 不能用端口实值自证。
- id: CK-OPEN-PROBE
  requirement: OPEN-PROBE-ENV
  stimulus: 由 GrantBuffer 历史构造无冲突、单冲突及待裁定重叠/复用。
  observation: 对齐地址、索引 valid、双接受和对端解码。
  comparison: 用生产者/消费者合同确认合法样本及及时发送含义。 逐输入 grant 身份取得地址唯一性、同索引存活和释放的准入规则，独立确认 48 位地址和 256 位数据的 alias 投影。入槽、解阻、公开接受和 C 消费分别结清。
- id: CK-OPEN-STALL
  requirement: OPEN-STALL-RESET
  stimulus: 选择持续候选反压、对端恢复和在途复位历史。
  observation: 记录各路实际握手、复位及恢复后新旧账本。
  comparison: 用对端和复位合同裁定稳定、公平与取消，未确认前保留缺口。 只有消费者提供稳定和进度条款才可检查有界等待；复位负责人确认取消与旧流量隔离。按实际交付、允许取消或仍待回分类逐身份关闭，禁止从安静端口推定全部上游完成。
- id: CK-OPEN-BYPASS
  requirement: OPEN-BYPASS-ENV
  stimulus: 选可区分的父级 probe/release 缓冲数据和合法嵌套组合。
  observation: 关联控制、缓冲与阵列实际读写、掩码及数据。
  comparison: 用父级来源优先级及数据合同判定，叶级索引不能关闭。 闭合需要父级数据源选择合同及实际缓冲/阵列索引、有效位、掩码与数据样本，将每笔数据来源与消费者读写配对。公开控制与只读快照仅是本层观察。
- id: CK-OPEN-ERROR
  requirement: OPEN-ERROR-ENV
  stimulus: 由独立错误编码合同生成健康和单错及合法并发。
  observation: 关联跨协议反馈与父级阵列及系统处置。
  comparison: 由协议与 MainPipe 双方确认映射和处置矩阵。 同类健康、单错和合法组合作成对控制，核对父级真正禁止的写入和正确处置，逐身份关联回送或许可终结，避免从写使能反推消费者合同。
- id: CK-OPEN-OBSERVE
  requirement: OPEN-OBSERVE
  stimulus: 选择公开结果相同而内部接受、选择或等待历史不同的对照。
  observation: 拟用只读绑定或父级关联内部事件和公开边沿。
  comparison: 经审阅的绑定验证观察点精度；内部读值仅作实测。 读取内部候选、组内授权、SourceB 入槽/解阻/出槽、退避计数和本地标签错误，只用于 actual。沿前采资格及 ID、沿后采状态并关联同一公开交易。无可用绑定保持逐事件和内部优先级未证明。
- id: CK-OPEN-TELEMETRY
  requirement: OPEN-TELEMETRY
  stimulus: 以父级合法拍序和回收历史覆盖计时、裁剪及可达并发。
  observation: 关联本层事件和实际父级消费者。
  comparison: 取得消费者口径与并发可达证据后闭合。 须由实际消费方确认延迟单位/截取，高位、4 位计数与溢出、源身份与合法并发。对每次观测关联采样沿、当前代际和对端事件，至少覆盖阈值两侧与可达回绕。
- id: CK-OPEN-EXECUTION
  requirement: OPEN-EXECUTION
  stimulus: 在后续授权阶段按固定闭包运行环境自检及真实 DUT。
  observation: 保存当前构建、精确节点、覆盖、适用断言及证明回执。
  comparison: 按对应 Checker 和合同检查；历史文档验收与外部证明只保留出处和边界。 绑定 public-292ba8ef6/DefaultConfig、实际构建、选择和种子到签名回执。按确切 nodeid 保留原判及覆盖，逐项核对
    reached、checked、独立义务与未证明范围。历史 selector 范围和父级摘要另列来源。
- id: CK-ENTRY-GUARDS
  requirement: P-FREE
  stimulus: 在已分配且代际可追踪的入口分别建立待发 release、已接受但待回执、已回执且仍有其他义务的历史。配合同类 CMO 或替换数据来源对照，保持旁观入口可区分。
  observation: 在 release 真实接受和匹配回执的沿前及沿后看有效 entry.info。逐槽记录 1 位 needRelease、blockRefill、s_release、w_releaseack、replaceData、releaseToClean
    与有效性。release 前后连续采样，保留已知复位和前两拍状态。
  comparison: 用独立派发与回执账本区分待发、待回及终态。确认 MainPipe 对待回标志、refill 阻塞窗口和类别的独立解释后逐身份比较。拟检查 release 出口握手与 release 回执的效果分离、滞后解除期间旁观状态不变。来源只支持当前组合和流水投影候选，任何快照不得结清派发、实际回执或回收义务。
```
