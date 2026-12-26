
# LoadUnitS1 设计规格

## 范围与来源

本规格描述独立 DUT `LoadUnitS1`（顶层模块 `LoadUnitS1`，源文件 `LoadUnitS1/LoadUnitS1.sv`，
实例化真实子模块 `MemTrigger` 于 `LoadUnitS1/MemTrigger.sv`，文件清单见 `LoadUnitS1/filelist.f`）。
本次输入盘点由 `UTProject(action="inspect")` 与 `scaffold` 生成，原件记录在
`ut_project/results/input_inventory.json`：RTL 指纹为 `LoadUnitS1/LoadUnitS1.sv`
(`79241fa8…`)、`LoadUnitS1/MemTrigger.sv` (`e4af77a4…`)、`LoadUnitS1/NewLoadUnit.scala`
(`02e66167…`)；工程入口为 `env/__init__.py`、`tests/`，测试台名 `loadunits1`。

输入资料来自启动时提供且本轮未改动的工作区文件：`LoadUnitS1/design__load-s1.md`（S1 职责与
语义整理）、`LoadUnitS1/design__README.md`、`LoadUnitS1/verification__README.md` 和上述 RTL 与
源码片段。这些说明由验证侧依据生成 RTL 与固定源码整理，**未声明设计 owner 批准**，且 `inspect`
的 `documents` 为空、`document_mode=derive`，因此本规格中所有需求保持 `inferred` 或 `open`，
不把 RTL、源码或验证侧摘要当作独立正确性证明；取得设计负责人确认后再升级依据状态。

本阶段（dut_function_understanding）对照真实 RTL、`NewLoadUnit.scala` 的 `LoadUnitS1` 定义、
`MemTrigger.sv` 真实子模块与全部公开端口，补全行为语义、合法前提、观察、时序与上下游责任，
并记录源码语义与生成端口之间的裁剪/缺失观察（见“观察精度与缺口”），不以现有端口缩小要求。

### 行为族归属与未分类来源

下方 `behavior_groups` 的 15 个行为族（G-KILL、G-TLB、G-EXC、G-TRIG、G-BP、G-KILLPATH、
G-SPECIAL、G-TLBREQKILL、G-TAIL、G-REPLAY、G-NUKE、G-META、G-PREF、G-REG、G-LEGAL）覆盖全部
22 条 `requirements`（S1-KILL…S1-LEGAL，含按独立承诺拆分出的 S1-REDIR-PIPE、S1-PADDR、
S1-TAIL-PASS、S1-NUKE-CAUSE/S1-NUKE-FAST、S1-PERF，以及复核补齐的 S1-PIPEOUT-PASS），每条
要求至少归属一个行为族，且没有使用“其他”兜底。
来源逐项归属核对如下：

| 来源 | 归属状态 | 说明 |
|---|---|---|
| `LoadUnitS1/design__load-s1.md#1` | 已归类 G-LEGAL、G-REG | 模块职责、无 ready 每拍推进 |
| `LoadUnitS1/design__load-s1.md#2` | 已归类 G-KILL | 三级 redirect kill、level/isFormer/ring 年龄与采样相位 |
| `LoadUnitS1/design__load-s1.md#3` | 已归类 G-TLB | TLB 合并、双端口 paddr、fullva/pbmt/gpaddr/excp |
| `LoadUnitS1/design__load-s1.md#4` | 已归类 G-EXC、G-TRIG、G-BP | 异常与 load trigger；bp 动作集合冲突留 open |
| `LoadUnitS1/design__load-s1.md#5` | 已归类 G-KILLPATH、G-SPECIAL、G-TLBREQKILL | kill 集合差异与 special；后两项冲突留 open |
| `LoadUnitS1/design__load-s1.md#6` | 已归类 G-TAIL | tail 注入；mask 文档描述与公式冲突在 G-TAIL 留待确认 |
| `LoadUnitS1/design__load-s1.md#7` | 已归类 G-REPLAY、G-NUKE | replay 判定；nuke 槽范围与 matchType 冲突留 open |
| `LoadUnitS1/design__load-s1.md#8` | 已归类 G-META、G-PREF | dataPathMeta、forward paddr 与预取提示 |
| `LoadUnitS1/design__load-s1.md#9` | 已归类 G-REG、G-RESET | 输出寄存器、透传字段、空拍保持、perf 与复位范围 |
| `LoadUnitS1/design__load-s1.md#10` | 已归类对应 G-* | 语义功能点与 requirements 逐项对应 |
| `LoadUnitS1/design__load-s1.md#11` | 未分类（引用清单） | 指向 `docs/spec/design/contracts/load-trigger.md`，该文件不在本次工作区输入中，作为未提供来源留项 |
| `LoadUnitS1/design__README.md`、`LoadUnitS1/verification__README.md` | 未分类（上下文/元数据） | 仅提供工程范围、真实层次与基线元数据，不含独立 DUT 行为条款 |
| `LoadUnitS1/NewLoadUnit.scala`、`LoadUnitS1/LoadUnitS1.sv`、`LoadUnitS1/MemTrigger.sv` | 已归类对应 G-* | 作为 inferred 来源写入行为族与 requirements；不构成 confirmed 独立依据 |

未确认/冲突留项（S1-BP、S1-SPECIAL、S1-TLBREQKILL、S1-NUKE-CAUSE、S1-NUKE-FAST、S1-LEGAL）保持 open，并在对应
`requirements.next_action` 与“待用户确认项”列明；端口裁剪与观察缺口见“观察精度与缺口”，不在
行为族中省略或改写为不适用。本阶段只建立分组与责任，不定义具体激励代码。

### 真实实例层次与子模块连接

```text
LoadUnitS1（top，LoadUnitS1/LoadUnitS1.sv）
└── loadTrigger : MemTrigger（真实 RTL 子模块，LoadUnitS1/MemTrigger.sv）
```

`MemTrigger` 是真实子模块，不得用 Python 模型替换后宣称硬件组合通过。实际端口连接
（`LoadUnitS1/LoadUnitS1.sv#L707-L748`）：

- `fromCsrTrigger.tdataVec_0..3_{matchType,select,timing,action,chain,load,tdata2}`、
  `tEnableVec_0..3`、`debugMode`、`triggerCanRaiseBpExp` 直接来自 `io_csrTrigger_*`。
- `fromLoadStore.vaddr` 来自 `io_tlbResp_bits_fullva[49:0]`，**不是** `io_pipeIn_bits_vaddr`。
- `fromLoadStore.mask` 来自 `io_pipeIn_bits_mask`。
- `fromLoadStore.isVectorUnitStride` = `io_pipeIn_bits_accessType_instrType[1] &
  (io_pipeIn_bits_uop_fuOpType[6:5] == 2'h0)`（源码 L649 的 `accessType.isVector() &&
  VlduType.isUnitStride(fuOpType)` 的生成 RTL 映射，编码定义未随附）。
- `isPrf` = `io_pipeIn_bits_accessType_instrType[2]`。
- `toLoadStore.triggerAction` 为内部线网；`triggerAction = noQuery ? 4'hF : MemTrigger 输出`
  （RTL L462-L463）。
- 生成 `MemTrigger` 只输出 `triggerAction`；源码中的 `triggerVaddr`/`triggerMask` 输出在生成
  子模块中不存在（见观察精度缺口 OBS-VEC）。

### 参数与版本

- 生成 RTL 的 `LoadUnitS1` 与 `MemTrigger` 模块没有显式 parameter，接口位宽为固定值（见端口表）。
- 文档基线标识不一致：`verification__README.md` 写 `public-9b0eeb0a5`，`design__README.md` 的
  2026-11-16 身份核对写 `public-a0c2a26cb`，历史证据绑定 `e716c7658`/`893e1580…`。这些仅为文档
  元数据，不作为本次 DUT 身份；本轮可操作身份以 `input_inventory.json` 的 RTL 文件指纹为准。

### 时钟、复位与采样相位

- 时钟：`clock` 上升沿驱动全部寄存器；没有时钟使能端口。
- 复位：`reset` 为高有效异步复位，出现在 `always @(posedge clock or posedge reset)` 敏感表
  （RTL L450-L461）。它只清 `redirectNext_valid_last_REG`、`redirectNextNext_valid_last_REG`、
  `pipeOutValid` 为 0。`pipeOutBits_*`、`redirectNext_bits_*`、`redirectNextNext_bits_*`、
  `io_perf_0_value_REG*`、`io_perf_1_value_REG*` 均无复位；复位不改变它们的值。
- 初始块（RTL L608-L706）仅在 `ENABLE_INITIAL_REG_` 且 `RANDOMIZE_REG_INIT` 下随机初始化；
  未定义这些宏时 payload 与 perf 寄存器在首次写入前无初值（X/未初始化）。构建与运行必须固定
  初始化语义，检查器不得在无有效写历史时比较 payload。
- 采样相位：组合输出（`tlbReqKill`、`tlbPAddr`、`dcachePAddr`、`dcacheKill`、forward kill/paddr、
  `dataPathMeta*`、`unalignTail*`、`prefetchTrainHint`、`swInstrPrefetch*`）使用当拍输入和边沿后
  的 `redirectNext/NextNext` 寄存器；寄存器更新（`pipeOutValid`、`pipeOutBits_*`、`redirectNext*`、
  `redirectNextNext*`、`perf*`）使用边沿前的 `kill` 与当拍输入。验证环境须同时记录边沿前输入与
  边沿后组合输出，不得混用相位。
- 生成顶层没有 `pipeIn.ready`、`pipeOut.ready`、`tlbResp.ready` 端口；源码中 `io_pipeIn.ready =
  !pipeOutValid || kill || pipeOut.ready`、`io.tlbResp.ready := true.B`。生成 RTL 的
  `pipeOutValid <= ~kill & pipeIn.valid` 等价于父层固定 `pipeIn.ready=1`、`pipeOut.ready=1` 的
  行为（推断）。唯一保留的 ready 是输入 `io_unalignTail_ready`，仅组合影响 `shouldFastReplay`，
  不形成反压状态或完成义务。

### 端口方向、位宽与生产者/消费者边界

以下清单逐项核对 `LoadUnitS1/LoadUnitS1.sv#L46-L314` 的实际端口；没有握手端口的接口不虚构
`valid/ready` 义务。

| 接口/端口 | 方向 | 位宽 | 生产者/消费者 | 语义与备注 |
|---|---|---|---|---|
| `clock` | input | 1 | 环境时钟 | 上升沿；无时钟使能 |
| `reset` | input | 1 | 环境复位 | 高有效异步复位，仅清 3 个 valid 寄存器 |
| `io_pipeIn_valid` | input | 1 | S0（上游） | 有效位；无 ready 握手；每拍消费 |
| `io_pipeIn_bits_entrance` | input | 8 | S0 | 入口编码；bit0 用于 redirectNextNext kill 门控，bit6/bit5 用于 prefetchTrainHint（编码映射为推断） |
| `io_pipeIn_bits_accessType_instrType` | input | 3 | S0 | [1] 向量、[2] prf/软件预取相关 |
| `io_pipeIn_bits_accessType_pftType` | input | 2 | S0 | [1][0] 用于 isSwInstrPrefetch；[1] 用于 tlbReqKill 扩展项 |
| `io_pipeIn_bits_accessType_pftCoh` | input | 1 | S0 | 透传到 pipeOut 与 tail |
| `io_pipeIn_bits_uop_exceptionVec_{23,19,15,7,6}` | input | 5×1 | S0 | 仅这些异常位可输入并透传；3/5/13/21 由本层生成，无输入端口 |
| `io_pipeIn_bits_uop_isRVC` | input | 1 | S0 | 透传 |
| `io_pipeIn_bits_uop_ftqPtr_flag/value` | input | 1/6 | S0 | 透传 |
| `io_pipeIn_bits_uop_ftqOffset` | input | 5 | S0 | 透传 |
| `io_pipeIn_bits_uop_fuOpType` | input | 12 | S0 | [3:1]/[3] 用于 tail mask；[6:5] 用于 isVectorUnitStride；整字段透传 |
| `io_pipeIn_bits_uop_rfWen/fpWen/vecWen/v0Wen` | input | 4×1 | S0 | 透传；fpWen 另用于 dataPathMeta |
| `io_pipeIn_bits_uop_pdest` | input | 8 | S0 | 透传 |
| `io_pipeIn_bits_uop_robIdx_flag/value/isFormer` | input | 1/8/1 | S0 | kill 匹配、nuke 年龄判定、透传 |
| `io_pipeIn_bits_uop_storeSetHit` | input | 1 | S0 | fastReplayNukeFirst 门控与透传 |
| `io_pipeIn_bits_uop_waitSqIdx_{first_flag,second_flag,value}` | input | 1/1/6 | S0 | fastReplayNukeFirst 比较与透传 |
| `io_pipeIn_bits_uop_loadWaitBit/loadWaitStrict` | input | 2×1 | S0 | 透传 |
| `io_pipeIn_bits_uop_lqIdx_flag/value` | input | 1/7 | S0 | specialModeReplay 比较与透传 |
| `io_pipeIn_bits_uop_sqIdx_{first_flag,second_flag,value}` | input | 1/1/6 | S0 | 透传 |
| `io_pipeIn_bits_vaddr` | input | 50 | S0 | pipeOut/swInstrPrefetch/tail vaddr 来源；不用于 trigger vaddr |
| `io_pipeIn_bits_fullva` | input | 64 | S0 | 仅用于 tail fullva 下一行计算；pipeOut.fullva 来自 tlbResp.fullva |
| `io_pipeIn_bits_size` | input | 3 | S0 | 透传；不用于 tail mask 计算 |
| `io_pipeIn_bits_mask` | input | 16 | S0 | 透传、tail 原始 mask、MemTrigger mask、nuke mask 匹配 |
| `io_pipeIn_bits_paddr` | input | 48 | S0 | noQuery 时 bypass 无效的回退 paddr；tail paddr 透传原值 |
| `io_pipeIn_bits_noQuery` | input | 1 | S0 | paddr 选择、tlbHit 排除、triggerAction 强制 F、cause_11 门控 |
| `io_pipeIn_bits_align` | input | 1 | S0 | 透传 pipeOut；tail 无此输出端口 |
| `io_pipeIn_bits_unalignHead` | input | 1 | S0 | tail 注入 valid、dataPathMeta.isUnalignHead、pipeOut 透传 |
| `io_pipeIn_bits_mshrId` | input | 4 | S0 | 透传 pipeOut 与 tail |
| `io_pipeIn_bits_replayQueueIdx` | input | 6 | S0 | 透传 pipeOut 与 tail |
| `io_pipeIn_bits_uncacheReplay` | input | 1 | S0 | dataPathMeta NC/MMIO 判定与透传 |
| `io_pipeIn_bits_ncReplay` | input | 1 | S0 | dataPathMeta NC/MMIO 判定与透传 |
| `io_redirect_valid` | input | 1 | 父层 redirect | 当前拍 redirect 有效 |
| `io_redirect_bits_level` | input | 1 | 父层 redirect | level=1 同 entry 精确匹配；level=0 仅 ROB index |
| `io_redirect_bits_robIdx_flag/value/isFormer` | input | 1/8/1 | 父层 redirect | kill 匹配身份 |
| `io_specialMode` | input | 1 | 父层控制 | 与 lqHeadPtr 共同产生 specialModeReplay |
| `io_lqHeadPtr_flag/value` | input | 1/7 | LQ | 与 pipeIn.lqIdx（8 位含 flag）比较 |
| `io_tlbResp_valid` | input | 1 | TLB | 参与 tlbHit/tlbMiss/扩展 kill 抑制；源码断言要求 pipeIn.valid & ~noQuery 时为 1 |
| `io_tlbResp_bits_paddr_0/paddr_1` | input | 48/48 | TLB | paddr 选择、dcachePAddr；不依赖 valid 直接参与组合 |
| `io_tlbResp_bits_gpaddr_0` | input | 64 | TLB | 透传 pipeOut.gpaddr（源码 selectPAddr 的 traceRTL 分支无端口） |
| `io_tlbResp_bits_fullva` | input | 64 | TLB | pipeOut.fullva、MemTrigger vaddr[49:0] |
| `io_tlbResp_bits_pbmt_0` | input | 2 | TLB | 仅 tlbHit 时取用，否则 0 |
| `io_tlbResp_bits_miss` | input | 1 | TLB | tlbMiss、perf_1（不经 valid 门控）、tlbAccessResult |
| `io_tlbResp_bits_fastMiss` | input | 1 | TLB | tlbReqKill 扩展项抑制条件 |
| `io_tlbResp_bits_isForVSnonLeafPTE` | input | 1 | TLB | 透传 pipeOut |
| `io_tlbResp_bits_excp_0_vaNeedExt/isHyper` | input | 2×1 | TLB | 透传 pipeOut.tlbException_* |
| `io_tlbResp_bits_excp_0_gpf_ld/pf_ld/af_ld` | input | 3×1 | TLB | 仅在 tlbHit 时置 gpf/pf/af |
| `io_uncacheBypassResp_valid/bits_paddr` | input | 1/48 | uncache/bypass | noQueryPAddr 选择；源码断言要求 uncacheReplay 且未 kill 时 valid=1 |
| `io_unalignTail_ready` | input | 1 | S0（tail 接收方） | 仅组合影响 shouldFastReplay；无状态握手 |
| `io_staNukeQueryReq_0/1_valid` | input | 2×1 | StoreUnit | 槽 0/1 查询有效 |
| `io_staNukeQueryReq_0/1_bits_robIdx_{flag,value,isFormer}` | input | 2×(1/8/1) | StoreUnit | 年龄判定 |
| `io_staNukeQueryReq_0/1_bits_sqIdx_{first_flag,second_flag,value}` | input | 2×(1/1/6) | StoreUnit | fastReplayNukeFirst 的 8 位 SQ 身份比较 |
| `io_staNukeQueryReq_0/1_bits_paddr` | input | 2×48 | StoreUnit | cause_11 地址匹配（matchType==2 用 [47:6]，否则 [47:4]） |
| `io_staNukeQueryReq_0/1_bits_mask` | input | 2×16 | StoreUnit | cause_11 掩码交集非零 |
| `io_staNukeQueryReq_0/1_bits_matchType` | input | 2×2 | StoreUnit | 仅 staNukeQueryReq 槽有该端口 |
| `io_staS2HeadNukeQueryReq_0/1_valid` | input | 2×1 | StoreUnit S2Head | 槽 0/1 查询有效 |
| `io_staS2HeadNukeQueryReq_0/1_bits_robIdx_{flag,value,isFormer}` | input | 2×(1/8/1) | StoreUnit S2Head | 年龄判定 |
| `io_staS2HeadNukeQueryReq_0/1_bits_sqIdx_{first_flag,second_flag,value}` | input | 2×(1/1/6) | StoreUnit S2Head | fastReplayNukeFirst 身份比较 |
| `io_staS2HeadNukeQueryReq_0/1_bits_paddr/mask` | input | 2×48/2×16 | StoreUnit S2Head | cause_11 地址固定按 [47:4] 与掩码交集；无 matchType 端口 |
| `io_csrTrigger_tdataVec_0..3_{matchType,select,timing,action,chain,load}` | input | 4×(2/1/1/4/1/1) | CSR | MemTrigger 四槽配置 |
| `io_csrTrigger_tdataVec_0..3_tdata2` | input | 4×64 | CSR | 地址/掩码比较目标 |
| `io_csrTrigger_tEnableVec_0..3` | input | 4×1 | CSR | 槽使能 |
| `io_csrTrigger_debugMode` | input | 1 | CSR | 为 1 时禁止 trigger 命中 |
| `io_csrTrigger_triggerCanRaiseBpExp` | input | 1 | CSR | action==0 命中时是否升级为 4'hA |
| `io_pipeOut_valid` | output | 1 | S2/下游 | 寄存器输出 `~kill & pipeIn.valid`，异步复位清 0 |
| `io_pipeOut_bits_entrance/accessType_*` | output | 8/(3/2/1) | S2 | 寄存器透传 |
| `io_pipeOut_bits_uop_exceptionVec_{23,21,19,15,13,7,6,5,3}` | output | 9×1 | S2/ROB | 21=gpf、13=pf、5=af、3=bp 生成；23/19/15/7/6 透传；其余位无端口 |
| `io_pipeOut_bits_uop_trigger` | output | 4 | S2/ROB | 生成 triggerAction（noQuery 时为 F） |
| `io_pipeOut_bits_uop_*`（isRVC/ftqPtr/ftqOffset/fuOpType/rfWen/fpWen/vecWen/v0Wen/pdest/robIdx/storeSetHit/waitSqIdx/loadWaitBit/loadWaitStrict/lqIdx/sqIdx） | output | 见 RTL L110-L133 | S2 | 逐字段寄存器透传，无裁剪（除 exceptionVec 子集） |
| `io_pipeOut_bits_vaddr/size/mask/align/unalignHead` | output | 50/3/16/1/1 | S2 | 透传 pipeIn |
| `io_pipeOut_bits_fullva/gpaddr` | output | 64/64 | S2 | 来自 tlbResp.fullva/gpaddr_0 |
| `io_pipeOut_bits_paddr` | output | 48 | S2 | 合并后 paddr |
| `io_pipeOut_bits_tlbAccessResult` | output | 3 | S2 | noQuery?1 : tlbHit?2 : 4 |
| `io_pipeOut_bits_tlbException_vaNeedExt/isHyper` | output | 2×1 | S2 | tlbResp.excp_0_* |
| `io_pipeOut_bits_pbmt` | output | 2 | S2 | tlbHit ? tlbResp.pbmt_0 : 2'h0 |
| `io_pipeOut_bits_isForVSnonLeafPTE` | output | 1 | S2 | tlbResp.isForVSnonLeafPTE |
| `io_pipeOut_bits_replayQueueIdx/uncacheReplay/ncReplay` | output | 6/1/1 | S2 | 透传 pipeIn |
| `io_pipeOut_bits_cause_11/specialModeReplay/fastReplayNukeFirst/shouldFastReplay` | output | 4×1 | S2/S3 | 本层计算并寄存器输出 |
| `io_tlbReqKill` | output | 1 | TLB | kill \| specialModeReplay \| swPrefetch 扩展项（见 S1-TLBREQKILL） |
| `io_tlbPAddr` | output | 48 | TLB | noQueryPAddr（仅 no-translate 路径） |
| `io_dcachePAddr` | output | 48 | DCache | noQuery ? noQueryPAddr : tlbResp.paddr_1 |
| `io_dcacheKill` | output | 1 | DCache | killDCache |
| `io_storeForwardReq_paddr/io_mshrForwardReq_paddr/io_tldForwardReq_paddr` | output | 3×48 | SQ/MSHR/TLD forward | 均为合并后 paddr；无 mshr/tld forward kill 输出端口 |
| `io_sqForwardKill/io_sbufferForwardKill` | output | 2×1 | SQ/Sbuffer forward | 均为 killDCache |
| `io_uncacheForwardKill` | output | 1 | uncache forward | 等于 kill |
| `io_dataPathMeta_valid` | output | 1 | DataPath | pipeIn.valid & ~kill |
| `io_dataPathMeta_bits_bankOffset/fuOpType/fpWen` | output | 4/12/1 | DataPath | paddr[3:0] / pipeIn.fuOpType / pipeIn.fpWen |
| `io_dataPathMeta_bits_isNCReplay/isMMIOReplay/isUnalignHead` | output | 3×1 | DataPath | uncacheReplay&ncReplay / uncacheReplay&~ncReplay / unalignHead |
| `io_unalignTail_valid` | output | 1 | S0 | pipeIn.valid & unalignHead，不受 kill 门控 |
| `io_unalignTail_bits_accessType_*` | output | 3/2/1 | S0 | 透传 pipeIn |
| `io_unalignTail_bits_uop_exceptionVec_{23,19,15,7,6}` | output | 5×1 | S0 | 仅透传子集；无 3/5/13/21 |
| `io_unalignTail_bits_uop_*`（isRVC/ftqPtr/ftqOffset/fuOpType/rfWen/fpWen/vecWen/v0Wen/pdest/robIdx/storeSetHit/waitSqIdx/loadWaitBit/loadWaitStrict/lqIdx/sqIdx） | output | 见 RTL L205-L228 | S0 | 逐字段透传 pipeIn |
| `io_unalignTail_bits_vaddr/fullva/mask` | output | 50/64/16 | S0 | 下一行地址与溢出字节掩码 |
| `io_unalignTail_bits_paddr/mshrId/replayQueueIdx/uncacheReplay/ncReplay` | output | 48/4/6/1/1 | S0 | 透传 pipeIn 原值（paddr 为未翻译值） |
| `io_prefetchTrainHint` | output | 1 | 预取器 | 见 S1-PREF |
| `io_swInstrPrefetch_valid/bits_vaddr` | output | 1/50 | 预取器 | 软件预取 valid 与 pipeIn.vaddr |
| `io_perf_0_value/io_perf_1_value` | output | 6/6 | 父层性能 | 仅 bit0 为两拍延迟脉冲，bits[5:1] 恒 0（见 OBS-PERF） |

### 合法输入域与接口假设

- 无 `ready` 握手：生成顶层每拍推进；`pipeIn.valid=0` 时 `kill=1`，`pipeOutValid` 下一拍为 0，组合
  kill 类输出为 1，但 payload 寄存器保持旧值。`unalignTail_ready` 仅影响 `shouldFastReplay`。
- 源码断言（`LoadUnitS1/NewLoadUnit.scala#L638`）：`!(pipeIn.valid && !tlbResp.valid && !noQuery)`，
  即 `pipeIn.valid=1 & noQuery=0` 时必须 `tlbResp.valid=1`。生成 RTL 无此断言，环境须按合法域构造。
- 源码断言（`LoadUnitS1/NewLoadUnit.scala#L798-L799`）：`!(pipeIn.valid && in.isUncacheReplay()) ||
  kill || uncacheBypassResp.valid`，即 uncacheReplay 且未被 kill 的 pipeIn 必须伴随
  `uncacheBypassResp.valid=1`（`isUncacheReplay()` 与 `uncacheReplay` 端口的映射为推断）。
- 生成 RTL 没有源码 `io.kill` 输入、`pipeIn.ready`/`pipeOut.ready`/`tlbResp.ready` 端口、
  `debugInfo`、`mshrForwardKill`/`tldForwardKill`、`vecVaddrOffset`/`vecTriggerMask`、
  `uop.perfDebugInfo`、`uop.cause`（除 cause_11）、`tracertlInfo` 等；相关行为不能按现有端口缩小，
  详见观察精度缺口。
- 输入合法域中未由权威输入确认的部分：`pftType`/`instrType`/`fuOpType` 非标准组合、
  `matchType=1`（MemTrigger 三个分支均不命中）、trigger 四槽链式/时序组合、ring 指针回绕、
  `entrance` 非标准编码、ROB/LQ/SQ 年龄边界、prf 与 vector unit-stride 的 producer 可达性。
  端口压力样本不得冒充生产可达性证明。
- 复位为高有效异步复位；释放沿与时钟同步关系未规定。payload/perf 寄存器无复位且初始块受宏
  控制，环境必须固定初始化语义并在首次有效写前不比较 payload。

### 主要风险与资料冲突

以下冲突保留两侧证据，不按单侧实现改平；相关要求维持 `open`，确认前不得计入通过。

1. **`bp` 触发动作集合**：`design__load-s1.md#4` 写 `bp = (triggerAction == 0)`；RTL L464 写
   `bp = triggerAction == 4'h0 | 4'hA | 4'h1`。生成 `MemTrigger` L143-L155 只输出 `4'h1`、
   `4'hA`、`4'hF`，从不输出 `4'h0`：按生成 RTL，`bp` 等价于 `triggerAction ∈ {1, A}`（即任一
   trigger 命中且动作生效），而按文档公式 `bp` 恒为 0。源码 L654 调用
   `TriggerAction.isBreakpoint(triggerAction)`，其定义不在工作区，无法独立确认。
2. **`specialModeReplay` 比较字段**：`design__load-s1.md#5` 写 `pipeIn.robIdx != robHeadPtr`；
   源码 L617 与 RTL L364-L367 均为 `specialMode & {lqIdx_flag, lqIdx_value} != {lqHeadPtr_flag,
   lqHeadPtr_value}`，DUT 无 `robHeadPtr` 端口。冲突为文档对（源码+RTL）；权威语义仍待确认。
3. **`io_tlbReqKill` 扩展项**：`design__load-s1.md#5` 写 `kill | specialRequest`；源码 L758 写
   `kill | specialModeReplay | swPrefetchGpaKill`，其中 `swPrefetchGpaKill = accessType.isSwPrefetch()
   && !tlbFastMiss`、`tlbFastMiss = pipeIn.valid && tlbResp.valid && tlbResp.bits.fastMiss`（L615-L616）；
   RTL L809-L812 写 `kill | specialModeReplay | (instrType[2] & pftType[1] & ~(pipeIn.valid &
   tlbResp.valid & tlbResp.fastMiss))`。源码与 RTL 结构一致（`isSwPrefetch()` 编码映射为推断）；
   文档缺该项，权威要求待确认。注意 RTL 扩展项不含 `pftType[0]` 且不受 `pipeIn.valid` 门控。
4. **nuke 查询槽范围与 S2Head matchType**：`design__load-s1.md#7` 的 `cause_11`/`fastReplayNukeFirst`
   只列 `nuke0/nuke1`；源码 L689 与 RTL L535-L597 均纳入 `staS2HeadNukeQueryReq_0/1`。此外源码 L692
   对全部 4 个请求调用 `nukePAddrMatch(req.paddr, req.matchType, paddr)`，而 RTL 对 S2Head 槽固定
   使用 `paddr[47:4]` 比较（S2Head 端口无 `matchType`），与 staNukeQueryReq 槽按 `matchType==2 ?
   [47:6] : [47:4]` 不同；`nukePAddrMatch` 定义不在工作区。
5. **tail mask 文档描述**：`design__load-s1.md#6` 写 tail mask “低 4 位恒 0、bit15 恒 0”；RTL
   L377-L386、L868 计算 `mask = ((base << vaddr[3:0]) >> 16) & 0x7FFF`，只保证 bit15 恒 0，低 4 位
   可为非零（例：8 字节访问在 `vaddr[3:0]=12` 时溢出掩码为 `0x000F`；2 字节在 `vaddr[3:0]=15` 时
   为 `0x0001`）。源码 L676 为 `genVWmask128(vaddr, LSUOpType.size(fuOpType)) >> DCacheVWordBytes`，
   与 RTL 公式结构一致（`LSUOpType.size` 编码映射为推断）。
6. **redirect level=1 的 isFormer 描述**：`design__load-s1.md#2` 文字写 level=1“允许 isFormer 不同则
   同样命中”，但同节公式与 RTL L342-L361 的 level=1 项要求 `pipeIn.isFormer == r.isFormer`；同 entry
   不同 isFormer 只在 `pipeIn.isFormer=0 & r.isFormer=1` 的第三项命中（与 level 无关）。源码
   L604-L606 调用 `robIdx.needFlush(redirect)`，其定义不在工作区。
7. **源码语义与生成端口裁剪差异**（详见观察精度表）：源码 `io.kill` 输入、ready 端口、
   `debugInfo`、`mshrForwardKill`/`tldForwardKill`、`vecVaddrOffset`/`vecTriggerMask`、
   `uop.perfDebugInfo`/`uop.cause`/`tracertlInfo`、`exceptionVec` 其余位、tail 的
   `entrance/size/align/unalignHead/noQuery/readWholeBank`、`MemTrigger.triggerVaddr/triggerMask`
   在生成顶层无对应端口；`perf_0/1_value` 在 RTL 为 1 位两拍脉冲零扩展到 6 位，源码
   `generatePerfEvent()` 定义不在工作区，无法确认是否应为计数器。
8. **源码断言未保留在生成 RTL**：L638 与 L798-L799 的合法域断言在生成 `LoadUnitS1.sv` 中不存在；
   它们只能作为候选合法前提（inferred），不能由端口或仿真器自动约束。
9. **来源权威性与基线**：现有 `LoadUnitS1/*.md` 由验证侧整理、无设计 owner 签核，基线编号
   不一致；全部需求保持 `inferred`/`open`。
10. **相位与寄存器初值**：组合 kill 与寄存器更新分属边沿前后；payload、redirect bits、perf 寄存器
    无复位，空拍或复位后首次比较易产生假失败/假通过。
11. **无 ready 背压**：生成顶层每拍推进，若测试框架错误假设反压或延迟采样会产生错误完成义务。
12. **合法输入域未证明**：trigger 四槽/链式配置、vector unit-stride、prf、noQuery/bypass、
    `matchType=1`、ROB/LQ/SQ ring 年龄边界、`entrance` 编码的生产可达性待确认。
13. **子模块真实集成**：`MemTrigger` 为真实 RTL 子模块，不得用 Python 模型替换后宣称硬件组合通过。

### 观察精度与缺口（observation-precision）

按“规格语义 / 源码读写者 / 实际导出端口”三向核对。下表与 `requirements` 共用 ID 关联；
“留下”项写明关闭条件、承接方与影响，不以端口现状写成不适用。

| id | 字段/行为 | 内部语义宽度/来源 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-PADDR | paddr/dcachePAddr/tlbPAddr/forward paddr | 48 位（源码 L620-L628、RTL L368-L370、L813-L818） | `io_tlbPAddr`、`io_dcachePAddr`、`io_storeForwardReq_paddr`、`io_mshrForwardReq_paddr`、`io_tldForwardReq_paddr`、`io_pipeOut_bits_paddr` 均 48 位 | DCache/TLB/forward 消费者 | 关闭：端口全宽导出，可观察 | 无 | — | 可比较合并后地址；不证明 TLB 响应正确性 |
| OBS-FULLVA-GPADDR | fullva/gpaddr | 64 位（源码 L727、L736） | `io_pipeOut_bits_fullva` 64、`io_pipeOut_bits_gpaddr` 64 | S2/异常路径 | 关闭：全宽导出 | 无 | — | 可比较；源码 traceRTL 选择分支另见 OBS-TRACERTL |
| OBS-EXCVEC | exceptionVec 全向量 vs 导出子集 | 源码 `uop.exceptionVec` 全向量，`connectSamePort` 透传（L713-L720） | pipeOut 仅导出 23/21/19/15/13/7/6/5/3；pipeIn 仅输入 23/19/15/7/6；tail 仅输出 23/19/15/7/6 | ROB/CSR 可能需要完整异常向量 | 留下：其余异常位无端口，未证明 | 取得消费者合同或完整宽度导出/独立证据 | ROB/CSR、父层 | 只能对导出位下结论；其余位不得写成不适用或通过 |
| OBS-TAIL-META | tail 的 entrance/size/align/unalignHead/noQuery/readWholeBank | 源码 L672-L682 显式置 `entrance=LoadEntrance.unalignTail`、`size=QB`、`align=false`、`unalignHead=false`、`readWholeBank=true`、`noQuery=false` | 生成 `io_unalignTail_bits_*` 无这些端口 | S0 需要 entrance 识别 tail、noQuery=false 强制重新翻译 | 留下：关键输出字段被裁剪 | 导出对应字段或提供 S0 消费者合同与独立证据 | S0/父层 | tail 注入身份与重新翻译义务无法在本 DUT 端口证明 |
| OBS-KILL-IN | 外部 `io.kill` 输入 | 源码 L604 `kill = !pipeIn.valid || io.kill || robIdx.needFlush(...)` | 生成顶层无 `io_kill` 端口 | 父层全局 kill 可能驱动该输入 | 留下：输入被裁剪 | 确认父层是否使用外部 kill；导出端口或声明父层承接 | 父层 | 外部 kill 路径未验证；当前 kill 只含 valid/redirect 匹配 |
| OBS-READY | pipeIn/pipeOut/tlbResp ready 握手 | 源码 L755-L757 `pipeIn.ready = !pipeOutValid || kill || pipeOut.ready`、`tlbResp.ready := true.B` | 生成顶层无 ready 端口 | 上游/下游握手 | 留下（推断假设父层固定 ready=1） | 取得父层 ready 约束合同 | 父层/S0/S2 | 反压与停顿行为未证明；不虚构 ready 完成义务 |
| OBS-FWDKILL | mshrForwardKill/tldForwardKill | 源码 L771-L772 均 `= killDCache` | 生成顶层无这两个输出端口 | MSHR/TLD forward 消费者 | 留下：输出被裁剪 | 消费者合同或导出端口 | 父层/MSHR/TLD | mshr/tld forward kill 未证明 |
| OBS-DEBUG | debugInfo（isTlbFirstMiss/isLoadToLoadForward/robIdx/hasROBEntry/vaddr/pc） | 源码 L562-L569、L790-L796 | 生成顶层无端口 | 调试/追踪消费者 | 留下：输出被裁剪 | 调试消费者合同或导出 | 父层/调试 | 调试可观察性未证明；不冒充功能通过 |
| OBS-VEC | vecVaddrOffset/vecTriggerMask/vecBaseVaddr 与 MemTrigger.triggerVaddr/triggerMask | 源码 L655-L664、L744-L745；生成 MemTrigger 仅输出 triggerAction | 生成顶层无 vecBaseVaddr 输入及 vecVaddrOffset/vecTriggerMask 输出 | 向量触发消费者 | 留下：向量触发偏移/掩码路径缺失 | 导出字段或确认父层承接；提供 MemTrigger 独立合同 | 父层/向量单元 | 向量触发偏移/掩码未证明 |
| OBS-TRACERTL | traceRTL 路径选择 paddr/gpaddr | 源码 L622-L628 `TraceRTLChoose(translated, tracertlInfo.memoryAddrPA)` | 生成 RTL 直接使用 `tlbResp.paddr_0/1/gpaddr_0`，无 tracertlInfo 端口 | TraceRTL 模式消费者 | 留下：配置分支无法激励/观察 | 确认 traceRTL 是否在本次范围；提供端口或配置合同 | 父层 | 仅非 traceRTL 路径可验证；traceRTL PA 未证明 |
| OBS-PERF | perf_0/1_value 语义 | 源码 L811-L815 `generatePerfEvent()` 定义不在工作区 | 6 位输出仅 bit0 为 2 拍延迟脉冲，bits[5:1] 恒 0（RTL L446-L449、L603-L606、L879-L880） | 父层性能统计 | 留下：1 位脉冲 vs 6 位计数语义未确认 | 取得 `generatePerfEvent`/消费者合同；确认位宽与累计语义 | 父层/性能 | 只能验证两拍脉冲行为；不能宣称 6 位计数正确 |
| OBS-PBMT | 非 hit 时 pbmt 值 | 源码 L619 `Mux(tlbHit, pbmt.head, Pbmt.pma)`，`Pbmt.pma` 定义不在工作区 | RTL L531 非 hit 写 `2'h0` | S2/权限路径 | 留下：依赖常量假设 | 取得 `Pbmt.pma` 定义或独立合同 | 父层/TLB | 非 hit 的 pbmt 值只在“PMA=0”假设下成立 |
| OBS-S2NUKE-MT | S2Head nuke paddr 匹配 | 源码 L692 对 4 槽均用 `nukePAddrMatch(req.paddr, req.matchType, paddr)`；RTL L558-L577 对 S2Head 固定 [47:4] | `cause_11` 可观察 | StoreUnit S2Head | 留下：源码与 RTL 的 matchType 处理不一致，且 S2Head 无 matchType 端口 | 取得 `HasNukePAddrMatch` 定义与 S2Head 请求合同 | StoreUnit/父层 | S2Head 匹配规则未确认，不得按单侧判定 |
| OBS-TRIG-ACTION | triggerAction 4 位编码 | 生成 MemTrigger 仅输出 1/A/F；源码 `TriggerAction` 定义不在工作区 | `io_pipeOut_bits_uop_trigger` 4 位全宽 | S2/ROB/debug | 部分关闭：4 位可观察；编码语义留下 | 取得 `TriggerAction` 定义与 CSR 合同 | 父层/CSR | 可比较 RTL 行为，不证明编码语义正确 |

已证明可完整观察且无宽度裁剪的核心输出：`pipeOut` 的全部透传/合并字段（除上述异常子集）、
`dataPathMeta_*`（bankOffset 4 位为 paddr[3:0]）、`unalignTail` 的已导出字段、`prefetchTrainHint`、
`swInstrPrefetch_valid/bits_vaddr`、各 kill 与 forward paddr。内部寄存器（redirectNext/NextNext、
payload 寄存器、perf 寄存器）不直接导出，只能通过输出端口间接观察，不作为独立 oracle 来源。

### 覆盖目标与退出约定

- 覆盖目标：功能覆盖默认以声明式 covergroup/bin 的 100% 为目标，bin 必须来自合同语义、真实
  采样路径与独立比较；原生行/分支/翻转覆盖按 `guide_doc/ut_coverage.md` 默认目标（行 90%、
  分支 90%、翻转 90%）执行，并对每个零点逐项给出 `justified`/`optional`/`gap` 依据。不得通过
  删除 bin、降低 goal、缩小交叉或扩大排除范围取得绿色结果；涉及验收范围变化须请用户确认。
- **硬件功能通过**的退出条件：全部 active 场景在真实原生 DUT 上执行并通过独立 oracle 比较，
  所有已声明需求有适用运行与比较证据，无未解释 FAIL/ERROR/INCOMPLETE，功能覆盖与原生覆盖目标
  达标或缺口有独立依据；open 需求在确认并补测前不得计入通过。
- **报告交付**与硬件通过的区分：允许在如实披露未完成范围、open 项、残余责任、关闭条件和精确
  证据位置（run/nodeid/build/波形/覆盖）的前提下交付验证报告；报告交付不表示硬件通过，
  FAIL/INCOMPLETE 不因工作流结束变成 PASS，未运行或不可观察范围不得写成 PASS。
- 退出残余按 `closure-and-residuals` 方法在验证规格中维护，每项写原因、影响、证据、承接方、
  下一实验和阻塞性；真实缺陷进入 `ut_project/docs/bugs/open` 或 `closed`。
- 本阶段只完成功能与端口理解及规格补强，不运行 DUT、不提前编写全量用例、不声称已验证任何行为。

### 待用户确认项

1. 是否提供设计负责人签核的权威需求/合同，或确认现有 `LoadUnitS1/*.md` 仅作为候选来源
   （当前全部需求保持 inferred/open）。
2. `bp` 的权威定义：`triggerAction == 0` 还是 `triggerAction ∈ {0, 1, 0xA}`，以及
   `TriggerAction.isBreakpoint` 的定义。
3. `specialModeReplay` 的权威比较字段与端口：`lqIdx/lqHeadPtr` 还是文档所述
   `robIdx/robHeadPtr`（后者当前无对应输入端口）。
4. `io_tlbReqKill` 是否应包含软件预取/fastMiss 抑制项，及其精确编码与门控条件。
5. `cause_11`/`fastReplayNukeFirst` 是否应纳入 `staS2HeadNukeQueryReq_0/1`；S2Head 槽的
   paddr matchType 规则（源码传 matchType，RTL 固定 [47:4]）。
6. tail mask 的权威描述：文档“低 4 位恒 0”与 RTL 公式不一致；确认公式及 `LSUOpType.size` 编码。
7. redirect level=1 的 isFormer 语义：文档文字与公式/RTL 不一致；确认 `robIdx.needFlush` 定义。
8. 生成端口裁剪项（`io.kill`、ready、`mshr/tldForwardKill`、`debugInfo`、`vec*`、`tracertlInfo`、
   exceptionVec 其余位、tail 的 entrance/size/noQuery 等）由父层承接还是需导出；确认消费者合同。
9. `perf_0/1_value` 是否应为 6 位计数而非 1 位两拍脉冲；提供 `generatePerfEvent` 语义。
10. 本次验收以哪个基线/版本为准；在取得权威说明前以 `input_inventory.json` 的 RTL 指纹为准。
11. 最终验收目标是“硬件功能通过”还是“允许披露未完成范围的报告交付”；未明确前按任务默认的
    full configured scope 执行并如实报告范围与残余。
12. 生产可达的合法输入域（trigger 槽/链、vector unit-stride、prf、noQuery/bypass、`matchType=1`、
    ROB/LQ/SQ ring 年龄边界）是否有限制；源码两条断言是否作为强制合法前提。

### 检查点采样相位与完成义务

- 采样相位约定：每个采样拍先记录边沿前输入（`pipeIn.*`、`tlbResp.*`、`io_redirect_*`、
  `io_csrTrigger_*`、`io_uncacheBypassResp_*`、`io_unalignTail_ready`、nuke 查询槽等）；
  时钟上升沿后采样当拍组合输出（kill/paddr/forward/tail/dataPathMeta/prefetch/swInstrPrefetch），
  并在下一个上升沿后采样寄存器输出（`io_pipeOut_valid/bits_*` 与 `io_perf_*_value`）。不得把边沿前
  输入与边沿后组合输出混作同一拍预期，也不得用下一拍寄存器值替代当拍组合值。
- 独立 oracle：每个 checkpoints 的 expected 由输入历史与独立语义模型（见各条 `comparison`）计算，
  不读取 DUT 内部寄存器或复制 RTL 分支；内部 redirectNext/redirectNextNext、payload 与 perf
  寄存器只能通过公开输出间接观察，不作为独立预期来源。
- 完成义务：每个检查点在有限观察窗口内逐拍比较全部采样拍，核对无未观测的额外响应、残留
  kill/valid 或未结清的在途拍；首次有效写前不比较无复位的 payload/perf，空拍按 `pipeOutValid=0`
  与 `dataPathMeta_valid=0` 核对而非假定输出无效即通过。
- 未决项处置：S1-BP、S1-SPECIAL、S1-TLBREQKILL、S1-NUKE-CAUSE、S1-NUKE-FAST、S1-LEGAL 尚无
  权威独立判据，其 checkpoint 只定义拟激励/拟观察并保持“当前不得算作已完成检查”，后续在
  `ut_project/docs/spec/verification/LoadUnitS1.md` 安排场景或范围处置（gap/deferred/out-of-domain
  及承接方）。观察精度表 OBS-* 的端口裁剪项同样保持未证明，不以设计方案冒充 checked 或通过。

```yaml
kind: design
dut: LoadUnitS1
behavior_groups:
  - id: G-KILL
    behavior: |-
      当前拍、延迟 1 拍、延迟 2 拍（仅 entrance[0]=1）三级 redirect kill 判定；匹配按 level、
      isFormer 与 ring 年龄规则；kill 为 ~pipeIn.valid 或任一级匹配。
    source: LoadUnitS1/design__load-s1.md#2; LoadUnitS1/LoadUnitS1.sv#L330-L361
    responsibility: |-
      本层 LoadUnitS1 的组合 kill 与 redirectNext/redirectNextNext 寄存器；上游 redirect 产生、
      io.kill 输入与更年轻请求的后续处理由父层承接（io.kill 端口在生成顶层缺失）。
    requirements: [S1-KILL, S1-REDIR-PIPE]
  - id: G-TLB
    behavior: |-
      TLB 响应合并：noQuery/bypass 三选一 paddr、双端口 paddr、tlbAccessResult、pbmt、fullva、
      gpaddr、tlbException_* 与 isForVSnonLeafPTE 字段合并。
    source: LoadUnitS1/design__load-s1.md#3; LoadUnitS1/LoadUnitS1.sv#L362-L370
    responsibility: |-
      本层 LoadUnitS1 字段选择与合并；TLB 响应正确性、miss 重填与 TLB/PMP 行为由 TLB/上层承接。
    requirements: [S1-PADDR, S1-TLB]
  - id: G-EXC
    behavior: |-
      pf/af/gpf 仅在 tlbHit 时置起并写入 exceptionVec_13/5/21，bp 写 exceptionVec_3；其余已导出
      exceptionVec 位从 pipeIn 透传。
    source: LoadUnitS1/design__load-s1.md#4; LoadUnitS1/LoadUnitS1.sv#L371-L374
    responsibility: |-
      本层 LoadUnitS1 异常置位与透传；异常提交、完整异常向量其余位与 CSR 处理由 ROB/CSR 承接。
    requirements: [S1-EXC]
  - id: G-TRIG
    behavior: |-
      实例化真实 MemTrigger 子模块，按 load 变体输入（vaddr=tlbResp.fullva[49:0]、mask、
      isVectorUnitStride、isPrf）与 CSR 四槽配置生成 triggerAction，noQuery 时强制 4'hF。
    source: LoadUnitS1/design__load-s1.md#4; LoadUnitS1/MemTrigger.sv#L44-L156
    responsibility: |-
      本层 LoadUnitS1 与真实 MemTrigger 集成；CSR trigger 配置合法性与 TriggerAction 编码语义由
      CSR/上层承接。
    requirements: [S1-TRIG]
  - id: G-BP
    behavior: |-
      breakpoint 触发条件（triggerAction 动作集合）及 exceptionVec_3/uop_trigger 语义；文档与 RTL
      对 bp 的动作集合存在冲突。
    source: LoadUnitS1/design__load-s1.md#4; LoadUnitS1/LoadUnitS1.sv#L464
    responsibility: |-
      本层 breakpoint 判定；权威定义与 TriggerAction.isBreakpoint 由设计负责人确认。
    requirements: [S1-BP]
  - id: G-KILLPATH
    behavior: |-
      tlbReqKill/dcacheKill/sqForwardKill/sbufferForwardKill/uncacheForwardKill 与
      dataPathMeta.valid 的集合差异；mshrForwardKill/tldForwardKill 无输出端口。
    source: LoadUnitS1/design__load-s1.md#5; LoadUnitS1/LoadUnitS1.sv#L375
    responsibility: |-
      本层 LoadUnitS1 输出各下游 kill；下游模块收到 kill 后的行为与缺失 forward kill 端口由父层
      与消费者承接。
    requirements: [S1-KILLPATH]
  - id: G-SPECIAL
    behavior: |-
      specialMode 下按 lqIdx 与 lqHeadPtr（文档写 robIdx/robHeadPtr）判定 specialModeReplay，
      并影响 tlbReqKill 与 dcache/sq/sbuffer kill。
    source: LoadUnitS1/design__load-s1.md#5; LoadUnitS1/LoadUnitS1.sv#L364-L367
    responsibility: |-
      本层 LoadUnitS1 specialModeReplay 判定；比较字段权威定义待设计负责人确认。
    requirements: [S1-SPECIAL]
  - id: G-TLBREQKILL
    behavior: |-
      io_tlbReqKill 是否包含软件预取/fastMiss 抑制扩展项（instrType[2] & pftType[1] &
      ~(pipeIn.valid & tlbResp.valid & fastMiss)）。
    source: LoadUnitS1/design__load-s1.md#5; LoadUnitS1/LoadUnitS1.sv#L809-L812
    responsibility: |-
      本层 LoadUnitS1 tlbReqKill 组合；扩展项权威性与 AccessType.isSwPrefetch 编码由设计负责人
      确认。
    requirements: [S1-TLBREQKILL]
  - id: G-TAIL
    behavior: |-
      未对齐 head 的下一行 tail 注入：valid、vaddr/fullva 下一行、溢出字节 mask 与字段透传，
      且不被 kill 门控；tail 的 entrance/size/noQuery 等源码字段在生成端口缺失。
    source: LoadUnitS1/design__load-s1.md#6; LoadUnitS1/LoadUnitS1.sv#L376-L386
    responsibility: |-
      本层 LoadUnitS1 tail 注入组合输出；S0 重新翻译、tail 身份/大小/noQuery 语义与后续处理由
      S0/父层承接。
    requirements: [S1-TAIL, S1-TAIL-PASS]
  - id: G-REPLAY
    behavior: |-
      shouldFastReplay 由 tail 注入 valid、unalignTail_ready、tlbMiss、tlbException 与 bp 组合判定；
      fastReplayNukeFirst 与 cause_11 归 G-NUKE。
    source: LoadUnitS1/design__load-s1.md#7; LoadUnitS1/LoadUnitS1.sv#L600-L601
    responsibility: |-
      本层 LoadUnitS1 shouldFastReplay 标志；S2/S3 replay 消费与队列行为不由本 DUT 证明。
    requirements: [S1-REPLAY]
  - id: G-NUKE
    behavior: |-
      cause_11 与 fastReplayNukeFirst 基于 staNukeQueryReq_0/1 与 staS2HeadNukeQueryReq_0/1 的
      paddr/matchType/mask/ROB 年龄/SQ 身份匹配；文档只列 nuke0/nuke1 且源码与 RTL 的 S2Head
      matchType 处理不一致。
    source: LoadUnitS1/design__load-s1.md#7; LoadUnitS1/LoadUnitS1.sv#L535-L597
    responsibility: |-
      本层 LoadUnitS1 nuke 匹配；查询槽范围、S2Head 规则与 HasNukePAddrMatch 由 StoreUnit/设计
      负责人确认。
    requirements: [S1-NUKE-CAUSE, S1-NUKE-FAST]
  - id: G-META
    behavior: |-
      dataPathMeta 的 valid/bankOffset/fuOpType/fpWen/isNCReplay/isMMIOReplay/isUnalignHead 与
      store/mshr/tld forward paddr；traceRTL 选择分支与 mshr/tld forward kill 无端口。
    source: LoadUnitS1/design__load-s1.md#8; LoadUnitS1/LoadUnitS1.sv#L822-L830
    responsibility: |-
      本层 LoadUnitS1 组合元数据与 forward 地址；下游 DataPath/DCache 使用结果、traceRTL 与缺失
      forward kill 由父层承接。
    requirements: [S1-META]
  - id: G-PREF
    behavior: |-
      prefetchTrainHint 与 swInstrPrefetch valid/vaddr 的生成，依赖 entrance[6:5]、
      instrType[2]/pftType[1:0] 与 kill。
    source: LoadUnitS1/design__load-s1.md#8; LoadUnitS1/LoadUnitS1.sv#L317-L319
    responsibility: |-
      本层 LoadUnitS1 预取提示；预取器对提示的消费与 entrance/accessType 编码由上层承接。
    requirements: [S1-PREF]
  - id: G-REG
    behavior: |-
      输出寄存器 pipeOutValid/pipeOutBits 更新、异步复位清 valid、payload 无复位、redirect 流水
      寄存器与 perf 两拍延迟脉冲。
    source: LoadUnitS1/design__load-s1.md#9; LoadUnitS1/LoadUnitS1.sv#L450-L461
    responsibility: |-
      本层 LoadUnitS1 寄存器与性能脉冲输出；上层性能聚合、perf 计数语义与复位释放同步由父层
      承接。
    requirements: [S1-REG, S1-PIPEOUT-PASS, S1-PERF, S1-RESET]
  - id: G-LEGAL
    behavior: |-
      合法输入域与接口边界：无 ready 握手、源码合法域断言、缺失 io.kill 与未知编码可达性。
    source: LoadUnitS1/LoadUnitS1.sv#L46-L314; LoadUnitS1/NewLoadUnit.scala#L638
    responsibility: |-
      本层仅验证生成端口公开的接口；父层/S0/StoreUnit/CSR 负责合法输入保证，未证明域不得冒充
      生产可达或功能通过。
    requirements: [S1-LEGAL]
requirements:
  - id: S1-KILL
    statement: |-
      kill = ~pipeIn.valid | (redirect.valid & match(redirect)) |
      (redirectNext_valid_last_REG & match(redirectNext)) |
      (redirectNextNext_valid_last_REG & match(redirectNextNext) & pipeIn.entrance[0])。
      match(r) = r.level & same(r) & (pipeIn.isFormer == r.isFormer)
        | pipeIn.robIdx_flag ^ r.robIdx_flag ^ (pipeIn.robIdx_value > r.robIdx_value)
        | same(r) & ~pipeIn.isFormer & r.isFormer，其中 same(r) = flag 相等且 value 相等。
    precondition: |-
      时钟运行且 reset 未置起；输入满足合法域（源码断言：pipeIn.valid & ~noQuery 时 tlbResp.valid=1）；
      redirect 字段合法；生成顶层无外部 io.kill 输入。
    observation: |-
      组合输出 io_tlbReqKill、io_dcacheKill、io_sqForwardKill、io_sbufferForwardKill、
      io_uncacheForwardKill、io_dataPathMeta_valid 与寄存器输出 io_pipeOut_valid。
    timing: |-
      kill 组合依赖当拍输入与边沿后的 redirectNext/redirectNextNext 寄存器；pipeOutValid 在时钟沿
      采边沿前 kill 与 pipeIn.valid。
    source: LoadUnitS1/LoadUnitS1.sv#L330-L361,L450-L461; LoadUnitS1/design__load-s1.md#2; LoadUnitS1/NewLoadUnit.scala#L593-L606
    basis: inferred
    next_action: |-
      向设计负责人确认 kill 匹配公式（含 level/isFormer/ring 年龄与 redirectNextNext 仅 entrance[0]）、
      确认 io.kill 缺端口影响并签核候选规格。
  - id: S1-REDIR-PIPE
    statement: |-
      redirectNext_valid_last_REG <= io_redirect_valid；redirectNextNext_valid_last_REG <=
      redirectNext_valid_last_REG（两级 valid 流水，异步复位清 0）。redirectNext bits 在
      io_redirect_valid=1 时装载；redirectNextNext bits 在 redirectNext_valid_last_REG=1 时装载
      （bits 无复位，装载条件不满足时保持旧值）。
    precondition: |-
      时钟运行、reset 未置起；输入合法；不要求 bits 在首次装载前有定义值。
    observation: |-
      通过三级 kill 输出（io_tlbReqKill、io_dcacheKill、io_sqForwardKill、io_sbufferForwardKill、
      io_uncacheForwardKill、io_dataPathMeta_valid）对延迟 1/2 拍 redirect 的匹配行为间接观察；
      内部寄存器不直接导出，不作为独立 oracle。
    timing: |-
      valid 在时钟上升沿移位，异步复位清零；bits 在满足装载条件的时钟沿更新，否则保持；
      redirectNext 参与下一拍组合 kill，redirectNextNext 参与再下一拍组合 kill 且仅对
      pipeIn.entrance[0]=1 生效。
    source: LoadUnitS1/LoadUnitS1.sv#L450-L461,L469-L481; LoadUnitS1/design__load-s1.md#2; LoadUnitS1/NewLoadUnit.scala#L604-L606
    basis: inferred
    next_action: |-
      向设计负责人确认 redirect 流水装载条件、bits 无复位约定与复位范围。
  - id: S1-PADDR
    statement: |-
      noQueryPAddr = uncacheBypassResp.valid ? uncacheBypassResp.paddr : pipeIn.paddr；
      paddr = pipeIn.noQuery ? noQueryPAddr : tlbResp.paddr_0；
      io_tlbPAddr = noQueryPAddr；io_dcachePAddr = noQuery ? noQueryPAddr : tlbResp.paddr_1；
      io_storeForwardReq_paddr = io_mshrForwardReq_paddr = io_tldForwardReq_paddr = paddr。
      paddr 选择不依赖 tlbResp.valid；traceRTL 分支与 mshr/tld forward kill 无端口（OBS-TRACERTL、
      OBS-FWDKILL）。
    precondition: |-
      合法输入；pipeIn.valid & ~noQuery 时 tlbResp.valid=1（源码断言）；uncacheReplay 且未 kill 时
      uncacheBypassResp.valid=1（源码断言，映射为推断）。
    observation: |-
      io_tlbPAddr、io_dcachePAddr、io_storeForwardReq_paddr、io_mshrForwardReq_paddr、
      io_tldForwardReq_paddr 与 io_pipeOut_bits_paddr。
    timing: |-
      noQueryPAddr/paddr/tlbPAddr/dcachePAddr/forward paddr 当拍组合输出；pipeOut.paddr 在
      pipeIn.valid 时于下一时钟沿后寄存器可见。
    source: LoadUnitS1/LoadUnitS1.sv#L368-L370,L525,L813-L818; LoadUnitS1/design__load-s1.md#3; LoadUnitS1/NewLoadUnit.scala#L611-L628
    basis: inferred
    next_action: |-
      向设计负责人确认 noQuery/bypass paddr 三选一、双端口 paddr 选择、traceRTL 裁剪影响并签核候选规格。
  - id: S1-TLB
    statement: |-
      tlbHit = tlbResp.valid & ~tlbResp.miss & ~pipeIn.noQuery；tlbMiss = tlbResp.valid & tlbResp.miss。
      pipeOut 合并字段：fullva = tlbResp.fullva；tlbAccessResult = noQuery ? 1 : tlbHit ? 2 : 4；
      pbmt = tlbHit ? tlbResp.pbmt_0 : 0；gpaddr = tlbResp.gpaddr_0；
      tlbException_vaNeedExt/isHyper = tlbResp.excp_0_*；isForVSnonLeafPTE = tlbResp.isForVSnonLeafPTE。
      pipeIn.fullva 不进入 pipeOut.fullva（只用于 tail）。
    precondition: |-
      合法输入；pipeIn.valid & ~noQuery 时 tlbResp.valid=1（源码断言）；traceRTL 配置分支无端口。
    observation: |-
      io_pipeOut_bits_fullva/tlbAccessResult/pbmt/gpaddr/tlbException_vaNeedExt/isHyper/
      isForVSnonLeafPTE。
    timing: |-
      在 pipeIn.valid 时于下一时钟沿后寄存器可见；fullva/gpaddr/excp 字段即使 tlbResp.valid=0
      也在 pipeIn.valid 时采样当前输入值；pbmt 依赖 tlbHit。
    source: LoadUnitS1/LoadUnitS1.sv#L362-L363,L522,L528-L533; LoadUnitS1/design__load-s1.md#3; LoadUnitS1/NewLoadUnit.scala#L611-L629,L727-L737
    basis: inferred
    next_action: |-
      向设计负责人确认 TLB 合并字段、非 hit pbmt=0（Pbmt.pma 常量假设）与 traceRTL 裁剪影响并签核候选规格。
  - id: S1-EXC
    statement: |-
      pf = tlbHit & tlbResp.excp_0_pf_ld；af = tlbHit & tlbResp.excp_0_af_ld；
      gpf = tlbHit & tlbResp.excp_0_gpf_ld；tlbException = pf | af | gpf。
      pipeOut exceptionVec_13=pf、_5=af、_21=gpf、_3=bp；_23/_19/_15/_7/_6 从 pipeIn 透传。
      其余 exceptionVec 位在生成顶层无端口（见 OBS-EXCVEC）；tail 仅输出透传子集 23/19/15/7/6。
    precondition: |-
      合法输入；tlbHit 要求 tlbResp.valid=1、miss=0、noQuery=0。
    observation: |-
      io_pipeOut_bits_uop_exceptionVec_{23,21,19,15,13,7,6,5,3} 与 io_unalignTail_bits_uop_exceptionVec_{23,19,15,7,6}。
    timing: |-
      在 pipeIn.valid 时于下一时钟沿后寄存器更新；pf/af/gpf 由当拍 tlbResp 与 tlbHit 组合计算。
    source: LoadUnitS1/LoadUnitS1.sv#L362,L371-L374,L487-L495,L525; LoadUnitS1/design__load-s1.md#4; LoadUnitS1/NewLoadUnit.scala#L631-L634,L717-L720
    basis: inferred
    next_action: |-
      向设计负责人确认异常置位条件、位号映射与完整异常向量其余位的消费者承接。
  - id: S1-TRIG
    statement: |-
      实例化真实 MemTrigger（loadTrigger）。连接：tdataVec_0..3/tEnableVec_0..3/debugMode/
      triggerCanRaiseBpExp 来自 io_csrTrigger_*；fromLoadStore.vaddr = tlbResp.fullva[49:0]；
      mask = pipeIn.mask；isVectorUnitStride = instrType[1] & (fuOpType[6:5]==0)；isPrf = instrType[2]。
      triggerAction = pipeIn.noQuery ? 4'hF : MemTrigger.triggerAction。MemTrigger 输出优先级：
      任一 triggerCanFire 槽 action==1 → 4'h1；否则任一 triggerCanFire 槽 action==0 且
      triggerCanRaiseBpExp=1 → 4'hA；否则 4'hF。槽命中条件：~select & ~debugMode & tEnableVec &
      tdataVec.load；向量分支要求 {14'h0, vaddr[49:4]} == tdata2[63:4] 且 mask[tdata2[3:0]]=1
      （不要求 ~isPrf），标量分支要求 ~isPrf 且 matchType==3 时 vaddr<tdata2[49:0]、
      matchType==2 时 vaddr>=tdata2[49:0]、matchType==0 时 vaddr==tdata2[49:0]（matchType==1
      不命中）。链式：槽 0 要求 hit0 & ~chain0；槽 i（i>0）的 chain_i 必须为 0，且当
      chain_{i-1}=1 时要求 hit_{i-1} 且 timing_{i-1}==timing_i，当 chain_{i-1}=0 时槽独立命中。
    precondition: |-
      合法 CSR trigger 四槽配置与 enable；pipeIn/tlbResp 合法；未知编码（matchType=1、非法 chain
      组合）可达性未确认。
    observation: |-
      io_pipeOut_bits_uop_trigger（4 位）与 io_pipeOut_bits_uop_exceptionVec_3；生成顶层无
      triggerVaddr/triggerMask/vecVaddrOffset/vecTriggerMask 输出（OBS-VEC）。
    timing: |-
      triggerAction 当拍组合依赖 CSR 输入与 tlbResp.fullva/pipeIn.mask/instrType/fuOpType；
      在 pipeIn.valid 时于下一时钟沿后写入 pipeOut.uop_trigger。
    source: LoadUnitS1/LoadUnitS1.sv#L462-L464,L496,L707-L748; LoadUnitS1/MemTrigger.sv#L44-L156; LoadUnitS1/design__load-s1.md#4; LoadUnitS1/NewLoadUnit.scala#L643-L654
    basis: inferred
    next_action: |-
      向设计负责人确认 load trigger 匹配/链式/timing 语义、TriggerAction 编码、vaddr 取
      tlbResp.fullva[49:0] 的合同及向量 trigger 偏移/掩码的承接。
  - id: S1-BP
    statement: |-
      文档 design__load-s1.md#4 写 bp = (triggerAction == 0)；RTL L464 写
      bp = (triggerAction == 4'h0) | (triggerAction == 4'hA) | (triggerAction == 4'h1)。
      生成 MemTrigger 只输出 4'h1/4'hA/4'hF，从不输出 4'h0，因此按生成 RTL bp=1 等价于
      triggerAction ∈ {1, A}（任一 trigger 命中且动作生效）；按文档公式 bp 恒为 0。
      源码 L654 调用 TriggerAction.isBreakpoint(triggerAction)，定义不在工作区。
      bp 不进入 killDCache/tlbReqKill，仅参与 shouldFastReplay 的 exception 项。
    precondition: |-
      triggerAction 由真实 MemTrigger 与 noQuery 选择产生；CSR 配置与 load 输入合法。
    observation: |-
      io_pipeOut_bits_uop_exceptionVec_3、io_pipeOut_bits_uop_trigger 与 io_pipeOut_bits_shouldFastReplay。
    timing: |-
      bp 当拍组合由 triggerAction 计算；在 pipeIn.valid 时于下一时钟沿后写入 pipeOut.exceptionVec_3。
    source: LoadUnitS1/design__load-s1.md#4; LoadUnitS1/LoadUnitS1.sv#L462-L464,L495,L601; LoadUnitS1/MemTrigger.sv#L143-L155; LoadUnitS1/NewLoadUnit.scala#L654
    basis: open
    next_action: |-
      请设计负责人确认 bp 的权威动作集合与 TriggerAction.isBreakpoint 定义；确认前该行为不得
      算作已检查通过。
  - id: S1-KILLPATH
    statement: |-
      killDCache = kill | tlbMiss | tlbException | specialModeReplay；
      io_dcacheKill = io_sqForwardKill = io_sbufferForwardKill = killDCache；
      io_uncacheForwardKill = kill；io_dataPathMeta_valid = pipeIn.valid & ~kill。
      源码 mshrForwardKill/tldForwardKill（= killDCache）在生成顶层无端口（OBS-FWDKILL）。
      io_tlbReqKill 的完整组合见 S1-TLBREQKILL。
    precondition: |-
      pipeIn/tlbResp/redirect/specialMode/uncacheBypassResp 输入合法；reset 未置起。
    observation: |-
      io_dcacheKill、io_sqForwardKill、io_sbufferForwardKill、io_uncacheForwardKill、
      io_dataPathMeta_valid 与 io_tlbReqKill。
    timing: |-
      组合输出当拍生效，依赖当拍输入与边沿后的 redirect 流水；pipeIn.valid=0 时 kill=1 使
      dcache/sq/sbuffer/uncache kill 均为 1、dataPathMeta_valid 为 0。
    source: LoadUnitS1/LoadUnitS1.sv#L375,L809-L822; LoadUnitS1/design__load-s1.md#5; LoadUnitS1/NewLoadUnit.scala#L636,L758-L772
    basis: inferred
    next_action: |-
      向设计负责人确认各下游 kill 的集合差异与 mshr/tld forward kill 缺端口的承接。
  - id: S1-SPECIAL
    statement: |-
      文档 design__load-s1.md#5 写 specialRequest = specialMode & pipeIn.robIdx != robHeadPtr；
      源码 L617 与 RTL L364-L367 写 specialModeReplay = specialMode &
      {pipeIn.lqIdx_flag, pipeIn.lqIdx_value} != {lqHeadPtr_flag, lqHeadPtr_value}（8 位含 flag 比较），
      且 DUT 无 robHeadPtr 端口。specialModeReplay 组合参与 killDCache 与 io_tlbReqKill，并写入
      pipeOut.specialModeReplay。权威定义待确认。
    precondition: |-
      specialMode、lqHeadPtr（或文档所称 robHeadPtr）与 pipeIn 身份输入合法。
    observation: |-
      io_pipeOut_bits_specialModeReplay、io_tlbReqKill、io_dcacheKill、io_sqForwardKill、
      io_sbufferForwardKill。
    timing: |-
      specialModeReplay 当拍组合用于 kill；pipeOut.specialModeReplay 在 pipeIn.valid 时于下一时钟
      沿后寄存器更新。
    source: LoadUnitS1/design__load-s1.md#5; LoadUnitS1/LoadUnitS1.sv#L364-L367,L375,L579,L810; LoadUnitS1/NewLoadUnit.scala#L617,L636,L758
    basis: open
    next_action: |-
      请设计负责人确认 specialModeReplay 的权威比较字段与端口语义；确认前不得按单侧实现判定通过。
  - id: S1-TLBREQKILL
    statement: |-
      文档 design__load-s1.md#5 写 io_tlbReqKill = kill | specialRequest；
      RTL L809-L812 写 io_tlbReqKill = kill | specialModeReplay |
      (pipeIn.instrType[2] & pipeIn.pftType[1] & ~(pipeIn.valid & tlbResp.valid & tlbResp.fastMiss))；
      源码 L758 写 kill | specialModeReplay | swPrefetchGpaKill，其中
      swPrefetchGpaKill = accessType.isSwPrefetch() && !tlbFastMiss、
      tlbFastMiss = pipeIn.valid && tlbResp.valid && tlbResp.fastMiss（L615-L616）。
      源码与 RTL 结构一致（isSwPrefetch() 编码映射为推断）；扩展项不含 pftType[0] 且不受
      pipeIn.valid 门控。
    precondition: |-
      pipeIn、tlbResp、specialMode、redirect 输入合法。
    observation: |-
      io_tlbReqKill。
    timing: |-
      组合输出当拍生效，依赖当拍输入与边沿后 redirect 流水。
    source: LoadUnitS1/design__load-s1.md#5; LoadUnitS1/LoadUnitS1.sv#L809-L812; LoadUnitS1/NewLoadUnit.scala#L615-L616,L758
    basis: open
    next_action: |-
      请设计负责人确认软件预取/fastMiss 抑制项是否为权威要求及其编码/门控条件；确认前不得按
      单侧实现判定通过。
  - id: S1-TAIL
    statement: |-
      unalignTail.valid = pipeIn.valid & pipeIn.unalignHead（不受 kill 门控）。
      unalignTail.vaddr = {46'(pipeIn.vaddr[49:4] + 1), 4'h0}（50 位回绕）；
      unalignTail.fullva = {60'(pipeIn.fullva[63:4] + 1), 4'h0}（64 位回绕）；
      base = pipeIn.fuOpType[3] ? 16'hFFFF : ((16'h1 << (1 << pipeIn.fuOpType[3:1])) - 1)；
      mask = ((base << pipeIn.vaddr[3:0]) >> 16) & 16'h7FFF，只保证 bit15=0，低 4 位可非零。
      其余已导出字段透传见 S1-TAIL-PASS；源码置 entrance=LoadEntrance.unalignTail、size=QB、
      align=false、unalignHead=false、readWholeBank=true、noQuery=false 的字段在生成端口缺失
      （OBS-TAIL-META）。
    precondition: |-
      pipeIn 输入合法；unalignHead、vaddr、fullva、fuOpType、mask 合法；tail 字段语义以源码为候选。
    observation: |-
      io_unalignTail_valid 与 io_unalignTail_bits_vaddr/fullva/mask，包括被 kill 的 head 仍产生 tail；
      缺失字段见 OBS-TAIL-META。
    timing: |-
      组合输出当拍生效；下一拍 redirectNextNext 对 entrance[0]=1 的 tail 再 kill（S1-KILL）。
    source: LoadUnitS1/LoadUnitS1.sv#L376-L386,L866-L868; LoadUnitS1/design__load-s1.md#6; LoadUnitS1/NewLoadUnit.scala#L669-L682,L782-L783
    basis: inferred
    next_action: |-
      向设计负责人确认 tail 地址/mask 公式（含文档“低 4 位恒 0”冲突）并确认 LSUOpType.size 编码。
  - id: S1-TAIL-PASS
    statement: |-
      unalignTail 的已导出透传字段逐位等于 pipeIn：accessType_instrType/pftType/pftCoh；
      uop 子集 isRVC/ftqPtr/ftqOffset/fuOpType/rfWen/fpWen/vecWen/v0Wen/pdest/robIdx/storeSetHit/
      waitSqIdx/loadWaitBit/loadWaitStrict/lqIdx/sqIdx 与 exceptionVec_{23,19,15,7,6}；paddr 为
      pipeIn.paddr 原值（未翻译）；mshrId/replayQueueIdx/uncacheReplay/ncReplay。透传不受 kill 门控。
    precondition: |-
      pipeIn 输入合法；unalignHead/vaddr/fullva/fuOpType 合法；tail 字段语义以源码为候选。
    observation: |-
      io_unalignTail_bits_* 的全部已导出透传字段（含 exceptionVec 子集与 paddr 原值）。
    timing: |-
      组合输出当拍生效；被 kill 的 head 仍产生相同透传字段。
    source: LoadUnitS1/LoadUnitS1.sv#L832-L873; LoadUnitS1/design__load-s1.md#6; LoadUnitS1/NewLoadUnit.scala#L669-L682
    basis: inferred
    next_action: |-
      向设计负责人确认 tail 透传字段集合与缺失字段 OBS-TAIL-META 的承接。
  - id: S1-REPLAY
    statement: |-
      shouldFastReplay = unalignTailInjectValid & ~io_unalignTail_ready & ~tlbMiss &
      ~(tlbException | bp)，其中 unalignTailInjectValid = pipeIn.valid & pipeIn.unalignHead，
      tlbMiss = tlbResp.valid & tlbResp.miss（不受 noQuery 门控），bp 见 S1-BP。
      shouldFastReplay 不依赖 kill，在 pipeIn.valid 时写入 pipeOut。
    precondition: |-
      pipeIn/tlbResp/unalignTail_ready 输入合法；CSR trigger 合法。
    observation: |-
      io_pipeOut_bits_shouldFastReplay。
    timing: |-
      unalignTailNack 与 shouldFastReplay 当拍组合计算；在 pipeIn.valid 时于下一时钟沿后寄存器可见。
    source: LoadUnitS1/LoadUnitS1.sv#L363,L374,L376,L464,L600-L601; LoadUnitS1/design__load-s1.md#7; LoadUnitS1/NewLoadUnit.scala#L684,L746
    basis: inferred
    next_action: |-
      向设计负责人确认 shouldFastReplay 条件及 bp 依赖；确认 bp 前该项与 bp 关联部分保持不确定。
  - id: S1-NUKE-CAUSE
    statement: |-
      cause_11 = (match_sta0 | match_sta1 | match_s2_0 | match_s2_1) & (tlbHit | pipeIn.noQuery)。
      每个 match = req.valid & paddr_match & rob_age & |(req.mask & pipeIn.mask)；
      rob_age = (pipeIn.robIdx_flag ^ req.robIdx_flag ^ (pipeIn.robIdx_value > req.robIdx_value))
      | (flag 相等 & value 相等 & ~pipeIn.robIdx_isFormer & req.robIdx_isFormer)；
      paddr_match：staNukeQueryReq 槽在 matchType==2 时比较 paddr[47:6]==req.paddr[47:6]，否则
      比较 paddr[47:4]==req.paddr[47:4]；staS2HeadNukeQueryReq 槽固定比较 [47:4]（无 matchType 端口）。
      文档只列 nuke0/nuke1；源码 L689-L700 纳入 S2Head 且对 4 槽均传 matchType 给 nukePAddrMatch，
      与 RTL S2Head 固定 [47:4] 不一致。
    precondition: |-
      pipeIn、staNukeQueryReq_0/1、staS2HeadNukeQueryReq_0/1 输入合法；paddr 为合并后 paddr。
    observation: |-
      io_pipeOut_bits_cause_11。
    timing: |-
      匹配组合计算；在 pipeIn.valid 时于下一时钟沿后写入 pipeOut。
    source: LoadUnitS1/LoadUnitS1.sv#L535-L578; LoadUnitS1/design__load-s1.md#7; LoadUnitS1/NewLoadUnit.scala#L689-L700
    basis: open
    next_action: |-
      请设计负责人确认 nuke 查询槽范围、S2Head 的 matchType/paddr 匹配规则及 HasNukePAddrMatch
      定义；确认前不得按单侧实现判定通过。
  - id: S1-NUKE-FAST
    statement: |-
      fastReplayNukeFirst = pipeIn.storeSetHit & 任一有效请求槽（staNukeQueryReq_0/1 与
      staS2HeadNukeQueryReq_0/1）的 {sqIdx_first_flag, sqIdx_second_flag, sqIdx_value} ==
      {pipeIn.waitSqIdx_first_flag, pipeIn.waitSqIdx_second_flag, pipeIn.waitSqIdx_value}。
      文档只列 nuke0/nuke1；源码与 RTL 均纳入 S2Head 槽，槽范围权威性待确认。
    precondition: |-
      pipeIn 与四个 nuke 查询槽输入合法。
    observation: |-
      io_pipeOut_bits_fastReplayNukeFirst。
    timing: |-
      组合比较；在 pipeIn.valid 时于下一时钟沿后写入 pipeOut。
    source: LoadUnitS1/LoadUnitS1.sv#L465-L468,L580-L597; LoadUnitS1/design__load-s1.md#7; LoadUnitS1/NewLoadUnit.scala#L689-L700
    basis: open
    next_action: |-
      请设计负责人确认 fastReplayNukeFirst 的查询槽范围与 SQ 身份字段语义；确认前不得按单侧实现判定通过。
  - id: S1-META
    statement: |-
      io_dataPathMeta_valid = pipeIn.valid & ~kill；bankOffset = paddr[3:0]；
      fuOpType = pipeIn.fuOpType；fpWen = pipeIn.fpWen；isUnalignHead = pipeIn.unalignHead；
      isNCReplay = pipeIn.uncacheReplay & pipeIn.ncReplay；
      isMMIOReplay = pipeIn.uncacheReplay & ~pipeIn.ncReplay。
      forward paddr 见 S1-PADDR；traceRTL 选择分支与 mshr/tld forward kill 无端口
      （OBS-TRACERTL、OBS-FWDKILL）。
    precondition: |-
      pipeIn 输入合法；uncacheReplay 且未 kill 时 uncacheBypassResp.valid=1（源码断言）。
    observation: |-
      io_dataPathMeta_valid/bits_bankOffset/bits_fuOpType/bits_fpWen/bits_isNCReplay/
      bits_isMMIOReplay/bits_isUnalignHead。
    timing: |-
      组合输出当拍生效，依赖当拍输入与边沿后 redirect 流水。
    source: LoadUnitS1/LoadUnitS1.sv#L816-L830; LoadUnitS1/design__load-s1.md#8; LoadUnitS1/NewLoadUnit.scala#L622-L628,L765-L780
    basis: inferred
    next_action: |-
      向设计负责人确认 dataPathMeta 字段定义、isNCReplay/isMMIOReplay 编码、traceRTL 裁剪影响。
  - id: S1-PREF
    statement: |-
      isSwInstrPrefetch = pipeIn.instrType[2] & pipeIn.pftType[1] & pipeIn.pftType[0]；
      prefetchTrainHint = pipeIn.valid & ~kill & (pipeIn.entrance[6] | pipeIn.entrance[5]) &
      ~isSwInstrPrefetch；swInstrPrefetch.valid = pipeIn.valid & isSwInstrPrefetch；
      swInstrPrefetch.vaddr = pipeIn.vaddr。源码 isFirstIssue() 对应 entrance[6]|entrance[5]、
      isSwInstrPrefetch 对应 isSwPrefetch()&&isInstrPrefetch() 的编码映射为推断。
    precondition: |-
      pipeIn 输入合法；entrance/accessType 编码合法域未完全确认。
    observation: |-
      io_prefetchTrainHint、io_swInstrPrefetch_valid、io_swInstrPrefetch_bits_vaddr。
    timing: |-
      组合输出当拍生效，依赖当拍输入与边沿后 redirect 流水（kill）。
    source: LoadUnitS1/LoadUnitS1.sv#L317-L319,L874-L878; LoadUnitS1/design__load-s1.md#8; LoadUnitS1/NewLoadUnit.scala#L584,L785-L788
    basis: inferred
    next_action: |-
      向设计负责人确认预取提示条件、entrance[6:5] 与 accessType 编码及软件预取识别。
  - id: S1-PIPEOUT-PASS
    statement: |-
      在 pipeIn.valid=1 时，以下 pipeOut 字段于下一时钟沿逐位透传 pipeIn：
      entrance、accessType_instrType/pftType/pftCoh；uop isRVC/ftqPtr_flag/ftqPtr_value/
      ftqOffset/fuOpType/rfWen/fpWen/vecWen/v0Wen/pdest/robIdx_flag/robIdx_value/robIdx_isFormer/
      storeSetHit/waitSqIdx_first_flag/waitSqIdx_second_flag/waitSqIdx_value/loadWaitBit/
      loadWaitStrict/lqIdx_flag/lqIdx_value/sqIdx_first_flag/sqIdx_second_flag/sqIdx_value；
      vaddr、size、mask、align、unalignHead；replayQueueIdx、uncacheReplay、ncReplay。
      exceptionVec_{23,19,15,7,6} 透传见 S1-EXC；fullva/gpaddr/pbmt/tlbException/isForVSnonLeafPTE
      见 S1-TLB；paddr 见 S1-PADDR；uop_trigger 见 S1-TRIG；其余计算标志见对应要求。
    precondition: |-
      pipeIn 输入合法；时钟运行、reset 未置起；首次有效写前不比较未定义 payload。
    observation: |-
      io_pipeOut_bits_entrance/accessType_*/uop_*/vaddr/size/mask/align/unalignHead/
      replayQueueIdx/uncacheReplay/ncReplay 逐字段。
    timing: |-
      在 pipeIn.valid=1 的时钟沿后寄存器更新；空拍保持旧值；kill=1 时仍写入。
    source: LoadUnitS1/LoadUnitS1.sv#L482-L534,L749-L808; LoadUnitS1/NewLoadUnit.scala#L705-L748
    basis: inferred
    next_action: |-
      向设计负责人确认 pipeOut 透传字段全集与生成端口裁剪（exceptionVec 其余位等）的承接。
  - id: S1-REG
    statement: |-
      pipeOutValid <= ~kill & pipeIn.valid（时钟沿更新，异步复位清 0）；pipeOutBits 仅在
      pipeIn.valid=1 时写入（即使 kill=1 也写），否则保持旧值；payload 寄存器无复位。
      redirect 流水见 S1-REDIR-PIPE，perf 见 S1-PERF。
    precondition: |-
      时钟运行、reset 未置起；输入合法；检查器不得在首次 pipeIn.valid 写入前比较 payload。
    observation: |-
      io_pipeOut_valid 与 io_pipeOut_bits_* 全部字段。
    timing: |-
      寄存器在时钟沿更新；pipeOut payload 为写入后下一拍可见；空拍保持。
    source: LoadUnitS1/LoadUnitS1.sv#L450-L461,L482-L602,L749-L808; LoadUnitS1/design__load-s1.md#9; LoadUnitS1/NewLoadUnit.scala#L705-L748
    basis: inferred
    next_action: |-
      向设计负责人确认寄存器写使能、空拍保持与 payload 无复位约定。
  - id: S1-PERF
    statement: |-
      io_perf_0_value = {5'h0, Reg2(pipeIn.valid)}；io_perf_1_value = {5'h0,
      Reg2(pipeIn.valid & tlbResp.miss)}（直接用 miss 位，不经 valid 门控，不用 tlbMiss）；
      perf 寄存器无复位，bits[5:1] 恒 0。源码 generatePerfEvent 语义与 6 位计数含义未确认（OBS-PERF）。
    precondition: |-
      时钟运行、reset 未置起；输入合法；检查器不得在 perf 首次两拍更新前比较 perf。
    observation: |-
      io_perf_0_value 与 io_perf_1_value（6 位，仅 bit0 有效）。
    timing: |-
      相对输入延迟两拍；空拍时输入 0 仍按拍移位，非保持旧值。
    source: LoadUnitS1/LoadUnitS1.sv#L446-L449,L603-L606,L879-L880; LoadUnitS1/design__load-s1.md#9; LoadUnitS1/NewLoadUnit.scala#L811-L815
    basis: inferred
    next_action: |-
      向设计负责人确认 perf 两拍脉冲/计数语义与 6 位位宽定义。
  - id: S1-RESET
    statement: |-
      reset 为高有效异步复位（always @(posedge clock or posedge reset)），立即清
      redirectNext_valid_last_REG、redirectNextNext_valid_last_REG、pipeOutValid 为 0；
      pipeOutBits_*、redirectNext/NextNext bits、perf 寄存器不受 reset 影响。reset 期间组合
      输出仍按当前输入与清零后的 valid 寄存器计算；释放后按正常时钟沿更新。仿真未定义 SYNTHESIS 时
      ENABLE_INITIAL_REG_ 默认生效，但初始块仅在 RANDOMIZE_REG_INIT 下随机初始化；未定义宏时
      首次写前值不确定。
    precondition: |-
      reset 置起或释放后时钟运行；环境固定寄存器初始化语义。
    observation: |-
      复位期间与释放后 io_pipeOut_valid、组合 kill/paddr/tail 输出与首次有效写后的 payload。
    timing: |-
      异步复位立即生效；释放沿同步关系未规定，下一时钟沿恢复更新。
    source: LoadUnitS1/LoadUnitS1.sv#L450-L461,L608-L706; LoadUnitS1/design__load-s1.md#9; LoadUnitS1/NewLoadUnit.scala#L705
    basis: inferred
    next_action: |-
      向设计负责人确认复位范围、payload/redirect/perf 无复位的初值语义与复位释放同步要求。
  - id: S1-LEGAL
    statement: |-
      生成顶层无 pipeIn/pipeOut/tlbResp ready 端口，无 io.kill 输入；推断父层固定 ready=1。
      源码断言（生成 RTL 未保留）：pipeIn.valid & ~noQuery ⇒ tlbResp.valid；
      pipeIn.valid & uncacheReplay & ~kill ⇒ uncacheBypassResp.valid。
      未知/未证明编码：pftType/instrType/fuOpType 非标准组合、matchType=1、trigger 四槽链式组合、
      ring 指针回绕、entrance 非标准编码、ROB/LQ/SQ 年龄边界、prf/vector unit-stride 的 producer
      可达性。非法输入探针不得当作正常功能反例或通过证据。
    precondition: |-
      驱动方遵守生成端口方向/位宽与已声明合法前提；未确认域须单独标注。
    observation: |-
      输入端口清单与断言/合法域；生成 RTL 无断言，不能自动检测违反。
    timing: |-
      合法域约束适用于每个采样拍与复位/释放过程。
    source: LoadUnitS1/LoadUnitS1.sv#L46-L314; LoadUnitS1/NewLoadUnit.scala#L604-L606,L638,L755-L757,L798-L799; LoadUnitS1/design__load-s1.md#1,#5
    basis: open
    next_action: |-
      请父层/S0/StoreUnit/CSR 确认合法输入合同与端口裁剪决定，确认两条源码断言是否强制，
      并给出生产可达域限制。
checkpoints:
  - id: C-KILL
    requirement: S1-KILL
    stimulus: |-
      合法输入下构造当前 redirect、延迟 1 拍/2 拍 redirect 与 entrance[0] 为 0/1 的 pipeIn，
      覆盖 level=0/1、isFormer 四种组合、ROB flag/value ring 年龄边界与相同 entry 边界，以及
      pipeIn.valid=0 的空拍。
    observation: |-
      每个采样沿记录边沿前输入（pipeIn.*、io_redirect_*）；边沿后采样组合 kill 输出
      io_tlbReqKill、io_dcacheKill、io_sqForwardKill、io_sbufferForwardKill、io_uncacheForwardKill、
      io_dataPathMeta_valid（使用当拍输入与边沿后 redirect 流水），以及下一拍寄存器输出
      io_pipeOut_valid（使用边沿前 kill 与 pipeIn.valid）。
    comparison: |-
      与独立 kill 判定模型按输入历史逐拍比较，区分边沿前寄存器 kill 与边沿后组合 kill；
      完成义务：在有限窗口内比较全部采样拍（含空拍 kill=1 与复位清零），核对无未观测的额外
      kill 脉冲或 valid 残留。
  - id: C-REDIR-PIPE
    requirement: S1-REDIR-PIPE
    stimulus: |-
      连续多拍施加 io_redirect_valid=1/0 序列与不同 redirect 字段，覆盖 valid=0 时 bits 保持、
      两级 valid 移位、异步复位清零，以及延迟 1/2 拍 redirect 对 kill 的作用。
    observation: |-
      每个采样沿记录边沿前 io_redirect_valid/io_redirect_bits_*；边沿后通过延迟 1/2 拍组合
      kill 输出（io_tlbReqKill/io_dcacheKill/io_sqForwardKill/io_sbufferForwardKill/
      io_uncacheForwardKill/io_dataPathMeta_valid）与 io_pipeOut_valid 间接观察流水效果。
    comparison: |-
      与独立两级 valid/bits 流水模型比较匹配行为；完成义务：覆盖 valid 清零后的后续拍并核对
      不再出现残留 redirect kill，内部寄存器不直接读取作为预期。
  - id: C-PADDR
    requirement: S1-PADDR
    stimulus: |-
      覆盖 noQuery 0/1、uncacheBypassResp.valid 0/1、tlbHit/miss/noQuery 与 tlbResp 双端口地址
      组合，含 pipeIn.valid=0 时的组合输出与 tlbResp.valid=0 时的 paddr 选择。
    observation: |-
      边沿后当拍采样组合输出 io_tlbPAddr、io_dcachePAddr、io_storeForwardReq_paddr、
      io_mshrForwardReq_paddr、io_tldForwardReq_paddr；下一拍采样寄存器输出
      io_pipeOut_bits_paddr（仅 pipeIn.valid=1 时更新）。
    comparison: |-
      与独立三选一/双端口选择模型按输入字段比较，不读取 DUT 内部信号作为预期；完成义务：
      比较全部采样拍并核对 paddr 选择不依赖 tlbResp.valid，pipeIn.valid=0 时不误更新 payload。
  - id: C-TLB
    requirement: S1-TLB
    stimulus: |-
      覆盖 tlbHit/miss/noQuery 与 fullva/pbmt/gpaddr/tlbException/excp/isForVSnonLeafPTE 字段组合，
      含 tlbResp.valid=0 时 pipeIn.valid=1 的采样。
    observation: |-
      在 pipeIn.valid=1 的时钟沿后采样寄存器输出 io_pipeOut_bits_fullva、tlbAccessResult、pbmt、
      gpaddr、tlbException_vaNeedExt、tlbException_isHyper、isForVSnonLeafPTE；边沿前记录
      tlbResp.* 与 pipeIn.noQuery。
    comparison: |-
      与独立字段合并模型按输入字段比较；完成义务：覆盖全部导出字段的全部取值域并核对
      tlbAccessResult 三态（1/2/4）、pbmt 仅在 tlbHit 时取 pbmt_0 其余写 0；首次有效写前不比较
      payload。
  - id: C-EXC
    requirement: S1-EXC
    stimulus: |-
      构造 tlbHit 与 miss/noQuery 下 pf/af/gpf 的置位与清除组合，并透传其余已导出异常位
      exceptionVec_{23,19,15,7,6}。
    observation: |-
      在 pipeIn.valid=1 的时钟沿后采样 io_pipeOut_bits_uop_exceptionVec_{23,21,19,15,13,7,6,5,3}，
      边沿后当拍采样 io_unalignTail_bits_uop_exceptionVec_{23,19,15,7,6}。
    comparison: |-
      按 tlbHit 与 tlbResp 异常位计算独立预期并逐位比较；完成义务：覆盖全部已导出位与透传位，
      核对 pf/af/gpf 仅在 tlbHit 时置起；未导出异常位保持未证明，不写为不适用或通过。
  - id: C-TRIG
    requirement: S1-TRIG
    stimulus: |-
      在合法 CSR trigger 配置与 load 输入下覆盖标量 matchType=0/2/3、matchType=1、向量
      unit-stride 分支、prf、noQuery、四槽 action=0/1、chain/timing 与 triggerCanRaiseBpExp。
    observation: |-
      在 pipeIn.valid=1 的时钟沿后采样 io_pipeOut_bits_uop_trigger（4 位）与
      io_pipeOut_bits_uop_exceptionVec_3；边沿前记录 CSR 配置、pipeIn 与 tlbResp.fullva[49:0]；
      MemTrigger 保留为 DUT 内真实子模块。
    comparison: |-
      由独立 MemTrigger 语义模型按公开 CSR 与 load 输入（vaddr=tlbResp.fullva[49:0]、mask、
      isVectorUnitStride、isPrf）计算 triggerAction 并比较，noQuery 时预期 4'hF；完成义务：
      覆盖标量/向量/链式/升级各分支，未知编码（matchType=1、非法 chain 组合）单独标注。
  - id: C-BP
    requirement: S1-BP
    stimulus: |-
      触发 action 为 0、1、0xA、0xF 的合法配置及 triggerCanRaiseBpExp=0/1 组合。
    observation: |-
      在 pipeIn.valid=1 的时钟沿后采样 io_pipeOut_bits_uop_trigger、exceptionVec_3 与
      io_pipeOut_bits_shouldFastReplay；边沿前记录 triggerAction 相关输入。
    comparison: |-
      权威 bp 定义未确认（文档 triggerAction==0 vs RTL {0,A,1}），待确认后定义独立预期；
      当前不得算作已完成检查，未决项在验证规格中安排范围处置。
  - id: C-KILLPATH
    requirement: S1-KILLPATH
    stimulus: |-
      组合 kill、tlbMiss、tlbException、specialModeReplay 各自置起/清除的合法场景与空拍。
    observation: |-
      边沿后当拍采样 io_dcacheKill、io_sqForwardKill、io_sbufferForwardKill、
      io_uncacheForwardKill、io_dataPathMeta_valid 与 io_tlbReqKill。
    comparison: |-
      与独立布尔组合模型逐信号比较集合差异；完成义务：覆盖各置起源与空拍（pipeIn.valid=0 时
      dcache/sq/sbuffer/uncache kill=1、dataPathMeta_valid=0）；mshr/tld forward kill 无端口
      保持未证明。
  - id: C-SPECIAL
    requirement: S1-SPECIAL
    stimulus: |-
      在 specialMode=0/1 下构造 lqIdx 与 lqHeadPtr 相等/不等及 flag/value 边界。
    observation: |-
      在 pipeIn.valid=1 的时钟沿后采样 io_pipeOut_bits_specialModeReplay；边沿后当拍采样
      io_tlbReqKill、io_dcacheKill、io_sqForwardKill、io_sbufferForwardKill。
    comparison: |-
      权威比较字段未确认（文档 robIdx/robHeadPtr vs RTL lqIdx/lqHeadPtr），待确认后定义独立
      预期；当前不得算作已完成检查，未决项在验证规格中安排范围处置。
  - id: C-TLBREQKILL
    requirement: S1-TLBREQKILL
    stimulus: |-
      构造 instrType[2]、pftType[1:0]、pipeIn.valid、tlbResp.valid、fastMiss 的组合，含
      pipeIn.valid=0 与 specialModeReplay 置起场景。
    observation: |-
      边沿后当拍采样 io_tlbReqKill；边沿前记录 pipeIn.accessType、pipeIn.valid、tlbResp.valid/
      fastMiss 与 specialMode/lqHeadPtr。
    comparison: |-
      扩展项权威性未确认（文档无该扩展项），待确认后定义独立预期；当前不得算作已完成检查，
      未决项在验证规格中安排范围处置。
  - id: C-TAIL
    requirement: S1-TAIL
    stimulus: |-
      构造 unalignHead=1 的 pipeIn，覆盖 fuOpType[3:1]/fuOpType[3] 各尺寸、vaddr[3:0] 边界
      （含 15、12 等跨行点）、fullva 高位进位与 vaddr/fullva 回绕，并包含被 kill 的 head。
    observation: |-
      边沿后当拍采样 io_unalignTail_valid 与 io_unalignTail_bits_vaddr/fullva/mask；边沿前
      记录 pipeIn.valid/unalignHead/vaddr/fullva/fuOpType 与 kill 条件。
    comparison: |-
      与独立下一行地址与溢出掩码模型逐字段比较（mask 公式含低 4 位可非零），完成义务：
      覆盖各尺寸与回绕边界并核对 tail 未被 kill 门控；缺失 entrance/size/noQuery 等字段保持
      未证明。
  - id: C-TAIL-PASS
    requirement: S1-TAIL-PASS
    stimulus: |-
      构造 unalignHead=1 的 pipeIn，遍历全部已导出透传字段的不同取值，并包含被 kill 的 head。
    observation: |-
      边沿后当拍采样 io_unalignTail_bits_* 的 accessType_instrType/pftType/pftCoh、uop 子集、
      exceptionVec_{23,19,15,7,6}、paddr、mshrId、replayQueueIdx、uncacheReplay、ncReplay。
    comparison: |-
      与 pipeIn 当拍输入逐字段比较；完成义务：覆盖全部已导出透传字段并核对 paddr 保持未翻译
      原值、透传不受 kill 门控；缺失 entrance/size/noQuery 等字段保持未证明。
  - id: C-REPLAY
    requirement: S1-REPLAY
    stimulus: |-
      组合 unalignTail.valid、unalignTail_ready、tlbMiss、tlbException 与 bp 条件，含
      noQuery=0/1 与 pipeIn.valid=0。
    observation: |-
      在 pipeIn.valid=1 的时钟沿后采样 io_pipeOut_bits_shouldFastReplay；边沿前记录 pipeIn.*、
      tlbResp.miss/valid、io_unalignTail_ready、tlbException 与 bp 条件。
    comparison: |-
      与独立布尔模型按输入与历史比较；完成义务：覆盖各条件真/假组合并核对 tlbMiss 不受
      noQuery 门控；bp 关联项在 bp 未确认前保持不确定。
  - id: C-NUKE-CAUSE
    requirement: S1-NUKE-CAUSE
    stimulus: |-
      构造 staNukeQueryReq_0/1（matchType=0/1/2/3）与 staS2HeadNukeQueryReq_0/1 的
      paddr/mask/ROB 年龄匹配组合，及 tlbHit/noQuery 门控组合。
    observation: |-
      在 pipeIn.valid=1 的时钟沿后采样 io_pipeOut_bits_cause_11；边沿前记录四个 nuke 查询槽
      字段、paddr 来源与 pipeIn.robIdx/mask/noQuery。
    comparison: |-
      查询槽范围与 S2Head matchType 规则未确认，待确认后定义独立预期；当前不得算作已完成
      检查，未决项在验证规格中安排范围处置。
  - id: C-NUKE-FAST
    requirement: S1-NUKE-FAST
    stimulus: |-
      构造四个 nuke 查询槽 valid=0/1、sqIdx 身份匹配/不匹配与 storeSetHit/waitSqIdx 组合。
    observation: |-
      在 pipeIn.valid=1 的时钟沿后采样 io_pipeOut_bits_fastReplayNukeFirst；边沿前记录四个
      nuke 查询槽 sqIdx/valid、pipeIn.storeSetHit 与 waitSqIdx。
    comparison: |-
      查询槽范围未确认，待确认后定义独立预期；当前不得算作已完成检查，未决项在验证规格中
      安排范围处置。
  - id: C-META
    requirement: S1-META
    stimulus: |-
      覆盖 uncacheReplay/ncReplay 组合、paddr 低位、fuOpType/fpWen/unalignHead 透传与 noQuery 组合。
    observation: |-
      边沿后当拍采样 io_dataPathMeta_valid 与 io_dataPathMeta_bits_bankOffset/fuOpType/fpWen/
      isNCReplay/isMMIOReplay/isUnalignHead；边沿前记录 pipeIn 与 paddr 来源。
    comparison: |-
      与独立字段映射模型逐字段比较；完成义务：覆盖全部字段组合与 pipeIn.valid=0/kill=1 时
      valid=0；traceRTL 与缺失 forward kill 保持未证明。
  - id: C-PREF
    requirement: S1-PREF
    stimulus: |-
      覆盖 entrance[6:5] 组合、instrType[2]/pftType[1:0] 软件预取标志与 kill 置起/清除。
    observation: |-
      边沿后当拍采样 io_prefetchTrainHint、io_swInstrPrefetch_valid 与
      io_swInstrPrefetch_bits_vaddr；边沿前记录 pipeIn.valid/entrance/accessType/vaddr 与 kill 源。
    comparison: |-
      与独立布尔模型逐信号比较；完成义务：覆盖 entrance/accessType 全部组合与 kill 门控差异，
      entrance/accessType 编码未确认部分单独标注。
  - id: C-PIPEOUT-PASS
    requirement: S1-PIPEOUT-PASS
    stimulus: |-
      连续有效拍送入可区分的 pipeIn 字段取值（含全 0、全 1、交替模式），并在有效拍间插入空拍。
    observation: |-
      在 pipeIn.valid=1 的时钟沿后逐字段采样 io_pipeOut_bits_entrance/accessType_*/uop_*/
      vaddr/size/mask/align/unalignHead/replayQueueIdx/uncacheReplay/ncReplay；边沿前记录
      pipeIn 对应字段。
    comparison: |-
      与边沿前 pipeIn 逐字段比较；完成义务：覆盖全部已导出透传字段、核对空拍保持与 kill 拍
      仍写入，首次有效写前不比较未定义 payload。
  - id: C-REG
    requirement: S1-REG
    stimulus: |-
      连续有效/空拍与 kill 拍序列、tlbResp 字段组合，覆盖 payload 保持与 kill 拍仍写入。
    observation: |-
      在时钟沿后采样 io_pipeOut_valid 与 io_pipeOut_bits_* 全部字段；边沿前记录 pipeIn.valid/
      kill 与输入字段；pipeOutValid 采边沿前 kill 与 valid，payload 在边沿前 pipeIn.valid=1 时写入。
    comparison: |-
      与独立寄存器时序模型比较；完成义务：核对 pipeOutValid=~kill&pipeIn.valid、kill 拍仍写
      payload、空拍保持，且首次有效写前不比较未定义 payload。
  - id: C-PERF
    requirement: S1-PERF
    stimulus: |-
      构造 pipeIn.valid 与 tlbResp.miss/valid 连续序列，含 pipeIn.valid=0 且 miss=1 的组合。
    observation: |-
      连续每拍采样 io_perf_0_value 与 io_perf_1_value（6 位）；边沿前记录 pipeIn.valid 与
      tlbResp.miss；输出相对输入延迟两拍。
    comparison: |-
      与独立两拍移位模型比较；完成义务：核对 perf_0=Reg2(valid)、perf_1=Reg2(valid & miss)、
      bits[5:1]=0，且在首次两拍已知输入更新前不比较未定义值。
  - id: C-RESET
    requirement: S1-RESET
    stimulus: |-
      在时钟运行与存在有效/在途状态时施加异步复位并释放，随后送首次有效输入，覆盖复位期间
      与释放后多拍。
    observation: |-
      复位期间与释放后每拍采样 io_pipeOut_valid、组合输出（io_tlbReqKill/io_dcacheKill/
      io_sqForwardKill/io_sbufferForwardKill/io_uncacheForwardKill/io_dataPathMeta_valid/
      io_unalignTail_valid）与首次有效写后的 io_pipeOut_bits_*。
    comparison: |-
      与复位模型比较三个 valid 控制位异步清零；完成义务：核对 payload/redirect bits/perf 未被
      复位改变，不在首次有效写前比较未定义 payload/perf。
  - id: C-LEGAL
    requirement: S1-LEGAL
    stimulus: |-
      构造合法域边界输入（含源码两条断言允许的合法组合、tlbResp.valid 条件、uncacheBypass 条件）
      并单列未知/非法探针，不将其混入功能反例。
    observation: |-
      核对输入端口方向/位宽、无 ready/无 io.kill 的接口形状与生成 RTL 无断言；在合法与非法
      探针下分别记录 io_pipeOut_valid 与组合 kill 输出。
    comparison: |-
      与父层/S0/StoreUnit/CSR 合同对账；完成义务：未确认合法域保持 open，不按端口现状缩小
      要求，非法探针不当作正常功能反例或通过证据。

```

### 规格复核记录（3.4.2）

- 核对范围：原始依据 `LoadUnitS1/design__load-s1.md#1-#11`、`LoadUnitS1/LoadUnitS1.sv`、
  `LoadUnitS1/MemTrigger.sv`、`LoadUnitS1/NewLoadUnit.scala`、`design__README.md`、
  `verification__README.md` 与 `behavior_groups`（15 族）、`requirements`（22 条）、
  `checkpoints`（22 条）逐项对照，核对原文语义、独立要求是否都写入规格且有检查办法。
- 实际修正：新增 S1-PIPEOUT-PASS/C-PIPEOUT-PASS 补齐 pipeOut 透传字段要求（原仅隐含在端口表与
  S1-REG 写入时序中）；细化 S1-TRIG 的向量 mask 命中与链式槽触发条件；补充 S1-RESET 中仿真
  默认定义 ENABLE_INITIAL_REG_ 的说明；3.2 拆分出的 S1-REDIR-PIPE、S1-PADDR、S1-TAIL-PASS、
  S1-NUKE-CAUSE/S1-NUKE-FAST、S1-PERF 已与来源及 RTL 行号逐项核对并同步 behavior_groups 与
  checkpoints 引用。
- 待确认项：S1-BP、S1-SPECIAL、S1-TLBREQKILL、S1-NUKE-CAUSE、S1-NUKE-FAST、S1-LEGAL 保持 open；
  观察缺口 OBS-EXCVEC、OBS-TAIL-META、OBS-KILL-IN、OBS-READY、OBS-FWDKILL、OBS-DEBUG、OBS-VEC、
  OBS-TRACERTL、OBS-PERF、OBS-PBMT、OBS-S2NUKE-MT 保持未证明；本次无独立输入文档，未补造逐行
  映射，后续在 `ut_project/docs/spec/verification/LoadUnitS1.md` 安排场景与范围处置。

## 可观察性与剩余范围

所有已导出功能输出可从 `LoadUnitS1` 公开端口观察；`MemTrigger` 为真实子模块，其内部节点不单独
导出，只能通过 `uop_trigger` 与 exceptionVec_3 间接检查。S1-BP、S1-SPECIAL、S1-TLBREQKILL、
S1-NUKE-CAUSE、S1-NUKE-FAST、S1-LEGAL 因文档/RTL/源码冲突或合法域未确认保持 `open`，当前不计入通过范围；确认后需
补齐独立预期与定向比较。源码语义与生成端口之间的裁剪/缺失（OBS-EXCVEC、OBS-TAIL-META、
OBS-KILL-IN、OBS-READY、OBS-FWDKILL、OBS-DEBUG、OBS-VEC、OBS-TRACERTL、OBS-PERF、OBS-PBMT、
OBS-S2NUKE-MT）保持留下状态，写明关闭条件与承接方，不按现有端口缩小要求。未取得设计负责人签核
前，全部 `inferred` 需求均不能宣称独立确认。本阶段仅完成功能与端口理解及规格补强，不运行 DUT、
不提前编写全量用例，不声称已验证任何行为。
