# BUG-003 RERI 可纠正错误计数的饱和与回绕分歧

```ucv-bug
{
  "id": "BUG-003",
  "title": "RERI 可纠正错误计数的饱和与回绕分歧",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "regress-ZlKRvY / logs/l2.log sha256 533bec3b73407a22d6593143f85d1dcfe00c838016e79c3d8296c3f1bf794f55",
        "task-000057 / BUG-002-CASE-001-ce-counter-wrap/report.md sha256 b40c2e3b05a11cdf2e9fedf5a5f66ba746f431061e0c3abec8f5d7ad30125758",
        "task-000057 / BUG-004-CASE-001-ce-counter-wrap-full/report.md sha256 8af9d8618d421afff221e2b2f695941a1d69fb1c8aeae04a8daaeb0fcb99dff7"
      ],
      "note": "保留独立比较失败。硬件归因需要独立寄存器合同。"
    }
  ]
}
```

## 复现与检查

在 DefaultConfig 下运行 `ucv run l2 --dut reri_error_adapter --seed 1 --workers 1`。查看节点 `testbenches/reri_error_adapter/tests/test_scenario_templates.py::test_template_error_ce_saturating_count_and_overflow_history`。

对槽 0 建立计数临界历史并注入下一次可纠正错误，读取 Status。预期为 `0xffff000003221043`，实际为 `0x0000000003221043`。低 48 位一致，高 16 位计数回到零。需核对计数预置方式、饱和或回绕语义及溢出保持规则。

[验证合同](../../spec/verification/reri_error_adapter.md) · [来源与运行证据](../../../manifest/reri_error_adapter.json)
