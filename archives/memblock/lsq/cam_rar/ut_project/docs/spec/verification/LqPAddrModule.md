
# LqPAddrModule 验证规格

## 范围与依据

本规格承接 `ut_project/docs/spec/design/LqPAddrModule.md` 的 8 条 requirements（CAM-WRITE、CAM-TIMING、CAM-HOLD、CAM-MATCH、CAM-PORTS、CAM-REUSE、CAM-INIT、CAM-DOMAIN）与 13 个 checkpoints，维护场景、独立判据、观察点、完成义务与范围处置。

- 输入来源：`ut_project/results/input_inventory.json` 记录 `document_mode=derive`、`documents` 为空，无设计 owner 批准的独立输入文档；依据为 `LqPAddrModule/design__cam.md`、`LoadQueueRAR.scala`、`LoadQueueData.scala`、`LqPAddrModule.sv` 及 `DelayN*` 叶子等候选来源。
- 依据状态：全部 requirements 保持 `inferred`/`open`，不写 `confirmed`；待确认项 O-1..O-4 见设计规格。以下 expected 与 oracle 仅适用于本规格声明的候选语义与合法输入域，不作为硬件验收通过依据。
- 阶段边界：本阶段只填写计划 `planned`、缺口 `gap`、不适用 `na` 和出域 `out-of-domain`，不填写尚未执行的 `pass`/`fail`；真实结果由后续同轮运行与报告给出。

## 来源到 DUT 的映射

| 上游/行为族 | 本层 LqPAddrModule 承接 | 出域（承接方） | 未证明 |
|---|---|---|---|
| 父块分配逻辑产生槽位与 16 位键（`LoadQueueRAR.genPartialPAddr`、freeList） | 3 个写口 `io_wen_k/io_waddr_k/io_wdata_k` 在 `clock` 上升沿的槽位路由与存储（CAM-WRITE/CAM-HOLD/CAM-REUSE） | 16 位 partial-address/hash 编码正确性、槽位分配合法性由父块 `LoadQueueRAR` 承接；单元测试代驱上游时只承担写口接口的合法刺激角色 | 键编码算法与父块合法性未在本层证明 |
| 父块 `releaseViolationM` 查询（load-to-load violation） | 端口 0/1/2 的 16 位完整相等比较掩码（CAM-MATCH/CAM-PORTS） | `allocated`/`robIdxMask`/`released` 过滤、最老指令选择、`resp.valid` 由父块承接 | 本层只观察逐槽 mask，不证明父块过滤结果 |
| 父块 `releaseM` 查询（维护 released） | 仅 port 2 的 `io_releaseMdata_2` 与 `io_releaseMmask_2_0..95`（CAM-MATCH/CAM-PORTS） | 源 `numCamPort=3` 中 releaseM port 0/1 被父块裁剪（`LoadQueueRAR.scala:249-258`），不导出；由父块/更上层承接 | releaseM port 0/1 行为未在本层验证；若上游改用需重新盘点 |
| 缓存行/字节相交变体查询 | 无（`enableCacheLineCheck=false`、`paddrOffset=0`，无 `violationMmask`/`violationCheckLine` 端口） | `CAM-SCOPE` 属 cam_raw（`LqPAddrModule_1`），`CAM-BYTES` 属 cam_mask（`LqMaskModule`） | 不适用于本 DUT，不计为已验证 |
| 同步读、复位、取消 | 本变体无 `ren/raddr/rdata`、无 `reset` 端口；`data_*` 无初值 | 由 `LoadQueueData` 其他变体或上层复位/控制承接 | CAM-INIT 未初始化语义保持 `open`；不声明复位/同步读已验证 |
| 越界地址与同拍同地址多写 | 不出现在合法刺激中（CAM-DOMAIN 出域） | 合法地址由父块 freeList 保证 0..95；同拍地址互异由父块分配与源断言约束 | 生成 RTL 无断言；越界/冲突结果保持 `out-of-domain`，请用户确认 O-4 |

## 行为等价类与检查点关联

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| S-WRITE-SINGLE | 槽位有前序合法写旧键；任一写口 `wen=1` 写 0/95/bank 边界槽位，其余写口禁用 | 单槽写入按写口（0/1/2）与地址边界合并为同一类；错误路由/越槽可被区分 | 正确：仅目标槽位更新；错误：邻槽被改或目标未写 | 待后续测试实现登记 | planned |
| S-WRITE-PARALLEL | 同拍 2~3 个写口使能，地址合法互异，覆盖同 bank 不同槽位与跨 bank | 并发写组合按同 bank/跨 bank 代表组合拆分；不穷举全部端口×槽位对 | 正确：各端口均生效且互不串槽；错误：串槽/覆盖丢失 | 待后续测试实现登记 | planned |
| S-WRITE-SLOT-SWEEP | 逐槽 0..95 轮换写口写入可区分键 | 96 槽位大空间用定向全槽遍历（每槽一次），确认地址译码/切片完备；不展开 96×2^16 笛卡尔积 | 正确：每槽身份映射正确；错误：漏写/错位/bank 索引错误 | 待后续测试实现登记 | planned |
| S-TIMING-EDGE | 槽位有确定旧键；上升沿 N 前驱动新键写与查询键并保持 | 写入可见相位单独成类；用边沿前/后两个快照对同一刺激比较 | 正确：N 前旧值、N 后新值；错误：提前/迟到/多拍 | 待后续测试实现登记 | planned |
| S-HOLD-IDLE | 槽位确定；多拍 `wen=0` 空拍，查询命中与不命中 | 空闲保持与禁用口毒化拆分（后者有活跃端口/变化 payload） | 正确：存储不变；错误：空闲改写或查询漂移 | 待后续测试实现登记 | planned |
| S-HOLD-DISABLED-POISON | 部分写口禁用且其 `waddr/wdata` 每拍毒性变化，其他合法写口可同时使能 | 禁用口污染独立成类以区分写使能门控错误 | 正确：禁用口无副作用、使能口生效；错误：禁用口写入 | 待后续测试实现登记 | planned |
| S-MATCH-VIOL | 全池写入确定键；`io_releaseViolationMdata_0/1/2` 施加不命中/单命中/多槽同键/逐位差/跨 bank 键 | 3 个 violation 端口共享完整相等语义但端口路径独立；按端口合并、按结果域拆分 | 正确：96 位逐位相等 mask；错误：部分比较、错位、漏命中 | 待后续测试实现登记 | planned |
| S-MATCH-RELEASE | 同上槽位集合，`io_releaseMdata_2` 查询 | releaseM 仅 port 2 导出，独立成类并单列观察端口 | 正确：port 2 96 位掩码；错误：映射到其他端口或遗漏 | 待后续测试实现登记 | planned |
| S-MATCH-KEY-BOUNDARY | 槽位写入 0x0000、0xFFFF、仅 bit15/bit0 差异等边界键 | 16 位键空间按边界值与单比特差定向抽样，区分部分位宽比较错误 | 正确：完整 16 位相等；错误：位宽裁剪/高位忽略 | 待后续测试实现登记 | planned |
| S-PORTS-INDEP | 同拍 4 个导出查询口驱动互异键，各自含命中与不命中 | 4 端口同拍同窗口是串扰检查的最小组合；不要求端口间键笛卡尔积 | 正确：每口只由自身键决定；错误：跨口串用键 | 待后续测试实现登记 | planned |
| S-PORTS-CROPPED | 不导出 releaseM port0/1 与 violationMmask/violationCheckLine | 端口裁剪有 `LoadQueueRAR.scala`/生成端口依据，出域单列 | 不适用：无端口可观察 | 不适用（无观察点） | out-of-domain |
| S-REUSE-SAME-SLOT | 相邻拍同一槽位先写旧键再写新键 | 同槽覆盖与跨 bank 交错覆盖按历史拆分 | 正确：旧键失效新键生效；错误：旧值残留/迟到 | 待后续测试实现登记 | planned |
| S-REUSE-CROSS-BANK | 多拍跨 bank 交错重写并可并发合法多写 | 交错历史覆盖写时序与并发交叉；不展开全序列穷举 | 正确：最终模型一致、无提前迟到；错误：旧写覆盖新值 | 待后续测试实现登记 | planned |
| S-INIT-PREAMBLE | 上电无 reset；先空拍与全池合法建立确定状态 | 仅建立前态与屏蔽未写槽位；未写槽位初值语义保持 open | 正确：已写槽位可比较；错误：依赖仿真器 0 初值 | 待后续测试实现登记 | planned |
| S-DOMAIN-LEGAL-BOUNDS | 合法地址 0..95（含边界 0/95 与 bank 边界）且同拍使能地址互异 | 合法域边界单独承接要求；越界与冲突另作 out-of-domain | 正确：合法边界被接受；错误：边界槽位拒绝/错路由 | 待后续测试实现登记 | planned |
| S-DOMAIN-OUT-OF-RANGE | `waddr` 96..127 的使能写 | 出域，无正向行为定义 | 不适用 | 不纳入正向覆盖 | out-of-domain |
| S-DOMAIN-CONFLICT | 同拍多个使能写口同地址 | 源码断言禁止，生成 RTL 无断言；非法输入 | 不适用 | 不纳入正向覆盖 | out-of-domain |

## 类别 × 结果域矩阵

| 行为族（要求） | 正常完成/匹配 | 不命中/保持 | 多槽/边界/逐位差异 | 相位/污染/覆盖残留 | 未定义/不适用/出域 |
|---|---|---|---|---|---|
| 写入路由（G-WRITE/CAM-WRITE） | planned：S-WRITE-SINGLE、S-WRITE-PARALLEL、S-WRITE-SLOT-SWEEP | planned：S-WRITE-SINGLE（邻槽不动） | planned：bank 边界与全 96 槽遍历 | planned：S-HOLD-DISABLED-POISON（禁用口不污染） | out-of-domain：S-DOMAIN-OUT-OF-RANGE、S-DOMAIN-CONFLICT |
| 写可见时序（G-TIMING/CAM-TIMING） | planned：S-TIMING-EDGE（N 后新值可见） | planned：S-TIMING-EDGE（N 前旧值保持） | na：时序为单拍性质，不展开多槽/键域组合 | gap：注释“2 cycles”与单拍差异待 O-1/O-2 确认（S-TIMING-EDGE 矩阵项） | na：时序行为不定义出域输入；越界/冲突由 G-DOMAIN 承接 |
| 存储保持（G-HOLD/CAM-HOLD） | planned：S-HOLD-IDLE、S-HOLD-DISABLED-POISON | planned：S-HOLD-IDLE（命中/不命中查询不变） | na：保持类不涉及键空间多槽组合 | planned：S-HOLD-DISABLED-POISON（毒化零副作用） | na：越界/冲突由 G-DOMAIN 承接 |
| 匹配查询（G-MATCH/CAM-MATCH） | planned：S-MATCH-VIOL、S-MATCH-RELEASE、S-MATCH-KEY-BOUNDARY | planned：不命中键掩码全 0（已写部分） | planned：多槽同键/跨 bank/逐位差/0x0000/0xFFFF | na：查询为纯组合，不写存储 | na：CAM-SCOPE/CAM-BYTES 属其他变体（S-MATCH-VIOL 矩阵 na 项） |
| 端口独立（G-PORTS/CAM-PORTS） | planned：S-PORTS-INDEP（4 口同拍） | planned：S-PORTS-INDEP（各口不命中） | planned：同拍互异键期望互异 | na：无写入/保持义务 | out-of-domain：S-PORTS-CROPPED |
| 覆盖复用（G-REUSE/CAM-REUSE） | planned：S-REUSE-SAME-SLOT、S-REUSE-CROSS-BANK | planned：覆盖后旧键不命中 | planned：跨 bank 交错与并发写 | planned：无旧值残留/提前或迟到写 | na：复位/初值义务由 G-INIT 承接 |
| 初始化（G-INIT/CAM-INIT） | planned：S-INIT-PREAMBLE（建立确定前态） | na：未写槽位不作不命中断言 | na：未写槽位不参与键域组合 | planned：屏蔽未写槽位后仅比较已写部分 | gap：未写槽位初值查询语义与上电要求（O-1/O-2/O-4） |
| 合法域（G-DOMAIN/CAM-DOMAIN） | planned：S-DOMAIN-LEGAL-BOUNDS | na：域约束不定义不命中结果 | planned：地址边界 0/95 与 bank 边界 | na：无并发时序义务 | out-of-domain：S-DOMAIN-OUT-OF-RANGE、S-DOMAIN-CONFLICT |

## 场景与硬件事务计划

以下均为待执行计划，不是波形观察。单元测试代驱上游时只承担父块 `LoadQueueRAR` 的写口/查询接口角色，不代表父块整机行为，不以测试 API 名代替信号，也不把父块过滤结果当作本层观察。

| 场景 | 生产者与 DUT 端口/信号 | 前态、事务类型与生效条件 | 接收端/观察窗口 | 完成义务（expected 摘要与 oracle） |
|---|---|---|---|---|
| S-WRITE-SINGLE | 测试代驱分配上游；写口 `io_wen_k/io_waddr_k/io_wdata_k`，`clock` | 目标槽有旧键；单个使能写口写 0/95/bank 边界槽；上升沿 N 接受，单周期事件，无握手 | checker 在 N 后经 `io_releaseViolationMmask_*`/`io_releaseMmask_2_*` 组合观察 | 新/旧键 96 位比较：仅目标槽更新、禁用口与邻槽不变 |
| S-WRITE-PARALLEL | 同上；同拍 2~3 个写口 | 同 bank 不同槽与跨 bank 地址互异，合法使能；上升沿 N 同拍接受 | N 后全 96 位 mask 逐位比较 | 各写口均生效、无串槽；独立模型 |
| S-WRITE-SLOT-SWEEP | 同上；写口按 s mod 3 轮换 | 逐槽 s=0..95 各写一次可区分键；N 接受 | 写完后逐键采样 96 位 mask | 96 槽身份映射正确、无漏写/错位；独立模型 |
| S-TIMING-EDGE | 写入 `io_wen_0/waddr_0/wdata_0`；查询 `io_releaseViolationMdata_0` 等 | 旧键 old、新键 new；N 前稳定驱动，N 采样；观察 W-（N 前）与 W+（N 后） | W- mask=更新前模型；W+ mask=更新后模型；下一窗口保持 | 双相位快照逐位比较，确认单拍可见、无提前/迟到 |
| S-HOLD-IDLE | 写口 `io_wen_0..2=0`；查询口遍历命中/不命中 | ≥2 个上升沿空拍；无握手，保持周期 | 每拍后组合 mask | 与模型逐位一致且跨拍不变 |
| S-HOLD-DISABLED-POISON | 禁用写口带变化 `waddr/wdata`；另一合法口可同时使能 | 毒化值每拍变化；使能口地址互异合法；上升沿接受 | 每拍后受影响键与邻槽 mask 快照 | 禁用口零副作用、使能口更新正确、序列后无残留 |
| S-MATCH-VIOL | 查询口 `io_releaseViolationMdata_0/1/2` | 全池确定键（含多槽同键）；纯组合驱动不命中/单命中/多槽/单比特差/跨 bank | 驱动稳定窗采样 `io_releaseViolationMmask_{0,1,2}_0..95` | 三端口各自 96 位完整 16 位相等掩码比较 |
| S-MATCH-RELEASE | 查询口 `io_releaseMdata_2` | 同 S-MATCH-VIOL 槽位前态；纯组合查询 | `io_releaseMmask_2_0..95` 稳定窗采样 | releaseM port 2 全结果域 96 位比较，无端口误映射 |
| S-MATCH-KEY-BOUNDARY | 4 个导出查询口 | 槽位含 0x0000、0xFFFF、仅 bit15/bit0 差键；纯组合稳定驱动 | 4 组 mask 同窗采样 | 仅完整 16 位相等命中，区分位宽裁剪/忽略高位 |
| S-PORTS-INDEP | `io_releaseViolationMdata_0/1/2` 与 `io_releaseMdata_2` 同时驱动 | 4 个互异键使期望掩码互不相同；同一稳定组合窗 | 同窗采样 4 组 mask | 每口仅由自身键决定，无串扰；按口独立模型 |
| S-PORTS-CROPPED | 无（端口未导出） | 仅记录裁剪依据，无激励 | 无观察点 | 不适用；不作为正向比较（out-of-domain） |
| S-REUSE-SAME-SLOT | 同槽相邻拍写口（可不同口） | 拍 N 写 old、拍 N+1 写 new；逐拍上升沿接受 | 覆盖前后 old/new 查询 mask | 旧键失效、新键在 N+1 后生效、无残留/提前 |
| S-REUSE-CROSS-BANK | 跨 bank 交错重写与并发合法多写 | 多拍序列，部分拍 2~3 合法互异写口；逐拍更新前态 | 关键拍与结束后全量 mask | 每拍与模型一致、最终键一致、无提前/迟到/残留 |
| S-INIT-PREAMBLE | 写口与查询口；无 reset 端口 | 先空拍，再全池合法写建立确定前态；仅对已写槽位断言 | 仅比较已写槽位 mask，未写槽位屏蔽 | 已写部分与模型一致；未写位不依赖 0 初值；未写语义留 gap |
| S-DOMAIN-LEGAL-BOUNDS | 写口 `io_wen_k/io_waddr_k/io_wdata_k` | 地址 0/95 与 bank 边界、同拍地址互异；上升沿接受 | 边界写后全量 mask | 合法边界与互异多写均被接受且路由正确 |
| S-DOMAIN-OUT-OF-RANGE | 不安排合法激励；潜在 `io_waddr_k=96..127` | 出域，无正向语义 | 无观察断言 | 不执行正向比较（out-of-domain） |
| S-DOMAIN-CONFLICT | 不安排合法激励；潜在同拍同地址多写 | 非法输入（源断言禁止、生成 RTL 无断言） | 无观察断言 | 不执行正向比较（out-of-domain） |

## 大空间与定向/抽样策略

- 96 槽位 × 3 写口：采用全槽遍历（S-WRITE-SLOT-SWEEP 每槽一次、写口按 s mod 3 轮换）加边界槽（0、95、11/12、23/24 等 bank 边界）定向覆盖；不要求 96 槽 × 3 写口 × 2^16 键的全笛卡尔积。
- 16 位键空间：完整相等比较只用边界键（0x0000、0xFFFF）、单比特差（bit0/bit15）、多槽同键、不命中、跨 bank 与可区分键定向抽样，足以区分部分比较/位宽裁剪/错位等代表性错误算法；不做 2^16 穷举。
- 同拍多写：覆盖同 bank 不同槽位与跨 bank 的 2~3 写口代表组合（含 3 口满配），不穷举全部端口×槽位组合；相邻拍覆盖与跨 bank 交错由 S-REUSE-* 承接。
- 查询端口：4 个导出查询口同拍驱动互异键检查独立性，并分别覆盖各结果域；不构造端口间键笛卡尔积。
- 后续可在不改变上述判据的前提下增加约束随机补大空间；随机只补组合，不替代定向边界与同轮比较。

## 独立 oracle 与预期来源

| oracle 项 | 来源与依据 | 适用范围 | 不适用/不证明 |
|---|---|---|---|
| 96 槽位写历史模型 | 合法写刺激历史 + CAM-WRITE/CAM-REUSE（inferred） | 上升沿 N 采样 `io_wen_k/io_waddr_k/io_wdata_k` 的合法更新 | 不读取 DUT `data_*` 作为 expected；不证明父块槽位分配与 hash 编码 |
| 16 位完整相等掩码 | CAM-MATCH（inferred；design__cam.md、LoadQueueData.scala:152-180） | 4 个导出查询口的逐槽位比较 | 不含 allocated/released/robIdx 过滤，不含 cacheline/字节相交 |
| 相位快照 pre/post-edge | CAM-TIMING（inferred；numWDelay=1、DelayN* 直通、生成 RTL 单拍） | W- 用旧模型、W+ 用新模型；下一窗保持 | 注释“2 cycles”未确认，保留 gap；不声明独立规格确认 |
| 前态未写标志 | CAM-INIT（open） | 以 None 表示未写槽位，比较屏蔽未写位 | 未写槽位初值语义未证明 |
| 端口映射 | CAM-PORTS（inferred；导出端口清单） | releaseViolationM 0/1/2 与 releaseM 2 | 不虚构裁剪端口；端口集合待独立确认 |

身份与粒度映射：槽位身份 = `io_waddr_k` 的 0..95 物理槽索引（不是父块 freeList 身份），比较按槽号逐位；键身份/粒度 = 16 位原始比较键（`io_wdata_k` 与查询口 `*data*`），不是父块架构地址或字节粒度；端口身份 = 物理查询端口（releaseViolationM 0/1/2、releaseM 2），expected 按端口独立生成。

| 代表性错误算法 | 区分性样本 | 错误与正确观察差异 |
|---|---|---|
| 仅比较低 8 位/忽略高位 | 仅 bit15 差异键、0xFFFF/0x00FF | 错误算法误报命中；正确仅完整 16 位相等命中 |
| 掩码索引偏移 1 或 bank 切片错位 | S-WRITE-SLOT-SWEEP、槽 11/12、95 | 错槽命中；正确位 s 精确置位 |
| 把“2 cycles”当两拍流水 | S-TIMING-EDGE 的 W+ 首拍 | 错误预期 W+ 仍旧值；正确单拍后新值可见 |
| 忽略 io_wen 门控把禁用口写入 | S-HOLD-DISABLED-POISON | 错误算法更新毒化槽位；正确不变 |
| 所有查询口共用 port0 键 | S-PORTS-INDEP 四口互异键 | 错误输出与按口模型期望不同 |
| 覆盖后保留旧键或迟到写入 | S-REUSE-SAME-SLOT/S-REUSE-CROSS-BANK 邻拍快照 | 旧键误命中或新值提前；正确按拍更新 |
| 以仿真器 0 初值作为未写槽位答案 | S-INIT-PREAMBLE 未写槽位 | 模型屏蔽未写位，错误基线会产生偶然一致/假比较 |

成对控制：后续模型/自检阶段（尚未实现）将用上述错误算法与固定成对样例验证检查器能拒绝差异；本阶段只登记判据与样本，不执行测试，不声称模型已通过。

## 禁止副作用与完成义务

- 写入只改变被使能且合法寻址的目标槽位；禁用写口、未寻址槽位不得变化（S-HOLD-IDLE、S-HOLD-DISABLED-POISON、S-WRITE-*）。
- 查询为纯组合传播，不得改变存储或与其他查询口互相串扰（S-MATCH-*、S-PORTS-INDEP）。
- 每个 active 场景的 completion：真实激励必须在声明的上升沿/稳定窗口被接受，同轮取得完整 96 位（或明确屏蔽未写位）观测，与独立模型逐位比较并结清无未偿还副作用；不得以 bin 命中、退出码或场景标签替代。

## 实现与检查（后续阶段）

- 环境、事务、模型、检查器、覆盖与测试将在后续阶段落到 `ut_project/env/`、`ut_project/tests/` 与覆盖定义；`@pytest.mark.scenario("<ID>")` 只作关联声明，真实比较与完成性由环境和用例执行（当前尚未实现、未运行）。
- 可执行一致性自检（后续实现）：检查 8 条 requirements 各有至少一个 active 场景与矩阵项、场景/矩阵状态取值合法且非 planned 项含 reason、场景 ID 唯一、无未分类“其他”兜底、覆盖 collection 与场景映射一致。自检只证明账目一致，不证明 oracle 或硬件正确性。
- 本阶段未运行任何仿真，不提供 pass/fail 结论。

## 基础事务 API 与最小合法事务（阶段 9）

环境事务 API 将硬件交互拆为四个可分别观察/拒绝的阶段，测试只调用 `LqPAddrEnv` 的公开方法，不直接驱动物理引脚，也不在 `Execution` 内额外 Step：

| 阶段 | 环境入口 | 行为与边界 |
|---|---|---|
| 请求发射 | `drive_query_keys(keys)`、`stage_write(cycle)` | 仅把合法事务放到输入引脚；不推进时钟、不声称 DUT 已接受、不产生响应比较 |
| 实际接受 | `accept_write()` | 仅在 `clock` 上升沿捕获实际写输入（write monitor 采样），校验采样到的周期与发射周期一致，随后才更新独立模型与 `accepted_writes` |
| 响应 | `sample(check=True)`、`set_query_keys(keys)` | 仅在 `CombStable` 触发后读取不可变输出快照；`set_query_keys` 是发射加响应检查，`sample` 只取响应 |
| 结束 | `finish()` | 只核对未接受请求与未结清响应义务（`ProtocolError`）；不补发响应、不复位、不注入新流量；`quiesce_write()` 用于显式撤销未接受请求 |

准入位置在事务构造器（`transactions.py`）与环境接口边界：合法地址 0..95、同拍被使能写口地址互异、恰好 3 个写口、16 位写数据与查询键、查询口集合为导出 4 口；对缺失字段、未知字段、非整数（含 bool 强转）明确报错，不忽略、不补零；`waddr>=96`、同拍同地址多写、越界键均拒绝进入驱动路径。这些是准入负对照，不当作正常功能反例，也不构成 DUT 对出域输入的拒绝要求。

后续阶段 12 基础 API 功能测试的最小合法事务与独立判据（本阶段只确定并自检接口，不提前声称场景通过）：

- 生产者与来源版本：父块 `LoadQueueRAR` 的 freeList 保证槽位 0..95 与同拍使能地址互异，`genPartialPAddr` 产生 16 位键；本层单元测试只代驱写口/查询口接口角色，不证明父块整机行为。输入版本以 `ut_project/results/input_inventory.json` 记录的 6 份 RTL/Scala SHA-256 为准（`document_mode=derive`，依据仍为 inferred/open）。
- 最小合法事务：全新无复位 DUT 上先发射查询键 `viol0=0x1357, viol1=0x2468, viol2=0x0000, release2=0x1357`；由写口 0 对槽位 0 写入 16 位键 `0x1357`（其余写口禁用且地址/数据保持合法域），在 `clock` 上升沿接受；随后请求一次组合响应并 `finish()`。
- 独立 expected（固定答案与模型双重来源，不读取 DUT 内部 `data_*` 或 actual）：接受前已写槽位为空（`written_mask=0`，未写位屏蔽）；接受后 `written_mask={0}`，`viol0` 与 `release2` 的已写位掩码仅在槽位 0 为 1，`viol1`、`viol2` 的已写位为 0；任何未写槽位结果不作正向断言（CAM-INIT open）。该固定答案由 CAM-WRITE/CAM-MATCH 候选语义独立给出，也可由独立 96 槽位软件模型复核。
- 正负对照节点：接口层自检为 `tests/test_api_selftest.py`（`selftest/envcheck`，不计 DUT 功能覆盖），核对阶段分离、缺失/未知字段与越域拒绝、未接受请求被 `finish` 识别；真实 DUT 基础 API 场景在后续阶段以 `@pytest.mark.api` 关联 S-WRITE-SINGLE / S-MATCH-* 并保留实际运行 nodeid。所有本层结果仅覆盖接口角色与导出端口，不等同父块或硬件验收通过。

## 退出与残余

- 未确认项：O-1（独立规格/版本）、O-2（文档基线与锁定 RTL 对应）、O-3（验收预期）、O-4（无 reset、waddr>=96、同拍同地址多写、裁剪端口处置），均保持 `inferred`/`open`。
- gap：未写槽位初值查询语义（S-INIT-PREAMBLE）、LoadQueueRAR.scala:123-124 “2 cycles” 相位解释（S-TIMING-EDGE）；关闭条件分别为设计 owner 确认与成对快照复核。
- out-of-domain：S-PORTS-CROPPED、S-DOMAIN-OUT-OF-RANGE、S-DOMAIN-CONFLICT；na：cacheline/字节相交比较属其他变体。
- 结论范围：本规格仅为计划与处置；即使后续 active 场景全部运行，结论仅覆盖声明的合法域与导出端口，不等同于整个 DUT 或父块硬件验收通过。

```yaml
kind: verification
dut: LqPAddrModule
behavior_matrix:
- scenario: S-WRITE-SINGLE
  outcome: 单槽写入仅目标槽位新键命中且邻槽保持
  status: planned
- scenario: S-WRITE-SINGLE
  outcome: 槽位 0/11/12/23/24/.../95 与 bank 边界路由正确
  status: planned
- scenario: S-WRITE-PARALLEL
  outcome: 同拍 2~3 写口同 bank 与跨 bank 并写均生效且无串槽
  status: planned
- scenario: S-WRITE-SLOT-SWEEP
  outcome: 96 槽位逐槽可寻址、写口轮换路由与键身份映射正确
  status: planned
- scenario: S-TIMING-EDGE
  outcome: 上升沿 N 前旧值、N 后新值且单拍可见
  status: planned
- scenario: S-TIMING-EDGE
  outcome: LoadQueueRAR.scala:123-124 “PAddr write needs 2 cycles” 注释的相位解释
  status: gap
  reason: 该注释与 numWDelay=1、生成 RTL 单沿可见存在表述差异；无设计 owner 确认（O-1/O-2），保留两侧证据；当前单沿 expected 仅为 inferred，需确认后再定 expected
- scenario: S-HOLD-IDLE
  outcome: 多拍空拍全部槽位键与查询结果保持不变
  status: planned
- scenario: S-HOLD-DISABLED-POISON
  outcome: 禁用写口毒化地址/数据不产生任何槽位写入
  status: planned
- scenario: S-HOLD-DISABLED-POISON
  outcome: 毒化拍中使能的合法写口仍正确更新且无交叉污染
  status: planned
- scenario: S-MATCH-VIOL
  outcome: releaseViolationM 三端口不命中/单命中/多槽同键/逐位差/跨 bank 全 96 位比较
  status: planned
- scenario: S-MATCH-VIOL
  outcome: cacheline/字节相交比较语义（CAM-SCOPE/CAM-BYTES）
  status: na
  reason: 本 DUT 仅做完整 16 位相等（enableCacheLineCheck=false、paddrOffset=0，无 violationCheckLine/字节 mask 端口）；CAM-SCOPE 属 cam_raw、CAM-BYTES
    属 cam_mask 变体，不适用于本 DUT
- scenario: S-MATCH-RELEASE
  outcome: releaseM port 2 不命中/单命中/多槽同键/逐位差/跨 bank 全 96 位比较
  status: planned
- scenario: S-MATCH-KEY-BOUNDARY
  outcome: 0x0000/0xFFFF/单比特差边界键完整 16 位比较
  status: planned
- scenario: S-PORTS-INDEP
  outcome: 4 个导出查询口同拍互异键输出独立无串扰
  status: planned
- scenario: S-PORTS-CROPPED
  outcome: 未导出的 releaseM port0/1 与 violationMmask/violationCheckLine
  status: out-of-domain
  reason: 生成端口不存在（OP-RELEASE-PORT/OP-VIOLATIONM 裁剪），无观察点，不作为正向覆盖；需 O-1/O-4 确认
- scenario: S-REUSE-SAME-SLOT
  outcome: 相邻拍同槽覆盖后旧键失效、新键生效且无残留
  status: planned
- scenario: S-REUSE-CROSS-BANK
  outcome: 跨 bank 交错与并发写序列逐拍模型一致且无提前/迟到
  status: planned
- scenario: S-INIT-PREAMBLE
  outcome: 无复位上电以空拍与全池合法写建立确定前态、屏蔽未写槽位
  status: planned
- scenario: S-INIT-PREAMBLE
  outcome: 未写入槽位初值查询语义与上电要求
  status: gap
  reason: 无 reset 且 data_* 无初值（LoadQueueData.scala:71），CAM-INIT 为 open（O-1/O-2/O-4）；无独立规格定义未写槽位查询结果，关闭需设计 owner 确认
- scenario: S-DOMAIN-LEGAL-BOUNDS
  outcome: 合法地址 0..95 边界与同拍互异多写被正确接受
  status: planned
- scenario: S-DOMAIN-OUT-OF-RANGE
  outcome: waddr 96..127 越界使能写
  status: out-of-domain
  reason: 超出合法域 0..95，生成 RTL 仅切片 95:0 且无正向语义保证；父块 freeList 保证合法索引，待 O-4 确认
- scenario: S-DOMAIN-CONFLICT
  outcome: 同拍同地址多写
  status: out-of-domain
  reason: 源码 LoadQueueData.scala:127-132 断言禁止的非法输入，生成 RTL 无断言/无优先级规格；父块分配互异槽位，待 O-4 确认
scenarios:
- id: S-WRITE-SINGLE
  requirement: CAM-WRITE
  stimulus: 前态：目标槽位已有前序合法写入的确定旧键。上游分配逻辑在本层只以写口接口角色由单元测试代驱：在 clock 上升沿 N 采样前，令单个写口 io_wen_k=1（k∈{0,1,2}）、io_waddr_k=s（s 取 0、95、bank
    边界 11/12、23/24 等）、io_wdata_k=新 16 位键（与旧键及邻槽键逐位可区分），其余写口 io_wen_j=0 且地址/数据保持在合法域 0..95。写入为单周期事件，无 ready/valid 握手，在上升沿 N
    被接受并生效。
  expected: 上升沿 N 后，以新键和旧键分别在各查询口进行组合查询时，96 位逐槽位 mask 仅在目标槽位 s 处因新键更新：新键仅 s 位为 1，旧键在 s 位为 0 且其他原匹配槽位不变；所有未寻址槽位保持独立模型值，无禁用口副作用。
  oracle: 独立 96 槽位软件模型（每槽为 16 位键+已写标志，按采样上升沿的合法写历史更新，不读取 DUT 内部 data_*）；比较语义来自设计规格 CAM-WRITE/CAM-MATCH（inferred，derive 模式无独立确认文档）；expected
    = 对每槽 written && (slot_key == query_key)。
  completion: 在上升沿 N 后完成一次新键与旧键的 96 位掩码比较，确认仅目标槽位更新、邻槽与禁用口无变化；有限观察窗口内无额外响应或副作用。
  status: active
- id: S-WRITE-PARALLEL
  requirement: CAM-WRITE
  stimulus: 前态：相关槽位已建立确定值。同一 clock 上升沿 N 前同时令 2~3 个写口使能（io_wen_{0,1,2} 中 2 或 3 个为 1），各自 io_waddr_k 互异且位于 0..95，覆盖同 bank 不同槽位（如
    0 与 11、12 与 23）和跨 bank 槽位（如 0、48、95），各自 io_wdata_k 写入可区分键；空闲写口若存在则 io_wen=0。无握手，三路写为同拍单周期事件并在上升沿 N 接受。
  expected: 上升沿 N 后，每个被写槽位均能以其对应新键命中且仅在对应槽位位为 1；所有被写槽位之间无串槽、无互相覆盖；未写槽位与禁用口无变化；三路写口均生效。
  oracle: 同 S-WRITE-SINGLE 的独立 96 槽位模型，逐端口依次应用合法互异地址写入；16 位相等查询语义与 CAM-WRITE（inferred）。
  completion: 上升沿 N 后对全部被写键与邻槽旧键完成 96 位掩码比较，核对每个端口均生效且无串槽/禁用口污染。
  status: active
- id: S-WRITE-SLOT-SWEEP
  requirement: CAM-WRITE
  stimulus: 前态：上电后先按 S-INIT-PREAMBLE 空拍，无 reset 可用。由单元测试代驱 upstream 写口角色，按槽位 s=0..95 逐一在 clock 上升沿写入唯一可区分 16 位键，写口按 s mod
    3 轮换（io_wen_k=1,k=s mod 3, io_waddr_k=s, io_wdata_k=key_s），其余写口 io_wen=0；每槽一次定向写入，不在 96×2^16 键空间做笛卡尔穷举。每次为单周期事件。
  expected: 全部 96 槽写完后，以各 key_s 查询时 mask 仅在位 s 为 1 且无其他位命中；每个槽位身份（槽号 s）与键映射正确，无漏写、错位、bank 切片错位或写口路由遗漏。
  oracle: 独立 96 槽位模型按槽号记录 key_s 与实际写入历史，按 CAM-WRITE/CAM-MATCH（inferred）给出每键 96 位掩码；不取 DUT data_*。
  completion: 逐槽完成写入并在结束后对全部 96 个键做 96 位掩码比较（可分批观察），确认 96 个槽位均被寻址且比较身份无混淆。
  status: active
- id: S-TIMING-EDGE
  requirement: CAM-TIMING
  stimulus: 前态：槽位 s 已由合法写建立确定旧键 old；查询键 q_old=old（命中 s）与 q_new=new（不命中）。在上升沿 N 前稳定驱动写口 io_wen_0=1、io_waddr_0=s、io_wdata_0=new，其余写口禁用，查询口保持
    q_old 与 q_new。采样窗 W- 取上升沿 N 前驱动稳定后的组合 mask（不跨越 N）；在 N 接受写入后，采样窗 W+ 取组合传播稳定后的 mask。写入为单周期事件，无握手。
  expected: 窗 W- 的 mask 与更新前独立模型一致（s 位对 q_old 为 1、对 q_new 为 0，无提前生效）；窗 W+ 的 mask 与更新后模型一致（s 位对 q_new 为 1、对 q_old 为 0，无迟到或多出一拍）；其他槽位保持一致。
  oracle: 独立模型保留上升沿前后两个相位状态（pre/post-edge），CAM-TIMING 可见性按 numWDelay=1/生成 RTL 单拍与 design__cam.md 记录为 inferred；LoadQueueRAR.scala:123-124
    'PAddr write needs 2 cycles' 注释差异保留为 open gap，不用于改变 expected。
  completion: 同一刺激下同时取得 W- 与 W+ 快照并分别与对应相位模型逐位比较，确认边沿前旧值、边沿后新值且下一观察窗保持新值（无额外拍）。
  status: active
- id: S-HOLD-IDLE
  requirement: CAM-HOLD
  stimulus: 前态：目标槽位已合法写入确定键。在连续 ≥2 个 clock 上升沿令 io_wen_0..2=0（全部禁用），各写口 io_waddr/io_wdata 保持合法域 0..95 内任意稳定或变化值；查询口每拍遍历命中键与不命中键。无握手，每拍为空闲保持周期。
  expected: 每个空闲周期上升沿后，各查询口 96 位 mask 与独立模型完全一致且跨周期不变；无任何槽位被改写或查询结果漂移。
  oracle: 独立 96 槽位模型在 wen=0 拍不更新，按 CAM-HOLD（inferred）比较。
  completion: 至少 2 个空闲拍全部查询 mask 与模型逐位一致，并确认无未偿还副作用。
  status: active
- id: S-HOLD-DISABLED-POISON
  requirement: CAM-HOLD
  stimulus: 前态：全池或代表槽位已合法写入确定键。每拍对禁用写口（io_wen_k=0）驱动变化的毒性 io_waddr_k（合法 0..95）与 io_wdata_k（非当前槽内容键），同时在部分拍使能另一合法写口 io_wen_j=1
    写互异槽位的新键；所有写入单周期在上升沿接受，无握手。
  expected: 禁用写口上的地址/数据变化不改变任何槽位（对应键查询 mask 与模型一致）；同时使能的合法写口按模型更新其目标槽位；无交叉污染或误写。
  oracle: 独立模型仅对 wen_k=1 且合法互异的写口应用更新，禁用口忽略；按 CAM-HOLD/CAM-WRITE（inferred）比较。
  completion: 毒化期间每拍对受影响键查询完整 96 位 mask 并与模型比较，确认禁用口零副作用且使能口更新正确，序列结束后再查询一次确认无残留。
  status: active
- id: S-MATCH-VIOL
  requirement: CAM-MATCH
  stimulus: 前态：96 槽由合法写建立互异与同键混合的确定键（含多槽同键与跨 bank 槽位）。查询为纯组合输入输出，无握手：稳定驱动 io_releaseViolationMdata_0、io_releaseViolationMdata_1、io_releaseViolationMdata_2
    三个端口，逐组施加不命中键、单命中键、多槽同键、仅单比特差异键与跨 bank 键，驱动稳定后采样对应 mask。
  expected: 对每个端口 p∈{0,1,2}，io_releaseViolationMmask_p_0..95 的每一位等于该槽已写且槽键 == io_releaseViolationMdata_p 的完整 16 位比较结果；无部分位宽比较、无错位或遗漏。
  oracle: 独立 96 槽位完整 16 位相等模型（不读 DUT 内部），按 CAM-MATCH（inferred）逐端口计算 96 位期望掩码。
  completion: 三个 releaseViolationM 端口均完成不命中/单命中/多槽同键/逐位差/跨 bank 的 96 位快照比较，并确认各端口观察结果与模型一致。
  status: active
- id: S-MATCH-RELEASE
  requirement: CAM-MATCH
  stimulus: 同 S-MATCH-VIOL 的槽位前态；查询口为 releaseM 唯一导出端口 io_releaseMdata_2，纯组合驱动不命中、单命中、多槽同键、逐位差与跨 bank 键；在驱动稳定窗口采样 io_releaseMmask_2_0..95。
  expected: io_releaseMmask_2_0..95 逐位等于完整 16 位相等结果，且与独立模型按 releaseM 端口预期一致；不得使用或映射其他端口键。
  oracle: 独立 96 槽位相等模型 + CAM-MATCH/CAM-PORTS（inferred），仅对 releaseM port 2 计算期望。
  completion: releaseM port 2 完成全部结果域的 96 位快照比较，确认无遗漏槽位与端口误映射。
  status: active
- id: S-MATCH-KEY-BOUNDARY
  requirement: CAM-MATCH
  stimulus: 前态：选定槽位写入 0x0000、0xFFFF、仅 bit15 差、仅 bit0 差及可区分键；稳定驱动 4 个导出查询口（io_releaseViolationMdata_0/1/2 与 io_releaseMdata_2），键取自上述边界集合，纯组合采样各
    mask。
  expected: 仅完整 16 位相等才置 1；任何单比特差异（含最高位 bit15 与最低位 bit0）均不命中；0x0000/0xFFFF 边界键正确命中已写对应槽位，不误命中其他槽位。
  oracle: 独立 96 槽位相等模型（inferred）与固定边界键答案集合；以部分位宽/忽略高位等错误算法作对照确认可区分。
  completion: 4 查询口对全部边界键的 96 位掩码比较完成，确认完整 16 位比较且无位宽裁剪。
  status: active
- id: S-PORTS-INDEP
  requirement: CAM-PORTS
  stimulus: 前态：96 槽键集合使不同查询键具有不同命中集合。在同一稳定组合窗口内，同时驱动 io_releaseViolationMdata_0=a、io_releaseViolationMdata_1=b、io_releaseViolationMdata_2=c、io_releaseMdata_2=d（a/b/c/d
    互异且各自含命中与不命中差异），并采样同拍 4 组输出 mask；无握手、无时钟接受约束。
  expected: 每组 io_releaseViolationMmask_{p}_* 仅由该端口查询键与槽位内容决定，io_releaseMmask_2_* 仅由 d 决定；四组输出互相独立无串扰；代表性样本中各端口期望掩码互不相同，若错误串用其他端口键会得到不同观察。
  oracle: 独立模型按端口分别以各自查询键计算 4 组 96 位掩码；按 CAM-PORTS（inferred）比较，不读取 DUT 内部路径。
  completion: 同拍取得 4 组完整 mask 并分别与模型比较，确认每口独立且无串扰；用互异键区分错误串用算法。
  status: active
- id: S-PORTS-CROPPED
  requirement: CAM-PORTS
  stimulus: 不驱动不存在的端口；本变体仅导出 io_releaseMdata_2/io_releaseMmask_2_*，不导出 releaseM port 0/1 与 violationMmask/violationCheckLine（LoadQueueRAR.scala:249-258、OP-RELEASE-PORT/OP-VIOLATIONM）。
  expected: 不适用；无端口可驱动与观察，不作为正向功能比较。
  oracle: 设计规格 OP-RELEASE-PORT/OP-VIOLATIONM 与生成端口清单（实际端口裁剪依据）；独立规格确认缺失（O-1/O-4）。
  completion: 本阶段不安排激励；在接口复核中记录裁剪依据，若上游使用其他端口需重新盘点并重新分类。
  status: out-of-domain
  reason: 生成端口不存在 releaseM port0/1 与 violationMmask/violationCheckLine（enableCacheLineCheck=false、paddrOffset=0，父块只消费 releaseM
    port2）；无合法驱动/观察点，不是已通过或遗漏，承接方为父块/其他变体；待确认 O-1/O-4 后再决定是否扩展。
- id: S-REUSE-SAME-SLOT
  requirement: CAM-REUSE
  stimulus: 前态：槽位 s 写旧键 old。相邻两个上升沿 N 与 N+1：N 前 io_wen_0=1、io_waddr_0=s、io_wdata_0=old；N+1 前 io_wen_0=1、io_waddr_0=s、io_wdata_0=new（或换另一端口）；其余写口禁用。N+1
    后查询 old 与 new。单周期事件逐拍接受，无握手。
  expected: N 后 s 位对 old 命中、对 new 不命中；N+1 后 s 位对 new 命中、对 old 不命中，旧键彻底失效，无旧写残留或新值提前在 N 生效。
  oracle: 独立模型按上升沿顺序覆盖槽位值，按 CAM-REUSE/CAM-TIMING（inferred）比较每个快照。
  completion: 覆盖前后分别取得 old/new 的 96 位 mask 并与相位模型比较，确认相邻拍覆盖语义和无残留。
  status: active
- id: S-REUSE-CROSS-BANK
  requirement: CAM-REUSE
  stimulus: 前态：多槽位确定值。多拍序列中跨 bank 交错重写不同槽位（如 bank0 槽0、bank3 槽48、bank7 槽95），部分拍并发 2~3 个合法互异写口，部分拍同槽相邻拍覆盖；每拍在前一拍上升沿后更新。无握手，各拍单周期接受。
  expected: 每拍上升沿后所有查询 mask 与独立模型对应拍状态一致；最终槽位键与模型一致，无旧值残留、无提前/迟到写、未写槽位保持。
  oracle: 独立 96 槽位模型按拍应用合法写历史（按槽号身份更新），按 CAM-REUSE/CAM-TIMING（inferred）给出每拍期望。
  completion: 对整个交错序列逐拍或关键拍取得 mask 并与模型比较，序列结束后全量查询确认最终键与无受影响槽位保持。
  status: active
- id: S-INIT-PREAMBLE
  requirement: CAM-INIT
  stimulus: 仿真开始后（无 reset 端口可用）先执行若干 io_wen=0 空拍，再按 S-WRITE-SLOT-SWEEP 或覆盖全部参与比较的槽位做合法写建立确定前态；仅对已合法写入槽位发起期望查询；未写槽位不作为正向预期依据。无握手，写入为单周期上升沿接受。
  expected: 在只比较已写槽位并屏蔽未写槽位的条件下，所有查询 96 位 mask 的已写部分与独立模型一致；未写槽位的查询结果未定义，不要求特定值，也不以仿真器初始化为 0 作为预期。
  oracle: 独立模型以 None/未写标志表示未写槽位（CAM-INIT open）；比较屏蔽未写位；禁止从 DUT 读初值建基线。
  completion: 空拍后检查不发生依赖初值的断言；完成前态建立后仅对已写槽位完成比较并记录屏蔽范围，未写槽位保持 gap 待语义确认。
  status: active
- id: S-DOMAIN-LEGAL-BOUNDS
  requirement: CAM-DOMAIN
  stimulus: 前态：相关槽位有确定旧键或未写。由上游合法分配角色代驱，在 clock 上升沿前施加合法边界与互异地址：io_waddr_k ∈ {0,95,11,12,23,24,...}，同拍使能写口地址互异（含 3 写口同拍），io_wen_k
    合法，io_wdata_k 为可区分键；无握手，单周期事件在上升沿接受。
  expected: 所有合法使能写在对应槽位正确生效，边界地址 0 与 95 及 bank 边界路由正确；无因边界地址被拒或错位导致的不一致；禁用口无副作用。
  oracle: 独立模型按合法写规则更新（CAM-WRITE/CAM-DOMAIN inferred）；合法地址域 0..95 与互异地址来自父块分配约束与 design__cam.md。
  completion: 在合法边界地址组合写入后，对全部被写键和邻槽键做 96 位 mask 比较，完成合法域接受性检查并确认无出域输入混入。
  status: active
- id: S-DOMAIN-OUT-OF-RANGE
  requirement: CAM-DOMAIN
  stimulus: 未安排合法正向刺激：潜在输入为 io_wen_k=1 且 io_waddr_k ∈ 96..127。仅规格/代码审查记录其出域，不作为合法激励或正向覆盖。
  expected: 不定义正向功能结果；生成 RTL 不匹配任何槽位，但无独立保证，不作 PASS 依据。
  oracle: 合法域来自父块 freeList 分配与 design__cam.md（inferred）；O-4 待确认。
  completion: 不执行正向比较；若后续需要覆盖，须先由设计 owner 确认越界语义（O-4）并新增独立判据。
  status: out-of-domain
  reason: 7 位 waddr 的 96..127 超出合法域 0..95；父块 freeList 保证合法索引，生成 RTL 仅切片 95:0 参与写入且无正向语义保证；待用户/设计 owner 确认 O-4，不把越界探针当正常功能反例。
- id: S-DOMAIN-CONFLICT
  requirement: CAM-DOMAIN
  stimulus: 未安排合法正向刺激：潜在输入为同拍 ≥2 个使能写口 io_waddr_k 相同。仅记录为非法输入，不作为随机或定向合法激励。
  expected: 不定义正向行为；源码 LoadQueueData.scala:127-132 断言禁止同拍同地址多写，生成 RTL 无断言保留，结果不属功能保证。
  oracle: 源合法域约束（inferred）与 O-4 待确认。
  completion: 不执行正向比较；若需验证须先确认 O-4 并拥有独立优先级判据。
  status: out-of-domain
  reason: 同拍同地址多写是源码断言禁止的非法输入（LoadQueueData.scala:127-132），父块分配互异槽位；生成 RTL 不保留断言且无独立优先级规格，不作为合法激励或正向覆盖。
```
