
# queue 设计规格

本规格是 `l2/queue`（RTL top `Queue4_PrefetchTrain`）在本次香山公开主线基线下的验证范围与责任约定。当前处于功能规格分析阶段：已基于输入盘点、当前两份 RTL 与只读历史候选资料核对端口、组合/时序关系、候选行为、责任边界和未证明范围，并建立结构化行为族、要求与检查点；构建、测试实现、仿真与覆盖仍留待后续阶段。`previous_project` 仅作为只读的旧交付参考，旧运行结果、旧覆盖与旧收据不能作为当前基线的验证证据。

## 范围与来源

| 项目 | 本次已核对绑定 |
| --- | --- |
| 任务对象 | `dut:l2/queue`，本次工作区 DUT 名 `queue`，schema2 testbench `queue` |
| 当前 RTL top | `Queue4_PrefetchTrain`，无 Verilog 参数、运行时配置或参数覆盖 |
| 当前基线 | `public-9b0eeb0a5`，XiangShan commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，`DefaultConfig` |
| RTL 闭包 | `inputs/rtl/Queue4_PrefetchTrain.sv` 为顶层，`inputs/rtl/ram_4x95.sv` 为显式依赖；共 2 文件、239 物理行 |
| 当前 RTL 指纹 | `Queue4_PrefetchTrain.sv`: `49f0d3636f39c1417393e3c3e5ef94e0a3b0097ce72ba2ad5164b4851cfde1e6`；`ram_4x95.sv`: `d049fa0b97d04dc09634abd082c8b27846efd0b5969fdf837fa85ef717ba1a86` |
| 受管构建配方 | `ucagent-ut.yaml` 登记上述 `source_file` 和 `filelist`，`top: Queue4_PrefetchTrain`，`jobs: 2`，`timing: false`，`build_timeout: 14400`，无额外宏、include 目录或参数覆盖 |
| 工程入口 | `ut_project/workspace.json` 将 `queue` 一对一绑定到 testbench `queue`；`pytest.ini` 的 `testpaths = tests`，`toffee.toml` 的 `dut_package = "dut"` |
| 后续实现路径 | 根 `conftest.py`、`env/__init__.py`、`tests/` 与 `dut/queue/` 由后续阶段实现和受管构建；当前尚未建立原生包或验证环境 |
| 结果与问题 | 本轮运行写入 `ut_project/results/`；真实缺陷归 `ut_project/docs/bugs/open/` 或 `closed/` |

依据见 [baseline.json](../../../manifest/queue.json)、[COVERAGE-POLICY.json](../../../manifest/queue.json)、[ucagent-ut.yaml](../../../manifest/queue.json)、[输入盘点](../../../manifest/queue.json)、[工程映射](../../../workspace.json)、[顶层 RTL](../../../manifest/queue.json)和 [RAM RTL](../../../manifest/queue.json)。

### 与历史交付的真实对应

- `baseline.json` 指向旧任务 `task-000088` 和旧基线 `public-292ba8ef6 / DefaultConfig`。旧交付的 `design/queue.md`、`verification/queue.md`、`delivery-summary.json` 与 `workspace.json` 的 SHA-256 分别与 `baseline.json.prior_files` 一致，可作为历史内容身份核对。
- 旧交付摘要记录 `74 PASS`（`51` 个 functional、`23` 个 selftest），但其最终 verdict 为 `INCOMPLETE`；未确认要求、被排除场景和当前轮证据缺失均未关闭。该记录不构成当前 RTL 的功能、覆盖或硬件验收证据。
- 旧设计规格和当前源码都呈现同一结构清单：四槽 `4 x 95` 存储、两位读写指针、`maybe_full` 状态、异步复位、RAM 时钟沿写与组合读、五个出口字段和 11 个仅入口字段。这只证明历史文档描述与当前结构相符，不能证明两版 RTL 字节相同。
- 本工作区没有提供旧基线 RTL 原件或旧 RTL 指纹；因此不能登记“旧新 RTL 无差异”。后续必须从当前两文件重新受管构建，并按当前构建和本轮运行建立端口、节点、覆盖与回归证据。
- 旧规格中的行为分组、字段定义、边界样本和开放问题可复用为候选输入，但旧 PASS、旧覆盖和旧包均不得迁移为本轮通过收据。

历史参照见 [旧设计规格](../../../manifest/queue.json)、[旧验证规格](../../../manifest/queue.json)、[旧交付摘要](../../../manifest/queue.json)和 [旧工程映射](../../../manifest/queue.json)。

## 责任边界与观察面

| 层次 | 本层责任与当前可观察证据 | 上层承接或未确认范围 |
| --- | --- | --- |
| 叶级 `Queue4_PrefetchTrain` | 在普通时钟沿保存并通过公开出口呈现五字段记录，维护四槽顺序与有效状态；公开出口由 `io_deq_valid`、`io_deq_ready` 和五字段组成。顶层没有公开的入口 `ready`、接受脉冲、完成回调、错误或占用输出。 | 内部 `io_enq_ready` 只能从 RTL 识别；外部接受事件必须由输入历史和出口后果间接对账。接受反馈与拒绝后的生产者责任需独立合同确认。 |
| 存储闭包 `ram_4x95` | 固定四槽、每槽 95 位，端口地址为两位；写由时钟上升沿触发，读为组合读取。该结构决定回绕与字段拼接，但不应作为模型答案。 | RAM 不复位；复位期间是否允许写入、释放后保留内容和跨层物理存储义务待确认。 |
| 训练事务生产者与消费者 | 当前闭包提供入口提议接口和出口握手接口；消费由普通上升沿的 `io_deq_valid && io_deq_ready` 定义。 | 锁定基线中 `Prefetcher.vbop_train_buf`、`Prefetcher.pbop_train_buf` 的真实生产者、消费者、字段编码、满时许可、复位驱动与实例适用性未提供源码合同。 |
| 系统级结果 | 叶级行为只约束队列内部记录的有序保存与交付。 | 预取训练如何产生、字段如何影响训练选择、消费后的系统结果以及性能/延迟目标由父级和消费者承接，不属于当前叶级证明。 |

### 顶层端口清单

当前两份 RTL 的顶层导出共 26 个端口，其中 20 个输入、6 个输出。方向均相对于 DUT，位宽为当前闭包的物理宽度。“当前闭包中的作用”只描述真实连接；业务语义和生产合法域未独立确认时仍由 `Q-OPEN-*` 承接。

| 端口 | 方向 | 位宽 | 当前闭包中的作用 |
| --- | --- | ---: | --- |
| `clock` | 输入 | 1 | 普通事务的上升沿；逻辑状态推进与 RAM 写均使用该时钟 |
| `reset` | 输入 | 1 | 高有效；`posedge reset` 异步清逻辑状态，未连接 RAM 清零 |
| `io_enq_valid` | 输入 | 1 | 入口提议；仅与内部 `io_enq_ready` 共同形成 `do_enq` |
| `io_enq_bits_tag` | 输入 | 32（`[31:0]`） | 被接纳时写入 95 位存储字 `[94:63]` |
| `io_enq_bits_set` | 输入 | 10（`[9:0]`） | 被接纳时写入存储字 `[62:53]` |
| `io_enq_bits_needT` | 输入 | 1 | 被接纳时写入存储字 `[52]` |
| `io_enq_bits_source` | 输入 | 8（`[7:0]`） | 被接纳时写入存储字 `[51:44]` |
| `io_enq_bits_vaddr` | 输入 | 44（`[43:0]`） | 被接纳时写入存储字 `[43:0]` |
| `io_enq_bits_hit` | 输入 | 1 | 仅顶层声明；当前闭包无读者、无存储连接、无对应输出 |
| `io_enq_bits_prefetched` | 输入 | 1 | 仅顶层声明；当前闭包无读者、无存储连接、无对应输出 |
| `io_enq_bits_pfsource` | 输入 | 4（`[3:0]`） | 仅顶层声明；当前闭包无读者、无存储连接、无对应输出 |
| `io_enq_bits_reqsource` | 输入 | 5（`[4:0]`） | 仅顶层声明；当前闭包无读者、无存储连接、无对应输出 |
| `io_enq_bits_evict_tag` | 输入 | 32（`[31:0]`） | 仅顶层声明；当前闭包无读者、无存储连接、无对应输出 |
| `io_enq_bits_evict_set` | 输入 | 10（`[9:0]`） | 仅顶层声明；当前闭包无读者、无存储连接、无对应输出 |
| `io_enq_bits_cdp_vpn_train_valid` | 输入 | 1 | 仅顶层声明；当前闭包无读者、无存储连接、无对应输出 |
| `io_enq_bits_cdp_filter_train_hit` | 输入 | 1 | 仅顶层声明；当前闭包无读者、无存储连接、无对应输出 |
| `io_enq_bits_cdp_filter_train_evict` | 输入 | 1 | 仅顶层声明；当前闭包无读者、无存储连接、无对应输出 |
| `io_enq_bits_is_cdp_train` | 输入 | 1 | 仅顶层声明；当前闭包无读者、无存储连接、无对应输出 |
| `io_enq_bits_is_other_train` | 输入 | 1 | 仅顶层声明；当前闭包无读者、无存储连接、无对应输出 |
| `io_deq_ready` | 输入 | 1 | 出口消费者就绪；与逻辑非空共同形成 `do_deq` |
| `io_deq_valid` | 输出 | 1 | `~empty` 的组合结果；有效时出口五字段有意义 |
| `io_deq_bits_tag` | 输出 | 32（`[31:0]`） | 从队首存储字 `[94:63]` 组合读取 |
| `io_deq_bits_set` | 输出 | 10（`[9:0]`） | 从队首存储字 `[62:53]` 组合读取 |
| `io_deq_bits_needT` | 输出 | 1 | 从队首存储字 `[52]` 组合读取 |
| `io_deq_bits_source` | 输出 | 8（`[7:0]`） | 从队首存储字 `[51:44]` 组合读取 |
| `io_deq_bits_vaddr` | 输出 | 44（`[43:0]`） | 从队首存储字 `[43:0]` 组合读取 |

`io_enq_ready` 是顶层内部 wire，不是导出端口；顶层也没有公开的接受/拒绝脉冲、占用计数、完成回调、错误、flush、replay 或参数接口。11 个额外入口字段在当前顶层无逻辑引用，不进入 RAM 写数据，也没有对应输出；不能据端口存在推导其上层业务义务已经满足。无效出口时的五字段来自当前 RAM 地址，但其取值没有独立清零或保持合同。

### 真实组合、时序与存储关系

- **组合关系。** `ptr_match = (enq_ptr_value == deq_ptr_value)`；`empty = ptr_match & ~maybe_full`；内部 `io_enq_ready = ~(ptr_match & maybe_full)`；`do_enq = io_enq_ready & io_enq_valid`；`do_deq = io_deq_ready & ~empty`；`io_deq_valid = ~empty`。因此公开有效只由逻辑空态组合产生，满态由内部相等指针与 `maybe_full=1` 表示。
- **存储读写。** 顶层把五字段按 `{tag, set, needT, source, vaddr}` 拼为 95 位，以 `enq_ptr_value` 为写地址、`do_enq` 为写使能，在 `clock` 上升沿写 `ram_4x95`。RAM 读地址为 `deq_ptr_value`，`R0_data = Memory[R0_addr]` 是组合读；虽然 `R0_en` 固定为 1 且 `R0_clk` 接 `clock`，当前 RAM 实现不引用这两个读端口。
- **普通上升沿。** 非复位时，`do_enq` 为真则 `enq_ptr_value` 加一，`do_deq` 为真则 `deq_ptr_value` 加一；二者同时为真时两个指针都推进。`maybe_full` 仅在 `do_enq != do_deq` 时更新为 `do_enq`，二者相等时保持。入口接纳仅能由内部 `do_enq` 推导，外部须以输入历史、完整出口轨迹和有限排空间接对账。
- **异步复位。** `posedge reset` 优先把两个指针和 `maybe_full` 清为 0，组合空态随之为真并令 `io_deq_valid=0`。复位释放没有额外同步器；逻辑状态已为 0。RAM 没有复位分支。

| 沿前候选占用 `n` | 内部预测接纳 `do_enq` | 沿前 `io_deq_valid` | 沿前 `do_deq` | 沿后候选结果 |
| --- | --- | --- | --- | --- |
| 0 | `io_enq_valid` | 0 | 0 | 无提议保持空；有效提议写入本沿并推进写指针，沿后新首可见，无同沿旁路 |
| 1 至 3 | `io_enq_valid` | 1 | `io_deq_ready` | 可仅入、仅出或同沿入出；同沿入出交付旧首、新项入尾，沿后占用不变 |
| 4 | 0 | 1 | `io_deq_ready` | 满时提议被拒且不自动重放；若出口就绪则只消费旧首，沿后容量为 3，后续沿可接纳新项 |

### 复位与 RAM 物理边界

高有效 `reset` 在两沿间断言并稳定后，逻辑占用被异步清空，旧未消费项不再具有有效出口。复位持稳时两个指针保持 0、`maybe_full=0`，内部 `io_enq_ready` 因而为 1；`W0_en=do_enq` 没有显式复位门控，所以若 `io_enq_valid=1` 且此时出现 `clock` 上升沿，RAM 仍可能在地址 0 写入。该物理写入不会推进复位逻辑指针，释放后逻辑仍为空，后续首个新纪元写入会在地址 0 覆盖该槽，因此公开逻辑轨迹不能证明 RAM 被清零或未发生写入。复位与时钟重合、复位持稳写入、释放后物理保留及父级复位驱动均由 `Q-OPEN-RAM` 承接，常规逻辑样本只覆盖两沿间断言、持稳和释放后的公开行为。

### 观察精度三向对账

| 观察 ID | 语义与源码读写者 | 实际导出端口 | 消费者需要或未知 | 判断 | 关闭条件与承接 | 对结论的影响 |
| --- | --- | --- | --- | --- | --- | --- |
| `OBS-CONSUME` | `empty`、`io_deq_ready` 与 `do_deq` 定义消费；顶层更新读指针 | `io_deq_valid`、`io_deq_ready`、五字段 | 消费者握手与采样相位合同未提供 | 叶级候选可观察，独立合同 `open` | 提供消费者握手合同；接口/消费者负责人 | 可执行候选比较，但不能独立确认正确性 |
| `OBS-ENQ-ACCEPT` | 内部 `io_enq_ready` 与 `do_enq` 决定接纳；写指针与 RAM 写相关 | 无入口 ready、accept、reject、occupancy 或完成端口 | 生产者满时许可、保持、重试或丢弃未知 | 缺直接观察，归 `Q-OPEN-FLOW` | 提供两处生产者流控合同；设计/生产者负责人 | 满时拒绝只能经历史和后续出口间接核对 |
| `OBS-FIVE-FIELDS` | 顶层拼接五字段写 RAM，按相同边界切片输出 | 95 位完整导出为五个输出字段 | 业务编码、单位、精度与有效保护合同未知 | 位级传输可观察，业务语义 `open` | 提供两处生产/消费字段合同；设计/消费者负责人 | 可核对位保真，不能确认字段业务解释 |
| `OBS-EXTRA-FIELDS` | 11 个额外入口仅出现在端口声明，无读者、RAM 连接或出口 | 可驱动物理入口，无叶级后果 | 上层是否保存、传递或消费这些字段未知 | 叶级隔离可作端口压力；上层义务 `open`，归 `Q-OPEN-FIELDS` | 提供当前父级赋值与消费路径；设计/上层验证负责人 | 不改变叶级轨迹不证明上层不需要这些字段 |
| `OBS-INVALID-PAYLOAD` | 无效时五字段仍组合读 RAM 当前地址 | 端口仍暴露值，但有效为 0 | 是否要求清零、保持或特定值未知 | 无行为承诺，保持 `open` | 取得无效载荷合同后再定义观察；接口负责人 | 无效载荷不得按猜测设为失败或通过 |
| `OBS-RESET` | 异步复位清逻辑指针与 `maybe_full`；RAM 不接入复位 | 公开有效可观察逻辑取消；无占用或 RAM 物理状态导出 | 父级复位源、释放窗、重合沿和 RAM 物理义务未知 | 逻辑取消候选可观察；物理边界 `open`，归 `Q-OPEN-RAM` | 提供复位与物理存储合同；设计/接口负责人 | 公开逻辑无效不证明 RAM 已清除 |
| `OBS-PARENT` | 当前闭包只含 Queue 与 RAM；历史定位两个 Prefetcher 实例 | 叶级入口与出口可用，父级连线和系统结果不可见 | `vbop_train_buf`、`pbop_train_buf` 的生产、消费、ready/reset 驱动未知 | 上层责任 `open`，归 `Q-OPEN-PARENT` | 提供当前 commit 父级与相关依赖源码/合同；设计负责人 | 不能声明集成或系统级通过 |
| `OBS-ORACLE` | 当前输入没有独立接口/行为文档；RTL 为待测实现 | 端口形状和输入历史可观察 | 独立正确性判据缺失 | 所有行为保持 `inferred/open`，归 `Q-OPEN-ORACLE` | 提供启动时不可变、可引用的独立合同并重新盘点；资料负责人 | 测试通过不能升级为已确认硬件验收 |

## 依据等级与关键假设

当前 `document_mode` 为 `derive`，`input_inventory.json.documents` 为空。启动输入没有可引用的独立接口协议、微架构合同或行为 oracle；`baseline.json`、`COVERAGE-POLICY.json` 和用户任务说明只定义版本、范围与验收门槛，不定义队列逐拍语义。`previous_project` 是本轮生成过的旧交付参考，RTL 本身是待测实现，二者均不能充当独立正确性依据。

因此本规格中所有可执行叶级行为均为 `inferred`，关键系统边界为 `open`，没有 `confirmed` 行为要求。后续测试仍可针对候选行为开展真实 RTL 检查；其结果只能证明“实现与候选模型一致/不一致”，不能单独关闭独立 oracle 缺口。

| 依据 | 适用范围 | 未证明内容 |
| --- | --- | --- |
| 当前 RTL 静态观察与旧规格对照 | 推导空、满、同沿入出、背压、回绕和异步复位候选行为 | 不能自证候选规则正确，也不能证明系统合法性 |
| `previous_project` | 复用候选分组、字段列表、检查点思路和历史问题 | 旧运行、旧收据、旧覆盖与旧结论均不作本轮证据 |
| 启动输入中的独立行为文件 | 当前为空 | 需要接口/设计负责人提供不可变、可审阅的独立合同后重新盘点并逐项确认 |

## 行为族与责任矩阵

| 行为族 | 候选语义 | 本层责任、源与边界 | 状态 |
| --- | --- | --- | --- |
| `G-SAMPLE` | 正常沿按沿前稳定有效与就绪记录一次消费；已接受项最早在提交沿之后可见 | 叶级事件语义；顶层无公开入口接受信号 | inferred |
| `G-FIELDS` | 五字段共 95 位逐位保真且到达队首与握手时保持不变 | 叶级可观察输出；字段业务解释由上下游确认 | inferred |
| `G-FIELDS-ISOLATION` | 11 个仅入口字段不改变叶级公开有效轨迹 | 叶级端口压力对照；上层消费义务不在闭包内 | inferred/open |
| `G-EMPTY` | 逻辑空时出口无效；就绪不会产生消费；提交后首项从下一沿起可消费 | 叶级空边界与无空旁路候选 | inferred |
| `G-FULL` | 沿前已有四项时拒绝新提议，即使同沿出口就绪；旧首消费后可于后续沿复用 | 叶级容量与优先级；拒绝后的生产者行为在域外 | inferred/open |
| `G-MIDDLE` | 占用 1–3 时同沿入出消费旧首并追加新尾，先交付剩余旧项 | 叶级保持顺序和计数 | inferred |
| `G-STALL` | 出口未就绪时保持当前有效队首，恢复后先交付该项 | 叶级保持；系统等待上限由消费者定义 | inferred |
| `G-FIFO` | 同纪元按接受顺序唯一交付，跨四槽回绕不丢失、不重复、可排空 | 叶级顺序与完成义务 | inferred |
| `G-RESET` | 高有效复位异步清空逻辑状态并立即令出口无效；旧纪元项取消；复位持稳期间提议不得泄漏到新纪元 | 叶级逻辑取消；物理 RAM、重合沿和释放窗口未确认 | inferred/open |
| `G-RESPONSIBILITY` | 两处父级实例定义事务生产、字段消费、就绪与复位交接 | 父级和接口负责人；当前闭包只能提供叶级交接证据 | open |

从端口和内部状态反向检查：顶层没有独立响应、错误、flush、replay 或 occupancy 接口，相关结果不能伪造为可观察端口。逻辑接收由输入历史和出口轨迹间接推断；无效时的五字段没有行为承诺。RAM 物理副作用不因外部逻辑清空而自动纳入叶级正确性。空、满、竞争、等待、回绕、异步复位和父级交接均已归入行为族，无“其他”兜底。

## 结构化设计合同

```yaml
kind: design
dut: queue
behavior_groups:
  - id: G-SAMPLE
    behavior: "候选普通沿采样语义以沿前有效的 io_deq_valid 与 io_deq_ready 决定一次出口消费，入口有效记录为提议。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L80-L140"
    responsibility: "叶级公开事件记账；系统握手合同与入口接受反馈待独立确认。"
    requirements: [Q-SAMPLE]
  - id: G-FIELDS
    behavior: "五字段共 95 位按原始位向量保存、呈现并隔离 11 个额外入口字段对公开轨迹的影响。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L49-L145"
    responsibility: "叶级位保真与端口对照；字段业务编码与上层消费待确认。"
    requirements: [Q-FIELDS, Q-FIELDS-ISOLATION, Q-OPEN-DOMAIN, Q-OPEN-FIELDS]
  - id: G-EMPTY
    behavior: "候选空队列无同沿旁路，首项提交后于下一观察相位可见并可最早在下一个普通上升沿消费。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L80-L140"
    responsibility: "叶级空边界与首项可见时序。"
    requirements: [Q-EMPTY]
  - id: G-FULL
    behavior: "四槽已满时依据沿前状态拒绝提议，同拍出口就绪只消费旧首，下一次普通沿才可接纳新项。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L75-L140"
    responsibility: "叶级容量和同沿优先级；拒绝后重试或丢弃由生产者承接。"
    requirements: [Q-FULL, Q-OPEN-DOMAIN, Q-OPEN-FLOW]
  - id: G-MIDDLE
    behavior: "占用 1 至 3 时同拍入出消费旧首、追加新尾并维持其余旧项顺序。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L82-L145"
    responsibility: "叶级竞争行为与后续公开顺序。"
    requirements: [Q-MIDDLE]
  - id: G-STALL
    behavior: "出口未就绪期间队首有效与五字段保持不变，恢复就绪后的首次握手交付该队首。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L84-L145"
    responsibility: "叶级保持与恢复；系统等待界限由消费者承接。"
    requirements: [Q-STALL]
  - id: G-FIFO
    behavior: "同一复位纪元内的记录按候选接受顺序唯一交付，并跨四槽回绕完整排空。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L77-L145"
    responsibility: "叶级顺序、唯一性与有界停送排空；不包含系统级最终就绪保证。"
    requirements: [Q-FIFO]
  - id: G-RESET
    behavior: "高有效复位异步清空逻辑占用并取消旧纪元项，复位期提议不成为释放后的旧账。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L85-L140"
    responsibility: "叶级逻辑取消；复位源、物理 RAM 与父级释放窗由上层合同承接。"
    requirements: [Q-RESET, Q-OPEN-RAM]
  - id: G-RESPONSIBILITY
    behavior: "两处 Prefetcher 队列实例的事务生产、字段消费、就绪、复位及系统结果由上层交接定义。"
    source: "pending-parent-contract"
    responsibility: "当前闭包不能证明父级连接、合法编码、满时生产策略或系统结果，也缺少独立行为 oracle。"
    requirements: [Q-OPEN-ORACLE, Q-OPEN-PARENT, Q-OPEN-FIELDS, Q-OPEN-FLOW]
requirements:
  - id: Q-SAMPLE
    statement: "普通上升沿的出口事件由沿前稳定的 io_deq_valid 与 io_deq_ready 共同决定；有效且就绪时发生一次消费，沿后新队首最早在下一上升沿消费。"
    precondition: "复位已释放并完成稳定；控制输入为已知二值，输入提议与出口就绪在采样窗口内稳定。"
    observation: "记录沿前 reset、io_enq_valid、io_deq_ready、io_deq_valid 和五字段，以及沿后稳定有效与载荷；不读取 DUT 内部状态作为模型答案。"
    timing: "在普通上升沿记录实际消费；复位断言与释放另用独立相位观察。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L80-L140"
    basis: inferred
    next_action: "取得独立握手与采样相位合同后确认；在此之前按候选模型真实执行并保留 inferred 状态。"
  - id: Q-FIELDS
    statement: "候选接受项到达有效队首时，tag[31:0]、set[9:0]、needT、source[7:0] 和 vaddr[43:0] 逐位等于提交值，并在有效等待和握手快照中保持。"
    precondition: "历史由候选接纳规则建立；五字段为完整位宽二值供体，正常采样期间稳定。"
    observation: "逐位比较公开入口与有效队首的五字段，并在实际出口握手保存同一快照。"
    timing: "在候选接受的沿绑定输入位向量；无效出口载荷不比较；握手只结清一次。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L49-L145"
    basis: inferred
    next_action: "由字段生产者与消费者提供位宽、编码、单位和精度合同；本轮先做逐位候选对照。"
  - id: Q-FIELDS-ISOLATION
    statement: "在保持 clock、reset、io_enq_valid、io_deq_ready 和五字段历史相同且孤立变化一个时，11 个额外入口字段不改变叶级有效、五字段队首或消费轨迹。"
    precondition: "构造可区分的相同前缀历史，逐次只改变一个额外入口字段；这些值按端口压力处理，不声称为真实生产编码。"
    observation: "成对比较相同相位下的 io_deq_valid、五字段、实际握手序列和最终排空结果。"
    timing: "配对轨迹从相同复位纪元开始，在相同沿编号变化目标字段，直到双方排空。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L49-L145"
    basis: inferred
    next_action: "取得两处父级对这些字段的实际赋值和消费合同，确认叶级隔离对照不替代上层功能证明。"
  - id: Q-EMPTY
    statement: "候选空态下 io_deq_valid 为低且即使 io_deq_ready 为高也没有消费；正常提交的首项不在同一沿旁路消费，而是在沿后可见并于最早下一普通上升沿交付。"
    precondition: "从稳定释放后的空态或已排空空态开始，不施加复位重合沿。"
    observation: "检查空闲沿、首项提交沿及下一就绪沿的沿前有效、握手和沿后稳定队首，排空后观察额外空沿。"
    timing: "首项在提交沿后可见，最早于下一上升沿被消费。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L80-L140"
    basis: inferred
    next_action: "取得独立空边界与无旁路时序条款后确认。"
  - id: Q-FULL
    statement: "候选四槽满态下入口提议不被接纳；若同一沿出口就绪，仍只消费旧首且不接纳新项；该沿之后容量释放，后续普通沿才可接纳新项。"
    precondition: "以四项可区分记录建立满态；满时提议属于明确标注的叶级端口压力。"
    observation: "核对满时未就绪、满时同拍就绪和后续新提议沿的出口握手、沿后队首及完整排空序列，并确认被拒提议身份不出现。"
    timing: "容量判断使用沿前状态；同沿只改变出队一侧，接纳延后至后续沿。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L75-L140"
    basis: inferred
    next_action: "取得独立满边界、同沿优先级和生产者拒绝处置合同后确认。"
  - id: Q-MIDDLE
    statement: "候选占用为 1、2 或 3 且出口就绪时，同沿提议与消费可以同时发生；本沿交付旧首，新项进入队尾，沿后占用不变且顺序符合输入历史。"
    precondition: "从已知 1 至 3 项历史开始，五字段可区分，控制稳定。"
    observation: "沿前核对旧首与握手，沿后核对新队首和占用间接结果，随后停送排空并逐项对账。"
    timing: "消费与入尾在同一上升沿完成；新项不越过本沿沿前队首。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L82-L145"
    basis: inferred
    next_action: "取得独立同沿入出与队首可见性合同后确认。"
  - id: Q-STALL
    statement: "候选非空队列在 io_deq_ready 为低时保持 io_deq_valid 与完整队首不变且不消费，恢复就绪后首次握手交付该队首。"
    precondition: "正常非空历史、无复位；等待期间可以无提议或在未满时追加尾项。"
    observation: "跨一个或多个等待沿持续比较有效、五字段与无握手，恢复后比较首次及后续交付。"
    timing: "等待时长不设固定上限；只要求在场景受控的有限等待后正确恢复。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L84-L145"
    basis: inferred
    next_action: "由消费者确认保持义务、采样窗与系统级等待条件；本轮执行有限受控等待。"
  - id: Q-FIFO
    statement: "候选同一无复位纪元内的公开消费序列等于已接受输入序列的有序前缀；停止提议并持续就绪后，所有已接受项各交付一次，跨四位回绕后队列回到空。"
    precondition: "从已知复位后历史构造可区分记录，停送排空时 io_enq_valid 为低且 io_deq_ready 为高。"
    observation: "只以真实握手累计交付，逐项比较身份与五字段，并在存活数之下的有限排空窗后检查无额外有效或握手。"
    timing: "每拍先以沿前旧首确定本沿消费，再更新候选历史；新项最早下一沿可见。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L77-L145"
    basis: inferred
    next_action: "取得独立 FIFO 顺序、唯一性、完成条件和复位纪元合同后确认。"
  - id: Q-RESET
    statement: "高有效 reset 在两次上升沿之间断言后立即清空候选逻辑状态并令 io_deq_valid 为低，取消未消费旧项；复位持稳期间的入口提议不进入释放后的新纪元；释放后静默不产生旧项。"
    precondition: "从空、部分或满的已知历史进入复位，断言和释放与普通上升沿错开；复位持稳提议单独作为端口压力。"
    observation: "在断言稳定点、复位持稳沿、释放稳定点和释放后空闲/新项沿核对出口有效、握手和五字段；不观察 RAM 数据作为逻辑答案。"
    timing: "逻辑取消在 reset 置高后、下一时钟沿前可见；释放后的首项遵循 Q-EMPTY。"
    source: "inputs/rtl/Queue4_PrefetchTrain.sv#L85-L140"
    basis: inferred
    next_action: "取得独立复位取消、释放窗和重启用合同后确认；物理 RAM 义务见 Q-OPEN-RAM。"
  - id: Q-OPEN-ORACLE
    statement: "当前启动输入缺少独立接口与逐拍行为合同，所有 inferred 要求尚不能作为已确认的硬件验收 oracle。"
    precondition: "本轮按用户要求执行完整硬件复验，而非仅交付未完成报告。"
    observation: "检查启动时提供的不可变资料与当前盘点；仅有 RTL、旧交付和本轮自写工件。"
    timing: "在硬件通过结论前逐项确认；不能由测试通过反推要求正确。"
    source: "pending-independent-contract"
    basis: open
    next_action: "由设计、接口或验证负责人提供当前基线可引用的不可变独立合同，并明确采样、满时许可、字段语义和复位义务；接入后重新盘点并升级受影响依据。"
  - id: Q-OPEN-DOMAIN
    statement: "系统合法的训练位型、字段组合、满时提议、复位持稳提议及跨沿保持规则尚未独立定义。"
    precondition: "当前只能确认端口位宽和二值控制；真实的 Prefetcher producer 编码未随输入提供。"
    observation: "后续将端口压力与本轮叶级功能样本分开标记，不把合成位型声称为生产可达。"
    timing: "合法稳定性、许可和重试时序需由生产者合同给出。"
    source: "pending-producer-contract"
    basis: open
    next_action: "提供当前 commit 下两处 Prefetcher 实例的生产者赋值、许可、字段合法编码与跨沿约束；受影响压力样本保留复核状态。"
  - id: Q-OPEN-FIELDS
    statement: "五个可观察字段的业务编码、单位、精度和有效保护，以及 11 个仅入口字段在上层是否应保存、传递或消费，尚无独立合同。"
    precondition: "分别按 vbop_train_buf 与 pbop_train_buf 的生产类型、赋值、连接和消费者路径核对。"
    observation: "五字段可在出口逐位观察；11 个额外字段只能在入口驱动并对叶级公开轨迹做成对对照，无对应出口。上层业务消费需父级或独立合同观察。"
    timing: "字段的生产相位、稳定窗、有效限定以及上层读取时刻均由上下游合同定义。"
    source: "pending-field-contract"
    basis: open
    next_action: "提供当前 commit 两处 Prefetcher 实例的字段赋值、消费者路径、所需精度、裁剪依据和独立字段合同；接入后逐字段重审并关闭。"
  - id: Q-OPEN-FLOW
    statement: "顶层未导出 io_enq_ready、接受/拒绝脉冲或占用；父级生产者对满时提议的许可、保持、重试或丢弃，以及满且同拍出口就绪时的系统策略尚未确认。"
    precondition: "沿两处真实实例的生产路径分别核对满、满且同拍出队及后续再提议历史。"
    observation: "叶级只能直接观察 io_enq_valid 提议与出口握手；接纳和拒绝必须由沿前历史、后续排空序列间接对账。"
    timing: "跨沿提议保持、再提议、容量反馈和槽位复用时序需生产者合同定义。"
    source: "pending-producer-flow-contract"
    basis: open
    next_action: "提供当前父级源码和生产者流控合同，定位生产者是否用内部/父级可见 ready 抑制提议，以及被拒提议由谁保持、重试或丢弃。"
  - id: Q-OPEN-PARENT
    statement: "Prefetcher.vbop_train_buf 与 Prefetcher.pbop_train_buf 的具体生产者、消费者、io_deq_ready 驱动、reset 驱动和实例适用性尚未确认。"
    precondition: "当前输入只包含 Queue 与 RAM 的 RTL 闭包，没有父级和锁定依赖源码。"
    observation: "叶级端口可观察队列交接，但无法观察字段生产者、上层消费结果或系统级完成。"
    timing: "父级组合/寄存关系、复位同步及系统完成等待需当前源码合同。"
    source: "pending-parent-contract"
    basis: open
    next_action: "由设计负责人提供锁定基线的两实例连线、上下游语义和复位/就绪驱动，并明确叶级测试结论适用的边界。"
  - id: Q-OPEN-RAM
    statement: "RAM 不复位；复位期间时钟沿是否允许写入、复位与时钟重合时的副作用以及释放后物理槽保留/清除义务尚无公开合同。"
    precondition: "RAM 写使能与入口提议及逻辑 ready 相关，但公开功能判据只观察逻辑有效和五字段输出。"
    observation: "外部逻辑轨迹可在叶级比较；RAM 单元内容只有在独立物理存储义务成立后才作为要求。"
    timing: "复位持稳、复位与时钟重合、首次新写作覆盖旧槽的时间关系待确认。"
    source: "pending-ram-contract"
    basis: open
    next_action: "请设计负责人确认物理 RAM 是否有复位、写入或保留义务；若无，明确其由逻辑空态和有效保护遮蔽，不将内部残留误判为公开功能失败。"
checkpoints:
  - id: C-SAMPLE
    requirement: Q-SAMPLE
    stimulus: "建立空、非空未就绪和非空就绪三种状态，在稳定沿前窗口驱动合法控制与载荷。"
    observation: "分别记录沿前完整快照、实际握手和沿后稳定队首，并标识复位相位。"
    comparison: "与独立于 DUT 输出的输入历史模型比较有效和边沿消费；无效载荷不比较，沿后新首不提前计入本沿。"
    completion: "三种状态均实际比较后，确认每个已接受候选至多结清一次、无额外握手，并记录仍缺独立 oracle 的未决状态。"
    prohibited_side_effects: "不得以 DUT 内部指针、RAM 或 ready 作为期望；不得在无效或未就绪相位记消费；不得把新提议提前到同一沿旁路消费。"
  - id: C-FIELDS
    requirement: Q-FIELDS
    stimulus: "提交零、字段低位、字段最高位和多字段混合的可区分五字段记录。"
    observation: "在有效队首等待和实际握手快照读取全部 95 个输出位。"
    comparison: "与输入侧保存的无符号位向量逐字段逐位比较；不得裁剪 tag、set、source 或 vaddr。"
    completion: "每个代表性记录至少在一个有效队首快照和被接受后的握手快照完成全宽比较，随后排空并无重复。"
    prohibited_side_effects: "不得静默截位、补零或按业务编码重排字段；无效载荷不作为比较对象，叶级位保真不冒充上层字段语义证明。"
  - id: C-ISOLATION
    requirement: Q-FIELDS-ISOLATION
    stimulus: "对 11 个额外入口字段逐项做单变量成对轨迹，保持控制、五字段和时序一致。"
    observation: "按相同沿编号比较两段公开有效、五字段、握手和最终空态。"
    comparison: "两段叶级轨迹应一致；该对照只支持当前闭包的字段隔离，不证明上层不需要这些字段。"
    completion: "11 个额外字段均完成成对比较且两段均按同一输入历史排空，最终有效、握手和未结清项一致。"
    prohibited_side_effects: "不得因额外字段改变候选接受规则或五字段队首；不得把端口无读者写成上层已确认可裁剪。"
  - id: C-EMPTY
    requirement: Q-EMPTY
    stimulus: "从复位释放或排空空态执行空闲就绪沿、首项提交沿和下一就绪沿。"
    observation: "沿前与沿后有效、实际握手、首项五字段和回空结果。"
    comparison: "提交沿不消费，首项沿后可见且仅下一上升沿交付一次，额外就绪沿保持空且无握手。"
    completion: "空闲沿、提交沿、首次就绪交付沿和额外空沿均可定位并完成比较；首项结清后无残留、无额外输出。"
    prohibited_side_effects: "不得出现空态有效、同沿旁路、重复交付或空态握手；不得用内部状态替代公开时序判断。"
  - id: C-FULL
    requirement: Q-FULL
    stimulus: "建立四项后分别驱动满且未就绪提议、满且同拍就绪的新提议以及释放后的新提议。"
    observation: "记录每次提议、旧首握手、沿后队首、最终排空序列及被拒提议身份缺席。"
    comparison: "与容量四的输入历史模型比较；满沿只交付旧首，不接纳该沿新项，后续新项按顺序结清。"
    completion: "四个旧项、满时被拒项与后续可接纳项均按沿定位；停送就绪后只结清四个旧项及后续真正接纳项，并在额外就绪沿确认空。"
    prohibited_side_effects: "不得先释放容量再接纳同沿满态新项，不得重放被拒项或吞掉旧首，不得依据被拒提议的字面编号或合成载荷伪造接受证据。"
  - id: C-MIDDLE
    requirement: Q-MIDDLE
    stimulus: "在占用 1、2、3 时分别仅提议、仅消费和同沿入出，并填入互异记录。"
    observation: "沿前旧首握手、沿后新队首以及停送后的完整排空序列。"
    comparison: "同沿入出保持占用且先交付旧首，余旧项在新尾前，所有记录唯一结清。"
    completion: "占用 1、2、3 与三种操作方向的组合均完成比较；每次停送后所有实际接纳项各交付一次并观察空沿。"
    prohibited_side_effects: "不得在同沿入出时丢失旧首、把新尾提前或改变未消费旧项顺序；不得由内部占用状态伪造公开结果。"
  - id: C-STALL
    requirement: Q-STALL
    stimulus: "在非空态让 io_deq_ready 保持低一个或多个沿，并可选择无追加或追加至满，随后恢复就绪。"
    observation: "每个等待相位和恢复沿的有效、五字段与握手。"
    comparison: "等待期间队首不变且无消费，恢复后先交付该队首并按顺序排空。"
    completion: "覆盖短/长等待与无追加/追加至满的交叉，等待结束后逐项交付全部已接受记录并在额外就绪沿确认空。"
    prohibited_side_effects: "等待期间不得消费、改变有效队首或丢失旧项；追加尾项不得改变等待中的队首，恢复后不得跳过旧首；不得声称未确认的系统级等待上限。"
  - id: C-FIFO
    requirement: Q-FIFO
    stimulus: "从已知空态构造至少两轮四槽回绕的可区分记录，随后停送并持续就绪。"
    observation: "记录全部真实握手、每个被交付标记、延迟及排空后的额外就绪沿。"
    comparison: "与输入 FIFO 历史逐身份逐字段比较，确认无丢失、重复、越序和额外项。"
    completion: "至少八条跨两轮槽复用的记录全部按序结清，并关闭停送后的额外就绪空沿；无未偿还条目。"
    prohibited_side_effects: "不得以槽位序号、RTL 内部指针或输出值排序替代输入历史身份；不得容忍丢项、重复、越序、提前或额外交付。"
  - id: C-RESET
    requirement: Q-RESET
    stimulus: "分别从空、部分和满态在两沿间断言 reset；覆盖静默持稳与持稳期间提议，再释放并提交新项。"
    observation: "断言稳定点、持稳沿、释放点和释放后新项的出口与握手。"
    comparison: "旧项被取消且不复现，持稳提议不泄漏，释放后静默无额外消费，新项唯一结清；内部 RAM 内容不代替公开判据。"
    completion: "三种起始占用、静默与持稳提议分支、释放后空闲及新项提交均完成公开比较；旧纪元全部标为取消，新项只结清一次。"
    prohibited_side_effects: "不得延迟取消、复活旧项、泄漏复位期提议或把 RAM 清零当成逻辑判据；不得将复位与时钟重合行为归入已确认样本。"
  - id: C-ORACLE
    requirement: Q-OPEN-ORACLE
    stimulus: "先审阅启动时提供的独立来源清单，再设计最终硬件签核判据。"
    observation: "核对来源是当前基线可定位、不可变且独立于待测 RTL 与旧验证规格的合同。"
    comparison: "每条 inferred/open 要求取得适用确认或继续保留未完成；测试通过不能替代来源确认。"
    completion: "取得独立合同并逐条标明适用条款后关闭该未决项；在此之前保留 inferred/open 和阻塞结论，不进入硬件通过状态。"
    prohibited_side_effects: "不得把 RTL、端口形状、旧规格、旧收据或本轮自写文档升级为 confirmed；不得用测试 PASS 自证 oracle。"
  - id: C-DOMAIN
    requirement: Q-OPEN-DOMAIN
    stimulus: "在当前 parent/producer 合同中定位字段赋值、许可、互斥、重试及复位期输入。"
    observation: "把生产可达样本与端口压力和非法/未知域分开标注。"
    comparison: "只有有合同依据的输入才进入生产合法域；其余保留压力边界或 out-of-domain。"
    completion: "对每类输入给出合同条款或明确保持 open；所有计划样本标注生产可达、端口压力、非法或未知并完成一致性核对。"
    prohibited_side_effects: "不得把合成位型声称为生产合法，不得按 RTL 分支反推合法域，不得静默丢弃未知输入类别。"
  - id: C-FIELD-CONTRACT
    requirement: Q-OPEN-FIELDS
    stimulus: "由两处父级实例的生产者和消费者提供当前字段类型、连接、赋值与独立业务合同。"
    observation: "逐字段追查生产位宽、截取或拼接、叶级导出、父级消费位置及有效保护。"
    comparison: "对账编码、单位、精度、保留/裁剪依据和 11 个额外字段的上层去向；未取得独立合同前保持 OPEN，不以叶级隔离代替上层证明。"
    completion: "五个可观察字段及 11 个额外字段在两处实例均有独立来源、生产/消费链和精度处置；无法取得时逐字段保留 open 与关闭方。"
    prohibited_side_effects: "不得以端口形状或当前 RTL 无读者关闭裁剪问题；不得把叶级位保真、隔离对照或旧交付扩写成上层语义证明。"
  - id: C-FLOW-CONTRACT
    requirement: Q-OPEN-FLOW
    stimulus: "由当前父级建立满、满且同拍释放、后续再提议和持续提议的真实生产路径，并取得独立流控合同。"
    observation: "定位生产者许可、容量反馈、抑制或重试、丢弃及出口就绪驱动；叶级只记录提议和实际握手。"
    comparison: "逐提议核对允许、保持、重试、丢弃与承接方；缺少独立规则或公开入口反馈时只能保留 OPEN。"
    completion: "满、满且同拍出队及后续重试均取得 producer/consumer 合法性和承接依据；否则保留 open，不给流控行为 PASS。"
    prohibited_side_effects: "不得凭内部 io_enq_ready 或预期满态规则虚构生产者会重试/保持；不得把被拒提议的端口压力当作系统合法流控。"
  - id: C-PARENT
    requirement: Q-OPEN-PARENT
    stimulus: "按当前 commit 分别审查 vbop_train_buf 与 pbop_train_buf 的写入口、读出口、io_deq_ready 和 reset。"
    observation: "记录生产者、消费者、组合/寄存阶段以及系统结果承担者。"
    comparison: "确认叶级五字段顺序与握手足以支持父级合同，或明确需要上层验证的义务。"
    completion: "两处实例各自确认生产、消费、就绪、复位和系统结果承接；资料缺失则保持 open，并记录对最终结论的影响。"
    prohibited_side_effects: "不得用单个实例或叶级证据推断另一实例与系统级结果；不得因当前闭包缺父级源码而宣称不适用。"
  - id: C-RAM
    requirement: Q-OPEN-RAM
    stimulus: "依据独立合同判定是否需要观察 RAM 复位、写入或保留行为，并构造对应复位/时钟边界。"
    observation: "若合同存在，观察相应内部状态或建立合法外部后果；若不存在，只保留逻辑公开观察。"
    comparison: "不得用内部 RAM 实现自证功能，也不得把无合同支撑的物理残留自动升级为必需失败。"
    completion: "取得物理 RAM 复位、写入与保留义务的独立结论；确认无义务时记录公开逻辑如何遮蔽残留，否则补合法边界检查并保留未闭合项。"
    prohibited_side_effects: "不得读取 Memory 作为正确性 oracle，不得将公开逻辑清空冒充物理清除，也不得因无独立依据而自行豁免潜在必验义务。"
```

## 功能规格复核

### 核对范围与依据

本次对 `ut_project/results/input_inventory.json`、两份当前 RTL、只读 `previous_project` 候选资料和本设计规格做双向复核。`input_inventory.json` 记录 `document_mode: derive` 且 `documents: {}`，所以没有可供逐物理行分类的原始需求文档；按 `guide_doc/ut_stages.md`，本任务不生成 `queue-line-map.md`，也不把旧交付的逐行映射迁移或伪装成本次原始依据。当前可独立确认的仅是输入盘点、RTL 指纹、基线绑定与验收门槛；功能行为仍全部为 `inferred` 或 `open`。

核对覆盖 10 个行为族、15 条 requirements（9 条 `inferred`、6 条 `open`）和 15 个 checkpoints，双向对应如下。

| Requirement | 归属行为族 | 检查点 | 当前依据等级 |
| --- | --- | --- | --- |
| `Q-SAMPLE` | `G-SAMPLE` | `C-SAMPLE` | `inferred` |
| `Q-FIELDS` | `G-FIELDS` | `C-FIELDS` | `inferred` |
| `Q-FIELDS-ISOLATION` | `G-FIELDS` | `C-ISOLATION` | `inferred` |
| `Q-EMPTY` | `G-EMPTY` | `C-EMPTY` | `inferred` |
| `Q-FULL` | `G-FULL` | `C-FULL` | `inferred` |
| `Q-MIDDLE` | `G-MIDDLE` | `C-MIDDLE` | `inferred` |
| `Q-STALL` | `G-STALL` | `C-STALL` | `inferred` |
| `Q-FIFO` | `G-FIFO` | `C-FIFO` | `inferred` |
| `Q-RESET` | `G-RESET` | `C-RESET` | `inferred` |
| `Q-OPEN-ORACLE` | `G-RESPONSIBILITY` | `C-ORACLE` | `open` |
| `Q-OPEN-DOMAIN` | `G-FIELDS`、`G-FULL` | `C-DOMAIN` | `open` |
| `Q-OPEN-FIELDS` | `G-FIELDS`、`G-RESPONSIBILITY` | `C-FIELD-CONTRACT` | `open` |
| `Q-OPEN-FLOW` | `G-FULL`、`G-RESPONSIBILITY` | `C-FLOW-CONTRACT` | `open` |
| `Q-OPEN-PARENT` | `G-RESPONSIBILITY` | `C-PARENT` | `open` |
| `Q-OPEN-RAM` | `G-RESET` | `C-RAM` | `open` |

逐项核对结果：每个行为族至少关联一条 requirement；每条 requirement 至少有一个唯一检查点；每个检查点反向只关联一条已声明 requirement。所有 `inferred` 条目均写明候选前提、可观察输出、上升沿/复位时序、RTL 范围和取得独立来源后的确认动作；所有 `open` 条目均写明缺失合同、观察限制、关闭条件与承接方。端口反向检查仍保留 `io_enq_ready` 无公开出口、11 个额外入口字段无叶级消费者、无效出口载荷无行为承诺、RAM 不复位与父级接线不可观察等未证明项。

### 复核修正

- 将 `Q-OPEN-ORACLE` 从 `G-SAMPLE` 调整到 `G-RESPONSIBILITY`，避免把“缺少独立行为 oracle”误归为普通沿采样行为；`G-RESPONSIBILITY` 同步说明独立来源缺口。
- 扩充 inferred 要求的 RTL 范围到相关状态、RAM 读写和公开出口切片，避免仅引用端口声明就让字段保真、顺序、同沿竞争或复位即时无效缺少实现侧定位；这些定位只说明候选推导位置，不升级为独立正确性依据。
- 将满态观察中的“被拒标记”更正为“被拒提议身份”，因为顶层不存在拒绝/错误标记端口；禁止以合成载荷字面值代替输入历史判断。
- 在 15 个 checkpoints 中补齐 `completion` 与 `prohibited_side_effects`，明确完成边界、禁止副作用和未确认合同不得被测试 PASS 覆盖。

### 改正后的残余

- `Q-OPEN-ORACLE` 未关闭：没有启动时提供且未变化的独立接口/行为合同，所有叶级检查仍只是候选行为实现对照，不能形成严格硬件通过结论。
- `Q-OPEN-DOMAIN`、`Q-OPEN-FLOW`、`Q-OPEN-FIELDS`、`Q-OPEN-PARENT` 未关闭：缺少当前 commit 下两处 Prefetcher 实例、producer/consumer 字段语义与满时流控合同；后续压力样本不得标成生产可达。
- `Q-OPEN-RAM` 未关闭：复位持稳写、复位与时钟重合和释放后物理槽内容没有独立义务定义；公开逻辑清空不等于 RAM 清空。
- 旧新 RTL 指纹对应仍缺旧原件，后续必须从当前两文件重新受管构建，不得以旧 `74 PASS / INCOMPLETE` 替代本轮证据。

复核结论只证明当前分组、要求、检查点与已登记依据结构一致且缺口已明确；不表示任何候选行为已运行、覆盖已达到目标或 DUT 硬件验收通过。

## 风险与验证重点

| 风险 | 影响 | 计划控制 |
| --- | --- | --- |
| 缺少独立行为合同 | 候选模型可能复现对 RTL 的误解；没有 confirmed 行为项不能完成严格硬件验收 | 单列 `Q-OPEN-ORACLE`，最终报告不把测试 PASS 等同于 oracle 已确认 |
| 旧新 RTL 字节关系未知 | 旧 74 PASS 不能预测新基线行为或覆盖 | 从当前文件重新受管构建，建立新端口、用例、覆盖和运行时绑定 |
| 顶层无公开入口 ready | 很难直接证明某一满时提议被接受或拒绝 | 用独立输入历史、候选状态和后续出口序列间接对账，并把生产者合同缺口单列为 `Q-OPEN-FLOW` |
| 满且同拍出队的优先级 | 错误实现可能通过先释放再接纳，恰好在后续多交付被拒项 | 使用满态旧首、同拍新提议和后续沿另一提议组成的连续轨迹，检查完整排空序列 |
| 空同沿旁路与沿后可见混淆 | 采样相位错误会掩盖首个消费延迟错误 | 分离沿前快照、真实握手和沿后稳定快照；空场景必须有额外就绪空沿 |
| 异步复位与 RAM 不重置 | 只看内部 RAM 会误判，或只看逻辑会漏掉合同要求的物理副作用 | 公开逻辑取消与 `Q-OPEN-RAM` 物理义务分开处理 |
| 额外入口字段被误裁剪 | 叶级无影响不代表上层不需要，验证结论可能越界 | 做叶级隔离对照，并把上层字段消费列入 `Q-OPEN-FIELDS`、`Q-OPEN-DOMAIN` 与 `Q-OPEN-PARENT` |
| 复位与时钟重合的竞争 | 仿真调度或采样位置可能产生不稳定观察 | 常规样本把断言/释放放在上升沿之间；重合行为仅由 `Q-OPEN-RAM` 和接口合同处置 |
| 原生与功能覆盖不足 | 功能 PASS 不能覆盖所有分支、toggle 与场景 | 按同轮签名全量审阅全部零点，不以删 bin、降目标或扩大豁免达成绿色 |

## 覆盖、退出与残余约定

用户明确选择完整 configured scope，并要求完成完整硬件复验通过，而不是仅以“披露未完成范围”的报告作为目标达成。因此后续每个阶段都必须真实执行并接受原 Checker；报告可以如实披露未完成和失败，但不得把报告交付等同于硬件通过。

固定验收门槛如下：

- `COVERAGE-POLICY.json` 的原生目标保持 line `99%`、branch `99%`、toggle `90%`；不得降低。
- 用户附加的最终原始行覆盖率下限为严格大于 `60%`；该下限不替代、不能降低上述 line/branch/toggle 原目标。
- 每个正权重功能覆盖组、点与交叉保持默认 `100%` 目标，除非后续存在明确、已确认且未被本轮放宽的合同例外；当前没有这样的例外。
- 必须从当前 RTL 重新受管构建，完成必要的冒烟、定向、稳定全量及同轮签名证据审查；不得沿用旧收据或旧包判当前基线通过。
- 所有真实 `FAIL`、`ERROR`、`XFAIL`、`XPASS`、`SKIP`、`UNCERTAIN`、未运行项和未确认项必须保留，并按原结果类型分类和处置。
- 所有必验场景必须真实驱动、观察、比较并满足有界完成义务；覆盖 bin 命中不代替独立 expected，目录或 selftest 通过不代替 DUT 功能。
- 同轮全量产生后必须执行对应的原生覆盖审阅和交接清单；存在可处理的 `review_stale`、`selector_mismatch`、`review_incomplete` 或必验覆盖 gap 时继续修复，不能自行豁免。

本阶段退出仅表示设计主规格和输入盘点可供后续阶段继续，不表示构建、功能或覆盖已通过。最终硬件验收只有在完整配置阶段、当前构建与运行、功能比较、覆盖目标、失败归因和独立依据均闭合后才可声明；若独立合同仍缺失或任一必验项未闭合，最终状态应为阻塞或 `INCOMPLETE`，并明确影响和下一动作。

| 残余或开放项 | 当前影响 | 关闭条件与承接 |
| --- | --- | --- |
| `Q-OPEN-ORACLE` | 无 confirmed 行为 oracle，候选测试不能独立证明硬件正确 | 提供当前基线可引用的独立接口/行为合同并重新盘点；设计/接口/验证负责人 |
| `Q-OPEN-DOMAIN` | 合法性、满时许可、复位持稳提议和生产字段编码未定 | 提供当前 producer 合同；设计负责人，关闭前压力样本明确标注 |
| `Q-OPEN-FIELDS` | 五字段业务语义与 11 个额外字段的上层保存/消费义务未证明 | 提供当前两实例的字段生产、消费和裁剪合同；设计/消费者负责人 |
| `Q-OPEN-FLOW` | 顶层无入口 ready，满时保持/重试/丢弃和生产者流控未证明 | 提供当前父级源码与 producer 流控合同；设计/生产者负责人 |
| `Q-OPEN-PARENT` | 两处 Prefetcher 交接、就绪/reset 驱动和系统结果未证明 | 提供锁定基线的父级和上下游源码合同；设计/上层验证负责人 |
| `Q-OPEN-RAM` | 物理 RAM 复位、写入或保留义务未定义 | 明确物理存储是否属于接口义务；设计负责人，未确认时只保留公开展开 |
| 旧新 RTL 差值未知 | 不能假设旧构建或旧回归适用于当前基线 | 当前文件受管重建、本轮完整运行和逐项差异复核；验证执行者 |
| 旧交付最终状态 `INCOMPLETE` | 旧功能 PASS 不能关闭未确认要求与排除范围 | 仅按当前证据重新关闭；任何未闭合项继续保留 |
