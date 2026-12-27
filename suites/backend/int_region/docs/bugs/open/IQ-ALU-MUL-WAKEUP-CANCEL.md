# IQ-ALU-MUL-WAKEUP-CANCEL — 被 OG0 cancel 取消的 IQ wakeup 仍发射

```ucv-bug
{
  "id": "IQ-ALU-MUL-WAKEUP-CANCEL",
  "title": "IssueQueueAluMul 在匹配 0-latency Iq wakeup 与 OG0 cancel 同拍时仍发射 uop",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/iq_alu_mul/tests/test_scenarios.py::test_wakeup_reject_mismatch_and_cancel",
        "UCAgent toffee-ut:ut run 20261227T170010Z-c208a407: M-WAKEUP-REJECT FAIL",
        "local ucv4xs rerun with UCV_SEED=1: 26 PASS / 3 FAIL"
      ],
      "note": "外部 og0Cancel 与同拍 wakeupFromIQ 的优先级合同仍为 inferred；保留真实 FAIL"
    }
  ]
}
```

## 现象与独立预期

条目已接受且源仍 busy 时，同拍给出匹配 `pdest` 的 0-latency `wakeupFromIQ`
与对应 `og0Cancel`。按最小取消不变量，被取消的唤醒不得使该条目进入可发射条件；
当前真实 DUT 仍产生一次 `deqDelay_0_valid=1`。无取消唤醒正对照和不匹配唤醒对照均
通过，排除了环境未驱动取消或一般 wakeup 路径失效的解释。

## 触发与复现

运行 `test_wakeup_reject_mismatch_and_cancel`。期望取消子项为 `True`，实测为
`False`；独立输入历史确认取消信号和匹配 IQ wakeup 位于同一事务周期。UCAgent
静态审查把候选定位到 `OthersEntry_66.sv` 的 `canIssue` 路径和同拍唤醒旁路。

## 关闭条件

确认 `og0Cancel` 与同拍 `wakeupFromIQ` 的优先级合同；若合同要求抑制，修复同拍
发射旁路并复跑原节点、无取消正对照及 load-cancel 对照。合同确认前保持 open。
