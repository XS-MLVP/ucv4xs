
# ProbeQueue 验证规格

## 范围、依据与当前阶段边界

本文件承接 `ut_project/docs/spec/design/ProbeQueue.md` 中的行为族、要求（PQ-REQ-001..011）、检查点（CP-*）、观察精度项（OP-01..20）与待确认项（OPEN-001..005），只维护场景与行为矩阵；本阶段不运行 DUT、不编写用例、不填写尚未执行的 pass/fail，也不声称硬件通过。

输入资料状态保持 `document_mode=derive`、`documents={}`：没有启动时提供的独立签核规格，所有要求仍为 `inferred` 或 `open`，不能升格为 `confirmed`。OPEN-001..005 与 OP-01..20 全部保留，未确认边界不因场景登记而关闭。

## 行为等价类与划分依据

划分维度按硬件事务类别、合法前态与历史、响应结果域展开，不按用例标题或旧 ID 划分：

- 事务类别：probe 受理与条目分配、probe 请求字段与 vaddr 构造、LR/SC 阻塞与 update_resv_set 阻塞、条目响应完成与 replay/retry、tag/data 局部 evict 请求与完成回收、10 路 RR 仲裁与输出保持、perf 事件计数、异步复位、合法输入域。
- 合法历史：复位释放后的空闲条目；B 请求为合法 ProbeBlock 且无同块在途重复；evict 仅在条目空闲时受理；io_evict_done 仅在对应条目等待态给出；io_pipe_resp 仅在条目等待态消费；不施加非法探针作为反例。
- 响应结果域：正常完成；下游背压（io_pipe_req_ready=0）；LRSC/update_resv_set 阻塞保持与解除；响应 replay=1 与 retry_ready 约束；evict done_resp 合并与优先级竞争；perf 阈值边界（含 count=2 无分类）；复位/在途取消（open）；非法输入/错误响应（本层无端口，out-of-domain/na）。

大空间采用定向边界加有区分性交叉，不要求全笛卡尔积：8 条目分配覆盖 0..8 占用与释放后再分配；vaddr 覆盖 data[2:1] 四种取值与 address[11:0] 边界；LRSC 覆盖同块低 6 位差异与相邻块；响应 id 覆盖匹配/不匹配与等待/非等待；RR 覆盖多请求并发、背压、阻塞与同拍切换；perf 阈值区间本身很小，逐区间及 count=2 全部覆盖；字段固定常量与零扩展按独立期望逐字段比较。

| 等价类 ID | 行为族/要求 | 合法前提与历史 | 划分/合并依据 | 正确与代表性错误差异 | 观察位置（规划） | 状态 |
|---|---|---|---|---|---|---|
| EQ-ACCEPT-ALLOC | G-PROBE-ACCEPT / PQ-REQ-001 | 复位释放；合法 ProbeBlock 且无同块在途重复 | 按占用数 0..8 与释放后再分配拆分，不按字段值拆分 | 正确为最低空闲编号且满时 ready=0；错误算法如分配最高空闲或满时仍接受会在 ready 与 io_pipe_req_bits_id 上产生不同观察 | io_mem_probe_ready 沿前值；接受沿；io_pipe_req 握手沿 id | planned |
| EQ-PROBE-VADDR | G-PROBE-ACCEPT / PQ-REQ-002 | 合法 B 请求被接受 | 按 data[2:1] 与 address[11:0] 边界合并为定向组合 | 正确 vaddr 为 {36'b0,data[2:1],addr[11:0]} 且高位恒零；错误算法如漏别名位或截断 addr 会在 vaddr 比较中区分 | io_pipe_req 握手沿 addr/vaddr/id/param/need_data | planned |
| EQ-PROBE-FIELDS | G-PROBE-REQ / PQ-REQ-003 | 已接受 probe 获得仲裁且未被阻塞 | 按 param 编码与 need_data 0/1 组合拆分，固定常量合并检查 | 正确透传 param/need_data/addr/vaddr/id 且 probe 固定字段为 0；错误算法如置位 local_evict 或漏 id 零扩展可区分 | io_pipe_req 握手沿全部 bits 字段 | planned |
| EQ-LRSC | G-LRSC-BLOCK / PQ-REQ-004 | 合法 probe/evict 已进入条目或输出路径；保留块由父块合法驱动 | 按同块/异块、低 6 位差异、probe/evict 与释放恢复拆分 | 正确仅比较 [47:6] 且下一拍生效；错误算法如比较完整 48 位或组合直通阻塞会在低 6 位差异与生效拍上区分 | io_pipe_req_valid/bits 沿前值；保留块输入 | planned |
| EQ-RESVSET | G-LRSC-BLOCK / PQ-REQ-005 | 存在已选待发请求或正在发起新请求；update_resv_set 合法驱动 | 按单拍/持续与缓冲满/空拆分 | 正确严格延后一拍且阻塞拍 valid=0、字段保持；错误算法如同拍阻塞或丢弃请求会在 valid 与解除后握手区分 | update_resv_set 采样沿后次拍起 io_pipe_req_valid/bits | planned |
| EQ-RESP | G-ENTRY-LIFE / PQ-REQ-006 | 已发出 probe 请求并处于等待响应态 | 按完成、不匹配/无效/非等待态、replay=1 与 retry_ready 延迟拆分 | 正确仅匹配 id 在等待态消费且 replay 受 retry_ready 约束；错误算法如忽略 id 匹配或忽略 retry_ready 会在释放/重发时刻区分 | 响应沿后 io_mem_probe_ready 与后续 io_pipe_req 握手 | planned |
| EQ-EVICT-REQ | G-EVICT / PQ-REQ-007 | evict 条目空闲；请求字段合法 | 按 tag/data、probe 0/1、way_en/clean_only 与低 6 位非零拆分 | 正确固定字段与块对齐清零；错误算法如未清零低 6 位或错误 cmd/tag 会在字段比较区分 | evict ready 沿前值；io_pipe_req 握手沿 local_evict 等字段 | planned |
| EQ-EVICT-DONE | G-EVICT / PQ-REQ-007 | evict 请求已发出并等待 done；done 按 bits 合法到达 | 按 tag/data、probe 0/1、done_resp 合并与两类竞争拆分 | 正确 probe_resp 优先、tag 优先于 data、done_resp 强制 replay=1；错误优先级会在条目重发与 evict 释放顺序区分 | evict done 后条目重发/重放与 ready 的公开结果 | planned |
| EQ-ARB | G-ARB / PQ-REQ-008 | 多个条目同时有合法请求；io_pipe_req_ready 可被拉低 | 按并发数、背压多拍、阻塞、同拍切换与复位后起点拆分 | 正确 RR 轮转与单拍保持；错误算法如固定优先级、重复/丢失或在背压改字段会在握手序列区分 | 每个 io_pipe_req 握手沿 id/字段与背压/阻塞沿稳定性 | planned |
| EQ-PERF | G-PERF / PQ-REQ-009 | 条目状态变化或 io_pipe_req fire；复位后观察 | 按阈值 0..1、2、3..4、5..6、7..8 与延迟边界拆分 | 正确 probe-only 计数、count=2 无分类与 2/3 拍延迟；错误算法如计入 evict 或零延迟会在对应拍输出区分 | io_perf_0..4_value 沿前值，按公开历史延迟对齐 | planned |
| EQ-RESET | G-RESET / PQ-REQ-010 | 存在或不存在在途条目时施加复位 | 按无在途、有在途与已选请求拆分；在途取消保持 open | 候选清 state/replaying/selected_req_valid 与释放后 ready 可观察；在途取消与无复位寄存器边界不能由 RTL 自证 | 复位沿与释放后 ready/io_pipe_req_valid；不采样无效 bits | planned |
| EQ-LEGAL | G-LEGAL-DOMAIN / PQ-REQ-011 | 动态仅合法 ProbeBlock 且无同块在途重复 | 静态断言/端口差异与动态合法域合并核对 | 生成 RTL 无断言/拒绝端口；非法输入不构成反例或覆盖信用 | 源码/端口静态对照；合法域受理行为 | planned |
| EQ-OOD-UPSTREAM | 多行为族出域项 | 上游合同定义 | 本层不可观察或由上层承接，单列不归入其他 | 本层无独立 expected，不能计入本层通过 | 承接层接口 | out-of-domain |

| 行为族 × 结果域 | 正常完成 | 背压/阻塞保持 | replay/retry | 合并优先级 | 阈值/边界 | 复位/取消 | 非法/错误域 |
|---|---|---|---|---|---|---|---|
| G-PROBE-ACCEPT | planned：PQ-SCN-ACCEPT-ALLOC | planned：满 8 条 ready=0 与背压 | na：无响应 replay 域 | na：无合并路径 | planned：0..8 占用与释放后再分配 | gap：OPEN-003 在途取消 | na：无非法错误端口（OPEN-001） |
| G-PROBE-REQ | planned：PQ-SCN-PROBE-FIELDS | planned：同请求在背压下字段保持 | na：字段构造不因 replay 改变（由 G-ENTRY-LIFE 检查重发） | na | planned：PQ-SCN-PROBE-VADDR 别名位/高位边界 | gap：OPEN-005 复位后无效载荷不采样 | na |
| G-LRSC-BLOCK | planned：PQ-SCN-LRSC-BLOCK 异块放行 | planned：同块阻塞与解除恢复；PQ-SCN-RESVSET-BLOCK | na | na | planned：低 6 位差异与相邻块 | gap：resvsetProbeBlock 无复位初值（OPEN-005） | na |
| G-ENTRY-LIFE | planned：PQ-SCN-RESP-COMPLETE | planned：响应前背压与重发保持 | planned：PQ-SCN-RESP-REPLAY 与 retry_ready | gap：done_resp 优先级见 G-EVICT | na | gap：在途复位取消（OPEN-003） | na：无 fault 端口 |
| G-EVICT | planned：PQ-SCN-EVICT-REQ | planned：evict 请求背压/阻塞保持 | planned：probe=1 done_resp 强制 replay | planned：PQ-SCN-EVICT-DONE probe_resp>tag>data | gap：固定字段/低 6 位清零独立合同（OPEN-005） | gap：OPEN-003/005 | out-of-domain：实际淘汰执行与 evict_done 产生由父块承接 |
| G-ARB | planned：PQ-SCN-ARB-ORDER-HOLD | planned：背压与阻塞保持 | na | planned：多请求 RR 与同拍切换 | gap：公平性/有界等待与复位后 lastGrant 起点（OPEN-005） | planned：复位后首授权以实测校准 | na |
| G-PERF | planned：PQ-SCN-PERF-EVENTS | planned：fire 抑制时 perf_0=0 | na | na | planned：阈值 0..1/2/3..4/5..6/7..8 与 2/3 拍延迟 | gap：perf 寄存器无复位基线（OPEN-004） | out-of-domain：perf 汇总与 CSR 由父块承接 |
| G-RESET | planned：PQ-SCN-RESET 候选清 0 | planned：复位释放后 ready 恢复 | gap：在途取消（OPEN-003） | na | planned：不采样无效 bits（OP-18） | planned：有/无在途复位候选观察 | na |
| G-LEGAL-DOMAIN | planned：PQ-SCN-LEGAL-DOMAIN 合法域 | na | na | na | gap：OPEN-001/002 独立签核与断言裁剪确认 | na | out-of-domain：PQ-SCN-OOD-ILLEGAL-PROBE 由父块/owner 承接 |

## 硬件事务描述约定

以下约定用于所有场景的 stimulus 与 completion；单元测试代驱的上游只说明其接口角色，不把测试 API 名当作信号，也不把上游整机行为当作本层观察。

- 生产者与端口：B 通道 probe 生产端（父块 probeArb 角色）在 `io_mem_probe_valid=1` 时向 `io_mem_probe_bits_param/address/data` 送合法 ProbeBlock，保持直到 `io_mem_probe_ready=1` 的上升沿握手；tag/data 局部 evict 生产端（父块 tagEvictArb/dataEvictArb 角色）分别在 `io_tag_evict_*`、`io_data_evict_*` 上以 `valid&&ready` 握手送 EccEvictReq；MainPipe 侧接收端（父块 MainPipe 角色）在 `io_pipe_req_valid&&io_pipe_req_ready` 的上升沿采样全部 `io_pipe_req_bits_*` 并可在背压时拉低 `io_pipe_req_ready`；MainPipe 响应端驱动 `io_pipe_resp_valid/bits_id/bits_replay`；父块驱动 `io_lrsc_locked_block_valid/bits`、`io_update_resv_set` 与 `io_evict_done_valid/bits`。
- 组合传播：`io_mem_probe_ready`（8 个 probe 条目空闲 OR）与 `io_tag_evict_ready`/`io_data_evict_ready`（条目 state==0）为组合输出，只在上升沿前按沿前组合值判定，不当作寄存事件。
- 握手：B 受理、evict 受理与 MainPipe 请求成交都只在 `valid && ready` 的上升沿发生；背压或阻塞拍不记成交，已选载荷保持。
- 单周期事件：`io_pipe_resp_valid` 与 `io_evict_done_valid` 在对应条目等待态按上升沿前值单拍消费，不是握手；`io_update_resv_set` 在上升沿采样后经 `resvsetProbeBlock` 严格延后一拍影响输出。
- 保持电平：`io_pipe_req_ready=0` 的下游背压、`io_lrsc_locked_block_valid=1` 的保留块有效电平、`io_update_resv_set` 持续高电平期间，相关输出 valid 与载荷必须保持稳定，解除后原请求恰好成交一次。
- 寄存延迟：条目级 LRSC 阻塞（ProbeEntry 内寄存）、输出级 `resvsetProbeBlock`、`selected_req_valid/bits` 单拍输出缓冲均为下一拍生效；perf_0 相对 fire 延迟 2 拍，perf_1..4 相对条目状态变化延迟 3 拍。
- 响应合并路径：直接 `io_pipe_resp_valid` 优先；仅当 `io_pipe_resp_valid=0` 时把 evict `done_resp` 合入条目响应路径并强制 `replay=1`；tag done_resp 优先于 data。
- 禁止副作用与观察边界：不得读取 DUT 内部 state/replaying/perfValidCount/lastGrant 等作为期望或观察；`io_pipe_req_valid=0` 时不采样 `io_pipe_req_bits_*` 载荷（OP-18）；不得把非法探针结果当作反例或覆盖信用（OPEN-001）；独立 expected 只来自输入历史、公开握手与已声明的 inferred/open 合同，不照抄 RTL 边界表达式。

## 结构化行为矩阵与场景

以下 YAML 中 `planned` 表示计划而非 PASS；`gap`/`na`/`out-of-domain` 与 deferred/out-of-domain 场景均写清原因、承接方或关闭条件。尚未执行任何场景，不填写 pass/fail。

```yaml
kind: verification
dut: ProbeQueue
behavior_matrix:
  - scenario: PQ-SCN-ACCEPT-ALLOC
    outcome: '正常受理、0..8 占用、满占用 ready=0 与释放后再分配的最低空闲编号'
    status: planned
  - scenario: PQ-SCN-ACCEPT-ALLOC
    outcome: '非法 B 请求错误/冲突响应域'
    status: na
    reason: '生成 RTL 无 source/opcode 端口与非法请求错误/冲突输出（OP-01/OP-15/OPEN-001）；该域不在本层端口可观察范围，合法域由父块保证。'
  - scenario: PQ-SCN-PROBE-VADDR
    outcome: 'vaddr 位拼接、addr 全宽转发与 id 零扩展'
    status: planned
  - scenario: PQ-SCN-PROBE-VADDR
    outcome: '别名位含义与 vaddr 高位常量的独立确认'
    status: gap
    reason: '缺 owner 对 data[2:1] 别名位与高 36 位恒零的独立合同（OPEN-005/OP-03）；取得确认后转 confirmed 并补独立比较依据。'
  - scenario: PQ-SCN-PROBE-FIELDS
    outcome: 'probe 字段透传、固定常量与 id 高 3 位为零'
    status: planned
  - scenario: PQ-SCN-PROBE-FIELDS
    outcome: 'param 编码域与固定字段的独立合同确认'
    status: gap
    reason: '缺 owner 对 param 编码域、cmd/local_evict/way_en 固定值与 need_data 语义的独立合同（OPEN-005/OP-06）；当前仅按 inferred 候选规则比较。'
  - scenario: PQ-SCN-LRSC-BLOCK
    outcome: '同块阻塞、异块放行、低 6 位差异与释放恢复'
    status: planned
  - scenario: PQ-SCN-LRSC-BLOCK
    outcome: 'LRSC 阻塞生效拍与 evict 输出级阻塞的独立合同'
    status: gap
    reason: '缺 owner 对条目级/输出级阻塞精确生效拍、取消边界及 evict 是否受输出级 lrsc 阻塞的确认（OPEN-005/OP-09/OP-20）。'
  - scenario: PQ-SCN-RESVSET-BLOCK
    outcome: 'update_resv_set 次拍全阻塞、缓冲满/空与解除恢复'
    status: planned
  - scenario: PQ-SCN-RESVSET-BLOCK
    outcome: 'resvsetProbeBlock 无复位初值与复位后行为'
    status: gap
    reason: 'resvsetProbeBlock 无复位，复位后初值与阻塞行为需 owner 确认（OPEN-005/OP-17）；当前不假设为 0。'
  - scenario: PQ-SCN-RESP-COMPLETE
    outcome: '匹配 id 响应完成释放；不匹配 id、valid=0 与非等待态无影响'
    status: planned
  - scenario: PQ-SCN-RESP-COMPLETE
    outcome: '独立 DUT 的响应完成验证责任与合同'
    status: gap
    reason: '功能点文档 PQ-FP-004 与生成 RTL 导出 io_pipe_resp_* 存在责任冲突（OPEN-003）；需 owner 书面确认是否由独立 DUT 验证完成语义。'
  - scenario: PQ-SCN-RESP-COMPLETE
    outcome: '总线 fault/refill 错误响应域'
    status: na
    reason: 'DUT 无 error/fault 输入输出端口，本层合同不定义该响应域（OP-01/OP-15）；不强行增加无端口错误列。'
  - scenario: PQ-SCN-RESP-REPLAY
    outcome: 'replay=1 回请求态、retry_ready 约束延迟重发与字段保持'
    status: planned
  - scenario: PQ-SCN-RESP-REPLAY
    outcome: 'replay/retry_ready 与 replaying 清除的独立合同'
    status: gap
    reason: '缺 owner 对 replay 重发时机、retry_ready=tagEvict.ready & dataEvict.ready 与 replaying 清除边界的书面确认（OPEN-003）。'
  - scenario: PQ-SCN-EVICT-REQ
    outcome: 'tag/data 受理与 local_evict 请求字段（含地址低 6 位清零）'
    status: planned
  - scenario: PQ-SCN-EVICT-REQ
    outcome: 'evict 行为族与固定字段独立合同'
    status: gap
    reason: '现有功能点未单列 evict 行为族，且固定编码/低 6 位清零/id 零扩展缺独立合同（OPEN-005/OP-05/OP-06/OP-07）；需 owner 确认。'
  - scenario: PQ-SCN-EVICT-DONE
    outcome: 'evict_done 回收、probe=0/1、done_resp 合并与优先级'
    status: planned
  - scenario: PQ-SCN-EVICT-DONE
    outcome: 'done_resp 优先级与 probe_id 合法域合同'
    status: gap
    reason: '缺 owner 对 probe_resp 优先于 done_resp、tag 优先于 data、强制 replay=1 与 probe_id 合法域的确认（OPEN-005/OP-19）。'
  - scenario: PQ-SCN-ARB-ORDER-HOLD
    outcome: '多请求 RR 轮转、背压/阻塞保持与同拍切换'
    status: planned
  - scenario: PQ-SCN-ARB-ORDER-HOLD
    outcome: '公平性/有界等待与复位后 lastGrant 起点合同'
    status: gap
    reason: 'lastGrant 无复位，复位后起点与是否存在公平性/最大等待合同未独立确认（OPEN-005/OP-16）；当前以实测首授权校准后验证轮转。'
  - scenario: PQ-SCN-PERF-EVENTS
    outcome: '阈值分类、count=2 无分类、2/3 拍延迟与 6-bit 零扩展'
    status: planned
  - scenario: PQ-SCN-PERF-EVENTS
    outcome: 'perf 统计范围、延迟与无复位独立合同'
    status: gap
    reason: 'perfValidCount 仅统计 probe 条目、count=2 不命中分类、延迟 2/3 拍与寄存器无复位需 owner 确认（OPEN-004/OP-11/OP-12）。'
  - scenario: PQ-SCN-RESET
    outcome: '复位候选清 state/replaying/selected_req_valid 与释放后 ready 恢复'
    status: planned
  - scenario: PQ-SCN-RESET-INFLIGHT
    outcome: '在途请求取消与无复位寄存器观察边界'
    status: gap
    reason: '缺 owner 对复位生效沿、在途请求取消与 req_*/selected_req_bits_*/resvsetProbeBlock/perf/lastGrant 无复位边界的确认（OPEN-003/OPEN-005/OP-18）。'
  - scenario: PQ-SCN-LEGAL-DOMAIN
    outcome: '合法域输入正常行为与断言裁剪静态差异登记'
    status: planned
  - scenario: PQ-SCN-LEGAL-DOMAIN
    outcome: '独立签核规格、基线版本与 confirmed 依据'
    status: gap
    reason: 'document_mode=derive 且 documents={}，缺启动时未变化的独立签核规格与 RTL 基线映射（OPEN-002）；需 owner 提供后重启确认。'
  - scenario: PQ-SCN-OOD-PROBEACK
    outcome: 'MainPipe probe 执行、数据返回与 C 通道 ProbeAck 端到端'
    status: out-of-domain
    reason: '由父块 MainPipe 与 DCache 顶层承接，本独立 DUT 无该端到端观察端口；历史顶层 test_probe_ack 不作为本层通过依据。'
  - scenario: PQ-SCN-OOD-EVICT-EXEC
    outcome: '实际淘汰执行与 io_evict_done 产生'
    status: out-of-domain
    reason: '由 MainPipe/WBQ/父块承接；本层只负责 evict 排队与响应回收，不验证淘汰执行。'
  - scenario: PQ-SCN-OOD-LRSC-STATE
    outcome: 'LR/SC 保留集合维护'
    status: out-of-domain
    reason: '保留状态集合由父块维护；本层只消费 io_lrsc_locked_block_* 输入，不修改保留状态。'
  - scenario: PQ-SCN-OOD-PERF-AGG
    outcome: 'perf 汇总与 CSR 上报'
    status: out-of-domain
    reason: '由父块/CSR 承接；本层只产生 5 组 6-bit 事件输出。'
  - scenario: PQ-SCN-OOD-ILLEGAL-PROBE
    outcome: '非法 B probe 的拒绝/断言与同块在途冲突检测'
    status: out-of-domain
    reason: '生成 RTL 无断言与拒绝端口，合法输入域由父块/上游保证（OPEN-001/OP-01/OP-15）；非法输入不作本层反例或覆盖信用。'
scenarios:
  - id: PQ-SCN-ACCEPT-ALLOC
    requirement: PQ-REQ-001
    stimulus: '复位释放后，B 通道 probe 生产端在 io_mem_probe_valid=1 时向 io_mem_probe_bits_param/address/data 提交合法 ProbeBlock 请求，并在 io_mem_probe_ready=1 的上升沿按握手受理；定向按序填满条目 0..7，在 8 条目全占用时继续保持 valid 观察 ready=0；随后由父块对已发请求返回 io_pipe_resp_valid 释放指定条目（含非最低编号）并再次提交，覆盖 0..8 占用与释放后再分配。'
    expected: 'io_mem_probe_ready 为 8 个 probe 条目空闲的组合 OR（沿前值）：存在空闲条目时为 1、8 条目全占用时为 0；仅 valid&&ready 的上升沿记为接受；每个接受请求分配的条目号等于独立 8 槽空闲表中编号最低的空闲条目；该条目后续在 io_pipe_req 真实握手沿的 id[2:0] 等于分配号，无丢失、重复或额外请求。'
    oracle: '独立 8 槽空闲表与最低编号优先级分配模型（由公开接受、请求握手和响应释放历史维护），以及 PQ-REQ-001 的 inferred 候选规则；不读取 DUT 内部 state。'
    completion: '覆盖空、部分占用、满占用 ready=0 与释放后再分配的接受/请求/完成全链；每个已接受请求逐身份在 io_pipe_req 握手沿比较一次并最终结清；非法 B 请求域不纳入，OPEN-001 保持。'
    status: active
  - id: PQ-SCN-PROBE-VADDR
    requirement: PQ-REQ-002
    stimulus: '向 io_mem_probe 提交合法 ProbeBlock，定向覆盖 B.data[2:1] 四种取值、B.address[11:0] 与块内偏移/跨块位组合、B.address[47:12] 非零、B.data[0]=0/1 与 B.param 组合，分别单独和并发提交。'
    expected: '对应条目首次 io_pipe_req_valid&&io_pipe_req_ready 上升沿：io_pipe_req_bits_addr 等于输入 B.address[47:0]；io_pipe_req_bits_vaddr 等于 {36''b0, B.data[2:1], B.address[11:0]}（高 36 位恒零，[13:12] 反映 data[2:1]）；io_pipe_req_bits_id 等于 {3''b0, 条目号}；probe_param/need_data 与输入一致。'
    oracle: '输入请求快照加独立位拼接/零扩展公式（inferred，来源 ProbeQueue.sv#L227-228）；别名位含义与高位常量合同保持 OPEN-005/OP-03。'
    completion: '每个接受请求在真实握手沿恰好比较一次并结清；覆盖四种 data[2:1] 与地址低位组合；独立确认缺口在 OPEN-005 保留，不将 inferred 计为已确认。'
    status: active
  - id: PQ-SCN-PROBE-FIELDS
    requirement: PQ-REQ-003
    stimulus: '提交覆盖已登记合法 param 编码（含三种取值）与 B.data[0]=needData 0/1 的合法 probe，分别单独与并发提交；在请求握手前保持字段稳定。'
    expected: 'io_pipe_req 握手沿逐字段：probe_param=B.param、probe_need_data=B.data[0]、addr/vaddr/id 与条目保存值一致；probe 请求 local_evict=0、local_evict_tag=0、local_evict_clean_only=0、local_evict_way_en=0、cmd=5''h0；id[5:3]=3''b0。'
    oracle: '输入请求快照加固定字段/零扩展候选合同（inferred，来源 ProbeEntry.sv#L142-147）；权限编码与固定字段独立合同保持 OPEN-005/OP-06。'
    completion: '所有已登记 param 与 need_data 组合及并发接受均至少完成一次真实握手字段比较，无字段差异且全部结清；不把只看 valid 当通过。'
    status: active
  - id: PQ-SCN-LRSC-BLOCK
    requirement: PQ-REQ-004
    stimulus: 'LR/SC 保留块生产端在 io_lrsc_locked_block_valid=1 时驱动 io_lrsc_locked_block_bits：分别与待发 probe/evict 目标块 [47:6] 相等（含低 6 位不同）和不等（相邻块），并在阻塞期间保持/撤销 valid；同时提交同块与异块 probe 及 evict 请求。'
    expected: '块比较仅用 [47:6]；条目级 io_pipe_req_valid_REG 与输出级 resvsetProbeBlock 在比较成立后的下一拍起抑制 io_pipe_req_valid=0，阻塞拍无握手且已选字段保持；异块请求可成交；保留块撤销后下一拍恢复且原请求首次握手恰好一次；输出级阻塞对 probe 与 evict 均生效（OP-20 候选）。'
    oracle: '独立 [47:6] 块比较与寄存延迟模型（比较成立后下一拍生效），来自 PQ-REQ-004 的 inferred 规则；生效拍、取消边界与 evict 输出级阻塞合同保持 OPEN-005/OP-09/OP-20。'
    completion: '同块/异块、低 6 位差异、probe/evict、阻塞保持与释放恢复均覆盖并结清所有已接受请求；未确认时序仅按 inferred 记录差异。'
    status: active
  - id: PQ-SCN-RESVSET-BLOCK
    requirement: PQ-REQ-005
    stimulus: 'io_update_resv_set 由父块驱动为单拍与持续高电平：在 selected 缓冲已有 probe/evict 待发请求时、在缓冲为空但条目发起新请求时、以及 io_pipe_req_ready 背压期间分别施加，随后撤销。'
    expected: 'update_resv_set 为 1 的采样上升沿后下一拍起 resvsetProbeBlock 阻塞所有已选请求输出，io_pipe_req_valid=0 不成交且缓冲字段保持；缓冲满时停接新仲裁，缓冲空时允许预选进 selected 缓冲但 io_pipe_req_valid 仍为 0；撤销且无匹配保留后下一拍恢复，原请求首次握手恰好一次。'
    oracle: '独立 selected 单拍缓冲与 resvsetProbeBlock 寄存模型（严格延后一拍），来自 PQ-REQ-005 的 inferred 规则；resvsetProbeBlock 无复位初值行为保持 OPEN-005/OP-17。'
    completion: '单拍/持续 update_resv_set、缓冲满/空与背压解除均覆盖，所有已接受请求最终恰好成交一次且无额外请求。'
    status: active
  - id: PQ-SCN-RESP-COMPLETE
    requirement: PQ-REQ-006
    stimulus: 'probe 条目完成 io_pipe_req 握手进入等待响应后，父块在 io_pipe_resp_valid 上驱动：匹配 id 且 bits_replay=0；不匹配 id；valid=0；以及条目尚未等待响应时提前到达的响应。'
    expected: '仅等待态且 3-bit bits_id 等于本条目 id 的响应被消费；replay=0 释放条目回空闲并可通过 io_mem_probe_ready 与新分配观察，字段不再重发；不匹配 id、valid=0 或非等待态响应不改变条目后续请求/完成序列，无多余请求。'
    oracle: '独立条目状态模型（由公开接受、请求握手与响应历史驱动）；响应在上升沿按沿前值判断，直接 io_pipe_resp_valid 优先；响应完成责任与合同保持 OPEN-003。'
    completion: '匹配完成、不匹配 id、valid=0 与非等待态均观察并结清每个已接受请求；不读取内部 state，OPEN-003 未关闭前不计已确认通过。'
    status: active
  - id: PQ-SCN-RESP-REPLAY
    requirement: PQ-REQ-006
    stimulus: 'probe 条目等待响应时父块驱动匹配 id 且 bits_replay=1 的 io_pipe_resp_valid；随后通过 tag/data evict 入口占用/释放使 retry_ready=tagEvict.ready & dataEvict.ready 先为 0 后为 1，再以 replay=0 响应完成。'
    expected: 'replay=1 后条目回请求态并置 replaying，原请求字段保持不变；当 replaying=1 且 retry_ready=0 时重发被抑制，retry_ready=1 后在 io_pipe_req 重新握手发送原请求一次；再次 replay=0 响应后释放并清 replaying；无重复、丢失或字段变化。'
    oracle: '独立条目状态/replaying/retry_ready 模型，retry_ready 由公开 evict ready 状态计算；replay 责任与 retry 合同保持 OPEN-003。'
    completion: '覆盖 replay=1、retry_ready 0 到 1 的延迟重发与后续完成，请求序列与已接受请求逐身份结清。'
    status: active
  - id: PQ-SCN-EVICT-REQ
    requirement: PQ-REQ-007
    stimulus: 'tag/data 局部 evict 生产端分别在 io_tag_evict_* 与 io_data_evict_* 上以 valid=1 提交合法 EccEvictReq，覆盖 addr/vaddr 低 6 位非零、way_en 组合、clean_only 0/1、probe 0/1、probe_id 不同值，并保持 valid 直到 ready 握手。'
    expected: 'io_tag_evict_ready/io_data_evict_ready 为条目空闲（state==0）组合输出；仅 valid&&ready 上升沿接受；io_pipe_req 握手沿：local_evict=1、local_evict_tag=isTag（tag=1/data=0）、local_evict_clean_only=req.clean_only、local_evict_way_en=req.way_en、probe_param=2(toN)、probe_need_data=1、cmd=5''h10(M_FLUSH)、addr={req.addr[47:6],6''h0}、vaddr={req.vaddr[49:6],6''h0}、id={3''b0,req.probe_id}。'
    oracle: '独立 evict 请求字段模型（块对齐清零、固定常量与零扩展），来源 PQ-REQ-007 inferred；该行为族未列入现有功能点且固定字段合同保持 OPEN-005/OP-05/OP-06/OP-07。'
    completion: 'tag 与 data 各至少一笔受理、请求握手与字段逐项比较并结清；覆盖低 6 位非零清零与 probe_id 传递；inferred 不升格 confirmed。'
    status: active
  - id: PQ-SCN-EVICT-DONE
    requirement: PQ-REQ-007
    stimulus: 'evict 请求完成 io_pipe_req 握手进入等待后，父块驱动 io_evict_done_valid 与 io_evict_done_bits（bits=1 选 tag、bits=0 选 data），覆盖 probe=0/1、tag/data 同时 done、以及 io_pipe_resp_valid 与 done_resp 同时到达的竞争；done 仅在对应条目等待态给出。'
    expected: '对应条目收到 done 后：probe=0 直接释放并恢复 ready；probe=1 进入 done_resp 等待，仅在 ~io_pipe_resp_valid 时合入条目响应路径且强制 replay=1、id=req.probe_id，被接收后释放；probe 响应有效时 done_resp 等待（probe_resp 优先），tag done_resp 优先于 data；无误重放/串 id。'
    oracle: '独立 evict 状态与响应合并优先级模型（probe_resp 高于 tag 高于 data，done_resp 强制 replay=1）；优先级与 probe_id 合法域保持 OPEN-005/OP-19。'
    completion: '覆盖 tag/data done、probe=0/1、done_resp 合并与两类竞争；每条已接受 evict 请求与一次完成回收一一对应并结清，效果经条目后续重发/重放与 evict ready 公开观察。'
    status: active
  - id: PQ-SCN-ARB-ORDER-HOLD
    requirement: PQ-REQ-008
    stimulus: '同时就绪多个 probe 与 tag/data evict 请求（定向含 8 probe 并发与 evict 混合），由下游 io_pipe_req_ready 随机制造单拍/多拍背压与解除；穿插 io_lrsc_locked_block 与 io_update_resv_set 阻塞（缓冲满与空缓冲）；覆盖当前请求成交同拍有新仲裁结果，以及复位后 lastGrant 未复位的首个授权。'
    expected: '每次真实 io_pipe_req_valid&&io_pipe_req_ready 上升沿按 RR 轮转顺序输出一个请求且完整字段与来源 id 对应；背压/阻塞沿 valid 与字段保持稳定、无丢失重复；同拍成交与新选入可切换；复位后首个授权由实测首授权校准 lastGrant 起点，再预测后续轮转。'
    oracle: '独立 10 路 RR 与 selected 单拍缓冲模型；复位后起点不假设从 0 开始，先以实测首授权建立后续轮转预期；公平性/最大等待与 lastGrant 无复位合同保持 OPEN-005/OP-16。'
    completion: '并发多请求、背压解除、两类阻塞、同拍切换与复位后起点均覆盖，所有已接受且未取消请求恰好成交一次；禁止副作用为无额外/重复请求。'
    status: active
  - id: PQ-SCN-PERF-EVENTS
    requirement: PQ-REQ-009
    stimulus: '按公开接受/响应历史逐步占用与释放 0..8 个 probe 条目，制造与抑制 io_pipe_req 成交；在计数 0..1、count=2、3..4、5..6、7..8 区间各停留多拍；穿插 tag/data evict 占用以确认不计入 probe 计数。'
    expected: 'io_perf_0_value[0] 为 io_pipe_req 成交事件延迟 2 拍的 6-bit 零扩展；perfValidCount 仅统计 8 个 probe 条目非 invalid 数（不含 evict），经 1 拍后分类并再 2 拍输出（相对条目状态变化 3 拍）：perf_1 为 <2（0..1）、perf_2 为 3..4、perf_3 为 5..6、perf_4 为 >6（7..8），count=2 不命中任何分类；所有 perf 输出高 5 位恒零。'
    oracle: '独立 probe-only 占用计数与阈值/延迟模型（由公开接受、请求握手、响应释放推算，不读内部 perfValidCount）；统计范围/延迟/无复位合同保持 OPEN-004/OP-11/OP-12。'
    completion: '每个阈值区间与 count=2、probe/evict 成交、2/3 拍延迟边界均比较；perf 寄存器无复位，复位后以已观测基线对齐而不假设为 0。'
    status: active
  - id: PQ-SCN-RESET
    requirement: PQ-REQ-010
    stimulus: '在无在途条目与已有条目/已选请求时由外部驱动 reset 高有效异步复位，保持复位后释放；复位期间与释放后提交合法 probe/evict 新请求。'
    expected: '复位清除 probe/evict 条目 state、probe replaying 与 selected_req_valid 的候选行为可观察：释放后 io_mem_probe_ready 与 evict ready 按空闲条目恢复、io_pipe_req_valid=0；不假设 req_*、io_pipe_req_valid_REG、selected_req_bits_*、resvsetProbeBlock、perfValidCount、perf 输出寄存器与 RR lastGrant 为 0；不采样 valid=0 时的 bits 载荷（OP-18）。'
    oracle: '仅对公开可观察候选清 0 与释放后 ready 建立独立期望；在途取消语义与无复位寄存器观察边界保持 OPEN-003/OPEN-005，复位后首拍不虚构握手义务。'
    completion: '有/无在途条目与已选请求、复位期间/释放后新请求的候选观察记录；不把复位现象当作完整正确性；OPEN-003/005 未关闭前该部分保持未决。'
    status: active
  - id: PQ-SCN-RESET-INFLIGHT
    requirement: PQ-REQ-010
    stimulus: '存在已接受/已选/在途 probe 与 evict 请求及缓冲阻塞时施加异步复位，观察取消与恢复；仅在 owner 确认取消语义后细化具体激励。'
    expected: '等待 OPEN-003/OPEN-005 确认复位生效沿、在途请求取消与无复位寄存器边界后定义。'
    oracle: '当前无独立确认依据；仅 RTL 候选不可作为签核 oracle。'
    completion: '确认合同并补充成对实验、明确取消边界后才可关闭；本轮不声称已验证该行为。'
    status: deferred
    reason: 'OPEN-003/OPEN-005 未确认在途请求取消语义、复位生效沿与无复位数据/阻塞/perf/仲裁寄存器边界；需设计 owner 书面确认后补场景。'
  - id: PQ-SCN-LEGAL-DOMAIN
    requirement: PQ-REQ-011
    stimulus: '静态对照 ProbeQueue/Probe.scala#L309-315 的 opcode 与同块冲突断言与生成 RTL 的端口/结构；动态只提交合法 ProbeBlock 且无同块在途重复的 B 请求并核对其正常受理与请求行为。'
    expected: '生成 RTL 无对应 assert 与拒绝输出（无 source/opcode 端口、无非法错误/冲突端口）；合法域输入按 PQ-REQ-001..003 正常受理与请求；不将非法探针结果作为功能反例或覆盖信用。'
    oracle: '静态源码/端口差异对照与合法输入前提（OPEN-001/OP-01/OP-15）；断言裁剪是否设计意图待 owner 确认。'
    completion: '静态差异登记完成且动态仅覆盖合法域；若 owner 要求本层报错或保留断言则另立缺口与实验；当前保持 open 不计通过。'
    status: active
  - id: PQ-SCN-OOD-PROBEACK
    requirement: PQ-REQ-003
    stimulus: '父块 MainPipe 与 DCache 顶层接收 probe 请求并执行访问与 C 通道 ProbeAck/Release 生成；本层仅观察已导出 io_pipe_req 握手。'
    expected: '由上层合同定义，本层不定义端到端 expected。'
    oracle: '无本层独立 oracle；由 DCache 顶层端到端验证承接。'
    completion: '由 DCache 顶层验证承接，本层不计通过；历史顶层 test_probe_ack 不作为本独立 DUT 依据。'
    status: out-of-domain
    reason: 'MainPipe probe 执行、数据返回与 C 通道 ProbeAck/Release 由父块 MainPipe 与 DCache 顶层承接，本独立 DUT 无该端到端观察端口。'
  - id: PQ-SCN-OOD-EVICT-EXEC
    requirement: PQ-REQ-007
    stimulus: 'MainPipe/WBQ/父块执行实际 cache 淘汰并产生 io_evict_done；本层仅观察 evict 请求排队与完成回收的公开端口行为。'
    expected: '由上层合同定义；本层不定义淘汰执行结果。'
    oracle: '无本层独立 oracle；由 MainPipe/WBQ/父块承接。'
    completion: '由上层验证承接，本层不计通过。'
    status: out-of-domain
    reason: 'tag/data 局部 evict 的实际淘汰执行与 io_evict_done 产生由 MainPipe/WBQ/父块负责，不在本层闭合。'
  - id: PQ-SCN-OOD-LRSC-STATE
    requirement: PQ-REQ-004
    stimulus: '父块维护 LR/SC 保留集合并在需要时驱动 io_lrsc_locked_block_*；本层只消费该输入。'
    expected: '保留集合维护与更新由上层合同定义；本层不定义保留状态正确性。'
    oracle: '无本层独立 oracle；由父块承接。'
    completion: '由父块验证承接，本层不计通过。'
    status: out-of-domain
    reason: 'LR/SC 保留集合的维护由父块负责，本层只消费 io_lrsc_locked_block_* 输入且不修改保留状态。'
  - id: PQ-SCN-OOD-PERF-AGG
    requirement: PQ-REQ-009
    stimulus: '父块/CSR 汇总 io_perf_0..4_value 并上报；本层只产生 6-bit 事件输出。'
    expected: '汇总与 CSR 上报语义由父块合同定义；本层不定义上报格式。'
    oracle: '无本层独立 oracle；由父块/CSR 承接。'
    completion: '由父块/CSR 验证承接，本层不计通过。'
    status: out-of-domain
    reason: 'io_perf_* 的汇总与 CSR 上报由父块/CSR 承接，不在本独立 DUT 范围内。'
  - id: PQ-SCN-OOD-ILLEGAL-PROBE
    requirement: PQ-REQ-011
    stimulus: '上游产生非法 opcode 或同块在途重复的 B probe 并由父块/顶层处理；本层不施加非法探针作为功能反例。'
    expected: '非法输入拒绝/断言行为由父块或 owner 确认后的新要求定义；本层无错误输出端口。'
    oracle: '当前无独立确认依据（OPEN-001/OP-01/OP-15）；不得把非法探针结果作为覆盖信用。'
    completion: '由父块/owner 确认责任并承接；若要求本层报错则另立缺口与实验。'
    status: out-of-domain
    reason: '生成 RTL 无 source/opcode 端口、断言与拒绝输出，合法输入域由父块/上游保证（OPEN-001/OP-01/OP-15）。'
```

## 独立 oracle 来源与未证明范围

| 行为/期望 | 独立来源与适用范围 | 代表性错误算法与成对控制 | 当前状态 |
|---|---|---|---|
| 8 槽空闲表与最低编号分配 | 输入接受/响应释放历史加 PQ-REQ-001 inferred 规则；仅适用公开条目分配与 ready | 错误算法取最高空闲或满时仍接受；成对控制在同块/非满释放后观察 id 与 ready 差异 | inferred，OPEN-001/002 待确认 |
| probe vaddr 拼接与零扩展 | 输入 B.data[2:1]/B.address[11:0] 快照加位拼接公式；仅适用已导出 vaddr | 错误算法漏别名位或截断地址；用 data[2:1] 四种取值与地址高位非零区分 | inferred，OPEN-005/OP-03 待确认 |
| probe 请求字段与固定常量 | 输入请求快照加固定字段候选合同 | 错误算法置位 local_evict/漏 id 零扩展/错误 need_data；逐字段比较区分 | inferred，OPEN-005/OP-06 待确认 |
| LRSC 块比较与阻塞生效拍 | [47:6] 块比较模型与寄存延迟规则 | 错误算法比较完整 48 位或同拍阻塞；用低 6 位不同同块与相邻块成对区分 | inferred，OPEN-005/OP-09/OP-20 待确认 |
| update_resv_set 次拍阻塞 | selected 单拍缓冲与 resvsetProbeBlock 寄存模型 | 错误算法同拍阻塞或丢弃已选请求；用单拍/持续与满/空缓冲区分 | inferred，OPEN-005/OP-17 待确认 |
| 响应完成与 replay/retry | 公开接受/请求/响应历史驱动的条目状态模型；retry_ready 由公开 evict ready 计算 | 错误算法忽略 id 匹配或忽略 retry_ready；用不匹配 id 与 evict 占用 0/1 切换区分 | inferred，OPEN-003 待确认 |
| evict 请求字段与完成合并 | evict 输入快照加固定字段与优先级候选模型 | 错误算法不清零低 6 位、错误 tag/cmd 或忽略 probe_resp 优先；用 tag/data 并发与 probe_resp 竞争区分 | inferred，OPEN-005/OP-05/OP-06/OP-07/OP-19 待确认 |
| RR 仲裁与单拍保持 | 公开握手序列加 RR 轮转与缓冲模型；复位后以实测首授权校准 | 错误算法固定优先级、重复/丢失或背压改字段；用多请求并发与背压多拍区分 | inferred，OPEN-005/OP-16 待确认 |
| perf 事件与阈值延迟 | 公开接受/响应/握手历史推算的 probe-only 计数与阈值/延迟模型 | 错误算法计入 evict、零延迟或 count=2 误分类；用阈值区间、count=2 与延迟边界区分 | inferred，OPEN-004/OP-11/OP-12 待确认 |
| 复位候选清 0 | 仅公开可观察 state 恢复与 ready 行为；不复位寄存器不自证 | 错误算法假设全部寄存器复位为 0；以不采样无效 bits 与实测基线区分 | open，OPEN-003/OPEN-005 待确认 |
| 合法输入域与断言差异 | Probe.scala#L309-315 与生成 RTL 静态对照 | 错误假设生成 RTL 保留断言或存在拒绝端口；以端口/结构核对区分 | open，OPEN-001 待确认 |

未证明范围与残余：OPEN-001..005 全部保持 open，不把 inferred/open 升格 confirmed；OP-01..OP-20 的观察缺口不按现有端口缩小要求。非法 B 请求域、MainPipe 执行/ProbeAck、实际淘汰执行、LR/SC 保留集合维护与 perf 汇总由父块/上层承接，不计本层通过。在途复位取消、无复位数据/阻塞/perf/仲裁寄存器边界、evict 优先级与 probe_id 合法域、perf 统计范围/延迟与公平性/复位后 lastGrant 起点均保留为 gap/deferred，待 owner 提供独立确认后补齐。

## 基础事务 API 与最小独立判据（阶段 9 接口）

环境事务 API 将四阶段分离，供后续基础 API 测试（@pytest.mark.api）使用：

| 阶段 | API | 语义与观察 |
|---|---|---|
| 意图/排队 | submit_probe / submit_evict | 在准入边界校验字段与合法域，分配唯一 UID 并登记 pending offer；不读取或直接驱动物理引脚 |
| 发射 | handle.emitted / handle.wait_emitted() | 生产端已在引脚给出 payload 并拉高 valid；此时尚未接受 |
| DUT 接受 | handle.wait_accepted() / offer_probe / offer_evict | 仅以同一沿公开快照的 valid && ready 上升沿为接受，返回 AcceptanceRecord（slot、接受沿快照、accepted_tick） |
| 完成/结束 | handle.status()/wait_completed()、env.finish() | 由公开快照历史驱动的 ledger 记录 completed/cancelled/retried/outstanding；finish 只在 pending_offer 与 outstanding 均清零后返回 settled，不自动复位或补响应 |

最小合法事务与独立判据（后续阶段 12 的真实 DUT 基础 API 测试至少覆盖）：

- 合法 probe 事务：param 属于 {0,1,2}、address 48-bit、data 256-bit，且不得与 offered/in-flight probe 同块（OPEN-001 合法域前提）；最小定向样本接受一次基线 probe（例如 param=1,address=0x40,data=0b110），其独立 expected 来自输入快照与已声明公式：probe_param=param、probe_need_data=data[0]、addr=address、vaddr={36'b0,data[2:1],address[11:0]}、id={3'b0,slot}、local_evict=cmd=0；该 expected 不依赖读取 DUT 内部状态或参考模型阶段是否启用（可为固定答案或组合性质）。
- 合法 evict 事务：kind 属于 {tag,data}，addr 48-bit、vaddr 50-bit、way_en 4-bit、clean_only/probe 1-bit、probe_id 3-bit；最小 tag 与 data 各一笔的独立 expected 来自输入快照和 inferred 规则（块对齐低 6 位清零、probe_param=2、probe_need_data=1、cmd=5'h10、local_evict=1、local_evict_tag=isTag、id={3'b0,probe_id}）。
- 完成与守恒判据：probe 由匹配 id 的响应（replay=0 完成，replay=1 重试但不完成）或复位取消结清；evict 由 io_evict_done（bits 选 tag/data）与 probe=1 时的 done_resp 合并结清；finish 的 ledger offered/accepted/completed/cancelled/retried 与 outstanding/pending_offer 必须结清，不能把超时 wait 或响应注入作为通过依据。
- 准入负例（仅验证环境 API 拒绝，不作为 DUT 功能覆盖信用）：缺字段/未知键由构造器 TypeError 拒绝；越界编码、未知 kind、重复 UID、同块在途重复在提交前以 ProtocolError 拒绝；driver 控制请求与 env 控制 API 校验位宽/枚举/周期数。对应环境自检 tests/test_api_contracts.py（@pytest.mark.selftest + envcheck）只证明 API 准入与阶段语义，不代替阶段 12 的 @pytest.mark.api 真实 DUT 比较。
- 本阶段仅实现接口与 API 自检，不运行尚未实现的功能模板；上一段场景的独立确认缺口（OPEN-001..005）保持 open，不因接口通过而关闭。

## 一致性自检与退出约定

- 规划的一致性自检：在后续 coverage 实现与 tests 内检查行为族/要求/场景 ID 互相对账、每条 PQ-REQ-001..011 至少有一个场景且至少有一个 active 场景、behavior_matrix 仅使用 planned/gap/na/out-of-domain、非 planned 项与 deferred/out-of-domain 场景均有非空 reason、场景 ID 与行为矩阵引用一致；机械检查通过只证明资料关联一致，不证明 oracle、实际比较或行为全集正确。
- 本阶段未运行 DUT、未编写用例、未执行任何场景；所有 planned 条目只是计划，不是 PASS。实际结果由后续同轮运行回执、波形与覆盖审阅给出，届时才引用真实 run/nodeid。
- 退出前仍需满足：所有 active 场景在后续阶段真实执行并独立比较；gap/deferred 项保持披露并在 owner 确认后关闭；OPEN-001..005 与 OP-01..20 未关闭前不宣称硬件通过。
