
# IssueQueueAluMul 来源逐行映射

## 关联与残余

本映射覆盖输入盘点登记的全部 7 份文本资料，共 3,445 个物理行；每个非空物理行都归入检查点或有具体 `IGNORE` 理由。`IssueQueueAluMul/chisel.md` 的接口定义、条目连接和选择路径同时涉及多个检查点，因此按相邻行段归类，并在本文说明跨检查点关系；行号映射本身不代表动态检查已执行。`IssueQueueAluMul/Opcode.scala.md` 仅把 ALU/MUL 编码段关联到负载保持检查，其他 FU 类型与通用工具段不作为本 DUT 的功能信用。`IssueQueueAluMul/design.md` 和 `IssueQueueAluMul/verification.md` 是任务启动时提供的草稿/身份说明，不含可独立判定的完整行为合同，故标为 `IGNORE`，其缺项已在设计规格中反映为 `inferred`。

跨检查点的行段说明：

- `IssueQueueAluMul/chisel.md` 19-71 定义所有输入输出端口，其中 `enq` 归 `CK-ENQ-HANDSHAKE`/`CK-ENQ-PAYLOAD`，`og0Resp`/`og1Resp`/`busyTable` 归 `CK-RESPONSE-LIFECYCLE`/`CK-BUSY-TABLE`，`flush`/取消归 `CK-FLUSH-CANCEL`；本表以主要接口与字段检查点 `CK-ENQ-PAYLOAD` 记录该段。
- 同文件 308-416 同时完成入队字段初始化、响应/取消透传和选择信号连接；本表分别把 308-359 记入 `CK-ENQ-PAYLOAD`，360-416 记入 `CK-RESPONSE-LIFECYCLE`，实际检查点正文覆盖对应子承诺。
- 同文件 758-851 的 `WakeupQueueFlush` 和 `wakeupToIQ` 路径同时涉及唤醒与取消；本表记入 `CK-WAKEUP`，取消边界另由 `CK-FLUSH-CANCEL` 约束。
- `IssueQueueAluMul/Opcode.scala.md` 92-278 与 320-333 的具体算术语义由执行单元负责；本 DUT 只要求保存并输出 `fuOpType` 和功能类型编码，故映射到 `CK-DEQ-PAYLOAD`，不把运算结果作为本层证据。

```yaml
kind: line_map
dut: IssueQueueAluMul
sources:
  - path: IssueQueueAluMul/FuType.scala.md
    lines:
      - start: 1
        end: 18
        checkpoint: IGNORE
        reason: 文件头、版本说明和通用注释，不定义本 DUT 的端口或行为承诺
      - start: 19
        end: 25
        checkpoint: IGNORE
        reason: 列出其他整数功能类型的枚举，不涉及当前 ALU/MUL 实例的选择或字段
      - start: 26
        end: 27
        checkpoint: CK-DEQ-PAYLOAD
        reason: 定义 alu 与 mul 的 FuType 枚举位，是输出 fuType 和入队功能分类的独立依据
      - start: 28
        end: 61
        checkpoint: IGNORE
        reason: 列出除法、浮点、访存和向量等其他功能类型，不在本 ALU/MUL 实例配置内
      - start: 62
        end: 62
        checkpoint: CK-DEQ-PAYLOAD
        reason: intArithAll 集合包含 alu/mul，确认功能类型属于整数算术域
      - start: 63
        end: 108
        checkpoint: IGNORE
        reason: 为其他调度队列生成集合的辅助函数，本 DUT 的固定端口和配置不依赖这些函数
      - start: 109
        end: 112
        checkpoint: CK-WAKEUP
        reason: 零延迟功能类型判定与唤醒/发射时序相关，作为唤醒延迟的辅助语义
      - start: 113
        end: 138
        checkpoint: IGNORE
        reason: 其他功能族分类和调度谓词，不改变本实例 ALU/MUL 的发射选择
      - start: 139
        end: 140
        checkpoint: CK-DEQ-PAYLOAD
        reason: isAlu 判定定义 alu 类型身份，可关联发射功能类型比较
      - start: 141
        end: 185
        checkpoint: IGNORE
        reason: 其他功能类型的谓词和判断函数，非本实例合同
      - start: 186
        end: 208
        checkpoint: CK-DEQ-PAYLOAD
        reason: functionNameMap 包含 alu/mul 名称映射，支持检查输出功能类型身份
      - start: 209
        end: 211
        checkpoint: IGNORE
        reason: 文件结束和无关函数映射尾段，不增加 DUT 行为承诺
  - path: IssueQueueAluMul/Opcode.scala.md
    lines:
      - start: 1
        end: 91
        checkpoint: IGNORE
        reason: 文件头、版本、导入和 opcode 类别注册，不直接约束本 DUT 的 ALU/MUL 条目
      - start: 92
        end: 191
        checkpoint: CK-DEQ-PAYLOAD
        reason: 定义 ALU opcode 编码及源操作数形态；本 DUT 需保存并转发 fuOpType，运算由执行单元负责
      - start: 192
        end: 278
        checkpoint: CK-DEQ-PAYLOAD
        reason: 定义 ALU 类别判定和操作数形态解码；作为入队/发射编码身份的独立来源
      - start: 279
        end: 319
        checkpoint: IGNORE
        reason: 分支、链接和跳转 opcode 组，不属于当前 ALU/MUL 发射队列实例
      - start: 320
        end: 333
        checkpoint: CK-DEQ-PAYLOAD
        reason: 定义 MUL opcode 编码和字宽/符号字段，支持保存并转发 mul 的 fuOpType
      - start: 334
        end: 433
        checkpoint: IGNORE
        reason: 除法 opcode 及后续通用编码，不属于当前 ALU/MUL 实例
      - start: 434
        end: 533
        checkpoint: IGNORE
        reason: 访存、向量和扩展 opcode 段，当前实例不消费这些功能类型
      - start: 534
        end: 633
        checkpoint: IGNORE
        reason: 其他向量/浮点 opcode 定义，与本 DUT 的 ALU/MUL 端口选择无关
      - start: 634
        end: 733
        checkpoint: IGNORE
        reason: 其他功能族 opcode 定义，不能作为本 DUT 行为检查的独立预期
      - start: 734
        end: 833
        checkpoint: IGNORE
        reason: 访存和辅助 opcode 定义，不在当前配置范围
      - start: 834
        end: 933
        checkpoint: IGNORE
        reason: 通用 opcode 辅助方法和访存别名，不改变 ALU/MUL 发射队列合同
      - start: 934
        end: 1033
        checkpoint: IGNORE
        reason: 向量/浮点 opcode 注册与解码辅助，本实例未启用
      - start: 1034
        end: 1133
        checkpoint: IGNORE
        reason: 通用 opcode 工具方法和类型映射，不属于当前 DUT 的功能检查点
      - start: 1134
        end: 1183
        checkpoint: IGNORE
        reason: 文件尾部的 opcode 属性辅助方法，不增加 ALU/MUL 队列行为要求
  - path: IssueQueueAluMul/package.scala.md
    lines:
      - start: 1
        end: 37
        checkpoint: IGNORE
        reason: 许可证、导入和包对象头，不定义本 DUT 的功能行为
      - start: 38
        end: 64
        checkpoint: CK-ENQ-PAYLOAD
        reason: 定义 SrcType 的 imm/pc/xp/no 编码及来源分类，支持入队源字段映射检查
      - start: 65
        end: 73
        checkpoint: CK-SRC-READY
        reason: 定义 SrcState busy/rdy 编码和 isReady/isBusy，是源就绪检查的直接依据
      - start: 74
        end: 173
        checkpoint: IGNORE
        reason: 访存/向量等其他枚举和编码，不属于 ALU/MUL 队列字段合同
      - start: 174
        end: 273
        checkpoint: IGNORE
        reason: 通用编码工具与向量字段定义，本 DUT 不消费这些路径
      - start: 274
        end: 373
        checkpoint: IGNORE
        reason: 通用数据结构与编码辅助，不定义 ALU/MUL 发射行为
      - start: 374
        end: 473
        checkpoint: IGNORE
        reason: PMA/内存及其他外围编码，当前 DUT 不负责这些接口
      - start: 474
        end: 573
        checkpoint: IGNORE
        reason: 通用枚举和配置辅助段，不改变本 DUT 的源类型或发射合同
      - start: 574
        end: 581
        checkpoint: IGNORE
        reason: 其他包对象辅助定义，不属于本实例行为检查
      - start: 582
        end: 600
        checkpoint: CK-ENQ-PAYLOAD
        reason: 定义 SelImm 编码，支持检查入队保存并在发射时输出的立即数选择
      - start: 601
        end: 700
        checkpoint: IGNORE
        reason: 后续通用编码和异常辅助段，不涉及 ALU/MUL 队列接口
      - start: 701
        end: 800
        checkpoint: IGNORE
        reason: 异常、调试和外围类型定义，不属于本 DUT 行为
      - start: 801
        end: 820
        checkpoint: IGNORE
        reason: 异常优先级列表与文件尾，当前队列不产生异常或执行结果
  - path: IssueQueueAluMul/chisel.md
    lines:
      - start: 1
        end: 18
        checkpoint: IGNORE
        reason: 文件头、版本、导入和包声明，不含 DUT 行为承诺
      - start: 19
        end: 71
        checkpoint: CK-ENQ-PAYLOAD
        reason: 定义 IssueQueueIO 的入队、发射、唤醒、响应和控制端口；跨多个检查点，具体字段映射见正文说明
      - start: 72
        end: 97
        checkpoint: CK-AGE-SELECT
        reason: 声明配置约束、队列参数和年龄/唤醒相关模块，建立选择路径的前提
      - start: 98
        end: 118
        checkpoint: CK-BUSY-TABLE
        reason: 实例化功能单元忙表读写模块，支撑忙碌约束检查
      - start: 119
        end: 180
        checkpoint: CK-FLUSH-CANCEL
        reason: 定义 WakeupQueueFlush 及 redirect/load/og 失败冲刷函数，约束取消和唤醒清除
      - start: 181
        end: 214
        checkpoint: CK-ENQ-HANDSHAKE
        reason: 定义入队 valid/ready 选择和 flush 抑制条件，直接约束合法握手
      - start: 215
        end: 223
        checkpoint: CK-SRC-READY
        reason: 定义 valid/issued/requestForTrans 和 canIssueVec，直接约束条目仅在有效且未发射且源就绪时成为候选
      - start: 224
        end: 263
        checkpoint: CK-AGE-SELECT
        reason: 连接 valid/issued/canIssue 与最终选择向量，建立年龄仲裁输入
      - start: 264
        end: 307
        checkpoint: CK-WAKEUP
        reason: 连接队列唤醒源和延迟唤醒路径，约束唤醒输入到条目的传播
      - start: 308
        end: 359
        checkpoint: CK-ENQ-PAYLOAD
        reason: 把入队字段、源状态、数据来源、依赖位和负载复制到条目，直接支撑字段保持检查
      - start: 360
        end: 416
        checkpoint: CK-RESPONSE-LIFECYCLE
        reason: 把 og0/og1 响应、选择信号和取消信号接入 Entries，支撑响应和生命周期检查
      - start: 417
        end: 466
        checkpoint: CK-BUSY-TABLE
        reason: 定义发射端口可接受功能和忙表掩码，约束忙碌时后续发射
      - start: 467
        end: 566
        checkpoint: CK-AGE-SELECT
        reason: 定义简单/复杂/入队条目的年龄检测与发射选择逻辑
      - start: 567
        end: 595
        checkpoint: CK-AGE-SELECT
        reason: 组合复杂、简单和入队候选并生成每拍最多一个发射选择
      - start: 596
        end: 695
        checkpoint: CK-BUSY-TABLE
        reason: 构造响应到忙表写入及后续读掩码的路径
      - start: 696
        end: 757
        checkpoint: CK-BUSY-TABLE
        reason: 把忙表读取结果用于候选筛选，并连接各功能类型忙表掩码
      - start: 758
        end: 851
        checkpoint: CK-WAKEUP
        reason: 定义发射条目到唤醒队列、延迟唤醒和失败/取消冲刷的连接
      - start: 852
        end: 891
        checkpoint: CK-DEQ-PAYLOAD
        reason: 构造 deqBeforeDly 的负载、数据来源、依赖和身份字段，支撑发射负载保持检查
      - start: 892
        end: 933
        checkpoint: CK-DEQ-LATENCY
        reason: 将 deqBeforeDly 寄存为 deqDelay 并明确 ready/valid 相位，直接约束一拍发射延迟
      - start: 934
        end: 1002
        checkpoint: CK-WAKEUP
        reason: 生成 wakeupToIQ 及 LRQ 唤醒/取消信号，约束唤醒输出身份和时序
      - start: 1003
        end: 1062
        checkpoint: CK-ENQ-CAPACITY
        reason: 根据有效/已发射条目计算入队 ready 和容量计数，约束背压与释放
      - start: 1063
        end: 1070
        checkpoint: CK-DEQ-LATENCY
        reason: 计算功能类型延迟并用于发射/唤醒延迟路径，支撑延迟检查
      - start: 1071
        end: 1170
        checkpoint: IGNORE
        reason: 性能计数和 XSPerf 统计输出，不改变本 DUT 的功能判定或数据通路
      - start: 1171
        end: 1176
        checkpoint: IGNORE
        reason: 访存队列专用 MemWakeUp 接口定义，本 ALU/MUL 实例不使用该 bundle
  - path: IssueQueueAluMul/README.md
    lines:
      - start: 1
        end: 1
        checkpoint: IGNORE
        reason: 仅文档标题，不含 DUT 行为或接口约束
      - start: 2
        end: 2
        checkpoint: IGNORE
        reason: 基线与对象身份说明，不含可检查的功能承诺
      - start: 3
        end: 3
        checkpoint: IGNORE
        reason: 任务范围说明，未给出具体合法域、时序或字段合同
      - start: 4
        end: 4
        checkpoint: IGNORE
        reason: 验收提示性说明，具体行为必须由原始设计资料和检查点定义
  - path: IssueQueueAluMul/design.md
    lines:
      - start: 1
        end: 19
        checkpoint: IGNORE
        reason: 草稿状态和 TODO 占位，没有可独立判定的行为、字段或时序承诺
      - start: 20
        end: 30
        checkpoint: IGNORE
        reason: 仅记录逻辑身份、生成 top、源码位置和实例绑定，不定义功能正确性
  - path: IssueQueueAluMul/verification.md
    lines:
      - start: 1
        end: 21
        checkpoint: IGNORE
        reason: 验证草稿与接入状态说明，未给出已验证行为或独立 oracle；其中的未实现声明由本次规格和后续执行接管
```
