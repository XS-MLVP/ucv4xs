# perfEventsModule — Verification spec

负责人：吴天择。`M-4a04145ba3c1`，单个配置镜像，见[设计合同](../design/perf_events_module.md)。

## 范围与假设

每例先复位。每拍驱动 Access 后稳定采样、过一个上升沿再采样；模型只从请求和先前期望推导，
不以 DUT 读回更新自身。按两次全字比较通过后才累计写转换。

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| PE-01 | 非零前态复位与写并发、撤销复位、禁止写 | 复位优先，写只在沿后生效 | 两相 Readback | test_smoke、test_walk_and_disabled_write |
| PE-02 | 64 位走一与全一干扰 | 字段表的 RW 掩码 | 检查保留位、相邻字段与最高位 | test_walk_and_disabled_write |
| PE-03 | 逐槽预置合法值再写全编码，并行修改邻槽和 RW | 合法值集合及局部保留 | 全字异或定位 | test_field_local_warl，3×4×32 |

## 完成条件与缺口

要求三组逐槽转换全命中、所有沿前后比较通过。自检用字面量混合合法/非法写，
分别污染六处读值和两个采样相位。未穷举 64 位联合空间；地址分发、计数器算术和权限由父级另验。

### 基线复验（2026-12-26 UTC）

`public-9b0eeb0a5` / DefaultConfig，UCAgent 自定义检查器核对源码与模块绑定后执行：

```sh
ucv build ctrl --dut perf_events_module --rtl-source release --require-unified-baseline
ucv run ctrl --dut perf_events_module --seed 1 --workers 1 --require-unified-baseline
ucv report <run-dir>
```

`run-20261226T013642419267Z`：独立构建及原生冒烟通过，功能 3 PASS、自检 6 PASS，
`hardware_verdict=PASS`。逐槽 384/384，顶层行 48/48、分支 11/12、翻转 354/384；保留位和合法算子高位不产生有效置一，不扩大豁免。

## 接入状态（2026-11-16）

`ctrl/perf_events_module` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
