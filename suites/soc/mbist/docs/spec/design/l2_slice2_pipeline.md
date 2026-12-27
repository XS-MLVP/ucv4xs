
# l2_slice2_pipeline 设计规格

## 范围、基线与版本

本次验证对象为 `mbist/l2_slice2_pipeline`，固定生成 RTL 的 top 为 `L2Slice_2`。基线为香山公开主线 `public-9b0eeb0a5`，完整 commit 为 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，配置为 `DefaultConfig`。当前输入只有一个 RTL 文件 [L2Slice_2.sv](../../../manifest/l2_slice2_pipeline.json)，共 217 个物理行，SHA-256 为 `ebaba4af45fb99bdfab0a2151765a438d32efdbfc8ab12f5d790c69b53ba918b`，与 [baseline.json](../../../manifest/l2_slice2_pipeline.json) 和本轮 `UTProject(action="inspect")` 盘点一致。

`L2Slice_2` 没有可覆盖的模块参数；验证绑定固定端口位宽和固定两路结构。登记的原生构建配方为 `source_file=inputs/rtl/L2Slice_2.sv`、`top=L2Slice_2`、`filelist=[]`、`rtl_defines=[]`、`include_dirs=[]`、`jobs=2`、`timing=false`、`build_timeout=14400`。用例配置登记 `ut_run_seed=1`、`ut_workers=1`、`ut_timeout=1800`，并启用原生行覆盖和 99/99/90 阈值。配方和配置来自 [ucagent-ut.yaml](../../../manifest/l2_slice2_pipeline.json)，工程入口见 [workspace.json](../../../workspace.json)、[pytest.ini](../../../pytest.ini) 和 [toffee.toml](../../../manifest/l2_slice2_pipeline.json)。

输入盘点采用 `derive` 模式，当前没有启动时提供的独立设计文档或协议资料，`confirmed` 依据数量为 0。下文由 RTL 推导的行为一律保持 `inferred`；依赖产品控制器、目标存储、平台复位或四态规则的规则保持 `open`，不能由 RTL 或本轮自写文档自证。

## 只读历史参考与基线变化

[previous_project/workspace.json](../../../manifest/l2_slice2_pipeline.json) 和其中规格、模型、检查器、测试及覆盖定义只作为原交付参考，不覆盖当前工程，也不作为当前基线的执行或通过证据。该交付记录的是 `public-292ba8ef6 / DefaultConfig`，其设计规格记录的旧 RTL SHA-256 为 `e2b282733ea4f72a78d422c7ca3884570699a25970d71bfc4880500008220260`，与当前 `ebaba4af45fb99bdfab0a2151765a438d32efdbfc8ab12f5d790c69b53ba918b` 不同。`previous_project` 未包含旧 RTL 原文件，因此本工作区不能形成精确文本 diff；需以当前 RTL 实读结果重审所有复用规格、节点和覆盖定义。

原交付摘要的终态为 `INCOMPLETE`：其本地诊断用例记录 25 个 PASS，但 11 项要求均未获得独立确认，OPEN 范围和静态候选仍被保留，且旧构建/旧收据不能用于证明当前基线。需要沿用并重新核实的稳定 OPEN/候选包括 `OPEN-CTRL-01`、`OPEN-ACK-01`、`OPEN-DATA-01`、`OPEN-RESET-01`、`OPEN-X-01`、`OPEN-EXEC-01`，以及 `S-RETAINED-CMD`、`S-LANE0-ADDR`、`S-LANE1-PAYLOAD`、`S-OTHER-ACK`、`S-RETURN-PHASE`、`S-RESET-RETURN`。原交付见 [delivery-summary.json](../../../manifest/l2_slice2_pipeline.json) 与 [历史设计规格](../../../manifest/l2_slice2_pipeline.json)。

## 接口与责任边界

当前 RTL 导出 35 个端口，其中 15 个输入、20 个输出、无双向口。父侧输入包括 1 位 `clock`、`reset`、`mbist_all`、`mbist_req`、`mbist_writeen`、`mbist_readen`，7 位 `mbist_array`，13 位 `mbist_addr` 与 `mbist_addr_rd`，8 位 `mbist_be`，以及 148 位 `mbist_indata`。父侧输出为 1 位 `mbist_ack` 和 148 位 `mbist_outdata`。两路目标侧各有 `array/all/req/writeen/readen/be/addr/addr_rd/indata` 输出和 `ack/outdata` 输入；路 0 的 `array` 为 6 位、两个地址各 10 位、`be` 为 8 位、`indata` 与 `outdata` 各 148 位，路 1 的 `array` 为 7 位、两个地址各 13 位、`be` 为 1 位、`indata` 与 `outdata` 各 137 位。地址均以端口原始编码计，数据和掩码均以位计。

从 RTL 可推出的本层责任限于：在活动条件成立时采样父侧数组、广播/写使能/读使能和载荷历史；向固定两路适配并传播命令字段；独立采样父侧 `req` 并以两路实时 `ack` 的 OR 形成 `mbist_ack`；按采样数组选择并保持父侧回读字；响应高有效命令复位。活动解码范围为 `mbist_all` 或 `mbist_req` 且 `mbist_array` 位于 `0x35..0x46`；路 0 选择范围为 `0x35..0x3E`，路 1 为 `0x3F..0x46`。`all` 可使两路取得传播资格，但父侧回读来源仍由沿前采样数组选择，不由 `all` 广播。

本层不负责证明产品控制器的合法编码、许可和时序，不负责证明目标 SRAM 的地址容量、掩码粒度、并发、实际写提交或返回身份，不拥有返回 valid/tag、逐事务资源生命周期、ACK 合法窗口、父端消费、平台复位取消策略或四态语义。这些内容若缺少独立合同和真实对端事件，只能保留为 OPEN，不能由叶端寄存和电平现象替代。

## 三向核对与观察精度

下表按观察精度方法，把需求语义、当前 RTL 的写者/读者和实际导出端口逐项对齐。端口存在只证明当前可驱动和可观察的物理面，不证明消费者所需字段完整，也不构成独立正确性依据。

| ID | 字段 / 行为 | 内部语义或状态宽度 | 源码写者 → 读者 | 实际端口与观察精度 | 判断、关闭条件与影响 |
| --- | --- | --- | --- | --- | --- |
| `P-INTERFACE` | 固定顶层接口与责任边界 | 无模块参数；35 个固定端口 | `L2Slice_2` 端口声明决定全部方向与位宽 | 15 个输入、20 个输出、无双向口；没有 ready、valid、tag、resp 或 cancel 端口 | `inferred`。以集成接线确认生产者/消费者绑定；不得把端口现状当成产品协议，产品准入与生命周期由四个 `OPEN-*` 项承接。 |
| `P-SELECT` | 命令活动、采样与两路传播 | `arrayReg` 7 位，`allReg/wenReg/renReg` 各 1 位；两路资格各 1 位 | 当前 `mbist_array/all/req/writeen/readen` → 活动解码和命令寄存器 → 两路 `array/all/writeen/readen` | 路 0 `array` 仅导出低 6 位，路 1 导出全 7 位；两路各自 `all/writeen/readen` 均 1 位。未取得资格的路中这四项输出为零 | RTL 行为为 `inferred`；当前生产者编码合法域未证明，由 `OPEN-CTRL-01` 关闭。路 0 数组裁剪位是否被消费者需要尚缺合同，尤其 `all=1` 时低 6 位可能与其他数组编码同形，不能据端口宽度推定无需高位。 |
| `P-PAYLOAD` | 载荷更新、保持与宽度适配 | `beReg` 8 位、两个地址各 13 位、`dataInReg` 148 位 | 父侧 `mbist_be/addr/addr_rd/indata` → 四个载荷寄存器 → 两路输出；`be` 与数据不按路资格门控，地址按路资格门控 | 路 0 导出全 8 位 `be`、148 位 `indata`、两地址低 10 位；路 1 仅导出 `be[0]`、`indata[136:0]`、两地址全 13 位 | 叶端更新/保持与裁剪形状为 `inferred`；被裁剪的 8 个 `be` 位、11 个数据位及路 0 地址高 3 位的消费者语义未证明，由 `OPEN-DATA-01` 和 `OPEN-CTRL-01` 关闭。 |
| `P-ACK` | 父请求采样与 ACK 组合 | `reqReg` 1 位；两路 ACK 各 1 位 | `mbist_req` → `reqReg`，`reqReg` 同时驱动两路子 `req`；`reqReg & (toNextPipeline_0_ack \| toNextPipeline_1_ack)` → `mbist_ack` | 两路子 `req` 均 1 位；父侧只有 1 位 `mbist_ack`，未选路 ACK 也可贡献；没有 ACK 来源、接受、占用或消费字段 | 组合关系为 `inferred`，真实接受/释放、合法窗口、背压和完成界都不能从端口观察，由 `OPEN-ACK-01` 关闭。 |
| `P-RETURN` | 回读选择、零扩展与保持 | `pipelineDataOutReg` 148 位；路 0 回读 148 位、路 1 回读 137 位 | 两路子 `outdata` → 以沿前 `arrayReg` 选择/重组 → 148 位 `mbist_outdata`；路 1 高 11 位由本层补零 | 仅导出单个 148 位 `mbist_outdata`，没有 `valid/tag/source` 或子返回相位；无法只看端口判断数据身份、有效窗和父端是否消费 | 选择与保持为 `inferred`；返回有效性和身份由 `OPEN-DATA-01`、消费由 `OPEN-ACK-01` 承接。补零只描述数据整形，不证明该字有效。 |
| `P-RESET` | 异步复位和未复位回读状态 | 九个命令字段合计 193 位；回读状态 148 位无复位 | `reset` → 异步清零九个命令寄存器；`clock` 上升沿在 `activated` 时独立更新 `pipelineDataOutReg` | 断言后两路 18 个命令派生输出与 `mbist_ack` 可观察为零；`mbist_outdata` 在断言瞬间保持，仅在活动时钟沿按沿前空选择更新 | 局部清零与回读行为为 `inferred`；平台释放、在途取消、提交副作用和恢复来源由 `OPEN-RESET-01` 关闭，初值规则由 `OPEN-X-01` 关闭。 |
| `OPEN-CTRL-01` | 父控制器命令准入与合法历史 | 7 位数组、13 位地址及 `all/req` 历史的产品语义 | 父控制器 → 九个命令输入；当前只有叶端字段，缺 producer 许可、发射、撤销和真实绑定 | 当前没有 producer 事件、许可、身份或父级接线端口；不能由 0x35..0x46 的 RTL 解码反推产品合法域 | 保持 `open`。控制器与集成负责人补齐同基线协议、真实接线和发射见证后关闭；当前不得声称任何编码为产品合法或可达。 |
| `OPEN-ACK-01` | 目标接受、占用释放与父端消费 | 两路 1 位 ACK 与共享 `reqReg` 的叶端电平 | 两路子目标 → ACK；父侧 `mbist_req` → `reqReg`；当前没有 ready、resource、tag、valid 或消费字段 | 只能观察两路 req 和父 ACK，无法关联事务、判断资源释放、等待上界或父端是否消费 | 保持 `open`。两路子目标与父控制器负责人补齐生命周期合同和逐身份事件后关闭；当前不得把 ACK 电平当作完成。 |
| `OPEN-DATA-01` | 存储位语义、提交与返回身份 | 两个 13 位地址、8 位 be、148 位数据及裁剪后的子端口 | 父载荷 → 寄存器 → 两路目标；目标 `outdata` → 沿前选择 → 148 位回读；当前无存储状态、valid 或 tag | 路 0 地址高 3 位、路 1 `be[7:1]` 与 `indata[147:137]` 不可观察；无法确认真实写提交、未写位保留、读返回身份或有效窗口 | 保持 `open`。存储与接口负责人补齐容量、单位、掩码、裁剪位消费者语义、并发和提交/返回合同及状态见证后关闭。 |
| `OPEN-RESET-01` | 平台复位取消、保留与恢复 | 平台复位与外部在途事务状态；DUT 仅局部清零命令历史 | `reset` → DUT 命令寄存器；外部资源、提交、返回和消费状态均不在当前端口内 | 当前可观察命令清零与回读历史，但无法辨认在途取消/保留、已提交副作用、资源释放或恢复后首个有效响应 | 保持 `open`。平台与父子接口负责人补齐释放、取消、副作用和恢复合同及前后事务身份见证后关闭。 |
| `OPEN-EXEC-01` | 当前基线动态验证证据 | 当前 RTL 哈希、构建身份、测试选择、seed、比较与覆盖均需动态产生 | 当前阶段无构建、运行或覆盖产物；previous_project 收据不能绑定当前 RTL | 没有当前原生构建、精确 nodeid、独立比较、完成性、原始覆盖或零点审阅证据 | 保持 `open`。后续受管阶段以本工作区新结果目录执行构建、冒烟、定向、稳定全量和覆盖审阅后逐项关闭。 |
| `OPEN-X-01` | 初始化与四态传播 | 命令寄存器与回读寄存器均有条件初始化代码 | `ENABLE_INITIAL_REG_`、`RANDOMIZE_REG_INIT` 及 `reset` 条件只在仿真/综合宏语义下影响初态；没有四态契约 | 各端口可承载未知值的二态仿真表示不能证明四态保真；未提供 X/Z 驱动、比较及诊断规则 | 保持 `open`。须确认实际构建宏、四态设施和正反对照后关闭；当前不得把二态首态或已知值传播外推为完整语义。 |

## 主要风险

- 命令更新与回读选路存在沿关系：同一上升沿上，回读使用沿前的 `arrayReg`，而新数组同时进入下一历史；若用当前输入选路或忽略旧数组，会产生同拍误判。
- 复位边界分裂：高有效异步复位清零九个命令寄存字段，但 `pipelineDataOutReg` 位于无复位的时钟过程；复位断言本身不直接清回读，复位期间的活动沿或后续活动沿仍可能更新回读，且初始回读未知。
- 资格条件不一致：`reqReg` 在非复位沿独立于 `activated` 采样；`be`/`indata` 传播不受当前路资格门控，而地址、array、all、writeen、readen 按路资格门控；`mbist_ack` 可被未选路 ACK 贡献。
- 位宽适配会裁剪信息：路 0 数组取低 6 位、两地址取低 10 位；路 1 掩码取 bit 0、数据取低 137 位。`all=1` 时路 0 数组低 6 位可能与其它 7 位编码同形；缺失高位是否被消费者需要尚无独立依据。
- 活动编码边界和 `all` 语义容易混淆：必须区分 `0x34`、`0x35..0x3E`、`0x3F..0x46`、`0x47`，以及 `all=1` 且采样数组仍为空或不匹配时的传播与回读结果。
- RTL 生成代码含条件初始化宏及未知初值路径；当前配方未显式提供四态合同，不能把仿真二态结果扩展为未知历史正确。
- 当前没有独立产品 oracle 和旧 RTL 原文，不能仅凭 RTL 派生 expected 宣称硬件通过；原交付的 25 个旧 PASS 也不构成当前基线信用。

## 要求依据与未确认项

下列稳定 ID 将叶级可独立判定的六项功能承诺与六项产品/执行缺口分开。`behavior_groups` 已为全部要求建立归属；`checkpoints` 已明确拟激励、有效相位、字段级观察、独立输入历史比较、正负对照与完成义务，但仍是待执行方案而非 checked 结论；完整验证场景矩阵留待后续规格细化。

| 候选 ID | 当前依据状态 | 范围摘要 | 后续动作 |
| --- | --- | --- | --- |
| `P-INTERFACE` | inferred | 固定 35 端口顶层，15 个输入、20 个输出，无参数、无双向口，无额外 ready/valid/tag/resp/cancel 接口。 | 在集成阶段核对同基线生产者和消费者绑定；产品协议缺口由 `OPEN-CTRL-01`、`OPEN-ACK-01`、`OPEN-DATA-01`、`OPEN-RESET-01` 承接。 |
| `P-SELECT` | inferred | 非复位活动沿采样数组、all、读写使能，非活动沿保持；两路按范围或 all 传播，并记录路 0 数组裁剪。 | 按 `CK-SELECT` 在后续实现/执行阶段穷举 128 个数组编码及历史边界；产品编码与裁剪位责任保持 OPEN。 |
| `P-PAYLOAD` | inferred | 活动且读写任一使能时整组采样 be、两地址与 indata；否则保持，并按两路固定位宽输出。 | 按 `CK-PAYLOAD` 核对更新/保持、两路位宽及非资格字段；真实存储语义保持 OPEN。 |
| `P-ACK` | inferred | 非复位沿独立采样 req 给两路，父 ACK 为采样 req 与两路实时 ACK 的 OR 之与。 | 按 `CK-ACK` 覆盖沿间、未选路、`all=1/req=0` 及撤销边界；真实生命周期保持 OPEN。 |
| `P-RETURN` | inferred | 活动沿按沿前数组选择路 0 全宽、路 1 零扩展或空选零；非活动沿保持。 | 按 `CK-RETURN` 区分广播、旧选择、同沿新命令和保持；不得把补零当有效身份。 |
| `P-RESET` | inferred | 异步清零命令字段；回读无异步复位，仅在活动时钟沿按沿前选择更新。 | 按 `CK-RESET` 区分断言、稳定复位、释放和初始未知；不得把本地清零当事务取消。 |
| `OPEN-CTRL-01` | open | 控制器命令合法性、数组/地址编码、req/all 历史、非法输入处置和产品可达性。 | 取得同基线父控制器协议和真实接线/发射见证。 |
| `OPEN-ACK-01` | open | 目标接受、占用释放、ACK 合法窗口、背压、等待界与父端消费。 | 取得目标及父控制器生命周期合同和逐身份事件。 |
| `OPEN-DATA-01` | open | SRAM 地址域、掩码粒度、并发、写提交、返回身份/有效窗口及裁剪位语义。 | 取得存储接口独立规格、目标状态改变和返回见证。 |
| `OPEN-RESET-01` | open | 平台释放、在途取消或保留、已提交副作用边界及恢复首响应。 | 取得平台/接口复位合同与复位前后真实事务见证。 |
| `OPEN-X-01` | open | 未知/高阻驱动、未知旧选择和未初始化回读的构建与四态比较规则。 | 明确四态设施、初始化宏和正反对照。 |
| `OPEN-EXEC-01` | open | 当前基线的构建、冒烟、功能、稳定全量、完成性和覆盖证据；断言编译、formal、综合另计。 | 在后续受管阶段以新工作区结果和新签名回执取证。 |

## 覆盖目标与验收门槛

[COVERAGE-POLICY.json](../../../manifest/l2_slice2_pipeline.json) 和登记配置要求原生覆盖目标为 line 99%、branch 99%、toggle 90%；每个正权重功能 cover group、point 和 cross 默认目标 100%，只有验证合同明确声明不同目标时才可调整。当前任务额外要求最终原始行覆盖率严格大于 60%。60% 只是不可突破的最低交付底线，不是替代目标；不得降目标、删分箱、缩小交叉、扩大 justified/optional 或排除范围，也不得以 effective coverage 或场景标签替代原始计数。

所有最终覆盖结论必须绑定当前基线、当前原生构建、当前实际 seed、完整选择和签名全量 run，并通过 `CoverageInfo` 审阅全部零点与差异。缺失计数、未采集、未审阅或未经独立依据的零点均保留为 gap，不能写成 PASS。

## 退出、交付与残余披露

交付分为两类结论并明确区分：

- 报告交付：可以交付本轮真实执行记录、当前规格/实现、用例结果、覆盖和残余清单，即使终态为 `FAIL`、`ERROR`、`UNCERTAIN` 或整体 `INCOMPLETE`。必须保留真实 `FAIL`、`ERROR`、`XFAIL`、`SKIP`、`UNCERTAIN`，说明未测范围、每条残余的影响、责任方、关闭条件和下一步，不得把未闭合项写成硬件通过。
- 硬件验收通过：必须在当前基线取得受管构建和真实执行，所有适用要求具备独立 oracle、实际比较和完成性证据，没有影响必验范围的未确认项或真实失败，原始行覆盖率严格大于 60%，同时满足原生 99/99/90 与功能目标，并完成当前全量零点审阅。当前 `confirmed=0` 且六类 OPEN 仍存在，因此本阶段不具备硬件通过结论；后续即使叶端诊断全部 PASS，也只能按实际证据范围报告。

构建、冒烟、功能、稳定全量和覆盖分别记录；最终使用本工作区新结果目录，不沿用旧收据或旧包作为新基线通过凭据。每项残余均需保留原失败、反例、静态候选和稳定 OPEN ID，任何关闭都需要独立依据或新证据，不得仅因工作流结束或登记残余而关闭。

```yaml
kind: design
dut: l2_slice2_pipeline
behavior_groups:
- id: G-INTERFACE
  behavior: 固定 L2Slice_2 顶层接口与叶级责任边界
  source: inputs/rtl/L2Slice_2.sv#L46-L82
  responsibility: 本层负责固定 35 个端口的绑定和方向/位宽呈现；父控制器、两路子目标与平台负责产品协议、真实接线和合法输入，当前仅有 RTL 派生接口形状。
  requirements:
  - P-INTERFACE
- id: G-SELECT
  behavior: 命令活动判定、数组与操作资格采样及两路传播
  source: inputs/rtl/L2Slice_2.sv#L84-L110,L124-L129,L198-L215
  responsibility: 本层按当前输入采样数组、all 和读写使能并按沿后采样数组或 all 决定两路传播资格；父控制器负责产品编码、许可和发射，路 0 数组裁剪位的消费者语义由集成方确认。
  requirements:
  - P-SELECT
  - OPEN-CTRL-01
- id: G-PAYLOAD
  behavior: 公共载荷更新、保持与两路位宽适配
  source: inputs/rtl/L2Slice_2.sv#L84-L101,L111-L138,L198-L215
  responsibility: 本层按活动与读写任一使能整体更新或保持 be、两地址和写数据，并映射到两路固定位宽；目标存储、地址与掩码单位、并发和提交语义由外部接口承接。
  requirements:
  - P-PAYLOAD
  - OPEN-DATA-01
- id: G-ACK
  behavior: 父请求历史广播与两路实时 ACK 汇聚
  source: inputs/rtl/L2Slice_2.sv#L92-L94,L111-L130,L196,L200,L209
  responsibility: 本层在非复位沿采样 req 并广播到两路，组合汇聚两路子 ACK；真实接受、资源占用释放、ACK 合法窗口、等待上界和父端消费由目标及父控制器承接。
  requirements:
  - P-ACK
  - OPEN-ACK-01
- id: G-RETURN
  behavior: 活动沿前数组选择、回读采样、零扩展与保持
  source: inputs/rtl/L2Slice_2.sv#L101-L110,L139-L144,L197
  responsibility: 本层负责按沿前数组在路 0、路 1 或空选择间形成并保持 148 位回读字；返回数据身份、有效窗口、目标实际返回和父端消费由外部合同承接。
  requirements:
  - P-RETURN
  - OPEN-DATA-01
  - OPEN-ACK-01
- id: G-RESET
  behavior: 高有效异步命令复位、回读独立历史与恢复边界
  source: inputs/rtl/L2Slice_2.sv#L111-L144,L180-L190,L196-L215
  responsibility: 本层负责异步清零命令寄存器并保持回读过程独立时钟行为；平台释放、在途取消或保留、提交副作用、资源清理及首个有效恢复响应由平台和父子接口承接。
  requirements:
  - P-RESET
  - OPEN-RESET-01
- id: G-LIFECYCLE
  behavior: 产品控制器准入、目标接受提交和父端完成生命周期
  source: pending-owner-confirmation
  responsibility: 本层没有 ready、valid、tag、resource、提交、释放、取消或消费端口，不能证明产品生命周期；控制器、两路子目标、平台和集成负责人须提供同基线独立合同与真实事件。
  requirements:
  - OPEN-CTRL-01
  - OPEN-ACK-01
  - OPEN-DATA-01
  - OPEN-RESET-01
- id: G-X
  behavior: 四态输入、未知沿前选择和未初始化回读的语义
  source: pending-owner-confirmation
  responsibility: 当前 RTL 含条件初始化宏且只有二态端口形状，不能证明 X/Z 保真；平台与验证负责人须提供四态规则、实际宏配置和正反对照。
  requirements:
  - OPEN-X-01
- id: G-EXEC
  behavior: 当前公开基线的构建、功能执行、完成性和覆盖证据
  source: pending-current-baseline-execution
  responsibility: 本阶段不运行 DUT；后续由验证方以当前 RTL 哈希、受管构建、实际 seed、精确 nodeid、独立比较和当前签名全量覆盖取证，旧收据不构成新基线证据。
  requirements:
  - OPEN-EXEC-01
requirements:
  - id: P-INTERFACE
    statement: 固定实例 L2Slice_2 无模块参数，暴露 15 个输入和 20 个输出且无双向口。父侧输入为 clock(1)、reset(1)、mbist_array(7)、mbist_all(1)、mbist_req(1)、mbist_writeen(1)、mbist_be(8)、mbist_addr(13)、mbist_indata(148)、mbist_readen(1)、mbist_addr_rd(13)；父侧输出为 mbist_ack(1)、mbist_outdata(148)。两路子侧输入各为 ack(1) 与 outdata(路 0 为 148，路 1 为 137)。路子侧输出各有 array、all、req、writeen、be、addr、indata、readen、addr_rd，其中路 0 宽度依次为 6、1、1、1、8、10、148、1、10，路 1 依次为 7、1、1、1、1、13、137、1、13。接口不存在额外 ready、valid、tag、resp 或 cancel 端口。
    precondition: 验证绑定 public-9b0eeb0a5 / DefaultConfig 生成的固定 35 端口顶层，不增删或重命名端口；业务合法性不得由当前端口形状反推。
    observation: 逐端口核对上述方向与位宽，并记录任何构建导出差异；命令、载荷、ACK、回读和复位的动态观察分别归入 P-SELECT、P-PAYLOAD、P-ACK、P-RETURN 与 P-RESET。
    timing: 端口方向与位宽是静态约束；clock 与 reset 的采样关系见 P-SELECT、P-ACK、P-RETURN 和 P-RESET，其余信号在上升沿采样或沿后组合稳定，不推导额外握手周期。
    source: "inputs/rtl/L2Slice_2.sv#L46-L82"
    basis: inferred
    next_action: 集成阶段以同基线父侧控制器和两路子目标接线复核生产者、消费者及字段精度；产品协议缺失由 OPEN-CTRL-01、OPEN-ACK-01、OPEN-DATA-01 和 OPEN-RESET-01 承接。
  - id: P-SELECT
    statement: 非复位上升沿中，activated 等于当前 mbist_all 或当前 mbist_req 与当前 mbist_array 位于 0x35..0x46 的逻辑与。activated 为一时采样 mbist_array、mbist_all、mbist_writeen 和 mbist_readen；activated 为零时四项历史保持。沿后路 0 在采样数组位于 0x35..0x3E 或采样 all 为一时传播，路 1 在采样数组位于 0x3F..0x46 或采样 all 为一时传播。
    precondition: 比较前 reset 为低，当前数组、all、req 及读写使能已知且稳定；检查保持时必须已有已知命令历史。叶端允许对 0x35..0x46 外的 7 位编码和 addr 压力驱动，但其产品准入与可达性未确认。
    observation: 核对两路 toNextPipeline_*_array、all、writeen 和 readen。路 0 array 只能观察采样数组低 6 位，路 1 array 可观察全 7 位；取得传播资格的路输出采样数组相应位与标志，未取得资格的路这四项均为零。两路 req 独立归 P-ACK，载荷和地址门控归 P-PAYLOAD。
    timing: 当前输入在上升沿决定 activated 和四项采样；沿后稳定输出按更新后的 arrayReg 与 allReg 解码。父命令沿间变化不直接改变这些输出，直到下一符合资格的上升沿或异步复位。当前 all 为一可在 req 为零时形成活动沿，采样后两路均取得传播资格；父回读来源不随 all 广播，见 P-RETURN。
    source: "inputs/rtl/L2Slice_2.sv#L84-L110,L124-L129,L198-L215"
    basis: inferred
    next_action: 后续实现/执行阶段按 CK-SELECT 覆盖端点命中、无命中、旧选择保持、旧 all 保持和同沿新命令；OPEN-CTRL-01 关闭前不得把 RTL 编码区间当作产品合法输入合同。
  - id: P-PAYLOAD
    statement: 非复位上升沿中，仅当当前 activated 为真且当前 mbist_readen 与 mbist_writeen 至少一位为一，才同时更新 beReg、addrReg、dataInReg 和 addrRdReg；其余非复位沿保持四个载荷字段。路 0 输出完整 be 与 indata 并把两地址截为低 10 位；路 1 输出 be 的 bit 0、indata 低 137 位和完整 13 位地址。be 与 indata 不按传播资格门控，两地址分别按本路传播资格门控为零或原值。
    precondition: reset、activated 的组成输入、mbist_readen、mbist_writeen 以及四个父侧载荷输入均已知；检查更新需区分两地址与 be/indata 高低位，检查保持需有已知沿前载荷历史。地址单位、掩码粒度和读写并发的产品规则尚未确认。
    observation: 沿前观察 mbist_be(8)、mbist_addr(13)、mbist_indata(148)、mbist_addr_rd(13)；沿后同时观察路 0 的 be(8)、两地址(10)、indata(148)及路 1 的 be(1)、两地址(13)、indata(137)，并联合 P-SELECT 核对 writeen/readen。可观察性本身不能证明被裁剪高位的消费者语义。
    timing: 在上升沿后稳定比较；activated 为真且任一使能为一时四个载荷字段同沿整体更新。activated 为真但读写均低时载荷保持而传播资格仍可更新；activated 为零时即使读写使能为一也不更新。子 ACK 不门控载荷更新，沿间父载荷变化无直接路径。
    source: "inputs/rtl/L2Slice_2.sv#L84-L101,L111-L138,L198-L215"
    basis: inferred
    next_action: 后续实现/执行阶段按 CK-PAYLOAD 覆盖载荷更新、保持、门控差异和全部位宽边界；OPEN-DATA-01 与 OPEN-CTRL-01 核实地址/掩码单位、裁剪位消费者语义及真实提交和并发规则。
  - id: P-ACK
    statement: 每个非复位上升沿独立于 activated 采样 mbist_req 为一位历史状态 q；两路 toNextPipeline_*_req 均输出 q。父侧 mbist_ack 等于 q 与两路实时 toNextPipeline_*_ack 的按位或相与。该叶端电平等式不定义事务接受、所有权或完成。
    precondition: reset、mbist_req 与两路子 ACK 的相关观察窗为已知值，且有已由前一非复位沿或异步复位建立的已知 q。可独立改变子 ACK 以区分组合贡献与寄存状态。
    observation: 核对两路 req 与父侧 mbist_ack。q 为零时 mbist_ack 必为零；q 为一时，仅在两路 ACK 均低时 mbist_ack 为零，所有其它组合为一。未取得传播资格的路仍可单独贡献 ACK；当前导出面没有接受、占用、释放、来源、valid、tag 或父端消费字段。
    timing: mbist_req 的变化在下一非复位上升沿后进入 q，包括 activated 为零的沿；子 ACK 翻转在沿间组合稳定后立即影响 mbist_ack。q 保持至下一非复位上升沿或异步复位，不累积 ACK 且不等待两路同时 ACK；q 为一且两 ACK 均低只描述当前电平窗口，不给出合法等待上界。
    source: "inputs/rtl/L2Slice_2.sv#L92-L94,L111-L130,L196,L200,L209"
    basis: inferred
    next_action: 后续实现/执行阶段按 CK-ACK 覆盖沿前后 q、沿间 ACK、空选、仅未选路 ACK 及 all=1/req=0；OPEN-ACK-01 核实真实接受、占用释放、合法窗口、背压、等待界和父端消费。
  - id: P-RETURN
    statement: 活动上升沿按沿前 arrayReg 选择并采样子回读数据。沿前数组位于 0x35..0x3E 时取路 0 完整 148 位；位于 0x3F..0x46 时取路 1 的 137 位并在高 11 位补零；两者均不命中时取零。非活动沿保持最后已知回读字。all 只参与当前活动条件和命令传播，不参与沿前回读来源选择。
    precondition: 沿前 activated 及 arrayReg 历史已知，所选子 outdata 已知且沿前稳定；检查保持时必须先建立已知回读字。两路选择区间互斥；同时在沿上改变 mbist_array 时，仍需用沿前 arrayReg 判定本次回读。
    observation: 沿后稳定观察唯一的 148 位 mbist_outdata，覆盖路 0 全宽特征、路 1 高 11 位补零、无命中零值、跨路切换和非活动保持。端口没有返回 valid、tag、source 或父端消费见证，不能据值判断有效身份。
    timing: 赋值发生在上升沿且仅在当前 activated 为真时更新；该沿同时可以采样新命令供后续沿使用，但同沿回读使用更新前 arrayReg。沿间父侧子 outdata 变化无直接路径；读写使能、ACK 和 allReg 均不额外门控回读更新。复位对该寄存器的关系见 P-RESET。
    source: "inputs/rtl/L2Slice_2.sv#L101-L110,L139-L144,L197"
    basis: inferred
    next_action: 后续实现/执行阶段按 CK-RETURN 用两路独立数据签名覆盖空选、跨路、广播、同沿新命令和沿间保持；OPEN-DATA-01 确认返回身份与有效窗口，OPEN-ACK-01 确认父端消费。
  - id: P-RESET
    statement: 高有效 reset 异步清零九个命令寄存字段 arrayReg、reqReg、allReg、wenReg、beReg、addrReg、dataInReg、renReg 与 addrRdReg，并阻止它们在 reset 保持为高时被写入。pipelineDataOutReg 没有异步复位，reset 断言本身不清除 mbist_outdata。
    precondition: reset 为高时可观察命令清零；为区分断言瞬间与时钟沿，可在已知非采样相位断言或释放。检查回读保持和中途清零时须先建立已知非零命令、q 与回读历史，并分别覆盖 reset 高时 activated 为零和为一的时钟沿。
    observation: 断言稳定后两路 18 个命令派生输出与 mbist_ack 均为零；mbist_ack 因 reqReg 清零而为零。mbist_outdata 在断言瞬间保持旧值，reset 稳定后若活动沿到来且沿前 arrayReg 已为空，则采得零；非活动沿继续保持。释放事件本身不采样命令。
    timing: reset 上升沿异步清零命令并在 reset 持续为高时压过其它采样条件。回读时钟过程不检查 reset，活动沿仍可更新，但异步清零已使沿前 arrayReg 为空，因此复位内活动沿采零。释放后首个活动沿用旧空数组采零，同时采样新命令供后续沿使用；本地清零不定义平台事务取消。
    source: "inputs/rtl/L2Slice_2.sv#L111-L144,L180-L190,L196-L215"
    basis: inferred
    next_action: 后续实现/执行阶段按 CK-RESET 覆盖异步断言、复位内活动与非活动沿、释放首窗和后续活动沿；OPEN-RESET-01 确定平台释放、取消副作用和恢复规则，OPEN-X-01 确定初态规则。
  - id: OPEN-CTRL-01
    statement: 产品控制器的命令准入、数组与地址编码、req/all 合法组合与历史、非法输入处置及真实可达路径尚未确认；当前 RTL 的 0x35..0x46 解码区间不能替代独立合法性要求。
    precondition: 按 public-9b0eeb0a5 / DefaultConfig 的真实父级连接，由生产者依据同基线合同发出命令。
    observation: 需要父控制器许可/发射事件、15 个真实端口的绑定关系以及命令字段在有效时刻的来源；当前只有叶端 RTL 和静态端口，没有生产者合同或实际发射见证。
    timing: 命令发射、字段稳定/保持、撤销及 array/all/req 的历史关系待独立协议定义；不能从采样沿反推。
    source: pending-owner-confirmation
    basis: open
    next_action: 控制器与集成负责人提供同基线独立接口协议和父级接线源码，核实九个命令字段的绑定、合法与非法编码及正反控制后再关闭。
  - id: OPEN-ACK-01
    statement: 真实目标的命令接受、资源占用与释放、ACK 归属、父端消费、在途上限、背压与等待界尚未确认；P-ACK 中的组合等式只描述叶端电平。
    precondition: 生产者发出合法命令后，两路子目标分别进入真实许可、资源和 ACK 历史。
    observation: 需要两路子目标接受/占用/释放事件、ACK 与事务身份映射及父侧实际消费见证。当前端口没有 ready、valid、tag、resource 或消费字段，无法判断 ACK 属于哪个命令或是否已释放资源。
    timing: 独立合同需定义 ACK 最早与最迟合法窗口及其相对接受、释放和消费的顺序；当前 q 与 ACK 的实时组合不能给出完成界或背压保证。
    source: pending-owner-confirmation
    basis: open
    next_action: 两路子目标及父控制器负责人提供同基线的生命周期、身份和消费协议，用真实事件对账单路与广播完成条件后再关闭。
  - id: OPEN-DATA-01
    statement: SRAM 地址单位与合法域、掩码粒度、裁剪位消费者语义、并发读写、实际写提交及读回数据的事务身份与有效窗口尚未确认。
    precondition: 目标按独立合同接受可区分地址、掩码与数据并建立真实存储前态，消费者明确所需全部位宽和返回身份。
    observation: 需要目标写提交或可归因的存储状态变化、读响应身份与数据有效证据。当前叶端只观察适配后的 be/addr/indata/outdata，既无存储状态，也无 valid/tag，不能确认写入、返回或裁剪位语义。
    timing: 读写优先级、提交点、返回延迟、有效窗口与对齐规则由存储和接口合同定义；父端消费时序由 OPEN-ACK-01 承接。
    source: pending-owner-confirmation
    basis: open
    next_action: 存储和接口负责人提供板内位语义、地址/掩码规格、提交与返回关联规则及全部裁剪位的消费者依据，再核对可区分地址、并发和正反提交对照。
  - id: OPEN-RESET-01
    statement: 平台复位释放、在途命令取消或保留、已提交副作用边界、资源和 ACK 清理、恢复及首个有效读回的语义尚未确认。
    precondition: 存在真实已接收或已提交命令时发生平台复位，释放后发出身份可区分的新命令。
    observation: 需要父子控制器的取消/保留、资源释放、提交、返回、消费及恢复后首个有效响应事件。当前叶端命令清零、ACK 降零或回读采零不能辨认事务终态或副作用。
    timing: 复位断言生效、释放窗口、在途状态优先级、恢复开放时间和首个返回关系待平台与接口合同确认。
    source: pending-owner-confirmation
    basis: open
    next_action: 平台与父子接口负责人提供释放、取消、副作用和恢复协议，用复位前后不同事务的真实终态与禁止副作用见证关闭。
  - id: OPEN-X-01
    statement: 四态输入、未知当前值、未知沿前选择和未初始化回读的驱动、传播、采样、比较与诊断规则尚未确认。
    precondition: 使用能保真表示 X/Z 的设施并区分已知输入、未知当前输入和未知历史；同时核对实际构建是否启用初始化相关宏。
    observation: 需要各相关输入、命令/回读历史和多态输出的四态见证与稳定比较规则。当前端口和条件初始化源码不能证明二态运行保留未知信息。
    timing: 初始化、reset 断言/保持/释放及沿前后传播与比较规则待平台和验证合同定义。
    source: pending-owner-confirmation
    basis: open
    next_action: 平台与验证负责人明确四态合同和实际宏配置，提供已知/未知正反对照及诊断规则后关闭。
  - id: OPEN-EXEC-01
    statement: public-9b0eeb0a5 / DefaultConfig 当前基线的受管构建、冒烟、功能测试、稳定全量、完成性比较和覆盖证据均尚未执行；本阶段只形成静态功能理解，不存在当前硬件通过结论。
    precondition: 后续受管阶段按 ucagent-ut.yaml 登记配方构建真实 DUT，接通环境、独立判据、合法激励和结束义务，并为每次执行创建本工作区新结果。
    observation: 需要绑定当前 RTL 哈希与构建身份的原生构建回执、实际 seed、精确 nodeid、独立 expected 比较、真实完成性及当前签名全量覆盖；不得沿用 previous_project 的旧收据或旧包。
    timing: 仅在对应实现、执行与复核阶段取得动态证据；此前保留未运行状态，按阶段门槛记录真实 FAIL、ERROR、XFAIL、SKIP 或 UNCERTAIN。
    source: pending-current-baseline-execution
    basis: open
    next_action: 后续阶段以当前基线执行受管构建、冒烟、定向、稳定全量和覆盖审阅，并分别报告构建、测试、功能判定和覆盖结果。
checkpoints:
- id: CK-INTERFACE
  requirement: P-INTERFACE
  stimulus: 在受管构建导出 L2Slice_2 固定 top 时不传模块参数，并由测试绑定引用父侧和两路全部端口；本阶段只定义结构检查方案，不运行 DUT。
  observation: 读取当前原生构建/导出清单、DUT 类端口和测试绑定，在静态构建后稳定相位核对端口名称、方向、位宽以及是否存在额外参数、双向口或隐藏绑定。
  comparison: 逐项对照 P-INTERFACE 的 15 输入、20 输出和固定宽度，任何缺端口、增端口、重命名、错向或错宽均应报错。完成义务为固定 top、全部 35 端口和零参数面均有唯一清单对照并结清；该结构比较不证明父控制器和子目标的产品协议。
- id: CK-SELECT
  requirement: P-SELECT
  stimulus: 复位释放且所有相关位已知，枚举全部 128 个 7 位数组编码并显式标记边界 0x34、0x35、0x3E、0x3F、0x46、0x47，组合 all/req 与 readen/writeen；先建立空、路 0、路 1、旧
    all 双路历史，再施加命中或未命中沿和沿间输入变化。输入在上升沿前稳定，记录 PRE；沿后稳定记录 POST；另在无上升沿的 MID 窗改变父输入。
  observation: PRE 保存 mbist_array/all/req/writeen/readen 与已知历史，POST 同时读取两路 array、all、writeen、readen（路 0 array 6 位、路 1 array
    7 位）；MID 在无沿时复读以区分实时直通。地址由 CK-PAYLOAD 同拍核对。
  comparison: 用受控输入历史账和 P-SELECT 条款计算候选 activated、更新/保持及两路传播资格，逐字段比较八个输出。正向覆盖全部编码类别、端点、all=1 且 req=0 双路传播和旧选择保持，反向控制检查错误边界、漏采样、旧历史被清、all
    误要求 req、实时直通及错误宽度。完成义务是每个计划 PRE/POST/MID 窗均有唯一匹配、字段比较与负对照结果；路 0 array[6] 裁剪（尤其 all=1 时低 6 位可能与其它编码同形）的消费者语义及产品合法编码仍由 CK-OPEN-CTRL
    承接。
- id: CK-PAYLOAD
  requirement: P-PAYLOAD
  stimulus: 建立已知非零载荷历史，分别改变 read/write 地址（含低 10 位与高 3 位 [12:10]）、be 的 bit 0 与高 7 位、indata 的低 137 位与高 11 位；覆盖 activated=0/1（含
    all=1 且 req=0）、readen/writeen=00/10/01/11、子 ACK 为 00/非零及沿间载荷变化。父载荷在上升沿前稳定，PRE 与 POST 同拍比较，MID 在无沿时单独变化。
  observation: PRE 采集 mbist_be[7:0]、mbist_addr[12:0]、mbist_addr_rd[12:0]、mbist_indata[147:0]；POST 同时读取两路 be、addr、addr_rd、indata
    全位宽，并联合 CK-SELECT 的两个使能确认更新门控；MID 复读确认无实时直通。
  comparison: 由输入四元组历史计算候选值：activated 且任一读写使能时四个字段同沿整体更新，否则保持；路 0 导出 be[7:0]、indata[147:0] 和两个地址 [9:0]，路 1 导出 be[0]、indata[136:0]
    和两个地址 [12:0]；be/indata 不按传播资格清零，仅两地址按本路资格门控。逐字段与独立输入账比较，并以地址互换、截错位、漏更新、错保持及 ACK 阻断更新的负对照要求比较器拒绝。完成义务是全部计划字段、更新/保持窗和负对照均结清；真实存储提交、地址/掩码单位及裁剪位消费者语义仍留
    CK-OPEN-DATA 与 CK-OPEN-CTRL。
- id: CK-ACK
  requirement: P-ACK
  stimulus: 复位释放后建立 sampled req 的 0/1 历史，覆盖 activated=0/1、空选、单路、双路以及 all=1 且 req=0；独立翻转两路子 ACK 的四种组合，并在 MID 无沿时改变 mbist_req
    后再采样撤销，同时保持 q=1、两路 ACK=00 多个观察窗。
  observation: PRE 记录 mbist_req、两路子 ACK 和已知 req 历史；POST 及不跨沿的 MID/ACK 变化稳定后，同时观察两路 req 与父侧 mbist_ack，并保留相位和边沿序号。
  comparison: 以最后非复位上升沿采样的 mbist_req（或异步复位后的 0）为独立输入历史 q：两路 req 均等于 q，mbist_ack 等于 q 与两路实时 ACK 的 OR 之与；检查 q=0 全零（含 all=1、req=0
    时两路可传播但 ACK 仍为 0）、q=1 仅 00 为零、未选路可贡献、MID ACK 实时可见且 req 变化仅下一沿生效。以 AND、按选择门控、实时父 req 门控、ACK 寄存或累积作为负对照。完成义务是每个计划沿/沿间窗的三输出、相位和负对照均匹配并结清；有限观察窗只验证电平，不推导接受、释放、等待界或消费。
- id: CK-RETURN
  requirement: P-RETURN
  stimulus: 先以已知空选或活动沿建立已知回读历史，覆盖旧数组命中路 0、路 1、空选与旧 all；驱动两路不同且非零的数据签名，测试跨路切换、all=1 但旧数组空选、activated=0、MID 沿间子数据变化及同一沿采样新数组。
  observation: PRE 记录 mbist_array/all/req、已知 array 历史以及两路子 outdata（148/137 位）；POST、非活动沿和 MID 读取 mbist_outdata[147:0]，明确区分沿前选择与同沿新命令，并保存完整
    148 位值。
  comparison: 按沿前 array 历史计算候选：路 0 取完整 148 位，路 1 取低 137 位且高 11 位补零，空选取零；activated=0 保持最后已知字，all 不改变回读来源。逐窗比较全部 148 位，并以同沿新数组选路、广播
    OR 两路、非活动误更新、ACK/readen 额外门控和错补零作负对照。完成义务是所有旧选择、跨路、保持及同沿新命令窗均唯一比较且无缺漏；仅证明本地选择与保持，不证明返回有效、身份或父端消费。
- id: CK-RESET
  requirement: P-RESET
  stimulus: 先建立非零两路命令、采样 req 和已知回读字；在非采样相位断言 reset，随后在 reset 保持期间分别跨越 activated=0 与 activated=1 的上升沿，分离 RELEASE 事件，并观察释放后首个及后续活动沿；不以未初始化值作为前置状态。
  observation: 在 ASSERT 前后、ASSERT 稳定窗、每个复位内沿及 RELEASE 后逐次采集两路全部 18 个命令派生输出、mbist_ack 和 mbist_outdata，同时记录 clock/reset/当前输入、沿前历史和事件相位。
  comparison: 按 P-RESET 条款比较：异步断言后九个命令寄存字段及其派生输出与 mbist_ack 归零；断言本身保持已知 mbist_outdata，复位内 activated=0 保持、activated=1 因沿前 array
    已清空而采零；释放不采样命令，释放后首个活动沿仍按旧空数组采零，同时新命令进入历史供后续沿使用。以同步才清命令、直接清 outdata、reset 高禁止回读、释放即采样为负对照。完成义务是每个断言、复位内沿和释放后窗口的 20 个输出及负对照均结清；平台取消与恢复语义不在该叶级比较内。
- id: CK-OPEN-CTRL
  requirement: OPEN-CTRL-01
  stimulus: 取得 public-9b0eeb0a5 / DefaultConfig 同基线父控制器协议、真实父级接线与可追溯发射序列后，再覆盖合法许可、无许可、边界/非法数组或地址编码及撤销窗口的正反对照；当前缺资料时不得伪造刺激。
  observation: 需要父控制器许可、发射和撤销事件，九个命令字段及其真实连接，以及到达 L2Slice_2 的沿前输入；当前只有叶端 RTL 和静态端口，无真实 producer 见证。
  comparison: 依据独立协议判定合法性、字段稳定/保持、非法处置和实际到达路径，比较发射记录与叶端入口并拒绝未发射却被当成合法或错误编码样本。完成义务是真实父级连接、全部命令字段、合法/非法正反对照与发射见证逐项结清；控制器与集成负责人补齐合同和接线后方可关闭。
- id: CK-OPEN-ACK
  requirement: OPEN-ACK-01
  stimulus: 目标与父端生命周期合同确认后，建立单路和广播的真实许可、接受、占用及背压历史，并在合同允许的等待、撤销与释放条件驱动；构造重复、缺失、错身份和晚响应负对照。
  observation: 需要两路子目标真实接受/占用/释放事件、与事务身份关联的 ACK、父控制器消费事件和完整时间顺序；叶端只能观察 req/ack 电平，没有身份、资源或消费字段。
  comparison: 按独立生命周期逐身份核对每路义务、ACK 合法窗口、等待上界、背压、最大在途、广播完成条件和父端消费，拒绝漏响应、重响应、错身份及越界 ACK。完成义务是所有已接受事务逐身份闭合、每路义务与父端消费对账且负对照被拒绝；目标与父控制器负责人补证后关闭。
- id: CK-OPEN-DATA
  requirement: OPEN-DATA-01
  stimulus: 存储与接口负责人提供独立容量、地址单位、掩码粒度、裁剪位消费者语义、并发优先级及提交/返回规则后，建立可区分存储前态，覆盖合法边界地址、掩码、读写组合及错误地址/数据负对照。
  observation: 需要真实目标的地址映射、写提交或可归因存储变化、未写位保留、读返回身份与有效窗口；叶端可观察适配后的字段和 mbist_outdata，但没有存储状态、valid 或 tag。
  comparison: 由独立存储合同计算受影响位、保留位、提交与返回身份、时序和允许取消；逐身份结清写提交、读返回及并发两项义务，拒绝错地址、错掩码、错字/错相位和未提交误报。完成义务是所有已接受访问的提交/返回/取消终态与禁止副作用均闭合；存储与接口负责人补证后关闭。
- id: CK-OPEN-RESET
  requirement: OPEN-RESET-01
  stimulus: 平台和接口合同确认后，在真实已接收、已提交未消费等合法在途状态断言和释放复位，随后用不同身份的新事务恢复，并配对未复位历史和非法晚响应对照。
  observation: 需要平台 reset 断言/释放、在途取消或保留、资源释放、已提交副作用、返回/消费及恢复后首个有效响应身份；叶端仅能观察命令清零和回读历史。
  comparison: 按独立复位优先级、取消/保留合同和许可释放窗逐身份比较合法终态、禁止副作用及恢复首响应，拒绝晚响应、重复释放和错误取消。完成义务是复位前后每个身份的资源、提交、返回、消费与恢复首响应均结清且无禁止副作用；平台与父子接口负责人补真实合同和事件后关闭。
- id: CK-OPEN-X
  requirement: OPEN-X-01
  stimulus: 平台和验证负责人定义四态合同及保真设施后，设置已知值正对照、单个未知当前位、未知沿前数组/req 历史、未初始化回读以及复位/保持历史分别施加 X/Z；同时记录实际构建的初始化宏。
  observation: 需要各相关输入、沿前历史和输出的保真四态值、沿与稳定窗、初始化宏和比较规则；二态输出或条件初始化代码不能替代四态见证。
  comparison: 按独立四态语义比较已知/未知位掩码、传播、采样和保持，拒绝将未知当 0 或用未知历史推出确定值。完成义务是四态合同、实际宏、设施保真和已知/未知正反对照均逐项结清；只有设施保真、宏配置和对照齐备才可关闭。
- id: CK-OPEN-EXEC
  requirement: OPEN-EXEC-01
  stimulus: 后续实现与执行阶段使用登记配方对当前 public-9b0eeb0a5 RTL 做受管构建，执行冒烟、定向、稳定全量和 checker 正反对照，并记录实际 seed；断言编译、formal 与综合如需结论须另行取证。
  observation: 需要绑定当前 RTL 哈希和构建身份的构建回执、签名 full/delta run、精确 nodeid、实际 native seed、比较日志、完成性对账、波形窗口及当前原生/功能覆盖。
  comparison: 按任务与 COVERAGE-POLICY.json 核对真实 DUT、完整选择、独立比较、完成义务、原始覆盖和零点审阅；拒绝空比较、遗漏节点、错 seed、旧收据复用或未运行报 PASS。完成义务是当前基线构建、全部选择节点、完成性、原始覆盖与逐零点审阅均有当前签名证据；保留真实
    FAIL/ERROR/XFAIL/SKIP/UNCERTAIN 和未确认范围，当前阶段不产生动态通过结论。
```


## 功能规格复核记录

- 核对范围：当前 `inputs/rtl/L2Slice_2.sv` 全部 217 个物理行（SHA-256 `ebaba4af45fb99bdfab0a2151765a438d32efdbfc8ab12f5d790c69b53ba918b`）、`UTProject(action="inspect")` 盘点结果、当前设计规格中的 9 个行为族、12 条要求、12 个检查点，以及 35 个导出端口。盘点为 `derive` 且 `documents` 为空，因此没有独立输入文档可做逐物理行映射，不补造 line map，也不产生 `confirmed` 依据。
- 语义核对：逐项复核了活动解码及 0x35..0x46 边界、命令字段在非复位沿的采样/保持、载荷四字段的更新门控及两路位宽适配、`req` 独立采样与两路实时 ACK 汇聚、沿前数组选择回读及路 1 高 11 位补零、高有效异步命令复位与无复位回读历史，以及条件初始化宏的未确认语义。
- 实际修正：在三向核对表中补齐 `OPEN-CTRL-01`、`OPEN-ACK-01`、`OPEN-DATA-01`、`OPEN-RESET-01` 和 `OPEN-EXEC-01` 的字段、承接方和关闭条件；明确 `all=1` 时路 0 数组低 6 位可能与其它 7 位编码同形的观察风险；将 `CK-SELECT` 扩展为枚举全部 128 个数组编码，补充 `CK-PAYLOAD` 地址高位边界和 `CK-ACK` 的 `all=1/req=0` 交叉，并把已过时的“下一阶段”动作改为对应检查点的后续执行动作。
- 关联复核：12 条要求均至少归入一个明确行为族且各有唯一检查点；检查点均指向已声明要求；没有“其他”兜底组。`P-*` 保持 `inferred`，`OPEN-*` 保持 `open`。
- 待确认与边界：六个 OPEN 项仍缺独立产品/平台合同、真实对端事件或当前基线动态证据；本阶段没有运行 DUT、没有构建/测试/覆盖结论，也没有硬件通过声明。