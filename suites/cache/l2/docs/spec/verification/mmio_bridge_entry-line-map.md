
# mmio_bridge_entry 来源逐行映射

## 来源身份与判定规则

以 `ut_project/results/input_inventory.json` 的 `document_mode=provided`、`document_paths` 与 `documents` 为准。两份文件按原字节的物理行编号，起止均包含。区间内非空行共享主要检查点或明确的排除理由，空行无义务。下方复合条款补表给出同一行的其余检查点及残余。逐行处置与补表合用于静态语义追溯，功能义务仍须分别满足其前态、比较和完成条件。

| 来源 | 物理行 | SHA-256 | 信用 |
| --- | --- | --- | --- |
| `inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md` | 588 | `6b667df0034c411b1cc6d1519a307f0cc4c00de9e7e4e17b9401d3cbc8526773` | RTL 派生行为与未执行验证建议 |
| `inputs/rtl2spec/MMIOBridgeEntry_document_quality_review.md` | 84 | `59d5d98b0809a5d5f41117c5a69e845514caa2c2b1b80ebbb4642fdb037f35a3` | 静态语义对照、取证身份及执行残余 |

`C-*` 均定位至 `../design/mmio_bridge_entry.md` 的唯一 design 合同。RTL2Spec 的 E-* 指向原取证视图。当前工作区 RTL 为 `inputs/rtl/MMIOBridgeEntry.sv`，其哈希与报告的捕获哈希一致。历史父级与 Generic 取证标签的边界见设计合同。CK 的 Assume、Assert、Cover 和 CASE/COV 行映射到拟议检查，不具断言编译、证明或动态执行信用。

```yaml
kind: line_map
dut: mmio_bridge_entry
sources:
  - path: inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md
    lines:
      - {start: 2, end: 6, checkpoint: IGNORE, reason: 文档标题与模板版本}
      - {start: 8, end: 10, checkpoint: C-PRESENT}
      - {start: 12, end: 14, checkpoint: C-LEGAL-INPUT}
      - {start: 16, end: 18, checkpoint: C-PROTOCOL-FIELDS}
      - {start: 20, end: 22, checkpoint: C-RELEASE}
      - {start: 24, end: 26, checkpoint: C-PARENT-PROGRESS}
      - {start: 28, end: 30, checkpoint: IGNORE, reason: 静态取证和执行范围摘要}
      - {start: 32, end: 34, checkpoint: C-PARENT-RETURN}
      - {start: 36, end: 40, checkpoint: C-PARENT-RETURN}
      - {start: 42, end: 45, checkpoint: C-ENTRY}
      - {start: 46, end: 46, checkpoint: C-TXREQ-EDGE}
      - {start: 47, end: 47, checkpoint: C-RELEASE}
      - {start: 48, end: 48, checkpoint: C-RESET-ISOLATION}
      - {start: 50, end: 53, checkpoint: IGNORE, reason: 通路表题与列头}
      - {start: 54, end: 55, checkpoint: C-RESET-LOCAL}
      - {start: 56, end: 56, checkpoint: C-ENTRY}
      - {start: 57, end: 57, checkpoint: C-CONSUME}
      - {start: 58, end: 58, checkpoint: C-TXREQ-EDGE}
      - {start: 59, end: 59, checkpoint: C-TXDAT-EDGE}
      - {start: 60, end: 60, checkpoint: C-RSP-GATE}
      - {start: 61, end: 61, checkpoint: C-RXDAT-EDGE}
      - {start: 62, end: 62, checkpoint: C-TXREQ-FIELDS}
      - {start: 63, end: 64, checkpoint: C-CREDIT-WAIT}
      - {start: 65, end: 65, checkpoint: C-RSP-RECEIPT}
      - {start: 66, end: 66, checkpoint: C-ENTRY}
      - {start: 68, end: 68, checkpoint: C-TXREQ-FIELDS}
      - {start: 70, end: 73, checkpoint: IGNORE, reason: 资源冲突表标题及列头}
      - {start: 74, end: 74, checkpoint: C-RELEASE}
      - {start: 75, end: 75, checkpoint: C-RSP-REWRITE}
      - {start: 76, end: 76, checkpoint: C-CREDIT-WAIT}
      - {start: 77, end: 77, checkpoint: C-RX-ERROR-PRIORITY}
      - {start: 79, end: 81, checkpoint: C-RESET-LOCAL}
      - {start: 83, end: 101, checkpoint: IGNORE, reason: 结构示意图重复 L50 至 L68 的通路及生产者责任，无新增条件}
      - {start: 103, end: 103, checkpoint: IGNORE, reason: 功能章节总标题}
      - {start: 105, end: 107, checkpoint: C-ENTRY}
      - {start: 109, end: 109, checkpoint: C-ENTRY-DIAG}
      - {start: 111, end: 115, checkpoint: C-ENTRY}
      - {start: 117, end: 117, checkpoint: C-TXREQ-FIELDS}
      - {start: 119, end: 119, checkpoint: C-LEGAL-INPUT}
      - {start: 121, end: 125, checkpoint: C-TXREQ-FIELDS}
      - {start: 127, end: 127, checkpoint: C-TXREQ-EDGE}
      - {start: 129, end: 133, checkpoint: C-TXREQ-FIELDS}
      - {start: 135, end: 135, checkpoint: C-PARENT-CREDIT-ID}
      - {start: 137, end: 139, checkpoint: C-RSP-GATE}
      - {start: 141, end: 141, checkpoint: C-RSP-WRITE}
      - {start: 143, end: 149, checkpoint: C-RSP-GATE}
      - {start: 151, end: 151, checkpoint: IGNORE, reason: 静态证据索引见附录 C}
      - {start: 153, end: 159, checkpoint: C-CREDIT-WAIT}
      - {start: 161, end: 161, checkpoint: C-REISSUE}
      - {start: 163, end: 163, checkpoint: C-CREDIT-WAIT}
      - {start: 165, end: 165, checkpoint: C-REISSUE}
      - {start: 167, end: 167, checkpoint: C-PARENT-CREDIT-ID}
      - {start: 169, end: 171, checkpoint: C-TXDAT-EDGE}
      - {start: 173, end: 173, checkpoint: C-TXDAT-BYTES}
      - {start: 175, end: 177, checkpoint: C-TXDAT-EDGE}
      - {start: 179, end: 181, checkpoint: C-TXDAT-BYTES}
      - {start: 183, end: 183, checkpoint: IGNORE, reason: 静态证据索引见附录 C}
      - {start: 185, end: 187, checkpoint: C-RXDAT-EDGE}
      - {start: 189, end: 189, checkpoint: C-RX-ERROR-PRIORITY}
      - {start: 191, end: 191, checkpoint: C-RXDAT-LANE}
      - {start: 193, end: 193, checkpoint: C-RXDAT-EDGE}
      - {start: 195, end: 197, checkpoint: C-RX-ERROR-SOURCES}
      - {start: 199, end: 199, checkpoint: IGNORE, reason: 静态证据索引见附录 C}
      - {start: 201, end: 205, checkpoint: C-PRESENT}
      - {start: 207, end: 207, checkpoint: C-RELEASE}
      - {start: 209, end: 211, checkpoint: C-CONSUME}
      - {start: 213, end: 213, checkpoint: C-RELEASE}
      - {start: 215, end: 215, checkpoint: C-PARENT-RETURN}
      - {start: 217, end: 225, checkpoint: C-RESET-LOCAL}
      - {start: 227, end: 227, checkpoint: C-RESET-ISOLATION}
      - {start: 229, end: 229, checkpoint: IGNORE, reason: Generic 初始化宏为静态配方事实。原生构建后核对配置，运行时复位另见 C-RESET-LOCAL}
      - {start: 231, end: 231, checkpoint: C-RESET-ISOLATION}
      - {start: 233, end: 235, checkpoint: IGNORE, reason: 验证策略章节标题}
      - {start: 237, end: 237, checkpoint: C-RELEASE}
      - {start: 239, end: 243, checkpoint: IGNORE, reason: 测试计划优先级说明，无新增功能判据}
      - {start: 245, end: 248, checkpoint: IGNORE, reason: 验证架构表标题与列头}
      - {start: 249, end: 249, checkpoint: C-LEGAL-INPUT}
      - {start: 250, end: 250, checkpoint: C-RESET-LOCAL}
      - {start: 251, end: 251, checkpoint: C-CONSUME}
      - {start: 252, end: 252, checkpoint: IGNORE, reason: formal harness 计划工件未实现或编译，后续属性语义逐条映射}
      - {start: 254, end: 256, checkpoint: IGNORE, reason: 分组章节及分类标记}
      - {start: 258, end: 258, checkpoint: C-LEGAL-INPUT}
      - {start: 259, end: 259, checkpoint: C-ENTRY}
      - {start: 261, end: 261, checkpoint: IGNORE, reason: FG 分类标记}
      - {start: 263, end: 263, checkpoint: C-TXREQ-FIELDS}
      - {start: 264, end: 264, checkpoint: C-RSP-GATE}
      - {start: 266, end: 266, checkpoint: IGNORE, reason: FG 分类标记}
      - {start: 268, end: 268, checkpoint: C-CREDIT-WAIT}
      - {start: 269, end: 269, checkpoint: C-RESET-LOCAL}
      - {start: 271, end: 274, checkpoint: IGNORE, reason: Testplan 标题及列头}
      - {start: 275, end: 275, checkpoint: C-LEGAL-INPUT}
      - {start: 276, end: 276, checkpoint: C-ENTRY}
      - {start: 277, end: 277, checkpoint: C-TXDAT-BYTES}
      - {start: 278, end: 278, checkpoint: C-RSP-GATE}
      - {start: 279, end: 279, checkpoint: C-RSP-GATE}
      - {start: 280, end: 280, checkpoint: C-CREDIT-WAIT}
      - {start: 281, end: 281, checkpoint: C-RESET-LOCAL}
      - {start: 283, end: 286, checkpoint: IGNORE, reason: 覆盖摘要标题及列头}
      - {start: 287, end: 287, checkpoint: C-RSP-WRITE}
      - {start: 288, end: 288, checkpoint: C-TXDAT-BYTES}
      - {start: 289, end: 289, checkpoint: C-RSP-GATE}
      - {start: 290, end: 290, checkpoint: C-RX-ERROR-SOURCES}
      - {start: 291, end: 291, checkpoint: C-CREDIT-WAIT}
      - {start: 292, end: 292, checkpoint: C-RESET-LOCAL}
      - {start: 294, end: 299, checkpoint: IGNORE, reason: 形式化章节标题及边界表列头}
      - {start: 300, end: 300, checkpoint: C-RESET-LOCAL}
      - {start: 301, end: 301, checkpoint: C-LEGAL-INPUT}
      - {start: 302, end: 302, checkpoint: C-PARENT-PROGRESS}
      - {start: 303, end: 303, checkpoint: C-RSP-GATE}
      - {start: 305, end: 308, checkpoint: IGNORE, reason: 属性状态表标题及列头}
      - {start: 309, end: 309, checkpoint: C-LEGAL-INPUT}
      - {start: 310, end: 310, checkpoint: C-RELEASE}
      - {start: 311, end: 311, checkpoint: C-TXREQ-FIELDS}
      - {start: 312, end: 313, checkpoint: C-RSP-GATE}
      - {start: 314, end: 314, checkpoint: C-CREDIT-WAIT}
      - {start: 315, end: 315, checkpoint: C-RESET-LOCAL}
      - {start: 317, end: 319, checkpoint: C-LEGAL-INPUT}
      - {start: 321, end: 321, checkpoint: IGNORE, reason: Assert 子标题，具体性质逐行归属}
      - {start: 323, end: 323, checkpoint: C-RELEASE}
      - {start: 324, end: 324, checkpoint: C-TXDAT-EDGE}
      - {start: 325, end: 325, checkpoint: C-RX-ERROR-PRIORITY}
      - {start: 326, end: 326, checkpoint: C-CREDIT-WAIT}
      - {start: 327, end: 327, checkpoint: C-RESET-LOCAL}
      - {start: 329, end: 331, checkpoint: C-RSP-GATE}
      - {start: 333, end: 338, checkpoint: IGNORE, reason: 签核与开放表标题及列头}
      - {start: 339, end: 339, checkpoint: IGNORE, reason: 当前源与父级生成绑定待收据，设计合同 OPEN-PROVENANCE 承接}
      - {start: 340, end: 340, checkpoint: C-LEGAL-INPUT}
      - {start: 341, end: 341, checkpoint: C-PARENT-RETURN}
      - {start: 342, end: 352, checkpoint: IGNORE, reason: OPEN-VERIFICATION 和文档签核状态，当前无运行或证明义务已关闭}
      - {start: 354, end: 357, checkpoint: IGNORE, reason: 端口表标题及列头}
      - {start: 358, end: 359, checkpoint: C-RESET-LOCAL}
      - {start: 360, end: 370, checkpoint: C-ENTRY}
      - {start: 371, end: 371, checkpoint: C-CONSUME}
      - {start: 372, end: 378, checkpoint: C-PRESENT}
      - {start: 379, end: 380, checkpoint: C-TXREQ-EDGE}
      - {start: 381, end: 389, checkpoint: C-TXREQ-FIELDS}
      - {start: 390, end: 391, checkpoint: C-TXDAT-EDGE}
      - {start: 392, end: 401, checkpoint: C-TXDAT-BYTES}
      - {start: 402, end: 402, checkpoint: C-RSP-GATE}
      - {start: 403, end: 403, checkpoint: C-RSP-WRITE}
      - {start: 404, end: 404, checkpoint: C-RSP-GATE}
      - {start: 405, end: 405, checkpoint: C-RX-ERROR-SOURCES}
      - {start: 406, end: 406, checkpoint: C-RSP-WRITE}
      - {start: 407, end: 407, checkpoint: C-CREDIT-WAIT}
      - {start: 408, end: 408, checkpoint: C-RSP-WRITE}
      - {start: 409, end: 410, checkpoint: C-RXDAT-EDGE}
      - {start: 411, end: 411, checkpoint: C-RX-ERROR-SOURCES}
      - {start: 412, end: 412, checkpoint: C-RXDAT-LANE}
      - {start: 413, end: 414, checkpoint: C-RX-ERROR-SOURCES}
      - {start: 415, end: 415, checkpoint: C-TXREQ-FIELDS}
      - {start: 416, end: 419, checkpoint: C-CREDIT-WAIT}
      - {start: 420, end: 420, checkpoint: C-RSP-RECEIPT}
      - {start: 421, end: 421, checkpoint: C-ENTRY}
      - {start: 423, end: 423, checkpoint: C-PROTOCOL-FIELDS}
      - {start: 425, end: 431, checkpoint: IGNORE, reason: 参数表标题、列头与无覆盖参数的静态配置身份}
      - {start: 432, end: 432, checkpoint: C-TXDAT-BYTES}
      - {start: 433, end: 438, checkpoint: IGNORE, reason: 初始化宏静态配置和编码表表头。原生构建时再核宏}
      - {start: 439, end: 439, checkpoint: C-ENTRY}
      - {start: 440, end: 440, checkpoint: C-RSP-RECEIPT}
      - {start: 441, end: 441, checkpoint: C-CREDIT-WAIT}
      - {start: 442, end: 442, checkpoint: C-PRESENT}
      - {start: 444, end: 473, checkpoint: IGNORE, reason: 文档控制、验证排除范围、捕获身份、预处理配方与证据表头。另见 OPEN-PROVENANCE 与 OPEN-VERIFICATION}
      - {start: 474, end: 474, checkpoint: IGNORE, reason: E-RTL-PORTS 是端口取证索引，端口行为按 L358 至 L421 映射}
      - {start: 475, end: 475, checkpoint: C-ENTRY}
      - {start: 476, end: 476, checkpoint: C-TXDAT-BYTES}
      - {start: 477, end: 477, checkpoint: C-RESET-LOCAL}
      - {start: 478, end: 478, checkpoint: C-RSP-WRITE}
      - {start: 479, end: 479, checkpoint: C-RX-ERROR-SOURCES}
      - {start: 480, end: 481, checkpoint: IGNORE, reason: 宏和 initial 证据索引，运行时复位资格另由 C-RESET-LOCAL 规划}
      - {start: 482, end: 482, checkpoint: C-PRESENT}
      - {start: 483, end: 483, checkpoint: C-TXREQ-FIELDS}
      - {start: 484, end: 484, checkpoint: C-TXDAT-BYTES}
      - {start: 485, end: 485, checkpoint: C-CREDIT-WAIT}
      - {start: 486, end: 493, checkpoint: IGNORE, reason: manifest、派工、历史样本和接入状态的取证索引，无新增可观察功能。对应边界已登记}
      - {start: 495, end: 498, checkpoint: IGNORE, reason: 文档版本变更记录，实际补充的诊断见正文及场景行}
      - {start: 500, end: 505, checkpoint: IGNORE, reason: 附录 D 标题及追溯表列头}
      - {start: 506, end: 506, checkpoint: C-LEGAL-INPUT}
      - {start: 507, end: 507, checkpoint: C-ENTRY}
      - {start: 508, end: 508, checkpoint: C-TXREQ-EDGE}
      - {start: 509, end: 509, checkpoint: C-RSP-GATE}
      - {start: 510, end: 510, checkpoint: C-CREDIT-WAIT}
      - {start: 511, end: 511, checkpoint: C-RESET-LOCAL}
      - {start: 513, end: 516, checkpoint: IGNORE, reason: CK 追溯表标题及列头}
      - {start: 517, end: 517, checkpoint: C-LEGAL-INPUT}
      - {start: 518, end: 518, checkpoint: C-RELEASE}
      - {start: 519, end: 519, checkpoint: C-TXREQ-FIELDS}
      - {start: 520, end: 521, checkpoint: C-RSP-GATE}
      - {start: 522, end: 522, checkpoint: C-REISSUE}
      - {start: 523, end: 523, checkpoint: C-RESET-LOCAL}
      - {start: 525, end: 525, checkpoint: IGNORE, reason: 附录 E 总标题}
      - {start: 527, end: 527, checkpoint: C-PRESENT}
      - {start: 529, end: 530, checkpoint: IGNORE, reason: CASE-NORMAL 表列头}
      - {start: 531, end: 531, checkpoint: C-ENTRY}
      - {start: 533, end: 533, checkpoint: C-LEGAL-INPUT}
      - {start: 535, end: 535, checkpoint: C-RSP-RECEIPT}
      - {start: 536, end: 536, checkpoint: C-RSP-WRITE}
      - {start: 537, end: 539, checkpoint: C-RELEASE}
      - {start: 541, end: 541, checkpoint: C-ENTRY}
      - {start: 543, end: 544, checkpoint: IGNORE, reason: CASE-BOUNDARY 表列头}
      - {start: 545, end: 545, checkpoint: C-TXDAT-EDGE}
      - {start: 546, end: 546, checkpoint: C-RSP-GATE}
      - {start: 548, end: 550, checkpoint: C-ENTRY}
      - {start: 551, end: 551, checkpoint: C-RSP-GATE}
      - {start: 552, end: 552, checkpoint: C-RELEASE}
      - {start: 553, end: 553, checkpoint: C-ENTRY-DIAG}
      - {start: 554, end: 556, checkpoint: C-RSP-GATE}
      - {start: 558, end: 558, checkpoint: C-REISSUE}
      - {start: 560, end: 561, checkpoint: IGNORE, reason: CASE-RECOVERY 表列头}
      - {start: 562, end: 562, checkpoint: C-CREDIT-WAIT}
      - {start: 563, end: 563, checkpoint: C-RESET-LOCAL}
      - {start: 565, end: 565, checkpoint: C-RESET-ISOLATION}
      - {start: 567, end: 567, checkpoint: C-CREDIT-WAIT}
      - {start: 568, end: 569, checkpoint: C-RESET-LOCAL}
      - {start: 571, end: 571, checkpoint: C-RESET-LOCAL}
      - {start: 573, end: 573, checkpoint: C-RX-ERROR-SOURCES}
      - {start: 575, end: 576, checkpoint: IGNORE, reason: CASE-ERROR 表列头}
      - {start: 577, end: 577, checkpoint: C-RX-ERROR-SOURCES}
      - {start: 578, end: 578, checkpoint: C-RX-ERROR-PRIORITY}
      - {start: 580, end: 580, checkpoint: C-RXDAT-LANE}
      - {start: 582, end: 582, checkpoint: C-RX-ERROR-SOURCES}
      - {start: 583, end: 583, checkpoint: C-RX-ERROR-PRIORITY}
      - {start: 584, end: 584, checkpoint: C-RXDAT-EDGE}
      - {start: 586, end: 586, checkpoint: C-RX-ERROR-SOURCES}
      - {start: 588, end: 588, checkpoint: IGNORE, reason: RTL2Spec 文档标识与证据指纹元数据}
  - path: inputs/rtl2spec/MMIOBridgeEntry_document_quality_review.md
    lines:
      - {start: 2, end: 9, checkpoint: IGNORE, reason: 报告标题与静态输入基线，当前父级绑定另留 OPEN-PROVENANCE}
      - {start: 11, end: 14, checkpoint: IGNORE, reason: 源码复核表标题及列头}
      - {start: 15, end: 15, checkpoint: C-ENTRY}
      - {start: 16, end: 16, checkpoint: C-TXREQ-FIELDS}
      - {start: 17, end: 17, checkpoint: C-RSP-GATE}
      - {start: 18, end: 18, checkpoint: C-CREDIT-WAIT}
      - {start: 19, end: 19, checkpoint: C-TXDAT-EDGE}
      - {start: 20, end: 20, checkpoint: C-RX-ERROR-PRIORITY}
      - {start: 21, end: 21, checkpoint: C-PRESENT}
      - {start: 22, end: 22, checkpoint: C-RESET-LOCAL}
      - {start: 24, end: 35, checkpoint: IGNORE, reason: P/FG/FC/CK 与事实计数是结构统计，asserted 指取证赋值，非属性证明}
      - {start: 37, end: 41, checkpoint: IGNORE, reason: 开放表头及取证配置绑定限制，由设计合同 OPEN-PROVENANCE 承接}
      - {start: 42, end: 42, checkpoint: C-LEGAL-INPUT}
      - {start: 43, end: 43, checkpoint: C-PARENT-RETURN}
      - {start: 44, end: 60, checkpoint: IGNORE, reason: 未执行验证与验收范围说明，保留 OPEN-VERIFICATION，无功能结果供比较}
      - {start: 62, end: 72, checkpoint: IGNORE, reason: 相关文件标记与取证元数据，当前没有相关模块源码}
      - {start: 74, end: 84, checkpoint: IGNORE, reason: 自动验收为结构与静态对照，动态及属性结果 Unrun}
```

## 复合条款的补充归属

“正文”与“质量”分别指上表两份盘点原件。每格列出主要关联及同一条款中的独立检查；其中的 `OPEN-*` 仍按设计合同取得证据。表内范围引用原物理行。

| 原件及条款 | 同一行或段落中需分别检查的义务 |
| --- | --- |
| 正文 L8–26、L40、L44–48、L54–68 | 入口冻结、分类与无旁路 `C-ENTRY`，发送和数据通道各自握手 `C-TXREQ-EDGE`、`C-TXDAT-EDGE`、`C-RXDAT-EDGE`，返回仅看后果 `C-RSP-GATE`，ID 实时性 `C-TXREQ-FIELDS`，读等待和信用电平 `C-RSP-RECEIPT`、`C-CREDIT-WAIT`，同笔重发 `C-REISSUE`，结果三阶段 `C-PRESENT`、`C-CONSUME`、`C-RELEASE`。上游保持、父级路由、调度和复位前后交接见 `C-LEGAL-INPUT`、`C-PARENT-RETURN`、`C-PARENT-PROGRESS`、`C-RESET-LOCAL`、`C-RESET-ISOLATION`。 |
| 正文 L74–81 | 最大一笔及禁止释放直通 `C-ENTRY`、`C-RELEASE`，元数据覆盖 `C-RSP-REWRITE`，同沿授予及等待 `C-CREDIT-WAIT`，denied 与 corrupt 分开比较 `C-RX-ERROR-PRIORITY`。L81 的三类背压及回执/DAT 同拍分别归 `C-TXREQ-EDGE`、`C-TXDAT-EDGE`、`C-CONSUME`、`C-RSP-RECEIPT`。复位资格和无效值范围由 `C-RESET-LOCAL` 承接。 |
| 正文 L105–135 | L109 的 0x4/0x0/0x1 分类与请求锁存归 `C-ENTRY`，其它码早响应归 `C-ENTRY-DIAG`，两次独立接受归 `C-ENTRY-DIAG` 和 `C-RELEASE`。L111–115 的首发边沿归 `C-TXREQ-EDGE`。L117 的固定 MM/NC 和尺寸由 `C-TXREQ-FIELDS`、`C-TXDAT-BYTES`、`C-RXDAT-LANE` 使用。L127–131 的首发信用字段、同一身份重发、阻塞 ID 跟随、复位分别归 `C-TXREQ-FIELDS`、`C-REISSUE`、`C-PARENT-CREDIT-ID`、`C-RESET-LOCAL`。 |
| 正文 L139–149 | L141 的完成/DBID 选择与 0x5 双作用归 `C-RSP-WRITE`，完成错误归 `C-RX-ERROR-SOURCES`，0x8 归 `C-RSP-RECEIPT`，0x3 归 `C-CREDIT-WAIT`，未命中归 `C-RSP-GATE`。L143 的写资格、响应、等待、信用分别看 `C-TXDAT-EDGE`、`C-PRESENT`、`C-RSP-RECEIPT`、`C-CREDIT-WAIT`。L145–149 的早到、分拍、整体门控、重复与身份分别连 `C-RSP-GATE`、`C-RSP-WRITE`、`C-RSP-REWRITE`、`C-PARENT-RETURN`，无固定超时承诺留 `C-PARENT-PROGRESS`。 |
| 正文 L155–167 | L157–163 的键、查询、同沿及跨沿、前置授信分别查 `C-CREDIT-WAIT`，跨发送边沿和重发原身份查 `C-TXREQ-EDGE`、`C-REISSUE`，实时 ID、grant 匹配和无进展承诺归 `C-PARENT-CREDIT-ID`、`C-PARENT-PROGRESS`。复位撤销查询和重发归 `C-RESET-LOCAL`。 |
| 正文 L171–181、L403、L478 | 写 beat 资格、背压接受和纯完成同沿归 `C-TXDAT-EDGE`，所有公开写字段及零 mask 归 `C-TXDAT-BYTES`，与上游条件归 `C-PRESENT`。L177–179 的重复改写、生产禁止条件和复位取消分别归 `C-RSP-REWRITE`、`C-PARENT-RETURN`、`C-RESET-LOCAL`。L403 的 RetryAck 与 DBID 共享源 ID 写入。结合 L478 的元数据索引，信用键由 `C-CREDIT-WAIT` 核对，共享源 ID 对阻塞写的影响由 `C-RSP-REWRITE` 核对。 |
| 正文 L187–197 | L189 的数据接收归 `C-RXDAT-EDGE`，错误来源归 `C-RX-ERROR-SOURCES`，同沿与跨沿累积归 `C-RX-ERROR-PRIORITY`。L191 的 64 位与全拍校验分别归 `C-RXDAT-LANE`、`C-RX-ERROR-SOURCES`。L193 的回执相位归 `C-RSP-RECEIPT`，L195 的早投递、跨类并发、后继清错和复位资格分别归 `C-RXDAT-EDGE`、`C-RX-ERROR-PRIORITY`、`C-RX-ERROR-SOURCES`、`C-RESET-LOCAL`。 |
| 正文 L203–215 | `C-PRESENT` 查读写分支和有效字段，`C-PROTOCOL-FIELDS` 承接非读 data 的实际消费语义。L207–211 分查呈现、消费、释放及 B 接受，联结 `C-RSP-RECEIPT`、`C-CONSUME`、`C-RELEASE`。阻塞稳定与冲突异常分别连 `C-CONSUME`、`C-RSP-REWRITE`、`C-PARENT-RETURN`。复位撤销未消费结果归 `C-RESET-LOCAL`。 |
| 正文 L219–231 | `C-RESET-LOCAL` 查沿间资格撤销、复位期入口双高和新事务恢复，`C-RESET-ISOLATION` 承接旧包、跨层终态及世代隔离。未复位存储的赋值和初始化宏由 RTL 静态复核及后续原生配方复查承接，无效字段值无功能比较信用。 |
| 正文 L237、L249–251、L258–269、L275–292 | 监视按设计合同的五类边沿和 valid-only 投递。CK-INPUT 关联 `C-LEGAL-INPUT`、`C-PARENT-CREDIT-ID`、`C-PARENT-RETURN`；CK-ENTRY 关联 `C-ENTRY`、`C-RELEASE`；CK-TARGET 关联 `C-TXREQ-EDGE`、`C-TXREQ-FIELDS`、`C-TXDAT-EDGE`、`C-TXDAT-BYTES`；CK-RETURN 关联 `C-RSP-GATE`、`C-RSP-WRITE`、`C-RSP-RECEIPT`、`C-RXDAT-EDGE`、`C-RXDAT-LANE`、`C-RX-ERROR-SOURCES`、`C-RX-ERROR-PRIORITY`、`C-PRESENT`、`C-CONSUME`、`C-RELEASE`；CK-COVER-WAIT 关联 `C-RSP-GATE`、`C-RSP-RECEIPT`、`C-RELEASE`；CK-CREDIT 关联 `C-CREDIT-WAIT`、`C-REISSUE`；CK-RESET 关联 `C-RESET-LOCAL`、`C-RESET-ISOLATION`。COV 行沿用这些约束及候选分箱，输入合法性、实际命中和关闭须后续证据。 |
| 正文 L300–331、L506–523 | 正式属性按上行各 CK 归属。L303 的端口绑定只允许公开历史判断。L319 的入口与 RXDAT 等待保持、固定 ID、返回归属和防改写、复位静默与旧包隔离，分别由 `C-LEGAL-INPUT`、`C-PARENT-CREDIT-ID`、`C-PARENT-RETURN`、`C-RESET-ISOLATION` 承接，仍需真实生产者和父级合同。L324 同时要求 `C-TXREQ-EDGE`、`C-TXREQ-FIELDS`、`C-TXDAT-EDGE`、`C-TXDAT-BYTES`，其中 TXDAT 与纯完成 RSP 同沿的独立记账由 `C-TXDAT-EDGE` 核对。L331 分别用 `C-RSP-GATE`、`C-RSP-RECEIPT` 的已发送且欠回执窗口和 `C-CREDIT-WAIT` 的有效查询且 grant 低窗口。两种有效等待与完成类分箱分别取样，完成类仍须实际握手与比较。全部属性保留 Planned/OPEN。 |
| 正文 L32–40、L339–344、L423、L432、L475–485 | 合法域与完整字段 `C-LEGAL-INPUT`、`C-PROTOCOL-FIELDS`，集成等待、信用、ID 和隔离 `C-PARENT-RETURN`、`C-PARENT-CREDIT-ID`、`C-PARENT-PROGRESS`、`C-RESET-ISOLATION`。端口声明由实际 RTL 复核，其中四 lane 几何另由 `C-RXDAT-LANE`、`C-TXDAT-BYTES` 使用。E-* 索引中的读码、返回、错误和复位按对应 P-* 的判据，静态赋值无新增行为信用。 |
| 正文 L531–539 | `C-LEGAL-INPUT` 查样本前提，`C-ENTRY`、`C-TXREQ-EDGE` 查实际接受，`C-RSP-RECEIPT`、`C-RXDAT-LANE` 区分读，`C-RSP-WRITE`、`C-TXDAT-EDGE`、`C-TXDAT-BYTES` 区分写，最后由 `C-PRESENT`、`C-CONSUME`、`C-RELEASE` 对账。 |
| 正文 L545–556 | 满槽及两发送通道边沿 `C-ENTRY`、`C-TXREQ-EDGE`、`C-TXDAT-EDGE`，属性和数据边值 `C-TXREQ-FIELDS`、`C-TXDAT-BYTES`，早到/无返回/空选择 `C-RSP-GATE`，0xF 与 ID 跟随分别由 `C-ENTRY-DIAG`、`C-TXREQ-FIELDS`，等待到消费及释放分查 `C-CONSUME`、`C-RELEASE`。 |
| 正文 L562–571 | 同沿、延后、早脉冲、未给信用归 `C-CREDIT-WAIT`，真实重发接受归 `C-REISSUE`，新事务及复位期 valid 归 `C-RESET-LOCAL`，旧包在父级隔离归 `C-RESET-ISOLATION`。 |
| 正文 L577–586 | 单错、未选 lane、并发优先级及分拍黏滞分别归 `C-RX-ERROR-SOURCES`、`C-RX-ERROR-PRIORITY`，早 DAT 和干净补送归 `C-RXDAT-EDGE`，候选读 data 和消费分别归 `C-RXDAT-LANE`、`C-CONSUME`。 |
| 质量 L15–18 | L15 的无入口旁路、其它码和双接受释放 `C-ENTRY`、`C-ENTRY-DIAG`、`C-RELEASE`。L16 的锁存属性、实时 ID、稳定前提 `C-TXREQ-FIELDS`、`C-PARENT-CREDIT-ID`。L17 的早到、空选择、合并解码 `C-RSP-GATE`、`C-RSP-WRITE`。L18 的信用键、同沿/跨沿/早到及重发 `C-CREDIT-WAIT`、`C-REISSUE`。 |
| 质量 L19–22 | L19 的 DBID、同沿、lane/parity/poison 和重复改写 `C-TXDAT-EDGE`、`C-TXDAT-BYTES`、`C-RSP-REWRITE`。L20 的数据早到、独立错误及优先级 `C-RXDAT-EDGE`、`C-RX-ERROR-SOURCES`、`C-RX-ERROR-PRIORITY`。L21 的呈现、消费、释放及非读 data 语义 `C-PRESENT`、`C-CONSUME`、`C-RELEASE`、`C-PROTOCOL-FIELDS`。L22 的异步资格、新事务、复位期 valid 和系统隔离 `C-RESET-LOCAL`、`C-RESET-ISOLATION`，Generic 初始化为静态配置项。 |
| 质量 L41–44、L76–82 | 取证边界、合法域、完整字段、返回归属、信用、进展及取消仍按 `OPEN-PROVENANCE`、`C-LEGAL-INPUT`、`C-PROTOCOL-FIELDS`、`C-PARENT-RETURN`、`C-PARENT-CREDIT-ID`、`C-PARENT-PROGRESS`、`C-RESET-ISOLATION` 跟踪。L80–81 的 Pass 只覆盖来源文档结构、精确端口及静态赋值引用。L82 的执行状态为 Unrun，UT 中的实际行为、属性与覆盖证据仍由 `OPEN-VERIFICATION` 跟踪。 |
