
# UncacheEntry_1 静态候选审查

## 审查范围与依据

本轮通过 `UTProject(action="inspect")` 盘点到的 RTL 来源为 `UncacheEntry_1/UncacheEntry_1.sv`（sha256 `57841f3332ecb6a57988be575c30aa8e2323fc2844e6e9ce9726512c6ad8e6bd`，495 行）与 `UncacheEntry_1/LoadQueueUncache.scala`（sha256 `294474a8488200c1027dcae1e7098dbc23163d7c03ccfcc2e6e61a07a7cfbd1f`，630 行）。对照文档为 `ut_project/docs/spec/design/UncacheEntry_1.md`（9 个 FG、16 条 FC、24 个 CK）与 `ut_project/docs/spec/verification/UncacheEntry_1.md`（29 个场景、94 条行为矩阵单元）。

本轮资料模式为 `derive`，`documents={}`，没有已登记的独立规格资料；设计规格中除 `FC-RESET-EXC` 为 `open` 外，其余 15 条 FC 均为 `inferred`。按 `guide_doc/ut_contracts.md` 与 `guide_doc/ut_static_review.md`，`confirmed` 必须来自启动时已提供且内容一致的独立输入文件，RTL 自身或本轮整理文档不能作为 `confirmed` 来源；因此本轮不存在可用于 `ruled-out`/`rtl` 的已确认 requirement，也不以循环依据把候选改标签。

动态复核基于当前有效全量 run `results/20261226T055223Z-96c8928c`（full_selection，seed=792529，构建 `55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e`，30 PASS / 24 个功能场景节点，manifest 与 RTL sha256 匹配当前输入）。本轮逐项核对每个候选的合法可达性、独立 requirement 与现有原件：现有 active 场景 PASS 只能说明 RTL 与 inferred 候选行为一致，不能替代独立合同确认；对假设所需触发条件落在当前合法域外的候选按 `out-of-domain` 记录承接与残余；其余证据不足项保持 `unconfirmed` 并写明缺失证据与下一实验。本轮未发现满足 `rtl` 条件的真实失败 nodeid，因此没有调用 `WaveInfo` 声称波形根因。

## 逐源审阅

### UncacheEntry_1/UncacheEntry_1.sv

逐块核对结果（行号均为该文件真实物理行号）：

- 身份与端口（46-144）：DUT 为 `UncacheEntry_1`，有 clock/reset、redirect、pendingPtr、req 全部输入字段、两个 wakeup ready、两个 Out ready、uncache req ready、idResp（mid[6:0]、sid[3:0]）、resp（data/error/nderr），以及 allocated、mmioSelect、slaveId、两路 wakeup/Out、uncache req、exception 输出。与设计规格 §1/§3.3 的 ID=1 特化端口一致；没有导出 `flush`、`uncache.req.id/cmd/data`、`resp.ready`/`resp.id`，符合设计规格 §3.5 OBS 记录，不伪造缺失端口。
- 复位与寄存器（240-301 与 302-355）：主状态 `req_valid`、`slaveAccept`、`uncacheState`、`nderr`、`derr`、`respAccept`、`needFlushReg`、`pendingPtr_next_r_*` 在异步高有效 reset 分支清零（241-252）。请求负载寄存器、`slaveId`、`uncacheData`、异常输出寄存器 `io_exception_valid_REG`/payload 在单独 `always @(posedge clock)` 块或复位分支外更新（302-355）；复位对异常输出的覆盖缺口见候选 S-RESET-EXC-1，与设计规格 FC-RESET-EXC（open）一致。
- 请求保存与释放（197-198、254-255、302-329）：`req_valid <= ~flush & (io_req_valid | (slaveAck | ~writeback) & req_valid)`；`slaveAccept <= ~(flush | io_req_valid) & (slaveAck | ~writeback & slaveAccept)`；请求负载仅在 `~(_GEN)`（无 flush 且 io_req_valid=1）时载入，且在载入时把 nderr/derr 清零（286-287 的 `_GEN & nderr` 对应无载入时保持、载入时清零）。与 Scala 98-113 的 `when(flush) ... elsewhen(io.req.valid) ... elsewhen(slaveAck) ... elsewhen(writeback)` 优先级一致。
- 发起许可与 pendingPtr（199-201、238-239、249-251、256-265、291-299）：NC 由 `req_nc` 直接允许；MMIO 使用上一拍寄存的 `pendingPtr_next_r` 和 `flag`/`value`/`isFormer` 组合判据。`pendingPtr_next_r` 复位为 0，且仅当输入三元组与当前寄存值不同才更新（291-299）。XOR 年龄判据与 one-cycle 寄存语义见候选 S-AGE-ISSUE-1、S-PENDING-REG-1；Scala 125 的 `GatedRegNext` 实现定义不在输入集中。
- 五状态生命周期（202-208、209-219、256-290、443-475）：状态 0=s_idle、1=s_req、2=s_resp、3=s_wakeup、4=s_wait。`flush` 组合式为：状态 0/1 为 needFlush；状态 2 为 resp_valid & (needFlush|needFlushReg)；状态 3 为 needFlush|needFlushReg；状态 4 为 needFlush|writeback（209-212），与 Scala 130-171 的 switch 对应。`needFlushReg` 在 flush 清除、否则锁存 needFlush（290，Scala 91-95）。`io_uncache_req_valid_0 = state==1 & ~needFlush`（213），请求握手仅 state 1 且 ready 时转入 state 2（267-271）。
- 响应与错误保存（214、273-276、286-289、334-335）：`_GEN_8 = resp_valid & ~respAccept` 门控 data/nderr/derr 保存；`respAccept` 在 needFlush|writeback 清零，否则在 resp_valid & ~needFlushReg & ~needFlush 时置位（288-289）。状态 2 用原始 `resp_valid` 离开（273-276）；该相位/重复响应边界见候选 S-RESP-STATE-1，合法响应路径与设计规格 FC-RESP 一致。
- ID 绑定（182-183、255、330-333、445-446）：`slaveAck = req_valid & idResp_valid & mid==7'h1`，比较完整 7 位 mid；`slaveId` 仅在 `~_GEN_0 & slaveAck` 写入，`slaveAccept` 保持到 writeback/flush/新 req。无状态限定及与 writeback 同拍优先级见候选 S-ID-STATE-1；合法窗口（握手后、response 前）由设计规格 §3.4/FC-ID 推断。
- 输出有效与门控（213-219、443-475）：wakeup valid 用 `req_mmio`/`req_nc` 与 `~needFlushReg` 门控，不被当前拍 needFlush 直接屏蔽（218-219）；Out valid 仅由 `state==4` 与 `req_nc`/`~req_nc` 决定（215-216），不被当前拍 needFlush 屏蔽；`writeback` 由对应类型 Out 的 ready&valid 组成（180-181）。该相位行为与设计规格 FC-WAKE/FC-OUT/§4 记录一致，接口消费者合同缺口见 S-WAKE-CURRENT-FLUSH-1、S-OUT-CURRENT-FLUSH-1。
- mask、地址与异常透传（471-493、327-328、337-355）：`io_uncache_req_bits_mask = req_paddr[3] ? req_mask[15:8] : req_mask[7:0]`（473）；`io_uncache_req_bits_addr = req_paddr`，`vaddr = req_vaddr`，robIdx 来自锁存 `req_uop_robIdx_*`；8 个输入保留异常位与 robIdx/fullva/gpaddr/isHyper/isForVSnonLeafPTE 在 writeback 沿寄存到异常输出（337-355）。错误位映射 5/19 依赖未随输入提供的 ExceptionNO 枚举，见候选 S-EXC-MAP-1。
- 与 Scala 的差异核对：逐条对照 Scala 67-249 的寄存器/状态/输出赋值，未发现 CIRCT 输出与 Scala 语义不一致处；`XSError(!flush && io.req.valid && req_valid)`（Scala 114）和 `XSDebug/XSInfo`（Scala 251-273）不出现在生成的 RTL 中，且活动 owner 覆盖属于设计规格 §3.2 合法域外（S-ALLOC-OOD），不当作可观察功能。

### UncacheEntry_1/LoadQueueUncache.scala

逐块核对结果（行号均为该文件真实物理行号）：

- 定义与实例化（34-275 与 277-630）：`class UncacheEntry(entryIndex: Int)` 定义单个 entry；`LoadQueueUncache` 在 308 行用 `Seq.tabulate(LoadUncacheBufferSize)` 实例化全部 entry。本次 DUT 对应 `entryIndex=1`：Scala 80 行 `mid === entryIndex.U` 与生成 RTL 182-183 的 `7'h1` 常量一致（结合设计规格 §1 的实例映射记录）。
- 接口语义（38-65、173-249）：`req` Valid-only、`slaveId` Valid、`mmioWakeup`/`ncWakeup`/`mmioOut`/`ncOut` Decoupled、`uncache.req`/`uncache.resp` 与 `exception` Valid。Scala 182-192 的 req 负载赋值与 RTL 467-475 一致（包括 mask 选择、robIdx、nc、memBackTypeMM；id/cmd/data 在端口裁剪范围内）。Scala 241-249 的 wakeup/Out/exception 赋值与 RTL 447-493 一致；异常错误位在 Scala 221-222、230-231、248-249 使用 `loadAccessFault`/`hardwareError` 枚举，生成 RTL 固定为 5/19，映射来源缺口见 S-EXC-MAP-1。
- 状态与取消（88-171）：`needFlushReg`、`needFlush`、五状态 switch、`flush` 赋值与 RTL 202-290 一致；`needFlush` 委托 `ReqPtr.needFlush`、发起许可委托 `isNotAfterSlot`、pendingPtr 委托 `GatedRegNext`（89、125-129）。这三个 helper 的实现不在输入集中，导致年龄与寄存相位的独立判据缺口，见 S-AGE-CANCEL-1、S-AGE-ISSUE-1、S-PENDING-REG-1。
- 父级承接行为（305-550）：FreeList 分配（311-315、364-377）、enqueue 排序与异常/重放过滤（343-366）、mmioSelect 汇聚与 NC 轮询仲裁（387-454）、idResp 按 mid 路由（433-436）、response 按已寄存 slaveId 路由（438-441）、wakeup 仲裁（456-466）、exceptionInfo 汇聚（467-481）、bypass/forward（492-550）均属于 `LoadQueueUncache` 父级，不在本 DUT 的证明范围（设计规格 §3.2）。其中 response 路由与 idResp 同拍顺序的接口假设见候选 S-PARENT-IDRESP-RESP-1。
- 观察限制核对：Scala 42 `flush` 输出在本 DUT top 未导出（Scala 174 写、RTL 无对应端口）；Scala 194 `resp.ready := true.B` 被吸收；Scala 189 `req.bits.id := entryIndex.U` 未导出；Scala 61 `new UncacheWordIO` 的更宽字段在本 top 被裁剪。这些与设计规格 §3.5 OBS 表一致，后续不得伪造端口验证。

## 逐项可证伪候选

以下候选均已按当前全量 run `results/20261226T055223Z-96c8928c` 复核。由于 `derive` 模式下 16 条 FC 均无独立 `confirmed` 来源（`FC-RESET-EXC` 为 `open`），不存在可支撑 `ruled-out`/`rtl` 的已确认 requirement；因此 3 项落在当前合法域/父级责任外的候选标为 `out-of-domain` 并保留承接与残余，其余 7 项保持 `unconfirmed` 并写明缺失证据与下一实验。

```yaml
kind: static_review
dut: UncacheEntry_1
sources:
  - path: UncacheEntry_1/UncacheEntry_1.sv
    review: >-
      已逐项审阅 495 行真实 RTL：端口（46-144）、主状态/取消/复位（180-301）、
      请求负载与异常寄存（302-355）、输出赋值（443-493）。与 Scala LoadQueueUncache.scala
      67-249 的寄存器、五状态机、flush/needFlushReg、mask half、wakeup/Out/exception
      映射逐条核对，未发现 CIRCT 生成与 Scala 语义的单点直接矛盾；静态疑点集中在
      异常输出未复位、ROB 指针 XOR 年龄/寄存相位辅助定义缺失、idResp 状态窗口与
      同拍 writeback 优先级、当前拍 needFlush 未屏蔽 wakeup/Out、响应状态门控、
      ExceptionNO 位映射来源，以及 GatedRegNext/RobPtr helper 定义不在输入集。
      候选见下方 candidates（3 项 out-of-domain、7 项 unconfirmed）。
  - path: UncacheEntry_1/LoadQueueUncache.scala
    review: >-
      已逐项审阅 630 行 Scala：UncacheEntry 类（34-275）的端口、寄存器、状态机、
      flush/needFlushReg、req/resp/idResp/slaveId、wakeup/Out/exception 和 mask 逻辑与
      生成 RTL 一致；LoadQueueUncache（277-630）的 FreeList/enqueue/仲裁/idResp 路由/
      response 按 slaveId 路由/wakeup 仲裁/bypass/rollback 为父级责任（设计规格 §3.2），
      不在本 DUT 证明范围。发现的静态疑点：needFlush/isNotAfterSlot/GatedRegNext helper
      未随输入提供、ExceptionNO 位位置未提供、父级 response 路由要求 idResp 已在前一拍
      寄存 slaveId（439-441）；逐项可证伪候选见下方 candidates。
candidates:
  - id: S-RESET-EXC-1
    source: UncacheEntry_1/UncacheEntry_1.sv
    line: 336
    hypothesis: >-
      io_exception_valid_REG 仅在 posedge clock 由 writeback 更新（336），异常输出
      payload 仅在 writeback 时载入（337-355），两者均不在异步高有效 reset 分支
      （240-252）。若在写回后 io_exception_valid=1 的周期断言 reset，复位断言当拍/
      保持期间可能仍输出旧 valid 与旧 payload，至少一个 clock 沿后才使 valid 清零，
      而 payload 可能保留旧值；这与所需复位合同是否允许不一致尚缺独立依据。
    status: unconfirmed
    evidence: >-
      现有全量 run results/20261226T055223Z-96c8928c 中 S-RESET-STAGES
      （tests/test_scenario_templates.py::test_s_reset_stages）原生 PASS，实际比较了
      reset 断言/保持/释放后的 io_allocated、io_mmioSelect、io_slaveId_valid、各
      wakeup/Out/req valid，以及保持至少一个 clock 上升沿后的 io_exception_valid=0；
      该用例明确排除 reset 断言当拍异常负载比较（require_asserted_exc_zero=False），
      且 S-RESET-EXC 仍为 deferred。RTL 336/337-355 显示 io_exception_valid_REG 与异常
      payload 不在异步 reset 分支。缺口：独立复位合同（复位断言/保持/释放首拍异常
      valid 与 bits 期望、最短脉宽、payload 是否清零）；无独立期望无法区分缺陷与保留
      行为。下一实验：合同补齐后开启 S-RESET-EXC，比较 reset 断言当拍、保持期与撤除
      首拍 io_exception_valid 及全部 bits，并配正常消费对照。
  - id: S-AGE-CANCEL-1
    source: UncacheEntry_1/UncacheEntry_1.sv
    line: 194
    hypothesis: >-
      needFlush 的 ROB 年龄判据（189-196）使用 flag 异或 (req.value > redirect.value)
      并叠加同 flag/value 的 isFormer/level 项；对于 flag 不同且 value 相等（相差
      一个完整 160 项回绕）或 159→160 回绕边界上的指针组合，XOR 可能把应取消的
      较新请求判为幸存、或把较老请求误取消，独立 160 项非 2 幂环形年龄模型可能给出
      不同结果。
    status: unconfirmed
    evidence: >-
      现有全量 run results/20261226T055223Z-96c8928c 中 active 场景 S-AGE-CANCEL
      （tests/test_scenario_templates.py::test_s_age_cancel）原生 PASS，实际比较了
      same_flag 较新/较老、equal level=0/1、跨 flag 158/2 与 former/latter 的取消/幸存
      及 redirect 与 req 同拍；观察与 RTL 189-196 候选判据一致。但该用例的
      _need_flush 与 RTL 同式，不是独立 160 项非 2 幂环形年龄 oracle；且 flag 不同而
      value 相等（相差整圈 160）不在合法半环窗口内，现有证据不能独立证明该公式在
      全部合法边界正确。缺口：独立 RobPtr.needFlush/RedirectLevel 合同与独立环形年龄
      oracle。下一实验：取得合同后用独立 160 项环模型重算合法半环边界（如 req flag1/
      value0 vs redirect flag0/value159 应取消；req flag0/value159 vs redirect flag1/
      value0 应幸存）及 former/latter 成对控制，并核对现有 S-AGE-CANCEL 样本的独立期望。
  - id: S-AGE-ISSUE-1
    source: UncacheEntry_1/UncacheEntry_1.sv
    line: 261
    hypothesis: >-
      MMIO 发起许可（259-264）使用 req_nc 或 flag 异或 (req.value < pending.value)
      及同 flag/value 的 isFormer 组合；在 flag 不同而 value 相等、159→160 跨环或
      former/latter 边界组合下，XOR 可能提前或延后 s_idle→s_req 转移，使
      io_uncache_req_valid 首次有效拍与独立 ROB 年龄模型/一级寄存 pendingPtr 不一致。
    status: unconfirmed
    evidence: >-
      现有全量 run results/20261226T055223Z-96c8928c 中 active 场景 S-AGE-ISSUE
      （tests/test_scenario_templates.py::test_s_age_issue）与 S-ISSUE-MMIO
      （tests/test_scenario_templates.py::test_s_issue_mmio）原生 PASS，实际比较了
      older/equal/later、flag 跨环 159/0、former/latter 许可与阻断、pendingPtr 改变
      同拍忽略/下一拍生效；RTL 行为与候选判据一致。但两用例的 _issue_allowed/
      _age_allowed 均复制 RTL 判据，不是独立 160 项环形年龄模型；FC-ISSUE/FC-AGE 仍为
      inferred。缺口：独立 RobPtr/isNotAfterSlot 合同（编码方向、160 非 2 幂回绕、
      former/latter）与独立 oracle。下一实验：取得合同后以独立环模型重算合法半环
      年龄类（含 159→160 边界）并比较首次 io_uncache_req_valid 拍；flag 不同而 value
      相等属整圈距离，待合同明确前不当作合法反例。
  - id: S-PENDING-REG-1
    source: UncacheEntry_1/UncacheEntry_1.sv
    line: 291
    hypothesis: >-
      pendingPtr_next_r 为复位值 0（249-251）且仅在输入三元组与当前值不等时更新
      （291-299）；Scala 125 使用 GatedRegNext，若该 helper 的复位初值或更新条件与
      生成 RTL 不同，则复位后首拍及 pendingPtr 未变化的 MMIO 发起许可相位可能与
      规格所述一周期寄存模型不同。
    status: unconfirmed
    evidence: >-
      现有全量 run results/20261226T055223Z-96c8928c 中 S-ISSUE-MMIO 的
      M-ISSUE-MMIO-REGPHASE/M-ISSUE-MMIO-RESET-FIRST（tests/test_scenario_templates.py::
      test_s_issue_mmio）与 S-AGE-ISSUE 的 M-AGE-ISSUE-REG（test_s_age_issue）原生
      PASS，比较了 pendingPtr 输入改变同拍忽略、下一拍生效的一级寄存相位；但
      reset-first 子用例把 pendingPtr 输入设为 0，与复位值 0 不可区分，且 RTL 291-299
      的“输入与寄存不等才写入”对所有可观察序列等价于每拍采样（相等时保持即等于采样）。
      由于 req_valid 被异步复位清 0，新请求只能在首个释放沿被采样，该沿
      pendingPtr_next_r 也同步采样输入，故复位初值 0 在本 top 合法端口协议下不可单独
      观察；GatedRegNext 定义不在输入集。缺口：GatedRegNext/utility 独立定义与可区分
      复位初值的前态（或独立合同确认复位首沿语义）。下一实验：取得 helper 定义/合同
      后，构造复位释放前已存在请求的合同允许前态（当前合法域不允许），或仅作内部
      寄存器 characterization，不把不可观察值当 oracle。
  - id: S-ID-STATE-1
    source: UncacheEntry_1/UncacheEntry_1.sv
    line: 182
    hypothesis: >-
      slaveAck 仅由 req_valid 与完整 mid==7'h1 门控（182-183），没有 FSM 状态限定；
      若接口允许 mid==1 的广播 idResp 在 s_idle/s_req（握手前）或 s_wait/s_wakeup
      （response 后）出现，entry 可能提前绑定/篡改 slaveId；若 slaveAck 与 writeback
      同拍，255 行优先级会令 req_valid 保持 1 且 slaveAccept 置 1，阻止释放。
    status: out-of-domain
    evidence: >-
      承接范围：匹配 mid==7'h1 的 idResp 合法可见窗口（真实 uncache.req 握手当拍或
      之后、response 之前）及 idResp/mid/sid 广播路由由父级 LoadQueueUncache/总线协议
      承接（LoadQueueUncache.scala 434-436 仅按 mid 广播；设计规格 §3.2/§3.4、FC-ID
      前提）。本候选假设的 s_idle/s_req 握手前或 s_wait/s_wakeup response 后的匹配
      idResp，以及 idResp 与 writeback 同拍，均落在该合法窗口之外，属于父级/总线协议
      域外边界，不作为本 DUT 合法反例。合法窗口内已有全量 run results/20261226T055223Z-96c8928c
      的 S-ID-BIND（tests/test_scenario_templates.py::test_s_id_bind，含握手同拍/后拍
      绑定、sid 0~15、保持与释放）与 S-ID-REJECT（tests/test_scenario_templates.py::
      test_s_id_reject，127 个非 1 mid × req_valid 0/1）原生 PASS。残余：无独立父级/
      总线 idResp 窗口合同；若合同确认允许窗口外匹配 idResp，需以定向实验重新打开本
      候选（idResp 在握手前/response 后及与 writeback 同拍时 RTL 182/255 可能提前绑定
      或阻止释放）。
  - id: S-WAKE-CURRENT-FLUSH-1
    source: UncacheEntry_1/UncacheEntry_1.sv
    line: 219
    hypothesis: >-
      wakeup valid（217-219）仅由 state==s_wakeup、req_mmio/req_nc 与 ~needFlushReg
      门控，不被当前拍 needFlush 直接屏蔽；在 s_wakeup 出现匹配 redirect 且
      needFlush=1、needFlushReg=0、对应 ready=1 时，外部可看到一次 wakeup 握手而
      FSM 同沿 flush 回 s_idle，消费者若按已接受 wakeup 期待后续 Out 可能挂起。
    status: unconfirmed
    evidence: >-
      现有全量 run results/20261226T055223Z-96c8928c 中 S-WAKE-CANCEL
      （tests/test_scenario_templates.py::test_s_wake_cancel，M-WAKE-CANCEL-CUR）与
      S-FLUSH-WAKE-OUT（tests/test_scenario_templates.py::test_s_flush_wake_out，
      M-FLUSH-WAKE）原生 PASS：MMIO/NC × ready=0/1 下仅当前 needFlush=1、
      needFlushReg=0 时同拍仍见 wakeup valid=1，边沿后 io_allocated=0 且无后续 Out/
      异常；needFlushReg=1 时 valid 被屏蔽。结果与 FC-WAKE/设计规格 §4 记录的 inferred
      行为一致，设计文档 §4 也将其说明为保留接口行为。缺口：独立 LDU/LQ 消费者合同
      （已接受 wakeup 后取消不再出 Out 是否合法、消费者不会挂起）；FC-WAKE 为 inferred。
      下一实验：取得 LDU 唤醒/取消消费者合同或做真实消费者集成定向实验；若合同要求
      取消拍屏蔽 wakeup，则现有证据已显示 RTL 同拍仍 valid/握手，可据此确认缺陷。
  - id: S-OUT-CURRENT-FLUSH-1
    source: UncacheEntry_1/UncacheEntry_1.sv
    line: 215
    hypothesis: >-
      Out valid（215-216）在 s_wait 中不被当前拍 needFlush 屏蔽，writeback 由对应
      ready&valid 构成（180-181）；因此 s_wait 中匹配 redirect 与 Out ready=1 同拍时
      仍发生一次 Out 握手、下一拍仍产生 io_exception_valid=1，即使该沿 flush 已清除
      分配；若下游按“redirect 取消后无写回”理解，可能观察到被取消事务仍提交。
    status: unconfirmed
    evidence: >-
      现有全量 run results/20261226T055223Z-96c8928c 中 S-OUT-CANCEL
      （tests/test_scenario_templates.py::test_s_out_cancel，M-OUT-CANCEL-VALID/
      CONSUME/NOEXC）与 S-FLUSH-WAKE-OUT（test_s_flush_wake_out，
      M-FLUSH-OUT-CONSUME/NOEXC）原生 PASS：MMIO/NC × ready=0/1 × redirect 同拍时
      Out valid 仍为 1；ready=1 时完成一次消费、io_allocated=0 且下一拍
      io_exception_valid=1 并逐字段报告该事务元信息；ready=0 时 flush 释放且不产生旧
      异常；与 FC-OUT/FC-FLUSH 及设计规格 §4 记录的 inferred 行为一致。缺口：独立
      LDU/ROB 提交与异常顺序合同（取消同拍写回是否允许提交）；FC-OUT/FC-FLUSH 为
      inferred。下一实验：取得消费者/ROB 合同；若合同禁止被取消事务同拍提交，现有
      证据已显示 RTL 在 redirect+ready 同拍仍消费并报告异常，可在合同确认后升级为
      rtl 并补 WaveInfo。
  - id: S-RESP-STATE-1
    source: UncacheEntry_1/UncacheEntry_1.sv
    line: 214
    hypothesis: >-
      响应副作用门控 _GEN_8 = resp_valid & ~respAccept（214）及 data/error 保存
      （334-335）没有 FSM 状态限定；若 response 与 req 握手同拍（s_req 中）则单拍
      valid 可能不推进到 s_resp 而丢失，若 response 在 s_idle/s_wakeup/s_wait 或重复
      出现且 respAccept=0 则可能覆盖 uncacheData/nderr/derr。该假设是否成立取决于
      总线/父级对响应最小延迟与唯一性的合同。
    status: out-of-domain
    evidence: >-
      承接范围：本候选假设的 response 与 req 握手同拍（s_req）、response 在
      s_idle/s_wakeup/s_wait 或重复到达，均属于 verification 规格 S-RESP-OOD 明列的
      合法域外项；response 仅在真实 uncache.req 握手后、s_resp 等待时最多一次到达，
      其 sid 路由、resp.ready（本 top 吸收）与总线唯一性由父级 LoadQueueUncache 与总线
      协议验证承接（设计规格 §3.2、§3.4 OBS-RESP-ROUTE、FC-RESP 合法前提）。合法
      延迟 response 路径已由全量 run results/20261226T055223Z-96c8928c 的 S-RESP-SAVE
      （tests/test_scenario_templates.py::test_s_resp_save）与 S-RESP-CANCEL
      （tests/test_scenario_templates.py::test_s_resp_cancel）实际比较 PASS；域外零延迟/
      重复响应需独立总线合同确认可达后再由上层定向实验验证，不计入本 DUT 通过证据。
  - id: S-EXC-MAP-1
    source: UncacheEntry_1/UncacheEntry_1.sv
    line: 451
    hypothesis: >-
      输出与异常寄存器把 nderr 映射到 exceptionVec_5、derr 映射到 exceptionVec_19
      （353-354、451-452、461-462、479、484）；该映射依赖 ExceptionNO 中
      loadAccessFault/hardwareError 的实际位编号，而该枚举定义不在输入集中；若位号
      不同，合法响应错误会在 Out 与 io_exception 上报告到错误的异常位。
    status: unconfirmed
    evidence: >-
      现有全量 run results/20261226T055223Z-96c8928c 中 S-RESP-SAVE
      （tests/test_scenario_templates.py::test_s_resp_save）、S-OUT-DATA
      （test_s_out_data）与 S-EXCEPTION-PAYLOAD（test_s_exception_payload）原生 PASS，
      实际比较了 error/nderr 00/01/10/11 在 MMIO/NC Out 的 exceptionVec_5/19 及
      io_exception_bits_5/19 的映射、8 个保留位逐位透传与元信息；但期望位号 5/19 本身
      来自设计规格/RTL，未查到独立 ExceptionNO 枚举定义，属循环依据。缺口：独立
      ExceptionNO 来源（loadAccessFault/hardwareError 的实际位编号）或经批准的接口
      资料。下一实验：取得独立枚举定义；若 loadAccessFault=5、hardwareError=19，现有
      四组合比较可复核关闭；若位号不同，现有定向用例已能显示映射到错误异常位，可确认
      rtl 并补 WaveInfo。
  - id: S-PARENT-IDRESP-RESP-1
    source: UncacheEntry_1/LoadQueueUncache.scala
    line: 439
    hypothesis: >-
      父级仅在已寄存的 slaveId.valid && slaveId.bits==resp.id 时把 response 路由给
      entry（439-441），而 idResp 先经 434-436 广播并在下一沿才写入 entry 的
      slaveId（330-333）；若 uncache.req 握手后 idResp 与 response 同拍到达（或
      response 早于绑定），父级组合路由看到旧 slaveId.valid=0 会漏路由 response，
      entry 可能停在 s_resp 等待。若上层合同要求 idResp 必须先于 response，则该
      情形属域外边界。
    status: out-of-domain
    evidence: >-
      承接范围：该路由逻辑位于父级 LoadQueueUncache（LoadQueueUncache.scala 439-441
      仅按已寄存 slaveId 匹配 response，434-436 广播 idResp），不在 UncacheEntry_1
      顶层导出端口或本 DUT 证明范围内（设计规格 §3.2 责任边界、§3.4 OBS-RESP-ROUTE）。
      依据：Scala 439-441 与设计规格 §3.2 明确将 idResp/resp 路由及 response 唯一性
      交由上层 LoadQueueUncache/总线协议验证承接；本 DUT 合法域仅要求 response 在真实
      握手后、等待回包时到达且最多一次（S-RESP-OOD）。本候选不作为本 DUT 已排除证据，
      父级同拍/早到 idResp-resp 时序需由 LoadQueueUncache 层定向实验确认。
```

## 动态复核汇总

| 候选 | 状态 | 现有原件与结论 | 缺失证据 / 下一动作 |
|---|---|---|---|
| S-RESET-EXC-1 | unconfirmed | `results/20261226T055223Z-96c8928c` 的 S-RESET-STAGES PASS，但排除复位首拍异常负载；S-RESET-EXC deferred | 独立复位合同（断言/保持/释放首拍 valid 与 bits、最短脉宽）；合同后开启 S-RESET-EXC |
| S-AGE-CANCEL-1 | unconfirmed | S-AGE-CANCEL PASS，但 oracle 与 RTL 同式且整圈 flag-diff-equal 属域外 | 独立 RobPtr.needFlush/RedirectLevel 合同 + 独立 160 项环模型，重算合法半环边界 |
| S-AGE-ISSUE-1 | unconfirmed | S-AGE-ISSUE、S-ISSUE-MMIO PASS，但 oracle 复制 RTL 判据 | 独立 isNotAfterSlot/RobPtr 合同 + 独立环模型，比较合法年龄类首次 valid 拍 |
| S-PENDING-REG-1 | unconfirmed | S-ISSUE-MMIO/S-AGE-ISSUE 的一级相位 PASS；reset-first 子用例输入为 0 不可区分复位值，且该复位值在合法端口协议下不可单独观察 | GatedRegNext/utility 定义或独立合同；当前不把不可观察内部值当 oracle |
| S-ID-STATE-1 | out-of-domain | 合法窗口 S-ID-BIND/S-ID-REJECT PASS；握手前/response 后匹配 idResp 与 writeback 同拍属父级/总线域外 | 父级/总线 idResp 窗口合同；若允许窗口外匹配 idResp，需定向实验重开 |
| S-WAKE-CURRENT-FLUSH-1 | unconfirmed | S-WAKE-CANCEL/S-FLUSH-WAKE-OUT PASS，行为与 FC-WAKE 及设计 §4 inferred 一致 | 独立 LDU/LQ 消费者合同（接受 wakeup 后取消无 Out 是否合法）；否则需合同确认才能判缺陷 |
| S-OUT-CURRENT-FLUSH-1 | unconfirmed | S-OUT-CANCEL/S-FLUSH-WAKE-OUT PASS，行为与 FC-OUT/FC-FLUSH 及设计 §4 inferred 一致 | 独立 LDU/ROB 提交与异常顺序合同；若禁止取消同拍提交，现有证据可升级 rtl 并补 WaveInfo |
| S-RESP-STATE-1 | out-of-domain | 合法延迟 S-RESP-SAVE/S-RESP-CANCEL PASS；同拍/提前/重复 response 属 S-RESP-OOD 域外 | 独立总线唯一性/最小延迟合同与上层定向实验；不计入本 DUT 通过 |
| S-EXC-MAP-1 | unconfirmed | S-RESP-SAVE/S-OUT-DATA/S-EXCEPTION-PAYLOAD PASS，但 5/19 期望源自 RTL/整理文档 | 独立 ExceptionNO 枚举来源确认 loadAccessFault=5/hardwareError=19 |
| S-PARENT-IDRESP-RESP-1 | out-of-domain | 父级路由责任（Scala 439-441/设计 §3.2），不在本 DUT 顶层端口范围 | 父级 LoadQueueUncache 层合同与定向实验确认 idResp/resp 先后关系 |

## 后续实验映射

- S-RESET-EXC-1：等独立复位合同补入 FC-RESET-EXC 后开启 S-RESET-EXC；当前 S-RESET-STAGES 只比较主状态与至少一个时钟沿后的 io_exception_valid，明确排除复位首拍异常负载。
- S-AGE-CANCEL-1 / S-AGE-ISSUE-1：先取得独立 RobPtr/isNotAfterSlot/RedirectLevel 合同与独立 160 项环形年龄 oracle，再对合法半环窗口（含 159→160 边界与 former/latter）重算期望；现有 S-AGE-CANCEL、S-AGE-ISSUE、S-ISSUE-MMIO 的 PASS 只证明与推断判据一致。
- S-PENDING-REG-1：取得 GatedRegNext/utility 定义或独立复位首沿合同；当前 S-ISSUE-MMIO/S-AGE-ISSUE 已覆盖输入改变同拍忽略/下一拍生效的一级相位，但复位初值在合法端口协议下不可单独观察。
- S-ID-STATE-1 / S-PARENT-IDRESP-RESP-1：合法窗口由 S-ID-BIND/S-ID-REJECT 覆盖；窗口外匹配 idResp、idResp×writeback 同拍与父级 idResp/resp 先后关系需由父级/总线合同确认，若确认可达再做定向实验。
- S-WAKE-CURRENT-FLUSH-1 / S-OUT-CURRENT-FLUSH-1：现有 S-WAKE-CANCEL、S-OUT-CANCEL、S-FLUSH-WAKE-OUT 已用公开 valid/handshake、allocated、下一拍 exception 区分相位并成对控制；待独立 LDU/ROB 消费者合同确认同拍取消行为是否合法。
- S-RESP-STATE-1：合法延迟路径由 S-RESP-SAVE/S-RESP-CANCEL 覆盖；零延迟/提前/重复 response 需独立总线合同确认可达后由上层定向实验验证。
- S-EXC-MAP-1：补齐独立 ExceptionNO 定义后复核 S-RESP-SAVE、S-OUT-DATA、S-EXCEPTION-PAYLOAD 的位映射。
