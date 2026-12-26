

# UncacheEntry_1 设计规格与验证范围约定

## 1. 本次 DUT、参数与版本身份

| 项目 | 本次事实 | 来源 |
|---|---|---|
| DUT key / RTL top | `UncacheEntry_1` / `UncacheEntry_1` | `ut_project/results/input_inventory.json`、`UncacheEntry_1/UncacheEntry_1.sv` |
| Chisel 定义与实际特化 | `LoadQueueUncache.scala:34` 定义 `class UncacheEntry(entryIndex: Int)`；`:308` 用 `Seq.tabulate(LoadUncacheBufferSize)` 实例化 16 个 entry，后缀 `_1` 对应 `entryIndex=1`；RTL 中 ID 匹配常量为 `7'h1` | `UncacheEntry_1/LoadQueueUncache.scala`、`UncacheEntry_1/UncacheEntry_1.sv:182-183` |
| 关键参数/宽度 | ROB 指针 8 位 + flag/isFormer（设计文档称 ROB 160 项窗口）；LQ 指针 7 位 + flag；vaddr 50、paddr 48、fullva/gpaddr 64、req.mask 16、uncache.req.mask 8、数据 64、mid 7、sid 4 | `UncacheEntry_1.sv:46-144`、`UncacheEntry_1/design__uncache-entry.md` |
| 源码版本 | `UncacheEntry_1/UncacheEntry_1.sv` sha256 `57841f3332ecb6a57988be575c30aa8e2323fc2844e6e9ce9726512c6ad8e6bd`；`LoadQueueUncache.scala` sha256 `294474a8488200c1027dcae1e7098dbc23163d7c03ccfcc2e6e61a07a7cfbd1f`；`filelist.f` 仅列 `UncacheEntry_1.sv` | `ut_project/results/input_inventory.json`、`UncacheEntry_1/filelist.f` |
| 输入资料登记 | `document_mode=derive`，`documents={}`，`document_paths=null`，`rtl_paths=null`；工作区提供的 `design__uncache-entry.md`、`design__README.md`、`verification__README.md`、`verification__plan.md` 未登记为独立输入资料，`design__README.md` 自述“验证侧整理、未声明设计 owner 批准” | `UTProject(action="inspect")`、工作区文档 |
| 构建输入 | 未登记 `ut_native_build_recipe`（null）和 `ut_dut_package`（null）；仿真器配置为 `verilator`；盘点未报告缺失构建输入；盘点结果没有 `outside_review_count`/`outside_review_files` 字段（按 0/不适用记录，构建阶段仍需核对） | `.ucagent/runtime_config.json`、`ut_project/results/input_inventory.json` |
| 版本身份缺口 | 设计文档提及基线 `public-e716c7658`，验证文档提及 `public-9b0eeb0a5`/`public-a0c2a26cb`，与当前工作区 RTL 无逐字节绑定；工作区不存在文档引用的 `manifest/baseline.json` | `design__README.md`、`verification__README.md` |

资料状态约定：本次资料模式为 `derive`，没有已登记的独立规格文件，所有来自现有文档与 RTL 的行为/要求都只能作为 `inferred` 候选；关键规则不能确定或资料之间冲突时标为 `open` 并写明 `next_action`，不标 `confirmed`。如要形成 `confirmed` 要求，需操作者提供并登记经设计负责人批准的独立资料，重启任务后用 `UTProject(action="inspect")` 重新盘点。

## 2. 资料盘点与用途

| 资料 | 内容摘要 | 本次可确认性 |
|---|---|---|
| `UncacheEntry_1/UncacheEntry_1.sv` | 实际被测的 CIRCT 生成 RTL（495 行），顶层端口、状态机、寄存器和输出赋值均以本文件为准 | RTL 输入，不能单独作为 `confirmed` 规格来源 |
| `UncacheEntry_1/LoadQueueUncache.scala` | `UncacheEntry` 类定义与 `LoadQueueUncache` 实例化代码，用来说明参数来源和字段语义 | RTL 源码输入，不是独立规格 |
| `UncacheEntry_1/design__uncache-entry.md` | 描述 16 个实际 ID 的接口差异、合法事务边界、生命周期相位、redirect 细节、14 个候选行为族与补例计划 | 验证侧整理文档；未登记，行为作为 `inferred` 候选 |
| `UncacheEntry_1/design__README.md` | LSQ 设计索引、真实层次、基线映射与合同入口 | 验证侧整理文档，明确未声明设计 owner 批准 |
| `UncacheEntry_1/verification__README.md` | LSQ 验证索引、历史运行与完成条件、限定接受范围说明 | 验证侧整理文档；历史数字不属于本轮证据 |
| `UncacheEntry_1/verification__plan.md` | 分层实施顺序、LSQ-UE 最少功能集合、合同门禁与分层通过标准 | 验证侧整理文档 |
| `UTProject inspect/scaffold` 产物 | 输入清单、工程骨架、`workspace.json` 入口 | 工程元数据，随重新盘点更新 |

上述文档中的历史运行结果（如 384/384 PASS、各 top 106/106 行）绑定其他基线/构建，仅作理解线索，不作为本轮验证证据。

## 3. 责任边界与合法输入域

### 3.1 本 DUT 负责

每个 `UncacheEntry_1` 保存一条 MMIO 或 NC load 事务，并承诺：

- 在 `io_req_valid` 时保存完整请求负载（robIdx、lqIdx、vaddr、fullva、paddr、gpaddr、mask、nc、mmio、memBackTypeMM、isHyper、isForVSnonLeafPTE 与 8 个保留异常输入位），并在 `io_allocated` 上反映占用；重用时清除旧的 sid、错误与数据状态。
- MMIO 请求需等待寄存后的 `rob.pendingPtr` 许可（按 ROB 指针年龄语义比较，非简单数值相等）后才发起；NC 请求无需等待该条件。
- 在 `io_uncache_req_valid` 上输出总线请求，背压时保持全部有效负载，成功握手后只发起一次；`mask` 按 `paddr[3]` 选择 16 位输入 mask 的高/低 8 位。
- 只有 `io_uncache_idResp_valid` 且完整 7 位 `mid == 7'h1` 才接受 ID 绑定，记录 `sid` 并在 `io_slaveId_valid/bits` 上呈现；其他 mid（含高位别名）不得污染本 entry。
- 收到真实 response 后保存 64 位数据与 `nderr`/`error` 两位响应错误，进入 wakeup 阶段；对应类型的 wakeup（MMIO 或 NC）被接受后开放输出数据和身份，保持到消费者 `ready` 消费；消费握手时释放 entry，并在下一拍通过 `io_exception_valid` 报告一次完整异常元信息（无错误也报告，两个响应错误分别映射到 `exceptionVec_5`/`_19`）。
- 按事务阶段和 redirect 条件执行取消：等待 ROB 或总线未握手时可立即 flush；总线已接受后延迟到 response 再释放；wakeup 阶段使用寄存的取消状态屏蔽 wakeup 并终止；等待消费阶段遇到取消或消费时终止并释放；reset 终止旧事务且不算正常消费或响应。
- 本变体（ID=1）保留 `io_mmioWakeup_ready` 与 `io_ncWakeup_ready` 两个真实背压输入，可为任一类型独立产生背压。

### 3.2 上游/父级承接（不在本 DUT 的证明范围）

- `LoadQueueUncache` 的 FreeList 分配、容量回滚、入口选择、多 entry 仲裁与流水、`mid`/`sid` 到 entry 的响应路由、rollback 与异常汇聚。
- 分配合法性：单个 entry 一次只保存一个所有者；`req` 为 Valid-only 无 ready，上层负责不在活动 entry 上写入新请求，并过滤已被当前 redirect 取消的输入；同拍 `flush` 与 `req_valid` 时新请求被丢弃，不承诺零气泡分配。
- 总线协议：`response` 仅在真实 `uncache.req` 握手后、当前等待响应时到达，最多一次；`response` 的 sid 路由、data 响应 ID 输入与 response ready 不在本 top 端口内。
- 本 top 已删除 `uncache.req.id` 输出；不能伪造该端口来验证 ID。
- LDU 的 replay/bypass、ROB 提交/退休、真实总线的内存语义与超时。

### 3.3 可观察端口与观察限制

以 `UncacheEntry_1.sv:46-144` 的实际导出端口为准：`clock`、`reset`；`io_redirect_*`、`io_rob_pendingPtr_*`、`io_req_*`、`io_mmioWakeup_ready`/`io_ncWakeup_ready`、`io_mmioOut_ready`/`io_ncOut_ready`、`io_uncache_req_ready`、`io_uncache_idResp_*`、`io_uncache_resp_*` 为输入；`io_allocated`、`io_mmioSelect`、`io_slaveId_*`、`io_mmioWakeup_*`、`io_mmioOut_*`+`io_mmioRawData_lqData`、`io_ncWakeup_*`、`io_ncOut_*`、`io_uncache_req_*`、`io_exception_*` 为输出。

观察限制与注意点（均为 RTL 事实，后续场景需要显式覆盖或声明残余）：

- Chisel 的 `io.flush` 未出现在本 top 导出端口；取消只能通过 `io_allocated`、各 `valid` 输出、状态后果和后续重用等公开可观察量判断，不能假设存在独立 `flush` 端口。
- `io_uncache_resp_ready` 被吸收（源码恒为 `true.B`），本 top 无该输出；`io_uncache_req_bits` 只有 robIdx、addr、vaddr、mask、nc、memBackTypeMM，无 cmd/data/id。
- `io_mmioWakeup_*` 用 `req_mmio` 门控，`io_ncWakeup_*` 用 `req_nc` 门控，且都只被 `needFlushReg`（寄存取消）屏蔽，不被当前拍 `needFlush` 直接屏蔽；wait 状态输出 `mmioOut/ncOut` 的有效性也不被当前 `needFlush` 直接屏蔽。
- `io_mmioRawData_lqData` 恒输出 `uncacheData`，只有 `io_mmioOut_valid` 有效时才有数据意义；`io_slaveId_bits` 只在 `io_slaveId_valid` 有效时比较；无效负载不比较。
- 响应错误只输出在 `mmioOut/ncOut` 的 `exceptionVec_5`/`_19` 与 `io_exception` 对应位；8 个输入异常位只在 `io_exception` 中透传，负载异常输入位并非全部原样出现在所有输出。
- `io_exception_valid`/`io_exception_bits_*` 为消费握手后一拍寄存输出；复位逻辑（`req_valid`、状态、错误、取消等）不包含 `io_exception_*` 寄存器，复位后异常输出初值需在实现阶段单独核对。

### 3.4 合法输入域（候选，全部 inferred）

- `req`：MMIO 与 NC 二者择一（`io_req_bits_nc`/`io_req_bits_mmio` 不同时为 1），仅在 entry 无所有者时到来；`flush` 优先于写入；`req.valid` 无 ready，不在活动 entry 上随意覆盖。
- `idResp`：`mid` 为 7 位，等于 `7'h1` 才绑定；其他 mid 可在任意阶段广播且不能影响本 entry；合法绑定的 `sid` 完整遍历 0～15 并在生命周期内保持；绑定的 `idResp` 在总线握手后、`response` 之前出现。
- `response`：仅在真实总线握手后等待阶段到达且最多一次；两种错误位 00/01/10/11 都可能。
- `pendingPtr` 与 `redirect`：ROB 指针处于合法半环窗口（含 former/latter 和 159→160 跨环）；`redirect.level`、same-entry former/latter 与 ROB 年龄决定 flush；较老/无效 redirect 不能取消当前所有者。
- 指针/地址范围：LQ 指针合法 value 0～119 并含 flag；vaddr/paddr/fullva/gpaddr/mask 按端口宽度取值；只有有效输出阶段才比较对应负载。
- reset：可在任意事务阶段施加；reset 终止旧事务，之后可重新实际完成新事务。

### 3.5 时钟、复位与观察精度三向核对（inferred/open）

时钟 `clock` 上升沿采样；`reset` 为异步高有效（`UncacheEntry_1.sv:240-301`）。主控制/有效寄存器复位清零，负载、sid、data 与 `io_exception_*` 寄存负载不在复位分支（`UncacheEntry_1.sv:302-355`）。源码写者/读者位置：`UncacheEntry_1.sv` 端口 46-144、输出赋值 443-493；Scala 写者 `LoadQueueUncache.scala:182-249`；父级消费者 `LoadQueueUncache.scala:311-550`。

| id | 字段/行为 | 源码语义宽度/写法 | 导出端口 | 消费者需要（依据） | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-CLKRST | clock/reset | 异步高有效 reset；部分寄存器无 reset | clock/reset | 所有端口 | 已核对 RTL | 补充独立复位合同（另见 FC-RESET-EXC open） | 本层 | 复位后首拍异常输出不计入通过 |
| OBS-FLUSH | io.flush | Bool | 无导出 | `LoadQueueUncache.scala` 中未接 entries.io.flush | 内部信号无直接观察 | 仅通过取消后果观察；如需端口须独立导出合同 | 本层 | 禁止伪造 flush 端口或直接断言 |
| OBS-REQ-ID | uncache.req.bits.id/cmd/data | Scala: id=entryIndex.U、cmd=M_XRD、data=DontCare | 无 id/cmd/data 导出（仅 robIdx/addr/vaddr/mask/nc/memBackTypeMM） | 父级透传到 uncache 总线（Scala:423-454） | 源码写而端口无：裁剪/交接面缺口候选 | 父级 LoadQueueUncache 合同确认 cmd/id 值由上层保证 | 上层 LoadQueueUncache | 本层不能证明总线 cmd/id，不伪造端口 |
| OBS-RESP-ROUTE | uncache.resp.ready/id 路由 | ready 恒 true；id 由父级按 slaveId 匹配 | 无 resp.ready/id 导出 | 父级按 slaveId 路由（Scala:434-441） | 消费者不需要本层入口，父级承接 | 父级 sid 路由验证 | 上层 | response 按已路由且最多一次验证 |
| OBS-MMIO-RAW | mmioOut.debug.isMMIO/isNCIO/vaddr、uop.pc 等 | 较宽 LqWriteBundle/MemExuOutput | 仅 debug_paddr、lqIdx、exceptionVec_5/19；mmioRawData_lqData | 父级 bypass 用 debug.paddr 与 lqData（Scala:520-531） | 已裁剪且当前消费者不用其余字段 | 父级合同最终确认 | 上层 | 未导出字段不写成需求 |
| OBS-EXC-META | exception 原 uop 元信息 | LqWriteBundle 更宽 | 10 个 exceptionVec 位 + robIdx/fullva/gpaddr/isHyper/isForVSnonLeafPTE | 父级 exceptionInfo 用 robIdx、selectByFu(LduCfg) exceptionVec、fullva、gpaddr、isForVSnonLeafPTE、isHyper（Scala:468-481） | 消费者可见字段已导出；未导出 lqIdx/pc 父级此处不用 | 父级确认 LduCfg 位集合与导出 10 位一致 | 上层 | 本层不检查父级无需字段 |

## 4. 候选行为族清单（供后续阶段拆分 FG/FC/CK）

以下来自 `design__uncache-entry.md` 第 5 节与 RTL 双向核对，仅作为候选行为清单；具体 FG/FC/CK 编号、来源依据状态与检查点由后续独立阶段补齐，不在此阶段替代结构化分组。

| 候选行为 ID | 人类可读行为 | 来源/依据状态 |
|---|---|---|
| UE-RESET | 初始和活动/在途复位终止旧事务且可重用 | design__uncache-entry.md §5；inferred |
| UE-ALLOC | 保存完整请求，旧记录不被禁用负载覆盖 | design__uncache-entry.md §5；inferred |
| UE-ISSUE | MMIO 等待寄存后的 ROB 许可，NC 不等待 | design__uncache-entry.md §5；inferred |
| UE-REQ | 总线请求在背压下保持并且只握手一次 | design__uncache-entry.md §5；inferred |
| UE-MASK | 按 paddr[3] 选择正确 8 字节 half 与字节范围 | design__uncache-entry.md §5；inferred |
| UE-ID | 仅完整 mid==1 绑定 sid 且全 16 个 sid/其他 mid 不串生命周期 | design__uncache-entry.md §5；inferred |
| UE-RESP | 响应数据与两个错误位正确保存至消费 | design__uncache-entry.md §5；inferred |
| UE-WAKE | 先唤醒正确 LQ，再开放数据给 LDU | design__uncache-entry.md §5；inferred |
| UE-OUT | 数据和身份在消费者背压下保持，消费后释放一次 | design__uncache-entry.md §5；inferred |
| UE-EXCEPTION | 每次实际消费后一拍报告原元信息与响应错误 | design__uncache-entry.md §5；inferred |
| UE-FLUSH | 各事务阶段按正确时机取消，已发请求要等回包 | design__uncache-entry.md §5；inferred |
| UE-AGE | 取消/发起按真实 ROB slot 年龄而非 value 相等比较 | design__uncache-entry.md §5；inferred |
| UE-REUSE | 完成或取消后的新事务不继承旧 sid/error/data | design__uncache-entry.md §5；inferred |
| UE-IDLE | 无效输入和非选择通道 ready 不产生额外事务 | design__uncache-entry.md §5；inferred |

## 5. 主要风险与待确认项

| 风险/待确认项 | 影响 | 依据/状态 | 下一步 |
|---|---|---|---|
| 无已登记独立规格；`document_mode=derive`，现有文档为验证侧整理 | 无法把任何行为标为 `confirmed`；依赖文档描述可能与上游设计意图有偏差 | `UTProject(inspect)` 的 `documents={}`；`design__README.md` 声明未获设计 owner 批准 | 如验收需要 `confirmed` 要求，操作者登记独立设计资料并重启任务重新盘点；否则按 `inferred` 实现并如实披露 |
| 基线/提交身份与 RTL 未逐字节绑定 | 无法把本轮结果与上游 commit 精确对账；文档所述历史 PASS 不可复用 | 工作区无 `manifest/baseline.json`；设计/验证文档提及多个基线 | 以输入清单中的两个 RTL 文件 sha256 作为本轮身份，后续构建/运行回执记录同一身份 |
| 未登记构建配方与原生包（recipe=null、package=null） | 后续构建阶段需显式给出 `BuildToffeeDUT` 参数；若需可复现构建配方须操作者补充 | `.ucagent/runtime_config.json` | 在构建阶段按 `filelist.f`/实际 RTL 构建，并保留构建回执 |
| `io.flush`、response ready、req.id 等端口不导出 | 观察点受限，不能验证不存在端口的语义；只能使用公开输出和完成/释放后果 | `UncacheEntry_1.sv:46-144`、`LoadQueueUncache.scala` 中相关赋值 | 后续场景为每项行为指定实际公开观察点；缺失端口按责任边界记录，不伪造 |
| redirect/flush 的相位细节（needFlush 当前拍 vs needFlushReg 寄存拍、wakeup/Out 与同拍消费） | 容易按“取消后所有输出都无公开活动”的想当然预期误判 | `UncacheEntry_1.sv:185-219, 267-290` | 后续建立独立事务生命周期模型，对当前/寄存取消的相位分别设检查点与成对控制 |
| 复位不覆盖 `io_exception_valid` 等异常输出寄存器 | 复位后首拍异常输出可能携带旧值/未初始化值，若直接比较会放大为假失败或漏检真实约束 | `UncacheEntry_1.sv:240-301, 336-355, 426-437` | 实现阶段在 reset 用例中单独观察并明确合法比较时机；作为风险/待确认项保留 |
| ROB 年龄语义与 `GatedRegNext` 寄存 pendingPtr 相位 | 数值相等或未寄存的 pendingPtr 会误判 MMIO 发起时刻 | `LoadQueueUncache.scala:125-129`、`UncacheEntry_1.sv:199-201, 238-264, 291-299` | 用独立环形 ROB 年龄模型验证 waiting ROB/former/latter/ROB 跨环与寄存相位 |
| 非法/撞击输入下的优先级（同拍 req、flush、resp、slaveAck、writeback） | 不同优先顺序的隐式行为不能当作合法协议承诺 | `UncacheEntry_1.sv:254-290, 330-355`；`design__uncache-entry.md` §2 | 区分合法输入域与端口级边界压力；不在未证明可达的输入上声称协议支持 |
| 64 位数据逐位、8 个输入异常位、两个响应错误位、16 个 sid、7 位 mid 反例等字段覆盖 | 只做少量样本会漏掉位宽裁剪或字段错接 | `UncacheEntry_1.sv:46-144, 443-493` | 后续覆盖模型逐字段设置覆盖点与区分性用例 |

## 6. 覆盖目标与判断口径

- 功能覆盖：对后续阶段确认的每条 FC 及其 CK，记录“reached（已出现该输入/条件）”与“checked（在真实 DUT 输出握手/输出有效阶段实际比较了独立预期并通过）”；只发过请求或只看到 valid 不算 checked，必须有对应公开输出/payload 比较和完成义务核对。覆盖模型由 `coverage.py` 统计实际观察与比较结果，场景标签不代替采样。
- 必须覆盖的行为族至少包含第 4 节列出的 14 个候选族（最终以验证规格中的 active 场景与 matrix 单元为准），并展开第 5 节风险对应的阶段相位、取消、错误、背压、重用与边界位域。
- 原生行/分支覆盖：`ut_line_coverage=true`（Verilator 原生覆盖）。按 `guide_doc/ut_coverage.md` 报告当前完整运行的计数与可定位零点；零点区分缺要求/缺用例/缺观察/有依据的不适用/不可达，不能删 bin、降低目标或扩大排除范围取得绿色结果。目标是在不削弱必验语义的前提下覆盖所有可达分支，未命中项逐项说明依据与残余。
- 不把覆盖计数当作结果正确性的证明；正确性由独立 oracle、真实握手采样、`ut_check` 比较与完成义务核对给出。

## 7. 交付口径与退出条件

本次约定区分两种交付口径，后续阶段不得互相替代：

### 7.1 口径 A：必须硬件通过

必须同时满足，才可声称本 DUT 在该口径下通过：

1. 设计要求均有可用依据并登记来源（`confirmed` 需独立资料；`inferred` 行为须在验证规格中明确依据与适用范围，`open` 项不得计入通过范围）；
2. 验证规格的 `behavior_matrix` 覆盖适用行为族与结果域，每个必验 CK 有 active 场景、合法激励、独立 expected、真实 DUT 观察点与完成条件；
3. 全部 active 场景在本轮真实 RTL 上执行并通过 `ut_check` 比较；按逐身份/逐字段核对，不遗留未偿还事务义务；真实 FAIL 保留为 FAIL 并归因，不用 xfail/skip/waiver 消除；
4. 功能覆盖目标达到（所有 planned 单元实际执行并比较，必验 bin 均有 reached/checked 证据），原生覆盖缺口逐项按合同处置无未归因必验缺口；
5. 记录源码/RTL sha256、原生构建身份、运行种子/参数、精确 nodeid、波形/结果回执；若存在 `open` 或未验证范围，不满足口径 A。

### 7.2 口径 B：可如实披露未完成范围的报告交付

在任务契约允许交付报告而不要求全部必须硬件通过时，可交付：

1. 完整、可继续维护的规格、场景矩阵、覆盖模型、测试环境与用例入口，以及真实运行结果；
2. 已执行的 active 场景给出 PASS/FAIL/UNCERTAIN 实测结论；未运行、依据不足、阻塞或被排除项在规格/报告中明确标注为待测/残余，不能冒充 PASS；
3. 每个失败或未关闭项保留精确 nodeid、运行记录、失败诊断（必要时 WaveInfo 观察）；覆盖缺口列出精确选择器和逐项依据；
4. 明确声明“报告已交付”不等于“硬件已通过”，并列出关闭残余所需的下一动作与承接方。

本阶段只负责盘点输入与约定范围/退出条件，不提前编写全量用例或声称已完成任何硬件验证。后续阶段将依据本页补全行为分组、结构化要求与场景矩阵，并在真实构建/运行后按实际回执更新证据。

## 8. 结构化设计合同

### 8.1 结构化要求（FC）与功能组（FG）归属

下方 `kind: design` YAML 块登记 DUT 身份、`behavior_groups`（FG）与 `requirements`（FC）：每条 FC 写明行为、合法前提、观察点、时序、实际来源与 `basis`；因资料模式为 `derive` 且无已登记独立资料，除 `FC-RESET-EXC` 为 `open` 外均为 `inferred` 并保留 `next_action`。全部 16 条 FC 只归入一个 FG，不使用“其他”兜底组：

| 功能组 FG | 归入 FC | 本层责任摘要 |
|---|---|---|
| FG-RESET | FC-RESET、FC-RESET-EXC | 复位清主状态与可重用；异常输出复位边界 open |
| FG-ALLOC-ISSUE | FC-ALLOC、FC-ISSUE、FC-MMIOSEL | 请求保存、类型锁存、MMIO 发起许可与 mmioSelect |
| FG-BUS-REQ | FC-REQ、FC-MASK | 总线请求背压保持/单次握手与 mask half 选择 |
| FG-RESP-ID | FC-ID、FC-RESP | 完整 mid 绑定 sid 与响应数据/错误一次保存 |
| FG-WAKEUP | FC-WAKE | 按类型唤醒正确 LQ、背压与取消相位 |
| FG-OUTPUT-EXC | FC-OUT、FC-EXCEPTION | LDU 输出消费与下一拍异常元信息报告 |
| FG-CANCEL | FC-FLUSH、FC-AGE | 分阶段/粘滞取消与 ROB slot 年龄判定 |
| FG-REUSE | FC-REUSE | 释放后重用不继承旧 sid/错误/数据/取消状态 |
| FG-IDLE | FC-IDLE | 空闲、无效输入与非选择 ready 无副作用 |

功能点逐条可判定定义见 8.2；`checkpoints`（CK）留待 3.3 检查点设计子阶段依据这些要求补齐。

### 8.2 功能点定义（可独立判定的承诺）

每条 FC 对应一个可单独判定的行为承诺：先定适用前提，再写可观察的预期结果和时间关系；具体激励、观察与比较方案留到 3.3。本节“下一拍”均指采样时钟上升沿之后的寄存器输出相位；所有行为依据均非独立规格（资料模式 derive），`basis` 与 `next_action` 以 YAML 为准。

- **FC-RESET**（inferred）：前提为在任意事务阶段施加异步高有效 reset。承诺：reset 断言立即清除 req_valid/io_allocated、slaveAccept、uncacheState=s_idle、nderr、derr、respAccept、needFlushReg 与寄存 pendingPtr_next_r；复位保持至少一个 clock 上升沿后 io_exception_valid 因 writeback=0 清零；复位撤除后 entry 可为新合法请求实际完成完整生命周期。观察：上述公开有效输出与后续新事务。时序：异步断言清主状态，异常 valid 最晚一个时钟沿清零。缺口：需独立复位合同确认最短脉宽与异常负载是否必须清零。
- **FC-RESET-EXC**（open）：前提为复位前发生过写回/异常报告，并在复位期间或释放后首拍观察。承诺未定：RTL 未将 io_exception_valid_REG 与异常负载纳入 reset，异步断言瞬间可能保留旧值，至少一个时钟沿后 valid 清零而负载保留。观察：reset 当拍、保持期间和释放首拍的 io_exception_valid 与 bits。缺口：需接口负责人确认复位后异常输出期望与最短脉宽；确认前不计入通过范围。
- **FC-ALLOC**（inferred）：前提为 entry 无所有者（req_valid=0，上层 FreeList 保证）、父级已过滤当前 redirect 取消的输入且合法请求 nc/mmio 恰一位为 1；合法分配拍不存在内部 flush（内部 flush 与活动 owner 同拍送新 req 属非法覆盖，不承诺零气泡分配）。承诺：在时钟边沿 N 采到 io_req_valid 时保存全部请求字段（robIdx、lqIdx、vaddr、fullva、paddr、gpaddr、mask、nc、mmio、memBackTypeMM、isHyper、isForVSnonLeafPTE 与 8 个保留异常位）并于边沿后 io_allocated=1；边沿 N 的同拍输入不被直接当作已发总线请求，最早在后续边沿用已保存项与寄存 pendingPtr 判定发起；后续有效阶段透传对应字段，8 个保留异常位在消费后 io_exception_bits 透传。观察：下一拍 io_allocated 及各有效输出阶段 payload。缺口：需独立分配/字段透传合同。
- **FC-ISSUE**（inferred）：前提为请求已保存、无取消，ROB 指针在合法半环窗口。承诺：NC 请求不等待 pendingPtr，边沿后进入 s_req；MMIO 请求仅在寄存后的 pendingPtr_next_r 满足 ROB slot 年龄许可（不晚于 pendingPtr，含 flag/value/isFormer 与跨环）时边沿后进入 s_req，否则 state 保持 s_idle 且 io_uncache_req_valid=0。观察：io_uncache_req_valid 首次有效所需周期与 pendingPtr 改值后的下一拍相位。时序：pendingPtr_next_r 为带复位的同步寄存采样（复位值 0；输入与寄存不同才写入但采样结果等价）；s_idle 判定使用上一拍寄存值；复位后首个时钟沿的判定先使用 0，再于该沿采样输入；promotion 后下一拍才出现请求候选。缺口：需独立 RobPtr/isNotAfterSlot 合同确认编码方向与 160 项非 2 幂边界。
- **FC-MMIOSEL**（inferred）：前提为请求已保存且类型锁存。承诺：io_mmioSelect 在 uncacheState!=s_idle 且 req_mmio=1 时为 1，在 s_idle 或 NC 事务任何阶段恒为 0；不等价于 io_uncache_req_valid 或总线已握手。观察：各阶段 io_mmioSelect 与各 valid 的区分。缺口：需父级 mmioSelect/mmioBusy 消费者合同。
- **FC-REQ**（inferred）：前提为进入 s_req 状态；总线标准 valid/ready。承诺：无 needFlush 时 io_uncache_req_valid=1，输出锁存的 robIdx(flag/value/isFormer)、addr=paddr、vaddr、8 位 mask、nc、memBackTypeMM；ready=0 背压各拍 valid 与全部 payload 保持；仅在 valid&ready 的边沿握手一次并转入 s_resp，握手后不再重复；s_req 中 needFlush=1 时同拍压制 valid 并在该边沿 flush 释放。观察：背压各拍及真实握手沿的 valid 与全部 payload。缺口：需独立 uncache 总线请求协议合同确认背压保持与一次握手。
- **FC-MASK**（inferred）：前提为 io_uncache_req_valid 有效且输入 mask 任意 16 位、paddr 任意合法值。承诺：io_uncache_req_bits_mask 在 paddr[3]=0 时为输入 mask[7:0]，paddr[3]=1 时为输入 mask[15:8]，逐位保留不扩宽；背压期间保持。观察：真实握手沿 mask 逐位与独立 half 选择结果比较。缺口：需独立字节 mask 协议确认对齐/half 语义。
- **FC-ID**（inferred）：前提为 idResp 为 Valid-only，合法绑定在总线握手后/response 前到达且 req_valid=1；其他 mid 可在任意阶段广播。承诺：仅 req_valid=1 且 idResp_valid=1 且完整 7 位 mid==7'h1 时接受绑定；无 flush 且无同拍新 req 时锁存 sid 并在下一拍置位 io_slaveId_valid=1、io_slaveId_bits=sid，sid 在 0~15 生命周期内保持至 writeback/flush/新 req 清除；其他 mid（含高位别名）不得改变 slaveAccept/slaveId；req_valid=0 时 idResp 不产生 slaveId_valid。时序：命中当拍仍见旧 slaveAccept，下一拍可见；writeback/flush/同拍新 req 清 slaveAccept，slaveId 仅 valid 时有意义。缺口：需 idResp/mid/sid 路由合同确认 7 位完整比较与有效窗口。
- **FC-RESP**（inferred）：前提为 response 仅在真实总线握手后等待阶段到达且最多一次；data 与 error/nderr 任意组合合法。承诺：uncache_resp_valid=1 且 respAccept=0 时保存 64 位 data 与 nderr/error；合法 s_resp 收到 response 时若当前拍 needFlush 或寄存 needFlushReg 成立则同拍 flush 回 s_idle 且不产生 wakeup/Out，否则进入 s_wakeup；每事务最多接受一次响应，重复 response 不改变已存响应或状态。观察：响应后下一拍起有效输出上的 data/两错误位；取消挂起时无 wakeup/Out 且 io_allocated 清零。缺口：需响应协议与取消挂起时回包处理的独立合同。
- **FC-WAKE**（inferred）：前提为已收到合法 response 进入 s_wakeup，wakeup ready 可背压。承诺：仅锁存类型对应的通道 valid（MMIO：io_mmioWakeup_valid 受 req_mmio 与 ~needFlushReg 门控；NC：io_ncWakeup_valid 受 req_nc 与 ~needFlushReg 门控；不被当前拍 needFlush 直接屏蔽）；bits 输出原 lqIdx(flag/value)；ready=0 时 valid/bits 保持，对应 ready 握手仅推进一次到 s_wait，非匹配类型 ready 无副作用；needFlush 或 needFlushReg 成立时该边沿转 flush 回 s_idle（同拍可能仍出现 valid/握手但不产生后续 Out）。观察：两类型 valid/bits 在背压、ready 变化与当前 redirect 拍的值及 wakeup 与 Out 首次有效的先后。缺口：需 wakeup 握手与取消同拍相位合同。
- **FC-OUT**（inferred）：前提为事务已过 wakeup 进入 s_wait，消费 ready 可背压，合法输入允许 s_wait 中 redirect 与 ready 同拍。承诺：NC 通道 io_ncOut_valid=1 时输出 data=uncacheData、paddr=req_paddr、lqIdx、exceptionVec_5=nderr/_19=derr；MMIO 通道 io_mmioOut_valid=1 时输出 debug_paddr=req_paddr、lqIdx、exceptionVec_5/19，且 io_mmioRawData_lqData=uncacheData；ready=0 时 valid 与有效 payload 保持；仅匹配类型 valid&ready 的边沿消费并释放一次（下一拍 io_allocated=0、slaveAccept=0）并触发下一拍 exception；非选择通道 ready 不写回；当前拍 needFlush 不直接屏蔽 Out.valid，同拍 redirect+ready 可消费并保留写回后果。观察：背压各拍及真实消费沿的 payload、释放后 valid/allocated 与 exception 触发。缺口：需 LDU 消费/replay 接口合同。
- **FC-EXCEPTION**（inferred）：前提为上一拍发生有效写回（writeback=1），原请求 lqIdx 合法 0~119（不在 exception 输出中），8 个保留输入异常位仅作接口级元信息透传（不代表父级普通异常入队合法），不含复位后首拍（见 FC-RESET-EXC）。承诺：下一拍 io_exception_valid=1 恰好一拍，输出原请求 8 个保留异常位（23/21/15/13/7/6/4/3）原值、响应错误映射 5=nderr/_19=derr、robIdx flag/value/isFormer、fullva、gpaddr、isHyper、isForVSnonLeafPTE；无错误 00 也报告；无新写回时下一拍 valid 回 0。时序：valid=RegNext(writeback)，payload 在写回沿寄存，消费沿后一拍有效。观察：写回沿后一拍全部 exception bits 逐位比较。缺口：需异常报告接口合同确认延迟、无错误报告与位域映射。
- **FC-FLUSH**（inferred）：前提为 req_valid=1 且收到按 ROB 年龄匹配的合法 redirect，可出现在任一事务阶段。承诺：s_idle/等 ROB 阶段 needFlush 释放回空闲且无总线/输出副作用；s_req 中同拍压制 io_uncache_req_valid 并 flush 释放；s_resp 中 needFlush 仅置 needFlushReg 并继续等待 response（后续 redirect 撤回不清除该粘滞取消），response 到达同拍 flush 且不产生 wakeup/Out；s_wakeup 中 needFlush/needFlushReg 转 flush（当前拍可能仍有 wakeup valid/握手）；s_wait 中 needFlush 或 writeback 转 flush 释放（同拍 ready 仍可写回并产生 exception）；flush 清 req_valid/slaveAccept/needFlushReg，取消后不得出现旧事务后续 wakeup/Out/exception（已发生消费的 exception 除外）。观察：各阶段施加 redirect 后公开有效输出、allocated、slaveId、无旧完成与后续可重用性。缺口：需 redirect/flush 生命周期合同。
- **FC-AGE**（inferred）：前提为 ROB 指针处于合法半环窗口（含 159→160 回绕与 former/latter），redirect.level 合法。承诺：needFlush 仅在 req_valid & redirect_valid 且满足 ROB 年龄条件时成立，候选判据为 level & 同 flag/同 value/同 isFormer，或 flag 异或 (req.value > redirect.value)，或 同 flag/同 value & !req.isFormer & redirect.isFormer；MMIO 发起候选判据为 req_nc 或 flag 异或 (req.value < pending.value)，或 同 flag/同 value & (req.isFormer & !pending.isFormer 或 req.isFormer==pending.isFormer)；较老或不匹配 redirect 不得取消当前所有者；redirect 与 req 同拍时按 req_valid 旧值不取消新写入。观察：不同 flag/value/isFormer/level 组合与跨环边界下 req 存活/取消后果及发起等待时长。缺口：需独立 RobPtr/RedirectLevel 合同确认全部方向；当前判据来自 RTL，边界须成对控制。
- **FC-REUSE**（inferred）：前提为前一事务已通过 writeback 或 flush 释放（io_allocated=0），新请求满足合法分配前提。承诺：同一 entry 再次接受新请求可独立完成完整生命周期，不继承旧 sid/error/data/exception/取消状态：slaveId_valid 从 0 重新开始且仅新绑定更新 slaveId；新请求清 nderr/derr；新响应覆盖 uncacheData；旧异常不因新事务重复；pendingPtr 按当前输入重新判定。观察：释放后下一事务全周期与旧回执逐字段对比、MMIO↔NC 交替与多轮重用。缺口：需重用/释放合同确认旧状态清零责任在 entry 还是上层。
- **FC-IDLE**（inferred）：前提为 entry 空闲（io_allocated=0）或处于与 ready 类型不匹配的保持阶段，禁用输入 payload 可任意。承诺：空闲时所有事务输出 valid 保持 0（mmioWakeup/ncWakeup/mmioOut/ncOut/uncache_req/slaveId/mmioSelect）；req_valid=0、redirect_valid=0、idResp_valid=0、resp_valid=0 时其 payload 任意变化不改变状态或输出；非选择通道 ready 不触发握手/写回/推进。观察：空闲多拍与保持阶段 valid/payload 稳定性及无效输入翻转后的不变性。缺口：需空闲/禁用 payload 与背压接口合同确认无副作用要求。

### 8.3 检查点设计与观察精度复核

本节检查点只规定“怎样发现错误”，不是已执行结果。每条 CK 绑定一条 FC，沿用 §3.5 OBS 表与真实导出端口；未导出端口不伪造，未确认规则不冒充已检查。

观察点三向复核结论：

- 可直接观察的载荷：`io_uncache_req_bits_*` 含 robIdx/addr/vaddr/mask/nc/memBackTypeMM；`io_mmioWakeup_bits_*`、`io_ncWakeup_bits_*` 的 lqIdx；`io_mmioOut_bits_debug_paddr`、`io_ncOut_bits_paddr/data`、`io_mmioRawData_lqData`、两通道 exceptionVec_5/19 与 lqIdx；`io_exception_bits_*` 的 10 个异常位、robIdx、fullva、gpaddr、isHyper、isForVSnonLeafPTE。
- 只在该通道 valid 有效时比较有效载荷：`io_slaveId_bits` 仅在 `io_slaveId_valid`；`io_mmioRawData_lqData` 仅在 `io_mmioOut_valid`；各 Out/wakeup payload 仅在对应 valid；无效 payload 不作期望。
- 不可观察/上层承接：`io.flush` 未导出，只能通过 `io_allocated`、各 valid 与后续重用观察取消后果；`uncache.req.id/cmd/data` 被裁剪；`response` 的 sid 路由与 ready 不在本 top；`mmioOut` 更宽调试字段未导出。以上字段不写成检查点比较对象（见 §3.5 OBS-FLUSH/OBS-REQ-ID/OBS-RESP-ROUTE/OBS-MMIO-RAW/OBS-EXC-META）。
- 未决与残余：FC-RESET-EXC 对应 CK-RESET-EXC-PENDING 因缺少独立复位合同保持未决，不能计为 PASS；重复 response、活动 owner 覆盖、无 sid 响应等属合法域外端口压力，不作为合法协议通过证据；全部 16 条 FC 均为 inferred（无已登记独立资料），检查点比较模型是候选独立模型，后续获得独立合同后须复核。另有范围说明：design__uncache-entry.md §1/§5 的“全 16 个实际 ID”遍历与 ID0 常量 ready 边界属跨 16 个 DUT 的家族范围，本 DUT 仅对应 ID=1（两个 wakeup ready 为真实背压输入），负向覆盖本 DUT 的全部其他 mid 值；8 个输入保留异常位透传仅为 entry 接口级元信息检查，父级普通分配会过滤已有异常（§2）；父级 LoadQueueUncache 仲裁/路由/rollback/异常汇聚与真实总线语义不在本 DUT 证明范围（design__README.md、verification__plan.md §6/§7）。

### 8.4 来源复核记录（3.4.2）

核对范围：重读 `guide_doc/ut_stages.md`、`guide_doc/ut_contracts.md`、本设计规格全文、`UncacheEntry_1/design__uncache-entry.md`、`UncacheEntry_1/design__README.md`、`UncacheEntry_1/verification__README.md`、`UncacheEntry_1/verification__plan.md` 与 `UncacheEntry_1/UncacheEntry_1.sv`，将原文职责、合法边界、生命周期相位、redirect 细节和 14 个 UE 必需检查逐段对照 9 个 FG、16 条 FC 与 24 个 CK。资料模式为 derive、`documents={}` 且无可逐行审阅的登记文本/pdf_text，因此不创建物理行映射文件、不补造行号，改为段落级语义核对与缺口分析。

| 原始依据位置 | 原文要点 | 对应 FG / FC | 对应 CK | 核对结论 |
|---|---|---|---|---|
| design__uncache-entry.md §1 | 保存单条 MMIO/NC、MMIO 等 ROB/NC 先发、总线接受后等回包、wakeup 后保持数据、消费释放并后一拍异常、req Valid-only 单所有者、pendingPtr 一级寄存与年龄、req 负载与 mask、idResp mid/sid、req.id 删除、ID1-15 真实 wakeup 背压、mmioSelect 与 slaveId.valid、data/异常输出 | FG-ALLOC-ISSUE、FG-BUS-REQ、FG-RESP-ID、FG-WAKEUP、FG-OUTPUT-EXC、FG-CANCEL | CK-ALLOC-REQ、CK-ISSUE-*、CK-MMIOSEL-LEVELS、CK-REQ-*、CK-MASK-HALF、CK-ID-*、CK-RESP-SAVE、CK-WAKE-*、CK-OUT-*、CK-EXCEPTION-PAYLOAD | 全部要点有 FC/CK 承接；ID0/全家族遍历按 8.3 范围说明排除在本 DUT 之外 |
| §2 合法事务和边界 | mmio/nc 互斥、仅无所有者且父级过滤 redirect 输入、flush 优先且非零气泡、response 握手后最多一次、idResp 握手后/同拍且 response 前、检查 mid 高 3 位、error 00/01/10/11、ROB 合法半环/跨环、LQ 0~119、保留异常位仅接口级元信息 | FG-ALLOC-ISSUE、FG-RESP-ID、FG-AGE、FG-EXCEPTION | CK-ALLOC-REQ、CK-ID-*、CK-RESP-SAVE、CK-AGE-*、CK-EXCEPTION-PAYLOAD | 已覆盖；本次补注父级过滤、idResp 握手同拍、lqIdx 0~119 与异常元信息边界 |
| §3 生命周期和相位 | 边沿 N 保存不当作已发、未握手保持/压制、s_resp 粘滞取消后等回包、response 保存 data/error 进入 wakeup、消费释放与后一拍异常、重用清状态、reset 取消旧义务 | FG-ALLOC-ISSUE、FG-BUS-REQ、FG-RESP-ID、FG-WAKEUP、FG-OUTPUT-EXC、FG-CANCEL、FG-REUSE、FG-RESET | CK-ALLOC-REQ、CK-ISSUE-*、CK-REQ-*、CK-FLUSH-*、CK-RESP-SAVE、CK-WAKE-*、CK-OUT-*、CK-EXCEPTION-PAYLOAD、CK-REUSE-CYCLE、CK-RESET-STAGES | 已覆盖；本次补注新请求不同拍进入发起阶段 |
| §4 redirect 与可见性细节 | 等 ROB/等总线立即 flush、等回包延迟至 response、wakeup 仅由 needFlushReg 屏蔽且同拍可能握手、Out 不被当前 needFlush 屏蔽、redirect+ready 同拍仍可消费并产生异常、flushAfter/flushSelf/former-latter/老请求幸存 | FG-CANCEL、FG-WAKEUP、FG-OUTPUT-EXC | CK-FLUSH-EARLY、CK-FLUSH-RESP-STICKY、CK-FLUSH-WAKE-OUT、CK-WAKE-CANCEL、CK-OUT-CANCEL、CK-AGE-CANCEL | 已覆盖；本次把 flushAfter/flushSelf 语义补入 CK-AGE-CANCEL 刺激 |
| §5 UE 表 14 行 | UE-RESET/ALLOC/ISSUE/REQ/MASK/ID/RESP/WAKE/OUT/EXCEPTION/FLUSH/AGE/REUSE/IDLE 的必需检查 | FG-RESET 至 FG-IDLE 全部 9 组 | CK-RESET-STAGES、CK-ALLOC-REQ、CK-ISSUE-*、CK-REQ-*、CK-MASK-HALF、CK-ID-*、CK-RESP-SAVE、CK-WAKE-*、CK-OUT-*、CK-EXCEPTION-PAYLOAD、CK-FLUSH-*、CK-AGE-*、CK-REUSE-CYCLE、CK-IDLE-STABLE | 14 行逐项对应无遗漏；跨 DUT 与父级条目按边界保留，不冒充本层已测 |
| §6/§7 首轮计划与历史记录 | 16 个 ID 构建/覆盖历史数字、48/48 与 38/4 等历史结果、former/latter 标签错误记录 | 不新增 FC；仅作范围提示 | 不引用为检查点证据 | 历史运行与旧基线数字未作为本轮证据；本轮保持 inferred/open |
| design__README.md、verification__README.md、verification__plan.md | LSQ 层次、kind×outcome、合同门禁、分层完成条件、父级/其他 DUT 边界与历史 | 对应 §3.2 与 §7 责任边界/退出条件 | 不新增本 DUT CK | 与本 DUT 范围一致；LoadQueueUncache/其他 DUT 与父块组合由上层验证，不在本层证明 |
| UncacheEntry_1.sv:46-144,180-356,443-493 | 实际导出端口、状态/复位/更新公式、输出赋值、mask half 选择、异常寄存器未复位 | 全部 FC 与 §3.5 OBS 表 | 全部 CK 均使用真实导出端口与有效相位 | 已核对端口/字段/相位；RTL 仅作为 inferred 候选来源，不冒充 confirmed 规格 |

实际修正：

- FC-ALLOC：补充父级过滤 redirect 输入、边沿 N 新请求不在同拍进入发起、8 个保留异常位仅在消费后 io_exception_bits 透传；§8.2 同步。
- FC-ID：明确合法 idResp 可在真实总线请求握手当拍或之后到达。
- FC-WAKE、FC-OUT、FC-EXCEPTION：补充 lqIdx 合法 value 0~119 含 flag；FC-EXCEPTION 补充输入保留异常位仅为接口级元信息检查；§8.2 同步。
- FC-ISSUE/FC-AGE：保留已补的寄存 pendingPtr 复位首拍使用 0 与完整 flag/value/isFormer/level 候选判据。
- CK-RESP-SAVE 增加 MMIO/NC 与延迟多周期 response；CK-AGE-CANCEL 增加 flushAfter/flushSelf 语义；CK-REUSE-CYCLE 增加各轮不同 robIdx/lqIdx/元信息；§8.3 增加跨 16-ID/ID0、父级范围与异常元信息边界说明。
- 同步核对所有 FG→FC→CK 引用：9 个 FG 覆盖 16 条 FC 各一次，24 个 CK 均指向已声明 FC，无断链、无“其他”兜底。

待确认项与未确认范围：

- 全部 16 条 FC 仍为 `inferred`（FC-RESET-EXC 为 `open`），因为任务启动时 `document_mode=derive`、`documents={}`，现有设计文档自述为验证侧整理且无设计 owner 批准；任何 `confirmed` 要求需操作者登记独立设计资料并重启任务重新盘点。
- 独立合同缺口包括复位后异常输出与最短脉宽、RobPtr/isNotAfterSlot/RedirectLevel 编码与跨环方向、idResp/mid/sid 路由、response 唯一性、wakeup/Out 取消相位、异常报告与重用清零责任；补齐前 `next_action` 保留在 YAML。
- 当前无可登记的非空文本逐行映射输入（`document_paths=null`、`rtl_paths=null`、无 pdf_text），故未生成 `docs/spec/verification/UncacheEntry_1-line-map.md`；若后续登记原文，需重新盘点并完成物理行映射后再复核本规格。
- 本节只完成设计规格的一致性核对；实际激励、比较代码、运行结果、覆盖与硬件结论仍待后续验证阶段，不因本复核宣称硬件通过。

```yaml
kind: design
dut: UncacheEntry_1
behavior_groups:
  - id: FG-RESET
    behavior: 复位终止当前已保存事务并回到空闲；复位后异常输出的合法期望另列待确认边界
    source: UncacheEntry_1/UncacheEntry_1.sv; UncacheEntry_1/design__uncache-entry.md#1-职责和实际接口差异
    responsibility: 本层 entry 的 req_valid/状态/错误/取消/寄存 pendingPtr 清零与复位后可重用；io_exception_* 寄存负载复位覆盖待确认（open），上游复位分发不在本层
    requirements: [FC-RESET, FC-RESET-EXC]
  - id: FG-ALLOC-ISSUE
    behavior: 请求被保存为单一所有者，并按 MMIO/NC 类型决定发起等待与 mmioSelect 指示
    source: UncacheEntry_1/UncacheEntry_1.sv; UncacheEntry_1/design__uncache-entry.md#2-合法事务和边界
    responsibility: 本层 entry 的请求负载锁存、类型锁存与 s_idle 发起许可；上层 FreeList 合法分配与容量回滚不在本层
    requirements: [FC-ALLOC, FC-ISSUE, FC-MMIOSEL]
  - id: FG-BUS-REQ
    behavior: 在总线请求阶段输出 robIdx/地址/vaddr/mask/nc/memBackTypeMM，背压下保持且仅握手一次，mask 按 paddr[3] 选 half
    source: UncacheEntry_1/UncacheEntry_1.sv; UncacheEntry_1/design__uncache-entry.md#1-职责和实际接口差异
    responsibility: 本层 entry 的 uncache.req valid/payload 与 mask 选择；被裁剪的 req.id/cmd/data 及父级总线协议由 LoadQueueUncache/总线承接，不伪造端口
    requirements: [FC-REQ, FC-MASK]
  - id: FG-RESP-ID
    behavior: 完整 7 位 mid==7'h1 时绑定 sid 并在 slaveId 呈现；接受响应时保存 data/nderr/derr 一次并处理取消挂起
    source: UncacheEntry_1/UncacheEntry_1.sv; UncacheEntry_1/design__uncache-entry.md#2-合法事务和边界
    responsibility: 本层 entry 的 ID 匹配/拒绝、sid 保持与响应数据/错误保存；response 的 sid 路由与 ready 由父级承接
    requirements: [FC-ID, FC-RESP]
  - id: FG-WAKEUP
    behavior: wakeup 阶段按锁存类型向正确 LQ 发出带背压的唤醒，取消相位按寄存取消位控制
    source: UncacheEntry_1/UncacheEntry_1.sv; UncacheEntry_1/design__uncache-entry.md#4-redirect与可见性的细节
    responsibility: 本层 entry 的 mmio/nc wakeup valid/payload、背压保持与推进一拍；LQ 唤醒后的 replay/bypass 消费由上层承接
    requirements: [FC-WAKE]
  - id: FG-OUTPUT-EXC
    behavior: 消费阶段向 LDU 输出数据/身份/错误并背压保持；实际消费后下一拍报告完整异常元信息一次
    source: UncacheEntry_1/UncacheEntry_1.sv; UncacheEntry_1/design__uncache-entry.md#1-职责和实际接口差异
    responsibility: 本层 entry 的 mmio/nc Out、RawData/Data 与 exception 延迟一拍寄存输出；ROB 提交/退休与父级异常汇聚不在本层
    requirements: [FC-OUT, FC-EXCEPTION]
  - id: FG-CANCEL
    behavior: 按事务阶段和 ROB slot 年龄执行 redirect 取消，已发总线请求的取消粘滞至 response 再释放，同拍边界保留消费后果
    source: UncacheEntry_1/UncacheEntry_1.sv; UncacheEntry_1/design__uncache-entry.md#4-redirect与可见性的细节
    responsibility: 本层 entry 的 needFlush/needFlushReg 与 flush 阶段选择、ROB 年龄比较；io.flush 未导出，仅通过取消后果和可重用性观察，redirect 产生由父级承接
    requirements: [FC-FLUSH, FC-AGE]
  - id: FG-REUSE
    behavior: 正常消费或取消释放后同一 entry 重新接受事务且不继承旧 sid/错误/数据/取消/异常状态
    source: UncacheEntry_1/UncacheEntry_1.sv; UncacheEntry_1/design__uncache-entry.md#3-生命周期和相位
    responsibility: 本层 entry 的释放后状态清除与新事务独立完成；上层 FreeList 再次选择的合法性与分配不在本层
    requirements: [FC-REUSE]
  - id: FG-IDLE
    behavior: 空闲与无效输入/非选择通道 ready 不产生额外事务、状态推进或副作用
    source: UncacheEntry_1/UncacheEntry_1.sv; UncacheEntry_1/design__uncache-entry.md#2-合法事务和边界
    responsibility: 本层 entry 的输出 valid 稳定与无副作用约束；外部禁用输入的非法组合压力仅按合法域边界解释，不扩张为协议承诺
    requirements: [FC-IDLE]
requirements:
  - id: FC-RESET
    statement: "reset 终止当前已保存事务并回到空闲：清除 req_valid/io_allocated、slaveAccept、uncacheState=s_idle、nderr、derr、respAccept、needFlushReg 及寄存 pendingPtr。"
    precondition: "reset 可在任意事务阶段（空闲、等 ROB、等总线接受、等回包、wakeup、等消费）施加；主状态与有效位由异步 reset 立即清零，但异常输出负载寄存器不在复位分支内。"
    observation: "io_allocated、io_mmioSelect、io_slaveId_valid、io_mmioWakeup_valid、io_ncWakeup_valid、io_mmioOut_valid、io_ncOut_valid、io_uncache_req_valid、io_exception_valid；以及复位撤除后可再次实际完成的新事务。"
    timing: "异步 reset 生效后主状态/有效寄存器清零；复位保持至少覆盖一个 clock 上升沿后 writeback=0 使 io_exception_valid_REG 清除；复位后首拍异常 payload 合法值另行见 FC-RESET-EXC。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充经设计负责人批准的独立复位合同（含 io_exception_* 复位覆盖与最短脉宽）后重启盘点；当前由 RTL 与验证侧整理文档推断。"
  - id: FC-RESET-EXC
    statement: "复位后/复位期间 io_exception_valid 与 io_exception_bits_* 的合法期望值尚未确定：RTL 未将 io_exception_valid_REG 与异常输出寄存负载纳入 reset。"
    precondition: "在任意阶段施加 reset，尤其复位前发生过 writeback 或异常报告。"
    observation: "reset 生效当拍、复位保持期间及复位释放后首拍的 io_exception_valid 与 io_exception_bits_*。"
    timing: "io_exception_valid_REG 为 writeback 的 RegNext；无 reset 覆盖，至少一个 clock 上升沿后由 writeback=0 清除；异步复位断言瞬间仍可能保留旧值。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: open
    next_action: "向接口负责人/验证负责人确认复位后异常输出是否必须立即清零及最短复位脉宽；补充独立合同并重启任务后再定 expected，当前不得算作已验证通过。"
  - id: FC-ALLOC
    statement: "io_req_valid 在本拍无 flush 时保存完整请求负载并置位 io_allocated；flush 优先于写入；nc/mmio 二者择一决定事务类型。"
    precondition: "entry 当前无所有者（req_valid=0，由上层 FreeList 保证）；父级已过滤被当前 redirect 取消的输入；io_req_valid 为 Valid-only 无 ready，不测试覆盖活动 entry；合法请求时 nc 与 mmio 恰一位为 1；合法分配拍不存在内部 flush（内部 flush 与活动 owner 同拍送新 req 属非法覆盖，不承诺零气泡分配）。"
    observation: "下一拍 io_allocated；后续有效输出阶段暴露 robIdx/lqIdx/vaddr/paddr/fullva/gpaddr/mask/nc/mmio/memBackTypeMM/isHyper/isForVSnonLeafPTE；8 个输入 exceptionVec 保留位在消费后 io_exception_bits_* 透传。"
    timing: "在时钟边沿 N 采到 io_req_valid 且 flush=0 时，边沿后 io_allocated=1 且负载供后续阶段使用；该拍新请求不被当作已发总线请求，最早在后续边沿用已保存项和寄存 pendingPtr 判定发起；同拍 flush 时新 req 被丢弃。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充独立请求/分配接口合同确认字段透传与 Valid-only 所有权规则后重启盘点；当前按 RTL 与验证侧文档推断。"
  - id: FC-ISSUE
    statement: "从空闲进入发起阶段的许可：NC 请求无需等待 ROB pendingPtr；MMIO 请求须按寄存后的 robPendingPtr 以 ROB slot 年龄判定 req.robIdx 不晚于 pendingPtr（isNotAfterSlot，含 flag/isFormer 与跨环）才进入 s_req；进入前 state 保持 s_idle。"
    precondition: "req 已保存且无 needFlush/flush；robPendingPtr 与 robIdx 位于合法半环窗口。"
    observation: "io_uncache_req_valid 首次有效所需等待周期；io_mmioSelect 在 MMIO 进入非空闲阶段后的值；pendingPtr 输入变化后下一拍才影响判断的相位。"
    timing: "pendingPtr_next_r 为 io_rob_pendingPtr 的一级寄存（GatedRegNext 等价 RegNext）；在 s_idle 每拍按寄存值判断，条件成立的时钟边沿后进入 s_req，下一拍可见 io_uncache_req_valid 候选；pendingPtr_next_r 在 reset 时清 0，复位后首个时钟沿的判定先使用 0，再于该沿采样输入。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充 RobPtr/isNotAfterSlot 独立合同（含 160 项非 2 幂环及 former/latter 编码）确认方向与边界后重启盘点。"
  - id: FC-MMIOSEL
    statement: "io_mmioSelect = (uncacheState != s_idle) & req_mmio：已保存 MMIO 处于非空闲事务阶段（s_req/s_resp/s_wakeup/s_wait）时为 1，不等价于 uncache.req.valid 或总线已握手；NC 事务恒为 0。"
    precondition: "请求已保存，处于任一事务阶段或空闲；req.mmio 为该事务锁存类型。"
    observation: "各阶段的 io_mmioSelect 与 io_uncache_req_valid/io_mmioWakeup_valid/io_mmioOut_valid 的区分，以及 NC 时恒 0。"
    timing: "随 uncacheState 与 req_mmio 组合变化，非寄存输出。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充父级 mmioSelect/mmioBusy 消费者合同后确认该判别语义；当前按 RTL 与验证侧文档推断。"
  - id: FC-REQ
    statement: "进入 s_req 且本拍无 needFlush 时 io_uncache_req_valid=1；输出锁存的 robIdx(flag/value/isFormer)、addr=paddr、vaddr、8 位 mask、nc、memBackTypeMM；ready=0 时保持 valid 与全部负载不变；每次事务只在 valid&ready 握手沿向总线发起一次并进入 s_resp。"
    precondition: "请求处于 s_req；总线按标准 valid/ready 接纳；握手前被 redirect 取消时在同拍抑制 valid 并 flush。"
    observation: "io_uncache_req_valid 与 io_uncache_req_bits_* 在背压各拍及真实握手沿；握手后不再重复有效；握手前取消后下一拍不再发起且 entry 可重用。"
    timing: "s_req 状态下组合有效；在 valid&ready 的上升沿进入 s_resp；s_req 中 needFlush=1 时同拍 io_uncache_req_valid 被压制并在该边沿 flush 回 s_idle。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充 uncache 总线请求协议独立合同（含背压下负载保持与一次握手）后重启盘点；当前按 RTL 与验证侧文档推断。"
  - id: FC-MASK
    statement: "io_uncache_req_bits_mask 按 paddr[3] 选择 16 位请求 mask 的高 8 位（paddr[3]=1 取 mask[15:8]）或低 8 位（paddr[3]=0 取 mask[7:0]），逐位保留请求字节范围，不扩宽或错选 half。"
    precondition: "io_uncache_req_valid 有效（s_req 且无 needFlush）；mask 为任意 16 位合法输入值。"
    observation: "真实总线请求握手沿的 io_uncache_req_bits_mask 与输入 paddr[3]/mask 的独立选择结果逐位比较。"
    timing: "与 req 锁存负载同拍组合输出；在未握手背压期间保持。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充 uncache 总线字节 mask 协议独立合同后确认对齐与 half 选择；当前按 RTL 与验证侧文档推断。"
  - id: FC-ID
    statement: "仅当 req_valid=1、io_uncache_idResp_valid=1 且完整 7 位 mid==7'h1 时接受 ID 绑定（slaveAck）：锁存 sid 到 slaveId，并在非 flush 且无新 req 时使下一拍 io_slaveId_valid=1；其他 mid（含仅低位相同的别名）不得改变 slaveAccept/slaveId；sid 0~15 在生命周期内保持至释放/取消/重用。"
    precondition: "idResp 为 Valid-only；合法绑定在真实总线请求握手当拍或之后、response 之前到达且当前有所有者；其他 mid 可在任意阶段广播；不把无 sid 或无请求握手的 response 当作合法输入。"
    observation: "io_slaveId_valid/io_slaveId_bits 在绑定前后、保持期、writeback/flush/新 req 后的值；错误 mid 不产生绑定；req_valid=0 时 idResp 不产生 slaveId_valid。"
    timing: "在 idResp 命中且无 flush/新 req 冲突的时钟边沿锁存 slaveId 并置 slaveAccept=1；命中当拍 slaveAccept 仍为旧值、下一拍可见；writeback/flush/同拍新 req 后 slaveAccept 清零，slaveId 仅在 valid 有效时有意义。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充 idResp/mid/sid 路由协议独立合同确认 7 位完整比较与 valid 有效窗口；当前按 RTL 与验证侧文档推断。"
  - id: FC-RESP
    statement: "io_uncache_resp_valid 且当前未接受过响应时（respAccept=0）保存 64 位 data、nderr 与 error；在合法 s_resp 阶段收到 response 后：若已有取消（当前拍 needFlush 或寄存 needFlushReg）则同拍 flush 回 s_idle 且不产生 wakeup/Out；否则进入 s_wakeup。每个事务最多接受一次响应。"
    precondition: "response 仅在真实 uncache.req 握手后、当前等待响应时到达且最多一次；data 与两个错误位任意组合（00/01/10/11）合法；不测试无 sid 路由或提前响应。"
    observation: "响应后下一拍起 nderr/derr/uncacheData 在有效输出（wakeup/Out/exception）上的值；四种错误组合；取消挂起时收到响应后无 wakeup/Out 且 io_allocated 清零；重复 response 不改变已存响应或状态。"
    timing: "响应被接受的上升沿后保存 data/错误并进入 s_wakeup 或直接 flush；respAccept 在接受后置 1，在后续 writeback/needFlush 清除前阻止重复采样。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充 uncache 响应协议独立合同确认每事务一次与取消挂起时的回包处理；当前按 RTL 与验证侧文档推断。"
  - id: FC-WAKE
    statement: "在 s_wakeup 阶段按锁存类型仅产生对应 wakeup：MMIO 拉高 io_mmioWakeup_valid（req_mmio 门控），NC 拉高 io_ncWakeup_valid（req_nc 门控）；valid 由 ~needFlushReg 屏蔽而不被当前拍 needFlush 直接屏蔽；bits 输出原事务 lqIdx(flag/value)。ready=0 时 valid/bits 保持；对应 ready 接受后只推进一次到 s_wait；非匹配类型 ready 无副作用；进入 s_wakeup 后若 needFlush/needFlushReg 成立则转 flush 回空闲，不产生后续 Out。"
    precondition: "已收到合法 response 并进入 s_wakeup；lqIdx 取合法 value 0~119 并含 flag；wakeup ready 可任意背压（本变体两类 ready 均保留真实背压）。"
    observation: "io_mmioWakeup_valid/bits_* 与 io_ncWakeup_valid/bits_* 在背压、各类型 ready 变化、当前 redirect 到来拍的值；wakeup 握手拍与 Out 首次有效拍的先后；取消后无 s_wait 的 Out。"
    timing: "s_wakeup 状态组合有效；对应 ready 握手在该状态上升沿转到 s_wait；同拍 needFlush=1 时同拍仍可能 valid/handshake，但该边沿因 flush 回 s_idle；needFlushReg=1 时 valid 被掩码且转 flush。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充 wakeup 握手与相位独立合同（含取消同拍是否允许 wakeup）后重启盘点；当前按 RTL 与验证侧文档推断。"
  - id: FC-OUT
    statement: "在 s_wait 阶段按锁存类型输出：NC 拉高 io_ncOut_valid 并给出 data=uncacheData、paddr=req_paddr、lqIdx、exceptionVec_5=nderr/exceptionVec_19=derr；MMIO 拉高 io_mmioOut_valid 并给出 debug_paddr=req_paddr、lqIdx、exceptionVec_5=nderr/_19=derr，同时 io_mmioRawData_lqData 输出 uncacheData；ready=0 时 valid 与全部有效负载保持；仅对应类型 ready 与 valid 同拍的写回边沿消费并释放 entry 一次（io_allocated 清 0、slaveAccept 清 0），并产生后一拍 exception。当前拍 needFlush 不直接屏蔽 Out.valid；同拍 redirect 与 ready 可同时消费并保留写回后果。"
    precondition: "事务已过 wakeup 进入 s_wait；lqIdx 取合法 value 0~119 并含 flag；消费 ready 可任意背压；合法输入允许 s_wait 中 redirect 与 ready 同拍，不要求取消必然屏蔽 Out。"
    observation: "io_mmioOut_*/io_mmioRawData_lqData 与 io_ncOut_* 在背压各拍及真实消费握手沿的 payload；非选择通道 ready 不触发写回；消费后 io_allocated 与 slaveId_valid 归零；消费同拍 redirect 时仍产生 exception 报告。"
    timing: "s_wait 状态组合输出 valid；valid&对应 ready 的上升沿为写回/释放点，之后一拍 io_exception_valid 置 1 且状态回 idle；mmioRawData_lqData 恒输出 uncacheData，仅在 mmioOut_valid 时有数据语义。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充 LDU 消费/replay 接口合同确认 Out 有效与取消同拍保留行为；当前按 RTL 与验证侧文档推断。"
  - id: FC-EXCEPTION
    statement: "每次实际写回（消费握手）在下一拍产生恰好一拍 io_exception_valid=1，并输出原事务元信息：输入 exceptionVec 的 8 个保留位（23/21/15/13/7/6/4/3）原值透传，响应错误映射 5=nderr、19=derr，robIdx flag/value/isFormer、fullva、gpaddr、isHyper、isForVSnonLeafPTE 保持原请求值；无错误（00）也报告。无新消费时下一拍 valid 撤回。"
    precondition: "上一拍（写回沿）发生过有效消费（writeback=1）；原请求 lqIdx 合法 value 0~119 并含 flag（不在 exception 输出中）；8 个保留输入异常位仅作接口级元信息透传，不代表父级普通异常入队合法；本要求不含复位后首拍异常输出（见 FC-RESET-EXC）。"
    observation: "消费边沿后一拍 io_exception_valid 与全部 io_exception_bits_*；四种响应错误组合与 8 个输入异常位逐位比较；无新消费时下一拍 valid 应回落 0。"
    timing: "io_exception_valid = RegNext(writeback)，io_exception_bits 在 writeback 沿寄存；在消费上升沿后的一拍有效，不是同拍组合输出。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充异常报告接口独立合同确认延迟一级寄存、无错误仍报告与位域映射；当前按 RTL 与验证侧文档推断。"
  - id: FC-FLUSH
    statement: "按事务阶段执行取消并保持粘滞取消语义：s_idle 中 needFlush 使 entry 释放回空闲且无总线/输出副作用；s_req 中 needFlush 同拍压制 io_uncache_req_valid 并 flush 释放；s_resp 中 needFlush 仅锁存 needFlushReg、继续等待 response，后续 redirect 撤回也不能清除该取消，真正 response 到达同拍 flush 释放且不产生 wakeup/Out；s_wakeup 中 needFlush/needFlushReg 转 flush 回空闲（当前拍可能仍存在 wakeup valid/handshake）；s_wait 中 needFlush 或 writeback 转 flush 释放（同拍 ready 仍可写回并产生 exception）。flush 清除 req_valid/slaveAccept/needFlushReg，取消后不得出现旧事务的后续 wakeup/Out/exception（除已发生消费的 exception）。"
    precondition: "req_valid=1 且收到合法 redirect（按 ROB 年龄匹配）；redirect 可出现在任一事务阶段；已发总线请求后必须等待 response 再安全释放，不能提前重用。"
    observation: "各阶段施加匹配/不匹配 redirect 后 io_allocated、状态对应的 valid 输出、io_uncache_req_valid、io_mmioSelect、io_slaveId_valid 及后续可重用性；等待回包期间多次/撤销 redirect 的粘滞效果；取消后无旧数据 wakeup/Out；同拍唤醒/消费边界。"
    timing: "flush 为组合信号（按当前 uncacheState 与 needFlush/needFlushReg/response/writeback 选择）；在 flush 生效沿清除 req_valid 等；等待回包阶段延迟到 response 同拍 flush；needFlushReg 在 flush 时清 0，否则当 needFlush 置 1。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充 redirect/flush 生命周期独立合同确认各阶段取消时机与粘滞语义；当前按 RTL 与验证侧文档推断。"
  - id: FC-AGE
    statement: "取消与 MMIO 发起均按 ROB 指针年龄而非单纯 value 相等判定：needFlush 在 req_valid & redirect_valid 下按候选判据 level & 同 flag/同 value/同 isFormer 或 flag 异或 (req.value > redirect.value) 或 同 flag/同 value & !req.isFormer & redirect.isFormer 成立；MMIO 发起按候选判据 req_nc 或 flag 异或 (req.value < pending.value) 或 同 flag/同 value & (req.isFormer & !pending.isFormer 或 req.isFormer==pending.isFormer) 判定不晚于寄存 pendingPtr；较老或不匹配 redirect 不得取消当前 owner。"
    precondition: "ROB 指针处于合法半环窗口（含 159→160 回绕、former/latter 编码），redirect.level 为合法值。"
    observation: "不同 flag/value/isFormer 组合与跨环边界下 needFlush 对 req 存活/取消的后果；MMIO 发起等待时长随 pendingPtr 年龄的变化；较老 redirect 后事务仍正常推进到 wakeup/Out/exception。"
    timing: "needFlush 为组合判定作用于当前拍的阶段/flush；MMIO 发起在 s_idle 的时钟边沿用寄存后的 pendingPtr_next_r 判定；redirect 与 req 同拍时依赖 req_valid 旧值不取消新写入。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补独立 RobPtr/RedirectLevel 合同确认 flag/isFormer/level 编码与全部跨环方向；当前由 RTL 与验证侧文档推断，边界样本需成对控制。"
  - id: FC-REUSE
    statement: "正常消费或取消释放后，同一 entry 可再次接受新请求并独立完成，不继承旧 sid/error/data/exception/取消状态：slaveId_valid 从 0 重新开始、新绑定才更新 slaveId；新请求清除 nderr/derr；新响应覆盖 uncacheData；旧异常报告不因新事务重复；pendingPtr 条件按当前输入重新判定。"
    precondition: "前一事务已通过 writeback 或 flush 释放（io_allocated=0）；新请求再次满足无所有者合法分配前提。"
    observation: "释放后下一事务完整周期（alloc→req→idResp→resp→wakeup→Out→exception）的 sid/error/data/exception 与旧事务回执逐字段对比；不同类型（MMIO↔NC）交替与连续多轮重用；旧已发请求被取消后新事务仍等待旧 response 安全释放的边界。"
    timing: "新 req 在释放后的时钟边沿保存并清 slaveAccept；错误位在新 req 写入后保持 0；slaveId 内容仅在 io_slaveId_valid=1 时有意义；新 response 接受后才更新 uncacheData。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充重用/释放独立合同确认旧状态清零责任在 entry 还是上层；当前按 RTL 与验证侧文档推断。"
  - id: FC-IDLE
    statement: "空闲或无效输入时不得产生额外事务或副作用：io_allocated=0 时所有事务输出 valid 保持 0（io_mmioWakeup/io_ncWakeup/io_mmioOut/io_ncOut/io_uncache_req/io_slaveId/io_mmioSelect）；io_req_valid=0、io_redirect_valid=0、io_uncache_idResp_valid=0、io_uncache_resp_valid=0 时其 payload 即使任意变化也不得改变状态或输出；非选择通道 ready（如 NC 期间 mmioOut_ready、MMIO 期间 ncOut_ready、无用类型 wakeup_ready）不得触发握手/写回/推进。"
    precondition: "entry 空闲或处于与 ready 类型不匹配的保持阶段；禁用输入的 payload 可为任意值。"
    observation: "空闲多拍及保持阶段中所有 valid 与有效 payload 的稳定性；无效输入翻转 payload 后状态与输出无变化；仅匹配通道 ready 才能推进。"
    timing: "组合 valid 与状态/有效位保持一致；在无有效输入和匹配 ready 的每个时钟边沿状态不变。"
    source: "UncacheEntry_1/UncacheEntry_1.sv"
    basis: inferred
    next_action: "补充空闲/禁用 payload 与背压接口独立合同确认无副作用要求；当前按 RTL 与验证侧文档推断。"
checkpoints:
  - id: CK-RESET-STAGES
    requirement: FC-RESET
    stimulus: "在空闲、等待 ROB、s_req、等待回包、wakeup、等待消费及复位前刚发生写回的合法事务阶段分别施加异步高有效 reset，保持至少一个 clock 上升沿后撤除，再提交新的合法 MMIO/NC 请求。"
    observation: "复位断言当拍及保持期间的 io_allocated、io_mmioSelect、io_slaveId_valid、io_mmioWakeup_valid、io_ncWakeup_valid、io_mmioOut_valid、io_ncOut_valid、io_uncache_req_valid、io_exception_valid；复位释放后新事务各阶段输出。"
    comparison: "按独立事务生命周期模型预期主状态与所有有效输出清零、旧事务无 wakeup/Out/消费/异常完成；复位释放后新事务完整比较独立预期并结清旧事务义务。复位后异常负载见 CK-RESET-EXC-PENDING，不把首拍异常 payload 计入本检查。"
  - id: CK-RESET-EXC-PENDING
    requirement: FC-RESET-EXC
    stimulus: "在先发生一次正常消费写回/异常报告后，于任意阶段施加 reset，分别观察断言当拍、保持期间和释放后首拍的异常输出。"
    observation: "io_exception_valid 与全部 io_exception_bits_* 在复位断言、保持和释放首拍的值。"
    comparison: "当前无独立复位合同，期望值未确定；记录实测只作为待确认证据，不判定 PASS/FAIL，不把旧负载或任选值当作期望。待负责人确认是否立即清零与最短脉宽后再定义比较。"
  - id: CK-ALLOC-REQ
    requirement: FC-ALLOC
    stimulus: "在空闲(io_allocated=0)且合法 nc/mmio 二选一的条件下提交可区分字段值的请求（不同 robIdx/lqIdx/地址/属性/8 个保留异常位），覆盖 MMIO 与 NC。"
    observation: "请求被接受的时钟边沿后下一拍 io_allocated；后续 io_uncache_req_bits_*、wakeup bits、Out 通道与 io_exception_bits_* 中对应字段值。"
    comparison: "以独立输入记录预期下一拍 io_allocated=1，各有效输出阶段字段与输入逐字段相等；无效 payload 阶段不比较；不得在活动 owner 上覆盖请求或把同拍内部 flush 当作零气泡分配。"
  - id: CK-ISSUE-NC
    requirement: FC-ISSUE
    stimulus: "保存合法 NC 请求并任意设置 rob_pendingPtr（含不许可年龄），保持总线 ready 合法。"
    observation: "io_allocated 后下一拍起的 io_uncache_req_valid、io_mmioSelect 与状态后果（观察通道响应推进）。"
    comparison: "独立模型预期 NC 不等待 pendingPtr，在请求保存后的下一边沿进入发起阶段并在无取消时呈现 io_uncache_req_valid；比较首次 valid 拍与预期相位一致。"
  - id: CK-ISSUE-MMIO
    requirement: FC-ISSUE
    stimulus: "保存合法 MMIO 请求，遍历 pendingPtr 相对 robIdx 的 older/equal/later、flag 跨越 159→160、former/latter 组合，并在事务中改变 pendingPtr 观察寄存相位。"
    observation: "io_allocated 后各拍的 io_uncache_req_valid；pendingPtr 输入变化后的第一/第二拍 io_uncache_req_valid 相位。"
    comparison: "用独立 ROB 年龄模型计算不晚于寄存 pendingPtr 的条件（含复位后首拍使用 0 的相位），比较进入 s_req 的许可拍与 io_uncache_req_valid 首次有效拍；不许可时保持 s_idle 且无总线请求。"
  - id: CK-MMIOSEL-LEVELS
    requirement: FC-MMIOSEL
    stimulus: "分别完成合法 MMIO 与 NC 事务，覆盖 s_idle、s_req、s_resp、s_wakeup、s_wait 各阶段。"
    observation: "每拍 io_mmioSelect 与 io_uncache_req_valid/io_mmioWakeup_valid/io_mmioOut_valid。"
    comparison: "独立阶段模型预期 io_mmioSelect 仅当锁存类型为 MMIO 且状态非空闲时为 1，否则恒 0；与 req_valid 或握手无必然等价关系。"
  - id: CK-REQ-HOLD
    requirement: FC-REQ
    stimulus: "进入 s_req 后对 io_uncache_req_ready 施加 0/短/长背压，并给可区分的 robIdx/paddr/vaddr/mask/nc/memBackTypeMM，最后释放 ready 完成握手。"
    observation: "s_req 各拍及真实 valid&ready 沿的 io_uncache_req_valid 与全部 io_uncache_req_bits_*；握手后各拍 valid。"
    comparison: "独立合法总线模型预期背压期间 valid 与全部 payload 保持，仅首个 valid&ready 沿算一次握手并转入等待回包，握手后不再重复请求；完成义务核对无第二次请求且后续响应阶段正常。"
  - id: CK-REQ-CANCEL
    requirement: FC-REQ
    stimulus: "在 s_req 且 ready=0/1 两种背压条件下，对保存的 robIdx 施加匹配 redirect 使 needFlush 生效。"
    observation: "redirect 同拍及下一拍的 io_uncache_req_valid、io_allocated 与后续输出。"
    comparison: "预期 needFlush 同拍压制 io_uncache_req_valid、该边沿 flush 释放（io_allocated=0）且无后续 wakeup/Out，不产生总线握手；随后新合法请求可重新发起。"
  - id: CK-MASK-HALF
    requirement: FC-MASK
    stimulus: "在请求中令 paddr[3]=0/1，分别配 16 位 mask 的单 bit、多 bit 与互补值（含高低半区不同）并覆盖背压。"
    observation: "真实请求握手沿及背压各拍的 io_uncache_req_bits_mask 与 io_uncache_req_bits_addr[3]。"
    comparison: "独立字节掩码模型按 paddr[3] 选择输入 mask[7:0] 或 mask[15:8]，与实测 8 位 mask 逐位相等，背压期间不变。"
  - id: CK-ID-BIND
    requirement: FC-ID
    stimulus: "在 req_valid=1 的事务生命周期中（总线握手后/response 前）以完整 mid==7'h1 发送 idResp，遍历 sid 0~15，并覆盖保持期与 writeback/flush。"
    observation: "绑定边沿前后各拍的 io_slaveId_valid 与 io_slaveId_bits；writeback/flush/新请求后 slaveId_valid。"
    comparison: "独立身份模型预期命中边沿后下一拍 slaveId_valid=1 且 bits=sid，sid 完整保持至 writeback/flush/新请求；无效/旧 sid 不比较，完成义务核对 header 绑定与释放一致。"
  - id: CK-ID-REJECT
    requirement: FC-ID
    stimulus: "在 req_valid=1 与 req_valid=0 两种情况下，发送所有其他 mid 值（含仅低位等于 1 的高位别名，如 7'h11/7'h21）的 idResp。"
    observation: "命中前后 io_slaveId_valid/io_slaveId_bits 及后续事务行为。"
    comparison: "独立路由模型预期凡完整 mid!=7'h1 或 req_valid=0 均不改变 slaveAccept/slaveId，不产生 io_slaveId_valid，不影响后续正常绑定；比较实测不变性。"
  - id: CK-RESP-SAVE
    requirement: FC-RESP
    stimulus: "对 MMIO 与 NC 事务在真实 uncache.req 握手后等待 response 阶段，遍历 error/nderr 四种组合、64 位 data 高低位模式并覆盖延迟若干周期后到达的 response；并分别在无取消与已施加 redirect(needFlush/needFlushReg) 下送一次合法 response。"
    observation: "response 被接受后的状态 aftermath：wakeup/Out/exception 有效输出上的 uncacheData、exceptionVec_5/19、io_allocated；取消挂起时无 wakeup/Out。"
    comparison: "独立响应记录预期 data 与两个错误位被保存并在后续有效输出正确呈现；未取消时进入 wakeup，取消挂起时同拍 flush 回空闲、io_allocated=0 且不产生 wakeup/Out；重复响应不在合法域内，不据此声明协议通过。"
  - id: CK-WAKE-SELECT
    requirement: FC-WAKE
    stimulus: "对合法 MMIO 与 NC 事务分别进入 wakeup 阶段，对对应与非对应 io_mmioWakeup_ready/io_ncWakeup_ready 施加背压与释放，保持原 lqIdx(flag/value)。"
    observation: "各拍 io_mmioWakeup_valid/bits 与 io_ncWakeup_valid/bits，以及匹配握手后 Out 通道首次有效拍。"
    comparison: "独立类型模型预期仅锁存类型匹配通道 valid=1 且 bits 为原 lqIdx；背压期间 valid/bits 保持，非匹配 ready 无副作用，匹配 ready 握手一次后仅推进到 s_wait 并随后出现对应 Out；类型错误通道恒 0。"
  - id: CK-WAKE-CANCEL
    requirement: FC-WAKE
    stimulus: "在 s_wakeup 且 ready=0/1 时分别施加当前拍 needFlush（历史未取消）与已寄存 needFlushReg 的 redirect 状态；覆盖后续 redirect 撤回。"
    observation: "redirect 拍及下一拍的 wakeup valid/bits、io_allocated、wakeup 握手是否发生及后续 Out。"
    comparison: "预期 needFlushReg 掩码 wakeup valid 且转 flush；仅当前 needFlush 时同拍可仍见 valid/握手但该边沿 flush 回 s_idle 且不产生后续 Out；粘滞取消不因 redirect 撤回消失；核对无旧 Out 并可重用。"
  - id: CK-OUT-DATA
    requirement: FC-OUT
    stimulus: "对 MMIO 与 NC 事务进入 s_wait，分别在对应 ready=0/短/长背压与释放下消费；对非对应通道 ready 也施加变化；遍历 data/error/paddr/lqIdx。"
    observation: "s_wait 各拍 io_mmioOut_valid/io_mmioRawData_lqData/io_mmioOut_bits_* 与 io_ncOut_valid/io_ncOut_bits_*，真实消费沿载荷及之后 io_allocated/io_slaveId_valid/io_exception_valid。"
    comparison: "独立消费模型预期仅匹配通道 valid=1 且 payload 与请求/响应独立记录逐字段相等（mmioRawData 仅在 mmioOut_valid 时有意义，NC paddr/data 与错误位对应）；背压保持、非匹配 ready 不写回、消费仅释放一次（无重复 Out/写回）并触发下一拍 exception。"
  - id: CK-OUT-CANCEL
    requirement: FC-OUT
    stimulus: "在 s_wait 施加匹配 redirect（needFlush），分别与 ready=0 及 ready=1 同拍，并与无 redirect 的消费成对对照。"
    observation: "redirect 拍 io_mmioOut_valid/io_ncOut_valid 与 payload、写回发生情况、下一拍 io_allocated/io_slaveId_valid/io_exception_valid。"
    comparison: "预期当前拍 needFlush 不直接屏蔽 Out.valid；ready=0 时转 flush 释放且无消费异常；ready=1 与 redirect 同拍仍算一次消费、产生对应下一拍 exception 并释放；对照确认写回后果不丢失且无二次消费。"
  - id: CK-EXCEPTION-PAYLOAD
    requirement: FC-EXCEPTION
    stimulus: "对每次合法消费（四种 error/nderr 组合与 00）写回后观察下一拍，并遍历 8 个保留输入异常位全 0/全 1/单 bit 翻转、robIdx/fullva/gpaddr/isHyper/isForVSnonLeafPTE 可区分值；连续消费与单次消费后观察撤回。"
    observation: "写回沿后第一拍与下一拍 io_exception_valid 与全部 io_exception_bits_*。"
    comparison: "独立异常记录预期写回后一拍 valid=1 恰好一拍，8 位透传原值、5=nderr/_19=derr、元信息字段与原请求逐位相等；无错误也报告；无新消费时下一拍 valid=0。"
  - id: CK-FLUSH-EARLY
    requirement: FC-FLUSH
    stimulus: "在保存后尚未发起（s_idle 等 ROB）与 s_req（ready=0/1）阶段，对匹配 robIdx 施加 redirect，并覆盖 redirect 撤销与持续。"
    observation: "redirect 拍及后续 io_allocated、io_uncache_req_valid 与全部输出 valid；新请求重用结果。"
    comparison: "预期 s_idle/wait ROB 与 s_req 的匹配取消立即 flush 释放 io_allocated=0，s_req 同拍压制 req_valid，不产生总线握手或后续 wakeup/Out/exception（除已发生消费），取消后 entry 可接受并完成新事务。"
  - id: CK-FLUSH-RESP-STICKY
    requirement: FC-FLUSH
    stimulus: "在 s_resp 等待回包阶段施加匹配 redirect 使 needFlushReg 置位，随后撤回 redirect；再送唯一合法 response；与无取消响应成对对照。"
    observation: "redirect 拍、撤回后各拍、response 到达拍及之后的 io_allocated、io_uncache_req_valid、wakeup/Out/exception 输出。"
    comparison: "预期 s_resp 中取消只锁存 needFlushReg 且不提前释放；撤回 redirect 后仍保持取消；response 到达同拍 flush 回 s_idle、io_allocated=0 且不产生 wakeup/Out（旧数据不报告）；对照无取消时进入 wakeup。"
  - id: CK-FLUSH-WAKE-OUT
    requirement: FC-FLUSH
    stimulus: "在 s_wakeup 与 s_wait 分别施加匹配 redirect，覆盖 wakeup ready=0/1、Out ready=0/1 同拍边界与响应前/后取消。"
    observation: "各阶段 redirect 拍与后续匹配通道 valid、握手、io_allocated、slaveId_valid、下一拍 exception。"
    comparison: "预期 s_wakeup 取消后转 idle 且无后续 Out；s_wait 取消/写回转 idle 释放；同拍 wakeup/Out 握手或消费的公开后果按 RTL 合法相位保留（消费同拍产生后一拍 exception），取消后旧事务无其他完成且 entry 可重用。"
  - id: CK-AGE-CANCEL
    requirement: FC-AGE
    stimulus: "对保存的 req.robIdx 与 redirect.robIdx 构造同 flag 较新/较老/相等、flag 不同跨环（含 159→160）、value 相等时 level=0/1（含 flushAfter/flushSelf 语义）与 isFormer/latter 组合，配对匹配与不匹配 redirect。"
    observation: "redirect 拍与后续事务是否取消（io_allocated、各阶段 valid/无旧完成）及老请求是否正常推进到 wakeup/Out/exception。"
    comparison: "独立 ROB 年龄模型按候选判据计算 needFlush；比较取消/幸存结果与模型一致；较老或不匹配 redirect 事务必须完整完成，匹配 redirect 按阶段取消，禁止只用 value 相等判断。"
  - id: CK-AGE-ISSUE
    requirement: FC-AGE
    stimulus: "对保存的 MMIO robIdx 与 pendingPtr 构造 older/equal/later、同/异 flag 与 former/latter、ROB 159→160 回绕组合，并改变 pendingPtr 观察寄存相位。"
    observation: "各拍 io_uncache_req_valid 首次有效拍与状态推进；不许可时保持空闲无请求。"
    comparison: "独立 ROB 年龄模型按不晚于寄存 pendingPtr 的候选判据计算许可拍；比较发起拍与模型一致，覆盖跨环与 former/latter 方向；不把数值相等当作唯一许可。"
  - id: CK-REUSE-CYCLE
    requirement: FC-REUSE
    stimulus: "在同一 entry 上依次完成正常消费后重用、取消释放后重用、MMIO↔NC 交替及连续多轮，每轮使用不同 sid/error/data/robIdx/lqIdx/异常元信息/取消历史。"
    observation: "每轮全生命周期公开输出与新事务的 sid_valid/sid/error/Out data/exception 输出与旧事务对比。"
    comparison: "独立生命周期记录预期新事务仅在自身合法请求/响应/绑定后出现对应值，旧 sid_valid 从 0 重来、旧 error/data/exception 不泄漏/不重复；每轮按身份与字段完整比较并结清，不以旧值残留作为新值证据。"
  - id: CK-IDLE-STABLE
    requirement: FC-IDLE
    stimulus: "entry 空闲多拍，期间翻转 req/idResp/resp/redirect 的 payload 而保持 valid=0，并在保持阶段翻转非选择通道 ready 与禁用输入；再与有效输入成对对照。"
    observation: "空闲与保持阶段各拍 io_allocated、io_mmioSelect、io_slaveId_valid、各 wakeup/Out/req valid 与有效 payload 的稳定性/不变性。"
    comparison: "独立空闲期望所有事务输出 valid=0（写回后合法一拍 exception 除外）、禁用 payload 变化前后状态与输出完全相同、非选择 ready 不触发握手/推进；有效输入对照确认检查能区分。"
```
