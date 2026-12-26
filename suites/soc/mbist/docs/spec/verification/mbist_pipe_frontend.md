# MbistPipeFrontend — Verification spec

负责人：吴天择。`M-5356a2cb7f35`，见[分发与返回合同](../design/mbist_pipe_frontend.md)。

## 范围与假设

逐拍驱动 Command 和独立 Returns，沿前后检查 31 路全部字段及上游应答。模型以命令历史和阵列区间表
推导，首次激活前仅无复位的流水返回未知。各路注入独立标记，未选路也保持非零以暴露串扰。

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| MP-01 | 有效命令后空操作、撤销请求、越界、热复位 | 分离请求、控制和载荷更新条件 | 两相观测 | test_smoke、test_unmapped_and_control_stress |
| MP-02 | 单播全编号读写、广播走一及清零 | 阵列区间与位宽余数 | 每路九字段 | test_all_routes_and_widths、test_broadcast_walk_and_clear |
| MP-03 | req 开关 × 无/单路/全 ACK | 登记请求与返回集合 | 上游 ACK 和全扇出 | test_request_and_ack_matrix |
| MP-04 | 流水转直连、保持和逐路隔离 | 前后两次阵列身份与按位或 | 192 位全字 | test_transition_between_registered_and_direct、test_isolated_response_patterns |

## 完成条件与缺口

246×2 单播读写全部命中且完整检查通过；自检污染路由、最高返回位和 ACK。
越界 246..255、同时读写和任意子端响应均为结构压力，不证明 SRAM 算法、真实存储内容与系统级时序。
`run-20261226T014456222439Z` 首轮 5 FAIL、7 PASS：自检误把流水 0 按直连 0 的 48 位截断；
依据端口表修正 138 位字面量、保留直连截断对照并增加隔离返回。`run-20261226T014538570741Z`
13 PASS 后还缺 19 个地址下降翻转，补广播地址回零与退出压力后的合法读。

### 基线复验（2026-12-26 UTC）

`public-9b0eeb0a5` / DefaultConfig，UCAgent 自定义检查器核对源码与模块绑定后执行：

```sh
ucv build mbist --dut mbist_pipe_frontend --rtl-source release --require-unified-baseline
ucv run mbist --dut mbist_pipe_frontend --seed 1 --workers 1 --require-unified-baseline
ucv report <run-dir>
```

`run-20261226T014644876345Z`：独立构建及原生冒烟通过，功能 7 PASS、自检 6 PASS，
`hardware_verdict=PASS`。含一项未映射编号及控制压力。读写路由 492/492，顶层行 116/116、分支 165/166、翻转 19908/19908；不代表任意返回组合均已穷举。

## 接入状态（2026-11-16）

`mbist/mbist_pipe_frontend` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
