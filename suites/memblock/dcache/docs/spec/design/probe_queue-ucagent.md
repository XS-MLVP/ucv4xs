
# ProbeQueue 设计规格

## 1. 本次 DUT、参数与版本

| 项目 | 内容 |
|---|---|
| DUT / RTL top | `ProbeQueue` |
| 验证基线 | 香山 `public-9b0eeb0a5`（commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`），DefaultConfig |
| 工程来源 | ucv4xs `e0673139cceded3643681e494429cb816cab0918` |
| 受验 RTL | `rtl/probe_queue/ProbeQueue.sv` 及同目录 5 个伴随文件（见 `ut_project/results/input_inventory.json`） |
| RTL 指纹 | `ProbeQueue.sv` = `f42cfa8d5b20aceaa17da259fa9b3ff263c24fbba9a95fc0959990762b626746` |
| 原生仿真器 | Verilator（工程登记配方 `ut_native_build_recipe`，seed=1） |
| 原生包 | `ut_project/dut/ProbeQueue/` |

实例配置：8 个 probe 条目（`entries_0..7`）、1 个 tag evict 条目和 1 个 data evict 条目；
10 路轮询仲裁器（8 probe + tag/data evict）进入 `io_pipe_req`。B 通道输入只带
`param`、`address`、`data[255:0]`，其中 `data[0]` 是 `needData`、`data[2:1]` 是别名索引位，
`data[255:3]` 在独立 DUT 上未被消费。

资料适用性说明：`ProbeQueue/inputs/reference/` 下的功能点、验证说明和历史报告是任务启动时
提供且内容未变化的参考材料，但它们记录的是旧基线（如 `public-893e1580b` / `public-e716c7658`）
的观测，且 `manifest/rtl-sha256.json` 中旧 `ProbeQueue.sv` 哈希（`892b1b4b...`）与本次输入
（`f42cfa8d...`）不同。参考文档中的 4 条功能点只作为候选合同；新 RTL 新增的 evict、pipe
response、`update_resv_set`、perf 计数等行为在缺少独立规格时必须保持 `inferred`/`open`，
并在后续阶段按 `guide_doc/ut_contracts.md` 区分来源状态。

## 2. 责任边界与接口概述

本 DUT 是 DCache 上层的 probe 队列，位于 B 通道 probe 与 MainPipe 请求之间，并同时承载
tag/data local evict 请求。责任边界：

- **本层负责**：按空闲条目受理 `io_mem_probe_*`；为 probe 生成 MainPipe 请求（param、
  need_data、vaddr、addr、id）；在 LR/SC 保留块或 `io_update_resv_set` 条件下阻塞请求；
  接收 `io_pipe_resp_*` 完成/重放条目；受理 `io_tag_evict_*` / `io_data_evict_*` 并生成
  local evict 请求、在 `io_evict_done_*` 后回送 done 响应；10 路轮询仲裁与 `io_pipe_req`
  握手；输出 5 个 6-bit perf 计数。
- **上层/父块承接**：probe 的 B→C ProbeAck 端到端语义、MainPipe 是否回数据、LR/SC 保留
  状态的生成与撤销、`io_update_resv_set` 与 `io_evict_done_*` 的真实产生时序、perf 计数器
  的外部消费语义。独立 DUT 上这些输入由验证环境按合法域驱动，不把父块行为当作本层已验证。
- **明确不在本 DUT**：B 通道 source/opcode 字段（由父块补齐）、cache 数据阵列与 tag 更新、
  完整 DCache 顶层响应。

## 3. 主要风险与待确认项

1. 新 RTL 接口显著扩展（tag/data evict、`io_pipe_resp_*`、`io_update_resv_set`、
   `io_evict_done_*`、perf），参考功能点只覆盖旧接口的 4 点，存在大量未定义行为。
2. 参考合同声称 `pipe_resp` 由父块 perf 事件驱动、单条目响应语义在 DCache 顶层验证；
   本次 RTL 已暴露 `io_pipe_resp_*`，需要重新确认该行为是否应在本层独立验证及合法响应条件。
3. 新旧 RTL 哈希不同，旧 PASS/覆盖数字（3 PASS、行覆盖 103/107）不能外推到本次实现。
4. `io_update_resv_set` 的全阻塞拍、replay/retry、多条目轮询、同块/异块 LR/SC 阻塞和
   evict 与 probe 竞争、perf 计数时序缺少独立规格，需在功能理解阶段逐项核对并标注
   `inferred`/`open`。
5. 输入资料无设计 owner 的逐条签核，`design/README.md` 明确为“设计确认待完成”。

## 4. 覆盖目标与验收口径

- **功能覆盖**：后续阶段声明的 active 功能覆盖组/覆盖点必须由合法激励在真实 DUT 上命中，
  不以删 bin、降低 goal、缩小交叉或扩大排除取得绿色；未命中项须区分缺要求、缺用例、
  缺观察或有依据的不适用，并保留原始分母。
- **原生覆盖**：按工程默认阈值审阅 Verilator 行覆盖；分支/toggle 作为审阅指标，逐项记录
  零点位置、选择器与独立理由，不默认要求所有指标 100%。
- **过程证据**：原生构建回执、运行回执需绑定版本、构建、精确用例、seed 和命中数/分母；
  定向更新不替代完整选择发布。

## 5. 退出条件（两类交付分别判定）

- **硬件通过交付**：所有 confirmed 要求有独立 oracle 与真实 DUT 比较证据；所有 active
  场景在当前原生构建上执行并通过；无未归因的真实 FAIL/ERROR/UNCERTAIN；功能覆盖达到约定
  目标；原生覆盖零点已逐项处置；最终 Check/Complete 全部通过。
- **报告交付**：若存在规范缺口、未执行场景、真实设计失败或未达覆盖目标，可如实交付报告，
  但必须明确列出已测、未测、失败与待确认项，硬件结论保持 `INCOMPLETE` 或保留真实 `FAIL`，
  不得以流程完成冒充硬件通过。

## 6. 观察精度与未证明义务

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-BDATA | B.data 高 253 位 | 256 bit 输入 | 仅 data[0]、data[2:1] 被使用 | 父块 B 通道 | 已证明消费者不需要其余位（独立 DUT 端口只导出派生字段） | 保留 source/opcode 由父块补齐的边界 | 父块 | 不能声称覆盖 B 通道全部 payload |
| OBS-PERF | perf_0..4 | 内部 1 bit 脉冲/4 bit 占用计数 | 6 bit 输出（高位补 0） | 未提供消费者合同 | 未证明 | 需设计 owner 提供 perf 事件定义与计数时序 | 父块/性能监控 | perf 语义只能按 RTL 推断测试，不能算 confirmed |
| OBS-REQID | probe 请求 id | 3 bit 条目号/evict probe_id | 6 bit id（高位补 0） | MainPipe 响应匹配 | 已证明（低 3 位匹配条目，高 3 位为 0） | 需确认 MainPipe 是否要求非零高位 | MainPipe | 响应 id 高位未由独立合同确认 |
| OBS-EVICT | evict 请求/完成语义 | evict 条目状态机与 done 响应 | tag/data evict 端口与 io_pipe_req | 未提供独立规格 | 未证明（仅有 RTL） | 取得 evict 接口规格并确认 `io_evict_done_*` 与 probe replay 关系 | 父块 | 只能以 inferred 要求验证，保持待确认 |

所有端口方向和位宽已按 `rtl/probe_queue/ProbeQueue.sv` 实际端口核对；时钟为
`clock`，复位为异步高有效 `reset`（部分寄存器无复位，见 FC-RESET）。未发现需要靠裁剪
端口才能表达的要求；新 RTL 的 evict、response、perf 行为缺少独立资料，相关要求保持
`inferred`，不影响已确认的 B 通道与 LR/SC 行为验证。

### 6.1 检查点设计复核与未决项

21 条 CK 已逐条对照 `ProbeQueue.sv` 及伴随模块的实际端口、采样相位与独立语义细化：

- **观察端口对齐**：`io_pipe_resp_bits_id` 为 3 bit，而请求 `io_pipe_req_bits_id` 为 6 bit
  （高位补 0）；evict 请求的 id 低 3 位为 `probe_id`，可能与 probe 条目号相同，观察时用
  `local_evict`/`local_evict_tag`/`cmd` 区分来源。evict `done_resp` 的 id 不是顶层端口，
  只能由哪个 probe 条目重发（请求 id）间接观察。`io_perf_0..4_value` 为 6 bit，仅低 1 bit
  有意义，高位固定为 0。
- **有效相位**：B/evict 受理沿为 `valid && ready` 上升沿，`io_pipe_req` 消费沿为
  `io_pipe_req_valid && io_pipe_req_ready` 上升沿。请求从受理到出现在 `io_pipe_req` 需经过
  条目状态与 `selected_req` 寄存，至少 2 个时钟；检查点用 16 拍有界窗口判定请求/响应丢失，
  不把超时上界当作允许迟到。
- **阻塞寄存相位**：`resvsetProbeBlock` 为寄存输出，`io_update_resv_set` 单拍脉冲在下一拍
  拉低 `io_pipe_req_valid`，再下一拍恢复；LR/SC 同块匹配在条目与顶层均寄存，因此锁在受理
  沿或之前置位可抑制等待请求，锁在请求已选中后置位则从下一拍起抑制。锁与已呈现请求同拍
  置位时是否要求零延迟抑制缺少独立时序说明，保留为 open 项，测试分别记录该拍行为。
- **未复位状态**：`resvsetProbeBlock`、仲裁 `lastGrant`、`perfValidCount` 与 perf 流水
  寄存器无复位；复位后需在静止输入与时钟沿后收敛，不能把复位瞬间的旧值当作已验证初值。

仍未决、尚无独立判据的项目（仅设计了候选比较，未算已检查）：VADDR 别名位构造与高位固定 0、
probe id/cmd/local_evict 编码、最低空闲条目分配优先级与满队列反压、ready=0/阻塞下的
valid/bits 稳定性合同、`resvsetProbeBlock` 是否应覆盖 evict 请求、`pipe_resp` 的合法响应
时序与 replay 语义、replay 与 tag/data evict 的互锁、evict 接口合法输入域与请求编码、
`io_evict_done` 的位选择/probe 标志/probe_id 响应语义、evict done 响应优先级、10 路轮询
顺序/公平性/初始指针、perf 事件定义与计数分母、复位覆盖范围。以上对应 `inferred` 要求，
需在验证规格阶段安排场景或显式处置，不能以本设计检查点方案代替实际检查结果。

```yaml
kind: design
dut: ProbeQueue
behavior_groups:
  - id: FG-PROBE-ISSUE
    behavior: "B 通道 probe 受理、条目分配、字段构造并形成 MainPipe probe 请求，背压期间保持稳定且只消费一次"
    source: "docs/spec/design/functional-points-probe-queue.md#PQ-FP-001"
    responsibility: "本层 ProbeQueue 负责受理、条目分配、probe_param/need_data/addr/vaddr/id/cmd 构造与请求保持；B 通道 source/opcode 由父块补齐，MainPipe 是否回数据由上层决定"
    requirements: [FC-PROBE-ACCEPT, FC-PROBE-FIELDS, FC-PROBE-PARAM, FC-PROBE-VADDR, FC-PROBE-ID, FC-ALLOC-ORDER, FC-PIPE-REQ-STABLE]
  - id: FG-PROBE-BLOCK
    behavior: "LR/SC 保留块、update_resv_set 与 resvsetProbeBlock 对已选请求的阻塞与释放"
    source: "docs/spec/design/functional-points-probe-queue.md#PQ-FP-003"
    responsibility: "本层 ProbeQueue 根据外部 lrsc_locked_block/update_resv_set 抑制输出并在释放后恢复；保留块生成与撤销由父块负责"
    requirements: [FC-LRSC-BLOCK, FC-LRSC-OTHER-BLOCK, FC-UPDATE-RESV, FC-RESVSET-SELECTED]
  - id: FG-PROBE-LIFECYCLE
    behavior: "probe 条目在 MainPipe 请求握手后保持占用，按 pipe_resp id/replay 释放或重发，replay 与 evict 互锁"
    source: "docs/spec/design/functional-points-probe-queue.md#PQ-FP-004"
    responsibility: "本层 ProbeQueue 维护条目占用与响应状态；端到端 B→C ProbeAck 与真实响应产生由父块/DCache 顶层承接，独立 DUT 的 pipe_resp 合法性按 inferred 合同验证"
    requirements: [FC-ENTRY-BUSY, FC-PIPE-RESP, FC-REPLAY-RETRY]
  - id: FG-EVICT
    behavior: "tag/data local evict 受理、请求编码、evict_done 完成与 probe_id 重放响应"
    source: "rtl/probe_queue/ProbeQueue.sv#L650-L709"
    responsibility: "本层 ProbeQueue 受理并发出 local evict 请求、按 io_evict_done_valid/bits 完成；evict 生产者与 done 时序由父块承接，当前仅有 RTL 推断合同"
    requirements: [FC-EVICT-ACCEPT, FC-EVICT-FIELDS, FC-EVICT-DONE, FC-EVICT-RESP-ARB]
  - id: FG-ARB
    behavior: "8 路 probe 与 tag/data evict 共 10 路请求的轮询仲裁、顺序与背压"
    source: "rtl/probe_queue/RRArbiter10_MainPipeReq.sv#L313-L396"
    responsibility: "本层 ProbeQueue 负责 10 路请求轮询与输出选择；下游 MainPipe 消费时序由 io_pipe_req_ready 表达"
    requirements: [FC-ARB-RR]
  - id: FG-PERF
    behavior: "io_perf_0 握手脉冲与 io_perf_1..4 条目占用分桶的延迟输出"
    source: "rtl/probe_queue/ProbeQueue.sv#L249-L318"
    responsibility: "本层 ProbeQueue 输出 perf 计数；计数器语义与消费者合同未提供，保持 inferred"
    requirements: [FC-PERF]
  - id: FG-RESET
    behavior: "异步高有效复位对条目状态、selected_req_valid 与 replaying 的清零及复位后恢复"
    source: "rtl/probe_queue/ProbeQueue.sv#L263-L269"
    responsibility: "本层 ProbeQueue 复位行为；复位期间父块输入合法性由环境保证"
    requirements: [FC-RESET]
requirements:
- id: FC-PROBE-ACCEPT
  statement: 存在空闲条目时 io_mem_probe_ready=1；B 通道 valid 且 ready 的上升沿受理一笔 probe，写入一个空闲条目
  precondition: DUT 已退出复位；io_mem_probe_valid 与 payload 在采样沿有效；不要求 B 通道握手期间 payload 保持以外的额外条件
  observation: io_mem_probe_ready 组合输出；受理后条目占用导致后续 ready 与仲裁请求变化
  timing: ready 由空闲条目组合产生；受理发生在 io_mem_probe_valid && io_mem_probe_ready 的上升沿
  source: docs/spec/design/functional-points-probe-queue.md#PQ-FP-001
  basis: confirmed
- id: FC-PROBE-FIELDS
  statement: 被受理的 probe 在 io_pipe_req 上产生 MainPipe 请求，probe_param=B.param、probe_need_data=B.data[0]、addr=B.address，且请求与受理的条目对应
  precondition: probe 已被受理；请求未被 LR/SC 或 update_resv_set 阻塞
  observation: io_pipe_req_valid 与 io_pipe_req_bits_probe_param、probe_need_data、addr、id；在 io_pipe_req_valid && io_pipe_req_ready
    沿取值
  timing: 受理后经条目状态机与仲裁输出；在握手沿被 MainPipe 接收
  source: docs/spec/design/functional-points-probe-queue.md#PQ-FP-001
  basis: confirmed
- basis: confirmed
  id: FC-PROBE-PARAM
  next_action: 向设计 owner 确认 TtoB/TtoN/TtoT 与 2-bit 编码的数值对应关系及第 4 个编码是否合法
  observation: io_pipe_req_bits_probe_param 与 B 通道输入 param 逐笔相等，其余请求字段结构一致
  precondition: 合法 param 编码由 B 通道输入（测试覆盖全部 2-bit 值 0..3）；probe 被受理
  source: docs/spec/design/functional-points-probe-queue.md#PQ-FP-002
  statement: B.param 的 2-bit 权限编码原样进入 probe_param，不同编码产生同构 MainPipe 请求（参考文档列举 TtoB/TtoN/TtoT 三种，未给出数值映射）
  timing: 与 FC-PROBE-FIELDS 相同，在 io_pipe_req 握手沿比较
- id: FC-PROBE-VADDR
  statement: probe 请求的 vaddr 由 address[11:0] 与 B.data[2:1] 构造为 {36'h0, data[2:1], address[11:0]}，B.data[255:3] 不影响请求字段
  precondition: probe 被受理；data[2:1] 与 address 为合法输入
  observation: io_pipe_req_bits_vaddr；同一 address 下改变 data[2:1] 与 data[255:3] 的差异
  timing: 在 io_pipe_req 握手沿比较
  source: rtl/probe_queue/ProbeQueue.sv#L227-L228
  basis: inferred
  next_action: 向设计 owner 确认 vaddr 别名位构造规则及高位固定为 0 的合同
- basis: inferred
  id: FC-PROBE-ID
  next_action: 向设计 owner 确认 MainPipe 对 probe 请求的 cmd/local_evict 编码要求及 probe=True 的映射
  observation: io_pipe_req_bits_id、cmd、local_evict、local_evict_tag、local_evict_clean_only、local_evict_way_en
  precondition: probe 被受理并由 8 个条目之一发出
  source: rtl/probe_queue/ProbeQueue.sv#L450-L649
  statement: probe 请求 id 为 {3'h0, 条目号}，8 个条目分别使用 0..7；请求输出 cmd=5'h0 且 local_evict 字段为 0（参考文档 PQ-FP-001 的 probe=True 在当前 RTL
    无独立端口，以 local_evict=0/cmd=0 表达，映射属 inferred）
  timing: 在 io_pipe_req 握手沿比较
- id: FC-ALLOC-ORDER
  statement: 8 个 probe 条目中优先分配最低编号的空闲条目；全部占用时 io_mem_probe_ready=0
  precondition: 复位后条目均为空闲；连续受理多笔 probe 直至占满
  observation: io_mem_probe_ready 与每笔请求的 io_pipe_req_bits_id；占满后 valid 不再被接受
  timing: 每个受理沿分配一个条目；第 9 笔在无释放时保持未受理
  source: rtl/probe_queue/ProbeQueue.sv#L206-L226
  basis: inferred
  next_action: 确认分配优先级（最低空闲条目）及满队列反压是否为设计合同
- basis: inferred
  id: FC-PIPE-REQ-STABLE
  next_action: 确认 MainPipe 请求通道在 ready=0 与阻塞期间的 valid/bits 稳定性与单次消费合同
  observation: 连续拍采样 io_pipe_req_valid 与全部 bits；分别覆盖 ready=0 保持与阻塞/释放；统计握手次数与 payload 稳定性
  precondition: 仲裁器已选中一个请求；MainPipe 可施加任意时长背压
  source: rtl/probe_queue/ProbeQueue.sv#L235-L285
  statement: 已选中的 MainPipe 请求在 io_pipe_req_ready=0 期间保持 valid 与字段稳定；阻塞条件生效时 valid 被拉低但字段保持，释放后恢复；只在 io_pipe_req_valid && io_pipe_req_ready
    沿消费一次，不重复发出
  timing: ready=0 时保持；阻塞按 resvsetProbeBlock 寄存拍生效；握手沿后允许切换到下一请求
- id: FC-LRSC-BLOCK
  statement: probe 地址与 io_lrsc_locked_block 同块（addr[47:6]）时 MainPipe 请求被抑制；保留释放后同一请求可继续发出
  precondition: io_lrsc_locked_block_valid=1 且 bits[47:6] 与 probe address[47:6] 相同；随后 valid 撤销
  observation: 被阻塞期间 io_pipe_req_valid 不产生握手；释放后原请求字段原样出现
  timing: 阻塞条件有效期间抑制；释放后允许重新发出同一请求
  source: docs/spec/design/functional-points-probe-queue.md#PQ-FP-003
  basis: confirmed
- id: FC-LRSC-OTHER-BLOCK
  statement: LR/SC 保留块与 probe 地址不同块时不抑制该 probe 的 MainPipe 请求
  precondition: io_lrsc_locked_block_valid=1 且 bits[47:6] 与 probe address[47:6] 不同
  observation: io_pipe_req 握手正常发生且字段正确
  timing: 与无阻塞时相同
  source: docs/spec/design/functional-points-probe-queue.md#PQ-FP-003
  basis: confirmed
- id: FC-UPDATE-RESV
  statement: io_update_resv_set 有效后在下一拍阻塞 probe 的 MainPipe 请求输出
  precondition: 在途 probe 等待发出或已选中；施加 io_update_resv_set 单拍脉冲
  observation: 下一拍 io_pipe_req_valid 被拉低；脉冲撤销后请求恢复
  timing: 相对 io_update_resv_set 有一拍寄存延迟
  source: docs/spec/design/functional-points-probe-queue.md#PQ-FP-003
  basis: confirmed
- id: FC-RESVSET-SELECTED
  statement: resvsetProbeBlock 寄存条件还包含已选请求与 LR/SC 同块匹配；阻塞作用于仲裁输出（含 evict 请求）
  precondition: 已选请求处于 selected_req_valid；LR/SC 锁或 update_resv_set 触发
  observation: io_pipe_req_valid 在阻塞拍为 0；释放后恢复
  timing: 寄存后一拍生效
  source: rtl/probe_queue/ProbeQueue.sv#L248-L293
  basis: inferred
  next_action: 确认 update_resv_set 与 LR/SC 阻塞是否应覆盖 evict 请求，以及是否要求额外延迟
- id: FC-ENTRY-BUSY
  statement: probe 请求被 MainPipe 接收后对应条目保持占用等待响应，不会被重新分配给新 probe
  precondition: io_pipe_req 握手完成；对应条目处于等待响应状态
  observation: io_mem_probe_ready 与该条目不再出现在仲裁输出；后续 probe 分配到其他空闲条目
  timing: 从握手沿之后直到收到匹配响应或复位
  source: docs/spec/design/functional-points-probe-queue.md#PQ-FP-004
  basis: confirmed
- id: FC-PIPE-RESP
  statement: io_pipe_resp_valid 且 bits_id 匹配等待中条目时完成该响应：replay=0 释放条目回空闲，replay=1 进入重发状态；不匹配 id 的响应不影响其他条目
  precondition: 对应条目在 state=2；io_pipe_resp_valid 与 bits_id/bits_replay 合法
  observation: 响应后该条目是否可重新分配、是否重新发出同字段请求；其他条目状态不变
  timing: 在 io_pipe_resp_valid 有效且 id 匹配的上升沿更新状态
  source: rtl/probe_queue/ProbeEntry.sv#L84-L97
  basis: inferred
  next_action: 确认 pipe_resp 的 id/replay 语义与合法响应时序；旧资料称该语义由 DCache 顶层承接
- id: FC-REPLAY-RETRY
  statement: replay=1 的条目在重发前等待 tag/data evict 条目均空闲（retry_ready），且不丢失原请求字段；重发成功后再次等待响应
  precondition: 条目收到 replay=1 响应；tag/data evict 存在忙闲变化
  observation: 重发请求的字段与首次一致；evict 忙时重发被抑制，二者空闲后发出
  timing: replay 后在 retry_ready 与未阻塞条件满足时发出
  source: rtl/probe_queue/ProbeEntry.sv#L82-L96
  basis: inferred
  next_action: 确认 replay 重试与 evict 互锁关系及是否允许无限重试
- id: FC-EVICT-ACCEPT
  statement: tag evict 与 data evict 各自在空闲时置 ready=1；valid && ready 沿受理并保持请求直到发出
  precondition: 对应 evict 条目空闲；输入字段合法
  observation: io_tag_evict_ready、io_data_evict_ready 与后续 io_pipe_req 输出
  timing: ready 组合来自空闲状态；受理在上升沿
  source: rtl/probe_queue/ProbeQueue.sv#L650-L709
  basis: inferred
  next_action: 取得 tag/data evict 接口的独立规格与合法输入域
- id: FC-EVICT-FIELDS
  statement: tag evict 发出 local_evict=1、local_evict_tag=1；data evict 发出 local_evict=1、local_evict_tag=0；两者 cmd=5'h10、probe_param=2、probe_need_data=1、clean_only/way_en
    透传、addr/vaddr 低 6 位清零、id={3'h0,probe_id}
  precondition: tag/data evict 被受理并获仲裁输出
  observation: io_pipe_req_bits_* 在握手沿取值
  timing: 与普通请求同一输出通道
  source: rtl/probe_queue/RRArbiter10_MainPipeReq.sv#L133-L227
  basis: inferred
  next_action: 确认 evict 请求编码、param/need_data 常量与地址对齐合同
- id: FC-EVICT-DONE
  statement: io_evict_done_valid 配合 bits 选择 tag(bits=1)/data(bits=0) 的等待条目；req_probe=0 时条目回空闲；req_probe=1 时产生带 probe_id 的
    done 响应并以 replay=1 通知对应 probe 条目
  precondition: evict 条目已发出请求并处于等待 done 状态；io_evict_done_valid 合法
  observation: evict 条目是否可重新受理；io_pipe_req 是否出现 probe 重发；done 响应的 id
  timing: io_evict_done 生效沿更新状态；probe 响应优先于 evict done 响应
  source: rtl/probe_queue/EccEvictEntry.sv#L81-L92
  basis: inferred
  next_action: 确认 evict_done 的位选择、probe 标志与 probe_id 响应语义
- id: FC-EVICT-RESP-ARB
  statement: tag/data evict done 响应经 2 路仲裁输出；io_pipe_resp_valid 有效时 evict done 响应被推迟，tag 优先于 data
  precondition: tag 或 data evict 进入 done 响应状态；io_pipe_resp_valid 可同时有效
  observation: 被推迟的 evict 条目不释放；io_pipe_resp 清除后按优先级产生 probe 响应
  timing: 仲裁组合输出，io_pipe_resp_valid 优先
  source: rtl/probe_queue/ProbeQueue.sv#L230-L234
  basis: inferred
  next_action: 确认 evict done 与 pipe_resp 的优先级及是否允许同拍竞争
- id: FC-ARB-RR
  statement: 8 个 probe 与 tag/data evict 共 10 路请求经轮询仲裁输出；每次输出握手后轮询指针推进，多路同时有效时按轮询顺序服务且不丢请求
  precondition: 多个条目同时有效；io_pipe_req_ready 允许输出
  observation: 连续 io_pipe_req 握手的 id 顺序与每笔请求字段；所有有效请求最终被服务
  timing: 每次仲裁输出握手推进 lastGrant；背压期间保持选中请求
  source: rtl/probe_queue/RRArbiter10_MainPipeReq.sv#L313-L396
  basis: inferred
  next_action: 确认 10 路轮询顺序、tag/data evict 相对 probe 的优先级与公平性要求
- basis: inferred
  id: FC-PERF
  next_action: 向设计 owner 获取 perf 事件定义、计数分母与消费者合同
  observation: io_perf_0..4_value 在连续拍的 6 bit 取值
  precondition: 条目占用数变化与 io_pipe_req 握手；合法观测窗口覆盖延迟
  source: rtl/probe_queue/ProbeQueue.sv#L249-L318
  statement: io_perf_0 为 io_pipe_req 握手脉冲的延迟输出；io_perf_1..4 按条目占用数分桶（<2、3..4、5..6、>6，占用=2 不落入任何桶）延迟输出
  timing: 寄存两级后输出
- basis: inferred
  id: FC-RESET
  next_action: 确认复位覆盖范围（未复位的阻塞/仲裁/perf 寄存器）与复位后 perf/阻塞寄存器的期望初值
  observation: 复位期间/释放后 io_mem_probe_ready、io_pipe_req_valid、条目是否可重新分配
  precondition: 任意状态施加异步高有效 reset 并释放
  source: rtl/probe_queue/ProbeQueue.sv#L263-L269
  statement: 复位有效时条目状态、selected_req_valid 与 replaying 异步清零，复位释放后条目空闲、ready=1、io_pipe_req_valid=0；未复位的 resvsetProbeBlock、仲裁
    lastGrant、perfValidCount 与 perf 流水寄存器可能保留旧值，需在静止输入与时钟沿后收敛
  timing: reset 上升沿异步清零有复位寄存器；释放后下一拍进入正常操作，未复位寄存器需时钟收敛
checkpoints:
- comparison: 条目全空闲时 io_mem_probe_ready 必须为 1；每笔 valid&&ready 上升沿恰好记一笔受理，ready=0 时不得记受理；受理后未响应前仍有余量时 ready 反映空闲条目数；从受理沿起在
    16 拍有界窗口内应观察到对应请求，否则记请求丢失 FAIL；不把常量预期代替逐笔输入历史。
  id: CK-PROBE-ACCEPT
  observation: 每个 clock 上升沿采样 io_mem_probe_ready；受理沿为 io_mem_probe_valid && io_mem_probe_ready；受理后继续观察 ready 与后续 io_pipe_req_valid/io_pipe_req_bits_id。
  requirement: FC-PROBE-ACCEPT
  stimulus: 复位释放（reset=0 且输入静止）后所有条目空闲；先保持 io_mem_probe_valid=0 观察 ready，再施加 io_mem_probe_valid=1 与合法 payload（param[1:0]、address[47:0]、data[2:1]）并保持到受理沿；随后撤销
    valid，不施加阻塞/响应。
- comparison: 逐字段对照已受理输入事务：probe_param==B.param、probe_need_data==B.data[0]、addr==B.address、id 对应本次分配条目号；每笔 probe 恰好一次握手且字段只在该握手沿消费；从受理沿起
    16 拍窗口内未出现匹配请求记丢失 FAIL，不把超时上界当允许迟到。
  id: CK-PROBE-FIELDS
  observation: 在 io_pipe_req_valid && io_pipe_req_ready 的上升沿捕获 io_pipe_req_bits_probe_param[1:0]、io_pipe_req_bits_probe_need_data、io_pipe_req_bits_addr[47:0]、io_pipe_req_bits_id[5:0]；同时记录
    B 受理沿输入。
  requirement: FC-PROBE-FIELDS
  stimulus: 在 B 通道提交具有可区分 param、data[0]（needData）、address[47:0] 的 probe，保持 io_pipe_req_ready=1，无 LR/SC、update_resv_set 与响应干扰；payload
    仅需保持到 B 受理沿。
- comparison: 四种输入编码都必须原样透传到 probe_param；除 param 与输入身份字段外，cmd/local_evict*/need_data 等结构一致，不被权限编码改变；4/4 笔均需受理并握手，任一笔未握手记未完成；TtoB/TtoN/TtoT
    与数值映射仍待 owner 确认。
  id: CK-PROBE-PARAM
  observation: 每笔 io_pipe_req 握手沿的 io_pipe_req_bits_probe_param[1:0]，并同拍采样 cmd、local_evict*、vaddr、addr、need_data、id 以比较请求结构。
  requirement: FC-PROBE-PARAM
  stimulus: 依次提交 B.param=0,1,2,3 的 probe（覆盖全部 2-bit 值，参考文档只列出三种权限且未给数值映射），其余 address/data 可区分；每笔等待请求握手后再发下一笔。
- comparison: vaddr 必须等于 {36'h0, B.data[2:1], B.address[11:0]}，高 36 位为 0；addr 等于 B.address；data[255:3] 变化不得改变 vaddr/addr；每笔均需握手，任一笔缺失记未完成；该构造规则来自
    RTL，属 inferred，待 owner 确认。
  id: CK-PROBE-VADDR
  observation: 在 io_pipe_req 握手沿捕获 io_pipe_req_bits_vaddr[49:0] 与 io_pipe_req_bits_addr[47:0]。
  requirement: FC-PROBE-VADDR
  stimulus: 固定 address[11:0]，遍历 data[2:1]=0..3，并在同一 alias 下改变 data[255:3]（至少两组不同高位值），每组提交一笔 probe 等待请求握手；address 高位也取可区分值。
- comparison: probe 请求 id[5:3]==3'h0 且 id[2:0] 等于分配条目号 0..7；cmd==5'h0；local_evict==0、local_evict_tag==0、local_evict_clean_only==0、local_evict_way_en==4'h0（即参考
    probe=True 在当前端口的可观察表示）；每个请求仅握手一次；该编码来自 RTL，属 inferred，待 MainPipe 合同确认。
  id: CK-PROBE-ID
  observation: 每笔 io_pipe_req 握手沿的 io_pipe_req_bits_id[5:0]、io_pipe_req_bits_cmd[4:0]、local_evict、local_evict_tag、local_evict_clean_only、local_evict_way_en[3:0]；记录
    local_evict*/cmd 以对应参考 probe=True。
  requirement: FC-PROBE-ID
  stimulus: 连续受理并握手覆盖多个条目号（例如填满 8 个条目后逐一响应释放，确保 0..7 均出现），请求使用可区分 payload，无阻塞。
- comparison: 前 8 笔依次使用最低空闲条目 0..7（id[2:0] 顺序 0..7）；第 9 笔在无释放时 io_mem_probe_ready=0 且不得受理；响应释放条目 0 后 ready 恢复且新 probe 复用条目
    0；忙条目不得重复分配；每笔握手需在 16 拍窗口内出现；分配优先级为 RTL 推断合同，待确认。
  id: CK-ALLOC-ORDER
  observation: 每笔受理沿 io_mem_probe_ready、每次 io_pipe_req 握手沿的 id[5:0]；第 9 笔期间 ready；响应后 ready 与下一笔握手 id。
  requirement: FC-ALLOC-ORDER
  stimulus: 复位后保持 io_pipe_req_ready=1，连续提交 9 笔可区分 probe，前 8 笔不发送 io_pipe_resp 使其保持在途；第 9 笔保持 valid 并观察 ready；随后对条目 0 发送 io_pipe_resp_valid=1/bits_id=0/bits_replay=0
    释放，再提交新 probe。
- comparison: ready=0 期间一旦 valid=1，则 valid 与全部 bits 必须逐拍保持不变直到握手（或阻塞/复位）；ready=0 时不得记握手；每笔请求在 valid&&ready 沿仅消费一次，握手后无 replay
    时不得再次发出同请求；若 valid 无握手无故撤销或 bits 改变记 FAIL；阻塞下 valid 拉低但 bits 保持属独立子场景。
  id: CK-PIPE-REQ-STABLE
  observation: 每个 clock 上升沿采样 io_pipe_req_valid 与全部 io_pipe_req_bits_*；记录 valid&&ready 次数；握手后继续观察 8 拍且不发 replay 响应。
  requirement: FC-PIPE-REQ-STABLE
  stimulus: 提交一笔 probe，待 io_pipe_req_valid 首次拉高后令 io_pipe_req_ready=0 保持至少 4 拍，再置 ready=1 完成握手；期间不改变 B 输入、不施加阻塞/响应；另设阻塞与释放子场景（由
    CK-LRSC-BLOCK/CK-UPDATE-RESV 覆盖）。
- comparison: 锁在受理前/受理沿置位时，寄存匹配生效后 io_pipe_req_valid 必须为 0 且无握手；锁在已选中后置位时，从置锁后下一拍起 valid 为 0（ready=0 期间无握手），释放并经过寄存延迟后原请求以相同字段出现且仅握手一次，不丢弃请求；同拍置锁与已呈现请求握手的零延迟要求未确认，单独记录为
    open 时序项，不作为放行依据。
  id: CK-LRSC-BLOCK
  observation: 锁有效期间每个上升沿的 io_pipe_req_valid 与握手；释放后 io_pipe_req 握手及全部字段；记录锁置位后首拍是否已有 valid 变化。
  requirement: FC-LRSC-BLOCK
  stimulus: 提交地址块 A（addr[47:6]）的 probe：子场景一在受理前或受理沿即置 io_lrsc_locked_block_valid=1 且 bits[47:6]==A 并保持至少 3 拍，期间 io_pipe_req_ready=0；子场景二请求已选中（io_pipe_req_valid=1
    且 ready=0）后再置同块锁并保持。随后撤销 valid 并置 ready=1。
- comparison: 异块锁不得抑制请求，应在 16 拍窗口内完成一次握手，且字段与无锁基线逐字段一致；若未握手记请求丢失 FAIL。
  id: CK-LRSC-OTHER-BLOCK
  observation: io_pipe_req 握手是否发生及握手沿全部 io_pipe_req_bits_*。
  requirement: FC-LRSC-OTHER-BLOCK
  stimulus: 提交地址块 A 的 probe，同时置 io_lrsc_locked_block_valid=1 且 bits[47:6]!=A（取可区分块 B），保持锁直到请求握手；io_pipe_req_ready=1。
- comparison: 脉冲后下一拍 T+1 的 io_pipe_req_valid 必须为 0，且阻塞生效期间不得有任何 probe 请求握手（含等待中的其他 probe）；单拍脉冲撤销后阻塞寄存清除，T+2 起 valid 恢复为 1
    且 bits 与阻塞前逐字段相同；释放后所有已受理 probe 均按各自字段在 16 拍窗口内完成一次握手，不丢失或重复；若阻塞拍出现握手或释放后未恢复/丢失记 FAIL。
  id: CK-UPDATE-RESV
  observation: T、T+1、T+2 每个上升沿的 io_pipe_req_valid、握手与全部 bits；阻塞期间是否所有 probe 请求均无握手；释放后逐笔握手字段与 id。
  requirement: FC-UPDATE-RESV
  stimulus: 提交 2 笔以上 probe 使其请求处于等待发出/已选中（至少一笔 io_pipe_req_valid=1 且 io_pipe_req_ready=0，其余在条目中等待）；在上升沿 T 施加 io_update_resv_set=1
    单拍脉冲，T+1 撤销；期间 ready 保持 0，之后再置 ready=1 依次服务。
- comparison: 阻塞条件寄存生效拍 io_pipe_req_valid 必须为 0，包括 local_evict=1 的 evict 请求；释放后原选中请求恢复且字段不变并仅握手一次；记录 evict 被阻塞的观测供核对 inferred
    合同，是否应覆盖 evict 及额外延迟待 owner 确认。
  id: CK-RESVSET-SELECTED
  observation: 阻塞拍与释放后的 io_pipe_req_valid、握手及全部 io_pipe_req_bits_*（用 local_evict/local_evict_tag/cmd 区分请求来源）。
  requirement: FC-RESVSET-SELECTED
  stimulus: 分别让 probe 请求、tag evict 请求、data evict 请求成为已选请求（io_pipe_req_valid=1 且 io_pipe_req_ready=0）；对每种请求施加 io_update_resv_set
    单拍脉冲或与选中请求 addr[47:6] 同块的 io_lrsc_locked_block_valid 并保持，随后释放并握手。
- comparison: P0 的条目在匹配响应或复位前保持占用且不得重新分配给 P1/P2，也不得在无 replay 时重复发出；条目在请求被选中进入输出寄存后即不可再分配（可能早于 io_pipe_req 握手），至少从握手沿到匹配响应/复位必须保持占用；P1
    分配到其他空闲条目；P0 响应释放后其条目号可被 P2 复用；每笔请求在 16 拍窗口内握手；busy 语义来自参考合同，响应完成细节为 inferred。
  id: CK-ENTRY-BUSY
  observation: 首次握手后 io_mem_probe_ready、P1 请求的 id[5:0]、P0 是否再次被分配或重发、响应后 ready 与 P2 id。
  requirement: FC-ENTRY-BUSY
  stimulus: 提交 probe P0 并完成 io_pipe_req 握手，不发送 io_pipe_resp；随后提交新 probe P1 并让其请求握手；再发送匹配 P0 id 的 replay=0 响应，之后提交 P2。
- comparison: io_pipe_resp_valid 与 3-bit bits_id 匹配等待条目时：replay=0 仅释放该条目并可被重新分配；replay=1 使该条目重发同字段请求一次并再次等待响应；不匹配 id 不改变任何条目、不产生重发；不得影响其他条目或产生重复响应；响应合法性（仅对
    state=2 条目）与语义属 inferred，待确认。
  id: CK-PIPE-RESP
  observation: 每个响应沿后的 io_mem_probe_ready、后续新 probe 分配 id、是否出现同字段重发请求及其 id；其他等待条目是否受影响。
  requirement: FC-PIPE-RESP
  stimulus: 使两个 probe（如条目 0、1）完成握手处于等待响应；分别发送：匹配 id=0 且 bits_replay=0 的单拍响应；不匹配 id（如 7）的响应；匹配 id=1 且 bits_replay=1 的响应；最后对
    id=1 再次握手后发 replay=0。
- comparison: 仅当 io_tag_evict_ready && io_data_evict_ready 均为 1（retry_ready）且未阻塞时才允许重发；任一 evict 忙时不得重发；两者空闲后在 16 拍窗口内重发一次，字段与首次请求逐字段一致，随后可被
    replay=0 释放；不丢失请求且不无限重复；互锁关系属 inferred，待确认。
  id: CK-REPLAY-RETRY
  observation: evict 忙闲期间 io_pipe_req_valid 是否出现 id=0 重发；io_tag_evict_ready/io_data_evict_ready；释放后重发请求全部字段与后续响应结果。
  requirement: FC-REPLAY-RETRY
  stimulus: 使 probe id=0 握手等待后发送 replay=1；在重发前分别令 tag evict 与 data evict 处于忙状态（受理并保持请求/done 前），观察重发是否被抑制；随后通过 probe=0 的 io_evict_done（bits=1
    与 bits=0）让两 evict 回空闲，观察重发与字段；再发 replay=0 完成。
- comparison: 对应条目空闲时 ready=1 并恰在 valid&&ready 沿受理；条目忙时 ready=0 且不得重复受理；受理后在 16 拍窗口内发出一次 evict 请求；tag/data 两路互不阻塞；合法输入域与受理规则来自
    RTL，属 inferred，待 evict 独立规格。
  id: CK-EVICT-ACCEPT
  observation: 每个上升沿的 io_tag_evict_ready、io_data_evict_ready；valid&&ready 受理沿；受理后 io_pipe_req 是否出现 local_evict=1 请求。
  requirement: FC-EVICT-ACCEPT
  stimulus: 复位后分别对 tag evict 与 data evict 端口：空闲时观察 ready；提交合法字段与 valid 等待受理沿；条目忙时再次置 valid 观察 ready 与是否重复受理；随后完成 done 使其回空闲。
- comparison: tag evict：local_evict=1、local_evict_tag=1；data evict：local_evict=1、local_evict_tag=0；两者 cmd==5'h10、probe_param==2'h2、probe_need_data==1、local_evict_clean_only==输入
    clean_only、local_evict_way_en==输入 way_en、addr=={输入 addr[47:6],6'h0}、vaddr=={输入 vaddr[49:6],6'h0}、id=={3'h0,输入 probe_id}；各握手一次；编码来自
    RTL，属 inferred。
  id: CK-EVICT-FIELDS
  observation: 对应握手沿的 local_evict、local_evict_tag、local_evict_clean_only、local_evict_way_en[3:0]、probe_param[1:0]、probe_need_data、cmd[4:0]、vaddr[49:0]、addr[47:0]、id[5:0]。
  requirement: FC-EVICT-FIELDS
  stimulus: 分别受理一笔 tag evict 与一笔 data evict，携带可区分且低位非零的 addr[47:0]、vaddr[49:0]、way_en[3:0]、clean_only、probe、probe_id[2:0]，等待
    io_pipe_req 握手。
- comparison: bits=1 只完成 tag、bits=0 只完成 data，另一条目状态不变；probe=0 时被选 evict 回空闲且不产生任何 probe 重发；probe=1 时被选 evict 在 done 响应被接受后回空闲，并仅使
    id==probe_id 且处于等待响应的 probe 条目收到 replay=1 并以原字段重发；若无匹配等待条目则无重发；从 done 沿起 16 拍窗口内核对，未恢复或错误重发记 FAIL；语义属 inferred。
  id: CK-EVICT-DONE
  observation: 仅使用顶层端口：io_tag_evict_ready/io_data_evict_ready 何时恢复；probe 条目 k 是否在 io_pipe_req 上以原字段重发（id=k）；另一 evict 是否被影响。内部
    done_resp id 不在顶层端口，只能由重发的条目号推断。
  requirement: FC-EVICT-DONE
  stimulus: 子场景一：受理并握手 tag 与 data evict（probe=0），分别驱动 io_evict_done_valid=1 且 bits=1（tag）/bits=0（data）单拍；子场景二：先让 probe 条目
    k 握手处于等待响应，再受理并握手 probe=1、probe_id=k 的 evict，驱动对应 bits 的 io_evict_done_valid。
- comparison: io_pipe_resp_valid=1 时 evict done 响应被推迟：两 evict 不得释放为空闲且不得触发 evict 来源的 probe 重发，外部响应仍按 id/replay 正常生效；撤销后 tag
    done 响应先于 data 被接受，对应 k_tag 重发先于 k_data，两者最终各重发一次；优先级与时序属 inferred，待确认。
  id: CK-EVICT-RESP-ARB
  observation: io_pipe_resp_valid 忙时与撤销后 io_pipe_req 上 probe 重发的 id 顺序与字段；io_tag_evict_ready/io_data_evict_ready 恢复时刻；外部 io_pipe_resp
    的效果。
  requirement: FC-EVICT-RESP-ARB
  stimulus: 先使 probe 条目 k_tag 与 k_data（不同条目号）握手等待响应；再受理并握手 tag evict(probe=1,probe_id=k_tag) 与 data evict(probe=1,probe_id=k_data)；保持
    io_pipe_resp_valid=1（可用不匹配 id 或匹配第三条目）期间依次驱动两笔 io_evict_done_valid；随后撤销 io_pipe_resp_valid。
- comparison: 对照独立 10 路轮询模型：初始 lastGrant 未复位，以实际首次授权为基准，此后从上次授权+1 起循环选当前有效源；只在仲裁握手时推进；所有有效请求在有限握手（≤ 20 次握手）内被服务且无丢失/重复；背压期间当前请求稳定不握手；公平性与具体顺序属
    inferred，待确认。
  id: CK-ARB-RR
  observation: 每次 io_pipe_req 握手的 id[5:0]、local_evict、local_evict_tag、cmd[4:0] 与全部字段；背压期间 valid/bits；用 (local_evict,local_evict_tag,id,cmd)
    区分来源，因 evict id 可能与 probe 条目号相同。
  requirement: FC-ARB-RR
  stimulus: 复位后先保持 io_pipe_req_ready=0，连续受理多个 probe 条目（覆盖 0..7 中多路）并受理 tag/data evict，使多路请求同拍有效（用不同 payload 与 probe_id）；再置
    io_pipe_req_ready=1 连续握手，中途插入若干拍 ready=0 背压；覆盖至少一次多路同拍有效与背压恢复。
- comparison: 对照独立两级延迟模型：perf_0_value 低 bit 为 io_pipe_req 握手脉冲延迟两拍（每握手一个单拍脉冲，高位 5'h0）；perf_1_value 对应占用<2、perf_2 对应 3..4、perf_3
    对应 5..6、perf_4 对应 >6，均延迟两拍；占用==2 时四个桶均应为 0；仅高位 5'h0 合法；逐拍比较延迟后的预期，任一拍不符记 FAIL；perf 语义与分母未提供，属 inferred。
  id: CK-PERF
  observation: 连续每个上升沿采样 io_perf_0_value..io_perf_4_value[5:0]；记录相对复位释放与事件拍号；复位后至少等待 3 拍再开始比较。
  requirement: FC-PERF
  stimulus: 复位后保持时钟并让输入静止；通过受理 probe、握手、replay=0/1 响应构造条目占用数从 0 增至 8 再降回 0 的变化（占用按已受理未完成条目数，含等待发出与等待响应，由输入历史独立记录），并安排已知拍的
    io_pipe_req 握手；每拍记录输入历史与 io_pipe_req_valid&&io_pipe_req_ready。
- comparison: 复位期间/释放后条目回到空闲使 io_mem_probe_ready=1、两 evict ready=1；io_pipe_req_valid 在无新请求时为 0，不出现复位前请求；释放后新 probe 可在 16 拍窗口内受理并发出正确字段；selected_req_valid/replaying
    清零可由无遗留输出与条目可复用观察；resvsetProbeBlock、仲裁 lastGrant、perf 寄存器未复位，需在静止输入与时钟沿后收敛，若仍阻塞新请求则按真实行为记录；复位范围属 inferred，待确认。
  id: CK-RESET
  observation: 复位期间与释放后 io_mem_probe_ready、io_tag_evict_ready、io_data_evict_ready、io_pipe_req_valid；释放后新 probe 的受理与请求 id/字段；是否出现复位前遗留请求。
  requirement: FC-RESET
  stimulus: 构造在途状态（若干 probe 处于等待发出与等待响应、tag/data evict 忙、selected 请求存在），先记录复位前输出；在时钟沿或沿间施加异步高有效 reset=1 至少 2 个时钟周期，期间保持所有
    valid/update_resv_set/lrsc/pipe_resp 为 0；随后 reset=0 释放并提交新 probe。
```

## 7. 来源复核记录

核对范围：`ut_project/results/input_inventory.json` 盘点的 6 份提供资料（经 `ProbeQueue-line-map.md` 逐行映射）、7 个行为组（FG）、21 条要求（FC）、21 条检查点（CK），以及 `ProbeQueue.sv` 与伴随 RTL 的真实端口。逐项对照结果：

- PQ-FP-001 的受理、字段（param/need_data/addr/vaddr/id）、8 条目配置、B 通道 source/opcode 由父块补齐与 `data[2:1]` 别名位均已在 FG-PROBE-ISSUE 的 FC/CK 中落位；原文“probe=True”在当前端口无独立信号，已在 FC-PROBE-ID/CK-PROBE-ID 中明确以 `local_evict=0` 与 `cmd=0` 表达并标为 inferred。
- PQ-FP-002 的三种权限编码透传与同构请求对应 FC-PROBE-PARAM/CK-PROBE-PARAM；数值映射缺失保留 next_action。MainPipe 是否回数据明确归上层。
- PQ-FP-003 的同块阻塞、释放后恢复、`io_update_resv_set` 下一拍阻塞所有 probe 分别对应 CK-LRSC-BLOCK、CK-UPDATE-RESV；同块条件同时约束异块不抑制（CK-LRSC-OTHER-BLOCK）。CK-UPDATE-RESV 已补多笔等待 probe 的“所有 probe 均不得握手”检查。
- PQ-FP-004 的握手后条目占用对应 FC-ENTRY-BUSY/CK-ENTRY-BUSY，并注明条目在进入输出寄存后即可能 busy（早于握手），但至少从握手到匹配响应/复位必须保持占用。原文关于“独立 DUT 无 pipe_resp、由 DCache 顶层验证”的旧基线限制与当前 RTL 已导出 `io_pipe_resp` 冲突，未作为新行为依据，保留在 line-map 的 IGNORE 理由与 CK-PIPE-RESP 未决项中。
- 覆盖组提示 `pq.probe` 的 param/need_data/lrsc 已分别有对应 CK；覆盖实现留待覆盖阶段，不以旧组名充当行为判据。

本轮实际修正：FC-PROBE-ID 补充 `probe=True` 的端口映射说明；CK-PROBE-ID 同步记录该映射；CK-UPDATE-RESV 增加多 probe 全阻塞核对；CK-ENTRY-BUSY 补充选中与握手时刻的占用精度；CK-ARB-RR 明确先 `ready=0` 装载多路再放开背压以形成同拍多有效；CK-PERF 明确占用包含等待发出与等待响应条目。

待确认项保持单列：VADDR 别名位构造与高位固定 0、probe id/cmd/local_evict 与 `probe=True` 映射、最低空闲条目分配优先级、`pipe_req` 阻塞期间 valid/bits 稳定性合同、`resvsetProbeBlock` 是否覆盖 evict、`pipe_resp` 合法时序与 replay 语义、replay 与 evict 互锁、evict 接口/编码/done 语义、evict done 响应优先级、10 路轮询顺序与初始指针、perf 事件定义与计数分母、复位覆盖范围、LR/SC 锁与已呈现请求同拍置位的零延迟要求。上述要求均标 `inferred` 或 `open`，设计规格内部引用一致不代表硬件行为已验证；下一阶段在验证规格中为每条要求安排场景或显式处置。
