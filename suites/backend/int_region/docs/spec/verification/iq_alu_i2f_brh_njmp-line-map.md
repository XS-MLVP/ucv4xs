
# IssueQueueAluI2fBrhNjmp line_map

```yaml
kind: line_map
dut: "IssueQueueAluI2fBrhNjmp"
sources:
- path: IssueQueueAluI2fBrhNjmp/README.md
  lines:
  - start: 1
    end: 4
    checkpoint: IGNORE
    reason: 基线版本与任务目标元数据，无具体 DUT 行为或接口承诺
- path: IssueQueueAluI2fBrhNjmp/design.md
  lines:
  - start: 1
    end: 30
    checkpoint: IGNORE
    reason: 草稿设计规格，正文为 TODO、设计身份与切分绑定信息，未给出独立行为契约
- path: IssueQueueAluI2fBrhNjmp/verification.md
  lines:
  - start: 1
    end: 21
    checkpoint: IGNORE
    reason: 草稿验证状态与未实现说明，无行为承诺或可检验预期
- path: IssueQueueAluI2fBrhNjmp/FuType.scala.md
  lines:
  - start: 1
    end: 14
    checkpoint: IGNORE
    reason: 来源说明、包声明与导入，不含 DUT 行为约束
  - start: 15
    end: 61
    checkpoint: CK-ISSUE-FUTYPE-SPLIT
    reason: FuType 枚举定义 alu/i2f/brh/njmp 等类型身份
  - start: 62
    end: 108
    checkpoint: CK-ISSUE-FUTYPE-SPLIT
    reason: FuType 分类与 DQ 调度辅助函数，用于确定各 IQ 可接受的 FuType
  - start: 109
    end: 127
    checkpoint: CK-WAKEUP-TO-IQ
    reason: is0latency 与 FuType 宽度定义，影响唤醒延迟分类
  - start: 128
    end: 184
    checkpoint: CK-ISSUE-FUTYPE-SPLIT
    reason: FuType 分类谓词（isAlu/isBrh/isJump/isBlockBackCompress 等）
  - start: 185
    end: 211
    checkpoint: CK-ISSUE-FUTYPE-SPLIT
    reason: FuType 名称映射与代码围栏，标识本 DUT 的 alu/i2f/brh/njmp 功能名
- path: IssueQueueAluI2fBrhNjmp/package.scala.md
  lines:
  - start: 1
    end: 37
    checkpoint: IGNORE
    reason: 来源说明、版权与 import，不含 DUT 行为约束
  - start: 38
    end: 73
    checkpoint: CK-WAKEUP-SRC
    reason: SrcType 与 SrcState 编码定义源操作数类型和 ready/busy 语义
  - start: 74
    end: 76
    checkpoint: CK-OUT-PAYLOAD
    reason: FuOpType 别名，IssueQueue 仅保存并透传 fuOpType
  - start: 77
    end: 148
    checkpoint: IGNORE
    reason: 向量/访存 VlduType/VstuType 等编码，不属于 ALU/I2F/BRH/NJMP issue queue 合法域
  - start: 149
    end: 160
    checkpoint: IGNORE
    reason: CommitType 属于提交级编码，不由 IssueQueue 消费
  - start: 161
    end: 170
    checkpoint: CK-FLUSH
    reason: RedirectLevel flush/flushAfter 编码与冲刷层级判断相关
  - start: 171
    end: 270
    checkpoint: IGNORE
    reason: SparseVec 等通用数据结构，与 IssueQueue 行为无关
  - start: 271
    end: 370
    checkpoint: IGNORE
    reason: SparseVec/ExceptSparseVec 等辅助实现，不由本 DUT 消费
  - start: 371
    end: 418
    checkpoint: IGNORE
    reason: PMAMode 等非本 IQ 域编码定义
  - start: 419
    end: 427
    checkpoint: CK-OUT-PAYLOAD
    reason: ALU/Jump/Link/Fence OpType 别名，IssueQueue 只透传
  - start: 428
    end: 492
    checkpoint: IGNORE
    reason: VSETOpType 为向量配置编码，不属于本 DUT FuType 域
  - start: 493
    end: 504
    checkpoint: CK-OUT-PAYLOAD
    reason: BRUOpType 定义 branch fuOpType，IssueQueue 仅存储与透传
  - start: 505
    end: 581
    checkpoint: IGNORE
    reason: DIV/LSU/BKU/BTB 等编码，不属于本 ALU/I2F/BRH/NJMP IQ 域
  - start: 582
    end: 640
    checkpoint: CK-OUT-PAYLOAD
    reason: SelImm 编码定义立即数选择字段，IssueQueue 原样保存与输出
  - start: 641
    end: 696
    checkpoint: IGNORE
    reason: UopSplitType 属于派发拆分逻辑，不由 IssueQueue 消费
  - start: 697
    end: 796
    checkpoint: IGNORE
    reason: ExceptionNO 编码与 IssueQueue 核心行为无关（响应仅传 failed/finalSuccess 布尔值）
  - start: 797
    end: 820
    checkpoint: IGNORE
    reason: ExceptionNO 尾部与代码围栏，无本 DUT 行为约束
- path: IssueQueueAluI2fBrhNjmp/Opcode.scala.md
  lines:
  - start: 1
    end: 19
    checkpoint: IGNORE
    reason: 来源说明、包声明与导入，不含本 DUT 行为约束
  - start: 20
    end: 91
    checkpoint: IGNORE
    reason: Opcode 辅助对象与全局 alias，属于译码库而非 IssueQueue 行为
  - start: 92
    end: 191
    checkpoint: CK-OUT-PAYLOAD
    reason: AluOpcodes 定义合法 ALU fuOpType，IssueQueue 负责接收并透传该字段
  - start: 192
    end: 279
    checkpoint: CK-OUT-PAYLOAD
    reason: AluOpcodes 剩余合法操作类型定义，IssueQueue 不执行运算只透传
  - start: 280
    end: 319
    checkpoint: CK-OUT-PAYLOAD
    reason: Bru/Link/Jmp Opcode 定义与 branch/jump 透传域相关
  - start: 320
    end: 419
    checkpoint: IGNORE
    reason: MulOpcodes 等，不属于本 ALU/I2F/BRH/NJMP IQ 的 FuType 域
  - start: 420
    end: 519
    checkpoint: IGNORE
    reason: Mul/Div 等操作码表，不属于本 DUT 合法 FuType 域
  - start: 520
    end: 619
    checkpoint: IGNORE
    reason: 其余算术操作码表，IssueQueue 不解析 fuOpType
  - start: 620
    end: 719
    checkpoint: IGNORE
    reason: 其余算术操作码表，不属于本 DUT 直接责任
  - start: 720
    end: 819
    checkpoint: IGNORE
    reason: 其余算术操作码表，不属于本 DUT 直接责任
  - start: 820
    end: 858
    checkpoint: IGNORE
    reason: Div 操作码表尾部，不属于本 DUT 合法 FuType 域
  - start: 859
    end: 942
    checkpoint: IGNORE
    reason: Load/Store/AMO/CSR 操作码表，不属于本 DUT 合法 FuType 域
  - start: 943
    end: 962
    checkpoint: IGNORE
    reason: Fence/BKU 操作码表，不属于本 DUT 合法 FuType 域
  - start: 963
    end: 964
    checkpoint: CK-OUT-PAYLOAD
    reason: I2fOpcodes 定义 i2f 合法操作码来源，IssueQueue 保存并透传
  - start: 965
    end: 1050
    checkpoint: IGNORE
    reason: FDiv/VSet 操作码表，不属于本 ALU/I2F/BRH/NJMP IQ 域
  - start: 1051
    end: 1061
    checkpoint: CK-OUT-PAYLOAD
    reason: ALU/BRU/Jump/Link 等 OpType alias，IssueQueue 透传相应 fuOpType
  - start: 1062
    end: 1161
    checkpoint: IGNORE
    reason: OpcodeUtil 译码辅助函数，IssueQueue 不调用
  - start: 1162
    end: 1183
    checkpoint: IGNORE
    reason: OpcodeUtil 尾部与代码围栏，无 IssueQueue 行为约束
- path: IssueQueueAluI2fBrhNjmp/chisel.md
  lines:
  - start: 1
    end: 18
    checkpoint: IGNORE
    reason: 来源说明、包声明与 import，不含 DUT 行为承诺
  - start: 19
    end: 21
    checkpoint: CK-FLUSH
    reason: IssueQueueIO 的 flush 输入端口定义
  - start: 22
    end: 23
    checkpoint: CK-ENQ-ACCEPT
    reason: IssueQueueIO 的 enq Decoupled 输入端口定义
  - start: 24
    end: 31
    checkpoint: CK-RESP-OG0-OG1
    reason: og0/og1 等响应端口定义，驱动 entry 发射状态更新
  - start: 32
    end: 33
    checkpoint: CK-BUSYTABLE
    reason: wbBusyTableRead/Write 端口定义
  - start: 34
    end: 42
    checkpoint: CK-WAKEUP-SRC
    reason: wakeupFromWB/IQ/WBDelayed/IQDelayed 源操作数唤醒端口定义
  - start: 43
    end: 47
    checkpoint: IGNORE
    reason: wakeupToLRQ 与 vlFromInt 等 mem/vector 专用可选端口，本 ALU/I2F/BRH/NJMP 配置不使用
  - start: 48
    end: 51
    checkpoint: CK-CANCEL-LOAD
    reason: og0Cancel/og1Cancel/ldCancel/replaceRCIdx 取消与替换端口定义
  - start: 52
    end: 54
    checkpoint: IGNORE
    reason: memAddrIQ 专用 memIO 可选端口，本配置不实例化
  - start: 55
    end: 55
    checkpoint: CK-WAKEUP-TO-IQ
    reason: wakeupToIQ 输出端口定义
  - start: 56
    end: 56
    checkpoint: CK-VALIDCNT
    reason: validCntDeqVec 输出端口定义
  - start: 57
    end: 65
    checkpoint: IGNORE
    reason: perf/debug 观测向量，本 DUT 顶层未导出，不构成功能承诺
  - start: 66
    end: 68
    checkpoint: CK-OUT-PAYLOAD
    reason: deqDelay 与 deqOg1Payload 输出端口定义
  - start: 69
    end: 70
    checkpoint: IGNORE
    reason: allWakeUp 聚合辅助定义，非独立输出行为
  - start: 71
    end: 103
    checkpoint: IGNORE
    reason: 类头、参数 require、println 与 perf 位置更新，不含外部行为承诺（端口数约束不作为功能 PASS）
  - start: 104
    end: 118
    checkpoint: CK-BUSYTABLE
    reason: Entries 与 FuBusyTableRead/Write 等子模块实例化
  - start: 119
    end: 177
    checkpoint: CK-WAKEUP-SRC
    reason: WakeupQueueFlush 及 flushFunc/modificationFunc/lastConnectFunc 辅助行为，服务唤醒取消与依赖移位
  - start: 178
    end: 180
    checkpoint: CK-WAKEUP-TO-IQ
    reason: MultiWakeupQueue 实例化，用于生成 wakeupToIQ
  - start: 181
    end: 207
    checkpoint: CK-BUSYTABLE
    reason: busy table 读写/mask 与 deqBeforeDly 内部连线
  - start: 208
    end: 263
    checkpoint: CK-ENQ-ACCEPT
    reason: enq valid/ready、entries 状态向量与 deqEntry 内部连线，支撑入队接受语义
  - start: 264
    end: 284
    checkpoint: CK-ISSUE-PRIORITY-AGE
    reason: deq 选择向量与 enq/simp/comp oldest 选择器声明
  - start: 285
    end: 307
    checkpoint: CK-WAKEUP-SRC
    reason: wakeupFromIQ/IQDelayed 对 VF 唤醒的延迟与取消处理
  - start: 308
    end: 359
    checkpoint: CK-ENQ-ACCEPT
    reason: EntriesIO 连接：flush、enq 字段、srcStatus 与 payload 写入
  - start: 360
    end: 381
    checkpoint: CK-ISSUE-CANISSUE
    reason: 响应、deqReady/deqSelOH、oldest 选择连接到 entries
  - start: 382
    end: 415
    checkpoint: CK-WAKEUP-SRC
    reason: wakeupFromWB/IQ/Delayed、cancel 与 entries 输出连接
  - start: 416
    end: 431
    checkpoint: CK-ISSUE-FUTYPE-SPLIT
    reason: enqSelValid 与 deqCanAcceptVec：按 deq 端口 FuType 过滤
  - start: 432
    end: 463
    checkpoint: CK-ISSUE-CANISSUE
    reason: canIssueMergeAllBusy 与 deqCanIssue：busy/ready 条件合并为可发射判定
  - start: 464
    end: 563
    checkpoint: CK-ISSUE-PRIORITY-AGE
    reason: deq 仲裁：numDeq=2 与通用分支的 age/池优先级选择逻辑
  - start: 564
    end: 595
    checkpoint: CK-ISSUE-PRIORITY-AGE
    reason: simp/comp age detector 与 deqSelOH 组合逻辑
  - start: 596
    end: 695
    checkpoint: CK-BUSYTABLE
    reason: fp/int busy table 写侧更新与响应关联
  - start: 696
    end: 757
    checkpoint: CK-BUSYTABLE
    reason: busy table 读侧 mask 与 canIssue 合并
  - start: 758
    end: 851
    checkpoint: CK-WAKEUP-TO-IQ
    reason: wakeUpQueues 入队/追加及不确定唤醒处理，生成后续 IQ 唤醒
  - start: 852
    end: 892
    checkpoint: CK-OUT-PAYLOAD
    reason: deqBeforeDly 负载字段装配与 deq 有效判定
  - start: 893
    end: 901
    checkpoint: CK-BUSYTABLE-I2F
    reason: busyTableI2F 3bit 移位寄存器更新与输出
  - start: 902
    end: 927
    checkpoint: CK-OUT-PAYLOAD
    reason: deqDelay 寄存输出装配与 valid 传递
  - start: 928
    end: 933
    checkpoint: CK-OUT-PAYLOAD
    reason: deqOg1Payload 输出连接
  - start: 934
    end: 967
    checkpoint: IGNORE
    reason: wakeupToLRQ/LRQCancel 为 load/store address IQ 专用，ALu/I2F/BRH/NJMP 配置不生成
  - start: 968
    end: 1001
    checkpoint: CK-WAKEUP-TO-IQ
    reason: wakeupToIQ 源选择、字段填充与 rcDest 替换
  - start: 1002
    end: 1043
    checkpoint: CK-VALIDCNT
    reason: entryValidCnt/entryIssuedCnt 与 validCntDeqVec 计算
  - start: 1044
    end: 1062
    checkpoint: CK-ENQ-BACKPRESSURE
    reason: simple/enq 占用判断与 enqReady 寄存生成公式
  - start: 1063
    end: 1069
    checkpoint: CK-WAKEUP-TO-IQ
    reason: getDeqLat 从 wakeupFuLatencySeqs 计算发射唤醒延迟
  - start: 1070
    end: 1169
    checkpoint: IGNORE
    reason: XSPerf 性能计数器/直方图，不在 DUT 导出接口与功能验收中
  - start: 1170
    end: 1176
    checkpoint: IGNORE
    reason: IssueQueueMemBundle 仅用于 load 类 IQ，本 ALU/I2F/BRH/NJMP 配置不使用
```
