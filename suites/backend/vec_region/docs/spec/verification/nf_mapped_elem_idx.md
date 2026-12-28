
# NfMappedElemIdx 验证规格

## 判据与残余

当前基线 UCAgent `toffee-ut:ut` 运行 `20261226T030926Z-881a3af4` 完成 2 个功能
用例和 1 个设施自检，共 3 PASS；`M-FROM`、`M-UNTIL` 两个 planned 矩阵项均完成
真实 DUT 比较，功能覆盖 100%。单热候选域穷举可区分 nf 少加一、末组被舍弃和 128
截成零；零热及多热 96 种端口压力只记录确定性，不主张生产合法。

交付仍为 `INCOMPLETE`：`FC-RANGE` 的语义来源仍是推断，`M-BASIS` 因缺少同版父级
生产编码、消费槽和半开区间独立合同保持 gap。问题记录见
[NFMAPPED-FC-RANGE-GAP](../../bugs/open/NFMAPPED-FC-RANGE-GAP.md)。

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
