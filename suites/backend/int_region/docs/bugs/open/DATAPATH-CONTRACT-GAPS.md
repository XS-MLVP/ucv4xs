# DATAPATH-CONTRACT-GAPS — DataPath 全量用例通过但微架构与复位合同未确认

```ucv-bug
{
  "id": "DATAPATH-CONTRACT-GAPS",
  "title": "DataPath 42/42 通过但独立微架构/复位合同与 6 个静态候选未确认",
  "kind": "verification",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "UCAgent DataPath toffee-ut:ut run 20261228T025537Z-86bfc2e3: 42 PASS, 23/23 matrix cells",
        "DataPath functional coverage 100%; raw line 99.75%, branch 98.10%, toggle 96.28%",
        "UCAgent DataPath docs/delivery-summary.json: 10 unconfirmed requirements and 6 unconfirmed static candidates"
      ]
    }
  ]
}
```

## 现象

当前基线真实运行完成 42/42 PASS（34 个功能用例、8 个设施自检），23/23 个计划矩阵项
通过，功能覆盖 100%；原生覆盖的 line/branch/toggle 处置后达到配置阈值。但 DataPath
的 `design.md`/`verification.md` 仍是 TODO 草稿，10 条行为要求只能依据 RTL/Chisel
推断，`SC-RESET` 因缺少独立复位合同保持 deferred。

## 未确认范围

- `FC-ISSUE-ACCEPT`、`FC-S1-TRANSFER`、`FC-IQ-RESP`、`FC-RF-READ`、`FC-RF-WRITE`、
  `FC-RC-BYPASS`、`FC-FLUSH-CANCEL`、`FC-PC-FORWARD`、`FC-TOPDOWN`、`FC-RESET`。
- 静态候选：`S-ARB-DELAY-1`、`S-WB-SINGLE-1`、`S-RC-MULTIWRITE-OR-1`、
  `S-RF-MULTIWRITE-OR-1`、`S-EXU-VALID-1`、`S-VL-RESET-1`。

## 关闭条件

设计/架构负责人提供 public-9b0eeb0a5 DefaultConfig 的独立 DataPath 接口、仲裁、
写回冲突、RegCache 多写、取消优先级、PC 转发、统计和复位合同；验证侧按受影响场景
复核 oracle 与激励，补跑 reset/多写/竞争对照后再判定硬件通过。当前 42 PASS 只证明
已执行组合范围内的行为一致性。
