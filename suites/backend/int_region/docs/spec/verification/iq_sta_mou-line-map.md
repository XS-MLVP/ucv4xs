
# IssueQueueStaMou 来源逐行映射

## 关联与残余

本表覆盖 `ut_project/results/input_inventory.json` 盘点的 7 份非空文本资料，按物理行分段。功能实现摘录和类型/编码资料映射到已声明检查点；纯草稿占位、版本元数据、性能计数器和不属于本 DUT 责任的编码定义标为 `IGNORE`。同一行包含多项承诺时，仍以对应 CK 的设计规格为准，不把映射本身当作硬件通过证据。

```yaml
kind: line_map
dut: IssueQueueStaMou
sources:
  - path: IssueQueueStaMou/README.md
    lines:
      - start: 1
        end: 4
        checkpoint: IGNORE
        reason: 仅包含标题、基线、任务入口和验收提醒，不含可判定 DUT 行为
  - path: IssueQueueStaMou/design.md
    lines:
      - start: 1
        end: 19
        checkpoint: IGNORE
        reason: 草稿占位和 TODO；没有可确认接口、时序或行为约束
      - start: 20
        end: 30
        checkpoint: IGNORE
        reason: 仅登记源码位置、实例样本、基线信息和未确认提醒，不构成功能点
  - path: IssueQueueStaMou/verification.md
    lines:
      - start: 1
        end: 16
        checkpoint: IGNORE
        reason: 验证草稿模板与空表，不是可执行行为资料
      - start: 17
        end: 21
        checkpoint: IGNORE
        reason: 仅记录尚未实现或未验证的接入状态和范围提醒
  - path: IssueQueueStaMou/FuType.scala.md
    lines:
      - start: 1
        end: 14
        checkpoint: IGNORE
        reason: 版本、源码路径、import 和对象声明，不含队列行为
      - start: 15
        end: 61
        checkpoint: CK-DEPENDENCY
        reason: FuType 枚举含 stu/mou 与其它功能类别，是 fuType 合法域和门控依据
      - start: 62
        end: 108
        checkpoint: CK-DEPENDENCY
        reason: 类别集合与分类辅助函数用于核对 stu/mou 选择语义
      - start: 109
        end: 160
        checkpoint: CK-DEPENDENCY
        reason: isMem、isLoadStore、isStore、isAMO 等函数定义队列接受域的编码含义
      - start: 161
        end: 188
        checkpoint: CK-DEPENDENCY
        reason: 其余 FuType 分类和 functionNameMap 是来源说明，支持分支身份和门控
      - start: 189
        end: 211
        checkpoint: IGNORE
        reason: 文件尾部的名称映射与对象结束，不增加队列行为
  - path: IssueQueueStaMou/Opcode.scala.md
    lines:
      - start: 1
        end: 3
        checkpoint: IGNORE
        reason: 版本和源码路径元数据
      - start: 4
        end: 20
        checkpoint: IGNORE
        reason: package、import 与环境声明，不含队列行为
      - start: 21
        end: 60
        checkpoint: CK-PAYLOAD
        reason: Opcode 主表及 apply/getWidth 说明 fuOpType/imm 的编码来源和宽度
      - start: 61
        end: 160
        checkpoint: IGNORE
        reason: 通用 opcode 集合定义，具体算术译码不由发射队列负责
      - start: 161
        end: 260
        checkpoint: IGNORE
        reason: 通用 opcode 位模式定义，队列只透传 fuOpType
      - start: 261
        end: 360
        checkpoint: IGNORE
        reason: 通用 opcode 位模式定义，不改变队列接受或发射规则
      - start: 361
        end: 460
        checkpoint: IGNORE
        reason: 通用 opcode 位模式定义，不改变队列接受或发射规则
      - start: 461
        end: 560
        checkpoint: IGNORE
        reason: 通用 opcode 位模式定义，不改变队列接受或发射规则
      - start: 561
        end: 660
        checkpoint: IGNORE
        reason: 向量和浮点 opcode 定义不属于 sta/mou 队列的本地行为
      - start: 661
        end: 760
        checkpoint: IGNORE
        reason: 向量与复杂 opcode 定义不属于 sta/mou 队列的本地行为
      - start: 761
        end: 860
        checkpoint: CK-PAYLOAD
        reason: AMOCAS 多 uop 编码和内存 opcode 定义提供被透传 payload 的来源背景
      - start: 861
        end: 960
        checkpoint: IGNORE
        reason: opcode 辅助方法与编码表，队列不执行其语义
      - start: 961
        end: 1060
        checkpoint: IGNORE
        reason: vset 和 opcode 辅助方法，超出本 DUT 责任边界
      - start: 1061
        end: 1160
        checkpoint: IGNORE
        reason: OpcodeUtil 字段和操作数辅助，队列本身只保存编码
      - start: 1161
        end: 1183
        checkpoint: IGNORE
        reason: 文件尾部 OpcodeUtil 结束，不含队列合同
  - path: IssueQueueStaMou/chisel.md
    lines:
      - start: 1
        end: 18
        checkpoint: IGNORE
        reason: 文件说明、package 和 imports，不含行为约束
      - start: 19
        end: 70
        checkpoint: CK-PAYLOAD
        reason: IssueQueueIO 暴露入队、发射、状态、flush/cancel/wakeup 和 payload 字段
      - start: 71
        end: 118
        checkpoint: IGNORE
        reason: 实例参数打印与静态调试配置，不定义 DUT 外部行为
      - start: 119
        end: 180
        checkpoint: CK-CANCEL
        reason: WakeupQueueFlush 定义 redirect、loadCancel 和回归失败清除语义
      - start: 181
        end: 218
        checkpoint: CK-ENQ
        reason: 入队 valid/ready、flush 抑制和寄存器状态连线
      - start: 219
        end: 277
        checkpoint: CK-ARB
        reason: valid/issued/canIssue/candidate 选择和 oldest 仲裁线网
      - start: 278
        end: 318
        checkpoint: CK-ENQ
        reason: simple/complete 入队选择与条目状态初始化
      - start: 319
        end: 399
        checkpoint: CK-PAYLOAD
        reason: 条目 srcStatus、payload、imm/og1 字段和 wakeup/response 连线
      - start: 400
        end: 419
        checkpoint: CK-WAKEUP
        reason: wakeup delayed、flush/cancel、deq 选择向量到 entry 的连接
      - start: 420
        end: 467
        checkpoint: CK-DEPENDENCY
        reason: deqCanAccept 依据 fuType 与 busy table 过滤可发射资格
      - start: 468
        end: 567
        checkpoint: CK-ARB
        reason: 单或双 dequeue 选择、age detector、simple/complete/enq 优先级
      - start: 568
        end: 596
        checkpoint: CK-ARB
        reason: 候选 oldest 选择与最终单发射选择
      - start: 597
        end: 696
        checkpoint: CK-CANCEL
        reason: deq response、busy table 写回及 failed/success 信号生成
      - start: 697
        end: 771
        checkpoint: CK-DEPENDENCY
        reason: WB busy table 读取和 wakeup 队列 flush/fail 条件
      - start: 772
        end: 851
        checkpoint: CK-WAKEUP
        reason: uncertain/I2F/F2I/Fdiv wakeup 入队与 LRQ 相关 wakeup 条件
      - start: 852
        end: 891
        checkpoint: CK-PAYLOAD
        reason: deq valid/fields、rfBankRen、fuType、robIdx、sources 和 payload 组装
      - start: 892
        end: 933
        checkpoint: CK-DEQ-HANDSHAKE
        reason: deqBeforeDly/deqDelay 寄存相位、fire 与下游 valid/bits 输出
      - start: 934
        end: 1002
        checkpoint: CK-DEQ-HANDSHAKE
        reason: store-address LRQ wakeup、load wakeup copy 与下一周期通知
      - start: 1003
        end: 1063
        checkpoint: CK-STATUS
        reason: valid/issued 计数、deq valid 余量、响应扣除和 enqReady 反压
      - start: 1064
        end: 1160
        checkpoint: IGNORE
        reason: 性能计数、延迟辅助和调试直方图，不影响功能判定
      - start: 1161
        end: 1176
        checkpoint: IGNORE
        reason: 性能循环结束及附加 mem bundle，不改变本层接口合同
  - path: IssueQueueStaMou/package.scala.md
    lines:
      - start: 1
        end: 38
        checkpoint: IGNORE
        reason: 许可证、package 和 import 元数据
      - start: 39
        end: 63
        checkpoint: CK-DEPENDENCY
        reason: SrcType 常量与判断函数界定来源类型和 dataSource 编码
      - start: 64
        end: 76
        checkpoint: CK-DEPENDENCY
        reason: SrcState ready/busy 编码直接支撑依赖就绪判断
      - start: 77
        end: 130
        checkpoint: IGNORE
        reason: Vldu 和 Vstu 等向量编码，不是本 sta/mou 队列的本地译码
      - start: 131
        end: 230
        checkpoint: IGNORE
        reason: 通用类别编码常量，队列只透传相关字段
      - start: 231
        end: 330
        checkpoint: IGNORE
        reason: opcode 和类型辅助常量，不改变队列合同
      - start: 331
        end: 430
        checkpoint: IGNORE
        reason: opcode 和类型辅助常量，不改变队列合同
      - start: 431
        end: 530
        checkpoint: IGNORE
        reason: opcode 和类型辅助常量，不改变队列合同
      - start: 531
        end: 630
        checkpoint: IGNORE
        reason: opcode 和类型辅助常量，不改变队列合同
      - start: 631
        end: 640
        checkpoint: IGNORE
        reason: UopSplitType 之前的通用枚举结尾
      - start: 641
        end: 696
        checkpoint: CK-PAYLOAD
        reason: UopSplitType 及 AMOCAS 分片标识解释 payload 中复杂 uop 身份
      - start: 697
        end: 796
        checkpoint: IGNORE
        reason: 异常号与优先级表，属于异常处理而不是发射队列
      - start: 797
        end: 820
        checkpoint: IGNORE
        reason: 异常集合辅助函数结束，不属于本 DUT 责任
```
