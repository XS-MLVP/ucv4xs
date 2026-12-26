
# InstrUncacheBuffer 验证规格

## 范围与来源

本规格依据 `ut_project/docs/spec/design/InstrUncacheBuffer.md`（kind: design，13 条 requirement、13 个 checkpoint 与观察精度表）建立需求到场景、独立预期、观察点、完成义务和范围的关联。本次 `ut_document_mode=derive`，`UTProject(action="inspect")` 的 `documents` 为空，无启动时提供的独立接口/协议合同；所有 expected 仅来自输入接受历史的独立 FIFO/scoreboard 与已声明的 `inferred`/`open` 设计合同，不构成 `confirmed` 正确性证明。

场景标记只声明关联，不代表实际观察或比较已经发生；本阶段不填写尚未执行的 pass/fail。缺口写缺什么、怎么补、承接方与影响。

## 行为划分与独立 oracle

按硬件事务划分行为族：A 通道由上游在 `auto_in_a` 端口驱动请求、下游在 `auto_out_a` 端口以握手接收；D 通道由下游在 `auto_out_d` 端口驱动响应、上游在 `auto_in_d` 端口以 `auto_in_d_valid` 有效周期隐式接收（无 ready）；复位为异步高有效电平事件；通道独立性为两通道并发；完成性为有限/公平条件下的最终交付。每个场景的 stimulus 说明生产端口、前态与生效沿，completion 说明接收端检查的输出与结清义务。

独立 oracle 统一约定：不读取 DUT 内部队列、RAM 或状态；仅在真实握手上升沿（A：`auto_in_a_valid && auto_in_a_ready` 接受、`auto_out_a_valid && auto_out_a_ready` 交付；D：`auto_out_d_valid && auto_out_d_ready` 接受、`auto_in_d_valid` 有效沿交付）按端口采样值维护独立软件 FIFO/scoreboard 并逐身份、逐字段比较。字段映射、常量与容量按 design 规格中标注的 `inferred` 条款推导，不照抄 RTL 边界表达式。观察缺口（A 未导出 opcode/size/source/mask/data，D 未导出 opcode/param/size/sink）保留为 gap/deferred，不以端口缩小要求。

## 类别 × 结果域矩阵

| 行为族 × 结果域 | 正常完成 | 背压/边界/回绕 | 复位 | 观察缺口或出域 |
|---|---|---|---|---|
| A 通道缓冲与转发 | S-A-ORDER、S-A-FIELDS-EXPORTED（planned） | S-A-BACKPRESSURE、S-A-STABLE、S-A-EDGE-EMPTY-FULL、S-A-EDGE-SIMUL、S-A-EDGE-WRAP（planned） | S-RESET-STATE 的 A 侧（planned） | S-A-FIELDS-INTERNAL（gap）；S-A-CONST-INPUT-OOD（out-of-domain） |
| D 通道缓冲与转发 | S-D-ORDER、S-D-FIELDS-EXPORTED、S-D-READY（planned） | S-D-EDGE（planned） | S-RESET-STATE 的 D 侧（planned） | S-D-FIELDS-INTERNAL（gap）；S-D-FULL-BACKPRESSURE-OOD（out-of-domain） |
| 复位与在途事务 | S-RESET-STATE（planned） | S-RESET-STATE 满/非空前态（planned） | S-RESET-STATE（planned）；S-RESET-CANCEL（gap，open） | 复位期间 payload 无保证（O-B-RESET-PAYLOAD，未证明） |
| 通道独立性 | S-CHANNEL-INDEP（planned） | S-CHANNEL-INDEP 单侧背压组合（planned） | na：复位共享属 S-RESET-STATE，不重复计入独立性 | 跨通道协议配对由上下游/父级承接（out-of-domain） |
| 完成性与公平性 | S-LIVENESS（gap，open） | S-LIVENESS（gap，open） | na：复位后新事务由 S-RESET-STATE 覆盖 | 延迟上界与公平性假设未确认（open） |

矩阵中 planned 仅表示计划执行，不是 PASS；gap/na/out-of-domain 的依据见下节场景 reason。当前不包含“其他”兜底类别，未分类来源在 design 规格中已逐项承接。

## 场景定义

以下场景按硬件事务描述；未执行前不得标为 PASS。

- **A 通道顺序与背压**：上游在 `auto_in_a` 端口于 `auto_in_a_valid && auto_in_a_ready` 上升沿提交请求；下游在 `auto_out_a` 端口以 `auto_out_a_ready` 施加握手接收或背压；接收端在 `auto_out_a_valid && auto_out_a_ready` 上升沿检查输出。背压为保持电平，握手为单周期事件，输出 valid 为随状态组合传播/保持。
- **A 通道字段**：仅对顶层导出的 address、user_memPageType_NC、user_memBackType_MM、param、corrupt 做动态比较；内部 opcode/size/source/mask/data 无端口，保持观察缺口。
- **D 通道顺序与字段**：下游在 `auto_out_d` 端口以 `auto_out_d_valid && auto_out_d_ready` 上升沿提交响应；上游无 ready，接收端在每个 `auto_in_d_valid=1` 上升沿记为一次交付并检查 source/denied/data/corrupt；内部 opcode/param/size/sink 无端口，保持观察缺口。
- **D 通道 ready**：`auto_out_d_ready` 为组合输出，逐拍检查其保持 1；不构造结构 4 项满背压。
- **复位**：`reset` 异步高有效，上升沿立即清队列状态；观察复位期间与释放后的 valid/ready 及新事务，payload 在无效周期不保证。
- **通道独立性**：A 与 D 各自独立握手与序列；一侧背压不改变另一侧可观察控制与顺序。
- **完成性**：有限窗口计数对账仅作观察，公平性与延迟上界保持 open。

```yaml
kind: verification
dut: InstrUncacheBuffer
behavior_matrix:
  - scenario: S-A-ORDER
    outcome: 已接受 A 请求按序且恰好一次交付，字段一致，空队列无多余 valid
    status: planned
  - scenario: S-A-FIELDS-EXPORTED
    outcome: 导出字段 address/user 逐位透传，param=0、corrupt=0
    status: planned
  - scenario: S-A-FIELDS-INTERNAL
    outcome: 内部 opcode/size/source/mask/data 无顶层观察端口，无法动态确认
    status: gap
    reason: 顶层 A 输出未导出 opcode/size/source/mask/data（/* unused */）；需消费者合同证明不需要或增加观察路径，承接方为顶层端口生成/父级
  - scenario: S-A-CONST-INPUT-OOD
    outcome: A 输入缺失字段由生成常量覆盖，不虚构输入驱动
    status: out-of-domain
    reason: 顶层 auto_in_a 无 opcode/param/size/source/mask/data/corrupt 端口，生成时常量覆盖；承接方为上游/父级
  - scenario: S-A-BACKPRESSURE
    outcome: 下游持续 ready=0 时接受至推断容量 4，auto_in_a_ready 在首级满时拉低，恢复后按序交付
    status: planned
  - scenario: S-A-STABLE
    outcome: auto_out_a_valid=1 且 ready=0 期间 valid 与导出 payload 保持稳定直至交付
    status: planned
  - scenario: S-A-EDGE-EMPTY-FULL
    outcome: 空/满边界下 auto_out_a_valid 与 auto_in_a_ready 精确，满队列不覆盖未读条目
    status: planned
  - scenario: S-A-EDGE-SIMUL
    outcome: 同拍 A 入队与出队均生效，净在途计数不变，无覆盖或重复
    status: planned
  - scenario: S-A-EDGE-WRAP
    outcome: 累计超过 4 项、每级指针回绕后仍保持精确 FIFO 顺序
    status: planned
  - scenario: S-D-ORDER
    outcome: 已接受 D 响应按序且恰好一次在 auto_in_d_valid 有效周期交付，空队列无多余有效周期
    status: planned
  - scenario: S-D-FIELDS-EXPORTED
    outcome: 导出字段 source/denied/data/corrupt 逐位透传
    status: planned
  - scenario: S-D-FIELDS-INTERNAL
    outcome: 内部 opcode/param/size/sink 无顶层观察端口，无法动态确认
    status: gap
    reason: 顶层 D 输出未导出 opcode/param/size/sink（/* unused */）；需消费者合同或观察路径，承接方为顶层端口生成/上游
  - scenario: S-D-READY
    outcome: auto_out_d_ready 在复位期间及所有可达周期恒为 1，D 输入吞吐可达 1 项/拍
    status: planned
  - scenario: S-D-EDGE
    outcome: 持续/突发与指针回绕下 D 队列保持精确 FIFO，auto_in_d_valid 仅在非空时为 1
    status: planned
  - scenario: S-D-FULL-BACKPRESSURE-OOD
    outcome: 结构 4 项满并拉低 auto_out_d_ready 在当前顶层不可达，不作为合法场景
    status: out-of-domain
    reason: 第二级 D 队列 deq_ready 硬连 1，输出恒消费，每级至多驻留 1 项，结构满在单时钟可达域内不可达；承接方为顶层生成/设计 owner
  - scenario: S-RESET-STATE
    outcome: 复位期间输出 valid=0、ready=1，释放后新 A/D 事务按序正常转发
    status: planned
  - scenario: S-RESET-CANCEL
    outcome: 在途事务复位时取消或保留语义未确认，当前不判 PASS
    status: gap
    reason: R-RESET-CANCEL 为 open，缺少独立复位取消合同与生效沿约定；承接方为设计 owner，确认前仅保留观察
  - scenario: S-CHANNEL-INDEP
    outcome: A 与 D 通道并发或单侧背压时互不改变另一侧控制与顺序
    status: planned
  - scenario: S-LIVENESS
    outcome: 有限/公平条件下已接受 A/D 事务最终完成，但公平性与延迟上界未确认
    status: gap
    reason: R-LIVENESS 为 open，缺少延迟上界与公平性合同；有限窗口观察不构成完成性证明，承接方为设计 owner
scenarios:
  - id: S-A-ORDER
    requirement: R-A-ORDER
    stimulus: "复位释放后，上游在 auto_in_a 端口以 auto_in_a_valid=1 提交多条 address、user_memPageType_NC、user_memBackType_MM 可区分的合法请求，仅在上升沿 auto_in_a_valid && auto_in_a_ready 记为接受；下游在 auto_out_a 端口以 auto_out_a_ready 施加握手接收、背压（保持 0 多拍）与连续流，交付发生在上升沿 auto_out_a_valid && auto_out_a_ready。"
    expected: "已接受请求按接受顺序在 auto_out_a 逐项交付且恰好一次，address/user 与对应接受项逐位相同；空队列时 auto_out_a_valid=0；无重复、丢失、乱序或多余响应。"
    oracle: "独立输入 FIFO/scoreboard：仅在 auto_in_a 握手上升沿将端口采样值入队，仅在 auto_out_a 握手上升沿出队比较，不读取 DUT 内部或 RAM；映射依据 design 规格 R-A-ORDER（inferred），仅构成 inferred 证据。"
    completion: "所有已接受请求在有限窗口内结清（已接受计数=已交付计数=scoreboard 空），并检查空队列周期 auto_out_a_valid=0；每次交付均有真实握手快照。"
    status: active
  - id: S-A-FIELDS-EXPORTED
    requirement: R-A-FIELDS
    stimulus: "上游在 auto_in_a 端口提交 address（48 位不同取值）与 user_memPageType_NC/user_memBackType_MM 覆盖 00/01/10/11 的合法请求，下游在 auto_out_a 端口以 ready 握手接收或背压。"
    expected: "每次 auto_out_a 握手交付的 address、user_memPageType_NC、user_memBackType_MM 与接受项逐位相同；param==3'b000、corrupt==0；无字段错位或串扰。"
    oracle: "独立 scoreboard 按接受历史保存导出字段并逐位比较；param/corrupt 常量为 design 规格 R-A-FIELDS 声明的 inferred 预期。"
    completion: "覆盖全部 user 组合与多组 address，并在每次交付握手比较导出字段；内部未导出字段不在本场景完成义务内。"
    status: active
  - id: S-A-FIELDS-INTERNAL
    requirement: R-A-FIELDS
    stimulus: "提交合法 A 请求并使其交付；若需观察内部 opcode/size/source/mask/data 需在顶层端口之外增加观察路径（当前顶层无对应端口）。"
    expected: "按设计规格内部应保存 opcode=4'h4、size=2'h3、source=1'h0、mask=8'hFF、data=64'h0；当前顶层无观察端口，不能动态确认。"
    oracle: "design 规格 R-A-FIELDS 与 O-A-OPCODE/O-A-SIZE/O-A-SOURCE/O-A-MASK/O-A-DATA（inferred），无独立观察。"
    completion: "取得消费者合同证明这些字段不需要观察，或在更上层/绑定路径提供可读观察后补比较；当前保持观察缺口。"
    status: deferred
    reason: "顶层 A 输出未导出 opcode/size/source/mask/data（/* unused */），无合法观察路径；承接方为顶层端口生成/父级；关闭前不声称动态透传已验证。"
  - id: S-A-CONST-INPUT-OOD
    requirement: R-A-FIELDS
    stimulus: "尝试在 auto_in_a 端口驱动 opcode/param/size/source/mask/data/corrupt 输入。"
    expected: "顶层无这些输入端口，生成时由常量覆盖，不虚构输入驱动义务。"
    oracle: "design 规格常量覆盖与负载映射（inferred）。"
    completion: "仅在顶层新增对应输入端口后重新评估；当前不构造该场景。"
    status: out-of-domain
    reason: "顶层 auto_in_a 没有 opcode/param/size/source/mask/data/corrupt 端口（生成常量覆盖）；承接方为上游/父级。"
  - id: S-A-BACKPRESSURE
    requirement: R-A-BACKPRESSURE
    stimulus: "复位释放后保持 auto_out_a_ready=0，上游在 auto_in_a 端口持续以 auto_in_a_valid=1 提交可区分请求，仅在上升沿 auto_in_a_valid && auto_in_a_ready 记为接受，直到 auto_in_a_ready 变为 0；随后将 auto_out_a_ready 置 1 并按握手排空。"
    expected: "背压期间可接受数量与容量 4 的推断一致（首级满时 auto_in_a_ready=0），auto_in_a_ready=0 时提交的请求不被视为接受；已接受项不丢失、不覆盖、不乱序；恢复后全部按序交付。"
    oracle: "独立 scoreboard 以实际握手接受历史为唯一入队依据；容量 4 来自 design 规格 R-A-BACKPRESSURE/O-B-CAPACITY-A（inferred，非独立合同），记录同源风险。"
    completion: "观察到 auto_in_a_ready 由 1 变 0 的背压边界并确认拒绝期间接受计数不增长；恢复后已接受项全部结清。"
    status: active
  - id: S-A-STABLE
    requirement: R-A-STABLE
    stimulus: "在 auto_out_a_valid=1 且 auto_out_a_ready=0 时，下游保持 auto_out_a_ready=0 若干拍再置 1；上游可继续提交或停顿。"
    expected: "从 auto_out_a_valid 首次置起到交付握手沿，每个时钟上升沿 auto_out_a_valid 保持 1，param、address、user_memPageType_NC、user_memBackType_MM、corrupt 与首次快照逐位相同，无撤销、跳项或 payload 改变。"
    oracle: "独立监视器在每个上升沿保存首次 valid 快照并逐拍比较；保持语义依据 design 规格 R-A-STABLE（inferred）。"
    completion: "至少覆盖一个多拍 ready=0 等待窗口并逐拍比较，直至真实交付握手。"
    status: active
  - id: S-A-EDGE-EMPTY-FULL
    requirement: R-A-EDGE
    stimulus: "复位释放后从空队列开始，上游在 auto_in_a 端口分别提交 1/2/3/4 项 A 请求，下游在 auto_out_a 端口保持 ready 或背压以到达空/满边界；每拍按 auto_in_a_valid && auto_in_a_ready 接受、auto_out_a_valid && auto_out_a_ready 交付。"
    expected: "空队列时 auto_out_a_valid=0；首级未满时 auto_in_a_ready=1，首级满（容量推断 4 项在途）时为 0；满队列不覆盖未读条目，边界处接受与交付计数一致。"
    oracle: "独立 scoreboard 依据握手接受历史跟踪在途数量并逐项比较；边界判据来自 design 规格 R-A-EDGE/R-A-BACKPRESSURE（inferred）。"
    completion: "分别到达空、满及满后恢复状态，核对每拍 auto_in_a_ready 与 scoreboard 推断状态一致且所有项结清。"
    status: active
  - id: S-A-EDGE-SIMUL
    requirement: R-A-EDGE
    stimulus: "在 A 队列非空且未满时，同一时钟上升沿同时满足 auto_in_a_valid && auto_in_a_ready 与 auto_out_a_valid && auto_out_a_ready，覆盖两级队列同拍 enq/deq 竞争。"
    expected: "同拍入队与出队均正确生效：新接受项进入 FIFO 尾部，输出项按序交付且不被覆盖，净在途计数不变；无重复或丢失。"
    oracle: "独立 FIFO scoreboard 按每拍先比较输出再记录输入接受核对此拍输出为旧队首、新项留待后续；不照抄 RTL 边界表达式。"
    completion: "至少命中同拍入队/出队事件（由握手计数与队列深度验证），所有项结清且无顺序错误。"
    status: active
  - id: S-A-EDGE-WRAP
    requirement: R-A-EDGE
    stimulus: "上游在 auto_in_a 端口连续提交累计超过 4 项 A 请求，使每级 2 项队列的 1 位指针多次回绕（每级 >2 项），混合连续流、间歇流与背压后恢复。"
    expected: "指针回绕后仍保持精确 FIFO 顺序，无旧条目被新写入覆盖或丢失，接受与交付计数一致，无重复输出未交付条目。"
    oracle: "独立 FIFO scoreboard 以接受/交付身份序列核对；回绕条件由连续流量计数证明。"
    completion: "累计接受与交付超过每级深度 2 项，结清全部在途项并检查无多余 valid。"
    status: active
  - id: S-D-ORDER
    requirement: R-D-ORDER
    stimulus: "复位释放后，下游在 auto_out_d 端口以 auto_out_d_valid=1 提交 source、denied、data、corrupt 可区分的响应，接受发生在上升沿 auto_out_d_valid && auto_out_d_ready；上游在 auto_in_d 端口无 ready，按 auto_in_d_valid=1 的每个上升沿记为一次隐式交付。覆盖单拍、背靠背与间歇输入。"
    expected: "已接受 D 响应按接受顺序在 auto_in_d_valid=1 的周期逐项交付且恰好一次，source/denied/data/corrupt 与接受项逐位相同；空队列时 auto_in_d_valid=0；无丢失、重复、乱序或多余有效周期。"
    oracle: "独立输入 FIFO/scoreboard 仅在 auto_out_d 握手上升沿入队，在每个 auto_in_d_valid=1 上升沿出队比较，不读取 DUT 内部或 RAM；依据 R-D-ORDER（inferred）。"
    completion: "全部已接受响应在有限窗口内结清（接受计数=交付计数=scoreboard 空），并检查空队列周期 auto_in_d_valid=0。"
    status: active
  - id: S-D-FIELDS-EXPORTED
    requirement: R-D-FIELDS
    stimulus: "下游在 auto_out_d 端口提交覆盖 source 0/1、denied 0/1、corrupt 0/1 以及多组 data 64 位取值的合法响应；上游按 auto_in_d_valid 逐拍接收。"
    expected: "每个 auto_in_d_valid=1 上升沿的 source、denied、data、corrupt 与对应接受响应逐位相同；空队列时 auto_in_d_valid=0；无字段错位或串扰。"
    oracle: "独立 scoreboard 按接受历史逐位比较导出字段；依据 R-D-FIELDS（inferred）。"
    completion: "覆盖各字段取值组合并在每次交付有效沿比较；内部未导出字段不在本场景完成义务内。"
    status: active
  - id: S-D-FIELDS-INTERNAL
    requirement: R-D-FIELDS
    stimulus: "提交合法 D 响应并使其交付；若需观察内部 opcode/param/size/sink 需增加顶层之外观察路径（当前顶层无对应端口）。"
    expected: "按设计规格内部应保存 opcode[3:0]、param[1:0]、size[1:0]、sink 并随条目透传；当前顶层无观察端口，不能动态确认。"
    oracle: "design 规格 R-D-FIELDS 与 O-D-OPCODE/O-D-PARAM/O-D-SIZE/O-D-SINK（inferred），无独立观察。"
    completion: "取得消费者合同证明不需要，或提供可读观察路径后补比较；当前保持观察缺口。"
    status: deferred
    reason: "顶层 D 输出未导出 opcode/param/size/sink（/* unused */），无合法观察路径；承接方为顶层端口生成/上游；关闭前不声称动态透传已验证。"
  - id: S-D-READY
    requirement: R-D-READY
    stimulus: "复位释放后以及任意合法 auto_out_d_valid 流（单拍、背靠背、突发、间歇）下，每拍观察 auto_out_d_ready，并在上升沿按 auto_out_d_valid && auto_out_d_ready 接受响应；上游按 auto_in_d_valid 逐拍接收。"
    expected: "auto_out_d_ready 在所有可达周期（含复位期间与释放后）恒为 1；D 输入吞吐可达 1 项/拍且无上游背压；不以结构 4 项满状态触发 ready=0 作为可达预期。"
    oracle: "依据 design 规格 R-D-READY/O-B-CAPACITY-D（inferred，结构推断：第二级 deq_ready=1 使两级各至多驻留 1 项）；监视器逐拍检查 ready 取值，不把 DUT 端口现状当独立合同。"
    completion: "覆盖复位后与多类输入流，逐拍确认 auto_out_d_ready=1 且接受计数与交付计数一致。"
    status: active
  - id: S-D-EDGE
    requirement: R-D-EDGE
    stimulus: "下游在 auto_out_d 端口持续及突发提交超过每级 2 项（累计 >2 项/级）的 D 响应，覆盖空队列、背靠背、间歇与复位后新事务，使 1 位指针回绕。"
    expected: "两级 D 队列保持精确 FIFO 语义，无丢失、重复或乱序；auto_in_d_valid 仅在非空时为 1；同拍入队/出队不覆盖未读条目，不产生多余有效周期。"
    oracle: "独立 FIFO scoreboard 以接受/交付身份序列与有效周期数核对；回绕与同拍事件由握手/有效计数证明。"
    completion: "累计接受/交付超过每级深度 2 项并结清全部响应，检查空周期 auto_in_d_valid=0。"
    status: active
  - id: S-D-FULL-BACKPRESSURE-OOD
    requirement: R-D-READY
    stimulus: "尝试在 D 通道填满结构 4 项并期望 auto_out_d_ready=0（第二级 deq_ready 恒 1 的当前生成顶层下）。"
    expected: "该背压状态在当前生成顶层下不可达，不作为合法可达场景。"
    oracle: "design 规格 O-B-CAPACITY-D/R-D-READY（inferred）：每级至多驻留 1 项，结构满不可达。"
    completion: "仅在顶层改为可背压配置或提供新合同后重新评估；当前不构造该场景。"
    status: out-of-domain
    reason: "第二级 D 队列 deq_ready 硬连 1，输出恒消费，结构 4 项满状态在单时钟可达域内不可达；承接方为顶层生成/设计 owner。"
  - id: S-RESET-STATE
    requirement: R-RESET-STATE
    stimulus: "在 A/D 队列存在已接受未交付条目（含非空/满状态）时，异步拉高 reset 若干拍后释放；期间与释放后持续观察 auto_out_a_valid、auto_in_d_valid、auto_in_a_ready、auto_out_d_ready，并在释放后提交新的可区分 A/D 事务。"
    expected: "reset 期间 auto_out_a_valid=0、auto_in_d_valid=0、auto_in_a_ready=1、auto_out_d_ready=1；释放后新事务按序正常转发，不残留旧 valid 或错误满/空状态；reset 期间与无效周期 payload 不保证。"
    oracle: "独立 scoreboard 在 reset 生效时清空在途预期，以复位后新事务接受历史重建比较；依据 R-RESET-STATE（inferred）与 O-B-RESET-PAYLOAD 未证明边界。"
    completion: "观察到 reset 期间与释放后的控制信号符合预期，且复位后新事务全部按序结清；旧在途项去向不在本场景判定，按 R-RESET-CANCEL 单列。"
    status: active
  - id: S-RESET-CANCEL
    requirement: R-RESET-CANCEL
    stimulus: "在队列存在已接受但未交付的 A 请求或 D 响应时，拉高 reset 并释放，观察旧条目是否在复位后被交付以及复位后新事务身份。"
    expected: "取消或保留语义待独立合同确认，当前不定义判定标准。"
    oracle: "无独立依据（basis: open），不得以 RTL 推断或本规格自证。"
    completion: "设计 owner 确认在途事务在复位时的取消/保留语义与生效沿后，补齐成对正负对照与比较；当前不判 PASS。"
    status: deferred
    reason: "R-RESET-CANCEL 为 open；缺少独立复位取消合同，承接方为设计 owner；确认前保持未证明。"
  - id: S-CHANNEL-INDEP
    requirement: R-CHANNEL-INDEP
    stimulus: "无复位条件下同时在 A 通道（auto_in_a 到 auto_out_a）与 D 通道（auto_out_d 到 auto_in_d）注入可区分流量，并分别对 A 下游保持 auto_out_a_ready=0 使其背压、对 D 通道保持持续输入；逐拍观察两通道握手与输出序列。"
    expected: "A 通道的接受、背压、输出顺序与 valid 行为不受 D 通道流量影响；D 通道的 ready/valid 与顺序不受 A 通道满/背压影响（共享 clock/reset 除外）。"
    oracle: "两个独立 FIFO scoreboard 分别按各自通道接受历史核对，并比较一侧背压前后另一侧控制与序列与单独运行预期一致；依据 R-CHANNEL-INDEP（inferred）。"
    completion: "至少覆盖 A 背压与 D 持续流并发、D 突发与 A 连续流并发两种组合，两通道全部项结清且无跨通道干扰。"
    status: active
  - id: S-LIVENESS
    requirement: R-LIVENESS
    stimulus: "提交有限批量 A/D 事务，A 下游先施加有限背压后恢复 auto_out_a_ready=1，在有限观察窗口内继续运行。"
    expected: "所有已接受 A 事务最终交付，D 响应最终交付；但公平性与延迟上界未确认，不能定义通用 PASS 判据。"
    oracle: "basis: open；有限窗口计数对账仅作观察，不构成完成性合同。"
    completion: "设计 owner 确认公平性假设与延迟上界后，定义有限/公平条件与完成判据并补定向运行；当前保持 open，不判 PASS。"
    status: deferred
    reason: "R-LIVENESS 为 open；缺少延迟上界与公平性合同，承接方为设计 owner；有限窗口观察不能替代完成性证明。"
```

## 基础 API 最小合法事务与独立判据

事务 API 必须区分四个阶段，测试不直接驱动或轮询物理引脚、不在 Execution 内额外 Step：

1. 发射（emit）：`emit_a(address, user_memPageType_NC, user_memBackType_MM)` 与
   `emit_d(source, denied, data, corrupt, ...)` 同步登记 offered 身份并返回接受任务；
   `offer_a`/`offer_d` 是等待接受的阻塞形式。
2. 接受（accepted）：仅在真实握手上升沿（A：`auto_in_a_valid && auto_in_a_ready`；
   D：`auto_out_d_valid && auto_out_d_ready`）记为 accepted；`emit` 任务返回即接受，
   零接受不得视为完成。
3. 响应（receive/delivery）：`receive_a`/`receive_d` 只在真实交付沿（A：
   `auto_out_a_valid && auto_out_a_ready`；D：`auto_in_d_valid=1` 上升沿）返回已比较
   的交付，字段与独立输入历史逐项一致。
4. 结束（finish/conservation）：`finish` 仅在有界窗口内等待已接受义务结清并核对
   `offered == completed + cancelled`、`outstanding == 0`，不自动复位、不伪造响应、
   不改变下游 ready。

最小合法事务与独立判据：

- 单个 A 请求：复位后 `emit_a`/`offer_a` 一个 48 位 address 与两个 user 位均合法的请求，
  下游 `auto_out_a_ready=1`；独立判据为输入历史单元素 FIFO（address/user 逐位相同、
  常量 `param==0`/`corrupt==0`、延迟满足推断最小值、无多余 valid），并结清一个
  accepted/completed。
- 单个 D 响应：复位后 `emit_d`/`offer_d` 一个 source/denied/data/corrupt 合法的响应，
  `auto_out_d_ready` 逐拍为 1；独立判据为输入历史单元素 FIFO（source/denied/data/
  corrupt 逐位相同、空队列 `auto_in_d_valid=0`、无多余有效周期），并结清一个
  accepted/completed。
- 字段合法性：构造器拒绝未知字段、缺失必填字段、错误类型、负数、超过真实端口位宽的
  值（不静默截断或补零）；A 缺失输入字段由顶层生成常量覆盖（S-A-CONST-INPUT-OOD），
  D 未导出内部字段仅按位宽驱动并保持观察缺口（S-D-FIELDS-INTERNAL）。
- 即使不启用可选参考模型阶段，上述输入历史/固定常量/性质判据仍必须保留为独立
  expected，不得读取 DUT 内部或实际输出生成预期。

## 实现与检查（后续阶段）

后续实现阶段应把每个 active 场景映射到 `@pytest.mark.scenario("<id>")` 关联与真实运行，checker/模型按上述独立 scoreboard 约定逐项比较，coverage 统计实际观察且已比较的边界与结果域。本阶段仅维护规格，不实现环境/用例、不运行 DUT、不填写尚未执行的 pass/fail。

## 退出与残余

全部 active 场景应在后续阶段真实执行并保留原生 DUT 与覆盖产物。以下项当前保持未证明或出域，不随工作流结束变为 PASS：

- R-A-FIELDS / R-D-FIELDS 的未导出内部字段（S-A-FIELDS-INTERNAL、S-D-FIELDS-INTERNAL，gap）：缺顶层观察端口，需消费者合同或观察路径。
- R-RESET-CANCEL（S-RESET-CANCEL，gap，open）：缺独立取消合同与生效沿。
- R-LIVENESS（S-LIVENESS，gap，open）：缺公平性与延迟上界合同。
- O-B-RESET-PAYLOAD：RAM 不复位，复位期间与无效周期 payload 无保证。
- D 结构满背压与 A 缺失输入字段为 out-of-domain，承接方分别为顶层生成/设计 owner 与上游/父级。
- 所有 inferred 条款升级为 confirmed 需设计 owner 提供独立接口/协议合同。
