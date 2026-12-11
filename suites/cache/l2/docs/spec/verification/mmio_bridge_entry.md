# MMIOBridgeEntry 验证合同

## 当前接入（2026-12-06）

现有 `l2/mmio_bridge_entry` DUT 使用 `public-292ba8ef6 / DefaultConfig`，top `MMIOBridgeEntry`。UCAgent task77 的规格和六职责实现接入现有 `testbenches/mmio_bridge_entry/`，通过仓库 `ucv build/run` 独立重建和测试。工作流最终状态、原签名、当前 build、节点保留和覆盖明细见[来源与验收索引](../../../manifest/mmio-bridge-entry-ucagent-v2.json)。工程唯一 conftest 注册带 DUT 前缀的 fixture，功能用例通过公开事务环境执行。

以下保留原任务接受正文中的来源路径、时间及阶段边界；`inputs/`、`ut_project/`、`tests/` 和阶段性未运行描述不是仓库当前执行结论。当前仓库测试位于 `testbenches/mmio_bridge_entry/tests/`。历史骨架原文保留在文末。独立生产合同 OPEN、推断判据和系统验收范围沿用原正文；已完成的叶级运行不代替生产协议批准或系统签核。

## UCAgent 接受正文


# mmio_bridge_entry 验证规格

本计划对应 `dut:l2/mmio_bridge_entry`、`public-292ba8ef6` / `DefaultConfig` 和登记的原生顶层 `MMIOBridgeEntry`。8 个行为组、24 条要求、26 个检查点沿用稳定 ID。依据仍为 18 条 `inferred`、6 条 `open`、0 条 `confirmed`。当前状态为静态计划。参见[设计规格](../design/mmio_bridge_entry.md)。

## 接口、采样和清账

- 上游请求生产者驱动 `io_req_valid` 和 `io_req_bits_*`，叶块驱 `io_req_ready`。上游响应消费者驱 `io_resp_ready`，比较叶块提供的 `io_resp_valid` 和 `io_resp_bits_*`。CHI 目标各自驱动 `io_chi_tx_req_ready`、`io_chi_tx_dat_ready`，读取对应 `valid` 及 `bits_*`。返回生产者驱动 `io_chi_rx_dat_valid` 和四类数据字段，由叶块给出 RXDAT ready。这五个接口均以上升沿前 `N^-` 的双高记一次握手。字段简称与相应接口的 `*_bits_` 前缀拼接即为实际端口。
- RXRSP 生产者在一个上升沿投递 `io_chi_rx_rsp_valid` 及对应 `bits_*`，该沿按独立发送历史预期公开后果。该口没有 ready、返回事务 ID 或接纳脉冲。信用生产者在预定沿给 `io_pCrd_grant`，查询是 `io_pCrd_query_valid` 和键的保持电平，由父级读取。父级也读取 `io_isRead` 与 `io_waitOnReadReceipt` 电平。ID 诊断检查沿间 `io_id` 到 TXREQ txnID 的组合传播。
- 逐沿先统一冻结全通道 `N^-`，再把同时事件分别记入同一 UID，沿后稳定的 `N^+` 检查新资格。高有效异步 `reset` 另在沿间稳定后采样。只有非复位入口双高建立新 UID，重发仍属原 UID。根据预排的输入和已确立的事件历史另算预期资格和义务，不以 DUT 的 valid/ready 决定该期望是否存在。
- 候选正常历史从空槽开始，读用 `0x4`，写用 `0x0/0x1`，固定当笔 ID，先接受入口，再实际发 TXREQ，之后由匹配返回完成。测试代驱承担对应接口角色。正常候选背压期保持 valid 和有意义载荷。诊断投递、重复改写、保留码及未获生产者确认的边值不得取得正常合法域信用。涉及独立生产合法性的部分由六个 deferred 场景承接。
- 完成以每 UID 的实际发送尝试、数据交付、适用的返回后果、响应消费、入口重新可用及指定后继接受逐项核对。设施在按计划交付最后欠项后继续观察两个静默沿以查重复。该窗口只用于局部检查，系统公平性由父级合同给出。复位对外已发生的接受单独对账。无效 payload 和未知非读 data 的处置以设计规格和协议缺口为准。

现有环境实现按上述切点绑定固定的 64 个公开端口。根 `conftest.py` 注册 native DUT 和 env，复位、事务沿和空闲尾部都由同一 `Execution` 推进。`env/driver.py` 对 28 个非时钟输入集中 claim；下落沿后驱动完整输入，再以 Toffee 的 `CombStable` 冻结全端口 N^-，在上升沿冻结 N^+。每次比较核对实际半拍、输入图像、两个相位的有效字段和同沿握手。常驻上升沿订阅会在 fixture 或用例无请求期间继续驱动时钟，本环境用一次性 Toffee trigger 获取每个受控沿。原生时钟后端仍使用 Toffee 调度和分发，项目内的 `env/backend.py` 用生成的 XBackendHitVector 下标接口避开同时加载两个 SWIG 模块后的迭代器冲突。

`checker.py` 使用 Toffee Scoreboard 比较，再按复位世代和 UID 对账 offer、accept、已观察的各通道 fire、回执公开后果、消费、释放和取消。只有成功比较和清账的当沿证据才传给既有覆盖入口。未清义务使 `finish` 失败；尾部仅检查无事务静默沿。载荷和错误位的 expected 由下文参考模型从场景的预定输入计算。公开字段、时序和编码仍按原 `inferred` 合同使用，跨层返回匹配、合法域及其他 OPEN 仍由各自的关闭条件承接。

## 事务 API 与基础定向向量

场景通过根 fixture 的 `BridgeEnv` 调用 `cycle(Stimulus, EdgeExpectation, completion=...)`。`Request`、`RxResponse`、`RxData` 的全部字段均为必填，构造器拒绝未知键。Driver 在等待时钟前检查类型及实际端口宽度，`None` 表示该通道空闲。S-RSP-GATE 用 `Stimulus(rx_response=..., rx_response_valid=False)` 在 `diagnostic=True` 的沿上驱动有载荷但无效的 RXRSP。比较器核对实际 valid 与完整载荷的引脚图像，回执账本只计入有效投递造成的等待撤销。每次成功调用只推进一个上升沿并返回比较后的 N^+ `Outputs`。比较在同一 Scoreboard 中使用实际 N^- 输入及各通道双高、N^-/N^+ 全部适用公开字段和 UID，期望来自预排输入与事件表。首次 offer 附一份 `Completion`，等待时每沿保持同一请求，首发、重发、读/写拍及回执分别记账。

`env.progress(uid, epoch=...)` 返回不可变快照。省略世代即查询当前世代，未登记 UID 抛出 `KeyError`。首次驱动并核对的请求记 `offered_at`，非复位入口实际双高记 `accepted_at`，首个 N^+ 响应记 `response_observed_at`，N^- 响应实际双高记 `response_consumed_at`。最后义务满足且 ready 恢复才记 `released_at`。异步复位经现有入口记录 `cancelled_at` 并建立新世代，旧记录仍可按原世代查询。用例显式调用 `finish()` 检查所有 offer 和接受的义务，再检查两沿静默。默认 24 沿为测试侧从 offer 起的局部预算。

准入依据为已提供的 RTL2Spec 正文 P-INGRESS、P-TXREQ、P-RXRSP、P-CREDIT、P-TXDAT、P-RXDAT、P-UPSTREAM 及 CK-INPUT。当前缺少 `public-292ba8ef6` 的真实上游构造代码、CHI 对端协议和父级路由，历史实例属 `public-e716c7658`，依据状态维持 `inferred` 和 `open`。默认 API 采用定向样本的保守局部约束。候选读 `0x4` 与整写 `0x0` 采用自然对齐且 mask 覆盖该访问的字节，部分写 `0x1` 采用同一窗口内非零子集。候选请求不注入 corrupt。固定已接受事务的 entry ID，先核对 TXREQ 实际接受，之后才投递该尝试的 RXRSP/RXDAT。RetryAck 与 grant 按已发尝试和预定重发计划准入，读回执、写完成及 DBID 依各自投递历史去重。RXRSP 无公开接受或事务匹配信号，回执计数来自实际观察到的等待撤销。保留码、早发及撤回、ID 翻转、重复冲突返回、未获确认的组合和复位期探针使用显式 `diagnostic=True`，仍检查字段、引脚宽度、逐沿比较及 UID 清账。需要有意改变对端历史的序列应在受影响的各沿继续使用诊断入口，并由场景表独立检查各项后果。

| 后续定向向量 | 构造和独立判据 | 结束条件 |
| --- | --- | --- |
| 干净读 | 空槽 offer `opcode=0x4, size=3, source=0x15, address=0x123456780010, MM/NC=00, mask=0xFF, data=0, corrupt=False, entry_id=1`。TXREQ 沿比较 `(txnID, opcode, size, addr, allowRetry, order, pCrdType, device, ewa)=(1, 4, 3, 0x123456780010, 1, 3, 0, 1, 0)`。在 TXREQ 走过接受沿后投递 `ReadReceipt=0x8` 和由四个互异 lane 构造的干净 RXDAT。对应 `READ_BLOCK` 的 16–23 字节预定值给上游 `0xD3C4B5A670F18293`，另比 `opcode=1, size=3, source=0x15, denied=0, corrupt=0`。按输入字节建立奇校验与回送值。 | 一次入口、TXREQ、RXDAT 及响应消费，回执等待撤销一次，ready 恢复和静默尾部。晚回执对照在消费后保持占槽，随后的回执沿释放，后继请求下一沿才接受。 |
| 干净整写 | 空槽 offer `opcode=0, size=3, source=9, address=0x2028, MM/NC=10, mask=0xFF, data=0x8877665544332211, corrupt=False, entry_id=0`。TXREQ 沿比较 `(0, 0x1C, 3, 0x2028, 1, 2, 0, 0, 1)`，之后投递 `CompDBID=0x5`，`srcID=0x25B, DBID=0x564, trace=True, error=0, credit_type=0`。固定 TXDAT 判据取 lane 1、`BE=0x0000FF00`、`data=0x88776655443322110000000000000000`、`dataCheck=0xFFFFFFFF`、`target=0x25B, txnID=0x564, trace=True, ccID=2, dataID=2, error=0, poison=0`。上游字段 `opcode=0, size=3, source=9, denied=0, corrupt=0`，非读 data 无语义。 | 一次入口、TXREQ、TXDAT 及响应消费。在 DBID 到来的同沿确认无 TXDAT 接受，TXDAT 交付沿确认仅呈现响应，消费后 ready 恢复，随后静默。 |

`tests/test_environment.py` 中的候选正例与负对照检查 API 和自检设施。非法字段、位宽、地址/mask、提前返回、无配对信用、重复 RXDAT、改变等待请求或 ID 都在约定准入点检查。合法向量经实际 DUT 逐沿比较，错误 expected 的位置沿用首错对照。独立生产者合法性、当前父级归属、完整功能场景和功能/原生覆盖分别由后续要求与阶段承接。

## 参考模型与自检

`model.py` 使用预排的 `Request`、对端输入和适用事件表生成 `TxData`、`ResponseErrors` 和 `Response`。预定载荷在 `cycle` 前进入 `EdgeExpectation`。监视器冻结的实际输入用于核对驱动图像和握手，实际输出用于比较；两者都不回填 expected。保持背压和前置事件的反例由显式逐沿期望表达。基础设施沿用 `clean_rx_data`、`clean_read_response`、复位固定值及原 Scoreboard。纯模型仅计算给定事件的载荷和错误后果，逐沿资格、时序和清账仍由场景及 checker 承担。

| 判据与来源 | 配置、单位、状态及可比较域 |
| --- | --- |
| `write_data`，P-TXDAT（RTL2Spec 正文 L169–181） | `public-292ba8ef6 / DefaultConfig` 的叶块固定 32 字节一拍、4 个 8 字节 lane。地址以字节计；lane 起点是本拍内地址向下取整到 8 字节，掩码一位对应请求数据的一个字节，最低位对应最低字节。按目的字节索引填数据和 BE，再对整个输出拍逐字节计算检查位，含被屏蔽的零字节。DBID 载荷取预定合资格的对端输入；仅在 TXDAT valid 比较公开字段。用例单独检查资格、接受及有冲突返回时的诊断改写。 |
| `ResponseErrors.after_edge`、`upstream_response`，P-RXRSP / P-RXDAT / P-UPSTREAM（L137–145、L185–209） | 每次新接受分配全新的清洁错误状态。用例按预定沿给出完成型 RSP 的 Err 和计划接受的 RXDAT。完成型 RSP 优先给出本沿 denied 的增量，DAT 的 corrupt 增量独立，后续沿保留已置位。检查位与 poison 的归约包括整个 256 位拍，公开读数据只可比较被锁存地址选中的 64 位，不按 size 裁成更窄数据。有效读结果比较 opcode、size、source、两个错误位和 64 位数据；有效写结果的 data 留空，只比较其有语义字段。无效周期只比较资格及适用的公开电平。 |
| `RESET_EDGE` 和现有逐沿 `EdgeChecker`，P-INGRESS / P-CREDIT / P-UPSTREAM / P-RESET | 账本身份由输入侧 `(epoch, uid)` 给出。入口 source 是回送字段，entry ID 是物理槽标识，DBID 和返回 source 承担公开路由字段，各自独立。重发增加当前 UID 的发送次数。复位取消待接或在途义务并开启新世代，允许重用数值 UID；已观察的旧事件仍保留原世代。每沿比较 N^- / N^+ 及预定双高集合，分别记首响应、实际消费、回执公开后果和释放。回执等待清除可能另由重试或复位引起，不能从等待位单独推知匹配。预算从 offer 起用于受控局部历史；对端事件由场景安排，系统服务上限仍待合同。 |

下表是 `tests/test_model.py` 的 `selftest` / `modelcheck` 固定判据。根 `conftest.py` 中的 `reference_model` 使用 pytest 的逐用例作用域装配输入侧函数和清洁的不可变错误基线。错误历史由调用方用新快照推进，正常和异常路径均无外部资源需要释放。两个隔离节点分别执行正常返回和缺 DAT 异常，检查新 UID 的干净结果，并在退出前留下用例局部脏状态来区分更宽的 fixture 作用域。预期常量写在模型以外。对照在相同输入上改用所列错误规则，在固定比较处拒绝。时序、身份和适用域对照将预写的合成引脚快照交给项目的 `Sample` 和 `EdgeChecker`，核对首错沿和具体义务。模型自检结果由定向签名回执及阶段日志记录，DUT 功能与原生覆盖信用为零。

| 对应场景 | 固定输入与预期 | 代表性错误规则及差异 |
| --- | --- | --- |
| S-TXDAT-BYTES | 以部分写 `opcode=1, size=3, address=0x2030, mask=0xA5`，低至高字节 `01 03 07 0F 1F 3F 7F FE`，DBID 输入 `(opcode, source, dbid, trace)=(0x6,0x451,0xA62,1)`。期望 `BE=0x00A50000, data=0x0000000000000000FE003F000007000100000000000000000000000000000000, dataCheck=0xFF7AFFFF, ccID=3, dataID=2, target=0x451, txnID=0xA62, trace=True`。干净写 Err/poison 为 `0/0`；单独 corrupt 诊断为 `2/0xF`。零 mask 诊断期望 `BE=0, data=0, dataCheck=0xFFFFFFFF`。设施基本整写沿用上一节固定向量。 | 反序将索引 16 的 `01` 改成 `FE`，未搬移 BE 得 `0xA5`，不清掩去字节在索引 17 泄漏 `03`，反转校验得 `0x00850000`；交换返回元数据会在 target/txnID 比较处分辨。 |
| S-RXDAT-LANE / S-RX-ERROR-DAT | 接受字节 `10..17 / 20..27 / 30..37 / 40..47`，匹配 `dataCheck=0x96699696`。四 lane 读值依次 `0x1716151413121110 / 0x2726252423222120 / 0x3736353433323130 / 0x4746454443424140`。固定地址 `0x10` 及 source `0x15`，未接受的入口使用另一 lane 和 source。DAT Err 0/1/2/3 对应 `(denied,corrupt)=(0,0)/(0,0)/(0,1)/(1,1)`；用 Err0 单翻检查位 17 或 0、单独置任一 poison 位均得 `(0,1)`，读数据保持。 | 反序读 lane 2 得 `0x3031323334353637`；实时地址取 lane 1 得 `0x2726252423222120`。仅检查被选 lane 会放过检查位 0 单翻，混用 RSP 错误规则会将 DAT Err2 误记为 denied。 |
| S-RX-ERROR-RSP / S-RX-ERROR-PRIORITY | 完成型 RSP Err 0/1/2/3 的有效写结果为 `(0,0)/(0,0)/(1,0)/(1,0)`。诊断读取干净初态：RSP Err0 与 DAT Err3 同沿为 `(0,1)`，RSP Err0 提前一沿再收 DAT Err3 为 `(1,1)`，RSP Err2 提前一沿再收干净 DAT 为 `(1,0)`，新 UID 的干净读为 `(0,0)`。 | 同沿 OR 合并或 DAT 覆盖给 `(1,1)`；分沿后写胜将 Err2 留下的 denied 改成 0；复用错误状态会污染下一笔。 |
| S-CONSUME / S-RELEASE / S-REISSUE / S-RESET-LOCAL | A（UID 91、source 0x15）于 N 接收数据并首次呈现，N+1 消费后仍欠回执，N+2 回执后释放。B（UID 92、source 2）自 N 保持 offer，最早 N+3 才接受。另取首发、受信重发仍为 A 的历史，预期两次 TXREQ、一次入口及一次响应消费。复位取消在途 A 后重用 UID 91 和不同 source，新的记录查询命中 `epoch+1`，旧取消时间和新响应独立。 | 按 valid 或 N^+ 新 valid 当沿消费会早记或多记；以消费替代释放会提前接纳 B；把重发视为新 UID 或只按 UID 索引会归错身份；遗漏回执/消费或重复交付必须被逐沿比较或终了清账拒绝。 |

这些期望用已知输入、固定向量、字节算术和事务守恒计算。当前输入仅有 RTL2Spec 派生的行为条款，候选字段映射及错误优先级仍为 `inferred`，跨类返回等探针仍是诊断。尚需 `OPEN-CONTRACT` 的当前协议及真实生产者条款、`OPEN-ENV` 的归属和进展证据，以及 `OPEN-PROVENANCE` 的当前父级及版本绑定。取得启动时可接受的独立资料后重启核对，再逐条更新依据与判据。模型自检的证据范围为固定向量、错误对照和逐用例隔离。真实 DUT 场景与其覆盖结果由后续阶段记录。

## 行为组、历史与结果域

每格列出场景后缀，对应下文的 `S-*`。YAML 记录每个场景的唯一主要求、所属行为组和检查点，并按适用结果域记处置。借用其他检查点的配对关系在场景正文内引用。有限适用格均有归属。

| 行为组及来源 | 正常完成或正确呈现 | 等待、先后或替代结果 | 范围缺口或处置 |
| --- | --- | --- | --- |
| G-INGRESS / P-INGRESS | ENTRY 接受并锁存 | ENTRY 争用、先后接受，ENTRY-RESERVED 保留码诊断 | LEGAL-INPUT 缺生产编码及合法边界 |
| G-TXREQ / P-TXREQ | TXREQ-FIELDS 首发完整公开字段，TXREQ-EDGE 单次接受 | TXREQ-EDGE 首发/重发背压，TXREQ-ID-LIVE 组合诊断 | PARENT-CREDIT-ID 缺父级全宽 ID 与稳定窗 |
| G-RETURN / P-RXRSP | RSP-WRITE 合并完成，RSP-RECEIPT 匹配回执 | RSP-WRITE 分离顺序，RSP-GATE 无动作边界，RSP-REWRITE 改写诊断，RSP-RECEIPT 与数据/消费交叉 | PARENT-RETURN 缺匹配、去重、拍序及真实 RXDAT 保持 |
| G-CREDIT / P-CREDIT | REISSUE 同 UID 重发 | CREDIT-WAIT 同沿、延后、无 grant 窗与前置诊断 | PARENT-CREDIT-ID 缺匹配仲裁和同拍许可 |
| G-WRITE / P-TXDAT | TXDAT-BYTES 四 lane 字节/元数据 | TXDAT-EDGE 资格、背压及完成相交，TXDAT-BYTES 零掩码及 corrupt 诊断 | PROTOCOL-FIELDS 缺完整 flit 和独立映射 |
| G-READ / P-RXDAT | RXDAT-EDGE 合资格整拍，RXDAT-LANE 四 lane | RXDAT-EDGE 早到诊断，RXDAT-HOLD 等待保持对照，RX-ERROR-DAT、RX-ERROR-RSP 单源差异，RX-ERROR-PRIORITY 并发/黏滞诊断 | PROTOCOL-FIELDS 缺错误规则及读回精度证据，PARENT-RETURN 缺生产者合法性 |
| G-RESULT / P-UPSTREAM | PRESENT 读写分别呈现，CONSUME 消费，RELEASE 释放及后继 | PRESENT 可达欠项，CONSUME 阻塞，RELEASE 晚回执或同沿 | PRESENT-DBID-ONLY 此前态不适用，PARENT-PROGRESS 缺系统调度和时限 |
| G-RESET / P-RESET | RESET-LOCAL 新请求恢复 | RESET-LOCAL 在途撤销和复位期诊断 | RESET-ISOLATION 缺跨世代终态，RESET-FLUSH 独立取消出域 |

## 定向、抽样与独立判据范围

- 定向展开高风险交叉。写用四 lane × 全/稀疏 mask，由 `address[4:3]` 变换观察 lane，以 bit 5 两值落在不同 lane 和 mask 的样本上查 `ccID/dataID`。零 mask 独立诊断。读用四个互异 lane 及错校验所在 lane 是否被选的配对，逐一覆盖 DAT/RSP Err 0–3 和四个单独 poison 位。将回执相对数据及相对消费的前/同/后作为两组交叉，只取可构造的事件顺序。首发/重发均检查背压及发送沿新资格，信用同沿/延后/早到/缺席及复位各在已建历史中测试。
- 地址高位、source、校验位位置、返回键、数据位图和背压周期形成大空间。确认生产者合法域后，以代表值、边值和约束抽样补全局部字段差异。优先让输入每个相关位能独立变化，跨字段至少用不同地址、键和非对称数据对照。任意地址对齐、size 与 mask 组合、未许可 MM/NC、任意延迟、多条目并发及陈旧返回目前缺分类依据，分别由 LEGAL-INPUT、PARENT-RETURN、PARENT-PROGRESS 及 RESET-ISOLATION 承接。抽样的范围限于实际所选向量，所有适用必验交叉继续对账。
- 来源表中的 P-* 为已盘点的 RTL2Spec 正文对应条款，辅以当前捕获 RTL 和设计检查点。输入账本、固定向量与逐字节算术用独立计算路径生成答案，适用语义仍是 `inferred`。后续取得独立条款时记录版本及适用域，并逐场景复核候选向量。

| 判据与来源 | 适用精度及区分性 | 计划实现位置 |
| --- | --- | --- |
| 入口快照和逐 UID 义务表（设计规格采样约定、P-INGRESS/P-TXREQ/P-CREDIT/P-UPSTREAM） | 检出按 valid 误记、重发另建 UID、消费即释放以及同沿接替。按物理端口确认本层事件。 | `transactions` 保存不可变输入身份，`checker` 核账、验证有效字段及清账 |
| 公开字段真值表、固定字节和奇偶向量（P-TXREQ/P-TXDAT/P-RXDAT） | 检出 lane/字节反序、mask 搬移和仅验被选 lane。按 8 位 byte、64 位 lane 及 32 字节 flit 区分适用精度，协议合法域另审。 | `model` 以输入数组和预定信息出答案，`checker` 供 Toffee monitor 的有效快照比较 |
| 事件时间表、错误结果表和异步资格性质（P-RXRSP/P-CREDIT/P-RXDAT/P-RESET） | 无 grant、早响应、同沿竞争和清理有正反对照。跨层身份、旧事务终态和系统时限须取独立证据。 | `env` 统一采样，`checker` 比较沿前后和正反设施样本，`tests` 选真实事务历史 |

后续实现的一致性检查应对照设计组到要求、要求到检查点、要求/检查点到场景与场景到矩阵的正反向关系，检出孤立、重复和未处置条目。真实用例通过 `@pytest.mark.scenario` 声明关联，`coverage` 在实际比较发生的时刻采相应项目，后续检查用实际 collection、逐 UID 完成和签名运行对账。当前不预填 nodeid、运行结果或覆盖命中。

## 缺口与覆盖目标

| OPEN | 对阶段后续工作的影响及关闭条件 |
| --- | --- |
| OPEN-PROVENANCE | 真实父级、生成及当前协议版本尚需核对。构建和集成负责人提供当前基线的生成、闭包收据及父级连接，匹配捕获的 RTL 指纹。 |
| OPEN-CONTRACT | 合法域和行为独立 expected 尚缺。上游、设计与协议负责人提供适用合同及独立向量，验证负责人逐项重绑。 |
| OPEN-ENV | 返回归属与保持、信用身份、时限和复位隔离仍需父级与对端按真实连接证明。公开口的盲区沿用各 deferred 场景的关闭条件。 |
| OPEN-VERIFICATION | 后续验证负责人接入原生 DUT、fixture 和比较设施，执行计划及设施正反对照，保留真实异常、覆盖缺口与实际归因。局部状态随真实证据更新。 |

`COVERAGE-POLICY.json` 的原生 line ≥ 99%、branch ≥ 99%、toggle ≥ 90%，每个正权重功能 group、point、cross 默认各 100%。原生与功能覆盖分别核对。矩阵的 `planned` 表示待实现和执行，`gap` 表示明确缺证据，`na` 表示该历史不适用，`out-of-domain` 指当前切点之外的行为。硬件验收需另有真实 DUT、合法激励、独立比较、完成义务和适用覆盖证据。

## 功能覆盖采样

`coverage.CoverageMonitor` 每个 DUT 实例只建立一个。环境完成全通道快照冻结和实际比较后，从同一个 monitor 消费路径调用它。普通周期调用 `sample_cycle(edge, before, after, checked=...)`，以逐一递增的上升沿编号标记同一对 N^- 和 N^+ 快照。只有非复位入口双高建立 UID，重发沿和返回仍归该 UID。每个 checkpoint 只在对应字段、时序及有效性比较已成功时传入 `checked`，未比较的周期用空集合推进观察历史。检查失败按用例实际结果保留。涉及跨沿的分类由对应 checkpoint 的 checker 核对完整历史后给信用，不用测试参数或场景标签填充样本。

| 覆盖组 | 检查点、场景及观察入口 |
| --- | --- |
| G-INGRESS | C-ENTRY / S-ENTRY 在 N^- 观察 valid/ready、已接受 opcode，观察 N^+ 锁存资格与读分类。后继要求上一笔 ready 恢复后的下一沿实际接受。C-ENTRY-DIAG / S-ENTRY-RESERVED 以随后同 UID 的响应及 TXREQ 双高相对时序和释放为诊断。 |
| G-TXREQ | C-TXREQ-FIELDS / S-TXREQ-FIELDS 比较首发的公开字段，覆盖以双高沿的实际字段和入口冻结的 MM/NC 分组。S-TXREQ-ID-LIVE 用唯一的 `sample_live_id` 沿间入口，在同 UID 首发阻塞期间观察稳定的 ID 翻转和其余字段。C-TXREQ-EDGE / S-TXREQ-EDGE 使用 N^- valid/ready、实际尝试及 N^+ 资格。 |
| G-RETURN | C-RSP-GATE、C-RSP-WRITE、C-RSP-RECEIPT、C-RSP-REWRITE 分别关联 S-RSP-GATE、S-RSP-WRITE、S-RSP-RECEIPT、S-RSP-REWRITE。在 N^- 记录有效投递、已发历史及其他通道双高，N^+ 对照 query、回执、TXDAT 路由和响应字段。回执相对 DAT 接受、相对响应消费各记前、同、后。RXRSP 无公开接纳或身份输出。 |
| G-CREDIT | C-CREDIT-WAIT / S-CREDIT-WAIT 从实际投递、grant 和沿前后查询/键取得等待与授予类型。C-REISSUE / S-REISSUE 从同 UID 实际 TXREQ 双高及先前 grant 观察重发，从实际新 UID 双高观察首发恢复。 |
| G-WRITE | C-TXDAT-EDGE / S-TXDAT-EDGE 采 DBID 投递前后资格、实际 TXDAT 背压/双高，以及纯完成相对接受的前、同、后。C-TXDAT-BYTES / S-TXDAT-BYTES 在经字段比较的 TXDAT 接受沿由入口地址和实测 BE 联合取得四 lane × 全/稀疏掩码八格，另以实际 dataID 观察地址 bit 5。零掩码和 corrupt 保留各自诊断 bin。 |
| G-READ | C-RXDAT-EDGE / S-RXDAT-EDGE、S-RXDAT-HOLD 观察 TXREQ 接受前后 RXDAT 资格和实际接受，等待保持从首个受阻沿比到接受沿。C-RXDAT-LANE / S-RXDAT-LANE 在接受 RXDAT 后实际消费并比较上游读数据时按入口地址归类。C-RX-ERROR-SOURCES / S-RX-ERROR-DAT、S-RX-ERROR-RSP 与 C-RX-ERROR-PRIORITY / S-RX-ERROR-PRIORITY 由实际接受或投递的错误输入和同 UID 实际有效结果归类。 |
| G-RESULT | C-PRESENT / S-PRESENT 用 N^+ 响应 valid 及投递、数据接受历史区分读仍欠回执和三种写欠项。C-CONSUME / S-CONSUME 采 N^- 语义字段的有效阻塞及消费和 N^+ 撤销。C-RELEASE / S-RELEASE 要求上一 UID 义务完成、ready 上升及下一沿 B 实际接受，区分读回执拍序和写。 |
| G-RESET | C-RESET-LOCAL / S-RESET-LOCAL 使用 `sample_reset` 观测沿间实际 reset 上升、沿前历史和稳定资格向量。复位高期间的入口诊断及新 UID 完成走普通上升沿入口，复位高的双高不建 UID。 |

各正权重 group、point 和 cross 使用 100% 默认目标，bin 最少命中一次，写 lane × mask 全部八格参与统计。叶级 bin 的适用域依上文候选历史、诊断和真实生产者的边界。C-LEGAL-INPUT、C-PARENT-RETURN、C-PARENT-CREDIT-ID、C-PROTOCOL-FIELDS、C-PARENT-PROGRESS、C-RESET-ISOLATION 按其 deferred 场景保留要求与补证责任。辅助样本用 `capture=False` 复用同一采样入口验证命中和错误对照。环境接入和真实场景阶段再以同轮正式功能 JSON、精确节点和实际比较核对动态路径。

```yaml
kind: verification
dut: mmio_bridge_entry
behavior_matrix:
  - scenario: S-ENTRY
    outcome: "单条目接受、锁存、满槽及后继"
    status: planned
  - scenario: S-ENTRY-RESERVED
    outcome: "保留码诊断的双侧完成"
    status: planned
  - scenario: S-TXREQ-FIELDS
    outcome: "显式属性表、尺寸扩展及稳定 ID"
    status: planned
  - scenario: S-TXREQ-ID-LIVE
    outcome: "实时 ID 的组合传播诊断"
    status: planned
  - scenario: S-TXREQ-EDGE
    outcome: "首发与重发按尝试接受"
    status: planned
  - scenario: S-RSP-GATE
    outcome: "合资格响应与无动作控制"
    status: planned
  - scenario: S-RSP-WRITE
    outcome: "合并完成与分离完成/DBID"
    status: planned
  - scenario: S-RSP-RECEIPT
    outcome: "回执、数据与消费的相对时序"
    status: planned
  - scenario: S-RSP-REWRITE
    outcome: "阻塞载荷改写的开门与关门诊断"
    status: planned
  - scenario: S-CREDIT-WAIT
    outcome: "查询键、同沿及延后授信、有限待信用"
    status: planned
  - scenario: S-REISSUE
    outcome: "同一 UID 重发与下一笔恢复首发"
    status: planned
  - scenario: S-TXDAT-EDGE
    outcome: "DBID 后写拍握手及与纯完成相交"
    status: planned
  - scenario: S-TXDAT-BYTES
    outcome: "四 lane、掩码、奇偶校验和公开元数据"
    status: planned
  - scenario: S-RXDAT-EDGE
    outcome: "先发送后接收及提前拍诊断"
    status: planned
  - scenario: S-RXDAT-HOLD
    outcome: "RXDAT 等待保持与一次真实接受的局部对照"
    status: planned
  - scenario: S-RXDAT-LANE
    outcome: "四读 lane 按已接受地址选择"
    status: planned
  - scenario: S-RX-ERROR-DAT
    outcome: "同读请求的干净和数据错误结果"
    status: planned
  - scenario: S-RX-ERROR-RSP
    outcome: "同写请求的干净与完成错误结果"
    status: planned
  - scenario: S-RX-ERROR-PRIORITY
    outcome: "同沿竞争、跨沿黏滞与新 UID 清理诊断"
    status: planned
  - scenario: S-PRESENT
    outcome: "读先数据呈现及写三种可达欠项"
    status: planned
  - scenario: S-CONSUME
    outcome: "背压保持、唯一消费和消费后静默"
    status: planned
  - scenario: S-RELEASE
    outcome: "最后义务释放与下一笔真实接受"
    status: planned
  - scenario: S-RESET-LOCAL
    outcome: "沿间本地撤销资格及恢复"
    status: planned
  - scenario: S-LEGAL-INPUT
    outcome: "当前生产者合法域和等待保持"
    status: gap
    reason: "OPEN-CONTRACT。缺当前上游及设计负责人的合同版本、正向向量、等待保持和保留码规则。影响正常域和硬件验收，取得启动输入并重启确认后由验证负责人补定向用例。"
  - scenario: S-PARENT-RETURN
    outcome: "当前返回归属、合法拍序与 RXDAT 生产者保持"
    status: gap
    reason: "OPEN-PROVENANCE、OPEN-ENV。当前父级和对端负责人须补真实连接、拍序、去重、持稳与集成证据。影响等待保持、合法并发、RXRSP 接纳与返回归属。"
  - scenario: S-PARENT-CREDIT-ID
    outcome: "多条目发送身份、稳定窗及信用归属"
    status: gap
    reason: "OPEN-ENV。父级仲裁和 ID 分配负责人须提供全宽、重拼接、稳定窗、信用路由和同拍可达证据。影响多条目身份及信用归属。"
  - scenario: S-PROTOCOL-FIELDS
    outcome: "独立协议、完整 flit 与错误消费"
    status: gap
    reason: "OPEN-CONTRACT、OPEN-PROVENANCE。协议/设计与集成负责人须补适用条款、字段全宽和上游消费证据。影响候选行为的独立验收和完整 flit。"
  - scenario: S-PARENT-PROGRESS
    outcome: "多条目公平性与系统进展"
    status: gap
    reason: "OPEN-ENV。父级与对端调度负责人须提供公平性、返回和 ready 限期或服务假设、集成时间线。影响系统延迟、顺序与无饥饿结论。"
  - scenario: S-RESET-ISOLATION
    outcome: "跨世代的旧返回及外部副作用"
    status: gap
    reason: "OPEN-CONTRACT、OPEN-ENV。设计与集成负责人须提供复位行为、对端终态及隔离证据。影响跨世代验收与外部副作用责任。"
  - scenario: S-PRESENT-DBID-ONLY
    outcome: "写只缺 DBID 而 TXDAT 已交付"
    status: na
    reason: "正常候选 TXDAT 必须先受 DBID 解锁。该组合无正常前态，保留可达欠项三例。"
  - scenario: S-RESET-FLUSH
    outcome: "独立 flush/redirect/cancel 事件"
    status: out-of-domain
    reason: "超出当前叶切点接口。上游/父级承担适用的独立取消动作及终态观察。"
scenarios:
  - id: S-ENTRY
    requirement: MMIO-ENTRY-ACCEPT
    behavior_group: G-INGRESS
    checkpoints: [C-ENTRY]
    stimulus: >-
      上游请求生产者在复位释放后先保持 io_req_valid=0，再以候选写 A（0x0/0x1）驱动 io_req_valid 和全部 io_req_bits_*。CHI 请求接收端保持 io_chi_tx_req_ready=0。A 入槽后，上游以不同 opcode、source、size、address、属性和数据的候选读 B（0x4）保持 valid 及载荷。再取读 A、写 B 的配对历史。
    expected: >-
      A 的入口双高沿前无新 TXREQ，沿后 io_req_ready=0、io_isRead 为 A 分类。满槽等待的 B 不能更新 A 的数据、路由、属性或分类。CHI 目标在 TXREQ/TXDAT 有效握手沿、上游在 io_resp 有效握手沿按 A 的输入账本比较。
    oracle: >-
      P-INGRESS、P-TXREQ、P-TXDAT、P-UPSTREAM 候选字段映射。用 A/B 独立载荷和 UID 账本检测未接受输入串入。
    completion: >-
      交齐 A 义务并消费，检查释放后分类仍属 A，B 最早在 A 最后义务的下一沿入账，随后独立完成 B。查无同沿替换、重复接受或响应。
    status: active
  - id: S-ENTRY-RESERVED
    requirement: MMIO-ENTRY-DIAG
    behavior_group: G-INGRESS
    checkpoints: [C-ENTRY-DIAG]
    stimulus: >-
      空闲时上游代驱 io_req_bits_opcode=0xF 及其余固定载荷，在 io_req_valid/ready 双高沿接受。分别令 CHI 目标延迟 io_chi_tx_req_ready 或上游延迟 io_resp_ready。配对同载荷的 0x1 写。
    expected: >-
      诊断样本入口后 TXREQ 与 io_resp 均可有效，io_isRead=0，响应 opcode=0、size/source 对应接受值、denied/corrupt=0。两个接收端逐沿独立检查，无 TXDAT 有效、无 RXDAT 接受资格，候选 0x1 对照须等写义务。
    oracle: >-
      P-INGRESS 候选刻画与入口账本。0xF 合法性由 S-LEGAL-INPUT 承接，诊断结果域独立。
    completion: >-
      在两个双高沿都发生后查 io_req_ready 回升，各恰一次。写对照正常清账，禁止把任一仅 valid 当作接受。
    status: active
  - id: S-TXREQ-FIELDS
    requirement: MMIO-TXREQ-FIELDS
    behavior_group: G-TXREQ
    checkpoints: [C-TXREQ-FIELDS]
    stimulus: >-
      候选读 0x4 和两种写分别入空槽。目标把 io_chi_tx_req_ready 拉低至少两沿。父级 ID 生产者每笔固定 io_id=0 或 1。定向编码 size=0/3 和 MM/NC=00/01/10/11，各组合及边值依 S-LEGAL-INPUT 审核。可用不同的未接受 B 载荷检验锁存。
    expected: >-
      目标在每个有效沿和实际接受沿比较 io_chi_tx_req_bits_* 全字段。opcode 为读 0x04、写 0x1C，size 为入口编码零扩展，addr 为锁存 48 位地址，txnID 为零扩展固定 ID，首发 (allowRetry,pCrdType)=(1,0)。MM/NC 四组 (order,device,ewa) 分别 (3,1,0)/(3,1,1)/(2,0,1)/(2,0,1)。
    oracle: >-
      P-TXREQ 的候选真值表与入口快照。00/01 区分丢 NC，01/10 区分 MM 对 order/device 的影响，非零地址及 size=3 检出裁剪或扩展错误。
    completion: >-
      目标解除背压后恰接受一次首发。按 A 类型交齐、消费并释放，查旁路 B 和背压多算发送。
    status: active
  - id: S-TXREQ-ID-LIVE
    requirement: MMIO-TXREQ-FIELDS
    behavior_group: G-TXREQ
    checkpoints: [C-TXREQ-FIELDS]
    stimulus: >-
      首发已呈现且目标保持 io_chi_tx_req_ready=0，父级 ID 代驱在两沿之间翻转 io_id，两值分别与每笔固定 ID 的配对样本比较。
    expected: >-
      时钟沿到来前，目标采组合稳定值，只有 io_chi_tx_req_bits_txnID 的低位随 io_id 变化，高 11 位为 0，其余有效字段保持。沿间观察和阻塞沿均不增加发送次数。
    oracle: >-
      P-TXREQ 及捕获 RTL L376–386 的切点刻画。固定 0/1 对照检验将 ID 错当作入口锁存字段的模型。真实父级保持约束见 S-PARENT-CREDIT-ID。
    completion: >-
      恢复整笔预设 ID 后放行一次发送，配齐返回并消费释放。该组诊断不进入候选正常域。
    status: active
  - id: S-TXREQ-EDGE
    requirement: MMIO-TXREQ-ACCEPT
    behavior_group: G-TXREQ
    checkpoints: [C-TXREQ-EDGE]
    stimulus: >-
      已有入口读 A。CHI 目标分别在首发和经 RetryAck/grant 后的重发保持 io_chi_tx_req_ready=0 至少两沿，再升高。返回生产者在已观察 TXREQ 接受之后才投递匹配返回。
    expected: >-
      每个尝试按 TXREQ 双高沿登记。阻塞期间请求有效，io_chi_rx_dat_ready=0、io_waitOnReadReceipt=0。发送沿后 TXREQ valid 撤销，若仍欠读数据及回执，对应 ready 与等待电平才升起。首发控制与信用历史分别进入账本。
    oracle: >-
      P-TXREQ、P-CREDIT 候选事件表与同一 UID 的发送义务。按 valid 计数会在两沿背压时多计。
    completion: >-
      普通读一尝试，重发读两尝试共用一个入口 UID。交齐匹配数据及回执，上游消费一次并释放，防额外发送。
    status: active
  - id: S-RSP-GATE
    requirement: MMIO-RXRSP-GATE
    behavior_group: G-RETURN
    checkpoints: [C-RSP-GATE]
    stimulus: >-
      以首发及重发已实际接受且欠回执的读建前态。RSP 生产者分别投递 valid=0 且 opcode=0x8、valid=1 且 opcode=0x00 的诊断沿，再送匹配 0x8。配对 TXREQ 接受同沿提前投递 0x8 和之后的匹配投递，并在回执已收、响应仍阻塞的读上投递 0x3 作关门对照。
    expected: >-
      在各投递沿记录 io_chi_rx_rsp_valid、io_chi_rx_rsp_bits_opcode 及历史，检查沿后 io_waitOnReadReceipt、io_req_ready、TXDAT、信用 query 和上游响应后果。有效匹配 0x8 才清候选回执义务，关门 0x3 不产生 query 或重发。
    oracle: >-
      P-RXRSP 候选资格表。以相同 opcode 的早/晚投递、valid 低与码不匹配分辨用新发送记录或仅按 valid 解码的错误。RXRSP 是 valid-only 事件。
    completion: >-
      补相符数据、回执及消费并查释放，无串入错误或额外动作。仅记录 RXRSP 投递及公开后果，真实匹配、最早拍和去重见 S-PARENT-RETURN。
    status: active
  - id: S-RSP-WRITE
    requirement: MMIO-RXRSP-DECODE
    behavior_group: G-RETURN
    checkpoints: [C-RSP-WRITE]
    stimulus: >-
      候选写已完成入口和 TXREQ 握手，RSP 生产者分别投递 0x5、0x4→0x6、0xE→0x4，替换 DBID 码作配对。以不同的 io_chi_rx_rsp_bits_srcID/dbID/traceTag 区分纯完成来源和 DBID 来源。分离顺序及并发待 S-PARENT-RETURN 核对。
    expected: >-
      在每个投递沿后由 CHI 数据接收端查 TXDAT 资格。纯 0x4 不解锁，纯 0x6/0xE 不满足响应完成义务。0x5 一沿满足两类义务，实际 TXDAT 交付后可见响应。TXDAT 的 tgtID/txnID/traceTag 对到 DBID 源而非纯完成载荷。
    oracle: >-
      P-RXRSP、P-TXDAT 候选动作表和可区分的输入元组 (0x451,0xA62,1)/(0x267,0xB31,0)。单纯 valid 计数或只处理合并码的一半均会被区分。
    completion: >-
      每笔实际接受一次 TXREQ、一次 TXDAT、一次上游响应并恢复入口 ready，禁止 DBID 首次投递沿虚记 TXDAT 或遗漏义务。
    status: active
  - id: S-RSP-RECEIPT
    requirement: MMIO-RXRSP-DECODE
    behavior_group: G-RETURN
    checkpoints: [C-RSP-RECEIPT]
    stimulus: >-
      读 A 已发。CHI RSP 生产者在 io_chi_rx_rsp_valid 上以 opcode=0x8 投递回执，DAT 生产者用 io_chi_rx_dat_valid 送匹配完整拍。回执在数据前、同沿、后分别安排。用 io_resp_ready 单独安排回执早于消费、同沿或在消费后，取可达组合。
    expected: >-
      采 0x8 投递、DAT 双高和响应双高的同一 N^- 快照。回执沿后 io_waitOnReadReceipt 下降，只有回执时不呈现数据，DAT 先到时可呈现而仍占槽。已消费且仅欠回执组在回执 N^- 查 io_resp_valid=0、io_req_ready=0、等待=1，在 N^+ 查等待=0 且 io_req_ready=1。
    oracle: >-
      P-RXRSP、P-UPSTREAM 候选义务表及实际入口/发送历史。DAT 视为回执、消费视为释放、同时采样只记一条事件都产生可区分差异。
    completion: >-
      数据和上游响应各一个双高沿。记录回执导致的外部变化及入口 ready，继续由 S-RELEASE 检查下一实际接受。禁止晚回执重复响应或同沿接替。
    status: active
  - id: S-RSP-REWRITE
    requirement: MMIO-RXRSP-REWRITE
    behavior_group: G-RETURN
    checkpoints: [C-RSP-REWRITE]
    stimulus: >-
      已发写取得 DBID X 后保持 io_chi_tx_dat_ready=0，配对仍欠完成和已交付 0x4 两历史。RSP 生产者分别投递异键 DBID Y 或异源 0x3（grant=0）。另从响应受阻的已收数据读，配对欠回执/已回执后投递 0x4 Err2。
    expected: >-
      阻塞沿前比较旧值，沿后 CHI 数据接收端查开门组 DBID 改写 tgtID/txnID/traceTag，RetryAck 只改 tgtID 且开 query，关门组皆保持。其余有义字段保持。上游消费者查读开门组 denied 0→1、关门保持且其余语义字段不变。投递沿无 TXDAT/响应接受。
    oracle: >-
      P-RXRSP、P-TXDAT、P-UPSTREAM 及 RTL L249–258/L297 的诊断刻画。开/关门同输入区分无条件覆盖、错共享字段和误当稳定承诺。
    completion: >-
      开门 RetryAck 组先补 grant、接受一次重发后再放行 TXDAT。补所欠 0x4/0x8，各 UID 清相应数据、消费及释放。生产去重与合法性留 S-PARENT-RETURN。
    status: active
  - id: S-CREDIT-WAIT
    requirement: MMIO-CREDIT-WAIT
    behavior_group: G-CREDIT
    checkpoints: [C-CREDIT-WAIT]
    stimulus: >-
      已发读欠回执，RSP 生产者投递匹配 RetryAck（io_chi_rx_rsp_bits_opcode=0x3），携不同 srcID 与 pCrdType=0 或 15。信用方驱 io_pCrd_grant，分别同沿、稍后、有限窗不授予；已结束前置脉冲另标诊断，之后再送实际匹配 grant。
    expected: >-
      父级每沿前后比较 io_pCrd_query_valid 和有效 bits_srcID/bits_pCrdType、io_waitOnReadReceipt 及 TXREQ valid。等待期间 query=1、读等待=0、无新发；晚 grant 拉高而未到沿时 query 仍保持，N^+ 才撤查询与开放重发。同沿 grant 后可全程无查询，早脉冲不能抵扣。
    oracle: >-
      P-CREDIT 候选优先级与预设授信时间表。延后、同沿、早已撤销对照能检出组合直通、错误采样沿及信用缓存。
    completion: >-
      有限无 grant 窗记录仍欠信用，之后补 grant 转 S-REISSUE 清账，或进入 S-RESET-LOCAL 记录本地取消。同拍可达、生产键路由关联 S-PARENT-CREDIT-ID。
    status: active
  - id: S-REISSUE
    requirement: MMIO-CREDIT-REISSUE
    behavior_group: G-CREDIT
    checkpoints: [C-REISSUE]
    stimulus: >-
      已发读 A，经有资格 0x3 及匹配 io_pCrd_grant。CHI 目标背压重发，父级保持 A 的 io_id，上游挂起不同 B 直到 A 释放。用非零 pCrdType 确保首发重发可区分。
    expected: >-
      目标在首发和重发有效及握手沿比较 TXREQ 全字段。同一 A 的 addr/size/opcode/order/device/ewa/txnID 保持，(allowRetry,pCrdType) 从 (1,0) 变 (0,键)。读等待仅在重发实际接受后恢复，B 首发恢复 (1,0)。
    oracle: >-
      P-CREDIT 候选义务表与 A 的输入账本、RetryAck 键及 B 的独立输入。区分新 UID、错误复用信用和目标阻塞下提前重发。
    completion: >-
      A 两次 TXREQ、一个入口、一次 DAT 与一次上游消费，交付回执并释放。B 独立接受与清账，禁止继承 A 的属性、信用或错误。
    status: active
  - id: S-TXDAT-EDGE
    requirement: MMIO-TXDAT-ACCEPT
    behavior_group: G-WRITE
    checkpoints: [C-TXDAT-EDGE]
    stimulus: >-
      候选写已发无 DBID，CHI 数据接收端先设 io_chi_tx_dat_ready=1。RSP 生产者投递 DBID 类返回；另取 ready 低两沿再放行的支路。已获 DBID 的三次独立试验分别使纯完成 0x4 早于、同于、晚于实际 TXDAT 接受。
    expected: >-
      首个 DBID 投递前 valid=0，同沿无 TXDAT 握手，沿后才有效。无改写型返回时，目标逐有效阻塞沿比较完整字段与稳定性。同沿 0x4 和 TXDAT 分别记账，均满足后可在沿后呈现上游结果。
    oracle: >-
      P-RXRSP、P-TXDAT 候选发送资格和时间表。用 DBID 到来时 ready 已高查同沿直通，先/同/后查等待条件和漏记并发。
    completion: >-
      恰一 TXDAT 双高及一上游响应双高，缺完成时禁止提前呈现。核对入口 ready 恢复。分离时序的生产可达性随 S-PARENT-RETURN 保留。
    status: active
  - id: S-TXDAT-BYTES
    requirement: MMIO-TXDAT-LANE
    behavior_group: G-WRITE
    checkpoints: [C-TXDAT-BYTES]
    stimulus: >-
      由候选写入槽及发送，RSP 生产者送相符 DBID。四 lane 各配全 mask 与 0xA5，定向地址 bit 5 两值、两写码和不同 DBID 路由。入口固定低到高字节 01 03 07 0F 1F 3F 7F FE。零 mask、corrupt 注入和未证实边值按诊断处置，候选样本依 S-LEGAL-INPUT 分类。
    expected: >-
      目标在有效阻塞沿和实际接受沿比较 io_chi_tx_dat_bits_tgtID/txnID/traceTag/ccID/dataID/respErr/poison/be/data/dataCheck。按 32 字节索引放置启用字节，未启用字节和其 BE 清零。ccID=address[5:4]，dataID=2×address[5]，入口 corrupt 取 0/1 分别为 Err0/2 和 poison 0/0xF。零 mask 诊断的有效拍 data/be=0，校验全 1。
    oracle: >-
      P-TXDAT 候选位图与独立输入字节算术。lane=2、mask=0xA5 固定 BE=0x00A50000，非零索引 16/18/21/23 值 01/07/3F/FE，dataCheck=0xFF7AFFFF。每个字节的校验为 popcount 偶数置 1，含屏蔽后的零字节。以字节反序、BE 未搬移和反转校验作为竞争算法。
    completion: >-
      目标无重复且只交付一个写拍，禁止其他 lane 或禁用字节残留。完成返回、上游消费和释放各查齐。完整 flit 及规则独立性见 S-PROTOCOL-FIELDS。
    status: active
  - id: S-RXDAT-EDGE
    requirement: MMIO-RXDAT-ACCEPT
    behavior_group: G-READ
    checkpoints: [C-RXDAT-EDGE]
    stimulus: >-
      分别构造首发和信用重发。在 TXREQ 双高同沿，DAT 代驱诊断性给 io_chi_rx_dat_valid=1 和带错 payload A，次后匹配窗口给明显不同、校验正确的 B。单拍撤回 A 仅作边界诊断，保持义务的情形见 S-RXDAT-HOLD。另做已回执但仍欠数据的候选对照。
    expected: >-
      DUT 数据接收端的 io_chi_rx_dat_ready 在提前沿 N^- 为 0，N^+ 才起且无新读响应。B 的 valid/ready 双高沿冻结四项载荷，该沿后 ready 撤销，上游后续有效数据为 B 且错误位均 0。额外 valid 探针无需且不能产生第二个 DAT 握手。
    oracle: >-
      P-TXREQ、P-RXDAT 候选资格。A/B 用异值及错误对照查早到 data、dataCheck、poison 或 respErr 串入。
    completion: >-
      只给 B 登记一次 DAT 握手，独立交齐回执及一次上游消费并释放。限制早送/重复探针的生产信用。
    status: active
  - id: S-RXDAT-HOLD
    requirement: MMIO-RXDAT-ACCEPT
    behavior_group: G-READ
    checkpoints: [C-RXDAT-EDGE]
    stimulus: >-
      叶级代驱 CHI DAT 生产者，读已入槽而首发或重发待接受。若验证台构造受阻窗口，在 N^- valid=1 且 io_chi_rx_dat_ready=0，从首个受阻沿持续保持 io_chi_rx_dat_valid、io_chi_rx_dat_bits_data、io_chi_rx_dat_bits_dataCheck、io_chi_rx_dat_bits_poison、io_chi_rx_dat_bits_respErr 至首次双高沿。在预定 TXREQ 接受沿令目标 ready 为高，叶块的 RXDAT ready 在该沿之后开放。
    expected: >-
      DUT 接收端的沿前监视从首个受阻沿逐沿比较 valid 与四个完整 payload，到接受沿仍相同。所有 ready=0 沿均记零接受。TXREQ 接受沿后的 ready 只供后继沿，DAT 双高后 ready 撤销。上游消费者对照接受拍检查所选 lane 及两错误位，无重复、无早呈现。
    oracle: >-
      RTL2Spec 正文 L61/L319 的 CK-INPUT 候选前提及实际切点 L98–103/L143/L202。监视器可在设施自检中用稳定序列与 valid 撤回或任一字段单改的序列作正反对照。真实生产者是否允许该历史及有无保持合同由 S-PARENT-RETURN 处置。
    completion: >-
      受控窗口内只接一次并独立补回执、消费及释放。变异拍只用于设施自检，保持由生产者承担，叶块采样无法给真实生产者证明。
    status: active
  - id: S-RXDAT-LANE
    requirement: MMIO-RXDAT-LANE
    behavior_group: G-READ
    checkpoints: [C-RXDAT-LANE]
    stimulus: >-
      先发合法候选读，四种 address[4:3] 分开入槽。DAT 生产者以 io_chi_rx_dat_valid 送低到高四组字节 0x10..17/0x20..27/0x30..37/0x40..47，配好 dataCheck、无 poison、Err0。上游将未接受的实时入口地址改到其他 lane。
    expected: >-
      接收端在 RXDAT 双高沿采整拍。数据沿后可呈现 io_resp_valid，上游在有效沿及消费沿比较 data、size、source 及干净错误位。响应 data 来自已接收拍的已锁存地址对应 lane，lane=2 固定 0x3736353433323130。
    oracle: >-
      P-RXDAT 候选字节单位与预定输入数组。按已接受请求的地址从预定 DAT 选 8 字节，实际输入快照只核对相应握手的输入图像。交换 lane、翻转字节序和采用实时地址均有不同答案。
    completion: >-
      各 lane 只收一拍、消费一次，另补回执并释放。其余 192 位内部 data 无公开逐位读回，错 lane 或非接受 payload 禁止串入。
    status: active
  - id: S-RX-ERROR-DAT
    requirement: MMIO-RX-ERRORS
    behavior_group: G-READ
    checkpoints: [C-RX-ERROR-SOURCES]
    stimulus: >-
      独立新 UID 上重复同一类已发读与同样的 DAT 数据。生产者各次仅改变 io_chi_rx_dat_bits_respErr=0/1/2/3，匹配全部 dataCheck 且 poison=0。再从干净基线单翻 dataCheck，配对选中及未选中 lane，另扫四个单位置位 poison。注入的实际合法域由协议方确认。
    expected: >-
      DUT 于 RXDAT 双高接受，消费者于有效 io_resp 及消费沿比读 data 与 (denied,corrupt)。DAT Err 0/1/2/3 的候选依次 (0,0)/(0,0)/(0,1)/(1,1)，校验单翻及单 poison 为 (0,1)，读 data 保持。
    oracle: >-
      P-RXDAT 候选真值表与逐字节偶校验算术。只翻未选 lane 的校验可区分仅验返回 lane 的错误算法，单 poison 覆盖四位置。
    completion: >-
      每个 UID 一 DAT、一次消费、独立回执与释放，错后用干净异身份读查错误清理和数据不串。未选 lane 只观察校验汇聚贡献。
    status: active
  - id: S-RX-ERROR-RSP
    requirement: MMIO-RX-ERRORS
    behavior_group: G-READ
    checkpoints: [C-RX-ERROR-SOURCES]
    stimulus: >-
      每次以清洁的新 UID 发出相同类别的候选写，匹配 io_chi_rx_rsp_valid 与 0x5 完成/DBID，单独改变 io_chi_rx_rsp_bits_respErr=0/1/2/3，目标接收 TXDAT。
    expected: >-
      RSP 投递和 TXDAT 握手分记。上游在有效 io_resp 及消费沿比较 (denied,corrupt) 依次 (0,0)/(0,0)/(1,0)/(1,0)，核对 opcode/size/source。非读 data 消费语义待 S-PROTOCOL-FIELDS。
    oracle: >-
      P-RXRSP、P-UPSTREAM 的候选错误表与预设输入。与 S-RX-ERROR-DAT 的相同 Err 编码对照，区分混用读写汇聚规则。
    completion: >-
      写拍与响应各交付一次并释放，后接干净不同 UID 读验证错误位清理。禁止纯完成错误升高非读 corrupt。
    status: active
  - id: S-RX-ERROR-PRIORITY
    requirement: MMIO-RX-ERRORS
    behavior_group: G-READ
    checkpoints: [C-RX-ERROR-PRIORITY]
    stimulus: >-
      诊断前态为已发且欠数据和回执的读。RSP 生产者投递 0x4 Err0，DAT 生产者同时握手 Err3 DAT。配对相同响应但 RSP 提前一沿，另作 RSP Err2 先于干净 DAT，以及下一干净 UID。各诊断独立。
    expected: >-
      冻结同沿全通道输入和接受资格，上游在沿后有效及下一消费沿比 (denied,corrupt)，四组为 (0,1)/(1,1)/(1,0)/(0,0)，同时比适用 data。在已呈现响应与冲突投递同消费沿的额外诊断中，消费只取 N^- 的旧有效载荷。
    oracle: >-
      P-RXDAT 与 RTL L255–296 的候选优先关系。OR 合并误判同沿 (1,1)，DAT 覆盖优先与后写胜的变体由同沿或 Err2→干净 DAT 区分。
    completion: >-
      清每笔数据、回执、消费与释放，禁止重复及新入口错误黏连。跨类投递进入 S-PARENT-RETURN 与 S-PROTOCOL-FIELDS 的生产及规则审查。
    status: active
  - id: S-PRESENT
    requirement: MMIO-UPSTREAM-PRESENT
    behavior_group: G-RESULT
    checkpoints: [C-PRESENT]
    stimulus: >-
      分别构造候选读 RXDAT 已收、仅欠 0x8，以及候选写的三种公开历史，DBID+TXDAT 已交付但欠完成，完成+DBID 已到但 TXDAT 受阻，纯完成已到且同时欠 DBID 与 TXDAT。CHI 生产者/目标逐项交付，上游先设置 io_resp_ready=0。
    expected: >-
      按事件 N^- 和沿后比较 io_resp_valid。读接收数据后可有效且回执未清，写三种欠项均不得早有效，补最后呈现条件 N^+ 才有效。上游有效时按 UID 比 opcode（读1/写0）、size/source、denied/corrupt 和读 data。
    oracle: >-
      P-UPSTREAM 候选完成条件及输入义务账本。对三种可达前态逐一延迟对应事件，区分遗漏完成、遗漏 TXDAT 或读误等回执。
    completion: >-
      最早从呈现沿的下一沿消费，按 UID 补齐所有义务再释放。已发 TXDAT 却仅欠 DBID 的前态按矩阵处置。
    status: active
  - id: S-CONSUME
    requirement: MMIO-UPSTREAM-CONSUME
    behavior_group: G-RESULT
    checkpoints: [C-CONSUME]
    stimulus: >-
      正常候选读写分别已呈现。上游消费者独立驱 io_resp_ready=0 数沿、再拉高。读另让 RSP 生产者在消费前、同沿、后投递 0x8，排除可改写的诊断返回和复位。
    expected: >-
      上游按每个有效快照比较 io_resp_bits_opcode/size/source/denied/corrupt 及读 data 的稳定与预期。仅 N^- 双高计一次，N^+ valid 撤销。读仍欠回执时继续无 valid，回执与消费同沿各有独立记账。
    oracle: >-
      P-UPSTREAM 候选稳定与唯一性性质，答案由接受输入与返回账本建立。ready 低的连续 valid 会区分 valid 计数错误。
    completion: >-
      解除背压并消费一次，补回执后查 ready 和两沿静默窗无重复。保持条件与系统调度证据见 S-PARENT-RETURN、S-PARENT-PROGRESS。
    status: active
  - id: S-RELEASE
    requirement: MMIO-RELEASE
    behavior_group: G-RESULT
    checkpoints: [C-RELEASE]
    stimulus: >-
      已发读 A 收到 DAT 并让上游先消费，RSP 生产者延迟 0x8。另一支令 0x8 同于消费，再取先回执和正常写最终消费对照。上游请求生产者从 A 满槽时保持不同的 B 的 io_req_valid 和全载荷。
    expected: >-
      晚回执组在最后 0x8 投递沿 N^- 查 io_resp_valid=0、io_req_ready=0、io_waitOnReadReceipt=1 且 B 未接受。N^+ 查 ready=1、等待=0、io_isRead 仍为 A。B 最早在下一上升沿实际双高入账，进入 B 后按其 opcode 更新分类，复核 B 首发及响应。
    oracle: >-
      P-UPSTREAM、P-RXRSP 与 3.4.2 的逐 UID 候选义务表。以单独观察 ready、过早消费释放或同沿替换作为错误算法。
    completion: >-
      两个 UID 独立清账。A 回执沿后 ready 恢复与 B 真接受各有时间戳，查无重复 A 响应、B 继承属性或遗漏 A 后续义务。
    status: active
  - id: S-RESET-LOCAL
    requirement: MMIO-RESET-LOCAL
    behavior_group: G-RESET
    checkpoints: [C-RESET-LOCAL]
    stimulus: >-
      由公开握手分别到空闲、TXREQ/TXDAT 阻塞、欠信用、欠回执、上游响应阻塞。在两沿间由复位源拉高 reset，普通样本目标静默并排除旧包，另取高电平期 io_req_valid 双高跨沿诊断。释放后上游送不同 B。
    expected: >-
      下一时钟前稳定后查 io_req_ready=1，io_resp_valid、io_chi_tx_req_valid、io_chi_tx_dat_valid、io_chi_rx_dat_ready、io_pCrd_query_valid、io_waitOnReadReceipt、io_isRead 均为 0。高电平期双高不建立 UID。复位释放后静默无旧资格，新 B 双高才建账。
    oracle: >-
      P-RESET 候选资格向量与复位前后独立入口账本。沿间比对检出同步才撤销、复位期误记及老状态残留。无效 payload 无清零预期。
    completion: >-
      核销本地未清义务，已产生的对外握手留到 S-RESET-ISOLATION 对账。B 独立验证首发字段、适用数据及响应、消费并释放。
    status: active
  - id: S-LEGAL-INPUT
    requirement: MMIO-LEGAL-INPUT
    behavior_group: G-INGRESS
    checkpoints: [C-LEGAL-INPUT]
    stimulus: >-
      待上游生产者提供当前入口编码实例，按合同从空闲和满槽两类前态驱动 io_req_valid 与 io_req_bits_opcode/size/source/address/user_memBackType_MM/user_memPageType_NC/mask/data/corrupt。
    expected: >-
      逐个 N^- 比对生产者输出、等待时的有效载荷、入口双高及后续相关 TXREQ/TXDAT/响应。识别真实 opcode、size 单位、对齐/跨界、源地址/ID 高位、mask 与错误注入边界，剔除错误归类的保留码。
    oracle: >-
      待提供当前上游生产者合同及编码实例。现有字段位宽与 RTL2Spec 候选行为只约束可驱动空间。
    completion: >-
      独立确认每类入域和出域后更新场景，并以真实可达向量对账和完成。
    status: deferred
    reason: "OPEN-CONTRACT。缺当前上游及设计负责人的合同版本、正向向量、等待保持和保留码规则。影响正常域和硬件验收，取得启动输入并重启确认后由验证负责人补定向用例。"
  - id: S-PARENT-RETURN
    requirement: MMIO-PARENT-RETURN
    behavior_group: G-RETURN
    checkpoints: [C-PARENT-RETURN]
    stimulus: >-
      取得当前真实父实例后，以 A/B 的 TXREQ 实际接受建立身份。由 CHI 返回生产者按合同送正确、最早、重复和错归属的可分类对照。若合同允许 RXDAT 等待，构造 io_chi_rx_dat_valid=1 且 ready=0 的合法前态，并保持至双高。
    expected: >-
      父级消费者按 N^- 对完整返回身份、路由槽、去重和投递沿对账。对 RXDAT 从首个等待沿至接受沿逐沿比 io_chi_rx_dat_valid 及 io_chi_rx_dat_bits_data/dataCheck/poison/respErr，沿上仅双高一次接受。RXRSP 仅记投递及沿后 TXDAT、query、读等待和上游后果。禁止错 UID/旧包或重复副作用。
    oracle: >-
      待当前父层、对端的身份路由、并发及等待合同。RTL2Spec 的 CK-INPUT 是候选生产者义务。S-RXDAT-HOLD 的台内约束无法验真实生产者。
    completion: >-
      父级和对端须核对每个真实返回交付、丢弃或重放的结算，提供合法保持历史或给出受阻不可达的合同依据，以及必要的直接接纳或上层对账证据。
    status: deferred
    reason: "OPEN-PROVENANCE、OPEN-ENV。当前父级和对端负责人须补真实连接、拍序、去重、持稳与集成证据。影响等待保持、合法并发、RXRSP 接纳与返回归属。"
  - id: S-PARENT-CREDIT-ID
    requirement: MMIO-PARENT-CREDIT-ID
    behavior_group: G-CREDIT
    checkpoints: [C-PARENT-CREDIT-ID]
    stimulus: >-
      父级 ID 与信用生产者各为已发的 A/B 提供不同身份和不同 srcID/pCrdType，分别构造正确匹配及只错一个键。包含等待、同拍候选授予及重发。
    expected: >-
      在实际 TXREQ 双高沿核对全宽发送身份、父级分配与选择，逐沿核对 io_id 稳定窗、io_pCrd_query_valid、有效键、io_pCrd_grant 的路由及后续重发。错键不得给其他 UID 发送机会。
    oracle: >-
      待父级身份与仲裁合同、当前接线及真实消费者全宽字段。叶级仅见 1 位实时 ID、12 位零扩展和 1 位 grant。
    completion: >-
      证明不同 UID 的匹配/不匹配、保持期和实际授信重发及各自终态，含合法同沿窗口确认。
    status: deferred
    reason: "OPEN-ENV。父级仲裁和 ID 分配负责人须提供全宽、重拼接、稳定窗、信用路由和同拍可达证据。影响多条目身份及信用归属。"
  - id: S-PROTOCOL-FIELDS
    requirement: MMIO-PROTOCOL-FIELDS
    behavior_group: G-WRITE
    checkpoints: [C-PROTOCOL-FIELDS]
    stimulus: >-
      协议/设计方给出当前允许的请求、数据和返回向量，以真实 CHI 与上游生产者分别改变有语义字节、属性、dataCheck、poison、respErr，再配干净向量。前态按同一事务实际发送和匹配规则建立。
    expected: >-
      对端在真实有效沿比较完整 flit 与叶切点 io_chi_tx_req_bits_*、io_chi_tx_dat_bits_*、io_chi_rx_rsp_bits_*、io_chi_rx_dat_bits_*，上游在消费沿核对实际读取的 io_resp_bits_data/denied/corrupt。确认读出 64 位、全拍校验贡献及非读 data 的语义。缺位不补零，不以候选输出反推条款。
    oracle: >-
      待当前协议版本、独立编码/错误条款及父级字段补齐/裁剪证据。固定候选向量仅支持局部比较。
    completion: >-
      逐字段和异常历史确认预期适用域，完成独立向量对照及完整消费者端对账，定位欠接线或确有依据的裁剪。
    status: deferred
    reason: "OPEN-CONTRACT、OPEN-PROVENANCE。协议/设计与集成负责人须补适用条款、字段全宽和上游消费证据。影响候选行为的独立验收和完整 flit。"
  - id: S-PARENT-PROGRESS
    requirement: MMIO-PARENT-PROGRESS
    behavior_group: G-RESULT
    checkpoints: [C-PARENT-PROGRESS]
    stimulus: >-
      父级及对端对在途 A/B 施加允许的目标 ready 背压、延迟返回、欠信用和上游等待，在具有合同规定公平性及缺该前提的历史分别观测。
    expected: >-
      从实际仲裁、TXREQ/TXDAT/RXDAT、响应各双高沿、返回投递及 grant 时间线逐 UID 对账。叶块 io_req_ready/读等待只作本地佐证。查漏服务、重复发包或未交付，按独立时限判定。
    oracle: >-
      待当前调度、有界完成或公平性合同。受控有限台内窗口只支持最后义务交付后的本地比较。
    completion: >-
      父级和对端提交受支持的两事务恢复、次序和完成证据，明确允许停等的前提与终态。
    status: deferred
    reason: "OPEN-ENV。父级与对端调度负责人须提供公平性、返回和 ready 限期或服务假设、集成时间线。影响系统延迟、顺序与无饥饿结论。"
  - id: S-RESET-ISOLATION
    requirement: MMIO-RESET-ISOLATION
    behavior_group: G-RESET
    checkpoints: [C-RESET-ISOLATION]
    stimulus: >-
      父级和对端建立已对外接受 A 且旧 flit 或 grant 仍在途的前态，由复位源按合同断言和释放 reset，静默、排空或隔离后接收异身份 B。
    expected: >-
      在真实路由/提交和各握手沿比 A/B 世代，查旧返回/信用不会归入 B，且 A 已发生对外写副作用有规定的终态。叶级复位资格和 B 消费作局部佐证。
    oracle: >-
      待当前复位分发、取消/排空、外部提交及世代路由合同。现有切点无 epoch 或取消回执。
    completion: >-
      设计与集成方逐世代结算旧 flit、grant、已发 A 和新 B，核对实际最早新接受窗口及接纳边界。
    status: deferred
    reason: "OPEN-CONTRACT、OPEN-ENV。设计与集成负责人须提供复位行为、对端终态及隔离证据。影响跨世代验收与外部副作用责任。"
  - id: S-PRESENT-DBID-ONLY
    requirement: MMIO-UPSTREAM-PRESENT
    behavior_group: G-RESULT
    checkpoints: [C-PRESENT]
    stimulus: >-
      在从空闲开始的正常候选写链中，检查 TXDAT 启用必须先取得 DBID。
    expected: >-
      无可从公开正常握手构造的单欠 DBID 前态。用 S-PRESENT 的同时欠 DBID 和 TXDAT 查实际的边界。
    oracle: >-
      P-TXDAT 和设计规格 C-PRESENT 的前提。
    completion: >-
      若独立合同或未来接口改变 TXDAT 授权关系，由验证负责人复核该单元格及场景。
    status: deferred
    reason: "正常候选 TXDAT 必须先受 DBID 解锁。该组合无正常前态，保留可达欠项三例。"
  - id: S-RESET-FLUSH
    requirement: MMIO-RESET-LOCAL
    behavior_group: G-RESET
    checkpoints: [C-RESET-LOCAL]
    stimulus: >-
      当前捕获接口无独立 flush、redirect 或 cancel 输入，父级若提供上游取消功能，按其最终接口构造历史。
    expected: >-
      现有叶切点接受 reset。独立取消应由实际提供者和消费者的接口另行对账。
    oracle: >-
      实际捕获端口 L46–111 和设计规格 G-RESET 的分层。
    completion: >-
      父级及系统验证承接独立取消及其副作用检查，复位隔离仍按 S-RESET-ISOLATION 补证。
    status: out-of-domain
    reason: "超出当前叶切点接口。上游/父级承担适用的独立取消动作及终态观察。"
```

## 2026-11-16 骨架记录（历史）

# MMIOBridgeEntry — Verification spec

状态：草稿，尚未实现验证。

## 范围与假设

TODO

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|

## 完成条件与缺口

TODO
## 接入状态（2026-11-16）

`l2/mmio_bridge_entry` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
