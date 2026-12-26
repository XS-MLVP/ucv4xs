
# LoadUnitS0 验证规格

## 1. 范围、依据与阶段边界

本验证规格承接 `ut_project/docs/spec/design/LoadUnitS0.md`（sha256 `ef1a9bf9dbfbdfbaa0b95d9b46ace524b5ca86cb189aca2a775ca4554fc476b2`）的 12 个 behavior_groups、25 条 requirements 与 25 个 checkpoints。本轮 `UTProject(action="inspect")` 复核：DUT=`LoadUnitS0`，`document_mode=derive`，`documents={}`，design_spec=`docs/spec/design/LoadUnitS0.md`，verification_spec=`docs/spec/verification/LoadUnitS0.md`。没有独立需求或接口合同文件，全部要求保持 `inferred`（22 条）或 `open`（R-LEGAL-DOMAIN、R-RESET-UNDEF、R-OBS-PORT 3 条）。

本阶段只维护场景与类别 × 结果域矩阵：`planned` 是待执行计划而不是 PASS，不填写尚未执行的 `pass/fail`；独立判据或观察不足的项保留 `gap`，出本层责任或生成裁剪的项记 `out-of-domain`，不适用结果域记 `na` 并写理由。测试 API、fixture 与用例名称留待后续阶段，不作为本阶段的信号说明。

## 2. 硬件事务语义与有效相位

| 事务类 | 生产者与 DUT 输入端口 | 生效 / 接受条件 | 接收端与采样点 | 时间属性 |
|---|---|---|---|---|
| 四 lane 输入接受 | 上游生产者驱动 `io_unalignTail_valid`、`io_replay_valid`、`io_fastReplay_valid`、`io_ldin_valid` 及对应 `*_bits_*`，并驱动 `io_lrqAllocIndex` | 仅在 `posedge clock` 且对应 `valid && ready` 上升沿记一次接受；无输入缓冲；`io_dcacheReq_ready=0` 时所有源 ready=0 | DUT 为接收端；下游在后续有效拍核对结果 | 握手；ready 为组合输出 |
| `pipeOut` 接收端 | 输入经同拍组合仲裁/派生，内部 `pipeIn_valid=arb.out_valid & io_dcacheReq_ready` | `pipeIn_valid=1` 的上升沿载入 `io_pipeOut_bits_*`；`pipeIn_valid=0` 上升沿使 `io_pipeOut_valid<=0` | 下游在下一拍上升沿后、仅 `io_pipeOut_valid=1` 时检查 `io_pipeOut_bits_*` | 单周期寄存器事件；无下游 ready、无 flush/kill |
| 组合请求输出 | 同拍由输入产生并出现在 `io_tlbReq_*`、`io_dcacheReq_*`、`io_sqSbForwardReq_*`、`io_uncacheForwardReq_*`、`io_mshrForwardReq_*`、`io_tldForwardReq_*`、`io_uncacheBypassReq_*`、`io_wakeup_*`、`io_lrqAlloc_*`、`io_is128Req` | 在发起该组合的同一拍上升沿前比较；各 `valid=1` 有效拍的有效相位见各场景；`io_tlbReq_valid` 受 `io_dcacheReq_ready` 门控，`io_is128Req` 的 `io_unalignTail_valid` 分支不被 ready 门控 | 接收端在同一拍上升沿前检查有效 `valid` 与字段；无效拍/反压拍不当作已发射事务 | 组合传播 |
| 空拍 / 反压保持 | `pipeIn_valid=0` 时下一拍 `io_pipeOut_valid=0` | 空拍与反压拍不产生有效载荷比较；`io_pipeOut_bits_*` 寄存器理论保持但仅在 valid=1 时可观察 | 接收端只核对 valid 与有效拍；无效拍数据保持见 gap | 保持电平但受有效相位门控不可直接观察 |
| 异步复位 | 外部在任意时刻拉高 `reset` | 异步清 `io_pipeOut_valid=0`；`io_pipeOut_bits_*` 与 perf 寄存器无复位 | 接收端在 reset 拉高后立即确认 `io_pipeOut_valid=0`；释放后上升沿按 `pipeIn_valid` 更新 | 异步事件后同步更新 |
| perf 事件 | `io_perf_0_value[5:0]` 对应 `pipeIn_valid` 1 位事件；`io_perf_1_value[5:0]` 对应 `arb.out_valid & ~io_dcacheReq_ready` 1 位事件 | 经两级上升沿延迟的脉冲，高 5 位恒 0，非累计计数，无复位 | 接收端在事件后第二拍上升沿检查；复位后前两拍不比较 | 单周期延迟脉冲 |

`io_replay_valid=0` 时 `io_replay_ready` 仍可能为 1，属 don't-care 组合值，不作为接受事件；无 lane 有效时仲裁输出默认常量（如 `entrance=0x80`）不属于有效事务，不作期望。

## 3. 类别 × 结果域矩阵

| 类别（行为族） | 正常完成 / 发射 | 反压阻塞 | 复位 / 初始 | 抑制 / 丢弃 / 门控 | 同拍多源 / 跨 lane | 裁剪 / 未证实 / 出域 |
|---|---|---|---|---|---|---|
| G-LANE | planned：S-LANE-ENTR、S-LANE-LDIN-ADDR、S-LANE-LDIN-OP、S-LANE-FIELDS | planned：S-LANE-ENTR、S-LANE-FIELDS 反压拍无接受且不更新 | na：本类无独立复位语义，复位输出由 G-REG/G-LEGAL 承接 | planned：S-LANE-FIELDS 强制常量且未选中 lane 不泄漏 | planned：S-LANE-FIELDS 同拍竞争选源 | gap：S-LANE-LDIN-ADDR/OP/FIELDS 合法域与 OBS-04/05/06 |
| G-ORDER | planned：S-ORDER-SPLIT、S-ORDER-YOUNG | planned：S-ORDER-SPLIT/YOUNG 反压拍无接受 | na：组合判定无状态复位 | planned：S-ORDER-YOUNG 更年轻 replay 本拍丢弃 | planned：S-ORDER-YOUNG replay+ldin 同拍 | gap：S-ORDER-SPLIT entrance[1]/ringGreater 独立合同待确认 |
| G-ARB | planned：S-ARB-PRIO | planned：S-ARB-READY | na：仲裁无复位状态 | na：仲裁无抑制结果域 | planned：S-ARB-PRIO 可生成请求组合 | gap：S-ARB-PRIO 多源生产可达性与 S-ARB-READY 合法保持待确认 |
| G-ALIGN | planned：S-ALIGN-MATRIX、S-ALIGN-CROSS | planned：S-ALIGN-MATRIX/CROSS 反压拍不比较 | na：组合派生无复位 | planned：S-ALIGN-CROSS crossBank 抑制 wakeup | planned：S-ALIGN-CROSS upBound 按 lane 优先级来源 | na：无额外裁剪域，inferred 限制见 oracle |
| G-128 | planned：S-128-IS128 | planned：反压拍 unalignTail 分支 | na：无复位状态 | planned：noAlignCheck 与非 128 分支 | planned：S-128-IS128 跨 8B/16B 与 lane 组合 | out-of-domain：DCache 128 位消费约定在外部 |
| G-TLB | planned：S-TLB-REQ、S-TLB-FIELDS | planned：S-TLB-REQ ready=0 时 valid=0 | na：组合输出无复位 | planned：fastReplay 不发起 tlbReq | planned：fastReplay+ldin 跨 lane 组合 | gap：OBS-10 未导出字段与 OBS-15 fromHwPrefetch 冲突 |
| G-DCACHE | planned：S-DCACHE-REQ、S-DCACHE-FIELDS | planned：valid 不按 ready 门控但反压不更新 pipeOut | na：组合输出无复位 | planned：prefetch_i/uncacheReplay 抑制 DCache | planned：四 lane 来源字段 | gap：OBS-11 未导出字段与 cmd/instrtype 独立编码 |
| G-FWD | planned：S-FWD-SQSB、S-FWD-REPLAY | planned：ready=0 不产生 forward | na：组合输出无复位 | planned：低优先级 replay/ldin 不触发 forward | planned：replayHi 与 replayLo/ldin 对比 | gap：OBS-07/08/09 未导出字段 |
| G-WAKEUP | planned：S-WAKEUP | planned：ready=0 无 need | na：组合输出无复位 | planned：crossBank 抑制 wakeup | planned：need0>…>needScalar 优先级 | gap：OBS-12 未导出字段 |
| G-REG | planned：S-REG-PIPEOUT、S-PERF、S-LRQALLOC | planned：反压不更新 pipeOut、perf 反压事件 | planned：S-CLK-RESET/S-REG-PIPEOUT 异步清 valid；gap：数据/perf 复位见 S-RESET-UNDEF | na：无 flush/kill | planned：连续/间隔序列与 lrqAlloc | gap：S-REG-PIPEOUT-HOLD 保持不可观察、S-RESET-UNDEF |
| G-LEGAL | planned：S-CLK-RESET、S-HANDSHAKE | planned：S-HANDSHAKE、S-ARB-READY | planned：S-CLK-RESET | na：无抑制域 | planned：S-HANDSHAKE 多源接受记账 | gap：S-LEGAL-DOMAIN、S-RESET-UNDEF 缺独立合同 |
| G-OBS | planned：已导出字段随各行为场景比较 | planned：各场景有效相位门控 | na：无独立复位域 | planned：各场景强制常量/裁剪来源对照 | planned：S-TLB-REQ/FIELDS 等跨 lane 对照 | gap：S-OBS-PORT 未关闭 OBS-01..18；out-of-domain：S-OBS-PORT-DOMAIN、S-DOWNSTREAM-RESP |

## 4. 等价类划分与定向 / 抽样理由

| 类 / 组合 ID | 合法前提与历史 | 合并 / 拆分依据 | 正确 / 错误差异 | 比较位置（计划） | 状态 |
|---|---|---|---|---|---|
| EQ-LANE-SRC | 合法复位后单路线 valid 被 accepted | 四输入 lane 编码互异，按源身份拆分 | 正确 source 编码 vs 透传错误编码或把空拍默认当事务 | S-LANE-ENTR pipeOut entrance | planned |
| EQ-LDIN-ADDR | ldin 接受，src_0/imm 边界 | 50 位 vaddr 与 64 位 fullva 独立截断拆两类 | 独立取模 vs 用 fullva[49:0] 代替 vaddr | S-LANE-LDIN-ADDR | planned |
| EQ-LDIN-OP | ldin 接受，fuOpType 的 size/pf 位 | size 与 mask/prefetch 操作码分维度 | 16 位截断/符号扩展 vs 31 位不截断或错位 | S-LANE-LDIN-OP | planned |
| EQ-LANE-FIELDS | 各 lane 合法载荷单发与竞争 | 按 lane 强制常量与透传字段分组 | 选中源字段一致 vs 未选中 lane 泄漏 | S-LANE-FIELDS | planned |
| EQ-REPLAY-AGE | replay+ldin 同拍，flag 0/1 与 7 位回绕边界 | 按 hi/lo 与 ring 年龄类合并，不枚举全部 256 | ringGreater 正确 vs 普通数值比较忽略 flag | S-ORDER-SPLIT/YOUNG | planned |
| EQ-ARB-COMB | 四输入 valid 与 ready 取值 | 只枚举可由合法输入生成的请求组合；replayHi/replayLo 由 entrance[1] 互斥 | 固定优先级唯一选中 vs 反转优先级/同时接受 | S-ARB-PRIO/READY | planned |
| EQ-ALIGN-BOUND | size 0..7 × vaddr[3:0] 边界 | 按对齐等价类与 upBound=15/16 边界，不叠全覆盖其他字段 | align/upBound 正确 vs size>=4 只查低位 | S-ALIGN-MATRIX/CROSS | planned |
| EQ-CROSS-BANK | 跨 8B 未跨 16B、跨 16B、noAlignCheck | 按跨 bank 边界与 128 位条件拆分 | crossBank=~noAlignCheck&upBound[4] vs 忽略 noAlignCheck | S-ALIGN-CROSS、S-128-IS128 | planned |
| EQ-TLB-CROSS | unalignTail/replayHi/replayLo/ldin 与 fastReplay+ldin | 按 valid 源列表与 vaddr 选择链拆分 | vaddr 链取 ldin 而 fullva 取 arb.out vs 全部取 arb.out | S-TLB-REQ/FIELDS | planned |
| EQ-DCACHE-SUPPRESS | prefetch_i/prefetch_r/uncacheReplay/普通 load | 按抑制域与命令编码拆分 | 抑制条件正确 vs 用 ready 门控 valid 或漏抑制 | S-DCACHE-REQ/FIELDS | planned |
| EQ-FWD-GATE | replayHi/lo/ldin 同字段置位 | 按高优先级 replay 门控拆分 | 仅 replayHi 接受触发 forward vs 低优先级也触发 | S-FWD-SQSB/REPLAY | planned |
| EQ-WAKEUP-PRIO | 多 scalar lane 接受与 crossBank 边界 | 按 need 优先级与 crossBank 抑制分组 | 优先级选择与抑制正确 vs 被阻塞 lane 参与选择 | S-WAKEUP | planned |
| EQ-REG-SEQ | 连续/间隔/反压/异步复位序列 | 按单深度更新与 valid 相位，不枚举无限历史 | valid 随 pipeIn_valid 与异步清 0 vs 同步清或反压更新 | S-REG-PIPEOUT、S-CLK-RESET | planned |
| EQ-PERF-DELAY | pipeIn_valid 与反压事件多拍 | 按两级延迟脉冲与复位后两拍未知 | 两拍延迟脉冲 vs 累计计数或当拍对齐 | S-PERF | planned |
| EQ-HANDSHAKE-BP | 四输入 valid × ready 组合 | 按握手接受唯一记账与反压阻塞 | valid&ready 接受 vs 组合 valid 当接受 | S-HANDSHAKE、S-ARB-READY | planned |

大空间定向 / 抽样理由：仲裁按四路输入 `valid` 与 `replay.entrance[1]` 可生成的请求组合定向枚举（`replayHi`/`replayLo` 由 `entrance[1]` 互斥，不把不可生成的五路位图当作合法激励，也不把端口压力当作生产可达）；align 覆盖 size × `vaddr[3:0]` 的边界等价类（对齐/非对齐、upBound=15/16、`vaddr[3]`），不展开所有字段的全笛卡尔积；50/64 位地址与 16 位 mask 仅取 0、全 1、进位/回绕、符号位与单比特类代表值，不穷举；7 位 lqIdx 与 flag 取相等/大于/小于/回绕边界类；多 lane 载荷用单 lane 全字段 + 多 lane 源身份交叉，不枚举 5 lane × 全字段笛卡尔积。约束随机归后续随机阶段（当前不声称已执行）。

## 5. 独立 oracle、身份与粒度

| 场景 / 要求 | oracle 来源与状态 | 适用域与身份 / 粒度 | 代表性错误算法 | 正 / 负对照计划（后续实现） |
|---|---|---|---|---|
| S-LANE-ENTR | 独立 entrance 静态编码表，inferred | 源身份 → 8 位编码 | 直接透传 fastReplay entrance；把默认 0x80 当有效事务 | 正：合法单 lane；负：错误编码表期望须被 checker 拒绝 |
| S-LANE-LDIN-ADDR | 独立整数算术，inferred | vaddr 50 位、fullva 64 位分别取模，粒度 1B | 用 fullva[49:0] 代替 vaddr；忽略 imm[11] 符号 | 正：边界组合；负：错误公式期望须失败 |
| S-LANE-LDIN-OP | 独立 genVWmask / opcode 表，inferred（OBS-06 open） | 16B mask 截断、size=fuOpType[3:1] | 31 位移位不截断；把 fuOpType[0] 当 size 位 | 正：size×opcode；负：不截断模型须被拒绝 |
| S-LANE-FIELDS | 逐 lane 强制常量与透传表，inferred | 字段身份与选中源 | 未选中 lane 字段泄漏；replay 透传非零 paddr | 正/负对照计划同左 |
| S-ORDER-SPLIT/YOUNG | 独立 hi/lo 与 ringGreater 模型，inferred | lqIdx 7 位 + flag 环身份 | 普通数值比较忽略 flag；无条件接受 lo | 正：边界类；负：数值比较模型须失败 |
| S-ARB-PRIO/READY | 独立固定优先级与 ready 模型，inferred | 请求向量由 4 输入派生 | 反转优先级；反压时 ready=1 | 正：可生成组合；负：错误优先级须被拒绝 |
| S-ALIGN-MATRIX/CROSS、S-128-IS128 | 独立 align/upBound 布尔模型，inferred | 16B bank 与字节偏移 | size>=4 只查 vaddr[2:0]；忽略 noAlignCheck | 正：边界类；负：错误边界须失败 |
| S-TLB-REQ/FIELDS | 独立源选择与字段编码，inferred；fromHwPrefetch OBS-15 冲突 | TLB 字段与跨 lane 来源 | vaddr 取 arb.out；fromHwPrefetch 忽略 pftType[1] | 正：单源/跨 lane；负：OBS-15 差异保留 open |
| S-DCACHE-REQ/FIELDS | 独立抑制与字段编码，inferred；cmd 差异保留 | cmd 位域与 vaddr/mask/lqIdx | ready 门控 dcacheReq.valid；漏抑制 uncacheReplay | 正：抑制组合；负：错误抑制须被拒绝 |
| S-FWD-SQSB/REPLAY | 独立门控与字段映射，inferred | forward valid 与身份 | replayLo/ldin 也触发 forward | 正：高/低优先级对比；负：错误门控须失败 |
| S-WAKEUP | 独立 need/优先级模型，inferred | pdest 与 scalar/非 scalar | 忽略 crossBank 抑制；用被阻塞 lane 的 need | 正：优先级组合；负：错误选择须失败 |
| S-REG-PIPEOUT/PERF/LRQALLOC/CLK-RESET/HANDSHAKE | 独立单深度寄存器 / 两级延迟 / firstIssue / 握手模型，inferred | 周期相位与事务身份 | 同步复位；累计 perf；arb.out 身份用于 lrqAlloc | 正：相位序列；负：错误相位须失败 |
| S-LEGAL-DOMAIN、S-RESET-UNDEF、S-OBS-PORT | 无独立合同，open / gap | 不编造判据 | 不适用 | 取得 owner 文件后补齐正负对照 |

独立 oracle 不读取 DUT 内部 wire 或复制 RTL 边界表达式；identity、单位与粒度按输入侧建立（50 位 vaddr、64 位 fullva、16 位 mask、7 位 lqIdx、8 位 pdest）。上述正 / 负对照与 checker 均为后续实现计划，本阶段未执行，不构成已通过证据。

## 6. 每条要求的场景承接

| 要求 | 场景 | 处置 |
|---|---|---|
| R-LANE-ENTR | S-LANE-ENTR | active / planned |
| R-LANE-LDIN | S-LANE-LDIN-ADDR、S-LANE-LDIN-OP | active / planned |
| R-LANE-FIELDS | S-LANE-FIELDS | active / planned |
| R-ORDER-SPLIT | S-ORDER-SPLIT | active / planned |
| R-ORDER-YOUNG | S-ORDER-YOUNG | active / planned |
| R-ARB-PRIO | S-ARB-PRIO | active / planned |
| R-ARB-READY | S-ARB-READY | active / planned |
| R-ALIGN | S-ALIGN-MATRIX | active / planned |
| R-ALIGN-CROSS | S-ALIGN-CROSS | active / planned |
| R-128 | S-128-IS128 | active / planned |
| R-TLB-REQ | S-TLB-REQ | active / planned |
| R-TLB-FIELDS | S-TLB-FIELDS | active / planned |
| R-DCACHE-REQ | S-DCACHE-REQ | active / planned |
| R-DCACHE-FIELDS | S-DCACHE-FIELDS | active / planned |
| R-FWD-SQSB | S-FWD-SQSB | active / planned |
| R-FWD-REPLAY | S-FWD-REPLAY | active / planned |
| R-WAKEUP | S-WAKEUP | active / planned |
| R-REG-PIPEOUT | S-REG-PIPEOUT、S-REG-PIPEOUT-HOLD | active planned + deferred gap（保持不可观察） |
| R-PERF | S-PERF | active / planned |
| R-LRQALLOC | S-LRQALLOC | active / planned |
| R-CLK-RESET | S-CLK-RESET | active / planned |
| R-HANDSHAKE | S-HANDSHAKE、S-DOWNSTREAM-RESP | active planned + out-of-domain（下游响应） |
| R-LEGAL-DOMAIN | S-LEGAL-DOMAIN | deferred / gap |
| R-RESET-UNDEF | S-RESET-UNDEF | deferred / gap |
| R-OBS-PORT | S-OBS-PORT、S-OBS-PORT-DOMAIN | deferred gap + out-of-domain（裁剪端口） |

## 7. 未分类项、gap 与残余

- 缺独立依据（R-LEGAL-DOMAIN、R-RESET-UNDEF、R-OBS-PORT）：全部 25 条要求保持 inferred/open；不把 RTL 观察或本轮自写规格当 confirmed。需用户/owner 提供本地独立接口与消费者合同后按 `provided` 模式重启。
- 合法域与生产可达：上游 valid/bits 在 ready=0 时是否保持、未使用字段、replay+ldin 同拍身份/年龄、imm[63:12]/src_0[63:50] 与异常位合法值未确认；仲裁组合按端口可生成输入建模，生产可达性保持 gap。
- 独立判据冲突：OBS-15 `fromHwPrefetch` 在 RTL 与验证侧摘要不一致；TLB/DCache cmd 与 Scala 枚举定义缺失；`lrqAlloc` 生成条件与 Scala 的编码等价性待确认。这些字段只作 RTL 候选，不作独立正确性证明。
- 观察不足：OBS-04..18 未导出/截断字段无合法观察路径；`pipeOutBits_*` 在 `io_pipeOut_valid=0` 拍的保持语义因有效相位门控不可观察（S-REG-PIPEOUT-HOLD 记 deferred/gap）；不按端口现状改小要求，不静默补零。
- 出域：OBS-13 缺失端口/lane（prefetchReq 等）归生成流程/上层；下游 TLB/DCache/SQ/Sbuffer/MSHR/TLD/uncache 响应、LRQ 实际分配与 S1–S4/DataPath 后续处理不属于本层观察。
- 未分类输入 / 字段 / 历史：无未归类的行为族或要求；上述待确认项已逐项归入 deferred/gap/out-of-domain，不作为通过范围。

## 8. 实现与检查（后续阶段约束）

- 后续测试按场景使用 `@pytest.mark.scenario("S-...")` 关联；标签只声明关联，不代表已比较。
- checker 使用独立输入历史 / 独立公式 / 独立模型，在有效相位采样并逐字段比较；完成义务包括逐事务恰一次、接受事件与 pipeOut 出现次数对账、有限窗口内无额外/缺失事务与禁止副作用（crossBank 抑制 wakeup、低优先级 replay 不触发 forward、反压拍不更新 pipeOut、未接受拍不产生 lrqAlloc）。
- coverage 组按行为族 × 结果域建立 bin；一致性自检代码将核对 requirement↔behavior_group↔checkpoint↔scenario↔matrix 的账目一致、非 planned 项 reason 非空、不把 planned/标签/bin 命中当 pass；本阶段尚未实现或运行这些代码。

### 8.1 基础事务 API 的最小合法事务与独立判据

基础事务 API 位于 `ut_project/transactions.py` 与 `env/agent.py`：`LaneRequest` 校验未知/缺失字段、字段类型和导出位宽（不以缺省零补齐缺失字段）；`submit()` 表示请求发射（返回任务，在 `valid&&ready` 接受沿才完成），`offer()` 等待接受并返回 `AcceptedTransaction` 句柄，`receive(handle)` 返回该接受沿快照的不可变 `PipeOutResponse`，`finish()` 只核对完成义务、不补响应或复位。测试不直接操作物理引脚，不在 `Execution` 内额外 Step。

为后续基础 API 测试确定的最小合法事务与独立固定答案/性质见 `ut_project/minimal_oracle.py` 的 `MINIMAL_LEGAL_CASES`（每个 payload 完整显式列出，不依赖缺省补零）：

| case | lane | 关键覆盖值 | 独立 expected（节选） |
|---|---|---|---|
| unalign_tail_min | unalign_tail | vaddr/fullva=0x40, mask=0x0F, paddr=0x30, uop_robIdx_value=0x11 | entrance=0x01, size=4, noQuery=0, align=0, unalignHead=0 |
| replay_hi_min | replay | entrance=0x02, vaddr/fullva=0x80, size=0, mask=0x01 | entrance=0x02, pftType/pftCoh/paddr=0, align=1, unalignHead=0 |
| replay_lo_min | replay | entrance=0x00, vaddr/fullva=0x100, size=0 | entrance=0x08, pftType/pftCoh/paddr=0, align=1 |
| fast_replay_min | fast_replay | entrance=0x13, vaddr/fullva=0x200, paddr=0x50 | entrance=0x17, noQuery=1, align=1 |
| ldin_min | ldin | src_0=0x1000, imm=0x10, fuOpType=0x2, robIdx_value=0x15, lqIdx_value=0x16, pdest=0x17 | entrance=0x40, vaddr/fullva=0x1010, size=1, mask=0x3, instrType=1, pftType=2, pftCoh=0, noQuery=0, align=1, uop_fuOpType=2 |

以上 expected 来自 design/LoadUnitS0.md 的 R-LANE-ENTR/R-LANE-FIELDS/R-LANE-LDIN 与 verification 规格 S-LANE-ENTR/S-HANDSHAKE/S-REG-PIPEOUT 的固定答案/简单性质，不读取 DUT 输出或内部 wire；由于 R-LEGAL-DOMAIN 仍为 open，这些最小事务只声明为 inferred 候选（位宽合法、值保守），不冒充已确认的完整上游合法域。关闭可选参考模型阶段不取消这些独立 expected；全字段、边界与跨 lane 比较仍由后续场景完成。

## 9. 退出约定

本阶段退出：25 条要求全部有场景或明确范围承接，矩阵条目均使用 planned/gap/na/out-of-domain 且非 planned 写清 reason，不填写未执行 pass/fail。后续阶段实现并真实运行后，才在同轮运行与报告里以 run/nodeid 给出 pass/fail；未确认合同、未导出观察与未执行场景保持 gap/deferred/out-of-domain，不因工作流推进或覆盖命中而变成 PASS。

```yaml
kind: verification
dut: LoadUnitS0
behavior_matrix:
- scenario: S-LANE-ENTR
  outcome: 五类单 lane 发射与下一有效 pipeOut 源编码一致
  status: planned
- scenario: S-LANE-LDIN-ADDR
  outcome: ldin 50/64 位地址独立截断与边界算术
  status: planned
- scenario: S-LANE-LDIN-OP
  outcome: ldin size/mask/opcode 编码与 16 位截断
  status: planned
- scenario: S-LANE-FIELDS
  outcome: 四 lane 强制常量与透传、无跨 lane 泄漏
  status: planned
- scenario: S-ORDER-SPLIT
  outcome: replay hi/lo 接受与 ready 判定
  status: planned
- scenario: S-ORDER-YOUNG
  outcome: 同拍更年轻 replay 丢弃与 ldin 接受
  status: planned
- scenario: S-ARB-PRIO
  outcome: 五源固定优先级与可生成请求组合选中
  status: planned
- scenario: S-ARB-READY
  outcome: ready 位图、反压全阻塞与恢复
  status: planned
- scenario: S-ALIGN-MATRIX
  outcome: size×vaddr 低位 align 边界类
  status: planned
- scenario: S-ALIGN-CROSS
  outcome: 跨 16B upBound/crossBank/unalignHead 与 wakeup 抑制
  status: planned
- scenario: S-128-IS128
  outcome: is128Req 组合公式（含反压拍尾段）
  status: planned
- scenario: S-TLB-REQ
  outcome: TLB valid 源选择、vaddr 链与 checkfullva
  status: planned
- scenario: S-TLB-FIELDS
  outcome: TLB 操作码/超控字段与跨 lane 组合
  status: planned
- scenario: S-DCACHE-REQ
  outcome: prefetch_i/uncacheReplay 抑制 DCache
  status: planned
- scenario: S-DCACHE-FIELDS
  outcome: DCache cmd/instrtype/vaddr/mask/lqIdx 编码
  status: planned
- scenario: S-FWD-SQSB
  outcome: SQ/Sbuffer forward 常发与字段映射
  status: planned
- scenario: S-FWD-REPLAY
  outcome: 高优先级 replay forward/bypass 门控
  status: planned
- scenario: S-WAKEUP
  outcome: wakeup 有效性与 pdest 选择优先级
  status: planned
- scenario: S-REG-PIPEOUT
  outcome: pipeOut 更新、反压与复位时序
  status: planned
- scenario: S-PERF
  outcome: perf 两拍延迟脉冲与零扩展
  status: planned
- scenario: S-LRQALLOC
  outcome: lrqAlloc 仅 scalar ldin 接受触发
  status: planned
- scenario: S-CLK-RESET
  outcome: 异步清 pipeOutValid 与释放后更新
  status: planned
- scenario: S-HANDSHAKE
  outcome: valid&ready 接受记账与无伪握手
  status: planned
- scenario: S-REG-PIPEOUT-HOLD
  outcome: 空拍/反压后无效拍 pipeOutBits 保持
  status: gap
  reason: io_pipeOut_valid=0 拍的 pipeOutBits 保持无有效观察路径（有效相位门控），需 owner 确认无效拍载荷语义或提供可观察导出后补检查。
- scenario: S-LEGAL-DOMAIN
  outcome: 上游合法域约束与非法探针边界
  status: gap
  reason: 缺 owner 批准的上游接口/producer 合法域合同，无法独立确定合法前态与判据；取得文件并重启后补定向检查。
- scenario: S-RESET-UNDEF
  outcome: 复位后数据/性能寄存器与无效拍载荷语义
  status: gap
  reason: 缺 owner 对数据/perf 寄存器复位值及无效拍载荷是否 don't-care 的确认；需独立合同后定义判据。
- scenario: S-OBS-PORT
  outcome: 未导出/截断字段与消费者合同
  status: gap
  reason: 缺 TLB/DCache/SQ/Sbuffer/MSHR/TLD/uncache/IQ/性能消费者合同与生成裁剪说明，未导出字段无合法观察路径与判据。
- scenario: S-OBS-PORT-DOMAIN
  outcome: OBS-13 缺失端口/prefetchReq lane 行为
  status: out-of-domain
  reason: 生成 top 无 prefetchReq/fastReplayCanAccept/debugInfo/replacementUpdated/pfSource/pipeOut.ready 端口，属上层/生成裁剪范围，无合法激励与观察路径。
- scenario: S-DOWNSTREAM-RESP
  outcome: 下游协议响应与整机后续处理
  status: out-of-domain
  reason: TLB/DCache/SQ/Sbuffer/MSHR/TLD/uncache 响应、LRQ 实际分配与 S1–S4/DataPath 后续处理不在本 DUT 端口或责任内。
- scenario: S-LANE-LDIN-ADDR
  outcome: src_0[63:50]/imm[63:12] 非零高位合法域独立确认
  status: gap
  reason: 上游合法域未确认；场景按候选公式分别计算并覆盖高位非零样本，但不能确认非零高位属合法输入。
- scenario: S-LANE-LDIN-OP
  outcome: genVWmask 与 fuOpType 编码表独立确认（OBS-06）
  status: gap
  reason: 无独立 LSUOpType 编码表与 genVWmask 语义确认，仅按 RTL 候选推断，待 owner 合同。
- scenario: S-LANE-FIELDS
  outcome: OBS-04/05 未导出异常位与 exceptionVec 其余位
  status: gap
  reason: ldin 异常位恒 0 与 exceptionVec 仅 5 位无端口可独立验证，不能按观察到 0 判 PASS。
- scenario: S-ORDER-SPLIT
  outcome: replay entrance[1] 语义与 ringGreater 独立合同确认
  status: gap
  reason: replay 优先级编码与 ring 年龄公式仅有 RTL 候选，缺 owner 合同确认，仅作 inferred 场景计划。
- scenario: S-ARB-PRIO
  outcome: 多源同拍生产可达性确认
  status: gap
  reason: 端口可生成的请求组合按仲裁器模型枚举，但上游 producer 能否同拍产生该组合缺独立合同；不把端口压力当作生产可达。
- scenario: S-ALIGN-MATRIX
  outcome: prefetch/tail noAlignCheck 与 size>=4 语义独立确认
  status: gap
  reason: size 4..7 与 prefetch/尾段 noAlignCheck 语义仅有 RTL 候选，缺独立合同确认。
- scenario: S-TLB-FIELDS
  outcome: fromHwPrefetch 摘要/RTL 冲突独立确认（OBS-15）
  status: gap
  reason: RTL 输出 instrType[2]&~pftType[1] 与验证侧摘要 instrType[2] 冲突且无独立合同；仅记录 RTL 候选不判 PASS。
- scenario: S-DCACHE-FIELDS
  outcome: cmd/instrtype 编码独立确认
  status: gap
  reason: Scala TlbCmd/M_PFR 等常量定义未提供，RTL 编码与摘要存在差异；仅候选推断不判 confirmed。
- scenario: S-LRQALLOC
  outcome: lrqAlloc 生成条件编码等价性独立确认
  status: gap
  reason: Scala !isPrefetch(fuOpType) 与 RTL ~fuOpType[0] 的等价性未由独立编码表确认。
- scenario: S-CLK-RESET
  outcome: 同步复位、时钟门控与下降沿触发
  status: na
  reason: RTL 仅 posedge clock 与高有效异步 reset，无同步复位、时钟使能/门控或下降沿逻辑，该结果域不适用本 DUT。
- scenario: S-HANDSHAKE
  outcome: tlbReq/pipeOut 下游 ready 反压
  status: na
  reason: 生成 top 无 io_tlbReq_ready 或 io_pipeOut_ready 输入，DUT 不实现相应反压契约，无该结果域。
- scenario: S-LEGAL-DOMAIN
  outcome: 非法或未确认输入域探针
  status: out-of-domain
  reason: 合法域未确认，非法输入不构成功能反例；属 out-of-domain 待 owner 合同，不用于扩大合法激励。
- scenario: S-128-IS128
  outcome: DCache 128 位消费约定
  status: out-of-domain
  reason: is128Req 的下游 DCache 128 位消费不在本 DUT；本层只核对组合标记与 pipeOut 事务。
scenarios:
- id: S-LANE-ENTR
  requirement: R-LANE-ENTR
  stimulus: 合法复位后令 io_dcacheReq_ready=1。生产者在时钟上升沿前分别仅驱动 io_unalignTail_valid、io_replay_valid（entrance[1]=1 构造 replayHi）、io_replay_valid（entrance[1]=0
    且不被更年轻规则丢弃）、io_fastReplay_valid、io_ldin_valid 的单路 valid=1 与互相可区分的合法载荷，并给 *bits* 定位字段；另覆盖四路 valid=0 的空拍与 io_dcacheReq_ready=0
    的反压拍。仅在对应 valid&&ready 的上升沿记接受（握手），空拍/反压拍不得更新输出。
  expected: 被接受请求在下一拍 io_pipeOut_valid=1 时，io_pipeOut_bits_entrance[7:0] 等于源编码：unalignTail=0x01、replayHi=0x02、fastReplay={io_fastReplay_bits_entrance[7:3],io_fastReplay_bits_entrance[2:0]|0x04}、replayLo=0x08、ldin=0x40；空拍/反压拍
    io_pipeOut_valid 不置位且不比较载荷；无错源或额外事务。
  oracle: 独立 entrance 编码表（来源 design/LoadUnitS0.md R-LANE-ENTR，inferred，owner 编码确认 pending）；不读 DUT 内部 wire。代表性错误：直接透传 fastReplay
    entrance、把无有效默认 0x80 当事务。
  completion: 接收端在两拍窗口内于每个 io_pipeOut_valid=1 上升沿取 io_pipeOut_bits_entrance 与源身份对账：每个被接受单路请求恰出现一次且无额外有效拍；空拍/反压拍 io_pipeOut_valid=0；默认
    0x80 不作有效期望。
  status: active
- id: S-LANE-LDIN-ADDR
  requirement: R-LANE-LDIN
  stimulus: 合法复位后 io_dcacheReq_ready=1，仅驱动 io_ldin_valid=1 且 io_ldin_ready=1 的握手。覆盖 io_ldin_bits_src_0 与 io_ldin_bits_imm
    的边界等价类：src_0 高位[63:50]非零、低位进位跨越 bit49、低 50 位回绕（0x3FFFFFFFFFFF→0）、imm 正/负符号位（imm[11]）、imm[63:12] 非零、imm=0；每次载荷互异以区分身份。
  expected: 被接受后的下一拍 io_pipeOut_valid=1 时，io_pipeOut_bits_vaddr[49:0]=(src_0[49:0]+sext(imm[11:0])) mod 2^50、io_pipeOut_bits_fullva[63:0]=(src_0+sext(imm[11:0]))
    mod 2^64，两者分别独立截断；imm[63:12] 不参与运算；反压拍不得更新。
  oracle: 独立整数算术分别对 50/64 位取模，不读内部 wire、不用 fullva[49:0] 代替 vaddr（代表性错误会在 src_0[63:50] 非零或进位不同时给出不同答案）；basis inferred。
  completion: 接收端在每个 io_pipeOut_valid=1 上升沿比较 vaddr 与 fullva 全宽；每个被接受 ldin 恰比较一次，覆盖上述边界类且有限窗口无额外/丢失事务，失败定位到 src_0/imm 取值。
  status: active
- id: S-LANE-LDIN-OP
  requirement: R-LANE-LDIN
  stimulus: 合法复位后 io_dcacheReq_ready=1，仅驱动 io_ldin_valid=1 被接受；遍历 io_ldin_bits_fuOpType 的 size 字段[3:1]=0..7、fuOpType[0]=0/1（含
    prefetch 0x0/0x1/0x5 与 scalar 示例）、vaddr[3:0] 各偏移、io_lrqAllocIndex 非零与 0；另含反压拍。
  expected: 下一拍 io_pipeOut_valid=1 时：io_pipeOut_bits_size=io_ldin_bits_fuOpType[3:1]；io_pipeOut_bits_mask=(fuOpType[0]?0:genVWmask(size,vaddr))[15:0]；io_pipeOut_bits_accessType_instrType=fuOpType[0]?3'h4:3'h1；io_pipeOut_bits_accessType_pftType={1'b1,(fuOpType==1)}；io_pipeOut_bits_accessType_pftCoh=(fuOpType==5)；io_pipeOut_bits_noQuery=(fuOpType==1)；io_pipeOut_bits_replayQueueIdx=io_lrqAllocIndex。
  oracle: 独立 genVWmask 与操作码表：16 字节掩码独立推导后截断到[15:0]，opcode 由 fuOpType[3:1]/[0] 独立计算（OBS-06 编码表与 genVWmask 语义待 owner 确认，inferred）；代表性错误：31
    位移位不截断、把 fuOpType[0] 当 size 位。
  completion: 接收端在每个 io_pipeOut_valid=1 拍对 vaddr/size/mask/instrType/pftType/pftCoh/noQuery/replayQueueIdx 全字段比较；每个被接受 ldin
    恰比较一次，size×opcode×vaddr 偏移等价类均比较，无额外有效拍。
  status: active
- id: S-LANE-FIELDS
  requirement: R-LANE-FIELDS
  stimulus: 合法复位后 io_dcacheReq_ready=1，分别仅驱动四条 lane 的单路有效载荷（paddr/mshrId/replayQueueIdx/noQuery/uncacheReplay/ncReplay/forwardDChannel
    与 uop 字段取互异合法值），并覆盖同拍多 lane 竞争选最高优先级负载。覆盖 unalignTail size=4/noQuery=0/paddr 透传；replayHi/replayLo pftType=pftCoh=paddr=0
    且 noQuery=uncacheReplay；fastReplay entrance 低 3 位 entrance[2:0]|0x04、noQuery=1、paddr 透传；ldin paddr/mshrId/uncacheReplay/ncReplay/exceptionVec=0
    与 ftqIdx→ftqPtr 映射。
  expected: 下一拍 io_pipeOut_valid=1 时，全部导出字段按独立逐 lane 强制常量/透传映射与选中源一致；未选中 lane 字段不得泄漏到选中事务（无跨 lane 串扰）；无有效拍仲裁默认常量（如 entrance=0x80）不得作为有效事务或期望。
  oracle: 独立逐 lane 字段映射表（Arbiter7_LoadStageIO 行为与 design doc R-LANE-FIELDS，inferred）；代表性错误：replay 透传非零 paddr/pftType、把无有效默认值当事务。
  completion: 接收端仅对 io_pipeOut_valid=1 拍的 io_pipeOut_bits_* 全导出字段逐项比较；每个被选中事务恰出现一次且全字段比较；OBS-04/05（ldin 异常位恒 0、exceptionVec
    仅 5 位）与未导出字段保持 open 不判 PASS。
  status: active
- id: S-ORDER-SPLIT
  requirement: R-ORDER-SPLIT
  stimulus: 合法复位后 io_dcacheReq_ready=1；生产者驱动 io_replay_valid=1 且 io_replay_bits_entrance[1]=1（hi）与 =0（lo）两种；组合 io_ldin_valid=0/1、replay.lqIdx（io_replay_bits_uop_lqIdx_*）与
    ldin.lqIdx（io_ldin_bits_lqIdx_*）更老/更年轻/相等/flag 翻转；另覆盖 io_replay_valid=0 的 ready don't-care 拍与 io_dcacheReq_ready=0 反压拍。仅在
    io_replay_valid&&io_replay_ready 上升沿记接受。
  expected: io_replay_ready 仅在 io_replay_valid=1 时按 entrance[1]&in1_ready | replayIsLoPrio&in3_ready 语义比较；接受源下一有效 pipeOut
    源身份与 hi/lo 判定一致（hi=0x02、lo=0x08）；更年轻或未接受 replay 不进入 pipeOut；io_replay_valid=0 时 ready don't-care 不判值。
  oracle: 独立 hi/lo 与 ring 年龄模型 replayHiPrio=valid&entrance[1]、replayIsLoPrio=~entrance[1]&~(ldin_valid&ringGreater(replay.lqIdx,ldin.lqIdx))（inferred，entrance[1]
    语义待 owner 确认）；代表性错误：无条件接受 lo 或忽略 ldin 比较。
  completion: 接收端在 io_replay_valid&&io_replay_ready 每个上升沿记一次接受，并在下一 io_pipeOut_valid=1 拍核对称源恰出现一次；反压拍无接受、空拍无额外事务、io_replay_valid=0
    不将 ready 当接受。
  status: active
- id: S-ORDER-YOUNG
  requirement: R-ORDER-YOUNG
  stimulus: 合法复位后 io_dcacheReq_ready=1，同拍驱动 io_replay_valid=1、io_replay_bits_entrance[1]=0、io_ldin_valid=1，构造 io_replay_bits_uop_lqIdx_flag/value
    与 io_ldin_bits_lqIdx_flag/value 的 ring 更年轻/更老/相等及 flag=0/1 组合与 7 位 value 回绕边界（0/1、126/127、127/0）；另加 io_dcacheReq_ready=0
    反压与下一拍重试。
  expected: 当 ldin.valid=1 且 replay.lqIdx 按 ringGreater 更年轻时该拍 replay 不进入任何 lane、io_replay_ready=0；若同拍 ldin 被接受则下一拍 io_pipeOut_bits_entrance=0x40
    仅发 ldin，更年轻 replay 不产生 pipeOut/forward/wakeup；相等或更老 replay 按 lo 路径仲裁。
  oracle: 独立 ring 年龄模型 ringGreater(a,b)=a.flag^b.flag^(a.value>b.value)（flag 翻转与 7 位回绕边界，inferred）；代表性错误：普通数值比较忽略 flag、回绕边界误判更年轻。
  completion: 接收端对每个同拍组合记录 io_replay_ready 与下一拍 pipeOut 源身份：更年轻 replay 本拍未接受且不出现、下一拍允许重试；有限窗口无错误 replay 发射或多余唤醒/forward，每个被接受
    ldin 恰比较一次。
  status: active
- id: S-ARB-PRIO
  requirement: R-ARB-PRIO
  stimulus: 合法复位后 io_dcacheReq_ready=1；生产者遍历可由 io_unalignTail_valid/io_replay_valid/io_fastReplay_valid/io_ldin_valid 与 replay
    entrance[1] 合法生成的请求组合（含单路、相邻优先级竞争 unalignTail>replayHi>fastReplay>replayLo>ldin、全有效、缺一源及一源被高优先级阻塞），各 lane 带可区分合法载荷；每次
    valid&&ready 在上升沿记接受。
  expected: 仲裁选中最高优先级有效源：各源 ready 仅最高源对应为 1、其余 0；下一拍 io_pipeOut_valid=1 且 io_pipeOut_bits_entrance 与选中源一致；非最高源不产生事务；replayHi/replayLo
    受 entrance[1] 互斥，不可由合法输入生成的位图不作功能期望。
  oracle: 独立固定优先级模型 unalignTail>replayHi>fastReplay>replayLo>ldin（in_k_ready=out_ready & 所有更高优先级 valid=0；inferred，生产可达性待 owner
    合同）；代表性错误：反转优先级或同时接受多个源。
  completion: 接收端对每个可生成的请求组合核对被选源身份与下一拍 pipeOut 恰出现一次，确认无低优先级源同时被接受；有限窗口无丢失/重复/错序，失败定位到有效位图；不可由合法输入生成的组合记端口不可达不当作合法激励。
  status: active
- id: S-ARB-READY
  requirement: R-ARB-READY
  stimulus: 合法复位后遍历 io_dcacheReq_ready=0/1 与四路 valid 组合（无 valid、单 valid、多 valid）；在 io_dcacheReq_ready=0 期间保持或撤销某路 valid 并观察，随后恢复
    ready；另单列 io_replay_valid=0 场景（ready 仅记录不判）。仅上升沿 valid&&ready 记一次接受。
  expected: io_unalignTail_ready=in0_ready、io_fastReplay_ready=in2_ready、io_ldin_ready=in5_ready；io_dcacheReq_ready=0 时四源
    ready 全 0 且 pipeIn_valid=0；io_replay_ready 在 io_replay_valid=1 时按 hi/lo 表达式核对、valid=0 时 don't-care 不判值；恢复后首个被接受事务下一拍出现在
    pipeOut。
  oracle: 独立 ready 模型 in_k_ready=out_ready & 所有更高优先级 valid=0（inferred；上游 ready=0 时保持/撤销的合法域待 R-LEGAL-DOMAIN）；代表性错误：反压时 ready=1
    或把 replay_valid=0 的 ready 当接受。
  completion: 接收端逐拍核对四个 ready 与 io_pipeOut_valid；每个上升沿接受事件与下一有效 pipeOut 恰一一对应，反压期间无虚假/漏记账接受，恢复后无丢失或重复。
  status: active
- id: S-ALIGN-MATRIX
  requirement: R-ALIGN
  stimulus: 合法复位后 io_dcacheReq_ready=1，分别通过四条 lane 的合法载荷驱动 size=0..7 与 vaddr[3:0] 对齐/非对齐边界（size[2]=1 时 vaddr[3:0] 是否全 0），并覆盖
    unalignTail（alwaysUnalign）与 accessType_instrType[2]=1（noAlignCheck）；另加 io_dcacheReq_ready=0 反压拍。
  expected: noAlignCheck=alwaysUnalign|arb.out.accessType_instrType[2]，alwaysUnalign=io_unalignTail_ready&io_unalignTail_valid；aligned
    按 size 判定（size=0 恒真；1 需 vaddr[0]=0；2 需 vaddr[1:0]=0；3 需 vaddr[2:0]=0；size[2]=1/>=4 需 vaddr[3:0]=0）；下一拍 io_pipeOut_valid=1
    时 io_pipeOut_bits_align=~alwaysUnalign&(noAlignCheck|aligned)；反压/无效拍不比较载荷。
  oracle: 独立 align 公式与 size 边界表（inferred，prefetch/tail noAlignCheck 语义待 owner 确认）；代表性错误：size>=4 只检查 vaddr[2:0] 或忽略 alwaysUnalign。
  completion: 接收端在 io_pipeOut_valid=1 拍比较 io_pipeOut_bits_align；每个被接受事务恰比较一次，size×对齐边界等价类全覆盖，未接受拍不更新，失败定位到 lane/size/vaddr。
  status: active
- id: S-ALIGN-CROSS
  requirement: R-ALIGN-CROSS
  stimulus: 合法复位后通过四条 lane 构造 upBound=byteOffset(size)+vaddr[3:0] 恰为 15/16 的跨 16B 边界、跨 8B 未跨 16B、noAlignCheck（尾段或 instrType[2]）以及同拍多
    lane 且载荷不同的 upBound 来源选择场景（replayHi/fastReplay/replayLo/ldin valid 优先级），并组合 io_dcacheReq_ready=0/1。
  expected: upBound 按 replayHi>fastReplay>replayLo>ldin 的 valid 优先级取 lane 自身载荷计算（不依赖 ready），size>=4 视为 15；crossBank=~noAlignCheck&upBound[4]；下一拍
    io_pipeOut_bits_unalignHead=crossBank（仅 pipeIn_valid 时寄存）；crossBank=1 时同拍 io_wakeup_valid=0 抑制唤醒；io_is128Req 同步对应。
  oracle: 独立 upBound/byteOffset 模型与字节偏移表（inferred；跨 16B 拆分边界与 upBound lane 选择规则待 owner 确认）；代表性错误：取 arb.out 的 vaddr 而非 lane
    自身、或忽略 size>=4 取 15。
  completion: 接收端在 io_pipeOut_valid=1 拍比较 io_pipeOut_bits_unalignHead，同拍核对 io_wakeup_valid（crossBank 抑制）与 io_is128Req；每个被接受事务恰比较一次，边界类全覆盖，多
    lane 来源 lane 正确，空拍无多余唤醒。
  status: active
- id: S-128-IS128
  requirement: R-128
  stimulus: 合法复位后覆盖 io_unalignTail_valid=1（含 io_dcacheReq_ready=0/1 反压拍）、普通请求跨 8B 未跨 16B、跨 16B、vaddr[3]=1 及 noAlignCheck 的各
    lane 组合；输入采用合法载荷。
  expected: 组合传播输出 io_is128Req = unalignTail_valid | (~noAlignCheck & ~upBound[4] & ~vaddr[3] & upBound[3])，其中 upBound/vaddr
    使用与 crossBank 相同的 lane 选择；io_unalignTail_valid 直接参与且不受 io_dcacheReq_ready 门控（反压拍仍可能为 1）；该拍不把未接受事务算作已发射。
  oracle: 独立 is128Req 布尔公式与 upBound 边界表（inferred；尾段/反压拍/跨 8B/16B 精确定义待 owner 确认）；代表性错误：用 ready 门控 is128Req 或对尾段漏恒 1。
  completion: 接收端逐拍（含反压拍）比较 io_is128Req 与独立公式；已接受 128 请求下一拍在 pipeOut 恰出现一次，空拍无额外事务；无效拍不写成发射成功。
  status: active
- id: S-TLB-REQ
  requirement: R-TLB-REQ
  stimulus: 合法复位后覆盖 TLB 源 io_unalignTail_valid/io_replay_valid(hi/lo)/io_ldin_valid 单源与多源组合；io_fastReplay_valid 单独（不应产生 tlbReq）、io_fastReplay_valid+io_ldin_valid
    同拍、io_ldin_valid=0 的回退、io_dcacheReq_ready=0/1；各源取可区分 vaddr/fullva/firstIssue 字段。
  expected: io_tlbReq_valid=(unalignTail_valid|replayHi_valid|replayLo_valid|ldin_valid)&io_dcacheReq_ready（fastReplay 不在
    valid 源列表）；io_tlbReq_bits_vaddr 按 unalignTail>replayHi>replayLo>ldin 链取值（fastReplay 或 ldin 无效时回退 ldin 合成 vaddr）；io_tlbReq_bits_fullva=arb.out.fullva；io_tlbReq_bits_checkfullva=firstIssue=in5_ready&ldin_valid；io_tlbReq_valid=0
    时不比较 bits。
  oracle: 独立 TLB 源选择模型（inferred；fastReplay 不发起翻译、回退 ldin vaddr 及跨 lane 地址选择待 owner 确认）；代表性错误：把 fastReplay 纳入 tlbReq.valid、或直接取
    arb.out.vaddr 作为 tlbReq.vaddr。
  completion: 接收端仅在 io_tlbReq_valid=1 拍比较 vaddr/fullva/checkfullva 并与同拍接受条件关联；每个有效 TLB 事务恰比较一次并标注跨 lane 组合来源，反压拍无 TLB 接受、无额外
    TLB 请求。
  status: active
- id: S-TLB-FIELDS
  requirement: R-TLB-FIELDS
  stimulus: 合法复位后仅在 io_tlbReq_valid=1 有效拍；覆盖 tlbFuOpType[6]/[5]/[0] 的 hyperinst/hlvx 组合、instrType[2]×pftType[1]×pftCoh 的 fromHwPrefetch/isWritePrefetch
    组合（含 replay 强制 pftType=0）、prefetch_i/scalar/uncacheReplay 的 noQuery、io_fastReplay_valid+io_ldin_valid 跨 lane 组合以及 debug_robIdx
    的 arb.out 来源；合法载荷。
  expected: hyperinst=tlbFuOpType[6]&~tlbFuOpType[0]；hlvx=tlbFuOpType[6]&tlbFuOpType[5]&~tlbFuOpType[0]；kill=no_translate=arb.out.noQuery；io_tlbReq_bits_cmd={2'b0,isWritePrefetch}，isWritePrefetch=arb.out.instrType[2]&arb.out.pftCoh；io_tlbReq_bits_fromHwPrefetch=arb.out.instrType[2]&~arb.out.pftType[1]；io_tlbReq_bits_debug_robIdx_*
    来自 arb.out.uop；fastReplay+ldin 同拍允许 vaddr/fuOpType 与 arb.out 字段来自不同 lane。
  oracle: 独立 TLB 字段编码模型（inferred；fromHwPrefetch 在 RTL 与验证侧摘要冲突（OBS-15），cmd 与 Scala/摘要存在编码差异，仅作候选推断并保留 next_action，不判已确认）；代表性错误：fromHwPrefetch=instrType[2]
    忽略 pftType[1]、或把 tlbFuOpType 取自 arb.out。
  completion: 接收端仅在 io_tlbReq_valid=1 拍比较 cmd/hyperinst/hlvx/kill/fromHwPrefetch/no_translate/debug_robIdx 全部导出字段；每个有效 TLB
    事务全字段比较，跨 lane 组合显式检查；OBS-10 未导出字段保持 open 不判 PASS。
  status: active
- id: S-DCACHE-REQ
  requirement: R-DCACHE-REQ
  stimulus: 合法复位后覆盖 instrType=3'h4,pftType[0]=1（prefetch_i 抑制）、pftType[0]=0（prefetch_r 不抑制）、uncacheReplay=1、普通 load、io_fastReplay_valid
    与 ldin prefetch opcode 0x0/0x1，并组合 io_dcacheReq_ready=0/1；合法载荷。
  expected: io_dcacheReq_valid=arb.out_valid & ~(arb.out.instrType[2]&arb.out.pftType[0] | arb.out.uncacheReplay)，不按 io_dcacheReq_ready
    门控；prefetch_i 与 uncacheReplay 抑制 DCache 请求时 io_dcacheReq_valid=0，TLB/forward 仍按各自规则；io_dcacheReq_valid=0 不比较 bits；反压拍
    pipeIn_valid=0 不更新 pipeOut。
  oracle: 独立抑制模型（inferred；prefetch_i 与 uncache replay 抑制合同及反压时 valid 语义待 owner 确认）；代表性错误：用 ready 门控 dcacheReq.valid 或漏抑制 uncacheReplay。
  completion: 接收端逐拍比较 io_dcacheReq_valid 与独立抑制结果，核对 io_pipeOut_valid 仅在有效接受后更新；每个有效组合恰比较一次，反压拍无虚假发射、无额外 DCache 请求。
  status: active
- id: S-DCACHE-FIELDS
  requirement: R-DCACHE-FIELDS
  stimulus: 合法复位后覆盖 instrType=1/4、isWritePrefetch=instrType[2]&pftCoh 为 0/1、不同 vaddr/mask/lqIdx 与四条 lane 来源；仅在 io_dcacheReq_valid=1
    有效拍比较。
  expected: io_dcacheReq_bits_cmd={3'b0,instrType[2]?{1'b1,isWritePrefetch}:2'b0}（仅 bits[1:0] 非零，bit1=instrType[2]，bit0=isWritePrefetch）；io_dcacheReq_bits_instrtype={2'b0,{2{instrType[2]}}}（0
    或 3）；io_dcacheReq_bits_vaddr=io_dcacheReq_bits_vaddr_dup=arb.out.vaddr；io_dcacheReq_bits_mask=arb.out.mask；io_dcacheReq_bits_lqIdx_*=arb.out.uop.lqIdx；io_dcacheReq_valid=0
    时不比较 bits。
  oracle: 独立 DCache 字段编码模型（inferred；cmd/instrtype 与验证侧摘要差异及 Scala 常量定义缺失，保留双侧证据不判 confirmed）；代表性错误：cmd 直接透传 instrType 或漏算
    isWritePrefetch、vaddr 与 vaddr_dup 不一致。
  completion: 接收端仅在 io_dcacheReq_valid=1 拍比较 cmd/vaddr/vaddr_dup/mask/instrtype/lqIdx 全字段；每个有效请求恰比较一次，未导出字段 OBS-11 保持 open
    不判 PASS。
  status: active
- id: S-FWD-SQSB
  requirement: R-FWD-SQSB
  stimulus: 合法复位后驱动四条 lane 的 vaddr/sqIdx_*/size/loadWaitBit/loadWaitStrict/waitSqIdx_* 为互异合法值并令仲裁产生有效输出；含无 valid 空拍与 io_dcacheReq_ready=0/1
    反压拍。
  expected: io_sqSbForwardReq_valid=arb.out_valid；io_sqSbForwardReq_bits_vaddr/sqIdx_first_flag/sqIdx_second_flag/sqIdx_value/size/loadWaitBit/loadWaitStrict/waitSqIdx_*
    取自仲裁输出；valid=0 不比较 bits，空拍不产生杂散 valid；ssid/storeSetHit 无端口。
  oracle: 独立 arb 输出逐字段映射（inferred；SQ/Sbuffer forward 有效条件与 ssid/storeSetHit 裁剪待 owner 确认）；代表性错误：把 forward 限定于某种 lane 或 valid
    漏随 arb.out_valid。
  completion: 接收端在每个 io_sqSbForwardReq_valid=1 拍逐字段比较并确认每个仲裁有效拍恰比较一次；反压拍不误当已发射；OBS-07 未导出字段保持 open 不判 PASS。
  status: active
- id: S-FWD-REPLAY
  requirement: R-FWD-REPLAY
  stimulus: 合法复位后覆盖 replayHi（io_replay_valid=1,entrance[1]=1）的 uncacheReplay/forwardDChannel 四种组合、replayLo（entrance[1]=0 且不被更年轻丢弃）与
    io_ldin_valid=1 同字段置位（不得触发）、ncReplay=0/1 及 io_dcacheReq_ready=0/1；合法载荷。
  expected: io_uncacheForwardReq_valid=in1_ready&replayHi_valid&replay.uncacheReplay，io_uncacheForwardReq_bits_vaddr=arb.out.vaddr；io_mshrForwardReq_valid=io_tldForwardReq_valid=in1_ready&replayHi_valid&replay.forwardDChannel，bits_mshrId=arb.out.mshrId；io_uncacheBypassReq_valid
    同 uncacheForward，lqIdx 来自 replay 原始输入，isNCReplay=uncacheReplay&ncReplay，isMMIOReplay=uncacheReplay&~ncReplay；valid=0 仅核对
    valid 不比较 bits。
  oracle: 独立门控模型（inferred；forward 仅限高优先级 replay、bypass 身份来源及未导出字段合同待 owner 确认）；代表性错误：令 replayLo/ldin 也触发 forward、或用 arb.out.lqIdx
    而非 replay 原始输入作为 bypass 身份。
  completion: 接收端仅在 valid=1 有效拍比较各 forward/bypass 字段，并核对每个高优先级 replay 接受事件恰发起一次；低优先级/ldin 不产生 forward；OBS-08/09 未导出字段保持 open。
  status: active
- id: S-WAKEUP
  requirement: R-WAKEUP
  stimulus: 合法复位后覆盖各 scalar lane 单独与组合接受（valid&&ready）、prefetch/vector instrType[0]=0、ldin fuOpType[0]=1、crossBank upBound
    边界、io_dcacheReq_ready=0/1，以及 need0>need1>need2>need3>needScalar 同时有效的优先级组合；合法载荷。
  expected: need0..3=对应 lane 被接受且 accessType_instrType[0]=1；needScalar=firstIssue&~io_ldin_bits_fuOpType[0]；io_wakeup_valid=(need0|need1|need2|need3|needScalar)&~crossBank；io_wakeup_bits_rfWen/fpWen/pdest
    按 need0>need1>need2>need3>needScalar 选对应 lane 的 uop 字段；空拍不比较 bits；crossBank 时 valid=0。
  oracle: 独立 wakeup 模型（inferred；唤醒抑制条件、字段优先级与未导出字段待 owner 确认）；代表性错误：忽略 crossBank 抑制、或用被阻塞 lane 的 need 参与选择。
  completion: 接收端逐拍比较 io_wakeup_valid 与 valid=1 时的 rfWen/fpWen/pdest；每个有效接受事件恰产生一次按时唤醒，非 scalar 与 crossBank 不触发；全部优先级组合覆盖；OBS-12
    未导出字段保持 open 不判 PASS。
  status: active
- id: S-REG-PIPEOUT
  requirement: R-REG-PIPEOUT
  stimulus: 合法复位后覆盖连续发射（每个上升沿 pipeIn_valid=1）、间隔事务、io_dcacheReq_ready=0 反压（pipeIn_valid=0 不更新）、以及复位脉冲（在空闲/有效/反压拍拉高异步 reset
    后释放）；随后继续驱动新事务。
  expected: 异步 reset 拉高立即 io_pipeOut_valid=0；释放后每个上升沿 io_pipeOut_valid<=pipeIn_valid（pipeIn_valid=arb.out_valid&io_dcacheReq_ready）；pipeIn_valid=1
    时下一拍 io_pipeOut_valid=1 且 io_pipeOut_bits_* 为仲裁输出及派生 align/unalignHead 快照；pipeIn_valid=0 时下一拍 io_pipeOut_valid=0 且无效拍不比较载荷；无
    flush/kill、无下游 ready 反压。
  oracle: 独立单深度寄存模型（inferred；无 flush、输出保持、数据寄存器无复位与无下游反压时序待 owner 确认）；代表性错误：同步清 valid、在反压拍更新 pipeOut、或期望 pipeOutBits 复位为 0。
  completion: 接收端在上升沿后核对 io_pipeOut_valid 及 valid=1 时全部 bits；每个被接受事务下一拍恰出现一次，连续/反压/复位序列无丢失/重复/错序；复位后首拍与无效拍数据不比较（R-RESET-UNDEF
    保持 open）。
  status: active
- id: S-PERF
  requirement: R-PERF
  stimulus: 合法复位后驱动覆盖 pipeIn_valid 连续脉冲、空拍及 arb.out_valid & ~io_dcacheReq_ready（反压事件）的序列，持续多拍并含异步 reset；对复位后前两拍单独标记未知。
  expected: io_perf_0_value[5:0] 为 1 位事件 pipeIn_valid 经两级上升沿延迟后脉冲并零扩展（高 5 位恒 0，非累计计数）；io_perf_1_value[5:0] 为 arb.out_valid
    & ~io_dcacheReq_ready 经两级延迟；复位后前两拍值取决于复位前寄存器不比较；事件与输出相对两拍对齐。
  oracle: 独立 1 位事件两级延迟移位模型（inferred；perf 事件定义、脉冲 vs 计数、位宽与复位语义待 owner 确认，OBS-14）；代表性错误：按累计计数或与当拍事件直接对齐。
  completion: 接收端按两拍延迟在上升沿后逐拍比较 perf_0/1，覆盖连续/间隔/反压序列；每个事件延迟两拍恰比较一次，高 5 位恒 0；复位后前两拍不作为 PASS，复位稳定后的每拍均比较。
  status: active
- id: S-LRQALLOC
  requirement: R-LRQALLOC
  stimulus: 合法复位后驱动 io_ldin_valid=1 且 io_ldin_ready=1 接受、io_ldin_bits_fuOpType[0]=0/1、ldin 被更高优先级 lane 阻塞、io_dcacheReq_ready=0
    反压及无 ldin valid 场景；io_ldin_bits_robIdx_*/lqIdx_* 取互异值。
  expected: firstIssue=in5_ready&io_ldin_valid；io_lrqAlloc_valid=firstIssue & ~io_ldin_bits_fuOpType[0]；仅 valid=1 时比较 io_lrqAlloc_bits_robIdx_flag/value/isFormer、lqIdx_flag/value，取自
    ldin 原始输入（不随 arb.out 变化）；valid=0 不比较 bits。
  oracle: 独立 firstIssue 模型与身份来源（inferred；lrqAlloc 对 scalar/prefetch 的生成条件与 valid=0 bits 语义待 owner 确认，Scala 与 RTL 条件差异保留）；代表性错误：用
    arb.out 身份或对 fuOpType[0]=1 也产生分配。
  completion: 接收端逐拍比较 io_lrqAlloc_valid 与 valid=1 时五字段身份；仅 scalar ldin 首次有效发射恰产生一次分配，prefetch/被阻塞/反压/无 valid 均不产生，无额外分配。
  status: active
- id: S-CLK-RESET
  requirement: R-CLK-RESET
  stimulus: 在空闲、有效事务与 io_dcacheReq_ready=0 反压拍分别拉高 reset 一个或多个周期后释放，再驱动 pipeIn_valid 事务；覆盖 reset 与 clock 上升沿同沿及异步（非沿）拉高；合法输入。
  expected: reset 高有效异步：拉高后立即 io_pipeOut_valid=0（不等待 clock）；时钟仅在 posedge clock 更新时序；释放后下一上升沿 io_pipeOut_valid 按 pipeIn_valid
    更新；io_pipeOut_bits_* 与 perf 寄存器无复位其复位后值不预设；无时钟使能/门控/同步复位/flush/kill。
  oracle: 独立时序模型（异步清 pipeOutValid + posedge 更新；inferred；复位对数据/perf 与无效拍载荷的合同待 owner 确认）；代表性错误：假设同步复位、复位清数据寄存器、或有时钟门控。
  completion: 接收端在 reset 拉高后立即确认 io_pipeOut_valid=0，释放后首个有效事务按独立模型核对；valid=1 拍 bits 按模型比较；数据/perf 复位前两拍保持 open 记入 gap，不算 PASS。
  status: active
- id: S-HANDSHAKE
  requirement: R-HANDSHAKE
  stimulus: 合法复位后遍历四路 valid 组合（无 valid、单 valid、多 valid、io_dcacheReq_ready=0 期间保持/撤销）与 io_dcacheReq_ready=0/1；正常路径不含 io_tlbReq_ready/io_pipeOut_ready
    输入（不存在）。
  expected: 仅上升沿 valid&&ready 记接受；io_dcacheReq_ready=0 时四源 ready 全 0 且 pipeIn_valid=0；io_pipeOut_valid 仅在接受事件后的下一拍置位；组合输出
    valid/bits 仅在有效相位比较；不假设不存在的 tlbReq/pipeOut ready 或时钟使能；接受事件与 pipeOut 出现次数对账。
  oracle: 独立握手/接受记账模型（inferred；输入 valid/bits 在 ready=0 时保持义务与输出无 ready 协议约定待 owner 确认）；代表性错误：用组合 valid 当接受事件、或虚构不存在的 ready
    反压。
  completion: 接收端逐拍核对四源 ready、io_pipeOut_valid 与各组合输出有效相位；每个 valid&&ready 接受事件下一拍恰对应一次 pipeOut（不发生组合直通伪完成）；全部 valid 组合与 ready
    值覆盖，无虚假/漏接受。
  status: active
- id: S-REG-PIPEOUT-HOLD
  requirement: R-REG-PIPEOUT
  stimulus: 合法复位后先发射一个有效事务使 pipeOut 载入快照，随后在 io_dcacheReq_ready=1 且四路 valid=0 的空拍以及 io_dcacheReq_ready=0 反压拍（源 valid=1 未接受）持续多拍，再恢复新事务；计划检查
    pipeIn_valid=0 时 io_pipeOut_bits_* 的数据保持。
  expected: 独立模型预期 pipeIn_valid=0 时 io_pipeOut_bits_* 保持上一有效值且 io_pipeOut_valid<=0；但观察合同规定仅在 io_pipeOut_valid=1 时比较 bits，pipeIn_valid=0
    后下一拍 io_pipeOut_valid=0，保持的 bits 无有效端口观察路径，无法独立证明该保持语义。
  oracle: 单深度保持模型（inferred）可作为候选，但缺少在 valid=0 拍观察 bits 的独立路径；需 owner 确认无效拍载荷是否 don't-care 或补充可观察方式。
  completion: 当前保持 deferred/gap，不将无效拍 bits 当期望、不声称已证明保持；取得 owner 合同或可观察导出后补成对比对与完成检查。
  status: deferred
  reason: io_pipeOut_valid=0 拍的 pipeOutBits 保持无可观察路径（OBS>有效相位门控），需 owner 确认无效拍载荷语义或提供可观察方式；当前不计入通过范围。
- id: S-LEGAL-DOMAIN
  requirement: R-LEGAL-DOMAIN
  stimulus: 待 owner 独立合同确认后按真实 producer 编码与许可构造合法前态与输入：valid/bits 在 ready=0 时保持或撤销、未使用字段 don't-care、同拍 replay+ldin 身份/年龄约束、imm[63:12]/src_0[63:50]、异常位、reset
    时机、裁剪 lane；当前不使用自拟协议冒充合法域。
  expected: 待合同确认后定义；当前不按未确认协议构造非法探针作为功能反例，也不把端口任意压力当生产可达。
  oracle: 尚无独立依据（pending-owner-confirmation；basis open）。
  completion: 取得 owner 批准文件并重启后补齐定向合法域场景与判据；当前保持 deferred/gap，不计入通过范围。
  status: deferred
  reason: 缺 owner 批准的上游接口/producer 合法域合同，无法独立确定合法前态与输入约束；需用户提供本地独立合同文件后重启确认。
- id: S-RESET-UNDEF
  requirement: R-RESET-UNDEF
  stimulus: 在合法前态与在途状态下施加 reset 并释放，覆盖释放后前两拍；数据/计数寄存器复位语义确认后再扩展定向激励。
  expected: 当前仅可按 R-CLK-RESET 核对异步 reset 清 io_pipeOut_valid=0；io_pipeOut_bits_* 与 perf 寄存器无复位值、reset 后前两拍和无效拍载荷语义待 owner 确认，不得把随机化初值或无效拍载荷当期望。
  oracle: 尚无独立依据（pending-owner-confirmation；basis open）。
  completion: 取得 owner 对数据/性能寄存器复位与无效拍载荷的合同后定义独立判据并补成对检查；当前 deferred/gap，不算 PASS。
  status: deferred
  reason: 缺 owner 对复位后数据寄存器/perf 寄存器值与无效拍载荷是否 don't-care 的确认；需独立合同或设计决定。
- id: S-OBS-PORT
  requirement: R-OBS-PORT
  stimulus: 对 OBS-01..OBS-18 逐项对照现有导出端口存在性、位宽/截断、valid 门控与来源 lane；已导出字段的独立比较由各行为场景承接；未导出字段需 owner 消费者合同后才能设计定向激励。
  expected: 已导出字段（如 imm 低 12 位截断、vaddr/fullva 独立截断、mask 16 位、perf 6 位零扩展、TLB 跨 lane 字段）按各自场景与独立模型比较并显式标注 OBS；未导出/裁剪字段（OBS-04..13、OBS-15..18
    未关闭项）无合法观察路径，不能按端口裁剪判 PASS。
  oracle: 缺少 TLB/DCache/SQ/Sbuffer/MSHR/TLD/uncache/IQ/性能消费者合同及生成裁剪说明（basis open）；现有 RTL 仅为观察来源，不是独立正确性证明。
  completion: 每项 OBS 在正文/场景中明确状态、关闭条件、承接方与影响；未关闭项保持 gap，不计入通过范围，取得消费者合同后补场景与独立判据。
  status: deferred
  reason: 缺消费者合同与生成裁剪说明，未导出/裁剪字段无独立观察路径与判据；需 owner 提供合同逐项关闭 OBS-01..OBS-18。
- id: S-OBS-PORT-DOMAIN
  requirement: R-OBS-PORT
  stimulus: Scala 上游存在但生成 top 未导出的端口/行为：prefetchReq 高低置信 lane、fastReplayCanAccept、debugInfo、replacementUpdated、pfSource、pipeOut.ready（OBS-13）。
  expected: 当前 DUT 生成 top 无对应端口，不属于本层可观察/可验证行为；不得凭 Scala 增补端口或改写 RTL，也不得因缺失而按端口现状宣称其正确。
  oracle: 生成 RTL 实际端口与 OBS-13 对照；owner 需确认生成裁剪是否有意。
  completion: 记录为 out-of-domain（由生成流程或上层承接），待 owner 提供对应 RTL 或确认后才扩展范围。
  status: out-of-domain
  reason: 生成 top 无该端口，属上层/生成裁剪范围；当前 DUT 无合法激励与观察路径，不作为本层功能证据。
- id: S-DOWNSTREAM-RESP
  requirement: R-HANDSHAKE
  stimulus: 下游 TLB 翻译响应、DCache 命中/miss 与 refill、SQ/Sbuffer/MSHR/TLD/uncache 协议响应、LRQ 实际存储/分配、唤醒消费与 S1–S4/DataPath 后续处理。
  expected: 这些响应/状态不在本 DUT 端口或责任内；本 DUT 只输出请求与论元，不虚构下游 ready/响应输入。
  oracle: 设计边界与端口表（design/LoadUnitS0.md 第 2 节；DUT 无相应输入端口）。
  completion: 记录为 out-of-domain，由上层/外部模块承接；本层验收不覆盖其协议正确性。
  status: out-of-domain
  reason: 不属于本 DUT 责任范围（无对应端口/状态），由上层整机或下游消费者承接；不以整机行为作本层观察。
```
