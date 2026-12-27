# BUG-006 Stash 数据目标的正向证据缺失

```ucv-bug
{
  "id": "BUG-006",
  "title": "Stash 数据目标的正向证据缺失",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "regress-ecaWfZ / logs/l2.log sha256 09c5dfbeda2924d017ffcd32ea4504a07724aa81a35d34ddc1497039f0c38470",
        "replay-oNVLpT / run/manifest.json sha256 547afd5af6352871f4dda0adca0fa9443fa8430b741e5a92ada3f9d86f1b9014",
        "replay-5MX2tQ / run/manifest.json sha256 cb86a1a0dadddbfcac1c8f5bf31bbbdf09cba9d1b960cfde29893db33390bcfd"
      ],
      "note": "保留比较差异，待复核适用范围。"
    }
  ]
}
```

## 复现条件与范围

使用 DefaultConfig 和种子 1 运行 `ucv run l2 --dut coupled_l2 --workers 3 --seed 1`，查看以下节点。

- `testbenches/coupled_l2/tests/test_chi_data_scenarios.py::test_chi_rx_routing_targets[parent_reset]`

响应路径观察到了 stash；数据路径只绑定了 DAT 流水级、MMIO 和四个切片。既有检查期望的 dat_stash 或 dat_prefetcher 不在该观察集合内，因而当前测试本身无法证明数据送达。不能把流水级有效或未误投切片当成正向送达，需先确认该事务的合法响应类型和实际数据接收端。此项归为检查范围缺口，不能据此指认 RTL 丢数。

### 在相同原生构建上分离路由与背压

按原用例顺序重放。第 103 拍注入 MMIO DAT 后，第 104 至 118 拍的上升沿前均为流水级 valid=1、ready=0、txnID=0x800，MMIO 目标有效。第 111 拍注入的 Stash DAT 在该窗口没有从流水级输出，不能把前一个事务的 valid 记给它。重放保留 M-CHI-RX-STASH 失败。

重新复位并先发 Stash DAT。第 28 拍记录到 txnID=0x100、opcode=4 的流水级握手，四个切片和 MMIO 的数据有效位均为零。第 42 拍的 txnID=0x20 对照在切片 0 有效。当前 CoupledL2.sv 以 txnID[11]=0 且 txnID[8]=1 选择 Stash，允许 RXDAT 流水级前进。StashPrefetcher.sv 导出 RXRSP 通路，未见独立的 RXDAT 目标。原用例和独立诊断均不能证明 Stash 消费了数据。核对协议前保留合同缺口。逐拍摘要与附加运行哈希见清单 stash_diagnostics，未计入全量统计。

[验证合同](../../spec/verification/coupled_l2.md) · [运行收据索引](../../../manifest/coupled_l2.json)
