
# LqPAddrModule 静态候选审查

## 范围与依据

本审查针对 `ut_project/results/input_inventory.json` 与 `UTProject(action="inspect")` 盘点的 6 份 RTL/Scala 输入逐文件阅读真实源码，对照 `ut_project/docs/spec/design/LqPAddrModule.md` 的候选合同（全部 requirements 为 inferred/open，derive 模式无设计 owner 独立文档）、`guide_doc/ut_contracts.md` 与 `guide_doc/ut_static_review.md` 检查控制、状态、位宽与时序。`LqPAddrModule/filelist.f` 列出的 4 个 SV 文件（DelayNWithValid_14、DelayNWithValid_17、DelayN_159、LqPAddrModule）均已包含在盘点 `rtl` 路径中。静态审查不直接推断可达缺陷；阶段 16 已复用当前签名全量的真实运行与波形原件逐项补充动态复核状态（见下文），不制造 Bug 或波形占位。

| 盘点来源路径 | SHA-256（UTProject inspect） |
|---|---|
| `LqPAddrModule/DelayNWithValid_14.sv` | `3faebb3a6b6777555eeff037675bc0372403ce0c1f2731a92021799cd8ad1f00` |
| `LqPAddrModule/DelayNWithValid_17.sv` | `99b3f89b384fd439130ca5b08b9cb2fc55a6efaddf36ec3ae48d041b2c10f44b` |
| `LqPAddrModule/DelayN_159.sv` | `a8733491b3381849984f8e9fb78a968bf2e80595ae43ecdec826406d1c5975c2` |
| `LqPAddrModule/LqPAddrModule.sv` | `83d0e5b3f20fe91f0fa12a33200987cee1a89ee0586bc8135806a20eea88115b` |
| `LqPAddrModule/LoadQueueData.scala` | `4a325b553281a1db3613a9b3b4dfd462e0a8de70af96af7c20bc352b2b729f40` |
| `LqPAddrModule/LoadQueueRAR.scala` | `9a734c1ccb01943803491286ed1868166eb2ca2bf7a4b5a3656653216a005acc` |

## 逐源与待确认事项

以下结构化记录与正文逐源分析保持同一来源路径与物理行号；候选只描述怀疑、合法触发条件与后续可证伪实验。

```yaml
kind: static_review
dut: LqPAddrModule
sources:
  - path: LqPAddrModule/DelayNWithValid_14.sv
    review: >-
      逐行审阅 9 行：模块仅含 12 位 io_in_bits/io_out_bits，第 7 行 assign io_out_bits = io_in_bits，
      无 clock、register 或 reset，是 numWDelay=1 时 DelayNWithValid(...,0) 的零延迟直通叶子。
      12 位宽度正好对应每个写 bank 的 12 个 entry 切片；24 个实例（LqPAddrModule.sv:1791-2054）
      分别连接 writeAddrDec_0/1/2 的 [11:0]、[23:12]、...、[95:84]，顺序与端口一致。未发现控制、状态、位宽或时序候选。
  - path: LqPAddrModule/DelayNWithValid_17.sv
    review: >-
      逐行审阅 9 行：模块为 16 位直通 assign io_out_bits = io_in_bits（第 7 行），无时钟或状态。
      宽度与 16 位写键 io_wdata_0/1/2 一致；24 个 bank×写口实例（LqPAddrModule.sv:1815-2077）按
      io_wdata_0/1/2 顺序连接，不增加额外写延迟。未发现候选。
  - path: LqPAddrModule/DelayN_159.sv
    review: >-
      逐行审阅 9 行：模块为 1 位直通 assign io_out = io_in（第 7 行），无时钟或状态。
      24 个实例（LqPAddrModule.sv:1803-2066）把 io_wen_k 与对应 bank 地址切片或非项
      （io_wen_k & |writeAddrDec_k[bank slice]）直通到 sx_bankWriteEn，使能门控语义与 Chisel 源
      LoadQueueData.scala:85-86,96 的 s0_bankWriteEn 一致。未发现候选。
  - path: LqPAddrModule/LqPAddrModule.sv
    review: >-
      逐行审阅 2464 行生成 RTL。端口清单（46-445）：clock、io_wen_0..2、io_waddr_0..2[6:0]、
      io_wdata_0..2[15:0]、io_releaseMdata_2[15:0]、io_releaseMmask_2_0..95、
      io_releaseViolationMdata_0..2[15:0]、io_releaseViolationMmask_{0,1,2}_0..95；无 reset、无 ren/raddr/rdata、
      无 violationMmask/violationCheckLine，与 enableCacheLineCheck=false、paddrOffset=0 及父块裁剪一致。
      存储为 data_0..95 共 96 个 16 位 reg（519-614），8 bank×12 entry；写地址译码 writeAddrDec_k =
      128'h1 << io_waddr_k（615-617，7 位移位），bank 切片仅取 [11:0]..[95:84]（1792-2078），
      每 bank 三路地址切片经 DelayNWithValid_14 直通后按 entry 位展开 sx_entryWriteEnVec{b}_{e}_{p}
      （618-1193）；bank 写使能为 io_wen_p & |bank 切片（1803-2066），与 entry 位与非后进入
      always @(posedge clock)（1194-1675）。抽查边界映射：data_0..11 使用 vec0_0..11（1195-1254），
      data_12 使用 vec1_0 与 writeData_resp_pipMod_3..5（1255-1259），data_93/95 使用 vec7_9/11 与
      21..23（1660-1674），96 槽位与 3 写口对齐无越位；waddr 96..127 只置高位 96..127，不落入任何 bank 切片，
      不会写入或回绕槽位。每个 data_j 在上升沿以 3 路按位 OR 选择表达式写入
      （如 data_0 于 1196-1199），合法单热使能时仅一路生效，禁用口贡献 16'h0 且不改变未寻址槽位；
      同拍同地址多写会得到多端口数据按位 OR 的混合值，源断言 LoadQueueData.scala:128-132 未保留在生成 RTL。
      data 寄存器无同步/异步复位，仅 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT 开启时在 initial 块
      （1676-1790）赋随机初值；未写入槽位初值未定义。查询输出为纯组合：
      io_releaseMmask_2_j = io_releaseMdata_2 == data_j（2079-2174，j=0..95），
      io_releaseViolationMmask_p_j = io_releaseViolationMdata_p == data_j（2175-2462，p=0,1,2，j=0..95），
      已逐段核对全部 4×96 条赋值的数据索引、端口键与比较操作，无错位、无跨口串用、无位宽裁剪、无锁存器。
      写路径无流水寄存（三个 DelayN 叶子均直通），写入在首个采样上升沿后可见。静态未发现确定性 RTL 缺陷；
      需后续动态复核的疑点为 2-cycle 源注释与单拍可见性差异、未初始化槽位、以及出域输入行为。
  - path: LqPAddrModule/LoadQueueData.scala
    review: >-
      逐行审阅 240 行。LqRawDataModule 定义 io（42-60）、data = Reg(Vec(numEntries, gen)) 无 reset/初值（71）；
      写地址译码 UIntToOH（78）、bank 切片 selectBankMask（79-81）、s0_bankWriteEn（85-86）、
      DelayNWithValid/DelayN(..., numWDelay-1)（94-98）、entry 写使能 VecInit(...).asUInt.orR（113-114）、
      Mux1H 写数据（115）与 when(sx_entryWriteEn) 同步写入（116-118）；127-132 的 assert 只禁止
      同拍使能写口同地址，属 verification layer，生成 RTL 中确无 assert（SearchText 在 LqPAddrModule 目录仅命中本文件 130 行）。
      LqPAddrModule 类（136-181）在 enableCacheLineCheck=false、needCacheLineCheck=false 下：
      violationMmask(i)(j) 走 160 行完整相等分支但父块不消费；releaseViolationMmask(i)(j) 于 170 行、
      releaseMmask(i)(j) 于 178 行均为完整 gen 宽度相等比较。16 位 gen 与生成端口 16 位键一致，未见位宽或语义候选；
      releaseM port 0/1 与 violationMmask/violationCheckLine 的缺失由父块裁剪与配置关闭解释（见 S-PORTS-CROPPED-1）。
  - path: LqPAddrModule/LoadQueueRAR.scala
    review: >-
      逐行审阅 285 行。partial-address 编码 genPartialPAddr 输出 16 位（54-84）；103-113 以 numEntries=LoadQueueRARSize(96)、
      numRead/numWrite=LoadPipelineWidth(3)、numWBank=LoadQueueNWriteBanks(8)、numWDelay=1、numCamPort=3、
      enableCacheLineCheck=false、paddrOffset=0 实例化 LqPAddrModule；114 行 paddrModule.io := DontCare 后
      仅条件驱动 wen/waddr/wdata（149,165-167）与 releaseViolationMdata 0..2（227）、releaseMdata.takeRight(1)(0)（249-250），
      合法写索引来自 freeList 分配且各写口互异（143-167）；226-244 按口消费 releaseViolationMmask；
      249-258 只驱动并消费 releaseM 的 port 2（takeRight(1)(0)），解释生成端口仅 releaseM port 2。
      父块 allocated/released/robIdx/redirect 过滤、resp.valid 寄存及 RegNext 消费时序属父块责任，不在本 DUT 候选范围。
      123-124 行注释 “PAddr write needs 2 cycles” 与 numWDelay=1、生成 RTL 单上升沿可见及 design__cam.md:11 的
      “1 个上升沿”存在表述差异，保留两侧证据并登记 S-TIMING-2CYCLE-1，待设计 owner 确认与动态双相位复核。
candidates:
  - id: S-TIMING-2CYCLE-1
    source: LqPAddrModule/LoadQueueRAR.scala
    line: 124
    hypothesis: >-
      若父块注释 “PAddr write needs 2 cycles” 代表对 paddr 写入可见性的两拍契约，则生成 RTL 中 numWDelay=1、
      DelayNWithValid_14/17 与 DelayN_159 均为直通且 data_* 在首个采样上升沿更新（LqPAddrModule.sv:1194-1675,1791-2078），
      新键会在边沿 N 后立即参与组合查询而比期望早一拍，可能使父块 release/enqueue 比较提前命中。
    status: unconfirmed
    evidence: >-
      当前签名全量 results/20261225T164242Z-be82dbef（full_selection=true，seed=537762，signature
      099d0b1cadaf62f9729ff63a266e8f1c4af2f339a6d1ecc7ac534aac64452717）中，精确 nodeid
      tests/test_api_functional.py::test_write_visible_after_accepting_edge_with_pre_post_snapshots 为 PASS
      （S-TIMING-EDGE）。复用该轮原件 waveforms/main/dut-4.fst 的 WaveInfo 窗口 [0,7) 实际观察：t=2（上升沿前）
      data_23=0x1111，查询键 viol0=0x1111、viol1=0x2222、viol2=0x3333、release2=0x1111，mask 位 [23] 分别为
      1/0/0/1；t=3 接受 io_wen_0=1、io_waddr_0=23、io_wdata_0=0x2222 的上升沿后 data_23=0x2222，mask 位 [23]
      立即变为 0/1/0/0；t=4..6 空闲拍 data_23 与新键 mask 保持。该原件确认生成 RTL 在首个采样上升沿后即可见
      且无提前/迟到/额外拍，符合 numWDelay=1、DelayN* 直通与当前 inferred 的 CAM-TIMING 单沿语义；但无法替代对
      LoadQueueRAR.scala:123-124 “PAddr write needs 2 cycles” 注释是否另有所指（如父块分配流水）的独立合同确认。
      缺失证据：设计 owner 对注释含义与独立时序规格的确认（O-1/O-2）；下一实验：只有 owner 确认存在本模块两拍契约后
      才需在父块上下文构造父级对照，否则保持两侧证据为 open。
  - id: S-CONFLICT-OR-1
    source: LqPAddrModule/LqPAddrModule.sv
    line: 1196
    hypothesis: >-
      同拍多个使能写口写同一槽位时，生成 RTL 未保留 LoadQueueData.scala:128-132 的冲突断言，
      每个 data_j 的写入值为三路 (en ? wdata : 0) 的按位 OR（1196-1199 及后续 96 槽同构语句），
      非法冲突会静默写入端口数据的按位 OR 混合值而非报错或拒绝。
    status: out-of-domain
    evidence: >-
      承接范围：合法写地址由父块 freeList 分配且同拍互异（LoadQueueRAR.scala:143-167），源断言禁止同拍同地址多写
      （LoadQueueData.scala:127-132）；独立依据：design__cam.md:19-20 明确同地址同拍多写为源码禁止的非法输入、
      不要求 RTL 提供定义外优先级，设计规格 CAM-DOMAIN 与待确认项 O-4 将其列为出域。
      当前签名全量 results/20261225T164242Z-be82dbef 中，
      tests/test_scenario_templates.py::test_legal_boundary_addresses_and_distinct_multiport_writes（S-DOMAIN-LEGAL-BOUNDS）、
      tests/test_api_selftest.py::test_transactions_validate_legal_domain_and_fields 与
      tests/test_env_selftest.py::test_transactions_reject_illegal_requests 均为 PASS，只证明合法互异多写被正确接受、
      非法同址请求在事务构造边界被拒绝；未对同拍同地址多写执行任何合法正向比较，不据此判定合法功能失败。
      后续若需覆盖须先取得 O-4 独立优先级判据并更新规格、重新盘点。
  - id: S-WADDR-RANGE-1
    source: LqPAddrModule/LqPAddrModule.sv
    line: 615
    hypothesis: >-
      io_waddr_k 为 7 位而 writeAddrDec_k = 128'h1 << io_waddr_k 只把 96..127 映射到译码高 96 位；
      所有 bank 切片仅取 [11:0]..[95:84]（1792-2078），因此使能口给出 waddr 96..127 时不落入任何 bank/entry，
      写入被静默忽略且不会别名到 0..95 槽位。
    status: out-of-domain
    evidence: >-
      承接范围：合法地址 0..95 由父块 freeList 分配保证（LoadQueueRAR.scala:143-167）；
      独立依据：design__cam.md:19-20 与设计规格 CAM-DOMAIN / OP-WADDR-DOMAIN 声明 waddr>=96 为越界出域，
      O-4 待用户确认。当前签名全量 results/20261225T164242Z-be82dbef 中，
      tests/test_scenario_templates.py::test_legal_boundary_addresses_and_distinct_multiport_writes 为 PASS
      （合法 0/95 与 bank 边界、无 96..127 注入），tests/test_api_selftest.py::test_transactions_validate_legal_domain_and_fields
      与 tests/test_env_selftest.py::test_transactions_reject_illegal_requests 为 PASS（waddr=96 在构造边界被拒绝）。
      不构造越界正向激励，不作为正向 PASS 依据；若需越界语义须先取得 O-4 独立判据。
  - id: S-INIT-UNWRITTEN-1
    source: LqPAddrModule/LqPAddrModule.sv
    line: 1681
    hypothesis: >-
      data_0..95 无 reset，只有 RANDOMIZE_REG_INIT 定义时 initial 块（1676-1790）才赋予随机初值；
      未先合法写入的槽位在仿真中可能默认为 0 或随机值，查询键若巧合等于这些值会把未写槽位报告为命中，
      使直接比较未写槽位的测试出现假通过或假失败。
    status: unconfirmed
    evidence: >-
      CAM-INIT 在 derive 模式为 open（O-1/O-2/O-4 待确认），无设计 owner 对未初始化槽位读取语义的确认。
      当前签名全量 results/20261225T164242Z-be82dbef 中，精确 nodeid
      tests/test_api_functional.py::test_init_preamble_masks_unwritten_slots_and_establishes_state 为 PASS
      （S-INIT-PREAMBLE）。复用该轮原件 waveforms/main/dut-13.fst 的 WaveInfo 窗口 [0,8) 实际观察：t=0..3
      空拍期间 data_0=0x0761、data_95=0x20AD（非零随机初值，非仿真器 0 值），查询键 0x1234 的 mask 位 0/95 为 0，
      但测试以 model.written_bitmask()=0 屏蔽未写槽位、不作正向断言；t=4..5 对槽 0、95 执行合法写 0x1234 后
      data_0/data_95 更新且 mask 位 0/95 置 1、测试通过。该原件证明当前测试不依赖仿真器 0 初值，但不证明未写槽位
      初值/查询语义；若查询键恰好等于未写槽位随机值仍可能命中。缺失证据：设计 owner 对无 reset 初值语义与上电要求的
      确认；下一实验：待 owner 明确语义后补充相应对照（或 reset/初始化契约），在此之前仅比较已合法写入槽位。
  - id: S-PORTS-CROPPED-1
    source: LqPAddrModule/LqPAddrModule.sv
    line: 46
    hypothesis: >-
      生成模块端口仅导出 releaseM port 2 与 releaseViolationM ports 0/1/2，缺少源接口定义的
      releaseM ports 0/1、violationMmask、violationCheckLine 以及 ren/raddr/rdata；
      若上游存在未被识别的消费者依赖这些字段，其正确性在本 DUT 端口层面无法观察或证明。
    status: out-of-domain
    evidence: >-
      承接范围：父块 LoadQueueRAR.scala:114 对 paddrModule.io 使用 DontCare，只驱动并消费
      releaseMdata/releaseMmask 的 takeRight(1)(0)（249-258）与 releaseViolationM 0..2（226-244），
      配置 enableCacheLineCheck=false、paddrOffset=0（111-112），无 rdata 消费者；独立依据：
      实际生成端口清单 LqPAddrModule.sv:46-445 与 design__cam.md:11,15 的 cam_rar/cam_raw/cam_mask 边界表。
      当前签名全量 results/20261225T164242Z-be82dbef 中，
      tests/test_api_functional.py::test_four_query_ports_are_independent_in_same_window 为 PASS，
      仅覆盖实际导出的 4 个查询口（releaseViolationM 0/1/2 与 releaseM 2）；被裁剪端口无观察点，不能计为已测，
      也不是遗漏；releaseM port 0/1、CAM-SCOPE/CAM-BYTES、同步读与复位不在本 DUT 正向覆盖范围。
```

## 动态复核记录（阶段 16）

本阶段逐项复核 5 个候选的合法可达性、独立要求/依据与现有原件，未修改 RTL、规格、测试或覆盖定义，也未新增仿真运行。

- 复用基线：`UTProject(action="runs")` 与 `ut_project/results/LqPAddrModule-runs.json` 确认当前签名全量为 `results/20261225T164242Z-be82dbef`（order=107，full_selection=true，seed=537762，receipt signature `099d0b1cadaf62f9729ff63a266e8f1c4af2f339a6d1ecc7ac534aac64452717`）；该轮 `cases.json`/`manifest.json` 为 33/33 PASS、0 FAIL、0 UNCERTAIN，无当前失败 nodeid。
- S-TIMING-EDGE 原件：`tests/test_api_functional.py::test_write_visible_after_accepting_edge_with_pre_post_snapshots` PASS（waveform `results/20261225T164242Z-be82dbef/waveforms/main/dut-4.fst`）。WaveInfo 窗口 [0,7) 显示 t=2 上升沿前槽 23 的 `data_23=0001000100010001`（0x1111），mask 位 [23] 对 viol0(0x1111)/viol1(0x2222)/viol2(0x3333)/release2(0x1111) 为 1/0/0/1；t=3 接受新键写入后 `data_23=0010001000100010`（0x2222），mask 位 [23] 为 0/1/0/0；t=4..6 空闲拍保持。动态确认单沿可见，未观察到两拍延迟。
- S-INIT-PREAMBLE 原件：`tests/test_api_functional.py::test_init_preamble_masks_unwritten_slots_and_establishes_state` PASS（waveform `results/20261225T164242Z-be82dbef/waveforms/main/dut-13.fst`）。WaveInfo 窗口 [0,8) 显示 t=0 初值 `data_0=0000011101100001`（0x0761）、`data_95=0010000010101101`（0x20AD）非零，空拍期间测试以 `written_bitmask()=0` 屏蔽未写槽位；t=5 合法写入槽 0/95 后 `data_0=data_95=0001001000110100`（0x1234）且 mask 位 0/95 置 1。动态确认测试不依赖 0 初值，但未写槽位语义仍未定义。
- 其余三个出域候选未新增动态实验；合法域与已导出端口行为仅由 `test_legal_boundary_addresses_and_distinct_multiport_writes`、`test_four_query_ports_are_independent_in_same_window` 及事务/环境自检的 PASS 结果支持，不能外推到出域输入或未导出端口。
- 结论：无候选满足 `rtl` 的已确认 requirement + 失败 nodeid + waveform_evidence 条件，也没有当前 FAIL 可发布 Bug；未制造波形或 Bug 占位。

## 逐源分析补充

### DelayN 直通叶子

`DelayNWithValid_14.sv`、`DelayNWithValid_17.sv`、`DelayN_159.sv` 均只有单条连续赋值（各自第 7 行），没有时钟、寄存器或复位。它们对应 `LoadQueueData.scala:94-98` 在 `numWDelay=1` 下 `DelayNWithValid(..., 0)` / `DelayN(..., 0)` 的退化结果，因此父块注释的 2 拍与生成 RTL 的 1 个上升沿可见之间的差异不能归因于叶子延迟链；该差异记录为 S-TIMING-2CYCLE-1，保持 `unconfirmed`。

### 写路由与槽位映射

- 译码：`writeAddrDec_0/1/2 = 128'h1 << io_waddr_0/1/2`（`LqPAddrModule.sv:615-617`），7 位地址覆盖 0..127。
- bank 切片：bank b 使用 `[12*b+11 : 12*b]`，共 8×12=96 位；实例 `sx_bankWriteAddrDec_resp_pipMod_{3b+p}` 与 `sx_bankWriteEn_delay_{3b+p}`（1791-2078）均按 `writeAddrDec_p` 与 `io_wen_p` 成对连接。
- entry 写使能：`sx_entryWriteEnVec{b}_{e}_{p} = sx_bankWriteEn_delay_{3b+p} & addrDecResp_{3b+p}[e]`（618-1193）。
- 存储更新：`always @(posedge clock)`（1194-1675）对每个 `data_j`（j 对应 bank b、entry e）在任一使能成立时写入三路按位 OR 选择值；合法单热使能下等价于单口写。
- 边界抽查：`data_0..11` 用 `sx_entryWriteEnVec0_0..11`（1195-1254）；`data_12` 用 `sx_entryWriteEnVec1_0` 及 `_3/_4/_5` 写数据（1255-1259）；`data_93` 用 `vec7_9`（1660-1664）；`data_95` 用 `vec7_11`（1670-1674）。与 96 槽位布局一致。

### 查询输出与观察点精度（observation-precision 方法）

按三向核对（规格语义 / 源码读写者 / 实际导出端口）整理，已与 `ut_project/docs/spec/design/LqPAddrModule.md` 的 OP 表对齐：

| id | 语义/位宽 | 源码读写者 | 实际端口 | 判断 | 对静态结论的影响 |
|---|---|---|---|---|---|
| OP-KEY16 | 16 位完整相等比较键 | `genPartialPAddr` 16 位（`LoadQueueRAR.scala:54-84`）；`releaseMdata/releaseViolationMdata === data(j)`（`LoadQueueData.scala:168-180`） | `io_wdata_k[15:0]`、`io_releaseMdata_2[15:0]`、`io_releaseViolationMdata_p[15:0]` | 宽度一致、完整导出 | 四口比较赋值已逐条核对（2079-2462），无裁剪或错位候选 |
| OP-RELEASE-PORT | 源 `numCamPort=3` 生成 releaseM 三套逻辑 | 父块仅用 `takeRight(1)(0)`（`LoadQueueRAR.scala:249-258`） | 仅 `io_releaseMdata_2`/`io_releaseMmask_2_*` | 有理由裁剪 | releaseM port 0/1 不计为已测，记为 S-PORTS-CROPPED-1（out-of-domain） |
| OP-READ-PORTS | `numRead=3` 同步读 | 父块 `paddrModule.io := DontCare`（114），无 rdata 消费者 | 无 `ren/raddr/rdata` | 当前配置无消费者 | 不声明同步读/read-enable 已验证 |
| OP-VIOLATIONM | `enableCacheLineCheck=false`，`paddrOffset=0` | 父块不消费 violationM | 无 `violationMmask/violationCheckLine` | 配置禁用 | CAM-SCOPE 不适用；不声明 cacheline 比较已验证 |
| OP-RESET/INIT | 源 `data = Reg(Vec(...))` 无初值（`LoadQueueData.scala:71`） | 无 reset 驱动 | 无 reset 端口；仅可选 random initial（1676-1790） | 无此义务 | 初值未定义，记为 S-INIT-UNWRITTEN-1（unconfirmed） |
| OP-WADDR-DOMAIN | 7 位地址 0..127，仅 96 槽 | 父块 freeList 分配 0..95（`LoadQueueRAR.scala:143-167`） | `io_waddr_k[6:0]` | 越界出域 | 记为 S-WADDR-RANGE-1（out-of-domain），不纳入正向覆盖 |
| OP-CONFLICT | 源 assert 禁止同拍同地址多写 | 父块分配互异槽位 | 生成 RTL 保留 3 路 OR 选择但无 assert | 非法输入出域 | 记为 S-CONFLICT-OR-1（out-of-domain） |

## 后续实验

1. **S-TIMING-2CYCLE-1（unconfirmed）**：现有 `S-TIMING-EDGE` 动态原件已确认生成 RTL 单沿可见并与 inferred CAM-TIMING 一致；剩余缺项是设计 owner 对 `LoadQueueRAR.scala:123-124` 注释含义与独立时序规格的确认（O-1/O-2）。确认前保留 Scala 注释与生成 RTL/动态快照两侧证据；若 owner 确认存在本模块两拍契约，再在父块上下文构造父级对照，不把当前 PASS 当作规格确认。
2. **S-INIT-UNWRITTEN-1（unconfirmed）**：现有 `S-INIT-PREAMBLE` 动态原件已确认未写槽位被 `written_bitmask` 屏蔽、前态由合法写建立且实测初值非零；未写槽位初值/查询语义仍为 open（CAM-INIT、O-1/O-2/O-4）。下一实验依赖 owner 明确无 reset 初值与上电语义后补充对照；此前继续仅比较已写槽位。
3. **出域候选（out-of-domain）**：`S-CONFLICT-OR-1`、`S-WADDR-RANGE-1`、`S-PORTS-CROPPED-1` 不作为合法正向刺激；若用户确认 O-4 或上游消费者变化（例如启用 cacheline 检查、消费 releaseM port 0/1 或 rdata），需重新盘点、更新规格与场景后再补充实验。
4. **查询一致性**：四个导出查询口的 96 位比较赋值已由静态逐条核对，并在当前签名全量中由 `S-MATCH-VIOL`、`S-MATCH-RELEASE`、`S-MATCH-KEY-BOUNDARY`、`S-PORTS-INDEP` 的真实运行与独立模型逐位比较通过；本阶段未重新仿真，引用同一全量原件。

## 静态审查结论与残余

- 已逐文件审阅 6 份盘点 RTL/Scala 来源；`LqPAddrModule.sv` 的控制（写使能门控、bank/entry 路由、无 reset）、状态（96×16 位 data 寄存器，仅上升沿条件更新）、位宽（7 位地址、12 位 bank 切片、16 位键、4×96 单比特 mask）与时序（组合查询、1 个上升沿写入可见、DelayN 直通）均已对照设计规格检查；阶段 16 逐项复核 5 个候选并复用当前签名全量动态原件，未发现已确认的确定性 RTL 缺陷，也没有将出域或未确认项写成已确认 Bug。
- 候选保留：S-TIMING-2CYCLE-1（unconfirmed，已有当前全量 S-TIMING-EDGE 精确 nodeid 与 dut-4.fst 实际观察，剩余 O-1/O-2 合同确认）、S-INIT-UNWRITTEN-1（unconfirmed，已有当前全量 S-INIT-PREAMBLE 精确 nodeid 与 dut-13.fst 实际观察，剩余初值语义确认）、S-CONFLICT-OR-1（out-of-domain）、S-WADDR-RANGE-1（out-of-domain）、S-PORTS-CROPPED-1（out-of-domain）。当前签名全量无 FAIL、无待发布 Bug；本阶段未新增仿真运行，全部动态依据来自 results/20261225T164242Z-be82dbef 原件。
- 依据限制：当前为 derive 模式，无设计 owner 批准的独立规格；现有文档基线与锁定 RTL 的版本对应关系仍为 O-1/O-2/O-3/O-4 待确认事项。本审查结论不构成硬件验收通过。
