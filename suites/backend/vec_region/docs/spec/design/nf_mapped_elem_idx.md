
# NfMappedElemIdx 设计规格

## 范围与退出条件

按 NfMappedElemIdx/README.md 指定的 public-9b0eeb0a5 DefaultConfig，以 results/input_inventory.json 锁定的单个 SV 为实测对象，无外露参数。原 design.md 的 public-e716c7658 仅为旧实例样本，verification.md 是草稿，均无法证明当前父级连接和合法输入。

本单元只负责组合区间映射。计划遍历 3 位 nf 与 4 位 eewOH 的全部 128 种端口组合，单热 32 种作为候选功能域，其他作为压力观察。关注分组错位、端点差一、最高位截断和输入切换残留。父级异常合并、编码可达性及消费时机另需同基线上下游合同。

硬件通过要求合法域和独立预期已确认，全部必测交叉在真实 DUT 稳定后完成八组双端点比较，正反对照有效，原生覆盖缺口逐项复核，无未决必测项或失败。报告可披露 FAIL 或 INCOMPLETE，须列出运行证据、未测项及补证路径。当前尚未执行。

```yaml
kind: design
dut: NfMappedElemIdx
behavior_groups:
  - id: FG-MAP
    behavior: 按字段数重复元素区间并按元素宽度缩放
    source: NfMappedElemIdx/rtl/NfMappedElemIdx.sv#L21-L96
    responsibility: 本层产生全部槽边界，异常恢复时选用哪些槽由父级决定
    requirements: [FC-RANGE]
requirements:
  - id: FC-RANGE
    statement: 假定每槽容量 E=16/in_eewOH 个元素，连续每 in_nf+1 槽为一组，槽 i=0..7 的组号 g=floor(i/(in_nf+1))，末组不足时仍取完整元素跨度，半开区间为 [gE,(g+1)E)
    precondition: 输入 in_nf 为三位无符号 0..7，四位 in_eewOH 为 1/2/4/8，候选对应 8/16/32/64 位元素，父级负责编码
    observation: 八槽 out_idxRangeVec_i_from 和 out_idxRangeVec_i_until 各为八位无符号输出，全量核对含上界 128
    timing: 无时钟复位或握手，每次输入变化组合稳定后同次读取，与历史无关
    source: NfMappedElemIdx/rtl/NfMappedElemIdx.sv#L2-L97
    basis: inferred
    next_action: 补齐 public-9b0eeb0a5 VecExcpDataMergeModule 生产与消费合同及独立区间示例，重启核对单热限制、分组顺序和上界含义
checkpoints:
  - id: CK-VECTOR
    requirement: FC-RANGE
    stimulus: 遍历全部 nf 和四种单热宽度，交替极值后重访同一输入
    observation: 每笔组合求值结束立即回读输入和八槽 from、until，缺字段或缺本笔快照即失败
    comparison: 从零按每寄存器128位容纳元素数推进游标，每区间复制 nf+1 次至八槽，逐槽逐端点精确比较，16 项齐全才结束。算法独立实现，语义待合同确认
```
