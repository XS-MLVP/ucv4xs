
# LoadUnitS0 设计规格

## 1. 输入盘点与版本

本规格对应本次固定输入的独立 UT 工程 `ut_project`（testbench `loadunits0`，bench 根目录 `.`）。输入盘点由 `UTProject(action="inspect")` 生成并由本阶段核对；`ut_project/results/input_inventory.json` 中的真实资料、RTL 哈希、DUT 映射与工程入口与当前工作区一致，本阶段不覆盖该文件。

| 输入项 | 实际值 / 来源 | 说明 |
|---|---|---|
| DUT top | `LoadUnitS0` | 模块端口无 Verilog parameter，位宽全部为固定常量 |
| 真实子模块 | `Arbiter7_LoadStageIO` | `LoadUnitS0.sv` 内实例化 `RequestSources_arb`，必须使用真实 RTL，不用 Python 模型替换 |
| RTL | `LoadUnitS0/LoadUnitS0.sv` sha256 `38c6bfaaf765cdcee0931f3a9089f869f11d3563cbc3ac61680a1d89384a911a` | 由 CIRCT firtool-1.162.0-param 生成 |
| RTL | `LoadUnitS0/Arbiter7_LoadStageIO.sv` sha256 `700e2e2daf65731d790b30e3e8dab3ca94436c6e66e52556887b830086140d0d` | 固定优先级 5 路仲裁器 |
| 上游源码 | `LoadUnitS0/NewLoadUnit.scala` sha256 `02e6616754d9c8a414fcb56357c8f9d77e2ffa3f9f9432a2af38c4fae5e1bf05` | `LoadUnitS0` 定义于该文件，仅作行为核对参考 |
| 文件清单 | `LoadUnitS0/filelist.f` | 依次列出 `Arbiter7_LoadStageIO.sv` 与 `LoadUnitS0.sv` |
| 文档模式 | `derive`，`documents={}` | 启动输入中没有登记为独立依据的需求/合同文档 |
| 验证侧摘要 | `LoadUnitS0/design__load-s0.md`、`design__README.md`、`verification__README.md` | 验证侧从 RTL/源码整理，未声明设计 owner 批准，不能作为 `confirmed` 独立依据 |
| 工程入口 | `ut_project/workspace.json`、`env/__init__.py`、`tests`、`docs/spec/design/LoadUnitS0.md`、`docs/spec/verification/LoadUnitS0.md` | 骨架已由 `scaffold` 建立；环境与用例尚未实现，本阶段不声称已验证 |
| 构建配方 | `runtime_options.ut_native_build_recipe=null` | 后续构建阶段按实际输入调用 `BuildToffeeDUT` |

由于 `document_mode=derive` 且没有独立文档，本阶段所有行为要求只标记为 `inferred` 或 `open`，不写 `confirmed`；仅从 RTL 推断的结果不能成为独立正确性证明。

## 2. DUT 范围与责任边界

`LoadUnitS0` 是 `NewLoadUnit` 的第一级：把四条输入 lane（`unalignTail`、`replay`、`fastReplay`、`ldin`）归一化为 `LoadStageIO` 载荷，经 `Arbiter7_LoadStageIO` 固定优先级仲裁后，派生对齐/跨 16B/128 位属性，向 TLB、DCache、SQ/Sbuffer forward、uncache/MSHR/TLD forward、uncache bypass 和 wakeup 输出请求，并把选中 beat 写入单个输出寄存器 `pipeOut`。

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| 四 lane 编码与载荷 | 本层：entrance 重编码、载荷透传、ldin 地址/size/mask/pft/noQuery 合成；来源为生成 RTL 与验证侧摘要（inferred） | R-LANE-ENTR、R-LANE-LDIN、R-LANE-FIELDS | 上游字段合法域与编码含义待 owner 确认 |
| replay 拆分与年龄 | 本层：hi/lo replay 判定、ring lqIdx 年龄比较、更年轻 replay 本拍丢弃 | R-ORDER-SPLIT、R-ORDER-YOUNG | ring 年龄语义与上游合法性待确认 |
| 固定优先级仲裁 | 本层：5 路仲裁与 `dcacheReq.ready` 反压下的 ready 位图；子模块 `Arbiter7_LoadStageIO` 为真实 RTL | R-ARB-PRIO、R-ARB-READY | 端口压力不等于生产可达，需上游合同 |
| 对齐与跨 16B | 本层：align、crossBank/unalignHead、wakeup 抑制 | R-ALIGN、R-ALIGN-CROSS | size>=4 与 prefetch 的合法语义待确认 |
| 128 位请求 | 本层：`is128Req` 标记 | R-128 | 与下游 DCache 的消费约定不在本 DUT |
| TLB 请求 | 本层：TLB valid/地址/控制字段；`fastReplay` 不发起翻译 | R-TLB-REQ、R-TLB-FIELDS | 与验证侧摘要存在字段差异，见第 4 节 |
| DCache 请求 | 本层：prefetch_i 与 uncache replay 抑制、cmd/instrtype/vaddr/mask/lqIdx | R-DCACHE-REQ、R-DCACHE-FIELDS | DCache 响应与 miss 流程由外部承接 |
| Forward / bypass | 本层：SQ/Sbuffer 常发；uncache/MSHR/TLD 仅高优先级 replay；uncache bypass 字段 | R-FWD-SQSB、R-FWD-REPLAY | MSHR/TLD/uncache 协议响应由外部承接 |
| Wakeup | 本层：scalar lane wakeup 有效性与 pdest 选择；crossBank 抑制 | R-WAKEUP | 唤醒后消费与异常处理由 S1+ 承接 |
| 输出寄存器与计数 | 本层：单深度 `pipeOut` 更新/保持、无 flush、perf 两拍延迟、lrqAlloc 请求 | R-REG-PIPEOUT、R-PERF、R-LRQALLOC | LRQ 实际分配与下游反压由上层承接 |
| 时钟/复位与握手协议 | 本层：posedge clock；异步高有效 reset 仅清 `pipeOutValid`；四个输入 decoupled valid/ready、`dcacheReq.ready` 反压；无 `tlbReq` ready、无 `pipeOut` ready、无 flush/kill/时钟门控 | R-CLK-RESET、R-HANDSHAKE | 缺外部时钟/复位与 ready 保持协议合同 |
| 观察精度与导出裁剪 | 本层：现有导出端口可见的字段与位宽；Scala 消费者需要的裁剪字段保持未证明 | R-OBS-PORT | 缺消费者合同，保持 open |
| 合法域与复位 | 待确认：输入合法域、复位后数据寄存器语义 | R-LEGAL-DOMAIN、R-RESET-UNDEF | 缺 owner 合同，保持 open |

`LoadUnitS0` 没有每 lane 的输入缓冲：lane 输入到仲裁输出是组合路径，`dcacheReq.ready=0` 时源 `ready=0`，生产者在握手前撤销 `valid` 会丢失请求；是否要求上游保持 `valid/bits` 由合法域合同确认（R-LEGAL-DOMAIN）。本 DUT 只有单个输出寄存器 `pipeOut`，没有 `pipeOut` 下游 ready 反压，也没有 flush/kill 输入。

不在本次 DUT 责任范围内：S1–S4、DataPath 的后续处理；TLB/DCache/SQ/Sbuffer/MSHR/TLD/Uncache 的协议响应；LRQ 实际存储与分配；整核/跨族集成。上游 Scala 中存在的 `prefetchReq`（高/低置信 prefetch lane）、`fastReplayCanAccept`、`debugInfo`、`replacementUpdated`、`pfSource` 以及 `pipeOut.ready` 未出现在本次生成的 `LoadUnitS0.sv` top 中，按生成 RTL 的实际端口验证，不凭 Scala 增补端口或改写 RTL；这些裁剪字段作为观察缺口登记在 3.3 节 OBS 清单与 R-OBS-PORT。

### 2.1 来源归类与未分类项

按 requirements-boundary 方法，行为族只按发生条件、后果与本层责任拆分，先由 port/状态/上下游接口反查应有行为，再核对已有需求归属；不使用“其他”兜底族。全部 25 条 requirements 均且仅归入一个 behavior_group：G-LANE 3 条（R-LANE-ENTR/R-LANE-LDIN/R-LANE-FIELDS）、G-ORDER 2 条、G-ARB 2 条、G-ALIGN 2 条、G-128 1 条、G-TLB 2 条、G-DCACHE 2 条、G-FWD 2 条、G-WAKEUP 1 条、G-REG 3 条、G-LEGAL 4 条、G-OBS 1 条；没有未归属需求。

| 输入来源 | 归类去向 | 依据状态与说明 |
|---|---|---|
| `LoadUnitS0/LoadUnitS0.sv` | G-LANE、G-ORDER、G-ARB、G-ALIGN、G-128、G-TLB、G-DCACHE、G-FWD、G-WAKEUP、G-REG、G-LEGAL、G-OBS | 生成 RTL，是候选行为与实际观察点来源；只支持 `inferred`，不能构成独立正确性证明 |
| `LoadUnitS0/Arbiter7_LoadStageIO.sv` | G-LANE、G-ARB、G-LEGAL | 真实子模块固定优先级仲裁；不继承历史独立验证结论 |
| `LoadUnitS0/NewLoadUnit.scala` | G-LANE、G-OBS（OBS-07..OBS-18） | 上游 Chisel 源码；仅用于核对字段来源与裁剪缺口，未导出端口不增补、不按端口改小要求 |
| `LoadUnitS0/design__load-s0.md` | 各行为族候选交叉核对；差异见第 4 节风险 2 与 OBS-15 | 验证侧摘要，非设计 owner 批准的独立依据；与 RTL 冲突时保留两侧证据 |
| `LoadUnitS0/design__README.md`、`LoadUnitS0/verification__README.md` | 工程索引/背景，无新增本 DUT 可测行为，无行为族 | 验证侧索引，不写 `confirmed`；其引用的 `load_s0` 合同正文不在本工作区，属外部资料缺口（见 G-LEGAL、G-OBS 的 next_action） |
| `LoadUnitS0/filelist.f`、`ut_project/results/input_inventory.json` | 构建清单与输入盘点元数据，不含功能行为 | 不分配行为族 |
| `ut_project/docs/spec/design/LoadUnitS0.md` | 当前维护的设计规格本体 | 自写文档不构成独立依据 |

未分类来源留项：输入资料中没有未归类的新行为源；owner 接口合同、消费者字段合同与生成裁剪说明的缺位已在 G-LEGAL、G-OBS 及对应 `open/inferred` requirements 中显式保留。行为族只声明分组、来源与本层责任，不定义激励代码，也不声称已验证。

## 3. 接口与观察精度

### 3.1 时钟、复位与端口方向/位宽核对

| 项目 | 方向/位宽 | 真实 RTL 位置 | 约定与结论 |
|---|---|---|---|
| `clock` | input 1 bit | `LoadUnitS0.sv#L47`；`always @(posedge clock)` L496,L503 | 仅上升沿有效；无时钟使能、无门控、无下降沿逻辑 |
| `reset` | input 1 bit | L48；`always @(posedge clock or posedge reset)` L496-L501 | 高有效异步复位，仅清 `pipeOutValid`；`pipeOutBits_*` 与 perf 寄存器在无复位的 `always @(posedge clock)` 块内（L503-L597） |
| `io_unalignTail_*` | valid input 1；ready output 1；bits 输入见下 | L95-L136,L669-L711 | Decoupled 输入通道；ready=`in0_ready`（L969） |
| `io_replay_*` | valid input 1；ready output 1；bits 输入见下 | L137-L178,L712-L752,L798-L838 | Decoupled 输入通道；ready 为组合表达式（L970-L972） |
| `io_fastReplay_*` | valid input 1；ready output 1；bits 输入见下 | L179-L222,L753-L797 | Decoupled 输入通道；ready=`in2_ready`（L973） |
| `io_ldin_*` | valid input 1；ready output 1；bits 输入见下 | L223-L250,L839-L875 | Decoupled 输入通道；ready=`in5_ready`（L974） |
| `io_lrqAllocIndex` | input 6 bit | L257；L875 | 仅作为 ldin 的 `replayQueueIdx` 透传 |
| `io_dcacheReq_ready` | input 1 bit | L271；L379,L876 | 仲裁 `out_ready`，反压全部源 `ready` 与 `pipeIn_valid`；无 `tlbReq` ready 输入 |
| `io_pipeOut_valid/bits` | output；valid 1；bits 见下 | L49-L94；L922-L968 | 寄存器输出；无 `pipeOut` ready 输入、无 flush/kill |
| 源 ready 输出 | output 1 bit ×4 | L95,L137,L179,L223,L969-L974 | 组合输出；只在 `valid&ready` 上升沿记接受 |
| `io_lrqAlloc_*` | output valid 1 + robIdx(flag,value[7:0],isFormer)+lqIdx(flag,value[6:0]) | L251-L256,L975-L980 | 组合输出 |
| `io_tlbReq_*` | output valid 1；vaddr[49:0]；fullva[63:0]；checkfullva；cmd[2:0]；hyperinst；hlvx；kill；fromHwPrefetch；no_translate；debug_robIdx(flag,value[7:0],isFormer) | L258-L270,L981-L1003 | 组合 valid/bits，无 ready 输入 |
| `io_dcacheReq_*` | output valid 1；cmd[4:0]；vaddr[49:0]；vaddr_dup[49:0]；mask[15:0]；instrtype[3:0]；lqIdx(flag,value[6:0]) | L272-L279,L1004-L1020 | 组合 valid/bits；反压输入为 `io_dcacheReq_ready` |
| `io_is128Req` | output 1 bit | L280,L1021-L1035 | 组合输出，不受 ready 门控 |
| `io_sqSbForwardReq_*` | output valid + vaddr[49:0] + sqIdx(first_flag,second_flag,value[5:0]) + size[2:0] + loadWaitBit/Strict + waitSqIdx(first_flag,second_flag,value[5:0]) | L281-L291,L1036-L1054 | 组合输出 |
| `io_uncacheForwardReq_*` | output valid + vaddr[49:0] | L292-L293,L1055-L1056 | 组合输出 |
| `io_mshrForwardReq_*` / `io_tldForwardReq_*` | output valid + mshrId[3:0] | L294-L297,L1057-L1060 | 组合输出 |
| `io_uncacheBypassReq_*` | output valid + lqIdx(flag,value[6:0]) + isNCReplay + isMMIOReplay | L298-L302,L1061-L1067 | 组合输出 |
| `io_wakeup_*` | output valid + rfWen + fpWen + pdest[7:0] | L303-L306,L1068-L1091 | 组合输出 |
| `io_perf_0/1_value` | output [5:0] ×2 | L307-L308,L1092-L1093 | 1 位事件的两拍延迟寄存，高 5 位恒 0 |

端口位宽/字段明细（生成 RTL 实际端口）：

- 四条输入 lane 的 `bits` 均含 `uop_*` 子集：`exceptionVec_{23,19,15,7,6}`、`isRVC`、`ftqPtr_flag/value[5:0]`、`ftqOffset[4:0]`、`fuOpType[11:0]`、`rfWen/fpWen/vecWen/v0Wen`、`pdest[7:0]`、`robIdx_flag/value[7:0]/isFormer`、`storeSetHit`、`waitSqIdx_{first,second}_flag/value[5:0]`、`loadWaitBit`、`loadWaitStrict`、`lqIdx_flag/value[6:0]`、`sqIdx_{first,second}_flag/value[5:0]`。
- `io_unalignTail_bits`：另有 `accessType_instrType[2:0]`、`accessType_pftType[1:0]`、`accessType_pftCoh`、`vaddr[49:0]`、`fullva[63:0]`、`mask[15:0]`、`paddr[47:0]`、`mshrId[3:0]`、`replayQueueIdx[5:0]`、`uncacheReplay`、`ncReplay`；无 `size`、`noQuery`、`forwardDChannel` 输入。
- `io_replay_bits`：另有 `entrance[7:0]`、`accessType_instrType[2:0]`、`vaddr[49:0]`、`fullva[63:0]`、`size[2:0]`、`mask[15:0]`、`mshrId[3:0]`、`replayQueueIdx[5:0]`、`forwardDChannel`、`uncacheReplay`、`ncReplay`；无 `accessType_pftType/pftCoh`、`paddr`、`noQuery` 输入。
- `io_fastReplay_bits`：另有 `entrance[7:0]`、`accessType_instrType[2:0]`、`accessType_pftType[1:0]`、`accessType_pftCoh`、`vaddr[49:0]`、`fullva[63:0]`、`size[2:0]`、`mask[15:0]`、`paddr[47:0]`、`mshrId[3:0]`、`replayQueueIdx[5:0]`、`uncacheReplay`、`ncReplay`；无 `noQuery`、`forwardDChannel` 输入。
- `io_ldin_bits`：另有 `fuOpType[11:0]`、`src_0[63:0]`、`imm[63:0]`、`robIdx_*`、`pdest[7:0]`、`rfWen/fpWen/vecWen/v0Wen`、`isRVC`、`ftqIdx_flag/value[5:0]`、`ftqOffset[4:0]`、`loadWaitBit`、`waitSqIdx_*`、`storeSetHit`、`loadWaitStrict`、`lqIdx_*`、`sqIdx_*`；无 `paddr/mshrId/uncacheReplay/ncReplay/exceptionVec/entrance` 输入。
- `io_pipeOut_bits` 是上述 `uop_*` 子集 + `entrance[7:0]`、`accessType_*`、`vaddr[49:0]`、`fullva[63:0]`、`size[2:0]`、`mask[15:0]`、`paddr[47:0]`、`noQuery`、`align`、`unalignHead`、`mshrId[3:0]`、`replayQueueIdx[5:0]`、`uncacheReplay`、`ncReplay` 的寄存器快照。

### 3.2 观察精度约定

- `pipeOutBits_*` 仅在 `pipeOut_valid=1` 时比较；复位只清 `pipeOutValid`，`pipeOutBits_*` 与 perf 寄存器没有复位值，`pipeOut_valid=0` 时的载荷位不保证，不能作为检查依据。生成 RTL 在 `ENABLE_INITIAL_REG_`/`RANDOMIZE_REG_INIT` 下的初始随机化不是功能复位，不能作为期望。
- `pipeOutBits_*` 在 `pipeIn_valid=1` 的上升沿从仲裁输出与派生 `align/unalignHead` 载入，空拍保持上一拍值；`pipeIn_valid=arb.out_valid & dcacheReq.ready`（L379,L496-L501），本 DUT 没有 `pipeOut` 下游 ready 反压，也没有 flush/kill 输入。
- `replay_ready` 是 `entrance[1]&in1_ready | replayIsLoPrio&in3_ready` 的组合表达式，在 `replay_valid=0` 时仍可能为 1，属于 don't-care 组合值，不能在无 valid 时当成接受事件；其余源 ready 在无 valid 时也可能为 1，均只按 `valid&ready` 记接受。
- `tlbReq.valid`、各源 ready 与 `pipeIn_valid` 受 `dcacheReq.ready` 门控；反压期间不能把组合输出当作已发射事务。`is128Req` 不按 ready 门控（`io_unalignTail_valid` 直接参与），`wakeup.valid` 的 need* 需 lane 被接受（含 ready），二者在反压/空闲拍的值不能当作事务结论。
- `perf_0_value`、`perf_1_value` 是 1 位事件（`pipeIn_valid`、`arb.out_valid & ~dcacheReq.ready`）经过两级上升沿延迟的脉冲，不是累计计数，高 5 位恒 0；无复位，复位后前两拍的值取决于复位前寄存器状态，不能与当拍事件直接对齐。
- 无 lane 有效时仲裁输出默认常量（`entrance=0x80`、`instrType=3'h4`、`pftType=0`、`pftCoh=0`、`size=0`、`mask=0`、`noQuery=1` 等，Arbiter L262-L658）；此时 `arb.out_valid=0`，这些默认值不属于有效事务，不能作为期望或“空闲行为”验收依据。
- 生成 RTL 中 `fastReplay` 的 `noQuery` 在仲裁输出被置 1；`replayHi`/`replayLo` 的 `pftType/pftCoh/paddr` 被强制为 0，其中 `noQuery=uncacheReplay`；`unalignTail` 的 `size` 被强制为 4、`noQuery` 为 0；`ldin` 的 `paddr/mshrId/uncacheReplay/ncReplay/exceptionVec` 为 0。以上为 RTL 观察到的候选行为，需独立确认。
- `unalignTail`/`replay`/`fastReplay`/`ldin` 的输入通道均无内部缓冲；`dcacheReq.ready=0` 时源 `ready=0`，上游若撤销 `valid` 本拍请求即不存在；`valid` 保持义务属于 R-LEGAL-DOMAIN（open）。

### 3.3 观察点精度清单（OBS-*）

按 `observation-precision` 方法对语义宽度、源码读写者、实际导出端口三向核对。下表与 R-OBS-PORT 关联；“留下”项不因当前端口裁剪而降低要求。

| id | 字段/行为 | 内部语义宽度/来源 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-01 | ldin `imm` 截取 | 输入 `imm[63:0]`，RTL 仅用 `imm[11:0]` 符号扩展（L368,L870；Scala L186-L187） | `pipeOut.vaddr/fullva` | 上游应保证有效宽度 | 留下：`imm[63:12]` 被忽略，合法域未确认 | owner 合同确认 `imm` 高位是否 don't-care/符号扩展 | 上游 IQ/ExuInput | 高 52 位非零时本层丢失信息 |
| OBS-02 | ldin `src_0` 高位 | `src_0[63:0]`；`vaddr=(src_0[49:0]+sext) mod 2^50`，`fullva=(src_0+sext) mod 2^64`（L367-L368,L869-L870） | `pipeOut.vaddr/fullva` | 50 位 vaddr 与 64 位 fullva | 留下：两条公式独立截断，`src_0[63:50]` 非零或进位不同时 `vaddr != fullva[49:0]` | owner 确认 `src_0` 合法值域与一致性要求 | 上游 ExuInput | 期望模型须分别计算，不得用 `fullva[49:0]` 代替 `vaddr` |
| OBS-03 | ldin `mask` 截取 | `genVWmask` 内部 31 位移位后取 `[15:0]`（L371-L378,L873） | `pipeOut.mask[15:0]` | DCache/SQ forward 用 16B mask | 留下：仅 16 位可见，移位高位丢弃 | owner 确认 16B mask 语义及 size/vaddr 合法域 | 下游 DCache | 期望模型按 16 位截断比较 |
| OBS-04 | ldin 异常位 | ldin 无 `exceptionVec` 输入，仲裁 `in_5` 未接 exceptionVec，输出恒 0（Arbiter L295-L334） | `pipeOut.uop_exceptionVec_*` | S1+ 可能需要异常位 | 留下：ldin 路径异常位恒 0，是否应传递未确认 | owner 确认 ldin 异常来源与生成裁剪 | 上游 ExuInput/生成流程 | 不能把观察到的 0 当作已证明的正确异常语义 |
| OBS-05 | uop exceptionVec 仅 5 位导出 | `DynInst.exceptionVec` 语义宽 24 位；导出仅 23/19/15/7/6，输入也仅这五位（L54-L58 等） | `pipeOut.uop_exceptionVec_*` | S1+ 可能需要其余异常位 | 留下：其余位无端口 | owner 确认其余异常位来源/承接 | 生成端口/上层 | 完整异常语义未建立 |
| OBS-06 | `fuOpType` 位域解释 | 12 位输入/输出透传；RTL 用 `[3:0]` 解释 size/prefetch，`[6:0]` 给 hyperinst/hlvx，`[11:0]` 透传 | `pipeOut.uop_fuOpType`、`tlbReq.hyperinst/hlvx` | 下游需要完整编码 | 留下：编码表未由独立文档确认 | owner 提供 LSUOpType 编码表 | 上游/下游 | 模型需独立编码表，不照抄 RTL 位切片 |
| OBS-07 | `sqSbForwardReq` 缺字段 | Scala `StoreForwardReqS0` 含 `vaddr,sqIdx,size,loadWaitBit,loadWaitStrict,ssid,storeSetHit,waitSqIdx`（Scala L344-L352）；导出无 `ssid`/`storeSetHit`（RTL L281-L291） | `io_sqSbForwardReq_*` | SQ/Sbuffer 可能消费 `ssid`/`storeSetHit` | 留下：字段未导出 | owner 确认消费者是否仍需该字段 | SQ/Sbuffer 消费者 | 本层不能验证未导出字段 |
| OBS-08 | `uncacheForwardReq` 仅 `vaddr` | Scala 复用 `storeForwardReq` 全字段（Scala L450-L451）；导出仅 valid+vaddr（RTL L292-L293,L1055-L1056） | `io_uncacheForwardReq_*` | uncache forward 消费者字段需求 | 留下：字段裁剪 | owner 确认 uncache forward 合同 | uncache 消费者 | 仅能验证 valid 与 vaddr |
| OBS-09 | `mshr/tldForwardReq` 仅 `mshrId` | Scala `DCacheForwardReqS0` 含 `vaddr,size,mshrId`（Scala L361-L364）；导出仅 valid+mshrId（RTL L294-L297,L1057-L1060） | `io_mshrForwardReq_*`/`io_tldForwardReq_*` | MSHR/TLD 可能需 vaddr/size | 留下：字段未导出 | owner 确认 MSHR/TLD forward 字段 | MSHR/TLD 消费者 | 仅能验证 valid 与 mshrId |
| OBS-10 | `tlbReq` 字段裁剪 | Scala `TlbReq` 含 `size,pmp_addr,frm_mabuf,debug.pc,debug.isFirstIssue,debug.robIdx`（Scala L413-L429）；导出缺 `size/pmp_addr/frm_mabuf/debug.pc/debug.isFirstIssue` | `io_tlbReq_*` | TLB 消费者可能需要 size/firstIssue/pc | 留下：缺导出 | owner 确认 TLB 接口合同 | TLB 消费者 | 仅验证已导出字段 |
| OBS-11 | `dcacheReq` 字段裁剪 | Scala `DCacheWordReq` 含 `data,id,isFirstIssue,replayCarry,debug_robIdx`（Scala L431-L442）；导出缺这些 | `io_dcacheReq_*` | DCache 消费者可能需要 isFirstIssue/data/id | 留下：缺导出 | owner 确认 DCache 接口合同 | DCache 消费者 | 仅验证已导出字段 |
| OBS-12 | `wakeup` 字段裁剪 | Scala `connectSamePort(wakeup, uop)` 复制 `MemWakeUpBundle`（Scala L384-L385）；导出仅 valid/rfWen/fpWen/pdest | `io_wakeup_*` | IQ 可能消费 vecWen/v0Wen/robIdx 等 | 留下：`MemWakeUpBundle` 定义不在本工作区，未导出字段未证明 | 提供 `MemWakeUpBundle` 定义与 IQ 消费合同 | IQ 消费者 | 仅验证 rfWen/fpWen/pdest |
| OBS-13 | 整体缺失端口/lane | Scala 有 `prefetchReq`（高/低置信 lane）、`fastReplayCanAccept`、`debugInfo`、`replacementUpdated`、`pfSource`、`pipeOut.ready`（Scala L54-L93,L390-L394）；生成 top 无这些端口，仲裁仅 5 路 | 无端口 | 上游/调试/预取 | 留下：生成裁剪/未实现，不凭空增补 | owner 确认生成配置是否有意移除；如需覆盖提供对应 RTL | 生成流程/上层 | 本 DUT 范围限定为生成 top；prefetch lane 行为不适用于当前 RTL |
| OBS-14 | perf 语义/位宽 | 内部 1 位寄存器两级延迟（L492-L496,L593-L596,L1092-L1093），导出 6 位高 5 位 0，无复位 | `io_perf_0/1_value` | 性能消费者期望计数还是脉冲 | 留下：6 位端口与 1 位脉冲语义不一致，无复位 | owner 确认 perf 事件定义、位宽与复位语义 | 性能收集 | 期望模型按两拍延迟脉冲，复位后前两拍未知 |
| OBS-15 | `fromHwPrefetch` 三处不一致 | RTL=`instrType[2] & ~pftType[1]`（L994-L996）；Scala=`accessType.isHwPrefetch()`（L422）；摘要写 `isPrefetch=instrType[2]` | `io_tlbReq_bits_fromHwPrefetch` | TLB 消费者区分硬件预取 | 留下：语义冲突，无独立合同 | owner 确认 `fromHwPrefetch` 与 `pftType` 编码 | TLB 消费者 | 当前仅记录 RTL 候选，不作独立期望 |
| OBS-16 | TLB 跨 lane 字段来源 | `vaddr`/`tlbFuOpType` 按 unalignTail>replayHi>replayLo>ldin 选（L380-L388,L984-L987），`fullva`/`cmd`/`kill`/`fromHwPrefetch`/`debug_robIdx` 取 `arb.out`（可能是 `fastReplay`） | `io_tlbReq_*` | TLB 消费者需要同一事务字段一致 | 留下：`fastReplay+ldin` 同拍可形成跨 lane 组合 | owner 确认 `fastReplay` 不发起翻译及组合合法性 | 上游仲裁/协议 | 必须专门覆盖跨 lane 组合，不按端口现状忽略 |
| OBS-17 | `uncacheBypassReq` 字段来源 | `lqIdx`/`isNCReplay`/`isMMIOReplay` 直接取 replay 输入（L1062-L1067），不随 `arb.out`；valid 需 replayHi 接受 | `io_uncacheBypassReq_*` | uncache 消费者 | 已观察：valid=0 时 bits 可非零 | owner 确认 valid=0 时 bits 为 don't-care | uncache 消费者 | 仅在 valid=1 时比较 bits |
| OBS-18 | 中间量/断言未导出 | `occupySource`、`readWholeBank`（仅经 `is128Req` 间接）、`lrqAmbReplay`、`hasROBEntry`、`missDbUpdated`、`pc`、`ssid`；Scala 的 `assert`/`XSError` 未保留在生成 RTL（Scala L232-L234,L402） | 无独立输出 | 性能/调试/断言 | 留下：无观察路径，生成 RTL 无断言 | owner 确认是否需要导出/断言或由上层承接 | 上层/验证环境 | 不静默补零；验证环境需自行检查可见不变量 |

### 3.4 功能点定义与独立判定核对

本子阶段按 requirements-boundary 方法逐条澄清 requirements 的承诺、合法前提、可观察结果、时序与来源；每条写成“前提 C 下发生事件 E，应产生结果 R 并在给定时序内可见，禁止未声明副作用 F”，不以端口名或已有用例名替代功能定义。

- 独立判定与拆分：不同事件、不同前提或不同时间关系的承诺拆为独立 requirement 与独立 checkpoint（如 R-LANE-ENTR 与 R-LANE-FIELDS、R-TLB-REQ 与 R-TLB-FIELDS、R-DCACHE-REQ 与 R-DCACHE-FIELDS、R-ALIGN 与 R-ALIGN-CROSS、R-FWD-SQSB 与 R-FWD-REPLAY、R-REG-PIPEOUT/R-PERF/R-LRQALLOC、R-LEGAL-DOMAIN/R-RESET-UNDEF/R-CLK-RESET/R-HANDSHAKE）。同一事务内共享前提、观察时机与比较方式的字段承诺打包为一个功能点（R-LANE-LDIN、R-LANE-FIELDS、R-TLB-FIELDS、R-DCACHE-FIELDS），比较报告仍逐字段定位，便于失败归因。
- 合法前提：显式写出 lane valid/ready 与 `dcacheReq.ready` 的接受条件、同拍多 lane 竞争、复位时机、无效拍不比较载荷、未导出字段不可观察等边界；合法输入域未由独立合同确认的项保留为 R-LEGAL-DOMAIN（open），不把端口现状当合法域。
- 观察与时序：每条 requirement 给出采样时刻（组合同拍或 `pipeIn_valid` 上升沿后的 `pipeOut_valid=1`）、比较字段和禁止副作用；只在真实接受沿（`valid&ready`）或有效寄存拍记账，不把 `replay_valid=0` 的 don't-care `replay_ready`、反压拍组合输出或无效拍 payload 当期望。
- 初稿检查点：25 个 checkpoint（C-LANE-ENTR..C-OBS-PORT）与 25 条 requirements 一一对应，仅声明拟激励、拟观察与拟比较；本阶段不做实际采样、不运行 DUT，不声称任何功能已验证，检查方案在 3.3 细化。
- RTL 复核澄清：`replayIsLoPrio` 仅在 `ldin_valid=1` 时做 ring 年龄比较，`replay_valid=0` 时 ready 为 don't-care；`upBound`/crossBank/is128Req 按 `replayHi>fastReplay>replayLo>ldin` 的 valid 优先级取 lane 自身载荷（unalignTail 经 alwaysUnalign 使 noAlignCheck 生效）而非取 arb.out；TLB 的 `vaddr/tlbFuOpType` 与 `fullva/kill/no_translate/fromHwPrefetch/debug_robIdx` 可来自不同 lane（OBS-16）；reset 异步只清 `pipeOutValid`，数据与 perf 寄存器无复位；perf 是 1 位事件两拍延迟脉冲并零扩展为 6 位；`fromHwPrefetch` 在验证侧摘要与 RTL 间存在差异（OBS-15），期望来源保持 inferred/open 并附 next_action。

### 3.5 检查点方案、实际端口与有效相位对照

按 observation-precision 方法把检查点与实际导出端口（`LoadUnitS0.sv#L46-L310` 端口声明与 L360-L1093 读写位置）及独立语义三向对照后，细化全部 25 个唯一 ID 的 checkpoints（C-LANE-ENTR..C-OBS-PORT，与 requirements 一一对应）：

- 合法刺激：每个 checkpoint 明确合法 lane 载荷、接受条件（`valid&ready`）、`dcacheReq.ready` 反压、复位和边界取值；不把端口任意压力当生产可达，合法域未确认部分留给 C-LEGAL-DOMAIN。
- 观察字段与有效相位：`pipeOut` 类观察仅在 `pipeIn_valid=1` 上升沿后且 `io_pipeOut_valid=1` 采样；组合输出仅在其 `valid=1` 的有效拍按事务比较（`tlbReq` 需 `dcacheReq.ready`；`sqSbForwardReq` 随 `arb.out_valid`；`wakeup/lrqAlloc/bypass` 仅 `valid=1` 比较 bits）；`is128Req` 按组合语义核对（含 `unalignTail_valid` 反压拍）；`perf_0/1_value` 按两拍延迟核对且复位后前两拍不比较；无效拍 payload、空拍默认值及 `replay_valid=0` 的 `replay_ready` 不作为期望。
- 独立比较：expected 由输入历史、独立算术/公式、独立入口与操作码表、独立单深度寄存/事件延迟模型给出，不读取 DUT 内部 wire 或照抄 RTL；`fromHwPrefetch` 等摘要与 RTL 差异项（OBS-15）显式标注来源与未确认状态。
- 完成义务：每个 checkpoint 的比较项包含逐事务恰一次、接受事件与 pipeOut 出现次数对账、有限窗口内无额外/缺失事务及禁止副作用（如 crossBank 抑制 wakeup、低优先级 replay 不发 forward、未接受拍不更新 pipeOut）等义务，不能仅凭 bin 命中或退出码 0 判完成。
- 未决与残余：C-LEGAL-DOMAIN、C-RESET-UNDEF、C-OBS-PORT 及 OBS-01..OBS-18 中缺消费者合同/缺导出的项保持 open，不按端口裁剪判 PASS；这些项及全部检查点方案将在后续 `ut_project/docs/spec/verification/LoadUnitS0.md` 中安排场景与 gap 处置，当前仅是设计方案，没有任何实际采样或 checked 结论。

### 3.6 来源含义复核与未确认项（3.4.2）

本子阶段对照真实依据（`LoadUnitS0.sv` L46-310、L344-603、L660-1095，`Arbiter7_LoadStageIO.sv` L253-658，`NewLoadUnit.scala` L50-93、L344-445，`design__load-s0.md` §1-§12 与输入盘点）复核功能分组、25 条 requirements 与 25 个 checkpoints 是否表达同一承诺：

- 分组与引用核对：12 个 behavior_groups 覆盖全部 25 条 requirements 且每条恰归入一个组；25 个 checkpoints 与 requirements 一一对应，无缺失/重复/错链；所有 requirements 具备 statement/precondition/observation/timing/source/basis/next_action，所有 checkpoints 具备 requirement/stimulus/observation/comparison，基础字段由脚本核对通过。
- 含义核对：逐组对照源码确认 entrance 编码、replay hi/lo 与 ring 年龄比较、固定优先级仲裁与 ready 门控、ldin 地址/掩码/操作合成、对齐与跨 16B/128 位公式、TLB/DCache/forward/bypass/wakeup/lrqAlloc/perf/pipeOut 的字段来源、有效相位与完成义务均在 requirements 与 checkpoints 中成对出现；无有效拍默认值、`replay_valid=0` 的 ready、反压组合输出、无效拍 payload 及复位后前两拍均明确不比较。
- 实际修正：将 G-LANE 的来源范围补为 `LoadUnitS0.sv#L360-L378,L669-L875`（补入四条 lane 到仲裁器的接线段与 ldin 合成 L841-L875），将 R-LANE-FIELDS 的来源范围由 L712-L875 修正为 L669-L875（补入 unalignTail 接线 L669-L711）；其余行号与 RTL 实际位置一致（L360-366、L367-378、L379-392、L393-425、L426-442、L489-501、L502-597、L969-1093、Arbiter L253-658）。
- 未确认与残余：输入盘点为 `document_mode=derive`、`documents={}`，不存在可逐物理行审阅的独立文档，因此不补造 line-map；所有要求仅能标 `inferred`（22 条）或 `open`（R-LEGAL-DOMAIN、R-RESET-UNDEF、R-OBS-PORT 3 条）并附 next_action。成功核对只证明当前设计规格内部一致及与 RTL 候选表述一致，不证明硬件正确；下一阶段在 `ut_project/docs/spec/verification/LoadUnitS0.md` 组织场景、独立 expected、完成义务与 gap 处置，执行结果须由真实运行与 Checker 验收。
- 复核发现的来源差异（见第 4 节风险 2）：Scala 与 RTL 在 `tlbReq.cmd`、`dcacheReq.cmd`、`lrqAlloc.valid` 及 `fromHwPrefetch` 等编码/条件上的差异继续保留双侧证据，不静默按 RTL 抹平，相关 OBS/要求保持未证明。

## 4. 主要风险与未决项

1. **缺独立需求依据**：`document_mode=derive`、`documents={}`，所有行为只能标 `inferred/open`；不能用本轮自写规格或 RTL 自身证明正确性。退出交付最多是披露限制的报告交付，不等于硬件验收通过。
2. **验证侧摘要、Scala 源码与生成 RTL 的差异**：`design__load-s0.md` 写 `tlbReq.isPrefetch = instrType[2]`，生成 RTL 实际输出 `fromHwPrefetch = instrType[2] & ~pftType[1]`；摘要未列出 `ldin` 的 `pftCoh=(fuOpType==5)`、`lrqAlloc` 输出以及 `dcacheReq.cmd` 的 bit0=`isWritePrefetch`；摘要对 `fastReplay` 的 `noQuery` 和 `replayLo/fastReplay` 的强制字段也未说明。源码含义复核另发现：Scala `tlbReq.bits.cmd := Mux(isWritePrefetch, TlbCmd.write, TlbCmd.read)`、`dcacheReq.bits.cmd := Mux(isPrefetch, Mux(isWritePrefetch, M_PFW, M_PFR), M_XRD)` 使用本工作区未提供的枚举/常量定义，而生成 RTL 分别输出 `cmd={2'b0,isWritePrefetch}` 与 `{3'b0,instrType[2]?{1'b1,isWritePrefetch}:2'b0}`；Scala `lrqAlloc.valid := scalarIssue.fire && !LSUOpType.isPrefetch(ldin.fuOpType)` 与生成 RTL `firstIssue & ~ldin.fuOpType[0]` 的编码等价性未由独立编码表确认。这些差异保留两侧证据，相关要求保持 `inferred` 并保留 next_action，不按 RTL 改写 Scala/摘要，也不凭现有资料写成 confirmed。
3. **跨 lane 组合风险**：`fastReplay` 不在 TLB 的地址/操作码优先级链中，也不在 `tlbReq.valid` 的源列表内；当 `fastReplay` 与 `ldin` 同拍有效时，仲裁输出选择 `fastReplay`，但 `tlbReq.vaddr`/`tlbFuOpType` 取自 `ldin`，`tlbReq.fullva` 取自仲裁输出，可能形成跨 lane 字段组合。这是候选行为也是重点检查点。
4. **反压与组合 ready**：`dcacheReq.ready=0` 时所有源 ready 为 0、`pipeIn_valid=0`、`tlbReq.valid=0`，但 `wakeup/is128Req/align/crossBank` 等组合输出仍可能变化；检查必须只在合法握手和有效观察沿记账。
5. **ring 年龄比较**：`replayIsLoPrio` 使用 `(flag_a ^ flag_b ^ (value_a > value_b))` 判断 replay 是否比同拍 `ldin` 更老；`ldin.valid=0` 时同拍比较被旁路。需要覆盖 flag 翻转与 7 位 lqIdx 回绕边界，避免只测单调值。
6. **位宽与算术边界**：`vaddr` 50 位、`fullva` 64 位、`imm` 12 位符号扩展、`mask` 16 位、`size` 3 位（`size>=4` 按 16B 处理）；`align` 对 `size[2]` 要求 `vaddr[3:0]==0`；`upBound` 进位决定 `crossBank/is128Req`。需用边界值区分正确与代表性错误算法。
7. **复位与无效拍载荷**：`pipeOutValid` 异步高有效复位，`pipeOutBits_*` 与 perf 寄存器无复位；复位后首拍及空拍载荷不可用作期望。复位对在途事务的取消边界无 flush 输入，需确认采样与复位释放后的首拍行为。生成 RTL 的 `ENABLE_INITIAL_REG_`/`RANDOMIZE_REG_INIT` 初始块不是功能复位。
8. **端口裁剪与缺观察点**：生成 RTL 缺少 Scala 中的 `prefetchReq`、`fastReplayCanAccept`、`debugInfo`、`replacementUpdated`、`pfSource`、`pipeOut.ready` 端口，以及 `sqSbForwardReq` 的 `ssid/storeSetHit`、`uncacheForwardReq` 的完整 storeForward 字段、`mshr/tldForwardReq` 的 `vaddr/size`、`tlbReq` 的 `size/debug.pc/debug.isFirstIssue`、`dcacheReq` 的 `data/id/isFirstIssue/replayCarry/debug_robIdx`、`wakeup` 的非导出字段和 24 位 `exceptionVec` 的其余位；`occupySource`、`readWholeBank`、`lrqAmbReplay`、`hasROBEntry`、`missDbUpdated`、`pc`、`ssid` 等中间量没有独立输出，只能通过现有输出间接核对。缺观察点保持未证明，不静默补零，详见 3.3 节 OBS-01..OBS-18 与 R-OBS-PORT。
9. **观察精度与截断风险**：`ldin.imm` 仅用低 12 位符号扩展（高 52 位忽略）、`src_0` 的 `vaddr` 仅取低 50 位而 `fullva` 取全 64 位、`mask` 截断到 16 位、`perf_*_value` 是 1 位脉冲扩展到 6 位；独立期望必须按各字段真实语义分别计算，不能按较宽输入或较窄端口反推。
10. **不虚构握手/时钟义务**：本 DUT 没有 `tlbReq` ready、没有 `pipeOut` ready、没有 flush/kill、没有时钟门控；`dcacheReq.ready` 是唯一反压输入。验证环境不得为方便检查而假设不存在的 ready/时钟使能/复位数据语义，也不得因端口缺少 ready 而降低对现有 `valid&ready` 接受关系的检查。

## 5. 覆盖目标

- 功能覆盖：对每个声明行为族建立类别 × 结果域矩阵，覆盖四条 lane 的单 lane 发射、优先级组合、`dcacheReq.ready` 反压与恢复、hi/lo replay 与 ring 年龄边界、对齐/跨 16B/128 位边界、prefetch_i/prefetch_r/uncache replay 的 DCache 抑制、TLB/forward/bypass/wakeup 字段与门控、`pipeOut` 更新/保持/复位、perf 两拍延迟与 `lrqAlloc`。每个 active 场景必须有合法激励、独立 expected 和完成义务，并以真实采样与比较为准；功能 bin 命中不等于已检查。
- 原生覆盖：`ut_line_coverage=true`、`ut_native_coverage_thresholds=default`，按 `guide_doc/ut_coverage.md` 对行/分支/翻转执行审阅；默认目标为行 90%、分支 90%、翻转 90%。每个零点需按证据区分缺用例、缺观察、不可达、出本层责任或配置常量，保留原始计数，不删 bin、不降低目标、不扩大排除；未证明或必验缺口保持 `gap`。
- 覆盖缺口反馈需求：若缺口来自行为未定义或合法域不明，先更新规格与 `next_action`，不把未知当不适用。

## 6. 退出约定与确认方式

本阶段退出条件：输入盘点与工程入口已核对；设计规格正文明确 DUT、参数/版本、责任边界、时钟/复位、端口方向/位宽、观察精度、主要风险、覆盖目标与退出约定；所有要求标明 `inferred/open` 及 `next_action`，不声称已完成验证或已实现全量用例。

整体任务交付区分两类结论：

- **报告交付（当前允许）**：在后续阶段完成真实构建、环境、独立模型/检查器、用例与运行后，如实报告已测用例、通过/失败数量、未测范围、覆盖缺口与限制；真实 FAIL 保留并归因，不写成 PASS。
- **硬件验收通过（当前不可声称）**：需要独立且未变化的需求/合同依据（owner 批准的 `load-s0` 合同或等价独立文档）以及全部必验场景真实执行、独立 oracle 比较、完成义务结清和覆盖达标。当前 `derive` 模式缺独立依据，只能交付带明确 `inferred/open` 限制的报告。

未明确关键条件的确认方式：请用户/设计 owner 提供 owner 批准且版本固定的独立需求或接口合同（明确复位与无效拍语义、上游合法域、TLB/DCache 字段编码、`pftCoh/isWritePrefetch`、`fastReplay` 的 `noQuery`、`lrqAlloc` 语义及 `fastReplay+ldin` 同拍组合），以本地文件提供并按 `provided` 文档模式重启工作流；取得依据前对应要求保持 `open/inferred`，相关行为不计入已确认通过范围。

```yaml
kind: design
dut: LoadUnitS0
behavior_groups:
  - id: G-LANE
    behavior: 四条 lane 的 entrance 重编码、载荷透传与 ldin 地址/操作合成
    source: LoadUnitS0/LoadUnitS0.sv#L360-L378,L669-L875; LoadUnitS0/Arbiter7_LoadStageIO.sv#L253-L658; LoadUnitS0/design__load-s0.md#2-4
    responsibility: 本层 LoadUnitS0；上游合法输入域待 owner 确认
    requirements: [R-LANE-ENTR, R-LANE-LDIN, R-LANE-FIELDS]
  - id: G-ORDER
    behavior: hi/lo replay 拆分、ring lqIdx 年龄比较与更年轻 replay 丢弃
    source: LoadUnitS0/LoadUnitS0.sv#L360-L366; LoadUnitS0/design__load-s0.md#2
    responsibility: 本层 LoadUnitS0；replay 生产者编码与重试语义待确认
    requirements: [R-ORDER-SPLIT, R-ORDER-YOUNG]
  - id: G-ARB
    behavior: 五路固定优先级仲裁与 dcacheReq.ready 反压下的 ready 位图
    source: LoadUnitS0/Arbiter7_LoadStageIO.sv#L253-L261; LoadUnitS0/LoadUnitS0.sv#L379
    responsibility: 本层 LoadUnitS0 与真实子模块 Arbiter7_LoadStageIO；下游响应由外部承接
    requirements: [R-ARB-PRIO, R-ARB-READY]
  - id: G-ALIGN
    behavior: 对齐判定、crossBank/unalignHead 派生与 wakeup 抑制
    source: LoadUnitS0/LoadUnitS0.sv#L389-L425; LoadUnitS0/design__load-s0.md#5
    responsibility: 本层 LoadUnitS0；后续异常处理由 S1+ 承接
    requirements: [R-ALIGN, R-ALIGN-CROSS]
  - id: G-128
    behavior: is128Req 标记（尾段恒 1；其余为跨 8B 未跨 16B）
    source: LoadUnitS0/LoadUnitS0.sv#L1021-L1035; LoadUnitS0/design__load-s0.md#5
    responsibility: 本层 LoadUnitS0；DCache 128 位消费约定不在本 DUT
    requirements: [R-128]
  - id: G-TLB
    behavior: TLB 请求 valid、地址、操作码链与超控字段
    source: LoadUnitS0/LoadUnitS0.sv#L380-L388,L981-L1003; LoadUnitS0/design__load-s0.md#6
    responsibility: 本层 LoadUnitS0；TLB 翻译响应由外部承接
    requirements: [R-TLB-REQ, R-TLB-FIELDS]
  - id: G-DCACHE
    behavior: DCache 请求抑制、cmd/instrtype 编码与字段透传
    source: LoadUnitS0/LoadUnitS0.sv#L489-L491,L1004-L1020; LoadUnitS0/design__load-s0.md#7
    responsibility: 本层 LoadUnitS0；DCache 命中/miss 响应由外部承接
    requirements: [R-DCACHE-REQ, R-DCACHE-FIELDS]
  - id: G-FWD
    behavior: SQ/Sbuffer forward 常发，uncache/MSHR/TLD forward 与 uncache bypass 仅高优先级 replay
    source: LoadUnitS0/LoadUnitS0.sv#L426-L431,L1036-L1067; LoadUnitS0/design__load-s0.md#8
    responsibility: 本层 LoadUnitS0；各 forward 目标与 MSHR/TLD 协议响应由外部承接
    requirements: [R-FWD-SQSB, R-FWD-REPLAY]
  - id: G-WAKEUP
    behavior: scalar lane 的 wakeup 有效性与 rfWen/fpWen/pdest 选择，crossBank 抑制
    source: LoadUnitS0/LoadUnitS0.sv#L432-L442,L1068-L1091; LoadUnitS0/design__load-s0.md#9
    responsibility: 本层 LoadUnitS0；唤醒消费与异常由 S1+ 承接
    requirements: [R-WAKEUP]
  - id: G-REG
    behavior: 单深度输出寄存器更新/保持/复位、无 flush、perf 两拍延迟与 lrqAlloc 请求
    source: LoadUnitS0/LoadUnitS0.sv#L443-L597,L975-L980,L1092-L1093; LoadUnitS0/design__load-s0.md#10
    responsibility: 本层 LoadUnitS0；LRQ 分配与下游反压由上层承接
    requirements: [R-REG-PIPEOUT, R-PERF, R-LRQALLOC]
  - id: G-LEGAL
    behavior: 输入合法域、时钟/复位约定、接口握手与复位后数据/计数寄存器语义
    source: pending-owner-confirmation; LoadUnitS0/LoadUnitS0.sv#L46-L309,L496-L597
    responsibility: 本层 LoadUnitS0 的输入前提、时钟/复位边界与端口协议；缺独立合同
    requirements: [R-LEGAL-DOMAIN, R-RESET-UNDEF, R-CLK-RESET, R-HANDSHAKE]
  - id: G-OBS
    behavior: 观察点精度与导出端口裁剪（内部语义宽/端口窄、消费者所需字段缺失）
    source: LoadUnitS0/LoadUnitS0.sv#L46-L309; LoadUnitS0/NewLoadUnit.scala#L50-L93,L413-L442; LoadUnitS0/design__load-s0.md
    responsibility: 本层 LoadUnitS0 的观察精度登记；缺消费者合同保持 open，不按端口现状关闭
    requirements: [R-OBS-PORT]
requirements:
  - id: R-LANE-ENTR
    statement: 选中 lane 的 entrance 按固定编码输出：unalignTail=0x01、replayHi=0x02、fastReplay 为 entrance[7:3] 拼接 entrance[2:0]|0x04、replayLo=0x08、ldin=0x40；无 lane 有效时默认 0x80 且不属于有效事务
    precondition: 对应 lane valid 且仲裁选中该 lane；时钟上升沿采样
    observation: io_pipeOut_bits_entrance 在 pipeOut_valid=1 时
    timing: 与 pipeIn_valid 同拍的仲裁输出在下一拍出现在 pipeOut
    source: LoadUnitS0/LoadUnitS0.sv#L505,L755-L756; LoadUnitS0/Arbiter7_LoadStageIO.sv#L262-L269
    basis: inferred
    next_action: 请 owner 提供独立合同确认 entrance 编码与无有效时默认值
  - id: R-LANE-LDIN
    statement: ldin 合成 vaddr=(src_0[49:0]+sext(imm[11:0])) mod 2^50、fullva=(src_0+sext(imm[11:0])) mod 2^64（imm[63:12] 未使用）、size=fuOpType[3:1]、mask=fuOpType[0]?0:genVWmask(size,vaddr)[15:0]、instrType=fuOpType[0]?4:1、pftType={1,(fuOpType==1)}、pftCoh=(fuOpType==5)、noQuery=(fuOpType==1)、replayQueueIdx=lrqAllocIndex
    precondition: ldin valid 且被仲裁选中（ldin_valid&ldin_ready）；输入位宽与字段由环境驱动；src_0/imm 高位合法域未确认
    observation: io_pipeOut_bits_vaddr/fullva/size/mask/accessType_instrType/accessType_pftType/accessType_pftCoh/noQuery/replayQueueIdx 在 pipeOut_valid=1 时
    timing: 在 pipeIn_valid=1 的上升沿载入 pipeOut，下一拍有效；组合路径到仲裁输出
    source: LoadUnitS0/LoadUnitS0.sv#L367-L378,L841-L875; LoadUnitS0/NewLoadUnit.scala#L183-L218
    basis: inferred
    next_action: 请 owner 确认地址符号扩展、src_0/imm 合法值域、genVWmask 与 prefetch 操作码编码
  - id: R-LANE-FIELDS
    statement: 各 lane 载荷按真实仲裁器优先级透传并应用 RTL 强制常量：unalignTail entrance=0x01/size=4/noQuery=0/paddr 透传；replayHi entrance=0x02 与 replayLo entrance=0x08 的 pftType=pftCoh=paddr=0/noQuery=uncacheReplay；fastReplay entrance={in[7:3],in[2:0]|0x04}/noQuery=1/paddr 透传；ldin entrance=0x40/paddr=mshrId=uncacheReplay=ncReplay=0/exceptionVec=0、uop 字段来自 ldin（ftqIdx→ftqPtr）；仲裁输出字段来自选中 lane，无有效时 arb 默认值不属事务
    precondition: lane valid 且被选中；输入字段在合法位宽内
    observation: io_pipeOut_bits_* 与 arb 输出相关字段在 pipeOut_valid=1 时
    timing: 与仲裁同拍选择，下一拍寄存输出
    source: LoadUnitS0/Arbiter7_LoadStageIO.sv#L262-L658; LoadUnitS0/LoadUnitS0.sv#L669-L875
    basis: inferred
    next_action: 请 owner 确认各 lane 强制字段、未接线字段与无有效默认值是否属于合法合同
  - id: R-ORDER-SPLIT
    statement: replayHiPrio_valid=replay_valid&entrance[1]；ringGreater(a,b)=a.flag^b.flag^(a.value>b.value)；replayIsLoPrio=~entrance[1]&~(ldin_valid&ringGreater(replay.lqIdx,ldin.lqIdx))；replayLoPrio_valid=replay_valid&replayIsLoPrio；replay_ready=entrance[1]&in1_ready | replayIsLoPrio&in3_ready（replay_valid=0 时为 don't-care）
    precondition: 时钟上升沿前输入稳定；ldin 与 replay 可同拍有效；replay entrance[1] 语义待确认
    observation: replay_ready、仲裁输出 entrance 与 pipeOut 选中源；仅按 replay_valid&replay_ready 记接受
    timing: 组合判定，握手在上升沿；无内部状态保持
    source: LoadUnitS0/LoadUnitS0.sv#L360-L366,L970-L972; LoadUnitS0/design__load-s0.md#2
    basis: inferred
    next_action: 请 owner 确认 replay 优先级编码、ringGreater 公式与 ready 组合 don't-care 语义
  - id: R-ORDER-YOUNG
    statement: 当 replay.valid=1、entrance[1]=0 且 ldin.valid=1 且 replay.lqIdx 按 ring 比较比 ldin.lqIdx 更年轻（ringGreater 为真）时，该 replay 本拍不进入任何 lane，replay_ready=0，下拍重试；flag 翻转与 7 位 value 回绕按 flag^flag^greater 处理
    precondition: 同拍 replay 与 ldin 均 valid，replay entrance[1]=0；覆盖 flag 翻转与 value 边界
    observation: replay_ready、replayHi/replayLo 是否被仲裁选中、pipeOut 是否发射 ldin
    timing: 本拍丢弃判定在上升沿生效；无内部状态保持
    source: LoadUnitS0/LoadUnitS0.sv#L361-L366; LoadUnitS0/design__load-s0.md#2
    basis: inferred
    next_action: 请 owner 确认 ring 年龄比较公式、7 位位宽和回绕语义
  - id: R-ARB-PRIO
    statement: 固定优先级 unalignTail(0)>replayHi(1)>fastReplay(2)>replayLo(3)>ldin(5)；out_valid 为五路 valid 之或；in_k_ready=out_ready 且所有更高优先级 valid 为 0；out_ready=dcacheReq.ready；pipeIn_valid=arb.valid&dcacheReq.ready
    precondition: 各 lane valid 与 dcacheReq.ready 为合法输入
    observation: 各源 ready、pipeOut 选中源、pipeOut_valid
    timing: 组合仲裁，pipeIn_valid 在上升沿寄存为 pipeOutValid
    source: LoadUnitS0/Arbiter7_LoadStageIO.sv#L253-L261; LoadUnitS0/LoadUnitS0.sv#L379,L496-L500
    basis: inferred
    next_action: 请 owner 确认固定优先级与同拍多源竞争规则
  - id: R-ARB-READY
    statement: unalignTail_ready=in0_ready、fastReplay_ready=in2_ready、ldin_ready=in5_ready；dcacheReq.ready=0 时全部源 ready 为 0；replay_ready 在 replay_valid=0 时可能为 1 但无接受事件
    precondition: 任意 valid 组合与 dcacheReq.ready 取值
    observation: 四个 ready 输出与各 valid 的握手关系
    timing: 组合输出，只在上升沿按 valid&ready 记接受
    source: LoadUnitS0/LoadUnitS0.sv#L969-L974; LoadUnitS0/Arbiter7_LoadStageIO.sv#L256-L260
    basis: inferred
    next_action: 请 owner 确认反压时 ready 与 valid 保持/撤销的协议义务
  - id: R-ALIGN
    statement: alwaysUnalign=in0_ready&unalignTail_valid（依赖 dcacheReq.ready）；noAlignCheck=alwaysUnalign|arb.out.accessType_instrType[2]；aligned 按 size 判定（size=0 恒真，1 需 vaddr[0]=0，2 需 vaddr[1:0]=0，3 需 vaddr[2:0]=0，size[2] 即 size>=4 需 vaddr[3:0]=0）；align=~alwaysUnalign&(noAlignCheck|aligned)；仅 pipeIn_valid=1 时载入 pipeOut
    precondition: 仲裁输出与对应 lane 载荷有效；位宽按 RTL 固定
    observation: io_pipeOut_bits_align 在 pipeOut_valid=1 时
    timing: 与仲裁同拍计算，pipeIn_valid 时载入 pipeOut
    source: LoadUnitS0/LoadUnitS0.sv#L390-L392,L502-L586; LoadUnitS0/design__load-s0.md#5
    basis: inferred
    next_action: 请 owner 确认 prefetch 与尾段的 noAlignCheck、size 4..7 与 align 语义
  - id: R-ALIGN-CROSS
    statement: upBound=byteOffset(size)+vaddr[3:0]（size>=4 视为 15）；crossBank=~noAlignCheck&upBound[4]；unalignHead=crossBank；crossBank 有效时抑制 wakeup；upBound 来源按 replayHi>fastReplay>replayLo>ldin 的 valid 优先级从 lane 自身载荷计算（不依赖 ready）；crossBank 仅在 pipeIn_valid 时寄存
    precondition: 非 noAlignCheck 的请求；同拍多 lane 时按 valid 优先级选择
    observation: io_pipeOut_bits_unalignHead 在 pipeOut_valid=1 时、io_wakeup_valid、io_is128Req
    timing: 与仲裁同拍计算，下一拍寄存 unalignHead；wakeup 同拍组合输出
    source: LoadUnitS0/LoadUnitS0.sv#L393-L425,L587,L1068-L1073; LoadUnitS0/design__load-s0.md#5
    basis: inferred
    next_action: 请 owner 确认跨 16B 拆分边界与 upBound 的 lane 选择规则
  - id: R-128
    statement: is128Req=unalignTail_valid | (~noAlignCheck & ~upBound[4] & ~vaddr[3] & upBound[3])，其中 upBound/vaddr 使用与 crossBank 相同的 lane 选择；unalignTail_valid 直接参与，不受 ready 门控
    precondition: 非 noAlignCheck 的请求或 unalignTail valid（含反压拍）
    observation: io_is128Req 组合输出
    timing: 与仲裁同拍组合输出，不寄存
    source: LoadUnitS0/LoadUnitS0.sv#L1021-L1035; LoadUnitS0/design__load-s0.md#5
    basis: inferred
    next_action: 请 owner 确认 is128Req 对尾段、反压拍和跨 8B/16B 的精确定义
  - id: R-TLB-REQ
    statement: tlbReq.valid=(unalignTail_valid|replayHiPrio_valid|replayLoPrio_valid|ldin_valid)&dcacheReq.ready；fastReplay 不在 valid 源列表；tlbReq.vaddr 按 unalignTail>replayHi>replayLo>ldin 链取值（fastReplay 或 ldin 无效时回退 ldin 合成 vaddr）；tlbReq.fullva=arb.out.fullva；checkfullva=firstIssue=in5_ready&ldin_valid
    precondition: 任意 lane 组合与 dcacheReq.ready
    observation: io_tlbReq_valid/vaddr/fullva/checkfullva
    timing: 组合输出；事务在接受沿记账
    source: LoadUnitS0/LoadUnitS0.sv#L380-L389,L981-L989; LoadUnitS0/design__load-s0.md#6
    basis: inferred
    next_action: 请 owner 确认 fastReplay 不发起翻译、回退 ldin vaddr 及跨 lane 地址选择合同
  - id: R-TLB-FIELDS
    statement: tlbFuOpType 按 unalignTail>replayHi>replayLo>ldin 取 [6:0]；hyperinst=tlbFuOpType[6]&~tlbFuOpType[0]；hlvx=&tlbFuOpType[6:5]&~tlbFuOpType[0]；kill=no_translate=arb.out.noQuery；cmd={2'b0,isWritePrefetch} 且 isWritePrefetch=arb.out.instrType[2]&arb.out.pftCoh；fromHwPrefetch=arb.out.instrType[2]&~arb.out.pftType[1]；debug_robIdx 来自 arb.out.uop；vaddr/fuOpType 链与 arb.out 字段在 fastReplay+ldin 同拍时可来自不同 lane
    precondition: tlbReq 相关事务有效；arb 输出与 lane 字段合法
    observation: io_tlbReq_bits_cmd/hyperinst/hlvx/kill/fromHwPrefetch/no_translate/debug_robIdx_*
    timing: 组合输出，与 tlbReq.valid 同拍
    source: LoadUnitS0/LoadUnitS0.sv#L381-L388,L489-L491,L990-L1003
    basis: inferred
    next_action: 请 owner 确认 TlbReq 各字段编码，尤其是 cmd/fromHwPrefetch 与验证侧摘要差异及跨 lane 组合
  - id: R-DCACHE-REQ
    statement: dcacheReq.valid=arb.out_valid & ~(arb.out.instrType[2]&arb.out.pftType[0] | arb.out.uncacheReplay)，不按 dcacheReq.ready 门控
    precondition: 仲裁输出有效；prefetch_i 或 uncacheReplay 可置位
    observation: io_dcacheReq_valid 与 pipeOut_valid
    timing: 组合输出；pipeIn_valid 仍以 dcacheReq.ready 为准
    source: LoadUnitS0/LoadUnitS0.sv#L1004-L1008; LoadUnitS0/design__load-s0.md#7
    basis: inferred
    next_action: 请 owner 确认 prefetch_i 与 uncache replay 抑制 DCache 的合同及反压时 valid 语义
  - id: R-DCACHE-FIELDS
    statement: dcacheReq.cmd={3'b0, instrType[2]?{1'b1,isWritePrefetch}:2'b0}（仅 bits[1:0] 非零，bit1=instrType[2]，bit0=isWritePrefetch=instrType[2]&pftCoh）；instrtype={2'b0,{2{instrType[2]}}}（0 或 3）；vaddr=vaddr_dup=arb.out.vaddr；mask=arb.out.mask；lqIdx=arb.out.uop.lqIdx
    precondition: 仲裁输出有效且 DCache 请求未被抑制
    observation: io_dcacheReq_bits_cmd/vaddr/vaddr_dup/mask/instrtype/lqIdx_*
    timing: 组合输出
    source: LoadUnitS0/LoadUnitS0.sv#L489-L491,L1009-L1020; LoadUnitS0/design__load-s0.md#7
    basis: inferred
    next_action: 请 owner 确认 DCache cmd/instrtype 编码与验证侧摘要差异
  - id: R-FWD-SQSB
    statement: sqSbForwardReq.valid=arb.out_valid；vaddr、sqIdx_first/second_flag/value、size、loadWaitBit、loadWaitStrict、waitSqIdx_first/second_flag/value 取自仲裁输出；生成端口未导出 Scala StoreForwardReqS0 的 ssid/storeSetHit（OBS-07）
    precondition: 仲裁输出有效
    observation: io_sqSbForwardReq_*
    timing: 组合输出，与仲裁同拍
    source: LoadUnitS0/LoadUnitS0.sv#L1036-L1054; LoadUnitS0/design__load-s0.md#8
    basis: inferred
    next_action: 请 owner 确认 SQ/Sbuffer forward 的有效条件、字段及 ssid/storeSetHit 裁剪
  - id: R-FWD-REPLAY
    statement: uncacheForwardReq.valid=in1_ready&replayHi_valid&replay.uncacheReplay 且仅导出 vaddr=arb.out.vaddr；mshrForwardReq.valid=tldForwardReq.valid=in1_ready&replayHi_valid&replay.forwardDChannel 且仅导出 mshrId=arb.out.mshrId；uncacheBypassReq.valid=uncacheForwardReq.valid，lqIdx 来自 replay 原始输入，isNCReplay=uncacheReplay&ncReplay，isMMIOReplay=uncacheReplay&~ncReplay；bypass bits 不按 valid 门控（仅 valid=1 时比较）
    precondition: 高优先级 replay 被接受；低优先级 replay 与 ldin 不能发起这些 forward
    observation: io_uncacheForwardReq_*、io_mshrForwardReq_*、io_tldForwardReq_*、io_uncacheBypassReq_*（valid=1 时比较 bits）
    timing: 组合输出，基于仲裁接受条件
    source: LoadUnitS0/LoadUnitS0.sv#L426-L431,L1055-L1067; LoadUnitS0/design__load-s0.md#8
    basis: inferred
    next_action: 请 owner 确认 forward 仅限高优先级 replay、bypass 身份来源及未导出字段合同
  - id: R-WAKEUP
    statement: need0..3=对应 lane 被接受（含 ready）且 accessType_instrType[0]=1；needScalar=firstIssue&~ldin.fuOpType[0]；wakeup.valid=(need0|need1|need2|need3|needScalar)&~crossBank；rfWen/fpWen/pdest 按 need0>need1>need2>need3>needScalar 选择对应 lane 的 uop 字段；仅导出这三字段（OBS-12）
    precondition: 至少一个 scalar 类 lane 被接受且非 crossBank
    observation: io_wakeup_valid/bits_rfWen/bits_fpWen/bits_pdest
    timing: 组合输出；与仲裁同拍
    source: LoadUnitS0/LoadUnitS0.sv#L432-L442,L1068-L1091; LoadUnitS0/design__load-s0.md#9
    basis: inferred
    next_action: 请 owner 确认 wakeup 抑制条件、字段优先级与未导出字段
  - id: R-REG-PIPEOUT
    statement: pipeOutValid 异步高有效复位为 0，时钟上升沿 pipeOutValid<=pipeIn_valid（pipeIn_valid=arb.out_valid&dcacheReq.ready）；pipeIn_valid=1 时 pipeOutBits_* 载入仲裁输出及派生 align/unalignHead；pipeIn_valid=0 时保持；数据寄存器无复位；无 flush/kill 输入、无 pipeOut ready 反压
    precondition: reset 释放后时钟运行；任意合法输入
    observation: io_pipeOut_valid 与 pipeOut_valid=1 时的 io_pipeOut_bits_*
    timing: 复位异步生效；更新与 valid 同拍，下一拍输出
    source: LoadUnitS0/LoadUnitS0.sv#L379,L496-L597; LoadUnitS0/design__load-s0.md#10
    basis: inferred
    next_action: 请 owner 确认无 flush、输出保持、数据寄存器无复位与无下游反压的时序合同
  - id: R-PERF
    statement: io_perf_0_value 为 1 位事件 pipeIn_valid 经过两级上升沿延迟后的脉冲并零扩展为 6 位（非累计计数）；io_perf_1_value 为 1 位事件 (arb.out_valid&~dcacheReq.ready) 经两级上升沿延迟后的脉冲；高 5 位恒 0；两级寄存器均无复位
    precondition: 复位后至少经过两拍；时钟运行；前两拍值取决于复位前寄存器
    observation: io_perf_0_value[5:0]、io_perf_1_value[5:0]
    timing: 相对输入事件延迟两拍
    source: LoadUnitS0/LoadUnitS0.sv#L492-L496,L593-L596,L1092-L1093; LoadUnitS0/design__load-s0.md#10
    basis: inferred
    next_action: 请 owner 确认性能事件定义、1 位脉冲 vs 计数语义、位宽与复位语义
  - id: R-LRQALLOC
    statement: lrqAlloc_valid=firstIssue&~ldin.fuOpType[0]，firstIssue=in5_ready&ldin_valid（即 ldin_valid&ldin_ready）；lrqAlloc_bits_robIdx_* 与 lqIdx_* 取自 ldin 输入（不随仲裁输出）
    precondition: ldin 被接受且 ldin.fuOpType[0]=0；ldin 被更高优先级阻塞时不产生
    observation: io_lrqAlloc_valid 与 io_lrqAlloc_bits_*（valid=1 时）
    timing: 组合输出，与 firstIssue 同拍
    source: LoadUnitS0/LoadUnitS0.sv#L389,L975-L980
    basis: inferred
    next_action: 请 owner 确认 lrqAlloc 对 scalar/prefetch 的生成条件与 valid=0 时 bits 语义
  - id: R-LEGAL-DOMAIN
    statement: 上游各 lane 的合法输入域（valid/bits 在 ready=0 时是否必须保持、未使用字段是否 don't-care、replay 与 ldin 同拍身份/年龄约束、reset 时机、ldin 的 imm[63:12]/src_0[63:50] 与异常位合法值、prefetch lane 裁剪）尚未由独立合同确定；本 DUT 无输入缓冲，依赖上游在握手前保持有效
    precondition: 任何驱动输入前
    observation: 输入端口与 DUT 接受的握手
    timing: 合法域约束作用于全部周期
    source: pending-owner-confirmation
    basis: open
    next_action: 请用户提供 owner 批准的上游接口合同或 producer 规范并重启工作流确认
  - id: R-RESET-UNDEF
    statement: 复位只清 pipeOutValid，pipeOutBits_* 与 perf 寄存器无复位值；初始随机化块（ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT）不是功能复位；无效拍载荷与复位后首拍数据/计数（前两拍）的期望语义未确认
    precondition: 复位期间与复位释放后的前两拍
    observation: reset 后 pipeOut_valid/bits 与 perf 值
    timing: 异步复位立即清 valid；数据寄存器在 pipeIn_valid 前不保证
    source: pending-owner-confirmation; LoadUnitS0/LoadUnitS0.sv#L496-L597,L598-L664
    basis: open
    next_action: 请 owner 确认复位对数据寄存器与性能寄存器的要求及无效拍载荷是否 don't-care
  - id: R-CLK-RESET
    statement: 时钟仅 clock 上升沿驱动全部时序逻辑；reset 为高有效异步复位且仅复位 pipeOutValid（L496-L501），pipeOutBits_* 与 perf 寄存器无复位（L503-L597）；无时钟使能、无门控时钟、无同步复位、无 flush/kill 输入
    precondition: 任意合法时钟/复位输入；reset 可在任意拍拉高
    observation: reset 期间与释放后 io_pipeOut_valid、io_pipeOut_bits_*（仅在 valid=1）、io_perf_0/1_value 及组合输出
    timing: 复位异步生效；释放后 pipeOutValid 在下个上升沿随 pipeIn_valid 更新；数据寄存器需首个 pipeIn_valid 才确定
    source: LoadUnitS0/LoadUnitS0.sv#L46-L48,L496-L597,L603-L664
    basis: inferred
    next_action: 请 owner 确认复位对 pipeOutBits/perf 的要求及无效拍载荷是否 don't-care
  - id: R-HANDSHAKE
    statement: DUT 只有四个输入 decoupled 通道（valid 输入/ready 输出）和 io_dcacheReq_ready 反压输入；无 tlbReq ready、无 dcacheReq bits 之外的响应、无 pipeOut ready；所有源 ready 为组合输出且受 dcacheReq.ready 门控；接受事件仅按 valid&ready 上升沿记账；不虚构未导出握手/时钟义务
    precondition: 任意 lane valid 组合与 dcacheReq.ready 取值；上游按合法域驱动
    observation: 四个源 ready、pipeOut_valid、tlbReq/dcacheReq/forward/bypass/wakeup/lrqAlloc/is128Req 的组合 valid 与字段
    timing: 组合仲裁与反压同拍；pipeOut 仅在 pipeIn_valid=1 的上升沿更新
    source: LoadUnitS0/LoadUnitS0.sv#L46-L309,L379,L496-L501,L969-L974; LoadUnitS0/Arbiter7_LoadStageIO.sv#L253-L261
    basis: inferred
    next_action: 请 owner 确认输入 valid/bits 在 ready=0 时的保持义务及输出无 ready 的协议约定
  - id: R-OBS-PORT
    statement: 观察点精度与导出裁剪按 3.3 节 OBS-01..OBS-18 登记：ldin imm 仅低 12 位、src_0 vaddr/fullva 独立截断、mask 16 位、exceptionVec 仅 5 位、ldin 异常位恒 0、sqSb/uncache/mshr/tld/tlb/dcache/wakeup 多字段未导出、prefetchReq/fastReplayCanAccept/debugInfo/replacementUpdated/pfSource/pipeOut.ready 缺端口、perf 为 1 位脉冲扩展、fromHwPrefetch 三处不一致、TLB 跨 lane 字段组合、中间量与断言未导出；这些字段正确性未建立，不按现有端口改小要求
    precondition: 任何依赖未导出字段或截断语义的消费者行为
    observation: 现有导出端口能观察的字段；未导出字段无合法观察路径
    timing: 随对应输出事务或组合拍；未导出字段无法在 DUT 边界观察
    source: LoadUnitS0/LoadUnitS0.sv#L46-L309,L367-L378,L841-L875,L981-L1093; LoadUnitS0/NewLoadUnit.scala#L50-L93,L344-L445
    basis: open
    next_action: 请 owner 提供消费者合同（TLB/DCache/SQ/Sbuffer/MSHR/TLD/uncache/IQ/性能）与生成裁剪说明，逐项关闭 OBS-01..OBS-18；关闭前对应行为保持未证明
checkpoints:
- id: C-LANE-ENTR
  requirement: R-LANE-ENTR
  stimulus: 合法复位后令 dcacheReq.ready=1，分别以单 lane（unalignTail、replay entrance[1]=1 的 hi、replay entrance[1]=0 且不被更年轻规则丢弃的 lo、fastReplay、ldin）驱动可区分合法载荷并仅在
    valid&ready 拍接受；另覆盖无 lane 有效空拍与 dcacheReq.ready=0 反压拍。
  observation: 在 pipeIn_valid=1 的上升沿后下一拍、仅当 io_pipeOut_valid=1 时采集 io_pipeOut_bits_entrance[7:0]；空拍与反压拍不比较载荷。
  comparison: 与独立 entrance 编码表（unalignTail=0x01、replayHi=0x02、fastReplay={entrance[7:3],entrance[2:0]|0x04}、replayLo=0x08、ldin=0x40）按源身份比较，不读取
    DUT 内部 wire；完成义务：每个被接受请求在下一有效 pipeOut 恰出现一次且源身份一致，有限窗口内无额外突发/错源/空拍更新，无跨源串扰。
- id: C-LANE-LDIN
  requirement: R-LANE-LDIN
  stimulus: 单 lane 驱动 ldin valid 且 dcacheReq.ready=1 被接受；覆盖多组 src_0（含 [63:50] 非零与低位回绕）、imm（含符号位与 [63:12] 非零）、fuOpType 的 size
    0..7、prefetch 操作码 0x0/0x1/0x5、vaddr[3:0] 各偏移及 lrqAllocIndex 非零；另含 dcacheReq.ready=0 阻塞拍。
  observation: 在 pipeIn_valid=1 上升沿后、pipeOut_valid=1 时采集 io_pipeOut_bits_vaddr[49:0]、fullva[63:0]、size[2:0]、mask[15:0]、accessType_instrType[2:0]、accessType_pftType[1:0]、accessType_pftCoh、noQuery、replayQueueIdx[5:0]；不读取内部信号作期望。
  comparison: 独立算术分别计算 vaddr=(src_0[49:0]+sext(imm[11:0])) mod 2^50 与 fullva=(src_0+sext(imm[11:0])) mod 2^64；size=fuOpType[3:1]；mask
    用独立 genVWmask(size,vaddr)[15:0]（fuOpType[0] 时为 0）；instrType/pftType/pftCoh/noQuery/replayQueueIdx 按独立操作码表；完成义务：每个被接受 ldin
    恰比较一次且全字段覆盖，阻塞/无效拍不得使 pipeOut 更新，失败按字段定位。
- id: C-LANE-FIELDS
  requirement: R-LANE-FIELDS
  stimulus: 分别驱动四条 lane 的可区分合法载荷（paddr/mshrId/replayQueueIdx/noQuery/uncacheReplay/ncReplay/forwardDChannel 取不同值），覆盖 unalignTail
    size=4/noQuery=0/paddr 透传、replayHi/Lo pftType=pftCoh=paddr=0 且 noQuery=uncacheReplay、fastReplay entrance 低 3 位置 0x04 且
    noQuery=1、ldin paddr/mshrId/uncacheReplay/ncReplay/exceptionVec=0 与 ftqIdx→ftqPtr；含单 lane 接受与同拍竞争。
  observation: pipeOut_valid=1 时采集 io_pipeOut_bits_* 全部导出字段（uop 子集、accessType、vaddr/fullva/size/mask/paddr/noQuery/mshrId/replayQueueIdx/uncacheReplay/ncReplay
    等）；无有效拍的仲裁默认值不采样。
  comparison: 按独立逐 lane 强制常量与透传映射逐字段比较并检查无跨 lane 串扰；未选中 lane 字段不得泄漏；完成义务：每个被选中事务在 pipeOut 恰出现一次且全部导出字段比较，OBS-04/05 等未导出/恒零字段保持
    open 不判 PASS。
- id: C-ORDER-SPLIT
  requirement: R-ORDER-SPLIT
  stimulus: replay valid 且 dcacheReq.ready=1，分别设 entrance[1]=1 与 0；组合 ldin.valid=0/1、ring 年龄更老/更年轻/相等/flags 翻转；另覆盖 replay_valid=0（ready
    don't-care）与 dcacheReq.ready=0 反压拍；合法载荷。
  observation: 采集 io_replay_ready、pipeOut 选中源 entrance 与 io_pipeOut_valid；仅 replay_valid=1 时按 valid&ready 记接受；replay_valid=0
    时不判 ready 值。
  comparison: 与独立 hi/lo 判定（replayHiPrio=valid&entrance[1]；replayIsLoPrio=~entrance[1]&~(ldin_valid&ringGreater(replay.lqIdx,ldin.lqIdx))）及
    replay_ready 表达式比较；完成义务：被接受 replay 在下一有效 pipeOut 恰出现一次，未接受/更年轻 replay 不产生事务且不被当接受，空拍无额外事务。
- id: C-ORDER-YOUNG
  requirement: R-ORDER-YOUNG
  stimulus: 同拍 replay.valid=1、entrance[1]=0、ldin.valid=1、dcacheReq.ready=1，构造 replay.lqIdx 按 ring 比 ldin 更年轻/更老/相等及 flag 0/1
    组合与 7 位 value 回绕边界（0/1、126/127、127/0）；另加 dcacheReq.ready=0 反压拍。
  observation: 采集 io_replay_ready、io_pipeOut_valid 与 pipeOut 选中源 entrance；按 valid&ready 记接受事件，不把无效拍 ready 当接受。
  comparison: 与独立 ringGreater=flag_a^flag_b^(value_a>value_b) 比较；完成义务：更年轻 replay 本拍 replay_ready=0 且不进入 pipeOut，若同拍 ldin 被接受则
    pipeOut 只发 ldin，下一拍允许重试，有限观察窗口内无错误 replay 发射或多余唤醒/forward。
- id: C-ARB-PRIO
  requirement: R-ARB-PRIO
  stimulus: 遍历五路 lane 的非空子集优先级组合，至少含相邻优先级竞争、全有效及缺一源组合；各 lane 合法有效载荷，dcacheReq.ready=1；另含一源有效但被更高优先级阻塞的对比。
  observation: 采集 io_unalignTail_ready/io_replay_ready/io_fastReplay_ready/io_ldin_ready、io_pipeOut_valid 与 pipeOut 选中源 entrance/关键身份字段；按
    valid&ready 记接受。
  comparison: 与独立固定优先级模型 unalignTail>replayHi>fastReplay>replayLo>ldin 比较选中源，确认仅最高优先级有效源被接受且其余源 ready=0；完成义务：每个子集的最高优先级请求在下一拍
    pipeOut 恰出现一次，无低优先级源被同时接受，全部非空子集覆盖。
- id: C-ARB-READY
  requirement: R-ARB-READY
  stimulus: 遍历 dcacheReq.ready=0/1 与 lane valid 组合（无 valid、单 valid、多 valid、反压保持与撤销），并单列 replay_valid=0 的 don't-care 场景；输入合法。
  observation: 采集四个源 ready 与 io_pipeOut_valid；仅上升沿按 valid&ready 记接受；replay_valid=0 时 ready 值不计入比较，仅记录。
  comparison: 与独立 ready 模型比较（in_k_ready=dcacheReq.ready 且所有更高优先级 valid 为 0；反压时四源 ready=0；replay_ready 仅在 valid=1 时按表达式核对）；完成义务：反压期间无虚假/漏记账接受，恢复后首个被接受事务在下一拍
    pipeOut 恰出现一次，覆盖全部 ready×valid 组合。
- id: C-ALIGN
  requirement: R-ALIGN
  stimulus: 四条 lane 覆盖 size=0..7 与 vaddr[3:0] 对齐/非对齐边界（含 size[2]=1 要求 vaddr[3:0]=0），覆盖 unalignTail 与 instrType[2]=1 的 noAlignCheck
    及 dcacheReq.ready=0/1；合法载荷。
  observation: pipeIn_valid=1 上升沿后、pipeOut_valid=1 时读取 io_pipeOut_bits_align；无效拍与反压拍不比较载荷。
  comparison: 与独立 align 公式（alwaysUnalign=in0_ready&unalignTail_valid；noAlignCheck=alwaysUnalign|instrType[2]；aligned 按 size
    与 vaddr 低位；align=~alwaysUnalign&(noAlignCheck|aligned)）逐项比较；完成义务：每个被接受事务恰比较一次，size×对齐等价类全覆盖，未接受拍无更新，失败定位到 lane/size/vaddr。
- id: C-ALIGN-CROSS
  requirement: R-ALIGN-CROSS
  stimulus: 构造 upBound=byteOffset(size)+vaddr[3:0] 恰为 15/16 的跨 16B 边界、跨 8B 未跨 16B、noAlignCheck（尾段或 instrType[2]）、同拍多 lane
    且 lane 载荷不同的场景（replayHi/fastReplay/replayLo/ldin 及 dcacheReq.ready=0/1）；合法载荷。
  observation: pipeOut_valid=1 时采集 io_pipeOut_bits_unalignHead、io_is128Req 与 io_wakeup_valid；仅在有效接受/有效相位比较，无效拍不比较。
  comparison: 与独立 upBound/crossBank 模型比较（upBound 按 replayHi>fastReplay>replayLo>ldin 的 valid 优先级取 lane 自身载荷；crossBank=~noAlignCheck&upBound[4]；crossBank
    抑制 wakeup）；完成义务：每个被接受事务恰产生一次 unalignHead/对应 wakeup/is128Req，多 lane 场景来源 lane 正确，空拍无多余唤醒，全部边界类覆盖。
- id: C-128
  requirement: R-128
  stimulus: 覆盖 unalignTail_valid（含 dcacheReq.ready=0/1 反压拍）、跨 8B 未跨 16B、跨 16B、vaddr[3]=1 与 noAlignCheck 各 lane 组合，输入合法载荷。
  observation: 采集 io_is128Req（组合输出，不按 ready 门控）及同拍 pipeOut 选中源/pipeIn_valid；反压拍仅验证 unalignTail 分支，不当作已发射事务。
  comparison: 与独立 is128Req 布尔公式 unalignTail_valid | (~noAlignCheck&~upBound[4]&~vaddr[3]&upBound[3]) 比较，区分尾段恒 1 与普通跨半字条件；完成义务：每个有效/反压组合逐点比较，已接受的
    128 请求在 pipeOut 恰出现一次，空拍无额外事务。
- id: C-TLB-REQ
  requirement: R-TLB-REQ
  stimulus: 覆盖 unalignTail/replayHi/replayLo/ldin 四种 TLB 源单独与多源组合有效、fastReplay 单独、fastReplay+ldin 同拍、ldin 无效及 dcacheReq.ready=0/1；合法载荷并取可区分
    vaddr/fullva/firstIssue 源。
  observation: 仅 io_tlbReq_valid=1 时采集 io_tlbReq_bits_vaddr[49:0]、fullva[63:0]、checkfullva 及有效拍判断；与同拍接受条件关联，反压拍 valid=0 时
    bits 不比较。
  comparison: 与独立 TLB 源选择模型比较（valid=(unalignTail|replayHi|replayLo|ldin)&dcacheReq.ready；vaddr 按 unalignTail>replayHi>replayLo>ldin
    链，fastReplay 或 ldin 无效时回退 ldin 合成 vaddr；fullva=arb.out.fullva；checkfullva=firstIssue=in5_ready&ldin_valid）；完成义务：每个有效 TLB
    事务恰比较一次且跨 lane 组合显式标注来源，反压拍无 TLB 接受，无额外 TLB 请求。
- id: C-TLB-FIELDS
  requirement: R-TLB-FIELDS
  stimulus: 覆盖 tlbFuOpType[6]/[5]/[0] 的 hyperinst/hlvx 组合、instrType[2]×pftType[1]×pftCoh 的 fromHwPrefetch/isWritePrefetch
    组合（含 replay 强制 pftType=0）、prefetch_i/scalar/uncacheReplay 的 noQuery、fastReplay+ldin 跨 lane 组合及 debug_robIdx 各源来源；合法载荷。
  observation: 仅在 io_tlbReq_valid=1 时采集 io_tlbReq_bits_cmd[2:0]、hyperinst、hlvx、kill、fromHwPrefetch、no_translate、debug_robIdx_flag/value/isFormer；valid=0
    不比较 bits。
  comparison: 与独立字段编码模型比较（hyperinst=tlbFuOpType[6]&~[0]；hlvx=tlbFuOpType[6]&tlbFuOpType[5]&~[0]；kill/no_translate=arb.out.noQuery；cmd={2'b0,isWritePrefetch}，isWritePrefetch=arb.out.instrType[2]&pftCoh；fromHwPrefetch=arb.out.instrType[2]&~pftType[1]）；显式记录与验证侧摘要的差异项（OBS-15）并保持
    inferred/open；完成义务：每个有效 TLB 事务全字段比较，跨 lane 组合列为显式检查，未导出字段（OBS-10）不判 PASS。
- id: C-DCACHE-REQ
  requirement: R-DCACHE-REQ
  stimulus: 覆盖 prefetch_i（instrType=4,pftType[0]=1）、prefetch_r（pftType[0]=0）、uncacheReplay=1、普通 load、fastReplay 及 ldin prefetch
    0x0/0x1，并组合 dcacheReq.ready=0/1；合法载荷。
  observation: 采集 io_dcacheReq_valid（不按 ready 门控）与 io_pipeOut_valid；未有效/反压拍不把组合 valid 当已发射事务。
  comparison: 与独立抑制模型比较（dcacheReq.valid=arb.out_valid & ~(instrType[2]&pftType[0] | uncacheReplay)）；确认 prefetch_i 与 uncacheReplay
    抑制 DCache 而 TLB/forward 仍按各自规则；完成义务：每个有效输入组合的抑制结果恰比较一次，反压拍 pipeIn_valid=0 不更新 pipeOut，无额外 DCache 请求。
- id: C-DCACHE-FIELDS
  requirement: R-DCACHE-FIELDS
  stimulus: 覆盖 instrType=1/4、isWritePrefetch=instrType[2]&pftCoh 为 0/1、不同 vaddr/mask/lqIdx 与四条 lane 来源；在 dcacheReq.valid=1
    的有效拍比较。
  observation: 仅在 io_dcacheReq_valid=1 时采集 io_dcacheReq_bits_cmd[4:0]、vaddr[49:0]、vaddr_dup[49:0]、mask[15:0]、instrtype[3:0]、lqIdx_flag/value；valid=0
    不比较 bits。
  comparison: 与独立字段编码模型比较（cmd[4:2]=0、bit1=instrType[2]、bit0=isWritePrefetch；instrtype 为 0 或 3；vaddr=vaddr_dup=arb.out.vaddr；mask/lqIdx
    透传）；完成义务：每个有效请求全字段比较，cmd 位域与验证侧摘要差异显式记录，未导出字段（OBS-11）保持 open 不判 PASS。
- id: C-FWD-SQSB
  requirement: R-FWD-SQSB
  stimulus: 驱动四条 lane 的 vaddr/sqIdx*/size/loadWaitBit/loadWaitStrict/waitSqIdx* 为可区分值并令仲裁产生有效输出；含无 valid 拍与 dcacheReq.ready=0/1
    反压拍；合法载荷。
  observation: 采集 io_sqSbForwardReq_valid 及全部导出 bits（vaddr/sqIdx_first_flag/sqIdx_second_flag/sqIdx_value/size/loadWaitBit/loadWaitStrict/waitSqIdx_first_flag/waitSqIdx_second_flag/waitSqIdx_value）；仅
    valid=1 时比较 bits；ssid/storeSetHit 无端口保持 open。
  comparison: 与独立 arb 输出映射逐字段比较并确认 valid=arb.out_valid；完成义务：每个仲裁有效拍恰比较一次，全部导出字段覆盖且无杂散 valid，未导出字段（OBS-07）不判 PASS。
- id: C-FWD-REPLAY
  requirement: R-FWD-REPLAY
  stimulus: 覆盖 replayHi（entrance[1]=1）的 uncacheReplay/forwardDChannel 四种组合、replayLo 与 ldin 同字段置位（不得触发）、ncReplay 0/1 及 dcacheReq.ready=0/1；合法载荷。
  observation: 采集 io_uncacheForwardReq_valid/bits_vaddr、io_mshrForwardReq_valid/bits_mshrId、io_tldForwardReq_valid/bits_mshrId、io_uncacheBypassReq_valid/bits_lqIdx/isNCReplay/isMMIOReplay；仅
    valid=1 时比较 bits，valid=0 只核对 valid。
  comparison: 与独立门控模型比较（uncacheForward=in1_ready&replayHi_valid&uncacheReplay；mshr/tld=in1_ready&replayHi_valid&forwardDChannel；bypass.valid
    同 uncacheForward 且 lqIdx 取 replay 原始输入，isNCReplay=uncacheReplay&ncReplay、isMMIOReplay=uncacheReplay&~ncReplay）；完成义务：只有高优先级
    replay 接受能发起 forward/bypass 且每有效事务恰比较一次，低优先级/ldin 不产生 forward，未导出字段（OBS-08/09）保持 open。
- id: C-WAKEUP
  requirement: R-WAKEUP
  stimulus: 覆盖各 scalar lane 单独/组合接受、prefetch/vector instrType[0]=0、ldin fuOpType[0]=1、crossBank upBound 边界、dcacheReq.ready=0/1，以及
    need0>need1>need2>need3>needScalar 同时有效的优先级组合；合法载荷。
  observation: 采集 io_wakeup_valid 与 valid=1 时的 io_wakeup_bits_rfWen/io_wakeup_bits_fpWen/io_wakeup_bits_pdest[7:0]；空拍不比较 bits；crossBank
    时期望 valid=0。
  comparison: 与独立 wakeup 模型比较（needX=lane 被接受且 instrType[0]=1；needScalar=firstIssue&~ldin.fuOpType[0]；valid=(need0|need1|need2|need3|needScalar)&~crossBank；字段按
    need0>need1>need2>need3>needScalar 选择）；完成义务：每个有效接受恰产生一次按时唤醒，crossBank 与非 scalar 不触发，优先级组合覆盖，未导出字段（OBS-12）保持 open。
- id: C-REG-PIPEOUT
  requirement: R-REG-PIPEOUT
  stimulus: 合法复位后覆盖连续发射、空拍保持、dcacheReq.ready 反压（pipeIn_valid=0 不更新）、间隔事务及复位脉冲（空闲/有效/反压拍、空闲时钟沿同拍与异步释放）；无下游反压；合法载荷。
  observation: 上升沿后采集 io_pipeOut_valid；仅 pipeOut_valid=1 时采集全部 io_pipeOut_bits_*（uop 子集、accessType、vaddr/fullva/size/mask/paddr/noQuery/align/unalignHead/mshrId/replayQueueIdx/uncacheReplay/ncReplay）；异步
    reset 立即确认 valid=0；不复位后首拍/无效拍数据。
  comparison: 与独立单深度寄存模型比较（reset 异步清 pipeOutValid；pipeOutValid<=pipeIn_valid；pipeIn_valid=1 时载入仲裁输出与独立派生 align/unalignHead，否则保持）；完成义务：每个被接受事务下一拍恰出现一次且全字段比较，连续/空拍/反压/复位序列无丢失、重复或错序，valid=0
    不比较载荷。
- id: C-PERF
  requirement: R-PERF
  stimulus: 驱动覆盖 pipeIn_valid 连续脉冲、空拍及 arb.out_valid&~dcacheReq.ready 反压事件的序列，持续多拍并含复位；复位后前两拍单独标记未知。
  observation: 按两拍延迟在上升沿后采集 io_perf_0_value[5:0] 与 io_perf_1_value[5:0]，并记录对应两拍前实际事件；复位后前两拍不比较。
  comparison: 与独立 1 位事件两级延迟模型比较（perf_0=pipeIn_valid 两级延迟、perf_1=arb.out_valid&~dcacheReq.ready 两级延迟，零扩展为 6 位、非累计计数、高 5 位恒
    0）；完成义务：每个事件延迟两拍恰比较一次，连续/间隔/反压序列无漂移，复位前两拍不作为 PASS。
- id: C-LRQALLOC
  requirement: R-LRQALLOC
  stimulus: 驱动 ldin 被接受（in5_ready&ldin_valid）且 fuOpType[0]=0/1，含 ldin 被更高优先级 lane 阻塞、dcacheReq.ready=0 与无 ldin valid 场景；合法载荷、distinct
    robIdx/lqIdx。
  observation: 采集 io_lrqAlloc_valid 与 valid=1 时的 io_lrqAlloc_bits_robIdx_flag/value/isFormer、lqIdx_flag/value；valid=0 不比较
    bits。
  comparison: 与独立 firstIssue 模型比较（firstIssue=in5_ready&ldin_valid；lrqAlloc_valid=firstIssue&~ldin.fuOpType[0]；bits 取 ldin
    原始输入身份而非 arb.out）；完成义务：仅 scalar ldin 首次有效发射产生一次分配，prefetch/被阻塞/反压/无 valid 均不产生，无额外分配。
- id: C-LEGAL-DOMAIN
  requirement: R-LEGAL-DOMAIN
  stimulus: 待 owner 独立合同确认后按 producer 真实编码与许可构造合法前态与输入（valid/bits 在 ready=0 时保持或撤销、未使用字段、同拍 replay+ldin 身份与年龄、imm[63:12]/src_0[63:50]、异常位、复位时机、裁剪
    lane）；当前不得用自拟协议冒充合法域。
  observation: 驱动输入与 DUT 的实际握手（valid&ready 接受沿）；仅记录并检查已确认合法域条件，未确认字段不判 PASS。
  comparison: 待合同确认后定义与独立依据对齐的合法域检查；当前保持 open，不计入通过范围；完成义务：取得 owner 批准文件并重启后补齐定向场景与判据，否则在 verification 规格中登记 gap/残余与承接方。
- id: C-RESET-UNDEF
  requirement: R-RESET-UNDEF
  stimulus: 在合法前态与在途状态下施加 reset 并释放，覆盖释放后前两拍；数据/计数寄存器复位语义待 owner 确认后再扩展定向激励。
  observation: reset 前后采集 io_pipeOut_valid、pipeOut_valid=1 时 bits 与 io_perf_0/1_value；当前仅比较异步 reset 后 valid=0，不比较数据/计数寄存器。
  comparison: 待 owner 确认数据寄存器与性能寄存器复位及无效拍载荷是否 don't-care 后定义独立判据；当前保持 open，不将复位前/无效拍值当期望，不计入通过范围；完成义务：取得合同后补成对比对与无副作用检查。
- id: C-CLK-RESET
  requirement: R-CLK-RESET
  stimulus: 在空闲、有效事务与反压拍分别拉高 reset 一个或多个周期后释放，再驱动 pipeIn_valid 事务；覆盖 reset 与 clock 同沿/异步上升沿及复位后首个有效事务；合法输入。
  observation: reset 期间与释放后每拍采集 io_pipeOut_valid、pipeOut_valid=1 时 bits、io_perf_0/1_value[5:0] 及组合输出有效相位；异步 reset 立即确认 valid=0。
  comparison: 与独立时序模型比较 pipeOutValid 异步清 0 及释放后按 pipeIn_valid 更新；数据/perf 无复位语义及释放前两拍保持 open，不把无效拍值当期望；完成义务：确认异步清除即时可见与释放后首个有效事务正确，不确定项登记为
    gap 而非 PASS。
- id: C-HANDSHAKE
  requirement: R-HANDSHAKE
  stimulus: 遍历 lane valid 组合（无 valid、单 valid、多 valid、反压保持与撤销）与 dcacheReq.ready=0/1，含无 tlbReq/pipeOut ready 的正常路径；合法域下输入。
  observation: 每拍采集四个源 ready、io_pipeOut_valid 与各组合输出 valid/bits（tlbReq/dcacheReq/forward/bypass/wakeup/lrqAlloc/is128Req）；按有效相位（valid&ready
    接受沿或组合有效拍）比较。
  comparison: 与独立握手模型比较：仅 valid&ready 记接受，反压时全源 ready=0 且 pipeIn_valid=0，不假设不存在的 tlbReq/pipeOut ready 或时钟使能；完成义务：所有 valid
    组合与 ready 值覆盖，无虚假/漏接受，接受事件与 pipeOut 出现次数对账。
- id: C-OBS-PORT
  requirement: R-OBS-PORT
  stimulus: 当前对已导出字段做有界对照并登记未导出字段；待 owner 消费者合同确认后再对 OBS-01..OBS-18 未关闭项设计定向激励。
  observation: 将现有导出端口与 3.3 节 OBS-01..OBS-18 逐项对照（端口存在性、位宽/截断、valid 门控与来源 lane）。
  comparison: 已导出字段与独立模型逐项比较；未导出/截断/缺端口字段保持 open 并记录影响，不按端口裁剪判 PASS；完成义务：每项 OBS 状态明确（关闭条件、承接方、影响），在 verification 规格中为未关闭项安排场景或
    gap 处置。
```

## 7. 本阶段边界

阶段 2（dut_function_understanding）深化 requirements 的功能理解并核对时钟/复位、端口方向/位宽、上下游责任、合法前提与观察精度；阶段 3（functional_specification_analysis）按 3.1-3.4.2 完成行为分组（12 个 behavior_groups 覆盖 25 条 requirements）、功能点定义与拆分澄清、25 个检查点的合法刺激/有效相位/观察字段/独立比较/完成义务细化，以及来源含义复核（3.6 节，修正 G-LANE 与 R-LANE-FIELDS 的源码行范围并登记 Scala/RTL 编码差异）。当前 `document_mode=derive` 且无独立文档，不生成逐行映射；全部要求保持 `inferred/open` 并附 next_action。本阶段不运行 DUT、不编写全量用例/环境/模型、不声称任何硬件功能已验证或已通过；场景组织与执行在后续阶段进行。
