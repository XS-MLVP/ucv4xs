# 验证规格

<!-- ucv:work-index:start -->

## DUT 工作索引

由 `ucv docs --write` 从配方与 workspace 生成；每行是一个 DUT 的合同入口。
当前工程基线：`public-9b0eeb0a5`。接入观察不代表验证进度或验收结果。

负责人、当前工作、下一步、阻塞与验收证据维护在对应合同正文或关联任务中；
未认领不推断负责人；各 DUT 独立实现、选跑与验收。

| DUT / RTL top | 接入观察 | 验证合同 | 工作入口 |
|---|---|---|---|
| `clock_gate` / `ClockGate` | 旧基线观察 public-e716c7658；当前需重核 | [范围、工作与完成条件](clock_gate.md) | [实现、用例与命令](../../../testbenches/clock_gate/README.md) |
| `reset_gen` / `ResetGen` | 旧基线观察 public-e716c7658；当前需重核 | [范围、工作与完成条件](reset_gen.md) | [实现、用例与命令](../../../testbenches/reset_gen/README.md) |
| `async_reset_synchronizer_shift_reg_w1_d3_i0` / `AsyncResetSynchronizerShiftReg_w1_d3_i0` | 旧基线观察 public-e716c7658；当前需重核 | [范围、工作与完成条件](async_reset_synchronizer_shift_reg_w1_d3_i0.md) | [实现、用例与命令](../../../testbenches/async_reset_synchronizer_shift_reg_w1_d3_i0/README.md) |

<!-- ucv:work-index:end -->

`reset_gen` 已接入真实 RTL 测试环境、独立 checker 和覆盖，当前基线 8 项测试通过；开放
的父级复位树和覆盖边界使整体交付保持 `INCOMPLETE`。其余复位/时钟原语仍按各自合同推进。

按模块维护场景、独立预期、检查、覆盖与完成条件。

初始模块：[`clock_gate`](clock_gate.md)。新增模块由 `ucv info` 发现。
## 验证切点与集成责任

门控时钟与复位同步原语；父模块负责具体复位树、使能连接和跨域集成。

父级检查接口组合、仲裁、背压、redirect/reset/异常传播与端到端事务守恒；子级检查独立行为合同。父级实例化子模块不自动记作该子模块功能覆盖。

既有规格继续负责要求、合法域、独立预期和未证明范围。新增骨架逐项补合同与实现，未执行项保持未验证；复用 testbench 前先核对参数与接口。
