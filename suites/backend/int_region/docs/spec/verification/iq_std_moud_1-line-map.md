
# IssueQueueStdMoud_1 来源逐行映射

## 关联与残余

本映射覆盖 `input_inventory.json` 中 7 份启动时提供的 Markdown 文档。每个物理区间均指向已声明的检查点；纯任务元数据、绑定说明、未启用的通用编码或性能计数器标为 `IGNORE`。映射只证明来源行有处置，不证明对应检查点已经运行或通过。

```yaml
kind: line_map
dut: IssueQueueStdMoud_1
sources:
  - path: IssueQueueStdMoud_1/README.md
    lines:
      - start: 1
        end: 4
        checkpoint: IGNORE
        reason: 仅说明对象名称、基线和验证目标，不含独立接口或行为约束。
  - path: IssueQueueStdMoud_1/design.md
    lines:
      - start: 1
        end: 30
        checkpoint: IGNORE
        reason: 身份、切点与待确认草稿；没有完成的接口、合法域或行为合同，且未声称已验证。
  - path: IssueQueueStdMoud_1/verification.md
    lines:
      - start: 1
        end: 21
        checkpoint: IGNORE
        reason: 验证草稿与接入状态，不含可独立判定的功能承诺。
  - path: IssueQueueStdMoud_1/FuType.scala.md
    lines:
      - start: 1
        end: 14
        checkpoint: IGNORE
        reason: 源快照标识、许可证和导入，不是 DUT 行为约束。
      - start: 15
        end: 62
        checkpoint: CK-PAYLOAD
        reason: FuType 枚举定义 stu/mou 及 one-hot 编码，是合法 fuType 与公开 payload 的类型来源。
      - start: 63
        end: 121
        checkpoint: IGNORE
        reason: 调度器分组辅助函数；当前单出队实例只导出 stu/mou 位，不将其作为独立要求。
      - start: 122
        end: 139
        checkpoint: CK-PAYLOAD
        reason: FuType 宽度及整数类型判定辅助，用于核对编码域。
      - start: 140
        end: 150
        checkpoint: IGNORE
        reason: 其他 FU 分类辅助，不直接约束当前 stu/mou 实例。
      - start: 151
        end: 160
        checkpoint: CK-PAYLOAD
        reason: isMem、isLoadStore、isStore、isAMO 明确区分 ldu、stu 和 mou 的语义。
      - start: 161
        end: 185
        checkpoint: IGNORE
        reason: 其他算术/向量 FU 分类，不属于当前导出实例的合法类型。
      - start: 186
        end: 211
        checkpoint: CK-PAYLOAD
        reason: functionNameMap 含 stu/mou 名称映射，用于编码与调试字段身份核对。
  - path: IssueQueueStdMoud_1/package.scala.md
    lines:
      - start: 1
        end: 37
        checkpoint: IGNORE
        reason: 源快照标识、许可证和包导入。
      - start: 38
        end: 75
        checkpoint: CK-PAYLOAD
        reason: SrcType、SrcState 和 FuOpType 定义源操作数类型、忙/就绪编码及 opcode 别名。
      - start: 76
        end: 160
        checkpoint: IGNORE
        reason: 向量和提交类型定义，不用于当前 std store-data IQ 的导出行为。
      - start: 161
        end: 169
        checkpoint: CK-FLUSH-MATCH
        reason: RedirectLevel 定义 flushAfter/flush 编码，支撑 flush level 位合法域。
      - start: 170
        end: 269
        checkpoint: IGNORE
        reason: 通用类型辅助定义，与当前 DUT 公开行为无直接对应。
      - start: 270
        end: 369
        checkpoint: IGNORE
        reason: 通用数据结构辅助定义，与当前 DUT 公开行为无直接对应。
      - start: 370
        end: 469
        checkpoint: IGNORE
        reason: 通用数据结构辅助定义，与当前 DUT 公开行为无直接对应。
      - start: 470
        end: 569
        checkpoint: IGNORE
        reason: 通用数据结构辅助定义，与当前 DUT 公开行为无直接对应。
      - start: 570
        end: 669
        checkpoint: IGNORE
        reason: 通用数据结构辅助定义，与当前 DUT 公开行为无直接对应。
      - start: 670
        end: 769
        checkpoint: IGNORE
        reason: 通用数据结构辅助定义，与当前 DUT 公开行为无直接对应。
      - start: 770
        end: 820
        checkpoint: IGNORE
        reason: 通用数据结构辅助定义，与当前 DUT 公开行为无直接对应。
  - path: IssueQueueStdMoud_1/Opcode.scala.md
    lines:
      - start: 1
        end: 19
        checkpoint: IGNORE
        reason: 源快照标识、许可证和导入。
      - start: 20
        end: 60
        checkpoint: CK-PAYLOAD
        reason: Opcode 顶层定义与编码组入口，建立 FuOpType 的合法编码上下文。
      - start: 61
        end: 160
        checkpoint: IGNORE
        reason: 非 store/mou 的 opcode 分组和类型别名，不约束当前实例行为。
      - start: 161
        end: 260
        checkpoint: IGNORE
        reason: 非 store/mou 的 opcode 定义，不约束当前实例行为。
      - start: 261
        end: 352
        checkpoint: IGNORE
        reason: 通用 opcode trait/辅助定义，与当前 store-data IQ 的公开行为无直接对应。
      - start: 353
        end: 445
        checkpoint: CK-PAYLOAD
        reason: LsuTrait 定义 size、数据类型和 memory op 编码字段，是 stu/mou 的 fuOpType 合法域来源。
      - start: 446
        end: 545
        checkpoint: IGNORE
        reason: LduOpcodes 属于 load，不在当前实例合法 stu/mou 类型域内。
      - start: 546
        end: 589
        checkpoint: IGNORE
        reason: LduOpcodes 后续定义仍属于 load，不在当前实例合法 stu/mou 类型域内。
      - start: 590
        end: 689
        checkpoint: CK-PAYLOAD
        reason: StuOpcodes 定义 store 类合法 fuOpType，对应 fuType bit17。
      - start: 690
        end: 693
        checkpoint: CK-PAYLOAD
        reason: StuOpcodes 尾部定义，补充 store 类合法 fuOpType。
      - start: 694
        end: 793
        checkpoint: CK-PAYLOAD
        reason: AmoOpcodes 编码定义，对应 mou 类型 bit18 的合法域。
      - start: 794
        end: 893
        checkpoint: CK-PAYLOAD
        reason: AmoOpcodes 辅助定义，补充 mou 的编码和操作分类。
      - start: 894
        end: 962
        checkpoint: CK-PAYLOAD
        reason: AmoOpcodes 后续辅助定义，补充 mou 的编码和操作分类。
      - start: 963
        end: 1061
        checkpoint: IGNORE
        reason: 浮点、向量和其他 opcode 定义，不属于当前 stu/mou 实例。
      - start: 1062
        end: 1161
        checkpoint: IGNORE
        reason: OpcodeUtil 通用查询辅助，不直接定义当前 DUT 的公开行为。
      - start: 1162
        end: 1183
        checkpoint: IGNORE
        reason: OpcodeUtil 尾部辅助，不直接定义当前 DUT 的公开行为。
  - path: IssueQueueStdMoud_1/chisel.md
    lines:
      - start: 1
        end: 18
        checkpoint: IGNORE
        reason: 设计意图标识、许可证和导入。
      - start: 19
        end: 71
        checkpoint: CK-PAYLOAD
        reason: IssueQueueIO 定义 enq、flush、响应、wakeup、deqDelay 和 deqOg1Payload 的接口形态。
      - start: 72
        end: 103
        checkpoint: CK-CAPACITY
        reason: 模块参数和项数/端口数约束，支撑当前 16 项实例容量边界。
      - start: 104
        end: 203
        checkpoint: CK-WAKEUP
        reason: 唤醒队列、响应和 busy-table 模块连接，关联源就绪与重试路径。
      - start: 204
        end: 207
        checkpoint: CK-WAKEUP
        reason: wakeup/busy-table 初始化尾部，关联源就绪路径。
      - start: 208
        end: 214
        checkpoint: CK-ENQ-ACCEPT
        reason: 定义 s0 入队 valid/ready 与 flush 门控。
      - start: 215
        end: 314
        checkpoint: CK-ORDER
        reason: 定义 canIssue、最终出队选择以及进入 Entries 的选择信号。
      - start: 315
        end: 359
        checkpoint: CK-PAYLOAD
        reason: 将入队 payload 字段写入条目状态和 og1Payload。
      - start: 360
        end: 380
        checkpoint: CK-FLUSH-MATCH
        reason: 将响应、flush、出队选择和 oldest 选择信号接入 Entries。
      - start: 381
        end: 415
        checkpoint: CK-WAKEUP
        reason: 连接 WB/IQ wakeup、cancel 和 Entries 输出状态。
      - start: 416
        end: 515
        checkpoint: CK-ORDER
        reason: 定义 canIssue 过滤、每拍选择及复杂/简单/入队项优先级。
      - start: 516
        end: 532
        checkpoint: CK-ORDER
        reason: 复杂/简单/入队选择收尾逻辑，继续支撑年龄顺序。
      - start: 533
        end: 595
        checkpoint: CK-ORDER
        reason: 继续定义年龄检测和最终 deq 选择，包含每拍单发射约束。
      - start: 596
        end: 695
        checkpoint: CK-WAKEUP
        reason: busy-table 和 deq 响应连接，影响源就绪/发射资格。
      - start: 696
        end: 795
        checkpoint: CK-WAKEUP
        reason: 继续连接 busy-table 读、wakeup 和发射后的唤醒信息。
      - start: 796
        end: 852
        checkpoint: CK-WAKEUP
        reason: 定义 wakeupFromIQ/WB 后续唤醒队列处理。
      - start: 853
        end: 891
        checkpoint: CK-PAYLOAD
        reason: 将选中项字段映射到 deqBeforeDly 的公开 payload。
      - start: 892
        end: 933
        checkpoint: CK-ISSUE-ONCE
        reason: 定义 deqDelay 寄存、valid 保持和每拍发射结果输出。
      - start: 934
        end: 1002
        checkpoint: CK-LRQ-WAKEUP
        reason: 定义 wakeupToLRQ 的 og0/og1 时序、sqIdx 字段及取消关联。
      - start: 1003
        end: 1063
        checkpoint: CK-CAPACITY
        reason: 计算 enqReady 与队列容量/占用，形成背压条件。
      - start: 1064
        end: 1070
        checkpoint: CK-WAKEUP
        reason: 定义 deq latency 查询，关联唤醒时序。
      - start: 1071
        end: 1170
        checkpoint: IGNORE
        reason: 性能计数和调试统计，不属于当前顶层公开功能或已导出观察面。
      - start: 1171
        end: 1176
        checkpoint: IGNORE
        reason: mem 专用 bundle 定义，当前 std 实例未导出该接口。
```
