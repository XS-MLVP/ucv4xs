
# BankedDataArray 静态候选审查

## 审阅范围与依据

本阶段按 `guide_doc/ut_static_review.md` 对 `ut_project/results/input_inventory.json` 登记的 19 份真实 RTL/Scala 来源逐文件做了静态审阅，对照 `ut_project/docs/spec/design/BankedDataArray.md`（9 个行为族、19 条要求、19 个检查点与观察精度表）核对控制、状态、位宽、复位、时序和上下游连接。本阶段已完成逐项动态复核：只在 S-BDA-RD-SIDEEFF 上安排一次可区分假设的定向 characterization 实验（results/20261225T123739Z-5af5d529，tests/test_static_candidate_probe.py::test_static_probe_blocked_read_updates_shared_bank，PASS），其余候选因缺少独立合同或合法激励域保持 unconfirmed；未创建 Bug 记录，也未声称任何 rtl 根因或波形证据。所有设计依据在 derive 模式下仍为 inferred/open，未伪造 confirmed。

逐文件证据以实际读取的物理源码行号为准：`BankedDataArray/BankedDataArray.sv` 9712 行，`BankedDataArray/BankedDataArray.scala` 1025 行，`BankedDataArray/DCacheWrapper.scala` 1943 行，`BankedDataArray/MbistPipeDCacheData.sv` 897 行，`BankedDataArray/array_256x88.sv` 278 行，`BankedDataArray/sram_array_1p256x88m1s1h0l1b_dcsh_dat.sv` 288 行，5 份 `SRAMTemplate_*.sv` 各 158 行，5 份 `DataSRAMBank*.sv` 各 72 行，`DCacheEccDetect.sv` 43 行，`ClockGate.sv` 16 行，`MbistClockGateCell.sv` 19 行。审阅使用三向核对方法：规格语义、源码读写者、实际导出端口/连接；只有独立消费者合同或动态证据才能关闭，不以端口形状或 RTL 现状关闭需求。

## 逐源审阅结论

### 核心数据阵列与控制

- `BankedDataArray/BankedDataArray.sv`：顶层 563 个端口（46-610 行），复位仅异步清零 32 个 `wen_reg_REG*`（5709-5778、6487-6520），其余寄存器与 SRAM 无复位。写路径在 valid 拍用 3346-3400 行捕获 wmask/data/ecc，用 4233-4246 行捕获 per-bank dup way_en/set_addr，6535-8000 行以 `write_bank_mask_reg[i] & write_valid_dup_reg_i & wen_reg_REG_i` 形成 `io_w_en`，下一上升沿提交到 SRAM。读路径 1276-1362 行计算 set hash 与 rr 冲突，1363-1404 行按 `lqIdx_flag/value` 表达式选胜者，1405-1433 行按 mask 交集形成写冲突与 slow 标志，1434-1599 及后续按 bank 产生 read_enable/readline_match，6535-6551 与 7303-7317 等按 bank0..15 使用 `set_addrs_dup`、bank16..31 使用 `set_addrs`，读地址优先级为 readline > port0 > port1 > port2。读响应在 4390-4405/4741-4744/5082-5084 行捕获窗口基址与 way，并在 9672-9696 行从共享 bank 输出组合选择；readline 响应与 ECC 在 5512-5707 行按 stall&can_go 更新保持、can_resp 捕获，9263-9540 行对 readline 编解码结果做检测。静态疑点均为候选，见下方 typed YAML；未宣称动态确认。
- `BankedDataArray/BankedDataArray.scala`：抽象基类端口（252-273 行）与 BankedDataArray 行为（690-1024 行）。确认生成 RTL 与源码存在接口差异：scala 有 `is128Req`、`readline_intend`、`readline.bits.way_en`、`write.ready`、`write_dup.ready`、`disable_ld_fast_wakeup`，而生成顶层均无；行 174 和 751 的 way_en 单 hot 断言在生成 RTL 中不存在（全文搜索无 assert/$error）。`RegisterLoadDataEcc`（308-324 行）按读 fire 捕获 bankMask/way_en 并延迟两拍输出错误脉冲，受 bank_conflict_slow 抑制；生成 RTL 的 4406-5410 行与该结构一致。冲突胜者比较源码 390-412 行为 `LqPtr` 比较，生成 1363-1398 行为 `flag1 ^ flag2 ^ (value1 > value2)`，打开 LqPtr 定义缺失的语义候选。
- `BankedDataArray/DCacheWrapper.scala`：第 1094 行按 enWPU 选择 BankedDataArray；1332-1362 行连线主写/32 份复制写/readline/3 读端口/响应/ECC 延迟/冲突信号，但 1348-1354 行引用 `readline_intend` 与 `is128Req`，与生成顶层端口不一致；1344-1350 行 readline 控制连接符合产品接口但非典型组合合同仍 open。仅作实例化与连线核对，不把 wrapper 中的常量或版本差异当作 DUT 动态证明。

### 存储宏与 MBIST/DFT

- `BankedDataArray/DataSRAMBank.sv`、`DataSRAMBank_2.sv`、`DataSRAMBank_4.sv`、`DataSRAMBank_8.sv`、`DataSRAMBank_16.sv`：均为 32x4x22-bit 的 bank 包装，实例化对应 `SRAMTemplate_246/248/250/254/262`，把 88-bit 行按 `[21:0]` 等切成 4 个 way 数据（67-70 行），写掩码按 `way_en[3:0]` 各扩展 22 bit（44-47 行），数据复制 4 份（43 行）。唯一差异是 `boreChildrenBd_bore_array` 位宽（1/2/3/4/5 bit），与 MbistPipeDCacheData 的 bank 索引位宽（0..1/2..3/4..7/8..15/16..31）对应。单端口读写仲裁与 MBIST 地址选择继承 SRAMTemplate 的候选 S-BDA-MBIST-ADDR。
- `BankedDataArray/SRAMTemplate_246.sv`、`SRAMTemplate_248.sv`、`SRAMTemplate_250.sv`、`SRAMTemplate_254.sv`、`SRAMTemplate_262.sv`：5 份文件除 `boreChildrenBd_bore_array` 位宽外结构相同。88-94 行定义 `wckEn/rckEn/finalRamWen` 与 `io_r_req_ready = ~io_w_req_valid`，95-104 行 `respReg` 仅复位 `respReg` 不初始化 `rdataReg`，138-154 行在 MBIST ack 时地址统一选 `mbistBd_addr_rd[7:0]` 而声明于 86 行的 `mbistBd_addr` 未被使用（候选 S-BDA-MBIST-ADDR）；正常路径将 `io_w_req_bits_flattened_bitmask` 与 `io_w_req_bits_data_0` 送入 array，读输出 155 行直接取 array 组合输出。MBIST 侧带（wire bypass/bp_clken/aux_ckbp/mcp_hold/ctl）中 `io_broadcast_ram_ctl` 在 DataSRAMBank 层固定为 64'h0（DataSRAMBank 54 行），其余侧带来自顶层端口并直通；功能合同未确认前不构造 MBIST 注入。
- `BankedDataArray/MbistPipeDCacheData.sv`：897 行，32 组 toSRAM 端口。414-559 行捕获 arrayReg/reqReg/allReg/wenReg/beReg/addrReg/dataInReg/renReg/addrRdReg，reset 异步清零全部内部寄存器（532-559、583-593 行）；599-607 行 ack=reqReg 且 outdata 为 32 路 selectedVec 结果 OR；608-895 行逐 bank 输出 `addrReg/addrRdReg/re/we/ack/selectedOH/array`，其中 0/1 为 1-bit、2/3 为 2-bit、4..7 为 3-bit、8..15 为 4-bit、16..31 为 5-bit，与 DataSRAMBank 实例匹配。向 SRAM 提供的写地址 `toSRAM_x_addr = addrReg` 与读地址 `toSRAM_x_addr_rd = addrRdReg` 不同名，但下游 SRAMTemplate 只用 addr_rd，形成 S-BDA-MBIST-ADDR 证据。MBIST/DFT 行为合同 open（BDA-MBIST-DFT），静态分析不把默认非激活当作功能已验证。
- `BankedDataArray/array_256x88.sv`：278 行，`Memory[0:255]` 每行 88 bit，73-253 行在 `RW0_en & RW0_wmask[i] & RW0_wmode` 下按 bit 写入，75 行 `RW0_en` 时更新读地址寄存器 `_RW0_raddr_d0`，276 行组合输出 `Memory[_RW0_raddr_d0]`；写周期也会更新读地址寄存器（配合单端口写优先，读侧采样相位需由动态场景确认）。无复位/无清零，254-275 行仅在仿真 `RANDOMIZE_MEM_INIT` 下随机初值，符合设计规格 BDA-INIT 的未初始化随机风险，不把未写行随机值当缺陷。
- `BankedDataArray/sram_array_1p256x88m1s1h0l1b_dcsh_dat.sv`：288 行，102-189 行生成 `RW0_wmode & RW0_wmask[i]`，190-286 行把 88-bit 位掩码与 `RW0_wmode & (|RW0_wmask)` 传给 array_256x88；`mbist_dft_ram_bypass/bp_clken` 顶层端口接入但内部逻辑未使用（仅透传端口），旁路/时钟门控契约需结合存储宏合同确认。未发现独立于 S-BDA-MBIST-ADDR 或 BDA-MBIST-DFT 的新可证伪功能缺陷；Memory 无复位留作 BDA-INIT。
- `BankedDataArray/ClockGate.sv`：16 行，`always_latch if (!CK) EN = TE | E; assign Q = CK & EN;` 标准低电平透明锁存时钟门控，无复位/初始化。作为存储宏时钟门控实现细节留项（规格未分类来源）；静态提示：若仿真起始时钟为高，EN 可能为 X/随机直到 CK 为低，需测试环境保证初始时钟相位或属工具 2 态初始化差异。`MbistClockGateCell.sv`：19 行，按 `mbist_req ? mbist_readen | mbist_writeen : E` 驱动 ClockGate 的 E，TE 接 `dft_cgen`；与 SRAMTemplate_*.sv 129-137 行实例连接一致，无独立候选。
- `BankedDataArray/DCacheEccDetect.sv`：43 行，10-14 行 5 路 syndrome，23-41 行 `uncorrectable_1 = ^io_encoded`、`uncorrectable_2 = ~uncorrectable_1 & |syndrome`、`correctable = io_valid & uncorrectable_1 & ~uncorrectable_2`，`errorMask` 仅在 correctable 时输出由 `_hammBadBitOH_T` 映射的 16-bit 单 bit 掩码；32-39 行的 `io_encoded[15:0] ^ io_encoded[15:0]` 恒为 0，实际输出等同 bad-bit one-hot。用独立代数模型核对生成编码器 3379-3392 行的多项式与 decoder syndrome：clean 码字 syndrome 全 0、单数据 bit 翻转 errorMask 对应该数据 bit、2 bit 翻转置 uncorrectable，未发现编码/校验多项式不一致；独立 SECDED 合同和错误注入路径仍 open，不将静态核对当作硬件验证。

## 候选清单

```yaml
kind: static_review
dut: BankedDataArray
sources:
  - path: BankedDataArray/SRAMTemplate_250.sv
    review: "已逐行审阅 158 行：88-104 行动态写/读使能与 respReg，129-137 行 MbistClockGateCell，138-154 行 array 连接。发现 MBIST ack 时 RW0_addr 固定使用 mbistBd_addr_rd[7:0]，86 行 mbistBd_addr 未被使用（候选 S-BDA-MBIST-ADDR）；正常读写掩码/地址复用与 DataSRAMBank_4 连接一致；未发现其他独立可证伪候选。"
  - path: BankedDataArray/DataSRAMBank_4.sv
    review: "已逐行审阅 72 行：35-66 行实例化 SRAMTemplate_250，43-47 行将 io_w_data 复制 4 份并按 way_en 生成 88-bit bitmask，67-70 行按 way 切片输出；bore_array 为 3 bit 与 bank 4..7 的 arrayReg[2:0] 匹配。无独立控制逻辑，继承 S-BDA-MBIST-ADDR。"
  - path: BankedDataArray/SRAMTemplate_246.sv
    review: "已逐行审阅 158 行：与 SRAMTemplate_250 同构，仅 bore_array 为 1 bit；88-94 行写优先读仲裁、95-104 行 respReg 复位及 rdataReg 无复位、143-145 行 MBIST 地址固定 addr_rd、86 行 mbistBd_addr 未用。候选 S-BDA-MBIST-ADDR 同样成立；正常路径端口与 DataSRAMBank 对应。"
  - path: BankedDataArray/ClockGate.sv
    review: "已逐行审阅 16 行：低电平透明锁存 EN 与 Q=CK&EN，无复位/初值；标准时钟门控实现细节，无独立功能候选。仅在仿真起始 CK 为高时提示 EN 初值风险，属环境初始化与 BDA-INIT 观察范围。"
  - path: BankedDataArray/MbistPipeDCacheData.sv
    review: "已逐行审阅 897 行：414-559 行寄存器与异步复位策略、599-607 行 ack/outdata OR、608-895 行 32 路 toSRAM 输出及逐 bank array 位宽。写出 addrReg 到 toSRAM_addr 与 addrRdReg 到 toSRAM_addr_rd，但下游 SRAMTemplate 只用 addr_rd（候选 S-BDA-MBIST-ADDR 的输入端证据）；selectedOH/allReg 广播逻辑未发现与规格冲突的独立缺陷；MBIST 合同 open，不动态确认。"
  - path: BankedDataArray/DCacheEccDetect.sv
    review: "已逐行审阅 43 行：10-14 行 syndrome 掩码、23-41 行 SECDED 分类及 errorMask 映射。用独立代数模型核对生成编码器 3379-3392 行：clean 码字 syndrome=0、单数据 bit 翻转 errorMask 与数据 bit 对齐、双 bit 翻转 uncorrectable；32-39 行 data^data 恒零但最终 one-hot 掩码与映射一致，不列为缺陷。独立 SECDED 合同与注入路径 open。"
  - path: BankedDataArray/DataSRAMBank_8.sv
    review: "已逐行审阅 72 行：实例化 SRAMTemplate_254，43-47 行复制写数据与 way bitmask，67-70 行按 22-bit way 切片；bore_array 为 4 bit 与 bank 8..15 的 arrayReg[3:0] 匹配。无独立候选，继承 S-BDA-MBIST-ADDR。"
  - path: BankedDataArray/DataSRAMBank_2.sv
    review: "已逐行审阅 72 行：实例化 SRAMTemplate_248，43-47 行复制写数据与 way bitmask，67-70 行按 way 切片；bore_array 为 2 bit 与 bank 2..3 的 arrayReg[1:0] 匹配。无独立候选，继承 S-BDA-MBIST-ADDR。"
  - path: BankedDataArray/MbistClockGateCell.sv
    review: "已逐行审阅 19 行：按 mbist_req 复用 E 与读写使能、TE 接 dft_cgen 后驱动 ClockGate；与 SRAMTemplate_*.sv 129-137 行连接一致，无独立候选。"
  - path: BankedDataArray/DataSRAMBank_16.sv
    review: "已逐行审阅 72 行：实例化 SRAMTemplate_262，43-47 行复制写数据与 way bitmask，67-70 行按 way 切片；bore_array 为 5 bit 与 bank 16..31 的 arrayReg[4:0] 匹配。无独立候选，继承 S-BDA-MBIST-ADDR。"
  - path: BankedDataArray/BankedDataArray.sv
    review: "已逐文件审阅 9712 行（端口 46-610、声明 612-1814、读控制 1276-1600 及后续 bank 逻辑、写控制 3346-4246、ECC 聚合 4406-5410、readline 保持/捕获 5512-5778、MBIST 与实例 8030-8366、响应/输出 9540-9710）。核对 set hash、bankBase 窗口、way 编码、write gating、冲突与 slow 时序、ECC 延迟标志与 readline 控制结构；记录候选 S-BDA-RD-SIDEEFF、S-BDA-ADDRDUP-CONFLICT、S-BDA-LQIDX-ORDER、S-BDA-RESET-STALE、S-BDA-READLINE-CTRL 与生成端口缺口 S-BDA-IF-MISMATCH。未读内部寄存器作为功能观察承诺；所有候选未动态确认。"
  - path: BankedDataArray/BankedDataArray.scala
    review: "已逐行审阅 1025 行：类定义、端口 252-273、RegisterLoadDataEcc 308-324、DataSRAMBank/写门控 163-235、冲突与选胜者 390-412/757-818、读写主逻辑 690-1024。确认与生成 RTL 的版本/端口差异（is128Req、readline_intend、readline bits.way_en、write/dup ready、disable_ld_fast_wakeup 缺失；174/751 断言未保留），以及冲突比较 LqPtr 与 RTL 表达式差异和 addr_dup 只用于 bank0..15 set 的未决语义；候选见下。"
  - path: BankedDataArray/array_256x88.sv
    review: "已逐行审阅 278 行：256x88 Memory，73-253 行按 bitmask 写，75 行 RW0_en 时捕获读地址，276 行组合输出 Memory[捕获地址]；无复位、仅 RANDOMIZE_MEM_INIT 随机初值。写周期同时更新读地址寄存器的副作用纳入 S-BDA-RD-SIDEEFF 与采样相位核对；未初始化随机属 BDA-INIT，不作为缺陷。"
  - path: BankedDataArray/DataSRAMBank.sv
    review: "已逐行审阅 72 行：实例化 SRAMTemplate_246，43-47 行复制写数据与 way bitmask，67-70 行按 22-bit way 输出；bore_array 为 1 bit 对应 bank 0..1。无独立候选，继承 S-BDA-MBIST-ADDR。"
  - path: BankedDataArray/SRAMTemplate_248.sv
    review: "已逐行审阅 158 行：与 SRAMTemplate_246 同构，唯一差异 bore_array 2 bit；88-104 行动态读写仲裁和 respReg，143-151 行 MBIST 地址使用 mbistBd_addr_rd 而 86 行 mbistBd_addr 未用。候选 S-BDA-MBIST-ADDR 同样成立。"
  - path: BankedDataArray/SRAMTemplate_262.sv
    review: "已逐行审阅 158 行：与 SRAMTemplate_246 同构，唯一差异 bore_array 5 bit；88-104 行动态仲裁、143-151 行 MBIST 地址固定 addr_rd、86 行 mbistBd_addr 未用。候选 S-BDA-MBIST-ADDR 同样成立。"
  - path: BankedDataArray/SRAMTemplate_254.sv
    review: "已逐行审阅 158 行：与 SRAMTemplate_246 同构，唯一差异 bore_array 4 bit；88-104 行动态仲裁、143-151 行 MBIST 地址固定 addr_rd、86 行 mbistBd_addr 未用。候选 S-BDA-MBIST-ADDR 同样成立。"
  - path: BankedDataArray/sram_array_1p256x88m1s1h0l1b_dcsh_dat.sv
    review: "已逐行审阅 288 行：102-189 行把 wmask 与 wmode 逐位相与，190-286 行把 88-bit bitmask 及 wmode&|wmask 接入 array_256x88；bypass/bp_clken 端口只透传未参与内部逻辑。无复位随机初值属 BDA-INIT；MBIST 合同 open。"
  - path: BankedDataArray/DCacheWrapper.scala
    review: "已逐行审阅 1943 行：1094 行 enWPU 实例选择，1328-1362 行 data_write/write_dup/readline/read 端口与响应连线，1709-1712 行写 ready dup 常量。确认 1348-1354 行依赖的 readline_intend/is128Req 以及 readline bits.way_en、write ready 等在生成顶层不存在（候选 S-BDA-IF-MISMATCH）；仅作接口与实例化核对，不把 wrapper 源码当独立行为合同。"
candidates:
- id: S-BDA-MBIST-ADDR
  source: BankedDataArray/SRAMTemplate_246.sv
  line: 143
  hypothesis: MBIST ack 有效时 SRAMTemplate 的 RW0_addr 固定选择 mbistBd_addr_rd[7:0]，86 行声明的 mbistBd_addr 从未使用；MbistPipeDCacheData
    虽分别输出 toSRAM_addr 与 toSRAM_addr_rd，但写访问也会落到 bore_addr_rd 对应槽位，若合法 MBIST 写请求的 bore_addr 与 bore_addr_rd 不同则写到错误地址。
  status: unconfirmed
  evidence: 静态核对 5 份 SRAMTemplate_*.sv 第 86、142-145 行与 MbistPipeDCacheData.sv 608-895 行：MBIST ack 路径 RW0_addr 固定选 mbistBd_addr_rd[7:0]，86
    行 mbistBd_addr 未使用，addrReg 输出未接入读地址。当前签名全量运行 results/20261225T122926Z-61d4a4b2 中 sideband 始终保持非激活（tests/test_env_selftest.py::test_env_bundle_contract_negative_controls
    核对 563 端口边界，MBIST 激励未构造）。缺 MBIST/DFT 合法端口合同（BDA-MBIST-DFT、S-MBIST-DFT-SCOPE deferred、OBS-MBIST）与独立 32x256x88 行模型；下一实验：合同确认后驱动
    bore_writeen/bore_req 且令 bore_addr 与 bore_addr_rd 取不同合法槽位，写后读回两个槽位并做 addr==addr_rd 对照。
- id: S-BDA-RD-SIDEEFF
  source: BankedDataArray/BankedDataArray.sv
  line: 1435
  hypothesis: 读使能 read_enable 与按 bank 的读地址优先级使用 io_read_x_valid（仅排除 rr_bank_conflict_oldest）而非 ready/fire，未排除 wr_bank_conflict；当上一拍写提交阻塞该端口（ready=0）但该端口
    bankMask 含未被写的 bank 时，SRAM 仍对该 bank 发起读并更新共享 bank 输出，可能影响同拍其他端口或后续未置位 bank 的保持响应。
  status: unconfirmed
  evidence: 静态确认 BankedDataArray.sv 1435-1449 的 read_enable/read_enable_1.. 由 io_read_x_valid & bankMask & ~rr_bank_conflict_oldest
    与 readline_match 组成，不含 ready/fire 且不排除 wr_bank_conflict。定向 characterization 实验 results/20261225T123739Z-5af5d529 节点 tests/test_static_candidate_probe.py::test_static_probe_blocked_read_updates_shared_bank（selftest，seed=844146，PASS）在合法低地址前态构造上一拍写
    bank0 阻塞 port0（bankMask={bank0,bank1}，set12），下一拍 port1 只选 bank0（set14）：合法读先建立共享 bank1=0x1111，阻塞拍后 port1 未选槽位变为 set12 bank1=0x1212，证明
    ready=0 读仍更新共享 bank 输出。由于 BDA-READ-HOLD/OBS-READLINE-CTRL 未定义共享 bank 保持语义，该副作用是否违约仍缺独立合同；同拍另一端口若与阻塞端口 bankMask 有交集且 set
    不同会先形成读-读冲突（败者/响应责任改变），未构造成独立数据违约。下一实验：取得 owner 确认共享 bank 保持与阻塞读使能门控合同后，定义确定期望并补同拍/后续观察比较。
- id: S-BDA-ADDRDUP-CONFLICT
  source: BankedDataArray/BankedDataArray.sv
  line: 1345
  hypothesis: 读-读与读-线冲突比较只使用由 addr 计算的 set_addrs，而 bank0..15 的实际读地址使用 addr_dup 计算的 set_addrs_dup（6548、888-891 行 Scala）；若生产者合法地让
    addr_dup 与 addr 的 set 不同，两读端口可能被判为无冲突却竞争同一共享 bank 读口，较低优先级端口的响应可能取自错误 set。
  status: unconfirmed
  evidence: 核对 BankedDataArray.sv 1276-1362 与 6545-6551、Scala 745-766 行：冲突比较只由 addr 计算 set_addrs，bank0..15 实际读地址取 addr_dup
    的 set_addrs_dup。当前全量运行 results/20261225T122926Z-61d4a4b2 中所有合法读场景均按前置合同置 addr_dup==addr（tests/test_basic_api.py::test_api_read_window_base_and_mask
    PASS、tests/test_scenario_templates.py::test_scenario_conflict_rr_detect PASS），未构造 addr_dup 与 addr 不同 set 的激励。缺 OBS-ADDR-DUP/BDA-READ-ADDRDUP
    的 addr_dup 生产者合法关系与 hashBitPairs 定义（S-READ-ADDRDUP-HALF/HASH deferred），无法区分合法可达性；下一实验：owner 提供地址函数与 addr_dup 合法域后，构造 addr
    同 set/addr_dup 不同 set 的成对读-读 bankMask 交集样本并核对 rr slow 与响应。
- id: S-BDA-LQIDX-ORDER
  source: BankedDataArray/BankedDataArray.sv
  line: 1363
  hypothesis: 读-读冲突胜者表达式使用 lqIdx_flag XOR 与 value 比较（flag1 ^ flag2 ^ (value1 > value2) 及 3 端口 INDEX 选择），与功能点文字的最老（数值最小）获胜不等价；flag
    不同或并列时可能选出与预期不同的胜者/败者 slow 标志，且 RTL 不检查 lqIdx 是否不同。
  status: unconfirmed
  evidence: 核对 BankedDataArray.sv 1363-1404、Scala 390-412/774-779：RTL 胜者表达式含 lqIdx_flag XOR 与 value 比较且不要求 lqIdx 不同，与功能点文字数值最小规则不等价。当前全量运行
    results/20261225T122926Z-61d4a4b2 的冲突场景按验证规格 S-CONFLICT-RR-TIE 约束只使用同 flag 且 value 互异样本（tests/test_scenario_templates.py::test_scenario_conflict_rr_detect
    PASS、tests/test_basic_api.py::test_api_write_commit_blocks_overlap_read PASS），未覆盖 flag 不同或并列值；缺 LqPtr 定义与并列规则（OBS-LQIDX、S-CONFLICT-RR-TIE
    deferred），不能把 RTL 结果反推为 oracle。下一实验：owner 提供 LqPtr 顺序/并列合同后，构造 flag 不同与同 lqIdx 的成对样本比较 slow 标志和胜者响应。
- id: S-BDA-RESET-STALE
  source: BankedDataArray/BankedDataArray.sv
  line: 1405
  hypothesis: wr_bank_conflict/wrl_bank_conflict 组合使用没有复位的 write_bank_mask_reg 与 write_valid_reg（3346-3767 行 always 块无 reset），却直接决定
    io_read_*_ready/io_readline_ready；复位释放后若这两个寄存器保留随机或复位前旧值，首个时钟前或未完成有效写前可能出现非预期 ready=0，掩盖合法读或错误报告冲突。
  status: unconfirmed
  evidence: 核对 BankedDataArray.sv 1405-1416、3346/3766（write_bank_mask_reg 无复位、write_valid_reg<=io_write_valid 每拍更新）、5709-5778
    与 conftest.py 54-57/env/__init__.py 235-252：当前 fixture/reset 在复位高电平 2 拍及释放后 1 拍均驱动空闲输入，使 write_valid_reg 在事务前为 0；当前全量运行
    results/20261225T122926Z-61d4a4b2 的 33 个节点（含 tests/test_basic_api.py::test_api_write_commit_blocks_overlap_read PASS）未出现复位释放后的异常
    ready=0。该证据只覆盖带空闲时钟的复位序列，未触达复位脉冲落在有效写拍后且首时钟前发读的窗口；缺 OBS-RESET/S-INIT-INFLIGHT-RESET 复位合同（在途取消/未复位寄存器初值）。下一实验：复位合同确认后构造有效写拍后无空闲时钟的异步复位释放并立即读，观察
    ready 与 slow；当前不把潜在 ready=0 写成已确认缺陷。
- id: S-BDA-READLINE-CTRL
  source: BankedDataArray/BankedDataArray.sv
  line: 5578
  hypothesis: io_readline_resp 与 io_readline_ecc 仅在 io_readline_can_resp=1 时由 r_32_* / ecc 寄存器捕获，且 dataReadlineEccDetect 的
    io_valid 恒 1（9263-9270 行）；当 can_resp=1 但无对应已接受 readline（或 can_go=0/stall=0 非典型组合）时输出捕获当前共享 bank 数据或旧保持值，可能被上层误用，合法控制序列的保持/清除义务未在合同中定义。
  status: unconfirmed
  evidence: 核对 BankedDataArray.sv 5512-5707、9263-9540、9545-9660 与 Scala 277-290/620-626：io_readline_resp/ecc 仅在 can_resp=1
    捕获、can_go 选择当前/保持值、保持寄存器仅 stall&can_go 更新，dataReadlineEccDetect io_valid 恒 1。当前全量运行 results/20261225T122926Z-61d4a4b2
    的 tests/test_basic_api.py::test_api_readline_typical_and_way、test_api_readline_rmask_partial、tests/test_scenario_templates.py::test_scenario_conflict_line_detect
    等 PASS 仅覆盖候选典型序列；未运行 can_go=0&stall=0、can_resp=1 且无配对接受 readline 等非典型组合。缺 OBS-READLINE-CTRL/OBS-READLINE-ECC 独立控制序列合同（S-LINE-CTRL-ATYPICAL
    deferred）；下一实验：owner 提供 can_go/can_resp/stall 合法序列与无配对 can_resp 含义后，按典型与边界序列分别比较捕获/保持/清除。
- id: S-BDA-IF-MISMATCH
  source: BankedDataArray/BankedDataArray.scala
  line: 253
  hypothesis: 生成 RTL 顶层端口集合与 Scala 左侧注释/DCacheWrapper 连接不一致：缺少 io_write_ready、io_write_dup_*_ready、io_is128Req、io_readline_intend、io_readline_bits_way_en、io_disable_ld_fast_wakeup
    以及功能点要求的 io_pseudo_error_* / read_error_delayed_*；集成编译或按功能点验证时这些控制/观察路径会缺失或被裁剪。
  status: unconfirmed
  evidence: 核对 BankedDataArray.sv 46-610 端口清单、BankedDataArray.scala 252-273、DCacheWrapper.scala 1344-1362 与 design 规格风险 1/2/OBS-WRITE-READY/OBS-PSEUDO/OBS-MBIST：生成顶层缺少
    io_write_ready、write_dup_ready、io_is128Req、io_readline_intend、io_readline_bits_way_en、io_disable_ld_fast_wakeup、io_pseudo_error_0_mask/valid
    与 read_error_delayed_*。当前全量运行 results/20261225T122926Z-61d4a4b2 的 tests/test_env_selftest.py::test_env_bundle_contract_negative_controls
    核对真实 DUT 绑定为 563 端口（与 PORT_SPECS 一致）且所有场景只驱动导出端口；wrapper+Scala 集成编译未运行。缺版本基线与接口合同确认（BDA-PSEUDO、S-WRITE-BACKPRESSURE out-of-domain、S-MBIST-DFT-SCOPE
    deferred）；下一实验：设计 owner 确认本 RTL 与 Scala/功能点版本关系后做 wrapper+generated RTL 集成编译和端口清单对照；确认前不伪造端口或声明缺失功能已验证。
```

## 动态验证复核记录

- S-BDA-RD-SIDEEFF：定向 characterization 实验 results/20261225T123739Z-5af5d529 / tests/test_static_candidate_probe.py::test_static_probe_blocked_read_updates_shared_bank（selftest，seed=844146，PASS）在合法低地址前态确认 ready=0 的阻塞读仍更新共享 bank 输出（port1 未选槽位由 0x1111 变为 0x1212）；因 BDA-READ-HOLD 共享 bank 保持合同 open，候选保持 unconfirmed。
- 其余候选（S-BDA-MBIST-ADDR、S-BDA-ADDRDUP-CONFLICT、S-BDA-LQIDX-ORDER、S-BDA-RESET-STALE、S-BDA-READLINE-CTRL、S-BDA-IF-MISMATCH）按静态核对与当前签名全量运行 results/20261225T122926Z-61d4a4b2 的原件复核；缺少独立合同或合法输入域，未构造非法探针，保持 unconfirmed 并记录下一实验。
- 本轮没有候选满足 rtl 分类所需的已确认 requirement 与 waveform_evidence 条件，因此未将任何候选改写为 rtl，也未生成 Bug 报告或伪造波形证据。

## 后续实验与未确认事项

1. 先按设计规格进入后续阶段搭建真实 Toffee DUT 与独立行/ECC/时序模型；对 S-BDA-MBIST-ADDR 与 MBIST/DFT 范围，等待用户或设计 owner 明确 BDA-MBIST-DFT 合法端口合同后再构造写地址与读地址不同的对照；不把默认非激活当验证通过。
2. 对 S-BDA-RD-SIDEEFF、S-BDA-ADDRDUP-CONFLICT、S-BDA-READLINE-CTRL 与 S-BDA-LQIDX-ORDER，先请求 LoadPipe/MainPipe/设计 owner 给出 addr_dup 合法域、共享 bank 保持语义、readline 控制序列与 LqPtr 定义；S-BDA-RD-SIDEEFF 的动态副作用已有 results/20261225T123739Z-5af5d529 记录，合同缺失前不将猜测写成动态确认或设计违约。
3. 对 S-BDA-LQIDX-ORDER，准备合法 lqIdx 组合的成对样本（数值最小与 RTL 表达式相反），仅作为候选对照；未获独立 LqPtr 合同前不把 RTL 结果反推为 oracle。
4. 对 S-BDA-RESET-STALE，后续动态阶段用可控 reset 序列、固定种子与端口观察 ready/响应，区分复位后未初始化寄存器的随机初值影响与真实冲突；按 BDA-INIT 合同记录 gap。
5. 对 S-BDA-IF-MISMATCH，保留当前生成顶层 563 端口清单作为观察边界；若要验证 write ready、is128Req、readline way_en 或伪错误注入，需要设计 owner 重新生成/确认 RTL 版本或提供替代合法路径，不在当前阶段伪造端口或占位结果。
