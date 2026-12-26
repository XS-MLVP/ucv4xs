
# ForwardModule 静态候选审查

## 逐源与待确认事项

本阶段按 `guide_doc/ut_static_review.md` 对 `UTProject(action="inspect")` 盘点出的两份 RTL 源逐文件审阅，对照 `ut_project/docs/spec/design/ForwardModule.md` 的边界、层级、相位与合法输入域，并参考 `ext/toffee-ut/observation-precision` 做规格/源码读写者/实际端口三向核对。资料模式仍为 `derive`，无设计负责人批准的独立输入文档，所有行为依据保持 inferred/open。阶段 16 已用当前有效签名全量 `results/20261226T011253Z-e06a140e`（full_selection=true，41 节点：37 PASS / 3 UNCERTAIN / 1 FAIL）和真实波形复核候选：`S-PADDR-NEXT16-CARRY` 有当前 FAIL 节点与端口波形观测，但 requirement 仍为 inferred，按分类规则保持 `unconfirmed`；其余候选复用同轮既有节点核对后未发现可区分样本，保持 `unconfirmed` 并写清缺失证据与下一实验。本阶段未改 RTL、测试断言或历史原件。

### ForwardModule/ForwardModule.sv

- 路径与身份：`ForwardModule/ForwardModule.sv`（sha256 `4dc7ad7b14a9e924ac925cb478c7723cf0ea62a13712fe5d24e66fb1584c9583`，11211 行，CIRCT firtool-1.162.0-param 生成）。`inspect` 与 `ut_project/results/input_inventory.json` 的 `rtl_paths` 均登记该路径。
- 端口与边界：端口声明位于 `ForwardModule/ForwardModule.sv#46-872`，仅 `clock` 为输入时钟，无 `reset`、`ready`、`s1Resp`、perf 端口；全文检索 `reset|ready` 无匹配。SqPtr 端口均为 `first_flag`、`second_flag`、`value[5:0]` 完整 8 位，`paddrHigh` 36 位、`vaddr` 50 位、`paddr` 48 位，与设计规格 1.1 节一致。
- 时序与状态：唯一时序块为 `always @(posedge clock)`（`#8803-10838`）。S0 在 `#8804-8826` 捕获 load 范围、SQ 身份、年龄掩码与 `s1UpperFlag`；`s1Valid_REG <= s0Req_valid`（`#8827`），`s1Valid = s1Valid_REG & ~s1Kill`（`#2613`），S1→S2 快照在 `if (s1Valid)` 内更新（`#8828-9478`），`s2Valid <= s1Valid`（`#9479`，另两 lane 对应位置一致）。静态推演相位为 S0 有效拍后第 2 个上升沿出现 `s2Resp.valid`，与 FWD-PIPE-ORDER/FWD-KILL 一致；kill 不进入 S2 快照，也不回退取消已进入 S2 的响应。无 reset 初值仅在 `ENABLE_INITIAL_REG_` 与 `RANDOMIZE_REG_INIT` 条件下生成（`#10839-11011`），不作为规格，FWD-INIT-OPEN 仍保持 open。
- 年龄域与选择：`s0LoadOutOfRange` 位于 `#2497-2500`，`s0DeqMask/s0PhysicalQueueUpperMask` 位于 `#2541-2543`，`s0ForwardMask` 位于 `#2815-2818`（`(1<<value)-1`，严格早于 load 槽）；`s1AgeMaskLow/High` 捕获于 `#8824-8825`，与 `NewStoreQueue.scala#388-424` 一致。虚拟匹配在 `#2819-2951`（同 16B、next 16B、页 tag、CBO 同 cacheline），`s1OverlapMask` 在 `#4036` 起，`s1CanForwardLow` 在 `#4101`，`findYoungest` 生成的 `s1SelectLowOH` 在 `#4254` 起，低/高年龄段优先级与 `NewStoreQueue.scala#510-527` 一致。低年龄段优先于高年龄段，对应环形回绕后较年轻代。
- 位宽与输出：`s2LoadMaskEnd` 由 `_s2LoadMaskEnd_T_3` 截断减一得到（`#2509-2510`、`#9333`），对 size 0..7 的 ByteOffset 映射（`#8807-8813`，4~7 按 16B）与独立宽度推演一致；`s2FinalData` 在 `#1405-1452`、`s2FinalMask` 在 `#1453-1502`，`s2SafeForward` 在 `#1397-1404`，`s2PaddrNoMatch/matchInvalid` 在 `#11052-11053`，`forwardInvalid` 在 `#11049-11051`，`addrInvalid` 在 `#11054-11067`，`dataInvalid` 在 `#11074-11079`。`s2WaitStrictSqIdx` 的减一在 SV 中编译为 `8'({first,second,value} + 8'h7F)` 且只反相 `first_flag`（`#2507-2508`、`#9348-9351`）；按 `((x+0x7F) xor 0x80)=x-1 mod 256` 核对为正确的带 flag 减一，不构成候选。`s1Next16BMatchVec` 用 9 位 `{1'b0, vaddr[11:4]}` 加一（`#2819-2820`）避免跨页长进位；但 S2 物理 CAM 的 next-16B 匹配用 44 位 `{paddrHigh, vaddr[11:4]}` 加一（`#1377`），二者不对称，见候选 S-PADDR-NEXT16-CARRY。
- 观察点三向核对：本 top 导出的 3 lane `s2Resp` 字段完整包含 `valid/forwardMask/forwardData/forwardInvalid/matchInvalid/addrInvalid/dataInvalid` 及完整 SqPtr；`s1Resp` 在源码中赋 `false/DontCare` 且未导出，`perfMdp*` 仅内部计算且未导出，`allValidVec` 声明未读；这些不构成观察义务（与设计规格 7.1 节一致）。内部 `s1SelectOH/ageMask*/overlap*/vaddrForward` 仅作源码线索，不作为 oracle。
- 历史线索静态复核：FWD-RANGE-001 的历史场景（store 从 `0xabc00c` 写 8B，word 对齐 16B load 两段）在静态路径中 `rotateByteRight(0x00FF,4)` 会得到 `0xF00F`，但 `s2ForwardMask` 的 boundary 掩码（`#1501-1502`，Scala `#651-657`）对第一段保留 `0xF000`、对 next 16B 段保留 `0x000F`，历史症状未在静态路径复现；FWD-SQID-001 的历史场景（deq60、upper124、load128/129、slot48）在静态路径中低年龄段取 `s1UpperFlag`（01）、高年龄段取 `deqPtr.operation_flag`（00），不再借用 load 的 operation_flag（10），与物理窗口代际一致。两者只作检查线索，仍需后续原生运行与独立模型确认，不作为当前 PASS 依据。
- 其余静态检查未形成候选：S1 kill 与后继新 UID 的 S2 寄存器门控、`findYoungest` 高位优先选择、`s1OverlapMask` 的 6 位范围宽度、`s2LoadMaskEnd` 在 size=15 时的 16 位回绕、`s2FullOverlap` 在普通同段坐标下的比较、MDP 的 `isBefore/isNotBefore` 7 位 operation_value + first_flag 比较、UQ 的 `paddr[47:4]` 与完整 SqPtr 比较均与设计规格及 Scala 源码一致。

### ForwardModule/NewStoreQueue.scala

- 路径与身份：`ForwardModule/NewStoreQueue.scala`（sha256 `4a073d45faa202ca8a608c85de8555b679c6308535c093899322ecdb1cbbdf4d`）。`inspect` 与 `ut_project/results/input_inventory.json` 均登记该路径。
- 结构核对：`SqPtr` 定义与 `isRotateBy` 在 `#34-64`，`rotateByteRight` 在 `#234-241`，`ForwardModule` 类与 IO 在 `#256-267`，`findYoungest` 在 `#283-313`，S0 年龄/范围/捕获在 `#331-424`，S1 虚拟匹配/重叠/选择/等待/快照在 `#425-591`，S2 数据/物理 CAM/MDP/响应输出在 `#595-692`，`s1Resp` 禁用赋值在 `#668-671`，perf 内部字段在 `#688-701`，实例连接在 `#1640-1664`，`physicalQueueUpper` 在 `#1649`。顶层无 reset/ready 端口与设计规格一致。
- 控制与位宽：`s0DifferentFlag` 比较 2 位 `operation_flag`（`#390`），`s0LoadOutOfRange = sqIdx > physicalQueueUpper`（`#392`），`s0AgeMaskLow/High` 在 `#408-409`；`s1VaddrMatchVec` 在 `#475-481`，`s1OverlapMask` 在 `#492-506`，`s1CanForwardLow/High` 与最年轻选择在 `#511-527`；`s1DataInvalidSqIdx` 的 value 用 `OHToUInt(s1SelectOH)`、operation_flag 在 `#552-558` 用 `Mux(s1SelectLowOH.orR, s1UpperFlag, io.ctrlInfo.deqPtr.operation_flag)`；`s2PaddrMatchVec` 在 `#618-626`，`s2FullOverlap/s2SafeForward` 在 `#659-662`，`s2FinalData/s2FinalMask` 在 `#635-666`，输出赋值在 `#676-686`。上述控制、状态、位宽与生成 SV 逐项一致。
- 身份来源与边界：`s1UpperFlag` 在 `#421` 于 S0 捕获 `physicalQueueUpper.operation_flag`；`physicalQueueUpper = RegNext(deqPtrExtNext.head + StoreQueuePhysicalSize.U)`（`#1649`），而 `deqPtrExtNext.head = deqPtrExt.head + sqDeqCnt`（`#1385`）且 `deqPtrExt := deqPtrExtNext`（`#1992`），静态上父级接线使 upper 与当前 deqPtr 相差 64 项。若测试按公开端口合同驱动带滞后/偏移的 upper，或 deqPtr 在 S0→S1 跨代推进，`dataInvalid` 身份 flags 存在候选 S-DATAINVALID-HIGH-FLAG-LIVE-DEQ 与 S-DATAINVALID-LOW-FLAG-UPPER；需后续动态与独立身份模型确认，不能仅凭父级接线排除端口合同下的合法输入。
- 历史线索与未证明：历史文档中 FWD-RANGE-001/FWD-SQID-001/FWD-ALIAS-001 的数字与旧 RTL 指纹不作为当前 oracle；`MemCommon.scala` 缺失使 `MemorySize` 4~7 与 `CboType` zero 编码保持 open（FWD-ENCODING-OPEN），CBO 候选按 inferred 语义记录。本阶段已做阶段 16 动态复核，仅 `S-PADDR-NEXT16-CARRY` 有当前全量波形证据；没有候选取得 confirmed requirement，不声称任何候选为 rtl 或任何硬件验收通过。

```yaml
kind: static_review
dut: ForwardModule
sources:
  - path: ForwardModule/ForwardModule.sv
    review: "已逐项审阅端口/无 reset/ready、S0-S1-S2 两级 valid 与 kill、年龄掩码/选择、字节范围与旋转、PA CAM/MDP 输出及初始化块；候选见 candidates，历史 FWD-RANGE-001/FWD-SQID-001 仅作线索静态复核。"
  - path: ForwardModule/NewStoreQueue.scala
    review: "已逐项审阅 SqPtr/ForwardModule 类 256-722 的 S0/S1/S2 状态、位宽、选择、身份与实例连接 1640-1664，并与生成 SV 的相位和字段交叉核对；未把历史缺陷描述当作当前结论。"
candidates:
  - id: S-PADDR-NEXT16-CARRY
    source: ForwardModule/ForwardModule.sv
    line: 1377
    hypothesis: "S2 物理 CAM 的 next-16B 匹配对 44 位 paddr[47:4] 直接加 1，页内 16B 偏移 0xFF 的 cross16Byte store 会把进位带入页 tag，可能错误命中下一页偏移 0 的 load 并置 matchInvalid；虚拟路径使用 9 位页内偏移加 1 已阻止该长进位。"
    status: unconfirmed
    evidence: "静态对比 SV 1377（另见 996、2819-2820）的 44'(_GEN_0 + 44'h1) == s2LoadPaddr 与 9'(_GEN_70 + 9'h1) == {1'b0,s1LoadVaddr[7:0]}。阶段 16 用当前有效签名全量 results/20261226T011253Z-e06a140e 的精确节点 tests/test_scenario_templates.py::test_s_cross_16b_page_boundary_no_carry 复核：同轮 cases.json 原始判定 FAIL/call（BUG-001-CASE-001 已发布报告），WaveInfo 取到波形 results/20261226T011253Z-e06a140e/waveforms/main/dut-14.fst，窗口 [10,19)，signal_groups 见正文阶段 16 记录；t=13 时钟=1 时 s0Req_valid=1、vaddr=0x2000、size=2(4B)、sqIdx_value=1，store slot0 vaddr=0x1FF1、paddrHigh=0x12、size=4(16B)、byteMask=0xFFFF、cross16Byte=1、addrValid=1、dataValid=1，deqPtr=(0,0,0)、physicalQueueUpper=(0,1,0)；t=15 s1Req_paddr=0x13000、s1Kill=0；t=17 时钟=1 时 s2Resp_valid=1、matchInvalid=1、forwardInvalid=0、forwardMask_0..3=0、forwardData_0=0。独立页内偏移/页 tag 模型预期 t=17 matchInvalid=0，端口实测与推断要求存在 1 对 0 的差异；相邻对照 tests/test_scenario_templates.py::test_s_cross_16b 同轮 PASS。缺失证据与下一实验：FWD-CROSS-16B 仍为 inferred（无启动时独立确认输入，UTProject(action=inspect) documents={}），按分类规则不能改 status=rtl；需用户/设计负责人确认 4KB 页 tag 与 next-16B 不跨页语义后，再决定是否按 confirmed 要求升级 rtl 并推动修复，届时复跑原节点与同页相邻对照。"
  - id: S-DATAINVALID-HIGH-FLAG-LIVE-DEQ
    source: ForwardModule/ForwardModule.sv
    line: 4742
    hypothesis: "dataInvalid.bits 高年龄段标志使用 S1 当拍 live deqPtr.operation_flag；若 deqPtr 在 S0 到 S1 间跨 64 项代际边界推进（如 value 63→0），S0 捕获的高年龄段槽仍属旧代，输出 flags 将比该 store 实际 SqPtr 身份多一代。"
    status: unconfirmed
    evidence: "静态核对 SV 4742 在 s1UpperFlag 与 _s0DifferentFlag_T_4 间选择，后者在 2608-2609 直接取 io_ctrlInfo_deqPtr flags，与 Scala 555-558 一致。合法可达性：公开 ctrlInfo 可按拍更新，deqPtr 可在 S0→S1 跨 value 63→0；当前全量相关节点均未覆盖该组合：tests/test_basic_api.py::test_basic_api_minimal_selected_data_invalid PASS（S-WAIT-IDENTITY-DATA，deq/upper flags 相同且 S0/S1 deq 不变）、tests/test_scenario_templates.py::test_s_age_out_of_range PASS（selected-identity 为高年龄段，deq 在 S0/S1 不变）、tests/test_scenario_templates.py::test_s_live_s2 PASS（live-upper-only/live-deqPtr-precise 只改变 addrInvalid，不比较 dataInvalid bits）。缺失证据：一处独立要求需确认高年龄段 dataInvalid 应携带 S0 代际还是 S1 deqPtr 代际（当前 FWD-WAIT-IDENTITY 为 inferred，transactions.py 高年龄段 flags 取 s1_ctrl.deq_ptr，与输出可能同源），以及无确认的 store 完整 SqPtr 身份模型。下一实验：先确认代际身份合同；再用最小合法用例 deq S0=(F,63)、load flag 不同、高年龄段选中槽 dataValid=0、deq S1=(F+1,0)，逐位比较 dataInvalid.bits 与独立 store 身份，并配 steady-deq 对照。"
  - id: S-DATAINVALID-LOW-FLAG-UPPER
    source: ForwardModule/ForwardModule.sv
    line: 8823
    hypothesis: "dataInvalid.bits 低年龄段标志取 S0 捕获的 physicalQueueUpper.operation_flag；若公开 upper 端口相对 deqPtr 存在代际滞后或偏移，低年龄段 store 的实际代际与 upper flag 不一致时身份 flags 错误。"
    status: unconfirmed
    evidence: "静态核对 SV 8823 在 S0 捕获 _s1UpperFlag_T_2（2610-2612），4742 低段选择 s1UpperFlag，Scala 421/555-558 相同；父级 NewStoreQueue.scala 1649/1385/1992 显示 upper 为 RegNext(deqPtrExtNext.head + 64)，公开端口可合法出现一拍滞后（设计规格 1.1 节）。当前全量相关节点：tests/test_scenario_templates.py::test_s_age_wrap PASS（first-flag-wrap-identity 的低段 flags 与 slot_identity 结果恰好都为 (0,0,3)，不可区分）、tests/test_basic_api.py::test_basic_api_minimal_selected_data_invalid PASS（deq/upper flags 相同）、tests/test_scenario_templates.py::test_s_live_s2 PASS（live-upper-only 只检查 addrInvalid）。缺失证据：公开 upper 与 deqPtr 的合法端口关系没有独立确认来源，且低年龄段选中 dataValid=0 槽的身份合同（FWD-WAIT-IDENTITY）仍为 inferred；没有覆盖 upper 滞后/非 64 偏移下低段 dataInvalid 的现有节点。下一实验：确认 upper 端口关系后，用最小合法用例让 S0/S1 upper 相对 deq 存在已确认偏移并选中低段 dataValid=0 槽，比较 dataInvalid.bits 与独立 store SqPtr 身份；配 upper=deq+64 对照。"
  - id: S-FULLOVERLAP-NEXT16-COORD
    source: ForwardModule/ForwardModule.sv
    line: 1398
    hypothesis: "s2FullOverlap 直接比较 store 自身 16B 坐标的 byteStart/byteEnd 与 load 自身 16B 坐标的 s2LoadStart/s2LoadEnd，未在 s2LoadInNext16B=1 时给 load 范围加 16；多候选下最年轻 cross-16B store 实际完整覆盖 next 段 load 时可能被判未完整覆盖并误置 forwardInvalid。"
    status: unconfirmed
    evidence: "静态核对 SV 1397-1404（s2SafeForward）与 Scala 659-662 未对 next16B 的 load 范围加 16，而 s1OverlapMask（SV 4036 起、Scala 492-506）与本地独立模型 transactions.py 931-941 在 next16B 时加 16；两者存在可证伪差异。当前全量节点核对：tests/test_scenario_templates.py::test_s_cross_16b PASS 仅单候选（s2MultiMatch=0 时 s2SafeForward 直接为 1，不能区分）；tests/test_scenario_templates.py::test_s_select_multi PASS 的 A/B/C 组均为普通同段非 next16B；二者未组合多候选 × next-16B。缺失证据：没有独立确认的 S-SELECT-MULTI/FWD-SELECT-MULTI 需求（inferred）和可区分真实运行结果；当前测试无 multi-match 与 next16B 完整覆盖同时成立的节点。下一实验：确认多候选完整覆盖语义后，构造两个较老候选（同龄或更老同段候选 + 最年轻页内偏移 k、byteStart 使范围覆盖 load 偏移 k+1 的 next 段），负载位于 k+1 且范围被 store 完整覆盖；独立范围+16 模型期待 forwardInvalid=0，静态 RTL 推演为 1；只新增最小合法有界用例并定向运行。"
  - id: S-CBO-SAMELINE-OVERLAP
    source: ForwardModule/ForwardModule.sv
    line: 4101
    hypothesis: "CBO 同 cacheline 匹配仍与 16B 相对字节范围 overlap 相与；若合法 CBO.zero store 的 size/byteStart 使低 4 位数值范围不与同 cacheline 另一 16B 偏移 load 的范围重叠，候选会被拒绝，与同 cacheline 规则冲突。"
    status: unconfirmed
    evidence: "静态核对 SV 2947-2951 计算 CBO sameLine 匹配，4036/4101 再与 overlap/age 相与，Scala 475-481/492-513 相同。当前全量 tests/test_scenario_templates.py::test_s_cbo_zero 与 test_s_cbo_other 均为 UNCERTAIN（权限依据 FWD-ENCODING-OPEN，CboType zero 编码与 CBO producer 合同缺失）；test_s_cbo_zero 的 store byteMask=0xFFFF、vaddr 偏移 0 与 load 范围 [0,3] 的 16B 相对范围实际重叠，无法区分无重叠同 cacheline 假设。合法可达性未建立：缺失 MemCommon.scala 中 CboType 编码及 CBO store size/byteStart 生产者合同，不能把自定义无重叠 range 当作合法激励。缺失证据与下一实验：请用户/设计负责人提供 MemCommon.scala 或确认 CBO store 编码与 size/byteStart/data 合同；确认后才用 CBO.zero store 同 cacheline 不同 16B 偏移且 16B 相对范围不重叠的最小合法样本对照零转发与重放，当前保持 unconfirmed，不靠猜测改 out-of-domain/ruled-out。"
  - id: S-LOAD-CROSS16-TRUNC
    source: ForwardModule/ForwardModule.sv
    line: 1502
    hypothesis: "若合法 load 的字节范围跨越 16B（loadStart+ByteOffset>15），s2FinalMask/s2FinalData 左移 s2LoadStart 后只导出低 16 位/16 字节，偏移≥16 的字节被截断；例如 loadStart=15、size=1（2 字节）时第二个字节丢失。"
    status: unconfirmed
    evidence: "静态核对 SV 1452/1502 在 383/31 位中间值左移后由输出端口 11019-11048 只取低 128 位/16 位，s1LoadEnd 为 5 位（8807-8813）可到 30，overlap 按 5 位比较（Scala 400/491-506）；截断现象存在静态可达性，但设计规格未明确 load 是否允许跨 16B（FWD-SCOPE-OPEN/FWD-BYTE-RANGE inferred）。当前全量 tests/test_scenario_templates.py::test_s_byte_rotate PASS 含 offset=15、len=2 样本，但本地模型只遍历 16 个输出字节位置并未定义第 17 字节的独立预期，二者同源截断，不能作为区分证据；tests/test_scenario_templates.py::test_s_byte_range PASS 无合法跨 16B load。缺失证据：load 合法输入域（跨 16B 是否允许及第二个字节在 16B 输出中的独立表示/承接）未有 confirmed 依据。下一实验：先请设计负责人确认 load size/offset 合法域与跨 16B 预期表示；确认后用 loadStart=15、size=1(2B) 配覆盖两字节的 store 对照独立字节范围模型，并保留现有同源 PASS 不作为覆盖证明。"
  - id: S-CBO-ZERO-RAW-DATA
    source: ForwardModule/ForwardModule.sv
    line: 1407
    hypothesis: "RTL 对 CBO.zero 仅放宽 dataValidVec 判定，转发数据直接取 store 原始 data 旋转，未强制置零；若 PSQ 生产者未保证 CBO.zero store 的 data 字段为零，输出会在 forwardMask 有效且 forwardInvalid=0 时携带非零数据。"
    status: unconfirmed
    evidence: "静态核对 SV 1407-1452 使用 s2SelectDataEntry_data 原始数据旋转，4744-4808 仅按 cboType==3 放宽 dataValid，Scala 349-350/635-666 相同；是否构成缺陷取决于 CBO.zero producer 的 data 字段合同。当前全量 tests/test_scenario_templates.py::test_s_cbo_zero 为 UNCERTAIN（FWD-ENCODING-OPEN），其用例显式设 data=0 且断言输出为零，不能区分 producer 未保证零的假设；test_s_cbo_other UNCERTAIN 只覆盖非 zero CBO 重放。合法可达性未建立：MemCommon.scala 与 PSQ CBO producer data 合同缺失，驱动 data!=0 可能是非法探针而非正常功能反例。缺失证据与下一实验：先取得 MemCommon.scala 或设计负责人确认 CBO.zero 编码与 data 字段生产合同；若合同保证 data=0 则该项按生产者前提处理（需独立依据才可 out-of-domain），否则用 isCbo=1、cboType=3、dataValid=1、data!=0 的最小合法样本核对 FWD-CBO-ZERO 预期零值与 DUT 输出。当前保持 unconfirmed，不猜测标签。"
```

### 阶段 16 动态复核记录

- 当前有效签名全量：`results/20261226T011253Z-e06a140e`（full_selection=true，41 节点：37 PASS / 3 UNCERTAIN / 1 FAIL）；3 个 UNCERTAIN 为 `tests/test_scenario_templates.py::test_s_size_domain_sizes_4_to_7_inferred`、`test_s_cbo_zero`、`test_s_cbo_other`（FWD-ENCODING-OPEN），1 个 FAIL 为 `tests/test_scenario_templates.py::test_s_cross_16b_page_boundary_no_carry`（BUG-001-CASE-001）。本阶段未修改 RTL、tests、guide_doc、input_inventory、历史回执/构建日志或既有 open Bug 原件，未放宽断言或覆盖目标。
- 本次仅对 `S-PADDR-NEXT16-CARRY` 执行当前全量精确节点的 WaveInfo 真实波形复核；其余候选复用同轮既有节点核对后，仍缺可区分节点或独立输入合同，保持 `unconfirmed` 并写清下一实验。未新增测试，因此当前全量签名保持不变。

#### S-PADDR-NEXT16-CARRY 波形观察（当前全量）

- `requirement`：`FWD-CROSS-16B`，当前 `basis=inferred`（`document_mode=derive`，`UTProject(action="inspect")` 返回 `documents={}`；无启动时独立确认来源），按 `guide_doc/ut_static_review.md` 分类规则不能改 `status: rtl`。
- `run`：`results/20261226T011253Z-e06a140e`。
- `nodeids`：`tests/test_scenario_templates.py::test_s_cross_16b_page_boundary_no_carry`（同轮 `cases.json` 原始判定 FAIL/call；已发布 `docs/bugs/open/BUG-001-CASE-001-跨页长进位误报matchInvalid/report.md`）。
- `waveform`：`results/20261226T011253Z-e06a140e/waveforms/main/dut-14.fst`（WaveInfo 返回窗口 `[0,19)`，本次查询 `[10,19)`）。
- `signal_groups`（全部来自本次 WaveInfo 实际目录）：

```json
{
  "clocks": ["TOP.ForwardModule_top.ForwardModule.clock"],
  "inputs": [
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s0Req_valid",
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s0Req_bits_vaddr",
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s0Req_bits_size",
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s0Req_bits_sqIdx_value",
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s1Req_paddr",
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s1Kill",
    "TOP.ForwardModule_top.ForwardModule.io_dataEntriesIn_0_vaddr",
    "TOP.ForwardModule_top.ForwardModule.io_dataEntriesIn_0_paddrHigh",
    "TOP.ForwardModule_top.ForwardModule.io_dataEntriesIn_0_size",
    "TOP.ForwardModule_top.ForwardModule.io_dataEntriesIn_0_byteMask",
    "TOP.ForwardModule_top.ForwardModule.io_ctrlEntriesIn_0_cross16Byte",
    "TOP.ForwardModule_top.ForwardModule.io_ctrlEntriesIn_0_addrValid",
    "TOP.ForwardModule_top.ForwardModule.io_ctrlEntriesIn_0_dataValid",
    "TOP.ForwardModule_top.ForwardModule.io_ctrlInfo_deqPtr_first_flag",
    "TOP.ForwardModule_top.ForwardModule.io_ctrlInfo_deqPtr_second_flag",
    "TOP.ForwardModule_top.ForwardModule.io_ctrlInfo_deqPtr_value",
    "TOP.ForwardModule_top.ForwardModule.io_ctrlInfo_physicalQueueUpper_first_flag",
    "TOP.ForwardModule_top.ForwardModule.io_ctrlInfo_physicalQueueUpper_second_flag",
    "TOP.ForwardModule_top.ForwardModule.io_ctrlInfo_physicalQueueUpper_value"
  ],
  "outputs": [
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_valid",
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_matchInvalid",
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_forwardInvalid",
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_forwardMask_0",
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_forwardMask_1",
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_forwardMask_2",
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_forwardMask_3",
    "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_forwardData_0"
  ],
  "internal": []
}
```

- `at_time`：17（时钟=1，S2 有效拍；同窗口 t=13 为 S0 有效拍，t=15 为 S1 拍）。
- `values`（t=17 的 timeline 原样位串）：

```json
{
  "TOP.ForwardModule_top.ForwardModule.clock": "1",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s0Req_valid": "0",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s0Req_bits_vaddr": "00000000000000000000000000000000000000000000000000",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s0Req_bits_size": "000",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s0Req_bits_sqIdx_value": "000000",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s1Req_paddr": "000000000000000000000000000000000000000000000000",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s1Kill": "0",
  "TOP.ForwardModule_top.ForwardModule.io_dataEntriesIn_0_vaddr": "00000000000000000000000000000000000001111111110001",
  "TOP.ForwardModule_top.ForwardModule.io_dataEntriesIn_0_paddrHigh": "000000000000000000000000000000010010",
  "TOP.ForwardModule_top.ForwardModule.io_dataEntriesIn_0_size": "100",
  "TOP.ForwardModule_top.ForwardModule.io_dataEntriesIn_0_byteMask": "1111111111111111",
  "TOP.ForwardModule_top.ForwardModule.io_ctrlEntriesIn_0_cross16Byte": "1",
  "TOP.ForwardModule_top.ForwardModule.io_ctrlEntriesIn_0_addrValid": "1",
  "TOP.ForwardModule_top.ForwardModule.io_ctrlEntriesIn_0_dataValid": "1",
  "TOP.ForwardModule_top.ForwardModule.io_ctrlInfo_deqPtr_first_flag": "0",
  "TOP.ForwardModule_top.ForwardModule.io_ctrlInfo_deqPtr_second_flag": "0",
  "TOP.ForwardModule_top.ForwardModule.io_ctrlInfo_deqPtr_value": "000000",
  "TOP.ForwardModule_top.ForwardModule.io_ctrlInfo_physicalQueueUpper_first_flag": "0",
  "TOP.ForwardModule_top.ForwardModule.io_ctrlInfo_physicalQueueUpper_second_flag": "1",
  "TOP.ForwardModule_top.ForwardModule.io_ctrlInfo_physicalQueueUpper_value": "000000",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_valid": "1",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_matchInvalid": "1",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_forwardInvalid": "0",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_forwardMask_0": "0",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_forwardMask_1": "0",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_forwardMask_2": "0",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_forwardMask_3": "0",
  "TOP.ForwardModule_top.ForwardModule.io_query_0_s2Resp_bits_forwardData_0": "00000000"
}
```

- t=13（S0）：`clock="1"`、`s0Req_valid="1"`、`s0Req_bits_vaddr="00000000000000000000000000000000000010000000000000"`（0x2000）、`s0Req_bits_size="010"`（4B）、`s0Req_bits_sqIdx_value="000001"`、`dataEntriesIn_0_vaddr="00000000000000000000000000000000000001111111110001"`（0x1FF1）、`paddrHigh="000000000000000000000000000000010010"`（0x12）、`size="100"`（16B）、`byteMask="1111111111111111"`、`cross16Byte="1"`、`addrValid="1"`、`dataValid="1"`、`deqPtr_value="000000"`、`physicalQueueUpper_second_flag="1"`；t=15（S1）：`s1Req_paddr="000000000000000000000000000000010011000000000000"`（0x13000）、`s1Kill="0"`；t=17（S2 有效拍）见上 `values`。
- 与独立预期差异：按 4KB 页内偏移/页 tag 截断的独立模型，store 页内 16B 偏移 0xFF 的 next-16B 不得把进位带入下一页，且 store 与 load 页 tag 不同（0x12 与 0x13），t=17 预期 `matchInvalid=0`、`forwardInvalid=0`、`forwardMask=0`；端口实测为 `s2Resp_valid=1`、`matchInvalid=1`、`forwardInvalid=0`、`forwardMask_0..3=0`、`forwardData_0=00000000`，首个可见偏差为 `matchInvalid` 1 对 0。源码位置与候选一致：`ForwardModule/ForwardModule.sv` 第 996、1377 行对 44 位 `{paddrHigh, vaddr[11:4]}` 加一（store 0x12FF + 1 = 0x1300，命中 load s1_paddr[47:4] = 0x1300），虚拟路径第 2819-2820 行用 9 位页内偏移加一（0xFF + 1 = 0x100 与 load 页内块 0 不等）；第 11052-11053 行在物理命中与虚拟候选不一致且 safeForward 时置 `matchInvalid`。该差异是端口级真实观测，但因 `FWD-CROSS-16B` 仍为 inferred，候选保持 `unconfirmed`，不冒称 `rtl`。
- 同轮相邻对照：`tests/test_scenario_templates.py::test_s_cross_16b` PASS（同页 next-16B 命中、缩短不跨段与同页 tag 对照保持）；`test_s_select_multi`、`test_s_byte_range` 等 PASS 节点未覆盖多候选 × next-16B 组合。

## 后续实验

1. `S-PADDR-NEXT16-CARRY`：当前全量节点与波形证据已在上面登记；下一步是取得设计负责人对 `FWD-CROSS-16B`（4KB 页 tag/页内偏移不跨页）的独立确认来源或修订要求，再决定候选能否按 confirmed requirement 升级 `rtl`；设计修复后须复跑 `tests/test_scenario_templates.py::test_s_cross_16b_page_boundary_no_carry` 及同轮的 `test_s_cross_16b` 相邻对照。
2. `S-DATAINVALID-HIGH-FLAG-LIVE-DEQ` 与 `S-DATAINVALID-LOW-FLAG-UPPER`：现有 `S-WAIT-IDENTITY-DATA`（`test_basic_api_minimal_selected_data_invalid`）、`S-AGE-OUT-OF-RANGE`、`S-AGE-WRAP` 与 `S-LIVE-S2` 节点均未同时改变 S0→S1 的 `deqPtr` 代际与低段 `upper` 偏移；先请设计/需求负责人确认 dataInvalid 代际 flags 来源和 `physicalQueueUpper` 公开端口关系，再分别构造最小合法定向用例（跨 63→0 的 S0→S1 deq 推进、低段 dataValid=0 配滞后 upper）并配 steady 对照。
3. `S-FULLOVERLAP-NEXT16-COORD`：用当前 `test_s_cross_16b`（单候选）与 `test_s_select_multi`（同段多候选）无法区分；确认多候选完整覆盖语义后，只新增最小合法多候选 × next-16B 完整覆盖用例，独立范围+16 模型预期 `forwardInvalid=0`，按 `RunToffee(targets=[...])` 定向执行并保留真实结果。
4. CBO 候选（`S-CBO-SAMELINE-OVERLAP`、`S-CBO-ZERO-RAW-DATA`）与依赖合法输入域的 `S-LOAD-CROSS16-TRUNC`：当前受 `FWD-ENCODING-OPEN` 与 FWD-SCOPE-OPEN 阻塞，保持 `unconfirmed`；需用户或设计负责人提供 `MemCommon.scala`、CBO store size/byteStart/data 生产者合同以及 load 跨 16B 合法域及其独立表示，确认前不猜测标签、不把非法探针当作正常功能反例。
5. 历史线索 FWD-RANGE-001/FWD-SQID-001 仍只作检查线索；其静态复核不构成当前 RTL 已通过或已存在缺陷的证据。后续若新增定向测试或修订规格，须重新评估当前全量签名是否仍适用，并由对应阶段按需重新签发全量。
