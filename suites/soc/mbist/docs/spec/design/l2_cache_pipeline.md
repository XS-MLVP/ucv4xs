
# l2_cache_pipeline 设计规格

## 版本、输入盘点和工程入口

本次对象为 `dut:mbist/l2_cache_pipeline`、Toffee DUT `l2_cache_pipeline`、RTL top `L2Cache`，固定基线为香山公开主线 `public-9b0eeb0a5` / `DefaultConfig`。根 `baseline.json` 登记的 commit 为 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`。`UTProject(inspect)` 与 `UTProject(scaffold)` 均成功，`ut_project/results/input_inventory.json` 记录唯一 RTL 输入 `inputs/rtl/L2Cache.sv`，当前实测 SHA-256 为 `7d2c08908fa43b56b22b5a3536163d64fbda7560e09cdd76338644a0ec031485`，共 340 个物理行。该文件由 CIRCT `firtool-1.162.0-param` 生成，只有一个 `module L2Cache`，没有 SystemVerilog 参数声明、子实例或 `` `include `` 依赖。

输入盘点中的 `documents` 为空，当前交付没有独立的接口、时序、物理映射或 MBIST 协议文档。`baseline.json` 只锁定对象、版本、RTL 指纹和历史来源，不能作为功能正确性的独立依据。因此下列局部行为关系均从当前 RTL 静态核对并标为 `inferred`；缺少生产许可、目标副作用、返回消费、复位隔离和父子绑定的系统义务保持 `open`，不冒充 `confirmed`。

工程采用既有 schema 2 布局：`workspace.json` 登记 `testbench=l2_cache_pipeline`、环境入口 `env/__init__.py`、测试入口 `tests`，设计与验证主规格分别为 `docs/spec/design/l2_cache_pipeline.md` 和 `docs/spec/verification/l2_cache_pipeline.md`。`ucagent-ut.yaml` 登记的受管构建配方为唯一源码 `inputs/rtl/L2Cache.sv`、`top=L2Cache`、`filelist=[]`、`include_dirs=[]`、`rtl_defines=[]`、`timing=false`、`jobs=2`、`build_timeout=14400`；运行登记 `ut_run_seed=1`、`ut_timeout=1800`。截至本阶段尚未执行构建、仿真、冒烟、功能回归或覆盖采集，不能用输入清单、历史规格或旧交付摘要证明这些活动已完成。

## previous_project 边界与节点对应

`previous_project/` 是本任务启动时提供的只读原交付参考，属于较早的 `public-292ba8ef6 / DefaultConfig` 基线，根 `baseline.json` 将历史结论记为 `INCOMPLETE`。其设计规格、验证规格、环境、检查器、模型、覆盖组、测试和 `delivery-summary.json` 可用来恢复场景意图和实现结构；历史文件哈希与 `baseline.json.prior_files` 一致，但历史运行节点指向旧绝对工作区，不得作为当前 RTL 的通过证据。任何被选用的资产都必须在 `ut_project` 内复制或重写后，对当前 RTL、当前构建和当前签名回执重新执行。

| 历史资产 | 可复用边界 | 当前基线的真实变更或待核实项 |
| --- | --- | --- |
| 设计/验证规格、原文行映射 | 可复用 7 个行为组、16 个 requirement/checkpoint 标识、8 个覆盖家族、场景意图和既有 `OPEN`；仅作候选需求来源 | 旧基线为 `public-292ba8ef6`，当前为 `public-9b0eeb0a5`；旧文档引用的外部来源不在当前 `inputs`，不能升级为 `confirmed` |
| `env/`、`conftest.py`、`model.py`、`checker.py`、`coverage.py` | 可复用端口宽度表、单一驱动、逐相位观察、事务完成守卫、独立固定向量返回模型及原生覆盖实现 | 当前 RTL SHA 为 `7d2c...1485`，旧规约记录的 RTL SHA 为 `b8e446...b237`，且生成器由 `firtool-1.149.0` 变为 `1.162.0`；公开工作区没有旧 RTL 字节，无法登记逐字节语义 diff，必须按当前 RTL 重审全部绑定与判据 |
| `tests/` 与历史 `delivery-summary.json` | 可复用测试场景名、固定向量和负对照设计，并保持旧场景 ID 到当前 scenario/checkpoint 的映射 | 当前没有复制或执行任何测试节点，原 nodeid 不能被新回执引用；后续须在当前 `ut_project/tests` 建立实际 nodeid，并逐项记录与历史函数/场景的对应关系 |
| 历史构建产物与签名回执 | 仅保留为历史来源和失败/不完整结论线索 | 当前 `ut_project` 没有合法构建包、当前全量或定向回执；不得沿用旧收据、旧原生库或旧覆盖结果判定当前基线 |

## 责任边界与主要风险

**设计意图与单位边界。** 从当前 RTL 的端口与寄存器关系看，本 DUT 位于上游 MBIST 控制器与五个下游 MBIST 目标之间，负责入口采样、分组分发、实时确认汇聚和回读选择。它不包含 MBIST 算法、L2 阵列、目标 SRAM 或系统调度逻辑。此意图来自静态结构核对，尚缺独立架构合同确认。单元验证可以在 68 个顶层端口上驱动上游、时钟/复位和五路目标反馈，但只能证明该固定顶层切片的可观察性质；父级绑定、物理阵列映射、目标实际接受/副作用、系统在途容量、返回有效与消费不能由端口零值或局部电平替代。

| 风险族 | 当前 RTL 候选观察 | 主要未证明责任 |
| --- | --- | --- |
| 入口采样 `inputs/rtl/L2Cache.sv#L117-L148,L194-L221` | 激活条件区分 `req` 的独立更新与控制/载荷的条件捕获；未被激活边沿保持旧控制，零 ack 不会冻结入口 | 上游合法编码、稳定窗口、等待/撤回规则，以及无确认覆写是否属于协议允许行为 |
| 五路分发 `inputs/rtl/L2Cache.sv#L159-L193,L294-L338` | 五组 array 闭区间、`all` 广播、逐路 array/地址/BE/写数据裁剪，以及非选路仍可见的 `req/BE/indata` | 物理目标映射、地址与 BE 单位、高位重构义务、越界/双使能处置和非目标无副作用 |
| 确认汇聚 `inputs/rtl/L2Cache.sv#L213,L289-L292` | 五路实时 ack 的 OR 经已采 `req` 门控，不按组、`all`、使能或复位稳定门控 | 哪一路可应答、ack 的归属和稳定规则、广播何时完成、何时可释放 |
| 回读路径 `inputs/rtl/L2Cache.sv#L159-L193,L222-L230,L293` | 上升沿按沿前 `array` 旧选择采样，无 `all` 扩选；窄路低 148 位为零扩展，`all=1` 且越界 array 时仍采零，非激活边沿保持 | 返回有效窗口、数据内容/高位精度、逐操作关联、错误/取消、实际消费与旧值隔离 |
| 复位与初始化 `inputs/rtl/L2Cache.sv#L194-L288` | 高有效异步复位清入口；回读寄存器没有复位分支；稳定高时正沿仍可按资格更新回读；宏条件初始化包含随机分支 | 合法时钟复位序列、复位期输入许可、旧操作终态、首个新消费，以及原生启动宏视图 |

**合法域与观察精度。** `array=0x00..0x58`、`all/req` 的组合、双读写使能、越界广播和复位期活跃输入在本阶段仅是端口位型分类，不是已经从生产者合同确认的合法事务域。每路 array、地址、BE 和写数据只能按实际导出宽度观察；非选路上的零可能来自门控，不应反推内部载荷被清零。缺少 visible valid、事务标签、消费回执、取消/错误码等端口不等于相应义务不适用，需在系统层补充可追溯观察并由负责人确认。

## 固定接口与观察口径

当前 `L2Cache` 声明共有 68 个顶层端口，其中 21 个输入、47 个输出，全部为 packed 位向量或标量，无 unpacked 端口。上游到 DUT 的 9 个命令/载荷字段为 `mbist_array[6:0]`、`mbist_all`、`mbist_req`、`mbist_writeen`、`mbist_be[63:0]`、`mbist_addr[12:0]`、`mbist_indata[255:0]`、`mbist_readen`、`mbist_addr_rd[12:0]`；DUT 返回 `mbist_ack` 和 `mbist_outdata[255:0]`。五路 `toNextPipeline_<i>_*` 的宽度如下，`i=0..4`：

| 路号 | 命中全宽 array 区间 | `array` 输出 | 两个地址输出（各自） | `be` 输出 | `indata` 输出 | `outdata` 输入 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | `00`–`10` | 5 | 9 | 64 | 256 | 256 |
| 1 | `11`–`22` | 6 | 13 | 8 | 148 | 148 |
| 2 | `23`–`34` | 6 | 13 | 8 | 148 | 148 |
| 3 | `35`–`46` | 7 | 13 | 8 | 148 | 148 |
| 4 | `47`–`58` | 7 | 13 | 8 | 148 | 148 |

记 `A = mbist_all | (mbist_req & hit(mbist_array))`，其中 `hit` 为当前位型在 `0x00..0x58` 闭区间内。`t-` 表示同一上升沿前已稳定的输入和此前已建立的历史，`t+` 表示 NBA 与组合传播稳定后的端口值；沿间点表示没有时钟事件时的稳定观察，下降沿另记但不触发采样过程。比较更新和保持前必须有可区分的已知历史，未知初始回读值不默认零。

## 当前 RTL 候选行为

1. 非复位正沿上，`req` 每沿无条件更新；仅当 `A=1` 时控制组 `array/all/writeen/readen` 一同更新。`A=0` 时控制保持但 `req` 仍可变化，因此五路会出现新 `req` 与旧控制并存。
2. 仅当 `A=1` 且当前 `readen|writeen=1` 时，BE、写地址、写数据和读地址四项整组更新；四种使能组合不做分侧采样，`A=1` 且双使能低时仅更新控制。五路 ack 不参与入口捕获或冻结。
3. 已采 array 先映射为五组闭区间，已采 all 为各路的扩展选择。未选路将 array、两个地址及读写使能置零，但五路 `req` 复制已采 `req`，五路 `be/indata` 仍按各自可见宽度输出。各路 array 和地址按上表截取低位。
4. `mbist_ack = reqReg & (D_0.ack | ... | D_4.ack)`。它组合响应五路实时 ack，并只受已采 `req` 门控；当前 `array/all/使能` 不参与，持续高 ack 可跨入口更新。
5. 回读仅在上升沿且 `A=1` 时更新，使用沿前已采 array 的旧组选择读取同一沿前的五路 `outdata`。路 0 保持 256 位，路 1–4 的低 148 位零扩展到 256 位；它不是按 `all` 对多路求和，也不要求 `readen` 或 ack。沿前 array 越界时结果全零，`A=0` 时保持。
6. 高有效 `reset` 异步清九个入口寄存器并使 `mbist_ack` 为低；`pipelineDataOutReg` 没有 reset 分支。复位稳定高时，对应上升沿仍可在 `A=1` 时按已清为 0 的旧 array 采路 0 反馈，`A=0` 时保持回读。复位释放本身不触发采样。
7. `initial` 初始化受 `ENABLE_INITIAL_REG_`、`RANDOMIZE_REG_INIT` 等宏控制。随机分支可写回读寄存器，只有外面的 `if (reset)` 分支清零入口字段；当前原生的真实宏视图与启动相位尚未实测。

上述行为全部是当前 RTL 的 `inferred` 局部刻画，不是已确认的系统规格。任何与独立负责人提供的接口合同冲突时，应保留两侧证据并确认，不能按 RTL 结果自动改平。

## 结构化需求与检查点

```yaml
kind: design
dut: l2_cache_pipeline
behavior_groups:
- id: G-CAPTURE
  behavior: 上游控制、载荷和已采 req 在不同准入条件下按相位采样或保持，并包含零 ack 下的连续覆写特征
  source: inputs/rtl/L2Cache.sv#L117-L221,L289-L292
  responsibility: 本层负责正沿采样与字段保持；上游负责合法发射与稳定窗口，下游负责接受、等待与拒绝
  requirements:
  - L2MB-CLOCK
  - L2MB-INGRESS
  - L2MB-PAYLOAD
  - L2MB-NOACK
- id: G-DISPATCH
  behavior: 已采 array 映射到五组目标，已采 all 扩展广播，并按各路宽度门控或切片输出
  source: inputs/rtl/L2Cache.sv#L159-L193,L294-L338
  responsibility: 本层负责端口可见选择和切片；父级与目标负责物理映射、地址与 BE 语义及实际副作用
  requirements:
  - L2MB-DISPATCH
  - OPEN-DOMAIN-01
- id: G-ACK
  behavior: 五路实时 ack 汇聚并由已采 req 门控，端到端接受与完成语义另行确认
  source: inputs/rtl/L2Cache.sv#L213,L289-L292
  responsibility: 本层负责组合电平；上下游与父级负责接受、归属、广播完成和释放
  requirements:
  - L2MB-ACK
  - OPEN-HANDSHAKE-01
- id: G-RETURN
  behavior: 按沿前旧组选择采样回读、零扩展窄路、空选择采零或保持，并向消费端交付结果
  source: inputs/rtl/L2Cache.sv#L159-L230,L293
  responsibility: 本层负责 256 位寄存值；目标和父级负责有效、关联、错误、取消及实际消费
  requirements:
  - L2MB-RETURN
  - L2MB-EMPTY
  - OPEN-RESPONSE-01
- id: G-RESET
  behavior: 异步入口清零、无复位回读路径、复位期间上升沿和宏条件初始化，以及系统级复位恢复
  source: inputs/rtl/L2Cache.sv#L194-L288
  responsibility: 本层负责局部寄存器后果；时钟复位源与父级负责序列、旧操作终态和隔离
  requirements:
  - L2MB-RESET
  - L2MB-INIT
  - OPEN-RESET-01
- id: G-BINDING
  behavior: 固定基线的生成闭包、实际宏、DUT 端口与父子和目标连接身份
  source: baseline.json#L2-L10
  responsibility: 集成负责人提供生成和连接原件；验证侧只核对当前可追溯指纹
  requirements:
  - OPEN-BINDING-01
- id: G-VERIFY
  behavior: 非 RTL 同源的独立判据、真实比较、完成义务和当前签名证据
  source: baseline.json#L1-L40
  responsibility: 设计与接口负责人提供独立判据；验证侧在当前基线执行并保留真实结果
  requirements:
  - OPEN-VERIFY-01
requirements:
- id: L2MB-CLOCK
  statement: 入口字段与回读寄存值仅在 clock 上升沿按各自条件更新，沿间与下降沿不产生组合旁路；复位响应由 L2MB-RESET 单列
  precondition: reset 为低且 clock 已知，比较前已建立可区分的输入或回读历史；生产合法稳定窗口另行确认
  observation: clock、reset、上游命令和五路反馈、五路 45 个下游字段、mbist_ack 与 mbist_outdata 的 t-、t+、下降沿后及沿间快照
  timing: 上升沿后的 NBA 和组合传播完成后观察；沿间改变输入不应立即改变寄存输出
  source: inputs/rtl/L2Cache.sv#L194-L230,L289-L293
  basis: inferred
  next_action: 取得当前实例的时钟与生产者稳定窗口合同后，以独立相位例和负对照复核并关闭；复位相位归 L2MB-RESET。
- id: L2MB-INGRESS
  statement: 非复位正沿无条件采 mbist_req；仅 A 为 1 时采 array、all、writeen 和 readen，否则控制保持
  precondition: reset 为低，输入位型与旧历史可区分；生产合法 array 和 all/req 组合仍待确认
  observation: 上游控制与五路 array、all、req、writeen、readen 的预期和实际值
  timing: 用 t- 当前 A 决定更新或保持，并于 t+ 比较各暂存历史的组合后果
  source: inputs/rtl/L2Cache.sv#L117-L148,L194-L213
  basis: inferred
  next_action: 上游负责人确认合法编码、发射与撤回规则后，以合法多拍历史和独立期望复核
- id: L2MB-PAYLOAD
  statement: 非复位正沿且 A 为 1 并任一读写使能为 1 时整组采 BE、写地址、写数据、读地址；否则四项保持
  precondition: 四项旧载荷历史已知，比较字段在被观察路有可区分可见位；双使能和对侧字段语义待确认
  observation: 上游四项载荷与五路 be、addr、indata、addr_rd，以及门控所选路的控制字段
  timing: t- 的 A 与读写使能决定 t+ 载荷；读单高仍替换写侧，写单高仍替换读地址
  source: inputs/rtl/L2Cache.sv#L194-L219
  basis: inferred
  next_action: 上下游确认读写组合、地址与掩码合同后逐字段复验
- id: L2MB-NOACK
  statement: 入口不读取五路 ack，连续合格正沿可在 ack 持续全低时分别覆写控制和载荷
  precondition: 不复位、已采 req 为 1 且目标 ack 持续全低，准备相邻可区分捕获和非合格断点
  observation: 五路 ack、mbist_ack 及两类的五路控制与可见载荷变化
  timing: 逐正沿比较首次、连续第二次和断点后重新开始的覆写序列
  source: inputs/rtl/L2Cache.sv#L194-L221,L289-L292
  basis: inferred
  next_action: 握手负责人确认零 ack 等待、合法覆写或背压规则；当前只作为端口特征
- id: L2MB-DISPATCH
  statement: 已采 array 按五组闭区间选择，已采 all 激活五路；各路按声明宽度切片，非分发路清 array、all、双地址和读写使能但保留 req、be 和 indata
  precondition: 已建立已知控制与载荷历史；越界、广播和高位精度是否合法由生产与消费者合同判断
  observation: 五路 array、all、req、writeen、readen、be、addr、indata 和 addr_rd 全字段及沿间保持
  timing: t+ 组合稳定后按新寄存历史读取，实时 ack 不直接改变分发
  source: inputs/rtl/L2Cache.sv#L159-L193,L294-L338
  basis: inferred
  next_action: 父级与五路目标提供物理映射、地址与 BE 语义和高位精度证据，再关闭系统分发义务
- id: L2MB-ACK
  statement: mbist_ack 等于已采 req 与五路当前 ack 之 OR 的逻辑与，不依赖当前 array、all、使能或目标选择
  precondition: 已采 req 的两种历史和五路 ack 电平可控；各目标应答许可仍待确认
  observation: 五路 ack、五路 req、当前 mbist_req 及 mbist_ack 的沿间与 t+ 值
  timing: ack 改变后在无时钟事件的稳定点响应，当前 mbist_req 改变需等采样沿或异步复位才影响门控
  source: inputs/rtl/L2Cache.sv#L213,L289-L292
  basis: inferred
  next_action: 上游和五路目标确认应答归属、稳定、广播完成及释放合同；电平正确不等于操作完成
- id: L2MB-RETURN
  statement: 回读在上升沿且 A 为 1 时按沿前已采 array 的旧组选路，路 0 全宽且路 1 至 4 零扩展，不按 all 多路求和且不由 readen 或 ack 门控
  precondition: 沿前 array 历史已知，五路反馈签名字段互异；返回有效、身份与消费时点尚未确认
  observation: 五路 outdata、ack、已采选择、当前 A、五路命令和 mbist_outdata 全 256 位
  timing: t+ 值由 t- 旧组与 t- 反馈决定；同沿新命令不改变本次旧组选择，沿间反馈不直通
  source: inputs/rtl/L2Cache.sv#L159-L230,L293
  basis: inferred
  next_action: 目标和上游提供有效窗口、数据内容、高位精度、逐操作关联和实际消费证据
- id: L2MB-EMPTY
  statement: 沿前 array 不命中五组时，A 为 1 令回读采全零，A 为 0 保持已知历史；该零值不编码空队列、错误或取消
  precondition: 先从已知命中历史构造空选择，比较保持前已有非零回读；构造越界选择可能仅由 all 激活可达
  observation: 沿前 array 与 all、当前 A、五路 outdata 及 mbist_outdata 的播种、保持和采零三点
  timing: 捕获越界值的当沿仍取旧组；下一次沿前才按空选择与 A 决定保持或清零
  source: inputs/rtl/L2Cache.sv#L117-L230
  basis: inferred
  next_action: 上游和目标确认越界处置以及有效零与无效值的区分方式
- id: L2MB-RESET
  statement: 高有效 reset 异步清九个入口寄存值并屏蔽 mbist_ack；回读没有复位分支，复位期间 A 为 1 的上升沿仍可按清后的路 0 历史采样，A 为 0 保持
  precondition: 建立已知非零入口与回读历史，复位断言和释放避开时钟竞争；复位期活跃输入合法性待确认
  observation: 断言前后、复位稳定高下的上升沿、释放前后和首个非复位沿的入口、五路输出、ack 与回读
  timing: 异步断言立即清入口，回读仅随时间沿资格改变；释放本身不发生采样
  source: inputs/rtl/L2Cache.sv#L194-L293
  basis: inferred
  next_action: 时钟复位源和父级提供复位序列、复位期输入限制、旧操作终态及旧反馈隔离合同
- id: L2MB-INIT
  statement: 当前 RTL 的 initial 区域受宏控制，随机初始化可写回读；reset 分支只显式清零入口，原生启动时实际生效的初始值尚需核验
  precondition: 明确当前 Verilator 构建宏、随机种子与首个外部事件；能够区分 initial 与 reset 边沿时才可判断启动路径
  observation: 预处理或宏视图、构建参数、startup clock/reset 和首个稳定快照中的入口与回读
  timing: 在首次有效外部事件前隔离 initial 写入；若首可见点已越过复位或时钟沿则保持观察缺口
  source: inputs/rtl/L2Cache.sv#L1-L45,L231-L288
  basis: inferred
  next_action: 构建后核对真实宏与原生初始化，必要时由生成负责人提供启动合同
- id: OPEN-DOMAIN-01
  statement: 当前实例的生产编码、物理目标、地址与 BE 单位、高位含义、读写双使能及越界处置尚未由独立合同确定
  precondition: 当前上游控制器与五路目标绑定已知，能够区分生产可达发射与仅端口可驱动的探针
  observation: 全宽上游命令、五路可见切片、父级映射及目标接受和物理副作用
  timing: 按生产许可、目标接受和实际效果相位判定，不能以局部切片零值替代
  source: previous_project/docs/spec/design/l2_cache_pipeline.md
  basis: open
  next_action: 请上游、五路目标和父级负责人提供当前基线的映射、单位、对齐、精度及非法输入合同
- id: OPEN-HANDSHAKE-01
  statement: 目标接受、等待稳定、ack 归属、广播完成、释放、最大在途量、等待上界和吞吐承诺尚未确定
  precondition: 当前实例真实发射许可与目标响应合同可用，并允许观察逐操作事件
  observation: 上游 req/ack、五路 req/ack 以及父级和目标的逐身份接受、完成、撤回与释放事件
  timing: 依据独立周期合同确定各事件相位及性能测量起止点
  source: previous_project/docs/spec/design/l2_cache_pipeline.md
  basis: open
  next_action: 请接口与集成负责人提供当前实例的 req/ack 周期协议、应答许可、广播完成和性能条件
- id: OPEN-RESPONSE-01
  statement: 回读有效窗口、逐操作身份关联、实际消费、真零、错误、取消和重放规则尚未确定
  precondition: 存在合同定义的合法接受操作，并能在父级或消费端观察身份与终态
  observation: 五路 outdata/ack、mbist_outdata/ack、分发历史、上游消费事件及目标数据生产事件
  timing: 按有效、消费、错误与取消的合同窗口核对，不以无 valid 的局部位值替代
  source: previous_project/docs/spec/design/l2_cache_pipeline.md
  basis: open
  next_action: 请目标、上游和父级负责人给有效性、数据、身份、消费及取消合同并提供合法观察路径
- id: OPEN-RESET-01
  statement: 合法冷启和运行中复位序列、复位期输入限制、旧反馈隔离、旧操作终态以及首个新消费尚未确定
  precondition: 存在为了避免同沿竞争而锁定的复位序列和当前实例的真实在途历史
  observation: 本地时钟复位与回读端口、目标取消或完成、父级在途身份和上游实际消费
  timing: 覆盖冷启、断言、稳定、释放、恢复及首个有效消费，不以入口清零代替系统取消
  source: previous_project/docs/spec/design/l2_cache_pipeline.md
  basis: open
  next_action: 请时钟复位源和集成负责人提供复位协议、允许输入窗口、旧反馈处置及在途终态
- id: OPEN-BINDING-01
  statement: 当前 RTL 指纹和顶层声明可核对，但当前 commit 与 DefaultConfig 的原始生成闭包、实际宏以及父子五路绑定尚未独立确认
  precondition: 取得与 public-9b0eeb0a5 和当前 RTL SHA 绑定的生成及集成原件
  observation: commit、DefaultConfig、生成选项、闭包文件、实际宏、全部 68 端口及父子连接
  timing: 在任何动态归因前完成静态准入，不接受历史实例路径或旧收据替代
  source: baseline.json#L1-L10
  basis: open
  next_action: 请集成负责人提供当前基线的生成回执、宏配置和逐路父子绑定表
- id: OPEN-VERIFY-01
  statement: 当前尚无独立功能 oracle 已批准的动态证据，RTL 同源候选、旧项目 PASS 或本规格均不能支持硬件通过
  precondition: 获得适用范围明确的独立判据和合法观察点，并在当前受管构建上执行
  observation: 当前 RTL、构建、种子、精确 nodeid、真实比较、完成义务、失败波形和同轮覆盖
  timing: 运行前冻结预期与受影响范围，运行后按原始证据复核而不覆盖历史
  source: baseline.json#L39
  basis: open
  next_action: 取得并登记独立 oracle 或经确认的协议参考后，在当前基线执行成对正反对照与全量回归
checkpoints:
- id: CK-INPUT-KNOWN
  requirement: L2MB-CLOCK
  stimulus: 建立已知命令、非零载荷和回读历史，在复位低时分别于沿间、下降沿和合格正沿改变上游、反馈与载荷
  observation: clock、reset、上游输入、五路命令载荷和反馈、mbist_ack、mbist_outdata 的 t-、t+、下降沿及沿间快照
  comparison: 与输入历史核对沿间/下降沿无组合旁路及合格正沿后的更新或保持；未知历史不参与判定。完成义务：采齐计划相位快照并逐项完成比较，未采或未知历史保留缺口，且不据此声称生产合法时序。
- id: CK-INGRESS
  requirement: L2MB-INGRESS
  stimulus: 比较命中 req=1、命中 req=0、越界 req=1、all=1 且 req=0 的控制签名，并安排沿间变化对照
  observation: 五路 req、array、all、writeen、readen 与上游当前输入
  comparison: 以 t- 当前 A 和旧控制历史核对 req 独立更新及控制捕获/保持，并验证五路后果一致。完成义务：四类准入对照与沿间保持均实际比较；越界、广播和无确认组合仅记端口特征，生产合法性仍归 OPEN-DOMAIN-01。
- id: CK-PAYLOAD
  requirement: L2MB-PAYLOAD
  stimulus: 建立已知载荷，比较 A=1 下四种读写使能、A=0 双高及相邻合格沿，输入四字段均可区分
  observation: 五路 be、addr、indata、addr_rd 与门控相关的五路控制
  comparison: 用输入历史核对四字段整组更新、保持及是否错误分侧捕获，逐可见位比较；掩码零不证明内部清零。完成义务：四种读写使能、A=0 双高和相邻合格沿均比较，字段裁剪不可见位不补零推定，合法性待独立合同。
- id: CK-NOACK
  requirement: L2MB-NOACK
  stimulus: 保持已采 req=1 且五路 ack 连续全零，安排首次、连续第二次合格捕获及不合格断点
  observation: 沿间 ack 与逐沿五路控制、可见载荷及 mbist_ack
  comparison: 比较首次、连续第二次与不合格断点后的控制/载荷覆写或保持，并核对 mbist_ack 与全零 ack。完成义务：完整覆写序列均实际采样比较；仅形成候选端口特征，零 ack 等待、背压和操作完成不得由此关闭。
- id: CK-DISPATCH
  requirement: L2MB-DISPATCH
  stimulus: 扫描五组两端和高低位别名，重建单选后分别给越界保持与 all 广播，并在广播下比较 req 两值及不同载荷切片
  observation: t+ 及沿间五路九个字段的全部可见位与上游输入历史
  comparison: 按五组候选区间与位宽逐路比较全部可见字段，区分选中、非选、广播、越界保持和沿间稳定。完成义务：五组两端/别名、广播与 req 两值均比较；非选路保留 req/BE/indata 与清零字段不得混淆，物理副作用和高位精度仍归
    OPEN-DOMAIN-01。
- id: CK-ACK
  requirement: L2MB-ACK
  stimulus: 在已采 req=0 与 1 的历史下，分别给五路 ack 全低、单高、多高和全高，并在沿间改变当前 A、req 与使能
  observation: 五路 ack、五路 req、当前 mbist_req 和 mbist_ack
  comparison: 核对 mbist_ack 为已采 req 与五路实时 ack OR 的逻辑与，比较沿间响应及对当前 A/req/使能的独立性。完成义务：req 两历史×ack 全低/单高/多高/全高和沿间变化全部比较；高电平不当作接受、广播完成或释放。
- id: CK-RETURN
  requirement: L2MB-RETURN
  stimulus: 为五组旧选择建立互异反馈，含路 0 高 108 位与窄路最高位，覆盖 0 与 1 的双向切换、广播、readen=0 和 ack=0
  observation: t- 五路 outdata、ack、已采 array 和 A；t+ 新命令与 mbist_outdata 全 256 位；沿间反馈保持
  comparison: 按 t- 旧组、t- 五路反馈和当前 A 比较完整 256 位，覆盖窄路零扩展、广播不求和、无 readen/ack 门控与沿间不直通。完成义务：路 0–4、双向切换、广播、readen=0 和 ack=0 均逐位比较；有效、身份和实际消费仍归
    OPEN-RESPONSE-01。
- id: CK-EMPTY
  requirement: L2MB-EMPTY
  stimulus: 从命中历史出发以 all=1 捕获越界 array，先用旧组种入非零回读，再分别给 A=0 保持和 A=1 采零
  observation: 越界历史、当前控制、五路 outdata、ack 与 mbist_outdata 的三阶段值
  comparison: 比较已知非零播种、A=0 保持和 A=1 采零三点，并确认越界捕获沿仍使用旧组。完成义务：三点与越界历史均实际比较；全零只记位值，不编码空队列、错误或取消。
- id: CK-RESET
  requirement: L2MB-RESET
  stimulus: 建立非零入口和回读历史，在时钟间隙断言 reset，在稳定高下分别给 A=0 与 A=1 正沿，再沿间释放并检查首沿
  observation: 断言前后、稳定高沿前后、释放前后和首恢复沿的 entry、五路字段、mbist_ack 与 mbist_outdata
  comparison: 区分异步入口清零、回读在稳定高下保持或按资格采样、mbist_ack 屏蔽、释放无边沿及首恢复沿。完成义务：断言前后、稳定高 A=0/1 正沿、释放和首恢复沿均比较；系统取消与旧操作终态仍归 OPEN-RESET-01。
- id: CK-INIT
  requirement: L2MB-INIT
  stimulus: 核对实际构建宏、随机种子和预处理视图；仅当能在任何外部边沿前隔离 initial 时观察不同 reset 初值
  observation: 启动宏视图、clock/reset 与首个稳定点的入口、五路输出、ack 和回读
  comparison: 比较构建宏视图、实际随机种子和首个稳定点，区分 initial 随机写、reset 写与后端默认值。完成义务：仅当首个外部事件前可隔离 initial 才关闭；否则记录未观察，不把回读默认为零。
- id: CK-DOMAIN
  requirement: OPEN-DOMAIN-01
  stimulus: 取得生产合同后，对许可与禁发编码、同低位不同高位、单使能与双使能及边界地址构造合法对照
  observation: 全宽上游字段、五路可见切片、父级物理映射和目标接受及阵列副作用
  comparison: 按独立映射逐项比较正确目标、可见精度、双使能/越界处置和非目标无副作用。完成义务：当前合同缺失，保持 OPEN；取得当前基线合同后，须逐字段结清合法与禁发编码及副作用。
- id: CK-HANDSHAKE
  requirement: OPEN-HANDSHAKE-01
  stimulus: 合同确认后比较等待进展、单选与广播部分及全部完成、合法覆写或撤回、容量边界和吞吐条件
  observation: 上游与目标 req/ack、父级和目标的逐身份接受、完成、释放事件及合同定义性能点
  comparison: 按独立周期合同逐身份核对接受、等待、广播部分/全部完成、释放、容量与性能点，确认无误接受、遗漏、重复或额外副作用。完成义务：当前合同缺失，保持 OPEN；取得合同后所有已接受操作均须结清。
- id: CK-RESPONSE
  requirement: OPEN-RESPONSE-01
  stimulus: 合同允许时比较相邻跨组、有效真零、正常、错误、取消和重放，并用不同身份覆盖并发
  observation: 五路 outdata/ack、mbist_outdata/ack、目标数据生产点、父级身份和上游实际消费
  comparison: 按独立数据/有效性合同逐身份比较完整结果和允许终态，排除旧值、错配、重复消费与禁止副作用。完成义务：当前合同缺失，保持 OPEN；取得合同后正常、真零、错误、取消、重放和并发均须实际比较并结清。
- id: CK-RESET-PROTOCOL
  requirement: OPEN-RESET-01
  stimulus: 合同确认后比较合法冷启、在途复位与无复位对照，以及释放后不同身份的首个新操作
  observation: 复位各相位的本地端口、目标完成或取消事件、父级在途集合和上游消费记录
  comparison: 核对每个旧操作最终处置、旧反馈隔离、新操作首个有效结果及禁止阵列副作用。完成义务：当前合同缺失，保持 OPEN；取得合法复位序列与集成观察后，冷启、在途复位和释放后新身份均须结清。
- id: CK-BINDING
  requirement: OPEN-BINDING-01
  stimulus: 对照 public-9b0eeb0a5 / DefaultConfig 的原始生成闭包、当前 RTL、实际宏与父子连接，并用旧基线作负对照
  observation: 生成回执、输入指纹、68 个端口和五路父子接线表
  comparison: 只有当前 commit/config 的原始生成闭包、宏、68 端口与五路父子接线逐项一致才可关闭；旧基线仅作负对照。完成义务：当前原件缺失，保持 OPEN；本项不授予任何动态行为信用。
- id: CK-VERIFY
  requirement: OPEN-VERIFY-01
  stimulus: 独立判据获批后，为每类关键规则准备正例和可区分单项错误对照，再在真实 DUT 上执行定向与全量
  observation: 当前构建、实际种子、精确 nodeid、输入历史、完整输出比较、完成义务、失败证据和同轮覆盖
  comparison: 逐要求核对独立 oracle、真实比较、完成义务、同轮覆盖及失败证据，保留 FAIL/ERROR/XFAIL/SKIP/UNCERTAIN。完成义务：当前独立判据与动态证据缺失，保持 OPEN；取得 oracle 后须在当前受管构建执行正反对照并逐项签核。
```

## 覆盖目标与退出约定

**功能覆盖。** 沿用历史 8 个功能家族 `COV-INGRESS`、`COV-PAYLOAD`、`COV-DISPATCH`、`COV-ACK`、`COV-RETURN`、`COV-EMPTY`、`COV-RESET` 和 `COV-NOACK`，保留原端点、别名、分组广播、req/ack 组合、旧组宽窄切换、空选择、复位相位及连续无 ack 覆写等分箱和关键交叉。`COVERAGE-POLICY.json` 要求每个正权重 cover group、point 和 cross 的默认目标为 100%；不得删除分箱、降低目标或把端口探针改记为已确认合法域。到达一个 bin 只说明观察命中，必须同时有独立预期、完整字段比较和完成义务才可作为验证信用。

**原生覆盖。** `COVERAGE-POLICY.json` 的正式目标为原始行覆盖不低于 99%、分支覆盖不低于 99%、toggle 覆盖不低于 90%，三者必须全部采集并报告原始与有效值。用户另行规定最终原始行覆盖率必须严格大于 60%；这是不可绕过的下限，不会替代或放宽 99/99/90 和功能 100% 目标。零点应逐选择器区分缺要求、缺用例、缺观察、漏比较或有独立依据的不适用；`optional` 保留在分母中，未证明的 `gap` 即使总比例达标也阻塞硬件通过。

**报告交付与硬件通过分别判定。** 报告交付允许如实给出 PASS、FAIL、ERROR、XFAIL、SKIP、UNCERTAIN、未运行和不可观察项，并说明 OPEN、缺口、承接方及下一动作；真实失败必须保留和归因，设施错误应先修复，不能靠豁免或改写旧收据取得绿色。硬件通过则要求当前基线具备可追溯受管构建、冒烟、定向和稳定全量执行，全部必验行为使用合法输入、独立 oracle、真实比较和完成义务结清，所有功能与原生目标及零点审阅满足，并且不存在未关闭的必验 OPEN、未解决失败或未确认关键条件。单凭当前阶段输入盘点或静态 RTL 候选不能判硬件 PASS。

**退出条件。**

1. 当前阶段只交付经过工具确认的输入盘点与本设计规格；构建、环境、覆盖和动态验证由后续独立阶段完成，本阶段不提前声称通过。
2. 后续必须使用本工作区新结果目录完成受管构建和验证；历史回执、原生库和旧节点只能用于映射参考。
3. 对每条 `inferred` 要求，在独立合同缺失时最多形成有边界的局部端口特征证据，不能自动成为生产合法或硬件通过结论。
4. 六个 `open` requirement 的关闭条件必须由相应负责人提供版本锁定的源资料或可追溯集成观察；未关闭时必须在最终结论中保持 OPEN/INCOMPLETE。
5. 若最终执行未达到原始行覆盖严格大于 60% 或正式 99/99/90/功能 100% 目标，应如实报告未达目标并给出精确缺口，不得通过降低门槛、删 bin、扩大豁免或以 DUT 自证消除问题。

## 待确认事项与承接

当前输入没有独立 MBIST 接口合同，以下事项不能从当前 RTL 或旧项目推导为已确认要求：

| 标识 | 缺失资料与影响 | 责任方和关闭材料 |
| --- | --- | --- |
| `OPEN-DOMAIN-01` | 生产合法 array/all/req、双使能、越界规则及物理地址/BE/高位精度未知 | MBIST 上游、五路目标和父级负责人提供当前基线映射、单位、边界与独立样例 |
| `OPEN-HANDSHAKE-01` | 不能仅凭 ack 电平判定接受、背压、广播完成、释放、容量或吞吐 | 上下游与集成负责人提供 req/ack 周期协议、逐路许可、完成规则与性能条件 |
| `OPEN-RESPONSE-01` | 返回有效、数据身份、真实零、错误、取消、重放和实际消费未知 | 目标、上游和集成负责人提供有效性/数据合同、逐身份消费观察及取消规则 |
| `OPEN-RESET-01` | 复位序列、复位期许可、旧反馈隔离、旧操作终态和首个新消费未知 | 时钟复位源及集成负责人提供复位合同和在途操作及消费证据 |
| `OPEN-BINDING-01` | 当前基线仅有 RTL 指纹和顶层声明，缺原始生成闭包、实际宏与父子连线 | 集成负责人提供绑定到 `public-9b0eeb0a5` / `DefaultConfig` 的生成与连接原件 |
| `OPEN-VERIFY-01` | 尚无经独立确认的完整 oracle 和当前动态签核 | 设计与接口负责人提供可判别参考；验证侧在当前基线实施执行、反例与证据审查 |

这些缺口不阻止后续先复用候选环境、模型、检查器和覆盖定义并按当前 RTL 完成受管构建与局部端口验证；但任何未获独立依据的适用性判断都必须继续保持 `inferred` 或 `open`，不能因测试通过而自动关闭。
