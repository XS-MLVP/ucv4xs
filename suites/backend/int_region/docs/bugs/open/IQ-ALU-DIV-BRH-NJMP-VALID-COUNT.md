# IQ-ALU-DIV-BRH-NJMP-VALID-COUNT — 四项同端口发射后有效计数仍为 1

```ucv-bug
{
  "id": "IQ-ALU-DIV-BRH-NJMP-VALID-COUNT",
  "title": "IssueQueueAluDivBrhNjmp 连续发射四项后 validCntDeqVec_0 仍为 1",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/iq_alu_div_brh_njmp/tests/test_scenarios.py::test_valid_counter_with_four_outstanding_issues",
        "UCAgent toffee-ut:ut run 20261227T030654Z-5fd77365: M-COUNTER-RESPONSE FAIL",
        "local ucv4xs rerun with UCV_SEED=1: 20 PASS / 2 FAIL"
      ],
      "note": "validCntDeqVec 的饱和与扣减合同仍为 inferred；保留真实 FAIL，不把饱和行为当作通过"
    }
  ]
}
```

## 现象与独立预期

同一 port 0 预置四个依赖同一 `psrc` 的 busy ALU 条目，随后用一次 WB wakeup
解除依赖并连续发射。真实 DUT 发出四个不同 ROB 后，`validCntDeqVec_0` 应为 0；
当前基线在该拍返回 1。UCAgent 静态审查指向已发射计数先饱和到 3 再扣减同拍发射的
路径，四次发射后的观测依次出现 `00010/00001/00000/00001`。

## 触发与复现

运行 `test_valid_counter_with_four_outstanding_issues`。先验证四项确实逐一发射且
ROB 身份不重复，再比较发射后的有效计数；当前基线期望
`count_after_four_issued=0`、实测为 `1`。同一场景族中的入队计数递增与单条发射/响应
路径通过，问题集中在四项同端口发射后的计数扣减。

## 关闭条件

确认 `validCntDeqVec` 对已发射未退休项的饱和、扣减和外部消费语义；若独立合同要求
四项发射后归零，修复计数宽度或更新逻辑，并复跑原节点及 1 至 5 项边界对照。合同
确认前保持 open。
