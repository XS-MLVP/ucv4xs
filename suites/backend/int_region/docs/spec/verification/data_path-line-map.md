
# DataPath 来源逐行映射

## 关联与残余

本次对 `DataPath/README.md`、`DataPath/design.md`、`DataPath/verification.md` 和 `DataPath/chisel.md` 的非空物理行建立映射。`DataPath/chisel.md` 是设计意图源码而非独立规范；映射到检查点只表示该段是候选行为的来源线索，不表示要求已确认或已通过动态验证。`DataPath/design.md` 和 `DataPath/verification.md` 仍为草稿，只有身份、基线和未完成状态，没有可直接关闭的独立行为承诺。

```yaml
kind: line_map
dut: DataPath
sources:
  - path: DataPath/README.md
    lines:
      - start: 1
        end: 4
        checkpoint: IGNORE
        reason: 仅为对象名称、基线和任务范围说明，没有接口或行为约束；对象身份已在设计规格范围中记录
  - path: DataPath/design.md
    lines:
      - start: 1
        end: 30
        checkpoint: IGNORE
        reason: 提供的设计文档为草稿，仅登记身份、源码切点、实例和待确认状态，并明确声明接口、合法域和独立行为合同仍待评审；不能据此关闭任何行为检查点
  - path: DataPath/verification.md
    lines:
      - start: 1
        end: 21
        checkpoint: IGNORE
        reason: 提供的验证文档明确为未实现骨架，仅描述范围占位、既有接入状态和未验证范围，没有可执行验收条件
  - path: DataPath/chisel.md
    lines:
      - start: 1
        end: 27
        checkpoint: IGNORE
        reason: 包声明、import 和类定义，不含可单独判断的 DUT 行为
      - start: 28
        end: 39
        checkpoint: IGNORE
        reason: DataPath 构造参数、IO 入口、别名和调试打印，不含外部可判定行为；端口语义由后续实现行覆盖
      - start: 40
        end: 97
        checkpoint: CK-ISSUE-ACCEPT
        reason: 定义 IQ/EXU 展平、写回冲突和寄存器读仲裁结构，是 OG0 输入接受门的来源线索
      - start: 98
        end: 180
        checkpoint: CK-ISSUE-ACCEPT
        reason: 将各 IQ 的寄存器读使能、地址、ROB 身份和 issueValid 接入整数/FP/V0/VL 仲裁器，决定接受前置条件
      - start: 181
        end: 217
        checkpoint: CK-ISSUE-ACCEPT
        reason: 将各通道写回需求接入写回冲突仲裁器，形成 OG0 ready 的另一前置条件
      - start: 218
        end: 242
        checkpoint: CK-PC-FORWARD
        reason: 建立需要 PC 的 IQ 通道与 PC-target-memory 请求有效、FTQ 指针和偏移之间的映射
      - start: 243
        end: 269
        checkpoint: IGNORE
        reason: 仅配置 difftest/调试寄存器观察数据，不改变当前顶层协议输出
      - start: 270
        end: 305
        checkpoint: CK-RF-WRITE
        reason: 默认输出清零和整数/VL 寄存器堆写地址、数据、写使能寄存及调试读取接线
      - start: 306
        end: 331
        checkpoint: CK-RF-READ
        reason: 将仲裁后的整数、VL、V0 读地址连接到内部寄存器堆读端口
      - start: 332
        end: 380
        checkpoint: CK-RC-BYPASS
        reason: 构造 RegCache 读请求、旁路数据映射、唤醒索引、写端口和 difftest 索引连接
      - start: 381
        end: 457
        checkpoint: IGNORE
        reason: 该分支只在 FP 或 Vec scheduler 配置实例化；当前生成 top 是整数调度配置，未包含这些顶层输入输出
      - start: 458
        end: 508
        checkpoint: IGNORE
        reason: 仅属于未选择的 Vec scheduler 异常合并和向量寄存器堆分支，当前生成配置不包含相应顶层接口
      - start: 509
        end: 521
        checkpoint: IGNORE
        reason: 调试观察连接和打印，不定义当前顶层功能行为
      - start: 522
        end: 543
        checkpoint: CK-S1-TRANSFER
        reason: 定义一级 toExu valid、payload、寄存器读数据与 bank 地址寄存结构
      - start: 544
        end: 597
        checkpoint: CK-RF-READ
        reason: 从寄存器读仲裁结果和 FP 外部读数据选择各源操作数，形成一级源数据
      - start: 598
        end: 603
        checkpoint: CK-FLUSH-CANCEL
        reason: 定义无 load 执行单元的 OG0 cancel 延迟和 zero-latency 组合线索
      - start: 604
        end: 623
        checkpoint: CK-ISSUE-ACCEPT
        reason: 计算源读阻塞、写回阻塞、RD/FLUSH 条件，并形成 OG0 notBlock 接受门
      - start: 624
        end: 646
        checkpoint: CK-FLUSH-CANCEL
        reason: 计算当前/上一拍 flush、加载取消、OG0 cancel 对一级捕获和 ready 的抑制
      - start: 647
        end: 647
        checkpoint: CK-ISSUE-ACCEPT
        reason: 将组合接受条件赋给 s0.ready
      - start: 648
        end: 650
        checkpoint: CK-TOPDOWN
        reason: 定义输入/输出 fire 信号供顶层统计使用
      - start: 651
        end: 694
        checkpoint: CK-IQ-RESP
        reason: 形成 OG0/OG1 failed、finalSuccess、fuType 和 OG0/OG1 cancel 输出
      - start: 695
        end: 701
        checkpoint: IGNORE
        reason: 仅 dontTouch 调试观察，不改变功能输出
      - start: 702
        end: 712
        checkpoint: CK-S1-TRANSFER
        reason: 将一级寄存的 valid 和 payload 驱动到 toExu，并接入下游 ready
      - start: 713
        end: 739
        checkpoint: CK-RF-READ
        reason: 按源数据类型选择寄存器堆读数据，并转发 VL/V0 读数据
      - start: 740
        end: 748
        checkpoint: CK-PC-FORWARD
        reason: 将 PC 和预测目标从 PC-target-memory 返回端口映射到需要它们的执行单元
      - start: 749
        end: 756
        checkpoint: CK-RF-READ
        reason: 对未选择或默认源数据清零，避免未读源产生虚假非零值
      - start: 757
        end: 808
        checkpoint: IGNORE
        reason: 仅为内部 XSPerf 直方图和性能计数器采样，不是当前导出顶层行为；顶层 issue 统计由后续行覆盖
      - start: 809
        end: 825
        checkpoint: CK-TOPDOWN
        reason: 定义 uopsIssued、uopsIssuedCnt 和 noStoreIssued 的输入 fire 统计逻辑
      - start: 826
        end: 839
        checkpoint: CK-ISSUE-ACCEPT
        reason: 类结束、DataPathIO 入口、hartId/flush 与写回冲突 bundle 定义，属于输入接受上下文
      - start: 840
        end: 856
        checkpoint: CK-ISSUE-ACCEPT
        reason: 定义 fromIntIQ/fromFpIQ/fromVfIQ OG0 输入和 DeqOg1Payload 端口形状
      - start: 857
        end: 865
        checkpoint: CK-IQ-RESP
        reason: 定义响应输出、异常合并和 FP 读数据通道等响应相关端口
      - start: 866
        end: 878
        checkpoint: CK-FLUSH-CANCEL
        reason: 定义 OG0/OG1 cancel、外部取消和 load cancel 端口
      - start: 879
        end: 884
        checkpoint: CK-S1-TRANSFER
        reason: 定义 toIntExu、toFpExu、toVecExu 一级输出端口形状
      - start: 885
        end: 894
        checkpoint: CK-RF-WRITE
        reason: 定义整数、FP、VF、V0、VL 写回输入端口
      - start: 895
        end: 896
        checkpoint: CK-PC-FORWARD
        reason: 定义 PC-target-memory 接口
      - start: 897
        end: 908
        checkpoint: CK-RC-BYPASS
        reason: 定义旁路网络写端口、旁路数据输出和唤醒队列索引输出
      - start: 909
        end: 915
        checkpoint: CK-TOPDOWN
        reason: 定义调试端口和顶层 uopTopDown 统计输出；调试字段另由未选择/不可观察范围约束
      - start: 916
        end: 917
        checkpoint: IGNORE
        reason: Scala 代码围栏结束标记，不含 DUT 行为
```
