# IQ-ALU-BKU-VSET-OG0-CANCEL — OG0 cancel 同拍未阻止 Iq wakeup 发射

```ucv-bug
{
  "id": "IQ-ALU-BKU-VSET-OG0-CANCEL",
  "title": "IssueQueueAluBkuVset 在 OG0 cancel 有效时仍由匹配 0-latency Iq wakeup 发射 uop",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/iq_alu_bku_vset/tests/test_scenarios.py::test_og0_cancel_blocks_iq_wakeup",
        "UCAgent toffee-ut:ut run 20261227T024609Z-0307da36: 46 PASS / 1 FAIL"
      ],
      "note": "独立 og0Cancel/wakeupFromIQ 优先级合同未确认；保留真实 FAIL，不升级为已确认 RTL 缺陷"
    }
  ]
}
```

## 现象与独立预期

条目已接受且源仍 busy 时，同拍给出匹配 pdest 的 0-latency `wakeupFromIQ` 与对应
`og0Cancel`。按最小取消不变量，被取消的唤醒不得使依赖源在同拍进入可发射条件；当前
真实 RTL 仍产生一次 `deqDelay_0_valid=1`，并输出该条目的 `robIdx` 与 `psrc0`。

## 触发与复现

运行 `test_og0_cancel_blocks_iq_wakeup`。当前基线期望取消拍无出队，实测产生有效发射；
同轮无取消和 load-cancel 对照通过，排除“取消始终无效”或“环境未驱动取消”的解释。

## 依据与边界

`FC-FLUSH` / `CK-CANCEL-BOUNDARY` 当前为 `inferred`，缺少设计 owner 对
`og0Cancel` 与同拍 `wakeupFromIQ` 优先级的独立合同。候选修复应过滤同拍 `canIssue`
旁路，同时保持未取消唤醒和 load-cancel 行为不变；未应用、未复验。

## 关闭条件

确认独立取消优先级合同，修复后复跑原节点、无取消控制与 load-cancel 对照。合同确认前
保持 open。
