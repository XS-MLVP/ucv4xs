
# UncacheEntry_1 验证规格

## 1. 范围、依据与继承状态

本验证规格依据 `ut_project/docs/spec/design/UncacheEntry_1.md`（§8.1～§8.3 的 9 个 FG、16 条 FC、24 个 CK）制定，面向 `UncacheEntry_1` 单个 entry 的公开接口验证。资料模式为 `derive`，任务启动时 `UTProject(action="inspect")` 返回 `documents={}`、`document_paths=null`、`rtl_paths=null`，没有登记的独立规格资料；因此设计合同全部 16 条 FC 均为 `inferred`（仅 `FC-RESET-EXC` 为 `open`），本规格沿用该标注，不把 RTL、验证侧整理文档或本页正文提升为 `confirmed`。设计规格 §3.2 责任边界、§3.5 三向核对、§8.3 观察精度与范围说明、§8.4 来源复核及未确认项继续有效；既有 verification 文档只有空骨架，本次补齐 `scenarios` 与 `behavior_matrix`，未改写任何已验收结论。

验证目标：把每条 FC 的每个 CK 展开成可执行的硬件事务场景，写清合法前提与前态、激励端口与条件、响应结果域、观察对象与采样沿、独立 expected 来源、completed 义务及禁止副作用。本阶段只做规划，不填写尚未执行的 PASS/FAIL；实际结果由后续同轮运行和报告绑定真实 `run`/`nodeid` 给出。本页修改属于测试输入，后续运行发生后如再改动需按变更影响复核。

## 2. 来源到 DUT 行为族映射

下表按“输入事务/行为族 → 本层字段、编码与历史 → 本层/出域/未证明”列出映射；从 RTL 与验证侧文档推导，全部为候选（除 FC 标注外无 `confirmed` 独立合同）。

| 行为族/来源 | 本层负责的端口与行为 | 出域与上层承接 | 未证明/缺口 | 关联 FC |
|---|---|---|---|---|
| `UncacheEntry_1.sv:46-144,240-356` 请求保存与类型锁存 | `io_req_valid`/`io_req_bits_*`（Valid-only）在时钟上升沿锁存 robIdx/lqIdx/vaddr/fullva/paddr/gpaddr/mask/nc/mmio/memBackTypeMM/isHyper/isForVSnonLeafPTE/8 个保留异常位，边沿后 `io_allocated=1` | LoadQueueUncache FreeList 的入口选择、活动 owner 过滤与容量回滚；同拍内部 flush 与活动 owner 新 req 属上层合法域外 | 无独立分配合同；字段透传仅由端口与输入记录推导 | FC-ALLOC、FC-ISSUE、FC-MMIOSEL |
| `LoadQueueUncache.scala:125-129` 与 `UncacheEntry_1.sv:199-201,238-264` ROB 年龄与发起等待 | 寄存后的 `pendingPtr_next_r` 与锁存 `req.robIdx` 按全 `flag/value/isFormer` 年龄关系决定 MMIO 是否进入 s_req；NC 不等待；`io_mmioSelect` 指示 MMIO 非空闲阶段 | 真实 ROB 提交/退休与 ROB pointer 生产由上层提供；`isNotAfterSlot` 编码方向需独立合同 | 160 项非 2 幂环、former/latter、159→160 回绕与寄存一级相位仅有 RTL/文档候选判据 | FC-ISSUE、FC-MMIOSEL、FC-AGE |
| `UncacheEntry_1.sv:213,443-475` 总线请求与字节 mask | s_req 且无 needFlush 时 `io_uncache_req_valid=1`，输出 robIdx/addr=paddr/vaddr/8 位 mask/nc/memBackTypeMM；`io_uncache_req_ready` 背压保持；mask 按 `paddr[3]` 选输入 16 位 mask 的高/低 8 位；ready 握手一次进入 s_resp | `uncache.req.id/cmd/data` 已被上游裁剪，由 LoadQueueUncache/总线协议保证；真实总线内存语义与超时不在本层 | 总线请求协议与字节 mask 对齐语义无独立合同 | FC-REQ、FC-MASK |
| `UncacheEntry_1.sv:182-183,255,330-333,445-446` idResp 绑定与拒绝 | 仅 `req_valid=1 & io_uncache_idResp_valid=1 & 完整7位mid==7'h1` 在边沿锁存 `sid` 并置 slaveAccept；下一拍 `io_slaveId_valid=1` 输出 `io_slaveId_bits=sid`；其他 mid 或 req_valid=0 不改变状态；writeback/flush/新 req 清 slaveAccept | `mid`/`sid` 到 entry 的响应路由与广播范围由父级 LoadQueueUncache 承接；本 top 无 response sid 输入与路由 | idResp/mid/sid 路由合同缺失；本层仅验证自身完整 7 位比较与 sid 保持 | FC-ID |
| `UncacheEntry_1.sv:214-216,273-276,286-289,334-335` response 保存与取消挂起 | s_resp 收到合法 `io_uncache_resp_valid` 且 respAccept=0 时保存 64 位 data 与 nderr/error；若当前 needFlush 或寄存 needFlushReg 成立则同拍 flush 回 s_idle 不产生 wakeup/Out，否则进入 s_wakeup；每事务最多接受一次响应；取消挂起时释放 | response 的 sid 路由、`resp.ready`（本 top 吸收）与“握手后、等待期、最多一次”的协议保证由父级/总线承接；重复/提前响应属合法域外 | 响应协议唯一性与取消挂起回包处理无独立合同 | FC-RESP |
| `UncacheEntry_1.sv:217-219,277-283,447-465` wakeup 与 Out 通道 | s_wakeup 按锁存类型产生对应 wakeup valid（受 req_mmio/req_nc 与 ~needFlushReg 门控，不被当前 needFlush 直接屏蔽），bits 输出原 lqIdx；ready 背压保持；匹配 ready 握手一次进入 s_wait；s_wait 按类型输出对应 Out valid 及 data/paddr/lqIdx/例外位，匹配 valid&ready 消费一次并释放，触发下一拍 exception | LQ 收到 wakeup 后的 replay/bypass 与 LDU 消费后的架构提交由上层承接；mmioOut 更宽调试字段与 uop.pc 未导出且当前消费者不用 | 无独立 LDU/唤醒接口合同；当前/寄存取消相位与同拍消费保留仅由 RTL/文档候选 | FC-WAKE、FC-OUT |
| `UncacheEntry_1.sv:220-237,336-355,476-493` 消费后异常报告 | 每次 writeback 后恰好一拍 `io_exception_valid=1`（RegNext），下一拍无新消费回 0；payload 在写回沿寄存：8 个保留输入异常位原值透传、响应错误映射 exceptionVec_5=nderr/_19=derr、robIdx/fullva/gpaddr/isHyper/isForVSnonLeafPTE 保持原请求；无错误也报告 | 父级异常汇聚、ROB 提交/退休、8 个保留输入异常位的合法产生与普通分配过滤由上层承接；lqIdx/pc 不在本输出且父级此处不用 | 异常报告延迟、无错误报告与位域映射无独立合同；复位后异常输出为 open（FC-RESET-EXC） | FC-EXCEPTION、FC-RESET-EXC |
| `UncacheEntry_1.sv:184-213,267-290` redirect/flush 生命周期 | `needFlush`（req_valid & redirect_valid & 年龄判据）按阶段触发组合 flush：s_idle/wait ROB 与 s_req 立即取消（s_req 同拍压制 req_valid）；s_resp 只锁存粘滞 needFlushReg 至 response 同拍 flush；s_wakeup 按 needFlush/needFlushReg 转 idle；s_wait 按 needFlush 或 writeback 释放且同拍消费后果保留 | redirect 产生与父子事务匹配合法性由父级提供；`io.flush` 未导出（`LoadQueueUncache.scala` 未接 entries.io.flush），只能通过取消后果与重用观察 | 无独立 redirect/flush 生命周期合同；不能直接观察内部 flush 线，禁止伪造 flush 端口或直接断言 | FC-FLUSH、FC-AGE |
| `UncacheEntry_1.sv:240-301` reset | 异步高有效 reset 清零 req_valid/slaveAccept/uncacheState/nderr/derr/respAccept/needFlushReg/寄存 pendingPtr_next_r；撤除后可重新完成新事务 | 上层复位分发与外部复位合同不在本层 | 独立复位合同缺失；异常输出寄存器不在 reset 分支，复位后首拍异常负载为 open | FC-RESET、FC-RESET-EXC |
| `UncacheEntry_1.sv:254-355` 重用路径 | 正常消费或取消释放后同一 entry 接受新请求：新请求清 slaveAccept 与 nderr/derr，新响应覆盖 uncacheData，新绑定才更新 slaveId，旧异常不重复；各阶段按新类型/年龄条件执行 | FreeList 再次选择同一 entry 的分配合法性由上层负责 | 旧状态清零责任在 entry 还是上层无独立重用/释放合同 | FC-REUSE |
| `UncacheEntry_1.sv:197-219,443-493` 空闲与禁用输入 | 空闲/无效输入时所有事务 valid 保持 0（合法一拍 exception 除外），禁用 payload 翻转不改变状态或输出，非选择通道 ready 不触发前进/写回 | 外部禁用输入组合的合法产生由上层保证；非法输入压力不作为协议承诺 | 无独立空闲/背压接口合同；禁用 payload 属 don't-care 语义 | FC-IDLE |
| 家族与父块范围（出域） | 本 DUT 为 `entryIndex=1`（ID 匹配常量 7'h1，两个 wakeup ready 为真实背压输入） | ID0 常量 ready 及其他 15 个 ID 由各自独立 DUT 验证；LoadQueueUncache 的仲裁、流水、rollback、异常汇聚与总线请求组合由父块验证承接 | 不以本 DUT 结果推断其他 ID 或父块通过 | 范围说明（不新增 FC） |

## 3. 行为族 × 响应结果域矩阵

矩阵按事务结果域划分（干净完成/响应错误 01/10/11、背压与延迟、各阶段 redirect 取消、reset、重用、空闲），逐格给出计划场景或出域/缺口处置；具体结果分项与唯一 `behavior_matrix` id 见 §7 和 YAML。

| 行为族 × 结果域 | 干净完成/无错误 | 响应错误/替代结果 | 背压/延迟/保持 | 提前或粘滞取消 | 消费后取消/同拍边界 | reset | 重用/空闲 |
|---|---|---|---|---|---|---|---|
| 请求保存与发起（FC-ALLOC/ISSUE/MMIOSEL） | `planned`：S-ALLOC-REQ、S-ISSUE-NC/MMIO、S-MMIOSEL-LEVELS | —（请求阶段无响应错误域） | `planned`：S-ISSUE-MMIO 寄存相位、S-MMIOSEL-LEVELS 各阶段停留 | `planned`：S-FLUSH-EARLY（覆盖在 s_idle/s_req） | — | `planned`：S-RESET-STAGES | `planned`：S-REUSE-CYCLE；同拍 flush/活动 owner 覆盖 `out-of-domain`：S-ALLOC-OOD |
| 总线请求与 mask（FC-REQ/MASK） | `planned`：S-REQ-HOLD、S-MASK-HALF | — | `planned`：S-REQ-HOLD 0/短/长背压、S-MASK-HALF 背压保持 | `planned`：S-REQ-CANCEL（ready=0/1） | — | `planned`：S-RESET-STAGES | 请求 id/cmd/data `out-of-domain`：S-REQ-ID-OOD |
| ID 绑定与拒绝（FC-ID） | `planned`：S-ID-BIND（sid 0~15 全值）、S-ID-REJECT（127 个其他 mid 与别名） | 错误 mid/空闲 idResp 拒绝 `planned`：S-ID-REJECT；高位别名覆盖 | Valid-only 无背压；同拍/延后绑定相位 `planned`：S-ID-BIND | `planned`：S-FLUSH-*（绑定后取消清 slaveId_valid）；提前未绑定取消 | `planned`：S-OUT-*（消费释放清 slaveId_valid） | `planned`：S-RESET-STAGES（slaveId_valid 清零） | `planned`：S-REUSE-CYCLE（sid_valid 从 0 重来） |
| 响应保存与取消挂起（FC-RESP） | `planned`：S-RESP-SAVE（MMIO/NC、data 模式、延迟） | error/nderr=01/10/11 `planned`：S-RESP-SAVE 四组合 | 延迟多周期响应 `planned`：S-RESP-SAVE-DELAY | `planned`：S-RESP-CANCEL（当前 needFlush/寄存 needFlushReg 粘滞）、S-FLUSH-RESP-STICKY | — | `planned`：S-RESET-STAGES | 重复/提前/无 sid 响应 `out-of-domain`：S-RESP-OOD |
| wakeup 类型通道（FC-WAKE） | `planned`：S-WAKE-SELECT（MMIO/NC） | 类型错误通道恒 0 `planned`：S-WAKE-SELECT | 两类型 ready 独立背压 `planned`：S-WAKE-SELECT | `planned`：S-WAKE-CANCEL（当前/粘滞、撤回） | 经 wakeup 后 Out 边界 `planned`：S-FLUSH-WAKE-OUT | `planned`：S-RESET-STAGES | 上游 LQ replay/bypass 消费 `out-of-domain`（§8） |
| Out 数据/身份与消费（FC-OUT） | `planned`：S-OUT-DATA（MMIO/NC） | error/nderr 四组合在 Out 的 `exceptionVec_5/19` `planned`：S-OUT-DATA | 对应 ready 短/长背压、非对应 ready 翻转 `planned`：S-OUT-DATA | `planned`：S-OUT-CANCEL（redirect+ready=0） | `planned`：S-OUT-CANCEL（redirect+ready=1 同拍消费）、S-FLUSH-WAKE-OUT | `planned`：S-RESET-STAGES | `planned`：S-REUSE-CYCLE（释放后无旧 Out） |
| 消费后异常报告（FC-EXCEPTION） | 无错误 00 也报告 `planned`：S-EXCEPTION-PAYLOAD | 01/10/11 与 8 个保留位逐位 `planned`：S-EXCEPTION-PAYLOAD | 写回后一拍 valid 单周期、连续消费 `planned`：S-EXCEPTION-PAYLOAD | 消费同拍 redirect 仍报告 `planned`：S-OUT-CANCEL-CONSUME | 消费前取消无旧异常 `planned`：S-OUT-CANCEL-NOEXC、S-WAKE-CANCEL | 复位首拍异常输出 `gap`：M-RESET-EXC-PENDING（S-RESET-EXC） | 旧异常不重复 `planned`：S-REUSE-CYCLE |
| redirect 阶段与 ROB 年龄（FC-FLUSH/AGE） | 较老/不匹配 redirect 幸存 `planned`：S-AGE-CANCEL-OLDER | 匹配年龄取消/幸存对照 `planned`：S-AGE-CANCEL | `planned`：S-REQ-CANCEL、S-WAKE-CANCEL、S-OUT-CANCEL | 早/粘滞/晚阶段 `planned`：S-FLUSH-EARLY/RESP/WAKEOUT、S-AGE-CANCEL | 消费同拍后果 `planned`：S-OUT-CANCEL-CONSUME | `planned`：S-RESET-STAGES | 取消释放后可重用 `planned`：S-FLUSH-*-REUSE、S-REUSE-CANCEL |
| 重用与空闲（FC-REUSE/IDLE） | 正常/取消/类型交替/多轮 `planned`：S-REUSE-CYCLE | 旧 error/data 不泄漏 `planned`：S-REUSE-CYCLE | 背压保持阶段禁用输入 `planned`：S-IDLE-STABLE | 取消释放后可重用 `planned`：S-REUSE-CANCEL | — | 复位后新事务 `planned`：S-RESET-STAGES | 空闲/禁用 payload/非选择 ready `planned`：S-IDLE-STABLE |
| 出域/父级（不新增 FC） | 父级 LoadQueueUncache 分配/仲裁/sid 路由/异常汇聚/真实总线 `out-of-domain`（§8） | 重复响应、无 sid 路由、需上层过滤输入 `out-of-domain`（S-RESP-OOD、S-ALLOC-OOD） | 上层缓冲与背压保证 `out-of-domain` | 上层 redirect 产生与过滤 `out-of-domain` | — | 外部复位分发 `out-of-domain` | 上层 FreeList 重用选择 `out-of-domain` |

## 4. 大空间抽样与区分性理由

- **sid 与 mid（小空间定向穷举）**：sid 4 位共 16 值，逐值绑定检查；非 7'h1 的 mid 共 127 值（含仅低位相同的 7'h11/7'h21/7'h41/7'h81 与全 0/全 1），在 req_valid=1 与 0 下穷举拒绝，成本低且能直接区分低位别名与 req_valid 门控错误。
- **响应错误与类型（完全覆盖）**：2 位错误组合 00/01/10/11 与 MMIO/NC 两类型全组合定向覆盖；延迟响应覆盖 0～多拍等待，不把某固定延迟当放宽上界。
- **mask（half 选择与位级敏感）**：不取 16 位 mask 与所有地址的全笛卡尔积。固定覆盖 `paddr[3]=0/1` × 单 bit（选半区 8 个 bit 各一）、多 bit、互补值、高低半区不同值（0x00FF/0xFF00/0x0F0F/0xF0F0 等），以高低半区不同值区分错选 half/位序反接，以背压拍确认保持；未选的其余地址位在独立请求记录中取可区分值即可。
- **64 位 data/fullva/gpaddr（walking 1 + 结构化模式）**：不枚举 2^64；使用全 0、全 1、0xAAAA…/0x5555…、高/低 32 位不同、以及逐 bit 走 1（64 个位置）覆盖每一位接线与拼接，避免只测全 0/全 1 漏掉单 bit 交换或截断。fullva/gpaddr 使用不同高低半区模式验证各自字段不串接。
- **8 个保留异常位（位级定向）**：全 0、全 1、逐 bit 单翻转（8 位）及成对模式；8 位共 256 值可在不昂贵时进一步穷举，但不由全笛卡尔积替代其他字段场景。响应错误位 5/19 与输入保留位分别观察，能定位错接/覆盖。
- **ROB 年龄与指针（等价类 + 边界对）**：不遍历全部 2^8 value × flag × isFormer × level 组合，而按年龄关系类（older/equal/later、flag 翻转、former/latter、value 相等时 level=0/1）及 160 项非 2 幂回绕边界（含 0/1/158/159→160 附近）成对构造匹配与不匹配/较老对照；pendingPtr 寄存相位单独覆盖“输入改变下一拍生效”和复位后首沿使用 0 的边界。若实现随机，须在层内按种子抽样并核对实际到达的输入类，不以随机代替定向边界。
- **lqIdx 与指针字段（边界值抽样）**：lqIdx value 合法 0～119，定向取 0、1、118、119 及 flag=0/1 区分位宽与边界，不与其他字段做全笛卡尔积；robIdx 的 flag/value/isFormer 与 paddr/vaddr 在请求/输出阶段取可区分模式。
- **时序与历史组合（定向交叉）**：高风险交叉显式配对：背压 × 取消（s_req ready=0/1、s_wait ready=0/1 × redirect）、类型 × 响应域（MMIO/NC × 4 错误）、取消相位（当前 needFlush vs 粘滞 needFlushReg × ready × redirect 撤回）、释放方式 × 重用（正常/取消 × MMIO↔NC × 多轮）。未覆盖的整机并发/真实总线时序属上层范围，不在此宣称穷举。



## 5. 独立 oracle、来源与成对控制

所有 expected 均来自独立记录/模型与设计规格候选（未登记独立合同，均为 `inferred`；`FC-RESET-EXC` 为 `open`）。不得读取 DUT 内部寄存器或照抄 RTL 边界表达式作为正确答案；比较器注错/错误模型自检属于 `selftest`，不列为 DUT 结果。

| FC / CK | Oracle 来源与适用范围 | 独立记录/计算方法 | 代表性错误算法（应被区分） | 成对控制 |
|---|---|---|---|---|
| FC-RESET / CK-RESET-STAGES | 设计规格 FC-RESET/§3.5（inferred）；端口有效输出和独立生命周期记录 | 按前态记录活动事务与释放/可见性义务；reset 后端口有效输出全 0、旧完成不出现、新事务独立记录 | reset 保留旧状态或继续旧事务 | 同前态无 reset 对照；复位后新事务对照 |
| FC-RESET-EXC / CK-RESET-EXC-PENDING | 无独立复位合同（open）；仅记录实测 | 不改期望，记录断言/保持/释放首拍观察 | 把旧负载或任选值当期望 | 待合同补齐后与 FC-EXCEPTION 正常消费对照 |
| FC-ALLOC / CK-ALLOC-REQ | 设计规格 FC-ALLOC（inferred）；输入请求记录 | 记录每个请求字段与类型；在真实有效输出阶段按字段身份逐项比较；无效 payload 不比较 | 字段漏存/交换、同拍直接发起、nc/mmio 混淆 | MMIO 与 NC 成对；旧记录不被禁用 payload 覆盖的负向对照 |
| FC-ISSUE / CK-ISSUE-NC | 设计规格 FC-ISSUE（inferred）；独立阶段记录 | NC 保存后下一拍必发起，不受 pendingPtr 影响 | 对 NC 套用 pendingPtr 门控 | 同一不许可 pendingPtr 下 MMIO 对照（应等待） |
| FC-ISSUE / CK-ISSUE-MMIO | 独立 160 项 ROB 环形年龄模型 + 一级寄存模型（inferred） | 由输入 robIdx/pendingPtr 与相位计算许可拍，不读取内部状态 | 只用 value 相等、用未寄存当前值、忽略 flag/former | 许可/不许可年龄成对；pendingPtr 变化前后拍对照 |
| FC-MMIOSEL / CK-MMIOSEL-LEVELS | 独立阶段记录（inferred） | 按公开事务阶段预测 mmioSelect；在 s_req/s_resp/wakeup/s_wait 与空闲逐拍比较 | 等价于 req_valid、忽略 s_resp/wakeup/s_wait 或 NC 误置 1 | MMIO 与 NC 成对；同阶段 req_valid 0/1 对照 |
| FC-REQ / CK-REQ-HOLD | 独立合法总线模型 + 请求记录（inferred） | 记录锁存请求；背压各拍比 valid/payload，握手沿比字段并计请求次数=1 | 背压撤销/改写、ready=0 当握手、握手后重发 | ready 恒 1 与延迟 ready 成对；取消/不取消对照 |
| FC-REQ / CK-REQ-CANCEL | 独立阶段/年龄模型 + 请求记录（inferred） | 匹配 needFlush 时预测同拍 req_valid=0、allocated=0、无握手与后续旧完成 | 同拍仍发起、取消后继续等回包 | s_req 匹配与不匹配 redirect 成对；ready=0/1 两侧 |
| FC-MASK / CK-MASK-HALF | 独立字节半区选择模型（inferred） | 按 paddr[3] 从 16 位输入 mask 选低/高 8 位逐位与握手沿比较 | 固定半区、用错 paddr 位、位序反接或扩宽 | paddr[3]=0/1 与高低半区不同 mask 成对；背压前后保持 |
| FC-ID / CK-ID-BIND | 独立 sid 身份记录与完整 mid 比较（inferred） | sid 来自输入；预测命中次拍 valid/bits、保持至释放并清零 | 只比较低位、同拍提前 valid、释放后保持 valid | 不发送 idResp 与合法 mid 对照；hit 同拍/后拍及释放点成对 |
| FC-ID / CK-ID-REJECT | 独立完整 7 位 mid 比较 + req_valid 门控模型（inferred） | 所有非 1 mid 与 req_valid=0 预测不改变 slaveAccept/slaveId | 只比低 4 位、缺 req_valid 门控 | 7'h11/7'h21 等 vs 7'h1 成对；先拒绝后合法绑定对照 |
| FC-RESP / CK-RESP-SAVE | 独立响应记录 + 阶段/取消模型（inferred） | 按输入 data/error/nderr 与接受边沿记录；后续有效输出逐字段比较；取消挂起预测不进入 wakeup/Out | 错误位漏存/交换、data 截断、取消时误入 wakeup | 四错误组合、MMIO/NC、延迟/即时、取消/无取消成对 |
| FC-WAKE / CK-WAKE-SELECT | 独立类型模型 + 请求 lqIdx 记录（inferred） | 预测仅匹配类型通道 valid 与原 lqIdx、ready 保持、握手后 Out 相位 | 错类型门控、双通道、错 lqIdx、非匹配 ready 推进 | MMIO/NC 与对应/非对应 ready 成对；背压/释放对照 |
| FC-WAKE / CK-WAKE-CANCEL | 独立当前/粘滞取消相位模型（inferred） | 预测 needFlushReg 屏蔽 valid、仅当前 needFlush 同拍可见但边沿 flush、无后续 Out | 当前 needFlush 直接屏蔽、粘滞取消被撤回清除 | 当前 needFlush / 粘滞 needFlushReg / 无取消三方成对 |
| FC-OUT / CK-OUT-DATA | 独立消费模型 + 请求/响应记录（inferred） | 预测对应通道 valid 与 payload 逐字段、ready 保持、仅匹配握手写回一次并释放 | MMIO/NC 字段错接、error 映射交换、非匹配 ready 消费、重复 Out | MMIO/NC、对应/非对应 ready、短/长背压成对 |
| FC-OUT / CK-OUT-CANCEL | 独立取消/消费记录（inferred） | 预测当前 needFlush 不屏蔽 Out.valid；ready=0 flush 不消费、ready=1 同拍消费并产生下一拍 exception | 当前 needFlush 屏蔽 valid、同拍消费丢 exception、ready=0 误报异常 | redirect/no-redirect × ready=0/1 成对 |
| FC-EXCEPTION / CK-EXCEPTION-PAYLOAD | 独立异常记录（请求元信息 + 响应错误 + 写回边沿，inferred） | 写回沿记录一次消费，下一拍按位比较 valid/payload；无新消费次拍 valid=0 | 按 error 门控 valid、错误覆盖原异常位、5/19 交换、延迟两拍 | 四错误组合含 00 成对；单 bit 翻转定位；单次/连续消费对照 |
| FC-FLUSH / CK-FLUSH-EARLY | 独立阶段/取消记录（inferred） | 预测 s_idle/wait ROB 与 s_req 立即释放、同拍压制 req valid、无旧完成 | s_idle 不释放、s_req 同拍握手、取消后误进回包 | 匹配/不匹配 redirect 成对；取消后新事务对照 |
| FC-FLUSH / CK-FLUSH-RESP-STICKY | 独立阶段/取消记录（inferred） | 预测 s_resp 仅锁存 needFlushReg 不提前释放、撤回仍粘滞、response 同拍 flush | 提前释放、撤回遗忘、response 时误入 wakeup | 取消-撤回-回包 vs 无取消回包成对 |
| FC-FLUSH / CK-FLUSH-WAKE-OUT | 独立阶段/消费/取消记录（inferred） | 预测 wakeup 取消转 idle 无 Out；s_wait ready=0 释放无异常、ready=1 同拍消费有异常 | 取消后仍出 Out、ready=0 误报异常、同拍消费异常丢失 | 各阶段取消 vs 不取消 × ready=0/1 成对 |
| FC-AGE / CK-AGE-CANCEL | 独立 160 项 ROB 环形年龄模型（inferred） | 由 req.robIdx/redirect 字段计算匹配性并预测取消/幸存 | 只用 value 相等、忽略 flag/isFormer/level 方向、把较老当匹配 | 匹配 vs 不匹配/较老成对；flag/level/former 两侧交换 |
| FC-AGE / CK-AGE-ISSUE | 独立 160 项 ROB 环形年龄模型 + 寄存相位（inferred） | 预测不晚于寄存 pendingPtr 的许可拍与不许可保持 | 只用数值相等、忽略 flag/former、用未寄存当前值 | 许可/不许可成对；pendingPtr 改变前后拍成对 |
| FC-REUSE / CK-REUSE-CYCLE | 独立逐轮生命周期账本（inferred） | 每轮分别记录请求/绑定/响应/消费/异常，逐轮全周期比较，不用旧值当新证据 | 重用未清 slaveAccept/error、旧 data 残留、旧取消粘滞 | 正常/取消释放后重用、MMIO↔NC 交替、连续多轮成对 |
| FC-IDLE / CK-IDLE-STABLE | 独立空闲/无副作用记录（inferred） | 禁用 payload 翻转前后快照不变；有效输入对照应产生可观察变化 | 禁用 payload 泄漏、非选择 ready 推进、空闲 latent valid | 禁用翻转 vs 有效输入成对，防恒零假阳性 |

## 6. 硬件事务描述约定、观察精度与完成义务

### 6.1 采样沿与事务语义

- `clock` 上升沿采样；`reset` 为异步高有效，断言在任意时刻立即作用于主状态寄存器，场景至少保持一个 `clock` 上升沿后撤除并可重用。输入由上游生产者在本拍上升沿前稳定驱动；Valid/Ready 握手定义为上升沿同时采到 valid=1 与 ready=1；`io_req_valid`、`io_uncache_idResp_valid`、`io_uncache_resp_valid`、`io_redirect_valid` 为 Valid-only 语义（有效且条件满足的上升沿被采样），无 ready 回压。
- 组合传播类输出（如 `io_uncache_req_valid` 及 payload、`io_mmioSelect`、s_wakeup/s_wait 下的 wakeup/Out valid 及 payload）由当前状态与输入/寄存值在拍内形成，在对应状态拍观察；其中 `io_uncache_req_valid` 在 s_req 且 needFlush=1 同拍被组合压制，`io_mmioWakeup_valid`/`io_ncWakeup_valid` 只受锁存类型与 ~needFlushReg 门控而不被当前 needFlush 直接屏蔽，Out valid 不被当前 needFlush 直接屏蔽。
- 保持电平类信号在背压期（对应的 ready=0 或总线 ready=0）逐拍保持；`io_slaveId_valid`/`io_slaveId_bits` 从合法绑定下一拍保持至 writeback/flush/新请求；`io_allocated` 在请求保存边沿后保持至消费写回或 flush 释放。
- 单周期/寄存事件：`io_exception_valid` 是 writeback 的 RegNext，在消费上升沿后的下一拍为 1 恰好一拍，随后无新消费时回 0；`io_mmioSelect` 在状态进入非空闲后的同拍起为 1；`pendingPtr_next_r` 为带复位的一级寄存，输入改变后下一拍影响 MMIO 许可判定，复位后首沿先使用 0。
- 单元测试中代驱的上游只表示接口角色：父级/总线在 DUT 对应输入端口送 lawful valid/payload/ready，LQ/LDU 作为消费端在对应输出端口观察握手与 payload；不把 LoadQueueUncache 的分配、仲裁、路由、真实总线或整机 replay/bypass 行为当成本层观察。场景中的“父级已过滤”仅说明 Stimulus 合法前提，不声称上层行为已被本 DUT 验证。

### 6.2 观察精度与有效载荷

- 仅在对应 valid/握手有效相位比较载荷：`io_uncache_req_bits_*` 在 `io_uncache_req_valid=1`（尤其真实握手沿）；`io_slaveId_bits` 仅在 `io_slaveId_valid=1`；`io_mmioWakeup_bits_*`/`io_ncWakeup_bits_*` 仅在对应 wakeup valid=1；`io_mmioRawData_lqData` 仅在 `io_mmioOut_valid=1`；Out/wakeup 与 exception bits 仅在对应 valid=1。无效 payload 不作期望、不因任意变化判错。
- 同步观察真实 DUT 输出：不在内部寄存器读值作为答案；对每个措辞中的“恰好一次/仅一次/每笔/何时有效”在完成义务中核对次数、归属与相位，而非只比较最终数据。比较器与场景/覆盖实现位置由后续实现阶段登记；本阶段未创建或修改 env/tests 代码。
- 禁止副作用：取消/释放后旧事务不得再出现 wakeup/Out/请求/异常（已发生消费的下一拍异常除外）；非选择通道 ready 不得推进/写回；无效输入 payload 与禁用输入不得改变状态或输出；每事务最多一次总线请求握手、一次响应接受、一次消费写回；重用后旧 sid/error/data/取消状态不泄漏。

### 6.3 完成义务与不作弊约束

- 每场景 completion 要求达到真实 DUT 输出比较并结清所有已接受事务义务：观察到真实握手/有效输出，按独立 expected 比较，确认无未偿还事务、无额外重复响应/请求/异常。
- 场景结果域必须实际观察并检查（如 00/01/10/11、取消/未取消、背压/释放、匹配/不匹配年龄）；未运行不以 PASS 记，失败保留 FAIL，不确定或缺少独立判据保留 gap/deferred。
- 不为覆盖而扩大非法激励：活动 owner 覆盖、双/零 nc/mmio、重复/提前/无 sid response、同拍 internal flush 新 req 等按出域保留；不删除难验行为（如粘滞取消、当前 needFlush 同拍 wakeup/Out 边界、异常位透传），按公开端口后果与成对控制验证。


## 7. 检查点到场景与结果分项对账

以下逐 CK 列出所属 FC、场景与唯一 `behavior_matrix` id（所有 `planned` 行在本阶段均为待测，未比较、不含 PASS/FAIL）。每行 outcome、status 与 reason 的权威记录见本页 YAML 的 `behavior_matrix`。

| CK | FC | 场景 | 结果分项 matrix id | 处置 |
|---|---|---|---|---|
| CK-RESET-STAGES | FC-RESET | S-RESET-STAGES | M-RESET-IDLE、M-RESET-WAITROB、M-RESET-REQ、M-RESET-RESP、M-RESET-WAKE、M-RESET-WAIT、M-RESET-EXC-VALID | 7 项 planned |
| CK-RESET-EXC-PENDING | FC-RESET-EXC | S-RESET-EXC | M-RESET-EXC-PENDING | 1 项 gap（open，缺独立复位合同） |
| CK-ALLOC-REQ | FC-ALLOC | S-ALLOC-REQ、S-ALLOC-OOD | M-ALLOC-MMIO-SAVE、M-ALLOC-NC-SAVE、M-ALLOC-OWNER-PHASE、M-ALLOC-RESERVED-EXC、M-ALLOC-OOD | 4 planned + 1 out-of-domain |
| CK-ISSUE-NC | FC-ISSUE | S-ISSUE-NC | M-ISSUE-NC-NOWAIT | 1 项 planned |
| CK-ISSUE-MMIO | FC-ISSUE | S-ISSUE-MMIO | M-ISSUE-MMIO-ALLOW、M-ISSUE-MMIO-BLOCK、M-ISSUE-MMIO-REGPHASE、M-ISSUE-MMIO-RESET-FIRST | 4 项 planned |
| CK-MMIOSEL-LEVELS | FC-MMIOSEL | S-MMIOSEL-LEVELS | M-MMIOSEL-MMIO、M-MMIOSEL-NC、M-MMIOSEL-NOT-EQUIV | 3 项 planned |
| CK-REQ-HOLD | FC-REQ | S-REQ-HOLD、S-REQ-ID-OOD | M-REQ-HOLD、M-REQ-HANDSHAKE-ONCE、M-REQ-FIELDS、M-REQ-ID-OOD | 3 planned + 1 out-of-domain |
| CK-REQ-CANCEL | FC-REQ | S-REQ-CANCEL | M-REQ-CANCEL-SAME、M-REQ-CANCEL-RELEASE、M-REQ-CANCEL-RETRY | 3 项 planned |
| CK-MASK-HALF | FC-MASK | S-MASK-HALF | M-MASK-LOW、M-MASK-HIGH、M-MASK-HOLD、M-MASK-ADDR3 | 4 项 planned |
| CK-ID-BIND | FC-ID | S-ID-BIND | M-ID-BIND-NEXT、M-ID-SID-ALL、M-ID-HOLD、M-ID-CLEAR、M-ID-HS-PHASE | 5 项 planned |
| CK-ID-REJECT | FC-ID | S-ID-REJECT | M-ID-REJECT-MID、M-ID-REJECT-IDLE、M-ID-REJECT-FOLLOW | 3 项 planned |
| CK-RESP-SAVE | FC-RESP | S-RESP-SAVE、S-RESP-CANCEL、S-RESP-OOD | M-RESP-DATA、M-RESP-ERR-COMB、M-RESP-DELAY、M-RESP-CANCEL-FLUSH、M-RESP-CANCEL-NOOUT、M-RESP-CANCEL-CONTROL、M-RESP-OOD | 6 planned + 1 out-of-domain |
| CK-WAKE-SELECT | FC-WAKE | S-WAKE-SELECT | M-WAKE-MMIO、M-WAKE-NC、M-WAKE-HOLD、M-WAKE-ORDER | 4 项 planned |
| CK-WAKE-CANCEL | FC-WAKE | S-WAKE-CANCEL | M-WAKE-CANCEL-CUR、M-WAKE-CANCEL-REG、M-WAKE-CANCEL-STICKY | 3 项 planned |
| CK-OUT-DATA | FC-OUT | S-OUT-DATA | M-OUT-MMIO、M-OUT-NC、M-OUT-HOLD、M-OUT-MISMATCH-READY、M-OUT-RELEASE | 5 项 planned |
| CK-OUT-CANCEL | FC-OUT | S-OUT-CANCEL | M-OUT-CANCEL-VALID、M-OUT-CANCEL-CONSUME、M-OUT-CANCEL-NOEXC | 3 项 planned |
| CK-EXCEPTION-PAYLOAD | FC-EXCEPTION | S-EXCEPTION-PAYLOAD、S-EXC-PARENT-OOD | M-EXC-VALID-TIMING、M-EXC-ERR-MAP、M-EXC-RESERVED-BITS、M-EXC-META、M-EXC-CONSECUTIVE、M-EXC-PARENT-OOD | 5 planned + 1 out-of-domain |
| CK-FLUSH-EARLY | FC-FLUSH | S-FLUSH-EARLY | M-FLUSH-EARLY-WAITROB、M-FLUSH-EARLY-REQ、M-FLUSH-EARLY-RETRY | 3 项 planned |
| CK-FLUSH-RESP-STICKY | FC-FLUSH | S-FLUSH-RESP-STICKY | M-FLUSH-RESP-HOLD、M-FLUSH-RESP-RELEASE、M-FLUSH-RESP-CONTROL | 3 项 planned |
| CK-FLUSH-WAKE-OUT | FC-FLUSH | S-FLUSH-WAKE-OUT | M-FLUSH-WAKE、M-FLUSH-OUT-NOEXC、M-FLUSH-OUT-CONSUME、M-FLUSH-WAKEOUT-REUSE | 4 项 planned |
| CK-AGE-CANCEL | FC-AGE | S-AGE-CANCEL | M-AGE-CANCEL-MATCH、M-AGE-CANCEL-OLDER、M-AGE-CANCEL-LEVEL、M-AGE-CANCEL-SAMECYCLE | 4 项 planned |
| CK-AGE-ISSUE | FC-AGE | S-AGE-ISSUE | M-AGE-ISSUE-ALLOW、M-AGE-ISSUE-BLOCK、M-AGE-ISSUE-REG | 3 项 planned |
| CK-REUSE-CYCLE | FC-REUSE | S-REUSE-CYCLE | M-REUSE-NORMAL、M-REUSE-CANCEL、M-REUSE-ALTERNATE、M-REUSE-MULTI、M-REUSE-SID-RESET | 5 项 planned |
| CK-IDLE-STABLE | FC-IDLE | S-IDLE-STABLE | M-IDLE-VALIDS、M-IDLE-DISABLED-PAYLOAD、M-IDLE-NONSELECT-READY、M-IDLE-CONTROL | 4 项 planned |

行为族/场景的合并与拆分依据：同一事务类型与同一可观察结果/同一相位可合并为一个场景，但只要 expected、响应结果域、取消相位、所有权/次数约束或校验时机独立出错，就在同一场景/CK 下保留独立 outcome 行；不选“其他”兜底场景。矩阵中所有非 planned 行均有 reason 与承接/缺口说明。

## 8. 出域、未分类与未验证范围

### 8.1 出域与不适用（附依据与承接）

| 项目 | 依据 | 承接方/处置 |
|---|---|---|
| 父级 LoadQueueUncache 的 FreeList 分配、入口选择、容量回滚、多 entry 仲裁/流水、rollback 与异常汇聚 | 设计规格 §3.2；`LoadQueueUncache.scala` 父块职责 | 上层 LoadQueueUncache 验证承接，不以本 DUT 结果替代；合法前提要求父级已过滤当前 redirect 输入 |
| 活动 owner 上同拍送新 `io_req_valid`、同拍内部 flush 与活动 owner 新 req（非零气泡分配）、nc/mmio 同时 1 或同时 0 | FC-ALLOC 合法前提与 §3.2；`S-ALLOC-OOD` | 合法域外；由上层分配/过滤与合法请求产生验证承接，不据此声明 DUT 通过 |
| `io.flush` 内部信号、`uncache.req.id/cmd/data`、`response` 的 sid 路由与 ready（本 top 吸收）、更宽 mmioOut 调试字段/uop.pc | 设计规格 §3.5 OBS-FLUSH/OBS-REQ-ID/OBS-RESP-ROUTE/OBS-MMIO-RAW；`UncacheEntry_1.sv:46-144` 导出端口 | 无导出端口不伪造、不直接断言；只能通过公开有效输出/释放/重用后果观察取消；id/cmd/data 与响应路由由父级/总线验证承接（S-REQ-ID-OOD、S-RESP-OOD） |
| 重复 response、未握手前/非 s_resp 的 response、无 sid 路由的 response | FC-RESP 合法前提与 §3.2；`S-RESP-OOD` | 合法域外，不作合法协议通过证据；由父级/总线协议验证承接 |
| 8 个保留输入异常位的合法产生、父级普通分配过滤、ROB 提交/退休与异常汇聚；lqIdx/pc 未在 exception 输出 | 设计规格 §3.2、§8.3；`S-EXC-PARENT-OOD` | 本层仅做接口级异常元信息透传；父级异常/提交由 LoadQueueUncache/ROB 验证承接 |
| 其他 15 个实际 ID 与 ID0 常量 wakeup ready 边界、全家族遍历 | 设计规格 §8.3；本 DUT 为 `entryIndex=1`，两个 wakeup ready 保留真实背压 | 由各自独立 DUT 验证承接；本 DUT 不据家族/ID0 推断 |
| 合法半环窗口外的 ROB 指针/redirect 编码、未接收响应的数据、真实总线内存语义与超时、非法地址/掩码组合 | FC-AGE/FC-REQ/FC-RESP 合法前提与 §3.2 | 不在合法域内；若后续需验证须取得独立合同并扩范围，本轮不将其作为功能反例或覆盖信用 |
| 上游 LQ replay/bypass 消费、LDU replay/bypass、ROB 提交/退休与整体 LsqWrapper 集成 | 设计规格 §3.2；verification__plan.md §6/§7 | 由上层 LoadQueue/LsqWrapper 与集成验证承接 |

### 8.2 未验证范围、缺口与待确认项

- `FC-RESET-EXC` / `CK-RESET-EXC-PENDING` / `S-RESET-EXC`：`open` + matrix `gap`。RTL 未将异常输出有效/负载寄存器纳入 reset，缺独立复位合同确认复位后异常输出期望与最短脉宽；在负责人确认前不计入通过范围，仅记录实测。
- 全局依据缺口：全部 16 条 FC 为 `inferred`，`document_mode=derive` 且无登记独立资料；若要满足设计规格 §7.1 口径 A 的 confirmed 要求，需操作者提供经设计负责人批准的独立资料（或登记文件）并重启任务重新 `UTProject(action="inspect")`，再逐条复核来源与 basis。
- 独立合同缺口（保留在 design YAML `next_action`）：复位脉宽与异常复位边界、RobPtr/isNotAfterSlot/RedirectLevel 编码方向及 160 项非 2 幂回绕、idResp/mid/sid 路由与有效窗口、response 每事务唯一性与取消挂起回包、wakeup/Out 取消同拍相位、异常报告接口延迟/无错误报告/位域映射、重用释放时旧状态清零责任。本规格全部 candidate oracle 均标注 inferred，获得合同后须复核而不是直接沿用。
- 观察限制：`io.flush` 未导出，取消只能由公开输出与重用后果间接判断；`uncache.req.id/cmd/data` 无法观察；`io_slaveId_bits`、`io_mmioRawData_lqData` 等无效 phase payload 不作期望；复位后首拍异常负载未定（gap）。这些限制已在场景 observation 与 §6.2 明示，不把不可观察项冒充已测。
- 实现阶段发现的合法激励不可达分支：① `s_wakeup` 状态要求进入时 `needFlush=0 & needFlushReg=0`，且该状态下 `flush=needFlush|needFlushReg` 会把 `needFlushReg` 清零，故 `needFlushReg=1` 且处于 `s_wakeup` 不可达；M-WAKE-CANCEL-REG 比较可达后果（`s_resp` 中寄存 `needFlushReg` 后无 wakeup/Out，response 到达同拍 flush 回空闲）。② `slaveAccept` 仅在 `req_valid=1` 时置位，写回/flush 会先清零，合法单 owner 协议下新请求到来时已为 0，故 `cleared_by_new_req` 不是可观测的 1→0 转换；M-ID-CLEAR 在新请求接受沿比较 `io_slaveId_valid=0`。
- 尚未分类/尚未实现的输入与历史：当前所有 `planned` 行的真实激励、比较代码、覆盖 bin 与 nodeid 均待后续实现/执行阶段创建与绑定；本页未执行任何测试，未提供 PASS/FAIL，也未声称任何 active 行已 checked。合法随机（如后续启用）须按 §4 的分层抽样核对实际到达输入类，不能替代定向边界。
- 退出条件：按设计规格 §7，本 DUT 若声称口径 A 通过，须使全部 active 场景与 planned 行在真实 RTL 上执行、逐字段比较并核对完成义务，关闭所有 gap/open 并记录源码/构建/种子/nodeid/波形回执；当前仅完成场景与结果矩阵细化，所有未运行项保持待测，`inferred/open` 与 gap 保持不掩盖，报告交付不等于硬件通过。


```yaml
kind: verification
dut: UncacheEntry_1
behavior_matrix:
- id: M-RESET-IDLE
  scenario: S-RESET-STAGES
  checkpoint: CK-RESET-STAGES
  outcome: 空闲前态复位后保持空闲且无旧事务输出
  status: planned
- id: M-RESET-WAITROB
  scenario: S-RESET-STAGES
  checkpoint: CK-RESET-STAGES
  outcome: 已保存等待 ROB 前态复位后清除 io_allocated 且不发起旧总线请求
  status: planned
- id: M-RESET-REQ
  scenario: S-RESET-STAGES
  checkpoint: CK-RESET-STAGES
  outcome: 总线请求阶段复位后 io_uncache_req_valid 清除且无旧握手
  status: planned
- id: M-RESET-RESP
  scenario: S-RESET-STAGES
  checkpoint: CK-RESET-STAGES
  outcome: 等待回包阶段复位后无旧 wakeup/Out/异常完成
  status: planned
- id: M-RESET-WAKE
  scenario: S-RESET-STAGES
  checkpoint: CK-RESET-STAGES
  outcome: wakeup 阶段复位后 wakeup valid 清除且无旧 Out/异常
  status: planned
- id: M-RESET-WAIT
  scenario: S-RESET-STAGES
  checkpoint: CK-RESET-STAGES
  outcome: 消费阶段复位后 Out valid 清除且无旧消费异常
  status: planned
- id: M-RESET-EXC-VALID
  scenario: S-RESET-STAGES
  checkpoint: CK-RESET-STAGES
  outcome: reset 保持至少一个 clock 上升沿后 io_exception_valid 清零
  status: planned
- id: M-RESET-EXC-PENDING
  scenario: S-RESET-EXC
  checkpoint: CK-RESET-EXC-PENDING
  outcome: 复位断言/保持/释放首拍异常输出合法期望待确认
  status: gap
  reason: FC-RESET-EXC 为 open；RTL 未覆盖异常输出寄存器且无独立合同定义期望，需负责人确认是否立即清零及最短脉宽后补定向比较
- id: M-ALLOC-MMIO-SAVE
  scenario: S-ALLOC-REQ
  checkpoint: CK-ALLOC-REQ
  outcome: MMIO 请求保存完整字段并在后续有效输出阶段逐字段透传
  status: planned
- id: M-ALLOC-NC-SAVE
  scenario: S-ALLOC-REQ
  checkpoint: CK-ALLOC-REQ
  outcome: NC 请求保存完整字段并在后续有效输出阶段逐字段透传
  status: planned
- id: M-ALLOC-OWNER-PHASE
  scenario: S-ALLOC-REQ
  checkpoint: CK-ALLOC-REQ
  outcome: io_req_valid 边沿后 io_allocated=1 且同拍不当作已发总线请求
  status: planned
- id: M-ALLOC-RESERVED-EXC
  scenario: S-ALLOC-REQ
  checkpoint: CK-ALLOC-REQ
  outcome: 8 个保留输入异常位在消费后 io_exception_bits 原值透传
  status: planned
- id: M-ALLOC-OOD
  scenario: S-ALLOC-OOD
  checkpoint: CK-ALLOC-REQ
  outcome: 活动 owner 覆盖及同拍 flush 新请求的非零气泡边界（合法域外）
  status: out-of-domain
  reason: 上层 FreeList 过滤 redirect 且不保证零气泡分配；由 LoadQueueUncache 分配/过滤验证承接
- id: M-ISSUE-NC-NOWAIT
  scenario: S-ISSUE-NC
  checkpoint: CK-ISSUE-NC
  outcome: NC 保存后下一拍即呈现 io_uncache_req_valid，不受 pendingPtr 年龄影响
  status: planned
- id: M-ISSUE-MMIO-ALLOW
  scenario: S-ISSUE-MMIO
  checkpoint: CK-ISSUE-MMIO
  outcome: 许可年龄层（older/equal 及合法 former/latter 组合）MMIO 进入 s_req 时机
  status: planned
- id: M-ISSUE-MMIO-BLOCK
  scenario: S-ISSUE-MMIO
  checkpoint: CK-ISSUE-MMIO
  outcome: 不许可年龄层（later/反向 former-latter）保持 s_idle 且 io_uncache_req_valid=0
  status: planned
- id: M-ISSUE-MMIO-REGPHASE
  scenario: S-ISSUE-MMIO
  checkpoint: CK-ISSUE-MMIO
  outcome: pendingPtr 一级寄存相位：输入改变后下一拍才影响许可判定
  status: planned
- id: M-ISSUE-MMIO-RESET-FIRST
  scenario: S-ISSUE-MMIO
  checkpoint: CK-ISSUE-MMIO
  outcome: 复位后首沿使用 pendingPtr 寄存复位值 0，再于该沿采样输入
  status: planned
- id: M-MMIOSEL-MMIO
  scenario: S-MMIOSEL-LEVELS
  checkpoint: CK-MMIOSEL-LEVELS
  outcome: MMIO 在 s_req/s_resp/s_wakeup/s_wait 为 1，s_idle 等待 ROB 为 0
  status: planned
- id: M-MMIOSEL-NC
  scenario: S-MMIOSEL-LEVELS
  checkpoint: CK-MMIOSEL-LEVELS
  outcome: NC 全生命周期包括 s_resp/wakeup/Out 阶段 io_mmioSelect 恒 0
  status: planned
- id: M-MMIOSEL-NOT-EQUIV
  scenario: S-MMIOSEL-LEVELS
  checkpoint: CK-MMIOSEL-LEVELS
  outcome: io_mmioSelect 与 io_uncache_req_valid/握手不等价的阶段可区分
  status: planned
- id: M-REQ-HOLD
  scenario: S-REQ-HOLD
  checkpoint: CK-REQ-HOLD
  outcome: 背压各拍 io_uncache_req_valid 与全部 payload 保持
  status: planned
- id: M-REQ-HANDSHAKE-ONCE
  scenario: S-REQ-HOLD
  checkpoint: CK-REQ-HOLD
  outcome: 仅首个 valid&ready 上升沿握手一次，握手后不再重复请求
  status: planned
- id: M-REQ-FIELDS
  scenario: S-REQ-HOLD
  checkpoint: CK-REQ-HOLD
  outcome: MMIO/NC 握手沿 robIdx/addr/vaddr/mask/nc/memBackTypeMM 与锁存请求逐字段相等
  status: planned
- id: M-REQ-CANCEL-SAME
  scenario: S-REQ-CANCEL
  checkpoint: CK-REQ-CANCEL
  outcome: s_req 中匹配 needFlush 同拍组合压制 io_uncache_req_valid
  status: planned
- id: M-REQ-CANCEL-RELEASE
  scenario: S-REQ-CANCEL
  checkpoint: CK-REQ-CANCEL
  outcome: 取消边沿 flush 释放 io_allocated 且无总线握手或旧后续输出
  status: planned
- id: M-REQ-CANCEL-RETRY
  scenario: S-REQ-CANCEL
  checkpoint: CK-REQ-CANCEL
  outcome: 取消后新合法请求可重新发起并完成
  status: planned
- id: M-REQ-ID-OOD
  scenario: S-REQ-ID-OOD
  checkpoint: CK-REQ-HOLD
  outcome: uncache.req.id/cmd/data 不出现在本 top 导出端口的域外观察
  status: out-of-domain
  reason: 字段已被上游裁剪；由 LoadQueueUncache 父级与总线协议验证承接，本层不伪造端口
- id: M-MASK-LOW
  scenario: S-MASK-HALF
  checkpoint: CK-MASK-HALF
  outcome: paddr[3]=0 时 io_uncache_req_bits_mask 等于输入 mask[7:0] 且逐位相等
  status: planned
- id: M-MASK-HIGH
  scenario: S-MASK-HALF
  checkpoint: CK-MASK-HALF
  outcome: paddr[3]=1 时 io_uncache_req_bits_mask 等于输入 mask[15:8] 且逐位相等
  status: planned
- id: M-MASK-HOLD
  scenario: S-MASK-HALF
  checkpoint: CK-MASK-HALF
  outcome: 背压期间 io_uncache_req_bits_mask 保持
  status: planned
- id: M-MASK-ADDR3
  scenario: S-MASK-HALF
  checkpoint: CK-MASK-HALF
  outcome: io_uncache_req_bits_addr[3] 与锁存 paddr[3] 一致
  status: planned
- id: M-ID-BIND-NEXT
  scenario: S-ID-BIND
  checkpoint: CK-ID-BIND
  outcome: 完整 mid==7'h1 命中后下一拍 io_slaveId_valid=1 且 bits=sid，命中间拍保持旧值
  status: planned
- id: M-ID-SID-ALL
  scenario: S-ID-BIND
  checkpoint: CK-ID-BIND
  outcome: sid 0~15 全值绑定且 io_slaveId_bits 逐位等于输入 sid
  status: planned
- id: M-ID-HOLD
  scenario: S-ID-BIND
  checkpoint: CK-ID-BIND
  outcome: sid 与 slaveId_valid 从绑定保持至 writeback/flush/新请求
  status: planned
- id: M-ID-CLEAR
  scenario: S-ID-BIND
  checkpoint: CK-ID-BIND
  outcome: writeback/flush/新请求后 io_slaveId_valid 清零且无旧 sid 语义
  status: planned
- id: M-ID-HS-PHASE
  scenario: S-ID-BIND
  checkpoint: CK-ID-BIND
  outcome: idResp 在真实 uncache.req 握手当拍及之后到达均相位正确地绑定
  status: planned
- id: M-ID-REJECT-MID
  scenario: S-ID-REJECT
  checkpoint: CK-ID-REJECT
  outcome: req_valid=1 下所有非 7'h1 mid（含高位别名）均不产生绑定
  status: planned
- id: M-ID-REJECT-IDLE
  scenario: S-ID-REJECT
  checkpoint: CK-ID-REJECT
  outcome: req_valid=0 下任意 mid 的 idResp 不产生 slaveId_valid
  status: planned
- id: M-ID-REJECT-FOLLOW
  scenario: S-ID-REJECT
  checkpoint: CK-ID-REJECT
  outcome: 拒绝错误 mid 后合法 7'h1 仍可绑定且状态无副作用
  status: planned
- id: M-RESP-DATA
  scenario: S-RESP-SAVE
  checkpoint: CK-RESP-SAVE
  outcome: 64 位 response data 保存并在 MMIO 与 NC 有效 Out 输出逐位一致
  status: planned
- id: M-RESP-ERR-COMB
  scenario: S-RESP-SAVE
  checkpoint: CK-RESP-SAVE
  outcome: 四种 error/nderr 组合保存并映射到 exceptionVec_5/19
  status: planned
- id: M-RESP-DELAY
  scenario: S-RESP-SAVE
  checkpoint: CK-RESP-SAVE
  outcome: 握手后延迟若干周期到达的合法 response 仍被正确接受并保存
  status: planned
- id: M-RESP-CANCEL-FLUSH
  scenario: S-RESP-CANCEL
  checkpoint: CK-RESP-SAVE
  outcome: 取消挂起（needFlush/needFlushReg）时 response 到达同拍 flush 释放 io_allocated=0
  status: planned
- id: M-RESP-CANCEL-NOOUT
  scenario: S-RESP-CANCEL
  checkpoint: CK-RESP-SAVE
  outcome: 取消挂起 response 后不产生 wakeup/Out 且旧数据不报告
  status: planned
- id: M-RESP-CANCEL-CONTROL
  scenario: S-RESP-CANCEL
  checkpoint: CK-RESP-SAVE
  outcome: 无取消 response 对照正常进入 wakeup，区分取消效果
  status: planned
- id: M-RESP-OOD
  scenario: S-RESP-OOD
  checkpoint: CK-RESP-SAVE
  outcome: 重复/提前/无 sid 路由 response 及 response ready 路由的合法域外项
  status: out-of-domain
  reason: 协议要求握手后最多一次并由父级按 sid 路由；由 LoadQueueUncache/总线验证承接，不作合法通过证据
- id: M-WAKE-MMIO
  scenario: S-WAKE-SELECT
  checkpoint: CK-WAKE-SELECT
  outcome: MMIO 仅 io_mmioWakeup_valid 有效且 bits 等于原 lqIdx
  status: planned
- id: M-WAKE-NC
  scenario: S-WAKE-SELECT
  checkpoint: CK-WAKE-SELECT
  outcome: NC 仅 io_ncWakeup_valid 有效且 bits 等于原 lqIdx
  status: planned
- id: M-WAKE-HOLD
  scenario: S-WAKE-SELECT
  checkpoint: CK-WAKE-SELECT
  outcome: 对应 ready=0 时 wakeup valid/bits 保持，非匹配 ready 无副作用
  status: planned
- id: M-WAKE-ORDER
  scenario: S-WAKE-SELECT
  checkpoint: CK-WAKE-SELECT
  outcome: 匹配 ready 握手一次后才进入 s_wait 并出现对应 Out（先 wakeup 后 Out）
  status: planned
- id: M-WAKE-CANCEL-CUR
  scenario: S-WAKE-CANCEL
  checkpoint: CK-WAKE-CANCEL
  outcome: 仅当前 needFlush 时 wakeup valid 不被直接屏蔽，同拍握手后该沿 flush 且无后续 Out
  status: planned
- id: M-WAKE-CANCEL-REG
  scenario: S-WAKE-CANCEL
  checkpoint: CK-WAKE-CANCEL
  outcome: 寄存 needFlushReg 屏蔽 wakeup valid 并转 flush 回空闲
  status: planned
- id: M-WAKE-CANCEL-STICKY
  scenario: S-WAKE-CANCEL
  checkpoint: CK-WAKE-CANCEL
  outcome: redirect 撤回后粘滞取消仍阻止 wakeup/Out 并可重用
  status: planned
- id: M-OUT-MMIO
  scenario: S-OUT-DATA
  checkpoint: CK-OUT-DATA
  outcome: MMIO Out 有效时 debug_paddr/lqIdx/exceptionVec_5/19 与 mmioRawData_lqData 逐字段正确
  status: planned
- id: M-OUT-NC
  scenario: S-OUT-DATA
  checkpoint: CK-OUT-DATA
  outcome: NC Out 有效时 paddr/data/lqIdx/exceptionVec_5/19 逐字段正确
  status: planned
- id: M-OUT-HOLD
  scenario: S-OUT-DATA
  checkpoint: CK-OUT-DATA
  outcome: 对应 ready=0 背压期间 Out valid 与有效 payload 保持
  status: planned
- id: M-OUT-MISMATCH-READY
  scenario: S-OUT-DATA
  checkpoint: CK-OUT-DATA
  outcome: 非选择通道 ready 变化不触发写回/推进，仅匹配通道消费一次
  status: planned
- id: M-OUT-RELEASE
  scenario: S-OUT-DATA
  checkpoint: CK-OUT-DATA
  outcome: 消费后下一拍 io_allocated=0、io_slaveId_valid=0 且无重复 Out/消费并触发下一拍 exception
  status: planned
- id: M-OUT-CANCEL-VALID
  scenario: S-OUT-CANCEL
  checkpoint: CK-OUT-CANCEL
  outcome: s_wait 中当前 needFlush 不直接屏蔽 Out valid 且 ready=0 时转 flush 释放
  status: planned
- id: M-OUT-CANCEL-CONSUME
  scenario: S-OUT-CANCEL
  checkpoint: CK-OUT-CANCEL
  outcome: redirect 同拍 ready=1 仍完成一次消费并产生下一拍 exception
  status: planned
- id: M-OUT-CANCEL-NOEXC
  scenario: S-OUT-CANCEL
  checkpoint: CK-OUT-CANCEL
  outcome: redirect 且 ready=0 时无消费异常、无旧完成且可重用
  status: planned
- id: M-EXC-VALID-TIMING
  scenario: S-EXCEPTION-PAYLOAD
  checkpoint: CK-EXCEPTION-PAYLOAD
  outcome: 写回后一拍 io_exception_valid=1 恰好一拍，无新消费下一拍回 0
  status: planned
- id: M-EXC-ERR-MAP
  scenario: S-EXCEPTION-PAYLOAD
  checkpoint: CK-EXCEPTION-PAYLOAD
  outcome: 四种响应错误组合映射 exceptionVec_5=nderr/_19=derr 且 00 也报告
  status: planned
- id: M-EXC-RESERVED-BITS
  scenario: S-EXCEPTION-PAYLOAD
  checkpoint: CK-EXCEPTION-PAYLOAD
  outcome: 8 个保留输入异常位逐位原值透传
  status: planned
- id: M-EXC-META
  scenario: S-EXCEPTION-PAYLOAD
  checkpoint: CK-EXCEPTION-PAYLOAD
  outcome: robIdx/fullva/gpaddr/isHyper/isForVSnonLeafPTE 与原请求逐字段相等
  status: planned
- id: M-EXC-CONSECUTIVE
  scenario: S-EXCEPTION-PAYLOAD
  checkpoint: CK-EXCEPTION-PAYLOAD
  outcome: 连续两次消费分别产生对应的一拍异常且不混淆
  status: planned
- id: M-EXC-PARENT-OOD
  scenario: S-EXC-PARENT-OOD
  checkpoint: CK-EXCEPTION-PAYLOAD
  outcome: 保留输入异常位的父级入队过滤、ROB 提交与异常汇聚（合法域外）
  status: out-of-domain
  reason: 父级 LoadQueueUncache/ROB 负责异常汇聚与过滤；本层只做接口级元信息透传
- id: M-FLUSH-EARLY-WAITROB
  scenario: S-FLUSH-EARLY
  checkpoint: CK-FLUSH-EARLY
  outcome: 等待 ROB 阶段匹配 redirect 立即释放且无总线副作用
  status: planned
- id: M-FLUSH-EARLY-REQ
  scenario: S-FLUSH-EARLY
  checkpoint: CK-FLUSH-EARLY
  outcome: s_req 阶段匹配 redirect 同拍压制 io_uncache_req_valid 并释放
  status: planned
- id: M-FLUSH-EARLY-RETRY
  scenario: S-FLUSH-EARLY
  checkpoint: CK-FLUSH-EARLY
  outcome: 提前取消后无旧完成且新合法事务可完成
  status: planned
- id: M-FLUSH-RESP-HOLD
  scenario: S-FLUSH-RESP-STICKY
  checkpoint: CK-FLUSH-RESP-STICKY
  outcome: s_resp 匹配 redirect 只锁存 needFlushReg 不提前释放，撤回后仍保持
  status: planned
- id: M-FLUSH-RESP-RELEASE
  scenario: S-FLUSH-RESP-STICKY
  checkpoint: CK-FLUSH-RESP-STICKY
  outcome: 取消挂起时 response 到达同拍 flush 释放且无 wakeup/Out
  status: planned
- id: M-FLUSH-RESP-CONTROL
  scenario: S-FLUSH-RESP-STICKY
  checkpoint: CK-FLUSH-RESP-STICKY
  outcome: 无取消 response 对照正常进入 wakeup，区分取消效果
  status: planned
- id: M-FLUSH-WAKE
  scenario: S-FLUSH-WAKE-OUT
  checkpoint: CK-FLUSH-WAKE-OUT
  outcome: s_wakeup 匹配取消（当前/寄存）转 idle 且无后续 Out，当前 needFlush 同拍握手后果保留
  status: planned
- id: M-FLUSH-OUT-NOEXC
  scenario: S-FLUSH-WAKE-OUT
  checkpoint: CK-FLUSH-WAKE-OUT
  outcome: s_wait 取消且 ready=0 时转 flush 释放且无消费 exception
  status: planned
- id: M-FLUSH-OUT-CONSUME
  scenario: S-FLUSH-WAKE-OUT
  checkpoint: CK-FLUSH-WAKE-OUT
  outcome: s_wait 取消且 ready=1 同拍消费并产生后一拍 exception
  status: planned
- id: M-FLUSH-WAKEOUT-REUSE
  scenario: S-FLUSH-WAKE-OUT
  checkpoint: CK-FLUSH-WAKE-OUT
  outcome: 取消释放后无旧完成且新合法事务可完成
  status: planned
- id: M-AGE-CANCEL-MATCH
  scenario: S-AGE-CANCEL
  checkpoint: CK-AGE-CANCEL
  outcome: 匹配年龄关系（较新/相等/跨环/level 与 former-latter 判据）redirect 按阶段取消
  status: planned
- id: M-AGE-CANCEL-OLDER
  scenario: S-AGE-CANCEL
  checkpoint: CK-AGE-CANCEL
  outcome: 较老/无效/不匹配 redirect 不取消当前 owner，事务完整完成至 wakeup/Out/exception
  status: planned
- id: M-AGE-CANCEL-LEVEL
  scenario: S-AGE-CANCEL
  checkpoint: CK-AGE-CANCEL
  outcome: value 相等时 level 与 isFormer/latter（含 flushAfter/flushSelf 语义）决定取消或幸存
  status: planned
- id: M-AGE-CANCEL-SAMECYCLE
  scenario: S-AGE-CANCEL
  checkpoint: CK-AGE-CANCEL
  outcome: redirect 与 io_req_valid 同拍不取消新保存请求（依赖旧 req_valid）
  status: planned
- id: M-AGE-ISSUE-ALLOW
  scenario: S-AGE-ISSUE
  checkpoint: CK-AGE-ISSUE
  outcome: 不晚于寄存 pendingPtr 的年龄关系（含跨环/former-latter）许可进入发起
  status: planned
- id: M-AGE-ISSUE-BLOCK
  scenario: S-AGE-ISSUE
  checkpoint: CK-AGE-ISSUE
  outcome: 晚于 pendingPtr 或反向 former-latter 关系保持空闲无总线请求
  status: planned
- id: M-AGE-ISSUE-REG
  scenario: S-AGE-ISSUE
  checkpoint: CK-AGE-ISSUE
  outcome: pendingPtr 一级寄存器相位与许可证拍一致（输入改变下一拍生效）
  status: planned
- id: M-REUSE-NORMAL
  scenario: S-REUSE-CYCLE
  checkpoint: CK-REUSE-CYCLE
  outcome: 正常消费释放后重用新事务不继承旧 sid/error/data/exception 且完整完成
  status: planned
- id: M-REUSE-CANCEL
  scenario: S-REUSE-CYCLE
  checkpoint: CK-REUSE-CYCLE
  outcome: 取消释放后重用新事务无旧取消/旧数据/旧异常残留
  status: planned
- id: M-REUSE-ALTERNATE
  scenario: S-REUSE-CYCLE
  checkpoint: CK-REUSE-CYCLE
  outcome: MMIO 与 NC 类型交替重用类型与输出路由独立正确
  status: planned
- id: M-REUSE-MULTI
  scenario: S-REUSE-CYCLE
  checkpoint: CK-REUSE-CYCLE
  outcome: 连续多轮不同 sid/error/data/robIdx/lqIdx/元信息逐轮完整比较并结清
  status: planned
- id: M-REUSE-SID-RESET
  scenario: S-REUSE-CYCLE
  checkpoint: CK-REUSE-CYCLE
  outcome: 重用后 io_slaveId_valid 从 0 重新开始，仅新合法绑定更新 sid
  status: planned
- id: M-IDLE-VALIDS
  scenario: S-IDLE-STABLE
  checkpoint: CK-IDLE-STABLE
  outcome: 空闲多拍全部事务输出 valid 保持 0（合法一拍 exception 除外）
  status: planned
- id: M-IDLE-DISABLED-PAYLOAD
  scenario: S-IDLE-STABLE
  checkpoint: CK-IDLE-STABLE
  outcome: 无效输入的 payload 翻转不改变状态或输出
  status: planned
- id: M-IDLE-NONSELECT-READY
  scenario: S-IDLE-STABLE
  checkpoint: CK-IDLE-STABLE
  outcome: 非选择通道 ready 不触发握手/写回/状态推进
  status: planned
- id: M-IDLE-CONTROL
  scenario: S-IDLE-STABLE
  checkpoint: CK-IDLE-STABLE
  outcome: 有效输入对照出现预期输出变化，确认检查能区分
  status: planned
scenarios:
- id: S-RESET-STAGES
  requirement: FC-RESET
  status: active
  stimulus: 在时钟上升沿采样的异步高有效 reset，分别于以下前态施加并保持至少 1 个 clock 上升沿：空闲；已保存请求等待 ROB 许可；s_req 且 io_uncache_req_ready=0/1；总线已握手等待 response；s_wakeup
    且对应 wakeup ready=0/1；s_wait 且对应 Out ready=0/1。复位前建立可区分请求、响应、错误与取消历史，撤除 reset 后以新合法 MMIO/NC 请求重新走完整生命周期。
  expected: reset 断言后主状态与有效输出立即清零：io_allocated=0、io_mmioSelect=0、io_slaveId_valid=0、io_mmioWakeup_valid=0、io_ncWakeup_valid=0、io_mmioOut_valid=0、io_ncOut_valid=0、io_uncache_req_valid=0；保持至少一个
    clock 上升沿后 io_exception_valid=0；旧事务无后续 wakeup/Out/总线握手/异常完成，撤除后新事务各阶段与独立记录一致。复位后首拍异常负载另见 FC-RESET-EXC，不在此比较。
  oracle: 独立事务生命周期记录 + 设计规格 FC-RESET/§3.5（inferred，来源 UncacheEntry_1/UncacheEntry_1.sv 与验证侧文档）；错误算法示例：reset 后保留活动状态或继续完成旧事务会在输出
    valid/allocated 上被逐拍比较拒绝。
  completion: 每个列出的前态至少一次 reset，比较当拍、保持期与撤除后的全部公开有效输出；复位后新事务实际完成一次并逐字段比较，旧事务义务结清。
- id: S-RESET-EXC
  requirement: FC-RESET-EXC
  status: deferred
  reason: FC-RESET-EXC 为 open；RTL 未将 io_exception_valid_REG 与异常输出负载纳入 reset，且缺少独立复位合同确认复位后异常输出期望与最短脉宽；需操作者提供独立资料并重启盘点后再定义
    expected 与比较。
  stimulus: 先通过合法消费产生一次 io_exception_valid=1 与可区分 io_exception_bits_*（含 8 个输入保留异常位、robIdx/fullva/gpaddr/isHyper/isForVSnonLeafPTE
    与响应错误），在随后一拍或保持期间施加异步高有效 reset 至少覆盖一个 clock 上升沿，记录 reset 断言当拍、保持期间与撤除后首拍的 io_exception_valid 与全部 io_exception_bits_*。
  expected: 待接口负责人/验证负责人确认复位后异常输出是否必须立即清零、异常负载是否清零及最短复位脉宽；当前不定义 PASS/FAIL 期望，只记录实测。
  oracle: 无独立复位合同；设计规格 FC-RESET-EXC 为 open，UncacheEntry_1.sv:336-355 显示异常输出寄存器不在 reset 分支，只能作 characterization 记录，不能当 oracle。
  completion: 取得独立合同并补齐成对实验后才能关闭；本轮不计入通过范围。
- id: S-ALLOC-REQ
  requirement: FC-ALLOC
  status: active
  stimulus: 在 entry 无所有者（io_allocated=0、io_req_valid=0）且父级已过滤当前 redirect 的合法条件下，于时钟上升沿 N 通过 io_req_* 提交可区分请求，覆盖 MMIO 与 NC
    且 nc/mmio 恰一位为 1；字段覆盖 robIdx(flag/value/isFormer)、lqIdx(flag/value 0~119)、vaddr 50b、fullva 64b、paddr 48b、gpaddr 64b、mask
    16b、memBackTypeMM、isHyper、isForVSnonLeafPTE 与 8 个保留异常输入位（23/21/15/13/7/6/4/3）。io_req_valid 为 Valid-only 无 ready，不在活动 owner
    上覆盖。
  expected: 边沿 N 采到 io_req_valid=1 且无内部 flush 时，边沿后 io_allocated=1 并保存全部输入字段；同拍新请求不作为已发总线请求，最早在后续边沿用已保存项与寄存 pendingPtr 判定发起；后续有效输出阶段逐字段呈现原值：io_uncache_req_bits_*（robIdx/addr/vaddr/nc/memBackTypeMM）、wakeup/Out
    的 lqIdx 与 paddr、io_exception_bits_* 的 8 个保留位与元信息；无效阶段 payload 不比较。
  oracle: 独立请求输入记录 + 设计规格 FC-ALLOC（inferred，来源 UncacheEntry_1/UncacheEntry_1.sv 与 design__uncache-entry.md）；错误算法示例：字段漏存/位拼接错误、同拍直接发起或
    nc/mmio 双 1 接受会被逐字段比较拒绝。
  completion: MMIO 与 NC 各至少一条请求完成保存→发起→响应→wakeup→Out→异常全周期；每条字段在真实有效输出阶段逐字段比较并结清。
- id: S-ALLOC-OOD
  requirement: FC-ALLOC
  status: out-of-domain
  reason: 合法分配前提要求父级 FreeList 过滤当前 redirect 且不在活动 owner 上写新请求；同拍内部 flush 与活动 owner 新 req 属非法覆盖/非零气泡分配，由上层 LoadQueueUncache
    的分配与过滤验证承接，本 DUT 不承诺该协议。
  stimulus: 父级在活动 owner 上同拍送新 io_req_valid，或当前拍存在匹配 redirect/flush 同时送新请求，或 nc/mmio 同时为 1/同时为 0。
  expected: 不把这些输入当作合法分配协议：RTL 丢弃 flush 同拍新请求且不保证零气泡；nc/mmio 互斥由合法域保证；本 DUT 不据此声明功能通过。
  oracle: 设计规格 §3.2 责任边界与 FC-ALLOC 合法前提（inferred）；上层 LoadQueueUncache 验证承接。
  completion: 仅记录为合法域外边界与上层责任，不计入本 DUT planned 比较；若需覆盖须先取得上层可达性合同。
- id: S-ISSUE-NC
  requirement: FC-ISSUE
  status: active
  stimulus: 保存一条合法 NC 请求（io_req_bits_nc=1、mmio=0）后，将 io_rob_pendingPtr_* 设为任意不许可年龄（含较早/较晚/flag 不同），保持合法 io_uncache_req_ready
    并在背压后释放；观察 io_allocated 置位后的每个时钟上升沿。
  expected: NC 不等待 pendingPtr：保存边沿后的下一时钟沿进入发起阶段 s_req，在无 needFlush 时呈现 io_uncache_req_valid=1；io_mmioSelect 对 NC 恒为 0；不因 pendingPtr
    不许可而延迟。
  oracle: 独立事务阶段记录 + FC-ISSUE（inferred）；错误算法示例：对 NC 套用 pendingPtr 年龄门控会延迟或阻断请求，用不许可 pendingPtr 对照可区分。
  completion: 观察到 NC 保存后下一拍发起的真实 valid/握手相位与独立记录一致，且无额外等待周期。
- id: S-ISSUE-MMIO
  requirement: FC-ISSUE
  status: active
  stimulus: 保存合法 MMIO 请求（nc=0、mmio=1），在 s_idle 等待阶段通过 io_rob_pendingPtr_* 遍历 req.robIdx 相对 pendingPtr 的 older/equal/later、flag
    翻转与 former/latter 组合（含 159→160 回绕边界），并在事务中改变 io_rob_pendingPtr_* 观察一级寄存相位；覆盖复位后首沿先使用寄存值 0 再采样输入的相位。
  expected: 仅当寄存后的 pendingPtr_next_r（上一拍采样，复位值 0）按独立 RobPtr/isNotAfterSlot 年龄模型判定 req.robIdx 不晚于 pendingPtr 时，在对应时钟沿后进入 s_req
    并呈现 io_uncache_req_valid=1；不许可时保持 s_idle 且 io_uncache_req_valid=0；pendingPtr 输入变化当拍不生效，下一拍才使用新寄存值；MMIO 类型在进入非空闲后 io_mmioSelect
    为 1。
  oracle: 独立 160 项非 2 幂 ROB 环形年龄模型（候选判据源自 FC-ISSUE/FC-AGE，inferred，不是已确认合同）；错误算法示例：仅比较 value 相等或使用未寄存的当前拍 pendingPtr 会给出不同许可拍。
  completion: 每个年龄关系类（older/equal/later、同/异 flag、former/latter、回绕边界）与寄存相位均实际观察；许可拍与模型一致，不许可保持期内无 req valid；大空间抽样依据见 §4。
- id: S-MMIOSEL-LEVELS
  requirement: FC-MMIOSEL
  status: active
  stimulus: 分别完成合法 MMIO 与 NC 事务，覆盖空闲、已保存等待 ROB 的 s_idle、s_req、s_resp、s_wakeup、s_wait 各阶段（在可控背压处停留），逐拍观察 io_mmioSelect 与 io_uncache_req_valid/io_mmioWakeup_valid/io_ncWakeup_valid/io_mmioOut_valid/io_ncOut_valid。
  expected: io_mmioSelect 仅在锁存类型为 MMIO 且状态非空闲时为 1（s_req/s_resp/s_wakeup/s_wait），在 s_idle（含已保存等待 ROB）为 0；NC 事务全阶段恒 0；它不等价于
    io_uncache_req_valid、总线握手或 wakeup/Out valid（如 s_resp 期间可为 1 而无 req valid）。
  oracle: 独立阶段记录（由公开事务阶段推导，不读取 DUT 内部编码）+ FC-MMIOSEL（inferred）；错误算法示例：把 mmioSelect 当作 req_valid 或忽略 s_resp/s_wakeup/s_wait
    会在这些阶段产生差异。
  completion: MMIO 与 NC 各阶段至少一拍实际观察并比较 io_mmioSelect，覆盖非空闲无总线请求的组合与空闲态。
- id: S-REQ-HOLD
  requirement: FC-REQ
  status: active
  stimulus: 保存合法 MMIO/NC 请求并进入 s_req 后，在时钟上升沿对 io_uncache_req_ready 施加 0（短/长多拍）背压与释放；提供可区分 robIdx(flag/value/isFormer)、paddr、vaddr、mask、nc、memBackTypeMM，观察背压各拍与真实
    valid&ready 握手沿及握手后各拍。
  expected: 无 needFlush 时 io_uncache_req_valid=1，io_uncache_req_bits_* 输出锁存 robIdx、addr=paddr、vaddr、8 位 mask、nc、memBackTypeMM；ready=0
    各拍 valid 与全部 payload 保持；仅首个 valid&ready 上升沿握手一次并转入等待回包；握手后不再重复 io_uncache_req_valid，后续响应阶段正常完成；每事务请求握手次数恰好 1。
  oracle: 独立合法总线模型 + 输入请求记录（inferred）；错误算法示例：背压时撤销/改写 payload、把 ready=0 当握手、握手后重发请求均可在 valid/payload 与请求次数上区分；成对对照 ready 恒
    1 与延迟 ready。
  completion: 0/短/长背压至少各一次达到真实握手，逐拍 valid/payload 比较并核对恰好一次请求且无重复。
- id: S-REQ-CANCEL
  requirement: FC-REQ
  status: active
  stimulus: 在 s_req（io_uncache_req_valid=1）且 io_uncache_req_ready=0 与 ready=1 两种背压下，对保存的 req.robIdx 施加按年龄匹配的 redirect 使 needFlush=1；与不匹配
    redirect 成对对照；取消后提交新合法请求。
  expected: needFlush=1 同拍组合压制 io_uncache_req_valid=0，该上升沿 flush 释放 entry（io_allocated=0、io_mmioSelect=0），不产生总线握手；之后无旧 wakeup/Out/异常，entry
    可接受新合法请求并完成。
  oracle: 独立阶段/年龄模型 + FC-REQ/FC-FLUSH（inferred）；错误算法示例：needFlush 同拍仍拉高 valid 让总线握手、或取消后继续进入等待回包会在同拍 valid/allocated 与后续生命周期上区分。
  completion: ready=0 与 ready=1 两种边界均施加匹配 redirect，观察同拍 req_valid/allocated、无旧完成，并完成一次新请求发起。
- id: S-REQ-ID-OOD
  requirement: FC-REQ
  status: out-of-domain
  reason: uncache.req.id/cmd/data 已被上游裁剪且本 top 无导出端口；cmd/id/data 由父级 LoadQueueUncache/总线协议保证，本层不能伪造端口或声明已验证。
  stimulus: 尝试观察 uncache.req 的 id/cmd/data 字段。
  expected: 本 top 不导出该字段，不能在本层比较或声称验证；由父级 LoadQueueUncache 与总线协议验证承接。
  oracle: 设计规格 §3.5 OBS-REQ-ID 与 LoadQueueUncache.scala 写者/端口核对（inferred）。
  completion: 作为出域项保留，不计入本层通过范围。
- id: S-MASK-HALF
  requirement: FC-MASK
  status: active
  stimulus: 在合法请求进入 s_req 且 io_uncache_req_valid=1 时，令 paddr[3]=0 与 1 各覆盖 16 位 mask 的单 bit、多 bit、互补值与高低半区不同值（如 0x00FF/0xFF00/0x0F0F/0xF0F0
    及只置选中/未选 half 的 bit），并覆盖背压保持与真实握手沿；同时观察 io_uncache_req_bits_addr[3]。
  expected: io_uncache_req_bits_mask 在 paddr[3]=0 时为输入 mask[7:0]，paddr[3]=1 时为输入 mask[15:8]，8 位逐位相等且不扩宽；背压期间保持；真实握手沿一致；io_uncache_req_bits_addr[3]
    与锁存 paddr[3] 相等。
  oracle: 独立字节掩码 half 选择模型（按 paddr[3] 选 low/high 8 位，inferred）；错误算法示例：固定选半区、用错 paddr 位或位序反接会被高低半区不同值的逐位比较区分。
  completion: paddr[3]=0/1 × 单/多/互补位型 × 背压/握手均实际比较，逐位覆盖 8 个输出 mask 位与 addr[3]。
- id: S-ID-BIND
  requirement: FC-ID
  status: active
  stimulus: 在 req_valid=1 的活跃事务中（合法绑定在真实 uncache.req 握手当拍或之后、response 之前到达），以完整 7 位 mid=7'h1 且 sid 遍历 0~15 发送 io_uncache_idResp_*（Valid-only）；覆盖命中前后各拍、sid
    生命周期保持、writeback/flush/新请求清零点；并与不发送 idResp 对照。
  expected: 仅 req_valid=1 且 io_uncache_idResp_valid=1 且完整 7 位 mid==7'h1 时在边沿锁存 sid 并置 slaveAccept：命中当拍 io_slaveId_valid 仍为旧值，下一拍（无
    flush/新 req）io_slaveId_valid=1 且 io_slaveId_bits=sid；sid 0~15 各值保持至 writeback/flush/新请求；writeback/flush/新请求清 io_slaveId_valid=0，bits
    仅在 valid 时比较。
  oracle: 独立身份/路由记录（sid 来自输入，不从 DUT 返回值倒推；mid 完整 7 位比较，inferred）；错误算法示例：只比较 mid 低位、命中同拍提前置 valid、或释放后保留 slaveId_valid 会在命中相位与释放后比较中区分。
  completion: sid 0~15 每值至少绑定一次，核对下一拍 valid 与 bits、保持期及释放点（writeback/flush/新请求）；绑定与释放义务逐笔结清。
- id: S-ID-REJECT
  requirement: FC-ID
  status: active
  stimulus: 在 req_valid=1 与 req_valid=0 两种情况下，发送所有非 7'h1 的 7 位 mid 值（完整遍历其余 127 个值，显式包含仅低位相同的高位别名如 7'h11/7'h21/7'h41/7'h81
    与全 0/全 1）的 io_uncache_idResp_valid；之后再发送合法 mid==7'h1 作后续对照。
  expected: 凡完整 mid != 7'h1 或 req_valid=0，均不改变 slaveAccept/slaveId，不产生 io_slaveId_valid=1，且不改变事务状态；随后合法 mid==7'h1 仍可正常绑定；无效
    mid 不污染后续生命周期。
  oracle: 独立完整 7 位 mid 比较模型（inferred）；错误算法示例：只比较低 4 位或缺少 req_valid 门控会让 7'h11/7'h21 或空闲 idResp 错误绑定，本场景逐值反例可区分。
  completion: 127 个非 1 mid 值在 req_valid=1 与 0 下实际激励并比较 slaveId_valid/bits 不变性与后续合法绑定；高位别名全覆盖且无副作用。
- id: S-RESP-SAVE
  requirement: FC-RESP
  status: active
  stimulus: 对 MMIO 与 NC 事务，在真实 io_uncache_req_valid&ready 握手后的 s_resp 阶段，使 io_uncache_resp_valid=1 送一次合法 response：遍历 error/nderr
    四种组合（00/01/10/11）、64 位 data 高/低位模式与走 1 采样，覆盖响应延迟若干周期到达；随后观察 wakeup/Out/异常。
  expected: response 在 respAccept=0 的接受沿保存 64 位 data=io_uncache_resp_bits_data、nderr、error；无取消时进入 s_wakeup 并在后续有效输出呈现：Out/wakeup
    的 exceptionVec_5=nderr、_19=derr、消费后 exception 同映射，MMIO 数据在 io_mmioOut_valid 时由 io_mmioRawData_lqData 呈现，NC 数据在 io_ncOut_bits_data
    呈现；io_allocated 保持至消费释放；每事务最多接受一次响应。
  oracle: 独立响应记录（按输入端口 data/error/nderr 与合法接受边沿，inferred）；错误算法示例：错误位漏存/5 与 19 交换、data 位截断/高低位交换、延迟响应提前进入 wakeup 会被后续有效输出逐字段比较拒绝。
  completion: MMIO 与 NC 各覆盖四种错误组合与 data 模式、延迟响应；每个 response 后真实输出逐字段比较并结清至消费/异常。
- id: S-RESP-CANCEL
  requirement: FC-RESP
  status: active
  stimulus: 在真实 uncache.req 握手后的 s_resp 阶段先施加匹配 redirect 使 needFlush/needFlushReg 置位（分别覆盖 redirect 仍有效与已撤回的粘滞状态），再送唯一合法 response；覆盖
    response 到达同拍 needFlush 仍有效；与无取消 response 成对对照。
  expected: response 到达同拍若当前 needFlush=1 或寄存 needFlushReg=1，则 flush 回 s_idle、io_allocated=0，不产生 wakeup/Out；未取消对照正常进入 s_wakeup；取消后旧数据
    wakeup/Out 不出现，后续重用不泄漏旧完成。
  oracle: 独立阶段/取消模型 + 响应记录（inferred）；错误算法示例：取消挂起时忽略 response 继续进入 wakeup、或提前在 redirect 拍释放导致收旧数据，会在 io_allocated/wakeup/Out
    上区分。
  completion: 无取消、当前 needFlush、寄存 needFlushReg 三种情形各送一次合法 response，观察 allocated/wakeup/Out 与后续无旧完成；取消后可重用。
- id: S-RESP-OOD
  requirement: FC-RESP
  status: out-of-domain
  reason: response 仅在真实 uncache.req 握手后、当前等待回包时到达且最多一次，并按 sid 由父级路由到本 entry；重复响应、提前响应、无 sid 路由响应及 response ready/sid 路由不在本
    top 端口内，属总线/父级合法域外，不能作为合法协议通过证据。
  stimulus: 在未握手前或非 s_resp 阶段送 response，或同一事务重复送 response，或尝试观察 response ready/id 路由。
  expected: 不纳入本 DUT 合法协议验证；由父级 LoadQueueUncache/总线的 sid 路由与协议唯一性验证承接。
  oracle: 设计规格 §3.2、§3.5 OBS-RESP-ROUTE 与 FC-RESP 合法前提（inferred）；上层 LoadQueueUncache 验证承接。
  completion: 作为出域项保留，不计入本层通过范围。
- id: S-WAKE-SELECT
  requirement: FC-WAKE
  status: active
  stimulus: 对合法 MMIO 与 NC 事务分别经 response 进入 s_wakeup，对对应与非对应 io_mmioWakeup_ready/io_ncWakeup_ready 施加 0/1 背压与释放；设置可区分原请求 lqIdx(flag/value
    0~119)，逐拍观察 wakeup valid/bits 与匹配握手后 Out 首次有效拍。
  expected: 仅锁存类型匹配通道有效：MMIO 事务 io_mmioWakeup_valid=1、io_ncWakeup_valid=0；NC 反之；bits_flag/value 输出原请求 lqIdx；ready=0 时 valid/bits
    保持；对应 ready 握手在上升沿仅推进一次到 s_wait，随后才出现对应 Out；非匹配类型 ready 变化无副作用、类型错误通道恒 0。
  oracle: 独立类型模型 + 请求 lqIdx 记录（inferred）；错误算法示例：用错类型门控、两通道同时 valid、bits 错接 lqIdx、非匹配 ready 推进或提前出现 Out 均会产生可观察差异。
  completion: MMIO 与 NC 各覆盖对应/非对应 ready 背压与释放，观察 wakeup 握手一次与 Out 首次有效相位，lqIdx 逐字段比较。
- id: S-WAKE-CANCEL
  requirement: FC-WAKE
  status: active
  stimulus: 在 s_wakeup（对应 wakeup valid=1）且 ready=0/1 下，分别施加：①当前拍匹配 redirect 使 needFlush=1 而 needFlushReg=0（历史未取消）；②已在 s_resp
    登记 needFlushReg 的粘滞取消（可覆盖 redirect 撤回与保持）；并与无取消成对对照。
  expected: needFlushReg=1 时 wakeup valid 被屏蔽为 0，该沿转 flush 回 s_idle 且无后续 Out；仅当前 needFlush=1 且 needFlushReg=0 时同拍仍可出现 wakeup
    valid/握手，但该边沿因 flush 回 s_idle，不产生后续 Out/消费/异常；粘滞取消不因 redirect 撤回消失；io_allocated 清零并可重用。
  oracle: 独立取消相位模型（区分当前拍 needFlush 与寄存 needFlushReg 的可见性，inferred）；错误算法示例：用当前 needFlush 直接屏蔽 wakeup 或忽略粘滞取消让其进入 Out，会在同拍 valid/握手与后续
    Out 上区分。
  completion: needFlush-only、needFlushReg-only、redirect 撤回三种条件在 ready=0/1 下真实观察并比较 wakeup valid/握手、allocated 与后续无 Out；新事务可完成。
- id: S-OUT-DATA
  requirement: FC-OUT
  status: active
  stimulus: 对合法 MMIO 与 NC 事务经 wakeup 握手进入 s_wait，在对应 io_mmioOut_ready/io_ncOut_ready=0（短/长背压）与释放下消费，同时对非对应通道 ready 施加翻转；覆盖可区分
    data/error/paddr/lqIdx（lqIdx value 0~119 含 flag，error/nderr 四种组合，数据来自合法 response）。
  expected: 仅对应通道 Out valid=1：NC 时 io_ncOut_valid=1 且 io_ncOut_bits_data=响应 data、paddr=req_paddr、lqIdx、exceptionVec_5=nderr/_19=derr；MMIO
    时 io_mmioOut_valid=1 且 io_mmioOut_bits_debug_paddr=req_paddr、lqIdx、exceptionVec_5/19，且 io_mmioRawData_lqData=响应 data（仅在
    mmioOut_valid 有效时比较）；ready=0 时 valid 与全部有效 payload 保持；仅匹配类型 valid&ready 上升沿消费一次并释放：下一拍 io_allocated=0、io_slaveId_valid=0，并触发下一拍
    exception；非匹配通道 ready 不写回/不推进；无重复 Out/消费。
  oracle: 独立消费模型 + 输入请求/响应记录（inferred）；错误算法示例：MMIO 用错 paddr 字段、NC 漏报 data、错误位映射交换、非匹配 ready 提前消费或消费后仍输出 valid 均可观测区分。
  completion: 两种类型、短/长背压与非匹配 ready 均真实观察；每个消费沿逐字段比较 payload，核对恰好一次写回与释放、下一拍异常触发且无二次消费。
- id: S-OUT-CANCEL
  requirement: FC-OUT
  status: active
  stimulus: 在 s_wait（对应 Out valid=1）施加匹配 redirect 使 needFlush=1，分别与对应 ready=0 和 ready=1 同拍；并与无 redirect 的消费成对对照；覆盖 MMIO/NC
    两类型。
  expected: 当前拍 needFlush 不直接屏蔽 Out.valid（valid 仍按 s_wait & 类型）；ready=0 时该沿转 flush 释放 io_allocated=0、无消费且下一拍 io_exception_valid
    不因旧事务产生；ready=1 与 redirect 同拍仍算一次写回/消费，下一拍 io_exception_valid=1 报告该事务元信息且 io_allocated=0；对照无 redirect 写回后果一致；无二次消费。
  oracle: 独立取消/消费记录（inferred）；错误算法示例：用当前 needFlush 屏蔽 Out.valid、ready=1 同拍丢弃消费导致缺 exception、或 ready=0 时错误产生 exception，均被成对控制区分。
  completion: 两类型 × ready=0/1 × redirect/no-redirect 组合真实观察并比较 Out valid、释放与下一拍 exception 后结清。
- id: S-EXCEPTION-PAYLOAD
  requirement: FC-EXCEPTION
  status: active
  stimulus: 对每次合法消费（writeback）的下一拍观察 io_exception_valid 与全部 io_exception_bits_*：覆盖 error/nderr 四种组合（含 00 无错误）、8 个保留输入异常位（23/21/15/13/7/6/4/3）全
    0/全 1/逐 bit 单翻转及成对模式、robIdx(flag/value/isFormer)、fullva 64b、gpaddr 64b、isHyper、isForVSnonLeafPTE 可区分值；覆盖单次消费后无新消费的下一拍
    valid 撤回与连续两次消费。
  expected: 每次有效写回沿后恰好一拍 io_exception_valid=1（RegNext(writeback)），下一拍无新消费时返回 0；payload 在写回沿寄存：8 个输入异常位逐位原值透传（23/21/15/13/7/6/4/3），响应错误映射
    exceptionVec_19=derr、exceptionVec_5=nderr，robIdx/fullva/gpaddr/isHyper/isForVSnonLeafPTE 与原请求逐字段相等；无错误 00 也报告；lqIdx 不在本输出不比较；复位后首拍异常输出见
    FC-RESET-EXC。
  oracle: 独立异常记录（输入请求元信息 + 响应错误 + 写回边沿记录，inferred）；错误算法示例：按 error 门控 valid、用响应错误覆盖原异常位、5/19 交换、漏报或延迟两拍均与预期不同；单个保留位翻转可定位错接。
  completion: 四种 error 组合与 8 个保留位/元信息各 bit 均实际消费并比较下一拍 payload；覆盖 valid 单周期撤回与连续消费；每次消费结清。
- id: S-EXC-PARENT-OOD
  requirement: FC-EXCEPTION
  status: out-of-domain
  reason: 8 个保留输入异常位的合法来源、父级普通异常入队过滤、ROB 提交与异常汇聚由上层 LoadQueueUncache/ROB 负责；本层只做接口级异常元信息透传观察，不声称父级异常入队合法。
  stimulus: 上游向 io_req_bits_uop_exceptionVec_* 送非零保留位并期望父级异常汇聚行为。
  expected: 本 DUT 仅按接口级透传比较；父级异常过滤、汇聚与提交不在本层证明范围，由 LoadQueueUncache/上层验证承接。
  oracle: 设计规格 §3.2 责任边界与 §8.3 异常元信息边界（inferred）。
  completion: 作为出域项保留，不计入本层通过范围。
- id: S-FLUSH-EARLY
  requirement: FC-FLUSH
  status: active
  stimulus: ①请求已保存但尚未发起（s_idle 等待 ROB，含 MMIO 等待与 NC 已保存）时对匹配 robIdx 施加 redirect；②在 s_req（io_uncache_req_ready=0/1）时施加匹配 redirect；覆盖
    redirect 持续 1 拍/多拍与随后提交新合法请求，并配无 redirect 对照。
  expected: 匹配 needFlush 在 s_idle/wait ROB 与 s_req 阶段立即 flush 释放：io_allocated=0、io_mmioSelect=0、io_uncache_req_valid=0（s_req
    同拍压制），不产生总线握手；取消后无旧 wakeup/Out/异常且 entry 可接受并完成新事务；redirect 持续或撤回不影响已释放状态。
  oracle: 独立阶段/取消记录（inferred）；错误算法示例：s_idle 不释放、s_req 同拍仍发总线握手、取消后仍进入等待回包或误产生旧输出会被观察区分。
  completion: s_idle 与 s_req(ready=0/1) 下匹配 redirect 各至少一次，核对同拍与下一拍 allocated/req_valid 及无旧完成，并完成一次新事务。
- id: S-FLUSH-RESP-STICKY
  requirement: FC-FLUSH
  status: active
  stimulus: 在真实 uncache.req 握手后的 s_resp 等待回包阶段施加匹配 redirect 使 needFlushReg 置位，随后撤回 redirect 并保持等待；再送唯一合法 response；与无取消 response
    成对对照。
  expected: s_resp 中 redirect 只锁存 needFlushReg=1，不提前 flush 释放（io_allocated 保持 1）；撤回 redirect 后 needFlushReg 仍粘滞（io_allocated
    仍 1）；response 到达同拍触发 flush 回 s_idle、io_allocated=0、io_slaveId_valid=0 且不产生 wakeup/Out；无取消对照正常进入 wakeup；取消后可重用。
  oracle: 独立阶段/取消记录（inferred）；错误算法示例：redirect 当拍提前释放、撤回后遗忘取消、或 response 时仍进入 wakeup，会在 allocated、wakeup/Out 与后续重用上区分。
  completion: 取消-撤回-回包与无取消对照各执行一次，逐拍核对 allocated/req_valid/wakeup/Out；响应到达后无旧完成并结清。
- id: S-FLUSH-WAKE-OUT
  requirement: FC-FLUSH
  status: active
  stimulus: 在 s_wakeup（wakeup ready=0/1）与 s_wait（Out ready=0/1）分别施加匹配 redirect，覆盖响应后取消（needFlushReg 或当前 needFlush）与无取消对照；覆盖同拍
    wakeup 握手/消费边界及取消后新事务重用。
  expected: s_wakeup 取消后转 idle 且无后续 Out（needFlushReg 屏蔽 valid；当前 needFlush 同拍可仍有 wakeup 握手但该沿 flush）；s_wait 取消或写回转 idle 释放：ready=0
    时无消费、下一拍 exception 不因旧事务产生；ready=1 且 redirect 同拍仍消费并产生下一拍 exception；取消后旧事务无其他完成且 entry 可重用，io_slaveId_valid 清零。
  oracle: 独立阶段/消费/取消记录（inferred）；错误算法示例：wakeup 取消后仍出 Out、s_wait ready=0 仍产生 exception、或同拍消费 exception 丢失，均可由成对控制区分。
  completion: s_wakeup 与 s_wait 的 ready=0/1、取消/对照组合均真实观察并比较 valid/握手/allocated/下一拍 exception，随后新事务完成。
- id: S-AGE-CANCEL
  requirement: FC-AGE
  status: active
  stimulus: 对保存的 req.robIdx 与 redirect.robIdx 构造年龄关系：同 flag 下较新/较老/相等 value、不同 flag 跨环（含 159→160 回绕边界）、value 相等时 level=0/1
    与 isFormer/latter 组合（覆盖 flushAfter/flushSelf 语义），每组配匹配（应取消）与不匹配/较老（应幸存）redirect 成对对照；redirect 可施加于多个事务阶段。
  expected: needFlush 按独立 ROB slot 年龄模型（FC-AGE 候选判据：req_valid & redirect_valid & [level & 同 flag/同 value/同 isFormer | flag
    异或 (req.value > redirect.value) | 同 flag/同 value & !req.isFormer & redirect.isFormer]）计算；匹配 redirect 按阶段取消，较老/无效/不匹配 redirect
    不取消当前 owner，事务完整完成至 wakeup/Out/exception；redirect 与 req 同拍时按 req_valid 旧值不取消新保存请求。
  oracle: 独立 160 项非 2 幂 ROB 环形年龄模型（former/latter/flag/level 语义来源 FC-AGE，inferred，不是已确认合同）；错误算法示例：只用 value 相等、忽略 flag 或 isFormer/level
    方向、把较老 redirect 当作匹配，会在取消/幸存对照上产生差异；成对控制交换操作数两侧。
  completion: 覆盖全部年龄关系类与 level/former/latter 组合；每对匹配/不匹配均实际观察取消或幸存，幸存事务完成全生命周期。
- id: S-AGE-ISSUE
  requirement: FC-AGE
  status: active
  stimulus: 对保存的 MMIO req.robIdx 与 io_rob_pendingPtr_* 构造 older/equal/later、同/异 flag、同 value 时 former/latter 组合、ROB 159→160
    回绕边界，并在一级寄存后的 pendingPtr 改变时观察许可拍相位；配不许可与许可成对控制。
  expected: MMIO 发起许可按独立 ROB 年龄模型的不晚于寄存 pendingPtr 判据（FC-AGE 候选：req_nc=0 时 flag 异或 (req.value < pending.value) 或同 flag/value
    & (req.isFormer & !pending.isFormer 或 req.isFormer==pending.isFormer)）判定；许可时进入 s_req 并在下一拍呈现 io_uncache_req_valid；不许可时保持
    s_idle 无请求；待许可拍与模型一致，不把数值相等当作唯一许可。
  oracle: 独立 160 项非 2 幂 ROB 环形年龄模型（inferred）；错误算法示例：只比较 value 相等或忽略 flag/isFormer 会在边界类给出不同许可拍。
  completion: 年龄关系与 flag/former/latter/回绕边界类均在真实有效输出上比较首次 valid 拍；许可与不许可两侧均有观察。
- id: S-REUSE-CYCLE
  requirement: FC-REUSE
  status: active
  stimulus: 在同一 entry 上依次执行：①正常消费释放后的新请求；②取消释放（提前/s_resp 粘滞/等待消费）后的新请求；③MMIO↔NC 交替；④连续多轮；每轮使用不同 sid（覆盖 0/15 等）、不同 error/nderr
    组合、不同 64 位 data、不同 robIdx/lqIdx 与异常元信息及取消历史，观察每轮完整生命周期公开输出与旧事务回执。
  expected: 新请求仅在自身合法绑定后产生 io_slaveId_valid/sid，旧 slaveId_valid 从 0 重新开始、旧 sid 不泄漏；新请求清 nderr/derr（新响应接受前有效错误输出为 0）；新响应覆盖
    uncacheData；旧异常不因新事务重复（仅新消费产生下一拍 exception）；取消/旧 pendingPtr 历史不污染新事务，新事务按自身类型与许可条件完成；每轮按身份与字段完整比较并结清，不以旧值残留作为新值证据。
  oracle: 独立逐轮生命周期账本（记录每轮请求字段、绑定 sid、响应 data/error、消费与异常；不读取 DUT 残留；inferred）；错误算法示例：重用未清 slaveAccept/error、旧 data 残留或旧取消粘滞会在新事务有效输出与旧值对比中暴露。
  completion: 正常/取消/类型交替/多轮每类至少一轮完整执行并逐字段比较；每轮释放后核对 io_allocated=0 与旧输出不泄漏，最后结清无未偿还义务。
- id: S-IDLE-STABLE
  requirement: FC-IDLE
  status: active
  stimulus: entry 空闲（io_allocated=0）保持多拍，期间翻转 io_req_*/io_uncache_idResp_*/io_uncache_resp_*/io_redirect_* 的 payload 而各 valid
    保持 0；在保持阶段（等待 ROB/s_req/s_resp/s_wakeup/s_wait/背压）翻转非选择通道 ready（MMIO 时 io_ncWakeup_ready/io_ncOut_ready，NC 时 io_mmioWakeup_ready/io_mmioOut_ready）与禁用输入
    payload；再与有效输入成对对照。
  expected: 空闲时所有事务输出 valid 保持 0（io_allocated、io_mmioSelect、io_slaveId_valid、各 wakeup/Out/req valid、io_exception_valid 在非合法一拍异常期）；禁用
    payload 任意变化不改变状态或输出；非选择通道 ready 不触发握手/写回/推进；有效输入对照确认检查能区分（有效时对应输出按预期出现）。
  oracle: 独立空闲/无副作用记录（inferred）；错误算法示例：禁用 payload 泄漏进输出/状态、非选择 ready 产生写回或推进、空闲仍 latent valid，会在翻转前后对比及有效对照中暴露。
  completion: 空闲多拍与各保持阶段禁用输入翻转前后状态/输出快照完整比较；非选择 ready 不推进；有效输入对照产生可观测变化，避免恒零假阳性。
```
