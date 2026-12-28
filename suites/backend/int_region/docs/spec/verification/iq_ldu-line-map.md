
# IssueQueueLdu 来源逐行映射

## 关联与残余

本映射覆盖输入盘点登记的 7 份 provided 文本的全部物理行，区间均不超过 100 行。映射只
说明来源行与检查点的关系，不代表这些检查点已经动态执行或通过；队列内部性能向量未导出、
flush/cancel/busy 合同缺失等残余仍按设计规格保留。

```yaml
kind: line_map
dut: IssueQueueLdu
sources:
  - path: IssueQueueLdu/FuType.scala.md
    lines:
      - start: 1
        end: 14
        checkpoint: IGNORE
        reason: 文件版本说明、包导入和类型声明，不包含本 DUT 的队列行为承诺
      - start: 15
        end: 71
        checkpoint: CK-DEQ
        reason: 功能类型枚举和整数类型集合定义 LDU 过滤及非 LDU 排除的语义背景
      - start: 72
        end: 108
        checkpoint: IGNORE
        reason: 调度分组辅助函数，属于上层调度组织，不直接规定本 DUT 的端口时序
      - start: 109
        end: 121
        checkpoint: CK-SOURCE-READY
        reason: 零延迟功能类型判定与源就绪/发射延迟语义相关
      - start: 122
        end: 211
        checkpoint: CK-DEQ
        reason: 功能类型谓词与名称映射用于识别 LDU 及其发射过滤条件
  - path: IssueQueueLdu/Opcode.scala.md
    lines:
      - start: 1
        end: 49
        checkpoint: IGNORE
        reason: 操作码集合总览和打印入口，不定义 IssueQueueLdu 的队列行为
      - start: 50
        end: 149
        checkpoint: IGNORE
        reason: 通用操作码编码，本 DUT 只消费解码后的 fuType/fuOpType 字段
      - start: 150
        end: 249
        checkpoint: IGNORE
        reason: 分支与算术操作码编码，不是本 DUT 的独立队列合同
      - start: 250
        end: 349
        checkpoint: IGNORE
        reason: 算术与跳转操作码编码，不直接规定队列接受或发射
      - start: 350
        end: 449
        checkpoint: IGNORE
        reason: 浮点与向量操作码背景，不构成 IssueQueueLdu 的队列承诺
      - start: 450
        end: 479
        checkpoint: CK-PAYLOAD
        reason: 标量与向量 load 操作码说明进入 LDU 队列的 payload 类别
      - start: 480
        end: 579
        checkpoint: IGNORE
        reason: 向量 load 与 difftest 编码辅助，未直接约束本 DUT 的导出字段
      - start: 580
        end: 679
        checkpoint: IGNORE
        reason: 向量/浮点操作码编码，DUT 仅透传已解码字段
      - start: 680
        end: 779
        checkpoint: IGNORE
        reason: 向量操作码编码，不构成队列调度行为
      - start: 780
        end: 867
        checkpoint: IGNORE
        reason: AMO/存储相关编码背景，本 DUT 不执行访存语义
      - start: 868
        end: 876
        checkpoint: CK-PAYLOAD
        reason: LSU 操作码组合将 load 字段归入本 DUT 接受的 uop 类别
      - start: 877
        end: 976
        checkpoint: IGNORE
        reason: CSR 与系统操作码编码，不是 LDU 队列行为
      - start: 977
        end: 1076
        checkpoint: IGNORE
        reason: 向量状态与操作码别名背景，未定义本 DUT 的队列时序
      - start: 1077
        end: 1176
        checkpoint: IGNORE
        reason: 操作码 trait 辅助方法，属于解码/上层资料
      - start: 1177
        end: 1183
        checkpoint: IGNORE
        reason: 文件尾部隐式转换，不包含队列功能要求
  - path: IssueQueueLdu/README.md
    lines:
      - start: 1
        end: 4
        checkpoint: IGNORE
        reason: 对象名、基线和验证任务概述，没有可独立判定的接口或时序条款
  - path: IssueQueueLdu/chisel.md
    lines:
      - start: 1
        end: 19
        checkpoint: CK-ENQ
        reason: IssueQueueIO 输入声明给出 enq/flush/response/wakeup 的实际接口边界
      - start: 20
        end: 39
        checkpoint: CK-ENQ
        reason: 入队、响应和 wakeup 输入端口声明，定义刺激与观察接口
      - start: 40
        end: 55
        checkpoint: CK-CANCEL
        reason: cancel、replaceRCIdx 和 memIO 接口声明对应取消及 wakeup 观察
      - start: 56
        end: 70
        checkpoint: CK-WAKEUP-OUT
        reason: 输出 wakeup、validCnt、deqDelay 与 deqOg1Payload 端口声明
      - start: 71
        end: 100
        checkpoint: CK-ENQ-CAPACITY
        reason: 参数约束说明 numEntries、numEnq、numSimp、numComp、numDeq 的容量边界
      - start: 101
        end: 118
        checkpoint: CK-BUSY-RESPONSE
        reason: 执行单元 busy-table 写读模块实例，关联响应门控检查
      - start: 119
        end: 180
        checkpoint: CK-FLUSH
        reason: wakeup queue flush 定义 redirect、load cancel 和 og 失败清理
      - start: 181
        end: 260
        checkpoint: CK-DEQ
        reason: 发射选择、源状态和 deq 信号准备
      - start: 261
        end: 340
        checkpoint: CK-ENQ
        reason: entries 入队连接把合法 enq 字段映射到内部状态和 payload
      - start: 341
        end: 417
        checkpoint: CK-PAYLOAD
        reason: 入队 payload/状态连接、响应和输出映射，定义字段保持义务
      - start: 418
        end: 467
        checkpoint: CK-DEQ
        reason: ready/valid 接受、可发射和 busy mask 过滤
      - start: 468
        end: 567
        checkpoint: CK-DEQ
        reason: oldest age detector 与发射选择策略
      - start: 568
        end: 667
        checkpoint: CK-DEQ
        reason: deq 选择结果和 busy-table 写入/响应连接
      - start: 668
        end: 757
        checkpoint: CK-BUSY-RESPONSE
        reason: 各类 busy-table 读屏蔽与发射门控
      - start: 758
        end: 851
        checkpoint: CK-WAKEUP-OUT
        reason: wakeup queue 输入、flush 和输出 wakeup 装载逻辑
      - start: 852
        end: 932
        checkpoint: CK-PAYLOAD
        reason: deqBeforeDly 到 deqDelay 的身份、payload、source 和寄存器输出
      - start: 933
        end: 1001
        checkpoint: CK-WAKEUP-OUT
        reason: LRQ 与 load IQ wakeup 输出时序及字段连接
      - start: 1002
        end: 1043
        checkpoint: CK-COUNT
        reason: valid/issued 计数与 validCntDeqVec 派生计算
      - start: 1044
        end: 1062
        checkpoint: CK-ENQ-CAPACITY
        reason: simple/others 满队列判定和 enqReady 寄存生成
      - start: 1063
        end: 1070
        checkpoint: CK-SOURCE-READY
        reason: 发射延迟查询与不确定功能类型的源就绪时序
      - start: 1071
        end: 1094
        checkpoint: IGNORE
        reason: 性能计数和直方图，不属于功能正确性承诺
      - start: 1095
        end: 1169
        checkpoint: IGNORE
        reason: 性能直方图统计，不是 DUT 队列行为判据
      - start: 1170
        end: 1176
        checkpoint: CK-WAKEUP-OUT
        reason: memIO loadWakeUp 输入 bundle 定义输出 wakeup 的刺激来源
  - path: IssueQueueLdu/design.md
    lines:
      - start: 1
        end: 19
        checkpoint: IGNORE
        reason: 草稿状态和 TODO 模板，没有已确认的接口或行为承诺
      - start: 20
        end: 30
        checkpoint: IGNORE
        reason: 旧基线切分和绑定元数据，且与任务目标 public-9b0eeb0a5 不一致，仅作版本冲突证据
  - path: IssueQueueLdu/package.scala.md
    lines:
      - start: 1
        end: 38
        checkpoint: IGNORE
        reason: 版权、导入和包声明，不包含队列功能约束
      - start: 39
        end: 73
        checkpoint: CK-SOURCE-READY
        reason: SrcType 与 SrcState 编码定义源类型和 busy/ready 状态语义
      - start: 74
        end: 173
        checkpoint: IGNORE
        reason: 向量 load/store 与数据类型编码，本 DUT 不执行其算术/访存语义
      - start: 174
        end: 273
        checkpoint: IGNORE
        reason: 向量类型编码背景，不直接约束队列端口
      - start: 274
        end: 373
        checkpoint: IGNORE
        reason: 操作数/功能单元枚举背景，不是本 DUT 的独立合同
      - start: 374
        end: 473
        checkpoint: IGNORE
        reason: 常量与编码辅助定义，未定义队列接受或发射时序
      - start: 474
        end: 573
        checkpoint: IGNORE
        reason: 体系结构编码与辅助类型，DUT 仅消费解码字段
      - start: 574
        end: 673
        checkpoint: IGNORE
        reason: 向量操作类型编码，不构成 IssueQueueLdu 行为要求
      - start: 674
        end: 773
        checkpoint: IGNORE
        reason: 异常编号和异常优先级常量，执行语义由上层/执行单元负责
      - start: 774
        end: 820
        checkpoint: IGNORE
        reason: 异常集合辅助函数，不属于本 DUT 队列验证范围
  - path: IssueQueueLdu/verification.md
    lines:
      - start: 1
        end: 16
        checkpoint: IGNORE
        reason: 验证草稿、TODO 与计划表骨架，没有可执行的检查点或行为判据
      - start: 17
        end: 21
        checkpoint: IGNORE
        reason: 接入状态和历史边界说明，不包含当前基线已确认的队列行为
```

## 未映射与复核说明

- 上述 `IGNORE` 均说明其为元数据、上层/ISA 编码、性能统计或尚未填写的草稿，不作为通过证据。
- `chisel.md` 是设计意图而非独立时序合同，因此其映射只建立检查点来源关联；`IQ-FLUSH`、
  `IQ-CANCEL`、`IQ-BUSY-RESPONSE` 等仍保持未确认/待补合同状态。
- 映射覆盖只核对物理行关联，不改变当前未执行场景的 `planned` 状态。
