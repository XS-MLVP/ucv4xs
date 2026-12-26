
# LqPAddrModule_1 验证规格

状态：基于 `ut_project/docs/spec/design/LqPAddrModule_1.md` 的候选行为（全部 `inferred`/`open`，derive 模式、`documents={}`，无独立权威规格）细化场景、等价类边界与完成义务。本文件只声明计划、独立 oracle 来源与缺口处置，不填写尚未执行的 pass/fail。实际运行结果由后续同轮运行与报告给出。

## 行为划分与来源映射

本 DUT 是 56 槽位×24 位 CAM：3 个合法写口在 `clock` 上升沿采样写入，写可见延迟 `numWDelay=2`；2 个查询口为纯组合比较（无握手、无 valid/ready），输出两组 56 位 `io_violationMmask_*_0..55`。单元测试代驱的上游生产者在写口驱动 `io_wen_0..2`/`io_waddr_0..2`/`io_wdata_0..2`，消费侧（LoadQueueRAW 父块）在查询口驱动 `io_violationMdata_0/1` 与 `io_violationCheckLine_0/1` 并在同一稳定组合相位读取 56 位 mask；本层只观察该 mask，不把父层过滤、最老选择或 paddr 编码当成本层观察。

| 上游事务/行为族 | 本层承接要求 | 出域（谁承接）或未证明 |
|---|---|---|
| 合法写口事务（`io_wen_i=1`，`io_waddr_i∈0..55` 且同拍使能地址互异） | `CAM-WRITE`、`CAM-TIMING`、`CAM-HOLD`、`CAM-REUSE` | 无；未写槽位初值未定义，比较前须合法写入或模型屏蔽 |
| 合法查询事务（`io_violationMdata_p`、`io_violationCheckLine_p` 任意合法值） | `CAM-MATCH`、`CAM-PORTS`、`CAM-SCOPE` | 物理地址 hash 编码 `genPartialPAddr` 由 LoadQueueRAW 承接，本层不证明 |
| allocated/datavalid/robIdx/redirect/willRevoke 过滤与最老选择 | 无（`OBS-PARENT`） | 出域：LoadQueueRAW 父块 |
| LqMaskModule 字节 mask 交集 | 无（`CAM-BYTES`） | 出域：LqMaskModule |
| 源类同步读口 `ren/raddr/rdata` 与 `releaseM*`/`releaseViolationM*` | 无（`OBS-READ`/`OBS-RELEASE`） | 未证明：生成优化删除端口，本实例不可观察，需上层或设计 owner 提供裁剪依据 |
| 复位与无初值槽位 | 无（`OBS-RESET`） | 不适用：无 `reset` 端口；未写槽位初值不可作为规格 |
| 越界写地址 `io_waddr_i∈56..63` 与同拍同地址多写 | `CAM-ILLEGAL`（`open`） | 未证明/displaced：合同待设计 owner 确认，保持 deferred 且不计入 checked/PASS |

当前没有尚未分类的输入字段或历史；新增上游行为族必须重新分类，不能放入“其他”。等价类按行为族、合法历史与响应结果域划分；大空间（24 位键、56 槽位、3 写口组合）不要求全笛卡尔积：24 位逐位翻转正反例 + 全 0/全 1 边界 + 代表性键关系（不命中/单命中/多槽同键/跨 bank 同键）用于区分 24 位相等规则与代表性错误算法（仅判任意命中、按较小位宽比较、差一拍可见、忽略 checkLine 低两位）；56 槽位经 3 写口做全覆盖定向，多口并发取同 bank、跨 bank、bank 边界（7/8、27/28、55）与首尾槽位；历史序列取相邻拍重写、跨 bank 交错覆盖与跨写口覆盖。这些抽样理由替代全笛卡尔枚举，残余风险为未穷举的更高维并发组合仍由随机/后续阶段补强。

## 类别 × 结果域矩阵

结果域只取本合同适用项：写入落槽/不落槽、可见相位（旧值保持/新值生效）、禁用口不变/毒化不污染、命中集合精确/位差、双口独立、行模式位段、重写最终值、非法域。planned 表示计划场景，不代表已观察或 PASS；gap 表示缺独立判据或合同；na/out-of-domain 写依据与承接。

| 行为族 × 结果域 | 预期完成（命中/生效） | 不发生/保持与替代结果 | 未证明/范围外 |
|---|---|---|---|
| 写入 `CAM-WRITE` | planned：S-WRITE-SLOTS、S-WRITE-MULTIPORT（全 56 槽位经 3 写口、同/跨 bank 边界） | planned：未写/未更新槽位保持原值并在全池 mask 中逐位比较 | na：父层 allocated/valid 过滤由 LoadQueueRAW 承接（OBS-PARENT） |
| 可见时序 `CAM-TIMING` | planned：S-TIMING-PHASE（N+1 上升沿后新键参与组合查询） | planned：N 前与 N 后仍为旧键，确认无提前可见；排空后无迟到可见 | na：上层 RAW 选择流水消耗时序由父块验证 |
| 保持/隔离 `CAM-HOLD` | planned：S-HOLD-DISABLED（合法写排空后无额外写入） | planned：禁用口 io_wen=0 时毒化地址/数据不改变任何槽位 | na：无 reset 端口，初值不当规格（OBS-RESET） |
| 地址比较 `CAM-MATCH` | planned：S-MATCH-SET（不命中/单命中/多槽同键/跨 bank 同键） | planned：S-MATCH-BITWALK（24 位逐位翻转正反例、全 0/全 1 边界） | out-of-domain：命中后的过滤与最老选择归 LoadQueueRAW |
| 查询口独立 `CAM-PORTS` | planned：S-PORTS-INDEPENDENT（同拍双口不同键与模式） | planned：同拍一口命中/另一口不命中及反向，互不串扰 | out-of-domain：到 LqMaskModule 的字节 mask 交集由父块组合 |
| 行模式扩展 `CAM-SCOPE` | planned：S-SCOPE-LINE（checkLine=1 仅比较 [23:2]） | planned：checkLine=0 要求 24 位全等；不同 [23:2] 不命中 | out-of-domain：paddr hash 编码 genPartialPAddr 由 LoadQueueRAW 承接 |
| 槽位重写 `CAM-REUSE` | planned：S-REUSE-ORDER（最终键等于最后被接受的写） | planned：旧键被撤销、无提前/迟到生效或旧写覆盖新值 | na：同拍同地址多写属非法域，见 CAM-ILLEGAL |
| 非法输入 `CAM-ILLEGAL` | gap：S-ILLEGAL-OOB（越界 56..63 合同语义未确认） | gap：S-ILLEGAL-MULTIWRITE（同拍同地址多写合同未确认，生成 RTL 未保留断言） | out-of-domain：删除端口 OBS-READ/OBS-RELEASE 需上层承接 |

## 独立 oracle 与区分性

- 所有预期均来自按写接受历史维护的独立 56×24 位存储模型，由模型依 `io_violationMdata_p[23:0]`、`io_violationCheckLine_p` 与每个槽位模型键计算期望 56 位 mask；不读取 DUT 内部 `data_*` 或 DelayN 寄存器作为 oracle，不照抄 RTL 边界表达式。模型来源是候选设计规格与源码语义（`LoadQueueData.scala#L77-L124`/`#L149-L164`），因 derive 模式保持 `inferred`，不是已确认独立 oracle；升级为 `confirmed` 需要设计 owner 提供权威规格与基线（OPEN-SPEC-BASIS/OPEN-BASELINE）。
- 区分性样本：全 0/全 1 与 24 位逐位翻转区分“完整 24 位相等”与“只比较子段/任意命中”；同 line 邻 word 与跨 line 区分 checkLine 两种模式；N/N+1 相位采样区分 `numWDelay=2` 与差一拍模型；同拍双口不同键区分串口复用错误；同槽位连续重写区分旧写覆盖新值的错误。正负对照要求正确规则与代表性错误算法产生不同 mask 观察。
- 禁止副作用：禁用写口不改变存储；合法写不得污染非目标槽位；双查询口互不串扰；查询为组合传播，无握手义务，不得虚构 valid/ready；越界与同拍同地址多写不作为正常预期来源。
- 未写槽位初值未定义：场景在比较全池前用合法写显式初始化或由模型屏蔽未写槽位；禁止把 Verilator 初值当规格。

## 基础事务 API 最小合法事务与独立判据

阶段 9 只实现稳定事务接口与最小验证，不运行尚未实现的全部功能模板。可选参考模型阶段（ut_reference_model=false）关闭不取消独立判据：基础 API 测试使用本节固定答案/性质作为独立 expected，不读取 DUT 内部 data_* 或 DelayN 寄存器，也不从实际输出反推 expected。因 document_mode=derive，以下判据沿用候选行为 inferred 依据，取得权威规格前不升级为 confirmed。

### 合法激励与准入边界

- 写生产者（单元测试代驱 LoadQueueRAW 上游写口，来源 LoadQueueData.scala#L77-L124、设计规格 CAM-WRITE/CAM-HOLD）：io_wen_i=1 时 io_waddr_i 必须在 0..55 且同拍所有使能地址两两不同；io_wen_i=0 的禁用口允许任意 6 位地址与 24 位数据毒化，但不作为合法写。事务构造器/映射入口（transactions.WritePortCommand/WriteBatch/QueryRequest）在准入边界拒绝未知字段、缺失字段、非整数/布尔混用、越界键/地址、同拍重复使能地址；缺字段不补零。越界使能写 56..63 与同拍同地址多写属 CAM-ILLEGAL（open），不作为正常功能激励。
- 查询生产者（LoadQueueRAW.scala#L305-L334）：两查询口分别驱动 24 位 io_violationMdata_p 与 1 位 io_violationCheckLine_p，纯组合、无 valid/ready 握手；两查询口独立。
- 合法前态：本 DUT 无 reset 且未写槽位初值未定义，基础 API 最小验证先对目标槽位执行合法写并等待可见相位，再仅比较该已写槽位（slot_mask），不把 Verilator 初值当规格，也不把端口压力当成上游生产可达。
- 生命周期区分：WriteBatch/QueryRequest 是请求意图（发射）；WriteAcceptance 将请求与上升沿 N 的监视器快照绑定并要求捕获输入等于请求（接受，不等于响应/可见）；QueryResponse 将查询请求与 CombStable 采样的两组 56 位 mask 绑定（响应）；FinishResult 报告排空边沿、未偿还写为 0 且写输入空闲（结束）。接受后新键仅在 N+1 上升沿后对组合查询可见（numWDelay=2）。

### 最小事务与独立判据

| 最小事务 | 激励与合法前态 | 独立 expected（固定答案/性质） | 完成义务 |
|---|---|---|---|
| API-MIN-WRITE | 空闲后经写口 i 在上升沿 N 接受槽位 s∈0..55、旧键 O；等待 N+1 后对同一槽位写新键 K | N 后 N+1 前查询 O 命中槽位 s 且 K 不命中；N+1 后查询 K 命中槽位 s 且 O 不命中；只比较槽位 s 的 mask 位 | 监视器在边沿 N 捕获的写输入等于请求；排空后无未偿还写 |
| API-MIN-QUERY | 稳定组合窗口两查询口给 (mdata, checkLine) | 槽位 s 期望命中位 = stored_key == mdata（checkLine=0）或 (stored_key>>2)==(mdata>>2)（checkLine=1）；两口分别比较 | QueryResponse.request 保留原请求且 mask 快照完整 2×56 位；无握手义务 |
| API-MIN-REWRITE-FINISH | 连续写同一槽位后直接 finish() | 最终键等于最后接受写；FinishResult.complete=true、outstanding_writes=0、idle_inputs_confirmed=true；finish 后查询结果稳定且无额外写入 | 有界排空，不自动补响应、复位或发出未授权写 |

这些最小判据用于阶段 9 的接口最小验证（@pytest.mark.selftest/envcheck，不计入 DUT 功能覆盖）；完整 active 场景（S-WRITE-SLOTS 等）仍由后续基础 API 与场景测试按 scenarios 与 behavior_matrix 执行，当前不声明已执行通过。

## 退出与残余

本阶段只完成场景与矩阵细化，不写实际 pass/fail。后续同轮全量运行须覆盖全部 active 场景（S-WRITE-SLOTS、S-WRITE-MULTIPORT、S-TIMING-PHASE、S-HOLD-DISABLED、S-MATCH-SET、S-MATCH-BITWALK、S-PORTS-INDEPENDENT、S-SCOPE-LINE、S-REUSE-ORDER），逐场景核对独立 expected 与 completion；S-ILLEGAL-OOB/S-ILLEGAL-MULTIWRITE 保持 deferred，关闭条件为设计 owner 确认合法域与冲突语义后补充合法激励、观察与比较规则。硬件验收通过仍受 OPEN-SPEC-BASIS、OPEN-BASELINE、OPEN-COVERAGE-SCOPE、OPEN-EXTERNAL-OBS 阻塞；缺失独立权威规格时不把 inferred 行为写成已确认硬件通过。测试记录位置由后续运行写入 `ut_project/results/`。

```yaml
kind: verification
dut: LqPAddrModule_1
behavior_matrix:
  - scenario: S-WRITE-SLOTS
    outcome: 56 槽位分别经 3 个写口写入后目标槽位逐位命中且全池 mask 精确
    status: planned
  - scenario: S-WRITE-SLOTS
    outcome: 未写或未更新槽位保持原值并在两查询口全池比较
    status: planned
  - scenario: S-WRITE-MULTIPORT
    outcome: 同 bank、跨 bank、bank 边界与首尾槽位多口并发写入分别落到唯一目标槽位
    status: planned
  - scenario: S-TIMING-PHASE
    outcome: 采样边沿 N 前与 N 后组合查询仍反映旧键，无提前可见
    status: planned
  - scenario: S-TIMING-PHASE
    outcome: N+1 上升沿后新键参与组合查询，无迟到可见且无需握手
    status: planned
  - scenario: S-HOLD-DISABLED
    outcome: io_wen_i=0 时毒化的地址/数据不改变任何槽位
    status: planned
  - scenario: S-HOLD-DISABLED
    outcome: 在途写两拍排空后全池稳定且无额外写入
    status: planned
  - scenario: S-MATCH-SET
    outcome: 不命中、单槽命中、多槽同键、跨 bank 同键的完整 56 位集合精确
    status: planned
  - scenario: S-MATCH-BITWALK
    outcome: 24 位逐位翻转正反例与全 0/全 1 边界均逐槽位精确
    status: planned
  - scenario: S-PORTS-INDEPENDENT
    outcome: 同拍双口不同键与 checkLine 模式独立产生各自 mask 且互不串扰
    status: planned
  - scenario: S-SCOPE-LINE
    outcome: checkLine=0 要求 24 位全等且同 line 邻 word 不命中
    status: planned
  - scenario: S-SCOPE-LINE
    outcome: checkLine=1 仅比较 [23:2]，同 line 任意低 2 位命中且跨 line 不命中
    status: planned
  - scenario: S-REUSE-ORDER
    outcome: 相邻拍/跨 bank/跨写口重写后最终键等于最后被接受的写，无提前、迟到或旧写胜出
    status: planned
  - scenario: S-ILLEGAL-OOB
    outcome: 越界写地址 56..63 的合法域与丢弃语义
    status: gap
    reason: 合同语义未确认（CAM-ILLEGAL open，OBS-ILLEGAL）；RTL 丢弃现象不得当规格，关闭需设计 owner 确认后补合法激励、观察与独立比较
  - scenario: S-ILLEGAL-MULTIWRITE
    outcome: 同拍同地址多写的优先级与冲突语义
    status: gap
    reason: 合同语义未确认（CAM-ILLEGAL open）；生成 RTL 未保留源码冲突断言，关闭需设计 owner 确认后补独立判据
scenarios:
  - id: S-WRITE-SLOTS
    requirement: CAM-WRITE
    stimulus: "在 clock 上升沿 N 前，上游写生产者角色在 io_wen_i=1 时驱动 io_waddr_i=a（a 遍历 0..55，每个槽位分别经写口 i=0/1/2 覆盖）与可区分 24 位 io_wdata_i=k，其余使能口驱动合法互异地址或 io_wen=0 的毒化 payload；所有使能地址同拍两两不同，上升沿 N 采样接受。"
    expected: "写可见延迟 numWDelay=2 生效后，在 N+1 上升沿之后的稳定组合窗口，查询侧在 io_violationMdata_p/io_violationCheckLine_p 稳定时从 io_violationMmask_p_0..55 读到完整 56 位：槽位 a 的键等于最后被接受写且其余槽位保持原值，逐位与独立存储模型一致。"
    oracle: "独立 56×24 位存储模型按每个上升沿接受写历史记录每槽位最终键，按查询键与 checkLine 计算期望 mask；来源 LoadQueueData.scala#L77-L124 与设计规格 CAM-WRITE（basis=inferred，待设计 owner 确认）"
    completion: "全部 0..55 槽位×3 写口均在真实端口完成驱动与采样，N+1 后经两个查询口比较完整 56 位 mask 且包含未写槽位；所有写流水已排空，无未偿还写。"
    status: active
  - id: S-WRITE-MULTIPORT
    requirement: CAM-WRITE
    stimulus: "在 clock 上升沿 N 前，写生产者在两个或三个写口同时置 io_wen_i=1，驱动同 bank 内不同地址（bank 内偏移不同）、跨 bank 地址、bank 边界（7/8、27/28、54/55）与首尾槽位（0/55）及连续槽位；所有使能 io_waddr_i 在 0..55 且同拍互异，io_wdata_i 取可区分 24 位键，N 上升沿采样。"
    expected: "各使能写口各自唯一目标槽位在 N+1 后保存其键，其余槽位保持原值；双查询口完整 56 位 mask 与独立模型逐位一致，不出现地址串写或跨 bank 污染。"
    oracle: "独立 56×24 位存储模型同拍应用互异地址写事务并计算全池 mask；来源 LoadQueueData.scala#L77-L124 与设计规格 CAM-WRITE（basis=inferred）"
    completion: "每类多口组合（同 bank、跨 bank、边界 7/8、27/28、55、首尾）均在真实写口采样并在 N+1 后比较两个查询口全池 mask；最后写排空无额外变化。"
    status: active
  - id: S-TIMING-PHASE
    requirement: CAM-TIMING
    stimulus: "在上升沿 N 前驱动一个合法写（io_wen_i=1、io_waddr_i 合法且与旧键可区分的 24 位 io_wdata_i），分别覆盖单口与多口；在查询输入稳定条件下于 N 前、N 后且 N+1 前、以及 N+1 上升沿后的稳定组合窗口用相同或互补 io_violationMdata_p/io_violationCheckLine_p 读取两组 io_violationMmask_p_0..55；查询不施加握手。"
    expected: "N 前与 N 后窗口 mask 仍反映旧键，不含新键；N+1 上升沿后新键参与组合查询，旧键按关系消失；两个查询口同时满足，无提前或迟到可见。"
    oracle: "独立按 numWDelay=2 排队的写历史模型：每个被接受写在其后第二个上升沿之后对组合查询可见；来源 LoadQueueData.scala#L93-L124 与设计规格 CAM-TIMING（basis=inferred）"
    completion: "三个相位均在真实稳定窗口采样并比较完整 56 位 mask（两查询口），单口与多口写均覆盖，确认无提前/迟到可见且写流水排空。"
    status: active
  - id: S-HOLD-DISABLED
    requirement: CAM-HOLD
    stimulus: "在多个上升沿上保持 io_wen_i=0，同时逐拍改变该禁用口的 io_waddr_i/io_wdata_i 到不同 bank、边界与越界值作为毒化（不视为合法写），并在其他使能口穿插合法写；毒化前、期间与最后合法写后至少再运行 2 个上升沿排空写流水，用两查询口查询全池。"
    expected: "禁用写口不改变任何槽位；仅使能且合法的写更新其目标槽位；排空后的全池 56 位 mask 与独立模型一致且无额外槽位变化。"
    oracle: "独立存储模型只应用 io_wen_i=1 且地址合法互异的写，忽略禁用口 payload 并按时序排空；来源 LoadQueueData.scala#L94-L98 与设计规格 CAM-HOLD（basis=inferred）"
    completion: "空闲保持、禁用口毒化期间、合法写排空后三类窗口均经两查询口比较完整 56 位 mask，确认无额外写入且无未偿还写。"
    status: active
  - id: S-MATCH-SET
    requirement: CAM-MATCH
    stimulus: "用合法写初始化全部被查询槽位并构造不命中查询键、单槽命中键、多槽同键、跨 bank 同键；查询侧在 checkLine=0 下驱动 io_violationMdata_p 为任意 24 位键，在输入稳定后的组合窗口读取对应 io_violationMmask_p_0..55。"
    expected: "io_violationMmask_p_0..55 逐槽位等于 24 位键完整相等结果：不命中为全 0，单槽命中仅该位为 1，多槽同键与跨 bank 同键命中其全部对应位；无多余或缺失命中位。"
    oracle: "独立 56×24 位存储模型逐槽位计算 24 位相等并生成完整 56 位 mask，禁止读取 DUT 内部 data_* 寄存器；来源 LoadQueueData.scala#L149-L164 与设计规格 CAM-MATCH（basis=inferred）"
    completion: "不命中、单槽命中、多槽同键、跨 bank 同键四类均在真实输出逐槽位比较全部 56 位；无未比较槽位。"
    status: active
  - id: S-MATCH-BITWALK
    requirement: CAM-MATCH
    stimulus: "以合法写建立包含全 0 键与全 1 键的槽位，并在 checkLine=0 下对 24 位键的每一位 b=0..23 分别翻转查询键该位，构造正例（与存储键相等）与反例（仅该位不同），覆盖最高位 23、最低位 0 与全 0/全 1 边界；同拍读取两个查询口完整 56 位 mask。"
    expected: "每一位翻转反例使对应槽位命中位由 1 变 0 且不影响其他槽位，正例与相等键保持一致；完整 mask 与独立模型逐位一致，证明比较宽度覆盖 [23:0] 全部位。"
    oracle: "独立存储模型逐位比较 24 位键生成完整 mask；来源 LoadQueueData.scala#L149-L164 与设计规格 CAM-MATCH（basis=inferred）"
    completion: "24 个位位置的正反例、最高/最低位与全 0/全 1 边界均在真实查询口逐槽位比较完整 mask，无未对比特。"
    status: active
  - id: S-PORTS-INDEPENDENT
    requirement: CAM-PORTS
    stimulus: "同一稳定组合相位给 io_violationMdata_0/1 与 io_violationCheckLine_0/1 赋予不同查询键与模式：口 0 命中/口 1 不命中、反向正反例、双口命中不同槽位集合、口 0 checkLine=0 与口 1 checkLine=1 交叉；下一拍切换输入后再次采样。"
    expected: "io_violationMmask_0_0..55 仅由口 0 自身键与 checkLine 决定，io_violationMmask_1_0..55 仅由口 1 决定；另一口输入变化不改变本口期望值，逐口完整 56 位与各自独立模型一致。"
    oracle: "独立存储模型分别以 (io_violationMdata_0, io_violationCheckLine_0) 与 (io_violationMdata_1, io_violationCheckLine_1) 计算两组 mask；来源 LoadQueueData.scala#L152-L164 与设计规格 CAM-PORTS（basis=inferred）"
    completion: "同拍双口不同键/模式的全部组合均同时采样两组完整 mask 并逐口比较，确认口间无串扰。"
    status: active
  - id: S-SCOPE-LINE
    requirement: CAM-SCOPE
    stimulus: "以合法写写入包含低 2 位分别 00/01/10/11 的 24 位键；查询侧分别以相同 24 位键、同 [23:2] 不同低 2 位 word、不同 [23:2] 的 cacheline 键，在 io_violationCheckLine_p=0 与 1 两种模式下覆盖两个查询口，稳定组合窗口读取 io_violationMmask_p_0..55。"
    expected: "checkLine=0 仅 24 位全等命中，同 line 邻 word 不命中；checkLine=1 时 [23:2] 相等即命中（忽略低 2 位，同 line 任意 word 命中），[23:2] 不同不命中；两查询口逐槽位完整 mask 与位段规则一致。"
    oracle: "独立位段规则模型：[23:0] 全等或 [23:2] 相等，按 checkLine_p 选择，逐槽位生成 56 位 mask；来源 LoadQueueData.scala#L151-L158 与设计规格 CAM-SCOPE（basis=inferred，paddr hash 由父层承接）"
    completion: "两种模式×三类键关系（同键、同 line 邻 word、跨 line）×两个查询口均完成真实比较，写入键覆盖低 2 位四种边界值。"
    status: active
  - id: S-REUSE-ORDER
    requirement: CAM-REUSE
    stimulus: "对已合法写入的槽位构造历史：相邻上升沿连续重写同一槽位（旧键→新键→旧键）、同拍跨 bank 交错覆盖不同槽位、跨写口在不同拍覆盖同一槽位并区分最后写入者；所有使能 io_waddr_i 在 0..55 且同拍互异，按 numWDelay=2 相位在每次重写后的稳定窗口查询新旧键全池。"
    expected: "每次重写后按可见相位撤销旧键并建立新键；最终槽位键等于最后被接受的写，不出现提前生效、迟到生效或旧写覆盖新值；阶段性与排空后完整 56 位 mask 与模型一致。"
    oracle: "独立存储模型按接受顺序逐拍更新同槽位最终键并在可见相位计算全池 mask；来源 LoadQueueData.scala#L111-L124 与设计规格 CAM-REUSE（basis=inferred）"
    completion: "每种重写历史均在逐拍可见相位与全部写排空后的最终全池比较两组完整 mask，确认最后写入者生效且无残留旧键。"
    status: active
  - id: S-ILLEGAL-OOB
    requirement: CAM-ILLEGAL
    stimulus: "待设计 owner 确认合同；候选激励为 io_wen_i=1 且 io_waddr_i 取 56..63 越界值，当前不作为正常功能场景驱动或作为预期来源。"
    expected: "合同未确认，不定义正确预期；RTL 观察到的越界写被 bank 译码屏蔽不得当作规格。"
    oracle: "无独立依据（pending-owner-confirmation，basis=open）；当前不得算作已检查。"
    completion: "设计 owner 确认越界地址合法域、丢弃/报错语义后，定义合法激励、观察窗口与独立比较规则；确认前保持 deferred 且不计入 checked/PASS。"
    status: deferred
    reason: "设计 owner 未确认越界地址 56..63 的合同语义（CAM-ILLEGAL open，OBS-ILLEGAL）；关闭条件为提供权威规格并补充独立判据。"
  - id: S-ILLEGAL-MULTIWRITE
    requirement: CAM-ILLEGAL
    stimulus: "待设计 owner 确认合同；候选激励为同拍多个使能写口驱动相同 io_waddr_i 地址，当前不作为正常功能场景。"
    expected: "合同未确认，不定义正确预期；生成 RTL 未保留源码冲突断言，不得以任一写口胜出作为规格。"
    oracle: "无独立依据（pending-owner-confirmation，basis=open）；当前不得算作已检查。"
    completion: "设计 owner 确认同拍同地址多写的合法性与优先级/冲突语义后，补充合法激励、观察与独立比较；确认前保持 deferred 且不计入 checked/PASS。"
    status: deferred
    reason: "设计 owner 未确认同拍同地址多写的合同语义（CAM-ILLEGAL open）；关闭条件为提供权威规格与合法域定义后再验证。"
minimal_api_transactions:
  - id: API-MIN-WRITE
    requirement: CAM-WRITE
    stimulus: "合法写口 i 在上升沿 N 写槽位 s∈0..55 旧键 O，等待 N+1 后同槽位写新键 K；仅比较已写槽位 s 的 mask 位，未写槽位初值不作规格"
    expected: "N 后 N+1 前查询 O 命中槽位 s 且 K 不命中；N+1 后查询 K 命中槽位 s 且 O 不命中"
    oracle: "验证规格固定答案/性质与独立位段规则（stored_key==mdata 或 stored_key>>2==mdata>>2），不读 DUT 内部寄存器；basis=inferred"
    completion: "监视器边沿 N 捕获输入等于请求；排空后 outstanding_writes=0"
  - id: API-MIN-QUERY
    requirement: CAM-PORTS
    stimulus: "稳定组合窗口两个查询口分别驱动合法 24 位 mdata 与 1 位 checkLine，覆盖同键、同 line 邻 word 与跨 line 关系"
    expected: "每个查询口槽位 s 命中位仅由该口 mdata 与 checkLine 按全等/[23:2] 位段规则决定，两口互不串扰"
    oracle: "独立位段性质 expected_slot_hit，不读取 DUT 输出生成 expected；basis=inferred"
    completion: "QueryResponse 携带原请求与完整 2×56 位采样 mask；无握手义务"
  - id: API-MIN-REWRITE-FINISH
    requirement: CAM-REUSE
    stimulus: "同一已写槽位经合法写口再次写入新键后直接调用 env.finish() 排空"
    expected: "槽位最终键等于最后接受写，旧键不再命中；finish 报告无未偿还写且输入空闲，之后查询结果稳定"
    oracle: "按接受顺序记录最后写入键的固定性质与 numWDelay=2 可见相位；basis=inferred"
    completion: "FinishResult.complete=true、outstanding_writes=0、idle_inputs_confirmed=true"
```
