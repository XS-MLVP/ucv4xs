
# VirtualLoadQueue 设计规格

## 1. 本次 DUT、参数与输入版本

- 本次 DUT：top `VirtualLoadQueue`，工程 `ut_project`，testbench `virtualloadqueue`，bench 为工作区根；登记测试入口 `ut_project/tests`，环境入口 `ut_project/env/__init__.py`。
- 输入盘点：`ut_project/results/input_inventory.json` 由 `UTProject(action="inspect")` 生成；`document_mode=derive`，`documents={}`，即没有登记为独立输入的规格文档。
- RTL 输入及 SHA-256：`VirtualLoadQueue/VirtualLoadQueue.sv`（fca2139930ccebe7d2c01f56927320debd59adba36eac4b9b14d714465b164f0）、`VirtualLoadQueue/VirtualLoadQueue.scala`（086e2494bf578ffe1e726566c37613e10662601ac8cd6090dda49bfb8f97a436）、`VirtualLoadQueue/LoadQueue.scala`（92514a1c7e991b44cb58ac1ef37d1a65f368e3e21b0424a80870bb83f4617559）。`VirtualLoadQueue/filelist.f` 仅列出 `VirtualLoadQueue.sv`。
- 参数与版本（inferred，待独立规格或负责人确认）：由生成 RTL 端口宽度和所提供合同共同得到——`VirtualLoadQueueSize=120`（LqPtr 为 1 位 flag + 7 位 value，非 2 的幂）、8 路 dispatch `enq.req_0..7`、3 路 load writeback `ldin_0..2`、`CommitWidth=8`（`io_lqDeq_bits[3:0]`，每拍最多释放 8 项）、ROB 指针为 1 位 flag + 8 位 value（合同给出 `RobSize=160`）。
- 工作区启动时提供的说明文件：`VirtualLoadQueue/design__virtual-load-queue.md`、`VirtualLoadQueue/design__README.md`、`VirtualLoadQueue/verification__README.md`、`VirtualLoadQueue/verification__plan.md`。这些文件为验证侧从开源 Scala/RTL 整理的合同，`design__README.md` 明确声明“未声明设计 owner 批准”，因此不作为独立确认依据；在 `derive` 模式下相关要求保持 inferred，直至取得设计 owner 提供的版本化规格。
- 历史引用缺口：合同引用的 `vlq-20261018.md` 报告、`RobEnqPtrWrapper.sv` 与 `RobBundles.scala` 不在本工作区输入中；历史基线（`public-e716c7658`/`public-a0c2a26cb` 等）的 PASS、覆盖百分比和首轮结果不构成本轮证据。

## 2. 实际导出接口与观察边界

依据实际生成 top `VirtualLoadQueue/VirtualLoadQueue.sv` 的模块声明（第 46–130 行）：

| 方向 | 端口 | 说明 |
|---|---|---|
| 输入 | `clock`、`reset` | 时钟与复位 |
| 输入 | `io_redirect_valid`、`io_redirect_bits_level`、`io_redirect_bits_robIdx_flag/value[7:0]/isFormer` | redirect/flush 控制与 ROB 身份 |
| 输入 | `io_enq_req_0..7_valid`、`..._robIdx_flag/value[7:0]/isFormer`、`..._lqIdx_flag/value[6:0]`、`..._numLsElem[4:0]` | 8 路 dispatch 请求，保留 ROB 身份、LQ 索引和流数 |
| 输入 | `io_ldin_0..2_valid`、`..._uop_lqIdx_value[6:0]`、`..._updateAddrValid`、`..._rep_info_need_rep` | 3 路 load writeback，保留 LQ value、地址有效与是否需重放 |
| 输出 | `io_ldWbPtr_flag`、`io_ldWbPtr_value[6:0]` | 出队/写回指针 |
| 输出 | `io_lqDeq_valid`、`io_lqDeq_bits[3:0]` | 本拍报告的可释放项数 |
| 输出 | `io_lqRedirect_valid`、`io_lqRedirect_bits_flag/value[6:0]` | 恢复后的 LQ 指针 |
| 输出 | `io_lqRecoverStall` | 恢复停顿指示 |

实际 top 未导出的源码接口：`enq.canAccept`、`enq.sqCanAccept`、`enq.needAlloc`、`enq.resp`、`lqFull`、`ldin.ready` 以及 `lqEmpty`。这些字段不能绑定、不能计作已测；容量合法性由独立 dispatch 账本在激励侧约束，`StoreQueue` 可接收约束留给实际保留该连接的父级/分配控制器验证。

观察边界冲突（open）：所提供合同 `design__virtual-load-queue.md` 第 1 节把 `lqEmpty` 列为输出、第 3 节定义其精确时序，但当前实际生成 top 的端口表没有 `io_lqEmpty`。两侧证据均保留：不按 RTL 静默改写合同，也不宣称 `lqEmpty` 可观察或已验证。该义务当前不可在本 top 上检查，需要设计 owner/用户确认是合同过期还是导出裁剪；关闭前保持未证明。

所有 `valid=false` 时的输出 payload（`io_lqDeq_bits`、`io_lqRedirect_bits` 等）按合同为 don't-care，不用比较无效 payload 来消除覆盖缺口。

### 2.1 时钟、复位、方向、位宽与握手边界

依据实际生成 top（`VirtualLoadQueue/VirtualLoadQueue.sv:46-130`）与源码 `VirtualLoadQueue/VirtualLoadQueue.scala:41-58,234-263`：

- 时钟与复位：单时钟 `clock`（上升沿采样）；`reset` 为高有效复位。生成 RTL 中仅 `allocated_*`、`enqPtrExt_*`、`lastNeedCancel_r_*`、`lastEnqCancel_next_r`、`redirectCancelCount`、`lastCommitCount_next_r`、`deqPtr_r_*`、`io_lqDeq_bits_next_r` 带异步复位（`VirtualLoadQueue.sv:13592-13842`）；`lastCycleRedirect_valid`、`lastLastCycleRedirect_valid`、`io_lqDeq_valid_REG`、`io_lqRedirect_valid_REG`、`io_lqRedirect_bits_r_*`、`io_lqRecoverStall_REG` 等输出流水寄存器无复位（`VirtualLoadQueue.sv:22145-22155`）。因此复位期间输入须 idle、保持至少 6 拍，并在释放后留空拍清除无复位流水；此复位范围与保持时长目前仅有 RTL/合同推导（inferred），待 owner 确认。
- 方向与位宽：8 路 dispatch 输入字段（`valid` 1、`robIdx_flag` 1/`robIdx_value` 8/`robIdx_isFormer` 1、`lqIdx_flag` 1/`lqIdx_value` 7、`numLsElem` 5）与 3 路 ldin 输入字段（`valid` 1、`uop_lqIdx_value` 7、`updateAddrValid` 1、`rep_info_need_rep` 1）均为输入；输出为 `io_ldWbPtr_flag`(1)/`io_ldWbPtr_value`(7)、`io_lqDeq_valid`(1)/`io_lqDeq_bits`(4)、`io_lqRedirect_valid`(1)/`io_lqRedirect_bits_flag`(1)/`io_lqRedirect_bits_value`(7)、`io_lqRecoverStall`(1)。`io_lqDeq_bits` 为 4 位，表示每拍释放 0..8 项（`CommitWidth=8`）。
- 握手边界：本 top 的 dispatch、writeback、redirect 均无输入 ready/backpressure 端口；`lqDeq`、`lqRedirect` 是 Valid-only 输出，无消费者 ready；`ldWbPtr`、`lqRecoverStall` 为电平输出。源码中的 `enq.canAccept`、`enq.sqCanAccept`、`enq.needAlloc`、`enq.resp`、`ldin.ready`、`lqFull` 均未导出。因此不虚构 ready/valid 握手或背压义务；输入合法性由独立激励账本保证，顶层写回 `ldin.valid` 恒被接受。
- 无效 payload：`valid=0` 时 `io_lqDeq_bits`、`io_lqRedirect_bits_flag/value` 为 don't-care，不比较。

### 2.2 观察点精度三向核对（observation-precision）

源码写者/读者位于 `VirtualLoadQueue.scala:68-71`（状态）、`:88-158`（指针与输出流水）、`:169-203`（dispatch 分配）、`:210-263`（释放与 WB）、`:267-269`（lqFull）；实际端口位于 `VirtualLoadQueue.sv:46-130`。逐字段核对如下：

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-LQEMPTY | `lqEmpty` | 1 bit | 无 `io_lqEmpty` | 合同 §1/§3 与父级 `LoadQueue.io.lqEmpty`（`LoadQueue.scala:218,265`） | 无端口且无合法观察路径，未验证（导出缺口/缺陷候选） | owner 确认合同过期或提供含该端口的 top | 设计 owner/用户 | 不能检查 empty 精确时序，不计 PASS |
| OBS-CANACCEPT | `enq.canAccept`/`sqCanAccept`/`needAlloc`/`resp` | 1/1/8/LqPtr | 未导出 | 父级 `LoadQueue`/`LsqEnqCtrl` 容量准入（`LoadQueue.scala:259`） | 有理由裁剪 + 外部容量约束 | 父级组合验证或 owner 确认本层不需要 | LoadQueue/LsqEnqCtrl | 本 top 不能拒绝非法容量，只能约束激励 |
| OBS-LDIN-READY | `ldin.ready` | 1 bit | 未导出（源码恒 true，`VirtualLoadQueue.scala:237`） | 上游不需要写回背压 | 有理由裁剪 | owner 确认恒真无副作用 | 设计 owner | 本层无写回背压义务 |
| OBS-WB-IDENTITY | WB 的 robIdx/LQ flag/exception/mmio/paddr/isvec 等 | 宽于导出 | 未导出（top 仅保留 `uop_lqIdx_value`/`updateAddrValid`/`need_rep`） | 合同 §1 明确删除；父级仍需其他模块保护 | 裁剪（缺 owner 批准） | owner 确认合法 WB 域由上游保证 | 父级/上游 | 不能要求拒绝 stale/wrong-epoch/异常 WB |
| OBS-DEBUG | `debug_mmio`/`debug_paddr`/`isvec` | 内部 | 未导出 | 调试/性能 | 裁剪，不属功能承诺 | — | — | 不作为验证目标 |
| OBS-LQDEP | `lqDeq.valid/bits` | 1+4 bit | 已导出 | dispatch/上层释放计数 | 已导出，可检查 | — | 本层 | 可核对连续前缀释放与守恒 |
| OBS-LDREDIRECT | `lqRedirect.valid/flag/value` | 1+1+7 bit | 已导出 | 父级恢复 | 已导出，可检查 | — | 本层 | 可核对恢复尾部与 stall 对齐 |
| OBS-LDWBP | `ldWbPtr.flag/value` | 1+7 bit | 已导出 | RAR/Replay | 已导出，可检查 | — | 本层 | 可核对指针前移与回绕 |
| OBS-RECOVERSTALL | `lqRecoverStall` | 1 bit | 已导出 | dispatch 停止 | 已导出，可检查 | — | 本层 | 可核对 stall 窗口 |
| OBS-ENQ-FIELDS | dispatch valid/robIdx/lqIdx/numLsElem | 1+1+8+1+1+7+5 bit/lane | 已导出 | 分配与取消 | 已导出，可检查 | — | 本层 | 独立账本据此计算区间与取消 |

## 3. 责任边界

| 行为族 | 来源与本层责任 | 本层 DUT 承接 | 出域、未证明或上层承接 | 关联要求 |
|---|---|---|---|---|
| 接口与观察边界 | 合同第 1 节与 top 端口；本层核对 valid-only、位宽、时钟复位与无效 payload | clock 上升沿采样；valid=0 的 payload 不比较；未导出接口不绑定 | canAccept/sqCanAccept/needAlloc/resp/lqFull/ldin.ready 裁剪由父级/上游承接 | VLQ-IFACE |
| 复位与生命周期起点 | 合同第 1–3、5 节；本层观察复位后指针与所有权 | 复位后回到空池与 0 号生命周期；旧完成、准备释放和恢复批次不得泄漏 | 复位生效沿与在途取消语义仅有 RTL/合同推导，保持 inferred | VLQ-RESET |
| 区间分配 | 合同第 2、5 节；本层按 `numLsElem` 接受连续流区间 | 8 路有效 lane 的区间按 lane 紧凑相接，稀疏 lane 不留洞，0 流表示空区间 | 最大单请求流数受 128-bit 向量/最小 8-bit 元素限制，不据 5 位宽度假定 31 流合法；容量准入协议不在本 top | VLQ-INTERVAL |
| 完成判定 | 合同第 2–3 节；本层只看 `ldin` 有效与两个门控 | 仅 `valid && !need_rep && updateAddrValid` 标记完成 | 异常、mmio、地址、ROB/LQ flag 身份字段已从 top 删除，不能要求拒绝 stale/wrong-epoch WB | VLQ-COMPLETE |
| 连续前缀释放 | 合同第 3 节；本层观察 `lqDeq` 与 `ldWbPtr` | 仅释放队头起连续已完成前缀（最多 8 项），排除本拍 redirect 取消项；同拍 WB 不零延迟释放 | 同拍 WB 完成结果与两阶段准备/前移时序需按合同验证 | VLQ-ORDER |
| 两阶段释放时序 | 合同第 3 节；本层观察 N 选批、N+1 前移与报告 | 先选批次并清 allocated，下一拍推进 ldWbPtr 并报告 lqDeq；不重复扫描 | 具体拍数需与生成 RTL 波形对齐 | VLQ-TIMING |
| lqEmpty 观察缺口 | 合同第 1、3 节 vs 实际 top 无 `io_lqEmpty` | 无合法观察路径，不能以 active 条目数替代 | 需设计 owner/用户确认合同过期或导出裁剪；关闭前保持 open/未证明 | VLQ-EMPTY |
| Redirect 与恢复 | 合同第 4–5 节；本层观察取消、stall 与恢复指针 | flushAfter/flushItself 精确取消年轻/同 slot 事务；同拍 dispatch 取消计入回退；`lqRecoverStall` 与 `lqRedirect` 对齐 | 连续/相邻 redirect 需分别保留恢复事务；恢复流水拍数待波形对齐 | VLQ-REDIRECT, VLQ-RECOVER |
| 重叠事件 | 合同第 2、4 节；本层核对完成/释放/取消/新分配重叠守恒 | 不复活已取消项、不重复释放、不把新生命周期误判为已完成 | 优先级与合法并发组合待 owner 确认 | VLQ-RACE |
| 回绕与槽位复用 | 合同第 2、5 节；本层观察 120 项非 2 幂回绕 | 跨 119→0、两种 flag、多圈后旧槽重分配需重新完成 | 不能用二进制截断模拟回绕；需独立账本验证 | VLQ-REUSE |
| 空闲与稳定性 | 合同第 5 节；本层观察无输入时指针/所有权稳定 | 空池、占用池、准备释放/恢复中的空拍仅未完成流水可推进 | 禁用口毒化 payload 不生效；无效输出 payload 不比较 | VLQ-IDLE |
| 容量合法性 | 合同第 1、2、5 节；激励侧独立 dispatch 账本 | 在外部合法容量约束内不丢流，恰满 120、余 1/2、跨尾可完成/恢复 | `canAccept/sqCanAccept/needAlloc/resp/lqFull` 未导出，不是本 DUT 已检查项 | VLQ-CAPACITY |
| 父级集成 | `design__README.md` 真实层次；本层不覆盖 | 无 | `LoadQueue`/`LsqWrapper` 的真实连接、`StoreQueue` 接收约束、取消反馈和业务子队列由父级验证承接 | 无（出域） |

所有需求的独立来源状态目前为 inferred（来源为启动时提供但未获 owner 批准的合同与 RTL）；在取得独立规格前不写 confirmed，也不把合同自身当作独立正确性证明。

### 3.1 功能点与检查点设计

13 条 requirements 已逐条写明行为、合法前提、可观察结果、时序与来源（见 YAML `requirements`），每条按可独立判定的承诺拆分，端口名和既有测试不替代功能定义。YAML `checkpoints` 为 13 条要求各给出唯一 ID 的检查点（C-IFACE 至 C-CAPACITY），每条明确合法 stimulus、观察字段与有效相位（clock 上升沿采样；valid=0 时 payload 不比较）、独立 oracle、比较规则与完成义务。无法观察或缺乏独立判据的部分保留未决：C-EMPTY 因 top 无 `io_lqEmpty` 保持 open/不计 PASS；C-TIMING/C-RECOVER 的实际流水拍数需与生成 RTL 波形对齐；C-RACE 重叠优先级与 C-IDLE 排空窗口待 owner 确认。本阶段仅完成检查点设计，不声称已执行、已采样或 checked。

## 4. 主要风险与未决项

| 风险/未决项 | 证据 | 影响 | 下一步 |
|---|---|---|---|
| `lqEmpty` 端口冲突 | 合同第 1、3 节 vs 实际 `VirtualLoadQueue.sv` 第 46–130 行 | 无法验证 empty 的延迟语义 | 请设计 owner/用户确认合同或导出；关闭前保持 open/未证明 |
| 缺少 owner 批准的独立规格 | `document_mode=derive`、`documents={}`、`design__README.md` 声明 | 所有需求只能为 inferred，不能宣称独立确认 | 请用户提供版本化设计规格或确认合同版本 |
| 120 非 2 幂回绕与 flag 语义 | 合同第 2、5 节；LqPtr 定义 | 指针比较/回绕错误会破坏分配与释放 | 用独立绝对序号账本和跨边界用例核对 |
| 两阶段释放与准备批次 | 合同第 3 节 | 同拍 WB 提前释放、旧头重复扫描或重复报告 | 用多拍观察和守恒账本核对 `ldWbPtr`/`lqDeq` |
| redirect/recover 多拍流水 | 合同第 4 节 | 取消数、恢复尾部、stall 窗口错位 | 用相邻/连续 redirect 与同拍 dispatch 检查 |
| 复位与在途取消语义 | 合同第 2、4 节 | 旧完成/恢复泄漏或错误取消 | 在非空、有完成、恢复中施加复位并核对 |
| 外部容量约束无握手端口 | 合同第 1、2 节 | 非法容量输入不能由 DUT 拒绝；只能约束激励 | 由独立 dispatch 账本保证合法域并记录边界 |
| 历史报告/文件缺失 | 合同引用 `vlq-20261018.md`、`RobEnqPtrWrapper.sv` | 无法复核历史首轮结果与 ROB 深度旁证 | 仅作背景，不作为本轮证据；需用户补充时再复核 |
| 顶层字段裁剪 | 实际 top 端口表 | WB 身份/异常/地址/向量等不能检查 | 在报告中明确未证明范围并移交父级 |
| 复位仅覆盖部分寄存器 | `VirtualLoadQueue.sv:13592-13842` vs `:22145-22155` | 复位释放后首拍可能残留旧 redirect/stall/valid 流水 | 复位期 idle 至少 6 拍并留空拍；仿真确认；请 owner 确认复位合同 |
| 合同 §4 恢复流水拍数与 RTL 对齐 | 合同 §4 表 vs `VirtualLoadQueue.sv:13837-13842,14444-14445,14808-14809,22145-22155` | 按错误拍数检查会产生假失败 | 运行前用波形确认 N..N+3 相位并按实际边沿定义 expected；差异属合同问题则上报 |
| 顶层无 dispatch/WB 握手 | top 端口表 | 不能靠 ready/valid 判断接受 | 用独立激励账本保证合法容量与写回域，按采样沿记录接受 |

## 5. 覆盖目标

- 功能覆盖：按 `guide_doc/ut_coverage.md` 默认目标 100% 核对各组、覆盖点和必要交叉；任务未另行约定更低目标。bin 命中不等于 reached/checked，必须有合法激励入口、真实采样沿和独立比较；场景标签、覆盖命中与实际字段比较分别记录。
- 原生覆盖：`ut_line_coverage=true`，`ut_native_coverage_thresholds=default`，即行覆盖 90%、分支覆盖 90%、翻转覆盖 90%；行计数必须采集，分支/翻转目标只对已采集指标生效。每个零计数点需按 `guide_doc/ut_coverage.md` 处置为 `gap`、`justified` 或 `optional`，必验缺口和未复核零点阻止覆盖阶段验收；不得删 bin、降低 goal、缩小交叉或扩大排除范围。
- 场景与完成义务：所有 active 场景必须真实执行并完成比较和完成义务；已实现测试不得保留 `assert False` 等空占位或放宽断言；合法输入下的真实设计失败保留 FAIL 并归因，不用 xfail/skip/waiver 消除。
- 自检：环境、模型、检查器和覆盖一致性自检必须整体 PASS，但自检 PASS 不等于 DUT 功能通过。

## 6. 退出约定与交付边界

- 本任务交付物是 Toffee UT 工程、真实仿真运行结果和验证报告（含已验证结果与局限说明）。按用户指令，报告交付允许如实披露未完成或未证明范围；报告交付不等于硬件验收通过，也不能把未运行、依据不足或不可观察的范围写成 PASS。
- 硬件通过（硬件验收）条件：独立要求已确认或明确排除；全部 active 场景经真实 DUT 运行、独立 oracle 比较和完成义务核对；功能覆盖目标达标；原生行/分支/翻转覆盖阈值达标且全部零点处置完成；无未解决必验缺口或未关闭的真实 RTL 失败；证据绑定当前输入、构建和运行回执。
- 允许披露范围的报告交付：可交付已执行并核对的 PASS/FAIL/UNVERIFIED 结果、未执行场景、`inferred/open` 要求、`lqEmpty` 不可观察等残余，但必须逐项列出原因、影响、承接方和关闭条件，不得宣称整体硬件通过。
- 需用户确认的关键条件：（1）是否接受以报告交付（如实披露未完成范围）作为本次退出，还是要求硬件通过；（2）提供 owner 批准的独立设计规格或确认 `design__virtual-load-queue.md` 的适用版本；（3）确认 `lqEmpty` 合同与当前 top 端口不一致的处置。

## 7. 规格复核记录（3.4.2）

- 核对范围：原始合同 `VirtualLoadQueue/design__virtual-load-queue.md` 第 1–7 节（含第 5 节人类可读功能表）、实际 top 端口表 `VirtualLoadQueue/VirtualLoadQueue.sv#L46-L130`、设计规格的 13 条 requirements、13 条 behavior_groups 与 13 条 checkpoints；无登记原始文档（`document_mode=derive`、`documents={}`），故不生成逐行映射。
- 含义核对：逐条确认来源条款、requirement 的行为/合法前提/观察/时序与 checkpoint 的 stimulus/observation/comparison/oracle/completion 表达同一承诺；第 5 节每个必需情形均已映射到对应 checkpoint。lqEmpty 延迟由 VLQ-EMPTY 保留 open，未混入 VLQ-TIMING 计为通过；同拍 WB+redirect、取消项不释放、恢复期老项释放、ROB 半区年龄与 former/latter 均已覆盖。
- 实际修正：VLQ-COMPLETE 补“同一生命周期最终合法完成只发生一次”；VLQ-TIMING 标注 lqEmpty 延迟归入 VLQ-EMPTY；VLQ-RECOVER 补无新 redirect 时解除 stall；C-ALLOC 补单请求≤16 流合法域；C-COMPLETE 补最终完成唯一性；C-TIMING 标注 empty 延迟不在本检查点比较；C-RECOVER 补 N..N+3 逐相观察与比较；§3 父级集成补取消反馈承接。
- 待确认项：所有 requirements 仍为 inferred（缺 owner 批准独立规格）；VLQ-EMPTY 因无 io_lqEmpty 保持 open；C-TIMING/C-RECOVER 实际流水拍数、C-RACE 重叠优先级、C-IDLE 排空窗口待 owner/波形对齐确认；这些不因本复核变为 PASS。

```yaml
kind: design
dut: VirtualLoadQueue
requirements:
  - id: VLQ-IFACE
    statement: "顶层端口方向、位宽与 valid-only 语义符合实际导出接口；clock 上升沿采样、reset 高有效复位；无效 payload 为 don't-care"
    precondition: "输入按导出端口驱动，不驱动输出；复位期间输入 idle"
    observation: "top 端口声明与输出采样值；valid=0 时只检查 valid 信号不比较 payload"
    timing: "输入在 clock 上升沿采样；reset 对带复位寄存器立即生效，无复位输出流水需空闲拍清除"
    source: "VirtualLoadQueue/VirtualLoadQueue.sv#L46-L130"
    basis: "inferred"
    next_action: "请设计 owner 确认 clock/reset 极性、复位范围与 valid-only 接口合同；确认前不作为独立 oracle"
  - id: VLQ-RESET
    statement: "复位恢复空池与 0 号生命周期，旧 allocated、完成状态、准备释放批次与恢复事务不得泄漏"
    precondition: "reset 有效且期间输入 idle；复位保持至少 6 拍并留出空拍清空无复位流水"
    observation: "io_ldWbPtr_flag/value=0，io_lqDeq_valid=0，io_lqRedirect_valid=0，io_lqRecoverStall=0；复位后重新 dispatch 从 0 号槽开始并可正常完成/释放"
    timing: "reset 沿清除带复位状态；无复位输出流水寄存器在复位后若干空闲拍内清空"
    source: "VirtualLoadQueue/design__virtual-load-queue.md#2"
    basis: "inferred"
    next_action: "请 owner 确认复位生效沿、保持拍数、在途条目取消语义以及无复位流水是否需要额外清零"
  - id: VLQ-INTERVAL
    statement: "每个有效 dispatch 请求按 numLsElem 分配连续流区间，所有有效 lane 的区间按 lane 顺序紧凑相接，稀疏 lane 不留洞，0 流表示空区间，最大单请求 16 流"
    precondition: "活跃区间与已预留容量合计不超过 120；lqIdx 与独立账本预期的连续分配位置一致；有效 lane 区间合法且不重叠占用生命周期"
    observation: "无逐项分配输出；通过后续合法 WB 完成后的 lqDeq_valid/bits、ldWbPtr 前移以及 redirect 恢复指针间接核对区间覆盖与长度"
    timing: "分配在 dispatch 采样沿生效；同拍 redirect 取消的新请求不建立条目，但其 numLsElem 仍进入预分配尾部并计入随后回退取消数"
    source: "VirtualLoadQueue/design__virtual-load-queue.md#2"
    basis: "inferred"
    next_action: "请 owner 确认 numLsElem 合法域、最大流数与稀疏 lane 紧凑规则，并确认可用哪些公开输出间接证明每项分配"
  - id: VLQ-COMPLETE
    statement: "只有 ldin 有效且 !need_rep 且 updateAddrValid 的写回才标记条目完成；need_rep=1 或 updateAddrValid=0 的写回可重复报告但不完成；同一生命周期最终合法完成只发生一次"
    precondition: "启用的 WB 指向当前生命周期仍占用且未完成的槽位；同拍 3 路 WB 地址不同；不注入 stale/wrong-epoch WB"
    observation: "通过队头阻塞与后续释放观察：抑制完成时头指针在至少 3 个观察边沿内不前移；合法完成后对应条目可被释放"
    timing: "完成状态在 WB 采样沿更新，进入下一拍旧状态供释放前缀选择；同拍 WB 不零延迟释放"
    source: "VirtualLoadQueue/design__virtual-load-queue.md#3"
    basis: "inferred"
    next_action: "请 owner 确认完成门控表达式、同拍多路 WB 与同槽冲突的合法域以及异常/身份字段删除后的责任边界"
  - id: VLQ-ORDER
    statement: "只释放从队头起连续已完成前缀，每拍最多 8 项，并排除本拍 redirect 取消的项；年轻项完成不能越过未完成老项"
    precondition: "已完成状态与队头指针合法；同拍 redirect 取消项不视为可释放"
    observation: "io_lqDeq_valid/io_lqDeq_bits 报告的释放数与 io_ldWbPtr_flag/value 的推进一致，累计释放等于独立账本中连续完成前缀，无重复或丢失"
    timing: "按两阶段释放流水（见 VLQ-TIMING）；释放前缀基于旧 completed 状态计算"
    source: "VirtualLoadQueue/design__virtual-load-queue.md#3"
    basis: "inferred"
    next_action: "请 owner 确认连续前缀选择、每拍上限 8 与同拍 redirect 排除规则"
  - id: VLQ-TIMING
    statement: "释放采用两阶段流水：先选批次并清 allocated，下一拍前移 ldWbPtr 并报告 lqDeq；同拍 WB 不零延迟释放，已准备批次不重复扫描（lqEmpty 的延迟归入 VLQ-EMPTY 保持 open）"
    precondition: "合法输入与旧状态；不把 WB 同拍结果当作旧状态"
    observation: "逐拍采样 io_ldWbPtr_flag/value、io_lqDeq_valid/bits；核对 N 拍选批、N+1 拍前移/报告，且无重复报告"
    timing: "以输入/决策上升沿为 N：N 选连续释放批次并清 allocated；N+1 推进 ldWbPtr 并给出同一批次 lqDeq.valid/bits"
    source: "VirtualLoadQueue/design__virtual-load-queue.md#3"
    basis: "inferred"
    next_action: "请 owner 确认两阶段释放拍数；在运行前用波形对齐合同 §3 表与生成 RTL 的实际边沿"
  - id: VLQ-EMPTY
    statement: "合同定义的 lqEmpty 为上一拍指针距离为空，但实际 top 未导出 io_lqEmpty，无法在本层观察"
    precondition: "任意合法运行；需要检查 empty 时序时"
    observation: "无导出端口；当前不能观察，不能以 active 条目数或内部信号替代公开输出"
    timing: "合同 §3 规定上一拍指针距离为空；实际 top 无对应时序可核对"
    source: "VirtualLoadQueue/design__virtual-load-queue.md#1"
    basis: "open"
    next_action: "请设计 owner/用户确认是合同过期还是导出裁剪；若需验证请提供含 lqEmpty 的 top 或更新合同；关闭前保持未证明"
  - id: VLQ-REUSE
    statement: "120 项非 2 幂指针按 flag+value 模 120 回绕，跨 119→0、两种 flag、多圈与旧槽重分配后不继承完成状态，需重新合法完成"
    precondition: "使用独立绝对序号账本，不以二进制截断模拟回绕；容量合法；重分配槽位前旧生命周期已结束"
    observation: "跨回绕边界的 io_ldWbPtr_flag/value 与 lqDeq 计数；旧槽重用后在收到新合法 WB 前不得被释放"
    timing: "指针前移/恢复回退均按模 120 环绕；重分配后完成状态清零并在新 WB 采样沿重新置位"
    source: "VirtualLoadQueue/design__virtual-load-queue.md#2"
    basis: "inferred"
    next_action: "请 owner 确认 LqPtr 回绕规则、flag 位语义与多圈合法域"
  - id: VLQ-REDIRECT
    statement: "redirect level=0 取消所有更年轻 ROB slot，level=1 连同同一 slot 取消；isFormer=true 早于同 entry latter；同 flag/value 不同 isFormer 不视为同一 slot；被取消项不得成为可释放项"
    precondition: "dispatch 的 ROB 年龄按顺序递增或共享同 entry former/latter，在途跨度保持单环半区内；redirect 编码合法"
    observation: "通过后续 lqDeq/ldWbPtr、lqRedirect_flag/value 与 lqRecoverStall 观察取消后存活项仍可完成释放、取消项不释放且恢复尾部正确"
    timing: "取消在 redirect 采样沿生效；同拍 dispatch 被取消项不建立条目但其流数计入随后回退"
    source: "VirtualLoadQueue/design__virtual-load-queue.md#4"
    basis: "inferred"
    next_action: "请 owner 确认 flushAfter/flushItself、former/latter 与同环半区年龄合同"
  - id: VLQ-RECOVER
    statement: "redirect 后多拍恢复：捕获取消数、以 lqRecoverStall 阻止新 dispatch、回退分配尾部但不退到新释放头之前，通过 lqRedirect.valid 给出同一实际恢复指针，并在无新 redirect 时解除 stall"
    precondition: "观察到 recover-stall 的拍不再发送新 dispatch；redirect 当拍允许已有在途 dispatch；连续/相邻 redirect 分别保留恢复事务"
    observation: "io_lqRecoverStall、io_lqRedirect_valid/flag/value、io_ldWbPtr_flag/value 与 io_lqDeq_valid/bits；核对 stall 窗口、恢复指针与取消数一致，老项继续释放"
    timing: "按合同 §4 表以 redirect 输入沿 N 定义多拍恢复；具体相位需与生成 RTL 对齐后确认"
    source: "VirtualLoadQueue/design__virtual-load-queue.md#4"
    basis: "inferred"
    next_action: "请 owner 确认恢复流水拍数、stall 窗口与相邻 redirect 的合法协议；运行前用波形对齐合同 §4 与 RTL"
  - id: VLQ-RACE
    statement: "完成、释放、取消与新分配重叠时不复活已取消项、不重复释放、不把新生命周期误判为已完成"
    precondition: "合法并发输入：同拍 WB 与 redirect、dispatch 与 redirect、释放与恢复、恢复后旧槽重用"
    observation: "逐拍核对 lqDeq、ldWbPtr、lqRedirect 与 lqRecoverStall 及独立账本守恒"
    timing: "各事件在各自采样沿生效，按两阶段释放与多拍恢复时序组合"
    source: "VirtualLoadQueue/design__virtual-load-queue.md#4"
    basis: "inferred"
    next_action: "请 owner 确认重叠事件的优先级与合法并发组合"
  - id: VLQ-IDLE
    statement: "无有效输入时所有权与指针稳定，仅未完成的流水阶段可继续推进；禁用端口毒化 payload 不生效"
    precondition: "所有 valid=0，无 reset；流水排空后观察"
    observation: "io_ldWbPtr_flag/value、io_lqDeq_valid/bits、io_lqRedirect_valid/bits、io_lqRecoverStall 在流水排空后保持稳定"
    timing: "输入撤销后的有限拍内完成已发起流水，之后不再变化"
    source: "VirtualLoadQueue/design__virtual-load-queue.md#5"
    basis: "inferred"
    next_action: "请 owner 确认空闲定义与流水排空窗口"
  - id: VLQ-CAPACITY
    statement: "在外部合法容量约束（活跃加预留不超过 120）内不丢流；恰满 120、余 1/2、多流跨尾仍可正确完成或恢复；本 top 不提供 full/canAccept 检查"
    precondition: "由独立 dispatch 账本保证容量合法；不注入超过 120 的输入；不虚构 canAccept/sqCanAccept/lqFull 端口"
    observation: "边界容量下的完成与释放结果、ldWbPtr/lqDeq 守恒及恢复指针"
    timing: "分配/释放/恢复按各自流水时序"
    source: "VirtualLoadQueue/design__virtual-load-queue.md#2"
    basis: "inferred"
    next_action: "请 owner 确认容量准入协议与满池合法输入域，并确认 canAccept/lqFull 裁剪由父级验证承接"
behavior_groups:
- id: G-IFACE
  behavior: 顶层端口方向、位宽与 valid-only 语义；clock 上升沿采样、reset 高有效；valid=0 时 payload 为 don't-care；未导出接口不计为已测
  source: VirtualLoadQueue/design__virtual-load-queue.md#1; VirtualLoadQueue/VirtualLoadQueue.sv#L46-L130
  responsibility: 本层 top 接口与观察边界；未导出 canAccept/sqCanAccept/needAlloc/resp/lqFull/ldin.ready 由父级/上游承接，不作为本层已验证项
  requirements:
  - VLQ-IFACE
- id: G-RESET
  behavior: 复位恢复空池与 0 号生命周期；旧 allocated、完成状态、准备释放批次与恢复事务不泄漏
  source: VirtualLoadQueue/design__virtual-load-queue.md#2; VirtualLoadQueue/design__virtual-load-queue.md#5
  responsibility: 本层 VirtualLoadQueue 的复位响应；复位生效沿、保持拍数与无复位流水清空规则待 owner 确认（inferred）
  requirements:
  - VLQ-RESET
- id: G-ALLOC
  behavior: 每个有效 dispatch 按 numLsElem 分配连续流区间；8 路有效 lane 按顺序紧凑相接、稀疏 lane 不留洞、0 流为空区间
  source: VirtualLoadQueue/design__virtual-load-queue.md#2; VirtualLoadQueue/design__virtual-load-queue.md#5
  responsibility: 本层区间分配；容量准入与 canAccept/sqCanAccept/needAlloc/resp/lqFull 未导出，由父级/上游承接
  requirements:
  - VLQ-INTERVAL
- id: G-COMPLETE
  behavior: 仅 ldin valid && !need_rep && updateAddrValid 的写回标记条目完成；need_rep=1 或 updateAddrValid=0 可重复报告但不完成
  source: VirtualLoadQueue/design__virtual-load-queue.md#3; VirtualLoadQueue/design__virtual-load-queue.md#5
  responsibility: 本层完成状态判定；WB 的 ROB/LQ-flag 身份与异常/地址字段已从 top 删除，不要求拒绝 stale/wrong-epoch WB，由父级/上游承接
  requirements:
  - VLQ-COMPLETE
- id: G-RELEASE
  behavior: 只释放队头起连续已完成前缀，每拍最多 8 项，排除本拍 redirect 取消项，年轻项完成不能越过未完成老项
  source: VirtualLoadQueue/design__virtual-load-queue.md#3; VirtualLoadQueue/design__virtual-load-queue.md#5
  responsibility: 本层连续前缀选择与 lqDeq/ldWbPtr 报告；释放结果通过已导出的 lqDeq 与 ldWbPtr 核对
  requirements:
  - VLQ-ORDER
- id: G-TIMING
  behavior: 释放采用两阶段流水：N 拍选批并清 allocated，N+1 拍前移 ldWbPtr 并报告 lqDeq；同拍 WB 不零延迟释放，不重复扫描
  source: VirtualLoadQueue/design__virtual-load-queue.md#3; VirtualLoadQueue/design__virtual-load-queue.md#5
  responsibility: 本层释放流水时序；具体拍数需与生成 RTL 波形对齐后确认（inferred）
  requirements:
  - VLQ-TIMING
- id: G-EMPTY
  behavior: 合同定义 lqEmpty 为上一拍指针距离为空，但实际 top 未导出 io_lqEmpty，本层不可观察
  source: VirtualLoadQueue/design__virtual-load-queue.md#1; VirtualLoadQueue/design__virtual-load-queue.md#3
  responsibility: 本层无合法观察路径；需设计 owner/用户确认合同过期或导出裁剪，关闭前保持 open/未证明
  requirements:
  - VLQ-EMPTY
- id: G-WRAP
  behavior: 120 项非 2 幂指针按 flag+value 模 120 回绕，跨 119→0、两种 flag、多圈与旧槽重分配后不继承完成状态
  source: VirtualLoadQueue/design__virtual-load-queue.md#2; VirtualLoadQueue/design__virtual-load-queue.md#5
  responsibility: 本层指针回绕与槽位生命周期；需用独立绝对序号账本核对，不以二进制截断模拟回绕
  requirements:
  - VLQ-REUSE
- id: G-REDIRECT
  behavior: redirect level=0 取消所有更年轻 ROB slot，level=1 连同同 slot 取消；isFormer=true 早于同 entry latter；同 flag/value 不同 isFormer
    不是同一 slot；被取消项不成为可释放项
  source: VirtualLoadQueue/design__virtual-load-queue.md#4; VirtualLoadQueue/design__virtual-load-queue.md#5
  responsibility: 本层取消判定与恢复指针；ROB 年龄合法域由激励侧独立账本保证（inferred）
  requirements:
  - VLQ-REDIRECT
- id: G-RECOVER
  behavior: redirect 后多拍恢复：捕获取消数、lqRecoverStall 阻止新 dispatch、回退分配尾部但不退到新释放头之前、lqRedirect.valid 给出同一实际恢复指针
  source: VirtualLoadQueue/design__virtual-load-queue.md#4; VirtualLoadQueue/design__virtual-load-queue.md#5
  responsibility: 本层恢复流水与 stall/redirect 对齐；恢复拍数需与生成 RTL 波形对齐后确认（inferred）
  requirements:
  - VLQ-RECOVER
- id: G-RACE
  behavior: 完成、释放、取消与新分配重叠时不复活已取消项、不重复释放、不把新生命周期误判为已完成
  source: VirtualLoadQueue/design__virtual-load-queue.md#2; VirtualLoadQueue/design__virtual-load-queue.md#4; VirtualLoadQueue/design__virtual-load-queue.md#5
  responsibility: 本层重叠事件优先级与守恒；具体优先级与合法并发组合待 owner 确认（inferred）
  requirements:
  - VLQ-RACE
- id: G-IDLE
  behavior: 无有效输入时所有权与指针稳定，仅未完成流水可推进；禁用口毒化 payload 不生效
  source: VirtualLoadQueue/design__virtual-load-queue.md#4; VirtualLoadQueue/design__virtual-load-queue.md#5
  responsibility: 本层空闲稳定性；流水排空窗口待 owner 确认（inferred）
  requirements:
  - VLQ-IDLE
- id: G-CAPACITY
  behavior: 在外部合法容量约束（活跃加预留不超过 120）内不丢流；恰满 120、余 1/2、多流跨尾仍可正确完成或恢复
  source: VirtualLoadQueue/design__virtual-load-queue.md#2; VirtualLoadQueue/design__virtual-load-queue.md#5
  responsibility: 本层在合法容量域内行为；容量准入协议与 canAccept/sqCanAccept/needAlloc/resp/lqFull 未导出，由父级/上游承接，不作为本层已验证项
  requirements:
  - VLQ-CAPACITY
checkpoints:
- id: C-IFACE
  requirement: VLQ-IFACE
  stimulus: 按导出端口合法驱动输入，复位期间输入 idle；对 valid=0 的输入口注入非零毒化 payload；不驱动输出或未导出接口
  observation: 采样沿为 clock 上升沿；核对 top 端口方向/位宽/极性；记录每个沿的输出 valid，valid=1 时记录 payload，valid=0 时仅记录 valid 不比较 payload
  comparison: 对照实际 top 端口表(VirtualLoadQueue.sv#L46-L130)核对位宽与 valid-only 语义；有效拍输出与独立输入历史一致；valid=0 时只检查 valid，不比较 don't-care
    payload；未导出 canAccept/sqCanAccept/needAlloc/resp/lqFull/ldin.ready 不计作本层检查
  oracle: 实际生成 top 端口表与合同 §1；输入合法性由独立激励账本保证
  completion: 端口绑定与位宽核对完成；覆盖有效与无效输出拍各至少一次且不访问未导出接口；无效拍不产生虚假比较
- id: C-RESET
  requirement: VLQ-RESET
  stimulus: 在空池、非空占用、有完成项、准备释放批次与恢复进行中分别施加 reset，保持≥6拍并留空拍；复位释放后重新 dispatch 合法事务并完成/释放
  observation: 采样沿为 clock 上升沿；在 reset 生效沿前后与复位后空闲拍观察 io_ldWbPtr_flag/value、io_lqDeq_valid/bits、io_lqRedirect_valid/bits、io_lqRecoverStall，仅在有效拍比较
    payload
  comparison: 对照独立复位后空池预期：ldWbPtr_flag/value=0、lqDeq_valid=0、lqRedirect_valid=0、lqRecoverStall=0；重新 dispatch 从 0 号槽开始并完成/释放，旧完成/准备释放/恢复事务不泄漏
  oracle: 合同 §2/§5 与独立空池账本(复位终止旧生命周期)
  completion: 复位前在途事务全部标记作废；复位后至少完成一次分配→完成→释放闭环且从 0 号生命周期开始；无旧事务泄漏；复位生效沿与无复位流水清空规则保持 inferred 待 owner 确认
- id: C-ALLOC
  requirement: VLQ-INTERVAL
  stimulus: 在外部合法容量内发送单流、多流、0 流空区间、8 路全有效与稀疏 lane 的 dispatch（单请求流数≤16，不按 5 位宽度假定 31 合法），随后用合法 WB 完成并观察释放或恢复
  observation: 采样沿为 clock 上升沿；通过后续 lqDeq_valid/bits、io_ldWbPtr_flag/value 前移、io_lqRedirect_flag/value 恢复指针与 io_lqRecoverStall
    间接观察区间覆盖与长度；valid=0 时 payload 不比较
  comparison: 独立绝对序号账本按 numLsElem 和 lane 顺序计算紧凑连续区间；0 流不占槽、稀疏 lane 不留洞；释放计数/指针与恢复尾部逐项对账
  oracle: 合同 §2 与独立 dispatch 绝对序号账本(不读取 DUT 内部)
  completion: 所有已分配区间要么经合法 WB 后实际释放、要么在 redirect 后经恢复指针核对；0 流与稀疏 lane 均至少一个样本；无未结清条目
- id: C-COMPLETE
  requirement: VLQ-COMPLETE
  stimulus: 对占用且未完成的槽位发送合法 WB，覆盖 valid&&!need_rep&&updateAddrValid、need_rep=1、updateAddrValid=0、两者共同抑制；随后发送合法完成 WB
  observation: 采样沿为 clock 上升沿；队头阻塞期间至少 3 个观察边沿的 io_ldWbPtr_flag/value 与 io_lqDeq_valid/bits 不推进；合法完成 WB 后对应条目可被释放
  comparison: 独立模型仅在 valid&&!need_rep&&updateAddrValid 时置完成；抑制写回可重复报告但不使头前移；合法完成后释放计数/指针与账本一致
  oracle: 合同 §3 与独立完成状态模型(输入历史驱动，不读 DUT 内部)
  completion: 三种抑制条件均实际观察至少 3 边沿头不前移；后续合法 WB 后条目实际释放且同一生命周期最终合法完成只发生一次；同拍 3 路 WB 地址不同的合法域得到约束
- id: C-ORDER
  requirement: VLQ-ORDER
  stimulus: 制造乱序 WB、未完成队头、部分完成前缀与满 8 项连续已完成前缀，跨多个释放批次，并包含同拍 redirect 取消项
  observation: 每个 clock 上升沿采样 io_lqDeq_valid/io_lqDeq_bits 与 io_ldWbPtr_flag/value 推进；valid=0 时 payload 不比较
  comparison: 独立账本从队头起计算连续已完成前缀(上限 8 项并排除本拍 redirect 取消项)，逐拍比较释放计数与指针前移；年轻项不得越过未完成老项
  oracle: 合同 §3 与独立绝对序号账本
  completion: 已报告释放计数与 ldWbPtr 累计前移等于账本连续前缀总和；无重复或丢失；所有在途条目结清或显式保留
- id: C-TIMING
  requirement: VLQ-TIMING
  stimulus: 构造单批释放、连续批释放以及同拍 WB 完成；释放准备后保持输入 idle 观察旧头是否重复扫描
  observation: 以输入/决策上升沿为 N，逐拍采样 io_ldWbPtr_flag/value 与 io_lqDeq_valid/bits；有效拍比较 payload
  comparison: 对照两阶段预期：N 拍选连续释放批次并清 allocated，N+1 拍前移 ldWbPtr 并报告同一批次；同拍 WB 不零延迟释放；已准备批次不重复报告；lqEmpty 延迟不在本检查点比较（归入 C-EMPTY open）
  oracle: 合同 §3 两阶段释放表与独立准备批次账本
  completion: 至少一个单批与一个连续批观察完整 N/N+1 相位；同拍 WB 不提前释放；空闲后不再重复报告；实际拍数需与 RTL 波形对齐(inferred，未对齐前保留未决)
- id: C-EMPTY
  requirement: VLQ-EMPTY
  stimulus: 当前 top 无 io_lqEmpty 端口，无合法激励可直接观察 empty 时序
  observation: 检查实际 top 端口表(VirtualLoadQueue.sv#L46-L130)，确认无 io_lqEmpty 导出路径；不能用 active 条目数或内部信号替代
  comparison: 当前无可比较的公开输出，保持 open/未证明；需设计 owner/用户确认合同过期或导出裁剪
  oracle: 合同 §1/§3 的 lqEmpty 定义；独立依据缺失
  completion: 无法在本 top 完成；关闭条件为 owner 确认合同过期(移出范围)或提供含 io_lqEmpty 的 top；当前不计 PASS
- id: C-REUSE
  requirement: VLQ-REUSE
  stimulus: 使用独立绝对序号账本跨 119→0 边界、两种 flag、多圈运行，并重分配已释放的旧槽位后重新完成
  observation: 采样沿为 clock 上升沿；跨回绕边界的 io_ldWbPtr_flag/value 与 lqDeq 计数；旧槽重用后在收到新合法 WB 前的释放行为
  comparison: 按模 120 与 flag 语义对照独立绝对序号账本，不按二进制截断；旧槽重用后未重新完成前不得被释放，重新合法完成后释放与账本一致
  oracle: 合同 §2 与独立绝对序号账本
  completion: 至少覆盖 119→0 双向回绕与两种 flag；旧槽重分配后先验证不释放、再验证重新完成释放；多圈累计守恒
- id: C-REDIRECT
  requirement: VLQ-REDIRECT
  stimulus: 分别施加 flushAfter(level=0) 与 flushItself(level=1)，覆盖同 entry former/latter、ROB 环绕、取消部分/全部/零项以及 redirect 同拍 dispatch
  observation: 采样沿为 clock 上升沿；观察后续 io_lqDeq_valid/bits、io_ldWbPtr_flag/value、io_lqRedirect_valid/flag/value 与 io_lqRecoverStall；有效拍比较
    payload
  comparison: 独立模型按解环 ROB 年龄与 isFormer 计算被取消集合；取消项不成为可释放项，应存活老项仍可完成释放，恢复尾部与取消数一致；同 flag/value 不同 isFormer 不视为同一 slot
  oracle: 合同 §4 与独立 ROB 年龄/取消账本
  completion: 覆盖 level=0/1、former/latter、部分/全部/零取消及同拍 dispatch；每个取消场景等待后续释放/恢复核对；存活项实际释放；取消项永不释放
- id: C-RECOVER
  requirement: VLQ-RECOVER
  stimulus: 施加单次、相邻与连续 redirect，包含同拍 dispatch 取消以及恢复期间老项完成/释放
  observation: 采样沿为 clock 上升沿；以 redirect 输入沿为 N 逐拍观察：N 取消并拉高 stall、N+1 捕获取消数且 dispatch 停止、N+2 回退分配尾部并给出 lqRedirect.valid/flag/value、N+3 无新 redirect 时 stall 解除；同时采样 io_ldWbPtr_flag/value 与 io_lqDeq_valid/bits
  comparison: 对照独立账本与合同 §4 表逐相核对 N..N+3：取消数与同拍 dispatch 流数、分配尾部回退(不落后于新释放头)、lqRecoverStall 阻止新 dispatch、lqRedirect 给出同一实际恢复指针、无新 redirect 时 stall 解除；相邻/连续恢复事务分别保留，不被最后一次覆盖
  oracle: 合同 §4 恢复表与独立恢复事务队列
  completion: 每个恢复事务等待 stall 解除、实际恢复指针响应及幸存项释放；相邻/连续 redirect 各自保留证据；实际拍数需与 RTL 波形对齐(inferred)
- id: C-RACE
  requirement: VLQ-RACE
  stimulus: 构造同拍 WB 与 redirect、dispatch 与 redirect、释放与恢复重叠，以及恢复后旧槽重用
  observation: 逐拍采样 io_lqDeq_valid/bits、io_ldWbPtr_flag/value、io_lqRedirect_valid/flag/value 与 io_lqRecoverStall；有效拍比较 payload
  comparison: 独立账本守恒核对：不复活已取消项、不重复释放、不把新生命周期误判为已完成；重叠事件按各自采样沿与既定优先级生效
  oracle: 合同 §2/§4 与独立并发账本
  completion: 每种重叠组合至少一个样本，等待后续释放/恢复闭环；累计分配=释放+取消+在途，无重复释放；优先级仍 inferred 待 owner 确认
- id: C-IDLE
  requirement: VLQ-IDLE
  stimulus: 所有 valid=0 且无 reset，在空池、占用池、准备释放/恢复中的空拍保持 idle，并在禁用端口注入毒化 payload
  observation: 采样沿为 clock 上升沿；流水排空后观察 io_ldWbPtr_flag/value、io_lqDeq_valid/bits、io_lqRedirect_valid/bits、io_lqRecoverStall
  comparison: 流水排空后所有权与指针保持稳定，仅未完成流水可推进；禁用口毒化 payload 不生效，无效输出 payload 不参与比较
  oracle: 合同 §4/§5 与独立账本
  completion: 空池、占用池、准备释放/恢复中各至少一个 idle 窗口；流水排空后连续观察窗口内输出不变；毒化 payload 不产生额外输出；排空窗口定义待 owner 确认(inferred)
- id: C-CAPACITY
  requirement: VLQ-CAPACITY
  stimulus: 在独立 dispatch 账本保证的合法容量域内构造恰满 120、仅余 1/2、多流跨尾分配，并完成/释放或恢复
  observation: 采样沿为 clock 上升沿；观察边界容量下的完成与释放结果、io_ldWbPtr_flag/value、io_lqDeq_valid/bits 及 io_lqRedirect_flag/value 恢复指针
  comparison: 独立账本核对活跃加预留不超过 120 时无丢流且完成/恢复守恒；不虚构未导出的 full/canAccept/sqCanAccept/needAlloc/resp 输出检查
  oracle: 合同 §1/§2 与独立 dispatch 容量账本
  completion: 恰满 120 与余 1/2、跨尾样本均实际完成/释放或恢复；账本结清无溢出/丢流；容量准入协议保持 inferred 待 owner 确认
```
