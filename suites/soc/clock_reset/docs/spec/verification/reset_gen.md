# ResetGen — Verification spec

负责人：吴天择。`M-466d9f52baab`，对应[设计合同](../design/reset_gen.md)。

## 范围与假设

用 `ResetLevels` 提交正逻辑事务。独立倒计时模型只接收事务和已发生的上升沿数，不读取
DUT 的内部移位状态。Toffee `SyncDriver` 持有输入，`CombStable` 不走时钟即可检查异步响应，
`ClockCycles` 返回后再次检查。每次比较都通过后，才采样该转换。首笔强制置位不记覆盖。

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| RG1 | 两种源、释放中断、低电平窗口脉冲 | 选中源置位后需重新等待三沿 | 对比沿前和沿后两次读数 | `test_pulse_between_edges_restarts_release` |
| RG2 | 置位后连续释放四沿 | 固定轨迹 `1,1,0,0` | 同时检查释放沿前仍为 1 | `test_smoke` |
| RG3 | 扫描旁路持续到计时结束，或扫描时重新置位 | 旁路不冻结计时 | 退出扫描立即核对 | `test_scan_does_not_freeze_timer` |
| RG1–3 | 释放剩余 0/1/2/3 沿 × 四个控制位全部取值 | 前史倒计时与旁路选择 | 每组后再观察四拍，防止隐藏状态错误 | `test_release_phase_cross_controls`，64 个 bin |

## 完成条件与缺口

在 `public-9b0eeb0a5`（源码 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`）从锁定整芯片 release 提取，
`ResetGen.sv` SHA-256 为 `aaea457992f529f61cbdfd401fde37709b028a933fe92925bafd6f2fd76ed25a`。
由 XEngine 持有时钟时不能直接调用 `RefreshComb`，使用 `CombStable` 采样。
自检拒绝未知前态、非法电平及提前/延迟释放的注错响应。结论限于上述参数与数字合同；下一步由父级验证跨域复位树。

### 本次实测（2026-12-26 UTC）

首次运行因执行中验证源码变动被判为 `ERROR`，不计为通过。冻结输入后，UCAgent 以自定义
`BashScriptChecker` 先核对源码锁、模块 ID 和合同，再执行下列命令（最后一步传入本次输出目录）：

```sh
ucv build clock_reset --dut reset_gen --rtl-source release --require-unified-baseline
ucv run clock_reset --dut reset_gen --seed 1 --workers 1 --require-unified-baseline
ucv report <run-dir>
```

`run-20261226T005524977381Z`：独立构建成功，原生冒烟 PASS；功能 11 PASS、环境自检 3 PASS，
`hardware_verdict=PASS`。Toffee 已检查转换 64/64。仅统计 `ResetGen.sv` 的 LCOV：9/9 行、
7/8 分支，未命中第 76 行初始化块的 else，未作豁免。此结果不代表全工程迁移验收。

## 接入状态（2026-11-16）

`clock_reset/reset_gen` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
