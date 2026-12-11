# L2Cache 验证合同

## 当前接入（2026-12-06）

本 DUT 为 `mbist/l2_cache_pipeline`，top `L2Cache`，采用 `public-292ba8ef6 / DefaultConfig`。UCAgent task64 的工作流交付已由 Master 接受；这不等于生产协议或系统签核完成。当前仓库实现位于 `testbenches/l2_cache_pipeline/`，六职责分离，环境 fixture 由工程唯一 conftest 注册，原生包通过受管 `ucv build/run` 接入。

来源、原签名 run、源码和构建哈希、迁移差异及仓库回归见 [来源与验收索引](../../../manifest/l2-cache-pipeline-ucagent-v2.json)。原任务正文中的 `inputs/`、`ut_project/`、`tests/` 和阶段性“未执行”描述保留其任务路径及时间含义；仓库当前测试路径为 `testbenches/l2_cache_pipeline/tests/`，`env/transactions.py`、`env/checker.py` 分别迁移到职责根 `transactions.py`、`checker.py`，`env/model.py` 的辅助函数归入 `model.py`。不把旧签名重签为仓库新运行。

要求、功能点、场景和覆盖 ID 沿用下面的接受正文；`inferred` 仍为局部端口关系，六项生产/系统 OPEN 仍待独立合同及集成证据。首评估高 reset 的对照只证明指定启动条件下的叶级行为。报告中的 PASS 仅适用于已选节点；最终硬件/系统验收还须逐项关闭这些 OPEN。

2026-12-06 仓库完整回归 `results/mbist-l2-cache-task64-acceptance-20261206`：seed 1，47 PASS，保留原任务全部 45 个节点及其结果，新增公开 API 冒烟和反馈双向翻转对照。8 个功能覆盖组均为 100%；新版工具原生 branch 40/40、toggle 11592/11592。line 原始值 56/58，两个零点仅为生成 wrapper 的 DPI 终止函数行 157、158，经逐点审阅后有效值 56/56，详见索引中的源码哈希及处置理由。`ucv check mbist` 与严格事务边界审计通过。以上不关闭下述六项 OPEN。

## UCAgent 接受正文


# l2_cache_pipeline 验证规格

## 范围与证据

承接已验收设计规格的七个行为族和全部 16 条 requirement/CK，源条款逐行归属见原文映射。版本为 `public-292ba8ef6 / DefaultConfig`，DUT `l2_cache_pipeline`，RTL top `L2Cache`。当前独立输入盘点与派工支持快照身份，原始 RTL 及两份接受文档的指纹与已验收设计一致。阶段 0–6 的验收和回执沿用各阶段日志及原件。接受文档的 I/O mapping Pass、Testplan Review 以及综合、仿真、回归、断言编译、formal 和 coverage 的 Unrun 均按原件范围引用。当前 `UTProject(runs)` 无全量、比较基线、尝试或 delta，本阶段执行规格检查。

- [设计规格](../design/l2_cache_pipeline.md)
- [原文映射](l2_cache_pipeline-line-map.md)

`active/planned` 表示安排局部端口特征比较。生产域以当前绑定、发射许可和独立接口合同为准，尚待确认。命中域内的单选、单使能、可区分签名和安静反馈是基线候选。越界、`all` 独立激活、双使能、非选路应答、无 ack 覆写与复位期活跃输入作为单列端口探针。预置输入历史、固定向量与判别对照独立于 DUT 读数，候选关系的规格证据等级仍为 `inferred`。六项系统 OPEN 各自保留 `gap`，冷启动隔离另留一个 `inferred` 观察缺口。矩阵的 `planned`、`gap`、`na`、`out-of-domain` 分别表示计划、证据缺口、不适用、超出已授权的配置或层次。

## 接口、相位与身份

时钟/复位源驱动 `clock`、`reset`。上游 MBIST 控制器驱动 `mbist_array[6:0]`、一位 `mbist_all/req/writeen/readen`（斜杠缩写分别带 `mbist_`），及 `mbist_be[63:0]`、写 `mbist_addr[12:0]`、`mbist_indata[255:0]`、读 `mbist_addr_rd[12:0]`。场景以 `U.ctrl`、`U.pay` 简写这五个控制和四个载荷端口。五个目标分别驱动 `D_i.ack` 和 `D_i.outdata`，`D_i.<字段>` 是 `toNextPipeline_<i>_<字段>`，`i=0..4`。目标侧观察 `D_i.array/all/req/writeen/readen` 和 `D_i.be/addr/indata/addr_rd`（`D.ctrl/pay` 共 45 字段）。上游接收端观察 `U.ack=mbist_ack` 和 `U.data=mbist_outdata[255:0]`。单元驱动仅代行上述接口角色。

| 路 | 全宽 array 命中区间（hex） | 下游 array / 两地址各 / BE / 写数据宽度 | 目标反馈数据宽度 |
| --- | --- | --- | --- |
| 0 | 00–10 | 5 / 9 / 64 / 256 | 256 |
| 1 | 11–22 | 6 / 13 / 8 / 148 | 148 |
| 2 | 23–34 | 6 / 13 / 8 / 148 | 148 |
| 3 | 35–46 | 7 / 13 / 8 / 148 | 148 |
| 4 | 47–58 | 7 / 13 / 8 / 148 | 148 |

`t−` 记录同一上升沿前已知稳定的输入和预先重建的历史，`t+` 在 NBA 和组合传播稳定后记录各接收端端口。沿间取无时钟事件的稳定点，另取下降沿后的稳定点。局部控制/载荷/回读取样是正沿事件，采样结果是保持电平。`reset` 独立高断言是异步入口事件。`mbist_ack` 是实时反馈的组合传播并受已采 req 门控。`A` 是当前 `mbist_all=1` 或当前 `mbist_req=1` 且命中候选组的采样分类。`req` 和 `ack` 在此层只观察电平。握手事件及真正的接受、完成、释放、有效、消费、取消由待确认的合同定义，关联依赖父级及目标观察。

本地向量按输入脚本的序号和相位标记，物理路号仅标识接口。集成合同就绪后由输入侧建立操作身份，关联目标接受及终态事件，返回端按同一身份对账。array、双地址及 BE 在这里按无符号位向量处理。物理阵列编号、地址单位/对齐、BE 粒度、需要的高位和重构方式均归 `CK-DOMAIN`，缺少依据的字段保持开放。局部保持比较使用已知输入历史固定答案，未知初值不进入比较。

## 基础事务 API 与最小局部单读

`async with env() as agent` 取得已登记 native DUT 的事务环境。调用 `await agent.sample_single_request(command, feedback=peers, before=t_minus, after=t_plus)` 提供完整 `Command`、按路 0–4 排列的五个 `Feedback` 和两个有来源的 `Expectation`。命令须命中 `0x00..0x58`，`req=1`、`all=0`，恰有一个读写使能置位，起始 clock 和 reset 均为低且没有待采样的 UID。校验每个字段的无符号位宽和完整五路反馈，缺字段、未知字段及本入口越域组合在发射前拒绝。需要执行合同中的端口特征探针时，继续使用显式的 `settle`、`rise`、`fall`、`reset` 相位操作。

| 阶段 | 事件、观察与完成依据 |
| --- | --- |
| 请求发射 | 唯一 command driver 驱动控制器代发的完整命令，各路 feedback driver 同步准备对端位值。`settle` 在正沿前的稳定点比较全组驱动并返回 t− 快照。 |
| 本地采样 | `rise` 为已发射的命令建立本地观察 UID，经同一个 Execution 等待首次物理正沿。在同 tick 稳定点核对时钟、复位、命令、反馈与全部下游字段，返回带 UID 的 t+ 快照。目标接受须由实际目标及父级事件依 `OPEN-HANDSHAKE-01` 对账。 |
| 响应观察 | 同一 t+ 快照比较 `U.ack` 位值和完整 256 位 `U.data`。上游结果有效与实际消费仍待 `OPEN-RESPONSE-01` 的窗口、身份及消费事件。 |
| 局部终态 | 同一 UID 在预定观察点完成输入与完整输出比较后记为 `compared`。`finish()` 或正常会话退出检查有无未结比较，时钟和驱动仅按场景请求变化。此处的 UID 和终态适用于观察计划，系统释放、取消和旧反馈隔离仍待握手、回读和复位合同。 |

最小局部向量归 `S-INGRESS-HIT`、`S-PAYLOAD-SINGLE` 和 `S-DISPATCH-EDGE` 的单次发射。沿用接受设计文档 14–19 行标出的 producer 和 peer 角色，源版本 `public-292ba8ef6 / DefaultConfig`。native fixture 在 clock 低且所有 peer 安静时做入口复位并释放，建立入口全零及旧组 0 历史。代行上游 MBIST 控制器的 driver 发 `Command(array=0x10, all=0, req=1, writeen=0, readen=1, be=0, addr=0, indata=0, addr_rd=0x24)`，五路反馈均为 `Feedback(0, 0)`。该向量符合本地端口准入。MBIST 设计负责人仍需补当前实例的 producer 发射许可和物理 array、地址及 BE 映射（`OPEN-DOMAIN-01`、`OPEN-BINDING-01`），以判定生产可达性。

固定预期取接受设计文档 129–149、165–173、185–203 行描述的局部关系，手写向量独立于 DUT 采样值及覆盖解码，关系证据等级仍为 `inferred`：

- t− 的 45 个下游命令字段和 `U.ack` 全零。入口复位没有为回读寄存器写入已知历史，首次 t− 的 `U.data` 按 `S-INIT-ISOLATE` 保持开放。
- t+ 的路 0 仅 `array=0x10, req=1, readen=1, addr_rd=0x24` 非零。路 1–4 各只有 `req=1`。上游 ack 为零，256 位回读为沿前旧组 0 的固定零反馈。全部输出同点逐字段比较。错路、漏 req 和错误沿间旁路会改变固定比较结果。
- `tests/test_env_selfcheck.py::test_single_request_api` 验证非法输入在可观察驱动前被拒绝，并复核首个合法本地采样及 UID 结清。
- `tests/test_api_single_request.py::test_sample_single_request_native` 通过真实 native fixture 和 `sample_single_request` 将上述三项场景关联到同一个最小单读节点。命令、五路反馈、沿前零向量与沿后分发均预先写定。回读预期由 `reference_model` 从 fixture 建立的旧组 0 及预置反馈计算。首个物理正沿的同 tick 稳定快照比较 45 个下游字段、ack 和完整 256 位回读，随后检查一个下降沿的保持并用 `finish()` 核对本地 UID 结清。首次沿前回读无已知历史，未将该对快照记作完整覆盖 checkpoint。

本节点只观察三项场景中的首次局部单读。命中空闲保留、写单高和跨侧载荷覆写、其余分发端点仍待对应场景执行。UID 只关联首个沿后比较及本地退出。目标接受、上游结果有效和消费、系统释放与取消继续由 `OPEN-HANDSHAKE-01`、`OPEN-RESPONSE-01` 和 `OPEN-RESET-01` 承接。

`OPEN-RESET-01` 和 `S-INIT-ISOLATE` 仍需复位/集成负责人提供生产复位序列、旧反馈处置、原生编译宏和首个消费窗口。fixture 的已知复位历史只建立本地入口前态。后续功能覆盖应按现有场景取完整、可区分的前后快照并实际比较。

## Oracle、结果域与采样策略

| 判据及适用域 | 来源与实现边界 | 判别设计 |
| --- | --- | --- |
| 正沿更新、守卫、保持与零 ack 覆写 | 接受设计 127–157、275–285、558–562 的候选行为，用手定输入签名和预排更新/保持向量。 | 将独立 req 写入、控制写入、整组载荷写入分开。用单读/单写中的另一侧变化击穿分侧采样。 |
| 分发和切片 | 接受设计 159–181、280、572–576 及端口声明。按上表的固定区间、每组端点的固定目标及明确位切片计算，无路基址减法。 | 同低位不同高位、组 0 的零 array 与非零双地址、两种越界码各自的旧单选/新广播。 |
| ack 与回读位值 | 接受设计 183–213、281–283。ack 使用反馈置高的路集合及预置 req 历史。回读使用沿前指定路的输入签名与静态宽度，禁止从沿后路倒推。 | 单高与全低或多高，宽→窄和窄→宽，广播下非目标签名不同，保持非零与采零。 |
| 复位与初始化 | 接受设计 215–229、284、445、489–491 及质量复核 27。已知激励前后的固定端口向量和事件次序供本地比较。实际编译宏、冷启动写者与后端默认值须另作举证。 | 沿间断言清入口、回读保持、稳定高取组 0、释放无采样和首个恢复沿。 |
| 生产许可、接受、返回消费、复位终态、绑定和签核 | 设 345–350、复核 47–52 仅登记缺口。须由对应负责人提供独立合同或生成证据并绑定当前快照。 | 同位值不同身份/历史和独立结果域的成对对照，分别结清对应事件及副作用。 |

有限关键空间作定向。入口四类、载荷四种使能和禁采、五组上下界、紧邻越界和位宽最大码、ack 已采 req 两值下的零/所有单高/代表多高、回读五个旧组及双向宽窄切换、复位各相位均明确列出。可用全 128 个编码补充分发端口刻画，仍保留逐码前态和越界合同边界。地址和载荷大空间用高低位独立签名，定向翻转双地址 bit 8/9、BE bit 7/8、数据 bit 147/148，另给全宽路高端位及非零双地址。补充固定种子的约束抽样时，优先交叉路宽 × 广播/单选 × 使能、旧/新组 × A、req 历史 × ack，保留种子、输入序列和逐字段比较。有限探针与抽样不建立所有序列、对端公平性、吞吐或全参数空间的结论。

结果域按本层可见的更新、保持、清零、组合高低、切片和无合格观察，以及合同层的接受、释放、消费、错误、取消与恢复。纯位值行的端到端结果归关联 OPEN。固定接口无独立 fault/ready/valid/标签端口，直接比较此类本地字段为 `na`，实际义务由父级/目标观察承接。待分类项包括其余越界生产处置、复位/时钟同刻及四态约束、重叠窗口/最大在途量/性能边界、物理精度与未定义返回有效性，由各 OPEN 和 INIT 场景承接。

## 独立输入历史驱动的局部回读模型

第 10 阶段的 `model.py::sampled_return` 落实设计规格的 `L2MB-RETURN`（正文第 201–208 行）中已有固定向量对照的局部子集。版本和 top 由启动输入 `inputs/context/assignment.md:5-10` 锁定为 `public-292ba8ef6 / DefaultConfig`、`L2Cache`。接受设计文档第 199–213 行来自 RTL 刻画，关系仍为 `inferred`。预期数值来自预先写定的输入历史及反馈向量，独立于 actual 与覆盖解码。

| 项目 | 模型及比较约定 |
| --- | --- |
| 输入身份与状态 | 先按场景发射顺序和已建立的入口状态确定沿前物理路号。fixture 在低时钟时复位入口并释放，建立旧组 0。已安排的路 1 单读在首沿更新入口，下一次回读取样的沿前组因此为 1。模型接收显式旧路号和按 0–4 排列的五个 `Feedback`，选路依据来自脚本历史。PhaseChecker 的 UID 绑定本地采样比较。 |
| 单位和粒度 | 使用无符号位向量。路 0 数据宽 256 位，路 1–4 各宽 148 位，预期在上游按完整 256 位比较。高位零扩通过已校验的无符号值表达。地址物理单位、BE 粒度和阵列映射仍由 `OPEN-DOMAIN-01` 承接。 |
| 相位与接入 | 调用方安排已知会写回读的正沿，用同一个 t− 五路反馈计算 t+ 值。现有 `test_stable_snapshot` 通过 `env/model.py::with_sampled_return` 将结果填入 `PortsExpected.data`，沿用手写的五路命令、ack 和 `Expectation` 检查点，通过 `agent.rise` 进入 PhaseChecker 同 tick 的首次稳定快照比较。下降沿保持、异步断言与释放仍使用已知历史的手写向量。 |
| 已知样本 | 阶段 9 的全零反馈用例给出固定结果 0。跨路样本第 1 个正沿同时发射组 1 命令，预期回读仍为组 0 的 `(1 << 201) \| 0xA7`。第 2 个正沿预期为组 1 的 `(1 << 147) \| 0xB9`，上游位 255:148 为零。这两个独立写定的数值继续用于核对实际采样。 |
| 可区分的错误规则 | 同一跨路前态下，“返回当前新组选路”在第 1 沿给出组 1 的值，现有 `test_wrong_return_field` 将此值作为负对照并在 UID 1 首沿拒绝。第 2 沿的 bit 147 为 1，可区分有符号扩展与零扩展，也能识别把宽路截为 148 位的规则（第 1 沿 bit 201 已置位）。阶段 11 的模型自检沿用这些固定值，并分别拒绝两个转换方向的错用新路号、四个窄路的符号扩展和残留宽路高位、以及宽路的 148 位和 255 位截断。 |
| 模型自检入口 | 根 `conftest.py::reference_model` 按用例提供无状态 `sampled_return`，无 native 或 env fixture 依赖及待清理资源。`tests/test_model_selfcheck.py` 以 `selftest` 和 `modelcheck` 标记全零、旧路号、四窄路及 bit 255 用例。固定向量和错误答案走同一个全值比较，仅用于模型方法自检。 |

模型的调用前提是已知旧路和已安排的局部采样沿。空选择、采样资格、保持、并发和复位同刻竞争无通用模型，已有局部特征向量保留各自证据等级。首次尚未建立回读历史时保留 `data=None`，比较不约束冷启动初值、内部分级或物理选路实现。生产发射许可、目标接受、数据有效及实际消费、系统释放/取消、复位隔离和冷启动继续由 `OPEN-DOMAIN-01`、`OPEN-HANDSHAKE-01`、`OPEN-RESPONSE-01`、`OPEN-RESET-01`、`OPEN-BINDING-01`、`OPEN-VERIFY-01` 及 `S-INIT-ISOLATE` 承接。

## 结构化场景与矩阵

```yaml
kind: verification
dut: l2_cache_pipeline
behavior_matrix:
  - {scenario: S-CLOCK-PHASE, outcome: 沿间及下降沿保持而正沿更新, status: planned}
  - {scenario: S-INGRESS-HIT, outcome: 命中采控制与命中空闲保持, status: planned}
  - {scenario: S-INGRESS-MISS, outcome: 越界禁采但 req 独立升高, status: planned}
  - {scenario: S-INGRESS-ALL, outcome: req 低时 all 激活控制, status: planned}
  - {scenario: S-PAYLOAD-SINGLE, outcome: 读单高及写单高整组捕获, status: planned}
  - {scenario: S-PAYLOAD-DOUBLE, outcome: 双高捕获及相邻合格覆写, status: planned}
  - {scenario: S-PAYLOAD-HOLD, outcome: 激活双低和禁采双高的两类保持, status: planned}
  - {scenario: S-NOACK-OVERWRITE, outcome: 零反馈首次与连续第二次覆写, status: planned}
  - {scenario: S-NOACK-BREAK, outcome: 不合格沿保持且打断连续计数, status: planned}
  - {scenario: S-DISPATCH-EDGE, outcome: 五组端点单选与非选字段, status: planned}
  - {scenario: S-DISPATCH-59, outcome: 0x59 独立单选保持及越界广播捕获, status: planned}
  - {scenario: S-DISPATCH-7F, outcome: 0x7f 独立单选保持及越界广播捕获, status: planned}
  - {scenario: S-DISPATCH-ALL, outcome: 命中广播的 req 两值与切片对照, status: planned}
  - {scenario: S-ACK-OR, outcome: 已采 req 两值下零 单高和多高, status: planned}
  - {scenario: S-ACK-HISTORY, outcome: 非选及广播单高与跨沿门控, status: planned}
  - {scenario: S-RETURN-OLD, outcome: 五个旧组采样与双向宽窄转换, status: planned}
  - {scenario: S-RETURN-ALL, outcome: 广播只采旧组且不要求读使能或 ack, status: planned}
  - {scenario: S-RETURN-HOLD, outcome: A 为零时有 ack 仍保持, status: planned}
  - {scenario: S-EMPTY-HOLD, outcome: 空选且禁采保持非零, status: planned}
  - {scenario: S-EMPTY-ZERO, outcome: 空选且激活采全零, status: planned}
  - {scenario: S-RESET-ASSERT, outcome: 沿间入口清零及回读保持, status: planned}
  - {scenario: S-RESET-HIGH, outcome: 稳定高时回读保持或从组 0 捕获, status: planned}
  - {scenario: S-RESET-RELEASE, outcome: 释放沿间保持及首沿恢复, status: planned}
  - {scenario: S-INIT-ISOLATE, outcome: 叶级冷启 initial 写者隔离, status: planned}
  - {scenario: S-DOMAIN-EFFECT, outcome: 合法边界及拒绝 高位精度和目标副作用, status: gap, reason: 缺生产编码与逐路物理映射及目标接受和效果观察}
  - {scenario: S-HANDSHAKE-EVENT, outcome: 等待稳定 进展 单目标及广播接受完成与释放, status: gap, reason: 对端事件及逐操作身份同 ack 电平间的合同缺失}
  - {scenario: S-HANDSHAKE-LIMIT, outcome: 最大在途量 吞吐及等待界限, status: gap, reason: 缺合法重叠容量与饱和许可 适用承诺 测量条件和集成事件}
  - {scenario: S-RESPONSE-DELIVER, outcome: 正常消费 跨组关联及有效零, status: gap, reason: 缺数据参考 有效窗口及上游消费事件}
  - {scenario: S-RESPONSE-TERMINAL, outcome: 错误 取消或重放和并发终态, status: gap, reason: 缺规则及带身份的消费或处置记录}
  - {scenario: S-RESET-PROTOCOL, outcome: 合法冷启 在途复位 旧反馈隔离与首结果, status: gap, reason: 缺复位期许可 旧身份终态及首消费观察}
  - {scenario: S-BINDING-PROOF, outcome: 当前实例生成和父子绑定, status: gap, reason: 缺原始生成闭包回执和当前逐路连线证据}
  - {scenario: S-BINDING-VARIANTS, outcome: 其他配置与历史父实例整机验证, status: out-of-domain, reason: 本轮派工只授权固定快照 当期以外的变体由各配置集成负责人另立基线}
  - {scenario: S-VERIFY-EVIDENCE, outcome: 独立判据与当前真实比较及覆盖签核, status: gap, reason: 缺独立合同与本基线实际运行工件 保留当前静态证据范围}
scenarios:
  - id: S-CLOCK-PHASE
    requirement: L2MB-CLOCK
    checkpoint: CK-INPUT-KNOWN
    status: active
    stimulus: reset=0，时钟源先给正沿，上游控制器和目标在已知命令、非零载荷及回读历史建立后，分别在沿间改变 U.ctrl、U.pay、D_i.outdata。时钟源先给下降沿再给合格正沿。
    expected: 沿间和下降沿后 D.ctrl/pay 与 U.data 仍为旧签名。正沿后为预排新命令、载荷和该沿旧组选中的新反馈，能区分组合旁路及错沿。
    oracle: 接受设计 277、304、329 与预置端口历史。局部时序特征，系统建立保持窗待确认。
    completion: 目标侧和上游侧分别在沿间、下降沿后及 t−/t+ 取稳定快照，完成各组字段的保持与更新比较。未知历史不计。
  - id: S-INGRESS-HIT
    requirement: L2MB-INGRESS
    checkpoint: CK-INGRESS
    status: active
    stimulus: reset=0 且已建立不同组控制历史。上游以 mbist_all=0、命中 array 和 req=1 驱动合格正沿，再以另一命中组和 req=0 驱动下一正沿，两次使能签名不同。
    expected: 首沿捕获控制且五路 req=1，次沿各 req=0 而其余控制仍为首沿历史的分发。无条件采控制会在次沿切换组或使能。
    oracle: 接受设计 127–141、278 与手定两沿控制向量，适用局部位值。
    completion: 目标侧在 t+ 比较两沿各 25 个 D.ctrl 字段，并以沿间稳定点检查当前控制无旁路。接受和释放归 CK-HANDSHAKE。
  - id: S-INGRESS-MISS
    requirement: L2MB-INGRESS
    checkpoint: CK-INGRESS
    status: active
    stimulus: reset=0。上游先建立单选控制且经不合格沿将已采 req 降为零，再在 all=0 时驱动越界 0x59、req=1 及不同当前使能，到下一正沿。越界仅探针。
    expected: 各路 req 在 t+ 独立升至 1，其余控制延续旧单选。把 req 与控制共用采样守卫会保持 req=0，误采越界会破坏旧单选。
    oracle: 接受设计 278 与输入序列固定快照，生产越界处置待 CK-DOMAIN。
    completion: 目标侧逐沿比较 D.ctrl 和沿间保持点，记录 req 与其余控制的分离。
  - id: S-INGRESS-ALL
    requirement: L2MB-INGRESS
    checkpoint: CK-INGRESS
    status: active
    stimulus: reset=0，已知单选历史下，上游给 mbist_array=0x59、mbist_all=1、mbist_req=0 和与旧历史不同的使能，稳定至正沿。仅探针。
    expected: t+ 五路出现广播控制且 req 全低。强制 req 或命中作为广播资格会留下旧控制。
    oracle: 接受设计 127–141、278 与预定新旧控制签名，物理广播许可待合同。
    completion: 目标侧比齐 t+ 的 25 个 D.ctrl 字段，及其沿间稳定保持。广播接受待 CK-HANDSHAKE。
  - id: S-PAYLOAD-SINGLE
    requirement: L2MB-PAYLOAD
    checkpoint: CK-PAYLOAD
    status: active
    stimulus: reset=0，已知组 0 载荷历史。上游以同一命中组和 req=1 驱动相邻正沿，分别给 readen/writeen=1/0 及 0/1。每沿 U.pay 的四字段各自更换可见位且双地址不同。
    expected: 每沿四项一起更新，读单高时写地址、BE、写数据也变，写单高时读地址也变。只按相应使能更新会留下对侧旧值。
    oracle: 接受设计 143–157、279 的整组候选关系与预置四字段签名，地址语义及目标消费另待合同。
    completion: 目标侧 t+ 比较五路 D.pay 和地址门控所需 D.ctrl，选中组的双地址均须实际可见，比较后取沿间保持点。
  - id: S-PAYLOAD-DOUBLE
    requirement: L2MB-PAYLOAD
    checkpoint: CK-PAYLOAD
    status: active
    stimulus: reset=0，已知单高捕获后，上游连续合格沿改为两使能均高并改变 U.pay，再用不同载荷及单高捕获作对照。双高为端口探针。
    expected: 双高沿与随后合格沿分别显示各自完整载荷签名。异或资格会漏掉双高，冻结会漏掉相邻新值。
    oracle: 接受设计 279、292 与预置相邻向量，生产双高许可待 CK-DOMAIN。
    completion: 目标侧 t+ 逐沿比较五路可见 D.pay 与门控，字段值相同的向量不得作为该字段覆写对照。
  - id: S-PAYLOAD-HOLD
    requirement: L2MB-PAYLOAD
    checkpoint: CK-PAYLOAD
    status: active
    stimulus: reset=0，先建立组 0 选中及非零载荷。上游在组内更换 array 但使能双低且 A=1，后一沿用 all=0、req=1、array=0x59 且使能双高令 A=0。两沿各换 U.pay，仅为保持特征对照。
    expected: 首沿控制更新，次沿控制保持，两沿均继续显示基线载荷。只用 A 或只用使能会在其中一沿误捕获。
    oracle: 接受设计 143–157、279、560 与已知基线输入。保持同路选中使双地址可见。
    completion: 目标侧 t+ 比较两沿 D.ctrl/pay，核对可见双地址与 BE/写数据均保持，掩码零只用于输出比较。
  - id: S-NOACK-OVERWRITE
    requirement: L2MB-NOACK
    checkpoint: CK-NOACK
    status: active
    stimulus: reset=0，上游先以组 0 单选和 req=1 建前态。保持 req=1 且五个目标在完整窗口一律驱动 D_i.ack=0，上游用相邻合格沿改到组 1 再组 2，给不同控制及各字段可见变化的载荷。
    expected: U.ack 连续低，首次与连续第二次 t+ 各显示自己的新控制与载荷。等待 ack 冻结或只更新一类会留下旧签名。
    oracle: 接受设计 285、298、558–562 和预置向量。零反馈覆写为端口探针，协议准入及逐操作结果另待合同。
    completion: 沿间和每沿记录反馈及 U.ack，目标在两个 t+ 分别比较全部 D.ctrl/pay 后才各计一项观察，窗口被 reset、req 或 ack 破坏时须重建。
  - id: S-NOACK-BREAK
    requirement: L2MB-NOACK
    checkpoint: CK-NOACK
    status: active
    stimulus: 在首次无 ack 合格覆写后，上游保持 req=1，用 all=0、array=0x59 和不同控制及载荷插入 A=0 正沿，再用新命中合格沿。reset=0 且目标 ack 持续全低。
    expected: 插入沿控制和载荷保持，不计覆写。下一合格沿更新两类字段且重新起算，按经过沿数或接续计数会误报连续第二次。
    oracle: 接受设计 298、560 和输入历史，适用局部观察计数。
    completion: 目标侧比较三个 t+ 的 D.ctrl/pay，上游侧持续观察 U.ack。保持点及重起点单独记录，无系统超时或取消判定。
  - id: S-DISPATCH-EDGE
    requirement: L2MB-DISPATCH
    checkpoint: CK-DISPATCH
    status: active
    stimulus: reset=0，上游用 all=0、req=1、单使能沿，驱动 00/10、11/22、23/34、35/46、47/58（hex）及不同高低位签名的 U.pay。同条件另送低六位相同的 0x11/0x51。
    expected: 固定端点各单选预定路，选中字段按上表取低位。非选 array、双地址、双使能为零，all 全低，req/BE/indata 五路可见。0x00 以使能及非零双地址区分非选零。0x11/0x51 分别选路 1/4，先截成六位再解码会把两者都选到路 1。
    oracle: 接受设计 159–181、280、572 与固定端点到路向量和声明位宽，无物理目标或基址推断。
    completion: 每端点取 t− 输入、目标侧 t+ 及沿间稳定点，逐路比较全 45 字段，包括非选路 req、BE、indata。边界交换、错减基址或错误门控会改可见字段。
  - id: S-DISPATCH-59
    requirement: L2MB-DISPATCH
    checkpoint: CK-DISPATCH
    status: active
    stimulus: reset=0，上游独立从命中 0x10、all=0、req=1、写单高和签名 P 建组 0 单选。驱动 0x59、all=0、req=0 及区别于 P 的控制/载荷后给正沿。再驱动同码 all=1、req=0、读单高和新高低位签名 Q，给广播捕获正沿。越界为探针。
    expected: 首个越界沿五路 req 降为 0，旧单选控制和 P 的可见位保持。广播沿五路 all=1、req=0、读使能高，按各路宽度显示 0x59 与 Q，双地址在各路可见。误采保持沿、丢 req 独立更新、命中才准广播均有不同输出。
    oracle: 接受设计 280、573 及固定组 0 和广播向量，用输入 P/Q 及位宽表分别展开九字段。
    completion: 目标侧分别在单选种入、越界保持、广播捕获的 t+ 和各自沿间稳定点核对五路各九字段，共 45 字段每点。只有局部字段完成，生产许可及实际接受待合同。
  - id: S-DISPATCH-7F
    requirement: L2MB-DISPATCH
    checkpoint: CK-DISPATCH
    status: active
    stimulus: reset=0，执行 0x7f 前重新用上游 0x47、all=0、req=1、读单高和区别于前例的签名 R 建组 4 单选。驱动 0x7f、all=0、req=0 和新载荷至正沿，再用同码 all=1、req=1、写单高及新高低位签名 S 正沿捕获。越界为探针。
    expected: 首个越界沿五路 req 降为 0，组 4 旧控制与 R 保持。广播沿全路 all=1、req=1、写使能高，分别按宽度显示 0x7f 与 S，非广播旧组或越界被一律拒绝均可区分。
    oracle: 接受设计 280、573 与固定组 4 和广播向量，用输入 R/S 及位宽表分别展开九字段。
    completion: 目标侧分别比较重建单选、越界保持、广播捕获三个 t+ 和沿间稳定点的全 45 字段。基础历史按本场景重新播种，实际目标操作待合同。
  - id: S-DISPATCH-ALL
    requirement: L2MB-DISPATCH
    checkpoint: CK-DISPATCH
    status: active
    stimulus: reset=0 且已知单选历史。上游使用命中 array 与 all=1 依次给 req=0/1 和至少一个使能高。成对只改变双地址、BE 和数据的截断位，另用相同低位而高位不同的 array 如 0x11/0x51 广播作探针。
    expected: 两种 req 均分发五路，req 独立复制。路 0 双地址高位变化消失但其他路可见，BE/indata 高位变化仅路 0 可见，array 各按声明切片。错误使用低位统一解码或把广播绑到 req 会被相邻单选边界或广播对照发现。
    oracle: 接受设计 159–181、293、574 与固定签名和逐路低位切片，适用可见精度。
    completion: 目标侧于每个 t+ 及沿间稳定点比齐 45 字段。实际广播接受、掩码语义和高位重构由合同承接。
  - id: S-ACK-OR
    requirement: L2MB-ACK
    checkpoint: CK-ACK
    status: active
    stimulus: reset=0，先由上游和时钟源分别建立已采 req=0 和 1 两种历史。每种历史下五个目标沿间依次驱动 D_i.ack 全低、每路单高、多高、全高并回到全低。
    expected: 已采 req=0 时 U.ack 始终低。已采 req=1 时非空置高集合令 U.ack 高且集合归空即下降。只接一路、与归约、异或归约或锁存都可区分。
    oracle: 接受设计 183–197、281、294 和预置反馈集合与 req 历史，适用组合电平。
    completion: 上游侧在每次反馈变化后的沿间稳定点核对 U.ack，目标侧对取五路 req。各反馈许可及接受归 CK-HANDSHAKE。
  - id: S-ACK-HISTORY
    requirement: L2MB-ACK
    checkpoint: CK-ACK
    status: active
    stimulus: reset=0，组 0 单选且已采 req=1。未选目标 4 单高并跨沿维持。上游沿间先改当前 req/all 和 A 而不采样，再捕获 req=1 的广播，随后采 req=0。两使能双低及 A=0 也在对应历史下试验。仅做组合路径探针。
    expected: 单选未选目标单高和广播单高均令 U.ack 高。当前 req 改低但未采时保持高，采低后即低。A、使能和已采选择不参与门控。
    oracle: 接受设计 281、586–588 和已排沿前反馈集合/req 历史，适用本地电平，不承载确认身份。
    completion: 上游在沿间和 t+ 比较 U.ack 的升降及持续电平，目标侧同时取 D.ctrl 和 D.ack，逐相位区别组合与采样门控。
  - id: S-RETURN-OLD
    requirement: L2MB-RETURN
    checkpoint: CK-RETURN
    status: active
    stimulus: reset=0，上游用命中单选建立五组各自的旧 array 历史，并定向在相邻合格沿 0→1 和 1→0。目标在 t− 给五个互异的非零 D_i.outdata，路 0 高 108 位非零，窄路 bit147=1。t+ 后沿间换反馈签名。
    expected: t+ 目标侧显示新命令所在路，上游 U.data 取该沿旧组的 t− 数据。路 0 保持全宽，窄路高 108 位全零。沿间无反馈旁路。取新组、留存高位或符号扩展均有差异。
    oracle: 接受设计 199–213、282、295 与预定旧组序列及注入签名，完整 256 位预期由静态宽度拼接。
    completion: 对五个旧组及两个转换分别在 t−/t+ 核对命令路和 U.data，在沿间核对保持。结果有效、身份与上游消费待 CK-RESPONSE。
  - id: S-RETURN-ALL
    requirement: L2MB-RETURN
    checkpoint: CK-RETURN
    status: active
    stimulus: reset=0，上游先以命中组 2、all=1 建广播历史。下一正沿 A=1、readen=0，五目标 ack 全低，各目标 t− 给互异且非重叠的签名位。新 array 选不同组。
    expected: U.data 仅为旧组 2 签名的零扩，即使 readen=0 且 ack 全低仍更新。广播 OR、按当前选择或受 readen/ack 阻挡都会异于预期。
    oracle: 接受设计 199–213、282、295 及预先指定的单路返回向量。广播返回语义待合同。
    completion: 上游 t+ 比较 256 位及目标侧新分发，t− 同取 D.data、D.ack、U.ack 和历史，局部更新不登记消费。
  - id: S-RETURN-HOLD
    requirement: L2MB-RETURN
    checkpoint: CK-RETURN
    status: active
    stimulus: reset=0，上游先采 req=1 并建立不同于当前反馈的非零回读历史。目标保持一位 ack 高使沿前 U.ack=1，并改变 D_i.outdata；上游驱动命中 array、req=0、all=0 至下一正沿令 A=0。
    expected: U.data 保持已知非零历史，即使 t− U.ack 高。若用 ack 触发回读会得到新签名。t+ ack 可因 req 采低而降为零。
    oracle: 接受设计 199–213、282 与先前送入的固定签名，适用禁采保持。
    completion: 上游记录并核对沿前 ack 与沿后 256 位保持，目标反馈沿间再变时重复检查无旁路。
  - id: S-EMPTY-HOLD
    requirement: L2MB-EMPTY
    checkpoint: CK-EMPTY
    status: active
    stimulus: reset=0，五路 ack 全低、D_i.outdata 非零且互异。上游从已知命中组出发，用 all=1 捕获越界 0x59，在同沿由旧组选路种入非零值。下个 t− 保持已采空选，上游使当前 all=0、req=0，A=0。越界广播为探针。
    expected: 播种沿 U.data 仍为旧组非零，下一正沿空选且禁采仍保持非零。已采 all 的分发可见，独立于空组选路。提前用新 array 或空选就清零均可区分。
    oracle: 接受设计 199–213、283、296 与输入脚本中预定旧组选路、非零签名及两沿分类。
    completion: 上游分别比播种及保持的 U.data 全宽。目标侧同期比 D.ctrl.all，保持比较完成才记录该观察。
  - id: S-EMPTY-ZERO
    requirement: L2MB-EMPTY
    checkpoint: CK-EMPTY
    status: active
    stimulus: 独立重建命中历史和 all=1 越界采样，令 t+ U.data 先为旧组的非零签名。五目标 ack 持续低，反馈全非零。上游在下一 t− 用命中单选和 req=1 令 A=1，此时旧选择为空。
    expected: t+ U.data 全 256 位零，当前合格命令仍可分发。无条件保持、选择当前组或取广播反馈均会返回非零。零只描述回读位值。
    oracle: 接受设计 199–213、283、296 的空选择候选关系及旧组和当前组固定向量。
    completion: 上游比清零之前的已知非零和激活后的全零，目标在 t+ 核对合格分发。错误与有效零的协议区分归 CK-RESPONSE。
  - id: S-RESET-ASSERT
    requirement: L2MB-RESET
    checkpoint: CK-RESET
    status: active
    stimulus: 上游和目标先建立非零 D.ctrl/pay、U.data，采 req=1 后使一个 D_i.ack 高且保持。在时钟无事件的间隙，复位源独立拉高 reset，保持当前上游及目标输入。
    expected: 所有 45 个输出及 U.ack 变零，U.data 保持非零。同步独有清零会延后到时钟沿，错误回读 reset 会丢非零。
    oracle: 接受设计 215–229、284 与预先建立的固定历史，系统在途处置待合同。
    completion: 目标与上游接收端在断言前后沿间稳定点分别比齐字段与两路反馈输出，记录正沿尚未到来。
  - id: S-RESET-HIGH
    requirement: L2MB-RESET
    checkpoint: CK-RESET
    status: active
    stimulus: reset 稳定高且入口已清，回读已有已知非零历史。时钟源给两正沿，上游先送 A=0，后送不同于组 0 的命中组及 req=1、A=1；目标 0 给能区分旧值及新命令组的签名。复位期活跃仅为探针。
    expected: 五路命令载荷及 U.ack 两沿始终全零。U.data 首沿保持、次沿采组 0。回读被复位锁死或跟当前命令组都会异于第二个预期。
    oracle: 接受设计 215–229、284 与清入口后旧组选路为组 0 的固定向量，适用独立断言已稳定的情况。
    completion: 分别在 t−/t+ 比较 45 个下游字段与 U.ack/data，记录两个回读结果以及入口清零优先。不对时钟与复位同刻给结论。
  - id: S-RESET-RELEASE
    requirement: L2MB-RESET
    checkpoint: CK-RESET
    status: active
    stimulus: 入口已清且有可比回读历史时，复位源沿间释放 reset。上游先摆好非零合格组 1 命令及载荷，目标为组 0/1 提供可区分反馈且一位 ack 残高，时钟源随后给首个正沿。再用反馈全低的同样历史作对照。
    expected: 释放沿间本身无更新。首沿入口采新命令及载荷、U.data 取沿前组 0，残高 ack 在 req 采高后可见。释放触发采样或把回读取为新组会产生不同快照。
    oracle: 接受设计 215–229 与预排事件、组 0 和组 1 签名，仅适用端口特征。
    completion: 目标侧和上游侧比较释放前后及首沿 t−/t+ 的 D.ctrl/pay、U.ack/data。旧响应是否允许可见、首个实际消费和取消归 CK-RESET-PROTOCOL。
  - id: S-INIT-ISOLATE
    requirement: L2MB-INIT
    checkpoint: CK-INIT
    status: active
    stimulus: tests/test_mbist_startup.py::test_leaf_startup 的 high-first、low-first、low-then-async 分别新建同构建同 seed 的 DUT。仅此叶级试验启用 Verilator 随机后端初值，时钟和所有同伴保持低。低后异步组在首稳定窗之后单独拉高 reset。
    expected: 高启动及低后异步复位均清九个入口寄存器，四十五个下游命令字段和上游 ack 为零。低启动对照须有可区分的非零后端状态，带全低反馈的 ack 为零。回读未建立已知历史，保留未知。
    oracle: CK-INIT 为 inferred。接受设计 445、489–491、复核 27 和原始 RTL 231–288 给出条件化候选。生产复位、旧反馈处置、首消费窗口及独立验收继续由 OPEN-RESET-01 和 OPEN-VERIFY-01 承接。
    completion: 现有稳定监视器同次采九个入口寄存器、clock/reset、D.ctrl/pay、U.ack。签名逐节点 DAT 区分初始写者 273–282、异步写者 195–204 及低启动默认值，三个窗口均无时钟正沿。
  - id: S-DOMAIN-EFFECT
    requirement: OPEN-DOMAIN-01
    checkpoint: CK-DOMAIN
    status: deferred
    reason: 上游和目标负责人需给生产编码 物理路由 地址对齐与 BE 粒度 双使能及非法处置。父级需补目标事件和高位精度证据。
    stimulus: 合同就绪后，由真实上游在许可边界送 U.ctrl/pay，作禁发/拒绝、同低位不同高位、单选/广播对照。禁止的输入按合同验证生产者阻止或目标拒绝。
    expected: 按独立映射仅许可目标接受并产生匹配的阵列/地址/BE 作用。若高位有义务，应能追到保留或重构。掩码后的零只能判断端口值。
    oracle: 设 345 与复核 47 登记缺口。预期待逐路独立接口和地址/掩码映射及有效/禁止样例，适用当前绑定。
    completion: 上游发射点及 t+ 记录全宽及 D.ctrl/pay，目标在合同接受和作用点逐身份比较请求与效果，排除非目标执行和误截断。
  - id: S-HANDSHAKE-EVENT
    requirement: OPEN-HANDSHAKE-01
    checkpoint: CK-HANDSHAKE
    status: deferred
    reason: 上游、五路目标及父级须给版本锁定的发射、等待稳定、接受、撤回、完成和释放事件，以及允许应答的目标集合。
    stimulus: 合同许可后，以相同或不同身份安排上游 req 和 U.ctrl/pay 的等待与进展、合法撤回、单选及广播。目标驱动 D_i.ack 和带身份的真实接受/完成事件，对照相同 U.ack 电平但广播部分与全部目标终态不同。
    expected: 仅合同定义的接受建立在途义务，每个合法目标按身份完成且资源按合同释放。等待中检查合同规定的稳定字段，拒绝错路接受、过早释放及额外操作。
    oracle: 设 28–29、94、346 及复核 48 登记缺口。需独立上下游周期合同与父级事件关联。局部正沿及 ack 电平缺少操作身份与终态语义。
    completion: 在 t−/t+ 与沿间取 U.ctrl/U.ack、D.ctrl/D.ack。接收端在合同事件相位逐操作及逐目标对账已接受、应完成/合法撤回、实际完成和释放，核对零额外操作。返回有效和消费交给 CK-RESPONSE。
  - id: S-HANDSHAKE-LIMIT
    requirement: OPEN-HANDSHAKE-01
    checkpoint: CK-HANDSHAKE
    status: deferred
    reason: 缺最大在途量、等待和吞吐合同。集成负责人须给重叠和饱和许可、限值或保证、事件和测量条件，以及逐身份可观察性。
    stimulus: 确认合法重叠、背压、目标响应、资源状态后，由控制器和五目标从空闲逐步建立容量边界历史，再试合同允许的边界进展或拒绝。按合同给定时钟、负载、广播/单选、窗口及等待条件组织吞吐样本。
    expected: 用合同的接受和终态事件重建逐操作在途集合及峰值。按约定起止事件与窗口检查等待上界及单位时间内的吞吐承诺，若适用。对照持续 ack 高而无新接受、复用路号但身份不同、广播多目标却仅一个上游操作。
    oracle: 设 28–29、94、346 与复核 48 说明观测缺口。需独立合同给计量粒度、起止事件、时间单位、竞争/公平条件及对端事件。单份历史或有限测试观察窗无法提供上界。
    completion: 在合同相位采真实接受、各目标终态和资源释放，结合对应沿间及 t−/t+ 端口快照。按身份结清所有接受操作，排除重复、遗漏和额外操作。若合同的测量终点依赖返回消费，引用 CK-RESPONSE 的实际消费证据，分别保留两项结清义务。
  - id: S-RESPONSE-DELIVER
    requirement: OPEN-RESPONSE-01
    checkpoint: CK-RESPONSE
    status: deferred
    reason: 目标和上游负责人需给独立数据、高位精度、有效窗、关联和实际消费证据，父级需提供身份追踪。
    stimulus: 合同许可后上游发相邻跨组的已接受操作，目标给互异非零及真零结果的合法反馈。与允许出现的无有效结果位型相同的零对照，空选探针仅作本地位型对照。
    expected: 上游消费正确身份的完整结果，每项只消费合同允许次数。真零若有效应可消费，无效同形零及旧组值不得误消费。
    oracle: 设 347、复核 49 登记缺口。用独立数据参考加有效和消费合同，以输入侧身份关联目标。
    completion: t−/t+ 同取 D.data/D.ack、U.data/U.ack 与分发历史，目标反馈有效点和上游实际消费点逐身份比数据与时序且排除重复、误配，测量消费延迟以合同定义的事件为准。
  - id: S-RESPONSE-TERMINAL
    requirement: OPEN-RESPONSE-01
    checkpoint: CK-RESPONSE
    status: deferred
    reason: 上游、目标与父级需给错误、取消、重放、并发许可与终态观察。现有反馈无标签、消费回执或错误码。
    stimulus: 若合同支持，在同一类已接受的合法上游命令下由目标或父级按许可分别形成正常、错误、取消或重放历史，含有区分签名的相邻跨组或重叠控制。
    expected: 各身份按合同走其允许终态及交付次数，重放须按合同建立新尝试关联。区分把零当错误、已取消仍交付及旧尝试重复消费。
    oracle: 设 347、复核 49 仅定位缺口，须独立响应及并发合同确定实际结果域和事件时序。
    completion: 同取本地反馈/回读相位快照，以及目标与上游消费端的合同事件。逐身份对账所需交付、错误、取消及重放，无不允许的消费或额外副作用。
  - id: S-RESET-PROTOCOL
    requirement: OPEN-RESET-01
    checkpoint: CK-RESET-PROTOCOL
    status: deferred
    reason: 时钟/复位源和集成负责人需提供生产复位序列、旧反馈隔离、旧身份终态和首个有效消费位置。
    stimulus: 合同确定后比较合法冷启动、已接受在途操作发生复位及同历史无复位。源按允许相位操作 clock/reset，目标和上游按允许条件驱动 D.ack/data 和 U.ctrl/pay。释放后发可区分的新身份。
    expected: 依法定复位合同判断旧操作完成或取消、旧反馈隔离及首个新结果。运用无复位对照拒绝只认入口零或给旧数据贴新身份的实现。
    oracle: 设 348 和复核 50 登记缺口，需独立复位与接口合同及实际绑定。
    completion: 于合同断言、释放及终态相位取本地快照和目标/父级实际事件，对账所有旧身份与新身份，首个有效的真实消费联合 CK-RESPONSE 核对，并查不允许的阵列副作用。
  - id: S-BINDING-PROOF
    requirement: OPEN-BINDING-01
    checkpoint: CK-BINDING
    status: deferred
    reason: 集成负责人需给指定 commit 和配置的原始生成闭包、实际宏及当前父子连线表。当前资料只锁定快照。
    stimulus: 动态归因前，按派工 commit 292ba8ef6aa8095595a480d08030cbfbd1947259 与 DefaultConfig 对照当前闭包、顶层、时钟/复位、上游控制器和五目标连接。使用历史路径及捕获 Generic 标签作负对照。
    expected: 原始生成回执与当前 RTL SHA、顶层和 68 端口逐项对应，当前实例及逐路身份可复原。旧路径、错误配置或对调任何两路应被识别。
    oracle: inputs/context/baseline.json、assignment.md 和 provenance 仅锁定派工与本地快照。需独立生成回执及集成连线原件补齐。
    completion: 静态准入核对生成指纹、配置、全部端口、五路父子与复位连线并可追到原件，无时钟采样。实际事务义务归相应协议点。
  - id: S-BINDING-VARIANTS
    requirement: OPEN-BINDING-01
    checkpoint: CK-BINDING
    status: out-of-domain
    reason: 派工只授权固定快照及单位切点。其他配置、旧版本和原有父级整机验证由各配置集成负责人另行锁定输入与范围。
    stimulus: 将其他生成参数或历史父实例与当前派工和闭包做静态范围对照。
    expected: 异配置及旧版本不继承当前结论，并保持当前父级绑定缺口。
    oracle: inputs/context/assignment.md、baseline.json 及设计规格的固定版本说明。
    completion: 在静态准入时登记出域依据与承接方，不给变体发放运行或覆盖信用。
  - id: S-VERIFY-EVIDENCE
    requirement: OPEN-VERIFY-01
    checkpoint: CK-VERIFY
    status: deferred
    reason: 设计和接口负责人需提供版本锁定的独立 oracle。验证负责人需获得可观察事件并完成本基线真实构建、比较和覆盖。
    stimulus: 取得独立合同后，由上游、目标和复位源按各点合法历史驱动真实端口。为每项关键判据配一个可区分的错误预期或错误模型对照。
    expected: 真实结果逐字段接受独立判定，代表性错路、错沿、错宽、错身份和误终态能被对应比较发现。逐操作终态与禁止副作用均须有实际观察。
    oracle: inputs/context/assignment.md 与复核 52、56–95 支持证据要求。实际功能 expected 待适用当前切点且非 RTL 同源的合同。
    completion: 绑定当前 RTL、真实构建、实际种子、精确 nodeid、同轮签名回执和覆盖。核对功能点的比较与完成义务，真实失败留存归因，按原覆盖目标审查残余。
```

## 覆盖追溯及后续执行

| 原功能家族 | 计划记录条件和场景 |
| --- | --- |
| `COV-INGRESS` | `S-CLOCK-PHASE` 和 `S-INGRESS-*`。单选捕获、命中禁采、越界 req 更新、all 独立激活均逐沿比较，沿间取保持快照。 |
| `COV-PAYLOAD` | `S-PAYLOAD-*`。四种使能及 A=0 双高，含相邻合格沿，四字段签名及可见位实际比较。 |
| `COV-DISPATCH` | `S-DISPATCH-*`。五组端点、两码各自保持及广播捕获、广播 req 两值、高位切片与完整 45 字段。 |
| `COV-ACK` | `S-ACK-*`。req 两值、零/五种单高/多高、广播与非选、反馈升降和当前与已采 req 对照。 |
| `COV-RETURN` | `S-RETURN-*`。五组旧选择、宽窄双向、广播、无读使能采样与沿前 ack 高的保持。 |
| `COV-EMPTY` | `S-EMPTY-*`。沿前空选择、有已知非零历史及零反馈，再分别完成保持和采零比较后计两箱。 |
| `COV-RESET` | `S-RESET-ASSERT/HIGH/RELEASE`。异步断言、稳定高 A 两值、释放无沿及首沿恢复分别可比。 |
| `COV-NOACK` | `S-NOACK-*`。零反馈同一合格窗口内首次和连续第二次覆写，控制载荷均匹配后记录。另比不合格沿断开。 |

后续用 `@pytest.mark.scenario` 对账 active 场景和真实节点，覆盖/测试自检同步对账七组、requirements/CK、场景与矩阵结果、COV 分箱和关键交叉。测试按端口相位记录逐项比较，保留 reached、checked、独立依据及结清四类证据。缺外部合同的场景待资料登记后按对应阶段接通。定向用例的有限观察窗口只约束检查执行。真实硬件失败、设施错误、不确定、跳过、未跑和不可观察各按证据记账，真失败保留并归因。

延续功能覆盖 **100%**（全部适用计划 bin 及关键交叉）和签名全量原生目标 **行 ≥99%、分支 ≥99%、翻转 ≥90%**。runtime 的 60/99/90 分开报告。按 build/source 审阅原始与有效覆盖以及零点，缺采集指标为 `not_collected`。未关闭的必验缺口持续阻塞硬件签核。后续执行报告可如实交付 FAIL 或 INCOMPLETE。


## 2026-11-16 骨架记录（历史）

# L2Cache — Verification spec

状态：草稿，尚未实现验证。

## 范围与假设

TODO

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|

## 完成条件与缺口

TODO
## 接入状态（2026-11-16）

`mbist/l2_cache_pipeline` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
