
# l_credit2_decoupled 来源逐行映射

## 接收版本与映射规则

依据 `ut_project/results/input_inventory.json` 的 provided 清单。两份文件均已实读，SHA-256 与清单相符。表和 YAML 使用各原件的物理行号，区间含首尾。RTL2Spec 设计文档共 595 行，其中 406 行非空。质量复核共 81 行，其中 57 行非空。

YAML 每条给一个主要检查点，复合条款的其余责任列在下表。CK-* 使用 UT 设计规格中的实际 ID。接收文档所写 CK-INPUT 主要对应 CK-SOURCE-CREDIT，入口时序及无额探针另由 CK-ACCEPT 检查。接收文档的 CK-COVER-FIFO 对应 CK-FIFO 的事件与可达前态，并由 CK-CAPACITY 跟踪证明和见证缺口。接收文档中的 Coverage 或 CASE 名保留为来源记录，当前工件描述检查方案。

## 复合条款与独立义务

| 接收原件物理行 | 代表映射及补充检查 |
| --- | --- |
| 设计 10–36、46–54、60–71、89–112 | 总览和通路的各项义务分别落在 CK-SOURCE-CREDIT 的源端许可、CK-LINK-STATE 的父级状态、CK-GRANT 的本地额度发放、CK-ACCEPT 与 CK-FIFO 的实际捕获、CK-DELIVER 的非零握手、CK-ZERO 的内部终止、CK-RECLAIM 与 CK-PARENT-RECLAIM 的结清和回收、CK-RESET 与 CK-RESET-COORDINATION 的复位及新旧区间。第 25–32 行的已发额度、实际占用、容量和等待由 CK-CAPACITY、CK-FIFO、CK-SINK-PROGRESS 分别核对。第 46、53 行所述逐 flit 响应路径不适用，发放与结清各自检查。 |
| 设计 77–86、119–131 | CK-GRANT 检查沿前容量门控、登记和每周期一份；CK-ACCEPT 分辨先有额度的入口使用；CK-CAPACITY 覆盖跨周期预算、满首释放与实际写入一致性；CK-LINK-STATE、CK-SOURCE-CREDIT 待确认生产切换和实际受领相位。第 86 行还由 CK-DELIVER 核对反压、CK-RESET 核对复位有效性。 |
| 设计 139–149、157–167、247、259–262 | CK-ACCEPT 核对请求与真写；CK-FIFO 核对 RAM、沿前队首、空无旁路、未满并发和回绕；CK-CAPACITY 承担满不可接受、首释放发放相位和复位归纳。CK-ZERO、CK-DELIVER 分别负责两类移除触发与身份终态，CK-FLIT-SEMANTICS 承接入口位序依据，CK-RESET 承担复位撤销。 |
| 设计 175–185、291、303、328、340、379–394、398、547–551 | CK-DELIVER 负责 valid 与 ready 同高的采样、十四字段比较、后项写入时的首项保持和唯一交付。CK-FLIT-SEMANTICS 承接真实字段布局、地址及 opcode 合法域。第 181 行的持续反压及第 316 行的公平性由 CK-SINK-PROGRESS 跟踪，复位终态由 CK-RESET 负责。 |
| 设计 193–203、292、304、329、341、346、415、561–565 | CK-ZERO 分别关注前项受阻、相邻连续零、两种 ready、零项移除和空读零对照。CK-FIFO 核验零项移除与后项写同沿及净占用，CK-GRANT 核验释放只影响后续比较，CK-FLIT-SEMANTICS 保留零编码的生产来源。CK-DELIVER 承接后续非零项的实际交付。 |
| 设计 211–221、293、305、330、341、396、575–579 | CK-RECLAIM 通过与排空相反的前态及同沿补发对照当前余额，CK-PARENT-RECLAIM 负责实际父级取样与回收。禁发余额持续不归零由 CK-SOURCE-CREDIT 确认对端何时用掉或处置旧额度。 |
| 设计 229–239、294、306、314–315、331、342、414–418、589–593 | CK-RESET 区分断言传播、保持、释放至首发及真实新事务，禁止 RAM 残留成为有效交付。CK-SOURCE-CREDIT 负责新旧额度资格，CK-RESET-COORDINATION 待真实释放、同步及端点作废合同。CK-ZERO 与 CK-DELIVER 用新身份区分适用的消费路径。 |
| 设计 286–290、300–302、323–327、335、339–340、485–489、505–537 | 入口合法性、负向探针与生产可达证据分别落在 CK-SOURCE-CREDIT、CK-ACCEPT、CK-FIFO 和 CK-CAPACITY。CK-GRANT 将首次释放与后续发放分沿核对，CK-LINK-STATE 另确认编码转换。覆盖命中要求保留对应实际事件或等待检查。 |
| 设计 354–358，质量复核 9、32–37 | OPEN-SPEC-01 分别对应 CK-LINK-STATE、CK-SOURCE-CREDIT、CK-FLIT-SEMANTICS 和 CK-PARENT-RECLAIM。OPEN-ENV-01 由 CK-RESET-COORDINATION 代表，另覆盖 CK-SOURCE-CREDIT、CK-PARENT-RECLAIM 与 CK-SINK-PROGRESS。OPEN-VERIFY-01 是全部检查点的证据门槛。OPEN-REACH-01 由 CK-CAPACITY 代表，保留 CK-GRANT、CK-ACCEPT、CK-FIFO 的证明和可达见证。OPEN-CHECKER-01 的声明驱动、完整异步事件及实际 FIFO 使能定位分别影响 CK-GRANT、CK-ACCEPT、CK-FIFO、CK-ZERO、CK-RESET，关闭证据是同配置独立 AST 或等价绑定。 |
| 设计 374–398、406–408、414–418、450–457，质量复核 13–19 | 附录物理端口、源码及复核交叉核对。十四字段均归 CK-DELIVER，入口打包及消费者语义归 CK-FLIT-SEMANTICS，opcode 同时影响 CK-ZERO。物理时钟与异步复位分别由本地采样和 CK-RESET-COORDINATION 处理。发放相位、容量、请求与真写，以及队首移除各保有独立检查，证据索引不替代其观测。 |

## 原件物理行

```yaml
kind: line_map
dut: l_credit2_decoupled
sources:
  - path: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md
    lines:
      - start: 2
        end: 2
        checkpoint: IGNORE
        reason: 接收文档标题、模板号和摘要小标题，用于定位文档。
      - start: 4
        end: 4
        checkpoint: IGNORE
        reason: 接收文档标题、模板号和摘要小标题，用于定位文档。
      - start: 6
        end: 6
        checkpoint: IGNORE
        reason: 接收文档标题、模板号和摘要小标题，用于定位文档。
      - start: 8
        end: 8
        checkpoint: IGNORE
        reason: 接收文档标题、模板号和摘要小标题，用于定位文档。
      - start: 10
        end: 10
        checkpoint: CK-DELIVER
      - start: 12
        end: 12
        checkpoint: CK-SOURCE-CREDIT
      - start: 14
        end: 14
        checkpoint: CK-SOURCE-CREDIT
      - start: 15
        end: 15
        checkpoint: CK-LINK-STATE
      - start: 17
        end: 17
        checkpoint: CK-DELIVER
      - start: 19
        end: 19
        checkpoint: CK-GRANT
      - start: 20
        end: 20
        checkpoint: CK-DELIVER
      - start: 21
        end: 21
        checkpoint: CK-PARENT-RECLAIM
      - start: 23
        end: 23
        checkpoint: IGNORE
        reason: 接收文档标题、模板号和摘要小标题，用于定位文档。
      - start: 25
        end: 25
        checkpoint: CK-GRANT
      - start: 26
        end: 26
        checkpoint: CK-FIFO
      - start: 27
        end: 27
        checkpoint: CK-RECLAIM
      - start: 29
        end: 29
        checkpoint: IGNORE
        reason: 接收文档标题、模板号和摘要小标题，用于定位文档。
      - start: 31
        end: 31
        checkpoint: CK-FIFO
      - start: 32
        end: 32
        checkpoint: CK-CAPACITY
      - start: 34
        end: 34
        checkpoint: IGNORE
        reason: 接收文档标题、模板号和摘要小标题，用于定位文档。
      - start: 36
        end: 36
        checkpoint: CK-DELIVER
      - start: 38
        end: 38
        checkpoint: IGNORE
        reason: 接收文档标题、模板号和摘要小标题，用于定位文档。
      - start: 40
        end: 40
        checkpoint: IGNORE
        reason: OPEN 项总索引，实质约束分别在第 354–358 行关联。
      - start: 42
        end: 42
        checkpoint: IGNORE
        reason: 接收文档标题、模板号和摘要小标题，用于定位文档。
      - start: 44
        end: 44
        checkpoint: IGNORE
        reason: 接收文档标题、模板号和摘要小标题，用于定位文档。
      - start: 46
        end: 46
        checkpoint: CK-DELIVER
      - start: 48
        end: 48
        checkpoint: CK-DELIVER
      - start: 50
        end: 50
        checkpoint: CK-SOURCE-CREDIT
      - start: 51
        end: 52
        checkpoint: CK-ACCEPT
      - start: 53
        end: 53
        checkpoint: CK-DELIVER
      - start: 54
        end: 54
        checkpoint: CK-RESET
      - start: 56
        end: 56
        checkpoint: IGNORE
        reason: 接收文档标题、模板号和摘要小标题，用于定位文档。
      - start: 58
        end: 59
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 60
        end: 60
        checkpoint: CK-FIFO
      - start: 61
        end: 61
        checkpoint: CK-RESET
      - start: 62
        end: 63
        checkpoint: CK-ACCEPT
      - start: 64
        end: 64
        checkpoint: CK-GRANT
      - start: 65
        end: 67
        checkpoint: CK-DELIVER
      - start: 68
        end: 68
        checkpoint: CK-GRANT
      - start: 69
        end: 69
        checkpoint: CK-RECLAIM
      - start: 71
        end: 71
        checkpoint: CK-DELIVER
      - start: 73
        end: 73
        checkpoint: CK-CAPACITY
      - start: 75
        end: 75
        checkpoint: IGNORE
        reason: 资源表的列名，各资源及其读写和冲突规则在第 77–79 行关联。
      - start: 76
        end: 76
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 77
        end: 77
        checkpoint: CK-GRANT
      - start: 78
        end: 78
        checkpoint: CK-CAPACITY
      - start: 79
        end: 79
        checkpoint: CK-GRANT
      - start: 82
        end: 82
        checkpoint: CK-CAPACITY
      - start: 84
        end: 84
        checkpoint: CK-CAPACITY
      - start: 86
        end: 86
        checkpoint: CK-CAPACITY
      - start: 88
        end: 89
        checkpoint: IGNORE
        reason: 图形语法、层级框名称或围栏，只控制图形布局。实际节点和连线已关联。
      - start: 90
        end: 90
        checkpoint: CK-SOURCE-CREDIT
      - start: 91
        end: 91
        checkpoint: CK-DELIVER
      - start: 92
        end: 92
        checkpoint: CK-LINK-STATE
      - start: 93
        end: 93
        checkpoint: CK-RESET
      - start: 94
        end: 94
        checkpoint: IGNORE
        reason: 图形语法、层级框名称或围栏，只控制图形布局。实际节点和连线已关联。
      - start: 95
        end: 95
        checkpoint: CK-ACCEPT
      - start: 96
        end: 96
        checkpoint: CK-FIFO
      - start: 97
        end: 97
        checkpoint: CK-DELIVER
      - start: 98
        end: 98
        checkpoint: CK-RECLAIM
      - start: 99
        end: 99
        checkpoint: CK-ZERO
      - start: 100
        end: 100
        checkpoint: CK-ACCEPT
      - start: 101
        end: 102
        checkpoint: CK-GRANT
      - start: 103
        end: 103
        checkpoint: CK-ZERO
      - start: 104
        end: 104
        checkpoint: IGNORE
        reason: 图形语法、层级框名称或围栏，只控制图形布局。实际节点和连线已关联。
      - start: 105
        end: 105
        checkpoint: CK-ACCEPT
      - start: 106
        end: 107
        checkpoint: CK-DELIVER
      - start: 108
        end: 108
        checkpoint: CK-GRANT
      - start: 109
        end: 109
        checkpoint: CK-LINK-STATE
      - start: 110
        end: 110
        checkpoint: CK-RECLAIM
      - start: 111
        end: 112
        checkpoint: CK-RESET
      - start: 113
        end: 113
        checkpoint: IGNORE
        reason: 图形语法、层级框名称或围栏，只控制图形布局。实际节点和连线已关联。
      - start: 115
        end: 115
        checkpoint: IGNORE
        reason: 接收文档标题、模板号和摘要小标题，用于定位文档。
      - start: 117
        end: 117
        checkpoint: CK-GRANT
      - start: 119
        end: 119
        checkpoint: CK-GRANT
      - start: 121
        end: 121
        checkpoint: CK-GRANT
      - start: 123
        end: 123
        checkpoint: CK-GRANT
      - start: 125
        end: 125
        checkpoint: CK-GRANT
      - start: 127
        end: 127
        checkpoint: CK-GRANT
      - start: 129
        end: 129
        checkpoint: CK-GRANT
      - start: 131
        end: 131
        checkpoint: CK-GRANT
      - start: 133
        end: 133
        checkpoint: CK-GRANT
      - start: 135
        end: 135
        checkpoint: CK-ACCEPT
      - start: 137
        end: 137
        checkpoint: CK-ACCEPT
      - start: 139
        end: 139
        checkpoint: CK-ACCEPT
      - start: 141
        end: 141
        checkpoint: CK-ACCEPT
      - start: 143
        end: 143
        checkpoint: CK-ACCEPT
      - start: 145
        end: 145
        checkpoint: CK-ACCEPT
      - start: 147
        end: 147
        checkpoint: CK-ACCEPT
      - start: 149
        end: 149
        checkpoint: CK-ACCEPT
      - start: 151
        end: 151
        checkpoint: CK-ACCEPT
      - start: 153
        end: 153
        checkpoint: CK-FIFO
      - start: 155
        end: 155
        checkpoint: CK-FIFO
      - start: 157
        end: 157
        checkpoint: CK-FIFO
      - start: 159
        end: 159
        checkpoint: CK-FIFO
      - start: 161
        end: 161
        checkpoint: CK-FIFO
      - start: 163
        end: 163
        checkpoint: CK-FIFO
      - start: 165
        end: 165
        checkpoint: CK-FIFO
      - start: 167
        end: 167
        checkpoint: CK-FIFO
      - start: 169
        end: 169
        checkpoint: CK-FIFO
      - start: 171
        end: 171
        checkpoint: CK-DELIVER
      - start: 173
        end: 173
        checkpoint: CK-DELIVER
      - start: 175
        end: 175
        checkpoint: CK-DELIVER
      - start: 177
        end: 177
        checkpoint: CK-DELIVER
      - start: 179
        end: 179
        checkpoint: CK-DELIVER
      - start: 181
        end: 181
        checkpoint: CK-DELIVER
      - start: 183
        end: 183
        checkpoint: CK-DELIVER
      - start: 185
        end: 185
        checkpoint: CK-DELIVER
      - start: 187
        end: 187
        checkpoint: CK-DELIVER
      - start: 189
        end: 189
        checkpoint: CK-ZERO
      - start: 191
        end: 191
        checkpoint: CK-ZERO
      - start: 193
        end: 193
        checkpoint: CK-ZERO
      - start: 195
        end: 195
        checkpoint: CK-ZERO
      - start: 197
        end: 197
        checkpoint: CK-ZERO
      - start: 199
        end: 199
        checkpoint: CK-ZERO
      - start: 201
        end: 201
        checkpoint: CK-ZERO
      - start: 203
        end: 203
        checkpoint: CK-ZERO
      - start: 205
        end: 205
        checkpoint: CK-ZERO
      - start: 207
        end: 207
        checkpoint: CK-RECLAIM
      - start: 209
        end: 209
        checkpoint: CK-RECLAIM
      - start: 211
        end: 211
        checkpoint: CK-RECLAIM
      - start: 213
        end: 213
        checkpoint: CK-RECLAIM
      - start: 215
        end: 215
        checkpoint: CK-RECLAIM
      - start: 217
        end: 217
        checkpoint: CK-RECLAIM
      - start: 219
        end: 219
        checkpoint: CK-RECLAIM
      - start: 221
        end: 221
        checkpoint: CK-RECLAIM
      - start: 223
        end: 223
        checkpoint: CK-RECLAIM
      - start: 225
        end: 225
        checkpoint: CK-RESET
      - start: 227
        end: 227
        checkpoint: CK-RESET
      - start: 229
        end: 229
        checkpoint: CK-RESET
      - start: 231
        end: 231
        checkpoint: CK-RESET
      - start: 233
        end: 233
        checkpoint: CK-RESET
      - start: 235
        end: 235
        checkpoint: CK-RESET
      - start: 237
        end: 237
        checkpoint: CK-RESET
      - start: 239
        end: 239
        checkpoint: CK-RESET
      - start: 241
        end: 241
        checkpoint: CK-RESET
      - start: 243
        end: 243
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 245
        end: 245
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 247
        end: 247
        checkpoint: CK-CAPACITY
      - start: 249
        end: 249
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 251
        end: 251
        checkpoint: CK-CAPACITY
      - start: 252
        end: 252
        checkpoint: CK-FIFO
      - start: 253
        end: 253
        checkpoint: CK-FLIT-SEMANTICS
      - start: 255
        end: 255
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 257
        end: 258
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 259
        end: 259
        checkpoint: CK-SOURCE-CREDIT
      - start: 260
        end: 262
        checkpoint: CK-CAPACITY
      - start: 264
        end: 264
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 266
        end: 266
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 268
        end: 268
        checkpoint: CK-SOURCE-CREDIT
      - start: 269
        end: 269
        checkpoint: CK-GRANT
      - start: 270
        end: 270
        checkpoint: CK-RECLAIM
      - start: 272
        end: 272
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 274
        end: 274
        checkpoint: CK-FIFO
      - start: 275
        end: 275
        checkpoint: CK-DELIVER
      - start: 276
        end: 276
        checkpoint: CK-ZERO
      - start: 278
        end: 278
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 280
        end: 280
        checkpoint: CK-RESET
      - start: 282
        end: 282
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 284
        end: 285
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 286
        end: 286
        checkpoint: CK-SOURCE-CREDIT
      - start: 287
        end: 287
        checkpoint: CK-GRANT
      - start: 288
        end: 288
        checkpoint: CK-ACCEPT
      - start: 289
        end: 290
        checkpoint: CK-FIFO
      - start: 291
        end: 291
        checkpoint: CK-DELIVER
      - start: 292
        end: 292
        checkpoint: CK-ZERO
      - start: 293
        end: 293
        checkpoint: CK-RECLAIM
      - start: 294
        end: 294
        checkpoint: CK-RESET
      - start: 296
        end: 296
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 298
        end: 299
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 300
        end: 300
        checkpoint: CK-GRANT
      - start: 301
        end: 301
        checkpoint: CK-ACCEPT
      - start: 302
        end: 302
        checkpoint: CK-FIFO
      - start: 303
        end: 303
        checkpoint: CK-DELIVER
      - start: 304
        end: 304
        checkpoint: CK-ZERO
      - start: 305
        end: 305
        checkpoint: CK-RECLAIM
      - start: 306
        end: 306
        checkpoint: CK-RESET
      - start: 308
        end: 308
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 310
        end: 310
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 312
        end: 313
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 314
        end: 314
        checkpoint: CK-RESET
      - start: 315
        end: 315
        checkpoint: CK-ACCEPT
      - start: 316
        end: 316
        checkpoint: CK-SINK-PROGRESS
      - start: 317
        end: 317
        checkpoint: CK-CAPACITY
      - start: 319
        end: 319
        checkpoint: IGNORE
        reason: 属性实现状态小标题，定义及实现情况见第 323–331 行。
      - start: 321
        end: 322
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 323
        end: 323
        checkpoint: CK-SOURCE-CREDIT
      - start: 324
        end: 324
        checkpoint: CK-GRANT
      - start: 325
        end: 325
        checkpoint: CK-ACCEPT
      - start: 326
        end: 327
        checkpoint: CK-FIFO
      - start: 328
        end: 328
        checkpoint: CK-DELIVER
      - start: 329
        end: 329
        checkpoint: CK-ZERO
      - start: 330
        end: 330
        checkpoint: CK-RECLAIM
      - start: 331
        end: 331
        checkpoint: CK-RESET
      - start: 333
        end: 333
        checkpoint: CK-SOURCE-CREDIT
      - start: 335
        end: 335
        checkpoint: CK-SOURCE-CREDIT
      - start: 337
        end: 337
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 339
        end: 339
        checkpoint: CK-GRANT
      - start: 340
        end: 340
        checkpoint: CK-FIFO
      - start: 341
        end: 341
        checkpoint: CK-ZERO
      - start: 342
        end: 342
        checkpoint: CK-RESET
      - start: 344
        end: 344
        checkpoint: CK-FIFO
      - start: 346
        end: 346
        checkpoint: CK-FIFO
      - start: 348
        end: 348
        checkpoint: IGNORE
        reason: OPEN 项总索引，实质约束分别在第 354–358 行关联。
      - start: 350
        end: 350
        checkpoint: IGNORE
        reason: OPEN 项总索引，实质约束分别在第 354–358 行关联。
      - start: 352
        end: 352
        checkpoint: IGNORE
        reason: OPEN 项总索引，实质约束分别在第 354–358 行关联。
      - start: 353
        end: 353
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 354
        end: 354
        checkpoint: CK-FLIT-SEMANTICS
      - start: 355
        end: 355
        checkpoint: CK-RESET-COORDINATION
      - start: 356
        end: 356
        checkpoint: IGNORE
        reason: 此项登记缺失的独立判据及未执行工件，适用于全部检查点，关闭条件见规格 OPEN-VERIFY-01。
      - start: 357
        end: 358
        checkpoint: CK-CAPACITY
      - start: 360
        end: 360
        checkpoint: IGNORE
        reason: 验证范围或签核状态记录，记录本资料的复核和未执行历史。
      - start: 362
        end: 363
        checkpoint: IGNORE
        reason: 签核状态表的表头和分隔符，结果由下方各行记录。
      - start: 364
        end: 368
        checkpoint: IGNORE
        reason: 验证范围或签核状态记录，记录本资料的复核和未执行历史。
      - start: 370
        end: 370
        checkpoint: CK-DELIVER
      - start: 372
        end: 372
        checkpoint: CK-DELIVER
      - start: 373
        end: 373
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 374
        end: 374
        checkpoint: CK-RESET-COORDINATION
      - start: 375
        end: 375
        checkpoint: CK-RESET
      - start: 376
        end: 377
        checkpoint: CK-SOURCE-CREDIT
      - start: 378
        end: 378
        checkpoint: CK-GRANT
      - start: 379
        end: 394
        checkpoint: CK-DELIVER
      - start: 395
        end: 395
        checkpoint: CK-LINK-STATE
      - start: 396
        end: 396
        checkpoint: CK-PARENT-RECLAIM
      - start: 398
        end: 398
        checkpoint: CK-DELIVER
      - start: 400
        end: 400
        checkpoint: CK-LINK-STATE
      - start: 402
        end: 402
        checkpoint: CK-CAPACITY
      - start: 404
        end: 404
        checkpoint: IGNORE
        reason: 参数表的列名，实际容量、位宽和配置在后续行关联。
      - start: 405
        end: 405
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 406
        end: 406
        checkpoint: CK-FIFO
      - start: 407
        end: 407
        checkpoint: CK-CAPACITY
      - start: 408
        end: 408
        checkpoint: CK-DELIVER
      - start: 410
        end: 410
        checkpoint: CK-LINK-STATE
      - start: 412
        end: 412
        checkpoint: CK-LINK-STATE
      - start: 413
        end: 413
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 414
        end: 414
        checkpoint: CK-GRANT
      - start: 415
        end: 415
        checkpoint: CK-ZERO
      - start: 416
        end: 416
        checkpoint: CK-RECLAIM
      - start: 418
        end: 418
        checkpoint: CK-LINK-STATE
      - start: 420
        end: 420
        checkpoint: IGNORE
        reason: 构建或文档控制元数据，用于输入版本定位。功能参数见同附录实质条目。
      - start: 422
        end: 422
        checkpoint: IGNORE
        reason: 构建或文档控制元数据，用于输入版本定位。功能参数见同附录实质条目。
      - start: 424
        end: 425
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 426
        end: 435
        checkpoint: IGNORE
        reason: 构建或文档控制元数据，用于输入版本定位。功能参数见同附录实质条目。
      - start: 437
        end: 438
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 439
        end: 440
        checkpoint: CK-FIFO
      - start: 441
        end: 441
        checkpoint: IGNORE
        reason: 验证范围或签核状态记录，记录本资料的复核和未执行历史。
      - start: 442
        end: 442
        checkpoint: CK-LINK-STATE
      - start: 444
        end: 444
        checkpoint: IGNORE
        reason: 构建或文档控制元数据，用于输入版本定位。功能参数见同附录实质条目。
      - start: 446
        end: 446
        checkpoint: IGNORE
        reason: 构建或文档控制元数据，用于输入版本定位。功能参数见同附录实质条目。
      - start: 448
        end: 449
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 450
        end: 450
        checkpoint: CK-FLIT-SEMANTICS
      - start: 451
        end: 451
        checkpoint: CK-GRANT
      - start: 452
        end: 452
        checkpoint: CK-ACCEPT
      - start: 453
        end: 453
        checkpoint: CK-GRANT
      - start: 454
        end: 457
        checkpoint: CK-FIFO
      - start: 458
        end: 460
        checkpoint: IGNORE
        reason: 派工、草稿或版本索引，只提供证据出处及历史身份。
      - start: 462
        end: 463
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 464
        end: 464
        checkpoint: IGNORE
        reason: 派工、草稿或版本索引，只提供证据出处及历史身份。
      - start: 465
        end: 465
        checkpoint: CK-CAPACITY
      - start: 467
        end: 467
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 469
        end: 469
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 471
        end: 472
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 473
        end: 473
        checkpoint: CK-SOURCE-CREDIT
      - start: 474
        end: 474
        checkpoint: CK-GRANT
      - start: 475
        end: 475
        checkpoint: CK-RECLAIM
      - start: 476
        end: 476
        checkpoint: CK-FIFO
      - start: 477
        end: 477
        checkpoint: CK-DELIVER
      - start: 478
        end: 478
        checkpoint: CK-ZERO
      - start: 479
        end: 479
        checkpoint: CK-RESET
      - start: 481
        end: 481
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 483
        end: 484
        checkpoint: IGNORE
        reason: 表头或列分隔符，仅说明下方条目的排版和列含义。
      - start: 485
        end: 485
        checkpoint: CK-SOURCE-CREDIT
      - start: 486
        end: 486
        checkpoint: CK-GRANT
      - start: 487
        end: 487
        checkpoint: CK-ACCEPT
      - start: 488
        end: 489
        checkpoint: CK-FIFO
      - start: 490
        end: 490
        checkpoint: CK-DELIVER
      - start: 491
        end: 491
        checkpoint: CK-ZERO
      - start: 492
        end: 492
        checkpoint: CK-RECLAIM
      - start: 493
        end: 493
        checkpoint: CK-RESET
      - start: 495
        end: 495
        checkpoint: IGNORE
        reason: 检查计划章节标题或组织标签，具体检查与适用条件在各行。
      - start: 497
        end: 497
        checkpoint: CK-GRANT
      - start: 499
        end: 501
        checkpoint: CK-GRANT
      - start: 503
        end: 503
        checkpoint: CK-GRANT
      - start: 505
        end: 507
        checkpoint: CK-GRANT
      - start: 509
        end: 509
        checkpoint: CK-GRANT
      - start: 511
        end: 511
        checkpoint: CK-ACCEPT
      - start: 513
        end: 515
        checkpoint: CK-ACCEPT
      - start: 517
        end: 517
        checkpoint: CK-ACCEPT
      - start: 519
        end: 521
        checkpoint: CK-ACCEPT
      - start: 523
        end: 523
        checkpoint: CK-ACCEPT
      - start: 525
        end: 525
        checkpoint: CK-FIFO
      - start: 527
        end: 529
        checkpoint: CK-FIFO
      - start: 531
        end: 531
        checkpoint: CK-FIFO
      - start: 533
        end: 535
        checkpoint: CK-FIFO
      - start: 537
        end: 537
        checkpoint: CK-FIFO
      - start: 539
        end: 539
        checkpoint: CK-DELIVER
      - start: 541
        end: 543
        checkpoint: CK-DELIVER
      - start: 545
        end: 545
        checkpoint: CK-DELIVER
      - start: 547
        end: 549
        checkpoint: CK-DELIVER
      - start: 551
        end: 551
        checkpoint: CK-DELIVER
      - start: 553
        end: 553
        checkpoint: CK-ZERO
      - start: 555
        end: 557
        checkpoint: CK-ZERO
      - start: 559
        end: 559
        checkpoint: CK-ZERO
      - start: 561
        end: 563
        checkpoint: CK-ZERO
      - start: 565
        end: 565
        checkpoint: CK-ZERO
      - start: 567
        end: 567
        checkpoint: CK-RECLAIM
      - start: 569
        end: 571
        checkpoint: CK-RECLAIM
      - start: 573
        end: 573
        checkpoint: CK-RECLAIM
      - start: 575
        end: 577
        checkpoint: CK-RECLAIM
      - start: 579
        end: 579
        checkpoint: CK-RECLAIM
      - start: 581
        end: 581
        checkpoint: CK-RESET
      - start: 583
        end: 585
        checkpoint: CK-RESET
      - start: 587
        end: 587
        checkpoint: CK-RESET
      - start: 589
        end: 591
        checkpoint: CK-RESET
      - start: 593
        end: 593
        checkpoint: CK-RESET
      - start: 595
        end: 595
        checkpoint: IGNORE
        reason: RTL2Spec 生成器的配置、版本和输入摘要标签。
  - path: inputs/rtl2spec/LCredit2Decoupled_document_quality_review.md
    lines:
      - start: 2
        end: 2
        checkpoint: IGNORE
        reason: 报告标题或分类小标题，用于组织输入、复核及签核记录。
      - start: 4
        end: 4
        checkpoint: IGNORE
        reason: 报告标题或分类小标题，用于组织输入、复核及签核记录。
      - start: 6
        end: 8
        checkpoint: IGNORE
        reason: 派工与闭包配置、源文件和端口工件的身份索引。功能义务见源码复核逐条记录和设计附录 A。
      - start: 9
        end: 9
        checkpoint: CK-FLIT-SEMANTICS
      - start: 11
        end: 11
        checkpoint: IGNORE
        reason: 报告标题或分类小标题，用于组织输入、复核及签核记录。
      - start: 13
        end: 13
        checkpoint: CK-GRANT
      - start: 14
        end: 14
        checkpoint: CK-ACCEPT
      - start: 15
        end: 15
        checkpoint: CK-FIFO
      - start: 16
        end: 16
        checkpoint: CK-DELIVER
      - start: 17
        end: 17
        checkpoint: CK-ZERO
      - start: 18
        end: 18
        checkpoint: CK-RECLAIM
      - start: 19
        end: 19
        checkpoint: CK-RESET
      - start: 21
        end: 21
        checkpoint: IGNORE
        reason: 报告标题或分类小标题，用于组织输入、复核及签核记录。
      - start: 23
        end: 28
        checkpoint: IGNORE
        reason: 统计表的记录列及事实提取计数。具体功能和开放义务分别在第 13–19、32–37 行。
      - start: 30
        end: 30
        checkpoint: IGNORE
        reason: 报告标题或分类小标题，用于组织输入、复核及签核记录。
      - start: 32
        end: 32
        checkpoint: CK-FLIT-SEMANTICS
      - start: 33
        end: 33
        checkpoint: CK-RESET-COORDINATION
      - start: 34
        end: 34
        checkpoint: IGNORE
        reason: 记录当前缺少的执行工件或其 Unrun 状态，适用于所有检查点，关闭条件见规格 OPEN-VERIFY-01。
      - start: 35
        end: 36
        checkpoint: CK-CAPACITY
      - start: 37
        end: 37
        checkpoint: CK-FLIT-SEMANTICS
      - start: 39
        end: 39
        checkpoint: IGNORE
        reason: 报告标题或分类小标题，用于组织输入、复核及签核记录。
      - start: 41
        end: 48
        checkpoint: IGNORE
        reason: 记录当前缺少的执行工件或其 Unrun 状态，适用于所有检查点，关闭条件见规格 OPEN-VERIFY-01。
      - start: 50
        end: 50
        checkpoint: IGNORE
        reason: 报告标题或分类小标题，用于组织输入、复核及签核记录。
      - start: 52
        end: 52
        checkpoint: IGNORE
        reason: 记录上游验收范围、签名适用边界、已有失败和其诊断限制。
      - start: 54
        end: 54
        checkpoint: IGNORE
        reason: 源文件索引标记或出处表，用于文档引用、SHA-256 及位置定位。
      - start: 56
        end: 56
        checkpoint: IGNORE
        reason: 源文件索引标记或出处表，用于文档引用、SHA-256 及位置定位。
      - start: 58
        end: 58
        checkpoint: IGNORE
        reason: 源文件索引标记或出处表，用于文档引用、SHA-256 及位置定位。
      - start: 60
        end: 63
        checkpoint: IGNORE
        reason: 源文件索引标记或出处表，用于文档引用、SHA-256 及位置定位。
      - start: 65
        end: 65
        checkpoint: IGNORE
        reason: 源文件索引标记或出处表，用于文档引用、SHA-256 及位置定位。
      - start: 67
        end: 67
        checkpoint: IGNORE
        reason: 接收工具的版本、配置及输入摘要元数据。
      - start: 69
        end: 69
        checkpoint: IGNORE
        reason: 工具自动验收的结构与证据状态，记录签核范围和 Unrun。
      - start: 71
        end: 71
        checkpoint: IGNORE
        reason: 报告标题或分类小标题，用于组织输入、复核及签核记录。
      - start: 73
        end: 73
        checkpoint: IGNORE
        reason: 工具自动验收的结构与证据状态，记录签核范围和 Unrun。
      - start: 75
        end: 79
        checkpoint: IGNORE
        reason: 工具自动验收的结构与证据状态，记录签核范围和 Unrun。
      - start: 81
        end: 81
        checkpoint: IGNORE
        reason: 工具自动验收的结构与证据状态，记录签核范围和 Unrun。
```
