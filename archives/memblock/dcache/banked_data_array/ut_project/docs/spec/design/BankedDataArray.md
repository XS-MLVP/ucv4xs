
# BankedDataArray 设计规格

## 状态与来源

本文件是 derive 模式下的候选设计规格（需求分析阶段输入准备与范围约定），不是设计 owner 已签核的微架构规格。当前工作区没有登记为独立来源的已确认设计合同；启动时提供的 `BankedDataArray/design__README.md`、`design__functional-points-banked-data-array.md`、`verification__README.md`、`verification__banked-data-array-20261024.md` 自述来自固定基线 RTL、Chisel 源码和已有验证合同，且设计确认待完成，因此本文件不把 RTL、端口形状、已有测试标题或上述整理文档冒充独立 oracle。所有要求当前只使用 `inferred` 或 `open`，不伪造 `confirmed`。

| 项目 | 当前盘点结果 |
|---|---|
| DUT | `BankedDataArray`（`BankedDataArray/BankedDataArray.sv`，Chisel 源 `BankedDataArray/BankedDataArray.scala`） |
| 工程 | `ut_project`，登记 testbench 为 `bankeddataarray`，测试入口 `ut_project/tests` |
| 输入盘点 | `ut_project/results/input_inventory.json`（19 个 RTL/Scala 文件指纹；`document_mode=derive`） |
| RTL 闭包 | `BankedDataArray/filelist.f` 列出 17 个 SV 文件，另有 `BankedDataArray.scala` 与 `DCacheWrapper.scala`；实际编译输入按后续构建阶段登记 |
| 资料版本 | 文档中出现多个基线标识（`public-9b0eeb0a5`、`public-893e1580b`、`public-a0c2a26cb`、`public-e716c7658`），未提供与本次 19 个 RTL 指纹一一对应的 commit/baseline；版本归属保持 open |

本阶段（DUT 功能与端口理解）逐项对照了 `BankedDataArray/BankedDataArray.sv` 的 563 个端口声明（第 46 至 610 行）、关键读写/冲突/ECC/复位逻辑（第 1276 至 1449、1815 至 2700、3346 至 3400、4230 至 4405、5400 至 5615、9260 至 9270、9540 至 9700 行）、`BankedDataArray.scala`、`DCacheWrapper.scala` 的实例化与连线（第 1094、1332 至 1362 行）以及 `DataSRAMBank.sv`、`SRAMTemplate_246.sv`、`array_256x88.sv`、`DCacheEccDetect.sv`。本阶段发现的行为细节均来自 RTL/Scala 候选实现，不构成独立签核来源，因此全部要求仍保持 `inferred` 或 `open`，未写入任何 `confirmed`。

## 范围与责任边界

本 DUT 是 DCache 的数据阵列中层，负责按 3 个 load 读端口、1 个整线读端口、1 个写数据端口与 32 个 per-bank 复制写端口，对 32 bank x 4 way x 16-bit 数据行执行读写、bank 冲突判定和 data ECC 编解码。`DCacheWrapper.scala` 中在 `dwpuParam.enWPU == false` 时实例化 `BankedDataArray`，否则实例化 `SramedDataArray`；本任务只验证前者。

| 行为族 | 来源与本层责任 | 关联要求 | 上层承接或未证明范围 |
|---|---|---|---|
| G-STORAGE 写入与存储 | 功能点 BDA-FP-002/003/004 与生成 RTL；本层负责 32x4 个 16-bit 行独立存储、wmask 与 write_dup 门控、下一拍提交和写后读可见性 | BDA-WRITE-INDEP, BDA-WRITE-GATE, BDA-WRITE-TIMING | 上层 MainPipe 生成写请求和复制写地址；不同 set 被同拍阻塞的保守性需确认 |
| G-READ 读端口与返回窗口 | 功能点 BDA-FP-001 与生成 RTL；本层负责 3 个读端口 bankMask、返回窗口、way 选择、addr/addr_dup 分工和共享 bank 保持语义 | BDA-READ-WINDOW, BDA-READ-WAY, BDA-READ-ADDRDUP, BDA-READ-HOLD | 上层 LoadPipe 给出合法 lqIdx、way_en 与 bankMask；addr_dup 合法域与 set hash 独立依据待确认 |
| G-LINE 整线读 | 功能点 BDA-FP-005 与生成 RTL；本层负责 rmask/way 读取、can_go/can_resp/stall 下的响应与 ECC 寄存 | BDA-LINE-DATA, BDA-LINE-CTRL | 上层 MainPipe 驱动 can_go/stall/can_resp；非典型控制组合预期待确认；文档 way_en 与端口 way 冲突 |
| G-CONFLICT 冲突与慢路径 | 功能点 BDA-FP-006/007 与生成 RTL；本层负责读-读、读-线、写-读/写-线冲突、ready 与下一拍 slow 标志 | BDA-CONFLICT-RR, BDA-CONFLICT-LINE, BDA-CONFLICT-WR | 上层 LoadPipe 负责 replay；同 lqIdx 并列和写阻塞范围需 owner 确认 |
| G-ECC data ECC | 功能点 BDA-FP-008 与生成 RTL；本层负责写编码、读解码、数据往返、read_correctable/uncorrectable_delayed 与 readline_ecc 输出 | BDA-ECC-ROUNDTRIP, BDA-ECC-LOAD-FLAGS, BDA-ECC-LINE | 伪错误注入端口在生成顶层不存在，注入路径与错误标志验收归属 open；SRAM 宏内部模型不由本层功能合同证明 |
| G-INIT 复位与未初始化存储 | 生成 RTL 显示 SRAM shouldReset=false；未写过的行内容随机且 ECC 无对应关系 | BDA-INIT | 复位对在途请求与存储内容的合同未在独立资料中定义 |
| G-PSEUDO 伪错误注入 | 功能点 BDA-FP-008 文字要求 `io_pseudo_error_0_mask/valid`，但生成顶层无此端口 | BDA-PSEUDO | 需求与 RTL 冲突，需用户或设计 owner 确认替换观察路径或标记未证明 |
| G-MBIST-DFT 存储宏侧带 | 生成顶层导出 `boreChildrenBd_*` 与 `sigFromSrams_*`；历史报告描述 32 槽位 88-bit 原始行 MBIST 读写/all 广播（候选，未签核）；功能点未定义其功能合同 | BDA-MBIST-DFT | 是否纳入本轮功能必验范围未确认；后续可驱动默认非激活值但不得据此宣称 DFT 已验证 |
| G-DELIVERY 交付与退出 | 任务要求区分硬件通过与允许披露未完成范围的报告交付 | BDA-DELIVERY | 交付门禁类型尚未由用户确认 |

以下行为不由本 DUT 负责或被本层观察边界限制：上层 DCache/LoadPipe/MainPipe 的请求生成、重放、替换算法、标签阵列与 SRAM 宏内部实现；SRAM 阵列全扫不由公开端口功能合同证明；本 DUT 只使用实际导出端口和已确认合法输入域。

### 未分类来源与留项

以下来源没有归入独立行为族，逐项说明原因和承接，不以“其他”兜底掩盖遗漏：

| 来源 | 未归入行为族的原因 | 留项处置与承接 |
|---|---|---|
| `BankedDataArray/filelist.f` | 仅编译文件清单，不含行为要求 | 构建阶段登记编译输入；不作为行为来源 |
| `BankedDataArray/ClockGate.sv`、`BankedDataArray/MbistClockGateCell.sv` | 时钟门控实现细节，公开端口无独立时钟输出或门控合同 | 留作实现细节，不计入功能通过；取得独立合同后再评估 |
| `BankedDataArray/MbistPipeDCacheData.sv` | MBIST 通道候选实现，已并入 G-MBIST-DFT 候选来源，但无独立功能合同 | 由 BDA-MBIST-DFT 的 open 项承接；确认前不构造注入 |
| `BankedDataArray/DataSRAMBank*.sv`、`BankedDataArray/SRAMTemplate_*.sv`、`BankedDataArray/array_256x88.sv`、`BankedDataArray/sram_array_1p256x88m1s1h0l1b_dcsh_dat.sv` | SRAM 宏内部实现与随机初值，不由本层公开端口功能合同证明 | 仅采用 shouldReset=false/随机初值影响（G-INIT）与 MBIST 侧带（G-MBIST-DFT）；宏内部逻辑留项 |
| `BankedDataArray/DCacheWrapper.scala` | 仅用于实例化与连线核对，不独立产生本 DUT 行为族 | 接口差异记入主要风险 1/2，不单独建族 |
| `BankedDataArray/design__README.md` | DCache 级总览；对 BankedDataArray 仅指向功能点文档，跨 DUT 约束（仅公开端口、tag/meta 复位清扫、MQ 缺陷）不属本层行为 | 跨 DUT 约束由相应 DUT 或验证规格承接；本 DUT 无新增行为 |
| `BankedDataArray/verification__README.md` | 验证层总览、事务入口与历史运行证据，不是设计行为合同 | 验证规格与后续阶段承接；历史运行不作本轮信用 |
| `BankedDataArray/verification__banked-data-array-20261024.md` | 历史 UT 报告，非独立 oracle；其中 MBIST bypass 候选语义已并入 G-MBIST-DFT，未写行随机/ECC 语义已并入 G-INIT/G-ECC | 其余数字与用例名不作为需求全集或本轮证据 |
| `task-contract-and-user-request` | 任务约定，只形成交付门禁 BDA-DELIVERY，不形成硬件行为族 | 归入 G-DELIVERY，待用户确认 |

## 参数、接口与观察边界

以下参数来自生成 RTL 端口宽度/子模块实例和 `DCacheWrapper.scala` 的候选核对，因缺少独立签核规格均为 inferred：`DCacheBanks=32`、`DCacheWays=4`、`DCacheSets=256`、`DCacheSetDiv=1`、`DCacheSRAMRowBits=16`、`VLEN=128`（每 vword 8 bank）、`LoadPipelineWidth=3`、data ECC 使能（编码行宽 22 bit，16 bit 数据 + 6 bit 校验）、地址宽度 48 bit、`lqIdx` 为 1 bit flag + 7 bit value、行宽 16 bit x 32 bank = 64B line。生成顶层共 563 个端口，端口清单以 `BankedDataArray/BankedDataArray.sv` 第 46 至 610 行为准。

| 接口 | 实际导出端口 | 观察与约束 |
|---|---|---|
| load 读端口 x3 | `io_read_{0..2}_ready` 输出；`valid`、`bits_way_en[3:0]`、`bits_addr[47:0]`、`bits_addr_dup[47:0]`、`bits_bankMask[31:0]`、`bits_lqIdx_flag`、`bits_lqIdx_value[6:0]` 输入 | 以 ready 与 valid 同拍判断接受；返回 `io_read_resp_{port}_{0..7}_raw_data[15:0]`；`io_read_correctable_delayed_{0..2}`、`io_read_uncorrectable_delayed_{0..2}`、`io_bank_conflict_slow_{0..2}`、`io_rr_bank_conflict_slow_{0..2}` 为输出；生成顶层没有 `io_is128Req` |
| 整线读端口 | `io_readline_ready` 输出；`valid`、`bits_addr[47:0]`、`bits_rmask[31:0]`、`bits_way[1:0]`、`can_go`、`stall`、`can_resp` 输入 | 返回 `io_readline_resp_{0..31}_raw_data[15:0]` 与 `io_readline_ecc_{0..31}_{errorMask[15:0],correctable,uncorrectable}`；生成顶层没有 `bits_way_en` 或 `io_readline_intend`，与功能点/Chisel 描述不一致 |
| 主写端口 | `io_write_valid`、`bits_wmask[31:0]`、`bits_data_{0..31}[15:0]` 输入 | 生成顶层没有 `io_write_ready`；源中 ready 恒为 true，因此写请求按 valid 接受，不能观察写反压 |
| 复制写端口 x32 | `io_write_dup_{0..31}_valid`、`bits_way_en[3:0]`、`bits_addr[47:0]` 输入 | 生成顶层没有 `write_dup_*_ready`；bank i 的写入地址和 way 来自该 bank 对应的 write_dup 端口，写数据来自主写端口 data_i |
| 存储宏/DFT 侧带 | `boreChildrenBd_*`、`sigFromSrams_*` | 生成顶层导出的 SRAM 宏控制/MBIST 侧带；功能激励默认保持非激活，是否纳入必验范围 open |

### 时钟、复位与端口方向/位宽核对

- 时钟与复位：生成顶层仅有 `clock`、`reset` 两个 1-bit 输入，无导出时钟或复位输出；RTL 中 `wen_reg_REG[31:0]` 使用 `always @(posedge clock or posedge reset)` 异步高有效复位到 0，其余寄存器（`write_bank_mask_reg`、`write_data_reg_*`、`write_ecc_reg_*`、`write_valid_reg`、`write_valid_dup_reg_*`、`write_wayen_dup_reg_*`、`write_set_addr_dup_reg_*`、读响应/延迟标志寄存器、`readline_resp_*`/`readline_ecc_*` 输出寄存器、冲突 slow 寄存器、`r_bank_addr_*`/`r_way_addr*` 等）没有复位，仅依赖仿真 `RANDOMIZE_REG_INIT` 初值；SRAM 阵列（`DataSRAMBank`/`SRAMTemplate_246`/`array_256x88`）无复位，`SRAMTemplate_246` 仅复位 `respReg`（MBIST 读响应标志）。因此复位后只有写使能流水线确定清零，其他寄存器与 SRAM 内容在首次合法读写前不确定。
- 端口方向与位宽：`io_read_{0..2}` 每个端口有输出 `ready` 1-bit 和输入 `valid` 1-bit、`bits_way_en` 4-bit、`bits_addr` 48-bit、`bits_addr_dup` 48-bit、`bits_bankMask` 32-bit、`bits_lqIdx_flag` 1-bit、`bits_lqIdx_value` 7-bit；`io_readline` 有输出 `ready` 1-bit 和输入 `valid` 1-bit、`bits_addr` 48-bit、`bits_rmask` 32-bit、`bits_way` 2-bit、`can_go`/`stall`/`can_resp` 各 1-bit；`io_write` 只有输入 `valid` 1-bit、`bits_wmask` 32-bit、`bits_data_{0..31}` 各 16-bit，没有 `ready`；`io_write_dup_{0..31}` 每个 bank 只有输入 `valid` 1-bit、`bits_way_en` 4-bit、`bits_addr` 48-bit，没有 `ready` 或数据端口；`io_read_resp_{0..2}_{0..7}_raw_data` 各 16-bit 输出；`io_read_correctable_delayed_{0..2}`、`io_read_uncorrectable_delayed_{0..2}`、`io_bank_conflict_slow_{0..2}`、`io_rr_bank_conflict_slow_{0..2}` 各 1-bit 输出；`io_readline_resp_{0..31}_raw_data` 各 16-bit 输出；`io_readline_ecc_{0..31}_errorMask` 16-bit、`correctable`/`uncorrectable` 各 1-bit 输出；`boreChildrenBd_*` 11 个端口与 `sigFromSrams_bore[_1..31]_*` 32 组 x 7 个端口均为输入（仅 `boreChildrenBd_bore_ack`、`boreChildrenBd_bore_outdata` 为输出）。按类别计数：时钟/复位 2、读请求 24、读线请求 8、写控制 2、写数据 32、复制写 96、读线响应 32、读线 ECC 96、读响应 24、读延迟 ECC 标志 6、冲突 slow 6、MBIST 11、SRAM 侧带 224，共 563 个端口，与 `BankedDataArray.sv` 第 46 至 610 行一致。
- 端口语义核对：`bits_way_en` 为 4-bit one-hot 编码，`io_readline_bits_way` 为 2-bit way 索引；生成 RTL 中 `io_read_resp` 用 `r_way_addr <= {|way_en[3:2], way_en[3]|way_en[1]}` 把 one-hot 编码成 2-bit 索引，而 Scala 源码第 751 行的单 hot 断言在生成 RTL 中没有保留（全文搜索无 assert/$error），因此单 hot 合法性只能按源码意图视为输入前提，不能在生成 RTL 中被强制检查。`write_dup` 每个 bank 只提供 `way_en` 和 `addr`，写数据来自主写端口对应 bank 的 `bits_data_i`；`io_write_bits_data_i` 与 `io_write_dup_i` 在同一拍 `io_write_valid=1` 时被采样，下一拍由 `write_bank_mask_reg[i] & write_valid_dup_reg_i & wen_reg_REG_i` 形成实际写使能，并在下一上升沿写入 SRAM。

### 上下游责任与实际连接

`DCacheWrapper.scala` 第 1094 行按 `dwpuParam.enWPU` 选择 `SramedDataArray` 或本 DUT `BankedDataArray`，本任务只覆盖后者。第 1332 至 1362 行的实际连线为：主写请求来自 `mainPipe.io.data_write`，每个 bank 的复制写控制来自 `mainPipe.io.data_write_dup(bank)`；整线读请求来自 `mainPipe.io.data_readline`，`can_go`/`stall`/`can_resp` 由 `mainPipe.io.data_readline_*` 驱动，`readline_resp`/`readline_ecc` 返回 `mainPipe.io.data_resp`/`data_ecc`；3 个 load 读端口来自 `ldu(i).io.banked_data_read`，`read_resp` 返回 `ldu(i).io.banked_data_resp`，`read_correctable_delayed`/`read_uncorrectable_delayed`/`bank_conflict_slow`/`rr_bank_conflict_slow` 返回对应 `ldu(i)`。该 Scala 连接还引用了 `bankedDataArray.io.readline_intend`（第 1348 行）和 `bankedDataArray.io.is128Req(i)`（第 1354 行），而生成顶层端口清单中没有这两个端口，也没有 `disable_ld_fast_wakeup`；这再次说明当前 Scala、DCacheWrapper 与生成 RTL 之间存在版本/接口差异，不能把任一侧当作完整合同。

地址与窗口候选语义（来自功能点文档与生成 RTL，basis=inferred/open）：bank 索引以 `addr[5:1]` 为 32 个 2B 行号基础，`addr[0]` 是 2B 行内字节选择且不参与 bank/set 计算；读返回窗口的 bankBase 在 RTL 中由 `{addr[5:4], 3'b000}` 得到，即 `bank(addr) & ~7`，响应端口 `io_read_resp_{port}_{0..7}_raw_data` 对应 bankBase+j（j=0..7）；`bankMask[31:0]` 按绝对 bank 号索引。生成 RTL 中 bank 0..15 的读 set 地址取 `set_addrs_dup`（来自 `addr_dup`），bank 16..31 取 `set_addrs`（来自 `addr`）；bank 0..15 的 `io_read_0/1/2_bits_bankMask` 分别驱动对应 bank 的读使能与读地址选择，读地址优先级为 port 0 > port 1 > port 2，冲突败者端口被 `~rr_bank_conflict_oldest` 排除。set 候选公式为 `{addr[47:12] 的各 2 bit 切片两两 XOR, addr[11:6]}`（即 `addr[13:12]^addr[15:14]^...^addr[47:46]` 作为高 2 bit，与 `addr[11:6]` 组成 8-bit set），功能点文档只写为 hash(addr[47:12]) 与 addr[11:6] 拼接取 8 bit。独立地址映射依据与 hash 函数定义未提供（`hashBitPairs` 实现不在工作区），因此精确 set 映射和 `addr_dup` 与 `addr` 可合法不同的范围均保持 open。读响应输出是共享 bank 输出经每端口 `r_bank_addr`/`r_way_addr` 的组合选择；某端口未置位 bankMask 的 bank 不触发该端口读使能，其响应值是该共享 bank 上一次/同拍其他端口或 readline 读取后的保持值，不是每端口独立锁存器。因此“未置位 bank 保持上一次读出值”只在共享 bank 语义下成立，跨端口窗口重叠时需在后续场景中区分责任。

## 主要风险与资料冲突

1. 接口冲突：功能点 BDA-FP-008 要求 `io_pseudo_error_0_mask/valid` 伪错误注入，但生成顶层和 Scala 中均无该端口；文档提到的 `read_error_delayed_<port>_<j>` 与 `readline_error_delayed` 也不存在，实际端口为 `read_correctable_delayed`、`read_uncorrectable_delayed` 与 `io_readline_ecc_*`。
2. 接口冲突：功能点 BDA-FP-005 和 Scala 提到 readline 的 `way_en`、`io_readline_intend` 以及 `io_is128Req`、`io_disable_ld_fast_wakeup`，生成顶层端口列表中没有这些端口；readline 只有 2-bit `io_readline_bits_way`。
3. 版本风险：资料列出的基线与本次 RTL 文件没有可追溯的单一 commit 对应；历史报告引用的 `results/bda-initial-21`、`manifest/known-issues.json` 等不在当前工作区，不能作为本轮运行信用。
4. 未初始化 SRAM 风险：生成 RTL 中 SRAM `shouldReset=false`，未写过的行数据随机且与 ECC 无对应关系；读未初始化行得到随机数据或 ECC 错误不是缺陷，但测试必须先经编码写路径 prime，且不能把未初始化值当期望 0。
5. 地址函数与 addr_dup 风险：精确 set hash 仅能从当前 RTL 推出，hash 实现函数不在工作区；`addr_dup` 在生产来源中的合法约束未提供，若测试任意改变 `addr_dup` 可能制造非法探针。
6. 冲突边界风险：功能点写“lqIdx 不同”构成读-读冲突，但 RTL 冲突判定不要求 lqIdx 不同，且按数值最小选择胜者；相同 lqIdx 的并列行为与端口顺序有关，需 owner 确认。写-读/写-线阻塞只检查上一拍 wmask 与 bankMask/rmask 交集并按 bankMask 阻塞，不比较 set/way；该保守阻塞需确认是合同行为。
7. 整线读时序风险：`can_go`/`can_resp`/`stall` 组合下响应寄存器与 `readline_ecc` 的更新/保持依赖精确拍摄相位；非典型组合（例如 can_go=0 且 stall=0、can_resp=1 且 can_go=0）在资料中没有独立定义。
8. 观察边界风险：写端口和复制写端口没有导出 ready，只能按 valid 接受建模；不能据此声称已验证写反压协议。
9. lqIdx 比较：RTL 端口提供 `lqIdx_flag` 与 `lqIdx_value[6:0]`，但读-读冲突胜者选择表达式为 `flag1 ^ flag2 ^ (value1 > value2)`（`BankedDataArray.sv` 第 1363-1398 行）并用于 3 端口锦标赛；功能点文档写“lqIdx 最老（数值最小）获胜”，两者不等价，且 `LqPtr` 定义不在工作区，精确顺序合同 open；相同 lqIdx 并列时 RTL 的 `>` 为 0，推断低端口号获胜，但仍需 owner 确认。
10. 复位范围：RTL 仅 `wen_reg_REG[31:0]` 有异步复位，其余寄存器和 SRAM 无复位；`shouldReset=false` 只说明 SRAM 不随复位清零，不能推出其他控制/输出寄存器复位。后续环境初始化必须考虑复位后输出寄存器随机初值。
11. 验证层裁剪：Scala 中 `assert(!(RegNext(read.fire && PopCount(way_en)>1)))`（第 751 行）和 `assert(RegNext(!io.w.en || PopCount(io.w.way_en)<=1))`（第 174 行）在生成 RTL 中不存在；way_en 单 hot 和 write_dup way_en 单 hot 不是生成 RTL 强制义务，只是源码候选前提。
12. ECC 标志时序与语义：`read_correctable_delayed`/`read_uncorrectable_delayed` 在 RTL 中由 `readAccepted & selectedLoadDataError` 再打一拍，读被接受后第 2 拍出现、随后一拍自动回 0（脉冲），并在 `bank_conflict_slow` 有效时抑制；`raw_data` 输出是未纠正的原始数据，`DCacheEccDetect` 的 `errorMask` 只在 correctable 时非零。功能点文档的“读结束后保持 0”与“两拍后反映”需要按此候选时序复核；错误注入仍无合法端口。
13. 整线读控制细节：`io_readline_resp_*` 与 `io_readline_ecc_*` 输出寄存器只在 `can_resp=1` 时更新，更新值为 `can_go=1` 时的当前 bank 结果或 `can_go=0` 时的保持寄存器值，而保持寄存器只在 `stall & can_go` 时更新；`readline_r_way_addr` 只在 `~wrl_bank_conflict & valid`（fire）时捕获。非典型 can_go/can_resp/stall 组合以及 `can_resp=1` 无对应已接受 readline 时的输出含义没有独立合同。
14. 跨端口共享 bank 输出：读响应是共享 bank 输出经每端口地址/way 选择，不是每端口独立响应寄存器；某端口未选 bank 的响应可能被同拍其他端口/readline 的读更新，需在后续模型中明确“保持”的观察范围。
15. 写提交时序：`io_write_valid` 采样后 `wen_reg_REG` 置 1，下一拍 `io_w_en` 才有效，SRAM 在下一上升沿写入；`write_dup_i_valid` 不要求与 `io_write_valid` 同拍才能被捕获地址/way，但只有 `write_bank_mask_reg[i] & write_valid_dup_reg_i & wen_reg_REG_i` 同时为 1 才实际写入；`write_dup_i_valid` 在无 `io_write_valid` 的拍拉高会更新 way_en/addr 寄存器但不产生写，后续场景应把 `write_dup_valid` 与主写 valid 对齐作为合法前提，待 owner 确认。

## 观察精度与未证明义务

按 `observation-precision` 方法对内部语义、源码读写者和实际导出端口做三向核对；以下条目保持未证明或候选，不把端口形状当作需求。

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-WAY-EN | load 读端口 way_en 单 hot 合法性 | 4-bit one-hot | `io_read_{0..2}_bits_way_en[3:0]`；响应不导出 way 索引 | LoadPipe 选择 way 并提供合法单 hot | 留下：源码断言在生成 RTL 中缺失，单 hot 只是候选前提 | 取得 LoadPipe/设计 owner 对单 hot 的接口合同，或在后续用非法激励对照证明行为边界 | LoadPipe / 设计 owner | 多 hot 时 RTL 的 way 编码是 OR 语义，不能作为正常功能反例 |
| OBS-ADDR-DUP | addr_dup 与 addr 的合法关系及 bank 0..15/16..31 set 分工 | 48-bit 地址；内部 set 8-bit | `io_read_*_bits_addr`、`addr_dup`；响应 raw_data | LoadPipe 驱动合法 addr/addr_dup | 留下：RTL 可确认分工，但独立合法域未提供 | 设计 owner 提供地址函数和 addr_dup 生产者合同 | LoadPipe / 设计 owner | 任意改变 addr_dup 可能制造非法探针 |
| OBS-SET-HASH | set 映射函数 | addr[47:12] 两两 XOR 2-bit + addr[11:6] | 无独立 set 输出；只能通过读写地址与数据观察 | 参考模型需要独立 set 计算 | 留下：hash 定义不在工作区，仅有 RTL 推断 | 提供 `hashBitPairs`/DCacheWrapper 地址函数独立规格 | 设计 owner | 参考模型高地址 set 映射不能标 confirmed |
| OBS-WRITE-READY | 写/复制写反压 | 源中 ready 恒 true | 顶层无 `io_write_ready`/`write_dup_*_ready` | MainPipe 写路径按 valid 接受 | 留下（接口裁剪）：无法观察写反压 | 提供接口合同或确认写路径无背压设计 | MainPipe / 设计 owner | 不能声称已验证写反压协议 |
| OBS-LQIDX | 读-读冲突胜者顺序 | lqIdx_flag 1-bit + value 7-bit | 只有 slow 标志，无胜者索引输出 | LoadPipe 依据 slow replay，胜者响应数据 | 留下：RTL 表达式含 flag XOR/value 比较，与“数值最小”文档不等价 | 取得 `LqPtr` 定义与 owner 对并列/比较顺序的确认 | LoadPipe / 设计 owner | 冲突场景的 expected 需等合同确认 |
| OBS-READLINE-WAY | 整线读 way 字段 | 文档称 way_en 单 hot；端口为 2-bit way | `io_readline_bits_way[1:0]` | MainPipe 驱动 way | 冲突：文档/源码与生成端口不一致 | 设计 owner 确认以 2-bit way 为准并更新文档 | MainPipe / 设计 owner | 不能按文档构造 way_en 激励 |
| OBS-READLINE-CTRL | can_go/can_resp/stall 更新/保持 | 3 个 1-bit 控制 | `io_readline_can_go`、`stall`、`can_resp` 与响应/ECC 输出 | MainPipe 控制并消费响应 | 留下：仅从 RTL 推断更新条件，非法组合未定义 | 设计 owner 提供控制序列合同 | MainPipe / 设计 owner | 非典型组合不得计为已确认通过 |
| OBS-READLINE-ECC | 整线 ECC 输出 | 每 bank errorMask 16-bit、correctable/uncorrectable 1-bit | `io_readline_ecc_{0..31}_*` | MainPipe 消费错误状态 | 留下：捕获相位随 can_resp/can_go，错误注入路径缺失 | 确认捕获/保持合同及错误注入/观察路径 | MainPipe / 设计 owner | 只能验证 clean 行，错误行覆盖待合同 |
| OBS-LOAD-ECC | load 端口延迟 ECC 标志 | 每端口 1-bit 聚合 | `io_read_correctable_delayed_{0..2}`、`io_read_uncorrectable_delayed_{0..2}` | LoadPipe 消费聚合错误 | 留下：内部按 bankMask&wayMask 聚合，单 bit 无法定位 bank/bit；时序为两拍脉冲且受 slow 抑制 | 确认消费者是否需要逐 bank 细节及脉冲/保持合同 | LoadPipe / 设计 owner | 不能把延迟标志当逐 bank 错误定位 |
| OBS-RAW-DATA | raw_data 是否纠错 | 存储码字 22-bit（16 data + 6 ecc） | `raw_data[15:0]` 直接取码字低 16-bit | LoadPipe 消费原始数据 | 推断：输出为未纠正原始数据，`correctable` 仅作标志 | 独立 SECDED 合同确认是否需要纠错输出 | 本层/上层合同 | 不能假设 raw_data 已纠正 |
| OBS-PSEUDO | 伪错误注入端口 | 文档要求 `io_pseudo_error_0_mask/valid` | 生成顶层无该端口 | 功能点 BDA-FP-008 原要求 | 未验证：无合法端口 | 用户/设计 owner 确认替换路径或标未证明 | 用户 / 设计 owner | 该子项不能计为已执行 |
| OBS-MBIST | MBIST/DFT 侧带 | `boreChildrenBd_*` 11 端口、`sigFromSrams_*` 224 端口 | 顶层已导出；功能合同缺失 | 是否纳入本轮未定 | 未证明：默认非激活约束 | 设计 owner 明确范围和合法驱动 | 用户 / 设计 owner | 不能宣称 MBIST/DFT 已验证 |
| OBS-RESET | 复位覆盖范围 | 仅 `wen_reg_REG[31:0]` 异步复位；其他寄存器/SRAM 无复位 | `clock`/`reset` 与各输出端口 | 环境需要初始化约定 | 留下：独立复位合同缺失 | 设计 owner 提供复位合同（含在途请求与寄存器初值） | 设计 owner | 复位后输出随机初值不能作为功能期望 |

## 覆盖目标与退出约定

- 功能覆盖：按功能点文档的 5 个语义组 `banked_data_array.read/write/line/conflict/ecc`（或后续按本工程 coverage 定义）统计实际采样与比较；工作流默认目标为 100%，任务未另行降低。历史报告中的五组 100% 只属于旧基线运行，不是本轮目标达成证据。
- 原生覆盖：任务启用 `ut_line_coverage=true`，`ut_native_coverage_thresholds=default`（工作流默认 line/branch/toggle 各 90%，且行计数必须采集）；所有零点按 guide_doc/ut_coverage.md 逐项处置（justified/optional/gap），不能靠删除 bin、缩小交叉或放宽目标取得绿色结果。
- 退出约定：候选默认是“在当前签名全量运行上全部 active 场景 PASS、无未处置必验缺口、功能覆盖达标、原生覆盖按逐点依据验收，才可声明本轮功能通过”；FAIL 保留归因，未证明范围在报告中披露。是否允许仅交付披露未完成范围的报告而不要求硬件通过，本文件不自行决定，登记为 open `BDA-DELIVERY`，请用户确认。

## 未决项与需用户确认

| 未决项 | 缺少什么 | 影响 | 下一动作 |
|---|---|---|---|
| BDA-DELIVERY | 未明确最终验收是硬件通过还是允许披露未完成范围的报告交付 | 决定退出判定与报告口径 | 请用户确认交付门禁类型 |
| BDA-PSEUDO | 生成顶层无 `io_pseudo_error_0_mask/valid` 端口 | 功能点 BDA-FP-008 的伪错误注入无法按原文执行 | 请用户/设计 owner 确认是沿用旧文档、改用已确认注入路径，还是标记该子项未证明 |
| BDA-MBIST-DFT | `boreChildrenBd_*`/`sigFromSrams_*` 的功能合同缺失 | 决定 MBIST/DFT 侧带是否必验，及能否借其注入 ECC 错误 | 请用户/设计 owner 明确范围与合法驱动 |
| 版本归属 | 缺少 19 个 RTL 指纹对应的基线/commit 与文档版本 | 影响资料与 RTL 一致性归因 | 请用户/操作者提供基线标识与对应资料 |
| set hash 与 addr_dup | 缺少独立地址映射定义和 `addr_dup` 生产者合同 | 影响参考模型 set 函数与合法激励范围 | 请用户/设计 owner 提供地址函数和合法域；在确认前保持精确映射 open 并以可确认的低地址范围推进候选实验 |
| 冲突并列与写阻塞 | 缺少同 lqIdx 并列规则、LqPtr 比较顺序及写阻塞是否仅按 bankMask/rmask 保守阻塞的确认；RTL 使用 lqIdx_flag XOR/value 比较 | 影响冲突断言和异常场景分类 | 请用户/设计 owner 提供 LqPtr 定义并确认并列/写阻塞规则；未确认前不作为已确认 oracle，只记录候选对照 |
| 整线读控制组合 | 缺少 can_go/can_resp/stall 的完整合法序列合同，以及无对应 readline 时 can_resp 的含义 | 影响 readline 响应/ECC 完成义务 | 请设计 owner 确认合法序列与保持规则 |
| 复位语义 | 独立资料未定义复位取消/清空范围；RTL 仅 wen_reg_REG 异步复位，其他寄存器和 SRAM 无复位 | 影响复位后数据、输出寄存器初值与在途请求断言 | 请设计 owner 确认复位合同；未确认前不把复位行为标为已验证 |
| 验证层裁剪 | Scala 的 way_en 单 hot 断言未保留在生成 RTL；way_en 合法域缺少独立生产者合同 | 影响非法探针分类与 way_en 驱动前提 | 请 LoadPipe/设计 owner 确认单 hot 合同，或明确以端口压力单独记录 |
| 跨端口共享 bank 输出 | 未置位 bankMask 的响应是共享 bank 保持值，可能被同拍其他端口/readline 更新 | 影响“保持值”断言与多端口并行场景 | 请设计 owner 确认观察语义；后续场景区分本端口保持与共享 bank 更新 |

## 来源复核记录（功能规格复核）

本阶段核对原始候选资料、行为分组、19 条要求与 19 个检查点是否表达同一件事；未发现可逐物理行审阅的已登记输入文档（input_inventory 的 documents 为空、document_mode=derive），因此不补造逐行映射，仅记录来源条款到要求/检查点的语义对应与未确认项：

| 原始条款 | 对应要求 | 对应检查点 | 复核结论 |
|---|---|---|---|
| BDA-FP-001 读端口 bank 选择与返回窗口 | BDA-READ-WINDOW、BDA-READ-WAY、BDA-READ-ADDRDUP、BDA-READ-HOLD | C-READ-WINDOW、C-READ-WAY、C-READ-ADDRDUP、C-READ-HOLD | 原文 bankMask/窗口/way/未选 bank 保持/3 端口独立均已覆盖；高地址 hash 与 addr_dup 合法域保持 open |
| BDA-FP-002 32 bank x 4 way 独立存储 | BDA-WRITE-INDEP | C-WRITE-INDEP | 原文独立存储与逐位往返一致已覆盖 |
| BDA-FP-003 写掩码与 per-bank 复制写端口 | BDA-WRITE-GATE | C-WRITE-GATE | 原文 wmask、write_dup valid/way_en/addr 与未选保持已覆盖 |
| BDA-FP-004 写后读可见性 | BDA-WRITE-TIMING、BDA-CONFLICT-WR | C-WRITE-TIMING、C-CONFLICT-WR | 原文下一沿提交、提交前后读新旧值与单端口 ready 约束已覆盖；补充同拍写读 ready 只依赖上一拍寄存写的候选说明 |
| BDA-FP-005 整线读与输出保持 | BDA-LINE-DATA、BDA-LINE-CTRL、BDA-ECC-LINE | C-LINE-DATA、C-LINE-CTRL、C-ECC-LINE | 原文 rmask/way、can_go/can_resp/stall 捕获保持与 ECC 正确为 0 已覆盖；way_en 单 hot 与端口 2-bit way 冲突及非典型控制组合保持 open |
| BDA-FP-006 读-读 bank 冲突 | BDA-CONFLICT-RR | C-CONFLICT-RR | 原文冲突条件、lqIdx 最老胜者、败者 slow 与 ready 不受影响已覆盖；RTL 与原文差异（不检查 lqIdx 不同、flag XOR/value 比较、并列低端口）已显式记录并保持 open |
| BDA-FP-007 读-线 / 写-读冲突 | BDA-CONFLICT-LINE、BDA-CONFLICT-WR | C-CONFLICT-LINE、C-CONFLICT-WR | 原文读-线 slow、readline 与写 ready=0、写后重叠读 ready=0 已覆盖；保守阻塞与读使能副作用保持 open |
| BDA-FP-008 data ECC | BDA-ECC-ROUNDTRIP、BDA-ECC-LOAD-FLAGS、BDA-ECC-LINE、BDA-PSEUDO | C-ECC-ROUNDTRIP、C-ECC-LOAD-FLAGS、C-ECC-LINE、C-PSEUDO | 原文数据往返、错误标志可观测性与已写行无错已覆盖；伪错误注入缺失端口按原文保留全部 32 bank 与 mask 形态要求并标 open |

实际修正：拆分粗粒度要求为可独立判定条目并同步 behavior_groups 与 checkpoints；补充 G-MBIST-DFT 的候选来源与未分类来源留项；明确同拍写读的 ready/旧值候选语义；在 BDA-PSEUDO/C-PSEUDO 补齐原文“所有 32 bank 与多种 mask 形态”要求；为读-线/写冲突补充 DCacheSetDiv=1 前提。待确认项见上节未决项表，全部保持 inferred/open，未伪造 confirmed。

```yaml
kind: design
dut: BankedDataArray
behavior_groups:
  - id: G-STORAGE
    behavior: "32 bank x 4 way x 16-bit 存储行独立存储；主写 valid 与同拍 write_dup valid/way_en/addr 门控决定实际写入的 (bank,way)；写数据与 ECC 码字在 valid 拍采样，下一拍写使能有效并在下一上升沿提交，提交后对后续读可见"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-002,BDA-FP-003,BDA-FP-004;BankedDataArray/BankedDataArray.sv lines 3346-3400,4230-4246,6535-6545"
    responsibility: "本层 BankedDataArray 数据存储、写门控与提交可见性；上层 MainPipe 提供主写请求与每 bank 复制写控制"
    requirements: [BDA-WRITE-INDEP, BDA-WRITE-GATE, BDA-WRITE-TIMING]
  - id: G-READ
    behavior: "3 个 load 读端口按 bankMask 绝对 bank 号、way_en、addr 与 addr_dup 使能共享 bank 读，并通过每端口 bankBase/way 选择返回 8 个连续 bank 的 16-bit 原始数据；bank 0..15 读 set 取 addr_dup，bank 16..31 取 addr；未选 bank 响应为共享 bank 保持值"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-001;BankedDataArray/BankedDataArray.sv lines 1276-1341,1434-1449,1815-2096,4390-4405,6535-6555,7303-7365"
    responsibility: "本层读端口 bank 选择、返回窗口、way 选择与共享 bank 保持语义；上层 LoadPipe 提供合法 way_en、bankMask、addr/addr_dup 与 lqIdx"
    requirements: [BDA-READ-WINDOW, BDA-READ-WAY, BDA-READ-ADDRDUP, BDA-READ-HOLD]
  - id: G-LINE
    behavior: "整线读按 rmask 和 2-bit way 读取 32 bank，在 can_go/can_resp/stall 控制下更新或保持响应及 ECC 输出；响应与 ECC 仅在 can_resp=1 时捕获，can_go 选择当前或保持值，保持寄存器仅在 stall&can_go 时更新"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-005;BankedDataArray/BankedDataArray.sv lines 73-80,1134-1145,2096,2161-2176,5410-5411,5512-5615,9263-9270,9544-9577"
    responsibility: "本层整线读响应与 row ECC 结果；上层 MainPipe 驱动 can_go/stall/can_resp 并消费 readline_resp/ecc"
    requirements: [BDA-LINE-DATA, BDA-LINE-CTRL]
  - id: G-CONFLICT
    behavior: "读-读冲突在 valid 同拍、bankMask 交集、set(addr) 不同时成立，按 RTL 的 lqIdx_flag/value 比较表达式选胜者，败者下一拍 slow 置位且读使能被抑制；读-线冲突置读端口 slow；写-读/写-线冲突按上一拍寄存 wmask 与 mask 交集阻塞 valid 读/readline 的 ready"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-006,BDA-FP-007;BankedDataArray/BankedDataArray.sv lines 1342-1433,4230-4261,9541-9544"
    responsibility: "本层冲突检测与慢路径标志；上层 LoadPipe 处理 replay，冲突后的数据一致性由本层与上层共同观察"
    requirements: [BDA-CONFLICT-RR, BDA-CONFLICT-LINE, BDA-CONFLICT-WR]
  - id: G-ECC
    behavior: "写入时生成 6-bit ECC 与 16-bit 数据组成 22-bit 码字；读出时给出未纠正 raw_data、读接受后第 2 拍的单拍 delayed ECC 标志（受 slow 抑制）及随 can_resp 捕获的整线 ECC 结果；经编码写入的行读回数据一致且 clean 行错误标志为 0"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008;BankedDataArray/DCacheEccDetect.sv lines 10-41;BankedDataArray/BankedDataArray.sv lines 3381-3392,4406-4460,5611-5670,9263-9270,9545-9699"
    responsibility: "本层 data ECC 编码/解码与错误标志；SRAM 宏内部随机初值不属于功能缺陷"
    requirements: [BDA-ECC-ROUNDTRIP, BDA-ECC-LOAD-FLAGS, BDA-ECC-LINE]
  - id: G-PSEUDO
    behavior: "功能点要求按 bank 注入伪错误并观察 raw_data 异或 mask，但生成顶层没有该注入端口，也没有 read_error_delayed_* 输出"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008;BankedDataArray/BankedDataArray.sv lines 46-610,339-374"
    responsibility: "本层候选需求；当前接口无法按原文执行"
    requirements: [BDA-PSEUDO]
  - id: G-INIT
    behavior: "生成 RTL 仅 wen_reg_REG[31:0] 有异步高有效复位；其他寄存器与 SRAM 无复位并依赖仿真随机初值，未初始化行读出随机数据和 ECC 错误是正常现象；在途复位语义需由合同确定"
    source: "BankedDataArray/BankedDataArray.sv lines 47-48,3346,5709-5778,6487-6520;BankedDataArray/BankedDataArray.scala lines 114-123,181-193;BankedDataArray/verification__banked-data-array-20261024.md"
    responsibility: "本层复位状态与已写行保持；复位取消范围当前未确认"
    requirements: [BDA-INIT]
  - id: G-MBIST-DFT
    behavior: "生成顶层导出的存储宏 boreChildrenBd_* 11 端口和 sigFromSrams_* 224 端口侧带与 MBIST 路径功能归属未定义；历史报告与 MbistPipeDCacheData.sv 给出 32 槽位 x 88-bit 原始行 MBIST 读写、all 广播与 3 拍读回的候选语义，但无独立合同"
    source: "BankedDataArray/BankedDataArray.sv lines 375-609;BankedDataArray/BankedDataArray.scala line 699;BankedDataArray/MbistPipeDCacheData.sv lines 46-79;BankedDataArray/verification__banked-data-array-20261024.md#3"
    responsibility: "候选范围为默认非激活约束；MBIST/DFT 验证责任待确认"
    requirements: [BDA-MBIST-DFT]
  - id: G-DELIVERY
    behavior: "最终以硬件功能通过还是允许披露未完成范围的报告交付为退出条件尚未确定"
    source: "task-contract-and-user-request"
    responsibility: "用户确认交付门禁；本轮不自行降级验收"
    requirements: [BDA-DELIVERY]
requirements:
  - id: BDA-WRITE-INDEP
    statement: "32 个 bank 的 16-bit 行与每 bank 内 4 个 way 独立存储；对某 (bank,way) 的合法编码写只改变该行，其他 bank/way 保持原值；读回值与写入 16-bit 数据逐位一致"
    precondition: "复位释放后目标行经编码写路径初始化；输入为合法写事务（wmask、write_dup valid、way_en、addr 满足候选前提）"
    observation: "通过 3 个读端口或整线读观察 io_read_resp_*_raw_data / io_readline_resp_*_raw_data 与写入值；不读取内部寄存器"
    timing: "写提交后的后续读可见新值；同拍或提交前读见旧值；读按 valid&&ready 接受"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-002;BankedDataArray/BankedDataArray.sv lines 3346-3400,6535-6545;BankedDataArray/BankedDataArray.scala lines 722-728"
    basis: inferred
    next_action: "请设计 owner 确认存储独立性与写后读可见性的独立合同；确认前以独立 256 set x 4 way x 32 bank 行模型做候选对照"
  - id: BDA-WRITE-GATE
    statement: "主写请求的 wmask[i] 选择 bank，且每个 bank 还需同拍 write_dup_i_valid=1、io_write_valid=1 且 write_dup_i_bits_way_en 选中目标 way 才写入；write_dup_i_bits_addr 给出该 bank 的 set 地址；wmask=0、dup valid=0 或 way 未选中的 bank/way 保持原值；写数据来自 io_write_bits_data_i"
    precondition: "write_dup_i 的 way_en 合法为至多单 hot（源码断言未在生成 RTL 保留）；write_dup valid 与主写 valid 同拍对齐作为候选合法前提；目标行先 prime"
    observation: "写后经读端口/整线读观察被选 bank/way 更新与未选 bank/way 保持；不读取内部寄存器"
    timing: "io_write_valid 与 write_dup_i_valid 在 valid 拍采样；下一拍 write_bank_mask_reg[i] & write_valid_dup_reg_i & wen_reg_REG_i 形成写使能并在下一上升沿写入"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-003;BankedDataArray/BankedDataArray.sv lines 3346-3400,4230-4246,6535-6545;BankedDataArray/BankedDataArray.scala lines 722-728,968-982"
    basis: inferred
    next_action: "请设计 owner 确认 wmask/dup/write_valid 同拍门控、write_dup 地址来源与 way_en 合法域；确认前按候选规则建立独立模型自检"
  - id: BDA-WRITE-TIMING
    statement: "写请求在 io_write_valid 拍采样并在下一时钟沿提交；提交前的读看到旧值，提交后读看到新值；同拍写与读时读端口 ready 不依赖同拍 io_write_valid（只依赖上一拍寄存写），读按旧值观察；写 valid 拍之后若读的 bankMask 与上一拍寄存 wmask 有交集，读端口 ready=0（写-读阻塞见 BDA-CONFLICT-WR）"
    precondition: "目标行已 prime；合法读写时序；单端口 SRAM 约束"
    observation: "观察写前后读 ready、读回 raw_data 的新旧值切换，以及顶层无 io_write_ready 写反压端口"
    timing: "写采样拍 -> 下一拍 io_w_en 有效 -> 下一上升沿写入 SRAM；写后读按 ready 等待"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-004;BankedDataArray/BankedDataArray.sv lines 3346-3400,4230-4246"
    basis: inferred
    next_action: "请设计 owner 确认写提交沿、写后读可见性与写无 ready 的接口约定"
  - id: BDA-READ-WINDOW
    statement: "每个 load 读端口按 bankMask[31:0] 的绝对 bank 号逐 bank 使能读；返回窗口起点 bankBase = {addr[5:4],3'b000}（即 bank(addr)&~7），io_read_resp_{port}_{0..7}_raw_data 对应 bankBase+j；3 个读端口请求、bankMask 与响应窗口相互独立"
    precondition: "way_en 合法为单 hot（源码断言未在生成 RTL 保留）；bankMask 可含窗口外 bit，窗口外 bit 只影响 bank 读使能不进入该端口 8 个响应槽位；目标行已 prime"
    observation: "在 valid&&ready 上升沿接受读后下一拍从 io_read_resp_{0..2}_{0..7}_raw_data 按 bankBase/绝对 bankMask 观察；同时观察 ready"
    timing: "读请求在 valid&&ready 上升沿接受并捕获 r_bank_addr/r_way_addr/bankMask/wayMask；SRAM 读地址在接收沿捕获，下一拍组合输出 raw_data"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-001;BankedDataArray/BankedDataArray.sv lines 1276-1341,1434-1449,1815-2096,4390-4405,6535-6555,7303-7365"
    basis: inferred
    next_action: "请设计 owner 确认 bank 地址/窗口公式与 bankMask 绝对索引语义；确认前以独立行模型按候选公式对照"
  - id: BDA-READ-WAY
    statement: "load 读端口的 way_en[3:0] 4-bit one-hot 经 RTL 编码 r_way_addr 选择 way（way_en[3:2] 与 way_en[3]/way_en[1] 组合）；way 选择影响读回的 bank 行数据；未导出 way 索引输出"
    precondition: "way_en 单 hot 是源码意图但断言未保留在生成 RTL；多 hot 输入按端口压力单列，不作为正常功能反例"
    observation: "在合法单 hot way_en 下比较 io_read_resp_{0..2}_{0..7}_raw_data 与独立模型按 way 选择的值；无 way 索引端口"
    timing: "way_en 在读接受沿捕获，下一拍响应反映所选 way"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-001;BankedDataArray/BankedDataArray.sv lines 1276-1341,1434-1449;BankedDataArray/BankedDataArray.scala lines 277-290"
    basis: inferred
    next_action: "请 LoadPipe/设计 owner 确认 way_en 单 hot 合同及 way 编码；确认前只对单 hot 输入声明合法并单独记录多 hot 端口压力"
  - id: BDA-READ-ADDRDUP
    statement: "bank 0..15 的读 set 地址取 io_read_*_bits_addr_dup，bank 16..31 取 io_read_*_bits_addr；set 候选公式为 {addr[47:12] 各 2-bit 切片两两 XOR, addr[11:6]}（8-bit set）；addr 与 addr_dup 的合法关系及精确 hash 定义未提供"
    precondition: "addr_dup 由 LoadPipe 按合法生产者合同驱动；当前仅能从 RTL 确认分工，独立合法域与 hashBitPairs 定义不在工作区"
    observation: "通过读写地址与数据观察 bank 0..15/16..31 的 set 映射后果；无独立 set 输出端口"
    timing: "读地址在 valid&&ready 接受沿捕获；set 地址用于对应 bank 的 SRAM 读"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-001;BankedDataArray/BankedDataArray.sv lines 1276-1341,1815-2096;BankedDataArray/DCacheWrapper.scala lines 1094,1332-1362"
    basis: open
    next_action: "请设计 owner 提供独立地址函数（hashBitPairs）和 addr_dup 生产者合法域；确认前将高地址 hash 与任意 addr_dup 差异标为 open 探针，不冒充 confirmed"
  - id: BDA-READ-HOLD
    statement: "某读端口未置位 bankMask 的 bank 不触发该端口读使能；其响应值是共享 bank 输出上一次或同拍其他端口/readline 读取后的保持值，不是每端口独立锁存器；跨端口窗口重叠时同拍更新需区分责任"
    precondition: "共享 bank 输出语义未由独立合同定义；合法多端口并行/重叠窗口需按此候选语义解释"
    observation: "记录未置位 bank 的 io_read_resp_*_raw_data 实际值，并与同拍其他端口/readline 的读更新对照"
    timing: "读接受后下一拍组合输出共享 bank 当前输出；共享 bank 被其他端口同拍读更新时观察值随共享语义变化"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-001;BankedDataArray/BankedDataArray.sv lines 1276-1341,4390-4405,6535-6555"
    basis: open
    next_action: "请设计 owner 确认未置位 bank 的共享 bank 保持语义与跨端口重叠窗口观察责任；确认前记录实际值但不作为确定期望"
  - id: BDA-LINE-DATA
    statement: "整线读按 rmask[31:0] 绝对 bank 号与 2-bit way 字段读取 32 bank 的 16-bit 行；io_readline_resp_{0..31}_raw_data 在 io_readline_can_resp=1 时更新，can_go=1 取当前 bank 结果（由 readline_r_way_addr 选择），can_go=0 取保持寄存器值；保持寄存器仅在 stall&can_go 时更新；readline_r_way_addr 仅在 ~wrl_bank_conflict & valid 时捕获"
    precondition: "读取的行已 prime；way 为 2-bit 二进制 way 索引（不是文档所述 way_en 单 hot）；rmask 可全选/部分/空"
    observation: "观察 io_readline_ready 接受沿、io_readline_resp_{0..31}_raw_data，核对 can_resp 捕获沿与 can_go/stall 保持条件"
    timing: "readline 在 valid&&ready 上升沿接受（ready=~wrl_bank_conflict）；SRAM 读数据下一拍可用；响应输出在 can_resp 沿捕获"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-005;BankedDataArray/BankedDataArray.sv lines 73-80,1134-1145,2096,2161-2176,5410-5411,5512-5615,9263-9270,9544-9577;BankedDataArray/BankedDataArray.scala lines 277-290,934-966"
    basis: inferred
    next_action: "请设计 owner 确认 rmask=0 时输出含义、未选 rmask bank 行为及文档 way_en 与生成端口 2-bit way 的版本差异"
  - id: BDA-LINE-CTRL
    statement: "io_readline_can_go / stall / can_resp 三个 1-bit 控制共同决定 readline 响应/ECC 输出的更新与保持；非典型组合（can_go=0 且 stall=0、can_resp=1 且 can_go=0 无对应已接受 readline）在独立资料中没有定义"
    precondition: "合法控制序列合同待确认；当前只能按 RTL 推断典型序列（fire 后一拍 can_go&can_resp 捕获，can_go&stall 更新保持）"
    observation: "观察典型控制序列下响应/ECC 的更新/保持，并记录非典型组合的实际输出；不将非典型组合计为已确认通过"
    timing: "控制信号在 readline 接受后各拍采样；捕获/保持相位依赖精确控制序列"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-005;BankedDataArray/BankedDataArray.sv lines 73-80,2161-2176,5512-5615,9544-9577"
    basis: open
    next_action: "请设计 owner 提供 can_go/can_resp/stall 完整合法序列合同及无对应 readline 时 can_resp 的含义；确认前不把非典型组合标为已验证"
  - id: BDA-CONFLICT-RR
    statement: "读-读 bank 冲突条件为两端口同拍 valid、bankMask 有交集且 set_addrs(addr) 不同；RTL 不检查 lqIdx 是否不同、不比较 way_en、不检查 addr_dup 的 set；胜者按端口 lqIdx 的 RTL 比较表达式选择（含 lqIdx_flag XOR 与 lqIdx_value 比较，非简单数值最小），并列时 RTL 推断低端口号获胜；败者下一拍 rr_bank_conflict_slow=1 且 bank_conflict_slow=1，其读使能被抑制，响应数据不保证对应请求，ready 不受 rr 冲突影响"
    precondition: "合法读事务；DCacheSetDiv=1 使 div 恒为 0；同 lqIdx 并列、LqPtr 精确顺序、冲突是否应比较 way_en/set_addrs_dup 需 owner 确认"
    observation: "观察同拍 ready、下一拍 bank_conflict_slow/rr_bank_conflict_slow 与胜者/败者响应；败者响应不作为合法数据"
    timing: "slow 标志为同拍冲突条件寄存一拍；读接受沿捕获请求上下文"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-006;BankedDataArray/BankedDataArray.sv lines 1342-1433,9541-9544;BankedDataArray/BankedDataArray.scala lines 757-818"
    basis: inferred
    next_action: "请设计 owner 提供 LqPtr 比较定义并确认同 lqIdx 并列规则、冲突是否比较 way_en、读-读冲突是否需 lqIdx 不同"
  - id: BDA-CONFLICT-LINE
    statement: "读-线冲突为 readline_valid 且 rmask&bankMask 有交集且 set 不同时，读端口下一拍 bank_conflict_slow=1；readline 与写冲突时 readline ready=0（见 BDA-CONFLICT-WR）；readline 读使能不被 ready 门控的副作用需评估"
    precondition: "合法读与 readline 事务；DCacheSetDiv=1 使 div 恒为 0；set 比较与 rmask/bankMask 交集按候选 RTL 语义"
    observation: "观察读端口下一拍 bank_conflict_slow 与 readline ready；败者/冲突响应不作为合法数据"
    timing: "冲突条件同拍寄存一拍输出 slow；ready 为组合输出"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-007;BankedDataArray/BankedDataArray.sv lines 1342-1433,4230-4261;BankedDataArray/BankedDataArray.scala lines 390-412,757-818"
    basis: inferred
    next_action: "请设计 owner 确认读-线冲突条件（是否比较 set/way）及 readline 读使能门控副作用"
  - id: BDA-CONFLICT-WR
    statement: "写-读/写-线冲突为 write_valid_reg=RegNext(io_write_valid) 有效时，上一拍寄存 wmask 与 bankMask/rmask 有交集即令对应 valid 的读端口/readline ready=0，不比较 set/way/div；写阻塞仅按 wmask 交集保守阻塞"
    precondition: "合法写与读/readline 时序；DCacheSetDiv=1 使 div 恒为 0；写 valid 拍之后的下一拍读/readline valid；保守阻塞合同待 owner 确认"
    observation: "观察写 valid 下一拍读端口/readline 的 ready=0 及无交集时 ready 恢复；不观察写反压（顶层无 write ready）"
    timing: "write_valid_reg=RegNext(io_write_valid)；ready 为组合输出，依赖同拍读 valid 与上一拍寄存 wmask"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-007;BankedDataArray/BankedDataArray.sv lines 4230-4261,9541-9544;BankedDataArray/BankedDataArray.scala lines 390-412"
    basis: inferred
    next_action: "请设计 owner 确认写阻塞是否仅按 wmask 与 bankMask/rmask 交集且不比较 set/way 的保守行为"
  - id: BDA-ECC-ROUNDTRIP
    statement: "功能写入时为每个 16-bit bank 行生成 6-bit ECC 并写入 22-bit 码字（16 数据 + 6 校验）；经编码写入的行读回 raw_data 与写入值逐位一致；raw_data 输出是未纠正的原始 16-bit 数据，不假设已纠错"
    precondition: "目标行经编码写路径 prime；未写过的 SRAM 行随机初值与 ECC 无对应关系，不作为功能数据期望"
    observation: "从 io_read_resp_{0..2}_{0..7}_raw_data 与 io_readline_resp_{0..31}_raw_data 观察，与独立存储逐位比较；不读取内部信号"
    timing: "写 valid 拍采样 data 并生成码字，下一拍写入；读接受后下一拍得到 SRAM 原始数据"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008;BankedDataArray/DCacheEccDetect.sv lines 10-41;BankedDataArray/BankedDataArray.sv lines 3381-3392,4406-4460;BankedDataArray/BankedDataArray.scala lines 277-323"
    basis: inferred
    next_action: "请设计 owner 确认 SECDED 编解码合同与 raw_data 是否应纠错；确认前以独立 SECDED 模型做候选对照"
  - id: BDA-ECC-LOAD-FLAGS
    statement: "load 端口 io_read_correctable_delayed_{0..2} / io_read_uncorrectable_delayed_{0..2} 为每端口 1-bit 聚合错误标志；RTL 在读接受后第 2 拍以单拍脉冲出现（readAccepted=RegNext(fire)&~bank_conflict_slow，再打一拍），随后一拍自动回 0，并在 bank_conflict_slow 有效时抑制；clean 已写行为 0"
    precondition: "目标行经编码写路径 prime；错误注入路径 open，无法构造合法 corrupt 行"
    observation: "从 io_read_correctable_delayed/uncorrectable_delayed 观察第 2 拍脉冲与清除；单 bit 聚合无法定位 bank/bit"
    timing: "读接受后下一拍解码，再下一拍输出 delayed 标志脉冲；受 bank_conflict_slow 抑制"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008;BankedDataArray/BankedDataArray.sv lines 4406-4460,9263-9270,9545-9699;BankedDataArray/DCacheEccDetect.sv lines 10-41"
    basis: inferred
    next_action: "请设计 owner 确认 delayed 标志脉冲/清除义务、slow 抑制合同及消费者是否需要逐 bank 细节；确认前只验证 clean 行标志为 0"
  - id: BDA-ECC-LINE
    statement: "io_readline_ecc_{0..31}_{errorMask[15:0],correctable,uncorrectable} 与 io_readline_resp 在同一 can_resp 沿捕获；clean 已写行的 errorMask/correctable/uncorrectable 应为 0；错误行的标志/errorMask 由独立 SECDED 规则解释，但错误注入路径 open"
    precondition: "读取行经编码写路径 prime；错误注入路径缺失，不能构造合法 corrupt 行"
    observation: "从 io_readline_ecc_{0..31}_* 观察随 can_resp 的捕获值；不读取内部信号"
    timing: "readline ECC 与响应同一 can_resp 沿捕获；捕获/保持相位随 can_go/stall（见 BDA-LINE-DATA/BDA-LINE-CTRL）"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008;BankedDataArray/BankedDataArray.sv lines 5611-5670,9263-9270,9545-9699;BankedDataArray/DCacheEccDetect.sv lines 10-41"
    basis: open
    next_action: "请设计 owner 确认 readline ECC 捕获/保持合同及合法错误注入/观察路径；确认前只验证 clean 行 errorMask/correctable/uncorrectable 为 0"
  - id: BDA-PSEUDO
    statement: "功能点要求 io_pseudo_error_0_mask/valid 按 bank 异或被测数据并观察 read_resp 等于原值 XOR mask，原文要求注入覆盖所有 32 bank 与 mask=0xFFFF/0xA5A5/0 等多种形态及单 bank/全 bank 注入；生成顶层没有该端口，也没有 read_error_delayed_* 端口，现有输出为 read_correctable_delayed/read_uncorrectable_delayed 与 readline_ecc_*"
    precondition: "需要用户确认是否仍要求该行为，或提供替代注入合同"
    observation: "签名顶层 563 个端口清单中无 io_pseudo_error_*；现有导出端口只能观察正常数据与 ECC 延迟标志/readline ECC"
    timing: "无合法输入端口，当前无法定义时序"
    source: "BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008;BankedDataArray/BankedDataArray.sv lines 46-610,339-374"
    basis: open
    next_action: "请用户/设计 owner 确认：是旧文档残留、改用已确认注入路径，还是将伪错误注入子项标记未证明"
  - id: BDA-INIT
    statement: "生成 RTL 仅有 clock/reset 输入，reset 在 wen_reg_REG[31:0] 上异步高有效清零；其他控制/数据/响应/ECC/冲突寄存器无复位，仅仿真随机初值；SRAM 阵列 shouldReset=false 且无复位，SRAMTemplate_246 仅复位 MBIST respReg；复位后 SRAM 内容随机且与 ECC 无对应关系，未初始化行读出随机数据和 ECC 错误不是缺陷；在途请求的复位取消/保持规则尚未确认"
    precondition: "复位释放后可施加合法读写；任何功能读之前必须对目标行执行编码写初始化；复位后首个有效操作前不得依赖未复位寄存器的输出值"
    observation: "观察复位前后已写行读回、未写行随机性、ECC 标志及复位后输出寄存器随机初值；不把随机未写行当期望 0 或缺陷"
    timing: "reset 为异步高有效，仅写使能流水线在复位期间清零；其余寄存器和 SRAM 内容无复位生效沿合同；在途请求的完成义务未定义"
    source: "BankedDataArray/BankedDataArray.sv lines 47-48,3346,5709-5778,6487-6520;BankedDataArray/BankedDataArray.scala lines 114-123,181-193;BankedDataArray/SRAMTemplate_246.sv lines 95-104;BankedDataArray/array_256x88.sv lines 70-76;BankedDataArray/verification__banked-data-array-20261024.md#4"
    basis: open
    next_action: "请设计 owner 提供复位合同（异步/同步、生效沿、在途请求取消或保持、未复位寄存器初值与 SRAM 内容）；确认前只把复位作为环境初始化步骤，不宣称已证明在途复位行为"
  - id: BDA-MBIST-DFT
    statement: "生成顶层导出 boreChildrenBd_* 11 个端口和 sigFromSrams_bore[_1..31]_* 32 组 x 7 个端口；其存储宏侧带/DFT/MBIST 功能合同未在资料中定义，是否属于本轮必验行为尚未确认；历史报告描述 32 个 array 槽位可读写 88-bit 原始行、all 广播与 3 拍读回（候选），但无独立合同；若无合同则仅保持在非激活默认值"
    precondition: "功能激励不激活 MBIST/DFT；任何使用 boreChildrenBd 注入原始行或修改 SRAM 侧带的实验必须先取得合法端口合同"
    observation: "签名顶层导出这些端口；未确认前不将其默认值行为计为已验证功能"
    timing: "未定义"
    source: "BankedDataArray/BankedDataArray.sv lines 375-609;BankedDataArray/BankedDataArray.scala line 699;BankedDataArray/MbistPipeDCacheData.sv lines 46-79;BankedDataArray/verification__banked-data-array-20261024.md#3"
    basis: open
    next_action: "请用户/设计 owner 明确 MBIST/DFT 与存储宏侧带的功能范围、合法驱动和是否可用于 ECC 错误注入"
  - id: BDA-DELIVERY
    statement: "最终验收是要求完整硬件功能通过，还是允许交付如实披露未完成/未证明范围的报告"
    precondition: "需求分析阶段约定范围与退出条件"
    observation: "核对最终报告、current full run 结果、未关闭 bug 与覆盖缺口"
    timing: "交付前确认"
    source: "task-contract-and-user-request"
    basis: open
    next_action: "请用户确认交付门禁类型；未确认前保持不降低验收标准并如实披露"
checkpoints:
  - id: C-WRITE-INDEP
    requirement: BDA-WRITE-INDEP
    stimulus: "合法前提：复位释放后目标行先经编码写路径 prime；对 32 bank x 4 way 施加相互可区分的 16-bit 数据（覆盖单 bank/way、同 bank 不同 way、同 way 不同 bank、跨 bank 组合），write_dup valid 与主写 valid 同拍对齐、way_en 单 hot；不构造未确认的 addr_dup 差异。"
    observation: "在 load 读端口 valid&&ready 上升沿（沿前采样）接受后下一拍读取 io_read_resp_{0..2}_{0..7}_raw_data 的 bankBase+j 值，或在 io_readline_ready 接受后按 can_resp 相位读取 io_readline_resp_{0..31}_raw_data；只使用导出端口，不读内部寄存器。"
    comparison: "独立 oracle 为 256 set x 4 way x 32 bank x 16-bit 行模型（按已确认低地址 set/way 索引维护写入历史，不读 DUT）；逐 (bank,way) 逐位比较写入值与读回 raw_data，并核对未写 bank/way 保持原值；完成义务：每个已接受写后至少一次真实读比较，已接受/已比较身份对账，有限观察窗口内无额外响应；baseline 未签核时保持 inferred 并记录。"
  - id: C-WRITE-GATE
    requirement: BDA-WRITE-GATE
    stimulus: "合法前提：目标行 prime；wmask 取全 0、全 1、单 bank、部分 bank，write_dup valid 取全 0、单 bank、多 bank，way_en 取选中/未选中目标 way，覆盖主写 valid=0/1 且 write_dup 与主写同拍；确认前不把 write_dup valid 单独拉高作为正常功能。"
    observation: "在写后真实读接受沿采样并下一拍读 io_read_resp raw_data 或 io_readline_resp raw_data；观察被选 bank/way 更新与未选 bank/way 保持；顶层无 io_write_ready/write_dup_ready，不能观察写反压。"
    comparison: "独立行模型按 wmask[i] & write_dup_i_valid & io_write_valid & way_en 选中 way 计算每 (bank,way) 是否更新，写数据取 io_write_bits_data_i、set 取 write_dup_i_bits_addr；逐行逐位比较并核对未门控 bank/way 保持；完成义务：覆盖 wmask/dup valid/way 选择交叉，每个门控组合有真实写后读比较，未选 bank/way 无意外改变；write_dup 地址来源与 way_en 合法域未确认前标 inferred。"
  - id: C-WRITE-TIMING
    requirement: BDA-WRITE-TIMING
    stimulus: "合法前提：目标行已 prime；在写 valid 拍同拍、下一拍及提交沿后分别发合法读（按 ready 决定接受），覆盖同拍写读（ready 不依赖同拍写）、写后一拍阻塞与恢复。"
    observation: "在每拍上升沿（沿前）采样 io_read_{0..2}_ready 与 io_readline_ready，并在真实接受沿后下一拍采样 io_read_resp raw_data；观察写前旧值、写后新值与 ready 阻塞；顶层无 io_write_ready，不观察写反压。"
    comparison: "独立时序模型按写采样拍->下一拍 io_w_en->下一上升沿提交计算提交前旧值与提交后新值，比较实际读回值；核对写 valid 下一拍读 ready=0 的阻塞与恢复（与 C-CONFLICT-WR 共用观察）；完成义务：至少一次提交前读旧值与提交后读新值的成对比较，写后读在有限窗口内完成，无未结清读请求；提交沿合同未确认前保持 inferred。"
  - id: C-READ-WINDOW
    requirement: BDA-READ-WINDOW
    stimulus: "合法前提：目标行已 prime、way_en 单 hot；对 3 个读端口逐一及并行发合法读，覆盖 bankBase 0/8/16/24、bankMask 全 0、单 bank、窗口内、跨窗口、窗口外 bit。"
    observation: "在 valid&&ready 上升沿（沿前采样 valid/ready）接受读，下一拍采样 io_read_resp_{0..2}_{0..7}_raw_data 与同拍 ready；窗口外 bit 只观察其不影响 8 个响应槽位。"
    comparison: "独立行模型按 bankBase={addr[5:4],3'b000} 与绝对 bankMask 选择 bank/way 计算期望 raw_data，与 8 个响应槽位逐一比较；完成义务：每个读端口与 bankBase 区间均有真实接受与比较，已接受请求逐身份结清，有限窗口内无额外响应；窗口外 bankMask 语义与高地址 set 映射 open 单列。"
  - id: C-READ-WAY
    requirement: BDA-READ-WAY
    stimulus: "合法前提：目标行已 prime，4 个 way 写入可区分数据；对 3 个读端口逐一发 way_en 单 hot（bit0..bit3）合法读；多 hot 输入仅在端口压力记录，不作为正常功能反例。"
    observation: "在真实读接受沿后下一拍采样 io_read_resp_{0..2}_{0..7}_raw_data；无 way 索引输出端口，无法直接观察 r_way_addr。"
    comparison: "独立行模型按 way_en 单 hot 对应 way 索引计算期望值并与 raw_data 比较，核对 4 个 way 数据区分；完成义务：每个读端口与每个 way 至少一次接受并比较；多 hot 编码语义不进入通过范围，单 hot 合同未确认前保持 inferred。"
  - id: C-READ-ADDRDUP
    requirement: BDA-READ-ADDRDUP
    stimulus: "合法前提：合同确认后构造覆盖 bank 0..15（set 取 addr_dup）与 bank 16..31（set 取 addr）分工、不同高地址 hash 与 addr_dup 差异的合法读；确认前仅使用可确认的低地址范围，不任意改变 addr_dup。"
    observation: "通过读写地址与读回 io_read_resp raw_data 观察 set 映射后果；无独立 set 输出端口，无法直接观察内部 set。"
    comparison: "独立地址函数模型计算期望 set/bank/way 并比较读回值；hashBitPairs 定义与 addr_dup 生产者合法域未提供前保持 open，不以 RTL 推导结果作 confirmed；完成义务：确认后补高地址 hash 与 addr_dup 分工的定向成对样本，当前未确认部分记录 gap。"
  - id: C-READ-HOLD
    requirement: BDA-READ-HOLD
    stimulus: "合法前提：目标 bank 已 prime；发 bankMask 部分置位的合法读，并与同拍其他端口或 readline 更新同一共享 bank 的窗口重叠；未置位 bank 的观察单独标注。"
    observation: "在真实读接受沿后下一拍记录未置位 bank 的 io_read_resp raw_data 实际值，并同拍记录其他端口/readline 对共享 bank 的读更新。"
    comparison: "按共享 bank 输出保持候选语义记录实际值与独立预测的差异；无独立共享 bank 保持合同前不作确定期望，不把未置位 bank 值当每端口锁存；完成义务：覆盖未置位与重叠窗口样本并记录差异；独立语义确认前保持 open。"
  - id: C-LINE-DATA
    requirement: BDA-LINE-DATA
    stimulus: "合法前提：目标行已 prime；发合法整线读，覆盖 2-bit way 0..3 与 rmask 全选、单 bank、部分、空，以及典型 can_go/can_resp/stall 捕获/保持序列。"
    observation: "在 io_readline_valid&&io_readline_ready 上升沿（沿前采样）接受，随后按 can_resp 相位采样 io_readline_resp_{0..31}_raw_data；观察 io_readline_ready 与保持拍输出；无 way_en 输入端口，way 为 2-bit。"
    comparison: "独立存储模型按 rmask 与 2-bit way 计算 32 bank raw_data 期望并逐 bank 比较；核对 can_resp 捕获与 can_go/stall 保持；完成义务：覆盖各 way/rmask 形态并至少一次真实整线读接受与比较，未选 rmask bank 与保持拍行为单独记录；rmask=0 含义未确认前保持 inferred/open。"
  - id: C-LINE-CTRL
    requirement: BDA-LINE-CTRL
    stimulus: "合法前提：典型序列下 fire 后一拍 can_go=1&can_resp=1 捕获、can_go=1&stall=1 更新保持；非典型组合（can_go=0&stall=0、can_resp=1&can_go=0 无对应已接受 readline）仅在合同确认后启用。"
    observation: "在每拍采样 io_readline_can_go/stall/can_resp 与 io_readline_resp raw_data、io_readline_ecc_* 输出，记录典型与非典型组合的实际更新/保持。"
    comparison: "独立控制序列模型按确认的合法序列预测捕获/保持；非典型组合无独立定义，只记录实际输出不计为通过；完成义务：合法序列合同确认后补齐定向样本；当前非典型组合保持 open。"
  - id: C-CONFLICT-RR
    requirement: BDA-CONFLICT-RR
    stimulus: "合法前提：合法读事务、DCacheSetDiv=1；构造两/三读端口同拍 valid、bankMask 有/无交集、set(addr) 相同/不同、lqIdx_flag/value 不同与并列；way_en 单 hot。"
    observation: "同拍沿前采样 io_read_{0..2}_ready 与输入 valid/lqIdx；下一拍采样 io_rr_bank_conflict_slow_{0..2} 与 io_bank_conflict_slow_{0..2}；在真实接受沿后下一拍采样胜者/败者 io_read_resp raw_data（败者响应不作合法数据）。"
    comparison: "独立冲突规则模型按 bankMask 交集、set 不同与 lqIdx 比较表达式计算冲突、胜者与 slow 标志，比较标志与胜者数据；完成义务：冲突与无冲突样本成对覆盖，slow 标志与 ready 关系核对；LqPtr 顺序、同 lqIdx 并列、way_en/addr_dup 是否参与比较未确认前保持 open。"
  - id: C-CONFLICT-LINE
    requirement: BDA-CONFLICT-LINE
    stimulus: "合法前提：合法读与 readline 事务；构造 readline_valid 与读同拍、rmask&bankMask 有/无交集、set 相同/不同。"
    observation: "同拍沿前采样 io_read_{0..2}_ready 与 readline 输入；下一拍采样 io_read_bank_conflict_slow_{0..2}；同时观察 io_readline_ready 与读使能副作用。"
    comparison: "独立冲突规则模型按 rmask&bankMask 交集与 set 比较预测 slow；完成义务：交集/无交集与 set 相同/不同成对样本比较；读-线是否比较 set/way 与 readline 读使能门控副作用未确认前保持 inferred/open。"
  - id: C-CONFLICT-WR
    requirement: BDA-CONFLICT-WR
    stimulus: "合法前提：合法写与读/readline 时序；在写 valid 下一拍发读端口/readline，覆盖 wmask 与 bankMask/rmask 有/无交集、set/way 相同/不同；写数据来自主写端口。"
    observation: "同拍沿前采样 io_read_{0..2}_ready、io_readline_ready 与 valid；记录写 valid 下一拍 ready=0 与无交集恢复；不观察写反压。"
    comparison: "独立冲突模型按上一拍寄存 wmask 与 bankMask/rmask 交集预测 ready=0；比较实际 ready；完成义务：交集阻塞与无交集放行成对样本；保守阻塞仅按 mask 不比较 set/way 的合同性质未确认前保持 inferred/open。"
  - id: C-ECC-ROUNDTRIP
    requirement: BDA-ECC-ROUNDTRIP
    stimulus: "合法前提：目标行经编码写路径 prime；写入全零、全一、0xFFFF、0xA5A5 等模式及多种随机数据，再用 3 读端口与整线读读回。"
    observation: "在真实读接受沿后下一拍采样 io_read_resp_{0..2}_{0..7}_raw_data 与 io_readline_resp_{0..31}_raw_data；不读内部信号；记录 raw_data 为未纠正原始数据。"
    comparison: "独立 256 set x 4 way x 32 bank 行模型与独立 SECDED 编码模型比较数据逐位一致；完成义务：各模式与各端口/整线均真实读回比较，已接受/已比较身份对账；raw_data 是否应纠错与 SECDED 合同未确认前保持 inferred。"
  - id: C-ECC-LOAD-FLAGS
    requirement: BDA-ECC-LOAD-FLAGS
    stimulus: "合法前提：目标行经编码写路径 prime（clean 行）；在 3 个读端口发合法读，覆盖无冲突与 bank_conflict_slow 抑制情况；错误注入路径未确认前不构造 corrupt 行。"
    observation: "在读接受沿后逐拍采样 io_read_correctable_delayed_{0..2} 与 io_read_uncorrectable_delayed_{0..2}，记录第 2 拍单拍脉冲与随后清除；观察 slow 抑制；单 bit 聚合无 bank/bit 定位。"
    comparison: "独立时序模型预测 clean 行延迟标志为 0 及脉冲/清除时序，与实际采样比较；完成义务：覆盖 3 端口与 slow 抑制样本，有限窗口内标志按候选时序回 0；错误行与注入路径保持 gap/open，不将 clean 行通过外推为错误行已验证。"
  - id: C-ECC-LINE
    requirement: BDA-ECC-LINE
    stimulus: "合法前提：目标行经编码写路径 prime（clean 行）；发合法整线读，覆盖 32 bank 与 can_resp 捕获/保持序列；不构造 corrupt 行。"
    observation: "在 can_resp 沿采样 io_readline_ecc_{0..31}_{errorMask,correctable,uncorrectable}，并与同沿 io_readline_resp 对照；不读内部信号。"
    comparison: "独立 SECDED 模型预测 clean 行 errorMask=0、correctable=0、uncorrectable=0，与实际捕获比较；完成义务：覆盖 can_resp 捕获与保持拍，clean 行全 0；错误行与合法注入路径未确认前保持 open/gap。"
  - id: C-PSEUDO
    requirement: BDA-PSEUDO
    stimulus: "等待用户确认注入接口；当前顶层没有 io_pseudo_error_0_mask/valid 端口，不构造伪错误注入激励。"
    observation: "核对签名顶层 563 端口清单中无 io_pseudo_error_* 与 read_error_delayed_*，记录现有 read_correctable_delayed/uncorrectable_delayed 与 readline_ecc_* 可观察字段。"
    comparison: "确认前不得声称伪错误注入已执行或已通过；确认后按原文覆盖所有 32 bank、单/全 bank 注入与 mask=0xFFFF/0xA5A5/0 等形态，按独立 XOR 期望比较 read_resp 并检查读结束后标志回 0；完成义务：等待用户/设计 owner 确认或标记未证明。"
  - id: C-INIT
    requirement: BDA-INIT
    stimulus: "合法前提：复位释放后先施加足够空闲拍；分别在未 prime 行与已写行进行读；在途复位只在复位合同确认后构造。"
    observation: "逐拍记录复位后各输出寄存器随机初值、未写行读出的随机 raw_data 与 delayed/readline ECC 标志，以及已写行读回值；不读内部寄存器。"
    comparison: "独立模型仅对已 prime 行断言确定值；未写行随机值不作为期望 0 或缺陷；复位取消范围与未复位寄存器初值无独立合同，保持 open；完成义务：复位后环境初始化约定可复现，已写行读回一致，未确认复位行为不计为通过。"
  - id: C-MBIST-DFT
    requirement: BDA-MBIST-DFT
    stimulus: "确认前仅保持 boreChildrenBd_* 与 sigFromSrams_* 默认非激活值，不构造 MBIST/DFT 注入探针。"
    observation: "核对端口清单与功能合同缺口；记录默认非激活下不干扰正常读写观察。"
    comparison: "范围未确认前不计入功能通过或不可达豁免；历史报告 MBIST bypass 候选语义仅作参考不作 oracle；完成义务：等待用户/设计 owner 明确范围与合法驱动。"
  - id: C-DELIVERY
    requirement: BDA-DELIVERY
    stimulus: "交付前核对用户确认的交付门禁类型、当前签名全量运行、未关闭 bug 与残余声明。"
    observation: "检查最终报告、results 运行回执、覆盖审阅与未证明清单的一致性。"
    comparison: "未确认交付门禁前按不得宣称硬件通过处理，如实披露未完成/未证明范围；完成义务：用户确认 BDA-DELIVERY 后按确认门禁复核。"
```
