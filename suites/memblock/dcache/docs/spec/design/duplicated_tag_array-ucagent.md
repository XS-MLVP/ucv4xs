
# DuplicatedTagArray 设计规格

## 1. 本次 DUT、参数与版本

本次受验 DUT 为 `DuplicatedTagArray`（顶层 `DuplicatedTagArray`，RTL 位于 `rtl/duplicated_tag_array/DuplicatedTagArray.sv`），在固定香山基线 `public-9b0eeb0a5` / `DefaultConfig` 下验证，香山 commit 为 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，ucv4xs commit 为 `e0673139cceded3643681e494429cb816cab0918`。输入指纹与 9 个 RTL 文件的 SHA-256 记录在 `DuplicatedTagArray/inputs/provenance.json`，工程输入盘点记录在 `ut_project/results/input_inventory.json`；盘点共登记 6 份资料和 9 个 RTL 文件，未报告缺失构建输入或审阅范围外构建依赖。

本 DUT 包含 4 份 `TagArray` 副本（对应读端口 0..3），每份包含 2 个 `TagSRAMBank`，每 bank 2 way，合计 256 set × 4 way。写端口为单写端口，带 4-bit way 使能掩码 `io_write_bits_way_en`，写数据为 36-bit tag 加 7-bit SECDED 校验，组成 43-bit 码字；`io_resp_<port>_<way>` 输出 43-bit 码字。公开接口还包括：4 组读请求 `io_read_0..3_valid/idx`，仅端口 3 导出 `io_read_3_ready`；MBIST/DFT 控制口 `boreChildrenBd_bore_*`（6-bit array、9-bit addr/addr_rd、86-bit indata/outdata、2-bit be、req/writeen/readen/ack）；以及 8 个 bank 的 `sigFromSrams_bore_0..7_*` 时钟门控/DFT 控制输入。

资料模式为 `provided`。本次提供的独立资料为 `DuplicatedTagArray/inputs/README.md`、`docs/spec/design/functional-points-duplicated-tag-array.md`、`docs/spec/design/README.md`、`docs/spec/verification/README.md`、`docs/spec/verification/evidence/duplicated-tag-array-20261024.md` 和 `DuplicatedTagArray/inputs/reference/testbenches/duplicated_tag_array/README.md`。其中设计 README 明确说明设计确认尚未完成，历史验证证据绑定的是 `public-893e1580b` 等旧基线，因此本轮须在新版 RTL 和当前端口上重新核对功能点适用性；旧基线 PASS 只作参考，不作为本轮验证结论。

## 2. 责任边界与合法输入域

本层 DUT 负责：4 份标签副本的存储与读出一致性、256 set 独立寻址、4-bit way 掩码写、单端口读写互斥与读延迟、写后读可见性、36-bit tag 到 43-bit SECDED 码字的生成、复位释放后的 256 拍逐 set 清零扫描，以及通过公开 MBIST/DFT 控制口对 8 个 SRAM bank 的旁路访问。

本层不负责：DCache 的命中/缺失判定、替换策略、miss/refill/probe 等上层控制，也不证明上层仲裁和生产者事务的合法性。功能验证只使用公开端口，不启用 VPI 或内部信号配置；上层需保证在 DUT 未 ready 时不推进对应请求。复位释放后的扫描期间单端口被写占用，四个读端口都不接收请求；扫描完成前不得发起功能读。合法 MBIST array 选择域为 `0x20..0x27`（8 个 tag bank），`0x28+` 属于 data SRAM 或其他模块，不在本 DUT 合法输入域内。DFT/时钟门控专用输入 `sigFromSrams_bore_*` 在功能模式下按常量处理，驱动辅助时钟/旁路时钟改变门控时钟的行为不作为功能行为；但通过 `boreChildrenBd_bore_*` 发起的 MBIST/DFT 读写属于本 DUT 范围。

### 2.1 端口、方向、位宽与观察限制

| 信号 | 方向 | 位宽 | 说明与观察限制 |
|---|---|---|---|
| `clock` / `reset` | 输入 | 1 / 1 | 上升沿同步；`reset` 为异步高有效，复位释放后启动 256 拍清零扫描。 |
| `io_read_0..2_valid` | 输入 | 1 × 3 | 读端口 0..2 的请求有效；对应 ready 未导出到顶层。 |
| `io_read_0..2_bits_idx` | 输入 | 8 × 3 | 读端口 0..2 的 set 索引。 |
| `io_read_3_valid` / `io_read_3_bits_idx` | 输入 | 1 / 8 | 读端口 3 的请求；该端口导出 `io_read_3_ready`。 |
| `io_read_3_ready` | 输出 | 1 | 仅端口 3 导出；由 `~wen` 产生，反映复位扫描或功能写占用单端口，未包含 MBIST 占用。 |
| `io_resp_<port>_<way>` | 输出 | 43 × 16 | 4 端口 × 4 way 的 43-bit 码字；只在合法读请求被接受后的响应拍解释，写拍输出不是有效读结果。 |
| `io_write_valid` / `io_write_bits_idx` | 输入 | 1 / 8 | 单写端口有效与 set 索引。 |
| `io_write_bits_way_en` | 输入 | 4 | 4-bit way 掩码；低两位送每副本 bank0，高两位送 bank1。 |
| `io_write_bits_tag` | 输入 | 36 | 写入 tag；7-bit ECC 在顶层由固定 XOR 网络生成后与 tag 拼接。 |
| `boreChildrenBd_bore_array` | 输入 | 6 | MBIST bank 选择；合法域 `0x20..0x27` 对应 8 个 tag bank。 |
| `boreChildrenBd_bore_all` | 输入 | 1 | RTL 中使能 8 个 bank 的广播展开（`doSpread`）；其完整语义待确认。 |
| `boreChildrenBd_bore_req` / `bore_writeen` / `bore_readen` | 输入 | 1 / 1 / 1 | MBIST 请求与读写使能；在采样沿锁存后驱动后续 SRAM 访问。 |
| `boreChildrenBd_bore_be` | 输入 | 2 | MBIST 写字节掩码，对应 86-bit 原始行的低/高 43-bit 半行。 |
| `boreChildrenBd_bore_addr` / `bore_addr_rd` | 输入 | 9 / 9 | MBIST 地址；RTL 中 SRAM 访问地址取 `bore_addr_rd[7:0]`，`bore_addr` 未进入 SRAM 地址选择，需确认合同。 |
| `boreChildrenBd_bore_indata` / `bore_outdata` | 输入 / 输出 | 86 / 86 | MBIST 原始行写入/读出数据；低 43 位对应低 way，高 43 位对应高 way。 |
| `boreChildrenBd_bore_ack` | 输出 | 1 | RTL 中为 `reqReg`，请求采样沿后一拍有效。 |
| `sigFromSrams_bore_0..7_*` | 输入 | 7 × 8 | 每 bank 的 hold/bypass/bp_clken/aux_clk/aux_ckbp/mcp_hold/cgen；功能模式常量固定，`ram_hold=1` 在 RTL 中屏蔽功能写。 |

## 3. 主要风险与待确认项

- 版本适用性：提供的功能点与历史证据来自旧基线，设计 README 明确标注设计确认待完成；需在新版 RTL 上核对端口、时序和语义是否仍适用，不能直接沿用旧 PASS。
- 观察精度：只有 `io_read_3_ready` 导出，读端口 0..2 没有导出的 ready/接受信号；需依据公开端口和 RTL 语义确定合法观察方式，若无法直接观察端口 0..2 的拒绝边界，应在后续规格中保留为未证明项或明确承接层，不能静默补零。
- 复位时序：复位是 256 拍扫描清零而非一次性异步清零，扫描期间读写接受条件、扫描边界和扫描后全部 256 set 的零码字状态需逐项核对。
- MBIST 时序与地址：RTL 中 MBIST 请求经 `reqReg` 产生 `bore_ack`，SRAM 访问地址选择使用 `bore_addr_rd[7:0]`，而 `bore_addr` 未进入 `SRAMTemplate_278` 的地址路径；需核对设计合同规定的写地址端口，并用 `bore_addr` 与 `bore_addr_rd` 取不同值的测试区分，确认是否为 RTL 候选缺陷。
- MBIST `bore_all` 语义：RTL 中 `mbist_all=1` 会让 8 个 bank 的 `doSpread` 全开，但 `bore_outdata` 仍只按 `arrayReg` 选择输出；广播写/读和 outdata 来源需确认并纳入合法域。
- MBIST 与功能并发：RTL 中 `mbistBd_ack` 有效时 SRAM 的 `wckEn/rckEn` 由 MBIST 读写使能覆盖，功能读写被忽略，但 `io_read_3_ready` 只由 `~wen` 决定，未包含 MBIST 占用；需确认上层是否保证 MBIST 与功能事务不并发，否则属于待确认边界。
- DFT 控制：`sigFromSrams_bore_ram_hold=1` 会在 RTL 中屏蔽功能写（`finalRamWen = wckEn & ~hold`），其余 `sigFromSrams_*` 为 DFT/门控专用；功能模式合法常量需在前提中固定。
- SECDED oracle 独立性：提供的功能点说明参考编码器常量直接来自 `DuplicatedTagArray.sv` 的 XOR 常量，不是从 DUT 输出学习；仍需在验证阶段评估该 oracle 的独立依据是否满足任务要求。
- 覆盖归因：DFT/时钟门控输入及 `array` 高位等位置可能出现功能模式下恒定的 toggle 零点，需按 `guide_doc/ut_coverage.md` 区分功能缺口、合法域限制和结构不可达，并给出独立依据；不得删除 bin、降低目标或扩大豁免。
- 待确认项：设计 owner 对逐条行为要求的确认仍缺失，后续规格中仅能以提供的资料为依据标 `confirmed`，缺少独立确认或与 RTL 冲突的规则保持 `inferred`/`open` 并写明 `next_action`。

## 4. 覆盖目标

功能覆盖目标为：覆盖复位扫描中/扫描后、4 个读端口的读一致性（含同拍同 set 与不同 set）、256 set 独立寻址及边界 set 0/255、way 掩码的单/双/三/全/零组合、只读/只写/读写冲突与写后读、SECDED 线性与零值/单 bit 敏感性，以及 8 个 MBIST bank 的读写和载荷形态。所有后续声明的 active 场景和 planned 矩阵单元都应有真实 DUT 执行与独立预期比较证据。

原生覆盖目标为：记录当前构建的 DUT-only 行/分支/toggle 命中数与分母，并对每个可定位零点给出证据化处置；功能必验行为不得留缺口，结构或配置导致的不可达零点须有独立依据。历史报告中的 100% 功能覆盖、90/90 行覆盖等数字只作旧基线参考，不作为本轮预设命中率或豁免依据。

## 5. 退出条件（区分报告交付与硬件通过）

- 报告交付：完成本次启用的全部阶段，保留真实构建、冒烟、场景、全量回归和覆盖回执（含版本、构建、精确 nodeid、种子、命中数/分母）；在中文报告中如实列出已测功能、PASS/FAIL/ERROR/XFAIL/UNCERTAIN、未测范围和覆盖缺口，维护问题记录与规格依据状态。流程完成只表示交付物齐全，不等同于硬件通过。
- 硬件通过：全部 active 必验场景在 `public-9b0eeb0a5` / `DefaultConfig` 的真实 RTL 上执行，并与独立预期比较通过；所有 planned 矩阵单元实际比较；无未归因的 FAIL/ERROR/UNCERTAIN、未偿还事务义务或未验证必验行为；覆盖目标达成且所有缺口有合同或结构依据；RTL、参数、构建身份和端口映射一致。若出现合法输入下的真实 DUT 失败、根因未确认或证据不足，保留 FAIL/INCOMPLETE 并说明缺口，不宣称硬件通过。
- 本阶段退出条件：输入盘点完成，设计规格正文写明 DUT、版本、责任边界、主要风险、覆盖目标和两类退出条件；行为分组、功能要求和检查点等结构化内容留给后续独立阶段补齐，本阶段不提前编写全量用例，也不声称已完成验证。

```yaml
kind: design
dut: DuplicatedTagArray
behavior_groups:
  - id: FG-RESET
    behavior: >-
      复位释放后的 256 拍逐 set 清零扫描，扫描期间单端口被写占用、四个读端口不接收请求，扫描完成后所有 set 的 4 个 way 均为零码字。
    source: "docs/spec/design/functional-points-duplicated-tag-array.md#DTA-FP-001"
    responsibility: >-
      本层 DuplicatedTagArray 的 8 个 tag SRAM bank 与单端口写占用；上层在扫描完成前不得发起需要被接受的功能事务。
    requirements: [DTA-FP-001]
  - id: FG-READ
    behavior: >-
      四份标签副本的读一致性、读不修改副本，以及 256 个 set 的独立寻址和 set 0/255 边界行为。
    source: "docs/spec/design/functional-points-duplicated-tag-array.md#DTA-FP-002"
    responsibility: >-
      本层 DuplicatedTagArray 的 4 份 TagArray 副本与 256 set × 4 way 标签存储；DCache 命中/缺失判定和替换策略由上层负责。
    requirements: [DTA-FP-002, DTA-FP-003]
  - id: FG-WRITE
    behavior: >-
      单写端口的 4-bit way 掩码写、写后读可见性，以及 36-bit tag 到 43-bit SECDED 码字的生成。
    source: "docs/spec/design/functional-points-duplicated-tag-array.md#DTA-FP-004"
    responsibility: >-
      本层 DuplicatedTagArray 的写端口、way 掩码到 2 个 bank 的分发和顶层 ECC XOR 编码；选择替换哪个 way 由上层负责。
    requirements: [DTA-FP-004, DTA-FP-006, DTA-FP-007]
  - id: FG-ACCESS
    behavior: >-
      单端口读写互斥、写有效时阻塞功能读、合法读的一拍响应延迟，以及冲突拍输出不可当作有效读响应。
    source: "docs/spec/design/functional-points-duplicated-tag-array.md#DTA-FP-005"
    responsibility: >-
      本层 DuplicatedTagArray 的单端口仲裁和 io_read_3_ready 导出；上层需遵守 ready/valid 时序且不采样冲突拍响应。
    requirements: [DTA-FP-005]
  - id: FG-MBIST
    behavior: >-
      通过 boreChildrenBd 控制口对 8 个 tag bank 进行原始 86-bit 行读写、2-bit 字节掩码写、ack 响应和功能端口可见性。
    source: "docs/spec/design/functional-points-duplicated-tag-array.md#DTA-FP-008"
    responsibility: >-
      本层 DuplicatedTagArray 的 MbistPipeDcacheTag 与 8 个 TagSRAMBank 旁路访问；外部 MBIST 控制器和上层调度不在本层。
    requirements: [DTA-FP-008]
  - id: FG-MBIST-BOUNDARY
    behavior: >-
      MBIST 管线时序、地址端口选择、bore_all 广播与 outdata 选择，以及 MBIST/DFT 与功能端口的并发边界和 DFT 常量约束。
    source: "rtl/duplicated_tag_array/SRAMTemplate_278.sv"
    responsibility: >-
      本层 DuplicatedTagArray 的 MBIST 管线与单端口复用；MBIST/功能并发合法域和功能模式下 sigFromSrams_* 常量需由上层与设计 owner 确认。
    requirements: [DTA-FP-009, DTA-FP-010]
requirements:
  - id: DTA-FP-001
    statement: >-
      复位释放后，硬件用 256 个时钟沿按 set 0..255 递增扫描，将每个 set 的全部 4 个 way 写为零码字（tag=0、ECC=0）；扫描期间 SRAM 单端口被写占用，四个读端口都不接收读请求；扫描结束后读端口恢复接收，任意 set 读出的 4 个 43-bit 码字均为零码字。
    precondition: >-
      复位曾有效并已释放；时钟持续运行；无 MBIST 请求；扫描期间不要求功能写生效；扫描完成前不发起需要被接受的功能读。
    observation: >-
      扫描期间 io_read_3_ready 应为低（无功能写时扫描完成后为高）；扫描完成后通过四个读端口的 io_resp_<port>_<way> 读取全部 256 set 的 4 个 43-bit 码字应为零；端口 0..2 未导出 ready，其扫描期间拒绝只能通过端口 3 ready、响应不更新和后续时序间接核对，属于观察限制。
    timing: >-
      复位释放后的前 256 个上升沿依次写 set 0..255；扫描期间 io_read_3_ready=0；扫描结束后的上升沿起可接受功能读，读请求被接受后下一时钟沿输出目标 set 码字。
    source: "docs/spec/design/functional-points-duplicated-tag-array.md#DTA-FP-001"
    basis: confirmed
  - id: DTA-FP-002
    statement: >-
      同一 set 的 4-way 码字被复制保存在 4 份 TagArray 中；任一读端口读某 set 时，都必须返回与其它端口完全相同的 4 个 43-bit 码字；读操作不修改任何副本。
    precondition: >-
      复位扫描完成；目标 set 已通过功能写或 MBIST 写建立已知码字；读请求在合法时机发出且不与写或 MBIST 占用冲突。
    observation: >-
      采集四个读端口在合法读请求后的 io_resp_<port>_<way>（4 port × 4 way × 43 bit），逐端口逐 way 比较；读后再次读取或改写其它 set 后回读确认读未改变副本。
    timing: >-
      读请求在上升沿被接受后，目标 set 的 4-way 码字在下一时钟沿后有效；同拍多个端口读同一 set 时各自输出相同码字。
    source: "docs/spec/design/functional-points-duplicated-tag-array.md#DTA-FP-002"
    basis: confirmed
  - id: DTA-FP-003
    statement: >-
      256 个 set 是独立存储行；写某个 set 只改变该 set 的选中 way，读某个 set 只返回该 set 的码字；set 0 和 set 255 的边界行为与中间 set 相同。
    precondition: >-
      复位扫描完成；使用 8-bit set 索引；写/读请求合法且无冲突。
    observation: >-
      写目标 set 后读取目标 set、相邻 set、跨 64-set 区间 set 及边界 set 0/255 的 io_resp_<port>_<way>，与独立 256×4-way 模型比较；未写 set 保持零码字。
    timing: >-
      写在上升沿生效；读请求被接受后下一时钟沿输出目标 set 码字。
    source: "docs/spec/design/functional-points-duplicated-tag-array.md#DTA-FP-003"
    basis: confirmed
  - id: DTA-FP-004
    statement: >-
      写请求的 io_write_bits_way_en[3:0] 按位选择更新的 way；只有置位的 way 更新 tag/ECC，其它 way 保留原码字；单 way、任意两 way、任意三 way、全 way 和 way_en=0 都必须成立；way_en=0 的写不改变任何 way，但仍占用写端口一拍。
    precondition: >-
      复位扫描完成；目标 set 各 way 已有已知旧码字；无 MBIST 占用；写请求在 io_write_valid 有效时提交。
    observation: >-
      写前记录四个 way 码字，写后从读端口读取目标 set 的 io_resp_<port>_<way> 与独立模型比较；way_en=0 写前后所有 way 不变；同拍观察 io_read_3_ready 为低以确认端口被占用。
    timing: >-
      写在上升沿更新 SRAM；way_en=0 写仍在该拍阻塞功能读。
    source: "docs/spec/design/functional-points-duplicated-tag-array.md#DTA-FP-004"
    basis: confirmed
  - id: DTA-FP-005
    statement: >-
      标签 SRAM 是单端口；写有效或复位扫描时 io_read_3_ready 为低，读请求不生效；无写时 ready 为高，读请求在下一个时钟沿后返回目标 set 的 4-way 码字；写与读同拍时读被拒绝，不能让读看到写了一半的行。
    precondition: >-
      复位扫描完成；无 MBIST ack 覆盖单端口；读/写请求符合有效电平约定。
    observation: >-
      观察 io_read_3_ready 和四个读端口的 io_resp_<port>_<way>；冲突拍前后比较码字与独立模型，确认写结果完整且读未产生新结果；写拍输出不可当作有效读响应。端口 0..2 未导出 ready，其冲突拒绝只能由响应/时序间接核对。
    timing: >-
      无写时读请求在上升沿被接受，下一时钟沿后输出；写有效拍 io_read_3_ready=0 且读不生效；写提交在上升沿生效。
    source: "docs/spec/design/functional-points-duplicated-tag-array.md#DTA-FP-005"
    basis: confirmed
  - id: DTA-FP-006
    statement: >-
      一次写提交后，从任意读端口都能读到新码字；连续写同一 set 的不同 way 后，每个 way 保留最近一次写入的值；未选中的 way 不被邻近 way 的写污染。
    precondition: >-
      复位扫描完成；写请求被接受；后续读请求在合法时机发出且不与写冲突。
    observation: >-
      写后从四个读端口读取 io_resp_<port>_<way>，与独立模型记录的最新写入码字逐 way 比较；未选中 way 与写前快照比较。
    timing: >-
      写上升沿生效；后续读请求被接受后下一时钟沿输出新码字。
    source: "docs/spec/design/functional-points-duplicated-tag-array.md#DTA-FP-006"
    basis: confirmed
  - id: DTA-FP-007
    statement: >-
      写端口只提供 36-bit tag；RTL 用固定线性 XOR 网络生成 7-bit 校验，与 tag 拼成 43-bit 码字存入 SRAM；tag 原样出现在码字低 36 位；相同 tag 的码字与 set/way/端口无关；编码满足 ecc(a^b)=ecc(a)^ecc(b)；tag=0 的码字为 0；任意单 bit tag 差异都产生非零校验差异。
    precondition: >-
      复位扫描完成；写请求合法；独立参考编码器按提供的 XOR 常量实现，不读取 DUT 输出学习答案。
    observation: >-
      读取目标 way 的 43-bit 码字，拆分低 36 位 tag 和高 7 位 ECC，与独立编码器计算值比较；覆盖零 tag、单 bit tag、线性组合及稠密 tag。
    timing: >-
      写提交后按功能读延迟返回码字；编码结果与 set/way/端口无关。
    source: "docs/spec/design/functional-points-duplicated-tag-array.md#DTA-FP-007"
    basis: confirmed
  - id: DTA-FP-008
    statement: >-
      当 boreChildrenBd_bore_req 有效且 bore_array 选中 0x20..0x27 之一时，DFT 控制口在下一拍把地址/数据/写掩码送到对应 TagSRAMBank，bore_ack 在请求后一拍有效；DFT 写按 2-bit 字节掩码直接写入原始 86-bit SRAM 行（绕过 SECDED 编码）；DFT 读在请求后第二拍返回该行的原始 86-bit 数据，未选中的 bank 不参与输出；DFT 写后的原始行对功能读端口可见（低 43 位属于低 way，高 43 位属于高 way）；8 个 bank（4 份 TagArray × 2 个 SRAM bank）都可独立选中。
    precondition: >-
      复位扫描完成；bore_array 在合法域 0x20..0x27；无功能读/写冲突；sigFromSrams_bore_* 功能模式常量固定；bore_req/读写使能/掩码/地址/数据满足接口约定。
    observation: >-
      观察 boreChildrenBd_bore_ack 与 boreChildrenBd_bore_outdata[85:0]；DFT 写后通过功能读端口读取低/高 43 位；按 array ID、读写、2-bit wmask、addr/addr_rd、载荷形态组合比较。
    timing: >-
      req 有效后下一时钟沿 bore_ack 有效；DFT 写在该后续沿写入 SRAM；DFT 读的 outdata 更新沿需以真实 RTL 时序核对（资料表述与历史报告的拍数口径不同）。
    source: "docs/spec/design/functional-points-duplicated-tag-array.md#DTA-FP-008"
    basis: confirmed
  - id: DTA-FP-009
    statement: >-
      从 RTL 推断，MBIST 请求在采样沿后使 bore_ack=reqReg，下一沿由 SRAMTemplate 执行 MBIST 读写；SRAM 访问地址取 bore_addr_rd[7:0]（bore_addr 未进入 SRAMTemplate 地址选择），MBIST 读数据经 rdataReg 在后续沿更新 bore_outdata；bore_all=1 时向全部 8 个 bank 广播 doSpread，但 bore_outdata 仍只按 arrayReg 选择输出。以上为 RTL 推断，需与设计合同核对，尤其是写地址应使用 bore_addr 还是 bore_addr_rd。
    precondition: >-
      复位扫描完成；bore_array 在 0x20..0x27；功能端口不并发；MBIST 请求按约定驱动。
    observation: >-
      采样 boreChildrenBd_bore_ack、boreChildrenBd_bore_outdata 与功能读端口响应；用 bore_addr 与 bore_addr_rd 取不同值的测试区分写地址选择；用 bore_all=1 观察哪些 bank 被写入以及 outdata 来源。
    timing: >-
      以真实 RTL 上升沿关系为准：req 采样沿后 ack 有效；下一沿 SRAM 访问；rdataReg 更新后 outdata 有效。具体拍号在后续验证中冻结。
    source: "rtl/duplicated_tag_array/SRAMTemplate_278.sv"
    basis: inferred
    next_action: >-
      向设计 owner 确认 MBIST 写地址端口和 bore_all 语义；在真实 RTL 测试中区分 bore_addr 与 bore_addr_rd 并记录精确拍号，确认是否构成 RTL 缺陷候选。
  - id: DTA-FP-010
    statement: >-
      从 RTL 推断，bore_ack 有效时 SRAMTemplate 用 MBIST 读写使能覆盖功能读写，但 TagSRAMBank 的 io_read_ready 只由 ~wen（复位扫描或功能写）决定，未包含 MBIST 占用；同时 sigFromSrams_bore_ram_hold=1 会屏蔽功能写，其余 sigFromSrams_* 为 DFT/门控专用。设计合同需明确 MBIST 与功能事务是否允许并发，以及功能模式下这些 DFT 输入的合法常量。
    precondition: >-
      功能模式或 MBIST 模式下按合同驱动；当前资料仅说明 DCache 功能模式 sigFromSrams_* 恒 0，未说明 MBIST 与功能并发许可。
    observation: >-
      在 bore_ack 有效拍同时驱动功能读/写，观察 io_read_3_ready、功能响应与 MBIST outdata；驱动 ram_hold=1 观察功能写是否被屏蔽；观察 sigFromSrams_* 各输入的功能影响。
    timing: >-
      并发冲突按上升沿采样关系核对；合法/非法并发域待确认。
    source: "rtl/duplicated_tag_array/TagSRAMBank.sv"
    basis: open
    next_action: >-
      向设计 owner 确认 MBIST 与功能事务的并发合法性及功能模式下 sigFromSrams_* 的固定常量；按确认结果补合法/非法域场景。
checkpoints:
  - id: CK-RESET
    requirement: DTA-FP-001
    stimulus: >-
      施加并释放复位；扫描期间对读端口 3 发起读并观察 ready；扫描完成后对全部 256 set 的 4 个 way 发起合法读；可在复位前写入非零码字以确认清零效果。
    observation: >-
      扫描期间采样 io_read_3_ready 与合法读响应拍；扫描完成后在合法读请求后的响应拍采样各端口 io_resp_<port>_<way>；端口 0..2 无 ready，记录其拒绝仅能间接核对。
    comparison: >-
      独立模型要求扫描期间 io_read_3_ready=0 且不产生有效读响应，扫描完成后无写时 ready=1，全部 256×4 个 43-bit 码字均为 0；完成义务为同时观察扫描中、扫描边界和扫描后全 256 set。
  - id: CK-READ-CONSIST
    requirement: DTA-FP-002
    stimulus: >-
      复位扫描完成后写入已知码字；分别由 4 个读端口读同一 set、同拍 4 端口读同一 set、同拍读不同 set；读后回读或改写其他 set。
    observation: >-
      在合法读请求后的响应拍采样 4 port × 4 way 的 io_resp_<port>_<way>；同拍多端口同时采样；记录读前后目标 set 快照。
    comparison: >-
      与独立 256×4-way 模型逐端口逐 way 比较，四端口结果彼此相等且等于模型；读前后副本内容不变；完成义务为覆盖 4 端口及同拍同/不同 set 组合。
  - id: CK-SET-INDEP
    requirement: DTA-FP-003
    stimulus: >-
      写目标 set 的若干 way；覆盖 set 0、set 255、相邻 set 和跨 64-set 区间 set，并对目标及周边 set 发起读。
    observation: >-
      在合法读响应拍采样目标、相邻、跨区和边界 set 的 io_resp_<port>_<way>，同时记录写前快照。
    comparison: >-
      与独立模型比较：仅目标 set 的选中 way 更新，其他 set 保持原值或零码字；set 0/255 与中间 set 行为一致；完成义务为覆盖边界与跨区 set 独立性。
  - id: CK-WAY-MASK
    requirement: DTA-FP-004
    stimulus: >-
      对已初始化 set 依次施加单 way（4 种）、双 way 组合、三 way 组合、全 way 与 way_en=0 写；每次写后读回目标 set。
    observation: >-
      写前和写后合法读响应拍的 io_resp_<port>_<way>；写拍采样 io_read_3_ready。
    comparison: >-
      与独立模型比较：仅 way_en 置位 way 更新为新码字，未置位 way 保留旧码字；way_en=0 全部 way 不变；写拍 ready=0；完成义务为覆盖 4-bit 掩码的单/双/三/全/零类别。
  - id: CK-RW-CONFLICT
    requirement: DTA-FP-005
    stimulus: >-
      执行只读、只写、读写同拍（同 set 与不同 set）和连续背靠背读；在写拍同时置读 valid。
    observation: >-
      采样写拍与无写拍的 io_read_3_ready、合法读响应拍的 io_resp_<port>_<way>、冲突前后码字；写拍输出不当作有效读响应。
    comparison: >-
      与独立模型比较：无写时 ready=1 且读响应正确；写拍 ready=0 且读不生效，写后码字完整无半写；完成义务为覆盖同/不同 set 冲突和背靠背读；端口 0..2 无 ready 的限制保留记录。
  - id: CK-WRITE-VISIBILITY
    requirement: DTA-FP-006
    stimulus: >-
      写提交后立即从不同读端口读取；连续写同一 set 的不同 way；写某一 way 时观察相邻未选中 way。
    observation: >-
      写后合法读响应拍的 io_resp_<port>_<way> 与写前快照。
    comparison: >-
      与独立模型记录的最新写入码字逐 way 比较；每个 way 保留最近一次写入值，未选中 way 不被邻近 way 写污染；完成义务为覆盖 4 端口读回和连续写不同 way。
  - id: CK-ECC
    requirement: DTA-FP-007
    stimulus: >-
      写入 tag=0、36 种单 bit tag、随机/稠密 tag 及线性组合 a、b、a^b；从各读端口读回目标 way。
    observation: >-
      合法读响应拍的 43-bit 码字，拆分为 tag[35:0] 与 ecc[6:0]。
    comparison: >-
      与按提供的 XOR 常量实现的独立编码器比较：低 36 位等于 tag；ecc(0)=0；ecc(a^b)=ecc(a)^ecc(b)；单 bit tag 差异对应非零 ecc 差异；同 tag 码字与 set/way/端口无关；完成义务为覆盖零/单 bit/线性/稠密并记录 oracle 独立性限制。
  - id: CK-MBIST
    requirement: DTA-FP-008
    stimulus: >-
      对合法 array 0x20..0x27 分别发起 MBIST 写（不同 wmask、地址、载荷）与读；DFT 写后通过功能读端口读取低/高 43 位；覆盖全部 8 个 bank。
    observation: >-
      采样 boreChildrenBd_bore_ack、bore_outdata[85:0] 和功能读响应 io_resp_<port>_<way>，按冻结后的有效拍采样。
    comparison: >-
      与独立模型比较：ack 与请求拍关系符合冻结时序；DFT 写后原始 86-bit 行等于按 wmask 合并的写入数据；DFT 读返回对应 bank 原始行；功能读低/高 43 位对应写数据；未选中 bank 不参与 outdata；完成义务为 8 bank × 读写 × wmask/载荷覆盖。
  - id: CK-MBIST-PIPE
    requirement: DTA-FP-009
    stimulus: >-
      用 bore_addr 与 bore_addr_rd 取不同值发起 MBIST 写/读；驱动 bore_all=1 与不同 array；记录 req/ack/outdata 及功能可见性的精确拍号。
    observation: >-
      采样 bore_ack、bore_outdata 和功能读端口，按上升沿记录拍号。
    comparison: >-
      与 RTL 推断管线及设计 owner 确认的地址端口/广播语义比较，区分 bore_addr 与 bore_addr_rd 的写地址选择以及 bore_all 对 8 bank 写入和 outdata 来源的影响；不符时保留 FAIL/候选；完成义务为冻结精确拍号并关闭 inferred/open 项。
  - id: CK-MBIST-CONCURRENCY
    requirement: DTA-FP-010
    stimulus: >-
      在 bore_ack 有效拍同时驱动功能读/写；驱动 ram_hold=1 观察功能写；在功能模式驱动 sigFromSrams_* 常量。
    observation: >-
      采样 io_read_3_ready、功能响应、MBIST outdata 和写入结果。
    comparison: >-
      按设计 owner 确认的合法并发域比较；若禁止并发则合法域外不作为功能反例，若允许并发则核对 ready 与功能访问不被静默丢弃；记录 ram_hold 屏蔽功能写的行为；完成义务为取得确认并区分合法/非法域。
```
