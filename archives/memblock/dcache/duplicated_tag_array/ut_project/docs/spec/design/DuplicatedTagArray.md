
# DuplicatedTagArray 设计规格

## 1. DUT、参数与版本

本次 DUT 为工作区顶层 `DuplicatedTagArray`（RTL 文件 `DuplicatedTagArray/DuplicatedTagArray.sv`，由 CIRCT firtool-1.162.0-param 生成）。它是 DCache 的标签叶块：4 份完全相同的 `TagArray` 副本（`array_0`..`array_3`）提供 4 个读端口，每份 `TagArray` 包含 2 个 `TagSRAMBank`，每个 bank 为 256 set × 2 way × 43-bit 码字（低 43 位为 way0/2，高 43 位为 way1/3），合计 256 set × 4 way。写端口是 4 份副本共享的单写口；MBIST/DFT 口通过 `MbistPipeDcacheTag` 广播到 8 个 SRAM bank（array ID `0x20`..`0x27`）。

从端口位宽与 `TagArray.scala` 可核对到的参数（均来自实现，保持 inferred）：`nSets=256`、`nWays=4`、`readPorts=4`、`DCacheWayDiv=2`、`tagBits=36`、`tagECCBits=7`、`encTagBits=43`、`idxBits=8`、`way_en` 宽度 4、`EnableTagEcc=true`、`hasMbist=true`。实际 RTL 输入清单和文件哈希以 `ut_project/results/input_inventory.json` 为准（11 个被盘点 RTL/源码文件）；`DuplicatedTagArray/filelist.f` 列出参与编译的 9 个 `.sv` 文件，`TagArray.scala` 与 `DCacheWrapper.scala` 是上游源码上下文而非本次编译输入。

版本与来源状态：工作区没有锁定 git commit 或签核基线；`DuplicatedTagArray/design__README.md` 记录的是历史基线观察并明确标注“设计确认待完成”“新基线未验收”。`DuplicatedTagArray/design__functional-points-duplicated-tag-array.md` 是本次可用的功能点输入，但其第 63-64 行自述参考编码器直接取自生成 RTL 的 XOR 常量，且 `design__README.md` 说明功能点依据来自固定基线 RTL、Chisel 源码和已有验证合同，尚未记录设计 owner 逐条确认。因此这些资料不能作为独立已确认来源：本次全部 requirements 保持 inferred 或 open，待设计 owner 提供并确认签核规格与基线后再升级；不从 RTL 现状或端口清单反推需求全集。

## 2. 时钟、复位与端口清单

### 2.1 时钟与复位

- 单时钟 `clock`：`TagSRAMBank.rst_cnt`、`SRAMTemplate_278.respReg/rdataReg/_RW0_raddr_d0`、`array_256x86.Memory` 和 `MbistPipeDcacheTag` 寄存器均在 `clock` 或其门控派生时钟（`SRAMTemplate_278` 内 `MbistClockGateCell`/`ClockGate`）的上升沿更新。`sigFromSrams_bore_*_aux_clk/aux_ckbp/cgen` 是 SRAM DFT 控制输入，不是功能时钟；功能模式下保持 0（见 4 节）。
- 复位 `reset` 为高电平有效异步置位：`TagSRAMBank`（`TagSRAMBank.sv:81-88`）、`SRAMTemplate_278.respReg`（`SRAMTemplate_278.sv:97-102`）和 `MbistPipeDcacheTag` 全部寄存器（`MbistPipeDcacheTag.sv:188-215`）用 `posedge clock or posedge reset` 异步清 0。SRAM `Memory`、`_RW0_raddr_d0`、`_RW0_rmode_d0`（`array_256x86.sv:73-81,97-101`）和 `rdataReg`（`SRAMTemplate_278.sv:103-106`）没有复位。
- 复位不是握手事务：DUT 没有 reset-ready、reset-done 或扫描计数器输出；复位期间 `rst_cnt=0`，`wen=1`，`io_read_ready=0`，若时钟仍在翻转则 set 0 会被反复写零；复位释放后的 256 个时钟上升沿依次写 set 0..255 的全部 way，之后 `rst_cnt[8]=1`、`io_read_3_ready=~io_write_valid`。扫描完成只能通过 ready 变化和读响应间接观察（OBS-RESET-DONE），具体生效沿与扫描拍数待设计 owner 确认。
- 复位在途事务的取消边界没有独立依据：异步清控制寄存器不恢复 SRAM 存储，释放后重新扫描会覆盖全部 set；该语义作为 open 要求 `DTA-RESET-INFLIGHT` 保留，不把实现现象当作确认合同。

### 2.2 端口方向、位宽与责任

端口清单来自 `DuplicatedTagArray.sv:2-101`、`TagArray.sv:2-51`、`TagSRAMBank.sv:46-76` 与 `MbistPipeDcacheTag.sv:46-140`。DUT 不虚构握手义务：写端口无导出 ready，读端口 0..2 无导出 ready，响应输出无 valid，reset 无 ready/done。

| 端口组 | 方向 | 位宽 / 数量 | 本层连接与语义 | 上游 / 下游责任 |
|---|---|---|---|---|
| `clock` | in | 1 | 单时钟，驱动 4 份 TagArray 与 MBIST 流水 | 上层保证时钟连续有效 |
| `reset` | in | 1 | 高有效异步置位，清控制寄存器并触发 256 拍扫描 | 上层管理释放时序并在扫描完成前不发起功能事务（`design__README.md:45`）；无复位完成输出 |
| `io_read_0_valid` / `io_read_0_bits_idx` | in | 1 / 8 | 直连 `array_0` 的读请求；无对应 ready 输出（OBS-READY-0..2） | load/store/mainPipe 消费者驱动；父级以 `tag_write_intend` 门控访问（`DCacheWrapper.scala:1286-1310`） |
| `io_read_1_valid` / `io_read_1_bits_idx` | in | 1 / 8 | 直连 `array_1`；无 ready 输出 | 同上 |
| `io_read_2_valid` / `io_read_2_bits_idx` | in | 1 / 8 | 直连 `array_2`；无 ready 输出 | 同上 |
| `io_read_3_valid` / `io_read_3_bits_idx` / `io_read_3_ready` | in / in / out | 1 / 8 / 1 | `array_3` 读口；`io_read_3_ready` 是 8 个 bank 公共 ready 条件的唯一导出代表 | 上层 mainPipe 消费者；父接口在 Scala 中还为端口 0..2 提供 ready，本次导出缺失记录为观察缺口 |
| `io_resp_0..3_0..3` | out | 16 × 43 | 端口 p 的 way w：way0=bank0[42:0]、way1=bank0[85:43]、way2=bank1[42:0]、way3=bank1[85:43]；无 valid | 消费者读取完整 4-way 向量并自行选 way；响应仅在已接受读下一拍有合同语义（OBS-RSP-VALID） |
| `io_write_valid` / `io_write_bits_idx` / `io_write_bits_way_en` / `io_write_bits_tag` | in | 1 / 8 / 4 / 36 | 4 份副本共享写口；ECC 由顶层按 tag 计算后送入各 bank；无导出 write-ready，无 `vaddr` 输入 | MainPipe 仲裁后驱动；父级用 `tag_write_intend` 协调（`DCacheWrapper.scala:1287-1317`）；写只在扫描完成后提交 |
| `boreChildrenBd_bore_array` / `all` / `req` / `writeen` / `be` / `addr` / `indata` / `readen` / `addr_rd` | in | 6 / 1 / 1 / 1 / 2 / 9 / 86 / 1 / 9 | MBIST/DFT 请求与数据，经 `MbistPipeDcacheTag` 广播到 8 bank；合法 array ID 0x20..0x27 | DFT/MBIST 控制器驱动；功能模式下 DFT 控制为空闲；`addr` 与 `addr_rd` 路径见 OBS-MBIST-ADDR |
| `boreChildrenBd_bore_ack` / `outdata` | out | 1 / 86 | MBIST 请求确认与选中 bank 的原始 86-bit 读数据 | DFT/MBIST 控制器消费；输出选择与延迟见 DTA-MBIST |
| `sigFromSrams_bore_0..7_ram_hold` / `ram_bypass` / `ram_bp_clken` / `ram_aux_clk` / `ram_aux_ckbp` / `ram_mcp_hold` / `cgen` | in | 8 bank × 7 = 56 | 每个 SRAM bank 的 DFT 广播/时钟控制输入 | DFT 控制器/上层保证功能模式下为 0；非零行为不在功能范围（OBS-DFT-CTRL） |

array 槽位与 bank 映射（由 `MbistPipeDcacheTag.sv:159-182,260-331` 与 `DuplicatedTagArray.sv:188-588` 连接关系核对）：

| MBIST array ID | 选中实例 | 对应读端口与 way | `sigFromSrams_bore_*` 槽位 |
|---|---|---|---|
| 0x20 | `array_0` bank0 | 端口 0 的 way0/way1 | bore_0 |
| 0x21 | `array_0` bank1 | 端口 0 的 way2/way3 | bore_1 |
| 0x22 | `array_1` bank0 | 端口 1 的 way0/way1 | bore_2 |
| 0x23 | `array_1` bank1 | 端口 1 的 way2/way3 | bore_3 |
| 0x24 | `array_2` bank0 | 端口 2 的 way0/way1 | bore_4 |
| 0x25 | `array_2` bank1 | 端口 2 的 way2/way3 | bore_5 |
| 0x26 | `array_3` bank0 | 端口 3 的 way0/way1 | bore_6 |
| 0x27 | `array_3` bank1 | 端口 3 的 way2/way3 | bore_7 |

## 3. 责任边界与来源映射

| 行为 ID / 语义 | 来源与条款 | 本层责任与合法输入前提 | 观察点与禁止副作用 | 上层承接 | 状态 |
|---|---|---|---|---|---|
| DTA-CLK-RST 时钟与异步复位 | `DuplicatedTagArray.sv:2-4`；`TagSRAMBank.sv:78-88`；`SRAMTemplate_278.sv:97-106` | 本层：单时钟更新、reset 高有效异步清控制寄存器；SRAM 存储不复位；无 reset-done 端口 | 观察 clock/reset、复位与扫描期间 `io_read_3_ready` 及扫描后读；不得假定存在 reset 握手 | 上层管理复位释放与扫描期间静默（`design__README.md:45`） | inferred |
| DTA-RESET 复位扫描清零 | `design__functional-points-duplicated-tag-array.md#DTA-FP-001`；`TagSRAMBank.sv:78-88,116-120,140` | 本层：释放后 256 拍逐 set 写零码字并阻塞读；写入只在扫描完成后提交 | 观察 `io_read_3_ready` 与扫描后读出的 4-way 码字；不得把扫描中 write_valid 当作已提交 | 扫描完成前不发起功能事务由上层保证 | inferred |
| DTA-RESET-INFLIGHT 复位取消边界 | `TagSRAMBank.sv:78-88`；`MbistPipeDcacheTag.sv:188-215`；`design__README.md:45` | 本层：在途读/写/MBIST 遇复位的终态待 owner 确认；实现推断为异步清控制寄存器、释放后重扫覆盖全表 | 观察复位沿前后响应/ack/outdata 与重扫后码字；不得宣称取消语义已验证 | 复位生效沿与未提交事务边界需上层/设计 owner 确认 | open |
| DTA-READ-REP 四份副本读一致 | `...#DTA-FP-002`；`DuplicatedTagArray.sv:188-493` | 本层：4 个读端口对同一 set 返回相同 4-way 码字；读不修改存储；仅在副本未被单副本 MBIST 写破坏时成立 | 逐端口、逐 way 比较 43-bit 响应；禁止读产生写副作用；端口 0..2 ready 与响应 valid 已记录为观察缺口 | 4 个读请求来自 DCache load/store/mainPipe；父级门控 `tag_write_intend` | inferred |
| DTA-SET-ADDR set 独立寻址 | `...#DTA-FP-003`；`TagSRAMBank.sv:109-120` | 本层：256 set 独立寻址，set 0/255 与中间 set 同构；写某 set 不改其他 set；MBIST 地址路径见 DTA-MBIST | 比较目标 set 与相邻/边界 set 的码字；禁止跨 set 污染 | set 编码由上层请求给出 | inferred |
| DTA-WAY-MASK way 掩码写 | `...#DTA-FP-004`；`TagArray.sv:53-113`；`TagSRAMBank.sv:116-120`；`SRAMTemplate_278.sv:96,149-150` | 本层：`way_en[3:0]` 只更新置位 way；未选中 way 保留；`way_en=0` 仍占写端口一拍但不改存储 | 比较各 way 码字与独立模型；禁止未选 way 被污染；写拍内读 ready 为低（含零掩码写） | 上层 `TagWriteReq.way_en` 决定掩码 | inferred |
| DTA-WAR-VIS 写后读可见性 | `...#DTA-FP-006`；`TagSRAMBank.sv:79-120` | 本层：一次写提交后所有副本端口可见新码字；连续写同一 set 的不同 way 各自保留最近值；无并发 MBIST | 写后从 4 端口读并比较；禁止邻近 way 污染与丢写 | 写请求由 MainPipe 仲裁后给出 | inferred |
| DTA-RW-MUTEX 单端口读写互斥与读延迟 | `...#DTA-FP-005`；`TagSRAMBank.sv:79-80,112-140`；`SRAMTemplate_278.sv:90-96` | 本层：写有效或复位扫描时 `io_read_3_ready=0`、读不接收；无写且扫描完成后读接收、下一拍返回目标 set 码字；响应无 valid | 观察 ready 与独立判定已接受读的响应；禁止读看到写了一半的行；端口 0..2 ready 缺失、MBIST 并发时 ready 未建模 | 上层用 `tag_write_intend` 协调读请求 | inferred |
| DTA-ECC SECDED 码字生成 | `...#DTA-FP-007`；`DuplicatedTagArray.sv:122-169,202-215` | 本层：36-bit tag 原样放低 36 位，7-bit ECC 由固定线性 XOR 网络生成；同 tag 同码字；线性；tag=0 码字为 0；任意单 bit 差异产生非零校验差异 | 比较 43-bit 码字与独立线性编码公式；禁止按 set/way/端口改变编码；精确常量见 DTA-ECC | 上层只提供 36-bit tag，ECC 由本层计算；独立编码规格待 owner 提供 | inferred |
| DTA-MBIST MBIST/DFT 旁路访问 | `...#DTA-FP-008`；`MbistPipeDcacheTag.sv:150-215,256-331`；`SRAMTemplate_278.sv:81-157` | 本层：合法 array ID 0x20..0x27 的请求经流水后 ack，按 2-bit 掩码读写原始 86-bit 行并绕过 ECC；`all` 广播读写使能到 8 bank，输出仅选 arrayReg 对应 bank；RTL 对读写都使用 `addr_rd[7:0]` 并忽略 `addr` | 观察 ack、outdata 及后续功能读；禁止未选中 bank 被写/影响输出；DFT 写只更新选中副本，跨端口可见性与并发限制待确认 | DFT/MBIST 控制器产生请求；功能模式 DFT 时钟/控制为 0；上层需在 DFT 与功能之间静默 | inferred |

**来源归属补充（未分类来源显式留项）**：上表行为族只覆盖设计要求来源（`DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001..008`、生成 RTL 实现定位、`TagArray.scala`/`DCacheWrapper.scala` 上游上下文与 `design__README.md:45` 扫描静默约束）。以下盘点来源不构成独立设计要求、未并入 `behavior_groups`：`DuplicatedTagArray/verification__README.md` 与 `DuplicatedTagArray/verification__duplicated-tag-array-20261024.md` 是既有验证合同/历史运行报告（非 `confirmed` 依据，其覆盖组仅作后续覆盖实现参考）；`DuplicatedTagArray/filelist.f` 是编译输入清单；`DuplicatedTagArray/sram_array_1p256x86m43s1h0l1b_dcsh_tag.sv`、`ClockGate.sv`、`MbistClockGateCell.sv` 为 SRAM 包装/门控实现细节，无独立行为要求；DFT 控制输入 `sigFromSrams_bore_*`、非法 array ID 与复位在途取消边界分别按第 4/5 节的范围外残余或 open 要求保留（`OBS-DFT-CTRL`、`OBS-MBIST-ADDR`、`DTA-RESET-INFLIGHT`），不以“其他”掩盖。

## 4. 合法输入域与已知边界

- 复位与扫描：`reset` 高有效异步置位；释放后 256 个时钟沿完成 0..255 set 的扫描清零（实现推断）。扫描期间功能读不接收，`io_read_3_ready=0`；扫描期间出现 `io_write_valid` 时实现不提交该功能写（因 `waddr/wdata/wmask` 被扫描选择覆盖），但上游合同已约定扫描完成前不发起功能事务（`design__README.md:45`），故“扫描中写不提交”保持 inferred 而非已确认要求。复位在途事务取消边界为 open。
- 功能写：`io_write_valid` 配合 `io_write_bits_idx[7:0]`、`io_write_bits_way_en[3:0]`、`io_write_bits_tag[35:0]`；写端口无导出 ready（Scala 中 `DuplicatedTagArray` 将 `io.write.ready` 置为 true.B，生成顶层无此端口）；合法写只在扫描完成后提交。写拍内所有读端口被阻塞（即使 `way_en=0`）。写不要求 DUT 返回 ready，但上层须遵守扫描静默与写/读协调；`way_en` 位映射见 DTA-WAY-MASK。`vaddr` 字段仅存在于上层 `TagWriteReq`（`DCacheWrapper.scala:1423` 由父级自用），本 DUT 不导出也不使用。
- 功能读：`io_read_0..3_valid` 与各自 8-bit `idx`；合法读只在扫描完成且 `io_write_valid=0`（以及无并发 MBIST，待 owner 确认）时被接受；接受条件为 `io_r_req_valid = ~wen & io_read_valid`，其中 `wen = ~rst_cnt[8] | io_write_valid`，故全部 4 端口共享同一接受条件。读延迟一拍；响应输出 `io_resp_*` 是 SRAM 组合输出，无 valid，只在已接受读的下一拍具有合同语义；未接受拍（含写拍、扫描拍、空闲拍）的响应不得比较。顶层仅导出 `io_read_3_ready`，端口 0..2 的 ready 未导出（观察缺口）；Scala 读请求含 `way_en` 但生成端口没有该字段，且 `TagSRAMBank.scala` 计算的 `rmask` 未被使用（观察项 OBS-READ-WAYEN）。
- MBIST/DFT：`boreChildrenBd_bore_req` 与合法 `bore_array`（`0x20`..`0x27`）或 `bore_all`；payload 为 `writeen`/`readen`、`be[1:0]`、`addr[8:0]`、`addr_rd[8:0]`、`indata[85:0]`，在请求捕获沿保持稳定；`bore_array` 在合法范围外且 `all=0` 不是本 DUT 的合法功能对象（对应 data SRAM 等阵列），不得作为正常功能反例。实现中 `reqReg <= req` 无条件更新，因此非法 array 下 ack 仍可能脉冲但无 bank 被访问（出域现象，不当作验收 PASS/FAIL）。`bore_all=1` 时读写使能广播到全部 8 bank，但 `bore_outdata` 仅由 `arrayReg` 命中的 array 提供（非法 array 时为 0）。RTL 在 `SRAMTemplate_278.sv:143-146` 对 MBIST 读和写均用 `bore_addr_rd[7:0]` 作为地址，`bore_addr` 未被使用，`addr_rd[8]` 被截掉；功能点文档只笼统写“地址/数据/写掩码”，未明确 DFT 写地址路径，保留 open（OBS-MBIST-ADDR）。DFT 写仅写入选中的单个物理 bank（单个 TagArray 副本的一个 bank），不广播到其他副本；功能读端口对应关系见 2.2 表，跨端口可见性待 owner 确认（OBS-MBIST-VIS）。MBIST 与功能事务的并发规则未定义：MBIST ack 拍期间 `io_read_ready` 仍仅由 `~wen` 产生，功能写被 ack 拍选中，功能读可能看到 ready=1 但 SRAM 地址/端口被 MBIST 占用（OBS-MBIST-CONCURRENT）；在 owner 确认前合法域按 DFT/功能互斥组织。
- DFT 时钟/控制：`sigFromSrams_bore_0..7_*`（每 bank 7 个，共 56 个输入）为 SRAM DFT 广播/门控输入；功能模式下保持 0。其中 `ram_hold` 会通过 `finalRamWen = wckEn & ~io_broadcast_ram_hold` 抑制 SRAM 写使能；`cgen` 接 `ClockGate.TE`，`aux_clk/aux_ckbp` 等属门控时钟控制。驱动这些非零值不属于功能行为，登记为范围外残余（OBS-DFT-CTRL）；其 toggle 缺口不能当作功能遗漏，也不能为覆盖而修改功能模式激励。
- 上层责任：`DCacheWrapper.scala:1280-1322` 显示 4 个读口来自 load/store/mainPipe，父级对 ldu/stu 的 `tag_read.ready` 赋 `!tag_write_intend`，并断言 `!RegNext(!tag_write_intend && tagArray.io.write.valid)`；写端口经 Arbiter 连接。父级仲裁、`DCacheWrapper` 的 assert、Uncache/WPU/CSR/L2 通道和完整 MemBlock 组合均不由本 DUT 验证承接。
- 下游消费：消费者（load/mainPipe 等）取得 `io_resp_p_*` 的完整 4-way 向量，不依赖本 DUT 的读 `way_en`；`io_read_3_ready` 仅代表端口 3（与内部 8 个 bank 同式，但端口 0..2 无导出字段）。

## 5. 观察精度与未证明义务

三向核对的写者/读者定位：`DuplicatedTagArray.sv:2-101,188-493`、`TagArray.sv:5,53-113`、`TagSRAMBank.sv:46-140`、`SRAMTemplate_278.sv:78-157`、`MbistPipeDcacheTag.sv:150-331`、上游 `TagArray.scala:26-154` 与 `DCacheWrapper.scala:1280-1322`。

| id | 字段 / 行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 / 影响 |
|---|---|---|---|---|---|---|---|
| OBS-RSP-VALID | 读响应有效限定 | 每 way 43-bit，无 valid | `io_resp_0..3_0..3`（16×43） | load/mainPipe 需要知道何拍响应属于已接受读 | 承接待定：端口无 valid，响应是 SRAM 组合输出；仅在独立判定已接受读的下一拍比较 | 设计 owner 确认响应 valid 约定，或导出/上层提供有效指示 | 上层；不能把未接受拍响应变化判为功能失败，也不能在未接受拍宣称读正确的证据 |
| OBS-READY-0..2 | 端口 0..2 读 ready | 每 bank 1-bit `io_read_ready` | 顶层仅 `io_read_3_ready`；`array_0..2` 的 ready 为 unused | Scala 顶层 `io.read(i).ready` 对所有端口存在；父级部分路径用 `tag_write_intend` 自行门控 | 保留交接面限制：端口 0..2 无导出，不能直接比较各端口 ready；可用独立接受条件与端口 3 代表 | 确认消费者是否只需要端口 3 代表，或由生成流程导出 `io_read_0..2_ready` | 生成流程/上层；端口 0..2 的独立 ready 缺陷不可直接观察，测试须记录该盲区 |
| OBS-READ-WAYEN | 读请求 way_en | Scala `TagReadReq.way_en` 4-bit | 生成顶层无该输入；`TagSRAMBank.scala:72` 的 `rmask` 未使用 | 消费者取得完整 4-way 响应 | 裁剪候选（有实现线索但无独立消费者合同）：DUT 始终返回全部 way，未导出读掩码 | 消费者合同确认自行选 way，或 owner 确认读 `way_en` 有意删除 | 上层；不能把读部分 way 掩码写成已验证行为，也不要求 DUT 输出不存在的字段 |
| OBS-WRITE-READY-VADDR | 写 ready 与 `vaddr` | 写请求在 `TagArray.scala:120-154` 中为 DecoupledIO 且 `io.write.ready := true.B`；`vaddr` 仅父级使用 | 顶层无 write-ready、无 `vaddr` | MainPipe 用 `tag_write_intend` 协调；`vaddr` 由父级 `dwpu.tagwrite_upd` 自用（`DCacheWrapper.scala:1423`） | `vaddr` 判定为上层字段无需本层导出；写 ready 缺失保留为接口观察项 | owner 确认写总被接受且无背压；`vaddr` 由上层合同关闭 | 上层；测试只在扫描完成且写拍驱动 valid 时假定提交，不能断言 DUT 有写背压 |
| OBS-MBIST-ADDR | MBIST 地址路径 | `bore_addr[8:0]` 与 `bore_addr_rd[8:0]`；SRAM 实际只用 `addr_rd[7:0]` | `boreChildrenBd_bore_addr/addr_rd` 输入，`outdata` 与功能读可观察效果 | DFT 控制器需要读写地址可区分 | 缺陷候选/待 owner：`mbistBd_addr` 在 `SRAMTemplate_278` 未被使用，读写都用 `addr_rd[7:0]`，bit8 被忽略 | owner 确认地址路径是预期复用还是缺陷，并明确读/写分别使用哪个地址 | MBIST/DFT 所有者；不能自动按 RTL 改平，也不能据此宣称规范正确或错误 |
| OBS-MBIST-VIS | DFT 写跨端口可见性 | 每 array 副本 2 bank × 2 way；DFT 写只作用于选中 bank 所在副本 | 功能 4 个读端口的 `io_resp`，MBIST `outdata` | 功能点说“DFT 写后的原始行对功能读端口可见”，未说明是否跨副本 | 未证明：单副本写后只有对应读端口可见（array 0x20/21→端口 0，0x22/23→端口 1，0x24/25→端口 2，0x26/27→端口 3）；其他端口副本不更新 | owner 明确 DFT 写期望作用于单 bank 还是全副本，以及跨端口一致性要求 | DFT/设计 owner；跨端口一致性检查在 DFT 写后不作无条件期望 |
| OBS-MBIST-CONCURRENT | MBIST 与功能事务并发 | MBIST ack 拍接管 SRAM 端口；`io_read_ready=~wen` 不含 ack | `io_read_3_ready`、`io_resp`、`bore_ack` | 功能消费者与 DFT 控制器同时使用 DUT 时需明确互斥或优先级 | 未证明/无独立合同：ack 拍功能写被抑制，功能读可能 ready=1 但未按功能 idx 访问 | owner 确认 DFT/功能互斥由上层保证，或定义并发优先级/ready 行为 | 上层/DFT；在确认前合法域按互斥组织，不把并发探针当正常功能反例 |
| OBS-RESET-DONE | 复位扫描完成边界 | `rst_cnt[8:0]` 内部计数，无导出 | 仅 `io_read_3_ready` 与扫描后 `io_resp` | 上层需知道何时可发起事务（合同由上层静默保证） | 未导出但可由独立模型/ready 间接核对；复位在途取消为 open（`DTA-RESET-INFLIGHT`） | owner 确认 256 拍扫描与复位取消语义，必要时导出 reset-done/busy | 上层/设计 owner；不能直接观察内部计数器，扫描拍数保持 inferred |
| OBS-DFT-CTRL | SRAM DFT 控制输入 | 8 bank × 7 bit = 56 | 顶层 `sigFromSrams_bore_0..7_*` | DFT 控制需要功能模式恒 0；`ram_hold` 可抑制写，`cgen` 为 TE | 范围外残余：非零值改变门控/写使能，不属于功能行为 | DFT owner 确认功能模式 tie-off 与覆盖审阅中的精确 selector 处置 | DFT 所有者；不得在功能用例驱动非零制造覆盖，也不得删 bin 取得绿色 |
| OBS-ECC-FORMULA | ECC 编码独立依据 | 36 tag → 7 ECC，固定线性 XOR | 码字 [42:36] 与 [35:0] 从 `io_resp` 读回 | 上层信任 SECDED 编码正确性 | 未证明：常量/位序来自生成 RTL，功能点自述参考编码器取自 RTL 常量；性质校验不能证明绝对正确编码 | owner 提供独立 SECDED 规格（码长、校验矩阵/多项式、总 parity 位序）并确认 | 设计 owner；当前只能验证线性、零码字、单 bit 敏感、同 tag 一致等性质，保持 inferred |

## 6. 主要风险与未明条件

1. 设计依据未签核：现有功能点文档明确“设计确认待完成”，且工作区未锁定 commit；功能点自述参考编码器取自生成 RTL。全部 requirements 为 inferred/open，不能作为独立正确性证明。需设计 owner 提供签核规格与基线后升级。
2. 读端口 0..2 的 ready 未导出，读响应无 valid；测试需基于独立接受模型只在接受读后比较。若消费者合同要求每端口 ready 或响应 valid 可观测，需上层或 RTL 补充观察点（OBS-READY-0..2、OBS-RSP-VALID）。
3. MBIST 地址路径存在实现差异：`SRAMTemplate_278.sv:143-146` 在 `mbistBd_ack` 时对读写都使用 `bore_addr_rd[7:0]`，`bore_addr` 未被使用且 `addr_rd[8]` 被截断；功能点未明确 DFT 写地址合同，需 owner 确认（OBS-MBIST-ADDR）。
4. MBIST 单副本写与副本一致性：MBIST 选中 array ID 只写对应 TagArray 的单个 bank，不广播到其余 3 份副本；功能点“DFT 写对功能读端口可见”未限定端口/副本；需 owner 确认（OBS-MBIST-VIS），否则 `DTA-READ-REP` 的跨端口一致性只在无选择性 MBIST 写的历史下成立。
5. MBIST 与功能并发：`io_read_ready` 不含 MBIST ack 条件，ack 拍功能写被抑制、功能读可能被静默替换；需 owner 明确互斥/优先级合同（OBS-MBIST-CONCURRENT）。
6. 复位取消边界与完成观察：在途读/写/MBIST 遇复位的终态仅从 RTL 推断；内部 rst_cnt 无导出，扫描完成只能间接观察（DTA-RESET-INFLIGHT、OBS-RESET-DONE）。
7. ECC 独立依据：当前编码器常量来自 RTL XOR 网络；可验证线性、单 bit 敏感、零码字等性质，但在 owner 提供独立编码规格（多项式/校验矩阵与位序）前保持 inferred（OBS-ECC-FORMULA）。
8. 响应稳定性：写（尤其 `way_en=0`）会更新 SRAM 读地址寄存器，使未接受读拍的 `io_resp` 改变；只在接受读后采样，不把未限定周期差异误报为功能失败。
9. 接口裁剪项：读 `way_en`、写 ready、写 `vaddr` 在 Scala 接口存在但生成顶层未导出，需分别记录裁剪/未证明判断，不用端口现状改小要求（OBS-READ-WAYEN、OBS-WRITE-READY-VADDR）。
10. DFT/门控范围：`sigFromSrams_bore_*` 与门控时钟不在功能验证范围，需在覆盖审阅中保留精确 selector 和依据，不能静默删除或算作通过（OBS-DFT-CTRL）。
11. 非法 array ID 与出域输入：`bore_array` 在 `0x20`..`0x27` 之外（且 `all=0`）时 `reqReg` 仍可能产生 ack 但无访问；bit3..5 在合法域恒 0。不得把这些探针当作正常功能反例，覆盖零点的处置须给出独立依据。
12. MBIST 读延迟资料冲突：`DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008` 写“请求后第二拍返回”，而生成 RTL 流水路径与历史 UT 报告 `DuplicatedTagArray/verification__duplicated-tag-array-20261024.md:37-38` 观察为 ack 拍 + SRAM 读沿 + `rdataReg` 沿共 3 拍。规格保留两侧证据为 inferred，不自动按实现改平；动态用例按实现时序采集并记录，待设计 owner 确认。

## 7. 覆盖目标与退出约定

- 功能覆盖：按行为组建立并实际采样的语义覆盖组（reset、read、write、conflict、mbist）目标为各自 100% 合法 bin 与关键交叉；bin 必须来自已比较的真实事务，未命中项区分缺要求/缺用例/缺观察/有依据不适用，不得删 bin 或降 goal 取得绿色。
- 原生覆盖：按 `guide_doc/ut_coverage.md` 默认阈值（line 90%、branch 90%、toggle 90%）检查当前签名全量；line 必须采集；每个零点在审阅中给出 gap/justified/optional 的独立依据，必验 gap 阻止对应阶段完成。DFT 常量、合法 array ID 的 bit3..5、非法 array 路径等可作为 optional/justified 的候选，但必须逐项给出依据和精确 selector。
- 硬件通过要求（功能验收）：所有 active 场景必须在当前真实 native 构建上执行，具有独立 expected、实际比较和完成义务；已确认 RTL FAIL 保留并归因，不得改写成 PASS；功能覆盖 100%、原生覆盖阈值和零点处置满足、无未确认的必验要求和阻塞残余，才可宣称 DUT 功能通过。本阶段只完成功能与端口理解，不宣称任何场景已验证。
- 报告交付与未完成范围：本任务按完整配置流程推进；若最终存在未证明、未运行或真实 FAIL 范围，允许交付如实标注 INCOMPLETE/FAIL 的报告并列出缺口与下一步，但不得把报告交付等同于硬件通过。若用户希望缩减范围或以“披露未完成范围”替代硬件通过标准，需先明确确认；当前未取得该豁免，按完整验收标准执行。
- 未明条件确认方式：上述风险 1..11 及 open/inferred 要求记录为待确认候选；设计 owner/用户确认后更新对应 requirement 的 source/basis/next_action，再重跑受影响阶段的 Check。确认前继续有依据的候选环境与测试实现，但不把 inferred 标为 confirmed，不把实现现状写成需求。

## 8. 结构化设计合同

```yaml
kind: design
dut: DuplicatedTagArray
behavior_groups:
  - id: G-RESET
    behavior: '单时钟与高有效异步复位；复位释放后按 set 递增扫描 256 拍写零码字并阻塞读；在途事务取消边界未确认'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001; DuplicatedTagArray/TagSRAMBank.sv:78-88; DuplicatedTagArray/SRAMTemplate_278.sv:97-106'
    responsibility: '本层 DuplicatedTagArray/TagSRAMBank 的复位与扫描；扫描前上层不发起功能事务由 DCache/上层约束；无复位完成输出'
    requirements: [DTA-CLK-RST, DTA-RESET, DTA-RESET-INFLIGHT]
  - id: G-READ-CONSISTENCY
    behavior: '4 份 TagArray 副本在公共功能写历史下对同一 set 返回一致的 4-way 码字，读不修改存储；响应无 valid'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-002'
    responsibility: '本层 DuplicatedTagArray 的 4 个读端口；消费者取响应后的用途不由本 DUT 证明；选择性 MBIST 写后的副本一致性待确认'
    requirements: [DTA-READ-REP]
  - id: G-ADDRESSING
    behavior: '256 个 set 独立寻址，边界 set 0/255 与中间 set 同构；MBIST 地址字段使用路径待确认'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-003'
    responsibility: '本层 DuplicatedTagArray/TagSRAMBank 的 set 地址空间；上层地址生成不在本层'
    requirements: [DTA-SET-ADDR]
  - id: G-WRITE
    behavior: 'way_en 掩码只更新选中 way，未选中保留；写后读可见且各 way 保留最近值'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-004; DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-006'
    responsibility: '本层共享写端口与 4 份副本；上层写仲裁与 way 选择不在本层'
    requirements: [DTA-WAY-MASK, DTA-WAR-VIS]
  - id: G-CONFLICT
    behavior: '单端口 SRAM 读写互斥，写（含零掩码）或扫描时读不接收，合法读一拍后返回；响应无 valid、端口 0..2 ready 缺失'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-005'
    responsibility: '本层 SRAM 单端口与可见 ready；上层 tag_write_intend 协调由父级承接；MBIST 并发语义待确认'
    requirements: [DTA-RW-MUTEX]
  - id: G-ECC
    behavior: '36-bit tag 经固定线性 XOR 网络生成 7-bit SECDED 校验并拼成 43-bit 码字；独立编码规格待 owner 提供'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-007'
    responsibility: '本层 DuplicatedTagArray 写数据路径；上层只提供 tag，ECC 计算由本层负责'
    requirements: [DTA-ECC]
  - id: G-MBIST
    behavior: '合法 array 0x20..0x27 的 MBIST/DFT 请求经流水 ack，按 2-bit 掩码读写原始 86-bit 行并绕过 ECC；all 广播读写使能；地址路径与单副本写语义待确认'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008'
    responsibility: '本层 MbistPipeDcacheTag 与 8 个 SRAM bank；DFT 控制器与时钟门控策略由上层/DFT 承接'
    requirements: [DTA-MBIST]
requirements:
  - id: DTA-CLK-RST
    statement: '单时钟 clock 上同步更新所有状态；reset 高有效异步置位清 rst_cnt/respReg/MbistPipe 寄存器，SRAM Memory/_RW0_raddr_d0/rdataReg 不复位；reset 无完成/就绪握手输出，复位与扫描期间 io_read_3_ready=0'
    precondition: 'clock 连续翻转；reset 为高电平有效输入并由上层按同步释放管理（极性/同步方式待确认）'
    observation: 'clock/reset 端口、io_read_3_ready 在复位及随后的取值，以及复位后 256 拍扫描的读响应；内部 rst_cnt 无导出端口（OBS-RESET-DONE）'
    timing: 'reset 断言异步生效；释放后的前 256 个 clock 上升沿逐 set 扫描；无导出复位完成指示'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001; DuplicatedTagArray/DuplicatedTagArray.sv:2-4,188-493; DuplicatedTagArray/TagSRAMBank.sv:78-88; DuplicatedTagArray/SRAMTemplate_278.sv:97-106; DuplicatedTagArray/MbistPipeDcacheTag.sv:188-215'
    basis: inferred
    next_action: '请设计 owner 确认复位极性/同步释放要求、扫描起止拍及是否需要导出 reset-done/scan-busy 观察点'
  - id: DTA-RESET
    statement: '复位释放后 256 个时钟沿按 set 0..255 递增将每个 set 的全部 4 个 way 写成 43-bit 零码字；扫描期间 io_read_3_ready=0 且功能读不被接收；扫描完成后所有 set 读出零码字，io_read_3_ready = ~io_write_valid'
    precondition: 'reset 已释放；扫描期间上层不发起功能事务（design__README.md:45）；扫描期间出现 io_write_valid 时不提交该功能写（实现推断，待确认是否属于合同要求）'
    observation: '扫描中 io_read_3_ready 及复位释放后第 256 沿边界；扫描后各 set 各 way 的 io_resp_0..3_*；OBS-RESET-DONE'
    timing: 'reset 释放后第 1..256 个 clock 上升沿分别写 set 0..255；第 256 沿后 rst_cnt[8]=1 扫描完成并恢复读接收（实现推断）'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001; DuplicatedTagArray/TagSRAMBank.sv:78-88,116-120,140; DuplicatedTagArray/DuplicatedTagArray.sv:188-493'
    basis: inferred
    next_action: '请设计 owner 确认扫描生效沿、256 拍计数、扫描期间写不提交是否属于要求，并提供签核规格'
  - id: DTA-RESET-INFLIGHT
    statement: '在途功能读/写或 MBIST 请求期间发生 reset 时，已接受但未完成的读响应、未提交写与 MBIST 流水的取消边界尚未独立确认；实现推断为异步清控制寄存器、SRAM 存储不恢复、释放后 256 拍重新扫描覆盖全部 set'
    precondition: '存在在途读、写或 MBIST 请求时施加 reset；需按复位生效沿前后组织观察'
    observation: '复位断言前后 io_resp_*、boreChildrenBd_bore_ack/outdata、随后扫描与读出的码字；内部未复位寄存器（rdataReg、SRAM Memory）无直接导出'
    timing: 'reset 异步生效，释放后从 set 0 重新扫描 256 沿（实现推断）；复位生效沿与终态待确认'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001; DuplicatedTagArray/TagSRAMBank.sv:78-88; DuplicatedTagArray/SRAMTemplate_278.sv:97-106; DuplicatedTagArray/MbistPipeDcacheTag.sv:188-215; DuplicatedTagArray/design__README.md:45'
    basis: open
    next_action: '请设计 owner 确认复位生效沿、在途读/写/MBIST 的取消与终态语义，并补充对应功能点或签核规格'
  - id: DTA-READ-REP
    statement: '4 个读端口读取同一 set 时，在未发生选择性 MBIST 写破坏副本一致性的前提下返回完全一致的 4 个 43-bit 码字，且读操作不改变任何副本；读响应无 valid，仅在已接受读的下一拍具有合同语义'
    precondition: '扫描完成；读请求合法且未被写/扫描阻塞；无 MBIST 请求并发；副本自上次功能写以来未被单副本 MBIST 写改写（OBS-MBIST-VIS）'
    observation: 'io_resp_0..3_0..3 的 43-bit 值，按端口和 way 逐项比较；io_resp 无 valid（OBS-RSP-VALID）'
    timing: '在独立判定为已接受读请求的下一个时钟沿后比较；未接受读的响应不具合同语义'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-002; DuplicatedTagArray/DuplicatedTagArray.sv:188-493'
    basis: inferred
    next_action: '请设计 owner 确认 4 副本读一致性的独立规格、MBIST 写单副本后的跨端口语义及响应 valid 约定'
  - id: DTA-SET-ADDR
    statement: '功能接口 256 个 set 独立存储行（idx[7:0]）；写某 set 只改变该 set，读某 set 只返回该 set，set 0 与 255 与中间 set 行为相同；MBIST 访问使用 9-bit addr/addr_rd，其中 RTL 仅取 addr_rd[7:0] 作 SRAM 地址（见 DTA-MBIST 与 OBS-MBIST-ADDR）'
    precondition: '扫描完成，写/读 idx 在 0..255；MBIST 用合法 array 且地址路径待 owner 确认'
    observation: '目标 set 及相邻/边界 set 的 4-way 码字，io_resp_0..3_*；MBIST 时 bore_outdata 与后续功能读'
    timing: '功能写后合法读的下一拍比较；MBIST 访问时序见 DTA-MBIST'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-003; DuplicatedTagArray/TagSRAMBank.sv:109-120; DuplicatedTagArray/SRAMTemplate_278.sv:143-146'
    basis: inferred
    next_action: '请设计 owner 确认 set 地址映射、边界行为及 MBIST addr/addr_rd 的 set 字段选择'
  - id: DTA-WAY-MASK
    statement: 'io_write_bits_way_en[3:0] 按位选择 way：bit0/1 对应 bank0 低/高 43 位（way0/1），bit2/3 对应 bank1 低/高 43 位（way2/3）；只有置位 way 更新 tag/ECC 码字，未置位 way 保留原值；way_en=0 的写仍占端口一拍（写拍内读不接收）但不改变任何 way'
    precondition: '扫描完成，写请求合法；way_en 覆盖单/双/三/全/零掩码'
    observation: '写后读取的 4 个 way 码字、写拍内 io_read_3_ready；未接受读拍的 io_resp 不作要求（OBS-RSP-VALID）'
    timing: '在 io_write_valid=1 且扫描完成的下一个时钟沿提交；随后合法读下一拍返回结果'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-004; DuplicatedTagArray/TagArray.sv:53-113; DuplicatedTagArray/TagSRAMBank.sv:116-120; DuplicatedTagArray/SRAMTemplate_278.sv:96,149-150; DuplicatedTagArray/array_256x86.sv:73-81'
    basis: inferred
    next_action: '请设计 owner 确认 way_en 位序、零掩码占端口语义与未选中 way 保持要求'
  - id: DTA-RW-MUTEX
    statement: '单端口 SRAM 在任意写有效（含 way_en=0）或复位扫描期间 io_read_3_ready=0 且读不接收；扫描完成且 io_write_valid=0 时 io_read_3_ready=1，读请求被接受并在下一拍返回目标 set 的 4-way 码字；同拍读写时读被拒绝；响应无 valid，冲突拍/未接受拍的 io_resp 不具合同语义；全部 8 个 bank 共享同一 ready 条件但端口 0..2 未导出 ready'
    precondition: '合法读写请求，idx 在 0..255；无 MBIST 并发（待 owner 确认，见 OBS-MBIST-CONCURRENT）；读接受条件由独立模型与 io_read_3_ready 判定'
    observation: 'io_read_3_ready 与仅在独立判定已接受读后下一拍采样的 4 端口响应；端口 0..2 ready 与响应 valid 为观察缺口（OBS-READY-0..2、OBS-RSP-VALID）'
    timing: '读接受沿后下一拍响应；写拍/冲突拍的响应不得当作读结果；写生效沿见 DTA-WAY-MASK'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-005; DuplicatedTagArray/TagSRAMBank.sv:79-80,112-140; DuplicatedTagArray/SRAMTemplate_278.sv:90-96; DuplicatedTagArray/TagArray.sv:5,56,87; DuplicatedTagArray/DuplicatedTagArray.sv:188-493'
    basis: inferred
    next_action: '请设计 owner 确认读写互斥、ready 语义（含端口 0..2 ready 缺失与响应 valid）以及 MBIST 并发时的 ready 行为'
  - id: DTA-WAR-VIS
    statement: '一次写提交后任意读端口都能读到新码字；连续写同一 set 的不同 way 后每个 way 保留最近一次写入值，未选中 way 不被污染；功能写广播到 4 份副本，MBIST 选择性写后副本可能不一致'
    precondition: '扫描完成；写提交后发起合法读；无并发 MBIST；跨端口副本一致性要求公共功能写历史（OBS-MBIST-VIS）'
    observation: '写后从 4 个读端口、4 个 way 读取的 43-bit 码字'
    timing: '写生效后的合法读下一拍比较；不比较未接受读拍'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-006; DuplicatedTagArray/TagSRAMBank.sv:79-120'
    basis: inferred
    next_action: '请设计 owner 确认写后读可见性、连续部分写顺序及 MBIST 选择性写后的副本可见性'
  - id: DTA-ECC
    statement: '写端 36-bit tag 原样位于 43-bit 码字 [35:0]，7-bit ECC 位于 [42:36] 由固定线性 XOR 网络生成：W0=parity(tag[34:0] & 0x556AAAD5B)、W1=parity(tag[35:0] & 0x99B33366D)、W2=parity(tag[32:1] & 0xF1E1E3C7)、W3=parity(tag[35:4] & 0xE03FC07F)、W4=parity(tag[25:11])、W5=parity(tag[35:26])，ecc[5:0]={W5,W4,W3,W2,W1,W0}，ecc[6]=parity({ecc[5:0],tag[35:0]})；同 tag 码字相同且与 set/way/端口无关；编码线性；tag=0 码字为 0；任意单 bit tag 差异产生非零校验差异'
    precondition: '合法写请求提供 36-bit tag；ECC 由 DUT 内部按固定常数计算；tag 可覆盖 0、单 bit、多 bit 与随机值'
    observation: '读回码字的 [35:0] tag 与 [42:36] ECC，对照独立线性公式和性质；同 tag 一致、编码线性、tag=0 全零、任意单 bit 差异非零'
    timing: '写生效后的合法读比较码字'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-007; DuplicatedTagArray/DuplicatedTagArray.sv:122-169,202-215,283-296,364-377,445-458'
    basis: inferred
    next_action: '请设计 owner 提供独立 ECC 编码规格（多项式/校验矩阵/码字位序）并确认上述 XOR 常量与总 parity 语义；获得独立依据前保持 inferred'
  - id: DTA-MBIST
    statement: 'bore_array 为 0x20..0x27 之一且 bore_req=1（或 bore_all=1）时，请求在下一拍由 boreChildrenBd_bore_ack 确认，并按流水把 2-bit 掩码、地址/数据送到对应 bank；DFT 写/读绕过 ECC 访问原始 86-bit SRAM 行（[42:0] 为低 way，[85:43] 为高 way）；all 广播读写使能到 8 个 bank，但 bore_outdata 仍只输出 arrayReg 选中 bank 的数据；RTL 对 DFT 读和写均使用 bore_addr_rd[7:0] 作 SRAM 地址且忽略 bore_addr[8:0] 与 bore_addr_rd[8]；未选中 bank 不被访问；DFT 写只更新所选 bank 所在 TagArray 副本，跨端口副本可见性待确认'
    precondition: '合法 array ID 0x20..0x27（all 广播时按合法域组织输入）；单请求期间 payload 在捕获沿稳定；功能模式下 DFT 时钟控制为 0；MBIST 与功能事务不并发（待 owner 确认，OBS-MBIST-CONCURRENT）；等待 ack 与数据稳定后再发下一请求'
    observation: 'boreChildrenBd_bore_ack、boreChildrenBd_bore_outdata[85:0]、随后对应功能读端口的码字；用可区分的 bore_addr 与 bore_addr_rd 识别地址路径（OBS-MBIST-ADDR）'
    timing: '请求采样沿后下一拍 ack 有效；DFT 写在 ack 拍后的 SRAM 时钟沿写入；DFT 读延迟存在依据冲突：DTA-FP-008 写“请求后第二拍”，生成 RTL 路径（ack 拍、SRAM 读沿、rdataReg 沿）与历史运行观察为 3 拍；保留两侧证据，待 owner 确认并在动态用例核对（实现推断）'
    source: 'DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008; DuplicatedTagArray/MbistPipeDcacheTag.sv:150-215,256-331; DuplicatedTagArray/SRAMTemplate_278.sv:81-157; DuplicatedTagArray/DuplicatedTagArray.sv:494-588'
    basis: inferred
    next_action: '请设计 owner 确认 MBIST 读写延迟、addr/addr_rd 使用路径（尤其 DFT 写地址与 bit8 忽略）、all 广播语义、单副本写后的跨端口可见性及与功能事务的并发限制'
checkpoints:
- id: C-CLK-RST
  requirement: DTA-CLK-RST
  stimulus: 驱动连续 clock 并施加高有效 reset（覆盖复位保持与释放）；DFT 控制输入保持 0；释放后到达扫描完成再发起合法读
  observation: 有效相位：复位断言期间与释放后每个时钟沿前采样 io_read_3_ready；扫描完成后仅在独立判定已接受读的下一拍采样 io_resp_0..3_*；同时核对顶层无 reset-done/ready 端口（OBS-RESET-DONE）
  comparison: 与独立复位模型比较：reset 高有效异步清控制状态、复位/扫描期间 ready=0、释放后第 256 沿完成扫描；完成义务：核对 ready 低区间边界与扫描前后无残留未采响应；复位生效沿/扫描拍数待 owner
    确认（DTA-CLK-RST inferred），当前不宣称签核语义
- id: C-RESET-SWEEP
  requirement: DTA-RESET
  stimulus: 施加并释放复位；扫描期间持续驱动合法读并插入一笔 io_write_valid 以记录是否提交；扫描完成后用合法读遍历全部 256 set × 4 way
  observation: 有效相位：扫描期间每沿前采样 io_read_3_ready（应为 0），仅对独立判定已接受读的下一拍采样 4 端口 4-way 43-bit 码字；记录扫描中写拍后的存储
  comparison: 与独立扫描模型比较：扫描期间读不接受且 ready=0、扫描完成后全部 256×4 码字为零、扫描中写不改变后续读值；完成义务：256 set 全覆盖结清且无未比较接受读，扫描拍数/写取消待 owner 确认（DTA-RESET
    inferred）
- id: C-RESET-INFLIGHT
  requirement: DTA-RESET-INFLIGHT
  stimulus: 合同确认后在有在途功能读、未提交写或 MBIST 请求时施加 reset，并在释放后重新扫描与发起新读
  observation: 有效相位：复位断言沿前后逐拍保存 io_resp_*、bore_ack/outdata，以及重扫完成后合法读下一拍响应；内部未复位寄存器无直接导出
  comparison: 待设计 owner 确认在途取消、生效沿与终态（DTA-RESET-INFLIGHT open）；完成前保留未决项，不计入已检查，不把重扫覆盖或清零现象当作取消合同证明
- id: C-READ-REP
  requirement: DTA-READ-REP
  stimulus: 扫描完成后写入可区分的 4-way 码字；4 个端口分别读、同拍同 set 读、同拍不同 set 读；不穿插 MBIST 写
  observation: 有效相位：仅在独立判定某端口读被接受的下一拍保存该端口 4×43-bit 响应；记录端口 0..2 ready 无导出（OBS-READY-0..2）与响应无 valid（OBS-RSP-VALID）
  comparison: 与独立 256×4 码字表逐端口逐 way 比较且确认 4 副本一致、读后存储不变；完成义务：每个发起且被接受的读均完成比较，未接受拍响应不作判据，不把未接受拍差异判为失败
- id: C-SET-ADDR
  requirement: DTA-SET-ADDR
  stimulus: 覆盖 set 0、1、中间值、相邻 set 与 255 的写读；每次只写目标 set，再读目标及相邻/跨 64-set 区间对照 set
  observation: 有效相位：目标写提交后，仅在独立判定已接受读的下一拍采样目标与对照 set 的 4-way 码字
  comparison: 与独立 set 表比较：只有目标 set 更新、边界 set 0/255 与中间 set 同构、非目标 set 不变；完成义务：目标/对照 set 的读写全部结清；MBIST 地址路径另在 C-MBIST-ACCESS
    处理
- id: C-WAY-MASK
  requirement: DTA-WAY-MASK
  stimulus: 覆盖单 way ×4、任意双 way、任意三 way、全 way 与零掩码写；每次写拍检查读 ready 并随后合法读回全部 4 way
  observation: 有效相位：写拍沿前采样 io_read_3_ready；写提交后仅在独立判定已接受读的下一拍采样 4-way 43-bit 码字
  comparison: 与独立模型比较置位 way 更新为 {ecc(tag),tag}、未置位 way 保持原值、way_en=0 不改变存储但仍占写端口使读 ready=0；完成义务：全部掩码类别及其 way 结果均完成比较
- id: C-RW-MUTEX
  requirement: DTA-RW-MUTEX
  stimulus: 构造只读、只写、同拍读写（同 set/不同 set）、连续背靠背合法读；不并发 MBIST
  observation: 有效相位：每个时钟沿前采样 io_read_3_ready，仅对独立判定已接受的读在其下一拍采样 io_resp_*；记录端口 0..2 ready 缺口（OBS-READY-0..2）
  comparison: 比较 ready 与独立互斥模型（写有效或扫描时 ready=0，否则 ready=1），已接受读返回目标 set 码字，冲突/写拍读不留有效结果；完成义务：所有接受读逐一结清、未接受拍响应不作判据且响应无 valid
    限制已记录
- id: C-WAR-VIS
  requirement: DTA-WAR-VIS
  stimulus: 写提交后从 4 个端口读取；对同一 set 连续写不同 way 后读全部 way；不穿插 MBIST
  observation: 有效相位：写生效后仅对独立判定已接受读的下一拍采样各端口各 way 的 43-bit 码字
  comparison: 与独立写入历史模型比较，确认写后可见最新值与未选中 way 保留；完成义务：每次写后的读比较结清，无选择性 MBIST 写时 4 副本一致，MBIST 单副本写可见性保持待确认（OBS-MBIST-VIS）
- id: C-ECC
  requirement: DTA-ECC
  stimulus: 写入零 tag、单 bit tag、多 bit 稀疏/稠密 tag 与随机 tag，覆盖不同 set/way/端口
  observation: 有效相位：写提交后仅在独立判定已接受读的下一拍采样 43-bit 码字的 [35:0] tag 与 [42:36] ECC
  comparison: 与独立线性 XOR 公式和性质比较：tag 原样、同 tag 一致、线性 ecc(a^b)=ecc(a)^ecc(b)、tag=0 码字为 0、单 bit 差异校验非零；完成义务：覆盖要求的 tag 形态并全部比较；独立
    SECDED 规格未提供前保持 inferred 未决项（OBS-ECC-FORMULA）
- id: C-MBIST-ACCESS
  requirement: DTA-MBIST
  stimulus: 对 8 个合法 array ID 0x20..0x27 逐一发起 MBIST 写和读，覆盖 2-bit 掩码、all 广播与单 bank 选择；以可区分的 addr 与 addr_rd 驱动识别地址路径；功能模式 DFT
    控制置 0，与功能事务互斥
  observation: 有效相位：请求捕获沿后逐拍采样 bore_ack、bore_outdata[85:0]，并在写后通过合法功能读下一拍或 MBIST 读观察原始 86-bit 行；记录 addr/addr_rd 选择现象（OBS-MBIST-ADDR）
  comparison: 与独立 MBIST 流水/原始行模型比较 ack 时序、选中 bank 数据、掩码写结果及非选中 bank 不变；完成义务：8 array × 读写操作与掩码类别完成比较；地址路径、all 输出选择与读延迟（DTA-FP-008 与实现/历史观察的 2 拍 vs 3 拍冲突）待
    owner 确认（DTA-MBIST inferred）
- id: C-MBIST-VIS
  requirement: DTA-MBIST
  stimulus: DFT 写原始行（覆盖高/低 43 位与多个 array ID）后，通过 4 个功能读端口读取对应 set 的 4 way
  observation: 有效相位：DFT 写完成后，仅在独立判定已接受功能读的下一拍采样 4 端口 4-way 43-bit 码字，并记录哪些端口可见
  comparison: 与原始行高/低 43 位独立拆分模型比较；完成义务：每个选中 array 的可见端口与不可见端口均记录；单副本写入后的跨端口可见性未确认（OBS-MBIST-VIS open），不得无条件期望 4 端口一致或把差异判为功能失败
- id: C-MBIST-CONFLICT
  requirement: DTA-MBIST
  stimulus: 在 MBIST ack 拍同时驱动功能读或写（仅作有界现象观察，并发合同确认前不当作正常功能反例）
  observation: 有效相位：ack 拍沿前采样 io_read_3_ready、沿后采样 io_resp_*、bore_ack/outdata，并在随后合法读观察存储变化
  comparison: 保持未决项：并发优先级与 ready 合同未定义（OBS-MBIST-CONCURRENT open），不把并发响应差异判为功能反例或已验收行为；完成后再由 owner 合同确定比较规则
```
