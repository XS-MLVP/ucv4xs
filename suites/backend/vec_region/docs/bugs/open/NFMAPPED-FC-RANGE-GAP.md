# NFMAPPED-FC-RANGE-GAP — NfMappedElemIdx 缺少父级生产/消费合同

```ucv-bug
{
  "id": "NFMAPPED-FC-RANGE-GAP",
  "title": "NfMappedElemIdx 的区间映射测试通过，但 FC-RANGE 与 M-BASIS 缺少父级独立合同",
  "kind": "verification",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "UCAgent NfMappedElemIdx toffee-ut:ut run 20261226T030926Z-881a3af4: 3 PASS, stage 36 INCOMPLETE",
        "UCAgent NfMappedElemIdx docs/reviews/NfMappedElemIdx-handoff-inventory.md: M-BASIS gap and FC-RANGE inferred",
        "suites/backend/vec_region/docs/spec/verification/nf_mapped_elem_idx.md"
      ]
    }
  ]
}
```

## 现象

当前基线真实运行完成 2 个功能用例和 1 个设施自检，3 PASS；`M-FROM`、`M-UNTIL`
两个 planned 比较项已执行，功能覆盖 100%。但 `FC-RANGE` 的合法输入域和消费语义
来自实现推断，`M-BASIS` 缺少同版父级的生产编码、消费槽和半开区间独立合同，交付
保持 `INCOMPLETE`。

## 关闭条件

VecExcpDataMergeModule 设计负责人提供 public-9b0eeb0a5 DefaultConfig 的父级编码、
消费槽和半开区间独立算例；确认零热/多热是否属于生产合法域后，复核现有映射模型并
补跑受影响场景。当前 3 PASS 只证明已执行组合范围内的行为一致性。
