# SinkC 验证规格

统一任务名为 `l2/sink_c`。适用对象为 `public-292ba8ef6 / DefaultConfig` 的三文件闭包，
原生 top `SinkC`。按[批准的叶级合同](../design/sink_c.md#leaf-acceptance-contract)，
当前结构化范围为 7 个行为组、12 条要求、13 个检查点和 22 个活跃场景。
原 20 条要求、21 个检查点及非活跃场景保留追溯；八项父级义务仍为 OPEN。
`active/planned` 标识纳入叶口比较的范围，实际证据见[当前仓库验收](#当前仓库验收)。
`deferred/gap` 保留独立语义、合法域或观察义务。`out-of-domain` 为系统承接的责任。
[设计规格](../design/sink_c.md) · [交付清单](../../../manifest/sink-c-ucagent-v2.json)

## 事务、身份和采样

| 驱动者与接口 | 生效和接收者 | 取样与账本 |
|---|---|---|
| C 发送方驱动 `io_c_valid` 和 `io_c_bits_{opcode,param,size,source,address,data,corrupt}`，分别为 3/3/3/8/48/256/1 位 payload。下文用 `C` 指这整组输入和 `io_c_ready`。 | C 发送方读取组合 `io_c_ready`，SinkC 在上升沿 C 的 `valid && ready` 时接受。受阻时驱动者保持 valid 与整拍输入。在同一事务内保持控制字段一致，插空时给 valid=0。 | `N−` 表示上升沿 N 前组合稳定快照，`N+` 表示该沿更新后稳定快照。N+ 的 ready 供下一沿使用。数据一拍 256 bit（32 byte），两拍 512 bit（64 byte）。`size` 是 3 位编码，其生产者单位及地址对齐待合同确认。 |
| 任务目标驱动 `io_task_ready`。下文用 `T` 指 `io_task_valid/ready` 和 98 个 `io_task_bits_*` 字段。 | SinkC 根据存量描述符组合给 valid/payload，目标在 E− 的 `valid && ready` 对应上升沿 E 接受。`ready=0` 可保持多沿，等待中的选中项可随新候选变动。 | 每沿对齐 C/T，记录等待和空候选。仅握手消耗 UID。目标在 E− 比 `bufIdx`、源字段及其他 payload。任务全部字段和宽度见设计规格 `CP-SC-FIELDS` 字段表。 |
| MSHR 状态提供方驱动 `io_msInfo_{0..15}_{valid,bits_blockRefill,bits_set,bits_reqTag}`（每路 1/1/10/30 位）。下文用 `M` 指全 16 路。 | 状态为实时电平，无独立握手，SinkC 在 T 接受沿 E 使用 E− 的稳定输入。 | 默认全路 valid=0，定向例明确置位及键。每个沿前留全路快照，E 后同周期变化须在下一沿前另取样。 |
| 响应消费者与 release 缓冲面对 SinkC 的两组组合输出。 | `io_resp_valid` 对应 `io_resp_set/tag` 和 `io_resp_respInfo_{opcode,param,last,denied,corrupt}`。`io_releaseBufWrite_valid` 对应 `io_releaseBufWrite_bits_data_data[511:0]`。两组均无 ready/ack。 | 监视器在 N− 按当拍有效电平比较，可同拍结清两条叶口通知义务。两个相邻有效拍分别对账。父层实际锁存沿、目的和写提交留合同项。 |
| 读消费者面对 `io_bufResp_data_0/1`（各 256 bit）。refill 缓冲面对 `io_refillBufWrite_valid`、`io_refillBufWrite_bits_id[7:0]` 和 `io_refillBufWrite_bits_data_data[511:0]`。 | 回读从 E 触发，E+1+ 取两半，输出可保持旧值且无 valid/标签。refill 的有效位、ID 和选槽在 E 登记，数据从登记物理槽组合取出。写通知无 ready/ack。 | 每沿 N+ 采 refill valid，连续高按沿计新通知，孤立通知在下个无合格接受的沿后应撤销。E+1+ 的回读仍关联 E 的 UID，即使 E+1− 另有 T。无数据任务无事务数据等值义务。 |
| 系统时钟与复位提供方驱动 `clock/reset`。 | reset 高有效异步断言，静默计划令 C 无效、任务目标不接受、M 无有效。 | 远离上升沿断言，在下一上升沿前等传播稳定。恢复前跨至少一个静默上升沿刷新未直接复位的事件流水。记录代际，单列复位期有效输入诊断。 |

UID 由预置代际和 C 事务序号建立，首末拍以发射计划标注，并用真实接受记录验证。`sourceId` 原样比较，`bufIdx` 是可复用的物理槽，refill `id` 是命中索引编码。预期 slot/UID 按输入排程预先固定。实际 `bufIdx`、`last`、ID 和输出数据只进入比较及差异记录。期望的形成、实际握手、已见响应与已比字段分别记账。某个前置握手或选中项异常时，记录第一差异并标识因此无法到达的后继窗口。尾窗按该场景的定向排程覆盖最后一条待结义务及一个无额外事件窗口，等待预算由设施限定，系统进展界限留任务合同。

## Oracle 来源与适用范围

| 标记 | 来源 | 负责的比较和已知边界 |
|---|---|---|
| O1 输入账本 | 独立于 DUT 生成的 UID、完整 C 输入、首末标记和不同数据图样。预设两半和地址切片样本，驱动后以沿前输入快照核对真正施加的事务。 | 独立支持输入内容、数据归属、透传等值、半拍次序和一一对应检查。接收资格、地址切片语义和相位仍取下述候选规则。 |
| O2 定向排程和固定答案 | 人工预排的 C/T 前史、占用组合、选择次序、释放沿与负控制。对每对样本固定可区分答案。 | 数据/槽/沿对照用常量表和事务账本实现。精确容量/优先级/读窗/复位范围来自当前设计规格对应 `inferred` 项及其原始 RTL 坐标，属于快照刻画。 |
| O3 匹配输入表 | 静态预置的期望 UID 键与发给 M 的 16 路样本表。单命中直接给预期路号，每次只翻转所选条件之一。 | 独立支持数据、键的样本关系和编码对照。匹配四条件、资格、编码宽度和登记相位的适用性取 `SC-REFILL` 候选。MSHR 分配及缓冲语义待确认。 |
| 合同项 | 同版本 C producer、任务目标、地址/元数据、读消费、MSHR、写缓冲和系统复位合同尚未交付。派生设计说明、质量复核及其签名用于身份、静态证据和差异追踪。 | 活跃样本采用稳定、不交织、跨拍一致及受控时钟前史。生产可达性及独立的正确规则未确认部分保留 gap。取得本地适用合同后复核输入域及每条 expected，保留两侧冲突和运行差异。 |

`env/transactions.py` 保存输入向量，`model.py` 和 `env/model.py` 以外部账本和适用规则产生义务，`env/checker.py` 对齐实际 C/T/M 和输出窗口。阶段 10 的入口、来源和固定对照见下文。选择状态在非接受时是否推进仍由定向竞争前史裁定，不在模型里复刻仲裁器。冻结错误 expected 的拒绝只支持比较路径有效，不等于真实 RTL 变异覆盖。

## 行为矩阵和定向交叉

下表以检查点后缀标记类别，省略 `CP-SC-`。场景 ID 在表中省略 `S-SC-`。每格叙明适用结果及场景。`na` 表示该类在本级没有该结果义务，相关接口或对端义务按其他行承接。`planned` 格内的事件与同一行的状态均按下方结构化矩阵读取。各行回链检查点、要求和对应 P/CK，跨组场景共享排程并各自结清所属要求。

| 行为组与类别 | 接受、等待或恢复 | 数据、通知或资源后果 | 未决或出域 |
|---|---|---|---|
| INGRESS `ADMIT/BEAT/STORE`，空到满、持续阻塞、续拍、旁路与空泡 | planned `ADMIT-LEVEL`, `ADMIT-FULL-PATH`, `BEAT-HISTORY` | planned `STORE-HALVES`，最低空槽、首拍只占用及回读归属 | gap `INPUT-CONTRACT`, `SHORT-TASK` |
| TASK `FORM/FIELDS`，旁路和首拍负例、在途登记、错误映射 | planned `FORM-HANDOFF`，无登记或交接一次 | planned `FIELDS-PROJECTION`，业务投影、错误对和常值 | gap `ADDR-CONTRACT`, `META-CONTRACT`, `SAME-DESC` |
| TASK `SELECT/WAIT`，候选资格、竞争到达及背压 | planned `SELECT-ELIGIBILITY`, `SELECT-LOCAL`, `SELECT-GLOBAL`, `WAIT-HISTORY` | na，选中 UID 的读数和 refill 分别由 READ/REFILL 处理 | gap `TASK-CONTRACT` |
| PROBE `PROBE`，非任务类首末拍、错误及有效反例 | na，通知端无接受反馈，C 接受看 INGRESS | planned `PROBE-PROJECTION`，有效及七字段 | gap `ADDR-CONTRACT`, `DELIVERY-CONTRACT` |
| RELEASE `RELEASE`，首末拍与共享暂存 | na，通知端无接受反馈 | planned `RELEASE-PAIR`，静默或末拍双通知 | gap `SHORT-RELEASE`, `INPUT-CONTRACT`, `DELIVERY-CONTRACT` |
| READ `READ/FREE`，流水间隔、满槽释放与复用 | planned `FREE-FULL`, `FREE-OTHER`, `FREE-REUSE`，恢复许可并实际接受 | planned `READ-PIPE` 及复用读回，区分最终数据与资源状态 | gap `OBSERVE-CONTRACT`, `SAME-BEAT` |
| REFILL `REFILL`，实际等待、实时键和条件、连续通知 | na，输入 M 与写通知均无接受握手，T 看 TASK | planned `REFILL-LIVE`, `REFILL-QUAL`, `REFILL-STREAM`，零写、单写及相邻写 | gap `MSHR-CONTRACT`, `MULTI-HIT`, `DELIVERY-CONTRACT` |
| RESET `RESET`，空闲、半包、积压及 E 后 | planned `RESET-QUEUE`, `RESET-HALF`, `RESET-INFLIGHT`，新代际接受 | planned 同三场景，检查异步有效、恢复交接和预定窗口中的数据 | gap `RESET-DRIVEN`, `RESET-CONTRACT`。out-of-domain `SYSTEM-TERMINAL` |

| 区分样本 | 候选观察 | 错误规则下的差异 | 检查位置 |
|---|---|---|---|
| `SELECT-LOCAL` 让高槽在低槽接受时已经待选，或在该沿登记才可见。在两例都重填低槽。另以两组竞争接受他组后再回本组。 | 前两例都进入槽 0/1 共存的前态，分别选 1 和 0。跨组前史依次接收 2、0、3、1，第二次低组接受前有新槽 0。 | 固定最低索引会在前一例及跨组前史返回 0。仅按上次所选轮换会在后一例误选 1。他组接受若重写低组历史，会漏掉低组应优先的槽 1。 | `SELECT` 的 E− UID/槽比较。 |
| `SELECT-GLOBAL` 在复位后直接构造 {0,1,2}，再比较只接受过低组后构造同一候选形状。四槽积压再检双组交替。 | 首个槽分别为 2 与 0。四槽且复位偏好未被接受改变时，出队顺序为 2,0,3,1。 | 始终偏高、FIFO 或每次接受一律翻向对侧至少错一条固定序列。 | `SELECT` 的 T 事件和 `WAIT` 的成对前史比较。 |
| `WAIT-HISTORY` 分别在低组双候选、高低组同时有效时多停一沿，并在有低组偏好记忆的空队列插入 ready=1。 | 恢复后首选分别保持 0、2、0。等待中新候选可能改变有效选择，停顿和空选均产生零接受。 | 用 valid 或 ready 单独推进历史可产生 1、0 或 2 的错误首选。强制保持等待 payload 会漏掉高组候选到达后的选择变化。 | `WAIT` 每沿 valid/ready/UID 及首次恢复接受。 |
| `FREE-FULL` 满槽时持有同一新拍，E 接受带两拍或无拍任务，冻结之后的 T。 | 两例 E− 均不接新拍。无拍例 E+ ready=1，E+1 接受。有拍例 E+1− 仍等，E+1+ ready=1，E+2 才接受。 | 满槽出队旁路会在 E− 提前接受。只清描述符即释放会让有拍例提前一沿。无条件延迟会让无拍例多等一沿。 | `FREE` 同时比较预先安排的 T 身份、四个 ready 窗和真正 C 接受沿。 |
| `FREE-OTHER` 和 `FREE-REUSE` 分别构造同沿写他槽、下一沿写刚释放无拍槽。 | 两组物理数据均归新 UID，两半等值。后一组旧清拍与新首拍可以同沿发生，内部有效优先级单独留 `SAME-BEAT`。 | 禁止同沿物理写会损坏新低半。带拍旧槽清错地址可使 `FREE-FULL` 在 E+1+ 仍满。清拍位与置位的不同优先级可能给出相同最终读值。 | `FREE` 与 `READ` 比公开后果，内部优先级按 `OBSERVE-CONTRACT` 取证。 |
| `READ-PIPE` 先建立已知回读 X，再连续接受数据 A、B。对照插空，另交错无数据任务。 | A 接受沿 E+ 输出仍属先前历史，E+1+ 为 A，E+2+ 为 B。间隔窗可重复已知旧值。 | 立刻取本沿槽、晚一沿、两半互换或用当前 `bufIdx` 给 E+1 配对均可在差异图样上观察到。 | `READ` 用逐 UID 的窗口账本比较。 |
| `REFILL-LIVE` 保持同一待选 7，分别用未命中→命中、命中→未命中到达 E，另在 E+ 后改实时路。 | 命中等待沿无新写。两例的 E+ 分别发写和不发写。E 后改 M 同周期不改已登记的 valid/ID。 | 入队时快照、只看 valid、把 ID 接实时组合，至少错一例。仅路 0 的 ID=0 与无命中由 valid 区分。 | `REFILL` 逐沿比较，`READ` 为两例提供独立数据归属对照。 |
| `RESET-QUEUE/HALF/INFLIGHT` 复用 `source` 和物理槽，换 UID、地址图样及两半。 | 断言后 task/refill valid 清除，静默沿后新代际按候选规则逐项交付。 | 同步清除会晚到下一上升沿。遗留 H、候选、优先级或旧通知会产生错误首末拍、顺序、次数或数据。 | `RESET` 的异步窗、恢复窗口和各 UID 尾账。 |

## 检查点对账

每个结构化场景绑定一条要求。下表按检查点给出负责比较或承接的场景。前两列补回 `BG-SC-` 和 `CP-SC-` 前缀，场景补回 `S-SC-` 前缀。来源 P/CK、物理原文及 RTL 坐标沿设计规格与来源行索引反查。

| 行为组 | 检查点 | 场景 |
|---|---|---|
| INGRESS | ADMIT | ADMIT-LEVEL、ADMIT-FULL-PATH、FREE-FULL |
| INGRESS | BEAT | BEAT-HISTORY、SHORT-TASK、PROBE-PROJECTION 和 RELEASE-PAIR 的首末拍观察 |
| INGRESS | STORE | STORE-HALVES、SHORT-TASK、FREE-REUSE 的物理写入 |
| INGRESS | INPUT-CONTRACT | INPUT-CONTRACT、SHORT-TASK、SHORT-RELEASE |
| TASK | FORM | FORM-HANDOFF、SAME-DESC |
| TASK | FIELDS | FIELDS-PROJECTION |
| TASK | SELECT | SELECT-ELIGIBILITY、SELECT-LOCAL、SELECT-GLOBAL |
| TASK | WAIT | WAIT-HISTORY |
| TASK | TASK-CONTRACT | TASK-CONTRACT |
| TASK、PROBE | ADDR-CONTRACT | ADDR-CONTRACT |
| TASK | META-CONTRACT | META-CONTRACT |
| PROBE | PROBE | PROBE-PROJECTION、RESET-DRIVEN |
| RELEASE | RELEASE | RELEASE-PAIR、SHORT-RELEASE、RESET-DRIVEN |
| READ | READ | READ-PIPE、FREE-REUSE 和 REFILL-LIVE 的数据窗 |
| READ | FREE | FREE-FULL、FREE-OTHER、FREE-REUSE、SAME-BEAT |
| READ、TASK | OBSERVE-CONTRACT | OBSERVE-CONTRACT、SAME-DESC、SAME-BEAT。父层消费转 DELIVERY-CONTRACT |
| REFILL | REFILL | REFILL-LIVE、REFILL-QUAL、REFILL-STREAM、MULTI-HIT |
| REFILL | MSHR-CONTRACT | MSHR-CONTRACT、MULTI-HIT |
| PROBE、RELEASE、REFILL | DELIVERY-CONTRACT | DELIVERY-CONTRACT |
| RESET | RESET | RESET-QUEUE、RESET-HALF、RESET-INFLIGHT、RESET-DRIVEN |
| RESET | RESET-CONTRACT | RESET-CONTRACT、SYSTEM-TERMINAL |

## 参数域、抽样与未决范围

- 小域逐格计划检查。任务 2/3/6/7 与 `corrupt=0/1`，旁路 0/1/4/5 与 `corrupt=0/1`。其中奇数用正常两拍候选，经真实接受产生可用历史。资源占用 0 至 4 依实际填充逐级观察，满槽特例与释放史定向交叉。MSHR 单路 0 至 15 逐路扫，零命中、四条件各自失配、非 7 和无接受独立分箱。错误标志是已导出的 denied/corrupt 字段，专用非法输入应答留 `INPUT-CONTRACT` 的系统裁定。
- 地址、参数、源 ID 和 256 位半拍图样空间很大。每个合法域内的固定字段段宽分别取零、最大值和非对称单比特/多比特样本。控制字段若极值未获合同许可，放入 `INPUT-CONTRACT` 或 `ADDR-CONTRACT` 的定向待证集合。跨注册地址变更时将 tag/set/off 与源字段互相区分。数据用零、全一、高低位走位和互补/固定种子图样，使不同槽、UID、代际及两半大多不相同，另安排槽复用时重用同一 source。先固定所有有判别力的时序及错误交叉，再在合同允许的字段关系内对其余宽数据、地址和 M 路位置做分层或 pairwise 抽样。另保留相同数据的时间序列作为“输出变化即有效”的负控制。随机前史只在已定义生产约束和可记录接受账本内生成，保留 seed/向量和采样窗。
- 奇数 size 5/6 的切换以成对结构样本保留。size 6 作为普通候选两拍，短拍一侧与 size=7 分别保留给 `SHORT-TASK`、`SHORT-RELEASE` 和 `INPUT-CONTRACT`，待生产合同确认后再归合法域。交织、跨拍控制变化、非法编码、地址对齐及遗漏位变化也由 `INPUT-CONTRACT`/`ADDR-CONTRACT` 承接。多命中以及复位中有效输入有独立结构诊断场景。其余尚未证明的合法性与同槽清写、读有效配对及实际消费按对应 gap 追踪。当前父层连接和生成血缘由设计规格 `OPEN-BASELINE-PROVENANCE` 承接，关闭依赖同版本生成及连接材料。运行、覆盖和证明工件由 `OPEN-SINKC-DYNAMIC` 承接。
- 后续覆盖实现同步类别、关键交叉和结果域，正文只维护当前一份合同。以场景和检查点安排 cover group/point/cross。实际到达、比较完成、独立依据及义务结清分别记录。实测节点使用 `@pytest.mark.scenario` 关联。环境与覆盖实现阶段把规格 ID 集合、场景和检查点反向引用、结果格及收集到的节点对账加入 `tests` 自检。当前阶段用规格门禁验证结构并按上表人工核对正误差异。

## 覆盖接线

`env/coverage.py` 由事务 Monitor 每例创建一个 `CoverageSampler`。同一沿的所有端口在 `env/coverage_snapshot.py` 复制到 `Pins`。先驱动并组合稳定，取 N−，再推进一个上升沿并稳定取 N+。探针使用生成端口的 `Imme` 写模式使输入在沿前生效。先把快照交给逐 UID 比较器，再由 Monitor 将同一批快照通过 `consume(scenario, window)` 提交一次。下表中的 `focus`、`prior`、`follow`、`c_pair` 都指向该连续记录的索引，偏移指相邻上升沿。`history` 取自预置排程。`occupancy`、`expected_slot` 和所有配对取自独立输入/接受账本。输出 `last`、`bufIdx`、ID 和数据均不能用来反推预期。多项检查共享快照，派生点不用另一个信号采样器。

每行省略 `S-SC-` 与 `CP-SC-` 前缀。场景作者按下方 `stimulus` 接入 C 发送方、T 目标、M 提供方或系统复位驱动者。环境阶段负责绑定端口及稳定相位，实现关联和分派。比较器与场景阶段负责每行所列比较、禁止副作用和尾窗逐 UID 结清。表中的检查点链接到上方对账表及 [设计规格的检查方案](../design/sink_c.md#检查方案采样和完成义务)。

| 场景 | 激励入口及 Monitor 窗口 | 后续比较器承接 |
| --- | --- | --- |
| ADMIT-LEVEL | C 填槽，T 停，M 零或单路匹配。`focus` 为新 C，记录占用及 M 变体。 | ADMIT 比 N− C ready/握手、同沿 M、受阻稳定及稍后唯一接受。 |
| ADMIT-FULL-PATH | C 填满或首拍占末槽，T 停。`focus` 为续拍、旁路或新拍，`prior` 为续拍的首拍。 | ADMIT 比 N− C 许可，T 比存量与新 UID。旁路通知另按 PROBE/RELEASE 比。 |
| BEAT-HISTORY | C 连续、插空或满槽阻塞。`focus` 为首末拍或首个受阻沿。正常末拍的 `prior` 为首拍。阻塞例的 `follow` 为首次接受，`c_pair` 指同一 UID 的两次接受。 | BEAT 比 N− C、probe valid/last、release valid、T 登记可见及排空。 |
| STORE-HALVES | C 提交不同 L/U，T 停顿或放行低槽。`focus` 为数据 T 接受 E，`c_pair` 为该 UID，`prior` 标记槽 0 接受或影响同一保留 UID 的对照沿。保留 E+1。 | STORE 比 C 许可、T 槽、E+1+ 两半。对照必须触及保留前史并核对资源后果，不能只证明无关任务读值。 |
| FORM-HANDOFF | C 单拍、配对、旁路或无握手，T 按排程可同时收旧项。`focus` 为入口沿，奇数末拍以 `prior` 指首拍，`follow` 为对应新 T 接受。 | FORM 比 C/T N−、N+ 可见性和下一次实接身份。旧新各结一次。 |
| FIELDS-PROJECTION | C 变更地址、主字段和 corrupt，T 停再放行。`focus` 为 T 接受，`prior` 为同 UID 末拍，奇数补 `c_pair`，槽由账本提供。 | FIELDS 比 E− 98 字段全宽。正反图样检查锁存与两类错误分路。 |
| SELECT-ELIGIBILITY | C 空或分开两拍 7，M 匹配/不匹配，T 放行。`focus` 依次为空窗、仅首拍后或登记项实接，`prior` 指首拍，实接补由该首拍起始的 `c_pair`、账本 `expected_slot` 和 E+1。 | SELECT 比 N− T valid/ready、槽和主字段，READ 比 E+1+ 两半。 |
| SELECT-LOCAL | C 填、复用槽，并在接受前或同沿登记竞争项，T 分段放行。`edges` 从第一次影响优先级的排程开始，`focus` 为区分性 T 接受，`follow` 可补最后一次待比较接受。 | SELECT 比各 N− 候选资格、T 槽序和主字段，逐 UID 排空。 |
| SELECT-GLOBAL | C 按预置三槽、单组后补三槽或填四槽，T 放行。窗口同 SELECT-LOCAL，`focus` 为目标组竞争的首次 T 接受。 | SELECT 比复位或单组历史后的首选以及四槽完整序列，用 E− 认领 UID。 |
| WAIT-HISTORY | C/T 重放配对排程，在 `focus` 加入或省去等待，`follow` 指首次区分性实接。新增候选例用 `prior` 指旧选择。 | WAIT 比逐沿 T valid/ready、选中 UID、零接受和恢复顺序。 |
| PROBE-PROJECTION | C 于空/满送旁路或任务、无效对照。`focus` 为当拍，奇数末拍以 `prior` 指首拍，首拍按生产账本标注。 | PROBE 比 N− C、resp valid 及七字段，关联 T 与 release 通知。 |
| RELEASE-PAIR | C 在空/满槽送 5 两拍、间隔空泡或 7 对照，T 停。`focus` 为目标拍，末拍 `prior` 指已接首拍，中间保留空泡。 | RELEASE 比 N− 双通知及完整 512 位，核对无新 T。`test_coverage_native_probe` 只执行空槽连续子集及静默尾窗的传输检查。 |
| READ-PIPE | C 提交 X/A/B，T 连续、插空或交错偶数。`focus` 为目标数据接受，`c_pair` 指其两拍，`other_c_pair` 指旧数据两拍。`prior` 为建立 X 的接受，连续例旧接受为 E−1。保留 E+1/E+2。 | READ 比 E− UID 与 E+ 到 E+2+ 两半窗口，偶数无数据义务。 |
| FREE-FULL | C 满槽保持同一新任务，T 仅 E 放行。`focus` 为 E 的旧 T 接受，连续采至 E+2。 | FREE 比四个 ready 窗与 E+1/E+2 实接时机，核对新旧槽、旧数据及排空。无拍例 E+1 接收后的 ready 随入口内容而定。 |
| FREE-OTHER | C 在 E 写新槽首拍并 E+1 写末拍，T 在 E 收旧槽。`focus` 为 E，`follow` 为新任务接受，保留 E′+1。 | FREE/READ 比 C 许可、两次 T 身份及两 UID 的两半。 |
| FREE-REUSE | C 在 E+1 或 E+2 发新首拍，T 在 E 释放旧无拍槽。`focus` 为 E 的旧 T 接受，`follow` 为新 T 接受 E′，保留 E′+1。 | FREE/READ 比 ready、同槽复用、实际接受及 E′+1+ 两半，内部拍有效留 OBSERVE-CONTRACT。 |
| REFILL-LIVE | C 发 7，T 等待后接受，M 双向切换。`focus` 为等待沿或接受 E，`prior` 指较早命中态窗口，`c_pair` 指该 UID，E+ 额外取 `post_mshr_change`。 | REFILL 比 E− 全 M/T，N+ valid/ID/512 位及扰动后 valid/ID，READ 比 E+1+ 两半。 |
| REFILL-QUAL | C 发 3/7，M 单路、零或单条件失配，T 到 E 放行。`focus` 为 E，`c_pair` 指该 UID，保留 E+1。 | REFILL 比 E− 资格和 E+ valid/ID/数据，READ 比 E+1+ 两半。 |
| REFILL-STREAM | C 发两个不同键的 7，M 置不同路，T 连续接受。`focus` 为首个 E，两次各有 `c_pair`/`other_c_pair`，保留 E+1/E+2。 | REFILL 逐沿比两次 valid/ID/数据和撤销，READ 比各自延一沿两半。 |
| RESET-QUEUE | 系统于空闲或积压断言 reset。`focus` 为断言前最后沿，`async_reset` 为沿间稳定，下一沿静默，`follow` 指新代际最后接受。 | RESET 比异步及静默五项有效/许可，恢复后比 T 顺序、UID 和旧事件隔离。 |
| RESET-HALF | C 接受旧 3 或 5 首拍，系统断言 reset，之后发新一对。窗口同 RESET-QUEUE，`focus` 为断言前最后沿，`prior` 指旧首拍，`c_pair` 指新一对，`follow` 指新 T 接受或 5 的末拍。 | RESET 比静默，恢复按 BEAT/READ 或 RELEASE 比新身份及两半，检查旧事件与尾窗。 |
| RESET-INFLIGHT | C/M 形成旧 refill，E+ 后触发复位，新代际重放零/单命中。`focus` 为旧 E，`async_reset` 为沿间，`follow` 为新 E′，`c_pair` 指新一对，保留 E′+1。 | RESET/REFILL/READ 比旧通知、异步清、恢复新 valid/ID/data 与两半。系统取消和写提交继续开放。 |

每个正式点使用默认 `goal=100`、`weight=1`、`at_least=1` 的 normal bins。已枚举的组合由一个分类值表示。其他点在同次提交收到不匹配任何 bin 的占位值，计数留零，未修改分母。辅助快照测试用 `capture=False`。已有开放检查点只保留场景映射，按原矩阵拥有者与条件关闭。当前追溯自检和探针均无 `scenario` 标记，矩阵场景仍按原状态记录。

## 结构化场景

```yaml
kind: verification
dut: sink_c
behavior_matrix:
  - {scenario: S-SC-ADMIT-LEVEL, outcome: 空到满的准入与 MSHR 无关, status: planned}
  - {scenario: S-SC-ADMIT-FULL-PATH, outcome: 满槽阻塞新拍但接受续拍和旁路, status: planned}
  - {scenario: S-SC-BEAT-HISTORY, outcome: 连续及空泡的末拍与登记时机, status: planned}
  - {scenario: S-SC-STORE-HALVES, outcome: 低空槽与保存槽的两半归属, status: planned}
  - {scenario: S-SC-FORM-HANDOFF, outcome: 合格末拍登记及与旧任务并行, status: planned}
  - {scenario: S-SC-FIELDS-PROJECTION, outcome: 全宽投影与可达错误分路, status: planned}
  - {scenario: S-SC-SELECT-ELIGIBILITY, outcome: 仅描述符参选及单候选交接, status: planned}
  - {scenario: S-SC-SELECT-LOCAL, outcome: 组内选择由实际接受时的竞争决定, status: planned}
  - {scenario: S-SC-SELECT-GLOBAL, outcome: 复位及单双组接受后的组间选择, status: planned}
  - {scenario: S-SC-WAIT-HISTORY, outcome: 等待和空候选零接受及历史保持, status: planned}
  - {scenario: S-SC-PROBE-PROJECTION, outcome: 组合通知及其首末拍和错误分路, status: planned}
  - {scenario: S-SC-RELEASE-PAIR, outcome: 暂存配对拼接和同拍双通知, status: planned}
  - {scenario: S-SC-READ-PIPE, outcome: 连续或间隔接受后的两半回读, status: planned}
  - {scenario: S-SC-FREE-FULL, outcome: 满槽下立即或延期恢复准入, status: planned}
  - {scenario: S-SC-FREE-OTHER, outcome: 非满时写他槽和旧任务释放并行, status: planned}
  - {scenario: S-SC-FREE-REUSE, outcome: 紧邻同槽物理复用和新数据, status: planned}
  - {scenario: S-SC-REFILL-LIVE, outcome: 实时状态双向变化与登记窗, status: planned}
  - {scenario: S-SC-REFILL-QUAL, outcome: 零或单命中与每项条件各自失配, status: planned}
  - {scenario: S-SC-REFILL-STREAM, outcome: 相邻登记写及撤销, status: planned}
  - {scenario: S-SC-RESET-QUEUE, outcome: 空闲和积压的异步清理及恢复, status: planned}
  - {scenario: S-SC-RESET-HALF, outcome: 半包复位后新代际首末拍归属, status: planned}
  - {scenario: S-SC-RESET-INFLIGHT, outcome: 刚接受的本地流水与新代际隔离, status: planned}
scenarios:
  - id: S-SC-ADMIT-LEVEL
    requirement: SC-C-ADMIT
    stimulus: >-
      静默复位后保持 T 停顿，逐个实际接受不同 UID 的单拍 Release，建立占用 0 至 4。C 受阻时持稳原拍。以仅余一槽和满槽重放 ReleaseData 首拍，交叉独立 M 的零/单匹配，恢复后补齐原末拍。
    expected: >-
      占用 0/1/2/3 时准入，占用 4 且无续拍时拒绝。M 匹配对同一入口历史的 ready/接受无影响。
    oracle: 依批准叶级条款及 O1 外部 UID、当拍字段和不同图样，O2 预置槽、实际接受的配对排程和指定比较窗。
    completion: >-
      C 发送方逐个 N− 检查 io_c_ready 并以 C 握手确认接受边界。任务目标随后给 ready=1 排出旧项。
      在第一次有效许可后的上升沿确认受阻拍恰接受一次。7 的两拍子例补齐末拍并按目标握手结清 UID。
      检查尾窗无额外 T。满槽并发释放的精确沿另见 FREE-FULL。
    status: active
  - id: S-SC-ADMIT-FULL-PATH
    requirement: SC-C-ADMIT
    stimulus: >-
      T 停顿，三个单拍 Release 填槽，再接受 ReleaseData 首拍到最后一槽，以同控制和 UID 提交末拍。满槽对照送 ProbeAck 和两拍 ProbeAckData，另持新 Release 到有槽获准。
    expected: >-
      首拍占用也计容量，满槽续拍和旁路可收，新任务等待。旁路不增加或替换 T 候选。
    oracle: 依批准叶级条款及 O1 外部 UID、当拍字段和不同图样，O2 预置槽、实际接受的配对排程和指定比较窗。
    completion: >-
      发送方按每个 N− 的 C ready 及上升沿握手记录续拍、旁路的接受与新拍等待。
      目标恢复后在 T 握手沿比四条旧 UID、bufIdx 及新拍获准后的 UID。旁路通知在 N− 另由 PROBE/RELEASE 场景比较。
    status: active
  - id: S-SC-BEAT-HISTORY
    requirement: SC-C-BEAT
    stimulus: >-
      分别提交相同控制的两拍 ProbeAckData，覆盖相邻与空泡，另用满槽等待和恢复接受的两拍 ReleaseData 守恒比较。Release 单拍和历史 opcode 1/3 计拍探针保留对应的正负对照；后者是投影诊断。
    expected: >-
      正常两拍的首、末标记分别为 0、1；空泡和未接受的 held 首拍不推进历史。ReleaseData 首拍不建任务，ProbeAckData 首拍不写，配对末拍各自完成。
    oracle: 依批准叶级条款及 O1 外部 UID、当拍字段和不同图样，O2 预置槽、实际接受的配对排程和指定比较窗。
    completion: >-
      响应消费者在 N− 比 io_resp_valid 和有效 io_resp_respInfo_last，release 缓冲同窗比 io_releaseBufWrite_valid。
      任务目标比 ReleaseData 首拍后的候选不新增及末拍后的登记，恢复时在 T 握手沿对账 UID。无有效拍窗口无额外通知或登记。
    status: active
  - id: S-SC-STORE-HALVES
    requirement: SC-C-STORE
    stimulus: >-
      T 停顿，使用四槽 ReleaseData 可区分两半和稳定控制。用首拍占后槽、先前低槽释放再续拍的排程保护已保存的槽。旁路、空泡和满槽阻塞为无写对照，原编码/极值分箱另记。
    expected: >-
      ReleaseData 首拍保存预置槽和低半，末拍使用原槽写高半，即使低槽已释放。首拍无描述符，也不以无效负载反推业务数据。
    oracle: 依批准叶级条款及 O1 外部 UID、当拍字段和不同图样，O2 预置槽、实际接受的配对排程和指定比较窗。
    completion: >-
      C 发送方在 N− 比 ready 并核对接受，任务目标在 E− 比有效、bufIdx 和 UID 字段。
      读消费者的叶口监视器在 E+1+ 比 io_bufResp_data_0/1 各全宽。
      对照中保持已有数据任务完整，且不凭无数据任务的输出建立业务数据义务。
    status: active
  - id: S-SC-FORM-HANDOFF
    requirement: SC-TASK-FORM
    stimulus: >-
      发送单拍 Release、配对 ReleaseData，以及 ProbeAck/ProbeAckData、仅接首拍和无握手负窗。旧 Release 停在低槽，与新 ReleaseData 的末拍在他槽登记同沿真实接收，分别给两个 UID。
    expected: >-
      合法末拍真实接受后增加一个描述符，单拍用新槽，两拍沿用原槽。首拍、旁路与未接受零登记。他槽同沿旧 T 不吞新 UID。
    oracle: 依批准叶级条款及 O1 外部 UID、当拍字段和不同图样，O2 预置槽、实际接受的配对排程和指定比较窗。
    completion: >-
      比 C/T 的 N− 与 N+，目标在 T 握手沿比 bufIdx、sourceId 和主字段。记录旧项交接、末拍登记后可见和随后新项实接。
      排空后检查每个合格末拍对应一个 T 接受且无多余 UID。E 同槽冲突另见 SAME-DESC。
    status: active
  - id: S-SC-FIELDS-PROJECTION
    requirement: SC-TASK-FIELDS
    stimulus: >-
      以实际接受的 Release/ReleaseData 末拍改变地址、属性、大小和源 ID，ReleaseData 用正常同块两拍。T 停住旧描述符时驱动另一 UID 的不同输入，再开启目标。原 2/3、非数据错误侧带和极值留作投影诊断。
    expected: >-
      比较真实 T 的完整有效 payload。业务字段按接受末拍投影，channel=4、wayMask=255、bufIdx 为计划槽，ReleaseData 的数据错误映射为 corrupt。其余导出字段继续比对固定投影及诊断，但父级用途和无数据错误生产语义保持 OPEN。
    oracle: 依批准叶级条款及 O1 外部 UID、当拍字段和不同图样，O2 预置槽、实际接受的配对排程和指定比较窗。
    completion: >-
      目标在各 E− 按设计规格逐字比较全 98 个 io_task_bits_* 的宽度和值，并关联 C 末拍。
      每个 UID 在握手时比一次并排空，无效负载不作事务义务。
    status: active
  - id: S-SC-SELECT-ELIGIBILITY
    requirement: SC-TASK-SELECT
    stimulus: >-
      任务目标给 io_task_ready=1。C 发送方从空闲发 7 的 size=6 首拍并停一沿，再发末拍。
      M 提供方对该 C 输入键分别给单路匹配、零匹配，重放相同 C/T 排程。
    expected: >-
      无候选或仅有数据首拍时 T invalid，即使 M 匹配。登记描述符后可参与选择并且两例都交接一次。
    oracle: 依批准叶级条款及 O1 外部事务与图样、O2 预置接受前史和固定的槽、代际或到期窗口。
    completion: >-
      目标比较空、仅首拍、登记后的 N− io_task_valid 和 ready。E− 比 bufIdx 及 set/tag/off/opcode/param/size/sourceId。
      握手后核对无额外任务。读和可能伴随的 refill 另在指定窗口结清。
    status: active
  - id: S-SC-SELECT-LOCAL
    requirement: SC-TASK-SELECT
    stimulus: >-
      以不同 UID 的单拍 Release 建立低组 0/1 与高组 2/3。低元出队时将高元分别安排为已等待、同沿才登记；重填低元后比较两例选择。另覆盖他组真实接受不得推进本组历史。
    expected: >-
      低组 A/B 同时具有槽 0/1 时首选分别为 1/0。高组镜像例的第二次高组接受分别为 3/2。
      跨组重填例在 2、0 之后须先给 3，接着给 1。被选组的过去竞争保留至该组下一次实际接受。
    oracle: 依批准叶级条款及 O1 外部事务与图样、O2 预置接受前史和固定的槽、代际或到期窗口。
    completion: >-
      每个 N− 目标比较 T valid 与实际接受，E− 用 bufIdx 和主字段核对预置选择 UID。
      对重填的同槽新 UID 单独记账，比较首个可区分选择后按排程开放目标直至所有存量逐项交接。
    status: active
  - id: S-SC-SELECT-GLOBAL
    requirement: SC-TASK-SELECT
    stimulus: >-
      以不同 UID 的单拍 Release 建立复位后三候选、先接受孤立低组再建立同形候选与复位后四槽满，随后放行 T。
    expected: 三候选的第一项分别为槽 2 与槽 0。四槽全有效时依次接受槽 2、0、3、1。
    oracle: 依批准叶级条款及 O1 外部事务与图样、O2 预置接受前史和固定的槽、代际或到期窗口。
    completion: >-
      目标在每个 T 握手 E− 比 bufIdx 与 UID 字段，检测双组选择、下一次偏好和无重复。
      冻结前史的停顿窗口无 T 接受，所有入口已登记 UID 在排空账本结清。
    status: active
  - id: S-SC-WAIT-HISTORY
    requirement: SC-TASK-SELECT
    stimulus: >-
      用不同 UID 的单拍 Release 建立低组双候选、复位后双组候选及具有低组偏好的空队列。成对增加或省去稳定的非接受沿，另对照停顿中高组新到达。原 opcode 2 的随机对照保留为投影诊断。
    expected: >-
      所有等待沿和空选沿零接受，复开首次实际接受仍分别为槽 0、2、0。新高组到达可令组合选择从槽 0 变为槽 2。
    oracle: 依批准叶级条款及 O1 外部事务与图样、O2 预置接受前史和固定的槽、代际或到期窗口。
    completion: >-
      目标逐沿 N− 比 io_task_valid/ready 及有效选中项的 bufIdx 和主字段，等待格当沿结零。
      恢复时单独观察真正 E− 选择并在握手排空后逐 UID 对账。如果等待沿意外接受则保留该首差异。
    status: active
  - id: S-SC-PROBE-PROJECTION
    requirement: SC-PROBE
    stimulus: >-
      在空或四槽满且 T 停顿时送单拍 ProbeAck 和同块两拍 ProbeAckData，后者分别相邻或插空。用不同地址、属性和独立负窗检查无效或任务路径。历史 opcode 0/1 与侧带极值仅作投影诊断。
    expected: >-
      正常 ProbeAck/ProbeAckData 的实际有效拍在 N− 发通知，比较当拍地址投影、opcode 和 last，首末拍各自对应。完整的 param/错误位投影继续留记录；任务类和无效拍无通知。
    oracle: 依批准叶级条款及 O1 外部 UID、当拍字段和不同图样，O2 预置槽、实际接受的配对排程和指定比较窗。
    completion: >-
      响应消费者的叶口监视器同一个 N− 比 io_resp_valid 和七个 io_resp_* 字段，按 N 对账。
      同窗核对 C 许可和 T，5 末拍可同时观察 releaseBufWrite_valid。实际接收和身份补足留父层合同。
    status: active
  - id: S-SC-RELEASE-PAIR
    requirement: SC-RELEASE
    stimulus: >-
      目标保持 io_task_ready=0。C 发送方在空及满槽分别发 opcode=5、size=6 的首末拍 L/U，
      C 两拍均 valid=1，控制一致，数据显著不同。在间隔例插入 valid=0 且 data 不同的拍。
      另在有空槽的独立重放中发正常 7，并在目标接受该 UID 后发下一组不同图样的 5。
    expected: >-
      正常 5 两拍均接受，无任务项。首拍和空泡无 release 写，末拍组合 valid 且数据高半 U 低半 L，
      同拍另有 probe 通知。7 的首末拍均无 release 通知。下一组 5 使用本组首拍更新过的低半。非 5 暂存保持的直接对照留 SHORT-RELEASE。
    oracle: 依批准叶级条款及 O1 外部 UID、当拍字段和不同图样，O2 预置槽、实际接受的配对排程和指定比较窗。
    completion: >-
      release 缓冲的叶口监视器在 N− 比 io_releaseBufWrite_valid，若有效则分别全宽比两半。
      同窗比较 io_resp_valid、C 握手和 T 无新增项，逐拍结清一次通知义务及负窗口，父层目的和提交留 DELIVERY-CONTRACT。
    status: active
  - id: S-SC-READ-PIPE
    requirement: SC-READ-DATA
    stimulus: >-
      先真实交接完整 ReleaseData X 建观察前态，再接收两组不同图样的完整 ReleaseData A/B。配对相邻接受、插空与夹入无数据 Release 的排程，各 UID 的两半均由驱动图样给定。
    expected: >-
      若 E 接受 A，E+ 仍为 X，E+1+ 是 A，连续例 E+2+ 是 B。插空例在两个已知数据窗口之间可重复 A。
      偶数任务窗口的数据不赋事务含义，下一数据任务仍按各自接受后一沿比较。
    oracle: 依批准叶级条款及 O1 外部 UID、当拍字段和不同图样，O2 预置槽、实际接受的配对排程和指定比较窗。
    completion: >-
      任务目标在 E− 比有效和 bufIdx/UID，读消费者的叶口监视器在 E+、E+1+ 及必要的间隔窗比 io_bufResp_data_0/1。
      对每个数据 UID 逐沿结清，该沿若另有 T 则另排其回读义务。没有独立读 valid 或消费反馈，配对合同留 OBSERVE-CONTRACT。
    status: active
  - id: S-SC-FREE-FULL
    requirement: SC-READ-FREE
    stimulus: >-
      以批准的单拍 Release 或完整 ReleaseData 建满四槽，分别让预置槽 2 为无拍项或带两拍项。持稳新 Release 到实际接受，旧项只在 E 一次放行，随后停住以观测准入边界。
    expected: >-
      E− 两例均拒绝 C。无拍槽 E+ 释放，E+1 接受新项。带拍槽 E+1− 仍满，E+1+ 才放开而在 E+2 接受。
      新 C 项取刚释放槽 2，其他 UID 无缺失。
    oracle: 依批准叶级条款及 O1 外部事务与图样、O2 预置接受前史和固定的槽、代际或到期窗口。
    completion: >-
      发送方比较 E−、E+、E+1−、E+1+ 的 io_c_ready 和实际 C 接受沿，E− 目标核对旧 T 槽及 UID。
      随后排空，在真实 T 握手比新项 bufIdx 和主字段及其他旧项。带数据旧项的两半在 E+1+ 比较，尾窗核查无额外接受。
    status: active
  - id: S-SC-FREE-OTHER
    requirement: SC-READ-FREE
    stimulus: >-
      旧槽 0 是已配对的 ReleaseData。E 同沿接受旧 T 及另一 ReleaseData 首拍，后者占槽 1；E+1 新末拍和旧槽延迟清理并行，以可区分的两组半拍比较。
    expected: >-
      E− 新首拍获准，旧项按预定槽 0 出队，首拍落槽 1，随后末拍仍写槽 1。
      旧槽的延迟清拍不影响槽 1 的描述符或全宽图样。
    oracle: 依批准叶级条款及 O1 外部事务与图样、O2 预置接受前史和固定的槽、代际或到期窗口。
    completion: >-
      发送方在 E− 与 E+1− 看 C ready 和实际握手。任务目标在 E− 比旧 UID/槽 0 并在后续握手沿比新 UID/槽 1。
      读消费者的叶口监视器在各自接受后一沿比 io_bufResp_data_0/1，并核对没有少登记或多出队。
    status: active
  - id: S-SC-FREE-REUSE
    requirement: SC-READ-FREE
    stimulus: >-
      先建四个单拍 Release 描述符，E 真实接收槽 2。重放三例：E+1 相邻首拍、E+2 延后首拍、E+1 首拍后插空。均完整提交新 ReleaseData 两拍，再补入竞争项至复满并排空。
    expected: >-
      三种前史均需实际接受新首末拍、在槽 2 形成描述符并按预定 T/E+1+ 读到新两半且只完成一次。独立记录相邻清拍窗与延后窗的拍有效差异，补齐占用、复满和尾窗。
    oracle: 依批准叶级条款及 O1 外部事务与图样、O2 预置接受前史和固定的槽、代际或到期窗口。
    completion: >-
      发送方核对 ready 转移和首末拍接受沿，目标开放 T 后在 E′− 比新 UID/槽 2。
      读消费者的叶口监视器在 E′+1+ 比 io_bufResp_data_0/1 并检查无漏或重复。比较相邻、延后与插空三对照的内部 valid 与数据快照，父层消费义务留 SAME-BEAT 交接。
    status: active
  - id: S-SC-REFILL-LIVE
    requirement: SC-REFILL
    stimulus: >-
      C 发送方向 SinkC 提交两拍 7，任务目标保持 io_task_ready=0。M 提供方按外部 UID 的 set/tag 给定前态，
      在入口末拍登记沿分别给零匹配与单路 0 匹配。保持候选等待，随后双向切换至单路 0 与零匹配，
      让后状态稳定到目标开放 ready 的 E−。两例都留出候选有效、匹配有效且 ready=0 的真实等待沿。
      E+ 取样后且下一沿之前，取有写例改到另一匹配路、无写例改到有命中，再比较本周期登记输出。
    expected: >-
      等待沿后无新写。E+ 两例分别是 valid=1 ID=0 数据为原 UID 高低半，及 valid=0。
      E 后同周期 M 改变不回改登记的 valid 和有效 ID。两例都接受任务且 E+1+ 有对应两半。
    oracle: 依批准叶级条款及 O1 输入图样、O2 实接排程、O3 独立指定 lane 与 set/reqTag。
    completion: >-
      任务目标核对实际等待和唯一 T 接受。refill 缓冲的叶口监视器同步保存 N− 的全路 M/T，
      N+ 比 io_refillBufWrite_valid 和有效时 id[7:0]、data_data[511:0]。E 后扰动再采 valid/ID，
      读消费者在 E+1+ 比两个 io_bufResp_data，后续无合格接受时检写撤销。父层写责任留 DELIVERY-CONTRACT。
    status: active
  - id: S-SC-REFILL-QUAL
    requirement: SC-REFILL
    stimulus: >-
      只对配对 ReleaseData 的真实 T 接受启用正常 refill。独立安排零命中与逐路 0 至 15 的单命中，另逐项失配 valid、blockRefill、set、reqTag；匹配但无 T 接受用 REFILL-LIVE 对照。非 7 的额外历史编码用于投影诊断。
    expected: >-
      正常零命中、资格失配和无接受均不写；单命中在 E+ 给该路 8 位 ID 与两半。T 与 E+1+ 回读依外部 UID 完成。MSHR 分配互斥、多命中及消费仍由父级确认。
    oracle: 依批准叶级条款及 O1 输入图样、O2 实接排程、O3 独立指定 lane 与 set/reqTag。
    completion: >-
      目标在 E− 与全路 M 同步比 T 的 valid、bufIdx、主字段和接受。
      refill 缓冲的叶口监视器在 E+ 比 io_refillBufWrite_valid 及有效时完整 bits_id/data_data。
      用读口 E+1+ 确认每个 UID 的数据归属，逐例结清预期写或零写，并检查无重复通知。
    status: active
  - id: S-SC-REFILL-STREAM
    requirement: SC-REFILL
    stimulus: >-
      C 发送方发两个不同键的两拍 7，目标保持 io_task_ready=0 至两项登记，M 提供方给对应不同路的唯一匹配。
      目标随后给 ready 连续两沿接受，再给一沿 ready=0 或空候选。
    expected: >-
      相邻 E 和 E+1 后均可保持 valid=1，各自的 8 位 ID 与 512 位数据归该沿接收的 UID。
      后续无合格接受的沿后 valid=0。
    oracle: 依批准叶级条款及 O1 输入图样、O2 实接排程、O3 独立指定 lane 与 set/reqTag。
    completion: >-
      目标按 E− 和 E+1− 比 T 接受身份，refill 缓冲的叶口监视器逐沿 N+ 比 io_refillBufWrite_valid、
      有效的 bits_id 和 bits_data_data。持续高覆盖两条比较义务，第三沿比较撤销。
      数据分别与输入账本、延后各一沿的读窗口核对，实际写提交留 DELIVERY-CONTRACT。
    status: active
  - id: S-SC-RESET-QUEUE
    requirement: SC-RESET
    stimulus: >-
      分别用空闲、目标停顿四槽积压的前态。积压例在 C 真实接受史中先形成低组偏好，再补足四槽。
      系统驱动者在时钟上升沿之间断言 reset=1，C 发送方将 io_c_valid 拉低，目标保持 io_task_ready=0，M 无效。
      跨静默沿后解除 reset，C 发送方从相同 source 起新代际构造四个可区分任务再由目标放行。
    expected: >-
      异步稳定即 task/refill valid 清且入口可 ready，静默期两组组合通知无效。新代际能重新填四槽，
      复位后的候选调度恢复先高组，出队 2、0、3、1，旧 UID 无新事件。
    oracle: 依批准叶级条款及 O1 外部事务与图样、O2 预置接受前史和固定的槽、代际或到期窗口。
    completion: >-
      系统监视器在下一上升沿前比 io_task_valid、io_refillBufWrite_valid、io_c_ready、io_resp_valid 和 io_releaseBufWrite_valid，
      恢复后发送方核对 C 接受，任务目标按 E− 比 bufIdx 和主字段并排空所有新 UID。旧未交接 UID 仅在本地账本隔离，系统终态另议。
    status: active
  - id: S-SC-RESET-HALF
    requirement: SC-RESET
    stimulus: >-
      分别真实接受 ReleaseData 或 ProbeAckData 的旧首拍，再静默复位，跨一个无 T 接受沿。复位解除后以同 source 不同 UID 和数据提交正常新两拍，另保留对应历史额外编码对照。
    expected: >-
      旧半包在本地取消。恢复的新首拍保持首拍身份，ReleaseData 到第二拍才登记，ProbeAckData 在首拍无 release 写且 last=0，末拍 last=1 且低高半都来自新代际。
    oracle: 依批准叶级条款及 O1 外部事务与图样、O2 预置接受前史和固定的槽、代际或到期窗口。
    completion: >-
      断言传播后比任务/写通知有效，恢复后 C 发送方比实际接受和 io_c_ready。
      任务目标在 E− 比 bufIdx 和新 UID，读侧监视在 E+1+ 比两半。旁路子例 N− 比 io_resp_valid/last、
      io_releaseBufWrite_valid 和有效 data_data 两半。尾窗确认无旧任务或额外写。跨层取消留 RESET-CONTRACT。
    status: active
  - id: S-SC-RESET-INFLIGHT
    requirement: SC-RESET
    stimulus: >-
      C 发送方接受配对的 7，M 提供方给单命中，目标在 E 接受且 E+ 留下登记写样本。
      系统在 E 与 E+1 之间断言 reset=1，C/M 无效、目标不接受，跨静默沿后解除。
      C 发送方复用物理槽 0 和 source，使用新 UID 及不同两半。分别安排新代际零或单命中后令目标接受。
    expected: >-
      E+ 可观察旧通知，断言稳定即清 task/refill valid，无时钟等待。无接受的静默沿刷新延迟清拍事件，
      恢复后以新 UID 履行 T、回读及适用的新写义务。复位期和未配对旧读值无业务含义。
    oracle: 依批准叶级条款及 O1 外部事务与图样、O2 预置接受前史和固定的槽、代际或到期窗口。
    completion: >-
      refill 缓冲的叶口监视器保留旧 E+ valid/id/data，系统监视器在异步传播窗比 io_task_valid、io_refillBufWrite_valid 和 io_c_ready。
      新代目标在 E′− 比 bufIdx 及 UID，读侧 E′+1+ 比 data_0/1，refill 侧 E′+ 比 valid 及有效 id/data。
      保留旧写曾发的记录，后续未预期事件单列，实际消费与取消留 RESET-CONTRACT 和 DELIVERY-CONTRACT。
    status: active
```

## 十五个历史场景及五项静态观察的交接

以下保留原非活跃场景、结果格和关闭条件。它们与独立的叶级结构化场景分开，
不改变其 OPEN 状态。静态候选、已知叶级对照以及父级关闭条件见
[叶级合同的旧 ID 交接](../design/sink_c.md#leaf-acceptance-contract)。

```text
  - {scenario: S-SC-INPUT-CONTRACT, outcome: C 合法域及保持和错误终态, status: gap, reason: C 与 L2 owner 提供版本化 producer 约束和实接记录后裁定}
  - {scenario: S-SC-TASK-CONTRACT, outcome: 停顿和公平及后继任务完成, status: gap, reason: 任务目标提供保持条件与进展界限并补父层采样}
  - {scenario: S-SC-ADDR-CONTRACT, outcome: 地址重拼和响应身份消歧, status: gap, reason: L2 地址与响应和任务 owner 提供独立地址映射并核对当前父层补接}
  - {scenario: S-SC-META-CONTRACT, outcome: 常值适用性与业务元数据交接, status: gap, reason: 任务类型及消费者 owner 提供字段合同和当前读者证据}
  - {scenario: S-SC-OBSERVE-CONTRACT, outcome: 读有效及消费者配对, status: gap, reason: 读消费者提供请求与有效窗配对规则和实际采样证据}
  - {scenario: S-SC-MSHR-CONTRACT, outcome: 合法命中集合与父层 ID 生命周期, status: gap, reason: MSHR 与 refill owner 提供真实分配和目的映射并验证落点}
  - {scenario: S-SC-DELIVERY-CONTRACT, outcome: 三种通知的父层实接与写提交, status: gap, reason: 响应和缓冲 owner 提供目的及采样规则并采集真实提交记录}
  - {scenario: S-SC-RESET-CONTRACT, outcome: 合法断言窗口及在途终态, status: gap, reason: 系统和上下游 owner 提供复位窗口与代际终态规则和实接证据}
  - {scenario: S-SC-SHORT-TASK, outcome: 奇数短任务产生物理写槽与登记槽分叉, status: gap, reason: C producer 和 L2 owner 需裁定短拍合法性及该分叉应有语义}
  - {scenario: S-SC-SHORT-RELEASE, outcome: 无配对 release 读沿前旧低半, status: gap, reason: C producer 和 release owner 需裁定短拍或缺配对输入的处理}
  - {scenario: S-SC-MULTI-HIT, outcome: 多路命中产生 OR 编码, status: gap, reason: MSHR 和 refill owner 需证明唯一性或定义允许的多命中及落点}
  - {scenario: S-SC-RESET-DRIVEN, outcome: 复位期组合通知仍传播, status: gap, reason: 系统和接收侧 owner 需确认复位期输入域和采样屏蔽}
  - {scenario: S-SC-SAME-DESC, outcome: E 同槽描述符清写优先级, status: gap, reason: L2 和 C producer 需证明合法不可达或交付优先级合同和内部或结构证据}
  - {scenario: S-SC-SAME-BEAT, outcome: E+1 同槽延迟清拍和新首拍置位优先级, status: gap, reason: L2 与验证方需核对合法可达性和合同并补拍有效内部证据}
  - {scenario: S-SC-SYSTEM-TERMINAL, outcome: 专用 flush cancel replay 和端到端确认, status: out-of-domain, reason: 叶级无对应端口。系统集成与终端消费者承接并按系统合同取证}
  - id: S-SC-INPUT-CONTRACT
    requirement: OPEN-SINKC-CONTRACT
    stimulus: >-
      取得合同后由发送方以当前配置驱动全部 C port 字段。对候选 opcode/size/param、地址对齐、source 和错误位做允许/禁止成对选择，
      在空满和阻塞前史分别核对同一 UID 的稳定性、两拍归属及生效沿。奇数 size 5/6/7、交织及跨拍变控制先裁定合法性。
    expected: 待 C producer 的允许编码、错误终态、接受与阻塞保持条款定义。现有候选序列仅用于端口比较。
    oracle: 缺同版本协议和 producer 约束。CP-SC-INPUT-CONTRACT 及两条短拍诊断提供追踪线索。
    completion: >-
      发送方和验证方须共同在每个阻塞/接受 N− 比全 C，目标及响应消费者在 T 握手或组合有效窗核对错误字段和关联 UID。
      各受阻项按独立条款对账至接受或许可的终态。
    status: deferred
    reason: C 发送方、总线和 L2 owner 提供版本化能力、编码、对齐、保持、跨拍与错误规则及当前送达证据后裁定。
  - id: S-SC-TASK-CONTRACT
    requirement: SC-OPEN-TASK
    stimulus: >-
      C 发送方提交竞争描述符，任务目标在 io_task_ready 上保持停顿、中途允许新候选加入，再连续开 ready。
      按目标合同选可持续的竞争与最大允许等待前态。
    expected: 待明确 stall 整包保持、可见排序、公平条件、进展上界和目标后继完成时序。
    oracle: 缺当前任务消费者 ready、选中项消费和调度合同，见 CP-SC-TASK-CONTRACT。
    completion: >-
      目标与父层监视逐 N− 比 T 的 valid/ready 和全 payload，按真实握手和后继采样窗逐 UID 检查保持、进展及完成，登记超期或欠账。
    status: deferred
    reason: 任务目标 owner 提供时序合同和父层 ready/接受/后继阶段路径后验证。
  - id: S-SC-ADDR-CONTRACT
    requirement: SC-OPEN-ADDR
    stimulus: >-
      生产合法性确认后，C 发送方驱动相同 task 投影但 addr[7:6] 不同的任务，以及 resp set/tag 相同但低位、source 或 size 不同的旁路事务。
      保留每个 C 真实接受并通过 io_task_ready 安排目标接收。
    expected: 叶口仅有已列出的 46 位任务投影及 40 位通知投影。重拼值与身份补足待独立规则定义。
    oracle: 缺同配置银行、地址单位和消费者身份合同，见 CP-SC-ADDR-CONTRACT。O1 只给完整的输入地址及样本关系。
    completion: >-
      发送方在 N− 比完整 C 地址、source、size，任务目标在 E− 比相应投影，响应消费者同拍 N− 比有效 set/tag。
      父层消费者按实际采样沿用独立规则核对重拼与身份消歧或给足结构证明。
    status: deferred
    reason: L2 地址译码及任务/响应 owner 提供当前银行映射、所需位宽与 join key，证明适用的补接和合法样本。
  - id: S-SC-META-CONTRACT
    requirement: SC-OPEN-META
    stimulus: >-
      任务类型和消费者确认条件后，由 C 发送方驱动需业务元数据的有效事务，以目标 io_task_ready 产生真实交接。
      在读者需要字段和可忽略字段的两类前史分别构造样本。
    expected: 待定义 vaddr、alias、meta、merge、snoop、CHI 等字段在何时有用、来源、位宽及父层覆盖值。
    oracle: 缺当前任务类型与读者合同。CP-SC-FIELDS 的常零表仅描述快照字段，范围见 CP-SC-META-CONTRACT。
    completion: >-
      目标 E− 收集全 98 个 io_task_bits_*，父层按同 UID 和有效窗比读者实际读取的字段。
      按每项生效条件结清业务义务或证明无消费义务。
    status: deferred
    reason: 任务类型及消费者 owner 提供版本化语义、读者接线与适用场景。
  - id: S-SC-OBSERVE-CONTRACT
    requirement: OPEN-SINKC-OBSERVE
    stimulus: >-
      C 发送方送可区分两拍和无数据任务，任务目标驱动 io_task_ready 使 E/E+1 有相邻或间隔接受。
      由当前读消费者提供真实请求、消费资格和关联前史。
    expected: 待定义消费者的有效、槽/UID 配对及数据消费条件。同槽清写和实际通知另有专场。
    oracle: 缺读消费者合同和父层采样，见 CP-SC-OBSERVE-CONTRACT。O1 有数据图样，未定义消费谓词。
    completion: >-
      读方对齐 T 接受 E−、E+1+ 的 io_bufResp_data_0/1、父层实际读有效和消费沿，逐 UID 比两半、有效和欠账。
      叶口保持数据无独立读事件。
    status: deferred
    reason: 读消费者和验证方须提供合法父层观察或等价证明，核对实际匹配与无数据对照。
  - id: S-SC-MSHR-CONTRACT
    requirement: SC-OPEN-MSHR
    stimulus: >-
      协调当前 MSHR 分配和回收，在零/单及被许可的多命中状态下提供 M 16 路实际字段，C 发送方形成相应 7，
      任务目标令 io_task_ready 在指定 E 接受。
    expected: 待定义键精度、命中集合、ID 范围/映射及生命周期，分开端口索引编码和父层物理落点。
    oracle: 缺 MSHR producer 分配约束和 refill 消费者 ID 合同，见 CP-SC-MSHR-CONTRACT。
    completion: >-
      MSHR 和目标在 E− 核对 T、全路键与合格分配状态，refill 缓冲在 E+ 有效窗关联 ID 和数据，
      父层监视实际选择的写入条目及回收沿，逐 UID 核对命中集合与通知义务。
    status: deferred
    reason: MSHR 与 refill owner 提供当前分配互斥/多命中规则、ID 映射与回收证据。
  - id: S-SC-DELIVERY-CONTRACT
    requirement: SC-OPEN-DELIVERY
    stimulus: >-
      C 发送方驱动两拍 5 形成同拍 probe/release，另驱动相邻两个配对 7；MSHR 提供匹配，任务目标连续使 io_task_ready=1。
      包含无有效通知与复位边界对照。父层接收侧以合同允许的可消费状态采样。
    expected: 待定义响应目的、release/refill 落点、消费使能和实际提交的次数及可取消性。
    oracle: 缺响应路由和两类缓冲的接口与采样合同，见 CP-SC-DELIVERY-CONTRACT。
    completion: >-
      响应和 release 缓冲监视 N− 的 io_resp_* 及 io_releaseBufWrite_*，refill 缓冲取 N+ 的 io_refillBufWrite_*。
      父层各自在约定沿采消费使能、目标、实际通知或写数据，按 UID 对账无漏、无重复和无无效窗副作用。
    status: deferred
    reason: 响应消费者和两类缓冲 owner 提供当前连接、连续写与取消规则以及真实采样或结构证明。
  - id: S-SC-RESET-CONTRACT
    requirement: SC-OPEN-RESET
    stimulus: >-
      系统驱动者按独立合同在空闲、半包、积压、已交接待消费等前态改变 clock/reset；C、任务目标和 MSHR 在约定静默窗或许可窗口驱动 C/T/M 输入。
    expected: 待定义合法断言/解除相位、最小脉宽、对端屏蔽及每个已接和已提交 UID 的终态。
    oracle: 缺系统与本版本上下游复位合同，见 CP-SC-RESET-CONTRACT。
    completion: >-
      系统监视异步传播、静默沿及恢复接受，消费者在各自有效窗采 task/refill valid、组合通知与数据，
      对齐父层已提交、应消费或合法取消记录，按复位代际检查每个在途 UID。
    status: deferred
    reason: 系统及上下游 owner 提供合法窗口、取消/不可撤销规则与实际代际隔离证据。
  - id: S-SC-SHORT-TASK
    requirement: SC-C-BEAT
    stimulus: >-
      结构诊断。C 发送方先以双拍 3 使用槽 0，再放无数据描述符于槽 1，目标接受槽 0 并等待清拍，C 再用一笔无拍项填槽 0。
      保持目标停顿、旧保存号 0 且最低空槽 2，分别提交奇数任务 size=5 单拍与 size=6 配对两拍。
    expected: size=5 的 H=0 拍判为末拍，物理写槽 2 但登记指旧保存槽 0。size=6 首拍归槽 2 且该拍无登记，末拍登记槽 2。
    oracle: CP-SC-BEAT/STORE/FORM 的结构候选。O1/O2 提供独立图样和前史。短拍对端语义未获证实。
    completion: >-
      C 握手处留首末标记与实际接受，任务目标在 E− 比 bufIdx 和可辨主字段。读侧按 E+1+ 对照可见图样，
      如需逐槽证实物理写位置则补合法内部采样或结构证明。无生产域结论。
    status: deferred
    reason: C 与 L2 owner 裁定短拍或 size=7 的生产域、预期末拍及旧槽异常处理。确认适用后验证，否则记录不可达证明。
  - id: S-SC-SHORT-RELEASE
    requirement: SC-RELEASE
    stimulus: >-
      结构诊断。C 发送方在 H=0 驱动 size=5 的 opcode 5 无配对 valid，分别在复位后、前次成功 5 保存 L 后、以及插入完整 7 后重放。
      与 size=6 完整 5 的首拍负窗口成对比较。
    expected: 短 5 按快照会在 N− 组合有效并用旧暂存作低半，分别为零、L、L。当前 data 作高半，非 5 和空泡均不更新暂存。
    oracle: O1 独立图样及 CP-SC-RELEASE 的结构快照候选，缺短拍合法性和配对错误合同。
    completion: >-
      release 缓冲的叶口监视器按每个 N− 比 io_releaseBufWrite_valid 和有效值的 512 位 data_data，并关联 C/resp。
      沿后暂存更新单独记录其可观察后果。实际写和诊断可达性保持开放。
    status: deferred
    reason: C 发送方与 release owner 裁定缺配对输入的允许域和失配终态，核对真正提交窗口或证明该激励不可达。
  - id: S-SC-MULTI-HIT
    requirement: SC-REFILL
    stimulus: >-
      结构诊断。C 形成配对 7，任务目标 E 前给 io_task_ready=1，M 的路 1、2 同时匹配同一键且路 3 不命中。
      对照只有路 1、只有路 2、只有路 3 三例。
    expected: E+ 通知有效且多命中时 ID 为 3，等同于单路 3 的编码。多命中若有生产语义待定。
    oracle: O3 独立路状态和 CP-SC-REFILL 的 OR/零扩结构候选。缺独立互斥与 ID 规则。
    completion: >-
      MSHR/任务在 E− 核对全路与真实接受，refill 缓冲侧监视 E+ valid/id/data 全宽。
      OR 与选择首个/末个索引的区别在 ID 对照中可见，须有父层分配和落点证据才裁定生产义务。
    status: deferred
    reason: MSHR 与 refill owner 确认唯一性，若允许多命中则定义组合语义和写入索引。取得独立证据后重分类。
  - id: S-SC-RESET-DRIVEN
    requirement: SC-RESET
    stimulus: >-
      结构诊断。系统保持 reset=1 且等异步稳定，C 发送方分别在组合采样窗送有效旁路 4、短 5 和 valid=0 对照。
      目标 ready=0，M 无效，以 reset 断言前后配对比较。
    expected: 任务/refill valid 清，C ready 可高。有效旁路仍可产生组合通知，短 5 还可组合给 release 写，旧暂存因 reset 清零。
    oracle: CP-SC-RESET、CP-SC-PROBE 和 CP-SC-RELEASE 的静态分析，O1 提供有效与数据控制。系统许可待证。
    completion: >-
      系统和叶口监视器在异步传播稳定窗及沿前比 ready、task/refill valid、resp 和 release 两组有效与全部有效字段。
      是否允许复位中驱动/消费及隔离由 RESET-CONTRACT 裁定。
    status: deferred
    reason: 系统复位和消费者 owner 提供可驱动条件与采样屏蔽合同后决定适用性。
  - id: S-SC-SAME-DESC
    requirement: OPEN-SINKC-OBSERVE
    stimulus: >-
      先由 C 发送方建立已登记且预定被选择的槽，目标在 E 使 io_task_ready=1。
      若生产规则允许，再构造 E− 的入口合格末拍意图登记同槽，与 FORM-HANDOFF 的他槽并发相对照。
    expected: 快照候选为同槽 E 清描述符有效优先。生产允许的地址、拍史、保存槽和冲突优先级待合同裁定。
    oracle: 仅 SinkC.sv#L1825-L1848 结构候选与外部排程，无独立同槽清写合同。
    completion: >-
      验证方在 E− 采 C/T 接受及两条写清目标，在 E+ 通过授权绑定比同槽描述符有效，后续目标沿核对公开后果。
      若生产上不可达，请以输入归属、分配和出队约束独立证明，完成义务按相应结论处置。
    status: deferred
    reason: C producer 与 L2 owner 交付可达性及优先级规则，验证方补合法内部证据或独立结构证明。
  - id: S-SC-SAME-BEAT
    requirement: OPEN-SINKC-OBSERVE
    stimulus: >-
      以 FREE-REUSE 的真实 C/T 前史让目标 E 接受无拍槽并在 E+1 让 C 发送方的 valid 首拍输入复用该槽，
      与 E+2 才实际首拍握手的无冲突历史成对。
    expected: 快照候选为 E+1 同槽物理低半更新且两拍有效清零优先。新 UID 的最终两半可正常读出。
    oracle: O1 独立首拍图样。优先级仅有 CP-SC-FREE/OBSERVE-CONTRACT 的结构候选，缺独立合同及内部证据。
    completion: >-
      验证方对齐 E+1− 延迟清拍槽与首拍握手和 E+1+ 两拍有效及物理低半，辅以公开 ready、T 槽和回读。
      用合法内部采样或独立结构证明结清优先级。公开读值只结清物理数据义务。
    status: deferred
    reason: L2 owner 与验证方证明合法可达性、优先级及内部结果，或提供独立的不可达证明。
  - id: S-SC-SYSTEM-TERMINAL
    requirement: SC-OPEN-RESET
    stimulus: >-
      系统集成层若实施 flush/cancel/replay 或端到端完成，按系统合同构造在途 C/T 事务及复位代际，
      保留当前叶口 reset、io_c_*、io_task_* 和通知有效窗作为关联证据。
    expected: 系统终态由父层约定。SinkC 无专用 flush/cancel/replay 命令口或端到端完成反馈。
    oracle: 当前闭包端口清单与待交付系统合同，见 CP-SC-RESET-CONTRACT。
    completion: >-
      实际系统消费者按自身通知/采样沿逐 UID 证明提交、合法取消或重放结果，叶口证据仅用于关联。
    status: out-of-domain
    reason: 系统集成与终端消费者承接专用系统事件和确认，提供版本化合同与真实终态证据。
```

## 用例与检查点追溯

22 个 active 场景按 `pytest.mark.scenario` 关联到
[SinkC 用例](../../../testbenches/sink_c/tests)。场景用预置的事务计划驱动，经单一 Driver
和 Monitor 检查逐沿快照，按 `progress` 对账 UID 及事件，并在比较过的静默尾窗结束。
环境、模型、Checker 及覆盖自检单列。逐节点及参数组合见两份全量回执。

O1 输入账本、O2 固定排程和 O3 静态匹配均独立于 DUT 当次输出。精确叶口规则的等级为
`inferred`。14 个 `deferred/gap` 和 1 个 `out-of-domain` 保留原合同边界，涵盖生产者
编码与许可、目标进展与字段消费、读配对、MSHR 生命周期、父层通知/写提交和系统复位终态。
静态候选及历史设施失败留在来源审阅与签名回执。

## 当前仓库验收

2026-12-06，UCAgent 2.0.3 / Codex 的 `task-000081` 完成报告交付，Master 已接收。
最终 Checker 返回 `ok=true`、`verification_status=INCOMPLETE`。难以从叶口证明的
20 项需求仍未 confirmed，其中 12 项为 RTL 推断、8 项为独立 OPEN。7 组、22 点和
145 个计分分箱均达标，签名 order 105 的全量有 189 PASS（140 条功能候选、49 条自检）。

仓库首轮 schema2 接入按同一基线独立通过 189 个用例，全部节点与 order 105 对应。
`task-000086` 在[叶级验收合同](../design/sink_c.md#leaf-acceptance-contract)上增量续作。
签名 order 9 取得 224 PASS，保留原有 189 个节点并增加 35 个受批范围的节点。
新增用例涵盖 Release/ReleaseData 的队列、仲裁与停顿、四槽使用、回读流水、复位及同槽复用。
七组、22 点、145 个原计分分箱均达到 100%。原生签名计数为行 1532/1534、分支 68/68、
翻转 10709/11016。后续的原生逐点审阅及产品验收见下方 order 23。

仓库采用 uc-toffee 2.4.0 的 `XCommClockBackend` 和 uc-xcomm 2.0.2，
从锁定 release 的同一组三份 RTL 构建 `DUTSinkCDut`。只读监视器在同一组沿前和沿后
采样窗口捕获槽 2 的数据与有效位。带空泡的相邻、延后复用诊断分别看到
`00 → 00 → 01`、`10 → 10 → 11`（低半列在前）。三条受管对照也比较首拍落槽、
末拍登记、两半回读及五笔 UID 的实际完成。父级消费端和真实生产可达性沿现有八项 OPEN 移交。

本地增量接入为 **PASS**。原生构建与 smoke 通过，定向回归 4 PASS，全量 224 PASS，
仓库和签名回执的节点及结果逐项对应。七组功能覆盖均为 100%，无非法命中，采集完整。
仓库 Toffee 报告口径下，源码行 1427/1429（99.86%）达到 60% 门槛，原生块为 10/11，
分支 664/664，翻转 15717/22032。首轮增量回归在并行修改 suite 文件期间取得 224 个
测试 PASS，但触发源码完整性错误。验收使用随后在稳定输入上取得的完备回执。

2026-12-07，叶级规格与父级历史的追溯分开后，order 17 暴露一条追溯自检失败，
其余 218 条用例通过。保留失败回执；修复后的定向自检为 1 PASS，当前签名全量
order 23 为 **225 PASS**，七组、22 点和 145 个分箱均为 100%，原生逐点审阅已满足
99/99/90。仓库同范围独立回归为 **225 PASS**，逐项匹配全部签名节点和结果；
源码行覆盖仍为 1427/1429（99.86%）。严格事务边界检查通过。
UCAgent 最终 Checker（索引 37）返回 `ok=true`、`verification_status=PASS`，
Master 已接收 task-000086。该产品结论覆盖获批的 SinkC 叶级合同。八项父级 OPEN
继续由 Slice0／L2Top 承接。`ucv check l2 --require-unified-baseline` 的 L2
结构门检已通过。
[交付清单](../../../manifest/sink-c-ucagent-v2.json)
从仓库根复验时使用新结果目录：

```sh
sh .ucv/host-env.sh ./scripts/ucv check l2 --require-unified-baseline
sh .ucv/host-env.sh ./scripts/ucv build l2 --dut sink_c --jobs 2
sh .ucv/host-env.sh .venv/bin/ucv run l2 --dut sink_c --workers 1 --seed 1 \
  --require-unified-baseline --output results/<new-run> -- testbenches/sink_c/tests
```
