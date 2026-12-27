
# l2_slice1_pipeline 设计规格

## 本次范围与输入身份

本工程验证的 DUT 为 `mbist/l2_slice1_pipeline`，导出 top 为 `L2Slice_1`，工程测试键为
`l2_slice1_pipeline`。基线来自 `baseline.json`：香山公开主线 commit
`9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，配置 `DefaultConfig`，本轮唯一 RTL 输入为
`inputs/rtl/L2Slice_1.sv`，SHA-256 为
`b82e85c467beb3a1f12731ed3f63220c12813683204025f6b4448998d86661cd`。文件头标明由
CIRCT `firtool-1.162.0-param` 生成，模块没有 Verilog 参数列表，共 35 个端口，其中 15 个输入、
20 个输出。实际输入盘点、工程入口和核对结果保存在
`ut_project/results/input_inventory.json`。

受管构建配方来自 `ucagent-ut.yaml`：源文件仅 `inputs/rtl/L2Slice_1.sv`，top 为
`L2Slice_1`，无额外 filelist、RTL 宏、include 目录、参数覆盖或 timing 开关，`jobs=2`，
`build_timeout=14400`。`ut_project/workspace.json` 登记 bench 为 `.`、环境入口为
`env/__init__.py`、测试目录为 `tests`，设计规格和验证规格分别位于
`docs/spec/design/l2_slice1_pipeline.md` 与 `docs/spec/verification/l2_slice1_pipeline.md`；
`toffee.toml` 保持 `dut_package = "dut"`，pytest 入口为 `ut_project/tests`。

本轮资料模式为 `derive`。`inputs/rtl/L2Slice_1.sv` 及其端口只能支持候选行为表征，不能单独成为
独立正确性证明。当前没有随启动输入交付独立的 MBIST 接口、父层接线、目标阵列或消费者合同，
因此所有由 RTL 推导的局部行为在后续阶段保持 `inferred`；缺少独立依据的合法域、成交、提交、
消费、复位首求值和四态规则保持 `open`，不得提升为 `confirmed`。

## 历史交付与真实变更边界

`previous_project/` 是只读的原交付副本，不属于本轮验证源码或证据目录。`baseline.json`
记录 `prior_task=task-000006`、`prior_verdict=INCOMPLETE`。旧设计的输入身份与当前不同：
旧设计规格记录的是另一主线 commit、旧 RTL SHA-256
`8e809458e0939d116e8815c3feead9d07a745deb7fde305fd19f840098a73353` 和 CIRCT
1.149.0，而当前输入为上述 `b82e...` 哈希和 CIRCT 1.162.0。两者虽都为 217 个物理行且端口形状
一致，仍存在真实生成字节差异，不能把旧构建、旧 run、旧覆盖或旧 PASS 收据移植为本基线证据。

后续若复用旧规格、事务、环境、模型、查检器、覆盖定义和测试，必须先按当前 RTL 做逐节点映射与
语义复核，并针对新基线重新受管构建、执行和签名。旧交付中的 46 条 PASS 只记录原基线的历史结论，
不能覆盖 `prior_verdict=INCOMPLETE`，也不能关闭旧规格中的开放项、真实 FAIL 或未确认范围。当前阶段
只登记复用边界，不提前复制用例或宣称节点已通过。

## DUT 责任边界

`L2Slice_1` 是 L2 slice 内 MBIST 控制路径的流水线切点。它接收上游 MBIST 命令、地址和载荷，
经一次上升沿采样后向两路下游切点输出控制及载荷，组合汇聚两路 ACK，并在被激活的上升沿按已采样
阵列选择捕获一路回读数据。时钟和复位由父层驱动。上游控制器负责命令编码、许可、保持和消费；
两路下游 `Directory_1` / `DataStorage_1` 负责目标接受、阵列读写、提交与 ACK 产生；上层负责端到端
返回配对、等待界限及反馈闭环。上述层次分配来自历史设计旁证，当前独立实现资料未随输入交付，故仍
是 `inferred` 范围说明，不是已签认的外部合同。

本轮范围覆盖 leaf-level 切点的完整受管构建、冒烟、定向、稳定全量、功能与原生覆盖审查和证据交付。
本层可以检查端口可见的采样、保持、按域展开、位宽映射、ACK 组合门控、旧域回读选择、复位清除与恢复
关系。真实上游生产许可、目标阵列副作用、提交、响应有效/身份、消费者领取、父层反馈闭环、生产复位
拓扑及系统级 X/Z 行为不由本叶块单独证明；若没有独立输入和观察路径，这些范围必须继续披露为未证明项。

## 接口与局部时序候选

端口均为无符号，地址单位、对齐和有效阵列深度尚待上下游合同确认。以 `n-` 表示上升沿前的稳定输入
和已建立状态，以 `n+` 表示该沿寄存更新及组合传播稳定后的窗口。

| 接口 | 端口与位宽 | 本层候选责任与观察点 |
| --- | --- | --- |
| 时钟与复位 | `clock`、`reset` 各 1 位 | `reset` 高有效并异步清除控制和载荷寄存状态；回读寄存器位于独立时钟过程，不在异步复位分支内。 |
| 上游命令 | `mbist_array[5:0]`、`mbist_all`、`mbist_req`、`mbist_writeen`、`mbist_readen`、`mbist_be[7:0]`、`mbist_addr[12:0]`、`mbist_addr_rd[12:0]`、`mbist_indata[147:0]` | `all | (req & 命中域)` 决定激活；命中域为 `0x23..0x34`。控制只在激活沿更新，`mbist_req` 每沿独立采样，载荷只在激活且任一读写使能时整组更新。 |
| 路 0 下游 | 输出 `array[5:0]`、`all/req/writeen/readen`、`be[7:0]`、`addr[9:0]`、`addr_rd[9:0]`、`indata[147:0]`；输入 `ack`、`outdata[147:0]` | 旧选择属于 `0x23..0x2C` 或全选时展开；地址输出低 10 位。`req`、`be` 与 `indata` 不随展开资格门控，地址和控制按实现门控。 |
| 路 1 下游 | 输出 `array[5:0]`、`all/req/writeen/readen`、`be`、`addr[12:0]`、`addr_rd[12:0]`、`indata[136:0]`；输入 `ack`、`outdata[136:0]` | 旧选择属于 `0x2D..0x34` 或全选时展开；字节使能取输入位 0，写数据取低 137 位，两个地址保留 13 位。未展开路仍输出 `req`、`be` 和写数据切片。 |
| 上游返回 | `mbist_ack`、`mbist_outdata[147:0]` | `mbist_ack = reqReg & (ack0 | ack1)` 为组合电平；回读在激活沿按沿前阵列选择旧路数据，路 1 占低 137 位且高 11 位补零，路 0 取完整 148 位；未激活沿保持。 |

RTL 中 `arrayReg`、`allReg`、`wenReg`、`renReg` 在激活沿采样，`reqReg` 不要求激活即每沿采样；
`beReg`、`addrReg`、`addr_rdReg`、`dataInReg` 仅在激活且发生读或写时更新。`allReg` 参与两路控制
展开，但回读选择仅使用旧 `arrayReg`，不会因旧 `allReg` 同时或合两路数据。上述内容是对当前 RTL 的
候选说明，后续提交的独立 oracle 必须由输入历史和事务状态独立计算 expected，不能读取 DUT 内部寄存器或
照抄输出作为答案。

## 主要验证风险

1. **域选择与全选优先级。** 必须区分 `mbist_all`、当前 `mbist_req`、已采样 `reqReg`、旧 `allReg`
   和旧 `arrayReg`：正向展开使用新采样值，ACK 与回读使用不同历史相位。边界码 `0x22`/`0x35`、两域
   端点、全选低请求及全选撤销都可能暴露错误。
2. **字段更新资格与保持。** 控制更新与载荷更新条件不同，读/写使能只影响载荷捕获，不阻止命中命令更新
   选择控制；`reqReg` 又独立于激活更新。需分别验证激活、未激活、双使能低、纯沿间输入变化和连续捕获。
3. **位宽裁剪和未门控字段。** 路 0 地址只导出低 10 位；路 1 `be` 只导出位 0、写数据只导出低 137 位；
   未展开路仍可见 `req`、`be`、写数据。应使用单字段差分和定向取值检出漏采、错接与意外清零，但裁剪
   是否符合真实消费者语义仍缺独立合同。
4. **回读相位、零扩展和保持。** 激活沿的 `mbist_outdata` 来自沿前旧阵列域；重选后的第一次回读仍取
   旧路，下一次激活才使用新域。非激活沿和无时钟稳定窗必须保持；路 1 高 11 位补零不能与有效数据零
   或未选中空域零混同。
5. **ACK 语义与闭环。** 上游 ACK 是已采样请求与当前两路 ACK 的逻辑或，不是目标完成或事务领取事件。
   必须覆盖采样请求和反馈的四种组合，并保留双 ACK 的组合结果；真实接受、提交、脉宽、返回有效和
   消费缺少端口，不得把 ACK 高当成完成计数。
6. **复位与未初始化状态。** 异步复位清除控制、请求和采样载荷，但回读寄存器依赖时钟过程，且
   自动初始化受宏保护。必须区分错相复位清零、已知回读保持/激活沿写零及释放后恢复；生产首求值、
   高复位与时钟重合、同步释放、取消边界和四态规则仍为开放项。
7. **基线变化与历史证据失配。** 当前 RTL 字节与 `previous_project` 对应的旧哈希不同。任何历史模型、
   通道映射、覆盖点或期望若未按当前 217 行 RTL 重新复核，不得复用为本轮信用；当前工作区也不得沿用
   旧构建包或旧运行收据。

## 合法输入域与候选前提

`ut_project/results/input_inventory.json` 的 `documents` 为空。当前没有随启动输入交付独立的 MBIST
接口合同、上游命令编码规则、父层接线或两路消费者语义。因此下文的局部行为均由当前 RTL 推导，
全部保持 `inferred`；生产合法输入域和端到端结果保持 `open`。

阶段内可核对的候选前态是：所有驱动值位于物理端口位宽内，采样沿前稳定，并且通过先前的驱动历史
建立选择、载荷与已知回读。此域只用于切点电平表征，不能据此宣称 `0x23..0x34` 之外、低请求全选、
双读写使能、未展开路 ACK 或双 ACK 是生产控制器可以发出的合法组合。每个要求都在观察指标中显式
区分可比较的出端位和被截断或根本未导出的语义；不得把现有端口当成需求本身。

## 观察精度与未证明义务

| 观察 ID | 字段与行为 | 内部语义宽度 | 观察端口 | 消费者需要与当前判断 | 关闭条件 | 承接与影响 |
| --- | --- | --- | --- | --- | --- | --- |
| OBS-ADDR-01 | `mbist_addr`、`mbist_addr_rd` | 输入与采样寄存器均为 13 位 | 路 0 仅导出 `[9:0]`，路 1 导出 13 位 | Directory_1 是否需要高 3 位未提供，保持 open | 取得 Directory_1 当前配置的地址范围、单位和消费者合同 | Directory_1；不能声称路 0 高位语义已证明，关联 OPEN-SPEC-01、OPEN-PROTO-01 |
| OBS-BE-01 | `mbist_be` | 采样寄存器为 8 位 | 路 0 导出 8 位，路 1 仅导出 `beReg[0]` | DataStorage_1 的掩码粒度和高 7 位用途未知，保持 open | 取得 DataStorage_1 的掩码布局和实际读用位置 | DataStorage_1；仅低位门控可作局部比较，关联 OPEN-SPEC-01、OPEN-OBS-01 |
| OBS-DATA-01 | `mbist_indata` | 采样寄存器为 148 位 | 路 0 导出 148 位，路 1 导出 `[136:0]` | DataStorage_1 的数据布局和高 11 位需求未知，保持 open | 取得 DataStorage_1 数据布局与位宽合同 | DataStorage_1；裁剪映射不等于已证明消费者正确，关联 OPEN-SPEC-01、OPEN-OBS-01 |
| OBS-RETURN-01 | 回读数据选择与零扩展 | 路 0 为 148 位，路 1 为 137 位，上游为 148 位 | `mbist_outdata[147:0]` | 可比较数值与路 1 高 11 位补零，但没有有效、事务身份或消费标志 | 取得目标返回有效/身份和上游消费合同及观察路径 | Directory_1、DataStorage_1、上游控制器；零值不能单独区分空域、有效零和已消费，关联 OPEN-PROTO-01、OPEN-OBS-01 |
| OBS-ACK-01 | 请求、目标 ACK 与上游 ACK | 内部仅保存 `reqReg`，两路 ACK 组合汇聚 | 两路 `req` 与 `mbist_ack` | 端口没有 ready、接受、提交、超时或消费事件 | 取得对端接受/提交/ACK 合法窗口及父层反馈合同 | 控制器、两目标、父层；当前只能证明电平关系，关联 OPEN-PROTO-01、OPEN-LOOP-01 |
| OBS-RESET-01 | 上电、初态、复位重合与四态 | RTL 含异步正向复位、独立时钟回读过程和受宏保护的初始化 | 已知值切点电平 | 初始回读、高复位首求值、释放取消/保留和 X/Z 规则未知 | 取得集成复位/隔离拓扑、启动合同和四态采样规则 | 父层、控制器及系统验证；已知历史下的错相观察不能关闭启动或四态缺口，关联 OPEN-RESET-01、OPEN-XSTATE-01 |

## 覆盖与退出约定

覆盖目标严格遵循 `COVERAGE-POLICY.json`，不得降目标、删分箱、缩小交叉、扩大豁免或以 DUT 输出
自证。原生覆盖要求为 line 99%、branch 99%、toggle 90%；最终原始行覆盖率还必须严格大于 60%，这是
额外最低门槛，不能替代或解释为放宽 99/99/90。每个正权重功能覆盖 group、point 和 cross 维持默认
100% 目标。未覆盖项必须区分缺独立要求、缺场景、缺观察、真实失败和有独立依据的不适用。

本轮任务要求完整复验并交付，不以部分结果或历史结论替代。各阶段应分别记录输入盘点、构建、冒烟、
定向、稳定全量、功能比较、完成义务、签名收据和同轮原生/功能覆盖；发现设施错误先修复，合法输入下
的真实设计 FAIL 必须保留并按同轮波形或等效证据归因。证据至少绑定当前 RTL、构建身份、实际种子、
精确测试选择与 nodeid、比较记录、结束义务和覆盖原件。

报告交付与硬件验收分别判定。`FAIL`、`ERROR`、`XFAIL`、`SKIP`、`UNCERTAIN`、`INCOMPLETE`、未确认
要求和未证明范围必须原样披露，不能因工作流结束而改写成 PASS。仅当全部必验且已确认的要求由真实 DUT
在合法激励下到达并按独立 oracle 比较完成、功能覆盖达标、原生 line/branch/toggle 达到 99/99/90 且
原始行覆盖率严格大于 60%、无未解决的必验缺口或有效设计失败时，才可宣称本 DUT 硬件验收通过。若外部
合同或观察路径仍缺失，可以在完整审计后交付明确披露边界的 `INCOMPLETE` 报告，但该交付不等于硬件通过，
也不自动免除本任务规定的验证和覆盖门槛。

```yaml
kind: design
dut: l2_slice1_pipeline
behavior_groups:
  - id: G-SELECT
    behavior: 候选激活条件、控制字段边沿捕获、按旧状态展开及未激活保持
    source: inputs/rtl/L2Slice_1.sv#L84-L110
    responsibility: 本层只采样入口并在两路下游呈现切点字段；控制器生产许可、命令编码和真实发射历史尚未签认。
    requirements: [P-SELECT, OPEN-SPEC-01, OPEN-PROTO-01]
  - id: G-PAYLOAD
    behavior: 激活且至少一个读写使能时整组捕获载荷，并按两路实际端口裁剪和呈现
    source: inputs/rtl/L2Slice_1.sv#L131-L136
    responsibility: 本层负责载荷捕获、保持和位片连接；地址单位、掩码布局、数据布局及消费者所需精度由上下游合同承接。
    requirements: [P-PAYLOAD, OPEN-SPEC-01, OPEN-PROTO-01, OPEN-OBS-01]
  - id: G-ACK
    behavior: 每沿独立采样请求并在两路广播，上游 ACK 为采样请求与当前两路 ACK 的组合门控
    source: inputs/rtl/L2Slice_1.sv#L123-L137
    responsibility: 本层只负责切点电平关系；目标接受、ACK 脉宽、提交、请求消费和父层反馈时序尚未签认。
    requirements: [P-ACK, OPEN-PROTO-01, OPEN-LOOP-01, OPEN-OBS-01]
  - id: G-RETURN
    behavior: 激活沿按沿前旧阵列选择捕获一路回读，未激活沿保持，路 1 结果高位补零
    source: inputs/rtl/L2Slice_1.sv#L139-L144
    responsibility: 本层负责历史选择、数值组合和保持；返回有效、事务身份、响应配对与消费由对端和上游合同承接。
    requirements: [P-RETURN, OPEN-PROTO-01, OPEN-OBS-01, OPEN-XSTATE-01]
  - id: G-RESET
    behavior: 高有效异步复位清除正向控制、请求和载荷状态，回读处于独立时钟过程
    source: inputs/rtl/L2Slice_1.sv#L111-L144
    responsibility: 本层可核对已知历史下的错相复位和释放；生产上电、高复位首求值、重合相位、取消与恢复消费尚未签认。
    requirements: [P-RESET, OPEN-RESET-01, OPEN-XSTATE-01, OPEN-PROTO-01, OPEN-OBS-01]
  - id: G-INTEGRATION
    behavior: 生产发射、两目标接受与阵列副作用、返回有效/消费及真实父层反馈闭环
    source: pending-owner-confirmation
    responsibility: 当前输入闭包只含叶块且没有独立文档；控制器、Directory_1、DataStorage_1、父层和系统验证角色必须提供合同与可区分观察。
    requirements: [OPEN-SPEC-01, OPEN-PROTO-01, OPEN-LOOP-01, OPEN-OBS-01, OPEN-RESET-01, OPEN-XSTATE-01]
  - id: G-EVIDENCE
    behavior: 当前基线的受管构建、独立判据、真实执行、功能覆盖和原生覆盖取证
    source: COVERAGE-POLICY.json#L1-L16
    responsibility: 后续验证阶段负责；当前功能规格分析阶段只建立功能理解与检查方案，不声称任何动态比较或覆盖已经完成。
    requirements: [OPEN-VERIFY-01]
requirements:
  - id: P-SELECT
    statement: >
      候选激活条件为当前 mbist_all 为高，或当前 mbist_req 为高且 mbist_array 位于 0x23 到 0x34
      的闭区间。reset 为低时，命中或全选的上升沿捕获 array、all、writeen、readen，即使两个读写
      使能均为低；未激活沿保持这四项控制。采样 array 位于 0x23 到 0x2C 或采样 all 为高时路 0
      展开，采样 array 位于 0x2D 到 0x34 或采样 all 为高时路 1 展开。未展开路的 array、all、
      writeen、readen 输出为零；采样 all 为高时两路都展开并保留采样 array 的六位值，即使该值在
      0x23 到 0x34 之外。mbist_req 独立按 P-ACK 更新，不由上述展开资格门控。本层没有 ready、
      valid 或接受握手。
    precondition: >
      所有入口为物理位宽内的已知值，采样沿前稳定，reset 为低，且存在已知控制前史。域外码、
      低请求全选、双使能低以及未展开路呈现均只作为叶级候选探针域，不宣称生产可达。
    observation: >
      在同一稳定窗比较两路 toNextPipeline_{0,1}_array/all/writeen/readen。沿间输入变化时这些
      出端不得穿透；请求由 P-ACK 单独观察，回读由 P-RETURN 单独观察。
    timing: >
      激活判断使用上升沿前入口；控制寄存器、组合展开和组合保持在该沿后稳定窗观察。异步复位
      对控制的作用按 P-RESET。
    source: inputs/rtl/L2Slice_1.sv#L84-L110
    basis: inferred
    next_action: >
      后续阶段按当前 RTL 建立 0x22、0x23、0x2C、0x2D、0x34、0x35、低请求全选、双使能低和沿间
      保持的独立比较。由控制器和两路目标负责人确认生产编码、许可、对齐与发射历史，关闭
      OPEN-SPEC-01 和 OPEN-PROTO-01。
  - id: P-PAYLOAD
    statement: >
      复位为低且当前激活条件成立、同时 mbist_readen 或 mbist_writeen 至少一项为高时，一个上升沿
      整组更新采样 be、addr、indata 与 addr_rd；读独开、写独开和双使能都捕获整组。激活但双使能
      均低，或入口未激活时，整组载荷保持。展开时路 0 的 addr 与 addr_rd 各导出采样值低 10 位，
      路 1 各导出完整 13 位；未展开路两个地址各输出零。无论是否展开，路 0 的 be 与 indata 分别
      输出完整 8 位和 148 位，路 1 分别输出 be 位 0 和 indata 低 137 位。
    precondition: >
      所有入口为物理位宽内的已知值并在采样沿前稳定，reset 为低，且存在可辨识的旧载荷和展开
      历史。双使能及被裁剪高位可作为局部候选探针，但其生产合法性尚未确认。
    observation: >
      同窗比较两路 be、addr、indata、addr_rd，并结合 P-SELECT 核对展开资格。路 0 的地址位
      [12:10]、路 1 的 be 位 [7:1] 和 indata 位 [147:137] 没有对应输出位，不能由现有端口观察。
    timing: >
      载荷只由上升沿前入口和使能决定，沿后稳定窗观察，沿间输入变化不得直接穿透；复位作用按
      P-RESET。
    source: inputs/rtl/L2Slice_1.sv#L131-L136
    basis: inferred
    next_action: >
      后续阶段分别核对读独开、写独开、双使能、激活双低、未激活和连续单字段变化。由
      Directory_1 与 DataStorage_1 负责人确认地址范围、字节掩码、写数据布局与所需精度，关闭
      OPEN-SPEC-01、OPEN-PROTO-01 和 OPEN-OBS-01。
  - id: P-ACK
    statement: >
      每个非复位上升沿独立把 mbist_req 采样到 reqReg，不要求 activated、阵列命中、all 或读写
      使能成立。两路 toNextPipeline_0_req 与 toNextPipeline_1_req 都输出同一 reqReg，不受展开
      门控。mbist_ack 等于 reqReg 与当前 toNextPipeline_0_ack、toNextPipeline_1_ack 逻辑或结果的
      组合与，因而实时反馈变化可在无时钟沿时改变上游 ACK，但原始 mbist_req 沿间变化必须先经
      上升沿采样才能影响该门控。ACK 不是本层可证明的目标接受或提交事件。
    precondition: >
      reset 为低，入口和反馈为物理位宽内的已知值。观察组合 ACK 时两路反馈和请求处于稳定窗；
      ACK 脉宽、接受、提交和反馈时序由外部合同定义。
    observation: >
      记录沿前原始请求、最近采样请求、两路实时 ACK、两路 req 与 mbist_ack；对所有反馈向量和
      请求门控值比较组合关系，并确认纯反馈变化不更新其它寄存状态。
    timing: >
      req 的更新沿为上升沿后的稳定窗；mbist_ack 使用当前已驱动 ACK 组合求值。异步复位清零
      reqReg 后 ACK 为零，具体见 P-RESET。
    source: inputs/rtl/L2Slice_1.sv#L123-L137
    basis: inferred
    next_action: >
      后续阶段覆盖两种采样请求和四种 ACK 组合、单路高交换、原始请求沿间变化及全选使能对照。
      由控制器、两目标和父层负责人确认 ACK 合法窗口、目标成交及反馈拓扑，关闭 OPEN-PROTO-01、
      OPEN-LOOP-01 和 OPEN-OBS-01。
  - id: P-RETURN
    statement: >
      每个上升沿若当前入口满足激活条件，则回读寄存器用该沿前已建立的 arrayReg 选择旧域数据：
      旧阵列位于 0x23 到 0x2C 时取路 0 的完整 148 位；位于 0x2D 到 0x34 时取路 1 的 137 位并在
      高 11 位补零；旧阵列不在这些区间时写入零。即使同一沿捕获新的 array，回读仍使用旧
      arrayReg。入口未激活时回读寄存器保持。mbist_outdata 直接呈现该寄存器，目标数据沿间变化
      不穿透。
    precondition: >
      入口与反馈数据为物理位宽内的已知值，采样沿前稳定，且先前的选择历史与回读寄存器值已经
      由输入侧历史建立。未知初态不属于已知值比较窗口。
    observation: >
      沿前记录当前激活条件、旧选择历史和两路 outdata；沿后同窗记录 148 位 mbist_outdata 与两路
      新正向字段。保持检查必须引用先前已建立且匹配的回读值。
    timing: >
      仅上升沿且沿前 activated 为真时更新；更新使用沿前 arrayReg，未激活沿保持。该过程没有
      asynchronous reset 分支，与 P-RESET 及 OPEN-RESET-01 交叉。
    source: inputs/rtl/L2Slice_1.sv#L139-L144
    basis: inferred
    next_action: >
      后续阶段覆盖两域双向切换、下一次激活、旧全选历史、空域保持/写零、选中端数据零、未激活
      保持及沿间数据变化。由上下游确认返回有效、身份、空值语义及消费条件，关闭 OPEN-PROTO-01、
      OPEN-OBS-01 和 OPEN-XSTATE-01。
  - id: P-RESET
    statement: >
      reset 为高时，arrayReg、reqReg、allReg、wenReg、beReg、addrReg、dataInReg、renReg 与
      addrRdReg 经异步复位清除，稳定组合结果使相关正向输出、两路 req、mbist_ack 和未展开地址等
      随控制清零。pipelineDataOutReg 不在该异步复位列表中：仅断言 reset 时保持既有回读；若
      reset 为高期间出现上升沿且入口 activated 为真，因正向选择状态已清零，回读更新为零；若
      不激活则继续保持。reset 释放本身不产生上升沿数据更新，首个非复位上升沿再按当前入口采样。
    precondition: >
      先通过已知输入历史建立可辨识的正向状态和回读值，再在远离上升沿处改变 reset，或分别建立
      高复位期间的非零回读与激活清零前史。首求值、重合边沿和异步四态不在已知值候选域内。
    observation: >
      比较复位断言前后、reset 稳定高时的未激活和激活上升沿、释放间隙以及释放后未激活/激活沿
      的两路全部正向字段、mbist_ack 与 148 位 mbist_outdata。
    timing: >
      正向寄存器异步清零，在断言后的组合稳定窗可见；回读只在时钟上升沿按 P-RETURN 更新。释放
      后状态保持到首个上升沿。
    source: inputs/rtl/L2Slice_1.sv#L111-L144
    basis: inferred
    next_action: >
      后续阶段核对错相断言、保持、复位高激活写零、释放间隙和双前史恢复。由复位、集成及控制器
      负责人提供生产上电、首求值、重合、取消/保留与恢复消费合同，关闭 OPEN-RESET-01、
      OPEN-XSTATE-01、OPEN-PROTO-01 和 OPEN-OBS-01。
  - id: OPEN-SPEC-01
    statement: 当前 DefaultConfig 的独立功能要求、生产输入合法域以及两路消费者所需字段精度尚未签认。
    precondition: 以当前控制器、父层接线和 Directory_1、DataStorage_1 的使用条件为范围。
    observation: 现有 RTL 只能支持候选切点关系；独立 expected、生产可达性和裁剪后的语义适用性需要外部依据。
    timing: 上游编码/许可的适用窗口和对端采样条件尚未由合同定义。
    source: pending-owner-confirmation
    basis: open
    next_action: 由 MBIST 设计、控制器和两路消费者负责人提供当前 mainline/DefaultConfig 的接口合同、合法发射历史、地址单位及字段精度，再复核候选要求。
  - id: OPEN-PROTO-01
    statement: 目标接受、阵列读写提交、ACK 合法来源与脉宽、返回有效/身份、消费、等待界限及同拍读写规则尚未确定。
    precondition: 需要当前配置的生产命令、目标接受历史、响应或同拍双使能等外部合法条件。
    observation: 当前只导出切点请求、ACK 和数值回读，没有接受、提交、响应身份、有效或消费标记。
    timing: 接受沿、ACK 窗口、等待上限、读写碰撞顺序及可消费相位尚无独立合同。
    source: pending-owner-confirmation
    basis: open
    next_action: 由控制器、Directory_1、DataStorage_1 和上游消费者提供协议合同及可区分的对端事件，再建立端到端比较。
  - id: OPEN-LOOP-01
    statement: 父层请求、ACK 与数据反馈拓扑、组合环路、竞争和闭环收敛规则尚未复核。
    precondition: 使用当前基线的真实父层接线、对端时序和实际反馈驱动关系。
    observation: 叶级只能观察独立驱动下的电平；闭环需要同时追踪父层反馈来源、对端状态和上游观察。
    timing: 组合传播、竞争窗口和闭环收敛界限尚无集成约束。
    source: pending-owner-confirmation
    basis: open
    next_action: 由父层集成和时序负责人提供当前配置的连接、约束及对端时序，并给出闭环竞争与收敛证据。
  - id: OPEN-OBS-01
    statement: 目标内部状态、阵列副作用、响应身份/有效及上游消费缺少独立观察，空域零和有效数据零共享数值编码。
    precondition: 需要在对端合同定义的操作和消费历史内建立可区分的真实事务。
    observation: 当前公开端口只给命令和数值电平，不提供内部目标状态、提交、响应身份或消费标志。
    timing: 对端操作生效相位及响应与消费的对应窗口尚待协议定义。
    source: pending-owner-confirmation
    basis: open
    next_action: 由两目标和上游消费者提供对端源码或协议与观察路径，以配对证据区分空域、有效零、提交和消费。
  - id: OPEN-RESET-01
    statement: 生产上电和隔离复位拓扑、高复位首求值、初始回读、复位与时钟重合、同步释放、取消/保留边界及恢复消费尚未确定。
    precondition: 覆盖真实启动和带在途历史的复位；首求值与释放条件必须由当前集成合同指定。
    observation: 错相且有已知历史时可以核对切点，但生产初态、重合行为和首个可消费结果需要父层与对端观察。
    timing: 首求值、断言与时钟重合、同步释放和恢复后的首个可消费事件尚无约束。
    source: pending-owner-confirmation
    basis: open
    next_action: 由复位、系统集成和控制器负责人提供上电/复位/隔离拓扑及取消/恢复合同，并取得带前史的集成验证证据。
  - id: OPEN-XSTATE-01
    statement: X/Z 输入、未知初态或回读前史的传播、采样与系统判定规则尚未确认。
    precondition: 使用支持四态的环境，并按外部签认规则施加未知输入、初态或重合窗口。
    observation: 当前已知值切点电平不能决定四态传播、未知回读的可见性或系统判定。
    timing: 未知值允许出现的时段、解除条件及四态采样窗口尚未约束。
    source: pending-owner-confirmation
    basis: open
    next_action: 由接口和四态验证负责人签认四态前提与采样规则，并提供可审计的未知前史仿真或等效证据。
  - id: OPEN-VERIFY-01
    statement: 当前 9b0eeb0a5 基线的受管构建、冒烟、独立比较、定向、稳定全量和功能/原生覆盖审计尚待后续阶段完成。
    precondition: 后续授权阶段使用当前 RTL、受管构建配方、已登记环境和具有独立来源的合法前提。
    observation: 需要当前原生构建回执、精确 nodeid、原始结果、比较记录、完成义务及同轮签名覆盖。
    timing: 构建、冒烟、功能执行和覆盖复核分别取证，并遵守 COVERAGE-POLICY.json 的 99/99/90 与原始行覆盖率严格大于 60% 门槛。
    source: COVERAGE-POLICY.json#L1-L16
    basis: open
    next_action: 后续阶段按现有工程配方完成新基线的受管构建、冒烟、定向、稳定全量和证据审查；不得沿用旧收据或旧包。
checkpoints:
  - id: CK-STABLE
    requirement: P-SELECT
    stimulus: >
      独立驱动 15 个输入、反馈和 clock/reset，限定物理端口位宽内的已知值；采样附近保持稳定，
      复位变化错开上升沿。先由输入历史建立选择、载荷和已知回读前史。
    observation: >
      保存真实沿前输入、驱动记录、实际上升沿/复位转变和沿后或沿间稳定窗的全部相关输出。
    comparison: >
      按端口方向和位宽核对驱动与相位，确认前史可用且答案在读取对应 DUT 输出之前由输入历史产生；
      缺少合法前史时不得作保持预期。
    completion: >
      每个计划窗口都有明确相位、驱动、前史、实际观察和比较记录；不满足的窗口保持未完成。
  - id: CK-SELECT
    requirement: P-SELECT
    stimulus: >
      reset=0。单选分别覆盖 0x23、0x28、0x2C、0x2D、0x30、0x34，以不同读写使能区分输入；
      全选以 req 低覆盖两域代表码及 0x35。另在已知旧使能高时施加双使能低的激活沿，并在无沿
      窗口改变入口控制。
    observation: >
      沿前记录 array、all、req、writeen、readen 与旧输出；沿后或沿间稳定窗比较两路
      array、all、writeen、readen，req 由 CK-REQ 单独比较。
    comparison: >
      使用沿前激活条件和输入历史预测捕获结果，再按采样域或全选展开。单选只展开对应路；全选
      两路均展开并保留采样阵列号；未展开路四个控制字段为零；双使能低仍更新控制；沿间输入无
      穿透。
    completion: >
      六组域样例、三类全选、双使能低更新和沿间保持均取得同轮比较；拒绝端点和内点错分、请求
      误门控、无使能阻止控制以及未展开残留。
  - id: CK-MISS
    requirement: P-SELECT
    stimulus: >
      reset=0。在已知空域、旧单选及旧全选历史上，分别施加 all=0 且 req=1、array=0x22 或 0x35；
      另在已命中当前阵列时施加 all=0、req=0。改动入口使能、载荷和两路返回数据。
    observation: >
      对连续沿前/沿后稳定窗记录两路全部正向字段、mbist_ack、mbist_outdata、原始入口及反馈，
      并保存此前控制和回读的建立事件。
    comparison: >
      未激活沿保持控制与载荷；旧全选即使请求低也继续展开；已知空域经复位建立后的正向字段在
      未新捕获时保持零；新请求仍由 CK-REQ 独立判断；不得错误写入域外阵列或清掉旧选择。
    completion: >
      两侧域外码与空域、旧单选、旧全选三类历史的交叉都取得有界比较；空缺状态不得假定。
  - id: CK-PAYLOAD
    requirement: P-PAYLOAD
    stimulus: >
      reset=0、双 ACK 低。全选下分别施加读独开、写独开、双使能，并为每类整组改变地址、be、
      addr_rd 与 indata；在单写下按每个字段独立翻转。保持组分别使用激活且双使能低、未激活且
      使能高，并在沿间只改变载荷。
    observation: >
      沿前读取完整 mbist_be、addr、indata、addr_rd、激活条件和使能；沿后及沿间稳定窗比较两路
      实际 be、addr、indata、addr_rd、读写使能和展开控制。
    comparison: >
      从输入历史推导整组更新或保持，再将完整值投影到两路实际端口。读独开、写独开、双使能都
      捕获整组；双使能低或未激活时载荷保持；不得依赖 ACK、只更新读写一侧或产生沿间穿透。
    completion: >
      三类更新、两类保持与沿间对照逐字段完成；单写连续捕获按每次仅改变一个字段核销，任何字段
      串扰或缺少沿均保留失败或未完成。
  - id: CK-WIDTH
    requirement: P-PAYLOAD
    stimulus: >
      以已知全选激活和有使能边沿捕获载荷，分别只改变 addr、addr_rd、be、indata 的低位与被裁剪
      高位；使用不同写/读地址并加入双地址交换的可区分值。再以无使能激活沿分别单选两域并保持载荷。
    observation: >
      沿前取完整输入，沿后同时观察两路 array、all、req、writeen、readen、be、addr、indata、
      readen 和 addr_rd，并保存两路展开资格。
    comparison: >
      路 0 展开地址取各自低 10 位，路 1 展开地址取完整 13 位，未展开路地址为零；路 0 的
      be/indata 为完整 8/148 位，路 1 为位 0/低 137 位。改变被裁剪位时，窄侧可见位保持且宽侧
      相关可见位变化；低位和地址交换作为敏感度对照。
    completion: >
      四类字段变化、两个单选方向、未展开地址零及未展开 be/indata 仍可见均完成比较。消费者
      是否需要缺省位保持 open，由 CK-OPEN-SPEC、CK-OPEN-PROTO、CK-OPEN-OBS 承接。
  - id: CK-REQ
    requirement: P-ACK
    stimulus: >
      非复位沿在命中、域外未命中、低请求全选及不同使能历史上采样 req，使其由 0 到 1 和由 1 到
      0；保持至少一路实时 ACK 高，在沿间改变原始请求，并在下一沿保持新值。
    observation: >
      沿前记录原始 mbist_req 与最近采样值；沿后及各沿间稳定窗观察两路 req、mbist_ack 和两路
      实时 ACK。
    comparison: >
      两路 req 等于输入历史中最近非复位上升沿的 mbist_req，不受激活、域、全选、使能或 ACK
      门控；仅改变原始请求而不跨沿时，两路 req 与 ACK 门控不得改变。
    completion: >
      请求升降、域外高请求、全选低请求和各使能对照都记录两路 req；组合 ACK 另由 CK-ACK 核销。
  - id: CK-ACK
    requirement: P-ACK
    stimulus: >
      reset=0，先建立单选和采样请求。令采样请求分别为 0 和 1，沿间独立驱动 ACK 向量 00、01、
      10、11；请求为高时让单高反馈分别经 11 和 00 换路。保持反馈高时在沿间撤原始请求并跨沿。
      再建立高请求全选，对照双使能低与双使能高以及单路 ACK。
    observation: >
      每个组合稳定窗记录两路 ACK、两路 req、上游 mbist_ack、原始请求和前控制/回读快照。
    comparison: >
      以最近采样请求门控当前两路 ACK 的 OR。采样请求为低时四种向量均为零；为高时为
      0、1、1、1。全选或使能不得屏蔽 ACK，原始请求不得组合穿透，单路 ACK 必须有效，且纯反馈
      变化不得更新其它寄存输出。
    completion: >
      两种采样请求下的八种稳定组合、两种换路中间窗、撤请求前后及全选使能对照均完成；真实
      接受、脉宽、超时和闭环保留给 CK-OPEN-PROTO、CK-OPEN-LOOP、CK-OPEN-OBS。
  - id: CK-RETURN
    requirement: P-RETURN
    stimulus: >
      reset=0，先建立旧域，再用 0x2C 与 0x2D 双向切换并改变两路 outdata；为路 0 设置非零高
      11 位，为路 1 设置可区分的低 137 位。分别加入当前全选低请求、旧全选历史、双使能双 ACK
      低、高 ACK 未激活和沿间数据变化。
    observation: >
      沿前记录激活条件、旧 array 历史和两路 outdata；沿后同窗记录两路正向输出、mbist_ack 与
      完整 148 位 mbist_outdata，并记录沿间稳定窗。
    comparison: >
      激活时按沿前旧 array 取一路：路 0 保留 148 位，路 1 保留低 137 位且高 11 位为零，旧域
      不在有效区间时写零；新正向选择可在同沿更新，但首次回读不得使用新域。未激活时保持，
      全选不得把两路数据按位 OR，目标数据沿间变化不得穿透。
    completion: >
      双向切换、后续激活、两种全选历史、双低激活、高 ACK 未激活及沿间对照全部完成；保持必须
      引用已建立回读。
  - id: CK-EMPTY
    requirement: P-RETURN
    stimulus: >
      先建立旧命中域，再以 all=1、req=0、array=0x35 激活并捕获已知非零回读；令两路返回非零且
      双 ACK 低，先撤全选保持低请求，再重新全选激活。另在已知旧命中域给选中端零、另一端非零
      并激活。
    observation: >
      保存沿前旧域、激活历史和两路返回，沿后比较两路正向与 148 位 mbist_outdata。
    comparison: >
      已知空域未激活时保持非零；已知空域激活时写零，即使两路返回非零；旧域命中且选中数据为
      零时也得到零，未选路不参与。数值零不能单独证明空域、有效或已消费。
    completion: >
      空域保持、空域写零和选中数据零分别拥有沿前证据与输入侧比较；前两类转交 CK-COVER-EMPTY。
  - id: CK-COVER-EMPTY
    requirement: P-RETURN
    stimulus: >
      执行 CK-EMPTY 中已知空域下的未激活保持和激活写零两类。
    observation: >
      保留沿前旧域与激活条件、沿后回读及 CK-EMPTY 的匹配比较记录。
    comparison: >
      仅在比较成功后分别记录空域保持和空域写零；命中域数据零或未知前史零不进入空域分箱。
    completion: >
      两类事件都有真实驱动、边沿、输出比较和采样见证；覆盖采样由后续阶段实现。
  - id: CK-RESET
    requirement: P-RESET
    stimulus: >
      用至少两个激活沿建立可辨识正向状态和非零回读。以全选、请求、双使能和目标 ACK 高使两路
      字段非零，在无上升沿处断言 reset 并保持 ACK 高；随后在 reset 稳定高时分别施加双使能低
      的未激活沿和 all=1 的激活沿。
    observation: >
      断言前后、高复位未激活沿和高复位激活沿均读取两路全部正向输出、mbist_ack 与
      mbist_outdata，并保存 clock/reset、原始激活条件、ACK 和非零反馈数据。
    comparison: >
      异步断言后无需上升沿即可见正向控制、请求、载荷相关输出与 ACK 清零，已建立回读保持；
      高复位未激活沿保持回读；高复位激活沿因旧选择已清而把回读写零，且正向/ACK 保持复位值。
    completion: >
      三个稳定窗都与断言前快照、驱动历史和输入侧预期一致；启动、重合沿、四态和消费另由开放项承接。
  - id: CK-RECOVERY
    requirement: P-RESET
    stimulus: >
      分别从高复位期间保持非零回读和已由激活沿写零两条历史在无上升沿处释放。释放间隙将原始
      请求、全选及至少一路目标 ACK 置高；随后施加未激活沿、带载荷的首次命中激活沿，以及带
      不同反馈数据的下一激活沿。
    observation: >
      比较释放前后无边沿稳定窗、释放后未激活沿、首次激活沿和后续激活沿的两路完整正向、ACK
      与 148 位回读。
    comparison: >
      释放本身不清除或更新旧值；未激活沿保持；首次激活按旧空域写零并建立新正向选择；下一
      激活才读取新域数据。请求和 ACK 由当时采样请求及实时反馈重新决定。
    completion: >
      两种高复位前史在释放窗、未激活沿和两次激活均对账；恢复消费仍由 CK-OPEN-RESET 检查。
  - id: CK-OPEN-SPEC
    requirement: OPEN-SPEC-01
    stimulus: 取得当前配置的生产输入规则和独立 expected 后重审叶级样例与系统合法域。
    observation: 核对控制器命令编码、许可窗口、地址单位和两目标所需字段精度。
    comparison: 待 MBIST 设计及接口负责人签认独立依据，再与五条 inferred 局部关系逐项核对。
    completion: 交付已签认的独立要求、生产发射/许可历史、消费者精度，并关闭相应规格缺口。
  - id: CK-OPEN-PROTO
    requirement: OPEN-PROTO-01
    stimulus: 取得对端合同后施加可区分的命令、等待、双使能、目标动作和返回历史。
    observation: 需要目标接受、阵列提交、ACK 脉宽、返回有效/身份与上游消费事件。
    comparison: 待控制器与两目标给出合法窗口及配对规则，再比较真实成交、顺序和完成。
    completion: 交付接受沿、提交/返回/消费配对、合法 ACK 窗口、等待界限及同拍碰撞规则和对应证据。
  - id: CK-OPEN-LOOP
    requirement: OPEN-LOOP-01
    stimulus: 取得父层反馈拓扑、对端时序与约束后复现真实闭环。
    observation: 需要真实 req/ACK/数据反馈路径、时序和竞争窗口证据。
    comparison: 待父层和时序负责人签认约束与收敛标准后取得集成复核。
    completion: 交付当前父层绑定、实际反馈路径、时序约束以及闭环竞争和收敛证据。
  - id: CK-OPEN-OBS
    requirement: OPEN-OBS-01
    stimulus: 按对端合同配对目标操作、空域返回、有效数据零和上游消费。
    observation: 需要内部目标状态、提交、返回有效/身份和消费者实际读用标志。
    comparison: 待对端及消费者提供独立可区分证据，再区分空域零、有效零、提交和消费。
    completion: 交付阵列状态/提交与返回身份/有效/消费的对应观察和比较。
  - id: CK-OPEN-RESET
    requirement: OPEN-RESET-01
    stimulus: 按集成合同构造上电、高复位首求值、重合边沿及在途恢复。
    observation: 需要复位源、同步释放、隔离时序、初始回读以及首个消费、取消或保留事件。
    comparison: 待系统集成、复位和控制器负责人签认规则并取得带前史的集成证据。
    completion: 交付生产上电与隔离复位拓扑、首求值和重合规则、释放/恢复消费合同及正负对照。
  - id: CK-OPEN-XSTATE
    requirement: OPEN-XSTATE-01
    stimulus: 取得四态约束后覆盖合法 X/Z 输入、未知初态/回读前史和解除窗口。
    observation: 需要四态环境以及可审计的未知输入、状态、输出和实际对端判定。
    comparison: 待接口和四态验证负责人签认采样规约并取得对应验证工件。
    completion: 签认未知值允许范围与解除规则，并交付可核查的四态传播证据。
  - id: CK-OPEN-VERIFY
    requirement: OPEN-VERIFY-01
    stimulus: 后续阶段按当前基线执行受管构建、冒烟、定向和稳定全量。
    observation: 需要当前构建与运行回执、精确 nodeid、独立 expected、实际比较、完成义务及同轮覆盖。
    comparison: 按原 Checker 核对真实结果并保留任何 FAIL、ERROR、SKIP、UNCERTAIN、XFAIL 或 INCOMPLETE。
    completion: 交付新基线的原生收据、功能与原生覆盖审计和真实结果归因，不以旧结果替代。
```

以上行为分组、要求、观察精度和检查点构成本阶段的功能规格合同。它们不表示构建、动态比较、
功能覆盖或原生覆盖已经完成；所有局部要求的依据仍为 `inferred`，七项外部或执行要求仍为 `open`。
