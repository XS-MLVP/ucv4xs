# L2Cache 设计合同

## 当前接入（2026-12-06）

本 DUT 为 `mbist/l2_cache_pipeline`，top `L2Cache`，采用 `public-292ba8ef6 / DefaultConfig`。UCAgent task64 的工作流交付已由 Master 接受；这不等于生产协议或系统签核完成。当前仓库实现位于 `testbenches/l2_cache_pipeline/`，六职责分离，环境 fixture 由工程唯一 conftest 注册，原生包通过受管 `ucv build/run` 接入。

来源、原签名 run、源码和构建哈希、迁移差异及仓库回归见 [来源与验收索引](../../../manifest/l2-cache-pipeline-ucagent-v2.json)。原任务正文中的 `inputs/`、`ut_project/`、`tests/` 和阶段性“未执行”描述保留其任务路径及时间含义；仓库当前测试路径为 `testbenches/l2_cache_pipeline/tests/`，`env/transactions.py`、`env/checker.py` 分别迁移到职责根 `transactions.py`、`checker.py`，`env/model.py` 的辅助函数归入 `model.py`。不把旧签名重签为仓库新运行。

要求、功能点、场景和覆盖 ID 沿用下面的接受正文；`inferred` 仍为局部端口关系，六项生产/系统 OPEN 仍待独立合同及集成证据。首评估高 reset 的对照只证明指定启动条件下的叶级行为。报告中的 PASS 仅适用于已选节点；最终硬件/系统验收还须逐项关闭这些 OPEN。

## UCAgent 接受正文


# l2_cache_pipeline 设计规格

## 版本、输入与工程入口

**本轮切点：** `dut:mbist/l2_cache_pipeline` → Toffee DUT `l2_cache_pipeline` → RTL top `L2Cache`，模块 ID `M-9f6e1f00cf8c`。派工基线为 **`public-292ba8ef6 / DefaultConfig`**，XiangShan commit `292ba8ef6aa8095595a480d08030cbfbd1947259`，见 `INPUT-PROVENANCE.json`、`inputs/context/assignment.md:5-10` 与 `inputs/context/baseline.json:2-10`。这标识被交付的快照，不证明已从仓库重新生成。`ucv.json` 登记导出名 `L2CacheDut`，本轮原生导出尚未生成或实测。RTL2Spec 的 `Generic` 是捕获工具标签；接受设计文档附录 C “派工 Generic” 与派工原件不一致，不作为本轮参数依据。

| 分类 | 证据与适用范围 |
| --- | --- |
| 拟供本轮编译的原始 RTL | 直接读取 `inputs/rtl/L2Cache.sv` 得 SHA-256 `b8e44697e5446755b607f019e3f4a5ea2a178a5d4ce3e13aa2f7f9db5655b237`，与 `INPUT-PROVENANCE.json:8-10` 一致。CIRCT firtool 1.149.0 产物；单一 `module L2Cache`，无 SV 参数声明、子实例或 `` `include `` 依赖，端口宽度及路数已固化。`baseline.json` 的闭包文件数为 1；其外部 `source.json` 原件未随输入提供。 |
| 当前已登记的编译入口及选项 | `.ucagent/runtime_config.json:23-35` 的原生配方以 `inputs/rtl/L2Cache.sv` 为唯一源码，`top=L2Cache`、`filelist=[]`、`include_dirs=[]`、`rtl_defines=[]`、`timing=false`、`jobs=2`、`build_timeout=1800` 秒，无参数覆盖。运行配置登记 `ut_run_seed=1` 与 `ut_timeout=1800` 秒。构建留待授权阶段，种子传入原生实例留待执行阶段核验。 |
| RTL2Spec 证据副本 | `inputs/rtl2spec/evidence/L2Cache.sv` 单独读取所得 SHA-256 与上面原始 RTL 相同，但此路径是捕获证据。`L2Cache.preprocessed.sv` 的 SHA-256 是 `4874517b3c635c4f97079914b158fe5f35653db5d41e2dd44bcd1e2f59077c67`；`evidence/source_map.json` 将预处理行映射回捕获前路径，`ports.csv`、`ports.md` 是声明核对表，均非编译输入。`evidence/manifest.json:3-27` 的 `include_dirs=["."]`、空宏/参数是 RTL2Spec 视图，不替代 UT 配方。 |
| 已接受文档（非硬件验收） | `INPUT-PROVENANCE.md` 将接受范围限定为文档。`inputs/rtl2spec/validation.json` 的签名字段与 provenance 记录一致，列明 `semantic_proof/simulation/formal=Unrun`；`L2Cache_design_document_zh.md`、`L2Cache_document_quality_review.md` 与 `semantic_review.json` 提供边界、候选行为、源码复核和计划，不是独立功能规范、构建回执或动态结果。 |
| 历史定位与状态 | `inputs/context/current_design_spec.md:20-30` 与工作区根 `workspace.json:17-34` 的 `public-e716c7658`、`CoupledL2.mbistPl`、`XSTop.core_with_l2.l2top.inner_l2cache.mbistPl`、`MbistPipeline.scala:164` 为历史线索。旧单核、CHI E.b、OpenLLC 及 `--fpga-platform --reset-gen` 不继承为当前生成选项。旧 Excel、`current_verification_spec.md`、`current_testbench_README.md` 与原 `testbenches/l2_cache_pipeline/tests` 只是历史骨架/入口，不是当前测试或 PASS 证据。 |

**本轮盘点。** `.ucagent/runtime_config.json:14-32,53-59` 登记 `provided`、两份接受文档、原始 RTL 和 `L2Cache` 原生构建配方。`UTProject(inspect)` 成功，工具生成的 `ut_project/results/input_inventory.json` 与返回结果一致。文档列表是 `inputs/rtl2spec/L2Cache_design_document_zh.md` 和 `inputs/rtl2spec/L2Cache_document_quality_review.md`，两份指纹均与接受的 `validation.json:17-19` 一致。唯一 RTL 条目 `inputs/rtl/L2Cache.sv` 的指纹与直接读取、RTL2Spec 证据副本及 provenance 一致。盘点中的逻辑 DUT 和 testbench 均为 `l2_cache_pipeline`，`bench` 为 `.`。RTL 第 46 行的 `module L2Cache` 与 runtime 配方的 top 及派工记录一致。

**工程入口。** `UTProject(scaffold)` 返回 `adopted=true`、`created=[]` 并保留 `workspace.json` 和 `pytest.ini`。核对现有 schema 2 工程，根 fixture 登记为 `conftest.py`，环境入口为 `env/__init__.py`，测试入口为 `tests`，设计和验证规格均为各自目录的 `l2_cache_pipeline.md`。`pytest.ini` 的 `testpaths` 为 `tests`，`toffee.toml` 的 `dut_package` 为 `dut`。两份规格和三个工程入口文件在 scaffold 前后的指纹相同。fixture、环境和用例实现留待各自阶段。

**历史启动及派发记录。** 早先启动的 `UTProject(inspect)` 返回 `document_mode=derive`、`documents={}`、`rtl={}`，当时 `scaffold` 创建了 schema 2 骨架。该次 runtime 的 `ut_documents`、`ut_rtl_dirs`、`ut_native_build_recipe`、`ut_run_seed` 及 `launch_context.config_file` 均为 `null`，测试 timeout 为 1200 秒。该次输入审计和 Check 记录 `UT_ARTIFACT_INVALID: No RTL input found; configure runtime_options.ut_rtl_dirs`，详见 Stage 0 历史日志。随后一次派发在 worker 执行前返回 `task_max_attempts budget exhausted (2/2)`（`attempt=0`），该次派发没有 worker 结果或新的 Checker 诊断。

## 责任边界与主要风险

**独立规范：OPEN。** 派工与 provenance 支持对象、版本及证据要求；未提供适用于当前生成实例的独立 MBIST 接口/时序/物理映射合同。**设计意图：** 在上游 MBIST 控制器与五个下游 MBIST 目标之间转发、汇聚和寄存，而不是验证整颗 L2、阵列正确性或 MBIST 算法。**RTL 观察：** 以下候选现象均为 `inferred`，可指导观测与对照，不能用同源模型或已接受文档证明正确性。

`inputs/rtl/L2Cache.sv:46-115` 与捕获端口表一致：68 个端口（21 入、47 出），上游 array 7 位、读/写地址各 13 位、BE 64 位、写入/回读 256 位；5 路下游各收命令/载荷并独立提供 ack 和回读。下游路 0 的 array/地址/BE/数据位宽为 5/9/64/256；路 1、2 为 6/13/8/148，路 3、4 为 7/13/8/148。这些是位向量宽度，不是物理阵列、地址单位或 BE 粒度合同。

| 风险族与结构来源 | 本切点的候选观察 | 父级、对端或未证明责任 |
| --- | --- | --- |
| 入口与载荷：`L2Cache.sv:117-148,194-221`（P-INGRESS/P-PAYLOAD） | 区分非复位正沿的 req 更新、控制捕获/保持、整组载荷捕获/保持；无 ack 时的相邻覆写不可与协议接受混同。 | 上游控制器负责合法编码、稳定窗口及发射时机；对端/父级定义可接受历史、背压及在途量。 |
| 路由：`L2Cache.sv:159-193,294-338`（P-DISPATCH） | 核对五路选中/广播、端点、读写使能和双地址掩码、低位裁剪。非选路仍可看到 req、BE 和写数据；不能仅看 array 为零判未选。 | 父级及目标负责物理目标映射、地址/掩码语义、目标实际接受和阵列副作用；端口可见不等于目标操作。 |
| ack：`L2Cache.sv:213,289-292`（P-ACK） | 五路实时 ack 组合汇聚，已采 req 门控；区分沿间变化、未选路 ack、广播单路 ack。 | 上下游负责确认归属、稳定/等待、最终完成或释放；此切点没有独立接受或完成标志，不能把任一高 ack 自行定义为广播完成。 |
| 回读：`L2Cache.sv:159-193,222-230,293`（P-RETURN） | 对比沿前旧组选路、沿后新命令，窄路零扩与宽路高位；区分更新、保持和空选择采零（不把零当错误码）。 | 目标产生真实阵列结果；消费时点、有效性、关联、取消/错误及并发由控制器和父级合同定义。端口无结果 valid、标签或消费回执。 |
| 复位：`L2Cache.sv:194-230,231-288`（P-RESET） | 区分高有效异步清入口与不带复位分支的回读路径；分开观察沿间断言、复位稳定期间和释放后的首沿。初始回读未建立历史时不假定为零。 | 时钟/复位源与父级确定断言/释放时序、复位期合法流量、旧反馈隔离与首个可消费返回；清入口不等于清系统在途操作。 |

本次单位验证只在固定快照的 68 个顶层端口内驱动上游命令、时钟/复位和五路对端反馈，观察本地结果。未纳入父级连线、真实 SRAM/阵列、系统级 BIST 调度、其他参数/宏变体的验证；这些由对应的集成/目标负责人承接，当前未验证。越界 array、双使能、未选路 ack、复位期活跃输入等可作端口特征探针，不能在无生产者/消费者合同下标成生产合法或把探针差异当作设计反例。用可区分的合法历史和正反对照，比较前先建立可观察状态，取同一沿前输入与沿后稳定输出，并为 ack 和异步复位单独留沿间观察点。

## 固定接口与时序观察口径

以 `inputs/rtl/L2Cache.sv:46–115` 为声明原件，逐项比对 `inputs/rtl2spec/evidence/ports.csv:2–69`、`ports.md:8–75` 和接受设计文档附录 A（366–435 行）：精确名称、相对 DUT 的方向、位宽和原文件声明行一致。总计 21 入、47 出、0 双向；向量为无符号 packed 位向量，无 unpacked 端口。以下是静态形状，不是该编码可发射、该位可丢弃或目标可消费的证明。

- 时钟/复位源 → DUT：`clock`、`reset` 各为 1 位输入（47–48 行）。正沿、高有效和异步作用范围来自进程事件及守卫，不是端口名称含义。
- 上游控制器 → DUT：`mbist_array[6:0]`、标量 `mbist_all/req/writeen/readen`、`mbist_be[63:0]`、`mbist_addr[12:0]`（写）、`mbist_addr_rd[12:0]`（读）、`mbist_indata[255:0]`。DUT → 上游控制器：`mbist_ack`（1 位）、`mbist_outdata[255:0]`。原件 49–59 行。
- 记 `D_i.suffix` 为精确端口 `toNextPipeline_<i>_<suffix>`，`i=0..4`。每路 DUT → 目标有 9 个字段：`array/all/req/writeen/be/addr/indata/readen/addr_rd`；目标 → DUT 只有 `ack/outdata`。每路 `all/req/writeen/readen/ack` 各 1 位。下表写明其余字段位宽及声明出处，不由旧父实例路径推断目标身份。

| 路号 | `array` 出 | `addr`、`addr_rd` 各出 | `be` 出 | `indata` 出 | `outdata` 入 | 原始声明 / CSV 实体行 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 5 | 9 | 64 | 256 | 256 | 60–70 / 15–25 |
| 1 | 6 | 13 | 8 | 148 | 148 | 71–81 / 26–36 |
| 2 | 6 | 13 | 8 | 148 | 148 | 82–92 / 37–47 |
| 3 | 7 | 13 | 8 | 148 | 148 | 93–103 / 48–58 |
| 4 | 7 | 13 | 8 | 148 | 148 | 104–114 / 59–69 |

**观察记号与前提。** `t−` 是 `clock` 上升沿前稳定的输入、五路反馈及此前已建立的状态；`t+` 是该沿非阻塞更新（NBA）和组合传播稳定后，并非刚改变 `clock` 的瞬间。沿间点是无时钟事件的稳定点：分别用于观察实时 ack 变化、当前命令/数据没有组合旁路、独立 `reset` 断言与释放。比较更新和保持都需要已知且可区分的输入/历史；未建立的历史不默认零。输入在比较点前稳定、复位与时钟避开同刻驱动竞争，是本阶段静态分析的可解释观察前提，不是已确认的生产者建立/保持时间、复位序列或输入许可。先按当前合同确定合法激励；合同未给出时，下列关系至多用于端口特征刻画。

## 局部行为、来源与可观察性

记 `A = mbist_all | (mbist_req & hit(mbist_array))`，对已知位型 `hit` 为 `0x00..0x58`（两端包含）。`A` 使用当前端口，不是内部已采样的 `all/req/array`，也不是 `valid` 或接受事件。`arrayReg` 等内部写者/读者只用于解释时间关系；时序判断应使用端口历史，不能读取内部状态或用输出倒算独立 expected。表中 RTL 是 `inputs/rtl/L2Cache.sv`；“文档”和“复核”分别指 `inputs/rtl2spec/L2Cache_design_document_zh.md`、`L2Cache_document_quality_review.md`；JSON 为同目录 `semantic_review.json`。这些复核与 RTL 同源。

| 稳定要求 ID | 源码写者 → 读者，与接受材料的对照 | 可观察范围与未证明交接 |
| --- | --- | --- |
| `L2MB-CLOCK`、`L2MB-INGRESS` | RTL 117–148 计算 `A`；194–213 在非复位正沿每沿写 `reqReg`，仅 `A=1` 写 `arrayReg/allReg/wenReg/renReg`；159–193、294–338 消费历史。文档 96–98、127–141；复核 22 行、JSON 25–56 行。 | 非激活时控制保持但 req 可变，未命中 `req=1, all=0` 可显示新 req 和旧控制；`all=1` 单独就可捕获。五路 req、all、array、两使能联看，不把任何单项当目标接受。上游发射与稳定责任见 `OPEN-DOMAIN-01`、`OPEN-HANDSHAKE-01`。 |
| `L2MB-PAYLOAD`、`L2MB-NOACK` | RTL 214–218 在 `A & (mbist_readen \| mbist_writeen)` 真时捕获全宽四字段，否则保持。读单高也采写字段，写单高也采读地址；`A=1` 但双低只更新控制。194–221 不读 ack；294–338 显示后果。文档 143–157、285、298；复核 22–23 行、JSON 38–40、75–101 行。 | 观察 `D_i.be/addr/indata/addr_rd` 的可见位，地址的掩码零不能证明寄存值清除。已有 req=1 且五路 ack 连续零时，新合格沿仍可分别覆盖控制、载荷；没有等待冻结或确认驱动的释放。本地每字段一份历史，并不规定端到端在途容量、命令丢失与否或生产者能否覆写。 |
| `L2MB-DISPATCH` | RTL 159–193 以 7 位已存 array 解码；各路 `spread_i = hit_i(arrayReg) \| allReg`；294–338 逐路驱动，见下文切片。文档 159–181、附录 A；复核 24 行、JSON 108–146 行。 | 以沿后五路全字段及沿间稳定值核对。非选路仍输出 req、BE、写数据；用可区分的使能/地址佐证门控，array=0 也可能是组 0。是否执行、是否禁止副作用、各高位是否允许截断，由目标与父级合同判定；不能只比较低位就关闭。 |
| `L2MB-ACK` | RTL 289–292 读取全部实时 `D_i.ack` 与 213 行已采样 req；没有组选择、all、读写使能或 `A` 门控，不锁存 ack，捕获过程不读 ack。文档 183–197；复核 25 行、JSON 156–185 行。 | 沿间稳定可见五路 OR，经 req 历史门控；已采 req=1 时未选路单高或广播单路高都能令 `mbist_ack=1`。持续高可跨越入口覆写，无所有者或计数，不能认作接受、完成、结果有效或广播所有目标已完成。 |
| `L2MB-RETURN`、`L2MB-EMPTY` | RTL 222–230 用 `t−` 当前 `A` 触发回读，读取 `t−` 的已采 7 位 array 解码及同一 `t−` 五路 `D_i.outdata`；293 行直驱 `mbist_outdata`。文档 199–213；复核 26 行、JSON 195–229 行。 | 命中路 0 保留全 256 位，路 1–4 低 148 位来自目标、`[255:148]` 补零；各未命中项为零后按位或。已存 all 不扩展回读选择；`A=1` 与 ack/readen 无关，`A=0` 保持且数据无沿间旁路。不同旧/新组时 `t+` 分发新组但返回旧组值；这是位值的采样关系，不是事务身份或有效消费证明。 |
| `L2MB-RESET` | RTL 194–205 清入口，222–230 回读无 reset 分支；231–288 为条件化初始化；289–338 经已清字段产生输出。文档 215–229；复核 27 行、JSON 235–267 行。 | 独立高断言后五路命令/载荷和 `mbist_ack` 稳定为零，`mbist_outdata` 不因这次断言改变。稳定高且入口已清时，正沿 `A=1` 取组 0（旧 array=0），`A=0` 保持。释放本身不采样；首个非复位正沿恢复原捕获规则，回读仍用原有沿前选择，若新采 req 为高也可能立即暴露残留高 ack。清入口不等于隔离旧反馈或取消系统操作。 |

**分发的切片与信息损失。** 下表是已采样值到端口的 RTL 关系，不是物理行号、地址单位、对齐、BE 粒度或下游类型宽度的合同。先用全宽 array 解码，再取位，无路基址减法。`spread_i=0` 时 `array/addr/addr_rd/readen/writeen` 清零；`all=spread_i & allReg`；`req/be/indata` 与 `spread_i` 无关。故已采 all=1 时五路均分发，即使已采 req=0；不能仅凭非选路地址清零便推定该目标没有阵列副作用。

| 路号 | `hit_i` 闭区间（十六进制） | array 保留 | 双地址各保留 | BE 保留 | 写数据保留 | 源码解码 / 驱动 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 00–10 | `[4:0]` | `[8:0]` | 全 64 | 全 256 | 159–165 / 294–302 |
| 1 | 11–22 | `[5:0]` | 全 13 | `[7:0]` | `[147:0]` | 166–172 / 303–311 |
| 2 | 23–34 | `[5:0]` | 全 13 | `[7:0]` | `[147:0]` | 173–179 / 312–320 |
| 3 | 35–46 | 全 7 | 全 13 | `[7:0]` | `[147:0]` | 180–186 / 321–329 |
| 4 | 47–58 | 全 7 | 全 13 | `[7:0]` | `[147:0]` | 187–193 / 330–338 |

裁剪使路 0 不携带 array `[6:5]` 和双地址 `[12:9]`；路 1、2 不携带 array `[6]`；路 1–4 不携带 BE `[63:8]`、写数据 `[255:148]`。窄路返回高 108 位仅是拼接的零，不能承载目标的额外有效信息。`OPEN-DOMAIN-01`、`OPEN-RESPONSE-01` 需由目标/上游消费者证明不需要这些位，或指出当前基线另有传递/重构及验证位置；本阶段不补零以假定缺失语义，也不据此认定 RTL 缺陷。

**空选择不是空队列。** 从复位或一次已知的控制捕获后，可达的已采越界 array 必与已采 all=1 同在：实时 `all=0` 的越界值不会更新控制，不能直接让选择变空。已采 all=1 且 array 越界时五路仍可分发，但沿前五组回读选择皆空；`A=1` 时寄存全零，`A=0` 时保持既有值（可为非零），不能把零编码为错误、无效或取消。此为本地可达性推断，不证明生产者能合法发出越界广播。

**证据冲突与留项。** 接受设计文档 465 行称“派工 Generic”，质量复核 8–9、18 行和 `inputs/context/assignment.md:5–10` 明确 `DefaultConfig`、`Generic` 仅为捕获标签；本轮以派工、原 RTL 指纹和登记配方定位，两个原件均保留。接受附录/端口骨架引用 `inputs/L2Cache/L2Cache.sv`，当前实际原件为 `inputs/rtl/L2Cache.sv`，声明位置与指纹可对照，不能据此替代外部生成收据；`current_design_spec.md:24–30` 的旧路径也不能证明当前绑定。复核 23 行明确修订了草稿的“无 ack 保持义务”：RTL 194–221 确实不冻结，外部协议是否要求保持仍未定。接受文档 227 行与复核 27 行的未随机初始化结论限于捕获视图；原始 RTL 231–288 保留 `RANDOMIZE_REG_INIT` 条件分支，在该条件下可给回读赋随机初值，不应误判为当前 RTL 无条件复位或初始化；本轮未实测原生初始化。复位与时钟同刻也不能把待提交的 NBA 清零当作已建立的 `t−` 状态（文档 223、复核 JSON 262–264 行）。

**双向交接边界。** 从局部意图反查声明、寄存和赋值，再从端口反查应由谁定义、何时发生的义务。上游控制器拥有阵列编码、地址/BE、使能组合、发射/撤回与等待稳定，以及结果何时消费；五路目标各自拥有实际接受、阵列操作、非选路不执行等副作用约束、反馈与数据有效窗口；父级负责当前物理绑定、时钟/复位协同、广播跨路完成、在途关联和复位隔离，并在集成层提供可观察证据。此切点无独立 ready/valid 对、接受/释放脉冲、事务标签、回读 valid、消费回执、取消/重放端口或错误码；可能依赖系统时序带外表达。缺字段不等于这些义务不适用：需合同加可追踪的父级/对端观察，证据所及的目标接受、结果关联、禁止副作用和取消终态应逐项核对。无合同不新增端到端等待上界、吞吐、FIFO 顺序或同沿优先级；无本地标志不授予豁免。只分析本切点，不把目标 SRAM 或系统 BIST 算法列作本地结果。

## 覆盖目标与退出约定

- **功能目标：** 覆盖接受 Testplan 中 8 个 COV 家族（`COV-INGRESS`、`COV-PAYLOAD`、`COV-DISPATCH`、`COV-ACK`、`COV-RETURN`、`COV-EMPTY`、`COV-RESET`、`COV-NOACK`；见接受设计文档 275–298 行）的全部适用计划 bin 及关键交叉。重点是捕获与保持、连续无 ack 覆写、五组端点及选路/广播/切片、req 门控与 ack 样式、旧/新组和回读宽窄切换、空选择与激活、复位与既往非零历史。保留原计划中的端口探针并单列其证据等级；没有合同的适用性保持 OPEN，不借“探针”删除分箱。逐项区分已到达、已逐字段比较、独立 oracle 和完成义务；阈值、场景标签或单纯命中不代替履行。后续规格阶段明确合法前提、完成/取消条件与观察界限；不能用测试等待窗口充当协议延迟上界。
- **本轮 runtime 门槛。** `.ucagent/runtime_config.json:38-44` 配置 `ut_line_coverage=true` 和显式阈值：行 60%、分支 99%、翻转 90%。按 `Guide_Doc/ut-coverage.md:63-77`，任一显式配置的指标缺少计数时标为 `not_collected`，覆盖验收仍阻塞。
- **既有验证目标。** 签名全量运行的行覆盖目标仍为 **≥99%**，分支 ≥99%、翻转 ≥90%。硬件通过依照这些目标、全部适用的功能 bin 与关键交叉，以及 `Guide_Doc/ut-coverage.md:48-77` 的零点处置。分别报告原始与有效覆盖，按实际 build/source 逐项复核零点。仅有依据的不适用项可计 `justified`，`optional` 留在分母内，必验 `gap` 即使达到比例也阻塞。
- **报告交付：** 按用户本轮约定，可以交付如实披露的验证报告，区分真实 PASS/FAIL/ERROR/UNCERTAIN（以及 XFAIL/SKIP、未跑、不可观察）、OPEN、未达目标和承接方；真失败保留并按现有证据归因，设施错误优先修复，未能修复或归因则明确阻塞。正式结果应绑定当前 RTL、构建、实际种子、精确 nodeid、同轮签名回执与覆盖，必要时引用波形。报告可如实为 FAIL/INCOMPLETE，交付不绕过任何 Checker 或审批，也不意味着失败关闭。
- **硬件通过：** 仅指此固定配置、已确认合同的单位范围，不外推到父级或其他变体。须有当前可追溯真实构建、冒烟与完整回归，所有必验域用合法输入、独立 oracle、真实比较及完成义务通过（含有区分度的对照）；功能目标与原生目标及零点审阅达到原约定。未关闭必验 OPEN、未确认的适用性、FAIL、未解决的 ERROR/UNCERTAIN、未检查/未完成、未达到覆盖目标或必需归因/证据缺失均不能判硬件 PASS。截至本阶段只完成输入盘点、范围界定和静态功能/端口理解：构建、仿真、冒烟、功能回归和覆盖均未执行。

## 待确认项与后续承接

下列 OPEN 延续接受设计文档 339–350 行与质量复核 43–52 行。需要设计/集成负责人提供适用当前基线的版本锁定材料；作为本地独立输入登记并重启后才能将相应要求转为 `confirmed`。

| 保持 OPEN | 影响 | 请求与关闭条件 |
| --- | --- | --- |
| `OPEN-DOMAIN-01` | 生产合法域、物理路由和载荷判据未定。 | MBIST 设计负责人提供逐路 array/地址/BE 映射及单位、截断/越界规则、读写双使能约束与例子；据此区分合法场景与探针并完成对照。 |
| `OPEN-HANDSHAKE-01` | 不能判目标接受、背压、归属和广播/等待完成。 | 上下游负责人给当前实例 req/ack 协议与周期示例，明确哪路可答、何时接受/释放、稳定义务及广播完成条件，集成侧验证对端遵守。 |
| `OPEN-RESPONSE-01`、`OPEN-RESET-01` | 无法确认首个可消费结果、历史关联、取消和旧返回隔离。 | 接口/复位负责人给返回有效窗口、消费和错误/取消规则，以及复位序列、复位期输入限制和旧反馈处置；用集成时序及配对证据关闭。 |
| `OPEN-BINDING-01` | 本地快照身份已复核；当前实例父子绑定、生成参数和仓库可重建性仍未证明。 | 集成负责人提供 commit + `DefaultConfig` 的生成/闭包原始回执和当前实例、五路目标绑定表，核对到已锁定 SHA。旧路径不作替代。 |
| `OPEN-VERIFY-01` | RTL 特征比较和文档复核均不能支持功能签核。 | 设计负责人提供独立可判别的预期依据或批准的协议/映射参考；验证侧在授权阶段实现并执行当前基线检查、对账和覆盖。 |

## 结构化设计要求

`L2MB-*` 是当前 RTL 候选关系，`OPEN-*` 是待确认的系统义务。分组先按上游命令、目标反馈与时钟复位的责任拆分，再把 `P-*`、真实端口及读写路径反查到要求。已有 ID 全部保留。原文 219、227、445、489–491 行及复核 27 行中的冷启动 `initial` 是独立于复位事件的差项，新增 `L2MB-INIT`。五路物理绑定和验证依据是具名交接项。阵列功能和系统 BIST 算法由五路目标及父级负责，目标接受、阵列副作用、结果消费及取消在本切点缺少直接观察，分别由具名 OPEN 承接。`source` 定位候选关系原件或缺口条目，素材的接受状态不授予独立 oracle 信用。

**功能点的判定界线。** 表中的本地比较来自同源 RTL 与接受文档，按字段和相位刻画。生产准入统一由当前绑定的独立合同确定。`all` 独立激活、越界、双使能、未选路反馈、无 ack 相邻覆写与复位期活跃输入均保留为合同未定的探针。每项本地观察以相应相位的可区分完整比较作为记录条件。接受后义务则由目标接受、返回消费及取消终态记录结清，见握手、返回和复位 OPEN。缺独立判据或实际事件时，保持相应义务未验证。

```yaml
kind: design
dut: l2_cache_pipeline
behavior_groups:
  - id: G-CAPTURE
    behavior: 上游发射到本地正沿采样，req、控制和载荷分别更新或保持，含反馈全低时的连续覆写
    source: inputs/rtl2spec/L2Cache_design_document_zh.md#L127-L157
    responsibility: 本层负责逐沿采样与字段保持。生产者定义发射与稳定窗口。目标及父级承接接受和等待。
    requirements: [L2MB-CLOCK, L2MB-INGRESS, L2MB-PAYLOAD, L2MB-NOACK]
  - id: G-DISPATCH
    behavior: 五组目标选择、广播、分发字段掩码和端口精度
    source: inputs/rtl2spec/L2Cache_design_document_zh.md#L159-L181
    responsibility: 本层负责已采字段的五路位值。生产者定义合法编码。各目标保证物理地址、BE 精度及阵列副作用，父级提供映射。
    requirements: [L2MB-DISPATCH, OPEN-DOMAIN-01]
  - id: G-ACK
    behavior: 实时确认汇聚、已采 req 门控与端到端握手交接
    source: inputs/rtl2spec/L2Cache_design_document_zh.md#L183-L197
    responsibility: 本层负责组合电平。上游负责发射撤回。目标负责接受与应答，父级负责归属、背压、广播完成及释放。
    requirements: [L2MB-ACK, OPEN-HANDSHAKE-01]
  - id: G-RETURN
    behavior: 回读取样与保持、旧组选路及空选择，结果关联与消费交接
    source: inputs/rtl2spec/L2Cache_design_document_zh.md#L199-L213
    responsibility: 本层负责回读寄存位值。目标负责数据有效和内容，生产者作为结果消费者负责实际消费，父级负责端到端关联、错误和取消。
    requirements: [L2MB-RETURN, L2MB-EMPTY, OPEN-RESPONSE-01]
  - id: G-RESET
    behavior: 冷启动初始化、异步入口清零、复位期回读和释放恢复
    source: inputs/rtl2spec/L2Cache_design_document_zh.md#L215-L229
    responsibility: 本层负责事件清零与独立回读。生成环境约束 initial 视图。时钟复位源及父级定义时序与旧反馈隔离，目标和上游负责在途处置。
    requirements: [L2MB-RESET, L2MB-INIT, OPEN-RESET-01]
  - id: G-BINDING
    behavior: 固定配置的五路物理父子绑定和生成来源
    source: inputs/rtl2spec/L2Cache_document_quality_review.md#L8-L14
    responsibility: 本层对照快照和接口。父级集成负责人提供生成回执、当前实例路径和对端连接证据。
    requirements: [OPEN-BINDING-01]
  - id: G-VERIFY
    behavior: 局部端口特征与跨层独立判据的证据交接
    source: inputs/context/assignment.md#L26-L33
    responsibility: 设计接口负责人提供独立期望。集成与目标负责人提供副作用和操作终态，验证负责人按当前快照汇集检查及覆盖证据。
    requirements: [OPEN-VERIFY-01]
requirements:
  - id: L2MB-CLOCK
    statement: 本地命令、载荷与回读由 clock 上升沿分别采样；高有效 reset 可异步清入口，但不单独触发回读。当前上游命令、载荷或目标数据的沿间变化不会直接穿过寄存路径。
    precondition: clock/reset 为已知信号；比较需先建立入口及适用的回读历史，输入在取样前稳定；时钟与复位的生产许可和时序仍见 OPEN-RESET-01。
    observation: clock、reset、mbist_req、mbist_all、mbist_array、各路 req/all 与命令和载荷、五路 outdata 输入及 mbist_outdata；ack 组合路径单列 L2MB-ACK。
    timing: 对照 t− 与 t+；沿间另取稳定点区分未采样输入变化和独立复位事件。下降沿不触发两条采样过程。
    source: inputs/rtl/L2Cache.sv#L194-L230
    basis: inferred
    next_action: 时钟/复位源及父级负责人提供当前实例的时钟、复位与稳定窗口合同；核对当前连线并用独立时序约束与稳定点观测关闭，见 OPEN-RESET-01 和 OPEN-BINDING-01。
  - id: L2MB-INGRESS
    statement: 非复位正沿无条件采 mbist_req，仅当前 A 为 1 时采 array/all/writeen/readen，否则控制保持；req 与控制可能来自不同沿，ack 不参与捕获。
    precondition: reset=0，沿前 cmd 已知稳定，比较保持须有已知控制历史；0x00..0x58 只是 RTL 命中域，未命中 req 或 all 单高的生产合法性仍待确认。
    observation: 同拍记录 mbist_array、mbist_all、mbist_req、mbist_writeen、mbist_readen；比较 D_0..D_4 的 req、array、all、writeen、readen，并按 L2MB-DISPATCH 区分控制历史和掩码。
    timing: t− 当前 A 与输入决定捕获；t+ 按最新已采样历史显示，沿间变更上游不直接改变这些输出。
    source: inputs/rtl/L2Cache.sv#L117-L221
    basis: inferred
    next_action: 上游负责人给版本锁定的发射/编码、有效及未接受时保持规则，父级/目标负责人给接受时序；以独立时序示例和可区分的入口历史核对，见 OPEN-DOMAIN-01、OPEN-HANDSHAKE-01。
  - id: L2MB-PAYLOAD
    statement: 非复位正沿 A 且任一当前读写使能为 1 时整组采 BE、写地址、写数据、读地址，不按读写分拆；否则四项保持，包括 A=1 且使能双低的控制更新沿。
    precondition: 输入和既有载荷历史已知，比较字段在被观察路有可区分的可见位；读写双高、地址对齐及掩码的系统合法性不从端口位型推出。
    observation: mbist_be、mbist_addr、mbist_indata、mbist_addr_rd，以及 D_0..D_4 的 be/addr/indata/addr_rd；被掩码地址的零只说明输出，不说明内部载荷清零。
    timing: t− 的 A、readen/writeen 与整组输入决定更新或保持；t+ 读可见切片及地址门控，之后无当前载荷组合旁路。
    source: inputs/rtl/L2Cache.sv#L194-L221
    basis: inferred
    next_action: 上游及五路目标负责人给读写组合、地址和掩码合同、独立输入输出例与稳定义务；核对单读/单写跨侧字段的意义和消费边界后再确认，见 OPEN-DOMAIN-01、OPEN-HANDSHAKE-01。
  - id: L2MB-NOACK
    statement: 入口无 ack 冻结或释放机制；连续合格正沿可在无确认历史下分别覆写控制和载荷，不能从覆写推出先前命令被接受、丢失或可取消。
    precondition: 端口特征窗口中不复位，req 已采为 1 且保持，D_0..D_4.ack 持续全低，并存在相邻的 A=1 且任一读写使能高的可区分捕获；合法等待与覆写条件未定。
    observation: 五路 ack 和 mbist_ack，五路 req/array/all/writeen/readen 与 be/addr/indata/addr_rd 的可见变化；分别识别两类字段首次及连续第二次覆写，保持不冒充覆写。
    timing: 沿间观察全低反馈；逐个正沿用 t− 输入历史与 t+ 全路稳定端口区分两次覆写；非合格沿打断相邻覆写历史。
    source: inputs/rtl/L2Cache.sv#L194-L221
    basis: inferred
    next_action: 上游、五路目标与父级负责人给零 ack 时的稳定/新发射约束、等待界限和接受/释放事件；由合法多拍历史及集成侧逐命令对账关闭，见 OPEN-HANDSHAKE-01。观察窗口不是协议 timeout。
  - id: L2MB-DISPATCH
    statement: 全宽已采 array 先解码为五个闭区间，已采 all 扩展为五路分发；各路低位切片不减基址。非分发路清 array、双地址及读写使能，各路 all 为 spread 与已采 all；五路 req 复制且 be/indata 按各路宽度始终可见。
    precondition: 先有可追溯的已知入口历史；区分单选、已采 all 广播、未命中保持以及掩码零。越界广播、高位非零是否允许由当前实例合同定义。
    observation: D_0..D_4 的 array/all/req/writeen/be/addr/indata/readen/addr_rd；按正文逐路闭区间及切片；不能用 array=0 单独区分选中与掩码。
    timing: t+ 组合传播稳定后按新寄存历史读五路；两沿之间无入口变化旁路，实时 ack 不改变分发。
    source: inputs/rtl/L2Cache.sv#L294-L338
    basis: inferred
    next_action: 上游、五路目标与父级负责人给物理目标、各字段及高位的消费者合同，附完整映射和有效/无副作用的集成观察；若高位确需保留，定位承接或缺失，不能以端口裁剪关闭。见 OPEN-DOMAIN-01、OPEN-HANDSHAKE-01、OPEN-BINDING-01。
  - id: L2MB-ACK
    statement: mbist_ack 是已采 req 与五路当前 ack 的 OR 的 AND；只要 req 已采为 1，含未选路或广播中单路的高 ack 均可见。不依赖当前 A、组选择、all 或读写使能，且不锁存、不回控入口或回读。
    precondition: 已知 req 采样历史和五路实时 ack；独立驱动各反馈可刻画端口关系，但哪路允许应答及应答的稳定性、归属和语义待合同确认。
    observation: mbist_ack、五路 D_i.ack 与 D_i.req（已采 req 门控的端口后果）、mbist_req 当前值，保留单选或广播的历史。
    timing: 反馈变化后取沿间稳定点；当前 req 变化不立即改门控，在 t+ 采样后或异步清零稳定后才变化。持续高可能跨入口覆写。
    source: inputs/rtl/L2Cache.sv#L289-L292
    basis: inferred
    next_action: 上下游和父级负责人给逐路应答许可、归属、接受/完成/释放定义及广播周期合同；以真实集成逐路接受/完成与汇聚电平的对照关闭，见 OPEN-HANDSHAKE-01。
  - id: L2MB-RETURN
    statement: 当前 A 为 1 时寄存沿前已采 array 所指组的沿前反馈；路 0 全宽，路 1–4 高 108 位补零，所有未命中项贡献零后按位或。A 为 0 保持；没有 ack/readen 资格或已采 all 扩选。
    precondition: 沿前 array 历史已知、五路返回签名可区分；比较保持须有已建立的回读历史。目标何时给有效数据、旧选择对应哪个操作未确认。
    observation: 五个 D_i.outdata 与上游 mbist_outdata[255:0]（含 [255:148]），同时记录 mbist_array/all/req/readen、五路 ack、沿后命令路，以区分沿前和沿后组选。
    timing: t− 的当前 A 和旧组选路、t− 反馈决定 t+ 寄存值；同一沿命令可切到新组而回读仍取旧组；沿间反馈改变不直通。
    source: inputs/rtl/L2Cache.sv#L159-L230
    basis: inferred
    next_action: 五路目标与上游/父级负责人给独立返回时序及数据宽度、关联和消费合同；以跨组逐身份对账与实际消费/禁止重复副作用证据关闭，见 OPEN-RESPONSE-01。
  - id: L2MB-EMPTY
    statement: 已知沿前 array 不命中任何组时，A=1 令 mbist_outdata 采零，A=0 保持；并非空队列、错误或取消编码，也不代表已采 all 禁止分发。
    precondition: 从已知命中历史出发，只有通过 all=1 捕获越界码才可建立沿前空选择；在比较保持前须有可辨别的非零回读历史。越界广播只作未确认的端口探针。
    observation: mbist_all、mbist_req、mbist_array 的采样历史、五路 D_i.outdata 与 mbist_outdata；D_i.all 可见已采广播但不能作为回读 valid。
    timing: 捕获越界码的当沿回读仍取旧组；后续沿前越界时按当前 A 区分 t+ 保持与全零。
    source: inputs/rtl/L2Cache.sv#L117-L230
    basis: inferred
    next_action: 上游、目标和父级负责人给越界输入处置与有效窗口合同；明确零数据与无效/错误如何区分，提供带真实消费或拒绝观察的对照，见 OPEN-DOMAIN-01、OPEN-RESPONSE-01。
  - id: L2MB-RESET
    statement: reset 高优先清九个入口字段及其五路输出后果，屏蔽 mbist_ack；回读不清零，入口已清且 reset 稳定高时 A=1 的正沿可采组 0，A=0 保持。释放不触发采样，非复位首沿恢复原规则。
    precondition: 建立已知非零历史供对照，独立断言/释放不与时钟同刻竞争；复位期活跃输入只作候选观察，首个已知采样前不假定初始回读值。
    observation: clock/reset、mbist_array/all/req、各路九个命令与载荷输出、五路 ack 和回读输入、mbist_ack、mbist_outdata；不能仅凭清入口推断旧操作已取消。
    timing: 在高断言前及断言后的沿间稳定点、稳定高的正沿前后、沿间释放稳定点和释放后首沿分别取样。回读仍用沿前历史，不能提前看到同一时隙的 NBA 清零。
    source: inputs/rtl/L2Cache.sv#L194-L293
    basis: inferred
    next_action: 时钟/复位源、控制器及集成负责人提供复位顺序、复位期输入限制和旧响应隔离合同；核对真实复位前后身份和首个可消费窗口，关闭需集成观察而非本地零值，见 OPEN-RESET-01、OPEN-RESPONSE-01。
  - id: L2MB-INIT
    statement: 捕获预处理视图的 initial 仅在进入该段且 reset 为高时初始化九个入口字段为零。该视图裁掉随机赋值，无回读 initial 赋值。原始 RTL 的宏条件可改变这些起始关系，当前原生启动调度待核验。
    precondition: 先定位实际宏视图。只有能独立证明 initial 采到 reset=1 且期间没有时钟沿或 reset 上升沿，才可尝试观察冷启动路径。生产允许的启动序列见 OPEN-RESET-01。
    observation: clock/reset 各 1 位、五路 cmd/payload 及 mbist_ack 的初始化端口后果。mbist_outdata 为 256 位且起始值无比较依据，静态上单独核实其条件化写者。
    timing: 比对 init 执行后的稳定点与首次外部事件前的状态。若绑定先产生复位边沿或首个可见点已越过时钟边沿，二者无法通过端口零值区分。
    source: inputs/rtl/L2Cache.sv#L231-L288
    basis: inferred
    next_action: 生成及复位负责人提供适用宏和启动合同。验证负责人在授权阶段核实实际预处理和 native 首个可见相位。无法分辨初始路径时保持观测缺口，启动值不作回读有效、在途完成或取消证据。
  - id: OPEN-DOMAIN-01
    statement: 当前实例的生产合法编码、物理目标、读写组合、非法处置及截断/零扩所需精度未定，不能证明非选路无副作用或任一高位可舍弃。
    precondition: 当前上游 MBIST 控制器及五路目标确实绑定到本基线；区分实际发射与仅能驱动的编码。
    observation: mbist_array/all/req/两使能、BE/双地址/写数据、D_0..D_4 的命令、可见切片与反馈；物理阵列选择、地址单位、字节/位粒度和副作用需目标侧观察。
    timing: 生产者编码许可、目标接受窗及非法输入处理顺序待合同，不能以局部正沿替代。
    source: inputs/rtl2spec/L2Cache_design_document_zh.md#L345
    basis: open
    next_action: 上游与五路目标负责人给此配置的编码、逐路物理映射、地址单位与对齐、BE 粒度、双使能及越界处置；附消费者高位精度/重构证明和独立映射示例，经当前绑定及实际目标观察关闭。
  - id: OPEN-HANDSHAKE-01
    statement: 入口及目标接受、背压、ack 归属、等待期间保持、非选路响应、广播完成、释放、最大在途量及端到端吞吐未定。局部采样和汇聚电平不足以判定。
    precondition: 在当前集成绑定下按生产者许可发射，含可能的等待、相邻命令或广播。重叠及饱和激励须符合待确认的许可规则。
    observation: 上游 req/ack、D_0..D_4 的 req/all/使能/ack 可见。最大在途量及吞吐需父级与目标提供带逐操作身份的接受和终态事件，以及合同定义的计量边界。
    timing: 入口接受、目标接受、结果有效、等待界限、完成和释放各自的相位及顺序待确认。延迟和吞吐的起止事件及计量条件也待合同定义。
    source: inputs/rtl2spec/L2Cache_design_document_zh.md#L346
    basis: open
    next_action: 上游、五路目标及父级负责人给版本锁定的 req/ack 协议与周期示例，明确非选路、广播所有目标、重叠、等待及释放，以及适用的在途量和吞吐条件。用真实集成逐身份对账，核对额外操作及适用的性能承诺。
  - id: OPEN-RESPONSE-01
    statement: 回读有效窗口、正确关联、实际消费、错误、取消/重放与并发规则未知；不能以无 valid、标签或消费回执缩小义务。
    precondition: 合法操作获得合同定义的接受，含跨组/广播和可能同拍重叠、在途取消或恢复，相关合法前提待确认。
    observation: 五路 outdata/ack 与 mbist_outdata/ack 和分发历史仅提供位值；需上游实际消费、父级在途身份以及目标产生数据/处置的可观察证据。
    timing: 从接受到响应有效、采样到消费的窗口及取消边界/终态待确认，零值或旧组数据不能定义这些事件。
    source: inputs/rtl2spec/L2Cache_design_document_zh.md#L347
    basis: open
    next_action: 五路目标和上游/集成负责人提供独立有效性、数据内容/高位、时间和关联合同及取消/错误位置；若无合法可追溯端口，给出父级观察或新增观察点的责任与核对位置，以逐操作最终状态和无旧/重复消费的证据关闭。
  - id: OPEN-RESET-01
    statement: 系统复位顺序、允许的复位期输入、旧反馈隔离及首个可消费返回未定；入口清零不证明旧操作取消或没有阵列副作用。
    precondition: 冷启动、已有在途操作时断言及释放后恢复，采用合同定义的时钟/复位和对端初始化，当前未取得该合同。
    observation: clock、reset、五路命令与 ack/outdata、mbist_ack/outdata；还需父级复位控制、目标取消或完成及上游实际消费记录。
    timing: 断言/释放相对时钟、初始化屏蔽、旧事务最终处置和新事务首个有效窗口待合同，不能仅用 RESET 稳定后 t+ 的端口值关闭。
    source: inputs/rtl2spec/L2Cache_design_document_zh.md#L348
    basis: open
    next_action: 时钟/复位源与集成负责人提供锁定基线的复位序列、复位期输入限制、旧响应隔离和在途终态；用集成时序及复位前后可区分身份的结果和副作用观察关闭。
  - id: OPEN-BINDING-01
    statement: 已交付的本地顶层身份已核对，但当前父级、生产者、五路物理目标绑定和仓库可重建性未证明，不能用旧实例路径替代。
    precondition: 生成指向 public-292ba8ef6 / DefaultConfig、当前派工 commit 及实际选项，不继承历史单核/CHI/OpenLLC 或 Generic 捕获标签为生成配置。
    observation: 已锁定 L2Cache.sv 的顶层、端口与指纹；尚缺外部 source.json 回执原件、当前父/子路径、时钟/复位连线和五路目标映射。
    timing: 先锁定生成与连接版本，再引用该版本的对端接口时序；原件生成核验先于系统行为归因。
    source: inputs/context/baseline.json#L2-L10
    basis: open
    next_action: 集成负责人提交当前 commit/config 的生成参数、原始闭包回执和上下游/时钟复位绑定表，逐路比对本地指纹、实例及实际端口后关闭；旧路径只作定位。
  - id: OPEN-VERIFY-01
    statement: 独立功能判据及当前基线动态证据未建立；文档接受、结构匹配和同源局部关系均不能支持硬件签核。
    precondition: 独立合同适用当前基线，合法域与观察能够承载相应义务；收到资料后作为本地独立输入登记并重启，未确认部分仍开放。
    observation: mbist_ack、mbist_outdata 及五路全部命令和反馈须与独立 expected 对证；接受、完成、消费或取消无法从这些位值识别时需当前父级/对端证据。
    timing: 按合同在 t−、t+、沿间及端到端约定窗口判断各自义务；当前无相关运行记录，执行与覆盖留待授权阶段。
    source: inputs/context/assignment.md#L26-L33
    basis: open
    next_action: 设计/接口负责人给版本锁定、可判别且非 RTL 镜像的 oracle 与例证；验证负责人按原功能和原生覆盖目标在授权阶段以真实构建、种子、精确节点、签名运行、覆盖及逐项义务对账关闭，保留真失败。
checkpoints:
  - id: CK-INPUT-KNOWN
    requirement: L2MB-CLOCK
    stimulus: 建立已知控制及非零载荷和回读历史。分开改变当前命令、载荷与反馈，观察沿间和下降沿，再给合格正沿。
    observation: t−、t+、下降沿后及沿间稳定快照中的 clock/reset、上游输入、五路命令载荷和回读、上游回读。ack 另记。
    comparison: 与输入驱动记录及已建立历史对照，区分可比较样本、未知历史和零拍旁路。仅描述本地端口特征。
  - id: CK-INGRESS
    requirement: L2MB-INGRESS
    stimulus: 非复位下比较命中 req=1、命中 req=0、越界 req=1、越界 all=1/req=0，控制签名不同。生产准入待确认。
    observation: t− 上游五个控制字段与 t+ 五路命令，另取沿间前后快照。
    comparison: 用输入历史区分 req 独立更新、控制捕获与保持。接受和释放由 OPEN-HANDSHAKE-01 承接。
  - id: CK-PAYLOAD
    requirement: L2MB-PAYLOAD
    stimulus: 有已知历史时比较 A=1 的四种使能与 A=0 的双高，另看相邻合格沿。双高等位型仅作探针。
    observation: t− 四项载荷及捕获条件，t+ 五路 BE、写数据和可见双地址。
    comparison: 用不同的输入签名区分整组更新、保持或分侧误采。目标实际消费待合同。
  - id: CK-NOACK
    requirement: L2MB-NOACK
    stimulus: 非复位且已采 req=1 后，保持五路 ack 连续全零，安排相邻合格沿及不合格对照。
    observation: 记录沿间 ack 与逐沿五路控制和四项载荷。
    comparison: 首次和连续第二次分别比较。端口覆写只作特征，逐操作完成与取消待握手及返回合同。
  - id: CK-DISPATCH
    requirement: L2MB-DISPATCH
    stimulus: 从已知历史扫五组两端。对 0x59 和 0x7f 分别重建单选且 req=1 的历史，再用 all=0、req=0 比旧控制保持及 req 下降，用 all=1 且任一使能高比越界广播捕获。用不同高低位签名及广播下 req 两值作对照。
    observation: t− 取当前输入和旧采样历史，t+ 取五路各九字段，另取沿间稳定快照。
    comparison: 用输入历史及逐路区间和切片表核对选路、门控及所有可见字段，含非选路 req、BE 和写数据。两码的保持和捕获均须逐字段比较。目标执行、副作用及精度由 OPEN-DOMAIN-01 等承接。
  - id: CK-ACK
    requirement: L2MB-ACK
    stimulus: 已采 req 两值下分别检查五路单高、全低、多高，含未选路、高低切换及广播单高。
    observation: 沿间及 t+ 观察当前与已采 req、五路 ack 和 mbist_ack。
    comparison: 区分实时或归约与门控，检查跨沿反馈。真实接受或广播完成保持 OPEN。
  - id: CK-RETURN
    requirement: L2MB-RETURN
    stimulus: 建立可区分的五码反馈历史，分别拿五组作沿前组选，含 0 到 1 和 1 到 0、广播及 A 取反对照。
    observation: t− 五路反馈及当前 A 和历史选择，t+ 五路命令与 256 位回读，另取沿间点。
    comparison: 由沿前输入历史区分旧组、新组、宽窄及保持。逐操作关联、有效及消费待合同。
  - id: CK-EMPTY
    requirement: L2MB-EMPTY
    stimulus: 先有命中历史，以 all=1 捕获越界码同时种入非零返回，随后对照 A=0 和 A=1。
    observation: t− 越界历史、当前控制及五路反馈，分别比较 t+ 上游回读。
    comparison: 区分非零保持与采零。非法处置、错误和取消由 OPEN-DOMAIN-01 与 OPEN-RESPONSE-01 承接。
  - id: CK-RESET
    requirement: L2MB-RESET
    stimulus: 建立非零历史，独立断言，稳定高时分别给 A=0 和 1，沿间释放并检查首沿。
    observation: t−/t+ 及独立复位事件的五路命令载荷、反馈和上游 ack/回读。
    comparison: 区分异步清零、复位抢占、回读更新/保持与释放无边沿。跨层取消与旧反馈隔离待合同。
  - id: CK-INIT
    requirement: L2MB-INIT
    stimulus: 对照捕获宏视图与原始条件块。仅在启动采样可隔离时观察复位预置高的冷启动。
    observation: 初始执行后、外部事件前的五路输出和 mbist_ack，记录 clock/reset，mbist_outdata 起始无判据。
    comparison: 分开核实 initial 与复位进程的写者。只有端口零值无法排除复位事件或后端默认值。
  - id: CK-DOMAIN
    requirement: OPEN-DOMAIN-01
    stimulus: 获取当前绑定的生产者映射后，比较许可发射与边界拒绝、相同低位不同高位的判别样本。
    observation: 在生产发射、目标接受和阵列效果点对照全宽输入与五路切片。
    comparison: 依独立地址/BE/阵列合同核对允许与禁发、高位误丢和非目标副作用。待补合同和目标观察。
  - id: CK-HANDSHAKE
    requirement: OPEN-HANDSHAKE-01
    stimulus: 合同取得后比较零反馈等待与合法进展，区分单目标及广播的部分与全部接受/完成。按合同给出合法重叠、容量边界及吞吐条件的对照历史。
    observation: 逐相位对照上下游 req/ack 及父级/目标的逐操作身份、接受、完成、撤回及释放事件。性能测量使用合同指定的起止事件。
    comparison: 按独立周期合同逐身份对账。依合同定义重建在途数、等待及吞吐，检验适用的上界或速率承诺。以目标事件判副作用，目前 OPEN。
  - id: CK-RESPONSE
    requirement: OPEN-RESPONSE-01
    stimulus: 合同允许时比较相邻跨组、有效零与空选择、正常消费与取消或错误。
    observation: 从目标有效反馈到上游实际消费逐身份追踪，同时记录各路回读、ack 及采样历史。
    comparison: 用独立数据及时序合同裁定每次交付或终态，排除旧值与重复消费，目前 OPEN。
  - id: CK-RESET-PROTOCOL
    requirement: OPEN-RESET-01
    stimulus: 比较合法冷启动、在途时复位与无复位对照，以及重启后带不同身份的首个结果。
    observation: 在合同指定断言、释放、旧操作终态与新操作消费点看本地端口及目标和父级记录。
    comparison: 向复位及接口负责人落实旧操作完成或取消、隔离及首有效窗口，目前 OPEN。
  - id: CK-BINDING
    requirement: OPEN-BINDING-01
    stimulus: 对照锁定派工与当前闭包，索取生成回执及实例连线，并以旧路径和捕获标签作非等价对照。
    observation: 在动态归因之前核查版本、RTL 指纹、顶层、全部端口及父子绑定。
    comparison: 需原始回执和实际连线逐路相符才能关闭。此项是系统证据准入条件。
  - id: CK-VERIFY
    requirement: OPEN-VERIFY-01
    stimulus: 取得可区分错误路径的独立判据后，在授权阶段组织合法刺激和正反对照。
    observation: 按各检查点相位收集本地字段与跨层事件，绑定当前构建、种子、精确节点和覆盖。
    comparison: 独立判据加实际比较、逐操作终态与覆盖对账才能关闭，目前 OPEN。
```

## 检查点判据与结清条件

下表补充 YAML 检查点，不增加执行信用。宽度缩写按上述实际端口表：`U.ctrl` = `mbist_array[6:0]` 与 `all/req/writeen/readen` 各 1 位；`U.pay` = `mbist_be[63:0]`、`mbist_addr[12:0]`、`mbist_indata[255:0]`、`mbist_addr_rd[12:0]`。`D.ctrl`/`D.pay` 分别为五路同名字段，按逐路声明宽度，合计 25/20 个输出；`D.ack` 为五个 1 位输入，`D.data` 为 256/148/148/148/148 位 `outdata`，`U.ack`/`U.data` 为 1/256 位。这里没有隐藏的接受、结果 valid 或 UID 等本地信号。所有相位同时保留相关的输入与实际输出快照，禁止根据 actual 反选预期；用输入历史记录作位值对照，不把 RTL 推断当成独立合同。

| 检查点 | 合法前提、相位及字段 | 判别性比较、局部记录条件和未结清义务 |
| --- | --- | --- |
| `CK-INPUT-KNOWN` | `clock/reset` 各 1 位。稳定已知的 `U.ctrl/pay`、`D.data`，先用可区分捕获建立历史；在 reset 低时独立改变三组输入，取沿间前后、下降沿稳定点与 t−/t+ 的 `D.ctrl/pay`、`U.data`。 | 在合格正沿看见不同新值是正对照；沿间/下降沿保持输入历史预期，排除组合旁路/错沿。未知历史不填零、不计比较，端口可控与采样无竞争不证明生产者时序合法。仅完成观察相位核对，协议约束待 `CK-RESET-PROTOCOL`、`CK-HANDSHAKE`。 |
| `CK-INGRESS` | 对照当前绑定的生产许可；缺合同仅做已知位型探针。非复位 t− `U.ctrl` 与已知旧控制，比较 t+ `D.ctrl`。既测命中合格，也使 `req` 在命中禁采、越界禁采两类沿分别翻转；广播单独激活用非零、可区分控制。 | 五路 `req` 比 t− 当前 bit，其余比捕获历史经掩码的独立字段签名，排除全组共享守卫。反向对照沿间变更而不捕获；每个相位逐字段比完才记录，不记接受、取消或释放，见 `CK-HANDSHAKE`。 |
| `CK-PAYLOAD` | 非复位且许可待 `CK-DOMAIN`。给 `U.pay` 每字段单独不同签名，双地址避免相同，t− 取 A 依赖输入及两使能，t+ 收 `D.pay` 和判别门控的 `D.ctrl`。 | 读单高仍换写字段、写单高仍换读地址，排除按使能分侧。双高、A=1 双低（控制动而载荷不动）、A=0 双高及相邻合格覆盖均保留。对禁止显示的地址只判掩码输出，另保持已知同路选中以确认地址保持，不由掩码零倒推寄存值。局部四项经各路可见位比较后记录；全宽需求、目标消费及副作用保持 OPEN。 |
| `CK-NOACK` | 已采 req=1，reset=0；t−/t+ 及沿间保持 `D.ack/U.ack` 全低，所有驱动反馈事件亦记账。相邻合格沿用不同控制及载荷，另插入不合格沿对照。新发射是否合法待合同。 | 时序重建区分首次覆写、连续第二次及保持；比较 `D.ctrl/pay`，两类字段均判别且均匹配才计该观察。任一反馈非零、req 或 reset 历史破坏要重建窗口；不合格沿打断连续计数，不表示超时、丢失、背压允许或旧事务取消，见 `CK-HANDSHAKE`、`CK-RESPONSE`。 |
| `CK-DISPATCH` | non-reset 已知入口历史。t− 取 `U.ctrl/pay`，t+ 和沿间取全部 45 个 `D.ctrl/pay`；五组上下界两侧换组，用端口表宽度。越界 0x59/0x7f 各有 all=0 旧控制与 all=1 捕获，含广播下 req 两值。 | 用逐路区间/切片表与输入历史比较不是物理 oracle。用使能与非零双地址区分组 0 的 array=0 和非选零；高低位不同签名，广播时路 0 双地址高位变化仅宽地址路可见，路 0 保留 BE/Data 高位而窄路不带。非选路仍比 req/BE/indata；不能省略这些字段。目标真正执行、非目标无副作用及截断合理性必须另证。 |
| `CK-ACK` | 初始 req 历史分别为 0、1，允许应答的路由与时机未定。固定 `U.ctrl` 或只沿间改当前 req/all/A，翻转 `D.ack`；取沿间和 t+ `U.ack` 和 `D.ctrl.req`。 | 全低、每路单高、多高、未选高、广播部分高均比。ack 同沿间升降排除寄存；保持单高跨入口覆写，再采 req=0 排除当前 req 直通；A 与读写使能另作非门控对照。单高或持续高只结清电平特征，不充当任一操作终态或多路完成，见 `CK-HANDSHAKE`。 |
| `CK-RETURN` | 五组沿前历史可重建，`D.data` 互异、路 0 高 108 位非零、窄路最高 bit 可置 1。t− 取 `D.data/D.ack/U.ack/U.ctrl` 与输入历史；t+ 对比 `D.ctrl/U.data`，反馈沿后再换一个签名。 | 五路均当旧组；0→1 与 1→0 排除取新组/残留宽位/符号扩展，已采广播仍仅取旧数组组，排除多路 OR 污染。A=1 且 readen=0/ack=0 与 A=0 且沿前 ack=1 对照排除额外/替代门控。反馈沿间无旁路。仅结清 256 位值比较，不按无 valid 推断可消费；逐操作归属、实际消费、错误或取消待 `CK-RESPONSE`。 |
| `CK-EMPTY` | 已知旧命中，以 all=1 捕获越界的正沿旧组送非零；D.ack 全低，D.data 路间不同且各非零。t− 重建 `U.ctrl` 和沿前空选，t+ 观察 `D.ctrl.all` 与 `U.data`，区分分发与回读。 | 先比播种沿仍为旧组非零，再先 A=0 保持、后 A=1 全 256 位零，各单独结算观测。all=0 越界不能构造新空选；已采 all=1 仍可广播。零与真实零数据同形，越界广播仅探针，不判失败响应、空队列或取消。 |
| `CK-RESET` | 已知非零的 `D.ctrl/pay/U.ack/U.data` 历史，clock/reset 各 1 位且断言释放避开时钟。分别取断言前后、稳定高下 A=0/1 的 t−/t+、释放前后及首个非复位正沿；同取 `U.ctrl/pay`、`D.ack/data`。 | 比全部 45 个下游字段与 ack 清零、返回不因断言改动。稳定高下 A=0 用旧非零对照保持；A=1 的路 0 签名区别旧值和当前命令组选路。释放无沿保持；首沿入口恢复但回读仍按沿前 array，若 req 重开且反馈残留，可能看到高 ack。异步效应与同刻 NBA 调度不混用。仅记录本地五类比较，旧操作终态、无泄漏及首有效消费由 `CK-RESET-PROTOCOL` 关闭。 |
| `CK-INIT` | 对照原始宏和捕获视图；若实际后端能隔离 initial 读到 reset=1 且在任何有效外部事件前观察，记录 `clock/reset`、`D.ctrl/pay/U.ack` 稳定点。`U.data` 未知历史不得假定 0。 | 静态对照条件化随机写与捕获视图；初始清零与独立 reset 边沿清零是不同写者。若后端缺可区分观测，零电平可能来自默认值或复位事件，标观测缺口，不能据此关闭动态初始化、首响应有效或取消；`CK-BINDING` 与 `CK-RESET-PROTOCOL` 承接。 |
| `CK-DOMAIN` | 待实际生产者编码、许可和锁定映射。比较许可/禁发及同低位不同高位，记录真实发射的 `U.ctrl/pay`、t+ `D.ctrl/pay`，以及合同接受相位的目标物理地址、BE、阵列效果。 | 独立映射和高位重构/无须该位的证据必须对实际消费者成立。禁发或未选路以目标事件证明无副作用，不以掩码零替代。所有适用操作依其协议结清；目前 OPEN。 |
| `CK-HANDSHAKE` | 待发射、稳定/撤回及目标合法响应合同。对照同样 ack 电平而历史不同、单路与广播部分/全部、等待/背压/相邻命令。按合同安排合法重叠以及容量和吞吐的边界对照。沿间和 t−/t+ 收 `U.ctrl/U.ack`、`D.ctrl/D.ack`，并记录合同定义的父级和目标事件。 | 按独立周期合同逐身份核对接受、等待、各目标完成及释放，记录允许撤回后的终态，并核对有无额外操作。以合同定义的接受和终态事件重建最大在途量，以规定的窗口和起止事件核对适用的等待上界和吞吐承诺。结束时对账全部已接受操作。合同和集成事件目前仍 OPEN。 |
| `CK-RESPONSE` | 待合法接受及并发/取消授权，比较正常/错误或取消、跨组和真零/空选。记录 t−/t+ 的 `D.data/D.ack/U.data/U.ack`、分发历史，再于合同定义的实际消费事件取父级/目标身份与结果。 | 独立参考给有效窗、数据精度与结果身份；逐身份区分应交付、错误、取消/重放，逐项结清并查无误配、旧结果或重复消费。端口无有效位或标签不豁免。目前 OPEN。 |
| `CK-RESET-PROTOCOL` | 待定义合法时钟复位序列。比较冷启、已有接受的在途操作时复位与无复位对照，释放后发不同身份；取 clock/reset、五路命令/反馈和上游 ack/data 的上述阶段快照及父级/目标事件。 | 依据独立复位合同对照每项旧操作完成或取消，无不允许的阵列副作用或旧消费；检查复位结束后首个实际有效结果的身份。只看清零、静默或采样值不能结清。目前 OPEN。 |
| `CK-BINDING` | 比对生成前后的 commit、DefaultConfig、闭包回执、实际宏和当前五路父子连线，声明表为 68 端口的精确位宽/方向。该点是运行前的静态准入，不设时钟采样。 | 原始回执比对当前指纹；排除 Generic 工具标签、旧父路径和任一路交换。只结清绑定证据，不替代操作接受或完成；后者由 `CK-HANDSHAKE` 等核对。目前 OPEN。 |
| `CK-VERIFY` | 待独立合同且接入真实观察点。按各点上述位宽和相位比合法历史与故意单项错误对照，绑定当前 RTL、构建、实际种子、nodeid 和同轮签名工件。 | 单项错误必须能被对应比较发现；逐操作交付/取消和无副作用守卫与本地比较分别对账。要求覆盖仍按原约定，不以命中、运行结束或已验收文档作结果。目前 OPEN。 |

## 来源与检查方案复核

已按当前 inventory 的两份物理文本逐段复核，原文逐行归属见 [原文映射](../verification/l2_cache_pipeline-line-map.md)。下表从检查点反查原文和要求，取设计文档（设）及质量复核（复）的主要条款；主来源缺失时另查派工/原始 RTL。候选路径的签名和相位可相互区分，不改变其证据级别。

| 组 / 要求 → 检查点 | 原文与核对结论 |
| --- | --- |
| `G-CAPTURE` / `L2MB-CLOCK` → `CK-INPUT-KNOWN` | 设 28、57、84、98、277、304、329。稳定已知是观测前提，正沿/下降沿/沿间是局部时序对照，不是生产协议。 |
| `G-CAPTURE` / `L2MB-INGRESS` → `CK-INGRESS`；`L2MB-PAYLOAD` → `CK-PAYLOAD`；`L2MB-NOACK` → `CK-NOACK` | 设 48、90、127–157、278–279、285、298、558–562，复 22–23。同一沿三类寄存条件不同，连续覆写两类字段均需比较；外部保持责任未定。 |
| `G-DISPATCH` / `L2MB-DISPATCH` → `CK-DISPATCH`，`OPEN-DOMAIN-01` → `CK-DOMAIN` | 设 159–181、280、293、345、379–433、572–576，复 24、47。两种越界码均从重建的单选历史对照保持和广播捕获，req 独立更新与 `CK-INGRESS` 交叉核对。掩码、可见切片和实际目标副作用分别取证。 |
| `G-ACK` / `L2MB-ACK` → `CK-ACK`，`OPEN-HANDSHAKE-01` → `CK-HANDSHAKE` | 设 28–29、49–50、90–94、183–197、281、294、310、346，复 25、48。分别观察组合电平、接受、归属、多目标完成及释放。最大在途量和吞吐需在合同规定的条件下按系统事件测量，端到端返回延迟还需 `CK-RESPONSE` 的有效与消费事件。 |
| `G-RETURN` / `L2MB-RETURN` → `CK-RETURN`；`L2MB-EMPTY` → `CK-EMPTY`；`OPEN-RESPONSE-01` → `CK-RESPONSE` | 设 50、199–213、282–283、295–296、347，复 26、49。回读取旧组，当前 A 仅触发；空选保持和采零均需已知非零历史；真零与无效不得用值区分。 |
| `G-RESET` / `L2MB-RESET` → `CK-RESET`；`L2MB-INIT` → `CK-INIT`；`OPEN-RESET-01` → `CK-RESET-PROTOCOL` | 设 51、215–229、284、297、348、445、489–491、628–632，复 27、50、54。补上独立冷启动路径，实际宏与首相位待证。稳定高取组 0 不是同刻 NBA 承诺，局部清零不证明系统取消。 |
| `G-BINDING` / `OPEN-BINDING-01` → `CK-BINDING` | 设 349、366–435、461–478、484–501，复 8–14、18、51、83。接受快照的指纹对上，派工 DefaultConfig 优先于捕获 Generic；实际生成收据及父级连接仍缺。 |
| `G-VERIFY` / `OPEN-VERIFY-01` → `CK-VERIFY` | 设 235、247–255、275–298、315–337、350–360，复 41、52、56–73、89–95。保留原件的 I/O mapping Pass、Testplan Review 和 Draft 状态。原件验收覆盖结构、精确端口、证据和复核记录。综合、仿真、回归、断言编译、formal 和 coverage 为原件的 Unrun 项。工程侧按各项实际回执及适用范围记录，沿用八个功能 COV 家族和原生覆盖目标。 |

**同段语义复核。** 设 98 的 A/新命令/旧组/实时 ack/复位事件/首次消费分别落在入口、分发、回读、ack、复位及协议点。设 177 的越界保持与广播捕获不合并，设 209 的空选、复位稳定期及零值语义分开；设 223 的释放无采样、沿前旧选择与同刻竞争分开。设 333/337 的多项属性和覆盖按相应检查点追溯，不把属性标题当作实现。复核 23 的外部稳定义务修订保留，复核 27 的裁剪结论只用于捕获视图。六项 OPEN 逐一核对到设 345–350、复 47–52 的承接方与关闭条件，未降为不适用或已通过。


## 2026-11-16 骨架记录（历史）

# L2Cache — Design spec

状态：草稿，待设计确认。基线：由工程 ucv.json 继承。

## 职责与上下游

TODO

## 接口、配置与合法输入

TODO

## 行为要求、时序与并发

为每条要求分配稳定 ID；记录 reset/redirect/异常及不变量。

## 依据与待确认问题

TODO：规格来源、设计 owner 与 review 结论。
## 切分与硬件绑定（2026-11-16）

逻辑身份：`mbist/l2_cache_pipeline`；生成 top：`L2Cache`。

源码位置：`utility/src/main/scala/utility/mbist/MbistPipeline.scala:164`。

实例样本：`XSTop.core_with_l2.l2top.inner_l2cache.mbistPl`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
