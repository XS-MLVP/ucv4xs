
# TXDAT 原始规格逐行映射

## 来源版本与判定口径

按 `ut_project/results/input_inventory.json` 与 `UTProject(inspect)` 的 `document_paths` 核对两份源。设计原件 631 物理行，SHA-256 `ff46366531b744a64a84450391aaae54b60774ac95360d9dd3005d0d91820932`。质量复核原件 102 物理行，SHA-256 `4d1af7f6ce0f6495a18e9046c11ca4e857282aa5a6fd9ee777eae95ee6ba13ea`。行号为原件一基物理行，空行无需处置。同一判定的邻接行可合并，区间含首尾。只把纯编排、无接口或行为约束的文档控制信息列为 `IGNORE`。

每行指定一个已声明的主检查点。复合内容的附加检查点在下节逐项追溯。`CK-SOURCE` 的假设用于本地激励准入。`CK-WAIT-COVER` 属观察窗口与分箱计划。`CK-OPEN-*` 只分配证据关闭义务。端口、结构和待执行属性的来源关联均对应规格设计状态。

## 复合行补充追溯

下表行号分别指两个原件。同簇仍按上述主检查点和下列各独立义务共同复核。

| 原件与物理行 | 附加追溯 |
|---|---|
| 设计 10、24–30、44、48–52、65 | 原子接收 `CK-INGRESS`，锁步及容量 `CK-CAPACITY`，装载及归还 `CK-LOAD`，消费和无独立完成 `CK-BEATS`，源持有 `CK-SOURCE`，提示解耦 `CK-HINTS`，未使用位 `CK-UNUSED`，复位取消 `CK-RESET`，父采纳/绑定 `CK-OPEN-ENV/BIND`（两份检查点，下同）。 |
| 设计 71–73、77、81–89 | 三 RAM 物理读写和装载归还取 `CK-OPEN-OBS`，队首与容量 `CK-CAPACITY`，空直装及空拍 `CK-LOAD`，两拍时序 `CK-BEATS`，背压 `CK-STALL`，分类/提示 `CK-CLASSIFY` 和 `CK-HINTS`，复位 `CK-RESET`。 |
| 设计 98–106、112–122 | 67 位/未留存按 `CK-HEADER/UNUSED` 与 `CK-OPEN-OBS`。A、满出不入与槽忙 Q=0 入队取 `CK-INGRESS/CAPACITY`，选路和无候选取 `CK-LOAD/WAIT-COVER`，无输出消费取 `CK-BEATS`，复位取 `CK-RESET`，提示独立 `CK-HINTS`。 |
| 设计 130–138、146–154、160–170 | 两拍顺序及并发 A/F `CK-BEATS/INGRESS`，阻塞 `CK-STALL`，空拍 `CK-LOAD`。首部裁剪 `CK-HEADER`，off 低位与 denied `CK-UNUSED`，错误编码 `CK-DAMAGE`，7 位谓词及各 lane 奇校验 `CK-DATA`，法域 `CK-OPEN-DOMAIN`，无效 payload 与取消 `CK-RESET`。 |
| 设计 176–186、194–202 | 历史 Q、无槽计入对照取 `CK-CAPACITY/HINTS`，两组实时和模四取 `CK-CLASSIFY`，复位取消与恢复 `CK-RESET`，未证系统组合/复位交会 `CK-OPEN-ENV`，RAM 写时点、无阵列复位及初值限制 `CK-OPEN-OBS`。 |
| 设计 210–216、222–225 | 入口/出口监视分别落 `CK-INGRESS/BEATS`，装载、保持、容量和提示落 `CK-LOAD/STALL/CAPACITY/CLASSIFY/HINTS`，数据编码及别名落 `CK-DATA`，复位落 `CK-RESET`，未留存落 `CK-UNUSED`。独立性、合法域和正式执行取适用 OPEN。 |
| 设计 247–255、261–267、275–278、284–300 | 源前提 `CK-SOURCE`，三类等待 `CK-WAIT-COVER`。容量含满出不入及非满旧队首 `CK-CAPACITY/LOAD`。两拍含整拍受阻及身份对账 `CK-BEATS/STALL`。首部、损坏、未读位分别 `CK-HEADER/DAMAGE/UNUSED`，屏蔽奇校验 `CK-DATA`。实时分类与阈值 `CK-CLASSIFY/HINTS`，复位与取消 `CK-RESET`。环境服务、内部属性和运行范围按 `CK-OPEN-ENV/OBS/VERIFY`。 |
| 设计 417–418、430–432、467、475–478、484–487 | 全宽留存及屏蔽同时取 `CK-HEADER/DATA`。握手、保持及提示解耦取 `CK-INGRESS/SOURCE/BEATS/STALL/HINTS`。深度/打包/配置取 `CK-CAPACITY/OPEN-OBS/OPEN-BIND`。固定拍数及数据校验取 `CK-BEATS/DATA`。复位时状态无效及提示清零取 `CK-RESET`。 |
| 设计 513–514、522–533、543 | 本地固定功能及受限配置取对应 `CK-DATA/HINTS/RESET`。证据索引连到 `CK-OPEN-BIND` 和物理义务 `CK-OPEN-OBS`，并由 `CK-INGRESS/CAPACITY/LOAD/BEATS/HEADER/DAMAGE/CLASSIFY` 对应顶层后果。旧路径仅供索引。 |
| 设计 551–569、577–627 | FC/CK/CASE 多对多细化见设计规格的逐点对照。正常含无候选、低高拍及保持和并发。容量含源保持、三类等待、满/非满和回卷。格式含首部、域、逐 lane、损坏及未用位。提示含槽排除、两种分类、阈值与折返。恢复含三种前史、取消、空窗和新事务。 |
| 质量 9、15–21 | 端口映射关联规格字段表和 `CK-OPEN-BIND`。容量和装载关联 `CK-SOURCE/CAPACITY/LOAD/WAIT-COVER/OPEN-OBS`。两拍与保持及并发关联 `CK-BEATS/STALL/INGRESS/LOAD`。首部、损坏、未读位与域关联 `CK-HEADER/DAMAGE/UNUSED/OPEN-DOMAIN`。数据核对 `CK-DATA` 和附加 `CK-BEATS/DAMAGE`。提示取 `CK-CLASSIFY/HINTS/OPEN-ENV`。复位取 `CK-RESET/OPEN-OBS/OPEN-ENV`。 |
| 质量 27–31、59–71、98–100 | 七条来源均有本地检查点和 OPEN 关联，显式赋值证据局限于该赋值。跨沿/跨实例义务依 `CK-OPEN-OBS` 或计划的真实接口比较。质量 PASS 和 Unrun 的执行责任归 `CK-OPEN-VERIFY`。 |

## 规格复核补充

以下把复合行中的可单独失败条件分配给实际判定点。原有 COV/CASE 名称标识来源中的计划。检查点的具体激励、采样、比较和终态见 [TXDAT 设计规格](../design/txdat.md#逐点区分样本与终态)。

| 原件物理行 | 独立义务及判定 |
|---|---|
| 设计 10、44、48–52、58–65、467 | `CK-INGRESS` 核对同一次非复位 A 接受完整任务和整块，`CK-SOURCE` 核对等待期间的源端约束，`CK-CAPACITY` 核对 ready 由 FIFO 满空历史决定且与出端 ready 和分类分离。`CK-LOAD` 判定旧队首与空直装，`CK-BEATS` 按非复位 F 判定唯一 DAT 出口的两拍交付，`CK-STALL` 核对受阻整拍。`CK-DAMAGE` 比较随拍的错误编码，`CK-UNUSED` 核对存在但未留存的实际输入不影响本地轨迹。`CK-CLASSIFY` 对照实时状态对提示的效果及对 DAT 的隔离，`CK-HINTS` 核对提示与本地握手分离。无独立响应、完成或提示确认是接口边界检查，父层接线与采纳归 `CK-OPEN-BIND`、`CK-OPEN-ENV`。`CK-RESET` 处理复位期间的采样与取消。 |
| 设计 71–73、77、98–106 | `CK-CAPACITY` 分别检查 17 笔、满出不入、Q=1 和 Q=15 的非满旧头/新尾及槽忙 Q=0 的再入队，排空验证回卷后的任务和两半对齐。`CK-LOAD` / `CK-BEATS` 检查空直装 N 沿后呈现、最早 N+1/N+2 消费及 N+3 装载间隔，`CK-STALL` 检查变化中的等待。`CK-HEADER` / `CK-UNUSED` 验证 67 位留存的外部后果，`CK-CLASSIFY` / `CK-HINTS` 验证截断和计量排除槽。三 RAM 的同址写入、读地址选择、读时钟和读使能不控制读出、满空标记及拒绝沿无物理写归 `CK-OPEN-OBS`。 |
| 设计 112–122、130–138、247–250、261–263、284–285、292、296、577–595，质量 15–17 | `CK-SOURCE` 在有限满等待后核对同一候选到 `CK-CAPACITY` 的首个允许沿，或由 `CK-RESET` 撤销未接受 offer。`CK-LOAD` 明确对比 ready=0/1 的空直装及存储队首，非空有/无新 offer，提示置位时仍按同样选路。`CK-WAIT-COVER` 只采三类有明确历史的等待。`CK-BEATS` 核对低/高次序、独立 A/F、相邻消费及高拍 F 后间隙，`CK-STALL` 核对 F 前完整字段保持。空旁路无物理写/指针动作及两个资源的物理归还归 `CK-OPEN-OBS`。原属性计划的受阻保持与消费推进分别由 `CK-STALL` 和 `CK-BEATS` 判断，环境假设归 `CK-SOURCE` / `CK-OPEN-ENV`，编译与证明状态归 `CK-OPEN-VERIFY`。 |
| 设计 146–170、251–252、264–265、484–486、601–606，质量 18–19 | `CK-HEADER` 核对直传、截断、零扩展及偏移切片。`CK-DAMAGE` 核对 resp 不变、错误字段与掩码交叉，`CK-UNUSED` 核对低偏移和 denied 等非影响。`CK-DATA` 以七位别名区分掩码，以两个半块中不同 lane 的奇数置位原始字节拒绝屏蔽前计算。逐 lane 区分零/全一/单置位等字节，两拍均比较，`CK-BEATS` 确认各编码不缩短事务。`CK-STALL` 判定锁存拍不受后续输入或分类污染，`CK-RESET` 约束无效样本。协议和消费者精度归 `CK-OPEN-DOMAIN`。 |
| 设计 176–186、253、266、477、487、612–617，质量 20 | `CK-CLASSIFY` 分两组逐路改变条件，在其余位能贡献时单翻 valid，单独扰动未读位，观察三中→四中→三中和组内/跨组相加。在下一沿前同时按 `CK-STALL` 核对完整 DAT 拍。`CK-HINTS` 在固定 Q 检查两门限、ready 解耦和槽释放前后同一 Q 对照。`CK-RESET` 比较清空后的提示结果，复位时无直接门控是 `CK-OPEN-OBS` 的结构义务。父层状态可达与提示采纳归 `CK-OPEN-ENV`。 |
| 设计 194–202、254、267、287、296、623–629，质量 21 | `CK-RESET` 分空闲、满加低拍受阻、积压加高拍受阻检查异步有效性、取消和新身份隔离。按 `CK-SOURCE` / `CK-INGRESS` 对账满时未接受的 offer 的撤销，已消费低拍由 `CK-BEATS` 保留。`CK-LOAD` 核对首次非复位 A 的空路径时序。RAM 无阵列复位、写使能和读选路归 `CK-OPEN-OBS`，复位/时钟交会、系统半事务处置归 `CK-OPEN-ENV`。无效字段不属于复位 expected。 |
| 设计 275–278 | `CK-RESET` 约束采样、有效复位和无效载荷。277 行的两个连续服务沿由 `CK-BEATS` 针对已经呈现低拍的单个事务验证。整体排空的 3U 界含 `CK-LOAD` 核对的装载空拍。消费者公平性和复位时序归 `CK-OPEN-ENV`，所用实例及需批准的内部证明归 `CK-OPEN-BIND` / `CK-OPEN-OBS`。 |
| 设计 38、308–312、475–478、631，质量 30、37–41、69–71、88、94、98–100 | 按具体缺口连到 `CK-OPEN-BIND`、`CK-OPEN-DOMAIN`、`CK-OPEN-ENV`、`CK-OPEN-OBS`、`CK-OPEN-VERIFY`。固定尺寸及配置分别对应 `CK-CAPACITY`、`CK-BEATS`、`CK-DATA`、`CK-CLASSIFY`、`CK-HINTS` 以及 `CK-OPEN-BIND`。源码复核及签名记录保留原始版本和坐标，执行状态仍为 Unrun。 |

```yaml
kind: line_map
dut: txdat
sources:
  - path: inputs/rtl2spec/TXDAT_design_document_zh.md
    lines:
      - {start: 2, end: 6, checkpoint: IGNORE, reason: 文档名、模板版本和通用摘要标题}
      - {start: 8, end: 10, checkpoint: CK-BEATS}
      - {start: 12, end: 14, checkpoint: CK-INGRESS}
      - {start: 15, end: 15, checkpoint: CK-CLASSIFY}
      - {start: 17, end: 19, checkpoint: CK-BEATS}
      - {start: 20, end: 20, checkpoint: CK-HINTS}
      - {start: 22, end: 22, checkpoint: IGNORE, reason: 概念小节导语，定义位于其后}
      - {start: 24, end: 25, checkpoint: CK-LOAD}
      - {start: 27, end: 29, checkpoint: CK-LOAD}
      - {start: 30, end: 30, checkpoint: CK-CAPACITY}
      - {start: 32, end: 34, checkpoint: CK-OPEN-VERIFY}
      - {start: 36, end: 38, checkpoint: CK-OPEN-BIND}
      - {start: 40, end: 40, checkpoint: IGNORE, reason: 设计概览编排标题}
      - {start: 42, end: 44, checkpoint: CK-BEATS}
      - {start: 46, end: 48, checkpoint: CK-SOURCE}
      - {start: 49, end: 49, checkpoint: CK-INGRESS}
      - {start: 50, end: 50, checkpoint: CK-LOAD}
      - {start: 51, end: 51, checkpoint: CK-BEATS}
      - {start: 52, end: 52, checkpoint: CK-RESET}
      - {start: 54, end: 54, checkpoint: CK-INGRESS}
      - {start: 56, end: 57, checkpoint: IGNORE, reason: 仅接口表列名及分隔符}
      - {start: 58, end: 59, checkpoint: CK-RESET}
      - {start: 60, end: 60, checkpoint: CK-INGRESS}
      - {start: 61, end: 61, checkpoint: CK-STALL}
      - {start: 62, end: 62, checkpoint: CK-CLASSIFY}
      - {start: 63, end: 63, checkpoint: CK-HINTS}
      - {start: 65, end: 65, checkpoint: CK-UNUSED}
      - {start: 67, end: 67, checkpoint: CK-CAPACITY}
      - {start: 69, end: 70, checkpoint: IGNORE, reason: 仅资源表列名及分隔符}
      - {start: 71, end: 71, checkpoint: CK-CAPACITY}
      - {start: 72, end: 72, checkpoint: CK-LOAD}
      - {start: 73, end: 73, checkpoint: CK-HINTS}
      - {start: 75, end: 77, checkpoint: CK-LOAD}
      - {start: 79, end: 80, checkpoint: IGNORE, reason: Mermaid 围栏与布局指令}
      - {start: 81, end: 81, checkpoint: CK-INGRESS}
      - {start: 82, end: 83, checkpoint: CK-LOAD}
      - {start: 84, end: 84, checkpoint: CK-BEATS}
      - {start: 85, end: 85, checkpoint: CK-HINTS}
      - {start: 86, end: 86, checkpoint: CK-CLASSIFY}
      - {start: 87, end: 87, checkpoint: CK-HINTS}
      - {start: 88, end: 89, checkpoint: CK-RESET}
      - {start: 90, end: 92, checkpoint: IGNORE, reason: 图围栏结束与功能章节总标题}
      - {start: 94, end: 96, checkpoint: CK-INGRESS}
      - {start: 98, end: 98, checkpoint: CK-OPEN-OBS}
      - {start: 100, end: 104, checkpoint: CK-CAPACITY}
      - {start: 106, end: 106, checkpoint: CK-UNUSED}
      - {start: 108, end: 108, checkpoint: CK-CAPACITY}
      - {start: 110, end: 124, checkpoint: CK-LOAD}
      - {start: 126, end: 130, checkpoint: CK-BEATS}
      - {start: 132, end: 132, checkpoint: CK-STALL}
      - {start: 134, end: 140, checkpoint: CK-BEATS}
      - {start: 142, end: 146, checkpoint: CK-HEADER}
      - {start: 148, end: 148, checkpoint: CK-DAMAGE}
      - {start: 150, end: 150, checkpoint: CK-HEADER}
      - {start: 152, end: 152, checkpoint: CK-UNUSED}
      - {start: 154, end: 156, checkpoint: CK-HEADER}
      - {start: 158, end: 172, checkpoint: CK-DATA}
      - {start: 174, end: 176, checkpoint: CK-CLASSIFY}
      - {start: 178, end: 178, checkpoint: CK-CLASSIFY}
      - {start: 180, end: 180, checkpoint: CK-HINTS}
      - {start: 182, end: 182, checkpoint: CK-CLASSIFY}
      - {start: 184, end: 184, checkpoint: CK-HINTS}
      - {start: 186, end: 188, checkpoint: CK-CLASSIFY}
      - {start: 190, end: 204, checkpoint: CK-RESET}
      - {start: 206, end: 208, checkpoint: IGNORE, reason: 验证规划章节导语}
      - {start: 210, end: 210, checkpoint: CK-BEATS}
      - {start: 212, end: 212, checkpoint: IGNORE, reason: 仅优先级列表标签}
      - {start: 214, end: 214, checkpoint: CK-BEATS}
      - {start: 215, end: 215, checkpoint: CK-CAPACITY}
      - {start: 216, end: 216, checkpoint: CK-UNUSED}
      - {start: 218, end: 221, checkpoint: IGNORE, reason: 测试架构小节标题、表列名及分隔符}
      - {start: 222, end: 222, checkpoint: CK-INGRESS}
      - {start: 223, end: 224, checkpoint: CK-BEATS}
      - {start: 225, end: 225, checkpoint: CK-OPEN-VERIFY}
      - {start: 227, end: 229, checkpoint: IGNORE, reason: 小节标题和分组锚记}
      - {start: 231, end: 231, checkpoint: CK-SOURCE}
      - {start: 233, end: 233, checkpoint: IGNORE, reason: 分组锚记}
      - {start: 235, end: 235, checkpoint: CK-CAPACITY}
      - {start: 236, end: 236, checkpoint: CK-BEATS}
      - {start: 237, end: 237, checkpoint: CK-HINTS}
      - {start: 239, end: 239, checkpoint: IGNORE, reason: 分组锚记}
      - {start: 241, end: 241, checkpoint: CK-RESET}
      - {start: 243, end: 246, checkpoint: IGNORE, reason: Testplan 标题及表列定义}
      - {start: 247, end: 247, checkpoint: CK-SOURCE}
      - {start: 248, end: 248, checkpoint: CK-CAPACITY}
      - {start: 249, end: 249, checkpoint: CK-LOAD}
      - {start: 250, end: 250, checkpoint: CK-BEATS}
      - {start: 251, end: 251, checkpoint: CK-HEADER}
      - {start: 252, end: 252, checkpoint: CK-DATA}
      - {start: 253, end: 253, checkpoint: CK-HINTS}
      - {start: 254, end: 254, checkpoint: CK-RESET}
      - {start: 255, end: 255, checkpoint: CK-WAIT-COVER}
      - {start: 257, end: 260, checkpoint: IGNORE, reason: 覆盖表标题及列定义}
      - {start: 261, end: 261, checkpoint: CK-CAPACITY}
      - {start: 262, end: 262, checkpoint: CK-LOAD}
      - {start: 263, end: 263, checkpoint: CK-BEATS}
      - {start: 264, end: 264, checkpoint: CK-HEADER}
      - {start: 265, end: 265, checkpoint: CK-DATA}
      - {start: 266, end: 266, checkpoint: CK-HINTS}
      - {start: 267, end: 267, checkpoint: CK-RESET}
      - {start: 269, end: 272, checkpoint: CK-OPEN-VERIFY}
      - {start: 273, end: 274, checkpoint: IGNORE, reason: 仅属性契约表列名和分隔符}
      - {start: 275, end: 276, checkpoint: CK-RESET}
      - {start: 277, end: 277, checkpoint: CK-BEATS}
      - {start: 278, end: 278, checkpoint: CK-OPEN-OBS}
      - {start: 280, end: 283, checkpoint: IGNORE, reason: 属性状态表标题、列名和分隔符}
      - {start: 284, end: 284, checkpoint: CK-SOURCE}
      - {start: 285, end: 285, checkpoint: CK-STALL}
      - {start: 286, end: 286, checkpoint: CK-HINTS}
      - {start: 287, end: 287, checkpoint: CK-RESET}
      - {start: 288, end: 288, checkpoint: CK-WAIT-COVER}
      - {start: 290, end: 292, checkpoint: CK-SOURCE}
      - {start: 294, end: 296, checkpoint: CK-BEATS}
      - {start: 298, end: 300, checkpoint: CK-WAIT-COVER}
      - {start: 302, end: 304, checkpoint: CK-OPEN-VERIFY}
      - {start: 306, end: 307, checkpoint: IGNORE, reason: 开放项表列名和分隔符}
      - {start: 308, end: 308, checkpoint: CK-OPEN-BIND}
      - {start: 309, end: 309, checkpoint: CK-OPEN-DOMAIN}
      - {start: 310, end: 310, checkpoint: CK-OPEN-ENV}
      - {start: 311, end: 311, checkpoint: CK-OPEN-OBS}
      - {start: 312, end: 312, checkpoint: CK-OPEN-VERIFY}
      - {start: 314, end: 317, checkpoint: IGNORE, reason: 签核表标题及列定义}
      - {start: 318, end: 318, checkpoint: CK-OPEN-BIND}
      - {start: 319, end: 321, checkpoint: CK-OPEN-VERIFY}
      - {start: 322, end: 322, checkpoint: IGNORE, reason: 仅标注文本 Draft 状态}
      - {start: 324, end: 324, checkpoint: CK-OPEN-BIND}
      - {start: 326, end: 327, checkpoint: IGNORE, reason: 接口表列名和分隔符}
      - {start: 328, end: 329, checkpoint: CK-RESET}
      - {start: 330, end: 330, checkpoint: CK-CAPACITY}
      - {start: 331, end: 331, checkpoint: CK-INGRESS}
      - {start: 332, end: 335, checkpoint: CK-UNUSED}
      - {start: 336, end: 336, checkpoint: CK-HEADER}
      - {start: 337, end: 346, checkpoint: CK-UNUSED}
      - {start: 347, end: 347, checkpoint: CK-DAMAGE}
      - {start: 348, end: 409, checkpoint: CK-UNUSED}
      - {start: 410, end: 410, checkpoint: CK-HEADER}
      - {start: 411, end: 411, checkpoint: CK-UNUSED}
      - {start: 412, end: 414, checkpoint: CK-HEADER}
      - {start: 415, end: 416, checkpoint: CK-UNUSED}
      - {start: 417, end: 418, checkpoint: CK-DATA}
      - {start: 419, end: 419, checkpoint: CK-HEADER}
      - {start: 420, end: 428, checkpoint: CK-UNUSED}
      - {start: 429, end: 429, checkpoint: CK-HEADER}
      - {start: 430, end: 430, checkpoint: CK-INGRESS}
      - {start: 431, end: 432, checkpoint: CK-BEATS}
      - {start: 433, end: 436, checkpoint: CK-HEADER}
      - {start: 437, end: 437, checkpoint: CK-DAMAGE}
      - {start: 438, end: 441, checkpoint: CK-HEADER}
      - {start: 442, end: 442, checkpoint: CK-BEATS}
      - {start: 443, end: 443, checkpoint: CK-HEADER}
      - {start: 444, end: 446, checkpoint: CK-DATA}
      - {start: 447, end: 447, checkpoint: CK-DAMAGE}
      - {start: 448, end: 463, checkpoint: CK-CLASSIFY}
      - {start: 464, end: 465, checkpoint: CK-HINTS}
      - {start: 467, end: 467, checkpoint: CK-INGRESS}
      - {start: 469, end: 471, checkpoint: CK-RESET}
      - {start: 473, end: 474, checkpoint: IGNORE, reason: 参数表列名和分隔符}
      - {start: 475, end: 475, checkpoint: CK-CAPACITY}
      - {start: 476, end: 476, checkpoint: CK-DATA}
      - {start: 477, end: 477, checkpoint: CK-HINTS}
      - {start: 478, end: 478, checkpoint: CK-OPEN-BIND}
      - {start: 480, end: 480, checkpoint: CK-RESET}
      - {start: 482, end: 483, checkpoint: IGNORE, reason: 状态表列名和分隔符}
      - {start: 484, end: 484, checkpoint: CK-BEATS}
      - {start: 485, end: 485, checkpoint: CK-DAMAGE}
      - {start: 486, end: 486, checkpoint: CK-DATA}
      - {start: 487, end: 487, checkpoint: CK-HINTS}
      - {start: 489, end: 491, checkpoint: CK-OPEN-BIND}
      - {start: 493, end: 495, checkpoint: IGNORE, reason: 文档控制表列名、分隔符及模板编号}
      - {start: 496, end: 497, checkpoint: CK-OPEN-BIND}
      - {start: 498, end: 498, checkpoint: IGNORE, reason: 仅当前文本 Draft 标签}
      - {start: 499, end: 504, checkpoint: CK-OPEN-BIND}
      - {start: 505, end: 506, checkpoint: IGNORE, reason: 图形数量及文档生成日期}
      - {start: 508, end: 509, checkpoint: IGNORE, reason: 范围审查表列名和分隔符}
      - {start: 510, end: 511, checkpoint: CK-OPEN-BIND}
      - {start: 512, end: 512, checkpoint: CK-OPEN-VERIFY}
      - {start: 513, end: 513, checkpoint: CK-DATA}
      - {start: 514, end: 518, checkpoint: CK-OPEN-BIND}
      - {start: 520, end: 521, checkpoint: IGNORE, reason: 证据索引列名及分隔符}
      - {start: 522, end: 522, checkpoint: CK-OPEN-BIND}
      - {start: 523, end: 523, checkpoint: CK-CAPACITY}
      - {start: 524, end: 524, checkpoint: CK-LOAD}
      - {start: 525, end: 525, checkpoint: CK-HEADER}
      - {start: 526, end: 526, checkpoint: CK-DATA}
      - {start: 527, end: 527, checkpoint: CK-HINTS}
      - {start: 528, end: 528, checkpoint: CK-RESET}
      - {start: 529, end: 529, checkpoint: CK-OPEN-BIND}
      - {start: 530, end: 533, checkpoint: CK-OPEN-OBS}
      - {start: 534, end: 536, checkpoint: CK-OPEN-BIND}
      - {start: 537, end: 538, checkpoint: CK-OPEN-VERIFY}
      - {start: 540, end: 541, checkpoint: IGNORE, reason: 版本变更表列名和分隔符}
      - {start: 542, end: 542, checkpoint: CK-OPEN-BIND}
      - {start: 543, end: 543, checkpoint: CK-LOAD}
      - {start: 545, end: 550, checkpoint: IGNORE, reason: 追溯索引标题、列名及分隔符}
      - {start: 551, end: 551, checkpoint: CK-SOURCE}
      - {start: 552, end: 552, checkpoint: CK-CAPACITY}
      - {start: 553, end: 553, checkpoint: CK-BEATS}
      - {start: 554, end: 554, checkpoint: CK-HINTS}
      - {start: 555, end: 555, checkpoint: CK-RESET}
      - {start: 557, end: 560, checkpoint: IGNORE, reason: 检查点索引标题、列名和分隔符}
      - {start: 561, end: 561, checkpoint: CK-SOURCE}
      - {start: 562, end: 562, checkpoint: CK-CAPACITY}
      - {start: 563, end: 563, checkpoint: CK-LOAD}
      - {start: 564, end: 564, checkpoint: CK-BEATS}
      - {start: 565, end: 565, checkpoint: CK-HEADER}
      - {start: 566, end: 566, checkpoint: CK-DATA}
      - {start: 567, end: 567, checkpoint: CK-HINTS}
      - {start: 568, end: 568, checkpoint: CK-RESET}
      - {start: 569, end: 569, checkpoint: CK-WAIT-COVER}
      - {start: 571, end: 571, checkpoint: IGNORE, reason: 附录总标题，各场景的行为标题分别关联}
      - {start: 573, end: 573, checkpoint: CK-LOAD}
      - {start: 575, end: 576, checkpoint: IGNORE, reason: 正常场景表列名和分隔符}
      - {start: 577, end: 579, checkpoint: CK-LOAD}
      - {start: 580, end: 580, checkpoint: CK-STALL}
      - {start: 581, end: 583, checkpoint: CK-LOAD}
      - {start: 585, end: 585, checkpoint: CK-CAPACITY}
      - {start: 587, end: 588, checkpoint: IGNORE, reason: 容量场景表列名及分隔符}
      - {start: 589, end: 595, checkpoint: CK-CAPACITY}
      - {start: 597, end: 597, checkpoint: CK-DATA}
      - {start: 599, end: 600, checkpoint: IGNORE, reason: 格式场景表列名及分隔符}
      - {start: 601, end: 606, checkpoint: CK-DATA}
      - {start: 608, end: 608, checkpoint: CK-HINTS}
      - {start: 610, end: 611, checkpoint: IGNORE, reason: 提示场景表列名及分隔符}
      - {start: 612, end: 614, checkpoint: CK-HINTS}
      - {start: 615, end: 615, checkpoint: CK-CLASSIFY}
      - {start: 617, end: 617, checkpoint: CK-HINTS}
      - {start: 619, end: 619, checkpoint: CK-RESET}
      - {start: 621, end: 622, checkpoint: IGNORE, reason: 恢复场景表列名及分隔符}
      - {start: 623, end: 629, checkpoint: CK-RESET}
      - {start: 631, end: 631, checkpoint: CK-OPEN-BIND}
  - path: inputs/rtl2spec/TXDAT_document_quality_review.md
    lines:
      - {start: 2, end: 2, checkpoint: IGNORE, reason: 质量报告总标题}
      - {start: 4, end: 9, checkpoint: CK-OPEN-BIND}
      - {start: 11, end: 11, checkpoint: IGNORE, reason: 无特定功能语义的源码发现栏目标题}
      - {start: 13, end: 14, checkpoint: IGNORE, reason: 源码发现表列名及分隔符}
      - {start: 15, end: 15, checkpoint: CK-CAPACITY}
      - {start: 16, end: 16, checkpoint: CK-LOAD}
      - {start: 17, end: 17, checkpoint: CK-BEATS}
      - {start: 18, end: 18, checkpoint: CK-HEADER}
      - {start: 19, end: 19, checkpoint: CK-DATA}
      - {start: 20, end: 20, checkpoint: CK-HINTS}
      - {start: 21, end: 21, checkpoint: CK-RESET}
      - {start: 23, end: 26, checkpoint: IGNORE, reason: 结构统计标题、列名及分隔符}
      - {start: 27, end: 28, checkpoint: CK-OPEN-OBS}
      - {start: 29, end: 29, checkpoint: CK-CAPACITY}
      - {start: 30, end: 33, checkpoint: CK-OPEN-VERIFY}
      - {start: 35, end: 36, checkpoint: IGNORE, reason: 开放项表列名及分隔符}
      - {start: 37, end: 37, checkpoint: CK-OPEN-BIND}
      - {start: 38, end: 38, checkpoint: CK-OPEN-DOMAIN}
      - {start: 39, end: 39, checkpoint: CK-OPEN-ENV}
      - {start: 40, end: 40, checkpoint: CK-OPEN-OBS}
      - {start: 41, end: 41, checkpoint: CK-OPEN-VERIFY}
      - {start: 43, end: 43, checkpoint: CK-OPEN-BIND}
      - {start: 45, end: 45, checkpoint: CK-OPEN-VERIFY}
      - {start: 47, end: 48, checkpoint: IGNORE, reason: 未执行验证表列名和分隔符}
      - {start: 49, end: 59, checkpoint: CK-OPEN-VERIFY}
      - {start: 61, end: 62, checkpoint: IGNORE, reason: 验收表列名及分隔符}
      - {start: 63, end: 63, checkpoint: CK-OPEN-BIND}
      - {start: 64, end: 66, checkpoint: CK-OPEN-VERIFY}
      - {start: 67, end: 67, checkpoint: IGNORE, reason: 仅标注文本 Draft 状态}
      - {start: 69, end: 69, checkpoint: CK-OPEN-OBS}
      - {start: 71, end: 71, checkpoint: CK-OPEN-VERIFY}
      - {start: 73, end: 80, checkpoint: IGNORE, reason: 来源索引标记、引言和列定义，具体 RTL 证据逐条关联}
      - {start: 81, end: 84, checkpoint: CK-OPEN-OBS}
      - {start: 86, end: 86, checkpoint: IGNORE, reason: 来源索引结束标记}
      - {start: 88, end: 88, checkpoint: CK-OPEN-BIND}
      - {start: 90, end: 90, checkpoint: IGNORE, reason: 签名附录开始标记}
      - {start: 92, end: 94, checkpoint: CK-OPEN-VERIFY}
      - {start: 96, end: 97, checkpoint: IGNORE, reason: 签名附录表列名及分隔符}
      - {start: 98, end: 98, checkpoint: CK-OPEN-BIND}
      - {start: 99, end: 99, checkpoint: CK-OPEN-OBS}
      - {start: 100, end: 100, checkpoint: CK-OPEN-VERIFY}
      - {start: 102, end: 102, checkpoint: IGNORE, reason: 签名附录结束标记}
```
