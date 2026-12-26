
# BankedDataArray 设计规格

## 1. 本次 DUT、版本与参数

- DUT 顶层：`BankedDataArray`（`rtl/banked_data_array/BankedDataArray.sv`，Picker 导出名 `BankedDataArrayDut`，DUT 键 `banked_data_array`）。
- 基线：香山 `public-9b0eeb0a5` / DefaultConfig，commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`；ucv4xs commit `e0673139cceded3643681e494429cb816cab0918`（`BankedDataArray/inputs/README.md`、`BankedDataArray/inputs/provenance.json`）。
- 资料模式：`provided`。资料、RTL 清单与 SHA-256 见 `ut_project/results/input_inventory.json`。
- 生成配置（由提供的功能点与 RTL 共同核对）：32 bank × 4 way × 16-bit 行，256 set（8-bit set 地址），2 个 16B vword / 64B line，单写端口 + 32 个 per-bank 复制写端口，3 个 load 读端口 + 1 个整线读端口，data ECC 开启。

## 2. 责任边界

本 DUT 负责 DCache 数据阵列的存储、读写与冲突/ECC 观测：

- 3 个读端口按 `bankMask` 选 bank、按 `way_en` 选 way，返回每个端口 8 个连续 bank 的 16-bit 原始数据。
- 写端口按 `wmask` 与 32 个 `write_dup` 端口逐 bank 写入，写请求下一拍提交。
- 整线读按 `rmask` 与 `way` 读出 32 个 bank 的 16-bit 行，并按 `can_go`/`stall`/`can_resp` 保持或更新输出。
- 读-读、读-线、写-读 bank 冲突的慢路径标志与 ready 行为。
- data ECC 的编码写路径、读回错误标志观测，以及 MBIST/DFT 旁路端口。

以下不在本 DUT 责任内，由上层/外部承接，不能以本 DUT PASS 代替：DCache 上层仲裁、替换、refill/writeback、TileLink 协议、SRAM 宏单元内部随机初值与物理时序、整核功能。

| 行为 ID / 语义 | 来源版本/条款 | 本层责任与输入前提 | 观察点/禁止副作用 | 上层承接 | 状态与证据 |
|---|---|---|---|---|---|
| FG-READ / 读端口选择与返回流水 | 提供合同 BDA-FP-001；RTL 读流水 | 本层读端口；合法 addr/addr_dup/way_en/bankMask | read_resp、ready；未接受读不得改变输出选择 | 上游提供地址/掩码，下游消费响应 | 待执行（BDA-RD-MAP/ADDR/WAY confirmed；BDA-READ-PIPE inferred） |
| FG-WRITE / 写存储与写后读可见性 | 提供合同 BDA-FP-002/003/004 | 本层写端口与存储；合法 wmask/dup/way/addr/data | 读回数据、ready/冲突；未使能 bank 不得被改写 | 上层替换/回写策略 | 待执行（confirmed） |
| FG-LINE / 整线读与输出保持 | 提供合同 BDA-FP-005 | 本层 readline；合法 rmask/way/can_go/stall/can_resp | readline_resp、ready、ECC 标志；保持条件下不得改变结果 | 上层 readline 调度/消费 | 待执行（confirmed；way 映射待确认） |
| FG-CONFLICT / bank 冲突与慢路径 | 提供合同 BDA-FP-006/007；RTL 冲突逻辑 | 本层冲突判定与 ready/标志；合法同拍请求 | rr/冲突慢标志、ready、响应数据；失败端口不得返回错误数据 | 上层重放失败请求 | 待执行；BDA-RR-DISCREPANCY open |
| FG-ECC / SECDED 数据往返与错误标志 | 提供合同 BDA-FP-008；RTL ECC 逻辑 | 本层 ECC 编解码与现有标志；已初始化行 | read_resp/readline_resp、correctable/uncorrectable/errorMask；不得改变原始数据 | 上层错误恢复策略 | 部分待执行；BDA-ECC-PSEUDO/FLAGS-LEGACY open，RD-FLAGS/LINE-FLAGS inferred |
| FG-MBIST / MBIST 原始行读写 | RTL boreChildrenBd_* 端口 | 本层 MBIST 旁路；合法协议/时钟门控待确认 | ack/outdata 与后续功能读回；功能与 MBIST 不应并发 | 上层 MBIST 控制器 | inferred 特征化部分执行；BDA-MBIST open |
| FG-RESET / 复位影响边界 | pending-owner-confirmation | 本层 reset 响应；复位状态合同待确认 | reset 后 ready/标志/数据与新事务；不得假定未定义终态 | 接口 owner 确认 | 未确认；BDA-RESET open |

## 3. 已核对的接口差异与待确认项

提供的功能点合同（`docs/spec/design/functional-points-banked-data-array.md`）基于旧生成接口，本次新 RTL 端口清单存在以下差异，按 `guide_doc/ut_contracts.md` 保留两侧证据，不按 RTL 自动改平：

| 项 | 提供合同 | 本次 RTL 实际端口 | 当前处置 |
|---|---|---|---|
| 伪错误注入 | `io_pseudo_error_0_mask/valid` 按 bank 异或数据（BDA-FP-008） | 端口清单无任何 `pseudo_error` 输入 | 待确认：缺新接口合同；不能把该行为记为已验证 |
| 读端口 ECC 标志 | `read_error_delayed_<port>_<j>` 每端口 8 bank | `io_read_correctable_delayed_0..2`、`io_read_uncorrectable_delayed_0..2`（每端口单标志） | 待确认：新旧映射与判定口径 |
| 整线读 ECC 标志 | `readline_error_delayed` | `io_readline_ecc_<bank>_errorMask/correctable/uncorrectable`（32 bank 逐 bank） | 待确认：输出语义与比较口径 |
| 整线读 way 选择 | `way_en` 单 hot | `io_readline_bits_way[1:0]`（2-bit 编码） | 待确认：2-bit 编码与旧单 hot 的对应关系 |
| 整线读数据输出 | `readline_resp`（旧合同未展开逐 bank 形式） | `io_readline_resp_0..31_raw_data[15:0]` 逐 bank | 待确认：32 bank 逐 bank 映射与保持语义 |
| MBIST/DFT 旁路 | 旧报告提及 MBIST 读写，无独立功能点 | `boreChildrenBd_*`、`sigFromSrams_bore_*` 端口 | 待确认：是否纳入本次功能范围及合法激励 |
| 复制写端口 | 32 个 per-bank 复制写端口 | `io_write_dup_0..31_valid/bits_way_en/bits_addr` | 与合同一致 |

设计 owner 尚未逐条签核提供的功能点（见 `docs/spec/design/README.md` 第 3 行与第 76 行）；后续设计要求对提供合同直接陈述的行为可标 `confirmed`，仅由本次 RTL 推断的行为标 `inferred`，上述冲突与未确认边界标 `open`。

## 4. 主要风险

1. 地址函数易错：bank 为 `addr[5:1]`，set 低 6 位为 `addr[11:6]` 并拼接高位 hash；返回窗口 `bankBase = bank & ~7`，`bankMask` 按绝对 bank 号索引；bank 0..15 取 `addr_dup`、16..31 取 `addr`。需用独立地址模型核对。
2. 写后读与单端口 SRAM 冲突时序：写提交拍、`ready=0` 重叠拍与下一拍可见性。
3. 整线读保持逻辑：`can_go`/`stall`/`can_resp` 组合下的输出寄存器更新与保持。
4. ECC 输出语义在新接口发生变化，且未写过的 SRAM 行内容随机，读前必须先经编码写路径初始化，否则 ECC 报错属正常检测。
5. 旧基线 PASS 与旧报告数字只作参考，不能外推到 `public-9b0eeb0a5` 新 RTL。

## 5. 覆盖目标

功能覆盖组按提供功能点划分：`bda.read`（端口、bankMask 形态、way、bankBase 区间、bank 槽位）、`bda.write`（wmask 形态、dup valid 掩码、way、bank 槽位）、`bda.line`（整线读 way、rmask 形态、can_go/stall 保持）、`bda.conflict`（rr 冲突胜者/败者、读线冲突、写读冲突）、`bda.ecc`（功能数据往返、注入/错误标志可观测性）。目标：所有在本次确认范围内定义的覆盖 bin 均被实际已比较的观察命中，不通过删 bin、降低 goal 或扩大排除取得绿色。

原生覆盖（行/分支/toggle）按当前仿真器采集并逐项审阅：必验行覆盖缺口需补测或给出独立不可达依据；分支/toggle 残差需逐类归因并保留。

## 6. 退出条件

区分两种交付：

- **报告交付（流程完成）**：输入盘点、构建、冒烟、场景用例、全量回归、覆盖审阅与中文报告均完成；所有真实 FAIL/ERROR/XFAIL/UNCERTAIN 与未确认项如实保留，规范缺失单列待确认。
- **硬件验收**：全部 active 场景在本次真实原生 DUT 上执行并以独立 oracle 比较；无未关闭的真实 FAIL 或 ERROR；必验功能覆盖目标达标且原生覆盖缺口已归因；未确认/排除范围不计入通过。未满足时结论为 INCOMPLETE，不宣称硬件通过。

## 7. 接口、时钟复位与合法输入域（环境前提）

- 时钟/复位：单时钟 `clock` 上升沿，异步高有效 `reset`。RTL 中顶层仅 `wen_reg_REG_0..31` 在 reset 时清零（`BankedDataArray.sv:5709-5778`），功能读写/冲突/ECC 寄存器位于无复位 `always @(posedge clock)`（`BankedDataArray.sv:3346-5708`）；复位合同待确认（见 BDA-RESET）。
- 功能端口方向与位宽（`BankedDataArray.sv:46-374`）：3 个读端口各含 `ready`(out)、`valid`、`way_en[3:0]`、`addr[47:0]`、`addr_dup[47:0]`、`bankMask[31:0]`、`lqIdx_flag`、`lqIdx_value[6:0]`；整线读含 `ready`、`valid`、`addr[47:0]`、`rmask[31:0]`、`way[1:0]`、`can_go`、`stall`、`can_resp`；写端口含 `valid`、`wmask[31:0]`、`data_0..31[15:0]` 与 32 个 `write_dup_i_valid/way_en[3:0]/addr[47:0]`。
- 功能观测端口：读端口 `io_read_resp_<p>_<j>_raw_data[15:0]`（p=0..2, j=0..7）、`io_read_correctable_delayed_<p>`、`io_read_uncorrectable_delayed_<p>`、`io_bank_conflict_slow_<p>`、`io_rr_bank_conflict_slow_<p>`；整线 `io_readline_resp_0..31_raw_data[15:0]`、`io_readline_ecc_<bank>_errorMask[15:0]/correctable/uncorrectable`。
- DFT/MBIST 端口：`boreChildrenBd_bore_array[4:0]`、`all`、`req`、`ack`、`writeen`、`be[87:0]`、`addr[8:0]`、`indata[87:0]`、`readen`、`addr_rd[8:0]`、`outdata[87:0]`；以及每个 bank 的 `sigFromSrams_bore_*_ram_hold/bypass/bp_clken/aux_clk/aux_ckbp/mcp_hold/cgen` 时钟门控输入。
- 合法输入假设（由 RTL/提供合同推断，待接口负责人确认）：`way_en` 为 4-bit one-hot；`bankMask`/`rmask` 按绝对 bank 号；`addr` 与 `addr_dup` 满足地址函数（bank=`addr[5:1]`，set=`{hash(addr[47:12]), addr[11:6]}` 8 bit）；bank 0..15 读地址取 `addr_dup`、16..31 取 `addr`；`lqIdx` 为 `{flag, value[6:0]}`；功能运行时 MBIST 空闲且 SRAM 时钟门控输入处于使能状态；未写过的 SRAM 行初值随机。

## 8. 观察精度与未证明项

- 新接口移除了 `io_pseudo_error_*_mask/valid`、`read_error_delayed_<port>_<j>` 与 `readline_error_delayed`，因此提供合同中“伪错误注入”和“每端口逐 bank 错误标志”的原始观察路径在本 RTL 上不存在；保留为 open，不用现有端口缩小要求。
- 新接口的 `io_read_correctable/uncorrectable_delayed_<p>` 每端口只有 1 bit，无法区分端口内 8 个 bank 各自的 ECC 结果；`io_readline_ecc_<bank>_errorMask/correctable/uncorrectable` 提供逐 bank 观察。新标志语义仅由 RTL 推断，缺少新接口合同。
- 新 RTL 的读-读冲突判定使用 `set_addrs`（来自 `addr`）而不是 bank 0..15 实际读取用的 `set_addrs_dup`，且未出现提供合同所述的 `lqIdx 不同` 条件；`lqIdx` 比较表达式为 `flag1 ^ flag2 ^ value1 > value2`，按 Verilog 优先级存在歧义。保留为待确认/静态候选，不据此改写提供合同。
- MBIST/DFT 合同仍 open，但已按实际 SRAM RTL 做显式 inferred 特征化（非合同验收）：功能端口保持 idle、`sigFromSrams_bore_*` 控制全 0；在公开 `boreChildrenBd_bore_*` 上以 `all=0`、单 `array[4:0]` 驱动 `req/writeen/readen/be/addr/addr_rd/indata`；已对 array 0..31 执行全掩码与部分/互补 `be`、同一及互补/9-bit `addr` 的写读特征化（未覆盖 `all=1` 广播与功能并发）。RTL 推断语义为：`ack=reqReg`，`addr_rd[7:0]` 为 SRAM 行地址，`be[87:0]` 与 88-bit 原始行按位一一映射，写入在 ack 对应 gated clock 沿提交；读地址在 ack 沿被 `array_256x88` 采样，`SRAMTemplate` 在下一沿捕获 `rdataReg`。按 XComm 后端时序，F0 驱动 active 后首个上升沿尚未采到该驱动，R2 捕获请求（F2 可采 `ack_capture=1`），R3 由 gated clock 访问 SRAM（F3 可采 `ack_release=0`），R4 捕获 `rdataReg`，F4 可采样 `outdata`。该特征化仅用于覆盖可达性与 RTL 一致性核对，不关闭 BDA-MBIST 或 M-MBIST-*。同一 inferred 路径已用于 ECC 单/双比特注入特征化：功能写入已知数据后经 MBIST 读取 88-bit 原始字并核对低 16 位映射，翻转数据位后经读端口 0..2 与整线读观察原始响应、correctable/uncorrectable 及逐 bank errorMask（单比特数据位翻转对应 errorMask one-hot，双比特对应 uncorrectable=1）；该结果仅为 RTL 一致性特征化，不确认 ECC 注入/标志合同，不关闭 BDA-ECC-RD-FLAGS、BDA-ECC-LINE-FLAGS 或 BDA-MBIST。

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-READ-ECC-PERBANK | 读端口逐 bank ECC 结果 | 每端口 8 bank × 每 bank 1 行检测结果 | `io_read_correctable_delayed_<p>`、`io_read_uncorrectable_delayed_<p>`（每端口各 1 bit，按 bankMask 聚合） | 提供合同要求 `read_error_delayed_<port>_<j>` 逐 bank 归属 | 留下：消费者需要逐 bank，端口仅能聚合 | 新接口合同明确单标志聚合语义，或提供逐 bank 观察点 | 接口/设计 owner（待确认） | 不能声称已按旧合同逐 bank 验证 ECC 标志；BDA-ECC-FLAGS-LEGACY 保持 open |
| OBS-PSEUDO-ERROR | 伪错误注入 | 旧接口每 bank mask/valid | 本 RTL 无 pseudo_error 输入 | 旧合同 BDA-FP-008 要求 XOR 注入 | 无端口且无合法观察路径：未验证 | 确认接口移除或给出替代注入方式并更新合同 | 接口 owner（待确认） | BDA-ECC-PSEUDO 未验证，不能用 MBIST 注入冒充旧合同已覆盖 |
| OBS-READLINE-ECC | 整线读逐 bank ECC | 32 bank × 16-bit errorMask + correctable/uncorrectable | `io_readline_ecc_<bank>_errorMask/correctable/uncorrectable` | 新接口待确认的整线读错误观测 | 端口存在，已做 inferred 单/双比特 MBIST 原始写注入特征化（32 bank，errorMask 数据位 one-hot/uncorrectable），语义/时序待合同确认 | 取得新接口 ECC 合同并确认字段定义 | 接口/设计 owner（待确认） | inferred 特征化仅用于 RTL 一致性/覆盖可达性，不关闭 BDA-ECC-LINE-FLAGS |
| OBS-MBIST-RAW | MBIST 原始行读写/错误注入 | 32 bank × 88-bit 原始行（4 way × 22-bit ECC 行） | `boreChildrenBd_bore_*`（ack/outdata）及后续功能读回 | 错误注入与 MBIST 范围待确认 | 候选观察路径，合法激励与范围未确认；已按 RTL 推断做 array 0..31 全掩码/部分/互补掩码、多地址写读及单/双比特 ECC 注入特征化（非合同验收） | 确认 MBIST 合同、时钟门控合法域与是否纳入范围 | 接口/设计 owner（待确认） | 单/双比特注入不能依赖未确认路径关闭合同；未确认前不称已验证 |
| OBS-CONFLICT-AGE | 读-读冲突年龄/胜负 | lqIdx 8-bit（flag+value）内部比较 | 仅 `io_rr_bank_conflict_slow_<p>`/`io_bank_conflict_slow_<p>` 与读回数据；无 lqIdx/胜者直出 | 合同要求最老 lqIdx 获胜且失败端口标志 | 间接观察；比较表达式优先级与条件与合同不一致待确认 | 设计 owner 确认 rr 条件与年龄比较实现 | 设计 owner（待确认） | 只能由数据/标志间接推断胜负；BDA-RR-DISCREPANCY 保持 open |
| OBS-RESET | 复位后功能状态 | 功能流水/冲突/ECC 寄存器无顶层复位 | reset 后 `ready`/冲突/ECC/输出数据与后续新事务 | 复位合同未定义 | 未定义/留下 | 接口 owner 确认复位生效沿、流水/标志终态与验证范围 | 接口 owner（待确认） | BDA-RESET 保持 open，复位后首拍不声称已验证 |

源码读写者位置：读流水/冲突/ECC 寄存器在 `BankedDataArray.sv:3346-5708`；`wen_reg_REG` 复位在 `BankedDataArray.sv:5709-5778`；读返回窗口选择在 `BankedDataArray.sv:3175-3183,L4390-L4405`；ECC 检测例化与标志寄存见 `BankedDataArray.sv:4406-L4729,L9250-L9270`；端口清单见 `BankedDataArray.sv:46-385`。

## 9. 结构化需求（requirements）

```yaml
kind: design
dut: BankedDataArray
behavior_groups:
  - id: FG-READ
    behavior: "读端口按合法地址、way 与 bankMask 选择 bank/way 并返回 8-bank 窗口数据，读请求接受后一拍更新输出，3 个读端口相互独立"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-001; rtl/banked_data_array/BankedDataArray.sv#L3175-L3183'
    responsibility: "本层 BankedDataArray 读端口；上游提供合法 addr/addr_dup/way_en/bankMask，下游消费 read_resp；未接受读保持与精确延迟待接口 owner 确认"
    requirements: [BDA-RD-MAP, BDA-RD-ADDR, BDA-RD-WAY, BDA-READ-PIPE]
  - id: FG-WRITE
    behavior: "写端口按 wmask 与 32 个 per-bank dup valid 逐 bank/way 写入 32 bank × 4 way × 16-bit 存储，写请求下一拍提交并保证写前/写后读可见性"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-002,#bda-fp-003,#bda-fp-004'
    responsibility: "本层存储写入与写后读可见性；上游提供合法 wmask/dup/way/addr/data；替换、回写与 refill 策略由上层承接"
    requirements: [BDA-WR-STORE, BDA-WR-MASK, BDA-WR-DUP, BDA-WR-ADDR, BDA-WR-VIS]
  - id: FG-LINE
    behavior: "整线读按 rmask 与 way 读取 32 个 bank 的 16-bit 行，并在 can_go/stall/can_resp 控制下更新或保持 readline_resp"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-005'
    responsibility: "本层 readline 端口；way 位宽映射与逐 bank 输出口径待确认；上层承接 readline 调度与消费"
    requirements: [BDA-LINE-RD, BDA-LINE-CTRL, BDA-LINE-IF]
  - id: FG-CONFLICT
    behavior: "读-读、读-线与写-读 bank 冲突的判定、胜者选择、慢路径标志和 ready 门控"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-006,#bda-fp-007; rtl/banked_data_array/BankedDataArray.sv#L1342-L1404'
    responsibility: "本层冲突检测与慢路径/ready 输出；rr 条件、dup set 用法与 lqIdx 比较实现待设计 owner 确认；上层承接冲突后的请求重放"
    requirements: [BDA-RR-COND, BDA-RR-AGE, BDA-RR-DISCREPANCY, BDA-RL-RD, BDA-RL-WR, BDA-WR-RD]
  - id: FG-ECC
    behavior: "功能写路径 SECDED 编解码的数据往返，以及读端口/整线读 ECC 错误标志与错误注入观测"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-008; rtl/banked_data_array/BankedDataArray.sv#L4406-L4729'
    responsibility: "本层 ECC 编解码与现有标志输出；伪错误注入端口缺失、旧逐 bank 标志映射与新标志语义待接口/设计 owner 确认；错误恢复策略由上层承接"
    requirements: [BDA-ECC-ROUNDTRIP, BDA-ECC-PSEUDO, BDA-ECC-FLAGS-LEGACY, BDA-ECC-RD-FLAGS, BDA-ECC-LINE-FLAGS]
  - id: FG-MBIST
    behavior: "MBIST/DFT 旁路按 array/all 对 32 个 bank 的 88-bit 原始行读写并返回 outdata"
    source: 'rtl/banked_data_array/BankedDataArray.sv#L375-L385'
    responsibility: "本层 MBIST 旁路端口；是否纳入范围、合法协议、时钟门控与读回时序待接口 owner 确认；已做显式 inferred array 0..31 写读及单/双比特 ECC 注入特征化（非合同验收）；MBIST 控制器由上层承接"
    requirements: [BDA-MBIST]
  - id: FG-RESET
    behavior: "reset 对功能流水、冲突/ECC 标志及复位后新事务的影响边界"
    source: pending-owner-confirmation
    responsibility: "本层 reset 响应；RTL 仅复位 wen_reg_REG，功能状态复位合同待接口 owner 确认"
    requirements: [BDA-RESET]
requirements:
  - id: BDA-RD-MAP
    statement: "读端口返回窗口固定为 8 个连续 bank：bankBase=bank(addr)&~7，read_resp_<p>_<j> 对应 bankBase+j (j=0..7) 的 16-bit 数据；bankMask 按绝对 bank 号索引，未置位 bank 的输出保持上一次读出的值。"
    precondition: "地址满足 bank=addr[5:1]；way_en 为合法 one-hot；读请求被接受且无写冲突。"
    observation: "io_read_resp_<p>_<j>_raw_data[15:0] 与 io_read_<p>_ready。"
    timing: "在读请求被接受后由读流水输出；与写/冲突的时序关系见 BDA-WR-VIS、BDA-WR-RD、BDA-RL-RD。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-001'
    basis: confirmed
  - id: BDA-RD-ADDR
    statement: "bank 0..15 的 set 地址取 io_read_<p>_bits_addr_dup，bank 16..31 取 io_read_<p>_bits_addr；同端口可同时返回不同来源的 8-bank 窗口。"
    precondition: "addr 与 addr_dup 均满足 bank=addr[5:1]、set={hash(addr[47:12]),addr[11:6]} 且指向同一逻辑请求的对应复制地址；way_en 为合法 one-hot。"
    observation: "io_read_resp_<p>_<j>_raw_data 对照独立地址/存储模型；分别改变 addr_dup 与 addr 以区分 bank 0..15 与 16..31。"
    timing: "读接受沿寄存地址选择，下一拍返回。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-001'
    basis: confirmed
  - id: BDA-RD-WAY
    statement: "way_en[3:0] 选择 4 个 way 之一，3 个读端口相互独立，可同拍读取不同 bankMask/way/set 且互不覆盖。"
    precondition: "way_en 为合法 one-hot；各端口请求合法。"
    observation: "各端口 io_read_resp_<p>_<j>_raw_data 对照独立存储模型。"
    timing: "读接受后按各端口自己的选择返回；端口间不得互相覆盖。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-001'
    basis: confirmed
  - id: BDA-READ-PIPE
    statement: "读请求在 io_read_<p>_valid && io_read_<p>_ready 的上升沿被接受，寄存 bankMask/wayMask/返回窗口与 way，下一拍输出对应 8 个 bank 数据；未被接受的读不更新输出选择。"
    precondition: "ready 未因写冲突拉低；way_en 为 one-hot；功能运行时 MBIST 空闲。"
    observation: "io_read_<p>_ready 与 io_read_resp_<p>_<j>_raw_data。"
    timing: "接受沿后一拍（由 RTL 推断）；未接受读保持上一拍结果。"
    source: 'rtl/banked_data_array/BankedDataArray.sv#L3175-L3183,L4390-L4405'
    basis: inferred
    next_action: "向接口负责人确认读响应延迟与未接受读时输出保持合同。"
  - id: BDA-WR-STORE
    statement: "32 个 bank × 4 个 way 各存储 16-bit 行且相互独立；对任意 (bank,way,set) 的写入不影响其它 bank/way/set，读回值与写入数据逐位一致。"
    precondition: "写请求通过 io_write_valid 与对应 write_dup_i_valid 对目标 bank 生效；读前目标 set/way 已初始化。"
    observation: "io_read_resp_<p>_<j>_raw_data 与 io_readline_resp_<bank>_raw_data 对照独立存储模型。"
    timing: "写提交后的读请求返回新值。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-002'
    basis: confirmed
  - id: BDA-WR-MASK
    statement: "io_write_bits_wmask[31:0] 选择本次写入的 bank 集合；wmask[b]=0 的 bank 即使其它写条件成立也不得被改写，保持原值。"
    precondition: "写请求 valid；wmask 合法；way/addr 合法。"
    observation: "读回所有 bank 的 16-bit 数据，比较 wmask=1 与 wmask=0 的 bank。"
    timing: "写提交沿后检查；未选 bank 在提交前后保持原值。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-003'
    basis: confirmed
  - id: BDA-WR-DUP
    statement: "每个 bank 的写入还需 io_write_dup_<b>_valid=1；wmask[b]=1 但 dup valid=0 时该 bank 不得被写入，保持原值。"
    precondition: "写请求 valid；wmask 与 dup valid 为合法组合；dup way/addr 合法。"
    observation: "读回各 bank 数据，比较 dup valid=0 与 1 的 bank。"
    timing: "写提交沿后检查；dup valid=0 的 bank 保持原值。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-003'
    basis: confirmed
  - id: BDA-WR-ADDR
    statement: "每个 bank 的写入 set 地址由 io_write_dup_<b>_bits_addr 给出、way 由 io_write_dup_<b>_bits_way_en 选择（one-hot）；不同 bank 可使用各自 dup 地址/way 写入不同位置。"
    precondition: "write_dup_<b>_valid=1；dup way_en 为 one-hot；dup addr 满足 set 地址函数且 set 在 0..255。"
    observation: "通过读端口/整线读按独立地址模型读回目标 set/way，并检查其它 set/way 未被改写。"
    timing: "写提交后可见；地址/way 在写请求拍由 dup 端口提供。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-003'
    basis: confirmed
  - id: BDA-WR-VIS
    statement: "写请求在下一时钟沿提交；提交前发出的读看到旧值，提交后发出的读看到新值；同拍写读按单端口 SRAM 约束由 ready/冲突处理。"
    precondition: "写与读使用合法地址/掩码；读请求在提交前或提交后按合同时刻发出。"
    observation: "io_read_resp_<p>_<j>_raw_data、io_read_<p>_ready、io_bank_conflict_slow_<p>。"
    timing: "写有效拍的下一个时钟沿提交；同拍读冲突见 BDA-WR-RD。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-004'
    basis: confirmed
  - id: BDA-LINE-RD
    statement: "readline 按 io_readline_bits_rmask 逐 bank 选择、按 io_readline_bits_way 选择同一 way，读出 32 个 bank 的 16-bit 行；io_readline_resp_0..31_raw_data 对应各 bank。"
    precondition: "readline valid；way 编码合法；rmask 合法；目标 set/way 已初始化；无写冲突使 ready=0。"
    observation: "io_readline_resp_0..31_raw_data 对照独立存储模型；io_readline_ready。"
    timing: "在 readline fire 后由输出寄存器更新，控制关系见 BDA-LINE-CTRL。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-005'
    basis: confirmed
  - id: BDA-LINE-CTRL
    statement: "readline fire 后一拍，当 can_go=1 且 can_resp=1 时把 32 个 bank 数据打入 readline_resp；can_go=0 且 stall=1 时保持上次结果不更新。"
    precondition: "readline valid 且 ready=1；way/rmask 合法；目标行已初始化。"
    observation: "io_readline_resp_0..31_raw_data 与 io_readline_can_go/stall/can_resp 控制序列。"
    timing: "fire 后一拍；can_resp 控制输出寄存器更新，can_go/stall 控制捕获与保持；旧接口单响应/单标志，新接口逐 bank 输出（待确认）。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-005'
    basis: confirmed
  - id: BDA-LINE-IF
    statement: "提供合同用单 hot `way_en` 与单一 `readline_resp` 描述整线读；本 RTL 端口为 2-bit `io_readline_bits_way` 与 32 个逐 bank `io_readline_resp_<bank>_raw_data[15:0]`，二者的编码/映射与保持口径需确认。"
    precondition: "readline 合法请求；目标 set/way 已初始化；无写冲突。"
    observation: "io_readline_bits_way[1:0] 与 io_readline_resp_0..31_raw_data。"
    timing: "RTL 中 2-bit way 在 readline fire 时寄存并用于选择 32 bank 数据；旧合同时序/单响应语义映射待确认。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-005; rtl/banked_data_array/BankedDataArray.sv#L77,L211-L242'
    basis: open
    next_action: "向接口/设计 owner 确认 io_readline_bits_way[1:0] 的编码（是否直接 way 索引）及 32 bank 逐 bank 输出与旧 readline_resp 的映射/保持语义。"
  - id: BDA-RR-COND
    statement: "两个读端口同拍、同一 div（div=0）、bankMask 有交集、set 不同且 lqIdx 不同的请求构成 rr bank conflict。"
    precondition: "两个读端口 valid 且 bankMask/set/lqIdx 满足上述条件；无写冲突。"
    observation: "io_rr_bank_conflict_slow_<p>、io_bank_conflict_slow_<p> 与 io_read_resp。"
    timing: "冲突判定当拍；下一拍标志有效。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-006'
    basis: confirmed
  - id: BDA-RR-AGE
    statement: "rr 冲突时按 lqIdx 最老（数值最小）的端口获胜；失败端口下一拍 rr_bank_conflict_slow=1 且 bank_conflict_slow=1；ready 不受 rr 冲突影响。"
    precondition: "存在 BDA-RR-COND 定义的两个读端口冲突请求。"
    observation: "io_rr_bank_conflict_slow_<p>、io_bank_conflict_slow_<p>、io_read_<p>_ready 与各端口返回数据。"
    timing: "胜者在当拍返回；失败端口标志下一拍有效；ready 当拍不变。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-006'
    basis: confirmed
  - id: BDA-RR-DISCREPANCY
    statement: "新 RTL 的读-读冲突判定未包含提供合同要求的 lqIdx 不同条件，且使用 addr 派生的 set_addrs 而非 bank 0..15 实际读取用的 set_addrs_dup；lqIdx 年龄比较表达式按 Verilog 优先级存在歧义。"
    precondition: "两读端口同拍且 bankMask 交集、set_addrs 不同。"
    observation: "io_rr_bank_conflict_slow_<p>、io_bank_conflict_slow_<p> 与 read_resp。"
    timing: "同拍判定、下一拍标志；需与 BDA-RR-COND/BDA-RR-AGE 逐项对照。"
    source: 'rtl/banked_data_array/BankedDataArray.sv#L1342-L1404'
    basis: open
    next_action: "向设计 owner 确认 rr 冲突条件（是否要求 lqIdx 不同）、dup set 用法与年龄比较实现；确认前不按新 RTL 改写 BDA-RR-COND/BDA-RR-AGE。"
  - id: BDA-RL-RD
    statement: "读端口与 readline 在相同 div、rmask 与 bankMask 有交集且 set 不同时，读端口下一拍 bank_conflict_slow=1。"
    precondition: "读端口与 readline 同拍 valid；rmask 与 bankMask 有交集且 set 不同。"
    observation: "io_bank_conflict_slow_<p>、io_read_<p>_ready、io_readline_ready 与读回数据。"
    timing: "当拍判定，下一拍 bank_conflict_slow 有效。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-007'
    basis: confirmed
  - id: BDA-RL-WR
    statement: "readline 与已寄存写请求在相同 div 且 wmask 与 rmask 有交集时，io_readline_ready=0，该拍 readline 不被接受。"
    precondition: "上一拍 io_write_valid=1 使写请求已寄存；readline valid 且 wmask 与 rmask 有交集。"
    observation: "io_readline_ready 与 readline 后续响应。"
    timing: "写有效后的下一拍 ready=0（当拍组合输出）。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-007'
    basis: confirmed
  - id: BDA-WR-RD
    statement: "写请求有效后的下一拍，与该写请求 wmask 有 bankMask 交集的读端口 io_read_<p>_ready=0，该拍读不被接受。"
    precondition: "上一拍 io_write_valid=1 且 wmask 与读端口 bankMask 有交集；读端口 valid。"
    observation: "io_read_<p>_ready 与读响应。"
    timing: "写有效后的下一拍 ready=0（当拍组合输出）。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-007'
    basis: confirmed
  - id: BDA-ECC-ROUNDTRIP
    statement: "功能写入时对每个 16-bit bank 行生成 SECDED 码；任意 bank/way 经编码写路径写入后读回的 16-bit 原始数据逐位一致，ECC 编解码不破坏数据通路。"
    precondition: "目标 set/way 通过编码写路径初始化后再读；未写过的 SRAM 行内容随机、读出报错属正常。"
    observation: "io_read_resp_<p>_<j>_raw_data 与 io_readline_resp_<bank>_raw_data。"
    timing: "编码写提交后的读返回原值。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-008'
    basis: confirmed
  - id: BDA-ECC-PSEUDO
    statement: "提供合同要求 io_pseudo_error_0_mask/valid 按 bank 异或被测数据，使读出的 read_resp 等于原值 XOR mask，并覆盖全 bank 与多种 mask 形态。"
    precondition: "功能写路径已初始化目标行；存在伪错误注入端口。"
    observation: "本 RTL 端口清单不存在 pseudo_error 输入，无法在本接口上观察该行为。"
    timing: "不适用（端口缺失）。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-008'
    basis: open
    next_action: "向接口负责人确认新接口是否移除伪错误注入或提供替代注入方式；确认前该项保持未验证。"
  - id: BDA-ECC-FLAGS-LEGACY
    statement: "提供合同要求 read_error_delayed_<port>_<j> 与 readline_error_delayed 在两拍后反映所选 bank 的 SECDED 解码结果，已编码写入的行解码无错，读结束后保持 0。"
    precondition: "经编码写路径写入目标行后读；合法地址/掩码。"
    observation: "本 RTL 无 read_error_delayed_<port>_<j> 与 readline_error_delayed；改为 io_read_correctable/uncorrectable_delayed_<p> 与 io_readline_ecc_<bank>_errorMask/correctable/uncorrectable。"
    timing: "合同要求两拍后；新接口时序由 RTL 推断，映射待确认。"
    source: 'docs/spec/design/functional-points-banked-data-array.md#bda-fp-008'
    basis: open
    next_action: "向设计 owner 确认新旧 ECC 标志映射、比较口径与延迟拍数。"
  - id: BDA-ECC-RD-FLAGS
    statement: "新 RTL 读端口对经编码写路径写入的行应报 correctable=0 且 uncorrectable=0；对原始行注入单比特错误应置 correctable=1，注入双比特错误应置 uncorrectable=1；标志按 bankMask 与 way_en 聚合。"
    precondition: "目标行已初始化；错误注入只能通过 MBIST 原始写或未初始化行产生；功能运行时不并发冲突。"
    observation: "io_read_correctable_delayed_<p>、io_read_uncorrectable_delayed_<p>（每端口 1 bit 聚合，无法逐 bank 归属）。"
    timing: "由 DCacheEccDetect 与 RTL 寄存器推断为读请求后两拍（待确认）。"
    source: 'rtl/banked_data_array/BankedDataArray.sv#L4406-L4729,L9250-L9270'
    basis: inferred
    next_action: "取得新接口 ECC 标志合同并确认错误注入方式（伪错误端口已移除）与延迟拍数。"
  - id: BDA-ECC-LINE-FLAGS
    statement: "新 RTL 整线读对经编码写路径写入的行，各 bank errorMask/correctable/uncorrectable 应为 0；对原始行单比特/双比特错误，对应 bank 的 correctable/uncorrectable 分别置位并给出 errorMask。"
    precondition: "目标行已初始化；错误注入只能通过 MBIST 原始写或未初始化行产生；readline 合法且无写冲突。"
    observation: "io_readline_ecc_<bank>_errorMask[15:0]、correctable、uncorrectable。"
    timing: "由 DCacheEccDetect 与 RTL 寄存器推断为 readline 读请求后两拍（待确认）。"
    source: 'rtl/banked_data_array/BankedDataArray.sv#L4406-L4729,L9250-L9270'
    basis: inferred
    next_action: "取得新接口 ECC 标志合同并确认错误注入方式与延迟拍数。"
  - id: BDA-MBIST
    statement: "新 RTL 暴露 boreChildrenBd_* MBIST/DFT 端口，可按 array[4:0] 选择单个 bank 或 all 广播读写 88-bit 原始行，be[87:0] 为写掩码，addr_rd[8:0] 为 SRAM 地址，readen/writeen 控制读写，outdata 返回读回数据。"
    precondition: "MBIST 合法协议与时钟门控 sigFromSrams_bore_* 设置待确认；功能与 MBIST 不应并发。inferred 特征化仅使用功能端口 idle、DFT 控制全 0、all=0 单 array 全掩码路径。"
    observation: "boreChildrenBd_bore_ack、boreChildrenBd_bore_outdata[87:0]，以及随后功能读端口/整线读的读回数据。"
    timing: "旧基线历史记录称读回需 3 拍，仅为参考；按本 RTL 与 inferred 特征化，F0 驱动 active 后首个上升沿尚未采到，R2 捕获请求（F2 可采 ack_capture=1），R3 gated clock 访问 SRAM（F3 可采 ack_release=0），R4 捕获 rdataReg，F4 可采样 outdata；仍待合同确认。"
    source: 'rtl/banked_data_array/BankedDataArray.sv#L375-L385,L1126-L1134,L8029-L8064'
    basis: open
    next_action: "确认 MBIST 是否纳入本次功能范围、合法激励协议、时钟门控设置与期望时序。"
  - id: BDA-RESET
    statement: "顶层 reset 只清零 wen_reg_REG_0..31（及子模块内部 respReg/MbistPipe 寄存器），功能读写/冲突/ECC 寄存器无顶层复位；复位后的功能状态与输出合同未定义。"
    precondition: "reset 有效与释放期间。"
    observation: "reset 后 io_read_<p>_ready、冲突/ECC 标志、输出数据与后续新事务行为。"
    timing: "异步高有效 reset；生效沿与释放后首拍行为待确认。"
    source: 'rtl/banked_data_array/BankedDataArray.sv#L3346-L3346,L5709-L5778'
    basis: open
    next_action: "向接口负责人确认 reset 期间/释放后的合法状态、是否需要清空流水与标志以及验证范围。"
checkpoints:
  - id: CK-RD-MAP
    requirement: BDA-RD-MAP
    stimulus: "经编码写路径初始化至少两个不同 8-bank 窗口（含 bankBase 非零与边界 0..7/24..31）的不同 set/way/数据；对每个端口发送合法读，bankMask 覆盖窗口内全部、部分、单 bank，再发送仅部分 bankMask 的读并改变地址。"
    observation: "在被接受读后的响应拍采样 io_read_resp_<p>_<j>_raw_data[15:0] 与 io_read_<p>_ready；同时记录请求 bank、bankMask、bankBase。"
    comparison: "按独立地址/存储模型计算 bankBase=bank&~7 与窗口内各 bank 期望 16-bit 数据；bankMask[b]=1 的位置必须等于模型值，未置位位置必须等于上一拍该位置保持值；逐 bank 逐位比较。"
    completion: "每个读端口至少覆盖完整窗口、部分掩码、单 bank 与未置位保持，所有被接受读的响应均完成比较且无额外变化。"
  - id: CK-RD-ADDR
    requirement: BDA-RD-ADDR
    stimulus: "对 bank 0..15 与 16..31 分别写入不同数据到不同 set；构造 addr 与 addr_dup 在 bank 字段一致但 set 不同/相同的合法请求，读端口读跨低/高半区窗口（如 bankBase=8 与 24）。"
    observation: "io_read_resp_<p>_<j>_raw_data 与请求 addr/addr_dup 字段。"
    comparison: "独立模型按 bank 0..15 使用 addr_dup set、bank 16..31 使用 addr set 计算期望；逐 bank 比较，验证窗口内两半区同时取自正确地址来源。"
    completion: "低半区、高半区及跨半区窗口各至少一次真实读并比较，且包含 addr 与 addr_dup 不同的样本。"
  - id: CK-RD-WAY
    requirement: BDA-RD-WAY
    stimulus: "对同一 set 的 4 个 way 写入互不相同数据；3 个读端口同拍或连续发不同 way/不同 set/不同 bankMask 的合法读。"
    observation: "各端口 io_read_resp_<p>_<j>_raw_data 与 io_read_<p>_ready。"
    comparison: "独立存储模型按每个端口的 way_en/set/bankMask 计算期望；逐端口逐 bank 比较，确认端口间无覆盖且 way 隔离。"
    completion: "覆盖全部 4 个 way 与 3 个端口并发/连续读，所有响应比较完成。"
  - id: CK-READ-PIPE
    requirement: BDA-READ-PIPE
    stimulus: "先发合法读 A 并接受，下一拍发合法读 B 或让 ready=0（写冲突/无效 valid）观察输出保持，再恢复接受读 C。"
    observation: "io_read_<p>_ready、io_read_resp_<p>_<j>_raw_data 每拍快照。"
    comparison: "按 RTL 推断时序检查：接受沿后下一拍输出 A 的期望数据；未接受读不改变输出（保持上一结果）；读 C 接受后下一拍输出 C。若接口合同确认不同延迟则更新 expected。"
    completion: "覆盖接受、未接受保持、连续接受三拍序列；时序合同未确认时标注 inferred，不将候选时序计为已确认通过。"
  - id: CK-WR-STORE
    requirement: BDA-WR-STORE
    stimulus: "对多个 (bank,way,set) 组合写入互不相同的 16-bit 数据，覆盖 32 bank 与 4 way；读回全部目标及相邻未写位置。"
    observation: "io_read_resp_<p>_<j>_raw_data、io_readline_resp_<bank>_raw_data。"
    comparison: "独立存储模型逐 (bank,way,set) 记录最后写入值；读回逐位比较，未写位置保持原值，确认无跨 bank/way/set 副作用。"
    completion: "覆盖全部 32 bank、4 way 与多个 set，写入后全部读回比较并核对未写位置。"
  - id: CK-WR-MASK
    requirement: BDA-WR-MASK
    stimulus: "先初始化全部 bank 为已知值；发送 wmask 为全 1、单 bank、非连续多 bank、全 0 的写请求，dup valid 全 1。"
    observation: "写提交后读回各 bank 的 16-bit 数据。"
    comparison: "独立模型仅对 wmask[b]=1 的 bank 更新期望；wmask=0 bank 必须保持原值；逐 bank 逐位比较。"
    completion: "覆盖全 1/单 bank/多 bank/全 0 wmask，每次写后全部目标 bank 读回比较。"
  - id: CK-WR-DUP
    requirement: BDA-WR-DUP
    stimulus: "先初始化全部 bank；发送 wmask 全 1 或部分置位，同时将部分 bank 的 write_dup_i_valid 置 0（其余为 1），再反向设置。"
    observation: "写提交后读回各 bank 的 16-bit 数据。"
    comparison: "独立模型仅对 wmask[b]=1 且 dup valid=1 的 bank 更新期望；dup valid=0 bank 必须保持原值；逐 bank 比较。"
    completion: "覆盖 wmask=1 且 dup=0 的拒绝、wmask=0 且 dup=1、以及两者均 1 的写入，全部读回比较。"
  - id: CK-WR-ADDR
    requirement: BDA-WR-ADDR
    stimulus: "为不同 bank 的 dup 端口设置不同合法 set 与不同 one-hot way（地址满足 set 函数），发送一次写；读回各 dup 目标 set/way 及相邻 set/way。"
    observation: "读端口/整线读返回的 16-bit 数据；记录每个 dup 的 addr/way_en。"
    comparison: "独立地址模型由 dup addr 计算 set、由 dup way_en 确定 way；期望数据只出现在对应 (bank,set,way)，其它位置保持原值。"
    completion: "覆盖同一写请求内不同 bank 使用不同 set/way，以及全部 4 个 way；读回比较并核对无额外改写。"
  - id: CK-WR-VIS
    requirement: BDA-WR-VIS
    stimulus: "对目标行写入旧值并提交；在写请求有效拍、提交后下一拍、再下一拍分别发读（避开或按合同处理 ready=0）；再写新值重复。"
    observation: "io_read_<p>_ready、io_read_resp_<p>_<j>_raw_data、io_bank_conflict_slow_<p> 与写请求/提交拍号。"
    comparison: "独立模型按合同提交沿判定：提交前被接受读返回旧值，提交后被接受读返回新值；同拍冲突按 BDA-WR-RD 检查 ready/标志；逐拍比较。"
    completion: "覆盖旧值读、提交拍前后读、新值读与同拍写读，记录拍号并完成比较。"
  - id: CK-LINE-RD
    requirement: BDA-LINE-RD
    stimulus: "初始化 32 bank 同一 set 的不同 way 数据；readline 发 rmask 全 1、单 bank、多 bank，way 覆盖 0..3，set 变化。"
    observation: "io_readline_resp_0..31_raw_data、io_readline_ready 与请求 rmask/way/set。"
    comparison: "独立存储模型按 rmask 与 way/set 计算 32 bank 期望；被选 bank 逐位比较，未选 bank 按合同保持/掩码语义核对（待确认）；32 bank 输出逐 bank 比较。"
    completion: "覆盖 rmask 形态与 4 个 way，至少一次全 32 bank 读回比较；未选 bank 语义未确认时标注 open。"
  - id: CK-LINE-CTRL
    requirement: BDA-LINE-CTRL
    stimulus: "连续 readline 请求并构造 can_go/can_resp/stall 序列：can_go=1&&can_resp=1 更新；can_go=0&&stall=1 保持；再恢复更新；覆盖 can_resp=0 等组合。"
    observation: "io_readline_resp_0..31_raw_data、io_readline_can_go/stall/can_resp 每拍快照与 fire 拍。"
    comparison: "按合同检查 fire 后一拍：can_go=1&&can_resp=1 时输出等于该次读的 32 bank 期望数据；can_go=0&&stall=1 时输出逐位等于上次结果；其它组合按合同（待确认）记录。"
    completion: "覆盖更新、保持、恢复及控制组合，逐拍比较并记录输出变化；未定义组合保持 open。"
  - id: CK-RR-COND
    requirement: BDA-RR-COND
    stimulus: "两读端口同拍发请求，覆盖 bankMask 相交/不相交、set 相同/不同、lqIdx 相同/不同、div=0；按合同条件成对变化。"
    observation: "io_rr_bank_conflict_slow_<p>、io_bank_conflict_slow_<p> 与 io_read_resp。"
    comparison: "独立合同模型按条件（同拍、bankMask 交集、set 不同、lqIdx 不同）预测是否 rr 冲突；比较下一拍标志。RTL 与合同差异样本单列，不按 RTL 改期望。"
    completion: "覆盖每个条件的真/假边界与至少一个正例；冲突标志比较完成；RTL 差异记录为待确认。"
  - id: CK-RR-AGE
    requirement: BDA-RR-AGE
    stimulus: "构造满足 BDA-RR-COND 的两端口冲突，交换两端口 lqIdx 大小（含 lqIdx_flag/value 边界），并检查 ready。"
    observation: "io_rr_bank_conflict_slow_<p>、io_bank_conflict_slow_<p>、io_read_<p>_ready 与各端口读回数据。"
    comparison: "独立模型按 lqIdx 最老（数值最小）预测胜者；胜者数据正确返回，失败端口下一拍 rr_bank_conflict_slow=1 且 bank_conflict_slow=1，失败端口 ready 当拍不变；交换后胜负反转。"
    completion: "至少两组成对交换样本，覆盖失败端口与胜者端口，比较标志/ready/数据；若 lqIdx 语义未确认则标注 open。"
  - id: CK-RR-DISCREPANCY
    requirement: BDA-RR-DISCREPANCY
    stimulus: "合同确认前，按 RTL 观察构造 bankMask 交集、set_addrs 相同/不同、set_addrs_dup 不同、lqIdx 相同/不同与 lqIdx flag/value 组合的成对读请求。"
    observation: "io_rr_bank_conflict_slow_<p>、io_bank_conflict_slow_<p>、io_read_resp 与请求字段。"
    comparison: "仅作有界诊断对照：并排记录提供合同预测与 RTL 实际；不以 RTL 行为作为 expected，不将差异判为通过；待设计 owner 确认后转为正式比较。"
    completion: "覆盖 lqIdx 相同/不同与 dup set 差异样本并归档证据；确认前保持 open，不计入硬件通过。"
  - id: CK-RL-RD
    requirement: BDA-RL-RD
    stimulus: "读端口与 readline 同拍合法请求，覆盖 rmask/bankMask 相交/不相交、set 相同/不同、div=0；读端口 valid 与 readline valid 组合。"
    observation: "io_bank_conflict_slow_<p>、io_read_<p>_ready、io_readline_ready、read_resp/readline_resp。"
    comparison: "独立合同模型：同拍、rmask 与 bankMask 有交集且 set 不同时，读端口下一拍 bank_conflict_slow=1；否则为 0；同时核对 ready 与数据不受该标志错误影响。"
    completion: "覆盖相交/不相交与 set 同/异边界，下一拍标志逐项比较。"
  - id: CK-RL-WR
    requirement: BDA-RL-WR
    stimulus: "先发合法写请求使下一拍写已寄存；同拍/下一拍发 readline，覆盖 wmask 与 rmask 相交/不相交、div=0、写请求有效/无效。"
    observation: "io_readline_ready、io_readline_resp、io_write_valid/wmask 与拍号。"
    comparison: "独立模型：写有效后的下一拍若 wmask 与 rmask 有交集则 readline_ready=0（该拍不被接受），无交集则 ready=1；检查未接受拍不产生新响应。"
    completion: "覆盖相交/不相交与写有效/无效，逐拍比较 ready 与 readline 响应。"
  - id: CK-WR-RD
    requirement: BDA-WR-RD
    stimulus: "先发合法写请求（wmask 覆盖目标 bank）；下一拍对重叠/不重叠 bankMask 发读端口 valid 请求，并覆盖写有效/无效与 wmask=0。"
    observation: "io_read_<p>_ready、io_read_resp_<p>_<j>_raw_data、io_write_valid/wmask 与拍号。"
    comparison: "独立模型：写有效后的下一拍，若读端口 valid 且 bankMask 与 wmask 有交集则 ready=0；无交集或写无效则 ready=1；ready=0 拍不更新读响应；检查后续恢复。"
    completion: "覆盖重叠/不重叠、写有效/无效、wmask=0，逐拍比较 ready 与响应保持。"
  - id: CK-LINE-IF
    requirement: BDA-LINE-IF
    stimulus: "合同确认后，对 4 个 way 分别写入可区分数据，用 io_readline_bits_way[1:0] 遍历合法编码并保持 rmask 不变，逐拍采样 32 bank 响应；同时记录与旧单 hot way_en/单响应合同的映射假设。"
    observation: "io_readline_bits_way[1:0]、io_readline_resp_0..31_raw_data[15:0]、io_readline_ready 与请求拍号。"
    comparison: "按确认后的 2-bit way 编码与逐 bank 输出映射建立独立模型，逐 bank 比较；确认前仅记录端口映射差异，不按 RTL 反推旧合同 expected。"
    completion: "确认编码/映射前保持 open，不计通过；确认后补齐 4 way 遍历、逐 bank 数据比较与保持语义检查。"
  - id: CK-ECC-ROUNDTRIP
    requirement: BDA-ECC-ROUNDTRIP
    stimulus: "经编码写路径向不同 bank/way/set 写入多种 16-bit 模式（全 0/全 1/交替/单 bit 随机），再通过读端口与 readline 读回。"
    observation: "io_read_resp_<p>_<j>_raw_data、io_readline_resp_<bank>_raw_data。"
    comparison: "独立存储模型保存写入的原始 16-bit 值，读回逐位比较；核对读写过程中 ECC 不改变数据（不把未初始化行的随机值纳入）。"
    completion: "覆盖数据模式与 bank/way 分布，所有写入行经读端口/readline 读回比较；仅比较已初始化行。"
  - id: CK-ECC-PSEUDO
    requirement: BDA-ECC-PSEUDO
    stimulus: "合同要求先初始化目标行并驱动 io_pseudo_error_0_mask/valid；本 RTL 无该端口，当前无法施加合法刺激（待确认替代注入方式）。"
    observation: "本 RTL 端口清单无 io_pseudo_error_*；记录缺失端口，不以其它信号伪造。"
    comparison: "缺少独立可观察注入路径与合同映射，当前无法建立比较；待接口 owner 确认后定义 expected（原值 XOR mask）与观察点。"
    completion: "确认前保持 open，不执行、不计通过；确认后补齐注入/观察/比较。"
  - id: CK-ECC-FLAGS-LEGACY
    requirement: BDA-ECC-FLAGS-LEGACY
    stimulus: "合同要求经编码写路径写入后读，并观察两拍后的 read_error_delayed_<port>_<j>/readline_error_delayed；本 RTL 无这些端口，改用现有 correctable/uncorrectable/errorMask 做映射诊断。"
    observation: "本 RTL 无旧端口；记录 io_read_correctable/uncorrectable_delayed_<p> 与 io_readline_ecc_<bank>_* 作为候选映射，逐拍采样。"
    comparison: "新旧端口名、宽度与逐 bank/聚合语义不同，不能用新端口直接断言旧合同通过；待设计 owner 确认映射、拍数与比较口径后再建立正式比较。"
    completion: "确认前保持 open；仅可记录诊断证据，不计入旧合同通过。"
  - id: CK-ECC-RD-FLAGS
    requirement: BDA-ECC-RD-FLAGS
    stimulus: "经编码写路径初始化目标行后读；尝试通过未初始化行或（若确认合法）MBIST 原始写注入单比特/双比特错误；覆盖 bankMask/way_en 掩码组合。"
    observation: "io_read_correctable_delayed_<p>、io_read_uncorrectable_delayed_<p> 与读请求拍号、bankMask/way_en。"
    comparison: "按 RTL/DCacheEccDetect 推断：干净行两标志为 0；单比特错误 correctable=1、uncorrectable=0；双比特错误 uncorrectable=1；按 bankMask&way_en 聚合核对。错误注入方式与时序未确认前标注 inferred。"
    completion: "至少覆盖干净行与可合法注入的错误行；若无法合法注入则保持未完成并记录缺口。"
  - id: CK-ECC-LINE-FLAGS
    requirement: BDA-ECC-LINE-FLAGS
    stimulus: "经编码写路径初始化 32 bank 目标行后 readline 读；尝试通过未初始化行或确认合法的 MBIST 原始写注入单/双比特错误；覆盖 rmask/way。"
    observation: "io_readline_ecc_<bank>_errorMask[15:0]、correctable、uncorrectable 与 readline 请求拍号。"
    comparison: "按推断：干净行各 bank 标志为 0；单比特错误对应 bank correctable=1 并给 errorMask；双比特 uncorrectable=1；逐 bank 比较。语义/时序未确认前标注 inferred。"
    completion: "覆盖干净行与可合法注入错误行；若注入路径未确认则保留缺口。"
  - id: CK-MBIST
    requirement: BDA-MBIST
    stimulus: "待确认合法协议与时钟门控后，按 array 选择单 bank 或 all、writeen/readen、be 掩码、addr_rd 地址驱动 MBIST 原始行读写；先确认功能与 MBIST 不并发。"
    observation: "boreChildrenBd_bore_ack、boreChildrenBd_bore_outdata[87:0] 与随后功能读端口/整线读回。"
    comparison: "按确认后的 MBIST 合同检查写掩码/地址/读回 88-bit 原始行与 ack 时序；当前仅记录候选观察，不以旧基线 3 拍历史记录作 oracle。"
    completion: "协议/范围未确认前保持 open；确认后补齐合法激励、读回比较与完成义务。"
  - id: CK-RESET
    requirement: BDA-RESET
    stimulus: "在无在途事务与有在途读写/标志状态两种前态下施加异步 reset 并释放，随后发合法新事务；覆盖 reset 期间输入保持。"
    observation: "reset 前后 io_read_<p>_ready、冲突/ECC 标志、输出数据与释放后新事务响应。"
    comparison: "复位合同未定义；当前仅记录 RTL 仅清 wen_reg_REG 的观察，不把复位后输出 0/随机当作正确。待接口 owner 确认生效沿、流水/标志终态后定义 expected。"
    completion: "确认前保持 open，不计通过；确认后补齐两种前态与释放后新事务比较。"
```

### 提供合同功能点与本次 FC 映射

| 提供合同 FP | 本次 FC（requirements） | 说明 |
|---|---|---|
| BDA-FP-001 | BDA-RD-MAP、BDA-RD-ADDR、BDA-RD-WAY | 按窗口/地址来源/way 与端口独立性拆分；流水延迟另由 BDA-READ-PIPE inferred 补充 |
| BDA-FP-002 | BDA-WR-STORE | 存储独立性与数据逐位一致 |
| BDA-FP-003 | BDA-WR-MASK、BDA-WR-DUP、BDA-WR-ADDR | 按 wmask、dup valid、dup 地址/way 三个可独立判定承诺拆分 |
| BDA-FP-004 | BDA-WR-VIS、BDA-WR-RD | 写提交/可见性与写后下一拍读 ready 冲突分开 |
| BDA-FP-005 | BDA-LINE-RD、BDA-LINE-CTRL、BDA-LINE-IF | 整线读数据选择与 can_go/stall/can_resp 控制分开；2-bit way/逐 bank 输出与旧合同接口映射另列 open |
| BDA-FP-006 | BDA-RR-COND、BDA-RR-AGE | 冲突条件与年龄胜负/标志/ready 分开；RTL 差异另列 BDA-RR-DISCREPANCY open |
| BDA-FP-007 | BDA-RL-RD、BDA-RL-WR、BDA-WR-RD | 读-线、线-写、写-读三种冲突分别判定 |
| BDA-FP-008 | BDA-ECC-ROUNDTRIP、BDA-ECC-PSEUDO、BDA-ECC-FLAGS-LEGACY、BDA-ECC-RD-FLAGS、BDA-ECC-LINE-FLAGS | 数据往返 confirmed；伪注入/旧标志 open；新读端口/整线标志 inferred |
| 无（新 RTL 端口） | BDA-MBIST、BDA-RESET | 新接口旁路与复位边界，均 open |

## 10. 规格复核记录（3.4.2）

### 核对范围

- 逐条对照原始依据 `functional-points-banked-data-array.md`（BDA-FP-001..008）、`design/README.md` 模块/接口/覆盖组说明、`verification/README.md` 行为与环境约束、`testbench/README.md` 边界、历史证据 `banked-data-array-20261024.md`（仅作参考）与 `BankedDataArray.sv` 端口清单。
- 核对 7 个行为分组、全部 `requirements` 与 `checkpoints` 的编号、引用、`source`、`basis`、`precondition/observation/timing` 与 `stimulus/observation/comparison/completion` 是否逐条讲同一件事；核对 `BankedDataArray-line-map.md` 中多承诺行与忽略项的 CK 指向。

### 实际修正

- 在 §3 接口差异表补充“整线读 way 选择（旧 `way_en` 单 hot vs 新 `io_readline_bits_way[1:0]`）”与“整线读数据输出（旧单 `readline_resp` vs 新 32 bank 逐 bank `io_readline_resp_0..31_raw_data[15:0]`）”两行，均标待确认。
- 新增 open 要求 `BDA-LINE-IF` 及对应检查点 `CK-LINE-IF`，纳入 `FG-LINE` 与 `BDA-FP-005` 映射；明确确认前只记录端口映射差异、不按 RTL 反推旧合同 expected。
- 同步更新 §9 FP→FC 映射表与 line-map 的 FP-005 说明。

### 待确认项（保持 open，不计通过）

- `BDA-LINE-IF`：`io_readline_bits_way[1:0]` 编码及 32 bank 响应与旧 `readline_resp` 映射/保持语义。
- `BDA-RR-DISCREPANCY`：rr 冲突条件缺 lqIdx 不等式及 lqIdx 年龄比较表达式优先级歧义。
- `BDA-ECC-PSEUDO`：无伪错误注入端口，替代注入方式未确认。
- `BDA-ECC-FLAGS-LEGACY`：旧 `read_error_delayed_<port>_<j>`/`readline_error_delayed` 与现有标志映射、拍数未确认。
- `BDA-ECC-RD-FLAGS`、`BDA-ECC-LINE-FLAGS`：新 ECC 标志语义/时序与合法错误注入路径未确认（当前 inferred）。
- `BDA-MBIST`：MBIST 范围、协议、时钟门控与读回时延未确认。
- `BDA-RESET`：复位生效沿与流水/标志终态合同未确认；RTL 仅清 `wen_reg_REG` 的观察已记录。
- `BDA-READ-PIPE`：读响应精确延迟拍数为 RTL 推断，待确认。
