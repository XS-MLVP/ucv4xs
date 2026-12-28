
# IssueQueueAluCsrFenceLinkBrhNjmp 来源逐行映射

## 关联与残余

本次按 `results/input_inventory.json` 的 7 份文本资料逐物理行归类。映射只说明原文与当前要求/检查点的来源关系，不代表任何要求已通过动态验证。`IGNORE` 仅用于来源说明、通用编码、非本配置路径或明确草稿，不把未验证行为排除出验证范围。

```yaml
kind: line_map
dut: IssueQueueAluCsrFenceLinkBrhNjmp
sources:
  - path: IssueQueueAluCsrFenceLinkBrhNjmp/FuType.scala.md
    lines:
      - start: 1
        end: 18
        checkpoint: IGNORE
        reason: 来源版本说明、文件路径和 Scala 导入，不包含本 DUT 的新行为约束；独立依据身份见设计规格范围。
      - start: 19
        end: 31
        checkpoint: CK-DEQ-ELIGIBILITY
        reason: 定义整数 fuType 名称，包含本配置端口 0/1 使用的 alu、csr、fence、link、brh、njmp 类别。
      - start: 32
        end: 61
        checkpoint: IGNORE
        reason: 定义浮点、访存和向量 fuType；这些类型不在当前 AluCsrFenceLinkBrhNjmp 提取配置的发射域内。
      - start: 62
        end: 108
        checkpoint: CK-DEQ-ELIGIBILITY
        reason: 给出按 dispatch/deq 端口聚合 fuType 的辅助逻辑，是本队列端口资格和 oldest 选择的来源线索。
      - start: 109
        end: 112
        checkpoint: CK-WAKEUP-OUT
        reason: 定义零延迟 fuType 判定辅助函数，关系 wakeup 的延迟语义。
      - start: 113
        end: 185
        checkpoint: CK-DEQ-ELIGIBILITY
        reason: 定义类型分组与 isFence/isCsr/isAlu/isBrh/isUncertain 等分类函数，支撑端口资格与响应分类的候选语义。
      - start: 186
        end: 211
        checkpoint: IGNORE
        reason: 功能类型名称到调试字符串的映射，不定义本 DUT 的发射、唤醒或响应行为。
  - path: IssueQueueAluCsrFenceLinkBrhNjmp/Opcode.scala.md
    lines:
      - start: 1
        end: 91
        checkpoint: IGNORE
        reason: 来源说明、导入、Opcode 枚举分派和编码别名，不直接约束本 DUT 队列状态或发射协议。
      - start: 92
        end: 191
        checkpoint: CK-DEQ-PAYLOAD
        reason: 定义 ALU 子操作码编码；DUT 应原样保留 fuOpType，编码本体的语义由上游 producer/consumer 合同承接。
      - start: 192
        end: 279
        checkpoint: CK-DEQ-PAYLOAD
        reason: 继续定义 ALU 子操作码编码，属于输入 payload 的编码来源；DUT 不解释算术结果。
      - start: 280
        end: 319
        checkpoint: CK-DEQ-ELIGIBILITY
        reason: 定义 branch、link 和 jump 操作码组，对应端口 1 和 link 端口的 fuType/发射资格来源。
      - start: 320
        end: 419
        checkpoint: IGNORE
        reason: 定义乘法和除法操作码；本提取配置没有乘法/除法发射端口，相关行为由其他队列或上游承接。
      - start: 420
        end: 519
        checkpoint: IGNORE
        reason: 继续定义除法及 LSU 编码，不属于当前 AluCsrFenceLinkBrhNjmp 队列职责。
      - start: 520
        end: 619
        checkpoint: IGNORE
        reason: 定义 LSU 地址/访存编码，不属于当前队列的发射端口域。
      - start: 620
        end: 719
        checkpoint: IGNORE
        reason: 定义 LSU/AMO 编码，不属于当前队列的发射端口域。
      - start: 720
        end: 819
        checkpoint: IGNORE
        reason: 继续定义 LSU/AMO 编码，本 DUT 只透传与自身配置相关的 payload 字段。
      - start: 820
        end: 877
        checkpoint: IGNORE
        reason: 完成 LSU/AMO 编码定义，非当前队列职责。
      - start: 878
        end: 962
        checkpoint: CK-DEQ-ELIGIBILITY
        reason: 定义 CSR、Fence 和 Bku 操作码组；CSR/Fence 属于本配置端口 0 的发射域，Bku 仅作为未配置来源线索保留。
      - start: 963
        end: 1050
        checkpoint: IGNORE
        reason: 定义 I2F、浮点除法、vset 等操作码，当前提取配置未启用对应发射端口。
      - start: 1051
        end: 1062
        checkpoint: CK-DEQ-PAYLOAD
        reason: 汇总 ALU/BRU/Link/Jump/Fence/MUL/DIV/CSR/LSU/BKU 的 OpType 别名，是 payload 编码与上游连接的来源索引。
      - start: 1063
        end: 1132
        checkpoint: IGNORE
        reason: OpcodeUtil 调试和打印辅助代码的前半段，不定义本 DUT 的队列行为。
      - start: 1133
        end: 1183
        checkpoint: IGNORE
        reason: OpcodeUtil 调试和打印辅助代码的后半段及源码围栏，不定义本 DUT 的队列行为。
  - path: IssueQueueAluCsrFenceLinkBrhNjmp/README.md
    lines:
      - start: 1
        end: 2
        checkpoint: IGNORE
        reason: 记录 DUT 名称和 public-9b0eeb0a5 DefaultConfig 基线，属于身份/版本元数据，不是独立行为条款。
      - start: 3
        end: 4
        checkpoint: IGNORE
        reason: 给出验证目标和当前完成边界说明，不提供具体端口、时序或独立 oracle 规则。
  - path: IssueQueueAluCsrFenceLinkBrhNjmp/chisel.md
    lines:
      - start: 1
        end: 18
        checkpoint: IGNORE
        reason: 来源说明和 Scala 导入；第 1 行明确提醒设计意图不能替代独立协议预期。
      - start: 19
        end: 70
        checkpoint: CK-DEQ-ELIGIBILITY
        reason: IssueQueueIO 声明 flush、enq、响应、唤醒、取消、deqDelay、deqOg1Payload 和 valid count 接口，是观察与合法域的端口来源。
      - start: 71
        end: 145
        checkpoint: IGNORE
        reason: 模块参数、实例构造和性能计数辅助，不单独形成本 DUT 的外部行为承诺；配置参数由生成 top 固化。
      - start: 146
        end: 170
        checkpoint: CK-WAKEUP-OUT
        reason: lastConnectFunc 构造 wakeup 的 pdest/rfWen/loadDependency copy 字段，关系 wakeup 输出一致性。
      - start: 171
        end: 214
        checkpoint: CK-ENQ-HANDSHAKE
        reason: 建立条目、唤醒队列和 s0 入队握手信号，包含 enq valid/ready 与 flush 同拍阻断来源。
      - start: 215
        end: 285
        checkpoint: CK-DEQ-ELIGIBILITY
        reason: 建立 valid/issued/canIssue、oldest 选择、deq 选择向量和 trans 路径，是发射资格与仲裁来源。
      - start: 286
        end: 360
        checkpoint: CK-WAKEUP-IN
        reason: 处理 VF 唤醒延迟和 entries 入队/唤醒连接，定义源状态和 loadDependency 更新路径。
      - start: 361
        end: 417
        checkpoint: CK-WAKEUP-IN
        reason: 连接响应、deq 选择、flush、WB/IQ/delayed 唤醒和取消输入，是条目状态转移来源。
      - start: 418
        end: 502
        checkpoint: CK-DEQ-ELIGIBILITY
        reason: 按端口 fuType、busy table、oldest 仲裁生成 deq 选择的前半段，是端口资格、互斥和发射时序来源。
      - start: 503
        end: 532
        checkpoint: CK-DEQ-ELIGIBILITY
        reason: 完成 comp+sim p 与双端口 oldest 选择逻辑，是端口资格和 final valid 来源。
      - start: 533
        end: 595
        checkpoint: CK-DEQ-ELIGIBILITY
        reason: 继续生成端口 deq 选择和 final valid，覆盖 all-comp/all-simp 与 comp+sim p 分支。
      - start: 596
        end: 632
        checkpoint: CK-RESP-REPLAY
        reason: 构造 deq 响应并送入 busy table/响应路径，关系发射后的响应与释放义务。
      - start: 633
        end: 721
        checkpoint: IGNORE
        reason: 浮点/向量 WB busy table 写入逻辑，相关 busy table 端口未出现在本次提取 top，不构成本 DUT 可观察义务。
      - start: 722
        end: 758
        checkpoint: IGNORE
        reason: 继续实现未提取的 WB busy table 读取逻辑，属于配置裁剪后的内部实现线索。
      - start: 759
        end: 829
        checkpoint: CK-WAKEUP-OUT
        reason: 构造 wakeup queue 的入队、flush/失败输入和端口唤醒数据的前半段，是 wakeup 输出和取消语义来源。
      - start: 830
        end: 868
        checkpoint: CK-WAKEUP-OUT
        reason: 完成 wakeup queue 的入队、flush/失败输入和端口唤醒数据构造，是取消与唤醒路径来源。
      - start: 869
        end: 968
        checkpoint: CK-WAKEUP-OUT
        reason: 继续处理 EXU/wakeup queue、deqDelay 与 wakeupToIQ 输出，覆盖优先级和延迟。
      - start: 969
        end: 1002
        checkpoint: CK-WAKEUP-OUT
        reason: 将唤醒队列输出连接到 io.wakeupToIQ，并设置 copy 字段和 rcDest，是唤醒完成义务来源。
      - start: 1003
        end: 1063
        checkpoint: CK-ENQ-CAPACITY
        reason: 计算 enq ready、入队槽 valid/issued 与容量边界，是 ready 背压和条目不覆盖的来源。
      - start: 1064
        end: 1163
        checkpoint: IGNORE
        reason: 性能计数器和直方图统计代码，不定义本 DUT 的功能正确性；运行性能指标未作为验收门槛。
      - start: 1164
        end: 1176
        checkpoint: IGNORE
        reason: 性能统计尾部与源码围栏，不含新的队列行为约束。
  - path: IssueQueueAluCsrFenceLinkBrhNjmp/design.md
    lines:
      - start: 1
        end: 30
        checkpoint: IGNORE
        reason: 草稿说明和切分身份记录；第 3、7、11、19、30 行明确标注职责、接口、行为与独立合同仍待评审，不作为已确认行为条款。
  - path: IssueQueueAluCsrFenceLinkBrhNjmp/package.scala.md
    lines:
      - start: 1
        end: 38
        checkpoint: IGNORE
        reason: 来源说明、许可证、包导入和 Scala package 入口，不定义本 DUT 功能。
      - start: 39
        end: 75
        checkpoint: CK-WAKEUP-IN
        reason: 定义 SrcType/SrcState 编码与 isReady/isBusy，是源状态、psrc 映射和唤醒匹配的输入合法域来源。
      - start: 76
        end: 160
        checkpoint: IGNORE
        reason: 定义向量 load/store 类型和 CommitType，当前 AluCsrFenceLinkBrhNjmp 配置不使用这些接口域。
      - start: 161
        end: 170
        checkpoint: CK-FLUSH-CANCEL
        reason: 定义 RedirectLevel flushAfter/flush 编码，是 flush 输入语义和取消范围的来源线索。
      - start: 171
        end: 270
        checkpoint: IGNORE
        reason: SparseVec 与异常稀疏向量工具代码，不属于本 DUT 队列行为。
      - start: 271
        end: 370
        checkpoint: IGNORE
        reason: 继续实现 SparseVec/异常向量辅助类，不在当前队列功能域内。
      - start: 371
        end: 470
        checkpoint: IGNORE
        reason: 包含 SparseVec 尾部和 PMAMode 权限编码，均不由本 DUT 解释或输出。
      - start: 471
        end: 570
        checkpoint: IGNORE
        reason: 定义向量 vset、除法、LSU 等未启用操作类型，属于上游解码域。
      - start: 571
        end: 581
        checkpoint: IGNORE
        reason: 定义 BTBtype 编码，不由本 DUT 的发射/唤醒逻辑消费。
      - start: 582
        end: 640
        checkpoint: CK-DEQ-PAYLOAD
        reason: 定义 SelImm 立即数选择编码及映射；DUT 需要原样保留 selImm 和相应 imm payload。
      - start: 641
        end: 696
        checkpoint: IGNORE
        reason: 定义 uop 拆分类型编码，属于上游解码与拆包职责，不由本 DUT 解释。
      - start: 697
        end: 796
        checkpoint: IGNORE
        reason: 定义异常编号、别名和优先级，属于 ROB/异常处理域；本 DUT 不负责异常仲裁。
      - start: 797
        end: 820
        checkpoint: IGNORE
        reason: 异常集合和 package 结束符，不含本 DUT 的队列行为约束。
  - path: IssueQueueAluCsrFenceLinkBrhNjmp/verification.md
    lines:
      - start: 1
        end: 21
        checkpoint: IGNORE
        reason: 验证草稿和接入状态，明确尚未实现真实 DUT 环境、合法激励、oracle、checker 或覆盖；不构成已确认行为或已有 PASS 证据。
```
