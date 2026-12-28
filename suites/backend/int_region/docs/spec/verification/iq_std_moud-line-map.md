
# IssueQueueStdMoud line_map

```yaml
kind: line_map
dut: "IssueQueueStdMoud"
sources:
- path: IssueQueueStdMoud/FuType.scala.md
  lines:
  - start: 1
    end: 14
    checkpoint: IGNORE
    reason: 来源版本声明、文件名与导入语句不定义本 DUT 的独立行为合同
  - start: 15
    end: 61
    checkpoint: CK-ISSUE-ELIGIBLE
    reason: FuType one-hot 类型集合界定可送入本固定 store-data IQ 的合法功能类型
  - start: 62
    end: 108
    checkpoint: CK-ISSUE-ELIGIBLE
    reason: 发射组与 deq 端口功能类型划分说明队列调度资格
  - start: 109
    end: 121
    checkpoint: CK-ISSUE-ELIGIBLE
    reason: 延迟与功能类型集合辅助定义支持发射合法性判断
  - start: 122
    end: 128
    checkpoint: IGNORE
    reason: 仅为 FuType UInt 位宽和构造辅助函数，不产生 DUT 行为约束
  - start: 129
    end: 184
    checkpoint: CK-ISSUE-ELIGIBLE
    reason: 功能类型谓词定义本固定配置接受的 store/相关类型域
  - start: 185
    end: 211
    checkpoint: IGNORE
    reason: 调试名称映射、Scala 结束符和代码围栏不影响硬件功能
- path: IssueQueueStdMoud/Opcode.scala.md
  lines:
  - start: 1
    end: 19
    checkpoint: IGNORE
    reason: 来源声明和 Scala 导入不约束 IssueQueue 行为
  - start: 20
    end: 91
    checkpoint: IGNORE
    reason: 通用 opcode 注册与别名仅整理上游编码，不是本 DUT 独立合同
  - start: 92
    end: 191
    checkpoint: IGNORE
    reason: 整数、分支和跳转 opcode 编码不属于本固定 store-data IQ 的合法功能类型
  - start: 192
    end: 291
    checkpoint: IGNORE
    reason: 分支与跳转 opcode 编码不属于本固定 store-data IQ 的合法功能类型
  - start: 292
    end: 319
    checkpoint: IGNORE
    reason: 链接与跳转 opcode 编码不属于本固定 store-data IQ 的合法功能类型
  - start: 320
    end: 352
    checkpoint: IGNORE
    reason: 乘除 opcode 编码不属于 store-data IQ 的合法功能类型
  - start: 353
    end: 446
    checkpoint: CK-PAYLOAD
    reason: LSU 尺寸和操作编码是 store-data 指令 fuOpType 的上游取值参考，DUT 应原样保留
  - start: 447
    end: 546
    checkpoint: IGNORE
    reason: load opcode 定义属于 load 侧生产者，不由 store-data IssueQueue 调度
  - start: 547
    end: 589
    checkpoint: IGNORE
    reason: load opcode 定义属于 load 侧生产者，不由 store-data IssueQueue 调度
  - start: 590
    end: 689
    checkpoint: CK-PAYLOAD
    reason: store opcode 定义给出本 IQ 接受并转发 fuOpType 的合法编码范围
  - start: 690
    end: 789
    checkpoint: CK-PAYLOAD
    reason: store/AMO opcode 编码继续定义本 IQ 可透传的上游编码域
  - start: 790
    end: 877
    checkpoint: CK-PAYLOAD
    reason: AMO/LSU 组合编码与 store-data 透传字段相关
  - start: 878
    end: 977
    checkpoint: IGNORE
    reason: CSR、fence、BKU 和 FP 除零配置不属于本固定 store-data IQ 类型域
  - start: 978
    end: 1077
    checkpoint: IGNORE
    reason: 向量 opcode 定义不影响受验固定 store-data 端口
  - start: 1078
    end: 1177
    checkpoint: IGNORE
    reason: 向量 opcode、类型别名和通用 UI 工具不影响受验固定端口的硬件行为
  - start: 1178
    end: 1183
    checkpoint: IGNORE
    reason: 文件尾部和代码围栏不属于功能行为
- path: IssueQueueStdMoud/README.md
  lines:
  - start: 1
    end: 2
    checkpoint: CK-IDENTITY
    reason: 材料标题和基线标识对应本次固定实例
  - start: 3
    end: 4
    checkpoint: CK-IDENTITY
    reason: 交付目标强调先合同后实现且历史 PASS 不代表当前完成，限定本次硬件身份与结论范围
- path: IssueQueueStdMoud/chisel.md
  lines:
  - start: 1
    end: 18
    checkpoint: IGNORE
    reason: 来源声明、代码围栏和导入不定义行为
  - start: 19
    end: 23
    checkpoint: CK-ENQ-ACCEPT
    reason: Interface 声明 enq 握手与 flush 输入
  - start: 24
    end: 31
    checkpoint: CK-RESPONSE
    reason: Interface 声明发射后 og0/og1/s0/s1 等响应输入
  - start: 32
    end: 45
    checkpoint: CK-SOURCE-READY
    reason: Interface 声明写回/唤醒依赖与 wakeupToLRQ 输出
  - start: 46
    end: 54
    checkpoint: CK-CANCEL
    reason: Interface 声明 og0/og1/load cancel 与可选配置接口
  - start: 55
    end: 70
    checkpoint: CK-PAYLOAD
    reason: Interface 声明 deqDelay、deqOg1Payload 和可观察输出
  - start: 71
    end: 99
    checkpoint: CK-IDENTITY
    reason: 实例类、固定参数上限和 IO 构造确定本配置身份
  - start: 100
    end: 103
    checkpoint: IGNORE
    reason: 仅性能调试计数更新，不属于顶层功能输出
  - start: 104
    end: 180
    checkpoint: CK-CANCEL
    reason: wakeup queue 的 flush/load cancel/og0Fail 组合定义取消行为
  - start: 181
    end: 257
    checkpoint: CK-ISSUE-ELIGIBLE
    reason: 定义条目有效、issued、canIssue 及发射资格信号
  - start: 258
    end: 284
    checkpoint: CK-PAYLOAD
    reason: 定义发射所选条目的 payload、loadDependency 和 exuSources 汇聚
  - start: 285
    end: 306
    checkpoint: CK-CANCEL
    reason: 定义跨调度器唤醒延迟及 load cancel 对唤醒的抑制
  - start: 307
    end: 359
    checkpoint: CK-ENQ-ACCEPT
    reason: 将入队 valid 和状态/payload 组装到 entries
  - start: 360
    end: 419
    checkpoint: CK-RESPONSE
    reason: 连接响应、发射选择结果、唤醒和取消到 entries
  - start: 420
    end: 466
    checkpoint: CK-ISSUE-ELIGIBLE
    reason: 按功能类型与 busy mask 计算每个 deq 端口可发射条目
  - start: 467
    end: 559
    checkpoint: CK-ORDER
    reason: 定义 deq 端口选择的最老条目与 cross-class 优先级
  - start: 560
    end: 595
    checkpoint: CK-ORDER
    reason: 继续定义 simple/comp/enq 年龄选择与唯一 deq 选择结果
  - start: 596
    end: 695
    checkpoint: CK-RESPONSE
    reason: 定义 busy table 对发射成功/失败响应的更新和发射响应输入
  - start: 696
    end: 758
    checkpoint: CK-RESPONSE
    reason: 定义写回 busy 表读取及响应反馈对后续发射资格的影响
  - start: 759
    end: 851
    checkpoint: CK-CANCEL
    reason: 定义 wakeup queue 的入队、flush、load cancel 和异常数据路径
  - start: 852
    end: 928
    checkpoint: CK-PAYLOAD
    reason: 生成 deqBeforeDly、deqDelay 和各字段取值
  - start: 929
    end: 949
    checkpoint: CK-WAKEUP-LRQ
    reason: 定义 store-data 发射到 LRQ 唤醒有效和 sqIdx 的时序
  - start: 950
    end: 967
    checkpoint: CK-CANCEL
    reason: 定义 og0Cancel/ldCancel 的 LRQ 唤醒取消时序
  - start: 968
    end: 1001
    checkpoint: IGNORE
    reason: 固定顶层未导出 wakeupToIQ 相关端口，该分支不作为本实例可观察义务
  - start: 1002
    end: 1062
    checkpoint: CK-ENQ-READY
    reason: 定义队列下一状态、容量和共享 enqReady 计算
  - start: 1063
    end: 1160
    checkpoint: IGNORE
    reason: 性能计数器与统计断言不属于顶层功能端口验证
  - start: 1161
    end: 1176
    checkpoint: IGNORE
    reason: 性能计数尾部与代码围栏不属于功能行为
- path: IssueQueueStdMoud/design.md
  lines:
  - start: 1
    end: 19
    checkpoint: IGNORE
    reason: 标题、TODO 和待设计确认声明不提供可执行行为要求
  - start: 20
    end: 30
    checkpoint: CK-IDENTITY
    reason: 切分身份、生成顶层、源码位置和实例样本定义本次受验对象
- path: IssueQueueStdMoud/package.scala.md
  lines:
  - start: 1
    end: 37
    checkpoint: IGNORE
    reason: 来源声明、许可证和导入不约束本 DUT 行为
  - start: 38
    end: 63
    checkpoint: CK-SOURCE-READY
    reason: SrcType 编码定义 imm/xp/fp 与位含义，可供源字段和唤醒条件映射
  - start: 64
    end: 73
    checkpoint: CK-SOURCE-READY
    reason: SrcState 编码定义 busy=0/rdy=1
  - start: 74
    end: 76
    checkpoint: CK-PAYLOAD
    reason: FuOpType 是 package 中 Opcode 的类型别名，对应 deq 透传字段
  - start: 77
    end: 133
    checkpoint: IGNORE
    reason: 向量 load/store 操作编码不由本固定 store-data IssueQueue 消费
  - start: 134
    end: 148
    checkpoint: IGNORE
    reason: IF2Vector 编码与本 DUT 端口无连接
  - start: 149
    end: 160
    checkpoint: IGNORE
    reason: CommitType 属于提交阶段，不在本 DUT 端口
  - start: 161
    end: 169
    checkpoint: CK-FLUSH
    reason: RedirectLevel 定义 level=1 包含自身刷新、level=0 仅之后刷新
  - start: 170
    end: 216
    checkpoint: IGNORE
    reason: 通用 SparseVec 辅助结构不约束当前固定队列
  - start: 217
    end: 316
    checkpoint: IGNORE
    reason: 异常稀疏向量工具不属于 IssueQueueStdMoud 端口
  - start: 317
    end: 382
    checkpoint: IGNORE
    reason: 异常稀疏向量辅助对象不属于 IssueQueueStdMoud 端口
  - start: 383
    end: 427
    checkpoint: IGNORE
    reason: PMA 模式定义不连接本 DUT
  - start: 428
    end: 492
    checkpoint: IGNORE
    reason: VSET opcode 分类不属于 store-data IQ
  - start: 493
    end: 525
    checkpoint: IGNORE
    reason: 分支与除法操作辅助定义不由 IssueQueue 语义使用
  - start: 526
    end: 572
    checkpoint: IGNORE
    reason: BKU 操作类型不属于本固定端口类型域
  - start: 573
    end: 581
    checkpoint: IGNORE
    reason: BTBtype 与当前发射队列接口无关
  - start: 582
    end: 640
    checkpoint: IGNORE
    reason: 指令立即数选择不由 IssueQueue 解释
  - start: 641
    end: 696
    checkpoint: IGNORE
    reason: UopSplitType 属于拆分编码，不由本 DUT 输出
  - start: 697
    end: 796
    checkpoint: IGNORE
    reason: 异常编号定义不属于 IssueQueueStdMoud 责任边界
  - start: 797
    end: 820
    checkpoint: IGNORE
    reason: 异常集合和文件尾部不属于 IssueQueueStdMoud 责任边界
- path: IssueQueueStdMoud/verification.md
  lines:
  - start: 1
    end: 16
    checkpoint: IGNORE
    reason: 草稿、TODO 和模板表尚未提供需求或独立 oracle
  - start: 17
    end: 21
    checkpoint: CK-IDENTITY
    reason: 接入状态确认逻辑身份并明确当前未实现环境、oracle、checker 或覆盖，限定本轮身份与未完成边界
```
