
# mem_unit 设计规格

## 范围、版本与依据

| 项 | 本轮约定 |
| --- | --- |
| DUT | `llc/mem_unit`，DUT 键 `mem_unit` |
| RTL 顶层 | `MemUnit` |
| 基线 | 香山公开主线 `public-9b0eeb0a5`，提交 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，`DefaultConfig` |
| 基线元数据 | `baseline.json` |
| 工程入口 | `ut_project/workspace.json`；环境登记为 `env/__init__.py`；测试入口登记为 `tests` |
| 资料模式 | `derive`：`results/input_inventory.json` 中 `documents` 为空，没有独立接口、CHI 编码或微架构合同 |
| RTL 生成器 | `CIRCT firtool-1.162.0-param`，见三个 RTL 文件首行 |
| 参数 | 顶层模块没有参数；实现固定为 16 个缓冲槽 |
| 当前阶段 | DUT 功能与端口理解已完成；未构建、未仿真，未形成功能或覆盖结论 |

RTL 输入及实现指纹如下。输入文件只读，不作修改。

| 文件 | 物理行数 | SHA-256 |
| --- | ---: | --- |
| `inputs/rtl/MemUnit.sv` | 7526 | `90a9d9fe0a46645413df723ee8885b255cd520cec17e33da5198bf6fa3308c38` |
| `inputs/rtl/FastArbiter_119.sv` | 1322 | `9aac7885a70df1e709c6c4f3a8cd99482be39b0176c9a65f31f1c0b28627283f` |
| `inputs/rtl/FastArbiter_121.sv` | 728 | `1ddec599dfdb927e375c78bb419ba11778c34c0257c222e3b6d272d42b126763` |
| 合计 | 9576 | 与 `COVERAGE-POLICY.json` 的 `rtl_physical_lines` 一致 |

`MemUnit` 只实例化两个已登记的仲裁器：`FastArbiter_119 txreqArb`（`inputs/rtl/MemUnit.sv:6630`）和 `FastArbiter_121 txdatArb`（`inputs/rtl/MemUnit.sv:7179`）。登记构建配方位于 `ucagent-ut.yaml#runtime_options.ut_native_build_recipe`：顶层源为 `inputs/rtl/MemUnit.sv`，附加 `FastArbiter_119.sv` 与 `FastArbiter_121.sv`，`top=MemUnit`、`jobs=2`、`timing=false`、`build_timeout=14400`、无宏与额外 include 目录。

### 与历史只读交付的关系

`previous_project/` 仅作为只读参考。其历史交付结论为 `INCOMPLETE`；其中的规格、模型、用例、检查器、覆盖代码和旧运行结果均不构成本轮通过信用。历史参考规格记录的是另一组 RTL 指纹、提交 `5c80ed989e73627875fc0d7ff03516daee0aec84` 和 `CIRCT firtool-1.149.0`，而本轮三个 RTL 文件的行数与 SHA-256 均已变化。工作区没有保留旧 RTL 字节，因此无法在本轮独立重放行级 diff，也不能声称行为等价。复用的任何需求或节点都必须按当前 RTL 重新核对并产生新的受管构建与运行证据。

由于独立输入文档为空，本规格中的接口含义、固定编码、状态转移和预期行为都只能作为 `inferred` 候选；关键合法域与外部协议条件保持 `open`，不得写为 `confirmed`。

### 旧交付状态与节点对应

`previous_project/docs/Report.md` 的旧交付状态是 `INCOMPLETE`，不是硬件通过：旧全量记录 99 个 pytest 节点 PASS（70 个功能节点、29 个设施自检节点），26 条 `FC-*` 仍全部为 `UNCERTAIN`；旧功能覆盖 100% 和旧原生覆盖 3591/3593 行、699/702 分支等数据仅属于旧基线，不能计入本轮。旧交付列出的 8 个场景排除项、8 个静态候选以及 R1-R10 类 open 项均保留，不在本阶段升级为 PASS。

当前补入 `ut_project` 的 `coverage.py`、`conftest.py`、`env/*` 与全部旧测试源码的 SHA-256 与 `baseline.json.prior_files` 所列旧实现一致；`pytest.ini` 已缩为当前 6 行版本，其余历史设计/验证规格未复制为当前规格。旧实现只作为待适配和复验资产，不构成本轮构建、功能或覆盖证据；旧 2.7.2 的 `ut_check`、`toffee_ut_sim_args` 依赖及当前 2.3.5 的 fixture/Scoreboard 适配仍须在后续实现阶段验证。

为保留节点谱系，本次把旧 `FG-*`、`FC-*`、`CK-*` 稳定 ID 原样映射到当前设计合同，并在下表逐项用当前 RTL 重新核对。由于旧 RTL 字节未提供，生成器、提交和三个 RTL 指纹又均已变化，不能证明字节级或行为等价；本轮只能确认旧候选谓词仍能从当前 RTL 静态重推，全部要求继续为 `inferred` 或 `open`，旧节点结论不沿用。

### 功能规格复核记录

- 核对范围：当前 `inputs/rtl/MemUnit.sv`、`FastArbiter_119.sv`、`FastArbiter_121.sv` 的端口与读写路径，以及本规格的 9 个行为族、26 条 `FC-*` 要求、26 个 `CK-*` 检查点及其引用关系。`results/input_inventory.json` 的 `documents` 为空，没有可做逐物理行映射的原始独立文档，因此不补造 `line_map`。
- 一致性结论：26 条要求均由且仅由一个行为族归属，并各有一个检查点；检查点与要求表达的触发条件、观察字段、时序及禁止副作用一致。重点复核了 s6/s4 最低空槽与强制字段、`0x1D` 与其他 opcode 的释放路径、txreq/txdat 仲裁与握手副作用、`respInfo` 阻塞、三类响应匹配及最低槽优先级、旁路冲突键与 s4 优先级、异步复位及复位期组合输出。
- 实际修正：本轮语义复核未发现需要改变要求含义或节点映射的错链或遗漏，未改写既有 `FG-*`/`FC-*`/`CK-*` 映射。23 条要求保持 `inferred`，3 条 open 要求（`FC-TXREQ-STABLE`、`FC-RESET-INFLIGHT`、`FC-LEGAL-DOMAIN`）保持 `open` 和原有 `next_action`；没有任何要求被升级为 `confirmed`。
- 待确认项：ready/valid 在停顿期间的保持规则、在途复位取消与生效沿、alloc/urgentRead/响应接口与 CHI opcode 的合法输入域，以及 OBS-01..09 所列观察精度缺口，均需 MainPipe、NoC/Home 或 CHI 接口负责人提供启动前独立资料后重启确认。本记录只说明规格结构与静态语义已核对，不表示已构建、已运行或硬件通过。

## DUT 责任边界

以下边界从当前 RTL 和端口调用关系推导，均属 `inferred`，不是独立确认的硬件合同。

| 责任域 | 本层 `MemUnit` 候选责任 | 上游、下游或出域 |
| --- | --- | --- |
| 准入与存储 | 接收 `alloc_s4`/`alloc_s6` 任务，在固定 16 槽中保存任务、两拍数据和每槽状态；当前实现按最低编号空槽选择 | MainPipe 负责生成合法任务并处理无 ready/ack 的准入结果；上层是否允许满载/旁路静默丢弃须由接口合同确认 |
| 每槽状态与完成 | 维护 `s_issueReq`、`s_issueDat`、`w_datRsp`、`w_dbid`、`w_comp`，并在握手/响应条件下推进或释放槽位 | NoC/Home 负责返回合法且身份唯一的响应；上层负责事务生命周期与资源语义 |
| 请求输出 | 在缓冲候选与 `urgentRead` 之间形成 `io_txreq_*`，包括轮询仲裁、紧急读直通、`respInfo` 阻塞和字段组装 | NoC 通过 `io_txreq_ready` 接受；稳定性和重试合同未由本轮资料提供 |
| 数据输出 | 从符合候选条件的槽进行 16 路仲裁，输出任务元数据与两拍 256 位数据到 `io_txdat_*` | NoC 通过 `io_txdat_ready` 接受；重传与完成语义待独立合同确认 |
| 响应处理 | 按槽中 `reqID` 匹配 `snRxrsp`、`rnRxdat`、`rnRxrsp`，更新状态、写数据拍或释放槽；未匹配输入在当前实现中不产生可观察更新 | CHI 编码、响应错误位、重复 ID 与同拍多响应合法性属于外部前提 |
| 旁路数据 | 对同 `{tag,set}` 的已缓冲 `0x1D` 项或同拍 `s6` 项形成一拍 `bypassData_0/1` 数据旁路，并在当前实现中抑制对应分配或请求 | MainPipe 消费旁路数据并完成归并；冲突粒度与 `dataID`/opcode 语义待确认 |
| 状态观察 | 持续导出 16 组 `memInfo`，反映 `valid/set/tag/opcode/reqID/w_datRsp` | 端口不包含全部内部状态；缺失字段的消费者义务不可由现状反推缩小 |
| 复位 | 当前 RTL 用高有效异步复位清空缓冲、旁路寄存器及两个仲裁器状态 | 在途事务取消、复位生效沿和复位期间组合输出行为没有独立合同 |
| 系统集成 | 不属于本单元验收：完整 LLC 数据阵列/标签阵列、CHI 全协议、上游 MainPipe 仲裁、NoC 重试与缓存一致性闭环 | 需由对应上层模块或系统级验证承接 |

## 参数与接口摘要

| 接口组 | 方向与握手 | 当前位宽/主要字段 |
| --- | --- | --- |
| `clock`、`reset` | 输入 | 各 1 位；上升沿时钟，当前 RTL 为高有效异步复位 |
| `io_fromMainPipe_alloc_s4_*` | 输入，无 ready/ack | `valid`；4 个状态输入；任务字段含 `set[12:0]`、`bank[1:0]`、`tag[26:0]`、`off[5:0]`、`reqID[11:0]`、`txnID[11:0]`、`chiOpcode[6:0]` 等 |
| `io_fromMainPipe_alloc_s6_*` | 输入，无 ready/ack | `valid`；完整任务字段，另含 `size[2:0]`、`order[1:0]`、属性位，以及两拍 `data[255:0]` |
| `io_urgentRead_*` | `ready` 输出，`valid/bits` 输入 | `set`、`bank`、`tag`、`tgtID`、`srcID`、`txnID`、`pCrdType` |
| `io_snRxrsp_*` | 输入，无 ready | `txnID[11:0]`、`dbID[11:0]`、`opcode[6:0]` |
| `io_rnRxdat_*` | 输入，无 ready | `txnID[11:0]`、`resp[2:0]`、`dataID[1:0]`、`data[255:0]` |
| `io_rnRxrsp_*` | 输入，无 ready | `txnID[11:0]` |
| `io_txreq_*` | `valid` 输出、`ready` 输入 | 地址、大小、节点/事务 ID、opcode、信用类型和属性位 |
| `io_txdat_*` | `valid` 输出、`ready` 输入 | `tgtID`、`srcID`、`txnID`、`homeNID`、`dbID`、`resp`、`fwdState` 与两拍 256 位数据 |
| `io_bypassData_0_*` | 输出，无 ready | `valid`、`txnID`、`opcode`、256 位数据 |
| `io_bypassData_1_*` | 输出，无 ready | `valid`、`txnID`、`opcode`、`dataID[1:0]`、256 位数据 |
| `io_memInfo_0..15_*` | 输出 | 每槽 `valid`、`set`、`tag`、`opcode`、`reqID`、`w_datRsp` |
| `io_respInfo_0..15_*` | 输入 | 每项 `valid`、`opcode`、`reqID`、`w_snpRsp`、`w_compdata` |

端口声明位于 `inputs/rtl/MemUnit.sv:46-345`。数据单位为两拍各 256 位，`rnRxdat.dataID[1]` 选择拍；`bufID[3:0]` 是物理槽索引，不是架构事务身份。当前端口中 `io_txreq_*` 只导出任务字段子集，`off`、`refillTask`、`bufID`、`replSnp`、`snpVec_0`、`dbID`、`fwdNID`、`fwdTxnID`、`resp`、`fwdState`、`retToSrc`、`doNotGoToSD` 在 `FastArbiter_119` 输出端存在但在 `MemUnit.sv:7150-7168` 悬空；`memInfo` 只导出 `valid/set/tag/opcode/reqID/w_datRsp`（`MemUnit.sv:7429-7524`）。`alloc_s4`/`alloc_s6` 与三条响应输入都没有 ready/ack，只有 `urgentRead` 返回 `ready`。

## 时钟、复位、端口与同拍优先级

以下均为读当前 `inputs/rtl/MemUnit.sv` 与两个 `FastArbiter` 得到的 `inferred` 候选，不是独立接口合同。

- **时钟与复位**：主状态逻辑使用 `always @(posedge clock or posedge reset)`（`MemUnit.sv:2260`）；`reset` 为高有效异步复位，清空 16 槽的 `valid`、全部任务字段、五个状态位、两拍数据、`beatValids`、`fakeRsp_*` 与 `bypassData_*_valid_REG`（`MemUnit.sv:2261-2927`）。两个仲裁器同沿清空 `pendingMask`/`rrGrantMask`（`FastArbiter_119.sv:876-899`、`FastArbiter_121.sv:519-542`）。异步复位优先于所有分配、响应和握手副作用；其余同拍优先级仅在 `reset=0` 的上升沿生效。
- **复位期间组合输出**：`memInfo.valid`、`io_txdat_valid` 与 `io_bypassData_*_valid` 来自已清空寄存器；`io_txreq_valid` 含 `io_urgentRead_valid & ~bypass_ur` 直通项（`MemUnit.sv:1252-1308, 7388`），`io_urgentRead_ready = io_txreq_ready & ~bypass_ur | bypass_ur & ~bypass_s4`（`MemUnit.sv:7387`）。因此复位期间若上游仍拉高 `urgentRead_valid`，组合 txreq/ready 仍可有效；复位期间输入是否必须静默保持 `open`。
- **分配与空槽**：`idOH_s6_enc` 取当前最低编号空槽，`canAlloc_s6 = alloc_s6_valid & |~buffer_valid`；`freeVec_s4` 从当前空槽中排除同拍被 s6 选择的槽，`canAlloc_s4 = alloc_s4_valid & |freeVec_s4 & ~bypass_s4`（`MemUnit.sv:1463-1595`）。空槽只看当前 `buffer_valid`，同拍释放的槽下一拍才可分配。
- **同拍 s6/s4**：两者均有效且至少两空槽时，s6 占最低空槽、s4 占排除 s6 后的最低空槽；仅一空槽时 s6 占用而 s4 不分配；`bypass_s4=1` 时 s4 不分配。当前 s4 写路径强制 `size=3'h6`、`order=0`、`expCompAck=0`、`allowRetry=1`、`memAttr_*=0`、`snpAttr=0`，`s_issueReq=0`，其余四状态取输入，`beatValids=0` 且不清残留数据（`MemUnit.sv:2934-3055`）。
- **状态位与释放**：txreq 真实握手 `io_txreq_ready & io_txreq_valid_0 & (~io_urgentRead_valid | bypass_ur)` 选中 `opcode==0x1D` 槽时置 `s_issueReq`；非 `0x1D` 槽在同一握手后下一拍释放（`MemUnit.sv:1772-1807, 2929-2933, 3023-3024`）。txdat 握手置 `s_issueDat`（`MemUnit.sv:2259, 3025-3029`）。`0x1D` 槽在五条件 `s_issueReq & s_issueDat & w_dbid & w_comp & w_datRsp` 齐全、匹配 `rnRxrsp`、或匹配 `rnRxdat` 且 `resp[2]==0` 时释放（`MemUnit.sv:1856-1918, 2051-2144, 2929-2933`）。
- **响应匹配与优先级**：`snRxrsp` 只匹配 `valid & s_issueReq & task_reqID==txnID` 的最低编号槽；`rnRxdat`/`rnRxrsp` 只匹配 `valid & ~w_datRsp & opcode==0x1D & task_reqID==txnID` 的最低编号槽（`MemUnit.sv:1856-1918, 2051-2256`）。`snRxrsp` 的 `0x05` 置 `w_dbid/w_comp` 并把 `task_txnID` 更新为 `dbID`，`0x06` 置 `w_dbid` 并更新 `task_txnID`，`0x04` 只置 `w_comp`，其他 opcode 不改这三项（`MemUnit.sv:2220-2258, 2984-3043`）。`rnRxdat resp[2]==1` 按 `dataID[1]` 写拍并累计 `beatValids`，双拍齐全后置 `w_datRsp=1`（`MemUnit.sv:2031-2050, 3030-3055`）。`rnRxrsp` 与 `rnRxdat` 同拍命中同槽时 `valid` 仍被清除；`snRxrsp` 同拍只叠加字段更新，不阻止释放。
- **txreq 仲裁与 urgentRead**：候选为 `valid & w_datRsp & ~s_issueReq`，由 `FastArbiter_119` 轮询选择，`io_out_ready` 恒接 `1'h1`（`MemUnit.sv:6630-7178`）；因此 `io_txreq_ready=0` 或 `respInfo` 阻塞时仲裁器仍会在每个候选周期推进。`urgentRead_valid & ~bypass_ur` 直接覆盖 `io_txreq_valid/bits`，固定 `size=3'h6`、`chiOpcode=7'h04`、`allowRetry=1`，其余 CHI 属性为 0，并且不产生槽的 `s_issueReq`/释放副作用（`MemUnit.sv:1309, 1772-1773, 7387-7418`）。`urgentRead_ready` 不依赖 `urgentRead_valid`。
- **respInfo 阻塞**：仅当仲裁选中槽 `opcode==0x1D` 且任一项满足 `valid & ~w_compdata & w_snpRsp & (opcode==0x07|0x26) & reqID==选中槽 reqID` 时组合压住非 urgentRead 的 `io_txreq_valid`；不阻塞 urgentRead 直通（`MemUnit.sv:1251-1308`）。
- **txdat 仲裁与握手**：候选为 `valid & w_datRsp & opcode==0x1D & s_issueReq & w_dbid & ~s_issueDat`，由 `FastArbiter_121` 轮询；`io_out_ready` 直连 `io_txdat_ready`，只有真实握手才推进仲裁并置 `s_issueDat=1`（`MemUnit.sv:7179-7385, 2259, 3025-3029`）。
- **旁路与优先级**：`bypass_ur` 只检查 `urgentRead_valid` 与同 `{tag,set}` 的当前有效 `0x1D` 槽，或同拍有效 `alloc_s6` 的 `0x1D` 项；`bypass_s4` 还要求 `s4.chiOpcode==0x04`，并同样检查当前缓冲或同拍 s6 项（`MemUnit.sv:1025-1219`）。冲突键仅为 40 位 `{tag,set}`；多槽冲突取最低编号槽，无槽冲突而仅 s6 冲突时取 s6 两拍数据（`MemUnit.sv:1326-1461`）。`bypass_s4` 优先于 `bypass_ur`；冲突条件在当拍寄存，下一拍 `bypassData_0/1_valid` 同时有效一拍，`opcode=7'h04`、`bypassData_1.dataID=2'h2`（`MemUnit.sv:1394-1395, 4961-4972`）。

## 行为族候选、合法前提与责任边界

以下行为族按当前 RTL 读写路径和旧节点映射建立，不把已有测试标题当作需求来源；由于缺少独立接口/CHI 合同，所有条目均为 `inferred` 或 `open`。

| 行为族 | 候选行为与合法前提 | 真实可观察量与时序 | 本层责任 / 出域 | 来源与状态 |
| --- | --- | --- | --- | --- |
| `FG-ALLOC` | 复位释放后，合法 `s4`/`s6` alloc 在上升沿写入最低编号空槽；同拍双分配、满载/bypass 不分配；合法域和满载行为待确认 | 下一拍 16 组 `memInfo`；后续 `txreq`/`txdat` 字段与数据 | MemUnit 保存任务/状态/数据；MainPipe 保证生产可达与无 ready/ack 下的重试语义 | 当前 RTL 推断；合法域 `open` |
| `FG-STATE` | 每槽五个状态位在分配、真实握手、响应与释放中转移；`0x1D` 与其余 opcode 生命周期不同 | `memInfo.valid/w_datRsp`、txreq/txdat 候选资格、释放时机；状态位多为间接观察 | MemUnit 维护状态和释放；NoC/Home 提供合法响应，MainPipe 承担事务回收 | 当前 RTL 推断；opcode 语义 `open` |
| `FG-TXREQ` | 对 `valid & w_datRsp & ~s_issueReq` 槽轮询仲裁；urgentRead 直通；respInfo 组合阻塞 | 上升沿前组合观察 `txreq.valid/bits`；握手副作用在下一拍槽状态/释放可见 | MemUnit 仲裁/组装/阻塞；NoC 通过 `txreq_ready` 接收，MainPipe 提供 urgentRead/respInfo | 当前 RTL 推断；`ready=0` 稳定性 `open` |
| `FG-TXDAT` | 对满足 `0x1D`、`s_issueReq`、`w_dbid`、`~s_issueDat` 的槽轮询发两拍数据 | `txdat.valid/bits` 与两拍 256 位数据；握手下一拍候选消失 | MemUnit 选择和输出；NoC 接收并回送响应 | 当前 RTL 推断；单次发送合同待确认 |
| `FG-RESP` | 三条响应通道按最低编号匹配槽，更新状态/写拍/释放；未匹配无副作用 | `memInfo`、后续 txdat 数据与释放；无响应 ready | MemUnit 匹配；NoC/Home 保证身份唯一、编码合法和响应时序 | 当前 RTL 推断；同拍响应合法域 `open` |
| `FG-BYPASS` | urgentRead 或 s4 `0x04` 与同 `{tag,set}` 的 0x1D 槽/同拍 s6 项冲突时，下一拍输出两拍数据并抑制对应分配/请求 | 下一拍 `bypassData_0/1`；冲突拍/后拍 `memInfo` 与 `txreq`；`urgentRead_ready` | MemUnit 检测/取数/输出；MainPipe 消费旁路并完成归并 | 当前 RTL 推断；冲突粒度和 dataID 合同 `open` |
| `FG-MEMINFO` | 16 组 `memInfo` 持续组合映射每槽六个字段 | 每拍 16 槽 `valid/set/tag/opcode/reqID/w_datRsp` | MemUnit 只读输出；MainPipe 消费 | 当前 RTL 推断；消费者精度 `open` |
| `FG-RESET` | 高有效异步复位清零缓冲、旁路寄存器与两个仲裁器；在途取消未定义 | 复位期/释放后所有输出，含 `txreq`/`urgentRead_ready` 组合路径 | MemUnit 清空本层状态；上层负责复位时机和在途事务 | 清零推断；复位期输入与在途取消 `open` |
| `FG-CONTRACT` | alloc/urgentRead/响应/CHI 编码/握手稳定性的合法前提 | 不适用，属于激励前合同 | MainPipe、NoC/Home、CHI 接口负责人提供独立合同 | `open`，无 confirmed 来源 |

### 合法输入域与生产可达性

- `alloc_s4`/`alloc_s6` 和三条响应通道无 ready/ack；满载、同拍只剩一槽或 `bypass_s4` 时，当前实现静默不分配。上游是保证不发送、保持重发还是接受丢弃，缺少独立资料。
- `urgentRead_ready` 是组合公式且不依赖 `urgentRead_valid`；`bypass_ur=1` 时它表示旁路受理，不表示 `txreq` 握手。上游如何撤销/重发及何时保持 `urgentRead_valid` 未确认。
- 固定编码 `0x1D`、s4 `0x04`/`size=6`、urgentRead `0x04`、`respInfo` 阻塞 `0x07/0x26`、`snRxrsp` 分支 `0x04/0x05/0x06` 与旁路 `0x04/dataID=2` 均仅来自 RTL 常量；CHI 含义和合法组合必须由独立资料确认。
- `rnRxdat.resp[2]` 被当前实现当作数据有效位，`dataID[1]` 选拍；`respInfo.w_compdata`/`w_snpRsp` 等字段语义也待确认。
- `snRxrsp` 仅命中已有 `s_issueReq=1` 的槽；`rnRxdat`/`rnRxrsp` 仅命中 `opcode==0x1D & ~w_datRsp` 的槽。多个同 `reqID` 槽同时存在时，当前实现只命中最低编号槽，故上游是否保证在途 `reqID` 唯一仍是 `open` 前提。
- s4 若以 `w_datRsp=0` 且非 `0x1D` 写入，当前实现既不会进入 txreq 候选，也不能被 `rnRxdat`/`rnRxrsp` 释放；该组合是否为合法输入必须确认。
- `bypass_s4` 只由 s4 `chiOpcode==0x04` 触发；`bypass_ur` 不检查 urgentRead opcode，只检查有效性和 `{tag,set}` 冲突。冲突键不含 `bank/off/size`，同键不同地址粒度是否生产可达未确认。
- `rnRxrsp` 或 `rnRxdat(resp[2]=0)` 与 `snRxrsp`/另一响应同拍命中同槽时，`valid` 仍清除但其他字段可同拍更新；这些组合是否为合法协议行为没有独立合同。

## 主要风险与未确认事项

| ID | 风险或缺口 | 当前影响 | 关闭条件 |
| --- | --- | --- | --- |
| R-01 | `document_mode=derive`，没有独立接口/CHI 文档 | 所有 expected 只能标记 `inferred/open`，不能形成硬件通过结论 | 提供启动前已存在、内容可核对的本地接口与 CHI 编码资料，重启盘点后复核 |
| R-02 | `0x04`、`0x05`、`0x06`、`0x07`、`0x1D`、`0x26` 等 opcode 含义来自 RTL 常量 | 状态转移、旁路、阻塞和响应映射缺少独立 oracle | 取得 opcode/response 合同并为关键编码建立独立映射表 |
| R-03 | `alloc_s4`/`alloc_s6` 无 ready/ack；满载和 `bypass_s4` 时当前实现不写入新槽 | 上游是允许保持/重发，还是把静默丢弃视为合同，未知 | MainPipe 接口负责人确认准入、满载、重试和拒绝语义 |
| R-04 | 旁路冲突键当前 RTL 为 40 位 `{tag,set}`，不含 `bank/off/size` | 不同地址粒度可能被合并为同一冲突，也可能是既定设计 | 独立接口合同确认冲突粒度与生产可达条件 |
| R-05 | 响应仅按槽中 `reqID` 匹配，输入无 ready，重复/未知 `reqID` 与多响应同拍均无合同 | 乱序、重复响应或并发响应的正确性无法由 RTL 自证 | 定义身份唯一性、响应许可、同拍优先级与未知响应处置 |
| R-06 | `txreq_ready=0` 时仲裁器的保持/轮转合同未独立确认 | 不能仅凭一致波形证明协议稳定或公平 | 取得 CHI/NoC ready-valid 与仲裁公平合同，并保留反例对照 |
| R-07 | `urgentRead` 与旁路/仲裁并发、`io_urgentRead_ready` 组合公式、同拍 `bypass_s4` 优先级均为 RTL 推断 | 难以区分协议许可和实现巧合 | 独立确认 urgent-read 接受条件、旁路优先顺序与取消边界 |
| R-08 | `bypassData_0` 无 `dataID`、`bypassData_1.dataID` 当前固定为 `2'h2`，且无 ready | 消费者如何重组两拍数据未确认 | 取得旁路响应格式及一拍脉冲的消费合同 |
| R-09 | 导出观察面不完整：`txreq` 省略若干内部分量，`memInfo` 省略 `bank/size/txnID/状态位/beatValids`，内部数据也不直接可见 | 端口可观察性不能被误当成完整需求；部分义务只能间接检查 | 优先找合法外部观察路径；仍不足时记录未证明范围和上层承接，不改 RTL |
| R-10 | 当前 RTL 高有效异步复位清空寄存状态，但未独立规定在途取消及复位期间组合路径 | 复位 PASS 不能被扩大解释为完整取消语义 | 明确复位生效沿、在途事务终态、复位期间输出和释放后重用规则 |
| R-11 | 当前三个 RTL 与 `previous_project` 记录的指纹、行数和生成器版本不同；旧交付 99 PASS 仍为 `INCOMPLETE` 且 26 个 FC 均 `UNCERTAIN` | 旧模型、覆盖 bin 和测试节点可能失效或产生伪对应，旧 PASS 不能迁移为新证据 | 逐节点对照当前接口/逻辑后迁移；保留旧失败、反例、排除项与 open；所有当前结论使用新构建和新结果目录 |
| R-12 | 固定 16 槽和 9576 行原生 RTL，需同时达到原始行覆盖下限与 99/99/90 目标 | 仅靠少量冒烟用例无法关闭覆盖或功能义务 | 以当前全量原生产物驱动 CoverageInfo 零点审阅，补合法场景而非删 bin/降阈值 |
| R-13 | 旧验证源码按原字节补入，但原交付依赖的 `ut_check`、`toffee_ut_sim_args` 等 2.7.2 接口在当前 2.3.5 无内置 | 直接运行可能失败，不能把复制完整当作可执行或适配完成 | 在后续实现阶段按实际 2.3.5 API 适配，保留严格 Scoreboard 比较、FAIL 重抛、teardown 与全部原节点，并用新构建复验 |

## 观察精度与未证明义务

按 `observation-precision` 方法逐字段核对内部语义宽度、源码读写者、实际导出端口和消费者需要。由于 `document_mode=derive` 且消费者合同缺失，以下保留项不能因“当前端口没有”就判为不适用，也不能仅凭 RTL 行为判为缺陷。

| id | 字段 / 行为 | 内部语义宽度与源码读写 | 实际导出端口 | 消费者需要 / 判断 | 关闭条件 | 承接与影响 |
| --- | --- | --- | --- | --- | --- | --- |
| `OBS-01` | `off[5:0]`、`refillTask`、`replSnp`、`snpVec_0`、`retToSrc`、`doNotGoToSD` | 写入 `buffer_i_task_*` 并接入 `txreqArb` 输入（`MemUnit.sv:6630-7177`） | `txreqArb` 输出存在但 `MemUnit.sv:7150-7168` 悬空；`memInfo`/`txdat` 均无 | 可能用于请求编码；未证明，不能判为缺陷或 `na` | 取得独立接口合同确认是否必须送达 txreq 消费者 | MainPipe/NoC；当前不能证明这些请求位正确 |
| `OBS-02` | `bufID[3:0]`、`fwdNID[10:0]`、`fwdTxnID[11:0]`、`dbID[11:0]`、`resp[2:0]`、`fwdState[2:0]` | 写入缓冲；`dbID/resp/fwdState` 经 txdat 导出，其余在 `txreqArb` 侧悬空（`MemUnit.sv:151-159, 7150-7168`） | 仅 txdat 导出 `dbID/resp/fwdState`；`bufID/fwdNID/fwdTxnID` 无输出 | 回收定位或转发字段是否应在 txreq/memInfo 出现未确认；未证明 | 确认 `bufID/fwdNID/fwdTxnID` 的消费者合同和合法观察路径 | MainPipe/NoC；txreq 侧字段义务未建立 |
| `OBS-03` | `memInfo` 缺失的 `bank`、`size`、`off`、`txnID`、五状态位与 `beatValids` | 内部寄存器均存在，但 `memInfo` 只映射 `valid/set/tag/opcode/reqID/w_datRsp`（`MemUnit.sv:7429-7524`） | 每槽 6 字段 | MainPipe 做冲突/就绪判断是否需要更多字段未确认；不能把现状当完整观察面 | 确认 MainPipe 使用 `memInfo` 的判断和所需精度；不足时登记导出点或上层承接 | MainPipe；部分状态只能间接验证 |
| `OBS-04` | `s_issueReq`、`s_issueDat`、`w_dbid`、`w_comp` | 每槽 5 个状态位中的 4 个无直接端口，`w_datRsp` 可见 | 无直接端口 | 外部是否要求直接观察未确认；当前未证明 | 用独立模型、txreq/txdat/bypass 候选与释放行为联合交叉核对；若消费者需要直接观察则补导出 | 验证环境/MainPipe；只能由行为后果验证，不能逐拍直比 |
| `OBS-05` | 两拍 `data_0/1` 与 `beatValids[1:0]` | 2×256 位数据、2 位拍有效；`rnRxdat.dataID[1]` 写拍并累计（`MemUnit.sv:2031-2050, 3030-3055`） | 数据经 txdat/bypass 导出；`beatValids` 无端口 | 数据可观察；中间态拍有效集合未证明 | 以两拍数据逐位比较和 `w_datRsp` 间接核对；若需直接检查则导出 `beatValids` | 验证环境；单拍到达中间态仅可间接判断 |
| `OBS-06` | `bypassData_0` 无 `dataID`；`bypassData_1.dataID` 固定 `2'h2` | `fakeRsp_0` 无 dataID，`fakeRsp_1_dataID <= 2'h2`（`MemUnit.sv:4961-4972`） | 仅 `bypassData_1` 导出固定 dataID | 上层如何重组两拍未确认；观察面受限 | 取得旁路格式/拍序合同；若需区分两拍则补导出或明确上层固定约定 | MainPipe；旁路只能按 txnID 与拍序核对 |
| `OBS-07` | `urgentRead_ready` 语义 | 组合公式且不依赖 valid；`bypass_ur` 时表示旁路受理（`MemUnit.sv:7387`） | 有直接输出 | 上游是否据此撤销/重发未确认；未证明 | 确认 ready 与 txreq 握手、旁路交付和重发的关系 | MainPipe；不能由 ready 推断请求或数据已交付 |
| `OBS-08` | `respInfo_0..15` 阻塞作用域 | 仅组合参与 txreq 阻塞，无内部状态写入（`MemUnit.sv:1251-1308`） | 仅经 txreq.valid 间接观察 | 阻塞期间是否必须保持已选请求未确认；未证明 | 确认 respInfo 字段语义和阻塞期间 txreq 稳定性合同 | MainPipe；只能对照 RTL 公式，不能宣称满足独立协议 |
| `OBS-09` | `flush`/取消/在途复位 | 无 flush/cancel 端口，仅 reset 异步清状态 | 无 | 在途取消及终态无独立依据；`open` | 取得复位/取消合同，确认生效沿、终态和上层责任 | MainPipe/接口负责人；不能宣称在途复位或取消通过 |

直接可观察的是 16 组 `memInfo`、`txreq`/`txdat` 的握手和负载、`bypassData_0/1` 与 `urgentRead_ready`；仅能间接观察的是四状态位、`beatValids`、内部两拍数据及 `respInfo` 作用域。OBS-01..09 的承接不等于已验证，后续报告必须保留其影响。

## 覆盖目标与测量约定

| 指标或门禁 | 本轮必须遵守的要求 | 说明 |
| --- | --- | --- |
| 原始/最终行覆盖率 | 严格大于 60% | 以当前基线、当前构建和当前完整运行的原生数据计，不以旧运行补足 |
| 原生行覆盖率 | 不低于 99% | `COVERAGE-POLICY.json` 与 `ucagent-ut.yaml` 的既定目标 |
| 原生分支覆盖率 | 不低于 99% | 不放宽、不缩小范围 |
| 原生 toggle 覆盖率 | 不低于 90% | 逐零点核对 instance/bit 与责任 |
| 功能覆盖 | 每个正权重 cover group/point/cross 默认 100% | 除非验证合同在后续阶段给出独立、可审查的另设目标；不得因未命中而事后删 bin 或扩大豁免 |
| 场景与缺口审查 | 必验场景真实执行并审阅 | 覆盖命中或场景标签不能代替独立 expected、实际比较和完成义务 |

覆盖结论必须绑定本轮受管构建、完整选择、实际种子、签名运行回执与同轮 `CoverageInfo`。局部定向运行不能冒充最终全量；覆盖率不足、缺少独立 oracle 或存在未确认项时保持 `INCOMPLETE`，不能通过降低目标、删分箱、扩大排除范围或读取 DUT 内部生成 expected 来转绿。

## 退出约定与交付类型

### 硬件验收

硬件通过是严格结论，必须同时满足：当前基线可复现构建；本次新结果目录中的完整配置运行；全部必验场景使用合法输入、独立 oracle、真实 DUT 比较和完成义务；没有未处置的 FAIL/ERROR/UNCERTAIN/关键 open 项；原始行覆盖率严格大于 60%，并达到 99/99/90 与功能目标。由于本轮没有独立接口/CHI 依据，`R-01` 至 `R-10` 未关闭前不得宣称硬件通过。

### 报告交付

本轮允许交付“完整复验与披露报告”，但该报告必须明确标为相应状态并如实区分 PASS、FAIL、ERROR、XFAIL、SKIP、UNCERTAIN、未覆盖及未确认范围；它不能表述为硬件验收通过。报告必须列出实际执行的用例及通过/失败数量、未执行项、残余风险、覆盖数据和下一步关闭条件。该报告交付不会解除任何必验缺口，也不会把 `previous_project` 的旧 `INCOMPLETE` 转成当前通过。

### 两种交付共同要求

- 所有构建、冒烟、定向、稳定全量和证据审查均使用本工作区的新输出目录；禁止沿用旧收据、旧包或旧波形判定本基线通过。
- 不修改 `inputs/`、`previous_project/` 或外部仓库；失败、反例和未确认项按原件保留。
- 每个结论绑定精确 run/nodeid、构建身份、RTL 指纹、种子与证据位置；无法从独立输入确认的结论保持 `inferred/open`。
- 最终报告需说明实际测试范围，不得把未执行的阶段、未验证的行为或仅披露的残余写成 PASS。

## 参考模型实现

独立参考模型实现位于根级 `ut_project/model.py`，根 `conftest.py` 的 `model`/`model_checker` fixture、`env/coverage_observer.py` 与模型自检均直接导入该模块，`env/__init__.py` 不再承载或重导出模型实现；模型自检位于 `tests/test_model_selftest.py`，并使用 `selftest`/`modelcheck` 标记。模型核心只导入标准库与 `env.bundle` 的端口 schema，不导入 DUT、不读取 DUT actual，也不解析 RTL 文本；expected 只由输入历史、显式 16 槽账本、固定映射表和逐拍规则生成。`ModelChecker` 先生成 expected，再将 `OutputSnapshot` 交给严格比较器；根 `ut_check` 在 pytest call 阶段调用 Toffee `Scoreboard(cell).check(expected=..., actual=...)`，首次失配记录为 `FAIL` 后原样重抛，不继续改写或吞掉失败。

### Oracle 来源与适用域

| Oracle / 范围 | 当前来源与版本 | 适用配置与粒度 | 依据状态与限制 |
| --- | --- | --- | --- |
| `ORA-ALLOC`、`ORA-STATE`、`ORA-RESP` | 本规格 `FC-ALLOC-*`/`FC-STATE-*`/`FC-RESP-*`；当前 `inputs/rtl/MemUnit.sv` SHA-256 `90a9d9fe...` | `public-9b0eeb0a5` `DefaultConfig`，固定 16 个物理槽；每次 `step` 对应一个 `clock` 上升沿 | `inferred`；没有独立接口/CHI 资料，不把 RTL 行为视为正确性证明 |
| `ORA-ARB`、`ORA-TXDAT` | 本规格 `FC-TXREQ-*`/`FC-TXDAT-*`；当前 `FastArbiter_119.sv`、`FastArbiter_121.sv` | txreq 每拍有候选即推进；txdat 仅在真实 ready 时推进；256 位拍数据 | `inferred`；ready=0 的协议稳定性与公平性仍 open |
| `ORA-BYPASS`、`ORA-MEMINFO`、`ORA-RESET` | 本规格 `FC-BYPASS-*`/`FC-MEMINFO`/`FC-RESET` 与固定编码表 | 40 位 `{tag,set}` 冲突键；16 组六字段 `memInfo`；高有效异步复位 | `inferred`；旁路格式、观察精度和复位期行为仍受限 |
| `ORA-CONTRACT` | `results/input_inventory.json` 的 `documents={}`；无启动前独立接口/CHI 文件 | 合法 alloc/响应域、opcode 语义、同拍多响应与握手续约 | `open/gap`；不能生成 `confirmed` oracle，独立资料到位后必须重审 |

### 模型契约与实现位置

| 项 | 当前实现与审计记录 |
| --- | --- |
| 基线与配置 | 香山公开主线 `public-9b0eeb0a5`，提交 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，`DefaultConfig`；顶层 `MemUnit` 无参数、固定 `buffer_0..buffer_15` 共 16 槽 |
| 输入与身份 | `complete_inputs` 要求完整通道名集合，缺省字段显式补 0，未知字段、布尔值、非整数和越界位宽均在模型边界拒绝。物理槽号 `0..15` 不是架构身份：响应按 `task.reqID == txnID` 匹配，出站 `txnID` 来自任务字段，`sn_rxrsp` 的 `0x05/0x06` 映射到 `dbID`；旁路只使用推断的 40 位 `{tag[26:0], set[12:0]}` |
| 单位与有效 mask | 任务字段按 `TASK_WIDTHS` 单寄存器建模；数据为 `data_0`/`data_1` 两个 256 位拍，`rnRxdat.dataID[1]` 选拍，`beat_valids` 为 2 位且仅在双拍齐全后置 `w_datRsp=1`；`resp[2]` 推断为有效/错误释放位，只有该规则所定义的命中项才写数据或释放 |
| 状态与释放 | `ModelSlot` 显式保存 `valid`、全部任务字段、`s_issue_req`/`s_issue_dat`/`w_dat_rsp`/`w_dbid`/`w_comp`、两拍数据与 `beat_valids`。释放只清 `valid`，其余寄存器保留；`ModelSlot.view()` 与 `MemUnitModel.state_view()` 暴露完整账本用于自检 |
| 输出与逐拍相位 | `outputs(inputs)` 是无副作用的当前寄存器加输入组合视图；`step(inputs)` 消费一个上升沿后返回新状态下的期望快照（16 组 `mem_info`、`txreq`、`txdat`、`bypass_data_0/1`、`urgent_read_ready`）；`ModelChecker.check_snapshot(advance=True/False)` 区分边沿后与 drive-window 比较 |
| 仲裁与旁路状态 | `RoundRobinArbiter` 独立保存 pending 与 last-chosen；txreq 在每拍存在候选时推进，txdat 仅在 `txdat_ready` 时推进；`BypassRegister` 保存两拍数据、请求身份、固定 `opcode=0x04` 与 `dataID=2`，无新冲突时仅清 valid |
| 严格比较与隔离 | `compare_outputs` 递归比较映射、序列、身份、全字段和有效位，并拒绝缺失/多余字段；`ModelChecker` 不捕获比较异常。根 `model` fixture 用 `ModelScope` 为每例建立新账本，并在正常/异常退出时 `reset()`；`model_checker` fixture 绑定 `ut_check` |
| 未确认边界 | `FC-TXREQ-STABLE`、`FC-RESET-INFLIGHT`、`FC-LEGAL-DOMAIN` 以及旁路 `dataID`/opcode、OBS-01..09 均保持 `open`。模型仅给出推断 characterization；即使与 DUT 匹配，也不升级为 confirmed，不代表硬件验收通过 |

### 正负对照与非 DUT 证据

- `test_s6_allocation_known_answer_and_txreq_candidate`、`test_s4_allocation_forced_fields_and_state_known_answer`、`test_simultaneous_allocation_holes_full_buffer_and_release_order` 用人工固定答案区分最高空槽、错误强制字段、同拍复用释放槽和覆盖已有槽等错误算法。
- `test_txreq_round_robin_rotation_and_blocking_controls`、`test_round_robin_arbiter_known_samples_and_stale_pending` 区分固定最低优先级、无效 pending 残留和错误阻塞条件；`test_sn_rxrsp_opcode_mapping_and_completion_known_answers`、`test_rn_rxdat_beat_mapping_error_release_and_rn_rxrsp` 区分错误 opcode 映射、按到达序写拍、错误响应写入数据与非 `0x1D` 误释放。
- `test_bypass_lowest_conflict_sources_priority_and_controls` 区分 bank 参与键、最高冲突槽、同拍 s6 必须先分配、s4 让位 urgentRead 与错误 `dataID`；`test_reset_clears_slots_bypass_and_arbiters` 区分同步复位、漏清旁路与漏清仲裁状态。
- `test_model_checker_and_diff_controls`、`test_model_checker_uses_framework_ut_check`、`test_model_checker_fixture_known_answer_and_single_error` 对单字段 `w_datRsp`、`txreq.size`、旁路 valid 与 `urgent_read_ready` 构造合法正对照和单规则负对照，并要求 `ScoreboardMismatch` 在首个偏差保留 `FAIL` 后重抛；`test_model_fixture_isolates_state_between_cases` 与 `test_model_scope_cleanup_normal_and_error_exit` 验证状态无跨例泄漏。
- 上述节点均为 `selftest`/`modelcheck`，不贡献真实 DUT 功能覆盖，也不能替代后续真实 DUT 比较、完成义务、原生覆盖和最终交付审查。

## 结构化合同状态

本阶段已按当前 RTL 与旧节点谱系补全 9 个行为族、26 条候选要求与 26 个检查点；所有独立依据不足的项保持 `inferred` 或 `open`。结构化条目只定义后续实现和检查方案，不表示已构建、已运行或已通过。

```yaml
kind: design
dut: mem_unit
behavior_groups:
- id: FG-ALLOC
  behavior: s4/s6 任务在固定 16 槽中按最低编号空槽分配；同拍双分配互不覆盖，满载或 bypass_s4 时不分配
  source: inputs/rtl/MemUnit.sv
  responsibility: 本层 MemUnit 写入任务字段、状态与数据；MainPipe 保证 alloc 生产可达，满载与无 ready 时的重试/丢弃合同待确认
  requirements:
  - FC-ALLOC-S6
  - FC-ALLOC-S4
  - FC-ALLOC-FULL
  - FC-ALLOC-SIMUL
- id: FG-STATE
  behavior: 每槽 s_issueReq/s_issueDat/w_datRsp/w_dbid/w_comp 在分配、真实握手、响应和释放中转移；0x1D 与其余 opcode 生命周期不同
  source: inputs/rtl/MemUnit.sv
  responsibility: 本层维护槽状态与释放；NoC/Home 保证合法响应和身份，MainPipe 承担上层事务回收
  requirements:
  - FC-STATE-ISSUEREQ
  - FC-STATE-ISSUEDAT
  - FC-STATE-WDATRSP
  - FC-STATE-WDBID
  - FC-STATE-WCOMP
  - FC-STATE-FREE-0X1D
  - FC-STATE-FREE-OTHER
- id: FG-TXREQ
  behavior: 16 路 txreq 轮询仲裁、urgentRead 直通覆盖、respInfo 组合阻塞与请求负载组装
  source: inputs/rtl/MemUnit.sv
  responsibility: 本层仲裁并输出请求；NoC 以 txreq_ready 接收，MainPipe 提供 urgentRead 与 respInfo；ready=0 的协议稳定性待确认
  requirements:
  - FC-TXREQ-ARB
  - FC-TXREQ-URGENT
  - FC-TXREQ-BLOCK
  - FC-TXREQ-STABLE
- id: FG-TXDAT
  behavior: 16 路 txdat 轮询仲裁与两拍 256 位数据负载输出，仅在真实握手后推进单次发送
  source: inputs/rtl/MemUnit.sv
  responsibility: 本层选择候选并输出数据；NoC 接收并回送响应；重传与单次发送合同待确认
  requirements:
  - FC-TXDAT-ARB
  - FC-TXDAT-HS
- id: FG-RESP
  behavior: snRxrsp/rnRxdat/rnRxrsp 按 task_reqID 和槽状态匹配最低编号槽，更新状态、写拍或释放；未匹配无副作用
  source: inputs/rtl/MemUnit.sv
  responsibility: 本层匹配响应并更新槽；NoC/Home 保证编码、身份唯一性和同拍合法性，respInfo 另参与 txreq 阻塞
  requirements:
  - FC-RESP-SN
  - FC-RESP-RNXDAT
  - FC-RESP-RNXRSP
- id: FG-BYPASS
  behavior: urgentRead 或 s4 opcode 0x04 与同 {tag,set} 的已缓冲 0x1D 槽或同拍 s6 0x1D 项冲突时，下一拍输出两拍数据并抑制对应分配/请求
  source: inputs/rtl/MemUnit.sv
  responsibility: 本层检测冲突、取最低编号槽或 s6 数据并输出；MainPipe 消费旁路并处理归并
  requirements:
  - FC-BYPASS-UR
  - FC-BYPASS-S4
- id: FG-MEMINFO
  behavior: 16 组 memInfo 持续组合反映每槽 valid/set/tag/opcode/reqID/w_datRsp
  source: inputs/rtl/MemUnit.sv
  responsibility: 本层只读输出缓冲状态；MainPipe 按合同消费，缺失字段是否必需待确认
  requirements:
  - FC-MEMINFO
- id: FG-RESET
  behavior: 高有效异步复位清零缓冲、旁路寄存器与两个仲裁器状态；在途取消语义未定
  source: inputs/rtl/MemUnit.sv
  responsibility: 本层清空内部状态；上层负责复位时机与在途事务；复位期间 urgentRead 组合路径和在途取消待确认
  requirements:
  - FC-RESET
  - FC-RESET-INFLIGHT
- id: FG-CONTRACT
  behavior: alloc/urgentRead/响应接口、CHI opcode、握手稳定性与身份唯一性等外部合法输入域
  source: pending-owner-confirmation
  responsibility: 由 MainPipe、NoC/Home 与 CHI 接口负责人提供独立合同；本层不能从 RTL 自证
  requirements:
  - FC-LEGAL-DOMAIN
requirements:
- id: FC-ALLOC-S6
  statement: io_fromMainPipe_alloc_s6_valid 且至少一个空槽时，在最低编号空槽写入 s6 任务全部字段与两拍数据，beatValids<=2'b11、state_w_datRsp<=1、s_issueReq/s_issueDat/w_dbid/w_comp<=0
  precondition: reset 已释放；s6 字段与编码合法（合法域待独立资料确认）
  observation: 下一拍 memInfo 对应槽 valid/set/tag/opcode/reqID/w_datRsp，以及后续 txreq/txdat 负载
  timing: 分配在 alloc_s6_valid 采样时钟上升沿生效，下一拍可观察
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 取得独立 XiangShan LLC MemUnit 接口合同确认 s6 字段含义与分配语义
- id: FC-ALLOC-S4
  statement: io_fromMainPipe_alloc_s4_valid、存在未被同拍 s6 占用的空槽且非 bypass_s4 时，在最低编号空槽写入 s4 任务字段；强制 size=3'h6、order=0、expCompAck=0、allowRetry=1、memAttr_*=0、snpAttr=0；s_issueReq<=0，s_issueDat/w_datRsp/w_dbid/w_comp
    取输入；beatValids<=0 且不清数据
  precondition: reset 已释放；s4 字段与编码合法；无 bypass_s4
  observation: memInfo 槽状态与字段，后续 txreq/txdat 的强制字段值，以及 s4 重用槽时残留数据是否可观察
  timing: alloc_s4_valid 采样沿生效，下一拍可观察
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 取得接口合同确认 s4 默认字段、状态传入与不清数据的语义
- id: FC-ALLOC-FULL
  statement: 16 槽全满时 s6 不分配；freeVec_s4 为空（含 s6 同拍占槽）或 bypass_s4 时 s4 不分配；空槽判定只读当前 buffer_valid，同拍释放的槽下一拍才可分配；不覆盖已有槽
  precondition: reset 已释放；存在满载、仅一空槽、同拍释放或 bypass 条件
  observation: memInfo 各槽保持原值，无新事务进入
  timing: 在 alloc valid 当拍判定，无下一拍新槽
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认上游在无空闲时是否允许多拍保持 alloc valid、重发或接受静默丢弃
- id: FC-ALLOC-SIMUL
  statement: s6 与 s4 同拍均有效且至少两空槽时，s6 取最低空槽，s4 取排除 s6 槽后的最低空槽，互不覆盖；仅一空槽时 s6 占用而 s4 不分配
  precondition: reset 已释放；不触发 s4 bypass
  observation: 两个槽同时有效，字段分别对应 s6 与 s4 输入；一空槽对照中仅 s6 落位
  timing: 同一时钟上升沿两条分配生效
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 取得合同确认双分配在生产中的可达性与优先级
- id: FC-STATE-ISSUEREQ
  statement: 仅当真正的 txreq 仲裁握手 io_txreq_ready & io_txreq_valid & (~io_urgentRead_valid | bypass_ur) 选中该槽且该槽 chiOpcode==7'h1D
    时置 s_issueReq=1；urgentRead 占用 txreq 时不产生该副作用；重新分配清 0；其余保持
  precondition: 槽有效且被仲裁选中；握手成立
  observation: 该槽在后续周期仍参与 txdat 候选（memInfo 不直接给出 s_issueReq，通过行为推断）
  timing: 握手采样上升沿更新，下一拍生效
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认 s_issueReq 语义与 opcode 0x1D 的定义
- id: FC-STATE-ISSUEDAT
  statement: txdat 真实握手选中该槽时置 s_issueDat=1；s6 分配清 0；s4 分配取输入 state_s_issueDat；其余保持
  precondition: 槽有效且被 txdat 仲裁选中；io_txdat_ready=1
  observation: s_issueDat=1 后该槽不再出现在 txdat 候选；释放条件结合其他状态位
  timing: 握手采样上升沿更新
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认 s_issueDat 与 txdat 单次发送语义
- id: FC-STATE-WDATRSP
  statement: s6 分配置 w_datRsp=1；s4 分配取输入 state_w_datRsp；匹配 rnRxdat 且 resp[2]=1 时按 dataID[1] 累计 beatValids，双拍齐全后置 w_datRsp=1；其余保持
  precondition: 槽有效；rnRxdat 匹配条件满足
  observation: memInfo_i.w_datRsp、后续 txdat 两拍数据与 txreq/txdat 候选资格
  timing: 分配或 rnRxdat 采样沿更新
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认 rnRxdat resp[2] 与 beatValids 语义
- id: FC-STATE-WDBID
  statement: 匹配 snRxrsp 且 opcode==7'h05 或 7'h06 时置 w_dbid=1；s4 分配取输入 state_w_dbid；s6 分配清 0；其余保持
  precondition: 槽有效且 s_issueReq=1、task_reqID 等于 snRxrsp txnID
  observation: txdat 候选资格（需 w_dbid=1）与最终释放
  timing: snRxrsp 采样沿更新
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认 snRxrsp opcode 0x05/0x06 语义与 DBID 用法
- id: FC-STATE-WCOMP
  statement: 匹配 snRxrsp 且 opcode==7'h05 或 7'h04 时置 w_comp=1；s4 分配取输入 state_w_comp；s6 分配清 0；其余保持
  precondition: 槽有效且 s_issueReq=1、task_reqID 等于 snRxrsp txnID
  observation: 0x1D 槽释放条件中的 w_comp 项
  timing: snRxrsp 采样沿更新
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认 snRxrsp opcode 0x04/0x05 语义
- id: FC-STATE-FREE-0X1D
  statement: opcode==7'h1D 的槽在 (valid & s_issueReq & s_issueDat & w_dbid & w_comp & w_datRsp) 成立，或匹配 rnRxrsp，或匹配 rnRxdat 且
    resp[2]==0 时，下一拍 valid 清 0；同拍不被分配；rnRxrsp 与 rnRxdat(resp[2]=1) 同拍命中同槽时仍由 rnRxrsp 释放
  precondition: 槽有效；上述任一完成/错误条件出现
  observation: 下一拍 memInfo 槽 valid=0；之后不再参与任何仲裁
  timing: 响应/条件采样上升沿后一拍生效
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认错误响应 resp[2]==0、rnRxrsp 与同拍响应竞态语义
- id: FC-STATE-FREE-OTHER
  statement: opcode!=7'h1D 的槽在真正的 txreq 仲裁握手选中它的当拍后下一拍 valid 清 0；urgentRead 占用 txreq 时不释放槽；不设置 s_issueReq
  precondition: 槽有效且被 txreq 握手选中
  observation: 下一拍 memInfo 槽 valid=0，不设置 s_issueReq（无后续 txdat）
  timing: txreq 握手采样上升沿后一拍生效
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认非 0x1D 请求发出即完成的语义
- id: FC-TXREQ-ARB
  statement: txreq 候选为 valid & w_datRsp & ~s_issueReq 的槽；由 FastArbiter_119 轮询选择，输出被选槽任务字段；仲裁器 io_out_ready 恒为 1
  precondition: 至少一个候选槽；无 urgentRead 覆盖；无 respInfo 阻塞
  observation: io_txreq_valid 与 bits 字段逐项等于被选槽；ready=0 时仍记录仲裁推进
  timing: 组合输出，每拍可随仲裁结果变化
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认轮询公平性、候选条件与 ready=0 时的推进合同
- id: FC-TXREQ-URGENT
  statement: urgentRead_valid & ~bypass_ur 时 txreq 由 urgentRead 直接驱动（chiOpcode=7'h04、size=3'h6、allowRetry=1，其余 CHI 属性为 0）并优先于仲裁结果；urgentRead_ready
    = io_txreq_ready & ~bypass_ur | bypass_ur & ~bypass_s4；ready 不依赖 urgentRead_valid
  precondition: urgentRead_valid 有效；reset 已释放
  observation: io_txreq_valid/bits、io_urgentRead_ready，以及 urgentRead 占用时缓冲槽无副作用
  timing: 组合抢占；ready 与 txreq_ready/bypass 同拍
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认 urgentRead 协议定位、ready 语义与旁路优先规则
- id: FC-TXREQ-BLOCK
  statement: 仲裁选中槽 opcode==7'h1D 且存在 respInfo 项满足 valid & ~w_compdata & w_snpRsp & (opcode==7'h07|7'h26) & reqID==被选槽 reqID
    时，压住 io_txreq_valid；urgentRead 不受影响；因 txreqArb.io_out_ready 恒为 1，阻塞期间仲裁器仍每拍推进
  precondition: 仲裁输出有效且 opcode==0x1D；respInfo 命中
  observation: 命中期间 io_txreq_valid=0；非 urgentRead 不被送出
  timing: 组合阻塞，当拍即生效
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认 respInfo 阻塞协议与 opcode 0x07/0x26 含义
- id: FC-TXREQ-STABLE
  statement: io_txreq_ready=0 时 txreq 负载是否必须保持稳定尚未确定；当前 RTL 因仲裁器 io_out_ready 恒 1 会在停顿期间轮转并可能改变负载或撤销 valid
  precondition: io_txreq_valid=1 且 io_txreq_ready=0 连续多拍
  observation: 停顿期间 io_txreq_valid 与 bits 是否保持
  timing: 背压周期内逐拍观察
  source: inputs/rtl/FastArbiter_119.sv
  basis: open
  next_action: 向 LLC 接口负责人确认 ready/valid 保持要求，再据此判定当前行为是缺陷还是合法实现
- id: FC-TXDAT-ARB
  statement: txdat 候选为 valid & w_datRsp & opcode==7'h1D & s_issueReq & w_dbid & ~s_issueDat 的槽；由 FastArbiter_121 轮询选择，输出被选槽
    task 字段与两拍数据；io_out_ready 接 io_txdat_ready
  precondition: 至少一个候选槽；reset 已释放
  observation: io_txdat_valid 与 bits 负载逐项等于被选槽
  timing: 组合输出，仅在 io_txdat_ready 时推进轮询状态
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认 txdat 候选条件、轮询语义与背压保持合同
- id: FC-TXDAT-HS
  statement: io_txdat_valid & io_txdat_ready 当拍把被选槽 s_issueDat 置 1，且之后不再重复发送该槽数据
  precondition: txdat 握手成立
  observation: 下一拍该槽不再出现在 txdat 候选，且完成条件推进
  timing: 握手采样上升沿更新
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认单次发送、无重传的合同
- id: FC-RESP-SN
  statement: snRxrsp 匹配 valid & s_issueReq & task_reqID==txnID 的最低编号槽；opcode 0x05 置 w_dbid 与 w_comp 并把 task_txnID 更新为 dbID；0x06
    置 w_dbid 并更新 txnID；0x04 只置 w_comp；其他 opcode 不改变状态
  precondition: snRxrsp_valid=1；存在匹配槽
  observation: 匹配槽后续 txdat 的 txnID 与候选资格、释放时机
  timing: snRxrsp 采样上升沿更新
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认 snRxrsp opcode 编码与 dbID 到 txnID 的规则
- id: FC-RESP-RNXDAT
  statement: rnRxdat 匹配 valid & ~w_datRsp & opcode==7'h1D & task_reqID==txnID 的最低编号槽；resp[2]==1 时按 dataID[1] 写对应拍并置 beatValids，双拍齐全后
    w_datRsp=1；resp[2]==0 时释放该槽；无匹配时无副作用
  precondition: rnRxdat_valid=1；reset 已释放
  observation: memInfo w_datRsp、后续 txdat 两拍数据、槽释放
  timing: rnRxdat 采样上升沿更新
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认 resp[2]、dataID[1] 与错误响应语义
- id: FC-RESP-RNXRSP
  statement: rnRxrsp 匹配 valid & ~w_datRsp & opcode==7'h1D & task_reqID==txnID 的最低编号槽时下一拍释放该槽；无匹配时无副作用
  precondition: rnRxrsp_valid=1
  observation: 下一拍 memInfo 对应槽 valid=0
  timing: rnRxrsp 采样上升沿后一拍生效
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认 rnRxrsp 与 rnRxdat 的先后、互斥与同拍语义
- id: FC-BYPASS-UR
  statement: urgentRead_valid 且存在 valid & opcode==7'h1D 的槽或同拍 alloc_s6_valid 且 s6.chiOpcode==7'h1D（不要求 canAlloc_s6）与之同 {tag,set}
    时，下一拍 bypassData_0/1 valid=1，txnID=urgentRead txnID、opcode=7'h04、两拍数据取最低编号冲突槽或 s6；该请求不经 txreq；同拍 bypass_s4 时 s4 优先且 urgentRead_ready=0
  precondition: urgentRead_valid=1；冲突条件成立
  observation: bypassData_0/1 valid 与 bits、io_urgentRead_ready、txreq 是否发送该请求
  timing: 冲突当拍寄存，下一拍输出；valid 仅持续一拍
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认旁路通道格式、冲突粒度与 s4 优先规则
- id: FC-BYPASS-S4
  statement: s4 alloc 的 chiOpcode==7'h04 且存在同 {tag,set} 的 opcode==7'h1D 有效槽或同拍 alloc_s6_valid 且 s6.chiOpcode==7'h1D 同 {tag,set}（不要求
    canAlloc_s6）时，不分配新槽，下一拍 bypassData_0/1 valid=1，txnID=s4 txnID、opcode=7'h04，输出最低编号冲突槽或无槽冲突时 s6 的两拍数据
  precondition: alloc_s4_valid=1；s4 opcode==0x04；冲突条件成立
  observation: bypassData_0/1 输出与 memInfo 无新槽
  timing: 冲突当拍寄存，下一拍输出
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认 s4 旁路条件、数据来源优先级与冲突键
- id: FC-MEMINFO
  statement: io_memInfo_i 持续反映 buffer_i 的 valid、set、tag、chiOpcode、reqID、state_w_datRsp，无寄存器延迟与握手
  precondition: reset 已释放
  observation: 16 组 memInfo 逐拍与独立模型维护的槽状态及外部行为副作用一致
  timing: 组合输出，同拍反映当前缓冲状态
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认 MainPipe 对 memInfo 的采样合同及是否还需要未导出字段
- id: FC-RESET
  statement: reset 高有效异步清零全部缓冲字段、状态、两拍数据与 beatValids、fakeRsp 寄存器、bypassData valid 寄存器以及两个仲裁器 pendingMask/rrGrantMask；复位期间与释放后
    memInfo.valid、io_txdat_valid、bypassData_*_valid 为 0；io_txreq_valid/io_urgentRead_ready 的 urgentRead 组合直通未受 reset 门控
  precondition: reset 拉高；若要求复位期间 txreq 无效，上游需保持 urgentRead_valid=0 或另有合同
  observation: 复位期间与释放后 memInfo.valid、io_txreq_valid、io_txdat_valid、bypassData_*_valid、io_urgentRead_ready
  timing: reset 有效电平内异步生效；组合直通项随输入即时变化
  source: inputs/rtl/MemUnit.sv
  basis: inferred
  next_action: 确认复位期间输入静默、组合输出要求与释放后首拍语义
- id: FC-RESET-INFLIGHT
  statement: 在途事务遇到复位时是否取消、是否需与上游同步完成态，当前无依据
  precondition: 存在在途槽时发生复位
  observation: 复位前后事务终态与后续新事务
  timing: 复位生效沿待确认
  source: pending-owner-confirmation
  basis: open
  next_action: 向 LLC 接口负责人确认在途复位取消、生效沿与终态，再补定向比较
- id: FC-LEGAL-DOMAIN
  statement: alloc/urgentRead/响应接口的合法输入域、CHI opcode 与响应编码、无 ready/ack 接口的上游保证均缺独立资料
  precondition: 构造任何刺激前
  observation: 不适用（合同前提）；当前无法形成 confirmed oracle
  timing: 不适用
  source: pending-owner-confirmation
  basis: open
  next_action: 请用户提供启动前已存在的 XiangShan LLC MemUnit 接口文档与 CHI 编码表，重启盘点后复核所有合法域与 oracle
checkpoints:
- id: CK-ALLOC-S6
  requirement: FC-ALLOC-S6
  stimulus: 复位后在空缓冲下发一个字段互异的 s6 alloc
  observation: 下一拍 memInfo 最低槽及后续 txreq/txdat 字段与两拍数据
  comparison: 逐字段对照输入 s6 字段与固定状态（w_datRsp=1、beatValids=11、其余四状态为 0）
- id: CK-ALLOC-S4
  requirement: FC-ALLOC-S4
  stimulus: 复位后在非 bypass 条件下发一个字段互异的 s4 alloc，并覆盖非零输入状态与残留数据
  observation: 下一拍 memInfo 槽与后续 txreq/txdat 字段
  comparison: 对照 s4 字段、强制默认值（size=6、order=0、expCompAck=0、allowRetry=1、memAttr=0、snpAttr=0）与输入状态；不清数据的候选行为与合同分开记录
- id: CK-ALLOC-FULL
  requirement: FC-ALLOC-FULL
  stimulus: 填满 16 槽后再发 s6 alloc；仅剩 1 槽时同拍 s6+s4；覆盖同拍释放与下一拍分配、bypass_s4
  observation: memInfo 各槽与有效事务集合
  comparison: 满载无新槽、原有字段保持不变；同拍释放槽不在当拍复用、下一拍可复用；不覆盖已有槽
- id: CK-ALLOC-SIMUL
  requirement: FC-ALLOC-SIMUL
  stimulus: 空缓冲同拍同时发互异 s6 与 s4 alloc；另做仅一空槽对照
  observation: 两个槽的 memInfo 与后续输出
  comparison: 两槽字段分别等于 s6 与 s4 输入且槽号互异；仅一空槽时仅 s6 落位
- id: CK-STATE-ISSUEREQ
  requirement: FC-STATE-ISSUEREQ
  stimulus: 分配 opcode==0x1D 与 opcode!=0x1D 的槽并完成 txreq 握手；覆盖 urgentRead 占用、重新分配
  observation: 后续 txdat 候选与槽释放时机
  comparison: 仅 0x1D 槽在真实 txreq 握手后继续存活并可发 txdat；urgentRead 不产生槽副作用；重新分配清状态
- id: CK-STATE-ISSUEDAT
  requirement: FC-STATE-ISSUEDAT
  stimulus: 构造满足 txdat 条件的槽并完成一次 txdat 握手；另覆盖 s4 输入状态与 s6 分配
  observation: 后续 txdat 候选与释放时机
  comparison: 握手后该槽不再发 txdat；s6 清 0、s4 取输入、释放条件中 s_issueDat 项为 1
- id: CK-STATE-WDATRSP
  requirement: FC-STATE-WDATRSP
  stimulus: s6 分配、s4 分配（两种 state_w_datRsp）、rnRxdat 两拍数据与重复拍
  observation: memInfo_i.w_datRsp 逐拍变化与后续 txdat 数据
  comparison: 与独立模型按分配来源、dataID[1] 和双拍有效集合推算的 w_datRsp 一致
- id: CK-STATE-WDBID
  requirement: FC-STATE-WDBID
  stimulus: 对 s_issueReq 槽送入 snRxrsp（opcode 0x05/0x06/0x04/其他）；覆盖 s4/s6 分配初值
  observation: 随后的 txdat 候选与释放
  comparison: 仅 0x05/0x06 使槽进入 txdat 候选；0x04/其他不改变 w_dbid；s4 取输入、s6 清 0
- id: CK-STATE-WCOMP
  requirement: FC-STATE-WCOMP
  stimulus: 对 s_issueReq 槽送入 snRxrsp（opcode 0x05/0x04/0x06/其他）；覆盖 s4/s6 分配初值
  observation: 后续释放时机与候选状态
  comparison: 仅 0x05/0x04 计入 w_comp；其他不置位；s4 取输入、s6 清 0
- id: CK-STATE-FREE-0X1D
  requirement: FC-STATE-FREE-0X1D
  stimulus: 构造 0x1D 槽分别经五条件齐全、rnRxrsp、rnRxdat resp[2]=0 三条路径完成；覆盖缺条件与同拍响应
  observation: 下一拍 memInfo valid 与后续仲裁
  comparison: 三种路径下一拍均释放且不再被仲裁选中；缺条件不释放；同拍 rnRxrsp 优先清除 valid
- id: CK-STATE-FREE-OTHER
  requirement: FC-STATE-FREE-OTHER
  stimulus: 分配 opcode!=0x1D 且 w_datRsp=1 的槽并完成一次 txreq 握手；另做 urgentRead 占用对照
  observation: 握手后下一拍 memInfo valid
  comparison: 真实握手后 valid=0 且未设置 s_issueReq；urgentRead 占用时不释放槽
- id: CK-TXREQ-ARB
  requirement: FC-TXREQ-ARB
  stimulus: 多个候选槽同时 valid 且 txreq_ready 交替 0/1；覆盖无候选与空洞槽
  observation: io_txreq_valid/bits 每拍与仲裁选择
  comparison: 与独立轮询仲裁模型预测的槽字段逐字段一致；记录 ready=0 时是否推进
- id: CK-TXREQ-URGENT
  requirement: FC-TXREQ-URGENT
  stimulus: 在存在缓冲候选时拉高 urgentRead（非 bypass），覆盖 txreq_ready=0/1 与旁路冲突
  observation: io_txreq_valid/bits 与 io_urgentRead_ready
  comparison: 载荷等于 urgentRead 字段与固定编码；ready 等于对应公式；无仲裁槽被误发或产生副作用
- id: CK-TXREQ-BLOCK
  requirement: FC-TXREQ-BLOCK
  stimulus: 构造 opcode==0x1D 仲裁输出项与多个 respInfo（命中/不命中各字段）并覆盖 urgentRead
  observation: io_txreq_valid 是否被压住及仲裁推进
  comparison: 与独立条件（valid、~w_compdata、w_snpRsp、opcode 0x07/0x26、reqID 相同）逐拍一致；urgentRead 不受阻塞
- id: CK-TXREQ-STABLE
  requirement: FC-TXREQ-STABLE
  stimulus: 使 io_txreq_valid=1 且 io_txreq_ready=0 连续多拍（多个候选槽）
  observation: 停顿期间 io_txreq_valid 与 bits 逐拍
  comparison: 记录真实变化并与待确认的保持合同比对；在合同确认前不判定 PASS
- id: CK-TXDAT-ARB
  requirement: FC-TXDAT-ARB
  stimulus: 构造多个满足 txdat 条件的槽，txdat_ready 交替 0/1；覆盖缺失任一候选条件
  observation: io_txdat_valid/bits 每拍
  comparison: 与独立轮询仲裁模型预测的槽字段与两拍数据逐项一致；ready=0 不推进
- id: CK-TXDAT-HS
  requirement: FC-TXDAT-HS
  stimulus: 完成一次 txdat 握手后再保持 ready
  observation: 该槽后续是否重复出现在 txdat
  comparison: 仅发一次，握手后其候选资格消失且完成条件推进
- id: CK-RESP-SN
  requirement: FC-RESP-SN
  stimulus: 对 s_issueReq 槽分别送 snRxrsp opcode 0x05/0x06/0x04/其他及无匹配 txnID
  observation: 后续 txdat txnID、候选与释放
  comparison: 与独立映射表（0x05→dbid+comp+txnID=dbID；0x06→dbid+txnID=dbID；0x04→comp；其他不变）一致
- id: CK-RESP-RNXDAT
  requirement: FC-RESP-RNXDAT
  stimulus: 送两拍 resp[2]=1、乱序 dataID、重复拍、resp[2]=0 及无匹配 txnID
  observation: 数据负载、memInfo w_datRsp、槽释放
  comparison: 与独立模型逐拍数据、双拍齐全判定和释放一致
- id: CK-RESP-RNXRSP
  requirement: FC-RESP-RNXRSP
  stimulus: 对 ~w_datRsp 的 0x1D 槽送 rnRxrsp 与无匹配 txnID，并覆盖非 0x1D 与 w_datRsp=1 对照
  observation: 下一拍 memInfo valid
  comparison: 匹配槽释放，其他槽不受影响
- id: CK-BYPASS-UR
  requirement: FC-BYPASS-UR
  stimulus: 已缓冲 0x1D 槽（含多个同 {tag,set} 槽）或同拍 s6 分配同 {tag,set} 时拉高 urgentRead，覆盖满缓冲仅 s6 匹配与同拍 bypass_s4
  observation: bypassData_0/1 与 urgentRead_ready、txreq 是否发送
  comparison: 两拍数据与 txnID/数据来源逐位一致（多槽取最低编号冲突槽，仅 s6 冲突时取 s6 数据源）；同拍 bypass_s4 时 s4 优先且 ready=0
- id: CK-BYPASS-S4
  requirement: FC-BYPASS-S4
  stimulus: s4 opcode==0x04 与已缓冲 0x1D 槽（含多槽）或同拍 s6 分配同 {tag,set}，覆盖满缓冲仅 s6 匹配、不同 bank/off/size 与无冲突对照
  observation: bypassData_0/1、memInfo 是否新增槽
  comparison: 输出最低编号冲突槽/s6 数据且不分配新槽（满缓冲不分配 s6）；无冲突时正常分配；冲突键差异按合同结论记录
- id: CK-MEMINFO
  requirement: FC-MEMINFO
  stimulus: 覆盖分配、状态变化、响应与释放的连续序列
  observation: 16 组 memInfo 逐拍
  comparison: 与独立模型维护的 16 槽状态逐拍一致，不读取 DUT actual 生成 expected
- id: CK-RESET
  requirement: FC-RESET
  stimulus: 缓冲非空且输出活跃时拉高 reset 并保持若干拍后释放；另单独构造复位期间 urgentRead_valid=1 的对照
  observation: 复位期间与释放后所有输出（含 io_txreq_valid 与 io_urgentRead_ready）
  comparison: memInfo.valid 全 0、txdat/bypass 无有效、仲裁路径无 txreq；复位期间 urgentRead 组合直通按 RTL 公式记录并与合同比对；释放后重新分配行为正常
- id: CK-RESET-INFLIGHT
  requirement: FC-RESET-INFLIGHT
  stimulus: 在途事务存在时施加复位（待合同确认后定义）
  observation: 复位前后事务终态与后续新事务
  comparison: 待负责人确认终态，当前不得算作已完成检查
- id: CK-LEGAL-DOMAIN
  requirement: FC-LEGAL-DOMAIN
  stimulus: 不适用（依赖外部资料）
  observation: 不适用（合同前提）
  comparison: 取得独立接口/编码资料并复核后，为每个 opcode 与接口约定建立合法域检查
```
