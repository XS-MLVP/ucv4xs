
# NewLoadUnit 设计规格

## 范围与输入盘点

本工程是独立 Toffee UT 工程 `ut_project`，本次 DUT 为 `NewLoadUnit`，登记 testbench 为 `newloadunit`，`document_mode=derive`。阶段 1 完成输入准备和范围约定；本阶段（DUT 功能与端口理解）已补充行为分组、结构化要求和检查点，验证场景、环境实现与实际运行仍留给后续阶段，不在本阶段编写全量用例，也不声称已验证。

已执行 `UTProject(action="inspect")` 与 `UTProject(action="scaffold")`。输入盘点见 `ut_project/results/input_inventory.json`，其 `rtl` 字段记录本次提供的全部 `.sv`/`.scala` 输入 SHA-256，`compile_inputs` 记录 `NewLoadUnit/filelist.f` 的 9 个编译输入，`reference_sources` 记录两份 Scala 参考源，`interface_summary` 记录按端口组汇总的可驱动/可观察接口。工程入口为 `ut_project/workspace.json`、`ut_project/pytest.ini`、`ut_project/toffee.toml`，登记的 `conftest.py`、`env/__init__.py`、`tests` 尚未在本阶段实现；`runtime_options.ut_native_build_recipe` 与 `ut_dut_package` 当前为空，原生构建配方留待构建阶段按实际输入配置。

## DUT、真实层次与版本

本次 DUT 是真实生成的 `NewLoadUnit` 父块及其真实子模块组合，不是 Python 替身，也不包含跨模块联合 harness。依据 `NewLoadUnit/design__new-load-unit.md:5-19` 与 `NewLoadUnit/design__README.md:20-32`，真实层次为：

- `NewLoadUnit` 顶层：`s0`（`LoadUnitS0`）、`s1`（`LoadUnitS1`）、`s2`（`LoadUnitS2`）、`s3`（`LoadUnitS3`）、`s4`（`LoadUnitS4`）和 `dataPath`（`LoadUnitDataPath`）。
- `s0` 内部真实实例化 `Arbiter7_LoadStageIO RequestSources_arb`；`s1` 内部真实实例化 `MemTrigger loadTrigger`。
- 内部环回包括 `s1.unalignTail` 回到 S0 的 unalign 通道，以及 `s3.fastReplay` 回到 S0 的 fast 通道。

RTL 顶层模块头见 `NewLoadUnit/NewLoadUnit.sv:46`，模块名为 `NewLoadUnit`；生成器标记为 `CIRCT firtool-1.162.0-param`（`NewLoadUnit/NewLoadUnit.sv:1`）。实际提供的 `NewLoadUnit/NewLoadUnit.sv` 共 2863 行；而 `NewLoadUnit/design__new-load-unit.md:115` 引用的是 `soc-split/rtl/NewLoadUnit.sv`（4013 行），二者行数和路径不一致。提供文档中还存在多个基线标识：`NewLoadUnit/design__README.md:3,77` 提到 `public-a0c2a26cb` 与 `public-e716c7658`，`NewLoadUnit/verification__README.md:8,41-47,84-88` 提到 `public-9b0eeb0a5`、`public-a0c2a26cb` 及历史 `893e1580...`。生成 RTL 头本身不含提交号，也没有设计 owner 的逐项签核记录（`NewLoadUnit/design__README.md:3,66`）。因此当前实际 RTL 与哪一份行为合同一一对应仍是 **open** 项；不得用旧基线结果替代本轮结果，也不得按 RTL 静默改写要求。

## 参数与配置

- 生成的 `NewLoadUnit` SV 模块头没有 Verilog `parameter`/`localparam` 声明（`NewLoadUnit/NewLoadUnit.sv:46` 至端口表结束）。
- Scala 源定义为 `class NewLoadUnit(val param: ExeUnitParams)(implicit p: Parameters)`（`NewLoadUnit/NewLoadUnit.scala:2100`），并通过 `LoadUnitS0`…`LoadUnitS4`、`LoadUnitDataPath` 传递参数（`:2103-2108`）。具体 elaboration 配置未写入生成 SV 头；`NewLoadUnit/design__README.md:77` 描述的 `DefaultConfig`、单核、CHI E.b、OpenLLC、`--fpga-platform --reset-gen` 属于历史基线身份核对，不能自动视为当前 RTL 的已确认配置。
- 因此参数/配置当前按 **open** 处理，`next_action`：请提供方确认当前 `NewLoadUnit.sv` 的基线提交与 elaboration 配置，或提供与该 RTL 匹配的配置记录。

## 接口盘点与观察范围

对 `NewLoadUnit/NewLoadUnit.sv:46` 起的真实模块头解析得到 672 个顶层端口，其中 396 个输入（共 2584 bit）、276 个输出（共 2299 bit），包含 `clock` 与 `reset`。完整端口组计数和位宽汇总见 `ut_project/results/input_inventory.json` 的 `interface_summary`。

- 时钟/复位：`clock`、`reset` 为 1 bit 输入；RTL 的时序块使用 `always @(posedge clock or posedge reset)`（`NewLoadUnit/NewLoadUnit.sv:1151`），据此推断为高有效异步复位，但该复位合同仍无独立 owner 签核，后续应作为 inferred 要求核对。
- 可驱动输入通道主要包括：`io_redirect_*`、`io_specialMode`、`io_lqHeadPtr_*`、`io_ldin_*`、`io_lrqAllocIndex`、`io_replay_*`、`io_tlb_*` 响应、`io_tlbHint_*`、`io_pmp_*`、`io_dcache_*` 响应、`io_rrBankConflictFastReplay`、`io_sqForward_*`、`io_sbufferForward_*`、`io_uncacheForward_*`、`io_mshrForward_*`、`io_tldForward_*`、`io_uncacheBypass_*`、`io_staNukeQueryReq_*`、`io_staS2HeadNukeQueryReq_*`、`io_rarNukeQuery_*`、`io_rawNukeQuery_*`、`io_csrCtrl_*`、`io_csrTrigger_*`、`io_stdDataWrite_*`。
- 可观察输出通道主要包括：`io_ldin_ready`、`io_replay_ready`、`io_lrqAlloc_*`、`io_ldout_*`、`io_vldout_*`、`io_lqWrite_*`、`io_tlb_*` 请求、`io_dcache_*` 请求、`io_wakeup_*`、`io_vldS3WakeUp_*`、`io_cancel`、`io_rrBankConflictFastReplay`、`io_exceptionInfo_*`、各 forward 请求、`io_rarNukeQuery_*`、`io_rawNukeQuery_*`、`io_rollback_*`、`io_prefetchTrainHintS1/S2`、`io_prefetchTrain_*`、`io_swInstrPrefetch_*`、`io_perf_0..7_value`。
- 顶层可观察性仅来自实际导出的输出端口；内部状态、未导出字段和不可观察阶段必须保持未证明，不能用补零或读取 RTL 内部信号替代。

**输出数量冲突（open）**：`NewLoadUnit/design__new-load-unit.md:78` 称“父块 273 个输出全部被检查”，而当前实际 `NewLoadUnit.sv` 模块头有 276 个 `output` 端口。该差异尚未解释；在确认前不得把检查范围缩小为 273 个输出，也不得把 276 个输出全部已检查写成已验证。`next_action`：由提供方核对 273 与 276 的差异并确认是否所有 276 个输出都纳入检查。

## 责任边界

本 DUT 的责任是 `NewLoadUnit` 父块及其真实子模块组合的 load 流水线行为，包括输入接受与反压、S0 仲裁/地址与对齐处理/请求发出、S1 重定向取消/TLB 合并/异常/trigger/tail 注入/replay 判定、S2 forward 覆盖/NC-MMIO/异常与 cause/fast replay/RAR-RAW 查询、S3 head-tail 合并/写回/唤醒/LQ 写入/revoke/rollback/exceptionInfo、S4 组合直通、dataPath 字节合并与扩展/NaN boxing，以及跨级时序和环回关系。以上功能点来自 `NewLoadUnit/design__new-load-unit.md:57-111` 的验证侧摘要，当前作为候选行为依据（inferred），后续阶段再拆成 requirements、behavior_groups 与 checkpoints。

外部环境责任由协议代理提供，不作为这些子系统已验证的证据（`NewLoadUnit/design__new-load-unit.md:15-19`、`NewLoadUnit/design__README.md:7,59-62`）：

- LSQ 的 SQ/Sbuffer forward、DCache/Uncache、TLB/MMU、PMP、ROB 的 redirect/robHeadPtr、RAR/RAW 查询响应、`staNukeQuery`、CSR trigger 等由协议代理提供响应或激励；这些代理只负责协议交互，不证明对应子系统正确。
- 不包含 AtomicsUnit、跨模块/跨族联合 harness、LSU/MemBlock 顶层或整核集成验证。
- 外部生产者的合法编码、对齐、互斥、许可、年龄、撤销/不可撤回点等合法输入域尚未提供完整合同；缺少合同时，端口压力不能冒充生产可达性证明。

若某行为需要消费者合同、上层承接或未导出字段，应在后续验证规格中保留未证明项并写清承接方和关闭条件；不得静默补零、删除要求或把父块 PASS 当成子模块/外部子系统的验证信用。

## 时钟、复位与流水时序

- 时钟：顶层唯一时钟 `clock`（1 bit 输入），S0–S3、dataPath 与父级寄存器均在 `posedge clock` 更新；S4 为纯组合直通（`NewLoadUnit/LoadUnitS4.sv:1-60`，Scala `NewLoadUnit.scala:1908-1919`）。
- 复位：顶层 `reset`（1 bit 输入）在生成 RTL 中为高有效异步复位，只清零控制有效位（S0–S3 `pipeOutValid`、S1 两级 redirect 有效位、dataPath `s2Valid`/`isUnalignTail`/`s3Valid`、父级 `prefetchTrain` valid 寄存器）；数据寄存器不复位，valid=0 时其内容不构成有效输出（见 R-RST-01）。
- 握手/背压：仅 S0 有输入 ready（`io_ldin_ready`、`io_replay_ready`，内部 unalignTail/fastReplay ready）；所有 lane ready 都受 `io_dcache_req_ready` 门控；被反压 beat 不进入 S0 寄存器。S1–S3 无 ready，每拍前移，取消由 `redirect` 完成。
- 时序：`ldin` 在 t0 被 S0 接受；t0 同拍组合发出 TLB/DCache/forward 请求与 wakeup；t1 进 S1（TLB 响应在 S1 拍采样，tail 在 t1 注入回 S0）；t2 进 S2（forward/DCache 响应与数据合并）；t3 进 S3 并组合输出写回（`ldout`/`vldout`/`lqWrite`/`exceptionInfo`）。整体从 `ldin` 到写回为 3 个 clock 上升沿（见 R-RST-02、R-TAIL-01）。
- 复位期间在途 beat 的终态与在途取消语义没有独立 owner 签核，R-RST-01 保持 inferred 并列出 next_action。

## 接口方向、位宽与责任边界

实际端口面以 `NewLoadUnit/NewLoadUnit.sv:46-719` 模块头为准，与 `ut_project/results/input_inventory.json` 的 `interface_summary` 一致：共 672 端口，396 输入（2584 bit）、276 输出（2299 bit）。按功能通道汇总：

| 通道组 | 方向 | 端口数（入/出） | 位宽合计（入/出） | 本层责任与上下游 |
|---|---|---|---|---|
| `clock`/`reset` | 入 | 2/0 | 2/0 | 本层时序基线；外部提供自由时钟与复位 |
| 发射/重放/重定向（`io_ldin`、`io_replay`、`io_redirect`、`io_specialMode`、`io_lqHeadPtr`、`io_lrqAlloc`、`io_lrqAllocIndex`） | 双向 | 77/8 | 467/21 | 上游发射与重放提供合法事务；本层反压（`io_ldin_ready`、`io_replay_ready`）并发出 `io_lrqAlloc` |
| 写回/LQ/异常/回滚（`io_ldout`、`io_vldout`、`io_lqWrite`、`io_exceptionInfo`、`io_rollback`、`io_cancel`、`io_vldS3WakeUp`、`io_wakeup`） | 出 | 0/155 | 0/984 | S0 唤醒、S3 写回/LQ 写/异常/回滚；ROB、RF、LQ 消费者承接 |
| TLB/DCache/PMP（`io_tlb`、`io_tlbHint`、`io_pmp`、`io_dcache`） | 双向 | 32/28 | 388/416 | 请求由 S0/S1 发出；响应由 TLB/DCache 代理在 S1/S2 拍给出；代理不证明子系统 |
| Forward/bypass（`io_sqForward`、`io_sbufferForward`、`io_uncacheForward`、`io_mshrForward`、`io_tldForward`、`io_uncacheBypass`） | 双向 | 190/35 | 1046/491 | S0 请求 + S1 paddr/kill；S2 响应由 LSQ/Sbuffer/MSHR/TLD/uncache 代理提供 |
| Nuke 查询（`io_staNukeQueryReq`、`io_staS2HeadNukeQueryReq`、`io_rarNukeQuery`、`io_rawNukeQuery`） | 双向 | 42/27 | 340/170 | store nuke 查询由外部提供；S2 发 RAR/RAW 查询、S3 收响应并 revoke |
| 预取/性能（`io_prefetchTrainHintS1/S2`、`io_prefetchTrain`、`io_swInstrPrefetch`、`io_perf_0..7_value`） | 出 | 0/22 | 0/216 | 预取训练、软件预取与 8 个性能计数，父级延迟后输出 |
| CSR/配置（`io_csrCtrl`、`io_csrTrigger`、`io_stdDataWrite`、`io_rrBankConflictFastReplay`） | 双向 | 53/1 | 341/1 | CSR trigger/控制、标准数据写窗口、快速重放仲裁 |

- 上游/下游责任：S0 的输入接受与反压由本 DUT 负责；S1–S3 每拍消费无 ready；外部代理只提供协议响应，其子系统正确性不由本 DUT 证明（R-PORT-03）。
- 生成 RTL 顶层端口比 Scala `LoadUnitIO` 少 `prefetchReq`、`debugInfo`、`topDownInfo`、`perfRobHeadPtr`、`perfLqHeadPtr`、`perfLqFull`、`perfMdpAddr`、`sourceExecuteFailRobHead`；这些字段的行为在本端口面上未证明（R-PORT-02、R-OBS-01）。

## 合法输入域与前提

- 外部响应时序：TLB 响应须在 beat 位于 S1 的拍给出；DCache 与 forward（SQ/Sbuffer/uncache/MSHR/TLD/uncacheBypass）响应须在 beat 位于 S2 的拍给出；redirect 可在任意拍给出（R-PORT-03、R-TLB-01、R-FWD-01）。
- 协议约束：父级断言 `PopCount(tldForwardRespValids) <= 1`（`NewLoadUnit.scala:2131`，生成于 `NewLoadUnit.sv:1123-1126`），每拍至多一个 TLD forward 响应有效。
- 未提供完整 producer 合同：合法 `fuOpType`/`size`/`entrance`/`pftType` 编码、replay 的 `lqIdx` 年龄与撤销点、CSR trigger 四槽编码、PMP/uncache 许可等；在取得合同前端口压力只代表端口可达，不代表生产可达（R-PORT-03、R-S0-02、R-REPLAY-01、R-TRIG-01）。

## 观察精度与未证明缺口

| ID | 字段/行为 | 内部语义宽度/来源 | 实际导出端口 | 消费者需要/缺口 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-1 | 硬件预取请求 | Scala `prefetchReq: Flipped(DecoupledIO(new L1PrefetchReq))`（`NewLoadUnit.scala:59,2045`） | 生成 SV 顶层无该端口 | 需确认是否由 ldin `instrType[2]` 路径覆盖或被裁剪 | 未证明 | 提供方确认裁剪依据或补充带该端口的 RTL | 顶层/提供方 | 硬件预取请求注入不可驱动 |
| OBS-2 | 调试/自顶向下观察 | Scala `debugInfo: DebugLsInfoBundle`、`topDownInfo: LsTopdownInfo`（`NewLoadUnit.scala:2093-2094`） | 仅 `io_ldout_toRob_bits_debugInfo_isMMIO/isNCIO` | 需确认裁剪；调试/性能观察消费者需要 | 未证明 | 提供方确认裁剪依据或补充端口 | 顶层/提供方 | debugInfo/topDownInfo 不可观察 |
| OBS-3 | 性能/地址相关端口 | Scala `perfRobHeadPtr`/`perfLqHeadPtr`/`perfLqFull` 输入、`perfMdpAddr` 输出（`NewLoadUnit.scala:2061-2064`） | 生成 SV 顶层无 | 需确认裁剪 | 未证明 | 提供方确认 | 顶层/提供方 | 相关性能事件/地址不可观察或驱动 |
| OBS-4 | sourceExecuteFail | Scala `sourceExecuteFailRobHead: Output(LoadEntrance())`（`NewLoadUnit.scala:2096`） | 生成 SV 顶层无 | 需确认裁剪 | 未证明 | 提供方确认 | 顶层/MemBlock 聚合 | 不可观察 |
| OBS-5 | exceptionVec 宽度 | 内部 uop_exceptionVec 24 位；导出 ldout/vldout/lqWrite 仅 `{3,4,5,6,7,13,15,19,21,23}` 10 位 | 10 位子集 | 其余位是否有消费者未知 | 未证明 | 消费者合同确认未导出位无需本层输出 | ROB/LQ 消费者 | 未导出异常位无法检查 |
| OBS-6 | LQ cause 13 位 one-hot | `LoadUnitS3.sv:555-590` 仅产生 bit0..6、8..11；bit7/bit12 恒 0，端口存在 `cause_7/cause_12` | 13 位端口 | 需确认 7/12 语义与是否上游缺失 | 无驱动候选/未证明 | 消费者/提供方确认 cause 7/12 定义 | LQ 消费者 | cause 7/12 无法命中，不计已检查 |
| OBS-7 | V0 写回数据宽度 | 内部 VLEN=128；`io_vldout_toV0Rf_bits = s3ShiftData[63:0]`（`NewLoadUnit.sv:2823`），VecRf 为 128 位 | V0Rf 64 位 | 需确认 V0 仅需低 64 位 | 未证明 | 向量 RF/V0 消费者合同确认 | 向量 RF | 高 64 位写回不可见 |
| OBS-8 | vldS3WakeUp pdest 宽度 | `io_vldS3WakeUp_pdest = uop_pdest[6:0]`（`LoadUnitS3.sv:802`）7 位，`io_vldout_pdest` 8 位 | 7 位 | 需确认唤醒队列 preg 宽度 | 未证明 | 向量发射队列消费者合同 | 向量 IQ | pdest 高位裁剪 |
| OBS-9 | ldout 地址/数据字段 | `io_ldout_toRob` 无 vaddr/paddr/data；数据在 toIntRf/toFpRf，地址在 lqWrite/exceptionInfo | 无 | 需确认 ROB 消费者是否只读 robIdx/exception/trigger | 未证明 | ROB 消费者合同确认 | ROB | 若需要地址则不可观察 |
| OBS-10 | tlb_req pmp_addr 语义 | 父级 `io.tlb.req.bits.pmp_addr := s1.io_tlbPAddr`（`NewLoadUnit.scala:2159` TODO），导出 48 位 | 48 位 | 需确认 pmp_addr 是否等于 paddr | 未证明 | TLB/PMP 消费者合同 | TLB/MMU | 字段语义待确认 |
| OBS-11 | 输出数量 276 vs 273 | 实际模块头 276 输出；`design__new-load-unit.md:78` 称 273 个输出被检查 | 276 | 差异未解释 | open | 提供方逐组核对 | 提供方 | 不得把 276 全输出写成已验证，也不得缩为 273 |
| OBS-12 | LQ trigger 字段 | `io_lqWrite_*` 无 trigger 端口；S3 trigger 仅输出到 ldout/vldout_toRob_bits_trigger | 无 | 需确认 LQ 消费者是否需要 trigger | 未证明 | LQ 消费者合同确认不需要或补充导出端口 | LQ 消费者/提供方 | lqWrite 的 trigger 不可观察，C-TRIG-01 仅观察 ldout/vldout trigger 与 exceptionVec_3 |
| OBS-13 | 内部中间量 | align/unalignHead/pbmt/tlbAccessResult/troubleMaker/shouldFastReplay/pipeOutValid 仅在子模块内部 | 无顶层端口 | 检查点只能经导出后果观察 | 未证明 | 提供方确认无需直接观察或增加观察路径 | 本层/验证 | 相关检查点不得声称直接采样内部信号，只记录导出后果的 reached |

## 行为分组与要求摘要

结构化要求、行为分组与检查点见本文件末尾 `kind: design` YAML 块（`behavior_groups`、`requirements`、`checkpoints`）。全部要求的 `basis` 为 `inferred` 或 `open`（无独立 owner 签核资料，按 derive 模式不冒充 confirmed），每条均带 `next_action`。分组摘要：

| 行为组 | 语义 | 关联要求 |
|---|---|---|
| G-RST | 时钟、复位与流水推进基线 | R-RST-01, R-RST-02 |
| G-PORT | 接口面、源码-端口差异、责任边界与合法输入域 | R-PORT-01, R-PORT-02, R-PORT-03 |
| G-S0 | S0 仲裁、接受/反压、地址/对齐、请求发射与唤醒 | R-S0-01, R-S0-02, R-S0-03 |
| G-WB | 端到端写回、数据通路合并/移位/扩展与 DCache 错误/ECC replay | R-WB-01, R-WB-02, R-WB-03 |
| G-TAIL | 未对齐 head/tail 环回与合并 | R-TAIL-01 |
| G-REPLAY | replay 通道选择、specialModeReplay 与 fast replay 反馈 | R-REPLAY-01, R-REPLAY-02, R-REPLAY-03 |
| G-KILL | redirect 取消 | R-KILL-01 |
| G-TLB | TLB 响应、miss/fault/noQuery 与 tlbHint | R-TLB-01 |
| G-FWD | forward 覆盖、NC/MMIO、异常与 cause | R-FWD-01, R-UNCACHE-01 |
| G-VEC | 向量写回与 V0 写 | R-VEC-01 |
| G-TRIG | trigger 匹配与 bp | R-TRIG-01 |
| G-NUKE | StoreUnit nuke 查询匹配、RAR/RAW 查询、revoke 与 rollback | R-NUKE-01, R-NUKE-02 |
| G-PERF | 预取训练、软件预取分类、预取写回抑制与性能计数 | R-PERF-01, R-PREFETCH-01 |
| G-OBS | 观察精度与未证明缺口 | R-OBS-01 |

**来源条目归属与未分类项**：所有已提供来源的功能条目均归入上述行为族，不使用“其他”兜底。`design__new-load-unit.md` §1→G-PORT，§2→G-RST，§3→G-WB/G-TLB/G-TAIL/G-REPLAY，§4→G-S0/G-TAIL/G-KILL/G-TLB/G-FWD/G-NUKE，§5→G-S0/G-KILL/G-TAIL/G-REPLAY/G-PERF，§6→G-S0/G-WB/G-VEC/G-KILL/G-NUKE/G-PERF，§7 NLU-E2E..NLU-REG→G-RST/G-WB/G-TAIL/G-REPLAY/G-KILL/G-TLB/G-FWD/G-UNCACHE/G-VEC/G-TRIG/G-NUKE/G-PERF；§8 引用的 `soc-split/rtl/NewLoadUnit.sv`、子合同与 gaps 未提供，明确留项 open（G-OBS/R3）。`design__README.md` §1–§5 与映射表→G-PORT/G-OBS；`verification__README.md` §1–§5 与 7 个历史问题→G-PORT/G-OBS/G-PERF/G-NUKE，历史结果不构成当前证据。未分类来源留项：缺失的 load-s0..s4/load-datapath/load-arbiter/load-trigger 合同与 `manifest/*`、旧工程 `testbenches/new_load_unit/` 未随工作区提供，保持 open，不能当作已覆盖或已排除。

本阶段只完成功能与端口理解，未运行 DUT、未实现用例、未验证；场景与完成义务由后续验证规格阶段维护。

## 设计依据与依据等级

当前输入资料均为启动时提供的工作区文件；本文件自身不是独立依据，也不能用本轮自写文档制造 `confirmed`。

| 来源 | 能支持的内容 | 当前依据状态 |
|---|---|---|
| `NewLoadUnit/design__new-load-unit.md` | 模块边界、真实层次、时序摘要、输出分组、12 个语义功能点 | 验证侧摘要，非设计 owner 签核；行为要求按 inferred，版本匹配 open |
| `NewLoadUnit/design__README.md` | 工程范围、真实层次、合同索引、已知问题与确认状态 | 文件/层次事实可直接核对；行为合同与基线映射仍需 owner 确认，按 inferred/open |
| `NewLoadUnit/verification__README.md` | 历史范围、当前问题、完成条件、外部代理边界 | 范围/完成条件可核对；历史结果不构成当前基线证据 |
| `NewLoadUnit/filelist.f` 与 9 个 SV 文件 | 实际编译输入、顶层模块名、端口方向/位宽、子模块实例化 | RTL 形状与结构为实际输入；行为正确性不能由 RTL 自证，按 inferred |
| `NewLoadUnit/NewLoadUnit.scala`、`NewLoadUnit/MemBlock.scala` | Chisel 源定义与实例化位置参考 | 参考来源，不作为独立 oracle；行为按 inferred |

**缺失资料（open）**：`NewLoadUnit/design__new-load-unit.md:57-67` 引用的 `load-s0.md`、`load-s1.md`、`load-s2.md`、`load-s3.md`、`load-s4.md`、`load-datapath.md`、`load-arbiter.md`，以及 `gaps/load_*.json`、`manifest/baseline.json`、`manifest/toolchain.json` 和旧工程 `testbenches/new_load_unit/` 实现均未随本次工作区提供。没有这些合同与设计 owner 签核时，关键 expected（特别是 TLB/DCache/forward 响应、redirect kill、tail 合并、replay/fastReplay、nuke/rollback、trigger、异常优先级与性能计数延迟）无法独立确认，必须在后续保持 inferred/open 并列出 `next_action`，或由用户提供资料后重启确认。

## 主要风险与未决项

| 编号 | 风险或未决项 | 影响 | 证据 | 下一动作 |
|---|---|---|---|---|
| R1 | 基线/版本不一致 | 行为合同可能对应当前 RTL 的旧版本，产生错误 expected | 实际 RTL 2863 行 vs 设计摘要 4013 行；文档出现多个 baseline 标识 | 请提供方确认权威基线、提交号和 elaboration 配置 |
| R2 | 输出数量 276 vs 273 | 可能漏检 3 个输出或误称全输出已检查 | `NewLoadUnit.sv` 模块头实际 276 个输出；`design__new-load-unit.md:78` 称 273 | 逐组核对差异并确认检查范围 |
| R3 | 缺少子合同与设计 owner 签核 | 关键 expected 无法独立确定，模型可能只能从 RTL 推断 | 设计摘要引用的子合同/gaps/manifest 未提供；`design__README.md:66` 明示无 owner 逐项签核 | 请求缺失合同/签核；无资料部分保留 inferred/open 并记录 next_action |
| R4 | 外部协议合法域不完整 | 随机端口压力可能包含非法输入，不能作为功能反例或生产可达证明 | `design__README.md:59-62`、`verification__README.md:84-88` | 追到 producer 合同或明确限制合法域，并把端口压力与生产可达分开 |
| R5 | 同源 oracle 风险 | 从 RTL 抄预期会掩盖设计错误，产生假 PASS | 当前仅有 RTL 与验证侧摘要，无独立行为模型 | 后续模型使用独立合同/ISA/微架构语义，并做错误算法负对照与成对控制 |
| R6 | 复杂时序、环回与取消边界 | 3 拍延迟、tail 环回、fast replay、redirect kill、nuke/trigger 等组合容易漏场景 | `design__new-load-unit.md:21-55,69-94` | 后续按行为族建立等价类和检查点，定向边界与可复现随机结合 |
| R7 | 原生构建配方尚未登记 | 后续无法直接复用已构建 DUT 包，需按真实输入配置 | `runtime_config.json` 中 `ut_native_build_recipe=null`、`ut_dut_package=null` | 构建阶段用真实 9 个 SV 文件与 top `NewLoadUnit` 配置；不绕过 `BuildToffeeDUT` |
| R8 | 历史问题未在当前基线复验 | 旧 PASS/FAIL 与当前 RTL 混用会造成错误结论 | `verification__README.md:45-47,108-116` 列出 7 个历史根因且当前基线为 unverified | 当前基线重新构建、运行、归因；真实 FAIL 保留并报告 |
| R9 | 覆盖目标与观察不足 | 以 bin 命中或历史覆盖率替代 reached/checked 会虚报 | `verification__README.md:101-106` 指出 100% 声明式 bin 不等于独立检查；`ut_line_coverage=true` | 后续建立可追溯功能覆盖与原生行/branch/toggle 审阅，逐零归因 |

## 覆盖目标

本任务的覆盖目标按“真实执行 + 独立判据 + 可追溯证据”定义，不默认要求所有原生指标 100%，也不通过删除 bin、降低 goal、缩小交叉或扩大排除取得绿色：

- 功能正确性：验证规格中每个 active 场景/检查点都必须在真实原生 `NewLoadUnit` 上执行，使用独立 expected 和明确 completion 义务；场景标签和 bin 命中本身不构成 PASS。声明式功能覆盖的 active bin 应被实际执行且经过比较的事务采样；未命中项必须区分缺要求、缺用例、缺观察或有依据的不适用。
- 原生覆盖：收集当前签名完整运行的 line/branch/toggle 计数；逐零项按 `guide_doc/ut_coverage.md` 审阅并给出独立依据或 gap。line coverage 使用配置的默认门槛，不以本轮文档声明降低；若未达门槛或仍有关键 gap，报告 INCOMPLETE 并写清补例/阻塞。
- 结构完整性：所有实际导出的顶层输出（当前盘点为 276 个，待确认 273/276 差异）和所有活跃输入通道都要有责任归属或明确未证明说明；不得把外部代理或子模块当作已由父块 PASS 证明。
- 本阶段状态：已完成输入盘点、范围约定和 DUT 功能/端口理解（行为分组、要求与检查点已写入结构化块）；覆盖目标仍为后续实现目标，未执行、未采样、未验证。

## 退出约定

本阶段退出条件：输入盘点可核对、设计范围/责任/风险/覆盖目标/退出约定已记录、后续阶段的规格与实现不被本阶段提前代替；通过当前阶段 Check、记录阶段日志后提交。

交付与硬件验收区分如下：

1. **允许的报告交付（本任务最低交付形态）**：按用户指令 “Build the Toffee unit test environment for DUT NewLoadUnit, run simulation, and verify functional correctness and coverage. Report verified outcomes and limitations.”，允许在完成当前阶段门槛后交付包含真实环境构建、运行记录、通过/失败用例数量、未测范围、覆盖数字、未决项和残余限制的报告。报告必须明确区分 PASS、FAIL、INCOMPLETE/UNPROVEN，保留原始失败证据，不把工作流完成、残余登记或 bin 命中写成硬件通过。
2. **硬件通过（完整功能验收）**：只有在所有必验要求具有独立依据并被实际检查、所有 active 场景通过（或真实 RTL FAIL 已按证据归因并保留）、功能覆盖与原生覆盖目标满足且无未分类必验 gap、当前基线的构建/运行原件有效时，才可宣称 NewLoadUnit 硬件功能通过。仅完成报告交付或登记残余不等于达到此条件。
3. 当前资料不足以确认完整硬件通过条件（缺少权威基线、子合同/owner 签核、输出数量冲突和外部合法域）；这些项保持 open，不妨碍有依据的输入盘点、候选规格和后续环境/运行工作，但最终结论必须披露限制。若用户要求“必须硬件全部通过”而非“报告已验证结果与限制”，请先确认并补齐上述资料。

## 待用户/提供方确认事项

以下为关键 open 项；在取得确认前，不编造权威资料、不把 RTL 推断写成 confirmed：

| 确认项 | 当前缺口 | 影响 | next_action |
|---|---|---|---|
| 权威基线与参数配置 | 实际 RTL 与设计摘要路径/行数/多个 baseline 标识不一致；无 elaboration 配置记录 | 决定行为合同、构建和期望是否对应当前 RTL | 提供方确认当前 RTL 的提交号、配置和匹配合同 |
| 子合同与独立 expected | `load-s0.md`…`load-datapath.md`、`load-arbiter.md`、gaps/manifest 未提供；无 owner 签核 | 关键 expected 无法独立确认，只能保持 inferred/open | 提供本地独立资料并重启确认；无资料部分继续以 inferred 记录 next_action |
| 输出检查范围 | 实际 276 个输出 vs 文档 273 个输出 | 可能漏检或错误宣称全输出检查 | 核对差异并明确是否全部 276 个输出纳入检查 |
| 外部协议合法域 | LSQ/DCache/TLB/PMP/ROB/CSR 等代理合同未提供 | 非法激励可能污染结论，端口压力不能证明生产可达 | 提供 producer/consumer 合同或确认受限合法域及排除范围 |
| 验收模式与覆盖门槛 | 未明确是仅报告限制还是要求完整硬件通过；line/branch/toggle 具体目标沿用默认配置 | 决定最终报告结论和是否阻塞硬件通过 | 用户确认验收模式和任何额外覆盖目标；否则按默认门槛并报告实际缺口 |

## 规格复核记录（3.4.2）

- 核对范围：三份来源文档 `NewLoadUnit/design__new-load-unit.md`、`design__README.md`、`verification__README.md` 的逐行映射（`ut_project/docs/spec/verification/NewLoadUnit-line-map.md`），以及全部 behavior_groups、requirements、checkpoints 与来源含义的一致性。
- 实际修正：补齐 R-WB-03、R-REPLAY-03、R-NUKE-02、R-PREFETCH-01 及对应 C-WB-03、C-REPLAY-03、C-NUKE-02、C-PREFETCH-01；修正 R-RST-02 相位冲突（保留 t2 表值与 3 拍注记两侧，basis=open）、R-S0-01 replayIsLoPrio、R-S0-03 wakeup/请求字段、R-WB-01 shouldWakeup/shouldWriteback/io_cancel、R-REPLAY-01 entrance 重写、R-TLB-01 tlbHint/地址选择、R-TRIG-01 lqWrite 无 trigger 等；检查点 observation 仅保留实际导出端口，内部量登记 OBS-13。
- 未确认项：权威基线/elaboration 配置、276 vs 273 输出数量、缺失 load-* 子合同与 owner 签核、外部 producer 合法域、软件预取写回历史 FAIL（verification__README.md:86-88）、性能计数器事件定义及 OBS-1..13 关闭条件。以上均保持 open/inferred，不计 PASS；历史 FAIL 未在当前基线复验。

```yaml
kind: design
dut: NewLoadUnit
behavior_groups:
- id: G-RST
  behavior: 时钟、复位与流水推进基线（S0–S4、dataPath、父级寄存器）
  source: NewLoadUnit/LoadUnitS0.sv; NewLoadUnit/LoadUnitS1.sv; NewLoadUnit/LoadUnitS2.sv; NewLoadUnit/LoadUnitS3.sv; NewLoadUnit/LoadUnitDataPath.sv;
    NewLoadUnit/NewLoadUnit.sv; NewLoadUnit/design__new-load-unit.md#2-流水与时序实测
  responsibility: 本层 NewLoadUnit 父块及真实子模块；外部协议代理不承担时序基线证明
  requirements:
  - R-RST-01
  - R-RST-02
- id: G-PORT
  behavior: 顶层接口面、方向/位宽、源码-端口差异、责任边界与合法输入域
  source: NewLoadUnit/NewLoadUnit.sv; NewLoadUnit/NewLoadUnit.scala; NewLoadUnit/design__new-load-unit.md; NewLoadUnit/design__README.md;
    NewLoadUnit/verification__README.md
  responsibility: 本层 NewLoadUnit 与外部 producer/consumer 边界；外部 LSQ/DCache/TLB/PMP/ROB/CSR 子系统不在本 DUT 证明范围
  requirements:
  - R-PORT-01
  - R-PORT-02
  - R-PORT-03
- id: G-S0
  behavior: S0 五 lane 固定优先级仲裁、ldin 接受与反压、地址/掩码/对齐分类、请求发射与标量唤醒
  source: NewLoadUnit/LoadUnitS0.sv; NewLoadUnit/Arbiter7_LoadStageIO.sv; NewLoadUnit/design__new-load-unit.md#4-各阶段职责
  responsibility: 本层 LoadUnitS0 与真实子模块 Arbiter7_LoadStageIO；请求消费者（TLB/DCache/LSQ）仅提供响应
  requirements:
  - R-S0-01
  - R-S0-02
  - R-S0-03
- id: G-WB
  behavior: 端到端 3 拍写回、写回类型选择、LoadUnitDataPath 逐字节合并/移位/扩展与 S3 DCache 错误/ECC replay 处理
  source: NewLoadUnit/LoadUnitS3.sv; NewLoadUnit/LoadUnitS4.sv; NewLoadUnit/LoadUnitDataPath.sv; NewLoadUnit/NewLoadUnit.sv;
    NewLoadUnit/design__new-load-unit.md#2-流水与时序实测
  responsibility: 本层 S3/S4/dataPath 与父级数据接线；后端 ROB/RF/LQ 消费者承接写回语义
  requirements:
  - R-WB-01
  - R-WB-02
  - R-WB-03
- id: G-TAIL
  behavior: 跨 16B 未对齐 head 的 tail 注入、环回、S3 合并写回与数据拼接
  source: NewLoadUnit/LoadUnitS1.sv; NewLoadUnit/LoadUnitS3.sv; NewLoadUnit/LoadUnitS4.sv; NewLoadUnit/design__new-load-unit.md#3-跨级数据通路
  responsibility: 本层 S1/S3/S4 与 S0 unalignTail lane；无上层承接
  requirements:
  - R-TAIL-01
- id: G-REPLAY
  behavior: 高/低优先级 replay 通道选择、更年轻 replay 丢弃、specialModeReplay 与 fast replay 反馈及 LQ 抑制
  source: NewLoadUnit/LoadUnitS0.sv; NewLoadUnit/LoadUnitS1.sv; NewLoadUnit/LoadUnitS2.sv; NewLoadUnit/LoadUnitS3.sv; NewLoadUnit/design__new-load-unit.md#5-手摇与取消
  responsibility: 本层 S0/S1/S2/S3 及 rrBankConflictFastReplay 接口；replay producer 负责合法 entrance/身份
  requirements:
  - R-REPLAY-01
  - R-REPLAY-02
  - R-REPLAY-03
- id: G-KILL
  behavior: redirect 对 S1/S2/S3 在途 beat 的取消及 dcache/tlb/forward kill 输出
  source: NewLoadUnit/LoadUnitS1.sv; NewLoadUnit/LoadUnitS2.sv; NewLoadUnit/LoadUnitS3.sv; NewLoadUnit/design__new-load-unit.md#5-手摇与取消
  responsibility: 本层 S1/S2/S3 取消逻辑；ROB 负责合法 redirect 身份
  requirements:
  - R-KILL-01
- id: G-TLB
  behavior: TLB 响应在 S1 拍的采样、miss/fault/noQuery 结果、地址输出与 tlbHint 传播
  source: NewLoadUnit/LoadUnitS1.sv; NewLoadUnit/LoadUnitS2.sv; NewLoadUnit/LoadUnitS3.sv; NewLoadUnit/design__new-load-unit.md#3-跨级数据通路
  responsibility: 本层 S1/S2 TLB 合并；TLB/MMU 子系统只提供协议响应
  requirements:
  - R-TLB-01
- id: G-FWD
  behavior: S2 forward 覆盖、NC/MMIO 分类、异常重算与 cause 0..11 编码
  source: NewLoadUnit/LoadUnitS2.sv; NewLoadUnit/LoadUnitS3.sv; NewLoadUnit/LoadUnitDataPath.sv; NewLoadUnit/design__new-load-unit.md#4-各阶段职责
  responsibility: 本层 S2/S3/dataPath；SQ/Sbuffer/MSHR/TLD/DCache 代理提供合法响应
  requirements:
  - R-FWD-01
  - R-UNCACHE-01
- id: G-VEC
  behavior: 向量 load 的 vldout/v0 写回、128 位数据与 vldS3WakeUp
  source: NewLoadUnit/LoadUnitS3.sv; NewLoadUnit/NewLoadUnit.sv
  responsibility: 本层 S3/dataPath；向量 RF/V0 消费者承接写回
  requirements:
  - R-VEC-01
- id: G-TRIG
  behavior: MemTrigger 四槽匹配、triggerAction 传播与 bp 异常
  source: NewLoadUnit/LoadUnitS1.sv; NewLoadUnit/MemTrigger.sv; NewLoadUnit/LoadUnitS3.sv
  responsibility: 本层 S1 与真实子模块 MemTrigger；CSR trigger 配置由外部提供
  requirements:
  - R-TRIG-01
- id: G-NUKE
  behavior: StoreUnit nuke 查询匹配（cause_11/fastReplayNukeFirst）、RAR/RAW nuke 查询请求、响应、revoke 与 rollback
  source: NewLoadUnit/LoadUnitS1.sv; NewLoadUnit/LoadUnitS2.sv; NewLoadUnit/LoadUnitS3.sv; NewLoadUnit/design__new-load-unit.md#1-模块边界;
    NewLoadUnit/design__new-load-unit.md#6-输出合同
  responsibility: 本层 S1/S2/S3 查询/匹配/撤销逻辑；StoreUnit 与 RAR/RAW 查询响应由外部提供
  requirements:
  - R-NUKE-01
  - R-NUKE-02
- id: G-PERF
  behavior: 预取训练、软件预取分类、预取写回抑制与 8 个性能计数器延迟输出
  source: NewLoadUnit/LoadUnitS1.sv; NewLoadUnit/LoadUnitS2.sv; NewLoadUnit/NewLoadUnit.sv; NewLoadUnit/design__new-load-unit.md#5-手摇与取消;
    NewLoadUnit/design__new-load-unit.md#6-输出合同
  responsibility: 本层 S1/S2 与父级寄存器；计数器定义与阈值未提供，软件预取写回语义未确认
  requirements:
  - R-PERF-01
  - R-PREFETCH-01
- id: G-OBS
  behavior: 观察精度对账与未证明缺口（源码-端口差异、宽度裁剪、常量字段、未导出字段、输出数量冲突）
  source: NewLoadUnit/NewLoadUnit.sv; NewLoadUnit/NewLoadUnit.scala; NewLoadUnit/LoadUnitS3.sv; NewLoadUnit/design__new-load-unit.md#6-输出合同
  responsibility: 本层观察面限制；缺口关闭需提供方/消费者合同，不由端口现状关闭
  requirements:
  - R-OBS-01
requirements:
- id: R-RST-01
  statement: clock 上升沿推进；高有效异步 reset 清零 S0–S3 的 pipeOutValid、S1 的 redirectNext_valid_last_REG/redirectNextNext_valid_last_REG、dataPath
    的 s2Valid/isUnalignTail/s3Valid 以及父级 prefetchTrain_valid_last_REG；pipeOutBits_*、s3Data、prefetchTrain_bits_r_* 与 perf 寄存器不复位，valid=0
    时其字段值不作为有效输出。
  precondition: clock 自由运行；reset 可在任意拍高有效异步置位；复位期间只要求上述有效位清零，不要求字段稳定。
  observation: 实际导出控制输出 io_ldin_ready、io_replay_ready、io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_valid、io_exceptionInfo_valid、io_rollback_valid、io_cancel、io_prefetchTrain_valid、io_ldout_toIntRf_valid、io_ldout_toFpRf_valid、io_vldout_toVecRf_valid、io_vldout_toV0Rf_valid、io_vldS3WakeUp_wen
    在复位期间与释放后取值。
  timing: 复位异步生效；释放后第一个 posedge clock 起正常推进；S0→S1→S2→S3 每拍前移一级，无 ready 反压。
  source: NewLoadUnit/LoadUnitS0.sv#L496-L501; NewLoadUnit/LoadUnitS1.sv#L450-L461; NewLoadUnit/LoadUnitS2.sv#L680-L686; NewLoadUnit/LoadUnitS3.sv#L637-L642;
    NewLoadUnit/LoadUnitDataPath.sv#L314-L325; NewLoadUnit/NewLoadUnit.sv#L1151-L1156
  basis: inferred
  next_action: 请提供方确认高有效异步复位、数据/性能寄存器无复位的合同及在途 beat 的复位取消语义并签核 reset 生效沿；未确认前不得把复位行为作为 confirmed oracle。
- id: R-RST-02
  statement: ldin 在 t0 被 S0 接受（ldin_valid && ldin_ready，所有 lane ready 受 io_dcache_req_ready 门控）后进入 S0 pipeOut；设计摘要表记 beat
    进入 S1 在 t1、进入 S2 在 t2、S3 组合写回在 t2 可见（S3 pipeIn=S2 pipeOut），同一节注记整体从 ldin 到写回为 3 个时钟沿；表与注记相差一拍，当前不按 RTL 静默改写。S1–S3 无 ready，每拍前移。
  precondition: 流水线无 redirect kill、无 unalignTail/cancel 合并、无 replay/fastReplay 注入；dcache_req_ready 允许接受。
  observation: io_ldin_valid/io_ldin_ready 握手沿与 io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_valid、io_exceptionInfo_valid、io_ldout_toIntRf_valid、io_ldout_toFpRf_valid、io_tlb_req_valid、io_dcache_req_valid、io_wakeup_valid
    的拍间关系。
  timing: 来源表：ldin t0 接受、S1 t1、S2 t2、S3 输出 t2；同节注记：从 ldin 到写回 3 个时钟沿；两者相位冲突待 owner 确认。
  source: NewLoadUnit/design__new-load-unit.md#2-流水与时序实测; NewLoadUnit/LoadUnitS0.sv#L379-L389,L496-L501; NewLoadUnit/LoadUnitS1.sv#L459;
    NewLoadUnit/LoadUnitS2.sv#L684-L685; NewLoadUnit/LoadUnitS3.sv#L549-L553,L641
  basis: open
  next_action: 请提供方确认 t2/t3 写回相位与 3 个时钟沿口径；未确认前 C-RST-02 只记录 reached，不作为 confirmed oracle。
- id: R-PORT-01
  statement: 生成 RTL 顶层 NewLoadUnit 共 672 端口：396 输入（2584 bit，含 clock/reset）与 276 输出（2299 bit）。方向、位宽与分组以 NewLoadUnit.sv 模块头为准；输入含
    ldin/replay/redirect/tlb 响应/dcache 响应/forward 响应/nuke 查询/CSR 配置等，输出含写回、LQ 写、异常、TLB/DCache/forward 请求、wakeup、rollback、预取训练与
    8 个性能计数。
  precondition: 无；静态接口事实，不依赖运行。
  observation: 顶层模块头端口声明与 ut_project/results/input_inventory.json 的 interface_summary 分组计数。
  timing: 静态结构，无时序。
  source: NewLoadUnit/NewLoadUnit.sv#L46-L719; ut_project/results/input_inventory.json#interface_summary
  basis: inferred
  next_action: 请提供方确认 276 个输出与 design__new-load-unit.md:78 所述 273 个输出的差异，并明确检查范围是否覆盖全部 276 个输出。
- id: R-PORT-02
  statement: Scala LoadUnitIO 声明但生成 SV 顶层未导出的字段：prefetchReq、debugInfo、topDownInfo、perfRobHeadPtr、perfLqHeadPtr、perfLqFull、perfMdpAddr、sourceExecuteFailRobHead；这些字段对应的驱动/观察行为在本生成端口面上未证明。
  precondition: 无；静态对账结果。
  observation: NewLoadUnit.scala:2035-2098 的 LoadUnitIO 字段与 NewLoadUnit.sv 模块头端口清单的差集。
  timing: 静态结构。
  source: NewLoadUnit/NewLoadUnit.scala#L2035-L2098; NewLoadUnit/NewLoadUnit.sv#L46-L719
  basis: open
  next_action: 请提供方确认这些字段被裁剪是否为预期（死代码/验证层移除）以及是否由其他层级承接；确认前不得把相关行为算作已验证或已排除。
- id: R-PORT-03
  statement: 本 DUT 负责 NewLoadUnit 父块及其真实子模块（s0..s4、dataPath、Arbiter7_LoadStageIO、MemTrigger）的 load 流水行为；外部 LSQ/DCache/TLB/PMP/ROB/CSR
    代理只提供激励/响应，不证明这些子系统。外部响应（TLB 在 S1 拍、DCache/forward 在 S2 拍、nuke 查询响应等）的合法域和时序须由 producer 合同约束；父级断言 tldForward 每拍至多一个响应有效仅内部存在，非顶层输出。
  precondition: 激励由协议代理按合同产生；当前未提供完整 producer 编码/许可/年龄/撤销合同。
  observation: 顶层输入激励取值域与各响应 valid 拍位；io_tldForward_0_s2Resp_valid/io_tldForward_1_s2Resp_valid 的组合受每拍至多一个有效约束。
  timing: TLB 响应须在 beat 位于 S1 的拍给出；DCache 与 forward 响应须在 beat 位于 S2 的拍给出；redirect 可在任意拍给出。
  source: NewLoadUnit/design__new-load-unit.md#1-模块边界; NewLoadUnit/NewLoadUnit.scala#L2124-L2131; NewLoadUnit/NewLoadUnit.sv#L1123-L1126
  basis: open
  next_action: 请提供方提供 LSQ/DCache/TLB/PMP/ROB/CSR producer/consumer 合同或确认受限合法域及排除范围；未确认前端口压力不得作为生产可达或功能反例。
- id: R-S0-01
  statement: S0 通过 Arbiter7_LoadStageIO 在 5 个活跃 lane 间固定优先级选择：in_0 unalignTail > in_1 replay 高优先级(entrance[1]) > in_2 fastReplay
    > in_3 replay 低优先级 > in_5 ldin；所有 lane ready 由 io_out_ready=io_dcache_req_ready 门控，故 io_ldin_ready=~更高优先级 lane valid &
    dcache_req_ready，被反压 beat 不进入 S0 寄存器。低优先级 replay 仅在 replayIsLoPrio=~entrance[1] & ~(ldin_valid & (replay_lqIdx_flag ^
    ldin_lqIdx_flag ^ (replay_lqIdx_value > ldin_lqIdx_value))) 时进入 in_3（RTL 位运算优先级按原文，语义待 owner 确认）。
  precondition: clock/reset 正常；dcache_req_ready 可高可低；各 lane 输入合法。
  observation: io_ldin_ready、io_replay_ready 与各外部 lane 输入 valid 的同拍关系；接受后经 io_tlb_req_valid/bits、io_dcache_req_valid/bits、io_wakeup_valid、io_lrqAlloc_valid
    与后续写回体现的选中 lane；内部 unalignTail/fastReplay ready 非导出。
  timing: 仲裁为组合；接受沿后 beat 进入 S0 pipeOut，下一拍在 S1。
  source: NewLoadUnit/LoadUnitS0.sv#L360-L390,L969-L974; NewLoadUnit/Arbiter7_LoadStageIO.sv#L253-L261
  basis: inferred
  next_action: 请提供方确认固定优先级顺序、dcache_req_ready 门控及 replayIsLoPrio lqIdx 比较语义；当前仅由 RTL 推断。
- id: R-S0-02
  statement: S0 对 ldin 计算 vaddr=src_0[49:0]+signext(imm[11:0])；按 fuOpType[3:1]/[3] 与 vaddr[3:0] 生成 16B mask；按 size 与 vaddr[3:0]
    计算跨 bank（crossBank/unalignHead）；noAlignCheck=(unalignTail lane 被授予 alwaysUnalign) | instrType[2]；io_dcache_is128Req 由
    unalignTail_valid 或跨 bank/对齐组合置位。
  precondition: ldin/replay/unalignTail 输入满足位宽；合法 fuOpType/size 编码由 producer 合同约束（尚未提供完整枚举）。
  observation: io_tlb_req_bits_vaddr/fullva、io_dcache_req_bits_vaddr/mask、io_dcache_is128Req，以及经合法响应得到的 io_lqWrite_bits_vaddr/paddr/mask
    与 tail 行为；内部 align/unalignHead 无顶层端口。
  timing: 请求字段与接受同拍组合；pipeOut 寄存器保存 vaddr/mask/align/unalignHead。
  source: NewLoadUnit/LoadUnitS0.sv#L367-L425,L552-L587,L1004-L1035
  basis: inferred
  next_action: 请提供方提供合法 fuOpType/size/对齐编码合同与地址计算规则；当前按 RTL 推断。
- id: R-S0-03
  statement: S0 在仲裁输出有效且 dcache_req_ready 时同拍发出：TLB 请求（valid 来自 unalignTail/replay 高/低/ldin 四类，不含 fastReplay，受 dcache_req_ready
    门控；字段含 vaddr/fullva/checkfullva/cmd={2'h0,isWritePrefetch}/hyperinst/hlvx/kill/fromHwPrefetch/no_translate/debug_robIdx，isWritePrefetch=instrType[2]&pftCoh）；DCache
    请求（valid=仲裁输出 valid & ~(instrType[2]&pftType[0] | uncacheReplay)；cmd 在 instrType[2] 时 {1'h1,isWritePrefetch} 否则 0；is128Req
    见 R-S0-02）；SQ/Sbuffer forward 请求（valid=仲裁输出 valid）；uncacheForward/uncacheBypass 请求仅高优先级 replay 且 uncacheReplay；mshrForward/tldForward
    请求仅高优先级 replay 且 forwardDChannel；io_lrqAlloc 在 firstIssue & ~fuOpType[0] 有效；io_wakeup_valid=(unalignTail/replayHi/fastReplay/replayLo
    各 lane 被授予且 accessType_instrType[0]，或 ldin firstIssue & ~fuOpType[0]) & ~crossBank。
  precondition: 仲裁选择与接受条件成立；uncacheReplay/ncReplay/forwardDChannel 等 replay 标志由 producer 合法给出。
  observation: io_tlb_req_valid/bits_*、io_dcache_req_valid/bits_cmd/io_dcache_is128Req、io_sqForward_s0Req_valid、io_sbufferForward_s0Req_valid、io_uncacheForward_s0Req_valid、io_mshrForward_s0Req_valid、io_tldForward_0_s0Req_valid、io_tldForward_1_s0Req_valid、io_uncacheBypass_s0Req_valid、io_lrqAlloc_valid、io_wakeup_valid/bits。
  timing: 与 S0 接受同拍组合输出；请求不跨拍保持（依赖上游重发）。
  source: NewLoadUnit/LoadUnitS0.sv#L428-L441,L489-L491,L975-L1073,L1004-L1035
  basis: inferred
  next_action: 请提供方确认 TLB/DCache 请求抑制条件、字段语义与 wakeup 的标量/向量/跨 bank 规则；当前为 RTL 推断。
- id: R-WB-01
  statement: 'S2 计算 shouldWakeup=~(causeOrR | pipeIn_shouldFastReplay) & ~isUncache & ~exception & ~instrType[2]，shouldWriteback=shouldWakeup
    | exceptionVec 子集(23,21,hwe,15,13,7,6,af,am,3) | matchInvalid；S3 得 s3ShouldWakeup=pipeIn_shouldWakeup & ~dcacheFault &
    ~eccReplay、s3ShouldWriteback=(pipeIn_shouldWriteback | dcacheFault) & ~eccReplay。S3 在 pipeIn_valid 且非 cancel 时组合输出：vldoutValid_T=pipeIn_valid
    & (unalignConcat_valid ? unalignConcat headAlwaysWriteback | writebackDependOnTail & s3ShouldWriteback : s3ShouldWriteback)，ldoutValid=vldoutValid_T
    & ~vecWen & ~cancel，io_ldout_toRob_valid=ldoutValid，io_vldout_toRob_valid=vldoutValid_T & vecWen & ~cancel；io_lqWrite_valid=pipeIn_valid
    & ~(fastReplay 被接受条件) & ~cancel；io_exceptionInfo_valid=ldoutValid & ~(uncacheReplay & ~ncReplay)；S3 shouldWakeup=s3ShouldWakeup
    & (~unalignConcat_valid | unalignConcat_shouldWakeup)；io_ldout_toIntRf_valid=rfWen & pipeIn_valid & ~cancel & shouldWakeup，io_ldout_toFpRf_valid
    同 fpWen，io_vldS3WakeUp_wen=vecWen & pipeIn_valid & ~cancel & shouldWakeup；io_cancel=pipeIn_valid & (cancel_T | ~shouldWakeup
    & instrType[0])。'
  precondition: beat 处于 S3 pipeIn 且有效；无 redirect kill；合法 TLB/DCache/forward 响应。
  observation: io_ldout_toRob_valid/bits_robIdx/exceptionVec/trigger、io_vldout_toRob_valid/bits_robIdx/exceptionVec/trigger、io_lqWrite_valid/bits_vaddr/paddr/mask/nc/mmio/memBackTypeMM/rep_info_*、io_exceptionInfo_valid/bits_*、io_ldout_toIntRf_valid/pdest/data、io_ldout_toFpRf_valid/pdest/data、io_vldS3WakeUp_wen/pdest、io_cancel。
  timing: S3 pipeIn 拍组合输出（S3 pipeIn=S2 pipeOut，见 R-RST-02 相位待确认）。
  source: NewLoadUnit/LoadUnitS2.sv#L713-L715,L846-L857; NewLoadUnit/LoadUnitS3.sv#L446-L553,L803-L849,L893-L945,L1000-L1037;
    NewLoadUnit/LoadUnitS4.sv#L1-L60
  basis: inferred
  next_action: 请提供方确认 ldout/vldout/lqWrite/exceptionInfo 的 valid 条件、写回类型优先级、shouldWakeup/shouldWriteback 与 io_cancel 规则。
- id: R-WB-02
  statement: 'LoadUnitDataPath 在 S2 拍按固定优先级逐字节合并：SQ forward mask > (isNCReplay & uncacheForward mask) > Sbuffer forward mask
    > MSHR forward mask > TLD forward valid > rawData（rawData=isNCReplay|isMMIOReplay ? uncacheBypassResp.data : dcacheResp.data）；随后按
    bankOffset 与 fuOpType/fpWen 做移位、符号/零扩展与 FP NaN boxing；未对齐 tail 用 s4ShiftHead | tail 按 head offset 左移拼接。'
  precondition: s1Meta 有效；forward mask/data 与 DCache/uncache 响应在 S2 拍合法给出；合法 fuOpType/fpWen 组合。
  observation: io_ldout_toIntRf_bits_data[63:0]、io_ldout_toFpRf_bits_data[63:0]、io_vldout_toVecRf_bits[127:0]、io_vldout_toV0Rf_bits[63:0]。
  timing: S2 拍采样/合并，S3 拍输出 s3ShiftData/s3ShiftAndExtData（父级接到 ldout/vldout 数据位）。
  source: NewLoadUnit/LoadUnitDataPath.sv#L326-L419,L296-L313,L703-L714; NewLoadUnit/NewLoadUnit.sv#L2820-L2823
  basis: inferred
  next_action: 请提供方确认逐字节 forward 优先级、NC/MMIO 基础数据选择、fuOpType 扩展/NaN boxing 映射及 tail 合并公式；当前按 RTL/Scala 参考推断。
- id: R-TAIL-01
  statement: S1 对 unalignHead 的 beat 同拍产生 unalignTail（valid=pipeIn_valid & unalignHead；vaddr={vaddr[49:4]+1,4'h0}、fullva 类似、mask={1'h0,mask[30:16]}、paddr
    沿用 head）并送入 S0 unalignTail lane（in_0 最高优先级）；tail 走 S0→S1→S2→S3，head 经 S3→S4→unalignConcat 环回，S3 当 unalignHead & unalignTailValid
    时 cancel_T 置位并合并为单次写回，S3 pipeOutValid=~(kill|~cancel_T)&pipeIn_valid（仅合并时有效）；io_lqWrite_bits_rep_info_need_rep=useS4HeadReplay|causeOrR，rep_from_unalign_head=useS4HeadReplay；dataPath
    用 s4ShiftHead|tail 移位拼接。
  precondition: head 的跨 bank 对齐分类（unalignHead）成立；unalignTail lane 最高优先级可用；未发生 kill。
  observation: io_ldin_ready/io_replay_ready 被 tail 抢占的反压效应、io_cancel、io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_valid（仅一次）、io_ldout_toIntRf_bits_data/io_vldout_toVecRf_bits、io_lqWrite_bits_vaddr/paddr/mask/rep_info_need_rep/rep_info_rep_from_unalign_head；内部
    unalignTail 握手与 S4 环回非导出。
  timing: tail 在 t1 注入并同沿进 S0；head 经 S3→S4 环回；合并写回在 t3 附近（相位待 owner 确认）；head 与 tail 各占 1 次流水，最终只输出 1 次写回。
  source: NewLoadUnit/LoadUnitS1.sv#L376-L386,L831-L873; NewLoadUnit/LoadUnitS3.sv#L446-L448,L524-L553; NewLoadUnit/LoadUnitS4.sv#L1-L60;
    NewLoadUnit/design__new-load-unit.md#3-跨级数据通路
  basis: inferred
  next_action: 请提供方确认 head/tail 环回相位、合并写回取消语义、S3 pipeOut 仅合并有效及 tail 地址/掩码公式；当前为 inferred。
- id: R-REPLAY-01
  statement: io_replay 输入按 entrance[1] 区分高/低优先级：高优先级(replayHiPrio_valid=replay_valid&entrance[1])走 in_1，低优先级走 in_3 且仅在 replayIsLoPrio
    条件成立时参与仲裁；io_replay_ready 仅在对应 lane 被授予时有效；被选中 lane 的 payload 进入 S0 pipeOut，Arbiter7 按 lane 重写输出 entrance（in_0=0x01,in_1=0x02,in_2=fastReplay
    输入 entrance|0x04,in_3=0x08,in_5=0x40），其余 uop 身份字段来自输入。
  precondition: replay 输入由 producer 合法产生（含 entrance、lqIdx、uop 身份、size/mask 等）；clock/reset 正常。
  observation: io_replay_ready、io_replay_valid 握手与后续 io_ldout_toRob_bits_robIdx、io_lqWrite_bits_uop_robIdx/lqIdx、io_lqWrite_bits_isLoadReplay
    及写回结果。
  timing: 与 ldin/unalignTail/fastReplay 同拍仲裁；接受后下一拍进 S1。
  source: NewLoadUnit/LoadUnitS0.sv#L360-L366,L969-L973; NewLoadUnit/Arbiter7_LoadStageIO.sv#L262-L269; NewLoadUnit/LoadUnitS1.sv#L482-L601
  basis: inferred
  next_action: 请提供方确认高/低优先级 replay 通道语义、replayIsLoPrio 比较规则、Arbiter7 输出 entrance 重写值及 lqIdx 年龄语义。
- id: R-REPLAY-02
  statement: S1 在 unalignHead 注入 tail 且 unalignTail_ready=0、无 tlbMiss/tlbException/bp 时置 pipeOut_shouldFastReplay；S2 计算 shouldFastReplay=pipeIn_shouldFastReplay
    | fastReplayEligible & (cause_5 且其余 cause0-4 为 0 | fastReplayBankConflict | cause_11 且其余 cause0-3/4/5/6/8 为 0 且非 nuke-first
    sq 匹配 | cause_4 且其余 cause0-3 为 0 且 stdDataWrite current/previous sqIdx 匹配) & ~exception；fastReplayEligible=~entrance[2]
    & ~(unalignHead|entrance[0]) & ~tlbAccessResult[2] & ~specialModeReplay；S2 还计算 rrBankConflictFastReplay=~kill & fastReplayEligible
    & fastReplayBankConflict & io_dcacheRRBankConflict 并输出 candidate=pipeIn_valid & rrBankConflictFastReplay 等待 grant；S3 以
    allowRRBankConflictFastReplay=~(shouldFastReplay & rrBankConflictFastReplay) | grant 门控 fastReplay 与 lqWrite；被接受 fastReplay
    反馈到 S0 in_2（entrance|0x04），不写 LQ（lqWrite_valid 抑制），随后重走流水。
  precondition: fastReplayEligible 条件成立；S0 fast lane 可接受；rrBankConflictFastReplay grant 协议合法；stdDataWrite/dcache 响应合法。
  observation: io_rrBankConflictFastReplay_candidate/grant、io_lqWrite_valid 抑制、后续重走流水的写回输出与 io_ldout_toRob_bits_robIdx/io_lqWrite_bits_uop_robIdx/lqIdx；内部
    shouldFastReplay/fastReplay 反馈非顶层端口。
  timing: S1 尾段阻塞时置 shouldFastReplay；S2 计算并寄存 shouldFastReplay/rrBankConflict 标记；S3 反馈到 S0，同一 beat 不写 LQ，重走流水后按新一拍写回。
  source: NewLoadUnit/LoadUnitS1.sv#L600-L601; NewLoadUnit/LoadUnitS2.sv#L524-L579,L667-L668,L801-L819,L1089-L1091; NewLoadUnit/LoadUnitS3.sv#L531-L533,L846-L849,L951-L953
  basis: inferred
  next_action: 请提供方确认 fast replay 触发条件（MSHR nack、bank conflict、nuke-first、data-invalid/stdDataWrite 匹配、S1 tail stall）、LQ 抑制及
    rr bank-conflict 仲裁协议。
- id: R-KILL-01
  statement: S1/S2/S3 各自用 io_redirect_valid 与 robIdx（flag/value/isFormer/level）比较判断是否取消当前 pipeIn beat；S1 还保留两拍延迟 redirect（redirectNext_valid_last_REG/redirectNextNext_valid_last_REG）用于取消更老
    beat（仅 entrance[0] 的 beat 受延迟 redirect 影响）。被 kill 的 beat 不推进 pipeOutValid（S1/S2/S3），不写回、不产生 LQ 写/异常；S1 kill 拉高 io_tlb_req_kill、io_dcache_s1_kill、io_sqForward_s1Kill、io_sbufferForward_s1Kill（killDCache=kill|tlbMiss|tlbException|specialModeReplay；io_tlb_req_kill
    另含 specialModeReplay 与软件预取 fastMiss 条件），io_uncacheForward_s1Kill=kill；S2 拉高 io_dcache_s2_kill。
  precondition: redirect 输入按 ROB 身份合法给出（robIdx flag/value/isFormer/level）；clock 正常。
  observation: io_redirect_valid 与 io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_valid、io_exceptionInfo_valid、io_rollback_valid、io_cancel
    的拍间关系，以及 io_tlb_req_kill、io_dcache_s1_kill、io_dcache_s2_kill、io_sqForward_s1Kill、io_sbufferForward_s1Kill、io_uncacheForward_s1Kill、io_mshrForward_s1Kill、io_tldForward_0_s1Kill、io_tldForward_1_s1Kill。
  timing: redirect 与 beat 位于同级的拍组合判断；S1 对延迟 1–2 拍的 redirect 取消对应更老 beat；kill 在下一沿阻止 pipeOutValid。
  source: NewLoadUnit/LoadUnitS1.sv#L340-L361,L450-L461,L809-L821; NewLoadUnit/LoadUnitS2.sv#L397-L408,L680-L686,L1077-L1089;
    NewLoadUnit/LoadUnitS3.sv#L434-L445,L637-L642
  basis: inferred
  next_action: 请提供方确认三级 redirect 取消的 ROB 比较规则（level/isFormer）、S1 延迟 redirect 语义、killDCache 与 io_tlb_req_kill 条件及 S3 kill 后是否保留
    rollback。
- id: R-TLB-01
  statement: S1 在 beat 位于 S1 的拍采样 io_tlb_resp_*：miss 置 cause_3 并进入 replay、屏蔽写回；tlbHit=tlbResp_valid&~miss&~noQuery，pf/af/gpf=tlbHit&excp_0_{pf,af,gpf}_ld
    分别置 exceptionVec_13/5/21；noQuery 时 paddr=uncacheBypassResp_valid?uncacheBypassResp.paddr:pipeIn.paddr，tlbAccessResult=3'h1；tlbHit
    时 paddr=paddr_0、pbmt=pbmt_0、fullva/gpaddr 来自响应，tlbAccessResult=3'h2；否则 tlbAccessResult=3'h4；io_tlb_req_bits_pmp_addr=noQueryPAddr、io_dcache_s1_paddr_dup_lsu/dcache=noQuery?noQueryPAddr:paddr_1；S2
    采样 io_tlbHint_id/full 寄存为 pipeOut tlbId/tlbFull，S3 输出到 io_lqWrite_bits_rep_info_tlb_id/tlb_full（useS4HeadReplay 时取 unalignConcat）。
  precondition: TLB 响应在 beat 位于 S1 的拍给出（producer 合同）；noQuery 由 S0 请求字段决定；tlbHint 合法。
  observation: io_tlb_req_valid/bits_*、io_tlb_req_kill、io_dcache_s1_paddr_dup_lsu/dcache、io_tlb_resp_* 驱动约束，以及经 io_lqWrite_bits_paddr/fullva/gpaddr/nc/mmio/memBackTypeMM、io_exceptionInfo_bits_vaddr/gpaddr/vaNeedExt/isHyper/isForVSnonLeafPTE、io_lqWrite_bits_rep_info_cause_3/rep_info_tlb_id/tlb_full
    观察；内部 pbmt/tlbAccessResult 无顶层端口。
  timing: TLB 响应在 S1 拍组合采样，下一沿进 S2 pipeOut；miss/fault 在 S2/S3 输出；tlbHint 在 S2 寄存并在 S3 输出。
  source: NewLoadUnit/LoadUnitS1.sv#L362-L375,L522-L533,L813-L820; NewLoadUnit/LoadUnitS2.sv#L797-L798; NewLoadUnit/LoadUnitS3.sv#L946-L949
  basis: inferred
  next_action: 请提供方确认 TLB 响应采样相位、noQuery/paddr_0/paddr_1 选择、exceptionVec_13/5/21 映射及 tlbHint 传播合同。
- id: R-FWD-01
  statement: S2 在 beat 位于 S2 拍组合计算：isNC=tlbAccessResult[1] & ~(exceptionVec_5|13|21) & pbmt==1；isMMIO=同前条件 & (pbmt==2 | pbmt==0
    & io_pmp_mmio)；isUncache=isNC|isMMIO；pmpUnaccessable=(io_pmp_ld|io_pmp_instr & fuOpType[6:5]==2'h3 & ~fuOpType[0]) & tlbAccessResult[1]；af/am/hwe/exception
    按 RTL 条件重算（af 含 vec5/pmpUnaccessable/向量 uncache/未对齐 MMIO/mshr&tld denied/afBypassDenied；am=~align&instrType[0]&isNC&~pmpUnaccessable；hwe
    含 vec19/mshr&tld corrupt/hweBypassCorrupt；exception 为 23,21,hwe,15,13,7,6,af,am,3 的 OR）；troubleMaker=~instrType[2]&~(exception|isMMIOReplay)；fullForward
    由 SQ/Sbuffer/uncache forward mask 与 mask 交集及 mshr/tld 条件决定；cause_0..cause_11（无 cause_7）按 RTL 条件编码并进入 LQ cause；matchInvalid/forwardInvalid/dataInvalid/addrInvalid
    来自 SQ/Sbuffer/uncache/MSHR/TLD forward 响应。
  precondition: forward 响应与 DCache 响应在 S2 拍合法给出；pmp/tlbHint 输入合法；前置异常位由上游合法给出。
  observation: io_rarNukeQuery_req_*、io_rawNukeQuery_req_*、io_dcache_s2_kill、io_lqWrite_bits_uop_exceptionVec_*、io_lqWrite_bits_rep_info_cause_0..12、io_lqWrite_bits_nc/mmio/memBackTypeMM、io_rollback_valid/level、io_exceptionInfo_*、io_ldout_toRob_bits_exceptionVec_*。
  timing: S2 拍组合计算并寄存到 pipeOut；S3 拍组合输出。
  source: NewLoadUnit/LoadUnitS2.sv#L409-L580,L687-L717,L1076-L1130; NewLoadUnit/LoadUnitS3.sv#L447-L545,L555-L590,L1000-L1035
  basis: inferred
  next_action: 请提供方提供异常优先级、NC/MMIO 判定、forward 无效与 cause 0..11 的独立合同；缺失子合同 load-s2.md/load-s3.md。
- id: R-UNCACHE-01
  statement: 'S0 对 uncacheReplay 的 beat 抑制 DCache 请求并发出 uncacheBypass/uncacheForward 请求（uncacheForwardReqValid=高优先级 replay
    被授予 & uncacheReplay；uncacheBypass 同 valid，isNCReplay=uncacheReplay&ncReplay，isMMIOReplay=uncacheReplay&~ncReplay）；S2 对
    NC/MMIO replay 以 io_uncacheBypass_s2Resp_bits_data 作为基础数据（rawData=isNCReplay|isMMIOReplay ? uncacheBypass : dcacheResp.data），并按
    isNCReplay 选择 uncacheForward mask；S3 输出 io_lqWrite_bits_nc/mmio/memBackTypeMM（nc=pipeIn_nc | uncacheReplay&ncReplay；mmio=pipeIn_mmio；memBackTypeMM=~pmp_mmio）、debugInfo_isMMIO=uncacheReplay&~ncReplay、debugInfo_isNCIO=uncacheReplay&ncReplay&pmp_mmio；MMIO
    replay 不产生 io_exceptionInfo_valid；uncacheBypass 的 nderr/derr 分别触发 af/hwe。'
  precondition: uncacheReplay/ncReplay 标志由 replay 输入合法给出；uncacheBypass 响应在 S2 拍给出；pmp_mmio 合法。
  observation: io_dcache_req_valid、io_uncacheBypass_s0Req_valid/bits_isNCReplay/isMMIOReplay、io_uncacheForward_s0Req_valid、io_ldout_toRob_bits_debugInfo_isMMIO/isNCIO、io_lqWrite_bits_nc/mmio/memBackTypeMM、io_exceptionInfo_valid、io_ldout_toIntRf_bits_data/io_vldout_toVecRf_bits。
  timing: S0 请求同拍；S2 数据选择/合并；S3 写回组合。
  source: NewLoadUnit/LoadUnitS0.sv#L1004-L1008,L1055-L1067; NewLoadUnit/LoadUnitDataPath.sv#L326-L329; NewLoadUnit/LoadUnitS2.sv#L412-L429,L522-L523;
    NewLoadUnit/LoadUnitS3.sv#L550-L551,L818-L820,L893-L895,L1012-L1013
  basis: inferred
  next_action: 请提供方确认 NC/MMIO bypass 数据通路、DCache 抑制、debugInfo/exceptionInfo 条件与 nderr/derr 异常映射。
- id: R-VEC-01
  statement: 向量 load（uop_vecWen）在 S3 以 io_vldout_toRob_valid=vldoutValid（含 ~cancel）输出，并输出 io_vldout_pdest(8b)、io_vldout_toVecRf_valid=io_vldS3WakeUp_wen_0(vecWen
    & pipeIn_valid & ~cancel & shouldWakeup)、io_vldout_toVecRf_bits(128b s3ShiftData)、io_vldout_toV0Rf_valid=(v0Wen & pipeIn_valid
    & ~cancel & shouldWakeup)、io_vldout_toV0Rf_bits(64b s3ShiftData[63:0])、io_vldS3WakeUp_wen/pdest(7b uop_pdest[6:0])；标量
    load 走 ldout（vldout_toRob_valid=0）。
  precondition: uop_vecWen/uop_v0Wen 由输入合法给出；数据通路扩展/移位完成。
  observation: io_vldout_toRob_valid、io_vldout_pdest、io_vldout_toVecRf_valid/bits、io_vldout_toV0Rf_valid/bits、io_vldS3WakeUp_wen/pdest、io_ldout_toRob_valid（应为
    0）。
  timing: S3 拍组合输出。
  source: NewLoadUnit/LoadUnitS3.sv#L543-L553,L801-L845; NewLoadUnit/NewLoadUnit.sv#L2820-L2823
  basis: inferred
  next_action: 请提供方确认向量写回 128/64 位字段宽度、vldout_pdest 8 位与 vldS3WakeUp_pdest 7 位的消费者合同及 V0 仅低 64 位的依据。
- id: R-TRIG-01
  statement: S1 实例化 MemTrigger，将 csrTrigger 四槽配置（matchType/select/timing/action/chain/load/tdata2）、tEnableVec/debugMode/triggerCanRaiseBpExp
    与当前 beat 的 vaddr(io_tlbResp_bits_fullva[49:0])/mask/isVectorUnitStride(instrType[1]&fuOpType[6:5]==0)/isPrf(instrType[2])
    比较得到 triggerAction；noQuery 时强制 4'hF；triggerAction∈{0,1,A} 时置 exceptionVec_3(bp)；trigger 值随 pipeOut 传播到 S3 的 ldout_toRob/vldout_toRob
    的 uop_trigger；io_lqWrite 无 trigger 字段。
  precondition: csrTrigger 四槽配置与 enable/debugMode/triggerCanRaiseBpExp 合法给出；vaddr/mask 合法；isPrf 来自 accessType_instrType[2]。
  observation: io_ldout_toRob_bits_trigger、io_vldout_toRob_bits_trigger、io_ldout_toRob_bits_exceptionVec_3、io_vldout_toRob_bits_exceptionVec_3、io_lqWrite_bits_uop_exceptionVec_3、io_swInstrPrefetch_valid；io_lqWrite
    无 trigger 端口（OBS-12），内部 triggerAction 仅在 valid 写回拍可经 ldout/vldout 观察。
  timing: S1 拍组合计算并寄存；S3 拍输出。
  source: NewLoadUnit/LoadUnitS1.sv#L462-L464,L707-L748; NewLoadUnit/MemTrigger.sv#L44-L60; NewLoadUnit/LoadUnitS3.sv#L497-L498,L817,L841
  basis: inferred
  next_action: 请提供方提供 trigger 匹配/动作编码合同（4 槽、matchType、timing、chain 语义）与 noQuery 强制 4'hF 的依据，并确认 LQ 是否需要 trigger 字段。
- id: R-NUKE-01
  statement: S2 对非 MMIO、非 instrType[2]、无 cause_11 且 pipeIn 有效的 beat 发出 rarNukeQuery/rawNukeQuery 请求（io_rawNukeQueryReq_valid_0=~isMMIOReplay
    & ~instrType[2] & ~pipeIn_cause_11 & pipeIn_valid，rar 同 valid）；S3 采样 io_rarNukeQuery_resp_*，s3RarViolation=resp_valid&nuke&csrCtrl_ldldVioCheckEnable&~s3Exception
    产生 rollback（level=0），matchInvalid 产生 rollback（level=1），io_rollback_valid=pipeIn_valid&(s3RarViolation|unalignConcat_shouldRarViolation|matchInvalid)&~cancel_T；s3Revoke=s3Exception|causeOrR，s4HeadRevoke=unalignConcat_hasException|unalignConcat_causeOrR，revokeLastCycle=s3Revoke|(unalignConcat_valid&s4HeadRevoke)，revokeLastLastCycle=unalignConcat_valid&~s4HeadRevoke&s3Revoke，二者同时接到
    rar/raw 查询通道。
  precondition: rar/raw 查询响应在 S3 拍合法给出；csrCtrl_ldldVioCheckEnable 合法；stdDataWrite/sq 身份合法。
  observation: io_rarNukeQuery_req_*、io_rawNukeQuery_req_*、io_rarNukeQuery_resp_*、io_rollback_valid/level/bits_*、io_rarNukeQuery_revokeLastCycle/revokeLastLastCycle、io_rawNukeQuery_revokeLastCycle/revokeLastLastCycle。
  timing: S2 发请求；S3 拍采样响应并组合输出 rollback/revoke。
  source: NewLoadUnit/LoadUnitS2.sv#L669-L671,L1092-L1114; NewLoadUnit/LoadUnitS3.sv#L534-L542,L998-L1011
  basis: inferred
  next_action: 请提供方提供 RAR/RAW nuke 查询与 revoke/rollback 时序合同；历史问题 LSU-S3-KILL-WB-001、LSU-MATCHINV-CAUSE-001 尚未在当前基线复验。
- id: R-PERF-01
  statement: S1 输出 io_prefetchTrainHintS1=pipeIn_valid & ~kill & (entrance[6]|entrance[5]) & ~isSwInstrPrefetch 与 io_swInstrPrefetch_valid=pipeIn_valid
    & isSwInstrPrefetch（isSwInstrPrefetch=instrType[2]&pftType[1]&pftType[0]）、io_swInstrPrefetch_bits_vaddr=pipeIn_vaddr；S2
    输出 io_prefetchTrain_valid=pipeIn_valid & tlbAccessResult[1] & ~exception & ~isUncache & ~uncacheReplay & (entrance[6]|entrance[5])
    & ~instrType[1]，bits 含 robIdx/vaddr/paddr/miss/metaSource/isFirstIssue/isHwPrefetch，io_prefetchTrainHintS2=s2.prefetchTrain.valid；父级将
    prefetchTrain.valid 经 GatedValidRegNext 延迟一拍输出 io_prefetchTrain_valid/bits（bits 寄存器无复位，仅 valid 复位）；8 个 io_perf_*_value
    映射 S0 perf_0/1、S1 perf_0/1、S2 perf_0..3，各 stage 经两级寄存器且父级再经两级寄存器延迟输出；RTL 事件推断：S0 perf0=pipeIn_valid、perf1=arb_valid&~dcache_req_ready；S1
    perf0=pipeIn_valid、perf1=pipeIn_valid&tlbResp_miss；S2 perf0=pipeIn_valid、perf1=pipeIn_valid&~kill&cause_6、perf2=pipeIn_valid&isHwPrefetch、perf3=pipeIn_valid&isHwPrefetch&~kill&cause_6。
  precondition: entrance、accessType、tlbAccessResult 合法；clock 正常；perf 事件定义由设计提供（未提供）。
  observation: io_prefetchTrainHintS1、io_prefetchTrainHintS2、io_prefetchTrain_valid/bits_*、io_swInstrPrefetch_valid/bits_vaddr、io_perf_0..7_value；perf
    事件定义未提供，仅 RTL 推断。
  timing: S1 提示同拍；S2 训练在 S2 拍产生；父级输出再延迟 1 拍；perf 各 stage 2 级 + 父级 2 级寄存器。
  source: NewLoadUnit/LoadUnitS1.sv#L317-L319,L603-L606,L874-L878; NewLoadUnit/LoadUnitS2.sv#L859-L866,L1115-L1130; NewLoadUnit/NewLoadUnit.sv#L1151-L1186;
    NewLoadUnit/design__new-load-unit.md#6-输出合同
  basis: inferred
  next_action: 请提供方提供 8 个性能计数器事件定义与延迟合同；历史 LSU-HWPF-MISS-001（硬件预取 miss 事件恒 0）在当前基线未复验。
- id: R-OBS-01
  statement: 以下字段/行为的内部语义与导出端口存在差异，当前正确性未建立，不得按端口现状缩小要求：OBS-1 prefetchReq 未导出；OBS-2 debugInfo/topDownInfo 未导出；OBS-3 perfRobHeadPtr/perfLqHeadPtr/perfLqFull/perfMdpAddr
    未导出；OBS-4 sourceExecuteFailRobHead 未导出；OBS-5 exceptionVec 仅导出 10 位子集；OBS-6 LQ cause 7/12 在 RTL 恒 0；OBS-7 vldout_toV0Rf_bits
    仅 64 位而向量内部 128 位；OBS-8 vldS3WakeUp_pdest 7 位 vs vldout_pdest 8 位；OBS-9 ldout_toRob 无地址/数据字段；OBS-10 tlb_req_bits_pmp_addr
    接 s1.io_tlbPAddr；OBS-11 276 vs 273 输出数量差异；OBS-12 io_lqWrite 无 trigger 字段；OBS-13 内部 align/unalignHead/pbmt/tlbAccessResult/shouldFastReplay/pipeOutValid
    非顶层端口，只能经导出后果观察。
  precondition: 无；静态观察精度对账。
  observation: 上述字段的实际端口声明与 RTL 赋值位置。
  timing: 静态结构。
  source: NewLoadUnit/NewLoadUnit.sv#L46-L719,L2820-L2823; NewLoadUnit/NewLoadUnit.scala#L2035-L2098; NewLoadUnit/LoadUnitS3.sv#L555-L590;
    NewLoadUnit/design__new-load-unit.md#6-输出合同
  basis: open
  next_action: 逐项请提供方/消费者确认裁剪依据、宽度合同与关闭条件；确认前这些字段保持未证明，不计入 PASS。
- id: R-WB-03
  statement: S3 在 csrCtrl_cacheErrorEnable & pipeIn_troubleMaker 时消费 DCache 响应错误：dcacheDenied 置 exceptionVec_5 并抑制 exceptionVec_19；dcacheCorrupt
    置 exceptionVec_19；dcacheFault=denied|corrupt；eccReplay 在 troubleMaker & io_dcache_replay 且无异常时追加 cause_5/causeOrR 并抑制
    shouldWakeup/shouldWriteback/lqWrite 的 fastReplay 接受路径与 fastReplay 输出；s3Exception 包含上述异常位。
  precondition: beat 位于 S3 拍；dcache 响应（denied/corrupt/error/replay）与 csrCtrl_cacheErrorEnable 合法给出。
  observation: io_exceptionInfo_bits_exceptionVec_5/19、io_ldout_toRob_bits_exceptionVec_5/19、io_lqWrite_bits_uop_exceptionVec_5/19、io_lqWrite_bits_rep_info_cause_5、io_ldout_toIntRf_valid、io_vldout_toRob_valid、io_lqWrite_valid、io_cancel。
  timing: S3 拍组合采样响应并输出；cause_5 经 S3 组合覆盖后进入 LQ cause。
  source: NewLoadUnit/LoadUnitS3.sv#L449-L453,L511-L530,L534-L542,L549-L553,L568-L573,L846-L849,L951-L953,L1012-L1013; NewLoadUnit/LoadUnitS2.sv#L548-L549;
    NewLoadUnit/NewLoadUnit.sv#L288-L307
  basis: inferred
  next_action: 请提供方确认 DCache denied/corrupt/error/ecc_replay 响应语义、exceptionVec_5/19 映射与 cacheErrorEnable 门控合同；当前按 RTL 推断。
- id: R-REPLAY-03
  statement: S1 计算 specialModeReplay = io_specialMode & {uop_lqIdx_flag,uop_lqIdx_value} != {io_lqHeadPtr_flag,io_lqHeadPtr_value}；成立时
    killDCache=1（拉高 io_dcache_s1_kill、io_sqForward_s1Kill、io_sbufferForward_s1Kill）、io_tlb_req_kill=1，S2 置 cause_3，fastReplayEligible
    排除，并随 pipeOut 传递 specialModeReplay。
  precondition: io_specialMode 与 io_lqHeadPtr 合法给出；beat 位于 S1 拍。
  observation: io_dcache_s1_kill、io_tlb_req_kill、io_sqForward_s1Kill、io_sbufferForward_s1Kill、io_lqWrite_bits_rep_info_cause_3、io_lqWrite_bits_specialModeRequest、io_lqWrite_valid/io_ldout_toRob_valid
    的写回后果。
  timing: S1 组合计算并随 pipeOut 传播到 S2/S3；kill 在下一沿阻止 pipeOutValid。
  source: NewLoadUnit/LoadUnitS1.sv#L364-L375,L579,L809-L821; NewLoadUnit/LoadUnitS2.sv#L552-L555,L569-L570; NewLoadUnit/LoadUnitS3.sv#L898-L901
  basis: inferred
  next_action: 请提供方确认 io_specialMode 与 io_lqHeadPtr 比较语义及 specialModeReplay 的 cause_3/kill/fastReplay 排除合同。
- id: R-NUKE-02
  statement: S1 采样 io_staNukeQueryReq_0/1 与 io_staS2HeadNukeQueryReq_0/1：按 matchType==2'h2 比较 paddr[47:6] 否则 paddr[47:4]、robIdx
    flag/value/isFormer 年龄比较与 mask 交集匹配当前 beat，生成 pipeOut cause_11（需 tlbHit 或 noQuery）与 fastReplayNukeFirst（uop_storeSetHit
    且 waitSqIdx 匹配任一 store query 的 sqIdx）；S2 计算 nuke=(staNukeQueryReq 匹配 & ~tlbAccessResult[2]) | pipeIn_cause_11，cause_11=troubleMaker
    & nuke；cause_11 抑制 rar/raw nuke 查询发送（~cause_11）并参与 shouldFastReplay（非 nuke-first 时需无其他 cause）；历史 LSU-MATCHINV-CAUSE-001
    未在当前基线复验。
  precondition: io_staNukeQueryReq_0/1 与 io_staS2HeadNukeQueryReq_0/1 由外部合法给出；beat 位于 S1/S2 拍；paddr/mask/robIdx/sqIdx 合法。
  observation: io_lqWrite_bits_rep_info_cause_11、io_lqWrite_bits_rep_info_cause_0..12、io_rarNukeQuery_req_valid、io_rawNukeQuery_req_valid、io_rollback_valid/level、io_lqWrite_valid。
  timing: S1 拍匹配并寄存 cause_11/fastReplayNukeFirst；S2 拍生成 nuke/cause_11 并抑制查询；S3 拍输出 cause/rollback。
  source: NewLoadUnit/LoadUnitS1.sv#L535-L601; NewLoadUnit/LoadUnitS2.sv#L524-L547,L579,L669-L671,L699-L700,L801-L822; NewLoadUnit/design__new-load-unit.md#1-模块边界;
    NewLoadUnit/verification__README.md#4-当前问题
  basis: inferred
  next_action: 请提供方提供 StoreUnit staNukeQueryReq/staS2HeadNukeQueryReq 的 matchType/robIdx/sqIdx/mask 合法域与 cause_11/fastReplayNukeFirst
    合同；复验历史 LSU-MATCHINV-CAUSE-001。
- id: R-PREFETCH-01
  statement: S2 对 accessType_instrType[2] 的 beat（硬件预取 instrType[2]&~pftType[1]，软件预取 instrType[2]&pftType[1]&pftType[0]）在 pipeOutValid
    中抑制（pipeOutValid=~(kill|instrType[2])&pipeIn_valid），故不进入 S3、不产生 ldout/vldout/lqWrite/exceptionInfo 写回；S1 仍输出 io_swInstrPrefetch_valid
    分类与 io_prefetchTrainHintS1（软件预取除外），S2 输出 io_prefetchTrain_*（isHwPrefetch=instrType[2]&~pftType[1]）；设计摘要只明确硬件预取被消费不写回，验证
    README 保留软件预取写回历史 FAIL 且 RTL 与参考模型责任未归因。
  precondition: ldin/replay 的 accessType_instrType[2] 由合法 producer 编码给出；pftType/pftCoh 合法；clock/reset 正常。
  observation: io_swInstrPrefetch_valid/bits_vaddr、io_prefetchTrainHintS1/S2、io_prefetchTrain_valid/bits_isHwPrefetch、io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_valid、io_exceptionInfo_valid、io_perf_0..7_value。
  timing: S1 分类同拍；S2 训练同拍；S2 沿后无 S3 写回。
  source: NewLoadUnit/LoadUnitS1.sv#L317-L319,L874-L878; NewLoadUnit/LoadUnitS2.sv#L684-L685,L713-L717,L1115-L1130; NewLoadUnit/design__new-load-unit.md#5-手摇与取消;
    NewLoadUnit/verification__README.md#2.2-Load-事务适配接口（当前）
  basis: open
  next_action: 请提供方明确硬件预取与软件预取是否均不写回，并归因 verification__README.md:86-88 的软件预取写回历史 FAIL；确认前不作为 PASS。
checkpoints:
- id: C-RST-01
  requirement: R-RST-01
  stimulus: 上电后及在途 beat 时施加高有效异步 reset（不同拍位），释放后注入合法 ldin。
  observation: 复位期间与释放后 io_ldin_ready、io_replay_ready、io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_valid、io_exceptionInfo_valid、io_rollback_valid、io_cancel、io_prefetchTrain_valid、io_ldout_toIntRf_valid、io_ldout_toFpRf_valid、io_vldout_toVecRf_valid、io_vldout_toV0Rf_valid、io_vldS3WakeUp_wen
    的取值。
  comparison: 与待确认的独立复位合同比较上述有效位清零与释放后推进；合同未确认前仅记录 reached 行为，不得标 PASS；核对复位释放后无残留有效写回。
- id: C-RST-02
  requirement: R-RST-02
  stimulus: 无取消/无合并的合法 ldin（对齐、非 replay），dcache_req_ready=1，并在 t0 后按合法时序给出 S1 TLB 响应与 S2 DCache/forward 响应。
  observation: io_ldin_valid/io_ldin_ready 握手拍与 io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_valid、io_exceptionInfo_valid、io_ldout_toIntRf_valid、io_ldout_toFpRf_valid、io_tlb_req_valid、io_dcache_req_valid、io_wakeup_valid
    的拍间关系。
  comparison: 与待确认的独立时序合同比较拍位与字段；来源表 t2 与 3 拍注记冲突未确认前仅记录 reached，不得按单一相位判 PASS，并核对写回后无额外响应。
- id: C-PORT-01
  requirement: R-PORT-01
  stimulus: 静态端口清单解析（无需运行）。
  observation: 672 端口/396 输入（2584 bit）/276 输出（2299 bit）与位宽。
  comparison: 与 ut_project/results/input_inventory.json 的 interface_summary 和 NewLoadUnit.sv 模块头逐项对账，记录 276 vs 273 输出差异（OBS-11），不缩为
    273、不宣称 276 全检查。
- id: C-PORT-02
  requirement: R-PORT-02
  stimulus: 静态 Scala LoadUnitIO 与 SV 顶层端口对账。
  observation: Scala 声明但 SV 顶层缺失的 8 个字段：prefetchReq、debugInfo、topDownInfo、perfRobHeadPtr、perfLqHeadPtr、perfLqFull、perfMdpAddr、sourceExecuteFailRobHead。
  comparison: 与 NewLoadUnit.scala:2035-2098 和 NewLoadUnit.sv 模块头差集对账；确认裁剪依据前登记 open 项，不以端口现状关闭要求。
- id: C-PORT-03
  requirement: R-PORT-03
  stimulus: 按合法响应时序（TLB 在 S1 拍、DCache/forward 在 S2 拍）与受限合法域驱动外部响应；tldForward 每拍至多一个响应有效作为激励合法域约束。
  observation: 顶层输入响应 valid 拍位与 DUT 请求/写回输出；io_tldForward_0_s2Resp_valid/io_tldForward_1_s2Resp_valid 组合；内部 tldForward 单响应断言不是导出端口。
  comparison: 与待提供的 producer/consumer 合同比较合法域与响应相位；缺合同前只记录边界，端口压力不得作为生产可达或功能反例，不计 PASS。
- id: C-S0-01
  requirement: R-S0-01
  stimulus: 通过外部 ldin 与 replay(高/低优先级) 同时/分时竞争并切换 io_dcache_req_ready；unalignTail/fastReplay 只能由跨边界 head 与 fast replay 条件内部产生，不可直接驱动。
  observation: io_ldin_ready、io_replay_ready 与 io_tlb_req_valid/bits、io_dcache_req_valid/bits、io_wakeup_valid、io_lrqAlloc_valid
    及后续写回体现的获胜 lane；内部 unalignTail/fastReplay ready 非导出。
  comparison: 与固定优先级/门控独立模型比较 io_ldin_ready/io_replay_ready 与获胜 lane 后果，并结清所有在途 beat；优先级与 replayIsLoPrio 未确认前只记录 reached。
- id: C-S0-02
  requirement: R-S0-02
  stimulus: 在待确认的合法 fuOpType/size/src_0/imm 编码域内覆盖多组地址与 vaddr[3:0] 边界（含跨 16B bank）。
  observation: io_tlb_req_bits_vaddr/fullva、io_dcache_req_bits_vaddr/mask、io_dcache_is128Req 及经合法响应得到的 io_lqWrite_bits_vaddr/paddr/mask
    与 tail 写回后果；内部 align/unalignHead 非导出。
  comparison: 与独立地址/掩码/对齐算法比较上述导出字段；合法编码合同未确认前仅记录 reached，不把端口压力当生产可达。
- id: C-S0-03
  requirement: R-S0-03
  stimulus: 各外部 lane（ldin/replay 高/低）被接受时，并分别设置 uncacheReplay/forwardDChannel/ncReplay 等合法标志。
  observation: io_tlb_req_valid/bits_*、io_dcache_req_valid/bits_cmd/io_dcache_is128Req、io_sqForward_s0Req_valid、io_sbufferForward_s0Req_valid、io_uncacheForward_s0Req_valid、io_mshrForward_s0Req_valid、io_tldForward_0_s0Req_valid、io_tldForward_1_s0Req_valid、io_uncacheBypass_s0Req_valid、io_lrqAlloc_valid、io_wakeup_valid/bits。
  comparison: 与独立请求发射规则比较抑制条件与字段，核对无多余请求并结清接受 beat；producer 合同缺失前只记录边界。
- id: C-WB-01
  requirement: R-WB-01
  stimulus: 标量/向量/整数/浮点 load 正常写回，以及 uncacheReplay/MMIO、异常/matchInvalid、fastReplay 场景。
  observation: io_ldout_toRob_valid/bits_robIdx/exceptionVec/trigger、io_vldout_toRob_valid/bits_robIdx/exceptionVec/trigger、io_lqWrite_valid/bits_vaddr/paddr/mask/nc/mmio/memBackTypeMM/rep_info_*、io_exceptionInfo_valid/bits_*、io_ldout_toIntRf_valid/pdest/data、io_ldout_toFpRf_valid/pdest/data、io_vldS3WakeUp_wen/pdest、io_cancel。
  comparison: 与独立写回合同逐字段比较 valid/robIdx/exceptionVec 子集/trigger/pdest/data/LQ 字段，核对无额外响应并结清全部在途 beat。
- id: C-WB-02
  requirement: R-WB-02
  stimulus: 在 S2 拍同时提供多源 forward（SQ/Sbuffer/uncache NC/MSHR/TLD）与 DCache/uncacheBypass 数据、不同 bankOffset/fuOpType/fpWen，覆盖未对齐
    tail 拼接。
  observation: io_ldout_toIntRf_bits_data[63:0]、io_ldout_toFpRf_bits_data[63:0]、io_vldout_toVecRf_bits[127:0]、io_vldout_toV0Rf_bits[63:0]。
  comparison: 与独立逐字节合并优先级、移位/扩展/NaN boxing 与 tail 拼接模型比较；逐字节 mask 与数据身份对账并核对无多余写回。
- id: C-TAIL-01
  requirement: R-TAIL-01
  stimulus: 跨 16B 边界的 head load（合法 size/vaddr 编码待确认），产生内部 tail 环回并在 S3 合并。
  observation: io_ldin_ready/io_replay_ready 被 tail 抢占的反压效应、io_cancel、io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_valid（仅一次）、io_ldout_toIntRf_bits_data/io_vldout_toVecRf_bits、io_lqWrite_bits_vaddr/paddr/mask/rep_info_need_rep/rep_info_rep_from_unalign_head；内部
    unalignTail 握手与 S4 环回非导出。
  comparison: 与独立 head/tail 拼接模型比较合并数据、单次写回与 LQ vaddr/paddr/mask/rep_from_unalign_head，核对无重复 LQ 写/写回并结清 head/tail；内部握手不可直接观察，合同确认前只记录
    reached。
- id: C-REPLAY-01
  requirement: R-REPLAY-01
  stimulus: 高/低优先级 replay 与 ldin 竞争、ldin 反压，以及 replayIsLoPrio 边界（lqIdx flag/value 组合）。
  observation: io_replay_ready、io_ldin_ready 与被接受 replay 的 io_ldout_toRob_bits_robIdx、io_lqWrite_bits_uop_robIdx/lqIdx、io_lqWrite_bits_isLoadReplay
    及写回结果。
  comparison: 与独立优先级/年龄模型比较接受/丢弃与身份字段，并结清被接受/丢弃 beat；replayIsLoPrio 语义未确认前只记录 reached。
- id: C-REPLAY-02
  requirement: R-REPLAY-02
  stimulus: 通过外部 dcache_s2_mq_nack/rr_bank_conflict、staNukeQueryReq、stdDataWrite、tlb miss 等触发 fast replay 条件，并驱动 io_rrBankConflictFastReplay_grant
    为 0/1。
  observation: io_rrBankConflictFastReplay_candidate/grant、io_lqWrite_valid 抑制、后续重走流水的写回输出与 io_ldout_toRob_bits_robIdx/io_lqWrite_bits_uop_robIdx/lqIdx；内部
    shouldFastReplay/fastReplay 反馈非导出。
  comparison: 与独立 fast replay 规则比较 candidate/grant、LQ 抑制与重走流水后的写回；条件合同未确认前只记录 reached。
- id: C-KILL-01
  requirement: R-KILL-01
  stimulus: 在 beat 位于 S1/S2/S3 时施加 redirect（匹配/不匹配 robIdx、level/isFormer 组合），并覆盖延迟 1–2 拍 redirect 与 entrance[0] 条件。
  observation: io_redirect_valid 与 io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_valid、io_exceptionInfo_valid、io_rollback_valid、io_cancel
    的拍间关系，以及 io_tlb_req_kill、io_dcache_s1_kill、io_dcache_s2_kill、io_sqForward_s1Kill、io_sbufferForward_s1Kill、io_uncacheForward_s1Kill、io_mshrForward_s1Kill、io_tldForward_0_s1Kill、io_tldForward_1_s1Kill。
  comparison: 与独立 kill 比较规则比较 pipeOut 抑制后果、写回/LQ/异常/rollback 取消与 kill 输出，核对无副作用写回并结清在途 beat。
- id: C-TLB-01
  requirement: R-TLB-01
  stimulus: 在 S1 拍给出 TLB hit/miss/fault(pf/af/gpf)/noQuery 响应，并驱动 tlbHint_id/full、paddr_0/1、pbmt_0、fullva/gpaddr。
  observation: io_tlb_req_valid/bits_*、io_tlb_req_kill、io_dcache_s1_paddr_dup_lsu/dcache，以及 io_lqWrite_bits_paddr/fullva/gpaddr/nc/mmio/memBackTypeMM、io_exceptionInfo_bits_vaddr/gpaddr/vaNeedExt/isHyper/isForVSnonLeafPTE、io_lqWrite_bits_rep_info_cause_3/rep_info_tlb_id/tlb_full；内部
    pbmt/tlbAccessResult 不可直接观察。
  comparison: 与独立 TLB 响应/异常/地址规则比较导出字段、exceptionVec 子集、cause_3、tlb/dcache paddr/kill 与 lqWrite rep_info_tlb_id/full；合同确认前只记录
    reached。
- id: C-FWD-01
  requirement: R-FWD-01
  stimulus: 在 S2 拍给出 SQ/Sbuffer/uncache/MSHR/TLD forward 响应、NC/MMIO 分类与 pmp 配置，含 matchInvalid/forwardInvalid/dataInvalid/addrInvalid
    与异常位。
  observation: io_rarNukeQuery_req_*、io_rawNukeQuery_req_*、io_dcache_s2_kill、io_lqWrite_bits_uop_exceptionVec_*、io_lqWrite_bits_rep_info_cause_0..12、io_lqWrite_bits_nc/mmio/memBackTypeMM、io_rollback_valid/level、io_exceptionInfo_*、io_ldout_toRob_bits_exceptionVec_*。
  comparison: 与独立 forward/异常/cause 模型比较写回数据、exceptionVec、cause 0..11、nc/mmio/memBackTypeMM、rollback/exceptionInfo；缺子合同前只记录
    reached。
- id: C-UNCACHE-01
  requirement: R-UNCACHE-01
  stimulus: uncacheReplay（NC 与 MMIO）从 replay 输入进入，提供 uncacheBypass 响应与 nderr/derr，pmp_mmio 0/1。
  observation: io_dcache_req_valid、io_uncacheBypass_s0Req_valid/bits_isNCReplay/isMMIOReplay、io_uncacheForward_s0Req_valid、io_ldout_toRob_bits_debugInfo_isMMIO/isNCIO、io_lqWrite_bits_nc/mmio/memBackTypeMM、io_exceptionInfo_valid、io_ldout_toIntRf_bits_data/io_vldout_toVecRf_bits。
  comparison: 与独立 NC/MMIO 合同比较 DCache 请求抑制、uncache 请求、bypass 数据选择、lqWrite nc/mmio/memBackTypeMM、debugInfo_isMMIO/isNCIO、exceptionInfo
    抑制与 af/hwe 异常。
- id: C-VEC-01
  requirement: R-VEC-01
  stimulus: 向量 load（vecWen/v0Wen 组合）走完流水。
  observation: io_vldout_toRob_valid、io_vldout_pdest、io_vldout_toVecRf_valid/bits、io_vldout_toV0Rf_valid/bits、io_vldS3WakeUp_wen/pdest、io_ldout_toRob_valid。
  comparison: 与独立向量写回模型比较 vldout_toRob/pdest/vecRf 128b/v0Rf 64b/vldS3WakeUp 7b 与 ldout_toRob_valid=0；V0 高 64 位未导出（OBS-7），不计已检查。
- id: C-TRIG-01
  requirement: R-TRIG-01
  stimulus: 配置 csrTrigger 四槽与 enable/debugMode/triggerCanRaiseBpExp，注入匹配/不匹配 vaddr/mask 的 load，含 noQuery 与 isPrf/isVectorUnitStride
    组合。
  observation: io_ldout_toRob_bits_trigger、io_vldout_toRob_bits_trigger、io_ldout_toRob_bits_exceptionVec_3、io_vldout_toRob_bits_exceptionVec_3、io_lqWrite_bits_uop_exceptionVec_3、io_swInstrPrefetch_valid；io_lqWrite
    无 trigger 端口（OBS-12）。
  comparison: 与独立 trigger 匹配模型比较 triggerAction 经 ldout/vldout trigger 与 exceptionVec_3(bp) 的可观察结果；noQuery 4'hF 仅经 ldout/vldout
    trigger 观察，未确认前只记录 reached。
- id: C-NUKE-01
  requirement: R-NUKE-01
  stimulus: S2 发 rar/raw 查询并在 S3 给出 nuke/不 nuke 响应、matchInvalid、csrCtrl_ldldVioCheckEnable 开关。
  observation: io_rarNukeQuery_req_*、io_rawNukeQuery_req_*、io_rarNukeQuery_resp_*、io_rollback_valid/level/bits_*、io_rarNukeQuery_revokeLastCycle/revokeLastLastCycle、io_rawNukeQuery_revokeLastCycle/revokeLastLastCycle。
  comparison: 与独立 nuke/rollback/revoke 规则比较查询字段、rollback valid/level/bits、revokeLastCycle/LastLastCycle，并核对非 cancel 约束与无额外写回。
- id: C-PERF-01
  requirement: R-PERF-01
  stimulus: entrance[5]/[6]、硬件预取/软件预取、异常/uncache/向量、tlb miss、dcache bank conflict/mshr nack 等组合。
  observation: io_prefetchTrainHintS1、io_prefetchTrainHintS2、io_prefetchTrain_valid/bits_*、io_swInstrPrefetch_valid/bits_vaddr、io_perf_0..7_value。
  comparison: 与独立训练/计数定义比较延迟拍位与字段；perf 事件定义未提供，当前仅按 RTL 候选记录 reached，不标 PASS。
- id: C-OBS-01
  requirement: R-OBS-01
  stimulus: 静态观察精度对账（无运行）。
  observation: OBS-1..OBS-13 的端口/宽度/常量与未导出字段。
  comparison: 与 Scala/消费者合同逐项核对；关闭项需独立依据，其余保持 open，不计 PASS。
- id: C-WB-03
  requirement: R-WB-03
  stimulus: 在 S3 拍给出 dcache denied/corrupt/error/ecc_replay 响应并切换 csrCtrl_cacheErrorEnable 与 troubleMaker 条件。
  observation: io_exceptionInfo_bits_exceptionVec_5/19、io_ldout_toRob_bits_exceptionVec_5/19、io_lqWrite_bits_uop_exceptionVec_5/19、io_lqWrite_bits_rep_info_cause_5、io_ldout_toIntRf_valid、io_vldout_toRob_valid、io_lqWrite_valid、io_cancel。
  comparison: 与独立 DCache 错误响应/异常映射合同比较（待提供）；当前按 RTL 候选记录 reached，不标 PASS。
- id: C-REPLAY-03
  requirement: R-REPLAY-03
  stimulus: 拉高 io_specialMode 并令 lqIdx 与 io_lqHeadPtr 相等/不等，beat 位于 S1 拍。
  observation: io_dcache_s1_kill、io_tlb_req_kill、io_sqForward_s1Kill、io_sbufferForward_s1Kill、io_lqWrite_bits_rep_info_cause_3、io_lqWrite_bits_specialModeRequest、io_lqWrite_valid/io_ldout_toRob_valid
    的写回后果。
  comparison: 与独立 specialModeReplay 规则比较 kill/cause_3/写回抑制；规则未确认前只记录 reached。
- id: C-NUKE-02
  requirement: R-NUKE-02
  stimulus: 驱动 io_staNukeQueryReq_0/1 与 io_staS2HeadNukeQueryReq_0/1 的匹配/不匹配 paddr/matchType/robIdx/mask/sqIdx，beat 位于 S1/S2。
  observation: io_lqWrite_bits_rep_info_cause_11、io_lqWrite_bits_rep_info_cause_0..12、io_rarNukeQuery_req_valid、io_rawNukeQuery_req_valid、io_rollback_valid/level、io_lqWrite_valid；内部
    cause_11/fastReplayNukeFirst 经这些导出后果观察。
  comparison: 与独立 StoreUnit nuke 匹配模型比较 cause_11/fastReplayNukeFirst 后果、查询抑制与 rollback；合法域与历史 LSU-MATCHINV-CAUSE-001 未确认前只记录
    reached。
- id: C-PREFETCH-01
  requirement: R-PREFETCH-01
  stimulus: 合法 ldin/replay 带 instrType[2]，覆盖 pftType[0]/[1] 与 pftCoh 组合（硬件预取与软件预取）。
  observation: io_swInstrPrefetch_valid/bits_vaddr、io_prefetchTrainHintS1、io_prefetchTrainHintS2、io_prefetchTrain_valid/bits_*、io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_valid、io_exceptionInfo_valid、io_perf_0..7_value。
  comparison: 与待确认的预取写回合同比较：S2 后无 S3 写回且仅训练预取器；软件预取写回历史 FAIL 未归因前仅记录 reached，不得标 PASS。
```
