# PTWFilter UCAgent 复验记录（2026-12-27）

## 范围与身份

- 对象：`mmu/ptwfilter`，RTL top `PTWFilter`。
- 基线：`public-9b0eeb0a5 / DefaultConfig`。
- 流程：UCAgent 2.7.2 `toffee-ut:ut`。
- 运行：`20261227T162654Z-df56dc94`。

## 实际结果

- 全部用例：2 个，2 PASS；其中功能用例 1 PASS，设施自检 1 PASS。
- 交付汇总：`INCOMPLETE`。
- 未确认要求：`FIL-RESET`、`FIL-CAPACITY`。
- 静态候选：`S-CAP-1`、`S-FLUSH-1` 为 `unconfirmed`；`S-CONC-1` 为 `out-of-domain`。

## 未完成原因

UCAgent 生成顶层未导出 `io_tlb_req_0_ready`，因此无法构造 `M-CAP-FULL-BACKPRESSURE`
要求的合法背压，`FIL-01` 合同与生成接口之间存在缺口。流程因此在阶段 36 停止，未进入最终
交付阶段。该结果不能写成全功能通过，也不能作为 RTL 缺陷。问题已登记为
[PTWFILTER-CAPACITY-READY-GAP](../../../../bugs/open/PTWFILTER-CAPACITY-READY-GAP.md)。

## 证据边界

完整工作区、生成 RTL、日志与交付清单保存在忽略的 `results/wtz-ut/47-PTWFilter/`。
现有 `testbenches/ptwfilter/` 具备 13 个文件和更完整的本地事务适配，本轮没有用不完整的
UCAgent 工程覆盖它。后续需从构建配方导出真实 ready 端口，或由设计 owner 明确该验证边界，
再恢复生成工程并完成容量/背压合同。
