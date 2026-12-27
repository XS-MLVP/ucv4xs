
# l2_slice1_pipeline 验证规格

## 基线与接口角色

本规格对应香山公开主线 `public-9b0eeb0a5` 的 `DefaultConfig`，DUT 为
`mbist/l2_slice1_pipeline`，导出 top 为 `L2Slice_1`。唯一 RTL 输入为
`inputs/rtl/L2Slice_1.sv`，SHA-256 为
`b82e85c467beb3a1f12731ed3f63220c12813683204025f6b4448998d86661cd`。要求与检查点以
[设计主规格](../design/l2_slice1_pipeline.md)为准：五条局部关系均为 `inferred`，七项
`OPEN-*` 保持 `open`。本轮没有独立 MBIST 接口、父层接线、目标阵列或消费者合同，因此
输入侧固定历史可以建立可区分候选比较，但不能把候选关系提升为独立正确性证明。

| 接口角色 | 物理端口与方向 | 本层事务和检查沿 |
| --- | --- | --- |
| 父层时钟与复位源 | DUT 输入 `clock`、高有效 `reset` | 记录真实上升沿；错相断言和释放取无上升沿稳定窗。 |
| 上游 MBIST 控制器 | DUT 输入 `mbist_array[5:0]`、`mbist_all/req/writeen/readen`、`mbist_be[7:0]`、`mbist_addr/addr_rd[12:0]`、`mbist_indata[147:0]`；DUT 输出 `mbist_ack`、`mbist_outdata[147:0]` | 命令与载荷在上升沿前稳定；上游接收端在沿后稳定窗读回读，在组合稳定窗读 ACK。 |
| 路 0 `Directory_1` | DUT 输出 `toNextPipeline_0_*`；DUT 输入 `toNextPipeline_0_ack`、`toNextPipeline_0_outdata[147:0]` | 接收端在沿后稳定窗核对正向字段；返回数据在下一激活沿前稳定。 |
| 路 1 `DataStorage_1` | DUT 输出 `toNextPipeline_1_*`；DUT 输入 `toNextPipeline_1_ack`、`toNextPipeline_1_outdata[136:0]` | 接收端在沿后稳定窗核对正向字段；返回数据在下一激活沿前稳定。 |

`n-` 表示上升沿前已稳定的输入和前态，`n+` 表示该沿寄存更新及组合传播完成后的稳定窗，`W`
表示两个上升沿之间且输入已求稳的无沿窗。所有计划刺激使用端口物理位宽内的已知值。DUT 没有
`ready`、接受、提交或消费握手；`mbist_ack` 是由已采样请求与当前两路 ACK 组合得到的电平。
正向输出没有响应身份或有效位，因此本层只比较端口电平，不把 ACK 或数值回读当成目标成交。

## 事务 API 与阶段含义

公开事务 API 只封装切点可见的五类动作，避免把电平动作偷换为下游协议事件：

| API | 本地动作 | 成功返回的含义 | 不表示 |
| --- | --- | --- | --- |
| `drive` | 在时钟低相放置一组完整 `Inputs`，不产生上升沿 | 已用固定 expected 比较一个 `between_edges` 响应窗 | 请求发射、接受、提交或响应有效 |
| `offer` | 在时钟低相放置完整 `Inputs` 并占用一次上升沿 | 已用固定 expected 比较该沿后的本地采样窗 | 目标接受、提交、配对响应或消费 |
| `set_feedback` | 保持命令与复位，改变两路 ACK/数据电平 | 已比较一个响应电平窗 | 带身份/有效的响应完成 |
| `assert_reset` / `release_reset` | 在时钟低相改变复位并比较无边沿窗 | 已比较异步复位/释放后的本地电平 | 生产上电、同步释放或取消合同 |
| `finish` | 不推进时间，检查本地窗口账本 | 所有已 offer 窗口均已比较 | DUT 事务完成或下游结清 |

构造边界拒绝未知键、错误类型和超出物理位宽的字段；`PipelineBundle` 逐项核对 35 个导出端口的
缺失、未知、方向、位宽和地址别名。普通事务准入拒绝活动域外码、同时读写、同时双 ACK、未建立
选择时 ACK 以及错误的复位转变，并只能在显式 `probe` 压力域观察。上述拒绝均发生在窗口登记或时钟
推进之前。每次驱动和比较使用调用前已给出的固定 expected，不允许从 actual 回填。

基础 API 的最小合法事务是复位/空闲建立后的固定 D0 单写向量：`array=0x2C`、`req=1`、
`writeen=1`、`readen=0`、固定地址/掩码/148 位数据，两路 ACK 低且反馈字非零；在首个上升沿
按固定物理位宽投影比较正向输出与旧空域回读写零，再在 `between_edges` 仅抬一路 ACK 比较组合
ACK。该固定答案是五条 `inferred` 局部关系的候选表征，不能升级为生产合法性或系统端到端证明。
真实 producer 的编码/许可、目标接受/提交、返回有效/身份和上游消费仍分别由 `S-OPEN-SPEC`、
`S-OPEN-PROTO`、`S-OPEN-OBS` 及对应 `OPEN-*` 要求保持 gap；本阶段只实现 API 与基础自检，不运行
尚未实现的功能模板，也不把该定向结果当作完整 DUT 验收。

## 行为族与结果域

矩阵按事务历史类别与叶级结果域划分。`planned` 仅表示待执行计划；`gap` 表示需要外部合同、
观察或后续执行；`na` 表示该类别没有对应叶级结果域；`out-of-domain` 表示由集成层承接。
本阶段不填写任何尚未执行的 `pass` 或 `fail`。

| 设计组 | 类别或前史 | 适用结果域与处置 | 场景 |
| --- | --- | --- | --- |
| G-SELECT | 两域首末与内部码；命中且双使能低；无沿变化 | 单路展开、控制沿捕获、禁止沿间穿透，planned | S-DOMAINS |
| G-SELECT | 低请求全选、域外代表、撤销全选、未激活沿、后继替换 | 双路展开、旧全选保持、后继激活替换，planned | S-ALL |
| G-SELECT | 同一命中命令仅改变请求；邻接未命中乘旧空域、单域、全选 | 保持或替换控制与载荷，planned | S-IDLE、S-MISS |
| G-PAYLOAD | 读独开、写独开、双使能；双地址、掩码与数据位宽切点 | 整组捕获、按两路物理位宽投影，planned | S-PAYLOAD-CAPTURE |
| G-PAYLOAD | 纯沿间变化、激活双低、未激活有使能；带旧载荷的两向重选 | 整组保持、地址门控、非地址字段持续呈现与再捕获，planned | S-PAYLOAD-HOLD |
| G-ACK | 原始请求与采样请求错相；命中、未命中、低请求全选 | 两路请求统一采样，planned | S-REQ、S-ACK |
| G-ACK | 两个采样请求值乘四种实时反馈；换路与全选使能对照 | 组合 ACK 电平，planned；叶级成交计数无端口，na | S-ACK |
| G-RETURN | 相邻域双向切换、下一激活、当前/旧全选、双低使能、高 ACK 未命中 | 旧域回读、路 1 零扩展、无沿或未激活保持，planned | S-RETURN-SWITCH、S-RETURN-GATES |
| G-RETURN | 已知非零经历旧空域；选中目标数据为零 | 空域保持、空域写零、命中域数值零，planned | S-EMPTY、S-RETURN-ZERO |
| G-RESET | 错相断言、高复位保持或激活写零、释放与两臂恢复 | 正向清零、回读保持/清零、释放和首/次激活，planned | S-RECOVERY |
| G-INTEGRATION | 生产发射与目标精度、实际接受/提交/消费、父层反馈 | 独立合同、对端副作用和闭环证据，gap | S-OPEN-SPEC、S-OPEN-PROTO、S-OPEN-LOOP、S-OPEN-OBS、S-OPEN-RESET |
| G-INTEGRATION | 叶级代驱与真实目标/消费者或父层反馈的责任交界 | 阵列提交、消费与真实闭环在叶级出域 | S-BOUNDARY-COMMIT、S-BOUNDARY-FEEDBACK |
| G-EVIDENCE | 当前基线的构建、动态比较、功能与原生覆盖 | 当前原生构建和签名证据，gap | S-OPEN-VERIFY |

## 要求与检查点承接

| 要求与依据 | 关联设计组 | 检查点与场景承接 |
| --- | --- | --- |
| `P-SELECT` · inferred | G-SELECT | `CK-STABLE` 约束所有 active 窗口；`CK-SELECT` 承接 S-DOMAINS、S-ALL、S-IDLE；`CK-MISS` 承接 S-ALL、S-IDLE、S-MISS。 |
| `P-PAYLOAD` · inferred | G-PAYLOAD | `CK-PAYLOAD`、`CK-WIDTH` 承接 S-PAYLOAD-CAPTURE、S-PAYLOAD-HOLD。 |
| `P-ACK` · inferred | G-ACK | `CK-REQ` 承接 S-REQ、S-ACK；`CK-ACK` 承接 S-ACK。 |
| `P-RETURN` · inferred | G-RETURN | `CK-RETURN` 承接 S-RETURN-SWITCH、S-RETURN-GATES；`CK-EMPTY`、`CK-COVER-EMPTY` 承接 S-EMPTY、S-RETURN-ZERO。 |
| `P-RESET` · inferred | G-RESET | `CK-RESET`、`CK-RECOVERY` 承接 S-RECOVERY 的保持与清零两臂。 |
| `OPEN-SPEC-01` · open | G-SELECT、G-PAYLOAD、G-ACK、G-RETURN、G-INTEGRATION | `CK-OPEN-SPEC` 承接 S-OPEN-SPEC。 |
| `OPEN-PROTO-01` · open | G-SELECT、G-PAYLOAD、G-ACK、G-RETURN、G-RESET、G-INTEGRATION | `CK-OPEN-PROTO` 承接 S-OPEN-PROTO；S-BOUNDARY-COMMIT 标明叶级责任边界。 |
| `OPEN-LOOP-01` · open | G-ACK、G-INTEGRATION | `CK-OPEN-LOOP` 承接 S-OPEN-LOOP；S-BOUNDARY-FEEDBACK 标明闭环出域。 |
| `OPEN-OBS-01` · open | G-PAYLOAD、G-ACK、G-RETURN、G-RESET、G-INTEGRATION | `CK-OPEN-OBS` 承接 S-OPEN-OBS；S-BOUNDARY-COMMIT 标明目标与消费者观察缺口。 |
| `OPEN-RESET-01` · open | G-RESET、G-INTEGRATION | `CK-OPEN-RESET` 承接 S-OPEN-RESET。 |
| `OPEN-XSTATE-01` · open | G-RETURN、G-RESET | `CK-OPEN-XSTATE` 承接 S-OPEN-XSTATE。 |
| `OPEN-VERIFY-01` · open | G-EVIDENCE | `CK-OPEN-VERIFY` 承接 S-OPEN-VERIFY。 |

## 独立预期、区分能力与适用范围

| 被比较量 | 输入侧 expected 来源 | 代表性错误对照 | 适用范围与剩余限制 |
| --- | --- | --- | --- |
| 控制展开 | 固定六个命中码、两个邻接未命中码和沿前采样历史；候选关系为 `inferred` | 端点错分、遗漏内部码、按当前 `req` 而非旧采样展开、未展开残留 | 只证明端口候选关系；生产可达性由 `OPEN-SPEC-01` 承接。 |
| 载荷投影 | 固定输入字、沿前使能历史及两路物理位宽；候选关系为 `inferred` | 只更新单字段、地址高低位错接、未展开时误清 `be/indata` | 被裁剪高位及消费者精度未确认，由 `OPEN-SPEC-01/OPEN-OBS-01` 承接。 |
| 请求与 ACK | 最近非复位上升沿的 `mbist_req` 与当前两路 ACK 的固定真值表；候选关系为 `inferred` | 原始请求组合穿透、ACK 被使能或展开资格屏蔽、单路高漏计 | 不定义目标接受、提交、脉宽或超时，由 `OPEN-PROTO-01/OPEN-LOOP-01` 承接。 |
| 回读选择 | 沿前旧阵列历史与沿前两路 `outdata` 的固定答案；候选关系为 `inferred` | 使用新阵列、按当前全选合并两路、路 1 未零扩展、沿间数据穿透 | 数值零不能区分空域、有效零与消费；由 `OPEN-OBS-01` 承接。 |
| 复位与恢复 | 已知正向/回读前史、复位边沿相位及输入历史；候选关系为 `inferred` | 延迟清正向、异步清回读、高复位重采正向、恢复首沿提前取新域 | 首求值、重合沿、同步释放和消费规则由 `OPEN-RESET-01` 承接。 |

所有 active 场景的 expected 必须在读取对应 DUT 输出前由驱动记录和输入历史确定。当前
`model.py` 是输入侧 characterization，可避免直接读取 live DUT，但其五条规则同样由当前 RTL
推导，不能作为独立正确性 oracle。独立 MBIST 合同尚缺，故五条局部关系保持 `inferred`；
后续运行即使比较通过，也只能证明当前候选关系与实现一致。未执行或外部依据不足的义务不得
由端口读数、覆盖命中或用例标签消除。

## 定向组合、抽样与残余

有限结果域采用穷举：六个命中阵列码覆盖两域端点和内部代表，`0x22` 与 `0x35` 覆盖两侧邻接
未命中；两种采样请求乘四种两路 ACK 覆盖完整八格真值域；两路 ACK 经 `11` 和 `00` 的两条换路
路径覆盖中间高/低结果；旧空域保持、旧空域写零、命中域数据零分别构造。上述组合都改变 expected，
不能靠标签合并。

大空间使用定向等价类和固定历史，不要求全笛卡尔积。148 位载荷与回读、两个 13 位地址、8 位
字节掩码、六位阵列码和连续多沿历史的组合过大；定向场景固定语义切点：阵列域边界、地址
`[9:0]/[12:10]` 切点、数据位 `0/136/137/147`、字节掩码 `0/7`、空域/单选/全选旧历史、
旧域到新域切换、更新/保持及两条复位恢复前史。后续受约束随机只扩展这些等价类内的值域与连续
前史，不把随机命中或退出码当作证明。未纳入的逐码生产合法性、目标内部状态、消费者消费、
父层反馈竞争和四态行为保持为 gap 或 out-of-domain。

## 结构化场景与行为矩阵

以下条目均描述硬件事务。每个 active 场景有单一主要求，复合行为通过相关 checkpoint 追溯；
`planned` 仅是待执行计划，`gap` 与 `out-of-domain` 保留未证明范围。真实运行结果只能由后续
阶段的新基线受管运行、精确 nodeid、比较记录和同轮签名覆盖给出，本阶段不预填结果。

```yaml
kind: verification
dut: l2_slice1_pipeline
behavior_matrix:
- scenario: S-DOMAINS
  outcome: 两域首末与内部码 × 单路展开；命中且双使能低 × 控制更新；无沿变化 × 保持
  status: planned
- scenario: S-ALL
  outcome: 两域与域外代表的低请求全选 × 双路展开；撤销全选 × 沿间/未激活保持及后继激活替换
  status: planned
- scenario: S-IDLE
  outcome: 同一命中命令的请求低/高 × 控制与载荷保持/替换
  status: planned
- scenario: S-MISS
  outcome: 上下邻接未命中 × 旧空域/旧单域/旧全选保持
  status: planned
- scenario: S-PAYLOAD-CAPTURE
  outcome: 读独开/写独开/双使能 × 整组捕获；双地址、掩码与数据位宽切点 × 两路投影
  status: planned
- scenario: S-PAYLOAD-CAPTURE
  outcome: 0x30 全选单写、req=0、ACK=00 × 基准与十次相邻单字段变化，裁剪位仅宽端变化、保留位两端变化
  status: planned
- scenario: S-PAYLOAD-HOLD
  outcome: 纯沿间变化、激活双低、未激活有使能 × 旧载荷保持；两向重选 × 地址门控与非地址字段持续呈现
  status: planned
- scenario: S-REQ
  outcome: 原始请求 W 改变 × 已采请求保持；命中/未命中/低请求全选沿 × 双路统一采样
  status: planned
- scenario: S-ACK
  outcome: 已采请求 0/1 × 实时 ACK 00/01/10/11；换路、撤请求、全选与使能对照 × 组合电平
  status: planned
- scenario: S-ACK
  outcome: 切点组合电平 × 叶级握手或完成计数
  status: na
  reason: 公开端口只有采样请求和组合 ACK，没有本地接受、提交或消费事件；稳定窗不定义成交计数，真实事件由 S-OPEN-PROTO 在集成层承接。
- scenario: S-RETURN-SWITCH
  outcome: 旧路 0→新路 1/旧路 1→新路 0 × 沿前旧路取值；后继激活 × 新域成为旧域
  status: planned
- scenario: S-RETURN-GATES
  outcome: 当前全选/旧采样全选 × 只取旧域；双使能双 ACK 低激活 × 更新；高 ACK 未命中及纯数据 W × 保持
  status: planned
- scenario: S-EMPTY
  outcome: 已建立非零的旧空域 × 未激活保持/激活写零，分开核销
  status: planned
- scenario: S-RETURN-ZERO
  outcome: 旧命中路 0/1 的选中目标数据零 × 数值零
  status: planned
- scenario: S-RECOVERY
  outcome: 错相断言 × 清正向/保留回读；高复位两臂 × 保持或写零；错相释放与恢复首/次沿 × 分别比较
  status: planned
- scenario: S-OPEN-SPEC
  outcome: 生产发射域、字段精度和配置适用性 × 独立符合性
  status: gap
  reason: 当前仅有 RTL 候选表征，缺 MBIST 设计、控制器及两路消费者签认的生产许可、地址单位和字段精度合同。
- scenario: S-OPEN-PROTO
  outcome: 生产命令、等待及同拍冲突 × 接受、提交、返回和消费时序
  status: gap
  reason: 叶级 ACK 与数值回读不能界定实际成交、脉宽、超时或同拍碰撞；缺控制器与两目标协议合同及事件观察。
- scenario: S-OPEN-LOOP
  outcome: 真实反馈接线与竞争窗口 × 路径及闭环收敛
  status: gap
  reason: 叶级代驱 ACK 不包含真实父层反馈路径；缺集成连接、时序约束和竞争收敛判据。
- scenario: S-OPEN-OBS
  outcome: 同编码零与目标操作 × 对端副作用、身份、有效和消费
  status: gap
  reason: 叶块不导出目标状态、提交、响应身份/有效或消费者领取；需对端与消费者提供独立可区分观察。
- scenario: S-OPEN-RESET
  outcome: 生产启动、重合边沿、同步释放与在途复位 × 合法前态和真实恢复消费
  status: gap
  reason: 已知错相局部前史不能覆盖生产上电、高复位首求值、重合、取消/保留和恢复消费；缺复位与集成合同。
- scenario: S-OPEN-XSTATE
  outcome: 未知输入、初态或解除窗口 × 四态传播与采样
  status: gap
  reason: 当前已知 0/1 切点比较不能决定 X/Z 传播或未知回读前史；缺四态合同与可审计环境。
- scenario: S-OPEN-VERIFY
  outcome: 当前 9b0eeb0a5 实现 × 受管构建、动态比较、功能和原生覆盖证据
  status: gap
  reason: 本阶段尚未执行新基线受管构建、冒烟、定向和稳定全量；后续须取得当前构建、精确 nodeid、实际种子及同轮签名覆盖。
- scenario: S-BOUNDARY-COMMIT
  outcome: 叶级 ACK/回读电平 × 阵列提交及上游真实消费
  status: out-of-domain
  reason: 真实阵列与消费者在叶块闭包外；叶级电平不能证明目标副作用或消费，由 Directory_1、DataStorage_1 和消费者在集成层按 S-OPEN-OBS/S-OPEN-PROTO 承接。
- scenario: S-BOUNDARY-FEEDBACK
  outcome: 独立驱动的 ACK 换路 × 真实父层反馈竞争
  status: out-of-domain
  reason: 叶级环境没有父层反馈回路；稳定换路窗不能证明闭环时序，由父层与时序负责人在 S-OPEN-LOOP 承接。
scenarios:
- id: S-DOMAINS
  requirement: P-SELECT
  stimulus: 上游控制器在 reset=0、mbist_all=0、mbist_req=1 时，在上升沿前稳定驱动 mbist_array=0x23/0x28/0x2C/0x2D/0x30/0x34，交替用只写和只读使能标记新控制；再对
    0x28 采样 writeen=readen=0。随后在无上升沿窗口 W 改变 mbist_array、all 与使能而不跨沿，再恢复到计划采样值。
  expected: 沿后稳定窗中，前三码只展开路 0，后三码只展开路 1；展开路呈现采样 array/all/writeen/readen，未展开路四字段为零。零使能命中沿仍更新控制和域；W 保持最近沿前捕获的控制，不组合穿透当前输入。两路
    req 由请求历史独立决定。
  oracle: 固定命中表 D0={0x23,0x28,0x2C}、D1={0x2D,0x30,0x34} 与沿前控制历史；来自 P-SELECT/CK-SELECT 的 inferred 候选关系，不是已签认独立合同。
  completion: 两路接收端逐一比较六个 n- 到 n+ 窗口、零使能激活沿以及 W 前后稳定窗；任一内点漏选、端点错路、旧使能残留或沿间穿透都保留失败。
  status: active
- id: S-ALL
  requirement: P-SELECT
  stimulus: 上游控制器在 reset=0 分别以 mbist_all=1、mbist_req=0、mbist_array=0x28/0x30/0x35 在上升沿采样，并以同码 all=0、req=1 作单路对照。随后建立旧全选，在
    W 拉低 all、改变 array 与使能；先跨 all=req=0 的未激活沿，再跨 req=1 的新域激活沿。
  expected: 低请求全选的两个 n+ 窗口都向两路展开并保留采样 array 和使能，req 为零；旧全选在 W 和未激活沿继续双路展开，后继激活沿才替换为对应单路新控制。全选不要求 req，且沿间撤销不得穿透。
  oracle: 三张固定全选命令、两张同码单选命令及沿前全选历史；来自 P-SELECT/CK-SELECT/CK-MISS 的 inferred 候选关系。
  completion: 两路接收端核销三个低请求全选、两个同码单选、撤销 W、未激活保持沿和替换沿，并确认 req 单独采样。
  status: active
- id: S-IDLE
  requirement: P-SELECT
  stimulus: 上游控制器先用 mbist_array=0x23、all=0、req=1 与有使能沿建立路 0 控制及载荷，再保持相同 array/all 和不同载荷、使能，仅将 req 先采为 0 后采为 1；两路 ACK 保持低。
  expected: req=0 的命中沿不激活，路 0 控制与载荷保持，两路 req 采零；req=1 沿才把控制替换为路 1 的新命令并捕获新载荷。两窗 ACK 均为零。该对照区分把命中码误当激活和把低请求误当清空。
  oracle: 两笔固定命令、沿前路 0 控制/载荷历史与当前 req；来自 P-SELECT/CK-SELECT/CK-MISS 的 inferred 候选关系。
  completion: 先确认路 0 前态来自输入历史，再比较低、高两沿的两路正向、载荷、req 与 ACK；缺少前态时不得核销保持。
  status: active
- id: S-MISS
  requirement: P-SELECT
  stimulus: 对 mbist_array=0x22 和 0x35 各构造三种独立历史：错相复位后的空域、已建立非零单选、已建立带非零载荷的全选。每个分支在 all=0、req=1、对应未命中码下改变使能与载荷，驱动两路 ACK 低并在连续两个上升沿及中间
    W 改变两路 outdata；最后对相邻命中 0x23/0x34 作更新对照。
  expected: 未命中沿不更新控制或载荷，空域臂在已清正向后保持零，单域与全选臂保持其旧控制和旧载荷，旧全选仍双路展开；两路 req 采高、mbist_ack 为零，已由输入建立的已知回读保持。相邻命中才替换控制。
  oracle: 邻接固定码、各臂的复位/单选/全选驱动前史及两路固定数据；来自 P-SELECT/CK-MISS 的 inferred 候选关系。
  completion: 逐个核销 2×3 条历史的两个连续沿与中间 W，并对相邻命中建立更新对照；回读保持必须引用已建立前史。
  status: active
- id: S-PAYLOAD-CAPTURE
  requirement: P-PAYLOAD
  stimulus: 有效复位释放后，上游控制器在 reset=0、mbist_array=0x30、mbist_all=1、mbist_req=0、两路 ACK=00 下连续跨 11 个上升沿。首沿以 writeen=1、readen=0、addr=0x1A55、addr_rd=0x15A3、be=0x81、indata=(1<<147)|(1<<137)|(1<<136)|1
    捕获；后十沿依次只把 addr XOR 0x400/1、addr_rd XOR 0x400/1、be XOR 1/0x80、indata XOR (1<<0)/(1<<136)/(1<<137)/(1<<147)，其余字段延续。另在读独开、写独开和双使能探针下以成对地址
    0x03FF/0x0400、0x0000/0x1FFF、be=0x08/0xF7 与 148 位互补数据换整组，并在 W 先改变载荷。
  expected: 每个沿后两路接收端比较完整正向投影：路 0 的 addr/addr_rd 各取低 10 位，be 为完整 8 位，indata 为完整 148 位；路 1 的 addr/addr_rd 各取完整 13 位，be 为位 0，indata
    为低 137 位。读独开、写独开和双使能都整组捕获；被裁剪输入位只影响宽端，保留位变化同时影响两端，未改字段保持。W 不穿透，两路 ACK 保持低。
  oracle: 固定首字、十次相邻单字段输入序列、六组互补向量及两路物理位宽投影；来自 P-PAYLOAD/CK-PAYLOAD/CK-WIDTH 的 inferred 候选关系。
  completion: 核销 11 个连续单写沿和读独开/写独开/双使能整组换值，逐字段比较两路；任何漏采、字段串扰、地址交换错位或位宽错接均保留失败。
  status: active
- id: S-PAYLOAD-HOLD
  requirement: P-PAYLOAD
  stimulus: 上游控制器先以 mbist_array=0x28、all=1、writeen=1 在上升沿建立非零载荷。W 中只改变地址、be、indata 与 addr_rd 而不跨沿；随后在 req=1、writeen=readen=0
    下分别激活 0x23 和 0x30；再以 req=0、writeen=1 跨未激活沿；最后以 0x30、req=1、writeen=1 再捕获新载荷。
  expected: W、激活双低和未激活高使能窗口都保持旧载荷；两个零使能激活沿仍按控制历史重选，但未展开路两个地址输出零，两路 be 与 indata 始终按各自位宽呈现旧字；未激活沿保持控制与载荷，两路 req 采零；最后单写沿整组替换载荷。两路
    ACK 保持低，回读另按返回关系核对。
  oracle: 输入历史分别保存最近激活控制、最近有使能激活载荷和最近采样 req，再按物理位宽投影并门控地址；来自 P-PAYLOAD/CK-PAYLOAD/CK-WIDTH 的 inferred 候选关系。
  completion: 核销前态、无沿 W、两个零使能激活、未激活有使能和最终再捕获；重选窗同时比较控制、地址门控及未门控的 be/indata。
  status: active
- id: S-REQ
  requirement: P-ACK
  stimulus: 上游控制器在非复位上升沿依次采样命中码 req=1、命中码 req=0、未命中 0x22/0x35 的高请求，以及 all=1、req=0 的低请求全选。随后至少保持一路实时 ACK 高，在 W 中让原始 mbist_req
    上升和下降而不跨沿，再分别跨后续非复位上升沿；控制、使能和反馈用于区分采样相位。
  expected: 两路 toNextPipeline_0_req 与 toNextPipeline_1_req 始终等于最近非复位上升沿采样的 mbist_req，不受命中、all、读写使能或 ACK 门控。W 中原始请求变化不得改变两路
    req 或 mbist_ack，下一上升沿后才更新；未命中高请求仍广播高，低请求全选仍广播低。
  oracle: 沿前 mbist_req 输入序列、最近采样历史和固定高 ACK；来自 P-ACK/CK-REQ 的 inferred 候选关系。
  completion: 核销原始请求上升/下降各自 W 与采样沿，以及命中、未命中、低请求全选和使能对照；逐窗比较两路 req 与 ACK 门控相位。
  status: active
- id: S-ACK
  requirement: P-ACK
  stimulus: 上游控制器先建立已知回读和单选，分别让上升沿采到 req=0 与 req=1。两路目标接口写者在稳定窗分别驱动 toNextPipeline_0/1_ack=00、01、10、11；采高时经 10→11→01 与 10→00→01
    两条换路路径。保持至少一路 ACK 高时在 W 撤原始 req 并跨下一沿；再在采高全选下分别用双使能低、双使能高并单独拉高任一路 ACK。
  expected: mbist_ack 为已采样 req 与当前两路 ACK 逻辑或结果的组合与：采低四向量全零，采高四向量为 0、1、1、1。单路 ACK 足以拉高，换路中间窗可经高或低，全选与使能不屏蔽 ACK；原始 req 的 W 变化不穿透，只在采样沿后改变门控。只改变
    ACK 时两路正向和已知回读保持。
  oracle: 最近采样 req、当前两路 ACK 的固定 8 格真值表及沿前正向/回读历史；来自 P-ACK/CK-ACK 的 inferred 候选关系。
  completion: 核销八种 req×ACK 组合、两条换路路径、撤请求两侧和全选两类使能各单路高窗；逐窗比较两路 req、ACK 输入与上游 ACK，不把电平记为成交。
  status: active
- id: S-RETURN-SWITCH
  requirement: P-RETURN
  stimulus: 上游控制器先用 mbist_array=0x2C、req=1 建立旧路 0，再依次以 all=0、req=1 在上升沿采样 0x2D、0x2C、0x2C。每个后继沿前，两路目标接口写者给可区分的 outdata：路 0
    含位 147 等高字，路 1 含位 136 且高位可设为不同值；两个切换沿之间安排只改变两路数据的 W。
  expected: 第一次 0x2C→0x2D 激活沿在沿后 mbist_outdata 取沿前路 0 的完整 148 位；反向 0x2D→0x2C 取沿前路 1 的低 137 位并在高 11 位补零；随后激活才取路 0 当拍新字。目标数据在
    W 中变化不穿透，当前新正向选择不得用于同沿回读。
  oracle: 逐沿列出的旧域、当前新域和两路固定 outdata，与 148 位固定答案比较；来自 P-RETURN/CK-RETURN 的 inferred 候选关系。
  completion: 核销两个切换沿、后续激活沿及只改数据 W；同一比较可检出取新域、取上一拍数据、路 1 符号扩展或高位泄漏。
  status: active
- id: S-RETURN-GATES
  requirement: P-RETURN
  stimulus: 先建立旧路 0；在 mbist_array=0x2C、all=1、req=0、writeen=readen=0、两路 ACK=0 的上升沿激活，下一沿改为 all=0、req=1、array=0x2D。各沿两路 outdata
    给不重叠的非零字，并在 W 只改变数据。另在已采高请求和非零回读历史下，当前给 all=0、req=1、array=0x35 且至少一路 ACK 高，在两路数据变化时先取 W 再跨沿。
  expected: 当前低请求全选沿和旧全选历史的切域沿都只取各自沿前旧域，不得按位合并两路；双使能和双 ACK 低不阻止激活回读；只改数据的 W 与高 ACK 未命中沿保持最近输入历史派生的回读，高 ACK 未命中同时保持正向并呈现高 mbist_ack。
  oracle: 驱动记录中的当前命令、此前采样域、两路不重叠固定字及实时 ACK；来自 P-RETURN/CK-RETURN 的 inferred 候选关系。
  completion: 分别核销当前/旧全选历史、双低激活、纯数据 W 和高 ACK 未命中；逐窗比较两路正向、mbist_ack 与完整回读。
  status: active
- id: S-EMPTY
  requirement: P-RETURN
  stimulus: 上游控制器先建立旧命中路 0；再以 mbist_array=0x35、all=1、req=0 的上升沿激活，使沿前旧域仍为路 0而新采样域为空。两路目标接口持续给可区分的非零 outdata、双 ACK 低。先在 W 撤全选并跨
    req=0 的未激活沿，再恢复 all=1、array=0x35 跨激活沿。
  expected: 首次空域激活沿取沿前路 0 的已知字 A，同时新正向选择为全选 0x35；未激活沿保持 A；下一次激活因沿前旧域为空而把 148 位回读写零，即使两路返回均非零。两路 array/all 与 req 按各自控制/请求历史比较，空域保持与空域写零分开核销。
  oracle: 由输入历史证明旧域为 0x35 空域，A 来自此前命中沿的固定输入字；来自 P-RETURN/CK-EMPTY/CK-COVER-EMPTY 的 inferred 候选关系。
  completion: 核销已知非零前史、未激活保持 A 与激活写零三个窗口；只有相位、前态和比较均成立时才分别关联空域保持与写零。
  status: active
- id: S-RETURN-ZERO
  requirement: P-RETURN
  stimulus: 两臂分别先以命中域 0x2C 和 0x2D 及后继激活建立已知非零回读；随后保持对应旧命中域，在新上升沿前令实际选中路的 toNextPipeline_i_outdata=0，另一端保持非零。
  expected: 两臂沿后 mbist_outdata 都是 148 位零；驱动历史和正向输出证明旧域命中，非零未选端不参与，零来自被选中目标的数值输入而非空域。该结果不定义响应有效或消费。
  oracle: 沿前固定命中码、选中端固定零及未选端非零对照；来自 P-RETURN/CK-EMPTY 的 inferred 候选关系。
  completion: 核销路 0 与路 1 两条已知非零到零的历史及旧命中证据，并与 S-EMPTY 的旧空域写零分开；不得计入空域覆盖事件。
  status: active
- id: S-RECOVERY
  requirement: P-RESET
  stimulus: 父层在 reset=0 下先建立命中旧域，再由上游控制器以 all=req=writeen=readen=1、非零双地址/掩码/148 位载荷和至少一路高 ACK 建立双路非零正向、高 mbist_ack 与已知非零回读
    B。远离上升沿断言 reset=1 并保持高 ACK。保持臂在高复位下先跨 all=req=0 未激活沿；清零臂另跨 all=1 激活沿。两臂都在无上升沿处释放 reset，释放 W 中保持 all、原始 req 与至少一路 ACK 高；随后跨未激活沿、带载荷的首次命中激活沿及带不同反馈数据的下一次激活沿。
  expected: 异步断言后无需上升沿即清正向、req 和 ACK，已建立回读 B 保持；高复位未激活沿保持 B，高复位激活沿因旧选择为空写零。释放本身不清除或更新旧值；释放后未激活沿保持各臂回读，首次命中激活按旧空域写零并建立新正向/请求，下一次激活才读取新域数据。
  oracle: 由输入历史固定 B、各复位窗的旧选择/激活条件及后继两路反馈字；来自 P-RESET/CK-RESET/CK-RECOVERY 的 inferred 候选关系。
  completion: 两臂分别核销断言前后、高复位未激活/激活、释放 W、恢复未激活、首次与下一次激活；任一延迟清正向、异步清回读、复位重采正向或首沿提前取新域均保留失败。
  status: active
- id: S-OPEN-SPEC
  requirement: OPEN-SPEC-01
  stimulus: 由 MBIST 设计、控制器、父层及两路消费者提供当前 DefaultConfig 的生产命令编码、许可窗口、地址单位/对齐/深度、掩码和载荷布局，并据此选择生产可达的叶级样本。
  expected: 以签认的独立要求判断五条局部候选关系的合法域、字段精度和适用范围；在合同交付前不定义新的 expected。
  oracle: 缺少独立 MBIST 规范及当前配置 producer/consumer 合同；不能以 RTL 或本轮自写规格作为 confirmed 依据。
  completion: 责任方提供带版本和条款的本地独立资料，验证侧逐项核对五条 inferred 关系、生产发射历史和消费者精度，并关闭相应缺口。
  status: deferred
  reason: 当前仅交付叶级 RTL，生产许可和字段精度未确认；缺 MBIST 设计、控制器及两路消费者负责人输入。
- id: S-OPEN-PROTO
  requirement: OPEN-PROTO-01
  stimulus: 控制器和两路目标按签认协议构造请求、等待、双使能、同拍读写和返回历史，记录真实接受、提交、ACK 脉宽、返回有效/身份与消费事件。
  expected: 按独立协议合同检查成交顺序、等待界限、读写冲突、返回配对及禁止副作用；叶级 ACK 和回读电平不足以定义这些答案。
  oracle: 缺少控制器与 Directory_1/DataStorage_1 的接受、提交、返回和消费合同及观察路径。
  completion: 责任方交付协议规则和可区分的真实事件证据，验证侧核销接受沿、提交、返回、消费、脉宽、等待上限及同拍碰撞。
  status: deferred
  reason: 叶级没有接受、提交、响应身份或消费端口，无法确认真实交易、碰撞或超时。
- id: S-OPEN-LOOP
  requirement: OPEN-LOOP-01
  stimulus: 父层集成按当前配置接入真实控制器、两路目标、ACK 与回读反馈及时序约束，并构造可区分的请求/ACK/数据变化和竞争窗口。
  expected: 沿真实父层反馈路径核对发送、采样、竞争、短瞬态与闭环收敛；独立驱动的叶级 ACK 不产生该 expected。
  oracle: 缺少当前父层连接、反馈写者、时序约束和闭环收敛判据。
  completion: 父层集成与时序负责人交付连接/约束和闭环竞争证据，或给出有依据的不适用范围，并完成集成复核。
  status: deferred
  reason: 叶块环境没有真实父层反馈回路，两个 ACK 独立驱动不能证明反馈路径和收敛。
- id: S-OPEN-OBS
  requirement: OPEN-OBS-01
  stimulus: 两路目标及上游消费者按合同建立真实目标操作、旧空域回读零、选中且有效数据零和消费历史，接入内部阵列状态、提交、响应有效/身份及消费者领取观察。
  expected: 用对端独立观察区分空域、有效零、提交、响应身份与实际消费，并核对无禁止副作用；公开数值端口本身不能形成这些答案。
  oracle: 缺少目标内部状态、响应标记、事务身份和消费者观察路径。
  completion: Directory_1、DataStorage_1 与消费者负责人交付独立可区分事件和配对规则，验证侧完成三种历史及禁止副作用对照。
  status: deferred
  reason: 叶块只导出命令和数值回读，无法区分空域零、有效零、提交或真实消费。
- id: S-OPEN-RESET
  requirement: OPEN-RESET-01
  stimulus: 父层复位、控制器及两路目标按生产拓扑构造上电首求值高/低、复位与时钟重合、同步释放和有在途命令的复位，记录隔离、复位源及恢复事件。
  expected: 按签认的启动/复位/取消或保留合同定义初始回读、重合行为及恢复首个可消费事务；当前仅能验证已知历史且错相的叶级窗口。
  oracle: 缺少当前配置的上电、复位源、隔离、同步释放及恢复消费合同。
  completion: 复位、集成和控制器负责人交付拓扑与规则；取得启动、首求值、重合、在途复位和恢复消费的受管证据后关闭。
  status: deferred
  reason: 局部错相已知历史覆盖不了生产启动、首求值、重合、取消/保留和恢复消费。
- id: S-OPEN-XSTATE
  requirement: OPEN-XSTATE-01
  stimulus: 接口与四态验证负责人定义合法 X/Z 时段后，用四态环境建立未知输入、未知初态和未知回读前史，并跨有效采样窗与解除窗口观察。
  expected: 按签认的四态规约逐相位确定允许的未知输出、传播和解除条件；当前已知 0/1 比较不能决定该结果域。
  oracle: 缺少四态前提、采样规则、允许范围和系统判定合同。
  completion: 责任方签认输入/状态约束，验证侧交付可审计四态执行或等效证据及正负对照后关闭。
  status: deferred
  reason: 现有已知值切点环境不能判定未知初态、X/Z 传播或解除规则。
- id: S-OPEN-VERIFY
  requirement: OPEN-VERIFY-01
  stimulus: 后续验证阶段按当前 9b0eeb0a5 RTL 和受管配方执行新基线构建、真实 DUT 冒烟、精确节点定向及稳定全量，记录实际种子、比较、完成义务和同轮覆盖。
  expected: 逐节点核对当前构建、输入侧 expected、完整输出比较、窗口核销和签名覆盖；任何 FAIL、ERROR、XFAIL、SKIP、UNCERTAIN 或 INCOMPLETE 原样保留。
  oracle: 当前阶段尚未产生新基线运行证据；不得引用旧基线收据或旧包作为本基线 expected 或通过依据。
  completion: 交付新基线原生构建、真实执行回执、精确 nodeid、功能与原生覆盖审计和失败归因，并确认 99/99/90、原始行覆盖率严格大于 60% 与功能 100% 目标。
  status: deferred
  reason: 本阶段只细化规格，尚未执行当前基线的受管构建、冒烟、定向和稳定全量。
- id: S-BOUNDARY-COMMIT
  requirement: OPEN-OBS-01
  stimulus: 叶级场景直接驱动 toNextPipeline_i_ack/outdata，只提供切点输入电平；实际目标操作与上游领取须在含 Directory_1、DataStorage_1 和消费者的集成历史中观察。
  expected: 集成层按对端合同核对阵列副作用、提交、响应身份/有效及真实消费；叶级数值电平不能证明这些事件。
  oracle: 目标与消费者合同及真实状态观察位于叶块闭包外，由 S-OPEN-OBS 和 S-OPEN-PROTO 承接。
  completion: 目标与消费者负责人在集成层完成真实提交/消费配对和禁止副作用比较，并向本层反馈适用边界。
  status: out-of-domain
  reason: 阵列提交和消费者领取不在 L2Slice_1 叶块闭包内，本层环境仅能代驱接口电平。
- id: S-BOUNDARY-FEEDBACK
  requirement: OPEN-LOOP-01
  stimulus: 叶级环境只由两路 ACK 写者代驱稳定 00/11 等换路窗；真实父层反馈需在含父层回路、对端状态和时序约束的集成环境中运行。
  expected: 集成层按真实反馈路径核对竞争、短瞬态与收敛；叶级稳定窗不能替代闭环时序。
  oracle: 父层连接、反馈写者和时序约束位于叶块闭包外，由 S-OPEN-LOOP 承接。
  completion: 父层集成与时序负责人在集成环境取得真实闭环和竞争窗口证据，并记录不适用范围或关闭缺口。
  status: out-of-domain
  reason: 叶级环境没有父层反馈回路，独立驱动的 ACK 换路不能证明真实闭环竞争与收敛。
```

## 覆盖目标与退出范围

维持 `COVERAGE-POLICY.json` 的原生 line 99%、branch 99%、toggle 90%、原始行覆盖率严格大于
60%，以及每个正权重功能 group、point、cross 的 100% 目标。active 场景实现后仍须在后续阶段
经受管构建、冒烟、定向和稳定全量执行；不得沿用旧基线收据。功能覆盖只在真实窗口已完成独立
expected 比较和窗口核销后采样，场景标签、覆盖命中或测试退出码不能替代 DUT 比较。

七项 `OPEN-*`、五条 `inferred` 的适用边界、两个集成边界场景以及任何真实 FAIL、ERROR、XFAIL、
SKIP、UNCERTAIN 或 INCOMPLETE 都必须原样披露。当前阶段完成只表示边界、等价类、独立判据适用
范围、完成义务和范围处置已经明确，不表示硬件验收通过。
