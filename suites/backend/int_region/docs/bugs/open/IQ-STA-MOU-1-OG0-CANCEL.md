# IQ-STA-MOU-1-OG0-CANCEL — OG0 cancel 同拍仍允许匹配 IQ wakeup 发射

```ucv-bug
{
  "id": "IQ-STA-MOU-1-OG0-CANCEL",
  "title": "IssueQueueStaMou_1 在 OG0 cancel 与匹配 0-latency IQ wakeup 同拍时仍发射条目",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/iq_sta_mou_1/tests/test_scenarios.py::test_eligibility_cancel",
        "testbenches/iq_sta_mou_1/tests/test_scenarios.py::test_wakeup_cancel",
        "UCAgent toffee-ut:ut run 20261227T173958Z-b7db1491: 32 PASS / 3 FAIL",
        "local ucv4xs rerun with UCV_SEED=1: 32 PASS / 3 FAIL"
      ],
      "note": "og0Cancel 与同拍 IQ wakeup 的优先级合同仍为 inferred；两个 FAIL 共用同一取消行为"
    }
  ]
}
```

## 现象与独立预期

目标条目依赖源仍 busy 时，同拍给出匹配 `psrc` 的 0-latency IQ wakeup 与对应
`og0Cancel`。按最小取消不变量，被取消的唤醒不得在当拍形成有效发射；当前基线在
`test_eligibility_cancel` 和 `test_wakeup_cancel` 都观察到 `deq_valid` 为真。

## 触发与复现

运行两个节点。`test_eligibility_cancel` 的 `M-ELIG-CANCEL` 期望 `False`、实测
`True`；`test_wakeup_cancel` 的 `M-WAKEUP-CANCEL` 同样失败。同轮未取消唤醒和普通
发射控制通过，排除了环境未驱动 wakeup 或队列不可发射的解释。

## 关闭条件

确认 `og0Cancel` 与同拍 IQ wakeup 的优先级合同；若合同要求取消优先，修复发射资格
旁路并复跑两个节点、无取消正对照和不匹配取消对照。合同确认前保持 open。
