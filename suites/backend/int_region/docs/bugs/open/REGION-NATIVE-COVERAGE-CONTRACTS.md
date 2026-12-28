# REGION-NATIVE-COVERAGE-CONTRACTS — RegionIO 与非法 vtype 合同缺失导致原生覆盖无法闭环

```ucv-bug
{
  "id": "REGION-NATIVE-COVERAGE-CONTRACTS",
  "title": "Region 原生覆盖与 RegionIO/非法 vtype 合同缺口阻止硬件验收",
  "kind": "verification",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "UCAgent Region toffee-ut:ut run 20261228T033154Z-9a8fbb0a: 10 PASS / 5 FAIL",
        "Region effective native coverage: line 64.74%, branch 55.27%, toggle 63.83%; 176129 zero points / 36233 mandatory gap groups",
        "UCAgent Region docs/reviews/Region-handoff-inventory.md: SC-VSET-INVALID and SC-REGION-SCHED deferred"
      ]
    }
  ]
}
```

## 现象

Region 的 VSet 独立 Sail 场景已在真实 DUT 上执行，功能覆盖 100%，但完整 Region
闭包的原生覆盖仍为 line 64.74%、branch 55.27%、toggle 63.83%，低于配置阈值。剩余
缺口包括 Region 队列/仲裁/旁路/CSR/执行调度路径，以及 `illegal_vtype_reserved_behavior`
和 RegionIO 合法生产历史尚未提供的分支。

## 证据与边界

`SC-VSET-INVALID` 缺 DefaultConfig 的固定非法 vtype 选择，`SC-REGION-SCHED` 缺
RegionIO 的 ready/valid、重放、取消和延迟合同；因此这些缺口不能用伪造激励或按 RTL
默认值补成 PASS。5 个 VSet RTL 失败另见
[REGION-VSETIVLI-VTYPE-VALID](REGION-VSETIVLI-VTYPE-VALID.md) 与
[VSET-KEEP-OLD-VTYPE](VSET-KEEP-OLD-VTYPE.md)。

## 关闭条件

设计/架构负责人提供 RegionIO/调度协议、DefaultConfig 的 VLEN/ELEN 和
`illegal_vtype_reserved_behavior` 选择，以及非 VSet 路径的独立行为合同；验证侧据合同
补充合法场景或有依据的覆盖排除，修复并复跑 VSet RTL 失败后再重新评估 Region 验收。
