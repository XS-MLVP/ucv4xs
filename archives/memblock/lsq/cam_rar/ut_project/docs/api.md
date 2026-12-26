
# LqPAddrModule 事务 API 与准入边界

本文档说明 `ut_project/env/` 与 `ut_project/transactions.py` 提供给场景测试的稳定入口。测试只调用这些方法，不直接读写 DUT 物理引脚，也不在 Toffee `Execution` 之外推进时钟。合同来源见 `docs/spec/design/LqPAddrModule.md` 与 `docs/spec/verification/LqPAddrModule.md`（derive 模式，依据状态为 inferred/open）。

## 阶段划分

| 阶段 | API | 说明 |
|---|---|---|
| 请求发射 | `env.drive_query_keys(keys)` | 仅驱动 4 个导出查询键，不请求采样响应 |
| 请求发射 | `env.stage_write(cycle)` | 仅驱动 3 个写口的 `wen/waddr/wdata`，不推进时钟；重复发射未接受周期报 `ProtocolError` |
| 实际接受 | `await env.accept_write()` | 等待一个 `clock` 上升沿；write monitor 捕获实际输入并核对与发射周期一致，然后更新独立模型与 `accepted_writes` |
| 响应 | `await env.sample(check=True)` | 在 `CombStable` 后读取 4 路 96 位 mask 快照；默认与独立模型比较 |
| 发射加响应 | `await env.set_query_keys(keys)` | `drive_query_keys` 加一次响应采样与比较 |
| 发射接受加响应 | `await env.write_cycle(cycle)` | 阶段 1/2/3 的便捷组合；`idle_cycle()` 为全禁用周期 |
| 边沿双相位 | `await env.write_cycle_with_edge_samples(cycle)` | 发射后先采样边沿前响应，接受一个上升沿，再采样边沿后响应并分别比较 |
| 结束 | `await env.finish()` | 仅检查未接受写请求与未结清响应义务，返回计数；不补流量、不复位；`env.quiesce_write()` 撤销未接受请求 |
| 只读状态 | `env.pending_obligations()` | 返回 `staged_write/pending_edges/pending_comb`，不推进仿真 |

独立 expected 来自 `model.LqPAddrModel` 的 96 槽位写历史与完整 16 位相等语义，`checker.MaskChecker` 通过 Toffee Scoreboard 比较，并按 `written_mask` 屏蔽无复位 DUT 的未写槽位（CAM-INIT open）。模型不读取 DUT 内部 `data_*` 或实际 mask 生成 expected。

## 事务准入与拒绝域

`transactions.py` 在构造期验证：

| 输入 | 合法域 | 拒绝行为 |
|---|---|---|
| 写口数量 | 恰好 3 个 `WritePortCommand` | `ValueError` |
| `wen` | 0 或 1 的 int（bool 拒绝） | `TypeError`/`ValueError` |
| `waddr` | 0..95；禁用口也保持合法域 | `ValueError`（96..127 出域，不进入驱动） |
| `wdata` | 0..65535 的 int | `TypeError`/`ValueError` |
| 同拍使能地址 | 使能写口地址必须互异 | `ValueError`；同拍同地址多写为非法输入 |
| 查询键 | 4 个导出口各 0..65535 的 int | `TypeError`/`ValueError` |
| 字段映射 | `from_field_values` 要求全部声明字段、拒绝未知字段（`allow_extra=True` 仅用于完整 Bundle 采样） | 缺失/未知字段报 `ValueError` 并列出字段名，不补零、不忽略 |

缺失/未知字段或越域输入是准入负对照，在驱动前被拒绝；`waddr>=96`、同拍同地址多写等出域输入不作为正常功能反例，也不要求 DUT 定义其结果。

## 后续最小合法 API 事务

阶段 12 的 `@pytest.mark.api` 最小事务按验证规格执行：全新 DUT 先 `drive_query_keys(QueryKeys(viol0=0x1357, viol1=0x2468, viol2=0x0000, release2=0x1357))`，`stage_write(WriteCycle.single(0, 0, 0x1357))`，`accept_write()`，`sample()`，最后 `finish()`。独立固定 expected 为：接受前 `written_mask=0`；接受后 `written_mask=(1<<0)`，`viol0`/`release2` 仅槽位 0 命中，`viol1`/`viol2` 已写位为 0；未写槽位不参与正向断言。接口层自检见 `tests/test_api_selftest.py`。
