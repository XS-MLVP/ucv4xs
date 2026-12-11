
# decoupled2_l_credit 来源逐行索引

[设计主规格的「来源逐行处置」](../design/decoupled2_l_credit.md#来源逐行处置)记录同一物理行涉及多个条款时的代表关系、其他检查点、开放义务与承接。这里按本次输入盘点的两个原件记录每行的代表检查点。关联表示计划，运行和独立判据的状态沿用设计主规格。

```yaml
kind: line_map
dut: decoupled2_l_credit
sources:
  - path: inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md
    lines:
      - start: 2
        end: 6
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 8
        end: 8
        checkpoint: IGNORE
        reason: 只标示相邻段落用途，行为由随后的条款行关联。
      - start: 10
        end: 10
        checkpoint: CK-POOL
      - start: 12
        end: 12
        checkpoint: IGNORE
        reason: 只标示相邻段落用途，行为由随后的条款行关联。
      - start: 14
        end: 14
        checkpoint: CK-FLIT
      - start: 15
        end: 15
        checkpoint: CK-POOL
      - start: 16
        end: 16
        checkpoint: CK-RESET
      - start: 18
        end: 18
        checkpoint: IGNORE
        reason: 只标示相邻段落用途，行为由随后的条款行关联。
      - start: 20
        end: 20
        checkpoint: CK-READY
      - start: 21
        end: 21
        checkpoint: CK-OPEN-PARENT
      - start: 23
        end: 23
        checkpoint: IGNORE
        reason: 只标示相邻段落用途，行为由随后的条款行关联。
      - start: 25
        end: 25
        checkpoint: CK-POOL
      - start: 26
        end: 26
        checkpoint: CK-OPEN-PARENT
      - start: 28
        end: 28
        checkpoint: IGNORE
        reason: 只标示相邻段落用途，行为由随后的条款行关联。
      - start: 30
        end: 30
        checkpoint: CK-READY
      - start: 31
        end: 31
        checkpoint: CK-POOL
      - start: 33
        end: 33
        checkpoint: IGNORE
        reason: 只标示相邻段落用途，行为由随后的条款行关联。
      - start: 35
        end: 35
        checkpoint: CK-OPEN-EXEC
      - start: 37
        end: 37
        checkpoint: IGNORE
        reason: 只标示相邻段落用途，行为由随后的条款行关联。
      - start: 39
        end: 39
        checkpoint: CK-OPEN-PROTOCOL
      - start: 41
        end: 43
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 45
        end: 45
        checkpoint: CK-OPEN-PARENT
      - start: 47
        end: 47
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 49
        end: 49
        checkpoint: CK-OPEN-PARENT
      - start: 50
        end: 50
        checkpoint: CK-READY
      - start: 51
        end: 51
        checkpoint: CK-FLIT-EMPTY
      - start: 52
        end: 52
        checkpoint: CK-OPEN-PARENT
      - start: 53
        end: 53
        checkpoint: CK-RESET
      - start: 55
        end: 58
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 59
        end: 59
        checkpoint: CK-READY
      - start: 60
        end: 60
        checkpoint: CK-FLIT
      - start: 61
        end: 61
        checkpoint: CK-POOL
      - start: 62
        end: 62
        checkpoint: CK-RESET
      - start: 64
        end: 64
        checkpoint: CK-READY
      - start: 66
        end: 69
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 70
        end: 70
        checkpoint: CK-POOL
      - start: 71
        end: 71
        checkpoint: CK-FLIT-EMPTY
      - start: 72
        end: 72
        checkpoint: CK-COVER-WAIT
      - start: 74
        end: 76
        checkpoint: CK-READY
      - start: 78
        end: 79
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 80
        end: 81
        checkpoint: CK-POOL
      - start: 82
        end: 82
        checkpoint: CK-READY
      - start: 83
        end: 83
        checkpoint: CK-FLIT-EMPTY
      - start: 85
        end: 85
        checkpoint: CK-COVER-WAIT
      - start: 87
        end: 88
        checkpoint: IGNORE
        reason: 图表代码围栏，仅有格式意义。
      - start: 89
        end: 91
        checkpoint: CK-OPEN-PARENT
      - start: 92
        end: 92
        checkpoint: CK-READY
      - start: 93
        end: 93
        checkpoint: CK-POOL
      - start: 94
        end: 94
        checkpoint: CK-FLIT
      - start: 95
        end: 95
        checkpoint: CK-OPEN-PARENT
      - start: 96
        end: 96
        checkpoint: CK-FLIT
      - start: 97
        end: 97
        checkpoint: CK-READY
      - start: 98
        end: 98
        checkpoint: CK-READY
      - start: 99
        end: 102
        checkpoint: CK-POOL
      - start: 103
        end: 103
        checkpoint: CK-FLIT
      - start: 104
        end: 104
        checkpoint: CK-OPEN-PARENT
      - start: 105
        end: 105
        checkpoint: IGNORE
        reason: 图表代码围栏，仅有格式意义。
      - start: 107
        end: 107
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 109
        end: 117
        checkpoint: CK-READY
      - start: 119
        end: 119
        checkpoint: CK-COVER-WAIT
      - start: 121
        end: 121
        checkpoint: CK-READY
      - start: 123
        end: 123
        checkpoint: IGNORE
        reason: 文档来源、静态版本或生成配置身份，供绑定追溯。
      - start: 125
        end: 133
        checkpoint: CK-POOL
      - start: 135
        end: 135
        checkpoint: CK-POOL-WRAP
      - start: 137
        end: 137
        checkpoint: CK-POOL
      - start: 139
        end: 139
        checkpoint: IGNORE
        reason: 文档来源、静态版本或生成配置身份，供绑定追溯。
      - start: 141
        end: 149
        checkpoint: CK-FLIT
      - start: 151
        end: 151
        checkpoint: CK-FLIT-EMPTY
      - start: 153
        end: 153
        checkpoint: CK-FLIT
      - start: 155
        end: 155
        checkpoint: IGNORE
        reason: 文档来源、静态版本或生成配置身份，供绑定追溯。
      - start: 157
        end: 165
        checkpoint: CK-RESET
      - start: 167
        end: 167
        checkpoint: CK-RESET-RECOVER
      - start: 169
        end: 169
        checkpoint: CK-OPEN-RESET
      - start: 171
        end: 171
        checkpoint: IGNORE
        reason: 文档来源、静态版本或生成配置身份，供绑定追溯。
      - start: 173
        end: 175
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 177
        end: 177
        checkpoint: CK-OPEN-PROTOCOL
      - start: 179
        end: 179
        checkpoint: IGNORE
        reason: 只标示相邻段落用途，行为由随后的条款行关联。
      - start: 181
        end: 181
        checkpoint: CK-FLIT
      - start: 182
        end: 182
        checkpoint: CK-POOL-WRAP
      - start: 183
        end: 183
        checkpoint: CK-OPEN-PARENT
      - start: 185
        end: 188
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 189
        end: 189
        checkpoint: CK-OPEN-PROTOCOL
      - start: 190
        end: 190
        checkpoint: CK-READY
      - start: 191
        end: 191
        checkpoint: CK-FLIT
      - start: 192
        end: 192
        checkpoint: CK-OPEN-EXEC
      - start: 193
        end: 193
        checkpoint: CK-OPEN-EXEC
      - start: 195
        end: 195
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 197
        end: 197
        checkpoint: IGNORE
        reason: 生成器索引、工件识别或段界标记，供文档工具使用。
      - start: 199
        end: 199
        checkpoint: CK-COVER-WAIT
      - start: 200
        end: 200
        checkpoint: CK-POOL
      - start: 201
        end: 201
        checkpoint: CK-FLIT
      - start: 202
        end: 202
        checkpoint: CK-RESET
      - start: 204
        end: 207
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 208
        end: 208
        checkpoint: CK-READY
      - start: 209
        end: 209
        checkpoint: CK-POOL
      - start: 210
        end: 210
        checkpoint: CK-FLIT
      - start: 211
        end: 211
        checkpoint: CK-RESET
      - start: 212
        end: 212
        checkpoint: CK-POOL-WRAP
      - start: 213
        end: 213
        checkpoint: CK-COVER-WAIT
      - start: 215
        end: 218
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 219
        end: 219
        checkpoint: CK-READY
      - start: 220
        end: 220
        checkpoint: CK-POOL
      - start: 221
        end: 221
        checkpoint: CK-FLIT-QUIET
      - start: 222
        end: 222
        checkpoint: CK-RESET-RECOVER
      - start: 223
        end: 223
        checkpoint: CK-POOL-WRAP
      - start: 224
        end: 224
        checkpoint: CK-COVER-WAIT
      - start: 226
        end: 231
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 232
        end: 232
        checkpoint: CK-RESET
      - start: 233
        end: 233
        checkpoint: CK-OPEN-RESET
      - start: 234
        end: 234
        checkpoint: CK-OPEN-PARENT
      - start: 235
        end: 235
        checkpoint: CK-OPEN-PROTOCOL
      - start: 237
        end: 240
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 241
        end: 241
        checkpoint: CK-READY
      - start: 242
        end: 242
        checkpoint: CK-POOL
      - start: 243
        end: 243
        checkpoint: CK-FLIT-EMPTY
      - start: 244
        end: 244
        checkpoint: CK-RESET
      - start: 245
        end: 245
        checkpoint: CK-COVER-WAIT
      - start: 247
        end: 247
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 249
        end: 249
        checkpoint: CK-OPEN-PROTOCOL
      - start: 251
        end: 251
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 253
        end: 253
        checkpoint: CK-READY
      - start: 255
        end: 255
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 257
        end: 257
        checkpoint: CK-COVER-WAIT
      - start: 259
        end: 264
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 265
        end: 265
        checkpoint: CK-OPEN-PROTOCOL
      - start: 266
        end: 266
        checkpoint: CK-OPEN-PARENT
      - start: 267
        end: 267
        checkpoint: CK-OPEN-RESET
      - start: 268
        end: 268
        checkpoint: CK-OPEN-EXEC
      - start: 270
        end: 273
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 274
        end: 274
        checkpoint: CK-FLIT
      - start: 275
        end: 275
        checkpoint: CK-OPEN-PROTOCOL
      - start: 276
        end: 277
        checkpoint: CK-OPEN-EXEC
      - start: 278
        end: 278
        checkpoint: IGNORE
        reason: 文档来源、静态版本或生成配置身份，供绑定追溯。
      - start: 280
        end: 280
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 282
        end: 283
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 284
        end: 285
        checkpoint: CK-RESET
      - start: 286
        end: 287
        checkpoint: CK-READY
      - start: 288
        end: 316
        checkpoint: CK-FLIT
      - start: 317
        end: 317
        checkpoint: CK-RESET-RECOVER
      - start: 318
        end: 319
        checkpoint: CK-FLIT
      - start: 320
        end: 320
        checkpoint: CK-POOL
      - start: 321
        end: 321
        checkpoint: CK-READY
      - start: 323
        end: 323
        checkpoint: CK-FLIT
      - start: 325
        end: 330
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 331
        end: 331
        checkpoint: CK-POOL
      - start: 332
        end: 332
        checkpoint: CK-OPEN-RESET
      - start: 334
        end: 337
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 338
        end: 338
        checkpoint: CK-READY
      - start: 339
        end: 339
        checkpoint: CK-FLIT-EMPTY
      - start: 341
        end: 346
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 347
        end: 356
        checkpoint: IGNORE
        reason: 文档来源、静态版本或生成配置身份，供绑定追溯。
      - start: 358
        end: 359
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 360
        end: 360
        checkpoint: CK-OPEN-PARENT
      - start: 361
        end: 361
        checkpoint: CK-OPEN-PARENT
      - start: 362
        end: 362
        checkpoint: CK-OPEN-EXEC
      - start: 363
        end: 363
        checkpoint: CK-OPEN-RESET
      - start: 365
        end: 368
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 369
        end: 369
        checkpoint: CK-FLIT
      - start: 370
        end: 370
        checkpoint: CK-READY
      - start: 371
        end: 371
        checkpoint: CK-POOL
      - start: 372
        end: 372
        checkpoint: CK-FLIT-EMPTY
      - start: 373
        end: 373
        checkpoint: CK-RESET
      - start: 374
        end: 374
        checkpoint: CK-FLIT
      - start: 375
        end: 375
        checkpoint: CK-FLIT
      - start: 376
        end: 376
        checkpoint: CK-OPEN-RESET
      - start: 377
        end: 377
        checkpoint: IGNORE
        reason: 文档来源、静态版本或生成配置身份，供绑定追溯。
      - start: 378
        end: 378
        checkpoint: CK-OPEN-PARENT
      - start: 379
        end: 379
        checkpoint: CK-OPEN-EXEC
      - start: 381
        end: 382
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 383
        end: 385
        checkpoint: IGNORE
        reason: 文档编辑历史而非新增行为条款，当期语义见正文的相应检查点。
      - start: 387
        end: 392
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 393
        end: 393
        checkpoint: CK-READY
      - start: 394
        end: 394
        checkpoint: CK-POOL
      - start: 395
        end: 395
        checkpoint: CK-FLIT
      - start: 396
        end: 396
        checkpoint: CK-RESET
      - start: 398
        end: 401
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 402
        end: 402
        checkpoint: CK-READY
      - start: 403
        end: 403
        checkpoint: CK-POOL
      - start: 404
        end: 404
        checkpoint: CK-FLIT
      - start: 405
        end: 405
        checkpoint: CK-RESET
      - start: 406
        end: 406
        checkpoint: CK-POOL-WRAP
      - start: 407
        end: 407
        checkpoint: CK-COVER-WAIT
      - start: 409
        end: 409
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 411
        end: 411
        checkpoint: CK-COVER-WAIT
      - start: 413
        end: 414
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 415
        end: 415
        checkpoint: CK-COVER-WAIT
      - start: 417
        end: 417
        checkpoint: CK-READY
      - start: 419
        end: 419
        checkpoint: CK-COVER-WAIT
      - start: 420
        end: 420
        checkpoint: CK-READY
      - start: 421
        end: 421
        checkpoint: CK-READY
      - start: 423
        end: 423
        checkpoint: CK-COVER-WAIT
      - start: 425
        end: 425
        checkpoint: CK-POOL
      - start: 427
        end: 428
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 429
        end: 429
        checkpoint: CK-POOL
      - start: 431
        end: 431
        checkpoint: CK-OPEN-PROTOCOL
      - start: 433
        end: 433
        checkpoint: CK-POOL
      - start: 434
        end: 434
        checkpoint: CK-POOL
      - start: 435
        end: 435
        checkpoint: CK-POOL
      - start: 437
        end: 437
        checkpoint: CK-POOL
      - start: 439
        end: 439
        checkpoint: CK-FLIT
      - start: 441
        end: 442
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 443
        end: 443
        checkpoint: CK-FLIT
      - start: 445
        end: 445
        checkpoint: CK-OPEN-PROTOCOL
      - start: 447
        end: 447
        checkpoint: CK-FLIT
      - start: 448
        end: 448
        checkpoint: CK-FLIT-EMPTY
      - start: 449
        end: 449
        checkpoint: CK-FLIT
      - start: 451
        end: 451
        checkpoint: CK-FLIT
      - start: 453
        end: 453
        checkpoint: CK-RESET
      - start: 455
        end: 456
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 457
        end: 457
        checkpoint: CK-RESET
      - start: 459
        end: 459
        checkpoint: CK-RESET
      - start: 461
        end: 461
        checkpoint: CK-RESET
      - start: 462
        end: 462
        checkpoint: CK-RESET-RECOVER
      - start: 463
        end: 463
        checkpoint: CK-RESET-RECOVER
      - start: 465
        end: 465
        checkpoint: CK-OPEN-PARENT
      - start: 467
        end: 467
        checkpoint: CK-POOL-WRAP
      - start: 469
        end: 470
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 471
        end: 471
        checkpoint: CK-POOL-WRAP
      - start: 473
        end: 473
        checkpoint: CK-POOL-WRAP
      - start: 475
        end: 477
        checkpoint: CK-POOL-WRAP
      - start: 479
        end: 479
        checkpoint: CK-POOL-WRAP
      - start: 481
        end: 481
        checkpoint: IGNORE
        reason: 生成器索引、工件识别或段界标记，供文档工具使用。
  - path: inputs/rtl2spec/Decoupled2LCredit_document_quality_review.md
    lines:
      - start: 2
        end: 4
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 6
        end: 9
        checkpoint: IGNORE
        reason: 文档来源、静态版本或生成配置身份，供绑定追溯。
      - start: 11
        end: 11
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 13
        end: 13
        checkpoint: CK-OPEN-EXEC
      - start: 14
        end: 14
        checkpoint: CK-READY
      - start: 15
        end: 15
        checkpoint: CK-POOL
      - start: 16
        end: 16
        checkpoint: CK-FLIT
      - start: 17
        end: 17
        checkpoint: CK-RESET
      - start: 19
        end: 22
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 23
        end: 25
        checkpoint: IGNORE
        reason: 文档来源、静态版本或生成配置身份，供绑定追溯。
      - start: 26
        end: 26
        checkpoint: CK-OPEN-PROTOCOL
      - start: 28
        end: 31
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 32
        end: 32
        checkpoint: CK-OPEN-PROTOCOL
      - start: 33
        end: 33
        checkpoint: CK-OPEN-PARENT
      - start: 34
        end: 34
        checkpoint: CK-OPEN-RESET
      - start: 35
        end: 35
        checkpoint: CK-OPEN-EXEC
      - start: 37
        end: 40
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 41
        end: 47
        checkpoint: CK-OPEN-EXEC
      - start: 49
        end: 49
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 51
        end: 51
        checkpoint: CK-OPEN-EXEC
      - start: 53
        end: 53
        checkpoint: IGNORE
        reason: 生成器索引、工件识别或段界标记，供文档工具使用。
      - start: 55
        end: 55
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 57
        end: 57
        checkpoint: CK-OPEN-PARENT
      - start: 59
        end: 63
        checkpoint: IGNORE
        reason: 生成器索引、工件识别或段界标记，供文档工具使用。
      - start: 65
        end: 65
        checkpoint: IGNORE
        reason: 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。
      - start: 67
        end: 67
        checkpoint: CK-OPEN-EXEC
      - start: 69
        end: 70
        checkpoint: IGNORE
        reason: 表头与排版分隔线，表中各数据行单独处置。
      - start: 71
        end: 71
        checkpoint: CK-FLIT
      - start: 72
        end: 72
        checkpoint: CK-OPEN-EXEC
      - start: 73
        end: 73
        checkpoint: CK-OPEN-EXEC
      - start: 75
        end: 75
        checkpoint: IGNORE
        reason: 生成器索引、工件识别或段界标记，供文档工具使用。
```
