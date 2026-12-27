# IQ-ALU-DIV-BRH-NJMP-OG0-CANCEL — 同拍 OG0 cancel 未阻止匹配 IQ wakeup 发射

```ucv-bug
{
  "id": "IQ-ALU-DIV-BRH-NJMP-OG0-CANCEL",
  "title": "IssueQueueAluDivBrhNjmp 在匹配 0-latency Iq wakeup 与 OG0 cancel 同拍时仍发射 uop",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/iq_alu_div_brh_njmp/tests/test_scenarios.py::test_cancel_match_and_mismatch",
        "UCAgent toffee-ut:ut run 20261227T030654Z-5fd77365: M-CANCEL-MATCH FAIL",
        "local ucv4xs rerun with UCV_SEED=1: 20 PASS / 2 FAIL"
      ],
      "note": "外部 og0Cancel 与同拍 wakeupFromIQ 的优先级合同仍为 inferred；保留真实 FAIL，不升级为已确认 RTL 缺陷"
    }
  ]
}
```

## 现象与独立预期

条目已接受且依赖源仍为 busy 时，同拍给出匹配 `psrc` 的 0-latency
`wakeupFromIQ` 与对应 `og0Cancel`。按最小取消不变量，被取消的唤醒不应使该条目
进入可发射状态；当前真实 RTL 仍在下一上升沿产生一次 `deqDelay_0_valid=1`，输出
被取消条目的 ROB 身份。

## 触发与复现

运行 `test_cancel_match_and_mismatch`。同轮的无取消 IQ wakeup 正对照与 load-cancel
对照均通过，排除了“环境未驱动取消”或“正常 IQ wakeup 不可用”的解释。UCAgent
静态审查在 `MultiWakeupQueue_1.sv` 观察到 `cancelSel_0=1` 后
`io_commonOut_canIssue` 与 `io_commonIn_deqSel` 仍同时为 1，随后发射输出有效。

## 关闭条件

由设计负责人确认 `og0Cancel` 与同拍 `wakeupFromIQ` 的优先级合同；若合同要求抑制，
修复同拍发射旁路并复跑原节点、无取消正对照与 load-cancel 对照。合同确认前保持
open。
