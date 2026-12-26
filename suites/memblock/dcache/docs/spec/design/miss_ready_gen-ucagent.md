
# MissReadyGen 设计规格

## 1. 本次 DUT、参数与版本

- DUT：`MissReadyGen`，RTL top `MissReadyGen`，单文件 `rtl/miss_ready_gen/MissReadyGen.sv`（SHA-256 `dd24eafdb1aa93ecc4f5613b4da22d9a43ff57872a620ec1bab4b59447163489`）。
- 基线：香山 `public-9b0eeb0a5` / `DefaultConfig`，完整 commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`；输入包来自 `ucv4xs` commit `e0673139cceded3643681e494429cb816cab0918` 锁定发布包（见 `MissReadyGen/inputs/provenance.json`）。
- 实例层次与生成身份：旧基线切分表记录 Chisel 定义在 `src/main/scala/xiangshan/cache/dcache/DCacheWrapper.scala:974`，实例路径 `XSTop.core_with_l2.core.memBlock.inner_dcache.dcache.missReadyGen`；该表标注基线 `public-e716c7658`，本轮需以当前基线 RTL 实际端口重新核对，不能直接沿用旧映射结论。
- 参数：本 RTL 为固定生成模块，无参数化配置、无时钟、无复位、无内部状态；数据通路仅由连续赋值组成。
- 端口：4 组输入通道 `io_in_{0..3}` 与 4 组查询输出 `io_queryMQ_{0..3}`。每路输出 `req_valid`、全部 `bits_*` payload 与输入对应字段 1:1 直通；输入 `ready` 由对应 `io_queryMQ_{i}_ready` 直通。通道 0 额外包含 `pf_source`、`full_overwrite`、`word_idx`、`amo_data[127:0]`、`amo_mask[15:0]`、`amo_cmp[127:0]`、`store_data[511:0]`、`store_mask[63:0]`；通道 1..3 额外包含 `isSpecMiss`。

## 2. 责任边界

- 本层职责：把上游 `LoadPipe ×3` 与 `MainPipe` 的 4 路 miss 请求（valid + 全部 payload 字段）原样送到 `MissQueue` 的 4 个查询端口，并把 MissQueue 的 `ready` 原样回送各路，且 4 路之间相互独立。
- 上游（生产方）职责：产生满足 DCache 内部协议的 `valid`、payload 与 `ready` 语义；本 DUT 不校验、不转换、不缓冲任何字段。
- 下游（消费方）职责：`MissQueue` 产生每路 `ready` 并消费查询请求。
- 明确不属于本层：仲裁、队列/缓存、MSHR 分配、请求编码合法性检查、跨通道顺序保证、上游 LoadPipe/MainPipe 与下游 MissQueue 的整机行为。这些由相应模块或上层验证承接，不在本 DUT 证据范围内。
- 合法输入域：由于本模块为纯组合直通，所有端口位模式都在端口级可驱动；真实 producer 的协议编码/互斥/许可条件属于上游合同，不能把上游协议约束当成本层需求，也不能用违反上游协议的探针声称发现了 DUT 功能错误。本层验证覆盖端口级透明性与通道独立性。

## 3. 主要风险

1. 端口/位宽漂移：新基线 RTL 可能相对旧基线文档增删字段或改变位宽，导致参考合同与实际端口不一致。
2. 字段漏接或错接：某个 payload 字段未接到对应输出、接到错误通道或位序错误；宽载荷（`store_data` 512-bit、`store_mask` 64-bit、`amo_data`/`amo_cmp` 128-bit）风险更高。
3. 通道串扰：某路的 valid、payload 或 ready 变化影响其它通道输出。
4. 组合语义误判：本模块无时钟/复位，若测试环境按多拍状态机假设采样，可能掩盖或制造差异。
5. 历史资料适用性：参考功能点与旧证据绑定旧基线，旧 PASS 仅供参考；文档自身声明设计 owner 逐条确认尚未完成。
6. 覆盖观察精度：Verilator 对连续赋值可能不产生 line/branch 点，需以功能覆盖与 DUT-only toggle 作为补充证据，不能把 0/0 误当作未采集。

## 4. 覆盖目标

- 功能覆盖：按参考功能点建立覆盖组，覆盖 4 通道 × valid/ready/payload 形态、通道 0 宽字段类别、通道 1..3 字段类别、通道间独立性（单路有效、多路有效、ready 位图）及 channel×valid、channel×ready 交叉；正式功能覆盖目标为声明组 100% 命中，且命中必须来自已比较的真实 DUT 运行。
- 原生覆盖：启用 Verilator 原生覆盖采集；对实际报告出的 line/branch/toggle 点逐一审阅。若 line/branch 无点（纯组合 assign），记录 0/0 的实际依据；toggle 目标为当前 RTL 全部 DUT 位翻转（旧基线记录为 3512/3512，需以本轮实际分母复核）。
- 任何覆盖缺口必须区分缺要求、缺用例、缺观察或有依据的不适用，不得删除 bin、降低 goal、缩小交叉或扩大豁免来取得绿色结果。

## 5. 退出条件与交付口径

区分两种交付：

1. 硬件通过交付：当前基线 RTL 完成原生构建并有有效构建回执；全部 active 场景在真实 DUT 上以本任务 seed 执行并逐例比较；所有 planned 单元的 `ut_check` 比较通过；功能覆盖达到上述目标；原生 line/branch/toggle 覆盖已审阅且无未归因必验缺口；无未确认的必测要求缺口。只有满足这些条件才能声明该 DUT 在本任务约定范围内硬件通过。
2. 如实披露报告交付：若存在真实 FAIL/ERROR/XFAIL/UNCERTAIN、未运行场景、独立 oracle 不足或覆盖缺口，则按报告交付，在报告与问题记录中保留原始运行、精确 nodeid、种子、构建身份与证据，明确标为 INCOMPLETE/FAIL 及残余项、承接方与关闭条件；流程完成不等于硬件验收通过。

退出前需完成：规格、来源映射、场景与检查点追溯；真实原生构建与全量回归回执；覆盖审阅；问题记录与中文报告。禁止修改受验 RTL、降低覆盖目标或扩大豁免。

## 6. 待确认项

- 设计 owner 对参考功能点 `MRG-FP-001..005` 的逐条签核：当前仅有旧基线整理合同，尚未取得 owner 逐条确认；在取得前不把“合同无异议”扩大为整核设计签核。
- 旧基线实例层次与当前基线映射：需在后续阶段用当前 RTL 端口和实际构建身份复核；如发现端口差异，保留两侧证据并按新端口回补规格，不自动按 RTL 改平。

## 7. 功能要求（requirements）

以下要求来自启动时提供的参考功能点文档，并与当前 RTL 端口逐一核对：4 路输入/输出方向、字段名与位宽一致，无额外输出字段或观察裁剪；`ready` 方向为输出（对应下游 `io_queryMQ_i_ready` 为输入）。所有字段均由公开端口完整观察。

实际端口位宽核对（来自 `MissReadyGen.sv` 声明，输入 `io_in_i_bits_*` 与输出 `io_queryMQ_i_req_bits_*` 同名同宽）：

| 字段 | 位宽 | 出现通道 |
|---|---|---|
| source | 4 | 0,1,2,3 |
| pf_source | 3 | 0 |
| cmd | 5 | 0,1,2,3 |
| addr | 48 | 0,1,2,3 |
| vaddr | 50 | 0,1,2,3 |
| vaddrAlias | 2 | 0,1,2,3 |
| vaddrSet | 8 | 0,1,2,3 |
| full_overwrite | 1 | 0 |
| word_idx | 3 | 0 |
| amo_data | 128 | 0 |
| amo_mask | 16 | 0 |
| amo_cmp | 128 | 0 |
| req_coh_state | 2 | 0,1,2,3 |
| id | 6 | 0,1,2,3 |
| isBtoT | 1 | 0,1,2,3 |
| occupy_way | 4 | 0,1,2,3 |
| cancel | 1 | 0,1,2,3 |
| store_data | 512 | 0 |
| store_mask | 64 | 0 |
| isSpecMiss | 1 | 1,2,3 |

`valid` 与 `ready` 为 1-bit；模块无时钟、复位、内部状态或参数端口。

```yaml
kind: design
dut: MissReadyGen
behavior_groups:
  - id: FG-REQ-READY
    behavior: 四路请求 valid/payload 前向直通、字段位域保真与 ready 反向直通
    source: docs/spec/design/functional-points-miss-ready-gen.md#MRG-FP-001
    responsibility: 本层 MissReadyGen 负责 4 路端口级透明传输与背压回送；上游 LoadPipe/MainPipe 的请求合法性、下游 MissQueue 的接收与排队行为不在本层
    requirements: [FC-001, FC-002, FC-004]
  - id: FG-CHANNEL-INDEP
    behavior: 四路通道之间 valid/payload/ready 互不影响，同拍可任意组合有效
    source: docs/spec/design/functional-points-miss-ready-gen.md#MRG-FP-003
    responsibility: 本层 MissReadyGen 负责通道隔离；跨通道仲裁/顺序由上游或 MissQueue 承接
    requirements: [FC-003]
  - id: FG-ZERO-STATE
    behavior: 无时钟/复位/内部状态的纯组合语义，输出只由当前输入决定
    source: docs/spec/design/functional-points-miss-ready-gen.md#MRG-FP-005
    responsibility: 本层 MissReadyGen 负责组合即时响应与无历史残留；任何时钟域/复位时序由上层模块承接
    requirements: [FC-005]
requirements:
  - id: FC-001
    statement: 对每个通道 i∈{0,1,2,3}，io_queryMQ_i_req_valid 等于 io_in_i_valid，且 io_queryMQ_i_req_bits_* 与同名 io_in_i_bits_* 字段逐位相等；通道0 含 pf_source/full_overwrite/word_idx/amo_data/amo_mask/amo_cmp/store_data/store_mask，通道1..3 含 isSpecMiss。
    precondition: 纯组合模块，无时钟/复位/状态；端口按 RTL 声明驱动，输入位模式任意；不依赖前序状态或历史。
    observation: 在稳定输入向量下整组比较 io_queryMQ_i_req_valid 与全部 io_queryMQ_i_req_bits_* 输出向量和期望值。
    timing: 同一组合求值周期成立，无寄存延迟、无握手门控；valid 与 payload 不受 ready 影响。
    source: docs/spec/design/functional-points-miss-ready-gen.md#MRG-FP-001
    basis: confirmed
  - id: FC-002
    statement: 每路 io_in_i_ready 等于对应 io_queryMQ_i_ready；下游背压只回送同路，不跨路传播。
    precondition: 纯组合模块；io_queryMQ_i_ready 由下游驱动，任意 4-bit 组合；不依赖 valid 或历史。
    observation: 比较 io_in_i_ready 与 io_queryMQ_i_ready 在全部 ready 组合及与 valid/payload 组合下逐位相等。
    timing: 同一组合求值点成立，与 valid 无关。
    source: docs/spec/design/functional-points-miss-ready-gen.md#MRG-FP-002
    basis: confirmed
  - id: FC-003
    statement: 任一路的 valid/payload/ready 变化不影响其它三路的输出；同拍 4 路可各自独立有效或无效、各自 ready。
    precondition: 纯组合模块，无共享状态；4 路输入可同时驱动任意独立位模式。
    observation: 单路变化与多路组合变化时比较全部 4 路输出；固定通道 i 时其它通道输入变化不应改变通道 i 输出。
    timing: 同一组合求值点成立，无跨通道耦合延迟。
    source: docs/spec/design/functional-points-miss-ready-gen.md#MRG-FP-003
    basis: confirmed
  - id: FC-004
    statement: 每个 payload 字段（含通道0 的 512-bit store_data、64-bit store_mask、128-bit amo_data/amo_cmp、48-bit addr、50-bit vaddr 等）逐位透传；全零、全一、单 bit walking、随机值均保持。
    precondition: 端口位模式任意；不假设上游协议编码合法性，不把上游协议约束当成本层需求。
    observation: 对每个字段独立施加全零、全一、walking-bit 与随机值，比较输出对应字段逐位相等，无位序颠倒、裁剪或扩展。
    timing: 同一组合求值点成立。
    source: docs/spec/design/functional-points-miss-ready-gen.md#MRG-FP-004
    basis: confirmed
  - id: FC-005
    statement: DUT 无时钟/复位，输出仅由当前输入决定；同一输入保持多个求值周期输出不变；输入改变后同一求值周期反映到输出。
    precondition: 无复位序列依赖；不要求时钟边沿；多次输入保持与改变之间无状态残留。
    observation: 连续多个求值周期保持同一输入检查输出稳定；改变输入后立即比较新输出；任意历史序列后结果只由当前输入决定。
    timing: 组合立即（同一求值周期），无寄存器延迟。
    source: docs/spec/design/functional-points-miss-ready-gen.md#MRG-FP-005
    basis: confirmed
checkpoints:
  - id: CK-001
    requirement: FC-001
    stimulus: 对 4 个通道分别驱动合法输入向量（全零、全一、walking-bit、随机）到 io_in_i_valid 与全部 io_in_i_bits_*，io_queryMQ_i_ready 取任意组合。
    observation: 在 Step 后同一组合求值点整组采样 io_queryMQ_i_req_valid 与全部 io_queryMQ_i_req_bits_*。
    comparison: 期望由当前输入向量独立构造（req_valid=io_in_i_valid，payload 字段逐位等于同名输入字段），逐通道逐位比较；无额外门控或延迟。
    completion: 每笔输入向量在全部 4 路完成 valid 与所有 payload 字段比较，无未比较通道。
  - id: CK-002
    requirement: FC-002
    stimulus: 枚举 4-bit io_queryMQ_ready 全部 16 种组合，并在 valid/payload 变化时改变 ready。
    observation: 在 Step 后同一组合求值点采样 io_in_0_ready..io_in_3_ready。
    comparison: 每路期望为对应 io_queryMQ_i_ready，逐位比较且与 valid/payload 无关，检查背压不跨路。
    completion: 全部 16 种 ready 组合完成 4 路比较，且与多组 valid/payload 组合交叉验证。
  - id: CK-003
    requirement: FC-003
    stimulus: 逐路单独置有效/改变 payload/改变 ready，再覆盖多路同时有效与不同 ready 位图。
    observation: 同拍采样全部 4 路 io_queryMQ_i_req_valid、req_bits_* 与 io_in_i_ready。
    comparison: 固定通道 i 时仅改变其它通道输入，通道 i 输出必须不变；同时每路输出与自身输入一致。
    completion: 4 路各自完成单路变化隔离比较及至少一组 4 路同时有效组合比较。
  - id: CK-004
    requirement: FC-004
    stimulus: 对每个通道的每个 payload 字段分别施加全零、全一、单 bit walking 与随机值（含 512-bit store_data、64-bit store_mask、128-bit amo_data/amo_cmp、48-bit addr、50-bit vaddr）。
    observation: 采样对应 io_queryMQ_i_req_bits_* 输出字段全部位。
    comparison: 与输入字段逐位相等，无位序颠倒、裁剪、扩展或跨字段串扰。
    completion: 每个通道的每个字段完成全零/全一/walking/随机比较，宽字段每一位都被翻转覆盖。
  - id: CK-005
    requirement: FC-005
    stimulus: 保持同一输入向量连续多个求值周期，再改变输入向量并在同一求值周期观察；穿插任意历史输入序列。
    observation: 每次求值后采样全部输出端口向量。
    comparison: 保持期间输出不变；改变后输出只由当前输入决定且立即等于新期望，与历史无关。
    completion: 至少完成保持多周期、输入切换、随机历史序列后重放同输入三类比较，输出均只依赖当前输入。
```


## 8. 规格复核记录

- 核对范围：`docs/spec/design/functional-points-miss-ready-gen.md`（MRG-FP-001..005 与覆盖组）、`rtl/miss_ready_gen/MissReadyGen.sv` 实际端口、`MissReadyGen-line-map.md` 映射、behavior_groups/requirements/checkpoints 三方一致性。
- 实际核对结果：原文五条功能点均逐条落入 FC-001..FC-005 与 CK-001..CK-005；MRG-FP-002 中“背压不跨路传播”同时由 FC-002/CK-002 与 FC-003/CK-003 覆盖；MRG-FP-005 的无时钟/复位/状态由 FC-005/CK-005 覆盖；通道 0/1..3 字段清单与当前 RTL 端口名、方向、位宽一致。
- 实际修正/补充：在设计规格补充实际端口位宽核对表（含通道 0 的 512-bit `store_data`、64-bit `store_mask`、128-bit `amo_data`/`amo_cmp` 与通道 1..3 的 `isSpecMiss`），明确 valid/ready 1-bit、无参数端口。
- 待确认项：设计 owner 对 MRG-FP-001..005 的逐条签核尚未取得；旧基线（public-e716c7658）实例映射需在构建/环境阶段用当前基线 RTL 实际身份复核。两项均不阻止按已提供合同继续验证，但保持为残余披露。
- 本轮未运行 DUT，不声称任何检查点已通过。
