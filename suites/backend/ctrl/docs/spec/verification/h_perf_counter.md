# HPerfCounter — Verification spec

负责人：吴天择，`M-99445d8a66c0`。见[前端增量合同](../design/h_perf_counter.md)。

## 范围与假设

直接输入独立事件增量。模型按逻辑槽查表，使用 Python 整数运算在最终取模（按位操作和加法的低六位
不依赖高位）。监视器按 FIFO 比较，忽略起始三拍未知值，每例末尾再送三拍零保证末笔被检查。

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| HPC-01 | 逐槽选一、唯一标号、其余选零 | 前端源表 | 输出逐笔比对 | test_smoke、test_selector_and_operator_matrix |
| HPC-02 | 三算子笛卡尔积、重复选择、进位边界 | 两组归约和模运算 | 跨两组和高位配置对照 | test_selector_and_operator_matrix、test_operand_boundaries_and_duplicate_sources |
| HPC-03 | 连续变更输入及配置 | 第四沿可见 | 零、26、1 字面量序列及 FIFO | test_smoke、test_back_to_back_changes |

## 完成条件与缺口

检查后采样四槽各 27 个来源和全部 64 个算子组合，矩阵用例要求全中。自检拒绝错误增量和域外事务。
不证明 26 个事件的上游可达值、全部来源与算子的联合空间，也不含 HPerfMonitor 额外输出延迟。

### 基线复验（2026-12-26 UTC）

`public-9b0eeb0a5` / DefaultConfig，UCAgent 自定义检查器核对源码与模块绑定后执行：

```sh
ucv build ctrl --dut h_perf_counter --rtl-source release --require-unified-baseline
ucv run ctrl --dut h_perf_counter --seed 1 --workers 1 --require-unified-baseline
ucv report <run-dir>
```

`run-20261226T013939631272Z`：独立构建及原生冒烟通过，功能 4 PASS、自检 7 PASS，
`hardware_verdict=PASS`。功能组 100%（108 个来源槽位、64 种算子组合），顶层行 26/26、分支 18/18、翻转 524/590；合法域未驱动索引和算子的保留高位。

## 接入状态（2026-11-16）

`ctrl/h_perf_counter` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
