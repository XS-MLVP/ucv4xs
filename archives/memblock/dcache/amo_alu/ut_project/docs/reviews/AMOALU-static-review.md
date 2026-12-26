
# AMOALU 静态候选审查

## 范围与逐源分析

本轮按 `UTProject(action="inspect")` 确认已盘点 RTL 为 `AMOALU/AMOALU.sv`（sha256
`b5ae7e99cc6a1f26ccc41978e982720c759e11b231fd3455a14e8c2672e9b157`）与
`AMOALU/AMOALU.scala`（sha256
`21b1b1f8f4d319c444041163a61b40bc90c2f6e9d075e0a3d69abff1833e10fe`）；`AMOALU/filelist.f`
只列出 `AMOALU.sv`，没有额外头文件或源文件。以下对照
`ut_project/docs/spec/design/AMOALU.md` 逐文件审阅控制、位宽、状态、时序和命令/掩码语义。
本文件只记录静态怀疑与可证伪实验，不把源码表象或推断模型当作已动态确认的缺陷。

### AMOALU/AMOALU.sv

- **接口与组合时序（L2-L8、L36-L112）**：端口为 `io_mask[7:0]`、`io_cmd[4:0]`、
  `io_lhs[63:0]`、`io_rhs[63:0]`、`io_out[63:0]`；无时钟、复位、valid/ready 或状态寄存器，
  仅由连续赋值构成，无锁存器与多驱动。输出为 `(wmask & result) | (~wmask & lhs)`
  （L36-L37、L112），与设计规格 A-IFACE/A-MASK 的 inferred 语义一致。
- **popcount 位宽（L10-L16）**：`byteCount` 按 2 位成对求和再扩到 3 位、4 位，最大 8
  可完整表示，未发现位宽截断；与 Chisel `PopCount(io.mask)` 对应。
- **命令译码（L17-L22）**：`0x8` 加法；`0x9` 异或；`0xA` 同时置 `logicAnd` 与
  `logicXor`，生成 `(lhs & rhs) | (lhs ^ rhs) = lhs | rhs`；`0xB` 与；`0xC/0xD` 为有符号
  MIN/MAX；`0xE/0xF` 为无符号 MINU/MAXU；`signed_0` 仅在 `0xC/0xD` 置位。`0x0-0x7` 不命中
  `logicAnd|logicXor`，落入 minmax 分支且 `isMin/isMax` 均为 0，结果恒为 `rhs` 掩码结果。
- **掩码合成（L27-L35）**：`wmask` 按字节展开 `io_mask[7:0]`，位序与 `io_lhs/io_rhs`
  字节通道一致，未发现字节错位。
- **加法路径（L23、L38-L56）**：`byteCount < 4` 时 `byteCount==1` 选 8 个 8 位 lane 加法，
  `byteCount==2` 选 4 个 16 位 lane 加法，`8'/16'` 截断实现 mod 256/mod 65536；`byteCount=0`
  或 3 时 narrow Mux1H 无匹配输出 0。`byteCount>=4` 时使用 64 位加法，`wideAdderOut_mask`
  的 bit31 等于 `io_mask[3]`，因此 `io_mask[3]=0` 时两个操作数的 bit31 被清零并切断
  bit31→bit32 进位，`io_mask[3]=1` 时允许进位传播。固定 16 位 lane 与非连续 popcount=2
  mask 的组合需独立合法 mask 合同判定。
- **逻辑路径（L57-L58）**：`logicAnd ? lhs & rhs : 0` 与 `logicXor ? lhs ^ rhs : 0` 按位或；
  对 `0xA` 化简为 OR，对 `0x9/0xB` 分别为 XOR/AND，无发现位宽或优先级错误。
- **窄比较路径（L59-L99）**：`byteCount<4` 时使用 narrow compare；popcount=1 用
  `io_mask[0..7]` 选择 8 位比较，popcount=2 用 `io_mask[0]/[2]/[4]/[6]` 选择 16 位比较，
  各比较项按位或。对合法对齐且 one-hot 选择的 mask 行为明确；非连续 popcount=2 mask 可同时
  置多个选择位（OR 多个 lane 结果）或全不置位（结果 0）。
- **宽比较路径（L100-L108）**：`io_mask[4]=1` 时比较完整 64 位（高 32 位无符号比较，高 32
  位相等再比较低 32 位；符号位不同时用 `signed_0 ? lhs[63] : rhs[63]`）；`io_mask[4]=0`
  时无条件比较低 32 位（`lhs[31:0] < rhs[31:0]`，符号位不同时用 bit31 选择）。Chisel
  `PriorityMux` 的 `io_mask[2]` 条件被默认分支吸收，生成 RTL 中未使用 `io_mask[2]`。
- **min/max 选择（L109-L112）**：`less` 为真时 `0xC/0xE` 选 `lhs`、其余选 `rhs`；`less`
  为假时 `0xD/0xF` 选 `lhs`、其余选 `rhs`。对 `0xC-0xF` 实现推断的 MIN/MAX/MINU/MAXU；
  对 `0x0-0x7` 因 `isMin/isMax` 均假返回 `rhs`。未发现优先级或位宽错误。

### AMOALU/AMOALU.scala

逐项对照 Chisel 源码与生成 RTL：`byteCount`、命令常量判断、`wideAdderOut_mask`、
`laneAdd`/`narrowAdderOut`/`wideAdderOut`、`less` 的窄/宽比较、`minmax` 与 `logic`
选择、`wmask` 合并均与 `AMOALU.sv` 对应。唯一显式差异是 `AMOALU.scala` L40 声明
`out_unmasked` 且 L119 赋值 `io.out_unmasked := out`，而生成模块 `AMOALU.sv` L2-L8 没有
该端口；该差异是观察点精度候选，不据此推断动态缺陷。

## 逐源审阅与候选

```yaml
kind: static_review
dut: AMOALU
sources:
  - path: AMOALU/AMOALU.sv
    review: >-
      已审阅 L1-L114 全部生成 RTL：组合端口无时钟/复位/握手；popcount 位宽完整；
      0x8-0xF 命令译码、wmask 合并、窄/宽加法、窄/宽比较与 min/max 选择均已对照设计规格
      逐分支核对；未发现语法级多驱动、锁存器或位宽截断。静态疑点集中在宽比较
      PriorityMux 吸收 mask[2]、mask[3] 控制宽加法 bit31 进位/操作数、窄路径对非连续
      mask 的隐式 0/OR 行为及未定义命令回退，详见 candidates。
  - path: AMOALU/AMOALU.scala
    review: >-
      已审阅 L1-L120 全部 Chisel 源：与生成 RTL 的运算、掩码和比较结构一致；L40/L119
      声明的 out_unmasked 未出现在生成模块端口，属于源码与生成 RTL 的观察面差异；
      PriorityMux 宽比较选择器、Mux1H 窄比较/窄加法隐式路径均记录为静态候选。
candidates:
  - id: S-UNMASKED-1
    source: AMOALU/AMOALU.scala
    line: 40
    hypothesis: >-
      Chisel 端口声明 out_unmasked 与 L119 赋值在生成 AMOALU.sv 中缺失，若消费者需要
      未掩码结果，当前 DUT 边界无法提供该字段，且源码与生成 RTL 可能不同步。
    status: out-of-domain
    evidence: >-
      依据：已盘点生成 RTL AMOALU.sv#L2-L8 的端口清单只有 io_mask/io_cmd/io_lhs/io_rhs/io_out，
      没有 out_unmasked；AMOALU.scala#L40,L119 仅声明并赋值该内部输出，当前构建输入
      （AMOALU.sv sha256 b5ae7e99...）不存在可驱动的未掩码端口，故本层无法施加动态刺激或
      采样，签名全量 results/20261225T114632Z-c0a13db6 也没有可引用的该端口节点。承接：
      上游消费者/设计 owner 确认 out_unmasked 是否被消费以及是否重新生成 RTL 导出
      （O-UNMASKED）；重新导出后需对 io_out_unmasked 与 wmask 合并前结果做同拍端口级比较。
      本判定只说明当前层不可观察与承接范围，不表示系统已排除该字段需求。
  - id: S-WIDE-CMP-1
    source: AMOALU/AMOALU.sv
    line: 100
    hypothesis: >-
      宽比较选择在生成 RTL 中实际为 io_mask[4] ? 64 位比较 : 低 32 位比较，Chisel
      PriorityMux 的 io_mask[2] 条件被默认分支吸收；popcount>=4 且 io_mask[4]=0 时即使
      io_mask[2]=0 也做低 32 位比较，io_mask[4]=1 时对高半 32 位原子也做完整 64 位比较。
    status: unconfirmed
    evidence: >-
      合法可达性与现有原件：签名全量 results/20261225T114632Z-c0a13db6 中
      tests/test_scenarios.py::test_scenario_cmp_wide_32（mask=0x0F/0x2F/0xC3/0x4F/0x4B，
      含 mask[4]=0 且 mask[2]=0/1，并用 0x4F 与 0x4B 对照确认 mask[2] 不改变选择）与
      tests/test_scenarios.py::test_scenario_cmp_wide_64（mask=0xF0/0xFF/0x1F，mask[4]=1）
      以及 tests/test_basic_api.py::test_basic_api_minimal_case_matches_fixed_expected 的
      [API-CMP-W64-MIN-S]、[API-CMP-W64-MAX-S]、[API-CMP-W32-MAX-U]、[API-CMP-W32-MASK2-ZERO]
      节点均实际执行且 PASS，观察到的选择与 AMOALU.sv#L100-L108 的 mask[4] 选择一致。
      缺失证据：这些节点只与 inferred reference_amoalu 一致，合法宽比较选择合同
      （O-WIDE-CMP）仍缺独立依据，不能判定该行为是要求还是缺陷。下一实验：取得设计 owner
      对 mask[4]/mask[2] 宽比较选择的独立确认后，用 mask=0xC3/0xF0 与仅高位/仅低位不同的
      lhs/rhs 及成对控制按独立 expected 重跑同拍比较。
  - id: S-CMP-NARROW-1
    source: AMOALU/AMOALU.sv
    line: 86
    hypothesis: >-
      popcount=2 的窄比较用 io_mask[0]/[2]/[4]/[6] 作为 16 位 lane 的 Mux1H 选择器，
      非连续 mask（如 0x05 同时置位 mask[0]/mask[2]、0x0A 两者均不置位）会分别产生
      多 lane 比较结果按位或或固定 less=0，可能偏离合法 16 位 lane 选择语义。
    status: unconfirmed
    evidence: >-
      合法可达性与现有原件：静态路径 AMOALU.sv#L86-L99 对 popcount=2 使用
      mask[0]/[2]/[4]/[6] 做 Mux1H；签名全量 results/20261225T114632Z-c0a13db6 的
      tests/test_scenarios.py::test_scenario_cmp_narrow_p2 只执行连续半字 mask
      0x03/0x0C/0x30/0xC0（PASS），没有非连续 mask 0x05/0x0A 的动态节点；对应场景
      S-CMP-NARROW-NONCONTIG 在验证规格中为 deferred（O-MASK-DOMAIN）。缺失证据：上游
      生产者合法 mask 集合与是否允许非连续 popcount=2 mask 的独立合同，以及可区分
      OR/零路径的动态样本。下一实验：合同确认后，用 mask=0x05（同时置位 mask[0]/[2]）
      与 0x0A（两者均不置位）驱动 0xC..0xF 的 min/max，按独立合同定义 expected 并同拍比较；
      若合同排除这些 mask 则归 out-of-domain 并保留上游承接。
  - id: S-CMP-ODD-1
    source: AMOALU/AMOALU.sv
    line: 60
    hypothesis: >-
      popcount=0 或 3 时 narrow Mux1H 无匹配，less 固定为 0；cmd=0xC/0xE（MIN/MINU）
      返回 rhs、cmd=0xD/0xF（MAX/MAXU）返回 lhs，可能不是这些 mask 的期望比较结果。
    status: unconfirmed
    evidence: >-
      合法可达性与现有原件：签名全量 results/20261225T114632Z-c0a13db6 中
      tests/test_scenarios.py::test_scenario_cmp_odd（mask=0x00/0x07/0x38/0xE0，cmd=0xC..0xF）
      与 tests/test_basic_api.py::test_basic_api_minimal_case_matches_fixed_expected 的
      [API-CMP-ODD-P3]、[API-CMP-ODD-P0] 节点实际执行 PASS，观察 popcount=0/3 时 less=0、
      min 返回 rhs、max 返回 lhs，与 AMOALU.sv#L59-L99 的静态推断一致。缺失证据：
      popcount=0/3 mask 是否合法及 less=0 回退是否为要求（O-MASK-DOMAIN）没有独立合同；
      现有 PASS 只对 inferred oracle 有效，不能消除合法域残余。下一实验：取得独立 mask
      合同后，对 mask=0x00/0x07/0x38/0xE0 与 cmd=0xC..0xF 定义独立 expected 并补成对控制；
      若合同排除这些 mask 则按 out-of-domain 处置并保留承接。
  - id: S-ADD-ODD-1
    source: AMOALU/AMOALU.sv
    line: 49
    hypothesis: >-
      cmd=0x8 且 popcount(mask)=3 时 narrow Mux1H 无匹配，未掩码加法结果固定为 0，
      被 mask 选中的字节输出 0（非选中字节仍为 lhs），可能违背合法三字节 mask 的加法
      预期。
    status: unconfirmed
    evidence: >-
      合法可达性与现有原件：签名全量 results/20261225T114632Z-c0a13db6 中
      tests/test_scenarios.py::test_scenario_add_odd（mask=0x00/0x07/0x38/0xE0，cmd=0x8）
      与 tests/test_basic_api.py::test_basic_api_minimal_case_matches_fixed_expected 的
      [API-ADD-ODD-P3]、[API-ADD-ODD-P0] 节点实际执行 PASS，观察 popcount=3 时掩码字节
      输出 0、非掩码字节为 lhs，popcount=0 时输出 lhs，与 AMOALU.sv#L39-L55 的 narrow
      Mux1H 无匹配路径一致。缺失证据：三字节 mask 是否属于合法输入域及其期望加法语义
      （O-MASK-DOMAIN）缺独立合同。下一实验：取得生产者合法 mask 合同后，用
      mask=0x07/0xE0 及跨字节进位操作数按独立 expected 重跑同拍比较；若排除则归
      out-of-domain 并保留承接。
  - id: S-ADD-NARROW-1
    source: AMOALU/AMOALU.sv
    line: 50
    hypothesis: >-
      popcount=2 的窄加法固定按 4 个 16 位边界 lane 相加；对非连续 mask（如 0x05/0x11）
      被选中的两个字节不会按相邻 16 位 lane 合并，而是分别与未选中的伙伴字节相加，
      可能偏离上游字节对齐语义。
    status: unconfirmed
    evidence: >-
      合法可达性与现有原件：静态路径 AMOALU.sv#L50-L55 在 popcount=2 时固定按 4 个 16 位
      边界 lane 相加；签名全量 results/20261225T114632Z-c0a13db6 的
      tests/test_scenarios.py::test_scenario_add_narrow_p2 只覆盖连续半字 mask
      0x03/0x0C/0x30/0xC0（PASS），没有 mask=0x05/0x11 等非连续样本；对应场景
      S-ADD-NARROW-MISALIGNED 在验证规格中为 deferred（O-MASK-DOMAIN）。缺失证据：上游
      字节对齐/合法 mask 合同及非连续 popcount=2 的动态样本。下一实验：合同确认后，用
      mask=0x05/0x11 与在选中字节内构造进位边界的 lhs/rhs 对照独立 16 位 lane 语义并同拍
      比较；若合同排除则归 out-of-domain 并保留承接。
  - id: S-ADD-WIDE-1
    source: AMOALU/AMOALU.sv
    line: 23
    hypothesis: >-
      wideAdderOut_mask 将 bit31 设为 io_mask[3]；popcount>=4 且 io_mask[3]=0 时同时
      清零两操作数 bit31 并切断 bit31→bit32 进位，io_mask[3]=1 时允许进位传播。
      对高半原子 mask=0xF0 或非标准 mask，若独立合同期望完整 64 位加法或不同进位
      分区，则结果会不同。
    status: unconfirmed
    evidence: >-
      合法可达性与现有原件：签名全量 results/20261225T114632Z-c0a13db6 中
      tests/test_scenarios.py::test_scenario_add_wide_carry（mask=0xFF/0x3F/0x8F/0xF7/0x37/0x87，
      含 mask[3]=0/1、popcount 4..8 与 bit31/bit32/bit63 进位边界）及
      tests/test_basic_api.py::test_basic_api_minimal_case_matches_fixed_expected 的
      [API-ADD-WIDE-FULL]、[API-ADD-WIDE-CUT] 节点实际执行 PASS，观察 mask=0xF7 时
      bit31→bit32 进位被切断、mask=0xFF 时进位传播，与 AMOALU.sv#L23,L56 的
      wideAdderOut_mask 推断一致。缺失证据：mask[3] 控制宽加法 bit31 进位分区的独立合同
      （O-MASK-DOMAIN/O-WIDE-CMP）尚未确认；当前 PASS 仅证明与 inferred oracle 一致。
      下一实验：设计 owner 确认进位分区合同后，用 mask=0xF7/0xFF 及 bit31 进位边界成对
      控制按独立 expected 重跑；若合同要求不同分区则转为缺陷候选并补真实失败节点证据。
  - id: S-CMD-DEFAULT-1
    source: AMOALU/AMOALU.sv
    line: 109
    hypothesis: >-
      cmd 在 0x0-0x7 时 min/max 条件均不成立，minmax 选择恒返回 rhs（再套 wmask），
      未定义命令被静默当作 rhs 回退；若上游可能产生这些编码或编码定义不同，可能掩盖
      译码错误并写回错误数据。
    status: unconfirmed
    evidence: >-
      合法可达性与现有原件：签名全量 results/20261225T114632Z-c0a13db6 中
      tests/test_scenarios.py::test_scenario_cmd_default（cmd=0x0..0x7 × mask=0x00/0xFF/0x01/0x5A
      及 lhs_eq/ne_rhs）与 tests/test_basic_api.py::test_basic_api_minimal_case_matches_fixed_expected
      的 [API-CMD-DEFAULT] 节点实际执行 PASS，观察未定义命令均返回 rhs 套字节掩码，与
      AMOALU.sv#L109-L112 的默认 minmax 分支一致。缺失证据：命令编码定义与上游是否可能
      产生 0x0..0x7 的独立资料（O-CMD-ENC，缺 MemoryOpConstants）；当前只能确认推断刻画，
      不能判定静默回退是否为缺陷。下一实验：取得 MemoryOpConstants/上游生产者合同后确认
      0x0..0x7 是否可达；若确认不可达则归 out-of-domain 并保留上游承接，若可达则按独立
      编码合同定义 expected 补定向比较。
```

## 动态复核结果与未决边界

本次复核以当前签名全量 `results/20261225T114632Z-c0a13db6`（58/58 PASS，原生构建
`6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07`）为现有动态原件，
逐项核对 8 个候选的合法可达性、独立要求与现有证据；本轮未新增定向仿真，因为所有候选的
规范问题都依赖尚未提供的独立合同（O-CMD-ENC、O-MASK-DOMAIN、O-WIDE-CMP、O-UNMASKED），
现有 PASS 仅对 inferred reference_amoalu 有效，不能消除合法域/编码残余，也没有真实失败
节点可支持 rtl 结论。

- S-UNMASKED-1：out-of-domain；当前生成 RTL 端口不可观察，承接上游消费者/设计 owner
  确认 O-UNMASKED 或重新导出后补端口级比较。
- S-WIDE-CMP-1、S-CMP-ODD-1、S-ADD-ODD-1、S-ADD-WIDE-1、S-CMD-DEFAULT-1：
  unconfirmed；签名全量中对应场景/API 节点实际 PASS（见 candidates.evidence），确认 RTL
  行为与 inferred 刻画一致，但缺独立宽比较/合法 mask/进位分区/命令编码合同。
- S-CMP-NARROW-1、S-ADD-NARROW-1：unconfirmed；签名全量只覆盖连续半字 mask，非连续
  mask=0x05/0x0A/0x11 无动态节点（对应 S-CMP-NARROW-NONCONTIG、S-ADD-NARROW-MISALIGNED
  仍为 deferred/gap），缺合法 mask 合同与定向样本。

未决边界：以上结论不把静态怀疑升级为动态缺陷，也不把 inferred PASS 写成独立正确性证明；
取得独立规格/生产者合同后，按各候选 evidence 中的下一实验补定向比较，若暴露真实失败节点
再按 guide_doc/ut_waveform.md 采集波形并升级处置。
