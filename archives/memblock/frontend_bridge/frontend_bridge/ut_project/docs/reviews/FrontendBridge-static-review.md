
# FrontendBridge static_review

本文件记录对 `UTProject(action="inspect")` 列出的 17 份已盘点来源的静态逐源审阅（16 份 Verilator RTL 闭包文件 + `MemBlock.scala`）。审阅检查控制、状态、位宽、时序与连接关系；后续动态复核对照了当前签名全量运行 `results/20261225T143850Z-0ae52e38`（33/33 PASS）与 `docs/spec/design/FrontendBridge.md`、`docs/spec/verification/FrontendBridge.md` 的现有要求和 OBS 清单。当前候选分类为：3 项 `unconfirmed`（S-Q2-RESET-1、S-ICC-A-PARAM-CORRUPT-1、S-IU-A-FIXED-UNEXPORTED-1）、1 项 `ruled-out`（S-Q2-FULL-THROUGHPUT-1）、2 项 `out-of-domain`（S-IC-IND-READY-1、S-IU-IND-READY-1）；无 `rtl` 根因结论。该全量用例中 `waveform_errors` 记录无原生波形，因此本文件不提供 `waveform_evidence`，也不将任何候选标为 `rtl`。独立 TL/复位/消费者合同仍为 inferred/open。

## 动态复核结论与后续实验

- S-Q2-RESET-1（unconfirmed）：RTL 机制成立（`Queue2_TLBundleA_7.sv:82,84-98,144`），但复位期间 valid 的合法性与取消语义由 open 的 FBR-INT-04 决定；现有全量用例都在 reset 释放后才拉高 in_a_valid（复位期间为 0），未覆盖条件；非签名探针 `results/_reset_probe.json` 亦未拉高 valid。缺失独立 reset 合同；下一实验为合同确认后在真实原生 DUT 上施加 reset=1 且 in_a_valid=1 的定向对照并核对释放后账本。
- S-Q2-FULL-THROUGHPUT-1（ruled-out）：满时 `io_enq_ready=0` 与 FBR-INT-06 的推断要求（满时输入 ready=0、不接收新条目）一致；当前全量 `test_api_capacity_a_submit_and_recovery`、`test_api_capacity_d_icachectrl_submit_and_recovery`、`test_api_same_cycle_accept_and_deliver` 已验证满 4 项拒绝第 5 项、恢复 ready 后接受并按序交付全部 5 项；未发现要求满同拍 deq+enq 的已确认吞吐合同。若设计 owner 后续确认该合同，应重开候选并补定向实验。
- S-IC-IND-READY-1 / S-IU-IND-READY-1（out-of-domain）：顶层无 in_d_ready 端口且内部第二级 io_deq_ready=1'h1，DUT 端口域内无法驱动“消费者不可接收”条件；是否允许消费者反压属上层消费者/MemBlock 集成合同，按设计规格责任边界出域，OBS-IC-IN-D-READY / OBS-IU-IN-D-READY 保留未证明。当前全量 `test_api_d_no_ready_paths_every_cycle` 与 `test_d_burst_order_all_paths` 只验证每拍可采样消费者前提下的实际交付，不声称支持反压。
- S-ICC-A-PARAM-CORRUPT-1 / S-IU-A-FIXED-UNEXPORTED-1（unconfirmed）：这些字段在顶层无导出观察点，现有全量 `test_api_a_field_mapping_all_paths` / `test_api_fixed_fields_instr_uncache_a` 只能比较已导出的 A 字段及 InstrUncache A 的 param/corrupt；缺失独立消费者合同、可导出观察点及 `MmioBusBytes`/`HasInstrUncacheConst` 常量来源。下一实验：取得合同/定义并补导出观察后，以独立 expected 建立字段比较；在此之前保持 unconfirmed。
- 本轮通过 RunToffee 取得当前签名全量运行 `results/20261225T143850Z-0ae52e38`（33/33 PASS），未新增专门定向用例；该全量覆盖了可用的合法场景，余下候选缺独立要求/观察路径，不能靠当前合法输入与现有原件区分，不将静态表象升级为 rtl。

```yaml
kind: static_review
dut: "FrontendBridge"
candidates:
- id: S-Q2-RESET-1
  source: FrontendBridge/Queue2_TLBundleA_7.sv
  line: 144
  hypothesis: 复位为高有效异步并清除指针与 maybe_full 后 full=0，io_enq_ready=~full 在复位期间恒为 1；若复位期间 io_enq_valid=1，do_enq=~full&io_enq_valid
    在 posedge clock 写 RAM，但复位分支不推进 enq_ptr，释放后 empty=1，看似完成握手的请求会不可见地丢失。
  status: unconfirmed
  evidence: 逐项复核：RTL 逻辑（Queue2_TLBundleA_7.sv:82,84-98,144）确实会在 reset=1 且 io_enq_valid=1 时给出 ready=1 并置 do_enq，而 reset 分支不更新
    enq_ptr，释放后 empty=1；合法可达性取决于尚未确认的复位合同 FBR-INT-04（open：未定义复位期间上游 valid 义务、取消生效沿与在途条目终态），不能把该条件当作合法在途请求。现有签名全量 run=results/20261225T143850Z-0ae52e38（33/33
    PASS）中全部用例仅先 env.reset() 且复位期间 in_a_valid=0，未覆盖 reset=1 同拍 valid=1；非签名探针 results/_reset_probe.json 亦未拉高 in_a_valid。该全量
    cases.json 的 waveform_errors 记录无原生波形，无法形成 waveform_evidence。缺失证据：独立 reset 合同及复位期间 valid 是否合法的判据。下一实验：取得 FBR-INT-04 独立合同后，用真实原生
    DUT 定向施加 reset=1 且 in_a_valid=1（三路 A/D 分开），观察释放后账本与端口；若合同要求复位取消在途则须比较接受语义。当前不能标 rtl 或 ruled-out。
- id: S-Q2-FULL-THROUGHPUT-1
  source: FrontendBridge/Queue2_TLBundleA_7.sv
  line: 82
  hypothesis: 满状态且同拍 io_deq_ready=1 时 io_enq_ready=~full 仍为 0、do_enq=0，满队列不能在同拍出队时接受新入队，可能比满吞吐合同多停顿 1 拍。
  status: ruled-out
  evidence: '反证（对当前 FBR-INT-06 inferred 要求范围）：FBR-INT-06 明确要求满时输入 ready=0、不接收新条目，故满状态同拍不接收入队属于规格行为而非违约；不存在已确认的“满吞吐合同”要求在满同拍
    deq+enq。现有签名全量 run=results/20261225T143850Z-0ae52e38（33/33 PASS）的 nodeids: tests/test_api_basic.py::test_api_capacity_a_submit_and_recovery
    与 tests/test_api_basic.py::test_api_capacity_d_icachectrl_submit_and_recovery 已真实执行：满 4 项时第 5 项不被接受（outstanding 保持 4、accepted=false），恢复下游
    ready 后第 5 项被接受且 5 项按序交付、账本结清；tests/test_api_basic.py::test_api_same_cycle_accept_and_deliver 验证未满同拍入/出可以发生。静态 RTL line
    82/144 亦与 ~full 完全一致。适用范围：仅排除当前推断要求下的“缺陷/违约”假设，不宣称存在更高吞吐保证；若设计 owner 后续确认需要满同拍 deq+enq 的独立吞吐合同，应重开并增加满+同拍 deq+enq 的定向对照。'
- id: S-IC-IND-READY-1
  source: FrontendBridge/ICacheBuffer.sv
  line: 153
  hypothesis: ICache D 输出通路没有 auto_in_d_ready 端口且第二级 nodeIn_d_q_1.io_deq_ready 恒 1'h1，若上层消费者不能在 in_d_valid=1 的每拍接收 payload，响应会被静默消费/覆盖且顶层无法观察反压。
  status: out-of-domain
  evidence: 复核依据：源 ICacheBuffer.sv:140-163 确认 nodeIn_d_q_1.io_deq_ready=1'h1 且顶层无 in_d_ready 端口；DUT 端口域内不存在可驱动“消费者不可接收”的输入，该条件由上层消费者行为决定。设计规格责任边界将下游集成/消费者合同列为出域，OBS-IC-IN-D-READY
    明确保留“反压能力未证明”，关闭条件为上层消费者合同确认恒接受或补端口。承接范围：上层消费者/MemBlock 集成验证；本层不宣称支持反压。现有签名全量 run=results/20261225T143850Z-0ae52e38 中
    tests/test_api_basic.py::test_api_d_no_ready_paths_every_cycle 与 tests/test_scenario_templates.py::test_d_burst_order_all_paths
    PASS，仅说明在每拍可采样的消费者前提下的实际交付，不构成对不可接收消费者的验证。下一实验/承接：由上层提供消费者恒接受合同；若需反压，须补 ready 端口后在本层重验。
- id: S-IU-IND-READY-1
  source: FrontendBridge/InstrUncacheBuffer.sv
  line: 149
  hypothesis: InstrUncache D 输出通路没有 auto_in_d_ready 端口且第二级 nodeIn_d_q_1.io_deq_ready 恒 1'h1，若上层消费者不能在 in_d_valid=1 的每拍接收 payload，响应会被静默消费/覆盖且顶层无法观察反压。
  status: out-of-domain
  evidence: 复核依据：源 InstrUncacheBuffer.sv:136-159 确认 nodeIn_d_q_1.io_deq_ready=1'h1 且顶层无 in_d_ready 端口；DUT 端口域内不存在可驱动“消费者不可接收”的输入，该条件由上层消费者行为决定。设计规格责任边界将下游集成/消费者合同列为出域，OBS-IU-IN-D-READY
    明确保留“反压能力未证明”，关闭条件为上层消费者合同确认恒接受或补端口。承接范围：上层消费者/MemBlock 集成验证；本层不宣称支持反压。现有签名全量 run=results/20261225T143850Z-0ae52e38 中
    tests/test_api_basic.py::test_api_d_no_ready_paths_every_cycle 与 tests/test_scenario_templates.py::test_d_burst_order_all_paths
    PASS，仅说明在每拍可采样的消费者前提下的实际交付，不构成对不可接收消费者的验证。下一实验/承接：由上层提供消费者恒接受合同；若需反压，须补 ready 端口后在本层重验。
- id: S-ICC-A-PARAM-CORRUPT-1
  source: FrontendBridge/ICacheCtrlBuffer.sv
  line: 67
  hypothesis: ICacheCtrl A 入队携带 param 与 corrupt，但顶层 out_a 未导出这两个字段且 RTL 未固定其值，若消费者依赖 A 通道 param/corrupt，顶层无观察路径可建立正确性。
  status: unconfirmed
  evidence: 复核依据：ICacheCtrlBuffer.sv:67,73 将 auto_in_a_bits_param/corrupt 透传入队，末级 nodeOut_a_q_1 的 _nodeOut_a_q_io_deq_bits_param
    与 corrupt 在 :101,:107 标注 unused，顶层无对应 out_a 端口；设计规格 OBS-ICCA-PARAM/CORRUPT 保持未证明，关闭条件为取得消费者合同或补导出点。现有签名全量 run=results/20261225T143850Z-0ae52e38（33/33
    PASS）中 tests/test_api_basic.py::test_api_a_field_mapping_all_paths 等仅比较顶层导出的 opcode/size/source/address/mask/data，无法观察或比较
    param/corrupt；因此该假设既不能由当前顶层原件确认，也没有反证其实际内部值正确。缺失证据：独立消费者合同与可观察的导出/探针路径（不得读 DUT 内部 RAM 作为独立 expected）。下一实验：取得消费者对 A param/corrupt
    的要求后，在顶层补导出观察点或以独立参考路径复核，并增加含 param/corrupt 变化的合法 A 事务对照；在此之前保持 unconfirmed。
- id: S-IU-A-FIXED-UNEXPORTED-1
  source: FrontendBridge/InstrUncacheBuffer.sv
  line: 61
  hypothesis: InstrUncache A 入队固定 opcode=4'h4/param=3'h0/size=2'h3/source=1'h0/mask=8'hFF/data=64'h0/corrupt=1'h0，但 out_a
    仅导出 param/corrupt，其余固定字段不可从顶层观察；若上层消费这些字段，其实际写入与保持未被独立验证。
  status: unconfirmed
  evidence: 复核依据：InstrUncacheBuffer.sv:61-70 在 nodeOut_a_q 入队固定 opcode/param/size/source/mask/data/corrupt，:101,103-104,108-109
    显示 opcode/size/source/mask/data 在末级标记 unused，仅 param/address/NC/MM/corrupt 导出。设计规格 OBS-IUA-OPCODE/SIZE/SOURCE/MASK/DATA
    保持未证明，且 MmioBusBytes/HasInstrUncacheConst 定义不在闭包内（固定值仅 inferred）。现有签名全量 run=results/20261225T143850Z-0ae52e38 中 tests/test_api_basic.py::test_api_fixed_fields_instr_uncache_a
    PASS，仅验证顶层导出的 param=0/corrupt=0 与透传 address/NC/MM；其余固定字段无顶层观察路径，未被比较或反证。缺失证据：独立消费者合同/常量定义及导出观察点。下一实验：取得合同后补导出观察（或明确消费者不消费）并为固定
    opcode/size/source/mask/data 建立独立比较；在此之前保持 unconfirmed。
sources:
- path: FrontendBridge/FrontendBridge.sv
  review: 已逐项核对 204 行：三个子缓冲 icache/icachectrl/instr_uncache 的端口与顶层端口/字段逐位相连，未发现串路、位宽裁剪或悬空必需信号；顶层只导出规格所列字段，ICache A mask/data、ICache
    D param/size/sink、ICacheCtrl A param/corrupt、InstrUncache A opcode/size/source/mask/data、InstrUncache D opcode/param/size/sink
    未导出；固定字段常量在子缓冲内给出。顶层自身无状态/控制逻辑。观察缺口保留 OBS。
- path: FrontendBridge/ICacheBuffer.sv
  review: 核对 A/D 两路各两条串联 Queue2：A 路 enq 固定 opcode=4'h4/param=0/size=6/user_reqSource=5'h1/mask=FFFFFFFF/data=0/corrupt=0，末级
    deq 的 mask/data 标注 unused，与顶层未导出端口一致；D 路入队透传全部字段，第二级 io_deq_ready=1'h1 且 param/size/sink 未从顶层导出，in_d 无 ready 端口。通道切片与端口宽度核对一致；候选见
    S-IC-IND-READY-1。
- path: FrontendBridge/ICacheCtrlBuffer.sv
  review: 核对 A/D 两路各两条串联 Queue2：A 路透传 opcode/param/size/source/address/mask/data/corrupt 入队，末级仅导出 opcode/size/source/address/mask/data，param/corrupt
    未导出；D 路入队固定 param=2'h0/sink=1'h0/denied=1'h0/corrupt=1'h0，末级导出 opcode/param/size/source/sink/denied/data/corrupt 全部字段，auto_in_d_ready
    接入真实背压；未发现位宽或连接错位。候选见 S-ICC-A-PARAM-CORRUPT-1。
- path: FrontendBridge/InstrUncacheBuffer.sv
  review: 核对 A/D 两路各两条串联 Queue2：A 路入队固定 opcode=4'h4/param=3'h0/size=2'h3/source=1'h0/mask=8'hFF/data=64'h0/corrupt=1'h0，顶层仅导出
    param/address/NC/MM/corrupt，opcode/size/source/mask/data 未导出；D 路第二级 deq_ready=1'h1 且仅导出 source/denied/data/corrupt，opcode/param/size/sink
    未导出。固定/透传字段与设计规格映射一致；候选见 S-IU-IND-READY-1、S-IU-A-FIXED-UNEXPORTED-1。
- path: FrontendBridge/Queue2_TLBundleA_7.sv
  review: 核对 1 位 enq/deq 指针（减 1 在 1 位宽度等价取反）、maybe_full 更新、empty/full、do_enq/do_deq 与高有效异步复位；复位清指针与 maybe_full、不清 RAM；io_enq_ready=~full、io_deq_valid=~empty；358
    位 RAM 打包/解包切片（opcode4/param3/size3/source4/address48/user_alias2/user_reqSource5/mask32/data256/corrupt1=358）逐位一致。候选见
    S-Q2-RESET-1、S-Q2-FULL-THROUGHPUT-1。
- path: FrontendBridge/Queue2_TLBundleA_9.sv
  review: 与 Queue2_TLBundleA_7 同结构的 2 项队列；117 位打包切分 opcode4/param3/size2/source5/address30/mask8/data64/corrupt1=117 位核对一致，指针、maybe_full、复位与握手逻辑无偏离。复位期间
    ready 与满边界同拍读写注意点与 S-Q2-RESET-1、S-Q2-FULL-THROUGHPUT-1 相同（结构一致，未单独列候选）。
- path: FrontendBridge/Queue2_TLBundleA_11.sv
  review: 与 Queue2_TLBundleA_7 同结构的 2 项队列；133 位打包切分 opcode4/param3/size2/source1/address48/NC1/MM1/mask8/data64/corrupt1=133
    位核对一致，指针、maybe_full、复位与握手逻辑无偏离。复位/满边界注意点同 S-Q2-RESET-1、S-Q2-FULL-THROUGHPUT-1。
- path: FrontendBridge/Queue2_TLBundleD_7.sv
  review: 2 项队列；281 位打包切分 opcode4/param2/size3/source4/sink10/denied1/data256/corrupt1=281 位核对一致，指针/maybe_full/复位与握手逻辑与 A
    型队列一致。复位/满边界注意点同 S-Q2-RESET-1、S-Q2-FULL-THROUGHPUT-1。
- path: FrontendBridge/Queue2_TLBundleD_10.sv
  review: 2 项队列；80 位打包切分 opcode4/param2/size2/source5/sink1/denied1/data64/corrupt1=80 位核对一致，控制/状态/时序与其他 Queue2 相同。复位/满边界注意点同
    S-Q2-RESET-1、S-Q2-FULL-THROUGHPUT-1。
- path: FrontendBridge/Queue2_TLBundleD_12.sv
  review: 2 项队列；76 位打包切分 opcode4/param2/size2/source1/sink1/denied1/data64/corrupt1=76 位核对一致，控制/状态/时序与其他 Queue2 相同。复位/满边界注意点同
    S-Q2-RESET-1、S-Q2-FULL-THROUGHPUT-1。
- path: FrontendBridge/ram_2x358.sv
  review: 核对 2 项 RAM：写沿 posedge W0_clk 在 W0_en 时写 Memory[W0_addr]，读为组合 assign R0_data=Memory[R0_addr]（R0_en/R0_clk 不参与功能），无复位；数据宽度
    358 与 Queue2_TLBundleA_7 打包宽度一致。空状态可能读出未初始化/旧值但上层 valid=0，不构成独立候选。
- path: FrontendBridge/ram_2x281.sv
  review: 核对 2 项 RAM：同步写 Memory[W0_addr]、组合读 Memory[R0_addr]，无复位，写使能来自 do_enq；数据宽度 281 与 Queue2_TLBundleD_7 打包宽度一致。无新增控制或候选。
- path: FrontendBridge/ram_2x117.sv
  review: 核对 2 项 RAM：同步写/组合读、无复位，宽度 117 与 Queue2_TLBundleA_9 打包宽度一致；R0_en 恒 1 不参与门控。无新增控制或候选。
- path: FrontendBridge/ram_2x80.sv
  review: 核对 2 项 RAM：同步写/组合读、无复位，宽度 80 与 Queue2_TLBundleD_10 打包宽度一致。无新增控制或候选。
- path: FrontendBridge/ram_2x133.sv
  review: 核对 2 项 RAM：同步写/组合读、无复位，宽度 133 与 Queue2_TLBundleA_11 打包宽度一致。无新增控制或候选。
- path: FrontendBridge/ram_2x76.sv
  review: 核对 2 项 RAM：同步写/组合读、无复位，宽度 76 与 Queue2_TLBundleD_12 打包宽度一致。无新增控制或候选。
- path: FrontendBridge/MemBlock.scala
  review: 已阅读 1-90、180-559 行并检索 267-346 行相关声明：InstrUncacheBuffer 继承 HasInstrUncacheConst，覆盖 out.a.bits.data=0/mask=Fill(MmioBusBytes)/opcode=4/size=log2Ceil(MmioBusBytes)/source=0，不显式覆盖
    param/corrupt/user 位；ICacheBuffer/ICacheCtrlBuffer 仅做两段 BufferParams.default 连接；FrontendBridge 仅例化三路 LazyModule 且 module
    体为空；MemBlockInlined 声明 frontendBridge。MmioBusBytes 与 HasInstrUncacheConst 定义不在闭包内，size=2'h3、mask=8'hFF 与 MmioBusBytes=8
    的推断一致；未发现与生成 RTL 冲突。
```
