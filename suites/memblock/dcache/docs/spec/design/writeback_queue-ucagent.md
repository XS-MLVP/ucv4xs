
# WritebackQueue 设计规格

## 范围与版本

本次验证对象为香山固定基线 `public-9b0eeb0a5`（`xiangshan_commit=9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，DefaultConfig）的 `WritebackQueue` 顶层，使用 ucv4xs 提交 `e0673139cceded3643681e494429cb816cab0918` 锁定的发布 RTL。输入清单与 SHA-256 见 `WritebackQueue/inputs/provenance.json` 和 `WritebackQueue/inputs/README.md`。

本层实例为 DCache 上层写回队列：2 个 L2 通道（C 通道 `io_mem_release_0/1`，D 通道 `io_mem_grant_0/1`），18 个可见 release 条目（`WritebackEntry.sv` 与高位条目 `WritebackEntry_15.sv`），C 通道 256-bit 数据 beat、64B 行（size=6，ReleaseData/ProbeAckData 需要 2 beat）。端口列表以当前 RTL `WritebackQueue.sv` 顶层端口为准。

## 责任边界

本层负责：按 `io_req_valid && io_req_ready` 接受请求并保存 `param/voluntary/hasData/corrupt/addr/data`；在 C 通道发出对应 TileLink 响应（opcode 由 `{1'b1, voluntary, hasData}` 决定）；按 `addr[6]` 选择 0/1 号 L2 通道；维护条目占用与释放；以 source 关联 D 通道 `Grant` ack；对 4 路 miss 冲突检查按条目地址产生 `io_block_miss_req_0..3`。

本层不负责：上游 MainPipe 的 probe/release 仲裁与合法请求产生、L2 从端 D 通道 Grant 的产生、地址/权限字段的语义生成、DCache 顶层数据/标签阵列行为、性能事件上层统计含义。这些由上层或外部环境承接，在本工程只作为合法输入前提或在范围外列出。

## 资料模式与依据

资料模式为 `provided`。任务启动时已提供且内容未变化的资料作为独立来源：

- `docs/spec/design/functional-points-writeback-queue.md` 的 WQ-FP-001..005：请求受理、C 响应类型、通道选择、条目生命周期与 miss 阻塞合同。
- `WritebackQueue/inputs/README.md`、`WritebackQueue/inputs/provenance.json`：版本、基线与 RTL 身份。
- `docs/spec/verification/evidence/writeback-probe-20261024.md`：旧基线实测报告，仅作参考，不构成本轮硬件通过证据。

设计入口 `docs/spec/design/README.md` 说明这些合同来自历史基线与 RTL/Chisel 整理，尚未记录设计 owner 逐条签核。因此合同与协议/RTL 存在差异或缺少独立签核的条目（例如 ProbeAck/ProbeAckData 是否需要 D ReleaseAck、miss 阻塞地址比较粒度、固定优先级/多条目仲裁、复位语义）按 `inferred` 或 `open` 记录，不把本轮观察当作自动确认。

## 主要风险

1. 生命周期口径差异：provided 合同 WQ-FP-004 文字写“C 的所有 beat 完成后，等待 D 通道 ReleaseAck ... ack 后条目释放”，而 TileLink 1.7.1 §8.1/§8.3/§8.13 规定 ProbeAck/ProbeAckData 是 B Probe 的最终 C 响应、没有 D ReleaseAck；当前 RTL `WritebackEntry.sv:108-109` 对 `voluntary=1` 进入等待 Grant、对 `voluntary=0` 在 C 完成后返回空闲。Probe 生命周期按 TileLink 推断（inferred）验证，需设计 owner 核对本地 WQ-FP-004 是否只约束 Release 事务；确认前保留为待确认项。
2. 阻塞地址粒度：合同 WQ-FP-005 描述同块 `addr[47:6]` 阻塞，而端口与 RTL 比较使用完整 48-bit 相等。若生产者输入为块对齐地址则一致；需区分合法块对齐输入与低位变化输入，低位变化是否合法待确认。
3. 多条目并发：18 条目固定优先级仲裁、双通道独立、背靠背请求的数据保持、source 0x11..0x22 与 ack 匹配均缺少旧合同逐项约束，需设计定向用例。
4. 条目容量：占满 18 个条目后 `io_req_ready` 行为与同地址重复请求阻塞。
5. C 通道握手/背压：单 beat（Release/ProbeAck）与双 beat（ReleaseData/ProbeAckData）在 ready 间歇、beat 间空拍下的完成边界。

## 观察点精度与端口对照

对 RTL 写者/读者与实际导出端口三向核对：请求侧 48-bit 地址、3-bit param、voluntary/hasData/corrupt、512-bit data 均完整导出；C 侧每通道完整导出 opcode/param/size/source/address/256-bit data/corrupt；D 侧导出 ready 与 6-bit grant source；miss 冲突检查 4 路各 48-bit bits 与 valid，阻塞 4 路输出；性能输出 5 路 6-bit 但缺上层事件口径。未发现字段被裁剪或端口装不下消费者必需字段；C 的 512-bit 数据分两拍输出，需覆盖两拍完整性。性能输出语义作为 open 项保留，不将端口存在当作已验证。

| id | 字段/行为 | 导出观察 | 消费者需要 | 判断 | 关闭条件 |
|---|---|---|---|---|---|
| WQ-OBS-01 | 请求/C/D 字段与位宽 | 顶层端口完整 | 请求身份、响应字段与 ack source | 可观察 | 由 WQ-RSP/ACC/LIF 用例比较 |
| WQ-OBS-02 | 512-bit 数据分两拍 | 两拍各 256-bit | 64B 行数据完整 | 需两拍对账 | 由 WQ-RSP-04 与双 beat 用例比较 |
| WQ-OBS-03 | io_perf_0..4_value | 5x6-bit 输出 | 上层性能事件口径未知 | 未证明 | 取得 perf 合同前不计入功能通过 |

## 覆盖目标

按功能覆盖组 `writeback_queue.release`、`writeback_queue.ack`、`writeback_queue.block` 及设计功能组覆盖，覆盖全部 4 种 C 响应、双通道、voluntary 两种取值、ack 前后条目状态、阻塞匹配与不匹配。覆盖目标为在已有功能合同下尽量达到 100%；不为了绿色结果删除 bin、降低 goal 或扩大豁免。原生行/分支/toggle 覆盖用于缺口审阅：必验行为缺口保留为 `gap`，有依据的不适用项单独说明理由，不默认要求所有指标 100%。

## 退出条件

本任务区分两种交付：

- 流程完成：输入盘点、规格、环境、用例、真实原生 DUT 运行、覆盖审阅、缺陷记录与中文报告均按 ToffeeUT 阶段完成，所有实际结果与缺口如实保留。
- 硬件验收：全部 active 必测场景在真实 RTL 上执行并与独立预期比较；FAIL 若为真实 RTL 问题需保留并有可定位证据与归因，未确认的规范项、缺少证据的必验行为或未达标覆盖保持 INCOMPLETE，不宣称硬件通过。

退出前核对：构建回执与当前 RTL 指纹一致；全量运行回执记录版本、构建、seed、用例与覆盖计数；每个真实 FAIL/ERROR/XFAIL/UNCERTAIN 都有结果和归因；未测场景与残余缺口列明承接方与关闭条件；受验 RTL 未被修改。

## 来源复核记录

核对范围：`functional-points-writeback-queue.md` 的 WQ-FP-001..005 及覆盖组、`WritebackQueue-line-map.md` 的 6 个来源映射、`WritebackQueue.md` 中 7 个行为组/14 条 requirements/14 个 checkpoints 与真实 RTL 端口。

核对结果：WQ-FP-001 的受理、字段保存、按 addr[6] 选通道、保持至 C 完成与 D ack 分别由 WQ-ACC-01/ACC-02/RSP-02/LIF-01 覆盖；WQ-FP-002 的 opcode 映射、param/corrupt/address 透传、size=6 与两 beat 由 WQ-RSP-01/03/04 覆盖；WQ-FP-003 通道选择由 WQ-RSP-02 覆盖；WQ-FP-004 ack 生命周期由 WQ-LIF-01 覆盖；WQ-FP-005 miss 阻塞由 WQ-BLK-01 覆盖，低位粒度差异单列 WQ-BLK-02 open。未发现原文独立承诺缺对应 requirement/checkpoint。原文未给出的多条目固定优先级、source 0x11..0x22、beat 顺序、复位取消与 perf 事件口径按 inferred/open 单列，不按 RTL 自动确认。line-map 首次 Check 缺失 verification/README 第 14 行映射，已补为 IGNORE；复核时未发现其余遗漏或错链。

待确认项：WQ-LIF-01 中 ProbeAck/ProbeAckData 无 D ReleaseAck 的适用范围（provided WQ-FP-004 文字与 TileLink 1.7.1 解释不一致，需设计 owner 确认）、WQ-BLK-02（miss 冲突比较为完整 48-bit 还是 addr[47:6]）、WQ-RST-01（复位生效沿与在途取消）、WQ-PERF-01（perf 事件口径），以及 inferred 项的 owner 确认。

```yaml
kind: design
dut: WritebackQueue
behavior_groups:
  - id: FG-ACCEPT
    behavior: "请求受理、字段保存与 18 条目容量控制。"
    source: "docs/spec/design/functional-points-writeback-queue.md#WQ-FP-001; rtl/writeback_queue/WritebackQueue.sv#entries_0..entries_17"
    responsibility: "本层 WritebackQueue 接受合法请求并分配条目；请求产生与合法性由 MainPipe/上层承接，重复地址阻塞与容量细节待设计确认。"
    requirements: [WQ-ACC-01, WQ-ACC-02]
  - id: FG-RESPONSE
    behavior: "C 通道响应类型、字段透传、通道选择与单/双 beat 数据输出。"
    source: "docs/spec/design/functional-points-writeback-queue.md#WQ-FP-002; docs/spec/design/functional-points-writeback-queue.md#WQ-FP-003"
    responsibility: "本层生成 TileLink C 响应并路由到 addr[6] 选择的 L2 通道；L2 从端消费与 D 响应产生由外部环境承接。"
    requirements: [WQ-RSP-01, WQ-RSP-02, WQ-RSP-03, WQ-RSP-04]
  - id: FG-LIFECYCLE
    behavior: "条目在 C 完成与 D ack 之间的生命周期、释放与 ack source 匹配。"
    source: "docs/spec/design/functional-points-writeback-queue.md#WQ-FP-004"
    responsibility: "本层保持条目占用直到合同规定的 ack；D Grant 的产生与 channel/source 合法性由外部 L2 环境承接。"
    requirements: [WQ-LIF-01]
  - id: FG-CONCURRENCY
    behavior: "多条目/双通道并发服务、握手背压稳定性与 CDID source 身份。"
    source: "rtl/writeback_queue/WritebackQueue.sv#entries; rtl/writeback_queue/WritebackEntry.sv#196; docs/spec/design/functional-points-writeback-queue.md#WQ-FP-001..004"
    responsibility: "本层固定优先级仲裁与双通道独立发射；仲裁策略、source 编码与背压协议为 inferred，待设计确认。"
    requirements: [WQ-BP-01, WQ-ARB-01, WQ-SRC-01]
  - id: FG-BLOCK
    behavior: "对 4 路 miss 冲突检查按条目地址产生阻塞，释放后解除。"
    source: "docs/spec/design/functional-points-writeback-queue.md#WQ-FP-005"
    responsibility: "本层比较并提供 io_block_miss_req_0..3；上游 miss 请求的合法地址粒度与消费由 MainPipe/上层承接。"
    requirements: [WQ-BLK-01, WQ-BLK-02]
  - id: FG-RESET
    behavior: "复位期间与复位释放后的空闲/取消边界。"
    source: "pending-owner-confirmation; rtl/writeback_queue/WritebackQueue.sv#46-98"
    responsibility: "本层复位端口响应；在途取消与生效沿待设计负责人确认，当前不宣称已验证取消语义。"
    requirements: [WQ-RST-01]
  - id: FG-PERF
    behavior: "io_perf_0..4_value 性能事件输出。"
    source: "pending-owner-confirmation; rtl/writeback_queue/WritebackQueue.sv#752-809"
    responsibility: "本层输出端口存在；事件口径由上层 perf 合同定义，当前不计入功能通过依据。"
    requirements: [WQ-PERF-01]
requirements:
  - id: WQ-ACC-01
    statement: "在复位释放、存在空闲条目且输入地址不与在途条目冲突时 io_req_ready 为 1；io_req_valid && io_req_ready 的时钟沿接受 {param, voluntary, hasData, corrupt, addr, data}，并在条目内保持到该条目响应完成且对应 ack 返回。"
    precondition: "复位已释放；producer 在 valid 为高且 ready 为低时保持字段稳定；地址满足 64B 行对齐（合法输入假设，待 producer 合同确认低位）。"
    observation: "io_req_ready/io_req_valid 握手沿；随后 C 通道 payload 与 io_block_miss_req 输出。"
    timing: "接受后条目不立即产生 C valid（RTL 约 2 拍，合同未规定固定时延）；在 C 响应完成和 ack 之前保持占用。"
    source: "docs/spec/design/functional-points-writeback-queue.md#WQ-FP-001"
    basis: confirmed
  - id: WQ-ACC-02
    statement: "最多 18 个在途条目；所有条目占用时 io_req_ready 为 0。与在途条目完整地址相同的请求被阻塞（inferred 行为）。"
    precondition: "复位释放；条目逐次通过 req 握手占用且尚未 ack。"
    observation: "连续提交第 1..19 个不同地址请求时的 io_req_ready 与接受的 C 响应数量。"
    timing: "占用由请求握手开始，到对应条目 ack 后释放。"
    source: "rtl/writeback_queue/WritebackQueue.sv#entries_0..entries_17; docs/spec/design/functional-points-writeback-queue.md#WQ-FP-001"
    basis: inferred
    next_action: "向设计负责人确认 18 条目容量、同地址重复请求阻塞与仲裁优先级合同。"
  - id: WQ-RSP-01
    statement: "C 通道响应 opcode 由 {1'b1, voluntary, hasData} 决定：hasData=1,voluntary=1 为 7(ReleaseData)；hasData=1,voluntary=0 为 5(ProbeAckData)；hasData=0,voluntary=1 为 6(Release)；hasData=0,voluntary=0 为 4(ProbeAck)。param 作为权限字段原样输出，corrupt 与 address 原样透传，size 固定为 6。"
    precondition: "合法请求通过 req 握手接受；param 取任意合法值，不要求为 0。"
    observation: "被选 C 通道 valid && ready 握手沿的 opcode/param/size/address/corrupt/source。"
    timing: "每次 C 响应首拍即给出上述字段并在握手拍采样。"
    source: "docs/spec/design/functional-points-writeback-queue.md#WQ-FP-002"
    basis: confirmed
  - id: WQ-RSP-02
    statement: "C 响应只出现在由地址 bit6 选择的通道：addr[6]=0 走通道 0，addr[6]=1 走通道 1；另一通道不产生该请求的响应。"
    precondition: "合法请求接受；双通道 ready 可独立取值。"
    observation: "两通道 io_mem_release_*_valid 与握手沿的 address[6]。"
    timing: "条目有效期间响应的 valid 仅在被选通道为高。"
    source: "docs/spec/design/functional-points-writeback-queue.md#WQ-FP-003"
    basis: confirmed
  - id: WQ-RSP-03
    statement: "hasData=1 的 ReleaseData/ProbeAckData 需要 2 个 256-bit beat 组成 64B；hasData=0 的 Release/ProbeAck 仅 1 个 beat 且 data 为 0。"
    precondition: "hasData 与请求一致；C ready 可背压。"
    observation: "每个被选通道真实握手次数与每拍 data。"
    timing: "两拍按顺序在该条目的 C 事务中完成；期间不得被其他条目 beat 插队。"
    source: "docs/spec/design/functional-points-writeback-queue.md#WQ-FP-002"
    basis: confirmed
  - id: WQ-RSP-04
    statement: "ReleaseData/ProbeAckData 的 512-bit 请求数据按 TileLink 64B beat 顺序映射为两个 256-bit C beat（低 256 bit 先、高 256 bit 后，inferred）。"
    precondition: "hasData=1 且请求 data 两半可区分。"
    observation: "两个 C 握手拍的 data[255:0]。"
    timing: "第一个 beat 对应 data[255:0]，第二个对应 data[511:256]（inferred）。"
    source: "rtl/writeback_queue/WritebackEntry.sv#lines 198-199; docs/spec/verification/evidence/writeback-probe-20261024.md#2"
    basis: inferred
    next_action: "补充 TileLink beat 顺序的本地协议合同或设计确认。"
  - id: WQ-LIF-01
    statement: "主动 Release/ReleaseData 在 C 所有 beat 完成后保持占用直至匹配 D ReleaseAck，错误 source 不释放；非主动 ProbeAck/ProbeAckData 在最后一个 C beat 握手完成后释放条目，无 D ReleaseAck。"
    precondition: "合法请求及 C 响应；只有主动 Release 请求匹配的 D ReleaseAck。"
    observation: "C 最后握手拍后到 ack 之间的 io_req_ready、io_block_miss_req、后续请求接受与 io_mem_grant_*_ready；source 匹配与不匹配两种 ack。"
    timing: "保持条目至 C 完成；主动 Release 继续等待匹配 ack，非主动 ProbeAck 在 C 完成后解除占用。"
    source: "docs/spec/design/functional-points-writeback-queue.md#WQ-FP-004; TileLink 1.7.1 sections 8.1,8.3,8.13 https://sifive-china.oss-cn-zhangjiakou.aliyuncs.com/TileLink/TileLink-TileLink%20Spec%201.7.1.pdf"
    basis: inferred
    next_action: "请设计 owner 确认 provided WQ-FP-004 的“等待 D 通道 ReleaseAck”是否仅约束主动 Release；确认前 ProbeAck/ProbeAckData 按 TileLink 1.7.1 推断为 C 完成后释放并单列待确认。"
  - id: WQ-BLK-01
    statement: "条目占用期间，对 4 路 miss 冲突检查输入：io_miss_req_conflict_check_i_valid=1 且 bits 与该条目同块（地址高 42 位 addr[47:6]）时 io_block_miss_req_i=1；不同块或 valid=0 时为 0；条目释放后阻塞解除。"
    precondition: "合法 conflict check bits 按块对齐；目标条目已接受且未完成 ack。"
    observation: "4 路 valid/bits 输入与 io_block_miss_req_0..3 在各占用阶段的值。"
    timing: "组合输出；在条目占用期间生效，释放后撤销。"
    source: "docs/spec/design/functional-points-writeback-queue.md#WQ-FP-005"
    basis: confirmed
  - id: WQ-BLK-02
    statement: "当前 RTL/端口对 miss 冲突比较使用完整 48-bit bits==addr，而合同按 addr[47:6] 同块描述；低位非零输入是否合法及其应否阻塞尚未确认。"
    precondition: "conflict check bits 与条目地址高 42 位相同但低 6 位不同。"
    observation: "io_block_miss_req_i 与条目地址低位。"
    timing: "组合比较。"
    source: "docs/spec/design/functional-points-writeback-queue.md#WQ-FP-005; rtl/writeback_queue/WritebackQueue.sv#2074-2225"
    basis: open
    next_action: "向设计负责人或 MainPipe producer 源码确认 io_miss_req_conflict_check_*_bits 是否恒为块对齐地址；确认前仅用块对齐输入测试。"
  - id: WQ-BP-01
    statement: "C/D 通道握手遵循 ready/valid：valid 为高且 ready 为低时，valid 与 payload 保持稳定直至握手；双 beat 事务在首拍握手后继续以第二拍完成，ready 间歇不改变 payload。"
    precondition: "被选通道 ready 任意变化；无中间复位。"
    observation: "连续拍 C valid/payload 与 ready；双 beat 请求及单拍请求。"
    timing: "每个 beat 在 valid&&ready 沿推进；未握手拍保持。"
    source: "docs/spec/design/functional-points-writeback-queue.md#WQ-FP-002"
    basis: inferred
    next_action: "确认 TileLink C 通道 valid/payload 稳定性与背压合同。"
  - id: WQ-ARB-01
    statement: "双通道可独立并行服务：不同 addr[6] 的已接受请求各自在对应通道产生一次且仅一次响应；多条目场景下每个已接受请求的身份/payload 不丢失、不重复、不串扰。"
    precondition: "合法请求按条目容量接受；两个通道分别可独立背压。"
    observation: "两通道全部 C 握手事务与 ack 记录，按 source/地址/数据身份对账已接受请求。"
    timing: "以有限窗口等待全部已接受请求完成；单拍/双拍计数与条目释放一致。"
    source: "docs/spec/design/functional-points-writeback-queue.md#WQ-FP-001..004; rtl/writeback_queue/WritebackQueue.sv#entries"
    basis: inferred
    next_action: "设计负责人确认多条目并发服务与固定优先级/仲裁合同。"
  - id: WQ-SRC-01
    statement: "C 响应 source 为该条目分配的唯一 CDID（RTL 中 entries_0..17 为 0x11..0x22，低位为条目号），D ack 按该 source 关联。"
    precondition: "条目按 RTL 固定优先级分配。"
    observation: "C source 输出与 D grant source 输入。"
    timing: "每个事务的 source 在 C 响应各 beat 保持一致。"
    source: "rtl/writeback_queue/WritebackQueue.sv#1066-1756; rtl/writeback_queue/WritebackEntry.sv#196"
    basis: inferred
    next_action: "取得上层或 Chisel 合同确认 source 编码范围和 ack 关联规则。"
  - id: WQ-RST-01
    statement: "复位期间不发射 C 响应、不阻塞 miss，req_ready 在释放后恢复；在途条目在复位时的取消语义、复位生效沿（当前 RTL 为异步高有效）未在 provided 合同定义。"
    precondition: "复位时有或无在途条目。"
    observation: "reset 期间与释放后 C valid、req_ready、block_miss_req。"
    timing: "RTL 为 posedge reset 异步置位；合同待确认。"
    source: "rtl/writeback_queue/WritebackQueue.sv#46-98; rtl/writeback_queue/WritebackEntry.sv#96-119"
    basis: open
    next_action: "请设计负责人提供复位合同：生效沿、最短脉宽、在途条目取消与释放后行为。"
  - id: WQ-PERF-01
    statement: "io_perf_0..4_value 为 6-bit 输出；provided 合同未定义其事件口径（RTL 中 perf_0 为请求握手，perf_1..4 为占用数阈值区间）。"
    precondition: "任意合法运行。"
    observation: "io_perf_0..4_value。"
    timing: "与占用/握手时间关系未定。"
    source: "rtl/writeback_queue/WritebackQueue.sv#752-809,2226-2230"
    basis: open
    next_action: "如 perf 输出纳入验收，请提供上层 perf 事件合同；当前不将其作为功能通过依据。"
checkpoints:
  - id: CK-ACC-01
    requirement: WQ-ACC-01
    stimulus: "复位释放后通过 io_req_valid/io_req_ready 握手提交合法请求（覆盖双通道与不同字段值）。"
    observation: "握手沿采样请求字段与 io_req_ready；之后在 C 握手沿采样响应 payload。"
    comparison: "以接受时的请求字段为独立记录逐字段比较 C 响应；未接受（valid&&!ready）前不得产生对应 C 响应。"
    timing: "接受沿确定占用，C 响应在后续有效拍出现；不假定固定时延，以有限窗口等待。"
  - id: CK-ACC-02
    requirement: WQ-ACC-02
    stimulus: "连续提交 19 个不同块地址的合法请求；另在有条目占用时提交与在途条目相同地址的请求。"
    observation: "每次请求的 io_req_ready；每个已接受条目对应的 C 握手与 ack 后释放。"
    comparison: "独立计数已接受条目=18 且第 19 个 ready=0，直到 ack 释放条目后 ready 恢复；同地址请求在在途期间 ready=0。"
    timing: "容量阻塞在条目占用期间持续；释放后恢复。"
  - id: CK-RSP-01
    requirement: WQ-RSP-01
    stimulus: "对 (hasData,voluntary) 四种组合各提交合法请求，并令 param/corrupt/address 取非零/可区分的合法值。"
    observation: "被选 C 通道 valid&&ready 握手沿采样 opcode/param/size/source/address/corrupt。"
    comparison: "opcode 与 {1'b1,voluntary,hasData} 独立计算值一致；param/address/corrupt 与请求逐位一致；size==6。"
    timing: "首拍握手沿即比较响应字段。"
  - id: CK-RSP-02
    requirement: WQ-RSP-02
    stimulus: "分别提交 addr[6]=0 与 addr[6]=1 的合法请求，两个 C 通道 ready 独立控制。"
    observation: "两通道 valid/ready/address[6]。"
    comparison: "响应只出现在 addr[6] 指定的通道，另一通道不出现该事务响应；匹配通道地址 bit6 一致。"
    timing: "条目有效期间持续检查通道选择。"
  - id: CK-RSP-03
    requirement: WQ-RSP-03
    stimulus: "分别提交 hasData=1 与 hasData=0 的合法请求，允许 C ready 背压。"
    observation: "被选通道真实握手次数与该条目的各拍 data。"
    comparison: "hasData=1 恰为 2 个 beat；hasData=0 恰为 1 个 beat 且 data==0。"
    timing: "在有限窗口内按该条目事务顺序计数至完成。"
  - id: CK-RSP-04
    requirement: WQ-RSP-04
    stimulus: "提交 hasData=1 且 512-bit data 的两半可区分的请求（低高半不同且非零）。"
    observation: "两个 C 握手拍的 256-bit data。"
    comparison: "独立按推断的 TileLink beat 顺序核对第一拍 data[255:0]、第二拍 data[511:256]；该顺序为 inferred，确认前不作为 confirmed 结论。"
    timing: "首拍与第二拍按握手顺序比较。"
  - id: CK-LIF-01
    requirement: WQ-LIF-01
    stimulus: "主动 Release 完成 C 后驱动错误再正确 source 的 ReleaseAck；非主动 ProbeAck 在 C 背压时观察占用，最后 C 握手后检查释放。"
    observation: "C 完成后的 io_req_ready、io_block_miss_req 与后续请求接受；grant ready/valid 握手。"
    comparison: "主动 Release 在匹配 ack 前保持，错误 source 不释放；非主动 ProbeAck 最后一拍 C 握手前保持，完成后无需 D ack 即解除阻塞。"
    timing: "在 C 握手前后检查占用；主动 Release 继续检查至 D ack。"
  - id: CK-BLK-01
    requirement: WQ-BLK-01
    stimulus: "条目占用期间对 4 路 conflict check 分别输入同块、不同块与 valid=0；释放后再输入同块。"
    observation: "io_block_miss_req_0..3 与条目占用状态。"
    comparison: "valid=1 且同块时对应输出为 1，不同块或 valid=0 时为 0；释放后同块输入不再阻塞。"
    timing: "输入稳定后组合取值检查。"
  - id: CK-BLK-02
    requirement: WQ-BLK-02
    stimulus: "条目占用期间输入高 42 位相同、低 6 位不同的 conflict check bits。"
    observation: "io_block_miss_req_i。"
    comparison: "规范待确认：合同按同块应阻塞，当前 RTL 按完整 48-bit 比较预期不阻塞；确认前不将任一结果计为通过或已确认缺陷。"
    timing: "组合比较。"
  - id: CK-BP-01
    requirement: WQ-BP-01
    stimulus: "在单拍与双 beat 事务中令被选 C 通道 ready 间歇为低，覆盖首拍前、拍间与末拍前背压。"
    observation: "每个未握手拍的 valid 与全部 payload 字段。"
    comparison: "valid 为高且 ready 为低时 valid 与 payload 逐拍保持不变；仅在 valid&&ready 沿推进 beat。"
    timing: "逐拍比较至事务完成。"
  - id: CK-ARB-01
    requirement: WQ-ARB-01
    stimulus: "在两个通道分别背压下提交多个不同地址请求，形成多条目并发。"
    observation: "全部 C 握手事务与对应 ack，按 source/address/data 记录。"
    comparison: "对账已接受请求集合与发出的 C 事务：每个接受请求恰有一次完整响应，无丢失、重复或字段串扰；双通道互不阻塞对方响应。"
    timing: "以有界窗口等待全部已接受请求完成并核对。"
  - id: CK-SRC-01
    requirement: WQ-SRC-01
    stimulus: "多个条目同时在途并完成各自 C 响应与匹配 source ack。"
    observation: "各条目的 C source，D grant source 与释放结果。"
    comparison: "在途条目 source 唯一且单/双 beat 内稳定；匹配某 source 的 ack 只释放对应条目。source 编码为 inferred，需设计确认。"
    timing: "逐事务记录并在 ack 后核对条目占用。"
  - id: CK-RST-01
    requirement: WQ-RST-01
    stimulus: "分别在有/无在途条目时施加复位，之后释放并提交新请求。"
    observation: "reset 期间与释放后的 C valid、req_ready、block_miss_req 与新请求响应。"
    comparison: "复位期间响应/阻塞的期望及在途取消语义待设计合同确认；确认前只验证复位初始化不产生伪响应，不宣称在途取消通过。"
    timing: "复位生效沿与释放后时序待确认。"
  - id: CK-PERF-01
    requirement: WQ-PERF-01
    stimulus: "合法请求与占用变化。"
    observation: "io_perf_0..4_value。"
    comparison: "事件口径未有 provided 合同，暂不定义通过判据；取得 perf 合同后补充独立比较。"
    timing: "待合同确认。"
```
