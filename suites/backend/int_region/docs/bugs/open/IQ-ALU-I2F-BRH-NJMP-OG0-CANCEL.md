# IQ-ALU-I2F-BRH-NJMP-OG0-CANCEL — OG0 cancel 未抑制 complex 池同拍 IQ wakeup bypass

```ucv-bug
{
  "id": "IQ-ALU-I2F-BRH-NJMP-OG0-CANCEL",
  "title": "IssueQueueAluI2fBrhNjmp 六个导出 og0Cancel lane 均未抑制 complex 池同拍 IQ wakeup 发射",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/iq_alu_i2f_brh_njmp/tests/test_scenarios.py::test_cancel_og0_blocks_bypass",
        "testbenches/iq_alu_i2f_brh_njmp/tests/test_scenarios.py::test_cancel_og0_all_lanes",
        "UCAgent toffee-ut:ut run 20261227T173001Z-62eca227: 63 PASS / 2 FAIL",
        "local ucv4xs rerun with UCV_SEED=1: 63 PASS / 2 FAIL"
      ],
      "note": "og0Cancel 与同拍 0-latency IQ wakeup 的优先级合同仍为 inferred；两个 FAIL 共用同一行为根因"
    }
  ]
}
```

## 现象与独立预期

complex 池中目标条目的源仍 busy 时，同拍驱动匹配的 0-latency
`wakeupFromIQ` 与对应 `og0Cancel`。按最小取消不变量，取消 lane 命中的 wakeup
不得在当拍形成可发射旁路；当前真实 DUT 在取消拍仍产生 deq0 有效输出并发射目标
身份。单 lane 用例和六个导出 lane 的全通道用例都复现该行为。

## 触发与复现

运行 `test_cancel_og0_blocks_bypass` 与 `test_cancel_og0_all_lanes`。单 lane
用例期望 `cancel_beat_valid=0, issued=[]`，实测 `1, [(69, 0, 0)]`；全 lane
用例中 `og0Cancel_0/2/4/6/7/8` 均得到相同发射。无取消控制用例正常发射，说明不能
通过关闭全部 bypass 修复。UCAgent 波形与静态审查将候选定位到
`OthersEntry_38.sv` 的 `cancelBypass` 聚合路径，并确认取消状态已置位但未屏蔽
同拍 `canIssue`。

## 关闭条件

确认 `og0Cancel` 与同拍 0-latency IQ wakeup 的优先级合同；若合同要求取消优先，
修复六个 lane 对应的 bypass 屏蔽并复跑两个 FAIL 节点、无取消正对照及其他未取消
lane 对照。合同确认前保持 open。
