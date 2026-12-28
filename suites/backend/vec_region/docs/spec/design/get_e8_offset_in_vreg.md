
# GetE8OffsetInVreg 设计规格

## 来源复核

README 第3行的接口、合法性及验收评审由两组共同承担，正反对照见 CK-BYTE，环境及覆盖待实现。verification.md 第21行的父级协作与变体分别留给集成验证及其他配置。design.md 第15行是编写提示，端口无复位、重定向或并发通道。第30行明确缺少行为确认，故两组均无独立验收信用。

## 范围与退出条件

按 GetE8OffsetInVreg/README.md 指定 public-9b0eeb0a5 DefaultConfig，使用 results/input_inventory.json 登记的单一固定 RTL，无外露参数。GetE8OffsetInVreg/design.md 的 public-e716c7658 仅供定位，未证明当前生成来源。验证对象为组合字节偏移，输入 in_eewOH[3:0] 和 in_idx[6:0]，观察 out_offset[3:0]。父级承担编码生成、异常合并与结果使用。无时钟、复位或握手。

暂以独热宽度和全部索引为候选域，关注单位混淆、跨寄存器回绕及连续变化残留。目标遍历四种宽度与128个索引，逐次稳定后全位比较，另查非独热端口压力，分开统计。复核功能点及原生行、分支、翻转缺口，逐项补测或提供不适用依据。

硬件通过要求当前基线和合法域获独立确认、全部必测行为有独立预期、真实比较完成、正反对照有效且无失败或未决必测缺口。报告可披露 FAIL 或 INCOMPLETE，须列出运行、未测项、责任和补证办法。当前待测，需设计方提供本版生成清单、父级编码约束和偏移合同。

```yaml
kind: design
dut: GetE8OffsetInVreg
behavior_groups:
  - id: FG-ADDRESS
    behavior: 独热宽度的元素到字节位置换算
    source: GetE8OffsetInVreg/rtl/GetE8OffsetInVreg.sv#L8-L11
    responsibility: 本层给出局部偏移，上层选择目标寄存器
    requirements: [FC-OFFSET]
  - id: FG-ENCODING
    behavior: 非独热编码下的组合输出
    source: GetE8OffsetInVreg/design.md#接口、配置与合法输入
    responsibility: 本层观察输出，上游确认许可和无效周期使用条件
    requirements: [FC-MASK]
requirements:
  - id: FC-OFFSET
    statement: 元素起始字节为索引乘元素字节数，寄存器内取模16，输出为0至15内的字节位置，按宽度对齐，每16除以宽度个元素重复，结果与前次输入无关
    precondition: 候选 in_eewOH 为1、2、4、8分别代表相同字节数，in_idx 无符号0至127，生产可达性待核
    observation: 同时读回两输入及 out_offset 四位，跨寄存器进位不可见，消费者需求待核
    timing: 每次输入稳定后组合求值立即比较，无历史状态
    source: GetE8OffsetInVreg/rtl/GetE8OffsetInVreg.sv#L2-L11
    basis: inferred
    next_action: 补本版 VecExcpDataMergeModule 编码表、寄存器容量及消费者截位合同并重启核对
  - id: FC-MASK
    statement: 零选和多选是否可达及是否规定输出待确认
    precondition: in_eewOH 置位数不为一，索引覆盖七位
    observation: 记录完整 out_offset 与实际输入，无法观察父级许可
    timing: 组合稳定后采样
    source: GetE8OffsetInVreg/design.md#接口、配置与合法输入
    basis: open
    next_action: 请上游补齐无效周期和多选许可及响应定义后重启核对
checkpoints:
  - id: CK-BYTE
    requirement: FC-OFFSET
    stimulus: 四独热码各扫0至127，交替宽度并重复同一输入
    observation: 每次求值稳定时读 in_idx、in_eewOH 和 out_offset 全位
    comparison: 按16字节内从零顺排的起点表，以索引循环查表，核对输入和唯一当次结果，缺采即失败。用宽度4索引3的12与误用元素号3作对照，算法独立但容量假设待证
  - id: CK-PROBE
    requirement: FC-MASK
    stimulus: 其余12种编码各扫所有索引，仅端口压力
    observation: 每次稳定读回两输入与 out_offset，不跨事务等待
    comparison: 核对输入和采样数，复送检查确定性，缺采即失败。数值正确性待独立合同后补判
```
