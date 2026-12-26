# TopDownGen — Verification spec

负责人：吴天择，`M-8b0dff027e9a`。见[设计合同](../design/top_down_gen.md)。

## 范围与假设

环境从计数派生 issued，拒绝与前拍 store 冲突的整数计数。保存三拍事务，用窗口计算期望，
从第四沿起每拍比较全部六个 6 位输出。计数端点和任意访存标志组合用于边界压力，不断言父级均可达。

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| TD-01 | 3/4 边缘及 32×32 端口压力 | 数学求和与参数阈值 | 六路全字 | test_count_port_sweep、test_smoke |
| TD-02 | 无发射、整数、仅浮点、混合 | 计数分类与下一拍 replay | load 位 | test_issue_class_cross_memory |
| TD-03 | 连续交替 store、SQ/SB 单独及同时满 | A 与 B 的发射对应关系 | 字面量 0/1/0 及窗口 | test_store_alignment |
| TD-04 | 含空洞的 miss 组合、无 replay | 必须全前缀成立 | 三个 miss 独立通道 | test_smoke、test_issue_class_cross_memory |

## 完成条件与缺口

四类发射窗口与六个访存位的 64 种组合在判定后全命中。含 L2 空洞正例、逐输出翻转反例与越界拒绝。
不证明父级各路延迟、重放原因或实际发射峰值；未观察上电前三拍。

### 基线复验（2026-12-26 UTC）

`public-9b0eeb0a5` / DefaultConfig，UCAgent 自定义检查器核对源码与模块绑定后执行：

```sh
ucv build ctrl --dut top_down_gen --rtl-source release --require-unified-baseline
ucv run ctrl --dut top_down_gen --seed 1 --workers 1 --require-unified-baseline
ucv report <run-dir>
```

`run-20261226T014133823632Z`：独立构建及原生冒烟通过，功能 4 PASS、自检 7 PASS，
`hardware_verdict=PASS`。功能窗口 256/256；顶层行 18/18、无分支记录、翻转 90/150；剩余为六个布尔增量的五个恒零高位各两个方向。

## 接入状态（2026-11-16）

`ctrl/top_down_gen` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
