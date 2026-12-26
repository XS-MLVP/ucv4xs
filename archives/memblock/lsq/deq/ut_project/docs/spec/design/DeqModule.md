
# DeqModule 设计规格

## 1. 范围、DUT 身份与来源

- 本次 DUT：`DeqModule`（真实 top 为 `DeqModule`；`ut_project/workspace.json` 登记 testbench=`deqmodule`，测试入口 `ut_project/tests`，环境入口 `ut_project/env/__init__.py`）。
- 实现来源：`DeqModule/DeqModule.sv`（其中实例化真实子块 `EnterSbufferQueue dataQueue`，实例端口 L488-L655）、`DeqModule/EnterSbufferQueue.sv`，登记 filelist `DeqModule/filelist.f`；Scala 来源 `DeqModule/NewStoreQueue.scala`（`EnterSbufferQueue` L749-L867、`DeqModule` L869 起）。RTL 由 CIRCT firtool-1.162.0-param 生成；模块头 L46-L168 无参数列表，位宽固定；实际导出端口为 66 输入 / 55 输出（按 `DeqModule.sv` 模块头逐项计数：输入 2+7+6+7+4+4+4+2+12+9+1+3+1+1+3=66，输出 11+4+1+6+6+8+8+2+3+3+2+2+1=55）。
- 版本/指纹以 `UTProject inspect` 与 `ut_project/results/input_inventory.json` 为准：`DeqModule/DeqModule.sv`=875b5985…、`DeqModule/EnterSbufferQueue.sv`=ba82175b…、`DeqModule/NewStoreQueue.scala`=4a073d45…。
- 输入资料状态：`UTProject inspect` 返回 `document_mode=derive`、`documents={}`。工作区 `DeqModule/` 下存在 `design__deq-module.md`、`design__README.md`、`verification__plan.md`、`verification__README.md`，但它们未登记为本次独立输入资料，且含与当前 RTL 不一致的历史计数（如称 61 输入/55 输出，当前 RTL 实为 66 输入/55 输出），只能作为分析线索，不能作为 `confirmed` 依据。
- 因此本规格所有要求均为 `inferred`（由 RTL/源码推导的候选行为）或 `open`（关键规则未独立确定）；任何 `confirmed` 结论需负责人提供启动时已提供的独立规格/合同并重启后再确认。

## 2. 行为族与来源映射

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| G-RESET | `DeqModule.sv` L403-L456 异步复位与 `EnterSbufferQueue.sv` L170-L201 复位；本层状态收敛 | R-RESET | 在途事务取消终态与生效沿未独立确认；队列 entries 数据寄存器不复位 |
| G-CACHE | `DeqModule.sv` L180-L290 旋转/掩码、L318-L343 双 lane 与 cross16Byte、L488-L655 真实子块两入口与背压；本层写出请求 | R-CACHE、R-LANE1、R-SPLIT、R-BACKPRESSURE、R-WLINE | Sbuffer 接收/存储与第二页 UQ 生产由上层承接；双端口不对称 ready 合同未确认 |
| G-CREDIT | `DeqModule.sv` L344-L380、L447-L454、L702-L723 deqMask/deqCount/sbufferCreditCount/rdataPtrMoveCnt/指针推进；本层 credit 与指针记账 | R-CREDIT、R-RDATAMOVE、R-UQREADY、R-VECINACTIVE | SQ 条目分配/退休与 UQ 握手由上层承接；credit 内部值无导出端口 |
| G-UNCACHE | `DeqModule.sv` L313-L317、L426-L446、L656-L679 uncacheState 与 Uncache 请求字段；本层发请求并维护 FSM | R-UNCACHE、R-NC、R-MMIO、R-MMIOBUSY | UncacheBuffer 内部处理与响应由下游承接；Uncache 路径无 denied/corrupt 输入 |
| G-CBO | `DeqModule.sv` L310-L320、L383-L402、L413-L414、L674-L701 cboState、zero/flush/Cache 流程与 forceWrite 滞回；本层 CBO 状态机 | R-CBO、R-FORCEWRITE | Sbuffer flush/empty 与 Cache 响应由下游承接；CBO 编码与背压合同待确认 |
| G-WB | `DeqModule.sv` L317、L415-L424、L680-L699 writeBack 与 exceptionInfo；本层写回/异常输出 | R-WB、R-WB-HOLD、R-EXC | ROB 退休与异常消费由上层承接；payload 背压保持与异常位清除时序待确认 |
| G-IDLE | `DeqModule.sv` L330-L341、L354-L363、L381-L402、L426-L431 路径使能门控与合法输入域；本层输入前提 | R-IDLE、R-DOMAIN | 上游 VSQ/PSQ/UQ 字段合法域、保持与互斥合同待独立确认 |

```yaml
kind: design
dut: DeqModule
behavior_groups:
  - id: G-RESET
    behavior: "异步复位清零 cboState、uncacheState、sbufferCreditCount、hasHardwareError、hasAccessFault、forceWrite 寄存及真实 EnterSbufferQueue 的 allocated/enqPtr/deqPtr；entries 数据寄存器不复位但由 allocated=0 屏蔽；复位后新事务可重新发起"
    source: "DeqModule/DeqModule.sv#L403-L456; DeqModule/EnterSbufferQueue.sv#L130-L201"
    responsibility: "本层 DeqModule 与真实子块 EnterSbufferQueue；在途事务外部取消语义与复位生效沿待确认"
    requirements: [R-RESET]
  - id: G-CACHE
    behavior: "committed 的 cacheable store（memoryType[1:0]=2b00）经字节旋转与掩码对齐后，通过真实 EnterSbufferQueue 发出 0/1/2 笔 16B 对齐 Sbuffer 写请求；两 lane 正常项与 lane0 cross16Byte 拆分共享入口，lane1 受 lane0 顺序与容量约束；已入队条目寄存后输出"
    source: "DeqModule/DeqModule.sv#L180-L343,L488-L655"
    responsibility: "本层 DeqModule；Sbuffer 接收与存储不在本层，真实子块 EnterSbufferQueue 保留"
    requirements: [R-CACHE, R-LANE1, R-SPLIT, R-BACKPRESSURE, R-WLINE]
  - id: G-CREDIT
    behavior: "deq credit 由 deqCtrl.committed、deqData.memoryType[1:0]、deqCtrl.isCbo/vecInactive、handleFinish、vecInactive 与 sbufferCreditCount 水平决定；SQ 出队指针与 rdata 移动计数独立生成；Sbuffer credit 由下游实际 fire 的 deqPtrMove 回补"
    source: "DeqModule/DeqModule.sv#L344-L380,L447-L454,L702-L723"
    responsibility: "本层 DeqModule；SQ 条目分配/退休与 UQ 握手由上层承接"
    requirements: [R-CREDIT, R-RDATAMOVE, R-UQREADY, R-VECINACTIVE]
  - id: G-UNCACHE
    behavior: "非 cacheable 且非 CBO 的 committed 项经 uncache FSM 发出组合 Uncache 请求；NC 以 is2lq=0 的 idResp 结束，MMIO 以 resp 后写回结束；mmioBusy 覆盖全部非空闲态"
    source: "DeqModule/DeqModule.sv#L313-L317,L426-L446,L656-L679"
    responsibility: "本层 DeqModule 发出请求并维护 FSM；UncacheBuffer 实际处理与响应由下游承接"
    requirements: [R-UNCACHE, R-NC, R-MMIO, R-MMIOBUSY]
  - id: G-CBO
    behavior: "CBO 项按 cboType（2 位，全 1=zero）走 zero（状态1 发 wline=1 写 Sbuffer 后排空并写回）或非 zero（状态2 flush、Cache 请求/响应、写回）流程；forceWrite 按 validCnt 阈值滞回"
    source: "DeqModule/DeqModule.sv#L310-L320,L383-L402,L413-L414,L674-L701"
    responsibility: "本层 DeqModule 的 CBO 状态机与 forceWrite 生成；Sbuffer flush/empty 与 Cache 响应由下游承接"
    requirements: [R-CBO, R-FORCEWRITE]
  - id: G-WB
    behavior: "写回通道仅在 uncacheState=4 或 cboState=5 有效，组合承载 VSQ headRobIdx、错误寄存位与调试属性；exceptionInfo 同步给出 64 位零扩展 vaddr 与 isHyper；背压下异常位可能丢失，保持义务待确认"
    source: "DeqModule/DeqModule.sv#L317,L403-L424,L680-L699"
    responsibility: "本层 DeqModule 生成写回与异常信息；ROB 退休与异常消费由上层承接"
    requirements: [R-WB, R-WB-HOLD, R-EXC]
  - id: G-IDLE
    behavior: "各路径按各自使能条件门控：Sbuffer 看 memoryType[1:0]=00/committed/vecInactive/cboStall/容量；Uncache 与 CBO 看 dataValid&addrValid/!hasException/committed/isCbo/memoryType；deqMask 不看 dataValid/addrValid/hasException；非法前提不产生对应请求或推进"
    source: "DeqModule/DeqModule.sv#L330-L341,L354-L363,L381-L402,L426-L431"
    responsibility: "本层 DeqModule 对输入条件的门控；上游 VSQ/PSQ/UQ 的字段生成、互斥与保持域由上层承接"
    requirements: [R-IDLE, R-DOMAIN]

requirements:
  - id: R-RESET
    statement: "reset 有效时异步清零 cboState=0、uncacheState=0、sbufferCreditCount=0、hasHardwareError=0、hasAccessFault=0、forceWrite 寄存=0，以及 EnterSbufferQueue 的 allocated_0/1=0、enqPtrVec_0={flag0,value0}、enqPtrVec_1={flag0,value1}、deqPtrVec_0={flag0,value0}、deqPtrVec_1={flag0,value1}；entries_0/1 的 addr/wline/vaddr/data/mask/deqPtrMove 数据寄存器没有复位分支，仅由 allocated=0 保证输出 valid=0；复位后新合法事务可按空闲态重新发起"
    precondition: "在空闲、等待 Uncache/Cache 响应、写回态或 Sbuffer 队列非空时施加 reset=1，随后释放并驱动合法新事务"
    observation: "reset 采样沿后的输出 valid/ready、io_writeBack_valid、io_exceptionInfo_valid、io_sbufferCtrl_req_flush/forceWrite、io_toRob_mmioBusy、io_sqDeqCnt、io_rdataPtrMoveCnt 与新事务响应；内部状态与 entries 不可直接观察"
    timing: "reset 为高电平异步复位，posedge reset 与 posedge clock 均可触发状态清零；释放后下一 posedge clock 起按复位后状态运行"
    source: "DeqModule/DeqModule.sv#L403-L456; DeqModule/EnterSbufferQueue.sv#L130-L201"
    basis: open
    next_action: "请设计/规格负责人确认在途事务取消终态、复位生效沿、旧 credit 清零与 entries 不复位是否可接受；取得独立合同前不把复位后行为计为已确认要求"
  - id: R-CACHE
    statement: "在 CBO 不阻塞（cboStall_0 = isCbo_0 & ~(cboState==1 & dataQueue_empty) 为 0）、memoryType_0[1:0]==2b00、committed_0=1、vecInactive_0=0 且 cross16Byte_0=0（或 dataQueue_0_ready & dataQueue_1_ready 同时为 1）时，rdata lane0 被送入 EnterSbufferQueue：selectOffset=(0-vaddr_0[3:0]) mod 16，outData_0=按 selectOffset 字节循环右移 data_0（等价于按 vaddr_0[3:0] 字节循环左移），outMask_0=按 selectOffset 位循环右移 byteMask_0（等价于按 vaddr_0[3:0] 位循环左移）；写请求 addr={paddrHigh_0[35:0],vaddr_0[11:4],4b0000}、vaddr={vaddr_0[49:4],4b0000}、data=outData_0、mask=outMask_0 & (16bFFFF << vaddr_0[3:0])；该路径不检查 dataValid/addrValid/hasException；被接受后经 entries 寄存，下一拍起在 toSbuffer req 端口可见，不产生同拍 flow-through"
    precondition: "rdata lane0 满足 Sbuffer 路径使能：memoryType_0[1:0]==2b00、committed_0=1、vecInactive_0=0，且 cboStall_0=0（isCbo_0=0 或处于 cboState==1 且 dataQueue_empty=1）；若 cross16Byte_0=1 还需 dataQueue 两入口 ready 同时为 1"
    observation: "io_writeToSbuffer_req_0_valid 与 bits addr/vaddr/data/mask/wline；io_writeToSbuffer_req_0_ready 握手；无额外请求产生的下游侧计数"
    timing: "toSbufferValid_0 组合计算；在 dataQueue ready 采样沿写入 entries，下一拍 valid 与 payload 由寄存 entries 输出；cross16Byte_0=1 时 valid 额外依赖 ready_0/ready_1，不等 down-stream ready=0 时单独保持有效"
    source: "DeqModule/DeqModule.sv#L180-L290,L326-L341,L493-L502"
    basis: inferred
    next_action: "取得独立 store 字节/地址/掩码合同，确认旋转方向、16B 对齐语义、mask 高半部屏蔽与 dataValid/addrValid/hasException 被忽略的合法性"
  - id: R-LANE1
    statement: "rdata lane1 正常路径在 lane1 memoryType_1[1:0]==2b00、lane0 memoryType_0[1:0]==2b00、~isCbo_1、~isCbo_0、~cboStall_0、~unalignStall_1（unalignStall_1 = cross16Byte_1 & ~cross16Byte_0）、committed_1=1、~vecInactive_1 且 toSbufferValid_0=1 时使 toSbufferValid_1=1，否则 lane1 仅在 cross16Byte_0 & toSbufferValid_0 的拆分场景有效；lane1 正常项地址={paddrHigh_1,vaddr_1[11:4],4b0000}、vaddr={vaddr_1[49:4],4b0000}、data=按 lane1 vaddr_1[3:0] 左旋字节的 data_1、mask=按 lane1 vaddr_1[3:0] 左旋后的 byteMask_1（该正常路径 mask 不再与 unalignMask 相与）；lane1 写地址最外层优先被 UQ 替换：当 {rdataPtrExt_0_first_flag,rdataPtrExt_0_second_flag,rdataPtrExt_0_value} 等于 {fromUnalignQueue_bits_sqIdx_first_flag,second_flag,value} 且 fromUnalignQueue_valid=1 时，lane1 addr=fromUnalignQueue_bits_paddr（无论 cross16Byte_0 取值）；否则若 cross16Byte_0=1 则用拆分第二段地址，否则用 lane1 自身地址"
    precondition: "lane0 已满足 R-CACHE 使能；lane1 输入提供合法 memoryType_1/committed_1/vecInactive_1/cross16Byte_1/isCbo_1；UQ 仅在需要第二页时提供匹配身份；meta/cross16Byte 组合属于合法域候选"
    observation: "两 lane 写入后 io_writeToSbuffer_req_0/1 的 valid 与 addr/vaddr/data/mask/wline；UQ 匹配与不匹配时的 lane1 addr 选择；unalignStall_1 阻塞"
    timing: "toSbufferValid_1 组合依赖 toSbufferValid_0；两 lane 被 EnterSbufferQueue 接受后下一拍由寄存 entries 输出；lane1 不能越过被阻塞的 lane0"
    source: "DeqModule/DeqModule.sv#L291-L307,L321-L343,L505-L637"
    basis: inferred
    next_action: "确认 lane1 正常路径不屏蔽 unalignMask 的语义、lane1 cross16Byte 被 lane0 阻塞的必要性，以及 UQ 地址替换作用于 lane1 全部路径是否为预期"
  - id: R-SPLIT
    statement: "cross16Byte_0=1 时同一 rdata 项拆为两笔写：第一笔（lane0）addr={paddrHigh_0,vaddr_0[11:4],4b0000}、vaddr={vaddr_0[49:4],4b0000}、data=outData_0、mask=outMask_0 & (16bFFFF << vaddr_0[3:0])、deqPtrMove=0；第二笔（lane1）addr 默认=第一笔 addr+48h10、vaddr=第一笔 vaddr+50h10、data=outData_0、mask=outMask_0 & ~(16bFFFF << vaddr_0[3:0])；但若 rdataPtrExt_0 完整 8 位等于 UQ sqIdx 且 fromUnalignQueue_valid=1，则第二笔 addr 改为 fromUnalignQueue_bits_paddr（最外层优先）；cross16Byte_0=1 时 toSbufferValid_0 要求 dataQueue_0_ready 与 dataQueue_1_ready 同时为 1，接受时两段同拍入队；lane0 条目存 deqPtrMove=0，lane1 条目存 deqPtrMove=1；rdata 移动计数只按 lane0 接受计 1（见 R-RDATAMOVE）"
    precondition: "rdata lane0 committed=1、memoryType_0[1:0]==2b00、vecInactive_0=0、cross16Byte_0=1 且 cboStall_0=0；UQ 匹配时提供完整 8 位 sqIdx 与 48 位 paddr；第二页身份匹配规则待确认"
    observation: "两笔 Sbuffer 写请求的 addr/vaddr/data/mask/wline、入队顺序与容量依赖；UQ ready/valid 与 sqIdx 匹配；deqPtrMove 回补 credit 的时序"
    timing: "两段需两入口同时可接收才使 lane0 valid；接受沿后两段写入 entries，下一拍各自输出；第二段条目在下游 fire 时经 deqPtrMove=1 回补 1 个 credit；拆分不计 2 次 rdata 移动"
    source: "DeqModule/DeqModule.sv#L319-L325,L330-L343,L488-L502,L505-L637,L652-L654,L708-L718"
    basis: inferred
    next_action: "确认跨页项 UQ 完整双 flag 匹配条件、不匹配时回落同页+0x10 是否合法，以及两段原子接受与 credit 回补只计一次的要求"
  - id: R-BACKPRESSURE
    statement: "EnterSbufferQueue 有 2 个槽位 entries_0/1，每槽保存 addr/wline/vaddr/data/mask/deqPtrMove；allocated_0/1 表示占用；enqPtrVec_0/1 与 deqPtrVec_0/1 均为 2 位 {flag,value} 指针且 ptr1 初始比 ptr0 值大 1，每次分别按 enq 握手数与 deq fire 数同步推进；ready_0 = ~allocated(enqPtrVec_0_value) | deqSameCycle(enqPtrVec_0_value)，ready_1 = (~allocated(enqPtrVec_1_value) | deqSameCycle(enqPtrVec_1_value)) & ready_0；deqSameCycle(slot) 表示该槽当拍被 req_0/req_1 fire 释放，允许同拍入队复用且 enqSet 对 allocated 置位优先于 deqCancel 清零；req_i_valid = allocated(deqPtrVec_i_value)，req_i_bits 选择 deqPtrVec_i_value 指向的 entries；deqPtrMove_i = 所选条目 deqPtrMove & req_i fire；empty = enqPtrVec_0.value==deqPtrVec_0.value 且 flag 相同；无同拍 enq 到 req 的 flow-through；两端口 ready 不对称时，deq 指针按 fire 总数推进会使未握手条目在两端口间迁移、对应端口 valid 可撤销（IP 源码中的 XSError 低端口无效约束未出现在生成 RTL 中）"
    precondition: "合法 cacheable 项持续到达，下游 io_writeToSbuffer_req_0/1_ready 可独立为 0/1；实际合法 ready 模式由 Sbuffer 合同决定"
    observation: "io_writeToSbuffer_req_0/1 valid/ready 握手、payload 稳定性与迁移、io_fromDeqModule 内部 ready 的可见后果（经指针与 credit/移动计数）、无丢项与无越序（在合法 ready 合同下）"
    timing: "enq 与 deq 均在 posedge clock 更新 entries/allocated/ptr；valid 与 bits 由寄存状态组合输出；同拍出队释放的槽位可在同一沿被新 enq 复用；ready 与 deqSameCycle 组合依赖 req fire"
    source: "DeqModule/EnterSbufferQueue.sv#L87-L201,L265-L296; DeqModule/NewStoreQueue.scala#L749-L867"
    basis: open
    next_action: "请 Sbuffer 接口负责人确认 req_0/req_1 ready 是否可不对称、是否要求 per-port valid 保持与严格先后顺序，以及低端口无效约束被生成 RTL 移除是否可接受"
  - id: R-WLINE
    statement: "lane0 写请求 wline = ~cross16Byte_0 & isCbo_0 & (&cboType_0)（cboType 为 2 位 [1:0]，全 1 即 2b11）；lane1 写请求 wline 表达式 = ~cross16Byte_0 & isCbo_1 & (&cboType_1)，但在 lane1 实际有效条件下（正常路径要求 ~isCbo_1，拆分路径要求 cross16Byte_0=1）该值为 0；另 headIsCboZero = isCbo_0 & (&cboType_0)（不含 cross16Byte_0）被用于 deqPtrMove 与 pipelineConnectFireNum 清零，因此若 cross16Byte_0=1 且 isCbo_0 & cboType_0==2b11，则 wline=0 且不产生 rdata 移动/credit"
    precondition: "rdata 项满足对应 cacheable/Sbuffer 路径前置条件；CBO zero 写入仅在 cboState==1 且 dataQueue_empty 时可达"
    observation: "io_writeToSbuffer_req_0_bits_wline 与 req_1_bits_wline；普通 store、CBO 非 zero、CBO zero、cross16Byte 组合"
    timing: "wline 随入队请求写入对应 entries，随后由寄存 entries 在当前有效端口上输出；wline 不由下游 ready 保持修改"
    source: "DeqModule/DeqModule.sv#L318-L320,L495-L497,L518-L520,L501-L502,L372-L377"
    basis: inferred
    next_action: "确认 CBO.zero 的 2 位 cboType 编码与 cross16Byte+CBO.zero 组合是否合法；历史文档的 3 位 cboType 与当前 RTL 2 位冲突，需独立 CBO 合同"
  - id: R-CREDIT
    statement: "deqUsesSbufferCredit_i = (~memoryType_i[0] & ~memoryType_i[1]) & ~isCbo_i & ~vecInactive_i；sbufferCreditCount 为 7 位寄存器（初值 0）；deqMask_0 = committed_0 & (uses_0 ? (sbufferCreditCount != 0) : (handleFinish_0 | vecInactive_0))；deqMask_1 = deqMask_0 & committed_1 & (uses_1 ? (uses_0 ? (sbufferCreditCount >= 2) : (sbufferCreditCount != 0)) : (handleFinish_1 | vecInactive_1))；deqCount = deqMask_0 + deqMask_1（2 位）；io_sqDeqCnt=deqCount；io_deqPtrExtNext_i = (deqPtrExt_i 的 8 位 {first_flag,second_flag,value[5:0]}) + deqCount，按 8 位截断、i=0/1 各自独立；sbufferCreditCount 每拍按 7 位截断更新为 sbufferCreditCount + deqPtrMove_0 + deqPtrMove_1 - (deqMask_0 & uses_0) - (deqMask_1 & uses_1)，无饱和/下溢保护；deqMask 只依赖上述 committed/memoryType[1:0]/isCbo/vecInactive/handleFinish/credit，不检查 dataValid/addrValid/hasException"
    precondition: "deq 侧条目按公开 deq 指针顺序提供，committed/控制位合法；credit 回补来自真实 Sbuffer fire 后 EnterSbufferQueue 的 deqPtrMove；上游未越权推进 deqPtrExt"
    observation: "io_sqDeqCnt、io_deqPtrExtNext_0/1、io_fromUnalignQueue_ready、io_rdataPtrMoveCnt；credit 内部值无导出，只能通过 deqMask/io_sqDeqCnt 后续行为间接观察"
    timing: "deqMask/deqCount/deqPtrExtNext 为组合输出；sbufferCreditCount 在 posedge clock 更新，deqPtrMove 在实际 Sbuffer fire 的下一拍计入 credit；deqMask 消费 credit 与回补同沿相减相加，结果按 7 位模 128"
    source: "DeqModule/DeqModule.sv#L344-L371,L447-L454,L652-L654,L702-L719; DeqModule/EnterSbufferQueue.sv#L289-L294"
    basis: inferred
    next_action: "取得独立 credit/出队合同确认 deqMask 条件、credit 计数初值、7 位回绕/下溢处理、lane1 需 credit>=2 的门槛与 credit 无导出端口的可观察性"
  - id: R-RDATAMOVE
    statement: "io_rdataPtrMoveCnt 为 2 位组合计数（按 2 位截断）等于 A + C + B + P，其中 A = ((uncacheState==2) & toUncacheBuffer_idResp_valid & ~toUncacheBuffer_idResp_bits_is2lq) | (writeBack_ready & writeBackValid)；C = rdataPtrVectorInactiveValid_0 = committed_0 & dataQueue_empty & vecInactive_0；B = committed_1 & dataQueue_empty & vecInactive_1 & (C | pipelineConnectFireNum[0])；P = pipelineConnectFireNum[0] + pipelineConnectFireNum[1]；pipelineConnectFireNum 在 headIsCboZero=1 时为 0，否则位[1]=dataQueue_0_ready & toSbufferValid_0（lane0 入队接受），位[0]=~cross16Byte_0 & dataQueue_1_ready & toSbufferValid_1（lane1 非拆分入队接受）；因此 Sbuffer 路径统计的是进入 EnterSbufferQueue 的接受事件（非下游 Sbuffer fire），cross16Byte 拆分只计 lane0 1 次；正常双 lane 最多计 2；vecInactive 仅在 dataQueue_empty 时计，lane0/lane1 同时 committed inactive 可计 2，仅 lane1 inactive 而无 C/lane1 接受时不计；NC 的 is2lq=1 idResp 不计；rdata 与 deq 指针独立推进，rdataPtrExt_0 仅作 UQ/Uncache id 输入、顶层无 rdataPtrExt_1"
    precondition: "rdataPtrExt_0 与 deqPtrExt_0/1 由上游按各自 moveCnt/Deq 指针维护；Sbuffer/Uncache/CBO 状态与当前 rdata 输入一致；合法域下 A 与 C/B/P 不同时发生"
    observation: "io_rdataPtrMoveCnt、io_sqDeqCnt、io_fromUnalignQueue_ready；下游实际 Sbuffer fire/credit 回补时序与 rdata 移动时序的区分"
    timing: "io_rdataPtrMoveCnt 组合随当拍事件与输入变化；上游在下一拍依据该计数推进 rdata 指针；NC 完成计数在 idResp_valid & ~is2lq 的 state2 当拍可见；写回完成计数在 writeBack_ready & writeBackValid 当拍可见"
    source: "DeqModule/DeqModule.sv#L319-L320,L372-L380,L638-L654,L708-L718,L426-L446"
    basis: inferred
    next_action: "确认 rdata 指针与 deq 指针的独立推进规则、vecInactive 前缀移动条件、拆分只计一次以及 A 与 C/B/P 的合法互斥域"
  - id: R-UQREADY
    statement: "io_fromUnalignQueue_ready = ({deqPtrExt_0_first_flag,deqPtrExt_0_second_flag,deqPtrExt_0_value[5:0]} == {fromUnalignQueue_bits_sqIdx_first_flag,fromUnalignQueue_bits_sqIdx_second_flag,fromUnalignQueue_bits_sqIdx_value[5:0]}) & (|deqCount)；匹配为完整 8 位 SqPtr（含双 flag）且仅在 deqCount 非零时置 1；该输出不检查 fromUnalignQueue_valid"
    precondition: "UQ 提供合法完整 8 位 sqIdx；deq 侧按 R-CREDIT 产生 deqCount；UQ 消费规则由上层承接"
    observation: "io_fromUnalignQueue_ready 相对 deqPtrExt_0/sqIdx/deqCount 的组合关系；UQ 侧 ready&valid 消费与 deqPtrExt 推进的对应"
    timing: "组合输出，随当拍 deqPtrExt_0、sqIdx、deqCount 变化；DUT 不存储 UQ 条目"
    source: "DeqModule/DeqModule.sv#L321-L324,L364,L720-L723"
    basis: inferred
    next_action: "确认 UQ 握手时序、sqIdx 完整双 flag 语义、ready 不依赖 valid 是否满足 UQ 消费合同及跨页项第一页消费规则"
  - id: R-VECINACTIVE
    statement: "rdata vecInactive_0=1 使 toSbufferValid_0=0，vecInactive_1=1 使 lane1 正常 Sbuffer 项不有效；但 Uncache 与 CBO 入口条件未检查 vecInactive，因此在非 cacheable 且 dataValid&addrValid&committed&~isCbo 或 isCbo&dataValid&addrValid&committed 时，vecInactive=1 仍可能触发 Uncache/CBO 路径（合法域需约束 vecInactive 与 dataValid/addrValid/特殊路径互斥）；rdata 移动中 C=rdataPtrVectorInactiveValid_0=committed_0 & dataQueue_empty & vecInactive_0，B=committed_1 & dataQueue_empty & vecInactive_1 & (C | pipelineConnectFireNum[0])，在合法输入下 lane1 仅在 lane0 同时 committed/inactive/empty 时计入，两者共可计 2；deq 侧 vecInactive 使 usesCredit=0 并允许 deqMask 由 vecInactive 条件置位"
    precondition: "rdata 项 committed=1、vecInactive=1、dataQueue_empty=1 且合法前缀顺序；deq 侧 vecInactive 与 committed 合法；具体互斥域待确认"
    observation: "toSbufferValid 的内部效果（无 Sbuffer 请求）、io_toUncacheBuffer_req_valid、io_toDCache_req_valid、io_sbufferCtrl_req_flush、io_rdataPtrMoveCnt 与 io_sqDeqCnt"
    timing: "按拍组合判定；无数据请求且 dataQueue 为空时同拍计入 rdataPtrMoveCnt；上游下一拍推进 rdata 指针；不重复计数依赖上游正确推进"
    source: "DeqModule/DeqModule.sv#L330-L341,L351-L363,L378-L380,L381-L402,L426-L431,L713-L718"
    basis: inferred
    next_action: "确认 vecInactive 与 dataValid/addrValid/特殊路径互斥的合法域以及单/双 inactive 前缀移动和 deq 侧释放条件"
  - id: R-UNCACHE
    statement: "uncacheState==0 且 memoryType_0[1:0]!=2b00、isCbo_0=0、dataValid_0=1、addrValid_0=1、hasException_0=0、committed_0=1 时，下一拍进入 uncacheState=1（未检查 vecInactive_0）；状态 1 输出 io_toUncacheBuffer_req_valid=1 且 payload 组合取自当前输入：robIdx=fromVirtualStoreQueue_headRobIdx*，addr={paddrHigh_0[35:0],vaddr_0[11:0]}（48 位），vaddr=vaddr_0[49:0]，data=vaddr_0[3] ? outData_0[127:64] : outData_0[63:0]，mask=vaddr_0[3] ? outMask_0[15:8] : outMask_0[7:0]，id={1b0,rdataPtrExt_0_value[5:0]}（7 位，丢弃双 flag 并高位补 0），nc=isNC=memoryType_0[0]&~memoryType_0[1]，memBackTypeMM=~memoryType_0[2]；状态 1 在 req_ready & req_valid 时按当前 isNC 进入 state2（isNC=1）或 state3（isNC=0）；req valid 在 ready=0 时由状态保持，但 payload 为组合直通，需上游输入稳定才能保持"
    precondition: "非 cacheable 非 CBO 项，dataValid/addrValid/committed 合法、hasException=0；UncacheBuffer 请求 ready 可背压；状态 1 期间 rdata lane0 与 VSQ headRobIdx 输入保持稳定"
    observation: "io_toUncacheBuffer_req_valid 与全部 bits 字段、io_toUncacheBuffer_req_ready 握手、io_toRob_mmioBusy、后续 state 可见输出（writeBack/req）"
    timing: "入口条件在 posedge clock 采样进入 state1；valid 为状态组合输出；请求握手沿后下一拍离开 state1；payload 在 state1 随当前输入组合变化，无专用保持寄存器"
    source: "DeqModule/DeqModule.sv#L180-L290,L313-L316,L426-L436,L656-L673"
    basis: inferred
    next_action: "确认 memoryType 合法编码、hasException/vecInactive 门控、id 仅 7 位丢弃 flag 的合同、addr 低 12 位来自 vaddr 的依据以及请求 payload 的保持责任方"
  - id: R-NC
    statement: "NC 请求（isNC=memoryType_0[0]&~memoryType_0[1]=1）在 state1 被 req_ready 接受后进入 uncacheState=2；state2 仅在 toUncacheBuffer_idResp_valid=1 且 idResp_bits_is2lq=0 时下一拍回到 state0，同时当拍 io_rdataPtrMoveCnt 计入 1；is2lq=1 的 idResp 不结束、不推进指针；不在 state2 时 idResp 不改变状态或计数；idResp 无 ready 输出"
    precondition: "NC 请求已被 UncacheBuffer 接受并处于 state2；UncacheBuffer 在合法时机返回 idResp_valid；rdata 输入保持稳定到完成"
    observation: "状态可见效果：io_toRob_mmioBusy（state2 仍为 1）、io_toUncacheBuffer_req_valid=0、io_rdataPtrMoveCnt、后续 writeBack_valid；无直接 state 端口"
    timing: "state1 握手沿进入 state2；state2 在 idResp_valid&~is2lq 的时钟沿回到 state0；io_rdataPtrMoveCnt 在该组合拍即计 1，上游下一拍推进 rdata"
    source: "DeqModule/DeqModule.sv#L314-L316,L433-L440,L679,L708-L718"
    basis: inferred
    next_action: "确认 NC 完成是否只需要正确方向 idResp、is2lq 编码来源、完成拍时序及无 ready/背压是否存在"
  - id: R-MMIO
    statement: "MMIO 请求（isNC=0）在 state1 被 req_ready 接受后进入 uncacheState=3；state3 等待 toUncacheBuffer_resp_valid=1（无 ready 端口，posedge 采样）后下一拍进入 state4；state4 输出 io_writeBack_valid=1，在 writeBack_ready & writeBack_valid 时下一拍回到 state0，且当拍 io_rdataPtrMoveCnt 计 1；state4 有效期间写回 payload 组合直通（见 R-WB/R-WB-HOLD）；uncache 路径没有 denied/corrupt 输入，MMIO 不产生 exceptionVec 错误位；state3 会清 hasHardwareError/hasAccessFault（与 CBO 并发时优先清零）"
    precondition: "MMIO 请求已被 UncacheBuffer 接受；下游在合法时机返回 resp_valid 且最终满足 writeBack_ready；state4 期间 VSQ headRobIdx 与 rdata lane0 输入保持稳定"
    observation: "io_writeBack_valid 与 bits、io_rdataPtrMoveCnt、io_toRob_mmioBusy、io_exceptionInfo_valid、io_writeBack_bits_exceptionVec_7/19"
    timing: "state1 握手→state3；resp_valid 采样后下一拍 state4（writeBack_valid）；writeBack 握手后下一拍回 state0；resp 无 ready，state3 采样 resp_valid 即离开；writeBack fire 当拍 rdata 移动计数计 1"
    source: "DeqModule/DeqModule.sv#L313-L317,L415-L424,L437-L446,L680-L699,L708-L718"
    basis: inferred
    next_action: "确认 MMIO 响应合法时序、resp 无 ready 的采样语义、writeBack 背压保持以及 Uncache 路径无 denied/corrupt 的能力边界"
  - id: R-MMIOBUSY
    statement: "io_toRob_mmioBusy = |uncacheState，即 uncacheState 为 state1/2/3/4 任一非空闲态时为 1，回到 state0 时为 0；该信号同时覆盖 NC（state1/2）与 MMIO（state1/3/4）流程，不是仅 MMIO"
    precondition: "uncache FSM 处于任一状态；输入合法驱动状态转换"
    observation: "io_toRob_mmioBusy 与请求/响应/写回事件的相对拍关系；无直接 uncacheState 端口"
    timing: "随 uncacheState 组合输出；入口握手沿进入 state1 后下一拍为 1，state0 后下一拍为 0"
    source: "DeqModule/DeqModule.sv#L679,L426-L446"
    basis: inferred
    next_action: "确认 toRob_mmioBusy 对 NC 与 MMIO 的适用范围是否一致、名称为 mmioBusy 但包含 NC 是否满足 ROB 合同"
  - id: R-CBO
    statement: "cboState==0 且 dataValid_0 & addrValid_0、~hasException_0、isCbo_0、committed_0 时（未检查 vecInactive_0）：若 cboType_0[1:0]==2b11（&cboType_0）下一拍进入 state1（writeZero），否则下一拍进入 state2（flushSb）；state1 中仅当 cboState==1 且 dataQueue_empty 时 cboStall_0=0 允许 Sbuffer 路径，toSbufferValid_0 & dataQueue_0_ready 时下一拍进入 state2（zero 写入在该拍以 wline=1 入队，还需 memoryType_0[1:0]==2b00、committed_0、~vecInactive_0）；state2 输出 io_sbufferCtrl_req_flush=1 且仅当 io_sbufferCtrl_resp_empty & dataQueue_empty 时下一拍进入 state5（cboType_0==2b11）或 state3（cboType_0!=2b11）；state3 输出 io_toDCache_req_valid=1 与 opcode={1b0,cboType_0[1:0]}、address={16h0000,paddrHigh_0[35:0],vaddr_0[11:0]}（64 位），req_ready 握手后下一拍进入 state4；state4 输出 io_toDCache_resp_ready=1，resp_valid & resp_ready 时下一拍进入 state5 并捕获 corrupt/denied；state5 输出 io_writeBack_valid=1，writeBack_ready & writeBack_valid 时下一拍回 state0；cboState 为 3 位，6/7 不可从复位状态到达；多周期流程依赖 rdata lane0 输入（cboType/isCbo/committed/vecInactive 等）保持稳定"
    precondition: "合法 CBO 项：isCbo_0=1、committed_0=1、dataValid_0 & addrValid_0=1、hasException_0=0；cboType_0 取 0..3；zero 流程还需 cacheable memoryType_0[1:0]==2b00 与 vecInactive_0=0 才能完成写 Sbuffer；下游按公平性返回 empty/resp 并在写回时 ready"
    observation: "io_sbufferCtrl_req_flush、io_toDCache_req_valid/bits_opcode/bits_address、io_toDCache_resp_ready、io_writeBack_valid、io_writeToSbuffer_req_0_bits_wline、io_toRob_mmioBusy（仅 uncache）、io_rdataPtrMoveCnt 与状态组合输出；无直接 cboState 端口"
    timing: "状态机按 posedge clock 逐拍推进；state0 入口条件在时钟沿采样；state1 需等待 dataQueue_empty 且 Sbuffer 接受；state2 flush 与等待 empty；state3 req 握手→state4；state4 resp 握手→state5；state5 writeBack 握手→state0；各状态组合输出随状态变化"
    source: "DeqModule/DeqModule.sv#L310-L320,L383-L402,L674-L700; DeqModule/NewStoreQueue.scala#L914-L921"
    basis: inferred
    next_action: "确认 2 位 cboType 编码（zero=2b11？）、flush 与 empty 的先后关系、zero 流程 state1 与 state2 阶段划分、CBO 输入在流程中保持稳定的责任方及 cboType!=2b11 直接进入 state2 的合法性"
  - id: R-FORCEWRITE
    statement: "io_sbufferCtrl_req_forceWrite 是 1 位寄存输出（reset=0）：每个 posedge clock 下一拍值 = (io_validCnt > 8h3B) | ((io_validCnt > 8h36) & 旧值)，即 validCnt>=60（10 进制）置 1、55<=validCnt<=59 保持旧值、validCnt<=54 清 0；io_validCnt 为 8 位输入，RTL 对完整 0..255 做比较，无范围检查或饱和"
    precondition: "合法 io_validCnt 输入；候选合法范围 0..128 来自上游语义推断而非独立文档；异步复位后初始 0"
    observation: "io_sbufferCtrl_req_forceWrite 相对 io_validCnt 的下一拍值；连续跨越 54/55/59/60 的滞回"
    timing: "io_validCnt 在 posedge clock 采样，输出寄存器同沿更新，相对输入延迟 1 拍；reset 异步清零"
    source: "DeqModule/DeqModule.sv#L403-L414,L701; DeqModule/NewStoreQueue.scala#L934-L944"
    basis: inferred
    next_action: "向设计负责人确认 validCnt 合法范围与阈值常量 60/54、寄存延迟及上电/复位初值；当前来源仅 RTL/源码，未提供独立合同"
  - id: R-WB
    statement: "writeBackValid = (uncacheState==4) | (cboState==5)；io_writeBack_valid=writeBackValid；payload 组合直通：bits_robIdx_flag/value/isFormer = io_fromVirtualStoreQueue_headRobIdx_*；bits_exceptionVec_19=hasHardwareError、bits_exceptionVec_7=hasAccessFault；bits_debugInfo_isMMIO=memoryType_0[1]（表达式 memoryType_0[1] | (~memoryType_0[0] & memoryType_0[1]) 化简）、bits_debugInfo_isNCIO=memoryType_0[0]&~memoryType_0[1]；无 payload 保持寄存器，仅当对应状态且 writeBack_ready & writeBack_valid 时下一拍回到空闲（uncache→0 / cbo→0）；writeBack 背压下状态保持但 payload 随当前输入与异常寄存器变化"
    precondition: "uncache 或 CBO 流程到达写回状态，writeBack_ready 可背压；VSQ headRobIdx 与 rdata lane0 属性输入在写回期间保持稳定（上游责任，未确认）"
    observation: "io_writeBack_valid 与全部 bits_* 在 ready 前后的值；io_rdataPtrMoveCnt 在 fire 拍计 1"
    timing: "state4/state5 组合输出 valid 与 bits；state4/state5 对各自状态在 writeBack_ready & writeBack_valid 的时钟沿离开；无握手完成不推进"
    source: "DeqModule/DeqModule.sv#L317,L383-L388,L680-L690,L445-L446"
    basis: inferred
    next_action: "确认 writeBack 背压保持、debugInfo 解码、headRobIdx/属性保持责任方以及写回完成与 rdata 移动计数的对应"
  - id: R-WB-HOLD
    statement: "期望在 io_writeBack_valid=1 且 io_writeBack_ready=0 的连续拍中，io_writeBack_bits_* 与 io_exceptionInfo_bits_* 保持稳定直到 fire，尤其已捕获的 exceptionVec_19/7 不得因等待 ready 丢失；但当前 RTL：hasHardwareError/hasAccessFault 仅在 cboState==4 拍按 resp_valid&corrupt/denied 捕获，进入 state5 后若 ready=0，下一 posedge 因 _GEN_8=1 且无 resp_ready 会将二者清 0，第二拍及以后 exceptionVec_19/7 变为 0；robIdx/debugInfo/vaddr/isHyper 为输入直通，若上游变化则同样不保持；此为待确认的合同冲突候选"
    precondition: "CBO 非 zero 流程在 state4 捕获 denied 或 corrupt 后进入 state5；writeBack_ready=0 持续至少 1 拍；或 uncacheState=3（MMIO 等待 resp）与 CBO 响应并发"
    observation: "io_writeBack_valid、io_writeBack_bits_exceptionVec_19/7 与其余 bits 在连续 ready=0 拍的值；io_exceptionInfo_valid/bits 同期值；rdata/VSQ 输入变化对 payload 的影响"
    timing: "state5 第一拍 exceptionVec 为捕获值；若未 fire，下一拍起为 0；payload 各字段随对应输入组合变化；无冻结寄存器"
    source: "DeqModule/DeqModule.sv#L415-L424,L680-L699,L383-L424"
    basis: open
    next_action: "请设计/ROB 负责人确认 writeBack/exceptionInfo 在背压下是否必须保持、异常位丢失是否为 RTL 缺陷、以及上游 headRobIdx/rdata 保持责任；取得独立合同前不把该保持义务计为通过"
  - id: R-EXC
    statement: "hasHardwareError/hasAccessFault 为 1 位寄存器（reset=0）；每个 posedge clock 更新为 ~(uncacheState==3) & (cboState==4 ? (io_toDCache_resp_valid & corrupt/denied) : (~((uncacheState==4)|(cboState==5)) & 旧值))；因此仅在 cboState==4 且 uncacheState!=3 时按 resp_valid&corrupt/denied 捕获；uncacheState==3 无条件清零；离开 state5/state4 的下一沿清零；其余状态保持；输出到 io_writeBack_bits_exceptionVec_19/7 与 io_exceptionInfo_bits_exceptionVec_19/7；io_exceptionInfo_valid=writeBackValid；exceptionInfo_bits_robIdx_* 取 VSQ headRobIdx；exceptionInfo_bits_vaddr={14h0000,rdataDataEntries_0_vaddr[49:0]}（50→64 零扩展）；exceptionInfo_bits_isHyper=rdataDataEntries_0_isHyper；Uncache 路径没有 denied/corrupt 输入端口"
    precondition: "CBO 非 zero 流程到达 state4 且有合法 Cache resp（corrupt/denied 可取）；或 Uncached/MMIO 状态3 与 CBO 并发（清除优先）；exceptionInfo 观察时 rdata lane0 处于对应 CBO 项"
    observation: "io_exceptionInfo_valid 与全部 bits；io_writeBack_bits_exceptionVec_19/7；state4→state5→state0 跨拍异常位；io_writeBack_bits_debugInfo_*"
    timing: "响应拍（cboState==4 组合）在 posedge clock 捕获到寄存器，下一拍 state5 输出异常位；若未同拍 fire，下一拍被清；exceptionInfo_valid 与 writeBack_valid 同拍"
    source: "DeqModule/DeqModule.sv#L415-L424,L684-L699"
    basis: inferred
    next_action: "确认 Cache denied/corrupt 到 exceptionVec_7/19 映射、清除时序是否预期、Uncache 路径无错误信号的能力边界与 lane1 无 isHyper 端口的处理"
  - id: R-IDLE
    statement: "各路径按各自条件独立门控，无全局单一使能：Sbuffer lane0 需 memoryType_0[1:0]==2b00、~cboStall_0、committed_0、~vecInactive_0（cross16Byte_0 还需两入口 ready），不检查 dataValid/addrValid/hasException；Sbuffer lane1 需 lane1 与 lane0 cacheable、~isCbo_1/~isCbo_0/~cboStall_0、~unalignStall_1、committed_1、~vecInactive_1 且 toSbufferValid_0，或 cross16Byte_0 & toSbufferValid_0；Uncache 入口需 uncacheState==0、memoryType_0[1:0]!=2b00、~isCbo_0、dataValid_0&addrValid_0、~hasException_0、committed_0（不看 vecInactive_0）；CBO 入口需 cboState==0、isCbo_0、dataValid_0&addrValid_0、~hasException_0、committed_0（不看 vecInactive_0）；deqMask 不看 dataValid/addrValid/hasException，只按 R-CREDIT 的 committed/usesCredit/handleFinish/vecInactive/credit 门控；非对应状态的 req/req_ready/idResp/resp 无效输入不改变状态；allocated=0 的槽不输出 Sbuffer valid"
    precondition: "输入项不满足对应路径使能条件，或处于非对应 FSM 状态；验证需逐路径构造前提，不能假设 hasException 阻断 Sbuffer 或 vecInactive 阻断 Uncache/CBO"
    observation: "io_writeToSbuffer_req_0/1_valid、io_toUncacheBuffer_req_valid、io_toDCache_req_valid、io_writeBack_valid、io_sbufferCtrl_req_flush、io_sqDeqCnt、io_rdataPtrMoveCnt、io_fromUnalignQueue_ready"
    timing: "使能/门控组合按拍生效；状态转换仅在时钟沿且满足各状态握手条件时发生；无请求路径不产生幽灵 credit 或指针移动"
    source: "DeqModule/DeqModule.sv#L326-L363,L381-L446,L498-L524,L656-L701"
    basis: inferred
    next_action: "确认各路径使能条件的完整合法域与优先级，特别确认 hasException 与 Sbuffer/deq、vecInactive 与 Uncache/CBO 的交互是否有额外上游约束"
  - id: R-DOMAIN
    statement: "合法输入域候选：rdata 与 deq 是两个独立读取位置（rdata 指向未进入写出流水的头部，deq 指向未收到完成 credit 的头部），各自由上游按移动计数推进；顶层 rdataPtrExt 只有 lane0 输入，deqPtrExt 有 lane0/lane1 两路 8 位 {first_flag,second_flag,value[5:0]}；memoryType 候选编码 000 cacheable、001/101 NC、010 PBMT IO、111 device IO，RTL 判定使用 [1:0]==00 为 cacheable、[1:0]!=00 为 uncache 路径，isNC=[0]&~[1]、memBackTypeMM=~[2]；cboType 为 2 位 [1:0]，zero 判定为 &cboType==2b11；validCnt 为 8 位；vecInactive 需与 dataValid/addrValid/Uncache/CBO 互斥、hasException 是否允许 cacheable store 需确认；cross16Byte 需匹配完整 8 位 SqPtr 的 UQ 第二页；输入在不可变窗口内需保持稳定（请求/写回/状态转换期间）；下游 Sbuffer ready 模式（是否可不对称）、Uncache idResp/resp 与 DCache req/resp、writeBack ready 的公平性/唯一响应假设尚无独立合同"
    precondition: "作为所有场景的输入合法性约束；环境需记录每字段生成来源与合法域依据"
    observation: "环境生成的输入域与 RTL 接收条件对照；不可观察字段与剪裁见第 7 节"
    timing: "不适用（输入合法性定义）"
    source: "DeqModule/DeqModule.sv; DeqModule/EnterSbufferQueue.sv; DeqModule/NewStoreQueue.scala（仅 RTL/源码线索，未登记独立文档）"
    basis: open
    next_action: "请需求/设计负责人提供 DeqModule/PSQ/UQ/Sbuffer/Uncache/Cache 接口合同（memoryType/cboType 编码、vecInactive/hasException 互斥、输入保持、ready/响应公平性与复位取消语义）；确认前场景只覆盖推导域并保持 open"
checkpoints:
  - id: C-RESET
    requirement: R-RESET
    stimulus: "在空闲、uncache/CBO 等待响应、写回态及 Sbuffer 队列非空（1/2 项）前态分别施加异步 reset，释放后发送新合法事务；另覆盖 reset 在时钟沿之间拉高"
    observation: "复位前后输出引脚与公开指针/credit 可见效果；复位后新事务的 req/writeBack/exceptionInfo 与计数输出；无法直接观察 entries 数据与内部状态"
    comparison: "按 RTL 复位分支核对状态收敛、allocated=0 屏蔽 entries、无旧事务伪 writeBack/credit/请求；entries 不复位与在途取消终态待合同确认，未确认前不计为通过检查"
  - id: C-CACHE
    requirement: R-CACHE
    stimulus: "复位后送入合法 committed cacheable lane0 store，覆盖 vaddr[3:0]=0..15、byteMask 边界/data 不同组合、isCbo_0=0、cross16Byte_0=0；另覆盖 hasException=1 与 dataValid/addrValid 不齐的 cacheable committed 输入"
    observation: "Sbuffer 写请求 0 的 addr/vaddr/data/mask/wline 与下一拍出现时序；io_writeToSbuffer_req_0_ready 握手；下游无多余请求"
    comparison: "由输入 vaddr/原始 data/byteMask 独立按字节左旋与 unalignMask 公式计算期望 16B 对齐写，逐字节/逐位比较 mask，并核对无 dataValid/addrValid/hasException 门控差异"
  - id: C-LANE1
    requirement: R-LANE1
    stimulus: "分别驱动 lane0+lane1 双 cacheable 正常项、lane1 cross16Byte=1 且 lane0 cross16Byte=0、UQ 匹配与不匹配（含 flags 不同）且 valid=0/1 的 lane1 地址选择；覆盖 lane1 的 vaddr[3:0]=0..15 与 byteMask"
    observation: "两 lane 写入后 req_0/req_1 的 valid 与 addr/vaddr/data/mask/wline；lane1 被 unalignStall_1 阻塞的拍；UQ 替换 lane1 addr 的条件与优先级"
    comparison: "独立计算 lane1 自身旋转地址/数据/掩码（注意 lane1 正常 mask 不与 unalignMask 相与）与 UQ 地址最外层替换期望；核对 lane1 不越过 lane0、两 lane 均只在合法条件下出现"
  - id: C-SPLIT
    requirement: R-SPLIT
    stimulus: "cross16Byte_0=1 的同页项（UQ 匹配失败）与跨页项（UQ 匹配成功/失败及 valid=0/1），覆盖 vaddr[3:0]=1..15 使 mask 分落两段；同时施加 dataQueue 仅 1 空位与 2 空位/背压"
    observation: "两笔 Sbuffer 请求的 addr/vaddr/data/mask/wline、同拍入队与顺序、UQ ready/valid、下游 fire 后 credit/移动计数"
    comparison: "按输入地址与 UQ 独立计算两段地址/字节/掩码；核对两段同拍入队需两空位、第二段 UQ 地址最外层优先、lane0 条目 deqPtrMove=0/lane1=1、拆分 rdata 移动只计 1、credit 只回补 1"
  - id: C-BACKPRESSURE
    requirement: R-BACKPRESSURE
    stimulus: "连续送入 1/2/3 个 cacheable 项，下游 Sbuffer ready 覆盖全 0、全 1、仅 req_0 ready、仅 req_1 ready、同拍出入复用与满队列"
    observation: "writeToSbuffer_req_0/1 valid/ready 与 payload；端口间条目迁移与 valid 撤销；入队/出队后指针与条目顺序的后果（经输出与 credit/移动计数）"
    comparison: "用独立 2 槽队列模型核对入队/出队计数、同拍复用、无丢项/重项；对不对称 ready 检查 per-port valid 不保持与条目迁移现象并按 R-BACKPRESSURE open 合同记录为未证明，不计通过"
  - id: C-WLINE
    requirement: R-WLINE
    stimulus: "普通 cacheable store、CBO 非 zero、CBO zero（cboState==1 且 dataQueue_empty）及 cross16Byte_0=1 与 isCbo_0/cboType_0==2b11 组合；覆盖 lane1 isCbo_1 输入"
    observation: "io_writeToSbuffer_req_0_bits_wline 与 req_1_bits_wline；对应 req valid 与入队/输出拍"
    comparison: "按 isCbo/cboType/cross16Byte 独立判定期望 wline；核对 2 位 cboType 全 1 判定、lane1 有效时 wline 恒 0、cross16Byte+CBO zero 的 wline=0 及无 rdata 移动/credit 行为"
  - id: C-CREDIT
    requirement: R-CREDIT
    stimulus: "合法 deq 序列覆盖普通 cacheable/Split/CBO/NC/MMIO/inactive 项，覆盖 uses_0/uses_1 组合、sbufferCreditCount 0/1/>=2 边界、deqPtrExt_0/1 不同值、deqPtrMove 回补与消费同拍"
    observation: "io_sqDeqCnt、io_deqPtrExtNext_0/1、io_fromUnalignQueue_ready、io_rdataPtrMoveCnt；credit 通过 deqMask/计数后续行为间接观察"
    comparison: "独立生命周期账本按公开 fire 事件维护 7 位 credit 与 8 位指针，逐拍比较 deqMask/deqCount/Next；检查 credit 守恒/模 128 回绕/不重复或提前释放，并将无直接 credit 端口列为观察限制"
  - id: C-RDATAMOVE
    requirement: R-RDATAMOVE
    stimulus: "同时或交替构造 Sbuffer 入队接受（单/双 lane、cross16Byte、CBO zero）、NC idResp（is2lq=0/1）、MMIO/CBO writeBack fire、单/双 vecInactive 前缀与 dataQueue 空/非空"
    observation: "io_rdataPtrMoveCnt、io_sqDeqCnt、下游实际 Sbuffer fire/deqPtrMove 与 rdata 移动的拍差"
    comparison: "独立事件模型按 A/C/B/P 各项逐拍计算期望 2 位计数；区分入队接受与下游 fire、拆分只计 1、vecInactive 前缀条件、NC is2lq 过滤与 A 与 C/B/P 的合法互斥域"
  - id: C-UQREADY
    requirement: R-UQREADY
    stimulus: "UQ sqIdx 等于/不等于 deqPtrExt_0（含 flags 不同但 value 相同），且 deqCount 为 0/1/2；覆盖 fromUnalignQueue_valid=0/1"
    observation: "io_fromUnalignQueue_ready 与 deqPtrExt_0/sqIdx/deqCount 的逐拍关系；UQ 侧消费握手"
    comparison: "按完整 8 位指针与 deqCount 非零独立计算期望 ready；核对 ready 不依赖 valid 以及越界/不匹配恒 0"
  - id: C-VECINACTIVE
    requirement: R-VECINACTIVE
    stimulus: "单/双 vecInactive 项（lane0 only、lane1 only、双 lane）与前后活跃项组合，覆盖 dataQueue 空/非空、committed=0/1；另构造 vecInactive 与 Uncache/CBO 入口条件重叠输入以核对域缺口"
    observation: "toSbuffer 无请求、io_toUncacheBuffer_req_valid、io_toDCache_req_valid、io_sbufferCtrl_req_flush、io_rdataPtrMoveCnt、io_sqDeqCnt"
    comparison: "按 C/B 独立前缀规则核对无 Sbuffer 请求、移动次数（仅 lane0=1、双 inactive=2、仅 lane1=0）、不重复计数；对 vecInactive 与 Uncache/CBO 重叠行为记录为合法域待确认"
  - id: C-UNCACHE
    requirement: R-UNCACHE
    stimulus: "memoryType 取候选合法非 cacheable 编码（001/010/101/111 及 011/110 边界），覆盖 vaddr[3]=0/1、vaddr[3:0] 全偏移、dataValid/addrValid/hasException/committed 组合、state1 req_ready 背压与输入稳定性"
    observation: "io_toUncacheBuffer_req_valid 与全部 bits 字段、req_ready 握手、state1→state2/state3 的下一状态可见输出；id 7 位与 flags 丢弃"
    comparison: "由独立输入历史计算 robIdx/addr/vaddr/data/mask/id/nc/memBackTypeMM 并按字段宽度比较；核对入口 gate、id 截断、payload 组合直通及背压期间上游保持前提"
  - id: C-NC
    requirement: R-NC
    stimulus: "NC 请求在 state1 被接受后分别返回 is2lq=1 与 is2lq=0 的 idResp，覆盖无响应等待、idResp 在非 state2 时有效、以及 state2 中 idResp 连续多拍"
    observation: "io_toRob_mmioBusy、io_toUncacheBuffer_req_valid、io_rdataPtrMoveCnt、后续 writeBack_valid；无直接 state 端口"
    comparison: "按独立 FSM 模型核对 is2lq=1 不结束且不计数、is2lq=0 恰好结束一次并使 rdata 移动计数当拍+1、非 state2 的 idResp 无副作用、无伪 writeBack"
  - id: C-MMIO
    requirement: R-MMIO
    stimulus: "MMIO 请求在 state1 被接受后延迟返回 resp_valid（单拍/多拍），再施加 writeBack_ready 背压 0/1/2 拍后释放；覆盖与 CBO state4 并发 resp 的边界"
    observation: "io_writeBack_valid/bits、io_toRob_mmioBusy、io_rdataPtrMoveCnt、io_exceptionInfo_valid、exceptionVec_7/19"
    comparison: "按独立协议模型核对 state1→state3→state4→state0 顺序、resp 无 ready 的采样、writeBack 仅 fire 完成并计 rdata 移动 1、state3 清异常寄存器、payload 直通与异常位背压丢失按 R-WB-HOLD 记录"
  - id: C-MMIOBUSY
    requirement: R-MMIOBUSY
    stimulus: "请求前、NC 的 state1/state2、MMIO 的 state1/state3/state4 及完成后采样 io_toRob_mmioBusy"
    observation: "io_toRob_mmioBusy 与公开请求/响应/写回事件的相对拍"
    comparison: "与独立 uncacheState 非零模型逐拍比较；核对 busy 同样覆盖 NC 并确认是否符合 ROB 合同（合同未确认前保留 open）"
  - id: C-CBO
    requirement: R-CBO
    stimulus: "cboType=0..3 的合法 CBO 项，覆盖 zero（2b11）与非 zero、state1 等待 dataQueue_empty 与 Sbuffer 接受、state2 flush 与 empty 等待、state3 req 背压、state4 resp 延迟/无响应、state5 writeBack 背压；另构造 state1 条件不满足的卡死输入与多拍输入变化"
    observation: "io_sbufferCtrl_req_flush、io_toDCache_req_valid/opcode/address、io_toDCache_resp_ready、io_writeBack_valid、io_writeToSbuffer_req_0_bits_wline、io_rdataPtrMoveCnt；无 state 端口"
    comparison: "独立 CBO 流程模型核对状态顺序、zero 在 state1 的 wline 写入且 state1→state2、state2 等待 empty 后 zero→state5/非 zero→state3、req/resp 握手、WB fire、多周期输入保持前提与 state1 无超时卡死风险"
  - id: C-FORCEWRITE
    requirement: R-FORCEWRITE
    stimulus: "io_validCnt 覆盖 0..255 中 53/54/55/59/60/61 及回退边界，含连续多拍同值与跨阈值往返；reset 后首拍"
    observation: "io_sbufferCtrl_req_forceWrite 相对 io_validCnt 的下一拍值与 reset 初值"
    comparison: "用独立滞回参考 next=(validCnt>59)|(validCnt>54&old) 逐拍比较；核对 1 拍寄存延迟、阈值 60/54 与 8 位输入全域；合法范围待合同确认"
  - id: C-WB
    requirement: R-WB
    stimulus: "到达 uncacheState4（MMIO）与 cboState5（CBO zero/非 zero）并施加 writeBack_ready 背压与释放；变化 VSQ headRobIdx 与 rdata lane0 属性输入以核查直通影响"
    observation: "io_writeBack_valid 与 bits_robIdx/exceptionVec/debugInfo 在 ready 前后的值；io_rdataPtrMoveCnt 在 fire 拍"
    comparison: "按独立期望 robIdx/异常/调试位比较 valid 与 payload；核对仅 fire 推进状态、无 payload 保持寄存器、上游保持前提与 debugInfo 化简；对背压变化按 R-WB-HOLD 未证明记录"
  - id: C-WB-HOLD
    requirement: R-WB-HOLD
    stimulus: "CBO state4 捕获 denied/corrupt 后进入 state5，且 writeBack_ready=0 持续 1/2/多拍；另测 uncacheState3 与 CBO state4 并发响应"
    observation: "同一笔写回在连续 ready=0 拍中 io_writeBack_bits_exceptionVec_19/7、io_exceptionInfo_bits_exceptionVec_19/7 与其余 bits 的变化；上游输入变化对直通字段的影响"
    comparison: "按 Decoupled 保持期望检查异常位与 payload 是否稳定；当前 RTL 预期第二拍起异常位清 0、直通字段随输入变化，作为合同冲突候选保留，须负责人确认后定义期望，当前不得计为已完成检查"
  - id: C-EXC
    requirement: R-EXC
    stimulus: "CBO non-zero 流程在 state4 分别注入 resp corrupt=1/denied=1/两者组合/均 0，并覆盖 uncacheState3 并发清除、离开 state5 后清 0、reset 清 0；核对 vaddr 高位与 isHyper 透传"
    observation: "io_exceptionInfo_valid 与 bits_robIdx/exceptionVec_19/7/vaddr/isHyper；io_writeBack_bits_exceptionVec_19/7；跨拍与背压拍"
    comparison: "独立期望错误位仅在 cboState4 且 uncacheState!=3 捕获、state5 下一拍输出、其他条件保持/清除；核对 vaddr={14h0, rdata0_vaddr} 零扩展、isHyper=rdata0_isHyper、Uncache 路径无错误输入"
  - id: C-IDLE
    requirement: R-IDLE
    stimulus: "逐路径构造不满足使能的输入：committed=0、vecInactive=1、hasException=1、dataValid/addrValid 不齐、memoryType[1:0] 分类、isCbo 组合、cross16Byte 缺入口、队列满/空；并注入非对应状态的 req_ready/idResp/resp_valid"
    observation: "所有请求 valid、flush、writeBack_valid、mmioBusy、sqDeqCnt、rdataPtrMoveCnt、fromUnalignQueue_ready；逐路径对照输出"
    comparison: "按 R-IDLE 的逐路径使能表独立计算期望；核对无对应路径请求/credit/指针推进，且不错误假设 hasException 阻断 Sbuffer 或 vecInactive 阻断 Uncache/CBO；域未确认部分保留 open"
  - id: C-DOMAIN
    requirement: R-DOMAIN
    stimulus: "按推导合法域生成 rdata/deq 输入并记录每字段生成来源、编码、互斥与保持窗口；构造未确认编码/互斥边界的独立诊断输入并标注其非合法域性质"
    observation: "DUT 接收行为、端口可见输出与上游字段约束对照；观察不到的字段记录在第 7 节"
    comparison: "对照待确认接口合同与第 7 节观察精度表；当前无独立合同，仅记录推导域、字段裁剪与缺口，不把推导域检查计为 confirmed"
```

## 3. 接口、时钟复位与握手边界

### 3.1 端口分组、方向与位宽

- 实际导出顶层端口以 `DeqModule/DeqModule.sv` L46-L168 为准：共 66 个输入、55 个输出；无参数、无 inout。输入按组计数：clock/reset 2；rdataDataEntries_0 7（vaddr[49:0]、paddrHigh[35:0]、byteMask[15:0]、data[127:0]、memoryType[2:0]、cboType[1:0]、isHyper）；rdataDataEntries_1 6（同上但无 isHyper）；rdataCtrlEntries_0 7（dataValid、addrValid、vecInactive、cross16Byte、hasException、committed、isCbo）；rdataCtrlEntries_1 4（vecInactive、cross16Byte、committed、isCbo）；deqCtrlEntries_0/1 各 4（vecInactive、committed、handleFinish、isCbo）；deqDataEntries_0/1 各 memoryType[2:0]；其余握手/指针/响应输入 12+9+1+3+1+1+3（见 RTL 头）；输出按组计数：toUncacheBuffer 请求 11（valid、robIdx flag/value[7:0]/isFormer、addr[47:0]、vaddr[49:0]、data[63:0]、mask[7:0]、id[6:0]、nc、memBackTypeMM）；toDCache 4（req_valid、req_bits_opcode[2:0]、req_bits_address[63:0]、resp_ready）；mmioBusy 1；writeToSbuffer_req_0/1 各 6（valid、vaddr[49:0]、data[127:0]、mask[15:0]、addr[47:0]、wline）；writeBack 8（valid、robIdx flag/value/isFormer、exceptionVec_19、exceptionVec_7、debugInfo_isMMIO、debugInfo_isNCIO）；exceptionInfo 8（valid、robIdx flag/value/isFormer、exceptionVec_19、exceptionVec_7、vaddr[63:0]、isHyper）；sbufferCtrl 2（flush、forceWrite）；deqPtrExtNext_0/1 各 3（first_flag、second_flag、value[5:0]）；rdataPtrMoveCnt[1:0]；sqDeqCnt[1:0]；fromUnalignQueue_ready。
- 特别核对：顶层只有 `io_rdataPtrExt_0_*`（3 个引脚），没有 `io_rdataPtrExt_1_*`；`io_deqPtrExt_0_*` 与 `io_deqPtrExt_1_*` 各有 3 个引脚；所有 SqPtr 均为 8 位 {first_flag,second_flag,value[5:0]} 多 flag 环形指针，不是单一 8 位 value。`cboType` 是 2 位 [1:0]（不是 3 位），`rdataCtrlEntries_1` 没有 dataValid/addrValid/hasException，`rdataDataEntries_1` 没有 isHyper；顶层没有 `hartId`、`perfMmioBusy`、`diffStore` 端口，也没有 Sbuffer 的 `prefetch`/`vecValid` 输出或 dataQueue 的 `empty/full/freeCount` 输出（这些在 Scala 接口存在但被生成 RTL 裁剪/未导出，见第 7 节）。

### 3.2 时钟与复位

- 顶层有 `clock` 与 `reset` 两个输入；所有时序状态均由 `posedge clock` 更新；`reset` 为高有效异步复位（`always @(posedge clock or posedge reset)`），覆盖 `DeqModule` 的 cboState、uncacheState、sbufferCreditCount、hasHardwareError、hasAccessFault、forceWrite 寄存，以及 `EnterSbufferQueue` 的 allocated_0/1 与四个指针寄存器。
- `EnterSbufferQueue` 的 entries_0/1 数据寄存器位于仅 `always @(posedge clock)` 块中，没有复位分支；复位后其内容不变但 allocated_0/1=0 使 req valid=0，复位后新入队覆盖对应槽。复位期间 `io_toUncacheBuffer_req_valid=0`、`io_toDCache_req_valid=0`、`io_toDCache_resp_ready=0`、`io_writeBack_valid=0`、`io_exceptionInfo_valid=0`、`io_sbufferCtrl_req_flush=0`、`io_sbufferCtrl_req_forceWrite=0`、`io_toRob_mmioBusy=0`、`io_writeToSbuffer_req_*_valid=0`；组合输出 `io_sqDeqCnt/io_rdataPtrMoveCnt/io_deqPtrExtNext_*` 仍随输入组合变化（不因 reset 自动清零其组合值）。
- 在途事务取消终态、复位生效沿与旧 credit 清零要求没有独立合同（`basis=open`，见 R-RESET）；环境不得把 reset 后空闲现象直接当作硬件验收。

### 3.3 真实握手、有效/状态信号与无握手输入

- 真实 valid/ready 握手对：`io_toUncacheBuffer_req_valid`（输出）与 `io_toUncacheBuffer_req_ready`（输入）；`io_toDCache_req_valid`/`io_toDCache_req_ready`；`io_toDCache_resp_valid`（输入）/`io_toDCache_resp_ready`（输出）；`io_writeToSbuffer_req_0_valid`/`io_writeToSbuffer_req_0_ready` 与 `io_writeToSbuffer_req_1_valid`/`io_writeToSbuffer_req_1_ready`（每端口独立，但内部为共享 2 槽队列，见 R-BACKPRESSURE）；`io_writeBack_valid`/`io_writeBack_ready`；`io_fromUnalignQueue_valid`（输入）/`io_fromUnalignQueue_ready`（输出）。
- 仅 valid/pulse 而无 ready 的输入：`io_toUncacheBuffer_idResp_valid` 与 `io_toUncacheBuffer_idResp_bits_is2lq`（DUT 无相应 ready 输出，在 state2 采样）、`io_toUncacheBuffer_resp_valid`（无 ready，在 state3 采样）；`io_sbufferCtrl_resp_empty` 是无 valid/ready 的电平输入（state2 采样）。
- 仅 valid 无 ready 的输出：`io_exceptionInfo_valid`（=writeBackValid，无 ready 端口，与 writeBack 同拍；不参与独立握手）、`io_sbufferCtrl_req_flush` 与 `io_sbufferCtrl_req_forceWrite`（状态/寄存器电平控制输出）；`io_toRob_mmioBusy`（状态电平）。
- 无 valid/ready 的数据/属性输入：`io_rdataDataEntries_*`、`io_rdataCtrlEntries_*`、`io_deqCtrlEntries_*`、`io_deqDataEntries_*`、`io_rdataPtrExt_0_*`、`io_deqPtrExt_0/1_*`、`io_validCnt`、`io_fromVirtualStoreQueue_headRobIdx_*`、`io_fromUnalignQueue_bits_paddr 与 sqIdx`；这些是按指针/状态位置由上游提供的电平字段，不得为本层虚构额外 valid/ready 握手义务；其合法保持窗口由上游合同/第 4 节 open 项定义。
- 无握手的组合输出：`io_deqPtrExtNext_0/1_*`、`io_rdataPtrMoveCnt[1:0]`、`io_sqDeqCnt[1:0]`、`io_toUncacheBuffer_req_bits_*`、`io_toDCache_req_bits_*`、`io_writeToSbuffer_req_*_bits_*`、`io_writeBack_bits_*`、`io_exceptionInfo_bits_*`（后四类 payload 的稳定性取决于上游输入稳定或内部寄存 entries，见各要求）。
- 内部子块连接：`DeqModule` 在 L488-L655 实例化 `EnterSbufferQueue dataQueue`，连接 clock/reset、`io_fromDeqModule_0/1_ready/valid/bits_*`（内部 toSbufferValid_0/1 为 valid）、`io_toSbuffer_req_0/1_*`（对顶层 writeToSbuffer_req_*）、`io_deqPtrMove_0/1`、`io_empty`；顶层没有导出 `dataQueue` 的 ready/empty/full/freeCount，其行为只能经顶层写请求、credit/移动计数与状态间接观察。

## 4. 合法输入域（候选，basis=inferred/open）

- rdata 与 deq 是两个独立读取位置：rdata 指向尚未进入写出流水的头部，deq 指向尚未收到完成 credit 的头部，各自随公开指针/移动计数推进；不能强制把两者绑成同一索引。
- 普通 store 需要 committed 许可；`dataValid/addrValid` 与 `vecInactive` 不应冲突（`vecInactive` 项不应同时请求数据写出），但当前 RTL 的 Uncache/CBO 入口不检查 `vecInactive`，Sbuffer/deq 不检查 `dataValid/addrValid`，因此合法域必须由上游合同明确互斥，否则会暴露多路径重叠行为。
- `hasException` 仅在 Uncache/CBO 入口被门控，不阻断 Sbuffer 与 deq；合法域需确认异常项是否一定 non-cacheable 且不 committed，或是否允许 Sbuffer 写出。
- memoryType 候选编码：2 位 cacheable 判定 `[1:0]==2b00`（候选 000/100），非 cacheable 判定 `[1:0]!=2b00`；isNC=`[0]&~[1]`，memBackTypeMM=`~[2]`；候选合法 000/001/010/101/111，011/110 仅接口边界，不作为合法随机域。
- cboType 为 2 位 [1:0]，zero 判定 `&cboType==2b11`（值 3），其余 0/1/2 走非 zero flush 流程；历史文档的 3 位 cboType 与当前 RTL 2 位不一致，需独立 CBO 编码合同确认。
- cross16Byte 项需要匹配完整 8 位 SqPtr（含 first_flag/second_flag/value[5:0]）的 UQ 第二页；UQ 仅在对应首段被真实流水接受时按上游消费规则弹出；UQ 地址替换作用于 lane1 地址最外层（见 R-LANE1/R-SPLIT）。
- 多周期流程与背压期间需要上游保持输入：Uncache state1 的 payload 与 isNC、CBO 各状态依赖的 cboType/isCbo/committed/vecInactive/memoryType、writeBack state4/5 的 VSQ headRobIdx 与 rdata lane0 属性；当前 RTL 无内部快照。
- 下游公平性/唯一响应假设：Sbuffer req_0/req_1 ready 的合法模式（可否不对称）、Uncache req_ready、idResp/resp、DCache req_ready/resp、writeBack_ready 最终可握手且每次已接受请求恰好一次响应；这些均无已登记独立合同（`documents={}`），因此 R-DOMAIN 保持 `open`。
- 数值范围候选：validCnt 8 位输入，RTL 比较完整 0..255，上游候选 0..128 未确认；sqDeqCnt/rdataPtrMoveCnt 为 2 位输出；credit 7 位内部寄存器；SqPtr 8 位含双 flag。

## 5. 责任边界与上下游承接

- 本层负责：DeqModule 的写出路径选择（cacheable/NC/MMIO/CBO/vecInactive）、字节旋转与掩码生成、cross16Byte 拆分、双 lane 入队门控、Uncache/CBO 状态机、writeBack/exceptionInfo 生成、deq credit 与指针推进计数、forceWrite 滞回，以及真实子块 EnterSbufferQueue 的完整行为（2 槽存储、指针、同拍复用、背压）。
- 上游承接：VSQ/PSQ 产生 rdata/deq 条目、committed/handleFinish 许可、SQ 指针（含 rdataPtrExt_0 与 deqPtrExt_0/1）、validCnt、VSQ headRobIdx；UnalignQueue 产生第二页 paddr 与完整 8 位 sqIdx 并负责消费；lane1 数据/控制字段由上游提供（无 hasException/isHyper 等导出字段的语义归属上层）。本层不验证 SQ 分配/退休、ROB 退休、UQ 生产逻辑，也不负责上游字段在保持窗口内的稳定性。
- 下游承接：Sbuffer 实际存储与排空（`sbufferCtrl_resp_empty`）、对 writeToSbuffer_req_0/1 ready 的合法模式与消费、UncacheBuffer 请求处理/idResp/resp、DCache/Cache 响应与 corrupt/denied 生成、writeBack 消费；这些块的真实行为不由本层 PASS 替代。
- 层间交接缺口：Uncache 路径无 denied/corrupt 输入（与 CBO 路径不对称）；顶层无 rdataPtrExt_1、无 dataQueue/内部 FSM 状态输出、无 Sbuffer prefetch/vecValid 输出；lane1 缺 dataValid/addrValid/hasException/isHyper；writeBack/exceptionInfo 在背压下的保持责任以及 hasHardwareError/hasAccessFault 第二拍清除是否为缺陷，均需上层/负责人确认（见第 7、9 节）。

## 6. 主要功能与验证风险

1. 字节旋转与掩码对齐：`outData_0/outMask_0` 的 selectOffset 为 `(0-vaddr[3:0]) mod 16` 的循环右移（等价按 `vaddr[3:0]` 循环左移），lane0 mask 再与 `(16bFFFF << vaddr[3:0])` 相与；lane1 正常路径 mask 不与 unalignMask 相与。只比对同款旋转或忽略 lane1 mask 差异会漏检。
2. cross16Byte 与 UQ 地址替换：第二段地址、vaddr+0x10、复用 lane0 data/outMask、UQ 完整 8 位 SqPtr 匹配（含双 flag）且地址替换在 lane1 最外层优先（即使非 cross16Byte 也会替换 lane1 addr）是高风险点；`toSbufferValid_0` 在 cross16Byte 时组合依赖两入口 ready，不是独立于 ready 的标准 valid。
3. lane1 独立路径被忽略：lane1 正常项受 `unalignStall_1 = cross16Byte_1 & ~cross16Byte_0` 阻塞且要求 lane0 有效；lane1 缺 dataValid/addrValid/hasException/isHyper 端口；lane1 条目的 deqPtrMove 在 RTL 中硬连为 1（包括拆分第二段），与 lane0 `~cross16Byte & ~headIsCboZero` 不同。
4. Sbuffer credit 生命周期：credit 由真实下游 fire 的 deqPtrMove 回补，credit 内部 7 位无导出端口，deqMask 依赖 credit 非零/>=2 的分档；lane1 需 credit>=2（uses0&uses1）且拆分只回补 1 credit；无饱和/下溢保护；需独立账本核对守恒、不提前/重复释放及模 128 回绕。
5. 双端口 EnterSbufferQueue 背压与顺序：两槽队列、无 flow-through、同拍出队释放可复用槽、enq 优先于 deq；但 req_0/req_1 ready 可独立，deq 指针按 fire 总数推进会使未握手条目跨端口迁移、per-port valid 可能撤销，且源码低端口无效 XSError 未出现在生成 RTL 中；与标准 Decoupled 保持/顺序期望存在冲突候选，需 Sbuffer 合同确认。
6. CBO 状态流程与输入保持：cboType 为 2 位（zero=2b11），zero 路径实际为 state0→state1（发 wline=1 写 Sbuffer）→state2（flush 并等待 empty）→state5；非 zero 为 state0→state2→state3（DCache req）→state4（resp/异常捕获）→state5。历史 3 位 cboType 及 state1/state2 描述已纠正；多周期流程取决于 rdata lane0 输入稳定，且 state1 若不能满足 cacheable/committed/vecInactive/empty 条件无超时退出。
7. 写回保持与异常清除冲突：hasHardwareError/hasAccessFault 只在 cboState==4 且 uncacheState!=3 拍捕获，进入 state5 后若 writeBack_ready=0，下一拍即被清 0（第二拍起 exceptionVec_19/7 丢失）；robIdx/debugInfo/vaddr/isHyper 均为输入直通无保持寄存器；state3（MMIO 等待 resp）还会无条件清异常位。此为 R-WB-HOLD open 冲突候选。
8. reset 与 entries：异步复位清状态机/credit/forceWrite/allocated 与指针，但 entries_0/1 数据寄存器不复位；复位后 valid 由 allocated=0 屏蔽，组合计数输出仍随输入变化；在途取消终态与 reset 在不同状态/同拍请求时的行为未独立确认。
9. 观察精度与裁剪：cboType 仅 2 位；rdataPtrExt 只有 lane0；`toUncacheBuffer_req_bits_id` 仅 7 位丢弃双 flag；`addr` 用 vaddr[11:0] 拼 paddrHigh；exceptionInfo vaddr 50→64 零扩展；DCache address 高位 16 位补 0、opcode 高位补 0；Sbuffer addr/vaddr 低 4 位固定 0；lane1 缺字段、Sbuffer prefetch/vecValid 与 dataQueue empty/full/freeCount 未导出；详见第 7 节。

## 7. 观察精度与未证明义务

下表逐字段核对规格语义、源码读写者与导出端口（方法来自 observation-precision；所有未确认项保持未证明或承接，不以端口现状改小需求）。

| id | 字段/行为 | 内部语义宽度与源码读写 | 观察端口 | 消费者需要与判断 | 关闭条件 | 承接与影响 |
|---|---|---|---|---|---|---|
| OBS-01 | cboType 编码 | Scala `CboType()` 语义类型；RTL 读 `io_rdataDataEntries_0/1_cboType[1:0]`，用 `&cboType` 判 zero、`{1b0,cboType}` 作 DCache opcode | 2 位输入端口；无独立编码文档 | 消费者 CBO/DCache 需要 2 位编码；历史文档写 3b111 与 RTL 冲突，判断：保留 inferred | 提供独立 CboType 编码合同确认 zero=2b11 及其他值语义 | 设计/需求；影响 R-CBO/R-WLINE/C-WLINE/C-CBO，不得用 3 位描述 |
| OBS-02 | rdataPtrExt lane1 缺失 | Scala `rdataPtrExt = Input(Vec(EnsbufferWidth, new SqPtr))`；生成 RTL 仅保留 `io_rdataPtrExt_0_*`（3 引脚），无 lane1 | 仅 lane0 8 位；lane1 无端口 | RTL 未读取 rdataPtrExt_1；消费者/上层是否依赖 lane1 rdata 指针身份未证明 | 确认 lane1 指针不需要由 Deq 观察（结构证明/上游合同）或记录导出点需求 | 上层/PSQ；无法验证 lane1 rdata 指针匹配/复位，影响 R-SPLIT/R-UQREADY 域 |
| OBS-03 | Uncache id 7 位截断 | `{1b0, io_rdataPtrExt_0_value[5:0]}`，丢弃 first_flag/second_flag；6 位 value 最高位补 0 | `io_toUncacheBuffer_req_bits_id[6:0]` | UncacheBuffer 身份需要完整 sqIdx 8 位还是可接受 7 位未证明；同一 value 不同 flag 会碰撞 | 取得 UncacheBuffer id 合同或结构证明 flags 在途唯一 | 下游 UncacheBuffer；影响 R-UNCACHE/C-UNCACHE，不得声明 id 唯一 |
| OBS-04 | Uncache addr/vaddr 拼接 | `addr={paddrHigh[35:0], vaddr[11:0]}`（48 位）；`vaddr=vaddr[49:0]`；依赖低 12 位同页 | 全字段导出 48/50 位 | 物理地址低 12 位取自 vaddr 的假设需页表/翻译合同确认；paddrHigh 36 位完整 | 提供地址翻译/Uncache 合同确认页内偏移一致 | 上游/需求；影响 R-UNCACHE，若跨页或低 12 位不同则数据/地址错 |
| OBS-05 | Sbuffer addr/vaddr 16B 对齐 | `addr={paddrHigh[35:0],vaddr[11:4],4b0000}`、`vaddr={vaddr[49:4],4b0000}`；原始 vaddr[3:0] 只体现在旋转 data/mask 中 | 48 位 addr、50 位 vaddr | Sbuffer 需要 16B 对齐地址；是否需保留原始字节偏移单独字段未证明（当前无端口） | Sbuffer 写合同确认对齐地址+旋转 data/mask 足够表达字节地址 | 下游 Sbuffer；影响 R-CACHE/R-SPLIT/R-LANE1 |
| OBS-06 | DCache address/opcode 零扩展 | `address={16h0000,paddrHigh[35:0],vaddr[11:0]}`（64 位）；`opcode={1b0,cboType[1:0]}`（3 位） | 3/64 位导出 | Cache 请求地址高位总为 0、opcode 高位总为 0；需 Cache req 合同确认 | 提供 DCache 请求编码合同确认零扩展与 opcode 语义 | 下游 Cache；影响 R-CBO/C-CBO |
| OBS-07 | exceptionInfo vaddr/isHyper | `vaddr={14h0000,rdata0_vaddr[49:0]}`（50→64 零扩展）；`isHyper=rdataDataEntries_0_isHyper`；lane1 无 isHyper 端口 | 64 位 vaddr、isHyper | 异常消费方需要 64 位 VA；零扩展高位固定 0；若异常来自 lane1 或需符号扩展，当前端口/输入无法表达 | 提供 MemExceptionInfo/上层消费合同确认零扩展与 lane1 isHyper 归属 | 上层/ROB；影响 R-EXC/C-EXC，不得声明 lane1 异常属性已验证 |
| OBS-08 | lane1 数据/控制字段裁剪 | Scala SQDataEntryBundle/SQCtrlEntryBundle 含 size/isHyper/dataValid/addrValid/hasException 等；生成 RTL rdataDataEntries_1 无 isHyper，rdataCtrlEntries_1 无 dataValid/addrValid/hasException（有 isCbo/vecInactive/cross16Byte/committed） | 实际导出端口列表 | Deq 逻辑不读取 lane1 这些字段；但若上游语义要求 lane1 异常/dataValid 门控，当前无法观察/传递 | 提供 PSQ/VSQ 接口合同确认 lane1 字段语义；确认无遗漏则可按配置关闭 | 上游 PSQ；影响合法域与 lane1 异常/有效门控，不得用端口现状改小需求 |
| OBS-09 | Sbuffer prefetch/vecValid 与 dataQueue 状态未导出 | Scala `WriteToSbufferReqEntry` 含 prefetch/vecValid，`EnterSbufferQueue` 输出 full/freeCount；生成 RTL 顶层无这些输出，dataQueue 仅内部 io_empty，顶层无 empty/full/freeCount | 顶层无对应端口 | Sbuffer 消费者是否依赖 prefetch/vecValid 或上层是否需要 dataQueue 占用状态未证明；本层仅能经 req/credit/移动计数间接观察 | 取得 SbufferWriteIO 与上层/性能接口合同，确认字段是否被裁剪可接受 | 下游 Sbuffer/上层；影响 R-BACKPRESSURE/覆盖与吞吐观察 |
| OBS-10 | 内部 FSM 状态与队列占用不可直接观察 | Scala/RTL 有 cboState[2:0]、uncacheState[2:0]、allocated_0/1、enq/deq 指针、entries_* 无顶端口 | 仅经 flush/req_valid/resp_ready/writeBack_valid/mmioBusy/sbuffer req valid/wline 间接观察 | 状态只能由行为映射推断；state1 与部分空转状态无直接引脚，entries 内容与 credit 值不可直接读 | 建立独立状态可观察性证明/行为外部等价；需 owner 确认可接受的间接观察 | 本层/验证；影响 C-CBO/C-UNCACHE/C-BACKPRESSURE/C-CREDIT 诊断与覆盖归因 |
| OBS-11 | 指针与计数位宽/回绕 | SqPtr 8 位 {first,second,value[5:0]}；sqDeqCnt/rdataPtrMoveCnt 2 位；deqPtrExtNext 8 位；sbufferCreditCount 7 位内部 | 指针/计数端口可见；credit 仅间接 | credit 值与饱和/下溢无法直接观察；2 位计数理论最大 4 会模 4 回绕；8 位指针按 256 回绕 | 提供指针/credit 合同确认模语义、合法域下并发计数上限与是否需要饱和；建立间接可观察性 | 本层/上游；影响 R-CREDIT/R-RDATAMOVE/C-CREDIT，合法域外期望未证明 |
| OBS-12 | mmioBusy 名称与覆盖范围 | `io_toRob_mmioBusy` 为 `uncacheState` 非零的或，覆盖 NC(state1/2) 与 MMIO(state1/3/4) | 1 位输出 | 名称暗示 MMIO，但实际包含 NC；ROB 消费方是否期望包含 NC 未确认 | 提供 toRob/mmioBusy 合同确认 NC 是否应计入 | 上层 ROB/需求；影响 R-MMIOBUSY/C-MMIOBUSY |
| OBS-13 | validCnt 合法范围与阈值 | 8 位输入完整比较 0..255；阈值常量 >59 置位、>54 保持；历史候选 0..128 来自语义推断 | 8 位输入/1 位寄存输出 | 上游真实 validCnt 范围与阈值常量需合同确认；RTL 不限制 0..128 | 提供 VSQ/PSQ valid 计数范围与 forceWrite 阈值合同 | 上游/设计；影响 R-FORCEWRITE/C-FORCEWRITE 合法域 |
| OBS-14 | debugInfo 解码与属性 | `debugInfo_isMMIO = memoryType_0[1]`（化简）；`debugInfo_isNCIO = memoryType_0[0]&~memoryType_0[1]`；lane1 memoryType 不参与 | 输出 bits | 仅由 lane0 memoryType 解码；MMIO/IO/PBMT 分类是否符合 MemToRob 合同未确认 | 提供 MemToRob/debugInfo 编码合同 | 上层/ROB；影响 R-WB/C-WB |
| OBS-15 | writeBack/exceptionInfo payload 无保持寄存器与错误位清除 | 保持期望与 RTL 直通/清除行为冲突（见 R-WB-HOLD）；消费者可能假设 Decoupled 保持 | valid/ready 与 bits 全导出，无内部快照 | 端口可见但协议稳定性未建立；异常位在 state5 第二拍起为 0；无法从端口判断是缺陷还是预期 | 取得 writeBack Decoupled/MemToRob 合同并由 owner 判定 RTL 是否为缺陷、修复或记录限制 | 设计/上层；影响 R-WB-HOLD/C-WB-HOLD/C-EXC；不得将背压场景算作 PASS |
| OBS-16 | Uncache 路径缺少 denied/corrupt 与额外字段 | RTL toUncacheBuffer 无 resp 数据/错误输入，仅 idResp_is2lq 与 resp_valid；top 仅导出声明字段 | 导出端口为准 | Uncache 错误注入、响应数据等依赖上层/UncacheBuffer；本层无法观察或传递 denied/corrupt | 提供 UncacheWordIO 完整合同与上层验收范围 | 下游 UncacheBuffer/上层；影响 R-EXC 能力边界与残余 |

## 8. 覆盖目标

- 功能覆盖：后续覆盖阶段为 G-RESET/G-CACHE/G-CREDIT/G-UNCACHE/G-CBO/G-WB/G-IDLE 建立与检查点对应的语义 bin（含边界与关键交叉），统计实际已比较的观察，不用场景标签代替采样；重点覆盖双 lane、cross16Byte/UQ、2 槽背压/同拍复用、deqMask credit 0/1/>=2、CBO 2 位 cboType 四值与状态流程、forceWrite 54/55/59/60 边界、writeBack 背压与异常捕获清除。
- 原生覆盖：对真实闭包 `DeqModule.sv` 与 `EnterSbufferQueue.sv` 采集行/分支/toggle 覆盖；零点逐项按 `guide_doc/ut_coverage.md` 归因（缺用例/缺要求/观察限制/有依据不适用），不删 bin、不降 goal、不扩大排除。
- 本阶段仅声明目标，不声称任何覆盖已达标；实际分母与缺口在后续阶段以签名运行和 CoverageInfo 为准。

## 9. 退出约定与残余责任

- 报告交付（允许披露未完成范围）：可交付当前阶段与后续阶段的实际输入盘点、设计/验证规格、环境与测试实现、真实运行结果及明确限制；必须如实列出已执行/未执行场景、PASS/FAIL/INCOMPLETE、inferred/open 未确认项、观察精度缺口、覆盖缺口与承接方。未确认或未运行的范围不得写成 PASS。
- 硬件功能通过（更严格门槛）：要求所有 active 场景在真实原生 DUT 上执行、具备独立 oracle 的实际比较与完成义务、无未解释 FAIL、覆盖目标达成，且关键要求获得独立合同确认。当前 `document_mode=derive` 且无 `confirmed` 依据，故本轮最多达到带限制的报告交付，不得宣称 DeqModule 硬件功能验收通过。
- 残余责任：R-RESET/R-DOMAIN/R-BACKPRESSURE/R-WB-HOLD 的独立合同由需求/设计负责人提供；CBO 编码、validCnt 范围/阈值、SqPtr 双 flag/回绕语义、credit 7 位回绕与无直接观察端口需设计确认；Uncache 错误路径、跨页第二页架构可见性、lane1 字段与 Sbuffer prefetch/vecValid/dataQueue 状态导出由上层/专项验证承接；OBS-01 至 OBS-16 的关闭条件未满足前保持未证明或裁剪记录，不作为已验证范围。
- 本阶段只完成功能与端口理解及设计规格完善；未运行 DUT、未编写测试/环境/场景，不声称任何功能或覆盖已验证。


## 10. 规格复核记录（3.4.2）

### 10.1 核对范围

- 核对对象：本文件第 1-9 节及 YAML 块中的 7 个 `behavior_groups`、21 条 `requirements`、21 个 `checkpoints`；参照 `guide_doc/ut_contracts.md`、`guide_doc/ut_stages.md` 与 `ut_project/results/input_inventory.json`。
- 来源状态：`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`；工作区没有已登记的独立输入文本文档，因此 3.4.1 逐行映射无适用原始文本，未伪造来源文件或行号；仍按 3.4.2 核对了分组、要求、检查点与现有源码依据的一致性。

### 10.2 一致性核对与修正

- 分组覆盖：G-RESET(1)、G-CACHE(5)、G-CREDIT(4)、G-UNCACHE(4)、G-CBO(2)、G-WB(3)、G-IDLE(2) 共覆盖 21 条 requirements，每条 requirement 恰好归属一个行为组；无未归属项、无重复归属、无“其他”兜底。
- 要求-检查点：21 条 requirements 与 21 个 checkpoints 一一对应（C-RESET/C-CACHE/C-LANE1/C-SPLIT/C-BACKPRESSURE/C-WLINE/C-CREDIT/C-RDATAMOVE/C-UQREADY/C-VECINACTIVE/C-UNCACHE/C-NC/C-MMIO/C-MMIOBUSY/C-CBO/C-FORCEWRITE/C-WB/C-WB-HOLD/C-EXC/C-IDLE/C-DOMAIN），引用 ID 同步且含义一致；每条需求的 statement/precondition/observation/timing/source 与对应检查点的 stimulus/observation/comparison 表达同一承诺。
- 本子阶段未发现需修改的 requirement/checkpoint 语义或错链；保留 3.1-3.3 已验收内容，仅追加本复核记录。`basis` 保持 inferred/open，未改为 confirmed。
- 未证明边界：R-RESET、R-BACKPRESSURE、R-WB-HOLD、R-DOMAIN 保持 open；C-RESET、C-BACKPRESSURE、C-WB-HOLD、C-DOMAIN 已注明未确认前不得计为通过检查；OBS-01 至 OBS-16 的观察精度缺口与承接方保持未关闭。

### 10.3 待确认项与后续责任

- 需设计/规格负责人提供独立合同或在重启时登记为独立输入后再确认：复位取消终态与生效沿及 entries 不复位、Sbuffer 双端口 ready 是否可不对称与 per-port valid 保持、CBO 2 位 cboType 编码（zero=2b11）、validCnt 合法范围与 forceWrite 阈值 60/54、memoryType/vecInactive/hasException 合法域与互斥、Uncache id 7 位截断及 addr 低 12 位拼接、lane1 裁剪字段与 rdataPtrExt lane1 缺失、writeBack/exceptionInfo 背压保持与异常位清除、credit 7 位回绕与无导出端口的间接观察边界。
- 上述事项在取得独立依据前保持 open/inferred，不将推导域或未运行范围计为 PASS；本阶段未运行 DUT、未编写测试/环境/场景实现，功能与覆盖均未声称已验证。
