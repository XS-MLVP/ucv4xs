
# TXREQ 设计规格

## 阶段范围与结论边界

本文件在输入盘点基础上完成 DUT 功能与端口理解，供后续行为分组、检查点、场景与环境实现共同引用。它记录静态核对事实、候选行为、合法域前提、观察边界与独立来源状态，不执行构建或仿真，不授予功能、覆盖或硬件通过信用。

`UTProject(action="inspect")` 返回 `document_mode: derive`、`documents: {}`，本轮没有挂载可独立确认要求的本地设计文档。因此，下文从当前 RTL、`baseline.json`、`COVERAGE-POLICY.json` 与只读 `previous_project` 推导出的行为均保持 `inferred`；缺少独占产品合同、生产者许可、消费者观察或当前执行证据的要求保持 `open`，不得写成 `confirmed`。`previous_project` 是上一轮交付参考，不是当前基线的独立正确性证明。

用户要求的是对当前基线完成完整 ToffeeUT 复验并交付，允许如实交付带证据的 FAIL、ERROR、XFAIL、SKIP、UNCERTAIN、INCOMPLETE 与 OPEN；这不等同于允许硬件通过。独立硬件通过还要求当前基线与构建身份一致、必验场景使用合法激励和独立 oracle、实际完成比较与清账、满足覆盖目标，并处置阻塞验收的失败和缺口。

## DUT、参数与基线版本

| 项目 | 本轮核对结果 |
| --- | --- |
| DUT | `l2/txreq`，工程键 `txreq` |
| 真实顶层 | `TXREQ` |
| 基线 | `public-9b0eeb0a5`，commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` |
| 配置 | `DefaultConfig` |
| 顶层参数 | `TXREQ` 无 Verilog parameter；构建配方无宏、include 或参数覆盖 |
| 实例闭包 | `TXREQ` -> `queue: Queue16_CHIREQ` -> `ram_ext: ram_16x137` |
| 固定结构 | 16 项 FIFO，137 位 RAM，4 个 pipe status 槽，48 位地址，12 位 txnID，7 位 opcode，2 位 sliceId |
| 端口规模 | 共 76 项：47 输入、29 输出 |
| 工程入口 | `ut_project/workspace.json`；环境 `env/__init__.py`；测试根 `tests`；规格 `docs/spec/design/txreq.md` 与 `docs/spec/verification/txreq.md` |

当前挂载 RTL 的字节摘要与 `baseline.json` 一致，物理行数合计 476，与 `COVERAGE-POLICY.json` 一致。

| RTL | 物理行 | 当前 SHA-256 | 上一交付设计规格记录的历史 SHA-256 |
| --- | ---: | --- | --- |
| `inputs/rtl/TXREQ.sv` | 178 | `a2182bf71e12a38333e84406f81c70bd53fb43b4b9b0a38492509c0f0642f61f` | `af1c0bfe3f1206a4f69c634c523b293731d5b31a5b63444d040981b77ec25b33` |
| `inputs/rtl/Queue16_CHIREQ.sv` | 206 | `adbde22c1ee9fcc40c768362ea91d6c2f9dc7e9662475c53d0a21037bf836bf0` | `95c63ba1936002563c80603d2975ebe8b074390f132454e8fe335b50c50369e` |
| `inputs/rtl/ram_16x137.sv` | 92 | `3392659ca95c99dcc216ce6ae31eae40147692f41c4921490041ef8db38dd20c` | `64808a53964d618551da817286729664d04fc7c96786593ba97580e997b23c69` |

三份 RTL 的摘要均与上一交付设计规格记录不同，行数相同。旧 RTL 字节未挂载，本阶段不能做逐行语义差分，也不能因结构名称相似认定没有行为变化。当前要求 ID 与检查点沿用上一视图作为候选对应，真正节点差异须在 DUT 理解、静态复核和当前构建后核实。`previous_project` 的五个必需参考文件与 `baseline.json.prior_files` 匹配；上一轮 `prior_task` 为 `task-000008`，`prior_verdict` 为 `INCOMPLETE`，六份 reset-convergence OPEN 报告继续只读保留，不能作为当前通过证据。

## 既有实现复用与新旧对应

操作员补入上一交付的 Python 源码与测试时，`transactions.py`、`model.py`、`checker.py`、`coverage.py`、`conftest.py`、`env/__init__.py`、`env/driver.py`、`env/bundle.py`、`env/agent.py`、`env/monitor.py`、四个测试文件及 `workspace.json`、`toffee.toml` 均与 `baseline.json.prior_files` 一致。当前实现阶段已按 `public-9b0eeb0a5` 调整 `model.py` 的依据文字，并在 `tests/test_txreq_scenarios.py` 中为复位收敛绑定继承的已审阅首发 profile；这些当前增量不能作为旧基线运行回执。现有 `pytest.ini` 是本地六行脚手架版本，与上一交付的十行版本摘要不同，缺少自定义 marker 声明；该差异不改变驱动、判据或覆盖定义，后续运行阶段须核对并处置收集告警。

| 对账面 | 当前可确认事实 | 结论边界 |
| --- | --- | --- |
| 波形边界与端口映射 | `env/bundle.py` 的 `PIPE_FIELDS`、`MSHR_FIELDS`、`OUT_FIELDS`、`SLOTS`、`PORTS` 与当前 `TXREQ.sv` 的 47 入/29 出逐项相符 | 只确认接线形状与宽度；字段合法性、观测完整性仍须独立证明 |
| 输入侧模型 | `model.py` 的 16 项容量、P 优先、首槽预留、`q + 1 + Σai - d`、字段投影和地址重构，与当前三份 RTL 的静态数据流相符 | 属同源实现对照，仍为 `inferred`，不是独立 oracle |
| 比较器与完成账 | `checker.py` 在沿前比较旧队首、沿后比较下一队首，并以接受/交付历史管理 UID、容量、顺序与排空 | 静态结构支持后续检查，但本轮未运行，不宣称行为或覆盖通过 |
| 覆盖实现 | `coverage.py` 保留六组、正权重 point/cross 与 `toffee-default-goals`，没有删除分箱或降低目标 | 是否真实命中须由后续当前基线签名回执证明 |
| 历史运行与失败 | 六份报告位于只读 `previous_project/docs/bugs/open/`，均为上一基线的 `FAIL / open / unconfirmed` | 当前不得沿用节点结果；历史节点 ID、失败条件与 OPEN 原因保持可追溯 |

六份历史报告的精确节点分别为上一交付的 `test_reset_convergence[high]` 与 `[low]`，覆盖 isolated、full 和 refine 三组运行。它们都在完成复位初值 trace 与空态检查后，于 `_REVIEWED_FIRST_ISSUES` 查不到首发输入而抛出 `LookupError: PROTOCOL-LEGAL`；没有请求进入 TXREQ，故不是 DUT 输出违约，也不证明当前基线的首笔接受、字段、交付或双侧历史一致。当前实现阶段复用 `previous_project/docs/spec/verification/txreq.md#slice-0-冷态首发的条件与字段` 已冻结的 producer 前置条件与 26 字段输入派生答案，并核对当前 `TXREQ.sv` 第 108–142 行与 `Queue16_CHIREQ.sv` 第 157–204 行的接口、字段选择及投影一致后，将同一 `_COLD_MISS`/`_COLD_DELIVERY` 组合按 `public-9b0eeb0a5` 键绑定；expected 在驱动前冻结，不读取 DUT actual。该 profile 仅承担当前复位收敛候选场景的受控输入，产品级 `OPEN-PROTOCOL-01` 与 `OPEN-RESET-01` 仍保持开放；任何缺少来源的新基线不得猜 payload。

## 上下游责任边界

TXREQ 消费 MainPipe 的 `pipe.req`、MSHR 的 `mshr.req`、四槽 `pipe.status` 与实时 `sliceId`，向下游输出请求并接收 `out.ready`。本层负责选源、本地容量/压力候选计算、16 项 FIFO 保存、队首展示、出口握手时本地释放和可见字段/地址投影。MainPipe/Slice 负责 pipe 提交许可、四槽状态生产与保留；MSHR 负责等待身份及重提；Slice/SAM 和下游消费者负责地址映射、路由、缺失字段及 CHI 合法域；系统/MSHR 负责远端响应、回收、信用和跨层复位终态。

| 接口切点 | 可观察内容 | 本层责任 | 出域或未证明范围 |
| --- | --- | --- | --- |
| MainPipe 请求 | `valid` 与 13 个 payload 输入，无 ready | 非满时候选写入本地队列；优先级以当前 RTL 推导 | 无接受回执；提交/保留许可及满态语义待父级合同 |
| MSHR 请求 | `valid`、payload 与 `ready` 输出 | `valid && ready` 上升沿建立本地接受 | 等待保持、撤回和重提由 MSHR 合同定义 |
| 四槽状态与仲裁 | 每槽 `valid/mshrTask/txChannel`，输出 block | 组合同步计算预测压力和 MSHR ready/block | 槽编码、重复计账、生产可达性和系统信用待父级合同 |
| 下游请求 | `out.valid`、`out.ready`、26 个 payload | 仅握手沿本地交付并释放队首；固定配置下停顿保持 | 远端接受、响应与信用不在本层 |
| `sliceId` | 2 位实时输入，进入输出地址 `[7:6]` | 组合插入队首地址 | 配置有效期、停顿时变化合法性和 SAM 映射待集成合同 |

顶层可观察 26 个输出字段，但不能观察 `tgtID`、`srcID`、`size`、FIFO count、RAM 读写回执或远端响应。缺失字段不得静默补零或用输出反写 expected。输入地址为 48 位，当前候选输出地址为 `{saved[45:6], sliceId[1:0], saved[5:0]}`，输入 `[47:46]` 不进入输出；该映射正确性仍待独立依据确认。invalid payload 不承担请求字段比较义务。

## 功能、时序与合法输入域

### 时钟、复位与边沿

| 机制 | 当前 RTL 的可核对事实 | 不可越界推导 |
| --- | --- | --- |
| 正常时钟沿 | `clock` 上升沿提交队列控制寄存器更新，并在 `do_enq` 时写 16×137 RAM；无上升沿时只能发生组合稳定与读路径变化 | 不把组合 `ready`、`block` 或输入位变化记成事务事件 |
| 控制复位 | `reset` 为高有效；Queue16_CHIREQ 的 `enq_ptr_value`、`deq_ptr_value`、`maybe_full` 在 `posedge reset` 异步清零。没有同步释放器或复位撤销握手 | 不虚构释放周期、复位握手或产品上电许可；测试中的静默窗口只是实验前提 |
| 复位期间导出资格 | 控制值传播后 `empty=1`、`out.valid=0`。`io_mshrReq_ready` 与 `block` 不显式受 `reset` 门控，复位期可能呈高/低组合值 | 非 reset 的握手才进入候选事务账；复位期 `ready=1` 不能单独充当接受证据 |
| 复位与 RAM | RAM 无 reset 端口，写使能仅由 `do_enq` 形成；若 reset 为高且时钟上升沿满足 `do_enq`，RAM 仍可能写，而控制寄存器保持复位态 | RAM 不清零；活跃复位下入口/写副作用不是合法产品场景，归属 `OPEN-RESET-01` |
| 空态读数据 | `out.valid=0` 时读地址仍组合指向 `deq_ptr_value`，payload 可为旧值、零或仿真随机值 | 只比较 `out.valid=1` 的有效展示，不为 invalid payload 增加义务 |
| 沿前/沿后 | 沿前 ready/valid、压力状态与旧队首决定该沿接受、交付和比较；沿后 q、指针及下一队首更新，再观察下一状态 | 不预扣同沿出队槽位，不用沿后值追认沿前事件 |

### 候选组合与顺序规则

在宽度合法的驱动位上，当前实现只由以下结构决定行为；它们是静态候选，不是独立产品判据：

- `block = predicted[4]`，`io_mshrReq_ready = ~io_pipeReq_valid & ~block`；`io_mshrReq_valid && io_mshrReq_ready` 才表示非复位沿接受 MSHR。`ready` 单独为高不是接受。
- 写候选 `io_enq_valid = io_pipeReq_valid | (io_mshrReq_valid & ~block)`，字段总是优先取 pipe；实际写还要求 FIFO 非满。因此非满时 pipe 即使同时看到 MSHR 压力阻断也可写，满态 pipe 尝试不写；pipe 无 ready 或拒绝回执。
- 预测值为 `q + 1 + a1 + a2 + a3 + a4 - d`，其中 `ai = valid_i & mshrTask_i & txChannel_i[0]`，`d = valid_1 & ~(mshrTask_1 & txChannel_1[0])`。第一槽无效贡献 1，第一槽有效且不匹配贡献 0，第一槽匹配贡献 2；其余匹配槽各贡献 1。`predicted >= 16` 时 `block=1`。
- FIFO `empty` 时不得直通；一项首次写入后沿后才展示，最早下一沿消费。`full` 时 `enq_ready=0`，即便同沿出队也不复用当前槽。非空非满时允许一次入队与一次出队同沿发生，旧队首先交付，新项加入队尾。
- 有效队首只在 `out.valid && out.ready` 的上升沿交付并释放；停顿保持同一有效队首。`sliceId` 直接组合进入 `out.addr[7:6]`，停顿期间变化会即时改变地址而不经过队列锁存。
- 选框内字段在入口沿写入 RAM；pipe 固定 `qos=14`、`order=0`、`snpAttr=1`，MSHR 的对应三项取输入，其余共享字段取当前选中源。输出地址为 `{saved[45:6], sliceId[1:0], saved[5:0]}`；输入位 `[47:46]` 没有进入输出。

### 合法输入域与责任分层

| 域 | 当前可判定范围 | 不能据此作出的结论 |
| --- | --- | --- |
| 物理端口域 | 各端口可承载声明位宽内任意 0/1；RTL 不拒绝任意 opcode、对齐、四槽编码或双源同时有效；本层无 CHI 合法性检查器 | 端口可驱动不等于生产可达或协议合法 |
| 候选检查域 | 由显式复位建立已知 q；在复位期保持生产者与四槽静默；并发的活跃事务使用可区分 `txnID`；MSHR 被背压时保持同一未接受请求；固定 slice 下比较事件；任意 slot 组合只标记为受控组合实验 | 这些限制来自验证模型和实验设计，不替代 MainPipe/MSHR/SAM 的独立许可 |
| 产品/集成合法域 | 尚未取得 CHI IHI 0050E.b 本地适用条款、MainPipe pipe 发射与满态规则、MSHR 保持/撤回/重提、四槽生命周期、slice 配置有效期、下游接收和跨层复位终态 | 继续保持 `OPEN-PROTOCOL-01`、`OPEN-PIPE-01`、`OPEN-ORACLE-01` 等；不得由 RTL 能接受某位型反推为合法 |

MainPipe/Slice 对 pipe 发射与四槽状态负责，MSHR 对等待身份、撤回和重提负责，Slice/SAM 对地址映射与 slice 配置有效窗口负责，下游消费者负责实际接收和负载规则，系统/MSHR 负责远端响应、回收、信用与跨层复位终态。TXREQ 本层只承担进入其 FIFO 的本地选择、压力候选、顺序存储、出口握手释放、可见字段投影和本地复位资格。

## 76 项导出端口逐项核对

`TXREQ.sv` 第 2–79 行声明 76 个端口，其中输入 47 项/226 位、输出 29 项/140 位。`env/bundle.py` 的 `PORTS` 与这些名称、方向和位宽静态对应；下表按 RTL 声明次序逐项列出，不把未导出字段算作可观察端口。

| 序号 | 端口 | 方向 | 位宽 | 接口与责任 |
| ---: | --- | --- | ---: | --- |
| 1 | `clock` | 输入 | 1 | 全局时钟；正常事务在上升沿提交 |
| 2 | `reset` | 输入 | 1 | 高有效异步控制复位；RAM 无 reset 端 |
| 3 | `io_pipeReq_valid` | 输入 | 1 | MainPipe 请求尝试；无 ready 回执 |
| 4 | `io_pipeReq_bits_tgtID` | 输入 | 11 | pipe 目标身份；顶层无对应输出 |
| 5 | `io_pipeReq_bits_srcID` | 输入 | 11 | pipe 源身份；顶层无对应输出 |
| 6 | `io_pipeReq_bits_txnID` | 输入 | 12 | 选中源透传至 `out.txnID` |
| 7 | `io_pipeReq_bits_opcode` | 输入 | 7 | 选中源透传至 `out.opcode` |
| 8 | `io_pipeReq_bits_addr` | 输入 | 48 | 保存至队首地址重构，位 `[47:46]` 被裁剪 |
| 9 | `io_pipeReq_bits_likelyshared` | 输入 | 1 | 选中源透传至同名输出 |
| 10 | `io_pipeReq_bits_allowRetry` | 输入 | 1 | 选中源透传至同名输出 |
| 11 | `io_pipeReq_bits_pCrdType` | 输入 | 4 | 选中源透传至同名输出 |
| 12 | `io_pipeReq_bits_memAttr_allocate` | 输入 | 1 | 选中源透传至同名输出 |
| 13 | `io_pipeReq_bits_memAttr_cacheable` | 输入 | 1 | 选中源透传至同名输出 |
| 14 | `io_pipeReq_bits_memAttr_device` | 输入 | 1 | 选中源透传至同名输出 |
| 15 | `io_pipeReq_bits_memAttr_ewa` | 输入 | 1 | 选中源透传至同名输出 |
| 16 | `io_pipeReq_bits_expCompAck` | 输入 | 1 | 选中源透传至同名输出 |
| 17 | `io_mshrReq_ready` | 输出 | 1 | `~pipe.valid & ~block` 组合资格，仅与 valid 同高构成接受 |
| 18 | `io_mshrReq_valid` | 输入 | 1 | MSHR 请求有效；请求负载由 19–34 承载 |
| 19 | `io_mshrReq_bits_qos` | 输入 | 4 | MSHR 选中时透传至 `out.qos` |
| 20 | `io_mshrReq_bits_tgtID` | 输入 | 11 | MSHR 目标身份；顶层无对应输出 |
| 21 | `io_mshrReq_bits_txnID` | 输入 | 12 | MSHR 选中时透传至 `out.txnID` |
| 22 | `io_mshrReq_bits_opcode` | 输入 | 7 | MSHR 选中时透传至 `out.opcode` |
| 23 | `io_mshrReq_bits_size` | 输入 | 3 | MSHR 尺寸；顶层无对应输出 |
| 24 | `io_mshrReq_bits_addr` | 输入 | 48 | MSHR 选中时参与队首地址重构 |
| 25 | `io_mshrReq_bits_likelyshared` | 输入 | 1 | MSHR 选中时透传至同名输出 |
| 26 | `io_mshrReq_bits_allowRetry` | 输入 | 1 | MSHR 选中时透传至同名输出 |
| 27 | `io_mshrReq_bits_order` | 输入 | 2 | MSHR 选中时透传至同名输出 |
| 28 | `io_mshrReq_bits_pCrdType` | 输入 | 4 | MSHR 选中时透传至同名输出 |
| 29 | `io_mshrReq_bits_memAttr_allocate` | 输入 | 1 | MSHR 选中时透传至同名输出 |
| 30 | `io_mshrReq_bits_memAttr_cacheable` | 输入 | 1 | MSHR 选中时透传至同名输出 |
| 31 | `io_mshrReq_bits_memAttr_device` | 输入 | 1 | MSHR 选中时透传至同名输出 |
| 32 | `io_mshrReq_bits_memAttr_ewa` | 输入 | 1 | MSHR 选中时透传至同名输出 |
| 33 | `io_mshrReq_bits_snpAttr` | 输入 | 1 | MSHR 选中时透传至同名输出 |
| 34 | `io_mshrReq_bits_expCompAck` | 输入 | 1 | MSHR 选中时透传至同名输出 |
| 35 | `io_out_ready` | 输入 | 1 | 下游接收资格；与 `out.valid` 同沿完成本地交付 |
| 36 | `io_out_valid` | 输出 | 1 | FIFO 非空展示；异步控制复位传播后撤销 |
| 37 | `io_out_bits_qos` | 输出 | 4 | 来自选中请求，pipe 固定 14 |
| 38 | `io_out_bits_txnID` | 输出 | 12 | 来自选中请求的原始 txnID |
| 39 | `io_out_bits_returnNID` | 输出 | 11 | 当前候选固定为 0，协议必要性 OPEN |
| 40 | `io_out_bits_stashNIDValid` | 输出 | 1 | 当前候选固定为 0，协议必要性 OPEN |
| 41 | `io_out_bits_returnTxnID` | 输出 | 12 | 当前候选固定为 0，协议必要性 OPEN |
| 42 | `io_out_bits_opcode` | 输出 | 7 | 来自选中请求；合法编码 OPEN |
| 43 | `io_out_bits_addr` | 输出 | 48 | RAM 地址重构并实时插入 sliceId |
| 44 | `io_out_bits_ns` | 输出 | 1 | 当前候选固定为 0，协议必要性 OPEN |
| 45 | `io_out_bits_likelyshared` | 输出 | 1 | 来自选中请求 |
| 46 | `io_out_bits_allowRetry` | 输出 | 1 | 来自选中请求 |
| 47 | `io_out_bits_order` | 输出 | 2 | 来自选中请求，pipe 固定 0 |
| 48 | `io_out_bits_pCrdType` | 输出 | 4 | 来自选中请求 |
| 49 | `io_out_bits_memAttr_allocate` | 输出 | 1 | 来自选中请求 |
| 50 | `io_out_bits_memAttr_cacheable` | 输出 | 1 | 来自选中请求 |
| 51 | `io_out_bits_memAttr_device` | 输出 | 1 | 来自选中请求 |
| 52 | `io_out_bits_memAttr_ewa` | 输出 | 1 | 来自选中请求 |
| 53 | `io_out_bits_snpAttr` | 输出 | 1 | 来自选中请求，pipe 固定 1 |
| 54 | `io_out_bits_lpIDWithPadding` | 输出 | 8 | 当前候选固定为 0，协议必要性 OPEN |
| 55 | `io_out_bits_snoopMe` | 输出 | 1 | 当前候选固定为 0，协议必要性 OPEN |
| 56 | `io_out_bits_expCompAck` | 输出 | 1 | 来自选中请求 |
| 57 | `io_out_bits_tagOp` | 输出 | 2 | 当前候选固定为 0，协议必要性 OPEN |
| 58 | `io_out_bits_traceTag` | 输出 | 1 | 当前候选固定为 0，协议必要性 OPEN |
| 59 | `io_out_bits_mpam_perfMonGroup` | 输出 | 1 | 当前候选固定为 0，协议必要性 OPEN |
| 60 | `io_out_bits_mpam_partID` | 输出 | 9 | 当前候选固定为 0，协议必要性 OPEN |
| 61 | `io_out_bits_mpam_mpamNS` | 输出 | 1 | 当前候选固定为 0，协议必要性 OPEN |
| 62 | `io_out_bits_rsvdc` | 输出 | 4 | 当前候选固定为 0，协议必要性 OPEN |
| 63 | `io_pipeStatusVec_1_valid` | 输入 | 1 | 第一流水槽有效；参与首槽预留/返还 |
| 64 | `io_pipeStatusVec_1_bits_txChannel` | 输入 | 3 | 第一槽通道；仅 bit 0 参与匹配 |
| 65 | `io_pipeStatusVec_1_bits_mshrTask` | 输入 | 1 | 第一槽任务类型 |
| 66 | `io_pipeStatusVec_2_valid` | 输入 | 1 | 第二流水槽有效 |
| 67 | `io_pipeStatusVec_2_bits_txChannel` | 输入 | 3 | 第二槽通道；bit 0 参与匹配 |
| 68 | `io_pipeStatusVec_2_bits_mshrTask` | 输入 | 1 | 第二槽任务类型 |
| 69 | `io_pipeStatusVec_3_valid` | 输入 | 1 | 第三流水槽有效 |
| 70 | `io_pipeStatusVec_3_bits_txChannel` | 输入 | 3 | 第三槽通道；bit 0 参与匹配 |
| 71 | `io_pipeStatusVec_3_bits_mshrTask` | 输入 | 1 | 第三槽任务类型 |
| 72 | `io_pipeStatusVec_4_valid` | 输入 | 1 | 第四流水槽有效 |
| 73 | `io_pipeStatusVec_4_bits_txChannel` | 输入 | 3 | 第四槽通道；bit 0 参与匹配 |
| 74 | `io_pipeStatusVec_4_bits_mshrTask` | 输入 | 1 | 第四槽任务类型 |
| 75 | `io_toReqArb_blockMSHRReqEntrance` | 输出 | 1 | 预测值达到 16 的组合阻断，不等于物理满或所有源禁发 |
| 76 | `io_sliceId` | 输入 | 2 | 组合写入 `out.addr[7:6]`；配置有效期 OPEN |

端口核对只闭合名称、方向、宽度与静态连线。状态槽的生产可达性、字段编码、配置变化合法性和缺输出字段的必要性仍由对应 requirement 与 observation ID 承接。

## 主要风险与未决项

| OPEN | 影响 | 承接与关闭条件 |
| --- | --- | --- |
| `OPEN-PROTOCOL-01` | opcode、对齐、保留值、字段合法组合与握手规则未知 | 提供适用 CHI/本地接口条款及合法、非法对照 |
| `OPEN-PIPE-01` | 满态 pipe 尝试、无 ready 时的产品语义及父级接受身份未知 | MainPipe/Slice 提供提交、保留和满态处置规则 |
| `OPEN-CREDIT-01` | 本地出口握手不能证明远端完成、MSHR 回收或信用返还 | 系统/MSHR 提供逐 UID 响应、回收、信用守恒和观察事件 |
| `OPEN-SLICE-01` | 地址高位取舍、slice 映射和停顿期变化稳定性未知 | Slice/SAM 提供映射、配置单位与有效窗口 |
| `OPEN-OBSERVE-01` | `tgtID/srcID/size`、FIFO 计数和 RAM 回执不可见 | 消费者确认必要性并给出同基线观察或独立结构证明 |
| `OPEN-RESET-01` | 活跃复位输入、50 周期收敛窗口、释放及已出站事务终态未知 | 复位集成给出生产窗口、释放约束和跨层终态 |
| `OPEN-ORACLE-01` | 仅靠 RTL/旧交付无法形成独立产品 expected | 设计负责人提供评审后的独立微架构与协议条款 |
| `OPEN-VERIFY-01` | 当前阶段尚无当前基线构建、运行、比较和覆盖回执 | 后续执行当前受管构建、定向、稳定全量并复核全部证据 |

主要实现风险包括：pipe 无 ready 导致接受只能由后续交付间接重建；预测压力可由任意 status 组合驱动，但生产可达性未证；满态同拍出队不得预扣当前沿容量；空队列无直通；停顿期需检查字段保持；`sliceId` 可在有效停顿时组合改变地址；RAM 数据面无复位，旧数据不可当作有效请求；仿真初始化分支不等于产品复位合同。

## 观察精度与未证明字段

当前端口足以直接采样 47 个输入和 29 个输出，但不足以直接读取 FIFO 内部状态、RAM 写入或系统完成。下列 ID 是后续检查点、残余与覆盖缺口的共同引用；缺端口本身不证明字段不承担产品义务。

| 观察 ID | 字段或状态 | 当前源码路径与端口事实 | 判断 | 关闭条件与承接 |
| --- | --- | --- | --- | --- |
| `OBS-01-TGTID` | `tgtID` | pipe/MSHR 各 11 位输入，经 `TXREQ.sv:109–110` 接到 Queue，但未进入 `Queue16_CHIREQ.sv:157–175` 的 RAM 写包，也无 TXREQ 输出 | 顶层不可观察；是否需要并未证明 | Slice/SAM/消费者说明实际路由位置，给同基线观察或结构证明 |
| `OBS-02-SRCID` | `srcID` | pipe 输入 11 位，MSHR 路径在 `TXREQ.sv:111` 固定为 0；Queue 未写入或导出 | 顶层不可观察；直发零值是否合理 OPEN | 下游身份生成/改写合同与父级逐 UID 观察 |
| `OBS-03-SIZE` | `size` | MSHR 输入 3 位、pipe 路径固定 0；未进入 Queue 写包或 TXREQ 输出 | 顶层不可观察；地址/字节单位语义 OPEN | CHI 字段条款、消费端需求及父级观察 |
| `OBS-04-COUNT` | 实际 q、指针、`maybe_full`、5 位预测值 | Queue 内部 `enq_ptr_value`、`deq_ptr_value`、`maybe_full`、`io_count`；TXREQ 只导出 `block` 与 `ready`，不导出 q 或预测全值 | 只能由端口握手间接追踪；非法/歧义历史下不能反证内部一致性 | 若内部状态是必验义务，由设计给合法观察点或独立结构证明；当前 q 预期属于参考历史 |
| `OBS-05-RAM` | 16×137 RAM 写使能、地址、数据与旧值 | `Queue16_CHIREQ.sv:149–175` 写包与 `ram_16x137.sv:71–90` 存储；顶层只见部分有效输出字段 | 写副作用无直接回执；invalid 输出不能读作有效存储 | 由独立存储结构证明或父级可绑定观察承接；不得读取内部 RAM 自证 |
| `OBS-06-ZERO` | 12 个固定为零的可视输出字段 | `returnNID`、`stashNIDValid`、`returnTxnID`、`ns`、`lpIDWithPadding`、`snoopMe`、`tagOp`、`traceTag`、`mpam_perfMonGroup`、`mpam_partID`、`mpam_mpamNS`、`rsvdc`；写包对应零段在 `Queue16_CHIREQ.sv:157–175` | 输出值直接可见，但“必须为零”的协议依据尚未确认 | 按适用 opcode 的 CHI/本地接口合同逐字段确认；不把实现常量当协议判据 |
| `OBS-07-ADDR` | 48 位地址高两位与 slice 位 | 输入 `[47:46]` 不进入重建；保存段 `[45:6]` 移到输出 `[47:8]`，输出 `[7:6]` 取实时 `sliceId`，`[5:0]` 保持 | 投影可直接观察；高两位丢弃、实时配置覆盖及合法窗口 OPEN | Slice/SAM 提供地址域、映射、对齐、配置单位与停顿条款；分别保留高两位和活跃变换探针 |
| `OBS-08-SLICE` | `sliceId` 生命周期 | `io_sliceId` 直连 `io_out_bits_addr[7:6]`；停顿中变化不经时钟锁存即可改变同一有效队首地址 | 组合跟随可直接观察；变化是否合法未证 | 集成合同定义每实例固定接线、配置生效/失效窗口及必须保持的时段 |
| `OBS-09-REMOTE` | 下游接收后的响应、回收、信用与取消终态 | TXREQ 没有响应输入、完成回执、信用事件或远端取消观察，仅有 `out.ready` 本地握手 | 本层无法证明端到端完成 | 下游/MSHR/系统合同提供逐 UID 事件和信用守恒关系；保持 `OPEN-CREDIT-01` |

`env/monitor.py` 的当前监控面限于实际 76 个顶层引脚并按 `txnID` 关联有效展示；它不读取 DUT 内部信号。后续运行可以比较候选轨迹，但上述开放观察点不能因覆盖命中而关闭。

## 覆盖目标与退出约定

覆盖目标同时保留以下约束，不因报告交付或缺口分类而降低：

- 最终原始 RTL 行覆盖率必须严格大于 **60%**。
- 原生覆盖门限保持 line **99%**、branch **99%**、toggle **90%**，范围为当前三文件实例闭包。
- 功能覆盖使用 `ucagent-default-coverage-v1` 的 `toffee-default-goals`，每个正权重 cover group、point 和 cross 默认 **100%**，除非验证合同给出明确且不改写既有目标的依据。
- 保留 `COVERAGE-POLICY.json` 要求的必验场景和逐缺口审阅；不得删 bin、缩交叉、降目标、扩大豁免、借用旧回执或用 DUT 自证。

阶段 1 已完成输入盘点并形成范围约定；当前 DUT 功能理解阶段的退出条件是以真实 RTL、已有实现、76 项端口、合法域、时序、观察精度和独立来源状态形成可供分组/检查点使用的设计合同，并由 Checker 验收。本阶段不构建或运行 DUT；当前构建、冒烟、功能、覆盖和硬件结论仍留待后续阶段。验证报告交付的退出条件是所有实际执行结果、失败/错误/不确定项、未运行范围和覆盖缺口均有可追溯记录；硬件通过的退出条件更严格，必须满足当前身份、独立 oracle、实际比较、完成义务、覆盖目标且不存在阻塞验收的失败或缺口。两者不得混写。

## 功能规格复核与追溯记录

本次复核覆盖当前三份 RTL、76 项导出端口、`baseline.json`、`COVERAGE-POLICY.json`、`env/bundle.py`、`env/monitor.py`、当前复用的模型/比较器/覆盖/测试，以及只读 `previous_project` 的设计规格、验证规格、逐行映射和六份 OPEN 报告。复核结论只关闭“功能分组、要求与检查点之间的结构一致性”，不关闭任何硬件正确性、协议合法域、独立 oracle、运行或覆盖目标。

| 行为族 | 主责任要求 | 唯一主检查点 | 追溯结论 |
| --- | --- | --- | --- |
| `G-SELECT` | `TXREQ-R-SELECT`、`TXREQ-R-PIPE` | `TXREQ-CK-SELECT`、`TXREQ-CK-PIPE` | 覆盖 pipe 优先、MSHR 握手、争用等待、空选和不直通；pipe 无回执与满态语义保持 OPEN。 |
| `G-PRESSURE` | `TXREQ-R-PRESSURE` | `TXREQ-CK-PRESSURE` | 覆盖 `q+1+Σai-d`、四位槽贡献、第 5 位阈值、`ready` 源歧义和同沿释放不预扣；槽生产可达性保持 OPEN。 |
| `G-QUEUE` | `TXREQ-R-QUEUE`、`TXREQ-R-OBSERVE` | `TXREQ-CK-QUEUE`、`TXREQ-CK-OBSERVE` | 覆盖空满、无直通、同沿并发、回绕、旧队首和排空；内部 q、指针与 RAM 回执不作为直接观察。 |
| `G-FIELDS` | `TXREQ-R-FIELDS`、`TXREQ-R-ADDRESS`、`TXREQ-R-SLICE`、`TXREQ-R-PROTOCOL`、`TXREQ-R-OBSERVE` | `TXREQ-CK-FIELDS`、`TXREQ-CK-ADDRESS`、`TXREQ-CK-SLICE`、`TXREQ-CK-PRODUCT`、`TXREQ-CK-OBSERVE` | 覆盖 26 个可见字段、12 个常量候选、地址重构、实时 `sliceId` 和缺失 `tgtID/srcID/size`；CHI 合法域、裁剪正确性和配置生命周期保持 OPEN。 |
| `G-DELIVERY` | `TXREQ-R-DELIVERY`、`TXREQ-R-CREDIT`、`TXREQ-R-QUEUE`、`TXREQ-R-PROTOCOL` | `TXREQ-CK-DELIVERY`、`TXREQ-CK-CREDIT`、`TXREQ-CK-QUEUE`、`TXREQ-CK-PRODUCT` | 只比较本地握手、旧队首和逐 UID 释放；远端响应、MSHR 回收、信用返还和系统进展保持 OPEN。 |
| `G-RESET` | `TXREQ-R-RESET`、`TXREQ-R-RESET-CONTRACT` | `TXREQ-CK-RESET`、`TXREQ-CK-RESET-CONTRACT` | 覆盖异步资格撤销、本地取消、释放后新 UID；活跃 reset 输入、RAM 写副作用、同步释放和已出站终态保持 OPEN。 |

`TXREQ-R-ORACLE` 与 `TXREQ-R-VERIFY` 是所有行为族共用的横切控制，分别检查独立预期来源和当前基线执行证据，因此可被多个组引用；它们不是第七个行为族，也不取代上表的互斥行为归属。十五个 requirement 都有至少一个检查点，十五个检查点都只对应一个 requirement；观察 ID `OBS-01` 至 `OBS-09` 均能反向落到上述要求，不把缺端口写成不适用或已通过。

独立 oracle 与合法域复核结果仍为 `0 confirmed / 7 inferred / 8 open`。`input_inventory.json` 的 `documents` 为空，故没有启动时已提供且未变化的独立文本规格；本轮写成的设计/验证文本、当前 RTL、只读旧规格和旧运行均不能升级为 `confirmed`。实际端口的任意位型只属于物理域，验证侧显式复位、静默槽和固定切片属于受控候选域，均不等于 MainPipe/MSHR/SAM/CHI/下游系统已确认的产品合法域。

`input_inventory.json` 的文档清单为空，因此 3.4.1 没有原始文本物理行可映射；未复用旧 `txreq-line-map.md` 中指向当前不存在的 `inputs/rtl2spec/` 文件的条目，也未补造当前行号。3.4.2 因而完成的是分组、要求、检查点、端口和依据之间的语义复核，而非逐行来源映射。后续若挂载原始文本规格，必须按新盘点路径重新执行逐行映射。

历史映射只作定位，不继承结果：上一交付的 `tests/test_txreq_scenarios.py::test_reset_convergence[high]` 与 `[low]` 在 isolated、full、refine 运行均因 `LookupError: PROTOCOL-LEGAL` 未完成首笔请求，对应本规格的 `TXREQ-S-RESET-CONVERGENCE`/`TXREQ-R-RESET`，不能证明当前基线接受、字段、交付或复位收敛。当前测试同时保留历史 `public-292ba8ef6` 键，并在核对当前接口/投影后为 `public-9b0eeb0a5` 绑定继承的冻结首发 profile；它执行当前候选收敛路径，但不把旧运行或旧 PASS 绑定到新基线，也不关闭 `OPEN-PROTOCOL-01`/`OPEN-RESET-01`。

来源身份已发生可核对的变化：当前三份 RTL 的 SHA-256 均不同于上一设计规格记录的 SHA-256，而物理行数仍分别相同。旧 RTL 字节未挂载，无法声称具体行级语义差分；本规格的行为与检查点均由当前挂载 RTL 重新静态核对，旧 public-292ba8ef6 运行、回执、覆盖计数和 PASS 均不能绑定到 public-9b0eeb0a5。当前 `model.py` 与 `tests/test_txreq_scenarios.py` 已按当前基线调整依据文字和首发绑定，其余复用源码与比较器/覆盖定义保持原实现；来源复用不等于当前行为或产品合法域已独立确认。

本次复核未发现遗漏的 requirement 或 checkpoint 链接，未改动既有 ID、basis 或覆盖目标；实际修正是补齐本节复核、历史节点映射、真实来源变化及 3.4.1 不适用依据。剩余待确认项为 `OPEN-PROTOCOL-01`、`OPEN-PIPE-01`、`OPEN-CREDIT-01`、`OPEN-SLICE-01`、`OPEN-OBSERVE-01`、`OPEN-RESET-01`、`OPEN-ORACLE-01` 与 `OPEN-VERIFY-01`，均保持原责任人和关闭条件。

```yaml
kind: design
dut: txreq
behavior_groups:
  - id: G-SELECT
    behavior: "pipe 优先选源、MSHR 握手准入、争用等待与空选"
    source: "inputs/rtl/TXREQ.sv#L103-L173"
    responsibility: "TXREQ 选择至多一个本地写候选；MainPipe/Slice 承接无回执入口的提交许可；MSHR 承接等待身份和重提规则"
    requirements: [TXREQ-R-SELECT, TXREQ-R-PIPE, TXREQ-R-ORACLE, TXREQ-R-VERIFY]
  - id: G-PRESSURE
    behavior: "四槽预测压力、入口阻断与沿前本地容量"
    source: "inputs/rtl/TXREQ.sv#L81-L102"
    responsibility: "TXREQ 组合计算预测压力并输出 MSHR ready/block；MainPipe 与请求仲裁端承接槽语义、预留和状态重叠规则"
    requirements: [TXREQ-R-PRESSURE, TXREQ-R-PIPE, TXREQ-R-ORACLE, TXREQ-R-VERIFY]
  - id: G-QUEUE
    behavior: "16 项本地入队、FIFO 顺序、有效队首保持、空满与并发"
    source: "inputs/rtl/Queue16_CHIREQ.sv#L98-L204"
    responsibility: "TXREQ FIFO 按物理空间写入并在出口握手释放队首；RAM 提供同步写和组合读"
    requirements: [TXREQ-R-QUEUE, TXREQ-R-OBSERVE, TXREQ-R-ORACLE, TXREQ-R-VERIFY]
  - id: G-FIELDS
    behavior: "请求字段择源、固定字段、切片地址重建与观察裁剪"
    source: "inputs/rtl/TXREQ.sv#L108-L175"
    responsibility: "TXREQ 提供可见字段投影；Slice/SAM 与下游消费者承接地址配置、路由、缺失字段和 CHI 合法域"
    requirements: [TXREQ-R-FIELDS, TXREQ-R-ADDRESS, TXREQ-R-OBSERVE, TXREQ-R-SLICE, TXREQ-R-PROTOCOL, TXREQ-R-ORACLE, TXREQ-R-VERIFY]
  - id: G-DELIVERY
    behavior: "下游请求握手、本地释放、远端完成与信用移交"
    source: "inputs/rtl/TXREQ.sv#L143-L176"
    responsibility: "TXREQ 仅证明本地请求交付；消费者确认交接和负载规则，系统/MSHR 承接响应、回收、信用和进展"
    requirements: [TXREQ-R-QUEUE, TXREQ-R-DELIVERY, TXREQ-R-CREDIT, TXREQ-R-PROTOCOL, TXREQ-R-ORACLE, TXREQ-R-VERIFY]
  - id: G-RESET
    behavior: "高有效异步复位、本地资格撤销与恢复"
    source: "inputs/rtl/Queue16_CHIREQ.sv#L109-L148"
    responsibility: "TXREQ 撤销本地队列资格；Slice/系统复位集成承接释放、输入许可、仿真收敛和已出站事务"
    requirements: [TXREQ-R-RESET, TXREQ-R-RESET-CONTRACT, TXREQ-R-ORACLE, TXREQ-R-VERIFY]
requirements:
  - id: TXREQ-R-SELECT
    statement: "在已建立 q 且沿前输入稳定的非复位窗口，q<16 时 pipe.valid 优先成为唯一写候选，即使预测压力 block=1 仍可写；pipe.valid=0 时仅 MSHR valid&&ready 构成写候选。候选在沿前决定，上升沿提交，出口先比较旧队首；非空非满允许一入一出同沿。"
    precondition: "从明确复位和可追踪本地事件建立 q；pipe 提交合法性见 TXREQ-R-PIPE，MSHR 保持/撤回/重提见 TXREQ-R-PROTOCOL。"
    observation: "记录 pipe/MSHR valid、完整 payload、MSHR ready、四槽、block、沿前旧队首和 out.valid/ready；MSHR 握手可直接观察，pipe 候选仅由 q<16 与后续交付间接对账。"
    timing: "沿前选择至多一个入口；沿上先保证旧队首先交付，再更新最多一个入口和队首。沿后另查新 q 对应的组合压力与下一队首。"
    prohibition: "不把 pipe.valid、MSHR.ready 或 block 单独当写入/接受，不把争用中的 MSHR 记入队，不直通，不预扣同沿出队。"
    source: "inputs/rtl/TXREQ.sv#L103-L175"
    basis: inferred
    next_action: "取得 MainPipe/MSHR 适用接口合同及父级接受身份证据。"
    responsibility: "Slice/MainPipe/MSHR 负责人提供生产者合同；验证侧派生独立候选判据。"
    closure_condition: "本基线条款明确提交许可、握手和身份对应，并能形成区分错误选择、双写或空态直通的独立 expected。"
  - id: TXREQ-R-PIPE
    statement: "pipe 没有 ready 或拒绝回执；当前结构在 q<16 时对 pipe.valid 形成写候选且不受 MSHR 压力阻断反向抑制，q=16 时 Queue enq_ready=0 使尝试不写。MainPipe 的提交、保留许可及满态拒写产品含义仍未知。"
    precondition: "从可追踪 q 判定物理容量；满态 pipe 尝试仅作为边界探针，除非生产者合同证明可达并定义预期。"
    observation: "记录 pipe.valid 与沿前 q、block、ready、FIFO 输出和后续 UID；顶层没有 pipe ready、写回执或 q 输出。"
    timing: "pipe.valid 在沿前选择并在上升沿尝试写；满态即使同沿出队也不复用槽位，下一沿才释放容量。"
    prohibition: "不把无 ready 输入称为握手，不把 block 解读为禁止 pipe，不默认满态尝试合法或可静默丢弃，不构造无来源 expected。"
    source: "inputs/rtl/TXREQ.sv#L103-L173"
    basis: open
    next_action: "MainPipe/Slice 负责人提供本基线提交、保留槽规则和父级接受证据。"
    responsibility: "MainPipe/Slice 负责人；验证侧区分产品合法场景与压力探针。"
    closure_condition: "独立规则明确 pipe 发射许可、满时可达性和结果，并可绑定父级身份观察。"
  - id: TXREQ-R-PRESSURE
    statement: "当前候选值为 q + 1 + a1 + a2 + a3 + a4 - d；ai=valid_i&mshrTask_i&txChannel_i[0]，d=valid_1&~(mshrTask_1&txChannel_1[0])。第 5 位 predicted[4] 即 predicted>=16 时 block=1；ready=~pipe.valid&~block，二者均未显式受 reset 门控。"
    precondition: "q 由 16 项独立历史重建且 0<=q<=16；四槽按沿前状态输入，txChannel 只有 bit 0 参与公式，bit[2:1] 不参与。"
    observation: "同时记录四槽 valid/mshrTask/txChannel、沿前 q 历史、P/M valid、MSHR ready、block、out.valid/ready 和真实握手；q 与完整预测值不可直接观察。"
    timing: "每个稳定窗口按当前 q/status 组合求值；上升沿后 q/队首更新，再由新 q/status 求值。阈值按沿前 q 判定，不提前计入同沿交付。"
    prohibition: "不把任意 status 组合当生产可达，不把本地 block 当系统信用，不在 reset 期把组合 ready 当接受，不把 ready=0 单独归因于 pipe 或压力。"
    source: "inputs/rtl/TXREQ.sv#L81-L102"
    basis: inferred
    next_action: "获取四槽编码、生产生命周期和 MSHR 完成/信用守恒合同。"
    responsibility: "MainPipe/系统信用负责人定义生产状态；验证侧比较本地组合候选。"
    closure_condition: "独立条款定义状态来源和计账关系，父级证据支持合法前态及信用解释。"
  - id: TXREQ-R-DELIVERY
    statement: "非复位时展示的有效队首只有在 out.ready 与 out.valid 同沿俱高时交付一次；停顿维持有效队首及固定配置下的可见请求字段。"
    precondition: "由有许可的入队历史建立不同身份；固定 sliceId，停顿与服务窗口由消费者合同确认。"
    observation: "沿前记录 out.ready/out.valid 和全部可见 payload，对照最早未交付 UID。"
    timing: "沿前比较并展示，握手上升沿结清该 UID；ready 低期间持续观察，沿后才更新队首。"
    prohibition: "禁止停顿期间消费、提前更换队首、重复交付或越过在途项。"
    source: "inputs/rtl/TXREQ.sv#L143-L175"
    basis: inferred
    next_action: "取得下游接线与握手、停顿稳定和服务窗口合同。"
    responsibility: "Slice 与下游消费者提供接口承诺；验证侧逐 UID 核对本地交付。"
    closure_condition: "独立下游合同定义交付与配置窗口，运行对账全部许可接受、交付和本地取消。"
  - id: TXREQ-R-CREDIT
    statement: "out.valid 与 out.ready 同沿只证明请求交给本地下游并释放 FIFO 项，不证明远端接受、响应完成、MSHR 回收或信用归还。"
    precondition: "只在请求端口评价本地交付；端到端完成需响应和信用观察。"
    observation: "DUT 无响应输入、消费信号和信用回执。"
    timing: "本地释放发生在出口握手上升沿；其后完成时间未知。"
    prohibition: "不将出口握手或 FIFO 清空写作端到端完成。"
    source: "previous_project/docs/spec/design/txreq.md#独立依据与-open-要求"
    basis: open
    next_action: "获取下游响应归属、MSHR 回收和信用返还的本基线合同及观察事件。"
    responsibility: "CHI 下游及系统/MSHR 负责人；验证侧分账本地交付和系统完成。"
    closure_condition: "独立合同定义同一事务的接受、完成、回收和信用返还及时间关系。"
  - id: TXREQ-R-QUEUE
    statement: "当前结构为 16×137 FIFO；full=(enq_ptr==deq_ptr)&maybe_full，empty=(enq_ptr==deq_ptr)&~maybe_full。do_enq=~full&enq_valid，do_deq=ready&~empty；非空按序展示，空态无直通，非满非空允许一入一出同沿，满态即使同沿交付也不写。"
    precondition: "从明确复位和可追踪入口/出口握手建立 q=0..16；pipe 候选仅在非满成立，MSHR 仅在非复位握手成立。"
    observation: "比较每个有效沿的旧队首与沿后下一队首及 26 个可见字段；q 由事件历史间接推导，顶层无 count、指针或 RAM 回执。"
    timing: "RAM 在写使能的上升沿同步写，读地址组合返回内容；空态首项写后沿才展示，最早下一沿消费。同拍先快照并比较旧队首，再应用至多一入一出。"
    prohibition: "不检查 invalid payload，不读取 RAM 内部值自证，不允许直通、重复、丢失、乱序或满态同沿复用；任意 q 历史仍需独立生产者合法性。"
    source: "inputs/rtl/Queue16_CHIREQ.sv#L98-L204"
    basis: inferred
    next_action: "以独立 FIFO 规则和生产者合法域建立参考队列，执行身份级交付与清账。"
    responsibility: "验证侧建立参考历史；上游和协议负责人确认合法请求前提。"
    closure_condition: "独立合同确认输入与交付语义，真实运行逐项比较接受到交付且义务结清。"
  - id: TXREQ-R-FIELDS
    statement: "当前入口投影从选中源取 txnID/opcode/likelyshared/allowRetry/pCrdType/expCompAck 和四个 memAttr；pipe 的 qos/order/snpAttr 固定为 14/0/1，MSHR 三项取输入。returnNID、stashNIDValid、returnTxnID、ns、lpIDWithPadding、snoopMe、tagOp、traceTag、mpam_perfMonGroup、mpam_partID、mpam_mpamNS、rsvdc 共 12 个可见字段固定为 0。"
    precondition: "只比较已入队且 out.valid=1 的请求；字段组合、常量和 opcode 适用条款须由独立协议确认。"
    observation: "在有效展示与握手沿采样全部 26 个可见字段；tgtID、srcID、size 没有顶层输出，不能由零值字段反推。"
    timing: "共享字段在入口写沿按 pipe 优先级采样，随后随 FIFO 保留至交付；qos/order/snpAttr 按源投影，停顿保持。"
    prohibition: "不把实现常量或 pipe 固定值当协议正确性，不比较无效 payload，不为缺失字段补零，不使用 DUT 实际值生成 expected。"
    source: "inputs/rtl/TXREQ.sv#L108-L170"
    basis: inferred
    next_action: "获取 CHI 适用字段条款和本地 pipe/MSHR 请求格式合同。"
    responsibility: "CHI/TXREQ 设计负责人提供合法字段域；验证侧按来源身份形成独立 expected。"
    closure_condition: "独立合同明确字段合法组合、常量和保留字段，且所需字段均有观察证据。"
  - id: TXREQ-R-ADDRESS
    statement: "当前保存输入 addr 的全部 48 位，但输出重建为 {saved[45:6], sliceId[1:0], saved[5:0]}：输入位 [47:46] 被丢弃，输入段 [45:6] 移到输出 [47:8]，实时 sliceId 写入输出 [7:6]，低 6 位不变。"
    precondition: "只对 out.valid=1 的有效队首比较；固定 slice 是稳定字段对照前提，地址映射及停顿期变化合法性由独立合同确定。"
    observation: "在入口沿保存完整输入 addr，在组合变化窗口、有效停顿和真实握手采输出 48 位 addr、sliceId、valid/ready。"
    timing: "保存段在入口写沿随请求入 RAM；sliceId 不经锁存，变化即在输出 [7:6] 组合传播，可改变同一停顿队首地址。"
    prohibition: "不因输入输出同为 48 位认定裁剪正确，不假设停顿配置变化合法，不把实时跟随单独当映射正确证据。"
    source: "inputs/rtl/TXREQ.sv#L174-L175"
    basis: inferred
    next_action: "获取本基线地址映射及 sliceId 配置有效期、停顿稳定条款。"
    responsibility: "地址/Slice 集成负责人；验证侧分开产品固定配置与边界探针。"
    closure_condition: "独立依据确认高位处理、位映射、配置单位及停顿稳定规则。"
  - id: TXREQ-R-OBSERVE
    statement: "当前顶层不能直接观察 tgtID、srcID、size、真实 q/指针、完整 5 位压力值、RAM 写读回执、下游远端完成或信用事件；可见的 12 个零字段是否协议必需也未确认。这些都是 OBS-01 至 OBS-09 的开放观察边界。"
    precondition: "只对实际导出的 47 输入/29 输出及与源码、端口相符的间接历史建立直接 expected；缺字段不得用零、内部状态或 DUT 实际值补齐。"
    observation: "env/bundle.py 与 env/monitor.py 可采完整顶层引脚；q 只能由接受/交付历史间接追踪，RAM 内部状态不在允许的 oracle 观察面。"
    timing: "顶层快照与实际入口写沿、组合 window、出口握手沿和异步 reset 传播对齐；不可把内部推测时点冒充直接观察。"
    prohibition: "不以缺端口缩小规范，不从内部 RAM/寄存器自证，不把可见零字段当作缺失字段已传递或被消费者忽略。"
    source: "previous_project/docs/spec/design/txreq.md#端口责任观察精度与证据边界"
    basis: open
    next_action: "父级或消费者提供必需字段合同、观察点或同基线独立结构证明。"
    responsibility: "Slice/消费者与验证环境负责人。"
    closure_condition: "每个必需字段有独立语义及可绑定观察，或明确承接与残余。"
  - id: TXREQ-R-RESET
    statement: "当前 Queue16_CHIREQ 在 posedge reset 异步将 enq_ptr_value、deq_ptr_value、maybe_full 清零；传播后 empty=1、out.valid=0。RAM 无 reset 端口，ready/block 也未显式受 reset 门控；reset 高且时钟沿满足 do_enq 时 RAM 可写而控制仍处复位态。"
    precondition: "普通事务记账暂停复位窗口；用可追踪旧身份建立空/部分/满前态，并在集成许可后观察恢复。活跃 reset 输入只作边界实验。"
    observation: "在无时钟沿的断言传播后观察 out.valid 撤销；释放后观察首笔独立新身份、有效字段、唯一交付和两个静默沿。reset 期 ready/block 仅记录，不单独作为事务观察。"
    timing: "控制寄存器异步响应 posedge reset；RAM 仅在时钟上升沿且 do_enq 时更新，读组合；reset 释放无同步器或固定周期义务。"
    prohibition: "不要求 RAM 清零，不把复位期 ready 当接受，不把 control reset 当作已出站取消，不在无合同下规定活跃 reset 入口或 RAM 写副作用。"
    source: "inputs/rtl/Queue16_CHIREQ.sv#L109-L148"
    basis: inferred
    next_action: "获取系统复位输入许可、释放同步窗口和已出站事务处置条款。"
    responsibility: "Slice/复位集成负责人定义跨层窗口；验证侧保留本地异步清资格检查。"
    closure_condition: "独立合同确认断言/释放、输入静默或许可、旧事务终态和首笔恢复。"
  - id: TXREQ-R-RESET-CONTRACT
    statement: "产品上电初值、复位期间允许输入、ready/block 在 reset 期的含义、异步释放规则、RAM 是否允许在 reset+clock 时写，以及已出站请求存续/重试规则均未确认；仿真初始求值只检验完整复位后的收敛。"
    precondition: "活跃输入复位只作为受控边界实验；没有集成许可时不在 reset 期发射请求。"
    observation: "可见 reset、ready/block、out.valid 和本地请求端口；无 RAM 写回执、跨层取消、重试或响应观察。"
    timing: "控制异步断言可从源码确认；释放稳定周期、输入静默窗口、活跃复位写时相和系统恢复时限未知。"
    prohibition: "不把本地 out.valid 清空当作系统取消成功，不把 reset 期组合 ready 当握手，不为 RAM 写副作用指定产品预期。"
    source: "previous_project/docs/spec/design/txreq.md#独立依据与-open-要求"
    basis: open
    next_action: "Slice/复位集成负责人提供本基线复位与跨层事务处置条款。"
    responsibility: "Slice/复位集成负责人。"
    closure_condition: "合同明确异步断言、释放同步、输入许可和已出站身份终态。"
  - id: TXREQ-R-PROTOCOL
    statement: "当前没有挂载可确认本基线 opcode、地址对齐/字节单位、12 个固定零字段、字段组合和下游握手义务的独立 CHI 及本地接口合同；当前 RTL 不对这些编码做合法/非法判定。"
    precondition: "只有经适用协议与真实生产者历史证明的样本可承担产品功能判定，其余位型实验只作 characterize/probe；当前复位收敛使用从上一交付冻结记录继承的 Slice 0 首发候选，并已核对当前接口/投影，产品级完整合法域仍未确认。"
    observation: "有效请求字段、入口许可与 out 握手可见，无响应通道；12 个零输出可见但其协议含义未确认。"
    timing: "协议稳定、opcode 有效组合和响应时间依赖尚未提供的适用条款。"
    prohibition: "不从 RTL 可接受任意位型推断合法，不把旧 public-292ba8ef6 运行结果当作当前 confirmed；当前继承 profile 的 expected 来自驱动前冻结的输入派生表，不读取 actual，也不关闭 OPEN-PROTOCOL-01。"
    source: "previous_project/docs/spec/design/txreq.md#独立依据与-open-要求"
    basis: open
    next_action: "提供 CHI IHI 0050E.b 本地原件及 Slice/TXREQ 本地请求合同。"
    responsibility: "CHI 协议和 TXREQ 设计负责人。"
    closure_condition: "适用版本、条款、字段合法域、对齐、保留值和握手时序逐项落入独立判据。"
  - id: TXREQ-R-SLICE
    statement: "当前叶端将 io_sliceId[1:0] 组合插入 out.addr[7:6]；每个 Slice 实例应如何配置、地址映射是否正确、停顿期是否允许变化，尚无当前工作区可独立核验的条款。"
    precondition: "稳定字段检查可在固定 sliceId 下进行；在有效停顿期间改变 sliceId 只作组合探针，不预设为产品合法。"
    observation: "sliceId、完整 48 位 out.addr、valid/ready 可直接观察；变化前后需保持同一有效队首，并同时比较除 addr 外的全部可见字段。"
    timing: "sliceId 变化立即改变有效队首的 out.addr[7:6]，不经时钟锁存，也不等待下次入队或握手。"
    prohibition: "不把实时跟随认定为映射正确或变化合法，不把固定配置样本推广到动态重配，不用单比特匹配代替完整地址比较。"
    source: "previous_project/docs/spec/design/txreq.md#独立依据与-open-要求"
    basis: open
    next_action: "地址/Slice 集成负责人提供映射、配置生命周期和停顿稳定条款。"
    responsibility: "地址/Slice 集成负责人。"
    closure_condition: "独立合同定义地址映射以及握手/停顿期间 sliceId 的有效窗口。"
  - id: TXREQ-R-ORACLE
    statement: "当前 RTL、旧交付规格和旧运行结果不能独立确定本 DUT 的产品 expected。"
    precondition: "inferred 规则可作为静态追溯候选，不能支持产品 PASS。"
    observation: "部分字段可由出口观察，但仍有 OPEN-OBSERVE-01 缺口。"
    timing: "完成窗口由独立协议和父级合同定义，当前未知。"
    prohibition: "不使用 RTL、本轮自写文档、旧 PASS 或 DUT 实际值关闭 oracle 缺口。"
    source: "previous_project/docs/spec/design/txreq.md#独立依据与-open-要求"
    basis: open
    next_action: "TXREQ 设计负责人提供评审后的本基线微架构、协议和 producer/consumer 条款。"
    responsibility: "TXREQ 设计负责人和验证负责人。"
    closure_condition: "每项产品要求都有适用独立来源、可区分判据及观察或明确承接。"
  - id: TXREQ-R-VERIFY
    statement: "当前只建立候选行为与范围，尚待在当前基线执行受管构建、执行、逐项比较、完成性和覆盖证据。"
    precondition: "采用已登记 RTL、构建配方和测试入口；使用有来源的合法历史或明示边界实验。"
    observation: "构建身份、实际种子、精确 nodeid、判定、必要波形和原生/功能覆盖回执。"
    timing: "在后续实现、执行和复核阶段采集，本阶段不提前宣称结果。"
    prohibition: "不继承旧 PASS，不用覆盖命中替代字段比较或义务清账。"
    source: "previous_project/docs/spec/design/txreq.md#独立依据与-open-要求"
    basis: open
    next_action: "后续阶段在当前基线生成受管构建与签名回执，逐项记录失败和未执行范围。"
    responsibility: "验证负责人；其他证明项由各自验收方按适用范围提供。"
    closure_condition: "当前选择、基线和实际执行证据对账，必验项及覆盖缺口按合同处置。"
checkpoints:
  - id: TXREQ-CK-SELECT
    requirement: TXREQ-R-SELECT
    stimulus: "在合同许可且 q<16 的前态安排无有效、仅 pipe、仅 MSHR、双有效四种组合，双有效给两源不同 txnID 和 payload；另安排预测压力已触发 MSHR block 但物理非满的 pipe 候选，以及旧队首出队/不出的配对。未知的 MSHR 保持、撤回或重提仅作边界探针。"
    observation: "每次上升沿前采 reset、两路 valid 与完整输入、四槽、MSHR ready、block、q 历史和 out.valid/ready/旧队首；沿后检查下一队首与压力。pipe 无回执，以非满候选和后续出口身份间接对账。"
    comparison: "以独立准入合同和输入历史预计至多一个写候选；双有效必须发现 MSHR 优先、双写或 block 误禁 pipe；空态必须发现直通，非空并发必须发现丢项或重复。"
    completion: "排空真实接受的 UID；争用中未接收 MSHR 在合法后续握手前不得出现在输出，等待不记作接受。"
  - id: TXREQ-CK-PRESSURE
    requirement: TXREQ-R-PRESSURE
    stimulus: "从可追踪复位/事件历史建立 q=10、11、12、14、15、16；q=15 静止差分第一槽无效、有效未命中、命中，q=11 四槽全命中并逐槽去贡献；另翻转 txChannel[2:1]；非重置窗口同时安排 pipe-only 与 no-pipe。未确认状态组合只作边界探针。"
    observation: "沿前记录四槽 valid/mshrTask/txChannel、P/M valid、MSHR ready、block 和出口握手；q 仅由已观察握手历史推导，沿后按新 q 再查稳定组合值。reset 期 ready/block 只作记录，不构成接受。"
    comparison: "核对 q+1+Σai-d、第 5 位阈值、第一槽三类贡献、通道最低位和沿前 q；分别区分漏扣项、偏一、错通道位、pipe 误门控以及偷用同拍释放槽。"
    completion: "核对每个阈值两侧 block 与 ready，并验证后续实际接受身份；压力位本身不结清远端或信用账。"
  - id: TXREQ-CK-QUEUE
    requirement: TXREQ-R-QUEUE
    stimulus: "用可区分 UID 建立空、1、15、16 项、跨回绕累计超过 16 项和背压历史；空态首入队时下游保持 ready 以查无直通；非满非空安排一入一出并发；满态同拍出队与 pipe 尝试只有独立许可证明后才作产品场景，否则标边界探针。"
    observation: "沿前记录入口候选、MSHR 握手、out.valid/ready 和 26 个可见旧队首字段，沿后稳定检查下一有效队首；q 由事件历史推导，实际指针、count、RAM 写使能和存储不可直接观察。"
    comparison: "独立 FIFO 先比较旧头再应用当沿至多一次入队和一次交付；分别识别空态直通、满态同沿复用、并发丢项、回绕覆盖、停顿误推进、重复/丢失与乱序。"
    completion: "停止注入后以持续 ready 逐 UID 排空；N 个在途项只在 N 个握手沿交付，随后两个 ready 沿无有效展示或额外交付，并核对账目为空。"
  - id: TXREQ-CK-FIELDS
    requirement: TXREQ-R-FIELDS
    stimulus: "在协议允许的两源样本中差分 qos、order、snpAttr 和其他共享字段；给未选中入口填入不同值，逐位差分四个 memAttr、txnID、opcode、pCrdType、likelyshared、allowRetry、expCompAck；另构造正权重全 0/full/single-zero 对照覆盖 12 个固定零字段。"
    observation: "在沿前有效展示和握手沿分别保存全部 26 个 payload 字段，并保留写沿的选中源与未选中源输入；addr 在地址检查点按完整 48 位比较，invalid payload 不进入比较。"
    comparison: "从独立字段合同与入口事件计算完整字典，区分错选源、pipe 固定 qos/order/snpAttr 错误、MSHR 被固定、memAttr 交换、任一零字段非零、字段交换和 txnID/opcode 截位。"
    completion: "每个已接受 UID 在停顿与交付时比较完整可见字段且恰好交付一次；缺协议字段依据的范围只记候选一致性，不关闭 OPEN-OBSERVE/Oracle。"
  - id: TXREQ-CK-ADDRESS
    requirement: TXREQ-R-ADDRESS
    stimulus: "固定 sliceId 下覆盖输入 addr 的 bit 5、6、45 差分与 sliceId=0..3；另对 bit46/47 构造高两位探针。停顿中改变 slice 只作组合探针；达到地址域与配置生命周期必验所需的合成/源级依据属于独立合同。"
    observation: "写入沿保存完整 48 位输入 addr；有效沿前、同一 UID 的停顿/切片变化窗口以及最终握手分别采完整 48 位 out.addr、sliceId、valid/ready，并同时比较其他 25 个可见字段。"
    comparison: "独立地址映射从入口 addr 与当前 slice 计算 expected，逐位区分遗漏 [47:46]、错误移位、低 6 位损坏、slice 位置错误、错误锁存 slice 或未变化的无关字段。"
    completion: "真实握手确认完整地址；固定配置停顿保持稳定，实时变化结果只记为组合现象；未获独立地址/SAM 条款时保持 OPEN-SLICE/Oracle，不把 48 位等宽当正确证明。"
  - id: TXREQ-CK-RESET
    requirement: TXREQ-R-RESET
    stimulus: "用空、部分、满队列建立可区分旧 UID；使入口、状态槽和下游静默，在两时钟沿间异步断言 reset。释放后按获准静默窗口送新 UID；活跃 reset 带输入/时钟只作显式边界探针，不生成 RAM 写预期。"
    observation: "异步传播后且下一上升沿前采 out.valid 撤销与 reset 期组合 ready/block；释放后逐 UID 记录首笔新项、26 个有效字段、唯一交付与两个静默沿。顶层不可直接观察 RAM 写/读回执。"
    comparison: "独立复位合同和输入历史确定控制资格撤销与恢复终态；区分旧项重现、误消费、提前驱动、旧 RAM 值在 valid=1 时泄露，以及把 reset 期 ready 当接受。"
    completion: "排空新 UID 并核对本地账目；high/low 仿真收敛各自对输入历史检查，共同丢项仍须失败。活跃 reset 的 ready/block/RAM 写副作用保持 OPEN-RESET-01，不能仅由本地 valid 清零关闭。"
  - id: TXREQ-CK-OBSERVE
    requirement: TXREQ-R-OBSERVE
    stimulus: "待消费者合同确认后，驱动带非零 tgtID、srcID、size 的区分样本并在同一 UID 上追踪；同时构造仅内部 q/RAM 变化与外部可见字段相同的配对，检查当前环境是否只能依赖顶层观察。"
    observation: "逐项核对 OBS-01-TGTID、OBS-02-SRCID、OBS-03-SIZE 无顶层输出，OBS-04-COUNT/OBS-05-RAM 无直接回执，OBS-07-ADDR/OBS-08-SLICE 只可按端口映射观察，OBS-09-REMOTE 无响应/信用观察；12 个零字段仅确认输出值。"
    comparison: "在消费者合同或独立结构证明下判断每个缺项是无需传递、父级补写、合法裁剪还是候选缺陷；不得用常量、DUT 实际输出或本层内部状态填补 expected。"
    completion: "OBS-01 至 OBS-09 每项都有适用独立依据、观察或明确父级承接及影响；未关闭项保留 OPEN-OBSERVE-01/对应上层 OPEN。"
  - id: TXREQ-CK-PRODUCT
    requirement: TXREQ-R-PROTOCOL
    stimulus: "取得适用 CHI 与本地接口条款后，为每类 opcode 建立合法、边界和拒绝对照；未确认字段组合只作探针。"
    observation: "采完整请求字段、入口许可、接受、出口握手和必要父级身份；不把无响应通道的本层结果扩成端到端协议完成。"
    comparison: "逐 opcode 按独立协议表比较对齐、保留值、字段组合和握手；不以 RTL 可接受性推导合法域。"
    completion: "适用协议版本和每项必需字段都有判据；否则保持 OPEN-PROTOCOL-01。"
  - id: TXREQ-CK-SLICE
    requirement: TXREQ-R-SLICE
    stimulus: "固定 sliceId 下停顿后交付；另在有效停顿期间改变 sliceId 作实验，取得集成合同后再决定是否产品适用。"
    observation: "两次稳定窗口采同一 UID 的 addr 全 48 位、sliceId、valid/ready，并保留最终握手地址。"
    comparison: "按独立生命周期和下游稳定条款比较，区分位位置错误、时钟锁存和组合跟随。"
    completion: "提供配置单位、有效窗口、停顿稳定和地址映射后关闭变化合法性；否则保持 OPEN-SLICE-01。"
  - id: TXREQ-CK-ORACLE
    requirement: TXREQ-R-ORACLE
    stimulus: "为每项独立规则选可区分错误的合法配对样本，并用单字段或单顺序错误对照验证同一路径。"
    observation: "保存适用版本与条款、生产者接受历史、全通道快照、实际字段比较和完成账。"
    comparison: "expected 仅由独立规则与输入历史推导，比较器不读 DUT 输出或寄存器作为 expected。"
    completion: "每项关键期望绑定可复核来源、合法对照、错误对照和终态；资料缺失则保持 OPEN-ORACLE-01。"
  - id: TXREQ-CK-PIPE
    requirement: TXREQ-R-PIPE
    stimulus: "父级提供许可发射与保留规则后，建立预测阻断但物理非满、以及生产允许的相邻前态；物理满发射和同沿释放仅在许可已证后作产品场景。"
    observation: "保存父级提交身份、pipe.valid、沿前 q 历史、block 和后续出口 UID；顶层无 pipe.ready 或写回执。"
    comparison: "按独立 MainPipe 发射和预留合同与本地出口对账，区分误把 block 当 pipe 禁止和误把满态出队作为同沿复用。"
    completion: "每个许可发射解释为交付或合同允许终态；缺父级许可、拒写处置或观察则保持 OPEN-PIPE-01。"
  - id: TXREQ-CK-DELIVERY
    requirement: TXREQ-R-DELIVERY
    stimulus: "以许可历史建立两个可区分项，固定 sliceId，安排 ready 先高而空、valid 高时停顿一拍和连续多拍，再恢复连续握手。"
    observation: "每个沿前采 out.valid/out.ready 和有效时全部 payload，以 q 历史、原 UID、txnID 和完整字段定位旧队首。"
    comparison: "独立握手合同确定交付义务；对照 valid-only 误消费、ready-only 伪造响应和出队后误采下一队首。"
    completion: "每个已接受 UID 只在一次握手结清，最后排空并查无多余；本地持续服务窗口不代表系统进展。"
  - id: TXREQ-CK-CREDIT
    requirement: TXREQ-R-CREDIT
    stimulus: "待系统合同提供后，建立同一 opcode/信用类别下可区分身份的请求，其中一项本地握手后延迟响应。"
    observation: "采本地交付、父级消费者接收、远端响应归属、MSHR 回收和信用事件；后四项当前缺叶级观察。"
    comparison: "按独立合同逐 UID 对账先后关系与守恒，以延迟对照区分本地释放便返还信用的错误。"
    completion: "当前仅结清本地交付账；系统端须另提供响应、回收、信用终态和进展窗口，否则保持 OPEN-CREDIT-01。"
  - id: TXREQ-CK-RESET-CONTRACT
    requirement: TXREQ-R-RESET-CONTRACT
    stimulus: "集成负责人确认许可后，让一个 UID 已出站、另一个仅在本地等待，在定义时相复位并发新 UID；以未复位同历史对照。"
    observation: "记录同步释放窗口、旧 UID 本地握手资格、父级已出站终态以及重试和新 UID。"
    comparison: "按独立集成复位合同分别处理两类旧 UID，区分错误撤回已交付和未清本地待交付。"
    completion: "每个旧 UID 明确本地取消或系统终态，不留隐式重试；缺跨层观察与许可则保持 OPEN-RESET-01。"
  - id: TXREQ-CK-VERIFY
    requirement: TXREQ-R-VERIFY
    stimulus: "后续使用已登记 native DUT、测试入口、构建配方、实际种子和覆盖范围，按同一采样与比较路径实现合法和错误对照。"
    observation: "保存当前构建与运行回执、精确 nodeid、入口和出口快照、完成账以及原生/功能覆盖点。"
    comparison: "对账实际选择、源码与构建身份、每个场景的判定和实际检查，再核对覆盖目标；保留真实失败。"
    completion: "取得当前基线签名全量并复核缺口；无执行、无比较或无独立依据的范围分别保留，不能写成硬件通过。"
```
