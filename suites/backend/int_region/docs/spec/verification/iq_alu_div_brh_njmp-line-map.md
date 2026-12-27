
# IssueQueueAluDivBrhNjmp 来源逐行映射

## 关联与残余

本映射覆盖 `ut_project/results/input_inventory.json` 盘点的 7 份 provided 文本，行号均为本轮原始文件物理行。同一原文中的多个独立承诺在正文和设计规格中分别分析；范围映射只表示该段材料用于对应 CK 的语义核对，不代表 CK 已执行或已验证。与本 DUT 当前提取配置无关、仅提供全芯片背景的 opcode、vector 和性能代码区间明确标为 `IGNORE`。

```yaml
kind: line_map
dut: IssueQueueAluDivBrhNjmp
sources:
  - path: IssueQueueAluDivBrhNjmp/FuType.scala.md
    lines:
      - start: 1
        end: 14
        checkpoint: IGNORE
        reason: 来源文件头与工具说明，不含本实例应实现的增量行为
      - start: 15
        end: 114
        checkpoint: CK-FU-PORT
        reason: FuType 枚举前段定义整数功能类型和调度相关类型，为四类执行单元的端口限定提供上下文
      - start: 115
        end: 211
        checkpoint: CK-FU-PORT
        reason: FuType 分类与 isAlu/isBrh/isJump/isUncertain 等辅助判定，为四类功能类型和端口限定提供上下文；是否属于本实例以实际闭包为准
  - path: IssueQueueAluDivBrhNjmp/Opcode.scala.md
    lines:
      - start: 1
        end: 10
        checkpoint: IGNORE
        reason: 上游文件来源与版权/导入头，不定义本 DUT 行为
      - start: 11
        end: 110
        checkpoint: CK-DEQ-PAYLOAD
        reason: 列出整数 ALU opcode 编码，用于确认经 IssueQueue 携带的 fuOpType 合法域和逐字段保持
      - start: 111
        end: 210
        checkpoint: CK-DEQ-PAYLOAD
        reason: 列出 Bru/Jmp/Div 等整数 opcode 编码，用于确认经 IssueQueue 携带的 fuOpType 合法域和逐字段保持
      - start: 211
        end: 300
        checkpoint: CK-DEQ-PAYLOAD
        reason: 继续列出整数 ALU/Bru/Jmp/Div opcode 编码，用于确认经 IssueQueue 携带的 fuOpType 合法域和逐字段保持
      - start: 301
        end: 400
        checkpoint: IGNORE
        reason: 非本实例四类整数执行单元所需的 opcode 背景，当前切点不通过该分支产生功能承诺
      - start: 401
        end: 500
        checkpoint: IGNORE
        reason: 非本实例四类整数执行单元所需的 opcode 背景，当前切点不通过该分支产生功能承诺
      - start: 501
        end: 600
        checkpoint: IGNORE
        reason: 非本实例四类整数执行单元所需的 opcode 背景，当前切点不通过该分支产生功能承诺
      - start: 601
        end: 700
        checkpoint: IGNORE
        reason: 非本实例四类整数执行单元所需的 opcode 背景，当前切点不通过该分支产生功能承诺
      - start: 701
        end: 800
        checkpoint: IGNORE
        reason: 非本实例四类整数执行单元所需的 opcode 背景，当前切点不通过该分支产生功能承诺
      - start: 801
        end: 900
        checkpoint: IGNORE
        reason: 非本实例四类整数执行单元所需的 opcode 背景，当前切点不通过该分支产生功能承诺
      - start: 901
        end: 1000
        checkpoint: IGNORE
        reason: opcode trait/UopInfo 派生逻辑属于上游 decoder/rename 合同，不是本实例队列状态行为
      - start: 1001
        end: 1100
        checkpoint: IGNORE
        reason: opcode trait/UopInfo 派生逻辑属于上游 decoder/rename 合同，不是本实例队列状态行为
      - start: 1101
        end: 1183
        checkpoint: IGNORE
        reason: opcode trait/UopInfo 派生逻辑属于上游 decoder/rename 合同，不是本实例队列状态行为
  - path: IssueQueueAluDivBrhNjmp/README.md
    lines:
      - start: 1
        end: 4
        checkpoint: IGNORE
        reason: 任务对象、基线及验收提醒元数据，不增加额外端口行为要求
  - path: IssueQueueAluDivBrhNjmp/chisel.md
    lines:
      - start: 1
        end: 18
        checkpoint: IGNORE
        reason: 源码来源与导入头，不定义本 DUT 的独立功能承诺
      - start: 19
        end: 70
        checkpoint: CK-DEQ-PAYLOAD
        reason: IssueQueueIO 定义真实输入输出类型和分组，是 deqDelay/deqOg1Payload 及响应的可观察接口来源
      - start: 71
        end: 170
        checkpoint: CK-WAKEUP
        reason: 模块层次、延迟队列与 flushFunc，为 wakeup 队列、远程 wakeup 来源和取消路径提供设计意图
      - start: 171
        end: 180
        checkpoint: CK-WAKEUP
        reason: MultiWakeupQueue 实例构造，明确实例化 wakeup 队列及其配置参数
      - start: 181
        end: 280
        checkpoint: CK-AGE-ORDER
        reason: entries 有效/已发射状态与候选选择信号，用于推导发射资格和年龄选择检查
      - start: 281
        end: 380
        checkpoint: CK-ENQ-ADMISSION
        reason: enq 选择、entries 连接、源状态和载荷初值定义入队准入及保存
      - start: 381
        end: 420
        checkpoint: CK-SRC-READY
        reason: wakeup 路由与 enq.valid/ready 接受关系，用于核对源解除阻塞和合法握手
      - start: 421
        end: 480
        checkpoint: CK-FU-PORT
        reason: deqCanAcceptVec 按功能类型限制两个出队通道，是通道映射的直接设计意图
      - start: 481
        end: 580
        checkpoint: CK-AGE-ORDER
        reason: 两个 deq 通道的年龄选择与候选互斥规则
      - start: 581
        end: 596
        checkpoint: CK-AGE-ORDER
        reason: 单/双通道候选选择最终有效位和 OH 向量
      - start: 597
        end: 680
        checkpoint: IGNORE
        reason: busy-table 逻辑在本次导出顶层未保留相关端口，实际实例中间 mergeFuBusy 等价于 canIssue；不能据此检查未导出功能
      - start: 681
        end: 760
        checkpoint: IGNORE
        reason: blueprint 的 WB busy-table 读取在本实例顶层没有对应输出/输入，不计作本轮功能覆盖
      - start: 761
        end: 860
        checkpoint: CK-WAKEUP
        reason: wakeup queue 入队、uncertain/固定延迟与特殊产生格式，用于 wakeup 侧带和取消检查
      - start: 861
        end: 928
        checkpoint: CK-DEQ-PAYLOAD
        reason: deqBeforeDly 与 deqDelay 组装，定义发射载荷字段、有效条件和延后一拍
      - start: 929
        end: 1002
        checkpoint: CK-WAKEUP
        reason: wakeupToIQ 的延迟传播、复制字段和 rcDest 组合，是 wakeup 检查的直接来源
      - start: 1003
        end: 1069
        checkpoint: CK-COUNTER
        reason: validCntDeqVec 的计数、已发射/最终响应扣减及 ready 空间判定
      - start: 1070
        end: 1169
        checkpoint: IGNORE
        reason: XSPerf 性能计数器代码未保留为本次顶层功能端口，不能算作本 DUT 功能检查
      - start: 1170
        end: 1176
        checkpoint: IGNORE
        reason: IssueQueueMemBundle 尾部定义属于非本实例内存端口分支，当前导出未使用
  - path: IssueQueueAluDivBrhNjmp/design.md
    lines:
      - start: 1
        end: 19
        checkpoint: IGNORE
        reason: 草稿状态和 TODO 说明，尚无独立接口合同内容
      - start: 20
        end: 30
        checkpoint: CK-ENQ-CAPACITY
        reason: 记录逻辑身份、源码切点、顶层名和实例样本，用于确认当前导出配置与对象边界
  - path: IssueQueueAluDivBrhNjmp/package.scala.md
    lines:
      - start: 1
        end: 38
        checkpoint: IGNORE
        reason: 包级版权与导入头，不定义本 DUT 队列行为
      - start: 39
        end: 73
        checkpoint: CK-SRC-READY
        reason: SrcType 与 SrcState 编码定义合法源种类以及 immediate/zero/reg/busy/rdy 状态，是源就绪 oracle 来源
      - start: 74
        end: 173
        checkpoint: IGNORE
        reason: vector load/store 编码不属于本 Alu/Div/Brh/Njmp 整数发射队列当前功能路径
      - start: 174
        end: 273
        checkpoint: IGNORE
        reason: vector load/store 编码不属于本 Alu/Div/Brh/Njmp 整数发射队列当前功能路径
      - start: 274
        end: 373
        checkpoint: IGNORE
        reason: uop split 等编码属于上游 decoder 合同，不定义本实例队列行为
      - start: 374
        end: 473
        checkpoint: IGNORE
        reason: uop split 等编码属于上游 decoder 合同，不定义本实例队列行为
      - start: 474
        end: 573
        checkpoint: IGNORE
        reason: 非本实例所需的向量/AMO 元数据定义，当前顶层不消费该合同
      - start: 574
        end: 673
        checkpoint: IGNORE
        reason: 非本实例所需的向量/AMO 元数据定义，当前顶层不消费该合同
      - start: 674
        end: 773
        checkpoint: IGNORE
        reason: 其它 UopSplit/Exception 元数据，当前 Instance IO 未携带这些分支行为
      - start: 774
        end: 820
        checkpoint: IGNORE
        reason: 异常优先级与包辅助定义，不属于本实例队列切点的行为合同
  - path: IssueQueueAluDivBrhNjmp/verification.md
    lines:
      - start: 1
        end: 21
        checkpoint: IGNORE
        reason: 当前原文仅为尚未实现验证的骨架与历史接入提醒，不含已确认功能承诺
```
