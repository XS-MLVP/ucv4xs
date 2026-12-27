# PTWREPEATER-FENCE-DELAY — RPT-05 固定一拍与当前配置的两级冲刷延迟冲突

```ucv-bug
{
  "id": "PTWREPEATER-FENCE-DELAY",
  "title": "PTWRepeaterNB 的 RPT-05 固定一拍与当前配置的两级冲刷延迟冲突",
  "kind": "spec",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "docs/spec/verification/functional-points/functional-points-l2-leaves.md",
        "ToffeeUT PTWRepeaterNB tests/test_repeater.py::test_flush_{sfence,satp,vsatp,hgatp,virt}"
      ]
    }
  ]
}
```

## 现象

UCAgent 2.7.2 的 `toffee-ut:ut` 在 `public-9b0eeb0a5 / DefaultConfig` 上按
[RPT-05](../../spec/verification/functional-points/functional-points-l2-leaves.md) 原一拍预期执行。
五个独立用例均为 FAIL，分别仅脉冲一次 `io_sfence_valid`、`io_csr_satp_changed`、
`io_csr_vsatp_changed`、`io_csr_hgatp_changed` 或 `io_csr_priv_virtChanged`。
五者共用同一条延迟路径。判定限于规格与配置差异，尚无依据认定 RTL 清除过晚。

## 复现与拍号

复位后先发出请求 A 并让 PTW 接收。再同时送入请求 B 和 A 的响应，保持 PTW 请求和 TLB 响应的下游 ready 为零。
两个槽均满时在上升沿 E 采入冲刷脉冲，次拍撤销。下表为各沿更新后、下次握手前的稳定值。

| 时点 | 原 RPT-05 预期的两路 valid | 实测 ptw_req_0_valid、tlb_resp_valid | 实测 tlb_req_0_ready |
|---|---|---|---|
| E 后 | 1、1 | 1、1 | 0 |
| E+1 后 | 0、0 | 1、1 | 0 |
| E+2 后 | 0、0 | 0、0 | 1 |

原测试在相应的下降沿快照 4、5、6 比较。第 5 个索引处首次出现分歧，不能据此推断永久阻塞。

## 依据与关闭条件

香山 `src/main/scala/xiangshan/cache/mmu/MMUConst.scala` 的 TLBParameters 默认
`fenceDelay=2`。`frontend/Frontend.scala` 的 ITLB 中继传入 `itlbParams.fenceDelay`，
`cache/mmu/Repeater.scala` 使用 `DelayN(..., FenceDelay)`。
发布包 `PTWRepeaterNB.sv` 第 400–406 行将五个来源合并送入 `DelayN_6`。
`DelayN_6.sv` 第 52–56 行的两个寄存器依次采入，随后由
`PTWRepeaterNB.sv` 第 313–314 行同步清除 sent 和 recv。
原有等待稳定后再检查的场景不能区分这两种延迟。

需用已确认的实例配置单独复验五个来源，断言清除前保持、应清拍同时清除和清除后重新接收。
补查冲刷与握手重叠的优先级。保留旧预期产生的五个 FAIL，并另记复验结果。
