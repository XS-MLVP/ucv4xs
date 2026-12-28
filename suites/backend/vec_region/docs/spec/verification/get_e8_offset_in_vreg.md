
# GetE8OffsetInVreg 验证规格

组合事务无需复位。env 代驱父级并监视当次稳定快照，checker 核实输入与样本计数，model 给出位置表。coverage 分宽度、首末位置、回绕及零选和多选。宽度4索引3到4应从12变0，可识别饱和及滞后一拍。全部待测，真实许可和容量待设计方补证。

```yaml
kind: verification
dut: GetE8OffsetInVreg
scenarios:
  - id: S-BYTE
    requirement: FC-OFFSET
    stimulus: 父级在 in_idx 从0至127逐值保持时轮换 in_eewOH 为1、2、4、8，再复送首笔
    expected: out_offset 为当前元素首字节的寄存器内位置
    oracle: 按候选16字节布局独立枚举槽起点，索引按槽数循环，容量与编码仍为推断
    completion: 接收端每次组合稳定即比较一次四位结果，513笔无遗漏
    status: active
  - id: S-PROBE
    requirement: FC-MASK
    stimulus: 父级端口 in_eewOH 取零及全部多选，in_idx 遍历0至127，逆序复送
    expected: 同输入两次 out_offset 一致
    oracle: 无状态组合函数的确定性，仅约束复送关系
    completion: 接收端组合稳定即记录，1536对逐对核对，无遗留
    status: active
  - id: S-MASK
    requirement: FC-MASK
    stimulus: 取得 public-9b0eeb0a5 父级编码许可与响应表后，对零选和多选施加合同允许的输入
    expected: 等待上游合同确认
    oracle: 尚无独立依据
    completion: 设计方确认宽度编码、寄存器容量、零选和多选许可及响应表后补数值比较；当前不声称已验证
    status: deferred
    reason: 父级合同缺失使非独热响应数值不可独立判定
behavior_matrix:
  - id: M-BYTE
    scenario: S-BYTE
    checkpoint: CK-BYTE
    outcome: 每次稳定的四位字节位置匹配布局
    status: planned
  - id: M-REPLAY
    scenario: S-PROBE
    checkpoint: CK-PROBE
    outcome: 逆序复送值一致
    status: planned
  - id: M-MASK
    scenario: S-MASK
    checkpoint: CK-PROBE
    outcome: 非独热响应数值符合上游合同
    status: gap
    reason: 需父级设计方提供许可与响应表后增加数值比较
```
