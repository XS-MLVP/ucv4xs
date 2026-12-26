
# WritebackQueue 验证规格

## 行为划分与合法激励

本验证只通过 WritebackQueue 顶层公开端口驱动与观察。生产者在 `io_req_valid && io_req_ready` 的上升沿提交 `{param, voluntary, hasData, corrupt, addr, data}`；请求地址按 64B 行对齐（低 6 位为 0），下游 L2 消费者在 C 通道 `valid && ready` 沿接收响应，并通过 D 通道 `grant_valid/source` 返回 ack。所有场景在复位释放后的空闲状态开始，结束时需结清在途条目（完成 C 握手与匹配 ack），并在有界观察窗口内确认无额外响应。

行为族与结果域：请求受理/容量（成功接受、容量满阻塞、同地址在途阻塞）；C 响应（ReleaseData、ProbeAckData、Release、ProbeAck 四种结果域 × 双通道 × 单/双 beat）；生命周期（等待 ack、错误 source ack 不释放、匹配 ack 释放）；并发（双通道独立、多条目恰好一次）；miss 阻塞（同块阻塞、不同块/无效放行、释放解除）；握手背压；复位/性能为待确认域。

## 场景与完成义务

| 场景 ID | 合法前提/激励 | 独立预期与 oracle | 在哪一拍比较 | 完成义务与禁止副作用 |
|---|---|---|---|---|
| S-ACCEPT | 复位释放后提交合法请求，保持 valid 直到 ready；consumer 控制 C ready、D ack | 接受字段来自本次请求记录；WQ-FP-001 | `io_req_valid&&io_req_ready` 沿记录，C 握手沿比较字段 | 接受后才响应；响应完成后结清条目，窗口内无额外响应 |
| S-CAPACITY | C ready=0 下连续提交 19 个不同块地址请求；另在有条目占用时提交同地址请求 | 独立计数最多 18 个接受；第 19 与同地址请求 ready=0；WQ-ACC-02(inferred) | 每个请求 rising edge 采 `io_req_ready` | ack 释放后 ready 恢复；释放全部并确认无丢失/重复 |
| S-RESPONSE-KIND | 对 (hasData,voluntary)=(1,1),(1,0),(0,1),(0,0) 各提交请求，param 取非零、corrupt/address 区分 | opcode=`{1'b1,voluntary,hasData}`=7/5/6/4；param/address/corrupt 原样；size=6；WQ-FP-002 | 被选 C 通道首拍握手沿比较 | 四种响应各完成并结清，不得在未接受时出现响应 |
| S-CHANNEL | 分别提交 addr[6]=0、addr[6]=1 请求，两通道 ready 独立控制 | 仅 addr[6] 指定通道出现响应，另一通道不出现；WQ-FP-003 | C valid 与被选通道握手沿 | 两笔完成，另一通道无该事务响应 |
| S-BEATS | hasData=1 与 hasData=0 请求，C ready 可背压 | hasData=1 恰 2 个 256-bit beat；hasData=0 恰 1 beat 且 data=0；WQ-FP-002 | 每次 C 握手沿计数并采 data | 计数到完成且 ack 后无额外 beat |
| S-DATA-ORDER | hasData=1 请求，data 低半/高半取不同非零 pattern | 第一拍 data[255:0]、第二拍 data[511:256]（推断 TileLink beat 顺序）；WQ-FP-002 + inferred | 两个 C 握手沿的 data[255:0] | 两拍完整对账请求 512-bit 数据 |
| S-ACK-RELEASE | Release/ReleaseData 完成 C 后暂不 ack，观察占用；先发不匹配 source，再发匹配 source | C 完成未 ack 前条目保持占用；不匹配 source 不释放；匹配 ack 后释放且 ready/阻塞恢复；WQ-FP-004 | C 最后一拍后逐拍检查 block_miss_req/req_ready；grant 沿后检查释放 | 匹配 ack 后条目释放且无遗留阻塞；错误 source 无副作用 |
| S-ACK-PROBE | ProbeAck/ProbeAckData 的最后 C beat 前后观察占用 | 按 TileLink 1.7.1 Probe 响应规则（inferred；provided WQ-FP-004 适用范围待设计 owner 确认），C 握手最终完成前保持占用，完成后释放 | C 最后一拍后逐拍检查占用 | C 完成后解除阻塞；无需 D ReleaseAck（inferred） |
| S-BLOCK | 条目占用期间对 4 路 conflict check 输入同块/不同块/valid=0；释放后再输入同块 | 同块且 valid=1 对应 block_miss_req=1，不同块或 valid=0 为 0；释放后为 0；WQ-FP-005 | 输入稳定后组合采样，占用与释放两阶段 | 4 路独立核对；释放后阻塞解除 |
| S-BLOCK-LOWBITS | 条目地址 A 对齐；冲突输入高 42 位同 A、低 6 位非零 | 合同按 addr[47:6] 应阻塞，当前 RTL 全 48-bit 比较预期不阻塞；待确认 | 组合输出 | 规范确认前不判通过/缺陷（deferred） |
| S-BACKPRESSURE | 单拍与双 beat 事务中在首拍前、拍间、末拍前将 ready 拉低多拍 | valid&&!ready 时 valid 与全部 payload 逐拍稳定，仅握手沿推进 beat；BP inferred | 每个时钟沿采样 valid/payload/ready | 完成事务后无重复或丢拍 |
| S-CONCURRENT | 双通道分别背压下接受多个不同地址请求，记录全部 C 事务与 ack | 每个接受请求在 addr[6] 对应通道恰一次完整响应，无丢失/重复/串扰；ARB inferred | 全部 C 握手与 ack 汇总对账 | 全部接受条目结清，两通道均完成 |
| S-SOURCE | 多个条目同时占用，记录各自 C source；按其中一个 source 发 ack | 在途 source 唯一且多 beat 内稳定；匹配 ack 只释放对应条目（source 编码 0x11..0x22 为 inferred） | C 各 beat 与 grant 后占用 | 逐 source 释放并核对其余条目仍在途 |
| S-RESET | 有/无在途条目时复位，释放后提交新请求 | 复位生效沿和在途取消语义待设计合同确认；当前不宣称通过 | reset 期间与释放后 C valid/req_ready/block | 规范确认后补比较（deferred） |
| S-PERF | 合法请求与占用变化 | perf 事件口径未有 provided 合同，待确认 | io_perf_0..4_value | 取得合同后补判据（deferred） |

禁止副作用：在未接受请求时不得出现对应 C 响应；未匹配 source 的 ack 不得释放条目；单通道事务不得在另一通道产生响应；阻塞输出不得影响不同块或无效输入；复位外不出现非预期阻塞/响应。

## 独立判据与成对控制

独立 oracle 来源：启动时提供的 `functional-points-writeback-queue.md`（WQ-FP-001..005 与 opcode 表）、任务输入中的基线/版本身份、以及测试侧保存的已接受请求历史。opcode、字段透传、size、通道选择、beat 数、阻塞条件与主动 Release 的 ack 生命周期从合同独立计算；Probe 的 C 完成后释放按 TileLink 1.7.1 §8.1/§8.3/§8.13 推断（网址资料来源，inferred；provided WQ-FP-004 文字对 Probe 的适用性待设计 owner 确认），确认前不列为 confirmed。以上预期不读取 DUT 内部状态或 live 输出反推。多条目 source/优先级、beat 顺序、背压稳定性仅由 RTL 推断，标为 inferred 并在报告中保留未确认；复位与 perf 为 open/deferred。后续环境自检将包含错误算法对照（例如错 opcode/错通道/提前 ack 应被比较器拒绝），自检只计 selftest，不计 DUT 通过。

## 覆盖组关联

`writeback_queue.release`（kind: release_data/release/probe_ack/probe_ack_data，channel: 0/1，voluntary: yes/no）由 S-RESPONSE-KIND/S-CHANNEL/S-BEATS 在成功比较 C 首拍后采样；`writeback_queue.ack`（freed/pending）由 S-ACK-RELEASE/S-ACK-PROBE/S-SOURCE 在真实 C 完成与 ack 后采样；`writeback_queue.block`（same_block/other_block）由 S-BLOCK 在比较阻塞输出后采样。覆盖计数仅说明情况出现，不单独证明响应正确。

## 退出与残余

active 场景需在真实 DUT 上执行并逐项调用 `ut_check` 比较矩阵 planned 单元；任何真实 FAIL/ERROR 保留并归因，未确认规范项、未测场景和覆盖缺口保持 INCOMPLETE。S-BLOCK-LOWBITS、S-RESET、S-PERF 在取得独立规范前保持 deferred/gap，不计入通过范围；inferred 项的 owner 确认仍为残余。

```yaml
kind: verification
dut: WritebackQueue
behavior_matrix:
  - id: M-ACC-01
    scenario: S-ACCEPT
    checkpoint: CK-ACC-01
    outcome: "合法请求在握手沿被接受，响应字段与请求记录一致且未接受前无响应"
    status: planned
  - id: M-ACC-02
    scenario: S-CAPACITY
    checkpoint: CK-ACC-02
    outcome: "18 条目占满后第 19 个请求 req_ready=0"
    status: planned
  - id: M-ACC-03
    scenario: S-CAPACITY
    checkpoint: CK-ACC-02
    outcome: "同地址在途请求被阻塞，释放后 ready 恢复"
    status: planned
  - id: M-RSP-01
    scenario: S-RESPONSE-KIND
    checkpoint: CK-RSP-01
    outcome: "hasData=1 voluntary=1 响应为 ReleaseData opcode=7 且字段透传/size=6"
    status: planned
  - id: M-RSP-02
    scenario: S-RESPONSE-KIND
    checkpoint: CK-RSP-01
    outcome: "hasData=1 voluntary=0 响应为 ProbeAckData opcode=5 且字段透传/size=6"
    status: planned
  - id: M-RSP-03
    scenario: S-RESPONSE-KIND
    checkpoint: CK-RSP-01
    outcome: "hasData=0 voluntary=1 响应为 Release opcode=6 且字段透传/size=6"
    status: planned
  - id: M-RSP-04
    scenario: S-RESPONSE-KIND
    checkpoint: CK-RSP-01
    outcome: "hasData=0 voluntary=0 响应为 ProbeAck opcode=4 且字段透传/size=6"
    status: planned
  - id: M-CH-01
    scenario: S-CHANNEL
    checkpoint: CK-RSP-02
    outcome: "addr[6]=0 请求只在通道 0 产生响应"
    status: planned
  - id: M-CH-02
    scenario: S-CHANNEL
    checkpoint: CK-RSP-02
    outcome: "addr[6]=1 请求只在通道 1 产生响应"
    status: planned
  - id: M-BEAT-01
    scenario: S-BEATS
    checkpoint: CK-RSP-03
    outcome: "hasData=1 请求产生 2 个 256-bit beat"
    status: planned
  - id: M-BEAT-02
    scenario: S-BEATS
    checkpoint: CK-RSP-03
    outcome: "hasData=0 请求产生 1 个 beat 且 data=0"
    status: planned
  - id: M-DATA-01
    scenario: S-DATA-ORDER
    checkpoint: CK-RSP-04
    outcome: "两拍数据按低 256-bit 后高 256-bit 顺序输出"
    status: planned
  - id: M-ACK-REL-01
    scenario: S-ACK-RELEASE
    checkpoint: CK-LIF-01
    outcome: "Release/ReleaseData 在匹配 D ack 前保持占用并在 ack 后释放"
    status: planned
  - id: M-ACK-REL-02
    scenario: S-ACK-RELEASE
    checkpoint: CK-LIF-01
    outcome: "不匹配 source 的 D ack 不释放条目"
    status: planned
  - id: M-ACK-PROBE-01
    scenario: S-ACK-PROBE
    checkpoint: CK-LIF-01
    outcome: "ProbeAck/ProbeAckData 在最后 C 握手前保持占用，完成后解除"
    status: planned
  - id: M-BLK-01
    scenario: S-BLOCK
    checkpoint: CK-BLK-01
    outcome: "同块有效冲突输入阻塞，不同块或 valid=0 不阻塞"
    status: planned
  - id: M-BLK-02
    scenario: S-BLOCK
    checkpoint: CK-BLK-01
    outcome: "条目释放后同块 miss 阻塞解除"
    status: planned
  - id: M-BLK-03
    scenario: S-BLOCK-LOWBITS
    checkpoint: CK-BLK-02
    outcome: "低位不同的 conflict bits 的阻塞语义"
    status: gap
    reason: "合同按 addr[47:6] 同块而 RTL 按完整 48-bit 比较；缺 MainPipe producer 或设计 owner 对合法地址粒度的确认，确认前不判定通过或缺陷。"
  - id: M-BP-01
    scenario: S-BACKPRESSURE
    checkpoint: CK-BP-01
    outcome: "单拍事务 ready=0 期间 valid 与 payload 保持稳定"
    status: planned
  - id: M-BP-02
    scenario: S-BACKPRESSURE
    checkpoint: CK-BP-01
    outcome: "双 beat 事务拍前/拍间背压期间 payload 保持稳定且仅在握手沿推进"
    status: planned
  - id: M-ARB-01
    scenario: S-CONCURRENT
    checkpoint: CK-ARB-01
    outcome: "双通道独立并行且每个接受请求恰完成一次"
    status: planned
  - id: M-ARB-02
    scenario: S-CONCURRENT
    checkpoint: CK-ARB-01
    outcome: "多条目并发无丢失、重复或字段串扰"
    status: planned
  - id: M-SRC-01
    scenario: S-SOURCE
    checkpoint: CK-SRC-01
    outcome: "在途条目 source 唯一且多 beat 内稳定"
    status: planned
  - id: M-SRC-02
    scenario: S-SOURCE
    checkpoint: CK-SRC-01
    outcome: "匹配某 source 的 ack 只释放对应条目"
    status: planned
  - id: M-RST-01
    scenario: S-RESET
    checkpoint: CK-RST-01
    outcome: "有在途条目时复位的取消语义与生效沿"
    status: gap
    reason: "provided 合同未定义复位生效沿与在途取消终态；需设计负责人补充复位合同后补定向比较。"
  - id: M-PERF-01
    scenario: S-PERF
    checkpoint: CK-PERF-01
    outcome: "io_perf_0..4_value 的事件计数口径"
    status: gap
    reason: "provided 合同未定义 perf 事件语义；需上层 perf 合同后补充独立比较。"
scenarios:
  - id: S-ACCEPT
    requirement: WQ-ACC-01
    stimulus: "复位释放后，生产者在 io_req_* 提交合法请求并保持 valid 直到 io_req_ready；消费者独立控制 C ready 与 D ack。"
    expected: "在 io_req_valid&&io_req_ready 沿接受请求；响应 opcode/param/address/corrupt/size 与接受记录及合同一致；未接受前不产生对应响应。"
    oracle: "本次已接受请求历史 + functional-points WQ-FP-001/002"
    completion: "请求被接受、C 响应完成比较并通过匹配 ack 结清；有界窗口内无额外响应。"
    status: active
  - id: S-CAPACITY
    requirement: WQ-ACC-02
    stimulus: "C ready=0 时连续提交 19 个不同块地址合法请求；在有条目占用时另提交同地址请求，随后 ack 释放一个条目再提交。"
    expected: "最多接受 18 个条目；第 19 个与同地址请求在占用期间 io_req_ready=0；释放后 ready 恢复。"
    oracle: "接受计数与 WQ-ACC-02(inferred，待设计确认)"
    completion: "核对 ready 模式并释放全部已接受条目，确认无丢失/重复。"
    status: active
  - id: S-RESPONSE-KIND
    requirement: WQ-RSP-01
    stimulus: "对 (hasData,voluntary) 四种组合各提交合法请求，param 取非零合法值，corrupt/address 取值区分。"
    expected: "opcode=7/5/6/4 对应 {1'b1,voluntary,hasData}；param/address/corrupt 原样；size=6。"
    oracle: "functional-points WQ-FP-002 opcode 表与字段透传条款"
    completion: "四种响应首拍均比较完成，事务结清且无额外响应。"
    status: active
  - id: S-CHANNEL
    requirement: WQ-RSP-02
    stimulus: "分别提交 addr[6]=0 与 addr[6]=1 请求，两个 C 通道 ready 独立控制。"
    expected: "响应仅出现在 addr[6] 指定通道，另一通道不出现该请求；响应地址 bit6 与通道一致。"
    oracle: "functional-points WQ-FP-003"
    completion: "两笔在各自通道完成握手并结清，非选中通道无该事务响应。"
    status: active
  - id: S-BEATS
    requirement: WQ-RSP-03
    stimulus: "分别提交 hasData=1（ReleaseData/ProbeAckData）与 hasData=0（Release/ProbeAck）请求，允许 ready 背压。"
    expected: "hasData=1 恰 2 个 256-bit beat；hasData=0 恰 1 个 beat 且 data=0。"
    oracle: "functional-points WQ-FP-002"
    completion: "计数至 C 完成并比较每拍 data，随后结清条目。"
    status: active
  - id: S-DATA-ORDER
    requirement: WQ-RSP-04
    stimulus: "提交 hasData=1 且 512-bit data 低高半为不同非零 pattern 的请求。"
    expected: "第一拍 data[255:0]、第二拍 data[511:256]（TileLink 64B beat 顺序 inferred）。"
    oracle: "已接受请求 data + TileLink beat 顺序假设；inferred, 待协议文档确认"
    completion: "两个 beat 数据与请求两半按序比较完成并结清。"
    status: active
  - id: S-ACK-RELEASE
    requirement: WQ-LIF-01
    stimulus: "Release/ReleaseData C 完成后暂不 ack，检查占用；驱动不匹配 source 的 grant，再驱动匹配 source 的 grant。"
    expected: "C 完成到匹配 ack 前条目保持占用；不匹配 source 不释放；匹配 ack 后释放且阻塞解除、ready 可恢复。"
    oracle: "functional-points WQ-FP-004"
    completion: "逐拍确认 ack 前占用、错误 source 无副作用、匹配 ack 后释放并结清。"
    status: active
  - id: S-ACK-PROBE
    requirement: WQ-LIF-01
    stimulus: "ProbeAck/ProbeAckData 在 C 背压时检查占用，随后允许 C 握手完成。"
    expected: "按 TileLink 1.7.1 Probe 响应规则（inferred；provided WQ-FP-004 适用范围待设计 owner 确认），C 完成前占用、完成后释放，无 D ReleaseAck。"
    oracle: "TileLink specification 1.7.1 §§8.1,8.3,8.13（网址资料来源，inferred）；functional-points WQ-FP-004 的 Release 生命周期约束；Probe 范围待确认"
    completion: "逐拍核对 C 完成前占用与完成后解除阻塞，主动 Release 仍核对 ack 前保持/错误 source 不释放/匹配后释放；失败保留并记录。"
    status: active
  - id: S-BLOCK
    requirement: WQ-BLK-01
    stimulus: "条目占用期间对 4 路 conflict check 输入同块/不同块/valid=0；释放后再输入同块。"
    expected: "valid=1 且同块对应 io_block_miss_req_i=1；不同块或 valid=0 为 0；释放后为 0。"
    oracle: "functional-points WQ-FP-005（合法输入使用块对齐地址）"
    completion: "占用与释放两阶段均比较 4 路输出。"
    status: active
  - id: S-BLOCK-LOWBITS
    requirement: WQ-BLK-02
    stimulus: "条目占用期间输入高 42 位相同、低 6 位不同的 conflict check bits。"
    expected: "合同按 addr[47:6] 同块应阻塞；当前 RTL 完整 48-bit 比较预期不阻塞；语义待确认。"
    oracle: "WQ-FP-005 与当前 RTL 存在可能冲突，缺独立确认"
    completion: "取得设计 owner 或 MainPipe producer 合同后补定向比较；当前保持 deferred。"
    status: deferred
    reason: "合法地址粒度未确认：需确认 io_miss_req_conflict_check_*_bits 是否恒为块对齐及低位语义。"
  - id: S-BACKPRESSURE
    requirement: WQ-BP-01
    stimulus: "单拍与双 beat 事务中在首拍前、拍间、末拍前令 ready 保持低多拍。"
    expected: "valid&&!ready 时 valid 与全部 payload 逐拍保持一致；仅 valid&&ready 沿推进该 beat。"
    oracle: "ready/valid 协议假设（inferred，待 C 通道协议合同确认）"
    completion: "完成事务，确认无重复/丢拍/字段改变。"
    status: active
  - id: S-CONCURRENT
    requirement: WQ-ARB-01
    stimulus: "在两个通道分别背压下提交多个不同块地址请求，形成多条目并发后释放并记录全部 C 事务与 ack。"
    expected: "每个接受请求在 addr[6] 对应通道恰一次完整响应，无丢失、重复或字段串扰；双通道互不阻塞。"
    oracle: "已接受请求集合 + WQ-FP-001..004；多条目/优先级行为 inferred"
    completion: "全部已接受条目结清并与发出 C 事务逐身份对账。"
    status: active
  - id: S-SOURCE
    requirement: WQ-SRC-01
    stimulus: "同时占用多个条目，记录各 C source 与各拍；按其中一个 source 发 D ack 并检查其余条目。"
    expected: "在途 source 唯一且多 beat 稳定；匹配 source ack 只释放对应条目。"
    oracle: "WQ-SRC-01 inferred（source 编码 0x11..0x22 需设计确认）"
    completion: "逐 source 检查唯一性、ahead 释放隔离与最终结清。"
    status: active
  - id: S-RESET
    requirement: WQ-RST-01
    stimulus: "在有/无在途条目时施加复位，释放后提交新请求。"
    expected: "复位生效沿、在途取消终态与释放后行为待设计合同确认；当前不宣称通过。"
    oracle: "缺独立复位合同（WQ-RST-01 open）"
    completion: "取得复位合同后补定向实验与比较；当前保持 deferred。"
    status: deferred
    reason: "provided 合同未定义复位边沿与在途条目取消语义，需设计负责人提供复位合同。"
  - id: S-PERF
    requirement: WQ-PERF-01
    stimulus: "合法请求与占用变化驱动 DUT 运行。"
    expected: "perf 事件计数口径待上层 perf 合同确认。"
    oracle: "缺独立 perf 事件合同（WQ-PERF-01 open）"
    completion: "取得 perf 合同后补充独立比较；当前保持 deferred。"
    status: deferred
    reason: "provided 合同未定义 io_perf_0..4_value 的事件语义，需上层 perf 合同。"
```
