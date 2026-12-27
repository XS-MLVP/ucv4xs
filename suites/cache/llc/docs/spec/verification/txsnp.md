

## 2026-12-27 新基线接入

本次绑定 `public-9b0eeb0a5 / DefaultConfig`，顶层为 `TXSNP`。已核对完整叶级 RTL，仅第一行生成工具版本注释不同。构建选项除并发数与超时外一致。复用范围限于此叶模块，父级行为需另行确认。

原任务 `task-000004` 在 `public-292ba8ef6` 完成，原始行覆盖率 3/5（60%），全选 30 PASS。保留 **INCOMPLETE** 和全部开放义务。详见[来源清单](../../../manifest/txsnp.json)。下文的版本、运行及验收描述均按原任务日期理解，未将旧结果计作新基线实测。

# TXSNP 验证规格

本规格适用于 `dut:llc/txsnp` 在 `public-292ba8ef6 / DefaultConfig` 的叶模块单元验证。[设计主规格](../design/txsnp.md) 记录六个行为族、16 项需求及 16 个检查点。输入盘点 (归档路径：`../../../results/input_inventory.json`) 为 `derive`，独立文档清单为空。需求依据沿用 10 项 `inferred`、6 项 `open`、0 项 `confirmed`。以下场景和矩阵均为计划。

## 事务 API 与最小固定判据

事务实现提供全字段、无默认补零的 `TXSNPRequest` 和 `TXSNPOutput`。直接构造时检查每字段必须为 Python 整数且在 RTL 端口无符号位宽内；`from_mapping` 对缺失键和未知键给出明确错误。通过 `TXSNPRequest.port_probe(...)` 构造的 `TXSNPPortProbe` 明确标记为叶端结构表征，不能称作 LLC 生产发布或 CHI 合法 snoop。

稳定调用顺序是 `env.submit(request, expected)`、`env.sample()`、读取该快照的 `env.leaf_permitted`、`env.compare()` 和 `env.finish(expected_count)`。提交只表示写入一组完整端口向量；组合采样返回同一相位的完整输入/输出快照；叶级许可只表示该快照中任务 valid/ready 与 snoop valid/ready 同时为真；`compare` 经现有 Scoreboard 比较完整输入回读和十个输出；`finish` 对账每个已提交向量均有采样和比较。这里没有父级接受、跨拍事务完成或响应义务。每次 submit 前先完成类型、字段、位宽和覆盖检查，拒绝发生在写 DUT 引脚之前。原 `probe(request, expected)` 仅保留为同一 submit/sample/compare 路径的兼容便捷调用。

后续 API 用例的最小结构探针固定为 `task_valid=1, set_index=3, bank=2, tag=1, target_mask=1, txn_id=0x135, fwd_nid=0x2a6, fwd_txn_id=0xc59, chi_opcode=0x12, ret_to_src=0, do_not_go_to_sd=1, snoop_ready=0`。独立冻结 expected 为 `task_ready=0, snoop_valid=1, txn_id=0x135, fwd_nid=0x2a6, fwd_txn_id=0xc59, opcode=0x12, address=0x40070, do_not_go_to_sd=1, ret_to_src=0, target_mask=1`。判据由端口向量回读、ready/valid 的叶级布尔性质、低五位投影和手算 `(tag << 18) | (set_index << 5) | (bank << 3)` 地址组成。它只支持与已读 RTL 连接相符的结构比较，不证明该 opcode 和字段组合是生产合法 snoop。

启动后补充材料及其指纹、CHI/XSCache 提交标识和当前可核对边界见[设计规格的来源补充](../design/txsnp.md#启动后补充材料及适用范围)。IHI 0050E.b A.4 表 A-10 原文和 XSCache 固定源码未在输入中，故普通/转发 snoop 的 opcode、字段有效矩阵、生产者地址与接线、消费者读取仍为 OPEN。当前没有足以把某个事务标为生产合法的版本化许可矩阵；收到原文后再增加独立的生产样本入口和 API 场景。

## 驱动者、消费条件与组合采样

测试代驱 LLC 任务生产者，负责 `io_task_valid` 及全部十个 `io_task_bits_*` 输入。测试代驱 snoop 消费者，负责 `io_snp_ready`。上游角色观察 `io_task_ready`，下游角色观察 `io_snp_valid`、`io_snp_bits_*` 和 `io_snpMask_0`。正常消费的候选握点是同一快照内 `io_snp_valid && io_snp_ready` 为 1，同时对账 `io_task_valid && io_task_ready`。两边均为 1 时标记一次**许可快照**，其余快照仍采集并检查组合输出。实际父级接受相位、下游字段何时生效与掩码何时参与路由，分别由待确认的父级和消费者规则定义。

本叶无时钟、复位或存储。每个探查相位先设置全部 12 个输入并保持稳定，完成真实封装的组合求值后，在任何下次写入之前一次采齐 12 个输入与 10 个输出。测试中连续的相位只表示向量先后关系。阻塞序列要求测试源在指定相位内主动保持有效、负载和选择位，父级跨沿保持、接受计数、复位和撤销留给集成观察。端口探查采用位宽内二态值，涵盖 invalid 和阻塞时组合可读的输出。任意可驱动值及其组合的生产可达性由 TXSNP-LEGAL-DOMAIN 承接。

## 比较来源与有限完成义务

- **驱动及采样对账。** 在写 DUT 前独立构造并冻结每场景的向量序号、完整 12 输入、当前及转发身份和指定观察次数。以该记录核对真实引脚回读、快照身份、顺序及次数，预定 N 个探查相位须有 N 份一一对应的完整快照与检查记录。每相位在一次计划的写入、求值、采样及比较内完成。缺样、重样、错序、陈旧身份、宽度不符或跳过比较均有明确失败位置，场景结束须无漏记义务。该独立记录给出提交与真实采样的证据等级。
- **结构表征。** 比较的连接、位段和门控候选来源是 本次 RTL L27–36 (归档路径：`../../../../inputs/rtl/TXSNP.sv#L27`)。比较值用冻结向量及预先选定的结构对照建立，采样输出保留原始位宽作为 actual。后续同一路径应能区分正常样本与对照中的单字段误值、旧向量、缺样或重复采样。适用范围是叶级连通性和当前结构表征，硬件语义正确性及独立 oracle 信用仍待独立规则与真实消费观察。
- **后续取证。** 在登记的 `tests/` 中绑定 active 场景 ID，环境负责真实驱动与稳定快照，checker 保存计划序号、字段、位宽、依据、expected、actual、比较及完成记录。覆盖定义将同一相位的实际采样与适用比较关联。实际运行节点、采样与覆盖命中、仿真判定在后续授权阶段提供。

## 定向向量与关键交叉

| 行为族 | 向量选择与区分点 |
|---|---|
| G-TXSNP-HANDOFF | 顺序一以 `(io_snp_ready, io_task_valid)` 为坐标取 00、01、10、11。每格用两组身份和掩码可区分的负载，共八个快照。01 和 10 能区分 ready/valid 对调或串门控，00 和 11 对照两个共同极性。顺序二固定任务 A，依次取 01、01、11，前两次保持 A 的全部输入，第三次只放开 ready。随后送不同身份 B 并保持 11，再撤回有效进入 10，共五个快照。前两相位无许可快照，第三和第四分别记录 A、B 各一次，末相位无许可快照。推进至 B 的依据是测试脚本计划的相位顺序。 |
| G-TXSNP-IDENTITY | 使用互异基准 `txnID=0x135`、`fwdNID=0x2a6`、`fwdTxnID=0xc59`。每次固定另外两字段和其余输入，目标字段取基准、0、逐位单热和全 1。两个 12 位场景各 15 个快照，11 位场景 14 个快照。每相位比较三个身份全宽并保持各自角色。逐位变化检查丢位或错位，上下界检查截断，三个非对称基准区分误接、混用、旧身份和两类 txnID 互换。主要取 11 的许可快照，invalid、阻塞背景由握手顺序的不同负载探查。 |
| G-TXSNP-OPCODE | 低位场景固定高位为 00，取 `0x00`、低五位逐位单热、`0x15` 和 `0x1f`，共八个快照。高位场景分别使用 `0x15→0x35` 和 `0x15→0x55`，各两份快照，每对其余输入完全相同。所有 opcode 变动均从 7 位实际输入确认。低位应在结构表征中可区分，高位的独立翻转应保持 5 位输出相同。配对可区分低位损失、高位串入和不变输出；高位对照与端口极值的 CHI 合法性仍待确认。 |
| G-TXSNP-ADDRESS | 取三分量全零作基准，分别将 tag 的 27 位、set 的 13 位、bank 的 2 位逐一置为单热，其余分量为零。包括 tag 位 0/26、set 位 0/12、bank 位 0/1。再分别将一项打满及三项同时打满，最后加入 `(0x0123456, 0x1555, 2)`、`(0x0400001, 0x0801, 1)` 两个非对称组合，共 49 个快照。逐个单热能定位段间偏移和边界丢位，非对称组合可区分段互换和字段间串扰。比较全 45 位，分别核对 `[44:18]`、`[17:5]`、`[4:3]` 和 `[2:0]=0`。低位零仅描述端口编码；原地址单位、位宽和对齐要求由独立规则确定。 |
| G-TXSNP-ATTRIBUTES | `(io_task_bits_doNotGoToSD, io_task_bits_retToSrc)` 取 00、01、10、11，交叉四种握手背景和 `chiOpcode=0x01/0x12`，共 32 个快照。固定其余输入并比较两个控制输出，单热对照区分交换与共驱，握手和 opcode 背景用于识别条件遮蔽。控制对及 opcode 均为结构探查编码。 |
| G-TXSNP-TARGET | `io_task_bits_snpVec_0` 取 0 和 1，交叉四种握手背景，共八个快照。配对保持负载及控制位，观察 `io_snpMask_0` 的两种值，区分常量、取反与握手门控。零掩码的消费意义和目标送达由父级路由和 CHI 消费者承接。 |

小域全取四种握手组合、四种控制组合和两种选择位。宽字段采用单字段逐位变化、端点和非对称组合，定向交叉集中在容易出现意外门控、字段混用或取位偏移的位置。当前计划采用有限的确定性向量。多字段联合编码、生产者状态与消费者结果的其余组合尚无可分类依据，由 LEGAL-DOMAIN、CONSUME 和各精度及路由缺口承接。取得约束后，真实协议边界优先定向检查，大空间才按版本化合法约束抽样并记录种子和未采样范围。

## 需求、检查点与场景双向对账

下表每项需求对应一个原检查点。机器区每条场景引用单一原需求，场景在矩阵中各有一个结果域处置。共享向量可以服务多个检查点，每项比较各自留记录。

| 行为族 | 需求及依据 | 检查点 | 场景与处置 |
|---|---|---|---|
| G-TXSNP-HANDOFF | TXSNP-READY / inferred | C-TXSNP-READY | S-TXSNP-READY-QUADRANTS、S-TXSNP-STALL-RELEASE · active / planned |
| G-TXSNP-HANDOFF | TXSNP-VALID / inferred | C-TXSNP-VALID | S-TXSNP-VALID-QUADRANTS · active / planned |
| G-TXSNP-IDENTITY | TXSNP-TXNID / inferred | C-TXSNP-TXNID | S-TXSNP-TXNID · active / planned |
| G-TXSNP-IDENTITY | TXSNP-FWDNID / inferred | C-TXSNP-FWDNID | S-TXSNP-FWDNID · active / planned |
| G-TXSNP-IDENTITY | TXSNP-FWDTXNID / inferred | C-TXSNP-FWDTXNID | S-TXSNP-FWDTXNID · active / planned |
| G-TXSNP-OPCODE | TXSNP-OPCODE / inferred | C-TXSNP-OPCODE | S-TXSNP-OPCODE-LOW、S-TXSNP-OPCODE-HIGH5、S-TXSNP-OPCODE-HIGH6 · active / planned |
| G-TXSNP-ADDRESS | TXSNP-ADDR / inferred | C-TXSNP-ADDR | S-TXSNP-ADDR · active / planned |
| G-TXSNP-ATTRIBUTES | TXSNP-DONOTGOTOSD / inferred | C-TXSNP-DONOTGOTOSD | S-TXSNP-DONOTGOTOSD · active / planned |
| G-TXSNP-ATTRIBUTES | TXSNP-RETTOSRC / inferred | C-TXSNP-RETTOSRC | S-TXSNP-RETTOSRC · active / planned |
| G-TXSNP-TARGET | TXSNP-MASK / inferred | C-TXSNP-MASK | S-TXSNP-MASK · active / planned |
| G-TXSNP-HANDOFF | TXSNP-LEGAL-DOMAIN / open | C-TXSNP-LEGAL-DOMAIN | S-TXSNP-LEGAL-DOMAIN · deferred / gap |
| G-TXSNP-HANDOFF | TXSNP-ACCEPT-HOLD / open | C-TXSNP-ACCEPT-HOLD | S-TXSNP-ACCEPT-HOLD · deferred / gap |
| G-TXSNP-ATTRIBUTES | TXSNP-CONSUME / open | C-TXSNP-CONSUME | S-TXSNP-CONSUME · deferred / gap |
| G-TXSNP-OPCODE | TXSNP-OPCODE-PRECISION / open | C-TXSNP-OPCODE-PRECISION | S-TXSNP-OPCODE-PRECISION · deferred / gap |
| G-TXSNP-ADDRESS | TXSNP-ADDR-PRECISION / open | C-TXSNP-ADDR-PRECISION | S-TXSNP-ADDR-PRECISION · deferred / gap |
| G-TXSNP-TARGET | TXSNP-ROUTE-OBSERVATION / open | C-TXSNP-ROUTE-OBSERVATION | S-TXSNP-ROUTE-OBSERVATION · deferred / gap |

LEGAL-DOMAIN 横跨全部六族。CONSUME 同时约束身份、opcode、地址、属性和掩码。叶端字段的结构检查按各原检查点归属，集成语义在对应缺口内追踪。当前设计描述的所有 22 个端口及全部十个组合赋值均有场景关联。

## 行为族与适用结果域

| 行为族 | 稳定组合观察 | 需要独立规则或集成观察的结果域 |
|---|---|---|
| G-TXSNP-HANDOFF | planned，四态有效和许可、连续阻塞后放行及下一身份的采样 | gap，发布准入、真实接受与跨沿保持、撤销及复位 |
| G-TXSNP-IDENTITY | planned，三种身份分别全宽传播 | gap，真实身份消费与生产许可，承接于 CONSUME、LEGAL-DOMAIN |
| G-TXSNP-OPCODE | planned，低五位传播及两种独立高位不变对照 | gap，合法解码、高位语义与字段消费，承接于 OPCODE-PRECISION、LEGAL-DOMAIN、CONSUME |
| G-TXSNP-ADDRESS | planned，三段分别传播及低位填充 | gap，真实重构、单位和对齐，承接于 ADDR-PRECISION |
| G-TXSNP-ATTRIBUTES | planned，两个控制位的独立传播 | gap，按 opcode 读取或允许忽略，承接于 CONSUME、LEGAL-DOMAIN |
| G-TXSNP-TARGET | planned，一路掩码的两极性传播 | gap，零掩码语义、实际目标送达、完整 flit 和终态，承接于 ROUTE-OBSERVATION |

叶模块没有独立错误响应、重放、时钟或复位端口。本层矩阵的可执行结果域限组合观测及采样对账。适用的协议响应、取消、复位及完成义务保留在集成场景中。当前未分类项是同基线真实父实例 writer/reader 上的任务类型、字段有效变体和合法组合，以及路由拓扑里的实际结果变体。对应负责人提供材料后，将其作为只读输入登记并重启，补齐来源映射、独立判据和受影响的观察与用例。

原生覆盖按 覆盖政策 (归档路径：`../../../../COVERAGE-POLICY.json`) 执行，line 99%、branch 99%、toggle 90%。功能覆盖采用 Toffee 默认目标，每个正权重 cover group、point 和 cross 为 100%。后续将所定义的场景、实际运行节点、适用比较、覆盖及缺口逐项对账。计划阶段没有仿真节点、比较结果或覆盖命中，硬件验收仍需合法输入、独立语义判据、完成义务和同轮证据。

```yaml
kind: verification
dut: txsnp
behavior_matrix:
  - scenario: S-TXSNP-READY-QUADRANTS
    outcome: "四种组合的反向许可投影"
    status: planned
  - scenario: S-TXSNP-VALID-QUADRANTS
    outcome: "四种组合的有效投影与双方许可合取"
    status: planned
  - scenario: S-TXSNP-STALL-RELEASE
    outcome: "阻塞后许可的组合顺序与采样身份对账"
    status: planned
  - scenario: S-TXSNP-TXNID
    outcome: "当前身份全宽投影"
    status: planned
  - scenario: S-TXSNP-FWDNID
    outcome: "转发节点全宽投影"
    status: planned
  - scenario: S-TXSNP-FWDTXNID
    outcome: "转发事务全宽投影"
    status: planned
  - scenario: S-TXSNP-OPCODE-LOW
    outcome: "低五位传播"
    status: planned
  - scenario: S-TXSNP-OPCODE-HIGH5
    outcome: "仅输入位 5 翻转时输出不变"
    status: planned
  - scenario: S-TXSNP-OPCODE-HIGH6
    outcome: "仅输入位 6 翻转时输出不变"
    status: planned
  - scenario: S-TXSNP-ADDR
    outcome: "地址分量定位及低三位填零"
    status: planned
  - scenario: S-TXSNP-DONOTGOTOSD
    outcome: "第一控制位的独立组合传播"
    status: planned
  - scenario: S-TXSNP-RETTOSRC
    outcome: "第二控制位的独立组合传播"
    status: planned
  - scenario: S-TXSNP-MASK
    outcome: "一路掩码在不同握点的传播"
    status: planned
  - scenario: S-TXSNP-LEGAL-DOMAIN
    outcome: "生产任务的准入与合法联合编码"
    status: gap
    reason: "LLC 生产者及协议负责人需提供版本化 writer 接线、任务类型和发布许可矩阵。叶端仅能确认位宽内的可表示性。以同基线真实发布及许可检查关闭。"
  - scenario: S-TXSNP-ACCEPT-HOLD
    outcome: "父级阻塞保持、接受及撤销终态"
    status: gap
    reason: "父级和生产者负责人需提供当前接线、时钟相位、保持、复位撤销和完成条款。叶端只提供许可快照，以跨沿集成记录及逐身份对账关闭。"
  - scenario: S-TXSNP-CONSUME
    outcome: "真实消费者读取或允许忽略"
    status: gap
    reason: "snoop 消费者负责人需提供版本化字段有效矩阵、reader 路径和采样条款。叶值可读与实际消费之间的缺口以真实读取事件关闭。"
  - scenario: S-TXSNP-OPCODE-PRECISION
    outcome: "合法编码解码的充分性或高位歧义"
    status: gap
    reason: "协议及接口负责人需提供 CHI 版本编码表、writer 高位限制及 reader 解码路径。以生产者约束或独立解码结果证明充分性，或在明确缺位后补观察与复验。"
  - scenario: S-TXSNP-ADDR-PRECISION
    outcome: "原始地址与消费者重构的单位和精度"
    status: gap
    reason: "地址生成和消费负责人需提供本基线分解参数、写读路径和地址单位。以独立原地址及真实重构记录关闭。"
  - scenario: S-TXSNP-ROUTE-OBSERVATION
    outcome: "实际目标送达、无额外交付及响应终态"
    status: gap
    reason: "父级路由和 CHI 消费者需提供拓扑、掩码定义、完整 flit 生产消费接线和完成合同。以实际目标及终态证据关闭。"
scenarios:
  - id: S-TXSNP-READY-QUADRANTS
    requirement: TXSNP-READY
    stimulus: "下游角色驱动 io_snp_ready，上游角色独立驱动 io_task_valid，每格用两份不同负载，在稳定组合求值后由上游观察 io_task_ready 并采齐两侧握手。"
    expected: "io_task_ready 逐值对应提交的 io_snp_ready，valid 与负载独立改变时许可投影保持。"
    oracle: "驱动前冻结的独立向量只用于提交身份与真实采样对账。连通性依据 inputs/rtl/TXSNP.sv L27，证据等级为结构表征，独立硬件语义判据待补。"
    completion: "八个实际完整快照分别执行 ready 全值比较，核对无漏样和重样。"
    status: active
  - id: S-TXSNP-VALID-QUADRANTS
    requirement: TXSNP-VALID
    stimulus: "上游角色发布或撤回 io_task_valid，下游角色独立设 io_snp_ready。每格两份负载，稳定组合求值后由下游观察 io_snp_valid 并采齐两侧握手。"
    expected: "io_snp_valid 逐值对应提交的 io_task_valid。两侧实际 valid 与 ready 合取均只在计划的 11 快照为真。"
    oracle: "驱动前冻结的独立向量只用于提交身份与真实采样对账。连通性依据 inputs/rtl/TXSNP.sv L27–28，证据等级为结构表征，独立硬件语义判据待补。"
    completion: "八个完整快照逐次执行 valid 比较和两侧合取对账，其中两个许可快照分别绑定各自向量序号。"
    status: active
  - id: S-TXSNP-STALL-RELEASE
    requirement: TXSNP-READY
    stimulus: "有效任务 A 的全部负载与 snpVec_0 由上游角色保持，下游角色连续两次置 io_snp_ready 为 0，然后只翻转为 1。下一相位上游换成身份可区分的 B 并保持有效，最后撤回有效，下游许可维持为 1。每相位完成组合求值并观察双方握点及完整负载。"
    expected: "五相位许可标志为 0、0、1、1、0，许可快照的身份依冻结驱动顺序为 A、B。阻塞与首个许可快照观察到 A 的同组身份及负载，随后观察到 B。"
    oracle: "驱动前冻结的独立向量只用于提交身份与真实采样对账。连通性依据 inputs/rtl/TXSNP.sv L27–36，证据等级为结构表征，独立硬件语义判据待补。"
    completion: "核对五个实际快照的顺序、完整输入及握点，每序号一次比较，许可快照恰为两份且无错配、重复或漏样。父级接受及保持终态由 ACCEPT-HOLD 承接。"
    status: active
  - id: S-TXSNP-TXNID
    requirement: TXSNP-TXNID
    stimulus: "上游角色在 task valid 为 1、下游 ready 为 1 的端口背景下，独立变化 io_task_bits_txnID 的 12 位边界和单热编码，固定两转发身份。稳定组合求值后下游观察 io_snp_bits_txnID 与两转发输出。"
    expected: "当前身份输出全宽对应冻结记录中的 txnID，两个转发输出仍对应各自基准。"
    oracle: "驱动前冻结的独立向量只用于提交身份与真实采样对账。连通性依据 inputs/rtl/TXSNP.sv L29–31，证据等级为结构表征，独立硬件语义判据待补。"
    completion: "15 次真实快照各完成当前身份全宽比较与两项正交对照。"
    status: active
  - id: S-TXSNP-FWDNID
    requirement: TXSNP-FWDNID
    stimulus: "上游角色在 11 背景下独立变化 io_task_bits_fwdNID 的 11 位边界和单热编码，固定两事务身份。稳定组合求值后下游观察 io_snp_bits_fwdNID 和两事务身份输出。"
    expected: "节点输出全宽对应冻结的节点编码，两事务身份保持各自基准。字段何时有意义由 CONSUME 承接。"
    oracle: "驱动前冻结的独立向量只用于提交身份与真实采样对账。连通性依据 inputs/rtl/TXSNP.sv L29–31，证据等级为结构表征，独立硬件语义判据待补。"
    completion: "14 次真实快照各完成节点全宽比较与两项正交对照。"
    status: active
  - id: S-TXSNP-FWDTXNID
    requirement: TXSNP-FWDTXNID
    stimulus: "上游角色在 11 背景下独立变化 io_task_bits_fwdTxnID 的 12 位边界和单热编码，固定当前事务和转发节点。稳定组合求值后下游观察 io_snp_bits_fwdTxnID 与其余身份输出。"
    expected: "转发事务输出全宽对应冻结记录中的 fwdTxnID，当前事务和节点仍对应各自基准。"
    oracle: "驱动前冻结的独立向量只用于提交身份与真实采样对账。连通性依据 inputs/rtl/TXSNP.sv L29–31，证据等级为结构表征，独立硬件语义判据待补。"
    completion: "15 次真实快照各完成转发事务全宽比较与两项正交对照。"
    status: active
  - id: S-TXSNP-OPCODE-LOW
    requirement: TXSNP-OPCODE
    stimulus: "上游角色在 11 背景下驱动 io_task_bits_chiOpcode 的八种低位探查值，固定高两位和其余输入。稳定组合求值后下游观察 io_snp_bits_opcode。"
    expected: "输出 5 位逐样对应预定低位编码，低五位的单热变化各自可见。"
    oracle: "驱动前冻结的独立向量只用于提交身份与真实采样对账。连通性依据 inputs/rtl/TXSNP.sv L32，证据等级为结构表征，独立硬件语义判据待补。"
    completion: "八个实际快照均读取输入全 7 位及输出全 5 位并完成比较。"
    status: active
  - id: S-TXSNP-OPCODE-HIGH5
    requirement: TXSNP-OPCODE
    stimulus: "上游角色在 11 背景下依次驱动 io_task_bits_chiOpcode 为 0x15 和 0x35，其余输入固定。稳定组合求值后下游观察 io_snp_bits_opcode。"
    expected: "实际输入只改变位 5，两次输出均为基准低位编码 0x15。"
    oracle: "驱动前冻结的独立向量只用于提交身份与真实采样对账。连通性依据 inputs/rtl/TXSNP.sv L32，证据等级为结构表征，独立硬件语义判据待补。"
    completion: "两个实际快照分别比较全宽输入和输出，并完成这对仅位 5 改变的关系检查。"
    status: active
  - id: S-TXSNP-OPCODE-HIGH6
    requirement: TXSNP-OPCODE
    stimulus: "上游角色在 11 背景下依次驱动 io_task_bits_chiOpcode 为 0x15 和 0x55，其余输入固定。稳定组合求值后下游观察 io_snp_bits_opcode。"
    expected: "实际输入只改变位 6，两次输出均为基准低位编码 0x15。"
    oracle: "驱动前冻结的独立向量只用于提交身份与真实采样对账。连通性依据 inputs/rtl/TXSNP.sv L32，证据等级为结构表征，独立硬件语义判据待补。"
    completion: "两个实际快照分别比较全宽输入和输出，并完成这对仅位 6 改变的关系检查。"
    status: active
  - id: S-TXSNP-ADDR
    requirement: TXSNP-ADDR
    stimulus: "上游角色在 11 背景下驱动 io_task_bits_tag、io_task_bits_set、io_task_bits_bank 的全零、逐位单热、满幅和非对称组合。稳定组合求值后下游读取 io_snp_bits_addr 全 45 位。"
    expected: "全宽编码满足设计规格记录的 tag、set、bank 位段对应关系，各段独立边界可定位，输出低三位始终为零。"
    oracle: "驱动前冻结的独立向量只用于提交身份与真实采样对账。连通性依据 inputs/rtl/TXSNP.sv L33，证据等级为结构表征，独立硬件语义判据待补。"
    completion: "49 个实际快照分别检查完整编码、三段与低位填充。记录错段及全宽差值。"
    status: active
  - id: S-TXSNP-DONOTGOTOSD
    requirement: TXSNP-DONOTGOTOSD
    stimulus: "上游角色独立设置 io_task_bits_doNotGoToSD 和 io_task_bits_retToSrc，在四种握点及两个 opcode 背景下探查四种控制组合。稳定组合求值后下游读取 io_snp_bits_doNotGoToSD，并旁观另一控制位。"
    expected: "目标输出对应冻结的 doNotGoToSD 值，另一控制位与握点或 opcode 的变化无候选门控效应。"
    oracle: "驱动前冻结的独立向量只用于提交身份与真实采样对账。连通性依据 inputs/rtl/TXSNP.sv L34–35，证据等级为结构表征，独立硬件语义判据待补。"
    completion: "32 个实际快照各完成目标位比较，并用同相位另一位值区分互换或共驱。"
    status: active
  - id: S-TXSNP-RETTOSRC
    requirement: TXSNP-RETTOSRC
    stimulus: "上游角色独立设置 io_task_bits_retToSrc 和 io_task_bits_doNotGoToSD，在四种握点及两个 opcode 背景下探查四种控制组合。稳定组合求值后下游读取 io_snp_bits_retToSrc，并旁观另一控制位。"
    expected: "目标输出对应冻结的 retToSrc 值，另一控制位与握点或 opcode 的变化无候选门控效应。"
    oracle: "驱动前冻结的独立向量只用于提交身份与真实采样对账。连通性依据 inputs/rtl/TXSNP.sv L34–35，证据等级为结构表征，独立硬件语义判据待补。"
    completion: "32 个实际快照各完成目标位比较，并用同相位另一位值区分互换或共驱。"
    status: active
  - id: S-TXSNP-MASK
    requirement: TXSNP-MASK
    stimulus: "上游角色在各握手背景把 io_task_bits_snpVec_0 分别置 0 和 1，保持其余负载与控制位固定。稳定组合求值后下游角色观察 io_snpMask_0。"
    expected: "带不同握点的输出掩码对应冻结的一位输入。两极性可区分常量、取反或握点门控。"
    oracle: "驱动前冻结的独立向量只用于提交身份与真实采样对账。连通性依据 inputs/rtl/TXSNP.sv L36，证据等级为结构表征，独立硬件语义判据待补。"
    completion: "八个实际快照各执行一次掩码比较，零值也有独立记录。真实路由及响应另由 ROUTE-OBSERVATION 承接。"
    status: active
  - id: S-TXSNP-LEGAL-DOMAIN
    requirement: TXSNP-LEGAL-DOMAIN
    stimulus: "取得当前基线 writer 和许可条款后，由真实 LLC 任务生产者从已知前态发布允许的边界任务，记录 io_task_valid 及全部编码。按许可条款另选拒绝或禁止发布对照。"
    expected: "待独立许可矩阵规定各类可发布前态、允许编码与拒绝条件。"
    oracle: "待取得启动输入中缺失的本基线独立规则以及实际 writer/reader 或集成观察。"
    completion: "真实发布记录及拒绝对照与许可矩阵逐项吻合。按条款给出观察窗口，记录未分类编码及历史的处置。"
    status: deferred
    reason: "LLC 生产者及协议负责人需提供版本化 writer 接线、任务类型和发布许可矩阵。叶端仅能确认位宽内的可表示性。以同基线真实发布及许可检查关闭。"
  - id: S-TXSNP-ACCEPT-HOLD
    requirement: TXSNP-ACCEPT-HOLD
    stimulus: "在真实父级观察有有效 A 时连续阻塞、恢复许可及后续 B。按确认条款另构造允许的撤销或复位历史，并观察父级事件、叶端负载与掩码。"
    expected: "待确认接受沿、保持义务起止、允许撤销条件和规定终态。"
    oracle: "待取得启动输入中缺失的本基线独立规则以及实际 writer/reader 或集成观察。"
    completion: "按合同的有限窗口逐身份清点真实接受、保留或取消终态，检查持续保持以及禁止的提前、重复接受与额外副作用。"
    status: deferred
    reason: "父级和生产者负责人需提供当前接线、时钟相位、保持、复位撤销和完成条款。叶端只提供许可快照，以跨沿集成记录及逐身份对账关闭。"
  - id: S-TXSNP-CONSUME
    requirement: TXSNP-CONSUME
    stimulus: "按各适用 opcode 的字段有效矩阵构造真实发布，选字段需要读取、允许忽略及适用的禁止作用成对对照，观察真实 reader。"
    expected: "待有效矩阵规定各身份、opcode、地址、控制和掩码的实际读值及允许忽略条件。"
    oracle: "待取得启动输入中缺失的本基线独立规则以及实际 writer/reader 或集成观察。"
    completion: "在合同给出的接受及消费窗口内逐身份比较完整读值、规定消费、允许忽略及禁止副作用。"
    status: deferred
    reason: "snoop 消费者负责人需提供版本化字段有效矩阵、reader 路径和采样条款。叶值可读与实际消费之间的缺口以真实读取事件关闭。"
  - id: S-TXSNP-OPCODE-PRECISION
    requirement: TXSNP-OPCODE-PRECISION
    stimulus: "从真实 writer 选合同允许的同低五位编码及相关拒绝对照，观察输入七位、叶输出五位与真实 consumer 解码。"
    expected: "待适用 CHI 编码和上下游约束说明高两位固定、可忽略或必须保留的情况。"
    oracle: "待取得启动输入中缺失的本基线独立规则以及实际 writer/reader 或集成观察。"
    completion: "按合同允许的编码和解码相位逐项核对。若高位承载区分语义，需提供所需观测并在修正后复验解码。"
    status: deferred
    reason: "协议及接口负责人需提供 CHI 版本编码表、writer 高位限制及 reader 解码路径。以生产者约束或独立解码结果证明充分性，或在明确缺位后补观察与复验。"
  - id: S-TXSNP-ADDR-PRECISION
    requirement: TXSNP-ADDR-PRECISION
    stimulus: "由地址生成者按实际配置从真实原地址产生 tag、set、bank，覆盖适用的分量边界和对齐。观察叶编码与消费侧重构。"
    expected: "待独立分解重构规则规定地址宽度、单位、有效位、分量位置和对齐。"
    oracle: "待取得启动输入中缺失的本基线独立规则以及实际 writer/reader 或集成观察。"
    completion: "依据独立原地址和协议单位比较分解及重构，在合同规定采样窗口完成边界、对齐与消费者使用检查。"
    status: deferred
    reason: "地址生成和消费负责人需提供本基线分解参数、写读路径和地址单位。以独立原地址及真实重构记录关闭。"
  - id: S-TXSNP-ROUTE-OBSERVATION
    requirement: TXSNP-ROUTE-OBSERVATION
    stimulus: "按真实拓扑选择各适用掩码与零掩码条件，从生产者发布任务，采集目标端到达、必要完整 flit 字段及规定响应。"
    expected: "待路由和完成合同规定零掩码处理、选中与未选目标、字段和响应终态。"
    oracle: "待取得启动输入中缺失的本基线独立规则以及实际 writer/reader 或集成观察。"
    completion: "在合同给定的有界窗口逐身份核对目标集合、字段及完成终态，检查到达遗漏、重复送达和未选路副作用。"
    status: deferred
    reason: "父级路由和 CHI 消费者需提供拓扑、掩码定义、完整 flit 生产消费接线和完成合同。以实际目标及终态证据关闭。"
```


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### TXSNP — Verification spec

状态：草稿，尚未实现验证。

#### 范围与假设

TODO

#### 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|

#### 完成条件与缺口

TODO
#### 接入状态（2026-11-16）

`llc/txsnp` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。

## Schema2 入库与复验

- 来源：Master `8801` / `task-000004` / `7ca6ff7051384eea9b2229002410063c`，签名全量 `results/20261210T051944Z-03fa36fc`。
- Master 项目语义：`INCOMPLETE`；功能覆盖 100.0% 仅适用于已登记计分范围。未确认要求和排除项保持原结论。
- [来源清单](../../../manifest/txsnp.json) 保存收据哈希、逐节点结果和迁移关系。测试入口为当前 suite 的 `ucv run --dut`，历史单项目入口仅用于说明原运行。
