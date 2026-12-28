
# VecExcpDataMergeModule 来源逐行映射

## 关联与残余

本映射覆盖输入清单中六份 provided 文档的非空物理行。功能行为映射到设计规格的检查点；实现身份、文档骨架、非本 DUT 负责的向量 store 路径以 `IGNORE` 记录具体原因。行映射只说明来源关系，不表示对应检查点已经执行或通过。

```yaml
kind: line_map
dut: VecExcpDataMergeModule
sources:
  - path: VecExcpDataMergeModule/README.md
    lines:
      - start: 1
        end: 2
        checkpoint: IGNORE
        reason: 文档标题、任务名称与基线标识，不定义模块行为
      - start: 3
        end: 3
        checkpoint: CK-ARCH-PARTIAL
        reason: 目标说明异常合并验证的总体功能范围
      - start: 4
        end: 4
        checkpoint: IGNORE
        reason: 验收口径说明，具体行为由设计规格与检查点承担
  - path: VecExcpDataMergeModule/design.md
    lines:
      - start: 1
        end: 30
        checkpoint: IGNORE
        reason: 仅为草稿状态、源码/实例身份、切分日期与待确认说明；没有可独立判定的具体 DUT 行为
  - path: VecExcpDataMergeModule/verification.md
    lines:
      - start: 1
        end: 21
        checkpoint: IGNORE
        reason: 仅为草稿状态、空模板与接入状态说明；未给出可独立判定的具体 DUT 行为或合法输入合同
  - path: VecExcpDataMergeModule/Bundles.scala.md
    lines:
      - start: 1
        end: 16
        checkpoint: IGNORE
        reason: 文件头、包声明与导入，不定义本 DUT 行为
      - start: 17
        end: 116
        checkpoint: CK-MAP
        reason: VType/VsetVType/VConfig 字段定义，约束向量事务配置输入域
      - start: 117
        end: 138
        checkpoint: CK-MAP
        reason: VConfig 与向量配置辅助定义，约束合法事务配置
      - start: 139
        end: 168
        checkpoint: CK-BYTE-MERGE
        reason: VSew/SewOH 编码直接决定元素宽度和合并字节偏移
      - start: 169
        end: 192
        checkpoint: CK-REMAP
        reason: VLmul 编码和 makeNoLessThanM1 语义决定索引/数据 EMUL 映射
      - start: 193
        end: 232
        checkpoint: CK-MAP
        reason: Vl/V0/Vstart/Nf/VEew 宽度与字段定义，约束合法输入及分组数量
      - start: 233
        end: 247
        checkpoint: CK-MAP
        reason: Vlmax 编码辅助定义，约束向量配置范围
  - path: VecExcpDataMergeModule/chisel.md
    lines:
      - start: 1
        end: 11
        checkpoint: IGNORE
        reason: 文件头、包声明与导入，不单独构成功能承诺
      - start: 12
        end: 30
        checkpoint: CK-MAP
        reason: 顶层类、参数常量与输入输出 Bundle 定义，建立端口和配置责任边界
      - start: 31
        end: 67
        checkpoint: CK-REMAP
        reason: RAT 旧映射连接、VPRF 数据拆分及 EMUL/ivemul/dvemul 计算
      - start: 68
        end: 79
        checkpoint: CK-RESET
        reason: 状态机与读写跟踪寄存器初始化，决定复位后空闲状态
      - start: 80
        end: 148
        checkpoint: CK-MAP
        reason: EEW 选择、vstart 范围映射、最大寄存器数、映射收集偏移与锁存
      - start: 149
        end: 204
        checkpoint: CK-REMAP
        reason: 分段寄存器表及 oldVdLoc/newVdLoc 物理位置重排
      - start: 205
        end: 219
        checkpoint: CK-BUSY-COMPLETE
        reason: 状态枚举、merge/mv 完成条件
      - start: 220
        end: 246
        checkpoint: CK-MAP
        reason: RAB/RAT 完成状态过滤和全部映射收集判定
      - start: 247
        end: 282
        checkpoint: CK-BUSY-COMPLETE
        reason: noExcp/waitRab/mergeVd/mvOld/finish 状态转移
      - start: 283
        end: 300
        checkpoint: CK-BYTE-MERGE
        reason: 按 e8offset 选择旧/新字节的合并数据逻辑
      - start: 301
        end: 400
        checkpoint: CK-MAP
        reason: 两批 RAB/RAT 映射收集、偏移与第一段映射更新
      - start: 401
        end: 427
        checkpoint: CK-MAP
        reason: RAT 第二段映射、偏移更新与完成清理
      - start: 428
        end: 437
        checkpoint: CK-READ
        reason: VPRF 返回数据在合并/搬移阶段锁存
      - start: 438
        end: 471
        checkpoint: CK-READ
        reason: 合并和搬移阶段的旧/新 VPRF 读请求、地址和 isV0
      - start: 472
        end: 485
        checkpoint: CK-WRITE
        reason: VPRF 写回请求、地址、数据与 busy 输出
      - start: 486
        end: 534
        checkpoint: CK-MAP
        reason: 逻辑/物理映射和 VPRF 接口 Bundle 定义
      - start: 535
        end: 576
        checkpoint: CK-MAP
        reason: NfMappedElemIdx 分段元素索引范围计算
      - start: 577
        end: 604
        checkpoint: CK-BYTE-MERGE
        reason: GetE8OffsetInVreg 计算 vstart 对应的 EEW 字节偏移
      - start: 605
        end: 637
        checkpoint: CK-BYTE-MERGE
        reason: VecElemData 及 e8/e16/e32/e64 视图定义
      - start: 638
        end: 658
        checkpoint: CK-MAP
        reason: HWRange 区间比较辅助类型，支撑分段范围判断
  - path: VecExcpDataMergeModule/vext_mem_insts.sail.md
    lines:
      - start: 1
        end: 4
        checkpoint: IGNORE
        reason: 文件头与 Markdown 围栏，不定义 DUT 行为
      - start: 5
        end: 17
        checkpoint: IGNORE
        reason: Sail 模型版权与章节说明，不定义本 DUT 接口或时序
      - start: 18
        end: 38
        checkpoint: CK-BYTE-MERGE
        reason: 向量元素宽度编码与 EEW 位宽映射
      - start: 39
        end: 48
        checkpoint: CK-REMAP
        reason: 索引访存 ordered/unordered 模式编码
      - start: 49
        end: 110
        checkpoint: CK-ARCH-PARTIAL
        reason: 单位步长普通/分段 load 的架构语义，包括活动元素与未写元素处理
      - start: 111
        end: 198
        checkpoint: CK-ARCH-PARTIAL
        reason: fault-only-first 分段 load 的架构语义和异常前元素状态
      - start: 199
        end: 259
        checkpoint: IGNORE
        reason: 向量 store 架构语义由上游 store 路径负责，不是本 DUT 功能
      - start: 260
        end: 322
        checkpoint: CK-ARCH-PARTIAL
        reason: 常量步长普通/分段 load 的架构语义
      - start: 323
        end: 384
        checkpoint: IGNORE
        reason: 常量步长向量 store 架构语义不由本 DUT 负责
      - start: 385
        end: 452
        checkpoint: CK-REMAP
        reason: 索引 load 的索引/数据元素宽度和分段字段映射语义
      - start: 453
        end: 514
        checkpoint: IGNORE
        reason: 索引向量 store 架构语义不由本 DUT 负责
      - start: 515
        end: 572
        checkpoint: CK-MAP
        reason: whole-register load 的寄存器组数量与布局语义
      - start: 573
        end: 633
        checkpoint: IGNORE
        reason: whole-register store 架构语义不由本 DUT 负责
      - start: 634
        end: 695
        checkpoint: CK-ARCH-PARTIAL
        reason: mask load/store 的架构语义；load 部分约束掩码向量部分写结果
```
