
# WritebackQueue 静态候选审查

## 审阅范围与依据

本文件对应阶段索引 8（5-static_bug_analysis，RTL 静态候选分析）。输入为
`UTProject(action="inspect")` 盘点出的 5 份 RTL/Chisel 来源（见
`ut_project/results/input_inventory.json` 的 sha256）以及设计规格
`ut_project/docs/spec/design/WritebackQueue.md`、验证规格
`ut_project/docs/spec/verification/WritebackQueue.md` 和
`guide_doc/ut_static_review.md`。阶段 8 建立静态候选；阶段 16（static_bug_validation）
按 `guide_doc/ut_waveform.md` 复核候选并更新状态与证据（见“动态复核更新（阶段 16）”
及 YAML candidates）。文档模式仍为 derive，`documents={}`，没有 confirmed 独立输入；
以下审阅是逐源实现观察与既有真实运行证据的核对，不构成独立正确性证明，未生成
Bug 记录或波形占位。

审阅按控制、状态、位宽、时序、复位、仲裁与握手路径逐文件展开；与 design 规格中的
open/inferred 项（WQ-ADDR-CONFLICT、WQ-MISS-BLOCK、WQ-RESET-INFLIGHT、WQ-ARB、
WQ-PERF、WQ-LIFECYCLE 的 D ack 通道关联、OBS-WQ-C-STABLE、OBS-WQ-RESET-REGS、
OBS-WQ-PERF-REG）逐项对照，并区分文档/RTL 冲突与真实潜在缺陷。

## 逐源审阅记录

### WritebackQueue/WritebackQueue.sv

- 端口与实例：L46-L98 端口清单与设计规格 §1.1 一致（2 个 C/D 通道、4 路 miss
  冲突检查、5 路 6-bit perf、48-bit 地址、512-bit data；无 `io_req_ready_dup`）。
  L1066-L1755 实例化 `entries_0..14`（`WritebackEntry`，`io_id` 0x11..0x1F）
  与 `entries_15..17`（`WritebackEntry_15`，`io_id` 0x20..0x22），与设计规格的
  18 条目/source 范围一致。
- 请求接受与阻塞：L335-L353 `alloc` 为全部 18 个 `io_primary_ready` 的 OR；
  L393-L411 `_block_conflict_T_36` 对每个条目做 `block_addr_valid &
  block_addr_bits == io_req_bits_addr`（完整 48-bit 相等）；L354-L355
  `io_req_ready_0 = alloc & (_block_conflict_T_36 == 18'h0)`，不依赖
  `io_req_valid`；各条目 `io_req_valid` 由顶层 `io_req_valid & ~block_conflict`
  驱动（如 L1070），`io_primary_valid` 用前序 `primary_ready` 掩码实现最低空闲
  索引分配（L1090、L1119-L1120、L1598-L1613、L1642-L1658、L1687-L1704、
  L1733-L1751）。组合路径与 WQ-REQ-ACCEPT 的 RTL 观察一致。
- 数据装载：L764-L766 `if (io_req_valid) req_data_data <= io_req_bits_data`，为
  Chisel `RegEnable(..., io.req.valid)`（WritebackQueue.scala#L348）的生成结果；
  条目在 alloc 后一拍从 `req_data_data` 装入 data，背靠背请求时非阻塞赋值使前一条
  取到上一拍寄存器值，静态追踪未发现覆盖/错拍路径。
- 通道 demux 与仲裁：L412-L483 按 `block_addr_bits[6]` 将各条目 release 拆到通道
  0/1（`addr[6]=0` 选通道 0，`=1` 选通道 1）；L485-L540、L619-L674 为
  TLArbiter.lowest 的前缀 OR 与最低索引 winner（index 0 单独处理，1..17 经
  `_GEN_35`/`_GEN_36` 掩码），静态展开确认最低索引优先且 one-hot；L559-L576、
  L693-L710 `muxState` 在 `beatsLeft=0` 时直接选组合 winner，在 `beatsLeft=1`
  时选锁存 `state_i`；L577-L594、L711-L728 `allowed` 控制条目 release_ready；
  L853-L873、L896-L916 `beatsLeft` 在首拍握手时按 winner 的 `opcode[0]`
  （=req_hasData）置位并在下一拍握手清零；L874-L895、L917-L938 仅在
  `!beatsLeft` 捕获 winner。多拍锁定/非交错路径与 WQ-ARB 的 RTL 观察一致，但
  ready=0 且未锁定时 winner 可被更低索引条目改变（见候选 S-WQ-C-STABLE）。
- 生命周期与握手：各条目 `io_mem_release_ready` 由通道 ready 与 `allowed` 门控
  （如 L1077-L1079）；L595-L617、L729-L751 生成通道 valid；输出 mux 在
  L1758-L1999 按 `muxState` 选字段，L1796-L1801/L1917-L1923 在任一
  `muxState` 有效时输出 size=6，否则 0；L2000-L2073 `io_mem_grant_{0,1}_ready`
  按 source 匹配的 `_GEN` 链选择对应条目 `grant_ready`（受通道 valid 门控），
  未匹配或 valid=0 时为 0；条目 `io_mem_grant_valid` 在 L1088-L1089 等处以
  source 匹配并按通道 1 优先选通。与 WQ-LIFECYCLE/WQ-CHANNEL 的 RTL 观察一致，
  D ack 仅按 source 匹配、跨通道/双通道同 source 行为见候选 S-WQ-GRANT-CH。
- miss 阻塞：L2074-L2225 四路 `io_block_miss_req_i` 均为
  `conflict_check_i.valid & OR_entries(block_addr_valid & block_addr_bits ==
  conflict_check_i.bits)`（完整 48-bit 相等），与功能点 WQ-FP-005 写的同块
  `addr[47:6]` 不一致（见候选 S-WQ-MISS-BLOCK-GRAN，按文档/RTL 冲突处理，
  不直接当已确认 Bug）。
- 复位与 perf：L811-L940 异步复位（`posedge clock or posedge reset`）清零
  `beatsLeft/beatsLeft_1/state_0..17/state_1_0..17`；L764-L810 的
  `req_data_data`、`perfValidCount`、`io_perf_*_value_REG/_REG_1` 仅在
  `posedge clock` 更新、无复位分支；L800-L809 perf_0 为
  `io_req_ready_0 & io_req_valid` 两级寄存，perf_1 阈值 `<4`、perf_2
  `>4 & <10`、perf_3 `>9 & <14`、perf_4 `>13`（count==4 不落任何 bin）。
  L2226-L2230 输出 `{5'h0, REG_1}`，高 5 位恒 0。静态审阅未发现与 WQ-PERF
  文本描述不一致的位宽/阈值，但独立 perf 合同与 count==4 语义仍 open（见候选
  S-WQ-PERF-GAP）。

### WritebackEntry.sv

- 位宽与字段：L46-L71 端口（5-bit `io_id`、48-bit addr、512-bit data、
  256-bit C data）；L73-L86 内部寄存器（2-bit state/remain/remain_dup_0/1、
  512-bit data、48-bit paddr_dup_1/2、req_*）；L193-L204 输出
  opcode=`{1'b1, req_voluntary, req_hasData}`、param=req_param、
  source=`{1'h0, io_id}`、address=`req_voluntary ? paddr_dup_2 : paddr_dup_1`、
  data=`req_hasData ? (remain_dup_0[0] ? data[255:0] : data[511:256]) : 0`、
  corrupt=req_corrupt，与设计规格 §1.1/§2 的 RTL 观察一致；无位宽裁剪或未驱动
  字段。
- 状态机与多拍：L87-L94 `alloc = io_req_valid & io_primary_valid &
  (state==0)`、`remain_set = alloc ? {hasData,1} : 0`、
  `_GEN = io_mem_release_ready & busy`、`busy = (|remain) & s_data_override`、
  `remain_clr = _GEN ? (remain_dup_1[0] ? 2'h1 : {remain_dup_1[1],1'h0}) : 0`；
  L106-L111 状态转移优先序为 ack（state==2 & grant_valid）→ 最后一拍 C 握手
  （state==1 & (r_counter | ~hasData) & _GEN）→ alloc（state→1）；
  L112-L117 remain 三副本同步更新、`r_counter` 在 `_GEN` 时翻转且与 hasData
  相与，hasData=1 两拍/ hasData=0 一拍路径静态推导自洽；L115
  `s_data_override <= ~alloc` 仅 alloc 后一拍为 0，L121-L122 在该拍把
  `req_data_data` 装入 data；L123-L131 在 alloc 时锁存 addr/param/voluntary/
  hasData/corrupt/req_addr；L132 REG<=alloc。
- 复位覆盖：L96-L119 异步复位清零 state/remain/remain_dup_0/1/
  s_data_override/r_counter；L120-L133 的 data/paddr_dup_1/2/req_*/REG 不在
  复位分支。与 OBS-WQ-RESET-REGS/WQ-RESET-INFLIGHT 的 open 项对应（见候选
  S-WQ-RESET-INFLIGHT），不把清空现象当作取消语义证明。
- block_addr：L203-L204 `io_block_addr_valid = |state`、
  `io_block_addr_bits = req_addr`（完整 48-bit），与顶层比较宽度一致。
- 结论：未发现可证实的控制/位宽/时序缺陷；open 项集中在复位合同与顶层仲裁/D
  通道，已分别登记候选。

### WritebackEntry_15.sv

- 与 `WritebackEntry.sv` 逐行比对：仅 L49 `input [5:0] io_id` 与 L196
  `assign io_mem_release_bits_source = io_id` 不同（6-bit 源），其余 L46-L204
  的控制、状态、数据装载、remain/r_counter、复位分支与输出逻辑完全相同。
- 顶层 entries_15..17 连接 `io_id` 为 6'h20/6'h21/6'h22，与 source 范围
  0x11..0x22 的 index 15..17 边界一致；未发现该变体的额外静态疑点。

### WritebackQueue/WritebackQueue.scala

- 对照 Chisel 意图与生成 RTL：L332-L391 的 `primary_ready_vec`/`alloc`/
  `block_conflict`/entry 分配掩码/`miss_req_conflict` 与 RTL L335-L411、
  L1066-L1755 对应；L393-L409 `selectChannel`（`get_block(addr)(0)` 即
  addr[6]）与 `demuxByChannel` + `TLArbiter.lowest` 对应 RTL L412-L751；
  L348 `RegEnable(io.req.bits.toWritebackReqData(), io.req.valid)` 对应
  `req_data_data`；L149-L309 `WritebackEntry` 状态机/remain/data 更新对应
  `WritebackEntry.sv`；L433-L441 perf 事件阈值对应 RTL L800-L809。
- Scala 声明但生成顶层未导出的 `dirty/delay_release/miss_id`、空 Vec 的
  `req_ready_dup/primary_ready_dup/state_dup_for_mp` 与设计规格 §1 的
  out-of-domain 记录一致；不据此虚构端口义务。Scala 与 RTL 为同源实现，
  只用于意图/接线核对，不作为独立正确性 oracle。

### WritebackQueue/DCacheWrapper.scala

- 上下游接线核对：L1717 `wb.io.req <> mainPipe.io.wb`；L1718-L1720
  `buses(ch).c <> wb.io.mem_release(ch)`；L1741-L1751 只在
  `buses(ch).d.bits.opcode === ReleaseAck` 时把 `wb.io.mem_grant(ch).valid`
  置位并回接 ready，说明本 DUT D 端口只承接 ReleaseAck；L1595-L1609 把
  MainPipe/LoadPipe/StorePipe 的冲突检查接到 4 路 `miss_req_conflict_check` 并
  回送 `block_miss_req`；L1712 `wb.io.req_ready_dup` 在本配置为空 Vec 连接。
- 该文件为父层接线观察，不单独作为 confirmed 设计来源；确认了端口角色与
  `io_mem_grant` 只读 valid/source、D 其余字段由父层/总线承接的边界。

## 文档/RTL 冲突与 open/inferred 项核对

- WQ-FP-005/WQ-MISS-BLOCK 粒度冲突：功能文档写同块 `addr[47:6]`，RTL
  `WritebackQueue.sv` L2074-L2225 实际对完整 48-bit 地址相等匹配；请求阻塞
  `_block_conflict_T_36`（L393-L411）同样为完整 48-bit，且 WQ-ADDR-CONFLICT
  的 `io.req` 冲突粒度文档未定义。两侧证据保留，按设计规格 §3 作为 open
  冲突与候选假设处理，不按 RTL 改平文档、也不把规格歧义直接定为 Bug。
- WQ-RESET-INFLIGHT / WQ-RESET-RECOVER：RTL 仅异步复位 entry 状态机与 arbiter
  状态（`WritebackEntry.sv` L96-L119、`WritebackQueue.sv` L811-L940），
  data/req/paddr/req_data_data/perf* 不在复位分支；复位期间组合 `io_req_ready`
  可能为 1 但状态机保持复位值。取消语义、assert/deassert 时序与复位覆盖范围
  无独立合同，保持 open/inferred。
- WQ-ARB / OBS-WQ-C-STABLE：最低索引优先级由 `TLArbiter.lowest` 结构展开确认
  （`WritebackQueue.sv` L485-L540、L619-L674），但 ready=0 且 `beatsLeft=0`
  时 `muxState` 取组合 winner（L559-L576），更低索引条目加入会改变输出；是否
  违反 TileLink C 稳定性无独立协议条款，保持 open，不直接判缺陷也不忽略。
- WQ-LIFECYCLE D ack 通道关联：RTL 只按 `bits_source` 匹配条目
  （`WritebackQueue.sv` L357-L392、L1088-L1089、L2000-L2073），不检查 D 通道
  与 C 发送通道是否一致；双通道同 source 同时 valid 时两个 ready 均可能为 1，
  而条目仅释放一次。通道关联合同未提供，保持 open。
- WQ-PERF / OBS-WQ-PERF-REG：RTL perf 阈值见 L800-L809（count==4 不落任何
  occupancy bin），perfValidCount 与两级 perf 寄存器无 reset；独立 perf 合同
  缺失，保持 inferred/open，仅作辅助观察，不作主功能判据。
- 其它响应编码/通道/多拍/生命周期路径与功能点 RTL 观察一致（opcode
  `{1'b1,voluntary,hasData}`、param 独立透传、size=6、addr[6] 通道、低半先
  高半后、voluntary=0 直接释放等），但因文档模式 derive 无 confirmed 独立输入，
  静态一致不升级为已确认要求或 PASS。

## 候选与后续实验

本阶段所有候选均为 `unconfirmed`，只给出怀疑、合法触发条件、预期/可疑行为与
后续动态实验方案；未运行动态实验、未声称根因确认、未生成用例或波形占位。

- S-WQ-C-STABLE：同通道已有条目 valid 且 `io_mem_release_ch_ready=0` 时，
  若再合法分配更低索引的同通道条目，未锁定的组合 winner 切换会使
  `bits_source/opcode/address/data` 在 valid=1、ready=0 期间变化。后续实验：
  先占条目 5（addr[6]=0）并置 ready=0，再接受条目 0（addr[6]=0），逐拍采样
  ready=0 期间的 C 通道字段与 source；需先取得独立 TileLink C 稳定性条款/设计
  owner 确认再判 PASS/FAIL。
- S-WQ-GRANT-CH：条目在 C 通道完成后，从另一 D 通道给匹配 source 的 ack 会被
  接受；若两 D 通道同拍给出相同 source 的 valid，两个 ready 都可能为 1 而条目
  只释放一次，可能表现为重复 ack 或跨通道错配。后续实验：条目在 C0 完成进入
  等待 ack，分别从 D0、D1 及 D0/D1 同拍同 source 驱动 ack，观察 grant ready
  与条目后续复用；需独立通道关联合同裁决。
- S-WQ-ADDR-CONFLICT-GRAN：在途条目地址 A 时，同块不同偏移 A' 的 `io.req`
  在 RTL 中不阻塞（完整 48-bit 相等，L393-L411），若独立规格要求同块粒度则
  存在冲突遗漏。后续实验：占用 A 时以 A、A'、不同块 B 驱动 `io_req_bits_addr`
  （含 valid=0）采样 `io_req_ready`；裁决前不定义 expected。
- S-WQ-MISS-BLOCK-GRAN：`io_block_miss_req_i` 对完整 48-bit 地址相等匹配
  （L2074-L2225），与 WQ-FP-005 的同块 `addr[47:6]` 描述冲突；若块粒度成立，
  同块不同偏移的 miss 检查不会被阻塞。后续实验：占用 A 时 4 路
  `miss_req_conflict_check` 分别给 A、A'、B、valid=0，核对 4 路独立性与
  释放后解除；需设计 owner 裁决粒度。
- S-WQ-RESET-INFLIGHT：在途条目（C 未完成或等待 ack）施加异步复位会立即清零
  state/remain/arbiter 并静默丢弃未完成事务，data/req/paddr/req_data_data/
  perf* 可能残留；复位期间组合 `io_req_ready` 可能为 1 但条目状态机保持复位值。
  后续实验：C 未完成/等待 ack 时异步置位 reset 并释放，观察复位前后 C valid、
  grant ready/source、复位后新事务 source 分配与 perf 残留；需先确认取消/复位
  合同，不把清空现象当正确性证明。
- S-WQ-PERF-GAP：`perfValidCount==4` 不满足 perf_1(<4)、perf_2(>4&<10)、
  perf_3(>9&<14)、perf_4(>13) 任一条件，占用数恰为 4 时无 occupancy 分段
  事件；且 perfValidCount/perf 寄存器无复位初值。后续实验：改变占用数覆盖
  0..18 与阈值边界（含 4）并观察 reset 前后 `io_perf_0..4_value`；需独立 perf
  合同确认后再判。

## 动态复核更新（阶段 16）

阶段 16 初始复核基线为 `results/20261225T120932Z-4300d2e2`（order 53，30 PASS/0 FAIL）；阶段 19 综合复核已按当前签名 full `results/20261225T123309Z-848fd0ca`（order 79，status complete，39 PASS/0 FAIL：16 功能节点 + 9 随机节点 + 14 selftest；6 个功能覆盖组 100%，samples 541/177/141/443/177/104）重新核对，来源为 `ut_project/results/WritebackQueue-runs.json` 与同目录 `cases.json`。RTL、构建与定向测试未变化，新增的 9 个随机节点同样保持在途地址在互异 64B 块、只在条目自身 addr[6] 通道回 ack，不施加在途复位或 perf 断言，因此不区分下述候选；`docs/bugs/open` 无当前问题记录。本次未修改 RTL、未放宽 expected、
未新增全量或定向仿真；逐项复核如下，所有候选仍为 `unconfirmed`（缺独立要求/合同，且
没有可据以判 PASS/FAIL 的已确认条文），没有任何候选满足 `rtl` 标签所需的 confirmed
requirement、open 问题与 WaveInfo 失败节点证据，也没有可引用反证支持 `ruled-out`，或
归入其他责任层而标 `out-of-domain`。

- S-WQ-C-STABLE：RTL `WritebackQueue.sv` L559-L576、L595-L617 显示 `beatsLeft=0` 时
  `muxState` 取组合 winner，合法可达性成立（先占较高索引条目于通道 0 并保持 ready=0，
  释放较低索引槽位后接受更低索引的同通道请求即可构造；不是非法探针）。当前 full 的
  `tests/test_api_functional.py::test_lifecycle_hold_and_reuse`（`dut-11.fst`）只有单条目
  背压且新条目在另一通道，`tests/test_api_functional.py::test_arb_lock_no_interleave_and_channel_independence`
  （`dut-14.fst`）按索引升序占用，`tests/test_api_functional.py::test_request_backpressure_hold`
  （`dut-1.fst`）按升序填满；均未构造“未锁定背压期间更低索引加入”，不能反证或区分
  假设。缺失证据为独立 TileLink C 稳定性条款/设计 owner 确认（OBS-WQ-C-STABLE、
  WQ-ARB open）。下一实验：按上述合法前态逐拍采样 ready=0 期间 source/payload 与握手后
  字段，并先取得稳定性合同再定义 expected。保持 `unconfirmed`。
- S-WQ-GRANT-CH：RTL L357-L392、L1088-L1089、L2000-L2073 确认 D ack 按 source 匹配、
  两通道 ready 独立解码且同 source 同拍可使两 ready 为 1，仅释放条目一次。当前 full 的
  `tests/test_api_functional.py::test_lifecycle_ack_and_negative_controls`（`dut-9.fst`）、
  `tests/test_api_functional.py::test_lifecycle_hold_and_reuse`（`dut-11.fst`）只在 C 通道 0
  完成后用同通道 ack；未驱动跨通道或双通道同拍同 source，不能反证。缺失独立 D 通道
  关联合同（WQ-SC-LIFECYCLE-DACK-CHANNEL open）。下一实验：C0 完成后分别从 D1、D0
  及 D0/D1 同拍同 source 驱动 ack，观察 grant ready 与后续复用；需先确认通道关联合同
  （双通道同 source 还会触发当前 checker 的第二次 ack 拒绝，仅作观察不作通过依据）。
  保持 `unconfirmed`。
- S-WQ-ADDR-CONFLICT-GRAN：RTL L393-L411 对完整 48-bit 地址相等比较，且 `io_req_ready`
  与 `io_req_bits_addr` 组合相关；合法观测可达。当前 full 的
  `tests/test_api_functional.py::test_capacity_block_source_boundary_and_reuse`（`dut-2.fst`）
  使用的 18 个地址分属不同块，`tests/test_api_functional.py::test_request_backpressure_hold`
  （`dut-1.fst`）与 `tests/test_api_functional.py::test_response_param_and_address_boundaries`
  （`dut-7.fst`）未构造在途同块不同偏移地址，不能反证或区分。缺失设计 owner 的
  io.req 冲突粒度裁决（WQ-ADDR-CONFLICT open）。下一实验：占用 A 时以 A、同块不同偏移
  A'、不同块 B 及 valid=0 驱动 `io_req_bits_addr` 采样 `io_req_ready`；裁决前不定义
  expected。保持 `unconfirmed`。
- S-WQ-MISS-BLOCK-GRAN：RTL L2074-L2225 对完整 48-bit 相等匹配，与功能文档 WQ-FP-005
  的同块 `addr[47:6]` 描述冲突。当前 full 的
  `tests/test_api_functional.py::test_reset_recover_idle_and_after_completion`（`dut-15.fst`）
  只动态观察了占用精确地址的 miss check 阻塞与 valid=0 恢复；同块不同偏移与不同块
  valid=1 未在该节点区分，checker 的 `_check_miss_block` 在同块不同偏移（exact != same_block）
  明确跳过判定，因此不能反证或确认粒度假设。缺失设计 owner 粒度裁决（WQ-MISS-BLOCK
  open）。下一实验：占用 A 时 4 路分别驱动 A/A'/B/valid=0，核对 4 路独立性与释放后
  解除，先取得粒度合同。保持 `unconfirmed`。
- S-WQ-RESET-INFLIGHT：RTL `WritebackEntry.sv` L96-L119 与 `WritebackQueue.sv`
  L811-L940 的异步复位分支清零状态机/remain/arbiter，data/req/paddr/perf 不在复位
  分支。当前 full 的 `tests/test_api_functional.py::test_reset_recover_idle_and_after_completion`
  （`dut-15.fst`）只覆盖空闲复位与完成事务后复位；checker `observe()` 在 reset 时清空
  独立账本并在注释中明确不把在途取消当作正确性断言，未覆盖 C 未完成或等待 ack 时
  复位，不能反证或确认假设。缺失复位取消/assert-deassert 时序合同（WQ-RESET-INFLIGHT
  open）。下一实验：C 未完成或等待 ack 时异步置位并释放 reset，观察复位前后 C valid、
  grant ready/source、后续 source 分配与 perf 残留；合同确认前不判 PASS/FAIL。保持
  `unconfirmed`。
- S-WQ-PERF-GAP：RTL L800-L809 确认 `perfValidCount==4` 不落 perf_1..4 任一阈值，
  `perfValidCount`/perf 两级寄存器不在复位分支，L2226-L2230 高 5 位恒 0。当前 full
  的 39 个 PASS 节点没有对 `io_perf_0..4_value` 的断言，`writeback_queue.perf` 覆盖组为
  capture=False 辅助观察，因此现有运行既不反证也不能确认假设。缺失独立 perf 合同
  （阈值边界含 count==4、事件定义、延迟与 reset/初值；WQ-PERF open）。下一实验：占用数
  覆盖 0..18 与边界 3/4/5/9/10/13/14，并观察 reset 前后 `io_perf_0..4_value`；合同确认后
  再定义 expected。保持 `unconfirmed`。

## 结构化审阅记录

```yaml
kind: static_review
dut: WritebackQueue
sources:
  - path: WritebackQueue/WritebackQueue.sv
    review: "已逐项审阅 L46-L98 端口、L335-L411 请求接受/地址阻塞、L412-L751 通道 demux 与最低索引仲裁、L764-L940 数据装载/复位/perf、L1066-L1755 18 条目实例与分配掩码、L1756-L2230 输出 mux/grant ready/miss 阻塞/perf assign；控制、状态、位宽、时序与设计规格 RTL 观察一致，open 项与候选见下。"
  - path: WritebackQueue/WritebackEntry.sv
    review: "已逐项审阅 L46-L71 端口、L73-L94 寄存器与 busy/alloc/remain 逻辑、L96-L133 异步复位分支与数据/req 装载、L193-L204 输出编码；2-bit remain/512-bit data/48-bit addr/256-bit beat 位宽与状态机、r_counter、s_data_override 时序静态推导自洽，未发现可证实缺陷；非复位 data/req/paddr 与在途复位语义保持 open。"
  - path: WritebackQueue/WritebackEntry_15.sv
    review: "与 WritebackEntry.sv 逐行比对，仅 L49 io_id 为 6-bit、L196 source=io_id 不同；其余状态机、remain/r_counter、数据装载、复位与输出逻辑一致，对应顶层 entries_15..17 的 source 0x20..0x22 边界，无额外静态疑点。"
  - path: WritebackQueue/WritebackQueue.scala
    review: "已对照 L149-L309 条目状态机、L332-L391 分配/阻塞/miss 冲突、L393-L409 通道选择与 TLArbiter.lowest、L348 req_data RegEnable、L433-L441 perf 阈值；与生成 RTL 同源一致，仅用于意图与接线核对，不作为独立正确性证明；未导出的 Scala-only 字段与空 Vec 按 out-of-domain 保留。"
  - path: WritebackQueue/DCacheWrapper.scala
    review: "已核对 L1595-L1609 miss 冲突检查接线、L1712 req_ready_dup 空 Vec 连接、L1717 wb.io.req、L1718-L1720 C 通道连接、L1741-L1751 仅 ReleaseAck 驱动 mem_grant.valid 的过滤与 ready 回接；确认端口角色与 D 其余字段由父层/总线承接，不单独作为 confirmed 设计来源。"
candidates:
- id: S-WQ-C-STABLE
  source: WritebackQueue/WritebackQueue.sv
  line: 559
  hypothesis: beatsLeft=0 且 C ready=0 时 muxState 直接取组合 winner；同通道更低索引条目加入会使 valid=1&&ready=0 期间的 source/payload 切换，可能违反 TileLink
    C 稳定性
  status: unconfirmed
  evidence: 阶段19 综合复核：当前签名 full results/20261225T123309Z-848fd0ca 的 test_lifecycle_hold_and_reuse(dut-11)/test_arb_lock_no_interleave_and_channel_independence(dut-14)/test_request_backpressure_hold(dut-1)
    未构造未锁定背压期间更低索引加入，且当前 run 新增的 9 个随机节点保持在途地址在互异 64B 块、未构造该历史，不能反证或区分；RTL L559-L576 合法可达性成立但缺独立 TileLink C 稳定性条款/设计 owner
    确认（OBS-WQ-C-STABLE、WQ-ARB open）；下一实验：占较高索引通道0且 ready=0，释放低索引槽位后接受 index0 同通道请求，逐拍采样 ready=0 期间 source/payload 与握手字段，先取得稳定性合同再定义
    expected
- id: S-WQ-GRANT-CH
  source: WritebackQueue/WritebackQueue.sv
  line: 1088
  hypothesis: D ack 仅按 source 匹配且通道1优先送入条目，两个 ready 独立解码；C 通道0 完成的条目可被 D 通道1 ack，双通道同拍同 source 时两个 ready 均为1而条目只释放一次，可能重复
    ack 或跨通道错配
  status: unconfirmed
  evidence: 阶段19 综合复核：当前签名 full results/20261225T123309Z-848fd0ca 的 test_lifecycle_ack_and_negative_controls(dut-9) 与 test_lifecycle_hold_and_reuse(dut-11)
    只做同通道(C0) ack，当前 run 新增的 9 个随机节点也只在条目自身 addr[6] 通道回 ack，均未驱动跨通道或 D0/D1 同拍同 source，不能反证；RTL L357-L392/L1088-L1089/L2000-L2073
    支持合法可达但缺独立 D 通道关联合同(WQ-SC-LIFECYCLE-DACK-CHANNEL open)；下一实验：C0 完成后从 D1、D0 及 D0/D1 同拍同 source 驱动 ack，观察 grant ready 与后续复用，合同确认前不判
    PASS/FAIL
- id: S-WQ-ADDR-CONFLICT-GRAN
  source: WritebackQueue/WritebackQueue.sv
  line: 393
  hypothesis: io_req 地址冲突用完整 48-bit 相等比较，同块不同偏移的新请求不阻塞；若独立规格要求 addr[47:6] 同块粒度则存在冲突遗漏
  status: unconfirmed
  evidence: 阶段19 综合复核：当前签名 full results/20261225T123309Z-848fd0ca 的 test_capacity_block_source_boundary_and_reuse(dut-2) 用不同块地址，test_request_backpressure_hold(dut-1)/test_response_param_and_address_boundaries(dut-7)
    及新增随机节点均未构造在途同块不同偏移，不能反证或区分；RTL L393-L411 的完整48-bit相等与组合 req_ready 可达；缺设计 owner 的 io.req 冲突粒度裁决(WQ-ADDR-CONFLICT open)；下一实验：占用
    A 时以 A、同块不同偏移 A'、不同块 B 与 valid=0 驱动 io_req_bits_addr 采样 io_req_ready，裁决前不定义 expected
- id: S-WQ-MISS-BLOCK-GRAN
  source: WritebackQueue/WritebackQueue.sv
  line: 2074
  hypothesis: io_block_miss_req_i 用完整 48-bit 地址相等匹配，与功能点 WQ-FP-005 的同块 addr[47:6] 描述冲突；若块粒度成立，同块不同偏移的 miss 检查不会被阻塞
  status: unconfirmed
  evidence: 阶段19 综合复核：当前签名 full results/20261225T123309Z-848fd0ca 的 test_reset_recover_idle_and_after_completion(dut-15) 只观察精确地址
    miss 阻塞与 valid=0 恢复，新增随机节点未区分同块不同偏移与不同块 valid=1，checker _check_miss_block 对 exact!=same_block 明确跳过；RTL L2074-L2225 完整48-bit相等与
    WQ-FP-005 同块 addr[47:6] 冲突仍 open；下一实验：占用 A 时 4 路分别驱动 A/A'/B/valid=0，核对 4 路独立性与释放后解除，需设计 owner 裁决粒度
- id: S-WQ-RESET-INFLIGHT
  source: WritebackQueue/WritebackEntry.sv
  line: 96
  hypothesis: 在途条目遇异步复位立即清零 state/remain/arbiter 并静默丢弃未完成 C/D 事务，data/req/paddr/req_data_data/perf* 可能残留；复位期间组合 io_req_ready
    可能为1但状态机保持复位值
  status: unconfirmed
  evidence: 阶段19 综合复核：当前签名 full results/20261225T123309Z-848fd0ca 的 test_reset_recover_idle_and_after_completion(dut-15) 只覆盖空闲复位与完成后复位，新增随机节点也只做空闲/完成后复位恢复，checker
    observe() 在 reset 时清空独立账本且注释明确不把在途取消当正确性断言；RTL WritebackEntry.sv L96-L119/WritebackQueue.sv L811-L940 清零状态机/remain/arbiter
    且 data/req/paddr/perf 非复位分支，可达但缺复位取消与 assert/deassert 时序合同(WQ-RESET-INFLIGHT open)；下一实验：C 未完成或等待 ack 时异步置位并释放 reset，观察
    C valid、grant ready/source、后续 source 分配与 perf 残留，合同确认前不判 PASS/FAIL
- id: S-WQ-PERF-GAP
  source: WritebackQueue/WritebackQueue.sv
  line: 802
  hypothesis: perfValidCount==4 不满足 perf_1(<4)、perf_2(>4&<10)、perf_3(>9&<14)、perf_4(>13) 任一阈值，占用数恰为4时无 occupancy 分段事件；perfValidCount/perf
    寄存器无复位初值
  status: unconfirmed
  evidence: 阶段19 综合复核：当前签名 full results/20261225T123309Z-848fd0ca 的 39 个 PASS 节点均未断言 io_perf_0..4_value，writeback_queue.perf
    为 capture=False 辅助观察，不能反证或确认；RTL L800-L809 确认 perfValidCount==4 不落任一 occupancy 阈值、perf 寄存器无复位分支且高5位恒0；缺独立 perf 合同(阈值/事件/延迟/reset
    初值，WQ-PERF open)；下一实验：占用数覆盖0..18含3/4/5/9/10/13/14并观察 reset 前后 io_perf_0..4_value，合同确认后定义 expected
```
