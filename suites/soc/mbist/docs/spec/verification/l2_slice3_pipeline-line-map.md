
# l2_slice3_pipeline 来源逐行追溯

本表覆盖 provided 盘点的两份文档，共 438 条非空物理行。原文的检查属性、分箱和场景均沿用原有计划状态。关联指向同一设计主规格中的检查点。输入的功能陈述来自当前捕获和静态源码复核，产品语义依其独立合同确认。输入盘点 (归档路径：`../../../results/input_inventory.json`) · [设计主规格](../design/l2_slice3_pipeline.md)

| 来源 | 非空行 | SHA-256 |
| --- | ---: | --- |
| RTL2Spec 设计文档 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md`) | 382 | `978ceaa200ce3bcb05256c625a9cbb31185ccfeeb36de4bbb27f13a432e6174b` |
| RTL2Spec 质量复核 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_document_quality_review.md`) | 56 | `b07fa35e34db72599178482d0a170bbc1bcd46fe431111d1290284c1a15ef967` |

## 多项陈述与证据限制

机器映射对每行登记一个代表性检查点。下表补充同一行其余检查点，首项对应机器条目。物理行有处置只证明可追溯。产品相关 OPEN 需要各自独立的合法激励、oracle 和跨边界观测。

- **选择与载荷**。设计第 117、119、123、135、137、139 行涉及各自条件。沿前入口全选或命中请求决定是否采样，沿后保存选择控制地址与操作资格的传播，请求始终单独采样。相同域外请求分别比较空选和已选。活动 00 可切路并清资格，地址仍取旧载荷。两个地址各按路宽核对，掩码和写字在无传播资格时仍持续呈现。
- **接口表**。设计第 326–360 行用对应检查点逐项追溯 35 个端口，源行依次为原始 RTL 第 47–81 行。第 344–346、348、355–357、359 行在一个端口行内包含两路规则，故同时指路 0 和路 1 的位宽检查。第 338 行的 148 位物理输出由返回检查点承担，消费握手及有效性由 OPEN-RETURN-01 承接。
- **ACK 与等待**。设计第 155、159、241、244、254、257、513–515 行分别追踪实时真值、已采样请求相位、未选路、空选及双路历史。规格复核后，四种选择历史均交叉已采样请求 0/1 和四种子 ACK。有效等待先证实所选路请求和操作资格，然后比较一拍或多拍的 ACK 低与可重采载荷。对真实目标的接受、提交、阵列完成和应答上界保留 OPEN-ACK-01。
- **读回与复位**。设计第 169–179、187–199、523–543 行的沿前选源、宽度适配、空选取零和沿间保持各有检查点。复位中的读字结论需要已建立的非零历史和明确的活动/非活动沿，冷启动留空。已捕获的初始化分支只支持对应预处理视图。实际宏、平台释放、在途处置和首笔有效结果分别保留执行与平台证据义务。
- **待执行工件**。设计第 218–222、239–258、278–285、315–319 行分别追踪计划的设施、检查、分箱、属性与签核。功能分箱要求相关比较通过及前态成立，Formal / assertion、覆盖与回归保留原有执行状态。质量复核第 44–52、56、72、76–78 行的文档核对 Pass 与执行 Unrun 分别引用。
- **机器复核限制**。质量复核第 26–30 行记录 28 条赋值事实及两个 `SPEC_ARTIFACT_INVALID` 对象。活动式与含异步复位事件的 arrayReg 采样由原报告人工复核，保留其对活动条件、选择保持、载荷和复位的适用范围。静态事实不补齐控制器、目标、平台或运行证据。
- **生产来源**。设计第 305–309、399–411 行及质量复核第 34–38 行保留五项 OPEN 的职责，并限定绑零、目标连线及 ACK 来自 reqReg 的旁证只适用于指定基线。父级和目标原始源码未纳入采集，关闭条件见设计主规格中对应 OPEN 条目。

### 设计文档的补充关联

| 物理行 | 检查点 |
| --- | --- |
| 10 | `C-L2S3-SEL-HIT`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01` |
| 14 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-SAMPLE` |
| 15 | `C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01` |
| 16 | `C-L2S3-RESET-CMD`、`C-L2S3-RETURN-PHASE`、`C-L2S3-OPEN-RESET-01` |
| 20 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-OPEN-ACK-01` |
| 21 | `C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-OPEN-RETURN-01` |
| 25 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL` |
| 26 | `C-L2S3-SEL-ALL`、`C-L2S3-SEL-HIT`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-EMPTY` |
| 30 | `C-L2S3-REQ-BROADCAST`、`C-L2S3-SEL-HIT`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD` |
| 31 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-SEL-HIT`、`C-L2S3-PAY-HOLD`、`C-L2S3-RETURN-HOLD`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-RETURN-01` |
| 35 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01` |
| 39 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01`、`C-L2S3-OPEN-EXEC-01` |
| 45 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-SEL-HIT`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RESET-CMD`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01` |
| 49 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE` |
| 50 | `C-L2S3-REQ-BROADCAST`、`C-L2S3-SEL-HIT`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-ACK-LIVE`、`C-L2S3-OPEN-CTRL-01` |
| 51 | `C-L2S3-REQ-BROADCAST`、`C-L2S3-SEL-HIT`、`C-L2S3-OP-SAMPLE`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-ACK-LIVE` |
| 52 | `C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-OPEN-RETURN-01` |
| 53 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN`、`C-L2S3-OPEN-RESET-01` |
| 59 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-SEL-HIT`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-ACK-LIVE` |
| 60 | `C-L2S3-SEL-HIT`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-OPEN-ACK-01` |
| 61 | `C-L2S3-SEL-HIT`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-OPEN-ACK-01` |
| 62 | `C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE` |
| 63 | `C-L2S3-RETURN-PHASE`、`C-L2S3-ACK-LIVE` |
| 64 | `C-L2S3-OPEN-RETURN-01`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD` |
| 65 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RESET-CMD` |
| 66 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 68 | `C-L2S3-SEL-HOLD`、`C-L2S3-SEL-EMPTY`、`C-L2S3-ACK-LIVE`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01` |
| 74 | `C-L2S3-REQ-BROADCAST`、`C-L2S3-RESET-CMD`、`C-L2S3-ACK-LIVE` |
| 75 | `C-L2S3-SEL-HOLD`、`C-L2S3-SEL-HIT`、`C-L2S3-OP-SAMPLE`、`C-L2S3-RETURN-PHASE` |
| 76 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 77 | `C-L2S3-RETURN-HOLD`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RESET-RETURN`、`C-L2S3-OPEN-RETURN-01` |
| 82 | `C-L2S3-RETURN-PHASE`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-RESET-CMD`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01` |
| 91 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-SEL-HIT`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 95 | `C-L2S3-SEL-HIT`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-SAMPLE` |
| 96 | `C-L2S3-PAY-WIDTH-0`、`C-L2S3-SEL-HIT`、`C-L2S3-REQ-BROADCAST` |
| 97 | `C-L2S3-PAY-WIDTH-1`、`C-L2S3-SEL-HIT`、`C-L2S3-REQ-BROADCAST` |
| 98 | `C-L2S3-REQ-BROADCAST`、`C-L2S3-ACK-LIVE` |
| 99 | `C-L2S3-RETURN-PHASE`、`C-L2S3-SEL-HIT` |
| 105 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD` |
| 111 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-REQ-BROADCAST` |
| 113 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-REQ-BROADCAST` |
| 115 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-EMPTY`、`C-L2S3-SEL-HOLD`、`C-L2S3-SEL-ALL`、`C-L2S3-OP-SAMPLE` |
| 117 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-SEL-HOLD`、`C-L2S3-OP-SAMPLE` |
| 119 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-REQ-BROADCAST` |
| 121 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-SEL-HOLD`、`C-L2S3-ACK-LIVE` |
| 123 | `C-L2S3-SEL-EMPTY`、`C-L2S3-SEL-HOLD`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-SEL-ALL`、`C-L2S3-OPEN-CTRL-01` |
| 125 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL` |
| 127 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 129 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 131 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 133 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD` |
| 135 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-OP-SAMPLE`、`C-L2S3-SEL-ALL`、`C-L2S3-OPEN-CTRL-01` |
| 137 | `C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-SEL-HIT` |
| 139 | `C-L2S3-PAY-HOLD`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-ACK-LIVE` |
| 141 | `C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-OP-SAMPLE`、`C-L2S3-SEL-ALL`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-RESET-CMD` |
| 143 | `C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-SEL-ALL` |
| 145 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 147 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST` |
| 151 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-SEL-EMPTY`、`C-L2S3-SEL-ALL` |
| 153 | `C-L2S3-REQ-BROADCAST`、`C-L2S3-ACK-LIVE` |
| 155 | `C-L2S3-ACK-LIVE`、`C-L2S3-SEL-EMPTY`、`C-L2S3-SEL-ALL` |
| 157 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST` |
| 159 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-OPEN-ACK-01` |
| 163 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST` |
| 169 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-SEL-ALL` |
| 171 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-EMPTY` |
| 173 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-RETURN-HOLD`、`C-L2S3-SEL-ALL` |
| 175 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-RESET-RETURN`、`C-L2S3-ACK-LIVE`、`C-L2S3-OPEN-RETURN-01` |
| 177 | `C-L2S3-RETURN-EMPTY`、`C-L2S3-SEL-EMPTY`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-OPEN-RETURN-01` |
| 179 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD` |
| 181 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-RETURN-EMPTY` |
| 183 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 185 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 187 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 189 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 191 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 193 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN`、`C-L2S3-OPEN-RESET-01` |
| 195 | `C-L2S3-RESET-RETURN`、`C-L2S3-RESET-INIT`、`C-L2S3-OPEN-RESET-01` |
| 197 | `C-L2S3-RESET-INIT`、`C-L2S3-RESET-RETURN`、`C-L2S3-OPEN-RESET-01` |
| 199 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN`、`C-L2S3-RESET-INIT` |
| 206 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RESET-RETURN` |
| 210 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-SEL-HIT`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RESET-CMD` |
| 211 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-SEL-ALL`、`C-L2S3-OP-SAMPLE` |
| 212 | `C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01` |
| 218 | `C-L2S3-RETURN-PHASE`、`C-L2S3-ACK-LIVE`、`C-L2S3-RESET-CMD`、`C-L2S3-SEL-HIT`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-SAMPLE` |
| 219 | `C-L2S3-RETURN-PHASE`、`C-L2S3-ACK-LIVE`、`C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 220 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-SEL-HIT`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD` |
| 221 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01` |
| 228 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-HOLD`、`C-L2S3-SEL-ALL`、`C-L2S3-REQ-BROADCAST` |
| 229 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 230 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST` |
| 231 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-RETURN-EMPTY` |
| 232 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 233 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-RETURN-EMPTY` |
| 239 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-SEL-HOLD`、`C-L2S3-SEL-EMPTY`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 240 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 241 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-SEL-ALL`、`C-L2S3-SEL-EMPTY` |
| 242 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-RETURN-HOLD` |
| 243 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 244 | `C-L2S3-ACK-LIVE`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-OPEN-ACK-01` |
| 245 | `C-L2S3-RETURN-EMPTY`、`C-L2S3-SEL-EMPTY`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE` |
| 246 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-RETURN-HOLD` |
| 252 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-SEL-HOLD`、`C-L2S3-SEL-EMPTY`、`C-L2S3-REQ-BROADCAST` |
| 253 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 254 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST` |
| 255 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD` |
| 256 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 257 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OP-SAMPLE` |
| 258 | `C-L2S3-RETURN-EMPTY`、`C-L2S3-SEL-EMPTY`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE` |
| 260 | `C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-EXEC-01` |
| 269 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RESET-CMD`、`C-L2S3-OPEN-RESET-01` |
| 270 | `C-L2S3-RETURN-HOLD`、`C-L2S3-RESET-INIT` |
| 271 | `C-L2S3-OPEN-ACK-01`、`C-L2S3-ACK-LIVE` |
| 272 | `C-L2S3-OPEN-RETURN-01`、`C-L2S3-RETURN-PHASE`、`C-L2S3-ACK-LIVE`、`C-L2S3-RESET-CMD`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01` |
| 278 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-HOLD`、`C-L2S3-SEL-ALL` |
| 279 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 280 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST` |
| 281 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD` |
| 282 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 283 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OP-SAMPLE` |
| 284 | `C-L2S3-RETURN-EMPTY`、`C-L2S3-SEL-EMPTY`、`C-L2S3-ACK-LIVE` |
| 285 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-RETURN-EMPTY` |
| 289 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-ACK-LIVE`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-RESET-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-SEL-ALL` |
| 293 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-HOLD`、`C-L2S3-SEL-ALL`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN`、`C-L2S3-OPEN-EXEC-01` |
| 297 | `C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-SEL-EMPTY`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-RETURN-PHASE`、`C-L2S3-OPEN-EXEC-01` |
| 305 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-OP-SAMPLE` |
| 306 | `C-L2S3-OPEN-ACK-01`、`C-L2S3-ACK-LIVE` |
| 307 | `C-L2S3-OPEN-RETURN-01`、`C-L2S3-RETURN-PHASE`、`C-L2S3-ACK-LIVE` |
| 308 | `C-L2S3-OPEN-RESET-01`、`C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 316 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01` |
| 326 | `C-L2S3-RETURN-PHASE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-RESET-CMD` |
| 327 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 328 | `C-L2S3-SEL-HIT`、`C-L2S3-RETURN-PHASE` |
| 330 | `C-L2S3-REQ-BROADCAST`、`C-L2S3-ACK-LIVE` |
| 332 | `C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-SAMPLE` |
| 336 | `C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-SAMPLE` |
| 338 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-OPEN-RETURN-01` |
| 344–346 | `C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 348 | `C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 355–357 | `C-L2S3-PAY-WIDTH-1`、`C-L2S3-PAY-WIDTH-0` |
| 359 | `C-L2S3-PAY-WIDTH-1`、`C-L2S3-PAY-WIDTH-0` |
| 362 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01` |
| 370 | `C-L2S3-SEL-HIT`、`C-L2S3-OPEN-CTRL-01` |
| 371 | `C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-RETURN-PHASE` |
| 378 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-RETURN-01` |
| 399 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-SEL-HIT`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE` |
| 400 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01` |
| 401 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01`、`C-L2S3-OPEN-EXEC-01` |
| 402 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-OPEN-CTRL-01` |
| 404 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-EXEC-01` |
| 406 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-EXEC-01` |
| 408 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01` |
| 409 | `C-L2S3-OPEN-ACK-01`、`C-L2S3-ACK-LIVE` |
| 410 | `C-L2S3-SEL-HIT`、`C-L2S3-OPEN-CTRL-01` |
| 419–425 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-OP-SAMPLE` |
| 426 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD` |
| 427 | `C-L2S3-SEL-HIT`、`C-L2S3-PAY-WIDTH-0` |
| 429 | `C-L2S3-SEL-HIT`、`C-L2S3-PAY-WIDTH-1` |
| 431 | `C-L2S3-REQ-BROADCAST`、`C-L2S3-RESET-CMD`、`C-L2S3-PAY-SAMPLE` |
| 435 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-EMPTY` |
| 436 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-RETURN-EMPTY` |
| 437 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD` |
| 439 | `C-L2S3-RESET-RETURN`、`C-L2S3-RETURN-PHASE` |
| 440 | `C-L2S3-RESET-CMD`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-ACK-LIVE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 442 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-EXEC-01` |
| 446 | `C-L2S3-PAY-HOLD`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-RESET-RETURN`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-EXEC-01` |
| 454 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-SEL-HOLD`、`C-L2S3-REQ-BROADCAST` |
| 455 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 456 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST` |
| 457 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-RETURN-HOLD` |
| 458 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 459 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-RETURN-EMPTY` |
| 465 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-SEL-HOLD` |
| 466 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 467 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST` |
| 468 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-RETURN-EMPTY` |
| 469 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 470 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OP-SAMPLE` |
| 471 | `C-L2S3-RETURN-EMPTY`、`C-L2S3-SEL-EMPTY`、`C-L2S3-ACK-LIVE` |
| 472 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-RETURN-HOLD` |
| 477 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-REQ-BROADCAST` |
| 481 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-HOLD`、`C-L2S3-SEL-EMPTY`、`C-L2S3-SEL-ALL`、`C-L2S3-REQ-BROADCAST` |
| 483 | `C-L2S3-RESET-CMD`、`C-L2S3-SEL-EMPTY`、`C-L2S3-SEL-HIT` |
| 486 | `C-L2S3-SEL-EMPTY`、`C-L2S3-SEL-HOLD` |
| 487 | `C-L2S3-SEL-ALL`、`C-L2S3-SEL-HOLD`、`C-L2S3-OP-SAMPLE` |
| 489 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-HOLD`、`C-L2S3-SEL-ALL`、`C-L2S3-OPEN-EXEC-01` |
| 491 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 495 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 497 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-ACK-LIVE` |
| 499 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-OP-SAMPLE`、`C-L2S3-SEL-ALL` |
| 500 | `C-L2S3-PAY-HOLD`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 501 | `C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1` |
| 503 | `C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-OPEN-EXEC-01` |
| 505 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST` |
| 509 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OP-SAMPLE` |
| 511 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OP-SAMPLE` |
| 513 | `C-L2S3-ACK-LIVE`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD` |
| 514 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-SEL-ALL`、`C-L2S3-SEL-EMPTY` |
| 515 | `C-L2S3-REQ-BROADCAST`、`C-L2S3-ACK-LIVE` |
| 517 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OPEN-EXEC-01` |
| 519 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-HOLD`、`C-L2S3-RETURN-EMPTY` |
| 523 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-HOLD` |
| 529 | `C-L2S3-RETURN-EMPTY`、`C-L2S3-SEL-EMPTY`、`C-L2S3-SEL-ALL`、`C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-RETURN-PHASE` |
| 531 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-OPEN-EXEC-01` |
| 533 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN` |
| 537 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN`、`C-L2S3-ACK-LIVE` |
| 539 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN`、`C-L2S3-RETURN-PHASE` |
| 541 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN`、`C-L2S3-ACK-LIVE` |
| 542 | `C-L2S3-RESET-RETURN`、`C-L2S3-RESET-CMD`、`C-L2S3-SEL-ALL` |
| 543 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-RETURN-PHASE`、`C-L2S3-OPEN-RESET-01` |
| 545 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN`、`C-L2S3-OPEN-EXEC-01` |

### 质量复核的补充关联

| 物理行 | 检查点 |
| --- | --- |
| 6 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-OPEN-CTRL-01` |
| 8 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-OPEN-CTRL-01` |
| 15 | `C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-SEL-EMPTY`、`C-L2S3-SEL-HOLD`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-OPEN-CTRL-01` |
| 16 | `C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-PAY-HOLD`、`C-L2S3-PAY-WIDTH-0`、`C-L2S3-PAY-WIDTH-1`、`C-L2S3-OPEN-CTRL-01` |
| 17 | `C-L2S3-ACK-LIVE`、`C-L2S3-REQ-BROADCAST`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-OPEN-ACK-01` |
| 18 | `C-L2S3-RETURN-PHASE`、`C-L2S3-RETURN-EMPTY`、`C-L2S3-RETURN-HOLD`、`C-L2S3-SEL-EMPTY`、`C-L2S3-ACK-LIVE`、`C-L2S3-OPEN-RETURN-01` |
| 19 | `C-L2S3-RESET-CMD`、`C-L2S3-RESET-RETURN`、`C-L2S3-RESET-INIT`、`C-L2S3-OPEN-RESET-01` |
| 25–26 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-SEL-HIT`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RESET-CMD` |
| 27 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01` |
| 28 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01`、`C-L2S3-OPEN-EXEC-01` |
| 30 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-SEL-HIT`、`C-L2S3-SEL-ALL`、`C-L2S3-SEL-HOLD`、`C-L2S3-OP-SAMPLE`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-RESET-CMD`、`C-L2S3-RETURN-PHASE` |
| 35 | `C-L2S3-OPEN-ACK-01`、`C-L2S3-ACK-LIVE` |
| 36 | `C-L2S3-SEL-HIT`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01` |
| 37 | `C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01`、`C-L2S3-OPEN-EXEC-01` |
| 38 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01` |
| 56 | `C-L2S3-OPEN-EXEC-01`、`C-L2S3-SEL-HIT`、`C-L2S3-PAY-SAMPLE`、`C-L2S3-ACK-LIVE`、`C-L2S3-RETURN-PHASE`、`C-L2S3-RESET-CMD` |
| 62 | `C-L2S3-OPEN-CTRL-01`、`C-L2S3-OPEN-ACK-01`、`C-L2S3-OPEN-RETURN-01`、`C-L2S3-OPEN-RESET-01` |

## 机器映射

```yaml
kind: line_map
dut: l2_slice3_pipeline
sources:
  - path: inputs/rtl2spec/L2Slice_3_design_document_zh.md
    lines:
      - start: 2
        end: 2
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 4
        end: 4
        checkpoint: IGNORE
        reason: "模板版本或机器元数据，供校验文档生成身份。"
      - start: 6
        end: 6
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 8
        end: 8
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 10
        end: 10
        checkpoint: C-L2S3-SEL-HIT
      - start: 12
        end: 12
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 14
        end: 14
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 15
        end: 15
        checkpoint: C-L2S3-ACK-LIVE
      - start: 16
        end: 16
        checkpoint: C-L2S3-RESET-CMD
      - start: 18
        end: 18
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 20
        end: 20
        checkpoint: C-L2S3-SEL-HIT
      - start: 21
        end: 21
        checkpoint: C-L2S3-ACK-LIVE
      - start: 23
        end: 23
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 25
        end: 25
        checkpoint: C-L2S3-SEL-HIT
      - start: 26
        end: 26
        checkpoint: C-L2S3-SEL-ALL
      - start: 28
        end: 28
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 30
        end: 30
        checkpoint: C-L2S3-REQ-BROADCAST
      - start: 31
        end: 31
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 33
        end: 33
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 35
        end: 35
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 37
        end: 37
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 39
        end: 39
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 41
        end: 41
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 43
        end: 43
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 45
        end: 45
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 47
        end: 47
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 49
        end: 49
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 50
        end: 51
        checkpoint: C-L2S3-REQ-BROADCAST
      - start: 52
        end: 52
        checkpoint: C-L2S3-ACK-LIVE
      - start: 53
        end: 53
        checkpoint: C-L2S3-RESET-CMD
      - start: 55
        end: 55
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 57
        end: 58
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 59
        end: 59
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 60
        end: 61
        checkpoint: C-L2S3-SEL-HIT
      - start: 62
        end: 62
        checkpoint: C-L2S3-ACK-LIVE
      - start: 63
        end: 63
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 64
        end: 64
        checkpoint: C-L2S3-OPEN-RETURN-01
      - start: 65
        end: 65
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 66
        end: 66
        checkpoint: C-L2S3-RESET-CMD
      - start: 68
        end: 68
        checkpoint: C-L2S3-SEL-HOLD
      - start: 70
        end: 70
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 72
        end: 73
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 74
        end: 74
        checkpoint: C-L2S3-REQ-BROADCAST
      - start: 75
        end: 75
        checkpoint: C-L2S3-SEL-HOLD
      - start: 76
        end: 76
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 77
        end: 77
        checkpoint: C-L2S3-RETURN-HOLD
      - start: 78
        end: 78
        checkpoint: C-L2S3-ACK-LIVE
      - start: 80
        end: 80
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 82
        end: 82
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 85
        end: 90
        checkpoint: IGNORE
        reason: "Mermaid 围栏、节点声明或分组语法。图中的实际数据和控制连接在对应边行单列。"
      - start: 91
        end: 91
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 92
        end: 92
        checkpoint: C-L2S3-ACK-LIVE
      - start: 93
        end: 93
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 94
        end: 94
        checkpoint: IGNORE
        reason: "Mermaid 围栏、节点声明或分组语法。图中的实际数据和控制连接在对应边行单列。"
      - start: 95
        end: 95
        checkpoint: C-L2S3-SEL-HIT
      - start: 96
        end: 96
        checkpoint: C-L2S3-PAY-WIDTH-0
      - start: 97
        end: 97
        checkpoint: C-L2S3-PAY-WIDTH-1
      - start: 98
        end: 98
        checkpoint: C-L2S3-REQ-BROADCAST
      - start: 99
        end: 99
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 100
        end: 101
        checkpoint: C-L2S3-ACK-LIVE
      - start: 102
        end: 103
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 104
        end: 104
        checkpoint: C-L2S3-ACK-LIVE
      - start: 105
        end: 105
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 106
        end: 106
        checkpoint: IGNORE
        reason: "Mermaid 围栏、节点声明或分组语法。图中的实际数据和控制连接在对应边行单列。"
      - start: 109
        end: 109
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 111
        end: 111
        checkpoint: C-L2S3-SEL-HIT
      - start: 113
        end: 113
        checkpoint: C-L2S3-SEL-HIT
      - start: 115
        end: 115
        checkpoint: C-L2S3-SEL-HIT
      - start: 117
        end: 117
        checkpoint: C-L2S3-SEL-HIT
      - start: 119
        end: 119
        checkpoint: C-L2S3-SEL-HIT
      - start: 121
        end: 121
        checkpoint: C-L2S3-SEL-HIT
      - start: 123
        end: 123
        checkpoint: C-L2S3-SEL-EMPTY
      - start: 125
        end: 125
        checkpoint: C-L2S3-SEL-HIT
      - start: 127
        end: 127
        checkpoint: C-L2S3-SEL-HIT
      - start: 129
        end: 129
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 131
        end: 131
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 133
        end: 133
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 135
        end: 135
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 137
        end: 137
        checkpoint: C-L2S3-PAY-WIDTH-0
      - start: 139
        end: 139
        checkpoint: C-L2S3-PAY-HOLD
      - start: 141
        end: 141
        checkpoint: C-L2S3-PAY-WIDTH-0
      - start: 143
        end: 143
        checkpoint: C-L2S3-PAY-WIDTH-0
      - start: 145
        end: 145
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 147
        end: 147
        checkpoint: C-L2S3-ACK-LIVE
      - start: 149
        end: 149
        checkpoint: C-L2S3-ACK-LIVE
      - start: 151
        end: 151
        checkpoint: C-L2S3-ACK-LIVE
      - start: 153
        end: 153
        checkpoint: C-L2S3-REQ-BROADCAST
      - start: 155
        end: 155
        checkpoint: C-L2S3-ACK-LIVE
      - start: 157
        end: 157
        checkpoint: C-L2S3-ACK-LIVE
      - start: 159
        end: 159
        checkpoint: C-L2S3-ACK-LIVE
      - start: 161
        end: 161
        checkpoint: C-L2S3-ACK-LIVE
      - start: 163
        end: 163
        checkpoint: C-L2S3-ACK-LIVE
      - start: 165
        end: 165
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 167
        end: 167
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 169
        end: 169
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 171
        end: 171
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 173
        end: 173
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 175
        end: 175
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 177
        end: 177
        checkpoint: C-L2S3-RETURN-EMPTY
      - start: 179
        end: 179
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 181
        end: 181
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 183
        end: 183
        checkpoint: C-L2S3-RESET-CMD
      - start: 185
        end: 185
        checkpoint: C-L2S3-RESET-CMD
      - start: 187
        end: 187
        checkpoint: C-L2S3-RESET-CMD
      - start: 189
        end: 189
        checkpoint: C-L2S3-RESET-CMD
      - start: 191
        end: 191
        checkpoint: C-L2S3-RESET-CMD
      - start: 193
        end: 193
        checkpoint: C-L2S3-RESET-CMD
      - start: 195
        end: 195
        checkpoint: C-L2S3-RESET-RETURN
      - start: 197
        end: 197
        checkpoint: C-L2S3-RESET-INIT
      - start: 199
        end: 199
        checkpoint: C-L2S3-RESET-CMD
      - start: 202
        end: 202
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 204
        end: 204
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 206
        end: 206
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 208
        end: 208
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 210
        end: 211
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 212
        end: 212
        checkpoint: C-L2S3-OPEN-ACK-01
      - start: 214
        end: 214
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 216
        end: 217
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 218
        end: 219
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 220
        end: 220
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 221
        end: 221
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 222
        end: 222
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 224
        end: 224
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 226
        end: 226
        checkpoint: IGNORE
        reason: "来源功能组的容器标识，后续 FC 条目分别关联各检查点。"
      - start: 228
        end: 228
        checkpoint: C-L2S3-SEL-HIT
      - start: 229
        end: 229
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 230
        end: 230
        checkpoint: C-L2S3-ACK-LIVE
      - start: 231
        end: 231
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 232
        end: 232
        checkpoint: C-L2S3-RESET-CMD
      - start: 233
        end: 233
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 235
        end: 235
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 237
        end: 238
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 239
        end: 239
        checkpoint: C-L2S3-SEL-HIT
      - start: 240
        end: 240
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 241
        end: 241
        checkpoint: C-L2S3-ACK-LIVE
      - start: 242
        end: 242
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 243
        end: 243
        checkpoint: C-L2S3-RESET-CMD
      - start: 244
        end: 244
        checkpoint: C-L2S3-ACK-LIVE
      - start: 245
        end: 245
        checkpoint: C-L2S3-RETURN-EMPTY
      - start: 246
        end: 246
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 248
        end: 248
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 250
        end: 251
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 252
        end: 252
        checkpoint: C-L2S3-SEL-HIT
      - start: 253
        end: 253
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 254
        end: 254
        checkpoint: C-L2S3-ACK-LIVE
      - start: 255
        end: 255
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 256
        end: 256
        checkpoint: C-L2S3-RESET-CMD
      - start: 257
        end: 257
        checkpoint: C-L2S3-ACK-LIVE
      - start: 258
        end: 258
        checkpoint: C-L2S3-RETURN-EMPTY
      - start: 260
        end: 260
        checkpoint: C-L2S3-OPEN-ACK-01
      - start: 263
        end: 263
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 265
        end: 265
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 267
        end: 268
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 269
        end: 269
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 270
        end: 270
        checkpoint: C-L2S3-RETURN-HOLD
      - start: 271
        end: 271
        checkpoint: C-L2S3-OPEN-ACK-01
      - start: 272
        end: 272
        checkpoint: C-L2S3-OPEN-RETURN-01
      - start: 274
        end: 274
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 276
        end: 277
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 278
        end: 278
        checkpoint: C-L2S3-SEL-HIT
      - start: 279
        end: 279
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 280
        end: 280
        checkpoint: C-L2S3-ACK-LIVE
      - start: 281
        end: 281
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 282
        end: 282
        checkpoint: C-L2S3-RESET-CMD
      - start: 283
        end: 283
        checkpoint: C-L2S3-ACK-LIVE
      - start: 284
        end: 284
        checkpoint: C-L2S3-RETURN-EMPTY
      - start: 285
        end: 285
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 287
        end: 287
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 289
        end: 289
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 291
        end: 291
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 293
        end: 293
        checkpoint: C-L2S3-SEL-HIT
      - start: 295
        end: 295
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 297
        end: 297
        checkpoint: C-L2S3-ACK-LIVE
      - start: 299
        end: 299
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 301
        end: 301
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 303
        end: 304
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 305
        end: 305
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 306
        end: 306
        checkpoint: C-L2S3-OPEN-ACK-01
      - start: 307
        end: 307
        checkpoint: C-L2S3-OPEN-RETURN-01
      - start: 308
        end: 308
        checkpoint: C-L2S3-OPEN-RESET-01
      - start: 309
        end: 309
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 311
        end: 311
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 313
        end: 314
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 315
        end: 319
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 322
        end: 322
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 324
        end: 325
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 326
        end: 326
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 327
        end: 327
        checkpoint: C-L2S3-RESET-CMD
      - start: 328
        end: 328
        checkpoint: C-L2S3-SEL-HIT
      - start: 329
        end: 329
        checkpoint: C-L2S3-SEL-ALL
      - start: 330
        end: 330
        checkpoint: C-L2S3-REQ-BROADCAST
      - start: 331
        end: 331
        checkpoint: C-L2S3-ACK-LIVE
      - start: 332
        end: 332
        checkpoint: C-L2S3-OP-SAMPLE
      - start: 333
        end: 335
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 336
        end: 336
        checkpoint: C-L2S3-OP-SAMPLE
      - start: 337
        end: 337
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 338
        end: 338
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 339
        end: 339
        checkpoint: C-L2S3-SEL-HIT
      - start: 340
        end: 340
        checkpoint: C-L2S3-SEL-ALL
      - start: 341
        end: 341
        checkpoint: C-L2S3-REQ-BROADCAST
      - start: 342
        end: 342
        checkpoint: C-L2S3-ACK-LIVE
      - start: 343
        end: 343
        checkpoint: C-L2S3-OP-SAMPLE
      - start: 344
        end: 346
        checkpoint: C-L2S3-PAY-WIDTH-0
      - start: 347
        end: 347
        checkpoint: C-L2S3-OP-SAMPLE
      - start: 348
        end: 348
        checkpoint: C-L2S3-PAY-WIDTH-0
      - start: 349
        end: 349
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 350
        end: 350
        checkpoint: C-L2S3-SEL-HIT
      - start: 351
        end: 351
        checkpoint: C-L2S3-SEL-ALL
      - start: 352
        end: 352
        checkpoint: C-L2S3-REQ-BROADCAST
      - start: 353
        end: 353
        checkpoint: C-L2S3-ACK-LIVE
      - start: 354
        end: 354
        checkpoint: C-L2S3-OP-SAMPLE
      - start: 355
        end: 357
        checkpoint: C-L2S3-PAY-WIDTH-1
      - start: 358
        end: 358
        checkpoint: C-L2S3-OP-SAMPLE
      - start: 359
        end: 359
        checkpoint: C-L2S3-PAY-WIDTH-1
      - start: 360
        end: 360
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 362
        end: 362
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 364
        end: 364
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 366
        end: 366
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 368
        end: 369
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 370
        end: 370
        checkpoint: C-L2S3-SEL-HIT
      - start: 371
        end: 371
        checkpoint: C-L2S3-PAY-WIDTH-0
      - start: 373
        end: 373
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 375
        end: 376
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 378
        end: 378
        checkpoint: C-L2S3-RESET-CMD
      - start: 380
        end: 380
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 382
        end: 382
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 384
        end: 385
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 386
        end: 395
        checkpoint: IGNORE
        reason: "模板、产物身份或范围表中的档案信息，用于来源对账与历史追溯。"
      - start: 397
        end: 398
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 399
        end: 401
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 402
        end: 402
        checkpoint: C-L2S3-SEL-HIT
      - start: 404
        end: 404
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 406
        end: 406
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 408
        end: 408
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 409
        end: 409
        checkpoint: C-L2S3-OPEN-ACK-01
      - start: 410
        end: 410
        checkpoint: C-L2S3-SEL-HIT
      - start: 411
        end: 411
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 413
        end: 413
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 416
        end: 417
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 418
        end: 418
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 419
        end: 425
        checkpoint: C-L2S3-SEL-HIT
      - start: 426
        end: 426
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 427
        end: 427
        checkpoint: C-L2S3-SEL-HIT
      - start: 428
        end: 428
        checkpoint: C-L2S3-PAY-WIDTH-0
      - start: 429
        end: 429
        checkpoint: C-L2S3-SEL-HIT
      - start: 430
        end: 430
        checkpoint: C-L2S3-PAY-WIDTH-1
      - start: 431
        end: 431
        checkpoint: C-L2S3-REQ-BROADCAST
      - start: 432
        end: 432
        checkpoint: C-L2S3-ACK-LIVE
      - start: 433
        end: 434
        checkpoint: C-L2S3-REQ-BROADCAST
      - start: 435
        end: 437
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 438
        end: 438
        checkpoint: C-L2S3-RESET-CMD
      - start: 439
        end: 439
        checkpoint: C-L2S3-RESET-RETURN
      - start: 440
        end: 440
        checkpoint: C-L2S3-RESET-CMD
      - start: 441
        end: 441
        checkpoint: C-L2S3-RESET-INIT
      - start: 442
        end: 442
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 444
        end: 445
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 446
        end: 446
        checkpoint: C-L2S3-PAY-HOLD
      - start: 448
        end: 448
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 450
        end: 450
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 452
        end: 453
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 454
        end: 454
        checkpoint: C-L2S3-SEL-HIT
      - start: 455
        end: 455
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 456
        end: 456
        checkpoint: C-L2S3-ACK-LIVE
      - start: 457
        end: 457
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 458
        end: 458
        checkpoint: C-L2S3-RESET-CMD
      - start: 459
        end: 459
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 461
        end: 461
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 463
        end: 464
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 465
        end: 465
        checkpoint: C-L2S3-SEL-HIT
      - start: 466
        end: 466
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 467
        end: 467
        checkpoint: C-L2S3-ACK-LIVE
      - start: 468
        end: 468
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 469
        end: 469
        checkpoint: C-L2S3-RESET-CMD
      - start: 470
        end: 470
        checkpoint: C-L2S3-ACK-LIVE
      - start: 471
        end: 471
        checkpoint: C-L2S3-RETURN-EMPTY
      - start: 472
        end: 472
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 475
        end: 475
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 477
        end: 477
        checkpoint: C-L2S3-SEL-HIT
      - start: 479
        end: 480
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 481
        end: 481
        checkpoint: C-L2S3-SEL-HIT
      - start: 483
        end: 483
        checkpoint: C-L2S3-RESET-CMD
      - start: 485
        end: 485
        checkpoint: C-L2S3-SEL-HIT
      - start: 486
        end: 486
        checkpoint: C-L2S3-SEL-EMPTY
      - start: 487
        end: 487
        checkpoint: C-L2S3-SEL-ALL
      - start: 489
        end: 489
        checkpoint: C-L2S3-SEL-HIT
      - start: 491
        end: 491
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 493
        end: 494
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 495
        end: 495
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 497
        end: 497
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 499
        end: 499
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 500
        end: 500
        checkpoint: C-L2S3-PAY-HOLD
      - start: 501
        end: 501
        checkpoint: C-L2S3-PAY-WIDTH-0
      - start: 503
        end: 503
        checkpoint: C-L2S3-PAY-SAMPLE
      - start: 505
        end: 505
        checkpoint: C-L2S3-ACK-LIVE
      - start: 507
        end: 508
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 509
        end: 509
        checkpoint: C-L2S3-ACK-LIVE
      - start: 511
        end: 511
        checkpoint: C-L2S3-ACK-LIVE
      - start: 513
        end: 514
        checkpoint: C-L2S3-ACK-LIVE
      - start: 515
        end: 515
        checkpoint: C-L2S3-REQ-BROADCAST
      - start: 517
        end: 517
        checkpoint: C-L2S3-ACK-LIVE
      - start: 519
        end: 519
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 521
        end: 522
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 523
        end: 523
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 525
        end: 525
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 527
        end: 527
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 528
        end: 528
        checkpoint: C-L2S3-RETURN-HOLD
      - start: 529
        end: 529
        checkpoint: C-L2S3-RETURN-EMPTY
      - start: 531
        end: 531
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 533
        end: 533
        checkpoint: C-L2S3-RESET-CMD
      - start: 535
        end: 536
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 537
        end: 537
        checkpoint: C-L2S3-RESET-CMD
      - start: 539
        end: 539
        checkpoint: C-L2S3-RESET-CMD
      - start: 541
        end: 541
        checkpoint: C-L2S3-RESET-CMD
      - start: 542
        end: 542
        checkpoint: C-L2S3-RESET-RETURN
      - start: 543
        end: 543
        checkpoint: C-L2S3-RESET-CMD
      - start: 545
        end: 545
        checkpoint: C-L2S3-RESET-CMD
      - start: 547
        end: 547
        checkpoint: IGNORE
        reason: "模板版本或机器元数据，供校验文档生成身份。"
  - path: inputs/rtl2spec/L2Slice_3_document_quality_review.md
    lines:
      - start: 2
        end: 2
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 4
        end: 4
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 6
        end: 9
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 11
        end: 11
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 13
        end: 14
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 15
        end: 15
        checkpoint: C-L2S3-SEL-HIT
      - start: 16
        end: 16
        checkpoint: C-L2S3-OP-SAMPLE
      - start: 17
        end: 17
        checkpoint: C-L2S3-ACK-LIVE
      - start: 18
        end: 18
        checkpoint: C-L2S3-RETURN-PHASE
      - start: 19
        end: 19
        checkpoint: C-L2S3-RESET-CMD
      - start: 21
        end: 21
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 23
        end: 24
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 25
        end: 27
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 28
        end: 28
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 30
        end: 30
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 32
        end: 32
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 34
        end: 34
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 35
        end: 35
        checkpoint: C-L2S3-OPEN-ACK-01
      - start: 36
        end: 36
        checkpoint: C-L2S3-SEL-HIT
      - start: 37
        end: 37
        checkpoint: C-L2S3-OPEN-RETURN-01
      - start: 38
        end: 38
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 40
        end: 40
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 42
        end: 43
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 44
        end: 52
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 54
        end: 54
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 56
        end: 56
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 58
        end: 58
        checkpoint: IGNORE
        reason: "自动生成区段的起止标识，用于工具解析。"
      - start: 60
        end: 60
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 62
        end: 62
        checkpoint: C-L2S3-OPEN-CTRL-01
      - start: 64
        end: 64
        checkpoint: IGNORE
        reason: "自动生成区段的起止标识，用于工具解析。"
      - start: 66
        end: 66
        checkpoint: IGNORE
        reason: "模板版本或机器元数据，供校验文档生成身份。"
      - start: 68
        end: 68
        checkpoint: IGNORE
        reason: "自动生成区段的起止标识，用于工具解析。"
      - start: 70
        end: 70
        checkpoint: IGNORE
        reason: "章节导航或段落标签。行为、场景及跨层义务见该节正文与表项。"
      - start: 72
        end: 72
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 74
        end: 75
        checkpoint: IGNORE
        reason: "使用版式标记、栏目名或分隔线组织已逐行映射的内容，本行没有单独的约束。"
      - start: 76
        end: 78
        checkpoint: C-L2S3-OPEN-EXEC-01
      - start: 80
        end: 80
        checkpoint: IGNORE
        reason: "自动生成区段的起止标识，用于工具解析。"
```
