
# Arbiter3_StoreStageIO 静态候选审查

## 逐源与待确认事项

本阶段按 `UTProject(action="inspect")` 盘点到的三份真实 RTL/上游源文件逐文件审阅控制、状态、位宽和时序，并对照 `ut_project/docs/spec/design/Arbiter3_StoreStageIO.md`。初始静态假设已在本阶段逐项对照当前有效全量运行 `results/20261226T053220Z-3373ef7c` 的 active 场景与真实端口清单复核：5 项因缺独立合同保留 `unconfirmed`，3 项归父块/集成层 `out-of-domain`，无 `ruled-out` 或 `rtl` 确认；资料模式为 `derive`，独立设计合同缺失，相关要求保持 `inferred` / `open`。全局复核阶段（verification_review_and_summary）已把本文动态证据引用从旧全量 `results/20261226T051134Z-bbc6e10e` 经 `results/20261226T052023Z-c4e55e9a` 更新为当前有效全量 `results/20261226T053220Z-3373ef7c`（验证规格把两个 open gap 行移入 deferred 场景后重新发布全量）；RTL（SHA-256 `5c65300c...`）、原生构建 `1534c380...` 与相关非自检节点未变且全量重跑 PASS，8 个候选状态维持不变。

### Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv

- **控制与状态**：模块无 clk/rst/enable 和时序状态端口（L2-L67），所有输出为当前输入组合函数。L69 `io_in_1_ready = ~io_in_0_valid`；L70 `io_out_valid = io_in_0_valid | io_in_1_valid`；L71 `entrance` 按 `in_0` 优先、其次 `in_1`、否则 bubble `4'h2` 选择。
- **位宽与常量**：输出 21 个 payload 字段在 L72-L136 全部有驱动，宽度与端口声明一致；常量 `3'h1`、`3'h4`、`6'h0`、`5'h0`、`12'h0`、`8'h0`、`50'h0`、`64'h0`、`16'hFFFF` 与目标字段宽度匹配，未见截断或未驱动输出。
- **隔离与门控**：`accessType.isCbo`（L74-L77）、`isCboNoZero`（L78-L81）、`uop.isRVC`（L84-L85）、`ftqPtr.flag`（L86-L89）、`robIdx.flag`（L102-L105）、`robIdx.isFormer`（L110-L113）、`sqIdx.first_flag`（L114-L117）、`sqIdx.second_flag`（L118-L121）在 `in_1` 分支使用 `io_in_1_valid & io_in_1_bits_*` 门控；`uop.exceptionVec_19` 仅来自 `in_0`（L82-L83）；`ssid` 仅在 `in_0_valid=0 && in_1_valid=1` 透传（L134），`storeSetHit` 为 `~in_0_valid & in_1_valid & in_1_bits_storeSetHit`（L135-L136）。这些与设计规格的 inferred/open 规则一致，但门的语义依据本身仍待独立合同确认。
- **缺失输入字段**：端口清单（L3-L43）中 `io_in_1` 无 `accessType.instrType` 与 `uop.exceptionVec_19`，`io_in_0` 无 `ssid` 与 `storeSetHit`；对应输出分别以常量 `3'h1`/`0` 与 `0` 合成（L73、L82-L83、L134-L136）。这是生成端口裁剪还是消费者合同不允许的缺失，静态无法关闭。
- **bubble 载荷**：L73、L131、L133 在双无效时输出 prefetch 常量 `instrType=3'h4`、`size=3'h4`、`mask=16'hFFFF`，其余字段为 0，`entrance=4'h2`。是否为架构合同承诺属于 R-BUBBLE（open）。

### Arbiter3_StoreStageIO/NewStoreUnit.scala

- **仲裁源与优先级**：`StoreUnitS0` 在 L63-L78 注释并构造三个源 `unalignTail`、`scalarIssue`、`prefetchReq`，固定优先级 0/1/2；L128 调用 `arbiter(sources, sink, Some("RequestSources"))`。
- **两路源载荷**：`scalarIssue` 在 L91-L109 赋值，L93 将 `accessType.instrType` 固定为 `InstrType.scalar.U`，L96 赋值整个 `uop := stinUop`（其中包含 `exceptionVec`），L106-L107 赋值 `ssid`/`storeSetHit`；`unalignTail` 在 S1 注入路径 L375-L387、L516-L517 赋值，L386 调用 `DontCareStoreSet()` 且 S1 的 `updateLFSTValid`（L398）排除 `isUnalignTail`，L508-L511 才读取 `ssid`/`storeSetHit`。这为缺失字段是否可接受提供上游线索，但不替代独立消费者合同。
- **prefetch 第三源**：L111-L125 构造 `prefetchReq` 载荷与有效条件 `io.prefetchReq.valid && io.dcacheReq.ready`，L212 回接 `io.prefetchReq.ready`；生成 DUT 却只有两路输入源，第三源被整源消除。
- **不可反压与流水**：L82 `unalignTail <> io.unalignTail`；L147-L154 中 `pipeIn = sink` 且 `pipeIn.ready := !pipeOutValid || pipeOut.ready` 会随父块流水状态变化；但 S1 的 `io.unalignTail` 输出在 L516-L517 只驱动 `valid`/`bits`，源码中未读取其 `ready`。本层 DUT 也没有 `io_in_0_ready` 与 `io_out_ready`，无法在本层观测反压。

### Arbiter3_StoreStageIO/MemBlock.scala

- **arbiter 封装**：L87-L97 的 `arbiter[T]` 例化 `chisel3.util.Arbiter[T](chiselTypeOf(out.bits), in.size)`，按传入 `Seq` 顺序用 `zip` 连接全部 `DecoupledIO`，再把 `arb.io.out` 接到 `out`。优先级顺序依赖 `NewStoreUnit.scala:74-78` 的源顺序和 `chisel3.util.Arbiter` 的固定优先级语义；本叶子的两路行为与之相容，但封装本身未显式约束或断言优先级顺序。
- **prefetch 上游连线**：`MemBlock.scala` L1028 将 `sbuffer.io.store_prefetch(i)` 连接到 `stu.io.prefetchReq`，说明在父块源码层面第三源并非显式 tie-off；其被生成 RTL 消除的确切配置原因需父块生成物或集成合同确认。
- **数据面字段**：`MemBlock.scala` 中 `stu.io.stin`（L1011）等连线负责把标量 store 输入送入 S0；没有发现本 DUT 字段宽度的额外裁剪逻辑，观察精度缺口仍以真实生成端口清单为准。

```yaml
kind: static_review
dut: Arbiter3_StoreStageIO
sources:
  - path: Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv
    review: 已逐项检查 L2-L67 端口、L69-L71 控制优先级与 ready、L72-L136 全部 payload 字段的位宽/门控/常量；无时钟无复位无状态，21 个 payload 字段全部有唯一驱动，常量宽度与目标字段匹配。
  - path: Arbiter3_StoreStageIO/NewStoreUnit.scala
    review: 已检查 StoreUnitS0（L39-L252）的源列表/优先级注释（L63-L78）、两路源载荷赋值（L81-L125）、arbiter 调用（L128）、流水 ready（L147-L154）、unalignTail 回注与 DontCareStoreSet（L375-L387,L516-L517）以及 S1 的 updateLFST 读写位置（L398,L508-L511）。
  - path: Arbiter3_StoreStageIO/MemBlock.scala
    review: 已检查 arbiter 封装（L87-L97）按 Seq 顺序例化 chisel3.util.Arbiter 并连接 Decoupled，以及 stu.io.prefetchReq 与 sbuffer.io.store_prefetch 的连线（L1028）；封装未显式断言优先级顺序，第三源消除原因不在本文件封闭。
candidates:
- id: S-OBS-IN1-EXCV19
  source: Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv
  line: 82
  hypothesis: in_1（scalarIssue）在生成 DUT 中没有 uop.exceptionVec_19 输入端口，选中 in_1 时 io_out_bits_uop_exceptionVec_19 恒为 0；若父块 scalarIssue.bits.uop
    携带 exceptionVec_19=1（NewStoreUnit.scala:96 赋值整个 uop），该异常位会在仲裁边界被丢弃，可能导致消费者缺少异常信息。
  status: unconfirmed
  evidence: 静态端口清单（Arbiter3_StoreStageIO.sv L25-L43）缺 in_1 exceptionVec_19 且 L82-L83 输出只由 in_0 驱动。动态观察：当前有效全量 results/20261226T053220Z-3373ef7c
    的 tests/test_scenario_templates.py::test_scenario_obs（原生 PASS、非自检）执行 S-OBS，在选中 in_1 的 3 组载荷下观察到 io_out_bits_uop_exceptionVec_19
    恒为 0，并核对 in_1 端口缺失；这确认了生成实现表征，但 R-OBS-IN1-FIELDS 仍为 open，缺少独立消费者/父块合同，不能判断该位丢弃是否为缺陷。下一实验：取得父块/消费者接口合同确认 scalarIssue 路径是否需要
    exceptionVec_19，并在合同到位后重启任务复核；合同前保留未确认。
- id: S-OBS-IN1-INSTRTYPE
  source: Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv
  line: 73
  hypothesis: in_1 缺少 accessType.instrType 输入端口，选中 in_1 时输出恒为 3'h1；若消费者需要真实 instrType 或父块 scalar 编码/contract 发生变化，该常量合成可能与合同不符。
  status: unconfirmed
  evidence: 端口清单无 in_1 instrType，L73 输出常量 3'h1（上游 NewStoreUnit.scala:93 赋值为 InstrType.scalar.U）。动态观察：当前有效全量 results/20261226T053220Z-3373ef7c
    的 tests/test_scenario_templates.py::test_scenario_obs（PASS、非自检）执行 S-OBS，选中 in_1 时观察到 io_out_bits_accessType_instrType
    恒为 3'h1 并核对 in_1 无对应输入端口；R-PASSTHROUGH-IN1/M-OBS-IN1-INSTRTYPE 仅按候选常量比较，R-OBS-IN1-FIELDS 仍 open，缺独立消费者合同，无法排除合同要求其他编码。下一实验：取得父块/消费者合同确认
    scalarIssue 的 instrType 常量 3'h1 符合预期；合同前保留未确认。
- id: S-OBS-IN0-SSID-SET
  source: Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv
  line: 134
  hypothesis: in_0（unalignTail）没有 ssid/storeSetHit 输入端口，选中 in_0 时 io_out_bits_ssid 与 io_out_bits_storeSetHit 恒为 0；若消费者需要 unalignTail
    的真实 store-set 信息，这两个字段会被静默置 0。
  status: unconfirmed
  evidence: 端口清单缺 in_0 ssid/storeSetHit，L134-L136 在选中 in_0 时输出 0；上游 NewStoreUnit.scala:386 对 unalignTail 调用 DontCareStoreSet
    且 :398 的 updateLFSTValid 排除 isUnalignTail，支持上游可能不依赖这两个字段，但不替代独立消费者合同。动态观察：当前有效全量 results/20261226T053220Z-3373ef7c 的 tests/test_scenario_templates.py::test_scenario_obs（PASS、非自检）执行
    S-OBS，在选中 in_0 且翻转 in_1 ssid/storeSetHit 时观察到两输出恒为 0，并核对 in_0 端口缺失；R-OBS-IN1-FIELDS 仍 open。下一实验：取得父块/消费者合同确认 unalignTail
    是否无需真实 ssid/storeSetHit；合同前保留未确认。
- id: S-GATE-IN1-FIELDS
  source: Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv
  line: 77
  hypothesis: in_1 路径的 isCbo/isCboNoZero/isRVC/ftqPtr.flag/robIdx.flag/robIdx.isFormer/sqIdx.first_flag/sqIdx.second_flag
    使用 io_in_1_valid & io_in_1_bits_* 形式（L77,L81,L85,L89,L105,L113,L117,L121），在未选中或 in_1 valid=0 时强制为 0；若架构合同要求纯 mux 透传或消费者在
    out_valid=0 时仍读取载荷，该门控可能与合同不一致。
  status: unconfirmed
  evidence: 静态实现形式已核对。动态观察：当前有效全量 results/20261226T053220Z-3373ef7c 的 tests/test_scenario_templates.py::test_scenario_isolation
    与 tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations（均原生 PASS、非自检）在 S-ISOLATION 下对 11 个 gated 字段完成选中
    0/1、未选中为 0 与未选中源翻转不变性比较，确认生成 RTL 实际门控行为一致；但 R-ISOLATION-GATED 仅为 inferred，缺少独立架构合同判断门控是合同义务还是过约束，且消费者在 out_valid=0 的行为无独立合同。下一实验：取得独立设计/消费者合同确认
    valid-gated 语义；合同前保留未确认。
- id: S-BUBBLE-CONST
  source: Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv
  line: 131
  hypothesis: 双无效（in_0_valid=0,in_1_valid=0）时输出固定 prefetch 常量（entrance=4'h2、instrType=3'h4、size=3'h4、mask=16'hFFFF、其余 0）；若架构合同规定
    bubble 载荷为 don't-care 或要求其他默认值，则该常量表征可能被误当作合同义务，或与合同不符。
  status: unconfirmed
  evidence: L73,L131,L133 给出 bubble 常量。动态观察：当前有效全量 results/20261226T053220Z-3373ef7c 的 tests/test_scenario_templates.py::test_scenario_bubble
    与 tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations（均原生 PASS、非自检）在 S-BUBBLE 下以双无效、非默认载荷完成全字段比较，观察到
    out_valid=0、in_1_ready=1、entrance=4'h2 及所述常量，并确认双无效下载荷翻转不改变输出；但 R-BUBBLE 仍为 open、M-BUBBLE-CONTRACT 仍 gap，缺设计 owner/父块合同说明
    bubble 载荷是否属合同承诺。下一实验：取得设计 owner 对 bubble 载荷合同确认后重启任务复核；此前保留未确认，不把常量观察当已确认架构义务。
- id: S-PREFETCH-ELIM
  source: Arbiter3_StoreStageIO/NewStoreUnit.scala
  line: 112
  hypothesis: 源码在 NewStoreUnit.scala:74-78,L111-L128 将 prefetchReq 作为第三仲裁源并声明 valid/ready，但生成 DUT 无 io_in_2_* 端口，第三源被整源消除；若父块在该配置下仍可使
    prefetchReq.valid=1（MemBlock.scala:1028 从 sbuffer.io.store_prefetch 连线），预取请求将没有通路而丢失。
  status: out-of-domain
  evidence: 承接范围：父块 StoreUnitS0/上游生成配置。独立依据：当前生成 DUT 的真实端口清单（Arbiter3_StoreStageIO.sv L2-L67）无 io_in_2_*，本叶合法输入域仅含 in_0/in_1，不能凭空构造第三输入；设计规格责任边界将
    OBS-PREFETCH-ELIM 归父块配置承接，且本工作区缺父块生成网表/配置，无法确认 sbuffer.io.store_prefetch 是否在该配置下恒 0。残余保持：本层不能排除父块配置下 prefetch 请求无通路；下一步由父块集成层取得生成物/配置并在父块层构造
    prefetchReq.valid=1 的合法事务验证。
- id: S-UNALIGN-NO-READY
  source: Arbiter3_StoreStageIO/NewStoreUnit.scala
  line: 82
  hypothesis: S1 在 NewStoreUnit.scala:516-L517 只驱动 io.unalignTail.valid/bits 而不读取其 ready，S0 在 L82 连接 DecoupledIO 且 L147-L154
    的 pipeIn.ready 会随父块流水背压变化；生成 DUT 又省略 io_in_0_ready/io_out_ready，若父块流水满时 unalignTail 有效拍被阻塞，该尾段请求可能被覆盖或丢失。
  status: out-of-domain
  evidence: 承接范围：父块 StoreUnitS0 流水接收与反压逻辑（NewStoreUnit.scala:82,L147-L154,L375-L387,L516-L517）。独立依据：当前生成 DUT 端口清单（Arbiter3_StoreStageIO.sv
    L2-L67）无 io_in_0_ready/io_out_ready，模块纯组合无状态，本层无法观察父块 pipeIn.ready 背压时尾段请求是否被覆盖；设计规格责任边界将 OBS-NO-OUT-READY 与 in_0 不可反压后果归
    StoreUnitS0 承接。当前有效全量 results/20261226T053220Z-3373ef7c 的 S-READY/S-COMB PASS 仅证明本叶无 ready 端口下的组合输出与无历史残留，不证明父块流水保留语义。残余保持：尾段在父块
    stall 时是否被覆盖仍待父块层验证；下一步在父块层构造 unalignHead fire 后接流水 stall 的合法前态并核对尾段接收与保留。
- id: S-ARB-PRIORITY-ORDER
  source: Arbiter3_StoreStageIO/MemBlock.scala
  line: 91
  hypothesis: arbiter 封装例化 chisel3.util.Arbiter 并按传入 Seq 顺序 zip 连接，优先级顺序隐式依赖源 Seq 顺序与 Arbiter 固定优先级实现；若源顺序变化或 Arbiter 语义变化，in_0
    优先与 in_1_ready=~in_0_valid 的契约可能被破坏。
  status: out-of-domain
  evidence: 承接范围：父块 StoreUnitS0 集成源顺序（NewStoreUnit.scala:74-L78,L128）与 chisel3.util.Arbiter 库版本配置；MemBlock.scala:87-L97 封装无显式优先级断言，本任务无独立库版本合同。独立依据与当前动态证据：当前生成
    DUT 是显式两路组合优先级逻辑（Arbiter3_StoreStageIO.sv L69-L71），其 S-PRIORITY 已由当前有效全量 results/20261226T053220Z-3373ef7c 的 tests/test_scenario_templates.py::test_scenario_priority、tests/test_basic_api.py::test_basic_api_priority_in0、tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations（均原生
    PASS、非自检）穷举 4 种 valid 组合比较 out_valid/entrance，S-READY 已由 tests/test_scenario_templates.py::test_scenario_ready 与随机节点比较
    ready=~in_0_valid；R-PRIORITY/R-READY-BACKPRESSURE 当前依据仍为 inferred，且上述结果只覆盖本叶当前生成物，不能证明父块源顺序或 Arbiter 库语义未被替换。残余保持：父块集成顺序与库版本未验证；下一步取得父块生成物/库版本清单并在父块层确认源顺序与
    Arbiter 配置。
```

## 动态复核结论与后续实验

本阶段对 8 个候选逐项复核合法可达性、独立要求与当前有效证据；未新增仿真，引用当前有效全量运行 `results/20261226T053220Z-3373ef7c`（种子 112514，15 个节点全部原生 PASS，含 8 个 active 场景的非自检节点）。证据仅覆盖本叶当前生成物；资料模式仍为 `derive`，没有独立已确认合同，不能把实测结果升级为已确认硬件通过，也没有候选满足 `rtl` 根因确认条件。

- **保持 `unconfirmed`（缺独立合同，不能证明常量/门控/缺端口符合消费者语义）**：
  1. `S-OBS-IN1-EXCV19` / `S-OBS-IN1-INSTRTYPE` / `S-OBS-IN0-SSID-SET`：已由 `tests/test_scenario_templates.py::test_scenario_obs` 在 S-OBS 中观察到所述常量与缺失端口，但 R-OBS-IN1-FIELDS 为 open、M-OBS-CONSUMER-CONTRACT 为 gap；需父块/消费者合同确认 `in_1.instrType=3'h1`、`in_1.exceptionVec_19=0` 与 `in_0.ssid/storeSetHit=0` 是否可接受。
  2. `S-GATE-IN1-FIELDS`：已由 `test_scenario_isolation` 与随机节点完成 11 个 gated 字段的选中/未选中与翻转比较，但 R-ISOLATION-GATED 仅为 inferred；需独立架构合同确认 valid-gated 是义务还是过约束。
  3. `S-BUBBLE-CONST`：已由 `test_scenario_bubble` 与随机节点观察到双无效常量载荷，但 R-BUBBLE 为 open、M-BUBBLE-CONTRACT 为 gap；需设计 owner 确认 bubble 载荷合同。
- **`out-of-domain`（本叶不负责，残余仍需父块/集成层承接）**：
  4. `S-PREFETCH-ELIM`：生成 DUT 无 `io_in_2_*`（`Arbiter3_StoreStageIO.sv#L2-L67`），本叶合法输入域无法构造第三源；由父块 `StoreUnitS0` 生成配置与 `MemBlock.scala:1028` 的上游连线承接，需父块生成物/配置确认 `store_prefetch` 是否恒 0。
  5. `S-UNALIGN-NO-READY`：本叶无 `io_in_0_ready/io_out_ready` 且纯组合无状态；由父块 `StoreUnitS0` 流水接收与反压（`NewStoreUnit.scala:82,L147-L154,L375-L387,L516-L517`）承接，需在父块层构造 unalignHead fire 后接流水 stall 的合法前态。
  6. `S-ARB-PRIORITY-ORDER`：本叶当前两路优先级与 ready 公式已由 S-PRIORITY/S-READY 的上述原生 PASS 节点穷举比较（依据仍为 inferred），但父块源顺序与 `chisel3.util.Arbiter` 版本配置不在本叶封闭，需父块生成物/库版本清单确认。

无候选记录为 `ruled-out` 或 `rtl`：本任务资料模式为 `derive`，所有 requirement 仍为 inferred/open，缺少已确认 requirement 与能区分合同语义的独立反证；也没有真实 FAIL 和满足 `guide_doc/ut_waveform.md` 的失败波形证据。
