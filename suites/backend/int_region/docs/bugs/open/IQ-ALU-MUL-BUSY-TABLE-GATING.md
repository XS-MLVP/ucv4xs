# IQ-ALU-MUL-BUSY-TABLE-GATING — busyTableWrite=2 时第二条 MUL 仍发射

```ucv-bug
{
  "id": "IQ-ALU-MUL-BUSY-TABLE-GATING",
  "title": "IssueQueueAluMul 在 busyTableWrite=2 时仍允许第二条 MUL 条目发射",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/iq_alu_mul/tests/test_scenarios.py::test_busy_table_mul_gating_candidate",
        "UCAgent toffee-ut:ut run 20261227T170010Z-c208a407: M-BUSY-TABLE FAIL",
        "local ucv4xs rerun with UCV_SEED=1: 26 PASS / 3 FAIL"
      ],
      "note": "MUL busy-table 门控的独立合同仍为 inferred；保留真实 FAIL"
    }
  ]
}
```

## 现象与独立预期

连续向队列提交两条 MUL 条目，第一条发射后 `busyTableWrite` 变为非零
`2`。按独立 busy-table 门控模型，第二条 MUL 在 busy bit 有效期间不应发射；
当前基线第二条仍产生 deq 响应，且响应前观察到的 `busyTableWrite` 为 `2`。

## 触发与复现

运行 `test_busy_table_mul_gating_candidate`。期望
`mul_b_issued_while_busy=False`、`mul_b_pre_busy=0`；实测分别为
`True`、`2`。同一用例确认 `mul_a_issued=True`、`mul_a_busy_nonzero=True`，
排除了 busy table 从未写入或第一条 MUL 未发射的解释。静态审查记录
`FuBusyTableWrite_35.sv` 写端与 `FuBusyTableRead_35.sv` 读端位映射不一致候选
`S-BUSY-1`。

## 关闭条件

确认 MUL busy bit 的写端/读端编码和门控时机；若合同要求连续 MUL 互斥，修复
写端位映射或读端门控并复跑原节点、ALU 对照和单 MUL 正对照。合同确认前保持 open。
