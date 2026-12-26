
# DuplicatedTagArray 验证规格

## 1. 范围与行为划分

本规格把 `ut_project/docs/spec/design/DuplicatedTagArray.md` 的 10 条要求（DTA-FP-001..010）和 10 个检查点（CK-RESET、CK-READ-CONSIST、CK-SET-INDEP、CK-WAY-MASK、CK-RW-CONFLICT、CK-WRITE-VISIBILITY、CK-ECC、CK-MBIST、CK-MBIST-PIPE、CK-MBIST-CONCURRENCY）展开为 10 个 active 场景和 29 个行为矩阵单元：27 个 `planned` 必验单元、2 个 `gap` 待确认单元。场景仅声明关联、合法激励、独立预期和完成义务；实际 PASS/FAIL、nodeid 和覆盖计数留到同轮运行与 `docs/reviews/` 记录，不在本文件回填。

行为类与结果域按事务和历史划分：复位扫描（扫描中阻塞、扫描边界、扫描后全 256 set 清零）；读一致性（四副本、四端口、同拍同/不同 set、读无副作用）；set 独立寻址（边界 set 0/255、相邻与跨 64-set 区间）；way 掩码写（单/双/三/全/零掩码、未选中 way 保留、零掩码占用写端口）；单端口读写仲裁（只读、只写、同/不同 set 读写同拍、背靠背读、冲突拍输出不可采样）；写后读可见性（任意端口回读、连续写不同 way、邻近 way 不污染）；SECDED 码字（低 36 位 tag、零 tag、线性、单 bit 校验差异、与 set/way/端口无关）；MBIST/DFT 旁路（8 bank 原始 86-bit 行、2-bit 字节掩码、ack、功能端口低/高 43 位可见）；MBIST 管线边界（精确拍号、`bore_addr`/`bore_addr_rd` 选择、`bore_all` 广播与 outdata 来源）；MBIST/功能并发与 DFT 常量边界。

观察点只使用公开端口：合法读响应拍的 `io_resp_<port>_<way>`、写拍与无写拍的 `io_read_3_ready`、`boreChildrenBd_bore_ack`、`bore_outdata[85:0]`。写拍 SRAM 输出不作为有效读响应；端口 0..2 未导出 ready，其扫描/冲突拒绝以端口 3 ready、响应不更新和后续时序间接核对并保留观察限制。

独立预期来源：256 set × 4 way 标签表与 8 bank × 256 × 86-bit 原始行模型；ECC 编码器按 provided 功能点中的 XOR 常量独立实现（该常量来源与 RTL 同源，独立性限制在 DTA-FP-007/CK-ECC 中保留）；复位扫描长度、way 掩码语义、单端口时序和 MBIST 功能语义来自 provided 功能点与证据资料；MBIST 精确拍号、写地址端口选择和 `bore_all` 语义当前为 RTL 推断，需按 DTA-FP-009 的 next_action 冻结并与设计 owner 确认。DTA-FP-010 的 MBIST/功能并发合法域和 `ram_hold` 功能模式常量尚未确认，相关矩阵单元保留为 `gap`，不以非法并发刺激冒充功能反例。

## 2. 场景、预期与完成义务

以下场景用硬件事务描述：测试环境代驱的上游只在公开端口给出读/写/MBIST 请求与合法前态，接收端在 DUT 输出端口于指定有效拍采样；每个 planned 单元必须由真实 DUT 用例通过 `ut_check` 按 id 实际比较，场景标签不代替比较。

```yaml
kind: verification
dut: DuplicatedTagArray
behavior_matrix:
  - id: M-RESET-SCAN
    scenario: S-RESET
    checkpoint: CK-RESET
    outcome: 扫描期间端口3 ready=0 且读不生效，扫描边界后无写时 ready=1
    status: planned
  - id: M-RESET-CLEAR
    scenario: S-RESET
    checkpoint: CK-RESET
    outcome: 扫描完成后全部 256 set × 4 way 读回零码字
    status: planned
  - id: M-READ-PORT-EQUAL
    scenario: S-READ-CONSIST
    checkpoint: CK-READ-CONSIST
    outcome: 四个读端口各自读同一 set 返回相同 4-way 码字
    status: planned
  - id: M-READ-SAME-CYCLE
    scenario: S-READ-CONSIST
    checkpoint: CK-READ-CONSIST
    outcome: 同拍多端口读同一或不同 set 各自返回正确码字
    status: planned
  - id: M-READ-NO-SIDE-EFFECT
    scenario: S-READ-CONSIST
    checkpoint: CK-READ-CONSIST
    outcome: 读操作前后目标 set 的 4-way 码字快照不变
    status: planned
  - id: M-SET-BOUNDARY
    scenario: S-SET-INDEP
    checkpoint: CK-SET-INDEP
    outcome: set 0 与 set 255 的读写行为与中间 set 相同
    status: planned
  - id: M-SET-ISOLATION
    scenario: S-SET-INDEP
    checkpoint: CK-SET-INDEP
    outcome: 写某 set 只改变目标 set，相邻与跨 64-set 区间 set 保持原值
    status: planned
  - id: M-WAY-MASK-UPDATE
    scenario: S-WAY-MASK
    checkpoint: CK-WAY-MASK
    outcome: 单/双/三/全掩码仅更新 way_en 置位 way，未选中 way 保留旧码字
    status: planned
  - id: M-WAY-MASK-ZERO
    scenario: S-WAY-MASK
    checkpoint: CK-WAY-MASK
    outcome: way_en=0 不改变任何 way 且写拍占用单端口
    status: planned
  - id: M-CONFLICT-BLOCK
    scenario: S-RW-CONFLICT
    checkpoint: CK-RW-CONFLICT
    outcome: 写有效拍 io_read_3_ready=0 且同拍读不生效
    status: planned
  - id: M-CONFLICT-NO-HALF
    scenario: S-RW-CONFLICT
    checkpoint: CK-RW-CONFLICT
    outcome: 读写同拍后写入结果完整，无半写码字
    status: planned
  - id: M-READ-LATENCY-B2B
    scenario: S-RW-CONFLICT
    checkpoint: CK-RW-CONFLICT
    outcome: 无写时读请求下一时钟沿后返回正确码字，背靠背读逐笔正确
    status: planned
  - id: M-WRITE-VISIBLE
    scenario: S-WRITE-VISIBILITY
    checkpoint: CK-WRITE-VISIBILITY
    outcome: 写提交后从任意读端口读到最新码字
    status: planned
  - id: M-WRITE-CONSECUTIVE
    scenario: S-WRITE-VISIBILITY
    checkpoint: CK-WRITE-VISIBILITY
    outcome: 连续写同一 set 不同 way 后各 way 保留最近值且未选中 way 未被污染
    status: planned
  - id: M-ECC-ZERO
    scenario: S-ECC
    checkpoint: CK-ECC
    outcome: tag=0 的 43-bit 码字为全零
    status: planned
  - id: M-ECC-LINEAR
    scenario: S-ECC
    checkpoint: CK-ECC
    outcome: tag 原样位于低 36 位且 ecc(a^b)=ecc(a)^ecc(b)
    status: planned
  - id: M-ECC-SINGLE-BIT
    scenario: S-ECC
    checkpoint: CK-ECC
    outcome: 36 个单 bit tag 的校验差异非零且互不相同
    status: planned
  - id: M-ECC-PLACE-INDEP
    scenario: S-ECC
    checkpoint: CK-ECC
    outcome: 相同 tag 的码字与 set、way 和读端口无关
    status: planned
  - id: M-MBIST-ACK
    scenario: S-MBIST
    checkpoint: CK-MBIST
    outcome: 合法 array 0x20..0x27 的 MBIST 请求按冻结时序产生 bore_ack
    status: planned
  - id: M-MBIST-WRITE-MASK
    scenario: S-MBIST
    checkpoint: CK-MBIST
    outcome: DFT 写按 2-bit wmask 更新对应 bank 的原始 86-bit 行
    status: planned
  - id: M-MBIST-READ
    scenario: S-MBIST
    checkpoint: CK-MBIST
    outcome: DFT 读返回选中 bank 的原始 86-bit 行，未选中 bank 不参与 outdata
    status: planned
  - id: M-MBIST-FUNC-VISIBLE
    scenario: S-MBIST
    checkpoint: CK-MBIST
    outcome: DFT 写后功能读端口低/高 43 位对应低/高 way 的原始行数据
    status: planned
  - id: M-MBIST-8BANK
    scenario: S-MBIST
    checkpoint: CK-MBIST
    outcome: 8 个 bank 可分别独立选中和访问
    status: planned
  - id: M-MBIST-TIMING
    scenario: S-MBIST-PIPE
    checkpoint: CK-MBIST-PIPE
    outcome: MBIST req/ack/outdata 与 SRAM 访问的精确拍号符合冻结管线
    status: planned
  - id: M-MBIST-ADDR
    scenario: S-MBIST-PIPE
    checkpoint: CK-MBIST-PIPE
    outcome: 区分 bore_addr 与 bore_addr_rd 的写地址选择
    status: planned
  - id: M-MBIST-ALL
    scenario: S-MBIST-PIPE
    checkpoint: CK-MBIST-PIPE
    outcome: bore_all=1 的 8 bank 广播写范围与 outdata 来源符合确认语义
    status: planned
  - id: M-DFT-CONST-FUNC
    scenario: S-MBIST-CONCURRENCY
    checkpoint: CK-MBIST-CONCURRENCY
    outcome: 功能模式 sigFromSrams_* 固定为 0 时功能读写行为正常
    status: planned
  - id: M-MBIST-FUNC-CONCURRENT
    scenario: S-MBIST-CONCURRENCY-PENDING
    checkpoint: CK-MBIST-CONCURRENCY
    outcome: bore_ack 有效拍与功能读写并发时的接受/拒绝行为
    status: gap
    reason: MBIST 与功能事务并发合法域及 ready 语义待设计 owner 确认；确认前不把并发行为当作功能通过依据
  - id: M-DFT-RAM-HOLD
    scenario: S-MBIST-CONCURRENCY-PENDING
    checkpoint: CK-MBIST-CONCURRENCY
    outcome: ram_hold=1 对功能写的影响及合法常量域
    status: gap
    reason: ram_hold 在功能模式的合法常量及屏蔽语义待设计 owner 确认；需确认后再决定是否纳入必验
scenarios:
  - id: S-RESET
    requirement: DTA-FP-001
    stimulus: >-
      先通过功能写建立非零标签前态，再拉高 reset 并释放；释放后的前 8 个上升沿在端口 3 持续置读 valid 并观察 io_read_3_ready；扫描 256 个上升沿完成后在无功能写条件下读取全部 256 set 的 4 个 way，覆盖四个读端口。
    expected: >-
      扫描期间 io_read_3_ready=0 且合法读响应不产生；扫描边界后无写时 io_read_3_ready=1；扫描完成后全部 256 set × 4 way 的 43-bit 码字均为 0。
    oracle: >-
      provided functional-points #DTA-FP-001 的 256 拍扫描合同、零码字期望与独立零模型；不从 DUT 输出学习答案。
    completion: >-
      同时观察扫描中 ready 与拒绝、扫描边界 ready 变化、扫描后全部 256×4 码字比较；所有读请求有界完成且无未偿还响应。
    status: active
  - id: S-READ-CONSIST
    requirement: DTA-FP-002
    stimulus: >-
      复位扫描完成后向多个 set 的不同 way 写入可区分码字；分别由端口 0..3 单独读同一 set、同拍四端口读同一 set、同拍多端口读不同 set；读后回读并改写其它 set 后再读目标 set。
    expected: >-
      各端口返回的 4×43-bit 码字等于独立模型且四端口相同；同拍同 set 各端口一致；读前后目标 set 快照不变。
    oracle: >-
      独立 256 set × 4 way 标签模型与 SECDED 编码器（常量见 provided 功能点 #DTA-FP-007）；读一致性合同来自 #DTA-FP-002。
    completion: >-
      覆盖四端口各自读、同拍同/不同 set 读和读后无副作用比较；每笔合法读响应均被采样并结清。
    status: active
  - id: S-SET-INDEP
    requirement: DTA-FP-003
    stimulus: >-
      复位扫描完成后选择 set 0、1、63、64、127、128、254、255，分别写入选中的 way 与可区分 tag，再读取目标及相邻/跨区 set。
    expected: >-
      仅目标 set 的选中 way 更新，其他 set 保持零或先前值；set 0 与 set 255 的行为与中间 set 相同。
    oracle: >-
      独立 256×4-way 标签模型与 provided #DTA-FP-003 的 set 独立性及边界合同。
    completion: >-
      覆盖边界 set 0/255、相邻 set 和跨 64-set 区间；每个写入 set 与周边 set 均完成回读比较。
    status: active
  - id: S-WAY-MASK
    requirement: DTA-FP-004
    stimulus: >-
      初始化同一 set 的 4 个 way 为不同旧码字；对 16 种 4-bit way_en 掩码（含单 way、全部双/三 way 组合、全 way、零掩码）逐次写入不同 tag 并在每次写后读回目标 set；零掩码写拍同时观察 io_read_3_ready。
    expected: >-
      仅 way_en 置位 way 更新为新码字，未置位 way 保留旧码字；way_en=0 不改变任何 way 且写拍 io_read_3_ready=0。
    oracle: >-
      独立 256×4-way 模型与 provided #DTA-FP-004 的 way 掩码及零掩码占拍合同。
    completion: >-
      16 种掩码全部覆盖并逐次比较 4 个 way；零掩码写前后快照一致且写拍 ready 被采样。
    status: active
  - id: S-RW-CONFLICT
    requirement: DTA-FP-005
    stimulus: >-
      复位扫描完成后依次执行只读、只写、读写同拍（同 set 与不同 set）和连续背靠背读；在写拍同时置读 valid，记录 io_read_3_ready、合法读响应拍与冲突前后码字。
    expected: >-
      无写时 io_read_3_ready=1，读请求下一时钟沿后返回目标 set 正确码字；写有效拍 ready=0 且同拍读不生效；写后码字完整等于独立模型，无半写；背靠背读逐笔正确。
    oracle: >-
      独立 256×4-way 模型与 provided #DTA-FP-005 的单端口读写互斥/读延迟合同；写拍输出不参与有效读比较。
    completion: >-
      覆盖只读、只写、同/不同 set 冲突和背靠背读；每笔读仅在合法响应拍比较，冲突拍记录但不当读结果。
    status: active
  - id: S-WRITE-VISIBILITY
    requirement: DTA-FP-006
    stimulus: >-
      复位扫描完成后写入已知 tag，随后立即由端口 0..3 分别回读；连续写同一 set 的不同 way；写某一 way 时保持其它 way 为已知旧码字。
    expected: >-
      写提交后各读端口读到最新码字；连续写不同 way 后每个 way 保留最近一次写入值；未选中 way 不被邻近 way 写污染。
    oracle: >-
      独立 256×4-way 模型记录的最新写入码字与 provided #DTA-FP-006 写后读可见性合同。
    completion: >-
      四端口回读、连续写不同 way 与邻近 way 保留均完成比较；每笔写后读有界完成。
    status: active
  - id: S-ECC
    requirement: DTA-FP-007
    stimulus: >-
      复位扫描完成后写入 tag=0、36 种单 bit tag、交替/稠密 tag 及线性组合 a、b、a^b；从不同读端口和不同 set/way 读回 43-bit 码字。
    expected: >-
      码字低 36 位等于 tag；ecc(0)=0；ecc(a^b)=ecc(a)^ecc(b)；36 个单 bit tag 的校验差异非零且互不相同；同 tag 码字与 set/way/端口无关。
    oracle: >-
      provided 功能点 #DTA-FP-007 的 XOR 常量独立编码器；已知该常量来自 RTL，oracle 独立性限制保留，需后续评估是否需额外独立来源。
    completion: >-
      零、单 bit、线性、稠密与位置无关类别均完成读回比较；记录 oracle 同源限制。
    status: active
  - id: S-MBIST
    requirement: DTA-FP-008
    stimulus: >-
      复位扫描完成后对合法 array 0x20..0x27 逐一发起 MBIST 写（不同 addr、86-bit 载荷和 2-bit wmask 0/1/2/3）与 MBIST 读；DFT 写后通过功能读端口读取低/高 43 位；覆盖 8 个 bank。
    expected: >-
      合法请求按冻结时序产生 bore_ack；DFT 写按 wmask 更新选中 bank 的原始 86-bit 行；DFT 读返回选中 bank 原始行且未选中 bank 不参与 outdata；功能读低/高 43 位对应原始行低/高 way；8 个 bank 独立。
    oracle: >-
      独立 8 bank × 256 × 86-bit 原始行模型、功能低/高 43 位布局和 provided #DTA-FP-008；bank 到 array ID 的映射按 RTL 连接核对并保留推断标注。
    completion: >-
      8 bank × 读写 × wmask/载荷覆盖，DFT 写后功能可见性回读完成；每笔 MBIST 请求与 ack/outdata 有界结清。
    status: active
  - id: S-MBIST-PIPE
    requirement: DTA-FP-009
    stimulus: >-
      复位扫描完成后用 bore_addr 与 bore_addr_rd 取不同值发起 MBIST 写/读；驱动 bore_all=1 配合不同 array；逐上升沿记录 req、ack、outdata 和功能读端口可见性的拍号。
    expected: >-
      以 RTL 推断管线冻结：req 采样沿后 ack 有效，下一沿执行 SRAM 访问，rdataReg 更新后 outdata 有效；记录写/读地址实际取 bore_addr 还是 bore_addr_rd；记录 bore_all 广播的写 bank 范围与 outdata 来源。
    oracle: >-
      RTL 推断管线模型（SRAMTemplate_278.sv 与 MbistPipeDcacheTag.sv）；非独立确认，用于冻结拍号并暴露与设计合同差异，待设计 owner 确认后转为正式 oracle。
    completion: >-
      冻结 ack/outdata 精确拍号，区分 bore_addr/addr_rd 写地址选择，观察 bore_all 写范围与 outdata 来源；差异保留 FAIL/候选并记录 next_action。
    status: active
  - id: S-MBIST-CONCURRENCY
    requirement: DTA-FP-010
    stimulus: >-
      功能模式下保持 sigFromSrams_* 为常量 0，执行复位后的功能写与四端口读回。
    expected: >-
      sigFromSrams_* 为 0 时功能读写正常，读回码字等于独立标签模型。
    oracle: >-
      provided evidence 报告说明功能模式 sigFromSrams_* 恒 0；功能标签读写由独立 TagMemoryModel 比较。
    completion: >-
      完成功能模式常量 0 的读写与回读比较。
    status: active
  - id: S-MBIST-CONCURRENCY-PENDING
    requirement: DTA-FP-010
    stimulus: >-
      在 bore_ack 有效拍同时驱动功能读/写；驱动 ram_hold=1 观察功能写结果。
    expected: >-
      bore_ack 有效拍功能读写与 ready 的并发行为以及 ram_hold=1 的写屏蔽行为按设计 owner 确认的合法域判定。
    oracle: >-
      当前无独立确认的并发/ram_hold 合同；保留 RTL 推断作为待确认项。
    completion: >-
      待设计 owner 确认合法域与常量后补判据或场景；确认前不作为 PASS 结论。
    status: deferred
    reason: MBIST/功能并发合法域与 ram_hold 功能模式常量待设计 owner 确认
```

## 3. 未决与残余

DTA-FP-009 的 MBIST 精确拍号、写地址端口选择（`bore_addr` 与 `bore_addr_rd`）和 `bore_all` 语义为 RTL 推断，需设计 owner 确认；DTA-FP-010 的 MBIST/功能并发合法域与 `sigFromSrams_bore_ram_hold` 等功能模式常量待确认，对应矩阵单元 M-MBIST-FUNC-CONCURRENT、M-DFT-RAM-HOLD 保留 `gap`。端口 0..2 无 ready 导出、ECC 编码器常量与 RTL 同源、设计 owner 对逐条行为要求的确认缺失均作为残余保留，不用来扩大合法激励或宣称硬件通过。
