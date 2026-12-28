# PTWFILTER-CAPACITY-READY-GAP — 当前 PTWFilter 顶层缺少请求 ready，FIL-01 背压合同无法验证

```ucv-bug
{
  "id": "PTWFILTER-CAPACITY-READY-GAP",
  "title": "PTWFilter 当前基线顶层缺少 io_tlb_req_0_ready，FIL-01 满队列背压合同无法验证",
  "kind": "spec",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "docs/spec/verification/evidence/reports/ptwfilter-ucagent-20261227.md",
        "UCAgent PTWFilter run 20261227T162654Z-df56dc94: 2 PASS, stage 36 INCOMPLETE; M-CAP-FULL-BACKPRESSURE gap",
        "PTWFilter/rtl/PTWFilter.sv exposes io_tlb_req_0_valid and io_ptw_req_0_ready, but no io_tlb_req_0_ready"
      ]
    }
  ]
}
```

## 现象

当前 `public-9b0eeb0a5 / DefaultConfig` 的 `PTWFilter` 生成顶层有
`io_tlb_req_0_valid`，没有 `io_tlb_req_0_ready`。现有功能点 `FIL-01` 要求 8 项
满队列时 `tlb_req_0_ready=0`、drain 后恢复，UCAgent 因此无法在公开端口判断满队列
是否接受或静默丢弃，`M-CAP-FULL-BACKPRESSURE` 保持 gap，流程停在阶段 36。

## 证据与边界

UCAgent 独立工程实际执行 2 PASS，容量观察可确认 8 条不同请求各发射一次、满队列
第 9 次无发射，但缺少 ready 端口不能证明上游被正确背压。该问题属于当前基线接口
与旧合同不一致，不是已确认 RTL 缺陷；现有 `testbenches/ptwfilter/` 未被覆盖。

## 关闭条件

PTWFilter 接口/设计负责人确认当前变体是否应导出 `io_tlb_req_0_ready`，或明确裁剪后
的背压责任归属与合法上游行为。补齐真实端口或更新独立合同后，恢复 UCAgent 阶段 36
并复跑容量、满队列释放和 backpressure 场景。
