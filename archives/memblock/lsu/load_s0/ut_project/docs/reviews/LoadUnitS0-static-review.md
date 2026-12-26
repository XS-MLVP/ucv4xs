
# LoadUnitS0 static_review

```yaml
kind: static_review
dut: "LoadUnitS0"
candidates:
- id: S-LOAD-TLB-CROSS-1
  source: LoadUnitS0/LoadUnitS0.sv
  line: 988
  hypothesis: tlbReq 的 vaddr/tlbFuOpType 按 unalignTail>replayHi>replayLo>ldin 链选择（L984-L987,L381-L388），而 fullva/cmd/kill/no_translate/fromHwPrefetch/debug_robIdx
    取自 arb.out（L988-L1003）；当 fastReplay_valid=1 与 replayLoPrio_valid=1 或 ldin_valid=1 同拍且 dcacheReq.ready=1 时，仲裁选中 fastReplay，TLB
    请求可能把低优先级 lane 的 vaddr/opcode 与 fastReplay 的 fullva/控制字段拼接成不一致事务。合法触发条件：fastReplay 与 replayLo/ldin 同拍有效、ready=1、可区分字段。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 中 tests/test_scenario_implementation.py::test_scenario_s_tlb_req
    与 tests/test_scenario_implementation.py::test_scenario_s_tlb_fields 均 PASS；两者显式构造 fastReplay+ldin 同拍，观测并比较 tlbReq.vaddr
    取 ldin 合成地址、tlbReq.fullva 取 fastReplay、vaddr!=fullva，行为与推断合同 R-TLB-FIELDS/OBS-16 一致；现有全量未覆盖 fastReplay+replayLo 同拍的 tlbReq
    字段比较。缺失证据：独立 owner 合同未确认 fastReplay 不发起翻译时 vaddr/opcode 链与 arb.out 字段跨 lane 组合是否允许，亦未确认 fastReplay 与 replayLo/ldin 同拍的上游合法域（R-LEGAL-DOMAIN、OBS-16
    仍 inferred/open）。下一实验：取得合同后针对 fastReplay+replayLo 与 fastReplay+ldin 构造合法事务，在 tlbReq.valid=1 拍用独立期望逐字段对照；证据未齐前保持 unconfirmed，不称
    rtl 缺陷。
- id: S-LOAD-SQSB-READY-1
  source: LoadUnitS0/LoadUnitS0.sv
  line: 1036
  hypothesis: sqSbForwardReq.valid 直接等于 arb.out_valid，不受 dcacheReq.ready 门控；当 lane valid 且 dcacheReq.ready=0 持续多拍时，同一请求可能在未接受期间持续向
    SQ/Sbuffer 发出 forward 有效信号，若下游按 valid 而非握手消费可能重复前递。合法触发条件：任意 lane valid 保持、dcacheReq.ready=0 多拍后恢复。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_fwd_sqsb
    PASS；该用例在 dcacheReq.ready=0 持续两拍时观测并断言 sqSbForwardReq.valid=1、pipeOut.valid=0，且全量逐字段检查 sqSbForwardReq，确认 valid 直接跟随 arb.out_valid、不随
    ready 门控。缺失证据：独立 SQ/Sbuffer 消费者合同未定义 forward 是否按握手消费、反压期持续 valid 是否允许，以及未导出 ssid/storeSetHit（OBS-07、R-FWD-SQSB inferred）。下一实验：取得
    SQ/Sbuffer 接口合同后，在反压序列中记录 forward valid 拍数与恢复后的接受次数，按合法消费者模型判断重复前递是否允许；当前保持 unconfirmed。
- id: S-LOAD-LDIN-ADDR-1
  source: LoadUnitS0/LoadUnitS0.sv
  line: 368
  hypothesis: ldin 的 vaddr=(src_0[49:0]+sext(imm[11:0])) mod 2^50、fullva=(src_0+sext(imm[11:0])) mod 2^64 只使用 imm[11:0]，忽略
    imm[63:12]；当 imm[63:12] 非零或 src_0[63:50] 非零时，有效地址的高位信息可能被截断/与上游期望不一致。合法触发条件：ldin 被接受且 imm 高位非零或 src_0 高位非零（合法域未确认）。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_lane_ldin_addr
    PASS，覆盖 src_0=(3<<50)|0x1234、(1<<63)|0x1000、LOW50_MAX 进位及 imm 高位（如 0xFFFF_FFFF_FFFF_0FF0），pipeOut.vaddr/fullva 与独立 50/64
    位算术逐项比较，确认 imm[63:12]/src_0[63:50] 对结果无影响的当前行为。静态算术复核：两式低 50 位恒相等（vaddr 恒等于 fullva[49:0]），设计规格 OBS-02 关于低位不一致的表述与 RTL
    静态不符（见逐源审阅记录，待规格复核）。缺失证据：owner 对 imm[63:12]/src_0[63:50] 合法值域与符号扩展的合同（OBS-01/02、R-LANE-LDIN inferred、R-LEGAL-DOMAIN open）。下一实验：取得合同后构造高位非零的合法
    ldin 样本，比较 pipeOut.vaddr/fullva 与独立 64/50 位算术；当前保持 unconfirmed。
- id: S-LOAD-LDIN-MASK-1
  source: LoadUnitS0/LoadUnitS0.sv
  line: 371
  hypothesis: ldin mask 由按 size 构造的 16 位基掩码左移 vaddr[3:0] 后截取 [15:0]（L371-L378,L872-L873），当 size>=1 且 vaddr[3:0] 靠近 15 时移位高位被丢弃，且
    size 4..7 均折叠为 16'hFFFF；与上游 genVWmask128 是否逐位一致尚未确认。合法触发条件：ldin fuOpType[0]=0，size=fuOpType[3:1] 为 1..7、vaddr[3:0] 在 8..15
    边界。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_lane_ldin_op
    PASS，对 fuOpType=0..15（size=fuOpType[3:1] 覆盖 0..7）与 vaddr[3:0]=0..15 共 32 类比较 pipeOut.mask 与推断 genVWmask 16 位截断公式（size>=4
    视为 16B），并由 tests/test_scenario_implementation.py::test_scenario_s_align_matrix 覆盖 size×偏移边界。缺失证据：genVWmask128 独立定义与 16B
    mask 语义/消费者合同（OBS-03、R-LANE-LDIN inferred）。下一实验：取得 genVWmask128 定义或 DCache/SQ 消费者合同后，对 size×vaddr[3:0] 全组合用独立算术复核 pipeOut.mask/dcacheReq.mask；当前保持
    unconfirmed，不把端口截断当已证明正确。
- id: S-LOAD-LDIN-FUOP-1
  source: LoadUnitS0/LoadUnitS0.sv
  line: 975
  hypothesis: 生成 RTL 用 fuOpType[0] 判定 ldin prefetch（lrqAlloc.valid=firstIssue&~fuOpType[0] L975、wakeup needScalar L1073、instrType=fuOpType[0]?4:1
    L841、mask=0 L873），而 Scala 使用 LSUOpType.isPrefetch(fuOpType)（Scala L192,L210,L407）；若 isPrefetch 不等价于 bit0，则奇数 fuOpType（如
    3/7/9/11）会被误分类为 prefetch，导致 lrqAlloc 缺失、DCache 抑制或 instrType/mask 错误。合法触发条件：ldin 接受且 fuOpType 为未确认合法域内的奇数编码。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_lane_ldin_op
    PASS（枚举 fuOpType=0..15，比较 size/mask/instrType/pftType/pftCoh/noQuery）、tests/test_scenario_implementation.py::test_scenario_s_lrqalloc
    PASS（fuOpType[0]=1 不分配、=0 分配，覆盖实现 source 条件）与 tests/test_scenario_implementation.py::test_scenario_s_wakeup PASS（覆盖 fuOpType=1/2/4/5
    的 need 行为），确认生成 RTL 当前按 fuOpType[0] 分类 prefetch/scalar。缺失证据：LSUOpType 编码表及 isPrefetch 独立定义（OBS-06、R-LRQALLOC/R-WAKEUP
    inferred）。下一实验：取得编码表后枚举 fuOpType 与 isPrefetch/!bit0 差异值，构造合法 ldin 事务比较 lrqAlloc.valid、wakeup.valid、pipeOut.instrType/mask
    与独立解码；当前保持 unconfirmed。
- id: S-LOAD-ENC-1
  source: LoadUnitS0/LoadUnitS0.sv
  line: 489
  hypothesis: 生成 RTL 将上游枚举/常量替换为字面编码：isWritePrefetch=arb.out.instrType[2]&pftCoh（L489-L491）、tlbReq.cmd={2'b0,isWritePrefetch}（L990）、dcacheReq.cmd={3'b0,instrType[2]?{1'b1,isWritePrefetch}:2'b0}（L1009-L1013）、dcacheReq.instrtype={2'b0,{2{instrType[2]}}}（L1017-L1018）；Scala
    分别使用 TlbCmd.write/read、M_PFW/M_PFR/M_XRD、DCACHE_PREFETCH_SOURCE/LOAD_SOURCE（Scala L417,L432,L438），工作区无这些常量定义，若数值不同则输出编码与设计意图不符。合法触发条件：任一
    tlbReq 或 dcacheReq 有效事务。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_tlb_fields
    PASS（比较 tlbReq.cmd 覆盖 {0,1}、fromHwPrefetch {0,1}、kill {0,1}）、tests/test_scenario_implementation.py::test_scenario_s_dcache_fields
    PASS（比较 dcacheReq.cmd 覆盖 {0,2,3}、instrtype 覆盖 {0,3}）与 tests/test_scenario_implementation.py::test_scenario_s_dcache_req
    PASS（抑制/valid 组合），确认当前字面编码行为；设计摘 design__load-s0.md §7 写作 dcacheReq.cmd={3'b0,instrType[2],1'b0}（bit0 恒 0），与 RTL bit0=isWritePrefetch（prefetch_w/pftCoh=1
    时 cmd=3）不一致，Scala 常量定义缺失。缺失证据：TlbCmd/MemoryOpConstants/DCACHE_PREFETCH_SOURCE/LOAD_SOURCE 独立定义或 owner 合同（OBS-15 相关冲突、R-TLB-FIELDS/R-DCACHE-FIELDS
    inferred）。下一实验：取得常量定义后核对字面值，并对 prefetch_i/prefetch_w/scalar/uncache 场景比较 tlbReq.cmd 与 dcacheReq.cmd/instrtype；当前保持 unconfirmed。
- id: S-LOAD-FROMPREF-1
  source: LoadUnitS0/LoadUnitS0.sv
  line: 994
  hypothesis: tlbReq.fromHwPrefetch 生成 RTL 为 arb.out.instrType[2]&~arb.out.pftType[1]（L994-L996）；Scala 为 accessType.isHwPrefetch()（Scala
    L240,L422），验证侧摘要写 isPrefetch=instrType[2]。三处语义可能不一致，例如 ldin 强制 pftType={1,...}（L842）使其 fromHwPrefetch 恒 0，即使 instrType[2]=1。合法触发条件：ldin
    fuOpType[0]=1 或 fastReplay/其他 lane 的 instrType[2]=1 且 pftType[1]=0/1 组合。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_tlb_fields
    PASS，覆盖 instrType=4 与 pftType=2/0 组合及 fastReplay+ldin 跨 lane，比较 tlbReq.fromHwPrefetch 观测到 {0,1}，确认当前 RTL 的 instrType[2]&~pftType[1]
    行为；ldin 固定 pftType={1,(fu==1)} 使 ldin 路径 fromHwPrefetch 为 0。缺失证据：AccessType.isHwPrefetch 与 pftType 编码独立合同，RTL/Scala/摘要三处语义冲突未解（OBS-15、R-TLB-FIELDS
    inferred/open）。下一实验：取得 isHwPrefetch 定义后对 instrType[2]×pftType[1]×pftCoh 组合做独立比较，并在 tlbReq.valid=1 拍采集 fromHwPrefetch 与独立期望对照；当前保持
    unconfirmed，不按 RTL 字面值改写需求。
- id: S-LOAD-DCACHE-SUPPRESS-1
  source: LoadUnitS0/LoadUnitS0.sv
  line: 1006
  hypothesis: dcacheReq.valid=arb.out_valid & ~(arb.out.instrType[2]&arb.out.pftType[0] | arb.out.uncacheReplay)（L1004-L1008）；Scala
    为 !isSwInstrPrefetch && !isUncacheReplay（Scala L337-L339,L431），若 isSwInstrPrefetch 不等价于 instrType[2]&pftType[0] 或 isUncacheReplay
    不等价于 uncacheReplay，则 prefetch_i/prefetch_r/uncache replay 的 DCache 抑制会错误。合法触发条件：prefetch 类 lane（ldin fuOpType=1/5 或 fastReplay/unalignTail/replay
    的 instrType[2]=1）或 uncacheReplay=1 的仲裁输出。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_dcache_req
    PASS，覆盖 prefetch_i（instrType=4,pftType[0]=1）抑制、prefetch_r 不抑制、uncacheReplay=1 抑制、普通 load/scalar 不抑制，并在 dcacheReq.ready=0
    时断言 dcacheReq.valid=1、pipeOut.valid=0；tests/test_scenario_implementation.py::test_scenario_s_dcache_fields 覆盖 fast_replay/replay/ldin
    来源。缺失证据：AccessType.isInstrPrefetch/isUncacheReplay 与 pftType 编码独立定义（OBS-11、R-DCACHE-REQ inferred）。下一实验：取得定义后对 prefetch_i/prefetch_r/scalar/uncacheReplay
    组合核对 dcacheReq.valid 与独立抑制模型；当前保持 unconfirmed。
- id: S-LOAD-RESET-DATA-1
  source: LoadUnitS0/LoadUnitS0.sv
  line: 504
  hypothesis: pipeOutBits_* 在无复位的 always @(posedge clock) 块中仅由 pipeIn_valid 使能更新（L503-L597）；reset 拉高期间若 lane valid 且 dcacheReq.ready=1，pipeIn_valid=1
    仍会在上升沿装载数据，而 pipeOutValid 被异步清 0；复位释放后首拍若无事务，数据寄存器保留复位期间装载值。合法触发条件：reset 有效期间 pipeIn_valid=1 或释放后首拍无事务。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_clk_reset
    PASS（含 idle/active/backpressure 及 reset 同沿 ldin_valid&ready=1 时 pipeOut.valid=0 的复位场景）、tests/test_scenario_implementation.py::test_scenario_s_reg_pipeout
    PASS 与 tests/test_scenario_implementation.py::test_scenario_s_perf PASS，确认异步复位只清 pipeOutValid，数据/perf 寄存器无复位且复位后前两拍不比较载荷；复位期间
    pipeIn_valid=1 的数据装载在 pipeOut.valid=0 拍无独立观察路径。缺失证据：owner 对 reset 期间数据寄存器是否必须保持、复位后首拍/无效拍载荷是否 don't-care 的合同（R-RESET-UNDEF/R-CLK-RESET
    open；S-REG-PIPEOUT-HOLD deferred）。下一实验：取得合同后定义独立判据并补成对检查（含 reset 同沿 pipeIn_valid=1 后释放首拍）；当前保持 unconfirmed。
- id: S-LOAD-PERF-1
  source: LoadUnitS0/LoadUnitS0.sv
  line: 593
  hypothesis: perf_0/1 为 1 位事件经两级无复位寄存器延迟后零扩展为 6 位（L492-L496,L593-L596,L1092-L1093）；复位不清除两级寄存器，复位后前两拍值取决于复位前状态，且 6 位端口高 5
    位恒 0，可能不符合性能消费者对计数/位宽/复位的预期。合法触发条件：pipeIn_valid 或 arb.out_valid&~dcacheReq.ready 事件跨复位及连续/间隔序列。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_perf
    PASS，覆盖连续/间隔/反压事件及异步 reset，用独立两级延迟模型比较 perf_0/1（高 5 位恒 0、1 位非累计脉冲、复位后前两拍跳过并确认事件相对两拍对齐）。缺失证据：性能消费者对事件定义、脉冲 vs 计数、6 位位宽与复位语义的独立合同（OBS-14、R-PERF
    inferred；R-RESET-UNDEF open）。下一实验：取得 perf 消费者合同后核对位宽/复位/脉冲语义并补充复位两拍后的定向比较；当前保持 unconfirmed。
- id: S-LOAD-ENTR-1
  source: LoadUnitS0/LoadUnitS0.sv
  line: 756
  hypothesis: fastReplay entrance 由 {in[7:3], in[2:0]|3'h4} 生成（L755-L756），只对低 3 位置位 0x4；Scala 为 io.fastReplay.bits.entrance
    | LoadEntrance.fastReplay.U（Scala L146）。若 LoadEntrance.fastReplay 常量不是 0x04 或含 bit3 以上位，生成 entrance 与设计意图不符；Arbiter 对
    in0/in1/in3/in5 还硬编码 0x1/0x2/0x8/0x40/默认0x80（Arbiter L262-L269）。合法触发条件：fastReplay 被选中且 entrance 低/高位取不同值。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_lane_entr
    PASS（五 lane 单发与 fastReplay entrance 取值扫描，涵盖 {in[7:3],in[2:0]|0x04}），tests/test_scenario_implementation.py::test_scenario_s_lane_fields
    与 tests/test_scenario_implementation.py::test_scenario_s_arb_prio PASS 比较各 lane 选中后的 pipeOut.entrance。缺失证据：LoadEntrance
    独立编码常量定义（含 fastReplay 与 Arbiter in0/in1/in2/in3/in5 常量 0x01/0x02/0x04/0x08/0x40/0x80 的依据；R-LANE-ENTR inferred）。下一实验：取得
    LoadEntrance 定义后核对各常量与 OR 位域，并扩展 fastReplay entrance 全扫描与独立编码比较；当前保持 unconfirmed。
- id: S-LOAD-ALIGN-PREC-1
  source: LoadUnitS0/LoadUnitS0.sv
  line: 563
  hypothesis: align 表达式（L558-L586）混合 ==、&、|、~ 与三目运算，怀疑存在优先级导致对齐判定错误。
  status: ruled-out
  evidence: 实际反证：按 SystemVerilog 优先级（== 高于 &，& 高于 |）展开 LoadUnitS0.sv L563-L586，各 size=0/1/2/3/size[2] 分支与独立 aligned 公式（size=0
    恒真；1 需 vaddr[0]=0；2 需 vaddr[1:0]=0；3 需 vaddr[2:0]=0；size[2] 需 vaddr[3:0]=0）及 alwaysUnalign/noAlignCheck 门控一致；动态原件 results/20261226T055627Z-e388cd92
    的 tests/test_scenario_implementation.py::test_scenario_s_align_matrix PASS（size 0..7×偏移边界比较 pipeOut.bits.align）与 tests/test_scenario_implementation.py::test_scenario_s_align_cross
    PASS（upBound/crossBank/noAlignCheck）未出现优先级不一致。适用范围：已展开表达式与已测边界类；不外推未测编码。
- id: S-LOAD-IS128-1
  source: LoadUnitS0/LoadUnitS0.sv
  line: 1022
  hypothesis: is128Req 在 dcacheReq.ready=0 且 unalignTail_valid=1 时仍为 1（L1021-L1022），怀疑反压拍不应产生 128 位请求。
  status: ruled-out
  evidence: 实际反证：设计规格 R-128 明确 unalignTail_valid 直接参与 is128Req 且不受 ready 门控，Scala L299/L443 的 readWholeBank=unalignTail.valid||crossWordInsideBank
    同样不按 ready 门控；动态原件 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_128_is128
    PASS，在 dcacheReq.ready=0 且 unalignTail.valid=1 拍观测并断言 is128Req=1、pipeOut.valid=0，同时覆盖跨 8B/16B 与 vaddr[3] 边界。适用范围：原假设“反压拍不应产生
    128 请求”与当前推断需求相反，已排除；该组合按组合有效相位记录，不当作已发射事务。
- id: S-ARB-EXC-1
  source: LoadUnitS0/Arbiter7_LoadStageIO.sv
  line: 302
  hypothesis: Arbiter 的 exceptionVec_23/19/15/7/6 选择链（L295-L334）在 in0/in1/in2/in3 之后直接以 io_in_3_valid&in3_bits 结束，未包含 in5(ldin)
    分支；ldin 被选中时 exceptionVec 恒 0，且 LoadUnitS0 的 ldin 输入无 exceptionVec 端口（L223-L250），可能丢失 ldin 异常位。合法触发条件：ldin 被仲裁选中并进入 pipeOut。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_lane_fields
    PASS，对含 exceptionVec_23=1/exceptionVec_15=1/exceptionVec_6=1 的 rich uop 各 lane 与 ldin 逐字段比较 pipeOut.uop_exceptionVec_*，确认
    ldin 路径导出为 0；源码 L223-L250 确认 ldin 输入无 exceptionVec 端口，Arbiter L295-L334 无 in5 分支。缺失证据：owner 对 ldin 异常来源、5 位导出范围与生成裁剪的合同（OBS-04/OBS-05、R-OBS-PORT
    open；R-LANE-FIELDS inferred）；当前端口无法驱动非零 ldin exceptionVec。下一实验：取得合同/生成配置说明后核对 DynInst.exceptionVec 与 pipeOut 导出位，若提供含
    ldin 异常输入的 RTL 再补对照；当前保持 unconfirmed。
- id: S-ARB-PADDR-1
  source: LoadUnitS0/Arbiter7_LoadStageIO.sv
  line: 618
  hypothesis: paddr 选择表达式可能把 replayHi/replayLo/ldin 的 paddr 泄漏到输出。
  status: ruled-out
  evidence: 实际反证：展开 Arbiter7_LoadStageIO.sv L615-L618，仅在 in0 或 in2 有效时分别取 in0/in2 paddr，in1/in3/in5 与默认均强制 48'h0，无 replayHi/replayLo/ldin
    的 paddr 泄漏；动态原件 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_lane_fields
    PASS（rich/多 lane 载荷逐字段比较 pipeOut.bits.paddr）与 tests/test_scenario_implementation.py::test_scenario_s_arb_prio PASS（全部合法物理
    lane 子集选源）支持该结论。适用范围：仅针对原假设的 paddr 泄漏；未导出字段语义仍归 R-OBS-PORT。
- id: S-ARB-NOQUERY-1
  source: LoadUnitS0/Arbiter7_LoadStageIO.sv
  line: 619
  hypothesis: noQuery 表达式（L619-L626）在 in0/in2/默认分支与跨 lane 组合下可能产生错误值。
  status: ruled-out
  evidence: 实际反证：展开 Arbiter7_LoadStageIO.sv L619-L626：in0→0、in1→in1_noQuery（LoadUnitS0 接 replay.uncacheReplay）、in2→1、in3→in3_noQuery（replay.uncacheReplay）、in5→in5_noQuery（fuOpType==1）、无有效→1，分支优先级与固定优先级一致，未发现静态错误；动态原件
    results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_lane_fields PASS（pipeOut.bits.noQuery
    逐 lane 比较）与 tests/test_scenario_implementation.py::test_scenario_s_tlb_fields PASS（kill/no_translate 比较）。适用范围：仅针对原假设的分支选择错误；noQuery
    输入语义仍为 inferred/OBS 残余。
- id: S-SCALA-PIPEOUT-1
  source: LoadUnitS0/NewLoadUnit.scala
  line: 394
  hypothesis: Scala 中 pipeOutValid 在 pipeIn.fire 置位并保持到 io_pipeOut.fire（L390-L394），且 pipeIn.ready=!pipeOutValid||io_pipeOut.ready；生成
    RTL 无 pipeOut.ready 端口，pipeOutValid 每拍直接 <= pipeIn_valid（LoadUnitS0.sv L496-L501），下游反压/未消费时可能丢失或覆盖在途 pipeOut 事务。合法触发条件：若外部消费端需要
    valid 保持直到接受，或 pipeIn_valid=0 的下一拍仍应保持旧有效。
  status: out-of-domain
  evidence: 承接依据：当前受验生成 top LoadUnitS0.sv L46-L309 无 io_pipeOut_ready 端口；下游 pipeOut 反压/保持协议不在本 DUT 可激励或可观察范围，归上层/S1 与生成流程承接（OBS-13、R-OBS-PORT；验证规格
    S-OBS-PORT-DOMAIN）。动态原件 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_reg_pipeout
    PASS 与 tests/test_scenario_implementation.py::test_scenario_s_handshake PASS 确认当前生成 top 行为为 io_pipeOut_valid<=pipeIn_valid、空拍
    pipeOut.valid=0、无反压输入，与推断合同 R-REG-PIPEOUT 一致。承接范围：Scala pipeOut.ready 反压语义与未消费覆盖风险由上层/生成方确认；本层不据此宣称 Scala 行为等价，残余登记在 OBS-13。
- id: S-SCALA-PORTS-1
  source: LoadUnitS0/NewLoadUnit.scala
  line: 57
  hypothesis: Scala LoadUnitS0 IO（L50-L94）包含 prefetchReq、fastReplayCanAccept、replacementUpdated、pfSource、debugInfo 与 pipeOut.ready，而生成
    top（LoadUnitS0.sv L46-L309）均无对应端口；若上游/调试/预取依赖这些端口，生成 DUT 的接口行为不完整。合法触发条件：任何需要这些端口的上游事务或配置。
  status: out-of-domain
  evidence: 承接依据：受验生成 top 端口声明（LoadUnitS0.sv L46-L309）无 prefetchReq/fastReplayCanAccept/replacementUpdated/pfSource/debugInfo/pipeOut.ready，验证规格
    S-OBS-PORT-DOMAIN 与 R-OBS-PORT OBS-13 已将这些端口行为归为生成流程/上层责任；当前 DUT 无合法驱动与观察路径。动态原件 results/20261226T055627Z-e388cd92 仅覆盖现有导出端口的
    44 项选择（全部 PASS，不含缺失端口行为），不据此判断缺失端口行为正确。承接范围与残余：由 owner 确认生成裁剪是否有意或提供对应 RTL 后另行验证；当前不计作本层 PASS。
- id: S-SCALA-ORDER-1
  source: LoadUnitS0/NewLoadUnit.scala
  line: 152
  hypothesis: Scala replayStall 使用 isAfter(io.replay.bits.uop.lqIdx, io.ldin.bits.lqIdx.get)（L152），生成 RTL 使用 flag^flag^(value>value)
    的 ringGreater 公式（LoadUnitS0.sv L361-L365）；若 isAfter 的严格性/环回极性/位宽约定不同，年轻 replay 丢弃判定在 flag 翻转或 7 位回绕边界可能反转。合法触发条件：replay.valid=1、entrance[1]=0、ldin.valid=1，lqIdx
    的 flag 0/1 与 value 0/1/126/127 边界组合。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_order_split
    PASS 与 tests/test_scenario_implementation.py::test_scenario_s_order_young PASS，覆盖 flag×value 边界（0/1/126/127、flag 翻转与回绕、相等
    (0,5,0,5)）及 replay+ldin 同拍，用独立 ring_greater 模型比较 ready.replay、选中源与 wakeup/forward/lrqAlloc 禁止副作用。静态对照：设计描述与 RTL 均采用 flag_a^flag_b^(value_a>value_b)，Scala
    isAfter 定义未在工作区提供。缺失证据：isAfter/ring pointer 独立定义与 7 位合法域合同（R-ORDER-SPLIT/R-ORDER-YOUNG inferred、R-LEGAL-DOMAIN open）。下一实验：取得
    isAfter 定义后对 flag×value 边界穷举比较 replayIsLoPrio 与独立公式，并在合法 replay+ldin 事务中核对 replay_ready/pipeOut 选中源；当前保持 unconfirmed。
- id: S-SCALA-WAKEUP-1
  source: LoadUnitS0/NewLoadUnit.scala
  line: 378
  hypothesis: Scala needWakeupValids 使用 s.fire && s.bits.accessType.isScalar()（L378），生成 RTL 用 instrType[0] 且 ldin 用 ~fuOpType[0]（LoadUnitS0.sv
    L432-L441,L1073）；若 isScalar 不等价于 instrType[0]（例如其他 instrType 编码），wakeup.valid 或源选择会错误。合法触发条件：lane 被接受且 accessType.instrType
    为 0/2/3 等非 1/4 编码。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_wakeup
    PASS，覆盖 instrType=0/1/4 与 ldin fuOpType=0x1/0x2/0x4/0x5 的正负 need、crossBank 15/16 抑制、need0>need1>need2>need3>needScalar
    优先级及反压无唤醒，逐项比较 wakeup.valid/rfWen/fpWen/pdest 与独立 oracle。缺失证据：InstrType/AccessType.isScalar 定义与合法编码域（R-WAKEUP inferred、OBS-12
    未导出字段）；instrType=2/3 等编码未确认合法，不能当合法反例。下一实验：取得编码表后对 instrType 全合法取值比较 need* 与 wakeup 字段；当前保持 unconfirmed。
- id: S-SCALA-BYPASS-1
  source: LoadUnitS0/NewLoadUnit.scala
  line: 369
  hypothesis: Scala uncacheBypassReq 使用 replayHiPrio.bits.isNCReplay()/isMMIOReplay()（L369-L370），生成 RTL 直接由 io_replay_bits_uncacheReplay
    &/&~ ncReplay 计算（LoadUnitS0.sv L1064-L1067）；若 Bundle 定义还依赖 cause 或其他字段，bypass 分类可能不同，且生成 RTL bits 不随 valid 门控。合法触发条件：replayHi
    被接受且 uncacheReplay=1、ncReplay=0/1、不同 cause。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_fwd_replay
    PASS，覆盖 replayHi 的 uncache×nc×forward 组合（含 isNCReplay=1、isMMIOReplay=1）、replayLo/ldin 不触发及 ready=0 全部门控，valid=1 时逐字段比较
    uncacheBypassReq 与独立映射。缺失证据：LoadStageIO/Replay bundle 的 isNCReplay/isMMIOReplay 定义、cause 依赖与 uncache 消费者合同（OBS-17、R-FWD-REPLAY
    inferred）。下一实验：取得定义后对 uncacheReplay×ncReplay×cause 组合比较有效拍 bits 与独立分类；当前保持 unconfirmed。
- id: S-SCALA-ASSERT-1
  source: LoadUnitS0/NewLoadUnit.scala
  line: 234
  hypothesis: Scala 有 XSError(fastReplay.valid && fastReplay.ready =/= io.fastReplayCanAccept) 与 assert(!sink.ready || unalignTail.ready)（L402），生成
    RTL（LoadUnitS0.sv 全文）未保留任何断言或 XSError，fastReplayCanAccept 端口也被裁剪；验证层性质缺失可能让仲裁/ready 错误在生成 RTL 中静默。合法触发条件：fastReplay 与更高优先级源竞争或
    sink.ready 状态变化。
  status: unconfirmed
  evidence: 现有原件核对：当前签名全量 results/20261226T055627Z-e388cd92 的 tests/test_scenario_implementation.py::test_scenario_s_arb_prio
    PASS（全部合法物理 lane 子集×replay hi/lo 选源与 ready 断言）与 tests/test_scenario_implementation.py::test_scenario_s_arb_ready PASS（ready
    位图、反压全阻塞与恢复）验证可见仲裁/ready 不变量，未观察到原 Scala 断言所指违例；但生成 top 无 fastReplayCanAccept 与 pipeOut/sink.ready 端口（L46-L309），无法在现有端口重现
    Scala XSError/assert 的精确条件。缺失证据：owner 对生成配置是否应保留断言的合同（OBS-18、R-OBS-PORT open）。下一实验：取得生成配置说明或补充导出后，在竞争/ready 变化场景建立对应独立不变量检查；当前保持
    unconfirmed。
sources:
- path: LoadUnitS0/LoadUnitS0.sv
  review: 已逐段审阅真实生成 RTL（1095 行）：端口声明 L46-L309、四 lane 合成与仲裁接线 L360-L442,L669-L921、pipeOut 寄存与 perf L443-L597、输出组合与 ready/valid
    L922-L1093。核对控制（固定优先级仲裁、replay hi/lo、dcacheReq.ready 反压）、状态（单深度 pipeOut、perf 两级延迟、异步 reset 只清 pipeOutValid）、位宽（ldin 50/64
    位地址、16 位 mask、5 位异常、12 位 fuOpType）、时序（组合请求与下一拍 pipeOut）及端口/观察边界（未导出字段、valid=0 载荷）；候选 S-LOAD-TLB-CROSS-1、S-LOAD-SQSB-READY-1、S-LOAD-LDIN-ADDR-1、S-LOAD-LDIN-MASK-1、S-LOAD-LDIN-FUOP-1、S-LOAD-ENC-1、S-LOAD-FROMPREF-1、S-LOAD-DCACHE-SUPPRESS-1、S-LOAD-RESET-DATA-1、S-LOAD-PERF-1、S-LOAD-ENTR-1
    待独立合同/动态实验，S-LOAD-ALIGN-PREC-1、S-LOAD-IS128-1 已按当前规格排除。对照 LoadUnitS0/NewLoadUnit.scala 同源逻辑核对差异，未读取 DUT 内部信号作为期望。
- path: LoadUnitS0/Arbiter7_LoadStageIO.sv
  review: 已逐项审阅真实固定优先级 5 路仲裁器（660 行）：端口 L2-L251、ready/valid 与 grant 链 L253-L261、entrance L262-L269、各载荷字段选择 L270-L658。核对 ready
    仅由 out_ready 与更高优先级 valid 决定、out_valid 为五路 valid 之或、entrance 编码、accessType/pftType/pftCoh/noQuery 的默认值与分支、paddr/mshrId
    强制 0 范围、exceptionVec 仅 in0..in3 分支；候选 S-ARB-EXC-1 待 owner 确认，S-ARB-PADDR-1、S-ARB-NOQUERY-1 已按当前规格排除。所有检查基于物理行与组合逻辑，未运行仿真。
- path: LoadUnitS0/NewLoadUnit.scala
  review: 已审阅 LoadUnitS0 上游 Chisel 源码 L44-L502：端口与源列表 L50-L94,L106-L122、四 lane 合成/重编码 L125-L224、仲裁与 pipeIn/pipeOut L226-L234,L387-L394、TLB/DCache/forward/bypass/wakeup
    L243-L370,L411-L464、perf 与断言 L402,L466-L494。与生成 RTL 对照发现并登记候选：S-SCALA-PIPEOUT-1（pipeOut.ready 保持语义与生成 RTL 不同）、S-SCALA-PORTS-1（缺端口）、S-SCALA-ORDER-1（isAfter
    与 ringGreater 公式待确认）、S-SCALA-WAKEUP-1（isScalar 与 instrType[0]）、S-SCALA-BYPASS-1（isNCReplay/isMMIOReplay 定义）、S-SCALA-ASSERT-1（XSError/断言未保留）。本文件仅作行为核对参考，不作为独立正确性依据。
```


## 逐源审阅记录

### LoadUnitS0/LoadUnitS0.sv

审阅范围覆盖真实生成 RTL 全部 1095 行的端口、组合逻辑、寄存块与初始块：L46-L309 端口声明；L311-L442 内部 wire、replay 拆分、ldin 地址/mask 合成、pipeIn_valid、TLB 地址/操作码链、firstIssue、alwaysUnalign/noAlignCheck、upBound/crossBank、wakeup 有效与 forward 条件；L443-L597 pipeOut 与 perf 寄存器；L598-L668 初始随机化块；L669-L921 真实 Arbiter7_LoadStageIO 实例接线；L922-L1093 输出 assign 与组合请求。

控制与状态核对：仲裁固定优先级为 unalignTail(0)>replayHi(1)>fastReplay(2)>replayLo(3)>ldin(5)，out_ready=dcacheReq.ready，pipeIn_valid=arb.out_valid&dcacheReq.ready；replayIsLoPrio 仅在 entrance[1]=0 时参与，ldin_valid 时使用 lqIdx flag/value 比较，replay_valid=0 时 replay_ready 为组合 don't-care；pipeOutValid 异步高有效复位仅清 valid，pipeOutBits 与 perf 两级寄存器无复位。位宽与时序核对：vaddr 50 位、fullva 64 位、imm 仅用 [11:0] 符号扩展、mask 16 位截取、size=fuOpType[3:1]、perf 为 1 位事件两拍延迟零扩展为 6 位；组合请求与下一拍 pipeOut 的关系与设计规格一致。

端口与观察边界核对：io_pipeOut 仅 valid+bits、无 ready；tlbReq 无 ready；仅 io_dcacheReq_ready 为反压输入；valid=0 时各组合 bits 可能非零（dcacheReq/tlbReq/wakeup/lrqAlloc/uncacheBypass 等），只能按有效拍比较；ldin 异常位未接、导出异常位仅 5 位；sqSbForwardReq.valid 等于 arb.out_valid 而非握手接受；uncacheBypassReq 字段直接来自 replay 输入。相关未确认/候选见 S-LOAD-TLB-CROSS-1、S-LOAD-SQSB-READY-1、S-LOAD-LDIN-ADDR-1、S-LOAD-LDIN-MASK-1、S-LOAD-LDIN-FUOP-1、S-LOAD-ENC-1、S-LOAD-FROMPREF-1、S-LOAD-DCACHE-SUPPRESS-1、S-LOAD-RESET-DATA-1、S-LOAD-PERF-1、S-LOAD-ENTR-1。

静态算术复核记录：vaddr=(src_0[49:0]+sext(imm[11:0])) mod 2^50 与 fullva=(src_0+sext(imm[11:0])) mod 2^64 的低 50 位在静态上恒相等（50 位与 64 位符号扩展的 imm 低 50 位相同），设计规格 OBS-02 中“src_0[63:50] 非零或进位不同时 vaddr != fullva[49:0]”的表述与 RTL 静态算术不符，建议后续规格复核；该点不是动态确认，也不据此关闭任何观察缺口。align 表达式的运算符优先级与 is128Req 在反压拍的 unalignTail 分支分别登记为 S-LOAD-ALIGN-PREC-1、S-LOAD-IS128-1 并按当前规格排除。

### LoadUnitS0/Arbiter7_LoadStageIO.sv

审阅范围覆盖真实 5 路仲裁器全部 660 行：L2-L251 端口；L253-L261 ready/valid/grant 链；L262-L269 entrance 选择；L270-L658 各载荷字段的优先级选择与默认常量。ready 表达式为 io_in_0_ready=out_ready、io_in_1_ready=~in0_valid&out_ready、io_in_2_ready=~grant_T&out_ready、io_in_3_ready=~grant_T_1&out_ready、io_in_5_ready=~grant_T_2&out_ready；out_valid 为五路 valid 之或；out_bits 按 in0>in1>in2>in3>in5 选择，无有效时输出 entrance=0x80、instrType=4、pftType=0、pftCoh=0、size=0、mask=0、noQuery=1 等默认值。

字段选择核对：in0 强制 size=4、noQuery=0、entrance=1；in1/in3 强制 entrance=2/8、pftType=0、pftCoh=0、paddr=0，noQuery 来自 LoadUnitS0 接入的 replay.uncacheReplay；in2 使用 LoadUnitS0 构造的 entrance、noQuery=1、paddr 透传；in5 无 exceptionVec/uncacheReplay/ncReplay/mshrId 分支，输出为 0，ftqIdx 在 LoadUnitS0 接线映射到 ftqPtr。exceptionVec 在 in5 分支缺失登记为 S-ARB-EXC-1（待 owner 确认裁剪）；paddr 泄漏与 noQuery 分支已按 L615-L626 展开排除，见 S-ARB-PADDR-1、S-ARB-NOQUERY-1。静态推导本身不当作动态通过；动态原件核对见“动态复核与原件对账”与各候选 evidence。

### LoadUnitS0/NewLoadUnit.scala

审阅范围覆盖 LoadUnitS0 定义 L44-L502：IO 端口 L50-L94；源列表与优先级注释 L96-L122；unalignTail/replay/fastReplay/replayLo/prefetch/scalarIssue 合成 L125-L224；arbiter/pipeIn/pipeOut L226-L234,L387-L394；TLB 与 align 检查 L243-L324；DCache/forward/bypass/wakeup L326-L385；IO 赋值与 perf/断言 L396-L494。该文件作为同源 Chisel 参考，用于核对生成 RTL 的字段来源与裁剪边界，不是启动时提供的独立需求合同，不作为 confirmed 依据。

与生成 RTL 的差异登记为候选：Scala pipeOut 的 valid 保持与 pipeOut.ready 反压语义在生成 top 中缺失（S-SCALA-PIPEOUT-1）；prefetchReq/fastReplayCanAccept/replacementUpdated/pfSource/debugInfo/pipeOut.ready 等端口缺失（S-SCALA-PORTS-1）；replayStall 的 isAfter 与 RTL ringGreater 公式待确认（S-SCALA-ORDER-1）；isScalar 与 instrType[0] 等价性待确认（S-SCALA-WAKEUP-1）；isNCReplay/isMMIOReplay 定义待确认（S-SCALA-BYPASS-1）；XSError/assert 未保留（S-SCALA-ASSERT-1）。此外编码常量（TlbCmd、MemoryOpConstants、DCACHE_PREFETCH_SOURCE、LOAD_SOURCE、LSUOpType、PrefetchType/PrefetchCoh、InstrType、AccessType 判定）在本工作区没有定义文件，对应候选保持 unconfirmed 与 next_action，不按 RTL 字面值反推需求。

## 动态复核与原件对账

本轮复用当前签名全量 `results/20261226T055627Z-e388cd92`（selection targets=["tests"]，44/44 PASS：23 个 active 场景、3 个基础 API、18 个 selftest；receipt 签名 `6064edb0ebf4da9387fa9ec4edab8f257d1a59c31859595b8c1cc06e21f3e669`）核对候选触发条件是否已在真实 DUT 上观测，不新增临时测试，不制造 FAIL、波形或 Bug 报告。逐项证据与节点见上方各候选 evidence；动态观察只确认“当前 RTL 在该合法端口输入下的行为”，不把 inferred 或 design__load-s0.md 摘要升级为独立正常性依据。

- 跨 lane 与编码/抑制：`tests/test_scenario_implementation.py::test_scenario_s_tlb_req`、`test_scenario_s_tlb_fields` 构造 fastReplay+ldin 同拍并观测 tlbReq 的 vaddr/fullva 跨 lane 组合；`test_scenario_s_dcache_req`、`test_scenario_s_dcache_fields` 覆盖 prefetch_i/prefetch_r/uncacheReplay 抑制与 cmd/instrtype；以上均 PASS。
- ldin 合成与操作码：`test_scenario_s_lane_ldin_addr` 覆盖 imm/src_0 高位与 50/64 位进位边界；`test_scenario_s_lane_ldin_op` 覆盖 fuOpType=0..15 与 vaddr[3:0]=0..15 的 size/mask/instrtype/pft/noQuery；`test_scenario_s_lrqalloc`、`test_scenario_s_wakeup` 覆盖 prefetch/scalar 分类与 need；以上均 PASS。
- forward/bypass 与生命周期：`test_scenario_s_fwd_sqsb` 在 ready=0 多拍观测 sqSbForwardReq.valid=1 且 pipeOut.valid=0；`test_scenario_s_fwd_replay` 覆盖 uncache/nc/forward 与 bypass 分类；`test_scenario_s_clk_reset`、`test_scenario_s_reg_pipeout`、`test_scenario_s_perf` 覆盖复位、pipeOut 有效相位与 perf 两拍延迟；以上均 PASS。
- 对齐/128/仲裁/顺序：`test_scenario_s_align_matrix`、`test_scenario_s_align_cross`、`test_scenario_s_128_is128` 覆盖 size×偏移、upBound/crossBank 与反压拍 unalignTail；`test_scenario_s_arb_prio`、`test_scenario_s_arb_ready`、`test_scenario_s_lane_fields`、`test_scenario_s_lane_entr` 覆盖全部合法 lane 子集、ready 位图、paddr/noQuery/exceptionVec/entrance 逐字段比较；`test_scenario_s_order_split`、`test_scenario_s_order_young` 覆盖 flag×value 回绕年龄比较；以上均 PASS。

上述运行证明候选触发行为可观察且与当前推断 oracle 一致，但 oracle 来源仍为 inferred，缺的是 owner 批准的独立合同；因此除已按规格排除或出域承接者外，不改变 unconfirmed 状态。因没有真实 FAIL node，本阶段没有候选达到 `rtl` 条件，也未调用 WaveInfo 伪造根因窗口。

## 候选与后续实验

当前处置：`ruled-out` 4 项（S-LOAD-ALIGN-PREC-1、S-LOAD-IS128-1、S-ARB-PADDR-1、S-ARB-NOQUERY-1，均有静态展开与实际运行原件反证）；`out-of-domain` 2 项（S-SCALA-PIPEOUT-1、S-SCALA-PORTS-1，因生成 top 无对应端口，承接给上层/生成流程，残余登记在 OBS-13/S-OBS-PORT-DOMAIN）；其余 16 项保持 `unconfirmed`，无 `rtl` 确认项。后续实验按优先级安排：

1. 先请 owner 提供独立合同/定义：LSUOpType/InstrType/AccessType 与 PrefetchType/PrefetchCoh 编码、LoadEntrance 常量、TlbCmd 与 MemoryOpConstants/DCACHE_PREFETCH_SOURCE/LOAD_SOURCE、isAfter 与 ring 年龄语义、reset 对数据/perf 寄存器的语义、上游合法域（imm[63:12]、src_0[63:50]、同拍 replay+ldin、fastReplay 与低优先级同拍）以及各消费者对 valid=0 载荷、forward 握手与异常位的约定。
2. 在合同确认后构造可区分合法事务做定向对照：fastReplay+replayLo 与 fastReplay+ldin 的 TLB 字段一致性及独立期望；sqSbForwardReq 在 ready=0 多拍下的接受/重复前递判定；ldin 高位地址、size×vaddr[3:0] 全组合 mask 与奇数 fuOpType 分类；prefetch_i/prefetch_w/scalar/uncache 的 DCache 抑制与编码常量核对；reset 同沿 pipeIn_valid=1 后的数据/perf 语义；flag/value 回绕的 replay 年龄判定；以及 owner 确认的生成裁剪/断言保留范围。
3. 任何后续动态验证按 guide_doc/ut_waveform.md 记录真实 run、精确 nodeid 与原始波形；只有出现违反已确认 requirement 的真实 FAIL 才可将候选改为 `rtl` 并登记 requirement/run/nodeids/waveform_evidence；在此之前保持 unconfirmed 与已列出的适用边界，不能把静态疑点写成 rtl 缺陷或 PASS。
