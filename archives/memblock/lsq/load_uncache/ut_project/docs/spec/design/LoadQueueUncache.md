
# LoadQueueUncache 设计规格

## 1. 本次 DUT、输入与版本

本次验证对象是 `LoadQueueUncache` 顶层（生成 RTL 模块 `LoadQueueUncache/LoadQueueUncache.sv:46`，Chisel 定义
`LoadQueueUncache/LoadQueueUncache.scala:277`，在 `LoadQueue.scala:229-233` 中作为 `uncacheBuffer` 实例化）。
输入闭包为 `LoadQueueUncache/filelist.f` 登记的 22 个 SystemVerilog 文件（顶层、`UncacheEntry.sv` 与
`UncacheEntry_1..15.sv`、`BitMapFreeList_3.sv`、`Arbiter16_LqPtr.sv`、`FastArbiter_2.sv`、
`TwoLevelRRArbiter_1.sv`、`PipelineRegModule.sv`），另有 Scala 源文件 `LoadQueueUncache.scala`、
`LoadQueue.scala` 作为结构依据。每个 RTL 输入的 SHA-256 已登记在
`ut_project/results/input_inventory.json`，本阶段未覆盖该文件；`UTProject(action="inspect")` 返回
`document_mode: derive`、`documents: {}`。

工程入口沿用 scaffold 产物：`ut_project/workspace.json`（schema 2，DUT `LoadQueueUncache`，testbench
`loadqueueuncache`，环境 `env/__init__.py`，测试目录 `tests`，设计规格与验证规格分别为
`docs/spec/design/LoadQueueUncache.md`、`docs/spec/verification/LoadQueueUncache.md`），`toffee.toml` 的
`dut_package = "dut"`，`pytest.ini` 注册 `scenario` 与 `selftest` 标记。

参数与位宽由生成的 RTL 端口和 Chisel 源推断（RTL 顶层没有 SV 参数列表），属于候选配置而非已确认参数合同：
`LoadPipelineWidth=3`（`io_req_0..2`、`io_bypass_0..2`）、`LoadUncacheBufferSize=16`（16 个
`UncacheEntry` 实例）、`XLEN=64`、`VLEN=128`（`bypass.s2Resp.data` 为 128 位）、ROB 指针 8 位 value 加
flag/isFormer（ROB 160）、LQ 指针 7 位 value 加 flag（LQ 120）、FTQ 6 位 value 加 flag 与 5 位 offset、请求
`vaddr` 50 位、`fullva`/`gpaddr` 64 位、`paddr` 48 位、`mask` 16 位、`mid` 7 位、`sid` 4 位。

资料版本存在冲突，保留两侧证据、不自动按 RTL 或任一文档改平：

- `verification__README.md` 与 `verification__plan.md` 绑定基线 `public-a0c2a26cb`（DefaultConfig）。
- `design__README.md` 的映射表绑定基线 `public-e716c7658`（DefaultConfig、单核、CHI E.b、OpenLLC、
  `--fpga-platform --reset-gen`）。
- 本轮真实绑定身份以 `input_inventory.json` 中的 RTL 文件哈希为准；上述基线差异作为待用户确认项保留。

提供的设计/验证文档均为验证侧整理而非设计 owner 批准：`design__README.md` 声明“未声明设计 owner 批准”，
`design__load-queue-uncache.md` 标注“NOT_PASS、尚未验收”。因此本阶段所有行为来源均为 `inferred` 或
`open`，尚无 `confirmed` 独立依据；结构化 `behavior_groups`、`requirements` 与 `checkpoints` 由后续独立
阶段补全。

```yaml
kind: design
dut: LoadQueueUncache
behavior_groups:
  - id: G-SORT-FILTER
    behavior: "3 路有效 req 按真实 ROB slot 年龄从老到新排序，并按 redirect、异常位、need_rep/cause 及 NC/MMIO 属性过滤候选项；被过滤项不得建立 entry 或产生总线/rollback/异常输出。"
    source: "LoadQueueUncache/design__load-queue-uncache.md (section 2 排序、过滤、容量和rollback)"
    responsibility: "本层 LoadQueueUncache 的输入准入、排序与过滤；LDU/ROB 保证 req 编码与年龄身份，前端承接被过滤项的后续处理。"
    requirements: [LQU-SORT, LQU-FILTER]
  - id: G-ALLOC-CAPACITY
    behavior: "通过过滤的请求按压缩顺序由真实 BitMapFreeList_3 分配唯一 4 位 entry slot；可用槽位不足时拒绝请求且不得静默丢弃或建立隐藏 entry。"
    source: "LoadQueueUncache/design__load-queue-uncache.md (section 2 排序、过滤、容量和rollback)"
    responsibility: "本层 entry 分配与容量拒绝；回收依赖真实 FreeList 延迟与预分配状态，前端/ROB 执行 rollback 恢复。"
    requirements: [LQU-ALLOC, LQU-CAPACITY]
  - id: G-ROLLBACK
    behavior: "容量拒绝时选择最老被拒绝项，保留 ROB/FTQ/RVC/level 恢复身份，按当前/前两拍 redirect 过滤后输出 rollback；文档所述 checkpoint 字段在顶层 io_rollback_bits_* 端口缺失。"
    source: "LoadQueueUncache/design__load-queue-uncache.md (section 2 排序、过滤、容量和rollback)"
    responsibility: "本层 rollback 身份与过滤输出；checkpoint 保留字段是否属于本层接口保留为未证明缺口，前端/ROB 承接恢复动作。"
    requirements: [LQU-ROLLBACK]
  - id: G-BUS-ARB-PIPE
    behavior: "MMIO 遵循 ROB pendingPtr 许可并在存在活动 mmioSelect 时优先；NC 经 FastArbiter_2 与两级轮询仲裁选择等待者；弹性总线寄存器区分内部接受与外部握手，保持未握手 payload 且 flush 接常量 false。"
    source: "LoadQueueUncache/design__load-queue-uncache.md (section 3 MMIO优先、NC仲裁和总线寄存器)"
    responsibility: "本层 uncache.req 出口仲裁与弹性总线寄存器；外部 uncache 代理生成响应并分配 SID，ROB 提供 pendingPtr 许可。"
    requirements: [LQU-ARB, LQU-PIPE]
  - id: G-RESP-ROUTE
    behavior: "idResp.mid 只路由到匹配 entry 并绑定其 sid；resp 按 sid 匹配等待该 sid 的 entry 并写回 data/error，允许外部合并；response 完成后 SID 可重用且不得覆盖尚未消费的旧 data/error。"
    source: "LoadQueueUncache/design__load-queue-uncache.md (section 4 mid/sid、合并与SID重用的边界)"
    responsibility: "本层 mid/sid 绑定与 resp 路由；外部代理拥有 mid→sid 映射与 SID 分配策略，SID 重用独立依据（上游 Uncache.scala）尚未取得。"
    requirements: [LQU-ID, LQU-REUSE]
  - id: G-WAKE-BYPASS
    behavior: "同类 wakeup 按 entry 低索引优先且每拍至多输出一个 valid-only；3 路 bypass 按 lqIdx 与 NC/MMIO replay 类型匹配实际 Out 有效 entry，s1 返回 48 位 paddr、s2 返回 128 位复制 data 与错误，重复 lane 命中同一 entry 只消费一次。"
    source: "LoadQueueUncache/design__load-queue-uncache.md (section 5 wakeup、bypass、消费与异常)"
    responsibility: "本层 wakeup 仲裁与 bypass 响应；LDU 负责实际消费时机与重放策略。"
    requirements: [LQU-WAKE, LQU-BYPASS]
  - id: G-EXCEPTION
    behavior: "数据消费后汇聚原 uop 异常向量与元信息（robIdx、vaddr、isHyper、gpaddr、isForVSnonLeafPTE）；同拍多 entry 按低索引优先只输出一个。"
    source: "LoadQueueUncache/design__load-queue-uncache.md (section 5 wakeup、bypass、消费与异常)"
    responsibility: "本层 exceptionInfo 汇聚输出；父块与相邻 ExceptionInfoGen 承接后续汇聚选择，gpaddr 位宽合同未确认。"
    requirements: [LQU-EXCEPTION]
  - id: G-RESET-FLUSH
    behavior: "复位清空本层保存状态、16 个 entry 及总线/bypass/rollback 在途义务；redirect（当前与前两拍）按 entry 所在阶段取消或延迟释放匹配的在途义务；顶层不存在 flush 输入端口。"
    source: "LoadQueueUncache/design__load-queue-uncache.md (section 1 实际接口和主要义务)"
    responsibility: "本层复位与 redirect 取消响应；复位有效沿、在途取消终态及 flush 是否应为本层接口均未在提供资料中定义。"
    requirements: [LQU-RESET, LQU-FLUSH]
  - id: G-IDLE
    behavior: "io.rob.mmioBusy 反映本层是否存在需 ROB 等待的 MMIO 在途事务；禁用输入和非匹配 bypass 不得制造事务或有效 payload。"
    source: "LoadQueueUncache/design__load-queue-uncache.md (section 1 实际接口和主要义务)"
    responsibility: "本层 mmioBusy 状态输出与空闲/禁用输入副作用约束；mmioBusy 的精确定义与跳变延迟待确认。"
    requirements: [LQU-IDLE]
  - id: G-OBSERVABILITY
    behavior: "核对实际导出端口与独立语义：req/resp 无 ready 端口、exceptionInfo.gpaddr 为 64 位而文档称 50 位、uncache.req.data 在生成件接常量 0。"
    source: "LoadQueueUncache/LoadQueueUncache.sv"
    responsibility: "本层观察精度与导出缺口登记；不按现有端口缩小要求，缺字段与冲突保持 open 并由用户/设计负责人确认。"
    requirements: [LQU-OBS-READY, LQU-OBS-GPADDR, LQU-OBS-REQDATA]
requirements:
  - id: LQU-RESET
    statement: "复位清空本层保存状态、16 个 entry 及总线/bypass/rollback 在途义务，并使所有有效输出回到无效状态；在途事务的取消终态未在提供资料中定义。"
    precondition: "复位信号有效（clock/reset 顶层输入）；任意在途事务状态。"
    observation: "复位沿前后 io_uncache_req_valid、io_mmioWakeup_valid、io_ncWakeup_valid、io_bypass_*_s1Resp_valid、io_bypass_*_s2Resp_valid、io_rollback_valid、io_exceptionInfo_valid、io_rob_mmioBusy 及后续新事务。"
    timing: "复位有效沿、生效与释放的周期关系在提供资料中未定义。"
    source: "LoadQueueUncache/LoadQueueUncache.sv"
    basis: open
    next_action: "向设计负责人确认复位有效沿、同步/异步属性及在途 entry/总线/bypass/rollback 的终态；当前不得声称已定义。"
  - id: LQU-SORT
    statement: "对当拍有效 req lane 按真实 ROB slot 年龄从老到新排序，年龄使用 flag+value+isFormer 回绕身份；同年龄 former 先于 latter，同年龄同序按输入 lane 编号稳定排序。"
    precondition: "3 路 io_req_0..2 的 valid/bits 按 LDU 实际编码；年龄来自完整 ROB 指针身份而非普通整数。"
    observation: "排序结果通过后续分配 entry 的 robIdx/lqIdx 身份、uncache.req 顺序、rollback 及 wakeup/bypass 行为间接观察；顶层无直接排序列表端口。"
    timing: "同一拍内组合排序，作用当拍有效 lane。"
    source: "LoadQueueUncache/LoadQueueUncache.scala"
    basis: inferred
    next_action: "向设计负责人或权威微架构规格确认年龄比较与同年龄排序规则；当前仅为 RTL/整理文档候选。"
  - id: LQU-FILTER
    statement: "按 redirect、uop 保留异常位、need_rep 且非 C_UNCACHE 原因及 NC/MMIO 属性过滤候选项；被过滤项不得建立 entry、发出 uncache.req、产生 rollback 或 exceptionInfo。设计文档 §2 称过滤当前或上一拍 redirect，§6 称两拍 redirect 窗口，窗口存在来源差异。"
    precondition: "req 合法编码；过滤条件取自当拍 io_redirect 与 req_bits 各字段。"
    observation: "io_uncache_req_valid、io_rollback_valid、io_exceptionInfo_valid 及 entry 是否占用；合法输入下被过滤项不得出现在上述有效输出中。"
    timing: "当拍过滤；须与容量拒绝区分，不把其他原因过滤的 load 记为容量 nack。"
    source: "LoadQueueUncache/design__load-queue-uncache.md"
    basis: inferred
    next_action: "确认各过滤条件与 redirect/异常优先关系，并确认过滤 redirect 窗口是当前/上一拍还是当前/前两拍；当前为从 RTL 与整理文档推断。"
  - id: LQU-ALLOC
    statement: "通过过滤的项按压缩顺序由真实 BitMapFreeList_3 分配唯一 4 位 entry slot；分配与 canAllocate 依据真实 freelist 状态，不按数量近似；回收来自数据消费或 entry.flush，多原因合并一次并经过真实 FreeList 延迟与预分配等待后才可重用。"
    precondition: "存在通过过滤的合法请求且 freelist 有可用槽位；同拍可能发生回收。"
    observation: "所分配槽位通过对应 entry 后续 uncache.req/wakeup/bypass/exceptionInfo 身份间接观察；顶层无 spare/validCount 端口。"
    timing: "同拍 allocate 与 free 的优先级/延迟由真实 freelist 状态转移决定。"
    source: "LoadQueueUncache/LoadQueueUncache.scala"
    basis: inferred
    next_action: "确认 entry 槽位身份的可观察路径及回收延迟；若消费者需要直接槽位输出则记录导出缺口。"
  - id: LQU-CAPACITY
    statement: "当 FreeList 不能容纳全部被接受请求时，不得静默丢弃或超额分配；必须选择最老被拒绝项产生 rollback，且被拒绝项不得建立隐藏 entry。"
    precondition: "合法请求数量超过当前可用槽位（含余 0/1/2、16 项满池、回收等待、并发 allocate/free 等）。"
    observation: "io_rollback_valid/bits_* 与后续 entry 行为；容量耗尽由逐拍占用状态推断，无直接空闲计数端口。"
    timing: "拒绝与 rollback 产生的具体周期关系待确认。"
    source: "LoadQueueUncache/design__load-queue-uncache.md"
    basis: inferred
    next_action: "确认容量拒绝的精确触发、rollback 周期选择和可接受多轮池行为。"
  - id: LQU-ROLLBACK
    statement: "rollback 输出恢复身份（ftqIdx flag/value、ftqOffset、isRVC、level、robIdx flag/value/isFormer），按当前/前两拍 redirect 过滤已取消项；文档声称的 checkpoint 字段在顶层 io_rollback_bits_* 端口不存在。"
    precondition: "发生容量拒绝且最老被拒绝项未被 redirect 过滤；或处于文档所述 redirect 过滤窗口。"
    observation: "io_rollback_valid 及 io_rollback_bits_ftqIdx_flag/ftqIdx_value/ftqOffset/isRVC/level/robIdx_flag/robIdx_value/robIdx_isFormer 实际端口。"
    timing: "容量不足同拍或契约周期内有效；redirect 前两拍过滤的时间关系待确认。"
    source: "LoadQueueUncache/LoadQueueUncache.sv"
    basis: open
    next_action: "确认 rollback 触发时序、redirect 过滤窗口，以及 checkpoint 是否应为本层保留字段；不得按现有端口缩小文档要求。"
  - id: LQU-ARB
    statement: "MMIO 与 NC 共享 io_uncache.req 出口时，MMIO 仅在 io_rob.pendingPtr 许可下参与；存在任何活动 mmioSelect 时内部路径优先 MMIO，即使当前无 MMIO req.valid 也阻止新 NC 进入；否则 NC 按两级轮询仲裁（FastArbiter_2 + TwoLevelRRArbiter_1/Arbiter16_LqPtr）：组内优先上次握手位置后方第一个旧等待者，候选撤回时回退当前最低有效索引；组间初始偏好高组，两组并存后在实际内部接受时偏向另一有请求组。总线请求 cmd 固定 M_XRD=0，mask 为 8 位导出（请求输入 mask 为 16 位，映射待确认）。"
    precondition: "至少一个 entry 处于可发请求状态；MMIO 需 ROB pendingPtr 许可；请求可被外部 io_uncache_req_ready 反压。"
    observation: "io_uncache_req_valid/bits_robIdx*/cmd/addr/vaddr/data/mask/id/nc/memBackTypeMM 与 io_uncache_req_ready 握手；内部仲裁选择通过被发出请求的身份观察。"
    timing: "按拍仲裁；valid 在 ready 为低时保持，在 valid&&ready 沿完成外部接受。"
    source: "LoadQueueUncache/design__load-queue-uncache.md"
    basis: inferred
    next_action: "确认 MMIO 优先与 pendingPtr 许可的精确时序、8 位总线 mask 与 16 位输入 mask 的映射；多 MMIO selector 边界（历史 LQU-MMIO-IF-001）需负责人确认可达性与处置。"
  - id: LQU-PIPE
    statement: "弹性总线寄存器 PipelineRegModule 区分内部接受与外部握手：entry 已进入等待 response 时寄存器可继续阻塞；redirect 不得删除已捕获请求；MMIO 优先变化不得改写已缓冲 NC 请求；flush 输入接常量 false。"
    precondition: "已有请求被内部捕获而外部 io_uncache_req_ready 未握手，或期间发生 redirect/优先级变化。"
    observation: "io_uncache_req_valid/bits 在 ready 低时的保持与握手变化；搭配 entry 等待状态通过 bypass/wakeup 观察。"
    timing: "valid/bits 在未握手期间逐拍保持，握手后释放；内部接受与外部握手分离的精确周期待确认。"
    source: "LoadQueueUncache/PipelineRegModule.sv"
    basis: inferred
    next_action: "确认弹性寄存器内部接受与外部握手契约及 redirect 下已捕获请求的保留规则。"
  - id: LQU-ID
    statement: "idResp.mid 只路由到匹配 entry 并绑定其 slaveId/sid；resp 按 slaveId.valid 及 sid 匹配等待该 sid 的 entry 并写回 data/error/nderr；7 位 mid 超出 0..15 的取值属协议外域，不应误路由到合法 entry；需检查未匹配 sid、已取消但尚待回包映射与乱序返回，重复/无对应事务 response 属协议域单列。"
    precondition: "外部代理按协议返回 idResp 与 resp；SID 分配策略由外部代理拥有。"
    observation: "输入 io_uncache_idResp_valid/mid/sid、io_uncache_resp_valid/data/id/error/nderr；结果通过 io_bypass_*_s2Resp_* 及 io_exceptionInfo_* 观察。"
    timing: "idResp/resp 接收后更新对应 entry 的周期关系待核对（同拍或下一拍）。"
    source: "LoadQueueUncache/design__load-queue-uncache.md"
    basis: inferred
    next_action: "确认 mid/sid 绑定与 resp 路由的精确拍延迟及协议外 mid 行为。"
  - id: LQU-WAKE
    statement: "MMIO/NC 两类 wakeup 分别仲裁，低 entry 索引优先，同一拍至多输出一个 wakeup；仅当对应 entry 的 Out 实际有效时置 valid，未获仲裁者保持等待；wakeup 携带 lqIdx flag/value 身份。"
    precondition: "entry 已完成响应并可输出；存在一个或多个同类等待 wakeup 的 entry。"
    observation: "io_mmioWakeup_valid/bits_flag/bits_value 与 io_ncWakeup_valid/bits_flag/bits_value。"
    timing: "entry 可输出与 wakeup 有效沿的相位关系待确认；低索引占用时高索引不得提前唤醒。"
    source: "LoadQueueUncache/LoadQueueUncache.scala"
    basis: inferred
    next_action: "确认 wakeup 优先级固定为低索引还是可切换，以及取消 entry 的可见性约束。"
  - id: LQU-BYPASS
    statement: "3 路 bypass 按 lqIdx 与 isNCReplay/isMMIOReplay 匹配实际 Out 有效的 entry；s1 返回 48 位 paddr，s2 返回 128 位 data（64 位响应复制两份）及 nderr/derr；不比较无效 payload；多 lane 命中同一 entry 只消费/释放一次但每 lane 各有响应。"
    precondition: "io_bypass_k_s0Req_valid 合法且对应 entry 的 Out 有效；lqIdx/replay 类型匹配。"
    observation: "io_bypass_0..2_s1Resp_valid/bits_paddr 与 io_bypass_0..2_s2Resp_valid/bits_data/nderr/derr。"
    timing: "设计文档称 s0 命中在边沿 N 接受，N 后 s1.valid/paddr 有效，N+1 后 s2.valid/data/error 有效；固定拍数待独立确认。"
    source: "LoadQueueUncache/LoadQueueUncache.sv"
    basis: inferred
    next_action: "确认 s0Req→s1/s2 的固定拍数、重复 lane 的消费语义及无效 payload 的比较规则。"
  - id: LQU-EXCEPTION
    statement: "数据消费后汇聚原 uop 异常向量（10 位）与元信息（robIdx 含 isFormer、vaddr 64 位来自 fullva 而非 50 位请求 vaddr、isHyper、gpaddr、isForVSnonLeafPTE）；同拍多 entry 按低索引优先只输出一个，未获选信息不得视为已上报。"
    precondition: "entry 完成数据消费且携带异常/元信息；可能存在同拍多个候选。"
    observation: "io_exceptionInfo_valid 及 bits_robIdx*/exceptionVec_*/vaddr/isHyper/gpaddr/isForVSnonLeafPTE 实际端口；实际 gpaddr 为 64 位。"
    timing: "设计文档称数据被 bypass 消费的同一边沿后产生；保持/脉冲语义待确认。"
    source: "LoadQueueUncache/LoadQueueUncache.sv"
    basis: inferred
    next_action: "确认异常汇聚优先级、输出时序及 gpaddr 位宽与截断合同（见 LQU-OBS-GPADDR）。"
  - id: LQU-FLUSH
    statement: "redirect（当前与前两拍）按 entry 所在阶段取消/释放匹配的在途义务，可能立即释放或延迟到回包；顶层不存在 flush 输入端口，设计文档所述 flush 行为不可通过端口驱动。"
    precondition: "io_redirect_valid 及 bits_level/robIdx* 输入；在途 entry 或已捕获总线请求。"
    observation: "io_redirect_* 输入下 io_uncache_req_*、io_*Wakeup_*、io_bypass_*、io_rollback_*、io_exceptionInfo_* 的变化与 entry 释放行为。"
    timing: "redirect 生效沿与不同 entry 阶段的释放延迟未定义。"
    source: "LoadQueueUncache/design__load-queue-uncache.md"
    basis: open
    next_action: "向设计负责人确认 redirect 取消边界、生效沿与已发/未发请求的处理；确认 flush 是否应为本层接口。"
  - id: LQU-REUSE
    statement: "外部 response 完成后 SID 可重用；旧 LQ entry 尚未被消费前，新同号 SID 的后续 response 不得覆盖旧 data/error。"
    precondition: "外部代理在旧 entry 消费前将同一 sid 分配给新事务并返回响应（合法重用）。"
    observation: "io_uncache_resp_* 序列与对应 io_bypass_*_s2Resp_*、io_exceptionInfo_* 结果。"
    timing: "重用窗口跨旧 entry 消费与新响应到达；具体边界待确认。"
    source: "LoadQueueUncache/design__load-queue-uncache.md"
    basis: open
    next_action: "提供上游 Uncache.scala 及其 SID 分配/回包合同作为独立来源后确认；历史 LQU-SID-001 需在当前 RTL 重新核对。"
  - id: LQU-IDLE
    statement: "io.rob.mmioBusy 反映本层是否存在需 ROB 等待的 MMIO 在途事务；无此类在途事务时为低，存在时为高。"
    precondition: "存在或不存在活动 MMIO 事务（request/response/bypass 在途）。"
    observation: "io_rob_mmioBusy 单比特输出及其随事务状态的变化。"
    timing: "随活动 MMIO 状态跳变的精确周期/延迟待确认。"
    source: "LoadQueueUncache/LoadQueueUncache.sv"
    basis: inferred
    next_action: "确认 mmioBusy 的精确定义（只含 MMIO 还是含 NC）和有效范围。"
  - id: LQU-OBS-READY
    statement: "当前生成顶层不含 io_req_*_ready 与 io_uncache_resp_ready 端口（已被常量化删除），因此无输入侧背压观察点，本层不承担依 ready 接收的义务；真实上游是否要求背压需确认。"
    precondition: "任意 req/resp 输入拍。"
    observation: "顶层端口清单无 req/resp 的 ready 字段；仅 io_uncache_req_ready 是输入握手信号。"
    timing: "输入在拍沿即被采样，无 ready 门控。"
    source: "LoadQueueUncache/LoadQueueUncache.sv"
    basis: open
    next_action: "确认上游 LDU/代理是否存在会被删除的背压约束；若需要则要求提供导出点。"
  - id: LQU-OBS-GPADDR
    statement: "设计整理文档称 exceptionInfo.gpaddr 仅 50 位并按配置截断，但实际顶层 io_exceptionInfo_bits_gpaddr 为 64 位且直接取自 entry 的 64 位 gpaddr；两处不一致。"
    precondition: "entry 产生异常汇聚输出。"
    observation: "io_exceptionInfo_bits_gpaddr 实际端口为 64 位。"
    timing: "同异常汇聚输出时序。"
    source: "LoadQueueUncache/design__load-queue-uncache.md"
    basis: open
    next_action: "向设计负责人确认 gpaddr 的语义位宽/截断合同；保留文档与端口两侧证据，不按 RTL 改小要求。"
  - id: LQU-OBS-REQDATA
    statement: "io.uncache.req.bits.data 在 Chisel 侧为 DontCare 并在生成件接常量 0，不能作为有效 store 数据观察；消费者若需要该数据需独立依据。"
    precondition: "任意 uncache 请求输出。"
    observation: "io_uncache_req_bits_data 为 64 位输出，生成功能理解中固定为 0。"
    timing: "同请求输出拍。"
    source: "LoadQueueUncache/LoadQueueUncache.sv"
    basis: open
    next_action: "确认该字段是否被下游消费者需要；当前仅作为常量观察点登记，不当作真实数据。"
checkpoints:
  - id: C-RESET
    requirement: LQU-RESET
    stimulus: "在空闲、保存中、总线缓冲、等待响应/唤醒/bypass/rollback 等不同在途状态施加复位，随后以新身份事务重建并完整消费。"
    observation: "复位沿前后 io_uncache_req_valid、io_mmioWakeup_valid、io_ncWakeup_valid、io_bypass_*_s1Resp_valid、io_bypass_*_s2Resp_valid、io_rollback_valid、io_exceptionInfo_valid、io_rob_mmioBusy 及后续新事务输出，并记录复位有效沿与释放周期。"
    comparison: "对照复位合同核对有效输出终态与后续新事务不继承旧身份；复位有效沿和终态尚未确认，确认前仅记录现象，不得判 PASS。"
    fields: "io_uncache_req_valid、io_mmioWakeup_valid、io_ncWakeup_valid、io_bypass_0..2_s1Resp_valid、io_bypass_0..2_s2Resp_valid、io_rollback_valid、io_exceptionInfo_valid、io_rob_mmioBusy 及后续新事务输出"
    phase: "复位有效沿前后及释放后首个新事务拍；具体生效沿与同步/异步属性未确认"
    oracle: "复位合同（待设计负责人确认）与独立事务身份账本"
    completion: "在复位生效沿后确认全部有效输出终态并按新身份完整消费；终态未确认前保持 open，不计入通过"
  - id: C-SORT
    requirement: LQU-SORT
    stimulus: "在 3 路 io_req_0..2 提交不同 ROB slot 年龄组合，覆盖六种 lane 排列、稀疏有效、same-entry former/latter、相同年龄与 ROB 160 回绕。"
    observation: "经后续 entry 的 uncache.req 身份（robIdx）、rollback 恢复身份及 wakeup/bypass 的 lqIdx 顺序间接观察排序结果；顶层无直接排序列表端口。"
    comparison: "按独立 ROB slot 年龄序（flag/value/isFormer 回绕，同年龄 former 先于 latter，同年龄同序按较小 lane）预测顺序，逐身份与实际请求/恢复顺序比较；内部排序列表不可直接观察处保留盲区。"
    fields: "io_uncache_req_bits_robIdx_flag/value、io_rollback_bits_robIdx_flag/value、io_*Wakeup_bits_flag/value、io_bypass_*_s2Resp_* 对应身份（间接观察）"
    phase: "当拍 io_req_0..2 有效采样沿；排序结果在后续分配/请求/恢复拍体现"
    oracle: "独立 ROB slot 年龄序（flag+value 回绕、isFormer 优先、同年龄按较小 lane）"
    completion: "覆盖六种排列、稀疏、same-entry former/latter、同年龄与回绕，逐身份比较全部已接受请求且无遗漏或重复"
  - id: C-FILTER
    requirement: LQU-FILTER
    stimulus: "构造 redirect（设计文档 §2 称当前/上一拍、§6 称两拍窗口，差异待确认）、10 个异常位非零、need_rep 与 C_UNCACHE cause 组合、NC/MMIO/非二者属性等合法输入。"
    observation: "io_uncache_req_valid/bits_robIdx、io_rollback_valid、io_exceptionInfo_valid 及后续 entry 占用后果；核对被过滤项不出现在任何有效输出中。"
    comparison: "按独立过滤规则预测准入集合，与观察到的请求/唤醒/bypass/rollback/异常身份集合比较，确认被过滤项无 entry 与总线/唤醒/异常副作用，并与容量拒绝区分。"
    fields: "io_uncache_req_valid/bits_robIdx、io_rollback_valid、io_exceptionInfo_valid、io_*Wakeup_*、io_bypass_*"
    phase: "输入拍及后续分配/输出拍；与容量拒绝区分"
    oracle: "独立过滤规则（redirect 当前/前两拍、10 异常位、need_rep/cause、NC/MMIO 属性）"
    completion: "全部过滤条件与组合均有合法输入，确认被过滤项无 entry 及任何有效输出副作用"
  - id: C-ALLOC
    requirement: LQU-ALLOC
    stimulus: "提交 1/2/3 路合格请求、稀疏需求、全部 16 个 entry 槽位覆盖及回收后重用，含同拍 allocate/free，并覆盖数据消费与 entry.flush 回收及多原因合并一次。"
    observation: "通过各 entry 后续 uncache.req 身份（mid/robIdx/addr）、wakeup/bypass/exceptionInfo 的 lqIdx 与 rollback 观察分配后果；顶层无 spare/validCount 端口。"
    comparison: "用独立 FreeList 账本按公开预分配前缀与回收时间合同预测 slot 分配次序和唯一性，核对实际请求身份不重复、不丢失；槽位内部编号不可直接观察处标注盲区。"
    fields: "io_uncache_req_bits_robIdx/id/addr、io_*Wakeup_bits_value、io_bypass_*_s2Resp_*、io_exceptionInfo_bits_robIdx（间接观察）"
    phase: "输入接受后分配拍与后续请求/消费拍；同拍 allocate/free 由真实 freelist 决定"
    oracle: "独立 FreeList 账本（预分配前缀与公开回收时间合同）"
    completion: "覆盖 1/2/3 lane、稀疏需求、16 slot 全覆盖与回收重用，核对分配唯一、不重复不丢失；无 spare/validCount 端口处保留观察盲区"
  - id: C-CAPACITY
    requirement: LQU-CAPACITY
    stimulus: "构造可用槽位余 0/1/2、16 项满池、回收等待、并发 allocate/free、多轮池耗尽等合法请求。"
    observation: "io_rollback_valid/bits_* 与后续 entry 行为；逐拍占用由请求/消费/取消事件推断。"
    comparison: "以独立 FreeList 账本预测可接受数量与被拒绝项集合，核对被拒绝项产生 rollback 且不建立隐藏 entry（后续无对应请求/唤醒/异常），并确认未把其他原因过滤项记为容量 nack。"
    fields: "io_rollback_valid/bits_* 与后续 io_uncache_req_*/wakeup/bypass/exceptionInfo 后果"
    phase: "容量边界拍（余 0/1/2、满池、回收等待、并发 allocate/free、多轮池）"
    oracle: "独立 FreeList 账本预测可接受数量与拒绝项集合"
    completion: "核对被拒绝项产生 rollback、不建立隐藏 entry、未把其他过滤原因记为容量 nack"
  - id: C-ROLLBACK
    requirement: LQU-ROLLBACK
    stimulus: "构造部分/全部拒绝，覆盖 FTQ/RVC/level/ROB 身份、checkpoint 字段，以及当前/前两拍 redirect 过滤、过期反例与 rollback 复用。"
    observation: "io_rollback_valid 与 io_rollback_bits_ftqIdx_flag/ftqIdx_value/ftqOffset/isRVC/level/robIdx_flag/robIdx_value/robIdx_isFormer 实际端口。"
    comparison: "与独立预测的最老被拒绝项恢复身份比较并核对 redirect 过滤结果；checkpoint 字段在顶层端口不存在，保留为未证明缺口，不按现有端口缩小要求。"
    fields: "io_rollback_valid、io_rollback_bits_ftqIdx_flag/value、ftqOffset、isRVC、level、robIdx_flag/value/isFormer"
    phase: "容量拒绝同拍或合同周期；redirect 过滤窗口为当前/前两拍"
    oracle: "独立预测的最老被拒绝项恢复身份与 redirect 过滤规则"
    completion: "覆盖部分/全部拒绝、FTQ/RVC/level/ROB 身份、redirect 过期反例与复用；checkpoint 字段缺失保留未证明缺口"
  - id: C-ARB
    requirement: LQU-ARB
    stimulus: "构造 MMIO pendingPtr 许可/不许可、活动 mmioSelect 有无、NC 低/高组等待、候选撤回、连续请求与外部 ready 背压组合。"
    observation: "io_uncache_req_valid/bits_robIdx*/cmd/addr/vaddr/data/mask/id/nc/memBackTypeMM 与 io_uncache_req_ready 握手；被发出请求身份反映仲裁选择。"
    comparison: "按独立仲裁模型（MMIO 许可与优先、NC 两级轮询等待者序列）预测应发请求身份与保持行为，与握手拍输出逐项比较；多 MMIO selector 边界单列待确认。"
    fields: "io_uncache_req_valid/bits_robIdx_flag/value/cmd/addr/vaddr/data/mask/id/nc/memBackTypeMM、io_uncache_req_ready"
    phase: "每拍仲裁；valid 在 ready 低时保持，valid&&ready 上升沿完成外部接受"
    oracle: "独立仲裁模型（MMIO pendingPtr 许可与 mmioSelect 优先、NC 两级轮询等待者序列）"
    completion: "覆盖低/高组、候选撤回、连续请求、背压及 MMIO 等待/发起/消费；多 MMIO selector 边界单列待确认"
  - id: C-PIPE
    requirement: LQU-PIPE
    stimulus: "构造总线寄存器空/满、外部 ready 阻塞保持、同拍换入换出、阻塞期间 redirect 与 MMIO 优先级变化。"
    observation: "io_uncache_req_valid/bits 在 ready 低时的逐拍保持与握手释放，以及搭配 entry 状态经 bypass/wakeup 观察的后果。"
    comparison: "按弹性寄存器独立模型核对已捕获 payload 在阻塞期间保持不变、redirect 不删除已捕获请求、MMIO 优先变化不改写已缓冲 NC 请求；内部接受与外部握手分离周期待确认。"
    fields: "io_uncache_req_valid/bits_*（含 robIdx/cmd/addr/vaddr/data/mask/id/nc/memBackTypeMM）及 ready 握手；entry 后果经 bypass/wakeup"
    phase: "valid 未握手期间逐拍保持；内部接受与外部握手分离周期待确认"
    oracle: "独立弹性寄存器模型（空/满、同拍换入换出、redirect 不删除已捕获项、MMIO 优先变化不改写缓冲 NC）"
    completion: "核对阻塞保持、同拍换入换出、redirect 保留已捕获请求与优先级变化不改写；内部接受/外部握手精确周期待确认"
  - id: C-ID
    requirement: LQU-ID
    stimulus: "遍历完整 7 位 mid 与 4 位 sid 取值、多个 mid 共用同一 sid 合并、未匹配 sid、已取消待回包映射、乱序返回、协议外 mid（0..15 之外）与协议域重复/无对应事务 response。"
    observation: "输入 io_uncache_idResp_valid/mid/sid、io_uncache_resp_valid/data/id/error/nderr；结果经 io_bypass_*_s2Resp_* 与 io_exceptionInfo_* 观察。"
    comparison: "以独立代理账本预测 mid→sid 绑定与 resp 按 sid 路由/合并结果，逐项比较写回 data/error 与消费输出；协议外 mid 不得误路由到合法 entry，拍延迟待核对。"
    fields: "io_uncache_idResp_valid/mid/sid、io_uncache_resp_valid/data/id/error/nderr、io_bypass_*_s2Resp_*、io_exceptionInfo_*"
    phase: "idResp/resp 输入拍及后续响应/消费拍；拍延迟待核对"
    oracle: "独立外部代理账本（mid→sid 绑定、按 sid 路由与合并、协议外 mid 不误路由）"
    completion: "覆盖完整 7 位 mid/4 位 sid、合并、未匹配 sid、已取消待回包映射、乱序返回与协议外 mid，核对 data/error 路由与消费结果；重复/无对应事务 response 单列协议域"
  - id: C-WAKE
    requirement: LQU-WAKE
    stimulus: "构造 MMIO/NC 同类多 entry 等待、跨类型同拍、低索引占用、取消同拍可见性及未获仲裁保持。"
    observation: "io_mmioWakeup_valid/bits_flag/bits_value 与 io_ncWakeup_valid/bits_flag/bits_value。"
    comparison: "按独立低索引优先模型预测每拍至多一个 wakeup 及 lqIdx 身份，核对高索引在低索引占用时不提前唤醒、被取消 entry 不提供 Out；相位关系待确认。"
    fields: "io_mmioWakeup_valid/bits_flag/bits_value、io_ncWakeup_valid/bits_flag/bits_value"
    phase: "entry 完成响应后可输出拍；有效沿相位待确认"
    oracle: "独立低索引优先模型与 entry 状态账本"
    completion: "覆盖同类多 entry、跨类型、低索引占用、取消同拍与未获仲裁保持，核对每拍至多一个 wakeup 与身份"
  - id: C-BYPASS
    requirement: LQU-BYPASS
    stimulus: "构造 3 路 bypass s0Req（NC/MMIO、正反匹配、错误 flag/value、已消费/取消 entry、重复 lane 命中同一 entry），并检查 s1/s2 相位。"
    observation: "io_bypass_0..2_s1Resp_valid/bits_paddr 与 io_bypass_0..2_s2Resp_valid/bits_data/nderr/derr。"
    comparison: "以独立 entry 账本预测匹配与消费，核对 s1 paddr、s2 128 位复制 data 与错误字段；重复 lane 仅消费/释放一次但各 lane 各有响应，不比较无效 payload；固定拍数待确认。"
    fields: "io_bypass_0..2_s0Req_valid/bits_lqIdx*/isNCReplay/isMMIOReplay、io_bypass_0..2_s1Resp_valid/bits_paddr、io_bypass_0..2_s2Resp_valid/bits_data/nderr/derr"
    phase: "s0 命中沿 N 接受，N 后 s1.valid/paddr，N+1 后 s2.valid/data/error；固定拍数待确认"
    oracle: "独立 entry 账本与匹配规则（lqIdx/类型/Out 有效）"
    completion: "覆盖三 lane、NC/MMIO、正反匹配、重复 lane 消费一次、128 位复制与错误；不比较无效 payload"
  - id: C-EXCEPTION
    requirement: LQU-EXCEPTION
    stimulus: "构造无错与 10 个异常位组合、vaddr/gpaddr/isHyper/isForVSnonLeafPTE 元信息、同拍多 entry 消费。"
    observation: "io_exceptionInfo_valid 及 bits_robIdx*/exceptionVec_*/vaddr/isHyper/gpaddr/isForVSnonLeafPTE 实际端口（gpaddr 为 64 位）。"
    comparison: "以独立 entry 元信息预测异常向量与元信息并按低索引优先只输出一个，未获选信息不得视为已上报；gpaddr 位宽冲突与脉冲/保持语义保留待确认。"
    fields: "io_exceptionInfo_valid、bits_robIdx_flag/value、exceptionVec_*、vaddr、isHyper、gpaddr、isForVSnonLeafPTE"
    phase: "数据消费同一边沿后产生；脉冲/保持语义待确认"
    oracle: "独立 entry 原元信息与异常向量、低索引优先选择规则"
    completion: "覆盖无错与 10 异常位组合、元信息、同拍多 entry 低索引优先；未获选信息不得视为已上报，gpaddr 位宽冲突保留 open"
  - id: C-FLUSH
    requirement: LQU-FLUSH
    stimulus: "在保存、未发、总线缓冲已接受、等待响应、唤醒/数据阶段施加 redirect（当前/前两拍），含连续取消与跨回绕。"
    observation: "io_redirect_* 输入下 io_uncache_req_*、io_*Wakeup_*、io_bypass_*、io_rollback_*、io_exceptionInfo_* 的变化与 entry 释放后果。"
    comparison: "按独立 redirect 取消模型核对各阶段匹配 entry 被取消或延迟释放且不产生后续有效输出；生效沿与释放延迟未定义、flush 端口不存在，保留 open 不得判 PASS。"
    fields: "io_redirect_valid/bits_level/robIdx_flag/value、io_uncache_req_*、io_*Wakeup_*、io_bypass_*、io_rollback_*、io_exceptionInfo_*"
    phase: "redirect 输入拍（当前/前两拍）及后续释放拍；生效沿与释放延迟未定义"
    oracle: "独立 redirect 取消模型（按 entry 阶段取消/延迟释放）"
    completion: "覆盖保存/未发/缓冲已接受/等待响应/唤醒数据阶段及连续取消、跨回绕；合同未确认前保持 open"
  - id: C-REUSE
    requirement: LQU-REUSE
    stimulus: "在旧 entry 尚未消费时，外部 response 完成后将同一 sid 分配给新事务并返回新 response，覆盖不同 sid/data/error 组合及正常回收后重用。"
    observation: "io_uncache_resp_* 序列与对应 io_bypass_*_s2Resp_*、io_exceptionInfo_* 结果。"
    comparison: "以独立代理 SID 分配账本核对旧 entry 保持原 data/error/异常不被新同号 sid 响应覆盖且新事务正常完成；SID 重用独立依据（上游 Uncache.scala）缺失，保留 open。"
    fields: "io_uncache_resp_valid/data/id/error/nderr、io_bypass_*_s2Resp_bits_data/nderr/derr、io_exceptionInfo_*"
    phase: "旧 entry 未消费窗口内新同号 sid 响应到达拍与旧 entry 消费拍"
    oracle: "独立代理 SID 分配账本与旧 entry 数据保持规则（待上游 Uncache.scala 合同确认）"
    completion: "核对旧 data/error/异常不被新同号 sid 响应覆盖且新事务正常完成；独立依据缺失前保持 open"
  - id: C-IDLE
    requirement: LQU-IDLE
    stimulus: "构造空/占用/满池状态、禁用输入（valid=0）及非匹配 bypass，并推进合法 pipeline。"
    observation: "io_rob_mmioBusy 单比特输出随活动 MMIO 事务（request/response/bypass 在途）的变化，以及无有效输出与无副作用。"
    comparison: "按独立活动 MMIO 账本预测 mmioBusy 高低，核对禁用输入与非匹配 bypass 不制造事务、不比较无效 payload；精确定义与跳变延迟待确认。"
    fields: "io_rob_mmioBusy、io_uncache_req_valid、io_*Wakeup_valid、io_bypass_*_s1Resp_valid/s2Resp_valid、io_rollback_valid、io_exceptionInfo_valid"
    phase: "空/占用/满池状态及事务状态跳变拍；精确跳变延迟待确认"
    oracle: "独立活动 MMIO 事务账本与禁用输入无副作用规则"
    completion: "核对 mmioBusy 随活动 MMIO 状态变化、禁用输入与非匹配 bypass 不制造事务、不比较无效 payload"
  - id: C-OBS-READY
    requirement: LQU-OBS-READY
    stimulus: "核对顶层端口清单与实际生成接口信号；任意 req/resp 输入拍确认不存在 ready 端口。"
    observation: "LoadQueueUncache.sv 顶层端口无 io_req_*_ready 与 io_uncache_resp_ready，仅 io_uncache_req_ready 为输入握手信号。"
    comparison: "对照独立上游接口合同确认是否要求输入背压；当前缺合同保持 open，不以端口现状替代需求，不计入通过。"
    fields: "顶层端口清单：io_req_0..2_*、io_uncache_resp_*（无 ready）、io_uncache_req_ready"
    phase: "静态端口核对与任意 req/resp 输入拍"
    oracle: "上游 LDU/代理接口合同（当前缺失）"
    completion: "取得独立接口合同确认背压义务；缺合同前保持 open 不计入通过"
  - id: C-OBS-GPADDR
    requirement: LQU-OBS-GPADDR
    stimulus: "在 entry 产生异常汇聚输出时核对 io_exceptionInfo_bits_gpaddr 实际位宽与来源。"
    observation: "io_exceptionInfo_bits_gpaddr 实际为 64 位并取自 entry 的 64 位 gpaddr。"
    comparison: "对照设计整理文档 50 位截断声称与实际 64 位端口两侧证据，待设计负责人确认语义位宽/截断合同；当前 open，不按 RTL 改小要求。"
    fields: "io_exceptionInfo_bits_gpaddr（实际 64 位）、entry 内 gpaddr 64 位"
    phase: "异常汇聚输出拍"
    oracle: "设计整理文档 50 位截断声称与实际端口 64 位两侧证据（冲突未决）"
    completion: "设计负责人确认语义位宽/截断合同；当前 open，不按 RTL 改小要求"
  - id: C-OBS-REQDATA
    requirement: LQU-OBS-REQDATA
    stimulus: "在任意 uncache 请求输出拍核对 io_uncache_req_bits_data 取值。"
    observation: "io_uncache_req_bits_data 为 64 位输出，生成件中接常量 0。"
    comparison: "对照 Chisel 侧 DontCare 与生成件常量 0，确认该字段不可作为有效 store 数据；消费者是否依赖待确认，保留 open。"
    fields: "io_uncache_req_bits_data（64 位，生成件常量 0）"
    phase: "任意 uncache 请求输出拍"
    oracle: "Chisel 侧 DontCare 声明与生成件常量 0（消费者需求未确认）"
    completion: "确认下游消费者是否需要该字段；当前 open，仅作常量观察点不当作真实数据"
```

## 2. 责任边界与合法输入域

本层负责消费 LDU s3 送来的 3 路 `LqWriteBundle` 请求：按真实 ROB slot 年龄排序，按 redirect、异常、
replay 类型与 NC/MMIO 属性过滤，压紧分配 16 个 entry，容量不足时选择最老被拒绝项产生 rollback；维护
每个 entry 的 MMIO/NC 事务状态机，向外部 uncache 代理发出 `uncache.req`，用 `idResp.mid` 绑定 `sid`，
按 `sid` 路由 `resp`，仲裁并输出 `mmioWakeup`/`ncWakeup`，按 LQ 指针与 NC/MMIO 类型匹配 3 路 bypass
并返回 s1 paddr 与 s2 数据/错误，在数据消费后汇聚 `exceptionInfo`，并通过 `io.rob.mmioBusy` 告知 ROB。
当前 `req.ready` 与 `resp.ready` 已被常量化删除，输入侧没有背压观察点。

| 行为族 | 本层责任 | 出域/上层承接 | 依据状态 |
|---|---|---|---|
| 排序与过滤 | 有效 lane 优先、ROB slot 老到年轻、former 先于 latter、同年龄按输入 lane；过滤 redirect/异常/need_rep/非 NC 非 MMIO | LDU/ROB 保证输入编码与年龄域；前端消费 rollback | inferred |
| 分配与容量 | 预分配 FreeList 压紧分配真实 entry ID；容量不足选择最老被拒项产生 rollback，拒绝项不得建立隐藏 entry | 前端/ROB 执行 rollback 恢复；容量回收依赖真实 FreeList 延迟 | inferred |
| MMIO/NC 仲裁与总线寄存器 | MMIO 遵循 ROB `pendingPtr` 许可；存在活动 `mmioSelect` 时优先 MMIO；NC 两级仲裁按实际等待者与位置选择；弹性寄存器区分内部接受与外部握手，flush 接常量 false | 外部 uncache 代理生成响应、分配 SID、保证协议；ROB 提供 pendingPtr | inferred |
| mid/sid 与响应路由 | `idResp.mid` 只送对应 entry 并绑定 sid；`resp` 按 sid 匹配等待 entry；允许外部合并与 response 后 SID 重用 | 外部代理拥有 mid→sid 映射与 SID 分配策略 | inferred/open（SID 重用边界待独立依据） |
| wakeup 与 bypass | 同类 wakeup 低 entry 索引优先、一拍至多一个、valid-only；bypass 仅匹配实际 Out 有效且 LQ/类型相符的 entry；多 lane 命中同一 entry 只消费/释放一次；s2 为 64 位响应复制两份 | LDU 负责实际消费时机与重放策略 | inferred |
| 异常与 rollback | 消费后汇聚原元信息与错误，同拍多 entry 以低索引优先选一个输出；rollback 保留恢复身份并按当前/前两拍 redirect 过滤 | 父块与相邻 `ExceptionInfoGen` 承接后续汇聚；本层不证明其选择 | inferred/open |
| 复位与取消 | 复位清空保存、entry 与总线/bypass/rollback 在途义务；redirect 按 entry 阶段释放或延迟到回包 | 复位有效沿与在途取消语义未在提供资料中定义 | open |

合法输入域的候选约束：3 路 `req` 的 `valid` 与保留元信息按 LDU 实际编码；ROB/LQ/FTQ 指针使用 flag+value
回绕身份而非普通整数；NC 与 MMIO 在正常事务中择一，同置边界单列；容量不足的合法请求必须产生 rollback
而不是静默丢失；bypass `s0Req` 只有在对应 entry 的 Out 有效时才应命中。上述均为待后续阶段核对与实测的
候选条件，不构成已确认合同。

## 3. 主要风险与观察精度缺口

1. **SID 返回后重用**：验证侧设计文档 §4 记录外部 response 完成后即可重用 SID（引用开源
   `cache/dcache/Uncache.scala:493-499` 与 `UncacheEntryState.updateReturn:166-171`，该上游源码不在本次
   工作区输入中）。旧 LQ entry 未消费前，新同号 SID 的后续 response 不得覆盖旧 data/error。历史运行
   `LQU-SID-001` 记录 7 个合法重用反例失败；该依据与历史失败均需在当前 RTL 上重新核对。
2. **多个 MMIO selector 优先与许可**：历史运行记录 `LQU-MMIO-IF-001` 为 UNIT-INTERFACE 边界，不声称
   合法 ROB 架构流量可达；MMIO `pendingPtr` 许可与多 MMIO selector 的真实优先级需单列检查。
3. **弹性总线寄存器的内部接受与外部握手分离**：entry 已进入等待 response 时总线寄存器仍可能阻塞；
   redirect 不能删除已捕获请求；MMIO 优先变化不得改写已缓冲 NC 请求。
4. **容量拒绝与 rollback**：需要余 0/1/2、16 项满池、回收等待、并发 allocate/free、多轮池、当前/前两拍
   redirect 过滤与过期反例；不能把被其他原因过滤的 load 误当容量 nack。
5. **wakeup 优先级与取消可见性**：低索引占用时高索引必须保持 wakeup；被取消 entry 不得提前提供 Out；
   ID0 的 ready 删除是常量连接结果。
6. **bypass 匹配与消费**：重复 lane 命中同一 entry 应只消费/释放一次但每 lane 各有响应；不比较无效
   payload；s1 paddr 与 s2 data/error 的相位固定。
7. **异常汇聚优先级**：父块同拍多 entry 只按低索引选择一个输出，未获选信息不得虚构为已上报。
8. **复位语义未确认**：提供资料未定义复位有效沿、在途 entry/总线/bypass/rollback 的终态，保留 `open`。
9. **文档与 RTL 观察精度冲突**：设计文档称 `exceptionInfo.gpaddr` 仅 50 位并按配置截断，但实际生成端口
   `io_exceptionInfo_bits_gpaddr` 为 64 位且顶层直接取自 entry 的 64 位 `gpaddr`；文档称 rollback 保留
   checkpoint，但顶层 `io_rollback_bits_*` 没有 checkpoint 字段。保留两侧证据，待独立确认。
10. **顶层观察点限制**：无 `full`/`validCount`/性能输出端口；`uncache.req.bits.data` 在生成件中接常量
    0（Chisel 侧为 DontCare），不能当作有效 store 数据；`idResp.mid` 为 7 位而 entry 仅 16 个，超出
    0..15 的 mid 属于协议域，不应与正常路由混淆。
11. **历史覆盖与不可达行声明**：历史运行的本体行覆盖与 6 个 guarded default 行
    （2816/3012/3088/3284/3360/3556）的不可达论证属于旧基线，本阶段不将其作为当前证据。

## 4. 覆盖目标

- 功能行为候选清单沿用验证侧设计文档 §6 的 15 个功能点：`LQU-RESET`、`LQU-SORT`、`LQU-FILTER`、
  `LQU-ALLOC`、`LQU-CAPACITY`、`LQU-ROLLBACK`、`LQU-ARB`、`LQU-PIPE`、`LQU-ID`、`LQU-WAKE`、
  `LQU-BYPASS`、`LQU-EXCEPTION`、`LQU-FLUSH`、`LQU-REUSE`、`LQU-IDLE`。每个功能点需在后续阶段
  绑定独立预期、合法刺激、真实观察点与完成义务，状态暂为候选而非已验证。
- 原生覆盖以当前签名构建与完整运行的 `CoverageInfo` 为准，按 `guide_doc/ut_coverage.md` 与阶段
  Checker 的覆盖目标审阅；行、分支、toggle 零点需逐项分类为 gap/optional/justified，不以删 bin、降低
  goal 或扩大排除取得绿色。历史覆盖率数字不跨基线复用。
- 语义覆盖要求 reached 与 checked 同时成立，声明式标签或 bin 命中不能替代实际比较；真实 FAIL 必须保留。

## 5. 退出约定：报告交付与硬件通过

本次用户目标是构建 Toffee 单元测试环境、运行仿真并报告已验证结果与限制，因此允许交付
“已验证结果 + 明确披露未完成范围/未证明项”的验证报告；但报告交付不等于硬件验收：

- **报告交付**：环境、独立模型/判据、场景测试与真实运行记录可追溯；真实 FAIL 保留并归因；未运行或
  依据不足的范围明确写为未证明/残余；不把 INCOMPLETE、FAIL 或历史结果写成 PASS。
- **硬件通过（DUT 验收）**：需要设计 owner 或独立协议/ISA 依据确认全部要求、所有 active 场景真实执行并
  通过独立比较与完成义务、真实 FAIL 已关闭或明确阻塞、原生覆盖缺口按合同关闭、当前构建/运行/RTL 哈希
  绑定一致。本阶段不声称任何一项已达成。

需向用户/负责人确认的关键条件（当前均为 open，不阻塞输入盘点与范围约定的完成）：

1. 提供并确认权威设计要求来源（当前仅有验证侧整理文档，未获设计 owner 批准）。
2. 确认本轮适用基线是 `public-a0c2a26cb` 还是 `public-e716c7658`，或提供对应本 RTL 哈希的版本说明。
3. 确认验收目标是报告交付（允许披露未完成范围）还是要求硬件通过。
4. 确认在途复位语义、复位有效沿与终态。
5. 确认 `exceptionInfo.gpaddr` 的位宽/截断合同及 rollback checkpoint 是否属于本层保留字段。
6. 确认历史开放问题 `LQU-SID-001`（SID 重用）与 `LQU-MMIO-IF-001`（多 MMIO selector 接口边界）的
   当前处置与可接受证据范围，以及 SID 重用依据所需的上游 `Uncache.scala` 独立来源。

## 6. 本阶段核对记录与未做事项

- 已调用 `UTProject(action="inspect")` 与 `UTProject(action="scaffold")`，核对
  `ut_project/results/input_inventory.json` 与 inspect 返回一致（24 个 RTL 文件哈希、environment、tests、
  design_spec、verification_spec），未覆盖已有文件。
- 已读取 `guide_doc/ut_project.md`、`guide_doc/ut_contracts.md`、`guide_doc/ut_stages.md` 以及
  `LoadQueueUncache/` 下提供的设计/验证文档与 `filelist.f`、`LoadQueueUncache.scala` 和顶层 RTL 端口，
  完成本范围文档。
- 未做事项：未编写测试、未构建原生 DUT、未运行仿真、未声称任何行为已验证；这些由后续阶段完成。


## 7. 结构化要求与本阶段观察/时序核对

以下 18 条要求写入上方 `kind: design` YAML 的 `requirements`，作为下一阶段行为分组与检查点设计的输入；本阶段不声称已验证。

| 需求 ID | 核心行为 | 主要观察点 | 时序/合法前提要点 | 依据状态 |
|---|---|---|---|---|
| LQU-RESET | 复位清空 entry 与在途义务 | 所有 valid 输出、后续新事务 | 复位有效沿与终态未定义 | open |
| LQU-SORT | 按 ROB 真实年龄排序 3 路有效 req | 经 entry 身份/请求/rollback 间接观察 | 同拍组合排序 | inferred |
| LQU-FILTER | 过滤 redirect/异常/need_rep/非 NC 非 MMIO | uncache.req/rollback/exceptionInfo | 当拍过滤，区别容量拒绝 | inferred |
| LQU-ALLOC | 真实 FreeList 压缩分配唯一槽位 | 无 spare/validCount 端口，间接观察 | 同拍 allocate/free 由 freelist 决定 | inferred |
| LQU-CAPACITY | 不足时选最老被拒项产生 rollback，不静默丢失 | io_rollback_*，容量由占用推断 | 拒绝周期关系待确认 | inferred |
| LQU-ROLLBACK | 恢复身份并按当前/前两拍 redirect 过滤 | io_rollback_bits_* 实际端口 | 触发时序与 checkpoint 缺失待确认 | open |
| LQU-ARB | MMIO pendingPtr 许可、MMIO 优先、NC 两级轮询 | io_uncache_req_valid/bits + ready 握手 | valid 低 ready 保持 | inferred |
| LQU-PIPE | 弹性总线寄存器内部接受/外部握手分离 | io_uncache_req_valid/bits 保持 | 已捕获请求不被 redirect 删除 | inferred |
| LQU-ID | mid 绑定 sid、resp 按 sid 路由 | idResp/resp 输入，经 bypass/exceptionInfo 观察 | 拍延迟待核对；mid 越界属协议外域 | inferred |
| LQU-WAKE | 同类 wakeup 低索引优先、每拍至多一个 valid-only | io_*Wakeup_* | 有效沿相位待确认 | inferred |
| LQU-BYPASS | 按 lqIdx/类型匹配 Out，s1 paddr、s2 data（64→128 复制） | io_bypass_*_s1Resp/s2Resp | s0Req→s1/s2 固定拍数待确认 | inferred |
| LQU-EXCEPTION | 消费后汇聚元信息/异常，同拍低索引优先选一个 | io_exceptionInfo_* | 脉冲/保持语义待确认 | inferred |
| LQU-FLUSH | redirect 按阶段取消或延迟释放义务 | redirect 输入下所有输出变化 | 生效沿与释放延迟未定义；无 flush 端口 | open |
| LQU-REUSE | SID 重用不得覆盖旧 entry 数据 | resp 序列 + bypass/exceptionInfo | 重用边界需上游合同 | open |
| LQU-IDLE | mmioBusy 反映 MMIO 在途事务 | io_rob_mmioBusy | 跳变延迟待确认 | inferred |
| LQU-OBS-READY | req/resp 无 ready 端口，无输入背压观察点 | 顶层端口清单 | 输入拍沿直接采样 | open |
| LQU-OBS-GPADDR | 文档 50 位 vs 端口 64 位冲突 | io_exceptionInfo_bits_gpaddr | 保留两侧证据 | open |
| LQU-OBS-REQDATA | uncache.req.data 生成件恒 0 | io_uncache_req_bits_data | 不当作真实 store 数据 | open |

观察与合法域缺口：本层无 `full`/`validCount`/`spare` 等直接内部状态端口，entry 槽位、排序结果与容量状态只能通过请求、唤醒、bypass、异常与 rollback 的端到端后果间接观察；上游 LDU/ROB 对 req 编码、ROB/LQ/FTQ 指针身份、NC/MMIO 互斥和 bypass 匹配的完整保证尚未取得独立来源，均由后续阶段继续确认。所有 `inferred`/`open` 项均保留 `next_action`，当前没有 `confirmed` 依据。


## 8. 检查点细化与观察精度核对

本阶段按 observation-precision 方法对每个检查点补充了 `fields`（实际观察字段）、`phase`（有效采样相位）、`oracle`（独立判据来源）与 `completion`（完成义务）。三向核对结果如下，未决项保持 `open`，后续在验证规格中安排场景或范围处置，不以本设计方案冒充 checked。

| 观察 ID | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-READY | req/resp 输入背压 | 上游接口可能要求 ready | 生成顶层无 `io_req_*_ready`/`io_uncache_resp_ready` | 上游 LDU/代理接口合同缺失 | 留下 | 取得独立接口合同并确认是否需要导出背压点 | 用户/设计负责人 | 无法声称输入背压义务已验证 |
| OBS-GPADDR | exceptionInfo.gpaddr | entry gpaddr 64 位；文档称 50 位截断 | `io_exceptionInfo_bits_gpaddr` 为 64 位 | 异常消费者语义位宽待确认 | 留下（冲突未决） | 设计负责人确认位宽/截断合同 | 用户/设计负责人 | 不能按 RTL 改小要求，异常 GPA 截断语义未证明 |
| OBS-ROLLBACK-CKPT | rollback checkpoint | 文档称保留 64 位 checkpoint | `io_rollback_bits_*` 无 checkpoint 字段 | 前端恢复消费待确认 | 留下 | 设计负责人确认 checkpoint 是否本层保留字段 | 用户/设计负责人 | rollback 恢复完整性未证明 |
| OBS-REQDATA | uncache.req.bits.data | Chisel 侧 DontCare，生成件常量 0 | `io_uncache_req_bits_data` 64 位 | 下游消费者是否需要待确认 | 留下（仅作常量观察） | 确认下游消费者是否依赖该字段 | 用户/设计负责人 | 不可当作有效 store 数据 |
| OBS-SLOT | entry 槽位/排序/容量状态 | 16 个 entry 与 FreeList 内部状态 | 无 `spare`/`validCount`/`full` 端口 | 验证侧只能端到端推断 | 留下（间接观察盲区） | 用请求/唤醒/bypass/异常/rollback 后果对照独立账本 | 本层验证环境 | 槽位编号与内部排序列表不能直接观察 |
| OBS-SID | SID 重用边界 | 外部 response 后 SID 可重用 | 经 resp/bypass/exceptionInfo 端到端观察 | 上游 Uncache.scala 合同缺失 | 留下 | 取得上游 SID 分配/回包合同作为独立来源 | 用户/提供上游源码 | 合法 SID 重用行为未独立确认 |

以上未决项与 `checkpoints` 中标注 `open` 的完成义务一致：在独立依据或合同确认前不计入通过；已验证端口形状与独立语义的差异保留两侧证据，不按现有端口缩小要求。


## 9. 规格复核记录（3.4.2）

本次复核对照提供来源（`LoadQueueUncache/design__load-queue-uncache.md` §1–§6、`LoadQueueUncache/verification__plan.md`、`LoadQueueUncache/LoadQueueUncache.sv` 顶层端口）与 design YAML 的 `behavior_groups`、`requirements`、`checkpoints`，逐项核对来源、分组、要求与检查点是否表达同一件事。`UTProject(action="inspect")` 返回 `document_mode: derive` 且 `documents: {}`，工作区没有可逐物理行审阅的独立原始规格文档，因此按 `guide_doc/ut_stages.md` 不补造逐行映射；3.4.1 逐行映射不适用，规格复核仍按现有整理文档与端口核对。

核对范围与修正：

- **分组与引用覆盖**：10 个 `behavior_groups` 覆盖全部 18 条 requirements，每条 requirement 在 `checkpoints` 中恰有一个对应检查点（C-RESET、C-SORT、C-FILTER、C-ALLOC、C-CAPACITY、C-ROLLBACK、C-ARB、C-PIPE、C-ID、C-WAKE、C-BYPASS、C-EXCEPTION、C-FLUSH、C-REUSE、C-IDLE、C-OBS-READY、C-OBS-GPADDR、C-OBS-REQDATA），无未归属要求、无“其他”兜底族、无悬空引用。
- **LQU-FILTER**：补充 need_rep 仅非 C_UNCACHE 原因被过滤，以及设计文档 §2“当前或上一拍 redirect”与 §6“两拍 redirect 窗口”的来源差异；在要求 `next_action` 与 C-FILTER `stimulus` 中保留待确认，不按单一文档改平。
- **LQU-ALLOC**：补充回收来源（数据消费或 entry.flush）、多原因合并一次及 FreeList 延迟与预分配等待后才可重用；C-ALLOC `stimulus` 同步。
- **LQU-ROLLBACK**：C-ROLLBACK 补充 rollback 复用检查；checkpoint 字段在顶层端口缺失继续保留未证明缺口。
- **LQU-ARB**：补充活动 mmioSelect 即使无 MMIO req.valid 也阻止新 NC 进入、NC 组内候选撤回回退与组间偏好规则；补充总线请求 cmd 固定 M_XRD=0、8 位导出 mask 与 16 位输入 mask 的映射待确认（与顶层端口 `io_uncache_req_bits_mask[7:0]`、`io_req_*_bits_mask[15:0]` 核对）。
- **LQU-ID**：补充 resp 按 slaveId.valid 与 sid 匹配、已取消待回包映射、乱序返回检查，并明确重复/无对应事务 response 属协议域单列；C-ID `stimulus`/`completion` 同步。
- **LQU-BYPASS**：补充设计文档所述 s0 命中沿 N、N 后 s1、N+1 后 s2 的相位描述，固定拍数仍待独立确认。
- **LQU-EXCEPTION**：补充 10 位异常向量、robIdx 含 isFormer、vaddr 64 位来自 fullva 而非 50 位请求 vaddr；补充设计文档所述消费同一边沿后产生的时序，保持/脉冲语义仍待确认。
- **观察精度**：对照顶层端口确认 `io_exceptionInfo_bits_gpaddr` 为 64 位、`io_exceptionInfo_bits_vaddr` 为 64 位、`io_rollback_bits_*` 无 checkpoint 字段、`io_uncache_req_bits_data` 为 64 位输出；第 8 节 6 个未决观察项继续保留 `open`。

待确认项（不阻塞本阶段，不得据此声称已验证）：权威设计要求来源与基线版本（`public-a0c2a26cb` 或 `public-e716c7658`）、复位有效沿与在途终态、过滤 redirect 窗口差异、`exceptionInfo.gpaddr` 位宽/截断合同、rollback checkpoint 归属、SID 重用上游合同（`Uncache.scala`）、多 MMIO selector 边界处置、req/resp 无 ready 端口是否满足上游背压要求、8 位总线 mask 与 16 位输入 mask 映射、`uncache.req.bits.data` 是否被消费者需要。

本阶段未运行 DUT、未构建原生工程、未声称任何行为已验证；后续阶段在 `docs/spec/verification/LoadQueueUncache.md` 中安排场景与范围处置。
