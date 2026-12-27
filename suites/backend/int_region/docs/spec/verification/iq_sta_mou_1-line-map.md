
# IssueQueueStaMou_1 来源逐行映射

## 关联与残余

本次对输入盘点登记的全部 7 份文本资料按物理行建立映射。`IGNORE` 只表示该行不包含本 DUT 的独立行为或接口约束，不表示其中的外部模块、性能统计或未导出接口已经得到验证。当前资料没有可供 `confirmed` 使用的完整协议合同；`chisel.md` 首行也明确要求另行补充独立协议预期。

```yaml
kind: line_map
dut: IssueQueueStaMou_1
sources:
  - path: IssueQueueStaMou_1/README.md
    lines:
      - start: 1
        end: 4
        checkpoint: IGNORE
        reason: 仅为对象标题、任务基线、验证任务描述和基线验收提示；没有具体端口、时序或功能约束，实际范围已在设计规格中另行约定
  - path: IssueQueueStaMou_1/design.md
    lines:
      - start: 1
        end: 30
        checkpoint: IGNORE
        reason: 草稿状态、TODO、切分身份和历史绑定样本；明确说明接口、合法域与独立行为合同仍待评审，未形成可执行行为要求
  - path: IssueQueueStaMou_1/verification.md
    lines:
      - start: 1
        end: 21
        checkpoint: IGNORE
        reason: 空白验证草稿与接入状态说明；没有已定义场景、独立预期或可检查合同
  - path: IssueQueueStaMou_1/FuType.scala.md
    lines:
      - start: 1
        end: 100
        checkpoint: CK-ELIG
        reason: 9b0eeb0a5 FuType 定义及枚举顺序给出 stu/mou 与调度辅助分类；线 1 同时提示仅内部编码且须核对实际 producer
      - start: 101
        end: 112
        checkpoint: CK-WAKEUP
        reason: FuType latency 辅助函数为 0 延迟与唤醒分类提供设计意图线索
      - start: 113
        end: 185
        checkpoint: CK-ELIG
        reason: FuType 集合与属性函数界定 store/AMO 及相邻执行类型，是本配置合法输入 FuType 的候选依据
      - start: 186
        end: 211
        checkpoint: IGNORE
        reason: 仅函数名称展示映射和代码围栏，不增加本 DUT 行为约束
  - path: IssueQueueStaMou_1/Opcode.scala.md
    lines:
      - start: 1
        end: 91
        checkpoint: IGNORE
        reason: 源码元信息、导入、opcode 列表打印和通用类型别名；不含 StaMou 接口行为
      - start: 92
        end: 191
        checkpoint: IGNORE
        reason: ALU opcode 编码，不属于当前 Sta/Mou 队列合法 FuType 域
      - start: 192
        end: 291
        checkpoint: IGNORE
        reason: ALU/分支 opcode 编码，不属于当前 Sta/Mou 队列合法 FuType 域
      - start: 292
        end: 352
        checkpoint: IGNORE
        reason: link/jump/mul/div 等 opcode 编码，不属于当前 Sta/Mou 队列合法 FuType 域
      - start: 353
        end: 446
        checkpoint: CK-ELIG
        reason: LSU size、uopStore/uopCbo 与共用编码工具刻画 store/AMO 合法编码域
      - start: 447
        end: 546
        checkpoint: IGNORE
        reason: load opcode 定义；当前 slice 的 deq 仅接受 stu/mou，load 不进入本 DUT 合法域
      - start: 547
        end: 589
        checkpoint: IGNORE
        reason: load opcode 定义的其余编码与辅助操作，不属于当前 Sta/Mou 合法域
      - start: 590
        end: 689
        checkpoint: CK-ELIG
        reason: StuOpcodes 定义普通 store、CBO 与字段编码，是 CK-ELIG 和 CK-PAYLOAD 的合法 opcode 来源
      - start: 690
        end: 789
        checkpoint: CK-ELIG
        reason: AmoOpcodes 定义 AMO 操作、大小和并发 trait，是 mou 合法 opcode 来源
      - start: 790
        end: 858
        checkpoint: CK-ELIG
        reason: AMO 辅助编码与完成属性，继续约束合法 mou 输入域
      - start: 859
        end: 877
        checkpoint: CK-ELIG
        reason: Ldu/Stu/Amo 实例及 LsuOpcodes 组合，确认 store/AMO 编码集合边界
      - start: 878
        end: 977
        checkpoint: IGNORE
        reason: CSR、fence、BKU 等 opcode 定义，不属于本 Sta/Mou slice 的合法 FuType 域
      - start: 978
        end: 1077
        checkpoint: IGNORE
        reason: 浮点/向量 opcode 定义，不属于本 Sta/Mou slice 的合法 FuType 域
      - start: 1078
        end: 1177
        checkpoint: IGNORE
        reason: opcode 元数据构造方法与辅助字段，无本 DUT 新行为
      - start: 1178
        end: 1183
        checkpoint: IGNORE
        reason: 代码围栏与文件尾部，无行为约束
  - path: IssueQueueStaMou_1/chisel.md
    lines:
      - start: 1
        end: 18
        checkpoint: IGNORE
        reason: 源码版本提示、package/import 声明；明确设计意图不能替代独立协议预期
      - start: 19
        end: 21
        checkpoint: CK-FLUSH
        reason: IssueQueueIO 的 flush Redirect 输入声明
      - start: 22
        end: 22
        checkpoint: CK-ENQ
        reason: IssueQueueIO 的双 enq DecoupledIO 声明
      - start: 23
        end: 31
        checkpoint: CK-ISSUE-RESP
        reason: IssueQueueIO 的 og0/og1/og2/s0/s1/s2/sn 响应端口族声明
      - start: 32
        end: 46
        checkpoint: CK-WAKEUP
        reason: 忙表、WB/IQ 与延迟唤醒、取消及 VL 相关输入声明
      - start: 47
        end: 53
        checkpoint: CK-WAKEUP
        reason: og/load cancel、reg-cache 替换和 mem 选项的 IO 声明
      - start: 54
        end: 55
        checkpoint: IGNORE
        reason: wakeupToIQ 与 wakeupToLRQCancel 声明；当前生成顶层未导出这些端口
      - start: 56
        end: 57
        checkpoint: CK-VALID-COUNT
        reason: validCntDeqVec 输出声明
      - start: 58
        end: 66
        checkpoint: IGNORE
        reason: valid/issued/fuType/canIssue/srcReady 等性能或调试观察端口；当前生成顶层未导出
      - start: 67
        end: 70
        checkpoint: CK-PAYLOAD
        reason: deqDelay 与 deqOg1Payload 发射载荷接口声明
      - start: 71
        end: 104
        checkpoint: IGNORE
        reason: 模块名、参数断言、打印、IO 实例化与 debug 记分；没有独立约束
      - start: 105
        end: 181
        checkpoint: IGNORE
        reason: 子模块实例化、helper 函数、wakeup queue 及内部连接；其外部行为在后续具体块映射
      - start: 182
        end: 227
        checkpoint: CK-ELIG
        reason: busy-table 输入、enq 有效与 not-flush、条目有效/已发状态及请求定义
      - start: 228
        end: 308
        checkpoint: CK-WAKEUP
        reason: valid/deq 状态、loadDependency、wakeupFromIQ 传播和延迟唤醒处理
      - start: 309
        end: 359
        checkpoint: CK-ENQ
        reason: entries IO 连接、flush/enq 接受条件以及源状态和载荷写入
      - start: 360
        end: 366
        checkpoint: CK-ISSUE-RESP
        reason: og0/og1/og2/s0/s1/s2/sn 响应端口回接
      - start: 367
        end: 381
        checkpoint: CK-ARB
        reason: deq ready、deq 选择、年龄检测和 sub-deq 请求连接
      - start: 382
        end: 405
        checkpoint: CK-WAKEUP
        reason: wakeup/cancel 输入连接与条件装配
      - start: 406
        end: 415
        checkpoint: CK-ARB
        reason: simp deq 选择与 entries 发出的 fuType/deqEntry/cancel/age 结果
      - start: 416
        end: 466
        checkpoint: CK-ELIG
        reason: enq handshake、deq FuType 接受度和 canIssue/deqCanIssue 资格计算
      - start: 467
        end: 566
        checkpoint: CK-ARB
        reason: 单/双 deq 选择、年龄检测、comp/simp/enq 优先级和最终选择逻辑
      - start: 567
        end: 595
        checkpoint: CK-ARB
        reason: 最终 deq 选择与选择失效条件
      - start: 596
        end: 695
        checkpoint: IGNORE
        reason: busy-table 写入/读取和响应辅助连接；当前切分顶层未导出该接口，其行为不作为本 DUT 交付证据
      - start: 696
        end: 758
        checkpoint: IGNORE
        reason: 其余 busy-table 读取路径；当前切分顶层未导出该接口
      - start: 759
        end: 851
        checkpoint: CK-WAKEUP
        reason: 唤醒队列入队、不确定延迟和 flush/取消条件
      - start: 852
        end: 891
        checkpoint: CK-PAYLOAD
        reason: deqBeforeDly 有效条件和 deq/og1 payload 字段装配
      - start: 892
        end: 928
        checkpoint: CK-ISSUE-OUTPUT
        reason: deqDelay 寄存、输出有效/载荷以及 ready 对内部 ready 的影响
      - start: 929
        end: 933
        checkpoint: IGNORE
        reason: debug 输出保护及性能观察开关；当前生成顶层未导出 debug 端口
      - start: 934
        end: 968
        checkpoint: CK-LRQ-WAKEUP
        reason: Sta wakeupToLRQ 及取消的周期相位
      - start: 969
        end: 1002
        checkpoint: IGNORE
        reason: wakeupToIQ 生成；当前生成顶层未导出该端口族
      - start: 1003
        end: 1043
        checkpoint: CK-VALID-COUNT
        reason: enq ready 计数基础、issued 折扣与 validCntDeqVec 计算
      - start: 1044
        end: 1062
        checkpoint: CK-ENQ
        reason: 容量满判定和共享 enq ready 的生成
      - start: 1063
        end: 1162
        checkpoint: IGNORE
        reason: 性能计数和直方图统计（前半）；不是本 DUT 功能或独立预期依据
      - start: 1163
        end: 1170
        checkpoint: IGNORE
        reason: 性能统计尾部与类结束；不是本 DUT 功能或独立预期依据
      - start: 1171
        end: 1176
        checkpoint: IGNORE
        reason: MemBundle 附加定义与代码围栏，当前 slice 未使用 loadWakeUp 接口
  - path: IssueQueueStaMou_1/package.scala.md
    lines:
      - start: 1
        end: 37
        checkpoint: IGNORE
        reason: 源码元信息、package/import 和文件头，无具体 DUT 行为
      - start: 38
        end: 64
        checkpoint: CK-WAKEUP
        reason: SrcType 编码界定源操作数类型及立即数/寄存器分类，约束唤醒匹配与源语义
      - start: 65
        end: 74
        checkpoint: CK-ELIG
        reason: SrcState busy/rdy 编码直接约束发射资格
      - start: 75
        end: 76
        checkpoint: CK-PAYLOAD
        reason: FuOpType 类型别名对应发射载荷中的 fuOpType
      - start: 77
        end: 160
        checkpoint: IGNORE
        reason: 向量访存、向量寄存器类型和 commit 类型定义；当前 Sta/Mou slice 的导出载荷不使用这些完整字段族
      - start: 161
        end: 170
        checkpoint: CK-FLUSH
        reason: RedirectLevel 的 flushAfter/flush 编码直接约束 flush 级别
      - start: 171
        end: 270
        checkpoint: IGNORE
        reason: 稀疏异常向量与 PMA/异构元数据定义（前半），不是当前 IssueQueueStaMou slice 的输入行为
      - start: 271
        end: 370
        checkpoint: IGNORE
        reason: 稀疏异常向量辅助定义（中段），不是当前 IssueQueueStaMou slice 的输入行为
      - start: 371
        end: 418
        checkpoint: IGNORE
        reason: PMA 模式与稀疏异常辅助定义（尾段），不是当前 IssueQueueStaMou slice 的输入行为
      - start: 419
        end: 492
        checkpoint: IGNORE
        reason: CSR/vector opcode 类型别名，不属于当前 Sta/Mou 的 store/AMO 合法域
      - start: 493
        end: 523
        checkpoint: IGNORE
        reason: 分支与除法 opcode 类型别名，不属于当前 Sta/Mou 合法域
      - start: 524
        end: 525
        checkpoint: CK-PAYLOAD
        reason: LSUOpType 类型别名对应 store/AMO uop 的 fuOpType 来源
      - start: 526
        end: 581
        checkpoint: IGNORE
        reason: BKU/BTB 派生类型定义，不属于当前 Sta/Mou 接口行为
      - start: 582
        end: 640
        checkpoint: CK-PAYLOAD
        reason: SelImm 编码对应 enq/发射载荷中的 selImm 与立即数语义
      - start: 641
        end: 695
        checkpoint: IGNORE
        reason: uop 拆分类型；当前切分只保存既有 uop 载荷，不负责生成该字段
      - start: 696
        end: 795
        checkpoint: IGNORE
        reason: 异常号及其余常量（前半），不属于当前 DUT 的响应、发射或握手行为
      - start: 796
        end: 820
        checkpoint: IGNORE
        reason: 异常号尾部、文件结束与代码围栏，不属于当前 DUT 行为
```

## 映射结论与缺口

- 当前可直接支撑检查的原文集中在同基线的 `FuType.scala.md`、`Opcode.scala.md`、`chisel.md` 和 `package.scala.md`；它们给出编码与设计意图，但按资料自身声明和引导规则仍不能替代独立协议合同。
- `design.md` 与 `verification.md` 没有提供可执行合同；尤其 Redirect.needFlush、deqDelay ready 语义、issue response 阶段/冲突、`validCntDeqVec` 消费者折扣以及 32→12 位 immediate 裁剪仍需外部确认。
- 本映射仅证明物理行有处置。`IGNORE` 的未导出接口、忙表和性能计数不计为本 DUT 已验证范围；CK 中保留的 inferred/open 项在后续验证矩阵中必须继续显式处置。
