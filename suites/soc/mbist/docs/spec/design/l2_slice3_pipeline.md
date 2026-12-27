
# l2_slice3_pipeline 设计规格

## 本轮对象、参数与版本

本规格服务于 `mbist/l2_slice3_pipeline` 的 ToffeeUT 复验。当前输入盘点绑定如下：

| 项目 | 本轮绑定 |
| --- | --- |
| DUT 与顶层 | 逻辑 DUT `mbist/l2_slice3_pipeline`，实际 SystemVerilog top `L2Slice_3`，单模块，35 个端口（15 入、20 出、0 inout） |
| 本轮基线 | 香山公开主线 `public-9b0eeb0a5`，commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，配置 `DefaultConfig`，见 `baseline.json` |
| 参数 | 顶层无可覆盖参数；登记宏、filelist 与 include 目录均为空 |
| 当前 RTL | `inputs/rtl/L2Slice_3.sv`，217 个物理行，SHA-256 `c4251de7d9dba7ed76c9de94a372b6346ebaf29629b078d610ab3008feb3a2a0`，生成器标识 `CIRCT firtool-1.162.0-param` |
| 工程入口 | `ut_project`；登记环境 `env/__init__.py`、测试入口 `tests`、设计规格与验证规格均位于 `docs/spec/` |
| 构建配方 | 仅使用当前 RTL，top `L2Slice_3`，`jobs=2`，`timing=false`，`build_timeout=14400`，无附加宏和 include |
| 历史参考 | `previous_project` 只读参考；其历史设计规格记录旧 RTL 为 `CIRCT firtool 1.149.0`、217 行、SHA-256 `7369067edd8a0238229a9e0c9ee34396218fc71099db0f798ce91c1569fa0fb1`，历史总判定为 `INCOMPLETE`；旧包、旧收据和旧运行不能证明当前 RTL |

`UTProject(action="inspect")` 与 `UTProject(action="scaffold")` 已核对当前 RTL 指纹、DUT 映射和工程入口，结果固化在 `ut_project/results/input_inventory.json`。本轮输入盘点为 `documents: {}`、`independent_requirement_sources: []`；没有随启动输入提供独立接口协议、控制器合同、目标合同或平台复位合同，`baseline.json` 只确认基线身份。`previous_project` 是只读历史交付参考，且未包含旧 RTL 原件；行为组、需求与检查点 ID 沿用历史参考的 6 个行为组、22 个需求和 22 个检查点，并逐项按当前 RTL 复核。当前 RTL 只能支持实现结构推断，不能充当独立正确性证明。因此，下文的叶级行为均标为 `inferred`，跨边界产品义务保留为 `open`，本规格不含 `confirmed` 功能要求。

## DUT 接口与责任边界

| 接口组 | 实际端口与宽度 | 本层责任 | 上层或外部承接 |
| --- | --- | --- | --- |
| 平台 | 输入 `clock`、`reset`，各 1 位 | 在公开端口观察上升沿采样和高有效异步复位对本地命令状态的效果 | 平台负责复位时序、释放窗口、在途事务取消、排空或重试 |
| 上游 MBIST 命令与反馈 | 输入 `mbist_array[6:0]`、`mbist_all`、`mbist_req`、`mbist_writeen`、`mbist_readen`、`mbist_be[7:0]`、`mbist_addr[12:0]`、`mbist_addr_rd[12:0]`、`mbist_indata[147:0]`；输出 `mbist_ack`、`mbist_outdata[147:0]` | 采样入口命令、按 ID 与全选选择两路目标、适配两路命令宽度、广播请求、汇聚实时 ACK、捕获读回字 | 控制器负责生产合法性、入口许可、地址与字段语义、ACK 解释和读字消费；入口无 `ready`，读回无 `valid`、标签或消费握手 |
| 路 0 目标 | 输出 `toNextPipeline_0_array[6:0]`、`all`、`req`、`writeen`、`readen`、`be[7:0]`、`addr[9:0]`、`addr_rd[9:0]`、`indata[147:0]`；输入 `ack`、`outdata[147:0]` | 在 ID `0x47` 至 `0x50` 或全选时传播选择与操作资格，输出适配后的地址、掩码和写字，并提供捕获数据源 | 目标负责真实接受、提交、阵列读写和 ACK 语义；当前闭包不含目标内部实现 |
| 路 1 目标 | 输出 `toNextPipeline_1_array[6:0]`、`all`、`req`、`writeen`、`readen`、`be`、`addr[12:0]`、`addr_rd[12:0]`、`indata[136:0]`；输入 `ack`、`outdata[136:0]` | 在 ID `0x51` 至 `0x58` 或全选时传播选择与操作资格，输出全宽地址、最低掩码位和低 137 位写字，并提供捕获数据源 | 目标负责真实接受、提交、阵列读写和 ACK 语义；当前闭包不含目标内部实现 |

DUT 的本地责任边界止于公开端口可见的命令呈现、反馈汇聚、读回字捕获和本地复位状态。以下事项不由本 DUT 单独证明：控制器发出的命令是否生产可达且协议合法；目标是否真正接受、提交或完成阵列操作；读回字是否对某个事务有效以及何时被消费；平台复位期间在途事务的最终结果。对这些事项只能保留为跨层义务，不能用叶级端口一致性替代。

### 端口方向与位宽核对

以下逐项对照当前 RTL 第 46 至 81 行；方向均相对 DUT，端口为无符号 `logic`，共 15 个输入、20 个输出、0 个 inout。端口位宽只确认物理承载能力，不确认地址单位、掩码语义、字段合法性或消费者高位需求。

| 端口 | 方向 | 位宽 | RTL 行 | 本层使用与公开观察 |
| --- | --- | --- | --- | --- |
| `clock` | 输入 | 1 | L47 | 上升沿触发命令、请求与读回寄存器采样；无握手端口 |
| `reset` | 输入 | 1 | L48 | 高有效异步清除九个命令寄存器；不直接清除读回寄存器 |
| `mbist_array` | 输入 | 7 | L49 | 活动条件比较 ID，并在活动沿采样为 `arrayReg` |
| `mbist_all` | 输入 | 1 | L50 | 直接构成活动条件，并在活动沿采样为 `allReg` |
| `mbist_req` | 输入 | 1 | L51 | 与命中 ID 共同构成活动条件，并在每个非复位上升沿采样为 `reqReg` |
| `mbist_writeen` | 输入 | 1 | L53 | 活动沿采样为 `wenReg`；与 `mbist_readen` 任一为高时许可载荷更新 |
| `mbist_be` | 输入 | 8 | L54 | 仅在活动且读写资格至少一项为高时采样为 `beReg` |
| `mbist_addr` | 输入 | 13 | L55 | 在同一载荷更新条件下采样为 `addrReg` |
| `mbist_indata` | 输入 | 148 | L56 | 在同一载荷更新条件下采样为 `dataInReg` |
| `mbist_readen` | 输入 | 1 | L57 | 活动沿采样为 `renReg`；与 `mbist_writeen` 任一为高时许可载荷更新 |
| `mbist_addr_rd` | 输入 | 13 | L58 | 在同一载荷更新条件下采样为 `addrRdReg` |
| `mbist_ack` | 输出 | 1 | L52 | `reqReg` 与两路子 ACK 的逻辑或相与，不受选路门控 |
| `mbist_outdata` | 输出 | 148 | L59 | 直接呈现 `pipelineDataOutReg`，无 valid、tag 或消费握手 |
| `toNextPipeline_0_array` | 输出 | 7 | L60 | `doSpread` 为高时呈现 `arrayReg`，否则为零 |
| `toNextPipeline_0_all` | 输出 | 1 | L61 | `doSpread & allReg` |
| `toNextPipeline_0_req` | 输出 | 1 | L62 | 无条件呈现 `reqReg`，与选路无关 |
| `toNextPipeline_0_ack` | 输入 | 1 | L63 | 实时参与上游 `mbist_ack` 的或组合，不按路 0 选择门控 |
| `toNextPipeline_0_writeen` | 输出 | 1 | L64 | `doSpread & wenReg` |
| `toNextPipeline_0_be` | 输出 | 8 | L65 | 无条件呈现 `beReg[7:0]` |
| `toNextPipeline_0_addr` | 输出 | 10 | L66 | `doSpread` 为高时呈现 `addrReg[9:0]`，否则为零 |
| `toNextPipeline_0_indata` | 输出 | 148 | L67 | 无条件呈现 `dataInReg[147:0]` |
| `toNextPipeline_0_readen` | 输出 | 1 | L68 | `doSpread & renReg` |
| `toNextPipeline_0_addr_rd` | 输出 | 10 | L69 | `doSpread` 为高时呈现 `addrRdReg[9:0]`，否则为零 |
| `toNextPipeline_0_outdata` | 输入 | 148 | L70 | 沿前选中路 0 时作为活动上升沿读回捕获源 |
| `toNextPipeline_1_array` | 输出 | 7 | L71 | `doSpread_1` 为高时呈现 `arrayReg`，否则为零 |
| `toNextPipeline_1_all` | 输出 | 1 | L72 | `doSpread_1 & allReg` |
| `toNextPipeline_1_req` | 输出 | 1 | L73 | 无条件呈现 `reqReg`，与选路无关 |
| `toNextPipeline_1_ack` | 输入 | 1 | L74 | 实时参与上游 `mbist_ack` 的或组合，不按路 1 选择门控 |
| `toNextPipeline_1_writeen` | 输出 | 1 | L75 | `doSpread_1 & wenReg` |
| `toNextPipeline_1_be` | 输出 | 1 | L76 | 无条件呈现 `beReg[0]` |
| `toNextPipeline_1_addr` | 输出 | 13 | L77 | `doSpread_1` 为高时呈现 `addrReg[12:0]`，否则为零 |
| `toNextPipeline_1_indata` | 输出 | 137 | L78 | 无条件呈现 `dataInReg[136:0]` |
| `toNextPipeline_1_readen` | 输出 | 1 | L79 | `doSpread_1 & renReg` |
| `toNextPipeline_1_addr_rd` | 输出 | 13 | L80 | `doSpread_1` 为高时呈现 `addrRdReg[12:0]`，否则为零 |
| `toNextPipeline_1_outdata` | 输入 | 137 | L81 | 沿前选中路 1 时作为活动上升沿读回捕获源，高位零扩展至 148 位 |

### 独立来源、合法输入域与责任移交

- **依据状态**：当前输入盘点没有独立功能文档或协议来源；`baseline.json` 仅绑定提交、配置和 RTL 指纹，`previous_project` 仅作历史参考。当前 RTL 和本规格都不能自证正确性。因此全部叶级功能要求为 `inferred`，跨边界产品义务为 `open`，没有 `confirmed` 功能要求。
- **叶级诊断前提**：可驱动的二值端口向量、`reset=0`、明确建立的前态、沿前稳定的输入与子读字、沿后稳定采样，只说明叶级结构对照可执行；这些向量不等于控制器或平台认可的生产合法命令。
- **产品合法域**：合法 ID、地址单位与范围、`mbist_all` 与 `mbist_req` 的组合、读写同高、载荷保持和重发、未命中请求、目标应答与平台复位窗口均缺独立合同，分别由 `OPEN-CTRL-01`、`OPEN-ACK-01`、`OPEN-RETURN-01`、`OPEN-RESET-01` 承接，不得从端口可驱动性反推合法域。
- **时序与握手**：命令和请求在非复位上升沿采样，`reset` 为高有效异步清除；输出为寄存值及组合传播。入口没有 `ready` 或有效握手，输出 ACK 和读回字也没有独立 valid、标签或消费握手，因此不得虚构接受、提交、完成或最迟响应周期义务。
- **单位与身份**：ID 是一个 7 位原始编码，地址是一个 13 位原始编码，掩码按位，写字与读字按端口字位宽；地址单位和事务身份没有独立定义。路径选择由已存 `arrayReg` 比较域决定，不由事务标签决定。
- **复位与初始化**：命令寄存器具有显式异步复位；`pipelineDataOutReg` 没有直接复位赋值，其冷启动值取决于实际编译的初始化分支。平台释放窗口、在途取消或重试、阵列副作用和首笔有效返回不由本层闭合。

### 观察精度与未证明义务

下表对内部字段、RTL 写者与读者、公开观察路径和消费者证据进行三向核对。这里的“可观察”只表示存在公开路径，不表示消费者需求已经确认或行为正确性已经证明。

| id | 字段或行为 | 内部语义宽度与 RTL 位置 | 公开观察 | 消费者需要与判断 | 关闭条件与承接 | 影响 |
| --- | --- | --- | --- | --- | --- | --- |
| `OBS-L2S3-CLOCK-RESET` | 时钟采样、异步复位和恢复 | `clock`/`reset` 各 1 位；命令寄存器写 L111-L138，读回寄存器写 L139-L144 | 命令清零、ACK 和读回值可在公开端口观察 | 叶级异步清除可推断；平台释放、在途取消或重试和恢复顺序未确认 | 平台、控制器与目标提供复位恢复合同并补在途事务对齐证据，关联 `OPEN-RESET-01` | 不能据本地清零宣称复位后事务正确完成 |
| `OBS-L2S3-INPUT-DOMAIN` | 入口命令合法域与接受 | `mbist_*` 输入见 L49-L58；无 `ready` 输出 | 可驱动全部输入位并观察采样结果 | 允许 ID、地址单位与范围、读写组合、保持和重发均未知；当前仅支持结构诊断 | 控制器与集成负责人提供生产绑定和协议，关联 `OPEN-CTRL-01` | 非零命令不能作为生产合法或端到端通过证据 |
| `OBS-L2S3-STATE-MASK` | 已存 ID、全选、读写资格及门控地址 | `arrayReg[6:0]`、`allReg`、`wenReg`、`renReg` 写 L113-L128，读 L102-L110、L198-L215 | 未获传播资格时 `array`、`all`、`writeen`、`readen` 和地址被门控为零；有效选路时可直接观察，空选历史中的精确旧值在重新激活后会被新输入覆盖 | 本地保持与门控只能部分观察；产品保持义务未确认 | 取得控制器和目标对保持、门控和重激活的合同；以可区分有效前态复核，关联 `OPEN-CTRL-01` | 空选历史中的内部精确状态不可由输出反推，不能据零输出证明保持 |
| `OBS-L2S3-ADDR0` | 路 0 地址高位裁剪 | `addrReg[12:0]`、`addrRdReg[12:0]` 写 L118/L133，读 L203/L206 与 L212/L215 | 路 0 只导出 `[9:0]`；路 1 有传播资格时可观察完整 13 位 | Directory_3 与生产者是否需要路 0 的位 10 至 12 未确认；不得以端口较窄关闭 | 提供目标消费合同和地址单位、范围及高位用途，关联 `OPEN-CTRL-01` | 路 0 地址高 3 位正确性未建立 |
| `OBS-L2S3-BE1` | 路 1 掩码裁剪 | `beReg[7:0]` 写 L117/L132，读 L202 与 L211 | 路 0 无条件导出完整 8 位；路 1 只导出 `beReg[0]` | DataStorage_3 与生产者是否需要路 1 的位 7:1 未确认 | 提供目标掩码语义与消费合同，关联 `OPEN-CTRL-01` 和 `OPEN-ACK-01` | 路 1 掩码高 7 位正确性未建立 |
| `OBS-L2S3-DATA1` | 路 1 写字裁剪 | `dataInReg[147:0]` 写 L119/L134，读 L204 与 L213 | 路 0 无条件导出完整 148 位；路 1 只导出 `[136:0]` | DataStorage_3 与生产者是否需要路 1 的位 147:137 未确认 | 提供目标数据编码和字段消费合同，关联 `OPEN-CTRL-01` 和 `OPEN-ACK-01` | 路 1 写字高 11 位正确性未建立 |
| `OBS-L2S3-RETURN-WIDTH-1` | 路 1 读回高 11 位扩展 | `pipelineDataOutReg[147:0]` 写 L139-L144；路 1 分支 L143 只取 137 位并补零 | `mbist_outdata[147:0]` 完整可见；当前 RTL 结构候选为路 1 来源时高位零扩展 | 目标返回语义与控制器所需位宽未确认；零扩展仅是结构候选 | 提供两路返回位宽、有效和消费者采样合同，关联 `OPEN-RETURN-01` | 不能把 137 位读回高零扩展当作产品协议结论 |
| `OBS-L2S3-ACK` | ACK 组合、接受与完成 | `reqReg` 写 L114/L130，`mbist_ack` 组合 L196；子 ACK 输入 L63/L74 | 可观察两路 req、两路子 ACK 和上游 ACK 的组合关系 | 目标是否接受、提交或完成阵列操作以及应答活性均无观测 | Directory_3、DataStorage_3 与控制器提供 ACK 合同、提交观测和活性规则，关联 `OPEN-ACK-01` | 上游 ACK 为高不能证明目标完成 |
| `OBS-L2S3-RETURN` | 读回有效、归属与消费 | `pipelineDataOutReg` 写 L139-L144，读 L197；无 valid、tag、ready 端口 | `mbist_outdata` 可观察 148 位字和保持时点 | 响应属于哪笔事务、何时有效、控制器何时消费均未知 | 目标与消费者提供有效、归属、位语义和消费合同，关联 `OPEN-RETURN-01` | 只能检查捕获值，不能证明事务级返回正确 |
| `OBS-L2S3-INIT` | 初始化分支和冷启动读回 | `ENABLE_INITIAL_REG_`/`RANDOMIZE_REG_INIT` 分支 L3-L45、L145-L195；命令寄存器与 `pipelineDataOutReg` 初始化清单 L158-L190 | 实际构建宏和首沿前输出在运行前不可由 RTL 形状确定 | 当前登记配方无外部宏；实际初始化能力和平台时间零复位仍待构建回执 | 后续构建阶段核对宏、初始化能力和时间零 reset，并由平台合同关联 `OPEN-RESET-01` | 冷启动 `mbist_outdata` 不得预设为已知零值或固定值 |

## 主要风险与独立合同待决项

1. **采样相位与保持条件不同。** 入口命令选择、操作资格、请求和载荷使用不同的更新条件；沿间输入变化、活动沿与非活动沿必须分开观察，不能假设所有字段同沿无条件更新。
2. **沿前选择与沿后命令可能不同。** 读回数据按上升沿前的已存 ID 选择，而命令输出按同一上升沿更新后的选择传播；同一拍必须同时记录沿前子读字、沿前选择证据和沿后输出。
3. **两路位宽适配不对称。** 路 0 的两个地址取低 10 位，路 1 保留 13 位；路 1 的 `be` 只取 `beReg[0]`，写字只取低 137 位；掩码和写字即使在传播资格为低时仍持续呈现已保存值。
4. **实时 ACK 与请求状态独立。** 上游 ACK 是已采样请求与两路实时子 ACK 的逻辑组合，不受选路门控；请求撤销要等下一个非复位上升沿，读回捕获也不能当作 ACK 或事务完成事件。
5. **复位只直接清除命令状态。** 高有效复位异步清除请求、选择、全选、读写资格和载荷寄存器，但不直接清除读回寄存器；复位稳定后活动沿仍可能覆盖读回字，初始化块是否启用以及时间零复位能力必须由实际构建核对。
6. **当前基线与历史 RTL 字节不同。** `previous_project` 的历史设计规格记录旧生成器 `firtool 1.149.0` 与不同 SHA-256，当前文件为 `firtool-1.162.0-param`；当前工作区未提供旧 RTL 原件，因此只能核对模块、端口和行为 ID 的对应，不能声称逐行逻辑相同，也不能沿用历史构建或运行结论。

| 待决项 | 影响 | 关闭条件 |
| --- | --- | --- |
| `OPEN-CTRL-01` | 无法确认入口 ID、地址单位与范围、读写/全选组合、保持区间和入口接受时点；当前非零命令只能作为叶级结构诊断 | 控制器与集成负责人提供适用当前基线的生产绑定和协议合同，并完成发射到接收的对齐证据 |
| `OPEN-ACK-01` | 无法把子 ACK 或上游 ACK 解释为目标接受、提交或阵列完成，也无法确认活性期限 | 目标与控制器接口负责人提供两路 ACK 的合法来源、完成含义和活性合同，并补真实目标提交与阵列操作观测 |
| `OPEN-RETURN-01` | 公开端口无读回 `valid`、事务标签或消费握手，无法确认响应归属、有效周期和消费者采样规则 | 目标与消费者负责人提供返回有效、归属、位语义和消费合同，并补对齐观测 |
| `OPEN-RESET-01` | 无法确认复位释放窗口、在途请求取消或重试、阵列副作用和首笔有效返回 | 平台、控制器与目标负责人提供复位恢复合同及在途事务对齐证据 |
| `OPEN-EXEC-01` | 当前尚未产生本基线的真实构建、冒烟、定向、全量、覆盖和失败审查证据 | 后续阶段按登记配方完成受管构建与真实运行，并绑定当前 RTL、精确 nodeid、种子、覆盖和波形证据 |

## 行为族与检查方案

| 行为组 | 本层行为 | 关联需求 | 上层承接 |
| --- | --- | --- | --- |
| `G-L2S3-SELECT` | 活动条件、ID 比较域、单选门控、全选传播、空选和已选历史保持 | `L2S3-SEL-HIT`、`L2S3-SEL-ALL`、`L2S3-SEL-EMPTY`、`L2S3-SEL-HOLD`、`OPEN-CTRL-01` | 控制器提供合法 ID、全选与请求组合 |
| `G-L2S3-PAYLOAD` | 读写资格采样、四字段成组更新、活动 00/非活动保持和两路宽度适配 | `L2S3-OP-SAMPLE`、`L2S3-PAY-SAMPLE`、`L2S3-PAY-HOLD`、`L2S3-PAY-WIDTH-0`、`L2S3-PAY-WIDTH-1`、`OPEN-CTRL-01` | 控制器与目标确认字段语义、合法范围和实际消费 |
| `G-L2S3-ACK` | 请求广播、实时子 ACK 汇聚、请求撤销和有限等待 | `L2S3-REQ-BROADCAST`、`L2S3-ACK-LIVE`、`OPEN-ACK-01` | 目标与控制器确认接受、提交、完成和活性 |
| `G-L2S3-RETURN` | 沿前选择读字捕获、空选取零、路 1 高零扩展和非活动保持 | `L2S3-RETURN-PHASE`、`L2S3-RETURN-EMPTY`、`L2S3-RETURN-HOLD`、`OPEN-RETURN-01` | 目标与消费者确认有效、归属和消费 |
| `G-L2S3-RESET` | 异步命令清除、读回寄存器独立行为、初始化分支与恢复边沿 | `L2S3-RESET-CMD`、`L2S3-RESET-RETURN`、`L2S3-RESET-INIT`、`OPEN-RESET-01` | 平台与上下游确认复位恢复和首笔有效返回 |
| `G-L2S3-EXEC` | 当前基线的真实执行、覆盖与证据闭合 | `OPEN-EXEC-01` | 验证方在后续授权阶段取得并审查当前证据 |

```yaml
kind: design
dut: l2_slice3_pipeline
behavior_groups:
  - id: G-L2S3-SELECT
    behavior: "活动条件、ID 比较域、单选门控、全选传播、空选与已选历史保持"
    source: "inputs/rtl/L2Slice_3.sv#L84-L110"
    responsibility: "本层按已存 ID 与全选呈现两路选择；控制器承接生产绑定、合法 ID 和协议接受"
    requirements: [L2S3-SEL-HIT, L2S3-SEL-ALL, L2S3-SEL-EMPTY, L2S3-SEL-HOLD, OPEN-CTRL-01]
  - id: G-L2S3-PAYLOAD
    behavior: "读写资格采样、载荷更新与保持、两路地址和数据宽度适配"
    source: "inputs/rtl/L2Slice_3.sv#L111-L138"
    responsibility: "本层采样、保留并适配命令字段；控制器与目标承接字段语义和真实消费"
    requirements: [L2S3-OP-SAMPLE, L2S3-PAY-SAMPLE, L2S3-PAY-HOLD, L2S3-PAY-WIDTH-0, L2S3-PAY-WIDTH-1, OPEN-CTRL-01]
  - id: G-L2S3-ACK
    behavior: "请求广播、实时子 ACK 汇聚、请求撤销和有限等待"
    source: "inputs/rtl/L2Slice_3.sv#L124-L130,L196"
    responsibility: "本层呈现采样请求并组合公开反馈；目标与控制器承接接受、提交、完成与活性"
    requirements: [L2S3-REQ-BROADCAST, L2S3-ACK-LIVE, OPEN-ACK-01]
  - id: G-L2S3-RETURN
    behavior: "沿前选择的读字捕获、空选取零、位宽适配和非活动保持"
    source: "inputs/rtl/L2Slice_3.sv#L139-L144"
    responsibility: "本层捕获并扩展公开读字；目标与消费者承接返回有效、归属和消费"
    requirements: [L2S3-RETURN-PHASE, L2S3-RETURN-EMPTY, L2S3-RETURN-HOLD, OPEN-RETURN-01]
  - id: G-L2S3-RESET
    behavior: "命令异步清除、读回寄存器独立行为、初始化分支和恢复边沿"
    source: "inputs/rtl/L2Slice_3.sv#L111-L195"
    responsibility: "本层清除本地命令状态并维持独立读回采样；平台与上下游承接复位恢复"
    requirements: [L2S3-RESET-CMD, L2S3-RESET-RETURN, L2S3-RESET-INIT, OPEN-RESET-01]
  - id: G-L2S3-EXEC
    behavior: "当前基线的真实构建、运行、覆盖与证据闭合"
    source: "baseline.json"
    responsibility: "验证方在后续授权阶段取得当前基线证据；不得复用旧收据"
    requirements: [OPEN-EXEC-01]
requirements:
  - id: L2S3-REQ-BROADCAST
    statement: "每个非复位上升沿采样 mbist_req，并同时呈现在两路 req 输出；请求采样独立于 ID 命中、全选、读写资格和子 ACK。"
    responsibility: "本层负责请求寄存与广播；目标负责接受。"
    precondition: "reset=0，沿前驱动 mbist_req 并建立空选或已选历史。"
    observation: "同时比较两路 req 与上游请求输入，在沿间、活动沿和非活动沿分别采样。"
    timing: "沿间保持旧值；非复位上升沿后两路 req 均等于沿前 mbist_req。"
    source: "inputs/rtl/L2Slice_3.sv#L124-L130,L200,L209"
    basis: inferred
    next_action: "后续以空选、单选和全选交叉请求置位与撤销，并由 OPEN-CTRL-01 确认生产接受。"
  - id: L2S3-SEL-HIT
    statement: "入口活动且未全选时，DUT 采入当前 ID；ID 0x47 至 0x50 仅向路 0 传播，ID 0x51 至 0x58 仅向路 1 传播。"
    responsibility: "本层负责 ID 比较和单路选择；控制器负责合法 ID。"
    precondition: "reset=0，mbist_all=0，mbist_req=1，分别驱动两个比较域及边界编码。"
    observation: "沿后比较两路 array、all、readen、writeen 和地址，并检查未命中路的门控字段。"
    timing: "活动上升沿更新已存 ID 与操作资格，沿后组合输出使用新选择。"
    source: "inputs/rtl/L2Slice_3.sv#L84-L110,L198-L215"
    basis: inferred
    next_action: "后续覆盖 0x47、0x50、0x51、0x58 及双向切换，并用 0x46、0x59 做邻接对照。"
  - id: L2S3-SEL-ALL
    statement: "入口活动且 mbist_all=1 时，DUT 采入当前 ID 与全选状态，并向两路传播同一 ID、全选和操作资格；随后活动单选可清除全选。"
    responsibility: "本层负责全选状态与两路传播；控制器负责全选许可。"
    precondition: "reset=0，建立命中或域外 ID 的全选历史，再给活动单选。"
    observation: "比较两路 array、all、readen、writeen、地址和请求，检查全选保持与退出。"
    timing: "全选活动沿后两路共同传播；非活动沿保持旧全选；下一次活动单选更新状态。"
    source: "inputs/rtl/L2Slice_3.sv#L84-L110,L198-L215"
    basis: inferred
    next_action: "后续交叉 req=0/1、域外 ID 与读写组合，并由 OPEN-CTRL-01 确认全选许可。"
  - id: L2S3-SEL-EMPTY
    statement: "从复位清零的空选历史施加未命中且 mbist_all=0 的请求时，入口活动条件为假；DUT 仍将请求采样并广播到两路 req，但选择、全选、读写资格、门控地址和载荷保持为零。"
    responsibility: "本层负责空选历史下的请求广播与命令保持；目标与控制器定义无选择请求语义。"
    precondition: "reset 清除命令状态，reset=0，mbist_all=0，mbist_req=1，ID 为 0x00、0x46、0x59 或 0x7F 等未命中编码，同时在输入侧给非零读写资格与载荷作为非活动对照。"
    observation: "沿后比较两路 req、array、all、readen、writeen、地址、be 和 indata，确认输入侧非零载荷未被采样。"
    timing: "未命中沿仅更新请求样本，不建立有效选择；选择、资格、地址和载荷均保持复位后的零值。"
    source: "inputs/rtl/L2Slice_3.sv#L84-L137,L198-L215"
    basis: inferred
    next_action: "后续与已选历史使用同一域外向量对照；未门控 be/indata 的非零呈现另由已有载荷前态覆盖，并由 OPEN-CTRL-01 确认未命中请求含义。"
  - id: L2S3-SEL-HOLD
    statement: "入口不活动时，DUT 保持已存 ID、全选和读写资格；请求样本仍可按每个非复位上升沿独立更新。"
    responsibility: "本层负责选择与操作资格保持；目标负责解释持续呈现字段。"
    precondition: "先建立单选或全选且至少一项操作资格为高，再给未命中请求或命中但 req=0 的非活动向量。"
    observation: "比较沿前后两路 array、all、readen、writeen、地址，并独立比较两路 req。"
    timing: "非活动上升沿不改变选择与资格，但可更新 req；沿间输入不直通到已存状态。"
    source: "inputs/rtl/L2Slice_3.sv#L84-L137"
    basis: inferred
    next_action: "后续用相同域外向量分别作用于空选和已选前态，并由 OPEN-CTRL-01 确认保持义务。"
  - id: L2S3-OP-SAMPLE
    statement: "入口活动时，DUT 在上升沿独立采样 mbist_readen 与 mbist_writeen，并按两路传播资格分别呈现。"
    responsibility: "本层负责操作资格采样和门控；控制器与目标定义读写组合有效性。"
    precondition: "reset=0 且入口活动，交叉 readen/writeen 的 00、01、10、11。"
    observation: "沿后逐路比较 readen、writeen、array 与地址，并保留非活动对照。"
    timing: "活动上升沿更新两个资格；非活动沿保持旧资格。"
    source: "inputs/rtl/L2Slice_3.sv#L124-L136"
    basis: inferred
    next_action: "后续核对活动 00 清资格、非活动读写变化保持，并由 OPEN-CTRL-01 确认读写同高是否合法。"
  - id: L2S3-PAY-SAMPLE
    statement: "入口活动且输入 mbist_readen 或 mbist_writeen 至少一项为高时，DUT 在上升沿成组更新 be、addr、addr_rd 和 indata；只读也采样写载荷，只写也采样读地址。"
    responsibility: "本层负责载荷成组采样；控制器保证所需字段，目标负责实际使用。"
    precondition: "reset=0、入口活动、输入 mbist_readen 或 mbist_writeen 至少一项为高，四字段与旧样本可区分。"
    observation: "沿后按两路宽度比较 be、indata 和地址，记录子 ACK 与传播资格。"
    timing: "活动且输入至少一项读写资格为高的上升沿后呈现新载荷；沿间不直通。"
    source: "inputs/rtl/L2Slice_3.sv#L123-L136"
    basis: inferred
    next_action: "后续覆盖只读、只写、同高和全选无请求，并由 OPEN-CTRL-01 确认非本操作载荷约束。"
  - id: L2S3-PAY-HOLD
    statement: "入口不活动，或入口活动但输入 mbist_readen 与 mbist_writeen 均为零时，DUT 保持 be、addr、addr_rd 和 indata；活动 00 仍可改变选择并让旧地址在新选路呈现。"
    responsibility: "本层负责载荷保持和地址门控；控制器负责更新条件。"
    precondition: "先采样可区分载荷 A，再以活动 00 切路或非活动但输入读写为高的向量送入载荷 B。"
    observation: "比较沿间和沿后两路 be、indata、地址，并记录传播资格与输入读写位。"
    timing: "不满足载荷更新条件的上升沿保持旧载荷；地址按新的传播资格门控。"
    source: "inputs/rtl/L2Slice_3.sv#L124-L136,L198-L215"
    basis: inferred
    next_action: "后续以合资格活动沿更新为对照，并由 OPEN-CTRL-01 确认载荷保持要求。"
  - id: L2S3-PAY-WIDTH-0
    statement: "路 0 获得传播资格时，两个地址各取保存值的低 10 位，否则为零；路 0 的 8 位 be 与 148 位 indata 持续呈现已存值。"
    responsibility: "本层负责路 0 位宽适配；Directory_3 与生产者确认高位用途。"
    precondition: "建立已知载荷，覆盖地址低 10 位边界以及高 3 位变化。"
    observation: "比较路 0 的 addr、addr_rd、be、indata，并用有传播资格的路 1 核对完整 13 位保存值。"
    timing: "载荷更新后组合稳定时观察；地址随传播资格门控，掩码和写字不受该门控。"
    source: "inputs/rtl/L2Slice_3.sv#L198-L206"
    basis: inferred
    next_action: "后续核对 0x3ff/0x400 等边界，并向目标与生产者确认高位用途。"
  - id: L2S3-PAY-WIDTH-1
    statement: "路 1 获得传播资格时，两个地址各呈现完整 13 位保存值，否则为零；路 1 的 be 取 beReg[0]，indata 取 dataInReg[136:0]，二者持续呈现。"
    responsibility: "本层负责路 1 位宽适配；DataStorage_3 与生产者确认字段语义。"
    precondition: "建立已知载荷，区分 be 位 0 与 7:1、写字位 136 与 137 至 147，并覆盖地址高 3 位。"
    observation: "比较路 1 的 addr、addr_rd、be、indata，并同拍记录路 0 全宽对照。"
    timing: "载荷更新后组合稳定时观察；传播资格为零时地址为零，be/indata 仍呈现。"
    source: "inputs/rtl/L2Slice_3.sv#L207-L215"
    basis: inferred
    next_action: "后续核对裁剪边界，并向目标与生产者确认掩码位和写字高位用途。"
  - id: L2S3-ACK-LIVE
    statement: "mbist_ack 等于已采样请求与两路子 ACK 逻辑或的与；空选、未选路反馈和全选仅一路反馈都可抬高上游 ACK，请求样本为 0 时 ACK 为低。"
    responsibility: "本层负责公开反馈汇聚；目标与控制器负责 ACK 的真实来源、完成含义和活性。"
    precondition: "建立空选、单选或全选历史，并交叉两路子 ACK 的 00、01、10、11 与沿间变化。"
    observation: "同时比较两路子 ACK、两路 req 和 mbist_ack，并覆盖请求撤销。"
    timing: "子 ACK 沿间变化在组合稳定后可见；请求撤销在下一个非复位上升沿后生效。"
    source: "inputs/rtl/L2Slice_3.sv#L196"
    basis: inferred
    next_action: "后续完成真值、撤销和有限等待对照，并由 OPEN-ACK-01 取得目标接受、提交和活性证据。"
  - id: L2S3-RETURN-PHASE
    statement: "活动上升沿按沿前已存 ID 采样命中子路读字；路 0 保留 148 位，路 1 取 137 位并在高位补零。活动条件成立时，全选状态、请求值、读写资格和 ACK 不选择返回来源。"
    responsibility: "本层负责读字捕获和位宽适配；目标与控制器负责有效、归属和消费。"
    precondition: "沿前建立命中路 0 或路 1 的历史，两路读字可区分且路 0 高位非零。"
    observation: "沿前记录子读字和旧选择，沿后比较 mbist_outdata 与新命令输出。"
    timing: "上升沿捕获沿前命中子路；沿后命令选择可以已经改变，返回仍来自旧选择。"
    source: "inputs/rtl/L2Slice_3.sv#L139-L144"
    basis: inferred
    next_action: "后续覆盖同路连续、双向切换和全选边界，并由 OPEN-RETURN-01 确认有效与归属。"
  - id: L2S3-RETURN-EMPTY
    statement: "沿前 ID 未命中两路时，活动上升沿使 mbist_outdata 捕获全零；该沿仍可建立新的选择传播。"
    responsibility: "本层负责空选捕获结果；目标与控制器定义零读字是否可消费。"
    precondition: "沿前为空选或已存域外全选，子读字非零且互异，施加活动上升沿。"
    observation: "比较沿前选择证据、子读字和沿后 148 位 mbist_outdata 及新命令传播。"
    timing: "空选只按活动沿前的 ID 判断；沿后新选择不改变本次已捕获的零字。"
    source: "inputs/rtl/L2Slice_3.sv#L102-L110,L139-L144"
    basis: inferred
    next_action: "后续与命中非零对照，并由 OPEN-RETURN-01 确认空读的可消费条件。"
  - id: L2S3-RETURN-HOLD
    statement: "非活动上升沿保持 mbist_outdata；沿间子读字或子 ACK 变化不会直接改变已捕获读字。"
    responsibility: "本层负责读回寄存器保持；消费者决定历史读字是否仍有效。"
    precondition: "先用活动沿捕获已知读字，再改变子读字和 ACK，并施加非活动上升沿。"
    observation: "比较沿间、非活动沿和后续活动沿的完整 mbist_outdata，同时记录输入与 ACK。"
    timing: "仅活动上升沿可覆盖读字；非活动沿和沿间变化保持旧值。"
    source: "inputs/rtl/L2Slice_3.sv#L139-L144"
    basis: inferred
    next_action: "后续用活动更新与非活动保持成对验证，并由 OPEN-RETURN-01 确认消费者有效窗口。"
  - id: L2S3-RESET-CMD
    statement: "高有效 reset 异步清除请求、ID、全选、读写资格、掩码、地址和写字寄存器；复位保持期间阻止命令采样，释放后的首个非复位上升沿重新采样。"
    responsibility: "本层负责本地命令异步清除；平台与上下游负责复位协作。"
    precondition: "建立含非零字段和请求的历史，在时钟低相位断言 reset，跨持高上升沿后释放。"
    observation: "在断言前、断言后、持高沿后、释放沿间和首个非复位沿后比较两路全部命令字段与 mbist_ack。"
    timing: "断言后下一沿前即清零；复位高时持续为零；释放后首个非复位沿才更新。"
    source: "inputs/rtl/L2Slice_3.sv#L111-L138"
    basis: inferred
    next_action: "后续用非零前态和恢复样本验证，并由 OPEN-RESET-01 确认平台复位与恢复合同。"
  - id: L2S3-RESET-RETURN
    statement: "pipelineDataOutReg 没有直接复位赋值；复位断言保持已知读字，复位稳定清空沿前 ID 后，活动上升沿采全零，非活动上升沿保持旧字。"
    responsibility: "本层负责本地读回复位行为；平台、目标与控制器负责首笔有效返回。"
    precondition: "先捕获非零读字，再断言 reset，分别施加非活动与活动复位持高上升沿，并检查释放后的前两次活动沿。"
    observation: "比较复位前、断言后、持高沿后和释放后 mbist_outdata 及选择证据。"
    timing: "复位边沿不直接改读字；复位稳定且选择为空后，活动沿采零，非活动沿保持。"
    source: "inputs/rtl/L2Slice_3.sv#L111-L144"
    basis: inferred
    next_action: "后续分开采样复位断言、持高时钟沿和释放后活动沿，并由 OPEN-RESET-01 确认首笔有效返回。"
  - id: L2S3-RESET-INIT
    statement: "当前 RTL 的初始化块受 ENABLE_INITIAL_REG_ 等宏控制；随机化分支会初始化包括读回寄存器在内的寄存器，非随机化且 reset=1 的初始块只清九个命令寄存器而不给读回寄存器赋值。实际构建是否启用这些分支待核实。"
    responsibility: "本层生成分支决定可选初始化行为；构建方确认实际编译分支，平台确认上电复位。"
    precondition: "绑定当前 RTL 指纹，核对实际构建宏、初态与时间零 reset 控制。"
    observation: "静态对照初始化块和实际构建信息；若运行可控，再观察初始化稳定后、首个上升沿前的公开输出。"
    timing: "区分初始化分支与运行期异步复位；冷启动未建立历史时不能预设读回值。"
    source: "inputs/rtl/L2Slice_3.sv#L145-L195"
    basis: inferred
    next_action: "后续由构建回执核对宏和初始化能力，并由 OPEN-RESET-01 取得平台时间零复位保证。"
  - id: OPEN-CTRL-01
    statement: "生产可达命令、入口合法域、字段语义、保持区间与协议接受时点尚未确认。"
    responsibility: "控制器与集成负责人主责，目标接口负责人补充字段消费含义。"
    precondition: "适用 public-9b0eeb0a5 / DefaultConfig 的真实生产接线或明确登记的启用 MBIST 配置。"
    observation: "需要生产发射、配置许可、输入绑定、入口接受及目标字段接收证据；当前入口无 ready。"
    timing: "叶级采样条件可由 RTL 推断，协议认可的发射、接受、保持和重发义务仍未知。"
    source: "pending-owner-confirmation"
    basis: open
    next_action: "取得匹配配置的控制器协议和生产绑定，确认 ID、地址单位与范围、读写/全选组合、保持和接受事件。"
  - id: OPEN-ACK-01
    statement: "各路 ACK 的合法来源、目标实际接受、提交、阵列完成及活性义务尚未确认。"
    responsibility: "Directory_3、DataStorage_3 与控制器接口负责人承接。"
    precondition: "覆盖实际送达的单路、全选及目标尚无反馈的合法历史。"
    observation: "叶端只能观察命令呈现、两路子 ACK 和组合 mbist_ack；缺目标接受、提交和阵列操作观测。"
    timing: "组合传播时点可推断，协议确认、提交、完成关系与最迟应答时间未知。"
    source: "pending-owner-confirmation"
    basis: open
    next_action: "提供适用目标协议、请求至接受/提交/阵列操作的独立观测，并明确全选应答和活性义务。"
  - id: OPEN-RETURN-01
    statement: "读回有效时点、事务归属、返回位语义及控制器消费尚未确认。"
    responsibility: "Directory_3、DataStorage_3 与上游控制器负责人承接。"
    precondition: "真实目标读操作及可区分的连续或跨路命令。"
    observation: "叶端可取上游读字、子读字和 ACK，但没有读回 valid、标签、消费者 ready 或消费事件。"
    timing: "沿前 ID 决定物理采样来源，产品响应有效、关联和消费时点仍未知。"
    source: "pending-owner-confirmation"
    basis: open
    next_action: "提供两路返回有效与归属合同，补目标数据与控制器采样对齐证据，确认消费者所需高位与有效周期。"
  - id: OPEN-RESET-01
    statement: "平台复位释放、在途请求取消或排空或重试、阵列副作用及第一笔有效返回尚未确认。"
    responsibility: "平台、控制器和两个目标负责人承接跨边界复位与恢复。"
    precondition: "存在在途请求且发生平台复位，并包含恢复后的第一笔命令和反馈。"
    observation: "叶端可观察命令清除、ACK 与读字；需补上下游在途、取消或重试、阵列终态及首个有效消费观测。"
    timing: "叶级复位断言和读回时点可推断，平台释放窗口、在途处理顺序与首笔有效完成时点未知。"
    source: "pending-owner-confirmation"
    basis: open
    next_action: "提交适用平台复位时序与上下游恢复合同，补在途命令和首笔有效读回对齐证据。"
  - id: OPEN-EXEC-01
    statement: "当前基线尚未取得本工作区的受管构建、冒烟、定向、稳定全量、覆盖和证据审查结果。"
    responsibility: "验证方在后续授权阶段取得当前基线证据。"
    precondition: "依赖当前工程、原始 RTL、登记构建配方及后续要求与场景绑定。"
    observation: "以当前原生构建身份、签名 run、精确 nodeid、实际种子、比较日志、波形和覆盖计数支撑结论。"
    timing: "在后续阶段执行并审查，禁止沿用旧收据或旧包判定当前 RTL 通过。"
    source: "pending-execution-evidence"
    basis: open
    next_action: "按阶段完成受管构建与真实运行，保留实际 FAIL/ERROR/XFAIL/SKIP/UNCERTAIN 及未证明范围。"
checkpoints:
  - id: C-L2S3-REQ-BROADCAST
    requirement: L2S3-REQ-BROADCAST
    stimulus: "在空选和已选历史分别沿间切换 mbist_req，并交叉全选、读写资格和子 ACK。"
    observation: "在沿间、活动沿和非活动沿后同拍读取两路 req 与 mbist_ack。"
    comparison: "两路 req 沿间保持旧样本，每个非复位上升沿后均等于沿前 mbist_req；请求撤销后 ACK 不因旧子 ACK 保持为高。"
  - id: C-L2S3-SEL-HIT
    requirement: L2S3-SEL-HIT
    stimulus: "覆盖 0x47 至 0x58 的比较域及 0x46、0x59 邻接编码，包含 0x50 与 0x51 双向切换。"
    observation: "沿后逐路读取 array、all、req、readen、writeen、addr 和 addr_rd。"
    comparison: "仅命中路呈现采入 ID、资格和对应位宽地址；未命中路的选择、资格和地址为零，两路请求按采样值广播。"
  - id: C-L2S3-SEL-ALL
    requirement: L2S3-SEL-ALL
    stimulus: "分别以命中与域外 ID 建立全选，交叉 req=0/1 和读写组合，再用活动单选退出。"
    observation: "沿前、沿间和沿后读取两路 array、all、req、readen、writeen 与地址。"
    comparison: "全选沿后两路呈现同一 ID、all=1 和对应样本；非活动沿保持全选；活动单选清除全选并恢复单路门控。"
  - id: C-L2S3-SEL-EMPTY
    requirement: L2S3-SEL-EMPTY
    stimulus: "复位清零后，以 0x00、0x46、0x59 或 0x7F 施加 mbist_all=0、mbist_req=1 的未命中向量，并在输入侧给非零读写资格与载荷。"
    observation: "沿后同时观察两路 req、array、all、readen、writeen、地址、be 和 indata。"
    comparison: "两路 req 反映请求，但入口活动条件为假；选择、全选、读写资格、门控地址和载荷保持复位后的零值，输入侧非零载荷未被采样。"
  - id: C-L2S3-SEL-HOLD
    requirement: L2S3-SEL-HOLD
    stimulus: "分别建立路 0、路 1 和全选历史，再给域外请求或命中但 req=0 的非活动向量，并改变读写与载荷输入。"
    observation: "比较沿前后两路 array、all、readen、writeen、地址和 req。"
    comparison: "已存 ID、全选、资格和门控地址保持；两路 req 独立更新为当前请求样本。"
  - id: C-L2S3-OP-SAMPLE
    requirement: L2S3-OP-SAMPLE
    stimulus: "建立非零旧操作后交叉活动 readen/writeen 的 00、01、10、11，并给非活动变化对照。"
    observation: "沿后逐路比较 readen、writeen、array 和地址。"
    comparison: "活动沿按输入独立更新两资格并按传播资格门控；活动 00 清零资格；非活动沿保持旧资格。"
  - id: C-L2S3-PAY-SAMPLE
    requirement: L2S3-PAY-SAMPLE
    stimulus: "在只读、只写、同高及全选无请求的活动沿送入相互可区分的 be、addr、addr_rd、indata。"
    observation: "沿后读取两路 be、indata 和地址，记录传播资格、请求与子 ACK。"
    comparison: "同一合资格活动沿后四字段成组更新并按两路位宽呈现；只读更新写载荷，只写更新读地址。"
  - id: C-L2S3-PAY-HOLD
    requirement: L2S3-PAY-HOLD
    stimulus: "先采样载荷 A，再以活动 00 切路和非活动但读写为高的向量送入载荷 B，最后给合资格活动更新对照。"
    observation: "比较沿间和每个沿后的两路 be、indata、addr、addr_rd 及传播资格。"
    comparison: "两种保持条件下仍呈现 A 的适配值；活动 00 可用新路呈现旧地址；只有合资格活动沿更新为 B。"
  - id: C-L2S3-PAY-WIDTH-0
    requirement: L2S3-PAY-WIDTH-0
    stimulus: "通过全选建立已知载荷，覆盖两个 13 位地址的 0x000、0x3ff、0x400、0x1fff 与等高低位不同高位样本。"
    observation: "沿后读取路 0 的 10 位 addr/addr_rd、8 位 be、148 位 indata，并读取路 1 的完整地址作对照。"
    comparison: "路 0 地址逐位等于保存值 [9:0]，失去传播时为零；be 与 indata 持续等于完整保存字段。"
  - id: C-L2S3-PAY-WIDTH-1
    requirement: L2S3-PAY-WIDTH-1
    stimulus: "保持路 1 传播，分别改变地址高 3 位、be 位 0 与 7:1、写字位 136 与 137 至 147，再转为仅路 0 传播。"
    observation: "沿后读取路 1 的 13 位地址、1 位 be、137 位 indata，并同拍记录路 0 全宽字段。"
    comparison: "路 1 地址完整呈现且受传播门控；be 仅等于 beReg[0]，indata 仅等于 dataInReg[136:0]，裁去位不影响输出。"
  - id: C-L2S3-ACK-LIVE
    requirement: L2S3-ACK-LIVE
    stimulus: "在空选、单选和全选历史下交叉子 ACK 的四种组合、沿间撤回和请求撤销，并覆盖有限等待。"
    observation: "同拍记录两路子 ACK、两路 req 和 mbist_ack。"
    comparison: "请求样本为 1 时任一路实时 ACK 即抬高 mbist_ack；请求为 0 时 ACK 为低；不按选路过滤、不要求两路同时应答。"
  - id: C-L2S3-RETURN-PHASE
    requirement: L2S3-RETURN-PHASE
    stimulus: "建立路 0 和路 1 旧选路，测试同路连续、双向切换及沿前全选或沿后新选择变化。"
    observation: "沿前记录旧选择与两路子读字，沿后读取新命令输出和完整 mbist_outdata。"
    comparison: "路 0 捕获完整 148 位，路 1 捕获低 137 位且高 11 位为零；返回来源按沿前 ID，不按沿后新选择、全选、请求或 ACK 选择。"
  - id: C-L2S3-RETURN-EMPTY
    requirement: L2S3-RETURN-EMPTY
    stimulus: "以空选或已存域外全选建立前态，驱动互异非零子读字，再施加命中或全选活动沿。"
    observation: "沿前记录选择证据与子读字，沿后读取新命令传播和 148 位 mbist_outdata。"
    comparison: "沿前无命中时读回全零，即使沿后传播打开；命中对照捕获对应非零子字。"
  - id: C-L2S3-RETURN-HOLD
    requirement: L2S3-RETURN-HOLD
    stimulus: "先捕获已知读字，沿间改变两路子读字和至少一路 ACK，再施加非活动上升沿，随后给活动更新对照。"
    observation: "比较沿间、非活动沿后和活动沿后的完整 mbist_outdata，并记录输入与 ACK。"
    comparison: "非活动沿及沿间变化保持旧读字；只有活动上升沿按沿前命中子路更新。"
  - id: C-L2S3-RESET-CMD
    requirement: L2S3-RESET-CMD
    stimulus: "建立全选非零命令和请求，在低相位断言 reset，跨持高上升沿后于沿间释放，再推进首个非复位上升沿。"
    observation: "各相位读取两路 req、array、all、readen、writeen、be、addr、addr_rd、indata 与 mbist_ack。"
    comparison: "断言后下一沿前全部命令字段与 ACK 为零，持高期间保持零；释放后的首个非复位沿才重新采样。"
  - id: C-L2S3-RESET-RETURN
    requirement: L2S3-RESET-RETURN
    stimulus: "从已知非零读字开始，低相位断言 reset；分别在复位持高时施加非活动、全选无请求和命中请求沿，释放后再给两次活动沿。"
    observation: "比较复位前、断言后、持高沿后、释放后首沿和下一活动沿的 mbist_outdata 与选择证据。"
    comparison: "复位断言本身保持旧字；复位稳定且选择清空后，非活动沿保持、活动沿采零；释放后选择重建后下一次活动沿才捕获新字。"
  - id: C-L2S3-RESET-INIT
    requirement: L2S3-RESET-INIT
    stimulus: "核对当前 RTL 初始化分支、实际构建宏、初始化能力与时间零 reset 控制。"
    observation: "静态对照初始化块中的宏、随机化分支和赋值清单；若可控，再观察初始化稳定后且首沿前的公开输出。"
    comparison: "确认实际构建是否启用初始化和随机化分支；非随机化初始块只清九个命令寄存器，读回寄存器在没有历史时不得预设为已知值。"
  - id: C-L2S3-OPEN-CTRL-01
    requirement: OPEN-CTRL-01
    stimulus: "取得匹配配置的控制器协议和生产绑定后，按独立规则发射合法命令。"
    observation: "记录入口发射、接受、字段单位与范围以及目标实际接收。"
    comparison: "按独立合同逐命令核对合法域、保持、接受与字段语义；缺少合同时保持未完成。"
  - id: C-L2S3-OPEN-ACK-01
    requirement: OPEN-ACK-01
    stimulus: "取得目标与控制器 ACK 合同后，对单路、全选和合法等待施加真实目标操作。"
    observation: "同事务记录目标接受、提交、阵列操作、子 ACK、上游 ACK 和控制器解释。"
    comparison: "按独立合同核对完成含义、最迟应答和每个目标终态；叶端反馈不足以关闭。"
  - id: C-L2S3-OPEN-RETURN-01
    requirement: OPEN-RETURN-01
    stimulus: "独立返回合同确认后，发可区分且连续或跨路的真实读命令。"
    observation: "记录目标有效事件、事务身份、返回位宽与字，以及控制器实际采样和消费。"
    comparison: "按独立合同逐事务比较数据、有效周期、归属和唯一消费；缺少消费者观测不能关闭。"
  - id: C-L2S3-OPEN-RESET-01
    requirement: OPEN-RESET-01
    stimulus: "按平台合同在真实在途事务存在时复位，控制释放窗口并给恢复首笔命令。"
    observation: "对齐平台复位、生产者发射、在途身份取消或排空或重试、阵列副作用和首笔有效消费。"
    comparison: "按独立复位规则逐事务确认终态和禁止副作用；叶端清零或保持读字只支持本地检查。"
  - id: C-L2S3-OPEN-EXEC-01
    requirement: OPEN-EXEC-01
    stimulus: "在后续阶段按登记配方实施真实 DUT、独立 expected、checker、覆盖和正反对照。"
    observation: "归档当前基线、构建身份、签名 run、精确 nodeid、种子、比较、覆盖、异常和波形。"
    comparison: "逐项核对当前任务验收要求；保留真实 FAIL/ERROR/XFAIL/SKIP/UNCERTAIN 和未确认项，旧证据不得替代。"
```

## 覆盖目标与退出约定

覆盖政策固定为 `COVERAGE-POLICY.json` 中的 `ucagent-default-coverage-v1`，不得降低目标、删除分箱、缩小交叉或扩大排除范围：

- 任务最低要求：最终原始 RTL 行覆盖率必须严格大于 `60%`。这只是最低门槛，不能替代原 Checker 目标。
- 原生覆盖目标：line `>= 99%`、branch `>= 99%`、toggle `>= 90%`。
- 功能覆盖目标：每个正权重 cover group、point 和 cross 默认 `100%`，除非验证合同在后续阶段给出独立且不削弱原政策的明确依据。
- 所有 active 场景必须使用当前 RTL 的真实受管构建和真实 DUT，具备合法或明确标注为叶级结构诊断的激励、独立 expected、实际字段比较、完成义务及同轮签名证据。
- 覆盖缺口必须逐项说明缺要求、缺用例、缺观察或配置不适用；不能用 DUT 自身输出生成期望，不能把 bin 命中等同于功能正确。

退出判定分为两个层次：

1. **报告交付**：本任务要求交付完整、可追溯的 ToffeeUT 报告。后续阶段必须实际执行受管构建、冒烟、定向、稳定全量和证据审查，报告真实列出已测用例、通过和失败数量、未测范围、覆盖结果、失败归因和残余。真实 `FAIL`、`ERROR`、`XFAIL`、`SKIP`、`UNCERTAIN`、`INCOMPLETE` 必须保留；在缺少独立合同或覆盖未达标时，可以如实交付 `INCOMPLETE` 报告，但不得宣称硬件通过。
2. **硬件通过**：必须同时满足当前基线的受管构建成功、全部必验 active 场景通过、无未归因设施错误或真实设计失败、原生与功能覆盖达到政策目标、覆盖零点审阅完成、所有阻塞性 `OPEN` 已由独立合同和证据关闭。报告交付完成不等于硬件通过；残余登记也不能自动豁免必验缺口。

## 来源与规格复核

`UTProject(action="inspect")` 的当前盘点中 `documents` 与 `independent_requirement_sources` 均为空，因此按 `guide_doc/ut_stages.md` 不生成或补造逐行来源映射；待提供可逐物理行审阅的独立接口、控制器、目标或平台合同后，再重启来源映射阶段。本轮复核范围限定为当前 `inputs/rtl/L2Slice_3.sv`、`ut_project/results/input_inventory.json`、`baseline.json`、`COVERAGE-POLICY.json`、本设计规格以及只读 `previous_project` 历史规格，未读取或借用旧运行收据作为当前证据。

| 复核项 | 核对结果 | 状态与后续动作 |
| --- | --- | --- |
| 行为族与需求归属 | 6 个行为族覆盖全部 22 个需求，未使用“其他”兜底；17 个叶级需求及 5 个跨边界或执行义务均有唯一归属 | 结构关系一致；不表示行为已验证 |
| 独立行为、相位与字段 | 逐项对照当前 RTL 第 84 至 215 行、35 个公开端口及需求/检查点：比较域 `0x47` 至 `0x58`、活动/非活动更新条件、请求独立采样、两路门控、地址与载荷位宽适配、沿前返回选择、实时 ACK 和异步复位均已写出 | 均为 `inferred` 或 `open`；没有 `confirmed` 功能依据 |
| 检查点与观察精度 | 22 个需求均有唯一 checkpoint，明确刺激、沿/沿间观察、字段级比较和有限完成窗口；路 0 地址高 3 位、路 1 掩码高 7 位、路 1 写字高 11 位、路 1 返回高 11 位及缺少 `ready`/`valid`/标签/消费观测均保留在 `OBS-L2S3-*` 与 `OPEN-*` | 需消费者或目标合同与真实对齐证据才能关闭；不能由端口现状替代 |
| 规格一致性修正 | 本轮未发现需求编号错链、检查点漏项或行为族遗漏；补充本复核记录，并修正末尾阶段说明，禁止把规格分析写成动态验证完成 | 已同步写入本文件 |
| 未确认项 | `OPEN-CTRL-01`、`OPEN-ACK-01`、`OPEN-RETURN-01`、`OPEN-RESET-01`、`OPEN-EXEC-01` 均缺少本轮独立输入或当前执行证据 | 保留原状态、关闭条件和 `next_action`，不自行降级为通过或豁免 |

本阶段完成功能规格分析、需求归属、检查点初稿和来源复核，不运行 DUT，也不对当前 RTL 给出功能通过结论。后续构建、环境、独立模型、检查器、场景、覆盖和执行证据分别由授权阶段补齐并接受原 Checker 验收；缺少独立合同或覆盖未达标时仍维持 `INCOMPLETE` 与 OPEN，不得宣称硬件通过。
