
# AMOALU 验证规格

## 范围与依据

本规格承接 `ut_project/docs/spec/design/AMOALU.md` 的 13 条要求与行为分组，描述
AMOALU 在真实端口上的硬件事务场景、独立预期、观察点、完成义务和未证明范围。DUT 为
64 位操作数、8 位字节掩码、5 位命令的纯组合字节掩码 ALU，唯一导出输出为
`io_out[63:0]`，输入为 `io_mask[7:0]`、`io_cmd[4:0]`、`io_lhs[63:0]`、
`io_rhs[63:0]`。输入盘点为 `document_mode=derive`、`documents={}`，没有独立
规格或上游生产者合同；因此本规格全部 expected 来自 `AMOALU/AMOALU.sv` 与
`AMOALU/AMOALU.scala` 的推断语义（`inferred`），只能作为候选 oracle，不能作为
独立正确性证明。命令编码（O-CMD-ENC）、合法 mask 域（O-MASK-DOMAIN）、宽比较选择
依据（O-WIDE-CMP）、未导出输出（O-UNMASKED）、独立文档（O-DOC）和验收口径
（O-ACCEPTANCE）仍为 `open`，本阶段不填写任何尚未执行的 pass/fail 结论。

## 硬件事务与采样相位

**上游生产者角色**：本层没有真实上游源码，单元测试代驱上游生产者，在 DUT 输入端口
`io_mask[7:0]`、`io_cmd[4:0]`、`io_lhs[63:0]`、`io_rhs[63:0]` 同时施加一个
事务向量。该角色只负责端口编码、字节对齐和合法域约定，不代表上游整机行为；命令编码
与合法 mask 集合仍按 open 项处理。

**本层 DUT 与传播方式**：AMOALU 没有时钟、复位、`valid`/`ready` 握手、背压、取消
或保持电平义务；所有行为都是**组合传播**。输入向量建立后，`io_out[63:0]` 在同一
组合相位稳定，不存在跨拍状态或延迟义务。

**下游消费者角色**：在输入向量稳定后的同一组合相位，对 DUT 输出端口
`io_out[63:0]` 取同拍快照，并与同拍 `io_mask`/`io_cmd`/`io_lhs`/`io_rhs`
快照一起记录后比较。采样必须覆盖全部 64 位和全部 8 个字节通道，不能只比较掩码置位
字节；不得从 DUT 内部信号读取答案。重复施加相同输入向量应得到相同 `io_out`，用于
确认无状态依赖；单输入变化后的组合响应用于确认输出只依赖当前输入。

本层不涉及握手接受沿、单周期事件沿、保持电平或时钟沿检查；若后续测试在带时钟的仿真
夹具中驱动，采样仍以输入稳定后的组合相位为准，不以时钟沿语义替代组合比较。

## 事务 API 生命周期与最小合法事务集

### 请求发射、接受、响应与结束

AMOALU 是纯组合、无时钟、无复位的模块，事务 API 明确区分四个阶段但不虚构跨拍等待：

- **请求发射（offer）**：测试通过环境事务 API（`env.offer`、`env.apply` 或
  `env.transact`）提交 `AmoaluRequest`，由环境内部的 driver/Bundle 驱动
  `io_mask`/`io_cmd`/`io_lhs`/`io_rhs` 四个输入端口。测试不直接操作物理引脚，
  也不在 `Execution` 内额外 `Step`。
- **接受（accepted）**：`AmoaluOffer.emitted` 记录输入向量已施加，
  `AmoaluOffer.accepted`/`accept_event` 记录 driver 返回的 `COMB_STABLE` 事件；
  对本模块发射与接受是同一组合相位的原子步骤，不等待时钟沿或握手。
- **响应（response）**：`env.respond`/`AmoaluAgent.response` 从单一监视器消费者
  取得同拍五端口不可变快照 `AmoaluObservation`（`io_mask`/`io_cmd`/`io_lhs`/
  `io_rhs`/`io_out` 及事件相位）。
- **结束（completion）**：`env.complete` 调用 checker 比较独立 expected 与同拍快照，
  只有比较成功后才采样功能覆盖；`env.finish` 核对 offered/accepted/responded/
  checked/sampled 守恒且无未消费观察，不重置 DUT、不补响应。

事务构造与映射边界拒绝非整数、越界位宽、未知字段和缺失字段；`classify_domain()`
把命令族与 mask 类别中仍属 O-CMD-ENC/O-MASK-DOMAIN/O-WIDE-CMP 的项标为 open，
不静默当作已确认正常域。

### 最小合法事务与独立判据

后续基础 API 测试使用 `checker.MINIMAL_LEGAL_API_CASES` 的固定手算答案作为独立
expected（由需求语义手算，不读取 DUT 输出，也不因可选模型阶段关闭而取消），并用
`reference_amoalu` 做交叉核对；两者不一致时由自检报告。下表为覆盖全部 active 场景
的最小代表集合；“open” 行仅作推断刻画，不作为正常功能 PASS 依据。非连续/未对齐
popcount=2 mask（S-ADD-NARROW-MISALIGNED、S-CMP-NARROW-NONCONTIG）、未导出
`out_unmasked`（S-UNMASKED）与未分类命令 0x10..0x1F 不进入该正常最小集合。

| case_id | 场景 | 需求 | mask | cmd | lhs | rhs | 独立手算 expected io_out | 域状态 |
|---|---|---|---|---|---|---|---|---|
| API-IFACE-XOR | S-IFACE-COMBO | A-IFACE | 0xFF | 0x9 | 0x0F0F0F0F0F0F0F0F | 0xF0F0F0F0F0F0F0F0 | 0xFFFFFFFFFFFFFFFF | inferred |
| API-MASK-MIX | S-MASK-MERGE | A-MASK | 0x5A | 0x9 | 0x1122334455667788 | 0x8877665544332211 | 0x1155331111665588 | inferred |
| API-MASK-ZERO | S-MASK-MERGE | A-MASK | 0x00 | 0x9 | 0x0123456789ABCDEF | 0xFFFFFFFFFFFFFFFF | 0x0123456789ABCDEF | inferred |
| API-ADD-P1 | S-ADD-NARROW-P1 | A-ADD-NARROW | 0x01 | 0x8 | 0x11223344556677FF | 0x0000000000000001 | 0x1122334455667700 | inferred |
| API-ADD-P2 | S-ADD-NARROW-P2 | A-ADD-NARROW | 0x03 | 0x8 | 0x112233445566FFFF | 0x0000000000000001 | 0x1122334455660000 | inferred |
| API-ADD-WIDE-FULL | S-ADD-WIDE-CARRY | A-ADD-WIDE | 0xFF | 0x8 | 0x00000000FFFFFFFF | 0x0000000000000001 | 0x0000000100000000 | open(mask[3]) |
| API-ADD-WIDE-CUT | S-ADD-WIDE-CARRY | A-ADD-WIDE | 0xF7 | 0x8 | 0x00000000FFFFFFFF | 0x0000000000000001 | 0x00000000FF000000 | open(mask[3]) |
| API-ADD-ODD-P3 | S-ADD-ODD | A-ADD-ODD | 0x07 | 0x8 | 0x1122334455667788 | 0x0000000000000001 | 0x1122334455000000 | open(popcount3) |
| API-ADD-ODD-P0 | S-ADD-ODD | A-ADD-ODD | 0x00 | 0x8 | 0x0123456789ABCDEF | 0xFFFFFFFFFFFFFFFF | 0x0123456789ABCDEF | open(popcount0) |
| API-LOGIC-AND | S-LOGIC-AND | A-LOGIC-AND | 0xFF | 0xB | 0xF0F0F0F0F0F0F0F0 | 0xAAAAAAAAAAAAAAAA | 0xA0A0A0A0A0A0A0A0 | inferred |
| API-LOGIC-XOR | S-LOGIC-XOR | A-LOGIC-XOR | 0xFF | 0x9 | 0x0F0F0F0F0F0F0F0F | 0xF0F0F0F0F0F0F0F0 | 0xFFFFFFFFFFFFFFFF | inferred |
| API-LOGIC-OR | S-LOGIC-OR | A-LOGIC-OR | 0xF0 | 0xA | 0x1122334455667788 | 0x8877665544332211 | 0x9977775555667788 | inferred |
| API-CMP-N1-MIN-S | S-CMP-NARROW-P1 | A-CMP-NARROW | 0x01 | 0xC | 0x0000000000000080 | 0x000000000000007F | 0x0000000000000080 | inferred |
| API-CMP-N1-MIN-U | S-CMP-NARROW-P1 | A-CMP-NARROW | 0x01 | 0xE | 0x0000000000000080 | 0x000000000000007F | 0x000000000000007F | inferred |
| API-CMP-N1-MAX-S | S-CMP-NARROW-P1 | A-CMP-NARROW | 0x02 | 0xD | 0x0000000000007F00 | 0x0000000000008000 | 0x0000000000007F00 | inferred |
| API-CMP-N2-MAX-U | S-CMP-NARROW-P2 | A-CMP-NARROW | 0x0C | 0xF | 0x0000000080000000 | 0x000000007FFF0000 | 0x0000000080000000 | inferred |
| API-CMP-W64-MIN-S | S-CMP-WIDE-64 | A-CMP-WIDE | 0xF0 | 0xC | 0x8000000000000000 | 0x7FFFFFFFFFFFFFFF | 0x8000000000000000 | open(mask[4]) |
| API-CMP-W64-MAX-S | S-CMP-WIDE-64 | A-CMP-WIDE | 0xFF | 0xD | 0x0000000100000001 | 0x0000000080000000 | 0x0000000100000001 | open(mask[4]) |
| API-CMP-W32-MAX-U | S-CMP-WIDE-32 | A-CMP-WIDE | 0x0F | 0xF | 0x0000000100000001 | 0x0000000080000000 | 0x0000000180000000 | open(mask[4]) |
| API-CMP-W32-MASK2-ZERO | S-CMP-WIDE-32 | A-CMP-WIDE | 0xEB | 0xF | 0x0000000100000001 | 0x0000000080000000 | 0x0000000180000000 | open(mask[4]) |
| API-CMP-ODD-P3 | S-CMP-ODD | A-CMP-ODD | 0x07 | 0xC | 0x1122334455667788 | 0x99AABBCCDDEEFF00 | 0x1122334455EEFF00 | open(popcount3) |
| API-CMP-ODD-P0 | S-CMP-ODD | A-CMP-ODD | 0x00 | 0xD | 0x0123456789ABCDEF | 0x0000000000000000 | 0x0123456789ABCDEF | open(popcount0) |
| API-CMD-DEFAULT | S-CMD-DEFAULT | A-CMD-DEFAULT | 0xF0 | 0x3 | 0x1122334455667788 | 0x99AABBCCDDEEFF00 | 0x99AABBCC55667788 | open(cmd encoding) |

## 行为等价类划分与抽样策略

按以下维度划分等价类并为每类构造能区分正确规则与代表性错误算法的样本：

| 维度 | 取值与边界 | 区分性样本思路 |
|---|---|---|
| 命令族 | ADD(0x8)、LOGIC(0x9/0xA/0xB)、CMP(0xC..0xF)、默认(0x0..0x7) | 每族使用不同运算结果可区分的操作数，避免多命令同答 |
| mask popcount | 0、1、2、3、>=4 | 1 与 2 区分 8 位/16 位 lane；0/3 区分窄路径无匹配；>=4 区分宽路径 |
| lane 对齐 | 8 个字节 lane、4 个 16 位 lane；连续与非连续 mask | 逐 lane 单字节/连续半字 mask 定向；非连续 mask 保留 gap |
| 宽加进位分区 | mask[3]=0 与 mask[3]=1 | 操作数 bit31=1 并触发 bit31→bit32 进位，区分完整 64 位加与切断进位 |
| 宽比较选择 | mask[4]=1 与 mask[4]=0，并改变 mask[2] | 高 32 位/低 32 位分别构造大小关系，区分 64 位与低 32 位比较 |
| 关系与符号 | lhs<rhs、=、>；有符号/无符号；符号位相反 | 0x80 与 0x7F、0x8000 与 0x7FFF、0x80000000 与 0x7FFFFFFF 等边界 |
| 字节掩码合并 | mask[i]=0 与 mask[i]=1，全 0、全 1、单字节、混合 | lhs 与运算结果字节取不同值，区分掩码合并与未掩码输出 |
| 操作数边界 | 0、全 1、单比特、跨字节/半字进位、随机 | 定向边界优先，随机只补大空间 |

**大空间抽样理由**：输入空间为 2^(8+5+64+64)=2^141，不可能做全笛卡尔积。采用逐维度
定向边界加关键交叉（命令族 × popcount 类别 × lane 位置 × 关系/符号 × 掩码合并），
每类至少一个能区分正确与代表性错误算法的样本；随机样本只作为补充，不替代边界和
交叉定向。代表性错误算法包括：忽略 mask[3] 的宽加进位切断、总是按 8 位或总是按
64 位运算、混淆有符号与无符号比较、把 min/max 选择反置、把掩码合并方向反置、忽略
字节通道而整体比较。若两种算法在所选样本上仍同答，应更换边界或数据而不是仅靠场景名
声称已区分。

## 类别 × 结果域矩阵

下表是计划与缺口的总览，不是运行结果。`planned` 仅表示计划验证，`gap` 表示存在
未确认合法域、独立判据或观察缺口；后续阶段运行后才会在报告和同轮回执中给出
pass/fail。

| 行为族 | 正常运算/关系域 | 边界与进位/符号域 | 未确认或不可观察域 |
|---|---|---|---|
| 接口与输出掩码（A-IFACE/A-MASK） | planned：S-IFACE-COMBO、S-MASK-MERGE | planned：全 0/全 1/混合 mask 与字节通道 | 无额外端口或时序义务 |
| 加法窄路径（A-ADD-NARROW） | planned：S-ADD-NARROW-P1/P2 | planned：8/16 位 lane 进位边界 | gap：S-ADD-NARROW-MISALIGNED 非连续 mask 合法域 open |
| 加法宽路径（A-ADD-WIDE） | planned：S-ADD-WIDE-CARRY | planned：mask[3]=0/1 与 bit31/bit32/bit63 进位 | 无 |
| 加法奇偶 popcount（A-ADD-ODD） | planned：S-ADD-ODD（合法域 open） | planned：popcount=3/0 代表样本 | gap：合法 mask 域未确认（O-MASK-DOMAIN），仅作推断刻画 |
| 按位逻辑（A-LOGIC-*） | planned：S-LOGIC-AND/XOR/OR | planned：0/全 1/边界操作数与多种 mask | 命令编码 open（O-CMD-ENC） |
| 比较窄路径（A-CMP-NARROW） | planned：S-CMP-NARROW-P1/P2 | planned：signed/unsigned 与 <,=,> | gap：S-CMP-NARROW-NONCONTIG 非连续 mask 的 OR/零路径 open |
| 比较宽路径（A-CMP-WIDE） | planned：S-CMP-WIDE-64/32 | planned：mask[4]=1/0、mask[2] 变化与 32/64 位符号边界 | gap：mask[4] 选择依据待设计 owner 确认（O-WIDE-CMP） |
| 比较奇偶 popcount（A-CMP-ODD） | planned：S-CMP-ODD（合法域 open） | planned：popcount=0/3 的 less=0 路径 | gap：合法 mask 域未确认（O-MASK-DOMAIN） |
| 默认命令回退（A-CMD-DEFAULT） | planned：S-CMD-DEFAULT（编码合法域 open） | planned：cmd=0x0..0x7 与多种 mask | gap：命令编码来源未确认（O-CMD-ENC） |
| 未掩码输出（A-UNMASKED） | 无 | 无 | gap：S-UNMASKED 当前端口不可观察（O-UNMASKED） |

## 场景与行为矩阵

场景只声明合法 stimulus、独立 expected、oracle 来源与完成义务；本阶段不填写执行结果。

```yaml
kind: verification
dut: AMOALU
behavior_matrix:
  - scenario: S-IFACE-COMBO
    outcome: "纯组合响应与重复相同输入一致，无状态、时钟或握手依赖"
    status: planned
  - scenario: S-MASK-MERGE
    outcome: "mask[i]=1 取运算结果字节、mask[i]=0 取 lhs 字节"
    status: planned
  - scenario: S-ADD-NARROW-P1
    outcome: "cmd=0x8 且 popcount=1 的 8 位 lane 加法与跨字节进位"
    status: planned
  - scenario: S-ADD-NARROW-P2
    outcome: "cmd=0x8 且 popcount=2 的连续 16 位 lane 加法与跨 lane 进位"
    status: planned
  - scenario: S-ADD-NARROW-MISALIGNED
    outcome: "非连续或未对齐 popcount=2 mask 的 16 位 lane 加法"
    status: gap
    reason: "合法 mask 域未确认（O-MASK-DOMAIN）；RTL 按 byteCount 选择 16 位 lane，但非连续 mask 是否由上游产生未知，需生产者合同确认后再决定补测或按出域处置"
  - scenario: S-ADD-WIDE-CARRY
    outcome: "cmd=0x8 且 popcount>=4 时 mask[3]=1 的完整 64 位加法进位"
    status: planned
  - scenario: S-ADD-WIDE-CARRY
    outcome: "cmd=0x8 且 popcount>=4 时 mask[3]=0 屏蔽操作数 bit31 并切断 bit31→bit32 进位"
    status: planned
  - scenario: S-ADD-ODD
    outcome: "cmd=0x8 且 popcount=3 时掩码字节为 0、非掩码字节为 lhs（合法域 open，仅作推断刻画）"
    status: planned
  - scenario: S-ADD-ODD
    outcome: "cmd=0x8 且 popcount=0 时输出 lhs"
    status: planned
  - scenario: S-LOGIC-AND
    outcome: "cmd=0xB 按位与后套字节掩码"
    status: planned
  - scenario: S-LOGIC-XOR
    outcome: "cmd=0x9 按位异或后套字节掩码"
    status: planned
  - scenario: S-LOGIC-OR
    outcome: "cmd=0xA 按位或后套字节掩码"
    status: planned
  - scenario: S-CMP-NARROW-P1
    outcome: "cmd in {0xC..0xF} 且 popcount=1 的 8 位 lane 比较与 min/max（signed/unsigned，<,=,>）"
    status: planned
  - scenario: S-CMP-NARROW-P2
    outcome: "cmd in {0xC..0xF} 且 popcount=2 连续 16 位 lane 比较与 min/max（signed/unsigned，<,=,>）"
    status: planned
  - scenario: S-CMP-NARROW-NONCONTIG
    outcome: "非连续 popcount=2 mask 的 16 位 lane Mux1H OR/零结果路径"
    status: gap
    reason: "合法 mask 域未确认（O-MASK-DOMAIN）；多个 mask[0]/[2]/[4]/[6] 同时置位时推断为各 lane 比较结果按位或、均未置位为 0，需生产者合同确认后才可作为正常功能激励"
  - scenario: S-CMP-WIDE-64
    outcome: "cmd in {0xC..0xF} 且 popcount>=4、mask[4]=1 的 64 位比较与 min/max"
    status: planned
  - scenario: S-CMP-WIDE-32
    outcome: "cmd in {0xC..0xF} 且 popcount>=4、mask[4]=0 的低 32 位比较（mask[2] 不改变选择）"
    status: planned
  - scenario: S-CMP-ODD
    outcome: "cmd in {0xC..0xF} 且 popcount=0/3 的 less=0 路径：min 返回 rhs、max 返回 lhs（合法域 open）"
    status: planned
  - scenario: S-CMD-DEFAULT
    outcome: "cmd=0x0..0x7 默认回退返回 rhs 套字节掩码（编码合法域 open）"
    status: planned
  - scenario: S-UNMASKED
    outcome: "Chisel 声明的 out_unmasked 在当前生成模块未导出，本层边界不可观察"
    status: gap
    reason: "当前 AMOALU.sv 无 out_unmasked 端口，缺少观察点（O-UNMASKED）；需上层确认消费者是否需要该字段或重新导出后补测，确认前保持未证明"
scenarios:
  - id: S-IFACE-COMBO
    requirement: A-IFACE
    stimulus: "上游生产者角色在 DUT 输入端口 io_mask/io_cmd/io_lhs/io_rhs 施加多组不同向量，并保持同一向量重复采样，再只改变单个输入字节或单比特后再次采样；覆盖各命令族与多种 mask。"
    expected: "在输入向量稳定后的同一组合相位，下游消费者角色采到的 io_out[63:0] 等于独立组合参考模型结果；相同输入重复采样得到相同 io_out；改变输入后 io_out 只按当前输入组合变化，无状态保持、无跨拍延迟、无额外响应。"
    oracle: "AMOALU/AMOALU.sv#L2-L8 的端口组合语义与 #L36-L112 的推断组合函数；独立接口规格待用户提供（inferred，O-DOC/O-ACCEPTANCE）。"
    completion: "对每个声明向量在输入稳定后的同拍组合相位采样 io_mask/io_cmd/io_lhs/io_rhs 与 io_out 并逐位比较全部 64 位；确认重复相同向量输出一致且单输入变化被响应，无未比较向量后结清本场景。"
    status: active
  - id: S-MASK-MERGE
    requirement: A-MASK
    stimulus: "上游生产者角色对多个命令族施加 mask=0x00、0xFF、单字节及各字节位置、多字节混合模式，并选择使 lhs 对应字节与未掩码运算结果字节互不相同的 io_lhs/io_rhs。"
    expected: "对每个字节通道 i（0..7），下游消费者角色采到的 io_out[8i+:8] 在 mask[i]=1 时等于未掩码运算结果字节，在 mask[i]=0 时等于 io_lhs[8i+:8]；全部 64 位逐位一致。"
    oracle: "AMOALU/AMOALU.sv#L27-L37,L112 的字节掩码合并关系（inferred）；独立掩码合同待确认。"
    completion: "覆盖 mask=0x00、0xFF、单字节及多字节混合模式与各命令族，采样全部 8 个字节通道并逐字节比较 mask=0/1 两类通道，确认无未比较字节后结清本场景。"
    status: active
  - id: S-ADD-NARROW-P1
    requirement: A-ADD-NARROW
    stimulus: "上游生产者角色在 io_cmd=0x8 下分别施加 8 个单字节 mask（0x01,0x02,...,0x80），io_lhs/io_rhs 覆盖 0xFF+0x01、0x7F+0x01、0x00+0x00 及跨字节进位等边界并混入随机操作数。"
    expected: "未掩码结果按 8 个独立 8 位 lane 做模 256 加法；套字节掩码后 io_out 在 mask=1 字节等于对应 8 位和，其余字节等于 io_lhs 对应字节。"
    oracle: "AMOALU/AMOALU.sv#L38-L55 的推断 8 位 lane 加法语义（inferred）；合法 mask 域待确认（O-MASK-DOMAIN）。"
    completion: "覆盖全部 8 个字节 lane 与跨字节进位边界，同拍采样并比较 io_out 全部 64 位，确认每个单字节 mask 均有样本后结清本场景。"
    status: active
  - id: S-ADD-NARROW-P2
    requirement: A-ADD-NARROW
    stimulus: "上游生产者角色在 io_cmd=0x8 下施加连续 16 位 lane mask（0x03、0x0C、0x30、0xC0），io_lhs/io_rhs 覆盖 0xFFFF+0x0001、0x7FFF+0x0001、低字节进位到高字节以及随机操作数。"
    expected: "未掩码结果按 4 个独立 16 位 lane 做模 65536 加法；套字节掩码后 io_out 在 mask=1 字节等于对应 16 位 lane 和的字节，其余字节等于 io_lhs 对应字节。"
    oracle: "AMOALU/AMOALU.sv#L50-L55 的推断 16 位 lane 加法语义（inferred）；合法 mask 域待确认（O-MASK-DOMAIN）。"
    completion: "覆盖全部 4 个 16 位 lane 与跨 lane 进位边界，同拍采样并比较 io_out 全部 64 位，确认每个连续半字 mask 均有样本后结清本场景。"
    status: active
  - id: S-ADD-NARROW-MISALIGNED
    requirement: A-ADD-NARROW
    stimulus: "上游生产者角色在 io_cmd=0x8 下施加非连续或未对齐的 popcount=2 mask（如 0x05、0x11、0x82），观察按 byteCount 选择的 16 位 lane 加法结果。"
    expected: "按 RTL 推断仍执行 4 个 16 位 lane 加法再套字节掩码；但非连续 mask 是否属于合法输入域尚未确认，当前不作为正常功能通过依据。"
    oracle: "AMOALU/AMOALU.sv#L38-L55 的推断行为；合法 mask 域缺生产者合同（open，O-MASK-DOMAIN）。"
    completion: "待用户提供合法 mask 集合与生产者合同后，决定补定向比较或按上游出域处置；关闭前本场景保持 deferred 与 gap，不纳入正常功能通过计数。"
    status: deferred
    reason: "合法 mask 域未确认（O-MASK-DOMAIN）；非连续或未对齐 popcount=2 mask 是否可由上游产生未知，不能据此扩大正常功能激励，也不能删除该路径的残余记录"
  - id: S-ADD-WIDE-CARRY
    requirement: A-ADD-WIDE
    stimulus: "上游生产者角色在 io_cmd=0x8 下施加 popcount>=4 的 mask，分别覆盖 mask[3]=1（如 0xFF、0x3F、0x8F）与 mask[3]=0（如 0xF7、0x37、0x87），io_lhs/io_rhs 在 bit31/bit32/bit63 构造进位边界（如 0x00000000FFFFFFFF+1、0xFFFFFFFF00000000+0xFFFFFFFFFFFFFFFF）与随机操作数。"
    expected: "按 wideAdderOut_mask 将操作数 bit31 在 mask[3]=0 时屏蔽为 0、mask[3]=1 时保留，执行 64 位加法后再套字节掩码；mask[3]=0 时 bit31 产生的进位不得传到 bit32，mask[3]=1 时允许完整 64 位进位。"
    oracle: "AMOALU/AMOALU.sv#L23-L56 的推断宽加法与进位分区语义（inferred）；mask[3] 合同依据待确认。"
    completion: "覆盖 mask[3]=0 与 1、popcount 4..8 及 bit31/bit32/bit63 进位边界，同拍采样并比较 io_out 全部 64 位，记录 bit31→bit32 进位切断结论后结清本场景。"
    status: active
  - id: S-ADD-ODD
    requirement: A-ADD-ODD
    stimulus: "上游生产者角色在 io_cmd=0x8 下施加 popcount=3 的代表 mask（如 0x07、0x38、0xE0）与 mask=0x00，配合不同的 io_lhs/io_rhs。"
    expected: "按 RTL 推断 popcount=3 时 narrow Mux1H 无匹配使未掩码结果为 0，故 mask=1 字节输出 0、mask=0 字节输出 io_lhs；popcount=0 时全部输出 io_lhs。该合法域尚未确认，仅作推断刻画，不作为正常功能通过依据。"
    oracle: "AMOALU/AMOALU.sv#L39-L55 的推断窄路径无匹配语义（inferred，合法域 open，O-MASK-DOMAIN）。"
    completion: "覆盖 popcount=3 与 0 的代表 mask，同拍采样并比较全部字节通道，记录合法域 open 后结清本场景的刻画义务；关闭合法域前不并入正常功能 PASS 依据。"
    status: active
  - id: S-LOGIC-AND
    requirement: A-LOGIC-AND
    stimulus: "上游生产者角色在 io_cmd=0xB 下施加 0、全 1、交替位、单比特及随机 io_lhs/io_rhs，并配合 0x00、0xFF、单字节与多字节 mask。"
    expected: "未掩码结果为 io_lhs & io_rhs；套字节掩码后 io_out 在 mask=1 字节等于与结果对应字节，其余字节等于 io_lhs 对应字节。"
    oracle: "AMOALU/AMOALU.sv#L19-L21,L57-L58 的推断按位与语义（inferred）；命令编码待 MemoryOpConstants 确认（O-CMD-ENC）。"
    completion: "覆盖边界与随机操作数及多种 mask，同拍采样并比较 io_out 全部 64 位，确认全部声明样本完成后结清本场景。"
    status: active
  - id: S-LOGIC-XOR
    requirement: A-LOGIC-XOR
    stimulus: "上游生产者角色在 io_cmd=0x9 下施加 0、全 1、交替位、单比特及随机 io_lhs/io_rhs，并配合 0x00、0xFF、单字节与多字节 mask。"
    expected: "未掩码结果为 io_lhs ^ io_rhs；套字节掩码后 io_out 在 mask=1 字节等于异或结果对应字节，其余字节等于 io_lhs 对应字节。"
    oracle: "AMOALU/AMOALU.sv#L19-L21,L57-L58 的推断按位异或语义（inferred）；命令编码待确认（O-CMD-ENC）。"
    completion: "覆盖边界与随机操作数及多种 mask，同拍采样并比较 io_out 全部 64 位，确认全部声明样本完成后结清本场景。"
    status: active
  - id: S-LOGIC-OR
    requirement: A-LOGIC-OR
    stimulus: "上游生产者角色在 io_cmd=0xA 下施加 0、全 1、交替位、单比特及随机 io_lhs/io_rhs，并配合 0x00、0xFF、单字节与多字节 mask。"
    expected: "未掩码结果为按位或（RTL 实现为 (io_lhs & io_rhs) | (io_lhs ^ io_rhs)）；套字节掩码后 io_out 在 mask=1 字节等于或结果对应字节，其余字节等于 io_lhs 对应字节。"
    oracle: "AMOALU/AMOALU.sv#L19-L21,L57-L58 的推断按位或语义（inferred）；命令编码待确认（O-CMD-ENC）。"
    completion: "覆盖边界与随机操作数及多种 mask，同拍采样并比较 io_out 全部 64 位，确认全部声明样本完成后结清本场景。"
    status: active
  - id: S-CMP-NARROW-P1
    requirement: A-CMP-NARROW
    stimulus: "上游生产者角色在 io_cmd 分别取 0xC/0xD/0xE/0xF 下施加 8 个单字节 mask（0x01..0x80），io_lhs/io_rhs 在每个选中字节 lane 覆盖 lhs<rhs、lhs=rhs、lhs>rhs 及有符号/无符号符号位相反边界（0x80 与 0x7F）。"
    expected: "按选中字节 lane 的有符号/无符号比较结果决定 less；min（0xC/0xE）在 less=1 时返回 io_lhs、否则返回 io_rhs，max（0xD/0xF）在 less=1 时返回 io_rhs、否则返回 io_lhs；再套字节掩码。"
    oracle: "AMOALU/AMOALU.sv#L17-L22,L59-L99 的推断 8 位 lane 比较与选择语义（inferred）；编码与合法 lane 规则待确认。"
    completion: "覆盖全部 8 个字节 lane、4 个命令与 <,=,> 关系及 signed/unsigned 符号边界，同拍采样并比较 io_out 全部 64 位，结清全部 lane/cmd 组合后完成本场景。"
    status: active
  - id: S-CMP-NARROW-P2
    requirement: A-CMP-NARROW
    stimulus: "上游生产者角色在 io_cmd 分别取 0xC/0xD/0xE/0xF 下施加连续 16 位 lane mask（0x03、0x0C、0x30、0xC0），io_lhs/io_rhs 在每个选中半字 lane 覆盖 <、=、> 及符号边界（0x8000 与 0x7FFF）。"
    expected: "按选中 16 位 lane 的有符号/无符号比较结果决定 less，按 min/max 规则选择 io_lhs 或 io_rhs 后套字节掩码；全部 64 位逐位一致。"
    oracle: "AMOALU/AMOALU.sv#L17-L22,L86-L99 的推断 16 位 lane 比较与选择语义（inferred）；合法 mask 域待确认。"
    completion: "覆盖全部 4 个 16 位 lane、4 个命令与 <,=,> 关系及符号边界，同拍采样并比较 io_out 全部 64 位，结清全部 lane/cmd 组合后完成本场景。"
    status: active
  - id: S-CMP-NARROW-NONCONTIG
    requirement: A-CMP-NARROW
    stimulus: "上游生产者角色在 io_cmd in {0xC..0xF} 下施加非连续 popcount=2 mask（如 0x05、0x11、0xAA），观察 mask[0]/[2]/[4]/[6] 多位置位或均未置位时的 16 位 lane 比较路径。"
    expected: "按 RTL 推断，Mux1H 对置位的 mask[0]/[2]/[4]/[6] 对应 lane 比较结果做按位或，均未置位时 less=0；但非连续 mask 是否合法未确认，当前不作为正常功能通过依据。"
    oracle: "AMOALU/AMOALU.sv#L17-L22,L86-L99 的推断 Mux1H 行为；合法 mask 域缺生产者合同（open，O-MASK-DOMAIN）。"
    completion: "待用户提供合法 mask 集合与生产者合同后，决定补定向比较或按上游出域处置；关闭前保持 deferred 与 gap，不纳入正常功能通过计数。"
    status: deferred
    reason: "合法 mask 域未确认（O-MASK-DOMAIN）；非连续 popcount=2 mask 的 Mux1H OR/零路径是否属于要求未确认，不能作为正常功能激励扩大覆盖，也不能删除该行为记录"
  - id: S-CMP-WIDE-64
    requirement: A-CMP-WIDE
    stimulus: "上游生产者角色在 io_cmd in {0xC..0xF} 下施加 popcount>=4 且 mask[4]=1 的 mask（如 0xF0、0xFF、0x1F），io_lhs/io_rhs 覆盖 bit63 符号位相反、高 32 位相等而低 32 位不同、完全相等及大小关系。"
    expected: "mask[4]=1 时比较完整 64 位：有符号命令按 64 位有符号比较、无符号命令按 64 位无符号比较决定 less，min/max 按规则选择 io_lhs 或 io_rhs 后套字节掩码。"
    oracle: "AMOALU/AMOALU.sv#L17-L22,L100-L108 的推断 64 位比较语义（inferred）；宽比较选择依据待设计 owner 确认（O-WIDE-CMP）。"
    completion: "覆盖 4 个比较命令、mask[4]=1 的多组 mask 与 64 位符号/大小边界，同拍采样并比较 io_out 全部 64 位，记录宽比较选择依据后结清本场景。"
    status: active
  - id: S-CMP-WIDE-32
    requirement: A-CMP-WIDE
    stimulus: "上游生产者角色在 io_cmd in {0xC..0xF} 下施加 popcount>=4 且 mask[4]=0 的 mask（如 0x0F、0x2F、0xC3），并覆盖 mask[2]=1 与 mask[2]=0 两类，io_lhs/io_rhs 在 bit31/bit32 及低 32 位构造大小与符号边界。"
    expected: "mask[4]=0 时比较 io_lhs[31:0] 与 io_rhs[31:0]：有符号命令按 32 位有符号、无符号命令按 32 位无符号决定 less，mask[2] 取值不改变该选择；min/max 选择 io_lhs 或 io_rhs 后套字节掩码。"
    oracle: "AMOALU/AMOALU.sv#L17-L22,L100-L108 的推断低 32 位比较语义（inferred）；mask[4]/mask[2] 选择合同待确认（O-WIDE-CMP）。"
    completion: "覆盖 mask[4]=0 且 mask[2]=0/1、4 个比较命令与 32 位符号/大小边界，同拍采样并比较 io_out 全部 64 位，记录 mask[2] 未改变选择的结论后结清本场景。"
    status: active
  - id: S-CMP-ODD
    requirement: A-CMP-ODD
    stimulus: "上游生产者角色在 io_cmd in {0xC..0xF} 下施加 popcount=0（mask=0x00）与 popcount=3 的代表 mask（如 0x07、0x38、0xE0），配合不同 io_lhs/io_rhs。"
    expected: "按 RTL 推断 narrowLessResult=0（less=0），min 命令（0xC/0xE）返回 io_rhs，max 命令（0xD/0xF）返回 io_lhs，再套字节掩码；合法 mask 域尚未确认，仅作推断刻画，不作为正常功能通过依据。"
    oracle: "AMOALU/AMOALU.sv#L17-L22,L59-L99 的推断 less=0 路径（inferred，合法域 open，O-MASK-DOMAIN）。"
    completion: "覆盖 popcount=0 与 3 的代表 mask 及 4 个比较命令，同拍采样并比较全部字节通道，记录合法域 open 后结清本场景的刻画义务；关闭合法域前不并入正常功能 PASS 依据。"
    status: active
  - id: S-CMD-DEFAULT
    requirement: A-CMD-DEFAULT
    stimulus: "上游生产者角色在 io_cmd 分别取 0x0..0x7 下施加多种 mask（0x00、0xFF、单字节、多字节）及互不相同的 io_lhs/io_rhs。"
    expected: "按 RTL 推断这些命令进入 minmax 默认分支且选择条件恒为 0，未掩码结果为 io_rhs，套字节掩码后 mask=1 字节等于 io_rhs 对应字节、mask=0 字节等于 io_lhs 对应字节；这些命令是否合法未确认，仅作推断刻画。"
    oracle: "AMOALU/AMOALU.sv#L17-L22,L57-L58,L100-L112 的推断默认分支行为（inferred）；命令编码来源待确认（O-CMD-ENC）。"
    completion: "覆盖 cmd=0x0..0x7 全部 8 个码与多种 mask/操作数，同拍采样并比较 io_out 全部 64 位，记录合法域 open 后结清本场景的刻画义务；编码来源确认前不并入正常功能 PASS 依据。"
    status: active
  - id: S-UNMASKED
    requirement: A-UNMASKED
    stimulus: "当前生成模块 AMOALU.sv 没有 out_unmasked 端口，本层无法驱动或采样该输出；待上层消费者/设计 owner 确认是否需要该字段及是否重新导出后再定义激励。"
    expected: "当前 DUT 边界不可观察，无法定义独立 expected；Chisel 声明 out_unmasked = out 不能替代端口级硬件观察。"
    oracle: "AMOALU/AMOALU.scala#L40,L119 仅声明内部输出；无独立消费者合同（open，O-UNMASKED）。"
    completion: "保持未证明与 deferred；只有上层确认不需要该字段或重新导出后补端口级观察与比较，才能关闭本场景。"
    status: deferred
    reason: "当前生成 RTL 未导出 out_unmasked，缺少观察端口（O-UNMASKED）；需上层消费者或设计 owner 确认归属与是否重新导出后补测，确认前不得算作已证明"
```

## 观察点、独立预期与完成义务

观察点统一为真实 DUT 输出端口 `io_out[63:0]` 的同拍组合快照，并与同拍输入端口
`io_mask`/`io_cmd`/`io_lhs`/`io_rhs` 一起保存；不存在其他导出输出或状态观察点。
独立预期由按硬件语义实现的参考算法给出：字节掩码合并、窄/宽 lane 加法、按位逻辑、
lane 比较与 min/max 选择均按 `ut_project/docs/spec/design/AMOALU.md` 的 requirement
语义计算，不读取 DUT 内部信号或仿真器内部值，也不照抄 RTL 的边界表达式；但由于缺少
独立规格，本 oracle 仍标为 `inferred`。比较时必须逐位核对全部 64 位，并在同一场景
中保留能区分代表性错误算法的样本；完成义务包括覆盖声明样本、全部声明 lane/命令/
关系组合、重复输入一致性和无未比较字节，不能以退出码、bin 命中或标签代替比较。

## 一致性自检与未证明范围

后续覆盖实现与测试需对账：设计规格的行为族、13 条 requirement、本文件场景 ID 与
behavior_matrix 条目之间无孤立引用；每条 requirement 至少有一个场景或显式范围承接；
status 取值符合 `planned/gap/na/out-of-domain` 与 `active/deferred/out-of-domain`
并给非正常状态写明 reason；本阶段不得出现尚未执行的 pass/fail。机械自检只证明账目
一致，不证明 oracle 语义、合法激励或实际比较已经正确执行。

尚未分类项：io_cmd[4:0] 的 0x10..0x1F 尚未在行为要求或场景中分类（RTL 与 0x0..0x7 一样
落入 minmax 默认分支返回 rhs，但缺少独立编码定义，保持 open；覆盖实现以 ignore bin 单列，
不并入正常功能通过计数）。其余端口输入域已归入上述命令族与 mask popcount 分类；未确认的
是合法域与编码含义，不把未知行为写成出域。残余与未证明范围包括：O-CMD-ENC 命令编码未确认、
O-MASK-DOMAIN 合法 mask 域未确认（非连续/未对齐 mask、popcount 0/3 与 popcount>=4
选择）、O-WIDE-CMP 宽比较 mask[4] 选择依据未确认、O-UNMASKED 输出不可观察、O-DOC
缺少独立规格、O-ACCEPTANCE 硬件通过口径未确认。上述项在独立资料确认前保持
`inferred`/`open` 与 gap/deferred 处置，不进入“已通过”计数。
