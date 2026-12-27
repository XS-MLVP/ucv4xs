
# cdp_prefetcher 验证规格

## 范围与依据状态

本阶段细化 `ut_project` 中 `dut:l2/cdp_prefetcher`、顶层 `CDPPrefetcher` 的验证场景，适用对象是 `public-9b0eeb0a5 / DefaultConfig` 的当前 25 个 RTL 文件。`baseline.json` 绑定提交 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`、顶层 `CDPPrefetcher.sv` 摘要 `c5aed5d5...` 和完整文件哈希；`COVERAGE-POLICY.json` 绑定 17,640 个物理行。设计合同复核结果为 **8 个行为组、20 条 requirement、20 个 checkpoint**，其中 **15 条 inferred、5 条 open、0 条 confirmed**。七项来源缺口 `OPEN-BASELINE`、`OPEN-INGRESS`、`OPEN-ENCODING`、`OPEN-PROTOCOL`、`OPEN-RESET`、`OPEN-DFT` 和 `OPEN-DYNAMIC` 继续保留，本阶段不关闭任一缺口。

当前输入盘点为 `document_mode=derive`、`documents={}`，没有启动时提供的独立架构、生产者、TLB/PMP、L2 或 DFT 合同，因此不建立当前逐行映射，也不把 RTL、上一轮规格或本文件自身标为 `confirmed`。当前验证场景以设计合同中的候选行为和可观察关系为基础；能够跨候选组合独立成立的输入历史、握手事件、字节算术、已知数据写读和副作用隔离形成本地 oracle，但策略、固定相位、字段编码和系统进度只有独立资料到位后才能升级。

本轮阶段没有执行构建、仿真、覆盖或对照实验。结构化矩阵中的 `planned` 只表示拟执行的本层检查；`gap`、`na` 和 `out-of-domain` 都附范围及承接。场景状态为 `active`、`deferred` 或 `out-of-domain`；任何旧结果、用例标题或覆盖命中都不在本规格中写成当前 PASS/FAIL。

### 历史实现与当前基线的对应

`previous_project` 仅作只读实现参考。操作者按原字节补入 `ut_project` 的 checker、model、coverage、env 和测试是候选实现复用，不能作为新 RTL 的功能证据；`baseline.json` 的 `prior_verdict=INCOMPLETE`、旧 nodeid、旧构建和旧收据均不移植为当前信用。

| 方面 | 上一轮参考 | 当前基线 | 本阶段处置 |
| --- | --- | --- | --- |
| RTL 版本 | `public-292ba8ef6`，`firtool-1.149.0`，17,687 行 | `public-9b0eeb0a5`，`firtool-1.162.0-param`，17,640 行 | 重新受管构建与复验，不复用旧行号 |
| 顶层字节 | 旧摘要 `a95c8727...` | `c5aed5d5...` | 旧模型与端口绑定只作为待核对的复用实现 |
| 顶层接口形状 | 130 端口、116 输入、14 输出 | 当前声明计数和设计合同相同 | 仍须由当前受管构建后的 wrapper 核对 |
| Python 实现 | `prior_files` 哈希登记 | 补入后的 checker、model、coverage、env 和测试已按基线哈希复核 | 复用实现，按新 RTL 差异补测，不重写，不继承运行结果 |
| 历史判定 | `INCOMPLETE`，112 PASS、2 UNCERTAIN、0 FAIL | 尚未执行本轮构建与运行 | 保留原 UNCERTAIN、静态候选和 OPEN，不升级为 PASS |

当前设计合同相对旧规格的明确细化是将多 lane 检测/度数持续积压和两方过滤查询竞争纳入 `R-CDP-PEER-TIMING`。因此 `SC-CDP-PEER-TIMING` 同时覆盖外部 TLB/PMP/L2 协议与内部仲裁优先级、公平性和等待上界；因缺少独立公平性合同，这些结论保持 OPEN，不能由 RTL 轮转现象自证。

## 历史保留项与非当前证据

旧交付摘要中的总判定是 `INCOMPLETE`，没有保留为 PASS。以下两项在旧运行中为 `UNCERTAIN`，原因分别是折叠键/分配策略缺少独立 VPN 与编码规则，以及刷新阈值/查表键策略缺少独立规格。本轮保留原节点名、原因和 OPEN 状态，后续只有在同轮运行签收且独立依据到位时才能升级：

- `tests/test_vpn.py::test_vpn_inflight_conflict_distinguishes_folded_tags`
- `tests/test_vpn.py::test_vpn_refresh_priority_and_settled_lookup_identity`

旧静态审阅还列出 12 个不能升级为功能结论的候选：`S-CDP-DETECT-PARTIAL`、`S-CDP-DEGREE-PARTIAL`、`S-CDP-FQ-FIRST-GRANT`、`S-CDP-FQ-BANK-MODE`、`S-CDP-DETECT-MODE-SAMPLE`、`S-CDP-TLB-PMP-PHASE`、`S-CDP-L2-STALL-REISSUE`、`S-CDP-L2-CONSTANT-VADDR`、`S-CDP-META-SWEEP-HOLD`、`S-CDP-VPN-REFRESH-COMMIT`、`S-CDP-VT-RESET-HISTORY` 和 `S-CDP-MBIST-ADDR-SPLIT`。它们由对应 deferred、open 和 gap 承接，不能通过删格、降低目标或用 DUT 回读消除。

旧交付记录了两类模型/环境控制证据，但不作为本轮结果：翻转过期望字段、错 UID、未知写片段、错误行和重复 UID 会被拒绝；公开 TLB/L2 只有在 `valid && ready` 的上升沿登记接受。当前实现复用这些控制后，仍须绑定新构建、新 seed 和新结果目录重新执行。

## 采样、身份与完成

- **时基。** 所有功能访问以主 `clock` 上升沿为事件边界。沿前用同一快照记录生产端、接收端和相关内部有效/选择；沿后读取新寄存状态和稳定组合路径。valid-only 入口是一沿尝试，实际内部接纳分开登记。TLB 请求和 L2 请求只在 `valid && ready` 上升沿构成外部接受。TLB 响应是无 ID 的 valid-only；PMP 是无 valid 的实时属性电平；VPN 读是无握手的组合路径；MBIST `ack` 是输入模式选择电平。单元环境仅通过真实 DUT 顶层端口代驱生产和接收角色，内部信号只用于只读观察。
- **入口与训练。** 身份由复位代、尝试沿、入口或 lane、低/高半行、64 位原始槽和度数分支组成。两个训练入口分别追加逻辑提交序号。物理写可能未提交；只有逻辑提交才建立后继出队义务。每次分配使用新身份，槽回绕、相同载荷和同拍竞争不合并身份。
- **发送、翻译与过滤。** VA 字节地址、`VA[49:6]` 虚拟行和 `VA[49:12]` 页是不同坐标。按实际 TLB 握手登记接受页和尝试序号，外部响应按发射前定义的输入历史供给。页内多个条目各自保存偏移，物理别名不消除虚拟身份。过滤以接受序号、分支和 6 位组索引建立归属，再关联 24 位标签、组内偏移、目标 way 和计数。控制拍没有有效事件时，payload 只作诊断，不建立新响应义务。L2 的 32 位 tag 和 10 位 set 可重组为 42 位物理行，内部历史负责关联后继接受、释放以及异 VA 同 PA。
- **共享查询与仲裁。** 分别记录训练、发送和四路检测/度数请求的有效/接受、共享选择、上次授予、实际消费者以及等待项。训练侧响应 valid 与发送侧自身接受历史分别归口。训练写有效阻塞和清扫期 bank 不就绪分开采样；未接受的新请求可以与上一笔真实响应共拍。公平性、优先级和等待上界只有在独立合同存在时才作正确性判定。
- **存储与复位。** 模型访问以 bank、实际 6 位行、访问沿和四路掩码为键。功能读返回和测试口读回寄存分别取证。64 个沿的地址遍历、最后一行后的控制退出、每行实际零写和功能读重新接受分别记账。扫表期探针的系统生产许可仍属 `OPEN-RESET`。
- **完成。** 每个已登记身份最终归为未接纳、在途、已比较的内部消费或外部接受、有依据的抑制/取消，或观察不足。同时检查禁止副作用：无错路消费、无无主或重复事件、受保护项保持、无额外外发。有界窗口结束仍保留未结项；等待时限由独立对端合同给出。不得以末端事件缺席反推完成，也不得通过修改 DUT 状态补前态。

## 独立判据来源及范围

下表定义可独立成立的事件、身份、算术和隔离关系，支持本地事务对账，但不提高设计合同中的 `inferred/open` 状态。候选策略、固定相位、字段编码和系统进度未获独立依据时，单独保留 gap，不用观察结果生成 expected。

| 判据 | 来源与适用条件 | 可区分的代表性错误 |
| --- | --- | --- |
| `O-CDP-EVENT` | 发射前显式定义的端口事件和同沿外部信号快照。valid-only 记尝试，双端 `valid && ready` 记接受；组合读、寄存回读和输入模式电平分开。端口形状由当前设计合同与构建后 wrapper 核对。 | 用 valid 代替握手、把内部装入当外部接受、用当前 chosen 猜上一笔、把无有效旧字当返回。 |
| `O-CDP-HISTORY` | 发射前建立的唯一身份和输入账本。对真实提交后的队列或已接受接口事务，独立核对保序、一次消费、归属、未决和处置。以实际提交建立义务时，该账本只证明提交之后的关系。 | 低半写当成完整提交、同页异行混并、跨端口消费、槽复用后错用旧身份、未接受身份被释放。 |
| `O-CDP-BITS` | 清楚标记的原始输入字节、字段和显式单位算术。独立完成 512 位检测字到半行/槽的切分、行编号到字节地址、50/48/42 位地址重组和掩码片段合并。 | 字节序、lane 或槽交换、把 PA 低位当页内偏移、错一拍的 mask、地址单位混用。 |
| `O-CDP-ISOLATION` | 用不同身份、未选 bank/way/偏移、邻近行、前置已知写和静默窗口检查副作用。只对事件作用范围外或明确允许批量更新的状态使用。 | 同组错偏移、未选 bank 受写、异页被错误释放、旧代响应污染新代、错误的无主响应。 |
| `O-CDP-MAPPING` | 响应生产者在驱动前定义的虚拟页到物理页映射、明确输入行偏移和测试数据。受控样本采用 4 KiB 页、64 字节行，并分别保留 VA 与 PA 身份。 | 同页多行共用首个偏移、相邻页沿用旧映射、异 VA 同 PA 被去重、响应错一页或错一 UID。 |
| `O-CDP-STORE` | 外部输入写数据、地址和四片段掩码生成的独立 bank/行/片段账本；后继显式读回核对完整字，隔离扫表用预写非零字核对实际清零。 | 只按 bank 或 row 建键、整字覆盖、忽略零/部分掩码、提前一沿采旧 rdata、只控制退出但漏写一行。 |

上述判据不独立证明以下候选规则：检测槽资格与深度计算、VPN 折叠/替换/刷新策略、过滤分配和饱和策略、TLB/PMP 固定消费相位、L2 固定旁带值与停顿策略、系统复位 epoch、物理源宏和 DFT 控制。相应场景可以区分候选实现差异并检查事件守恒，但必须把规则适用性标成 gap/open。

## 行为类与适用结果域

下表按行为组列出正常完成、竞争/抑制/恢复和开放边界。表中场景后缀均指向 `SC-CDP-`；每格只是计划、缺口或范围归属，不是当前运行结果。

| 行为组 | 正常接受、更新或移交 | 抑制、竞争、重试或恢复 | 待确认或范围边界 |
| --- | --- | --- | --- |
| `G-CDP-INGRESS` | planned · DETECT-GATE、TRAIN-FIFO | planned · DETECT-CAPACITY、TRAIN-FULL | gap · INGRESS-DOMAIN；na · 公开训练入口没有 ready 接受回执，内部提交仍需观察 |
| `G-CDP-DETECT` | planned · DETECT-SLOTS、DEGREE-CAPACITY | planned · DEGREE-ARB、VPN-REFRESH；覆盖邻槽、部分写、空转、全竞争、回绕和持续积压观察 | gap · PREDICT-POLICY、ENCODING、VPN-POLICY、PEER-TIMING；多 lane 公平性和等待上界无独立合同 |
| `G-CDP-VPN` | planned · TRAIN-FIFO、VPN-CONFLICT | planned · VPN-REFRESH；比较相邻普通写、刷新竞争和恢复 | gap · VPN-POLICY、ENCODING |
| `G-CDP-FILTER` | planned · FILTER-TRAIN、FILTER-QUERY-OWNER | planned · FILTER-QUERY-WRITE、FILTER-QUERY-SWEEP；允许旧响应与新阻塞共拍 | gap · FILTER-POLICY、ENCODING、PEER-TIMING、RESET-EPOCH |
| `G-CDP-TRANSLATE` | planned · SEND-ALLOC、TLB-REQUEST、TLB-MAP | planned · TLB-RETRY、TLB-PROTECT；覆盖同页/异页、首次/再次 miss、清洁/逐项阻断 | gap · PEER-TIMING、ENCODING |
| `G-CDP-L2` | planned · FILTER-QUERY-OWNER、L2-FILTER | planned · L2-FILTER、L2-STALL；区分通过、抑制回收和未接受再竞争 | gap · FILTER-POLICY、PEER-TIMING、ENCODING；out-of-domain · L2-FILL-SCOPE |
| `G-CDP-SRAM` | planned · SRAM-ACCESS、SRAM-MASK、SRAM-SELECT-HOLD | planned · SRAM-SELECT-HOLD、RESET-SWEEP；按选择、掩码、hold 和读触发时点区分 | gap · DFT-DOMAIN |
| `G-CDP-RESET` | planned · RESET-LOCAL、RESET-READ-RESUME | planned · RESET-SWEEP、FILTER-QUERY-SWEEP；区分有/无在途、真写和读恢复 | gap · RESET-EPOCH、PEER-TIMING、DFT-DOMAIN |

## 定向选择、抽样与剩余范围

先以单 lane、单请求、单 bank 和单阻断位建立可比较对照，再延伸至会暴露不同错误的同沿交叉。必留交叉包括：沿前满与真实出队重合、部分写与后继排空、同页异行同时在途、连续异页与保护属性反向、训练写有效或扫表与旧响应和新查询重合、L2 结果握手与低 ready 后再次竞争、最后清扫行与首次真实功能读、四路检测/度数持续积压与两方过滤查询竞争。系统合法性尚未核实的压力只评价明确声明的模型窗口。

大空间的定向与抽样理由如下：

- **容量边界。** 定向覆盖 0、1、2、至少 3 个空位，8 项 FIFO 的 7/8 与满同拍出队，16 项发送跟踪器的末槽、满与同拍释放，以及 64 行扫表的首、中、末行；这些点会改变提交、准入、复用或完成结果，不展开所有 data×history 笛卡尔积。
- **身份与地址。** 定向覆盖同页异行、相邻异页、异 VA 同 PA、槽回绕与重复行。它们能区分按页、按 PA、按物理槽和按当前请求匹配等错误算法；随机数据只补充覆盖，不替代这些最小对照。
- **时序与竞争。** 定向覆盖握手停顿 0/1/多拍、重试门槛相邻值、连续异页与异常/PBMT/PMP 反向、过滤查询双方相邻换主、训练写阻塞、扫表阻塞及多 lane 公平性观察。固定相位和系统最大等待没有独立合同时只作刻画，不宣布完成或饥饿结论。

## 当前实现职责与覆盖映射

补入的实现按职责分为 `env/`、`transactions.py`、`model.py`、`checker.py`、`coverage.py` 和 `tests/`。这些文件与旧交付中的对应实现哈希一致，但当前还不构成新版验证结果。后续运行时，测试只描述事务场景并调用公开 API；单一 monitor 从同一原生沿前/沿后快照向 checker 和 coverage 取样，driver 独占非时钟输入，内部信号只读。

| 层 | 当前复用职责 | 运行时应核对 |
| --- | --- | --- |
| 根 env 与 bundle | 绑定当前 `DUTcdp_prefetcher` 的 130 个端口，核对名称、方向、位宽和唯一输入 claim。 | 当前构建后的 wrapper 与基线接口一致；正常/异常释放不丢下一真实上升沿。 |
| transactions 与 driver | 不可变事务帧组合同拍检测、训练、TLB/PMP、L2、控制与三组 SRAM 测试输入。 | 脉冲撤销、持续电平保持、单位、UID 域和过量值拒绝；不把 API 名称当作硬件事件。 |
| monitor 与 checker | 同沿封装公开引脚和只读内部观察，按 UID 账本区分 planned、offered、accepted、consumed、cancelled 和 completed。 | 真实握手、同页多项、无 ID 响应归属、槽复用、读回定相、首错和未结义务。 |
| model 与 oracle | 使用输入写史、页映射、字节算术和事件不变量生成 expected。 | 不从 DUT 回读补 expected；错误算法、错 UID、错地址、错掩码和错一拍必须被拒绝。 |
| coverage 与 tests | cover group/point 绑定 checkpoint 与场景 ID；场景标记只声明关联。 | 实际观察和比较均已发生才累计；关联自检不等于功能验证，不删除分箱或降低 100% 功能目标。 |

当前 `COVERAGE-POLICY.json` 的目标不变：原生行 ≥99%、分支 ≥99%、翻转 ≥90%，每个正权重 cover group、point 和 cross 默认 100%；任务另要求最终原始行覆盖率严格大于 60%，且不能替代或放宽上述门禁。场景通过、bin 命中、退出码为零或覆盖率达标都不能单独证明硬件正确。

## 要求、检查点与场景索引

| 要求 | 行为组 | 主检查点 | 场景 |
| --- | --- | --- | --- |
| `R-CDP-RESET-LOCAL` | `G-CDP-SRAM`、`G-CDP-RESET` | `CP-CDP-RESET-LOCAL` | `SC-CDP-RESET-LOCAL`、`SC-CDP-RESET-SWEEP`、`SC-CDP-RESET-READ-RESUME` |
| `R-CDP-DETECT-ADMIT` | `G-CDP-INGRESS` | `CP-CDP-DETECT-ADMIT` | `SC-CDP-DETECT-GATE`、`SC-CDP-DETECT-CAPACITY` |
| `R-CDP-TRAIN-ADMIT` | `G-CDP-INGRESS`、`G-CDP-VPN` | `CP-CDP-TRAIN-ADMIT` | `SC-CDP-TRAIN-FIFO`、`SC-CDP-TRAIN-FULL` |
| `R-CDP-DETECT-SLOTS` | `G-CDP-DETECT` | `CP-CDP-DETECT-SLOTS` | `SC-CDP-DETECT-SLOTS`、`SC-CDP-PREDICT-POLICY` |
| `R-CDP-DEGREE-COMMIT` | `G-CDP-DETECT` | `CP-CDP-DEGREE-COMMIT` | `SC-CDP-DEGREE-CAPACITY`、`SC-CDP-DEGREE-ARB` |
| `R-CDP-VPN-TRAIN` | `G-CDP-VPN` | `CP-CDP-VPN-TRAIN` | `SC-CDP-VPN-CONFLICT` |
| `R-CDP-VPN-STATE` | `G-CDP-DETECT`、`G-CDP-VPN` | `CP-CDP-VPN-STATE` | `SC-CDP-VPN-REFRESH`、`SC-CDP-VPN-POLICY` |
| `R-CDP-FILTER-TRAIN` | `G-CDP-FILTER` | `CP-CDP-FILTER-TRAIN` | `SC-CDP-FILTER-TRAIN`、`SC-CDP-FILTER-POLICY` |
| `R-CDP-FILTER-QUERY` | `G-CDP-FILTER`、`G-CDP-L2` | `CP-CDP-FILTER-QUERY` | `SC-CDP-FILTER-QUERY-OWNER`、`SC-CDP-FILTER-QUERY-WRITE`、`SC-CDP-FILTER-QUERY-SWEEP` |
| `R-CDP-SEND-ALLOC` | `G-CDP-TRANSLATE` | `CP-CDP-SEND-ALLOC` | `SC-CDP-SEND-ALLOC` |
| `R-CDP-TLB-REQUEST` | `G-CDP-TRANSLATE` | `CP-CDP-TLB-REQUEST` | `SC-CDP-TLB-REQUEST` |
| `R-CDP-TLB-MISS-RETRY` | `G-CDP-TRANSLATE` | `CP-CDP-TLB-MISS-RETRY` | `SC-CDP-TLB-RETRY` |
| `R-CDP-TLB-RESULT-PMP` | `G-CDP-TRANSLATE` | `CP-CDP-TLB-RESULT-PMP` | `SC-CDP-TLB-MAP`、`SC-CDP-TLB-PROTECT` |
| `R-CDP-L2-RESULT` | `G-CDP-L2` | `CP-CDP-L2-RESULT` | `SC-CDP-L2-FILTER`、`SC-CDP-L2-STALL` |
| `R-CDP-SRAM-ACCESS` | `G-CDP-SRAM` | `CP-CDP-SRAM-ACCESS` | `SC-CDP-SRAM-ACCESS`、`SC-CDP-SRAM-MASK`、`SC-CDP-SRAM-SELECT-HOLD` |
| `R-CDP-INGRESS-DOMAIN` | `G-CDP-INGRESS` | `CP-CDP-INGRESS-DOMAIN` | `SC-CDP-INGRESS-DOMAIN` |
| `R-CDP-ENCODING` | `G-CDP-DETECT`、`G-CDP-VPN`、`G-CDP-FILTER`、`G-CDP-TRANSLATE`、`G-CDP-L2` | `CP-CDP-ENCODING` | `SC-CDP-ENCODING` |
| `R-CDP-PEER-TIMING` | `G-CDP-DETECT`、`G-CDP-FILTER`、`G-CDP-TRANSLATE`、`G-CDP-L2`、`G-CDP-RESET` | `CP-CDP-PEER-TIMING` | `SC-CDP-PEER-TIMING`、`SC-CDP-L2-FILL-SCOPE` |
| `R-CDP-RESET-EPOCH` | `G-CDP-FILTER`、`G-CDP-RESET` | `CP-CDP-RESET-EPOCH` | `SC-CDP-RESET-EPOCH` |
| `R-CDP-DFT-DOMAIN` | `G-CDP-SRAM`、`G-CDP-RESET` | `CP-CDP-DFT-DOMAIN` | `SC-CDP-DFT-DOMAIN` |

```yaml
kind: verification
dut: cdp_prefetcher
behavior_matrix:
  - scenario: SC-CDP-DETECT-GATE
    outcome: "有效事件的资格、使能与新旧项隔离"
    status: planned
  - scenario: SC-CDP-DETECT-CAPACITY
    outcome: "空、单空位、两空位及沿前满与出队重合"
    status: planned
  - scenario: SC-CDP-TRAIN-FIFO
    outcome: "两队列分别接纳及非满并发保序"
    status: planned
  - scenario: SC-CDP-TRAIN-FULL
    outcome: "单支沿前满时与真实出队重合"
    status: planned
  - scenario: SC-CDP-DETECT-SLOTS
    outcome: "同一半行内可区分槽及单条件抑制"
    status: planned
  - scenario: SC-CDP-DEGREE-CAPACITY
    outcome: "0/1/2/至少3 空位与分支提交"
    status: planned
  - scenario: SC-CDP-DEGREE-ARB
    outcome: "竞争、空转与回绕后的单一有效出队"
    status: planned
  - scenario: SC-CDP-VPN-CONFLICT
    outcome: "重复等待、新标签与新子项更新提议"
    status: planned
  - scenario: SC-CDP-VPN-REFRESH
    outcome: "组合查回、刷新优先与后继普通写"
    status: planned
  - scenario: SC-CDP-FILTER-TRAIN
    outcome: "需求/驱逐、命中/未命中及计数饱和"
    status: planned
  - scenario: SC-CDP-FILTER-QUERY-OWNER
    outcome: "两路单发、相邻换主、竞争及空拍"
    status: planned
  - scenario: SC-CDP-FILTER-QUERY-WRITE
    outcome: "初始化结束后训练写有效与恢复"
    status: planned
  - scenario: SC-CDP-FILTER-QUERY-SWEEP
    outcome: "清扫期间训练写有效为低且元数据不就绪"
    status: planned
  - scenario: SC-CDP-SEND-ALLOC
    outcome: "同虚拟行去重、同页异行及沿前槽释放"
    status: planned
  - scenario: SC-CDP-TLB-REQUEST
    outcome: "首次提议、保持、握手与同沿换入"
    status: planned
  - scenario: SC-CDP-TLB-RETRY
    outcome: "首 miss、门槛、再次接受后的成功或取消"
    status: planned
  - scenario: SC-CDP-TLB-MAP
    outcome: "同页多行、相邻异页和物理别名"
    status: planned
  - scenario: SC-CDP-TLB-PROTECT
    outcome: "非 miss 放行及逐类异常、PBMT 与 PMP 抑制"
    status: planned
  - scenario: SC-CDP-L2-FILTER
    outcome: "过滤 miss、命中未饱和与命中饱和终局"
    status: planned
  - scenario: SC-CDP-L2-STALL
    outcome: "通过滤表但未被 L2 接受、再竞争及恢复"
    status: planned
  - scenario: SC-CDP-SRAM-ACCESS
    outcome: "隔离窗口内 bank 0 第 9 行整字写入与首个 n+1 回读"
    status: planned
  - scenario: SC-CDP-SRAM-MASK
    outcome: "三 bank 已知字的掩码写、邻行及读返回"
    status: planned
  - scenario: SC-CDP-SRAM-SELECT-HOLD
    outcome: "未选择、保持及功能读回相位"
    status: planned
  - scenario: SC-CDP-RESET-LOCAL
    outcome: "空闲复位与有在途的局部隔离"
    status: planned
  - scenario: SC-CDP-RESET-SWEEP
    outcome: "64 沿控制遍历、逐行真写与各 bank 区分"
    status: planned
  - scenario: SC-CDP-RESET-READ-RESUME
    outcome: "最后清扫沿与第一功能读的响应分界"
    status: planned
  - scenario: SC-CDP-PREDICT-POLICY
    outcome: "正式槽资格、预测深度与地址边界"
    status: gap
    reason: >-
      预测设计和 L2 生产者负责人提供可核验的槽、深度和真实生产编码策略，补有确定独立答案的成对样本与同轮内部迹线。
  - scenario: SC-CDP-VPN-POLICY
    outcome: "独立热度、替换、冲突键与刷新义务"
    status: gap
    reason: >-
      VPN 设计负责人确认冲突、刷新、热度、替换及进度策略；验证侧提交阈值相邻、异标签与同标签的区分性复验。
  - scenario: SC-CDP-FILTER-POLICY
    outcome: "独立分配、计数策略与物理过滤键"
    status: gap
    reason: >-
      过滤设计和 L2 负责人提供独立作用域及计数策略，使用原始需求/驱逐字段建立反向区分和完整写读对账。
  - scenario: SC-CDP-INGRESS-DOMAIN
    outcome: "真实生产准入、满时丢弃和使能"
    status: gap
    reason: >-
      L2 生产者和集成负责人提供启动可复核的准入、突发、enable 和丢失/重试约束及父实例连接，再用合法峰值与空闲对照复验。
  - scenario: SC-CDP-ENCODING
    outcome: "真实字段、地址高位及裁剪消费者"
    status: gap
    reason: >-
      架构及接口负责人提供当前独立编码、地址域、对齐、保留值和消费者合同，确认高低位和上下文裁剪的合理性。
  - scenario: SC-CDP-PEER-TIMING
    outcome: "TLB/PMP 对齐、L2 停顿、进度及多 lane 内部公平性"
    status: gap
    reason: >-
      TLB/PMP、L2、集成与仲裁接口负责人提供适用接口合约、恢复或等待时限、同一时基对端波形和公平性优先级规则，复验暂停、相邻页及持续积压对照。
  - scenario: SC-CDP-RESET-EPOCH
    outcome: "跨代清空、首竞争及系统恢复"
    status: gap
    reason: >-
      集成方提供复位生效、旧对端排空与重送窗口、首竞争规则以及波形，验证侧补跨代身份观测。
  - scenario: SC-CDP-DFT-DOMAIN
    outcome: "实物 DFT 模式、重叠许可和控制器完成"
    status: gap
    reason: >-
      DFT/存储负责人提供宏规格和控制器序列，集成负责人提供版本匹配的连线与端到端波形。
  - scenario: SC-CDP-L2-FILL-SCOPE
    outcome: "L2 移交后的缓存填充及内存事务"
    status: out-of-domain
    reason: >-
      顶层无填充回执，缓存访问、仲裁和端到端完成属于 L2/集成验证，不能用本层请求接受代替其完成。
  - scenario: SC-CDP-TRAIN-FIFO
    outcome: "公开训练入口的 ready 握手回执"
    status: na
    reason: >-
      公开端口没有 ready 或拒绝回执，该响应域对 valid-only 入口不适用；入口尝试、内部提交和生产许可缺口仍分别保留。
scenarios:
  - id: SC-CDP-DETECT-GATE
    requirement: R-CDP-DETECT-ADMIT
    stimulus: >-
      L2 检测生产者在已初始化、沿前有至少两空位时，于主 clock 上升沿以单周期有效电平驱动 `io_l2DetectTriggers_{0..3}_valid`，送入标记不同的高低半行以及 `bits_data/pfDepth/pfSource/isHit`。配对命中来源 9 的深度 1/3 与单改来源或深度，配对未命中深度 0 的不同来源与单改深度。已有半行积压时撤 `io_enable`，同时保持可区分的新入口尝试作对照。
    expected: >-
      每个已提交半行从原始输入字节取唯一正确半行，退出时维持本 lane 顺序。候选资格和关闭入口只限制新提交；把门控移到出队会让旧项滞留，忽略资格会多出拒绝身份。未确认的生产编码单列，不据此宣称合法生产策略。
    oracle: >-
      O-CDP-EVENT、O-CDP-HISTORY、O-CDP-BITS。来源 9、深度门控和 enable 策略由 CP-CDP-DETECT-ADMIT 定位，限实现刻画。
    completion: >-
      每沿同时记录入口尝试、内部阵列写、enq_ptr 提交和检测仲裁给 DetectPipeline 的真实有效出队，逐项比较原字、hit/depth、lane 与半行号。撤使能时检查旧项推进且无新提交；有限排空窗口内无拒绝项、重复出队或无主项。
    status: active
  - id: SC-CDP-DETECT-CAPACITY
    requirement: R-CDP-DETECT-ADMIT
    stimulus: >-
      L2 检测生产者用连续 valid 脉冲和四路真实竞争建立沿前 0、1、2 个空位及空队列；包内两半与旧队头均可区分。比较满时有/无有效出队、单空位与两空位尝试同一新包，并用空到非空对照直通行为。
    expected: >-
      观察结果为无写、只写低半、两半写并提交之一。候选是一空位只改变物理存储且无新增逻辑队头，两空位提交两项，满时同拍出队也不收新包。按沿后空位判断会允许满且出队时额外写，按阵列写登记接受会在排空时多出半行。
    oracle: >-
      O-CDP-HISTORY、O-CDP-BITS。前态容量与原始半行支持事件对账，准入和空时无直通策略来自 CP-CDP-DETECT-ADMIT 候选刻画。
    completion: >-
      同一上升沿采写使能、前后指针、出队 valid 与授予，沿后采有效状态。对账全部真实提交半行和后继有效出队；检查旧队头未被覆盖、部分写未产生额外有效项。若自然历史未达到容量边界，保留缺前态，禁止强写内部指针。
    status: active
  - id: SC-CDP-TRAIN-FIFO
    requirement: R-CDP-TRAIN-ADMIT
    stimulus: >-
      L2 VPN/过滤训练生产者在 `io_vpnTrain_valid`、`io_filterTrain_valid` 分别提供带身份的 `bits_*` 单周期脉冲。分别从空入口接收、在已有积压的非满条件下同沿入出，再在本地窗口并发两类不同样本；最后撤 `io_enable` 检查旧项。
    expected: >-
      实提交的 VPN 和过滤事件分别保序并逐字段保持。交换两路、以当前尝试替代旧队头或关闭 enable 时清空队列会改变对账。空时无直通为候选，允许并发的生产规则单列。
    oracle: >-
      O-CDP-EVENT、O-CDP-HISTORY、O-CDP-BITS。135 位组包及实际消费字段由 CP-CDP-TRAIN-ADMIT 限定观察精度。
    completion: >-
      每个上升沿分别记录 VPN/过滤 FIFO 的 do_enq、do_deq 和消费者取走。VPN 核对 vaddr/hit/pfsource，过滤核对 tag/set、evict_tag/evict_set 和两个训练标志。结清实提交事件的消费者接收，检查双队列无串用、重复或关闭入口后的滞留错误；表写由各自检查点核对。
    status: active
  - id: SC-CDP-TRAIN-FULL
    requirement: R-CDP-TRAIN-ADMIT
    stimulus: >-
      让 L2 以可区分训练序列并通过自然消费者阻塞使一支积压到 8 项，同时另一支保留空位。比较满支有/无真实出队，及沿前 7 项时同沿取走旧项并尝试新项，两个入口 valid 同拍对齐。
    expected: >-
      候选为满支有出队仍拒收，非满才能同时入出，另一支按自身历史运行。借用沿后空位、共用满标志或把输入 valid 算成提交会改变各自排空清单。系统允许丢失仍待生产合同。
    oracle: >-
      O-CDP-HISTORY。以两支实提交清单独立比较保序和原字段；满时准入规则由 CP-CDP-TRAIN-ADMIT 刻画。
    completion: >-
      在有效沿记录沿前占用、do_enq/do_deq 和消费者身份，分别结清已提交项；验证拒绝身份后来不出现在任一 FIFO 消费端口。缺自然满态或生产证据时保留 gap，不扩大功能判定。
    status: active
  - id: SC-CDP-DETECT-SLOTS
    requirement: R-CDP-DETECT-SLOTS
    stimulus: >-
      L2 检测生产者在 `io_l2DetectTriggers_*_{valid,bits_data}` 送四个不同 64 位字组成的已提交半行，并通过 `io_vpnTrain_*` 建立对应主子项历史。安排同半行中热匹配、冷或无效、标签不配样本；单变量分别改变槽低两位、`槽[20:12]` 边界或实时地址分类参与的一个高位。未证实生产编码时只作模型探针。
    expected: >-
      按 L2 原始 512 位字节中的 lane、半行及低到高槽索引对应 s1、s2、s3；相邻槽的低 50 位与深度不得串接。候选在资格齐全时形成，不满足时抑制；选错槽或盲目条件会改变输出及下游度数义务。
    oracle: >-
      O-CDP-BITS、O-CDP-HISTORY。位域、折叠、热度、深度政策和 n/n+1/n+2 阶段来自 CP-CDP-DETECT-SLOTS，仅用于候选刻画。
    completion: >-
      记录检测仲裁 n 的真出队、n+1 VPN 组合查回、n+2 每槽 s3 valid、50 位候选及 2 位深度。每个原槽归为形成候选或有据抑制，核对送往对应度数队列的事件，无邻槽误配或未选半行出队。
    status: active
  - id: SC-CDP-DEGREE-CAPACITY
    requirement: R-CDP-DEGREE-COMMIT
    stimulus: >-
      L2 检测与 VPN 训练历史产生有效原槽，经 DetectPipeline 向对应度数队列送候选。由真实竞争留出 0、1、2、至少 3 空位，并在沿前满时安排真实出队对照；使用相异基址与深度，并选择距页末两个行距的地址区分字节步长和错误常量。
    expected: >-
      提交后按输入基址的字节算术比较各分支地址，并保持同一深度。候选分支为基址、加 64 字节、加 128 字节并按 50 位截断；第三项成功写入才提交三项。错误的逐分支接纳会导出部分写项，沿后容量算法会在满时额外写。
    oracle: >-
      O-CDP-HISTORY、O-CDP-BITS。64 字节行用于地址坐标；步长、50 位截断和三项提交策略来自 CP-CDP-DEGREE-COMMIT 候选刻画。
    completion: >-
      每沿记录 s3 候选、三分支地址/深度、三个写使能与逻辑提交，随后核对实际授予到发送端的来源槽和分支序号。部分写不增加有效队头，提交项最终被唯一授予或按适用复位置为取消，未自然达到的前态保留 gap。
    status: active
  - id: SC-CDP-DEGREE-ARB
    requirement: R-CDP-DEGREE-COMMIT
    stimulus: >-
      两条、再到四条已提交度数队列同时向上层仲裁给可辨队头。先单请求建立历史，安排同时有效、仅部分有效和全空，再经连续提交与出队使写读槽回绕复用；用可区分原槽和分支序号保持身份。
    expected: >-
      每个有效授予只消费一条已提交队头，未选队列保持相对顺序，物理槽复用产生新身份。全空无消费。固定优先级、轮转起点和持续积压等待只在 CP-CDP-DEGREE-COMMIT 与 CP-CDP-PEER-TIMING 的候选范围记录。
    oracle: >-
      O-CDP-EVENT、O-CDP-HISTORY。仲裁来源/选择、提交身份和下一真实消费者用于本地对账；公平性合同缺证。
    completion: >-
      在上升沿核对仲裁 valid/选择、各队列实际出队与发送入口 valid，验证未选队列无出队、排空后无额外候选、同地址不同分支按来源序号区分。进入发送端后另记接纳或拒绝；持续竞争等待保持 gap。
    status: active
  - id: SC-CDP-VPN-CONFLICT
    requirement: R-CDP-VPN-TRAIN
    stimulus: >-
      L2 VPN 生产者在 `io_vpnTrain_*` 按独立 UID 送 A、B。比较四级窗口内同主索引同折叠标签，与同索引异标签；将第二笔移到旧项退出窗口后，再比较新主项、已知主项的新子索引和已匹配项。
    expected: >-
      由输入 UID 识别请求。候选键仅在主索引和折叠标签均相同时等待，相同主索引不同标签不被该旧项阻塞；更新分类区分主项、子项和已命中。仅按索引阻塞或把停顿记成消费会推迟合法项或重复移除 A；候选策略保持 open。
    oracle: >-
      O-CDP-HISTORY、O-CDP-ISOLATION。冲突键、层级分配、目标 way 与 hit/source 分类来自 CP-CDP-VPN-TRAIN，只用于刻画，缺独立训练策略。
    completion: >-
      逐沿记录 VPN FIFO 消费、训练流水 s1 到 s4 有效与查回、训练提议 valid、索引、标签和 way。分别结清留队、提议、后继实际写或刷新覆盖；同索引异标签观测排除其他同时冲突，保留无法独立判定的策略项为 UNCERTAIN/open。
    status: active
  - id: SC-CDP-VPN-REFRESH
    requirement: R-CDP-VPN-STATE
    stimulus: >-
      L2 经 `io_vpnTrain_*` 累积可识别实际更新历史，使 VPN 训练在刷新前、达到候选阈值的竞争沿及后继普通沿提出更新。用两个用途不同的主/子地址触发检测四路和训练第 4 路组合读，同时保留无关项。
    expected: >-
      组合读输出有效/标签对应真实训练历史和当拍读地址。普通写与刷新重叠用差异标签/子项区分；候选刷新沿覆盖普通训练写，后续普通沿可见新项。只看提议 valid 会虚构写入，早拍读取会交换旧/新状态；热度、替换和刷新策略没有独立答案。
    oracle: >-
      O-CDP-EVENT、O-CDP-HISTORY、O-CDP-ISOLATION。阈值、刷新优先级和位域属 CP-CDP-VPN-STATE 候选刻画。
    completion: >-
      沿前记录训练提议、计数及实际写/刷新，沿后组合稳定时采读有效、标签和热度。核对普通写、被覆盖和未决 UID；刷新允许修改的全体热度不作为意外副作用。策略差异保留 UNCERTAIN/open。
    status: active
  - id: SC-CDP-FILTER-TRAIN
    requirement: R-CDP-FILTER-TRAIN
    stimulus: >-
      L2 在 `io_filterTrain_*` 以需求或驱逐 valid 事件提供可分 `bits_tag/set/evict_tag/evict_set` 和 `bits_cdp_filter_train_hit/evict`。建立不同物理键及已知热/冷偏移，分别比较未命中驱逐/非驱逐、命中已用/未用，以及计数 0、1、2、3 时一次增减；保留同组异标签和同标签异组对照。
    expected: >-
      候选中只有驱逐未命中时分配，命中按目标偏移饱和增减，分配时其他偏移取 2、目标已用取 1、未用取 3。错用需求键、计数回绕或改邻偏移会改变所写完整字或后继读回；未选 way、组及非目标片段应按掩码保持。策略由 Gap 承接。
    oracle: >-
      O-CDP-HISTORY、O-CDP-ISOLATION、O-CDP-BITS。身份来自输入需求和驱逐字段；压缩键、饱和初值、分配和替换 way 来自 CP-CDP-FILTER-TRAIN 候选，独立策略未证。
    completion: >-
      同沿跟踪训练取队头、共享查询接受/返路、写提议、trainFire 及三 bank 实际地址、way 掩码和数据。用独立写史在后继适用读复核完整字，区分无写、有效写和未决；检查冲突等待不重复消费并保留策略差异。
    status: active
  - id: SC-CDP-FILTER-QUERY-OWNER
    requirement: R-CDP-FILTER-QUERY
    stimulus: >-
      初始化结束且训练写 valid 为低时，先由 L2 `io_filterTrain_*` 驱动训练查询单发，再由检测及 TLB 成功历史驱动发送查询单发。两支准备不同有效标签和计数，安排训练后发送、发送后训练、双路竞争，并插入无请求或有请求但未获授的空拍。
    expected: >-
      每个观测到的共享接受建立唯一分支义务。训练方有门控响应 valid，发送方没有该端口，只能按自身接受历史和门控记录数据；训练归属时发送端掩零，发送归属时训练端无有效响应且数据掩零。只看当拍 chosen、有效 bank 数据或消费端活跃会错领上一笔。
    oracle: >-
      O-CDP-EVENT、O-CDP-HISTORY、O-CDP-BITS。按真实握手定归属，预设 bank 字核对路由数据；零屏蔽和 n+1 相位由 CP-CDP-FILTER-QUERY 刻画，首竞争和公平性未证。
    completion: >-
      沿 n 记录双方请求 valid/ready、共享 out 握手、组索引、当前与寄存 chosen；n+1 比较表 valid、四路有效位、标签和计数、两个屏蔽分支以及真实消费。逐条关闭唯一消费，无双投、新空拍响应、无主旧响应或错误释放；允许上一笔响应与本沿阻塞共存。
    status: active
  - id: SC-CDP-FILTER-QUERY-WRITE
    requirement: R-CDP-FILTER-QUERY
    stimulus: >-
      L2 训练事件先建立可发生写提议的历史，另由可翻译候选在 SentUnit 发过滤查询。将可区分请求放到三 bank 已结束初始化且训练写 valid 为高的沿，比较相同查询在无训练写且 bank 就绪沿；安排前一笔已接受响应与本沿阻塞重合。
    expected: >-
      候选训练写 valid 挡住新查询；是否实际写由真实 trainFire 和阵列写再确认。只按上次 chosen 生成新响应或丢弃正在返回的旧响应会产生无主或少交付。三 bank 的 ready 与写 valid 分开记录。
    oracle: >-
      O-CDP-EVENT、O-CDP-HISTORY。写优先和组合 ready 关系来自 CP-CDP-FILTER-QUERY 候选，限本地窗口。
    completion: >-
      沿 n 记录两方查询与共享接受、三 bank ready、训练写 valid、trainFire、实际读写和归属寄存；沿 n+1 核对无本沿被阻查询的新响应，每笔前序响应仍唯一交付。无写窗口重试的查询须实际握手后结清。
    status: active
  - id: SC-CDP-FILTER-QUERY-SWEEP
    requirement: R-CDP-FILTER-QUERY
    stimulus: >-
      系统释放 `reset`，MBIST `_ack` 和各 `ram_hold` 保持低。先给空闲扫表静默对照，再在模型允许的早期功能探针中由 L2 `io_filterTrain_*` 送与既有数据可分的请求，使训练查询在扫表末沿前提出且训练写 valid 为低；观察同一尝试跨最后地址沿到读恢复。系统早期生产可达性由 OPEN-RESET 承接。
    expected: >-
      候选中无训练写提议时仍因元数据 bank 不就绪而阻塞，另两个计数 bank 的 ready 单列；只有清扫后的普通读才可能真接受。只把阻塞归因于训练写 valid 会漏掉此窗口，只看 reset 已释放会提前登记查询。
    oracle: >-
      O-CDP-EVENT、O-CDP-HISTORY。清扫控制、读 ready 依赖和早期复位候选来自 CP-CDP-FILTER-QUERY 与 CP-CDP-RESET-LOCAL，仅作给定模型探针。
    completion: >-
      记录最后一行沿前后的元数据 ready、写 valid、共享和分支 valid/ready，扣除真实接受的前笔后确认本笔无伪响应。清扫后完成一次真实接受与独占消费再结清训练历史；若请求在目标窗口未实际提出则保留缺前态。
    status: active
  - id: SC-CDP-SEND-ALLOC
    requirement: R-CDP-SEND-ALLOC
    stimulus: >-
      L2 检测及度数仲裁给发送跟踪器可区分候选：已接受未释放 A、与 A 具有相同 `VA[49:6]` 的新候选、同页异行 B 和不同页 C。自然历史到达时比较 15/16 项占用与满沿同拍释放，释放后再用原虚拟行触发槽复用。仅生产允许的不同低位参与正常结论。
    expected: >-
      候选同一未释放虚拟行拒收，同页异行有空位可接收，满且同拍释放不改变沿前准入。用页去重会漏 B，用物理槽作身份会把新候选归给旧项，把仲裁出队当分配会多登记翻译。
    oracle: >-
      O-CDP-HISTORY、O-CDP-BITS。输入源槽、分支及虚拟行用于比较；16 项容量、沿前准入和截断去重策略属 CP-CDP-SEND-ALLOC 候选。
    completion: >-
      同沿记录度数队列真实出队、发送入口 valid、valids、freeEntryIdx 和候选行/深度，再把每个出队归为接受、拒绝或观察不足。拒收不改写其他项、不产生新翻译义务；入项后分别跟踪请求接受或适用取消，并保留未达前态。
    status: active
  - id: SC-CDP-TLB-REQUEST
    requirement: R-CDP-TLB-REQUEST
    stimulus: >-
      通过检测和度数产生两笔不同页候选及一笔同页异行候选，让 TLB 在 `io_tlbReq_req_ready` 低保持 0、1 或多沿；对若干提议令 ready 恢复。存在同页另一候选时，分别安排其仍在流水和已退出屏障；响应生产者只对实际接受历史提供响应。
    expected: >-
      按每沿 `io_tlbReq_req_valid && io_tlbReq_req_ready` 建立独立请求序号。候选在低 ready 时保持 50 位地址和 isPrefetch，恢复只接受当前笔；下一笔在合法条件满足后独立接受。把内部装入或 valid 单独计数会产生额外义务；对端稳定性和进度仍由 OPEN-PROTOCOL 承接。
    oracle: >-
      O-CDP-EVENT、O-CDP-BITS、O-CDP-HISTORY。输入行坐标给出 64 字节对齐 VA；低六位、固定标志、暂存和同页条件来自 CP-CDP-TLB-REQUEST 候选。
    completion: >-
      同沿记录公开请求 valid/ready/vaddr/isPrefetch、内部装入与页在途身份。按真实握手登记响应义务；低 ready 不消费，恢复后无重发、换笔误账或遗漏接受。观察窗结束保持未结项，不把缺席当完成。
    status: active
  - id: SC-CDP-TLB-RETRY
    requirement: R-CDP-TLB-MISS-RETRY
    stimulus: >-
      对已接受请求，由 TLB 在响应有效沿通过 `io_tlbReq_resp_valid` 与 `bits_miss=1` 回应。建立同页异行和另一页在途，比较计时 9/10 的资格与真实可接受性；第二次 miss 只在重试真实握手后给出，并与相同前史的成功响应成对。无有效时的 payload 改变作无副作用对照。
    expected: >-
      候选首 miss 按接受页开启重试，门槛只开放资格；第二次匹配 miss 取消适用同页项，成功对照才形成有效翻译。单脉冲没有请求 ID，按整行匹配会漏同页项，按最近任意项匹配会改异页项，把固定延时当已重试会误算停顿。
    oracle: >-
      O-CDP-EVENT、O-CDP-HISTORY、O-CDP-ISOLATION。外部接受与选定响应形成输入身份；固定相位、门槛和再次 miss 取消来自 CP-CDP-TLB-MISS-RETRY 候选，角色对齐限模型探针。
    completion: >-
      记录请求握手的页和尝试序号、响应 valid/miss、内部页历史、各项 retry 状态及再次握手。按行记录资格、接受、成功或有真实释放依据的取消；检查无 miss 错外发、异页修改、重复释放，并把等待和无法归属的取消留作未决。
    status: active
  - id: SC-CDP-TLB-MAP
    requirement: R-CDP-TLB-RESULT-PMP
    stimulus: >-
      TLB 按发射前独立映射给已接受相邻两页不同 PA 页，准备同一 VA 页中两项非零且不同的行偏移，再配对异 VA 映到同 PA 的历史。以 `io_tlbReq_resp_valid`、`bits_paddr_0` 和允许属性返回结果，PMP 在候选消费沿给允许电平。
    expected: >-
      外部映射的物理页基址加每个原输入自己的页内偏移得到独立物理行，同页多项不共享偏移。异 VA 同 PA 仍保留输入账本身份。直接使用返回 PA 低位、只更新请求行或按最新请求匹配会给出错误最小样本。
    oracle: >-
      O-CDP-MAPPING、O-CDP-HISTORY。4 KiB 页和 64 字节行用于受控样本；48/42 位裁剪、多项复用和消费相位属 CP-CDP-TLB-RESULT-PMP 候选。
    completion: >-
      逐笔联结公开请求接受、响应、后续 PMP/内部物理有效位和 L2 消费，用可放行的过滤历史核对物理行。每个响应最终归为更新、抑制、重试或观察不足；检查异页无误配、物理槽复用身份清晰，屏蔽项无成功外发。
    status: active
  - id: SC-CDP-TLB-PROTECT
    requirement: R-CDP-TLB-RESULT-PMP
    stimulus: >-
      对相同已接受页和映射先给清洁成功，再分别只置 `io_tlbReq_resp_bits_excp_0_{gpf,pf,af}_ld` 一位、PBMT 1/2 或 `io_tlbReq_pmp_resp_{ld,mmio}` 一位。TLB 在候选响应沿送字段，PMP 给前拍允许/当前拒绝及反向属性；用另一页干净响应验证身份不受污染。
    expected: >-
      候选中任一单阻断项不使物理成功、不交 L2，干净对照仍可交接。忽略任一异常或误采前拍 PMP 会反转目标与对照。并列异常优先级、PBMT 保留编码及实际系统消费相位保持 gap/open。
    oracle: >-
      O-CDP-EVENT、O-CDP-HISTORY、O-CDP-MAPPING、O-CDP-ISOLATION。只改一字段形成独立对照；阻断规则和消费相位来自 CP-CDP-TLB-RESULT-PMP 候选。
    completion: >-
      保存请求、响应和 PMP 消费沿的同基快照，核对内部项形成独立物理行或有据丢弃；后续干净身份必须实际 `io_pftReq_valid && io_pftReq_ready` 才结清。抑制身份无成功外发且不失效异页，未执行相位对照保持未证明。
    status: active
  - id: SC-CDP-L2-FILTER
    requirement: R-CDP-L2-RESULT
    stimulus: >-
      以 L2 训练和外部 TLB 映射建立同组异标签及同标签不同偏移的可区分过滤历史。由 SentUnit 发查询，分别建立有效标签 miss、命中计数 2 和命中计数 3，L2 接收端令 `io_pftReq_ready=1`。使用同 PA 异 VA 时保存两个内部身份。
    expected: >-
      候选中前两种可形成提议并移交，命中计数 3 回收且不外发。删除有效位或标签比较、取错组内计数，会让相邻通过/抑制相反。实际握手时按独立映射核对物理行和候选深度；固定旁带值只是候选编码。
    oracle: >-
      O-CDP-EVENT、O-CDP-HISTORY、O-CDP-MAPPING。计数门槛、n+1/n+2 相位以及固定 vaddr/needT/source/pfSource 值来自 CP-CDP-L2-RESULT 候选，编码另由 R-CDP-ENCODING 承接。
    completion: >-
      记录查询接受、响应实际消费、后续公开 valid/ready/七项字段及内部回收。放行身份只在 `io_pftReq_valid && io_pftReq_ready` 上升沿交给 L2；抑制身份必须见有据回收且无握手，禁止重复外发或错释放无关项。缓存填充交父层。
    status: active
  - id: SC-CDP-L2-STALL
    requirement: R-CDP-L2-RESULT
    stimulus: >-
      已翻译 A、B 使用不同物理行与内部身份，均经可放行查询。L2 在 A 首次提议时拉低 `io_pftReq_ready`，制造相邻 B 竞争及稍后 ready 恢复；用相同历史首次即 ready 作对照，另安排被过滤抑制项检查其回收独立于 ready。
    expected: >-
      低 ready 时可看到候选提议但不构成接受。候选结果级可撤回或换笔，A 的活跃项可再竞争；只有真实握手才退休通过项。用 valid 记账会早退休或重复，假定输出恒保持会误认 B 身份。系统停顿容忍仍由 OPEN-PROTOCOL 承接。
    oracle: >-
      O-CDP-EVENT、O-CDP-HISTORY、O-CDP-MAPPING。低 ready 语境限受控模型；结果级推进和换笔来自 CP-CDP-L2-RESULT 候选。
    completion: >-
      逐沿保存两路候选的查询与结果身份、结果级有效位、在途标记、内部释放、公开全部有效字段和 L2 握手。实际握手与过滤回收分别结束义务；未接受通过项留在账本，并记录后继真实再竞争，不能以窗口到期视为取消。
    status: active
  - id: SC-CDP-SRAM-ACCESS
    requirement: R-CDP-SRAM-ACCESS
    stimulus: >-
      在根复位和释放后 64 个静默沿进入测试隔离窗口。通过 bank 0 的 `boreChildrenBd_bore_*` 在 row 9 以独立 UID、`selectedOH=1`、`ram_hold=0` 和 `wmask=4'hF` 写已知 100 位字，随后于上升沿 n 用同址新 UID 发 `re=1` 读。
    expected: >-
      沿前采样确认写和读有效及坐标。n+1 沿后的首个对应读回为输入常量完整字 `0xA1234567890ABCDEF01234567`；读沿 n 仍可能看到旧寄存值。无新读触发时旧 rdata 不结清读义务。
    oracle: >-
      O-CDP-STORE。完整字由显式写入常量给出；地址选择和读回相位使用 CP-CDP-SRAM-ACCESS 候选刻画，真实 DFT/宏行为未证。
    completion: >-
      写 UID 记录真实写，读 UID 在 n 建立待响应义务，在 n+1 比较后结清。核对连续原生沿、无未结义务和两个静默尾沿；物理宏和旁带行为留给 OPEN-DFT。
    status: active
  - id: SC-CDP-SRAM-MASK
    requirement: R-CDP-SRAM-ACCESS
    stimulus: >-
      DFT 访问源在功能隔离且初始化完成的窗口，对三组 `boreChildrenBd_bore{,_1,_2}` 置 `ack=1`。每 bank 先以 `we=1,wmask=4'hF` 写已知整字，再用单个和交错掩码写可区分新字；给 `addr` 与 `addr_rd` 不同值，并在 0/63 及邻行布置独立已知字。`re` 与 `we` 分拍。
    expected: >-
      按外部写史对 25/64/64 位四片段独立合并。候选选择 `addr_rd[5:0]`，错误使用 `addr`、交换 bank 或忽略掩码会改变完整读回或邻行。每个 bank 只读回本坐标，未选行和 bank 的目标片段保持。
    oracle: >-
      O-CDP-STORE、O-CDP-ISOLATION。地址选择、bank 角色和 n/n+1 相位来自 CP-CDP-SRAM-ACCESS 候选，物理宏未证。
    completion: >-
      记录上升沿写地址、掩码、写模式及分 bank 实际写；显式读在 n 捕获地址和触发，n+1 后采三组 `rdata`。逐坐标比较受影响字、邻行和未选 bank；`ack` 只是输入选择，不作为控制器完成回执。
    status: active
  - id: SC-CDP-SRAM-SELECT-HOLD
    requirement: R-CDP-SRAM-ACCESS
    stimulus: >-
      对同一模型写提议分别组合 `selectedOH=0/1` 与 `sigFromSrams_bore{,_1,_2}_ram_hold=1/0`，先填内容再尝试改变。退出测试窗口使 `ack=0`、hold=0 后，由已知 L2 训练和发送历史产生功能写请求与读重合；用无新读和一次有效功能读作对照。
    expected: >-
      候选是未选择使实际掩码为零、hold 阻止写；功能写请求可优先，功能读在允许相位更新读回。只按写 valid 记修改、读触发前取值或把任何 rdata 变化归给测试读都会误判。功能与测试访问不同时生效的边界另列。
    oracle: >-
      O-CDP-STORE、O-CDP-EVENT、O-CDP-ISOLATION。选择、hold、实际掩码和读写竞合关系来自 CP-CDP-SRAM-ACCESS 候选；不扩展到物理 DFT。
    completion: >-
      记录每拍 selectedOH、hold、实际写掩码、功能读写接受和读回相位。前后显式读核对旧/新字，未选 bank 与其他行保持；功能读写竞争以独立写史和真实接受结清，阻塞请求只能按后继再试或未决处置。
    status: active
  - id: SC-CDP-RESET-LOCAL
    requirement: R-CDP-RESET-LOCAL
    stimulus: >-
      系统在主 clock 运行中驱动高有效 `reset`。先空闲复位，再在已有检测/训练队头和已接受旧 TLB 请求时复位，并保持旧响应静默作隔离对照。释放后待初始化窗口过去，由 L2 建立不同身份的新候选并提供匹配 TLB 响应。
    expected: >-
      有定义的有效状态被清除，并与残留 payload 区分；受控静默试验中旧历史不能作为新项目外发。只比较 payload 为零或用新请求覆盖旧账会漏错。旧对端是否取消、何时重送仍属系统合同。
    oracle: >-
      O-CDP-EVENT、O-CDP-HISTORY、O-CDP-ISOLATION。本地清除和部分流水退出相位来自 CP-CDP-RESET-LOCAL 候选，不推定系统 epoch。
    completion: >-
      对齐 reset 生效/释放、主时钟沿、各队列逻辑有效、TLB/L2 有效与握手、过滤响应 valid 和内部检测/VPN 流水活动。每个旧代身份归为清除、受控静默未决或有据取消，新代以不同身份真实走通；缺少系统规则时保持 OPEN。
    status: active
  - id: SC-CDP-RESET-SWEEP
    requirement: R-CDP-RESET-LOCAL
    stimulus: >-
      先在隔离模型经 `boreChildrenBd_bore{,_1,_2}_*` 将 64 个元数据行预写为彼此可区分的非零字，并对两个计数 bank 的首尾及中间行写哨兵，然后退出测试。系统复位后在释放后的完整扫表窗保持 `_ack=0`、`ram_hold=0`，记录首、中、末沿和第一读窗；仅在旁路诊断中对一个已知行令元数据 hold 为高，作为控制进度与实际清零分离对照。
    expected: >-
      候选控制在最后地址 63 后退出；正常窗口 0 到 63 每行应实际形成全 way 零写，两个计数 bank 不承担全阵扫零。hold 对照仍可退出控制但缺该行真写。只看控制退出、只查首行或把计数 bank 也当清零都会漏错。
    oracle: >-
      O-CDP-STORE、O-CDP-ISOLATION。外部非零预写和显式读回使清零可被独立区分；候选扫表规则来自 CP-CDP-RESET-LOCAL，非默认旁带合法性未证。
    completion: >-
      逐沿记录扫表控制、阵列读写字、地址、掩码和数据，再回到明确隔离窗口显式读回所有 64 行及计数哨兵。分别结清控制退出、最后一行真实写和后继功能读恢复；hold 探针只证明该行未被误记为清零，不关闭 OPEN-DFT/OPEN-RESET。
    status: active
  - id: SC-CDP-RESET-READ-RESUME
    requirement: R-CDP-RESET-LOCAL
    stimulus: >-
      在正常清扫窗尾部通过 L2 `io_filterTrain_*` 产生训练查询并保持训练写 valid 低，在不同重复试验中标记末组和另一组。最后一个清扫写沿前提出查询，与退出后同类功能读作对照；只通过真实端口建立请求，若目标边界未实际提出则记缺前态。
    expected: >-
      控制退出和最后写不能同时充当读接受；候选恢复以元数据与两个计数 bank 均 ready 且无训练写后真实握手体现。正确清扫后旧元数据无效，旧计数残留不能独立造成有效命中。把 release reset、扫完计数或 rdata 残留当恢复会提前结账。
    oracle: >-
      O-CDP-EVENT、O-CDP-HISTORY、O-CDP-STORE。扫表读阻塞与恢复相位为 CP-CDP-RESET-LOCAL 和 CP-CDP-FILTER-QUERY 候选；系统最早生产许可由 OPEN-RESET 决定。
    completion: >-
      在第 63 行写沿前后记录功能 bank ready、真实查询接受、过滤响应 valid/数据和实际消费者采样，核对首个允许握手的有效接受及下一消费沿。禁止扫表期伪响应、残留元数据命中和把测试读当功能恢复。
    status: active
  - id: SC-CDP-PREDICT-POLICY
    requirement: R-CDP-DETECT-SLOTS
    stimulus: >-
      待预测设计和 L2 生产者交付合同后，通过 `io_l2DetectTriggers_*` 与 `io_vpnTrain_*` 提供可达高位、对齐边界和冷/热对照，以 DetectPipeline 的真实 s3 候选核对。
    expected: >-
      由独立协议和预测策略确定槽语义、资格、地址规则和深度，再与度数提交及 TLB 请求逐项关联。
    oracle: >-
      待当前版本预测、架构与 L2 入口合同。现有 RTL、旧规格和同源向量只用于定位，不能自证。
    completion: >-
      绑定原始字节、组合查回和真实候选后验证可达对照，结清每个被抑制或提交槽；取得独立依据前保持 deferred/open。
    status: deferred
    reason: >-
      预测设计和 L2 生产者负责人需要提供可核验的槽、深度及真实生产编码策略；当前无可引用独立规则。
  - id: SC-CDP-VPN-POLICY
    requirement: R-CDP-VPN-STATE
    stimulus: >-
      待合同确定后，由 L2 VPN 生产者在 `io_vpnTrain_*` 建立同索引异标签溢出和刷新历史，再由检测与训练查询端口读取 VPN 状态。
    expected: >-
      由独立策略给出热度、覆盖或重送、冲突键、牺牲 way 和刷新义务，并与实际写及组合查回逐项比较。
    oracle: >-
      OPEN-ENCODING 及 VPN 设计合同；当前 RTL 和旧运行中的 UNCERTAIN 节点不构成独立答案。
    completion: >-
      在普通、刷新和恢复沿取得实际写及组合查回，补齐错误算法对照后关闭；当前状态保持 deferred/open。
    status: deferred
    reason: >-
      VPN 设计负责人需确认冲突、刷新、热度、替换和进度策略；验证侧随后执行阈值相邻及异/同标签复验。
  - id: SC-CDP-FILTER-POLICY
    requirement: R-CDP-FILTER-TRAIN
    stimulus: >-
      待确认合法需求/驱逐生产组合后，通过 `io_filterTrain_*` 产生跨组、跨偏移和相同过滤键的可区分事件，并关联通过滤表的后续查询。
    expected: >-
      由独立过滤策略给出标签身份、合法分配、计数更新、饱和与抑制，并与三 bank 实际写和 L2 接受比较。
    oracle: >-
      OPEN-ENCODING 及当前过滤设计和 L2 消费合同；当前压缩、初值、替换和门槛只作实现候选。
    completion: >-
      取得同轮完整写、消费和回收记录，并对策略单变量错误对照验证；独立依据缺失时不得关闭。
    status: deferred
    reason: >-
      过滤设计与 L2 负责人需提供独立作用域和计数策略；验证侧随后完成正反键和完整写读对账。
  - id: SC-CDP-INGRESS-DOMAIN
    requirement: R-CDP-INGRESS-DOMAIN
    stimulus: >-
      由当前 L2 producer 在 `io_l2DetectTriggers_*_valid`、`io_vpnTrain_valid`、`io_filterTrain_valid` 提供已认可的许可、峰值和 enable 历史，包含满沿前后可区分的旧、新项。
    expected: >-
      待合同定义合法发射的内部接受、允许丢弃或上游重送；尝试、物理写、逻辑提交和出队必须保持四种不同事件。
    oracle: >-
      OPEN-INGRESS 与 OPEN-BASELINE；缺当前生产者合同和父实例绑定。
    completion: >-
      取得生产发射、分支提交和各消费者接受的同一时基记录，逐项结清合法发射；没有合同和父实例证据时保持 OPEN。
    status: deferred
    reason: >-
      L2 生产者和集成负责人需提供准入、突发、enable、丢失/重试约束和父实例连接。
  - id: SC-CDP-ENCODING
    requirement: R-CDP-ENCODING
    stimulus: >-
      取得合同后，由 L2 生产者在检测和训练端口送同低位异高位、不同模式、对齐边界、候选别名和已定义编码；TLB/L2 对端按自身端口宽度关联对应地址和属性。
    expected: >-
      逐字段依独立类型与编码核对，确认训练字段裁剪以及 `io_pftReq_bits_vaddr/needT/source/pfSource` 的消费语义；不可观察或未连接字段保留 gap。
    oracle: >-
      OPEN-ENCODING 与 OPEN-BASELINE；需当前配置的真实生产者编码、字段重组规则和消费者读取。
    completion: >-
      取得生产字段、当前接口导出和真实消费者读取记录，对每个要求语义做零值/非零或可区分标签对照；缺独立依据时保持 OPEN。
    status: deferred
    reason: >-
      架构及接口负责人需提供当前独立编码、地址域、保留值和消费者合同。
  - id: SC-CDP-PEER-TIMING
    requirement: R-CDP-PEER-TIMING
    stimulus: >-
      在当前父实例按其合同采集连续 TLB/PMP/L2 请求、停顿、miss、异常、同页并存和取消窗口：由生产者在 `io_tlbReq_req_ready` 与 `io_pftReq_ready` 施加合法停顿，在 `io_tlbReq_resp_*` 和 `io_tlbReq_pmp_resp_*` 提供窗口内响应。另由四路检测/度数持续积压制造多 lane 仲裁竞争，并由训练与发送两方同时提出过滤查询；在每个上升沿保持所有待决身份。
    expected: >-
      由 TLB/PMP、L2 与仲裁合同确定页/尝试配对、保护生效沿、重试次数、允许取消、L2 停顿推进、内部仲裁优先级、公平性与等待上界。相邻不同页/属性/分支必须能区别错拍和错配；本地轮转现象不得证明无饥饿或进度。
    oracle: >-
      OPEN-PROTOCOL、OPEN-BASELINE；内部公平性还需当前仲裁接口负责人提供独立公平/有界等待合同。现有固定相位和轮转只作候选观察。
    completion: >-
      以父实例时基对齐全部请求接受、响应、内部真实授予和消费，逐笔确认取消或向消费者移交；对每个过滤竞争和四路度数积压记录授予序列、每项等待时长及未决身份。缺少响应关联、期限或公平性合同时只记录观察不足并保持 OPEN。
    status: deferred
    reason: >-
      TLB/PMP、L2、集成及内部仲裁负责人需提供当前协议、恢复/等待时限、公平性规则和同版本父层波形。
  - id: SC-CDP-RESET-EPOCH
    requirement: R-CDP-RESET-EPOCH
    stimulus: >-
      取得系统协议后，在旧请求已被 TLB 接受且本地有在途状态时由系统置高 `reset`；在允许边界注入带可区分新旧历史的合法对端响应，从 L2 建立新一代请求，并驱动过滤两方第一次竞争作为对照。
    expected: >-
      按独立系统合同确定旧义务取消、重送或清空，新请求允许生效及首竞争边界，能够区分残留有效和真实新事务；无跨代 ID 时不得猜测归属。
    oracle: >-
      OPEN-RESET 与 OPEN-BASELINE；本层无 epoch、取消回执或完成 ID，需要独立复位协议和带对端身份的同一时基记录。
    completion: >-
      旧响应必须受控或按合同结清，不能污染新代；新代首笔握手、首次竞争和恢复推进逐项对账。用空闲复位、在途复位和静默旧响应三组对照，合同缺失时保持 OPEN。
    status: deferred
    reason: >-
      集成方需提供复位生效、旧对端排空与重送窗口、首次竞争规则及父层波形。
  - id: SC-CDP-DFT-DOMAIN
    requirement: R-CDP-DFT-DOMAIN
    stimulus: >-
      由 DFT 控制器和存储集成侧在合同确定后，经 `boreChildrenBd_bore{,_1,_2}_*` 与 `sigFromSrams_bore{,_1,_2}_*` 执行允许的模式切换、潜在功能重叠、旁路、hold 和物理访问序列，并建立未选宏/窗口对照。
    expected: >-
      按适用宏和控制器时序核对真实选择、写入、副作用、完整读回和控制器终态；模型 `ack` 或历史读回不等于物理宏完成。
    oracle: >-
      OPEN-DFT 与 OPEN-BASELINE；缺控制器协议、物理宏规格和版本匹配连接。
    completion: >-
      在适用物理层记录选中、有效时钟、掩码、数据、旁带及控制器完成，核对模式切换期间未选结构和功能流量按合同处置；缺物理证据时保持 OPEN。
    status: deferred
    reason: >-
      DFT/存储负责人需提供宏规格和控制器序列，集成负责人需提供当前版本连线和端到端波形。
  - id: SC-CDP-L2-FILL-SCOPE
    requirement: R-CDP-PEER-TIMING
    stimulus: >-
      本层场景结束于 L2 在 `io_pftReq_valid && io_pftReq_ready` 上升沿接受真实请求；父层 L2 在其下游接口调度缓存访问和填充历史。
    expected: >-
      本 DUT 只承担请求移交；缓存访问、填充或端到端完成由 L2 的独立握手和数据检查建立。
    oracle: >-
      O-CDP-EVENT 只证明本层握手与字段快照；完整正确性依据由父层 L2 合同提供。
    completion: >-
      本层核对移交和本层在途义务，无填充回执；后续缓存和内存义务移交 L2/集成验证。
    status: out-of-domain
    reason: >-
      顶层无填充完成口，架构行为属于 L2/集成验证，不能用 L2 边界接受替代其完成。
```

## 场景矩阵一致性复核

结构化矩阵共有 35 个唯一场景：26 个 `active`、8 个 `deferred`、1 个 `out-of-domain`。`SC-CDP-TRAIN-FIFO` 另有一个 `na` 结果域，表示公开入口没有 ready 回执，不表示该场景无功能行为。`behavior_matrix` 只使用 `planned`、`gap`、`na`、`out-of-domain`，后三类均给出非空 reason；没有把计划写成 PASS，也没有虚构本轮运行节点。

8 个行为组、20 条 requirement 和 20 个 checkpoint 均双向关联。每条 requirement 至少有一个 active 场景；5 条 open requirement 的 active 场景只建立事件、身份和不变量对账，其缺失独立合同的策略、编码、协议、复位和 DFT 面向仍由带理由的 deferred 场景与 OPEN 项承接。当前 `tests/` 中 26 个 active 场景标记与上表逐项对应；覆盖实现引用的 deferred/na/out-of-domain 场景 ID 也全部存在，关联自检只证明资料一致，不证明硬件行为已经通过。

## 阶段 14 动态证据边界

本节保留旧测试中 `#阶段-14-动态证据边界` 的引用锚点，但内容改为本轮计划与历史边界。补入的测试/checker/coverage 实现已做静态对照，尚未在本轮 `public-9b0eeb0a5` 构建上执行；任何后续 `RunToffee` 收据必须绑定新构建、新 seed 和新结果目录，旧 112 PASS 与 2 UNCERTAIN 都不能满足本轮门槛。

| 场景组 | 当前实现节点对应（待本轮执行） | 独立比较与完成重点 | 仍需保留的缺口 |
| --- | --- | --- | --- |
| DETECT-GATE、DETECT-CAPACITY | `tests/test_ingress.py` 中同名场景标记。 | 由 L2 顶层检测端口构造候选、满和关使能前态；核对尝试、物理写、逻辑提交、真实出队和原字节半行，拒绝/部分写不进入消费账。 | 合法生产突发、丢弃/重送及系统满时策略仍由 `SC-CDP-INGRESS-DOMAIN`。 |
| TRAIN-FIFO、TRAIN-FULL | `tests/test_ingress.py` 中同名场景标记。 | 两路 `io_vpnTrain_valid`/`io_filterTrain_valid` 分别以实际 do_enq/do_deq 和消费者载荷结清；满与出队同拍保持分支隔离。 | ready 响应域为 na；两路完整合法满压仍受 ingress 合同限制。 |
| DETECT-SLOTS、DEGREE-CAPACITY、DEGREE-ARB | `tests/test_prediction.py` 中同名场景标记。 | 从原始 512 位字节独立拆槽，记录热 VPN 历史、s1/s2/s3、分支步长、写指针、真实授予和消费者身份；授予只结清真实移除项。 | 地址/深度独立政策为 gap；多 lane 公平性和等待上界改由 PEER-TIMING 的单列 gap 承接。 |
| VPN-CONFLICT、VPN-REFRESH | `tests/test_vpn.py` 中同名场景标记。 | 逐 UID 跟踪冲突、提议、实际写、刷新覆盖和四个组合读端口，使用原始输入字节和固定测试历史区分错键、错拍和新子项。 | 保留旧两个 UNCERTAIN 节点；折叠、替换、热度与刷新策略仍需 `SC-CDP-VPN-POLICY` 和独立编码。 |
| FILTER-TRAIN、FILTER-QUERY-OWNER/WRITE/SWEEP | `tests/test_filter.py` 中同名场景标记。 | 从 L2 训练与真实发送历史建立共享查询，逐拍对齐双方握手、当前/寄存归属、三 bank ready/write、返回数据及实际消费；阻塞与上笔返回分开。 | 完整策略、响应优先级、系统早期复位许可及全部训练/发送排列仍保留 gap。 |
| SEND-ALLOC、TLB-REQUEST、TLB-RETRY、TLB-MAP、TLB-PROTECT | `tests/test_translation.py` 与 `tests/test_parent_retry.py` 的对应场景标记。 | 由检测/度数和外部 TLB/PMP 输入建立合法前态；按真实握手、输入映射和独立物理行算术比较请求、重试取消、响应消费、L2 交接及异页隔离。 | 完整满/释放同拍、多异页并发、同时同 PA 异 VA、外部协议/进度和真实系统相位仍为 gap/open。 |
| L2-FILTER、L2-STALL | `tests/test_l2.py` 及相关翻译组合测试的对应场景标记。 | 用同组异标签、计数 2/3 和 ready 停顿形成可区分终局；实际握手才结清通过项，抑制项需独立回收证据，停顿项保留再竞争身份。 | 固定旁带编码与停顿容忍需 `SC-CDP-ENCODING`、`SC-CDP-PEER-TIMING`，缓存填充为 out-of-domain。 |
| SRAM-ACCESS、SRAM-MASK、SRAM-SELECT-HOLD、RESET-LOCAL/SWEEP/READ-RESUME | `tests/test_api.py` 与 `tests/test_storage_reset.py` 的对应场景标记。 | 从真实测试口构造已知写史，在隔离窗口比较整字/掩码读回；记录 64 次清扫写、控制退出、最后行和首个功能读，按独立 bank/行/片段账本完成。 | 全局功能读/MBIST 寄存器交互、完整旁带、hold 合法性和物理宏 DFT 仍未证明；系统跨代复位由 `SC-CDP-RESET-EPOCH`。 |

后续运行只能在本轮新基线和新结果目录生成受管构建、冒烟、定向、稳定全量及覆盖证据。门禁仍为原始行覆盖率严格大于 60%、原生行/分支/翻转至少 99%/99%/90%、正权重功能目标 100% 和必验场景缺口审阅；不得降低目标、删分箱、扩大豁免或用 DUT 自证。最终报告必须列出实际测过的 nodeid、通过/失败/UNCERTAIN/未执行范围及测试记录位置，并把软件复验报告与硬件验收结论分开。
