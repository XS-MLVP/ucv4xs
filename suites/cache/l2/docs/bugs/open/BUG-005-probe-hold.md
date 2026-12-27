# BUG-005 探测通道阻塞期间载荷改变

```ucv-bug
{
  "id": "BUG-005",
  "title": "探测通道阻塞期间载荷改变",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "regress-ecaWfZ / logs/l2.log sha256 09c5dfbeda2924d017ffcd32ea4504a07724aa81a35d34ddc1497039f0c38470"
      ],
      "note": "保留比较差异，待复核适用范围。"
    }
  ]
}
```

## 复现条件与范围

使用 DefaultConfig 和种子 1 运行 `ucv run l2 --dut coupled_l2 --workers 3 --seed 1`，查看以下节点。

- `testbenches/coupled_l2/tests/test_pending_probes.py::test_pending_probes[initial-parent_reset]`

原始输入投影在 slice 0 的第 1366 个观察沿触发 B 通道载荷保持检查。核对上一拍有效且尚未接受的 Probe 与本拍 opcode、param、address 和 data，结合上游仲裁与下游 ready 判断保持义务。

[验证合同](../../spec/verification/coupled_l2.md) · [运行收据索引](../../../manifest/coupled_l2.json)
