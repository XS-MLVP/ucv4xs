# IQ-ALU-MUL-RESPONSE-FAIL-NO-RETRY — failed 响应后未观察到同一身份重发

```ucv-bug
{
  "id": "IQ-ALU-MUL-RESPONSE-FAIL-NO-RETRY",
  "title": "IssueQueueAluMul 在 failed 响应后没有按独立生命周期模型重发同一 UID",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/iq_alu_mul/tests/test_scenarios.py::test_response_hold_fail_retry_success_clear",
        "UCAgent toffee-ut:ut run 20261227T170010Z-c208a407: M-RESP-FAIL-RETRY FAIL",
        "local ucv4xs rerun with UCV_SEED=1: 26 PASS / 3 FAIL"
      ],
      "note": "失败响应重试阶段合同仍为 inferred；保留真实 FAIL"
    }
  ]
}
```

## 现象与独立预期

对 port 0 和 port 1 分别发射条目，先观察响应保持，再发送失败响应，最后发送
最终成功响应。按独立响应状态机，失败响应不应结清未决身份，条目应在有限窗口内
再次发射；当前基线在失败后没有重发，最终成功清除和响应保持两个对照却通过。

## 触发与复现

运行 `test_response_hold_fail_retry_success_clear`。期望失败重试 UID 为
`{0: 82, 1: 83}`，实测为 `{0: None, 1: None}`；同轮响应保持和最终成功清除
均 PASS，说明失败不是由响应驱动未生效或队列空闲造成。静态审查记录
`OthersEntry_72.sv` 的 `S-RESP-1` 最终成功/取消竞争候选。

## 关闭条件

确认失败响应后的重试资格与响应阶段合同；若合同要求重发，修复 issued/valid 状态
恢复路径，复跑原节点、成功清除对照和失败响应后有限窗口对账。合同确认前保持 open。
