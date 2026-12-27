
# sink_c 设计规格

## 阶段范围

本文件记录阶段 0 的输入盘点、验证对象与退出约定，不提前宣称任何硬件行为已经通过。当前对象为 `l2/sink_c`，原生 top 为 `SinkC`，目标基线为 `public-9b0eeb0a5`（commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`）的 `DefaultConfig`。工程入口为 `ut_project`，testbench 为 `sink_c`，`bench=.`，测试根为 `ut_project/tests`，fixture 为 `ut_project/conftest.py`，环境入口为 `ut_project/env/__init__.py`。

本轮 `UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，现有 `ut_project/results/input_inventory.json` 与返回的三份 RTL、哈希、工程入口和规格路径一致。没有可引用的独立设计说明或协议文档，因此当前 RTL 只能产生 `inferred` 候选，协议语义和跨模块义务保持 `open`，不得写成 `confirmed`。

本阶段只完成输入准备与范围约定，不实现全量用例，不构建或运行 DUT，也不把历史 `PASS` 当作本轮证据。硬件通过和验证报告交付分别定义于“覆盖目标与退出约定”。

## 输入与版本

| 资料 | 已核对内容 | 证据边界 |
| --- | --- | --- |
| `baseline.json` | 当前 DUT 为 `l2/sink_c`，top 为 `SinkC`，commit 为 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，配置为 `DefaultConfig`；记录三份 RTL 的 SHA-256；记录 `prior_task=task-000086`、`prior_verdict=PASS` 和 `prior_files` 哈希 | 这是当前基线和历史来源的确认输入。历史 verdict 只用于追溯，不构成当前构建、功能或覆盖证据 |
| `COVERAGE-POLICY.json` | `rtl_files=3`，`rtl_physical_lines=5429`；原生目标为 line 99%、branch 99%、toggle 90%；正权重功能 cover group、point、cross 默认 goal 为 100%；必验场景与缺口审阅不缩减 | 这是本轮覆盖合同的独立输入。任务要求的最终原始行覆盖率严格大于 60% 是最低门槛，不是对 99/99/90 的替代或放宽 |
| `inputs/rtl/SinkC.sv` | SHA-256 `53e8db21d765c76f824df38ef430753ba37e1db8071902cf8bb70d6baa622036`，3115 行；声明 `module SinkC` 于第 46 行，实例化 `TwoLevelRRArbiter_17 taskArb` 于第 2585 行 | 当前快照的 RTL 来源，不是独立协议依据 |
| `inputs/rtl/FastArbiter_37.sv` | SHA-256 `94f51089b8e9b9bb57c48b3b1a9ba0d8f6affdac6fb2a9799c1edd2c95a3a4ee`，652 行；声明 `module FastArbiter_37` 于第 46 行 | 当前闭包中的叶级仲裁实现 |
| `inputs/rtl/TwoLevelRRArbiter_17.sv` | SHA-256 `da7b8ab025d90e41cbec25bad42a7ee31692e3d09e6a10dadd4a2def44c4bfe7`，1662 行；声明 `module TwoLevelRRArbiter_17` 于第 46 行，实例化两个 `FastArbiter_37` | 当前闭包中的两级轮询仲裁实现 |
| `ucagent-ut.yaml` / `.ucagent/runtime_config.json` | 登记 `source_file=inputs/rtl/SinkC.sv`、`top=SinkC`，附加依赖 `inputs/rtl/FastArbiter_37.sv` 和 `inputs/rtl/TwoLevelRRArbiter_17.sv`；`jobs=2`、`timing=false`、`build_timeout=14400`、无宏和 include 目录；测试 seed=1、workers=1、timeout=1800、启用 reference model 与原生覆盖、禁用 mock | 这是后续受管构建和运行的登记配方，不是已执行构建或测试的证据 |
| `previous_project/` | 只读历史交付参考，来自 `public-292ba8ef6`；其设计规格、验证规格、纯模型、checker、coverage 与测试文件可定位；抽样文件的 SHA-256 与 `baseline.json.prior_files` 对应 | 只能复用结构、场景思路和候选判据。不得复制其旧运行收据、旧构建包、旧覆盖或旧结论来证明新基线 |

三份当前 RTL 合计 `3115 + 652 + 1662 = 5429` 物理行，与 `COVERAGE-POLICY.json` 一致。三份文件均没有可覆盖的 `parameter` 或 `localparam` 声明；`SinkC` 当前接口为 75 个输入端口、115 个输出端口，共 190 个端口。

## 与历史参考的差异

`previous_project` 的历史规格标为 `public-292ba8ef6`，`baseline.json` 记录当前 `public-9b0eeb0a5` 基线、`prior_task` 与历史文件哈希。`previous_project` 中没有历史 RTL 字节，工作区也没有旧 RTL 文件，因此本阶段不能伪造逐字节 RTL diff；只能以当前三份 RTL 重新核对结构，并登记坐标变化和需在后续阶段复验的节点对应。

| 项目 | 历史规格记载 | 当前 RTL 实测 | 处置 |
| --- | --- | --- | --- |
| 物理行规模 | 历史设计规格记载 5502 行 | 当前三文件共 5429 行 | 基线发生真实变化；旧行号和旧节点映射不得直接复用 |
| `SinkC.taskArb` 实例 | 历史规格约第 2595 行 | 当前第 2585 行 | 后续逐行审阅和静态分析必须使用当前行号 |
| `SinkC` 输出赋值区 | 历史规格约第 3102 至 3126 行 | 当前第 3089 至 3113 行 | 当前端口赋值和组合输出需重新核对 |
| `TwoLevelRRArbiter_17.highArb` | 历史规格约第 1114 行 | 当前第 1084 行 | 两级仲裁内部映射需重新核对 |
| `FastArbiter_37` 轮询状态复位 | 历史规格约第 360 至 368 行 | 当前第 361 至 369 行 | 复位状态需以当前源码和本轮波形重新取证 |

当前静态复核仍观察到相同的顶层端口族、4 个物理槽、16 路 MSHR 状态、98 个任务 payload 端口、两级轮询仲裁和三文件实例层次；这些只是当前 RTL 的结构事实，不证明历史模型或旧用例在新基线上语义等价。后续阶段必须把旧节点、旧场景和旧覆盖选择器映射到当前 RTL，并对行为变化或不可证明的差异重新运行；历史 `PASS` 的 225 条用例只作为参考记录保留。

## DUT、参数与结构

当前快照没有可覆盖的 SV 参数，`DefaultConfig` 的作用由提交给本任务的生成 RTL 固定下来。叶级常量与结构如下：

- 数据路径：每拍 256 bit（32 字节），两拍组成 512 bit（64 字节）；四个物理槽，槽索引 2 bit；地址 48 bit。
- 地址投影：任务输出使用 `set=address[17:8]`、`tag=address[47:18]`、`off=address[5:0]`；`address[7:6]` 没有直接出现在任务字段中。`io_resp_*` 只输出 10 bit set 和 30 bit tag。
- 任务路径：`SinkC` 例化 `TwoLevelRRArbiter_17 taskArb`；后者例化 `FastArbiter_37 lowArb` 和 `highArb`，分别处理槽 0/1 与槽 2/3。两级仲裁共享 `clock`、`reset` 和目标 `io_task_ready`。
- MSHR 路径：16 路 `io_msInfo_0..15`，每路含 `valid`、`set`、`reqTag`、`blockRefill`；refill 写通知为 8 bit ID 和 512 bit 数据，当前 ID 的高 4 位为 0，低 4 位由命中掩码组合产生。
- 任务 payload：`io_task_valid` 加 98 个 `io_task_bits_*` 端口。主投影字段包括 `channel`、`set`、`tag`、`off`、`opcode`、`param`、`size`、`sourceId`、`bufIdx`、`denied`、`corrupt`、`wayMask`；其余公开字段必须按端口全宽检查，不能因为 RTL 中常零或未使用就自动忽略。

当前 RTL 中可定位的结构性事实（均为 `inferred`）：

- `SinkC.sv:248-251` 以 `opcode[0]` 和 `size` 译码双拍属性，`last = r_counter | ~r_beats1`。
- `SinkC.sv:516-521,582` 由描述符有效位和两路拍有效位合成占用，再与 `opcode[1]`、`r_counter` 一起形成 `io_c_ready`。
- `SinkC.sv:636-906` 的异步复位清除 `r_counter`、数据槽、拍有效位、任务描述符和任务有效位；`SinkC.sv:1880-1902` 的读回和 refill 元数据流水寄存器不在该异步复位块内。
- `SinkC.sv:1817-1836` 在目标接受时清除对应任务有效位，并可在同一沿登记新描述符；同槽清写与置位的关系必须由后续动态实验确认。
- `SinkC.sv:1841-1896` 在目标接受 opcode 7 任务且任一 MSHR 路满足键和 `blockRefill` 时登记 refill 通知，并捕获被选中槽的数据。
- `SinkC.sv:3095-3113` 组合输出 probe 响应、release 写、两半回读和 refill 写通知；其中 probe、release 和回读没有对应的 ready/ack 端口。

## 可观察接口与采样约定

| 端口族 | 方向与宽度 | DUT 侧职责与观察点 | 对端承接 |
| --- | --- | --- | --- |
| `clock`, `reset` | 输入各 1 bit | 上升沿采样；`reset` 高有效，主状态使用异步复位 | 系统负责合法复位窗口、在途取消和跨代际屏蔽 |
| `io_c_*` | `ready` 输出 1 bit；`valid` 输入 1 bit；`opcode`/`param`/`size` 各 3 bit，`source` 8 bit，`address` 48 bit，`data` 256 bit，`corrupt` 1 bit | 组合产生 `ready`；在 `valid && ready` 的上升沿接受一拍并更新拍史、槽数据和任务描述符 | C 生产者负责合法编码、阻塞保持、跨拍控制和身份一致性 |
| `io_task_*` | `ready` 输入 1 bit；`valid` 输出 1 bit；98 个 payload 输出 | 从候选槽经两级仲裁产生 valid/payload；在 `valid && ready` 的上升沿交接描述符并释放槽 | 任务消费者负责 ready、停顿、排序、进展及字段的实际消费 |
| `io_resp_*` | `valid`、`set`、`tag`、`opcode`、`param`、`last`、`denied`、`corrupt` 共 8 个输出 | 对非任务 C 拍产生当拍组合响应通知 | 响应消费者负责采样窗口、目的识别和身份补足；叶级无 ready/ack |
| `io_releaseBufWrite_*` | `valid` 输出 1 bit，512 bit 数据输出 | 对 opcode 5 末拍组合产生 release 写通知，并拼接当前拍与已保存的低半 | 父层 release 缓冲负责目的、采样和实际写入；叶级无 ready/ack |
| `io_bufResp_data_0/1` | 两个 256 bit 输出 | 由任务接受驱动的读回流水；当前没有独立 valid 端口 | 读消费者按接受历史与约定窗口配对；叶级无法单独证明有效和实际消费 |
| `io_refillBufWrite_*` | `valid` 输出 1 bit，`id` 8 bit，512 bit 数据输出 | 任务接受后登记 refill 通知、匹配 16 路 MSHR 状态并输出槽数据 | refill 缓冲和 MSHR 生产者负责 ID 生命周期、目的和实际写入 |
| `io_msInfo_0..15_*` | 16 路，每路 `valid` 1、`set` 10、`reqTag` 30、`blockRefill` 1，共 64 个输入 | 在任务接受沿使用实时状态匹配选中任务的 set/tag 和 refill 资格 | MSHR 提供者负责状态有效期、分配互斥和命中组合语义 |

统一采样约定：`N-` 表示上升沿 N 前的稳定组合快照，`N+` 表示该沿更新后的稳定快照；只有 C 的 `valid && ready` 和任务的 `valid && ready` 在对应上升沿记账。probe 和 release 在 N- 观察，refill 写通知在任务接受沿后的 N+ 观察，回读数据按接受后的约定窗口观察。无效周期的 payload 不形成事务判定；复位边界、取消和迟到响应必须单独保留。

## 责任边界

本层 `SinkC` 负责：C 入口准入与接受计数、两拍数据归属和槽占用、四槽描述符登记、两级轮询选择、任务字段投影与错误位映射、非任务组合响应、release 两半拼接、任务接受后的两半回读、refill 键匹配与写通知、主状态复位。

不由本层单独证明的部分：

- C 生产者的 opcode/size/param 合法域、地址单位和地址对齐、`source` 含义、阻塞保持范围、跨拍不交织和控制字段一致性。
- 任务消费者的 `io_task_ready` 生成、停顿保持、公平性、进展上界、地址重拼、元数据语义、错误字段含义以及接受后的后继调度。
- 响应消费者、release 缓冲和 refill 缓冲的实际采样、目的选择、写入提交、取消屏蔽和连续有效周期处理。
- MSHR 生产者的分配互斥、状态生命周期、多命中策略、refill ID 回收和实际写提交。
- 系统复位的合法前态、最小脉宽、在途事务取消或完成、对端跨代际屏蔽。当前叶级没有 `flush`、`cancel`、`replay`、`reset-done` 或完成确认端口。

## 主要风险与未确认项

| 风险 | 当前证据与影响 | 关闭条件 |
| --- | --- | --- |
| 缺少独立设计/协议文档 | `document_mode=derive`、`documents={}`；所有功能规则只能由 RTL 推断，不能以 RTL 自证 | 取得同 commit/DefaultConfig 的版本化 C、任务、MSHR、缓冲和复位合同，并重新盘点；取得前保持 `inferred` 或 `open` |
| C 输入域未确认 | RTL 结构可推断 `opcode[0]`、`opcode[1]`、`size` 和 `r_counter` 的作用，但奇数短拍、非法编码、size 7、交织和跨拍变化是否合法未知 | 生产者与总线 owner 提供合法域、保持、首末拍和错误义务 |
| 任务停顿与进展未确认 | 目标背压时选择可能随候选变化；叶级没有进展上界，任务消费者是否要求保持或公平未知 | 目标 owner 提供 ready 语义、停顿保持、排序和进展合同，并以背压及新候选加入对照验证 |
| 地址与元数据未确认 | 任务只暴露 set/tag/off，地址 `[7:6]` 未直接出现；多个元数据字段由常量或清零路径产生 | 消费者提供地址重拼和字段语义，核对父层连线或独立消费者证据 |
| 观察精度不足 | 读回无 valid、通知无 ack、描述符和拍有效位不导出；只能看到部分公开后果 | 找到合法父层观察路径或内部绑定，并分别证明有效窗、消费和清写优先级 |
| MSHR 匹配语义未确认 | 16 路状态以 set/tag/blockRefill 匹配，当前端口无法表达多命中唯一性或 ID 生命周期 | MSHR 与 refill owner 提供匹配键、互斥、多命中处理和 ID 回收合同 |
| 复位与取消未确认 | 主状态异步复位，但读回和 refill 元数据流水寄存器位于无复位时钟块；复位时旧数据或旧 ID 可能在无效窗口残留 | 系统复位合同明确取消、屏蔽和可观察窗口，并以复位前后波形核对公开后果 |
| 基线差异尚未动态闭合 | 当前 RTL 行数与历史规格相差 73 行，且旧 RTL 字节未提供；历史 PASS 不可继承 | 后续阶段重新做节点映射、构建、冒烟、定向、稳定全量及证据审查，所有结论绑定本轮结果 |
| 当前尚未构建和运行 | 尚无本轮 native package、run 回执、波形或覆盖数据 | 按登记配方完成受管构建和真实运行后再报告硬件结论 |

保留的历史 OPEN 主题为：`OPEN-SINKC-CONTRACT`、`SC-OPEN-TASK`、`SC-OPEN-ADDR`、`SC-OPEN-META`、`OPEN-SINKC-OBSERVE`、`SC-OPEN-MSHR`、`SC-OPEN-DELIVERY`、`SC-OPEN-RESET`，以及基线来源和动态执行类 OPEN。历史 `previous_project` 中的 OPEN、失败和反例不得删除或改写成通过；后续验证规格应继续保留其影响、承接方和关闭条件。

## 历史复用策略

`previous_project` 中的 `model.py`、`env/model.py`、`env/checker.py`、`env/coverage.py`、`tests/` 和两份规格可作为候选实现与场景映射来源，但必须先按当前 RTL 重新核对：

- 复用独立输入历史、字段全宽比较、逐 UID 完成义务、无额外事件检查、成对正反例和覆盖分类思路。
- 重新核对当前行号、端口顺序、复位路径、仲裁状态和读回流水；旧模型中的版本注释、旧节点 ID 和旧覆盖选择器不得直接获得新基线信用。
- 在后续实现和运行阶段保留真实 `FAIL`、`ERROR`、`XFAIL`、`SKIP`、`UNCERTAIN`；设施错误先修复，真实设计失败保留原始证据并归因。
- 任何新增 `confirmed` 要求都必须引用启动时已提供且未变化的独立输入文件；本轮自写文档、RTL 或历史规格本身不能充当独立确认来源。

## 覆盖目标与退出约定

覆盖合同以 `COVERAGE-POLICY.json` 为准：原生 line / branch / toggle 目标为 **99% / 99% / 90%**；每个正权重功能 cover group、point、cross 的默认目标为 **100%**；必验场景与缺口审阅保持不变。任务额外要求最终原始行覆盖率严格大于 60%，该要求是最低下限，不得替代或放宽 99/99/90，也不得通过删除 bin、降低权重/目标、缩小交叉或扩大豁免取得绿色结果。

覆盖缺口必须按真实选择器和证据区分：缺少需求、缺少合法场景、观察路径不足、实现缺口或有独立依据的不适用。未证明不可达不得写成排除；命中 bin 也不等于检查通过。后续原生覆盖审阅必须引用当前签名全量运行，逐项保留可处理缺口及承接方。

本轮区分两种交付结论：

1. **验证报告交付**：允许在约定范围内披露未完成项，按真实证据交付 `FAIL` 或 `INCOMPLETE`。报告必须列出实际执行用例、通过/失败数、未执行范围、OPEN、覆盖缺口、证据位置、承接方和关闭条件；不得把未执行、不可观察或未确认项写成 PASS。
2. **硬件通过**：要求当前 RTL、登记配方、当前原生构建、真实完整运行、所有必验场景和独立比较均通过，覆盖目标满足，必验失败/不确定项和缺口关闭。阶段 0 不构成硬件通过，当前硬件状态为未验收。

后续执行必须使用本工作区的新结果目录，禁止沿用旧收据、旧原生包或旧覆盖判定新基线通过。正式结论需绑定本轮 RTL 哈希、构建身份、实际 seed、精确 pytest nodeid、签名运行回执、必要波形和同轮覆盖；已有签名证据不得覆盖或删除。

## 阶段 1 功能理解与观察精度

本阶段仍没有可引用的同 commit/DefaultConfig 独立接口或协议文档。下面所有结构化行为均为当前 RTL 的候选刻画（`inferred`），其合法输入域、消费者义务和跨模块终态保持 `open`；`inputs/rtl/*.sv` 只能定位实现事实，不能作为独立正确性来源。历史 `previous_project` 仅用于候选场景和 ID 对照，不作为本轮 `confirmed` 依据。

当前接口事实已按真实 RTL 重新核对：

- `clock`、`reset` 为输入；主状态在 `posedge clock or posedge reset` 块中异步复位，读回流水与 refill ID/data 元数据寄存器位于无复位的 `posedge clock` 块中。
- `io_c_*` 是带 `valid/ready` 的输入入口；`io_task_*` 是带 `valid/ready` 的任务输出，共 98 个 payload 位域端口。`io_resp_*`、`io_releaseBufWrite_*`、`io_bufResp_data_0/1` 和 `io_refillBufWrite_*` 均没有反向 ready/ack；读回没有独立 valid、槽标签或消费反馈。
- 四槽为 2 bit `bufIdx`，每槽两半各 256 bit；任务地址投影为 `set=address[17:8]`、`tag=address[47:18]`、`off=address[5:0]`，`address[7:6]` 未导出；响应只导出 `set/tag`。
- 16 路 MSHR 输入按实时 `valid && set && reqTag && blockRefill` 与选中任务匹配，组合命中再编码为 8 bit `id`，其中高 4 位固定为 0；多命中、生命周期和消费者 ID 映射尚未确认。
- 无 `flush`、`cancel`、`replay`、`reset-done` 或完成确认端口；不得把复位、通知或回读输出解释为已经建立端到端完成义务。

观察点精度与关闭条件：

| 观察 ID | 内部语义或需求 | 当前导出与写入者/读者 | 判断 | 关闭条件与承接 |
| --- | --- | --- | --- | --- |
| OBS-SC-ADDR | C 48 bit 地址与任务/响应身份 | 任务只带 set/tag/off；响应只带 set/tag；`address[7:6]`、响应 off/source/size 未直接导出 | 未证明 | `SC-OPEN-ADDR`：L2 地址译码与消费者提供重拼、join key、必需位宽，并核对父层连线 |
| OBS-SC-META | 98 个任务字段的业务义务 | 主路径写入 source/opcode/size/param/set/tag/off/denied/corrupt；其余字段由清零/常量接线产生 | 未证明 | `SC-OPEN-META`：任务类型定义与实际消费者说明哪些字段必须有业务值；无义务须有配置和连线证明 |
| OBS-SC-SLOT | `taskValids`、`beatValids` 与同槽清写优先级 | 仅通过 ready、任务 valid 和后续 bufIdx/回读间接观察 | 未证明 | `OPEN-SINKC-OBSERVE`：取得合法同槽冲突生产约束，或补内部绑定/结构证明并比较公开后果 |
| OBS-SC-READ | 回读有效窗口、槽身份与消费者配对 | `io_bufResp_data_0/1` 无 valid、槽标签和 ack；内部流水寄存器不在异步复位块 | 未证明 | `OPEN-SINKC-OBSERVE`、`SC-OPEN-RESET`：父层提供读有效/采样合同，或以本轮允许的内部观测和接受历史逐 UID 对账 |
| OBS-SC-ARB | 两级轮询的 pending/偏好状态 | `FastArbiter_37.pendingMask/rrGrantMask` 与 `TwoLevelRRArbiter_17.selLow` 未导出，只能由真实握手历史推断 | 实现候选 | `SC-OPEN-TASK`：消费者确认停顿保持、排序、公平和进展义务后，以外部接受历史做正反控制 |
| OBS-SC-MSHR | 16 路匹配集合与 ID 生命周期 | 多路命中经 OR 折叠为 4 bit 低位 ID，高 4 位为 0；无命中掩码或目的端口 | 未证明 | `SC-OPEN-MSHR`：MSHR/refill owner 给出互斥、合法命中组合、ID 范围、回收和父层目标映射 |
| OBS-SC-NOTIFY | probe/release/refill 通知的实际消费 | 三类通知均无 ready/ack；release 无地址/ID；refill 输出在 E 后读取选中槽数据 | 未证明 | `SC-OPEN-DELIVERY`：父层提供目的选择、采样窗口、阻塞/取消和实际写提交证据，覆盖同拍双通知及连续通知 |
| OBS-SC-RESET | 异步主状态与无复位元数据流水 | `reset` 清主状态和 refill valid；读回流水、refill ID/data 元数据不异步清零；组合 resp/release 未按 reset 门控 | 未证明 | `SC-OPEN-RESET`：系统复位合同明确合法前态、静默、取消/完成、生效沿和跨代际屏蔽，并核对父层副作用 |

各要求的合法前提、观察字段、时序和关闭动作写入下方 `requirements`；每个要求至少关联一个 `checkpoints`。`open` 要求当前不得计为已验证功能点，也不得因后续动态用例出现预期输出而自动改为 `confirmed`。

```yaml
kind: design
dut: sink_c
behavior_groups:
- id: BG-SC-INGRESS
  behavior: C 入口依据当前槽占用与拍历史产生 ready，接收拍、保存两半数据并选择物理槽
  source: inputs/rtl/SinkC.sv#L248-L251,L516-L521,L582,L597-L635,L908-L1040
  responsibility: SinkC 负责入口准入、计拍、槽分配和数据写入；C producer 负责合法编码、阻塞保持、拍归属及控制字段一致性，当前仅为推断边界。
  requirements:
  - SC-C-ADMIT
  - SC-C-BEAT
  - SC-C-STORE
  - OPEN-SINKC-CONTRACT
- id: BG-SC-TASK
  behavior: 任务末拍形成四槽描述符，并经两级轮询仲裁与目标 valid/ready 交接
  source: inputs/rtl/SinkC.sv#L970-L1040,L1786-L1838,L2585-L3094; inputs/rtl/TwoLevelRRArbiter_17.sv#L749-L759,L780-L1661;
    inputs/rtl/FastArbiter_37.sv#L351-L370,L394-L396
  responsibility: SinkC 负责描述符登记、字段投影、候选选择和握手清除；任务消费者负责 ready、停顿语义、排序/进展及字段实际消费，尚未独立确认。
  requirements:
  - SC-TASK-FORM
  - SC-TASK-FIELDS
  - SC-TASK-SELECT
  - OPEN-SINKC-CONTRACT
  - SC-OPEN-TASK
  - SC-OPEN-ADDR
  - SC-OPEN-META
- id: BG-SC-PROBE
  behavior: 非任务 C 有效拍组合产生响应通知
  source: inputs/rtl/SinkC.sv#L248-L251,L582,L589-L596,L3095-L3104
  responsibility: SinkC 提供当拍 valid 与投影字段；响应消费者负责采样窗口、目的识别、身份补足和实际消费。
  requirements:
  - SC-PROBE
  - OPEN-SINKC-CONTRACT
  - SC-OPEN-ADDR
  - SC-OPEN-DELIVERY
- id: BG-SC-RELEASE
  behavior: opcode 5 保存首拍低半并在末拍组合拼接整块写通知
  source: inputs/rtl/SinkC.sv#L523-L524,L582,L904,L1839-L1840,L3105-L3106
  responsibility: SinkC 负责两半时序与拼接；父层 release 缓冲负责目的选择、采样、阻塞和实际写提交。
  requirements:
  - SC-RELEASE
  - OPEN-SINKC-CONTRACT
  - SC-OPEN-DELIVERY
- id: BG-SC-READ
  behavior: 任务接受驱动两半回读，并在下一拍清除对应槽的拍有效状态
  source: inputs/rtl/SinkC.sv#L516-L521,L580-L588,L632-L635,L930-L969,L1817-L1836,L1880-L1902,L3107-L3108
  responsibility: SinkC 按接受历史提供数据并释放本地拍有效；读消费者负责有效窗口配对和实际消费，内部槽/拍有效只可间接观察。
  requirements:
  - SC-READ-DATA
  - SC-READ-FREE
  - OPEN-SINKC-OBSERVE
- id: BG-SC-REFILL
  behavior: 任务接受时以实时 16 路 MSHR 状态匹配并登记 refill 写通知
  source: inputs/rtl/SinkC.sv#L525-L581,L1841-L1896,L3109-L3113
  responsibility: SinkC 完成键匹配、OR 编码和通知有效/数据投影；MSHR 与 refill 对端负责分配互斥、ID 生命周期、目的映射和实际写提交。
  requirements:
  - SC-REFILL
  - OPEN-SINKC-OBSERVE
  - SC-OPEN-MSHR
  - SC-OPEN-DELIVERY
- id: BG-SC-RESET
  behavior: 高有效异步复位清除主状态，并以新代际恢复入口与交付
  source: inputs/rtl/SinkC.sv#L636-L906,L1880-L1902,L3089-L3113
  responsibility: SinkC 负责当前异步复位域内的主状态清理；系统与上下游负责合法复位前态、取消/完成、静默窗口及跨代际副作用屏蔽。
  requirements:
  - SC-RESET
  - SC-OPEN-RESET
requirements:
- id: SC-C-ADMIT
  statement: C 入口在边沿前按四槽占用产生 ready：非任务类 opcode[1]=0 旁路；任务类 opcode[1]=1 在已有续拍 r_counter=1 或并非满槽时可接收，满槽新任务等待；只有 valid 与 ready
    同高才记为实际接受。
  precondition: 静默复位后构造空、非满、满槽及已有首拍前史；受阻期间保持 io_c_valid 与当前拍全部字段，不以 MSHR 匹配改变入口占用。
  observation: 在上升沿前记录 io_c_valid、io_c_bits_opcode、io_c_ready、io_task_valid/io_task_ready 与 16 路 MSHR；占用只由已接受历史和 ready 后果间接观察。
  timing: ready 为当前输入与当前状态的组合函数；边沿前 valid&&ready 记接受，边沿后的 ready 用于下一上升沿。
  source: inputs/rtl/SinkC.sv#L516-L521,L582,L597-L603,L930-L969,L1817-L1836
  basis: inferred
  next_action: 取得 C producer 与 L2 的版本化准入/阻塞合同，确认满槽新任务、续拍和非任务旁路义务，再以满/空与同期出队正负对照验证。
- id: SC-C-BEAT
  statement: 当前拍两拍属性由 opcode[0] 与 size 推断为 r_beats1；last=r_counter|~r_beats1。只有实际 C 接受推进 r_counter：接受后 r_counter 取 r_beats1
    或清零，未接受与空泡不推进。
  precondition: 复位后按同一事务驱动连续或插空拍；正常长拍归属、size 编码、交织及跨拍控制一致性仍待 producer 合同确认，非法/短拍只作诊断。
  observation: 以 io_c_* 接受历史关联 io_resp_respInfo_last、io_releaseBufWrite_valid、任务末拍登记与后续入口 ready；r_counter 无独立导出。
  timing: r_beats1 与 last 按当前输入和边沿前 r_counter 组合计算；r_counter 仅在上升沿接受后更新，拍间空泡保持状态。
  source: inputs/rtl/SinkC.sv#L248-L251,L597-L603,L908-L913
  basis: inferred
  next_action: 由协议/发送方确认 size 编码、两拍长度、不可交织和控制字段保持，再以连续/插空/停顿及成对错误反例验证。
- id: SC-C-STORE
  statement: 仅已接受的奇数任务类拍（opcode[0]=1 且 opcode[1]=1）写槽数据：首拍选最低空槽并保存 nextPtrReg，续拍写同一保存槽；拍半选择由 r_counter 与 r_beats1 决定。偶数任务、未接受输入和非任务拍不写任务数据。
  precondition: 以有空间前史和可区分 256 bit 图样构造正常两拍任务，另设偶数任务、非任务和未握手负对照；奇数短拍合法性待确认。
  observation: 观察接受沿、满槽时 ready、task_valid、后续 bufIdx 与关联回读两半；nextPtrReg 与 beatValids 只可间接观察。
  timing: 数据与拍有效随入口接受沿更新，任务描述符在末拍登记；若同槽任务清除与新写同沿发生，清写优先级须按 SC-READ-FREE 单独取证。
  source: inputs/rtl/SinkC.sv#L597-L635,L908-L969,L970-L1040,L1786-L1816
  basis: inferred
  next_action: 取得 C 拍格式和本地分配合同，确认奇数短拍/同槽冲突是否可达，并验证两半、槽归属和无副作用。
- id: SC-TASK-FORM
  statement: 任务类末拍实际接受时登记一个描述符；偶数任务使用最低空槽，奇数正常两拍使用首拍保存槽。非任务类、数据首拍及未接受输入不登记；同槽任务握手清除与新登记同沿时清除表达式优先。
  precondition: 复位后使用合法候选构造单拍偶数任务、两拍奇数任务、数据首拍、非任务与目标停顿负对照；奇数短拍与同槽并发合法性待确认。
  observation: 以入口握手与末拍历史配对 io_task_valid、io_task_bits_bufIdx 及目标握手，维护逐 UID 已接受/已交付账本并检查无额外任务。
  timing: 末拍入槽沿锁存描述符，最早在后续上升沿由任务接口接受；目标接受沿清除对应 taskValid，同槽新置位受清除项抑制。
  source: inputs/rtl/SinkC.sv#L603-L631,L970-L1040,L1786-L1838,L2585-L3088
  basis: inferred
  next_action: 取得 C 至任务路由和提交合同，确认合法末拍、同槽并发及无遗漏/无重复义务，再逐 UID 对账。
- id: SC-TASK-FIELDS
  statement: 描述符在末拍写入 set=address[17:8]、tag=address[47:18]、off=address[5:0]、零扩 opcode、param、size、sourceId、物理槽 bufIdx；channel=4、wayMask=255。corrupt
    对 opcode 6 置 denied、对 opcode 7 置 corrupt；其余任务字段由清零路径或常量接线产生。
  precondition: 使用已接受末拍形成有效描述符，对可达任务类型使用可区分地址、source、参数和错误位；目标在合法窗口接受且不改变该描述符。
  observation: 完整采集 io_task_bits_* 的 98 个公开字段，按已接受末拍身份关联目标握手；同时比较有效/无效负载边界，不用无效周期 payload 推断事务。
  timing: 末拍入槽沿锁存字段，目标握手沿前比较当前选中描述符；后续入口变化不得改写该项。
  source: inputs/rtl/SinkC.sv#L46-L157,L589-L596,L970-L1040,L1041-L1816,L2585-L3094
  basis: inferred
  next_action: 取得目标字段语义、地址重拼、错误处理及字段适用条件；对常零/常量元数据逐项确认无义务或补上层观测。
- id: SC-TASK-SELECT
  statement: 只有 taskValids 描述符构成候选；槽 0/1 与 2/3 为两组。FastArbiter 在组内使用 pending/rr 偏好并默认偏低槽；TwoLevelRRArbiter 复位偏高组，真实握手后优先另一有待选候选的组。目标背压不消耗候选或推进历史，一次握手只消费一个槽。
  precondition: 复位后构造 0/1/2/4 个描述符候选、仅数据首拍、组内与跨组竞争，目标独立开停；候选在上次接受时已存在或随后加入须区分。
  observation: 沿前比较 io_task_valid/ready、bufIdx、全部任务字段与候选账本；选择在停顿时可变，内部 pending/rr 与 selLow 不导出，只能由真实接受历史推断。
  timing: 选择为组合，候选变化可改变输出；两级历史只在 valid&&ready 的真实接受沿推进，无候选时即使 ready 高也不形成事务。
  source: inputs/rtl/SinkC.sv#L1817-L1836,L2585-L3094; inputs/rtl/TwoLevelRRArbiter_17.sv#L749-L759,L1084-L1661; inputs/rtl/FastArbiter_37.sv#L351-L370,L394-L396
  basis: inferred
  next_action: 请求任务消费者确认停顿保持、排序、公平和进展合同，再以背压中新候选加入、持续竞争和复位前后成对对照验证。
- id: SC-PROBE
  statement: 非任务类 opcode[1]=0 的有效拍产生组合 io_resp_valid；同拍输出 set/tag、opcode、param、last，并按 corrupt 与 opcode 产生 denied/corrupt。任务类或无效输入不产生该通知，输出不占槽且不受目标背压屏蔽。
  precondition: 正常采样期输入有效且已有可追溯拍历史，覆盖 opcode 0/1/4/5、首末拍、字段全宽和 corrupt 正反例；非法编码与复位期输入单列诊断。
  observation: 与当拍 io_c_* 同窗口比较 io_resp_valid 及全部 io_resp_* 字段；无 consumer ready/ack，只能另取父层消费证据。
  timing: 通知按当前输入和边沿前 r_counter/last 组合，在改变拍史的上升沿之前采样；输出变化本身不表示消费者接收。
  source: inputs/rtl/SinkC.sv#L248-L251,L582,L589-L596,L3095-L3104
  basis: inferred
  next_action: 由响应消费者确认路由字段、消费窗口和父层目的；核对合法拍上的全字段和错误映射，再关联真实消费。
- id: SC-RELEASE
  statement: opcode 5 新拍在 r_counter=0 时保存当前数据为 probeAckDataBuf；有效 opcode 5 的 last 拍组合输出 release 写通知，512 bit 数据为当前高半拼接已存低半。非
    opcode 5 与无效拍不发写；短拍使用旧暂存属于待确认诊断路径。
  precondition: 正常两拍 opcode 5，使用可区分两半和复位后前史；另设首拍、空泡、满槽、非 5 和未配对短拍对照，合法性待合同确认。
  observation: 同拍观察 io_releaseBufWrite_valid、有效时 512 bit data、io_resp_valid 与入口握手；没有目标地址、消费 ready 或写入确认。
  timing: 首拍接受沿更新低半暂存；末拍在沿前组合取当前高半和边沿前暂存低半。短拍沿前取旧低半，不能混用沿后更新值。
  source: inputs/rtl/SinkC.sv#L523-L524,L582,L904,L1839-L1840,L3105-L3106
  basis: inferred
  next_action: 取得 opcode 5 拍格式、release 缓冲目的和采样合同，以两半图样、满槽/停顿及父层实际写提交验证。
- id: SC-READ-DATA
  statement: 真实任务接受沿 E 捕获选中槽两半，经过一级寄存后输出到 io_bufResp_data_0/1；连续任务接受按 E/E+1 窗口逐 UID 配对。无数据任务、无效窗口的旧值及无 valid 输出不得当作有效回读。
  precondition: E 接受已登记任务且不跨越未确认复位边界；连续或间隔接受使用可区分槽和两半数据，另设无数据任务与无效周期对照。
  observation: 沿前记录 io_task_valid/ready 与 bufIdx，沿后和下一沿记录两路 256 bit 数据；读口无请求/valid/槽标签/消费反馈，需用接受历史配对。
  timing: E 捕获到内部 r_0/r_1，E+1 上升沿后 REG_0/REG_1 给出对应两半；E+1 可同时接受下一任务，稳定后输出归 E。
  source: inputs/rtl/SinkC.sv#L580-L588,L1893-L1901,L3107-L3108
  basis: inferred
  next_action: 取得读消费者有效窗口和配对合同，确认父层采样相位；以可区分数据、连续接受和无数据负对照逐 UID 核对。
- id: SC-READ-FREE
  statement: 任务接受后 taskValid 立即清除；对应槽的 beatValids 在下一拍清除。清除使槽在后续周期重新可分配，但若同沿又有新数据写入同槽，清除项优先，可能抑制新拍有效；必须检验该冲突的合法性和公开后果。
  precondition: 建立满槽或他槽并行、已写两拍与无拍任务前史，比较 E 和 E+1 的 C/T 握手、带空泡复用及同槽新首拍；同槽冲突合法性待 producer 合同确认。
  observation: 满槽时以 io_c_ready 与下次实际接受观察释放时机，以新任务 bufIdx、后续任务和回读观察槽复用；taskValids/beatValids 清除内部不可直接见。
  timing: E 清除描述符有效，E+1 沿清除拍有效；E+1 沿前 ready 使用旧占用，E+1 后的空槽后果用于下一沿；同槽清写优先级单独保留。
  source: inputs/rtl/SinkC.sv#L516-L521,L582,L632-L635,L930-L969,L1817-L1836,L1893-L1902
  basis: inferred
  next_action: 取得槽释放、复用及同槽并发合法性合同；在允许域内用正反前史核对 ready、bufIdx 和回读，若冲突合法则补内部/结构证据。
- id: SC-REFILL
  statement: 仅在真实任务接受且选中 opcode 为 7 时，以 E 前稳定的 16 路 MSHR 状态按 set/tag/blockRefill 匹配；任一命中则登记下一稳定窗的 io_refillBufWrite_valid，输出
    8 bit ID（高 4 位 0、低 4 位由命中 OR 编码）及选中槽 512 bit 数据。零命中、错键、非 7 或无任务接受不登记。
  precondition: 待选 opcode 7 任务已配对登记；正常候选限零或一路匹配，另设错键、blockRefill=0、无接受和连续接受对照；多命中与 ID 生命周期保持 open。
  observation: 每沿前记录任务握手和全部 16 路 io_msInfo_*；E 后比较 refill valid，有效时比较全 8 bit id 与 512 bit data，并核对无效窗口不形成写义务。
  timing: 匹配与 valid 条件在 E 沿采样，有效在 E 后稳定窗出现；ID/槽索引在同一沿登记，data 由选中槽索引在 E 后读取，同槽数据写冲突须按 OPEN-SINKC-OBSERVE 保留。
  source: inputs/rtl/SinkC.sv#L525-L581,L1841-L1896,L3109-L3113
  basis: inferred
  next_action: 由 MSHR/refill owner 确认匹配键精度、合法命中组合、ID 映射和回收，再按合法域验证零/单命中、数据全宽和父层写入。
- id: SC-RESET
  statement: reset 高有效时主状态异步清除 r_counter、dataBuf、beatValids、taskBuf、taskValids、nextPtrReg、probeAckDataBuf 与 refill valid；复位释放后从空主状态开始新代际。读回流水和
    refill ID/data 元数据不在异步复位块内，组合 resp/release 也未被 reset 直接门控。
  precondition: 分别构造空闲、旧首拍、排队、目标接受后及复位期有效 C 输入前史；当前合法静默/取消规则未知，先以合同允许前态构造候选并单列复位期压力。
  observation: 记录 clock/reset、复位稳定后的 io_task_valid、io_c_ready、io_refillBufWrite_valid、io_bufResp_data、resp/release 组合有效与新代际握手/回读；无效数据只作诊断。
  timing: 主状态在 reset 断言时异步清除；读回/refill 元数据只在 posedge clock 更新。恢复后的新 UID 必须与旧代际结清，父层实际取消或消费另取证据。
  source: inputs/rtl/SinkC.sv#L636-L906,L1880-L1902,L3089-L3113
  basis: inferred
  next_action: 取得系统复位合同，明确合法前态、静默窗口、生效沿、在途取消/完成与父层屏蔽，再以复位前后逐 UID 和公开副作用核对。
- id: OPEN-SINKC-CONTRACT
  statement: C producer 的合法 opcode/size/param、地址单位与对齐、source 含义、阻塞保持、首末拍/不交织、跨拍字段一致性及非法编码/奇数短拍/错误语义尚未由独立合同确认。
  precondition: 当前 DefaultConfig 的真实 C 路径和 producer 约束；本轮仅可用已知值构造候选前态，不把非法或未确认短拍当作正常功能反例。
  observation: 对照父层送达叶级的全部 io_c_*、io_c_ready 与 task/resp/release 公开后果，按实际接受历史逐拍关联。
  timing: 须确认 valid 在阻塞期的保持范围、接受沿记账、首末拍边界和非法/取消处理；当前 RTL 行为不作为合同。
  source: inputs/rtl/SinkC.sv#L46-L57,L248-L251,L582,L597-L603
  basis: open
  next_action: 向 C producer、总线和 L2 owner 取得同 commit/DefaultConfig 的版本化协议与合法域资料，重启盘点后确认或修订相关要求。
- id: SC-OPEN-TASK
  statement: 任务消费者是否要求 stall 整包保持、固定排序、公平、进展上界以及接受后的调度时序尚未确认；当前仲裁在停顿期间可随候选变化重选。
  precondition: 存在候选且 io_task_ready=0，或持续竞争且 ready 允许接受；合法到达、背压和消费者责任须由目标合同确认。
  observation: 逐沿观察 io_task_valid/ready、全部 98 个 payload、bufIdx 和真实接受，关联父层后继调度；内部 pending/rr/selLow 未导出。
  timing: 区分有候选等待、无候选、真实接受、后继完成及复位；等待上限和停顿期间保持义务待合同定义。
  source: inputs/rtl/SinkC.sv#L2585-L3094; inputs/rtl/TwoLevelRRArbiter_17.sv#L749-L759,L1388-L1661; inputs/rtl/FastArbiter_37.sv#L351-L370,L394-L396
  basis: open
  next_action: 取得任务目标接口合同及 ready/消费路径，明确停顿、排序、公平和进展；再以背压中加入候选和持续竞争的双向控制验证。
- id: SC-OPEN-ADDR
  statement: 消费者是否需要完整 48 bit 输入地址，以及 address[7:6]、响应缺失的 off/source/size 能否由父层通道重拼和消歧，尚未确认。
  precondition: 在真实地址映射下选取任务或响应投影相同但被省略字段不同的合法事务；producer 合法域与消费者 join key 须先确认。
  observation: 对照 C 地址 48 bit、task set/tag/off 46 bit、resp set/tag 40 bit 及父层补接/消费者接收字段；同事务须在同一有效窗口关联。
  timing: task 绑定末拍登记至目标握手窗口，resp 绑定同拍组合窗口；父层补接必须与叶级通知使用同一代际和事务身份。
  source: inputs/rtl/SinkC.sv#L46-L72,L158-L165,L970-L1040,L3095-L3104
  basis: open
  next_action: 向 L2 地址译码和响应/任务消费者取得地址单位、银行映射、join key 与位宽合同，追查父层连线后按合法可区分样本核对。
- id: SC-OPEN-META
  statement: 任务 98 个公开字段中，vaddr、alias、meta、merge、snoop、CHI、ID、属性及错误侧带的业务义务尚未确认；当前多条路径由常量或清零产生，不能仅因端口存在就当作正确业务值。
  precondition: 当前目标接受 C 路径描述符；需先确认不同合法任务类型和配置下哪些字段必须有非零业务值、哪些无义务。
  observation: 沿 task 全 98 个字段比较登记值与目标消费值，并追查 SinkC 到仲裁器的常量/清零连线和父层补接；叶口未携带的字段无法仅靠公开输出关闭。
  timing: 在末拍登记、目标接受和父层后继消费各窗口核对字段稳定性与适用性，错误字段需按任务类型和独立错误合同判定。
  source: inputs/rtl/SinkC.sv#L60-L157,L589-L596,L1041-L1785,L2585-L3094
  basis: open
  next_action: 取得任务类型定义与实际消费者合同，逐字段说明业务语义和位宽；无义务需配置/连线证明，有义务则补父层观测或修订要求。
- id: OPEN-SINKC-OBSERVE
  statement: 读回有效/槽身份/消费反馈、taskValids 与 beatValids 的内部清写优先级、同槽复用及 refill 数据读取缺少直接观察；仅凭公开数据或 bin 命中不能关闭。通知的实际交付另由 SC-OPEN-DELIVERY
    负责。
  precondition: 存在任务接受、槽复用或 refill 读取历史且属于同一复位代际；内部观察或父层集成方式须在本轮授权范围内。
  observation: 公开 io_bufResp_data、ready、task_valid/bufIdx 和 refill data 可作间接佐证；独立读有效、槽有效、清写脉冲、同槽冲突和 refill 读取索引目前未导出。
  timing: 区分 E 的描述符清除、E+1 的拍有效清除与回读、同槽新写及 refill 数据索引读取；冲突优先级不能由后续数据反推。
  source: inputs/rtl/SinkC.sv#L516-L521,L580-L588,L632-L635,L930-L969,L1817-L1902,L3089-L3113
  basis: open
  next_action: 取得父层读回窗口与 refill 数据读取合同，并确认允许的内部绑定或结构证明；对合法同槽冲突补逐 UID 与公开副作用对照，不可达路径保留约束证明。
- id: SC-OPEN-MSHR
  statement: 16 路 MSHR 匹配键精度、允许的命中组合、4 bit 索引到 refill ID 的编码、ID 高位固定 0、生命周期及回收时序需由 MSHR 生产者和 refill 消费者共同裁定。
  precondition: E 前存在符合真实分配约束的 16 路状态且目标接受 opcode 7；多命中在合同确认前只作端口诊断，不宣称正常合法刺激。
  observation: E 前记录全部 16 路 valid/set/reqTag/blockRefill 与选中任务键，E 后比较 8 bit id 和 512 bit data，并关联父层目标条目；单一 ID 无法表示命中集合。
  timing: 合同须定义匹配状态有效期、占用/释放与 E 沿采样关系、ID 回收及父层消费窗口；当前输出 data 由选中槽索引在 E 后读取。
  source: inputs/rtl/SinkC.sv#L525-L581,L1841-L1896,L3109-L3113
  basis: open
  next_action: 取得 MSHR 分配互斥、refill ID 映射、合法命中组合和生命周期合同，追查父层读写后更新合法域和场景。
- id: SC-OPEN-DELIVERY
  statement: probe、release 与 refill 通知的目的、使能、采样/消费确认、阻塞、取消和实际写入提交尚未建立；三类端口均无 ready/ack，release 无地址/ID，refill 无明确目标索引。
  precondition: 叶口通知有效且父层处于合同允许的消费状态；是否可阻塞、如何识别目的以及无效窗口的屏蔽规则须由对端定义。
  observation: 叶口可比较全宽有效通知及数据；必须另取父层实际采样、目的选择、写提交或通知完成证据，覆盖同拍 probe+release 与相邻 refill 通知。
  timing: probe/release 为当前拍组合窗口，refill 为任务接受后的登记窗口；需与父层采样边沿、连续通知、背压和复位代际对齐。
  source: inputs/rtl/SinkC.sv#L158-L172,L523-L581,L1839-L1896,L3095-L3113
  basis: open
  next_action: 由当前接收模块与 release/refill 缓冲 owner 提供端口映射、目的选择、消费窗口、取消和连续写合同，再关联真实副作用做正负对照。
- id: SC-OPEN-RESET
  statement: 系统复位时允许的输入静默、最小脉宽、在途任务/数据/通知的取消或完成、组合通知门控以及无复位元数据流水的跨代际屏蔽规则尚未确认。
  precondition: 真实父层允许在空闲、半包、排队、已交接或通知待消费时复位；合法前态和断言相位须由复位合同定义。
  observation: 核对 reset、clock、主状态异步清除、无复位读回/refill 元数据、组合 resp/release 有效、新代际首次接受及父层实际取消/消费；叶级无 flush/cancel/replay/reset-done。
  timing: 需确认 reset 异步生效、时钟边沿刷新、释放相位、是否要求输入静默及有效写是否已消费的界线；当前 RTL 只提供候选时序。
  source: inputs/rtl/SinkC.sv#L636-L906,L1880-L1902,L3089-L3113
  basis: open
  next_action: 取得系统复位和上下游 owner 的同版本时序/终态合同，按各合法前态核对叶口与父层副作用，关闭跨代际串扰和取消义务。
checkpoints:
- id: CP-SC-ADMIT
  requirement: SC-C-ADMIT
  stimulus: 静默复位后建立空、非满、满槽及已有续拍前史，分别驱动任务新拍、任务续拍、非任务旁路和同期真实 task 握手；在相同入口/占用下正交改变全部 16 路 MSHR 匹配。
  observation: 在每个上升沿前记录 io_c_valid、opcode[1:0]、io_c_ready、io_task_valid/ready 和 16 路 io_msInfo_*；只在 io_c_valid&&io_c_ready
    沿记 C 接受，在 io_task_valid&&io_task_ready 沿记任务交付，占用由已接受历史、后续 ready、bufIdx 和任务窗口间接关联。
  comparison: 按独立接受前史计算允许/阻塞，比较 ready 与真实握手，确认 MSHR 匹配不改变准入；完成义务为覆盖空/满/续拍/旁路正反前史并解释每个缺失或额外握手。
- id: CP-SC-BEAT
  requirement: SC-C-BEAT
  stimulus: 对确认合法的两拍 opcode 做连续、插空、未握手保持和任务/非任务成对输入，覆盖 r_counter=0/1；奇数短拍与未知 size 只作诊断。
  observation: 每沿前记录 io_c_valid/ready/opcode/size 与外部拍历史；在 io_resp_valid 拍读取 io_resp_respInfo_last，在 release 有效拍读取 io_releaseBufWrite_valid，并用任务登记/交付关联末拍；无效周期的派生字段不作事务语义。
  comparison: 用外部拍序列独立维护 last=r_counter|~r_beats1 与 counter 推进，逐拍比较有效通知和末拍落点，确认空泡/未握手不推进；完成义务为每个接受拍恰归入一个事务，协议合法编码仍随 OPEN-SINKC-CONTRACT
    确认。
- id: CP-SC-STORE
  requirement: SC-C-STORE
  stimulus: 以可区分 256 bit 两半图样在空、非满和满槽前史下形成合法奇数两拍任务，并配偶数任务、非任务、未握手及并行释放他槽负对照；同槽冲突合法性未定，单独诊断。
  observation: 沿前记录 C 握手与 ready，沿后关联 io_task_bits_bufIdx、任务交付及 io_bufResp_data_0/1 的 E/E+1 稳定窗口；nextPtrReg 与 beatValids 仅作
    RTL 诊断，不作为公开判据。
  comparison: 按接受顺序独立分配最低空槽和两半位置，逐任务比较公开 bufIdx 与后续回读两半；偶数、非任务和未握手不得登记数据槽。完成义务为所有合法任务的两半归属结清且无槽串写。
- id: CP-SC-FORM
  requirement: SC-TASK-FORM
  stimulus: 构造偶数单拍、奇数两拍、数据首拍、非任务、目标停顿，以及与旧任务接受并发的候选；奇数短拍和同槽清除/新登记同沿冲突单列诊断。
  observation: 只在合格末拍的 io_c_valid&&io_c_ready 沿登记期望，在 io_task_valid&&io_task_ready 沿按 bufIdx 与事务身份记交付；valid 但无 ready 不记交付，同时记录无效周期和后续
    ready。
  comparison: 用独立已接受/已交付账本核对偶数/奇数槽规则，每个合格末拍恰交付一次且无额外任务；数据首拍、非任务、未接受和停顿均不登记。完成义务为账本逐 UID 清空并解释所有额外/缺失项。
- id: CP-SC-FIELDS
  requirement: SC-TASK-FIELDS
  stimulus: 使用可区分地址、source、opcode、param、size、槽和错误位构造各类可达任务；末拍登记后在目标停顿期间改变下一输入事务，并加入无效周期对照。
  observation: 仅在 io_task_valid&&io_task_ready 沿前采集全部 98 个 io_task_bits_* 字段并以末拍身份关联；无效/停顿 cycle 的负载不记新事务。
  comparison: 从末拍 C 输入与槽历史独立生成 set/tag/off、零扩 opcode、param/size/sourceId/bufIdx、channel/wayMask、denied/corrupt 的候选投影，并逐项比较全部字段；常零/常量字段的业务适用性保持
    SC-OPEN-META。完成义务为每次真实交付比较全部 98 字段且停顿期间不被后续输入改写。
- id: CP-SC-SELECT
  requirement: SC-TASK-SELECT
  stimulus: 构造 0/1/2/4 个描述符候选、仅数据首拍、组内与跨组竞争，改变真实接受历史并正交改变 MSHR 命中；候选分别覆盖上一沿已存在与停顿中新增。
  observation: 沿前采 io_task_valid/ready、bufIdx、全部 payload 与外部候选账本；仅在 valid&&ready 沿消费候选，并记录停顿期间选择的公开变化。
  comparison: 将候选规则编码为不读取 DUT 内部状态的槽候选/接受历史模型，逐握手比较资格、bufIdx、事务身份及一次只消费一项，确认无接受不推进。组内偏序、组间轮转、公平和进展在 SC-OPEN-TASK 确认前只作 inferred
    诊断，不写成 confirmed oracle；完成义务为全部受控候选历史逐 UID 结清。
- id: CP-SC-WAIT
  requirement: SC-TASK-SELECT
  stimulus: 无候选时给 ready，有候选时保持 ready=0，并在停顿中加入或移除竞争者；用有无真实接受的成对前史覆盖组合选择变化。
  observation: 逐沿记录 io_task_valid/ready、bufIdx/字段和相邻真实握手；区分等待输出与已消费事务。
  comparison: 核对无候选无事务、有候选可呈现有效、背压不消耗候选且不推进接受历史；停顿保持、等待上限和公平进展仍未由独立合同确认，不得据此判 PASS。完成义务为解释每个等待/接受窗口并保留对应 open 项。
- id: CP-SC-PROBE
  requirement: SC-PROBE
  stimulus: 驱动非任务 opcode 0/1/4/5 的有效与无效拍、首末拍、可区分地址/param 及 corrupt 正反例，并加任务类 opcode 对照。
  observation: 在每个 posedge 前同拍记录 io_c_*、外部拍历史、io_resp_valid 及全部 io_resp_*；只在 io_resp_valid 时解释字段，不把通知当成消费者已接收。
  comparison: 按当前 C 输入与边沿前拍历史比较 set/tag、opcode、param、last 及 denied/corrupt；任务类和无效拍不得形成通知。完成义务为每个合法非任务拍恰有一个预期组合通知窗口，无额外 valid，父层实际消费另按
    SC-OPEN-DELIVERY。
- id: CP-SC-RELEASE
  requirement: SC-RELEASE
  stimulus: 在空/满槽下发送正常两拍 opcode 5、首拍、空泡、未握手、非 5 与未配对短拍诊断，两半使用不同 256 bit 图样。
  observation: 沿前记录 opcode/data、C valid/ready、io_resp_valid、io_releaseBufWrite_valid 及有效时 512 bit data；不存在写入确认，不把 valid 当作父层提交。
  comparison: 正常两拍按已接受首拍低半与末拍高半比较 {当前高半, 已存低半}、release 次数和 probe 并行关系；无效/非 5 不得通知，短拍只按旧暂存诊断。完成义务为每个合法 opcode 5 事务恰保留一次低半并产生一次末拍
    release。
- id: CP-SC-READ
  requirement: SC-READ-DATA
  stimulus: 连续或间隔接受带数据任务，使用可区分槽和两半图样，并加入无数据任务、未握手和无效周期对照；不把跨复位前史混入正常判据。
  observation: 沿前记录 io_task_valid/ready、bufIdx 与接受身份，在 E+1 上升沿后的稳定窗采 io_bufResp_data_0/1；输出无 valid/槽标签，且 output 变化本身不计读事件。
  comparison: 按接受账本逐 UID 比较 E+1 两路 256 bit 数据及窗口，确认每个带数据任务恰有一组对应两半且无串槽；完成义务为全部已接受任务与观察窗口逐项结清，窗口有效性仍按 OPEN-SINKC-OBSERVE 取证。
- id: CP-SC-FREE
  requirement: SC-READ-FREE
  stimulus: 建立满槽/他槽并行、无拍与两拍任务前史，比较 E/E+1 的 C/任务握手、带空泡复用和同槽新首拍；同槽清写冲突只在合法性确认后计功能检查。
  observation: 在 E 与 E+1 沿前记录 io_c_ready、任务握手与槽账本，沿后记录新任务 bufIdx、后续任务及回读窗；taskValids/beatValids 只由公开释放后果间接观察。
  comparison: 区分 E 描述符清除与 E+1 拍有效清除，比较何时重新可分配、槽选择与复用回读；内部清写优先级未导出时不强判。完成义务为每个释放槽的 ready/bufIdx/回读后果结清且无错误复用。
- id: CP-SC-REFILL
  requirement: SC-REFILL
  stimulus: 让待选 opcode 7 在等待期由零/单命中切换，并在真实接受 E 后改变匹配；另构造错键、blockRefill=0、非 7、无任务接受和连续接受。多命中及未确认 ID 生命周期保持诊断。
  observation: 每沿前记录任务握手、bufIdx 与全部 16 路 io_msInfo_*；E 后有效窗记录 io_refillBufWrite_valid、全 8 bit id 和 512 bit data，无效窗不计写义务。
  comparison: 依 E 前独立 MSHR 匹配历史和选中槽两半比较有效、ID 与数据，错键/禁用/非 7/无接受不得登记；多命中不判正常功能。完成义务为每个合法 opcode 7 交付恰对应一个预期 refill 窗，无额外通知，父层写入另按
    SC-OPEN-DELIVERY。
- id: CP-SC-RESET
  requirement: SC-RESET
  stimulus: 在空闲、半包、排队、任务接受后及待交付前史中施加复位，释放后发送新 UID；复位期有效输入和取消合法性仍待合同确认并单列诊断。
  observation: 记录 reset/clock、异步稳定后的公开 ready/valid/data/通知，以及无复位读回与 refill 元数据；合法静默窗内只比较合同允许的稳定后果，有效输入穿越复位不直接判正常功能。
  comparison: 核对候选复位域的主状态后果、新代际无旧 UID 串扰和无复位元数据盲区；组合通知门控、在途取消/完成与父层副作用保持 open。完成义务为每个复位前态列明可判定公开后果与残余，不能以清空现象替代系统复位正确性。
- id: CP-SC-INPUT-CONTRACT
  requirement: OPEN-SINKC-CONTRACT
  stimulus: 取得 C producer 合同后构造允许 opcode/size/param、地址、阻塞保持、拍归属和不交织样本，并设置合同明确的禁止输入反例。
  observation: 对照真实 producer 的全部 io_c_*、ready、任务/响应/release 后果与父层接受沿，保留原始字节和合法前史。
  comparison: 只在独立合同确认后裁定合法域、保持、首末拍和错误义务；当前不得用 RTL 自证。完成条件为取得同版本合同、更新 requirement/precondition，并逐项执行正反样本。
- id: CP-SC-TASK-CONTRACT
  requirement: SC-OPEN-TASK
  stimulus: 按任务消费者合同构造停顿中新候选、持续竞争、接受后调度、背压和进度边界样本。
  observation: 记录目标 valid/ready、等待窗全部字段、bufIdx、实际接受及父层后继调度；内部 pending/rr/selLow 只可作辅助诊断。
  comparison: 以独立消费者合同核对停顿保持、排序、公平、进展上界和接受时序；当前仅报告 inferred 行为，不判 confirmed。完成条件为取得目标接口合同并替换推断规则后，逐 UID 结清等待与交付。
- id: CP-SC-ADDR-CONTRACT
  requirement: SC-OPEN-ADDR
  stimulus: 在合法地址映射下配对叶级投影相同但 address[7:6] 或响应 off/source/size 不同的可区分事务，并设置禁止歧义样本。
  observation: 采 C 全 48 bit 地址、task set/tag/off、resp set/tag、真实握手及父层补接/消费字段，同事务在同一有效窗口关联。
  comparison: 逐字段核对叶级投影，并按父层合同检查地址重拼、join key 和身份消歧；缺位不能静默补值。完成条件为取得地址单位和消费者精度合同、追查父层连线并逐 UID 证明无歧义。
- id: CP-SC-META-CONTRACT
  requirement: SC-OPEN-META
  stimulus: 依据任务类型和消费者合同选择有元数据业务义务的合法事务，覆盖各字段适用边界和无义务配置。
  observation: 采全部 98 个 task 字段、源写入/清零/常量接线、目标实际读者字段及父层补接；无效周期不作新事务。
  comparison: 以独立字段语义确认常值适用性、必需位、缺失接线和错误侧带；无业务义务须有配置/连线证明。完成条件为取得逐字段消费者合同，任何父层缺失数据保持 open 或形成具体缺陷候选。
- id: CP-SC-OBSERVE-CONTRACT
  requirement: OPEN-SINKC-OBSERVE
  stimulus: 在合法域确定后构造读回、槽复用、E 描述符清除、E+1 拍有效清除、同槽清写和 refill 数据读取前史。
  observation: 采公开 data/ready/任务/refill 数据，并按获准方式补读有效、槽有效、清写和读取索引；区分直接观察与接受历史间接推断。
  comparison: 对照独立读回窗、槽生命周期、清写优先级和 refill 数据读取合同；同槽冲突若不可达须给生产约束和结构证明。通知实际消费另按 CP-SC-DELIVERY-CONTRACT；完成条件为补齐允许的观察路径并逐 UID
    核对公开后果，不能仅凭数据变化或 bin 命中关闭。
- id: CP-SC-MSHR-CONTRACT
  requirement: SC-OPEN-MSHR
  stimulus: 取得分配与 ID 合同后构造零、单、合同许可多命中、边界索引、连续匹配及生命周期变化样本。
  observation: 采全部 16 路 valid/set/reqTag/blockRefill、E 前任务键、E 后 8 bit id、512 bit data 及父层目标/回收事件。
  comparison: 按独立互斥、合法命中集合、位宽、ID 映射和生命周期合同核对；多命中在合同确认前不作合法功能断言。完成条件为取得 MSHR/refill owner 合同并逐事件结清编码、数据、回收和目标映射。
- id: CP-SC-DELIVERY-CONTRACT
  requirement: SC-OPEN-DELIVERY
  stimulus: 取得父层合同后构造同拍 probe+release、连续 refill、阻塞/背压、取消及合同禁止的无效通知样本。
  observation: 关联叶口有效/数据与父层目的选择、采样边沿、写入提交、消费或取消事件；没有 ready/ack 时不得以 valid 命中替代交付。
  comparison: 按父层消费合同逐事件核对实际副作用、完成与禁止副作用，覆盖连续和并发通知。完成条件为取得父层端口语义并逐叶口事务闭合到父层提交/消费证据。
- id: CP-SC-RESET-CONTRACT
  requirement: SC-OPEN-RESET
  stimulus: 按独立复位合同确认允许前态、静默窗、断言/释放相位、最小脉宽及在途取消或完成边界后构造样本。
  observation: 采各代际公开 valid/ready/data/通知、无复位元数据、组合输出与父层消费/取消，并关联新代际首事务。
  comparison: 以独立系统复位合同核对每项已知状态终态、组合屏蔽、未复位元数据、在途处置和跨代际副作用；当前清空候选不作系统正确性证明。完成条件为取得复位时序/取消合同并逐前态闭合叶口与父层证据。
```

## 阶段 3 功能规格复核

本次复核对 `UTProject(action="inspect")` 返回的当前三份 RTL、`behavior_groups`、20 条 `requirements` 与 21 个 `checkpoints` 做双向语义对账。返回的 `document_mode=derive` 且 `documents={}`，没有可逐物理行审阅的原始接口或协议文档，因此不建立伪造的来源行映射；RTL 只作为候选实现事实，所有协议合法域、消费者义务及跨模块终态继续保留 `inferred` 或 `open`。

- 功能归属：7 个行为族覆盖全部 20 条要求，无“其他”或未分类兜底；C 入口、任务描述符/仲裁、probe、release、回读/释放、MSHR/refill、复位均有本层责任和出域承接。
- 字段与检查对账：端口清点得到 98 个 `io_task_bits_*` 公开字段，`CP-SC-FIELDS` 要求逐个比较并在 `SC-OPEN-META` 中保留常量/清零字段的业务义务缺口。21 个 checkpoint 均明确 stimulus、有效采样相位、独立比较方向及可关闭的完成义务；SC-TASK-SELECT 由 `CP-SC-SELECT` 与 `CP-SC-WAIT` 分别覆盖候选选择和背压/等待边界。
- 实际修正：将 `SC-C-ADMIT` 的误引 MSHR 匹配行替换为真实的 `bufValids`、`io_c_ready`、握手计数及拍/任务有效更新链；将 `OPEN-SINKC-CONTRACT` 补链到任务、响应与 release 行为族，将 `SC-OPEN-ADDR` 补链到 task/probe 两族，将 `SC-OPEN-DELIVERY` 补链到 probe/release/refill 三族，并将 `OPEN-SINKC-OBSERVE` 补链到 read/refill 两族。`OPEN-SINKC-OBSERVE` 同步收窄为读回窗口、槽清写/复用和 refill 数据读取，通知实际交付统一由 `SC-OPEN-DELIVERY` / `CP-SC-DELIVERY-CONTRACT` 承接。
- 未确认项：`OPEN-SINKC-CONTRACT`、`SC-OPEN-TASK`、`SC-OPEN-ADDR`、`SC-OPEN-META`、`OPEN-SINKC-OBSERVE`、`SC-OPEN-MSHR`、`SC-OPEN-DELIVERY`、`SC-OPEN-RESET` 的关闭条件保持不变。当前没有独立合同，不能把 inferred 两级仲裁或 RTL 行为升级为 confirmed oracle；本阶段也不构成 DUT 构建、动态验证或硬件通过证据。
