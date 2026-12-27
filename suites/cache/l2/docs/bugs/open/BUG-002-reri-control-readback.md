# BUG-002 RERI 控制命令位的读回值与参考模型不一致

```ucv-bug
{
  "id": "BUG-002",
  "title": "RERI 控制命令位的读回值与参考模型不一致",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "regress-ZlKRvY / logs/l2.log sha256 533bec3b73407a22d6593143f85d1dcfe00c838016e79c3d8296c3f1bf794f55",
        "task-000057 / BUG-001-CASE-001-control-srdp-sinv-readback/report.md sha256 d10c399d9c6de7aecb9f88ede45b382417d18f1a037d5709397e49a30994aa4f",
        "task-000057 / BUG-003-CASE-001-control-srdp-sinv-readback-full/report.md sha256 d122999d60a338db63465a7c16cd862b88905589f2362cd4e8e5176e6937893e"
      ],
      "note": "保留独立比较失败。硬件归因需要独立寄存器合同。"
    }
  ]
}
```

## 复现与检查

在 DefaultConfig 下运行 `ucv run l2 --dut reri_error_adapter --seed 1 --workers 1`。查看节点 `testbenches/reri_error_adapter/tests/test_scenario_templates.py::test_template_csr_control_fields_masks_and_event_side_effect`。

在复位后对槽 0 的 Control 写入全一值并立即读回。比较时刻的预期为 `0xf003fffe000000ff`，实际为 `0xf000fffe000000ff`。两者仅在 SRDP 和 SINV 所在的位 49、48 不同。EID 是倒计数，须按同一拍比较。需由寄存器合同确认命令位在写后是否可读、何时清除。

[验证合同](../../spec/verification/reri_error_adapter.md) · [来源与运行证据](../../../manifest/reri_error_adapter.json)
