
# DeqModule 静态候选审查

## 范围与来源

本审查在 `static_bug_analysis` 阶段对照 `ut_project/docs/spec/design/DeqModule.md` 与 `ut_project/results/input_inventory.json` 逐文件阅读真实 RTL，检查控制、状态、位宽与时序；在 `static_bug_validation` 阶段逐项复核合法可达性、独立要求与现有原件/运行节点，并仅对可区分假设且必要的项安排定向实验。`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，没有独立合同可作为 `confirmed` 依据，因此没有候选升级为 `rtl`。新增定向运行为 `results/20261226T014432Z-1f201a0e`（4 节点 PASS），既有基线全量为 `results/20261226T013457Z-ba828815`（82 节点 PASS）；`ruled-out` 仅引用实际反证与适用范围，`out-of-domain` 说明承接与依据，其余保持 `unconfirmed` 并写明缺失证据与下一实验。

- `DeqModule/DeqModule.sv`（725 行，SHA256 `875b59855261a30747aca3bffd2caf14f998b0144dfa80c3e0c08b1095713761`）：顶层组合数据/控制路径、CBO/Uncache 状态机、credit/指针/移动计数、writeBack/exceptionInfo 与 `EnterSbufferQueue dataQueue` 实例连接（L488-L655）。
- `DeqModule/EnterSbufferQueue.sv`（298 行，SHA256 `ba82175bb4d6d9829c09c729c931bfa37f4a0d0d6f1ad1e52a3d1c15edc07601`）：2 槽队列、allocated、enq/deq 指针、同拍复用与双端口 ready/valid。
- `DeqModule/NewStoreQueue.scala`（2271 行，SHA256 `4a073d45faa202ca8a608c85de8555b679c6308535c093899322ecdb1cbbdf4d`）：`EnterSbufferQueue` L749-L867 与 `DeqModule` L869-L1498 的源实现、原 XSError 断言与注释语义；其中 L869-L1498 为 DeqModule 类完整范围。

## 逐源分析

### DeqModule/DeqModule.sv

- 字节旋转与掩码：L180-L290 的 `selectOffset=(0-vaddr[3:0]) mod 16` 循环右移 `outData_0/outMask_0`，与 Scala L953-L967 一致；lane0 入队 mask 在 L500 与 `unalignMask_0 = FFFF << vaddr[3:0]` 相与，lane1 正常路径 L574-L637 只旋转 `byteMask_1` 未与 `unalignMask_1` 相与（候选 S-LANE1-MASK-1）。lane1 的 UQ 地址替换在 L505-L517 为最外层优先，即使 `cross16Byte_0=0` 也替换 lane1 地址，合法域需确认（候选 S-UQ-LANE1-ADDR-1）。
- 路径门控：L330-L343 的 `toSbufferValid_0/1`、`unalignStall_1` 与 Scala L1234-L1283 对齐；`cross16Byte_0` 时 `toSbufferValid_0` 组合与 `dataQueue_0_ready & dataQueue_1_ready` 相与（候选 S-SBUF-VALID-READY-1）。Uncache 入口 L426-L431 不检查 `vecInactive`，CBO 入口 L399-L401 也不检查 `vecInactive`（候选 S-VECINACTIVE-ENTRY-1）；Sbuffer 路径不检查 `dataValid/addrValid/hasException`，与规格 R-IDLE/R-CACHE 记录一致。
- CBO 状态机：L389-L402 的 `_GEN_9` 表实现 0→1（zero）/0→2（非 zero）、1→2、2→5/3、3→4、4→5、5→0；state1 仅 `dataQueue_0_ready & toSbufferValid_0` 退出且入口不检查 cacheable/vecInactive/committed 保持（候选 S-CBO-WRITEZERO-STALL-1）。`headIsCboZero` L319-L320 不含 `~cross16Byte`，而 `wline` L495-L497 与 `deqPtrMove` L501-L502 含 `~cross16Byte`，`pipelineConnectFireNum` L372-L377 又按 `headIsCboZero` 强制清零（候选 S-CBO-ZERO-X16-1）。state2 判断 zero/非 zero 使用实时 `cboType_0`（L395-L397），多周期依赖输入保持。
- Uncache 状态机与请求：L426-L446 实现 0→1→2/3→0/4→0；state1 payload L656-L673 为当前输入组合直通无保持寄存器；L670 的 id 仅 `{1'h0, rdataPtrExt_0_value[5:0]}` 丢弃双 flag（候选 S-UNCACHE-ID-TRUNC-1）；顶层无 Uncache resp 的 denied/corrupt 端口（L95-L97），异常捕获只在 CBO state4 读取 DCache resp（L415-L424）（候选 S-UNCACHE-ERR-PORT-1）。`io_toRob_mmioBusy = |uncacheState` L679 同时覆盖 NC 与 MMIO。
- 异常与写回：L415-L424 的 `hasHardwareError/hasAccessFault` 在 `cboState==5` 且 `writeBack_ready=0` 时因 `_GEN_8=1` 下一拍清 0（候选 S-WB-HOLD-1），且 `uncacheState==3` 时由 `~_GEN_6` 无条件清零（候选 S-EXC-CONCURRENT-1）。L680-L699 的 writeBack/exceptionInfo payload 为 VSQ headRobIdx 与 rdata lane0 属性直通，无保持寄存器；`debugInfo_isMMIO` L686-L688 化简为 `memoryType_0[1]`，`isNCIO` L689-L690 为 `memoryType_0[0] & ~memoryType_0[1]`（候选 S-DEBUGINFO-MMIO-1）。
- credit 与移动计数：L344-L380 的 `deqMask_0/1` 用 `_GEN_1` 查表实现 credit!=0 / >=2 门槛，`deqCount` 2 位；L447-L454 的 `sbufferCreditCount` 7 位按模 128 加减，无饱和/下溢保护，Scala L1381-L1382 的 XSError 未保留在生成 RTL；合法域下消费受 credit 门槛约束，但 overflow/underflow 与模回绕仍是观察限制。L708-L718 的 `rdataPtrMoveCnt` 按 A+C+B+P 组合计数并做 2 位截断，`pipelineConnectFireNum` 统计入队接受而非下游 fire；L720-L723 的 `fromUnalignQueue_ready` 要求完整 8 位指针匹配且 `|deqCount`，不依赖 `fromUnalignQueue_valid`。
- 复位：L403-L456 异步复位清 forceWrite、hasHardwareError、hasAccessFault、cboState、uncacheState、sbufferCreditCount；组合输出 `sqDeqCnt/rdataPtrMoveCnt/deqPtrExtNext` 不因 reset 自动清零；`EnterSbufferQueue` 的 entries 数据寄存器不复位（候选 S-RESET-ENTRIES-1）。

### DeqModule/EnterSbufferQueue.sv

- 存储与复位：L87-L98 定义 2 槽 entries（addr/wline/vaddr/data/mask/deqPtrMove），L130-L163 的 entries 写块仅 `always @(posedge clock)` 无复位分支；L170-L201 异步复位 allocated 与四个 2 位 `{flag,value}` 指针，enqPtr_1/deqPtr_1 初值 value=1（L176-L181）。entries_0_deqPtrMove 对 port1 入队硬连 1（L145-L146），与 Scala L1304 `deqPtrMove := true.B` 一致。
- 入队与出队指针：L109-L116 `canEnq_0/1`、`_io_deqPtrMove_0/1_T` 与 `deqSameCycle_0/1`；L117-L125 ready 为 `~allocated(enqPtr) | deqSameCycle`，ready_1 额外与 ready_0 相与；L164-L169 `enqNum/doDeqNum` 为两端口 fire 总数，enq/deq 两组指针各自同时加同一总数。L184-L191 allocated 置位优先于 deqCancel，实现同拍复用；L295-L296 `empty` 比较 enqPtr_0 与 deqPtr_0 的 value/flag。
- 双端口背压与顺序：当 `req_1_ready=1` 而 `req_0_ready=0` 时，仅 port1 fire 使 `doDeqNum=1`，deqPtr_0/1 同时前移 1（L167-L169），deqPtr_0 跳过未 fire 的槽，可能留下无法再访问的 allocated 槽并永久阻塞（候选 S-SBQ-READY-1）。Scala L850 的 `low port is invalid, but i port is valid` XSError 未出现在生成 RTL 中；ready 是否可不对称、per-port valid 是否必须保持需 Sbuffer 独立合同确认。
- 输出与 deqPtrMove：L265-L294 req valid 由 allocated(deqPtrVec_i_value) 组合输出，bits 按 deqPtrVec_i_value 选择 entries；`io_deqPtrMove_i` 为所选条目 deqPtrMove 与对应端口 fire 的与；无同拍 enq→req flow-through。

### DeqModule/NewStoreQueue.scala

- `EnterSbufferQueue` L749-L867：L773 entries 注释 `no need to reset!`；L783-L790 canEnq 与 entries 写入；L792-L799 deqSameCycle；L808-L821 allocated 的 enqSet 优先于 deqCancel；L824-L829 enqPtrVec/deqPtrVec 按 PopCount 总数推进；L831 的队列顺序 XSError 与 L850 的低端口有效 XSError 在生成 RTL 中均未保留；L834-L852 ready 与 valid 连接；L854-L860 freeCount/full/empty 与 deqPtrMove。顶层 RTL 只导出 empty 的间接后果（经 DeqModule 使用），未导出 full/freeCount。
- `DeqModule` L869-L1498：L906-L921 UncacheState/CboState 枚举与生成 RTL 的 3 位状态编码顺序一致（0 idle、1 sendReq/writeZero、2 waitReqAck/flushSb、3 waitResp/sendReq、4 writeback/waitResp、5 writeback）；L940-L944 forceWrite 阈值来自 Constantin（生成 RTL 常量 0x3B/0x36）；L953-L967 旋转与掩码；L991-L1030 CBO FSM 与 L1051-L1079 Uncache FSM；L1104-L1118 原设计在 `uncacheState===waitResp` 分支捕获 Uncache resp 的 corrupt/denied，而生成 RTL 因顶层无相应 resp 错误端口仅保留 DCache 分支并加入 `~_GEN_6` 清零（对应 S-UNCACHE-ERR-PORT-1 与 S-EXC-CONCURRENT-1）；L1120-L1152 writeBack/exceptionInfo；L1182-L1218 拆分与 UQ 地址；L1234-L1310 toSbufferValid/unalignStall/cboStall 与 wline；L1308-L1309 的 `vecInactive && (addrValid || dataValid)` XSError 未出现在生成 RTL（对应 S-VECINACTIVE-ENTRY-1）；L1340-L1385 credit 账本与 L1381-L1382 上下溢 XSError（生成 RTL 仅保留 7 位模运算）；L1388-L1411 pipelineConnectFireNum 与 rdataMoveCnt；L1414-L1416 mmioBusy 与 physicalStoreQueueFull。
- 源码与生成 RTL 的差异集中在 XSError/断言被裁剪、顶层端口裁剪（Uncache resp 错误位、rdataPtrExt lane1、Sbuffer prefetch/vecValid、dataQueue full/freeCount）与位宽化简；这些差异本身不证明缺陷，需独立接口合同区分有意裁剪、合法域约束或未接入。

## 静态候选

```yaml
kind: static_review
dut: DeqModule
sources:
  - path: DeqModule/DeqModule.sv
    review: "逐项审阅 L46-L168 端口与位宽、L180-L290 旋转掩码、L291-L380 双 lane 门控与 deq credit、L381-L456 CBO/Uncache FSM 与复位、L488-L655 EnterSbufferQueue 实例连接、L656-L723 请求/写回/异常/指针输出。控制、状态、位宽与时序疑点见候选 S-WB-HOLD-1、S-CBO-ZERO-X16-1、S-VECINACTIVE-ENTRY-1、S-CBO-WRITEZERO-STALL-1、S-UNCACHE-ID-TRUNC-1、S-UNCACHE-ERR-PORT-1、S-DEBUGINFO-MMIO-1、S-LANE1-MASK-1、S-UQ-LANE1-ADDR-1、S-SBUF-VALID-READY-1、S-EXC-CONCURRENT-1、S-RESET-ENTRIES-1。"
  - path: DeqModule/EnterSbufferQueue.sv
    review: "逐项审阅 L46-L81 端口、L87-L163 2 槽 entries 与无复位写块、L164-L201 enq/deq 指针与 allocated/复位、L202-L264 初始化、L265-L296 输出与 deqPtrMove/empty。核对同拍 enq/deq 复用、enq 优先、双端口 ready 与指针推进；不对称 ready 跳过槽位与条目丢失/死锁疑点见 S-SBQ-READY-1。"
  - path: DeqModule/NewStoreQueue.scala
    review: "逐项审阅 EnterSbufferQueue L749-L867 与 DeqModule L869-L1498 的源实现，对照生成 RTL 检查控制、状态、位宽、时序与裁剪差异；重点核对 L773 entries 不复位、L831/L850 XSError 未保留、L1082-L1098 Uncache id 与请求、L1104-L1118 Uncache 错误捕获、L1182-L1218 拆分/UQ、L1308-L1309 vecInactive XSError、L1340-L1382 credit 账本与上下溢断言、L1388-L1411 移动计数。相关疑点分别归入 DeqModule.sv 与 EnterSbufferQueue.sv 候选。"
candidates:
  - id: S-WB-HOLD-1
    source: DeqModule/DeqModule.sv
    line: 415
    hypothesis: "cboState=5 写回状态且 writeBack_ready=0 时，_GEN_8=1 且无 io_toDCache_resp_ready_0，下一 posedge 将 hasHardwareError/hasAccessFault 清 0（L415-L424）；state4 捕获的 exceptionVec_19/7 只在 state5 第一拍可见、第二拍起丢失，且 writeBack/exceptionInfo 的 robIdx/debugInfo/vaddr/isHyper 为输入直通无保持寄存器（L680-L699）。"
    trigger: "合法 CBO 非 zero 项在 cboState=4 收到 io_toDCache_resp_valid=1 且 corrupt=1 或 denied=1 后进入 state5，保持 io_writeBack_ready=0 至少一拍，连续采样 exceptionVec_19/7 与其余 payload 位。"
    next_experiment: "取得独立 writeBack/exceptionInfo 背压保持与异常清除合同（R-WB-HOLD open，OBS-15）后，按合同定义 expected 并复验 state5 ready=0 第二拍异常位；当前动态仅记录候选 RTL 行为，不升级为 rtl。"
    status: unconfirmed
    evidence: "动态定向 results/20261226T014432Z-1f201a0e tests/test_static_candidate_validation.py::test_static_wb_hold_cbo_exception_clears_on_second_wait_cycle PASS：合法 CBO 非 zero 背压下 state5 第一拍 exc_19/7=1/1，第二拍 ready 仍 0 时 exc_19/7=0/0 且 valid=1、robIdx/vaddr/isHyper 稳定，fire 拍 rdataPtrMoveCnt=1；既有全量 results/20261226T013457Z-ba828815 tests/test_scenario_templates.py::test_template_exc_capture_map 覆盖第一拍捕获与 reset 清除。已动态复现静态假设，但缺独立保持合同，payload 输入变化保持责任亦未确认。"
  - id: S-SBQ-READY-1
    source: DeqModule/EnterSbufferQueue.sv
    line: 167
    hypothesis: "仅 req_1 fire 而 req_0 未 fire 时，doDeqNum=1 使 deqPtrVec_0 与 deqPtrVec_1 同时加 1（L167-L169），deqPtrVec_0 跳过未 fire 槽位；被跳过槽的 allocated 保持 1 但不再被任何端口指向，条目丢失且队列无法回到 empty。"
    trigger: "2 槽队列存入 1 或 2 项后，驱动 io_writeToSbuffer_req_0_ready=0、io_writeToSbuffer_req_1_ready=1 至少一拍，再释放 ready 观察 req_0/req_1 交付与 io_empty/credit/移动计数。"
    next_experiment: "条目丢失/队列永不为空的原假设已由动态反证与指针不变量排除；不对称 ready 是否合法、per-port valid 保持与低端口无效 XSError 约束仍由 deferred 场景 S-BP-ASYMMETRIC-READY 与 Sbuffer 接口负责人合同确认，不在本候选下重复声明缺陷。"
    status: ruled-out
    evidence: "反证：deqPtrVec_0/1 复位为 0/1 且每拍按同一 doDeqNum 推进，始终相差 1 模 4（覆盖两槽），被跳过的槽会由另一 deqPtr 指向而非失联。真实运行全量 results/20261226T013457Z-ba828815 tests/test_functional_point_refinement.py::test_refine_asymmetric_ready_port1_fire_and_migration PASS：2 项入队后 ready_0=0/ready_1=1，port1 先交付 s2，剩余 s1 迁移到 port1 后交付，h1/h2 均 completed、req_0/req_1 valid 撤销且 outstanding=0；tests/test_scenario_templates.py::test_template_split_capacity_atomic Phase B 覆盖 1 项时 ready_0=0/ready_1=1 无 req_1 valid 无 fire、项保留。"
  - id: S-CBO-ZERO-X16-1
    source: DeqModule/DeqModule.sv
    line: 319
    hypothesis: "headIsCboZero=isCbo_0 & &cboType_0 不含 ~cross16Byte（L319-L320），而 wline L495-L497 与 deqPtrMove L501-L502 含 ~cross16Byte，pipelineConnectFireNum L372-L377 又按 headIsCboZero 强制为 0；当 cross16Byte=1 且 isCbo=1、cboType=2b11 时入队两段写 wline=0 且不计 rdata 移动/credit，zero 写语义可能丢失。"
    trigger: "rdata lane0 满足 memoryType[1:0]=00、committed=1、vecInactive=0、isCbo=1、cboType=2b11、cross16Byte=1，且 cboState=1 与 dataQueue_empty=1。"
    next_experiment: "先取得 CBO.zero 2 位编码与 cross16Byte+CBO.zero 组合合法域及独立 CBO/cross 合同（S-WLINE-CROSS16-CBOZERO deferred，OBS-01/OBS-11）；若合法，再构造 cross16Byte_0=1、isCbo_0=1、cboType_0=2b11、cacheable committed 且两入口 ready 的定向实验，比较两段 wline、rdataPtrMoveCnt 与 lane1 deqPtrMove 对 credit 的间接影响。"
    status: unconfirmed
    evidence: "仅静态推导（L318-L320、L372-L377、L495-L502）与 Scala L1183/L1295/L1301；既有全量 results/20261226T013457Z-ba828815 tests/test_basic_api.py::test_cbo_zero_flow_wline 与 tests/test_scenario_templates.py::test_template_split_same_page 分别覆盖 cross16=0 的 CBO.zero 与 cross16=1 的普通拆分，但 cross16+CBO.zero 组合合法性未确认（verification spec S-WLINE-CROSS16-CBOZERO deferred），未作为合法激励运行。"
  - id: S-VECINACTIVE-ENTRY-1
    source: DeqModule/DeqModule.sv
    line: 427
    hypothesis: "Uncache 入口 L426-L431 与 CBO 入口 L399-L401 均未检查 vecInactive，而 rdataPtrVectorInactiveValid_0 L378-L380 及 rdataMoveCnt L708-L718 在 dataQueue_empty 时同拍计入 vecInactive 移动；若 vecInactive=1 同时 dataValid/addrValid/committed=1（Scala L1308-L1309 原 XSError 要求互斥但生成 RTL 未保留），会同时触发 Uncache/CBO FSM 与 rdata 移动，上游下一拍换头后 FSM 可能继续使用新头。"
    trigger: "rdata lane0 vecInactive=1、dataValid=addrValid=1、committed=1、hasException=0，且 memoryType 非 cacheable 或 isCbo=1，dataQueue_empty=1。"
    next_experiment: "取得 vecInactive 与 dataValid/addrValid/Uncache/CBO 互斥合法域独立合同（S-VECINACTIVE-OVERLAP deferred，R-DOMAIN open）；若重叠合法，再补 CBO 入口 vecInactive=1 的定向比较（当前仅 Uncache 入口有候选诊断运行），并核对同拍 rdata 移动与下一拍换头后的 FSM 行为。"
    status: unconfirmed
    evidence: "既有全量 results/20261226T013457Z-ba828815 tests/test_scenario_templates.py::test_template_uncache_entry_gate PASS：vecInactive_0=1 时 Uncache 入口未被门控，state1 出现 req_valid=1 且 idResp is2lq=0 拍 rdataPtrMoveCnt=2（A 与 vecInactive C 同拍重叠）；tests/test_scenario_templates.py::test_template_vecinactive_prefix 与 test_template_idle_path_gates 覆盖 cacheable 路径 vecInactive 行为。CBO 入口 vecInactive 重叠未运行，合法域合同缺失，保持 unconfirmed。"
  - id: S-CBO-WRITEZERO-STALL-1
    source: DeqModule/DeqModule.sv
    line: 399
    hypothesis: "cboState=0 入口 L399-L401 只检查 dataValid&addrValid、~hasException、isCbo、committed，不检查 memoryType cacheable、vecInactive 或 committed 后续保持；进入 state1(writeZero) 后仅在 dataQueue_0_ready & toSbufferValid_0 时转 state2，而 toSbufferValid_0 L330-L334 还要求 memoryType[1:0]=00、committed、~vecInactive；条件不满足时状态机无超时退出，可能永久停在 state1。"
    trigger: "isCbo=1、cboType=2b11、dataValid=addrValid=committed=1、hasException=0，但 memoryType[1:0]!=00 或 vecInactive=1（或 committed 在流程中撤销），dataQueue_empty=1。"
    next_experiment: "取得 CBO.zero 的 memoryType/vecInactive/committed 合法域与多周期输入保持责任合同（R-CBO/S-CBO-WAIT-BOUNDARY open）；若合同允许 memoryType[1:0]!=00 或 vecInactive=1 进入 CBO.zero，则运行有界等待定向实验观察 state1 是否无进展；若合同禁止则记录为 out-of-domain 并关闭。"
    status: unconfirmed
    evidence: "仅静态推导（L328-L334、L389-L402、L495-L502）与 Scala L989-L1005/L1258-L1260；既有全量 results/20261226T013457Z-ba828815 tests/test_basic_api.py::test_cbo_zero_flow_wline 与 tests/test_scenario_templates.py::test_template_domain_conformance 仅在 cacheable memoryType=00、vecInactive=0、committed=1 的候选合法前态观察到 state1 正常退出。触发条件 memoryType!=00 或 vecInactive=1 位于设计规格 R-CBO 候选前提之外，合法性未独立确认，未构造非法域运行。"
  - id: S-UNCACHE-ID-TRUNC-1
    source: DeqModule/DeqModule.sv
    line: 670
    hypothesis: "io_toUncacheBuffer_req_bits_id 仅 {1'h0, io_rdataPtrExt_0_value[5:0]}，丢弃 first_flag/second_flag；同一 6 位 value 不同 flag 的两个在途请求会得到相同 7 位 id，下游 idResp 可能无法区分（Scala L1082-L1088 同样只按 uncacheIdxBits 扩展 value）。"
    trigger: "连续发出两个 rdataPtrExt_0 value 相同、first_flag/second_flag 不同的 NC/MMIO 请求（上游指针跨回绕），在第一个未完成时观察两请求 id 与 idResp 匹配。"
    next_experiment: "取得 UncacheBuffer id 宽度与 idResp 匹配合同（OBS-03 open）；确认是否要求完整 8 位 SqPtr。若要求完整身份，需设计/上游调整 id 导出与匹配并在上游集成验证；本 DUT 单未完成请求 FSM 无法产生两个并发在途请求。"
    status: unconfirmed
    evidence: "既有全量 results/20261226T013457Z-ba828815 tests/test_basic_api.py::test_uncache_request_fields_and_backpressure[nc001/mmio010/nc101/mmio111] 以 flags=(1,0)、value=0x2A 比较 id=0x2A（丢弃 flags）。新增定向 results/20261226T014432Z-1f201a0e tests/test_static_candidate_validation.py::test_static_uncache_id_truncates_flags_across_sequential_requests PASS：两次顺序 NC 请求 value 均 0x2A、flags 分别为 (1,0) 与 (0,1)，两次 req id 均为 0x2A 并各自经 idResp 完成；DUT 单 uncache FSM 排除两个并发在途请求，下游 idResp 匹配属 UncacheBuffer 承接且合同缺失。"
  - id: S-UNCACHE-ERR-PORT-1
    source: DeqModule/DeqModule.sv
    line: 95
    hypothesis: "顶层只有 io_toUncacheBuffer_resp_valid（L95-L97），无 resp 数据/denied/corrupt 端口；hasHardwareError/hasAccessFault 仅在 cboState==4 捕获 io_toDCache_resp_bits_corrupt/denied（L415-L424），且 uncacheState==3 时由 ~_GEN_6 无条件清零；Scala L1104-L1118 原在 uncacheState===waitResp 捕获 Uncache resp corrupt/denied，生成 RTL 丢失该路径，Uncache/MMIO 无法报告错误。"
    trigger: "MMIO 请求进入 uncacheState=3 且 UncacheBuffer 返回错误响应；当前 DUT 端口无法驱动 denied/corrupt，只能由上游集成或端口合同核对。"
    next_experiment: "向 UncacheWordIO/接口负责人确认是否应提供 resp denied/corrupt 字段以及生成 RTL 裁剪是否有意；若需要，记录导出/接线需求并在真实上游集成验证。本 DUT 无对应输入端口，动态场景无法覆盖。"
    status: out-of-domain
    evidence: "承接：UncacheBuffer/上层集成与 UncacheWordIO 接口负责人。依据：DeqModule.sv 模块头 L95-L97 只有 io_toUncacheBuffer_resp_valid，无 resp data/denied/corrupt 端口；verification spec OBS-16 将 Uncache denied/corrupt 错误注入标为 na/out-of-domain；既有全量 results/20261226T013457Z-ba828815 tests/test_scenario_templates.py::test_template_exc_capture_map PASS 并记录该 out-of-domain 边界，test_basic_api.py::test_mmio_resp_writeback_payload 只观察到 MMIO 无异常位。独立 UncacheWordIO 合同仍缺，是否属 RTL 裁剪缺陷需接口负责人确认。"
  - id: S-DEBUGINFO-MMIO-1
    source: DeqModule/DeqModule.sv
    line: 686
    hypothesis: "io_writeBack_bits_debugInfo_isMMIO 表达式 memoryType[1] | (~memoryType[0] & memoryType[1]) 化简为 memoryType_0[1]（L686-L688），Scala L1136 为 isMmio(memoryType) || isPbmtIO(memoryType)；若 MemoryType 编码存在 memoryType[1] 与 isMMIO/isPbmtIO 不一致的值，writeBack debugInfo_isMMIO 会错报。"
    trigger: "遍历 memoryType 候选合法编码 000/001/010/101/111（及接口边界 011/110）进入 writeBack 状态，观察 io_writeBack_bits_debugInfo_isMMIO/isNCIO。"
    next_experiment: "合法编码域内未发现 memoryType[1] 与 isMMIO|isPbmtIO 不一致；边界编码 011/110 不在候选合法域且 Scala 生产真值表不产生，若接口负责人后续确认其可合法出现，再按独立 MemoryType 合同补测。"
    status: ruled-out
    evidence: "反证：Scala 生产真值表 NewStoreQueue.scala L1878-L1904 仅产生 000/001/010/101/111；其中 mmioSet=1 仅对应 010/111（memoryType[1]=1），001/101 的 mmioSet=0 且 memoryType[1]=0，000 为 0，故合法域上 memoryType[1] 等价于 isMMIO|isPbmtIO。真实运行既有全量 results/20261226T013457Z-ba828815 的 test_basic_api.py::test_mmio_resp_writeback_payload[mmio010/mmio111]、test_cbo_nonzero_dcache_flow[cbo0]（memoryType=000）、test_functional_point_refinement.py::test_refine_cbo_writeback_ncio_debug_decode（001）及新增定向 results/20261226T014432Z-1f201a0e tests/test_static_candidate_validation.py::test_static_debuginfo_mmio_decode_legal_memory_types PASS：000/001/010/101/111 写回 debug_is_mmio/debug_is_ncio 逐项匹配独立真值表。边界 011/110 属 out-of-domain。"
  - id: S-LANE1-MASK-1
    source: DeqModule/DeqModule.sv
    line: 577
    hypothesis: "lane1 正常路径 mask 仅按 selectOffset_1 旋转 byteMask_1（L574-L637），不与 unalignMask_1 相与，而 lane0 在 L500 与 unalignMask_0 相与；当 lane1 正常项 vaddr_1[3:0]!=0 且旋转后 byteMask 含回卷字节时，mask 可能包含越界字节。"
    trigger: "lane1 memoryType[1:0]=00、committed=1、vecInactive=0、isCbo=0、cross16Byte_0=0、cross16Byte_1=0、vaddr_1[3:0]!=0、byteMask_1 使旋转高位非零，且 lane0 有效以允许 lane1 入队。"
    next_experiment: "取得 lane1 正常路径字节/掩码独立合同（R-LANE1 basis=inferred/open），明确旋转后是否应屏蔽回卷字节；按合同计算 expected 后复验 lane1 mask。"
    status: unconfirmed
    evidence: "既有全量 results/20261226T013457Z-ba828815 tests/test_scenario_templates.py::test_template_lane1_normal_pair PASS：lane1 vaddr_1[3:0]=0..15、byteMask_1=0xFFFF/0x00FF/0xFF00 下 req_1_bits_mask 等于 rotl(byteMask_1, off) 且未与 unalignMask_1 相与（如 off 使高位回卷到低位仍保留），静态假设的行为已在合法双 lane 前态动态复现；缺独立 lane1 字节/掩码合同，无法判定回卷位是否越界缺陷。"
  - id: S-UQ-LANE1-ADDR-1
    source: DeqModule/DeqModule.sv
    line: 505
    hypothesis: "lane1 地址选择 L505-L517 将 UQ 匹配与 io_fromUnalignQueue_valid 放在最外层，即使 cross16Byte_0=0 也会用 fromUnalignQueue_bits_paddr 替换 lane1 自身地址；若 UQ 仅在跨页拆分时有效则可能被越域触发，若合法则正常 lane1 地址被外部替换。"
    trigger: "fromUnalignQueue_valid=1、fromUnalignQueue_bits_sqIdx 与 rdataPtrExt_0 完整 8 位匹配，同时 cross16Byte_0=0 且 lane1 正常项有效。"
    next_experiment: "确认 UQ valid 与 cross16Byte_0 的上游合法关系及 lane1 地址替换是否应作用于非拆分路径（R-LANE1/R-UQREADY open，S-LANE1-UQ-ADDR-REPLACE gap）；取得合同后按期望比较 req_1 addr。"
    status: unconfirmed
    evidence: "既有全量 results/20261226T013457Z-ba828815 tests/test_scenario_templates.py::test_template_lane1_uq_addr_replace PASS：cross16Byte_0=0 与 1 下，完整 8 位 sqIdx 匹配且 uq_valid=1 时 req_1_bits_addr 均被最外层替换为 io_fromUnalignQueue_bits_paddr，flags 不同或 valid=0 时不替换；行为已动态复现，缺 UQ 合法域与最外层优先级合同。"
  - id: S-SBUF-VALID-READY-1
    source: DeqModule/DeqModule.sv
    line: 332
    hypothesis: "toSbufferValid_0 在 cross16Byte_0=1 时组合与 dataQueue_0_ready & dataQueue_1_ready 相与（L330-L334），使 valid 依赖下游 ready；若 Sbuffer 按标准 Decoupled 等待 valid 后才置 ready，会形成组合死锁，且 ready 撤销会使 valid 撤销。"
    trigger: "cross16Byte_0=1、cacheable committed 项，下游 io_writeToSbuffer_req_0/1_ready 先为 0 等待 valid 后再置 1。"
    next_experiment: "Sbuffer 接口组合死锁/输出 valid 随 ready 撤销的原假设已由端口结构与动态证据排除；内部 cross16 入队 gating 依赖 dataQueue 容量/下游 fire 的行为已记录在 S-SPLIT-CAPACITY-ATOMIC，是否需独立 Sbuffer 合同确认属 R-SPLIT/R-BACKPRESSURE 残余。"
    status: ruled-out
    evidence: "反证：顶层 io_writeToSbuffer_req_0/1_valid 由 EnterSbufferQueue 的寄存 allocated/deqPtr 组合选择（EnterSbufferQueue.sv L124-L125,L267,L278），不存在从 io_writeToSbuffer_req_*_ready 到输出 valid 的组合路径，故下游等待 valid 不会形成组合死锁。真实运行全量 results/20261226T013457Z-ba828815 tests/test_scenario_templates.py::test_template_split_capacity_atomic PASS：满队列 ready=0 时 req_0/req_1 valid 仍为 1，one-ready 时 valid 保持 1，split 接受被 gate 到两入口 ready 同时为 1（rdataPtrMoveCnt=0 直至接受）；test_template_idle_path_gates 同样在 cross16 缺一入口时 blocked 且无部分段。内部 toSbufferValid 依赖 ready 的 gating 事实保留，不等于输出 valid 组合依赖 ready。"
  - id: S-EXC-CONCURRENT-1
    source: DeqModule/DeqModule.sv
    line: 416
    hypothesis: "uncacheState==3 时 ~_GEN_6 使 hasHardwareError/hasAccessFault 无条件清 0（L415-L424），若同拍 cboState==4 收到 corrupt/denied 则异常捕获被丢弃而 cboState 仍转 state5；此外 uncacheState==4 与 cboState==5 同拍时 writeBackValid 只输出一笔 writeBack 且两 FSM 同时回 idle（L385、L445-L446）。"
    trigger: "同一拍 uncacheState=3 与 cboState=4 且 io_toDCache_resp_valid=1（或 uncacheState=4 与 cboState=5 同时 io_writeBack_ready=1）。"
    next_experiment: "确认 uncacheState3 与 cboState4、uncacheState4 与 cboState5 并发是否属于合法域及清除优先级/单写回共享 payload 合同（R-WB-HOLD/R-EXC open，S-WB-HOLD-MMIO-CBO-CONFLICT deferred）；取得合同后定义 expected 并复验。"
    status: unconfirmed
    evidence: "既有全量 results/20261226T013457Z-ba828815 tests/test_scenario_templates.py::test_template_exc_state3_clear PASS：uncacheState=3 与 cboState=4 同拍 resp_valid=1 corrupt=denied=1 时下一拍 state5 exc_19/7=0/0，而 uncacheState!=3 控制组为 1/1。新增定向 results/20261226T014432Z-1f201a0e tests/test_static_candidate_validation.py::test_static_exc_concurrent_mmio_and_cbo_writeback_collision PASS：构造 uncacheState=4 与 cboState=5 同拍 writeback_ready=1，仅输出一笔 writeBack/exceptionInfo（valid=1，rdataPtrMoveCnt=1），下一拍 mmioBusy=0 且 writeBack valid=0，两 FSM 同时回 idle，共享 payload 取当前 rdata lane0/headRobIdx。候选并发行为已动态复现，但并发合法域与优先级/写回归属合同缺失，保持 unconfirmed。"
  - id: S-RESET-ENTRIES-1
    source: DeqModule/EnterSbufferQueue.sv
    line: 130
    hypothesis: "EnterSbufferQueue entries 写块 L130-L163 无复位分支，复位只清 allocated 与指针（L170-L201）；复位期间若输入 valid/ready 使 canEnq 有效，entries 仍可在时钟沿被写入，而复位后由 allocated=0 屏蔽；在途事务取消终态与复位期间组合计数输出（DeqModule L708-L723）未清零的行为是否满足合同未证明。"
    trigger: "Sbuffer 队列非空、Uncache/CBO 等待响应或写回态时施加 reset=1，并在 reset 期间保持或改变合法输入，释放后发送新事务。"
    next_experiment: "取得复位取消终态、reset 生效沿、旧 credit 清零与 entries 数据不复位可接受性的独立合同（R-RESET open，S-RESET-INFLIGHT deferred）；合同确认后在队列非空/等待响应/写回前态施加异步 reset 并补定向比较。"
    status: unconfirmed
    evidence: "仅静态推导（EnterSbufferQueue L130-L201、DeqModule L403-L456、L708-L723）与 Scala L773/L774-L776；既有全量 results/20261226T013457Z-ba828815 tests/test_basic_api.py::test_reset_idle_converges_and_accepts_store PASS 覆盖空闲态 reset 清零输出与释放后新事务；tests/test_scenario_templates.py::test_template_exc_capture_map PASS 覆盖 cboState=5 写回背压时 reset 清 writeBack/exception 输出。队列非空/在途取消的 reset 前态与 entries 不复位未运行，缺独立复位合同。"
```

## 动态复核结果与后续实验

- 本轮复核状态：`ruled-out` 3 项（S-SBQ-READY-1、S-SBUF-VALID-READY-1、S-DEBUGINFO-MMIO-1，均给出实际反证与适用范围）；`out-of-domain` 1 项（S-UNCACHE-ERR-PORT-1，承接 UncacheBuffer/上层集成，依据顶层无 resp 错误端口与 OBS-16）；`unconfirmed` 9 项（S-WB-HOLD-1、S-CBO-ZERO-X16-1、S-VECINACTIVE-ENTRY-1、S-CBO-WRITEZERO-STALL-1、S-UNCACHE-ID-TRUNC-1、S-LANE1-MASK-1、S-UQ-LANE1-ADDR-1、S-EXC-CONCURRENT-1、S-RESET-ENTRIES-1）；无 `rtl`（缺少已确认 requirement）。
- 新增定向实验：`results/20261226T014432Z-1f201a0e` 中 `tests/test_static_candidate_validation.py::test_static_wb_hold_cbo_exception_clears_on_second_wait_cycle`、`::test_static_exc_concurrent_mmio_and_cbo_writeback_collision`、`::test_static_debuginfo_mmio_decode_legal_memory_types`、`::test_static_uncache_id_truncates_flags_across_sequential_requests` 4 节点 PASS，分别补充 S-WB-HOLD-1、S-EXC-CONCURRENT-1、S-DEBUGINFO-MMIO-1、S-UNCACHE-ID-TRUNC-1 的真实运行证据；其余复用既有全量 `results/20261226T013457Z-ba828815` 的定向节点。
- 仍需负责人提供的独立合同：writeBack/exceptionInfo 背压保持与异常清除、Sbuffer 双端口 ready 合法模式与 per-port valid、CBO.zero 编码与 cross16Byte 组合、vecInactive 与 dataValid/addrValid/Uncache/CBO 互斥域、UncacheWordIO id 与错误字段、MemoryType 边界编码 011/110、lane1 mask 与 UQ 合法域、复位取消终态与 entries 不复位、并发 FSM 合法域与写回归属。
- 在取得独立合同前，未确认候选不得升级为 `rtl`；`ruled-out` 仅针对各自原假设与已声明适用范围，不泛化为没有其他缺陷。若后续确认 `rtl`，须按 guide_doc/ut_waveform.md 为对应真实失败节点补充 requirement、run、nodeids 与 waveform_evidence。
