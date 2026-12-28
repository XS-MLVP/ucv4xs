
# ExuBlock 来源逐行映射

## 关联与残余

本映射覆盖 `ut_project/results/input_inventory.json` 中 9 份 Markdown 原文的非空物理行，按不超过 100 行的连续区间处置。`ExuBlock/vset-investigation.md` 只是调查线索，关联检查点不代表确认设计；`ExuBlock/chisel.md`、编码文件和草稿规格不能替代独立合同。未形成检查点承诺的编码、内部状态与外部模块内容以 `IGNORE` 记录原因，不代表已经验证。

```yaml
kind: line_map
dut: ExuBlock
sources:
  - path: ExuBlock/README.md
    lines:
      - start: 1
        end: 4
        checkpoint: IGNORE
        reason: 仅给出 DUT/基线名称和任务框架，不含可直接比较的功能语义
  - path: ExuBlock/design.md
    lines:
      - start: 1
        end: 30
        checkpoint: IGNORE
        reason: 草稿状态、切点身份和来源元数据；接口与行为正文明确为 TODO，没有新增功能承诺
  - path: ExuBlock/verification.md
    lines:
      - start: 1
        end: 21
        checkpoint: IGNORE
        reason: 明示验证尚未实现且为失败骨架，不含独立预期或已实现检查
  - path: ExuBlock/chisel.md
    lines:
      - start: 1
        end: 31
        checkpoint: IGNORE
        reason: 源位置、导入、模块构造和性能打印，不定义外部可判定功能
      - start: 32
        end: 46
        checkpoint: CK-FLUSH
        reason: 描述 flush、共享接口和输入/输出通道的顶层连接
      - start: 47
        end: 51
        checkpoint: IGNORE
        reason: 性能计数和注释，不是 DUT 功能合同
      - start: 52
        end: 57
        checkpoint: CK-BJU
        reason: 描述 BJU 到前端 resolve 的连接关系
      - start: 58
        end: 76
        checkpoint: CK-CROSS
        reason: 描述 I2F/F2I 唤醒与跨区连接
      - start: 77
        end: 85
        checkpoint: CK-I2F
        reason: 描述 I2F 数据输出、busyTable 和 CSR 指令地址类型的连接
      - start: 86
        end: 96
        checkpoint: IGNORE
        reason: 性能统计、critical error 生成和注释，不是当前功能检查判据
      - start: 97
        end: 113
        checkpoint: CK-CROSS
        reason: ExuBlockIO 顶层接口声明，定义跨区/共享控制字段的可见性
      - start: 114
        end: 117
        checkpoint: CK-VSET-LEGAL
        reason: 声明向量 vtype、vlIsZero 和 vlIsVlmax 输出接口
      - start: 118
        end: 119
        checkpoint: IGNORE
        reason: 代码围栏结束和空行，不含约束
  - path: ExuBlock/FuType.scala.md
    lines:
      - start: 1
        end: 18
        checkpoint: IGNORE
        reason: 源版本、包导入和枚举工具声明，不含 DUT 行为
      - start: 19
        end: 60
        checkpoint: IGNORE
        reason: 功能单元名称枚举；当前检查点按具体操作码和端口定义，不从此枚举推导正确性
      - start: 61
        end: 108
        checkpoint: IGNORE
        reason: 调度/队列分布辅助定义，属于配置组织信息，不是 ExuBlock 可观察承诺
      - start: 109
        end: 184
        checkpoint: IGNORE
        reason: FuType 分类谓词和集合定义，只提供内部分类线索，不能替代独立操作语义
      - start: 185
        end: 211
        checkpoint: IGNORE
        reason: 功能名称映射表和代码围栏，不新增可判定行为
  - path: ExuBlock/Opcode.scala.md
    lines:
      - start: 1
        end: 91
        checkpoint: IGNORE
        reason: 源版本、导入、Opcode 容器和 trait 连接代码，不含独立功能预期
      - start: 92
        end: 191
        checkpoint: CK-ALU-BASIC
        reason: 定义整数 ALU 操作码及部分算术、移位、比较语义线索
      - start: 192
        end: 278
        checkpoint: CK-ALU-BASIC
        reason: 定义其余整数 ALU 操作码、位操作和分类谓词
      - start: 280
        end: 291
        checkpoint: CK-BJU
        reason: 定义分支操作码、分支类型和取反位
      - start: 293
        end: 319
        checkpoint: IGNORE
        reason: 跳转/链接编码没有独立检查点，保留为未验证范围而非冒充 CK-BJU 覆盖
      - start: 320
        end: 334
        checkpoint: CK-MUL
        reason: 定义 MUL/MULH/MULW 操作码和符号/字宽编码
      - start: 335
        end: 351
        checkpoint: CK-DIV
        reason: 定义 DIV/REM 操作码和符号/字宽/商余选择编码
      - start: 353
        end: 446
        checkpoint: IGNORE
        reason: LSU trait 编码辅助定义，ExuBlock 顶层不包含存储器执行槽
      - start: 447
        end: 546
        checkpoint: IGNORE
        reason: Load 操作码定义，属于存储器路径而非当前 ExuBlock 执行槽
      - start: 547
        end: 646
        checkpoint: IGNORE
        reason: Load/Store 操作码定义，属于存储器路径而非当前 ExuBlock 执行槽
      - start: 647
        end: 746
        checkpoint: IGNORE
        reason: Store/AMO 操作码定义，属于存储器路径而非当前 ExuBlock 执行槽
      - start: 747
        end: 846
        checkpoint: IGNORE
        reason: AMO 操作码定义，属于存储器路径而非当前 ExuBlock 执行槽
      - start: 847
        end: 877
        checkpoint: IGNORE
        reason: LSU 操作码别名与汇总定义，当前 DUT 不实例化存储器执行单元
      - start: 878
        end: 916
        checkpoint: IGNORE
        reason: CSR/Fence 内部操作码没有独立设计合同和当前检查点，保持残余
      - start: 917
        end: 962
        checkpoint: CK-BKU
        reason: 定义 BKU 位操作、加密和哈希操作码
      - start: 963
        end: 963
        checkpoint: CK-I2F
        reason: 指定 I2F 使用浮点转换操作码集合
      - start: 964
        end: 987
        checkpoint: IGNORE
        reason: 浮点除法/开方操作码不在当前 ExuBlock 实例或检查点范围内
      - start: 988
        end: 1028
        checkpoint: CK-VSET-LEGAL
        reason: 定义 VSet 操作码、AVL/vtype 选择、非法位和写口语义
      - start: 1029
        end: 1029
        checkpoint: CK-VSET-READVL
        reason: 单独定义 read-vl 操作码及 VlRen 特征
      - start: 1030
        end: 1040
        checkpoint: CK-VSET-LEGAL
        reason: 定义 VSet/read-vl 分类辅助函数和合法性判断
      - start: 1041
        end: 1047
        checkpoint: CK-VSET-PRESERVE
        reason: 定义 rs1/rd 为零与 keep-VL 的判断条件
      - start: 1049
        end: 1148
        checkpoint: IGNORE
        reason: VSet 操作码别名及其他 OpcodeUtil 工具代码，不新增独立 DUT 承诺
      - start: 1149
        end: 1183
        checkpoint: IGNORE
        reason: Opcode 工具和代码围栏，不定义本 DUT 可观察行为
  - path: ExuBlock/package.scala.md
    lines:
      - start: 1
        end: 38
        checkpoint: IGNORE
        reason: 源版本、包导入和 package object 头部，不含功能预期
      - start: 39
        end: 138
        checkpoint: CK-RESET-HANDSHAKE
        reason: 定义源类型/就绪状态以及向量访存类型编码，属于输入合法域和通道编码
      - start: 139
        end: 238
        checkpoint: IGNORE
        reason: 提交/重定向类型和通用稀疏向量实现，不是 ExuBlock 当前检查点行为
      - start: 239
        end: 338
        checkpoint: IGNORE
        reason: ExceptSparseVec 内部工具实现，无独立 ExuBlock 合同
      - start: 339
        end: 418
        checkpoint: IGNORE
        reason: 稀疏向量辅助及 PMA 模式工具定义，不直接约束当前顶层输出
      - start: 419
        end: 427
        checkpoint: CK-ALU-BASIC
        reason: 别名映射到 CSR/Jump/Link/Fence/ALU 操作码，用于识别执行槽输入类别
      - start: 428
        end: 491
        checkpoint: CK-VSET-LEGAL
        reason: 定义 VSet 微操作、AVL/旧配置/VL 写口与 read-vl 语义线索
      - start: 493
        end: 504
        checkpoint: CK-BJU
        reason: 定义分支类型与取反编码
      - start: 506
        end: 522
        checkpoint: CK-DIV
        reason: 定义 DIV/REM 操作码和符号、字宽、商余选择
      - start: 524
        end: 525
        checkpoint: IGNORE
        reason: LSU 操作码别名，不属于当前 ExuBlock 执行槽
      - start: 526
        end: 571
        checkpoint: CK-BKU
        reason: 定义 BKU 位操作和加密操作码编码
      - start: 573
        end: 672
        checkpoint: IGNORE
        reason: BTB、立即数选择等译码辅助类型，不直接构成 ExuBlock 行为承诺
      - start: 673
        end: 772
        checkpoint: IGNORE
        reason: 微操作拆分与异常编号辅助定义，当前没有对应独立检查点
      - start: 773
        end: 820
        checkpoint: IGNORE
        reason: 异常和类型常量尾部及代码围栏，不新增当前检查点承诺
  - path: ExuBlock/vext_vset_insts.sail.md
    lines:
      - start: 1
        end: 17
        checkpoint: IGNORE
        reason: 独立模型来源、许可和章节说明，不含具体指令执行条款
      - start: 19
        end: 82
        checkpoint: CK-VSET-LEGAL
        reason: 定义 SEW/LMUL 编码和非法 vtype 的 vill、VL 与 rd 写回行为
      - start: 84
        end: 151
        checkpoint: CK-VSET-LEGAL
        reason: 定义 VLMAX、AVL 到 VL 的计算和合法配置写回
      - start: 153
        end: 163
        checkpoint: CK-VSET-LEGAL
        reason: 定义 VSETVLI 编码及保留字段检查
      - start: 164
        end: 172
        checkpoint: CK-VSET-PRESERVE
        reason: 定义 VSETVLI rs1/rd 为零时的 AVL 和固定 VLMAX 语义
      - start: 173
        end: 176
        checkpoint: CK-VSET-LEGAL
        reason: VSETVLI 汇编映射，无额外行为
      - start: 178
        end: 190
        checkpoint: CK-VSET-LEGAL
        reason: 定义 VSETVL 编码及 vtype 来源和保留位检查
      - start: 191
        end: 199
        checkpoint: CK-VSET-PRESERVE
        reason: 定义 VSETVL rs1/rd 为零时的 AVL 与固定 VLMAX 语义
      - start: 200
        end: 202
        checkpoint: CK-VSET-LEGAL
        reason: VSETVL 汇编映射，无额外行为
      - start: 204
        end: 222
        checkpoint: CK-VSET-LEGAL
        reason: 定义 VSETIVLI 编码、保留位检查、AVL 和配置写回
  - path: ExuBlock/vset-investigation.md
    lines:
      - start: 1
        end: 4
        checkpoint: CK-VSET-PRESERVE
        reason: 定向调查要求核对 x0,x0 保持旧 VL、旧 vtype 与非默认前态
      - start: 5
        end: 104
        checkpoint: CK-VSET-LEGAL
        reason: 提供 VsetDecoder 编码和合法指令线索；仅作调查来源，不作确认合同
      - start: 105
        end: 204
        checkpoint: CK-VSET-LEGAL
        reason: 提供 VsetDecoder 后续译码线索；仅作调查来源
      - start: 205
        end: 304
        checkpoint: CK-VSET-LEGAL
        reason: 提供 VsetDecoder 工具函数线索；仅作调查来源
      - start: 305
        end: 404
        checkpoint: CK-VSET-LEGAL
        reason: 提供 VsetDecoder 对象和字段线索；仅作调查来源
      - start: 405
        end: 440
        checkpoint: CK-VSET-LEGAL
        reason: 提供 VsetDecoder 合法性/模式辅助线索；仅作调查来源
      - start: 441
        end: 519
        checkpoint: CK-VSET-LEGAL
        reason: 提供 VSetBase/VSetRiWi/VSetRiWvf 结果与 VType 输出线索
      - start: 520
        end: 567
        checkpoint: CK-VSET-PRESERVE
        reason: 提供 VSetRvfWvf 使用 oldVL 与 oldVType 的线索，对应本阶段发现的观察缺口
      - start: 568
        end: 612
        checkpoint: CK-VSET-LEGAL
        reason: 提供 VSetUnit 输入、VL/VType 计算和输出线索
      - start: 613
        end: 613
        checkpoint: IGNORE
        reason: 代码围栏结束，不含约束
```
