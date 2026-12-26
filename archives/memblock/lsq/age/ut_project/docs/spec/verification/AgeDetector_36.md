
# AgeDetector_36 验证规格

本规格依据 ut_project/docs/spec/design/AgeDetector_36.md 的 9 个行为族与要求维护场景和类别 × 结果域矩阵。本层 DUT 为实际 12-entry、3 enq 端口的 AgeDetector_36（AgeDetector_36/AgeDetector_36.sv），内部有 66 个上三角年龄位；regOut=true 的 io_out[11:0] 由当前寄存年龄与 io_ready 组合产生；reset 为异步高有效。design__age.md 记录的 40-entry 合同与实际 12-bit RTL 冲突保持 open，本文不按任一侧改平。

## 范围、来源与独立 oracle

- 来源状态：UTProject(action="inspect") 返回 document_mode: derive、documents: {}。所有候选要求来自 design__age.md、实际 RTL 端口/时序及 LoadQueueReplay.scala 上下游关系，basis 保持 inferred（AGE-POOL 为 open）；取得启动时已提供且未变化的确认文档并重启盘点前，不升级为 confirmed。
- 独立 expected：只由输入历史按“到达时按端口 0→1→2 追加、删除时移除”的有序 ID 列表计算；io_out 期望为 io_ready 与当前存活项交集（eligible 子集）中最早到达项的 one-hot，空集为 12'h000。该模型不复制 RTL 的 66 位年龄矩阵、不读取内部 age_* 寄存器，不按 ID 数值排序。各场景 oracle 均保留 inferred/open 状态与 next_action，不冒充独立确认来源。
- 本层不证明：内部 age_* 年龄矩阵、未导出的 valid/occupancy（OBS-LIVE）、Scala apply helper 的 one-hot 断言（OBS-ASSERT）、三个 bank 实例 AgeDetector_36..38 的组合行为，以及 40-entry 合同范围。
- 本轮只定义场景、独立预期与矩阵，不记录未执行的 pass/fail；实际 reached/checked 由后续真实原生运行和比较给出。

## 硬件事务、观察点与相位

| 角色 | 真实上下游/单元测试接口角色 | 驱动或采样信号与时刻 |
|---|---|---|
| 上游 enq 生产者 | LoadQueueReplay 的 s0_remEnqSelVec(rport) 角色；单元测试 stimulus driver 只代驱该上游接口，不代表整机上游行为 | 在 clock 下降沿后驱动 io_enq_0/1/2[11:0]，每端口为 0 或 one-hot，非空端口 ID 互异；电平保持到下一上升沿被采样 |
| 上游 deq 生产者 | LoadQueueReplay 的 s0_remFreeSelVec(rport) 角色 | 在下降沿后驱动 io_deq[11:0] 任意 12-bit bitmap，电平保持到上升沿；同拍可删多项 |
| 上游 ready 生产者 | LoadQueueReplay 的 s0_remPriorityReplaySelVec(rport) 角色 | 在下降沿后驱动 io_ready[11:0]，必须为当前存活项子集；组合传播影响 io_out，不改变年龄 |
| 下游消费者/监视器 | LoadQueueReplay 用 io_out.orR 判 valid 并取最老项的角色；单元测试 monitor/checker 只代行该消费检查 | 在 DriveStable（上升沿前输入已稳定）与 clock 上升沿采样 io_out[11:0]，与独立有序列表 expected 逐位比较 |
| 复位源 | 系统/测试复位 | reset=1 异步高有效，立即清除全部 66 个年龄位；复位中要求 io_enq_0/1/2=0、io_deq=0、io_ready=0；io_out 仍由 io_ready 与年龄位组合产生，仅 io_ready=0 时得到 0 |

事务类型说明：

- 无握手、无背压、无时钟使能：io_enq_*、io_deq、io_ready 没有 ready/valid 配对，DUT 不向上游输出接受信号，不得虚构握手完成、保持或背压义务。每个 clock 上升沿（reset=0）无条件按当前输入更新年龄，是单周期事件采样；输入从下降沿后到上升沿保持稳定（held level），不是握手。
- 组合传播：io_ready 到 io_out 为当前拍组合路径（regOut=true），同拍改变 ready 立即反映；上升沿后年龄更新，io_out 随新寄存年龄与稳定 ready 变化。
- 合法输入域：每个 enq 端口为 0 或 one-hot，非空端口 ID 互不相同；不得对仍存活且本拍不删除的 ID 重复 enq；deq 为 12-bit 任意 bitmap，删除不存活 ID 为幂等清理；同 ID enq/deq 删除优先属定义行为；ready 必须是当前存活项子集；reset 中 enq/deq/ready 均为 0。
- 禁止副作用与域外：对非存活 ID 给 ready 的结果未定义，不用该输入提高覆盖或宣称无效项过滤已测；删除拍上升沿后 ready 未撤回、已不属于新存活集的 post-edge 输出是合法域外瞬态，不比较、不伪造过滤结果，下一拍恢复合法 ready 继续检查。

## 类别 × 结果域矩阵

| 要求 / 行为族 | 非空 ready 最老 one-hot | 空 ready 全 0 | 删除拍 pre-edge 旧状态 | post-edge 合法后继 | 复位/取消与重建 | 域外或未确认 |
|---|---|---|---|---|---|---|
| AGE-RESET（G-RESET） | planned S-RESET-INIT / S-RESET-ACTIVE | planned S-RESET-INIT | na | planned S-RESET-ACTIVE | planned S-RESET-INIT / S-RESET-ACTIVE | na |
| AGE-ORDER（G-ORDER） | planned S-ORDER-SINGLE / S-ORDER-MULTI | na | na | na | na | na |
| AGE-READY（G-READY） | planned S-READY-DOMAINS | planned S-READY-DOMAINS | na | na | na | out-of-domain S-ILLEGAL-READY |
| AGE-REMOVE（G-REMOVE） | planned S-REMOVE-SINGLE-MULTI | planned S-REMOVE-SINGLE-MULTI | planned S-REMOVE-SINGLE-MULTI | planned S-REMOVE-SINGLE-MULTI | na | out-of-domain S-STALE-READY-POSTEDGE |
| AGE-OVERLAP（G-OVERLAP） | planned S-OVERLAP-DIFF / S-OVERLAP-SAME | planned S-OVERLAP-SAME | planned S-OVERLAP-SAME | planned S-OVERLAP-DIFF | na | out-of-domain S-STALE-READY-POSTEDGE |
| AGE-REUSE（G-REUSE） | planned S-REUSE-ROUNDS | na | na | planned S-REUSE-ROUNDS | na | na |
| AGE-TIMING（G-TIMING） | planned S-TIMING-PRE-POST | na | planned S-TIMING-PRE-POST | planned S-TIMING-PRE-POST | na | out-of-domain S-STALE-READY-POSTEDGE |
| AGE-HOLD（G-HOLD） | planned S-HOLD-IDLE-READY | planned S-HOLD-IDLE-READY | na | planned S-HOLD-IDLE-READY | na | na |
| AGE-POOL（G-POOL） | planned S-POOL-RTL12（仅 12-entry RTL） | na | na | na | na | gap S-POOL-40（40-entry 合同冲突 open） |

矩阵格状态说明：planned 表示计划执行、尚非 PASS；na 表示该结果域对该行为族不适用；gap 表示存在未确认要求或缺独立依据；out-of-domain 表示合法输入域外、不比较且不计通过。当前没有已执行结果，不填 pass/fail。

## 未分类项、抽样策略与残余

- 来源归属：design__age.md 第 5–20 行业务语义/合法域与第 22–34 行 9 个人类可读功能点已全部归入 9 个行为族与对应要求；第 36–48 行覆盖约定与首轮 3285/3285 行、9/26 语义 checked 仅作历史背景，不作为本轮证据，也不另造功能点。当前无未分类 DUT 行为来源。
- 大空间抽样：12 项池 × 3 enq 端口 × ready 子集 × 多拍历史的完整笛卡尔积过大，本规格不要求全枚举。按行为等价类定向覆盖：空/单/全/屏蔽全局最老 ready 子集；单路/同拍多路/稀疏端口；单/多/全/幂等 deq；同拍不同 ID 与同 ID 冲突；复用轮次；12 槽反序全池与两端 0/11；并用关键交叉区分正确规则与代表性错误（按 ID 数值排序、按端口逆序、提前使用 next-age、复用继承旧年龄、错误过滤 ready）。残余大空间组合由后续阶段按合法随机和真实运行报告补充，不以抽样代替已确认要求。
- 域外与不适用：握手/背压/时钟使能（DUT 无相应端口，不适用）；非法 ready（out-of-domain）；stale-ready post-edge（out-of-domain）；内部 age_* 不作 oracle；40-entry 索引 12..39 不在当前 12-bit 导出端口。
- 未确认残余：AGE-POOL 的 40-entry 合同与实际 12-entry RTL 冲突保持 open，next_action 为请设计/接口负责人确认目标规模与对应 RTL；derive/document-free 下全部 inferred 候选待提供启动时确认文档并重启盘点后才能升级为 confirmed；确认前不宣称 AGE-POOL 或整体 DUT 通过。

## 实现与检查

后续 tests 以 @pytest.mark.scenario("S-...") 关联本规格场景 ID；事务 API 与 checker 使用独立有序 ID 列表模型，不读取 DUT 内部 age_*；monitor 在 DriveStable 与 RisingEdge 采样 io_out[11:0] 并逐位比较；coverage 组按结果域（非空 one-hot、空集全 0、pre-edge、post-edge 合法后继）记录实际观察与比较。场景标签和 bin 命中只声明关联，不替代真实比较与完成义务。新增类别或结果域时同步 coverage 实现与 tests 内一致性自检，对账行为族、结果域、场景 ID 与 requirement，不留空白或“其他”兜底。

## 退出与残余

全部 active 场景须在真实原生 DUT 上执行并完成独立 expected 比较与 completion 义务；S-POOL-40 在负责人确认前保持 deferred 且矩阵为 gap，不计 checked 或 PASS；S-ILLEGAL-READY 与 S-STALE-READY-POSTEDGE 保持 out-of-domain，不比较也不计通过；S-RESET-* 不以复位期输出 0 单独结清旧生命周期；S-REMOVE-SINGLE-MULTI 与 S-OVERLAP-SAME 不以 deq 位置位直接判完成。存在真实 FAIL、未关闭必验缺口或未确认要求时，整体结论保持 INCOMPLETE/FAIL，不宣称 DUT 已通过。

```yaml
kind: verification
dut: AgeDetector_36
behavior_matrix:
  - scenario: S-RESET-INIT
    outcome: "复位释放后空 ready 输出 12'h000"
    status: planned
  - scenario: S-RESET-INIT
    outcome: "复位释放后非空合法 ready 选新顺序最老项 one-hot"
    status: planned
  - scenario: S-RESET-ACTIVE
    outcome: "活动中复位清除旧生命周期并按反向新顺序重建"
    status: planned
  - scenario: S-RESET-ACTIVE
    outcome: "复位期 ready=0 输出全 0 仅作现象，不单独结清旧生命周期"
    status: planned
  - scenario: S-ORDER-SINGLE
    outcome: "单路逐拍入队时先到项先于后到项，与 ID 数值顺序无关"
    status: planned
  - scenario: S-ORDER-MULTI
    outcome: "同拍多端口入队按端口 0→1→2 建立年龄（含稀疏端口）"
    status: planned
  - scenario: S-READY-DOMAINS
    outcome: "空 ready 输出全 0"
    status: planned
  - scenario: S-READY-DOMAINS
    outcome: "单项/全体/屏蔽全局最老子集选择正确最老项"
    status: planned
  - scenario: S-READY-DOMAINS
    outcome: "多次改 ready 后恢复相同选择且年龄不变"
    status: planned
  - scenario: S-REMOVE-SINGLE-MULTI
    outcome: "单/多项删除后剩余相对顺序保持且被删项不再选中"
    status: planned
  - scenario: S-REMOVE-SINGLE-MULTI
    outcome: "删除不存活 ID 幂等且不产生新项"
    status: planned
  - scenario: S-REMOVE-SINGLE-MULTI
    outcome: "全部删除后合法查询输出全 0"
    status: planned
  - scenario: S-OVERLAP-DIFF
    outcome: "同拍删旧 ID 并入新 ID 为原子边界，新项排在存活旧项之后"
    status: planned
  - scenario: S-OVERLAP-SAME
    outcome: "同 ID 同拍删除优先，该次 enq 不建生命周期"
    status: planned
  - scenario: S-OVERLAP-SAME
    outcome: "下一独立拍 enq 重建新生命周期并可被选中"
    status: planned
  - scenario: S-REUSE-ROUNDS
    outcome: "重用已删 ID 为最年轻项且不继承旧年龄"
    status: planned
  - scenario: S-REUSE-ROUNDS
    outcome: "12 槽乱序多轮复用保持真实到达顺序"
    status: planned
  - scenario: S-TIMING-PRE-POST
    outcome: "删除拍 pre-edge 选旧最老项，不提前使用本拍 next-age"
    status: planned
  - scenario: S-TIMING-PRE-POST
    outcome: "上升沿后合法 ready 下选剩余最老后继"
    status: planned
  - scenario: S-TIMING-PRE-POST
    outcome: "删除拍 post-edge 陈旧 ready 瞬态"
    status: out-of-domain
    reason: "删除后 ready 仍含已删 ID、不属于新存活集，属合法域外瞬态；不比较，见 S-STALE-READY-POSTEDGE"
  - scenario: S-HOLD-IDLE-READY
    outcome: "无 enq/deq 空闲拍年龄顺序不变且可重复查询"
    status: planned
  - scenario: S-HOLD-IDLE-READY
    outcome: "仅改 ready 不改年龄，恢复后结果一致"
    status: planned
  - scenario: S-POOL-RTL12
    outcome: "12 槽位 0..11 全部参与选择且 0/11 两端被区分"
    status: planned
  - scenario: S-POOL-RTL12
    outcome: "全池反序/乱序插入与选择保持真实到达顺序"
    status: planned
  - scenario: S-POOL-40
    outcome: "40-entry 合同槽位 36..39 与 0/39 两端选择"
    status: gap
    reason: "design__age.md 40 entries 与实际 12-bit RTL 冲突，AGE-POOL 为 open；当前端口无法合法驱动槽位 36..39，需设计/接口负责人确认目标参数化/RTL 后补例，确认前不宣称 AGE-POOL 已证明"
  - scenario: S-ILLEGAL-READY
    outcome: "ready 含非存活 ID 的结果"
    status: out-of-domain
    reason: "io_ready 非当前存活项子集属合法输入域外，结果未定义；不用于覆盖或 PASS"
  - scenario: S-STALE-READY-POSTEDGE
    outcome: "删除后 ready 未撤回的 post-edge 输出"
    status: out-of-domain
    reason: "已删 ID 不属于新存活集，属合法域外瞬态不比较；下一拍恢复合法 ready 后继续检查"
scenarios:
  - id: S-RESET-INIT
    requirement: AGE-RESET
    stimulus: "上游 enq/deq/ready 生产者角色在 clock 下降沿后保持 io_enq_0/1/2=0、io_deq=0、io_ready=0，复位源施加 reset=1 异步高有效脉冲并释放；释放后上游 enq 生产者在下降沿后依次经 io_enq_0/1/2 驱动合法 one-hot 建立非空池，下游 ready 生产者给出合法子集；属无握手单周期事件采样（上升沿更新年龄），输入电平保持到上升沿。"
    expected: "复位清空全部旧先后关系；释放后空 ready 时 io_out=12'h000；按复位后新入队顺序（同拍端口 0→1→2）在合法 ready 子集中组合选出最老项 one-hot，不按 ID 数值排序。"
    oracle: "独立有序 ID 列表模型，来源为 design__age.md 业务语义与实际 RTL 端口/时序（basis: inferred；不复制 RTL 66 位年龄矩阵、不读取内部 age_*）；next_action: 请用户/操作者提供确认的独立要求文档并重启盘点后再升级为 confirmed。"
    completion: "每个复位后入队且仍存活的项都须在后续合法 ready 查询中被下游检查角色于 DriveStable 与 clock 上升沿实际采样 io_out[11:0] 并逐位比较通过；复位取消旧生命周期义务，但不以复位期 io_out=0 单独结清任何旧项。"
    status: active
  - id: S-RESET-ACTIVE
    requirement: AGE-RESET
    stimulus: "上游生产者先在下降沿后合法入队多个项建立非空池并实际查询；随后在 io_enq_0/1/2=0、io_deq=0、io_ready=0 时由复位源施加 reset=1 异步脉冲并释放；释放后按与旧顺序相反的 ID 到达顺序经 io_enq_0/1/2 重新入队，下游 ready 生产者提供合法子集；检查角色在 DriveStable 与上升沿采样 io_out，属无握手单周期事件与组合传播。"
    expected: "复位后全部旧生命周期被取消，旧项不再被选中；重建后按新到达顺序选择最老项；释放后空 ready 输出 12'h000，非空合法 ready 输出新最老项 one-hot。"
    oracle: "独立有序 ID 列表模型（复位清空列表后按新到达顺序追加），basis: inferred；不读取内部 age_*；next_action: 取得确认独立要求文档后升级 confirmed。"
    completion: "旧项义务由复位取消但不以复位期 0 输出结清；每个重建后存活项须在后续合法拍被下游检查角色于 DriveStable 与上升沿采样 io_out[11:0] 并逐位比较通过。"
    status: active
  - id: S-ORDER-SINGLE
    requirement: AGE-ORDER
    stimulus: "复位释放后，上游 enq 生产者在不同拍下降沿后经 io_enq_0（并轮换 io_enq_1/io_enq_2）逐拍送合法 one-hot 单项，使后到 ID 数值小于先到 ID；下游 ready 生产者逐次给出只含两两组合的合法子集与全 ready 子集；检查角色在 DriveStable 与上升沿采样 io_out，属单周期事件与组合传播。"
    expected: "先到达的存活项比后到达项老；io_out 选中 ready 子集中最早到达项 one-hot，不选择数值最小 ID；空 ready 输出 12'h000。"
    oracle: "独立有序 ID 列表模型（按入队拍追加，不按 ID 数值排序），basis: inferred；next_action: 取得确认独立要求文档后升级 confirmed。"
    completion: "每个存活项都在至少一次合法 ready 子集查询中被下游检查角色于 DriveStable 与上升沿采样 io_out[11:0] 并逐位比较通过；以 ID 与到达顺序相反的成对样本区分数值最小错误规则。"
    status: active
  - id: S-ORDER-MULTI
    requirement: AGE-ORDER
    stimulus: "上游 enq 生产者在同一拍下降沿后驱动两个或三个 io_enq_* 端口为合法 one-hot，非空端口 ID 互异且 ID 数值顺序与端口 0→1→2 年龄顺序相反；另覆盖稀疏端口组合（0+2、1+2、0+1、仅 1、仅 2）；下游 ready 生产者按端口对与全 ready 提供合法子集；检查角色在 DriveStable 与上升沿采样 io_out，属单拍事件与组合传播。"
    expected: "同拍入队项按端口 0→1→2 建立年龄（端口 0 最老、端口 2 最年轻），与 ID 数值无关；后续单拍项比同拍所有项年轻；ready 子集选择其中最早到达项 one-hot。"
    oracle: "独立有序 ID 列表模型（按拍及端口 0→1→2 追加），basis: inferred；next_action: 取得确认独立要求文档后升级 confirmed。"
    completion: "每种端口组合下的每对端口顺序都须由下游检查角色于 DriveStable 与上升沿采样 io_out[11:0] 的实际选择区分并逐位比较通过；按 ID 排序或按端口逆序的错误算法须产生可检查差异。"
    status: active
  - id: S-READY-DOMAINS
    requirement: AGE-READY
    stimulus: "建立多个存活项后不再 enq/deq；下游 ready 生产者在下降沿后依次驱动 io_ready=0、单项位、全存活位、屏蔽全局最老位的子集及交替子集，再恢复全 ready；io_enq_0/1/2=0 且 io_deq=0；io_ready 到 io_out 为组合传播，检查角色在 DriveStable 与上升沿采样 io_out。"
    expected: "io_out 为当前寄存年龄下 io_ready 与存活集交集的最老项 one-hot；io_ready=0 输出 12'h000；单项 ready 选中该项；全 ready 选全局最老；屏蔽全局最老后选次老；多次改 ready 不改变年龄关系。"
    oracle: "独立有序 ID 列表模型与 regOut=true 组合选择语义，basis: inferred；不读取内部 age_*；next_action: 取得确认独立要求文档后升级 confirmed。"
    completion: "空集、单项、全体、屏蔽全局最老与多次改 ready 恢复的每个合法快照都须由下游检查角色于 DriveStable 与上升沿采样 io_out[11:0] 并与独立模型逐位比较通过，且恢复后的选择可重复。"
    status: active
  - id: S-REMOVE-SINGLE-MULTI
    requirement: AGE-REMOVE
    stimulus: "上游 deq 生产者在下降沿后经 io_deq[11:0] 驱动合法 bitmap：仅删当前最老项、删非最老项、同拍删多项、删全部存活项、仅置位非存活 ID 的幂等空删除；同拍 enq 端口保持 0 或按场景合法驱动；下游 ready 生产者在删除后撤回已删 ID 使 io_ready 为当前存活子集；检查角色在删除拍 DriveStable 与后续合法拍上升沿采样 io_out；删除后重新入队重建并选择。"
    expected: "删除拍 pre-edge 仍按旧状态选择；上升沿后剩余项相对顺序保持且被删项不再被选中；删除不存活 ID 不产生新项也不改变其他项年龄；全部删除后合法查询输出 12'h000；重建后按新到达顺序选择。"
    oracle: "独立有序 ID 列表模型（删除移除对应 ID），basis: inferred；不复制 RTL 年龄矩阵；next_action: 取得确认独立要求文档后升级 confirmed。"
    completion: "不能仅因 io_deq 位置位判删除完成；每个被删项生命周期须由删除后不含该 ID 的合法 ready 选择或后续重建证据，经下游检查角色于 DriveStable 与上升沿采样 io_out[11:0] 并逐位比较通过后结清；剩余存活项须在后续合法查询中被选中并比较通过。"
    status: active
  - id: S-OVERLAP-DIFF
    requirement: AGE-OVERLAP
    stimulus: "先建立存活池；同拍下降沿后上游 enq 生产者经 io_enq_* 驱动一个新 ID 的 one-hot，同时 deq 生产者经 io_deq 置位一个不同旧 ID；下游 ready 生产者同拍提供合法旧状态 ready 子集，并在上升沿后撤回被删旧 ID 使 ready 属于新存活集；检查角色在 DriveStable 与后续合法上升沿采样 io_out，属单周期事件与组合传播。"
    expected: "同拍删除旧 ID 与入队新 ID 构成原子生命周期边界：旧 ID 被删除，新 ID 按该拍端口 0→1→2 顺序追加在既有存活项之后成为较年轻项；pre-edge 选择仍用旧状态，post-edge 合法 ready 下选择新最老项。"
    oracle: "独立有序 ID 列表模型（同拍先删后按端口追加），basis: inferred；next_action: 取得确认独立要求文档后升级 confirmed。"
    completion: "旧项删除须由后续不含旧 ID 的合法选择结清；新入队项须在后续合法 ready 查询中被下游检查角色于 DriveStable 与上升沿采样 io_out[11:0] 实际选中并逐位比较通过。"
    status: active
  - id: S-OVERLAP-SAME
    requirement: AGE-OVERLAP
    stimulus: "上游 enq 生产者经某 io_enq_* 驱动 ID X 的 one-hot，同时 deq 生产者经 io_deq 置位同一 ID X；同拍下游 ready 生产者按旧存活集提供合法子集，上升沿后撤回 X 使 ready 为当前存活子集；随后在另一独立拍再次经 io_enq_* 入队 X 并提供合法 ready 查询；检查角色在 DriveStable 与上升沿采样 io_out，属单周期事件。"
    expected: "同 ID 同拍删除优先：该拍 enq 不建立新生命周期，X 在上升沿后不存活、不可被合法 ready 选中；下一独立拍 enq X 才建立新生命周期并作为最年轻项参与选择，不继承旧年龄。"
    oracle: "独立有序 ID 列表模型（同 ID 同拍删除优先于 enq），basis: inferred；next_action: 取得确认独立要求文档后升级 confirmed。"
    completion: "同拍后须以不含 X 的合法 ready 查询确认 X 未被建立，再以独立 enq 后的实际选择，由下游检查角色于 DriveStable 与上升沿采样 io_out[11:0] 并逐位比较确认新生命周期；仅检查 deq 位或仅看当拍输出不足以结清。"
    status: active
  - id: S-REUSE-ROUNDS
    requirement: AGE-REUSE
    stimulus: "先建立多项存活池；上游 deq 生产者先删当前最老 ID，随后在独立拍由 enq 生产者重新入队同一 ID；重复多轮并覆盖 12 个槽位乱序循环入队、删除与复用；下游 ready 生产者每次提供合法子集（含区分复用 ID 与旧存活项的成对 ready）；检查角色在复用后各合法拍 DriveStable 与上升沿采样 io_out。"
    expected: "被复用 ID 按重新入队时刻成为最年轻项，不继承旧年龄；每轮选择结果与独立有序列表的当前到达顺序一致；12 槽乱序循环保持真实到达顺序。"
    oracle: "独立有序 ID 列表模型（删除后重新追加），basis: inferred；next_action: 取得确认独立要求文档后升级 confirmed。"
    completion: "复用前旧生命周期须已删除并由后续选择结清；复用后每个新生命周期须在合法 ready 查询中被下游检查角色于 DriveStable 与上升沿采样 io_out[11:0] 实际选中并逐位比较通过；至少覆盖 12 槽乱序与多轮复用。"
    status: active
  - id: S-TIMING-PRE-POST
    requirement: AGE-TIMING
    stimulus: "建立多个存活项且当前 io_ready 含当前最老项与其他项；在拍 T 下降沿后 deq 生产者经 io_deq 删除当前 ready 最老项（同拍 io_ready 仍为删除前合法子集），检查角色在拍 T DriveStable 采样 io_out；上升沿后下游 ready 生产者撤回被删项使 io_ready 属于新存活集，检查角色在拍 T+1 的 DriveStable 与上升沿采样 io_out；pre-edge 组合传播用旧寄存年龄，post-edge 随新年龄变化。"
    expected: "拍 T pre-edge 必须按当前寄存年龄选中旧最老项，不得提前使用本拍 io_deq 的 next-age；上升沿后年龄更新，合法 ready 下选中剩余项中最老后继；不存在同拍提前跳到后继的组合输出。"
    oracle: "独立有序 ID 列表模型分 pre-edge（旧列表）与 post-edge（应用删除后新列表）两相，basis: inferred；next_action: 取得确认独立要求文档后升级 confirmed。"
    completion: "pre-edge 与 post-edge 两相均须由下游检查角色于 DriveStable 与上升沿采样 io_out[11:0] 并逐位比较通过；删除拍上升沿后若 ready 未撤回而含已删 ID，该 post-edge 属合法域外不比较也不计通过。"
    status: active
  - id: S-HOLD-IDLE-READY
    requirement: AGE-HOLD
    stimulus: "建立存活池后连续多个空闲拍由上游 enq 生产者保持 io_enq_0/1/2=0、deq 生产者保持 io_deq=0；下游 ready 生产者保持同一合法子集，随后仅改变 io_ready（空/单/全子集）再恢复全 ready，不施加 enq/deq；检查角色在空闲拍与 ready 变化后的 DriveStable 与上升沿采样 io_out，属电平保持与组合传播。"
    expected: "无 enq/deq 时年龄关系不变；相同 ready 下 io_out 在连续拍逐位相同且可重复；仅改 ready 只改变组合选择结果，不改变年龄顺序，恢复全 ready 后回到原全局最老选择。"
    oracle: "独立有序 ID 列表模型（无 enq/deq 时列表不变），basis: inferred；next_action: 取得确认独立要求文档后升级 confirmed。"
    completion: "至少完成空闲保持与改 ready 后恢复的可重复查询比较，两次相同 ready 的 io_out[11:0] 由下游检查角色于 DriveStable 与上升沿采样并逐位一致且与独立模型相等。"
    status: active
  - id: S-POOL-RTL12
    requirement: AGE-POOL
    stimulus: "针对实际导出的 12-bit 端口，上游 enq 生产者按 12 个槽位 ID 0..11 的反数值顺序与任意乱序（经 io_enq_0/1/2 单路/多路/稀疏组合）建立满池；下游 ready 生产者查询池两端 ID 0 与 ID 11、单项/全池/屏蔽最老等合法子集；删除并复用后再次查询；检查角色在 DriveStable 与上升沿采样 io_out[11:0]。"
    expected: "实际 12 个槽位 0..11 全部能参与年龄选择，池两端 0/11 与全池反序插入/选择结果符合到达顺序；不越界到不存在的索引；不宣称 40-entry 合同。"
    oracle: "独立有序 ID 列表模型覆盖 12 个实际导出槽位，basis: inferred；参数规模冲突 open 不影响 12-bit RTL 可观察域；next_action: 取得确认独立要求文档后升级 confirmed。"
    completion: "12 个实际槽位均须至少一次被下游检查角色于 DriveStable 与上升沿采样 io_out[11:0] 实际选中并逐位比较通过，池两端 0 与 11 的选择须被区分；本场景只覆盖 12-entry RTL 可观察部分，不结清 40-entry 合同。"
    status: active
  - id: S-POOL-40
    requirement: AGE-POOL
    stimulus: "按 design__age.md 的 40-entry 合同，计划经 40-bit 端口的 io_enq_0/1/2、io_deq、io_ready 驱动槽位 36..39 及 0/39 两端并比较 40-bit io_out；当前导出 AgeDetector_36.sv 仅有 12-bit 端口，无法合法驱动这些值。"
    expected: "待设计/接口负责人确认本次目标为实际 12-entry RTL 还是 40-entry 参数化并给出对应 RTL 后，按确认的 40 槽位有序列表模型定义最老选择期望。"
    oracle: "尚无独立依据：design__age.md 第 3/34 行 40 entries 与实际 RTL 12-bit 端口及 66 个年龄位冲突，AGE-POOL basis 为 open；next_action: 请设计/接口负责人确认目标规模与对应 RTL 后再定义 oracle 与场景。"
    completion: "确认前不执行、不计 checked 或 PASS；确认后须补齐 40 槽位两端与高槽位 36..39 的实际选择比较。"
    status: deferred
    reason: "design__age.md 记录 40 entries 与实际 12-bit RTL 冲突，AGE-POOL 保持 open；当前端口无法合法驱动 40-entry 槽位，需负责人确认目标参数化/RTL 后补例，承接方为设计/接口负责人。"
  - id: S-ILLEGAL-READY
    requirement: AGE-READY
    stimulus: "计划或禁止：上游 ready 生产者给出包含非存活 ID 的 io_ready，即不是当前存活项子集；本规格不把它作为合法刺激，不用于提高覆盖或宣称无效项过滤已测。"
    expected: "未定义；DUT 不导出 valid/occupancy，也不内部过滤 ready；无独立 expected。"
    oracle: "无：合法输入域外，design__age.md 合法输入与观察域明确结果未定义。"
    completion: "不执行、不比较、不计 checked；若未来需关闭须由负责人提供独立定义与观察依据。"
    status: out-of-domain
    reason: "io_ready 非当前存活项子集属合法输入域外，结果未定义；design__age.md 第 17 行禁止用该输入提高覆盖或宣称无效项过滤已测。"
  - id: S-STALE-READY-POSTEDGE
    requirement: AGE-TIMING
    stimulus: "计划或禁止：删除拍上升沿后 io_ready 仍包含已删 ID（未及时撤回），形成不属于新存活集的瞬态 ready；本规格不比较该 post-edge 值，要求下一拍撤回为合法子集再继续检查。"
    expected: "合法域外瞬态，不定义期望；合法检查只在 ready 同时属于新存活集的拍进行。"
    oracle: "无：design__age.md 第 18 行明确该 post-edge 不比较、不伪造过滤结果。"
    completion: "不比较、不计 checked；检查器需在下一拍恢复合法 ready 后继续逐位比较，避免把瞬态值当作过滤语义证据。"
    status: out-of-domain
    reason: "删除后 ready 未撤回导致 post-edge 已删 ID 不属于新存活集，属合法域外瞬态；不比较且不作为 PASS 证据。"
```


## 基础事务 API 最小合同与独立判据

本节定义后续基础事务 API 测试（S-* 场景的实现入口）共同使用的最小合法事务、生命周期阶段和独立 expected；本阶段只实现 API 与判据定义，不执行或宣称后续场景通过。

- 最小合法事务字段（全部必填，缺字段或未知字段在构造时拒绝，不默认补零）：`enq_ports` 三个端口掩码、`deq` 12-bit bitmap、`ready` 12-bit 合法子集、`reset` 0/1。`reset=1` 时其余输入必须为 0。
- 合法域：每端口 0 或 one-hot 且非空端口 ID 互异；不得对仍存活且本拍不删除的 ID 重复 enq；`deq` 可删多项且删非存活 ID 幂等；同 ID enq/deq 删除优先；`ready` 必须是当前存活项子集；非法 ready 与删除后 stale-ready post-edge 属域外，不比较、不采样、不计 PASS。
- 独立 expected（oracle）：仅由输入历史维护有序 ID 列表（按拍先删除，再按端口 0→1→2 追加；复位清空）；`io_out` 期望为 `ready ∩ 存活项` 中最早到达项的 one-hot，空集为 12'h000；不复制 RTL 66 位年龄矩阵、不读取内部 `age_*`，不按 ID 数值排序。basis 保持 inferred，next_action 为取得确认独立文档后升级 confirmed；AGE-POOL 40-entry 冲突保持 open。
- 生命周期与阶段区分（环境 API `ut_project/env/__init__.py`）：
  - 请求发射 `launch`：先做静态与历史合法域校验（非法请求在驱动前拒绝），再在 FallingEdge 后驱动并保持输入到 DriveStable；不直接写物理引脚、不在 Execution 内额外 Step。
  - 接受 `accept`：DUT 无上游 ready/valid 接受信号，接受定义为上升沿对保持电平的单周期采样事件；发射完成不等于已接受。
  - 响应/观察 `observe`：消费 DriveStable pre-edge 与 RisingEdge post-edge 公开端口快照，与独立有序列表逐位比较 `io_out[11:0]`；删除拍 pre-edge 用旧状态，post-edge 仅当 ready 属于新存活集时比较，stale-ready post-edge 域外不比较不采样。
  - 完成 `complete`/`finish`：观察到的合法相位均已比较后结清该笔义务；`finish` 在有未结清事务时拒绝完成，并返回 offered/launched/accepted/observed/completed/failed/cancelled/outstanding 计数与守恒状态；复位取消旧生命周期仅计入 cancelled，不以复位期输出 0 单独结清旧项。
- 后续基础 API 测试只调用上述环境方法表达事务与断言，不直接驱动/轮询物理引脚；场景 ID、独立 expected 与完成义务仍按上文矩阵与 scenarios 定义。测试标签与覆盖 bin 命中不替代实际比较。

## 覆盖实现与采样点

本节记录验证规格场景/检查点到 `ut_project/coverage.py` 的实现关联与拟用采样入口；当前阶段只做定义与采样接口核对，不声称已运行或已通过。覆盖组均为 `CoverGroupDef`/`CoverPointDef`/`Bin.values` 功能 bin，统一在 `AgeCoverage.sample_beat(BeatObservation)` 中消费合法且已独立比较的 pre/post 快照；非法 ready 与删除后 stale-ready post-edge 不采样。`G-AUX-SELFCHECK` 使用 `capture=False` 仅作局部自检，不计入正式功能覆盖。

| Checkpoint | Requirement | Coverage group | 场景 | 合法激励入口 | 采样相位与有效条件 | 比较位置（后续环境阶段接入） |
|---|---|---|---|---|---|---|
| C-RESET | AGE-RESET | G-RESET | S-RESET-INIT, S-RESET-ACTIVE | reset=1 且 enq/deq/ready=0；释放后合法重新入队 | DriveStable pre-edge 与 post-edge；reset 输入全 0，post-reset ready 为存活子集 | 独立有序 ID 列表 vs io_out[11:0]（monitor/checker） |
| C-ORDER | AGE-ORDER | G-ORDER | S-ORDER-SINGLE, S-ORDER-MULTI | 单路/多路/稀疏端口合法 one-hot enq | pre/post；reset=0、非空端口 ID 互异、ready 为存活子集 | 独立到达顺序列表 vs io_out[11:0] |
| C-READY | AGE-READY | G-READY | S-READY-DOMAINS | 空/单/全/屏蔽全局最老/其他合法子集/恢复 | pre/post；ready 必须为当前存活子集 | 独立有序列表 oldest eligible vs io_out[11:0] |
| C-REMOVE | AGE-REMOVE | G-REMOVE | S-REMOVE-SINGLE-MULTI | 单/多/全/非存活幂等 deq bitmap | 删除拍 pre 旧状态；post 仅在 ready 属于新存活集时比较 | 独立列表删除与选择 vs io_out[11:0] |
| C-OVERLAP | AGE-OVERLAP | G-OVERLAP | S-OVERLAP-DIFF, S-OVERLAP-SAME | 同拍不同 ID/同 ID enq+deq，随后独立 enq | pre/post；同 ID 删除优先；post ready 属于新存活集 | 独立原子删后追加模型 vs io_out[11:0] |
| C-REUSE | AGE-REUSE | G-REUSE | S-REUSE-ROUNDS | 删除后独立重新 enq 同 ID；多轮与 12 槽循环 | pre/post；旧生命周期已删、ready 合法 | 独立到达顺序列表（删后追加）vs io_out[11:0] |
| C-TIMING | AGE-TIMING | G-TIMING | S-TIMING-PRE-POST | 多 ready 项时删除当前最老，再合法查询后继 | pre 旧寄存年龄；post 新年龄且 ready 属于新存活集；stale-ready post 不比较 | 独立 pre/post 模型 vs io_out[11:0] |
| C-HOLD | AGE-HOLD | G-HOLD | S-HOLD-IDLE-READY | 空闲拍 enq=deq=0；仅改 ready 与恢复 | pre/post；无状态更新、ready 合法 | 未变独立顺序与重复 io_out[11:0] |
| C-POOL | AGE-POOL | G-POOL | S-POOL-RTL12 | 12 槽 0..11 全参与，含 0/11 两端与乱序/满池 | pre/post；仅 12-entry RTL 可观察域 | 独立 12 槽顺序模型 vs io_out[11:0] |

出域/缺口保持不进入功能 bin：S-POOL-40（40-entry 合同与 12-bit RTL 冲突，AGE-POOL open）记为 gap；S-ILLEGAL-READY 与 S-STALE-READY-POSTEDGE 记为 out-of-domain，不采样、不用于 PASS。`coverage_traceability_issues()` 与 `sampling_contract_issues()` 只做 ID/字段关联的静态自检，不证明功能正确性；实际采样、字段比较和完成义务须在后续环境自检与真实用例中核对。


覆盖策略核对（`COVERAGE_POLICY`）：所有功能组与覆盖点使用 Toffee 默认 goal/hit threshold/weight；未设置 ignore，未降低目标或删除 bin。交叉采用显式闭合分类覆盖点（order_cross、ready_cross、remove_cross、overlap_cross、timing_cross、hold_cross、reuse_cross、pool_cross），每个交叉格对应单一确定 bin；如后续需修订覆盖模型，须记录依据与影响并重跑受影响证据。辅助自检组 `G-AUX-SELFCHECK` 仅 `capture=False` 本地采样，不进入正式功能覆盖 JSON；其 bin 命中同样不构成 DUT 功能通过证据。

## 逐场景用例模板与入口关联（templates 阶段核对）

本节记录 templates 阶段对 active 场景与已登记测试路径（`ut_project/tests`）及真实 scenario ID 的逐项对账。12 个 active 场景在既有 `ut_project/tests/test_basic_api.py` 中均已有真实实现，本阶段只核对关联，未重写实现，也未新增 `assert False, "Not implemented"` 占位模板；不存在缺少入口的 active 场景。非 active 场景（S-POOL-40 deferred、S-ILLEGAL-READY 与 S-STALE-READY-POSTEDGE out-of-domain）按规格不建立功能模板，也不得出现在任何 `@pytest.mark.scenario` 标记中。`ut_project/tests/test_probe_tmp.py` 为空文件（0 字节、无收集用例），不构成场景模板，也不计任何功能证据。

| 场景 ID | 注册测试入口 nodeid | 实现与关联核对 |
|---|---|---|
| S-RESET-INIT | `tests/test_basic_api.py::test_reset_init_rebuild_order` | 既有真实实现，`@pytest.mark.scenario("S-RESET-INIT")` 关联一致；复位释放、空 ready 全 0 与按新顺序选择均经 env 事务 API 实际比较 |
| S-RESET-ACTIVE | `tests/test_basic_api.py::test_active_reset_clears_and_rebuilds_reverse_order` | 既有真实实现，`@pytest.mark.scenario("S-RESET-ACTIVE")` 关联一致；旧生命周期取消与反向重建均经 env 事务 API 实际比较 |
| S-ORDER-SINGLE | `tests/test_basic_api.py::test_order_single_arrival_not_numeric`；`tests/test_basic_api.py::test_api_lifecycle_and_first_contract_response` | 既有真实实现，两个节点均标记 `S-ORDER-SINGLE`；到达顺序、非数值顺序与显式 launch/accept/observe/complete 生命周期均实际断言 |
| S-ORDER-MULTI | `tests/test_basic_api.py::test_order_multi_port_order_and_sparse_ports` | 既有真实实现，`@pytest.mark.scenario("S-ORDER-MULTI")` 关联一致；端口 0→1→2 与稀疏端口组合均实际比较 |
| S-READY-DOMAINS | `tests/test_basic_api.py::test_ready_subset_domains_and_rewrites` | 既有真实实现，`@pytest.mark.scenario("S-READY-DOMAINS")` 关联一致；空/单/全/屏蔽最老/恢复 ready 子集均实际比较 |
| S-REMOVE-SINGLE-MULTI | `tests/test_basic_api.py::test_remove_single_multi_and_idempotent` | 既有真实实现，`@pytest.mark.scenario("S-REMOVE-SINGLE-MULTI")` 关联一致；单/多/全/幂等删除与重建选择均实际比较 |
| S-OVERLAP-DIFF | `tests/test_basic_api.py::test_overlap_different_id_delete_and_enqueue_atomic` | 既有真实实现，`@pytest.mark.scenario("S-OVERLAP-DIFF")` 关联一致；同拍删旧+入新原子边界与后继选择均实际比较 |
| S-OVERLAP-SAME | `tests/test_basic_api.py::test_overlap_same_id_delete_wins_then_independent_enqueue[0]`、`[1]`、`[2]` | 既有真实实现，按端口 0/1/2 参数化的 3 个节点均标记 `S-OVERLAP-SAME`；同 ID 删除优先与独立拍重建均实际比较 |
| S-REUSE-ROUNDS | `tests/test_basic_api.py::test_reuse_rounds_and_twelve_slot_cycle` | 既有真实实现，`@pytest.mark.scenario("S-REUSE-ROUNDS")` 关联一致；多轮复用与 12 槽循环均实际比较 |
| S-TIMING-PRE-POST | `tests/test_basic_api.py::test_timing_registered_age_pre_post` | 既有真实实现，`@pytest.mark.scenario("S-TIMING-PRE-POST")` 关联一致；删除拍 pre-edge 旧寄存年龄与 post-edge 合法后继均实际比较 |
| S-HOLD-IDLE-READY | `tests/test_basic_api.py::test_hold_idle_and_ready_only_changes` | 既有真实实现，`@pytest.mark.scenario("S-HOLD-IDLE-READY")` 关联一致；空闲保持与仅改 ready 后恢复均实际比较 |
| S-POOL-RTL12 | `tests/test_basic_api.py::test_pool_12_slots_reverse_fill_and_endpoints` | 既有真实实现，`@pytest.mark.scenario("S-POOL-RTL12")` 关联一致；12 槽 0..11 全参与、0/11 两端与反序满池均实际比较，不宣称 40-entry 合同 |

静态一致性自检：新增 `ut_project/tests/test_scenario_traceability.py`（仅 `@pytest.mark.selftest`，不驱动 DUT、不计 DUT 功能证据），核对 active 场景集合与测试源码中真实 `@pytest.mark.scenario` 标记集合双向一致、非 active 场景不出现功能模板标记、每个 `@pytest.mark.api` 测试均关联已声明 active 场景，并调用 `coverage_traceability_issues()`、`sampling_contract_issues()`、`coverage_policy_issues()` 确认覆盖台账静态关联为空问题。

已有关联运行证据：上述 15 个 api nodeid 在既有 delta 运行 `results/20261225T141717Z-24ca04b1`（seed=17）中均为 PASS；该运行是已有实现的执行记录，本阶段模板核对与静态自检本身不替代真实 DUT 比较，也不宣称整体 DUT 或未确认要求通过。

## 功能点反查与覆盖采样修订（refine_tests 阶段）

本阶段对照设计规格的 requirements/checkpoints 与本文 12 个 active 场景反查测试节点、合法输入域、观察/比较位置及禁止副作用，并修订覆盖消费路径的采样缺陷与缺失的合法刺激；不新增非 active 场景，不修改独立 expected 公式与合法输入域。

- 采样缺陷修正：删除拍 post-edge 的归属需要上一拍 pre 状态，环境为比较与覆盖消费保留 `prev_pre_alive/prev_pre_order`；复用/重建 ID 以及同 ID 删除优先后独立重建的选中发生在后续合法拍（合法 `io_ready` 必须是 pre 存活子集，不能包含当拍新入队 ID），改为跨拍 pending 跟踪并在实际选中拍记录覆盖；复位时清理跨 epoch 跟踪集合。
- 合法刺激补齐（均落在既有 active 场景用例中）：S-ORDER-MULTI 增加存活 ready 下的多端口/稀疏端口/ID 逆序 enq 比较；S-READY-DOMAINS 增加四项池中排除全局最老的多项 ready 子集；S-REMOVE-SINGLE-MULTI 增加多项部分删除、删除后合法后继与重建选中；S-OVERLAP-DIFF/S-OVERLAP-SAME 增加 ready 排除被删 ID 的合法 post-edge 比较；S-REUSE-ROUNDS 与 S-TIMING-PRE-POST 通过采样修正覆盖复用选中与 pre/post 后继。
- 覆盖 bin 语义修订（不删除 bin、不降低 goal、不缩小交叉）：原 `reset_context.other`、`reset_result_domain.other`、`ready_cross.other` 为仅由非法或错误输出触发的 catch-all，在合法且已比较拍上不可达；按独立合法行为定义为 `post_reset_state_change_activity`（复位后含 enq/deq 状态更新的合法拍）与 `subset_excluding_oldest_next`（ready 多项子集排除全局最老时选择次老项）。bin 数量与 100% goal 保持不变，验收范围未缩小；覆盖证据仍只来自合法 DUT 拍与独立有序列表比较，不使用非法 ready、stale-ready post-edge 或辅助自检组。

