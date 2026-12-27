# PTWRepeaterNB UCAgent 复验记录（2026-12-27）

## 范围与身份

- 对象：`mmu/ptwrepeater`，RTL top `PTWRepeaterNB`。
- 基线：`public-9b0eeb0a5 / DefaultConfig`。
- 流程：UCAgent 2.7.2 `toffee-ut:ut`。
- 运行：`20261226T043904Z-9f0c3ec3`。

## 实际结果

- 全部用例：13 个，8 PASS / 5 FAIL。
- 功能用例：12 个，7 PASS / 5 FAIL；设施自检 1 PASS。
- 交付汇总：`FAIL`。
- 未确认要求：`FC-RESET`；静态候选 `S-FENCE` 保持 `unconfirmed`。

五个 FAIL 均来自同一冲刷延迟路径：`test_flush_sfence`、`test_flush_satp`、
`test_flush_vsatp`、`test_flush_hgatp`、`test_flush_virt`。UCAgent 初版按 RPT-05
“一拍后清除”预期执行，实测清除发生在两拍后；结合当前配置 `fenceDelay=2`，该失败已登记为
规格冲突 [PTWREPEATER-FENCE-DELAY](../../../../bugs/open/PTWREPEATER-FENCE-DELAY.md)，尚不能
据此认定 RTL 缺陷。

## 证据边界

完整工作区、日志与波形保存在忽略的 `results/wtz-ut/261-PTWRepeaterNB/`。当前规格已将
RPT-05 更正为按实例 `FenceDelay` 描述，但尚需按两拍合同新增精确时序用例并保留原五个
FAIL 作为历史证据；现有 `testbenches/ptwrepeater/` 未被覆盖。
