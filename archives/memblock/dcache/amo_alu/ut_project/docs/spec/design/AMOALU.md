
# AMOALU 设计规格

## 范围与来源

本次 DUT 是工作区 `AMOALU/AMOALU.sv` 中的生成模块 `AMOALU`，对应 Chisel 源码
`AMOALU/AMOALU.scala` 的 `xiangshan.cache.AMOALU(operandBits)`。输入盘点由
`UTProject(action="inspect")` 与 `UTProject(action="scaffold")` 完成，结果保存在
`ut_project/results/input_inventory.json`（不覆盖已有文件）：`document_mode: derive`、
`documents: {}`，RTL 输入仅 `AMOALU/AMOALU.scala` 与 `AMOALU/AMOALU.sv`，工程入口为
`ut_project/env/__init__.py` 与 `ut_project/tests`，testbench 名 `amoalu`。

工作区提供的 `AMOALU/design__README.md` 与 `AMOALU/verification__README.md` 是 DCache
项目的工程文档，没有给出 AMOALU 的命令编码、字节掩码语义、合法输入域或独立 oracle 条款。
因此本文件中所有行为条目只能由 Chisel 源码与生成 RTL 推断，`basis` 一律为 `inferred`
或 `open`，不能作为独立正确性证明；需要用户提供 AMOALU 独立规格或上游
`MemoryOpConstants` 与生产者合同后再确认。本阶段只完成输入准备与范围约定，不编写全量
用例，也不声称已验证或已通过。

| 资料 | 用途与已核对内容 |
|---|---|
| `ut_project/results/input_inventory.json` | 记录 DUT=AMOALU、rtl 指纹、environment/tests/design_spec/verification_spec 路径 |
| `AMOALU/AMOALU.scala` | Chisel 行为来源（baseline RTL 生成源，非独立规格） |
| `AMOALU/AMOALU.sv` | 实际被构建的生成 RTL；CIRCT firtool-1.162.0-param 生成 |
| `AMOALU/filelist.f` | 仅列出 `AMOALU.sv`，无额外头文件/源文件 |
| `AMOALU/design__README.md`、`AMOALU/verification__README.md` | DCache 级设计/验证入口，未覆盖 AMOALU 行为；不构成确认依据 |

## 参数、版本与导出接口

| 项 | 值 | 依据状态 |
|---|---|---|
| 顶层/模块名 | `AMOALU` | `AMOALU.sv#L2`（inferred） |
| Chisel 参数 `operandBits` | 64（推断：端口位宽与 widths=[8,16,32,64]） | inferred；约束 `>=32` 且 2 的幂（`AMOALU.scala#L29`） |
| `mask` | 输入 8 位，每个 bit 对应一个 8 位字节通道 | inferred |
| `cmd` | 输入 5 位；RTL 使用 5'h8..5'hF，推断 `M_SZ=5` | inferred，编码待独立资料确认 |
| `lhs` / `rhs` | 输入各 64 位 | inferred |
| `out` | 输出 64 位；`out_unmasked` 未在生成模块导出 | inferred；见 O-UNMASKED |
| 时钟/复位 | 无时钟、无复位、无 valid/ready；纯组合逻辑 | inferred |
| 源码指纹 | `AMOALU/AMOALU.sv` sha256 `b5ae7e99cc6a1f26ccc41978e982720c759e11b231fd3455a14e8c2672e9b157`；`AMOALU/AMOALU.scala` sha256 `21b1b1f8f4d319c444041163a61b40bc90c2f6e9d075e0a3d69abff1833e10fe` | 来自 input_inventory |
| 生成器 | CIRCT firtool-1.162.0-param | `AMOALU.sv#L1` |

当前生成 RTL 的命令码（由 RTL 使用值反推）：0x8=ADD、0x9=XOR、0xA=OR、0xB=AND、
0xC=MIN(signed)、0xD=MAX(signed)、0xE=MINU、0xF=MAXU；0x0-0x7 落入默认 minmax 分支并
等价返回 rhs（再套掩码）。其余 5'h10-5'h1F 在 RTL 中同样落入默认 minmax 分支并返回 rhs
（再套掩码），但规格未将其归入已定义命令或 0x0-0x7 默认域，保持未分类/open（O-CMD-ENC）。
该编码不是独立确认的 `MemoryOpConstants` 定义，保持 inferred。

## 端口核对、时序与上下游责任

对 `AMOALU/AMOALU.sv` 端口清单与 `AMOALU/AMOALU.scala` 的 IO 声明三向核对，结果如下
（端口形状只说明可驱动/可观察面，不作为独立语义依据）：

| 端口 | 方向 | 位宽 | 源码/生成 RTL 位置与用途 | 语义状态 |
|---|---|---|---|---|
| `io_mask` | input | 8 | `AMOALU.sv#L3`；`byteCount` 计算 `#L10-L16`、`wmask` `#L27-L35`、窄 lane 选择 `#L59-L100` | 位宽来自 RTL 形状；合法 mask 域 inferred/open（O-MASK-DOMAIN） |
| `io_cmd` | input | 5 | `AMOALU.sv#L4`；命令译码 `#L17-L22`、分支 `#L38,L57-L58,L109-L110` | 推断 `M_SZ=5`，编码 inferred（O-CMD-ENC） |
| `io_lhs` | input | 64 | `AMOALU.sv#L5`；参与运算与未掩码字节回填 `#L41-L112` | 推断 `operandBits=64`（inferred） |
| `io_rhs` | input | 64 | `AMOALU.sv#L6`；参与运算与默认/选择结果 `#L41-L112` | 推断 `operandBits=64`（inferred） |
| `io_out` | output | 64 | `AMOALU.sv#L7,L36-L112`；`wmask & result | ~wmask & lhs` | 唯一导出输出；由当前输入组合决定 |
| `out_unmasked` | Chisel 内部输出声明 | 64 | `AMOALU.scala#L40,L119`；生成模块未导出 | open，见 A-UNMASKED / O-UNMASKED |

**时序与协议**：本模块为纯组合逻辑，无时钟、无复位、无 `valid`/`ready` 握手、无背压或
取消边界；`io_out` 只依赖同拍 `io_mask`/`io_cmd`/`io_lhs`/`io_rhs`，无状态保持与跨拍
延迟义务。因此不为时钟沿、复位行为、握手保持或最终完成追加不存在的义务；观察点统一
取同一组合输入下的端口快照。

**上下游责任**（工作区未提供上游生产者或下游消费者源码，以下为 inferred/open）：

| 角色 | 责任 | 当前状态与下一步 |
|---|---|---|
| 上游生产者 | 产生 `io_mask`/`io_cmd`/`io_lhs`/`io_rhs`，包括 `MemoryOpConstants` 命令编码、字节对齐、合法 mask 集合与互斥/许可 | open；缺生产者合同，next_action 请用户提供 DCache 原子流水与 `MemoryOpConstants` 定义 |
| 本层 AMOALU | 组合执行 ADD/LOGIC/MIN/MAX 与字节掩码合并，输出 `io_out` | inferred；仅从 Chisel/RTL 推断，待独立规格确认 |
| 下游消费者 | 使用 `io_out` 完成写回/合并；是否需要 `out_unmasked` 未知 | open；next_action 请上层确认 `out_unmasked` 归属及 `io_out` 消费语义 |

## 观察点精度与未证明字段

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-OUT | `io_out` 字节掩码结果 | 64 | `io_out[63:0]` | 推断需 64 位写回数据 | 可直接观察，但需独立 oracle | 提供独立规格/模型后确认语义 | 本层 + 上层规格 | 当前仅能按 inferred 模型比较，不构成独立正确性证明 |
| OBS-UNMASKED | `out_unmasked` 未掩码结果 | 64 | 无（`AMOALU.sv` 未导出） | 未知；Chisel 声明但无消费者合同 | 未证明，保留为缺口 | 消费者确认不需要该字段，或重新导出后补测 | 上层消费者/设计 owner | 不得算作已证明，不按现有端口缩小要求 |
| OBS-CMD | 命令编码语义 | 5 位编码，`M_SZ=5` | `io_cmd[4:0]` | 上游按 `MemoryOpConstants` 驱动 | 端口可观察但编码未确认 | 提供 `MemoryOpConstants` 独立定义 | 上游/设计 owner | 所有命令类要求保持 inferred |
| OBS-MASK | 合法 mask 域与 lane 选择 | 8 位字节掩码 | `io_mask[7:0]` | 上游负责对齐与合法模式 | 端口可观察但合法域未确认 | 提供生产者合同与合法 mask 集合 | 上游 | 非连续/未对齐 mask 的隐式零路径保持 open |
| OBS-PARAM | `operandBits`/`M_SZ` 参数实例 | `operandBits=64`, `M_SZ=5` | 由端口位宽推断 | 实例化配置 | inferred | 提供参数化/实例化配置确认 | 设计 owner | 其他 `operandBits` 实例未覆盖 |

## 责任边界

| 行为族 | 来源与本层责任 | 关联要求 | 出域 / 未证明 / 承接 |
|---|---|---|---|
| 接口与输出掩码 | `AMOALU.sv#L2-L8`、`#L27-L36`；本层保证组合输出与按字节掩码合并 | A-IFACE, A-MASK | 字节掩码生成、原子对齐与合法模式由上游生产者决定 |
| 加法 | `AMOALU.sv#L23-L56`；本层验证 cmd=0x8 的窄 lane/宽加法及进位切断 | A-ADD-NARROW, A-ADD-WIDE, A-ADD-ODD | 上游仅发合法 mask/cmd 的假设待确认 |
| 按位逻辑 | `AMOALU.sv#L57-L58`；本层验证 cmd=0x9/0xA/0xB | A-LOGIC-AND, A-LOGIC-XOR, A-LOGIC-OR | 命令编码来源待确认 |
| 比较与最小最大 | `AMOALU.sv#L59-L108`；本层验证 cmd=0xC..0xF 的窄/宽比较、符号与 min/max 选择 | A-CMP-NARROW, A-CMP-WIDE, A-CMP-ODD | 32/64 位宽选择依据、合法 mask 域待确认 |
| 未定义命令回退 | `AMOALU.sv#L100-L112`；可观察默认路径返回 rhs | A-CMD-DEFAULT | 0x0-0x7 是否合法输入未知，不能当作正常功能承诺 |
| 未掩码输出 | `AMOALU.scala#L40,L119` 声明 `out_unmasked`，生成 RTL 未导出 | A-UNMASKED | 本层端口不可观察；是否由消费者承接或需重新导出待确认 |

本层不负责：命令/掩码产生（DCache 原子流水上游）、原子操作合法性检查、内存对齐/异常、
写回合并与下游选择、时序握手与复位（本模块无这些端口）。`out_unmasked` 的行为不能在
当前 DUT 边界观察，属于未证明范围，不能以 `AMOALU.scala` 的实现代替硬件验证。

## 主要风险与未决项

- **O-CMD-ENC**：`M_SZ` 与 8 个 `M_XA_*` 编码仅从 RTL 常量反推。缺独立
  `MemoryOpConstants`/AMOALU 规格；下一步请用户提供上游定义或设计 owner 确认。
- **O-MASK-DOMAIN**：合法 mask 模式未定义。RTL 的窄 lane 选择使用
  `mask[lane*bytes]`（如 16 位 lane 仅看 mask[0]/mask[2]/mask[4]/mask[6]），宽比较
  在 RTL 中只由 `mask[4]` 决定（Chisel `PriorityMux` 的 `mask[2]` 条件被低 32 位默认分支吸收，生成 RTL 未使用），宽加法进位切断使用 `mask[3]`；非连续/未对齐 mask 会
  命中隐式零路径（如 ADD popcount=3 输出掩码字节为 0）。缺生产者合同；下一步请用户确认
  合法 mask 集合及这些隐式路径是否属于要求。
- **O-WIDE-CMP**：宽比较在 `mask[4]=1` 时比较完整 64 位，否则比较低 32 位；高半
  32 位原子（mask 0xF0）与通用语义可能不一致。缺独立合同；下一步请设计 owner 确认。
- **O-UNMASKED**：Chisel 声明 `out_unmasked`，生成端口只有 `io_out`；是否消费者需要
  该字段、是否应由上层承接或重新导出待确认。
- **O-DOC**：现有设计/验证 README 属于 DCache，不是 AMOALU 独立要求；补独立资料后应
  重启确认 `confirmed` 条目，当前不能把 inferred 行为升级为签核要求。
- **O-ACCEPTANCE**：验收口径需区分“要求硬件通过”与“允许披露未完成范围的报告交付”；
  本轮按 full configured scope 完成 UT 与报告，能关闭的项必须关闭，未确认项不得以报告
  披露伪装成硬件通过；请在阶段确认是否另有硬件签核要求。

## 覆盖目标

- 功能覆盖：后续覆盖阶段需为已识别的 8 个命令码 × mask popcount 类别（0、1、2、3、
  >=4）× 字节/半字 lane 选择 × 进位与符号边界 × min/max 结果域建立语义 bin，并由
  真实比较成功的样本采样；所有 active 场景必须有独立 expected 和完成义务。open/出域
  项单列，不进入“已通过”计数。
- 原生行覆盖：运行时 `ut_line_coverage=true`；退出前对当前签名运行的
  `CoverageInfo` 行计数零点逐项审阅（按 `guide_doc/ut_coverage.md`），必验缺口补合法
  激励或按独立依据结案，不通过删 bin、降 goal 或扩大排除取得绿色。
- 当前阶段不预先设定未经确认的数值豁免；目标在覆盖阶段固化，但不得低于已声明规则。

## 退出约定

- **要求硬件通过（hardware verdict PASS）**：全部 active 场景在真实 native 构建上执行，
  通过独立 oracle 比较与完成义务，无未归因 FAIL；功能覆盖目标达成；当前签名运行的
  line coverage 无未关闭必验零点；所有 `open` 项有独立依据关闭或不阻塞该项结论。
- **允许披露未完成范围的报告交付**：当独立资料缺口（O-CMD-ENC、O-MASK-DOMAIN、
  O-WIDE-CMP、O-UNMASKED、O-DOC）或合法域无法达到的覆盖项仍未关闭时，可交付附有
  残余清单与关闭条件的验证报告/INCOMPLETE；必须在报告中逐项区分 reached、checked、
  独立 oracle 与未证明范围，不得写成整个 AMOALU 已通过或硬件签核。
- 本阶段仅完成输入盘点、工程骨架与设计范围约定；后续以本文件为唯一设计合同入口，
  行为分组与场景由后续阶段补全。关键口径（是否要求硬件通过 vs 披露式报告交付）
  未明确，已登记 O-ACCEPTANCE，请用户确认。

```yaml
kind: design
dut: AMOALU
behavior_groups:
  - id: G-IFACE
    behavior: "64 位操作数、8 位字节掩码、5 位命令的组合字节掩码 ALU，输出按字节掩码与 lhs 合并"
    source: "AMOALU/AMOALU.sv#L2-L8,L27-L37,L112"
    responsibility: "本层 AMOALU 的组合接口与输出掩码；输入合法性与上游生成不属于本层"
    requirements: [A-IFACE, A-MASK]
  - id: G-ADD
    behavior: "加法命令的窄 8/16 位 lane 加法、宽加法 bit31 进位分区与掩码合成"
    source: "AMOALU/AMOALU.sv#L23-L56"
    responsibility: "本层 AMOALU 的 cmd=0x8 加法路径；合法 mask 域未确认"
    requirements: [A-ADD-NARROW, A-ADD-WIDE, A-ADD-ODD]
  - id: G-LOGIC
    behavior: "按字节掩码执行的按位与、异或、或逻辑命令（cmd=0x9/0xA/0xB）"
    source: "AMOALU/AMOALU.sv#L19-L21,L57-L58"
    responsibility: "本层 AMOALU 的逻辑命令；命令编码来源待独立资料确认"
    requirements: [A-LOGIC-AND, A-LOGIC-XOR, A-LOGIC-OR]
  - id: G-CMP
    behavior: "有符号/无符号最小最大值的窄 lane 比较、宽比较与选择（cmd=0xC..0xF）"
    source: "AMOALU/AMOALU.sv#L17-L22,L59-L108"
    responsibility: "本层 AMOALU 的比较与 min/max 路径；宽比较规则与合法域待确认"
    requirements: [A-CMP-NARROW, A-CMP-WIDE, A-CMP-ODD]
  - id: G-DEFAULT
    behavior: "未定义命令 0x0-0x7 落入 minmax 分支并返回 rhs 的掩码结果"
    source: "AMOALU/AMOALU.sv#L17-L22,L57-L58,L100-L112"
    responsibility: "本层可观察回退；这些命令是否合法未确认"
    requirements: [A-CMD-DEFAULT]
  - id: G-UNMASKED
    behavior: "Chisel 声明的 out_unmasked 在当前生成模块中未导出，本层不可观察"
    source: "AMOALU/AMOALU.scala#L40,L119"
    responsibility: "当前 DUT 端口不可观察；消费者是否承接或需导出待确认"
    requirements: [A-UNMASKED]
requirements:
  - id: A-IFACE
    statement: "模块为 64 位操作数、8 位字节掩码、5 位命令的纯组合逻辑，out 只由当前输入决定，无时钟、复位、握手或背压"
    precondition: "端口位宽内的任意输入组合"
    observation: "AMOALU 导出端口 io_mask/io_cmd/io_lhs/io_rhs/io_out 的同拍快照"
    timing: "组合立即生效，无时钟沿、无状态保持"
    source: "AMOALU/AMOALU.sv#L2-L8"
    basis: inferred
    next_action: "请提供 AMOALU 独立接口/微架构规格确认 operandBits=64 与 M_SZ=5"
  - id: A-MASK
    statement: "对任意命令，out 的每个字节通道满足 mask[i]=1 时等于未掩码运算结果字节、mask[i]=0 时等于 lhs 对应字节"
    precondition: "任意 8 位 mask 与已识别命令（推断自 wmask = FillInterleaved(8, mask)）"
    observation: "io_out[8i+:8] 与同拍 mask、lhs、运算结果的关系"
    timing: "组合输出，与命令运算同拍"
    source: "AMOALU/AMOALU.sv#L27-L37,L112"
    basis: inferred
    next_action: "请确认输出掩码合并语义与字节通道映射来自独立合同"
  - id: A-ADD-NARROW
    statement: "cmd=0x8 且 popcount(mask)=1 时按 8 个 8 位 lane 独立相加（mod 256），popcount=2 时按 4 个 16 位 lane 独立相加（mod 65536），再套字节掩码"
    precondition: "cmd=0x8 且 byteCount=1 或 2"
    observation: "io_out 与同拍 lhs、rhs、mask"
    timing: "组合输出"
    source: "AMOALU/AMOALU.sv#L38-L55"
    basis: inferred
    next_action: "请确认窄 lane 加法宽度选择与合法 mask/lane 对齐规则"
  - id: A-ADD-WIDE
    statement: "cmd=0x8 且 popcount(mask)>=4 时执行 64 位加法；当 mask[3]=0 时 wideAdderOut_mask 将操作数 bit31 屏蔽，使 bit31 产生的进位不能传到 bit32（切断 bit31→bit32 进位），当 mask[3]=1 时允许完整 64 位进位，再套字节掩码"
    precondition: "cmd=0x8 且 byteCount>=4"
    observation: "io_out 与同拍输入；关注 bit31/bit32 进位边界"
    timing: "组合输出"
    source: "AMOALU/AMOALU.sv#L23-L56"
    basis: inferred
    next_action: "请确认宽加法进位分区使用 mask[3] 的合同依据"
  - id: A-ADD-ODD
    statement: "cmd=0x8 且 popcount(mask)=3 或 0 时 narrow Mux1H 无匹配，未掩码结果为 0；popcount=3 时掩码字节输出 0、非掩码字节输出 lhs，popcount=0 时输出 lhs"
    precondition: "cmd=0x8 且 byteCount=0 或 3"
    observation: "io_out 每个字节通道"
    timing: "组合输出"
    source: "AMOALU/AMOALU.sv#L39-L55"
    basis: inferred
    next_action: "请确认 popcount=3 的 mask 是否属于合法输入域及其期望行为"
  - id: A-LOGIC-AND
    statement: "cmd=0xB 时未掩码结果为 lhs & rhs，再套字节掩码"
    precondition: "cmd=0xB"
    observation: "io_out 与同拍 lhs、rhs、mask"
    timing: "组合输出"
    source: "AMOALU/AMOALU.sv#L19-L21,L57-L58"
    basis: inferred
    next_action: "请提供 MemoryOpConstants 确认 cmd=0xB 为 M_XA_AND"
  - id: A-LOGIC-XOR
    statement: "cmd=0x9 时未掩码结果为 lhs ^ rhs，再套字节掩码"
    precondition: "cmd=0x9"
    observation: "io_out 与同拍 lhs、rhs、mask"
    timing: "组合输出"
    source: "AMOALU/AMOALU.sv#L19-L21,L57-L58"
    basis: inferred
    next_action: "请提供 MemoryOpConstants 确认 cmd=0x9 为 M_XA_XOR"
  - id: A-LOGIC-OR
    statement: "cmd=0xA 时未掩码结果为按位或（RTL 实现为 (lhs & rhs) | (lhs ^ rhs)），再套字节掩码"
    precondition: "cmd=0xA"
    observation: "io_out 与同拍 lhs、rhs、mask"
    timing: "组合输出"
    source: "AMOALU/AMOALU.sv#L19-L21,L57-L58"
    basis: inferred
    next_action: "请提供 MemoryOpConstants 确认 cmd=0xA 为 M_XA_OR"
  - id: A-CMP-NARROW
    statement: "cmd in {0xC,0xD,0xE,0xF} 且 popcount(mask)=1 时 Mux1H 按 mask[0..7] 选中字节 lane 做 8 位比较；popcount=2 时 Mux1H 将 mask[0]/mask[2]/mask[4]/mask[6] 置位对应的 16 位 lane 比较结果按位或（多位同时置位则 OR 各 lane 结果，均未置位则为 0，合法 mask 域待确认）；0xC/0xD 为有符号、0xE/0xF 为无符号；min(0xC,0xE)=less?lhs:rhs，max(0xD,0xF)=less?rhs:lhs，再套字节掩码"
    precondition: "cmd in {0xC..0xF} 且 byteCount=1 或 2"
    observation: "io_out 与同拍 lhs、rhs、mask、cmd"
    timing: "组合输出"
    source: "AMOALU/AMOALU.sv#L17-L22,L59-L99"
    basis: inferred
    next_action: "请确认窄比较 lane 选择位规则及 M_XA_MIN/MAX/MINU/MAXU 编码"
  - id: A-CMP-WIDE
    statement: "cmd in {0xC,0xD,0xE,0xF} 且 popcount(mask)>=4 时，mask[4]=1 比较完整 64 位，否则比较 lhs[31:0] 与 rhs[31:0]；有符号 cmd=0xC/0xD，无符号 cmd=0xE/0xF；按 min/max 选择后套字节掩码"
    precondition: "cmd in {0xC..0xF} 且 byteCount>=4"
    observation: "io_out 与同拍输入；关注 mask[4] 与符号位差异"
    timing: "组合输出"
    source: "AMOALU/AMOALU.sv#L17-L22,L100-L108"
    basis: inferred
    next_action: "请设计 owner 确认宽比较由 mask[4] 在 64 位/低 32 位间选择的语义"
  - id: A-CMP-ODD
    statement: "cmd in {0xC,0xD,0xE,0xF} 且 popcount(mask)=0 或 3 时 narrowLessResult=0（less=0），min(0xC,0xE) 返回 rhs，max(0xD,0xF) 返回 lhs，再套字节掩码"
    precondition: "cmd in {0xC..0xF} 且 byteCount=0 或 3"
    observation: "io_out 与同拍输入"
    timing: "组合输出"
    source: "AMOALU/AMOALU.sv#L17-L22,L59-L99"
    basis: inferred
    next_action: "请确认 popcount=0/3 是否合法及 less=0 的期望行为"
  - id: A-CMD-DEFAULT
    statement: "cmd 在 0x0..0x7 时进入 minmax 默认分支，min=max=0 使选择条件恒为 0，未掩码结果为 rhs，再套字节掩码"
    precondition: "cmd in {0x0..0x7}"
    observation: "io_out 与同拍输入"
    timing: "组合输出"
    source: "AMOALU/AMOALU.sv#L17-L22,L57-L58,L100-L112"
    basis: inferred
    next_action: "请确认 0x0-0x7 是否可能由上游产生，是否属于合法输入域"
  - id: A-UNMASKED
    statement: "Chisel 声明 out_unmasked = out，但生成模块 AMOALU.sv 未导出该端口，本 DUT 边界不可观察"
    precondition: "任意输入"
    observation: "AMOALU.sv 端口清单缺少 out_unmasked，无法在真实 DUT 采样"
    timing: "不适用（当前不可观察）"
    source: "AMOALU/AMOALU.scala#L40,L119"
    basis: open
    next_action: "请用户/上层确认 out_unmasked 是否由消费者承接、是否需重新导出；确认前不得算作已证明"
checkpoints:
  - id: C-IFACE
    requirement: A-IFACE
    stimulus: "驱动多组 mask/cmd/lhs/rhs，并保持相同输入重复采样、只改变单一输入后再次采样"
    observation: "同拍记录输入与 io_out 快照"
    timing: "组合立即生效，无时钟沿、无状态保持"
    comparison: "与独立组合参考函数逐位比较；确认输出只依赖当前输入且无状态/时钟依赖。完成义务：对已声明接口输入组合在同拍稳定后采样 io_out 并逐位比较，重复输入得到相同输出，确认无跨拍保持/延迟义务后结清本检查点；独立参考函数语义仍待外部规格确认"
  - id: C-MASK
    requirement: A-MASK
    stimulus: "对多个命令与 mask=0x00、0xFF、单字节及多字节混合模式驱动不同 lhs/rhs"
    observation: "io_out 每个字节通道"
    timing: "组合输出，与命令运算同拍"
    comparison: "逐字节核对 mask[i]=1 等于未掩码结果字节、mask[i]=0 等于 lhs 对应字节。完成义务：覆盖 mask=0x00、0xFF、单字节及多字节混合模式与各命令，采样全部 8 个字节通道并逐字节比较，确认无未比较字节"
  - id: C-ADD-NARROW
    requirement: A-ADD-NARROW
    stimulus: "cmd=0x8，popcount(mask)=1（各字节位置）与 2（合法 16 位 lane 选择），包含跨 8/16 位进位边界操作数"
    observation: "io_out 与同拍输入"
    timing: "组合输出"
    comparison: "独立模型按 popcount 选择 8 位/16 位 lane 加法并套字节掩码后逐位比较。完成义务：覆盖 popcount=1 的 8 个字节 lane 与 popcount=2 的 4 个 16 位 lane，包含跨 lane 进位边界，逐样本同拍比较 io_out 并结清全部声明 lane"
  - id: C-ADD-WIDE
    requirement: A-ADD-WIDE
    stimulus: "cmd=0x8，popcount(mask)>=4，覆盖 mask[3]=0 与 mask[3]=1，操作数在 bit31/bit32/bit63 触发进位"
    observation: "io_out 与同拍输入"
    timing: "组合输出"
    comparison: "独立模型按 mask[3] 决定是否将操作数 bit31 屏蔽并切断 bit31→bit32 进位，再套字节掩码比较。完成义务：覆盖 mask[3]=0/1、popcount>=4 及 bit31/bit32/bit63 进位边界，逐样本同拍比较 io_out 并记录 bit31→bit32 进位切断结论"
  - id: C-ADD-ODD
    requirement: A-ADD-ODD
    stimulus: "cmd=0x8，popcount(mask)=3 与 0 的代表 mask 与操作数"
    observation: "io_out 的掩码与非掩码字节"
    timing: "组合输出"
    comparison: "与推断行为（popcount=3 时掩码字节为 0、非掩码字节为 lhs；popcount=0 时为 lhs）比较并记录合法域未确认。完成义务：覆盖 popcount=3 与 0 的代表 mask，同拍比较全部字节并记录合法域 open；在合法域确认前不得作为正常功能通过依据"
  - id: C-LOGIC-AND
    requirement: A-LOGIC-AND
    stimulus: "cmd=0xB，随机与边界 lhs/rhs 及多种 mask"
    observation: "io_out 与同拍输入"
    timing: "组合输出"
    comparison: "独立模型计算 (lhs & rhs) 后套字节掩码逐位比较。完成义务：覆盖 0/全 1/随机及边界操作数与多种 mask，逐样本同拍比较 io_out 全部 64 位并结清本命令检查"
  - id: C-LOGIC-XOR
    requirement: A-LOGIC-XOR
    stimulus: "cmd=0x9，随机与边界 lhs/rhs 及多种 mask"
    observation: "io_out 与同拍输入"
    timing: "组合输出"
    comparison: "独立模型计算 (lhs ^ rhs) 后套字节掩码逐位比较。完成义务：覆盖 0/全 1/随机及边界操作数与多种 mask，逐样本同拍比较 io_out 全部 64 位并结清本命令检查"
  - id: C-LOGIC-OR
    requirement: A-LOGIC-OR
    stimulus: "cmd=0xA，随机与边界 lhs/rhs 及多种 mask"
    observation: "io_out 与同拍输入"
    timing: "组合输出"
    comparison: "独立模型计算 (lhs | rhs) 后套字节掩码逐位比较。完成义务：覆盖 0/全 1/随机及边界操作数与多种 mask，逐样本同拍比较 io_out 全部 64 位并结清本命令检查"
  - id: C-CMP-NARROW
    requirement: A-CMP-NARROW
    stimulus: "cmd in {0xC..0xF}，popcount(mask)=1 或 2，覆盖各 lane 选中、非连续 16 位 mask 的 Mux1H OR/零结果路径（合法域 open）、lhs<rhs/lhs==rhs/lhs>rhs 与符号位相反"
    observation: "io_out 与同拍输入"
    timing: "组合输出"
    comparison: "独立模型按选中 lane 与 signedness 计算 less 与 min/max 选择，再套字节掩码逐位比较。完成义务：覆盖全部选中 lane、popcount=1/2、signed/unsigned 与 <、=、> 及符号位相反，逐样本同拍比较 io_out 并结清全部 lane/cmd 组合"
  - id: C-CMP-WIDE
    requirement: A-CMP-WIDE
    stimulus: "cmd in {0xC..0xF}，popcount(mask)>=4，分别覆盖 mask[4]=1 与 mask[4]=0（含 mask[2]=1），以及 32/64 位符号边界"
    observation: "io_out 与同拍输入"
    timing: "组合输出"
    comparison: "独立模型按 mask[4] 选择 64 位或低 32 位比较、按 cmd 符号性选择 min/max，再套字节掩码比较。完成义务：覆盖 mask[4]=1/0、mask[2] 变化与 32/64 位符号边界，逐样本同拍比较 io_out 并记录宽比较选择依据"
  - id: C-CMP-ODD
    requirement: A-CMP-ODD
    stimulus: "cmd in {0xC..0xF}，popcount(mask)=0 与 3 的代表样本"
    observation: "io_out 与同拍输入"
    timing: "组合输出"
    comparison: "独立模型按推断 less=0 计算 min 返回 rhs、max 返回 lhs 并套掩码比较，记录合法域 open。完成义务：覆盖 popcount=0/3 的代表样本，同拍比较全部字节并记录合法域 open；在合法域确认前不得作为正常功能通过依据"
  - id: C-CMD-DEFAULT
    requirement: A-CMD-DEFAULT
    stimulus: "cmd in 0x0..0x7，多种 mask 与操作数"
    observation: "io_out 与同拍输入"
    timing: "组合输出"
    comparison: "独立模型按推断默认结果（rhs 套掩码，非掩码字节为 lhs）比较；合法域未确认。完成义务：覆盖 cmd=0x0..0x7 与多种 mask/操作数，同拍比较 io_out 并记录合法域 open；在编码来源确认前不得作为正常功能通过依据"
  - id: C-UNMASKED
    requirement: A-UNMASKED
    stimulus: "待用户/上层确认 out_unmasked 的归属与导出方式后再设计"
    observation: "当前 AMOALU.sv 无 io_out_unmasked 端口，无法采样"
    timing: "不适用"
    comparison: "待确认；当前 AMOALU.sv 无 io_out_unmasked 端口，无法采样。完成义务：保持未证明并在后续验证规格中安排 open/deferred 处置；只有上层确认不需要该字段或重新导出后才可关闭"
```
