
# InstrUncacheBuffer static_review

## 逐源与待确认事项

本文件在静态阶段逐源审阅 6 个真实 RTL 源文件与设计/验证规格后，于静态候选动态验证阶段逐项复核 7 个候选。动态证据统一复用已签名全量运行 `ut_project/results/20261225T120711Z-ea812129`（`receipt.json` 记录 full_selection=true、seed=121836；`cases.json` 36/36 PASS；`functional-coverage.json` coverage=100.0、covered=true），未重复全量仿真。该全量没有失败节点且未产出波形原件（`receipt.json` waveforms={}，`cases.json` 各 native 用例记录 `Native DUT produced no waveform; check trace build and registration before simulation`），因此没有任何候选标为 `rtl`，也不引用波形根因证据。逐项复核结果：S-D-READY-1 有静态不可达推导与每拍动态断言反证，标为 `ruled-out`（范围限当前顶层 deq_ready=1 配置）；其余 6 项保留 `unconfirmed` 并写明缺失证据与下一实验；S-RAM-INIT-1 中“本环境在 valid=0 误采样/掩盖差异”的部分已由合法采样证据排除，但无效周期 payload 保证仍属未证明。

```yaml
kind: static_review
dut: "InstrUncacheBuffer"
candidates:
- id: S-OBS-1
  source: InstrUncacheBuffer/InstrUncacheBuffer.sv
  line: 101
  hypothesis: A 通道内部 133 位条目的 opcode/size/source/mask/data 与 D 通道 76 位条目的 opcode/param/size/sink 在顶层未导出（标为 unused），若上层消费者依赖这些字段，当前顶层端口无法动态观察其透传正确性，可能掩盖裁剪或错接。
  status: unconfirmed
  evidence: '当前生成顶层 InstrUncacheBuffer.sv L101/L103/L104/L108/L109 与 L151-L153/L155 仍将这些 deq_bits 标为 unused，顶层无对应输出端口；规格 O-A-OPCODE/SIZE/SOURCE/MASK/DATA
    与 O-D-OPCODE/PARAM/SIZE/SINK 登记为观察缺口，验证规格 S-A-FIELDS-INTERNAL/S-D-FIELDS-INTERNAL 保持 deferred。全量运行 results/20261225T120711Z-ea812129（36/36
    PASS，functional-coverage.json coverage=100.0 covered=true，seed=121836）中 test_api_a_order_fields_and_pointer_wrap 与 test_api_d_order_fields_ready_and_pointer_wrap
    仅比较导出字段，合法顶层刺激无法观察内部字段；无失败节点、无波形原件（cases.json 记录 waveform_errors: Native DUT produced no waveform; check trace build and
    registration before simulation）。缺失证据：上层消费者合同或父级/绑定层观察路径。下一实验：取得消费者合同证明字段不需要，或在父级/绑定路径增加可读观察后逐位核对；当前不能声称内部字段动态透传已验证。'
- id: S-SCALA-PARAM-1
  source: InstrUncacheBuffer/MemBlock.scala
  line: 283
  hypothesis: MemBlock.scala 仅显式覆盖 out.a.bits 的 data/mask/opcode/size/source，未覆盖 param 与 corrupt；若上游 TL bundle 的 in.a.bits.param/corrupt
    非零，Scala 层可能将其透传，与规格 R-A-FIELDS 要求的 param=3'b000、corrupt=0 不一致。
  status: unconfirmed
  evidence: 当前生成 RTL InstrUncacheBuffer.sv L62/L70 将 A 入队 param 固定为 3'h0、corrupt 固定为 1'h0；全量 results/20261225T120711Z-ea812129（36/36
    PASS，seed=121836）中 test_api_minimal_a_and_d_transactions、test_api_a_order_fields_and_pointer_wrap、test_api_a_backpressure_full_boundary_and_stability、test_api_a_single_cycle_hold_then_delivery
    与复位恢复用例均在每次 A 交付由独立 scoreboard 比较 param=0/corrupt=0（transactions.py AExpectation L60-70）且通过，未观察到当前顶层常量偏差。但当前顶层无 A param/corrupt
    输入端口，动态无法驱动上游非零值；MemBlock.scala L283-287 是否应显式置 0 及上游 bundle 透传意图仍缺设计 owner 确认（无独立合同）。缺失证据：字段覆盖合同/设计 owner 确认，及重新生成或父级非零上游路径的对照。下一实验：确认
    MemBlock.scala 覆盖意图；若需验证非零上游，须在父级/重新生成构建中提供合法输入路径后核对。当前 top 动态证据只覆盖常量输出，不能排除源码意图/重生成风险。
- id: S-RESET-1
  source: InstrUncacheBuffer/Queue2_TLBundleA_11.sv
  line: 84
  hypothesis: 异步复位直接清空 enq_ptr_value/deq_ptr_value/maybe_full，使队列中已接受未交付的条目被取消且不可恢复；若上层合同要求复位保留在途条目，则构成行为差异。
  status: unconfirmed
  evidence: 全量 results/20261225T120711Z-ea812129（36/36 PASS，seed=121836）中 test_api_reset_state_and_post_reset_recovery（2 项
    A + 2 项 D 在途复位）与 test_api_reset_with_full_a_queue_and_recovery（4 项 A + 1 项 D 在途复位）均由 checker 在 reset 生效时清空独立预期并核对 reset
    期间控制为 auto_out_a_valid=0/auto_in_d_valid=0/auto_in_a_ready=1/auto_out_d_ready=1，观察到在途项计入 cancelled、outstanding=0，复位后新
    A/D 事务按序交付且未出现旧 valid（若出现无预期交付 checker 会报错）。这动态确认了当前 RTL 的取消行为，但 R-RESET-CANCEL 仍为 open（验证规格 S-RESET-CANCEL deferred），缺少独立取消/保留合同与复位生效沿约定，不能判定取消是否符合上层要求。缺失证据：独立复位取消/保留合同及生效沿。下一实验：设计
    owner 确认语义后，用已有在途复位对照补做取消/保留判定与生效沿核对；当前不标 rtl/PASS。
- id: S-RESET-2
  source: InstrUncacheBuffer/Queue2_TLBundleA_11.sv
  line: 82
  hypothesis: do_enq = ~full & io_enq_valid 未用 reset 门控；复位保持期间若 io_enq_valid=1，ram_ext 的 W0_en=do_enq=1 仍会在 posedge clock
    写 Memory[0]，复位期间 RAM 内容被改变，可能影响无效周期 payload 或复位后首项。
  status: unconfirmed
  evidence: 静态路径仍成立：Queue2_TLBundleA_11.sv L82/L130 与 ram_2x133.sv L72-75 显示 reset=1 且 enq_valid=1 时 W0_en 可写 Memory[0]（D
    通道同构）。全量 results/20261225T120711Z-ea812129（36/36 PASS，seed=121836）中 env.reset() 会先取消 pending offers（env/__init__.py L194-228），A/D
    driver 在复位期间保持 idle valid=0（driver.py L43/L73），因此现有用例未在 reset=1 时驱动 enq_valid=1，未动态覆盖该写入条件；复位期间 payload 保证 O-B-RESET-PAYLOAD
    仍为未证明，且全量无波形原件（cases.json waveform_errors）。缺失证据：复位期间合法 valid=1 刺激、独立 payload 合同与 RAM 写/复位后首项观察。下一实验：在取得 payload 合同后补充合法复位期间
    valid 驱动并观察复位后首个有效事务与 RAM 写行为（如需内部 RAM 观察先修复 trace/waveform 登记）；不以无效周期 payload 判错。
- id: S-A-READY-1
  source: InstrUncacheBuffer/Queue2_TLBundleA_11.sv
  line: 144
  hypothesis: auto_in_a_ready 仅由首级 full 决定（不组合依赖下游 auto_out_a_ready）；当首级满而第二级同拍出队释放槽位时 ready 仍为 0，可能使上游观察到的有效容量/吞吐低于推断容量 4
    或与 ready 恢复拍数推断不符。
  status: unconfirmed
  evidence: 静态 ready=~full 仍成立（Queue2_TLBundleA_11.sv L81/L144；顶层 InstrUncacheBuffer.sv L59/L71）。全量 results/20261225T120711Z-ea812129（36/36
    PASS，seed=121836）中 test_api_a_backpressure_full_boundary_and_stability 在 auto_out_a_ready=0 下接受 4 项、第 5 项保持 pending 被拒，释放后
    4 项按序交付（checker.py L338-352 在 4 项在途时要求 ready=0、0 项时要求 ready=1，且禁止 >4 在途）；test_api_a_order_fields_and_pointer_wrap 连续 8
    项全部接受/交付且 wait_cycles=0、delivery_count>4；test_api_a_single_cycle_hold_then_delivery 观察到 wait_cycles=1/latency_cycles=3。上述动态证据未观察到容量低于
    4 或吞吐/交付退化；但现有用例未逐拍断言满状态释放后 auto_in_a_ready 的精确恢复拍数（规格 R-A-BACKPRESSURE 的 2 拍为 inferred），全量无波形原件（cases.json waveform_errors），故
    ready 恢复拍数是否与推断一致仍缺直接动态观察。缺失证据：满背压释放后逐拍 auto_in_a_ready 与独立 2 拍预期对账。下一实验：补充定向用例或修复波形采集后在释放窗口逐拍测量 auto_in_a_ready 恢复时序并比较独立预期；容量
    4 结论已有上述 run/nodeid 反证，不外推为其他时序全部成立。
- id: S-D-READY-1
  source: InstrUncacheBuffer/Queue2_TLBundleD_12.sv
  line: 138
  hypothesis: D 第二级队列 io_deq_ready 恒为 1，静态推导 full 不可达、auto_out_d_ready 应恒 1；但 full 判定依赖 1 位指针与 maybe_full 的同拍更新，若存在未覆盖的同拍
    enq/deq 或复位释放时序窗口，可能产生背压。
  status: ruled-out
  evidence: 反证针对当前生成顶层（InstrUncacheBuffer.sv L149 将 nodeIn_d_q_1.io_deq_ready 硬连 1'h1）的假设范围：静态状态分析显示第二级在 reset 后 empty 态（ptr_match=1,
    maybe_full=0），唯一使 maybe_full=1 的 do_enq!=do_deq 条件只在 empty 态发生 do_enq=1/do_deq=0 并同时翻转 enq_ptr 使 ptr_match=0；非空态 deq_ready=1
    恒有 do_deq=1，同拍 do_enq==do_deq 只同时翻转两指针保持 ptr_match=0，故 full=ptr_match&maybe_full 不可达、io_enq_ready=~full 恒 1。动态上，全量 results/20261225T120711Z-ea812129（36/36
    PASS，seed=121836）的 checker 在每拍（checker.py L325-332）及 reset 期间（L237-252）断言 auto_out_d_ready==1；test_api_d_order_fields_ready_and_pointer_wrap
    连续 8 项背靠背突发（accept_run>=3、delivery_count>2、latency_cycles==2）全部接受/交付，test_api_reset_state_and_post_reset_recovery 与 test_api_reset_with_full_a_queue_and_recovery
    覆盖复位释放，test_api_channel_independence_modes 覆盖并发 D 流，均无 d_ready=0 或背压失败。反证范围仅限当前顶层 deq_ready=1 配置与已覆盖合法流；若未来改变 deq_ready
    连线或顶层配置，本结论不适用，需重新验证。
- id: S-RAM-INIT-1
  source: InstrUncacheBuffer/ram_2x133.sv
  line: 71
  hypothesis: ram_2x133/ram_2x76 的 Memory 无复位且 R0_data 组合读出，空队列或复位后无效周期顶层 payload 可能为 X 或旧值；若消费者或比较器在 valid=0 时采样，可能误判或掩盖字段差异。
  status: unconfirmed
  evidence: 静态仍显示 Memory 无 reset 分支（ram_2x133.sv L71-75/L90，ram_2x76 同构）。动态方面，全量 results/20261225T120711Z-ea812129（36/36 PASS，seed=121836）中
    monitor.py L17-22 在每个 DriveStable 采样全部通道并对非零 x_mask 报错，本次运行未出现 X 采样失败（但 Verilator 为二态仿真，不能据此证明四态 X 行为）；checker 仅在真实交付有效沿比较
    payload（checker.py L408-438 只在 a_out_valid=1 检查/保持，L463-527 交付时比较 A，D 在 auto_in_d_valid=1 交付时比较），不比较 valid=0 的 payload，且
    test_checker_same_cycle_all_channels_and_legal_sampling PASS 验证了合法采样，因此本环境比较器在 valid=0 误采样/掩盖差异这一部分已被当前环境证据排除。但设计侧无效周期
    payload 的旧值/未初始化行为与保证仍未被独立合同定义（O-B-RESET-PAYLOAD 未证明），本次也未记录无效周期 payload 数值（无波形原件，cases.json waveform_errors）。缺失证据：独立
    payload 合同及四态/旧值观察。下一实验：取得 payload 合同后，在四态仿真或修复波形采集后记录空队列/复位后无效周期 payload，仅在合同定义时新增比较；不得把无效周期 payload 当作错误或正确性依据。
sources:
- path: InstrUncacheBuffer/InstrUncacheBuffer.sv
  review: 逐行核对顶层端口方向/位宽、两级 A 队列（nodeOut_a_q→nodeOut_a_q_1）与两级 D 队列（nodeIn_d_q→nodeIn_d_q_1）连线、常量覆盖（opcode=4'h4/param=3'h0/size=2'h3/source=1'h0/mask=8'hFF/data=64'h0/corrupt=1'h0）以及未导出字段。A/D
    队列 deq/enq 握手串联与 auto_in_a_ready/auto_out_d_ready/auto_out_a_valid/auto_in_d_valid 映射一致；D 第二级 io_deq_ready 硬连 1'h1，无 auto_in_d_ready
    端口。地址 48、data 64、param 3、D opcode 4/param 2/size 2 等位宽与队列端口匹配；未发现错接或位宽裁剪，但 A 的 opcode/size/source/mask/data 与 D 的 opcode/param/size/sink
    输出标为 unused，构成观察缺口（候选 S-OBS-1）。
- path: InstrUncacheBuffer/Queue2_TLBundleA_11.sv
  review: 逐项检查 1 位 enq_ptr_value/deq_ptr_value、maybe_full、ptr_match/empty/full、do_enq=~full&io_enq_valid、do_deq=io_deq_ready&~empty
    与异步高有效复位（L84-98）：复位清三寄存器；1 位指针减 1 等价翻转；同拍 do_enq==do_deq 时 maybe_full 保持，边界/满空语义自洽。RAM 打包 133 位拼接顺序与 L146-155 解码位段（opcode[132:129]、param[128:126]、size[125:124]、source[123]、address[122:75]、NC[74]、MM[73]、mask[72:65]、data[64:1]、corrupt[0]）一致，总宽
    133 无重叠。do_enq 未受 reset 门控导致复位期间可写 RAM（候选 S-RESET-2）；复位取消在途条目语义未定（候选 S-RESET-1）；ready 仅依赖首级 full（候选 S-A-READY-1）。
- path: InstrUncacheBuffer/Queue2_TLBundleD_12.sv
  review: 逐项检查与 A 模板相同的 1 位指针、empty/full/maybe_full、do_enq/do_deq 与异步复位（L72-94）；RAM 打包 76 位拼接与 L140-147 解码（opcode[75:72]、param[71:70]、size[69:68]、source[67]、sink[66]、denied[65]、data[64:1]、corrupt[0]）一致，总宽
    76 无重叠。顶层 L149 将第二级 io_deq_ready 固定为 1'h1，静态推导 full 在可达状态不可达、io_enq_ready 恒 1；但该结论依赖同拍 enq/deq 与 maybe_full 更新，留待动态确认（候选
    S-D-READY-1）。复位取消语义与 do_enq 未门控问题同 A 模板。
- path: InstrUncacheBuffer/ram_2x133.sv
  review: 检查 2 项×133 位寄存器阵列：仅在 posedge W0_clk 且 W0_en 时写 Memory[W0_addr]，读为组合 assign R0_data=Memory[R0_addr]，R0_en/R0_clk
    未使用；无复位分支，Memory 只在 RANDOMIZE_MEM_INIT 下初始化。地址 1 位对应 2 项，位宽 133 与队列打包一致。无复位导致空队列/复位期间无效周期 payload 未定义，属于观察缺口（候选 S-RAM-INIT-1
    与规格 O-B-RESET-PAYLOAD）；在有效事务路径上首项入队会先写 Memory[0] 再置 valid。
- path: InstrUncacheBuffer/ram_2x76.sv
  review: 检查 2 项×76 位寄存器阵列：posedge W0_clk 且 W0_en 时写 Memory[W0_addr]，组合读 Memory[R0_addr]，无复位分支，仅 RANDOMIZE_MEM_INIT 时初始化。地址
    1 位、位宽 76 与 D 队列打包一致。无复位导致无效周期 payload 未定义，与 ram_2x133 同一观察缺口；有效路径由入队写覆盖。
- path: InstrUncacheBuffer/MemBlock.scala
  review: 核对 L271-290 InstrUncacheBuffer LazyModule：TLBufferNode 使用五个 BufferParams.default，L278-279 对 A 通道施加两级 BufferParams.default(in.a)
    缓冲、对 D 通道施加两级 BufferParams.default(out.d) 缓冲，与生成 RTL 四个 Queue2 实例及 L272-290 切分一致。L283-287 显式覆盖 out.a.bits 的 data=0、mask=Fill(MmioBusBytes,1)、opcode=4、size=log2Ceil(MmioBusBytes)、source=0；未显式覆盖
    param 与 corrupt，与规格推断的常量 0 关系存在源码层疑点（候选 S-SCALA-PARAM-1）。MmioBusBytes 具体值未在本文件定义，size=3/mask=8'hFF 由生成 RTL 反推。
```

## 后续实验

1. S-A-READY-1：在满背压释放窗口逐拍测量 auto_in_a_ready 恢复拍数并与独立推断的 2 拍预期对账；现有全量已确认容量 4、第 5 项拒绝、8 项连续流无 wait_cycles，但未断言恢复拍数且无波形原件。
2. S-RESET-1 / S-RESET-2 / S-RAM-INIT-1：需设计 owner 提供 R-RESET-CANCEL 与 O-B-RESET-PAYLOAD 独立合同；确认后补做复位期间合法 valid=1 驱动、RAM 写与复位后首项观察；无效周期 payload 若需数值观察，先修复 trace/waveform 登记或在四态仿真中记录，不把无效周期 payload 判错。
3. S-OBS-1：保持观察缺口；需上层消费者合同或父级/绑定层观察路径，取得后逐位核对 A opcode/size/source/mask/data 与 D opcode/param/size/sink；当前合法顶层刺激无法观察。
4. S-SCALA-PARAM-1：当前生成顶层动态确认 A param/corrupt 常量 0；需设计 owner 确认 MemBlock.scala L283-287 覆盖意图，若需验证非零上游须在父级/重新生成构建中提供合法输入路径后核对。
5. S-D-READY-1：已按当前顶层 deq_ready=1 配置反证并标为 ruled-out；若未来更改 deq_ready 连线或顶层配置，需重新验证。
