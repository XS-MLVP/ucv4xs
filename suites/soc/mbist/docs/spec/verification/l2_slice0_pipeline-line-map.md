
# l2_slice0_pipeline 来源逐行映射

## 范围与版本

以 `ut_project/results/input_inventory.json` 登记的三份不可变文本资料为准，按原件物理行号逐条审阅非空行。来源身份由 `INPUT-PROVENANCE.json` 与盘点摘要绑定。原始 RTL 的 SHA-256 为 `bee598806e028be9fde6fb8749e6d8173b1d7c7c518a840eb853bcf8a5e37cbd`。接收的 RTL2Spec 源码复核属于同源实现证据，补充边界文档属于当前基线结构旁证。三者均不能独立确定产品命令许可、接受、提交、消费和复位协议。

| 原始资料 | 物理行总数 | 非空行 | 检查点归属行 | IGNORE 行 |
| --- | ---: | ---: | ---: | ---: |
| L2Slice_design_document_zh.md | 516 | 361 | 259 | 102 |
| L2Slice_document_quality_review.md | 93 | 67 | 13 | 54 |
| l2-slice0-mbist-boundary.md | 25 | 21 | 11 | 10 |
| 合计 | 634 | 449 | 283 | 166 |

## 多语义行的代表关系

机器块每行记录一个代表检查点。以下联结保存同一物理行所包含的其他语义和残余，供后续场景细化逐项承接。行号均为原始资料的物理行。

| 资料及行号 | 代表关系与附加检查点 |
| --- | --- |
| 设计 10、14–21、25–31、39、45、49–53、59–64、70–73、77、81–92 | CK-SELECT 对命令活动、资格、历史和固定选路；CK-PAYLOAD 对公共载荷与裁剪/容量；CK-ACK 对独立请求及组合 ACK，无反压；CK-RETURN 对沿前选路与读字保持；CK-RESET 对异步清零与恢复；CK-COVER-WAIT 对可比较的等待和空选。生产者、对端接受和消费的限制分别落在 OPEN-CTRL-01、OPEN-ACK-01、OPEN-RETURN-01、OPEN-RESET-01、OPEN-X-01；执行取证见 OPEN-EXEC-01。 |
| 设计 97–113 | CK-SELECT 主映射。105 行的地址与常显载荷由 CK-PAYLOAD，独立请求由 CK-ACK，域外广播后读回空选由 CK-RETURN、CK-COVER-WAIT；107 行无 ACK 冻结由 CK-ACK 与 CK-PAYLOAD；109 行复位由 CK-RESET。 |
| 设计 115–131 | CK-PAYLOAD 主映射。119、123、129 行数组裁剪与资格对应 CK-SELECT；121 行双使能输出关联 CK-SELECT；127 行 ACK 无保护、复位及并发合法域分别关联 CK-ACK、CK-RESET、OPEN-CTRL-01。 |
| 设计 133–149 | CK-ACK 主映射。137 行资格与域外广播归 CK-SELECT，空选归 CK-RETURN；141 行目标提交、上游消费分别留 OPEN-ACK-01、OPEN-RETURN-01；143 行低 ACK 更新关联 CK-SELECT、CK-PAYLOAD；145 行复位关联 CK-RESET。 |
| 设计 151–167 | CK-RETURN 主映射；159、163 行非活动保持及域外广播活动空选归 CK-COVER-WAIT；当前活动与资格关联 CK-SELECT，ACK 独立关联 CK-ACK；163 行稳定复位条件关联 CK-RESET。 |
| 设计 169–185 | CK-RESET 主映射；读字采样独立性与恢复沿的旧路取值关联 CK-RETURN，ACK 屏蔽关联 CK-ACK，清零字段同时涉及 CK-SELECT 和 CK-PAYLOAD；同沿、在途、初值及四态继续 OPEN。 |
| 设计 191、195–197、203–206、222–227、233–237、245–248、263、267–275 | 六个检查点共同承担沿前输入历史、沿后逐字段比较、沿间实时 ACK／返回稳定和复位稳定窗；形式化属性仍为 Planned。236 行的两个等待分箱由 CK-COVER-WAIT 单独比较后记录；低 ACK 无公平性假设，无权声明目标等待上限。 |
| 设计 283–288、294–295 | 六个 OPEN 均由主设计规格的同名项承接。35 个端口的实际宽度与方向据附录 A 及 ports.csv 核实，文档中的 I/O Pass 与 Testplan Review 为历史静态状态。 |
| 设计 304–340、348–350、357、381、389–412 | 附录字段逐端口映射，数组、两地址、使能、掩码和数据跨 CK-SELECT/CK-PAYLOAD；所有请求和 ACK 跨 CK-ACK/CK-RESET；读字及两返回跨 CK-RETURN/CK-RESET；宽度表349行还涉及 CK-RETURN 的高位补零，证据391行兼含 CK-PAYLOAD、CK-RESET，411行覆盖各输出。端口缺少消费/提交信号，不能由本地输出补齐。 |
| 设计 427–442、446–514 | 原 FC、CK、CASE、COV 身份均保留。CASE-SELECT 的地址检查交 CK-PAYLOAD；CASE-PAYLOAD 的数组/资格和低 ACK 交 CK-SELECT、CK-ACK；CASE-ACK 的连续命令交 CK-SELECT、CK-PAYLOAD；CASE-RETURN 的等待分箱交 CK-COVER-WAIT；CASE-RESET 的读字/ACK 与其他字段分别协同 CK-RETURN、CK-ACK、CK-SELECT、CK-PAYLOAD。 |
| 质量 24–30、46–51、53 | 逐 P-* 行承接同名 CK；24行旧资格和广播，25行载荷兼数组选择，26行请求兼复位，27行沿前选择及 CK-COVER-WAIT，28行复位兼读回。30行全部六项检查、分箱门控和相位；46–51行六个 OPEN 同名保留；53行域外、未选 ACK、双使能和复位活动分别由 CK-SELECT、CK-ACK、CK-PAYLOAD、CK-RESET 承接。 |
| 边界 9–12、14–20 | 9–10行控制器绑零、Slice 0 结构连接关联 CK-SELECT（OPEN-CTRL-01）；11行 Directory 选路与 ACK 边界关联 CK-SELECT、CK-ACK；12行 DataStorage 路号、137 位补零、沿前采样及未证明消费关联 CK-SELECT、CK-RETURN；14–20行下游 ACK 的请求寄存来源、目标接受/写使能/可辨读回见证由 CK-ACK、CK-PAYLOAD、CK-RETURN 和 OPEN-ACK-01、OPEN-RETURN-01 承接，并保留 OPEN-RESET-01。 |

## 复核边界

原设计第372行的“清单 SHA-256”标签所列值实际与原始 RTL 摘要相同。质量复核第11–12行分别列清单摘要 `516c519b0b2b4e2507338e7fc5af2f6e0f2fb2243a65446cfbed0898d1532e76` 和 RTL 摘要；本轮沿用来源清单及盘点绑定，保留接收原件的历史标签。该标签差异不影响五项叶级候选行为及开放项的证据等级。

IGNORE 仅用于栏目、格式、文档身份/历史状态或重复的非功能计数记录，具体理由在条目中。静态元数据和结构映射仍在主设计规格来源章节使用。所有功能内容的映射仅提供后续检查方案的追溯关系。主设计规格仍保留五项 inferred 和六项 OPEN，所有检查及覆盖均待实际执行。

```yaml
kind: line_map
dut: l2_slice0_pipeline
sources:
  - path: inputs/rtl2spec/L2Slice_design_document_zh.md
    lines:
      - start: 2
        end: 2
        checkpoint: IGNORE
        reason: 文档名称、版本与摘要栏目标签，无独立字段或时序约束
      - start: 4
        end: 4
        checkpoint: IGNORE
        reason: 文档名称、版本与摘要栏目标签，无独立字段或时序约束
      - start: 6
        end: 6
        checkpoint: IGNORE
        reason: 文档名称、版本与摘要栏目标签，无独立字段或时序约束
      - start: 8
        end: 8
        checkpoint: IGNORE
        reason: 文档名称、版本与摘要栏目标签，无独立字段或时序约束
      - start: 10
        end: 10
        checkpoint: CK-SELECT
      - start: 12
        end: 12
        checkpoint: IGNORE
        reason: 输入栏目标签，具体生产者见随后各条
      - start: 14
        end: 14
        checkpoint: CK-SELECT
      - start: 15
        end: 15
        checkpoint: CK-ACK
      - start: 16
        end: 16
        checkpoint: CK-RESET
      - start: 18
        end: 18
        checkpoint: IGNORE
        reason: 输出栏目标签，具体字段见20–21行
      - start: 20
        end: 20
        checkpoint: CK-SELECT
      - start: 21
        end: 21
        checkpoint: CK-RETURN
      - start: 23
        end: 23
        checkpoint: IGNORE
        reason: 概念栏目标签
      - start: 25
        end: 26
        checkpoint: CK-SELECT
      - start: 28
        end: 28
        checkpoint: IGNORE
        reason: 延迟容量栏目标签
      - start: 30
        end: 30
        checkpoint: CK-RETURN
      - start: 31
        end: 31
        checkpoint: CK-PAYLOAD
      - start: 33
        end: 33
        checkpoint: IGNORE
        reason: 验证范围栏目标签
      - start: 35
        end: 35
        checkpoint: CK-SELECT
      - start: 37
        end: 37
        checkpoint: IGNORE
        reason: 开放项栏目标签
      - start: 39
        end: 39
        checkpoint: CK-SELECT
      - start: 41
        end: 41
        checkpoint: IGNORE
        reason: 设计概览与边界栏目标题，实际责任见45行
      - start: 43
        end: 43
        checkpoint: IGNORE
        reason: 设计概览与边界栏目标题，实际责任见45行
      - start: 45
        end: 45
        checkpoint: CK-SELECT
      - start: 47
        end: 47
        checkpoint: IGNORE
        reason: 事务模型栏目标签
      - start: 49
        end: 50
        checkpoint: CK-SELECT
      - start: 51
        end: 51
        checkpoint: CK-ACK
      - start: 52
        end: 52
        checkpoint: CK-RETURN
      - start: 53
        end: 53
        checkpoint: CK-RESET
      - start: 55
        end: 55
        checkpoint: IGNORE
        reason: 通路栏目标题、表头和分隔符
      - start: 57
        end: 58
        checkpoint: IGNORE
        reason: 通路栏目标题、表头和分隔符
      - start: 59
        end: 59
        checkpoint: CK-RESET
      - start: 60
        end: 60
        checkpoint: CK-ACK
      - start: 61
        end: 62
        checkpoint: CK-SELECT
      - start: 64
        end: 64
        checkpoint: CK-ACK
      - start: 66
        end: 66
        checkpoint: IGNORE
        reason: 资源栏目标题、表头和分隔符
      - start: 68
        end: 69
        checkpoint: IGNORE
        reason: 资源栏目标题、表头和分隔符
      - start: 70
        end: 70
        checkpoint: CK-ACK
      - start: 71
        end: 71
        checkpoint: CK-SELECT
      - start: 72
        end: 72
        checkpoint: CK-PAYLOAD
      - start: 73
        end: 73
        checkpoint: CK-RETURN
      - start: 75
        end: 75
        checkpoint: IGNORE
        reason: 时序状态栏目标题，具体规则见77行
      - start: 77
        end: 77
        checkpoint: CK-RETURN
      - start: 79
        end: 80
        checkpoint: IGNORE
        reason: Mermaid 围栏与布局语法
      - start: 81
        end: 81
        checkpoint: CK-SELECT
      - start: 82
        end: 83
        checkpoint: CK-PAYLOAD
      - start: 84
        end: 87
        checkpoint: CK-ACK
      - start: 88
        end: 92
        checkpoint: CK-RETURN
      - start: 93
        end: 93
        checkpoint: IGNORE
        reason: Mermaid 结束围栏
      - start: 95
        end: 95
        checkpoint: IGNORE
        reason: 功能行为的总栏目标签
      - start: 97
        end: 97
        checkpoint: CK-SELECT
      - start: 99
        end: 99
        checkpoint: CK-SELECT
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
        checkpoint: CK-PAYLOAD
      - start: 117
        end: 117
        checkpoint: CK-PAYLOAD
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
        checkpoint: CK-ACK
      - start: 135
        end: 135
        checkpoint: CK-ACK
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
        checkpoint: CK-RETURN
      - start: 153
        end: 153
        checkpoint: CK-RETURN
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
        checkpoint: CK-RESET
      - start: 171
        end: 171
        checkpoint: CK-RESET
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
        checkpoint: IGNORE
        reason: 验证计划与策略栏目标签
      - start: 189
        end: 189
        checkpoint: IGNORE
        reason: 验证计划与策略栏目标签
      - start: 191
        end: 191
        checkpoint: CK-RETURN
      - start: 193
        end: 193
        checkpoint: IGNORE
        reason: 优先级栏目标签
      - start: 195
        end: 195
        checkpoint: CK-SELECT
      - start: 196
        end: 196
        checkpoint: CK-COVER-WAIT
      - start: 197
        end: 197
        checkpoint: CK-ACK
      - start: 199
        end: 199
        checkpoint: IGNORE
        reason: 验证架构栏目标题、表头和分隔符
      - start: 201
        end: 202
        checkpoint: IGNORE
        reason: 验证架构栏目标题、表头和分隔符
      - start: 203
        end: 203
        checkpoint: CK-SELECT
      - start: 204
        end: 205
        checkpoint: CK-ACK
      - start: 206
        end: 206
        checkpoint: CK-RESET
      - start: 208
        end: 208
        checkpoint: IGNORE
        reason: 功能组标题及集合名称，具体行为见212–216
      - start: 210
        end: 210
        checkpoint: IGNORE
        reason: 功能组标题及集合名称，具体行为见212–216
      - start: 212
        end: 212
        checkpoint: CK-SELECT
      - start: 213
        end: 213
        checkpoint: CK-PAYLOAD
      - start: 214
        end: 214
        checkpoint: CK-ACK
      - start: 215
        end: 215
        checkpoint: CK-RETURN
      - start: 216
        end: 216
        checkpoint: CK-RESET
      - start: 218
        end: 218
        checkpoint: IGNORE
        reason: Testplan 栏目标题、表头和分隔符
      - start: 220
        end: 221
        checkpoint: IGNORE
        reason: Testplan 栏目标题、表头和分隔符
      - start: 222
        end: 222
        checkpoint: CK-SELECT
      - start: 223
        end: 223
        checkpoint: CK-PAYLOAD
      - start: 224
        end: 224
        checkpoint: CK-ACK
      - start: 225
        end: 225
        checkpoint: CK-RETURN
      - start: 226
        end: 226
        checkpoint: CK-RESET
      - start: 227
        end: 227
        checkpoint: CK-COVER-WAIT
      - start: 229
        end: 229
        checkpoint: IGNORE
        reason: 覆盖汇总标题、表头和分隔符
      - start: 231
        end: 232
        checkpoint: IGNORE
        reason: 覆盖汇总标题、表头和分隔符
      - start: 233
        end: 233
        checkpoint: CK-SELECT
      - start: 234
        end: 234
        checkpoint: CK-PAYLOAD
      - start: 235
        end: 235
        checkpoint: CK-ACK
      - start: 236
        end: 236
        checkpoint: CK-RETURN
      - start: 237
        end: 237
        checkpoint: CK-RESET
      - start: 239
        end: 239
        checkpoint: IGNORE
        reason: 属性契约栏目标题、表头和分隔符
      - start: 241
        end: 241
        checkpoint: IGNORE
        reason: 属性契约栏目标题、表头和分隔符
      - start: 243
        end: 244
        checkpoint: IGNORE
        reason: 属性契约栏目标题、表头和分隔符
      - start: 245
        end: 246
        checkpoint: CK-RESET
      - start: 247
        end: 248
        checkpoint: CK-ACK
      - start: 250
        end: 250
        checkpoint: IGNORE
        reason: 属性状态栏目标题、表头和分隔符
      - start: 252
        end: 253
        checkpoint: IGNORE
        reason: 属性状态栏目标题、表头和分隔符
      - start: 254
        end: 254
        checkpoint: CK-SELECT
      - start: 255
        end: 255
        checkpoint: CK-PAYLOAD
      - start: 256
        end: 256
        checkpoint: CK-ACK
      - start: 257
        end: 257
        checkpoint: CK-RETURN
      - start: 258
        end: 258
        checkpoint: CK-RESET
      - start: 259
        end: 259
        checkpoint: CK-COVER-WAIT
      - start: 261
        end: 261
        checkpoint: CK-RESET
      - start: 263
        end: 263
        checkpoint: CK-RESET
      - start: 265
        end: 265
        checkpoint: IGNORE
        reason: Assert 分类标题，实际属性见267–271
      - start: 267
        end: 267
        checkpoint: CK-SELECT
      - start: 268
        end: 268
        checkpoint: CK-PAYLOAD
      - start: 269
        end: 269
        checkpoint: CK-ACK
      - start: 270
        end: 270
        checkpoint: CK-RETURN
      - start: 271
        end: 271
        checkpoint: CK-RESET
      - start: 273
        end: 273
        checkpoint: CK-COVER-WAIT
      - start: 275
        end: 275
        checkpoint: CK-COVER-WAIT
      - start: 277
        end: 277
        checkpoint: IGNORE
        reason: 签核与开放项栏目标题、表头和分隔符
      - start: 279
        end: 279
        checkpoint: IGNORE
        reason: 签核与开放项栏目标题、表头和分隔符
      - start: 281
        end: 282
        checkpoint: IGNORE
        reason: 签核与开放项栏目标题、表头和分隔符
      - start: 283
        end: 283
        checkpoint: CK-SELECT
      - start: 284
        end: 284
        checkpoint: CK-ACK
      - start: 285
        end: 285
        checkpoint: CK-RETURN
      - start: 286
        end: 287
        checkpoint: CK-RESET
      - start: 288
        end: 288
        checkpoint: CK-SELECT
      - start: 290
        end: 290
        checkpoint: IGNORE
        reason: 签核状态栏目标题、表头和分隔符
      - start: 292
        end: 293
        checkpoint: IGNORE
        reason: 签核状态栏目标题、表头和分隔符
      - start: 294
        end: 294
        checkpoint: CK-SELECT
      - start: 295
        end: 295
        checkpoint: CK-SELECT
      - start: 296
        end: 298
        checkpoint: IGNORE
        reason: 历史执行状态与草案文档状态，未声明新增行为；OPEN-EXEC-01 保留
      - start: 300
        end: 300
        checkpoint: IGNORE
        reason: I/O 附录标题、表头和分隔符
      - start: 302
        end: 303
        checkpoint: IGNORE
        reason: I/O 附录标题、表头和分隔符
      - start: 304
        end: 305
        checkpoint: CK-RESET
      - start: 306
        end: 307
        checkpoint: CK-SELECT
      - start: 308
        end: 309
        checkpoint: CK-ACK
      - start: 310
        end: 310
        checkpoint: CK-SELECT
      - start: 311
        end: 313
        checkpoint: CK-PAYLOAD
      - start: 314
        end: 314
        checkpoint: CK-SELECT
      - start: 315
        end: 315
        checkpoint: CK-PAYLOAD
      - start: 316
        end: 316
        checkpoint: CK-RETURN
      - start: 317
        end: 318
        checkpoint: CK-SELECT
      - start: 319
        end: 320
        checkpoint: CK-ACK
      - start: 321
        end: 321
        checkpoint: CK-SELECT
      - start: 322
        end: 324
        checkpoint: CK-PAYLOAD
      - start: 325
        end: 325
        checkpoint: CK-SELECT
      - start: 326
        end: 326
        checkpoint: CK-PAYLOAD
      - start: 327
        end: 327
        checkpoint: CK-RETURN
      - start: 328
        end: 329
        checkpoint: CK-SELECT
      - start: 330
        end: 331
        checkpoint: CK-ACK
      - start: 332
        end: 332
        checkpoint: CK-SELECT
      - start: 333
        end: 335
        checkpoint: CK-PAYLOAD
      - start: 336
        end: 336
        checkpoint: CK-SELECT
      - start: 337
        end: 337
        checkpoint: CK-PAYLOAD
      - start: 338
        end: 338
        checkpoint: CK-RETURN
      - start: 340
        end: 340
        checkpoint: CK-ACK
      - start: 342
        end: 342
        checkpoint: IGNORE
        reason: 参数附录标题、表头和分隔符
      - start: 344
        end: 344
        checkpoint: IGNORE
        reason: 参数附录标题、表头和分隔符
      - start: 346
        end: 347
        checkpoint: IGNORE
        reason: 参数附录标题、表头和分隔符
      - start: 348
        end: 348
        checkpoint: CK-SELECT
      - start: 349
        end: 349
        checkpoint: CK-PAYLOAD
      - start: 350
        end: 350
        checkpoint: CK-RESET
      - start: 352
        end: 352
        checkpoint: IGNORE
        reason: 编码状态栏目标题、表头和分隔符
      - start: 354
        end: 355
        checkpoint: IGNORE
        reason: 编码状态栏目标题、表头和分隔符
      - start: 357
        end: 357
        checkpoint: CK-RESET
      - start: 359
        end: 359
        checkpoint: IGNORE
        reason: 文档控制、工具版本、基线身份与摘要字段；仅供来源核对
      - start: 361
        end: 361
        checkpoint: IGNORE
        reason: 文档控制、工具版本、基线身份与摘要字段；仅供来源核对
      - start: 363
        end: 374
        checkpoint: IGNORE
        reason: 文档控制、工具版本、基线身份与摘要字段；仅供来源核对
      - start: 376
        end: 377
        checkpoint: IGNORE
        reason: 范围表头与分隔符
      - start: 378
        end: 378
        checkpoint: CK-SELECT
      - start: 379
        end: 379
        checkpoint: IGNORE
        reason: 单文件闭包和相关 HDL 清单身份；职责与外部见证见45–53行
      - start: 380
        end: 380
        checkpoint: CK-SELECT
      - start: 381
        end: 381
        checkpoint: CK-SELECT
      - start: 383
        end: 383
        checkpoint: IGNORE
        reason: 基线、源映射元数据和证据表表头
      - start: 385
        end: 385
        checkpoint: IGNORE
        reason: 基线、源映射元数据和证据表表头
      - start: 387
        end: 388
        checkpoint: IGNORE
        reason: 基线、源映射元数据和证据表表头
      - start: 389
        end: 390
        checkpoint: CK-SELECT
      - start: 391
        end: 396
        checkpoint: CK-SELECT
      - start: 397
        end: 401
        checkpoint: CK-PAYLOAD
      - start: 402
        end: 405
        checkpoint: CK-ACK
      - start: 406
        end: 408
        checkpoint: CK-RETURN
      - start: 409
        end: 412
        checkpoint: CK-RESET
      - start: 413
        end: 415
        checkpoint: IGNORE
        reason: 工程上下文引用、版本变更历史与表头，既有要求由正文及开放项承接
      - start: 417
        end: 419
        checkpoint: IGNORE
        reason: 工程上下文引用、版本变更历史与表头，既有要求由正文及开放项承接
      - start: 421
        end: 421
        checkpoint: IGNORE
        reason: 追溯矩阵标题、表头和分隔符
      - start: 423
        end: 423
        checkpoint: IGNORE
        reason: 追溯矩阵标题、表头和分隔符
      - start: 425
        end: 426
        checkpoint: IGNORE
        reason: 追溯矩阵标题、表头和分隔符
      - start: 427
        end: 427
        checkpoint: CK-SELECT
      - start: 428
        end: 428
        checkpoint: CK-PAYLOAD
      - start: 429
        end: 429
        checkpoint: CK-ACK
      - start: 430
        end: 430
        checkpoint: CK-RETURN
      - start: 431
        end: 431
        checkpoint: CK-RESET
      - start: 433
        end: 433
        checkpoint: IGNORE
        reason: CK 追溯栏目标题、表头及分隔符
      - start: 435
        end: 436
        checkpoint: IGNORE
        reason: CK 追溯栏目标题、表头及分隔符
      - start: 437
        end: 437
        checkpoint: CK-SELECT
      - start: 438
        end: 438
        checkpoint: CK-PAYLOAD
      - start: 439
        end: 439
        checkpoint: CK-ACK
      - start: 440
        end: 440
        checkpoint: CK-RETURN
      - start: 441
        end: 441
        checkpoint: CK-RESET
      - start: 442
        end: 442
        checkpoint: CK-COVER-WAIT
      - start: 444
        end: 444
        checkpoint: IGNORE
        reason: 场景附录栏目标题
      - start: 446
        end: 446
        checkpoint: CK-SELECT
      - start: 448
        end: 450
        checkpoint: CK-SELECT
      - start: 452
        end: 452
        checkpoint: CK-SELECT
      - start: 454
        end: 456
        checkpoint: CK-SELECT
      - start: 458
        end: 458
        checkpoint: CK-SELECT
      - start: 460
        end: 460
        checkpoint: CK-PAYLOAD
      - start: 462
        end: 464
        checkpoint: CK-PAYLOAD
      - start: 466
        end: 466
        checkpoint: CK-PAYLOAD
      - start: 468
        end: 470
        checkpoint: CK-PAYLOAD
      - start: 472
        end: 472
        checkpoint: CK-PAYLOAD
      - start: 474
        end: 474
        checkpoint: CK-ACK
      - start: 476
        end: 478
        checkpoint: CK-ACK
      - start: 480
        end: 480
        checkpoint: CK-ACK
      - start: 482
        end: 484
        checkpoint: CK-ACK
      - start: 486
        end: 486
        checkpoint: CK-ACK
      - start: 488
        end: 488
        checkpoint: CK-RETURN
      - start: 490
        end: 492
        checkpoint: CK-RETURN
      - start: 494
        end: 494
        checkpoint: CK-RETURN
      - start: 496
        end: 498
        checkpoint: CK-RETURN
      - start: 500
        end: 500
        checkpoint: CK-RETURN
      - start: 502
        end: 502
        checkpoint: CK-RESET
      - start: 504
        end: 506
        checkpoint: CK-RESET
      - start: 508
        end: 508
        checkpoint: CK-RESET
      - start: 510
        end: 512
        checkpoint: CK-RESET
      - start: 514
        end: 514
        checkpoint: CK-RESET
      - start: 516
        end: 516
        checkpoint: IGNORE
        reason: RTL2Spec 机器元数据，记录来源身份而无新功能约束
  - path: inputs/rtl2spec/L2Slice_document_quality_review.md
    lines:
      - start: 2
        end: 2
        checkpoint: IGNORE
        reason: 质量复核输入身份、工具配置、签名及历史捕获流程记录；功能事实从24–30行及原 RTL 复核
      - start: 4
        end: 4
        checkpoint: IGNORE
        reason: 质量复核输入身份、工具配置、签名及历史捕获流程记录；功能事实从24–30行及原 RTL 复核
      - start: 6
        end: 16
        checkpoint: IGNORE
        reason: 质量复核输入身份、工具配置、签名及历史捕获流程记录；功能事实从24–30行及原 RTL 复核
      - start: 18
        end: 18
        checkpoint: IGNORE
        reason: 质量复核输入身份、工具配置、签名及历史捕获流程记录；功能事实从24–30行及原 RTL 复核
      - start: 20
        end: 20
        checkpoint: IGNORE
        reason: 源码复核栏目、表头与分隔符
      - start: 22
        end: 23
        checkpoint: IGNORE
        reason: 源码复核栏目、表头与分隔符
      - start: 24
        end: 24
        checkpoint: CK-SELECT
      - start: 25
        end: 25
        checkpoint: CK-PAYLOAD
      - start: 26
        end: 26
        checkpoint: CK-ACK
      - start: 27
        end: 27
        checkpoint: CK-RETURN
      - start: 28
        end: 28
        checkpoint: CK-RESET
      - start: 30
        end: 30
        checkpoint: CK-COVER-WAIT
      - start: 32
        end: 32
        checkpoint: IGNORE
        reason: 结构化事实计数与复核状态统计，非新行为要求；OPEN-EXEC-01 保留
      - start: 34
        end: 40
        checkpoint: IGNORE
        reason: 结构化事实计数与复核状态统计，非新行为要求；OPEN-EXEC-01 保留
      - start: 42
        end: 42
        checkpoint: IGNORE
        reason: OPEN 栏目标题、表头及分隔符
      - start: 44
        end: 45
        checkpoint: IGNORE
        reason: OPEN 栏目标题、表头及分隔符
      - start: 46
        end: 46
        checkpoint: CK-SELECT
      - start: 47
        end: 47
        checkpoint: CK-ACK
      - start: 48
        end: 48
        checkpoint: CK-RETURN
      - start: 49
        end: 50
        checkpoint: CK-RESET
      - start: 51
        end: 51
        checkpoint: CK-SELECT
      - start: 53
        end: 53
        checkpoint: CK-ACK
      - start: 55
        end: 55
        checkpoint: IGNORE
        reason: 未执行活动、文档验收范围和状态；OPEN-EXEC-01 及独立合同缺口持续跟踪
      - start: 57
        end: 65
        checkpoint: IGNORE
        reason: 未执行活动、文档验收范围和状态；OPEN-EXEC-01 及独立合同缺口持续跟踪
      - start: 67
        end: 67
        checkpoint: IGNORE
        reason: 未执行活动、文档验收范围和状态；OPEN-EXEC-01 及独立合同缺口持续跟踪
      - start: 69
        end: 69
        checkpoint: IGNORE
        reason: 未执行活动、文档验收范围和状态；OPEN-EXEC-01 及独立合同缺口持续跟踪
      - start: 71
        end: 71
        checkpoint: IGNORE
        reason: 相关源清单标记、机器元数据、自动文档验收结果；非独立行为依据或运行证据
      - start: 73
        end: 73
        checkpoint: IGNORE
        reason: 相关源清单标记、机器元数据、自动文档验收结果；非独立行为依据或运行证据
      - start: 75
        end: 75
        checkpoint: IGNORE
        reason: 相关源清单标记、机器元数据、自动文档验收结果；非独立行为依据或运行证据
      - start: 77
        end: 77
        checkpoint: IGNORE
        reason: 相关源清单标记、机器元数据、自动文档验收结果；非独立行为依据或运行证据
      - start: 79
        end: 79
        checkpoint: IGNORE
        reason: 相关源清单标记、机器元数据、自动文档验收结果；非独立行为依据或运行证据
      - start: 81
        end: 81
        checkpoint: IGNORE
        reason: 相关源清单标记、机器元数据、自动文档验收结果；非独立行为依据或运行证据
      - start: 83
        end: 83
        checkpoint: IGNORE
        reason: 相关源清单标记、机器元数据、自动文档验收结果；非独立行为依据或运行证据
      - start: 85
        end: 85
        checkpoint: IGNORE
        reason: 相关源清单标记、机器元数据、自动文档验收结果；非独立行为依据或运行证据
      - start: 87
        end: 91
        checkpoint: IGNORE
        reason: 相关源清单标记、机器元数据、自动文档验收结果；非独立行为依据或运行证据
      - start: 93
        end: 93
        checkpoint: IGNORE
        reason: 相关源清单标记、机器元数据、自动文档验收结果；非独立行为依据或运行证据
  - path: inputs/docs/l2-slice0-mbist-boundary.md
    lines:
      - start: 1
        end: 1
        checkpoint: IGNORE
        reason: 文档标题、唯一实例及基线适用性与结构旁证性质，作为来源范围说明
      - start: 3
        end: 5
        checkpoint: IGNORE
        reason: 文档标题、唯一实例及基线适用性与结构旁证性质，作为来源范围说明
      - start: 7
        end: 8
        checkpoint: IGNORE
        reason: 边界表头及分隔符
      - start: 9
        end: 10
        checkpoint: CK-SELECT
      - start: 11
        end: 11
        checkpoint: CK-SELECT
      - start: 12
        end: 12
        checkpoint: CK-RETURN
      - start: 14
        end: 20
        checkpoint: CK-ACK
      - start: 22
        end: 25
        checkpoint: IGNORE
        reason: 原始 RTL 与父级结构文件摘要，供版本核对
```
