
# UnalignQueue 设计规格

## 1. 本次 DUT、参数与版本

| 项目 | 内容 |
|---|---|
| DUT / top | `UnalignQueue`（`UnalignQueue/UnalignQueue.sv`，259 行） |
| 工程入口 | `ut_project`，testbench `unalignqueue`，环境 `env/__init__.py`，测试入口 `tests` |
| RTL 输入 | `UnalignQueue/UnalignQueue.sv` SHA-256 `61da0cbc269cd71c1f2d6e7a2d85fb19d6ec975be2e8c18e9607b32cb70124dd`；`UnalignQueue/NewStoreQueue.scala` SHA-256 `4a073d45faa202ca8a608c85de8555b679c6308535c093899322ecdb1cbbdf4d`；`UnalignQueue/filelist.f` 仅列 `UnalignQueue.sv` |
| 生成器 | CIRCT firtool-1.162.0-param（RTL 第 1 行） |
| 源码定义 | `UnalignQueue/NewStoreQueue.scala` 中 `private class UnalignQueue` 当前位于 1501–1587 行；参见第 6 节版本差异 |
| 参数（RTL 端口与实现核对） | `PAddrBits=48`；页偏移 12 位，仅保存 `paddr[47:12]` 共 36 位；`SqPtr` 为 `first_flag`、`second_flag`、`value[5:0]`；`SQUnalignQueueSize=2`（两个物理槽）；`StorePipelineWidth=2`（两路 `fromStaS1`） |
| 输入盘点 | `ut_project/results/input_inventory.json` 已由 `UTProject(action="inspect")` 生成并核对：`document_mode=derive`、`documents={}`、RTL 指纹同上、环境 `env/__init__.py`、测试入口 `tests`；本阶段不覆盖该原件 |

工作区另外提供 `UnalignQueue/design__unalign-queue.md`、`UnalignQueue/design__README.md`、`UnalignQueue/verification__README.md`、`UnalignQueue/verification__plan.md` 作为候选设计/验证参考资料。`design__README.md` 声明其为验证侧整理、未声明设计 owner 批准；`design__unalign-queue.md` 中历史 41/41 PASS、40/40 checked、44/44 DA 属于先前报告，不是本轮验证证据。`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，且这些参考文件不在 `input_inventory.json` 的启动捕获输入清单内，因此本规格没有可用的 `confirmed` 独立来源：行为要求均先标 `inferred`（由上述候选资料与当前 RTL `UnalignQueue/UnalignQueue.sv`、`UnalignQueue/NewStoreQueue.scala` 交叉核对得出，仅作候选理解），并附 `next_action`；交付口径与文档/源码版本差异保持 `open`。取得启动时捕获且未变化的独立接口规格并由设计负责人确认前，不得把这些要求当作独立正确性 oracle。

## 2. 实际公开端口与身份

本 DUT 保存跨页 store 的第二物理页地址和完整 SQ 指针，不是普通 store 数据队列。以下端口方向、位宽与协议逐项核对自 `UnalignQueue/UnalignQueue.sv:46-84` 的顶层 `UnalignQueue` 端口声明。

| 端口 | 方向 | 位宽 | 协议与语义 |
|---|---|---|---|
| `clock` | 输入 | 1 | 系统时钟，所有寄存器在上升沿更新（`UnalignQueue.sv:148-195`） |
| `reset` | 输入 | 1 | 高有效异步复位；`always @(posedge clock or posedge reset)` 清除 `allocated_0/1`、`enqPtr_*`、`deqPtr_*`，entry payload 寄存器不复位（`UnalignQueue.sv:148-195`） |
| `redirect.valid`、`first_flag`、`second_flag`、`value[5:0]` | 输入 | 1+1+1+6 | `ValidIO(SqPtr)`，无 ready 握手；表示 SQ 恢复指针，`needFlush` 使用 `isNotBefore` |
| `fromStaS1[0..1].valid`、`bits.sqIdx`（`first_flag`、`second_flag`、`value[5:0]`）、`bits.paddr[47:0]` | 输入 | 每路 1+8+48 | `DecoupledIO(UnalignQueueIO)`；当前 top 无 `robIdx` 输入端口；对应 `ready` 为输出 |
| `fromSQ.addrReadyPtr`（`first_flag`、`second_flag`、`value[5:0]`） | 输入 | 8 | 完整 SQ 指针，仅作比较，无握手 |
| `toDeqModule.ready` | 输入 | 1 | 下游 `DeqModule` 的 Decoupled ready，背压来源 |
| `fromStaS1[0..1].ready` | 输出 | 每路 1 | `~full && addrReadyPtr==bits.sqIdx && ~redirect.valid`；仅在 `valid && ready` 的上升沿接受 |
| `toDeqModule.valid`、`bits.paddr[47:0]`、`bits.sqIdx`（三字段） | 输出 | 1+48+8 | `DecoupledIO`；`valid = ~empty`；`paddr` 低 12 位固定 0 |
| `forwardEntries[0..1].paddr[47:0]`、`sqIdx`（三字段） | 输出 | 每槽 48+8 | 直接暴露两个物理槽 payload；仅在对应 `forwardValid` 为 1 时可比较 |
| `forwardValid[0..1]` | 输出 | 每槽 1 | 等于对应 `allocated_i`，无 ready 握手；表示槽位已分配且未被消费/取消 |

- 输入：`clock`、`reset`；`redirect` ValidIO(SqPtr)：`valid`、`first_flag`、`second_flag`、`value[5:0]`；两路 `fromStaS1[0..1]` DecoupledIO：`valid`、`bits.sqIdx`（`first_flag`、`second_flag`、`value[5:0]`）、`bits.paddr[47:0]`；`fromSQ.addrReadyPtr`（`first_flag`、`second_flag`、`value[5:0]`）；`toDeqModule.ready`。不含 clock 共 19 个输入，与 `design__unalign-queue.md` 第 5 节一致。
- 输出：两路 `fromStaS1[0..1].ready`；`toDeqModule.valid` 与 `bits`（`paddr[47:0]`、`sqIdx.first_flag`、`sqIdx.second_flag`、`sqIdx.value[5:0]`）；`forwardEntries[0..1]`（`paddr[47:0]`、`sqIdx` 三字段）；`forwardValid[0..1]`。
- 当前 top 不包含 `full`/`empty` 端口，也不包含调试 `debugRobIdx` 字段；占用与排空只能通过公开的 `toDeqModule.valid`、输入 `ready` 和 `forwardValid` 等输出证明。有效 head 与 `forwardEntries` 的 `paddr` 低 12 位必须为 0；输入 `paddr[11:0]` 不是另一个保存字段，不能作为预期输出低 12 位。
- 协议责任核对：`redirect` 是 ValidIO（无 ready），因此不虚构其反压/接受义务；`fromSQ.addrReadyPtr` 只是被动比较输入；`forwardEntries`/`forwardValid` 是无握手的观察输出；`fromStaS1` 与 `toDeqModule` 分别是带 valid/ready 的输入与输出事务接口。上下游责任边界见第 3 节，不因端口现状缩小观察要求。

### 2.1 观察精度与字段裁剪核对

| 观察对象 | 内部语义/宽度 | 实际导出端口 | 消费者需要 | 当前判断与关闭条件 | 承接/影响 |
|---|---|---|---|---|---|
| 第二页地址 `paddr` | `PAddrBits=48`、`pageOffset=12`；`UnalignBufferEntry.paddrHigh` 仅 36 位，`paddr` 以 12 位 0 拼接 | `toDeqModule.bits.paddr[47:0]`、`forwardEntries[0..1].paddr[47:0]` | Deq 与 Forward 需要第二页完整页号 | 有效输出高 36 位完整可观察，低 12 位恒 0；输入 `paddr[11:0]` 不保存，不作为预期依据 | 本层端口可观察；无需额外导出点 |
| `sqIdx` 身份 | `SqPtr`：`first_flag`、`second_flag`、`value[5:0]` 共 8 位 | `toDeqModule.bits.sqIdx` 与 `forwardEntries[i].sqIdx` 三字段 | SQ 匹配与输出身份 | 三字段完整可观察；按完整 SQ 身份比较，不得只看 `value` | 本层端口可观察 |
| 满/空占用状态 | `enqPtr`/`deqPtr` 各为 1 位 value + 1 位 flag（内部寄存器） | 无 `full`/`empty` 直接端口 | 容量与排空判定 | 只能由公开 `fromStaS1.ready`、`toDeqModule.valid`、`forwardValid` 及独立账本间接证明；不查看 DUT 内部指针作 oracle | 观察精度已收窄但公开可证；关闭需逐拍 ready/valid 与最终排空比较 |
| 未分配/已取消槽 payload | `entries_0/1` 寄存器不复位（`UnalignQueue.sv:148-161`），取消/消费后内容不定义 | `forwardEntries[0..1]` 无条件输出，另有 `forwardValid[0..1]` | 消费者仅在 `forwardValid=1` 时使用 | 无有效槽 payload 义务，不比较；待新 UID 分配后才比较 | 未分配内容属未证明/不定义，不据此扩充要求 |
| 调试字段 `debugRobIdx` | Scala 源码在 `debugEn` 下保存；当前 top 无该输出端口，也无 `robIdx` 输入端口 | 无 | 非功能调试身份 | 当前导出被裁剪，无法观察；不构成 Lsq/Deq 功能必需字段，但需在交付范围声明未证明 | 上层调试/验收承接；不能用端口缺失缩小功能要求 |

## 3. 责任边界与行为分组

以下行为族、责任边界和未证明项来自候选资料与 RTL 对照，当前均为 `inferred`（无启动时捕获的独立来源），确认前不作为独立 oracle。

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| 复位 | `UnalignQueue/design__unalign-queue.md` 第 2、4 节；本层清除占用/指针并中止全部旧 UID，不把 reset 当 Deq 消费 | UQ-RESET | 复位事件由测试/系统驱动；entry payload 寄存器的复位细节仅能从 RTL 推断 |
| 接收门控 | 同文档第 2、4 节；仅完整匹配 `fromSQ.addrReadyPtr` 且未满、无 redirect 的一路接受 | UQ-ADMIT | 生产者 STA 负责合法 one-hot 与 SQ 顺序；非法同 SQ 双 valid 由适配/参考入口拒绝，不是 DUT 动态检测 |
| 容量与满池 | 同文档第 2、4 节；两项容量、满池阻塞、满池同拍消费不偷接、空池无组合直通 | UQ-CAPACITY | 实际消费与信用由父级 `DeqModule` 承接 |
| 顺序 | 同文档第 4 节；按 SQ 程序顺序保存和输出，允许普通 store 间隙及物理双槽多轮回绕 | UQ-ORDER | SQ 分配顺序与 `addrReadyPtr` 由上层 SQ 生成 |
| 页号 | 同文档第 1、4 节；完整保存 `paddr[47:12]`，有效输出低 12 位固定 0，输入 offset 不泄漏 | UQ-PAGE | 第一页地址、store 数据和低 12 位 offset 由上游 STA/Deq 负责 |
| 前递可见性 | 同文档第 4 节；未到 Deq 消费的活跃第二页地址向 `ForwardModule` 可见 | UQ-FORWARD | `ForwardModule` 的匹配、转发数据与 `forwardInvalid` 由上层负责 |
| 背压保持 | 同文档第 2、4 节；`toDeqModule.ready=0` 时已接受 head 与 forward 内容稳定，禁用输入变化不影响旧内容 | UQ-HOLD | Deq 背压与消费由父级 `DeqModule` 承接 |
| 恢复取消 | 同文档第 1、2、4 节；按 `SqPtr.needFlush`（`isNotBefore`，等 cutoff 也取消）取消已分配后缀，幸存前缀顺序不变，redirect 拍阻断输入 | UQ-REDIRECT | redirect 恢复指针和 committed 前缀由上层 SQ/ROB 逻辑生成；本层不证明 Deq 侧消费语义 |
| 槽位复用 | 同文档第 4 节；被消费/取消的物理槽可保存新 SQ 和新页，不串旧身份 | UQ-REUSE | 新请求合法身份与顺序由生产者保证 |
| 空闲与未分配 | 同文档第 2、4 节；禁用输入 payload、空闲 ready 和未分配 entry 不制造义务 | UQ-IDLE | 未分配 entry 的 payload 不定义，不比较 |
| 并发排空 | 同文档第 4 节；合法单 hot 流量与背压、恢复组合在公平消费下排空 | UQ-CONCURRENT | 公平消费与有限观察窗口由测试环境定义 |
| 待确认范围 | 用户指令未明确硬件全通过与报告交付的验收口径；文档与当前源码行号/基线存在差异 | UQ-EXIT-SCOPE、UQ-SOURCE-VERSION | 需要用户或负责人确认；确认前保持 open |

本层不负责：`ForwardModule` 的转发判断与数据选择、`DeqModule` 的第二页地址生成/写 Sbuffer/`fromUnalignQueue.ready` 语义、`EnterSbufferQueue`、`PhysicalStoreQueue` 与 `LsqWrapper` 的父级组合、SQ 指针与 `addrReadyPtr`/`redirect` 的生成，以及跨页 store 第二页在 UQ 释放后的整核可见性（`design__README.md` 第 4 节 `IWL-UQ-SECOND-PAGE` 未证明）。这些属于上层承接，不因本 DUT 通过而自动通过。

## 4. 合法输入域与关键时序

1. accepted 输入必须 one-hot：两路可同时 valid 但 SQ 不同，只有 `addrReadyPtr` 相等的一路 fire；不得同拍使两路都匹配并 fire。`Mux1H` 不是多请求仲裁，两个同时有效且相同 SQ 的请求不能作为普通随机输入。
2. 新请求严格按完整 SQ 程序顺序推进，不对同一个仍活跃 SQ 重复分配；跨页 store 之间允许普通 store 间隙；活跃/redirect 年龄域不得跨半圈 128 的歧义边界。
3. 满时即使同拍 head 被消费也不接受新请求：本块由 `!full` 门控，没有同拍满池复用；空队列也没有组合直通。
4. redirect 时两路输入 ready 全部为 0，即使有请求匹配 `addrReadyPtr` 也不能接受。被取消条目是按 SQ 顺序排列的后缀，tail 回退取消数量；幸存前缀顺序不变；`SqPtr.needFlush` 使用 `isNotBefore`，等于 cutoff 也取消，按 SQ64×2 与两个 flag 构成的四圈身份和环形年龄处理，不能按 `value` 单独比较。
5. 当前生成 top 的 head valid 不被当拍 redirect 组合抑制，`forwardValid` 也在边沿后清除；不能错误要求其当拍归零。普通合法组合允许消费幸存 head 并取消年轻后缀，不允许消费同拍被取消的 head。合法域来自上游 DeqModule 只消费已提交 store 的第二地址（committed 前缀），已提交 head 不能被同一 SQ 恢复取消；适配/参考入口须拒绝取消已提交 head 的输入组合（候选依据：`UnalignQueue/design__unalign-queue.md#2` 第 5 条）。
6. 被背压时已接受 head 应稳定；禁用输入 payload 任意变化不得影响旧 entry 或 `forwardValid`。reset 是中止全部旧 UID 的事件，不当作 Deq 消费；未接受的 attempt 不算所有者。
7. 时序采样（`design__unalign-queue.md` 第 3 节）：DriveStable 采样旧状态，输入 ready 来自旧占用、当前完整 SQ 比较和 redirect，head valid/packet 来自旧最老请求，`forwardValid` 及有效 payload 来自旧各槽；RisingEdge 记录实际 head fire，按合法恢复取消后缀，再将实际 accepted 唯一请求追加；reset 清除全部。
8. 独立参考：UID 顺序列表、SQ 环形身份、页号及独立的接受/消费/恢复账本；为验证公开 forward 槽位归属可由接受序号 mod 2 和取消导致的 tail 回退计算槽位，不能读取 DUT 指针或 `allocated` 作为 oracle；每个实际输出字段与原请求身份比较，取消 checked 等待后续新 UID 在复用位置真实输出并消费。

RTL 实现核对补充（`inferred`，仅作为候选实现细节，不作为独立要求）：`UnalignQueue.sv` 中 `allocated_0/1`、`enqPtr`、`deqPtr` 为异步复位，`entries_0/1` payload 寄存器不复位；`empty/full` 由 1 位 value 与 1 位 flag 指针比较；`needCancel` 在 `allocated` 为真时按 `first_flag ^ redirect_first_flag` 与 `{second_flag,value} >= {redirect_second_flag,redirect_value}` 计算；`io_toDeqModule_valid = ~empty` 不受 redirect 组合门控；`forwardValid = allocated`；`fromStaS1_*_ready` 由 `~full`、完整 SQ 相等和 `~redirect_valid` 组合。后续阶段需用独立 oracle 和成对控制核对这些实现推断，不能从 RTL 反推需求全集。

### 4.1 检查点字段、有效相位、独立比较与完成义务

3.3 对 YAML `checkpoints` 的细化核对如下，不新增实际采样或运行要求：

- **有效采样相位**：DriveStable 在上升沿前读取组合 `fromStaS1[0..1].ready`、`toDeqModule.valid`、`forwardValid[0..1]` 与已接受条目的 `bits`/`forwardEntries`（来自旧状态），用于逐拍门控与稳定性比较；RisingEdge 以 `fromStaS1[i].valid && fromStaS1[i].ready` 记接受，以 `toDeqModule.valid && toDeqModule.ready` 记 head 消费，以 `redirect.valid` 记取消，以 `reset` 记中止；同一拍所有通道比较使用同一快照。
- **观察字段与独立比较器**：期望只来自输入历史账本（接受顺序、完整 `sqIdx` 三字段身份、`paddr[47:12]` 页号、消费/取消/reset 账本与公开槽位推算），不读取 DUT `allocated`/`enqPtr`/`deqPtr`。有效 head 与 `forwardValid=1` 槽的 `paddr[47:0]` 必须等于 `{输入 paddr[47:12], 12'b0}`；`toDeqModule.valid`、`bits.sqIdx.{first_flag,second_flag,value}`、两路 `fromStaS1.ready` 和 `forwardValid[0..1]` 逐字段精确比较。
- **完成义务**：每个检查点要求有限观察窗口内全部已接受 UID 结清（消费、取消或 reset 中止）；取消 checked 须等待同物理槽后续新 UID 真实输出并消费；reset 后旧 UID 不得再出现；禁止重复消费、额外有效响应与旧身份公开。
- **未决项**：C-EXIT-SCOPE、C-SOURCE-VERSION 无独立硬件判据，保持 `open`，不计入 checked；无 `full`/`empty` 端口，占用与满池只能由公开 ready/valid/forwardValid 与独立账本间接证明；`debugRobIdx` 无导出端口不纳入本层；未分配槽 `forwardEntries` payload 不比较（仅 `forwardValid=1` 时比较）。这些范围保留在 2.1 与后续验证规格残余中，不因端口现状关闭或放宽要求。

## 5. 主要风险

- 合法输入域风险：两路同 SQ 双 valid 会触发非 one-hot 接受；必须在适配/参考入口拒绝并作为静态 domain 检查，不能当作正常功能反例，也不能通过收窄合法 hint/redirect 情形迎合 RTL。
- 满池与同拍消费风险：容易错误期待满池同拍消费释放槽位后立即可接受；本块是 `!full` 门控，无同拍满池复用。
- redirect 与同拍消费风险：head valid 不在当拍组合归零，`forwardValid` 边沿后清除；合法组合允许消费幸存 head 并取消年轻 suffix，不允许消费同拍被取消 head。
- SQ 身份与回绕风险：`first_flag`、`second_flag`、`value[5:0]` 构成四圈环形身份；`needFlush` 按 `isNotBefore` 处理等 cutoff，不能按 `value` 单独比较，且年龄域不能跨半圈 128 歧义边界。
- 页号位宽与 offset 泄漏风险：仅保存 `paddr[47:12]`，有效 head/forward 低 12 位必须为 0；输入低 12 位不能泄漏到预期输出。
- 槽位复用与陈旧转发风险：取消/消费后槽位可立即保存新身份，必须检查 `forwardValid` 清除与旧身份不串入新 UID；取消 checked 必须等待同物理槽新 UID 真实消费见证。
- 复位风险：reset 中止全部旧 UID，不是 Deq 消费；entry payload 寄存器不复位意味着无效槽位内容未定义，不能把未分配 entry 当作有效输出比较。
- 版本与依据风险：`design__unalign-queue.md` 第 1 节引用 `NewStoreQueue.scala:1430-1515`，而本次提供的源码中 `UnalignQueue` 类位于 1501–1587 行；`design__README.md` 声明未获设计 owner 批准；`input_inventory.json` 的 `documents` 为空。不能把历史报告行号、历史 PASS/覆盖数字当作当前证据，关键规则需要确认。
- 验收口径风险：用户指令要求构建环境、运行仿真、验证功能正确性与覆盖并报告已验证结果和局限，但未明确是要求硬件功能全部通过还是允许披露未完成范围的报告交付；未确认前不能降低验收标准或宣称硬件通过。
- 构建与运行风险：本阶段尚未构建原生 DUT 包，尚未实现 env/model/checker/coverage/tests；不能用 Python 替身或文档/构建/smoke 代替真实 RTL 功能证据。
- 观察精度风险：top 无 full/empty 端口且删除调试字段，只能依赖公开输出与独立账本；不能读取 DUT 内部指针/allocated 作为 oracle，也不能把端口现状当需求全集。

## 6. 覆盖目标与退出约定

覆盖目标（本阶段仅约定，尚未采集或执行）：

- 功能覆盖：按 `guide_doc/ut_coverage.md` 默认目标为 100%；覆盖点/交叉按合同和场景实现，不删 bin、不降 goal、不缩小交叉、不扩大排除范围；覆盖 bin 命中不等于独立 oracle 与实际比较通过。
- 原生覆盖：`ut_native_coverage_thresholds=default`，行/分支/翻转默认目标 90%；行覆盖必须采集；所有零点逐项复核并分类，缺少计数不能当通过；不能靠删点或降低目标取得绿色结果。
- 行为覆盖：上述 11 个行为族都需要在后续阶段建立 active 场景、合法激励、独立 expected、真实观察点、完成义务和成对控制；至少每个 confirmed 要求有一个 active 场景或显式处置；open 项在确认前保持未证明。
- 证据要求：需要当前签名完整运行（全量）与独立输入历史审计；未执行、依据不足或残余项不得标 PASS；真实 FAIL 保留并归因。

退出约定与待确认项：

- 用户指令为构建 UnalignQueue 的 Toffee 单元测试环境、运行仿真、验证功能正确性与覆盖，并报告已验证结果和局限。
- 未明确的关键条件：本次是要求硬件功能全部通过（所有 active 场景 PASS、功能覆盖达标、原生覆盖目标满足、无必验缺口）才可交付，还是允许在如实披露未完成范围、FAIL、未证明项和残余责任的前提下交付验证报告。该条件记录为 `UQ-EXIT-SCOPE`（`basis: open`），请用户确认；确认前不自行豁免必验项，不把报告交付当硬件通过。
- 另需确认 `UQ-SOURCE-VERSION`：设计文档行号与当前源码/基线差异，以及是否需要设计 owner 批准的规格；确认前保持 open。
- 本阶段完成 DUT 功能与端口理解：`input_inventory.json` 已核对，设计规格正文、端口/协议表、行为族、要求（均为 `inferred`/`open`）与检查点已写入；不提前编写用例，不运行 DUT，不声称已验证。环境、模型、检查器、覆盖与测试由后续独立阶段实现并运行。独立规格缺失属于来源缺口，保持 `next_action` 交由用户/负责人提供。

### 6.1 规格复核记录（3.4.2）

- 核对范围：`UnalignQueue/design__unalign-queue.md` 第 1–8 节（含第 4 节 11 个功能组与第 2、3 节协议/时序）、`UnalignQueue/design__README.md` 第 1–4 节层次与未证明边界、当前 `UnalignQueue/UnalignQueue.sv` 顶层端口与源码局部实现，以及本规格的 `behavior_groups`、13 条 `requirements`、13 条 `checkpoints` 与第 2.1 观察精度表。
- 核对结论：11 个候选功能组 UQ-RESET/ADMIT/CAPACITY/ORDER/PAGE/FORWARD/HOLD/REDIRECT/REUSE/IDLE/CONCURRENT 与本规格行为族、要求和检查点一一对应且表达同一承诺；候选文档第 2 节 6 条合法生产者/消费者协议已分别落入第 4 节 1–8 条与对应检查点；第 3 节时序/独立参考已落入第 4 节 7–8 条；原文未发现未入规格的独立要求。`input_inventory.json` 为 `document_mode=derive`、`documents={}` 且无启动捕获独立规格，故不补造逐行映射，来源保持 `inferred`/`open`。
- 实际修正：① 第 4 节第 5 条补充 DeqModule committed 前缀合法域（已提交 head 不能被同一 SQ 恢复取消，适配/参考入口拒绝该组合）；② UQ-REDIRECT `precondition` 同步该合法域约束；③ C-REDIRECT `stimulus` 补充“幸存 head 消费与年轻后缀取消同拍”；④ C-REUSE `stimulus` 补充“取消导致 tail 回退”后的槽位复用情形。其余分组、要求、检查点未见错链或遗漏，保持原语义。
- 待确认项：UQ-EXIT-SCOPE（交付验收口径）与 UQ-SOURCE-VERSION（源码行号/基线及设计 owner 批准）保持 `open`；`debugRobIdx` 观察与 `full`/`empty` 端口限制、跨页第二页释放后整核可见性 IWL-UQ-SECOND-PAGE 属上层/未证明范围，不因复核关闭。

```yaml
kind: design
dut: UnalignQueue
behavior_groups:
  - id: G-RESET
    behavior: "复位清除已分配占用与指针状态，中止全部旧 UID；reset 不是 Deq 消费，旧条目不得在复位后作为有效输出或转发可见"
    source: "UnalignQueue/design__unalign-queue.md#2,#4"
    responsibility: "本层 UnalignQueue 的复位响应；复位事件由测试/系统驱动，entry payload 复位细节仅能从 RTL 推断"
    requirements: [UQ-RESET]
  - id: G-ADMIT
    behavior: "只有完整 SQ 身份匹配 fromSQ.addrReadyPtr 且未满、无 redirect 的一路 STA 第二页请求被接受"
    source: "UnalignQueue/design__unalign-queue.md#2,#4"
    responsibility: "本层 UnalignQueue 的 ready 门控；生产者 STA 保证合法 one-hot 与 SQ 顺序，非法输入由适配/参考入口拒绝"
    requirements: [UQ-ADMIT]
  - id: G-CAPACITY
    behavior: "两项容量、满池阻塞、满池同拍消费不偷接、空池无组合直通"
    source: "UnalignQueue/design__unalign-queue.md#2,#4"
    responsibility: "本层 UnalignQueue 的容量与门控；实际消费与信用由父级 DeqModule 承接"
    requirements: [UQ-CAPACITY]
  - id: G-ORDER
    behavior: "按 SQ 程序顺序保存和输出，允许普通 store 间隙及物理双槽多轮回绕"
    source: "UnalignQueue/design__unalign-queue.md#4"
    responsibility: "本层 UnalignQueue 的顺序保持；SQ 分配顺序与 addrReadyPtr 由上层 SQ 生成"
    requirements: [UQ-ORDER]
  - id: G-PAGE
    behavior: "完整保存 paddr[47:12] 共 36 位，有效 head/forward 低 12 位固定 0，输入 offset 不泄漏"
    source: "UnalignQueue/design__unalign-queue.md#1,#4"
    responsibility: "本层 UnalignQueue 的第二页地址保存与输出；第一页地址、数据与 offset 由上游 STA/Deq 负责"
    requirements: [UQ-PAGE]
  - id: G-FORWARD
    behavior: "未到 Deq 消费的活跃第二页地址向 ForwardModule 可见，消费/取消/复用后不再公开旧身份"
    source: "UnalignQueue/design__unalign-queue.md#4"
    responsibility: "本层 UnalignQueue 的 forwardEntries/forwardValid 输出；ForwardModule 的匹配与转发判断由上层负责"
    requirements: [UQ-FORWARD]
  - id: G-HOLD
    behavior: "toDeqModule.ready=0 时已接受 head 与 forward 内容稳定，禁用输入变化不影响旧内容"
    source: "UnalignQueue/design__unalign-queue.md#2,#4"
    responsibility: "本层 UnalignQueue 的背压保持；Deq 背压与消费由父级 DeqModule 承接"
    requirements: [UQ-HOLD]
  - id: G-REDIRECT
    behavior: "按 SqPtr.needFlush 取消等 cutoff 及更年轻后缀，较老前缀幸存，redirect 拍阻断输入"
    source: "UnalignQueue/design__unalign-queue.md#1,#2,#4"
    responsibility: "本层 UnalignQueue 的恢复取消；redirect 恢复指针与 committed 前缀由上层 SQ/ROB 生成"
    requirements: [UQ-REDIRECT]
  - id: G-REUSE
    behavior: "被消费或取消的物理槽可保存新 SQ 和新页，不串旧身份"
    source: "UnalignQueue/design__unalign-queue.md#4"
    responsibility: "本层 UnalignQueue 的槽位复用；新请求合法身份与顺序由生产者保证"
    requirements: [UQ-REUSE]
  - id: G-IDLE
    behavior: "禁用输入 payload、空闲 ready 和未分配 entry 不制造义务"
    source: "UnalignQueue/design__unalign-queue.md#2,#4"
    responsibility: "本层 UnalignQueue 的空闲/未分配行为；未分配 entry 的 payload 不定义，不比较"
    requirements: [UQ-IDLE]
  - id: G-CONCURRENT
    behavior: "合法单 hot 流量与背压、恢复组合在公平消费下排空，完整输入/输出逐拍守恒"
    source: "UnalignQueue/design__unalign-queue.md#4"
    responsibility: "本层 UnalignQueue 的并发排空；公平消费与有限观察窗口由测试环境定义"
    requirements: [UQ-CONCURRENT]
  - id: G-OPEN-SCOPE
    behavior: "交付验收口径与设计依据版本/基线待用户或负责人确认，未确认前不得宣称硬件通过"
    source: "pending-user-confirmation"
    responsibility: "本层验证范围与交付约定；需要用户/负责人提供确认"
    requirements: [UQ-EXIT-SCOPE, UQ-SOURCE-VERSION]
requirements:
- id: UQ-RESET
  statement: 复位清除已分配占用与指针状态，中止全部旧 UID；reset 不是 Deq 消费，旧条目不得在复位后作为有效输出或转发可见
  precondition: 空、单/双在途及回绕等任意占用状态下 reset 有效
  observation: 复位后 fromStaS1 ready、toDeqModule valid/bits、forwardValid/forwardEntries 以及后续新 UID 的完整消费
  timing: 复位有效时中止旧 UID；复位后不得暴露旧身份，新 UID 在后续拍按正常规则完成
  source: UnalignQueue/design__unalign-queue.md#2,#4
  basis: inferred
  next_action: 请用户/设计负责人提供启动时捕获且未变化的复位合同并重启；确认复位生效方式（异步/同步）与 entry payload 不定义范围后，才可将本要求升为 confirmed。
- id: UQ-ADMIT
  statement: 只有完整 SQ 身份匹配 fromSQ.addrReadyPtr 且队列未满、无 redirect 的一路 STA 第二页请求被接受
  precondition: 两路 fromStaS1 输入满足合法 one-hot 与 SQ 顺序，fromSQ.addrReadyPtr 为完整 SqPtr
  observation: 两路 fromStaS1 ready、valid&&ready 实际接受以及后续真实 head 消费
  timing: ready 由旧占用、当前完整 SQ 比较和 redirect 组合决定；在 valid&&ready 的上升沿记为接受
  source: UnalignQueue/design__unalign-queue.md#2,#4
  basis: inferred
  next_action: 请用户/设计负责人提供启动时捕获的 STA/SQ 接口合同并重启，确认 one-hot 与 addrReadyPtr 完整匹配门控的独立依据后，才可将本要求升为 confirmed。
- id: UQ-CAPACITY
  statement: 两项容量、满池阻塞新请求、满池同拍消费不偷接、空池无组合直通
  precondition: 合法请求在空、单/双在途、满池及同拍消费状态下到达
  observation: fromStaS1 ready、toDeqModule valid/fire、下一拍接受与最终排空
  timing: 满时即使同拍 head 消费也不接受新请求；未满且合法时恢复接受
  source: UnalignQueue/design__unalign-queue.md#2,#4
  basis: inferred
  next_action: 请用户/设计负责人提供启动时捕获的容量/满池行为合同并重启，确认满池同拍消费与空池无直通的独立依据后，才可将本要求升为 confirmed。
- id: UQ-ORDER
  statement: 已接受条目按 SQ 程序顺序保存和输出，允许普通 store 间隙及物理双槽多轮回绕
  precondition: 合法输入按完整 SQ 程序顺序推进，不发生同活跃 SQ 重复分配
  observation: 每次真实 toDeqModule 握手沿的 paddr、完整 SQ 指针与接受顺序
  timing: 仅在 toDeqModule valid&&ready 的上升沿消费；允许背压
  source: UnalignQueue/design__unalign-queue.md#4
  basis: inferred
  next_action: 请用户/设计负责人提供启动时捕获的 SQ 顺序与槽位回绕合同并重启，确认独立依据后，才可将本要求升为 confirmed。
- id: UQ-PAGE
  statement: 完整保存第二物理页 paddr[47:12] 共 36 位，有效 head/forward 输出低 12 位为 0，输入低 12 位 offset 不泄漏
  precondition: 合法请求携带任意 36 位页号和不同低 12 位 offset
  observation: 真实 head 与 forwardEntries 输出的 paddr 高 36 位和低 12 位
  timing: 接受后在条目可见及被消费时保持该页号；输出低 12 位始终为 0
  source: UnalignQueue/design__unalign-queue.md#1,#4
  basis: inferred
  next_action: 请用户/设计负责人提供启动时捕获的 PAddrBits/页偏移接口规格并重启，确认 paddr[47:12] 保存与低 12 位清零的独立依据后，才可将本要求升为 confirmed。
- id: UQ-FORWARD
  statement: 未到 Deq 消费的活跃第二页地址向 ForwardModule 可见，消费/取消/复用后不再公开旧身份
  precondition: 条目已分配且未被消费或取消；ForwardModule 为上层消费者
  observation: 两个 slot 的 forwardValid 与 forwardEntries 字段，以及对应真实 head 消费
  timing: 接受后 forwardValid 有效；消费或取消在边沿后清除，复用后公开新身份
  source: UnalignQueue/design__unalign-queue.md#4
  basis: inferred
  next_action: 请用户/设计负责人提供启动时捕获的 ForwardModule 消费者合同并重启，确认 forwardEntries/forwardValid 可见性要求的独立依据后，才可将本要求升为 confirmed。
- id: UQ-HOLD
  statement: toDeqModule.ready=0 时已接受 head 与 forward 内容稳定，禁用输入 payload 变化不影响旧 entry 或 forwardValid
  precondition: 存在已接受条目且 Deq 背压或输入无效
  observation: 背压期间 toDeqModule.bits 与 forwardEntries/forwardValid 稳定性，以及释放后的真实消费
  timing: 背压期间保持稳定；释放后 head 只消费一次
  source: UnalignQueue/design__unalign-queue.md#2,#4
  basis: inferred
  next_action: 请用户/设计负责人提供启动时捕获的 Deq 背压保持合同并重启，确认背压稳定与禁用 payload 不影响旧条目的独立依据后，才可将本要求升为 confirmed。
- id: UQ-REDIRECT
  statement: redirect 拍两路输入 ready 为 0；按 SqPtr.needFlush 取消等 cutoff 及更年轻后缀，较老前缀幸存且顺序不变
  precondition: 存在已分配条目时施加合法 redirect 恢复指针，满足 SQ 环形年龄域不跨半圈 128 歧义边界，且 redirect 不取消已提交 head（DeqModule committed 前缀合法域约束）
  observation: redirect 拍两路 ready、redirect 后 forwardValid、幸存 head 输出与后续新 UID 消费
  timing: redirect 拍不接受新请求；取消后缀 tail 回退取消数量；等 cutoff 也取消；不要求 head valid 当拍组合归零
  source: UnalignQueue/design__unalign-queue.md#1,#2,#4
  basis: inferred
  next_action: 请用户/设计负责人提供启动时捕获的 SQ 恢复指针与 needFlush/isNotBefore 合同并重启，确认取消边界和四圈身份的独立依据后，才可将本要求升为 confirmed。
- id: UQ-REUSE
  statement: 被消费或取消的物理槽可保存新 SQ 和新页，不串旧身份
  precondition: 槽位被消费或取消后，合法新 UID 在复用位置到达
  observation: 同槽新 UID 的 forwardEntries 与真实 head 消费字段
  timing: 取消 checked 等待后续新 UID 在复用位置真实输出并消费；新 UID 在有限窗口内完成
  source: UnalignQueue/design__unalign-queue.md#4
  basis: inferred
  next_action: 请用户/设计负责人提供启动时捕获的槽位复用合同并重启，确认旧身份不串入新条目的独立依据后，才可将本要求升为 confirmed。
- id: UQ-IDLE
  statement: 禁用输入 payload、空闲 ready 和未分配 entry 不制造输出义务
  precondition: 空闲、禁用输入或存在未分配槽位
  observation: fromStaS1 ready、toDeqModule valid、forwardValid 与有效槽 forwardEntries
  timing: 每个采样拍按完整身份/满/redirect 规则精确检查 ready；禁用 payload 不影响旧条目
  source: UnalignQueue/design__unalign-queue.md#2,#4
  basis: inferred
  next_action: 请用户/设计负责人提供启动时捕获的空闲/禁用输入义务边界合同并重启，确认未分配 payload 不定义的适用范围后，才可将本要求升为 confirmed。
- id: UQ-CONCURRENT
  statement: 合法单 hot 流量与背压、恢复组合在公平消费下排空，完整输入/输出逐拍守恒
  precondition: 固定随机种子下的合法单 hot 请求、背压、消费与恢复组合
  observation: 逐拍输入接受/输出消费/取消账本与最终排空
  timing: 在有限观察窗口内完成排空；成功场景全部已接受条目结清
  source: UnalignQueue/design__unalign-queue.md#4
  basis: inferred
  next_action: 请用户/设计负责人提供启动时捕获的并发排空/公平消费约定并重启，确认有限观察窗口与守恒要求的独立依据后，才可将本要求升为 confirmed。
- id: UQ-EXIT-SCOPE
  statement: 本次是要求硬件功能全部通过，还是允许在如实披露未完成范围、FAIL、未证明项和残余责任的前提下交付验证报告，尚未确认
  precondition: 用户明确交付验收口径
  observation: 用户确认记录与最终交付报告
  timing: 交付前确认；确认前不降低验收标准、不把未执行或未证明项标为通过
  source: pending-user-confirmation
  basis: open
  next_action: 请用户确认本次交付口径是硬件功能全部通过还是允许披露未完成范围的报告交付
- id: UQ-SOURCE-VERSION
  statement: 提供文档引用的源码行号与当前源码存在差异，目标基线版本及是否需要设计 owner 批准规格尚未确认
  precondition: 对照设计文档、当前源码与输入清单哈希
  observation: 文档行号、当前源码位置与 input_inventory RTL 哈希
  timing: 后续行为映射和实现前确认
  source: UnalignQueue/design__unalign-queue.md#1
  basis: open
  next_action: 请负责人确认目标基线版本与文档权威性；当前文档引用 NewStoreQueue.scala:1430-1515 而提供源码中类定义位于 1501-1587 行
checkpoints:
  - id: C-RESET
    requirement: UQ-RESET
    stimulus: "在空、单/双在途及回绕状态施加 reset，并随后提交新 UID"
    observation: "复位后 fromStaS1 ready、toDeqModule valid/bits、forwardValid 及新 UID 的真实 head 消费"
    comparison: "与独立 UID/占用账本比较：旧 UID 不得在复位后出现，reset 不计为 Deq 消费，新 UID 正常完成"
  - id: C-ADMIT
    requirement: UQ-ADMIT
    stimulus: "两路 fromStaS1 以合法 one-hot 提交与/不与 addrReadyPtr 完整 SQ 身份匹配的请求，含 first/second/value 负例及双 valid 不同 SQ"
    observation: "各入口 ready、实际 valid&&ready 接受以及后续真实 head 消费"
    comparison: "只有完整 SQ 身份匹配且未满、无 redirect 的一路被接受；未接受请求不产生条目或消费义务"
  - id: C-CAPACITY
    requirement: UQ-CAPACITY
    stimulus: "填满两个槽位，在满池且同拍 toDeqModule 消费时尝试新请求，并检查空池与消费后恢复"
    observation: "fromStaS1 ready、toDeqModule valid/fire 与下一拍接受"
    comparison: "满池阻塞新请求且不偷接同拍消费释放的槽位；空池无组合直通；未满且合法时恢复接受并最终排空"
  - id: C-ORDER
    requirement: UQ-ORDER
    stimulus: "按 SQ 程序顺序接受带稀疏 SQ 间隙的多笔跨页第二页请求，覆盖两个物理槽多轮回绕"
    observation: "每次真实 toDeqModule 握手沿的 paddr 与完整 SQ 指针及接受顺序"
    comparison: "与独立 UID 顺序列表比较，按接受顺序逐项消费且无丢失、重复或乱序"
  - id: C-PAGE
    requirement: UQ-PAGE
    stimulus: "覆盖两个 slot/lane、36 位页号 walking one/zero 及不同输入低 12 位 offset"
    observation: "真实 head 与 forwardEntries 输出的 paddr 高 36 位和低 12 位"
    comparison: "独立期望 paddr 等于输入 paddr[47:12] 拼接 12 位零；输入 offset 不泄漏，有效 head/forward 低 12 位为 0"
  - id: C-FORWARD
    requirement: UQ-FORWARD
    stimulus: "接受不同身份请求后观察 forwardEntries/forwardValid，并在消费、取消、复用后继续观察"
    observation: "两个 slot 的 forwardValid 与 forwardEntries 字段，以及对应真实 head 消费"
    comparison: "仅已分配且未被取消/消费的 slot 公开有效；其 paddr/sqIdx 与独立账本一致；取消/消费/复用后旧身份不再以 forwardValid 公开"
  - id: C-HOLD
    requirement: UQ-HOLD
    stimulus: "toDeqModule.ready=0 持续背压，期间改变禁用输入 payload 或保持空闲，随后释放 ready"
    observation: "背压期间 toDeqModule.bits 与 forwardEntries/forwardValid 稳定性，以及释放后的真实消费"
    comparison: "背压期间已接受 head 和 forward 内容稳定；禁用输入变化不影响旧条目；释放后 head 只消费一次"
  - id: C-REDIRECT
    requirement: UQ-REDIRECT
    stimulus: "在 0/1/2 项在途、等 cutoff、较老前缀幸存及年轻后缀被取消、幸存 head 消费与年轻后缀取消同拍、连续恢复和跨圈/双 flag 边界下施加 redirect，并验证输入阻断"
    observation: "redirect 拍两路 ready、redirect 后 forwardValid、幸存 head 输出与后续新 UID 消费"
    comparison: "按 SqPtr.needFlush/isNotBefore 与独立 SQ 环形年龄账本取消等 cutoff 及更年轻后缀，保留较老前缀顺序；redirect 拍不接受新请求；不要求 head valid 当拍组合归零"
  - id: C-REUSE
    requirement: UQ-REUSE
    stimulus: "在消费或取消（含取消导致 tail 回退）后于同一物理槽保存新 SQ 和新页（相同或不同页），并提交新 UID"
    observation: "同槽新 UID 的 forwardEntries 与真实 head 消费字段"
    comparison: "旧身份不串入新条目；新 UID 的页号和 SQ 指针逐字段匹配独立账本并在有限窗口内完成"
  - id: C-IDLE
    requirement: UQ-IDLE
    stimulus: "空闲及禁用输入时改变 fromStaS1 payload 与无关输入"
    observation: "fromStaS1 ready、toDeqModule valid、forwardValid 与有效槽 forwardEntries"
    comparison: "空闲 ready 按完整身份/满/redirect 规则精确检查；禁用 payload 和未分配 entry 不制造输出义务，未分配 payload 不比较"
  - id: C-CONCURRENT
    requirement: UQ-CONCURRENT
    stimulus: "固定随机种子下生成合法单 hot 请求、背压、消费与恢复组合，覆盖多轮回绕"
    observation: "逐拍输入接受/输出消费/取消账本与最终排空"
    comparison: "独立账本逐拍核对全部合法字段，接受等于消费加取消加 reset 中止，所有成功场景在有限观察窗口内排空；不把覆盖命中或退出码当正确性"
  - id: C-EXIT-SCOPE
    requirement: UQ-EXIT-SCOPE
    stimulus: "向用户确认交付标准是硬件功能全部通过还是允许披露未完成范围的报告交付"
    observation: "用户确认记录与最终交付报告"
    comparison: "按用户确认的验收口径判定；确认前保持 open，不把未执行/未证明/FAIL 项写为通过"
  - id: C-SOURCE-VERSION
    requirement: UQ-SOURCE-VERSION
    stimulus: "对照提供文档的源码行号与当前源码/哈希"
    observation: "文档引用行号、当前源码位置和 input_inventory RTL 哈希"
    comparison: "确认目标基线一致或记录差异与影响；未确认前不把历史行号或历史报告当作当前证据"
```
