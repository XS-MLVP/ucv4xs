
# NfMappedElemIdx 验证规格

## 判据与残余

全部待测。单热候选域穷举可区分 nf 少加一、末组被舍弃和 128 截成零。另观察零热及多热 96 种端口压力，仅记录确定性，不主张生产合法。算法与查表实现分离，语义仍源于 FC-RANGE 推断。需同版父级编码和消费合同补证，真实运行及逐项比较齐备前保持 INCOMPLETE。

```yaml
kind: verification
dut: NfMappedElemIdx
scenarios:
  - id: S-MAP
    requirement: FC-RANGE
    stimulus: 代驱上游在 in_nf 取 0..7 时逐一保持 in_eewOH 为 1、2、4、8，穿插极值回切，无前态要求
    expected: 每组共用区间，跨组相接，末组保留完整跨度，重访相同输入恢复同一结果
    oracle: 以 128 位除元素位数得容量，从零累加，每步展开字段数个副本至八槽，语义推断待确认
    completion: 下游每次组合传播稳定后立即取一次八槽快照，逐笔核对输入和全部 from 与 until，无等待沿或剩余事务
    status: active
behavior_matrix:
  - id: M-FROM
    scenario: S-MAP
    checkpoint: CK-VECTOR
    outcome: 八槽起点按组重复并递增
    status: planned
  - id: M-UNTIL
    scenario: S-MAP
    checkpoint: CK-VECTOR
    outcome: 八槽排他终点含完整末组及最高位
    status: planned
  - id: M-BASIS
    scenario: S-MAP
    checkpoint: CK-VECTOR
    outcome: 生产合法组合及消费语义符合独立合同
    status: gap
    reason: 缺同版父级规范，补齐后重审分组和单位
```
