
# stash_prefetcher 来源逐行映射

输入路径、身份和适用范围以 input_inventory.json (归档路径：`../../../results/input_inventory.json`) 及 `INPUT-PROVENANCE.md/json` 为准。下表和 YAML 的行号都是本轮原件的一基物理行号，区间含首尾。每条非空行有一个代表处置。检查点定义见[设计主规格](../design/stash_prefetcher.md)。RTL2Spec 设计正文记作“设计”，质量报告记作“质量”，工程补充规格记作“补充”。设计和质量两份材料共用 RTL 来源。补充规格含独立 CHI 条款的引文和系统责任线索，已盘点的原件中没有正式 CHI 条款、当前父级源码、接口合同及设计 owner 的独立签核。

## 一行多项承诺的处置

| 来源行 | 代表处置与其他检查点 | 未确认或不可观察的部分 |
| --- | --- | --- |
| 设计 11、15–22、27、33、41、47、51–55、67、80 | 摘要、职责和事务流程按当行主要切点映射。`CK-RECV` 接提示和旁路，`CK-QUEUE` 对账未分配留存，`CK-ENTRY` 对账分配及局部身份，`CK-TX`、`CK-WAIT`、`CK-ARB` 查真实接受和等待选择，`CK-RSP` 查全宽响应消费，`CK-RESET` 查本地取消。`CK-ENTRY` 代表 33 行的分配限制。该行同时描述入口、发送、响应各每沿至多一项，以及最多 16 个条目外加 16 项排队。对应流量以 `CK-RECV`、`CK-TX`、`CK-RSP`、`CK-QUEUE` 核对。 | 叶级引脚没有提示完成、丢弃、其他取消、重试状态或错误通知。地址、路由、外部响应、允许的覆盖与合并、系统时限和跨复位隔离分别留给现有开放检查点。 |
| 设计 52–55、62–67、80、113–121、131–139、147–157 | 队列满时仍接收提示与实际保留分别由 `CK-RECV`、`CK-QUEUE` 观察。空而无空位须留队，非空同沿入出要取旧首留新尾。释放与分配的并发要区分全占用和已有其他空位，分别追踪 `CK-ENTRY`、`CK-QUEUE`、`CK-RSP`。高 16 位别名由 `CK-RECV`、`CK-ENTRY` 作位级和逐身份对照。复位、空等待及禁能仍在各自检查点核对。 | 对占用、存储槽旧值和内部出队 valid 的判断来自构造的历史和后续真实握手。生产地址、合法并发、溢出和重复合并仍待 `CK-ADDR-DOMAIN`、`CK-QUEUE-INTENT`、`CK-PROGRESS`。 |
| 设计 62–63、167–175、185–193、203–211 | `CK-ARB` 查仲裁历史，`CK-TX` 查接受沿的同源 ID、地址及固定字段，`CK-WAIT` 查背压候选换选及无交付。`CK-RSP` 查沿前资格、首发沿后稳定、早到无缓冲、同沿跨 ID 与释放。`CK-ENV` 查测试源的归属及等待保持。`CK-RESET` 查异步传播后的本地资格，地址寄存器未复位及可能写入是静态观察。 | 接收方允许换选、实际响应生产者保持和归属、属性编码和系统公平性分别归 `CK-TX-PARENT`、`CK-RSP-PARENT`、`CK-CHI-COMP`、`CK-PROGRESS`。地址寄存器的内容在资格无效时没有可判定的端口值。ID 再发后的旧响应归 `CK-RESET-EPOCH`。 |
| 设计 219、231–234、257–264、270–276、284–287、293–308、451–458 | 历史 Testplan、分箱和属性均为规划。原文 `CK-TX` 的仲裁部分去 `CK-ARB`，握手载荷留 `CK-TX`，等待窗口由 `CK-WAIT`；响应资格与测试源假设分给 `CK-RSP` 与 `CK-ENV`。清空义务涉及 `CK-RECV`、`CK-QUEUE`、`CK-ENTRY`、`CK-TX` 与 `CK-RSP`，复位取消由 `CK-RESET` 独立观察。 | 规划中的 bin、合成、属性、formal、执行结果和签核须分别凭相应工件核实，归 `OPEN-EXEC-01`。测试源的输入纪律属于场景前提，实际生产端和系统时限仍 OPEN。 |
| 设计 316–320、361、363、371–373、380–383、407、415–423 | 316 行由 `CK-TX-PARENT` 代表，正式 CHI、地址合法域、响应源子项另外指向 `CK-CHI-COMP`、`CK-ADDR-DOMAIN`、`CK-RSP-PARENT`。端口和源码索引支撑本地引脚位宽、队列及条目容量、两级选择、响应和复位。372 行以 `CK-ENTRY` 代表，队列深度及全宽响应匹配分别由 `CK-QUEUE`、`CK-RSP` 承接。407 行以队列子模块为代表，其余三个子模块由 `CK-ENTRY`、`CK-ARB` 承接。 | 字段编码含义、等待保持义务、系统异常和复位完成机制仍需相应合同和承接层。封装内的地址/占用寄存器及中间控制状态目前只能间接观察。 |
| 设计 443–445、466、484、492、496、502、508–510、514、520、532、538、545–550 | 场景表及验收行只使用一项代表。边界轨迹需共同检查 `CK-QUEUE`、`CK-ENTRY`、`CK-RSP`；仲裁轨迹需共同检查 `CK-ARB`、`CK-TX`、`CK-WAIT`；响应轨迹用 `CK-RSP` 与 `CK-ENV`；复位后的新提示还需由相应入口及收发检查点对账。 | 场景描述未执行。受控施压、位别名与旧响应探针的生产可达性仍依赖对应的 OPEN 合同。 |
| 质量 17–22、39–45、70–73 | 17 的禁能后收发关联 `CK-TX`、`CK-RSP`。18 的满竞争同时关联 `CK-ENTRY`。19 的地址不参与分配关联 `CK-QUEUE-INTENT`。20 以 `CK-ARB` 代表，等待换选和载荷实际交付分别由 `CK-WAIT`、`CK-TX` 检查。22 的再发后隔离由 `CK-RESET-EPOCH` 承接。39 还包含 `CK-RSP-PARENT`、`CK-ADDR-DOMAIN`、`CK-CHI-COMP`。45 的占用及仲裁历史分别由 `CK-QUEUE`、`CK-ENTRY`、`CK-ARB` 从端口历史推断。 | 质量意见指引边界与观察精度，源码重读和统计均为同源静态证据。真实 RTL 仿真与形式化仍由 `OPEN-EXEC-01` 跟踪。 |
| 补充 8、12、21、27–32、34 | 8 以父级请求交接 `CK-TX-PARENT` 代表，另含叶级 `CK-RECV`、`CK-QUEUE`、`CK-TX`、`CK-ENTRY`、`CK-RSP` 及系统 `CK-RSP-PARENT`、`CK-CHI-COMP`、`CK-ADDR-DOMAIN`、`CK-RESET-EPOCH`。12 以 `CK-RECV` 代表，发送握手和响应宽度归 `CK-TX`、`CK-RSP`。21 以 `CK-ARB` 代表，等待和真实接受另有 `CK-WAIT`、`CK-TX`。30 的地址排序、放弃提示仍返回 Comp、StashOnceShared 响应表归 `CK-CHI-COMP`。32 的父级过滤和身份恢复以 `CK-RSP-PARENT` 代表，父级请求路由、局部生命周期、OverwriteQueue、禁止 RetryAck 和响应账本分别有 `CK-TX-PARENT`、`CK-ENTRY`、`CK-QUEUE`、`CK-CHI-COMP`、`CK-RSP`、`CK-ENV`。 | 正式 CHI 版本适用性、地址合法域、接线与类型归属、重复与丢弃许可、系统进度和跨复位隔离均待确认。叶级接受与响应消费无法观察 Home 的 Comp 类型、缓存填充及 snoop。34 行以 `CK-QUEUE-INTENT` 代表提示覆盖待审，地址域、实际公平性、复位隔离分别关联 `CK-ADDR-DOMAIN`、`CK-PROGRESS`、`CK-RESET-EPOCH`。文档验收和动态执行状态仍由 `OPEN-EXEC-01` 与 provenance 记录。 |

`IGNORE` 用于文档结构、版本和绑定信息、测试优先级、计数及执行状态等元数据。相同物理行中的其他功能承诺由上表与设计主规格共同追溯。行映射只登记复核与计划，动态及形式化执行见 `OPEN-EXEC-01`。

## 机器可读映射

```yaml
kind: line_map
dut: stash_prefetcher
sources:
  - path: inputs/rtl2spec/StashPrefetcher_design_document_zh.md
    lines:
      - start: 3
        end: 3
        checkpoint: IGNORE
        reason: "仅为文档名称，未声明行为或接口约束。"
      - start: 5
        end: 5
        checkpoint: IGNORE
        reason: "模板结构版本信息，用于识别文档格式。"
      - start: 7
        end: 9
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 11
        end: 11
        checkpoint: CK-RECV
      - start: 13
        end: 13
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 15
        end: 15
        checkpoint: CK-RECV
      - start: 16
        end: 16
        checkpoint: CK-TX
      - start: 17
        end: 17
        checkpoint: CK-RESET
      - start: 19
        end: 19
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 21
        end: 21
        checkpoint: CK-TX
      - start: 22
        end: 22
        checkpoint: CK-RSP
      - start: 24
        end: 24
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 26
        end: 26
        checkpoint: CK-RECV
      - start: 27
        end: 27
        checkpoint: CK-ENTRY
      - start: 28
        end: 28
        checkpoint: CK-QUEUE
      - start: 30
        end: 30
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 32
        end: 32
        checkpoint: CK-RECV
      - start: 33
        end: 33
        checkpoint: CK-ENTRY
      - start: 35
        end: 39
        checkpoint: IGNORE
        reason: "摘要中的验证范围、执行状态或开放项导航。执行义务留在设计主规格 OPEN-EXEC-01。"
      - start: 41
        end: 41
        checkpoint: CK-TX-PARENT
      - start: 43
        end: 45
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 47
        end: 47
        checkpoint: CK-RECV
      - start: 49
        end: 49
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 51
        end: 52
        checkpoint: CK-RECV
      - start: 53
        end: 53
        checkpoint: CK-TX
      - start: 54
        end: 54
        checkpoint: CK-RSP
      - start: 55
        end: 55
        checkpoint: CK-RESET
      - start: 57
        end: 60
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 61
        end: 61
        checkpoint: CK-RECV
      - start: 62
        end: 62
        checkpoint: CK-WAIT
      - start: 63
        end: 63
        checkpoint: CK-ENV
      - start: 64
        end: 65
        checkpoint: CK-RESET
      - start: 67
        end: 67
        checkpoint: CK-RSP
      - start: 69
        end: 72
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 73
        end: 73
        checkpoint: CK-QUEUE
      - start: 74
        end: 74
        checkpoint: CK-ENTRY
      - start: 75
        end: 75
        checkpoint: CK-ARB
      - start: 76
        end: 76
        checkpoint: CK-RSP
      - start: 78
        end: 78
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 80
        end: 80
        checkpoint: CK-RECV
      - start: 82
        end: 83
        checkpoint: IGNORE
        reason: "Mermaid 围栏、布局方向或模块分组语法。节点和数据边已分别映射。"
      - start: 84
        end: 84
        checkpoint: CK-RECV
      - start: 85
        end: 85
        checkpoint: CK-TX
      - start: 86
        end: 86
        checkpoint: CK-RSP
      - start: 87
        end: 87
        checkpoint: CK-RESET
      - start: 88
        end: 88
        checkpoint: IGNORE
        reason: "Mermaid 围栏、布局方向或模块分组语法。节点和数据边已分别映射。"
      - start: 89
        end: 89
        checkpoint: CK-QUEUE
      - start: 90
        end: 90
        checkpoint: CK-ENTRY
      - start: 91
        end: 91
        checkpoint: CK-ARB
      - start: 92
        end: 92
        checkpoint: CK-RSP
      - start: 93
        end: 93
        checkpoint: CK-ENTRY
      - start: 94
        end: 94
        checkpoint: CK-ARB
      - start: 95
        end: 95
        checkpoint: CK-RSP
      - start: 96
        end: 96
        checkpoint: IGNORE
        reason: "Mermaid 围栏、布局方向或模块分组语法。节点和数据边已分别映射。"
      - start: 97
        end: 97
        checkpoint: CK-RECV
      - start: 98
        end: 98
        checkpoint: CK-TX
      - start: 99
        end: 99
        checkpoint: CK-RSP
      - start: 100
        end: 102
        checkpoint: CK-RESET
      - start: 103
        end: 103
        checkpoint: IGNORE
        reason: "Mermaid 围栏、布局方向或模块分组语法。节点和数据边已分别映射。"
      - start: 105
        end: 105
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 107
        end: 123
        checkpoint: CK-RECV
      - start: 125
        end: 141
        checkpoint: CK-QUEUE
      - start: 143
        end: 159
        checkpoint: CK-ENTRY
      - start: 161
        end: 161
        checkpoint: CK-ARB
      - start: 163
        end: 163
        checkpoint: CK-TX
      - start: 165
        end: 167
        checkpoint: CK-ARB
      - start: 169
        end: 169
        checkpoint: CK-TX
      - start: 171
        end: 173
        checkpoint: CK-WAIT
      - start: 175
        end: 175
        checkpoint: CK-TX
      - start: 177
        end: 177
        checkpoint: CK-ARB
      - start: 179
        end: 195
        checkpoint: CK-RSP
      - start: 197
        end: 213
        checkpoint: CK-RESET
      - start: 215
        end: 217
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 219
        end: 219
        checkpoint: CK-RSP
      - start: 221
        end: 224
        checkpoint: IGNORE
        reason: "来源的 P0/P1 风险和验证任务优先级，未增加功能承诺。各行为和约束由表中的专门条目映射。"
      - start: 225
        end: 225
        checkpoint: CK-PROGRESS
      - start: 227
        end: 230
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 231
        end: 231
        checkpoint: CK-ENV
      - start: 232
        end: 232
        checkpoint: CK-RESET
      - start: 233
        end: 233
        checkpoint: CK-RSP
      - start: 234
        end: 234
        checkpoint: CK-ENV
      - start: 236
        end: 238
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 240
        end: 240
        checkpoint: CK-RECV
      - start: 241
        end: 241
        checkpoint: CK-RSP
      - start: 243
        end: 243
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 245
        end: 245
        checkpoint: CK-QUEUE
      - start: 246
        end: 246
        checkpoint: CK-ENTRY
      - start: 247
        end: 247
        checkpoint: CK-TX
      - start: 249
        end: 249
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 251
        end: 251
        checkpoint: CK-RESET
      - start: 253
        end: 253
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 255
        end: 256
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 257
        end: 257
        checkpoint: CK-RECV
      - start: 258
        end: 258
        checkpoint: CK-QUEUE
      - start: 259
        end: 259
        checkpoint: CK-ENTRY
      - start: 260
        end: 260
        checkpoint: CK-ARB
      - start: 261
        end: 261
        checkpoint: CK-WAIT
      - start: 262
        end: 262
        checkpoint: CK-RSP
      - start: 263
        end: 263
        checkpoint: CK-RESET
      - start: 264
        end: 264
        checkpoint: CK-ENV
      - start: 266
        end: 269
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 270
        end: 270
        checkpoint: CK-RECV
      - start: 271
        end: 271
        checkpoint: CK-QUEUE
      - start: 272
        end: 272
        checkpoint: CK-ENTRY
      - start: 273
        end: 273
        checkpoint: CK-ARB
      - start: 274
        end: 274
        checkpoint: CK-WAIT
      - start: 275
        end: 275
        checkpoint: CK-RSP
      - start: 276
        end: 276
        checkpoint: CK-RESET
      - start: 278
        end: 283
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 284
        end: 284
        checkpoint: CK-RESET
      - start: 285
        end: 285
        checkpoint: CK-WAIT
      - start: 286
        end: 286
        checkpoint: CK-PROGRESS
      - start: 287
        end: 287
        checkpoint: CK-ENV
      - start: 289
        end: 292
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 293
        end: 293
        checkpoint: CK-ENV
      - start: 294
        end: 294
        checkpoint: CK-RSP
      - start: 295
        end: 295
        checkpoint: CK-RESET
      - start: 296
        end: 296
        checkpoint: CK-WAIT
      - start: 298
        end: 300
        checkpoint: CK-ENV
      - start: 302
        end: 304
        checkpoint: CK-RSP
      - start: 306
        end: 308
        checkpoint: CK-WAIT
      - start: 310
        end: 315
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 316
        end: 316
        checkpoint: CK-TX-PARENT
      - start: 317
        end: 317
        checkpoint: CK-QUEUE-INTENT
      - start: 318
        end: 318
        checkpoint: CK-PROGRESS
      - start: 319
        end: 319
        checkpoint: CK-RESET-EPOCH
      - start: 320
        end: 330
        checkpoint: IGNORE
        reason: "文档验收或执行状态及其表格结构。仿真、综合、回归、属性和覆盖证据由 OPEN-EXEC-01 承接。"
      - start: 332
        end: 335
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 336
        end: 337
        checkpoint: CK-RESET
      - start: 338
        end: 340
        checkpoint: CK-RECV
      - start: 341
        end: 358
        checkpoint: CK-TX
      - start: 359
        end: 361
        checkpoint: CK-RSP
      - start: 363
        end: 363
        checkpoint: CK-TX
      - start: 365
        end: 370
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 371
        end: 371
        checkpoint: CK-RECV
      - start: 372
        end: 372
        checkpoint: CK-ENTRY
      - start: 373
        end: 373
        checkpoint: CK-ARB
      - start: 374
        end: 374
        checkpoint: IGNORE
        reason: "RTL2Spec 解析设置和构建元数据。当前工作流构建配方见设计主规格绑定章节。"
      - start: 376
        end: 379
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 380
        end: 380
        checkpoint: CK-TX
      - start: 381
        end: 381
        checkpoint: CK-RSP
      - start: 383
        end: 383
        checkpoint: CK-RESET
      - start: 385
        end: 406
        checkpoint: IGNORE
        reason: "范围、版本、基线、编译输入或上下文索引。适用性和证据等级见设计主规格绑定及盘点章节。"
      - start: 407
        end: 407
        checkpoint: CK-QUEUE
      - start: 408
        end: 408
        checkpoint: IGNORE
        reason: "文档验收或执行状态及其表格结构。仿真、综合、回归、属性和覆盖证据由 OPEN-EXEC-01 承接。"
      - start: 409
        end: 409
        checkpoint: CK-RECV
      - start: 411
        end: 414
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 415
        end: 415
        checkpoint: IGNORE
        reason: "端口映射总体统计、原始或预处理位置索引。各引脚的功能行在原设计附录中分别映射。"
      - start: 416
        end: 416
        checkpoint: CK-RECV
      - start: 417
        end: 417
        checkpoint: CK-ENTRY
      - start: 418
        end: 418
        checkpoint: CK-TX
      - start: 419
        end: 419
        checkpoint: CK-RSP
      - start: 420
        end: 420
        checkpoint: CK-ARB
      - start: 421
        end: 421
        checkpoint: CK-QUEUE
      - start: 422
        end: 422
        checkpoint: CK-ENTRY
      - start: 423
        end: 423
        checkpoint: CK-ARB
      - start: 424
        end: 427
        checkpoint: IGNORE
        reason: "范围、版本、基线、编译输入或上下文索引。适用性和证据等级见设计主规格绑定及盘点章节。"
      - start: 429
        end: 432
        checkpoint: IGNORE
        reason: "原文版本变更记录和说明列。已变更的各项行为按原规格所在行分别映射。"
      - start: 434
        end: 439
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 440
        end: 440
        checkpoint: CK-RECV
      - start: 441
        end: 441
        checkpoint: CK-QUEUE
      - start: 442
        end: 442
        checkpoint: CK-ENTRY
      - start: 443
        end: 443
        checkpoint: CK-TX
      - start: 444
        end: 444
        checkpoint: CK-RSP
      - start: 445
        end: 445
        checkpoint: CK-RESET
      - start: 447
        end: 450
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 451
        end: 451
        checkpoint: CK-RECV
      - start: 452
        end: 452
        checkpoint: CK-QUEUE
      - start: 453
        end: 453
        checkpoint: CK-ENTRY
      - start: 454
        end: 454
        checkpoint: CK-ARB
      - start: 455
        end: 455
        checkpoint: CK-WAIT
      - start: 456
        end: 456
        checkpoint: CK-RSP
      - start: 457
        end: 457
        checkpoint: CK-RESET
      - start: 458
        end: 458
        checkpoint: CK-ENV
      - start: 460
        end: 460
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 462
        end: 462
        checkpoint: CK-RECV
      - start: 464
        end: 465
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 466
        end: 466
        checkpoint: CK-RECV
      - start: 468
        end: 468
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 470
        end: 474
        checkpoint: CK-RECV
      - start: 476
        end: 476
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 478
        end: 478
        checkpoint: CK-RECV
      - start: 480
        end: 480
        checkpoint: CK-QUEUE
      - start: 482
        end: 483
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 484
        end: 484
        checkpoint: CK-QUEUE
      - start: 486
        end: 486
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 488
        end: 491
        checkpoint: CK-QUEUE
      - start: 492
        end: 492
        checkpoint: CK-ENTRY
      - start: 494
        end: 494
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 496
        end: 496
        checkpoint: CK-QUEUE
      - start: 498
        end: 498
        checkpoint: CK-ARB
      - start: 500
        end: 501
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 502
        end: 502
        checkpoint: CK-WAIT
      - start: 504
        end: 504
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 506
        end: 509
        checkpoint: CK-WAIT
      - start: 510
        end: 510
        checkpoint: CK-ARB
      - start: 512
        end: 512
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 514
        end: 514
        checkpoint: CK-TX
      - start: 516
        end: 516
        checkpoint: CK-RSP
      - start: 518
        end: 519
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 520
        end: 520
        checkpoint: CK-RSP
      - start: 522
        end: 522
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 524
        end: 528
        checkpoint: CK-RSP
      - start: 530
        end: 530
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 532
        end: 532
        checkpoint: CK-RSP
      - start: 534
        end: 534
        checkpoint: CK-RESET
      - start: 536
        end: 537
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 538
        end: 538
        checkpoint: CK-RESET
      - start: 540
        end: 540
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 542
        end: 546
        checkpoint: CK-RESET
      - start: 548
        end: 548
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 550
        end: 550
        checkpoint: CK-RESET
      - start: 552
        end: 552
        checkpoint: IGNORE
        reason: "范围、版本、基线、编译输入或上下文索引。适用性和证据等级见设计主规格绑定及盘点章节。"
  - path: inputs/rtl2spec/StashPrefetcher_document_quality_review.md
    lines:
      - start: 3
        end: 3
        checkpoint: IGNORE
        reason: "仅为文档名称，未声明行为或接口约束。"
      - start: 5
        end: 8
        checkpoint: IGNORE
        reason: "范围、版本、基线、编译输入或上下文索引。适用性和证据等级见设计主规格绑定及盘点章节。"
      - start: 9
        end: 9
        checkpoint: IGNORE
        reason: "端口映射总体统计、原始或预处理位置索引。各引脚的功能行在原设计附录中分别映射。"
      - start: 10
        end: 11
        checkpoint: IGNORE
        reason: "范围、版本、基线、编译输入或上下文索引。适用性和证据等级见设计主规格绑定及盘点章节。"
      - start: 13
        end: 16
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 17
        end: 17
        checkpoint: CK-RECV
      - start: 18
        end: 18
        checkpoint: CK-QUEUE
      - start: 19
        end: 19
        checkpoint: CK-ENTRY
      - start: 20
        end: 20
        checkpoint: CK-ARB
      - start: 21
        end: 21
        checkpoint: CK-RSP
      - start: 22
        end: 22
        checkpoint: CK-RESET
      - start: 24
        end: 28
        checkpoint: IGNORE
        reason: "文档统计表头、行为数量或规划 CK、COV、场景及 OPEN 条目计数，未声明新的功能或覆盖结果。"
      - start: 29
        end: 29
        checkpoint: CK-RSP
      - start: 30
        end: 30
        checkpoint: IGNORE
        reason: "确定性提取器限制和人工记录统计。五项实现语义各有对应的源码复核行和检查点。"
      - start: 31
        end: 33
        checkpoint: IGNORE
        reason: "文档统计表头、行为数量或规划 CK、COV、场景及 OPEN 条目计数，未声明新的功能或覆盖结果。"
      - start: 35
        end: 38
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 39
        end: 39
        checkpoint: CK-TX-PARENT
      - start: 40
        end: 40
        checkpoint: CK-QUEUE-INTENT
      - start: 41
        end: 41
        checkpoint: CK-PROGRESS
      - start: 42
        end: 42
        checkpoint: CK-RESET-EPOCH
      - start: 43
        end: 43
        checkpoint: IGNORE
        reason: "文档验收或执行状态及其表格结构。仿真、综合、回归、属性和覆盖证据由 OPEN-EXEC-01 承接。"
      - start: 45
        end: 45
        checkpoint: CK-RSP
      - start: 47
        end: 60
        checkpoint: IGNORE
        reason: "文档验收或执行状态及其表格结构。仿真、综合、回归、属性和覆盖证据由 OPEN-EXEC-01 承接。"
      - start: 62
        end: 69
        checkpoint: IGNORE
        reason: "相关源码附录的围栏、标题或索引说明，源码子模块条目单独映射。"
      - start: 70
        end: 70
        checkpoint: CK-ARB
      - start: 71
        end: 71
        checkpoint: CK-QUEUE
      - start: 72
        end: 72
        checkpoint: CK-ENTRY
      - start: 73
        end: 73
        checkpoint: CK-ARB
      - start: 75
        end: 91
        checkpoint: IGNORE
        reason: "文档验收或执行状态及其表格结构。仿真、综合、回归、属性和覆盖证据由 OPEN-EXEC-01 承接。"
  - path: inputs/docs/stash_prefetcher.md
    lines:
      - start: 1
        end: 1
        checkpoint: IGNORE
        reason: "仅为文档名称，未声明行为或接口约束。"
      - start: 3
        end: 4
        checkpoint: IGNORE
        reason: "文档验收或执行状态及其表格结构。仿真、综合、回归、属性和覆盖证据由 OPEN-EXEC-01 承接。"
      - start: 6
        end: 6
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 8
        end: 8
        checkpoint: CK-TX-PARENT
      - start: 10
        end: 10
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 12
        end: 12
        checkpoint: CK-RECV
      - start: 14
        end: 17
        checkpoint: IGNORE
        reason: "表头、分隔行或通用栏目标题，无单独功能语义。"
      - start: 18
        end: 18
        checkpoint: CK-RECV
      - start: 19
        end: 19
        checkpoint: CK-QUEUE
      - start: 20
        end: 20
        checkpoint: CK-ENTRY
      - start: 21
        end: 21
        checkpoint: CK-ARB
      - start: 22
        end: 22
        checkpoint: CK-RSP
      - start: 23
        end: 23
        checkpoint: CK-RESET
      - start: 25
        end: 25
        checkpoint: IGNORE
        reason: "组织段落、参与者、验收项或分组的标题和标签。功能化标题另关联对应检查点。"
      - start: 27
        end: 30
        checkpoint: CK-CHI-COMP
      - start: 32
        end: 32
        checkpoint: CK-RSP-PARENT
      - start: 34
        end: 34
        checkpoint: CK-QUEUE-INTENT
      - start: 35
        end: 45
        checkpoint: IGNORE
        reason: "历史实例、源码定位、生成配置或绑定的证据边界。当前工作流绑定在设计主规格单列。"
```
