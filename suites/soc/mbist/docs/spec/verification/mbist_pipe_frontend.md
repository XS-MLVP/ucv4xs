
# MbistPipeFrontend 验证规格

## 行为划分与合法域

本次范围覆盖设计规格的 5 个功能组、14 个功能点。由于启动资料没有发布独立行为合同，所有场景的 oracle 都是“端口路由映射与安全不变量”的候选预期，执行结果只能作为 characterization 和问题发现证据，不能单独宣布硬件符合设计合同。

上游只通过顶层 `mbist_array/all/req/*` 发送事务；本层在时钟沿捕获选择与控制，并按阵列区间驱动 15 条流水线和 16 个直接 SRAM。上游阵列号生产策略与 SRAM 内部算法不由本 DUT 证明。我们使用分区边界、每类端口一个代表值、高位/低位互异数据以及关键时序交叉；不穷举 246 个合法阵列号的笛卡尔积，因为同一分区内由相同的选择、宽度和门控规则支配。

| 行为族 × 结果域 | 合法路由 | 非法/边界选择 | 复位与取消 | 响应/确认归属 |
|---|---|---|---|---|
| 复位 | — | — | `planned`：M-RESET-CTRL、M-RESET-RETURN | — |
| 选择与全选 | `planned`：M-ARRAY-LEGAL | `planned`：M-ARRAY-INVALID | — | `gap`：M-ALL-RETURN |
| 路由与捕获 | `planned`：M-PIPE-ROUTE-EDGE、M-PIPE-ROUTE-INNER、M-SRAM-ROUTE-48、M-SRAM-ROUTE-192、M-WIDTH-SLICE、M-ACCESS-RW | `planned`：M-ACCESS-HOLD | — | — |
| 响应与完成 | `planned`：M-PIPE-RETURN、M-SRAM-RETURN | — | — | `planned`：M-ACK-UNSEL、M-RESPONSE-PAIR；`gap`：M-ACK-SRAM、M-RESPONSE-CONTRACT |
| 背压与连续事务 | `planned`：M-BACKPRESSURE-HOLD | `gap`：M-BACKPRESSURE-REPLACE | — | — |

## 独立预期与完成义务

路由/裁剪的候选 oracle 以显式 `MBIST_ARRAY_MAP` 数据表定义，不从运行时 DUT 属性生成；复位与握手 oracle 使用事务历史和端口安全不变量。测试端会另用错误阵列号、错误切片和错误确认通道自检 checker，确保比较器能拒绝错值。由于该 oracle 仍缺少独立合同确认，任何 `ut_check` 通过只表示本次输入与候选预期一致。

每个场景均以真实顶层引脚开始，在固定上升沿观察下游或顶层输出。完成条件是：所有声明事务被发布、目标端点被采样、非目标无副作用、所有在途身份已结清，并在有限窗口内确认无额外响应。遇到首个真实失败后保留失败，不跳过后续未执行样本的覆盖义务。

```yaml
kind: verification
dut: MbistPipeFrontend
behavior_matrix:
  - id: M-RESET-CTRL
    scenario: SC-RESET-CONTROL
    checkpoint: CK-RESET-CONTROL
    outcome: "复位清除顶层确认与所有下游请求/读写选通"
    status: planned
  - id: M-RESET-RETURN
    scenario: SC-RESET-RETURN
    checkpoint: CK-RESET-RESPONSE
    outcome: "复位后旧流水线响应不得冒充新请求答案"
    status: planned
  - id: M-ARRAY-LEGAL
    scenario: SC-ARRAY-ACCEPT
    checkpoint: CK-ARRAY-ACCEPT
    outcome: "合法边界阵列号只选择对应端点"
    status: planned
  - id: M-ARRAY-INVALID
    scenario: SC-INVALID-ARRAY
    checkpoint: CK-INVALID-ARRAY
    outcome: "非法阵列号不产生目标读写副作用或完成确认"
    status: planned
  - id: M-PIPE-ROUTE-EDGE
    scenario: SC-PIPE-ROUTE
    checkpoint: CK-PIPELINE-ROUTE
    outcome: "15 个流水线分区的端点映射与字段转发正确"
    status: planned
  - id: M-PIPE-ROUTE-INNER
    scenario: SC-PIPE-ROUTE
    checkpoint: CK-PIPELINE-ROUTE
    outcome: "15 个流水线分区内代表值保持相同路由且不串扰"
    status: planned
  - id: M-SRAM-ROUTE-48
    scenario: SC-SRAM-ROUTE
    checkpoint: CK-SRAM-ROUTE
    outcome: "E6 至 F3 的 48 位 SRAM 路由和低宽度字段正确"
    status: planned
  - id: M-SRAM-ROUTE-192
    scenario: SC-SRAM-ROUTE
    checkpoint: CK-SRAM-ROUTE
    outcome: "F4 至 F5 的 192 位数据与 32 位掩码路由正确"
    status: planned
  - id: M-ACCESS-RW
    scenario: SC-ACCESS-CAPTURE
    checkpoint: CK-ACCESS-CAPTURE
    outcome: "读、写和同时读写事件在激活沿按输入捕获"
    status: planned
  - id: M-ACCESS-HOLD
    scenario: SC-ACCESS-CAPTURE
    checkpoint: CK-ACCESS-CAPTURE
    outcome: "无读写载荷更新时不覆盖已捕获地址、掩码和数据"
    status: planned
  - id: M-WIDTH-SLICE
    scenario: SC-WIDTH-BOUNDARY
    checkpoint: CK-WIDTH-BOUNDARY
    outcome: "地址、阵列、掩码和数据的导出切片保持显式映射"
    status: planned
  - id: M-ALL-BCAST
    scenario: SC-ALL-BROADCAST
    checkpoint: CK-ALL-BROADCAST
    outcome: "all 有效时为全部适用端点广播同一读写控制"
    status: planned
  - id: M-ALL-RETURN
    scenario: SC-ALL-RETURN-DEFERRED
    checkpoint: CK-ALL-BROADCAST
    outcome: "all 模式多响应聚合语义未确认"
    status: gap
    reason: "没有独立合同规定 all 模式 Confirm 条件、数据合并和 selectedOH 编码；需设计方提供接口合同后补判据。"
  - id: M-PIPE-RETURN
    scenario: SC-PIPE-RETURN
    checkpoint: CK-PIPE-RETURN
    outcome: "流水线读响应的身份、值和有效拍属于对应请求"
    status: planned
  - id: M-SRAM-RETURN
    scenario: SC-SRAM-RETURN
    checkpoint: CK-SRAM-RETURN
    outcome: "直接 SRAM 选中读数据回传且未选数据不污染"
    status: planned
  - id: M-ACK-UNSEL
    scenario: SC-ACK-COMPLETION
    checkpoint: CK-ACK-COMPLETION
    outcome: "未选流水线 ack 不得提前完成当前请求"
    status: planned
  - id: M-ACK-SRAM
    scenario: SC-ACK-SRAM-DEFERRED
    checkpoint: CK-ACK-COMPLETION
    outcome: "直接 SRAM 请求的完成确认路径未确认"
    status: gap
    reason: "端口包含十六个 toSRAM ack，但顶层 mbist_ack 只汇总流水线 ack；需确认直接 SRAM 是否必须经顶层 ack。"
  - id: M-BACKPRESSURE-HOLD
    scenario: SC-BACKPRESSURE
    checkpoint: CK-BACKPRESSURE
    outcome: "等待 ack 时保持已请求控制与载荷"
    status: planned
  - id: M-BACKPRESSURE-REPLACE
    scenario: SC-BACKPRESSURE-REPLACE-DEFERRED
    checkpoint: CK-BACKPRESSURE
    outcome: "等待期间发起第二请求是否允许替换未确认"
    status: gap
    reason: "缺少上游请求保持、接受和取消合同；合同确认前不把替换视为合法功能。"
  - id: M-RESPONSE-PAIR
    scenario: SC-RESPONSE-PHASE
    checkpoint: CK-RESPONSE-PHASE
    outcome: "每笔背靠背读请求的 ack 与返回数据身份配对"
    status: planned
  - id: M-RESPONSE-CONTRACT
    scenario: SC-RESPONSE-CONTRACT-DEFERRED
    checkpoint: CK-RESPONSE-PHASE
    outcome: "顶层 ack、回读数据与下游有效拍的精确定义未确认"
    status: gap
    reason: "流水线返回延迟和 ack/outdata 采样相位没有独立合同；需取得时序波形或文字合同后固化 oracle。"
scenarios:
  - id: SC-RESET-CONTROL
    requirement: FC-RESET-CONTROL
    stimulus: "先向合法阵列 00 发送非零读请求并捕获控制，再在下游 ack 为低时将 reset 置高跨越至少一个未对齐时钟沿，保持输入为非零值。"
    expected: "reset 有效后 mbist_ack 与所有下游 req/re/we 为 0，候选复位状态清除已捕获选择与载荷；禁止残留读写选通。"
    oracle: "设计规格 FC-RESET-CONTROL 及输入事务历史的复位安全预期；候选来自 RTL，待独立合同确认。"
    completion: "观测到 reset 期间和释放后的首个沿均无残留请求/读写，并核对无下游副作用。"
    status: active
  - id: SC-RESET-RETURN
    requirement: FC-RESET-RESPONSE
    stimulus: "先让流经阵列 00 的下游返回唯一非零标记并使其被前端捕获，撤销下游标记后施加 reset，再向阵列 02 发送新标记读请求。"
    expected: "复位取消旧请求；旧标记不得在新请求确认窗口冒充新结果，复位后输出满足合同确认的无效/清零语义。"
    oracle: "旧请求输入历史与禁止旧值重现安全不变量；复位终态仍为 open。"
    completion: "完整记录 reset 前、reset 中、释放后和新请求窗口，确认新标记返回且旧标记不再被接受。"
    status: active
  - id: SC-ARRAY-ACCEPT
    requirement: FC-ARRAY-ACCEPT
    stimulus: "在 mbist_all=0 下依次向 00、01、02、04、10、20、24、DE、E6、F4、F5 发送单拍合法请求，控制位和数据均非零。"
    expected: "每个合法编号只激活唯一对应流水线或 SRAM，目标请求与读写字段正确，未选端点无读写选通。"
    oracle: "显式端口路由表与输入阵列号；表来自提交规格的候选映射，待合同确认。"
    completion: "所有样本均完成目标观察、非目标检查与有界无额外响应核对。"
    status: active
  - id: SC-INVALID-ARRAY
    requirement: FC-INVALID-ARRAY
    stimulus: "在 mbist_all=0 、读写使能为 1 下依次输入 F6、F7、FE、FF，令任一流水线 ack=1 后再令全部 ack=0。"
    expected: "非法阵列号不得选择任何合法端点、产生下游读写副作用或由无关 ack 形成顶层完成；合法响应策略待合同确认。"
    oracle: "合法域边界与禁止误选安全不变量；非法请求是否报错仍在 open 项。"
    completion: "四笔非法输入均在有界窗口核对全部下游写入/读取和 mbist_ack；任何误选或虚假完成保留为失败。"
    status: active
  - id: SC-PIPE-ROUTE
    requirement: FC-PIPELINE-ROUTE
    stimulus: "对流水线 0 至 14 每个分区各选首值、次界代表或末值，使用彼此不同的 10 位地址、76 位掩码和 192 位数据发送写请求。"
    expected: "按阵列分区仅目标 toNextPipeline 的 req/writeen/readen/array/all/be/addr/indata/addr_rd 有效且等于输入对应位切片。"
    oracle: "显式 MBIST_ARRAY_MAP 与位切片表；这是候选 characterization，待独立合同确认。"
    completion: "覆盖 15 条流水线的端点与区内代表，逐通道比较所有字段并确认非目标无读写。"
    status: active
  - id: SC-SRAM-ROUTE
    requirement: FC-SRAM-ROUTE
    stimulus: "向 E6 至 F5 的十六个阵列逐笔发送写请求，F4/F5 使用 192 位全位模式，其余使用 48 位和 8 位模式，并置不同 addr_rd。"
    expected: "恰好目标 toSRAM 的 re/we/addr/addr_rd/wdata/wmask/array 与输入对应，未选 SRAM 无读写选通，selectedOH 按候选选择规则。"
    oracle: "显式 E6 至 F5 到 SRAM 0 至 15 的端口映射与宽度表；待合同确认。"
    completion: "十六个 SRAM 均被选中并完成字段比较，非目标副作用为零。"
    status: active
  - id: SC-ACCESS-CAPTURE
    requirement: FC-ACCESS-CAPTURE
    stimulus: "向固定合法阵列依次发送读、写、同时读写、零读写四类事务，每拍更换全异载荷；随后保持无读写激活两拍。"
    expected: "激活沿捕获读写位；仅读写有效的事务更新 be/addr/indata/addr_rd，零读写激活不覆盖既有载荷。"
    oracle: "输入事务序列和捕获条件的安全历史，值由输入向量独立切片。"
    completion: "四类事件及静默保持均逐拍观察，最后一个载荷与历史之一致。"
    status: active
  - id: SC-WIDTH-BOUNDARY
    requirement: FC-WIDTH-BOUNDARY
    stimulus: "选择覆盖 1/2/38/76 位流水线和 8/32 位 SRAM 掩码的代表端点，输入高位与低位互异的阵列、地址、数据和掩码全模式。"
    expected: "每个下游字段等于输入的合同规定位切片；较高输入位只在不具备端口的通道被裁剪，并在裁剪前完成高位/低位区分。"
    oracle: "显式位切片表；仅能证明候选切片一致，消费者高位需求仍待确认。"
    completion: "逐端口保存完整输入与实测掩码/数据/地址，对所有列出的切片逐位比较。"
    status: active
  - id: SC-ALL-BROADCAST
    requirement: FC-ALL-BROADCAST
    stimulus: "在 reset 后分别以 mbist_all=1、req=0/1、readen/writeen 四种组合及合法阵列 E6 驱动，随后撤销 all 并保持 req=0。"
    expected: "按候选控制规则所有适用流水线与 SRAM 接收广播读写；撤销后不再有由 all 产生的选通。响应聚合与完成规则未确认。"
    oracle: "广播端口列表和输入控制历史；聚合语义无独立 oracle。"
    completion: "观察并记录全部 31 个下游端点在四种控制组合及撤销后的门控；仅对候选广播控制执行比较。"
    status: active
  - id: SC-PIPE-RETURN
    requirement: FC-PIPE-RETURN
    stimulus: "先向流水线 0 发送读并返回唯一标记，再切换向流水线 2 读，分别以同拍、下一拍和两拍后返回且令未选流水线同时给出干扰值。"
    expected: "每笔顶层读结果的非零身份必须来自该笔所选流水线；未选流水线和非当前请求不得污染当前确认窗口。"
    oracle: "请求身份历史、唯一标记和延迟检查不变量；精确允许延迟仍待合同确认。"
    completion: "每个所选标记最多按允许窗口出现一次，未选干扰不进入结果，所有请求在有限窗口结清。"
    status: active
  - id: SC-SRAM-RETURN
    requirement: FC-SRAM-RETURN
    stimulus: "依次读取 48 位类 SRAM 0、192 位 SRAM 14 及末端点，选中 rdata 给唯一标记，同时其余十五个 rdata 给不同非零干扰。"
    expected: "mbist_outdata 只包含选中 SRAM 的对应低 48 位或完整 192 位标记，未选 SRAM 的干扰位不出现。"
    oracle: "输入阵列号、显式 SRAM 映射及唯一数据标记；读取有效相位待合同确认。"
    completion: "每个代表端点取得一次正确返回并在后续静默拍确认无串扰。"
    status: active
  - id: SC-ACK-COMPLETION
    requirement: FC-ACK-COMPLETION
    stimulus: "请求流水线 0 并令未选流水线 2 的 ack=1、目标 ack=0；随后目标 ack=1。再请求直接 SRAM 0 并分别驱动 SRAM/流水线 ack。"
    expected: "未选流水线 ack 不得独立形成当前请求的 mbist_ack；目标 ack 出现时完成，直接 SRAM 是否要求顶层 ack 保持待确认。"
    oracle: "当前请求身份与选中集合的确认不变量；直接 SRAM 顶层完成路径无独立合同。"
    completion: "两个请求均检查所有 ack 输入与 mbist_ack 的逐拍关系，并记录直接 SRAM 可观察终态。"
    status: active
  - id: SC-BACKPRESSURE
    requirement: FC-BACKPRESSURE
    stimulus: "向流水线 10 写请求并保持所有 ack=0 三拍，期间保持控制/载荷不变；令目标 ack=1 一拍后撤销 req。另在背压期间更换第二阵列载荷。"
    expected: "保持请求的两个等待周期中目标 req 与载荷稳定且 mbist_ack=0，恢复 ack 后完成一次；替换行为仅记录，合同确认前不判 PASS。"
    oracle: "输入保持历史和安全不变量；未确认期间的替换规则为开放域。"
    completion: "有界窗口内观察一次目标完成、无重复确认，并对所有未选端点的读写副作用做逐拍核对。"
    status: active
  - id: SC-RESPONSE-PHASE
    requirement: FC-RESPONSE-PHASE
    stimulus: "连续向流水线 0 与 1 发送不同标记读请求，并在目标 ack 延迟 0、1、2 拍条件下返回各自唯一数据，冻结所有相关顶层/下游信号快照。"
    expected: "每个 mbist_ack 拍上的 mbist_outdata 只对应同一身份请求；允许的 ack 数据精确相位和 old response 持有规则未确认。"
    oracle: "请求-响应身份配对不变量和唯一标记；具体采样合同缺失。"
    completion: "两组延迟下记录完整逐拍窗口；若完成拍找不到对应标记或出现错配则保留失败，精确相位仍保留 gap。"
    status: active
  - id: SC-ALL-RETURN-DEFERRED
    requirement: FC-ALL-BROADCAST
    stimulus: "mbist_all=1 时向全部 SRAM 返回不同标记，并驱动不同流水线 ack。"
    expected: "等待独立合同确认 all 模式响应合并、确认与 selectedOH 语义。"
    oracle: "M-ALL-RETURN 尚无 contract oracle。"
    completion: "取得合同后定义 expected 并补定向实验；当前不声称通过。"
    status: deferred
    reason: "没有合同规定 all 模式聚合与完成；需设计方提供接口时序。"
  - id: SC-ACK-SRAM-DEFERRED
    requirement: FC-ACK-COMPLETION
    stimulus: "选择 E6..F5 直接 SRAM 并驱动对应 toSRAM ack，同时保持流水线 ack=0。"
    expected: "等待确认直接 SRAM 请求是否必须经顶层 mbist_ack 完成。"
    oracle: "M-ACK-SRAM 无独立合同。"
    completion: "取得合同后补直接 SRAM ack 与流水线 ack 的对照。"
    status: deferred
    reason: "当前顶层 mbist_ack 不含 toSRAM ack，缺少直接 SRAM 顶层完成路径合同。"
  - id: SC-BACKPRESSURE-REPLACE-DEFERRED
    requirement: FC-BACKPRESSURE
    stimulus: "在 ack 保持为低期间发起第二阵列请求。"
    expected: "等待合同确认等待期间替换是合法、拒绝还是取消旧事务。"
    oracle: "M-BACKPRESSURE-REPLACE 无独立合同。"
    completion: "取得上游请求保持/替换合同后补序列比较。"
    status: deferred
    reason: "保持期间是否允许替换未确认，不能把实现行为当成合法功能反例。"
  - id: SC-RESPONSE-CONTRACT-DEFERRED
    requirement: FC-RESPONSE-PHASE
    stimulus: "覆盖同拍、延迟 1/2 拍与背靠背 ack/outdata 组合。"
    expected: "等待合同定义 ack 首个有效拍、数据有效拍与等待上限。"
    oracle: "M-RESPONSE-CONTRACT 无独立时序合同。"
    completion: "取得逐拍时序合同后固化 expected 并复验。"
    status: deferred
    reason: "回读数据及确认的精确相位合同缺失。"
```

## 实现与检查

后续环境只从顶层引脚驱动事务，Monitor 在每个上升沿采集全部 31 个下游端点与顶层输出；Checker 使用显式路由表和事务历史比较，禁止读取 DUT 内部寄存器作为期望。测试依次覆盖复位、合法/非法选择、15 条流水线、16 个 SRAM、字段宽度、all、返回、ack、背压和背靠背相位。

checker 自检将分别注入错误目标端口、错误位切片、错误响应标记和错误 ack 来源，验证比较器能拒绝这些错误。自检 PASS 只证明比较器有区分能力，不证明 DUT 或 oracle 语义已获外部确认。

## 退出与残余

全部 `planned` 矩阵项必须由真实 DUT 用例调用 `ut_check` 比较；任何未运行、首错后未到达或被跳过的项不能写成 PASS。`gap` 项不会被转成全绿：获得独立合同时须补充场景与判据，否则最终报告保持 INCOMPLETE，并把 `FC-RESET-RESPONSE`、`FC-INVALID-ARRAY`、`FC-ALL-BROADCAST`、`FC-PIPE-RETURN`、`FC-ACK-COMPLETION`、`FC-BACKPRESSURE`、`FC-RESPONSE-PHASE` 等缺少合同的范围列为未证明。
