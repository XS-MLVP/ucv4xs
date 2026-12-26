
# UncacheEntry 静态候选审查

## 范围与依据

本阶段按 `UTProject(action="inspect")` 的盘点结果逐文件审阅两份真实 RTL 输入：`UncacheEntry/UncacheEntry.sv`（sha256 `93ca5e7b3da58b6a5b73c70a6f6784268f65720cfb126e6db9d187a72adc7752`）与 `UncacheEntry/LoadQueueUncache.scala`（sha256 `294474a8488200c1027dcae1e7098dbc23163d7c03ccfcc2e6e61a07a7cfbd1f`）。对照 `ut_project/docs/spec/design/UncacheEntry.md` 的控制、状态、位宽、时序与观察精度要求，并按 `observation-precision` Skill 做三向核对（规格语义、源码读写者、实际导出端口）。本次资料模式为 `derive`，无独立设计规格，所有设计要求依据仍为 `inferred`；本文件在静态审阅基础上，对每个候选做动态复核结论登记。

动态复核使用的当前有效全量运行为 `results/20261226T062846Z-f7e54754`（`full_selection=true`，seed 319755，构建 `e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28`，59 个用例全部 PASS：33 个功能/场景节点、16 个随机节点与 10 个设施自检；无 FAIL/ERROR/XPASS/SKIP/UNCERTAIN）。该运行的清单与 `cases.json` 已核对与当前输入一致；相对早期全量 `results/20261226T060419Z-2e30a491` 新增 7 个同指针 level=1/level=0 redirect 定向节点与 16 个随机节点，构建身份未变。

## 逐源审阅

### UncacheEntry/UncacheEntry.sv

已逐项阅读模块头（46–142）、内部信号与组合逻辑（144–237）、异步复位时序块（238–298）、无复位时序块（299–353）和输出赋值（440–490）。

- **复位与时序**：异步复位块只清 `req_valid`、`slaveAccept`、`uncacheState`、`nderr`、`derr`、`respAccept`、`needFlushReg`、`pendingPtr_next_r_*`（239–249）。第二时序块无复位，`req_*`、`slaveId`、`uncacheData`、异常元信息与 `io_exception_valid_REG` 均无复位初值（299–353）；`io_exception_valid_REG` 每拍采样 `writeback`（333），复位期间需要时钟沿（此时状态 idle、`writeback=0`）才会清零。已记录为候选 S-UNCACHE-SV-5；现有活动场景均在 `exception.valid=0` 时施加复位，未覆盖 writeback 后未跨时钟沿的短复位脉冲。
- **请求保存与释放优先级**：`req_valid`（252）与 `slaveAccept`（253）在 `flush` 时清零，`io_req_valid` 时置位/清零，`slaveAck` 的表达式项优先于 `writeback`；但 `flush` 在 s_wait 取 `needFlush|writeback`（207–210），故 writeback 时 `flush=1` 使 `~flush`/`~_GEN_0` 优先清零 `req_valid/slaveAccept` 且 `slaveId` 不更新（252–253、327–330），状态在 s_wait 分支回 idle（281–282）。已据此修正候选 S-UNCACHE-SV-4 的分析；当前全量 run 的 S-ID-PRIORITY-WB 原生 PASS 比较已实际推翻“req_valid 保持且 slaveAccept 置 1”的原静态假设，但因 FC-ID/FC-FLUSH 依据为 inferred、缺少设计负责人确认的独立规格及同拍 idResp 协议合同，S-UNCACHE-SV-4 按 `unconfirmed` 保留并写明下一实验。
- **状态机**：`s_idle/s_req/s_resp/s_wakeup/s_wait` 编码 0–4（200–205）；s_idle 需要 `req_valid & ~needFlush` 且 NC 或 MMIO 年龄谓词成立（254–264），s_req 在 `ready & valid` 握手（265–270），s_resp 在 `resp_valid` 时按 `needFlush|needFlushReg` 决定 flush 或 wakeup（271–274），s_wakeup 按 `needFlush|needFlushReg` 或 wakeup valid 转移（275–280），s_wait 按 `needFlush|writeback` 回 idle（281–282）。`flush` 组合按状态分别取 `needFlush`、`resp_valid&(needFlush|needFlushReg)`、`needFlush|needFlushReg`、`needFlush|writeback`（207–210），与源 `LoadQueueUncache.scala` 98–171、182 的 `when` 优先级静态一致。
- **取消谓词**：`needFlush`（187–194）把 `io_redirect_bits_level` 与 ROB 指针相等/former 条件混在 `|` 中，并且第二项采用未加括号的 `flag ^ rflag ^ (value > rvalue)`；`isNotAfterSlot` 展开（258–262）同样混合 `^`、`<`、`==` 与 `&`。由于缺少 `HasCircularQueuePtrHelper`、`RobPtr`、`Redirect` 定义，无法仅凭源码断定语义正确；当前全量新增 7 个同指针 level=1 命中与 level=0/较老不命中边界定向测试，已动态核对 RTL 展开式的可判定边界（PASS），但跨环/former-latter/半环年龄语义仍缺定义，S-UNCACHE-SV-1 与 S-UNCACHE-SV-2 保持 `unconfirmed`。
- **总线请求与数据通道**：`io_uncache_req_valid` 为 `s_req & ~needFlush`（211），mask 按 `req_paddr[3]` 选 `req_mask[15:8]` 或 `[7:0]`（470）；`writeback` 用 `req_nc` 在 ncOut/mmioOut fire 间选择（178–179），而 `io_mmioSelect` 使用 `(|uncacheState) & req_mmio`（441）。`io_ncOut_valid_0`/`io_mmioOut_valid_0` 分别按 `req_nc`/`~req_nc` 与 s_wait 生成（213–214），wakeup 分别按 `req_nc` 与 `req_mmio` 且仅受 `~needFlushReg` 门控（215–217）。若合法输入中 `req_nc` 与 `req_mmio` 同时为 1，会出现两路 wakeup 同时有效、`mmioSelect=1` 但 Out/writeback 走 NC 分支的混合行为；现有活动场景均使用互斥类型，缺少 producer 互斥合同，保留 S-UNCACHE-SV-3（`unconfirmed`）。
- **取消可见性**：s_wakeup 中 `needFlush` 不屏蔽当拍 wakeup valid（216–217、275–280），同拍 flush 回 idle（候选 S-UNCACHE-SV-6，`unconfirmed`）；s_wait 中 Out valid 不按 `needFlush` 屏蔽（213–214），needFlush 且 ready=0 时下一拍状态回 idle 并撤 valid（候选 S-UNCACHE-SV-7，`unconfirmed`）。
- **响应、异常与宽度**：响应捕获条件 `_GEN_8 = resp_valid & ~respAccept`（212），与 `respAccept` 清零/置位（285–286）静态对应源 197–207；响应数据/错误在响应沿写入（283–284、331–332），异常元信息与 bit5/bit19 在 `writeback` 沿锁存（333–352）。输入异常只导出 8 位（62–69），输出异常导出 10 位（125–134），bit5=nderr、bit19=derr（350–351、448–449、458–459、481、476），其与 `LduCfg.selectByFu`/ExceptionNO 的完整性未证明（见观察精度与 S-LOADQUEUE-3）。`slaveId` 无复位（172、327–330），有效位为 0 时 bits 不作比较；晚到/重复 mid=0 idResp 对已绑定 slaveId 的覆盖保留 S-UNCACHE-SV-8（`unconfirmed`）。

### UncacheEntry/LoadQueueUncache.scala

已阅读 `UncacheEntry` 类（34–275）及父级 `LoadQueueUncache`（277–630），重点核对生成 top 对应的控制/状态/时序以及父子接线对合法输入域的影响。

- **与生成 RTL 对应的控制**：`req_valid/slaveAccept/slaveId`（67–70、97–114）、状态机（125–171）、`uncache.req`（181–192）、`respAccept`（197–207）、输出与异常（209–249）逐项与 `UncacheEntry.sv` 展开式静态一致；源码 `XSError(!flush && io.req.valid && req_valid, ...)`（114）未保留在生成 top，重复写活动 entry 仍是父级 FreeList 承接的非法输入。
- **父级入队过滤**：`s2_enqueue` 仅要求 `s2_req(w).mmio || s2_req(w).nc`（365），没有强制二者互斥；该逻辑属父级入口过滤，不在本 top 接口范围，S-LOADQUEUE-1 按 `out-of-domain` 承接至父级与 producer 合同，而双 1 到达 entry 端口后的行为仍由 S-UNCACHE-SV-3 保留 `unconfirmed`。
- **父级路由与握手**：idResp 按 `mid == entryIndex` 门控（434–436），resp 按 `slaveId.valid && slaveId.bits == resp.bits.id` 路由（439–441）；entry 的 `req.id` 为常量 `entryIndex.U`（189），生成 top 已裁剪该端口，对 entry0 结构上为 0。父级 wakeup 用 `arbiter` 汇聚并置本地 `mmioWakeup.ready/ncWakeup.ready := true.B`（456–466），但 `arbiter` 实现不在输入中，entry top 又删除了 wakeup.ready 端口并在 s_wakeup 只用 valid 推进（RTL 216–217、275–280），故 entry0 的 wakeup 是否恒被接收尚未由消费者合同证明（S-LOADQUEUE-2 按 `out-of-domain` 承接至父级 arbiter）。
- **父级异常汇聚**：`exceptionEntry` 用 `ParallelPriorityMux` 取异常，`exceptionVec` 经 `selectByFu(LduCfg)`（468–473）；`LduCfg` 与 ExceptionNO 定义缺失，无法确认 entry 导出的 8 位输入/10 位输出覆盖父级实际选位，S-LOADQUEUE-3 保留 `unconfirmed`。
- **父级 bypass/rollback 边界**：`ncMatch/mmioMatch` 按 `lqIdx` 匹配并驱动 entry 的 `ncOut.ready/mmioOut.ready`（492–550），`rollback` 检测在 576–606。它们属于父级责任，不在本 top 端口验证范围；仅用于确认 entry 的 `writeback`、Out 与 wakeup 的合法 ready/触发来源。

## 观察精度与未证明义务

三向核对结果（沿用设计规格 OBS ID，并补充本阶段发现的边界项）：

| id | 字段/行为 | 内部语义宽度或源码位置 | 实际导出端口 | 消费者需要 | 判断 | 关闭条件与残余 |
|---|---|---|---|---|---|---|
| OBS-REQ-ID | `uncache.req.bits.id` | `entryIndex.U`，scala 189 | 无（top 已删） | 父级总线请求 id，entry0 恒 0 | 已证明（常量裁剪） | 结构证据；不得伪造端口 |
| OBS-FLUSH | 内部 `flush` 组合信号 | scala 42、174；RTL 146、207–210 | 无导出 | 父级不消费 | 已关闭（无消费者） | 只能通过 allocated/state 派生输出和下一拍状态间接核对 |
| OBS-MMIO-DATA | `mmioOut.bits.data` | scala 232；RTL 453 | `io_mmioRawData_lqData` | 父级 bypass 的 `lqData` | 已证明（同源 uncacheData） | 注意 RTL 在 NC 时也驱动该端口，但无 mmioOut.valid 时不应消费 |
| OBS-MMIO-PADDR | `mmioOut.bits.debug.paddr` | scala 235；RTL 452 | `io_mmioOut_bits_debug_paddr` | 父级 bypass | 已证明 | 无 |
| OBS-MMIO-RAW-META | `mmioRawData.{uop,addrOffset}` | scala 238–239 | 无（top 只导出 lqData） | 父级 `matchedAddrOffset`（530）当前未再消费 | 当前消费者未使用→关闭 | 若后续新增消费者需重新导出并复核 |
| OBS-OUT-UOP | ncOut/mmioOut 完整 uop | LqWriteBundle | 仅 exceptionVec_5/19、lqIdx、paddr、data 子集 | 父级 bypass 使用字段齐全 | 已证明（消费者字段齐全） | 其他元信息经 exception 端口核对 |
| OBS-EXC-VEC | 异常向量子集 | 输入 8 位、输出 10 位，RTL 62–69、125–134、350–351、473–490 | 导出端口如模块头 | 父级 `selectByFu(LduCfg)` 与 ExceptionNO 编号 | 未证明（缺 LduCfg/ExceptionNO） | 取得定义并核对选位；缺位需记录导出缺口（候选 S-LOADQUEUE-3） |
| OBS-ROB-AGE | needFlush/isNotAfterSlot 年龄谓词 | scala 89、126–129；RTL 183–194、258–262 | 输入端口可见，谓词不导出 | 上游 RobPtr/Redirect 合同 | 未证明（缺 HasCircularQueuePtrHelper/RobPtr/Redirect） | 取得定义并复核展开式；当前只能按 RTL 展开式做定向样本（候选 S-UNCACHE-SV-1/2） |
| OBS-PAYLOAD-INVALID | 无复位 req 字段、slaveId、uncacheData、异常元信息 | RTL 148–170、172、174、219–235、299–353 | 各输出端口但无对应 valid 时 | 无（消费者仅在 valid 拍采样） | 已关闭（无效拍不比较） | 比较器不得在无效拍比较或用旧值补零 |
| OBS-WAKE-READY | wakeup ready/背压 | scala 55、59、456–466；RTL 无 wakeup.ready 端口 | 无 | 父级 arbiter 汇聚 | 未证明（缺 arbiter 实现） | 检查父级 `arbiter` 是否对每个 entry 恒置 ready=true；否则 entry0 仅按 valid 推进可能丢失 wakeup（候选 S-LOADQUEUE-2） |
| OBS-MASK-HALF | `req_mask[15:0]`→mask[7:0] | scala 188；RTL 470 | `io_uncache_req_bits_mask` | 总线 8 位字节 mask | 功能点；总线合同待确认 | 用 paddr[3]=0/1 两个合法样本覆盖两半 |
| OBS-MMIOBUSY | `rob.mmioBusy` | scala 176 DontCare | 无 | 父级用 mmioSelect 重算（scala 484） | 已证明（本层不驱动） | 不能把 top 未导出当作遗漏 |
| OBS-EXC-RESET | `io_exception_valid_REG` 复位 | RTL 333、239–250、423–434 | `io_exception_valid` | 复位后不应报告旧异常 | 未证明（该寄存器不在异步复位块） | 用复位脉冲/时钟沿组合动态核对（候选 S-UNCACHE-SV-5） |
| OBS-PENDING-REG | `pendingPtr_next_r` 一级寄存与复位 | scala 125；RTL 197–199、247–249、288–296 | 内部寄存器 | MMIO 发起年龄谓词 | 未证明（缺 GatedRegNext 定义） | 取得 GatedRegNext 定义，确认“仅变化时更新+异步复位 0”与延迟一拍语义一致 |
| OBS-SLAVEID-RESET | `slaveId` 无复位 | scala 70；RTL 172、327–330 | `io_slaveId_bits`（valid=0 时） | 父级只在 slaveId.valid 时使用 | 已关闭（无效拍不比较） | 复核比较器只对 valid 拍采样 |
| OBS-NC-MMIO-MUTEX | `req.nc`/`req.mmio` 互斥 | scala 365 只检查 `mmio || nc`；RTL 213–217、441、178–179 | 输入端口与两路输出 | 父级/上层合法输入合同 | 未证明（缺 producer 合同） | 确认同时为 1 是否合法；若合法需按双通道语义复核（候选 S-LOADQUEUE-1、S-UNCACHE-SV-3） |

## 静态候选与动态复核

```yaml
kind: static_review
dut: UncacheEntry
sources:
  - path: UncacheEntry/UncacheEntry.sv
    review: 已逐项审阅模块头端口、异步复位块、无复位时序块、状态机、needFlush/isNotAfterSlot 展开式、总线请求/响应/消费/异常输出与位宽；逐候选动态复核状态见 candidates，当前全量 run 为 results/20261226T062846Z-f7e54754。
  - path: UncacheEntry/LoadQueueUncache.scala
    review: 已逐项审阅 UncacheEntry 类控制/状态/时序及其生成对应关系，并核对父级 LoadQueueUncache 的入队、idResp/resp 路由、wakeup 汇聚、异常汇聚与 bypass/rollback 边界；父级专属候选按承接边界处置，见 candidates。
candidates:
  - id: S-UNCACHE-SV-1
    source: UncacheEntry/UncacheEntry.sv
    line: 187
    hypothesis: needFlush 展开式（187-194）中 io_redirect_bits_level 只门控同指针同 isFormer 项，而不同指针/former 项使用未加括号的 flag ^ rflag ^ (value > rvalue)，可能对部分 level/flag/value/isFormer 组合错误判定取消（漏取消或误取消）。
    status: unconfirmed
    evidence: "合法触发: req_valid=1 且 redirect.valid=1，覆盖 level=0/1、同 flag 下 value 大于/等于/小于、跨 flag、同指针但 isFormer 不同等边界。复核结论: 当前全量 results/20261226T062846Z-f7e54754（59/59 PASS）新增 test_alloc_flush_req/test_req_cancel/test_resp_cancel/test_wake_cancel/test_out_cancel/test_flush_miss_older 等同指针 level=1 命中与 level=0/req 更老不命中定向节点，均在 req_valid=1 时触发或验证 needFlush 边界并通过独立历史比较 PASS；但跨环 flag、former/latter 组合与半环年龄语义仍无独立定义。缺失证据: HasCircularQueuePtrHelper/RobPtr/Redirect 定义与独立年龄规则（本 top 全部需求依据为 inferred）。下一实验: 取得定义后按 level/flag/value/isFormer 全边界构造在途请求并施加 redirect，逐拍比较 allocated/uncache.req.valid/wakeup/Out/exception 与独立年龄规则。"
  - id: S-UNCACHE-SV-2
    source: UncacheEntry/UncacheEntry.sv
    line: 258
    hypothesis: MMIO 发起谓词 isNotAfterSlot 展开式（258-262）混合 ^、<、==、& 且对跨 flag/相等 value 使用前/后位组合，可能在某些合法 robIdx/pendingPtr 边界提前发起或永不发起。
    status: unconfirmed
    evidence: "合法触发: 保存 MMIO 请求（nc=0,mmio=1）后，保持 io_rob_pendingPtr 与 req.robIdx 在相同/不同 flag、value 相等/大小、isFormer 四种组合下运行多个周期。复核结论: 当前全量 results/20261226T062846Z-f7e54754（59/59 PASS）中活动场景 S-ISSUE-MMIO-EQ（tests/test_case_templates.py::test_issue_mmio_eq）仍只覆盖相等指针且 isFormer=0/0 及一级寄存延迟；S-ISSUE-MMIO-AGE 在验证规格中为 deferred/gap，未覆盖跨 flag、former/latter 与不等 value 边界。缺失证据: HasCircularQueuePtrHelper 的 isNotAfterSlot 与 GatedRegNext 定义及独立年龄规则。下一实验: 取得定义后逐组合观察 uncache.req.valid 首次出现拍与 pendingPtr 一级寄存快照，对照独立年龄规则；若长期不发起，确认 pendingPtr 是否持续满足独立规则。"
  - id: S-UNCACHE-SV-3
    source: UncacheEntry/UncacheEntry.sv
    line: 213
    hypothesis: 当 req_nc=1 且 req_mmio=1 时，s_wakeup 同时输出 ncWakeup 与 mmioWakeup（216-217），s_wait 只输出 ncOut（213-214）而 io_mmioSelect=1（441）且 writeback 按 req_nc 选择（178-179），可能导致双 wakeup 与通道选择不一致。
    status: unconfirmed
    evidence: "合法触发: 若上层允许 nc 与 mmio 同时为 1 的请求（父级入队条件只要求 mmio || nc，scala 365），送入该请求并完成响应。复核结论: 当前全量 run results/20261226T062846Z-f7e54754 的全部活动场景均使用互斥类型（_req: nc=1,mmio=0；_mmio_req: nc=0,mmio=1），没有 nc=mmio=1 激励；设计规格注明互斥为命名语义推断且缺少 producer 合同。缺失证据: 上层 producer 对 nc/mmio 互斥的合同及双 1 是否合法。下一实验: 取得合同后送入 nc=mmio=1 的请求，观察两路 wakeup 是否同拍有效、mmioSelect 与 Out/writeback 通道、exception 报告；若合同禁止则记录为端口防御输入并在合法域测试中排除。"
  - id: S-UNCACHE-SV-4
    source: UncacheEntry/UncacheEntry.sv
    line: 252
    hypothesis: 同拍 slaveAck（req_valid && idResp.valid && mid==0）与 s_wait writeback 时，表达式项 slaveAck 高于 writeback，原静态假设认为 req_valid 可能保持且 slaveAccept 置 1；但 writeback 同时置 flush（207-210、281-282）使 ~flush 优先清零 req_valid 与 slaveAccept 且不更新 slaveId（252-253、327-330），需动态区分。
    status: unconfirmed
    evidence: "合法刺激: 活动场景 S-ID-PRIORITY-WB 在请求已绑定 slaveId=0x4 并进入 s_wait 后，于同一上升沿驱动 io_ncOut_ready=1（形成 writeback 握手）与 io_uncache_idResp_valid=1、bits_mid=7'h00、bits_sid=0xE，同时 io_req_valid=0、redirect.valid=0；用例先断言同拍输入 io_ncOut_valid=1、io_ncOut_ready=1、io_uncache_idResp_valid=1、mid=0。现有运行观察: 当前全量 run results/20261226T062846Z-f7e54754 的节点 tests/test_case_templates.py::test_id_priority_wb call 阶段 PASS，M-ID-PRIORITY-WB 原生比较得到 io_allocated=0、io_slaveId_valid=0、io_uncache_req_valid=0、nc/mmio wakeup 与 Out 均 0、io_mmioSelect=0、io_exception_valid=1，下一拍 io_exception_valid=0，随后 finish 检查空闲输出全 0；该实际比较已推翻原静态假设“slaveAck 表达式项使 req_valid 保持且 slaveAccept 置 1/更新 slaveId”，显示 writeback 触发的 flush 优先清零。当前全量另有 test_req_cancel 以同指针 level=1 命中覆盖 s_req 同拍 redirect 的组合撤销；s_idle 同拍 flush+req 由 test_alloc_flush_req 覆盖。缺失证据: 该期望所依据的 FC-ID/FC-FLUSH 仍为 derive/inferred（无设计负责人确认的独立规格，无独立 oracle），且缺少总线 idResp 在 writeback 同拍出现的协议合法性/时序合同，故按 guide_doc/ut_static_review.md 不能以 inferred 要求宣称 ruled-out，保留 unconfirmed。下一实验: 取得独立设计规格确认 FC-ID/FC-FLUSH 优先级与同拍 idResp+writeback 合法性后，重审该场景的独立判据；若合同确认则据当前 run/nodeid 登记 ruled-out，否则按合同调整期望并补测。残余: s_idle/s_req 同拍 flush 优先级已由同指针 level=1 定向节点覆盖；S-ID-PRIORITY-FLUSH-REQ 的跨环/年龄命中仍按原规格保留 gap。"
  - id: S-UNCACHE-SV-5
    source: UncacheEntry/UncacheEntry.sv
    line: 333
    hypothesis: io_exception_valid_REG 不在异步复位块（239-250）中且每拍采样 writeback（333），若 writeback 后施加不跨时钟上升沿的短异步复位脉冲，复位释放后 io_exception_valid 可能残留 1 并报告旧异常。
    status: unconfirmed
    evidence: "合法触发: 完成一次真实 writeback 使 exception.valid=1，随后在无时钟沿间隔内施加并释放异步 reset。复核结论: 当前全量 results/20261226T062846Z-f7e54754 的 S-RESET-IDLE、S-RESET-INFLIGHT、S-REUSE-AFTER-RESET 的 reset 仍在 exception.valid=0 时施加；新增 test_reset_needflush_reg 覆盖 needFlushReg=1 时复位清除取消状态并从新请求完成，但未覆盖 writeback 后不跨时钟沿的短 reset 脉冲与 exception.valid=1 残留边界。缺失证据: 复位脉冲最小宽度/必须跨时钟沿的环境合同与动态运行证据；本 top 需求依据为 inferred。下一实验: 在 writeback 后立即施加不跨时钟沿的短 reset 脉冲并采样释放瞬间/下一拍 io_exception_valid，配对照跨一个时钟沿的 reset；结合环境复位合同判定是真实缺陷还是环境约束。"
  - id: S-UNCACHE-SV-6
    source: UncacheEntry/UncacheEntry.sv
    line: 216
    hypothesis: s_wakeup 的 wakeup valid 只受 ~needFlushReg 门控而不受当拍 needFlush 屏蔽（216-217），同拍命中 redirect 时 wakeup 仍可见但状态下一拍回 idle（275-280），可能让 LDU 收到 wakeup 后等不到 s_wait/Out。
    status: unconfirmed
    evidence: "合法触发: 请求正常从 s_resp 进入 s_wakeup（needFlushReg=0）的唯一一拍施加命中 redirect。复核结论: 当前全量 results/20261226T062846Z-f7e54754 新增 test_wake_cancel 以同指针 level=1 命中覆盖 NC/MMIO s_wakeup 同拍 redirect，实测当拍 wakeup 仍可见且下一拍回 idle、无 Out/exception，独立历史比较 PASS；但该测试只覆盖同指针 level=1 命中项，跨环/former-latter 年龄边界与上层 LDU 对同拍 wakeup 后的 cancel 合同仍缺失。缺失证据: RobPtr/Redirect/HasCircularQueuePtrHelper 定义、合法命中年龄规则与上层 LDU 对 redirect 同拍 wakeup 的消费/取消合同。下一实验: 取得定义与 LDU 合同后，在 s_wakeup 同拍施加各年龄命中 redirect，逐拍采样 nc/mmioWakeup.valid、下一拍状态、后续 Out/exception，并与上层是否丢弃该 wakeup 或需要本层抑制/继续完成的合同对账。"
  - id: S-UNCACHE-SV-7
    source: UncacheEntry/UncacheEntry.sv
    line: 214
    hypothesis: s_wait 的 Out valid 不按 needFlush 屏蔽（213-214），在 ready=0 时命中 redirect 会使下一拍回 idle 并撤 valid（281-282、207-210），下游可能观察到 valid 未经 ready 握手即撤销。
    status: unconfirmed
    evidence: "合法触发: 请求在 s_wait 且 ready=0 时施加命中 redirect。复核结论: 当前全量 results/20261226T062846Z-f7e54754 新增 test_out_cancel 以同指针 level=1 命中覆盖 NC/MMIO s_wait 同拍 redirect 且 ready=0/1：当拍 Out valid/payload 可见，ready=0 时下一拍回 idle 无 exception，ready=1 时消费可见且下一拍 exception 报告，独立比较 PASS；但仍只覆盖同指针 level=1 命中项。缺失证据: RobPtr/Redirect 年龄定义、合法命中编码与 LDU 对 redirect 拍 Out valid 的消费合同及 Decoupled 撤销允许条件。下一实验: 在 s_wait 保持 ready=0/1 并施加各年龄命中 redirect，逐拍采样 ncOut/mmioOut.valid/ready、状态与 allocated，核对上层是否在 redirect 拍已忽略该 valid 或该撤销会破坏下游期待。"
  - id: S-UNCACHE-SV-8
    source: UncacheEntry/UncacheEntry.sv
    line: 180
    hypothesis: slaveAck 条件不依赖 uncacheState，且 slaveId 更新只在 ~flush && ~io_req_valid 下与状态无关（180-181、327-330），在请求活动期间晚到或重复的 mid=0 idResp 可能覆盖已绑定 slaveId，影响父级按 slaveId 路由响应。
    status: unconfirmed
    evidence: "合法触发: 请求已保存且仍活动（s_resp/s_wakeup/s_wait），再次送入 idResp.valid=1、mid=0 且 sid 不同。复核结论: 活动场景 S-ID-BIND（tests/test_case_templates.py::test_id_bind）在请求保存后的 s_idle/s_req 阶段连续送入 16 次 mid=0 idResp 并观察到 slaveId.valid=1、bits 随 sid 0..15 更新，说明 RTL 的 slaveAck/slaveId 更新不依赖 uncacheState；但该场景只覆盖请求握手前，未覆盖已绑定后 s_resp/s_wakeup/s_wait 的晚到/重复 idResp，也不能判定重复 idResp 是否合法。缺失证据: 总线 idResp 每请求至多一次/只在本 entry 请求阶段的协议合同，以及父级 resp 路由（scala 439-441）下晚到覆盖的实际影响。下一实验: 在 s_resp/s_wakeup/s_wait 已绑定 slaveId 后重复送入 mid=0 idResp（sid 不同），观察 slaveId.valid/bits 变化及后续响应路由；若协议合同禁止则记录为端口防御输入。"
  - id: S-LOADQUEUE-1
    source: UncacheEntry/LoadQueueUncache.scala
    line: 365
    hypothesis: 父级 s2_enqueue 只用 (s2_req(w).mmio || s2_req(w).nc) 过滤，未排除 nc 与 mmio 同时为 1，可能把双类型请求送入 entry，触发 entry 的双 wakeup/混合通道行为。
    status: out-of-domain
    evidence: "承接范围：父级 LoadQueueUncache 的 s2_enqueue 入队过滤（scala L343-377）与上层 producer 的 nc/mmio 互斥合同；本配置 DUT 为 UncacheEntry 生成 top，不包含 s2 接口与父级入队逻辑，无法在本 top 边界激励该候选。独立依据：设计规格责任边界表“不负责范围：父级 LoadQueueUncache 的入口排序/过滤、FreeList 分配与回滚…”，FC-ALLOC 前提由上层 FreeList/父级承接，验证规格 S-ALLOC-* 仅约束本 top 端口合法请求。残余：该候选描述的 nc=mmio=1 到达 entry 端口后的行为仍由 S-UNCACHE-SV-3 保留 unconfirmed，不以本标签消除；需在父级/上层合同确认后复核。"
  - id: S-LOADQUEUE-2
    source: UncacheEntry/LoadQueueUncache.scala
    line: 465
    hypothesis: 父级用 arbiter 汇聚多 entry wakeup 并只在父级输出置 ready=true（456-466），entry0 生成 top 已删除 wakeup.ready 并仅按 valid 推进（RTL 216-217、275-280）；若 arbiter 会在多 entry 竞争时对 entry0 撤 ready，entry0 可能丢失 wakeup 或提前离开 s_wakeup。
    status: out-of-domain
    evidence: "承接范围：父级 LoadQueueUncache 的多 entry wakeup 汇聚与 utility.arbiter（scala L456-466）及 ID1~15 上下文；本 top 已删除 wakeup.ready 并按设计规格 OBS-WAKE-READY 建模为恒接收，无法在本配置观察父级 arbiter 对 entry0 是否反压。独立依据：设计规格责任边界表“ID1~15 的部分与父级 wakeup.mmio/后端仲裁”与 OBS-WAKE-READY 关闭条件；输入清单中无 utility.arbiter 源码。残余：若父级 arbiter 在竞争时对 entry0 撤 ready，需在父级多 entry 实例上下文复核，本 top 不能声称已排除父级丢失 wakeup。"
  - id: S-LOADQUEUE-3
    source: UncacheEntry/LoadQueueUncache.scala
    line: 473
    hypothesis: 父级 exceptionInfo 使用 selectByFu(LduCfg) 选择异常位，而 entry top 只导出输入 8 位、输出 10 位异常子集（RTL 62-69、125-134、350-351），可能遗漏 LduCfg 选位，导致某些请求异常在 exceptionInfo 中丢失。
    status: unconfirmed
    evidence: "合法触发: 请求携带异常位并在 writeback 后由父级 selectByFu(LduCfg) 汇聚；尤其 bit5/bit19 与输入 8 位的映射边界。复核结论: 活动场景 S-EXC-REPORT（tests/test_case_templates.py::test_exc_report）在 4 轮中覆盖了输入 8 个导出异常位与 bit5/bit19 的样本比较并 PASS，但只能验证 top 导出位的行为，无法判断导出 10 位子集是否覆盖父级 selectByFu(LduCfg) 所需全部选位；验证规格 S-EXC-SUBSET 为 deferred/gap。缺失证据: FuConfig.LduCfg 选位掩码与 ExceptionNO 编号定义。下一实验: 取得定义后计算 selectByFu(LduCfg) 所需位集合并与 top 导出 {23,21,19,15,13,7,6,5,4,3} 对比；若缺位，构造携带该位的请求完成 writeback，检查父级 exceptionInfo 对应位是否丢失。"
```

## 动态复核结论

当前有效全量 run `results/20261226T062846Z-f7e54754`（59/59 PASS，seed 319755，构建 `e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28`）下，11 个候选的处置为：

- **ruled-out（0 项）**：当前所有设计要求的依据均为 derive/inferred，没有可核对的已确认独立 requirement，因此没有候选满足 `ruled-out` 的“已确认 requirement + 独立比较”门槛。S-UNCACHE-SV-4 虽已由当前全量 run 的活动场景 S-ID-PRIORITY-WB 原生 PASS 节点 `tests/test_case_templates.py::test_id_priority_wb`（比较单元 M-ID-PRIORITY-WB）推翻“req_valid 保持且 slaveAccept 置 1”的原静态行为假设，但缺少设计负责人确认的独立 FC-ID/FC-FLUSH 规格与同拍 idResp 协议合同，按 guide_doc/ut_static_review.md 保留 `unconfirmed`，不冒充 ruled-out。
- **out-of-domain（2 项）**：S-LOADQUEUE-1（父级 s2_enqueue 入队过滤）与 S-LOADQUEUE-2（父级 arbiter wakeup ready）；承接层与独立依据见候选记录，残余分别由 S-UNCACHE-SV-3 与父级多 entry 上下文保留，不能据此声称父级已排除。
- **unconfirmed（9 项）**：S-UNCACHE-SV-1、S-UNCACHE-SV-2、S-UNCACHE-SV-3、S-UNCACHE-SV-4、S-UNCACHE-SV-5、S-UNCACHE-SV-6、S-UNCACHE-SV-7、S-UNCACHE-SV-8、S-LOADQUEUE-3。每项均写明缺失证据与下一实验；主要缺口为 RobPtr/Redirect/HasCircularQueuePtrHelper/GatedRegNext 定义、nc/mmio 互斥 producer 合同、idResp/resp 总线协议与复位脉冲合同、FuConfig.LduCfg/ExceptionNO 定义，以及本 top 全部要求缺少独立设计规格确认。
- **rtl（0 项）**：当前全量 run 无 FAIL 节点，没有可绑定真实失败 nodeid 与 WaveInfo 窗口的 RTL 根因证据；未调用 WaveInfo 伪造波形窗口，也未把 unconfirmed 改标签冒充完成。

Stage 18 已在当前全量新增 7 个同指针 level=1/level=0 redirect 定向测试并执行；剩余候选的正确性判定仍依赖缺失的外部定义/合同，或属于本 top 之外的父级逻辑；在没有这些独立依据时新增激励只能得到 RTL 行为表征，不能区分“设计缺陷”与“合法但未定义行为”。取得上述资料后应按各候选“下一实验”执行定向用例，并优先补齐 S-UNCACHE-SV-5（短复位脉冲对照）与 S-UNCACHE-SV-1/2（年龄谓词边界）的判别证据。

## 后续定向实验

1. 先向资料 owner 补齐 `HasCircularQueuePtrHelper`/`RobPtr`/`Redirect`/`GatedRegNext` 定义，再对 S-UNCACHE-SV-1、S-UNCACHE-SV-2 做 ROB 指针边界定向矩阵；在定义缺失前，动态实验只能记录 RTL 展开式在样本上的行为，不能宣称年龄语义正确。
2. 针对 S-UNCACHE-SV-3，先确认上层 `nc/mmio` 互斥合同；若合同允许双 1，则构造双类型请求并逐拍核对两路 wakeup、mmioSelect、Out/writeback 与 exception。
3. 针对 S-UNCACHE-SV-4，先取得设计负责人确认的 FC-ID/FC-FLUSH 独立规格与总线 idResp 在 writeback 同拍出现的协议合法性/时序合同；当前全量已显示 s_wait 同拍 writeback 触发 flush 优先清零，s_req 同拍命中组合撤销与 s_idle 同拍 flush+req 也已由同指针 level=1 定向节点覆盖；合同确认后可据此登记 ruled-out 并补 s_idle/s_req 同拍 flush 优先级边界。针对 S-UNCACHE-SV-8，在活动阶段晚到/重复 idResp 的边界构造定向请求，观察 allocated、slaveId.valid/bits 与后续响应路由；需要总线 idResp 时序合同判断输入合法性。
4. 针对 S-UNCACHE-SV-5，用 writeback 后短异步 reset 脉冲与跨时钟沿 reset 对照，检查 io_exception_valid 的复位残留；同时核对环境复位脉冲合同。
5. 针对 S-UNCACHE-SV-6/S-UNCACHE-SV-7，当前全量 test_wake_cancel/test_out_cancel 已按同指针 level=1 命中实测 s_wakeup/s_wait 同拍可见性与下一拍释放；下一步需在取得 RobPtr/Redirect 定义与 LDU 合同后补齐跨环/former-latter 年龄命中边界并与上层消费/撤销合同对账。
6. 针对 S-LOADQUEUE-3，先取得 `FuConfig.LduCfg` 与 ExceptionNO 定义，再核对 selectByFu 所需位集合与 top 导出位集合；若存在缺位，构造携带该位的请求完成 writeback，检查父级 exceptionInfo 对应位是否丢失。S-LOADQUEUE-1/S-LOADQUEUE-2 的父级上下文由父级 owner 承接。

## 残余与结论

本阶段完成两份真实 RTL 的静态审阅与 11 个候选的动态复核登记：2 项按父级承接范围标为 out-of-domain，9 项因缺少独立定义/协议/复位合同或已确认独立 requirement 保持 unconfirmed（其中 S-UNCACHE-SV-4 的原静态行为假设已被当前全量原生 PASS 节点推翻，但 requirement 依据为 inferred 仍不满足 ruled-out 门槛），无 ruled-out 与 rtl 确认项。主要残余仍是缺少独立设计规格、ROB/redirect 工具库定义、LduCfg/ExceptionNO 定义、`arbiter` 实现以及 nc/mmio 互斥、idResp 时序与复位脉冲合同；所有设计要求依据保持 inferred，不能宣称硬件通过。
