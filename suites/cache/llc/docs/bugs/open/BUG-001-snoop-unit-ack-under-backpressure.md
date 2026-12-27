# BUG-001 SnoopUnit 背压期间 ack 解锁低索引槽后输出载荷切换

```ucv-bug
{
  "id": "BUG-001",
  "title": "SnoopUnit 背压期间 ack 解锁低索引槽后输出载荷切换",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "task-000055 / 20261226T190244Z-1318ed66 / BUG-001-CASE-004-public-9b0eeb0a5-backpressure-ack-payload-preempt / report.md sha256 fe1e6b665f45e92c0e47af87cd8990247e3dea51fecdee32b387fe9e061457f0",
        "task-000055 / 20261226T190951Z-26a55576 / BUG-001-CASE-005-public-9b0eeb0a5-full-backpressure-ack-payload-preempt / report.md sha256 508049c8627bb819c289ad85d41c440e24d2fc272e7ae8c76c38859accd0ab0e"
      ],
      "note": "定向与全量均复现。背压期间保持输出的合同仍待独立确认。"
    }
  ]
}
```

## 现象与独立预期依据

`DefaultConfig` 下，`io_out_ready=0` 且 `io_out_valid=1` 时，ack 解锁槽 0 后输出从槽 5 切至槽 0，期间未发生输出握手。
[设计规格](../../spec/design/snoop_unit.md) 的 `FC-BUFFER-ISSUE` 将保持要求列为推断。
[验证规格](../../spec/verification/snoop_unit.md) 对该行为执行严格比较。保留原始 FAIL，硬件归因仍为 unconfirmed。

## 触发步骤和对照

运行 `testbenches/snoop_unit/tests/test_scenario_templates.py::test_issue_backpressure_ack_unlock_hold`，种子为 1。
先阻塞槽 5 的输出，再由 ack 解锁低索引等待项。首次差异在 `snoop_unit.cycle[9]`。
同轮普通背压、轮询排空、ack 单项及多项匹配对照通过。

## 影响和证据

原报告在 t=16 和 t=17 观察到选择变化，`canFlow=0`，输出来自 `issueArb`。需独立确认是否允许握手前重选。
2026-12-26 的 BUG-001-CASE-004 定向运行有 16 PASS、1 FAIL。
同日 BUG-001-CASE-005 全量运行有 91 PASS、1 FAIL、4 UNCERTAIN。
[来源清单](../../../manifest/snoop_unit.json) 的 `open_findings` 分别记录两轮原报告、日志和波形的 SHA-256。
原件保存在对应 UCAgent 任务的 `ut_project/docs/bugs/open/` 下。
