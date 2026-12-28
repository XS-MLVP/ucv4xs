
# IssueQueueAluBkuVset line_map

```yaml
kind: line_map
dut: "IssueQueueAluBkuVset"
sources:
- path: IssueQueueAluBkuVset/FuType.scala.md
  lines:
  - start: 1
    end: 14
    checkpoint: IGNORE
    reason: 文件头、包声明和通用枚举基础设施，不含当前切片独立行为约束
  - start: 15
    end: 63
    checkpoint: CK-PAYLOAD-FIELDS
    reason: 定义 FuType 编码和 alu/bku/vset 三类算子身份，约束类型载荷
  - start: 64
    end: 129
    checkpoint: IGNORE
    reason: 面向整核发射索引和通用枚举工具；当前切片不导出这些调度分区
  - start: 130
    end: 146
    checkpoint: CK-PAYLOAD-FIELDS
    reason: 定义 alu、bku、vset 的类型归属谓词，支撑合法类型解释
  - start: 147
    end: 185
    checkpoint: IGNORE
    reason: 其他算子族的分类谓词，不属于本共享 ALU/BKU/VSET 队列切片
  - start: 186
    end: 211
    checkpoint: CK-PAYLOAD-FIELDS
    reason: 函数类型名称映射包含本切片算子名称，作为载荷与观测命名依据
- path: IssueQueueAluBkuVset/Opcode.scala.md
  lines:
  - start: 1
    end: 20
    checkpoint: IGNORE
    reason: 文件头、导入和对象框架，不含具体约束
  - start: 21
    end: 50
    checkpoint: CK-VSET-FIELDS
    reason: Opcode 汇总注册包含 VSetOpcodes，确定 VSET 编解码族进入系统
  - start: 51
    end: 150
    checkpoint: IGNORE
    reason: 其他指令族的 opcode 编码，不属于当前队列切片功能点
  - start: 151
    end: 250
    checkpoint: IGNORE
    reason: 其他指令族的 opcode 编码，不属于当前队列切片功能点
  - start: 251
    end: 350
    checkpoint: IGNORE
    reason: 其他指令族的 opcode 编码，不属于当前队列切片功能点
  - start: 351
    end: 450
    checkpoint: IGNORE
    reason: 其他指令族的 opcode 编码，不属于当前队列切片功能点
  - start: 451
    end: 550
    checkpoint: IGNORE
    reason: 其他指令族的 opcode 编码，不属于当前队列切片功能点
  - start: 551
    end: 650
    checkpoint: IGNORE
    reason: 其他指令族的 opcode 编码，不属于当前队列切片功能点
  - start: 651
    end: 750
    checkpoint: IGNORE
    reason: 其他指令族的 opcode 编码，不属于当前队列切片功能点
  - start: 751
    end: 850
    checkpoint: IGNORE
    reason: 其他指令族的 opcode 编码，不属于当前队列切片功能点
  - start: 851
    end: 950
    checkpoint: IGNORE
    reason: 其他指令族的 opcode 编码，不属于当前队列切片功能点
  - start: 951
    end: 986
    checkpoint: IGNORE
    reason: VSET 段前的通用字段和枚举辅助定义，不含本切片独立承诺
  - start: 987
    end: 1049
    checkpoint: CK-VSET-FIELDS
    reason: VSET opcode、VL/VTYPE 控制位与 x0/rd/rs1 解释，直接支撑 VSET 字段和定向场景
  - start: 1050
    end: 1149
    checkpoint: CK-PAYLOAD-FIELDS
    reason: 通用 opcode trait 到 uop 字段的映射，覆盖 gpWen、vlWen、src 等载荷生成
  - start: 1150
    end: 1183
    checkpoint: CK-PAYLOAD-FIELDS
    reason: mask、src1/src2 类型和扩展 trait 解释，约束跨边界 uop 字段
- path: IssueQueueAluBkuVset/package.scala.md
  lines:
  - start: 1
    end: 37
    checkpoint: IGNORE
    reason: 版权、导入和 package object 框架，不含当前功能约束
  - start: 38
    end: 75
    checkpoint: CK-SOURCE-GATE
    reason: SrcType 与 SrcState 编码定义源操作数类型和 busy/rdy 语义
  - start: 76
    end: 175
    checkpoint: IGNORE
    reason: load/store 模式编码，本切片不负责向量访存模式
  - start: 176
    end: 275
    checkpoint: IGNORE
    reason: 通用功能单元、异常和编码定义，不直接约束本发射队列
  - start: 276
    end: 375
    checkpoint: IGNORE
    reason: 通用功能单元、异常和编码定义，不直接约束本发射队列
  - start: 376
    end: 434
    checkpoint: IGNORE
    reason: 其他功能单元 opType 编码，不属于本切片 VSET 定向合同
  - start: 435
    end: 472
    checkpoint: CK-VSET-FIELDS
    reason: VSET 两 uop/配置更新的 opType 与 old_vconfig.vl、vtypei 注释，支撑 VSET 字段解释和上层边界
  - start: 473
    end: 572
    checkpoint: IGNORE
    reason: 其他向量与标量 opType 编码，不直接约束当前队列
  - start: 573
    end: 672
    checkpoint: IGNORE
    reason: 其他向量与标量 opType 编码，不直接约束当前队列
  - start: 673
    end: 772
    checkpoint: IGNORE
    reason: 异常编号和优先级，不属于本切片责任
  - start: 773
    end: 820
    checkpoint: IGNORE
    reason: 异常优先级辅助函数，不属于本切片责任
- path: IssueQueueAluBkuVset/README.md
  lines:
  - start: 1
    end: 4
    checkpoint: IGNORE
    reason: 任务对象、基线标注与验证要求入口；不是可独立确认的发射队列行为合同
- path: IssueQueueAluBkuVset/chisel.md
  lines:
  - start: 1
    end: 70
    checkpoint: CK-PAYLOAD-FIELDS
    reason: IssueQueueIO 定义本切片输入输出通道、字段及上游/下游接口
  - start: 71
    end: 104
    checkpoint: CK-ISSUE-AGE
    reason: IssueQueueImp 参数约束与模块实例，支撑条目/入队/出队配置和年龄仲裁
  - start: 105
    end: 118
    checkpoint: CK-BUSY-GATE
    reason: FU 与写回忙表的实例连接决定发射阻塞和响应更新
  - start: 119
    end: 176
    checkpoint: CK-CANCEL-BOUNDARY
    reason: flushFunc 定义 redirect、load cancel 和 OG fail 的取消谓词
  - start: 177
    end: 199
    checkpoint: CK-WAKEUP-ROUTE
    reason: 唤醒队列和响应集合接线，支撑队列唤醒路径
  - start: 200
    end: 214
    checkpoint: CK-ENQ-SINGLE
    reason: s0_enqValid/s0_enqNotFlush 定义有效入队与 flush 屏蔽关系
  - start: 215
    end: 274
    checkpoint: CK-WAKEUP-ROUTE
    reason: 选择、载荷和源/唤醒向量准备，约束出队资格与唤醒输入
  - start: 275
    end: 317
    checkpoint: CK-SOURCE-GATE
    reason: 唤醒源延迟/取消处理，定义源就绪更新到队列的路径
  - start: 318
    end: 351
    checkpoint: CK-PAYLOAD-FIELDS
    reason: 入队状态和源元数据封装，约束源身份与接受字段
  - start: 352
    end: 417
    checkpoint: CK-PAYLOAD-FIELDS
    reason: 入队 payload、OG1 payload 和唤醒/flush 信号连接到 Entries
  - start: 418
    end: 517
    checkpoint: CK-ISSUE-AGE
    reason: 入队接受、类型接收和单出队年龄选择逻辑
  - start: 518
    end: 597
    checkpoint: CK-ISSUE-AGE
    reason: 简单/复杂/入队条目年龄仲裁和最终选择有效条件
  - start: 598
    end: 637
    checkpoint: CK-BUSY-RESPONSE
    reason: deq 响应与 FU 忙表写入/读取关系
  - start: 638
    end: 737
    checkpoint: CK-BUSY-RESPONSE
    reason: 整数和向量写回忙表更新及读取掩码关系
  - start: 738
    end: 837
    checkpoint: CK-WAKEUP-ROUTE
    reason: 不同 FU 的唤醒队列装载、延迟、响应与 append 条件
  - start: 838
    end: 928
    checkpoint: CK-PAYLOAD-FIELDS
    reason: deq bits 从所选条目逐字段载入，以及 deqDelay 寄存器形成
  - start: 929
    end: 1001
    checkpoint: CK-WAKEUP-ROUTE
    reason: 唤醒输出映射、取消延迟与程序性能探测，约束对外唤醒义务
  - start: 1002
    end: 1063
    checkpoint: CK-ENQ-SINGLE
    reason: 有效/已发射计数驱动共同 enqReady，定义容量与背压
  - start: 1064
    end: 1069
    checkpoint: CK-WAKEUP-ROUTE
    reason: 按 fuType 查询发射唤醒延迟，决定 ALU/VSET/BKU 唤醒时序
  - start: 1070
    end: 1169
    checkpoint: CK-COUNT-MODEL
    reason: 入队/出队/类型/数据源与就绪计数统计，提供计数与覆盖观察线索
  - start: 1170
    end: 1176
    checkpoint: IGNORE
    reason: IssueQueueMemBundle 为访存专用；当前 In/Out 端口没有该实例
- path: IssueQueueAluBkuVset/design.md
  lines:
  - start: 1
    end: 30
    checkpoint: IGNORE
    reason: 草稿、TODO、历史切分与基线线索；未提供可独立确认的队列行为合同
- path: IssueQueueAluBkuVset/vext_vset_insts.sail.md
  lines:
  - start: 1
    end: 100
    checkpoint: CK-VSET-ARCH-BOUNDARY
    reason: VSET vtype 映射、非法配置和 VLMAX/AVL 计算的独立架构语义，属于上层 VSetUnit/CSR 合同
  - start: 101
    end: 200
    checkpoint: CK-VSET-ARCH-BOUNDARY
    reason: vsetvl/vsetvli 合法条件、VL 计算、vtype/VL 写回与 rd/x0 规则
  - start: 201
    end: 222
    checkpoint: CK-VSET-FIELDS
    reason: vsetivli 编码字段和 AVL 立即数语义，支撑 VSET 输入字段合法性
- path: IssueQueueAluBkuVset/vset-investigation.md
  lines:
  - start: 1
    end: 3
    checkpoint: CK-VSET-FIELDS
    reason: 定向调查要求验证合法 x0,x0,x2 VSET 的队列字段转发与 oldVType 上层边界
  - start: 4
    end: 100
    checkpoint: CK-VSET-FIELDS
    reason: VsetDecoder 原始指令、x0 判定、uop/opcode 选择和合法指令解码
  - start: 101
    end: 200
    checkpoint: CK-VSET-FIELDS
    reason: VsetDecoder 输出字段和 uop 属性连接，支撑送入队列的合法 VSET 编码
  - start: 201
    end: 300
    checkpoint: CK-VSET-FIELDS
    reason: VsetDecoder UopInfo/合法字段派生，延续 VSET 输入合法性
  - start: 301
    end: 400
    checkpoint: CK-VSET-FIELDS
    reason: Sew/Lmul 非法判定和 VSET 指令位型集合，约束定向输入域
  - start: 401
    end: 440
    checkpoint: CK-VSET-FIELDS
    reason: VSET 解码器 In/Out bundle 与输出 rename 字段，定义跨层字段交接
  - start: 441
    end: 540
    checkpoint: CK-VSET-ARCH-BOUNDARY
    reason: VSetFuncUnit/VSetRiWvf 的 avl、vtype、VL/VTYPE 写回和 oldVL 语义，属于上层架构行为
  - start: 541
    end: 613
    checkpoint: CK-VSET-ARCH-BOUNDARY
    reason: VSetRvfWvf/VSetUnit 使用 oldVType、vl、vs2/rs1 并写回 VL 和 vconfig
- path: IssueQueueAluBkuVset/verification.md
  lines:
  - start: 1
    end: 21
    checkpoint: IGNORE
    reason: 明确标记草稿与尚未实现，只提供接入状态，不含可验证行为合同
```
