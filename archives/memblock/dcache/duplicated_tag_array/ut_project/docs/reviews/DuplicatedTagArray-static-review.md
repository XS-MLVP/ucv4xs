
# DuplicatedTagArray 静态候选审查

本文件记录阶段 static_bug_analysis 对已盘点 RTL 的逐文件静态审阅，以及阶段 static_bug_validation 的逐候选动态复核。依据为 `ut_project/docs/spec/design/DuplicatedTagArray.md`（需求保持 inferred/open，未签核）、`ut_project/docs/spec/verification/DuplicatedTagArray.md`、`guide_doc/ut_static_review.md`、`guide_doc/ut_waveform.md` 及输入清单 `ut_project/results/input_inventory.json`。动态复核复用当前签名全量 `results/20261225T120504Z-3014e1f4`（53/53 PASS、0 FAIL，seed 751332，build `2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7`）；所有 requirements 仍为 inferred/open，故本轮没有候选达到 `rtl` 根因确认，未改写任何静态候选标签冒充完成。

## 动态复核

当前签名全量 `results/20261225T120504Z-3014e1f4` 来自 `ut_project/results/20261225T120504Z-3014e1f4/receipt.json`（manifest `tests.PASS=53`、无 FAIL、`coverage_complete=true`、`functional_groups=5`）。该运行 `waveforms={}`，未录制波形；本轮没有任何候选满足 `rtl` 所需的“已确认 requirement + 真实失败 nodeid + WaveInfo 窗口”条件，因而不声称 `waveform_evidence`。若后续 owner 确认某候选为真实违约，需针对该失败 nodeid 重新定向运行采集波形，并按 `guide_doc/ut_waveform.md` 记录 `signal_groups`、`at_time` 与 `values`；不能用当前无波形全量代替根因证据。

逐项复核使用现有全量中的真实 nodeid（`tests/test_api_functional.py::...`）与原 RTL 行号：S-MBIST-ADDR、S-MBIST-VIS、S-MBIST-READ-LAT、S-SCAN-WRITE-DROP 已有 characterization/active 用例动态观察但缺独立合同，保持 `unconfirmed`；S-RESP-WRITE-POLLUTE 以写拍/冲突拍/紧邻读用例的实际断言反证，保持 `ruled-out`；S-MBIST-ILLEGAL-STALE 保持 `out-of-domain`；其余候选分别缺 owner 合同、非法域前提或可观察端口，保持 `unconfirmed` 并写明下一实验。本轮未新增全量或定向仿真，也未改动测试、模型、环境或覆盖定义。

## 逐源审阅

审阅覆盖输入清单列出的全部 11 个 RTL/源码文件，逐项检查控制状态、位宽裁剪、时序、跨模块连接和 DFT/功能交互。三向核对（规格语义、源码读者/写者、实际生成端口）发现若干观察缺口：端口 0..2 读 ready 未导出、无读 way_en、无写 ready/vaddr、无响应 valid、MBIST addr/addr_rd 路径差异、ECC 缺少独立依据，均保留在候选或有界事项中，不以端口现状改写要求。

```yaml
kind: static_review
dut: DuplicatedTagArray
sources:
  - path: DuplicatedTagArray/ClockGate.sv
    review: "逐行核对锁存式 ICG：CK 为低时 EN=TE|E，Q=CK&EN；功能模式下 TE 由 cgen 保持 0。未发现状态或位宽缺陷；cgen 非零属出域控制。"
  - path: DuplicatedTagArray/MbistClockGateCell.sv
    review: "核对 out_clock 门控选择：mbist_req 实接 mbistBd_ack；因上游 E 已等于 rckEn|wckEn，而 ack=1 时 rckEn/wckEn 来自 mbist_readen/writeen，两种分支等价，未见独立缺陷。"
  - path: DuplicatedTagArray/array_256x86.sv
    review: "核对 256x86 单端口存储：RW0_en 时更新 _RW0_raddr_d0；写按 wmask[0]/[1] 分别更新低/高 43 位且需 wmode=1；读数据由 _RW0_raddr_d0 组合输出。发现写周期也更新读地址寄存器并改变未接受读拍的响应，按当前无 valid 合同记为 ruled-out 候选。"
  - path: DuplicatedTagArray/sram_array_1p256x86m43s1h0l1b_dcsh_tag.sv
    review: "核对 SRAM 包装：RW0_wmode 与 (|RW0_wmask) 相与后送 array，wmask=0 时同时关闭写模式与逐字节写使能，零掩码不改变存储；位宽连接 8-bit 地址、2-bit 掩码、86-bit 数据完整，未见裁剪。"
  - path: DuplicatedTagArray/SRAMTemplate_278.sv
    review: "核对读写仲裁、时钟门控与 MBIST 覆盖：io_r_req_ready=~io_w_req_valid；wckEn/rckEn 在 ack 拍被 MBIST 接管；RW0_addr 在 ack 拍一律取 bore_addr_rd[7:0]，bore_addr 未使用且 bit8 被截断；respReg/rdataReg 两拍读流水；raw 输出为组合读。涉及 MBIST 地址路径、读延迟、scan 抢占、并发读写等候选。"
  - path: DuplicatedTagArray/TagSRAMBank.sv
    review: "核对 9-bit rst_cnt、扫描清零与读写互斥：rst_cnt 异步清 0，rst_cnt[8]=0 时强制写零码字、waymask=2'h3、读不接受，rst_cnt[8]=1 后停止计数；wen=~rst_cnt[8]|io_write_valid，io_read_ready=~wen。扫描期间功能写被零码字覆盖而丢弃，复位中非复位寄存器与在途取消待确认。"
  - path: DuplicatedTagArray/TagArray.sv
    review: "核对两份 TagSRAMBank 与 4-way 映射：bank0 接收 way_en[1:0]、响应映射到 io_resp_0/1；bank1 接收 way_en[3:2]、响应映射到 io_resp_2/3；仅 bank1 的 io_read_ready 导出，但两 bank 共享同一 rst_cnt/wen 结构等价。MBIST 侧 bank0 用 bore_*、bank1 用 bore_1_*，连接完整。"
  - path: DuplicatedTagArray/MbistPipeDcacheTag.sv
    review: "核对 MBIST 流水寄存器、ack 与 8 bank 选通：reqReg 无条件延迟 mbist_req；arrayReg/allReg/wenReg/renReg 仅在 activated（all 或 req&合法 array）时更新；be/addr/data/addrRd 另需 readen|writeen。doSpread 按 array 命中或 all 广播；outdata 仅由 arrayReg 命中的 bank 提供。发现 req 电平约定、非法 array 遗留状态重放旧写与同时 re/we 候选。"
  - path: DuplicatedTagArray/DuplicatedTagArray.sv
    review: "核对顶层端口、4 份 TagArray 共享写与 ECC 复制：4 份副本均接收 io_write_valid/idx/way_en/tag 与相同 ECC；读端口 i 独立映射到 array_i 并有 io_resp_i_0..3；array_0..2 的 io_read_ready 未连接，仅 array_3 导出 io_read_3_ready；MBIST 0..7 与 sigFromSrams bore_* 槽位按规格表对应。ECC 公式为每条 36-bit tag 的固定线性 XOR。"
  - path: DuplicatedTagArray/TagArray.scala
    review: "核对上游意图与生成 RTL 差异：TagReadReq 含 way_en，TagSRAMBank 计算 rmask 但生成 RTL 未使用且顶层无读 way_en；TagWriteReq 含 vaddr/ecc，write.ready 在 DuplicatedTagArray 中赋 true.B 故顶层无写 ready/vaddr；rst_cnt、wdata、waymask 选择与生成 RTL 一致。记录读 way_en 裁剪候选。"
  - path: DuplicatedTagArray/DCacheWrapper.scala
    review: "核对父级接入上下文 1279-1322 与 1413-1431：4 个读口来自 load/store/mainPipe，父级用 tag_write_intend 门控部分读 ready 并断言写意图；tag_write_arb 单写口接入，vaddr 仅供 dwpu tagwrite_upd 使用，不由 DuplicatedTagArray 导出。未发现本层可证伪缺陷。"
candidates:
- id: S-MBIST-ADDR
  source: DuplicatedTagArray/SRAMTemplate_278.sv
  line: 145
  hypothesis: MBIST 读写在 mbistBd_ack 拍均使用 bore_addr_rd[7:0] 作为 SRAM 地址，bore_addr 完全未使用且 addr_rd[8] 被丢弃；若 DFT 控制器按独立写地址 bore_addr
    驱动 DFT 写，则写入落在 addr_rd 低 8 位，读也落到 addr_rd。合法触发条件：合法 array 0x20..0x27、单请求 ack 拍、bore_writeen=1 且 bore_addr 与 bore_addr_rd[7:0]
    取可区分的合法 set 值。观察点：bore_ack 拍后对应 bank 的 bore_outdata 与后续功能读回 4-way 码字，检查实际被写入/读出的 set 是 addr 还是 addr_rd。
  status: unconfirmed
  evidence: 动态复核：签名全量 results/20261225T120504Z-3014e1f4（53/53 PASS，0 FAIL，seed 751332，build 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7）中
    tests/test_api_functional.py::test_api_mbist_addr_path_characterization 通过：令 addr=0x001、addr_rd=0x102 写 array=0x20 后，功能读
    idx=0x02 看到写入码字、idx=0x01 为零，证实实现读写都取 addr_rd[7:0] 且忽略 addr 与 bit8；该用例为 characterization，独立合同 OBS-MBIST-ADDR 仍缺失（设计规格 §3/§5
    标 open，design owner 未确认 DFT 写应使用 addr 还是 addr_rd）。下一实验：design owner 确认 OBS-MBIST-ADDR 地址路径合同；若确认写应使用 bore_addr，则该真实 nodeid
    的观察构成对已确认要求的 FAIL，需保留原始运行并按 guide_doc/ut_waveform.md 补采波形窗口；若确认复用 addr_rd，则更新 requirement 并保留本 characterization 原件。
- id: S-MBIST-VIS
  source: DuplicatedTagArray/MbistPipeDcacheTag.sv
  line: 265
  hypothesis: MBIST 单 array 写仅置位 toSRAM_0..7 中命中的一个 bank 的 we，只更新对应 TagArray 副本的一半 way；其余 3 份副本保持旧码字，导致后续从不同功能读端口读同一 set 返回不一致的
    4-way 数据。触发条件：扫描完成后对合法 array 如 0x20 执行 MBIST 写，再用功能端口 0..3 同 set 读。观察点：io_resp_0..3_* 逐端口比较及写前后差异，评估 DTA-READ-REP 与 OBS-MBIST-VIS
    的边界。
  status: unconfirmed
  evidence: 动态复核：签名全量 results/20261225T120504Z-3014e1f4 中 tests/test_api_functional.py::test_api_mbist_selective_write_leaves_other_banks（array=0x22
    写后仅端口 1 的 way0/way1 更新，端口 0/2/3 保持旧码字）与 tests/test_api_functional.py::test_api_mbist_single_bank_visibility_characterization（array=0x27
    写后仅端口 3 的 way2/way3 变化）均 PASS，证实单 bank MBIST 写只更新选中 array 对应副本/端口；原假设的跨端口不一致行为在实现中真实存在，但独立合同 OBS-MBIST-VIS 缺失，无法判定是缺陷还是预期选择性写。下一实验：design
    owner 确认 DFT 写应作用于单 bank 还是全副本（以及跨端口一致性要求）；若要求全副本/跨端口一致，则该真实 nodeid 的观察构成 FAIL，需保留运行并补目标/邻近控制与波形；若确认选择性写，则更新 requirement/场景边界后保留
    characterization 原件。
- id: S-MBIST-CONC
  source: DuplicatedTagArray/SRAMTemplate_278.sv
  line: 91
  hypothesis: io_read_ready 只由 ~wen 产生，不含 MBIST ack；ack 拍功能读可能看到 ready=1，但 rckEn 被 mbistBd_re 替代，若 MBIST 写则功能读被静默丢弃，若 MBIST
    读则 SRAM 地址被 addr_rd 接管并返回 MBIST 行；功能写同样在 ack 拍被 mbistBd_we 替代而丢失。触发条件：扫描完成后合法 MBIST 请求的 ack 拍同时置 io_read_valid 或 io_write_valid。观察点：io_read_3_ready、下一拍
    io_resp 与随后功能写回读，对比是否与独立功能 idx/tag 一致。
  status: unconfirmed
  evidence: 动态复核：设计规格 §4 与验证规格 S-MBIST-CONCURRENT（deferred/gap，OBS-MBIST-CONCURRENT）明确 owner 确认前合法域按 DFT/功能互斥组织；签名全量 results/20261225T120504Z-3014e1f4
    未包含 ack 拍与功能读/写同拍用例，其 scope_exclusions 列出 S-MBIST-CONCURRENT。当前无已确认的合法并发触发，无法在不改合法边界的前提下安排区分性动态实验。下一实验：design owner 明确并发优先级或互斥合同后，构造合法
    array 的 ack 拍与 io_read_valid/io_write_valid 同拍，记录 io_read_3_ready、下一拍 io_resp 及随后功能写回读；合同确认前保持 unconfirmed，不把未声明并发探针当功能反例。
- id: S-MBIST-SCAN-PREEMPT
  source: DuplicatedTagArray/SRAMTemplate_278.sv
  line: 90
  hypothesis: 复位释放后的 256 拍扫描期间若出现 MBIST ack，写使能 wckEn 被 mbistBd_we 替代、SRAM 地址被 addr_rd 接管，而 TagSRAMBank.rst_cnt 仍按拍递增，导致该拍应清零的
    set 没有被扫描写入。触发条件：reset 释放后前 256 个时钟内对合法 array 发起 MBIST 读或写且 ack 落在扫描拍。观察点：扫描结束后遍历 256 set 读回零码字，定位是否恰有对应 rst_cnt 的 set
    残留非零或 MBIST 数据。
  status: unconfirmed
  evidence: 动态复核：设计规格 §4 仅约定扫描完成前不发起功能事务（design__README.md:45），扫描期间是否允许 MBIST/DFT 请求没有独立合同；签名全量 results/20261225T120504Z-3014e1f4
    未包含扫描中 MBIST 用例（验证规格亦无该 active 场景），现有原件无法区分假设。下一实验：design owner 确认扫描期间 DFT 约束；若允许扫描中 MBIST 请求，则在扫描拍内插入合法 array 写并在扫描结束后遍历全部
    256 set 读回零码字，定位对应 rst_cnt 的 set 是否残留 MBIST 数据；确认前保持 unconfirmed。
- id: S-MBIST-REQ-LEVEL
  source: DuplicatedTagArray/MbistPipeDcacheTag.sv
  line: 207
  hypothesis: reqReg 无条件延迟 mbist_req，acK=reqReg；若 DFT 控制器采用 req 保持到 ack 的握手方式或连续多拍 req=1，ack 会连续多拍有效且 activated&(readen|writeen)
    每拍重采地址数据，可能造成同一请求被重复写入/读取。触发条件：合法 array，bore_req 连续两拍及以上为 1，或前一笔 ack 未撤销即发下一请求。观察点：bore_ack 连续拍数、重复拍后的存储内容与 outdata 时序。
  status: unconfirmed
  evidence: 动态复核：签名全量 results/20261225T120504Z-3014e1f4 中 tests/test_api_functional.py::test_api_mbist_ack_timing_all_legal_arrays
    通过，但只验证单拍合法请求下一拍 ack 单拍有效；现有事务 API 每次仅发射单拍请求，未覆盖 req 连续两拍/保持到 ack，且 DFT 控制器 req/ack 脉冲与握手约定缺独立合同。下一实验：design owner 确认控制器
    req 脉宽/连续请求约定后，按契约驱动两拍高电平合法写，统计 bore_ack 连续拍数并功能读回目标行，与单次写独立比较；确认前保持 unconfirmed。
- id: S-MBIST-RE-AND-WE
  source: DuplicatedTagArray/SRAMTemplate_278.sv
  line: 90
  hypothesis: 合法 MBIST 请求若同时置 readen=1 与 writeen=1，wckEn 与 rckEn 同时为 1，finalRamWen=1 使 SRAM 处于写模式并写 addr_rd，同时 respReg 捕获读使能以更新
    rdataReg；读写同时发起的语义未定义，outdata 可能返回写后新值或旧值。触发条件：合法 array、单请求捕获沿同时 writeen=1、readen=1、payload 稳定。观察点：ack 拍后 bore_outdata
    与目标行读回值，确认是否产生意外写入或数据混淆。
  status: unconfirmed
  evidence: 动态复核：签名全量 results/20261225T120504Z-3014e1f4 中 tests/test_api_functional.py::test_api_mbist_write_read_raw_all_arrays
    等用例仅分别测试独立 DFT 写与独立 DFT 读，未覆盖 readen 与 writeen 同时置位；设计规格未明确二者是否必须互斥，缺独立合同，现有合法域无法判定期望。下一实验：design owner 确认 MBIST 读写并发/互斥合同后，再构造同时置位请求，独立预测写入结果与
    outdata 时序并逐拍比较；合同确认前保持 unconfirmed，不以未声明语义探针判缺陷。
- id: S-MBIST-READ-LAT
  source: DuplicatedTagArray/SRAMTemplate_278.sv
  line: 104
  hypothesis: 按 RTL 路径，req 在沿 T 被捕获后 ack 于下一拍有效，SRAM 在 ack 沿采样地址，rdataReg 在再下一沿捕获 array 数据，故 outdata 在请求后约第 3 个沿出现；而 DTA-FP-008
    描述请求后第二拍返回，存在潜在延迟合同冲突。触发条件：扫描完成后合法 array MBIST 读（readen=1、writeen=0）。观察点：bore_ack 与 bore_outdata 相对请求捕获沿的拍数及 86-bit 数据稳定首拍。
  status: unconfirmed
  evidence: 动态复核：签名全量 results/20261225T120504Z-3014e1f4 中 tests/test_api_functional.py::test_api_mbist_read_latency_characterization
    通过：请求捕获后 ack 在下一拍（edge+1），edge+2 无 outdata，edge+3 outdata 有效且等于目标 86-bit 行，证实当前实现为 3 拍延迟；DTA-FP-008 的 2 拍描述与生成 RTL/历史观察的
    3 拍冲突仍是独立依据缺口（设计规格 §6 第 12 条、验证规格 S-MBIST-READ-LATENCY gap），不能按实现改平。下一实验：design owner 确认读延迟合同；若确认 2 拍，则该真实 nodeid 的逐拍观察构成时序违约并需补波形窗口；若确认
    3 拍，则更新 DTA-MBIST 与场景判据并保留本 characterization 原件。
- id: S-MBIST-ILLEGAL-STALE
  source: DuplicatedTagArray/MbistPipeDcacheTag.sv
  line: 201
  hypothesis: activated 对 all=0 的非法 array 为假，arrayReg/allReg/wenReg/renReg 保持上一笔合法请求的值，但 reqReg 仍延迟 mbist_req 产生 ack；若上一笔为合法写且
    wenReg=1、arrayReg=0x20（或 allReg=1），则非法 array 请求的 ack 拍 doSpread/selectedOH 仍为真，可能把旧地址/旧数据重写到旧 bank，与规格所述非法 array 无 bank
    被访问不一致。触发条件：先发合法写留下 arrayReg/wenReg，再在 all=0 下发 bore_array 不在 0x20..0x27 且 req=1。观察点：两次请求间功能读回原 set，核对是否被改写。
  status: out-of-domain
  evidence: 承接范围：仅 bore_array 不在 0x20..0x27 且 bore_all=0 的非法输入，不作为正常功能反例或验收对象；独立依据：ut_project/docs/spec/design/DuplicatedTagArray.md
    §4 明确非法 array 属出域现象且不当作验收 PASS/FAIL，DTA-MBIST precondition 限定合法 array 0x20..0x27，验证规格 S-MBIST-ILLEGAL-ARRAY 为 out-of-domain
    且签名全量 results/20261225T120504Z-3014e1f4 的 scope_exclusions 列出该项；事务边界 MbistRequest 构造器在 all=0 时拒绝合法范围外 array（transactions.py:86-90），合法
    API 无法发射该探针。静态轨迹提示设计文档“无 bank 被访问”在存在历史状态时可能不成立，可作 owner 核对项但不进入功能判定；承接 DFT/设计 owner 确认非法 array 语义，本轮未运行出域探针。
- id: S-SCAN-WRITE-DROP
  source: DuplicatedTagArray/TagSRAMBank.sv
  line: 79
  hypothesis: 扫描期间 rst_cnt[8]=0 使 wdata 强制为 43'h0、setIdx 取 rst_cnt[7:0]、waymask 强制 2'h3，因此同拍 io_write_valid 的 idx/tag/way_en
    全部被忽略，功能写被静默丢弃且不提交；若上层未保证扫描静默将丢失写请求。触发条件：reset 释放后 256 拍窗口内驱动合法 io_write_valid/idx/tag，随后扫描完成读回目标 set。观察点：扫描期间 io_read_3_ready
    与扫描后目标 set 码字，确认写未被提交。
  status: unconfirmed
  evidence: 动态复核：签名全量 results/20261225T120504Z-3014e1f4 中 tests/test_api_functional.py::test_api_reset_scan_ignores_functional_write
    通过：扫描期间对 idx=0x2A 的写提交标志为 False、扫描后读该 set 为全零、扫描完成后同 set 写后读回新码字，证实实现会丢弃扫描中功能写；但设计规格 §4/DTA-RESET 将该行为标为 inferred 待 owner
    确认，且前置条件引用 design__README.md:45 约定扫描完成前不发起功能事务，独立判据仍缺失。下一实验：design owner 确认扫描期静默约束及扫描中写是否属于合同；若确认写不应提交则按现行实现更新 requirement，若要求接受/缓存写则该真实
    nodeid 即 FAIL 证据并需补波形。
- id: S-RESET-INFLIGHT-UNRESET
  source: DuplicatedTagArray/TagSRAMBank.sv
  line: 81
  hypothesis: 异步 reset 只清 rst_cnt、respReg 与 MbistPipe 寄存器，不清 SRAM Memory、_RW0_raddr_d0 与 rdataReg；在途读/MBIST 读遇复位后 io_resp
    组合输出来自未复位读地址，bore_outdata 来自未复位 rdataReg，释放后需 256 拍重扫覆盖但取消终态未定义。触发条件：在途读或 MBIST 读期间断言 reset 并按不同释放相位观察。观察点：reset 沿前后 io_resp_*、bore_ack/outdata
    与重扫后读值。
  status: unconfirmed
  evidence: 动态复核：DTA-RESET-INFLIGHT 为 open（设计规格 §3/§6，验证规格 S-RST-INFLIGHT-READ/WRITE/MBIST 均为 deferred/gap），签名全量 results/20261225T120504Z-3014e1f4
    的 scope_exclusions 列出这三项，未执行复位在途动态实验；缺少复位生效沿与在途读/写/MBIST 终态的独立合同。下一实验：design owner 确认复位取消边界后，在有在途读/写或 MBIST 请求时施加 reset，逐拍记录
    io_resp_*、bore_ack/outdata 及重扫后读值，并按确认后的独立判据比较；确认前保持 unconfirmed。
- id: S-RESP-WRITE-POLLUTE
  source: DuplicatedTagArray/array_256x86.sv
  line: 75
  hypothesis: SRAMTemplate RW0_en 含写使能且写周期 RW0_addr 选择写 setIdx，因此功能写（含 way_en=0 零掩码写）会更新 _RW0_raddr_d0 并使组合 io_resp 变为被写 set
    的内容，可能被误当作读响应。触发条件：连续读写或写后未接受读拍观察 io_resp。观察点：写拍及随后未接受读拍的 io_resp 变化与真正接受读后下一拍响应。
  status: ruled-out
  evidence: 实际反证：签名全量 results/20261225T120504Z-3014e1f4（53/53 PASS，0 FAIL）中 tests/test_api_functional.py::test_api_same_cycle_read_write_rejects_read、tests/test_api_functional.py::test_api_zero_mask_write_still_blocks_read、tests/test_api_functional.py::test_api_write_read_turnaround_next_cycle
    均 PASS：写拍（含 way_en=0）与同拍读写冲突拍 ready=0、accepted_reads 为空、read_responses 为空，未接受拍 io_resp 不参与任何断定；写提交后紧邻合法读在下一拍返回独立写历史的新码字。结合设计规格
    §4/§6.8 与 DTA-RW-MUTEX 的响应无 valid、仅已接受读下一拍具合同语义的现行 inferred 合同，写周期更新 _RW0_raddr_d0 造成的未接受拍组合 io_resp 变化不构成违约；该结论仅适用于未接受拍不比较的范围。若
    owner 后续要求未接受拍保持响应，则重开为 unconfirmed 并补未接受拍保持的动态对照。
- id: S-READY-PORT0-2
  source: DuplicatedTagArray/DuplicatedTagArray.sv
  line: 191
  hypothesis: array_0..array_2 的 io_read_ready 在生成顶层未连接且未导出，只有 io_read_3_ready 可见；虽四份副本共享相同 rst_cnt/wen 逻辑，但若消费者需要独立端口 ready
    或未来副本状态不等价，端口 0..2 的接受条件不可直接观察。触发条件：任意功能读来自端口 0..2。观察点：仅能间接由内部独立接受模型与端口 3 ready 推断，无法直接采样端口 0..2 ready。
  status: unconfirmed
  evidence: 动态复核：签名全量 results/20261225T120504Z-3014e1f4 中所有 env 功能用例（含 tests/test_api_functional.py::test_api_clk_rst_async_ready_and_no_reset_done_port
    等 41 个功能用例）均 PASS，其 fixture 经 DuplicatedTagArrayBundle.from_dut/validate_dut_ports 校验原生顶层真实端口集合，实际导出仅含 io_read_3_ready、没有
    io_read_0..2_ready；验证规格 S-MUTEX-PORT0-2-READY 为 deferred/gap 且该全量 scope_exclusions 列出。静态源 DuplicatedTagArray.sv:191 与
    TagArray.sv:56 显示 array_0..2 的 io_read_ready 未连接，动态无法直接采样端口 0..2 ready。下一实验：owner/生成流程确认消费者是否只需端口 3 代表或需导出 0..2 ready；确认需导出时由生成流程补端口后再补端口
    0..2 的直接动态比较。
- id: S-ECC-BASIS
  source: DuplicatedTagArray/DuplicatedTagArray.sv
  line: 122
  hypothesis: 7-bit ECC 的掩码常量、位序与总 parity 仅与生成 RTL/功能点文档一致，而功能点自述参考编码器取自 RTL 常量；若常量或位序相对独立 SECDED 规格存在系统性错误，线性/单 bit 性质测试仍可能通过而无法发现。触发条件：任意合法
    write tag 后读回 43-bit 码字。观察点：io_resp 的 [35:0] tag 与 [42:36] ECC 对照 owner 提供独立编码公式。
  status: unconfirmed
  evidence: 动态复核：签名全量 results/20261225T120504Z-3014e1f4 中 tests/test_api_functional.py::test_api_ecc_zero_tag_codeword_is_zero、tests/test_api_functional.py::test_api_ecc_all_single_bit_tags、tests/test_api_functional.py::test_api_ecc_multi_bit_patterns、tests/test_api_functional.py::test_api_ecc_linearity_property、tests/test_api_functional.py::test_api_ecc_codeword_location_invariant
    全部 PASS，验证了零码字、36 单 bit、多 bit、线性与位置不变性质；但这些期望均来自 model.encode_tag 的 DTA-ECC 公式，其常量源自生成 RTL/功能点自述（OBS-ECC-FORMULA），无独立
    SECDED 多项式/校验矩阵/位序依据，系统性常量或位序错误不会被上述性质测试发现。下一实验：design owner 提供独立 SECDED 编码规格后，用独立编码器对多个 tag（含单 bit/多 bit/固定随机）比较 43-bit
    码字 [42:36] 与 [35:0]；确认前保持 unconfirmed。
- id: S-READ-WAYEN-TRIM
  source: DuplicatedTagArray/TagArray.scala
  line: 72
  hypothesis: 上游 TagReadReq 含 4-bit way_en 且 TagSRAMBank 计算 rmask，但生成的读路径未使用 rmask，顶层也不存在读 way_en 端口；DUT 永远返回全部 4 way。若消费者期望按
    way_en 屏蔽或仅返回选中 way，该裁剪会改变读语义。触发条件：任意读请求（生成端口无可驱动的 way_en 字段）。观察点：io_resp_i_0..3 总是全部 4 way 输出，无法通过端口请求部分 way。
  status: unconfirmed
  evidence: 动态复核：签名全量 results/20261225T120504Z-3014e1f4 的 41 个功能用例（含 tests/test_api_functional.py::test_api_read_4port_same_set_replicas_agree、tests/test_api_functional.py::test_api_ecc_codeword_location_invariant）全部
    PASS，env 端口校验确认生成顶层仅导出真实端口、不存在读 way_en 输入，事务层也刻意不虚构该字段；读请求始终返回全部 4 way 的 io_resp_0..3。TagArray.scala:28,72 的 way_en/rmask
    未在生成读路径使用（OBS-READ-WAYEN），缺独立消费者合同。下一实验：design owner 确认读 way_en 是否有意删除及消费者是否自行从 4-way 选择；若需部分 way 读，需生成流程补端口后再验证，不伪造不存在字段的激励。
```

## 后续实验

1. 已用签名全量 `results/20261225T120504Z-3014e1f4` 的动态用例记录 S-MBIST-ADDR（`tests/test_api_functional.py::test_api_mbist_addr_path_characterization`）、S-MBIST-VIS（`tests/test_api_functional.py::test_api_mbist_selective_write_leaves_other_banks`、`tests/test_api_functional.py::test_api_mbist_single_bank_visibility_characterization`）和 S-MBIST-READ-LAT（`tests/test_api_functional.py::test_api_mbist_read_latency_characterization`）的实际现象；仍需设计 owner 确认 OBS-MBIST-ADDR、OBS-MBIST-VIS 与 2 拍/3 拍读延迟合同，再决定这些现象是合同预期还是真实违约；确认违约时才补定向波形窗口并按 `rtl` 要求记录。
2. S-MBIST-CONCURRENT、S-MBIST-REQ-LEVEL、S-MBIST-RE-AND-WE 与扫描中 MBIST/S-SCAN-WRITE-DROP 均缺少 owner 对并发、req/ack 脉宽、读写同时置位或扫描静默的独立合同；先取得合同，再按合法触发构造对应动态实验并核对真实 nodeid，不把未声明探针当作功能反例。
3. S-RESET-INFLIGHT-UNRESET 对应 DTA-RESET-INFLIGHT open 与三个 deferred 场景，需 owner 确认复位生效沿与在途读/写/MBIST 终态后执行；当前不把重扫清零现象当作取消合同证明。
4. S-ECC-BASIS 需取得独立 SECDED 编码规格（多项式/校验矩阵/位序）后再用独立编码器比对 43-bit 码字；当前 `test_api_ecc_*` 只验证零码字、单 bit 敏感、多 bit、线性与位置不变等性质。
5. S-READY-PORT0-2、S-READ-WAYEN-TRIM 与响应 valid 属生成端口/消费者合同缺口，需 owner/生成流程确认是否补导出字段；当前动态测试仅在独立判定已接受读的下一拍比较响应，不把未接受拍变化或缺失端口当作已验证需求。
