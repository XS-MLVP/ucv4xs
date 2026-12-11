
# l2_slice2_pipeline 设计规格

## 对象与输入依据

本次验证对象为 `mbist/l2_slice2_pipeline`（模块 ID `M-d4e79a1206d1`），XiangShan `public-292ba8ef6 / DefaultConfig`，commit `292ba8ef6aa8095595a480d08030cbfbd1947259`。验证切点为 MBIST 流水线叶级，RTL top 为 `L2Slice_2`，登记的 Python 导出名为 `L2Slice_2Dut`。根 `workspace.json` 中 `public-e716c7658` 记录历史实例绑定样本；RTL2Spec 的 `Generic` 是单文件文档取证配置。当前原生验证仅使用这次交付的固定生成实例。 派工 (归档路径：`../../../../inputs/context/assignment.md`) · 当前基线 (归档路径：`../../../../inputs/context/baseline.json`) · 历史绑定 (归档路径：`../../../../workspace.json`) · top/export (归档路径：`../../../../ucv.json`)

输入模式为 `provided`。来源清单、工具盘点、当前 RTL 实读、RTL2Spec 原始 RTL 副本和静态验收回执中的原始 RTL SHA-256 一致，为 `e2b282733ea4f72a78d422c7ca3884570699a25970d71bfc4880500008220260`。当前闭包是 `inputs/rtl/L2Slice_2.sv` 一个文件，共 217 个物理行。来源清单的验收签名字段与本地 `validation.json` 的签名字段一致；本地设计文档、质量复核、语义复核和六份附属取证文件的 SHA-256 与回执一致，五份派工/基线/历史背景文件的 SHA-256 与取证清单一致。验收回执覆盖 RTL2Spec 文档工件，其语义证明、仿真和 formal 均为 `Unrun`。 来源说明 (归档路径：`../../../../INPUT-PROVENANCE.md`) · 来源清单 (归档路径：`../../../../INPUT-PROVENANCE.json`) · 本轮输入盘点 (归档路径：`../../../results/input_inventory.json`) · 静态验收回执 (归档路径：`../../../../inputs/rtl2spec/validation.json`) · 取证清单 (归档路径：`../../../../inputs/rtl2spec/evidence/manifest.json`)

RTL2Spec 设计文档、质量复核和语义复核给出静态端口映射、寄存器时序、已知值条件及诊断线索。五份背景文件界定对象和验收约定，其中历史设计、验证规格及 testbench README 记录草稿和接入背景。将来自实现的行为保留为 `inferred`，缺少关键规则的义务保持 `open`。`confirmed` 的独立 expected 须来自启动时已提供且未变化、适用于该版本与场景的独立需求或协议。新增独立资料由操作者接入后重启核验。 RTL2Spec 设计文档 (归档路径：`../../../../inputs/rtl2spec/L2Slice_2_design_document_zh.md`) · 质量复核 (归档路径：`../../../../inputs/rtl2spec/L2Slice_2_document_quality_review.md`) · 语义复核 (归档路径：`../../../../inputs/rtl2spec/semantic_review.json`) · 历史设计规格 (归档路径：`../../../../inputs/context/current_design_spec.md`) · 历史验证规格 (归档路径：`../../../../inputs/context/current_verification_spec.md`) · 历史 README (归档路径：`../../../../inputs/context/current_testbench_README.md`)

## 工程与构建入口

工具脚手架登记 `ut_project/workspace.json` 为 schema 2，DUT 和 testbench 键均为 `l2_slice2_pipeline`。本轮 project-relative 环境和用例入口分别为 `env/__init__.py` 与 `tests`；`ut_project/pytest.ini` 的 `testpaths` 为 `tests`。唯一 fixture 注册入口登记为 `ut_project/conftest.py`，本轮盘点时尚未生成，原生 fixture 由后续环境阶段接通。工作区根的 `conftest.py` 有显式失败的占位 fixture，根 `pytest.ini` 的 `testpaths = testbenches` 属于原 suite 背景。后续实现沿用本轮已登记入口，按 env、transactions、model、checker、coverage、tests 落位。 [本轮 schema 2 登记](../../../workspace.json) · [本轮 pytest 配置](../../../pytest.ini) · 原 suite fixture (归档路径：`../../../../conftest.py`) · 原 suite pytest 配置 (归档路径：`../../../../pytest.ini`)

构建阶段调用 `BuildToffeeDUT()` 使用操作者登记配方，源文件为 `inputs/rtl/L2Slice_2.sv`，top 为 `L2Slice_2`；`filelist`、`rtl_defines`、`include_dirs` 为空，`timing=false`，`jobs=2`，构建预算 1800 秒。工程的 Toffee 原生包目录登记为 `dut`，当前没有预接入包或本轮构建回执。后续签名运行核对配置种子 1 是否实际传入原生构造器。 运行及构建配方 (归档路径：`../../../../ucagent-ut.yaml`) · Toffee 包配置 (归档路径：`../../../toffee.toml`)

## 固定接口与责任

RTL 导出 35 个端口（15 输入，20 输出，无双向口），固定两路、无可覆盖模块参数。表中位宽以 bit 计；地址字段为原始编码，存储地址单位、容量、合法范围及掩码粒度由目标独立合同定义。时钟上升沿采样，命令组使用高有效异步复位，回读寄存过程有独立时钟行为。 当前 RTL 端口声明 (归档路径：`../../../../inputs/rtl/L2Slice_2.sv#L46`) · 端口取证 (归档路径：`../../../../inputs/rtl2spec/evidence/ports.md`)

方向以 DUT 为准，`I/n` 和 `O/n` 分别表示 n 位输入和输出。两路同功能字段并列，方向和位宽各自标出。沿后观察均在寄存器更新及组合逻辑稳定后进行。表中子端生产者与消费者按逻辑接口标记，实际产品连接的证据见下文。 RTL 端口声明 (归档路径：`../../../../inputs/rtl/L2Slice_2.sv#L46`) · 端口 CSV (归档路径：`../../../../inputs/rtl2spec/evidence/ports.csv`) · RTL2Spec 附录 A (归档路径：`../../../../inputs/rtl2spec/L2Slice_2_design_document_zh.md#L317`)

| 端口及方向 / 位宽 | 写者 → 读者与采样 / 观察时刻 | 要求 |
| --- | --- | --- |
| `clock` I/1 | 平台 → 命令组和回读组，两个过程都取上升沿（111、139 行） | P-SELECT、P-PAYLOAD、P-ACK、P-RETURN、P-RESET |
| `reset` I/1 | 平台 → 命令组，高有效，断言沿异步清零，持续为高时上升沿继续清零（111–122 行） | P-RESET |
| `mbist_array` I/7 | 父侧 → 活动解码及数组寄存器，组合解码，非复位活动沿采样全 7 位（84–91、124–125 行） | P-SELECT |
| `mbist_all` I/1 | 父侧 → 活动解码及广播寄存器，组合决定活动资格，非复位活动沿采样（84–91、124–126 行） | P-SELECT |
| `mbist_req` I/1 | 父侧 → 活动解码及请求寄存器，组合参与活动判定，每个非复位上升沿都采样（84–91、130 行） | P-SELECT、P-ACK |
| `mbist_writeen` I/1、`mbist_readen` I/1 | 父侧 → 各自使能寄存器，非复位活动沿采样，两位的或同时决定载荷采样资格（124–131 行） | P-SELECT、P-PAYLOAD |
| `mbist_be` I/8、`mbist_indata` I/148 | 父侧 → 掩码及写数据寄存器，非复位活动沿且任一读写使能为 1 时同时采样（131–135 行） | P-PAYLOAD |
| `mbist_addr` I/13、`mbist_addr_rd` I/13 | 父侧 → 独立写地址及读地址寄存器，与掩码、写数据同沿采样（131–135 行） | P-PAYLOAD |
| `mbist_ack` O/1 | DUT 组合逻辑 → 父侧，采样 req 门控实时子 ACK，沿后和沿间稳定窗可观察（196 行） | P-ACK |
| `mbist_outdata` O/148 | 回读寄存器 → 父侧，活动沿后可读更新值，非活动沿和沿间保持（139–144、197 行） | P-RETURN、P-RESET |
| `toNextPipeline_0_array` O/6、`toNextPipeline_1_array` O/7 | 采样数组及本路传播逻辑 → 对应子侧，沿后观察路 0 低 6 位、路 1 全 7 位，未传播路为零（198、207 行） | P-SELECT |
| `toNextPipeline_0_all` O/1、`toNextPipeline_1_all` O/1 | 采样 all 与本路传播资格 → 对应子侧，沿后观察广播标志（199、208 行） | P-SELECT |
| `toNextPipeline_0_req` O/1、`toNextPipeline_1_req` O/1 | 采样 req → 两路子侧，沿后观察同一采样值（200、209 行） | P-ACK |
| `toNextPipeline_0_ack` I/1、`toNextPipeline_1_ack` I/1 | 各子侧 → DUT ACK 汇聚，两位实时组合输入，沿间变化稳定后可比较父 ACK（196 行） | P-ACK |
| `toNextPipeline_0_writeen` O/1、`toNextPipeline_1_writeen` O/1 | 采样写使能与本路传播资格 → 对应子侧，沿后观察（201、210 行） | P-SELECT |
| `toNextPipeline_0_readen` O/1、`toNextPipeline_1_readen` O/1 | 采样读使能与本路传播资格 → 对应子侧，沿后观察（205、214 行） | P-SELECT |
| `toNextPipeline_0_be` O/8、`toNextPipeline_1_be` O/1 | 掩码寄存器 → 对应子侧，沿后观察路 0 全 8 位、路 1 bit 0，持续输出（202、211 行） | P-PAYLOAD |
| `toNextPipeline_0_indata` O/148、`toNextPipeline_1_indata` O/137 | 写数据寄存器 → 对应子侧，沿后观察路 0 全 148 位、路 1 低 137 位，持续输出（204、213 行） | P-PAYLOAD |
| `toNextPipeline_0_addr` O/10、`toNextPipeline_1_addr` O/13 | 写地址寄存器及本路传播逻辑 → 对应子侧，沿后观察路 0 低 10 位、路 1 全 13 位，未传播路为零（203、212 行） | P-PAYLOAD |
| `toNextPipeline_0_addr_rd` O/10、`toNextPipeline_1_addr_rd` O/13 | 读地址寄存器及本路传播逻辑 → 对应子侧，与写地址相同的位宽和观察条件（206、215 行） | P-PAYLOAD |
| `toNextPipeline_0_outdata` I/148、`toNextPipeline_1_outdata` I/137 | 各子侧 → 回读寄存器，取活动上升沿前所选路的数据，路 1 向父接口高位补 11 位零（139–144 行） | P-RETURN |

除父回读口外，上表输出在异步复位断言后也有稳定观察点，见 P-RESET。产品对端何时把某个电平或字段认作有效事务由 OPEN-CTRL-01、OPEN-ACK-01、OPEN-DATA-01 跟踪。

| 责任层 | 本轮可观察范围与未证明义务 |
| --- | --- |
| 上游 MBIST 控制器与系统集成 | 父侧命令编码、合法请求及 req/all 时序、复位释放和最终数据消费属于上游。操作者提供的同基线连接旁证描述 `Slice_2.mbistPl` 及 `CoupledL2` 中九个上层命令绑零；对应集成源码未纳入当前闭包，系统可达性仍需同基线连接和合法激励核对。 |
| `L2Slice_2` 叶级 | 公开端口可独立驱动父命令、两路子 ACK/回读数据、时钟和复位，可观察两路转发命令及父 ACK/回读。局部命令字段采样、子端转发、ACK 汇聚及本地回读更新属于本层；公开接口没有 ready、响应 valid/tag、错误/取消或目标提交见证。 |
| 下游子通路与 SRAM 目标 | 同基线旁证描述路 0 接 Directory_2、路 1 接 DataStorage_2，并描述子 ACK 与采样 req 的结构关系。目标真正接受、资源占用和释放、SRAM 写提交、返回字的身份和有效窗口需目标协议及事件证据；父侧真正消费需父控制器见证。 |

公开端口可驱动的编码和沿间组合可用于已知值诊断。产品合法时序还需要生产者的许可、编码和时序合同，以及父子接线的同基线证据。局部命令采样、公开 ACK 电平与本地回读更新各有自己的观察点。真实目标接受、存储提交和父侧消费是三个待独立取证的事件，当前无法从这些可见电平建立逐事务完成义务。 RTL 时序与输出 (归档路径：`../../../../inputs/rtl/L2Slice_2.sv#L84`) · 静态设计的责任与结构旁证 (归档路径：`../../../../inputs/rtl2spec/L2Slice_2_design_document_zh.md#设计概览`)

## 重点风险

| 风险 | 本阶段识别的诊断边界 |
| --- | --- |
| 路由与历史 | 静态解码为路 0 `0x35–0x3e`、路 1 `0x3f–0x46`。关注边界、空选、广播及未活动沿保持。采样 req、选择/使能和载荷的更新条件不同，广播和回读选择也有不同来源。 |
| 位宽与资格 | 路 0 数组/地址低位映射，路 1 数据/掩码低位映射与返回高 11 位零扩展。数组、使能、地址和掩码/数据的输出资格不同。关注读写同拍、旧载荷保持和高位污染，保留产品合法域缺口。 |
| ACK 与回读相位 | 静态关系中实时子 ACK 组合汇聚受采样 req 门控，回读使用活动上升沿前的选择。关注非选路 ACK、沿间变化、跨路切换、空选择与保持。现有资料未给出目标等待上界或子数据有效期。 |
| 复位与未知值 | 命令组异步清零；回读没有独立复位分支，可在活动时钟沿更新或保持。关注活动/非活动复位交叠、首个有效读回、未初始化回读、未知选择及仿真器可观察性。已知值诊断要求相关输入和沿前历史确定。 |

## 叶级诊断前提与时序

对每个观察窗，先固定会参与判定的输入位，建立该窗所需的沿前历史，并区分沿前采样和沿后稳定输出。以受控复位建立已知命令状态，以活动上升沿建立已知回读字。验证保持时先写入与新输入可区分的历史，区分空选、路 0、路 1 以及采样 all 为 1 的传播历史。尚无已知回读更新时，保持的字可以未知。复位断言和释放在可区分的时刻安排，避免与采样沿的驱动竞争。ACK 对照在沿前、沿后及改动子 ACK 后的稳定沿间窗口观察。回读对照在沿前给出不同的两路数据签名，核对活动沿后更新以及沿间保持。 静态时序与边界 (归档路径：`../../../../inputs/rtl2spec/L2Slice_2_design_document_zh.md#L78`) · RTL 采样过程 (归档路径：`../../../../inputs/rtl/L2Slice_2.sv#L111`)

记 `A = mbist_all | (mbist_req & 当前数组命中)`，命中集合为闭区间 `0x35–0x3e` 和 `0x3f–0x46`。`S0/S1` 是对采样数组的两路解码，`D0/D1` 是各路 `S` 与采样 all 的或，`q` 是采样 req。两路 `S` 对已知数组互斥，采样 all 可使两路 `D` 同时为 1。命令输出用沿后稳定的 `D`，同一时钟沿的回读用沿前的 `S`，故跨路切换时能够看到新命令与旧选择对应的回读。当前 all 为 1 可独立触发活动沿，包括 req 为 0 或数组无匹配的情形。已建立旧选择或旧广播时，非活动沿保留命令资格及地址，req 仍按 P-ACK 更新。活动沿读写使能均低时，可更新传播资格并带出原采样地址，载荷组保持。 活动与选择解码 (归档路径：`../../../../inputs/rtl/L2Slice_2.sv#L84`) · 资格与载荷采样 (归档路径：`../../../../inputs/rtl/L2Slice_2.sv#L123`) · 输出赋值 (归档路径：`../../../../inputs/rtl/L2Slice_2.sv#L196`)

非复位活动沿且任一读写使能置位时，至少一路传播。读写可同时置位并同时向传播路呈现，目标端的读写并发与优先级继续由 OPEN-DATA-01 承接。诊断可独立改变两个地址的高 3 位、写数据高 11 位、掩码高 7 位及 bit 0。路 0 的两个地址高 3 位和数组高 1 位在各自子口被裁掉，路 1 的写数据高 11 位和掩码高 7 位在各自子口被裁掉。路 1 回读高 11 位为 DUT 生成的零。需由消费方合同证明各位的单位、含义及是否允许丢弃。 载荷与位宽复核 (归档路径：`../../../../inputs/rtl2spec/L2Slice_2_design_document_zh.md#L119`) · RTL 子口适配 (归档路径：`../../../../inputs/rtl/L2Slice_2.sv#L198`)

叶级诊断可驱动全部 128 个已知数组编码、独立 all/req、同时读写、仅未选路 ACK 或无 ACK 的沿间窗口。无匹配编码（如 `0x00`、`0x34`、`0x47`、`0x7f`）仍可揭示空选和旧选择保持的差异。产品域须核对真实控制器的许可、编码、保持与撤销规则，子目标的地址/掩码与并发规则，以及当前父子连接能形成的历史。同基线结构旁证所述命令绑零会使该系统入口无法主动发出 MBIST 命令，尚需重读相应集成源码确认。局部采样、子线电平与父侧有效事务之间还需分别建立事件关联。 派工的证据要求 (归档路径：`../../../../inputs/context/assignment.md#L26`) · 连接旁证 (归档路径：`../../../../inputs/rtl2spec/L2Slice_2_document_quality_review.md#L33`)

五个 `P-*` 的来源由 RTL2Spec 相应行为条款、语义复核和本规格端口表中的实际 RTL 位置交叉定位，均为 `inferred`。这些关系可用于设计有区分力的叶级诊断。独立正确性仍待适用的生产者、消费者或平台协议。结构化要求中的 `OPEN-*` 关联下表的承接者及关闭证据。行为分组及拟检查点在本规格结构化块中登记，后续阶段接通实际比较与运行证据。 静态行为条款 (归档路径：`../../../../inputs/rtl2spec/L2Slice_2_design_document_zh.md#L99`) · 语义复核 (归档路径：`../../../../inputs/rtl2spec/semantic_review.json`)

## 行为族来源与责任归属

| 行为族 | 静态候选与叶端反查 | 产品边界及要求 |
| --- | --- | --- |
| G-SELECT | 原文 101–117 行；RTL 84–91、102–110、124–129、198–199、201、205、207–208、210、214。父命令 array/all/读写使能到两路对应字段，活动沿更新、非活动沿保持、广播双路。 | P-SELECT inferred；OPEN-CTRL-01 |
| G-PAYLOAD | 原文 119–135 行；RTL 131–135、202–204、206、211–213、215。两路地址有资格门控，掩码及数据持续映射，读写可同时采样。 | P-PAYLOAD inferred；OPEN-DATA-01 |
| G-ACK | 原文 137–153 行；RTL 130、196、200、209。采样 req 与实时两路 ACK 分别观察，非选路仍参与汇聚。 | P-ACK inferred；OPEN-ACK-01 |
| G-RETURN | 原文 155–171 行；RTL 139–144、197。两路子数据到父回读，活动沿前选择、位宽补零、非活动保持。 | P-RETURN inferred；OPEN-DATA-01、OPEN-ACK-01 |
| G-RESET | 原文 173 起；RTL 111–122、139–144、180–190。平台 reset 到命令组清零和独立回读。 | P-RESET inferred；OPEN-RESET-01 |
| G-LIFECYCLE | 原文 46–76、298–301 行；质量复核 33–51 行。父侧发射、子目标接受、资源及写提交、返回有效与消费、取消，均缺可关联真实事件。 | OPEN-CTRL-01、OPEN-ACK-01、OPEN-DATA-01、OPEN-RESET-01 |
| G-X | 原文 302 行；RTL 145–195。初始化宏、未知选择、未知返回历史。 | OPEN-X-01 |
| G-EXEC | 原文 303 行；质量复核 56–92 行。构建、运行、覆盖以及其他证明。 | OPEN-EXEC-01 |

双向复核以原始设计文档的功能行为、资源表、事务阶段、端口表及开放项为来源，再由 RTL 的输入/输出和状态写者反查上表：15 个输入对应平台时钟复位、父侧九命令字段、四个子 ACK/数据字段；20 个输出对应两路各九命令、父 ACK 和回读。九个命令寄存字段和一个回读字均有本层归属。地址高位丢弃、数组低位映射、无 ready/valid/tag/error、无释放或取消证据分别由上表的数据、准入、生命周期和复位开放项承接。实际父子绑定只能引用质量复核 35–44 行的操作者旁证；闭包缺少 CoupledL2、Slice_2、L2Directory_2 和 L2DataStorage_2 原件，不能确认生产端合法历史、目标内部资源或最终消费。产品 MBIST 算法及目标存储内容属于外部责任，须由相应控制器和目标规格及真实事件关闭。

尚未分类或待补来源逐项登记：产品非法编码/错误处置的定义缺控制器规格（OPEN-CTRL-01）；位宽裁剪后的字段单位及掩码粒度缺目标规格（OPEN-DATA-01）；资源、完成身份与时间上界缺生命周期合同（OPEN-ACK-01）；复位释放/取消缺平台合同（OPEN-RESET-01）；未知值及宏配置的实际构建证明缺四态证据（OPEN-X-01）；未执行的六类验证及综合保留 OPEN-EXEC-01。其余原文中的证据索引、配置和静态复核元数据将在逐行映射中定位，静态材料不提供独立正确性确认。已归属全部现有 ID，产品需求全集仍因上述来源缺失而开放。

## 可独立判定的功能义务及来源对账

每个稳定 P-ID 内含以下分别比较的义务，检查点采用原文 CK-ID 保持追溯；不同触发及结果域在后续场景中分别落实。原文 FC/CASE/COV 是计划索引。

| 要求 | 独立观察义务 | 来源与判定边界 |
| --- | --- | --- |
| P-SELECT | 当前 A 的资格；数组/广播/两个使能共同更新或保持；两路 D 选择及数组位宽；沿间保持；资格地址门控联合 CK-PAYLOAD。 | 原文 103–115、229、240、263、276、284、483–491 行；已知端口诊断 inferred，产品编码 OPEN-CTRL-01。 |
| P-PAYLOAD | 四字段整体更新或保持，读写使能单项即够；两地址独立；两路地址门控；掩码和数据持续映射；位宽裁剪；双使能联合 CK-SELECT。 | 原文 121–133、230、241、264、277、285、497–505 行；已知诊断 inferred，实际存储含义 OPEN-DATA-01。 |
| P-ACK | 非复位每沿 req 独立采样并双路广播；q 与两路实时 ACK 真值表；沿间响应、无累积；等待观察和对入口/回读无反馈门控联合 CK-SELECT/PAYLOAD/RETURN。 | 原文 139–151、231、242、265、278、286、511–519 行；已知诊断 inferred，真实完成 OPEN-ACK-01。 |
| P-RETURN | A=1 时依据旧数组选路、零扩展或取零；新数组只作用后续；当前 all/读写/ACK 不直接选路；非活动及沿间保持。 | 原文 157–169、232、243、266、279、287、525–533 行；已知诊断 inferred，有效字身份 OPEN-DATA-01，消费 OPEN-ACK-01。 |
| P-RESET | 九字段异步清零、持续复位优先；回读沿间保持、复位内活动采零与不活动保持；释放首拍及后续重新取样。 | 原文 175–189、233、244、267、280、288、539–547 行；已知诊断 inferred，四态初值 OPEN-X-01，实际取消 OPEN-RESET-01。 |
| OPEN-CTRL-01 | 生产者许可、编码、字段稳定、保持撤销、非法处理、真实绑定及发射逐项核对。 | 原文 298、406–415 行；质量复核 35–48 行；缺独立控制器合同及集成源码。 |
| OPEN-ACK-01 | 目标接受、占用释放、背压、等待与在途上界、ACK 归属及消费逐项核对。 | 原文 299、255、415 行；质量复核 49 行；缺真实事件及独立生命周期。 |
| OPEN-DATA-01 | 地址单位和合法域、位语义和掩码粒度、读写并发、提交位置、返回身份/对齐/有效窗分别核对。 | 原文 300、131、167 行；质量复核 50 行；缺独立存储合同。 |
| OPEN-RESET-01 | 平台释放、在途终态、允许提交及禁止副作用、资源释放和首个有效返回分别核对。 | 原文 301、185 行；质量复核 51 行；缺独立平台和接口取消合同。 |
| OPEN-X-01 | 初值、未知选择/当前输入及 X/Z 的传播、采样、保持和比较分别核对。 | 原文 302、187、254 行；质量复核 52 行；缺四态合同和设施。 |
| OPEN-EXEC-01 | 构建、冒烟、仿真、回归、覆盖、断言编译、formal、综合分别取证。 | 原文 303、310–314 行；质量复核 56–92 行；待阶段执行。 |

## 检查器取证与观察精度

五个 CK 的 expected 来自施加给 DUT 的独立测试输入、沿前历史账及原始静态设计条款。历史账只在各自资格成立的时刻更新，不能从 DUT 输出反读预期。通过这种比较只能支持当前基线候选关系的诊断结论；真正产品正确性需独立控制器、目标与平台合同。实现须记录真实驱动及沿前输入、沿后稳定的全部输出快照、相位/事件序号、每字段 expected/actual 与比较结果、正控制接受及负控制拒绝；涉及同拍多个 CK 的义务分别核对，任何一项漏比较均不可记为 checked。完成必须结清规划的每一观察窗，包含保持、无 ACK、空选择与复位的独立对照；实际接收或消费的逐身份义务只在有合同与真实事件时定义。功能覆盖采样关联实测及通过的 CK，禁止仅凭场景标签采样，未运行仍为 planned。

| 字段/义务 | RTL 写者、读者及实际观察路径 | 精度和关闭条件 |
| --- | --- | --- |
| 父数组输入及采样状态7位、路0端口6位、路1端口7位 | 125 行采样，102–110 行按全7位解码，198/207 行传播；IO-002/013/024 | CK-SELECT 逐位诊断，路0 bit6 在广播等路径被裁剪；未证明消费者不需要，OPEN-CTRL-01 由控制器/目标确认编码与适用路径。 |
| 写、读地址各13位；路0各10位、路1各13位 | 133/135 行采样，203/206/212/215 行读取且按 D 门控；IO-008/011/019/022/030/033 | CK-PAYLOAD 分别激励高3位及低10位；无目标地址容量、单位或别名合同，OPEN-DATA-01 保留。 |
| 掩码8位、路1 bit0；写数据148位、路1低137位 | 132/134 行采样，202/204/211/213 行无资格门控；IO-007/009/018/020/029/031 | CK-PAYLOAD 独立变化被裁剪位和保留位；目标掩码粒度及裁剪高位的实际语义未知，OPEN-DATA-01 保留，不借位宽判正确。 |
| 两路请求/ACK 与父汇聚 | 130、196、200、209 行，IO-004/005/015/016/026/027 | CK-ACK 可比较电平，全局接受/占用/释放/消费的观察点缺失；OPEN-ACK-01 需真实事件与时序身份合同。 |
| 路0回读148、路1回读137、父148 | 139–144、197 行，IO-012/023/034 | CK-RETURN 观察高11位零扩展与沿前选择，不能由补零判有效字身份；OPEN-DATA-01/ACK-01 承接。 |
| 命令复位及回读、四态 | 111–122、139–144、145–195 行；IO-000/001及全部输出 | CK-RESET 比较已知历史，缺取消、错误、真实首响应，OPEN-RESET-01；未知初值与宏形态需保真四态证据，OPEN-X-01。 |
| 产品级准入、存储及完成 | 叶级无 ready、返回 valid/tag、目标提交、取消、资源释放、消费事件，外部四个源码仅有旁证 | CK-OPEN-CTRL/ACK/DATA/RESET 列为待取得独立合同及真实对端观察；不能以本地寄存更新或父 ACK 替代。 |

后续环境 bind 应核验固定35端口的方向和位宽，基线/参数/端口变化时重新审阅各裁剪和观察义务；缺失字段不得在比较器中静默补值。所有 CK 均为方案，OPEN 的比较与完成条件需相应证据后才能执行。

## 开放项和关闭依据

| ID | 状态 | 待证明事项 | 关闭依据与承接 |
| --- | --- | --- | --- |
| `OPEN-CTRL-01` | OPEN | 控制器命令、合法数组/地址、req/all 时序、产品可达性及非法输入处置 | 控制器或集成负责人提供同基线独立协议与实际父级接线，补核合法/非法正反对照。 |
| `OPEN-ACK-01` | OPEN | 真实目标接受、占用/释放、ACK 合法时刻及父端消费；等待及在途约束 | 子目标与父控制器负责人提供独立生命周期、关联和时序合同，再观察真实接受、释放及消费事件。 |
| `OPEN-DATA-01` | OPEN | SRAM 合法地址、掩码粒度、并发读写、真实写提交、返回身份及有效窗口 | 存储与接口负责人提供独立规格、写提交和读回对齐/识别合同，结合具区分力的真实目标对照。 |
| `OPEN-RESET-01` | OPEN | 平台复位释放、在途取消、恢复及首个有效读回 | 平台与父子接口负责人提供复位和撤销/恢复合同，补齐在途、首响应和禁止副作用的真实对照与完成证据。 |
| `OPEN-X-01` | OPEN | X/Z 驱动与传播、未知选择及未初始化回读的采样和比较 | 平台与验证负责人定义四态合同，采用可观测四态的设施和正反对照；已知值或二态运行只支持其实际观测范围。 |
| `OPEN-EXEC-01` | OPEN | 当前构建、冒烟、功能运行、回归和覆盖均未取得证据；断言编译、formal 及综合在输入文档中仍为 Unrun | 验证方完成本任务范围内原生构建、后续执行、checker 正反对照、完成性和签名覆盖复核；断言编译、formal 及综合各按对应承接范围取得独立证据，未执行范围保留。 |

开放项沿用已接收的稳定 ID，关联范围和原始出处见 RTL2Spec 开放项 (归档路径：`../../../../inputs/rtl2spec/L2Slice_2_design_document_zh.md#开放项`)。

## 覆盖与退出约定

- Native 覆盖门槛为 line **99%**、branch **99%**、toggle **90%**。功能覆盖对每个正权重 cover group、point 和 cross 分别应用默认 **100%**，只有验证合同明确声明其他目标时采用该目标。本阶段未约定例外；必验场景及缺口审阅按现行策略执行。 覆盖策略 (归档路径：`../../../../COVERAGE-POLICY.json`)
- 后续按实际证据逐项对账：合法激励到达、实际比较、独立 expected、必需的完成义务及成对正反控制。对覆盖缺口记录缺要求、缺用例、缺观察或有依据的不适用，标出证据、影响、承接方及关闭动作。按当前 RTL、构建、实际 seed 和精确 nodeid 绑定签名运行、波形及覆盖。
- 报告可以交付证据与缺口，保留真实 `FAIL`、`ERROR`、`UNCERTAIN` 及其他实际终态。已执行且依据不足才可归 `UNCERTAIN`；未运行或无法观察的范围写入规格。硬件验收要求适用的独立合同、当前真实执行、规定覆盖、完成证据及必验失败与缺口的处置；必验项未闭合时保留 `FAIL` 或 `INCOMPLETE`。构建、冒烟、功能及覆盖分别报告。
- 输入盘点、工程入口及范围约定沿用已验收记录。本阶段补齐 DUT 功能、端口要求、行为分组、检查点及来源追溯。原生构建、执行、功能判定和覆盖复核由对应阶段完成。

```yaml
kind: design
dut: l2_slice2_pipeline
behavior_groups:
  - id: G-SELECT
    behavior: 命令选择和广播传播
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L101
    responsibility: 叶级按活动条件采样及传播数组和操作资格；父控制器负责合法编码和发射，回读选择另属 G-RETURN。
    requirements: [P-SELECT, OPEN-CTRL-01]
  - id: G-PAYLOAD
    behavior: 公共载荷更新与两路位宽适配
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L119
    responsibility: 叶级按操作资格更新或保持四字段并映射到子口；Directory/DataStorage 承接地址、掩码、并发及提交语义。
    requirements: [P-PAYLOAD, OPEN-DATA-01]
  - id: G-ACK
    behavior: 采样请求广播与实时应答汇聚
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L137
    responsibility: 叶级负责 req 采样及 ACK 电平组合；真实接受、资源释放、等待上界和父端消费由 G-LIFECYCLE 承接。
    requirements: [P-ACK, OPEN-ACK-01]
  - id: G-RETURN
    behavior: 活动沿前选择与回读采样保持
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L155
    responsibility: 叶级负责148位本地字更新与保持；子目标提供有效数据及身份，父控制器负责消费。
    requirements: [P-RETURN, OPEN-DATA-01, OPEN-ACK-01]
  - id: G-RESET
    behavior: 命令复位、回读历史与恢复边界
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L173
    responsibility: 叶级负责异步命令清零与独立回读行为；平台及父子对端承接释放和真实在途取消。
    requirements: [P-RESET, OPEN-RESET-01]
  - id: G-LIFECYCLE
    behavior: 生产者准入、目标接受提交与父端完成
    source: inputs/rtl2spec/L2Slice_2_document_quality_review.md#L33
    responsibility: 产品级义务开放；同基线集成连接仅有旁证，叶级无 ready、tag、valid、提交、释放或取消事件。控制器、目标、集成负责人补齐协议与事件。
    requirements: [OPEN-CTRL-01, OPEN-ACK-01, OPEN-DATA-01, OPEN-RESET-01]
  - id: G-X
    behavior: 初始化及未知值的驱动与传播
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L302
    responsibility: 平台和验证方确认四态合同与构建初始化条件；已知历史仅支持二态叶级诊断。
    requirements: [OPEN-X-01]
  - id: G-EXEC
    behavior: 当前基线验证证据与适用范围
    source: inputs/rtl2spec/L2Slice_2_document_quality_review.md#L56
    responsibility: 验证方取得原生构建、运行、checker、覆盖及完成性证据；断言编译、formal、综合由相应承接方提供。
    requirements: [OPEN-EXEC-01]
requirements:
  - id: P-SELECT
    statement: 在非复位活动上升沿采样数组、all 和两项读写使能。非活动沿保留四项历史。两路各由采样数组命中或采样 all 取得传播资格。
    precondition: 沿前 array、all、req、读写使能及 reset 已知且稳定。比较保持时已有已知采样历史。A 由当前 all 或当前 req 与数组命中决定。
    observation: 核对两路 array、all、writeen 和 readen。传播路显示采样数组的对应位及采样标志，未传播路的这些字段为零。地址门控见 P-PAYLOAD，req 独立见 P-ACK。
    timing: 在上升沿采样后比较稳定输出。父命令沿间变化时，已采样的子命令字段保持至下一符合资格的沿或异步复位。当前 all=1 可在 req=0 时形成活动沿，采样后两路均传播。
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L101
    basis: inferred
    next_action: 以边界命中、无命中、旧选择保持和旧广播保持设计诊断检查点。由 OPEN-CTRL-01 确认当前生产者编码、传播语义和产品可达性。
  - id: P-PAYLOAD
    statement: 非复位且 A=1 并且当前读写使能至少一位为 1 时，同时采样 be、addr、indata 和 addr_rd。其余非复位沿保持四字段。读写同拍可同时呈现两使能。
    precondition: 已知 A、读写使能、reset 和相关载荷。保持及门控检查具备已知沿前载荷和采样传播历史，使用可独立区分的两个地址及高低位模式。
    observation: 路 0 输出全 8 位 be、全 148 位 indata、两地址低 10 位。路 1 输出 be 的 bit 0、indata 低 137 位、两地址全 13 位。be 与 indata 持续输出采样位，两地址各由本路 D 门控。
    timing: 在采样沿后等待输出稳定。任一读写使能已足以更新全部字段。A=1 且读写均低时载荷保持，传播资格仍可更新。沿间可观察载荷保持，子 ACK 电平不参与采样。
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L119
    basis: inferred
    next_action: 规划载荷更新、保持、资格差异和位宽边界的诊断对照。由 OPEN-DATA-01 核实裁剪位的消费语义、地址域、掩码粒度及真实提交和读写并发规则。
  - id: P-ACK
    statement: 每个非复位上升沿独立采样 req 为 q，两路子 req 均为 q。父 ACK 为 q 与两路实时 ACK 的按位或相与。
    precondition: 父 req、reset 和两路子 ACK 的相关观察窗为已知值，已由前一时钟沿或复位建立已知 q。子 ACK 可在沿间独立驱动。
    observation: 两路子 req 和父 ACK。q=0 时父 ACK 为零。q=1 时，子 ACK 组合 00 返回零，01、10、11 返回一，未选路可单独贡献。
    timing: req 的变化在非复位采样沿后生效，包括 A=0 时。子 ACK 翻转在沿间组合稳定后可见，无 ACK 累积、等待两路或反向门控。q=1 且双 ACK 低仅描述观察窗电平。
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L137
    basis: inferred
    next_action: 分别对照沿前后 q、沿间 ACK、空选和仅未选路 ACK。由 OPEN-ACK-01 核实合法 ACK 时刻、实际目标接受、占用释放和父端消费。
  - id: P-RETURN
    statement: 活动上升沿用沿前数组选择采样对应子回读字。路 0 直接取 148 位，路 1 将 137 位零扩展到 148 位，空选择取零。非活动沿保持回读。
    precondition: 沿前 A 与采样数组历史已知，所选子回读数据已知且沿前稳定。比较保持时先获得已知回读字。选择使用沿前采样数组的两个互斥解码。
    observation: 沿后稳定的 mbist_outdata，包括路 1 高 11 位零、空选零、跨路切换时旧路特征值和非活动保持。
    timing: 同沿新数组供后续活动沿使用。沿间子数据变化无直接路径。采样资格来自 A，读写使能及 ACK 无额外门控。all 可触发活动，回读来源仍由沿前数组确定。复位关系见 P-RESET。
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L155
    basis: inferred
    next_action: 用两路独立数据签名规划空选、跨路、广播、首活动沿和沿间保持对照。由 OPEN-DATA-01 确认返回身份与有效窗口，由 OPEN-ACK-01 确认父端消费。
  - id: P-RESET
    statement: 高有效异步复位清零九个命令寄存字段。回读寄存器独立按活动上升沿采样，复位断言本身保持其值。
    precondition: 在可区分的非时钟采样时刻断言或释放复位。为保持对照建立非零命令和已知回读历史。用已稳定的复位与已知 A 区分活动和非活动复位交叠。
    observation: 断言后稳定的全部子命令口与父 ACK 为零。父回读在断言时保持，复位稳定后活动沿按沿前空选择采零，非活动沿继续保持。
    timing: reset 上升时异步清命令，reset 为高时上升沿继续清命令。释放本身不采样。只要沿前数组仍为复位清零值，释放后首活动沿就取空选零，同时可采样新的命令选择供后续沿使用。
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L173
    basis: inferred
    next_action: 规划异步断言、活动与非活动复位沿、释放首拍和随后活动沿对照。由 OPEN-RESET-01 确定平台释放与取消合同，由 OPEN-X-01 确定未知初值规则。
  - id: OPEN-CTRL-01
    statement: 产品控制器的命令准入、数组与地址编码、req/all 的合法组合与历史、非法输入处置和实际可达路径待确认。
    precondition: 按 public-292ba8ef6 / DefaultConfig 的真实父级连接，由生产者发出命令。
    observation: 父控制器的许可和发射事件、九个命令字段及其到叶端的绑定。当前仅有叶端字段和集成结构旁证，缺生产者合同与真实发射证据。
    timing: 发射、字段稳定、保持与撤销的时间关系待协议定义。
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L298
    basis: open
    next_action: 控制器与集成负责人提供同基线独立协议和父级接线源码，核实命令绑零边界及合法或非法编码、时序的成对对照。
  - id: OPEN-ACK-01
    statement: 真实目标的命令接受、资源占用与释放、ACK 归属及父端消费规则待确认，涉及在途上限、背压与等待界。
    precondition: 生产者发出合法命令，子目标分别进入其真实许可与资源历史。
    observation: 目标接受事件、占用与释放事件、关联的 ACK 及父控制器实际消费事件。当前叶级只导出 ACK 和采样 req，没有可关联的接受、资源或消费见证。
    timing: 独立合同需给出 ACK 最早与最迟合法窗口及与接受、资源释放、父端消费之间的顺序。现有电平关系无法给出完成界。
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L299
    basis: open
    next_action: 两路目标及父控制器负责人提供独立协议、生命周期与身份映射。用同基线真实事件对账接受、占用释放和消费，并区分单路 ACK 与广播所需的完成条件。
  - id: OPEN-DATA-01
    statement: SRAM 地址单位与合法域、掩码粒度、并发读写、实际写提交及读回字的事务身份与有效窗口待确认。
    precondition: 目标按独立合同接受可区分的地址、数据和掩码，建立真实存储前态与关联身份。
    observation: 真实目标的写提交或可归因的存储状态变化、读响应身份与数据有效证据。叶级只能观察适配后的字段和本地回读字，缺少提交、valid 和 tag。
    timing: 读写优先级、提交点、返回延迟及对齐和有效窗口由存储及接口合同定义，父端消费时序由 OPEN-ACK-01 承接。
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L300
    basis: open
    next_action: 存储和接口负责人提供独立位语义、地址与掩码规格、提交和返回关联规则，随后核对可区分地址、并发和提交正反对照及有效窗口。
  - id: OPEN-RESET-01
    statement: 平台复位释放、在途命令取消、已提交副作用边界、恢复和首个有效读回待确认。
    precondition: 有真实已接收或已提交命令时发生复位，复位后发出可区分的新命令。
    observation: 父子控制器的取消或保留、资源释放、提交、返回和消费事件及恢复后的第一个有效响应。叶级命令清零或回读采零无法辨认这些终态。
    timing: 复位断言生效、释放窗口、在途状态优先级和重新开放的时间关系待平台及接口合同确认。
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L301
    basis: open
    next_action: 平台与父子接口负责人提供释放、取消及恢复合同，用复位前后不同事务的真实终态与禁止副作用见证关闭。
  - id: OPEN-X-01
    statement: 四态输入、未知选择和未初始化回读的驱动、传播、采样、比较与诊断处置待确认。
    precondition: 使用能保真表示 X/Z 的设施，区分已知输入、未知当前输入和未知沿前历史。
    observation: 各相关输入与内部选择历史的四态见证及稳定输出，不以二态转换后的值填补缺失观察。
    timing: 初始化、复位及采样沿前后与沿间的传播和比较规则待平台与验证合同定义。
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L302
    basis: open
    next_action: 平台与验证负责人明确四态合同，核对实际构建的初始化配置与仿真设施能力，执行已知和未知的四态正反对照。
  - id: OPEN-EXEC-01
    statement: 当前基线的构建、冒烟、功能运行、回归及覆盖证据待取得，断言编译、formal 和综合保留各自的未执行状态。
    precondition: 后续阶段按登记配方构建真实 DUT，接通环境、判据和当前输入范围。
    observation: 原生构建回执、签名 run、实际种子、精确 nodeid、checker 对照和完成证据及覆盖。断言编译、formal 和综合按各自交付范围引用证据。
    timing: 在对应阶段取得证据并复核，当前输入静态复核的 Unrun 状态不提供动态证据。
    source: inputs/rtl2spec/L2Slice_2_design_document_zh.md#L303
    basis: open
    next_action: 验证方于对应阶段按既定门槛分别记录检查及真实结果。其余未执行项目由对应责任方补证，保留实际缺口。
checkpoints:
  - id: CK-SELECT
    requirement: P-SELECT
    stimulus: 复位低且相关位已知，遍历全部 128 个 array 及 all/req 四组合，建立空、路0、路1、旧 all 双路的沿前历史；改变读写使能和 ACK，命中与未命中编码均为叶级诊断，产品准入待 CK-OPEN-CTRL。
    observation: 保存沿前 clock/reset、mbist_array/all/req/writeen/readen 及输入历史；上升沿后稳定同时读取 toNextPipeline_0/1_array、all、writeen、readen（数组6/7位），沿间改变父命令再读；两地址另与 CK-PAYLOAD 联合比较。
    comparison: 候选期望来自静态条款 L103–115 与受控输入账，A=0 沿保留，A=1 沿取四项，路0范围0x35–0x3e、路1范围0x3f–0x46，采样 all 可双路，关闭路四字段为零。比较全部八字段和连续窗口日志；正对照命中端点及旧选择保持，反对照注入清空旧选择、错误端点、广播需 req、当前数组直通及错误位宽并要求 checker 拒绝。完成须每个规划历史/当前组合实测且比较，地址由 CK-PAYLOAD、req 由 CK-ACK 同拍对账；覆盖仅在比较后采样。缺独立产品规则。
  - id: CK-PAYLOAD
    requirement: P-PAYLOAD
    stimulus: 先建立非零已知载荷历史，变化独立 read/write 地址、be bit0/高7位及 data 低137/高11位。A=0/1 与 readen/writeen 四组合，ACK=00及非零；单路和双路更新，空传播只走可达保持历史。
    observation: 沿前观察 mbist_be[7:0]、mbist_addr[12:0]、mbist_addr_rd[12:0]、mbist_indata[147:0] 及资格，沿后同时采两路 be/addr/addr_rd/indata 全位宽并联合 CK-SELECT 的两个使能。沿间改变载荷再次读两路。
    comparison: 候选账以输入四元组和更新时间预测，A 且任一使能更新整组，否则保留；路0 be8/data148/两址低10，路1 be bit0/data低137/两址13；仅地址按 D 门控，mask/data 永远随已知历史。正对照两地址异值、高位切换和读单/写单/双/无使能，反对照注入地址互换、错截断、未选路数据清零或 ACK 阻断更新。逐字段比较、拒绝坏样本并结清每个计划窗，覆盖只采已比较且可达的组合；目标存储位语义及写提交待 CK-OPEN-DATA。
  - id: CK-ACK
    requirement: P-ACK
    stimulus: 复位低，建立 sampled req 的两值及空/单路/双路传播历史；独立翻转两个子 ACK 四组合，含未选路独自为1、两路同时为1、req 沿间改变再采样撤销、q=1且ACK=00持续多个窗；同时改变可采样命令及回读。
    observation: 记录沿前的 mbist_req、toNextPipeline_0_ack、toNextPipeline_1_ack；上升沿前后及不跨沿的子 ACK 改变稳定后，同时观察 toNextPipeline_0_req、toNextPipeline_1_req、mbist_ack。
    comparison: 由输入历史的最后非复位 req（或复位零）推 q，两子 req 均等于 q；q=0 所有组合返回0，q=1 仅00为0；沿间用同一 q 和当前 ACK。正对照撤销时仍有 ACK 以及无匹配时 req 仍广播；反对照注入 AND、selected 门控、实时父 req 门控、ACK 寄存或累积。逐窗比三输出且与 CK-SELECT/PAYLOAD/RETURN 联合核对 ACK=00 仍更新。完成为规定序列全部比较含等待窗口，不能推真实等待界或接受/消费，后者待 CK-OPEN-ACK。
  - id: CK-RETURN
    requirement: P-RETURN
    stimulus: 以已知复位空选或活动沿建立旧路0/1及旧广播历史，驱动两路不相同且非零的数据，跨路切换和 all=1 但空选、读写00、ACK=00、A=0，使用可区分的两套已知数据在沿间翻转。
    observation: 沿前记录 mbist_array/all/req、两路 toNextPipeline_0_outdata[147:0]、toNextPipeline_1_outdata[136:0] 及已知旧数组历史；沿后稳定读取 mbist_outdata[147:0]，沿间及非活动沿再读取。
    comparison: 根据输入历史和静态条款 L161–169，活动沿按旧选择取路0全148、路1零扩展或空选零；A=0 和沿间保持最后已知字。正对照跨路同沿新命令/旧回读，空选且 ACK=00、路1高11位补零；反对照注入新数组选路、广播OR两路、非活动更新、额外 ACK/readen 门控及错误高位。每个可达旧/新组合及保持窗比较全148位，记录候选对照和实际字段，再采覆盖。回读更新义务在本层结清，身份/有效期/消费待 CK-OPEN-DATA 与 CK-OPEN-ACK。
  - id: CK-RESET
    requirement: P-RESET
    stimulus: 建立已知且非零两路可见命令载荷、q 及回读；不在时钟采样沿的低相位断言 reset，子 ACK 非零，复位已稳定后分别 A=0 与 A=1 跨沿，释放不跨沿后首个活动及随后活动，同时检查非活动首窗。
    observation: 沿前和异步断言稳定后采全部18个子命令输出字段（两路 array/all/req/writeen/readen/be/addr/addr_rd/indata）、mbist_ack 和 mbist_outdata；复位内每相关上升沿及释放稳定后、首个和后续活动沿取输入输出快照。
    comparison: 按固定九字段复位及独立回读条款 L179–187，命令和 ACK 在异步断言后全部零，回读保持已知旧值；稳定复位中 A=0 保持、A=1 旧空选采零；释放不引入命令采样，首个活动沿按旧空选采零，随后按新历史更新。正对照旧非零回读保持和活动沿采零；反对照注入同步才清命令、直接清 outdata、reset 高禁止回读、释放即采样。每一事件比较20输出并记录已知历史/相位，禁止同调度竞争；未初始化、平台取消与有效恢复待 CK-OPEN-X/RESET。
  - id: CK-OPEN-CTRL
    requirement: OPEN-CTRL-01
    stimulus: 控制器/集成方提供与 public-292ba8ef6 一致的协议、四个集成源码与合法发射序列后，分合法获许可、无许可、非法编码和撤销窗口做正反对照。
    observation: 观察真实控制器许可/发射/取消事件、九字段及叶级相同输入沿前快照，逐段核实 CoupledL2、Slice_2 到 Directory_2/DataStorage_2 连接和绑零。
    comparison: 待独立合同计算合法性、稳定窗、非法处置与实际路径；字段级比对发射与入口，拒绝错误编码/未实际发射被当成合法的样本。每个身份须证明实际发射和叶端到达或按合同阻断，当前仅有结构旁证及叶端字段，无真实事件。控制器和集成负责人补证后关闭。
  - id: CK-OPEN-ACK
    requirement: OPEN-ACK-01
    stimulus: 目标及父端合同确认后建立单路和广播真实许可、接受与占用历史，在允许背压、等待、撤销条件下驱动；构造重复或缺失完成负对照。
    observation: 目标真实接受、占用、释放、身份相关 ACK、父端消费及其顺序时间戳；叶端只能看到两子 req/ACK、父 ACK 和回读值。
    comparison: 待独立生命周期定义预期身份、每路义务、等待界、背压、最大在途及消费条件。逐身份对账接受至释放、父端消费或合法终态，拒绝漏、重、错身份、未许可及越界响应；真实事件缺失，禁止从 q/ACK 电平当作计数。目标及父控制器负责人补齐合同和可观察路径后关闭。
  - id: CK-OPEN-DATA
    requirement: OPEN-DATA-01
    stimulus: 存储方提供独立容量/位语义、并发优先级和提交及返回规则后，建立可区分存储前态，合法边界/地址、掩码及读写组合，并构造错误地址/数据或错身份负对照。
    observation: 真实目标地址映射、存储提交及受影响位置/保留位、读返回身份、valid、实际稳定窗口；叶端能观察截断地址/数据/掩码和回读148位，缺目标提交和 tag/valid。
    comparison: 依据独立存储预期计算合法域、单位、掩码粒度、提交及读回，比较受影响位/未受影响位、顺序、返回身份与时序；拒绝错地址、未掩码位破坏、错字/错相位。逐身份对账所有已接受访问的适用义务，写操作核对真实提交或合同允许的取消，读操作核对返回或合同允许的取消，同时读写按独立合同核对两项义务，父消费由 CK-OPEN-ACK 承接。当前无独立位语义和真实事件，目标及接口负责人补证后关闭。
  - id: CK-OPEN-RESET
    requirement: OPEN-RESET-01
    stimulus: 平台合同确认后在真实在途、已提交未消费等合法状态断言/释放复位，随后用不同身份的新事务恢复；配对未复位历史和非法晚响应。
    observation: 记录平台 reset 断言/释放、实际取消或保留、资源释放、提交及返回消费事件与恢复后首个有效响应身份；叶端仅能观察清零与回读历史。
    comparison: 按独立复位优先级、许可释放窗和取消合同逐身份核对合法终态、保留或禁止的提交/返回副作用及恢复首响应；反对照晚响应、重复释放或错取消必须被拒绝。所有旧身份与新身份结清且无禁止副作用才关闭。平台、父子接口负责人补真实事件和合同。
  - id: CK-OPEN-X
    requirement: OPEN-X-01
    stimulus: 平台/验证方定义四态合同及设施后，在已知值正对照、单个未知当前位、未知旧选择与未初始化回读、复位和保持各类历史分别施加 X/Z。
    observation: 保真四态输入、沿前选择/回读历史、边沿与稳定输出；记录实际原生构建宏初始化和设施表示能力，已知值条件逐窗标明。
    comparison: 按独立四态定义计算传播/采样/保持，比较位级未知/已知掩码或规定语义；反对照把未知转0或用未知历史推确定值须拒绝。逐窗核实设施保真和比较，不能用二态运行关闭。平台/验证负责人提供四态合同并执行独立四态对照后关闭。
  - id: CK-OPEN-EXEC
    requirement: OPEN-EXEC-01
    stimulus: 后续阶段按登记 DUT 构建、fixture/事务和实际 seed 执行 active 场景及 checker 正反对照；断言编译、formal 与综合记录各自适用范围。
    observation: 原生构建回执、签名 full/delta run、精确 nodeid、实际 seed、比较日志/完成对账、波形窗口和原生及功能覆盖；独立证明工件另引用。
    comparison: 依派工和覆盖策略对照输入、运行选择、真实 DUT、实际比较与完成义务；拒绝空比较、遗漏节点、错 seed 或未运行报 PASS 的负控制。每个要求和场景对账结果与缺口，保留真实失败和未执行项目；仅证据完整可关闭相应执行义务，硬件验收还需基础独立合同。验证方负责后续阶段和相应证明承接。
```

## 原始规格与检查点复核

本轮复核以 input_inventory 的两份只读原文 SHA-256 为边界，重新实读设计原文 549 行和质量复核原文 94 行，并核对已登记 RTL 217 行、35 端口、语义复核的静态事实及实际写读者。本规格的八个分组、11个要求、11个 CK 均与来源义务和边界对应。原文 441 条非空物理行均有处置（设计 375、质量 66），各主要 CK 与多义务次要 CK 详见 逐行映射 (归档路径：`../verification/l2_slice2_pipeline-line-map.md`)。下表 D 为设计原文、Q 为质量复核原文，数字为实际物理行号；表中比较及对照均指拟检查方案。

| 原文功能或开放项 | 本层 / 承接义务及实际核对结论 | 剩余未证明范围 |
| --- | --- | --- |
| P-SELECT / CK-SELECT（D101–117、229、240；Q16） | G-SELECT 的 A 和旧选择、all、读写使能采样及两路传播均有沿后/沿间比较及错误门控对照；原文 CK 的地址资格由 CK-PAYLOAD 联合比较，req 由 CK-ACK 独立比较。 | 128 个编码为端口诊断域，编码/准入及路0数组裁剪语义由 OPEN-CTRL-01 承接。 |
| P-PAYLOAD / CK-PAYLOAD（D119–135、230、241；Q17） | G-PAYLOAD 的四字段整体更新、无更新保持、两独立地址及两路宽度、掩码数据非门控均有独立字段和正反对照；读写使能结合 CK-SELECT，空传播只安排可达保持。 | SRAM 并发与真实提交、消费位语义仍待 OPEN-DATA-01。 |
| P-ACK / CK-ACK（D137–153、231、242；Q18） | G-ACK 的非复位每沿 req、实时 ACK OR、未选路、沿间与撤销、q=1 且 ACK00 等待均有比较。无反馈门控需与 CK-SELECT/PAYLOAD/RETURN 联合观察。 | 等待未定义上界，真实接收、释放、消费由 OPEN-ACK-01 承接。 |
| P-RETURN / CK-RETURN（D155–171、232、243；Q19） | G-RETURN 的沿前数组、空选零、路1高11位补零和保持均有不同数据签名及错相位/广播 OR 对照，当前 A 和新命令历史明确区分。 | 数据有效、身份、真实返回及消费待 OPEN-DATA-01、OPEN-ACK-01；未知旧历史待 OPEN-X-01。 |
| P-RESET / CK-RESET（D173–189、233、244；Q20） | G-RESET 分别建立非零命令及已知回读、异步断言、稳定复位内 A=0/1、释放首拍和后续沿的完整观察。回读只按活动沿更新，初始状态另核。 | 平台释放与真实取消及首次有效返回待 OPEN-RESET-01，未知初值待 OPEN-X-01。 |
| OPEN-CTRL-01 / CK-OPEN-CTRL（D298、406–415；Q35–48） | G-SELECT/G-LIFECYCLE 保留真实编码、许可、发射、稳定、非法处理和绑零验证，需实际父级连接、相应事件及独立合同。 | 四个集成文件未交付；旁证未转为 confirmed。 |
| OPEN-ACK-01 / CK-OPEN-ACK（D299、255；Q49） | G-ACK/G-RETURN/G-LIFECYCLE 承接接受、占用释放、ACK 合法窗口、上界、背压与逐身份消费。 | 目标及父端真实事件缺失，现有电平不能关闭生命周期。 |
| OPEN-DATA-01 / CK-OPEN-DATA（D300、131、167；Q50） | G-PAYLOAD/G-RETURN/G-LIFECYCLE 承接地址/掩码单位、合法域、并发、提交、返回身份/有效窗、禁止副作用。 | 缺独立目标规格、提交与有效身份见证。 |
| OPEN-RESET-01 / CK-OPEN-RESET（D301、185；Q51） | G-RESET/G-LIFECYCLE 承接在途取消或保留、释放约束、真实终态与下一身份恢复，要求前后配对。 | 缺平台和接口合同、真实取消及恢复事件。 |
| OPEN-X-01 / CK-OPEN-X（D302、187、254；Q52） | G-X 区分未知当前值、旧选择、未初始化回读；记录初始宏、四态保真及正反控制。 | 实际四态规则和设施证据未提供。 |
| OPEN-EXEC-01 / CK-OPEN-EXEC（D303、310–314；Q53、56–92） | G-EXEC 区分静态验收、实际构建、冒烟、功能、回归、覆盖、断言编译、formal、综合，分别保留取证义务。 | 当前全部动态项未运行；技术判定依当前签名证据及独立合同。 |

复核修正与保留的差异：

- 原设计 D229/263/276/470/483 将地址资格并列在 CK-SELECT，D230 等又将其列在 CK-PAYLOAD。沿用两个稳定 ID，在同拍联合检查中由 CK-SELECT 确认传播资格、CK-PAYLOAD 确认两个地址的实际位宽及门控结果，两项均须实际比较。
- 原 D90 图中命令采样组到 ACK 组合通路代表采样 req 门控，复核把该物理行的主要关联由 CK-SELECT 修正至 CK-ACK。其他连线按实际选择、载荷及回读义务补充次要 CK。
- 原 D177–187 与 Q20 的命令清零和回读保持/采零含义已逐项对应。D183 的同时事件需要沿前实际历史，当前检查方案避开驱动竞争；平台释放/取消及未知初值合同分别保留开放，未将局部清零解释为事务取消。
- 原 D196、229–244、253–290 与 Q31 对计划、正式属性及覆盖的措辞均为拟检查或静态复核。无匹配、非选路 ACK、读写同拍属于叶端可驱动的诊断；原文未定义产品准入。修正检查点用语为命中/未命中，保持 OPEN-CTRL-01 的合法性边界。
- 原 D300 要求真实写提交和返回有效合同。复核将 CK-OPEN-DATA 的完成义务细分为写的提交、读的返回、并发时两项合同义务及各自允许取消，并明确宽度是物理输入/采样/出口位数，裁剪位的消费者语义依独立合同确认。
- 原 D187、367、Q20 所述预处理未选择随机初始化仅属于当前静态视图。原始 RTL 145–195 行仍有条件宏，实际构建配置以及四态未知处理在 CK-OPEN-X/EXEC 中复查。
- 原 D406–415、Q35–44 的真实连接、目标 ACK 来源与九命令绑零说明来自操作者；本轮闭包没有四个集成原文件。保留其出处及缺失影响，产品可达、合法历史和生命周期不做确认。

来源语义及检查点的归属在当前提供资料范围内已复核。11项要求的依据仍为5项 inferred、6项 open，confirmed 为0。无已取得的独立产品 oracle，无原生运行或覆盖结论。后续规格细化应按 CK 的实际触发及结果域设计场景，无法执行或无独立依据的义务按明确承接和关闭条件处置。


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### L2Slice_2 — Design spec

状态：`public-292ba8ef6 / DefaultConfig` 的 RTL2Spec 已由 Master 验收；
[验证规格](../verification/l2_slice2_pipeline.md)记录回执与未证明范围。

#### 职责与上下游

本层转发 Slice 2 的两路 MBIST 命令、ACK 和返回数据，不承担阵列读写。
L2Cache 路 3 经 `CoupledL2.sv:4704–4714,6326–6336` 到
`Slice_2.sv:10593–10628` 的 `mbistPl`；路 0 接 Directory，路 1 接
DataStorage。子 ACK 只证明对端采下请求电平，不证明目标阵列访问。

#### 接口、配置与合法输入

`L2Slice_2.sv` SHA-256
`e2b282733ea4f72a78d422c7ca3884570699a25970d71bfc4880500008220260`。
入口、路 0、路 1 的 array 位宽为 7/6/7，两个选择域分别为
`0x35–0x3e`、`0x3f–0x46`。公开时钟和高有效复位定义采样，
没有 ready、flush、返回有效或消费反馈。域外和全选可在隔离叶端驱动，
不据此判定生产命令合法。

#### 行为要求、时序与并发

| ID | 叶级可观察行为 |
|---|---|
| `P-SELECT` | all 或 req 且命中时更新选择，非活动保持；all 开放两路命令，数组和地址仍按各路字段宽度投影。 |
| `P-PAYLOAD` | 活动且读写至少一项有效时采样公共载荷，两路地址/掩码/数据为 10/8/148 和 13/1/137 位。仅地址受选路门控；掩码与数据在未选路也常显。 |
| `P-ACK` | 两路 req 同为本级采样 req。父 ACK 为其与实时子 ACK 或值的交，既非全 ACK 等待，也不按选路过滤。 |
| `P-RETURN` | 活动沿按沿前数组采读字；空选写零，路 1 高 11 位补零。非活动沿保持，沿间变化和无 ACK 不单独改读字。 |
| `P-RESET` | 异步清正向命令、资格和 ACK，不直接清读字。先清沿前选择后，稳定复位下的活动沿写零；释放首沿不提前采用新选择。 |

#### 依据与待确认问题

`CoupledL2.sv:6353–6376` 的九个命令输入在本版生产路径绑零。
`L2Directory_2.sv:236,290` 和 `L2DataStorage_2.sv:205,267` 的
ACK 取 reqReg。旁证只限定本形态，没有证明启用模式的事务、目标提交、
返回有效窗口或平台复位和四态约束。

#### 切分与硬件绑定（2026-11-16）

逻辑身份：`mbist/l2_slice2_pipeline`；生成 top：`L2Slice_2`。

源码位置：`utility/src/main/scala/utility/mbist/MbistPipeline.scala:164`。

实例样本：`XSTop.core_with_l2.l2top.inner_l2cache.slices_2.mbistPl`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
