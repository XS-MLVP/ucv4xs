# IQ-STA-MOU-1-FLUSH-READY — flush 高有效拍仍向同拍 enqueue 宣告 ready

```ucv-bug
{
  "id": "IQ-STA-MOU-1-FLUSH-READY",
  "title": "IssueQueueStaMou_1 在 flush 有效拍仍以 ready 接受同拍 enqueue",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/iq_sta_mou_1/tests/test_scenarios.py::test_flush_rejects_same_cycle_enqueue",
        "UCAgent toffee-ut:ut run 20261227T173958Z-b7db1491: M-FLUSH-NO-ENQ FAIL",
        "local ucv4xs rerun with UCV_SEED=1: 32 PASS / 3 FAIL"
      ],
      "note": "flush 与同拍 enqueue 握手的独立合同仍为 inferred；保留真实 FAIL"
    }
  ]
}
```

## 现象与独立预期

队列已有条目时，在施加高电平 flush 的同一拍保持一条合法 enqueue 输入。按最小
flush 隔离不变量，该拍的新 enqueue 不应被握手接受；当前基线在 flush 拍仍报告
`enq_0_ready=1`，输入 valid 与 ready 同时成立，因此被记录为接受。

## 触发与复现

运行 `test_flush_rejects_same_cycle_enqueue`。期望
`actual_accepted=0`，实测为 `1`；前置 `prior_ready` 与 `enq_0_valid` 均由真实
端口采样，未使用内部信号作为答案。该问题与取消路径的 FAIL 独立，根因集中在
flush 同拍 ready/accept 语义。

## 关闭条件

确认 flush 对同拍 enqueue 的优先级与 ready 合同；若合同要求拒绝，修复 ready 门控
并复跑原节点、flush 后恢复入队正对照和 flush 范围对照。合同确认前保持 open。
