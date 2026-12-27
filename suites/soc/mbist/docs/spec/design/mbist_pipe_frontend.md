
# MbistPipeFrontend 设计规格

## 范围与退出条件

按 `MbistPipeFrontend/README.md` 的 public-9b0eeb0a5 DefaultConfig 验收单一生成 top，指纹见 `results/input_inventory.json`。使用 `ut_project/env/__init__.py` 与 `tests`。输入 `design.md` 的 public-e716c7658 样本只作历史定位，`verification.md` 为草稿，均在本次启动盘点中保持原字节。启动时没有可引用为 `confirmed` 的独立接口或时序合同。

本 DUT 是 MBIST 请求前端：接收上层 8 位阵列号和全局选择，将请求、读写控制、地址、字节使能及数据分发到 15 条后续流水线和 16 个直接 SRAM 端口，并把可观察的响应数据和确认回传上层。当前生成 RTL 建立的行为映射均标为 `inferred`，不能替代设计方合同。

当前缺少独立行为合同。目标为在取得合同后覆盖所有必测行为及边界，具有独立预期、逐拍比较、正反对照和有界收尾，并按任务配置核对功能和原生覆盖。报告可披露 FAIL 或 INCOMPLETE；未确认要求不得写成硬件通过。

## 根据 RTL 建立的候选行为

生成 RTL 将 `0x00..0xF5` 作为阵列命中域，并按阵列号分发到 `toNextPipeline_0..14` 或 `toSRAM_0..15`。阵列号 `0x00..0xE5` 进入后续流水线，`0xE6..0xF5` 进入直接 SRAM。输入到下游的地址、字节使能和数据按端口宽度裁剪；因此需要分别确认上游身份宽度与各消费者合同，不能把现有端口宽度直接当作功能全集。

`mbist_all` 使能所有选择的转发，但 RTL 对流水线与 SRAM 的 `selectedOH`、回读数据及全局确认存在不同门控。`mbist_ack` 由任一后续流水线 `ack` 或上产生，不包含直接 SRAM；`pipelineDataOutReg` 在两个时钟沿关系中读取的是前一拍已寄存阵列选择。上述语义是高风险候选，在独立合同确认前不按“实现如此”判为正确。

## 观察精度与责任边界

| 观察 ID | 字段/行为 | 语义宽度或条件 | 当前导出/消费者可见面 | 判断 | 关闭条件 | 承接与影响 |
|---|---|---|---|---|---|---|
| OBS-ARR | 阵列身份 | 上层 `mbist_array[7:0]` | 下游 `array` 被裁成 1/2/3/4/5/6/8 位之一，且部分值缩放为低位 | 未证明是否保留原值或局部编号 | 设计方给出各下游阵列号编码和宽位解释 | 若消费者需完整身份，本层正确性未建立 |
| OBS-ADDR | 读写地址 | 上游各 `10` 位 | 多数流水线和全部 SRAM 只导出低 8 位；部分流水线导出 9 或 10 位 | 裁剪可能符合分区寻址，但无合同 | 给出各地址空间粒度和截断规则 | 高位地址消费者在本层不可证明 |
| OBS-DATA | 写数据与读数据 | 上游 `192` 位 | 流水线为 38/66/76/112/138 位，SRAM 为 48 或 192 位 | 宽度分层可见，合法性未证明 | 给出各通道数据宽度及高低位布局 | 未证明通道数据不会丢失或错位 |
| OBS-BE | 字节使能 | 上游 `76` 位 | 流水线为 1/2/38/76 位，SRAM 为 8/32 位 | 宽度分层可见，映射未证明 | 给出各通道粒度与字节序 | 掩码解释错误可能造成写入副作用 |
| OBS-ACK | 完成确认 | 15 个流水线 ack 与 16 个 SRAM ack | 顶层仅汇总 15 个流水线 ack，不汇总 SRAM ack | 对直接 SRAM 完成义务存在缺口，待合同确认 | 明确直接 SRAM 请求是否应经顶层 ack 或另一义务完成 | 直接 SRAM 请求可能无法由该端口证明完成 |
| OBS-PIPE-DATA | 流水线回读 | 前一级返回 38..138 位 | 先按上一拍已寄存阵列选择写入 `pipelineDataOutReg`，再与当前直接 SRAM 读数据相或 | 跨拍相位和复位缺省值未确认 | 给出流水线返回延迟、选择和取消规则 | 当前不能判定返回数据属于当前请求 |
| OBS-ALL | 全选行为 | `mbist_all` | 控制项广播；`selectedOH` 与直接读数据仍按单一阵列号门控；流水线回读只取上一拍选择 | 全选是否应汇总全部响应未确认 | 明确 all 的确认、数据合并及互斥规则 | 全选响应与副作用正确性未建立 |

时钟域为单时钟 `clock`；捕获寄存器使用 `posedge reset` 异步清零，除 `pipelineDataOutReg` 外的控制/载荷寄存器均在复位中赋值。上下层握手责任、复位是否同步/异步以及请求在等待 `ack` 时是否必须保持，均未由提供资料确认。

```yaml
kind: design
dut: MbistPipeFrontend
behavior_groups:
  - id: FG-RESET
    behavior: "复位控制状态并约定回读数据的复位终态"
    source: "pending-independent-contract; MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L630-L676"
    responsibility: "本层 MbistPipeFrontend；上游发令器负责不再依赖复位时段的旧状态"
    requirements: [FC-RESET-CONTROL, FC-RESET-RESPONSE]
  - id: FG-SELECT
    behavior: "阵列号合法域、非法输入和全选控制的选择语义"
    source: "pending-independent-contract; MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L403-L495"
    responsibility: "本层 MbistPipeFrontend；阵列号生产合法域和 all 使用策略由上游发令器负责"
    requirements: [FC-ARRAY-ACCEPT, FC-INVALID-ARRAY, FC-ALL-BROADCAST]
  - id: FG-ROUTE
    behavior: "对 15 条流水线和 16 个直接 SRAM 的路由、捕获和字段宽度映射"
    source: "pending-independent-contract; MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L497-L656;L743-L1021"
    responsibility: "本层 MbistPipeFrontend；下游接收容量、阵列编码解释和 SRAM 内部算法由各消费者负责"
    requirements: [FC-PIPELINE-ROUTE, FC-SRAM-ROUTE, FC-ACCESS-CAPTURE, FC-WIDTH-BOUNDARY]
  - id: FG-RESPONSE
    behavior: "流水线与 SRAM 读数据回传、完成确认及响应相位"
    source: "pending-independent-contract; MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L497-L544;L658-L742;L731-L737"
    responsibility: "本层 MbistPipeFrontend；下游必须按合同提供对应响应与确认，上游负责在许可相位采样"
    requirements: [FC-PIPE-RETURN, FC-SRAM-RETURN, FC-ACK-COMPLETION, FC-RESPONSE-PHASE]
  - id: FG-STREAM
    behavior: "背压、连续请求和选择切换期间的保持与无串扰"
    source: "pending-independent-contract; MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L630-L657;L731-L754"
    responsibility: "本层 MbistPipeFrontend；上游请求保持策略和下游背压时序由两侧接口负责"
    requirements: [FC-BACKPRESSURE]
requirements:
  - id: FC-RESET-CONTROL
    statement: "复位有效时清除已捕获的阵列选择、请求、全选、读写控制、字节使能、地址、写数据和读地址状态。"
    precondition: "顶层 reset 有效，独立于此前请求和数据。"
    observation: "复位后各下游 req/re/we/array/addr/addr_rd/wdata/wmask 以及顶层 mbist_ack。"
    timing: "生成 RTL 使用 posedge reset 异步清零；具体采样相位待独立合同确认。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L630-L657"
    basis: inferred
    next_action: "向设计方取得复位类型、有效沿与复位后所有输出的期望合同。"
  - id: FC-RESET-RESPONSE
    statement: "复位期间及复位释放后的首个请求之前，回读数据应具有明确的合法值或无效语义。"
    precondition: "复位可发生于已经存在流水线或在途请求之后。"
    observation: "顶层 mbist_outdata 与 pipelineDataOutReg 对应的跨拍可观察结果。"
    timing: "当前生成 RTL 未将 pipelineDataOutReg 纳入复位；期望相位未确认。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L658-L676"
    basis: open
    next_action: "请设计方确认复位后流水线返回数据必须清零、保持无效还是允许旧值；同时确认取消语义。"
  - id: FC-ARRAY-ACCEPT
    statement: "非全选请求仅对 0x00..0xF5 的阵列号形成激活捕获，并对范围内编号实施分发。"
    precondition: "mbist_all=0 且发起选择请求。"
    observation: "上层 ack、下游各通道 req/array 及直接 SRAM 的 re/we/selectedOH。"
    timing: "当前 RTL 在 mbist_req & arrayHit 的时钟沿捕获选择，reqReg 每拍跟随 mbist_req；独立握手相位待确认。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L403-L486"
    basis: inferred
    next_action: "取得阵列号的生产者合法域、请求保持和接受/完成定义。"
  - id: FC-INVALID-ARRAY
    statement: "对 0xF6..0xFF 非法阵列号，模块应明确拒绝请求或按约定产生无副作用响应，不得误选任一通道。"
    precondition: "mbist_all=0，输入阵列号位于 0xF6..0xFF。"
    observation: "mbist_ack、全部下游 req/re/we、直接 SRAM selectedOH 和是否有后续数据影响。"
    timing: "非法输入及相邻后续合法请求的时钟沿边界。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L486-L495"
    basis: open
    next_action: "设计方确认误选是否合法、非法请求是否应确认以及确认时不得产生哪些副作用。"
  - id: FC-PIPELINE-ROUTE
    statement: "阵列号 0x00..0xE5 按区域分发到 toNextPipeline_0..14，并传递请求、全选、读写、使能、地址和数据字段。"
    precondition: "请求已由合法阵列号激活。"
    observation: "对应流水线端口的 array/all/req/writeen/be/addr/indata/readen/addr_rd，并核对未选中通道无有效读写副作用。"
    timing: "选择在捕获后保持至下一激活事务；逐通道字段宽度和编码以独立合同为准。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L497-L629;L743-L877"
    basis: inferred
    next_action: "取得 15 条流水线的阵列范围、字段幅值和背压/确认合同，确认现有分区与裁剪。"
  - id: FC-SRAM-ROUTE
    statement: "阵列号 0xE6..0xF5 按编号映射到 toSRAM_0..15，并传递地址、写数据、掩码和读写请求。"
    precondition: "请求已由合法阵列号激活。"
    observation: "对应 SRAM 的 addr/addr_rd/wdata/wmask/re/we/array/selectedOH，并核对未选中 SRAM 无副作用。"
    timing: "捕获后的下一拍控制有效；读写是否须互斥、等待确认时是否保持尚未确认。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L497-L544;L878-L1021"
    basis: inferred
    next_action: "取得直接 SRAM 阵列区间、端口宽度、读写许可和响应责任合同。"
  - id: FC-ACCESS-CAPTURE
    statement: "激活请求到来时捕获读写控制和读写载荷；只有读写有效时才更新使能、地址及写数据。"
    precondition: "合法阵列号请求或全选触发激活。"
    observation: "下一拍下游控制及载荷字段，并在无后续激活时核对保持行为。"
    timing: "捕获发生于时钟上升沿；连续事务时字段更新与请求采纳的相对顺序待确认。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L630-L656"
    basis: inferred
    next_action: "设计方确认读写可同时有效、零读零写、背压和连续事务时的载荷保持要求。"
  - id: FC-WIDTH-BOUNDARY
    statement: "按各下游端口已定义宽度转发阵列号、地址、掩码和数据，并对不具备完整位宽的通道保持合同规定的裁剪或编码。"
    precondition: "任一合法流水线或 SRAM 请求。"
    observation: "每个下游端口的字段宽度、高位保留或裁掉后的值，以及未被选中通道的零值/门控。"
    timing: "与请求选择同拍建立的组合字段。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L46-L385;L743-L1021"
    basis: inferred
    next_action: "取得各下游消费者对阵列身份、地址高位、字节序及数据布局的独立约束。"
  - id: FC-ALL-BROADCAST
    statement: "当全局选择有效时，应按规定向全部适用下游广播控制，并明确响应数据、selectedOH 和完成确认是否聚合。"
    precondition: "mbist_all=1，无论 mbist_array 是否为合法单阵列号。"
    observation: "全部流水线与 SRAM 的控制门控、selectedOH、顶层 mbist_outdata 和 mbist_ack。"
    timing: "全局选择与单请求同拍、连续切换和撤除时的时钟沿关系。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L486;L621-L629;L731-L754;L878-L1021"
    basis: open
    next_action: "请设计方给出 all 与 req 的优先级、广播范围、响应合并/确认及与直接 SRAM 的副作用合同。"
  - id: FC-PIPE-RETURN
    statement: "顶层返回数据应来自当前有效流水线请求的对应响应，并与直接 SRAM 返回按约定合并。"
    precondition: "任一流水线读请求获得下游响应。"
    observation: "toNextPipeline_*_outdata、顶层 mbist_outdata 与请求阵列、请求拍和确认拍。"
    timing: "当前 RTL 在激活沿按前一拍阵列选择更新 pipelineDataOutReg；发起、返回和确认的相对延迟待确认。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L658-L676;L738-L742"
    basis: open
    next_action: "取得每条流水线的固定/可变返回延迟、数据宽度、有效条件和同拍多响应合并规则。"
  - id: FC-SRAM-RETURN
    statement: "选中直接 SRAM 的读数据应按阵列映射返回到顶层输出；无关或未选中 SRAM 的数据不得污染结果。"
    precondition: "发往 0xE6..0xF5 的读请求并返回 rdata。"
    observation: "各 toSRAM_*_rdata、顶层 mbist_outdata 与 mbist_all 状态。"
    timing: "直接读取数据与请求、读写信号及 selectedOH 的同拍关系。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L497-L544;L738-L742"
    basis: inferred
    next_action: "设计方确认 SRAM 读延迟、返回有效信号、all 模式合并及 48/192 位数据布局。"
  - id: FC-ACK-COMPLETION
    statement: "每个被接受请求应按约定产生完成确认，且确认必须来自该请求选中的下游，不得由无关通道代替。"
    precondition: "单阵列或全选请求等待下游确认。"
    observation: "被选通道 ack、全部未选通道 ack、mbist_ack 与请求拍/返回拍。"
    timing: "当前 RTL 将任一流水线 ack 与 reqReg 相与，未纳入直接 SRAM ack；期望握手及超时规则未确认。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L731-L737;L884;L893;L902"
    basis: open
    next_action: "取得上游许可、接受与完成定义，以及直接 SRAM 的确认路径和等待上限。"
  - id: FC-BACKPRESSURE
    statement: "请求被接受但尚未完成时，控制、载荷和选择必须保持到约定撤除或完成条件；背压期间不得丢失或串扰。"
    precondition: "下游 ack 连续为低、随后恢复，或连续发起多个请求。"
    observation: "等待窗口内每个下游控制/载荷与最终确认、响应数据。"
    timing: "从激活沿到下游确认、上游撤回请求及下一请求的完整窗口。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L630-L657;L731-L754"
    basis: open
    next_action: "请设计方明确上游是每拍脉冲还是一直保持、等待 ack 时的替换规则以及取消条件。"
  - id: FC-RESPONSE-PHASE
    statement: "顶层返回数据与 mbist_ack 的相对相位必须满足上游采样约定，返回数据不得早于或晚于请求身份对应窗口。"
    precondition: "合法读请求和至少一种背压/连续切换情形。"
    observation: "输入请求、下游 req/ack/outdata、顶层 mbist_ack/mbist_outdata 的逐拍快照。"
    timing: "以时钟上升沿定义请求接受、下游响应、顶层确认和结果采样拍。"
    source: "MbistPipeFrontend/rtl/MbistPipeFrontend.sv#L658-L749"
    basis: open
    next_action: "设计方确认请求接受拍、下游响应拍、顶层 ack 拍以及数据必须有效的采样拍。"
checkpoints:
  - id: CK-RESET-CONTROL
    requirement: FC-RESET-CONTROL
    stimulus: "先捕获一组非零阵列、读写控制、地址、掩码和写数据，再施加独立于时钟沿的 reset；覆盖空闲和在途请求。"
    observation: "reset 有效期间及释放后的时钟沿，采样顶层 mbist_ack 与所有下游 req/re/we/array/addr/addr_rd/wdata/wmask。"
    comparison: "逐拍断言控制寄存器驱动的下游字段进入合同规定的复位值，且无残留读写选通；完成义务是复位取消所有受控请求。该期望待独立复位合同确认。"
  - id: CK-RESET-RESPONSE
    requirement: FC-RESET-RESPONSE
    stimulus: "先令一条流水线返回唯一非零标记并捕获，再撤销下游输入并施加 reset，随后发起新的已知读请求。"
    observation: "在 reset 前、reset 后和新请求的每个时钟沿采样 mbist_outdata 及所选流水线 outdata。"
    comparison: "按确认后的取消合同判断复位期间是否必须清零或无效，并用新请求答案排除旧标记；在合同确认前不判 PASS。"
  - id: CK-ARRAY-ACCEPT
    requirement: FC-ARRAY-ACCEPT
    stimulus: "覆盖合法域边界和每个路由区（00、01、02、04、10、20、24、DE、E6、F4、F5），每笔只选择一个阵列并给出非零控制/载荷。"
    observation: "请求沿及其后保持窗口内，采样全部下游 req/re/we/array/selectedOH 与 mbist_ack。"
    comparison: "由输入阵列号独立计算唯一目标通道和字段裁剪，逐通道比较；完成义务是目标收到一次请求、非目标无读写选通且合法请求最终结清。"
  - id: CK-INVALID-ARRAY
    requirement: FC-INVALID-ARRAY
    stimulus: "mbist_all=0 时依次输入 F6、F7、FE、FF 非法阵列号，并分别令各组下游 ack 为低与高。"
    observation: "请求拍和后续有界窗口内，采样 mbist_ack、所有下游 req/re/we 与 SRAM selectedOH。"
    comparison: "依据独立非法域合同检查拒绝或响应行为且不得误选；当前 RTL 候选不能给出最终预期，合同确认前仅保留诊断结果。"
  - id: CK-PIPELINE-ROUTE
    requirement: FC-PIPELINE-ROUTE
    stimulus: "对 15 个流水线分区各选至少一个端点，另选每个分区中间值，使用可区分的控制位、地址、掩码和写数据。"
    observation: "在激活沿后的有效周期采样目标流水线的 array/all/req/writeen/be/addr/indata/readen/addr_rd，同时检查其余通道。"
    comparison: "从输入事务和独立分区/位宽合同计算目标端口与裁剪值，逐字段比较并确认仅目标有效；未选中通道不得获得读写选通。"
  - id: CK-SRAM-ROUTE
    requirement: FC-SRAM-ROUTE
    stimulus: "分别选择 E6..F5 的 16 个直接 SRAM 阵列及两组 48 位与 192/32 位边界，使用唯一地址、写数据和掩码。"
    observation: "在目标 SRAM 采样 addr/addr_rd/wdata/wmask/re/we/array/selectedOH，并同拍检查其他 SRAM。"
    comparison: "用输入阵列号和独立 SRAM 编码计算唯一目标、位宽裁剪及读写门控，逐通道比较；完成义务是目标副作用恰好一次且非目标无副作用。"
  - id: CK-ACCESS-CAPTURE
    requirement: FC-ACCESS-CAPTURE
    stimulus: "覆盖读、写、同时读写、零读写，连续两拍更换不同合法阵列与载荷，并在无新激活周期保持输入。"
    observation: "在激活沿前和下一沿后采样目标控制与载荷；在静默周期继续采样以检查保持。"
    comparison: "按输入有效事务历史判断捕获拍、更新条件和保持值；目标字段必须与对应输入事务一致且旧载荷不得覆盖无读写事务。"
  - id: CK-WIDTH-BOUNDARY
    requirement: FC-WIDTH-BOUNDARY
    stimulus: "使用高位与低位互异的地址、掩码、数据、阵列号，在每类端口宽度上构造全位模式和边界值。"
    observation: "采样所有导出字段的原始位向量，并同时保留对应输入完整向量。"
    comparison: "依据独立字节序/高位裁剪规则逐位计算期望；若只凭端口宽度推断，该检查仅作诊断，不能关闭消费者高位义务。"
  - id: CK-ALL-BROADCAST
    requirement: FC-ALL-BROADCAST
    stimulus: "分别以合法数、非法数及多个单阵列值配合 mbist_all=1、mbist_req 的 0/1 组合，并令不同下游返回唯一 ack/rdata。"
    observation: "逐拍采样全部下游控制门控、selectedOH、mbist_ack 与 mbist_outdata，覆盖撤销 all 后的首个周期。"
    comparison: "按确认后的广播、优先级、聚合和副作用合同计算响应；当前合同缺失，不能用 RTL 当前掩码结果代替独立预期。"
  - id: CK-PIPE-RETURN
    requirement: FC-PIPE-RETURN
    stimulus: "分别向 15 条流水线发送唯一数据标记，改变返回延迟为 0/1/2 拍，并覆盖未选通道非零返回值和背压。"
    observation: "从请求沿到完成窗口，采样全部 toNextPipeline_*_outdata、ack 与 mbist_outdata。"
    comparison: "仅允许所选请求对应的流水线响应进入结果，按独立延迟和宽度合同计算期望；完成义务是每个标记一次返回且取消后无旧值重现。"
  - id: CK-SRAM-RETURN
    requirement: FC-SRAM-RETURN
    stimulus: "向 16 个直接 SRAM 分别返回唯一标记，并让其余 15 个 SRAM 同时返回不同非零干扰值；覆盖 all=0/1。"
    observation: "在请求和返回窗口采样全部 toSRAM_*_rdata、selectedOH 与 mbist_outdata。"
    comparison: "由选中阵列和独立 SRAM 返回合同计算目标低位/完整位标记，核对未选数据不污染；all 模式合并规则未确认前不判 PASS。"
  - id: CK-ACK-COMPLETION
    requirement: FC-ACK-COMPLETION
    stimulus: "先使全部未选流水线/ SRAM 的 ack 为高且目标 ack 为低，再使目标 ack 为高；分别覆盖直接 SRAM 与流水线请求。"
    observation: "在请求前、激活后和目标确认拍采样所有 ack 输入及 mbist_ack。"
    comparison: "确认只能由当前对应目标及允许/已完成的集合产生，未选 ack 不得提前完成；完成义务还包括目标不返回时在有界窗口报缺确认，但最终判据待握手合同。"
  - id: CK-BACKPRESSURE
    requirement: FC-BACKPRESSURE
    stimulus: "在目标 ack 连续为低的窗口内保持请求，随后尝试切换输入或发起第二阵列，再让 ack 恢复；另测背靠背不同阵列。"
    observation: "从首个激活沿到最终确认和下一请求，逐拍采样目标/非目标控制、载荷、ack 与 mbist_ack。"
    comparison: "由已接受请求队列和接口保持/替换合同逐身份匹配响应与完成，检查无丢失、重复、错配和串扰；未确认替换规则时仅记录可观察行为。"
  - id: CK-RESPONSE-PHASE
    requirement: FC-RESPONSE-PHASE
    stimulus: "对流水线和直接 SRAM 各发送带唯一标记的读请求，在 ack 延迟 0/1/2 拍、持续多拍及背靠背切换条件下重复。"
    observation: "以统一时钟沿逐拍记录输入请求、下游 req/ack/outdata、顶层 mbist_ack 与 mbist_outdata。"
    comparison: "按独立采样合同确定首个有效确认拍，并在该拍及允许保持拍比较对应标记；完成义务是每笔请求在同一身份窗口内完成且无额外确认。合同未确认时不得判 PASS。"
```

## 待确认资料与下一步

需要从设计 owner 获取与 public-9b0eeb0a5 DefaultConfig 对应的独立合同，至少覆盖：各下游通道的阵列范围与字段宽度、地址/掩码/数据字节布局、`mbist_req/all/ack` 握手和最大等待、读写互斥、非法阵列号、复位类型与在途取消、流水线/SRAM 读取延迟、同拍多响应及全选聚合。取得后重新盘点资料并回补 `confirmed` 来源，再细化行为组、功能点和检查点。
