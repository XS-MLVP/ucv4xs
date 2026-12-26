
# ICacheCtrlBuffer 静态候选审查

## 审阅范围与动态复核基线

本审查对照 `ut_project/docs/spec/design/ICacheCtrlBuffer.md` 与 `UTProject(action="inspect")` 盘点的 6 份 RTL 源，逐文件检查控制、状态、位宽、时序与并发。设计规格处于 `derive` 模式：仅设计身份与切点来源为 confirmed，全部行为要求（REQ-A-*/REQ-D-*/REQ-RESET/REQ-INDEPENDENCE/REQ-FIELD-*）均为 inferred/open，复位合同（O-3）、字段裁剪切点（O-2）、合法输入域（O-4）与 `BufferParams.default` 参数值（O-1）缺少独立合同。

本阶段（16-static_bug_validation）动态复核使用的当前签名全量为 `results/20261225T122137Z-540e7888`：完整选择 43 PASS、0 FAIL/ERROR/UNCERTAIN/SKIP，功能覆盖 100.0%（5 组均达标）。该全量在上一全量 `results/20261225T121416Z-175f98af`（42 PASS）基础上加入定向复位探针 `tests/test_reset_candidate_probe.py::test_reset_period_valid_handshake_probe`（仅记录复位期间 valid 保持观察，不判 O-3 复位语义正确）。6 个候选均保持 `unconfirmed`：动态观察确认了部分结构事实，但缺少独立合同/外部参数定义，不能改为 `rtl` 或 `ruled-out`。

- `ICacheCtrlBuffer/ICacheCtrlBuffer.sv`（158 行）：生成 top 端口与队列实例连接。A 方向两级 `Queue2_TLBundleA_9`（nodeOut_a_q → nodeOut_a_q_1）串接，`auto_in_a_ready` 接第一级 `io_enq_ready`（L64），第一级 `io_deq_ready` 接第二级 `io_enq_ready`（L74），第二级 `io_deq_valid` 接 `auto_out_a_valid`（L99）；D 方向两级 `Queue2_TLBundleD_10`（nodeIn_d_q → nodeIn_d_q_1）串接，`auto_out_d_ready` 接第一级 `io_enq_ready`（L112），第二级 `io_deq_valid` 接 `auto_in_d_valid`（L147）。两条链路除共享 clock/reset 外无交叉连线，静态支持 REQ-INDEPENDENCE。字段边界：A 输出端 `io_deq_bits_param` 与 `io_deq_bits_corrupt` 标注 `unused`（L101、L107），输入侧 117 bit 完整接入（L66-L73）；D 输入侧 `param=2'h0`、`sink=1'h0`、`denied=1'h0`、`corrupt=1'h0`（L115、L118、L119、L121），两级之间与输出侧按 80 bit 全字段连接（L124-L131、L138-L145）。候选见 S-FIELD-A-CROP-1、S-FIELD-D-ZERO-1。
- `ICacheCtrlBuffer/Queue2_TLBundleA_9.sv`（149 行）：2 深 FIFO，1 位 `enq_ptr_value`/`deq_ptr_value` 与 `maybe_full`（L72-L74）；`empty=ptr_match&~maybe_full`、`full=ptr_match&maybe_full`（L75-L77）；`do_enq=~full&io_enq_valid`（L78）、`do_deq=io_deq_ready&~empty`（L79）；异步高有效复位清零三寄存器（L80-L94）。指针在 do_enq/do_deq 时按 1 位减 1（模 2 翻转，L87-L90），`do_enq!=do_deq` 时 `maybe_full<=do_enq`（L91-L92）。空/满/单项同时入出队/满时阻塞入队的指针与 maybe_full 演化静态核对自洽，容量 2、无组合直通、输出 valid 仅由寄存状态导出（L139），符合规格推断的 REQ-A-CAPACITY/NO-BYPASS/SIMUL 语义。117 bit 写拼接顺序（opcode,param,size,source,address,mask,data,corrupt，L129-L136）与读切片（L140-L147）逐位一致（4+3+2+5+30+8+64+1=117）。`io_enq_ready=~full`（L138）在复位期间为 1，且 RAM 写使能 W0_en=do_enq（L126）未受 reset 门控，形成候选 S-RESET-A-HANDSHAKE-1；RAM 无复位（`ram_2x117` L71-L75）见 S-RESET-RAM-1。
- `ICacheCtrlBuffer/Queue2_TLBundleD_10.sv`（149 行）：结构与 A 方向相同（L72-L94、L138-L147），80 bit 写拼接（opcode,param,size,source,sink,denied,data,corrupt，L129-L136）与读切片（L140-L147）一致（4+2+2+5+1+1+64+1=80）。`io_enq_ready=~full`（L138）在复位期间为 1 且 W0_en=do_enq（L126）未门控，形成对称候选 S-RESET-D-HANDSHAKE-1。其余控制/状态路径未发现与推断要求冲突的静态疑点。
- `ICacheCtrlBuffer/ram_2x117.sv`（92 行）：2×117 存储阵列，写同步（`always @(posedge W0_clk)`，W0_en 时写入 W0_addr，L71-L75），读组合（`assign R0_data = Memory[R0_addr]`，L90），无复位且无读使能门控（R0_en 在 Queue2 中固定 1，Queue2_TLBundleA_9.sv L122）。静态核对指针与写地址：占 1 项同时入出队时写地址 enq_ptr 与读地址 deq_ptr 不同；满时 do_enq=0 不写；空时 valid=0 不消费，未发现同址读写冲突或空态数据被有效输出消费的路径。复位期间写端口仍可被 do_enq 驱动，列入 S-RESET-RAM-1 观察；动态探针已在复位期间观察到 W0_en=1 与 Memory[0] 更新。
- `ICacheCtrlBuffer/ram_2x80.sv`（92 行）：与 ram_2x117 同构，2×80 存储阵列，写同步（L71-L75）、读组合（L90）、无复位；Queue2_TLBundleD_10.sv L121-L127 的读写连接核对一致。静态未发现独立于 S-RESET-RAM-1 的新疑点；动态探针同样观察到 D 侧复位期间 W0_en=1 与 Memory[0] 更新。
- `ICacheCtrlBuffer/MemBlock.scala`（305-315 行）：`ICacheCtrlBuffer` 使用 `TLBufferNode(BufferParams.default ×5)`（L306），`ICacheCtrlBufferImpl` 对 `out.a` 串联两级 `BufferParams.default(in.a)`（L311），对 `in.d` 串联两级 `BufferParams.default(out.d)`（L312）。与生成 top 的 A/D 各两级队列结构一致；但 `BufferParams.default` 的具体字段值来自外部 diplomacy 库、未在启动输入中独立提供，容量/延迟/是否 flow 等参数只能从生成 RTL 反推，列入 S-PARAM-DEFAULT-1。

## 动态验证记录

1. 复位期 valid 保持定向探针：`results/20261225T122137Z-540e7888`，`tests/test_reset_candidate_probe.py::test_reset_period_valid_handshake_probe` PASS。探针在已释放复位后重新异步断言 reset，并在复位有效期间以合法 valid/payload 保持提交互不相同的 A 请求与 D 响应；WaveInfo 读取 `results/20261225T122137Z-540e7888/waveforms/main/dut-25.fst`：
   - t=17（clock=1，reset=1）：`auto_in_a_valid=1`、`auto_in_a_ready=1`、`auto_out_d_valid=1`、`auto_out_d_ready=1`；同时 `nodeOut_a_q.do_enq=1`、`nodeOut_a_q.ram_ext.W0_en=1`、`nodeIn_d_q.do_enq=1`、`nodeIn_d_q.ram_ext.W0_en=1`，且两侧 `ram_ext.Memory.[0]` 由先前值变为本次探针 payload；`maybe_full=0`、`enq_ptr_value=0` 仍由复位保持。
   - t=31 复位释放后至 t=40：`auto_out_a_valid=0`、`auto_in_d_valid=0`，探针条目未从端口交付；t=41/t=43 新 A/D 事务被接受，t=43/t=45 分别交付新 payload（0x13579BDF2468ACE0 / 0x76543210FEDCBA98），不是探针 payload。探针 PASS 仅说明这些观察成立且复位后新流量按独立输入历史/模型比较通过，不说明 O-3 复位语义已被独立确认。
2. A 字段裁剪观察：`results/20261225T122137Z-540e7888`，`tests/test_api_functional.py::test_api_a_fields_patterns` PASS；WaveInfo 读取 `results/20261225T122137Z-540e7888/waveforms/main/dut-9.fst`，信号目录只有 `auto_out_a_bits_opcode/size/source/address/mask/data`（无 param/corrupt 导出端口），t=21 输入 `auto_in_a_bits_param=111`、`auto_in_a_bits_corrupt=1` 合法握手，t=23 该模式以 `auto_out_a_bits_opcode=1111`、全 1 data 交付，可见字段按独立输入历史逐位比较通过。
3. D 绑零字段观察：`results/20261225T122137Z-540e7888`，`tests/test_api_functional.py::test_api_d_fields_patterns` PASS；WaveInfo 读取 `results/20261225T122137Z-540e7888/waveforms/main/dut-20.fst`，t=17/19/21/23 每次 `auto_in_d_valid=1 && auto_in_d_ready=1` 交付时 `auto_in_d_bits_param=00`、`sink=0`、`denied=0`、`corrupt=0`，同时 opcode/size/source/data 随样本变化并逐位匹配输入历史。
4. 复位可观察边界既有用例：`results/20261225T122137Z-540e7888`，`tests/test_api_functional.py::test_api_reset_observable_recovery` PASS；WaveInfo 的复位有效区间（如 t=27..34）显示 `auto_in_a_ready=1`、`auto_out_d_ready=1`、两侧输出 valid=0，复位后有在途条目不再出现且新条目正常交付。该用例仍未在复位期间保持 valid，也未确认 O-3 系统取消/部分写入终态/RAM 可见性合同。

```yaml
kind: static_review
dut: ICacheCtrlBuffer
sources:
  - path: ICacheCtrlBuffer/ICacheCtrlBuffer.sv
    review: 已逐项核对 top 端口、A/D 各两级队列实例链、117/80 bit 字段连接与裁剪/绑零边界；A 输出 param/corrupt 未连接（L101,L107），D 输入 param/sink/denied/corrupt 绑 0（L115,L118-L121），候选见 S-FIELD-A-CROP-1、S-FIELD-D-ZERO-1；A/D 仅共享 clock/reset。动态全量 results/20261225T122137Z-540e7888 43 PASS，WaveInfo 字段样本与目录支持裁剪/绑零结构观察，独立接口合同 O-2 仍缺。
  - path: ICacheCtrlBuffer/Queue2_TLBundleA_9.sv
    review: 已核对 1 位指针+maybe_full 的空/满/同时入出队/满时阻塞入队演化、117 bit 打包与切片、RAM 读写地址、异步复位清零；控制与位宽静态自洽，复位期间 enq_ready=1 且 W0_en 未门控，候选 S-RESET-A-HANDSHAKE-1。动态探针 results/20261225T122137Z-540e7888 节点 tests/test_reset_candidate_probe.py::test_reset_period_valid_handshake_probe 与 WaveInfo waveforms/main/dut-25.fst 在 t=17 观察到复位期间 valid&&ready、do_enq=1、W0_en=1 及 Memory[0] 更新；独立复位合同 O-3 仍缺，保持 unconfirmed。
  - path: ICacheCtrlBuffer/Queue2_TLBundleD_10.sv
    review: 已核对与 A 方向同构的指针/状态机、80 bit 打包与切片、RAM 读写地址、异步复位清零；控制与位宽静态自洽，复位期间 enq_ready=1 且 W0_en 未门控，候选 S-RESET-D-HANDSHAKE-1。动态探针 results/20261225T122137Z-540e7888 与 WaveInfo waveforms/main/dut-25.fst 在 t=17 观察到 D 侧复位期间 valid&&ready、do_enq=1、W0_en=1 及 Memory[0] 更新；独立复位合同 O-3 仍缺，保持 unconfirmed。
  - path: ICacheCtrlBuffer/ram_2x117.sv
    review: 已核对 2x117 存储、同步写、组合读、无复位与 R0_en 恒 1；未发现同址读写冲突或空态有效消费路径；复位期间写使能未门控见 S-RESET-RAM-1。动态探针 results/20261225T122137Z-540e7888 的 WaveInfo waveforms/main/dut-25.fst 在 t=17 reset=1 时观察到 nodeOut_a_q.ram_ext.W0_en=1 且 Memory.[0] 更新为探针 payload；t=31 释放后 valid 保持 0 且旧内容未被有效交付。合同 O-3 未确认，保持 unconfirmed。
  - path: ICacheCtrlBuffer/ram_2x80.sv
    review: 已核对 2x80 存储、同步写、组合读、无复位与 R0_en 恒 1；与 D 队列连接一致，未发现独立新疑点，复位期间写端口行为与 ram_2x117 对称。动态探针 results/20261225T122137Z-540e7888 的 WaveInfo waveforms/main/dut-25.fst 在 t=17 reset=1 时观察到 nodeIn_d_q.ram_ext.W0_en=1 且 Memory.[0] 更新为探针 payload；合同 O-3 未确认，保持 unconfirmed。
  - path: ICacheCtrlBuffer/MemBlock.scala
    review: 已核对 L305-L315 类定义与 L311-L312 的 A/D 各两级 BufferParams.default 串联，与生成 top 结构一致；BufferParams.default 具体参数值不在启动输入内，候选 S-PARAM-DEFAULT-1。当前全量 results/20261225T122137Z-540e7888 43 PASS 只证明生成 RTL 按推断模型通过，不能替代外部库定义/绑定构建记录（O-1、O-5）。
candidates:
  - id: S-RESET-A-HANDSHAKE-1
    source: ICacheCtrlBuffer/Queue2_TLBundleA_9.sv
    line: 138
    hypothesis: 复位期间 full 被异步清零使 io_enq_ready=~full=1（L138），同时 do_enq=~full&io_enq_valid（L78）与 RAM 写使能（L126）未被 reset 门控；若上游在 reset 有效期间保持 auto_in_a_valid=1，则端口呈现 valid&&ready 握手，但指针被复位分支保持在 0（L80-L94），该条目不会进入队列而在复位释放后丢失，且时钟沿仍可写 RAM[0]。若独立复位合同要求复位期间不得接受或握手即丢弃，这构成复位期接受/丢失不一致。
    status: unconfirmed
    evidence: >-
      动态探针已确认结构现象：当前签名全量 results/20261225T122137Z-540e7888 中 nodeid=tests/test_reset_candidate_probe.py::test_reset_period_valid_handshake_probe PASS；WaveInfo 读取 results/20261225T122137Z-540e7888/waveforms/main/dut-25.fst 在 t=17（clock=1, reset=1）显示 auto_in_a_valid=1、auto_in_a_ready=1、nodeOut_a_q.do_enq=1、nodeOut_a_q.ram_ext.W0_en=1，释放后（t=31..40）auto_out_a_valid=0 且探针 payload 0x0BADF00DCAFEBEEF 未交付，t=43 仅交付新 payload 0x13579BDF2468ACE0。既有 nodeid=tests/test_api_functional.py::test_api_reset_observable_recovery 亦 PASS。仍缺独立复位合同 O-3（复位生效沿、复位期间 valid&&ready 是否算已接受、准入与在途条目取消语义），无法判定是否违反要求；下一实验须取得设计 owner/协议 owner 本地复位合同后，以复位期 valid 保持/不保持两种合法前态对照独立期望复验，不能仅凭本观察改标 rtl。
  - id: S-RESET-D-HANDSHAKE-1
    source: ICacheCtrlBuffer/Queue2_TLBundleD_10.sv
    line: 138
    hypothesis: D 方向对称：复位期间 io_enq_ready=~full=1（L138），do_enq=~full&io_enq_valid（L78）与 RAM 写使能（L126）未被 reset 门控；若下游在 reset 有效期间保持 auto_out_d_valid=1，端口呈现 auto_out_d_valid&&auto_out_d_ready 握手但条目被复位分支丢弃（L80-L94）。
    status: unconfirmed
    evidence: >-
      动态探针已确认 D 对称结构现象：当前签名全量 results/20261225T122137Z-540e7888 中 nodeid=tests/test_reset_candidate_probe.py::test_reset_period_valid_handshake_probe PASS；WaveInfo 读取 results/20261225T122137Z-540e7888/waveforms/main/dut-25.fst 在 t=17（reset=1）显示 auto_out_d_valid=1、auto_out_d_ready=1、nodeIn_d_q.do_enq=1、nodeIn_d_q.ram_ext.W0_en=1，释放后（t=31..40）auto_in_d_valid=0 且探针 payload 0xDEADBEEF01234567 未交付，t=45 仅交付新 payload 0x76543210FEDCBA98。仍缺独立复位合同 O-3（复位期间握手是否算接受、取消语义）；下一实验须取得复位合同后补 D 侧复位期 valid 保持/不保持对照及独立期望比较，当前保持 unconfirmed，不宣称 rtl。
  - id: S-RESET-RAM-1
    source: ICacheCtrlBuffer/ram_2x117.sv
    line: 72
    hypothesis: RAM 无复位（L71-L75），写使能仅由 do_enq 驱动（Queue2_TLBundleA_9.sv L126），复位期间时钟沿仍可写入 Memory[0]（D 方向 ram_2x80 L72 对称）；静态路径上复位后指针清零且 empty=1、deq_valid=0，未发现旧数据直接被消费，但若复位合同要求复位期禁止写入或要求清除在途内容，当前未门控写端口与 RAM 内容残留可能与合同不一致。
    status: unconfirmed
    evidence: >-
      动态探针已观察到复位期写入与复位后不可见：当前签名全量 results/20261225T122137Z-540e7888 中 nodeid=tests/test_reset_candidate_probe.py::test_reset_period_valid_handshake_probe PASS；WaveInfo 读取 results/20261225T122137Z-540e7888/waveforms/main/dut-25.fst，t=17（reset=1, clock=1）时 nodeOut_a_q.ram_ext.W0_en=1、nodeIn_d_q.ram_ext.W0_en=1 且两侧 ram_ext.Memory.[0] 从先前内容更新为本次探针 payload（A 前缀 1010...、D 前缀 1100...），而 maybe_full/enq_ptr_value 仍为 0；t=31 释放后至 t=40 auto_out_a_valid=0、auto_in_d_valid=0，旧内容未被有效交付，t=43/t=45 仅交付新事务。既有 nodeid=tests/test_api_functional.py::test_api_reset_observable_recovery 在 43 PASS 全量中同样未出现旧条目再现。仍缺独立复位合同 O-3 与 RAM 复位/未初始化可见性要求，无法判定复位期禁止写入或清空是否为要求；下一实验须取得该合同并明确是否要求复位门控写或清除 RAM，再按独立期望补对照并复验在途/部分写入场景，当前保持 unconfirmed。
  - id: S-FIELD-A-CROP-1
    source: ICacheCtrlBuffer/ICacheCtrlBuffer.sv
    line: 101
    hypothesis: A 输入 param[2:0] 与 corrupt 被两级队列完整存储（Queue2_TLBundleA_9.sv L129-L136、L141、L147，占 117 bit 中 112:110 与 0 位），但生成 top 在第二级输出端将其留空 unused（L101、L107）；若下游 TileLink A 接口合同要求 param/corrupt 端到端透传，则非零值在导出端口不可观察且被静默丢弃。
    status: unconfirmed
    evidence: >-
      动态证据已确认导出端口结构裁剪与可见字段保真：当前签名全量 results/20261225T122137Z-540e7888 中 nodeid=tests/test_api_functional.py::test_api_a_fields_patterns PASS，输入样本含非零 param（如 0x7）与 corrupt=1；WaveInfo 读取 results/20261225T122137Z-540e7888/waveforms/main/dut-9.fst 的目录只有 auto_out_a_bits_opcode/size/source/address/mask/data，无 auto_out_a_bits_param/corrupt，t=21 输入 param=111、corrupt=1 合法握手，t=23 对应模式以 opcode=1111、全 1 data 从 auto_out_a 交付且可见字段逐位匹配。缺少独立接口合同/设计 owner 对裁剪切点的确认（O-2）及父级合法观察路径，无法判断裁剪是否为预期或构成透传违约；下一实验须由设计 owner 提供 A 接口合同或父级 frontend_bridge/接口层观察路径，定义 param/corrupt 独立期望后再比较端到端行为，当前保持 unconfirmed，不写 rtl。
  - id: S-FIELD-D-ZERO-1
    source: ICacheCtrlBuffer/ICacheCtrlBuffer.sv
    line: 115
    hypothesis: D 输入侧端口无 param/sink/denied/corrupt 源字段，生成 top 将 param=2'h0、sink=1'h0、denied=1'h0、corrupt=1'h0 绑定到第一级入队（L115、L118、L119、L121），经两级存储后 auto_in_d_bits_param/sink/denied/corrupt 恒为 0（Queue2_TLBundleD_10.sv L140-L147）；若上游前端/一致性协议需要真实 denied/corrupt 等语义，则这些非零语义在本层无法表示而被丢失。
    status: unconfirmed
    evidence: >-
      动态证据已确认交付时可观察字段恒零且可见字段保真：当前签名全量 results/20261225T122137Z-540e7888 中 nodeid=tests/test_api_functional.py::test_api_d_fields_patterns PASS；WaveInfo 读取 results/20261225T122137Z-540e7888/waveforms/main/dut-20.fst，t=17/19/21/23 每次 auto_in_d_valid=1 && auto_in_d_ready=1 交付时 auto_in_d_bits_param=00、sink=0、denied=0、corrupt=0，同时 opcode/size/source/data 随样本变化并与输入历史逐位匹配。缺少独立接口合同与上游消费者需求确认（O-2）；端口形状固定无法驱动非零 denied/corrupt 语义，无法判定恒零是否为预期切点。下一实验须取得上游一致性/消费者合同或设计 owner 对 D 字段切点的确认；若要求真实非零语义则须提供端口/协议修复并重新构建复验，当前保持 unconfirmed。
  - id: S-PARAM-DEFAULT-1
    source: ICacheCtrlBuffer/MemBlock.scala
    line: 311
    hypothesis: 源码对 A 方向串联两级 BufferParams.default(in.a)（L311）、D 方向串联两级 BufferParams.default(out.d)（L312），而 BufferParams.default 的具体参数值（深度、pipe/flow、是否允许满时同拍入出队等）由外部 diplomacy 库定义、未在启动输入中提供；若绑定配置的 BufferParams.default 与当前生成 RTL 的 2 深、无直通、满时阻塞入队语义不一致，则规格推断的容量/延迟/吞吐可能偏离预期配置。
    status: unconfirmed
    evidence: >-
      当前签名全量 results/20261225T122137Z-540e7888 为 43 PASS（含 A/D ORDER/CAPACITY/BACKPRESSURE/NO-BYPASS/SIMUL 全部场景），只证明生成 RTL 按当前推断 oracle（两级 2 深、容量 4、最小 2 拍、无直通、满时阻塞入队）行为一致；未取得外部 BufferParams.default 定义或独立绑定样本构建记录（O-1、O-5），无法确认生成 RTL 是否与预期配置一致。下一实验须向设计 owner/操作者索取 diplomacy 库中 BufferParams.default 源码定义与绑定样本构建记录，与生成 RTL 的队列级数/每级深度/寄存器阶段/同拍入出队语义逐项对照，再决定是否修订推断要求或补充合法边界用例；当前保持 unconfirmed。
```

## 后续实验

以下为各候选当前缺失证据与下一实验；本阶段未制造 Bug，也未把静态候选改写为已确认 RTL 根因或已排除：

1. S-RESET-A-HANDSHAKE-1 / S-RESET-D-HANDSHAKE-1：已用 `results/20261225T122137Z-540e7888` 的 `tests/test_reset_candidate_probe.py::test_reset_period_valid_handshake_probe` 与 WaveInfo `waveforms/main/dut-25.fst` 观察到复位期 valid&&ready、do_enq=1、W0_en=1 及复位后探针条目未交付；仍需 O-3 独立复位合同确认复位期准入手势与取消语义，取得后补独立期望的成对复验。
2. S-RESET-RAM-1：已观察到复位期 W0_en=1 写入 Memory[0] 且释放后旧内容未被有效交付（同探针波形 t=17/t=31..45）；仍需 O-3/RAM 未初始化可见性合同确认复位期写入或内容清除是否为要求，再决定是否补复位门控/清除对照实验。
3. S-FIELD-A-CROP-1：已观察 A 输入非零 param=111、corrupt=1 合法握手与可见字段保真，但导出端口无 param/corrupt（WaveInfo `dut-9.fst` 目录确认）；需设计 owner 提供 A 接口合同或父级合法观察路径后再定义端到端期望。
4. S-FIELD-D-ZERO-1：已观察 D 交付时 param/sink/denied/corrupt 恒为 0（WaveInfo `dut-20.fst`）且可见字段匹配；需设计 owner/上游消费者合同确认绑零是否预期，若需要真实 denied/corrupt 语义须提供设计修复并重新启动确认。
5. S-PARAM-DEFAULT-1：需向设计 owner/操作者索取 BufferParams.default 定义与绑定样本构建记录（O-1、O-5），与生成 RTL 对照后再复核容量/延迟/吞吐推断 oracle。
