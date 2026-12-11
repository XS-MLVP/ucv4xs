
# l2_slice2_pipeline 原始规格逐行追溯

## 范围与判定

本轮 `input_inventory.json` 登记两份原始 Markdown，均来源于 RTL2Spec 静态取证。原文行号按实际文件物理行计数，设计文档 549 行（375 非空），质量复核 94 行（66 非空）。所有 441 条非空行均登记一个主要检查点或具体 IGNORE 理由。空行不含条款。范围、接口及来源指纹与设计主规格一致。

- `inputs/rtl2spec/L2Slice_2_design_document_zh.md` SHA-256 `cab0e4ce870adaf1aecdd2a1cca628c743c0c660e9882ca8d5a29b22ea18e794`。
- `inputs/rtl2spec/L2Slice_2_document_quality_review.md` SHA-256 `59921c3f928ca4d50234302a7eeeba78cd42d9f4e7b8aa363c68f567a0883e1d`。

映射目标均定义在 [设计主规格](../design/l2_slice2_pipeline.md)，保留原文五个 CK 与对应 P-ID，并以六个 CK-OPEN 对接待确认的义务。结构化行映射记录代表检查点；以下多义务对账补足同行包含的其余关系。覆盖含义为资料已归属，所有执行及独立合同仍待取证。

## 多义务行对账

下表 D 表示设计原文，Q 表示质量复核原文，编号为其精确物理行或行段。各行段内分别按结构化映射确定主要检查点，补充项共同约束同一来源。

| 来源行 | 逐项义务及全部关联检查点 |
| --- | --- |
| D10、15–16、20–21、46 | CK-SELECT 命令选择，CK-PAYLOAD 载荷转发，CK-ACK req/实时应答，CK-RETURN 回读采样；CK-OPEN-CTRL 真实生产者和路径，CK-OPEN-DATA 实际 SRAM 及返回有效，CK-OPEN-ACK 目标接受和父消费。 |
| D14、25–27、31–32、36、40 | CK-SELECT 活动/传播，CK-ACK 采样 req 和组合 ACK，CK-RETURN 沿前选择，CK-PAYLOAD 载荷存储；CK-RESET 时钟和复位，CK-OPEN-ACK 无 ready/在途上界。36 行五个 P 均规划且未运行；40 行六个 OPEN 分别对应六个 CK-OPEN。 |
| D50–54 | CK-OPEN-CTRL 合法产生/发射；CK-SELECT 活动采样和传播、CK-PAYLOAD 任一使能更新四字段、CK-ACK 独立 req 及无反馈门控；CK-OPEN-ACK 真实接受、占用释放、消费；CK-RETURN 本地回读更新及 CK-OPEN-DATA 返回身份/有效、读写并发提交；CK-RESET 命令复位与回读保持/更新，CK-OPEN-RESET 真实取消/恢复。 |
| D60–65、71–76、80 | CK-RESET 平台相位与异步清命令；CK-SELECT 两路资格及保持，CK-PAYLOAD 掩码数据与门控地址、无占用计数；CK-ACK req 实时组合 ACK；CK-RETURN 活动沿更新及旧选择和独立复位行为。无 ready/valid/error、满/空、真实释放/消费证据由 CK-OPEN-CTRL/ACK/DATA/RESET 承接。D80 同时须按 CK-OPEN-X 的已知历史前提判断。 |
| D84–96 | 图中父命令到采样组再到两子端对应 CK-SELECT/PAYLOAD；时钟复位到组对应 CK-RESET；子 ACK 到 OR 及 req 门控到父端对应 CK-ACK；子数据和旧数组、当前活动到回读再至父端对应 CK-RETURN；图无真实接收/消费事件，CK-OPEN-ACK/DATA 保留。 |
| D103–115 | CK-SELECT 的当前 A、采样选择、旧 all、两路传播、位宽、边界和保持；D109/113 地址联 CK-PAYLOAD、req 联 CK-ACK、空回读选联 CK-RETURN；D111 无 ACK/ready 额外资格联 CK-ACK 与 CK-OPEN-ACK；D113 复位联 CK-RESET、非法域联 CK-OPEN-CTRL。D115 固定实例配置关联 CK-OPEN-EXEC。 |
| D123–133 | CK-PAYLOAD 四字段整体更新/保持、独立地址、截断及门控；D125/127 双使能联 CK-SELECT，D129 ACK 无反馈门控联 CK-ACK。D131 真实地址合法域、掩码及并发、写提交联 CK-OPEN-DATA；D133 固定配置仍须 CK-OPEN-EXEC 核对。 |
| D141–151 | CK-ACK 真值表、双路 req、沿间变化及等待；D145/147 选择无影响与入口更新联 CK-SELECT/PAYLOAD、回读无额外门控联 CK-RETURN；D149 缺目标接受/资源释放/消费及等待界联 CK-OPEN-ACK、产品合法刺激联 CK-OPEN-CTRL。 |
| D159–169 | CK-RETURN 旧选择/新选择、空选、零扩展、保持；D161/163/165 all 只影响 A 与传播联 CK-SELECT，读写及 ACK 无额外采样门控联 CK-PAYLOAD/ACK；D167 首个活动沿空选联 CK-RESET，未知历史联 CK-OPEN-X，子数据身份/有效窗口联 CK-OPEN-DATA、消费联 CK-OPEN-ACK。 |
| D177–189 | CK-RESET 异步清九命令字段、持续高时清零、独立回读时钟；D181/183 涉 CK-RETURN 保持/采零，CK-ACK q 门控、CK-SELECT/PAYLOAD 释放后按资格重新采样；D185 无 cancel/error 及首个有效读回联 CK-OPEN-RESET；D187 原预处理初始化配置联 CK-OPEN-X 与 CK-OPEN-EXEC。 |
| D196、200–202、208–212、217 | P0 五类本地检查、P1 边界穷举/并发/保持与错误拒绝、P2 扩展历史/等待长度/交叉均落 CK-SELECT/PAYLOAD/ACK/RETURN/RESET；35口监视、每字段比较、coverage 仅比较后采样、formal 待运行对应 CK-OPEN-EXEC；产品域未确认联 CK-OPEN-CTRL/ACK/DATA，未知历史联 CK-OPEN-X。 |
| D229、240、263、276、284、470、483–491 | CK-SELECT 全部数组、all×req×可达旧历史、边界、保持和负控制；地址比较额外 CK-PAYLOAD；COV 只采实际通过的 CK，未知项联 CK-OPEN-X，执行/属性状态联 CK-OPEN-EXEC。 |
| D230、241、264、277、285、471、497–505 | CK-PAYLOAD 读写四组与 A、空传播保持、两地址高低位、掩码/数据非门控、裁剪负控制；读写使能资格额外 CK-SELECT。未知项联 CK-OPEN-X，实际覆盖/属性待 CK-OPEN-EXEC。 |
| D231、242、265、278、286、472、511–519 | CK-ACK q×ACK四组×传播历史、沿间窗口、等待和撤销；无 ACK 仍更新入口/回读需 CK-SELECT/PAYLOAD/RETURN 联合比对。真实等待/消费联 CK-OPEN-ACK，未知项联 CK-OPEN-X，执行/覆盖联 CK-OPEN-EXEC。 |
| D232、243、266、279、287、473、525–533 | CK-RETURN 旧/新历史可达组合、跨路、all 不直接选路、首拍零、补零和沿间保持；新命令资格 CK-SELECT、确认读写与 ACK 无额外门控 CK-PAYLOAD/ACK、复位首拍 CK-RESET。未知历史 CK-OPEN-X，执行/覆盖 CK-OPEN-EXEC。 |
| D233、244、267、280、288、474、539–547 | CK-RESET 的复位断言、复位内活动/不活动、释放首拍与后续活动；18个命令字段及父 ACK 清零，回读保持或更新联 CK-SELECT/PAYLOAD/ACK/RETURN 的采样观察；未知项 CK-OPEN-X，实际取消 CK-OPEN-RESET，执行/覆盖 CK-OPEN-EXEC。 |
| D253–256、272、290 | 时钟复位 CK-RESET；四态 CK-OPEN-X 与 CK-RETURN；公平性/最大等待未定义 CK-OPEN-ACK；叶级驱动和合法域 CK-OPEN-CTRL/DATA，复位合法条件 CK-OPEN-RESET；等待、空选择、保持按真实比较窗口 CK-ACK/RETURN/SELECT/PAYLOAD，规划状态 CK-OPEN-EXEC。 |
| D298–303 | 六项 OPEN 分别关联 CK-OPEN-CTRL（准入、绑定、非法处置）、CK-OPEN-ACK（接受、资源、背压、上界、消费）、CK-OPEN-DATA（地址/掩码、并发、提交、返回身份/窗口）、CK-OPEN-RESET（释放、取消、恢复）、CK-OPEN-X（未知当前、历史、边沿及比较）、CK-OPEN-EXEC（构建、运行、覆盖、断言、formal、综合）。关闭要件见主规格逐项表。 |
| D310–314、321–355、357 | CK-OPEN-EXEC 的静态端口结构及未运行状态；35端口分别对应结构化映射。clock/reset 横跨五个 CK；两个读写使能同时影响 CK-SELECT/PAYLOAD；array/all/req 影响 A 和 CK-RETURN；地址和数组共同按 D 门控；所有命令字段受 CK-RESET 约束；无 ready/valid/error 关联 CK-OPEN-CTRL/ACK/DATA/RESET。 |
| D365–367、376、397–402 | CK-SELECT 固定数组集合、两路与广播；CK-PAYLOAD 宽度映射，CK-RETURN 零扩展；CK-OPEN-X 初始化配置、CK-OPEN-EXEC 构建和适用范围；D376 无公开状态与复位边界 CK-RESET；D399 六个 OPEN 分别承接未覆盖产品范围。 |
| D406–415 | 绑定旁证涉 CK-OPEN-CTRL（真实父级和绑零），CK-SELECT（数组集合及两路端口），CK-ACK（采样 req 与目标 ACK 旁证），CK-OPEN-ACK（目标接受、父消费），CK-OPEN-DATA（存储提交及返回有效）。四个集成原件缺失，不能判产品可达或端到端通过。 |
| D421–445、449–450 | 精确端口及证据索引以各 CK 为代表；D423/424/426/428 写读地址及传播联 CK-PAYLOAD，req 联 CK-ACK；D430/432 数组低位/全宽联 CK-SELECT；D438 旧选择与 all 联 CK-SELECT，D439/442 独立回读联 CK-RETURN/RESET，D443 全命令及 ACK 联 CK-SELECT/PAYLOAD/ACK，D444 初始 reset 联 CK-RESET/OPEN-X；D449–450 五个 P 与计划、等待、空选、保持和六个 OPEN 共同更新，CK-OPEN-EXEC 记录静态证据边界。 |
| Q10、16–20、26–31 | Q16 命令及广播（CK-SELECT）、地址/回读联 CK-PAYLOAD/RETURN；Q17 四字段、位宽、双使能（CK-PAYLOAD/SELECT）；Q18 req/ACK（CK-ACK）、完成（CK-OPEN-ACK）；Q19 沿前回读（CK-RETURN）、返回有效（CK-OPEN-DATA）；Q20 复位及初始化（CK-RESET/RETURN/OPEN-X/OPEN-RESET）。Q26–31 的5 P、4赋值事实有条目、1例人工复核、27事实/35检查和6 OPEN 都是静态复核，覆盖/CASE 仍为计划 CK-OPEN-EXEC。 |
| Q35–44 | 同 D406–415：连接、绑定、目标 ACK 来源、合法域、接受/消费、存储提交均分别由 CK-OPEN-CTRL/ACK/DATA、CK-SELECT、CK-ACK 承接；当前原件不可读，不把旁证变成协议。 |
| Q48–54、60–66、70、86、90–92 | 六项开放（与 D298–303 一一对应），Q54 固定证据范围和不继承历史 PASS，构建/仿真/综合/回归/断言编译/formal/coverage 分别为 Unrun；静态结构及复核的 Pass 对应 CK-OPEN-EXEC 的证据盘点，五个 CK 无动态通过，独立要求仍待提供。 |

表头、格式和元数据的 IGNORE 只适用于相应非行为行。此映射对每一条实际端口、功能条款、计划行及开放项保留主要 CK；各 CK 的独立观察义务在主规格逐项定义，覆盖目标和执行结果由后续阶段验证。

```yaml
kind: line_map
dut: l2_slice2_pipeline
sources:
  - path: inputs/rtl2spec/L2Slice_2_design_document_zh.md
    lines:
      - start: 2
        end: 2
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 4
        end: 4
        checkpoint: IGNORE
        reason: 模板版本、草稿状态、图数量、日期或生成器元数据；不含独立 DUT 承诺，来源版本在主规格对象段记录。
      - start: 6
        end: 6
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 8
        end: 8
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 10
        end: 10
        checkpoint: CK-SELECT
      - start: 12
        end: 12
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 14
        end: 14
        checkpoint: CK-RESET
      - start: 15
        end: 15
        checkpoint: CK-OPEN-CTRL
      - start: 16
        end: 16
        checkpoint: CK-OPEN-ACK
      - start: 18
        end: 18
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 20
        end: 20
        checkpoint: CK-SELECT
      - start: 21
        end: 21
        checkpoint: CK-ACK
      - start: 23
        end: 23
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 25
        end: 26
        checkpoint: CK-SELECT
      - start: 27
        end: 27
        checkpoint: CK-RETURN
      - start: 29
        end: 29
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 31
        end: 31
        checkpoint: CK-SELECT
      - start: 32
        end: 32
        checkpoint: CK-OPEN-ACK
      - start: 34
        end: 34
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 36
        end: 36
        checkpoint: CK-OPEN-EXEC
      - start: 38
        end: 38
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 40
        end: 40
        checkpoint: CK-OPEN-EXEC
      - start: 42
        end: 42
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 44
        end: 44
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 46
        end: 46
        checkpoint: CK-SELECT
      - start: 48
        end: 48
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 50
        end: 50
        checkpoint: CK-OPEN-CTRL
      - start: 51
        end: 52
        checkpoint: CK-SELECT
      - start: 53
        end: 53
        checkpoint: CK-OPEN-ACK
      - start: 54
        end: 54
        checkpoint: CK-OPEN-RESET
      - start: 56
        end: 56
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 58
        end: 59
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 60
        end: 60
        checkpoint: CK-RESET
      - start: 61
        end: 61
        checkpoint: CK-OPEN-CTRL
      - start: 62
        end: 63
        checkpoint: CK-SELECT
      - start: 65
        end: 65
        checkpoint: CK-ACK
      - start: 67
        end: 67
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 69
        end: 70
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 71
        end: 71
        checkpoint: CK-ACK
      - start: 72
        end: 72
        checkpoint: CK-SELECT
      - start: 73
        end: 73
        checkpoint: CK-PAYLOAD
      - start: 74
        end: 74
        checkpoint: CK-RETURN
      - start: 76
        end: 76
        checkpoint: CK-OPEN-ACK
      - start: 78
        end: 78
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 80
        end: 80
        checkpoint: CK-SELECT
      - start: 82
        end: 83
        checkpoint: IGNORE
        reason: Mermaid 围栏或布局语法，连线语义由84–96行逐行关联。
      - start: 84
        end: 84
        checkpoint: CK-SELECT
      - start: 85
        end: 85
        checkpoint: CK-RESET
      - start: 86
        end: 87
        checkpoint: CK-SELECT
      - start: 88
        end: 91
        checkpoint: CK-ACK
      - start: 92
        end: 96
        checkpoint: CK-RETURN
      - start: 97
        end: 97
        checkpoint: IGNORE
        reason: Mermaid 围栏或布局语法，连线语义由84–96行逐行关联。
      - start: 99
        end: 99
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 101
        end: 101
        checkpoint: CK-SELECT
      - start: 103
        end: 103
        checkpoint: CK-SELECT
      - start: 105
        end: 105
        checkpoint: CK-SELECT
      - start: 107
        end: 107
        checkpoint: CK-SELECT
      - start: 109
        end: 109
        checkpoint: CK-SELECT
      - start: 111
        end: 111
        checkpoint: CK-SELECT
      - start: 113
        end: 113
        checkpoint: CK-SELECT
      - start: 115
        end: 115
        checkpoint: CK-SELECT
      - start: 117
        end: 117
        checkpoint: CK-SELECT
      - start: 119
        end: 119
        checkpoint: CK-PAYLOAD
      - start: 121
        end: 121
        checkpoint: CK-PAYLOAD
      - start: 123
        end: 123
        checkpoint: CK-PAYLOAD
      - start: 125
        end: 125
        checkpoint: CK-PAYLOAD
      - start: 127
        end: 127
        checkpoint: CK-PAYLOAD
      - start: 129
        end: 129
        checkpoint: CK-PAYLOAD
      - start: 131
        end: 131
        checkpoint: CK-PAYLOAD
      - start: 133
        end: 133
        checkpoint: CK-PAYLOAD
      - start: 135
        end: 135
        checkpoint: CK-PAYLOAD
      - start: 137
        end: 137
        checkpoint: CK-ACK
      - start: 139
        end: 139
        checkpoint: CK-ACK
      - start: 141
        end: 141
        checkpoint: CK-ACK
      - start: 143
        end: 143
        checkpoint: CK-ACK
      - start: 145
        end: 145
        checkpoint: CK-ACK
      - start: 147
        end: 147
        checkpoint: CK-ACK
      - start: 149
        end: 149
        checkpoint: CK-ACK
      - start: 151
        end: 151
        checkpoint: CK-ACK
      - start: 153
        end: 153
        checkpoint: CK-ACK
      - start: 155
        end: 155
        checkpoint: CK-RETURN
      - start: 157
        end: 157
        checkpoint: CK-RETURN
      - start: 159
        end: 159
        checkpoint: CK-RETURN
      - start: 161
        end: 161
        checkpoint: CK-RETURN
      - start: 163
        end: 163
        checkpoint: CK-RETURN
      - start: 165
        end: 165
        checkpoint: CK-RETURN
      - start: 167
        end: 167
        checkpoint: CK-RETURN
      - start: 169
        end: 169
        checkpoint: CK-RETURN
      - start: 171
        end: 171
        checkpoint: CK-RETURN
      - start: 173
        end: 173
        checkpoint: CK-RESET
      - start: 175
        end: 175
        checkpoint: CK-RESET
      - start: 177
        end: 177
        checkpoint: CK-RESET
      - start: 179
        end: 179
        checkpoint: CK-RESET
      - start: 181
        end: 181
        checkpoint: CK-RESET
      - start: 183
        end: 183
        checkpoint: CK-RESET
      - start: 185
        end: 185
        checkpoint: CK-RESET
      - start: 187
        end: 187
        checkpoint: CK-OPEN-X
      - start: 189
        end: 189
        checkpoint: CK-RESET
      - start: 192
        end: 192
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 194
        end: 194
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 196
        end: 196
        checkpoint: CK-OPEN-EXEC
      - start: 198
        end: 198
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 200
        end: 202
        checkpoint: CK-OPEN-EXEC
      - start: 204
        end: 204
        checkpoint: CK-OPEN-EXEC
      - start: 206
        end: 207
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 208
        end: 212
        checkpoint: CK-OPEN-EXEC
      - start: 215
        end: 215
        checkpoint: CK-OPEN-EXEC
      - start: 217
        end: 217
        checkpoint: CK-OPEN-EXEC
      - start: 219
        end: 219
        checkpoint: CK-SELECT
      - start: 220
        end: 220
        checkpoint: CK-PAYLOAD
      - start: 221
        end: 221
        checkpoint: CK-ACK
      - start: 222
        end: 222
        checkpoint: CK-RETURN
      - start: 223
        end: 223
        checkpoint: CK-RESET
      - start: 225
        end: 225
        checkpoint: CK-OPEN-EXEC
      - start: 227
        end: 228
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 229
        end: 229
        checkpoint: CK-SELECT
      - start: 230
        end: 230
        checkpoint: CK-PAYLOAD
      - start: 231
        end: 231
        checkpoint: CK-ACK
      - start: 232
        end: 232
        checkpoint: CK-RETURN
      - start: 233
        end: 233
        checkpoint: CK-RESET
      - start: 236
        end: 236
        checkpoint: CK-OPEN-EXEC
      - start: 238
        end: 239
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 240
        end: 240
        checkpoint: CK-SELECT
      - start: 241
        end: 241
        checkpoint: CK-PAYLOAD
      - start: 242
        end: 242
        checkpoint: CK-ACK
      - start: 243
        end: 243
        checkpoint: CK-RETURN
      - start: 244
        end: 244
        checkpoint: CK-RESET
      - start: 247
        end: 247
        checkpoint: CK-OPEN-EXEC
      - start: 249
        end: 249
        checkpoint: CK-OPEN-EXEC
      - start: 251
        end: 252
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 253
        end: 253
        checkpoint: CK-RESET
      - start: 254
        end: 254
        checkpoint: CK-OPEN-X
      - start: 255
        end: 255
        checkpoint: CK-OPEN-ACK
      - start: 256
        end: 256
        checkpoint: CK-OPEN-CTRL
      - start: 259
        end: 259
        checkpoint: CK-OPEN-EXEC
      - start: 261
        end: 262
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 263
        end: 263
        checkpoint: CK-SELECT
      - start: 264
        end: 264
        checkpoint: CK-PAYLOAD
      - start: 265
        end: 265
        checkpoint: CK-ACK
      - start: 266
        end: 266
        checkpoint: CK-RETURN
      - start: 267
        end: 267
        checkpoint: CK-RESET
      - start: 270
        end: 270
        checkpoint: CK-OPEN-EXEC
      - start: 272
        end: 272
        checkpoint: CK-OPEN-CTRL
      - start: 274
        end: 274
        checkpoint: CK-OPEN-EXEC
      - start: 276
        end: 276
        checkpoint: CK-SELECT
      - start: 277
        end: 277
        checkpoint: CK-PAYLOAD
      - start: 278
        end: 278
        checkpoint: CK-ACK
      - start: 279
        end: 279
        checkpoint: CK-RETURN
      - start: 280
        end: 280
        checkpoint: CK-RESET
      - start: 282
        end: 282
        checkpoint: CK-OPEN-EXEC
      - start: 284
        end: 284
        checkpoint: CK-SELECT
      - start: 285
        end: 285
        checkpoint: CK-PAYLOAD
      - start: 286
        end: 286
        checkpoint: CK-ACK
      - start: 287
        end: 287
        checkpoint: CK-RETURN
      - start: 288
        end: 288
        checkpoint: CK-RESET
      - start: 290
        end: 290
        checkpoint: CK-OPEN-ACK
      - start: 292
        end: 292
        checkpoint: CK-OPEN-EXEC
      - start: 294
        end: 294
        checkpoint: CK-OPEN-EXEC
      - start: 296
        end: 297
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 298
        end: 298
        checkpoint: CK-OPEN-CTRL
      - start: 299
        end: 299
        checkpoint: CK-OPEN-ACK
      - start: 300
        end: 300
        checkpoint: CK-OPEN-DATA
      - start: 301
        end: 301
        checkpoint: CK-OPEN-RESET
      - start: 302
        end: 302
        checkpoint: CK-OPEN-X
      - start: 303
        end: 303
        checkpoint: CK-OPEN-EXEC
      - start: 306
        end: 306
        checkpoint: CK-OPEN-EXEC
      - start: 308
        end: 309
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 310
        end: 314
        checkpoint: CK-OPEN-EXEC
      - start: 317
        end: 317
        checkpoint: CK-OPEN-EXEC
      - start: 319
        end: 320
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 321
        end: 322
        checkpoint: CK-RESET
      - start: 323
        end: 324
        checkpoint: CK-SELECT
      - start: 325
        end: 326
        checkpoint: CK-ACK
      - start: 327
        end: 327
        checkpoint: CK-SELECT
      - start: 328
        end: 330
        checkpoint: CK-PAYLOAD
      - start: 331
        end: 331
        checkpoint: CK-SELECT
      - start: 332
        end: 332
        checkpoint: CK-PAYLOAD
      - start: 333
        end: 333
        checkpoint: CK-RETURN
      - start: 334
        end: 335
        checkpoint: CK-SELECT
      - start: 336
        end: 337
        checkpoint: CK-ACK
      - start: 338
        end: 338
        checkpoint: CK-SELECT
      - start: 339
        end: 341
        checkpoint: CK-PAYLOAD
      - start: 342
        end: 342
        checkpoint: CK-SELECT
      - start: 343
        end: 343
        checkpoint: CK-PAYLOAD
      - start: 344
        end: 344
        checkpoint: CK-RETURN
      - start: 345
        end: 346
        checkpoint: CK-SELECT
      - start: 347
        end: 348
        checkpoint: CK-ACK
      - start: 349
        end: 349
        checkpoint: CK-SELECT
      - start: 350
        end: 352
        checkpoint: CK-PAYLOAD
      - start: 353
        end: 353
        checkpoint: CK-SELECT
      - start: 354
        end: 354
        checkpoint: CK-PAYLOAD
      - start: 355
        end: 355
        checkpoint: CK-RETURN
      - start: 357
        end: 357
        checkpoint: CK-OPEN-CTRL
      - start: 359
        end: 359
        checkpoint: CK-OPEN-EXEC
      - start: 361
        end: 361
        checkpoint: CK-OPEN-EXEC
      - start: 363
        end: 364
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 365
        end: 365
        checkpoint: CK-SELECT
      - start: 366
        end: 366
        checkpoint: CK-PAYLOAD
      - start: 367
        end: 367
        checkpoint: CK-OPEN-X
      - start: 370
        end: 370
        checkpoint: CK-OPEN-EXEC
      - start: 372
        end: 373
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 376
        end: 376
        checkpoint: CK-SELECT
      - start: 378
        end: 378
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 380
        end: 380
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 382
        end: 383
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 384
        end: 384
        checkpoint: IGNORE
        reason: 模板版本、草稿状态、图数量、日期或生成器元数据；不含独立 DUT 承诺，来源版本在主规格对象段记录。
      - start: 385
        end: 386
        checkpoint: CK-OPEN-EXEC
      - start: 387
        end: 387
        checkpoint: IGNORE
        reason: 模板版本、草稿状态、图数量、日期或生成器元数据；不含独立 DUT 承诺，来源版本在主规格对象段记录。
      - start: 388
        end: 391
        checkpoint: CK-OPEN-EXEC
      - start: 392
        end: 393
        checkpoint: IGNORE
        reason: 模板版本、草稿状态、图数量、日期或生成器元数据；不含独立 DUT 承诺，来源版本在主规格对象段记录。
      - start: 395
        end: 396
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 397
        end: 398
        checkpoint: CK-OPEN-CTRL
      - start: 399
        end: 399
        checkpoint: CK-OPEN-EXEC
      - start: 400
        end: 400
        checkpoint: CK-SELECT
      - start: 402
        end: 402
        checkpoint: CK-OPEN-CTRL
      - start: 404
        end: 404
        checkpoint: CK-OPEN-CTRL
      - start: 406
        end: 406
        checkpoint: CK-OPEN-CTRL
      - start: 408
        end: 409
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 410
        end: 411
        checkpoint: CK-OPEN-CTRL
      - start: 412
        end: 412
        checkpoint: CK-ACK
      - start: 413
        end: 413
        checkpoint: CK-OPEN-CTRL
      - start: 415
        end: 415
        checkpoint: CK-OPEN-CTRL
      - start: 417
        end: 417
        checkpoint: IGNORE
        reason: 章节导航或概念栏标题，具体义务见紧随的正文及表格语义行。
      - start: 419
        end: 420
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 421
        end: 421
        checkpoint: CK-OPEN-EXEC
      - start: 422
        end: 424
        checkpoint: CK-SELECT
      - start: 425
        end: 425
        checkpoint: CK-PAYLOAD
      - start: 426
        end: 426
        checkpoint: CK-SELECT
      - start: 427
        end: 427
        checkpoint: CK-PAYLOAD
      - start: 428
        end: 428
        checkpoint: CK-SELECT
      - start: 429
        end: 429
        checkpoint: CK-PAYLOAD
      - start: 430
        end: 430
        checkpoint: CK-SELECT
      - start: 431
        end: 431
        checkpoint: CK-PAYLOAD
      - start: 432
        end: 432
        checkpoint: CK-SELECT
      - start: 433
        end: 433
        checkpoint: CK-PAYLOAD
      - start: 434
        end: 437
        checkpoint: CK-ACK
      - start: 438
        end: 440
        checkpoint: CK-RETURN
      - start: 441
        end: 443
        checkpoint: CK-RESET
      - start: 444
        end: 444
        checkpoint: CK-OPEN-X
      - start: 445
        end: 445
        checkpoint: CK-OPEN-EXEC
      - start: 447
        end: 448
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 449
        end: 450
        checkpoint: CK-OPEN-EXEC
      - start: 453
        end: 453
        checkpoint: CK-OPEN-EXEC
      - start: 455
        end: 455
        checkpoint: CK-OPEN-EXEC
      - start: 457
        end: 458
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 459
        end: 459
        checkpoint: CK-SELECT
      - start: 460
        end: 460
        checkpoint: CK-PAYLOAD
      - start: 461
        end: 461
        checkpoint: CK-ACK
      - start: 462
        end: 462
        checkpoint: CK-RETURN
      - start: 463
        end: 463
        checkpoint: CK-RESET
      - start: 466
        end: 466
        checkpoint: CK-OPEN-EXEC
      - start: 468
        end: 469
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 470
        end: 470
        checkpoint: CK-SELECT
      - start: 471
        end: 471
        checkpoint: CK-PAYLOAD
      - start: 472
        end: 472
        checkpoint: CK-ACK
      - start: 473
        end: 473
        checkpoint: CK-RETURN
      - start: 474
        end: 474
        checkpoint: CK-RESET
      - start: 477
        end: 477
        checkpoint: CK-OPEN-EXEC
      - start: 479
        end: 479
        checkpoint: CK-SELECT
      - start: 481
        end: 482
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 483
        end: 483
        checkpoint: CK-SELECT
      - start: 485
        end: 485
        checkpoint: CK-SELECT
      - start: 487
        end: 489
        checkpoint: CK-SELECT
      - start: 491
        end: 491
        checkpoint: CK-SELECT
      - start: 493
        end: 493
        checkpoint: CK-PAYLOAD
      - start: 495
        end: 496
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 497
        end: 497
        checkpoint: CK-PAYLOAD
      - start: 499
        end: 499
        checkpoint: CK-PAYLOAD
      - start: 501
        end: 503
        checkpoint: CK-PAYLOAD
      - start: 505
        end: 505
        checkpoint: CK-PAYLOAD
      - start: 507
        end: 507
        checkpoint: CK-ACK
      - start: 509
        end: 510
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 511
        end: 511
        checkpoint: CK-ACK
      - start: 513
        end: 513
        checkpoint: CK-ACK
      - start: 515
        end: 517
        checkpoint: CK-ACK
      - start: 519
        end: 519
        checkpoint: CK-ACK
      - start: 521
        end: 521
        checkpoint: CK-RETURN
      - start: 523
        end: 524
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 525
        end: 525
        checkpoint: CK-RETURN
      - start: 527
        end: 527
        checkpoint: CK-RETURN
      - start: 529
        end: 531
        checkpoint: CK-RETURN
      - start: 533
        end: 533
        checkpoint: CK-RETURN
      - start: 535
        end: 535
        checkpoint: CK-RESET
      - start: 537
        end: 538
        checkpoint: IGNORE
        reason: 表头或 Markdown 分隔线，仅定义列名；每条实际接口、行为及状态数据行另行映射。
      - start: 539
        end: 539
        checkpoint: CK-RESET
      - start: 541
        end: 541
        checkpoint: CK-RESET
      - start: 543
        end: 545
        checkpoint: CK-RESET
      - start: 547
        end: 547
        checkpoint: CK-RESET
      - start: 549
        end: 549
        checkpoint: IGNORE
        reason: 模板版本、草稿状态、图数量、日期或生成器元数据；不含独立 DUT 承诺，来源版本在主规格对象段记录。
  - path: inputs/rtl2spec/L2Slice_2_document_quality_review.md
    lines:
      - start: 2
        end: 2
        checkpoint: IGNORE
        reason: 报告章节导航，实际基线、静态发现、OPEN 与验收范围在正文逐项关联。
      - start: 4
        end: 4
        checkpoint: IGNORE
        reason: 报告章节导航，实际基线、静态发现、OPEN 与验收范围在正文逐项关联。
      - start: 6
        end: 10
        checkpoint: CK-OPEN-EXEC
      - start: 12
        end: 12
        checkpoint: IGNORE
        reason: 报告章节导航，实际基线、静态发现、OPEN 与验收范围在正文逐项关联。
      - start: 14
        end: 15
        checkpoint: IGNORE
        reason: 表头或分隔线，仅说明表结构，各行为与状态数据行分别映射。
      - start: 16
        end: 16
        checkpoint: CK-SELECT
      - start: 17
        end: 17
        checkpoint: CK-PAYLOAD
      - start: 18
        end: 18
        checkpoint: CK-ACK
      - start: 19
        end: 19
        checkpoint: CK-RETURN
      - start: 20
        end: 20
        checkpoint: CK-RESET
      - start: 22
        end: 22
        checkpoint: IGNORE
        reason: 报告章节导航，实际基线、静态发现、OPEN 与验收范围在正文逐项关联。
      - start: 24
        end: 25
        checkpoint: IGNORE
        reason: 表头或分隔线，仅说明表结构，各行为与状态数据行分别映射。
      - start: 26
        end: 29
        checkpoint: CK-OPEN-EXEC
      - start: 31
        end: 31
        checkpoint: CK-OPEN-EXEC
      - start: 33
        end: 33
        checkpoint: CK-OPEN-CTRL
      - start: 35
        end: 35
        checkpoint: CK-OPEN-CTRL
      - start: 37
        end: 38
        checkpoint: IGNORE
        reason: 表头或分隔线，仅说明表结构，各行为与状态数据行分别映射。
      - start: 39
        end: 40
        checkpoint: CK-OPEN-CTRL
      - start: 41
        end: 41
        checkpoint: CK-ACK
      - start: 42
        end: 42
        checkpoint: CK-OPEN-CTRL
      - start: 44
        end: 44
        checkpoint: CK-OPEN-CTRL
      - start: 46
        end: 46
        checkpoint: IGNORE
        reason: 报告章节导航，实际基线、静态发现、OPEN 与验收范围在正文逐项关联。
      - start: 48
        end: 48
        checkpoint: CK-OPEN-CTRL
      - start: 49
        end: 49
        checkpoint: CK-OPEN-ACK
      - start: 50
        end: 50
        checkpoint: CK-OPEN-DATA
      - start: 51
        end: 51
        checkpoint: CK-OPEN-RESET
      - start: 52
        end: 52
        checkpoint: CK-OPEN-X
      - start: 53
        end: 54
        checkpoint: CK-OPEN-EXEC
      - start: 56
        end: 56
        checkpoint: CK-OPEN-EXEC
      - start: 58
        end: 59
        checkpoint: IGNORE
        reason: 表头或分隔线，仅说明表结构，各行为与状态数据行分别映射。
      - start: 60
        end: 66
        checkpoint: CK-OPEN-EXEC
      - start: 68
        end: 68
        checkpoint: CK-OPEN-EXEC
      - start: 70
        end: 70
        checkpoint: CK-OPEN-EXEC
      - start: 72
        end: 72
        checkpoint: IGNORE
        reason: 生成器区块标记或元数据注释，文档取证版本已在主规格对象段记录。
      - start: 74
        end: 74
        checkpoint: IGNORE
        reason: 报告章节导航，实际基线、静态发现、OPEN 与验收范围在正文逐项关联。
      - start: 76
        end: 76
        checkpoint: CK-OPEN-CTRL
      - start: 78
        end: 78
        checkpoint: IGNORE
        reason: 生成器区块标记或元数据注释，文档取证版本已在主规格对象段记录。
      - start: 80
        end: 80
        checkpoint: IGNORE
        reason: 生成器区块标记或元数据注释，文档取证版本已在主规格对象段记录。
      - start: 82
        end: 82
        checkpoint: IGNORE
        reason: 生成器区块标记或元数据注释，文档取证版本已在主规格对象段记录。
      - start: 84
        end: 84
        checkpoint: CK-OPEN-EXEC
      - start: 86
        end: 86
        checkpoint: CK-OPEN-EXEC
      - start: 88
        end: 89
        checkpoint: IGNORE
        reason: 表头或分隔线，仅说明表结构，各行为与状态数据行分别映射。
      - start: 90
        end: 92
        checkpoint: CK-OPEN-EXEC
      - start: 94
        end: 94
        checkpoint: IGNORE
        reason: 生成器区块标记或元数据注释，文档取证版本已在主规格对象段记录。
```
