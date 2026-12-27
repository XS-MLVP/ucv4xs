# l2top 验证规格

## public-9b0eeb0a5 · DefaultConfig

`L2Top` · [来源和运行证据](../../../manifest/l2top.json)

当前顶层的错误报告接口已切换到 RERI。原 BEU 地址窗口沿用，但掩码、记录及中断语义需要独立核对。新版用例在顶层实际访问 RERI 头部和记录槽，检查写掩码、阻塞期间的响应保持、复位清除和三个外部错误源的双路选择。内部源 2 沿用真实连线。旧用例名称为追溯保留，BEU 专属预期不能证明 RERI 行为。历史回放只接受旧错误输入均未激活的向量，新增错误输入明确置零。

### 实测范围

独立构建后用种子 1 和 4 个 worker 运行全部 196 个节点，含环境自检。结果为 195 PASS、1 FAIL。原始行命中 20478/23338（87.75%），功能覆盖率 14.4737%，零命中桶 333 个。非通过用例及覆盖缺口见来源清单，资产验收不等同于产品功能签核。

父级回放依赖任务 task-4 的 operator_inputs，需配置 historical_roots.l2 下的 l2top 目录并安装 pywellen。旧版证据用于输入，执行时重新核对本次原生库的构建身份。

本轮沿用交接时的验证工程。从 task-4 追加 11 个随机用例和一个连续背压场景。当前 out1 只覆盖 0x38022080 至 0x380220ff，保留原地址并增加紧邻边界的区分向量。随机路由检查另取 inner_l2cache 下 MMIO 桥 A 通道的实际 valid、ready、source、address、MM 和 NC，在握手沿采样。补回该观察点后先复测 14 个相关节点，再执行全量。此前的中断收据只用于排查，不计入本轮覆盖。

## 原工程合同与历史边界（task-000062）

旧基线的路径、端口与结论仅适用于记录版本。当前行为及变化以上文为准。

## 范围、来源与责任边界

本文件把 `ut_project/docs/spec/design/l2top.md` 的 13 个 FG、38 条 FC 与 38 个 CK 展开为可执行的硬件事务场景和逐结果行为矩阵。

- DUT：`l2top`（RTL top `L2Top`），public-9b0eeb0a5（commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，`DefaultConfig`）。
- 资料模式：`derive`，`documents = {}`，没有启动时提供的独立设计/协议文档。因此所有 expected/oracle 都是 RTL 推断（`inferred`）或未决（`open`），没有 `confirmed` 来源；后续运行不得把本规格或测试骨架当作独立依据。
- L2Top 自有逻辑（本层直接负责）：复位生成与分发、复位向量 5 级延迟、跨核/瓦片 1 拍寄存级、trace 条件捕获、组合直通与 sourceId 裁剪、RERI/ErrorRecord 寄存器与 CE/UED/UEC 通知集成、IntBuffer、i_mmio 固定字段、buffers/xbar 连线与位宽变换、4 路 perfEvents 常量。
- 委托给内层模块或上层合同（本层只证明连通与端口契约）：TileLink/CHI 协议语义、缓存一致性与替换、错误事件注入、预取算法、TLB/PMP 应答、DFT 扫描/SRAM 模式、性能事件映射、投机执行语义。
- 历史兼容命名：`FG-BEU`、`FC-BEU-ERR`、`FC-BEU-REG`、`S-BEU-ERR`、`S-BEU-REG` 及 `M-BEU-*` 仅为沿用既有 ID；当前 RTL 已无 `BusErrorUnit`，其语义全部按 `TLRERIErrorAdapter`、`RERIErrorAdapter`、`ErrorRecordInterface` 与 `ErrorRecordInfo` 解释。
- 生产者/消费者角色：输入端口由单元测试代驱的 producer（core/tile/PTW/CHI 对端/DFT/错误源）驱动，输出端口由 consumer（core/tile、CHI 对端、中断控制器、trace 编码器、性能监控）观察。单元测试只声明这些接口角色，不把整机上游行为当作本层观察。

### 来源到 DUT 的映射

| 行为族 | 可达输入/事务族 | 本层责任 | 出域或未证明 |
|---|---|---|---|
| FG-RESET | 外部 `reset`、`io_dft_reset_*` | ResetGen 复位生成/分发、`reset_core`、5 级复位向量延迟 | 外部复位源、DFT 扫描控制器；独立复位/DFT 合同未提供 |
| FG-CORE-STAGE | `io_msiInfo_fromTile_*`、`io_cpu_wfi_fromCore`、`io_cpu_critical_error_fromCore`、`io_hartIsInReset_resetInFrontend`、`io_l3Miss_fromTile`、`io_clintTime_fromTile_*` | 1 拍寄存、使能保持、复位值 | 上游接口合法性与协议；无复位字段初值未确认 |
| FG-TRACE | `toTile_fromEncoder_{enable,stall}`、`fromCore_toEncoder_{mstatus,groups_*,trap_*,priv}` | 1 拍寄存与条件捕获 | trace 编码器协议语义；捕获条件与保持规则为 RTL 推断 |
| FG-TOP-PASS | `io_hartId_fromTile`、`io_msiAck_fromCore`、7 路中断、`CoupledL2` hint 输出 | 组合直通、sourceId 低 4 位裁剪 | hint 消费者是否需要全 8 位；高 4 位不可观察 |
| FG-CHI | CHI tx/rx flit/credit/linkactive/sysco、`io_nodeID` | 顶层直连 `CoupledL2` | CHI 协议握手、credit、linkactive、nodeID 编码 |
| FG-L1L2 | L1 端口 0/1/2 与 PTW A/B/C/D/E | `CustomL1L2Fabric`、`TLBuffer_6`、`CoupledL2` 连通与缓冲 | TileLink/CHI 协议语义、一致性、响应上界、PTW mask/data |
| FG-MMIO | i_mmio 固定 Get、`buffers_in/out`、xbar 路由、RERI/mmioBridge | 缓冲、译码连线、固定字段 | 完整地址映射、RERI/mmioBridge 响应语义 |
| FG-SPECSINK | `spec_sink_in_{candidate,resolve}_*` | 直连 `CustomL1L2Fabric`；当前无 committed 输出 | 投机跟踪语义、接受/提交时序与完成观察 |
| FG-L2CORE | L1/CHI 请求、ECC 错误、`io_l2Miss` | 实例化与端口导出 | 缓存一致性/协议/替换/错误注入/miss 定义 |
| FG-BEU | `io_reri_errors_source_{0,1,3}_*`、CoupledL2 source 2、RERI/ErrorRecord 寄存器、CE/UED/UEC 通知、IntBuffer | RERI/IntBuffer 集成、稀疏寄存器与通知行为 | 错误事件注入、记录覆盖规则与中断控制器合同 |
| FG-PREFETCH | `pfCtrlFromCore_*`、`pf_recv/l3_pf_recv`、fdbk、`l2_tlb_req`、`pmp_resp` | 端口导出与交互 | 预取算法、TLB/PMP 应答语义 |
| FG-DFT | `io_dft_ram_*`、`io_dft_cgen` | 直通 `CoupledL2` | DFT SRAM/时钟测试模式合同 |
| FG-PERF | 68 路 `io_perfEvents_*_value` | 64 路直通 + 4 路常量 0 | 性能事件映射与计数规则 |

### 行为类与结果域

下表按行为等价类记录合法前态、合并/拆分依据与可检查差异；`planned` 表示已有 RTL 推断 oracle 可形成逐笔比较，`gap` 表示缺独立合同或观察，保留未证明。断言/nodeid 在后续测试阶段按 `behavior_matrix` 的 `M-*` id 绑定 `ut_check`。

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| RESET-FUNC | `dft_mode=0,scan=0`，reset 异步置高后撤销 | 异步置位+3拍移位释放 | 错：释放滞后2拍或不清移位 | 待绑定 `M-RESETGEN-FUNC` | planned |
| RESET-DFT | `dft_mode=1,scan=0`，`lgc_rst_n` 拉低再释放 | 复位源换为 `~lgc_rst_n`，释放仍3拍 | 错：忽略 DFT 复位源 | 待绑定 `M-RESETGEN-DFT` | planned |
| RESET-SCAN | `scan_mode=1` 翻转 `lgc_rst_n` | 组合旁路移位链 | 错：scan 模式仍走移位 | 待绑定 `M-RESETGEN-SCAN` | planned |
| RSTVEC-DELAY | 复位释放后驱动互异48b值 | 5级串联寄存器 | 错：4级/6级或错误对齐 | 待绑定 `M-RSTVEC-DELAY` | planned |
| RSTVEC-NOCLEAR | 流水有效时注入内部复位 | 无复位移位链 | 错：复位清零延迟链 | 待绑定 `M-RSTVEC-NOCLEAR` | planned |
| CORE-REG-1CYCLE | 复位释放后驱动合法输入序列 | 每路1拍寄存；复位值不同者拆分 | 错：延迟>1拍或未更新 | 待绑定 `M-MSI-*`/`M-WFI-*`/`M-CRITERR-*`/`M-HARTRESET-*`/`M-L3MISS-*`/`M-CLINT-*`/`M-TRACE-*` | planned |
| CORE-REG-RESETVAL | 内部复位有效时观察 | CRITERR=0、HARTRESET=1、CLINT valid=0；无复位字段不判初值 | 错：复位值取反或把无复位字段当0 | 待绑定 `M-CRITERR-RESET`/`M-HARTRESET-RESET`/`M-CLINT-VALID` | planned |
| TRACE-CAPTURE-G0 | 输入 `groups_0_valid=0/1` 与 `itype=0/3` | 捕获条件按输入 valid 门控 | 错：valid=0 也捕获或用寄存输出门控 | 待绑定 `M-TRACE-G0-CAP`/`M-TRACE-TRAP` | planned |
| TRACE-CAPTURE-G12 | `groups_{1,2}_valid=0/1` 独立变化 | 每组独立 valid 门控 | 错：组间串用 valid | 待绑定 `M-TRACE-G12-CAP` | planned |
| TOPPASS-COMB | 同拍翻转 hartId/msiAck/7路中断 | 组合直通，同拍比较 | 错：插1拍、反相或通道错接 | 待绑定 `M-TOPPASS-*` | planned |
| HINT-PASS-TRUNC | 合法 L2 hint 事件 | valid/isKeyword 直通，sourceId 截低4位 | 错：取高4位或加寄存 | 待绑定 `M-HINT-PASS`/`M-HINT-TRUNC` | planned |
| HINT-HIGH4 | 内部 sourceId 高4位非零 | 端口不可观察，独立缺口 | 错：高4位错误在端口不可见 | `M-HINT-HIGH4` | gap |
| RERI-REG-MAP | 经 xbar out_0 访问 0x38010000+4KB 稀疏寄存器窗口 | header 0x00/0x08/0x10、record i 基址 0x40+0x40*i；读组合、写按 byte mask | 错：沿用旧 BEU 8 字映射、错误 opcode、未屏蔽 unmapped 或固定响应字段 | 待绑定 `M-BEU-REG-*` | gap |
| RERI-ERR-CAPTURE | 复位后驱动 `io_reri_errors_source_{0,1,3}` 的 errorSource/severity/address | source/errorSource→record 0/1/2/3/6/7；severity 0/1/2/3；记录有效与覆盖规则 | 错：映射到旧 BEU cause 编码、把 record 5 当硬件事件或混用 CE/UED/UEC | 待绑定 `M-BEU-ERR-*` | gap |
| RERI-ERR-L2 | CoupledL2 `io_error_valid/io_error_address` 内部 source 2 | severity 强制 UEC、地址零扩展、映射 record 4 | 错：无法在合法条件下产生事件，或沿用旧 BEU l2 捕获 | `M-BEU-ERR-L2INJ`/`M-L2-ERR-*` | gap |
| INTBUF-STAGE | RERI 产生 CE/UED/UEC 通知并配置记录控制 | UEC NMI 经 IntBuffer 1 拍寄存；CE/UED extern interrupt 组合直出 | 错：把两路当作同一信号延迟副本或沿用旧 BEU global/local 中断 | 待绑定 `M-INTBUF-*` | gap |
| IMMIO-CONST | i_mmio 端口发起请求 | 固定 opcode=4/size=3/source=0/mask=FF/data=0 | 错：转发输入字段或固定值错误 | 待绑定 `M-IMMIO-*` | planned |
| BUFFERS-TRANSFORM | buffers_in 64位请求 | source 4b→5b 零扩展、MM/NC 两次交换净恒等 | 错：只交换一次或 source 不扩展 | 待绑定 `M-BUFFERS-*` | planned |
| XBAR-ROUTE | 地址命中 out_0/out_1/out_2 窗口 | 路由互斥、地址截断、source 变换 | 错：窗口重叠或地址未截断 | 待绑定 `M-XBAR-*` | planned |
| MMIO-BRIDGE-PASS | out_2 请求到 mmioBridge | A 字段保持、D 按 source 返回 | 错：字段丢失或响应错投 | 待绑定 `M-MMIO-BRIDGE-A`/`-RESP` | planned |
| PERF-CONST | 空闲与可合法驱动活动 | 4 路恒 6'h0 | 错：误作事件计数或非0 | 待绑定 `M-PERF-CONST-*` | planned |
| CHI/L1L2/PTW/L2/SPECSINK | 协议/一致性/投机/错误注入 | 缺独立合同，合法激励域未定 | 无法形成独立预期，不得用非法探针替代 | 见对应 `M-*` | gap |
| PREFETCH/TLB/DFT/PERF-EVENTS | 预取/TLB/PMP/DFT/性能事件 | 缺合同或无可观察完成 | 无法形成独立预期 | 见对应 `M-*` | gap |

### 独立 oracle 来源表

| 要求/类 | oracle 来源与版本 | 适用域 | 身份/粒度映射 | 实现位置 | 代表性错误算法（反查） | 正/负对照 | 待确认 |
|---|---|---|---|---|---|---|---|
| FC-RESETGEN | RTL 推断 ResetGen 时序模型 | 功能/DFT/scan 模式 | `reset_core` 与内部复位同相 | `ResetGen.sv` L55-L83、`L2Top.sv` L2336-L2343,L2423 | 释放延迟 2 拍；scan 仍移位 | 正：3 拍释放；负：scan 组合旁路 | 独立复位/DFT 合同 |
| FC-RSTVEC | RTL 推断 5 级移位模型 | 复位释放后 | 48b 值逐拍身份 | `DelayN_242.sv` L52-L88、`L2Top.sv` L2323-L2327 | 4 级延迟；复位清零 | 正：T+5==T；负：复位不清零 | 独立 SoC 复位合同 |
| FG-CORE-STAGE | RTL 推断 1 拍寄存模型 | 复位释放后 | valid/bits 逐拍 | `L2Top.sv` L932-L967,L1015-L1032,L2328-L2400 | bits 每拍覆盖；无复位字段判 0 | 正：valid=0 保持；负：不判首驱动前初值 | 接口合同 |
| FC-TRACE-CAPTURE | RTL 推断条件捕获模型 | valid/itype 合法组合 | iaddr/ilastsize/priv/trap | `L2Top.sv` L940-L1013,L2358-L2399 | 用寄存输出门控；valid=0 也捕获 | 正：itype=1/2 捕获 trap；负：itype=0/3 不捕获 | trace 合同 |
| FC-TOPPASS | RTL 推断组合直通模型 | 同拍 | 7 中断/msiAck/hartId | `L2Top.sv` L912,L931,L2344-L2354 | 插 1 拍；通道错接 | 正：同拍相等；负：单路翻转 | 系统接口合同 |
| FC-HINT | RTL 推断直通+截断模型 | 合法 hint | sourceId[3:0] | `L2Top.sv` L1869-L1874,L2417-L2418；`CoupledL2.sv` L247-L252,L5944-L5945 | 取高 4 位；加寄存 | 正：低 4 位相等；负：高 4 位不可观察 | hint 消费者合同 |
| FC-IMMIO-0 | RTL 推断固定字段模型 | i_mmio 输入 | 固定常量与转发字段 | `L2Top.sv` L1614-L1661；`TLBuffer_11.sv` L51-L102 | 转发输入 opcode；source 不置 0 | 正：固定字段；负：改 param 仍转发 | I-MMIO 合同 |
| FC-BUFFERS-1 | RTL 推断位宽/交换模型 | buffers_in | source 零扩展、MM/NC | `L2Top.sv` L1422-L1530,L2043-L2274；`TLBuffer_7.sv` L51-L102；`TLBuffer_16.sv` L47-L94 | 只交换一次；source 不扩展 | 正：4 组 MM/NC；负：翻转单 bit | buffers/TLBuffer 合同 |
| FC-XBAR-ROUTE | RTL 推断地址译码模型 | out_0 4KB、out_1 128B、out_2 前缀窗口 | 路由/地址截断/source | `TLXbar_5.sv` L168-L309,L611-L758；`L2Top.sv` L1422-L1530,L1995-L2322 | out_0/out_1 不截断；窗口重叠 | 正：三出口；负：窗口外 | SoC 地址映射合同 |
| FC-BEU-REG | RTL 推断 RERI/ErrorRecord 寄存器模型 | addr[11:10]==0，稀疏 addr[9:3] | header/record 偏移/byte mask/响应字段 | `TLRERIErrorAdapter.sv` L2505-L2506,L3473-L3846；`ErrorRecordHead.sv` L16-L36；`ErrorRecordInterface.sv` L321-L401；`ErrorRecordInfo.sv` L102-L379 | 沿用旧 BEU 8 字映射；Get 返回错误 opcode | 正：header/record 读写；负：record 5 或 +0x18/+0x20 非零 | RERI/ErrorRecord 合同 |
| FC-BEU-ERR | RTL 推断 RERI 记录与通知模型 | source 0/1/3 与内部 source 2 | source→record、severity、status/address/timestamp、CE/UED/UEC | `RERIErrorAdapter.sv` L28-L109；`ErrorRecordInterface.sv` L144-L401；`ErrorRecordInfo.sv` L102-L379 | 映射到 record 5；混淆 UEC NMI 与 CE/UED extern | 正：0/1/2/3/4/6/7 映射；负：record 5 无事件 | RERI/ErrorRecord 合同 |
| FC-INTBUF | RTL 推断 1 拍寄存模型 | UEC NMI 与 CE/UED extern | 复位 0、NMI T+1、extern 同拍 | `IntBuffer.sv` L53-L80；`RERIErrorAdapter.sv` L103-L109；`L2Top.sv` L1531-L1565,L1662-L1667 | 把 extern 当 NMI 延迟副本；沿用旧 BEU global/local | 正：两路独立；负：混接 | RERI/中断接口合同 |
| FC-PERF-CONST | RTL 常量模型 | 任意状态 | 4 路 6b | `L2Top.sv` L2419-L2422 | 误作事件计数 | 正：多状态恒 0 | 性能合同 |
| FC-CHI-FLIT/CTRL、FC-NODEID | 无独立 CHI 合同 | — | — | — | — | — | CHI 协议/编码合同 |
| FC-L1L2-0/1/2、FC-PTW-PATH | 无独立 TileLink/一致性合同 | — | — | — | — | — | TileLink/CHI/PTW 合同 |
| FC-L2-RW/ERR/MISS、FC-SPECSINK | 无独立缓存/错误/投机合同 | — | — | — | — | — | 缓存一致性/错误注入/fabric 合同 |
| FC-PF-CTRL/RECV/FDBK、FC-TLB-IF、FC-DFT-SRAM、FC-PERF-EVENTS | 无独立预取/TLB/DFT/性能合同 | — | — | — | — | — | 预取/TLB/PMP/DFT/性能合同 |

### 参考模型、检查器与模型自检判据

- **适用配置与实现位置**：Stage 10 在 `runtime_options.ut_reference_model=true` 下实现独立的
  `ut_project/model.py` 与 `ut_project/checker.py`，不读取 DUT 实际输出来计算预期。当前活动
  CK-SIDE-SAMPLE 的公共模型是 `model.expected_irq_levels(command)` 与
  `model.expected_irq_widths()`，公共检查器是 `checker.IrqChecker.check_window(...)`；
  `ut_project/checker.py` 中的 `ColdLedger` 等既有检查须在后续环境/模型阶段按本次 RERI/CHI/CDP 语义复核，
  不能由自检或历史结论替代真实 DUT 验证。
- **输入身份与粒度**：IRQ 输入身份是冻结后的 `transactions.IrqLevels.asserted`，语义身份为
  `("nmi_0", "nmi_1", "plic_0", "plic_1", "debug", "clint_0", "clint_1")` 这七个逻辑lane；
  输出按同一顺序合成七元 0/1 向量。模型只按 lane 身份置位，不把同名中断族折叠成一个 bit，
  也不读取物理槽顺序或 actual 向量。规格精度固定为每个 lane 1 bit；
  `IrqWindow.input_widths/output_widths` 是采样读数，必须与 1-bit 规格分别比较，不能用读数
  反向缩小要求。
- **状态语义与相位**：功能配置为 `dft_mode=0, scan_mode=0`，CK-SIDE-SAMPLE 是没有
  ready/valid 握手的两组 directed sideband 历史。`IrqHistory` 在单个复位 epoch 内依次强制
  baseline/asserted/held_across_edge/cleared（重叠历史为
  baseline/first/overlap/overlap_held_across_edge/remaining/cleared）；held 相位必须跨一个
  上升沿且 `drive_edge` 不变。`IrqWindow.offered` 记录冻结请求，`accepted` 只在输入侧与
  驱动合同一致后成立，`completed` 只在输入值/宽度与输出值/宽度均比较并把同一观察登记到
  历史后才成立；任一比较失败都不得登记完成，`IrqHistory.finish()` 必须报告未比较窗口。
- **未证明范围**：资料模式是 `derive`，没有启动时提供的独立接口/复位/协议合同，
  FC-TOPPASS 与上述模型仍是 RTL 推断的 `inferred/open` 判据，不是 `confirmed` oracle。
  当前模型只覆盖可由公共端口逐 lane 观察的组合直通、宽度与有界窗口完成义务；不证明高四位
  不可观察的 hint sourceId、CHI/L1L2/L2 微架构语义、预取/TLB/DFT/性能事件映射或整机功能。
  后续取得独立合同后必须重新核对本节的适用配置、身份、粒度和错误规则。

#### CK-SIDE-SAMPLE 模型自检样本

以下固定答案只用于模型/checker 自检，不代替真实 DUT 功能用例，也不在执行前宣称 PASS。
答案表冻结在 `ut_project/tests/test_irq_model.py`，模型预期由
`docs/spec/verification/l2top.md#CK-SIDE-SAMPLE-模型自检样本` 的逐列手算答案校对：

| 输入 `IrqLevels.asserted` | 七 lane 固定答案（按上述 lane 顺序） | 覆盖的区分点 |
|---|---|---|
| `()` | `0000000` | 全低基线与空集合身份 |
| `("nmi_0",)`、`("nmi_1",)` | `1000000`、`0100000` | 同族 lane 身份不能交换 |
| `("plic_0",)`、`("plic_1",)` | `0010000`、`0001000` | 同族 lane 身份不能交换 |
| `("debug",)`、`("clint_0",)`、`("clint_1",)` | `0000100`、`0000010`、`0000001` | 全部七 lane 均须逐位独立 |
| `("nmi_0", "nmi_1")` | `1100000` | 同族重叠保持两位 |
| `("plic_0", "clint_1")` | `0010001` | 跨族重叠与清除后的剩余位 |

可区分错误规则的反例必须由同一正例检查拒绝，并记录首个差异：

| 错误算法/观测 | 正例输入 | 独立判据要求的最小差异 | 目的 |
|---|---|---|---|
| 交换 `nmi_0/nmi_1` | `("nmi_0",)` | `nmi_0: 1→0`, `nmi_1: 0→1` | 检出 lane 对调 |
| 交换 `plic_0/plic_1` | `("plic_0",)` | `plic_0: 1→0`, `plic_1: 0→1` | 检出跨通道错接 |
| 反转 debug | `("debug",)` 或 `()` | `debug: 1→0` 或 `0→1` | 检出极性/位序错误 |
| 多置 clint_1 | `("nmi_0",)` | `clint_1: 0→1` | 检出“高电平累积后未清” |
| 返回上一窗口答案 | `plic_0` + `clint_1` 重叠历史 | `first/overlap/remaining/cleared` 的指定 lane 首错 | 检出一拍延迟或采样相位错误 |
| 输入与 core 同错 | `("nmi_0",)` | Tile 驱动侧 `nmi_0` 首错 | 防止用 actual 自证或双端同错放行 |
| 输出宽度裁成 0 | `("nmi_0",)` | `core widths.nmi_0` 首错 | 规格 1-bit 与可读宽度分离 |

模型自检通过 `@pytest.mark.modelcheck` 与 `@pytest.mark.selftest` 登记，真实功能执行仍由后续
`RunToffee` 回执绑定精确 nodeid；未运行或被拒绝的窗口不得由环境自检、静态检查或本表文字
冒充为硬件 PASS。

### 身份与粒度映射

- `sourceId`：内部 8b → 顶层 4b（`[3:0]`）；高 4 位不可观察，不能据此断言完整 sourceId 正确。
- 地址：xbar out_0/out_1 取输入 `address[29:0]`（30b）；out_2 保留完整 48b；RERI 仅在 30b 窗口地址 `[11:10]==0` 时按 `[9:3]` 命中稀疏寄存器字，header/record 基址和偏移见 `FC-BEU-REG`。
- 数据：256b（L1/PTW）、64b（buffers/i_mmio）、48b（RERI errorPaddr 与复位向量）；按通道各自位宽比较，不混用整体/字节粒度。
- `source`：L1 6b/4b；i_mmio 1b→xbar 5b = `{4'h8, src[0]}`；buffers_in 4b→xbar 5b = `{1'b0, src[3:0]}`；buffers_out 5b；PTW 4b。
- 时间：1 拍寄存、复位释放 3 拍、复位向量 5 拍、IntBuffer 1 拍、CoupledL2 perf 两级寄存；RERI 事件在上升沿写入记录、通知组合可见；逐拍对齐采样。
- 数量/通道：3 个 L1 端口（端口 2 仅 A/D）、3 路 spec_sink（仅 candidate/resolve）、68 路 perfEvents（4 常量 + 64 直通）、8 个 RERI record（record 5 无硬件事件输入）、7 路直通中断与 2 路 RERI 中断输出。

### 时序与握手语义

- **握手（valid && ready 上升沿记一次传输）**：L1 A/B/C/D/E、buffers_in/out A/D、i_mmio A/D、PTW A/D、xbar in/out、RERI 寄存器 A/D、CHI（合同未定）。每笔已接受 A 须逐身份核对唯一响应，背压不丢不重。
- **单周期事件（上升沿采样一次）**：MSI valid、CLINT valid、RERI `io_reri_errors_source_{0,1,3}_valid`、CoupledL2 source 2 error_valid、trace valid 捕获。
- **保持电平（valid=0 时保持）**：MSI/CLINT bits、trace iaddr/ilastsize/priv/trap、RERI 记录寄存器、复位向量流水。
- **组合传播（同拍）**：hartId、msiAck、7 路直通中断、RERI extern_interrupt、hint valid/isKeyword、xbar 地址译码、复位 scan 模式、perfEvents 常量。
- **异步复位/置位**：ResetGen 异步置位、3 拍释放；RERI/IntBuffer/CRITERR/HARTRESET 复位值。

### 大空间与抽样理由

- 38 FC × 结果域不要求全笛卡尔积。对确定性 1 拍寄存器/直通/常量，按合法边界定向穷举：0/1、valid=0/1、itype=0/1/2/3、MM/NC 4 组、RERI header/record 稀疏偏移。
- 对地址窗口，定向覆盖 out_0 4KB、out_1 0x38022080+128B 与 out_2 前缀窗口的边界和窗口外，不穷举 48b 地址空间；完整映射留给地址映射合同。
- 对 L1/CHI/缓存/预取等大状态空间，当前无独立合同，按 deferred/gap 保留，不用非法探针或随机填充替代；合同补齐后再按行为族分层抽样（固定 seed）并核对到达与比较。
- 对 trace 捕获，按 valid/itype 条件组合定向覆盖（≥18 拍），不要求所有字段值笛卡尔积。
- 对 RERI，覆盖 header、record 0..7 的代表偏移、读/写、`byte mask` 与 `D ready` 背压；source 0/1/3 与内部 source 2 分开，不把 record 5 当作可注入硬件事件。

### 行为矩阵摘要

| 行为族 | 场景/结果 | 状态 |
|---|---|---|
| FG-RESET | S-RESETGEN（功能/DFT/scan）、S-RSTVEC（延迟/不清零） | planned |
| FG-CORE-STAGE | S-MSI-STAGE、S-WFI-STAGE、S-CRITERR-STAGE、S-HARTRESET-STAGE、S-L3MISS-STAGE、S-CLINT-STAGE | planned |
| FG-TRACE | S-TRACE-ENC、S-TRACE-REG、S-TRACE-CAPTURE | planned |
| FG-TOP-PASS | S-TOPPASS、S-HINT（直通/截断） | planned；高 4 位 gap |
| FG-CHI | S-CHI-FLIT、S-CHI-CTRL、S-NODEID | gap/deferred |
| FG-L1L2 | S-L1L2-0/1/2、S-PTW-PATH | gap/deferred |
| FG-MMIO | S-IMMIO-0、S-BUFFERS-1、S-XBAR-ROUTE、S-MMIO-BRIDGE | planned；地址映射/延迟/错误语义 gap |
| FG-SPECSINK | S-SPECSINK | gap/deferred；无 committed 输出 |
| FG-L2CORE | S-L2-RW、S-L2-ERR、S-L2-MISS | gap/deferred |
| FG-BEU | S-BEU-ERR、S-BEU-REG、S-INTBUF（当前语义为 RERI/ErrorRecord） | active 场景保留，矩阵 oracle 为 gap |
| FG-PREFETCH | S-PF-CTRL、S-PF-RECV、S-PF-FDBK、S-TLB-IF | gap/deferred |
| FG-DFT | S-DFT-SRAM | gap/deferred |
| FG-PERF | S-PERF-CONST、S-PERF-EVENTS | planned（常量）；事件映射 gap |

### 实现与检查

本阶段只复核并细化场景与矩阵，不执行 DUT，也不把预置 tests/env/checker 或历史结论当作本次证据。后续阶段在真实比较位置调用 `ut_check("<matrix id>", expected=独立答案, actual=实测快照)`；同一结果可多次比较，拍号与运行时事务号放在观测或诊断，不拼进 id。覆盖模型按每个正权重 group/point/cross 100% 目标采样实际观察且已比较的单元，场景标签不代替采样；一致性自检对账 FC/CK/场景/矩阵 ID 与覆盖收集，不以自检 PASS 代替仿真。当前预置的旧 BEU 场景和绑定须在后续实现阶段按本规格的 RERI 语义复核，不能沿用旧语义直接宣告通过。

### 基础公共事务 API 合同

本阶段的最小合法事务取 `S-TOPPASS` / `M-TOPPASS-INT` 的单路 `nmi_0` 侧带：
`IrqLevels()` 为全低基线，`IrqLevels(("nmi_0",))` 为单路拉高，下一上升沿保持该向量，随后
回到全低清除。该边带没有 valid/ready，合同是等待组合传播稳定后同拍直通；不能把驱动调用的
返回或之后的任一上升沿单独解释为一次新的 DUT 请求接受。

- **请求与准入**：公共入口是 `L2TopEnv.irq_level(lane)`、`irq_overlap(pair)` 及
  `IrqAgent.drive(phase, levels)`。`IrqLevels.asserted` 必须是由已知 lane 组成的不可变、
  无重复 tuple；未知 lane、重复 lane、错误容器或元素类型、未知关键字、缺失必需选择器/
  payload 均须在引脚写入和时钟推进前报错。`IrqLevels()` 明确表示七路全低。测试只调用这些
  公共方法，不直接写物理引脚；`Execution` 内不额外调用 `Step`。
- **发出与被接受**：`drive` 先核对历史阶段，再令单一 `IrqDriver` 写七个输入并等待同一半拍
  的 `CombStable`；只有写后仍处于该半拍才把该输入向量记为 `accepted`。`hold` 不再次发出
  请求，只消费下一个上升沿并保持上一向量。无握手边带不伪造 ready/fire，也不以延长等待把
  一个尚未定义的终态变成接受。
- **响应与实际采样宽度**：`drive`/`hold` 返回不可变 `IrqWindow`，其中 `inputs`、`outputs`
  是同一采样相位的七路值，`input_widths`、`output_widths` 是这次 `LogicValue.width` 读数；
  `phase`、`offered`、`accepted`、`completed` 显式记录阶段、请求、接受和完成状态。宽度读数
  属于本次响应证据，不能反向定义规格精度。
- **独立预期**：`model.expected_irq_levels` 只从冻结的合法 `IrqLevels` 身份计算七路 0/1，
  `model.expected_irq_widths` 按设计规格对七路固定要求 1 位；二者都不读取实际输出或实际宽度。
  值比较与宽度比较分别执行，任何一项不匹配都保留为首错，不能缩小比较集合。
- **事务结束**：只有输入/输出值和宽度均已比较且窗口义务已登记后，返回窗口才为
  `completed=True`。`IrqAgent.finish()` 只核对整段历史是否全部观察并比较；正常上下文退出
  自动调用它，异常退出保留原始错误并释放驱动，不自动补响应、复位或填写缺口。未完成历史调用
  `finish()` 必须失败；已结束事务不能继续 `drive`/`hold`。

`tests/test_irq_api.py::test_nmi_0_level_transaction` 仅作为这一公共接口的真实 DUT 冒烟入口；
其余功能模板在后续阶段实现和逐项验收，本阶段不据此声称全部功能已测。

### 退出与残余

- 21 个 `active` 场景的 planned/gap 单元须在真实原生 DUT 上按本规格处置；17 个 `deferred` 场景的 `gap` 单元保持未证明，不得写成 PASS。
- 所有 38 条 FC 仍为 `inferred`/`open`（无 `confirmed` 来源）；硬件通过还需独立合同确认关键判据。
- 主要残余与关闭条件：独立复位/DFT 合同（RESET/RSTVEC/DFT）；TileLink/CHI/一致性合同（L1L2/CHI/L2）；PTW 与 I-MMIO 接口合同（PTW mask/data、i_mmio 固定字段）；RERI/ErrorRecord 寄存器、记录覆盖规则、source 2 注入与 CE/UED/UEC 通知合同（FG-BEU/L2-ERR/INTBUF）；SoC 地址映射（XBAR 完整窗口）；hint 消费者合同（sourceId 高 4 位可观察性）；预取/TLB/PMP 合同；性能事件映射；spec_sink 语义及缺失的 committed 完成观察；L1 port2 A/D-only 约束；`io_l2Miss` 定义。取得对应独立资料后重启任务、重新盘点 basis，再补定向场景与比较；当前不得宣称硬件通过。

```yaml
kind: verification
dut: l2top
behavior_matrix:
- id: M-RESETGEN-FUNC
  scenario: S-RESETGEN
  checkpoint: CK-RESETGEN
  outcome: 功能模式异步置位与3拍释放
  status: planned
- id: M-RESETGEN-DFT
  scenario: S-RESETGEN
  checkpoint: CK-RESETGEN
  outcome: DFT复位模式3拍释放
  status: planned
- id: M-RESETGEN-SCAN
  scenario: S-RESETGEN
  checkpoint: CK-RESETGEN
  outcome: 扫描模式组合旁路
  status: planned
- id: M-RSTVEC-DELAY
  scenario: S-RSTVEC
  checkpoint: CK-RSTVEC
  outcome: 5拍延迟传递
  status: planned
- id: M-RSTVEC-NOCLEAR
  scenario: S-RSTVEC
  checkpoint: CK-RSTVEC
  outcome: 复位注入期间延迟链不清零
  status: planned
- id: M-MSI-VALID
  scenario: S-MSI-STAGE
  checkpoint: CK-MSI-STAGE
  outcome: valid 1拍寄存
  status: planned
- id: M-MSI-BITS
  scenario: S-MSI-STAGE
  checkpoint: CK-MSI-STAGE
  outcome: bits 使能捕获与保持
  status: planned
- id: M-WFI-DELAY
  scenario: S-WFI-STAGE
  checkpoint: CK-WFI-STAGE
  outcome: WFI 1拍寄存
  status: planned
- id: M-CRITERR-RESET
  scenario: S-CRITERR-STAGE
  checkpoint: CK-CRITERR-STAGE
  outcome: 复位值0
  status: planned
- id: M-CRITERR-DELAY
  scenario: S-CRITERR-STAGE
  checkpoint: CK-CRITERR-STAGE
  outcome: 释放后1拍寄存
  status: planned
- id: M-HARTRESET-RESET
  scenario: S-HARTRESET-STAGE
  checkpoint: CK-HARTRESET-STAGE
  outcome: 复位值1
  status: planned
- id: M-HARTRESET-DELAY
  scenario: S-HARTRESET-STAGE
  checkpoint: CK-HARTRESET-STAGE
  outcome: 释放后1拍寄存
  status: planned
- id: M-L3MISS-DELAY
  scenario: S-L3MISS-STAGE
  checkpoint: CK-L3MISS-STAGE
  outcome: l3Miss 1拍寄存
  status: planned
- id: M-CLINT-VALID
  scenario: S-CLINT-STAGE
  checkpoint: CK-CLINT-STAGE
  outcome: valid 复位0与1拍寄存
  status: planned
- id: M-CLINT-BITS
  scenario: S-CLINT-STAGE
  checkpoint: CK-CLINT-STAGE
  outcome: bits 使能捕获与保持
  status: planned
- id: M-TRACE-ENC
  scenario: S-TRACE-ENC
  checkpoint: CK-TRACE-ENC
  outcome: enable/stall 1拍寄存
  status: planned
- id: M-TRACE-VALID
  scenario: S-TRACE-REG
  checkpoint: CK-TRACE-REG
  outcome: groups valid 复位0与1拍寄存
  status: planned
- id: M-TRACE-FIELDS
  scenario: S-TRACE-REG
  checkpoint: CK-TRACE-REG
  outcome: mstatus/iretire/itype 1拍寄存
  status: planned
- id: M-TRACE-G0-CAP
  scenario: S-TRACE-CAPTURE
  checkpoint: CK-TRACE-CAPTURE
  outcome: group0 iaddr/ilastsize/priv 条件捕获与保持
  status: planned
- id: M-TRACE-TRAP
  scenario: S-TRACE-CAPTURE
  checkpoint: CK-TRACE-CAPTURE
  outcome: trap_cause/tval 同拍输入 valid/itype 门控捕获
  status: planned
- id: M-TRACE-G12-CAP
  scenario: S-TRACE-CAPTURE
  checkpoint: CK-TRACE-CAPTURE
  outcome: group1/2 各自 valid 条件捕获与保持
  status: planned
- id: M-TOPPASS-HARTID
  scenario: S-TOPPASS
  checkpoint: CK-TOPPASS
  outcome: hartId 组合直通
  status: planned
- id: M-TOPPASS-MSIACK
  scenario: S-TOPPASS
  checkpoint: CK-TOPPASS
  outcome: msiAck 组合直通
  status: planned
- id: M-TOPPASS-INT
  scenario: S-TOPPASS
  checkpoint: CK-TOPPASS
  outcome: 7路中断组合直通
  status: planned
- id: M-HINT-PASS
  scenario: S-HINT
  checkpoint: CK-HINT
  outcome: valid/isKeyword 同拍直通
  status: planned
- id: M-HINT-TRUNC
  scenario: S-HINT
  checkpoint: CK-HINT
  outcome: sourceId 低4位截断
  status: planned
- id: M-HINT-HIGH4
  scenario: S-HINT
  checkpoint: CK-HINT
  outcome: sourceId 高4位正确性
  status: gap
  reason: 顶层端口仅导出 sourceId[3:0]，高4位不可观察；需 hint 消费者合同确认4位裁剪是否可接受或要求导出全宽。
- id: M-CHI-FLIT-PASS
  scenario: S-CHI-FLIT
  checkpoint: CK-CHI-FLIT
  outcome: tx/rx flit/flitv/flitpend 与 lcrdv 直通
  status: gap
  reason: 缺 CHI 合法序列与协议合同，不能构造合法激励；合同补齐后逐通道核对顶层与 CoupledL2 同拍一致。
- id: M-CHI-FLIT-PROTO
  scenario: S-CHI-FLIT
  checkpoint: CK-CHI-FLIT
  outcome: CHI 通道合法性与 credit 语义
  status: gap
  reason: 缺 CHI 协议合同定义 flit 字段、credit 消耗/返回与完成上界。
- id: M-CHI-CTRL-LINK
  scenario: S-CHI-CTRL
  checkpoint: CK-CHI-CTRL
  outcome: linkactive 请求/应答握手
  status: gap
  reason: 缺 CHI 合同定义 linkactive 合法序列与超时上界。
- id: M-CHI-CTRL-SYSCO
  scenario: S-CHI-CTRL
  checkpoint: CK-CHI-CTRL
  outcome: sysco 请求/应答握手
  status: gap
  reason: 缺 CHI 合同定义 sysco 握手合法序列与完成上界。
- id: M-NODEID-MAP
  scenario: S-NODEID
  checkpoint: CK-NODEID
  outcome: nodeID 对 CHI tx flit 的映射
  status: gap
  reason: 缺 CHI 合同与可观察 node ID 位域；顶层无 nodeID 输出端口，只能经 tx flit 间接观察。
- id: M-L1L2-0-RESP
  scenario: S-L1L2-0
  checkpoint: CK-L1L2-0
  outcome: 每笔已接受 A 唯一 D 响应（归属/次数）
  status: gap
  reason: 缺 TileLink/CHI 合同与响应完成上界，无法确认合法请求与期望响应。
- id: M-L1L2-0-FIELDS
  scenario: S-L1L2-0
  checkpoint: CK-L1L2-0
  outcome: D/B/C 字段与协议握手
  status: gap
  reason: 缺 TileLink 协议合同定义 opcode/param/size/user 语义与 B/C/E 握手规则。
- id: M-L1L2-0-TIMING
  scenario: S-L1L2-0
  checkpoint: CK-L1L2-0
  outcome: 响应完成上界与时序
  status: gap
  reason: 缺协议完成上界与顺序规则合同。
- id: M-L1L2-1-RESP
  scenario: S-L1L2-1
  checkpoint: CK-L1L2-1
  outcome: 每笔已接受 A 唯一 D 响应（归属/次数）
  status: gap
  reason: 缺 TileLink/CHI 合同与响应完成上界，无法确认合法请求与期望响应。
- id: M-L1L2-1-USER
  scenario: S-L1L2-1
  checkpoint: CK-L1L2-1
  outcome: user_alias/user_vaddr/user_needHint 传递
  status: gap
  reason: 缺 TileLink 协议合同定义 user 字段语义与响应完成上界。
- id: M-L1L2-1-TIMING
  scenario: S-L1L2-1
  checkpoint: CK-L1L2-1
  outcome: 响应完成上界与时序
  status: gap
  reason: 缺协议完成上界与顺序规则合同。
- id: M-L1L2-2-RESP
  scenario: S-L1L2-2
  checkpoint: CK-L1L2-2
  outcome: 每笔已接受 A 唯一 D 响应（归属/次数）
  status: gap
  reason: 缺 TileLink 合同与响应完成上界，无法确认合法请求与期望响应。
- id: M-L1L2-2-FIELDS
  scenario: S-L1L2-2
  checkpoint: CK-L1L2-2
  outcome: A/D 字段一致且不对 B/C/E 断言
  status: gap
  reason: 缺 TileLink 协议合同定义 opcode/param/size 语义与端口2 A/D-only 约束。
- id: M-L1L2-2-TIMING
  scenario: S-L1L2-2
  checkpoint: CK-L1L2-2
  outcome: 响应完成上界与时序
  status: gap
  reason: 缺协议完成上界与顺序规则合同。
- id: M-PTW-FORWARD
  scenario: S-PTW-PATH
  checkpoint: CK-PTW-PATH
  outcome: A 字段转发至 fabric in_3
  status: gap
  reason: 缺 PTW/TileLink 合法请求合同。
- id: M-PTW-RESP
  scenario: S-PTW-PATH
  checkpoint: CK-PTW-PATH
  outcome: 每笔 A 唯一 D 响应与完成上界
  status: gap
  reason: 缺 PTW/TileLink 完成上界合同。
- id: M-PTW-MASKDATA
  scenario: S-PTW-PATH
  checkpoint: CK-PTW-PATH
  outcome: mask/data 未转发语义
  status: gap
  reason: 需 PTW 合同确认 PTW 不发起带 mask/data 请求；当前仅结构观察消费者无此端口，不能断言丢弃可接受。
- id: M-IMMIO-CONST
  scenario: S-IMMIO-0
  checkpoint: CK-IMMIO-0
  outcome: 固定字段 opcode=4/size=3/source=0/mask=FF/data=0
  status: planned
- id: M-IMMIO-FIELDS
  scenario: S-IMMIO-0
  checkpoint: CK-IMMIO-0
  outcome: param/address/MM/NC/corrupt 转发一致
  status: planned
- id: M-IMMIO-RESP
  scenario: S-IMMIO-0
  checkpoint: CK-IMMIO-0
  outcome: 每笔 A 恰好一次 D 响应
  status: planned
- id: M-BUFFERS-SRC
  scenario: S-BUFFERS-1
  checkpoint: CK-BUFFERS-1
  outcome: source 4b→5b 零扩展
  status: planned
- id: M-BUFFERS-MEMTYPE
  scenario: S-BUFFERS-1
  checkpoint: CK-BUFFERS-1
  outcome: MM/NC 两次交换净恒等
  status: planned
- id: M-BUFFERS-RESP
  scenario: S-BUFFERS-1
  checkpoint: CK-BUFFERS-1
  outcome: 每请求恰好一次响应且 out_1 响应回到 buffers_out
  status: planned
- id: M-BUFFERS-TIMING
  scenario: S-BUFFERS-1
  checkpoint: CK-BUFFERS-1
  outcome: 缓冲延迟与背压上界
  status: gap
  reason: 缺 TLBuffer 背压/延迟合同；当前仅以候选窗口512拍记录，不判超时。
- id: M-XBAR-OUT0
  scenario: S-XBAR-ROUTE
  checkpoint: CK-XBAR-ROUTE
  outcome: out_0 0x38010000+4KB 窗口路由
  status: planned
- id: M-XBAR-OUT1
  scenario: S-XBAR-ROUTE
  checkpoint: CK-XBAR-ROUTE
  outcome: out_1 0x38022080+128B 窗口路由
  status: planned
- id: M-XBAR-OUT2
  scenario: S-XBAR-ROUTE
  checkpoint: CK-XBAR-ROUTE
  outcome: out_2 前缀窗口路由
  status: planned
- id: M-XBAR-SRC
  scenario: S-XBAR-ROUTE
  checkpoint: CK-XBAR-ROUTE
  outcome: in_0/in_1 source 编码变换
  status: planned
- id: M-XBAR-ADDR
  scenario: S-XBAR-ROUTE
  checkpoint: CK-XBAR-ROUTE
  outcome: out_0/out_1 30b 地址与 out_2 全48b
  status: planned
- id: M-XBAR-MAP
  scenario: S-XBAR-ROUTE
  checkpoint: CK-XBAR-ROUTE
  outcome: 完整地址窗口与互斥译码
  status: gap
  reason: 需 SoC 地址映射合同确认全部 requestAIO 窗口与窗口外行为；当前仅覆盖 RTL 推断窗口。
- id: M-MMIO-BRIDGE-A
  scenario: S-MMIO-BRIDGE
  checkpoint: CK-MMIO-BRIDGE
  outcome: out_2→mmioBridge A 字段保持
  status: planned
- id: M-MMIO-BRIDGE-RESP
  scenario: S-MMIO-BRIDGE
  checkpoint: CK-MMIO-BRIDGE
  outcome: D 响应按 source 返回且恰好一次
  status: planned
- id: M-MMIO-BRIDGE-ERR
  scenario: S-MMIO-BRIDGE
  checkpoint: CK-MMIO-BRIDGE
  outcome: mmioBridge 错误/denied 语义
  status: gap
  reason: 缺 CoupledL2 mmioBridge 合同定义错误与 denied 响应；合同补齐后比较。
- id: M-SPECSINK-CAND
  scenario: S-SPECSINK
  checkpoint: CK-SPECSINK
  outcome: candidate 接受与 ready 时序
  status: gap
  reason: 缺 CustomL1L2Fabric 投机执行合同定义 candidate 接受条件。
- id: M-SPECSINK-RESOLVE
  scenario: S-SPECSINK
  checkpoint: CK-SPECSINK
  outcome: resolve 语义与 id 匹配（无 committed 输出）
  status: gap
  reason: 缺 fabric 合同定义 id 匹配、重复/撤销与 resolve 时序；顶层和 fabric 均无 committed 完成端口。
- id: M-L2-RW-DATA
  scenario: S-L2-RW
  checkpoint: CK-L2-RW
  outcome: 读/写数据与缓存一致性
  status: gap
  reason: 缺缓存一致性/CHI/TileLink 合同与独立内存模型。
- id: M-L2-RW-COMPLETION
  scenario: S-L2-RW
  checkpoint: CK-L2-RW
  outcome: 响应归属/次数/完成上界
  status: gap
  reason: 缺协议完成上界与顺序规则。
- id: M-L2-RW-PROBE
  scenario: S-L2-RW
  checkpoint: CK-L2-RW
  outcome: B/C 探测/释放与写回/替换
  status: gap
  reason: 缺一致性合同定义探测/释放/写回语义。
- id: M-L2-ERR-ROUTE
  scenario: S-L2-ERR
  checkpoint: CK-L2-ERR
  outcome: CoupledL2 error 到 RERI source 2 与 record 4
  status: gap
  reason: 缺 CoupledL2 错误注入合同，无法在合法条件下产生可上报 ECC 错误；顶层无直接 error_valid 端口。
- id: M-L2-ERR-ADDR
  scenario: S-L2-ERR
  checkpoint: CK-L2-ERR
  outcome: 46b→48b 零扩展地址与 severity=UEC 捕获
  status: gap
  reason: 需错误注入与 RERI/ErrorRecord 合同确认上报时机；高 2 位恒 0 已由结构证明，动态捕获仍未验证。
- id: M-L2-MISS-REG
  scenario: S-L2-MISS
  checkpoint: CK-L2-MISS
  outcome: io_l2Miss 为 slice 或的1拍寄存
  status: gap
  reason: 需 CoupledL2 微架构合同定义 miss 判定与可制造的 hit/miss 场景；当前无法建立独立预期。
- id: M-L2-MISS-INIT
  scenario: S-L2-MISS
  checkpoint: CK-L2-MISS
  outcome: 复位后首事件前无复位初值
  status: gap
  reason: 无复位寄存器初值不确定，需合同定义复位后行为与有效观察窗口。
- id: M-BEU-ERR-RESET
  scenario: S-BEU-ERR
  checkpoint: CK-BEU-ERR
  outcome: RERI record 复位值（control ELSE=1，status/address/timestamp=0）
  status: gap
  reason: 无独立 RERI/ErrorRecord 合同确认各字段复位语义；当前仅由 RTL 推断且可经 xbar out_0 读回观察。
- id: M-BEU-ERR-PRIO
  scenario: S-BEU-ERR
  checkpoint: CK-BEU-ERR
  outcome: source 0/1/3 与 errorSource→record 0/1/2/3/6/7
  status: gap
  reason: 无独立 RERI 合同确认 source→record 映射；record 5 没有硬件事件输入，不能注入。
- id: M-BEU-ERR-ACCRUED
  scenario: S-BEU-ERR
  checkpoint: CK-BEU-ERR
  outcome: severity 0/1/2/3 与记录有效/覆盖规则
  status: gap
  reason: 无独立 RERI 合同确认 CE/UED/UEC 编码、status V 更新及有效记录覆盖优先级。
- id: M-BEU-ERR-INT
  scenario: S-BEU-ERR
  checkpoint: CK-BEU-ERR
  outcome: CE/UED extern 组合输出与 UEC NMI 经 IntBuffer 1 拍
  status: gap
  reason: 无独立 RERI/中断合同确认通知条件、极性与两路消费者义务。
- id: M-BEU-ERR-L2INJ
  scenario: S-BEU-ERR
  checkpoint: CK-BEU-ERR
  outcome: CoupledL2 source 2→record 4 与 UEC 通知
  status: gap
  reason: 缺 CoupledL2 错误注入合同，无法在合法条件下产生 source 2 事件；合同补齐后比较 severity=UEC、地址零扩展和 record 4。
- id: M-BEU-REG-RW
  scenario: S-BEU-REG
  checkpoint: CK-BEU-REG
  outcome: header 与 record 0..7 稀疏寄存器读写及 Get 返回 opcode=1
  status: gap
  reason: 无独立 RERI/ErrorRecord 合同确认 header/record 偏移、读写规则与 Get 响应；不能沿用旧 BEU 8 字映射。
- id: M-BEU-REG-MASK
  scenario: S-BEU-REG
  checkpoint: CK-BEU-REG
  outcome: byte mask 写、D ready 背压与固定响应字段
  status: gap
  reason: 无独立 RERI 合同确认 byte mask、A ready/D ready 与 TLBuffer_16 固定字段语义。
- id: M-BEU-REG-OOB
  scenario: S-BEU-REG
  checkpoint: CK-BEU-REG
  outcome: 未映射偏移、+0x18/+0x20 与 record 5 的读 0/写无效
  status: gap
  reason: 无独立 RERI 合同确认未映射字和保留字段行为；由 RTL 推断，不据其宣告正确性。
- id: M-INTBUF-RESET
  scenario: S-INTBUF
  checkpoint: CK-INTBUF
  outcome: IntBuffer 复位值 0
  status: gap
  reason: 无独立 RERI/中断接口合同确认 NMI 复位值；由 RTL 推断。
- id: M-INTBUF-LOCAL
  scenario: S-INTBUF
  checkpoint: CK-INTBUF
  outcome: UEC NMI 经 IntBuffer 1 拍寄存 0→1→0
  status: gap
  reason: 无独立 RERI 通知合同确认 UEC→NMI 的条件与极性；由 RTL 推断。
- id: M-INTBUF-GLOBAL
  scenario: S-INTBUF
  checkpoint: CK-INTBUF
  outcome: CE/UED extern 组合输出与 UEC NMI 独立
  status: gap
  reason: 无独立 RERI/中断合同确认 CE/UED→extern_interrupt 的映射和组合时序；不能沿用旧 BEU global/local 语义。
- id: M-PF-CTRL-EN
  scenario: S-PF-CTRL
  checkpoint: CK-PF-CTRL
  outcome: 5个使能对预取行为的影响
  status: gap
  reason: 缺预取合同定义各使能语义与可观察效果。
- id: M-PF-CTRL-LAT
  scenario: S-PF-CTRL
  checkpoint: CK-PF-CTRL
  outcome: l2_pf_delay_latency 单位与效果
  status: gap
  reason: 缺预取合同定义延迟单位与可观察效果。
- id: M-PF-RECV-ACCEPT
  scenario: S-PF-RECV
  checkpoint: CK-PF-RECV
  outcome: 预取接收接受条件与重复/丢弃规则
  status: gap
  reason: 缺预取合同；接口无 ready，不能默认已接受。
- id: M-PF-RECV-EFFECT
  scenario: S-PF-RECV
  checkpoint: CK-PF-RECV
  outcome: 预取接收的可观察副作用
  status: gap
  reason: 缺预取合同定义可观察副作用与完成判据。
- id: M-PF-FDBK-MAP
  scenario: S-PF-FDBK
  checkpoint: CK-PF-FDBK
  outcome: 四路 degree 编码/更新条件
  status: gap
  reason: 缺预取合同定义反馈编码与更新条件。
- id: M-PF-FDBK-PASS
  scenario: S-PF-FDBK
  checkpoint: CK-PF-FDBK
  outcome: 顶层与 CoupledL2 同拍直通
  status: gap
  reason: 需预取合同产生合法反馈事件；当前仅能观察静态值，不能形成有效预期。
- id: M-TLB-REQ
  scenario: S-TLB-IF
  checkpoint: CK-TLB-IF
  outcome: TLB 请求字段与 fromHwPrefetch
  status: gap
  reason: 缺 TLB/PMP 合同定义请求字段与合法序列；顶层 fromHwPrefetch 对应 CoupledL2 isPrefetch。
- id: M-TLB-RESP
  scenario: S-TLB-IF
  checkpoint: CK-TLB-IF
  outcome: TLB 应答 miss/excp/paddr/pbmt_0 语义
  status: gap
  reason: 缺 TLB 合同定义应答字段、异常组合与重试规则；pbmt_0 对应 CoupledL2 pbmt。
- id: M-TLB-PMP
  scenario: S-TLB-IF
  checkpoint: CK-TLB-IF
  outcome: pmp_resp ld/mmio 语义
  status: gap
  reason: 缺 PMP 合同定义权限拒绝与应答语义。
- id: M-DFT-FUNC
  scenario: S-DFT-SRAM
  checkpoint: CK-DFT-SRAM
  outcome: 功能模式非激活不干扰基线
  status: gap
  reason: 需先建立合法 L2 读写与响应 oracle（FC-L2-RW 合同缺失）。
- id: M-DFT-MODE
  scenario: S-DFT-SRAM
  checkpoint: CK-DFT-SRAM
  outcome: DFT SRAM/时钟门控测试模式
  status: gap
  reason: 缺 DFT 合同定义合法测试序列与可观察效果。
- id: M-PERF-CONST-IDLE
  scenario: S-PERF-CONST
  checkpoint: CK-PERF-CONST
  outcome: 空闲状态4路恒0
  status: planned
- id: M-PERF-CONST-ACTIVE
  scenario: S-PERF-CONST
  checkpoint: CK-PERF-CONST
  outcome: 可合法驱动活动下4路恒0
  status: planned
- id: M-PERF-CONST-ERR
  scenario: S-PERF-CONST
  checkpoint: CK-PERF-CONST
  outcome: L2错误事件下4路恒0
  status: gap
  reason: L2 错误注入合同缺失，无法在合法条件下产生错误事件；当前仅在空闲与可合法驱动的外部输入活动下核对恒0。
- id: M-PERF-EVENTS-MAP
  scenario: S-PERF-EVENTS
  checkpoint: CK-PERF-EVENTS
  outcome: 64路事件映射与计数规则
  status: gap
  reason: 缺性能监控合同定义事件映射、计数/清零与溢出行为。
- id: M-PERF-EVENTS-PASS
  scenario: S-PERF-EVENTS
  checkpoint: CK-PERF-EVENTS
  outcome: 顶层与 CoupledL2 同拍直通
  status: gap
  reason: 需性能合同产生可触发事件并核对非X/Z；当前无合法事件定义。
scenarios:
- id: S-RESETGEN
  requirement: FC-RESETGEN
  stimulus: 外部复位控制器（producer）在功能模式（io_dft_reset_mode=0,io_dft_reset_scan_mode=0）下异步拉高 reset 并保持≥2拍后撤销，连续观察≥6个 clock 上升沿；随后在 io_dft_reset_mode=1,scan=0 下将 io_dft_reset_lgc_rst_n 拉低再释放；再在 io_dft_reset_scan_mode=1 下翻转 io_dft_reset_lgc_rst_n。每段后由 consumer 在 clock 上升沿采样 reset_core 与内层带复位输出 auto_inner_intBuffer_out_0。
  expected: 功能模式：reset=1 时 reset_core=1；撤销后第1、2个上升沿仍为1，第3个上升沿生效后为0。DFT模式(mode=1,scan=0)：复位源为~io_dft_reset_lgc_rst_n，释放滞后3拍。scan模式(scan=1)：reset_core==~io_dft_reset_lgc_rst_n 组合旁路。reset_core 与内部 _resetGen_o_reset 同相；复位期间 auto_inner_intBuffer_out_0=0。
  oracle: RTL 推断的 ResetGen 时序模型（inputs/rtl/ResetGen.sv L55-L83、inputs/rtl/L2Top.sv L2336-L2343,L2423）；basis=inferred，待独立复位/DFT合同确认。
  completion: 三种模式各覆盖异步置位与≥4拍释放观察（总≥18拍）；reset_core 与内层复位值逐拍比较；不把 inferred 模型宣称为已确认。
  status: active
- id: S-RSTVEC
  requirement: FC-RSTVEC
  stimulus: 复位释放后 producer 连续8拍向 io_reset_vector_fromTile 驱动互异48位值 A0..A7；在 A3 拍附近施加一次内部复位；释放后再驱动5拍新值，consumer 在后续 clock 上升沿采样 io_reset_vector_toCore。
  expected: io_reset_vector_toCore(T+5)==io_reset_vector_fromTile(T)；内部复位注入期间及释放后延迟链保持已驱动历史、不被强制清零；复位释放后前5拍输出不直接断言为0。
  oracle: RTL 推断的5级移位寄存器模型（inputs/rtl/DelayN_242.sv L52-L88、inputs/rtl/L2Top.sv L2323-L2327）；basis=inferred。
  completion: 总观察≥12拍；≥3个互异值完成5拍延迟传递；一次复位注入不破坏流水；前5拍前导区不比较。
  status: active
- id: S-MSI-STAGE
  requirement: FC-MSI-STAGE
  stimulus: 复位释放后 producer 连续8拍驱动 (valid=1,bits=A),(1,B),(0,C),(0,D),(1,E),(0,F),(1,G),(0,H) 到 io_msiInfo_fromTile_*。
  expected: io_msiInfo_toCore_valid(T+1)==fromTile_valid(T)；bits(T+1)==fromTile_valid(T)?fromTile_bits(T):bits(T)（保持上一值）；首次驱动前不比较无复位初值。
  oracle: RTL 推断的1拍使能寄存模型（inputs/rtl/L2Top.sv L932-L933,L963-L965,L2352-L2353）；basis=inferred。
  completion: 观察8拍覆盖 valid=1 更新、连续 valid=0 保持与再次更新；不比较首次驱动前初值。
  status: active
- id: S-WFI-STAGE
  requirement: FC-WFI-STAGE
  stimulus: 复位释放后 producer 驱动 io_cpu_wfi_fromCore 序列 0→1→1→0→1→0→1→0，共8拍。
  expected: io_cpu_wfi_toTile(T+1)==io_cpu_wfi_fromCore(T)；首次驱动前不比较无复位初值。
  oracle: RTL 推断的1拍寄存模型（inputs/rtl/L2Top.sv L934-L935,L966,L2355）；basis=inferred。
  completion: 观察8拍覆盖 0→1→0 与连续保持。
  status: active
- id: S-CRITERR-STAGE
  requirement: FC-CRITERR-STAGE
  stimulus: 内部复位有效时保持2拍观察输出；释放后驱动 io_cpu_critical_error_fromCore 序列 0→1→1→0→1→0，共7拍。
  expected: 复位有效时 io_cpu_critical_error_toTile=0；释放后 toTile(T+1)==fromCore(T)。
  oracle: RTL 推断的1拍寄存+复位值0模型（inputs/rtl/L2Top.sv L936-L938,L1015-L1017,L1024,L2356）；basis=inferred。
  completion: 覆盖复位值0、复位后首次更新与0→1→0转换，观察7拍。
  status: active
- id: S-HARTRESET-STAGE
  requirement: FC-HARTRESET-STAGE
  stimulus: 内部复位有效时保持2拍观察输出；释放后驱动 io_hartIsInReset_resetInFrontend 序列 0→1→0→0→1→0，共7拍。
  expected: 复位有效时 io_hartIsInReset_toTile=1；释放后 toTile(T+1)==resetInFrontend(T)。
  oracle: RTL 推断的1拍寄存+复位值1模型（inputs/rtl/L2Top.sv L961,L1015-L1021,L1031,L2357）；basis=inferred。
  completion: 覆盖复位值1、1→0与0→1转换，观察7拍。
  status: active
- id: S-L3MISS-STAGE
  requirement: FC-L3MISS-STAGE
  stimulus: 复位释放后驱动 io_l3Miss_fromTile 序列 0→1→1→0→1→0→1→0，共8拍。
  expected: io_l3Miss_toCore(T+1)==io_l3Miss_fromTile(T)；首次驱动前不比较无复位初值。
  oracle: RTL 推断的1拍寄存模型（inputs/rtl/L2Top.sv L939,L967,L2400）；basis=inferred。
  completion: 观察8拍覆盖 0→1→0 与连续保持。
  status: active
- id: S-CLINT-STAGE
  requirement: FC-CLINT-STAGE
  stimulus: 内部复位有效时观察 valid 2拍；释放后向 io_clintTime_fromTile 驱动 (valid=1,bits=A),(0,B),(1,C),(0,D),(1,E),(0,F)，共7拍。
  expected: 复位有效时 io_clintTime_toCore_valid=0；释放后 valid(T+1)==fromTile_valid(T)；bits(T+1)==fromTile_valid(T)?fromTile_bits(T):bits(T)。
  oracle: RTL 推断的 DelayNWithValid_167 模型（inputs/rtl/DelayNWithValid_167.sv L55-L91、inputs/rtl/L2Top.sv L2328-L2335）；basis=inferred。
  completion: 覆盖复位值、valid=1捕获与valid=0保持，观察7拍。
  status: active
- id: S-TRACE-ENC
  requirement: FC-TRACE-ENC
  stimulus: 复位释放后驱动 toTile_fromEncoder_{enable,stall} 的 00→01→10→11→00→10，共6拍。
  expected: fromCore_fromEncoder_{enable,stall}(T+1)==toTile_fromEncoder_{enable,stall}(T)；首次驱动前不比较无复位初值。
  oracle: RTL 推断的1拍寄存模型（inputs/rtl/L2Top.sv L940-L941,L968-L971,L2358-L2361）；basis=inferred。
  completion: 覆盖4种输入组合，观察7拍。
  status: active
- id: S-TRACE-REG
  requirement: FC-TRACE-REG
  stimulus: 内部复位有效时观察 groups_{0,1,2}_valid；释放后连续10拍驱动 mstatus 与 groups_{0,1,2}_{valid,iretire,itype} 为互异值，覆盖三组 valid 独立变化与
    itype 取值0/1/2/3。
  expected: groups valid 复位为0；释放后 mstatus、iretire、itype、valid 均为输入1拍寄存，out(T+1)==in(T)；无复位字段首次驱动前不比较。
  oracle: RTL 推断的1拍寄存模型（inputs/rtl/L2Top.sv L945-L958,L988-L1013,L1015-L1030,L2364-L2399）；basis=inferred。
  completion: 覆盖三组 valid 的0/1与 itype 变化，观察10拍。
  status: active
- id: S-TRACE-CAPTURE
  requirement: FC-TRACE-CAPTURE
  stimulus: 复位释放后先在各 valid=1 条件下给 iaddr/ilastsize/priv/trap 写入确定初值，再按序列覆盖：groups_0_valid=0 时改输入应保持；同拍输入 groups_0_valid=1 且
    groups_0_bits_itype=0/3 时检查 iaddr/ilastsize/priv 捕获与 trap 不捕获；同拍输入 valid=1 且 itype=1/2 时检查 trap_cause/tval 捕获（使用同拍输入 valid/itype，不是已寄存的
    toTile 输出）；groups_1/2 在 valid=0/1 时检查各自 iaddr/ilastsize；总计≥18拍。
  expected: 捕获条件成立时 out(T+1)==in(T)，不成立时 out(T+1)==out(T)；trap_cause/tval 仅在输入 groups_0_valid=1 且 itype∈{1,2} 时捕获。
  oracle: RTL 推断的条件捕获模型（inputs/rtl/L2Top.sv L942-L950,L972-L1003,L2362-L2363,L2366-L2369,L2372-L2379,L2382-L2389,L2392-L2399）；basis=inferred。
  completion: 覆盖每组 valid=0/1、itype=1/2/其他及 trap 不捕获条件，观察≥18拍；无复位字段先经一次有效捕获建立确定初值。
  status: active
- id: S-TOPPASS
  requirement: FC-TOPPASS
  stimulus: 复位释放后驱动 io_hartId_fromTile 为3个互异64位值、io_msiAck_fromCore 交替0/1，并逐一翻转 nmi_{0,1}、plic_{0,1}_0、debug_0、clint_{0,1}
    每路输入0/1，共≥10拍。
  expected: 同拍 out==in：io_hartId_toCore、io_msiAck_toTile 与全部 auto_inner_{nmi,plic,debug,clint}_int_out_* 逐字段逐位相等，无延迟、反相或通道错接。
  oracle: RTL 推断的组合直通模型（inputs/rtl/L2Top.sv L912,L931,L2344-L2354）；basis=inferred。
  completion: 覆盖7路中断各一次翻转、msiAck 0/1与3个 hartId 值，观察≥10拍。
  status: active
- id: S-HINT
  requirement: FC-HINT
  stimulus: 在合法 L2 操作产生 hint 的序列下，令 CoupledL2 内部 sourceId 覆盖高4位非零、低4位变化的≥4组值，并让 valid 与 isKeyword 取0/1；两路 hint 均覆盖。
  expected: valid、isKeyword 与 CoupledL2 输出同拍相等；sourceId==内部 sourceId[3:0]；高4位在顶层不可观察。
  oracle: RTL 推断的直通+截断模型（inputs/rtl/L2Top.sv L1869-L1874,L2417-L2418；inputs/rtl/CoupledL2.sv L247-L252,L5944-L5945）；basis=inferred，高4位缺观察。
  completion: 两路 hint 各覆盖 valid=0/1 与高4位非零样本；有界观察窗口8拍；高4位正确性保留 gap，不判通道缺失。
  status: active
- id: S-CHI-FLIT
  requirement: FC-CHI-FLIT
  stimulus: 需按 CHI 协议合同构造合法 rx rsp/dat/snp 序列并接收 tx req/rsp/dat；当前无独立 CHI 合同，无法定义合法 flit 字段、flitv/flitpend 与 lcrdv 时序，因此不驱动非法探针。
  expected: 待 CHI 合同确认；候选观察为 tx/rx flit/flitv/flitpend 与 tx/rx lcrdv 顶层与 CoupledL2 同拍直通，协议合法性与 credit 语义待合同。
  oracle: 无独立 CHI 合同；仅可作 RTL 直通观察，不足以定义协议预期。
  completion: 取得 CHI 合同与合法序列后，三类 tx 与三类 rx 各完成≥1次传输并在候选窗口256拍内比较；当前不声称已测。
  status: deferred
  reason: CHI 协议合同缺失：合法 flit 序列、字段语义、credit 消耗/返回与完成上界未定义。
- id: S-CHI-CTRL
  requirement: FC-CHI-CTRL
  stimulus: 需按 CHI link 协商合同驱动 rxsactive、syscoack、tx_linkactiveack、rx_linkactivereq 并观察 txsactive、syscoreq、tx_linkactivereq、rx_linkactiveack；当前合法序列与超时上界未定义。
  expected: 待 CHI 合同确认；候选为 link up/down 与一次完整 sysco 请求/应答握手顺序。
  oracle: 无独立 CHI linkactive/sysco 状态机合同。
  completion: 合同补齐后覆盖 linkactive 升/降与一次完整 sysco 握手；候选窗口256拍内未完成记为未决。
  status: deferred
  reason: CHI 协议合同缺失：linkactive 与 sysco 合法序列及完成上界未定义。
- id: S-NODEID
  requirement: FC-NODEID
  stimulus: 需在合法 CHI 事务中令 io_nodeID 取 0、1、0x7FF 等合法值并观察 tx flit；当前缺 CHI 合同与可观察 node ID 位域。
  expected: 待 CHI 合同定义 node ID 位域、编码方式（原样透传或重编码）与合法值域；顶层无 nodeID 输出端口。
  oracle: 无独立 CHI 合同；nodeID 编码无法从顶层端口直接观测。
  completion: 合同补齐后记录三组 io_nodeID 下 tx flit 的候选映射并逐字段核对；当前保留未测。
  status: deferred
  reason: 缺 CHI 合同与可观察 node ID 位域；顶层无 nodeID 输出端口。
- id: S-L1L2-0
  requirement: FC-L1L2-0
  stimulus: 需按 TileLink-C/CHI 协议合同从 auto_inner_l1_l2_fabric_in_0 发起合法 A 请求（Get/Put 等 opcode、size/address/source）并返回 B/C/D/E；当前无独立协议合同与完成上界，不能确认合法激励全集。
  expected: 待合同确认；候选：每个已接受 A 恰好得到一个对应 D，source/opcode/param/size/address/data/denied/corrupt 一致，无丢失/重复/错误顺序；B/C/E 按协议握手；完成上界待定。
  oracle: 无独立 TileLink/CHI/一致性合同；需独立内存模型。
  completion: 合同补齐后覆盖≥3 opcode、2 size、背压与多请求交错，在约定上界内逐身份对账；当前保留未测。
  status: deferred
  reason: TileLink/CHI 协议与缓存一致性合同缺失，合法请求域、响应完成上界与顺序规则未定义。
- id: S-L1L2-1
  requirement: FC-L1L2-1
  stimulus: 需按 TileLink-C/CHI 协议合同从 auto_inner_l1_l2_fabric_in_1 发起合法 A 请求，覆盖 user_alias、user_vaddr、user_needHint 取不同值，opcode/size/address/source
    变化，并对 D ready 施加背压与多请求交错；当前无独立协议合同。
  expected: 待合同确认；候选：每个已接受 A 得到唯一 D 响应，user 字段按协议传递，B/C/E 握手正确且无丢失/重复；完成上界待定。
  oracle: 无独立 TileLink/CHI/一致性合同；需独立内存模型。
  completion: 合同补齐后覆盖 user 字段变化、背压与≥2个交错请求，在约定上界内逐身份对账；当前保留未测。
  status: deferred
  reason: TileLink/CHI 协议与缓存一致性合同缺失，user 字段语义与响应完成上界未定义。
- id: S-L1L2-2
  requirement: FC-L1L2-2
  stimulus: 需按 TileLink 协议合同从 auto_inner_l1_l2_fabric_in_2 发起合法 A 请求（仅 A/D 端口），覆盖多种 opcode/size/address/source，并对 D ready
    施加背压；当前无独立协议合同。
  expected: 待合同确认；候选：每个已接受 A 请求得到唯一 D 响应，字段一致，无丢失/重复；该端口不存在 B/C/E，不对其做断言。
  oracle: 无独立 TileLink/CHI/一致性合同；需独立内存模型。
  completion: 合同补齐后覆盖≥3 opcode、2 size 与背压恢复，在约定上界内逐身份对账；当前保留未测。
  status: deferred
  reason: TileLink 协议与缓存一致性合同缺失，端口2仅A/D约束与响应完成上界未定义。
- id: S-PTW-PATH
  requirement: FC-PTW-PATH
  stimulus: 需 PTW/TileLink 合同确认合法 PTW A 请求（尤其是否携带 mask/data）及完成上界；当前不驱动可能非法的 mask/data 探针。
  expected: 候选：opcode/param/size/source/address/reqSource/corrupt 原样到达 fabric in_3；mask/data 未连接；每笔已接受 A 得到一个 D；完成上界待定。
  oracle: 无独立 PTW/TileLink 合同；mask/data 丢弃仅有结构观察（fabric in_3 无该端口）。
  completion: 合同补齐后覆盖背压与连续2请求，在候选窗口512拍内比较；当前保留未测。
  status: deferred
  reason: PTW/TileLink 合同缺失：合法请求域（是否带 mask/data）与响应完成上界未定义。
- id: S-IMMIO-0
  requirement: FC-IMMIO-0
  stimulus: 复位释放后 producer 从 auto_inner_i_mmio_buffer_in 发起 A 请求，param/address/user_memPageType_NC/user_memBackType_MM/corrupt 取不同值；consumer 对 D ready 施加背压并覆盖≥2个连续请求；在 TLBuffer_11 进入 xbar in_0 的 A 通道采样实际字段。
  expected: 进入 xbar in_0 的 A 固定为 opcode=4'h4(Get)、size=2'h3(8B)、source=1'h0、mask=8'hFF、data=64'h0；param/address/MM/NC/corrupt 与输入一致；D 响应经同一缓冲返回顶层，每笔已接受 A 恰好一次响应。
  oracle: RTL 推断的 I-MMIO 固定字段与 TLBuffer_11 模型（inputs/rtl/L2Top.sv L1614-L1661；inputs/rtl/TLBuffer_11.sv L51-L102）；basis=inferred，固定字段是否符合 I-MMIO 合同待确认。
  completion: 覆盖背压、≥2组地址/user 属性与≥2个连续请求；在候选窗口256拍内核对固定字段与响应次数；固定字段合同确认前保留 inferred 残余。
  status: active
- id: S-BUFFERS-1
  requirement: FC-BUFFERS-1
  stimulus: 复位释放后 producer 从 auto_inner_buffers_in 发起合法 64 位 A 请求，地址分别命中 xbar out_0/out_1/out_2；MM/NC 覆盖 00/01/10/11；consumer 对 D ready 施加背压；在 buffers_3/buffers_2、xbar in_1/out_1 与 buffers_5 的 valid&&ready 沿采样 payload。
  expected: source 4b 进入 xbar in_1 时零扩展为 5b（高位0）；MM/NC 经 buffers_3 入口与 xbar in_1 入口两次交换后净恒等；每请求恰好一次响应；路由到 out_1 的响应出现在 auto_inner_buffers_out。
  oracle: RTL 推断的 buffers/TLXbar 连线与位宽模型（inputs/rtl/L2Top.sv L1422-L1530,L2043-L2274；inputs/rtl/TLBuffer_7.sv L51-L102；inputs/rtl/TLBuffer_16.sv L47-L94）；basis=inferred。
  completion: 覆盖4组 MM/NC、3个出口与背压恢复；候选窗口512拍内逐身份对账；缓冲延迟上界待合同。
  status: active
- id: S-XBAR-ROUTE
  requirement: FC-XBAR-ROUTE
  stimulus: 复位释放后 producer 分别从 auto_in_0(I-MMIO) 与 auto_in_1(buffers_in) 发起覆盖 out_0(0x38010000+4KB)、out_1(0x38022080+128B)、out_2(低地址及 TLXbar_5 前缀窗口) 的请求，含窗口边界与窗口外地址；consumer 对各出口 ready 施加背压，并在 valid&&ready 沿采样 payload。
  expected: requestAIO_x_0→out_0、x_1→out_1、x_2→out_2，同一请求仅命中一个出口；in_0 source[4:0]={4'h8,in_source[0]}，in_1 source[4:0]={1'b0,in_source[3:0]}；out_0/out_1 address==输入 address[29:0]，out_2 保留完整48b；响应按 source 返回发起端口，每请求恰好一次。
  oracle: RTL 推断的 TLXbar_5 地址译码与位宽变换模型（inputs/rtl/TLXbar_5.sv L168-L309,L611-L758；inputs/rtl/L2Top.sv L1422-L1530,L1995-L2322）；basis=inferred。
  completion: 覆盖三类出口、两入口、窗口边界与背压；候选窗口512拍内对账；全部地址窗口需独立地址映射合同确认。
  status: active
- id: S-MMIO-BRIDGE
  requirement: FC-MMIO-BRIDGE
  stimulus: 复位释放后 producer 发起命中 xbar out_2 的请求（如 i_mmio 固定 Get 与 buffers_in 64位事务），覆盖不同 opcode/size/source/mask/data 与 MM/NC；consumer 对 CoupledL2 mmioBridge ready 施加背压，并在 A/D valid&&ready 沿采样字段。
  expected: xbar out_2→CoupledL2.auto_mmioBridge_mmio_in A 通道字段（opcode/param/size/source/address/MM/NC/mask/data/corrupt）保持；D 响应经 TLBuffer_18 按 source 返回，每请求恰好一次。错误/denied 语义待合同。
  oracle: RTL 推断的 TLBuffer_18 直通模型（inputs/rtl/L2Top.sv L1668-L1692,L2275-L2322；inputs/rtl/TLBuffer_18.sv L51-L102）；basis=inferred。
  completion: 覆盖背压、连续请求与 MM/NC 变化；候选窗口512拍内核对 A 字段保持与响应次数；错误/denied 语义保留 gap。
  status: active
- id: S-SPECSINK
  requirement: FC-SPECSINK
  stimulus: 需按 CustomL1L2Fabric 合同提交3路 candidate（id 互异，覆盖不同 vaddr/paddr/grow/alias/channel），再按 id 发起 resolve（commit=0/1）；producer 驱动顶层 candidate/resolve 端口，consumer 只能观察 candidate ready 与 resolve 输入侧/实例侧连接，当前不存在 committed 输出。当前缺合同，不能确认合法序列。
  expected: 待 fabric 合同定义 candidate 接受条件、id 匹配、重复/撤销处理与 resolve 时序；由于顶层和 fabric 均无 committed 端口，不能从现有端口确认提交完成语义。
  oracle: 无独立 CustomL1L2Fabric 合同；committed 完成观察缺失。
  completion: 合同补齐并提供可观察完成点后，记录3路 candidate/resolve 的有界窗口256拍行为并逐 id 判定；当前保留未测。
  status: deferred
  reason: 缺 CustomL1L2Fabric 投机执行合同：candidate 接受条件、id 匹配、重复/撤销与 resolve 时序未定义；当前无 committed 完成输出。
- id: S-L2-RW
  requirement: FC-L2-RW
  stimulus: 需通过 L1 三端口发起合法读/写/原子/探测事务并在 CHI 侧模拟合法内存响应，覆盖命中、未命中、写回、替换与多请求交错；当前缺一致性/CHI/TileLink 合同与内存模型。
  expected: 待合同确认；当前仅能执行单个读/写作为连通性探针，不能形成命中/未命中/写回/替换的独立预期。
  oracle: 无独立缓存一致性/CHI/TileLink 合同与内存模型。
  completion: 合同与参考模型就绪后覆盖命中/未命中/写回/替换/探测并逐拍比较；候选窗口1024拍；当前不声称已测。
  status: deferred
  reason: 缺缓存一致性/CHI/TileLink 合同、内存模型与完成上界。
- id: S-L2-ERR
  requirement: FC-L2-ERR
  stimulus: 需在合法条件下向 CoupledL2 注入可上报 ECC 错误，由 producer 在内部探针观察 io_error_valid/io_error_address，并由 consumer 经 xbar out_0 读回 RERI record 4 与通知；当前缺错误注入合同且顶层无直接 error_valid 端口。
  expected: 待合同确认；候选：error_valid 有效时 L2Top 以 severity=2'b11(UEC)、errorPaddr={2'h0,io_error_address} 驱动 RERI source 2，RERI 在后续上升沿写入 record 4，status/address/timestamp 按 ErrorRecord 规则更新，UEC notification 经 IntBuffer 延后 1 拍。
  oracle: 无独立错误注入与 RERI/ErrorRecord 合同；仅可按 inputs/rtl/RERIErrorAdapter.sv L48-L50,L87-L92 与 ErrorRecord 模块作 RTL 推断。
  completion: 合同补齐后记录一次可产生的 source 2 事件并按拍比较 record 4 与通知；当前保留未测，不沿用旧 BEU l2 通道预期。
  status: deferred
  reason: 缺 CoupledL2 错误注入合同，无法在合法条件下产生可上报 ECC 错误；RERI/ErrorRecord 独立语义亦未确认。
- id: S-L2-MISS
  requirement: FC-L2-MISS
  stimulus: 复位释放后需先运行≥1拍建立无复位寄存器确定值，再制造已知 hit 与 miss 场景并逐拍观察 io_l2Miss；当前 miss 判定规则与合法 L2 请求合同缺失。
  expected: 待 CoupledL2 微架构合同定义 miss 判定规则与可见时刻；候选 io_l2Miss(T+1)==OR(slice_io_l2Miss(T))。
  oracle: 无独立 CoupledL2 微架构合同；io_l2Miss 为无复位寄存器。
  completion: 合同补齐后覆盖≥1次 hit 与≥1次 miss 并逐拍比较；当前不以初值0作为通过依据。
  status: deferred
  reason: 需 CoupledL2 微架构合同定义 miss 判定与可制造的 hit/miss 场景；当前无法建立独立预期。
- id: S-BEU-ERR
  requirement: FC-BEU-ERR
  stimulus: 复位释放后，producer 分别驱动顶层 io_reri_errors_source_{0,1,3}_{valid,errorPaddr,severity,errorSource}，覆盖 errorSource=0/1、severity=0/1/2/3 与不同 errorPaddr；source 2 仅可由 CoupledL2 内部事件产生，当前注入合同缺失。consumer 在事件后的 clock 上升沿经 xbar out_0 读回 header/record 0..7 的 control/status/address/timestamp，并逐拍采样 auto_inner_reri_extern_interrupt_source_out_0、auto_inner_intBuffer_out_0 与内部 io_nmi/io_extern_interrupt 探针。
  expected: RERIErrorAdapter 按 source/errorSource 映射：source 0 的 errorSource=1/0→record 0/1，source 1 的 1/0→record 2/3，source 2→record 4，source 3 的 0/1→record 6/7，record 5 无硬件事件输入；severity=0 不产生事件，1/2/3 分别对应 CE/UED/UEC。记录 control 复位 ELSE=1、其余位=0，status/address/timestamp 复位为 0；有效事件按记录无效或新 severity 更高且控制允许的规则写入 status V，并置 address/timestamp。CE/UED 通知组合驱动 io_extern_interrupt，UEC 通知经 IntBuffer 延后 1 拍驱动 io_nmi；精确 CE informational 条件与覆盖优先级仍为 RTL 推断。
  oracle: RTL 推断的 RERIErrorAdapter/ErrorRecordInterface/ErrorRecordInfo/IntBuffer 模型（inputs/rtl/RERIErrorAdapter.sv L28-L109；inputs/rtl/ErrorRecordInterface.sv L144-L401；inputs/rtl/ErrorRecordInfo.sv L102-L379；inputs/rtl/IntBuffer.sv L53-L80；inputs/rtl/L2Top.sv L1531-L1565,L1662-L1667）；basis=inferred/open，待独立 RERI/ErrorRecord 合同确认。
  completion: 覆盖 source 0/1/3 全部 record 映射、errorSource 0/1、severity 0..3、记录复位值与一次覆盖/保持、CE/UED extern 与 UEC NMI 的独立变化；每个事件后完成读回与通知对账。source 2→record 4 因注入合同缺失保留 gap，不沿用旧 BEU cause/accrued/global/local 判据。
  status: active
- id: S-BEU-REG
  requirement: FC-BEU-REG
  stimulus: 复位释放后，producer 从 auto_inner_i_mmio_buffer_in 或 auto_inner_buffers_in 发起合法 64 位 A/D 请求，经 xbar out_0 与 TLBuffer_16 访问 0x38010000 起 4KB 窗口；覆盖 header 0x00/0x08/0x10、record i 基址 0x40+0x40*i 的 +0x00/+0x08/+0x10/+0x18/+0x20/+0x28、未映射偏移、Get(opcode=4'h4) 与非 Get 写及不同 byte mask；consumer 在 A/D valid&&ready 沿采样请求/响应，并对 D ready 施加背压。
  expected: 适配器仅在 addr[11:10]==0 时按 addr[9:3] 选择稀疏寄存器字；header 0x10 返回记录有效位图；record i 的 control/status/address/timestamp 位于 +0x00/+0x08/+0x10/+0x28，+0x18/+0x20 读 0；未映射字读 0、写无效；Get 读数据且 D opcode=4'h1，非 Get 写按 byte mask 更新；适配器 D valid=A valid、A ready=D ready，size/source 回显，param/sink/denied/corrupt 在 TLBuffer_16 边界固定为 0，顶层响应经同一缓冲返回。
  oracle: RTL 推断的 TLRERIErrorAdapter/ErrorRecord 寄存器模型（inputs/rtl/TLRERIErrorAdapter.sv L2505-L2506,L3473-L3846；inputs/rtl/ErrorRecordHead.sv L16-L36；inputs/rtl/ErrorRecordInterface.sv L321-L401；inputs/rtl/ErrorRecordInfo.sv L102-L379；inputs/rtl/L2Top.sv L1422-L1530,L2187-L2230）；basis=inferred/open，待独立 RERI/ErrorRecord 合同确认。
  completion: 覆盖 header、record 0..7 代表偏移、Get/写、byte mask、未映射字、+0x18/+0x20、D ready 背压与顶层响应次数；候选窗口512拍内核对。字段偏移、写覆盖与固定响应合同确认前保留 gap，不把旧 BEU 8 字映射当作预期。
  status: active
- id: S-INTBUF
  requirement: FC-INTBUF
  stimulus: 内部复位有效时由 consumer 逐拍观察 auto_inner_intBuffer_out_0；释放后 producer 通过 io_reri_errors_source_{0,1,3}_* 产生 UEC 与 CE/UED 通知事件，consumer 同时采样 auto_inner_intBuffer_out_0、auto_inner_reri_extern_interrupt_source_out_0 及内部 io_nmi/io_extern_interrupt 探针；组合输出在时钟沿间稳定后观察，寄存输出在后续 clock 上升沿观察。
  expected: 复位有效时 auto_inner_intBuffer_out_0=0；释放后 UEC notification 驱动 io_nmi，auto_inner_intBuffer_out_0(T+1)==io_nmi(T)；CE/UED notification 驱动 io_extern_interrupt，auto_inner_reri_extern_interrupt_source_out_0 同拍组合等于 io_extern_interrupt，不假定二者是同一信号的延迟副本。
  oracle: RTL 推断的 IntBuffer/RERIErrorAdapter 模型（inputs/rtl/IntBuffer.sv L53-L80；inputs/rtl/RERIErrorAdapter.sv L103-L109；inputs/rtl/L2Top.sv L1531-L1565,L1662-L1667）；basis=inferred/open，待独立 RERI/中断接口合同确认。
  completion: 覆盖复位值、UEC NMI 上升/下降与 CE/UED extern 独立变化各一次；分别比较组合与1拍寄存时序；通知条件未获独立合同时保持 gap，不沿用旧 BEU global/local 中断判据。
  status: active
- id: S-PF-CTRL
  requirement: FC-PF-CTRL
  stimulus: 需按预取合同逐项翻转 io_pfCtrlFromCore_* 的5个使能与 l2_pf_delay_latency 的不同值，在相同合法 L2 请求/预取场景下做开关对比；当前缺预取合同与合法 L2 场景。
  expected: 待预取合同定义各使能对预取算法的影响、延迟单位与可观察效果。
  oracle: 无独立预取微架构合同。
  completion: 合同补齐后每种使能至少一次开/关对照并在候选窗口512拍内记录差异；当前保留未测。
  status: deferred
  reason: 缺预取微架构合同：使能语义、延迟单位与可观察效果未定义。
- id: S-PF-RECV
  requirement: FC-PF-RECV
  stimulus: 需按预取合同驱动 auto_inner_l2cache_pf_recv_in 的 addr/pf_source/addr_valid 与 auto_inner_l2cache_l3_pf_recv_in 的 addr/addr_valid/pf_en
    合法组合，并施加相邻 L2 请求作为观测锚点；当前缺接受条件与合法 L2 场景。
  expected: 待合同定义接受条件、重复/丢弃规则与可观察副作用；该接口无 ready/完成信号，不能因无 ready 默认已接受。
  oracle: 无独立预取合同；无可直接观察完成端口。
  completion: 合同补齐后记录候选窗口512拍内输入引起的可观察副作用并比较；当前保留未测。
  status: deferred
  reason: 缺预取合同：接受条件、重复/丢弃规则与可观察副作用未定义，且无直接完成端口。
- id: S-PF-FDBK
  requirement: FC-PF-FDBK
  stimulus: 需按预取合同运行合法 L2/预取请求序列，覆盖不同预取触发与反馈场景，逐拍观察四路 degree 输出；当前缺预取合同与合法 L2 场景。
  expected: 待预取合同定义 io_l2_fdbk_pf_ctrl_{streamDegree,strideDegree,bertiDegree,smsDegree} 的编码、更新条件与预期值。
  oracle: 无独立预取合同；仅能核对顶层与 CoupledL2 对应输出同拍直通。
  completion: 合同补齐后记录至少3组不同场景的反馈值并比较；当前保留未测。
  status: deferred
  reason: 缺预取合同：四路 degree 反馈的编码、更新条件与消费者义务未定义。
- id: S-TLB-IF
  requirement: FC-TLB-IF
  stimulus: 需按 TLB/PMP 合同触发 CoupledL2 发出 io_l2_tlb_req_req（fromHwPrefetch=0/1，不同 vaddr），由外部 TLB/PMP producer 返回合法 resp（valid/miss/excp/paddr_0/pbmt_0）与 pmp_resp_ld/mmio 组合；当前缺合同，不构造非法应答。
  expected: 待 TLB/PMP 合同定义请求/应答字段、miss/异常组合、延迟与重试规则；顶层 fromHwPrefetch 对应 CoupledL2 isPrefetch，顶层 pbmt_0 对应 CoupledL2 pbmt，当前仅能验证引脚直连与握手存在。
  oracle: 无独立 TLB/PMP 接口合同。
  completion: 合同补齐后覆盖正常翻译、miss、gpf/pf/af 与 pmp 拒绝各一次，记录候选窗口512拍行为并判定；当前保留未测。
  status: deferred
  reason: 缺 TLB/PMP 接口合同：字段语义、应答延迟与 miss 处理未定义。
- id: S-DFT-SRAM
  requirement: FC-DFT-SRAM
  stimulus: 功能模式下将 io_dft_ram_* 与 io_dft_cgen 固定为非激活值并运行一条完整 L2 读写；DFT 模式需外部 DFT 合同定义合法测试序列；当前缺 L2 RW 与 DFT 合同。
  expected: 功能模式候选基线为正常请求/响应不受干扰；DFT 模式待合同定义内部 SRAM/时钟门控语义。
  oracle: 无独立 DFT/测试模式合同；功能模式基线依赖 FC-L2-RW 合同。
  completion: 功能模式基线待 L2 RW 合同后补；DFT 模式待合同后补测；当前保留未测。
  status: deferred
  reason: 缺 DFT/测试模式合同，且功能模式基线依赖尚未确认的 L2 读写合同。
- id: S-PERF-CONST
  requirement: FC-PERF-CONST
  stimulus: 复位释放后在空闲、可合法驱动输入活动（如中断翻转）及可用错误事件状态下逐拍观察四路常量输出≥12拍。
  expected: 每个上升沿采样 io_perfEvents_{3,20,37,54}_value 均为 6'h0，不随输入/事件变化。
  oracle: RTL 常量模型（inputs/rtl/L2Top.sv L2419-L2422）；basis=inferred。
  completion: 覆盖空闲与可合法驱动活动，≥12拍，4路均检查；CoupledL2 source 2 错误事件因注入合同缺失保留 gap。
  status: active
- id: S-PERF-EVENTS
  requirement: FC-PERF-EVENTS
  stimulus: 需按性能合同运行合法 L2 请求、命中/未命中、写回、错误与预取事件，逐拍观察除 3/20/37/54 外的64路 perfEvents；当前缺性能合同与合法 L2 事件。
  expected: 待性能合同定义每路事件映射、计数/清零规则与延迟；当前仅能核对顶层与 CoupledL2 输出同拍直通及已知初值后无 X/Z。
  oracle: 无独立性能监控合同；RTL 推断参考为 inputs/rtl/L2Top.sv L1930-L1993 与 inputs/rtl/CoupledL2.sv L308-L371,L1960-L2274,L5948-L6011。
  completion: 合同补齐后记录至少3类事件下的候选计数并逐事件比较；当前保留未测。
  status: deferred
  reason: 缺性能监控合同：64路事件映射、计数规则、溢出行为与预期值未定义。
```
