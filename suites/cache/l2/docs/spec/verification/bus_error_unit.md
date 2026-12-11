# BusErrorUnit 验证规格

状态：获批叶级 UCAgent 验收 **PASS**，schema2 工程接入 **PASS**。适用基线：
`public-292ba8ef6 / DefaultConfig`。设计职责、13 条要求和 4 条 OPEN 见
[设计规格](../design/bus_error_unit.md)。

统一任务名为 `l2/bus_error_unit`。
[交付清单](../../../manifest/bus-error-unit-ucagent-v2.json)连接 RTL2Spec、历次 ToffeeUT、
最终 Checker 和 schema2 回归。现行验收和复验命令见[当前叶级合同与分箱](#当前叶级合同与分箱)。

## 验证结构

实现位于 `testbenches/bus_error_unit/`，按仓库六职责拆分：

| 层 | 文件 | 职责 |
| --- | --- | --- |
| 事务 | `transactions.py` | `Request`、`Event`、`Frame`、相位快照和事务身份；构造器限制当前已审查的合法域。 |
| agent | `env/agent.py` | 面向 testcase 的事务 API、并发所有权、请求历史和场景结账。 |
| driver | `env/driver.py` | 唯一主动引脚驱动者；测试不直接驱动 DUT。 |
| monitor | `env/monitor.py` | 被动采集 E-/E+、A/D、事件、IRQ 和账本证据。 |
| model | `model.py` | 从受控输入历史预测条件性叶块状态；不从 DUT actual 学 expected。 |
| checker | `checker.py` | 字段比较、事务守恒、相位、身份和禁止副作用。 |
| coverage | `coverage.py` | 七组功能覆盖及 `gap` 分箱；命中不替代 checker 或产品 oracle。 |
| tests | `tests/` | 功能场景、随机历史、原生接口、环境/模型/覆盖自检和 smoke。 |

fixture 只由 suite 根 `conftest.py` 注册。测试使用 `bus_error_env` 等带 DUT 前缀的 fixture，
避免与同一 suite 的其他 DUT 冲突。原生包从仓库管理的 `dut/bus_error_unit` 加载，导出类为
`DUTBusErrorUnitDut`。

环境直接使用 Toffee 2.4.0 的标准 `XCommClockBackend`。升级到 xcomm 2.0.2 后，标准
backend 的真实周期隔离探测与完整回归均用于确认旧跨 SWIG iterator 中止是否仍存在；
不在工程内复制框架转换逻辑。SWIG 退出时的对象析构警告仍作为绑定生命周期问题保留。

<a id="事务设施准入与证据"></a>

## 准入与观察

当前正式事务域使用六个命名槽的 8-byte Get，以及由 `put_mask` 明确约束的源支持写路径：

- source 为 5 位，读 opcode 为 4，size 为 3，mask 为 `0xff`；
- cause 写只允许已审查的 byte 0/1 形式，value 写只允许低六 lane；
- 非命名地址、别名、保留 opcode/size/mask、reset 高业务、未确认的写与报告并发在入口拒绝
  或保留为 gap；
- A 接受和 D 消费分别按实测 valid/ready 登记，再核对是否同一 UID；
- E- 比较当前响应与旧状态，E+ 只作沿后状态观察，不冒充第二笔响应；
- value 未知 lane 不按零比较，固定高 16 位和已知 lane 始终比较。

拒绝的输入是设施域边界，不是 DUT 负例。总线、策略或 reset 合同补齐后，应先更新设计
spec 和事务合法域，再添加对应 testcase；不得直接放宽构造器来凑覆盖。

## 场景与要求追溯

| 场景 | 主要要求 | 当前入口 | 状态/边界 |
| --- | --- | --- | --- |
| `S-LINK-FLOW` | `BEU-LINK` | `test_api.py`、`test_scenario_templates.py`、native put/payload | active；正常 Get/已审查写，系统协议仍依赖 `OPEN-BUS-01`。 |
| `S-WAIT-HOLD`, `S-WAIT-EVENT` | `BEU-WAIT`、`BEU-VALUE`、`BEU-CAPTURE` | API、random、scenario templates | active；1/3 拍零交付和释放分开结账。 |
| `S-READ-SLOTS` | `BEU-READ` | API、random、scenario templates | active；六槽、补零和非破坏读取。 |
| `S-WRITE-SLOTS`, `S-CAUSE-SW`, `S-CAUSE-MASK`, `S-VALUE-BYTES` | `BEU-WRITE/CAUSE/VALUE` | `test_native_put.py` | 执行的是固定源支持路径；更广生产合法域仍 deferred。 |
| `S-CAP-SINGLE`, `S-CAP-HISTORY` | `BEU-CAPTURE/CAUSE/VALUE` | native payload、random、scenario templates | active；四单源和可见历史。多源合法并发仍 deferred。 |
| `S-ACC-RAW`, `S-ACC-WRITE` | `BEU-ACCRUED` | native put、random、scenario templates | active/条件性；累计写产品权限仍依赖 `OPEN-POLICY-01`。 |
| `S-IRQ-LEVEL` | `BEU-IRQ` | native put、scenario templates | active；叶块电平和 mask/accrued 分离，系统投递不在本层。 |
| `S-RESET-DEFAULT`, `S-RESET-KEEP`, `S-RESET-UNKNOWN`, `S-RESET-RESUME` | 三条 reset 要求 | native startup、scenario templates、API | active；首次未知 value、reset 高业务与首物理沿仍 deferred。 |
| `S-LINK/READ-UNMAPPED`, `S-READ-ALIAS`, `S-WRITE-BOUNDARY` | link/read/write 边界 | 无正式生产入口 | deferred，等待 `OPEN-BUS-01`。 |
| `S-CAP-MULTI`, `S-ENABLE-EDGE`, `S-ACC-BOUNDARY` | capture/enable/accrued 边界 | 覆盖 catalog 保留 | deferred，等待 `OPEN-POLICY-01`。 |
| `S-WAIT-RESET`, `S-RESET-ACTIVE/VALUE/FIRST` | reset 边界 | 覆盖 catalog 保留 | deferred，等待 `OPEN-RESET-01` 及总线/源端合同。 |
| `S-OPEN-*` | 四条 OPEN | 无产品 testcase | gap；合同和独立 expected 到位后才可关闭。 |

精确 nodeid、参数化展开和每个 coverage bin 由测试文件、pytest 收据和
`coverage.py` 共同给出，避免在文档中复制一份会失真的 146 项列表。

## 自检与功能测试

测试分两类，必须分开解读：

- 功能测试使用真实原生 DUT，检查事务、寄存器、事件和 IRQ。历史 UCAgent full 中为
  94 项。
- `selftest` 检查环境、账本、model/checker 注错能力和 coverage 计数；历史 full 中为
  52 项。自检 PASS 不是硬件功能信用。

`api`、`scenario`、`envcheck`、`modelcheck`、`random` marker 已在 suite `pytest.ini`
登记。随机测试由 `UCV_SEED` 控制，默认 seed 1；每次正式运行必须在新结果目录中记录
实际 seed、选择、源码和 DUT build identity。

## Checker 与完成条件

每个适用样本分别记录：

1. reached：预态、输入窗和实际相位已到达；
2. checked：全部适用 A/D、数据、IRQ、状态和禁止副作用已比较；
3. completion：每个请求 UID 的接受/消费、等待窗、后继读回和空闲无额外交付已结清；
4. oracle：expected 来自哪一条独立合同；只有 RTL2Spec/Scala/RTL 同源依据时仍标为
   conditional，不升级为产品 confirmed。

真实 FAIL、ERROR、UNCERTAIN 和未运行项必须保留。不得通过修改模型贴合 RTL、扩大
XFAIL/豁免、删除反例或把 deferred bin 从分母移除来取得全绿。

## 覆盖策略

功能覆盖保留七组且目标不变：

| 组 | 核心范围 |
| --- | --- |
| `COV-LINK` | valid/ready 窗、读写响应、连续/重启交付和 UID。 |
| `COV-WAIT` | 1/3 拍保持、事件更新、释放和 reset 边界。 |
| `COV-DECODE` | 六槽、读写、lane、未映射、别名和边界。 |
| `COV-RECORD` | cause 编码、value lane、写/事件竞争和清除历史。 |
| `COV-CAPTURE` | 四单源、多源、enable 生效沿、闭锁和补发边界。 |
| `COV-IRQ` | raw accrued、覆盖写、两 mask 和双 IRQ 电平。 |
| `COV-RESET` | 无沿断言、高 reset 沿、value 已知性、释放和首沿。 |

功能目标仍为各组 100%。旧 catalog 的 gap 和分母保留在对应历史回执，获批叶级
catalog 的逐项替代和跨层承接见[当前合同](../design/bus_error_unit.md)。
历史 full 为 30.208333%，`covered=false`：LINK 75%，WAIT 33.3333%，DECODE
41.6667%，RECORD 8.3333%，CAPTURE 0%，IRQ 12.5%，RESET 40.625%。这些数字仅描述
`task-000060` 的历史 run，不是仓库重跑结果。

当前仓库统一 RTL 行覆盖门槛为 60%。该门槛只用于本次 schema2 重新运行的当前政策，
不回写历史任务的 99% line / 99% branch / 90% toggle 目标。历史任务实际得到：

- raw line `104/106 = 98.11%`，两条生成 wrapper lifecycle 行 justified 后 effective 100%；
- branch `32/32 = 100%`；
- raw toggle `825/861 = 95.82%`，36 个经审阅点 justified 后 effective 100%。

仓库重跑必须保留原始分母、命中、工具输入和任何处置依据。达到 60% 行覆盖不能替代
功能覆盖、独立 oracle、OPEN 合同或功能 testcase 的完成。

## 历史证据边界

首次 ToffeeUT 接入使用 `task-000060` 的 order 85、
`20261204T073942Z-91156248`：146 PASS、0 FAIL/ERROR/UNCERTAIN，Toffee 2.4.0、
xcomm 2.0.2、seed 1。其最终 verdict 为 `INCOMPLETE`。来源哈希、签名、覆盖和迁移映射见
[交付清单](../../../manifest/bus-error-unit-ucagent-v2.json)。

该 run 在 task-local DUT、路径和包装器上执行，不能作为当前仓库 `suites/cache/l2` 的
build/smoke/full 证据。下面的仓库重跑单独提供当前证据。`workspace.json` 的 binding 是
父级层次观察而非运行状态；当前 release 构建未重新取得父级源码层次，因此保留旧基线观察，
不把 testbench 运行伪装为层次重观察。

## 首次仓库接入结果

当前仓库原始接入运行使用 Toffee 2.4.0、xcomm 2.0.2、ABI 6、coverage protocol 5，从锁定 release
重新提取并构建缓存 `ae5adad84c828dae6497f1a83317fca30a58596ce830b6c8b9b50afd74fd20cb`。
RTL `BusErrorUnit.sv` 的 SHA-256 仍为
`450859d5eb72ba84827ba2775061fe0413ae9c58878b73c55dcc911f85b739ff`。

| 运行 | 结果 | 证据目录 |
| --- | --- | --- |
| smoke | 1 PASS | `results/l2-bus-error-unit-schema2-smoke-20261204T092113Z` |
| selftest | 52 PASS | `results/l2-bus-error-unit-schema2-selftest-20261204T092113Z` |
| 首次 full | 145 PASS、1 FAIL | `results/l2-bus-error-unit-schema2-full-20261204T092113Z` |
| startup 定向复验 | 1 PASS | `results/l2-bus-error-unit-schema2-startup-fix-20261204T092113Z` |
| adapter full | 146 PASS | `results/l2-bus-error-unit-schema2-full-20261204T092900Z` |
| 标准 backend 定向 | 2 PASS | `results/l2-bus-error-unit-standard-backend-probe-20261204T093400Z` |
| 最终标准 backend full | 146 PASS | `results/l2-bus-error-unit-schema2-full-standard-backend-20261204T093700Z` |

### Order 109 与 order 115 增量接入

沿用 `task-000060` 的历史回执和 task-000074 已签名增量证据，没有重跑整个 UCAgent 工作流。
order 109 的 212 PASS、60.0132% 功能覆盖作为前一版证据保留。task-000074 order 115 在既有
来源上新增 22 个节点，完整选择为 **234 PASS**、无失败/错误/UNCERTAIN/取消/deselection，
functional coverage 为 **67.2884%**。其签名收据为
`results/20261205T033832Z-99af9ac2/receipt.json`，签名
`2a5dfd4829d51c337eb4856110e7a7cef5afcdb0dd523919f9ca66292b584332`。七组目标仍为各 100%，
Checker 仍为 `UT_FUNCTIONAL_COVERAGE_INCOMPLETE`；task-000074 在该门槛处暂停以等待 BUS、
POLICY、RESET/boot 外部合同，不能将阶段暂停或 234 PASS 等同产品验收。

Order 115 对 25 个原零 selector 增加命中，没有原有正命中回退。变化包括：LINK 的两个
`outside` delivery；WAIT 的 Value 1/3 拍 hold/release；DECODE 的 `outside`、aligned `size`、
五个窄槽 `byte0_off/high_only` 和窄槽等待；RECORD 的 Value `high_only__silent`。测试使用
真实 A/D 采样、独立设置状态、E-/E+ 叶值、唯一 UID、六槽读回和安静尾窗；预期数据错误对照
实际检查器负例保留。精确零点及尚待证据见 task order-115 Stage 32 review 和本规格的功能点表。

该轮仓库 schema2 的 order-115 全量目录：
`results/l2-bus-error-unit-order115-full-20261205`；收集清单目录：
`results/l2-bus-error-unit-order115-collect-20261205`。收集 **234 项**；全量为 **234 PASS、0
FAIL/ERROR/UNCERTAIN、0 deselected**，seed 1，`public-292ba8ef6 / DefaultConfig`，统一基线
检查通过。构建 ID `2ba9b1c27aa39a69fc70a66af8db24717fc8d54f289fd9e1a59d10d93ce1a44c`，RTL SHA-256
`450859d5eb72ba84827ba2775061fe0413ae9c58878b73c55dcc911f85b739ff`。Toffee 2.4.0 / xcomm
2.0.2。raw RTL coverage.dat 的 line 97/99 (97.98%)、branch 50/50 (100%)、toggle 1538/1722
(89.31%)；line 高于仓库 60% 门槛。全量的功能覆盖为 **67.2884%，`covered=false`**：LINK
100%、WAIT 75%、DECODE 87.5%、RECORD 43.5185%、CAPTURE 40%、IRQ 75%、RESET 50%。功能覆盖门槛
与 RTL 行门槛分别判定，功能各组仍未达到 100%。

schema2 接入采用固定职责映射：事务准入在 `transactions.py`，公共场景 agent 在 `env/agent.py`，
单 DUT 固定 manager 的有界物理适配放 `env/register_path.py`，首显式评估 setup 放 `env/startup.py`，
预期字段比较归 `checker.py`，被动采样仍由唯一 `env/monitor.py`，七组账本归 `coverage.py`，用例留在
`tests/`。suite 根 `conftest.py` 保持唯一；原生加载继续走仓库 fixture、`ucv.runtime` 和标准
`toffee.XCommClockBackend`。不迁移任务私有 native loader、conftest、工作空间配置或历史运行目录。

结构检查 `ucv check l2`、模块身份检查、严格布局结构门禁、doctor 统一基线、collect-only 234 项、
build 缓存校验及 schema2 smoke 均已通过。`--require-transaction-boundary` 仍报告已有启动
低层自检使用的 `RefreshComb`/`Step` 和准入负对照观察 driver 的适配边界；此静态审计不等同功能失败，
未通过伪装属性或新建工具豁免隐藏。集成结果通过，产品结论仍为 **INCOMPLETE**，不关闭四条 OPEN。

首次 full 唯一失败是 `test_quiet_reset_at_first_explicit_eval` 把 Picker wrapper 未规定的
初始 clock 电平固定为 0。新 wrapper 在 seed 1 下起始为 1；这不是 DUT 端口合同或功能失败。
修复只删除该 wrapper 初值断言，继续要求所有 `RefreshComb` 保持相位、完整 `Step` 回到同一
相位，并保留 reset、A/D、IRQ、六槽和账本检查。定向与全量重跑随后通过。

历史最终标准 backend full 的原生 build ID 为
`2ba9b1c27aa39a69fc70a66af8db24717fc8d54f289fd9e1a59d10d93ce1a44c`。
其 raw line 为 97/99（97.98%，满足当前 60% 门槛），branch 为 50/50（100%），toggle 为
1513/1722（87.86%）。其功能覆盖为 30.208333%，`covered=false`，七组数字与上节相同。
因此 integration/build/regression 为 PASS，但产品 verdict 仍为 `INCOMPLETE`。

## 历史增量接入与仓库验收

### task-000074 order 133 增量接入（2026-12-05）

UCAgent 隔离工作区的 order 133 全量为 300 PASS、0 FAIL/ERROR/UNCERTAIN，功能覆盖
86.706349%，采集完整且无非法命中。新增 31 个 selector 命中，保留此前 263 个命中；
CAPTURE、IRQ、LINK 组为 100%，WAIT 75%、DECODE 87.5%、RECORD 94.4444%、RESET 50%。其余
零分箱为 WAIT reset_wait 2 个、DECODE 固定 manager address alias 2 个及 alias write 2 个、
RECORD 零掩码 2 个、RESET 18 个。Master 要求仍为各正权重点 100%，不能用 86.7063% 作为
Stage 32 验收。schema2 仓库全量是单独的当前基线收据，产品状态为 `INCOMPLETE`。

本轮把 order 133 报告矩阵的 23 个新增参数化节点纳入 DUT 测试目录。新层次适配首轮全量发现
两份 `coverage.py` 加载导致 Enum 身份不同及比较失败；已改由工程 `env.ledger` 的规范
coverage 实例导入。23 节点定向回归已通过，首轮接入全量的 242 PASS/58 FAIL 作为失败证据保留，
修正后使用 `results/l2-bus-error-unit-order133-full-certified-20261205` 完成新全量，
300 PASS，0 FAIL/ERROR/UNCERTAIN。native build ID 为
`2ba9b1c27aa39a69fc70a66af8db24717fc8d54f289fd9e1a59d10d93ce1a44c`；line 97/99（97.98%），
branch 50/50（100%），toggle 1538/1722（89.31%）。行目标 60% 已过，toggle 90% 未过，
原生覆盖门槛不通过。功能覆盖 86.7063%，Master 功能验收仍不通过。

上游事实基于 public-292ba8ef6/DefaultConfig RTL 和 Rocket-Chip
a2df1a42399cfe2b343eeb5293796268dc2bc211。L2Top 的 BEU 与其 buffer 共用 reset；XSCore 与
MemBlock 使用对应集成 reset。D-cache 上报经过 `DelayNWithValid_14`，两个 valid 在 reset 时
清零，BEU-valid 还受 CSR enable 和 report_to_beu 限制。因此 D-cache report 不能驱动当前
集成的 reset-high/释放首沿分箱。四路报告输入无共同 ready；新增多源向量只证明 producer
前提满足时的 BEU 叶级行为，不证明整个产品可同拍产生这些上报，也不证明 IRQ 消费端已采样、
路由或确认。

独立 four-state startup 观察及工具包、校验和记录仍在隔离任务审阅目录。除非将 bench、精确
RTL 身份、可重复命令和负对照作为仓库管理证据接入并执行，否则不为
`first_value_read/startup_value_and_x` 记仓库覆盖。

<a id="order-139-schema2"></a>

### task-000074 order 139 增量接入（2026-12-06）

签名全量 `20261205T101438Z-cae46999` 为 302 PASS，新增两条静默热复位对照：
`no-reset` 与 `async-reset`。仓库用例通过既有 Driver、Monitor 和 Checker 检查
已知预状态、同半拍断言和释放、静默高沿及六个真实 CSR 槽位的读回；另用只改变预期值的
错误对照验证检查器。它不证明上游 producer 在热复位期间的可驱动域，不给新功能分箱记分。

仓库独立全量 `results/l2-bus-error-unit-order139-final-20261206` 在相同锁定基线、
原生 build ID 和 seed 1 下为 **302 PASS、0 FAIL/ERROR/UNCERTAIN**，采集完整。
对已准入 Value PutFull 的高 16 位补全双向对照后，与前一次同构建仓库回归相比，
原生 DAT selector 集合相同，新增 16 个翻转命中、无旧命中丢失。原始数据为：

| 指标 | 结果 | 仓库接入口径 |
| --- | --- | --- |
| 原生行 | 97/99（97.98%） | 达到仓库接入记录中的 60% 行基准；不等于 Master 99% 行目标 |
| 原生分支 | 50/50（100%） | 达到 99% |
| 原生翻转 | 1554/1722（90.24%） | 达到 90% |
| 功能覆盖 | 86.7063%，`covered=false` | 七组采集完整、无非法命中，未达到 Master 100% |

`ucv check l2 --require-unified-baseline`、模块身份检查、doctor、严格布局与事务
边界审计、资产审计、原生构建、冒烟、collect-only 及 DUT 全量均通过。
仓库级 `ucv check all`、严格布局和 skill/框架审计也通过，公共工具测试 499 PASS。
波形由 fixture 写到每例的临时目录；原 suite 根遗留波形保留在本地结果目录中，
未放宽布局规则。运行路径与哈希见 [迁移清单](../../../manifest/bus-error-unit-ucagent-v2.json)。
工程接入为 PASS；Stage 32 未验收，产品仍为 **INCOMPLETE**，四条 OPEN 保留。

### Stage 32 复位分箱的可达性

只在同一 `public-292ba8ef6 / DefaultConfig`、功能模式下使用 L2Top/XSTile 的源端证据。
原始行范围和输入哈希见 [迁移清单](../../../manifest/bus-error-unit-ucagent-v2.json) 的
`stage_32_reset_source_review`，不把 RTL 连通性本身作为产品合同。

| 分箱 | 基线证据与处置边界 |
| --- | --- |
| `COV-RESET/active_reset_state/single_report` | D-cache、Data Uncache 和 L2 的发布 valid 在相关复位下清零。I-cache 发布 valid 也清零，但其后两级 Frontend 和一级 MemBlock 转发未复位；发布清零后的三个转发沿才能排空。热复位期间的在途单源报告尚不能排除。需证明合法的复位前 fetch/error 前史、精确高电平采样沿及稳定载荷，不能以长复位排空或叶端可强驱替代。 |
| `COV-RESET/value_update_high/report`、`COV-RESET/first_physical/report` | 现有 S-RESET-VALUE/S-RESET-FIRST 指定 D-cache；其发布 valid 在稳定复位高和首释放沿 E- 不具备资格。I-cache 在途候选不适用于这两个分箱，继续保留零命中，等待准则裁定。 |
| `COV-RESET/first_value_read/startup_value_and_x` | 四态叶级观察不证明产品 boot 有实际获准的首笔读。继续保留零命中，不以二态初始值代替。 |

2026-12-06 补证：原始 release 的 `TLBuffer_18.sv:47-69` 将同复位接到 A 队列，
`Queue2_TLBundleA_9.sv:70-95,139` 在复位时异步清空，出队 valid 仅由非空状态产生，
没有输入直通。首个释放上升沿即使允许入队，沿前也不能向叶子交付 A。这支持 16 个
复位窗口 A/Offer 分箱的适用性裁定，不授权改变分箱或覆盖门槛。

原版 A 队列的独立 Verilator 实验复现了这一边界。匹配的无复位对照可交付原先
等待的 Get；热复位在无上升沿时立即清除该 Offer。释放前同时摆好新 Get 与下游
ready，首沿只入队、第二沿才交付新 source，随后队列为空。该实验只覆盖 A 队列，
不是 BEU 的签名功能用例。另在当前仓库映射上重新执行 BEU 冒烟，结果为 1 PASS；
collect-only 为 302 个节点，集合摘要与 order 139 接入收据一致。不改变产品验收
结论，结果均见迁移清单。

同版 I-cache 构建、冒烟通过。seed 1 的 ECC 注入用例经常规控制寄存器执行，在
复位低期间的原生波形中观察到 5 个沿前样本同时满足 `valid=1`、`report_to_beu=1`，
其中首个样本的物理地址与用例预期 `0xd000` 一致。该结果只证明合格报告可在复位前
发布，未在同一仿真中观测 Frontend/MemBlock 转发、热复位时机或 BEU 捕获；
不是新签名 BEU 运行，不给 singleton 或其他分箱记分。运行身份与哈希见迁移清单。

只有确认获准的在途报告，才用现有事务路径执行匹配的静默与报告对照：
同采 E- 的 reset、四源 valid/载荷、无 A/D、已有 cause/enable，独立比较 E+ 的 value 六字节及
补零、五个复位槽和两路 IRQ，并用合法释放后读回核对结清。无新刺激证据时不记分、不重签旧回执。

## 当前叶级合同与分箱

`task-000084` 承接 `task-000074` 的测试和历史回执。当前叶级判据以
[BEU-LEAF-292ba8ef6-v1](../design/bus_error_unit.md#leaf-contract) 为准。
旧 26 个零分箱保留在 order 139 的历史回执中，替代用例和父级、启动软件的接续条件见
[精确处置表](../design/bus_error_unit.md#exact-criterion-disposition)。

| 条款与功能点 | 仓库执行节点 | 当前分箱 |
| --- | --- | --- |
| `BEU-READ / C-READ` 固定窗内读、byte lane 和空字 | `test_absolute_get_byte_lanes_and_undefzero` | `fixed_window` |
| `BEU-WRITE / C-WRITE` 同址合法 size/掩码对照、六槽读回 | `test_pinned_aligned_size_pair` | `fixed_window_put` |
| `BEU-WAIT / C-WAIT` 复位低保持，放行前零提交 | `test_pinned_finite_held_put[value-3]` | `reset_low_held_put` |
| `BEU-VALUE / C-VALUE` 有效写、等待、无有效 lane 报告与静默对照 | `test_pinned_report_value[partial-*]`、`test_pinned_report_high_value_mask` | `reset_low_value_race` |
| `BEU-RESET-STATE / C-RESET-STATE` 五槽与双 IRQ、`BEU-RESET-VALUE / C-RESET-VALUE` 已知字节保留 | `test_programmed_quiet_async_reset[async-reset]` 和无复位对照 | `quiet_slot`、`quiet_known_value` |
| `BEU-RESET-RELEASE / C-RESET-RELEASE` 静默释放后的读写、独立 UID 对账 | `test_programmed_quiet_async_reset[async-reset]`、`test_programmed_quiet_async_reset_first_write` | `new_uid` |

新增覆盖信用来自带合同来源的实际字段比较和已结清的 A/D 账本。未初始化 Value 的低
48 位、父级首沿交付与撤销、I-cache 在途热复位报告及 IRQ 消费仍按四条 OPEN 承接。

2026-12-06，084 在实际最终 Checker 得到 `ok=true` 与
`verification_status=PASS`，Master 记录 `accepted / succeeded`。签名 order 13
全量为 303 PASS（245 条功能、58 条自检）、七组功能覆盖 100%。原生 raw 行、
分支、翻转为 104/106、32/32、825/861，按该工作流的精确处置审阅后达到 99/99/90
门槛。另在真实 schema2 suite 执行 seed 1 的独立全量，303 PASS、七组功能覆盖
100%、raw 行覆盖 97/99（97.98%，门槛 60%）。签名、工具版本、收据路径和仓库
门检结果见[迁移清单](../../../manifest/bus-error-unit-ucagent-v2.json)。

### 复验命令

从仓库根运行，每次使用新的结果目录：

```sh
sh .ucv/host-env.sh ./scripts/ucv check l2 --require-unified-baseline
./scripts/ucv modules check
.venv/bin/python scripts/audit-suite-layout.py --strict --require-transaction-boundary --suite l2
sh .ucv/host-env.sh ./scripts/ucv prepare l2 --dut bus_error_unit --rtl-source release
sh .ucv/host-env.sh ./scripts/ucv doctor l2 --stage run --require-unified-baseline
sh .ucv/host-env.sh ./scripts/ucv build l2 --dut bus_error_unit --jobs 2
sh .ucv/host-env.sh .venv/bin/ucv run l2 --dut bus_error_unit --workers 1 \
  --collect-only --require-unified-baseline --output results/<collect-id> -- \
  testbenches/bus_error_unit/tests
sh .ucv/host-env.sh .venv/bin/ucv run l2 --dut bus_error_unit --workers 1 \
  --seed 1 --require-unified-baseline --output results/<smoke-id> -- \
  testbenches/bus_error_unit/tests/test_bus_error_unit_smoke.py::test_smoke
sh .ucv/host-env.sh .venv/bin/ucv run l2 --dut bus_error_unit --workers 1 \
  --seed 1 --require-unified-baseline --output results/<full-id> -- \
  testbenches/bus_error_unit/tests
./scripts/ucv report
```

合并前必须同时通过 `ucv check l2`、严格 suite 布局检查和 collect-only，并报告：

- 当前仓库 build identity、基线和工具锁；
- smoke/full 的真实 PASS/FAIL/ERROR/UNCERTAIN 计数；
- raw/effective RTL 覆盖及 60% 行门槛；
- 七组功能覆盖及 `covered` 状态；
- 获批合同的最终验收与四条系统 OPEN 的承接范围。
