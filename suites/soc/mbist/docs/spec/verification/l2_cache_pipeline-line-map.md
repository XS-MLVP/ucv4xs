
# l2_cache_pipeline 原文逐行映射

## 盘点与记录方式

以 `ut_project/results/input_inventory.json` 的两份 `provided` Markdown 为原件。下列 `start/end` 是从 1 起算的闭区间物理行号；只要求归类非空行，区间内空行不获验证信用。`checkpoint` 是主引用；`reason` 中的 `CK-*` 是同段其余语义的逐项引用（附录 A 的重复结构按下表展开）。所有引用均指向同一个 `kind: design`。检查点继承其 requirement 的 `inferred` 或 `open`。本次逐行审阅只记录来源处置，运行证据另见验证工件。[设计规格](../design/l2_cache_pipeline.md)

| 来源 | SHA-256 | 末行 |
| --- | --- | --- |
| `inputs/rtl2spec/L2Cache_design_document_zh.md`（设计） | `78769347ca23b583c47c2cb7728296180b4cf3f9121d6e4900a419896d36ab09` | 634 |
| `inputs/rtl2spec/L2Cache_document_quality_review.md`（复核） | `eb86a8338d42d3025817397de29fde00a35aacae804a69a5a6d7a050a5c1d369` | 97 |

### 附录 A 的字段交叉引用（设计 379–433）

五行起点为 379、390、401、412、423。每个起点 + 下表偏移，对应原文单行的具体行为；均同时受 `CK-BINDING` 的实际端口形状检查，命令与反馈的系统许可/消费不由端口形状证明。

| 偏移 | 字段/独立语义 | 检查点 |
| --- | --- | --- |
| 0 | array 位宽、低位或全宽、分发零掩码 | `CK-DISPATCH`、`CK-DOMAIN` |
| 1 | all 位宽、已采广播与分发 | `CK-DISPATCH` |
| 2 | req 位宽、无选择门控、逐沿采样 | `CK-DISPATCH`、`CK-INGRESS` |
| 3 | ack 位宽、实时 OR、目标归属未定 | `CK-ACK`、`CK-HANDSHAKE` |
| 4、8 | 写/读使能位宽及选路门控 | `CK-DISPATCH`、`CK-INGRESS` |
| 5、7 | BE/写数据位宽、可见切片不带选择门控 | `CK-DISPATCH`、`CK-PAYLOAD`、`CK-DOMAIN` |
| 6、9 | 写/读地址位宽、位切片和选路门控 | `CK-DISPATCH`、`CK-PAYLOAD`、`CK-DOMAIN` |
| 10 | 回读输入位宽、沿前选择、宽路直取/窄路零扩、无 valid | `CK-RETURN`、`CK-RESPONSE` |

## 多承诺条目的代表与分工

| 原件物理行 | 主代表 | 同行义务与证据边界 |
| --- | --- | --- |
| 设计 10、43、47–51、94 | `CK-BINDING` 定切点，事务步骤分别按机器项归属 | `CK-INGRESS` 与 `CK-PAYLOAD` 记录各字段采样条件，`CK-DISPATCH` 记录可见分发，`CK-NOACK` 记录无本地冻结。`CK-ACK` 与 `CK-RETURN` 只比较即时电平与寄存值。实际阵列语义和合法发射由 `CK-DOMAIN` 承接。接受和等待、最大在途及吞吐由 `CK-HANDSHAKE` 承接，消费、归属、取消或重放与错误由 `CK-RESPONSE` 承接。`CK-RESET` 管本地清零，`CK-RESET-PROTOCOL` 管旧响应隔离及首个可消费窗口。 |
| 设计 23–29、84、90–92、98 | `CK-INGRESS` 表示入口激活，`CK-INPUT-KNOWN` 表示稳定相位，资源行按覆写、回读、ack 分列 | 当前 A 与沿前历史分别记录。`CK-PAYLOAD` 核验载荷的额外使能条件，`CK-DISPATCH` 核验沿后新路由，`CK-RETURN` 核验同沿旧路由和无旁路，`CK-ACK` 核验沿间即时变化。`CK-RESET` 核验独立事件和释放无采样。`CK-HANDSHAKE`、`CK-RESPONSE` 承接端到端容量、延迟、吞吐及消费边界。 |
| 设计 133–137、149–153、173–177、189–193 | `CK-INGRESS`、`CK-PAYLOAD`、`CK-DISPATCH`、`CK-ACK` 各代表本族 | req 可与控制来自不同拍，控制可在双使能低时更新而载荷保持。两类相邻覆写分别比较，由 `CK-NOACK` 汇总。越界且 all=0 保留旧控制，all=1 可捕获越界并广播。未选使能及双地址归零，req、BE 和写数据仍可见。未选单 ack 可见及持续高电平跨覆写由 `CK-ACK` 定相位，`CK-HANDSHAKE` 保留应答许可、归属与广播完成，`CK-DOMAIN` 保留映射、截断及双使能合法性，`CK-RESPONSE` 保留并发返回及错误语义。 |
| 设计 203–223、227、309、445，复核 26–27、54 | `CK-RETURN` 表示独立回读，`CK-RESET` 表示事件清零，`CK-INIT` 表示捕获视图的冷启动 | 当前 A 决定更新，旧组选路，窄路补 108 位高零，已采 all 不参与选路。`CK-EMPTY` 要先种入非零值再分别区分禁采保持和激活采零。沿间 reset 保持回读，稳定高时的合格沿可采组 0，释放无沿时保持。实际宏视图由 `CK-BINDING` 核对。复位与时钟同刻调度及四态输入窗口留 `CK-RESET-PROTOCOL`，零值解释、有效性和旧响应消费留 `CK-RESPONSE`。 |
| 设计 235、247–255、277–298、317–337、536–632，复核 22–26、41 | 原 Testplan、属性和场景按对应 CK，`CK-VERIFY` 代表独立预期、实现与执行 | 稳定已知历史是 `CK-INPUT-KNOWN` 的比较前提。`CK-NOACK` 在一个连续全低窗口内比较首次及连续第二次覆写，保持点不计。`CK-EMPTY` 的保持和采零分别在可比较正沿后计数。返回场景同时由 `CK-DISPATCH` 对照新命令、`CK-ACK` 对照沿前高和沿后低。复位场景同时由 `CK-RETURN` 对照沿前组选路。设计 280 的一般越界激励与 573 的 req 下降对照均纳入复核，req 独立高也由 278 承接。原件九个 CK、七个 CASE、八个 COV 记录的是计划。 |
| 设计 37、345–350，复核 38、47–52 | 六项分别为 `CK-DOMAIN`、`CK-HANDSHAKE`、`CK-RESPONSE`、`CK-RESET-PROTOCOL`、`CK-BINDING`、`CK-VERIFY` | 六项独立义务保持 OPEN。需要逐路合法域和物理映射，结构化接受和完成合同，返回及处置合同，系统复位隔离与恢复，锁定仓库的生成收据与父子绑定，以及核准的独立判据和当前执行工件。 |
| 设计 356–360、465、473–478、495–501、506、634，复核 8–14、18、33–41、56–73、83、87–95 | `CK-BINDING` 对照身份与端口，`CK-VERIFY` 对照验收与执行范围 | 设计 465 的派工标签写为 Generic。按派工、设计 497 及复核 8–9、18，当前派工为 `public-292ba8ef6 / DefaultConfig`，`Generic` 为捕获工具标签。旧父实例只有定位用途，当前生成闭包及父子绑定证据仍 OPEN。原件 I/O mapping 和自动验收 Pass 覆盖结构、精确端口、证据及源码复核记录。仿真、综合、回归、断言编译、formal 及 coverage 的原件状态为 Unrun。两份原件的状态按各自产生时的范围记录，工程运行结论使用各自绑定的回执。 |

## 机器映射及同段语义

```yaml
kind: line_map
dut: l2_cache_pipeline
sources:
  - path: inputs/rtl2spec/L2Cache_design_document_zh.md
    lines:
      - {start: 2, end: 8, checkpoint: IGNORE, reason: 封面、模板版次与摘要栏名，无行为断言}
      - {start: 10, end: 10, checkpoint: CK-BINDING, reason: 采样 CK-INGRESS/CK-PAYLOAD；分发 CK-DISPATCH；反馈 CK-ACK/CK-RETURN；目标阵列及父级协议 CK-DOMAIN/CK-HANDSHAKE/CK-RESPONSE}
      - {start: 12, end: 19, checkpoint: CK-BINDING, reason: 命令与载荷 CK-INGRESS/CK-PAYLOAD；clock/reset CK-INPUT-KNOWN/CK-RESET；下游和上游反馈 CK-ACK/CK-RETURN；命令载荷输出 CK-DISPATCH}
      - {start: 21, end: 24, checkpoint: CK-INGRESS, reason: 23 的 A 同时用于 CK-RETURN/CK-PAYLOAD；24 的旧组选路 CK-RETURN、新分发 CK-DISPATCH、实时反馈 CK-ACK}
      - {start: 26, end: 29, checkpoint: CK-INPUT-KNOWN, reason: 28 ack 沿间 CK-ACK；29 每字段一份历史 CK-INGRESS/CK-PAYLOAD/CK-RETURN，容量延迟吞吐 CK-HANDSHAKE/CK-RESPONSE}
      - {start: 31, end: 33, checkpoint: CK-VERIFY, reason: 捕获保持 CK-INGRESS/CK-PAYLOAD；覆写 CK-NOACK；路由 CK-DISPATCH；汇聚 CK-ACK；回读 CK-RETURN；复位 CK-RESET；动态 Unrun}
      - {start: 35, end: 37, checkpoint: CK-DOMAIN, reason: 37 六项开放逐一承接，另有 CK-HANDSHAKE/CK-RESPONSE/CK-RESET-PROTOCOL/CK-BINDING/CK-VERIFY}
      - {start: 39, end: 41, checkpoint: IGNORE, reason: 概览与职责边界目录标题，无新增行为}
      - {start: 43, end: 43, checkpoint: CK-HANDSHAKE, reason: 本地采样 CK-INGRESS/CK-PAYLOAD，分发 CK-DISPATCH，反馈 CK-ACK/CK-RETURN，复位 CK-RESET；缺实际阵列及结果/错误端口 CK-DOMAIN/CK-RESPONSE；绑定 CK-BINDING}
      - {start: 45, end: 45, checkpoint: IGNORE, reason: 事务模型章节导航，下方逐步骤映射}
      - {start: 47, end: 47, checkpoint: CK-DOMAIN, reason: 生产输入 CK-INGRESS/CK-PAYLOAD，位型可驱动不等于可发射}
      - {start: 48, end: 48, checkpoint: CK-INGRESS, reason: 三类守卫 CK-PAYLOAD，ack 不阻塞 CK-NOACK，协议接受 CK-HANDSHAKE}
      - {start: 49, end: 49, checkpoint: CK-DISPATCH, reason: 目标响应权限、等待、广播和真正接受 CK-HANDSHAKE}
      - {start: 50, end: 50, checkpoint: CK-RETURN, reason: 组合 ack CK-ACK，接受/完成 CK-HANDSHAKE，无 valid/标签及消费 CK-RESPONSE}
      - {start: 51, end: 51, checkpoint: CK-RESET, reason: A 仍驱动 CK-RETURN，取消/重放/错误 CK-RESPONSE，复位后隔离与首有效 CK-RESET-PROTOCOL}
      - {start: 53, end: 56, checkpoint: IGNORE, reason: 通路表的标题、列名和分隔符，逐条端口语义见后续行}
      - {start: 57, end: 57, checkpoint: CK-INPUT-KNOWN, reason: 生产稳定窗待 CK-RESET-PROTOCOL}
      - {start: 58, end: 58, checkpoint: CK-RESET, reason: 回读无复位分支且仍采样 CK-RETURN}
      - {start: 59, end: 59, checkpoint: CK-INGRESS, reason: 无 ready 的接受缺口 CK-HANDSHAKE}
      - {start: 60, end: 60, checkpoint: CK-PAYLOAD, reason: ack 不冻结 CK-NOACK，生产者稳定 CK-HANDSHAKE}
      - {start: 61, end: 61, checkpoint: CK-ACK, reason: 确认归属 CK-HANDSHAKE}
      - {start: 62, end: 62, checkpoint: CK-RETURN, reason: 有效和消费 CK-RESPONSE、背压 CK-HANDSHAKE}
      - {start: 63, end: 64, checkpoint: CK-DISPATCH, reason: 63 目标接受 CK-HANDSHAKE，64 载荷 CK-PAYLOAD}
      - {start: 65, end: 65, checkpoint: CK-ACK, reason: 目标确认归属 CK-HANDSHAKE}
      - {start: 66, end: 66, checkpoint: CK-RETURN, reason: 宽路无 valid 的有效性 CK-RESPONSE}
      - {start: 67, end: 68, checkpoint: CK-DISPATCH, reason: 67 目标接受 CK-HANDSHAKE，68 载荷 CK-PAYLOAD}
      - {start: 69, end: 69, checkpoint: CK-ACK, reason: 目标确认归属 CK-HANDSHAKE}
      - {start: 70, end: 70, checkpoint: CK-RETURN, reason: 148 位无 valid 的有效性 CK-RESPONSE}
      - {start: 71, end: 72, checkpoint: CK-DISPATCH, reason: 71 目标接受 CK-HANDSHAKE，72 载荷 CK-PAYLOAD}
      - {start: 73, end: 73, checkpoint: CK-ACK, reason: 目标确认归属 CK-HANDSHAKE}
      - {start: 74, end: 74, checkpoint: CK-RETURN, reason: 148 位无 valid 的有效性 CK-RESPONSE}
      - {start: 75, end: 76, checkpoint: CK-DISPATCH, reason: 75 目标接受 CK-HANDSHAKE，76 载荷 CK-PAYLOAD}
      - {start: 77, end: 77, checkpoint: CK-ACK, reason: 目标确认归属 CK-HANDSHAKE}
      - {start: 78, end: 78, checkpoint: CK-RETURN, reason: 148 位无 valid 的有效性 CK-RESPONSE}
      - {start: 79, end: 80, checkpoint: CK-DISPATCH, reason: 79 目标接受 CK-HANDSHAKE，80 载荷 CK-PAYLOAD}
      - {start: 81, end: 81, checkpoint: CK-ACK, reason: 目标确认归属 CK-HANDSHAKE}
      - {start: 82, end: 82, checkpoint: CK-RETURN, reason: 148 位无 valid 的有效性 CK-RESPONSE}
      - {start: 84, end: 84, checkpoint: CK-INPUT-KNOWN, reason: 分发无旁路 CK-DISPATCH，实时无选择 ack CK-ACK，回读无旁路 CK-RETURN，错误/取消无本地观察 CK-RESPONSE}
      - {start: 86, end: 89, checkpoint: IGNORE, reason: 资源表标题和排版列头，非具体资源要求}
      - {start: 90, end: 90, checkpoint: CK-NOACK, reason: req/控制 CK-INGRESS、载荷 CK-PAYLOAD、分发 CK-DISPATCH、随后选路 CK-RETURN、reset 优先 CK-RESET、对应 ack CK-ACK；读取不是消费事件 CK-RESPONSE}
      - {start: 91, end: 91, checkpoint: CK-RETURN, reason: 读取不清且无结果消费标志 CK-RESPONSE，reset 无清回读 CK-RESET}
      - {start: 92, end: 92, checkpoint: CK-ACK, reason: 无仲裁计数不代表系统无完成义务 CK-HANDSHAKE}
      - {start: 94, end: 94, checkpoint: CK-HANDSHAKE, reason: 条件各自采样 CK-INGRESS/CK-PAYLOAD，本地无冻结 CK-NOACK，端到端消费起止未定义 CK-RESPONSE}
      - {start: 96, end: 98, checkpoint: CK-INPUT-KNOWN, reason: 当前 A CK-INGRESS，沿后新分发 CK-DISPATCH，沿前旧组和反馈 CK-RETURN，沿间门控 CK-ACK，复位和释放 CK-RESET，首次消费 CK-RESET-PROTOCOL/CK-RESPONSE}
      - {start: 100, end: 101, checkpoint: IGNORE, reason: Mermaid 围栏与 flowchart 语法，无节点或边信息}
      - {start: 102, end: 105, checkpoint: CK-BINDING, reason: 图示各对端与本地边界}
      - {start: 106, end: 106, checkpoint: CK-INGRESS, reason: 载荷独立采样 CK-PAYLOAD}
      - {start: 107, end: 107, checkpoint: CK-DISPATCH}
      - {start: 108, end: 108, checkpoint: CK-ACK}
      - {start: 109, end: 109, checkpoint: CK-RETURN}
      - {start: 110, end: 110, checkpoint: CK-DISPATCH, reason: 分发依赖入口历史 CK-INGRESS/CK-PAYLOAD}
      - {start: 111, end: 111, checkpoint: CK-ACK}
      - {start: 112, end: 112, checkpoint: CK-RETURN}
      - {start: 113, end: 113, checkpoint: IGNORE, reason: Mermaid 子图结尾语法，无新连接}
      - {start: 114, end: 114, checkpoint: CK-INGRESS, reason: 入口载荷 CK-PAYLOAD}
      - {start: 115, end: 115, checkpoint: CK-RETURN}
      - {start: 116, end: 116, checkpoint: CK-DISPATCH}
      - {start: 117, end: 117, checkpoint: CK-ACK}
      - {start: 118, end: 118, checkpoint: CK-RETURN}
      - {start: 119, end: 119, checkpoint: CK-ACK}
      - {start: 120, end: 120, checkpoint: CK-RETURN}
      - {start: 121, end: 122, checkpoint: CK-RESET, reason: 121 入口时钟相位 CK-INPUT-KNOWN；122 返回独立正沿 CK-RETURN}
      - {start: 123, end: 125, checkpoint: IGNORE, reason: 图围栏闭合和功能章节导航}
      - {start: 127, end: 141, checkpoint: CK-INGRESS, reason: 135 正沿和沿间 CK-INPUT-KNOWN、ack 无冻结 CK-NOACK；137 复位抢占 CK-RESET、生产编码 CK-DOMAIN；139 固定匹配及分发 CK-DISPATCH/CK-BINDING}
      - {start: 143, end: 157, checkpoint: CK-PAYLOAD, reason: 149 双地址掩码及切片 CK-DISPATCH；151 全低覆写 CK-NOACK、释放和消费 CK-HANDSHAKE/CK-RESPONSE；153 复位 CK-RESET、双使能合法和并发 CK-DOMAIN/CK-RESPONSE；155 固定配置 CK-BINDING}
      - {start: 159, end: 181, checkpoint: CK-DISPATCH, reason: 175 无旁路 CK-INPUT-KNOWN、无 ack 冻结 CK-NOACK；177 越界捕获和 req 独立 CK-INGRESS、精度副作用 CK-DOMAIN、目标接受 CK-HANDSHAKE；179 固定快照 CK-BINDING}
      - {start: 183, end: 197, checkpoint: CK-ACK, reason: 189 不回控 CK-INGRESS/CK-PAYLOAD/CK-RETURN；191 跨覆写归属及 193 超时/接受/广播完成 CK-HANDSHAKE；193 复位屏蔽 CK-RESET、无错误码 CK-RESPONSE；195 五路固定 CK-BINDING}
      - {start: 199, end: 213, checkpoint: CK-RETURN, reason: 205 与 209 空选保持/归零 CK-EMPTY、有效性/零码 CK-RESPONSE；207 无旁路 CK-INPUT-KNOWN 和沿后新分发 CK-DISPATCH；209 稳定复位后取组 0 CK-RESET、协议 CK-RESET-PROTOCOL；211 固定形状 CK-BINDING}
      - {start: 215, end: 229, checkpoint: CK-RESET, reason: 219/227 初始化 CK-INIT、宏/编译范围 CK-BINDING；221/223 回读旧历史 CK-RETURN、断言/同刻竞争/释放 CK-INPUT-KNOWN 与 CK-RESET-PROTOCOL；225 旧响应 CK-RESPONSE}
      - {start: 231, end: 235, checkpoint: CK-VERIFY, reason: 235 独立合法域 CK-DOMAIN、未选反馈 CK-ACK/CK-HANDSHAKE、双使能 CK-PAYLOAD、越界 CK-INGRESS/CK-DISPATCH/CK-EMPTY、宽窄签名 CK-RETURN、复位激励 CK-RESET/CK-RESET-PROTOCOL}
      - {start: 237, end: 241, checkpoint: CK-VERIFY, reason: 239 CK-INGRESS/CK-PAYLOAD/CK-NOACK/CK-ACK/CK-RETURN/CK-RESET；240 CK-DISPATCH/CK-EMPTY；241 区分性和分箱收尾}
      - {start: 243, end: 246, checkpoint: IGNORE, reason: 验证架构表标题、列头和分隔符}
      - {start: 247, end: 255, checkpoint: CK-VERIFY, reason: 247 及 249–250 采样 CK-INPUT-KNOWN/CK-ACK/CK-RESET；248 和 255 端口绑定 CK-BINDING；251–254 预期、比较、覆盖与结果仍计划}
      - {start: 257, end: 259, checkpoint: IGNORE, reason: 功能分组章名及 FG-API 标签，实际 FC 行另映射}
      - {start: 261, end: 261, checkpoint: CK-INGRESS, reason: 捕获保持 CK-PAYLOAD，无确认覆写 CK-NOACK}
      - {start: 262, end: 262, checkpoint: CK-ACK}
      - {start: 264, end: 264, checkpoint: IGNORE, reason: FG-CORE 分组标签，后续逐 FC 映射}
      - {start: 266, end: 266, checkpoint: CK-DISPATCH}
      - {start: 267, end: 267, checkpoint: CK-RETURN, reason: 空选择 CK-EMPTY}
      - {start: 269, end: 269, checkpoint: IGNORE, reason: FG-RECOVERY 分组标签，后续逐 FC 映射}
      - {start: 271, end: 271, checkpoint: CK-RESET, reason: 回读独立采样 CK-RETURN}
      - {start: 273, end: 276, checkpoint: IGNORE, reason: Testplan 表标题、列名和分隔符}
      - {start: 277, end: 277, checkpoint: CK-INPUT-KNOWN}
      - {start: 278, end: 278, checkpoint: CK-INGRESS, reason: 沿间保持 CK-INPUT-KNOWN；生产许可 CK-DOMAIN}
      - {start: 279, end: 279, checkpoint: CK-PAYLOAD}
      - {start: 280, end: 280, checkpoint: CK-DISPATCH, reason: 旧控制保持及独立 req CK-INGRESS；合法性与截断 CK-DOMAIN}
      - {start: 281, end: 281, checkpoint: CK-ACK, reason: 非选和广播应答许可 CK-HANDSHAKE}
      - {start: 282, end: 282, checkpoint: CK-RETURN, reason: 反馈门控对照 CK-ACK}
      - {start: 283, end: 283, checkpoint: CK-EMPTY, reason: 越界许可 CK-DOMAIN}
      - {start: 284, end: 284, checkpoint: CK-RESET}
      - {start: 285, end: 285, checkpoint: CK-NOACK, reason: 控制 CK-INGRESS，四载荷 CK-PAYLOAD，非协议接受 CK-HANDSHAKE}
      - {start: 287, end: 290, checkpoint: IGNORE, reason: 覆盖表标题、列名与分隔符，原分箱逐行保留}
      - {start: 291, end: 291, checkpoint: CK-INGRESS, reason: 已知历史与沿间 CK-INPUT-KNOWN}
      - {start: 292, end: 292, checkpoint: CK-PAYLOAD}
      - {start: 293, end: 293, checkpoint: CK-DISPATCH}
      - {start: 294, end: 294, checkpoint: CK-ACK}
      - {start: 295, end: 295, checkpoint: CK-RETURN}
      - {start: 296, end: 296, checkpoint: CK-EMPTY}
      - {start: 297, end: 297, checkpoint: CK-RESET}
      - {start: 298, end: 298, checkpoint: CK-NOACK, reason: 两类变化 CK-INGRESS/CK-PAYLOAD}
      - {start: 300, end: 302, checkpoint: CK-VERIFY, reason: 形式化合同和约束未执行}
      - {start: 304, end: 304, checkpoint: CK-INPUT-KNOWN, reason: ack 稳定点 CK-ACK、独立复位 CK-RESET}
      - {start: 306, end: 307, checkpoint: IGNORE, reason: 契约表列名及分隔符}
      - {start: 308, end: 308, checkpoint: CK-RESET, reason: CK-INPUT-KNOWN/CK-RETURN 的相位和 CK-RESET-PROTOCOL 的系统时序}
      - {start: 309, end: 309, checkpoint: CK-INPUT-KNOWN, reason: 初始历史 CK-INIT，四态时序和判据待 CK-RESET-PROTOCOL/CK-VERIFY}
      - {start: 310, end: 310, checkpoint: CK-HANDSHAKE, reason: 电平可控 CK-ACK 不代表系统公平性或限时}
      - {start: 311, end: 311, checkpoint: CK-BINDING, reason: 可重建历史 CK-INPUT-KNOWN，而独立判据和实现 CK-VERIFY}
      - {start: 313, end: 316, checkpoint: IGNORE, reason: 属性状态表标题、列名和分隔符}
      - {start: 317, end: 317, checkpoint: CK-INPUT-KNOWN}
      - {start: 318, end: 318, checkpoint: CK-INGRESS}
      - {start: 319, end: 319, checkpoint: CK-PAYLOAD}
      - {start: 320, end: 320, checkpoint: CK-DISPATCH}
      - {start: 321, end: 321, checkpoint: CK-ACK}
      - {start: 322, end: 322, checkpoint: CK-RETURN}
      - {start: 323, end: 323, checkpoint: CK-EMPTY}
      - {start: 324, end: 324, checkpoint: CK-RESET}
      - {start: 325, end: 325, checkpoint: CK-NOACK}
      - {start: 327, end: 329, checkpoint: CK-INPUT-KNOWN, reason: 公平和 req 保持 CK-HANDSHAKE、返回有效 CK-RESPONSE、真实复位窗口 CK-RESET-PROTOCOL；这些不是测试假设可确认的协议}
      - {start: 331, end: 333, checkpoint: CK-VERIFY, reason: 捕获 CK-INGRESS/CK-PAYLOAD/CK-DISPATCH、反馈 CK-ACK/CK-RETURN、复位 CK-RESET；存活/完成/取消/消费事件 CK-HANDSHAKE/CK-RESPONSE}
      - {start: 335, end: 337, checkpoint: CK-EMPTY, reason: 同段首次和连续第二次的 CK-NOACK；两项均须逐字段比较和覆盖证据 CK-VERIFY}
      - {start: 339, end: 344, checkpoint: IGNORE, reason: Sign-off 与开放项的栏目名和表头，无具体裁定}
      - {start: 345, end: 345, checkpoint: CK-DOMAIN}
      - {start: 346, end: 346, checkpoint: CK-HANDSHAKE, reason: 最大在途量和吞吐按合同及集成事件测量，端到端结果消费另见 CK-RESPONSE}
      - {start: 347, end: 347, checkpoint: CK-RESPONSE}
      - {start: 348, end: 348, checkpoint: CK-RESET-PROTOCOL}
      - {start: 349, end: 349, checkpoint: CK-BINDING}
      - {start: 350, end: 350, checkpoint: CK-VERIFY}
      - {start: 352, end: 360, checkpoint: CK-VERIFY, reason: 356 静态 I/O 映射 CK-BINDING；357–360 计划/动态 Unrun/Draft 非功能 PASS}
      - {start: 362, end: 365, checkpoint: IGNORE, reason: 附录 A 标题、列头及分隔符，字段逐行映射}
      - {start: 366, end: 366, checkpoint: CK-INPUT-KNOWN, reason: 端口身份 CK-BINDING}
      - {start: 367, end: 367, checkpoint: CK-RESET, reason: 端口身份 CK-BINDING}
      - {start: 368, end: 370, checkpoint: CK-INGRESS, reason: 端口身份 CK-BINDING；编码合法性 CK-DOMAIN}
      - {start: 371, end: 371, checkpoint: CK-ACK, reason: 接受缺口 CK-HANDSHAKE；端口身份 CK-BINDING}
      - {start: 372, end: 377, checkpoint: CK-PAYLOAD, reason: 372/376 的写读使能控制更新 CK-INGRESS；字段及宽度 CK-BINDING}
      - {start: 378, end: 378, checkpoint: CK-RETURN, reason: 无 valid/消费确认 CK-RESPONSE；端口身份 CK-BINDING}
      - {start: 379, end: 433, checkpoint: CK-BINDING, reason: 按附录 A 字段交叉引用表逐行展开 CK-DISPATCH/CK-INGRESS/CK-PAYLOAD/CK-DOMAIN/CK-ACK/CK-HANDSHAKE/CK-RETURN/CK-RESPONSE}
      - {start: 435, end: 435, checkpoint: CK-BINDING, reason: 接受和背压 CK-HANDSHAKE、消费 CK-RESPONSE；行为引用 CK-INGRESS/CK-PAYLOAD/CK-DISPATCH/CK-ACK/CK-RETURN/CK-RESET}
      - {start: 437, end: 442, checkpoint: IGNORE, reason: 附录 B 及参数表的栏目结构}
      - {start: 443, end: 443, checkpoint: CK-DISPATCH, reason: A 匹配域 CK-INGRESS，固定配置 CK-BINDING}
      - {start: 444, end: 444, checkpoint: CK-RETURN, reason: 输出裁剪 CK-DISPATCH、字段声明 CK-BINDING}
      - {start: 445, end: 445, checkpoint: CK-INIT, reason: 宏配置只属捕获视图，实际构建绑定 CK-BINDING}
      - {start: 447, end: 450, checkpoint: IGNORE, reason: 编码与复位的表标题和列头，实际不适用理由另映射}
      - {start: 452, end: 452, checkpoint: CK-RESET, reason: array 选择 CK-DISPATCH，组合 ack CK-ACK，缺独立状态/错误观察 CK-HANDSHAKE/CK-RESPONSE，返回不清 CK-RETURN}
      - {start: 454, end: 459, checkpoint: IGNORE, reason: 附录 C 章节名及文档控制表头}
      - {start: 460, end: 460, checkpoint: IGNORE, reason: 模板版次，无设计或协议约束}
      - {start: 461, end: 462, checkpoint: CK-BINDING}
      - {start: 463, end: 463, checkpoint: CK-VERIFY, reason: 文档为 Draft 而不是已验证}
      - {start: 464, end: 467, checkpoint: CK-BINDING, reason: 465 派工 Generic 冲突，见复核 8–9/18 及 assignment 5–10，非当前派工参数}
      - {start: 468, end: 469, checkpoint: IGNORE, reason: 图块计数及生成日期不定义 DUT 行为}
      - {start: 471, end: 472, checkpoint: IGNORE, reason: 适用范围表列头和分隔符}
      - {start: 473, end: 478, checkpoint: CK-BINDING, reason: 473 握手越出本切点 CK-HANDSHAKE；475 无独立和动态证据 CK-VERIFY；476 固定路数 CK-DISPATCH 及初始化 CK-INIT；478 历史路径不作当前绑定}
      - {start: 480, end: 483, checkpoint: IGNORE, reason: 证据与版本章名及证据表列头}
      - {start: 484, end: 484, checkpoint: CK-BINDING}
      - {start: 485, end: 485, checkpoint: CK-INGRESS, reason: A 亦是载荷/返回条件 CK-PAYLOAD/CK-RETURN}
      - {start: 486, end: 486, checkpoint: CK-DISPATCH, reason: 同组译码也用于 CK-RETURN}
      - {start: 487, end: 487, checkpoint: CK-INGRESS, reason: 相位 CK-INPUT-KNOWN、载荷 CK-PAYLOAD、复位 CK-RESET、无 ack 守卫 CK-NOACK}
      - {start: 488, end: 488, checkpoint: CK-RETURN, reason: 空选择 CK-EMPTY；复位不清返回 CK-RESET}
      - {start: 489, end: 491, checkpoint: CK-INIT, reason: 原宏和预处理并存的视图差异；实际生成范围 CK-BINDING}
      - {start: 492, end: 492, checkpoint: CK-ACK}
      - {start: 493, end: 493, checkpoint: CK-RETURN}
      - {start: 494, end: 494, checkpoint: CK-DISPATCH}
      - {start: 495, end: 501, checkpoint: CK-BINDING, reason: 497 的独立验证标准 CK-VERIFY；501 区分候选 RTL 证据与派工上下文}
      - {start: 503, end: 504, checkpoint: IGNORE, reason: 版本变更表列头及分隔符}
      - {start: 505, end: 506, checkpoint: CK-VERIFY, reason: 505 静态接口 CK-BINDING；506 派工 CK-BINDING、稳定义务 CK-HANDSHAKE、越界 CK-DISPATCH/CK-DOMAIN、无确认 CK-NOACK、跨组和空选 CK-RETURN/CK-EMPTY、复位 CK-RESET/CK-INIT}
      - {start: 508, end: 513, checkpoint: IGNORE, reason: 附录 D 导航与 FC 表表头}
      - {start: 514, end: 514, checkpoint: CK-INGRESS, reason: 另含 CK-PAYLOAD/CK-NOACK}
      - {start: 515, end: 515, checkpoint: CK-ACK}
      - {start: 516, end: 516, checkpoint: CK-DISPATCH}
      - {start: 517, end: 517, checkpoint: CK-RETURN, reason: 空选择 CK-EMPTY}
      - {start: 518, end: 518, checkpoint: CK-RESET}
      - {start: 520, end: 523, checkpoint: IGNORE, reason: CK 追溯表标题和表头}
      - {start: 524, end: 524, checkpoint: CK-INPUT-KNOWN}
      - {start: 525, end: 525, checkpoint: CK-INGRESS}
      - {start: 526, end: 526, checkpoint: CK-PAYLOAD}
      - {start: 527, end: 527, checkpoint: CK-DISPATCH}
      - {start: 528, end: 528, checkpoint: CK-ACK}
      - {start: 529, end: 529, checkpoint: CK-RETURN}
      - {start: 530, end: 530, checkpoint: CK-EMPTY}
      - {start: 531, end: 531, checkpoint: CK-RESET}
      - {start: 532, end: 532, checkpoint: CK-NOACK}
      - {start: 534, end: 534, checkpoint: IGNORE, reason: 附录 E 纯导航标题}
      - {start: 536, end: 548, checkpoint: CK-INGRESS, reason: 540/542/546/548 采样历史与沿间 CK-INPUT-KNOWN；545–546 生产域未定 CK-DOMAIN；546 广播输出 CK-DISPATCH}
      - {start: 550, end: 562, checkpoint: CK-PAYLOAD, reason: 554/556/558–559/562 连续无确认 CK-NOACK；559–560/562 控制 CK-INGRESS，双使能/越界 CK-DOMAIN；560 保持不计覆写}
      - {start: 564, end: 576, checkpoint: CK-DISPATCH, reason: 573–574 与旧控制/独立 req 对照 CK-INGRESS；568/570/573 高位和越界合法性 CK-DOMAIN}
      - {start: 578, end: 590, checkpoint: CK-ACK, reason: 586–588 未选、广播与响应语义的生产许可 CK-HANDSHAKE；沿间和沿后不能互换}
      - {start: 592, end: 604, checkpoint: CK-RETURN, reason: 600–601 新命令分发 CK-DISPATCH；602 反馈门控 CK-ACK、沿间无旁路 CK-INPUT-KNOWN；本段无真实消费 CK-RESPONSE}
      - {start: 606, end: 618, checkpoint: CK-EMPTY, reason: 614 播种旧组 CK-RETURN；615 控制保持 CK-INGRESS，越界合法与零码 CK-DOMAIN/CK-RESPONSE}
      - {start: 620, end: 632, checkpoint: CK-RESET, reason: 628 双使能许可 CK-DOMAIN；628–630 沿前组与保持 CK-RETURN、ack 屏蔽 CK-ACK；632 取消/恢复 CK-RESET-PROTOCOL 与 CK-RESPONSE}
      - {start: 634, end: 634, checkpoint: CK-BINDING, reason: 捕获元数据含 Generic 配置标签和 RTL/基线指纹，不作为生成回执}
  - path: inputs/rtl2spec/L2Cache_document_quality_review.md
    lines:
      - {start: 2, end: 2, checkpoint: IGNORE, reason: 报告封面标题，无设计断言}
      - {start: 4, end: 14, checkpoint: CK-BINDING, reason: 8–9 派工 DefaultConfig 与工具 Generic 分离，10–14 捕获/闭包/端口/旧路径；14 历史显式失败骨架不是当前运行 CK-VERIFY}
      - {start: 16, end: 21, checkpoint: CK-BINDING, reason: 18 声明修订、源码视图定位及配置来源，不授予语义签核 CK-VERIFY}
      - {start: 22, end: 22, checkpoint: CK-INGRESS, reason: reset 条件 CK-RESET，合格覆写 CK-NOACK，系统接受 CK-HANDSHAKE}
      - {start: 23, end: 23, checkpoint: CK-PAYLOAD, reason: 本地不冻结且首次/第二次覆写 CK-NOACK；外部稳定性 CK-HANDSHAKE，读写合法 CK-DOMAIN}
      - {start: 24, end: 24, checkpoint: CK-DISPATCH, reason: 可达已采历史 CK-INGRESS，越界生产域 CK-DOMAIN}
      - {start: 25, end: 25, checkpoint: CK-ACK, reason: 归属、广播完成和接受 CK-HANDSHAKE}
      - {start: 26, end: 26, checkpoint: CK-RETURN, reason: 空选择播种及保持/零对照 CK-EMPTY，沿前 ack 电平 CK-ACK，结果不证明消费 CK-RESPONSE}
      - {start: 27, end: 27, checkpoint: CK-RESET, reason: 原始条件块与捕获 initial CK-INIT，返回独立 CK-RETURN，时钟复位竞争 CK-RESET-PROTOCOL}
      - {start: 29, end: 41, checkpoint: CK-VERIFY, reason: 33–36 六族与结构抽样非动态证明，相关 CK-INGRESS/CK-PAYLOAD/CK-DISPATCH/CK-ACK/CK-RETURN/CK-RESET/CK-INIT；38 六项 OPEN 分别见 47–52；39–40 端口/闭包 CK-BINDING；41 原计划计数不宣称已执行}
      - {start: 43, end: 46, checkpoint: IGNORE, reason: 限制表的章节名及列头}
      - {start: 47, end: 47, checkpoint: CK-DOMAIN}
      - {start: 48, end: 48, checkpoint: CK-HANDSHAKE, reason: 连续零 ack 覆写特征 CK-NOACK}
      - {start: 49, end: 49, checkpoint: CK-RESPONSE, reason: 空选择零 CK-EMPTY}
      - {start: 50, end: 50, checkpoint: CK-RESET-PROTOCOL, reason: 复位期局部回读 CK-RESET/CK-RETURN}
      - {start: 51, end: 51, checkpoint: CK-BINDING}
      - {start: 52, end: 52, checkpoint: CK-VERIFY}
      - {start: 54, end: 54, checkpoint: CK-BINDING, reason: 生效 reset 初始化 CK-INIT，仓库与宏变体不外推；动态验证待 CK-VERIFY}
      - {start: 56, end: 65, checkpoint: CK-VERIFY, reason: 仿真、综合、回归、断言编译、formal/coverage 均 Unrun}
      - {start: 67, end: 73, checkpoint: CK-VERIFY, reason: 69/71 旧结构诊断及人工／机器事实范围；71 保留双事件语义 CK-INPUT-KNOWN/CK-RESET；73 I/O 结构 CK-BINDING，功能需独立合同及实际执行}
      - {start: 75, end: 75, checkpoint: IGNORE, reason: 相关源段机器围栏起始元标记}
      - {start: 77, end: 79, checkpoint: CK-BINDING, reason: 当前生成未记录额外相关模块，不证明当前父级连线}
      - {start: 81, end: 81, checkpoint: IGNORE, reason: 相关源段机器围栏结束元标记}
      - {start: 83, end: 83, checkpoint: CK-BINDING, reason: 捕获配置及指纹定位}
      - {start: 85, end: 85, checkpoint: IGNORE, reason: 文档接受段机器围栏起始元标记}
      - {start: 87, end: 95, checkpoint: CK-VERIFY, reason: 93 只证明快照端口 CK-BINDING；94 结构和源码追溯非行为证明，95 动态/形式化 Unrun}
      - {start: 97, end: 97, checkpoint: IGNORE, reason: 文档接受段机器围栏结束元标记}
```
