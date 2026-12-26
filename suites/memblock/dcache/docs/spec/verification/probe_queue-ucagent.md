
# ProbeQueue 验证规格

## 范围、来源与当前状态

本规格面向 `rtl/probe_queue/ProbeQueue.sv` 及其条目/仲裁伴随 RTL，覆盖 7 个功能组、21 条 FC、21 个 CK。设计行为与依据见 `ut_project/docs/spec/design/ProbeQueue.md` 与逐行来源映射 `ut_project/docs/spec/verification/ProbeQueue-line-map.md`。本文件只声明计划关联、独立判据、观察义务和范围处置，不填写尚未执行的实际 `PASS/FAIL`；实际结果由后续同轮运行写入 `docs/reviews/` 或交付报告。

当前共 21 个 `active` 场景、61 条行为矩阵行，其中 45 条 `planned`、16 条 `gap`。7 条 FC 具有启动时提供资料的 `confirmed` 依据（`FC-PROBE-ACCEPT`、`FIELDS`、`PARAM`、`LRSC-BLOCK`、`LRSC-OTHER-BLOCK`、`UPDATE-RESV`、`ENTRY-BUSY`）；其余 14 条为 `inferred/open`，仅能作为候选行为与缺口记录，不能当作独立正确性依据，也不能因场景已规划就声称该行为已验证。

## 行为划分与结果域

场景按行为族 × 合法历史 × 响应结果域划分，不要求全笛卡尔积。每笔事务用输入身份、分配条目号和观测时刻对账，禁止用汇总计数代替逐笔归属。

| 功能组 | 场景与必验结果域 | 定向/抽样理由 |
|---|---|---|
| 受理、字段与参数 | `S-PROBE-ACCEPT`（空闲 ready、受理沿、请求产生）；`S-PROBE-FIELDS`（逐字段映射、仅一次）；`S-PROBE-PARAM`（4 个编码透传与结构同构） | 2-bit 参数空间仅 4 值，穷举；字段用可区分样本区分错位/截断 |
| 地址、身份与分配 | `S-PROBE-VADDR`（4 个 alias、高位忽略、高位补 0）；`S-PROBE-ID`（8 个条目号与编码）；`S-ALLOC-ORDER`（最低空闲、满队列反压、释放复用） | 条目数固定 8，穷举全部条目号与 alias；不构造大地址笛卡尔积，用高位变化样本验证无关性 |
| 请求呈现与阻塞 | `S-PIPE-REQ-STABLE`（背压稳定、单次消费）；`S-LRSC-BLOCK`（同块抑制、释放恢复）；`S-LRSC-OTHER-BLOCK`（异块不抑制）；`S-UPDATE-RESV`（下一拍阻塞、释放恢复）；`S-RESVSET-SELECTED`（probe/tag/data 选中请求） | 状态机在“有效保持、撤销、再次有效”间区分实现；同块/异块成对控制，阻塞前后比较原请求 |
| 条目占用与响应 | `S-ENTRY-BUSY`（握手后占用、响应释放复用）；`S-PIPE-RESP`（replay=0 释放、replay=1 重发、不匹配无副作用） | 响应结果域显式分为匹配 0/1 与不匹配；逐条目、逐次响应核对归属与次数 |
| 重试与 evict | `S-REPLAY-RETRY`（evict 忙互锁、空闲重发）；`S-EVICT-ACCEPT`（tag/data 受理与忙拒绝）；`S-EVICT-FIELDS`（两路字段编码）；`S-EVICT-DONE`（bits 选择、probe 0/1）；`S-EVICT-RESP-ARB`（done 推迟、tag 优先） | tag/data 对称成对，bit 选择与 probe 重发分别出错；用外部响应忙状态制造同拍竞争 |
| 仲裁 | `S-ARB-RR`（多路同拍有效、轮询顺序、全部服务、背压稳定） | 10 路源固定，覆盖多路同时有效与背压恢复；不以单路顺序代替轮询 |
| 性能与复位 | `S-PERF`（握手脉冲、占用分桶、占用 2 无桶、两拍延迟）；`S-RESET`（在途复位、释放恢复、未复位寄存器收敛） | 占用值 0..8 全边界含 `==2` 特例；复位前先构造可区分在途状态，不能用空闲复位代替 |

## 硬件事务、观察边沿与完成义务

- **B 通道 producer → ProbeQueue**：producer 驱动 `io_mem_probe_valid`、`param`、`address`、`data[0]`（needData）和 `data[2:1]`（alias）。仅在上升沿 `io_mem_probe_valid && io_mem_probe_ready` 记为一次受理；`ready` 是电平可用性，不是组合接受承诺。payload 必须保持到受理沿；`S-PROBE-ACCEPT` 另在空闲时先观察 `ready=1`。
- **evict producer → ProbeQueue**：tag/data 两路分别驱动各自 `valid/ready` 与字段；受理仅在对应 `valid && ready` 上升沿。`io_tag_evict_ready`、`io_data_evict_ready` 反映条目忙闲，两路互不替代。
- **ProbeQueue → MainPipe consumer**：在 `io_pipe_req_valid && io_pipe_req_ready` 上升沿消费一次请求；`io_pipe_req_valid` 在 `ready=0` 时为保持电平，全部 `bits` 必须逐拍稳定，握手后只消费一次。`S-PROBE-ACCEPT` 等使用 16 拍有界观察窗口检查请求产生，窗口是丢失判据的上界，不是允许任意迟到的依据。
- **响应/控制输入**：`io_update_resv_set` 是单拍事件，在施加沿后的下一拍检查阻塞寄存输出；`io_lrsc_locked_block_valid/bits` 是保持电平，须保持到阻塞观察完成再撤销；`io_pipe_resp_valid`、`io_evict_done_valid` 是单拍事件，`bits` 在同一沿采样。组合传播与寄存事件分开记录，不把上游整机行为当作本层完成。
- **复位**：`reset` 为异步高有效；在途状态构造后施加至少 2 拍，期间清空所有事务输入；释放后检查条目空闲、无遗留请求以及新事务恢复。
- **completion 的共同要求**：每个场景必须实际执行其 stimulus，按逐笔身份/次数/时序比较全部 `planned` 结果，并核对在途事务已结清、无额外副作用；未在窗口内观察到或无法归属的结果记为未完成/失败。`gap` 行不进入通过统计，也不通过放宽激励或删除难验行为来关闭。

## 独立 oracle 与比较边界

- `confirmed` 场景（`S-PROBE-ACCEPT`、`S-PROBE-FIELDS`、`S-PROBE-PARAM` 的已确认部分、`S-LRSC-BLOCK`、`S-LRSC-OTHER-BLOCK`、`S-UPDATE-RESV`、`S-ENTRY-BUSY` 的占用部分）以启动时提供的 `docs/spec/design/functional-points-probe-queue.md#PQ-FP-001..004` 与逐笔输入历史为独立答案；不得从 DUT 内部信号或实现读回 expected。
- `inferred/open` 场景的候选模型来自设计规格与 RTL 来源，只用于形成可观察差异和待确认问题，不是独立规范；`gap` 行明确保留合同缺口，后续取得 owner 确认后再补成对实验与比较。
- 身份与槽位分开：请求 `id[2:0]` 是条目身份，evict 的低 3 位 `probe_id` 与 probe 条目号可能重合，必须同时用 `local_evict/local_evict_tag/cmd` 区分来源；`pipe_resp_bits_id` 仅 3 bit，`pipe_req_bits_id` 为 6 bit，比较时按端口真实宽度与高位补 0 规则核对。
- 单位与边界分开：`perf_*_value` 仅低 1 bit 有意义、高 5 位固定 0；占用桶为 `<2`、`3..4`、`5..6`、`>6`，占用 `==2` 不属于任何桶；两拍延迟按输入/握手历史逐拍计算，不用 DUT 内部计数器作为答案。
- `io_pipe_req_bits_vaddr`、evict 字段对齐/编码、`done_resp` 内部 id 等观察边界按设计规格标注；端口装不下的内部字段不伪称顶层直接可观测，`S-EVICT-DONE` 只能由匹配条目重发间接推断。

## 覆盖策略与一致性约束

本规格采用定向边界 + 关键交叉：2-bit param 与 alias 全枚举，8 个条目号全枚举，响应结果域显式覆盖匹配 replay=0/1 与不匹配，evict 两路与 probe bit 成对，仲裁覆盖多源同拍和背压，占用桶覆盖 0..8 且专门包含 `==2` 空桶，复位先构造在途状态。大空间（地址高位、数据高位、参数与历史组合）按“无关性成对控制 + 每类代表样本”抽样，理由是不引入非法激励且能区分错误实现；不在文档中宣称全笛卡尔积覆盖。

实现阶段须保持：每个 `planned` 单元由功能用例在真实比较位置以唯一矩阵 id 调用 `ut_check`，同一节点可比较多个单元但失败后未走到的单元仍缺证据；场景标记只声明关联，不替代实际采样。新增结果域须同步更新场景、矩阵、比较代码与覆盖一致性自检；`gap` 行不得填写 `PASS`。

## 范围处置与待确认项

16 条 `gap` 行对应 14 条 `inferred/open` 要求及端口观察边界，保留在矩阵中并在设计规格第 6.1/7 节跟踪：

- 参数/字段：`M-PARAM-MAPPING-GAP`（TtoB/TtoN/TtoT 数值映射与第 4 编码）、`M-VADDR-CONTRACT-GAP`（vaddr 别名位与高位固定 0）、`M-ID-CONTRACT-GAP`（`probe=True` 的 MainPipe 编码）、`M-ALLOC-CONTRACT-GAP`（最低空闲优先与满队列反压）。
- 请求/阻塞/响应：`M-STABLE-CONTRACT-GAP`（valid/bits 稳定与单次消费）、`M-LRSC-SAMECYCLE-GAP`（同拍置锁零延迟）、`M-RESVSET-EVICT-GAP`（阻塞是否覆盖 evict 及额外延迟）、`M-RESP-TIMING-GAP`（`pipe_resp` 合法产生条件与父块时序）、`M-RETRY-CONTRACT-GAP`（replay 与 evict 互锁及重试次数）。
- evict：`M-EVICT-ACCEPT-CONTRACT-GAP`、`M-EVICT-FIELDS-CONTRACT-GAP`、`M-EVICT-DONE-OBS-GAP`、`M-EVICT-RESP-CONTRACT-GAP`（独立 evict 规格、done_resp 观察边界及同拍优先级）。
- 仲裁/性能/复位：`M-ARB-CONTRACT-GAP`（初始指针未复位与公平性）、`M-PERF-CONTRACT-GAP`（事件定义/计数分母/消费者）、`M-RESET-SCOPE-GAP`（未复位阻塞/仲裁/perf 寄存器初值与复位范围）。

旧资料称独立 DUT 无 `pipe_resp` 而由 DCache 顶层验证，与当前 RTL 已导出 `io_pipe_resp` 冲突；本规格保留两侧证据，不按任一单侧自动改平。上述缺口未关闭前，最终硬件结论必须保留未确认/`INCOMPLETE` 范围，不得写为整个 ProbeQueue 已通过。

```yaml
kind: verification
dut: ProbeQueue
behavior_matrix:
- checkpoint: CK-PROBE-ACCEPT
  id: M-ACCEPT-IDLE
  outcome: 空闲条目时 io_mem_probe_ready=1
  scenario: S-PROBE-ACCEPT
  status: planned
- checkpoint: CK-PROBE-ACCEPT
  id: M-ACCEPT-FIRE
  outcome: valid&&ready 上升沿受理且 16 拍内产生对应请求
  scenario: S-PROBE-ACCEPT
  status: planned
- checkpoint: CK-PROBE-FIELDS
  id: M-FIELDS-MAP
  outcome: 请求 param/need_data/addr 与受理输入逐字段一致
  scenario: S-PROBE-FIELDS
  status: planned
- checkpoint: CK-PROBE-FIELDS
  id: M-FIELDS-ONCE
  outcome: 每笔受理仅一次请求握手无重复
  scenario: S-PROBE-FIELDS
  status: planned
- checkpoint: CK-PROBE-PARAM
  id: M-PARAM-PASSTHROUGH
  outcome: param=0..3 原样透传
  scenario: S-PROBE-PARAM
  status: planned
- checkpoint: CK-PROBE-PARAM
  id: M-PARAM-ISOMORPHIC
  outcome: 四种编码请求结构一致
  scenario: S-PROBE-PARAM
  status: planned
- id: M-PARAM-MAPPING-GAP
  scenario: S-PROBE-PARAM-CONTRACT
  checkpoint: CK-PROBE-PARAM
  outcome: TtoB/TtoN/TtoT 数值映射与第 4 编码合法性
  status: gap
  reason: 参考文档只列三种权限未给数值映射，缺设计 owner 合同；当前仅按 2-bit 透传做候选比较
- checkpoint: CK-PROBE-VADDR
  id: M-VADDR-ALIAS
  outcome: data[2:1] 四取值构造 vaddr
  scenario: S-PROBE-VADDR
  status: planned
- checkpoint: CK-PROBE-VADDR
  id: M-VADDR-HIGH
  outcome: data[255:3] 不影响 vaddr/addr 且高 36 位为 0
  scenario: S-PROBE-VADDR
  status: planned
- id: M-VADDR-CONTRACT-GAP
  scenario: S-PROBE-VADDR-CONTRACT
  checkpoint: CK-PROBE-VADDR
  outcome: vaddr 别名位与高位固定 0 的独立合同
  status: gap
  reason: 仅 RTL 推断，缺独立规格；待设计 owner 确认
- checkpoint: CK-PROBE-ID
  id: M-ID-ENTRY
  outcome: 条目 0..7 对应 id[2:0]
  scenario: S-PROBE-ID
  status: planned
- checkpoint: CK-PROBE-ID
  id: M-ID-ENCODING
  outcome: probe 请求 cmd=0 且 local_evict* 均为 0
  scenario: S-PROBE-ID
  status: planned
- id: M-ID-CONTRACT-GAP
  scenario: S-PROBE-ID-CONTRACT
  checkpoint: CK-PROBE-ID
  outcome: probe=True 与 cmd/local_evict 的 MainPipe 合同
  status: gap
  reason: 当前端口无独立 probe 信号，映射来自 RTL；待 MainPipe 合同确认
- checkpoint: CK-ALLOC-ORDER
  id: M-ALLOC-LOWEST
  outcome: 8 笔按最低空闲条目 0..7 分配
  scenario: S-ALLOC-ORDER
  status: planned
- checkpoint: CK-ALLOC-ORDER
  id: M-ALLOC-FULL
  outcome: 满队列 ready=0 且第 9 笔不受理
  scenario: S-ALLOC-ORDER
  status: planned
- checkpoint: CK-ALLOC-ORDER
  id: M-ALLOC-REUSE
  outcome: 响应释放后复用空闲条目
  scenario: S-ALLOC-ORDER
  status: planned
- id: M-ALLOC-CONTRACT-GAP
  scenario: S-ALLOC-ORDER-CONTRACT
  checkpoint: CK-ALLOC-ORDER
  outcome: 分配优先级与满队列反压设计合同
  status: gap
  reason: 仅 RTL 推断，待 owner 确认
- checkpoint: CK-PIPE-REQ-STABLE
  id: M-STABLE-HOLD
  outcome: ready=0 期间 valid 与 bits 稳定
  scenario: S-PIPE-REQ-STABLE
  status: planned
- checkpoint: CK-PIPE-REQ-STABLE
  id: M-STABLE-ONCE
  outcome: 握手仅消费一次，无 replay 不重复
  scenario: S-PIPE-REQ-STABLE
  status: planned
- id: M-STABLE-CONTRACT-GAP
  scenario: S-PIPE-REQ-STABLE-CONTRACT
  checkpoint: CK-PIPE-REQ-STABLE
  outcome: 阻塞期间 valid/bits 与单次消费独立合同
  status: gap
  reason: FC-PIPE-REQ-STABLE 为 inferred，待确认
- checkpoint: CK-LRSC-BLOCK
  id: M-LRSC-SUPPRESS
  outcome: 同块锁有效时无请求握手
  scenario: S-LRSC-BLOCK
  status: planned
- checkpoint: CK-LRSC-BLOCK
  id: M-LRSC-RELEASE
  outcome: 释放后原请求恢复且仅握手一次
  scenario: S-LRSC-BLOCK
  status: planned
- id: M-LRSC-SAMECYCLE-GAP
  scenario: S-LRSC-BLOCK-CONTRACT
  checkpoint: CK-LRSC-BLOCK
  outcome: 锁与已呈现请求同拍置位的零延迟抑制
  status: gap
  reason: 参考未规定同拍延迟，RTL 为寄存阻塞；待 owner 确认
- checkpoint: CK-LRSC-OTHER-BLOCK
  id: M-LRSC-OTHER
  outcome: 异块锁下请求正常握手且字段一致
  scenario: S-LRSC-OTHER-BLOCK
  status: planned
- checkpoint: CK-UPDATE-RESV
  id: M-RESV-BLOCK
  outcome: 脉冲下一拍 valid=0 且阻塞期间所有 probe 无握手
  scenario: S-UPDATE-RESV
  status: planned
- checkpoint: CK-UPDATE-RESV
  id: M-RESV-RESTORE
  outcome: 撤销后 valid 恢复、字段不变、全部 probe 各握手一次
  scenario: S-UPDATE-RESV
  status: planned
- checkpoint: CK-RESVSET-SELECTED
  id: M-RESVSET-BLOCK
  outcome: probe/tag/data 选中请求在阻塞拍 valid=0
  scenario: S-RESVSET-SELECTED
  status: planned
- checkpoint: CK-RESVSET-SELECTED
  id: M-RESVSET-RESTORE
  outcome: 释放后原请求恢复且仅握手一次
  scenario: S-RESVSET-SELECTED
  status: planned
- id: M-RESVSET-EVICT-GAP
  scenario: S-RESVSET-SELECTED-CONTRACT
  checkpoint: CK-RESVSET-SELECTED
  outcome: resvsetProbeBlock 是否应覆盖 evict 与额外延迟
  status: gap
  reason: 仅 RTL 推断，待 owner 确认
- checkpoint: CK-ENTRY-BUSY
  id: M-BUSY-HOLD
  outcome: 握手后条目保持占用不重分配/不重发
  scenario: S-ENTRY-BUSY
  status: planned
- checkpoint: CK-ENTRY-BUSY
  id: M-BUSY-REUSE
  outcome: 匹配响应释放后条目号可复用
  scenario: S-ENTRY-BUSY
  status: planned
- checkpoint: CK-PIPE-RESP
  id: M-RESP-REPLAY0
  outcome: 匹配 replay=0 仅释放对应条目
  scenario: S-PIPE-RESP
  status: planned
- checkpoint: CK-PIPE-RESP
  id: M-RESP-REPLAY1
  outcome: 匹配 replay=1 同字段重发一次
  scenario: S-PIPE-RESP
  status: planned
- checkpoint: CK-PIPE-RESP
  id: M-RESP-MISMATCH
  outcome: 不匹配 id 不改变任何条目
  scenario: S-PIPE-RESP
  status: planned
- id: M-RESP-TIMING-GAP
  scenario: S-PIPE-RESP-CONTRACT
  checkpoint: CK-PIPE-RESP
  outcome: pipe_resp 合法产生条件与父块时序合同
  status: gap
  reason: 旧资料称父块/顶层承接，新 RTL 暴露端口但无独立合法时序合同
- checkpoint: CK-REPLAY-RETRY
  id: M-RETRY-INTERLOCK
  outcome: 任一 evict 忙时 replay 条目不重发
  scenario: S-REPLAY-RETRY
  status: planned
- checkpoint: CK-REPLAY-RETRY
  id: M-RETRY-REISSUE
  outcome: 两 evict 空闲后重发一次且字段一致
  scenario: S-REPLAY-RETRY
  status: planned
- id: M-RETRY-CONTRACT-GAP
  scenario: S-REPLAY-RETRY-CONTRACT
  checkpoint: CK-REPLAY-RETRY
  outcome: replay 与 evict 互锁及重试次数合同
  status: gap
  reason: 仅 RTL 推断，待确认
- checkpoint: CK-EVICT-ACCEPT
  id: M-EVICT-IDLE
  outcome: tag/data 空闲 ready=1
  scenario: S-EVICT-ACCEPT
  status: planned
- checkpoint: CK-EVICT-ACCEPT
  id: M-EVICT-BUSY
  outcome: 条目忙时 ready=0 不重复受理
  scenario: S-EVICT-ACCEPT
  status: planned
- id: M-EVICT-ACCEPT-CONTRACT-GAP
  scenario: S-EVICT-ACCEPT-CONTRACT
  checkpoint: CK-EVICT-ACCEPT
  outcome: evict 接口合法输入域与受理合同
  status: gap
  reason: 缺 evict 独立规格
- checkpoint: CK-EVICT-FIELDS
  id: M-EVICT-TAG-FIELDS
  outcome: tag evict 请求字段编码
  scenario: S-EVICT-FIELDS
  status: planned
- checkpoint: CK-EVICT-FIELDS
  id: M-EVICT-DATA-FIELDS
  outcome: data evict 请求字段编码
  scenario: S-EVICT-FIELDS
  status: planned
- id: M-EVICT-FIELDS-CONTRACT-GAP
  scenario: S-EVICT-FIELDS-CONTRACT
  checkpoint: CK-EVICT-FIELDS
  outcome: evict 编码/对齐/常量独立合同
  status: gap
  reason: 仅 RTL 推断，缺 evict 独立规格
- checkpoint: CK-EVICT-DONE
  id: M-EVICT-DONE-BITS
  outcome: bits=1 只完成 tag、bits=0 只完成 data
  scenario: S-EVICT-DONE
  status: planned
- checkpoint: CK-EVICT-DONE
  id: M-EVICT-DONE-NOPROBE
  outcome: probe=0 回空闲且无 probe 重发
  scenario: S-EVICT-DONE
  status: planned
- checkpoint: CK-EVICT-DONE
  id: M-EVICT-DONE-PROBE
  outcome: probe=1 使匹配 probe_id 条目重发
  scenario: S-EVICT-DONE
  status: planned
- id: M-EVICT-DONE-OBS-GAP
  scenario: S-EVICT-DONE-CONTRACT
  checkpoint: CK-EVICT-DONE
  outcome: done_resp 内部 id 直接观察与 done 独立规格
  status: gap
  reason: done_resp id 非顶层端口只能由重发条目间接推断；缺 evict 规格
- checkpoint: CK-EVICT-RESP-ARB
  id: M-EVICT-RESP-DEFER
  outcome: pipe_resp_valid 忙时 done 推迟且 evict 不释放
  scenario: S-EVICT-RESP-ARB
  status: planned
- checkpoint: CK-EVICT-RESP-ARB
  id: M-EVICT-RESP-PRIORITY
  outcome: 撤销后 tag 先于 data 响应
  scenario: S-EVICT-RESP-ARB
  status: planned
- id: M-EVICT-RESP-CONTRACT-GAP
  scenario: S-EVICT-RESP-ARB-CONTRACT
  checkpoint: CK-EVICT-RESP-ARB
  outcome: evict done 与 pipe_resp 同拍竞争/优先级独立合同
  status: gap
  reason: 仅 RTL 推断，待确认
- checkpoint: CK-ARB-RR
  id: M-ARB-ORDER
  outcome: 首次授权后按轮询模型循环服务
  scenario: S-ARB-RR
  status: planned
- checkpoint: CK-ARB-RR
  id: M-ARB-ALLSERVED
  outcome: 所有有效请求有限握手内无丢失重复
  scenario: S-ARB-RR
  status: planned
- checkpoint: CK-ARB-RR
  id: M-ARB-BACKPRESSURE
  outcome: 背压期间当前请求稳定不握手
  scenario: S-ARB-RR
  status: planned
- id: M-ARB-CONTRACT-GAP
  scenario: S-ARB-RR-CONTRACT
  checkpoint: CK-ARB-RR
  outcome: 轮询顺序/公平性/初始指针独立合同
  status: gap
  reason: 初始 lastGrant 未复位且无独立合同
- checkpoint: CK-PERF
  id: M-PERF-PULSE
  outcome: perf_0 握手脉冲延迟两拍
  scenario: S-PERF
  status: planned
- checkpoint: CK-PERF
  id: M-PERF-BUCKETS
  outcome: perf_1..4 占用分桶含占用 2 全 0 延迟两拍
  scenario: S-PERF
  status: planned
- id: M-PERF-CONTRACT-GAP
  scenario: S-PERF-CONTRACT
  checkpoint: CK-PERF
  outcome: perf 事件定义/计数分母/消费者合同
  status: gap
  reason: 仅 RTL 推断，缺独立 perf 合同
- checkpoint: CK-RESET
  id: M-RESET-CLEAR
  outcome: 复位清除条目/selected_req_valid/replaying
  scenario: S-RESET
  status: planned
- checkpoint: CK-RESET
  id: M-RESET-RECOVER
  outcome: 释放后新 probe 受理发出且无遗留请求
  scenario: S-RESET
  status: planned
- id: M-RESET-SCOPE-GAP
  scenario: S-RESET-CONTRACT
  checkpoint: CK-RESET
  outcome: 未复位阻塞/仲裁/perf 寄存器初值与复位范围
  status: gap
  reason: 仅 RTL 推断，待 owner 确认
scenarios:
- completion: 完成至少一笔空闲 ready 观察与一笔 valid&&ready 受理，并在 16 拍窗口内观察到对应请求；所有逐笔受理与请求握手对账后结束，超时记丢失。
  expected: 空闲时 io_mem_probe_ready=1；仅在 valid&&ready 的上升沿记为一次受理；受理后条目占用，未响应前仍有余量时 ready 保持可用；受理沿后 16 拍内应出现对应 MainPipe 请求，不得无
    ready 接受或丢失受理。
  id: S-PROBE-ACCEPT
  oracle: docs/spec/design/functional-points-probe-queue.md#PQ-FP-001（confirmed，启动时提供资料）与设计规格
    FC-PROBE-ACCEPT；请求出现时间按当前 RTL 的有限窗口判定，不采用旧文“下一拍”作严格延迟。
  requirement: FC-PROBE-ACCEPT
  status: active
  stimulus: 复位释放后时钟运行且所有条目空闲；上游在 B 通道保持 io_mem_probe_valid=0 至少 1 拍观察 io_mem_probe_ready，再在上升沿前驱动 io_mem_probe_valid=1 与合法
    param/address/data[2:1] 并保持到受理沿，随后撤销 valid；不施加 LR/SC、update_resv_set、evict 或 pipe_resp。
- completion: 所有提交事务均完成一次请求握手并逐字段比较；16 拍内未握手记请求丢失。
  expected: 每次 io_pipe_req_valid&&io_pipe_req_ready 沿输出 probe_param=B.param、probe_need_data=B.data[0]、addr=B.address、id 为分配条目号；每笔受理只产生一次对应握手。
  id: S-PROBE-FIELDS
  oracle: functional-points-probe-queue.md#PQ-FP-001（confirmed）与 FC-PROBE-FIELDS；逐笔输入历史作为字段答案。
  requirement: FC-PROBE-FIELDS
  status: active
  stimulus: B 通道提交可区分的 param、data[0]=needData（0/1）与 address；io_pipe_req_ready=1，无阻塞与响应；payload 保持到 B 受理沿。
- completion: 4 个编码均完成受理与请求握手并比较结构；任一缺失记未完成。
  expected: 四种编码均原样透传到 io_pipe_req_bits_probe_param；除 param 与输入身份字段外请求结构（cmd/local_evict*/need_data）一致；4/4 均握手。
  id: S-PROBE-PARAM
  oracle: functional-points-probe-queue.md#PQ-FP-002（confirmed 三种权限透传/同构）；数值映射与第 4 编码为 inferred，待 owner 确认。
  requirement: FC-PROBE-PARAM
  status: active
  stimulus: 依次在 B 通道提交 param=0,1,2,3 的 probe（覆盖全部 2-bit 编码；参考仅列 TtoB/TtoN/TtoT 未给数值映射），其余 address/data 可区分；每笔请求握手后再提交下一笔。
- completion: 所有 alias/高位组合均完成请求握手并逐字段比较；16 拍内缺失记未完成。
  expected: io_pipe_req_bits_vaddr == {36'h0, B.data[2:1], B.address[11:0]} 且高位 36 位为 0；addr==B.address；data[255:3] 变化不改变
    vaddr/addr。
  id: S-PROBE-VADDR
  oracle: 设计规格 FC-PROBE-VADDR（inferred，来源 rtl/probe_queue/ProbeQueue.sv#L227-L228；无独立规格，待 owner 确认）。
  requirement: FC-PROBE-VADDR
  status: active
  stimulus: 固定 address[11:0] 并取可区分 address 高位；遍历 data[2:1]=0..3，并在同一 alias 下改变 data[255:3] 至少两组值；逐笔提交 probe 等待请求握手。
- completion: 0..7 每个条目号至少一次请求握手并比较全部编码字段；缺失记未完成。
  expected: probe 请求 id[5:3]==0、id[2:0] 为分配条目号 0..7；cmd==5'h0；local_evict、local_evict_tag、local_evict_clean_only、local_evict_way_en
    均为 0（当前端口对参考 probe=True 的 inferred 表示）。
  id: S-PROBE-ID
  oracle: 设计规格 FC-PROBE-ID（inferred，来源 RTL ProbeQueue.sv#L450-L649 与 RRArbiter10 编码；参考 PQ-FP-001 的 probe=True 无独立端口，待 MainPipe
    合同确认）。
  requirement: FC-PROBE-ID
  status: active
  stimulus: 连续受理并握手覆盖条目号 0..7 的 probe（可填满后逐一响应释放），payload 可区分，无阻塞。
- completion: 8 笔请求、第 9 笔反压、响应释放与复用均观察到并比较；任一笔 16 拍内缺失记未完成。
  expected: 前 8 笔按最低空闲条目顺序分配 id 0..7 并各握手一次；第 9 笔在满队列时 io_mem_probe_ready=0 且不被受理；释放条目 0 后 ready 恢复，新 probe 复用条目 0；忙条目不重复分配。
  id: S-ALLOC-ORDER
  oracle: 设计规格 FC-ALLOC-ORDER（inferred，来源 RTL ProbeQueue.sv#L206-L226；最低空闲优先与满队列反压待 owner 确认）。
  requirement: FC-ALLOC-ORDER
  status: active
  stimulus: 复位后 io_pipe_req_ready=1，连续提交 9 笔可区分 probe 且前 8 笔不返回 pipe_resp；第 9 笔保持 valid 并观察 ready；随后对条目 0 驱动 io_pipe_resp_valid=1/bits_id=0/bits_replay=0，再提交新
    probe。
- completion: 完成一次多拍背压与一次握手，握手后观察 8 拍无重复；valid 无故撤销或 bits 改变记失败。
  expected: ready=0 期间已出现的 io_pipe_req_valid 与全部 bits 逐拍稳定；不产生握手；ready=1 后仅消费一次；无 replay 时不重复发出同一请求。
  id: S-PIPE-REQ-STABLE
  oracle: 设计规格 FC-PIPE-REQ-STABLE（inferred，来源 RTL ProbeQueue.sv#L235-L285；valid/bits 稳定性与单次消费合同待确认）。
  requirement: FC-PIPE-REQ-STABLE
  status: active
  stimulus: 提交一笔 probe；待 io_pipe_req_valid 拉高后令 io_pipe_req_ready=0 保持至少 4 拍，再置 ready=1 完成握手；保持期间不改变 B 输入且不施加阻塞/响应；握手后继续观察
    8 拍不发 replay。
- completion: 两种置锁相位均完成阻塞与释放观察，原请求字段比较并仅握手一次；同拍置锁与已呈现请求的零延迟行为单列待确认。
  expected: 锁在受理前/沿置位时，寄存生效后 io_pipe_req_valid=0 且无握手；锁在选中后置位时从下一拍起 valid=0（ready=0 无握手）；释放并经过寄存延迟后原请求以相同字段出现且仅握手一次，不丢失。
  id: S-LRSC-BLOCK
  oracle: functional-points-probe-queue.md#PQ-FP-003（confirmed 同块抑制/释放恢复）；阻塞寄存相位与同拍置锁零延迟要求为 inferred/open。
  requirement: FC-LRSC-BLOCK
  status: active
  stimulus: 提交地址块 A（addr[47:6]）的 probe：场景一在受理前或受理沿置 io_lrsc_locked_block_valid=1 且 bits[47:6]==A 保持至少 3 拍，期间 ready=0；场景二在请求已选中（valid=1,
    ready=0）后置同块锁保持；随后撤销锁并置 ready=1。
- completion: 一次异块锁下请求握手并逐字段比较；未握手记请求丢失。
  expected: 异块锁不抑制请求，16 拍内完成一次握手且全部字段与无锁基线逐字段一致。
  id: S-LRSC-OTHER-BLOCK
  oracle: functional-points-probe-queue.md#PQ-FP-003（confirmed 同块阻塞条件的负向约束）。
  requirement: FC-LRSC-OTHER-BLOCK
  status: active
  stimulus: 提交地址块 A 的 probe，同时置 io_lrsc_locked_block_valid=1 且 bits[47:6]=B!=A 保持到请求握手；io_pipe_req_ready=1。
- completion: 阻塞拍、恢复拍与所有在途 probe 的逐笔握手均比较；阻塞拍握手或释放后丢失/重复记失败。
  expected: T+1 的 io_pipe_req_valid=0，阻塞生效期间所有 probe 均无握手；单拍脉冲撤销后 T+2 起 valid 恢复且 bits 不变；释放后所有已受理 probe 各按原字段握手一次，不丢失/重复。
  id: S-UPDATE-RESV
  oracle: functional-points-probe-queue.md#PQ-FP-003（confirmed：update_resv_set 下一拍阻塞所有 probe）。
  requirement: FC-UPDATE-RESV
  status: active
  stimulus: 提交 2 笔以上 probe 使至少一笔已选中（io_pipe_req_valid=1, ready=0）且其余等待；在上升沿 T 施加 io_update_resv_set=1 单拍脉冲，T+1 撤销；期间 ready=0，之后置
    ready=1 依次服务。
- completion: 三种来源的阻塞与释放均观察并比较；evict 覆盖规则保持 inferred 未决。
  expected: 阻塞寄存生效拍 io_pipe_req_valid=0（含 local_evict=1 的 evict）；释放后原选中请求字段不变并仅握手一次；记录 evict 被阻塞观测供核对 inferred 合同。
  id: S-RESVSET-SELECTED
  oracle: 设计规格 FC-RESVSET-SELECTED（inferred，来源 RTL ProbeQueue.sv#L248-L293；是否应覆盖 evict 与延迟待 owner 确认）。
  requirement: FC-RESVSET-SELECTED
  status: active
  stimulus: 分别让 probe、tag evict、data evict 成为已选请求（valid=1, ready=0）；施加 io_update_resv_set 单拍脉冲或与选中请求 addr[47:6] 同块的 lrsc 锁并保持；随后释放并握手。
- completion: P0/P1/P2 请求握手与响应释放均观察并比较；16 拍窗口内缺失记未完成。
  expected: P0 条目从被选中/握手后到匹配响应或复位保持占用，不得重新分配给 P1/P2 或无 replay 重发；P1 使用其他空闲条目；P0 响应释放后其条目号可被 P2 复用。
  id: S-ENTRY-BUSY
  oracle: functional-points-probe-queue.md#PQ-FP-004（confirmed 握手后等待响应占用）；响应完成细节为 inferred。
  requirement: FC-ENTRY-BUSY
  status: active
  stimulus: 提交 probe P0 并完成 io_pipe_req 握手，不发送 pipe_resp；提交新 probe P1 并握手；再发送匹配 P0 id 的 replay=0 响应；之后提交 P2。
- completion: 三类响应及最终释放均逐项比较；未观察到重发或错误影响他条目记失败。
  expected: 匹配 replay=0 仅释放对应条目并可再分配；匹配 replay=1 使该条目以相同字段重发一次并再次等待响应；不匹配 id 不改变任何条目、不产生重发；其他条目不受影响。
  id: S-PIPE-RESP
  oracle: 设计规格 FC-PIPE-RESP（inferred，来源 RTL ProbeEntry.sv#L84-L97；合法响应时序与父块语义待确认）。
  requirement: FC-PIPE-RESP
  status: active
  stimulus: 使条目 0、1 完成握手处于等待响应；依次驱动 io_pipe_resp_valid=1 单拍：匹配 id=0 replay=0；不匹配 id=7；匹配 id=1 replay=1；对 id=1 再次握手后发 replay=0。
- completion: 忙时抑制、释放后重发一次与最终释放均比较；重发缺失或字段变化记失败。
  expected: 任一 evict 忙（io_tag_evict_ready 或 io_data_evict_ready 为 0）时不得重发；两者均空闲且未阻塞后 16 拍内重发一次，字段与首次一致，随后可被 replay=0 释放。
  id: S-REPLAY-RETRY
  oracle: 设计规格 FC-REPLAY-RETRY（inferred，来源 RTL ProbeEntry.sv#L82-L96；evict 互锁与重试合同待确认）。
  requirement: FC-REPLAY-RETRY
  status: active
  stimulus: 使 probe id=0 握手等待后发送 replay=1；重发前令 tag/data evict 处于忙状态，观察抑制；通过 probe=0 的 io_evict_done（bits=1 与 bits=0）释放两 evict；观察重发与字段；再发
    replay=0 完成。
- completion: 两路各自完成空闲 ready、受理、忙拒绝与请求发出观察；任一缺失记未完成。
  expected: 空闲时对应 ready=1 并恰在 valid&&ready 沿受理；忙时 ready=0 且不重复受理；受理后 16 拍内发出一次 local_evict=1 请求；tag/data 互不阻塞。
  id: S-EVICT-ACCEPT
  oracle: 设计规格 FC-EVICT-ACCEPT（inferred，来源 RTL ProbeQueue.sv#L650-L709 与 EccEvictEntry.sv；独立 evict 规格缺失）。
  requirement: FC-EVICT-ACCEPT
  status: active
  stimulus: 复位后分别对 tag/data evict 端口：空闲观察 ready；提交合法字段与 valid 等待受理；条目忙时再次置 valid 观察 ready 与重复受理；完成 done 回空闲。
- completion: tag/data 各一笔请求握手并逐字段比较；任一未握手记未完成。
  expected: 'tag: local_evict=1/tag=1；data: local_evict=1/tag=0；两者 cmd=5''h10、probe_param=2、probe_need_data=1、clean_only/way_en
    透传、addr/vaddr 低 6 位清零、id={3''h0,probe_id}；各握手一次。'
  id: S-EVICT-FIELDS
  oracle: 设计规格 FC-EVICT-FIELDS（inferred，来源 RTL RRArbiter10_MainPipeReq.sv#L133-L227 与 EccEvictEntry.sv#L131-L137；编码/对齐合同待确认）。
  requirement: FC-EVICT-FIELDS
  status: active
  stimulus: 分别受理 tag 与 data evict，携带可区分且低 6 位非零的 addr/vaddr、way_en、clean_only、probe、probe_id，等待请求握手。
- completion: bits 选择、probe=0 无重发、probe=1 对应条目重发均通过顶层端口观察比较；内部 done_resp id 仅由重发条目号间接推断。
  expected: bits=1 只完成 tag、bits=0 只完成 data；probe=0 时条目回空闲且无 probe 重发；probe=1 时条目回空闲并仅使 id==probe_id 的等待条目以原字段重发；无匹配等待条目则无重发；16
    拍窗口内核对。
  id: S-EVICT-DONE
  oracle: 设计规格 FC-EVICT-DONE（inferred，来源 RTL EccEvictEntry.sv#L81-L92 与 ProbeQueue.sv#L230-L234；done 语义待确认）。
  requirement: FC-EVICT-DONE
  status: active
  stimulus: 场景一：受理并握手 tag/data evict（probe=0），分别驱动 io_evict_done_valid=1 且 bits=1（tag）/bits=0（data）单拍；场景二：先让 probe 条目 k 握手等待，再受理并握手
    probe=1、probe_id=k 的 evict，驱动对应 bits 的 done。
- completion: 忙时推迟、撤销后 tag 优先与两者最终重发均观察比较；未释放或顺序错误记失败。
  expected: pipe_resp_valid=1 时 evict done 响应推迟：两 evict 不释放、不触发 evict 来源重发，外部响应仍正常生效；撤销后 tag done 先于 data 被接受，对应 k_tag 重发先于
    k_data，两者最终各重发一次。
  id: S-EVICT-RESP-ARB
  oracle: 设计规格 FC-EVICT-RESP-ARB（inferred，来源 RTL ProbeQueue.sv#L230-L234 与 Arbiter2_ProbeResp.sv；优先级/同拍竞争合同待确认）。
  requirement: FC-EVICT-RESP-ARB
  status: active
  stimulus: 使 probe 条目 k_tag、k_data 握手等待；受理并握手 tag evict(probe=1,probe_id=k_tag) 与 data evict(probe=1,probe_id=k_data)；保持
    io_pipe_resp_valid=1（不匹配 id 或匹配第三条目）期间依次驱动两笔 done；随后撤销 pipe_resp_valid。
- completion: 至少一次多路同拍有效与背压恢复，逐握手比较顺序/字段并核对所有请求结清；缺失/重复记失败。
  expected: 首次授权后按独立 10 路轮询模型循环服务当前有效源；每次握手推进指针；所有有效请求在有限握手内被服务且无丢失/重复；背压期间当前请求 valid/bits 稳定不握手；用 local_evict/local_evict_tag/cmd/id
    区分来源。
  id: S-ARB-RR
  oracle: 设计规格 FC-ARB-RR（inferred，来源 RTL RRArbiter10_MainPipeReq.sv#L313-L396；初始指针未复位、顺序/公平性待确认）。
  requirement: FC-ARB-RR
  status: active
  stimulus: 复位后先保持 io_pipe_req_ready=0，连续受理多个 probe（覆盖 0..7 多路）并受理 tag/data evict 使多路同拍有效；再置 ready=1 连续握手，中途插入若干拍 ready=0
    背压。
- completion: 覆盖占用 0..8 与已知握手，复位后等待 3 拍起逐拍比较；任一拍不符记失败。
  expected: perf_0_value 低 bit 为握手脉冲延迟两拍；perf_1..4 分别对应占用<2、3..4、5..6、>6 延迟两拍；占用=2 时四桶为 0；高 5 位为 0；逐拍比较。
  id: S-PERF
  oracle: 设计规格 FC-PERF（inferred，来源 RTL ProbeQueue.sv#L249-L318；perf 事件定义/分母/消费者合同缺失）。
  requirement: FC-PERF
  status: active
  stimulus: 复位后保持时钟与静止输入；通过受理 probe、握手、replay=0/1 响应构造占用数 0→8→0（含等待发出/响应），并安排已知拍 io_pipe_req 握手；每拍记录输入历史与握手。
- completion: 复位前状态构造、复位期间清零、释放后新事务成功均观察比较；若未复位寄存器导致阻塞则按真实行为记录。
  expected: 复位期间/释放后条目空闲使 io_mem_probe_ready=1、两 evict ready=1；无新请求时 io_pipe_req_valid=0，不出现复位前遗留请求；释放后新 probe 16 拍内受理并正确发出；未复位
    resvsetProbeBlock/lastGrant/perf 寄存器需在静止输入与时钟沿后收敛。
  id: S-RESET
  oracle: 设计规格 FC-RESET（inferred，来源 RTL ProbeQueue.sv#L263-L269；复位覆盖范围待确认）。
  requirement: FC-RESET
  status: active
  stimulus: 构造在途状态（probe 等待发出/响应、tag/data evict 忙、selected 请求存在）；施加异步高有效 reset=1 至少 2 个时钟周期，期间所有 valid/update_resv_set/lrsc/pipe_resp=0；释放后提交新
    probe。
- id: S-PROBE-PARAM-CONTRACT
  requirement: FC-PROBE-PARAM
  stimulus: 待设计 owner 提供 TtoB/TtoN/TtoT 数值映射及第 4 编码合法性合同后，按合同构造 param 全编码激励并复验。
  expected: 当前无独立 expected；保留 gap，不将 RTL 推断或候选透传比较视为合同答案。
  oracle: 尚无独立依据；需设计 owner 提供 param 数值映射合同。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: TtoB/TtoN/TtoT 数值映射与第 4 编码合法性缺设计 owner 合同；当前仅按 2-bit 透传做候选比较。
- id: S-PROBE-VADDR-CONTRACT
  requirement: FC-PROBE-VADDR
  stimulus: 待设计 owner 确认 vaddr 别名位构造及高位固定 0 合同后，按合同构造地址/别名激励并复验。
  expected: 当前无独立 expected；保留 gap，不将 RTL 构造视为合同答案。
  oracle: 尚无独立依据；需设计 owner 确认 vaddr 合同。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: vaddr 别名位与高位固定 0 仅来自 RTL 推断，缺独立规格；待设计 owner 确认。
- id: S-PROBE-ID-CONTRACT
  requirement: FC-PROBE-ID
  stimulus: 待 MainPipe 合同确认 probe=True 与 cmd/local_evict 编码后，按合同构造条目/编码激励并复验。
  expected: 当前无独立 expected；保留 gap，不将 RTL 编码映射视为合同答案。
  oracle: 尚无独立依据；需 MainPipe 提供 probe/cmd/local_evict 合同。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: 当前端口无独立 probe 信号，probe=True 与 cmd/local_evict 映射来自 RTL；待 MainPipe 合同确认。
- id: S-ALLOC-ORDER-CONTRACT
  requirement: FC-ALLOC-ORDER
  stimulus: 待 owner 确认最低空闲分配优先级与满队列反压合同后，按合同构造连续受理/释放激励并复验。
  expected: 当前无独立 expected；保留 gap，不将 RTL 分配顺序视为合同答案。
  oracle: 尚无独立依据；需设计 owner 确认分配与反压合同。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: 分配优先级与满队列反压仅来自 RTL 推断，待 owner 确认。
- id: S-PIPE-REQ-STABLE-CONTRACT
  requirement: FC-PIPE-REQ-STABLE
  stimulus: 待确认阻塞期间 valid/bits 稳定性与单次消费合同后，构造 ready=0 与阻塞/释放激励并复验。
  expected: 当前无独立 expected；保留 gap，不将候选保持行为视为合同答案。
  oracle: 尚无独立依据；需设计 owner 确认稳定与单次消费合同。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: 阻塞期间 valid/bits 与单次消费独立合同待确认；FC-PIPE-REQ-STABLE 为 inferred。
- id: S-LRSC-BLOCK-CONTRACT
  requirement: FC-LRSC-BLOCK
  stimulus: 待 owner 确认锁与已呈现请求同拍置位的零延迟要求后，构造同拍置锁激励并复验。
  expected: 当前无独立 expected；保留 gap，不将寄存阻塞实现视为同拍合同答案。
  oracle: 尚无独立依据；需设计 owner 确认同拍延迟合同。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: 参考未规定同拍置锁零延迟抑制，RTL 为寄存阻塞；待 owner 确认。
- id: S-RESVSET-SELECTED-CONTRACT
  requirement: FC-RESVSET-SELECTED
  stimulus: 待 owner 确认 resvsetProbeBlock 是否覆盖 evict 与额外延迟后，构造 probe/tag/data 选中阻塞激励并复验。
  expected: 当前无独立 expected；保留 gap，不将 RTL 覆盖范围视为合同答案。
  oracle: 尚无独立依据；需设计 owner 确认阻塞覆盖与延迟合同。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: resvsetProbeBlock 是否应覆盖 evict 与额外延迟仅来自 RTL 推断，待 owner 确认。
- id: S-PIPE-RESP-CONTRACT
  requirement: FC-PIPE-RESP
  stimulus: 待父块/设计 owner 提供 pipe_resp 合法产生条件与时序合同后，构造响应历史并复验。
  expected: 当前无独立 expected；保留 gap，不将 RTL 响应处理视为合同答案。
  oracle: 尚无独立依据；需提供 pipe_resp 合法时序合同。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: 旧资料称 pipe_resp 由父块/顶层承接，新 RTL 暴露端口但无独立合法时序合同。
- id: S-REPLAY-RETRY-CONTRACT
  requirement: FC-REPLAY-RETRY
  stimulus: 待 owner 确认 replay 与 evict 互锁及重试次数合同后，构造 evict 忙闲与重试历史并复验。
  expected: 当前无独立 expected；保留 gap，不将 RTL 互锁实现视为合同答案。
  oracle: 尚无独立依据；需设计 owner 确认重试与互锁合同。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: replay 与 evict 互锁及重试次数仅来自 RTL 推断，待确认。
- id: S-EVICT-ACCEPT-CONTRACT
  requirement: FC-EVICT-ACCEPT
  stimulus: 待取得 evict 接口合法输入域与受理独立规格后，构造 tag/data 受理与忙拒绝激励并复验。
  expected: 当前无独立 expected；保留 gap，不将 RTL ready/受理规则视为合同答案。
  oracle: 尚无独立依据；缺 evict 独立规格。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: 缺 evict 接口合法输入域与受理合同。
- id: S-EVICT-FIELDS-CONTRACT
  requirement: FC-EVICT-FIELDS
  stimulus: 待取得 evict 编码/对齐/常量独立规格后，构造 tag/data 字段激励并复验。
  expected: 当前无独立 expected；保留 gap，不将 RTL 编码视为合同答案。
  oracle: 尚无独立依据；缺 evict 独立规格。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: evict 编码/对齐/常量仅来自 RTL 推断，缺 evict 独立规格。
- id: S-EVICT-DONE-CONTRACT
  requirement: FC-EVICT-DONE
  stimulus: 待取得 evict done 独立规格并确认内部 done_resp id 可观察路径后，构造 bits/probe 选择激励并复验。
  expected: 当前无独立 expected；保留 gap，不将重发条目间接推断视为完整合同答案。
  oracle: 尚无独立依据；缺 evict 规格，done_resp id 非顶层端口。
  completion: 取得合同与可观察路径并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: done_resp 内部 id 非顶层端口只能由重发条目间接推断，且缺 evict 独立规格。
- id: S-EVICT-RESP-ARB-CONTRACT
  requirement: FC-EVICT-RESP-ARB
  stimulus: 待 owner 确认 evict done 与 pipe_resp 同拍竞争/优先级合同后，构造同拍竞争激励并复验。
  expected: 当前无独立 expected；保留 gap，不将 RTL 优先级视为合同答案。
  oracle: 尚无独立依据；需设计 owner 确认同拍竞争合同。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: evict done 与 pipe_resp 同拍竞争/优先级仅来自 RTL 推断，待确认。
- id: S-ARB-RR-CONTRACT
  requirement: FC-ARB-RR
  stimulus: 待 owner 确认 10 路轮询顺序/公平性/初始指针合同后，构造多源同拍与背压激励并复验。
  expected: 当前无独立 expected；保留 gap，不将初始 lastGrant 行为视为合同答案。
  oracle: 尚无独立依据；需设计 owner 确认仲裁合同。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: 初始 lastGrant 未复位且轮询顺序/公平性无独立合同。
- id: S-PERF-CONTRACT
  requirement: FC-PERF
  stimulus: 待设计 owner 提供 perf 事件定义、计数分母与消费者合同后，构造占用/握手历史并复验。
  expected: 当前无独立 expected；保留 gap，不将 RTL 分桶与延迟实现视为合同答案。
  oracle: 尚无独立依据；缺独立 perf 合同。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: perf 事件定义/计数分母/消费者合同仅来自 RTL 推断，缺独立 perf 合同。
- id: S-RESET-CONTRACT
  requirement: FC-RESET
  stimulus: 待 owner 确认复位覆盖范围与未复位阻塞/仲裁/perf 寄存器初值后，构造在途复位激励并复验。
  expected: 当前无独立 expected；保留 gap，不将未复位寄存器的观测收敛视为合同答案。
  oracle: 尚无独立依据；需设计 owner 确认复位范围合同。
  completion: 取得合同并补齐独立 oracle 与成对比较后方可关闭；当前保持 deferred。
  status: deferred
  reason: 未复位阻塞/仲裁/perf 寄存器初值与复位范围仅来自 RTL 推断，待 owner 确认。
```


## 实现与检查

后续环境与用例按 `scenarios` 与 `behavior_matrix` 实现：用例以 `@pytest.mark.scenario("<S-ID>")` 关联场景，在真实比较位置调用 `ut_check("<M-ID>", expected=..., actual=...)`，矩阵 id 保持稳定。比较器必须使用逐笔输入历史/独立参考模型和真实 DUT 快照，不得传两份预期、照抄 RTL 或用常量代替实测。定向用例应优先一次覆盖同场景多个 `planned` 单元，但失败后未执行到的单元仍按缺失证据处理。

覆盖实现与用例内一致性自检须对账：21 个 FC、21 个 CK、21 个 active 场景、61 条矩阵行（45 `planned`、16 `gap`），每个 CK 至少有一个 planned 或 gap 处置，每个场景至少关联一个矩阵行，`planned` 仅指向 active 场景，`gap` 带非空 reason。自检只证明资料关联一致，不替代真实运行、独立 oracle 或硬件覆盖。

## 退出与残余

退出条件：全部 45 条 `planned` 单元在功能用例中实际比较并保留原生结果；16 条 `gap` 保持未证明状态并记录关闭条件；不得将场景标记、自检通过或 gap 处置计入硬件 PASS。实际运行、nodeid、波形/覆盖证据写入 `docs/reviews/` 或交付报告，不回填本规格。

残余范围：14 条 `inferred/open` FC 的独立合同缺失，特别是 `pipe_resp`/replay、evict 接口与 done 语义、RR 初始指针、perf 定义与复位范围。若 owner 未确认，最终报告必须明确标注未证明范围与 `INCOMPLETE`，不得将本规格的计划关联写成已验证结论。