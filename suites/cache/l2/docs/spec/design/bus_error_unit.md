# BusErrorUnit 设计规格

状态：获批的 `BEU-LEAF-292ba8ef6-v1` 叶级合同验收 **PASS**。适用基线：
`public-292ba8ef6 / DefaultConfig`。
DUT 键为 `bus_error_unit`，RTL top 为 `BusErrorUnit`，模块身份为
`M-2f4b7cb0807c`。系统合同的四条 OPEN 及其关闭条件见下文。

<a id="requirements-的前提采样及责任"></a>

## 来源与结论边界

[BEU-LEAF-292ba8ef6-v1](#leaf-contract) 是当前固定管理窗和静默复位域的
独立叶级验收依据。任务 084 启动时登记了该原件，适用范围包括获批的复位低报告组合、
命名槽与空字访问、正常等待和静默释放后的首笔准入。BUS、POLICY、RESET/boot、
IRQ 消费的系统义务仍沿下文追溯。

本规格按以下三层取证，三者不可互相替代：

1. 外部协议、寄存器及软件合同决定哪些行为正确。目前这些独立合同尚未完整提供，
   对应 `OPEN-BUS-01`、`OPEN-POLICY-01` 和 `OPEN-RESET-01`。
2. `rocket-chip/src/main/scala/tile/BusErrorUnit.scala` 用于解释设计意图、状态更新和
   生产者/消费者关系，不能单独证明产品策略正确。
3. 锁定 release 生成的 `BusErrorUnit` RTL 和 Picker 导出用于确认本台架实际可驱动、
   可观察的端口与位宽，不能把可达分支当成合法业务输入。

RTL2Spec 来源为获接受的 `task-000002`。其规格包由初版 ToffeeUT `task-000060` 使用，
实现和签名证据随后由 `task-000074`、`task-000084` 增量接续。
统一任务名为 `l2/bus_error_unit`，原任务 ID、签名及适配见
[交付清单](../../../manifest/bus-error-unit-ucagent-v2.json)。仓库运行结论来自本
schema2 testbench 的独立构建和回归。

## 职责与边界

BusErrorUnit 是叶级错误记录寄存器目标，负责：

- 接收 A 通道请求并组合生成 D 通道响应；
- 维护 cause、value、enable、两组 IRQ mask 和 accrued 状态；
- 在时钟沿采样 I-cache、D-cache、Uncache、L2 四路 ECC 错误报告；
- 由 accrued 与两组 mask 分别产生全局和本地 IRQ 电平。

本叶块不负责系统地址路由、ECC 检测或纠错、事件重试/确认、软件处理流程、IRQ 的系统级
投递或确认。叶块没有请求队列，因此内部在途项的 flush/replay/cancel 不适用；这不排除
父级系统的重试和交付义务。

## 物理接口

| 端口组 | 方向与宽度 | 本层语义 |
| --- | --- | --- |
| `clock`, `reset` | 输入，各 1 位 | 状态时钟；reset 高有效。部分状态异步复位，value 的首次值合同保持开放。 |
| `auto_in_a_valid/ready` | valid 输入、ready 输出 | A 请求握手。 |
| `auto_in_a_bits_opcode/size/source/address/mask/data` | 输入，4/2/5/30/8/64 位 | 请求类型、身份、叶块偏移、字节选择和写数据。 |
| `auto_in_d_valid/ready` | valid 输出、ready 输入 | D 响应握手。 |
| `auto_in_d_bits_opcode/size/source/data` | 输出，4/2/5/64 位 | 响应头和所选槽的旧值/当前组合读像。 |
| `io_errors_{icache,dcache,uncache,l2}_ecc_error_valid/bits` | 输入，各 1/48 位 | 四路原始错误报告；无 ready/ack。 |
| `auto_int_out_0`, `io_interrupt` | 输出，各 1 位 | 全局和本地组合 IRQ 电平。 |

测试以目标上升沿前的稳定采样记作 E-，以沿后状态和组合输出稳定后的采样记作 E+。
请求身份由 reset epoch、实测上升沿和驱动请求序号组成；线上 `source` 可重复，不能单独
充当事务身份。

## 本地寄存器图

下表是叶块字节偏移，不是系统物理地址图。仅当 `A.address[11:6] == 0` 时，
`A.address[5:3]` 选择六个槽；槽 6、7 为空。四位状态的位序从低到高为
I-cache、D-cache、Uncache、L2。

| 偏移 | 槽 | 有效位宽 | 观察/更新 |
| --- | --- | ---: | --- |
| `0x00` | cause | 2 | 读回错误来源编码；低字节合格写或事件捕获更新。 |
| `0x08` | value | 48 | 读回错误载荷；低六 byte lane 写或合格事件更新。 |
| `0x10` | enable | 4 | 控制各错误源是否可进入记录路径，不门控 raw accrued。 |
| `0x18` | global mask | 4 | 与 accrued 相交后归约为 `auto_int_out_0`。 |
| `0x20` | accrued | 4 | 记录四路原始 valid；合格软件写可覆盖整个字段。 |
| `0x28` | local mask | 4 | 与 accrued 相交后归约为 `io_interrupt`。 |

窄槽读回高位补零，value 的 `D.data[63:48]` 固定为零。未建立 value 历史的低 48 位不
假定为零；checker 按已知 byte lane 比较。

<a id="c-write"></a>

## 稳定功能要求

以下 13 个 ID 是迁移后保持不变的追溯单位。获批叶级范围以
[合同条款](#leaf-contract) 为准。本表也保留了范围更广的历史候选行为。

| ID | 叶块候选行为 | 可观察结果 |
| --- | --- | --- |
| `BEU-LINK` | `A.ready = D.ready`，`D.valid = A.valid`；读类 opcode 4 返回 D opcode 1，其余候选类返回 0；size/source 回显。共同沿每拍至多一笔。 | A/D 全字段和独立接受/消费账本。 |
| `BEU-WAIT` | A 有效而 D 不 ready 时不接受、不消费、不提交该请求；D.data 是实时所选槽，不是入口快照。 | 1/3 拍持稳、零交付、状态独立变化和首个释放沿。 |
| `BEU-READ` | 六槽非破坏读取并按字段宽度补零；空槽/窗外候选读像为零。 | E- 全响应及后继隔离读回。 |
| `BEU-WRITE` | 合格写在共同沿提交；E- 响应旧值。窄槽只使用 byte 0，value 使用低六 byte lane。 | 写 UID、E-/E+、目标槽和未选槽读回。 |
| `BEU-CAUSE` | 合格软件写覆盖 cause，并优先于同沿事件编码；事件资格使用沿前 cause/enable。cause 单独写不直接改 value。 | cause/value 分槽读回和竞争对照。 |
| `BEU-VALUE` | 有效 byte lane 由软件写替换，未选 lane 保持；无有效 value 写且事件合格时写入完整 48 位载荷。 | 六 lane 已知性、补零和独立读回。 |
| `BEU-CAPTURE` | 沿前 cause 为零时，在 raw valid 与旧 enable 的交集中选择至多一路；候选优先级为 L2、Uncache、D-cache、I-cache。 | 四源 raw 输入及可区分 cause/value 历史。 |
| `BEU-ENABLE` | enable 写在提交沿更新，但同沿事件资格使用旧 enable；新值从下一沿生效。 | enable、记录和 accrued 的分离对照。 |
| `BEU-ACCRUED` | 无合格覆盖写时，accrued 与四路 raw valid 按位 OR；软件覆盖写优先于同沿 raw valid，后续持续 valid 可再次置位。 | accrued 四位、写优先和下一沿回置。 |
| `BEU-IRQ` | 两路 IRQ 分别为 accrued 与 global/local mask 交集的 OR 归约；mask 不清记录或 accrued。 | 两路电平及三槽读回。 |
| `BEU-RESET-STATE` | reset 使 cause、enable、两 mask、accrued 回到 0/F/0/0/0，并使两路 IRQ 为零。 | 无沿断言、高 reset 沿及各槽组合读像。 |
| `BEU-RESET-VALUE` | 已知 value byte 在无沿断言和静默高 reset 沿保持；复位高期间的写/报告候选行为仍需独立合同。 | 已知 byte mask、固定高 16 位和三种 reset 窗。 |
| `BEU-RESET-RELEASE` | 无沿释放不采样；首物理沿按当前 A/D 和事件输入处理，叶块无隐藏重放。 | release、首静默沿、首笔准入及无额外交付。 |

上述行为是叶块特征预期，不等于系统级正确性。合法 opcode/size/mask/address、并发错误源、
reset 内准入和首次 value 读回必须由下列独立合同确认。

## OPEN 合同

<a id="pinned-register-path"></a>

### 固定 manager 的窄范围补充

为解释当前 RTL/功能覆盖增量，已将精确版本的 Rocket-Chip register-node 依据固定在工程现有
review/spec 链接中。该证据只支持受限的 manager 输入域和叶块特征测试，不代表系统软件批准、
地址映射端到端验收或独立产品 oracle。空槽 6/7 的真实 Get/Put、报告前 quiet 窗及比较器负对照
只覆盖对应明确地址和事务，不外推到 4 KiB 以外或别名访问。

来源固定为 Rocket-Chip git object `a2df1a42399cfe2b343eeb5293796268dc2bc211`；哈希与读取行范围：

| 文件 | SHA-256 | 行 |
| --- | --- | --- |
| `RegisterRouter.scala` | `e0396aa6a97f3ffede58133f2431084bdf590a14af01313d055ffd0949d36976` | 31–50, 61–82 |
| `Edges.scala` | `b3d7ed1ea21f369c34c4661caba4e84e142ade1a27b63c9e3649107a2696cec1` | 192–196 |
| `RegMapper.scala` | `38deb6b65cc77c1e378c1514fa6dfd034214f167c007f89685576a491f472afb` | 77–103, 129–149, 177–209 |
| `RegField.scala` | `e0a10e45bba3e0ac6238b300c0c9c1048210671228f3426679736ce021ad805e` | 140–171 |
| `BusErrorUnit.scala` | `0bca26f8fd220134b690fa8593db9270b4730527d4e700b4c2a6ee1938400faf` | 37–46, 117–128 |

该版本确认 manager 地址集为 `0x38010000..0x38010fff`、beat 为 8 bytes，支持 1–8 byte Get、
PutPartial、PutFull，且 `undefZero=true`。RegMapper 用 `addr_hi` 的 beat 索引而非减系统 base，
leaf 看到完整 30-bit A.address；本地译码保留地址低 12 bits。固定 manager 地址 bit 16、27、28、29
为 1，bit 12、17、19、22、23、26 为 0。未映射的 manager 内 word 可被接受并零响应；bit 0 可由
对齐 byte 访问变化，bit 6 可由六个寄存器外但仍在 4 KiB 窗内的 offset 变化。所有 64 个 A.data
bit 会转发，但 value 只接收六个 byte 字段，63:48 不进入叶状态。这些是版本固定的设计/协议
事实，只支持有界叶块刺激，不形成软件保留位写入建议或系统窗外结论。

task-000074 order 115 和当前 schema2 全量已在受限 manager 域命中 offset `0x40` 的 Get/Put、
合法非空无效 byte mask 的静默保持、aligned size 对照及有限期 held Put 后释放。新增命中通过
E-/E+ 比较、六槽读回、UID 和安静尾窗核验；它们只证明这些固定输入族的叶级特征。地址别名、
zero-mask、系统窗外路由、producer 的 hold/cancel/retry 和 manager 外访问仍需 BUS/地址图责任方
合同。原因优先级、并发/持续报告、清除和 IRQ 消费仍需 POLICY 责任方；active reset、首物理沿
和 value 首次已知性仍需 RESET/boot 责任方。保持 `OPEN-BUS-01`、
`OPEN-POLICY-01`、`OPEN-RESET-01`、`OPEN-VERIFY-01`，不从设计意图推断软件策略。

| ID | 未证明范围 | 责任方与关闭条件 |
| --- | --- | --- |
| `OPEN-BUS-01` | 对端持稳/撤回/进展、组合路径许可、系统地址窗、访问编码、对齐、别名和未映射行为。 | 总线与地址图负责人提供 `public-292ba8ef6` 的 producer/consumer 合同及父级实际映射，再把合法域和错误域转成可执行对照。 |
| `OPEN-POLICY-01` | cause/value 编码与竞争、四源并发/持续报告、败选处理、累计清除以及双 IRQ 的产品策略和消费者交付。 | DUT 设计、四错误源、寄存器软件和中断负责人提供版本化合同及独立 expected。 |
| `OPEN-RESET-01` | reset 发布、reset 高期间请求/事件准入、value 首次读回和 X 处理。 | reset 集成与启动软件负责人给出时序、准入和初始化合同。 |
| `OPEN-VERIFY-01` | 超出获批叶级范围的条件性 RTL2Spec expected 如何取得独立产品依据并完成执行。 | 叶级独立合同、schema2 build、smoke 和 full run 已留证；UT 负责人在对应系统合同明确后补齐相关场景与证据。 |

OPEN 不阻塞已具备前提的特征测试，但受影响结果不能标为产品 confirmed。任何基线、端口、
工具锁或父级映射变化都必须重查要求、场景和覆盖。

## 当前判定

`public-292ba8ef6 / DefaultConfig` 下的获批叶级合同和 schema2 工程接入均已通过。
UCAgent `task-000084` 签名 order 13 及仓库独立回归分别录得 303 PASS，七组功能覆盖均为
100%。[当前验收](../verification/bus_error_unit.md#当前叶级合同与分箱)记录两个运行的
覆盖口径和门槛。[order 139](../verification/bus_error_unit.md#order-139-schema2) 是旧判据下的
历史基线，四条系统 OPEN 继续按上表承接。

order 133 增量用例在 schema2 中保留相同 Toffee agent、驱动、被动 monitor、checker 和
coverage 路径。事务资格在 DUT 专属 `transactions.py`，输入侧参考计算放在 `model.py`，
执行与窗口关闭归 `env/register_path.py`。这些用例的条件性叶级来源固定为
public-292ba8ef6 的 DefaultConfig RTL 和
rocket-chip a2df1a42399cfe2b343eeb5293796268dc2bc211。DefaultConfig 的四路报告输入分别接到
I-cache、D-cache、Uncache、L2；它们没有共享 ready 或 BEU 侧优先选择器。D-cache 的 BEU-valid
还要求延迟报告 valid、CSR cacheErrorEnable 和 report_to_beu 同时有效；对应完整 RTL
`MemBlock.sv` 的 `DelayNWithValid_14` 在 reset 清空两个 valid 寄存器，并经过两级发布。
因此，在共享 reset 的当前装配中，稳定 reset 高期间以及释放后的首个物理沿不能用 D-cache
报告满足其首沿选择器。BEU 与 MemBlock/XSCore 的 reset 关联、默认 4 KiB manager 地址
`0x38010000..0x38010fff` 及 D-cache pipeline 发布限定均不等于系统级同时可达性或 IRQ
消费者证明。其余未证明边界继续归属四条 OPEN。

<a id="leaf-contract"></a>
## 叶级验收合同（增量任务并入）

以下内容原为 `beu-leaf-acceptance-v1.md`，SHA-256 为
`817cf2302765b1ba0e3716a1b41fa347a258d9b3a72dff570f23ce783942dda9`。
它是 `task-000084` 的历史输入身份；现并入本 DUT 唯一设计规格，原哈希继续用于核对签名任务输入。

Approved on 2026-12-06 by the task operator's explicit delegation in the
ucv4xs verification session. This decision is a new, binding **leaf UT**
contract. It does not attest to silicon correctness, change RTL, approve a
system waiver, or speak on behalf of BUS, CSR, RESET, IRQ, or boot owners.

Applicability: M-2f4b7cb0807c, l2/bus_error_unit, public-292ba8ef6 /
DefaultConfig, XiangShan 292ba8ef6aa8095595a480d08030cbfbd1947259, top
BusErrorUnit, input RTL SHA-256
450859d5eb72ba84827ba2775061fe0413ae9c58878b73c55dcc911f85b739ff.
Draft reviewed: SHA-256
7d7877cd17cf525f65a6fa7fe9af65f1b1f8e4797eb91ba6b080e36d57c84209.

The operator adopts the bounded clauses below as the independent acceptance
expectations supplied to the next task, before its workers write any tests.
The previously archived Rocket-Chip register-node semantics and XiangShan
composition identify the implemented interface and corroborate applicability;
the paired RTL2Spec and compiled RTL are characterization, not separate
normative sources. In a conflict, report the difference; do not change an
expected value to fit DUT output. See source-index.md for versioned evidence.

## Leaf contract

| Requirement IDs | Approved expectation and admitted domain |
| --- | --- |
| BEU-LINK, BEU-WAIT | Test ordinary aligned Get, PutFull and nonempty PutPartial in the 0x38010000..0x38010fff manager window. For one offered A with stable control/payload in a quiet non-reset interval, D.valid follows A.valid and A.ready follows D.ready. No acceptance, consumption or write commit without the shared sampled edge. On acceptance echo size and source; Get returns AccessAckData and a Put returns AccessAck. Data during a wait is a live register read image, not a queued snapshot; retain independent UID settlement and check read data only as specified for the selected operation. |
| BEU-READ, BEU-WRITE | Named 8-byte slots in order are Cause, Value, Enable, GlobalMask, Accrued, LocalMask at offsets 0x00..0x28. The six named reads are non-destructive and zero-extended (Value high 16 zero); empty aligned words within the admitted window read zero and do not change named registers. Only A/D-accepted writes commit, at the sampled edge. Compare the pre-edge read image separately from post-write reads. Cause uses the low two bits, masks/Accrued low four bits, Value low six byte lanes selected by the mask. Upper padding does not modify state; unrelated registers preserve their state in the absence of a qualifying report. |
| BEU-CAUSE, BEU-VALUE | Cause uses source indices I-cache=0, D-cache=1, data Uncache=2, L2=3. A software Cause write changes Cause, not Value by itself. Effective software writes to Cause take precedence on Cause and effective byte writes to Value take precedence on Value. A legal Value write changes enabled low lanes and preserves other lanes; a winning capture without an effective Value write takes the whole 48-bit payload. Check competition separately for the two registers and use matched quiet/qualified cases. |
| BEU-CAPTURE, BEU-ENABLE | With reset low, a stable admitted leaf report contributes to capture only when old Cause is zero and its old Enable bit is one. For explicitly driven leaf-interface combinations the priority is L2, data Uncache, D-cache, I-cache. New Enable affects the next edge, not a same-edge report. Distinct source payloads and a negative or silent control must distinguish the chosen source. This authorizes leaf combinations and does not assert that any particular upstream software or producer sequence emits them. |
| BEU-ACCRUED, BEU-IRQ | Accrued ORs all raw report valids, even when capture is disabled or suppressed. The accepted Accrued write overrides same-edge raw accumulation; subsequent raw valids can set the bits again. Each interrupt is the OR of its own mask intersection with Accrued. A mask write does not acknowledge or consume an interrupt downstream. Compare both real outputs and relevant register readbacks. |
| BEU-RESET-STATE, BEU-RESET-VALUE, BEU-RESET-RELEASE | With all reports and A inactive, async reset sets Cause, Enable, GlobalMask, Accrued, LocalMask to 0/F/0/0/0 and both IRQs to zero; known Value bytes survive assertion and quiet high-reset edges. Do not assume initial low 48 bits are zero or known. Release alone is not a sample. After a quiet release the first admitted leaf transaction takes a new UID, completes under the same ordinary A/D contract, and does not replay a pre-reset offer. No approved leaf requirement forces a live A or report while reset is asserted. |

## Exact criterion disposition

This is a revised leaf coverage catalog, not credit for old zeros. Preserve
all eleven rows and 26 selectors in the draft/order-139 history. Implement
named checked replacement points with positive goals; retain the rest of the
active obligations. For every row, map the old stable scenario/selector ID to
the new point or separately tracked owner and verification condition.

| Prior selector family | Binding leaf successor and separate obligation |
| --- | --- |
| COV-DECODE/address_alias (high, low); COV-DECODE/write_boundary (alias_high, alias_low) | Replace address-only alias criteria with actual fixed-window decoding: aligned byte Get 0x08/0x09 with matching masks and distinct lane images, in-window empty word, aligned legal Put size/lane variation, preserved bytes and non-target readbacks. System routing/rejection and address distinction outside the fixed window belong to BUS/address-map integration. |
| COV-WAIT/reset_wait (assert_cause, release) | Leaf checks reset-low held transfer preservation and no commit, quiet reset, and first new post-release UID. L2Top/RESET owns cancellation of the outstanding Offer and proving the non-flow-through queue does not deliver a new A on release edge one. |
| COV-RESET/active_reset_state (accrued, cause, enable, global_mask, local_mask, single_report) | Retain one actual checked quiet reset slot obligation per named register and IRQ. Transfer the high-reset singleton to L2Top/Frontend RESET/POLICY. I-cache in-flight must be witnessed with actual upstream history, precise high E-, qualified payload, quiet other sources and no A/D; do not declare it impossible. |
| COV-RESET/value_update_high (high_only_and_report, partial_and_report, report, wait_and_report, write, zero_and_report) | Leaf has quiet high reset retention, plus separate reset-low verified valid write/report competition and no-effect lane controls. High-reset A is outside this leaf contract; old D-cache report selectors stay historical. RESET/producer owns applicable report timing. |
| COV-RESET/first_physical (from_wait_consumed, read, report, still_waiting, write) | Leaf checks quiet release, no event/UID replay, and first admitted read/write settlement. L2Top must check real edge one versus edge two delivery and actual producer timing, not graft I-cache evidence onto a D-cache selector. |
| COV-RECORD/ineffective_value_mask (zero__report, zero__silent) | Approved leaf checks nonempty high-only Value mask, one qualified report and one quiet comparison with distinct prior/value outcomes. Existing hits may be reused as witnesses only if checked under the new criterion in a current signed run. This neither forbids zero-mask TileLink globally nor closes BUS/issuer admission for this manager. |
| COV-RESET/first_value_read (startup_value_and_x) | Leaf checks padding and already-known bytes only. RESET/boot must establish first accepted system read, prior lane initialization and suitable four-state/knownness observation. Do not count a two-state default as proof. |

The draft's 27 non-active scenarios are the migration ledger. Activate leaf
successors only after mapping to actual node IDs, expected/observed comparisons
and coverage points. Keep the BUS/POLICY/RESET/boot/other-configuration
obligations and all historical OPEN IDs in the parent handoff/review, distinct
from the bounded leaf obligations. Do not put unresolved parent behavior into
an active leaf test, suppress any unresolved **leaf** requirement, or silently
drop selectors to claim 100%.

## Acceptance gates

Positive-weight functional goals remain 100%. Native line/branch/toggle
thresholds remain 99/99/90. Rebind every zero-point review to the current run
and exact build. This approval does not extend the old wrapper Finish
exception to other selectors or authorize any generic coverage exclusion.
Run real signed targeted tests first and one current signed full regression
after the delta stabilizes. Final Checker must report both ok=true and
verification_status=PASS. Product claims broader than this leaf contract
require separate verified integration/boot obligations. Keep schema2
engineering PASS separate and rerun its project gates on the actual adoption.
