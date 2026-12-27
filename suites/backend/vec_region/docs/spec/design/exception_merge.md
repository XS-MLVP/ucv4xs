
# VecExcpDataMergeModule 设计规格

## 范围与基线

本工程验证 `VecExcpDataMergeModule` 在 `public-9b0eeb0a5 DefaultConfig` 下的异常向量合并行为。输入清单登记的顶层 RTL 为 `VecExcpDataMergeModule/rtl/VecExcpDataMergeModule.sv`，实例闭包还包含 `DelayN_8.sv`、`GetE8OffsetInVreg.sv` 和 `NfMappedElemIdx.sv`。生成 RTL 的端口配置为 `VLEN=128`、每拍最多合并 4 个向量寄存器、RAB/RAT 每批 8 个映射项；设计源码位于 `VecExcpDataMergeModule/chisel.md` 所记录的 XiangShan `9b0eeb0a5`。

该模块位于后端向量执行异常恢复路径。它接收异常生成端的事务描述、RAB 的新物理寄存器映射、RAT 的旧物理寄存器映射，以及 VPRF 返回的旧/新向量数据；它按配置生成 VPRF 读请求，合并发生异常前已写元素与未写元素，并将结果写回新物理寄存器。上层负责异常事务生成、物理寄存器生命周期、读数据回送和最终架构提交；本模块不负责指令译码、内存访问或 VPRF 存储实现。

## 资料与责任边界

- `VecExcpDataMergeModule/README.md` 与 `VecExcpDataMergeModule/design.md` 提供任务基线、逻辑身份、生成 top、父实例位置和资料状态；它们不提供完整的内部时序合同。
- `VecExcpDataMergeModule/chisel.md` 提供内部设计意图与 RTL 推导依据，但属于实现资料，不能单独作为独立正确性 oracle。
- `VecExcpDataMergeModule/Bundles.scala.md` 定义 `vsew`、`vlmul`、`nf`、`vstart` 等编码。
- `VecExcpDataMergeModule/vext_mem_insts.sail.md` 提供匹配向量访存操作的架构语义：活动元素写入加载结果，未写元素保留旧向量状态，分段/索引操作按元素到字段的映射展开。它不定义本模块的周期级握手、内部读请求顺序或端口压力。

## 主要风险与覆盖目标

1. 多周期状态机：异常事务锁存、两批 RAB/RAT 映射收集、合并阶段、旧值搬移阶段与结束阶段必须按序完成，且 `busy` 只在活动区间有效。
2. 合法域：`vsew`、`veew`、`vlmul`、`nf`、`vstart` 及 `isIndexed/isWhole/isVlm/isStride` 的合法组合必须与向量访存语义一致；非法编码、越界 `vstart` 和上游未提供完整映射不被当作正常功能反例。
3. 元素合并：`vstart` 未对齐时，异常元素之前的字节取新值、之后的字节取旧值；已完全位于异常前的寄存器应直接搬移旧值，完全位于异常后的寄存器应保留新值。
4. 分段与索引映射：`nf>0` 的分段布局、非分段索引的 EMUL 布局、整寄存器与掩码加载需要不同的物理寄存器组顺序。
5. 读请求与写回：读请求地址、`isV0`、有效拍和写回数据必须与映射及 VPRF 返回数据一致；不得重复写回或遗漏需要处理的寄存器。
6. 观察边界：当前导出端口不暴露完整内部状态和单拍合并中间量，验收只对导出 VPRF 读写接口及 `busy` 做独立比较；内部映射表正确性由端到端读请求与写回结果间接覆盖。

## 接口与观察精度

顶层输入包括 `clock`、`reset`，异常事务 `i_fromExceptionGen_*`（`vstart[6:0]`、`vsew/veew/vlmul/nf[2:0]` 及 `isStride/isIndexed/isWhole/isVlm`），8 路 RAB 映射 `i_fromRab_logicPhyRegMap_*`（`valid`、`lreg[5:0]`、`preg[6:0]`），8 路 RAT 旧物理寄存器 `i_fromRat_vecOldVdPdest_*`（`valid`、`bits[6:0]`），以及 VPRF 返回数据 `i_fromVprf_rdata_0..3`（`valid`、`bits[127:0]`）和 `i_fromVprf_rdata_4..7`（仅 `bits[127:0]`；新数据与对应旧通道共享 `0..3` 的 valid）。输出包括 8 路 VPRF 读请求、4 路 VPRF 写请求和 `o_status_busy`。读请求只有 `valid` 与地址，没有 ready；`r_0`/`r_4` 额外导出 `isV0`，其余读口在 Chisel 源中固定为 0。写请求同样没有 ready；`w_0` 导出 `isV0`，其余写口在源中固定为 0。

本层观察点为导出读写口与 `busy`。内部状态、`regMaps` 和单拍合并中间量不可直接观察，只能通过读写地址、写回数据、有效拍与完成时间间接验证。读请求和写回没有背压，因此环境必须按合法 producer/consumer 合同在请求后返回对应数据，并只在存在未偿还读请求时驱动 `i_fromVprf_rdata_*`；本模块不定义任意延迟下的乱序响应协议。

## 行为要求

以下要求把架构可观察结果与内部实现推断分开。`confirmed` 仅用于已提供且内容未变化的独立向量访存语义或编码资料；内部映射顺序、周期级握手和端口时序标记为 `inferred`，在后续场景中验证但不能冒充独立合同。

```yaml
kind: design
dut: VecExcpDataMergeModule
behavior_groups:
  - id: FG-LIFECYCLE
    behavior: 事务生命周期、复位、忙状态与无额外副作用
    source: VecExcpDataMergeModule/chisel.md#VecExcpDataMergeModule
    responsibility: 本层 VecExcpDataMergeModule 负责空闲/忙状态、单次事务触发和有界完成；上层负责不发送非法事务且在完成前保持环境合法
    requirements: [FC-RESET, FC-TRIGGER, FC-BUSY-COMPLETE, FC-NO-SPURIOUS]
  - id: FG-MAPPING
    behavior: RAB/RAT 物理寄存器映射收集、向量布局重排与 VPRF 读请求
    source: VecExcpDataMergeModule/chisel.md#regMaps-and-oldVdLocVec
    responsibility: 本层 VecExcpDataMergeModule 负责映射收集、布局选择和读请求地址；RAB/RAT 提供真实映射，VPRF 负责按请求返回数据
    requirements: [FC-MAP, FC-REMAP, FC-READ]
  - id: FG-MERGE
    behavior: 异常元素字节合并、旧向量搬移和 VPRF 写回
    source: VecExcpDataMergeModule/vext_mem_insts.sail.md#VLSEGTYPE
    responsibility: 本层 VecExcpDataMergeModule 负责按 vstart/EEW 合并并写回新物理寄存器；架构访存语义提供元素结果边界，VPRF 负责实际存储
    requirements: [FC-ARCH-PARTIAL, FC-BYTE-MERGE, FC-WRITE]
requirements:
  - id: FC-RESET
    statement: 复位后模块处于空闲态；复位释放后在无异常请求、无读响应的第一个时钟沿，读请求与写请求均为无效，busy 回到低电平
    precondition: reset 有效并覆盖状态寄存器；释放后至少经过一个时钟沿且所有 valid 输入为 0
    observation: o_toVPRF_r_*_valid、o_toVPRF_w_*_valid、o_status_busy
    timing: 复位释放后第一个上升沿检查；DelayN 寄存 busy，不能要求复位组合立即清零
    source: VecExcpDataMergeModule/rtl/VecExcpDataMergeModule.sv#state-and-busy
    basis: inferred
    next_action: 用真实 DUT 复位序列确认空闲输出与 busy 的复位释放相位
  - id: FC-TRIGGER
    statement: 模块仅在空闲态接受一次 fromExceptionGen 有效事务；接受后锁存该事务描述，后续活动期间的描述变化不得改变当前事务
    precondition: 空闲态触发 valid=1，描述满足合法向量配置；活动期间输入可变化
    observation: 读写请求序列、写回结果与 busy；外部不观察内部锁存值
    timing: 触发沿进入 waitRab，后续请求不得反映活动期间新描述
    source: VecExcpDataMergeModule/chisel.md#VecExcpDataMergeModule
    basis: inferred
    next_action: 在基础事务中验证触发锁存，并用活动期改描述作负向控制
  - id: FC-MAP
    statement: 模块按合法向量操作收集处理范围所需的 RAB 新映射与 RAT 旧映射；普通/整寄存器/索引/分段/跨步操作按各自物理寄存器组布局映射
    precondition: RAB 与 RAT 在合法批次提供所需映射，映射项满足生产者的排列与有效位规则
    observation: 后续读请求地址、写请求 newVdAddr 和写回数据
    timing: 映射在 waitRab 阶段收集；在所需项到齐后进入合并阶段
    source: VecExcpDataMergeModule/chisel.md#regMaps-and-segShuffledRegIdxTable
    basis: inferred
    next_action: 覆盖普通、分段、整寄存器、非分段索引和跨步布局，并核对旧/新物理地址
  - id: FC-ARCH-PARTIAL
    statement: 发生异常的部分向量加载中，异常位置之前的元素应来自新写入数据，异常位置及其后的元素应保持旧向量内容；完全位于异常之前的寄存器无需搬移，完全位于异常之后或同组未完成字段应保留旧内容
    precondition: vstart 与元素宽度/分段布局合法，旧值与新值可区分
    observation: 每个写回端口的 newVdData 与 old/new 物理寄存器数据
    timing: 在写请求有效拍比较；比较不依赖内部合并寄存器
    source: VecExcpDataMergeModule/vext_mem_insts.sail.md#VLSEGTYPE
    basis: confirmed
    next_action: 用未对齐 vstart、元素边界和整寄存器边界场景验证
  - id: FC-BYTE-MERGE
    statement: 异常元素所在向量寄存器的合并以 EEW 对应的字节偏移为界，偏移前字节取新值、偏移起字节取旧值；偏移由 vstart 与有效 EEW 决定
    precondition: vstart 在有效范围内，deew 与操作类型对应合法元素宽度
    observation: 写回 128 位 newVdData 与外部返回的旧/新数据
    timing: 合并写请求有效拍逐字节比较
    source: VecExcpDataMergeModule/chisel.md#GetE8OffsetInVreg-and-mergedVdWData
    basis: inferred
    next_action: 覆盖 e8/e16/e32/e64 与偏移 0、元素边界和非零余数
  - id: FC-REMAP
    statement: 非分段索引操作按数据 EMUL 与索引 EMUL 的差值重排旧/新物理寄存器位置，且只处理数据结果对应的寄存器集合
    precondition: isIndexed=1、nf=0，ivemul 与 dvemul 的组合合法
    observation: 读请求地址、写请求 newVdAddr 与写回结果
    timing: 在 mergeVd/mvOld 的读写有效拍检查
    source: VecExcpDataMergeModule/chisel.md#oldVdLocVec-and-newVdLocVec
    basis: inferred
    next_action: 覆盖 ivemul==dvemul、+1、+2 与较大差值边界
  - id: FC-READ
    statement: 对需要合并的寄存器同时发出旧值与新值读请求，对仅需搬移的寄存器只发出旧值读请求；读地址与物理映射一致，isV0 仅在对应第一路映射逻辑寄存器 0 时置位
    precondition: 映射已收集，外部 VPRF 对每个读请求返回对应物理寄存器内容
    observation: o_toVPRF_r_0..7 的 valid/addr，以及导出的 r_0/r_4 isV0
    timing: 读请求在 mergeVd/mvOld 状态组合输出；每个逻辑项只请求一次
    source: VecExcpDataMergeModule/chisel.md#toVPRF-read
    basis: inferred
    next_action: 检查旧/新读地址、请求数量和 isV0，并用不同物理地址避免交换混淆
  - id: FC-WRITE
    statement: 每个需要处理的逻辑寄存器恰写回一次，写地址为新物理寄存器地址，写数据为独立 oracle 计算的合并值或旧值；已完全写入的寄存器不得产生多余写回
    precondition: 外部按读请求返回旧/新数据；无复位中断
    observation: o_toVPRF_w_0..3 的 valid/newVdAddr/newVdData 与 w_0 isV0
    timing: 写有效与对应读响应保持规定的一拍返回关系，最终无重复或遗漏
    source: VecExcpDataMergeModule/chisel.md#toVPRF-write
    basis: inferred
    next_action: 逐身份比较写集合、顺序、地址和数据，并在有限周期后检查无额外写
  - id: FC-BUSY-COMPLETE
    statement: 合法事务在收到所需读响应后有限周期内完成；活动期间 busy 指示忙，完成返回空闲后 busy 撤销且不再产生读写请求
    precondition: 外部按请求返回完整且连续的数据，无复位和非法输入
    observation: o_status_busy、读写 valid 序列和有限周期后的静默
    timing: 以事务触发到所有写回完成并静默为界；不把 busy 当作唯一完成握手
    source: VecExcpDataMergeModule/chisel.md#State-and-o.status.busy
    basis: inferred
    next_action: 为每个场景设置有限完成窗口并检查尾部静默
  - id: FC-NO-SPURIOUS
    statement: 空闲态或未请求时不得产生 VPRF 读/写请求；活动期间不得对范围外寄存器产生副作用
    precondition: 无未偿还读响应，外部输入合法
    observation: 空闲区间读写 valid、写地址集合与预期范围
    timing: 每拍持续检查，直到事务完成后的观察窗口
    source: VecExcpDataMergeModule/chisel.md#state-noExcp-and-read-write-valid
    basis: inferred
    next_action: 在事务前后加入空闲窗口并检查额外 valid
checkpoints:
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: 上电后施加多拍 reset，释放 reset 并保持所有 valid 输入为 0，再运行若干空闲拍
    observation: 在复位释放后的上升沿采样 o_toVPRF_r_*_valid、o_toVPRF_w_*_valid、o_status_busy
    comparison: 预期所有读写 valid 为 0；busy 在第一个释放后的空闲上升沿为 0；此后保持静默
  - id: CK-TRIGGER
    requirement: FC-TRIGGER
    stimulus: 空闲态送一笔合法事务，随后在活动期改写 vstart/veew/nf 等描述但不再发送有效触发
    observation: 对比触发描述对应的预期读写集合与实际请求、写回和 busy
    comparison: 只出现一次事务的请求/写回；结果与初始描述一致，不被活动期改写拉偏
  - id: CK-MAP
    requirement: FC-MAP
    stimulus: 依次构造普通、分段、整寄存器、非分段索引和跨步事务，使用互不相同的旧/新物理地址
    observation: 在每个读/写 valid 拍采样地址、valid 与 isV0，并按事务映射解释
    comparison: 旧/新读地址与预期物理映射一致，写地址等于预期 newPreg，且不出现未映射地址
  - id: CK-ARCH-PARTIAL
    requirement: FC-ARCH-PARTIAL
    stimulus: 选择可区分的旧/新数据，覆盖 vstart=0、元素边界内、元素边界后和接近向量末尾的部分加载
    observation: 在写 valid 拍采样 newVdData，并与按架构元素语义构造的旧/新向量比较
    comparison: 异常元素前的新元素、异常元素及其后的旧元素逐字节一致；完全已写寄存器不写，完全未写寄存器写旧值
  - id: CK-BYTE-MERGE
    requirement: FC-BYTE-MERGE
    stimulus: 分别使用 e8/e16/e32/e64 的有效 EEW，选择产生 0、非零且非全宽偏移的 vstart
    observation: 写回端口的 128 位 newVdData 与由物理寄存器内容构造的旧/新 128 位数据
    comparison: 偏移前的字节等于新数据，偏移起的字节等于旧数据；按字节而非整数比较
  - id: CK-REMAP
    requirement: FC-REMAP
    stimulus: 覆盖非分段索引的 ivemul==dvemul、ivemul=dvemul+1、+2 与可用较大差值，使用不同地址和值
    observation: 旧/新读请求地址、newVdAddr 与最终写回内容
    comparison: 按数据 EMUL 与索引 EMUL 推导的寄存器位置比较；禁止交换旧/新地址或漏掉数据结果寄存器
  - id: CK-READ
    requirement: FC-READ
    stimulus: 在需要合并和仅需搬移的寄存器上分别发起合法事务，并设置至少一个逻辑 0 映射和若干非 0 映射
    observation: 每拍采样 r_0..7 的 valid/addr 及 r_0/r_4 isV0，并登记未偿还读请求
    comparison: 合并范围同时请求旧和新地址；搬移范围只请求旧地址；每个请求只出现一次；isV0 仅对应 r_0/r_4 且映射为逻辑 0 时置位
  - id: CK-WRITE
    requirement: FC-WRITE
    stimulus: 对每类事务提供与物理地址一一对应的确定性旧/新数据，并在读请求后返回完整连续响应
    observation: 每拍采样 w_0..3 的 valid/newVdAddr/newVdData/w_0 isV0，直到完成后的静默窗口
    comparison: 将写集合逐地址与 oracle 对账；每个地址恰写一次，数据和 isV0 一致，范围外地址无写回
  - id: CK-BUSY-COMPLETE
    requirement: FC-BUSY-COMPLETE
    stimulus: 对每类合法事务在有限周期内响应读请求，并记录触发、活动、写回、空闲时间线
    observation: o_status_busy 和所有读写 valid，持续到事务完成并经过额外空闲窗口
    comparison: 活动期间存在 busy；所有预期写回在有限窗口内出现；返回空闲后 busy 撤销且无读写请求
  - id: CK-NO-SPURIOUS
    requirement: FC-NO-SPURIOUS
    stimulus: 在事务前后加入空闲拍；活动期间同时检查未在预期范围内的地址和未请求的写有效
    observation: 全周期采样所有读写 valid、地址和 busy
    comparison: 空闲态读写 valid 全为 0；活动态除预期集合外无额外读/写；完成后无残留 valid
```

## 交付与退出条件

本次启用全部验证阶段。硬件通过要求：真实 RTL 构建成功；所有 `active` 场景均在本轮运行中执行并经过独立 oracle/checker 比较；所有必验功能族与覆盖目标达到合同要求；无未归因设施错误或未偿还事务。若真实 RTL 在合法激励下失败，保留 FAIL、波形与缺陷记录，不能以报告完成替代硬件通过。

如实报告交付要求：完整保留构建、运行、失败和覆盖证据，区分 `PASS`、`FAIL`、`ERROR`、`UNCERTAIN` 与未测范围；没有独立依据的规则保持 `inferred/open`，不以历史 PASS 或结构完整宣称硬件通过。当前配置下如果只有 RTL 资料可确认微架构时序，则结论需明确该证据边界。
