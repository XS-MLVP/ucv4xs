
# LqMaskModule 静态候选审查

## 逐源与待确认事项

本轮在 derive 模式下对照 `ut_project/docs/spec/design/LqMaskModule.md` 与验证规格，逐文件审阅真实 RTL 与 Scala 来源。观察精度三向核对（规格语义、源码读写者、实际端口）未发现端口位宽裁剪或缺失接线；优化删除的 `ren/raddr/rdata`、`release*` 与 `reset` 无端口且父块未使用，保持范围外。M-INIT 无 reset 与初值语义保持 open。

2026-12-25 静态候选动态验证复核：以当前签名全量 `results/20261225T145505Z-acf966db`（20 PASS：13 功能 + 7 selftest；receipt seed 829034，manifest committed，functional_groups=10，functional-coverage.json coverage=100.0 且 covered=true）、登记构建 `results/build-20261225T131834Z-3e1cc72d/build.json`（rtl_defines=[]）、当前 `tests/test_api_functional.py`、`checker.py`、`transactions.py` 与 `env/__init__.py` 为原件，逐项复核 6 个候选的合法可达性、独立要求与现有证据。S-TIMING-1、S-WRITE-1、S-HOLD-1 由现有真实 DUT 运行加独立 SlotModel 与完整 2×56 位比较给出针对原假设的反证，更新为 `ruled-out` 并限定适用范围（复用当前签名全量，未新增仿真）；S-INIT-1 因 M-INIT 为 open、无独立初值语义、当前构建未定义 RANDOMIZE_REG_INIT 且测试按 known_slots 屏蔽未写槽位，现有原件不能区分，保持 `unconfirmed` 并写清缺失与下一实验；S-CONFLICT-1、S-OOB-1 保持 `out-of-domain`，依据独立于动态结果的源码 assert 与父块 freeList 合法域，当前合法场景未驱动这些非法输入，不以全量 PASS 作为其通过依据。当前运行无失败节点，未将任何候选记为 `rtl`，因此无需波形窗口证据，也不宣称整体硬件通过。

```yaml
kind: static_review
dut: "LqMaskModule"
candidates:
- id: S-TIMING-1
  source: LqMaskModule/LqMaskModule.sv
  line: 1015
  hypothesis: bank 写使能 DelayN_8 每拍无条件更新，而 bank 地址 one-hot 与写数据 DelayNWithValid 仅在 io_wen 有效时更新；当写使能撤销或毒化、或在途写与禁用拍交错时，可能使地址、数据与使能相位错开，导致 N 后提前可见、N+1 后迟到或禁用拍误写。
  status: ruled-out
  evidence: >-
    针对原假设的合法序列已由现有真实 DUT 运行反证。当前签名全量 results/20261225T145505Z-acf966db（20 PASS，seed 829034，manifest committed）中
    tests/test_api_functional.py::test_api_timing_edges_and_query_combination（T-EDGE-PAIR/T-QUERY-COMBO）在 N/N+1 的 pre/post 双相位要求 N 后旧键可见、N+1 前依旧、N+1 后新键可见，拒绝提前与迟到；
    tests/test_api_functional.py::test_api_pipeline_drain_no_late_writes（T-PIPE-DRAIN）对连续三拍写后逐拍排空并追加空闲拍，确认无迟到写；
    tests/test_api_functional.py::test_api_hold_idle_and_mixed_poison（H-MIXED-POISON）覆盖 N 拍写 A、N+1 拍禁用毒化与写 C 并存、N+2 可见，确认禁用毒化不产生误写且 A/C 各按 N+1/N+2 原时间出现；
    tests/test_api_functional.py::test_api_constrained_random_history（R-RANDOM，固定种子 0x5EED1234）在 32 拍含 0 至 3 路写与禁用毒化地址/数据的合法历史上逐拍与独立 SlotModel 比较完整 2×56 位。
    独立判据 SlotModel 仅由合法请求历史按 N 后旧值、N+1 后新值排队推导 expected，不读取 DUT 内部 data 或 DelayN 寄存器；任何提前、迟到或禁用拍误写都会在 pre/post 全 112 位比较中表现为不匹配，但以上节点全部 PASS。静态复核亦确认地址/数据仅在有效沿捕获而 bank 使能在禁用拍输入 0，与动态结果一致。结论仅针对原假设所述合法使能撤销/毒化与在途写交错范围，不泛化为所有未测时序组合。
- id: S-WRITE-1
  source: LqMaskModule/LqMaskModule.sv
  line: 301
  hypothesis: 8 bank × 7 项的非 2 幂切分及 writeAddrDec bits[63:56] 未接入可能导致边界槽位 0/6/7/13/14/48/49/55 路由错位、丢写或别名污染相邻槽位。
  status: ruled-out
  evidence: >-
    针对原假设的合法 0..55 槽位路由已由现有真实 DUT 运行反证。当前签名全量 results/20261225T145505Z-acf966db（20 PASS，seed 829034，manifest committed）中
    tests/test_api_functional.py::test_api_all_write_ports_all_slots（W-SINGLE-ALL/P-WRITE-ALL）由三个写口各自遍历 0..55 全部 56 个槽位，禁用口携带毒化，每拍在驱动后与上升沿后比较两查询口完整 112 位与独立 SlotModel 的 56×16 位期望；
    tests/test_api_functional.py::test_api_bank_multi_and_boundary_aliases（W-BANK-MULTI/W-BOUNDARY-ALIAS）覆盖 8 个 bank 的同 bank 3 口并行写与跨 bank 并行写，并逐一写入 16 个 bank 边界槽位 0/6/7/13/14/20/21/27/28/34/35/41/42/48/49/55，比较后仅目标槽位变化、无相邻槽位别名污染或丢写；
    tests/test_api_functional.py::test_api_constrained_random_history（R-RANDOM）在固定种子合法随机写入下逐拍全池比较一致。
    manifest 显示 functional_groups=10 且 coverage_complete=true，functional-coverage.json 为 coverage=100.0、covered=true；bank b 切片 writeAddrDec[7b+6:7b] 与槽位 7b..7b+6 的静态核对和动态结果一致。结论限定于合法槽位 0..55 的路由与别名假设；越界地址 56..63 的假设另列 S-OOB-1 且保持出域。
- id: S-HOLD-1
  source: LqMaskModule/LqMaskModule.sv
  line: 1000
  hypothesis: 禁用写口时 DelayNWithValid 保持旧地址/数据而 DelayN_8 清零使能；若禁用口毒化 waddr/wdata 与在途写交错或使能重新拉高，可能污染槽位或使在途写未按原时间完成。
  status: ruled-out
  evidence: >-
    针对原假设的禁用毒化与在途写交错合法序列已由现有真实 DUT 运行反证。当前签名全量 results/20261225T145505Z-acf966db（20 PASS，seed 829034，manifest committed）中
    tests/test_api_functional.py::test_api_hold_idle_and_mixed_poison（H-IDLE-POISON/H-MIXED-POISON）在全禁用毒化拍使用边界地址 0/6/7/13/48/49/55、waddr=63、全 1 与变化数据，确认所有既有键保持不变；在混合拍中 N 拍 port0 写 A、port1/port2 禁用毒化到 B/A，N+1 拍 port0 禁用毒化而 port1 写 C、port2 禁用毒化到 C，N+2 排空，逐相位完整比较 2×56 位确认毒化目标槽位无污染且 A 在 N+1、C 在 N+2 各可见一次；
    tests/test_api_functional.py::test_api_all_write_ports_all_slots 与 tests/test_api_functional.py::test_api_constrained_random_history 也在禁用口携带毒化地址/数据的每拍与独立 SlotModel 比较完整 112 位；expected 仅来自合法解释的请求历史排队，不读取 DUT 内部保持寄存器。
    静态复核确认禁用拍 DelayN_8 捕获 0 使下一沿不写 data，而地址/数据寄存器的保持值不产生使能。结论限定于已测合法禁用毒化与在途写交错范围，不泛化为其他未测并发组合。
- id: S-CONFLICT-1
  source: LqMaskModule/LoadQueueData.scala
  line: 130
  hypothesis: 同拍同地址多写被源码 assert 禁止但生成 RTL 未保留，实现按位 OR 合并写数据而非定义优先级；若上层误用该输入会得到非合同值。
  status: out-of-domain
  evidence: >-
    保持 out-of-domain，依据来自独立于动态 PASS 的源码与上游合同：LoadQueueData.scala:127-132 以 assert 禁止同拍同地址多写，LoadQueueRAW.scala:137-163 的 freeList 分配互异槽位且同拍启用地址互斥，design 规格第 44/91 行将同拍同地址多写列为非法域，transactions.py:123-131 在构造期拒绝重复启用地址。
    本层生成 RTL 的按位 OR 合并（如 LqMaskModule.sv:640-645）仅为实现观察，不作为功能要求或通过依据；当前签名全量 results/20261225T145505Z-acf966db（20 PASS）的合法场景均未启用重复地址，因此不能为其提供支持或反证。承接：由设计 owner 与上层 LoadQueueRAW 明确冲突语义前，该输入不纳入合法功能、覆盖或通过范围。
- id: S-OOB-1
  source: LqMaskModule/LqMaskModule.sv
  line: 301
  hypothesis: waddr=56..63 时 writeAddrDec 的 bits[63:56] 不接入任何 bank，写入被静默忽略；若合法 producer 可产生越界地址则发生丢写。
  status: out-of-domain
  evidence: >-
    保持 out-of-domain，依据来自独立于动态 PASS 的源码与上游合同：LoadQueueRAW.scala:145,157,162 的 freeList 分配槽位 0..55，design 规格第 44/90 行将启用写口越界地址 56..63 列为非法域，transactions.py:61-66 对启用写口拒绝越界地址而仅允许禁用口携带 63 毒化。
    静态确认 writeAddrDec 的 bits[55:0] 接入 8 个 bank 切片且最高到 [55:49]，bits[63:56] 无消费者，启用越界地址时所有 bank 写使能为 0 而表现为忽略写入；当前签名全量 results/20261225T145505Z-acf966db（20 PASS）不含启用越界地址，故不作为功能场景或通过依据。承接：地址合法性由上层 freeList 合同负责，如需定义越界地址行为须设计 owner 独立明确后另立场景。
- id: S-INIT-1
  source: LqMaskModule/LqMaskModule.sv
  line: 922
  hypothesis: 无 reset 端口，data_0..55 与流水寄存器初值未定义；若寄存器随机初始化，启动首拍 data 更新可能依据未初始化流水输出写入非预期槽位，仅施加空闲拍不必然阻止首拍写入。
  status: unconfirmed
  evidence: >-
    保持 unconfirmed，现有原件不能区分原假设。已核对：端口 46-171 无 reset，data_0..55 初值块 LqMaskModule.sv:922-996 与 DelayN_8/DelayNWithValid_62/DelayNWithValid_113 的初始化块均仅在 RANDOMIZE_REG_INIT 宏下赋值；登记构建 results/build-20261225T131834Z-3e1cc72d/build.json 的 options.rtl_defines 为空且 picker export 命令未定义 RANDOMIZE_REG_INIT，因此当前签名全量 results/20261225T145505Z-acf966db（20 PASS，seed 829034）没有覆盖随机初值分支；测试以 known_slots 屏蔽未写槽位（checker.py:59-63,95-121），空闲拍或写满 56 槽位后不能区分上电初值与合法写入，也无法观察首个上升沿是否依据未初始化流水写入槽位；design 规格 M-INIT 仍为 open（design/LqMaskModule.md:202-209）。缺失证据：设计 owner 对 M-INIT 上电初值与流水有效语义的独立依据，以及能够区分该假设的初值配置与观测。下一实验：取得 M-INIT 独立合同后，按确认的初值模式重建并在首个空闲上升沿前后及全 56 槽位重建中按合同成对比较；在此之前保持 unconfirmed 且 M-INIT 不计入通过范围。
sources:
- path: LqMaskModule/LqMaskModule.sv
  review: 逐项核对端口 46-171（1 clock、3 写口 wen/waddr[5:0]/wdata[15:0]、2 查询口 violationMdata[15:0]、2×56 组合输出；无 reset/读口/release 口）、地址 one-hot 301-303、bank 切片与 24 组流水 997-1404（bank b 取 writeAddrDec[7b+6:7b]，b=0..7，对应槽位 7b..7b+6；DelayNWithValid_62 地址、DelayN_8 bank 写使能、DelayNWithValid_113 数据均延迟 1 拍，data 寄存器再于下一 posedge 更新形成 N 后旧值、N+1 后新值的两拍可见性）、data_0..55 更新 640-921（每槽位三写口使能 OR 归约，合法域下 one-hot 唯一命中，同拍同地址多写为按位 OR 合并）、初值块 922-996（无 reset，仅条件随机初始化，M-INIT open）、查询输出 1405-1516（io_violationMmask_i_j = |(violationMdata_i & data_j)，两查询口独立且纯组合）。边界槽位 0/6/7/13/14/48/49/55 与 bank/entry 下标一致；未发现位宽裁剪或缺失接线。候选见 S-TIMING-1、S-WRITE-1、S-HOLD-1、S-CONFLICT-1、S-OOB-1、S-INIT-1；动态复核结果见各候选 evidence。
- path: LqMaskModule/DelayNWithValid_113.sv
  review: 逐项核对 46-77 行：16 位寄存器 res_bits 仅在 io_in_valid 有效时于 posedge 捕获 io_in_bits，io_out_bits 直接输出寄存器值，无复位。对应 LoadQueueData.scala:97-98 的 DelayNWithValid(io.wdata(w), io.wen(w), numWDelay-1)，有效时延迟 1 拍、无效时保持旧值。位宽 16 与 wdata 及 data_0..55 一致，无裁剪或缺失端口；初值未定义归入 M-INIT/S-INIT-1。
- path: LqMaskModule/DelayNWithValid_62.sv
  review: 逐项核对 46-77 行：7 位寄存器 res_bits 在 io_in_valid 有效时于 posedge 捕获 io_in_bits，io_out_bits 直接输出，无复位。7 位对应单 bank 7 项 one-hot 地址切片，对应 LoadQueueData.scala:94-95 的 DelayNWithValid(s0_bankWriteAddrDec(w), io.wen(w), numWDelay-1)；有效时延迟 1 拍、无效保持。实例在 LqMaskModule.sv 按 8 bank × 3 写口连接对应 [7b+6:7b] 切片（997-1404），无位宽裁剪。
- path: LqMaskModule/DelayN_8.sv
  review: 逐项核对 46-74 行：1 位寄存器 REG 每个 posedge 无条件捕获 io_in，io_out=REG，无复位。对应 LoadQueueData.scala:96 的 DelayN(s0_bankWriteEn(w), numWDelay-1)。在 LqMaskModule.sv 中 io_in 为 io_wen_w 与对应 bank 地址切片 OR 归约相与（如 1015-1029、1066-1080 等），提供与地址/数据延迟寄存器对齐的 1 拍写使能。无位宽裁剪；无条件更新与 DelayNWithValid 保持行为的相位差已由 S-TIMING-1/S-HOLD-1 动态复核针对合法序列反证。
- path: LqMaskModule/LoadQueueData.scala
  review: 逐项核对类与参数 32-69、data 寄存器 71、写地址 one-hot 与 selectBankMask 78-81、写流水 82-125、同拍同地址多写 assert 127-132、LqMaskModule 比较语义 210-240。LqMaskModule 继承 LqRawDataModule，比较为 (violationMdata(i) & data(j)).orR（223）；release 比较 228-239 在生成 RTL 中已被优化删除且父块未使用。numWDelay=2 时 DelayNWithValid/DelayN 延迟 numWDelay-1=1，data 在下一沿更新，支持两拍可见性。assert 未在生成 RTL 保留，Mux1H/OR 合并语义是 S-CONFLICT-1 的非法域依据。
- path: LqMaskModule/LoadQueueRAW.scala
  review: 逐项核对实例参数 105-113（gen=UInt((VLEN/8).W)=16、numEntries=LoadQueueRAWSize=56、numWrite=3、numWBank=LoadQueueNWriteBanks=8、numWDelay=2、numCamPort=StorePipelineWidth=2）、写口驱动 137-163（仅 needEnqueue(w) && enq.ready 时 wen=1，waddr 来自 freeList 分配槽位 0..55 且同拍互异，wdata=enq.bits.mask）、查询驱动与消费 305-316（violationMdata 由 RegEnable(storeIn.bits.mask, valid) 驱动，violationMmask 与地址 CAM 结果相与后再由父块过滤选择）。确认本层合法输入域、禁用拍 DontCare 以及越界/同地址多写为非法域；allocated/年龄/redirect 过滤与最老选择不在本层。未新增本层缺陷候选。
```

## 动态复核结论与后续实验

- S-TIMING-1：已由当前签名全量 `results/20261225T145505Z-acf966db` 的 `tests/test_api_functional.py::test_api_timing_edges_and_query_combination`、`test_api_pipeline_drain_no_late_writes`、`test_api_hold_idle_and_mixed_poison` 与 `test_api_constrained_random_history`（独立 SlotModel、N/N+1 pre/post 完整 112 位比较）反证，状态更新为 `ruled-out`；范围为合法使能撤销/毒化与在途写交错序列。
- S-WRITE-1：已由当前签名全量 `results/20261225T145505Z-acf966db` 的 `test_api_all_write_ports_all_slots`、`test_api_bank_multi_and_boundary_aliases` 与 `test_api_constrained_random_history`（3 写口 × 56 槽位、16 个边界槽位、完整 112 位比较）反证，状态更新为 `ruled-out`；越界地址部分另列 S-OOB-1。
- S-HOLD-1：已由当前签名全量 `results/20261225T145505Z-acf966db` 的 `test_api_hold_idle_and_mixed_poison`、`test_api_all_write_ports_all_slots` 与 `test_api_constrained_random_history`（全禁用毒化、混合禁用毒化与在途写交错、完整 112 位保持比较）反证，状态更新为 `ruled-out`。
- S-CONFLICT-1 / S-OOB-1：保持 `out-of-domain`，承接为设计 owner 与上层 LoadQueueRAW 的合法域合同；当前合法场景不驱动这些输入，不作为功能要求或通过依据。
- S-INIT-1：保持 `unconfirmed`。缺失 M-INIT 上电初值与流水有效语义的独立合同，以及能定义/扰动寄存器初值的构建与观测；下一实验是在设计 owner 确认 M-INIT 后按确认初值模式重建，并对首个空闲上升沿前后及全 56 槽位重建做合同对照。当前构建 `results/build-20261225T131834Z-3e1cc72d/build.json` 未定义 RANDOMIZE_REG_INIT，现有全量只证明已写槽位在合法历史下的行为。
