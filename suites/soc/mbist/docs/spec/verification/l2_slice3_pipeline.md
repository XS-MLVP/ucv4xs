
# l2_slice3_pipeline 验证规格

## 本轮绑定与证据边界

本规格服务于 `mbist/l2_slice3_pipeline`（顶层 `L2Slice_3`）在当前公开主线 `public-9b0eeb0a5`、commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`、`DefaultConfig` 下的 ToffeeUT 复验。当前 RTL 为 `inputs/rtl/L2Slice_3.sv`，217 个物理行，SHA-256 为 `c4251de7d9dba7ed76c9de94a372b6346ebaf29629b078d610ab3008feb3a2a0`。历史设计规格记录的旧 RTL 指纹为 `7369067edd8a0238229a9e0c9ee34396218fc71099db0f798ce91c1569fa0fb1`，且旧总判定为 `INCOMPLETE`；旧 RTL 字节、旧包、旧收据和旧运行均未作为本轮证据。

当前 `UTProject(action="inspect")` 的输入盘点为 `documents: {}`、`independent_requirement_sources: []`。因此本轮没有可标为 `confirmed` 的独立功能合同，设计规格中的 17 项叶级要求均为 `inferred`，5 项跨边界或执行义务均为 `open`。本阶段只维护验证规格中的行为划分、场景、独立判据、完成义务和范围，不运行 DUT，也不填写尚未执行的 `pass` 或 `fail`。历史 `previous_project` 仅用于核对节点命名、场景结构和可复用思路；其旧基线结论不迁移到本轮。

需求、检查点和场景沿设计主规格的同一后缀对应：`L2S3-*` 为设计要求，`C-L2S3-*` 为检查点，`S-L2S3-*` 为验证场景。当前 RTL 的可见结构与设计主规格逐项对应；由于本轮未提供旧 RTL 原件，不能声称完成了旧新 RTL 的逐字节差异审计，只能声明当前 RTL 指纹、当前端口/结构核对结果和节点对应关系。所有后续动态结论必须绑定本轮构建身份、签名运行、精确节点、种子、比较记录和覆盖数据。

## 端口角色、事务词表与有限观察

| 角色 | 生产者或接收端职责 | 公开端口与观察约定 |
| --- | --- | --- |
| 平台生产者 | 在时钟低相位控制 `clock` 与高有效 `reset`；决定复位断言、持高跨沿和释放窗口。 | `reset=1` 对九个命令寄存器为异步清除，`pipelineDataOutReg` 没有直接复位赋值。上升沿用于命令和请求采样；冷启动时间零不由本层单独证明。 |
| 上游 MBIST 控制器 | 在 DUT 的 `mbist_*` 输入上生产完整命令向量；入口没有 `ready`，`mbist_req` 是保持电平，不能把某个时钟沿自动当作产品接受事件。 | 输入为 `mbist_array[6:0]`、`mbist_all`、`mbist_req`、`mbist_readen`、`mbist_writeen`、`mbist_be[7:0]`、`mbist_addr[12:0]`、`mbist_addr_rd[12:0]`、`mbist_indata[147:0]`。 |
| 路 0 目标端点（Directory_3 侧） | 接收 DUT 的 `toNextPipeline_0_*` 命令；同时作为反馈生产者驱动 `toNextPipeline_0_ack` 与 `toNextPipeline_0_outdata[147:0]`。 | 目标侧观察者在每个约定采样点核对路 0 的 `array`、`all`、`req`、`readen`、`writeen`、`be[7:0]`、`addr[9:0]`、`addr_rd[9:0]`、`indata[147:0]`。 |
| 路 1 目标端点（DataStorage_3 侧） | 接收 DUT 的 `toNextPipeline_1_*` 命令；同时作为反馈生产者驱动 `toNextPipeline_1_ack` 与 `toNextPipeline_1_outdata[136:0]`。 | 目标侧观察者核对路 1 的 `array`、`all`、`req`、`readen`、`writeen`、`be`、`addr[12:0]`、`addr_rd[12:0]`、`indata[136:0]`。 |
| 上游反馈观察者 | 接收 `mbist_ack` 与 `mbist_outdata[147:0]`；没有返回 `valid`、标签、消费者 `ready` 或消费握手。 | ACK 可在稳定组合窗口读取，并在上升沿前后复查；读字只能在公开端口观察其捕获与保持，不能据此证明目标有效、归属或消费者已经消费。 |

本文用 `(ID, all, req, RW, P)` 表示一个叶级命令样本。`ID` 是 7 位原始编码；`RW=(readen, writeen)`；`P=(be, addr, addr_rd, indata)`，其中两个地址均按 13 位原始端口字处理。这里的“地址”是一个 13 位编码，不代表已确认的字节地址、阵列坐标或单位。`E_n−` 表示第 `n` 个上升沿前的稳定快照，`E_n+` 表示沿后寄存器和组合输出稳定后的快照；`I` 表示不推进时钟的低相位稳定输入窗口。每个场景都要求同时记录实际输入、相关输出、相位和沿号，不能只记录测试结束状态。

活动沿的叶级结构条件是：`mbist_all=1`，或 `mbist_req=1` 且 `mbist_array` 属于 `0x47` 至 `0x58`。命中域分为路 0 的 `0x47..0x50` 与路 1 的 `0x51..0x58`；其他编码在本层均按未命中候选处理。请求样本与活动条件分开：每个非复位上升沿都可以更新已采样请求，但只有活动沿才更新选择、全选、读写资格和载荷。上述条件均为从当前 RTL 推导的结构候选，不是已确认的产品协议。

场景使用以下可区分的固定载荷和读字，期望值由输入历史、固定位型和独立整数投影计算，不从 DUT 输出读取答案：

- `A=(be=0xA5, addr=0x1555, addr_rd=0x0AAA, indata=(1<<147)|(1<<136)|0x25)`。
- `B=(be=0x5A, addr=0x1A56, addr_rd=0x03AB, indata=(1<<137)|0x4A)`。
- `C=(be=0x81, addr=0x0401, addr_rd=0x1C02, indata=(1<<146)|0x93)`。
- `D=(be=0x3C, addr=0x1387, addr_rd=0x1123, indata=(1<<135)|0xE4)`。
- 子读字 `U0=(1<<147)|(1<<142)|0x15`、`U1=(1<<136)|0x2A`；替代字 `V0=U0^(1<<140)^0x60`、`V1=U1^(1<<136)^0x55`。路 0 的完整 148 位和路 1 的 137 位均可区分。
- `H∅` 表示复位后 `reset=0`、两路命令字段和 `mbist_ack` 均为零、尚未建立已知读字的空选历史；冷启动 `mbist_outdata` 在未取得时间零证据前不设预期。`H0` 表示已存路 0 选择，`H1` 表示已存路 1 选择，`H*` 表示已存全选；每个历史都同时记录建立它的输入样本、沿号和已采样请求。

定向与抽样理由如下：18 个命中 ID 本身是小而完整的比较域，逐值取样并补 `0x50↔0x51` 双向切换；域外空间只取相邻拒绝 `0x46`/`0x59`、两端 `0x00`/`0x7F` 以及无请求命中对照，剩余编码归入同一未命中结构类，不能声称逐码验证。`all`/`req`、`RW` 和两路子 ACK 各有四个二值组合，可在小域内定向交叉。13 位地址不枚举全部 8192 个值，而分别取 `0x000`、`0x3ff`、`0x400`、`0x1fff`、`0x0155`、`0x0555`、`0x0955`、`0x1155` 及单独翻转位 10、11、12，检查裁剪、门控和坐标差异；148 位写字和读字只取能区分位 136、137、147、零扩展和保持关系的固定样本与单比特对照。这样不构造无依据的全笛卡尔积，也不把非法组合扩充成“正常功能”。

## 等价类与类别×结果域矩阵

### 输入与历史的等价类

| 类/组合 ID | 合法前提与历史 | 合并或拆分依据 | 可区分样本与错误差异 | 关联要求/场景 |
| --- | --- | --- | --- | --- |
| `ID-L0` | `reset=0`，活动沿且 `all=0`，ID 在 `0x47..0x50`。 | 当前结构对路 0 使用同一比较域；但每个编码都保留边界与切换样本。 | 只开路 0；用 `0x47`、`0x50`、`0x50→0x51` 区分区间偏移和沿间直通。 | `L2S3-SEL-HIT`、`S-L2S3-SEL-HIT` |
| `ID-L1` | `reset=0`，活动沿且 `all=0`，ID 在 `0x51..0x58`。 | 当前结构对路 1 使用同一比较域；保留完整 13 位地址与裁剪字段。 | 只开路 1；用 `0x51`、`0x58`、`0x51→0x50` 区分反向切换和字段错误。 | `L2S3-SEL-HIT`、`S-L2S3-SEL-HIT` |
| `ID-OUT` | `reset=0`，`all=0`，ID 为 `0x46`、`0x59`、`0x00`、`0x7F` 等域外编码。 | 当前结构将这些编码归为未命中；生产合法性仍由 `OPEN-CTRL-01` 保留。 | 同一域外向量在 `H∅` 与 `H0/H1/H*` 下分别表现为不建立选择和保持旧选择。 | `L2S3-SEL-EMPTY`、`L2S3-SEL-HOLD` |
| `ALL-REQ` | `all`、`req` 的 `00/01/10/11` 四种组合，分别从空选、单选和全选前态进入。 | 全选直接构成活动条件；请求样本独立于活动条件。 | `all=1,req=0` 打开两路但仍采样请求为零；`all=0,req=1` 只在命中 ID 时活动；`req` 撤销不改变旧选择。 | `L2S3-REQ-BROADCAST`、`L2S3-SEL-ALL`、`L2S3-SEL-HOLD` |
| `RW-PAY` | 活动沿的 `RW=00/01/10/11`，并交叉非活动沿。 | 读写资格独立采样；载荷更新只在活动且至少一项资格为高时发生。 | 活动 `00` 清零资格并保留旧载荷；只读也采写字，只写也采读地址；非活动不更新载荷。 | `L2S3-OP-SAMPLE`、`L2S3-PAY-SAMPLE`、`L2S3-PAY-HOLD` |
| `WIDTH` | 已知保存地址、掩码、写字，并交叉传播路。 | 路 0 导出地址低 10 位，路 1 导出完整 13 位；路 1 掩码取位 0、写字取低 137 位。 | 改变高位只在相应路可辨；关闭传播路时地址归零而掩码/写字仍持续呈现。 | `L2S3-PAY-WIDTH-0`、`L2S3-PAY-WIDTH-1` |
| `ACK-FEEDBACK` | 已知 `reqReg` 与两路子 ACK 的 `00/01/10/11`，在无沿窗口和请求撤销沿前后观察。 | 当前结构为 `mbist_ack = reqReg & (ack0 | ack1)`；目标完成含义未确认。 | 未选路或空选反馈也能抬高 ACK；请求撤销前 ACK 保持、撤销沿后归零；全选不等待两路同时应答。 | `L2S3-ACK-LIVE`、`S-L2S3-ACK-LIVE` |
| `RETURN-SOURCE` | 沿前 `arrayReg` 为空选、路 0、路 1 或全选；活动沿前后子读字可区分。 | 返回来源取沿前 ID；路 0 为 148 位，路 1 为 137 位高零扩展；活动条件决定是否捕获。 | 双向切路时 E+ 读字仍取旧路；空选或域外全选取零；非活动沿和沿间变化保持旧字。 | `L2S3-RETURN-PHASE`、`L2S3-RETURN-EMPTY`、`L2S3-RETURN-HOLD` |
| `RESET-INIT` | 非零命令与已知读字后异步断言复位，跨持高沿并释放；另核对实际初始化分支。 | 命令寄存器有异步复位，读回寄存器没有直接复位；冷启动取决于实际编译分支。 | 复位断言立即清命令但保持读字；持高活动沿采零、非活动沿保持；释放后首个活动沿仍按空选，第二个活动沿才取新路。 | `L2S3-RESET-CMD`、`L2S3-RESET-RETURN`、`L2S3-RESET-INIT` |

### 类别 × 结果域

下表的 `planned` 只表示后续将按场景执行并比较，不是 PASS；`gap` 表示缺少独立判据或观察；`na` 表示当前公开接口没有该结果域；`out-of-domain` 表示责任由其他模块或系统层承接。所有非 `planned` 项都给出原因和关闭方向。

| 设计行为组 | 正常单路/全选结果 | 边界、切换与保持 | 复位或初始化结果 | 产品结果域或外部承接 |
| --- | --- | --- | --- | --- |
| `G-L2S3-SELECT` | `planned`：`SEL-HIT`、`SEL-ALL` 检查单路与全选传播 | `planned`：`SEL-EMPTY`、`SEL-HOLD` 检查空选、相邻域外和保持 | `planned`：`RESET-CMD` 检查复位后空选与首沿重建 | `gap`：`OPEN-CTRL-01` 的真实生产合法性、字段语义和入口接受尚未确认 |
| `G-L2S3-PAYLOAD` | `planned`：`OP-SAMPLE`、`PAY-SAMPLE` 检查四种 RW 与整组更新 | `planned`：`PAY-HOLD`、`PAY-WIDTH-0/1` 检查活动 00、非活动保持和位宽边界 | `planned`：复位命令清除覆盖九个命令寄存器 | `gap`：`OPEN-CTRL-01`、`OPEN-ACK-01` 承接地址单位、掩码/写字消费和目标提交 |
| `G-L2S3-ACK` | `planned`：`REQ-BROADCAST`、`ACK-LIVE` 检查请求广播与组合真值 | `planned`：`ACK-LIVE` 检查撤销、未选路反馈和有限等待 | `planned`：复位清请求后 ACK 为零 | `gap`：`OPEN-ACK-01` 的真实接受、提交、阵列完成和活性；`na`：本层无错误码/重放码接口 |
| `G-L2S3-RETURN` | `planned`：`RETURN-PHASE` 检查沿前选源和两路位宽 | `planned`：`RETURN-EMPTY`、`RETURN-HOLD` 检查空选取零、沿间与非活动保持 | `planned`：`RESET-RETURN` 检查复位断言、持高沿和释放后两沿 | `gap`：`OPEN-RETURN-01` 的返回有效、事务归属、消费者位语义和真实消费 |
| `G-L2S3-RESET` | `planned`：`RESET-CMD`、`RESET-RETURN` 检查本地命令清除与读回独立行为 | `planned`：`RESET-RETURN` 区分非活动与活动持高沿 | `gap`：`RESET-INIT` 需要本轮构建宏、初始化能力和时间零 reset 证据 | `gap`：`OPEN-RESET-01` 的平台释放、在途取消/排空/重试、阵列副作用和首笔有效返回 |
| `G-L2S3-EXEC` | `gap`：`OPEN-EXEC-01` 尚缺本轮受管构建、冒烟、定向和稳定全量 | `gap`：尚缺本轮正反对照、覆盖审查和逐例归因 | `gap`：尚缺本轮构建分支与时间零证据 | `gap`：后续执行证据不得由旧收据、旧包或旧运行替代 |
| 目标内部阵列与错误响应 | `out-of-domain`：`S-L2S3-ARRAY-INTERNAL` 由目标/系统 MBIST 承接 | `out-of-domain`：阵列故障注入、修复和内部状态不在当前闭包 | `out-of-domain`：目标内部复位策略由目标合同承接 | `na`：当前端口没有错误码/重放码；`OPEN-ACK-01` 保留可能的协议语义 |

## 独立判据与可区分性

### Oracle 来源、身份与粒度

| 判据对象 | 独立来源或固定答案 | 适用范围与边界 |
| --- | --- | --- |
| 选择、门控、请求和载荷投影 | 预先冻结的输入事件表、命令向量、无符号整数位投影（地址按端口原始 13 位编码，路 0 取低 10 位，路 1 取低 137 位写字、掩码取位 0）以及同输入不同前态的成对对照。 | 可独立验证位型、沿后保持和门控差异；选择/更新相位本身来自当前 RTL 结构候选，不是已确认产品合同。期望不得读取 DUT 输出或内部寄存器。 |
| ACK 真值 | 独立的布尔真值表 `req_sampled && (ack0 || ack1)`，配合无沿窗口、沿前和沿后固定反馈组合。 | 可验证公开组合关系、未选路反馈和请求撤销；不能证明目标接受、提交、阵列完成或任何响应期限。 |
| 读回捕获与保持 | 预先给定的 `U0/U1/V0/V1` 子读字、位宽零扩展规则、沿前已存路选择和活动条件；活动沿后固定字与保持窗口对照。 | 可区分旧路/新路、空选、位宽和保持错误；不能证明返回 `valid`、事务归属或消费者消费。 |
| 复位命令清除 | 复位断言后的固定零向量，以及异步断言、持高跨沿和释放首沿的成对相位。 | 只证明当前公开端口的本地命令清零与重采；平台在途恢复和首笔有效返回仍由 `OPEN-RESET-01` 承接。 |
| 冷启动初始化 | 当前 RTL 初始化分支的静态结构候选、后续构建宏/初始化能力回执和时间零观测。 | 当前 `RESET-INIT` 为 `gap`；在没有实际构建证据和平台时间零控制前，不预设 `mbist_outdata` 冷值。 |
| 产品合法性、目标和消费者结果 | 目前无独立输入合同。 | `OPEN-CTRL-01`、`OPEN-ACK-01`、`OPEN-RETURN-01`、`OPEN-RESET-01` 保持 `open`，不能由叶级结构候选替代。 |

身份与粒度必须分开：7 位 `mbist_array`/`toNextPipeline_*_array` 是 ID 编码；13 位 `mbist_addr`/`mbist_addr_rd` 是原始端口编码，路 0 的低 10 位是位宽投影，不是已确认的物理地址；8 位 `mbist_be` 是按位掩码候选，路 1 只取位 0 是结构候选；148 位与 137 位字按端口字比较，不能把整体地址范围、槽号或返回字倒推为事务身份。读回没有标签和消费握手，因此叶级读字只能关联到已记录的沿前选择历史，不能关联到产品事务。

### 参考模型接口与依据等级

当前 `model.py` 只从显式输入历史和固定位投影生成 expected，不读取 DUT actual，也不从返回端口倒推事务身份。自检入口为 `tests/test_reference_model.py`，使用 `pytest.mark.selftest` 与 `pytest.mark.modelcheck` 分类；这些节点只核对模型与 checker 的固定性质，不产生 DUT 功能覆盖或功能通过结论。

| 模型入口 | 状态、身份、单位与相位绑定 | 依据等级与适用范围 | 未证明范围 |
| --- | --- | --- | --- |
| `project_commands` | 调用者显式给出 `lanes`、`header`、`payload` 和指定沿的 `sampled_req`；输出对应沿后或稳定沿间的两路投影，所有地址均为原始端口编码。 | `Basis.STRUCTURAL`：请求广播、门控、地址裁剪、路 1 掩码/写字裁剪及连续载荷呈现来自当前 RTL 的结构候选。 | 不证明生产合法域、入口接受、物理地址单位或目标实际消费。 |
| `live_ack` | 输入为已采样请求和稳定组合窗口中的完整两路反馈，不读取当前未采样的 `mbist_req`。 | `Basis.STRUCTURAL` 或固定布尔性质：只核对 `sampled_req && (ack0 || ack1)` 的公开真值。 | 不证明目标接受、提交、阵列完成、全选应答规则或响应活性。 |
| `sampled_return` | `old_lane` 是独立记录的沿前选择；`None` 仅表示已建立空选，保持样本复用先前已知答案，完整反馈按 148/137 位无符号端口字输入。 | `Basis.STRUCTURAL`：活动沿旧路捕获、路 1 高位零扩展及保持候选。 | 不证明返回 `valid`、事务标签、归属、消费时点或路 1 高位的产品语义。 |
| `RESET_COMMANDS` | 绑定稳定复位断言或释放窗口，显式比较两路零命令和 `mbist_ack=0`，不命名 `mbist_outdata`。 | `Basis.STRUCTURAL`：当前异步命令清零和 ACK 组合候选。 | 不预设冷启动读字，不证明平台复位释放、在途取消/排空/重试或恢复首笔。 |
| `Expected` | 可绑定 `Phase`、完整驱动输入和选中的输出字段；未命名字段不比较，允许实现自由度时避免过严断言。 | 只允许 `Basis.STRUCTURAL` 或 `Basis.PROPERTY`；当前输入盘点为空，刻意不提供 `confirmed` 等级。 | 不能把 `structural candidate`、bin 命中或省略的比较伪装成独立合同确认。 |

### 与代表性错误的正反对照

| 场景组 | 可区分的正确/错误观察 | 代表性错误与配对控制 |
| --- | --- | --- |
| `SEL-HIT`、`SEL-ALL`、`SEL-EMPTY`、`SEL-HOLD` | 同一 ID 跨 `0x50/0x51` 时换路；相同域外向量在 `H∅` 不建立选择、在 `H0/H1/H*` 保持旧选择；全选在 `req=0` 仍打开两路。 | 比较域偏一位、沿间直通、未命中误清旧状态、全选错误依赖 `req`。每个错误都能由边界或前态对照拒绝。 |
| `OP-SAMPLE`、`PAY-SAMPLE`、`PAY-HOLD` | 活动 `00` 清零资格但保留 A 载荷；同一 B 在非活动沿保持、在合资格活动沿更新；只读也改变写载荷，只写也改变读地址。 | 读写资格交叉、要求读写同时为高、活动 `00` 清零或误采载荷、非活动误采载荷。 |
| `PAY-WIDTH-0`、`PAY-WIDTH-1` | 路 0 只呈现地址低 10 位；路 1 呈现完整 13 位地址但掩码只取位 0、写字只取低 137 位；关闭传播路时地址归零而连续呈现字段仍保留。 | 选错位段、地址互换、裁剪边界偏移、误门控掩码/写字、把路 1 高位当作保留位。 |
| `REQ-BROADCAST`、`ACK-LIVE`、`RETURN-HOLD` | 已采样 `req=1` 时单个未选路子 ACK 在无沿窗口抬高 ACK；请求撤销后 E− 仍高、E+ 才低；子读字和 ACK 在沿间变化不直接改 `mbist_outdata`。 | 用当前未采样 `req` 门控、把 ACK 注册一拍、按选路过滤 ACK、全选等待双 ACK、读字组合直通。 |
| `RETURN-PHASE`、`RETURN-EMPTY` | 双向切路时 E+ 读字取沿前旧路而命令取沿后新路；路 0 保留 148 位，路 1 高 11 位为零；域外已存全选不混合两路。 | 同沿误取新路、全选混合两路、读回依赖 ACK/当前资格、路 1 高位符号扩展或残留。 |
| `RESET-CMD`、`RESET-RETURN` | 复位断言立即清命令但保留已知读字；持高非活动沿保持读字、活动沿采零；释放后首个活动沿仍为空选，第二个活动沿才取新路。 | 命令同步清除、漏清字段、复位直接清读字、持高一律冻结、释放直通。 |

这些对照证明预期不是把 DUT 端口抄回作为答案：固定向量、输入事件表和独立位/布尔计算先于观察确定；同时保留每个正常样本和至少一个能拒绝代表性错误算法的对照。它们仍只属于叶级结构诊断，产品正确性由独立合同决定。

## 场景与机读矩阵

```yaml
kind: verification
dut: l2_slice3_pipeline
behavior_matrix:
  - scenario: S-L2S3-REQ-BROADCAST
    outcome: "两路请求沿采样、沿间保持及请求撤销"
    status: planned
  - scenario: S-L2S3-SEL-HIT
    outcome: "路 0/路 1 比较域、边界和双向切换"
    status: planned
  - scenario: S-L2S3-SEL-ALL
    outcome: "全选广播、非活动保持和活动退出"
    status: planned
  - scenario: S-L2S3-SEL-EMPTY
    outcome: "空选历史下域外请求不建立选择"
    status: planned
  - scenario: S-L2S3-SEL-HOLD
    outcome: "已选历史对域外与无请求向量的保持"
    status: planned
  - scenario: S-L2S3-OP-SAMPLE
    outcome: "四种读写资格采样与非活动对照"
    status: planned
  - scenario: S-L2S3-PAY-SAMPLE
    outcome: "合资格活动沿整组载荷更新"
    status: planned
  - scenario: S-L2S3-PAY-HOLD
    outcome: "活动 00 与非活动沿的载荷保持"
    status: planned
  - scenario: S-L2S3-PAY-WIDTH-0
    outcome: "路 0 地址低位裁剪、门控与连续载荷"
    status: planned
  - scenario: S-L2S3-PAY-WIDTH-1
    outcome: "路 1 全地址、最低掩码位和写字截断"
    status: planned
  - scenario: S-L2S3-ACK-LIVE
    outcome: "ACK 真值、未选路反馈、撤销和有限等待"
    status: planned
  - scenario: S-L2S3-RETURN-PHASE
    outcome: "沿前选源、同路连续和双向切路"
    status: planned
  - scenario: S-L2S3-RETURN-EMPTY
    outcome: "空选或域外全选捕获零字"
    status: planned
  - scenario: S-L2S3-RETURN-HOLD
    outcome: "沿间与非活动沿保持、活动沿更新"
    status: planned
  - scenario: S-L2S3-RESET-CMD
    outcome: "异步命令清除、持高跨沿和释放首沿"
    status: planned
  - scenario: S-L2S3-RESET-RETURN
    outcome: "复位断言保持、持高活动差异和释放后两活动沿"
    status: planned
  - scenario: S-L2S3-RESET-INIT
    outcome: "初始化分支、实际构建宏和时间零复位证据"
    status: gap
    reason: "当前输入只提供 RTL 结构候选，尚缺本轮构建回执、初始化能力、实际宏和平台时间零 reset；取得构建与平台合同后再补前沿观察。"
  - scenario: S-L2S3-OPEN-CTRL-01
    outcome: "生产合法性、字段语义和入口接受"
    status: gap
    reason: "当前没有匹配基线的控制器协议或生产接线证据；域外 ID、全选无请求、读写同高等只能作为叶级诊断，不能证明生产可达或协议接受。"
  - scenario: S-L2S3-OPEN-ACK-01
    outcome: "目标真实接受、提交、阵列完成和活性"
    status: gap
    reason: "公开端口只有子 ACK 与上游 ACK 电平，缺少目标接受、提交、阵列操作和响应期限的独立观测；需目标和控制器合同及逐笔对齐证据。"
  - scenario: S-L2S3-OPEN-RETURN-01
    outcome: "返回有效、事务归属、位语义和消费者消费"
    status: gap
    reason: "公开端口没有返回 valid、标签或消费者握手，且没有独立返回合同；需两目标和控制器补返回规则、数据归属及真实消费证据。"
  - scenario: S-L2S3-OPEN-RESET-01
    outcome: "平台复位释放、在途处置、阵列副作用和首笔有效返回"
    status: gap
    reason: "当前没有平台释放、在途取消/排空/重试、阵列终态和首笔有效消费的独立合同或对齐观测；本地清零与读回行为不能关闭该义务。"
  - scenario: S-L2S3-OPEN-EXEC-01
    outcome: "本轮受管构建、冒烟、定向、稳定全量和证据审查"
    status: gap
    reason: "本阶段未运行 DUT，且当前没有本轮签名构建、运行、覆盖和波形证据；旧收据和旧包不得替代当前基线证据。"
  - scenario: S-L2S3-RESPONSE-ERROR
    outcome: "错误码或重放响应码"
    status: na
    reason: "当前叶级公开接口只有两路子 ACK、上游 ACK 和读字，没有错误码或重放码端口；其是否存在由 OPEN-ACK-01 的目标/控制器合同决定。"
  - scenario: S-L2S3-ARRAY-INTERNAL
    outcome: "目标内部阵列算法、故障注入和修复状态"
    status: out-of-domain
    reason: "当前 DUT 闭包只包含 MBIST Pipeline，不包含 Directory_3/DataStorage_3 的阵列实现、故障注入和修复逻辑；由目标和系统 MBIST 验证承接。"
scenarios:
  - id: S-L2S3-REQ-BROADCAST
    requirement: L2S3-REQ-BROADCAST
    stimulus: "平台生产者令 reset=0；上游 MBIST 控制器在低相位建立 H∅、H0、H1 或 H*，先在稳定输入窗口把 mbist_req=0 并保持其他输入，经上升沿 E0 收低。随后在低相位把 mbist_req=1，同时给 ID=0x46、all=0、RW=00 和 P=B，经上升沿 E1；再把 mbist_req=0、toNextPipeline_0_ack=1 经 E2；最后给 ID=0x51、all=1、mbist_req=0、RW=00、P=B 经 E3。两路子读字保持可区分，所有改动在时钟低相位稳定后再观察。"
    expected: "每个历史的 E0+ 两路 toNextPipeline_*_req 都为 0；E1+ 两路 req 都等于已采样的 mbist_req=1，即使 ID 未命中或未选路；撤销的 E2− 两路 req 仍为 1 且 mbist_ack 为 1，E2+ 两路 req 和 mbist_ack 都为 0；E3+ 两路 all 为 1 但两路 req 和 mbist_ack 仍为 0。沿间只允许反馈组合变化，不推进时钟。"
    oracle: "检查点 C-L2S3-REQ-BROADCAST 的输入事件表与独立布尔关系。两路 req 的固定答案来自 mbist_req 历史，ACK 由已采样请求与两路子 ACK 的独立真值表计算，不读取 DUT 输出作为答案。"
    completion: "对每个历史在 E−、E+ 和无沿 I 窗口由两路目标侧观察者及上游反馈观察者比较两路 req、mbist_ack；至少完成一次空选/未选路置位、一次请求撤销和一次 all=1 但 req=0 的对照，并保留相位、沿号和实际输入。"
    status: active
  - id: S-L2S3-SEL-HIT
    requirement: L2S3-SEL-HIT
    stimulus: "从 H∅ 令 reset=0、mbist_all=0、mbist_req=1，由上游控制器逐沿遍历 ID=0x47 至 0x58；RW 在 10 与 01 间交替，两个地址、be 和 indata 使用 A/B 等可区分载荷，并保持每个新向量到 E−。另完成 0x50→0x51 与 0x51→0x50 两次活动切换。域外邻接 0x46/0x59 的相同前态由 SEL-EMPTY 与 SEL-HOLD 补对照。"
    expected: "每个 E− 仍呈现上一沿建立的门控字段；E+ 只有 ID 所属的路呈现采入 ID、all=0、req=1、采样后的 RW 和对应位宽地址，另一路 array、all、readen、writeen、addr、addr_rd 为零，两路 req 都为 1。路 0 地址取低 10 位，路 1 地址取完整 13 位；两路 be/indata 按各自宽度呈现已采样载荷。"
    oracle: "检查点 C-L2S3-SEL-HIT、设计主规格的路由表和独立整数位投影。按预先冻结的编码表逐项给出唯一命中路及地址裁剪值，编码表和期望不通过运行端口反推。"
    completion: "完成 18 个命中编码和两个方向切换的每个活动沿；每个沿前、沿后同拍比较两路 array、all、req、RW、addr、addr_rd、be、indata，确认未开路门控为零且没有沿间直通。"
    status: active
  - id: S-L2S3-SEL-ALL
    requirement: L2S3-SEL-ALL
    stimulus: "从已知 H0 开始，上游控制器先在 E1 给 ID=0x51、all=0、req=0、RW=10、P=B 作非活动对照；在 E2 只把 all 置 1。再分别用 ID=0x51/0x59 与 req=0/1 的四种组合建立全选，各送可区分的 RW 与 P；随后给 ID=0x50、all=0、req=0、RW=01、P=D 经过一个非活动沿，再给 ID=0x50、all=0、req=1、RW=01、P=D 经过活动沿退出全选。"
    expected: "E1+ 仍为路 0 门控；E2+ 两路 array 都呈现采入 ID、all=1、req=0，且 RW 与地址按同一输入适配。四种全选组合的 E+ 两路选择与资格相同，req 按当沿 mbist_req 采样；非活动沿保持全选；退出沿两路 all=0，仅路 0 呈现命中，未选路门控字段归零。"
    oracle: "检查点 C-L2S3-SEL-ALL 的结构候选与输入向量固定关系。all 从 0 翻到 1 的同输入对照、ID 域外/命中对照和单路退出对照均由预先给定事件表确定，不由当前 DUT 输出选择答案。"
    completion: "完成非活动对照、四种全选组合、一次非活动保持和一次活动退出；每个 E−/E+ 同拍比较两路 array、all、req、readen、writeen、两个地址及载荷，确认全选不依赖 req，退出沿清除 all。"
    status: active
  - id: S-L2S3-SEL-EMPTY
    requirement: L2S3-SEL-EMPTY
    stimulus: "每个子例由平台生产者先复位并在低相位释放，得到 H∅；上游控制器分别给 ID=0x46、0x59、0x00、0x7F，mbist_all=0、mbist_req=1、RW=11、P=B，经一个上升沿。两路子 ACK 置 00，两路子读字置非零且互异；输入载荷 B 的可见位与复位后的零值不同。"
    expected: "E+ 两路 req 都变为 1，但入口活动条件为假；两路 array、all、readen、writeen、addr、addr_rd 保持零，be/indata 也保持复位后的零值，mbist_ack 为 0。输入侧非零 P=B 不得被采样到任何可见载荷端口。"
    oracle: "检查点 C-L2S3-SEL-EMPTY 的固定零历史与独立位型。复位建立的零前态和当前 req=1 的答案由输入历史固定，域外编码表预先冻结；零字不被解释为产品接受。"
    completion: "四个域外编码各完成一个沿前/沿后观察，并由两路目标侧观察者比较全部命令字段、上游观察者比较 ACK；核对复位前态确实为零且非零载荷未被采样。"
    status: active
  - id: S-L2S3-SEL-HOLD
    requirement: L2S3-SEL-HOLD
    stimulus: "分别从 H0、H1、H* 建立已知 ID/all/RW/P=A，并用一个活动沿使旧资格和载荷可辨；上游控制器随后依次送入与 SEL-EMPTY 相同的四个域外向量，再给一个命中但 mbist_req=0 的向量 (ID=0x47, all=0, req=0, RW=00, P=C)。每个向量在低相位稳定后观察 E− 和 E+。"
    expected: "域外或无请求命中的非活动沿不改变旧 array、all、readen、writeen 和门控地址；旧 be/indata 按 A 的相应宽度保持。前四个沿两路 req 按当前 mbist_req 采样为 1，最后一个沿两路 req 变为 0；相同域外输入在 H0/H1/H* 分别保持旧选路，而不是回到空选。"
    oracle: "检查点 C-L2S3-SEL-HOLD 的结构保持候选、已知 A 的固定位型和同输入不同历史对照。旧选择、旧载荷与当前输入在预冻结事件表中独立列出。"
    completion: "对三个历史各完成五个挑战沿；每个 E−/E+ 由两路目标侧观察者比较 array、all、RW、两地址、be、indata，并由上游观察者比较两路 req，确认沿间无直通且全选保持可见。"
    status: active
  - id: S-L2S3-OP-SAMPLE
    requirement: L2S3-OP-SAMPLE
    stimulus: "从 H* 开始，上游控制器经 E1 给 (0x50, all=0, req=1, RW=10, P=A)，E2 给 (0x51, all=0, req=1, RW=00, P=B)，保持路 1 打开后再给 (0x51, all=0, req=1, RW=01, P=C)，再给 (0x51, all=1, req=0, RW=11, P=D)，最后 E5 给 (0x51, all=0, req=0, RW=00, P=B) 作为非活动对照。每个变化在低相位完成并保持到沿后观察。"
    expected: "E1+ 路 0 读高写低；E2+ 路 1 读写资格均为零但旧地址仍来自 A，未开路门控字段为零；E3+ 路 1 读低写高；E4+ 两路 RW 均为 11 且 req=0；E5+ 保持 E4 的 RW 和载荷。E− 保留前一沿资格，沿间改变输入不直接改变已存资格。"
    oracle: "检查点 C-L2S3-OP-SAMPLE 的独立 RW 输入坐标、固定历史 A/B/C/D 和活动条件表。00、01、10、11 的答案由事件表预先给出，活动 00 的旧地址与 B 的载荷区别由固定位型区分。"
    completion: "五个上升沿逐次比较两路 readen、writeen、array、all、两个地址及请求；在 E2 比较旧地址仍非零且来自 A，在 E4 比较全选无请求时资格与地址，保留 E−/E+ 两份快照和沿号。"
    status: active
  - id: S-L2S3-PAY-SAMPLE
    requirement: L2S3-PAY-SAMPLE
    stimulus: "从 H∅ 由上游控制器依次驱动 (0x50, all=1, req=1, RW=10, P=A)、(0x51, all=1, req=1, RW=01, P=B)、(0x51, all=1, req=0, RW=11, P=C)、(0x50, all=1, req=0, RW=10, P=D)、(0x51, all=1, req=0, RW=01, P=A)，最后给单选 (0x50, all=0, req=1, RW=01, P=B)，全程两路子 ACK=00。每个样本在低相位稳定后经上升沿。"
    expected: "每个活动且至少一项 RW 为高的 E+，两路 be、indata 和两个地址都成组呈现该沿 P 的对应位宽投影；只读沿也更新写载荷，只写沿也更新读地址。E3 至 E5 两路 req 为 0 但仍捕获 P；最后单选的路 0 未开路地址归零，其 be/indata 仍来自 B。"
    oracle: "检查点 C-L2S3-PAY-SAMPLE 的固定输入事件表、独立位宽投影和正反对照。每个 E+ 的四个字段由当沿预冻结 P 计算，不能从 DUT 的 be/indata 回读生成。"
    completion: "六个上升沿均保存 E−/E+，由两路目标侧观察者比较 be、indata、addr、addr_rd、array、all、RW 和 req，确认只读/只写/同高/无请求全选都实际到达比较点。"
    status: active
  - id: S-L2S3-PAY-HOLD
    requirement: L2S3-PAY-HOLD
    stimulus: "从 H0 且已采样 A 开始，上游控制器在 E1 给 (0x51, all=0, req=1, RW=00, P=B) 以活动 00 切到路 1；E2 给 (0x51, all=0, req=0, RW=11, P=B) 以非活动沿送入新载荷；E3 给 (0x51, all=0, req=1, RW=10, P=B) 作为合资格活动更新对照。另从 H1 反向重复相同步骤，目标 ID 改为 0x50。"
    expected: "E1+ 路 1 地址仍来自旧 A，旧路 0 地址归零，两路资格为 00；E1/E2 两路 be/indata 及新开路地址仍呈现 A 的适配值。E3+ 才呈现 B 的 be/indata 与地址。反向子例证明两个方向都遵守同一保持条件。"
    oracle: "检查点 C-L2S3-PAY-HOLD 的结构候选、A/B 固定位型和“活动 00/非活动/活动更新”三个事件的独立对照。旧载荷和新载荷在每一位可见端口上均预先可区分。"
    completion: "每个方向完成三个上升沿，在 E−/E+ 同拍比较两路地址、be、indata、array、all、RW 和请求；核对活动 00 不采 B、非活动不采 B、E3 才采 B，且没有沿间直通。"
    status: active
  - id: S-L2S3-PAY-WIDTH-0
    requirement: L2S3-PAY-WIDTH-0
    stimulus: "从 H* 用 mbist_all=1、mbist_req=1、RW=11 和 A 的 be/indata，先建立一个已知载荷。随后由上游控制器分别只改变写地址或读地址为 0x000、0x3ff、0x400、0x1fff、0x0155、0x0555、0x0955、0x1155，另一地址固定为 0x02a6；每个系列末给 (0x51, all=0, req=1, RW=00, P=B) 经活动沿转单路。"
    expected: "每个 E+ 路 0 的写/读地址分别等于保存值低 10 位，路 1 地址分别等于完整 13 位保存值；固定地址在两侧仍保持。前四个路 0 预期地址边界分别为 0x000、0x3ff、0x000、0x3ff，后四个低十位均为 0x155。切路后路 0 两个地址归零，但 be/indata 仍按 A/B 的已存适配值持续呈现。"
    oracle: "检查点 C-L2S3-PAY-WIDTH-0、独立无符号整数投影和固定地址序列。路 0 的期望由输入地址取低 10 位计算，路 1 作为完整 13 位对照；不把高位用途当作已确认产品语义。"
    completion: "完成两个地址系列的八个采样沿及各自切路沿；每个 E+ 同拍比较两路两个地址、be、indata、RW 和门控字段，E− 复核旧样本，并记录 0x400 等跨边界值。"
    status: active
  - id: S-L2S3-PAY-WIDTH-1
    requirement: L2S3-PAY-WIDTH-1
    stimulus: "从 H* 以 A 的两个地址、be 和 indata 建立基准，之后每次只相对于该基准翻转一个目标位：写地址或读地址的位 10、11、12，mbist_be 的位 0 至 7，或 mbist_indata 的位 0、136、137、147；每个向量都由上游控制器以 all=1、req=1、RW=11 经一个活动沿送入。保持最后向量，再给 (0x50, all=0, req=1, RW=00, P=B) 切到路 0。"
    expected: "路 1 的两个地址保留完整 13 位并只随对应地址目标位改变；路 1 be 只随 mbist_be[0] 改变，indata 只随位 0 和位 136 改变，位 137/147 不出现。路 0 同拍可观察任一掩码/写字位变化已经进入保存载荷。切路后路 1 两个地址归零，be/indata 仍保持最后已采样的低 137 位投影。"
    oracle: "检查点 C-L2S3-PAY-WIDTH-1 的固定基准、单比特异或差值和独立位宽投影。每一位的期望可由基准整数单独计算，不需要读取 DUT 或复制选择表达式。"
    completion: "完成一个基准沿、18 个单比特挑战沿和一个切路沿；每个 E+ 同拍比较两路地址、be、indata、RW 和门控字段，确认被裁掉的高位不影响路 1 输出且持续字段未被地址门控误清。"
    status: active
  - id: S-L2S3-ACK-LIVE
    requirement: L2S3-ACK-LIVE
    stimulus: "分别建立 H∅、H0、H1 和 H*，并让已采样 mbist_req=1；对每个历史在无上升沿的低相位窗口依次把两路子 ACK 驱动为 00、01、11、10、00，稳定后观察组合输出。随后保持 mbist_req=0 并在下一上升沿撤销请求，再重复同一无沿 ACK 序列。等待子例从 H0/H1 建立 req=1、至少一项 RW 为高后，令两路 ACK=00，连续三个上升沿保持请求与选择并观察反馈、请求和载荷；另一组按各自历史重发 B/C/D。"
    expected: "req 已采样为 1 时，两路 ACK 的五个稳定组合使 mbist_ack 依次为 0、1、1、1、0；空选、未选路反馈和全选仅一路反馈都能抬高 ACK。请求撤销前 ACK 可保持高，撤销上升沿后两路 req 与 mbist_ack 为 0，后续五个 ACK 组合仍为 0。等待子例中两路 req=1、子 ACK=00 时 mbist_ack=0，三沿期间保持或更新载荷分别按各自输入历史比较。"
    oracle: "检查点 C-L2S3-ACK-LIVE 的独立布尔真值表、实际驱动反馈和固定等待序列。ACK 期望由已采样请求与当前子 ACK 组合计算；目标完成和活性时限没有独立依据，不能从 ACK 高推断完成。"
    completion: "四个历史各完成两组五个无沿反馈快照、一次请求撤销沿和至少一个三沿等待子例；每次比较两路子 ACK、两路 req、mbist_ack 及相关选择/载荷，保留沿号和无沿相位。"
    status: active
  - id: S-L2S3-RETURN-PHASE
    requirement: L2S3-RETURN-PHASE
    stimulus: "由平台生产者建立 reset=0，上游控制器先用 (0x50, all=0, req=1, RW=10, P=A) 建立路 0 历史；两路目标端点持续给出可区分 U0/U1。随后由控制器在连续活动沿分别送路 0 的 (0x50, all=0, req=1, RW=10, P=A)、路 1 的 (0x51, all=0, req=1, RW=10, P=B)，再切回路 0；交替改变两路子读字为 U0/U1 与 V0/V1。另固定沿前 ID 为 0x50 或 0x51，在 E− 后给另一命中 ID、只改 all/req/RW/子 ACK，并用相同 ID 建立单选或全选前态，检查控制位不改变沿前返回来源。"
    expected: "沿前 ID 为路 0 时 E+ mbist_outdata 等于该沿完整 148 位子读字；沿前 ID 为路 1 时等于低 137 位子读字且高 11 位为零。沿后命令输出已经可切换到新路，但本次读字仍来自 E− 的旧路；全选、沿后新 ID、请求、读写资格和子 ACK 不改变同一沿前 ID 的读字来源。E− 保留上一已捕获字。"
    oracle: "检查点 C-L2S3-RETURN-PHASE 的沿前选择事件表、固定 U/V 子读字和独立位宽嵌入。路 1 高位零扩展和路 0 完整 148 位由位型计算确定，读回不被赋予未确认的事务身份。"
    completion: "主序列完成同路连续、路 0→路 1 和路 1→路 0 三次切换；每个控制因素至少完成两臂对照；每个 E−/E+ 同时比较沿前/沿后选路、两子读字、ACK、RW 和完整 mbist_outdata。"
    status: active
  - id: S-L2S3-RETURN-EMPTY
    requirement: L2S3-RETURN-EMPTY
    stimulus: "每个空选子例从 H∅ 开始：控制器先在 E0 发 (ID=0x46, all=0, req=1, RW=00, P=A) 建立空选请求，保持两路子读字为非零且互异的 U0/U1；随后在 E1 发 (0x50, all=0, req=1, RW=10, P=B) 或 (0x59, all=1, req=1, RW=10, P=B)。第二个子例再在 E2 发 (0x51, all=0, req=1, RW=10, P=C)，使沿前仍为域外全选。另从已知 H0 给同一 (0x50, all=0, req=1, RW=10, P=B) 作为命中对照。"
    expected: "E0+ 两路 req=1、所有选择/资格/门控字段为零且 mbist_ack=0。E1+ 及 E2+ 在沿前没有命中 ID 时 mbist_outdata 全零，即使沿后新命令已经建立单路或全选；H0 对照在相同活动命令下捕获 U0 而非零。"
    oracle: "检查点 C-L2S3-RETURN-EMPTY 的空选前态、固定零读字和非零命中对照。零字与 U0/U1 的位型均由输入历史和固定子读字计算，不能由 DUT 读回值反推。"
    completion: "完成两个空选子例和至少一个 H0 命中对照；在每个 E−/E+ 比较沿前选择证据、两子读字、ACK、沿后命令传播和完整 mbist_outdata，确认空选沿确实捕获全零。"
    status: active
  - id: S-L2S3-RETURN-HOLD
    requirement: L2S3-RETURN-HOLD
    stimulus: "分别从已知 R0（路 0）和 R1（路 1）开始；控制器当前已采样 req=1，先在无沿低相位窗口只把两路子读字从 U0/U1 改为 V0/V1，再分别把一路子 ACK 置 1 和撤回，期间不推进时钟。随后经 E1 发非活动向量 (0x46, all=0, req=1, RW=10, P=B)，经 E2 发非活动向量 (0x51, all=0, req=0, RW=10, P=C)，最后 E3 用原选路命中 ID、req=1、all=0、RW=10 捕获 V0/V1，子 ACK=00。"
    expected: "无沿窗口可观察子 ACK 变化及 mbist_ack 变化，但 mbist_outdata 在 I、E1+ 和 E2+ 都保持预植 R0 或 R1；E3+ 才按原选路更新为 V0 或零扩展 V1，此时 mbist_ack 为 0。非活动沿保持读回，只有活动沿按沿前命中路更新。"
    oracle: "检查点 C-L2S3-RETURN-HOLD 的固定 U/V 字、已知 R0/R1 和保持事件表。反馈变化与读回保持分开计算，可从固定位型区分组合直通和误更新。"
    completion: "每个原选路完成至少三个上升沿和三个无沿反馈样本；每次比较完整 148 位 mbist_outdata，同时核对两路子 ACK、mbist_ack、请求、选择证据和相位，确认无沿变化与沿间保持没有混淆。"
    status: active
  - id: S-L2S3-RESET-CMD
    requirement: L2S3-RESET-CMD
    stimulus: "先由上游控制器和两路目标端点建立 H*，使用 (ID=0x51, all=1, req=1, RW=11, P=A) 使两路全部命令字段各有非零位，并令至少一路子 ACK=1。保持新命令 (0x50, all=1, req=1, RW=11, P=D) 后，在时钟低相位把 reset 从 0 拉到 1；在 reset 高期间保持输入并跨过一个上升沿，再在低相位释放 reset，等待首个非复位上升沿。"
    expected: "断言后的下一个观察点（尚未跨沿）两路 req、array、all、readen、writeen、be、addr、addr_rd、indata 和 mbist_ack 全部为零；reset 持高跨沿后仍为零，释放但尚未跨沿时仍为零。首个 reset=0 上升沿后按 D 重新采样，两路 req=1、对应选择和门控字段恢复，已存载荷按各自位宽呈现。"
    oracle: "检查点 C-L2S3-RESET-CMD 的固定非零前态、异步清零向量和可区分的新 D。断言、持高、释放和恢复四个观察相位由输入事件表预先冻结，不能用一个隐含时钟沿替代异步断言观察。"
    completion: "核对复位前、低相位断言后、持高跨沿后、释放后和首个非复位沿后五个观察点；两路目标侧观察者比较全部命令字段，上游观察者比较 ACK，并保留 reset、clock 相位和沿号。"
    status: active
  - id: S-L2S3-RESET-RETURN
    requirement: L2S3-RESET-RETURN
    stimulus: "每个子例先建立已知 R0 或 R1，并在低相位把 reset 置 1；确认命令已被异步清空后，保持两路子读字为 V0/V1，在 reset 高期间分别施加一个非活动沿、一个 all=1 且 req=0 的全选无请求活动沿、一个命中 req=1 的活动沿。随后在低相位释放 reset，并连续给两个活动沿，输入 (0x51, all=0, req=1, RW=10, P=C)。"
    expected: "复位断言稳定且无沿时 mbist_outdata 保持已知旧字 U0 或 U1；reset 持高时非活动沿保持旧字，两种活动沿因沿前 array 已被复位清空而捕获全零。释放自身不直接改读字；释放后的首个活动沿仍取空选零，第二个活动沿才取零扩展 V1。"
    oracle: "检查点 C-L2S3-RESET-RETURN 的固定旧字、零捕获和释放后两沿序列。非活动/活动持高对照及释放后首沿/第二沿由独立事件表给出，冷启动读字和产品首笔有效返回不在此 oracle 中预设。"
    completion: "每个子例比较复位前、断言后、持高非活动/全选无请求/命中活动沿、释放后和释放后两个活动沿的 mbist_outdata、两路子读字、reset、选择证据与 ACK；确认复位边沿不直接改读字，且首沿/第二沿区别可观察。"
    status: active
  - id: S-L2S3-RESET-INIT
    requirement: L2S3-RESET-INIT
    stimulus: "后续构建阶段先取得当前 RTL 的受管构建回执，核对实际宏（包括 ENABLE_INITIAL_REG_、RANDOMIZE_REG_INIT 及生效的初始化分支）和可观察初始化能力；平台生产者分别以 reset 高、reset 低建立时间零场景，在首个上升沿前由上游/目标观察者采样公开输出。"
    expected: "当前静态结构只支持分支描述：随机化分支会初始化包括 pipelineDataOutReg 在内的寄存器；非随机化且 reset=1 的初始块只清九个命令寄存器而不给读回寄存器赋值。实际期望必须由当前构建回执和平台时间零合同确定，不预设冷启动 mbist_outdata。"
    oracle: "当前 RTL 初始化块和后续本轮构建回执、实际宏清单、时间零观测及平台合同。缺少其中任一项时保留 gap，不用旧包或旧运行推定初始化。"
    completion: "登记当前构建身份、宏、初始化能力、时间零复位控制及首个上升沿前公开输出；若时间零不可控或实际分支不能确认，则保持 deferred 和 gap 并写明缺失证据。"
    status: deferred
    reason: "当前阶段没有本轮受管构建、实际宏/初始化回执或平台时间零复位证据；补齐构建与平台合同并完成前沿观察后再关闭。"
  - id: S-L2S3-OPEN-CTRL-01
    requirement: OPEN-CTRL-01
    stimulus: "控制器、集成及两路目标接口负责人提供与 public-9b0eeb0a5 / DefaultConfig 匹配的生产接线和独立控制器合同后，由上游控制器按合同在真实接口发射允许命令，并由两路目标端点及上游观察者记录输入、入口状态和目标实际接收。"
    expected: "独立合同必须定义允许 ID、地址单位与范围、读写/全选组合、保持和重发规则、入口接受时点以及各字段的消费者语义。当前叶级结构候选不能给出这些产品期望。"
    oracle: "待提供并登记的控制器协议、生产配置和独立输入文件；启动时输入盘点当前为空，不能把本轮验证规格当作 confirmed 来源。"
    completion: "取得独立合同和生产可达证据后，按命令身份逐项核对允许编码、地址语义、保持、接受、全选和禁止副作用；在此之前场景保持 deferred，任何非零叶级命令仅标为结构诊断。"
    status: deferred
    reason: "当前没有生产接线、控制器协议或独立要求文件；叶级激励不能证明生产可达、入口许可或字段语义。"
  - id: S-L2S3-OPEN-ACK-01
    requirement: OPEN-ACK-01
    stimulus: "取得两目标与控制器对 ACK 的独立合同后，在真实单路、全选和合法等待历史下发射操作；把两目标请求、接受、提交、阵列操作和子 ACK 与上游 mbist_ack 及控制器解释逐笔对齐。"
    expected: "独立合同必须定义每路 ACK 的合法来源、接受/提交/阵列完成含义、全选应答规则、最迟响应期限和禁止副作用。叶级组合电平本身不构成完成证明。"
    oracle: "待提供 Directory_3、DataStorage_3 与控制器接口合同及当前基线的真实目标观测；没有合同时只保留公开组合真值。"
    completion: "按同一操作身份核对从命令到目标终态、子 ACK、上游 ACK 和控制器消费的完整链，并验证合同规定的等待期限；缺少目标内部观测或独立合同时保持 deferred。"
    status: deferred
    reason: "当前只有两路子 ACK 和上游 ACK 电平，没有目标接受、提交、阵列完成或活性合同及逐笔对齐证据。"
  - id: S-L2S3-OPEN-RETURN-01
    requirement: OPEN-RETURN-01
    stimulus: "取得两路目标返回合同和上游消费合同后，发射可区分的连续同路与跨路真实读操作；由目标端点给出返回字与有效事件，由控制器/消费者给出实际采样、归属和消费。"
    expected: "独立合同必须定义同一读操作的返回字、消费者所需位宽、有效区间、事务归属、标签/身份和唯一消费义务。当前公开端口没有 valid、tag 或 ready，不能由 ACK 或沿前选择推断这些结果。"
    oracle: "待提供 Directory_3、DataStorage_3 和控制器返回/消费合同及真实目标数据对齐证据；当前 U0/U1 只用于叶级位宽和相位诊断。"
    completion: "逐事务核对源、返回字、有效窗口、身份和消费者唯一消费，并保留目标有效事件与上游采样的一致性；无独立合同时保持 deferred。"
    status: deferred
    reason: "公开接口没有返回 valid、标签或消费握手，且当前没有独立返回合同和目标-消费者对齐证据。"
  - id: S-L2S3-OPEN-RESET-01
    requirement: OPEN-RESET-01
    stimulus: "取得平台、控制器和两目标的复位恢复合同后，在真实在途操作存在时触发平台复位，按许可窗口释放，并在恢复后发射首笔命令和消费者采样。"
    expected: "独立合同必须定义在途请求是取消、排空还是重试，允许的阵列副作用、复位释放窗口、首笔有效返回时点及控制器消费义务。本地命令清零和读回保持只能作为叶级观察。"
    oracle: "待提供平台复位时序、控制器在途规则和两目标恢复合同及真实对齐观测；当前没有可替代的独立来源。"
    completion: "按操作身份核对复位窗口、在途终态、阵列副作用、恢复首笔命令和首笔有效消费；缺少平台或目标证据时保持 deferred。"
    status: deferred
    reason: "当前没有平台释放、在途处置、阵列副作用和首笔有效消费的合同或对齐观测。"
  - id: S-L2S3-OPEN-EXEC-01
    requirement: OPEN-EXEC-01
    stimulus: "后续授权阶段按当前登记配方接通真实 DUT、独立 expected、checker、覆盖定义和测试入口，执行受管构建、冒烟、定向、稳定全量及正反对照；本阶段不执行 DUT。"
    expected: "实际结果必须来自本轮当前基线构建和签名运行，逐项核对输入指纹、构建身份、实际种子、精确 nodeid、比较完成义务、覆盖、波形和异常；历史包或收据不得替代。"
    oracle: "已验收设计主规格、后续独立模型/判据、当前运行回执和原覆盖政策；当前阶段只有计划，没有功能通过结论。"
    completion: "归档本轮构建回执、冒烟/定向/全量运行、精确节点、种子、失败/错误/跳过/不确定项、原生与功能覆盖及逐项审查；若独立合同或覆盖仍缺失，保留真实 INCOMPLETE。"
    status: deferred
    reason: "当前阶段只细化规格，尚未取得本轮受管构建、运行、覆盖和证据审查结果。"
  - id: S-L2S3-RESPONSE-ERROR
    requirement: OPEN-ACK-01
    stimulus: "若后续目标/控制器合同定义了错误码、故障响应或重放响应，由真实目标在合法故障/重放条件下驱动对应接口，并由控制器按独立合同采样。"
    expected: "当前 DUT 没有错误码或重放码端口，不能在本层定义该结果域；若合同要求，需在承接模块和控制器接口上核对编码、优先级、归属和消费。"
    oracle: "待目标与控制器错误/重放协议；当前叶级端口清单和设计主规格只证明该结果域没有公开承载。"
    completion: "由目标/控制器接口负责人补充合同和观测后再决定是否需要跨层场景；当前标记为 na/out-of-domain，不计入本层通过。"
    status: out-of-domain
    reason: "当前公开接口没有错误码或重放码端口，无法在本层观察或生成独立 expected。"
  - id: S-L2S3-ARRAY-INTERNAL
    requirement: OPEN-ACK-01
    stimulus: "由 Directory_3、DataStorage_3 或系统 MBIST 套件按其独立规格安排阵列故障注入、内建测试序列、修复和状态读取。"
    expected: "阵列算法、故障覆盖、修复状态和内部终态由目标或系统合同定义；当前 L2Slice_3 闭包只观察命令呈现和外部反馈。"
    oracle: "目标/系统独立规格及实际阵列观测；不能以当前 pipeline 的 ACK 或叶级端口替代。"
    completion: "交由目标或系统 MBIST 验证关闭其阵列义务，并把与当前流水线的接口对齐作为集成证据；当前范围外。"
    status: out-of-domain
    reason: "当前闭包只包含 MBIST Pipeline，不含目标内部阵列算法、故障注入和修复状态。"
```

## 覆盖、实现追溯与一致性对账

后续实现阶段必须把每个 active 场景转成真实 DUT 事务：平台生产者、上游控制器、两路目标端点和上游反馈观察者在相同沿号和相位下采样，checker 按字段比较实际输出与预冻结独立期望，并在完成义务中结清每个子例的沿、相位、输入、输出和禁止副作用。场景 ID 只作为关联键；仅有标签、bin 命中、进程退出码或用例名称不能产生验证信用。所有未执行的 active 场景在本阶段仍是 `planned`，不能改写为通过。

覆盖目标严格沿用当前任务政策，不得降低、删分箱、缩小交叉或扩大豁免：

- 最终原始 RTL 行覆盖率必须严格大于 `60%`；这只是最低门槛，不能替代原 Checker 目标。
- 原生目标为 line `>= 99%`、branch `>= 99%`、toggle `>= 90%`。
- 功能覆盖目标为每个正权重 cover group、point 和 cross 默认 `100%`，除非后续独立合同给出明确且不削弱原政策的依据。
- 所有 active 场景必须使用当前 RTL 的真实受管构建、真实 DUT、合法叶级诊断或明确标注的结构诊断、独立 expected、实际字段比较、有限完成窗口和同轮签名证据。
- 覆盖缺口必须逐项说明缺要求、缺用例、缺观察、配置不适用或外部承接；不能用 DUT 自身输出生成期望，也不能把覆盖命中等同于功能正确。

实现追溯应对账以下关系：设计主规格的 6 个行为组、22 个要求与 22 个检查点；本文件的 24 个场景；每个要求至少有一个场景或明确范围承接；每个场景至少关联一个 requirement；所有非 `planned` 矩阵项和所有非 active 场景都有非空 reason；active 场景的完成义务必须能在真实端口观察到，不能以内部信号替代公开端口。后续一致性自检只证明条目关联和范围账目一致，不证明 oracle、实际比较或行为全集正确。

后续动态执行应保留真实 `FAIL`、`ERROR`、`XFAIL`、`SKIP` 和 `UNCERTAIN`，不得为了全绿删除反例、放宽断言或把设施错误记成 DUT 通过。RTL、参数、宏、构建配方、模型、用例或覆盖定义改变时，按变更影响重新构建或复验，并绑定本轮构建身份、签名 run、精确 nodeid、实际种子、比较日志、波形窗口和覆盖计数。报告交付和硬件通过分开判断：缺少独立合同、覆盖未达标或存在未归因失败时，只能如实交付 `INCOMPLETE`，不能宣称硬件通过。

## 未证明范围与阶段结论

本阶段只完成规格细化，不执行 DUT，也不对当前 RTL 给出功能通过结论。`S-L2S3-RESET-INIT` 因缺少本轮构建宏、初始化能力、时间零 reset 和平台合同保持 `deferred/gap`；`OPEN-CTRL-01`、`OPEN-ACK-01`、`OPEN-RETURN-01`、`OPEN-RESET-01` 和 `OPEN-EXEC-01` 分别保留生产合法性、目标完成、返回归属/消费、平台复位恢复和本轮执行证据缺口。`S-L2S3-RESPONSE-ERROR` 与 `S-L2S3-ARRAY-INTERNAL` 明确由目标/系统层承接，不能计入本层通过。

后续阶段必须先取得当前基线的受管构建和真实运行证据，再按场景完成比较、覆盖、波形和失败归因；本规格中的 `planned` 仅是待执行计划，`gap`、`na`、`out-of-domain` 和 `deferred` 均不是通过或豁免。只有独立合同补齐、active 场景全部实际完成、覆盖目标达标且证据审查通过后，才可讨论硬件通过。
