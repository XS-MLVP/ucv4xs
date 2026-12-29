# BUG-001 Slice_3 读缺失请求的 TXREQ 地址低位与现有检查预期不一致

```ucv-bug
{
  "id": "BUG-001",
  "title": "Slice_3 读缺失请求的 TXREQ 地址低位与现有检查预期不一致",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "regress-1lwI09 / logs/l2.log SHA-256 a8c5eb544267518223fb5837a3c49b715f6b64fc2e0fc85534d311a9e4fbda57"
      ],
      "note": "独立检查要求保留原偏移，实测是行地址。需核对整行取数时的地址合同。"
    }
  ]
}
```

## 如何复现

在 `DefaultConfig` 下用种子 1 运行 `ucv run l2 --dut slice3 --workers 1 --seed 1`。在 [场景用例](../../../testbenches/slice3/tests/test_scenario_templates.py) 中查看 `test_directed_txreq_nonzero_offset_preserves_request_address` 和 `test_random_cold_a_txreq_mapping_replayed_seed` 的首个地址差异。

## 如何判读

输入地址为 `0xd2627c886d20`。[验证合同](../../spec/verification/slice3.md) 的 `M-T-REQ-ADDR` 要求保留请求低六位并将切片位设为 3，故期望 `0xd2627c886de0`。两例均观察到 `0xd2627c886dc0`，相差位 5。

当前 `MSHR.sv` 的 `io_tasks_txreq_bits_addr` 拼接把低六位置零。`TXREQ.sv` 插入切片号时保留了队列给出的低位。该路径可解释实测值。尚需结合读缺失生成整行请求的独立合同确认检查粒度。保留这两例 FAIL，暂不归为已确认的 RTL 缺陷。

这两个节点相对上次交付摘要新增，单凭节点差集无法判断设计回归。见[来源与运行收据索引](../../../manifest/slice3.json)。
