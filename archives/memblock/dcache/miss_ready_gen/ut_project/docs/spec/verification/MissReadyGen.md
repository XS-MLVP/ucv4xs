
# MissReadyGen 验证规格

## 范围、来源与合法输入域

本验证规格针对导出顶层 `MissReadyGen`（4 通道，`n=4`），设计依据见 `ut_project/docs/spec/design/MissReadyGen.md`。当前输入盘点为 `document_mode=derive`、`documents={}`，没有启动时提供的独立设计/接口文档，因此所有功能要求均保持 `inferred`，完整配置与通道绑定保持 `open`；本规格不把 RTL 或自写文档冒充 `confirmed` 来源。

DUT 是无时钟、无复位、无内部状态、无仲裁、无缓存的纯组合直通网表：4 个通道的 `io_in_i_valid` 与通道 payload 字段组合直通到同通道 `io_queryMQ_i_req_valid`/`io_queryMQ_i_req_bits_*`；同通道 `io_queryMQ_i_ready` 反向组合直通到 `io_in_i_ready`。本层只验证导出 4 通道顶层的端口恒等与独立性，不验证父层 `DCacheWrapper` 配置、上层协议合法性或未导出字段。

合法输入域为全部输入端口的所有二值位型和全部 `valid`、`io_queryMQ_i_ready` 位图组合；DUT 不检查命令编码、对齐、字段互斥或上游协议保持义务，这些合法性约束属于上游/下游合同，不作为本 DUT 功能反例。未建模 X/Z 与物理延时。小空间采用穷举（4 位 `valid`、4 位 `ready` 各 16 种，交叉 256 种）；宽 payload 字段不展开全笛卡尔积，采用逐字段全零、全一、逐位 walking（覆盖全部位，含宽字段高位）加确定性整向量随机样本，理由是所有导出位均为独立端口线，逐位 walking 加整向量随机足以区分截断、错位与补零，不把“大空间随机抽样”冒充穷举。

## 硬件事务与采样语义

本 DUT 是被动组合直通块，**不存在时钟沿握手接受、单周期事件或状态保持义务**。角色按真实接口划分：上游生产者角色（MainPipe 对应通道 0，LoadPipe 对应通道 1..3；单元测试只代驱其接口端口，不模拟整机行为）在 `io_in_i_valid` 与 `io_in_i_bits_*` 上驱动请求；MissQueue 查询端口消费者角色在 `io_queryMQ_i_ready` 上驱动背压，并接收 `io_queryMQ_i_req_valid` 与 `io_queryMQ_i_req_bits_*`；观察接收端在 DUT 端口边界对全部输出做同拍冻结采样。每次施加输入后的**组合求值点（Step 求值后）**表示组合传播已稳定，观察者在该求值点整组比较 `io_queryMQ_i_req_valid`、`io_queryMQ_i_req_bits_*` 与 `io_in_i_ready`；不虚构时钟沿、不等待多拍、不要求在 valid/ready 期间自动保持。

## 行为族与结果域划分

下表将行为族、合法前提/历史与独立判据区分点关联到场景 ID。状态中 `planned` 表示计划而非 PASS；`gap` 与非适用/出域项写明缺口或承接方。

| 类/组合 ID（场景） | 行为族/要求 | 合法前提与历史 | 合并/拆分依据 | 正确 vs 代表性错误差异 | 计划观察/比较点 | 状态 |
|---|---|---|---|---|---|---|
| S-PASS-VALID-PAYLOAD | G-PASS / MRG-FP-001 | 无时钟/复位前态；任意 valid 位图与任意 payload | 按 valid 与整体 payload 合并；valid=0 的 null 结果域单列 | 正确：req_valid=in_valid 且 bits=in_bits；错误：valid 被 ready 门控或 valid=0 伪造请求 | 组合求值点整组同拍比较 | planned |
| S-PASS-NO-READY-GATING | G-PASS / MRG-FP-001 | 无前态；对同一请求施加 ready=0/1 背景 | 拆出背压组合结果，防用 ready 门控 valid | 正确：ready=0 仍呈现请求；错误：req_valid 被 ready=0 清零 | 组合求值点整组同拍比较 | planned |
| S-READY-BITMAP | G-READY / MRG-FP-002 | 无前态；16 种 ready 位图 × 16 种 valid 位图 | 单独成类，覆盖全部 4 位 ready/valid 小空间 | 正确：io_in_i_ready==io_queryMQ_i_ready；错误：ready 依赖 valid、邻通道串扰或延迟 | 求值点采样 4 位 ready | planned |
| S-INDEP-SINGLE | G-INDEP / MRG-FP-003 | 建立四通道不同基线后单通道扰动 | 单通道扰动作为独立类 | 正确：仅被扰动通道变化；错误：共享 valid/payload/ready 导致未扰动通道跟随变化 | 扰动前后全通道快照比较 | planned |
| S-INDEP-MULTI | G-INDEP / MRG-FP-003 | 多通道并发改变，保留部分变化对照 | 与单通道扰动分开，覆盖并发交叉 | 正确：各通道各自等于本通道输入；错误：全局共享信号或错误合流 | 每次求值全通道快照比较 | planned |
| S-INDEP-DISTINGUISH | G-INDEP / MRG-FP-003 | 四通道同时唯一 valid/ready/payload | 区分性样本类，验证通道身份绑定 | 正确：每通道唯一值只出现在本通道；错误：通道交换/混接会偏离独立期望 | 求值点逐通道逐字段比较 | planned |
| S-FIELD-CH0-SHAPES | G-FIELD / MRG-FP-004 | 无前态；通道 0 全部 19 字段 | 按真实通道字段集分别成类，通道 0 含 8 个独有宽字段 | 正确：512/128/64 等宽字段逐位保真；错误：高位被裁剪、错位或加不存在的 isSpecMiss | 字段整值逐位比较 | planned |
| S-FIELD-CH1-SHAPES | G-FIELD / MRG-FP-004 | 无前态；通道 1 全部 12 字段 | 通道字段不对称，1..3 不与通道 0 合并 | 正确：含 isSpecMiss 逐位保真；错误：补零独有字段、isSpecMiss 错接或高位截断 | 字段整值逐位比较 | planned |
| S-FIELD-CH2-SHAPES | G-FIELD / MRG-FP-004 | 无前态；通道 2 全部 12 字段 | 同上，单独保证通道 2 字段高位覆盖 | 同上 | 字段整值逐位比较 | planned |
| S-FIELD-CH3-SHAPES | G-FIELD / MRG-FP-004 | 无前态；通道 3 全部 12 字段 | 同上，单独保证通道 3 字段高位覆盖 | 同上 | 字段整值逐位比较 | planned |
| S-FIELD-ASYMMETRY | G-FIELD / MRG-FP-004 | 四通道同时驱动互不相同字段型 | 专列字段不对称与补零/别名检查 | 正确：通道 0 独有字段只在通道 0；错误：给通道 1..3 补零/错接或通道 0 漏字段 | 四通道同时比较 | planned |
| S-FIELD-UNEXPORTED | G-FIELD / MRG-FP-004 | 缺 class MissReq 定义的静态资料核对 | 本层端口不可观察，保留 gap | 正确：仅能证明导出字段；错误：把未导出字段当已验证 | 无动态观察，待类型定义 | gap |
| S-COMB-HOLD | G-COMB / MRG-FP-005 | 无时钟/复位；保持固定输入向量 | 保持重复求值单独成类 | 正确：多次快照完全一致；错误：状态漂移/滞后 | 连续求值快照互相比较 | planned |
| S-COMB-CHANGE | G-COMB / MRG-FP-005 | 无时钟/复位；相邻求值间改变输入 | 输入即时反映单独成类 | 正确：下一次求值立即匹配新输入；错误：保留旧值或延迟拍 | 求值序列前后比较 | planned |
| S-DOMAIN-PHYSICAL | G-COMB / MRG-FP-005 | 物理延时/X-Z/亚稳态 | 明确出域，不冒充功能验证 | 不属于二值 RTL 功能域，由门级/时序或形式方法承接 | 无 | out-of-domain |
| S-CONFIG-EXPORTED-4CH | G-CONFIG / MRG-CONFIG | 静态导出端口与父层配置资料核对 | 保留 open 配置缺口 | 可静态确认导出 4 通道；错误：把未知配置绑定当已验证 | 静态端口/源码对照 | gap |
| S-DOMAIN-UPSTREAM-PROTOCOL | G-PASS / MRG-FP-001 | 上游 valid 保持/编码/互斥协议合法性 | 明确出域给上游合同 | DUT 不检查协议；错误：把协议违例当本层功能反例 | 无 | out-of-domain |

## 类别 × 响应结果域矩阵

下表每格用 `planned`（计划，非 PASS）、`gap`、`na` 或 `out-of-domain` 处置，场景 ID 指向对应条目；未执行前不填 PASS/FAIL。

| 行为族 × 结果域 | 正常直通（valid/payload 一致） | 无效/null 抑制 | 背压与 ready 回送 | 跨通道独立 | 字段位保真 | 组合稳定/即时 | 配置静态边界 |
|---|---|---|---|---|---|---|---|
| G-PASS | planned：S-PASS-VALID-PAYLOAD | planned：S-PASS-VALID-PAYLOAD | planned：S-PASS-NO-READY-GATING | na：由 G-INDEP 场景承接，G-PASS 只约定逐通道等式 | planned：S-PASS-VALID-PAYLOAD（整体级）；逐字段见 G-FIELD | na：由 G-COMB 场景承接 | out-of-domain：父层配置由 G-CONFIG 承接 |
| G-READY | planned：S-READY-BITMAP | planned：S-READY-BITMAP（valid=0/混合仍回送） | planned：S-READY-BITMAP | planned：S-INDEP-SINGLE/S-INDEP-MULTI（ready 位图独立性） | na：ready 为单 bit，无宽字段；由 G-FIELD 承接 payload | na：ready 即时性由 G-COMB 场景统一承接 | out-of-domain：父层 ready 绑定由 G-CONFIG 承接 |
| G-INDEP | planned：S-INDEP-DISTINGUISH | planned：S-INDEP-SINGLE/S-INDEP-MULTI（部分通道 valid=0） | planned：S-INDEP-SINGLE/S-INDEP-MULTI | planned：S-INDEP-SINGLE、S-INDEP-MULTI、S-INDEP-DISTINGUISH | planned：S-FIELD-ASYMMETRY（跨通道不同位型） | planned：S-COMB-CHANGE（多通道同时变化） | out-of-domain：父层连线串扰由父层承接 |
| G-FIELD | planned：S-FIELD-CH0/CH1/CH2/CH3-SHAPES | planned：S-FIELD-*-SHAPES（valid=0 仍按端口逐位比较） | na：payload 与 ready 无定义耦合，背压组合由 G-PASS/G-READY 承接 | planned：S-FIELD-ASYMMETRY | planned：S-FIELD-CH0/CH1/CH2/CH3-SHAPES、S-FIELD-ASYMMETRY；gap：S-FIELD-UNEXPORTED | na：字段变化即时性由 G-COMB 场景承接 | out-of-domain：未导出字段与配置域由 G-CONFIG/父层承接 |
| G-COMB | planned：S-COMB-HOLD/S-COMB-CHANGE | planned：S-COMB-HOLD（valid=0 固定向量） | planned：S-COMB-CHANGE（ready 翻转背景） | planned：S-COMB-CHANGE（多通道变化） | planned：S-COMB-CHANGE（payload 字段变化） | planned：S-COMB-HOLD、S-COMB-CHANGE；out-of-domain：S-DOMAIN-PHYSICAL | out-of-domain：配置静态边界由 G-CONFIG 承接 |
| G-CONFIG | na：配置不改变导出顶层恒等协议；动态结果域不适用于开放配置 | na：同上，配置语义待确认 | na：同上，不把未知配置当动态反例 | na：父层通道绑定由父层承接 | na：字段集静态核对由 G-FIELD 与设计规格承接 | na：配置属于静态集成域 | gap：S-CONFIG-EXPORTED-4CH；out-of-domain：完整父层集成由父层承接 |

## 场景清单与独立 oracle

下列场景的完整结构化记录见本页 YAML 块。统一硬件事务描述如下：无前态的每个输入向量由上游/消费者角色在对应端口施加，`valid` 与 `payload` 可同拍任意变化；观察者在每次组合求值点整组冻结全部 4 通道的 `io_queryMQ_i_req_valid`、`io_queryMQ_i_req_bits_*` 与 `io_in_i_ready`，并与同拍输入记录逐通道、逐字段、逐位比较。DUT 无时钟沿、无握手消费、无内部状态，因此完成义务均为“该轮全部驱动通道/字段已比较、无额外响应/输出、无未比较项”；任何场景都不要求也不虚构时钟边沿或反压期间自动保持。

| Oracle ID | 独立来源与适用范围 | 获取方式（不读 DUT 内部） | 覆盖场景 | 局限/未证明 |
|---|---|---|---|---|
| ORACLE-IN-VEC | 驱动侧在求值前冻结的同拍输入向量记录；适用于导出端口二值恒等 | 事务层保存每通道 valid、payload 字段原始位值；期望直接取同名字段 | 全部 active 场景 | 只证明导出端口字段上的恒等；字段集/宽度与内部语义依据仍为 inferred |
| ORACLE-READY-VEC | 驱动侧冻结的同拍 `io_queryMQ_i_ready` 4 位位图 | 期望逐位取输入 ready 位图，不依赖 valid 或其它通道 | S-READY-BITMAP、S-INDEP-*、S-PASS-NO-READY-GATING | 只证明组合回送，不证明 MissQueue 内部 ready 生成策略 |
| ORACLE-COMB-HISTORY | 求值序列的输入变化历史（保持/改变的事件序列） | 期望由当前求值点输入向量生成，比较多次快照与前后求值 | S-COMB-HOLD、S-COMB-CHANGE | 不覆盖物理延时、毛刺或 X/Z |
| ORACLE-STATIC | 设计规格、导出端口表与源码片段的静态对照 | 人工/结构核对端口数量、字段宽度与赋值位置 | S-CONFIG-EXPORTED-4CH、S-FIELD-UNEXPORTED | 非独立 owner 规格，仅作 open/gap 依据，不能当动态通过 |

## 判据区分性与错误算法对照（后续模型自检计划）

以下为后续参考模型/判据实现须构造的错误算法或同源错误对照，目的是让错误期望在指定合法刺激上产生可检查差异；它们不计为 DUT 功能结果，也不得用读取 DUT 输出反推期望。

| 错误算法/同源错误 | 被区分场景 | 区分性合法输入与正确期望 | 错误结果（应被独立比较拒绝） |
|---|---|---|---|
| 用 ready 门控请求 | S-PASS-NO-READY-GATING | valid=1、ready=0 时正确 req_valid=1 | 错误输出 req_valid=0 |
| 通道交换或共享 valid/payload | S-INDEP-DISTINGUISH | 四通道唯一 valid/payload，正确每通道匹配本通道输入 | 交换/共享后至少两通道输出与各自输入不等 |
| 宽字段高位截断/零扩展 | S-FIELD-CH0-SHAPES | store_data[511] 或 amo_data[127] 置 1，正确输出同 bit=1 | 错误输出高位为 0 或不一致 |
| 通道 1..3 补零通道 0 独有字段或错接 isSpecMiss | S-FIELD-ASYMMETRY | 通道 0 独有字段与通道 1..3 isSpecMiss 取可区分位型 | 输出出现补零/别名/串位差异 |
| ready 依赖 valid | S-READY-BITMAP | ready=1111、valid 非全 1 时正确 io_in_i_ready=1111 | 错误输出被 valid 屏蔽 |
| 输出保持旧值/延迟一拍 | S-COMB-CHANGE | 改变输入后正确下一次求值即等于新输入 | 错误输出仍为旧向量对应值 |
| valid=0 伪造请求 | S-PASS-VALID-PAYLOAD | valid=0000 时正确 req_valid=0000 | 错误输出出现非零 req_valid |

## 观察精度、未分类项与残余

- 观察点仅为导出端口 `io_in_i_valid`、`io_in_i_bits_*`、`io_queryMQ_i_ready`、`io_queryMQ_i_req_valid`、`io_queryMQ_i_req_bits_*`、`io_in_i_ready`；无内部状态或隐藏端口可被观察。
- 通道 0 的 19 字段与通道 1..3 的 12 字段不对称：通道 0 独有 `pf_source`、`word_idx`、`full_overwrite`、`amo_mask`、`amo_data`、`amo_cmp`、`store_data`、`store_mask`；通道 1..3 含 `isSpecMiss`。比较时按真实通道字段集与端口宽度分别建模，禁止给缺失字段补零或跨通道复用字段集合。
- 宽字段观察精度：`store_data` 512 bit、`store_mask` 64 bit、`amo_data`/`amo_cmp` 各 128 bit、`addr` 48 bit、`vaddr` 50 bit 的最高位与全部位位置均在 walking 覆盖中；零扩展/截断/错位会产生可区分差异。
- 未分类项：导出 4 通道动态端口域内无已知未分类输入/字段/历史；未导出 `MissReq` 字段（`S-FIELD-UNEXPORTED`）、完整配置与通道绑定（`S-CONFIG-EXPORTED-4CH`）保持 gap，上游协议合法性与物理域按时限/承接方列为 out-of-domain，不计入动态通过。
- 残余责任：设计 owner 确认独立功能/接口规格与 `MissReq` 类型；父层 `DCacheWrapper` 确认 `MissReqPortCount`、`LduCnt`、`StaCnt`、`StorePrefetchL1Enabled` 与通道来源绑定；上游生产者与 MissQueue 承担各自协议合法性；本 UT 只对导出 4 通道顶层已执行且比较的方案负责。

## 覆盖目标承接与一致性自检（计划）

功能覆盖实现须在后续阶段对应本规格的场景 ID 与行为族：设计规格约定组名 `miss_ready_gen.channel/field/independence`（`mrg.*` 仅为历史别名），并规划通道 × valid、通道 × ready 交叉与宽字段逐位形态采样；具体 bin 与真实采样点在覆盖阶段实现并核对，不能用场景标签或 bin 命中代替独立比较。原生覆盖按 task 配置在运行阶段复核，不在本阶段预填结果。

后续 tests/coverage 实现须包含账目一致性自检（机械检查）：每个 requirement 有场景或明确范围处置；每个场景 ID 唯一且被行为矩阵引用；每条 active 场景有对应合法激励与独立 expected；deferred/out-of-domain 有非空 reason 与承接方；不得以自检通过代替实际仿真或把未执行项标成 PASS。

## 基础 API 事务合同与最小合法事务（阶段 9）

本节固定后续基础 API 测试（`@pytest.mark.api`）使用的稳定事务入口、合法域校验、阶段语义与最小合法事务；它是接口合同，不代表任何功能场景已经执行或通过。

- **事务入口**：测试只调用 `ut_project/env/__init__.py` 的 `MissReadyGenEnv.apply(valid=..., payloads=..., query_ready=..., tag=...)` 或 `evaluate(StimulusVector)`，不直接读写物理引脚，也不在 `Execution` 内额外 `Step`。输入向量由 `transactions.make_stimulus` 构造；`transactions.minimal_stimulus(valid=..., query_ready=..., tag=...)` 用显式 `zero_payload(channel)` 为全部 4 通道构造最小合法事务（通道 0 19 字段、通道 1..3 12 字段，不静默补零）。
- **合法域与拒绝**：`valid`、`query_ready` 为 4 位位图（0..15）；`payloads` 必须显式覆盖通道 0..3 各一次，且每通道字段集合与导出端口完全一致（通道 0 无 `isSpecMiss`，通道 1..3 无 `pf_source`/`word_idx`/`full_overwrite`/`amo_*`/`store_*`）；缺失/未知字段、字段值越界、缺通道/重复通道、非法位图在驱动前抛 `PayloadShapeError` 或 `ValueError`，不静默补零。上游命令编码/对齐/字段互斥与 `valid` 保持协议不属本 DUT 合法域校验（见 S-DOMAIN-UPSTREAM-PROTOCOL）。
- **请求发射（emission）**：`StimulusVector` 是发射记录；driver 通过 `AsImmWrite` 写入全部输入引脚（上游 producer 的 valid/bits 与 MissQueue 的 query_ready）后只等待一次 `CombStable` 组合求值。
- **接受（acceptance）**：本 DUT 无时钟、无复位、无内部状态与握手消费，因此不建模时钟沿接受事件，也不产生接受计数；发射成功不等于任何“已接受”状态。测试不得虚构接受/保持/重试义务。
- **响应（response）**：`evaluate` 返回 `ObservationVector`，其 `response`（`OutputSnapshot`）是在同一组合求值点冻结的全部 4 通道 `io_queryMQ_i_req_valid`/`io_queryMQ_i_req_bits_*` 与 `io_in_i_ready` 快照；独立 expected 只由 `model.predict(stimulus)` 从冻结输入推导（同通道 `req_valid=valid`、`req_bits=同通道输入字段`、`in_ready=同通道 query_ready`），不读取 DUT 内部或实际输出。
- **结束（completion）**：`env.finish()` 检查所有已捕获响应均已消费、全部导出引脚保持唯一 owner、覆盖追溯账目一致且历史比较无失败；它不自动补响应、不复位、不清债。每个基础 API 用例在全部比较完成后调用 `finish()`。
- **最小合法事务与独立判据**：最小全零合法事务为 `minimal_stimulus(valid=0, query_ready=0)`，独立期望为 4 通道 `req_valid=0000`、全部 55 个 `req_bits` 字段为 0、`in_ready=0000`；最小活跃单通道事务为 `minimal_stimulus(valid=0b0001, query_ready=0b0001)`，独立期望为通道 0 `req_valid=1`、`in_ready=1` 且全字段 0，通道 1..3 `req_valid=0`、`in_ready=0` 且全字段 0。后续基础 API 测试在此之上扩展到 S-PASS-VALID-PAYLOAD 等场景，不把本接口自检当作功能场景通过。

```yaml
kind: verification
dut: MissReadyGen
behavior_matrix:
- scenario: S-PASS-VALID-PAYLOAD
  outcome: valid=1 通道请求呈递与全部 payload 字段同拍直通一致
  status: planned
- scenario: S-PASS-VALID-PAYLOAD
  outcome: valid=0 通道不产生伪造请求（null 抑制）且 payload 仍按端口恒等
  status: planned
- scenario: S-PASS-NO-READY-GATING
  outcome: ready=0 背压不门控请求直通，ready=1 不伪造或改变请求
  status: planned
- scenario: S-READY-BITMAP
  outcome: 16 种 ready 位图逐位回送到 io_in_i_ready
  status: planned
- scenario: S-READY-BITMAP
  outcome: ready 回送不依赖 valid（16×16 位图交叉）
  status: planned
- scenario: S-INDEP-SINGLE
  outcome: 单通道 valid/payload/ready 扰动下其它三通道输出保持独立
  status: planned
- scenario: S-INDEP-MULTI
  outcome: 多通道并发变化下各通道输出分别匹配独立输入
  status: planned
- scenario: S-INDEP-DISTINGUISH
  outcome: 通道唯一向量的交换/共享错误算法与正确期望产生可区分差异
  status: planned
- scenario: S-FIELD-CH0-SHAPES
  outcome: 通道 0 全部 19 字段零/一/walking/随机逐位保真（含宽字段高位）
  status: planned
- scenario: S-FIELD-CH1-SHAPES
  outcome: 通道 1 全部 12 字段逐位保真（含 isSpecMiss）
  status: planned
- scenario: S-FIELD-CH2-SHAPES
  outcome: 通道 2 全部 12 字段逐位保真（含 isSpecMiss）
  status: planned
- scenario: S-FIELD-CH3-SHAPES
  outcome: 通道 3 全部 12 字段逐位保真（含 isSpecMiss）
  status: planned
- scenario: S-FIELD-ASYMMETRY
  outcome: 通道 0 与 1..3 字段不对称无补零/错接/泄漏
  status: planned
- scenario: S-FIELD-UNEXPORTED
  outcome: 未导出 MissReq 字段与内部语义宽度确认
  status: gap
  reason: 缺 class MissReq 定义与 owner 确认，本层端口不可观察；取得定义或确认后决定本层承接或父层承接，当前不计入 PASS。
- scenario: S-COMB-HOLD
  outcome: 输入保持多次组合求值全部输出快照一致
  status: planned
- scenario: S-COMB-CHANGE
  outcome: 输入改变后下一次求值立即反映新输入（无历史/延迟）
  status: planned
- scenario: S-DOMAIN-PHYSICAL
  outcome: 物理延时/X-Z/亚稳态
  status: out-of-domain
  reason: RTL 功能验证域不含物理延时与未知值；由门级时序/等价/形式方法或硬件验证承接。
- scenario: S-CONFIG-EXPORTED-4CH
  outcome: 完整 DCacheWrapper 配置参数与通道来源绑定确认（导出 4 通道结构静态记录）
  status: gap
  reason: 缺独立配置文档（MissReqPortCount、LduCnt、StaCnt、StorePrefetchL1Enabled）与通道绑定确认；本 UT 仅静态记录导出 4 通道，关闭需设计 owner/父层提供依据。
- scenario: S-DOMAIN-UPSTREAM-PROTOCOL
  outcome: 上游 valid 保持、命令编码与字段互斥等协议合法性
  status: out-of-domain
  reason: DUT 不检查也不保持协议；由上游生产者和 MissQueue 的协议/顶层验证承接，不作为本 DUT 功能反例。
scenarios:
- id: S-PASS-VALID-PAYLOAD
  requirement: MRG-FP-001
  stimulus: 无时钟/复位前态。上游生产者角色（通道 0 对应 MainPipe，通道 1..3 对应 LoadPipe；单元测试仅代驱接口端口）在 4 个通道的 io_in_i_valid 上驱动全0、全1、单通道1与混合共 4 位
    valid 全部 16 种位图，同时在各通道 io_in_i_bits_* 上驱动互可区分的非零位型（全0、全1、walking 代表值与随机）；MissQueue 查询端口消费者角色在 io_queryMQ_i_ready 上驱动独立变化位图。每次施加输入向量后在其组合求值点整组冻结全部输入记录与输出快照；DUT
    不登记握手、不保持 payload。
  expected: 对每个通道 i：io_queryMQ_i_req_valid 逐位等于 io_in_i_valid（valid=1 呈现请求，valid=0 不产生伪造请求）；io_queryMQ_i_req_bits_* 每个导出字段逐位等于同通道
    io_in_i_bits_* 对应字段；无额外响应/输出或隐含跨通道依赖。
  oracle: 同拍输入向量记录（驱动侧在求值前冻结的独立输入历史）+ 设计规格 MRG-FP-001（inferred）；不读取 DUT 内部或从 DUT 输出反推期望。
  completion: 该轮所有驱动的 4 通道每个向量均已在组合求值点完成 valid 与全部导出 payload 字段逐位比较；所有预期输出已消费、无遗漏通道、无额外输出或未比较项；valid=0/1 两类结果域均已覆盖。
  status: active
- id: S-PASS-NO-READY-GATING
  requirement: MRG-FP-001
  stimulus: 无前态。上游生产者在 4 通道驱动可区分 valid（全0、全1、单通道、混合）与可区分 payload；MissQueue 角色在 io_queryMQ_i_ready 上轮流驱动全0、全1、walking 与混合位图，使同一请求分别在
    ready=0 背压与 ready=1 下被组合求值；不施加时钟沿或握手消费。
  expected: io_queryMQ_i_req_valid 与全部 req_bits 字段始终只由同通道 io_in_i_valid/io_in_i_bits_* 决定：ready=0 时请求仍呈现（无门控），ready=1 且 valid=0
    时仍不伪造请求，payload 不随 ready 改变。
  oracle: 同拍 valid/payload/ready 输入向量记录 + 设计规格 MRG-FP-001（inferred）；仅比较端口恒等，不从 DUT 输出推断。
  completion: 每种 ready 背压形态（含全0/全1）下所有通道的 valid 与 payload 比较均完成；未因 ready 状态漏比较请求或引入额外有效性。
  status: active
- id: S-READY-BITMAP
  requirement: MRG-FP-002
  stimulus: 无前态。MissQueue 消费者角色在 io_queryMQ_i_ready 上穷举全部 16 种 4 位 ready 位图（全0、全1、单 bit walking、交替、混合）；上游生产者同步驱动全部 16 种 valid
    位图（形成 16×16 小空间交叉）及不影响 ready 判定的可区分 payload；每个组合求值点采样。
  expected: 对每个通道 i：io_in_i_ready 逐位等于 io_queryMQ_i_ready，不受 io_in_i_valid 位图、payload 或其它通道 ready 影响；无 ready 溢出、丢失或延迟。
  oracle: 同拍 4 位 ready 位图与 valid/payload 输入记录（驱动侧冻结）+ 设计规格 MRG-FP-002（inferred）。
  completion: 16×16=256 个 (ready,valid) 位图组合全部施加并比较 io_in_i_ready 4 位；每组均记录同拍输入；确认 ready 与 valid 交叉无差异，无未比较位图。
  status: active
- id: S-INDEP-SINGLE
  requirement: MRG-FP-003
  stimulus: 先建立 4 通道各不相同的基线输入向量（valid/ready/payload 可区分）；保持其余三通道输入不变，依次只改变单个通道的 valid、payload 字段组和 io_queryMQ_i_ready（每次仅一个扰动），扰动前后各组合求值一次并冻结全部通道输出快照。
  expected: 被扰动通道输出等于其新输入对应的直通期望；未扰动三通道的 req_valid、req_bits 与 io_in_i_ready 快照与扰动前各自对照一致（等于其未变输入的独立期望），无跨通道串扰。
  oracle: 逐通道同拍输入向量记录（每通道独立冻结）+ 设计规格 MRG-FP-003（inferred）；未变通道以基线同值输入作对照，不读 DUT 内部。
  completion: 4 个通道 × {valid, payload 字段组, ready} 的单通道扰动均完成前后全通道快照比较；每个未扰动通道均有保持一致的对照检查；无遗漏通道或扰动类型。
  status: active
- id: S-INDEP-MULTI
  requirement: MRG-FP-003
  stimulus: 无前态。上游生产者与 MissQueue 角色同时驱动多通道并发变化：覆盖 4 通道全变、成对通道变、互补 valid/ready 位图与各通道独立 payload；每个并发向量与上一向量形成可比较的前后快照，并保留至少一组仅部分通道变化的对照。
  expected: 每次组合求值后 4 个通道各自输出（req_valid/req_bits/io_in_i_ready）均等于各自同拍输入直通期望；任一通道变化不改变其它通道除自身输入外的输出值；无全局耦合或共享信号。
  oracle: 各通道独立同拍输入记录表 + 设计规格 MRG-FP-003（inferred）；对每通道逐字段计算期望，负对照使用上一快照的对应输入保持关系。
  completion: 所有列出的并发向量在每个通道全部输出字段上完成比较；多通道全变和部分变化下均无跨通道差异，未比较通道/字段数为零。
  status: active
- id: S-INDEP-DISTINGUISH
  requirement: MRG-FP-003
  stimulus: 在 4 通道同时驱动彼此不同且每通道唯一的 valid、ready、payload 位型（含通道 0 独有宽字段与通道 1..3 的 isSpecMiss 差异值），使交换通道、共享 valid/ready、错接字段等错误算法会产生不同输出；组合求值后冻结全通道快照。
  expected: 每通道 req_valid、req_bits 与 io_in_i_ready 只对应本通道输入且逐位相等；不同通道的输入值不在其它通道输出出现，也不被合并或覆盖。
  oracle: 每通道唯一同拍输入记录（独立向量表）+ 设计规格 MRG-FP-003/MRG-FP-004（inferred）；区分性预期以通道身份绑定，不从输出反查身份。
  completion: 所有通道唯一向量均在组合求值点逐通道逐字段比较；确认跨通道混用/交换将偏离独立期望的区分点已覆盖，无未检查通道。
  status: active
- id: S-FIELD-CH0-SHAPES
  requirement: MRG-FP-004
  stimulus: 无前态。按真实通道 0 的 19 个导出字段（source 4、pf_source 3、cmd 5、addr 48、vaddr 50、vaddrAlias 2、vaddrSet 8、full_overwrite 1、word_idx
    3、amo_data 128、amo_mask 16、amo_cmp 128、req_coh_state 2、id 6、isBtoT 1、occupy_way 4、cancel 1、store_data 512、store_mask 64）逐字段构造全零、全一、逐
    bit walking（每字段全部位位置，含宽字段最高位与其相邻位）和确定性随机整向量；同时以 valid=0/1 与不同 ready 位图作为非关联背景。每次组合求值点冻结输出字段快照。
  expected: 通道 0 的 io_queryMQ_0_req_bits_* 每个字段宽度与导出端口一致，逐位等于 io_in_0_bits_* 同名字段；高位不被裁剪/符号扩展/错位，valid/ready 不改变位保真；不缺失通道
    0 字段也不添加通道 1..3 的 isSpecMiss 等不存在字段。
  oracle: 同拍通道 0 输入向量按真实字段与端口宽度记录（驱动前冻结）+ 设计规格 MRG-FP-004（inferred）；不读取 DUT 内部或从输出反推字段值。
  completion: 通道 0 全部 19 个导出字段均完成全0、全1、逐位 walking（所有位，包括 store_data[511]、store_mask[63]、amo_data[127]、amo_cmp[127]、addr[47]、vaddr[49]
    等高位）与随机向量比较；valid 0/1 下均有 payload 比较，无字段未命中或未比较。
  status: active
- id: S-FIELD-CH1-SHAPES
  requirement: MRG-FP-004
  stimulus: 无前态。按真实通道 1 的 12 个导出字段（source 4、cmd 5、addr 48、vaddr 50、vaddrAlias 2、vaddrSet 8、req_coh_state 2、id 6、isBtoT 1、occupy_way
    4、cancel 1、isSpecMiss 1）逐字段构造全零、全一、逐 bit walking（每字段全部位位置，含 addr/vaddr 最高位）和确定性随机整向量；覆盖 valid=0/1 与 ready 变化背景，组合求值点冻结输出。
  expected: 通道 1 的 io_queryMQ_1_req_bits_* 12 个字段与 io_in_1_bits_* 同名字段逐位相等，包括 isSpecMiss 的 0/1 边界；无宽字段截断或与通道 0 字段混用，不补零缺失字段。
  oracle: 同拍通道 1 输入字段记录 + 设计规格 MRG-FP-004（inferred）；不读 DUT 内部。
  completion: 通道 1 全部 12 字段完成全0/全1/逐位 walking/随机逐位比较，valid 0/1 均比较；isSpecMiss 两值与高位均检查，无未比较字段。
  status: active
- id: S-FIELD-CH2-SHAPES
  requirement: MRG-FP-004
  stimulus: 无前态。按真实通道 2 的 12 个导出字段（source 4、cmd 5、addr 48、vaddr 50、vaddrAlias 2、vaddrSet 8、req_coh_state 2、id 6、isBtoT 1、occupy_way
    4、cancel 1、isSpecMiss 1）逐字段构造全零、全一、逐 bit walking（每字段全部位位置，含 addr/vaddr 最高位）和确定性随机整向量；覆盖 valid=0/1 与 ready 变化背景，组合求值点冻结输出。
  expected: 通道 2 的 io_queryMQ_2_req_bits_* 12 个字段与 io_in_2_bits_* 同名字段逐位相等，包括 isSpecMiss 的 0/1 边界；无宽字段截断或与通道 0 字段混用，不补零缺失字段。
  oracle: 同拍通道 2 输入字段记录 + 设计规格 MRG-FP-004（inferred）；不读 DUT 内部。
  completion: 通道 2 全部 12 字段完成全0/全1/逐位 walking/随机逐位比较，valid 0/1 均比较；isSpecMiss 两值与高位均检查，无未比较字段。
  status: active
- id: S-FIELD-CH3-SHAPES
  requirement: MRG-FP-004
  stimulus: 无前态。按真实通道 3 的 12 个导出字段（source 4、cmd 5、addr 48、vaddr 50、vaddrAlias 2、vaddrSet 8、req_coh_state 2、id 6、isBtoT 1、occupy_way
    4、cancel 1、isSpecMiss 1）逐字段构造全零、全一、逐 bit walking（每字段全部位位置，含 addr/vaddr 最高位）和确定性随机整向量；覆盖 valid=0/1 与 ready 变化背景，组合求值点冻结输出。
  expected: 通道 3 的 io_queryMQ_3_req_bits_* 12 个字段与 io_in_3_bits_* 同名字段逐位相等，包括 isSpecMiss 的 0/1 边界；无宽字段截断或与通道 0 字段混用，不补零缺失字段。
  oracle: 同拍通道 3 输入字段记录 + 设计规格 MRG-FP-004（inferred）；不读 DUT 内部。
  completion: 通道 3 全部 12 字段完成全0/全1/逐位 walking/随机逐位比较，valid 0/1 均比较；isSpecMiss 两值与高位均检查，无未比较字段。
  status: active
- id: S-FIELD-ASYMMETRY
  requirement: MRG-FP-004
  stimulus: 无前态。四通道同时驱动彼此可区分字段型：通道 0 对 8 个独有字段（pf_source、word_idx、full_overwrite、amo_mask、amo_data、amo_cmp、store_data、store_mask）及
    11 个公共字段取与通道 1..3 完全不同的位型；通道 1..3 的 isSpecMiss 分别取 0/1/随机，通道 1..3 公共字段也互不相同；组合求值后整组冻结。
  expected: 通道 0 输出来自其 19 字段输入（含独有字段位型），通道 1..3 输出来自各自 12 字段；isSpecMiss 仅出现在通道 1..3，独有字段位型不泄漏到通道 1..3，也不因给通道 1..3 补零或错接而巧合匹配。
  oracle: 分通道字段 schema 与同拍输入记录（按真实导出端口字段集与宽度冻结）+ 设计规格 MRG-FP-004（inferred）。
  completion: 四通道同时唯一位型下各通道全部字段逐位比较完成；确认通道 0 与 1..3 字段不对称及 isSpecMiss 归属无混用；无缺字段或补零比较。
  status: active
- id: S-FIELD-UNEXPORTED
  requirement: MRG-FP-004
  stimulus: 静态/资料核对，不施加动态激励：核对提供源码 MissReadyGen.sv 导出端口字段集与 Chisel 片段引用的 MissReq 类型，寻找 MissReq 完整定义与未导出字段证据。
  expected: 本层仅能证明导出端口上的字段恒等；若 MissReq 存在未导出字段，其在父层/上层是否直通不由本 DUT UT 可观察，不能记为已验证；当前因缺 MissReq 定义无法确认是否存在遗漏。
  oracle: 设计规格 OP-CH0/OP-CH1/OP-WD 与提供源码静态对照；缺独立 MissReq 定义，非独立行为 oracle。
  completion: 关闭条件：由上游类型 owner 提供 class MissReq 定义或确认导出字段集完整，并明确未导出字段承接层；在此之前保持 gap，不纳入 PASS。
  status: deferred
  reason: 缺少 class MissReq 定义与 owner 确认，无法判断未导出字段及内部语义宽度；本层端口不可观察这些字段，需提供类型定义或确认后由父层承接或补充接口。
- id: S-COMB-HOLD
  requirement: MRG-FP-005
  stimulus: 无时钟、无复位、无初始化。上游与消费者角色一次性施加一组含 valid、各通道完整 payload 和 ready 位图的固定输入向量；保持全部输入不变，在连续多个组合求值点（多次求值）冻结输出快照，不改变任何引脚，也不注入时钟沿或复位脉冲。
  expected: 相同输入下每次求值得到的全部 io_queryMQ_i_req_valid、req_bits_* 与 io_in_i_ready 快照完全一致，且等于同拍输入恒等期望；不存在状态漂移、滞后或额外响应。
  oracle: 固定同拍输入向量记录 + 设计规格 MRG-FP-005（inferred）；比较各次快照彼此及对输入恒等期望。
  completion: 至少多次连续保持求值的全部输出快照均已比较且完全一致；确认全程未写入时钟/复位，输入未意外变化。
  status: active
- id: S-COMB-CHANGE
  requirement: MRG-FP-005
  stimulus: 无时钟/复位。先施加初始向量并求值，随后在两个相邻组合求值之间只改变部分或全部输入（valid、payload 字段、ready 位图，包括单通道、多通道同时变化以及无效到有效/有效到无效切换），立即在下一次组合求值点冻结输出；不等待额外周期或握手。
  expected: 每次输入改变后的下一次求值，全部输出立即等于新输入的同拍恒等期望，不保留旧向量值、无延迟拍；输出只依赖当前输入。
  oracle: 按求值序列保存的同拍输入变化历史 + 设计规格 MRG-FP-005（inferred）；期望仅由新输入向量生成。
  completion: 覆盖单输入位/字段变化、多通道同时变化、valid 与 ready 翻转的每次变化后求值均已比较；输入变化历史与输出快照逐项对账，无遗漏求值点。
  status: active
- id: S-DOMAIN-PHYSICAL
  requirement: MRG-FP-005
  stimulus: 不施加 RTL 动态激励；不在本层验证传播延时、毛刺、X/Z 未知值、亚稳态或功耗/时序行为。
  expected: 这些行为不属于 RTL 功能验证域；本层期望仅覆盖二值组合恒等；不能把功能通过外推为物理时序或未知值正确。
  oracle: 设计规格 OP-ST 与非适用项；物理/时序由门级时序仿真、等价检查或硬件验证承接。
  completion: 不纳入本层动态完成义务；如需物理时序或 X/Z 覆盖，需由对应验证层另行建立输入与环境。
  status: out-of-domain
  reason: RTL 功能验证域不含物理延时、毛刺与 X/Z；本 DUT 无时钟/复位/内部状态，相关属性须由时序/门级或形式验证承接，不能计入本层动态场景。
- id: S-CONFIG-EXPORTED-4CH
  requirement: MRG-CONFIG
  stimulus: 仅静态核对导出顶层 MissReadyGen.sv 的 4 通道端口结构、字段宽度和每个输出恒等 assign，对照 DCacheWrapper.scala 实例化片段；不施加动态激励，不验证完整父层集成。
  expected: 可静态确认导出顶层为 4 通道且通道 0 与 1..3 字段集符合设计规格；完整配置参数（MissReqPortCount、LduCnt、StaCnt、StorePrefetchL1Enabled）、实际通道绑定与未导出字段语义尚无独立
    owner 依据，不能作为动态通过依据。
  oracle: MissReadyGen.sv:2-128/131-193 与 DCacheWrapper.scala 相关片段的静态对照（非独立 owner 规格）+ 设计规格悬挂 open。
  completion: 关闭条件：设计 owner/父层提供或确认基线配置与通道绑定（以及 MissReq 类型）；当前仅记录静态导出 4 通道边界，保持 gap，不进入动态通过范围。
  status: deferred
  reason: 缺独立配置参数定义与通道绑定确认（MissReqPortCount、LduCnt、StaCnt、StorePrefetchL1Enabled），当前只能静态确认导出 4 通道结构，完整配置语义保持未证明。
- id: S-DOMAIN-UPSTREAM-PROTOCOL
  requirement: MRG-FP-001
  stimulus: 不将上游协议违例作为本层正常功能激励：上游 valid 保持到 ready、命令编码范围、字段对齐/互斥、地址合法性等由上游生产者与协议层定义；本 DUT 端口仅原样组合直通，不检查也不保持。
  expected: 本层对任意位型都只做端口恒等比较；协议合法性与违反协议后果不由本 DUT 负责，不能把非法协议探针作为本 DUT 功能反例，也不能据本层结果宣称上游协议正确。
  oracle: 上游生产者与 MissQueue 接口合同（本次未提供独立版本）；本层无对应协议 oracle。
  completion: 不纳入本层动态场景；若后续取得上游协议规格，由上游/DCacheWrapper 协议验证承接，必要时另行扩展验证范围。
  status: out-of-domain
  reason: valid 保持、命令编码与字段互斥等上游协议合法性未提供独立合同且 DUT 不实现检查；由上游生产者/MissQueue/顶层验证承接，本层仅验证端口直通。
```
