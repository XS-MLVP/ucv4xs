# BUG-004 部分行写入后的上半行与参考数据不符

```ucv-bug
{
  "id": "BUG-004",
  "title": "部分行写入后的上半行与参考数据不符",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "regress-ecaWfZ / logs/l2.log sha256 09c5dfbeda2924d017ffcd32ea4504a07724aa81a35d34ddc1497039f0c38470",
        "历史记录 BUG-001-CASE-001-partial-write-clears-high-half / report.md sha256 5748f3da98343bc175fea963cdd6e4f8cbd56758d33cdcbc6f3a81e35c5eb82b"
      ],
      "note": "保留比较差异，待复核适用范围。"
    }
  ]
}
```

## 复现条件与范围

使用 DefaultConfig 和种子 1 运行 `ucv run l2 --dut coupled_l2 --workers 3 --seed 1`，查看以下节点。

- `testbenches/coupled_l2/tests/test_l1_mmio_scenarios.py::test_l1_partial_write_preserves_disabled_half[parent_reset]`

受控地址 0x80004000 原有两拍内容。更新低 32 字节后，读回的第一拍符合预期，第二拍为零，参考模型预期保留原上半行。需核对这类 C 通道 size=5 事务的生产许可与子行合并责任。

[验证合同](../../spec/verification/coupled_l2.md) · [运行收据索引](../../../manifest/coupled_l2.json)
