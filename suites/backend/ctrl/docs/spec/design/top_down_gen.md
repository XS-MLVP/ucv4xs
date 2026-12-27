
# TopDownGen 设计规格

## 验收范围

按 TopDownGen/README.md 的 public-9b0eeb0a5 DefaultConfig，以 input_inventory.json 登记的 TopDownGen.sv 为唯一 DUT。design.md 的 e716c7658 实例仅作历史定位。后端发射统计和访存状态由上游提供，本单元生成六路性能事件，下游计数、CSR、整核性能及未导出的 vec 不在端口实测内。重点防止求和截断、低发射阈值偏差、无复位历史污染、跨拍错配和漏掉上层 miss 门控。

目标为每个必测条件均有真实激励、逐拍全宽比较、正反对照与排空证据，复核功能覆盖和原生未命中项。硬件通过要求独立合同确认、必测全部通过、无未解释差异和必测缺口。允许交付披露缺口的报告，实测错误保留 FAIL，依据或覆盖不足保留 INCOMPLETE，由设计方提供本版生产者约束、裁剪依据及事件时序合同后重启核验。目前未测。

## 并列责任复核

chisel.md 第15行的 issued 合并同时约束 CK-LOAD 与 CK-STORE，第16、19行的计数及低发射判断约束 CK-EXEC 和这两个候选。第55行事件生成覆盖全部六项，第59至62行的三个发射域及访存输入分别影响执行分类、加载层次和存储归因。第40至45行仅能核对事件源，无法据此确认累加器行为。第61行的向量输入无对应引脚，保留未证明。

## 接口与合法历史

TopDownGen/rtl/TopDownGen.sv 第46至148行显示 clock 上升沿连续采样，无 reset、握手、取消或背压。int 和 fp 各输入五位 uopsIssuedCnt 与一位 uopsIssued，int 另输入 noStoreIssued。访存侧 replayAllocate、sqFull、sbFull 和三级 miss 均为一位输入。六路输出同时有效，高五位应清零。已知输入从沿0开始时，执行、load及缺失、store分别从沿1、2、3后可判。生产可达性未确认，极值及不一致编码仅作端口压力。Chisel 的 vec 贡献和 XSPerfAccumulate 内部累计均无法从本切点独立核实。

```yaml
kind: design
dut: TopDownGen
behavior_groups:
- id: FG-EXEC
  behavior: 发射总量分类
  requirements:
  - FC-EXEC
  source: TopDownGen/chisel.md#L13-L56
  responsibility: 本层完成发射总量分类和事件输出，上游负责统计真实性，下游负责累计
- id: FG-LOAD
  behavior: 重放及缺失层次归因
  requirements:
  - FC-LOAD
  - FC-L1
  - FC-L2
  - FC-L3
  source: TopDownGen/chisel.md#L13-L56
  responsibility: 本层完成重放及缺失层次归因和事件输出，上游负责统计真实性，下游负责累计
- id: FG-STORE
  behavior: 跨拍存储阻塞归因
  requirements:
  - FC-STORE
  source: TopDownGen/chisel.md#L13-L56
  responsibility: 本层完成跨拍存储阻塞归因和事件输出，上游负责统计真实性，下游负责累计
requirements:
- id: FC-EXEC
  statement: 整数与浮点计数按自然数求和，小于4产生执行停顿，成立输出1，否则输出零
  precondition: 输入沿前稳定，历史已知，假设 vec 无贡献，issued 与各自非零计数一致
  observation: io_perf_0_value 六位无符号事件值0或1
  timing: 本拍为上升沿 n，n+1 沿后稳定比较
  source: TopDownGen/chisel.md#L13-L56
  basis: inferred
  next_action: 由后端提供本版发射约束、fewUops、向量裁剪与 generatePerfEvent 延迟合同后重核
- id: FC-LOAD
  statement: 前拍低发射且两个 issued 均低，本拍 replayAllocate 时产生 load，成立输出1，否则输出零
  precondition: 输入沿前稳定，历史已知，假设 vec 无贡献，issued 与各自非零计数一致
  observation: io_perf_1_value 六位无符号事件值0或1
  timing: 本拍为上升沿 n，n+1 沿后稳定比较
  source: TopDownGen/chisel.md#L13-L56
  basis: inferred
  next_action: 由后端提供本版发射约束、fewUops、向量裁剪与 generatePerfEvent 延迟合同后重核
- id: FC-STORE
  statement: 仅取 n-2 拍的 noStoreIssued 高、前拍低发射且任一 issued 高、本拍 sqFull 或 sbFull 产生 store，成立输出1，否则输出零
  precondition: 输入沿前稳定，历史已知，假设 vec 无贡献，issued 与各自非零计数一致
  observation: io_perf_2_value 六位无符号事件值0或1
  timing: 本拍为上升沿 n，n+1 沿后稳定比较
  source: TopDownGen/chisel.md#L13-L56
  basis: inferred
  next_action: 由后端提供本版发射约束、fewUops、向量裁剪与 generatePerfEvent 延迟合同后重核
- id: FC-L1
  statement: 本拍 load 事件与 l1Miss 同时成立产生一级缺失，成立输出1，否则输出零
  precondition: 输入沿前稳定，历史已知，假设 vec 无贡献，issued 与各自非零计数一致
  observation: io_perf_3_value 六位无符号事件值0或1
  timing: 本拍为上升沿 n，n+1 沿后稳定比较
  source: TopDownGen/chisel.md#L13-L56
  basis: inferred
  next_action: 由后端提供本版发射约束、fewUops、向量裁剪与 generatePerfEvent 延迟合同后重核
- id: FC-L2
  statement: 一级事件与 l2Miss 同时成立产生二级缺失，成立输出1，否则输出零
  precondition: 输入沿前稳定，历史已知，假设 vec 无贡献，issued 与各自非零计数一致
  observation: io_perf_4_value 六位无符号事件值0或1
  timing: 本拍为上升沿 n，n+1 沿后稳定比较
  source: TopDownGen/chisel.md#L13-L56
  basis: inferred
  next_action: 由后端提供本版发射约束、fewUops、向量裁剪与 generatePerfEvent 延迟合同后重核
- id: FC-L3
  statement: 二级事件与 l3Miss 同时成立产生三级缺失，成立输出1，否则输出零
  precondition: 输入沿前稳定，历史已知，假设 vec 无贡献，issued 与各自非零计数一致
  observation: io_perf_5_value 六位无符号事件值0或1
  timing: 本拍为上升沿 n，n+1 沿后稳定比较
  source: TopDownGen/chisel.md#L13-L56
  basis: inferred
  next_action: 由后端提供本版发射约束、fewUops、向量裁剪与 generatePerfEvent 延迟合同后重核
checkpoints:
- id: CK-EXEC
  requirement: FC-EXEC
  stimulus: 两域拆分总数3和4，另压测31+1
  observation: 沿 n+1 后读取 io_perf_0_value 六位无符号事件值0或1
  comparison: 按输入历史计算候选值：整数与浮点计数按自然数求和，小于4产生执行停顿，成立输出1，否则输出零。到沿不符立即报错，末尾追加四拍高发射无访存并逐拍检查，独立时序待确认
- id: CK-LOAD
  requirement: FC-LOAD
  stimulus: 零发射后切换重放，与一次发射对照
  observation: 沿 n+1 后读取 io_perf_1_value 六位无符号事件值0或1
  comparison: 按输入历史计算候选值：前拍低发射且两个 issued 均低，本拍 replayAllocate 时产生 load，成立输出1，否则输出零。到沿不符立即报错，末尾追加四拍高发射无访存并逐拍检查，独立时序待确认
- id: CK-STORE
  requirement: FC-STORE
  stimulus: 交替 noStoreIssued 后一次发射，遍历两满位
  observation: 沿 n+1 后读取 io_perf_2_value 六位无符号事件值0或1
  comparison: 按输入历史计算候选值：仅取 n-2 拍的 noStoreIssued 高、前拍低发射且任一 issued 高、本拍 sqFull 或 sbFull 产生 store，成立输出1，否则输出零。到沿不符立即报错，末尾追加四拍高发射无访存并逐拍检查，独立时序待确认
- id: CK-L1
  requirement: FC-L1
  stimulus: 空发射后重放并开关一级
  observation: 沿 n+1 后读取 io_perf_3_value 六位无符号事件值0或1
  comparison: 按输入历史计算候选值：本拍 load 事件与 l1Miss 同时成立产生一级缺失，成立输出1，否则输出零。到沿不符立即报错，末尾追加四拍高发射无访存并逐拍检查，独立时序待确认
- id: CK-L2
  requirement: FC-L2
  stimulus: 重放下切换一级且二级置位
  observation: 沿 n+1 后读取 io_perf_4_value 六位无符号事件值0或1
  comparison: 按输入历史计算候选值：一级事件与 l2Miss 同时成立产生二级缺失，成立输出1，否则输出零。到沿不符立即报错，末尾追加四拍高发射无访存并逐拍检查，独立时序待确认
- id: CK-L3
  requirement: FC-L3
  stimulus: 重放下三级全置与缺二级对照
  observation: 沿 n+1 后读取 io_perf_5_value 六位无符号事件值0或1
  comparison: 按输入历史计算候选值：二级事件与 l3Miss 同时成立产生三级缺失，成立输出1，否则输出零。到沿不符立即报错，末尾追加四拍高发射无访存并逐拍检查，独立时序待确认
```
