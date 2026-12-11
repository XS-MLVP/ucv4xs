# MMIOBridgeEntry 设计合同

## 当前接入（2026-12-06）

现有 `l2/mmio_bridge_entry` DUT 使用 `public-292ba8ef6 / DefaultConfig`，top `MMIOBridgeEntry`。UCAgent task77 的规格和六职责实现接入现有 `testbenches/mmio_bridge_entry/`，通过仓库 `ucv build/run` 独立重建和测试。工作流最终状态、原签名、当前 build、节点保留和覆盖明细见[来源与验收索引](../../../manifest/mmio-bridge-entry-ucagent-v2.json)。工程唯一 conftest 注册带 DUT 前缀的 fixture，功能用例通过公开事务环境执行。

以下保留原任务接受正文中的来源路径、时间及阶段边界；`inputs/`、`ut_project/`、`tests/` 和阶段性未运行描述不是仓库当前执行结论。当前仓库测试位于 `testbenches/mmio_bridge_entry/tests/`。历史骨架原文保留在文末。独立生产合同 OPEN、推断判据和系统验收范围沿用原正文；已完成的叶级运行不代替生产协议批准或系统签核。

## UCAgent 接受正文


# mmio_bridge_entry 设计规格

本合同整理 DUT 责任、行为分组、要求、公开功能点和检查点。协议及集成待确认项见 `requirements`，来源逐行映射和复核状态见文末。原生构建、仿真、回归和覆盖均待执行。

## 验收对象与配置

工作项 `dut:l2/mmio_bridge_entry`，模块 ID `M-07226b6d6309`。局部原生 top 为 `MMIOBridgeEntry`。本次验收对象为 XiangShan `public-292ba8ef6` / `DefaultConfig`，commit `292ba8ef6aa8095595a480d08030cbfbd1947259`。构建源为 `inputs/rtl/MMIOBridgeEntry.sv`，单文件 437 物理行，SHA-256 `2926aad76e2a3c61056ad028bf62474b11b32b41fa4e72bb1f9e474d4bcae929`，文件头标识 `CIRCT firtool-1.149.0`。根 `workspace.json` schema 2 中 `public-e716c7658` 的 Scala 声明、父实例 `MMIOBridge.entries_0/1`、层次与生成选项只供历史追溯。当前父级实例、CHI 版本及生成选项留待 `OPEN-PROVENANCE` 核对。依据为 `INPUT-PROVENANCE.json`、`inputs/context/assignment.md`、`inputs/context/baseline.json` 与已登记原生构建配方。

此捕获顶层无可覆盖参数，固定单条目、48 位地址、64 位上游数据、8 位上游字节掩码、256 位 CHI 数据通道（四个 64 位 lane）、32 位 dataCheck 和 4 位 poison。`io_id` 为 1 位实时输入，TXREQ `txnID` 为 12 位。MM/NC 为每事务字段。本阶段范围限于上述固定配置的公开切点，其他生成配置、系统实例和全核验收另行取得证据。端口共 64 个，29 入、35 出。依据为实际 RTL 第 46–111 行、捕获端口表及 RTL2Spec 附录 A/B。

## 实际输入与工程入口

`UTProject inspect` 返回 `provided`，登记 `inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md`、`inputs/rtl2spec/MMIOBridgeEntry_document_quality_review.md` 和实际 RTL。`UTProject scaffold` 返回 `ok: true`、`adopted: true`、`created: []`，沿用 `ut_project/workspace.json`、`ut_project/pytest.ini` 及现有规格路径。磁盘 `results/input_inventory.json` 已与 `inspect` 一致，取代此前 `derive` 空骨架。`UTProject audit(inputs)` 返回 `ok: true`。

| 入口 | 盘点结果与后续责任 |
| --- | --- |
| `ut_project/workspace.json` | 实际活动映射为 schema 2 单 DUT，`testbench` 为 `mmio_bridge_entry`，bench 为工程根 `.`。设计及验证规格分别位于 `docs/spec/design/` 与 `docs/spec/verification/` 下的同名文件，验证规格仍为骨架。 |
| `ut_project/conftest.py`、`ut_project/env/__init__.py` | 已登记的 fixture 和环境入口。盘点时两文件均缺，环境阶段接入真实 DUT 和唯一 fixture 注册点。 |
| `ut_project/tests` | 目录与 `pytest.ini` 的 `testpaths` 已存在，尚无活动用例或本基线 smoke 结果。上下文 README 的旧 `testbenches/mmio_bridge_entry` 和显式失败占位仅为历史说明。 |
| `ut_project/dut`、`ut_project/results` | 盘点时尚无原生包、构建回执或回归记录。`ut_dut_package` 为 `null`，后续按登记配方构建及核验导出。 |

实际 `ucagent-ut.yaml` 配方指定 `source_file=inputs/rtl/MMIOBridgeEntry.sv`、`top=MMIOBridgeEntry`、`filelist=[]`、`include_dirs=[]`、`rtl_defines=[]`、`timing=false`、`jobs=2` 及 `build_timeout=1800` 秒。回归配置为 seed 1、1 worker、超时 1800 秒，启用 reference model、原生 line 覆盖及覆盖批预检，关闭 mock components。实际 wrapper、原生种子传递、预处理选项和构建闭包留给后续构建与执行核对。

## 验收材料的证据信用

`INPUT-PROVENANCE.md/json` 所列 `task-000006` 的 `validation_signature` 与本地 `inputs/rtl2spec/validation.json` 的 `signature` 字段一致，均为 `a29db5c3b7d786ec58fbdb9d7dd9ca9cdd9523fb0f209504c5c6ca6d0235c84e`。本次对账为签名字段一致性及本地字节指纹核对。验收清单的九个 `artifact_sha256` 条目均与对应本地文件匹配。`inputs/context/` 的五个文件与 `evidence/manifest.json` 的 `source_state` 摘要一致。实际 RTL 与原始捕获副本同哈希，预处理副本和 source map 是另有指纹的派生证据。manifest 中原取证路径以及原任务的 `rtl2spec.json`、包外闭包收据按溯源引用处理，当前本地包未提供该配置原件和收据。

RTL2Spec `Generic` 为静态取证标签，manifest 的 `source_baseline` 是取证输入集合摘要。`validation.json` 的 `checks.ok=true` 证明文档验收通过，`semantic_proof`、`simulation`、`formal` 均为 `Unrun`。RTL2Spec 正文与 `semantic_review.json` 可支撑 `inferred` 实现行为、端口映射和待核风险。独立正确性须由适用的独立规格、协议或批准的接口合同逐条支持 expected，记录版本和条款，并用正反对照核验 checker。独立依据应来自启动时已提供且内容未变化的文件，缺项保持 `open` 或 `inferred` 并跟踪下一动作。工程自写文档、RTL 派生模型和历史 PASS 的信用限于各自的规划、实现对照或历史说明。

## 局部 DUT 责任与父级交接

| 数据或控制交接 | 本层计划检查 | 父级或对端承接和观察限制 |
| --- | --- | --- |
| 上游请求、响应 | 单条目接受、保持、结果呈现与消费、最后义务满足后释放，分别观察入口 `valid/ready`、响应 `valid/ready` 和入口 `ready` 恢复。 | 上游生产者的 opcode、size、地址对齐、mask 合法域和等待保持需当前合同。父级负责多条目选择、顺序及上游返回路由。 |
| CHI TXREQ/TXDAT 与 RXRSP/RXDAT | 本条目字段转换、各握手的边沿关系、合资格返回的局部后果、读写 lane/掩码、校验、poison 与 denied/corrupt。 | 父级或 CHI 对端负责交付匹配返回、重复和时序约束、完整 flit 字段及通道协作。RXRSP 为 valid-only，无 ready、返回事务 ID 或公开接纳脉冲。只能结合已观察历史及 TXDAT、上游结果、信用或等待后果间接判断。 |
| `io_id`、信用查询/grant、读分类与等待 | 检查实时 ID 映射、查询键与有效期、grant 后同事务的重发资格和请求字段、读分类和等待电平。 | 父级负责条目 ID 分配及阻塞期间稳定性、信用匹配与仲裁、多条目资源和系统进展。单比特 grant 无路由身份，读等待也无独立完成脉冲。 |
| `clock`、`reset` | 握手使用上升沿前取值，边沿后检查结果。高有效异步复位稳定后观察资格撤销及下一事务恢复。 | 父级负责复位产生与隔离旧返回。公开切点无独立 flush/redirect/cancel 输入，复位期 ready 不单独构成一次事务接受，部分无显式复位的存储和无效负载不要求清零。 |

责任表的合同侧依据为 `inputs/context/current_verification_spec.md:17–21`，其只规定本层与父级的责任拆分。事务细节从名为 `P-*` 的 RTL2Spec 条款与实际捕获反查，按下文的依据状态使用。端口 `valid` 本身不保证目标接受。

## 端口方向、宽度与已知读写者

`I/O` 均以 DUT 为参照，数字是位数。表内 payload 后缀拼接对应的 `*_bits_` 前缀即精确 RTL 名称。64 个端口均为无符号 packed 标量或向量，向量低位为 bit 0，无 inout/unpacked。实际声明为 `inputs/rtl/MMIOBridgeEntry.sv:46–111`，逐字段与 `inputs/rtl2spec/evidence/ports.csv`、`ports.md` 及 RTL2Spec 附录 A 对照。下文行号均为该实际 RTL 物理行，除非另标文件。`source_map.json` 把取证预处理视图映回原捕获行，原路径为采集侧路径。此表登记捕获顶层，后续 wrapper 阶段须核验实际 Python 导出与签名，配置或基线变化时重查字段存在性、位宽及关联义务。

| 接口与顶层行 | 实际字段及位宽 | 已知本层写者、读者与语义精度 |
| --- | --- | --- |
| 时钟复位 L47–48 | I `clock(1)`、`reset(1)` | L207–235 的资格控制用时钟上升沿及高有效异步复位。L236–298 的存储只取时钟上升沿，未受异步清零统一控制。父级复位源和释放条件待确认。 |
| 入口 `io_req_*` L49–59 | I `valid(1)`、`opcode(4)`、`size(2)`、`source(5)`、`address(48)`、`user_memBackType_MM(1)`、`user_memPageType_NC(1)`、`mask(8)`、`data(64)`、`corrupt(1)`，O `ready(1)` | L125–142、L152–154、L203–246 用双高采样，opcode 化为读分类及写义务，其余锁存。48 位地址原样流向 TXREQ 并选 lane，5 位 source 原样回送，2 位 size 不在本层重编码。mask 按 byte，单比特 corrupt 影响写出。父级可交付的编码及地址域待确认。 |
| 上游 `io_resp_*` L60–67 | I `ready(1)`，O `valid(1)`、`opcode(4)`、`size(2)`、`source(5)`、`denied(1)`、`data(64)`、`corrupt(1)` | L156–157、L224、L364–375。DUT 产生响应资格及编码，上游消费与释放各记一次。公开错误是两位各自独立的标志，读 data 只观察一个 lane，非读 data 无清零保证。真实消费者语义待确认。 |
| TXREQ `io_chi_tx_req_*` L68–78 | I `ready(1)`，O `valid(1)`、`txnID(12)`、`opcode(7)`、`size(3)`、`addr(48)`、`allowRetry(1)`、`order(2)`、`pCrdType(4)`、`memAttr_device(1)`、`memAttr_ewa(1)` | L155、L221–222、L376–386。发送记录由目标握手更新。size 为两位零扩展，12 位 txnID 高 11 位为 0、低位来自实时 `io_id`。MM/NC 来自入口锁存。完整 flit 的其他字段及父级构造待核。 |
| RXRSP `io_chi_rx_rsp_*` L91–97 | I `valid(1)`、`srcID(11)`、`opcode(5)`、`respErr(2)`、`dbID(12)`、`pCrdType(4)`、`traceTag(1)` | L144–151、L201、L225–231、L249–258、L297。对端提供 valid 和字段，本层有内部采样资格。`srcID` 是来源节点键或 TXDAT 目标，`dbID` 是写数据要用的标识。两者均不能证明输入返回属于哪笔 TXREQ。无 ready、匹配用返回 TxnID 或命中脉冲。 |
| 信用和分类 L104–110 | I `io_id(1)`、`io_pCrd_grant(1)`，O `io_pCrd_query_valid(1)`、`io_pCrd_query_bits_pCrdType(4)`、`io_pCrd_query_bits_srcID(11)`、`io_waitOnReadReceipt(1)`、`io_isRead(1)` | L228–234、L249–254、L377、L431–435。ID 实时读取，query 由等待状态和所存键驱动且无 ready。grant 只有一位，无键回传或接受确认。读分类是锁存电平，读等待是欠回执且发送记录有效的组合电平。 |
| TXDAT `io_chi_tx_dat_*` L79–90 | I `ready(1)`，O `valid(1)`、`tgtID(11)`、`txnID(12)`、`respErr(2)`、`ccID(2)`、`dataID(2)`、`traceTag(1)`、`be(32)`、`data(256)`、`dataCheck(32)`、`poison(4)` | L158–200、L223、L249–252、L297、L387–429。存储的返回 srcID、dbID、traceTag 直接供已启用写 beat，入口数据按地址 lane、BE 和 byte 校验展开。完整数据 flit 的缺字段由当前父级合同澄清。 |
| RXDAT `io_chi_rx_dat_*` L98–103 | I `valid(1)`、`respErr(2)`、`data(256)`、`dataCheck(32)`、`poison(4)`，O `ready(1)` | L143、L202、L227、L247–248、L255–296、L370–375、L430。接收整拍，语义观察为 64 位选中 lane 和两个汇聚标志。地址、opcode、返回事务身份等不通过此口输入。 |

## 从合同到切点的未证明义务

独立侧核对了 `inputs/context/assignment.md:18–33`、`inputs/context/current_design_spec.md:5–30` 及 `inputs/context/current_verification_spec.md:17–21`。这些原始资料支持当前验收对象、分层及验证约束。合法域、协议编码和逐行为 expected 仍缺，因此本轮没有 `confirmed` 行为。RTL2Spec 质量报告「源码复核发现」与 `semantic_review.json` 的八个 `P-*` 仅作同源交叉定位。清单 `related_sources=[]`，所见读写者限于下表及端口表列出的叶块逻辑。历史 `E-HISTORY` 指向 `XSCache/src/main/scala/coupledL2/MMIOBridge.scala:69`、`XSTop.core_with_l2.l2top.inner_l2cache.mmioBridge.entries_0`，根登记亦列 `entries_0/1` 在历史父块的 L860/L926。历史单核、CHI E.b、OpenLLC、`--fpga-platform --reset-gen` 均属 `public-e716c7658`，当前接线、时序、读写者和裁剪理由仍待验证，无证据判定是遗漏接线还是有意的切点裁剪。

| 需求 ID 与应有语义 | 已知写者、读者及可见精度 | 影响与关闭条件 |
| --- | --- | --- |
| `MMIO-LEGAL-INPUT` 上游合法事务、字段单位和保持 | 上游 producer 当前源码未提供。本层 L203–246 可解码/锁存 4/2/5/48 位的 opcode/size/source/address 与其他 payload。目标 size 是 3 位中的低 2 位承接，高位固定为 0。MM/NC 可直接驱动，各组合的生产可达性未知。 | 端口能编码的范围不足以确立合法域。`OPEN-CONTRACT` 由上游及设计负责人提供当前 opcode、size 单位、对齐/跨界、地址高位、source 范围、MM/NC、mask 与 corrupt 规则及背压保持合同，并给出生产者构造实例。 |
| `MMIO-PARENT-RETURN` RXRSP 接纳与 RXRSP/RXDAT 归属 | RXRSP 生产者和路由未见。L144、L201 只给本层内部资格，srcID/dbID 另供 TXDAT/信用，未做返回身份比较。RXDAT 的 ready 只证明能接收；对端投递的身份及多条目/复位世代不可见。 | 单条目 UT 可用合法历史与差异性副作用间接判断 RXRSP，无法直接给出未命中原因、接纳次数或是否匹配。`OPEN-PROVENANCE/ENV` 由父级提供当前实例连接、匹配与去重规则、最早响应拍及并发时间表，并用集成检查证明。若需独立接纳证据，由设计评审可用的观察点或在上层对账，保持公开切点约束。 |
| `MMIO-PARENT-CREDIT-ID` 信用归属及 TXREQ 身份精度 | L249–254、L431–433 输出 11+4 位查询键，L228 只采 1 位 grant。L377 直接用 1 位 `io_id`，自身无锁存，发送记录使用握手 L221–222。当前信用仲裁与 ID 分配源码均欠缺。 | 无法局部认定 grant 命中键或发送身份全宽已满足。`OPEN-ENV` 由集成方提交当前 TXREQ ID 分配和重拼接规则、稳定窗口、信用匹配和同拍 grant 可达性，提供以父级消费者实际使用字段为准的时序证据。 |
| `MMIO-PROTOCOL-FIELDS` 目标 flit 和错误语义 | L376–429 构造公开 TX 字段。L255–296 聚合 RX 错误，L370–375 只向上游给一条 64 位 lane 和 denied/corrupt。RXDAT 的其余 lane 不可逐位从上游恢复，校验贡献只能用单一差异间接观察。 | 当前 CHI 版本、完整 flit/字段位宽、缺字段是由谁补齐或被消费者省略、字节编码和异常规则均缺独立依据。`OPEN-CONTRACT/PROVENANCE` 由协议/父级提供当前条款、完整字段的读写线路及上游对两种错误的消费合同。按独立公式或向量关闭可观察部分，仍需证明更宽字段或归属的部分留给上层。 |
| `MMIO-RELEASE`、`MMIO-PARENT-PROGRESS` 消费、资源释放及进展 | L152–157、L223–230、L434。响应消费可直接采到。释放与内部未清义务无独立脉冲，通过 `io_req_ready` 回升和下一笔身份观察。`io_waitOnReadReceipt` 降低还可能来自 RetryAck 或复位。 | `OPEN-ENV` 由上游和父级提交调度、ready、返回、信用的公平性及有界完成合同。后续 checker 在对端按约交付的有限窗口分别结算响应、回执、释放与新接纳，无固定系统周期承诺。 |
| `MMIO-RESET-ISOLATION` 在途取消及防旧包串入 | L207–246 复位资格，部分元数据留存。接口无 epoch、flush/redirect 或取消确认。`io_req_ready` 复位可高；复位后新请求打开接收资格时缺返回身份过滤。 | 局部可看资格撤销及新事务，但旧返回隔离和对端不可撤回动作需系统证明。`OPEN-CONTRACT/ENV` 由集成方提供复位分发和静默/排空合同、旧包处理和跨层带外隔离证据，分别结算复位前已对外发生的接受。 |

观测缺失项保持未证明。后续环境既不合成一个 RXRSP 握手，也不为缺字段补零。端口匹配和单条目实验不能替代消费者合同。目前实际捕获无断言或绑定声明可作为补充观察。RTL2Spec 的 `CK-*` 属性仍是计划，未编译或执行。

## 事务历史与采样约定

- 以 `N^-` 表示 `clock` 第 N 个上升沿前的稳定快照，`N^+` 表示该沿后逻辑稳定时的快照。入口、TXREQ、TXDAT、RXDAT 和上游响应用各自 `valid && ready` 在同一 `N^-` 快照登记五类握手，reset 有效窗口另记。RXRSP 记录投递和候选效果，信用以输入 grant 在沿上取样，query 与读等待按有效电平观察。沿后产生的资格最早供下一上升沿使用。
- 事务前态从复位及公开握手建立。以入口握手分配验证身份，记录其首发、重发、相符返回、消费和释放，重发不分配新身份。暂用 `0x4` 读、`0x0/0x1` 写建立保守候选主路径。读按 TXREQ 已接受后，再送匹配 RXDAT 及 ReadReceipt；写按 TXREQ 已接受后，再送匹配合并完成/DBID，或在单独完成和 DBID 的顺序确认后使用分离返回。RetryAck 仅安排给首发已接受且允许 Retry 的事务，授予归属由候选环境安排。正常候选保持等待中的输入，固定当笔 `io_id`，避免旧包、重复与跨事务交错。这些构造均须经 `MMIO-LEGAL-INPUT`、`MMIO-PARENT-RETURN`、`MMIO-PARENT-CREDIT-ID` 对应生产者合同确认。
- 最小候选历史可逐沿布置。读例在 N 接收入口，N+1 接受 TXREQ，N+2 接收 RXDAT，N+3 消费读结果，N+4 投递匹配回执并观察 ready 恢复。写例在 N 接收入口，N+1 接受 TXREQ，N+2 投递 `0x5`，N+3 接受 TXDAT，N+4 消费写结果并观察 ready 恢复。例中省略的背压可在对应握手前加入。后续样本须选当前合同支持的地址、size、属性和对应返回；这些时间戳用于说明可构造的前态，实际生产拍序待确认。
- 从叶块状态变化反查一组诊断路径。可驱动其它入口码、等待中无动作 RSP 码、首发或重发接受同拍提前返回、重复回包、前置 grant、阻塞中变 ID、复位期 valid。完成型 RSP 与读 DAT 的 Err 优先级也用此类探针。另对宽度边值、零 mask、MM/NC 组合和错误注入保留独立合法性判定。诊断仅描述捕获行为，生产合法性待定，单列场景和结果。前态仍通过公开历史构造。

| 候选时序 | 同拍与跨拍区分 | 对应需求与公开观察 |
| --- | --- | --- |
| 入口预置到首发，再到返回资格 | 入口在 N 接受，首发最早 N+1 接受。首发或重发接受与返回同在 N 时，新建发送记录只能供 N 之后使用。RXRSP 不因该沿刚握手而采纳，RXDAT 该沿 ready 仍低。 | `MMIO-ENTRY-ACCEPT`、`MMIO-TXREQ-ACCEPT`、`MMIO-RXRSP-GATE`、`MMIO-RXDAT-ACCEPT`。用读等待、补送匹配回执以及 RXDAT 的实际握手区分早送和后送。 |
| 完成、DBID 与写数据 | 单个 `0x5` 的完成与 DBID 在同沿生效。若此前已由 DBID 类返回取得发送资格，`0x4` 与 TXDAT 接受可在同沿结算。首次 DBID 不能在其采样沿新建 TXDAT 握手。完成和 DBID 分拍先后另列，待合同确认。 | `MMIO-RXRSP-DECODE`、`MMIO-TXDAT-ACCEPT`、`MMIO-UPSTREAM-PRESENT`。对照 TXDAT 有效与上游结果呈现，分别记录接受。 |
| RetryAck 与 grant | 同拍 grant 赢得信用状态，沿后可直接给重发资格。欠信用后到 grant 时，边沿前仍查询且没有重发资格。先前已经结束的 grant 脉冲不会缓存成未来信用。 | `MMIO-CREDIT-WAIT`、`MMIO-CREDIT-REISSUE`。对照 query 键、有效期、首发及重发两个 TXREQ 接受。前置脉冲作诊断。 |
| 读数据、回执与错误 | ReadReceipt 可作为先、同、后三种候选，与 RXDAT 握手分别计。完成型 RSP 和 DAT 同拍时，RSP 分支决定 denied 的本拍增量，DAT 仍更新 corrupt。分拍则保留已置错误。 | `MMIO-RXRSP-DECODE`、`MMIO-RX-ERRORS`、`MMIO-UPSTREAM-PRESENT`。用 DAT Err3 与完成 RSP Err0，初始 denied=0，区分优先级错误。再以分拍、有效 RSP Err2 后无错 DAT 区分错误被清除。错误并发与跨类返回保留诊断。 |
| 呈现、消费、释放 | 最后一项呈现条件在 N 满足，N^+ 才有响应 valid，最早 N+1 消费。回执先于、同于或晚于消费分别追踪。最后未清义务在 N 满足，N^+ ready 回升，挂起的第二笔最早 N+1 接受。 | `MMIO-UPSTREAM-PRESENT`、`MMIO-UPSTREAM-CONSUME`、`MMIO-RELEASE`。看两个握手和 ready 的边界，尤其读已消费仍欠回执时无重复响应。 |
| 复位与旧事务 | 在两个时钟沿之间断言 reset，稳定后观察资格撤销。高电平期可见 ready 高，控制状态维持复位。复位释放后靠新的入口握手建立事务。 | `MMIO-RESET-LOCAL`、`MMIO-RESET-ISOLATION`。隔离旧返回，用不同 source/address/data 的新事务确认无旧副作用。 |

## 来源映射与后续承接

下表把接收、持有、交付与取消逐一映射到同一 YAML。取证条款在 `inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md`「功能行为」及附录 C，附录 D/E 的 CK/CASE 仅为后续分组和检查点的线索。本轮状态统一为待执行。缺独立依据、合法域或观察精度的条目先处置对应 OPEN，再同步行为分组、检查点和场景。当前可先按候选规则规划有区分性的正反对照。

| 功能链与现有条款 | 本层需求与责任 | 独立语义和上下游承接 |
| --- | --- | --- |
| `P-INGRESS` → `P-TXREQ` | `MMIO-ENTRY-ACCEPT`、`MMIO-ENTRY-DIAG`、`MMIO-TXREQ-FIELDS`、`MMIO-TXREQ-ACCEPT` | `MMIO-LEGAL-INPUT`、`MMIO-PROTOCOL-FIELDS`、`MMIO-PARENT-CREDIT-ID`，上游保证合法输入，父级补齐并接受目标字段。 |
| `P-RXRSP` → `P-CREDIT` | `MMIO-RXRSP-GATE`、`MMIO-RXRSP-DECODE`、`MMIO-RXRSP-REWRITE`、`MMIO-CREDIT-WAIT`、`MMIO-CREDIT-REISSUE` | `MMIO-PARENT-RETURN`、`MMIO-PARENT-CREDIT-ID`，当前父级提供隔离、匹配与时序。 |
| `P-TXDAT`、`P-RXDAT` | `MMIO-TXDAT-ACCEPT`、`MMIO-TXDAT-LANE`、`MMIO-RXDAT-ACCEPT`、`MMIO-RXDAT-LANE`、`MMIO-RX-ERRORS` | `MMIO-PROTOCOL-FIELDS`、`MMIO-PARENT-RETURN`，当前上下游确认掩码、lane、校验、错误与顺序。 |
| `P-UPSTREAM` | `MMIO-UPSTREAM-PRESENT`、`MMIO-UPSTREAM-CONSUME`、`MMIO-RELEASE` | `MMIO-PARENT-PROGRESS`，父级处理多条目选择、顺序和消费时限。 |
| `P-RESET` | `MMIO-RESET-LOCAL` | `MMIO-RESET-ISOLATION`，父级处理对端已接受事务的终态与复位纪元。 |

## 行为族归属复核

独立上下文 L17–21 只支持叶块与父级责任划分。以该划分沿入口、目标、返回、消费者和复位生产者双向核对八条 P-* 与真实 RTL，保留原 17 inferred 和 6 open。补记 `MMIO-RXRSP-REWRITE`（inferred）以承接 P-TXDAT、P-RXRSP、P-UPSTREAM 明示的阻塞中改写，原返回门控及正常保持要求没有单独覆盖该后果。当前八族的叶块行为皆为 inferred，六条集成或协议义务为 open，父级真实结构与配置绑定留 `OPEN-PROVENANCE`，计划执行留 `OPEN-VERIFICATION`。生产者合法域与诊断路径分别审计。独立 flush/redirect/cancel 接口在本切点不适用，复位后的系统隔离仍需父级提供证据。

## 主要风险与覆盖范围

优先检查丢失、重复或串入下一事务，上游消费与条目释放混同，发送接受同拍返回误接纳，读数据与读回执分离导致占用误判，以及复位后旧事务副作用。重点覆盖首发/重发、信用查询和授予时序、读写背压及同拍竞争、有效字段和四 lane 字节映射、校验及错误累积与优先级。常规覆盖要求合法输入及可区分正误的结果，待确认的端口压力单列并保留其证据边界。行为分组及检查点见下方合同，测试场景实现和覆盖采样留待后续阶段。

| 覆盖类 | 目标与核对方法 |
| --- | --- |
| 原生 RTL | 当前实际构建的 line ≥ 99%、branch ≥ 99%、toggle ≥ 90%。以签名全量运行对应的原生数据及精确缺口审阅为准，未采指标保持 `not_collected`。437 行用于输入身份核对，原生分母以工具计数为准。 |
| 功能覆盖 | 每个正权重 cover group、point、cross 默认目标各 100%，显式例外须由验证合同有依据地声明。逐项追溯合法历史、实际事件、字段比较和完成义务。组级汇总或单纯命中不能代替逐项核对。必验场景及缺口审阅要求继续适用。 |

目标来自 `COVERAGE-POLICY.json`，与 `TASK-SUPERSESSION.json` 和当前原生阈值配置一致。缺口反馈至需求、场景/激励、观察或不适用依据。覆盖审阅记录精确点、影响和关闭动作，保留尚欠证据。

## OPEN 与退出约定

| OPEN | 影响 | 承接方及关闭条件 |
| --- | --- | --- |
| `OPEN-PROVENANCE` | 当前父级、生成选项、CHI 版本及 commit 到捕获字节的因果关系未独立证明。局部规划已有固定输入。 | 构建/集成负责人提供当前基线的生成与闭包收据、父级 RTL 或 Scala，并核对捕获 SHA-256。 |
| `OPEN-CONTRACT` | 独立合法域、编码、异常处理及关键 expected 尚缺，阻塞相关硬件通过结论。 | 设计/协议负责人提供当前适用规范与合法域审查，验证负责人逐项绑定独立预期。 |
| `OPEN-ENV` | 返回匹配、重复与时序、信用仲裁、ID 稳定、复位隔离、进展和 RXRSP 观察限制影响相关局部判断和集成验收。 | 父级集成负责人提交当前生产者/消费者约束和集成证据。局部验证补充合法间接观察或登记剩余盲区。 |
| `OPEN-VERIFICATION` | 构建、冒烟、功能、比较、完成义务、覆盖和归因均待实现和执行。 | 后续验证阶段按原生配方建立 wrapper、环境、参考模型及 checker、测试、覆盖和带证据的归因，绑定当前源码/构建/工具、实际种子、nodeid 与同轮覆盖。 |

输入和工程入口盘点为上一阶段交付。本阶段退出范围包含 DUT 责任与观察精度、行为分组与功能点、候选前态与检查点，以及来源追溯。分组与检查点见下方唯一结构化合同。独立合同或可观察性更新时，回补对应要求并同步受影响场景。当前真实构建、仿真、测试和覆盖均待执行。

用户允许交付含真实 `FAIL`、`ERROR`、`UNCERTAIN`、`OPEN` 和覆盖缺口的证据报告。逐项对账 `reached`、`checked`、独立 oracle、完成义务及正反对照。已执行但依据不足可标 `UNCERTAIN`，未运行或不可观察项留作残余。每项残余需有原因、影响、证据、承接方、下一动作、关闭条件和阻塞性，设施 `ERROR` 的修复与真实 DUT `FAIL` 的复现及归因必须可追溯。

硬件通过须满足正式验收条件，包括当前基线及配方的构建、冒烟与真实回归证据，必验场景在合法激励下有独立 expected、实际比较及事务完成证据，当前原生和功能覆盖达标且缺口有依据地关闭，并完成实际失败与 OPEN 的处置。未关闭的必验义务阻塞其对应硬件验收。

```yaml
kind: design
dut: mmio_bridge_entry
behavior_groups:
  - id: G-INGRESS
    behavior: 单条目接收、锁存和分类，保留码处理单列诊断
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-INGRESS'
    responsibility: 本层按入口握手分配条目及冻结载荷。上游确认合法编码、单位、对齐和等待保持。
    requirements: [MMIO-ENTRY-ACCEPT, MMIO-ENTRY-DIAG, MMIO-LEGAL-INPUT]
  - id: G-TXREQ
    behavior: 首发资格、属性转换和实际发送记录
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-TXREQ'
    responsibility: 本层构造并在目标双高沿登记发送。当前父级负责实际 ID 分配和目标调度。
    requirements: [MMIO-TXREQ-FIELDS, MMIO-TXREQ-ACCEPT]
  - id: G-RETURN
    behavior: 返回的历史资格、动作选择与重复改写边界
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-RXRSP'
    responsibility: 本层解码并通过后果观察。父级负责身份、路由、去重和允许拍序，RXRSP 接纳无直接可见点。
    requirements: [MMIO-RXRSP-GATE, MMIO-RXRSP-DECODE, MMIO-RXRSP-REWRITE, MMIO-PARENT-RETURN]
  - id: G-CREDIT
    behavior: 信用键、等待与同一事务重发
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-CREDIT'
    responsibility: 本层记录信用键并按采样的 grant 开放重发。父级承接 grant 匹配与完整发送身份。
    requirements: [MMIO-CREDIT-WAIT, MMIO-CREDIT-REISSUE, MMIO-PARENT-CREDIT-ID]
  - id: G-WRITE
    behavior: DBID 解锁写 beat，生成 lane、掩码、元数据及校验并交付
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-TXDAT'
    responsibility: 本层比较全部公开 TXDAT 字段及写接受。协议及集成方确认完整 flit 和消费者语义。
    requirements: [MMIO-TXDAT-ACCEPT, MMIO-TXDAT-LANE, MMIO-PROTOCOL-FIELDS]
  - id: G-READ
    behavior: 整拍接收、公开读 lane 和读写错误归集
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-RXDAT'
    responsibility: 本层记录 RXDAT 接受，比较读 lane 和公开错误。对端保证返回归属，协议方确认错误规则。
    requirements: [MMIO-RXDAT-ACCEPT, MMIO-RXDAT-LANE, MMIO-RX-ERRORS]
  - id: G-RESULT
    behavior: 结果呈现、上游消费、资源释放及后继事务
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-UPSTREAM'
    responsibility: 本层按各类义务产生响应和入口可用性。父级及对端承接多条目仲裁、顺序、公平性和进展。
    requirements: [MMIO-UPSTREAM-PRESENT, MMIO-UPSTREAM-CONSUME, MMIO-RELEASE, MMIO-PARENT-PROGRESS]
  - id: G-RESET
    behavior: 异步取消本地资格并从新入口恢复
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-RESET'
    responsibility: 本层撤销资格并重启首发。系统层决定已外发义务终态与旧包隔离。
    requirements: [MMIO-RESET-LOCAL, MMIO-RESET-ISOLATION]
requirements:
  - id: MMIO-ENTRY-ACCEPT
    precondition: 复位释放且条目空闲。从已接受的候选读 0x4 或写 0x0/0x1 生产者样本选不同载荷，目标可背压。若首笔在途，保持不同的第二笔等待。
    statement: 入口只凭自身握手接收一笔，登记读分类和对应的读数据/回执或写数据/完成/DBID 义务。保存 size、source、address、MM、NC、mask、data、corrupt。满条目时第二笔不能覆盖第一笔。读分类保持到下一次入口接受或复位。
    observation: 比较 io_req_valid/ready、io_isRead 及该笔后续 TXREQ、TXDAT 和上游响应中的可见字段，逐笔核对接受次数。以不同载荷区分被锁存的数据和实时输入。
    timing: N^- 双高且 reset 低时接受，N^+ ready 撤销并给出新分类。目标首次接受最早 N+1，满条目时无本拍释放直通。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-INGRESS'
    basis: inferred
    next_action: 上游负责人提供当前合法请求样本及保持约束。验证在首发目标背压、满槽待第二笔和下一笔接受处分别建检查点，RTL L125–157、L203–246。
  - id: MMIO-ENTRY-DIAG
    precondition: 从复位空闲构造单笔已知非 0x0/0x1/0x4 入口码，例如 0xF。仅作端口诊断，生产者合法性未确认。
    statement: 该类码仍可被入口接受，被分类为非读且无新增读、写数据、完成或 DBID 义务。候选行为允许非读响应和目标请求同时呈现，条目仍需两侧均接受后释放。
    observation: io_isRead、TXREQ 与上游响应各自的 valid/ready，以及无 TXDAT 资格、入口 ready 回升。
    timing: 入口 N 沿接受后可同时见两个 valid，独立采其各自后续握手，释放在两项均完成的沿后可见。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-INGRESS'
    basis: inferred
    next_action: 依据 RTL L152–157、L203–231 保留诊断。向上游负责人确认保留码的可达性和预期处置，再决定场景能否进入合法域。
  - id: MMIO-TXREQ-FIELDS
    precondition: 候选读或写已从入口接受，首发待接受。父级对整笔请求提供稳定 io_id，入口握手以外可改变实时入口 payload 以验证隔离。
    statement: TXREQ 读 opcode 为 0x04，写为 0x1C。addr 传 48 位锁存地址，size 高位为 0 且低两位取锁存值。order={1,~MM}、device=~MM、ewa=NC OR MM。首发 allowRetry=1、pCrdType=0。txnID 高 11 位为 0，低位组合读取当前 io_id。
    observation: 在 TXREQ valid 有效窗口比较全部公开字段，重点区分锁存属性和实时身份。在接受沿保存完整公开载荷。
    timing: 入口沿后才由新记录产生字段。在固定 ID 且无复位的背压历史中观察阻塞稳定性，ID 跟随的压力样本单列诊断。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-TXREQ'
    basis: inferred
    next_action: 协议负责人核对目标 opcode、size、order、memAttr 与首发规则，集成方核对实际 ID 使用。验证按 RTL L376–386 建立可区分属性组合的字段检查。
  - id: MMIO-TXREQ-ACCEPT
    precondition: 已接受候选请求且待首发，或同笔已取得信用且待重发。目标独立控制 TXREQ ready，复位和无关返回保持静默。
    statement: valid 表示待发资格。背压时等待，目标握手记录该次发送并结束该次呈现。每个尝试只能按 TXREQ 握手登记一次，允许经信用路径产生后续尝试。
    observation: 连续采 TXREQ valid/ready、字段和入口接受账本，随后以对应 RXDAT ready 或 RXRSP 后果检查发送历史。
    timing: N^- 双高才在 N 接受，N^+ 发送记录生效。入口接受、信用授予和 TXREQ 接受分别计沿，目标接受沿的新资格不回传给同沿 RXRSP/RXDAT。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-TXREQ'
    basis: inferred
    next_action: 核对父级 TXREQ ready 及最早返回约束。按 RTL L143–157、L202、L221–222 建立阻塞与接受、首发与重发的成对观察。
  - id: MMIO-RXRSP-GATE
    precondition: 由真实入口与 TXREQ 握手构造等回执读，或欠完成/DBID 写，按父级应匹配的返回驱动 valid。另从 TXREQ 待接受构造同拍早送对照，诊断码只在有资格的等待历史下使用。
    statement: RXRSP 为 valid-only。只有边沿前该次 TXREQ 已接受且完成、DBID、读回执至少一项未满足时，valid 才有本层采样资格。资格是整体门控，逐项去重和身份匹配未实现于此切点。无资格、valid 低、或有资格但码未命中时不产生相应动作。
    observation: 采 RXRSP 投递及已建历史，间接看 io_waitOnReadReceipt、TXDAT 资格、信用查询、上游响应或释放。用合资格补送回执作为对照，单独的 valid 不能证明接纳。
    timing: N^- 资格决定 N 沿是否作用，效果在 N^+ 显现。首发/重发接受同沿早送不靠 N^+ 建立的发送记录获得资格。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-RXRSP'
    basis: inferred
    next_action: 按 RTL L144–151、L201、L221–231 验证早送、晚送和欠回执空选择。父级需确认这些投递的合法拍序并关闭 MMIO-PARENT-RETURN。
  - id: MMIO-RXRSP-DECODE
    precondition: 按 MMIO-RXRSP-GATE 构造已发出的候选写并欠完成/DBID，或已发出的读并欠回执。在相符的历史中投递合并、分离或回执返回。分离顺序及并发须经合同核实。
    statement: 0x4/0x5 记完成并参与 denied。0x5/0x6/0xE 记 DBID 并更新 srcID、dbID、traceTag。0x5 同时完成两类动作。0x8 记读回执，0x3 转信用路径。io_waitOnReadReceipt 表示读回执仍欠且发送记录有效，回执与数据接收是不同义务。
    observation: 比较 TXDAT 有效和目标身份字段、读等待电平、上游呈现条件与入口 ready。用只有完成或只有 DBID 的对照区分 0x5 的双作用。
    timing: N 沿取合资格返回，N^+ 可见其后果。此前已有 DBID 时，纯完成可与 TXDAT 握手同沿。读回执与 RXDAT 或上游消费各自采样。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-RXRSP'
    basis: inferred
    next_action: 协议方确认当前返回码、先后和并发政策。验证按 RTL L144–151、L225–231、L249–258、L297、L434 做区分性观察。
  - id: MMIO-RXRSP-REWRITE
    precondition: 实现诊断。由 0x6 使已发写的 TXDAT 有效但阻塞，保持欠完成后投递异键 0xE，或另起样本投递异源 RetryAck。由已收数据但欠回执的读构造阻塞响应，再投递完成 Err2。生产合法性待父级确认。
    statement: RXRSP 整体门控仍打开时，另一 DBID 类返回会覆盖 TXDAT 的三项路由字段。合资格 RetryAck 通过共享 srcID 只覆盖其中的 tgtID，同时产生信用路径的效果。已呈现的读响应在仍欠回执时可被完成型 RSP 更新 denied。无相应投递或整体门关闭时无该改写。
    observation: 观察阻塞中的 TXDAT tgtID、txnID、traceTag、数据与 BE，或上游阻塞响应的 denied 和其余语义字段。RetryAck 还检查重发资格。各例只观察公开后果。
    timing: 旧载荷在投递沿前仍可见，改写在该沿后可见。整体门关闭的对照在采完最后 RSP 义务后投递。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-TXDAT'
    basis: inferred
    next_action: 依据正文 L75、L147、L179、L209、附录端口 L403、质量 L19 与 RTL L144–151、L201、L249–258、L297、L388 建诊断对照。父级按 MMIO-PARENT-RETURN 确认重复限制及稳定承诺。
  - id: MMIO-CREDIT-WAIT
    precondition: 首发已被目标接受且允许 Retry，返回资格成立。作为候选输入送匹配 0x3，分别安排同沿、延后或观察窗口内无 grant。早于 RetryAck 且已结束的 grant 单列诊断。
    statement: RetryAck 记录 srcID 和 pCrdType，撤销发送记录并关闭 allowRetry。欠信用时以所存键查询且禁止重发。grant 与 RetryAck 同沿时保留信用，沿后可直接具备重发资格，query 可从未有效。已结束的早到 grant 不累积未来 credit。
    observation: 观察 io_pCrd_query_valid、完整 11+4 位查询键、io_pCrd_grant 与 TXREQ valid，欠信用期间检查无新 TXREQ 接受。读欠回执样本也看等待电平的暂降。
    timing: 以 N^- 的 RetryAck 资格和 grant 判定。当已有 query 时，边沿前提高 grant 不会组合撤销 query 或打开 TXREQ，N^+ 才发生变化。无 grant 的有限窗口只检查等待行为。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-CREDIT'
    basis: inferred
    next_action: 父级信用仲裁确认匹配与同沿授予是否可达。对照 RTL L221–231、L249–254、L431–435，为同沿、跨沿、早到和未给信用分别设计检查。
  - id: MMIO-CREDIT-REISSUE
    precondition: 已有同笔首发接受、合资格 RetryAck 和匹配的候选 grant。固定 io_id，可在重发期间独立背压 TXREQ。
    statement: 重发复用该笔地址、size、分类、opcode 和属性，无新的入口消费。allowRetry=0，pCrdType 为 RetryAck 锁存值。TXREQ txnID 仍来自当前 io_id。读仍欠回执时，重发接受后 io_waitOnReadReceipt 恢复。
    observation: 对账一个入口身份下首发、信用历史与后续重发。比较两个 TXREQ 接受快照的全字段及等待读回执的公开电平。
    timing: grant 生效沿后才能呈现重发，最早下一沿握手。ready 保持低时只有资格，恢复后按 TXREQ 握手结算一次。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-CREDIT'
    basis: inferred
    next_action: 取得重发身份与字段政策、信用归属和允许重试次数规则，按 RTL L155、L221–231、L253–254、L376–386、L434 跟踪同一身份。
  - id: MMIO-TXDAT-ACCEPT
    precondition: 候选写已接受入口及 TXREQ，有资格送匹配 DBID 类返回，并在未交付 TXDAT 时安排目标背压或解除。无会更新阻塞载荷的重复或错归属返回。
    statement: 写数据待发送且已记录 DBID 时给出 TXDAT valid。目标接受一次写 beat 后退出呈现。接受可先于、同于或晚于纯完成返回的采样，取决于真实输入拍序。写响应需两类返回义务及数据接受都满足。
    observation: DBID 返回前后比较 TXDAT valid，记录 TXDAT 握手和上游 valid。检查背压中有意义字段，记录纯完成投递以及是否处于此前已具备 TXDAT 资格的窗口。
    timing: DBID 在 N 采样后才生成资格，最早 N+1 能接受 TXDAT。此前已具备资格时，同一沿可以分别完成 TXDAT 和 0x4。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-TXDAT'
    basis: inferred
    next_action: 以 RTL L161、L223、L225–226、L249–252、L297、L387–395 建立背压和同拍对照，取得父级 DBID 去重及纯完成/写数据并发依据。
  - id: MMIO-TXDAT-LANE
    precondition: 候选写按实际编码、对齐和掩码合同构造后，已有匹配 DBID，选可区分字节的入口 data 及有辨识度的 lane、mask 和地址位 5。零掩码和 corrupt 注入的生产合法性另审。
    statement: lane=address[4:3]。将 8 位 mask 从 BE 的第 8×lane 位起连续放置，其余 BE 为 0。64 位 data 放在对应 lane，所有 BE 未启用字节置零。零 mask 不屏蔽 TXDAT valid，此时 BE 与 data 均为 0。每个输出字节的 dataCheck 位为该字节反异或归约，零字节的校验位为 1。tgtID/txnID/traceTag 取有资格的 DBID 返回 srcID/dbID/traceTag，ccID=address[5:4]，dataID={address[5],0}，respErr={入口 corrupt,0}，poison 四位复制入口 corrupt。
    observation: 比较公开 TXDAT 全部字段，包括每个 BE 位、每个输出字节和全部 32 位 dataCheck、4 位 poison。使用非对称字节和稀疏 mask 区分 lane 错位、字节反序与屏蔽错误。
    timing: 从 DBID 采样后的有效呈现到实际 TXDAT 双高沿取值，载荷稳定依赖没有新的改写返回。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-TXDAT'
    basis: inferred
    next_action: 对照 RTL L158–200、L249–252、L297、L387–429 后，取得独立位映射、校验与错误注入条款，绑定四 lane 掩码和地址位 5 的合法样本。
  - id: MMIO-RXDAT-ACCEPT
    precondition: 候选读已接受入口及 TXREQ，仍欠数据，由环境随后送匹配 RXDAT。另在首发或重发待 TXREQ 接受时用提前数据做边界对照。
    statement: 已有发送记录且仍欠读数据时提供 RXDAT ready，沿上双高时接收一整拍，撤销本笔继续接收数据的资格。ReadReceipt 单独结算，收到回执不代替数据握手。
    observation: 采 RXDAT valid/ready、该笔 TXREQ 的接受历史、io_waitOnReadReceipt 及随后上游响应。用不同数据对照提前边沿未握手与后续确实握手。
    timing: N^- 双高才在 N 接受，N^+ 撤销 ready 并可呈现读结果。TXREQ 在 N 接受不能给同一沿 RXDAT ready 提前开资格。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-RXDAT'
    basis: inferred
    next_action: 父级确认 RXDAT 保持、归属与最早拍。对照 RTL L143、L202、L221–230、L247–248 构造有效与无资格探针，分别记录数据和回执时序。
  - id: MMIO-RXDAT-LANE
    precondition: 读入口地址合法且已接受 TXREQ，送匹配的 RXDAT，使四个 64 位 lane 的字节模式各不相同，可用全拍好校验隔离数据路径。
    statement: 从实际接收的 256 位拍按锁存 address[4:3] 选一个 64 位 lane。lane 0 到 3 顺次对应位 63:0、127:64、191:128、255:192。lane 选择独立于实时入口字段与回执到达。
    observation: 将实际 RXDAT 握手 payload 与有效读 io_resp_bits_data 及对应 size/source 对账。其余 lane 的完整内部值无公开逐位读回路径。
    timing: N 沿接受 RXDAT 后才可在 N^+ 用其数据呈现响应，按后续有效响应和消费沿比较，无同沿组合数据直通。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-RXDAT'
    basis: inferred
    next_action: 取得独立字节排序、地址单位和上游数据选择条款，按 RTL L247–248、L370–375 按 lane 构造可判别向量。
  - id: MMIO-RX-ERRORS
    precondition: 从已接受新入口后的清洁错误状态构造匹配 RXDAT 或完成型 RXRSP。用单一 Err、单个 dataCheck 失配或单位置位的 poison 隔离影响。完成型 RSP 与读 DAT 的跨类同沿/跨沿组合单列诊断。
    statement: 合资格完成型 RSP Err2/3 置 denied。RXDAT Err3 置 denied，Err2/3、任一字节 dataCheck 与反异或归约不符、任一 poison 位为 1 均置 corrupt。校验覆盖 32 字节，未选 lane 也可能致错。同沿完成型 RSP 优先更新 denied，DAT 仍更新 corrupt。分沿 sticky 累积，后续干净返回不清已置位，正常新入口清除历史错误。上游非读 corrupt 为 0。
    observation: 在有效上游响应比较 denied/corrupt。用干净初态的同沿 RSP Err0 与 DAT Err3 区分 denied 优先级，另用先 RSP Err2 后干净 DAT 区分 sticky 保持，误码注入分别放在选中和未选中 lane。
    timing: N^- 分别确认 RXRSP 资格与 RXDAT 握手，在 N^+ 更新错误。两事件跨沿时以先前已置位为基线。若诊断中同沿还发生上游消费，则其比较使用 N^- 的有效载荷。更新后的无效 payload 不参与比较。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-RXDAT'
    basis: inferred
    next_action: 协议和上游负责人确认 Err 0–3、parity、poison、错误优先级/合法并发及消费政策，按 RTL L255–296、L369–375 建立独立公式和正反向量。
  - id: MMIO-UPSTREAM-PRESENT
    precondition: 有未呈现消费的候选读或写。读已握手接收 RXDAT，可择回执未到。写已发 TXREQ，完成和 DBID 已记录且 TXDAT 已接受。上游 ready 可独立背压。
    statement: 读响应由数据接收激活，读回执不是呈现前置。写响应须完成、DBID、TXDAT 接受齐全。读响应 opcode=1，非读 opcode=0，size/source 取入口锁存，denied 取错误累积，corrupt 只对读有作用，读 data 为选中 lane。非读 data 可含旧存储值，其消费语义待合同。
    observation: 监视 io_resp_valid 及有效字段。对照写数据已发但仍欠纯完成返回、已有完成和 DBID 但写数据仍受阻、已有完成但还未获 DBID（此时也欠 TXDAT），以及读已具数据但欠回执等历史。
    timing: 最后一项呈现条件在 N 沿满足，N^+ 才能看到对应 valid，最早 N+1 被消费。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-UPSTREAM'
    basis: inferred
    next_action: 据 RTL L156–157、L223–230、L365–375 规划读写呈现对照，并确认当前响应编码、写 data 适用域和错误消费条款。
  - id: MMIO-UPSTREAM-CONSUME
    precondition: 候选响应已呈现，安排上游 ready 延后再恢复，返回历史符合无重复和无修改已呈现载荷的候选约束，无复位。
    statement: ready 低时等待，具有语义的字段在该受约束窗口保持。仅在上游握手消费本笔结果，之后无第二次消费。读回执可在此前、同沿或之后到，是独立完成义务。
    observation: 对照 io_resp_valid/ready 和有效字段，记录唯一消费沿及之后的 io_waitOnReadReceipt 与 io_req_ready 电平。已消费仍欠回执时观察无重发上游响应。
    timing: 按 N^- 双高记消费，N^+ 旧 io_resp_valid 撤销。与回执同沿的两个事件分别采样。无 ready 的周期只观测呈现与保持。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-UPSTREAM'
    basis: inferred
    next_action: 取得上游稳定和消费合同以及父级排除冲突返回依据，按 RTL L156–157、L224、L255–258、L365–375 比较阻塞/恢复并结算身份。
  - id: MMIO-RELEASE
    precondition: 读或写事务在途，依候选协议逐一交付必要返回及握手，等候第二笔不同请求。读样本可让响应已消费但回执仍未到，或令回执与消费同沿。
    statement: 只有已发送当前 TXREQ、适用的写数据已交付、上游结果已消费、完成/DBID/读数据/回执等适用义务均满足且不欠信用，才恢复入口资格。消费和释放可分拍，释放保留最后一次读分类。
    observation: 通过 io_req_ready 恢复及后续新入口握手间接观察释放。对照已消费但欠回执的 io_resp_valid=0、io_req_ready=0、io_waitOnReadReceipt=1，以及最后义务满足后的恢复。
    timing: 最后一项义务在 N 沿满足，N^+ ready 才回升。即使第二笔 valid 持续为高，也最早 N+1 接受。有限窗口需主动交付欠项。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-UPSTREAM'
    basis: inferred
    next_action: 对照 RTL L152–157、L221–230、L364、L434–435 建立以身份为单位的消费、释放、下一笔接受检查，时限由 MMIO-PARENT-PROGRESS 承接。
  - id: MMIO-RESET-LOCAL
    precondition: 从空闲、TXREQ/TXDAT 阻塞、信用等待、等读回执或上游响应阻塞等可公开构造的历史发起复位。普通候选在复位窗口静默并隔离旧返回，另可施加复位期入口 valid 确认资格边界。
    statement: 高有效异步复位撤销本层旧事务和信用资格，使入口 ready=1，且上游响应 valid、TXREQ/TXDAT valid、RXDAT ready、query valid、读等待、读分类全为 0。无效 payload 不承诺清零。复位期入口双高不建立事务，复位释放后新的入口握手重启首发。
    observation: 断言 reset 前后比较全部公开资格信号。释放后用不同身份的请求正常完成，观察无残留资格。复位期诊断只检查资格，避免用未显式清零的存储作为判据。
    timing: 在两沿之间断言 reset，稳定后可在下一时钟沿前观察资格。reset 高时控制优先复位，即使未显式复位的字段在上升沿更新也不立事务。释放后按新的非复位沿建历史。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#P-RESET'
    basis: inferred
    next_action: 按 RTL L207–246、L299–363、L364–387、L430–435 规划异步资格与恢复比较。构建后核验实际初始化宏，复位的系统终态由 MMIO-RESET-ISOLATION 承接。
  - id: MMIO-LEGAL-INPUT
    precondition: 当前上游生产者向空闲条目提供事务，或保持候选请求等待入口。由实际 producer 的编码规则生成样本。
    statement: 需定义适用 opcode、size 单位及有效范围、地址对齐/跨界与高位约束、source 分配、MM/NC、字节 mask、corrupt 和背压保持，确认保留码处置及组合可达性。
    observation: 比对生产者受支持的编码和当前接线与本层入口完整快照，并沿 TXREQ、TXDAT 和响应确认关键字段未丢失其语义。
    timing: 稳定的 setup/hold 及多拍等待义务由上游合同确定，以真实入口上升沿接受历史关联。
    source: 'inputs/context/current_design_spec.md#接口、配置与合法输入'
    basis: open
    next_action: OPEN-CONTRACT 由上游/设计负责人提供当前合同版本、条款及生产者可构造样本。宽度内可驱动的边值仍待分类。
  - id: MMIO-PARENT-RETURN
    precondition: 当前父实例拥有一个或多个已发出的事务，或即将接收返回。以实际 TXREQ 接受和对端返回身份构造对账前态。
    statement: 系统应保存足以归属返回的身份与时序语义，明确 RXRSP/RXDAT 路由、重复和早到处置及允许的并发。RTL2Spec 的 CK-INPUT 另假定目标在 RXDAT 等待期间保持 valid 及 payload，需由当前生产者合同确认。现有顶层无法直接证明 RXRSP 接纳或返回归属。
    observation: 父级对账目标返回身份、条目选择与投递。用 RXDAT valid/ready 及 data、dataCheck、poison、respErr 的等待沿和接受沿快照审核保持。RXRSP 仅从 TXDAT、信用、读等待或上游后果间接观察。
    timing: 核对当前最早合法返回沿和 ReadReceipt/DAT、完成/DBID/TXDAT 的拍序，确认重复和错归属返回的处置窗口。等待保持比较以生产者合同允许的阻塞历史为前提。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#OPEN-ENV'
    basis: open
    next_action: OPEN-PROVENANCE 与 OPEN-ENV 由集成负责人提供当前父级读写者、完整返回字段和接线及匹配/去重的时序证据。有直接接纳义务时提交合法观察路径或上层证明。
  - id: MMIO-PARENT-CREDIT-ID
    precondition: 父级实际分配条目 ID，或收到 RetryAck 后仲裁信用。以真实 TxnID 和匹配/不匹配信用来源构造集成历史。
    statement: 须确认发送身份的完整宽度、分配及稳定规则和父级重拼接，以及信用按 pCrdType/srcID 正确路由给原事务的规则。
    observation: 在父级比较 ID 分配、完整发包和信用仲裁键。当前叶块只有实时 1 位 io_id、12 位零扩展 txnID、11+4 位查询键与单比特 grant 后果。
    timing: 待确认 ID 保持窗口覆盖等待和重发，grant 的最早拍和 RetryAck 同拍合法性待当前集成证据。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#OPEN-ENV'
    basis: open
    next_action: OPEN-ENV 由当前父级仲裁和 ID 分配负责人提交实际连接、字段全宽、时序及集成对账，确认同拍及跨拍 grant 的可达性。
  - id: MMIO-PROTOCOL-FIELDS
    precondition: 上游和目标采用当前基线的真实协议配置。匹配的请求、数据与响应均可在其生产者合同下构造。
    statement: 需确认完整 flit 的请求/响应/数据语义、目标属性、有效字段、数据 lane/byte/BE、dataCheck/poison 及错误政策。上游还需确认 opcode、非读 data 的适用性、denied/corrupt 的汇聚与消费精度。
    observation: 比较叶块全部公开语义字段，再以当前父级的补齐、裁剪或重拼接后的完整字段对账。读数据仅有 64 位公开结果，全拍校验贡献通过差异性输入间接观察。
    timing: 明确各有效窗口、采样沿、异常先后及同沿冲突的规则，复核是否允许保持或更新已呈现字段。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#OPEN-CONTRACT'
    basis: open
    next_action: OPEN-CONTRACT 与 OPEN-PROVENANCE 需协议/设计负责人提供适用版本和独立条款、消费者读字段清单与集成转换证据，以独立向量核对当前候选。缺失字段保持未证明。
  - id: MMIO-PARENT-PROGRESS
    precondition: 合法事务在途，存在目标或上游背压、欠信用或欠返回历史，父级和对端具备受合同限定的前进条件。
    statement: 需规定多条目仲裁、顺序和调度，以及应答、信用给予、解除背压和释放的公平性或时限。单条目只能提供局部事件与在给定义务交付下的完成证据。
    observation: 用父级实际仲裁、返回和上游交付对账系统进展，本层分别记录已接受、欠项、消费和资源重新可用，无专用 release 或超时输出。
    timing: 本层以显式交付的检查窗口评价完成，端到端时间及无限等待处置由当前合同确认。
    source: 'inputs/context/current_verification_spec.md#接入状态（2026-11-16）'
    basis: open
    next_action: OPEN-ENV 由父级和对端负责人提供当前调度、等待上限或公平性及集成进展证据，验证更新窗口和完成判据。
  - id: MMIO-RESET-ISOLATION
    precondition: 复位前条目在途，对端可能已经接受请求或写数据，也可能有待投递的旧返回。以不同身份的复位前后请求对账。
    statement: 系统需定义在途事务终态、外部已经接受且不可撤回的副作用及旧返回隔离方式。公开切点无单独取消回执、世代标记或可证明旧返回身份的字段。
    observation: 本层观察资格撤销和新事务正确完成。旧 flit、信用及跨层副作用需在父级和对端逐事务对账。
    timing: 复位断言与释放、各层静默或排空区间、最早新请求/返回安全沿以及已发生接受的责任边界待确认。
    source: 'inputs/rtl2spec/MMIOBridgeEntry_design_document_zh.md#OPEN-ENV'
    basis: open
    next_action: OPEN-CONTRACT 与 OPEN-ENV 由设计和集成负责人提供复位、在途取消/交付、隔离与恢复合同，结合实际当前路由给出复位世代间不会串包的证据。
checkpoints:
  - id: C-ENTRY
    requirement: MMIO-ENTRY-ACCEPT
    stimulus: 复位后空闲先无 valid，再接收候选写 A，TXREQ 背压。挂起异载荷读 B 直到 A 释放。
    observation: 入口双高沿前及沿后 io_req_ready、io_isRead。记录 A 的 TXREQ、TXDAT、响应和 B 接受沿。
    comparison: 入口账本以双高建身份。按 A 的冻结字段比较三类输出，最终 B 只能在 A 最后义务满足的下一沿接收。
  - id: C-ENTRY-DIAG
    requirement: MMIO-ENTRY-DIAG
    stimulus: 空闲接收 0xF，保持 TXREQ 背压，先消费响应。对照候选写。
    observation: 同看 TXREQ、TXDAT、响应双高与 io_req_ready、io_isRead。
    comparison: 诊断响应可先于发包，且无写 beat。最终两次独立握手后释放。
  - id: C-TXREQ-FIELDS
    requirement: MMIO-TXREQ-FIELDS
    stimulus: 首发背压时改变非已接收入口的实时字段，正常固定 ID，另作翻转 ID 诊断。
    observation: 比较 TXREQ 有效前后快照和接受沿的全部公开字段。
    comparison: 用入口账本、属性真值表及实时 ID 向量，去除跨拍污染。最后接受并完成原事务。
  - id: C-TXREQ-EDGE
    requirement: MMIO-TXREQ-ACCEPT
    stimulus: 分别阻塞、解除首发和重发，随后送匹配返回。
    observation: 逐沿 TXREQ valid/ready、RXDAT ready 和读等待。
    comparison: 同一入口按实际发包边沿计各次尝试，对照背压期间及接受后的返回资格，结清当笔。
  - id: C-RSP-GATE
    requirement: MMIO-RXRSP-GATE
    stimulus: 比较首发或重发接受同拍早送、已发欠回执时 valid 低或未命中码、及合资格回执。
    observation: RXRSP valid、opcode 投递沿和 io_waitOnReadReceipt、入口 ready、TXDAT、query 及响应后果。
    comparison: 用补送回执作正对照，只有匹配资格的投递应解除对应等待。最终补读数据及消费并结清。
  - id: C-RSP-WRITE
    requirement: MMIO-RXRSP-DECODE
    stimulus: 已发候选写，分别投递 0x5 或 0x4 与 0x6/0xE 分离。
    observation: 投递沿后看 TXDAT 资格及路由字段、响应 valid 和实际 TXDAT 双高。
    comparison: 单独完成不解锁 TXDAT，单独 DBID 不满足完成，0x5 同时满足两项。继续交付并消费释放。
  - id: C-RSP-RECEIPT
    requirement: MMIO-RXRSP-DECODE
    stimulus: 已发读，安排匹配 0x8 在数据前、同沿、后，消费时序独立。
    observation: RXRSP 投递沿、RXDAT 双高沿和读等待变化，核对响应和入口握手。
    comparison: 对应读等待在回执投递沿后降，数据和消费分别独立记账，释放需余项全清。
  - id: C-RSP-REWRITE
    requirement: MMIO-RXRSP-REWRITE
    stimulus: 对阻塞的已获 DBID 写分别送异键 DBID 或异源 RetryAck，对照欠完成及完成已到。对阻塞读欠回执送完成 Err2，对照回执已到。
    observation: 投递沿前后比较 TXDAT 路由、信用及重发资格或响应 denied，记录未握手和其他有效字段。
    comparison: 用输入快照比较开门与关门。DBID 改写三项路由，RetryAck 只改路由中的 tgtID。读只改 denied。补余项并清账，仅作诊断。
  - id: C-CREDIT-WAIT
    requirement: MMIO-CREDIT-WAIT
    stimulus: 已发读投递 RetryAck，grant 同沿、延后、窗口内缺失或已结束早到。
    observation: 沿前后 query valid/键、grant、TXREQ valid 和读等待。
    comparison: 用输入键、授予排期及实际握手比较等待、无早发和查询变化。最终给匹配 grant 或记录明确复位取消。
  - id: C-REISSUE
    requirement: MMIO-CREDIT-REISSUE
    stimulus: 已发读取得信用后背压重发，挂起不同的 B，完成 A 后再接受 B。
    observation: 比较首发和重发 TXREQ 全字段与两沿，及 io_waitOnReadReceipt 和 B 入口沿。
    comparison: 同身份下重发只改规定字段，B 恢复首发规则，分别结清 A、B。
  - id: C-TXDAT-EDGE
    requirement: MMIO-TXDAT-ACCEPT
    stimulus: 已发写，TXDAT ready 在首个 DBID 投递时高或延后。已有 DBID 时安排完成与 TXDAT 接受先、同、后。
    observation: RSP 投递、TXDAT 双高和响应有效分别逐沿记录。
    comparison: DBID 沿不直接生成握手，valid 等到真实接受才撤。未齐三义务不呈现，随后消费释放。
  - id: C-TXDAT-BYTES
    requirement: MMIO-TXDAT-LANE
    stimulus: 候选写两 opcode，四 lane 配合互异字节及 mask，核实地址位 5、入口 corrupt 和 DBID 字段边值的合法域。
    observation: 有效呈现和握手沿的完整 TXDAT 字段，背压期间逐拍比较。
    comparison: 基于输入字节表算 BE、屏蔽数据、校验，再算其余字段。只交付一个 beat，响应消费后释放。
  - id: C-RXDAT-EDGE
    requirement: MMIO-RXDAT-ACCEPT
    stimulus: TXREQ 首发和重发接受沿提前打一拍有错 A。随后用允许的返回窗口握手干净 B。
    observation: RXDAT 双高、TXREQ 接受沿前后、读响应数据和错误。
    comparison: 提前 A 不记账且无泄漏，B 只接收一次。补回执、消费和释放。
  - id: C-RXDAT-LANE
    requirement: MMIO-RXDAT-LANE
    stimulus: 按四种读地址依次构造已发读，送四 lane 互异的 RXDAT。
    observation: RXDAT 握手快照，之后响应有效与消费沿的 data、size、source。
    comparison: 按锁存地址从已收字节数组取 8 字节，与实际读结果比较。补齐回执、消费及释放。
  - id: C-RX-ERROR-SOURCES
    requirement: MMIO-RX-ERRORS
    stimulus: 新事务清洁前态分别注入 DAT Err、RSP Err、校验单翻转和 poison 单位置位，每次只动一因。
    observation: 记合资格 RSP 投递或 DAT 握手，比较有效的上游 denied、corrupt 与适用 data。
    comparison: 真值表逐位比较并用无错后继查隔离。每笔消费及释放。
  - id: C-RX-ERROR-PRIORITY
    requirement: MMIO-RX-ERRORS
    stimulus: 已发读欠回执，独立诊断 RSP Err0 和 DAT Err3 同沿或分沿，并对照 Err2 先到后接干净 DAT。
    observation: 逐沿记录 RSP 投递和 DAT 握手，比较有效响应错误位。
    comparison: 比较同沿优先、分沿 sticky 和独立 corrupt，最后补 0x8、消费、释放。
  - id: C-PRESENT
    requirement: MMIO-UPSTREAM-PRESENT
    stimulus: 比较读数据已到而欠回执，以及候选写中分别欠完成、欠 TXDAT、同时欠 DBID 与 TXDAT 的历史。仅缺 DBID 不能经正常历史构造，因为成功 TXDAT 依赖 DBID。
    observation: N^- 条件事件、N^+ io_resp_valid 和精确有效字段、首个消费沿。
    comparison: 读和写按各自可达的义务组合预测，禁止提前呈现。最终消费和释放分别记账。
  - id: C-CONSUME
    requirement: MMIO-UPSTREAM-CONSUME
    stimulus: 读和写响应呈现后背压多沿，再开 ready。读安排相对消费先、同、后回执。
    observation: 阻塞及消费沿前有效字段，沿后旧响应撤销和读等待。
    comparison: 语义字段保持且唯一消费，欠回执期间禁止重复。补清余项后查 ready。
  - id: C-RELEASE
    requirement: MMIO-RELEASE
    stimulus: 已发读先消费后回执，或回执和消费同拍，挂起异载荷 B。另取已发写作为对照。
    observation: A 各义务边沿、io_req_ready、io_resp_valid、io_waitOnReadReceipt、io_isRead 及 B 入口边沿。
    comparison: 仅最后义务沿后恢复入口资格，无同沿替换。分别对账 A、B 的结果和释放。
  - id: C-RESET-LOCAL
    requirement: MMIO-RESET-LOCAL
    stimulus: 空闲、两个发送阻塞、欠信用、欠回执及响应阻塞分别沿间复位，静默后新事务。另给复位期入口 valid。
    observation: 异步稳定输出及首个非复位接受沿，记录新旧身份和实际外发握手。
    comparison: 比较公开资格及恢复首发、消费、释放。复位只取消本地未清义务，已外发另记。
  - id: C-LEGAL-INPUT
    requirement: MMIO-LEGAL-INPUT
    stimulus: 待上游给出可审计的生产者样本和等待保持合同，涵盖正例与保留码分类。
    observation: 当前生产者驱动与入口完整握手快照及等待各沿。
    comparison: 用适用独立编码与对齐合同核对，审核后才允许正常域签核。当前 open。
  - id: C-PARENT-RETURN
    requirement: MMIO-PARENT-RETURN
    stimulus: 父级实际已发 A、B，以正确、重复、错归属及最早拍返回构造对照，依当前政策分类。若合同允许 RXDAT 等待，安排一笔返回持有至实际接受。
    observation: 父级 TxnID、路由和时序与叶块实际投递，分别采 RXDAT 等待及双高快照和 RXRSP 间接后果。
    comparison: 按父级匹配规则逐事务对账，另核对 RXDAT 等待保持。归属或接纳无直接证据、等待缺生产者合同时，对应义务保持 open。
  - id: C-PARENT-CREDIT-ID
    requirement: MMIO-PARENT-CREDIT-ID
    stimulus: 当前父级两个条目使用不同有效身份与信用键，形成有匹配和无匹配授予的历史。
    observation: 比较完整 TXREQ 身份、ID 保持、仲裁键、grant 归属及重发沿。
    comparison: 与集成合同逐键和事务对账，叶块 1 位 grant 不具归属证明。当前 open。
  - id: C-PROTOCOL-FIELDS
    requirement: MMIO-PROTOCOL-FIELDS
    stimulus: 当前协议允许的正常、错误、边界向量，覆盖有效或无语义字段的消费。
    observation: 比对真实完整 flit 和叶块切点，以及上游消费者读取字段。
    comparison: 独立条款确认编码、裁剪及错误义务。缺适用条款和全宽证据时保持 open。
  - id: C-PARENT-PROGRESS
    requirement: MMIO-PARENT-PROGRESS
    stimulus: 已发的不同父级事务竞争背压、信用及返回，按经确认的公平性调度。
    observation: 联合父级选择、发包与消费，叶块待项和入口可用性按沿采。
    comparison: 按当前公平性与时限合同逐身份完成。有限受控窗口不能关闭系统进展，当前 open。
  - id: C-RESET-ISOLATION
    requirement: MMIO-RESET-ISOLATION
    stimulus: 在已外发 A、旧 flit 尚在路上时复位，以异载荷 B 恢复。当前父级合同应规定静默或隔离。
    observation: 父级实际旧 flit 与信用路由、已外发副作用、新结果和叶块资格。
    comparison: 按集成终态合同逐世代去重清账，不用叶块静默代替隔离证据。当前 open。
```

## 检查点实施约定与逐项判据

下表细化同一 design 块的 26 个稳定 `C-*`，与 YAML 的前提、来源和字段表共同使用。端口名以 `io_req_*`、`io_resp_*`、`io_chi_tx_req_*`、`io_chi_tx_dat_*`、`io_chi_rx_rsp_*`、`io_chi_rx_dat_*` 对应逻辑接口。所有边沿先冻结全通道 `N^-`，再比较 `N^+`。把实际入口沿编号为 UID，同一 UID 下另记发送 attempt。以预排的输入、接受快照和公开事件账本预期输出。实测 ready/valid 可以用于记录实际事件，预期资格另算，否则错误地从未出现的握手会被漏掉。每类事件按 UID 核对最早沿、次数和对应字段。固定有限观察窗在交付最后所需事件后仍继续数两次无关静默沿以查重复，该窗口仅为测试设置。

普通候选前态从 reset 释放和公开事件构造，使用 §事务历史与采样约定的正常读写历史。`MMIO-LEGAL-INPUT`、`MMIO-PARENT-RETURN` 和集成合同确认实际生产合法性后才给正常域信用。正常背压期间保持 valid 和相应载荷。诊断早投递、重复改写、跨类并发和变 ID 单独标记。A、B 的地址、source、size、属性或数据在适用字段上取不同值。`C-TXREQ-FIELDS` 取上游 size 编码 0/3，比较 TXREQ 三位值 `000/011` 和上游响应 size。`C-CREDIT-WAIT` 取查询类型 0/15，使用不同 srcID，按有效查询且 grant 低的边沿登记等待。可从候选地址低位 `0x00/08/10/18/20/28/30/38` 取四 lane 与 bit 5 的组合。写字节按低至高选 `01 03 07 0F 1F 3F 7F FE`，各 lane 取 mask `0x00/0xFF/0xA5`。对已屏蔽字节 `b`，校验位答案为 `int(popcount(b) % 2 == 0)`，RXDAT 按实际输入的 32 个字节计算匹配值。分离 DBID 例取 `(srcID,dbID,traceTag)=(0x451,0xA62,1)` 与 `(0x267,0xB31,0)`。边值由生产者及协议合同分类，零 mask 及未确认的边值单列诊断。

| 检查点 | 可构造前态与区分样本 | 边沿比较与负对照 | 终结及清账 |
| --- | --- | --- | --- |
| `C-ENTRY` | 空闲 valid=0，翻两种 TX ready。随后让 A 写在 TXREQ ready=0 接受，强制 B 读以异载荷持续等待。再取读 A、写 B 检查分类保持。 | `N^-` 入口双高，空闲无 valid 时及 A 入沿 `N^-` 无新 TXREQ 握手，`N^+` ready 低且 `io_isRead` 等于 A 分类。逐字段比 A 的目标 addr、size、属性、写数据/掩码及源/size 响应。B 等待不能改变任何 A 有效字段。 | A 合规交齐、消费、释放，`io_isRead` 释放后仍为 A。B 只在新双高沿登记，并以 B 的返回完成。每 UID 一次入口与消费。 |
| `C-ENTRY-DIAG` | 0xF 从空闲入槽，目标延迟，响应 ready 可高。另跑同载荷 0x1。 | 诊断入口后 TXREQ 与响应 valid 均高，非读响应 opcode=0、A 的 size/source、denied=0、corrupt=0，有效时忽略 data。ready=0 的 TXREQ 不能提前记账。0x1 无此早响应。无 TXDAT 或 RXDAT 接收资格。 | 成对调换 TXREQ 与上游消费顺序，再只于两者齐全后允许 ready 回升。全程只一目标请求和一消费。 |
| `C-TXREQ-FIELDS` | A 入槽后用不同 B 载荷扰动未接受输入，固定 `io_id` 分别测 0/1。独立诊断阻塞时改变 `io_id`。 | TXREQ valid 窗及握手前比 `txnID/opcode/size/addr/allowRetry/order/pCrdType/memAttr_device/memAttr_ewa`。`MM,NC=00/01/10/11` 时 `(order,device,ewa)` 分别为 `(3,1,0)/(3,1,1)/(2,0,1)/(2,0,1)`，读/非读码 0x04/0x1C，size 零扩展，首发重试对 `(1,0)`。只有诊断的 `txnID` 低位组合跟随，高 11 位为 0。 | ready 恢复后只接受一次首发，按 A 类型交付返回并消费释放，B 不入账直到入口实际接受。 |
| `C-TXREQ-EDGE` | 由已接收读构造首发阻塞，另由首发及 RetryAck/grant 构造重发阻塞。保持至少两沿再解除。 | `N^- valid && ready` 才计一次发送，单高时无发送且读 `io_chi_rx_dat_ready=0`、`io_waitOnReadReceipt=0`。`N^+` valid 撤销，仍欠数据/回执时对应读电平才高。即使输入 ready 持续高，无授权不再次发送。 | 首发正常一尝试，指定重发支路两尝试同 UID。真实发送后再补读义务、消费和释放。 |
| `C-RSP-GATE` | 首发或重发与 0x8 同沿早投递，对照晚一沿。已发欠回执时各跑 `valid=0,opcode=0x8` 与 `valid=1,opcode=0x00` 两沿，分别覆盖响应消费前和消费后仍欠回执的历史。另在回执已收但响应被阻塞时送 0x3 测关闭门。 | 早送之后 `io_waitOnReadReceipt` 仍高。无动作输入不改等待、资格和错误。欠回执时合格 0x8 投递后等待降。门关的 0x3 不产生 query 或重发。禁止伪造 RXRSP ready、因一次电平变化推断内部接纳次数或错归属原因。 | 补相符数据与回执并消费释放。有效等待分箱以投递和外部电平取证，正常清账与诊断等待窗口分别记录。 |
| `C-RSP-WRITE` | 已发写用单个 0x5，对照 0x4→0x6、0xE→0x4 并取另一 DBID 码。纯完成携带与 DBID 不同的元数据。 | 0x4 后 TXDAT 仍无资格，0x6/0xE 后可送但只该码时不呈现响应。0x5 一次解锁写数据，再加实际 TXDAT 接受即可呈现，无需补纯完成。`tgtID/txnID/traceTag` 仅从此历史的 DBID 来源转送。 | 每写各一请求、写 beat、响应和释放，分开记 RSP 投递。其他动作不凭空出现。 |
| `C-RSP-RECEIPT` | 已发读。回执与 RXDAT 先、同、后各一历史，回执比消费先、同、后按可达组合取样。 | 合资格 0x8 使 `io_waitOnReadReceipt` 在投递沿后撤销。DAT 与上游消费仍各按 `N^-` 双高独立记入。先回执无数据时不得呈现读结果。仅 DAT 无回执时结果可呈现且资源仍被占用。 | 收一次数据和一次响应消费。读已经消费而仅欠回执时，回执沿 `N^+` 还须见入口 ready 回升，后继接受按 `C-RELEASE` 核对。无回执接纳计数信用。 |
| `C-RSP-REWRITE` | 已发写由 DBID 键 X 解锁 TXDAT，保持 TXDAT ready=0。配对欠完成和已补 0x4 的历史，各自投递异键 DBID Y。另从同样前态配对异源 RetryAck，投递时 grant=0。对已呈现的阻塞读，配对欠回执和已收 0x8 的历史，各投递完成 Err2。 | 投递 `N^-` 比旧路由或错误位。`N^+` 写开门组在 DBID 后三项路由均改写，在 RetryAck 后仅 `tgtID` 改写且 query 有效。写关门组保持原路由且不发查询。其余有效 TXDAT 载荷不变。读阻塞时仅开门组的 `io_resp_bits_denied` 由 0 变 1，其余语义字段不变。所有投递沿均不发生 TXDAT 或上游响应消费。 | 开门 RetryAck 组先采匹配 grant，再接受一次重发，TXDAT 保持背压至重发完成。补欠缺的 0x4 或 0x8。各写只交付一个 beat，各 UID 只消费及释放一次。记录改写后果，父级稳定条件保持 open。 |
| `C-CREDIT-WAIT` | 已发读欠回执，投递 0x3 携不同 `srcID/pCrdType` 测试样本。grant 同沿、推迟、仅前置及两沿空窗。 | 查 `io_pCrd_query_valid` 与有效 `bits_srcID/pCrdType`、`io_pCrd_grant`、TXREQ valid、`io_waitOnReadReceipt`。RetryAck 之后等候样本 query=1、TXREQ valid=0、读等待=0。晚 grant 拉高但时钟未走时仍 query=1，沿后才开重发。前置脉冲不能被记作抵扣。同沿 grant 后无需 query。 | 无 grant 窗不要求进展。最终按计划补 grant 并转 `C-REISSUE` 清账，或按 `C-RESET-LOCAL` 记取消。单比特 grant 无匹配或仲裁信用。 |
| `C-REISSUE` | A 首发经 0x3 和非零类型授信后，重发等待 ready，期间保持不同 B。A 结清后马上入 B，B 类型/地址与 A 不同。 | 比首发和重发 TXREQ 所有字段，A 的 addr/size/opcode/属性/固定 txnID 不变，`allowRetry/pCrdType` 从 `(1,0)` 到 `(0,键)`。新 B 恢复 `(1,0)`。`io_waitOnReadReceipt` 在重发真接受后恢复。禁止把重发记为新入口，禁止 B 继承 A 的信用和载荷。 | A 两次发送尝试但仅一次账本接受/响应/释放，B 另建 UID 并按所选路径完成。 |
| `C-TXDAT-EDGE` | 已发写先不送 DBID，TXDAT ready 高。随后送 DBID，次沿继续高或插入背压。已有 DBID 时扫描 0x4 在 TXDAT 接受前/同/后。 | DBID 输入沿前 valid=0 且无握手，沿后 valid=1。背压时 ready=0，故不记接受。在没有改写型返回的历史中，另比较完整有效字段保持。已有 DBID 时同沿 0x4 与 TXDAT 可以分别结算，响应到 `N^+` 才呈现。 | 只一个 TXDAT 双高和一个上游响应双高。无完成前不误产响应，最后检查 ready 回升。 |
| `C-TXDAT-BYTES` | 入槽写、目标接受、DBID 后取四 lane × mask 类，bit 5 两值，入口 corrupt 两值并按合法域分类。用互异字节、不同返回键与两写码。 | `N^-` 有效及接受沿比较 `tgtID,txnID,traceTag,ccID,dataID,respErr,poison,be,data,dataCheck`。32 字节数组逐索引填出启用字节，其余置 0。例 lane=2，mask=0xA5，则 BE=0x00A50000，活跃索引 16、18、21、23，字节 01、07、3F、FE，dataCheck=0xFF7AFFFF。`ccID=address[5:4]`、`dataID=2×bit5`，corrupt=1 时 Err=2、poison=0xF。零 mask 诊断仍有 valid，数据全 0、校验全 1。 | 比较期间可背压后接受一次。禁止错放其它 lane 或保留掩去字节，完成写并消费释放。 |
| `C-RXDAT-EDGE` | 首发及重发接受 `N` 沿分别作提前带错输入 A 的诊断。匹配迟到 B 用不同数据及好校验。另取回执先到的正常候选。 | 两例 `N^- io_chi_rx_dat_ready=0`，`N^+` 可见 ready=1 且无新响应。用下一合法边沿的 B 双高建账，该沿后 ready=0、读结果有效且为干净 B。额外数据 valid 诊断不应再握手或替换 B。 | 只确认 B 一次接收、一次消费。回执独立补齐后释放。禁止早到 A 的 data 或任一错误位泄漏。 |
| `C-RXDAT-LANE` | 四地址各做独立已发读，四 lane 用四段字节如 `0x10..17`、`0x20..27`、`0x30..37`、`0x40..47` 按低到高拼入数据，计算匹配校验。改实时入口地址为不同 lane。 | 地址是 A 接受快照，数据是 RXDAT 实际握手快照。以 lane 对应的字节范围比较 `io_resp_bits_data` 及 `size/source`，如 lane=2 为 `0x3736353433323130`。收数据沿后才可见，之后阻塞期间与消费值一致。其余 192 位无逐位读回。 | 每 lane 各结清一次数据、回执、消费与释放，查错 lane 或实时地址串入。 |
| `C-RX-ERROR-SOURCES` | 各例新 UID。从已发读送 DAT Err=0/1/2/3，校验好且 poison=0。另只翻一位校验，对照选中/未选中 lane，分别扫单一 poison。已发写投递完成 Err=0/1/2/3。 | 有效响应比 `(denied,corrupt)`。DAT 单错表 `(0,0)/(0,0)/(0,1)/(1,1)`。单翻校验或单 poison 皆 `(0,1)`，不改变选中 data。纯写完成错误表 `(0,0)/(0,0)/(1,0)/(1,0)`。有效读 data 始终比较，写 data 忽略。 | 每向量完成一次，后接干净异身份读检查两错误位清理，无额外发送或响应。未选 lane 只建立全拍归约贡献。 |
| `C-RX-ERROR-PRIORITY` | 独立诊断，读已发且欠回执、欠 DAT。配对 Err0 完成型 RSP 和 Err3 DAT 同沿及 RSP 先一沿。再用 Err2 RSP 先于干净 DAT，及下一干净 UID。 | 起始 denied=0 的候选答案 `(denied,corrupt)` 分别 `(0,1)/(1,1)/(1,0)/(0,0)`，向量可区分 OR 合并、反优先及最后写胜。比较 `N^+` 有效结果或后续 `N^-` 消费快照。当已呈现且冲突输入与消费同沿，先按旧快照对账。 | 每诊断都补 0x8 并消费释放，分拍错误不可被干净返回擦除，新 UID 不继承。是否允许跨类投递保持 open。 |
| `C-PRESENT` | 读只先交 DAT，另用只有回执对照。写用仅 0x4、0x6 后数据已发欠完成、0x5 后数据阻塞三个历史。 | 任一可达欠项均在此前 `N^-` 无有效写响应，最后一项 `N^+` 首次呈现。读 DAT 即可呈现且无须回执。比 `opcode/size/source/denied/corrupt`，读比较 `data`。非读 `corrupt=0`，data 掩除。即使 ready 早高也无同沿消费。 | 分开记首次呈现、一次消费、最终释放。写中只缺 DBID 而已成功 TXDAT 的孤立状态无需伪造。 |
| `C-CONSUME` | 正常读写分别已呈现，ready 低多沿再拉高。读回执先、同、后各有可达历史，无改写返回。 | 每个有效 `N^-` 查 `io_resp_bits_*` 语义快照。ready 低时不扣减消费义务。双高沿取唯一有效载荷，`N^+` valid 撤销。已消费而欠回执时持续无重发响应。 | 即使阻塞时 valid 连续高也只计一次消费。补回执并验最终 ready，未计划消费的有限观察仍留未结。 |
| `C-RELEASE` | A 读数据已到，分别回执早于、同于或晚于消费。保持 B valid，B 的 opcode/source/address 与 A 有差别。另做正常写最终消费。 | 晚回执历史中，A 已消费时 `io_resp_valid=0`、`io_req_ready=0`、`io_waitOnReadReceipt=1`。最后义务沿 `N^-` 不接受 B，`N^+` ready 才高且 `io_isRead` 仍属 A。B 握手后分类才改。 | 把 ready 恢复与 B 真接受各记一时标。用 B 结果进一步确认释放，A 与 B 均清账。外部没有独立释放脉冲。 |
| `C-RESET-LOCAL` | 空闲或从真实历史建 TXREQ/TXDAT 受阻、欠信用、欠回执和上游阻塞。两沿之间断言 reset，另在稳定高期让入口 valid 双高跨一沿后撤下。 | 在下一时钟前查 `io_req_ready=1`，`io_resp_valid/io_chi_tx_req_valid/io_chi_tx_dat_valid/io_chi_rx_dat_ready/io_pCrd_query_valid/io_waitOnReadReceipt/io_isRead` 均 0。持续复位沿同样比较资格，不读取无效载荷。释放后静默沿无幽灵发送或结果，新 B 全字段与首发规则正常。 | 本地取消只注销未清资格，另记已发生的 TXREQ、TXDAT 或上游消费供父级结算。隔离旧返回后 B 新开始，按独立 UID 消费和释放。 |
| `C-LEGAL-INPUT` | 取得当前 producer 可生成向量，覆盖读、两写、合法边值、保留码与等待，未分类者留项。 | 用独立合同逐字段比较 `io_req_bits_*`，包括单位、对齐、跨界、mask 与等待期保持；`N^-` 双高才入账。禁把位宽和叶块行为当合法性证明。 | 上游负责人签认合同和样本，验证方对有效样本追至正常完成。当前 open。 |
| `C-PARENT-RETURN` | 取得当前真实实例与协议后用已发 A/B 构造最低延迟和错归属及重复的成对历史，遵循父级批准的输入路径。若真实生产者允许 RXDAT 阻塞，按其规则构造等待至接受的历史。 | 父级对完整 return TxnID、路由槽、去重及投递沿逐项比较。对于等待保持，采 `N^-` RXDAT valid、ready、data、dataCheck、poison、respErr，从首次合法受阻沿对到接受沿。RXRSP 单独记录投递和可见后果。禁止错槽或跨 UID 副作用。 | 父级/对端按实际合同对账可交付、丢弃及重放。缺父级路由证据或 RXDAT 生产者保持依据的义务仍 open。叶块 RXRSP 效果只支撑局部后果。 |
| `C-PARENT-CREDIT-ID` | 取得父级 ID 生产者及仲裁规则后，A/B 用不同 ID 与键，正匹配和只错一个键分别构造。 | 比对完整发包 ID 与当前选择、等待/重发保持窗口，以及 `pCrdType/srcID`、实际 grant 路由和重发沿。禁止旁条目消费信用。叶块只观察 1 位 `io_id` 零扩展和单比特 grant 后果。 | 集成负责人须给绑定版本与同拍许可，两笔独立完成或依规则保留未获信用并结账。当前 open。 |
| `C-PROTOCOL-FIELDS` | 须取得当前配置适用协议及上游消费者合同，构造字节、属性和错误独立向量。 | 各有效沿同时比较完整 flit 与叶块字段，核对上游实际读 `data/denied/corrupt` 的场合及需要精度。禁止把缺位补零、默认为无语义或只检查被选 lane 的校验贡献。 | 设计/协议方定位补齐、裁剪或未连接的真实路径。对每项声明关闭条件和交付。当前 open。 |
| `C-PARENT-PROGRESS` | 以当前仲裁和对端时限合同，构造双事务有限背压与恢复，有/无公平性前提各一类。 | 从真实各级握手、授信和释放时间线对账。同样的叶块等待电平可出现在不同系统调度，不得据此证明无饥饿或固定超时。 | 以独立时限或公平性、真实消费者证据清理每个 UID，受控等待窗只算局部观察。当前 open。 |
| `C-RESET-ISOLATION` | 有已外发 A 及其延迟返回，复位后接收不同 B。父级提供可审计的静默/排空策略和不会污染的匹配正例。 | 在接纳窗口及世代转换记录真实路由和对端提交。查旧 flit/grant 未用于 B，以及已接受写副作用不被本地复位虚假撤销。叶块无 epoch、返回身份或取消确认。 | 设计与集成方逐世代汇报 A 终态、旧返回归宿、B 正确完成，并证明接纳边界。仅新 B 成功不能关闭该项。当前 open。 |

### 比较来源及证据信用

`requirements-boundary` 从当前验收上下文和实际切点划分交付责任，`observation-precision` 对照规格、实际 RTL L47–110 的字段和 L124–435 的读写逻辑、`inputs/rtl2spec/evidence/ports.md` 核定公开精度。RXRSP 仅记录投递及其差异性后果，完整返回身份、grant 归属、多条目仲裁和复位世代留给父级。`independent-oracle` 用输入账本、预定事件表、固定答案和逐字节数组避免读取 DUT 结果当答案。计划以 lane 互换、全字相同掩码、按 valid 误计、把重发当 B、按 OR 合并同沿 denied、以消费替代释放等错误算法检验样本有区分力。当前这些候选答案的语义来源仍是 RTL2Spec P-* 和实际 RTL，只具实现刻画信用。外部上下文只有范围和职责信用，未取得可提升行为的独立输入。后续取得独立合同后逐 CP 记录条款、版本、适用向量及错误对照实测结果。本文所有处理状态为计划，未取得运行和签核信用。

## 3.4.2 来源与规格复核记录

以 `ut_project/results/input_inventory.json` 的 `provided` 来源为准。`../verification/mmio_bridge_entry-line-map.md` 记录两份原件的物理行与 SHA-256。人工逐段对照正文 588 行、质量报告 84 行、实际 `inputs/rtl/MMIOBridgeEntry.sv` 的相关赋值和公开端口，核对 YAML 要求及检查点两个方向的含义。表中的“正文”和“质量”分别指盘点中的设计文档和质量报告。局部责任按输入历史和消费者可见结果分配。父级实际绑定和合法域证据缺失时保留对应 `open`。

| 原文与条款 | 合同表述、检查点与复核调整 |
| --- | --- |
| 正文 L109–115、质量 L15，入口锁存、其它码双呈现、最后义务后恢复 ready | `MMIO-ENTRY-ACCEPT`、`MMIO-ENTRY-DIAG`、`MMIO-RELEASE`。`C-ENTRY` 查正常候选锁存和无旁路。`C-ENTRY-DIAG` 将两侧接受调换顺序，`C-RELEASE` 查后继沿。其它码仍需生产者分类。 |
| 正文 L125–133、质量 L16，属性取锁存值，ID 实时驱动 | `C-TXREQ-FIELDS` 对比 size 0/3、MM/NC 四组合、ID 0/1 和有效快照。`C-TXREQ-EDGE` 只按目标握手计数。实时 ID 诊断与正常稳定样本配对，集成稳定承诺由 `C-PARENT-CREDIT-ID` 承接。 |
| 正文 L139–149、质量 L17，边沿前发送记录，0x5 同时完成两类选择 | `MMIO-RXRSP-GATE`、`MMIO-RXRSP-DECODE`。用 `C-RSP-GATE` 的早送及补送区分资格，用 `C-RSP-WRITE` 区分两类选择，用 `C-RSP-RECEIPT` 查数据和回执的独立相位。公开面只有投递和后果，身份匹配、去重和接纳次数留给 `C-PARENT-RETURN`。 |
| 正文 L155–167、L291、质量 L18，授信采样、同沿优先和早脉冲 | `C-CREDIT-WAIT` 单列查询键 0/15、有效等待、grant 采样前后和同沿无查询。`C-REISSUE` 在同一 UID 比较原请求，下一笔恢复首发字段。匹配、合法同沿和进展分别需 `C-PARENT-CREDIT-ID`、`C-PARENT-PROGRESS` 的父级证据。 |
| 正文 L75、L147、L173–179、L209、L403，质量 L19，写 beat、字节字段及返回覆盖 | `C-TXDAT-EDGE` 将背压不计接受与稳定条件分开。`C-TXDAT-BYTES` 明列 lane × mask、地址位 5、错误位及校验公式。补 `MMIO-RXRSP-REWRITE` / `C-RSP-REWRITE`，区分阻塞写的 DBID 三字段改写、RetryAck 的 tgtID 改写及阻塞读的 denied 改写。用实际 RTL L249–254、L297、L388 反查来源的共享元数据路径。诊断合法性与稳定承诺仍待集成确认。 |
| 正文 L189–195、质量 L20，RXDAT 采样、全拍校验及并发错误 | `C-RXDAT-EDGE` 用不同早到与后到数据查无旁路。`C-RXDAT-LANE` 从输入字节数组计算 64 位读结果。`C-RX-ERROR-SOURCES`、`C-RX-ERROR-PRIORITY` 分查单一来源、未选 lane 的校验贡献、同沿优先及跨沿黏滞。其余 192 位缺逐位公开读回。 |
| 正文 L203–213、质量 L21，呈现、消费和释放分别计 | `C-PRESENT`、`C-CONSUME`、`C-RELEASE` 分别记录有效、上游双高、入口 ready 与后继接受。检查可达的写欠项，不构造已发送 TXDAT 却仅欠 DBID 的前态。非读 data 的消费者语义由 `C-PROTOCOL-FIELDS` 承接。 |
| 正文 L219–231、质量 L22，异步撤销资格与恢复 | `C-RESET-LOCAL` 分查沿间资格、复位期入口 valid 双高及新 UID。旧包隔离、跨层已接受副作用和世代结算由 `C-RESET-ISOLATION` 承接。Generic 初值选择仍按静态配方取证。 |

人工核对映射区间起止、区间间空行和声明的 `C-*`，以复合条款补表承接同一行的不同义务。对照正文 L275–292、L300–331、L506–523 和质量 L29–35、L50–60、L76–82。来源的 `asserted` 只支持 43 条赋值事实的静态追溯。Assume、Assert、Cover、CASE 和 COV 的检查与命中状态均待执行。23 个基线要求维持 17 `inferred`、6 `open`，新增一条 `inferred`。当前需补真实父级及生成收据、独立协议与合法域、返回和信用路由、复位隔离及进展证据，四个 `OPEN-*` 均继续跟踪。

当前 3.4.1 已读取正文 L1–588 和质量报告 L1–84，两份盘点路径作为 `reviewed_sources` 提交给当前 Check 并通过。3.4.2 依据正文 L61、L319 与实际 RTL L98–103、L143、L202，将 RXDAT 等待保持从叶块接收资格中明确出来，由 `MMIO-PARENT-RETURN` / `C-PARENT-RETURN` 审核生产者合法前态及稳定快照。正文 L141–145、L207–211 对应有效回执、新数据、响应消费和资源释放四项可独立发生的结果。`C-RSP-RECEIPT` 明确最后只欠回执时须核对沿后 ready，由 `C-RELEASE` 继续核对后继接受。局部比较采用 RTL 派生候选语义，生产者与集成义务继续开放。

## 2026-11-16 骨架记录（历史）

# MMIOBridgeEntry — Design spec

状态：草稿，待设计确认。基线：由工程 ucv.json 继承。

## 职责与上下游

TODO

## 接口、配置与合法输入

TODO

## 行为要求、时序与并发

为每条要求分配稳定 ID；记录 reset/redirect/异常及不变量。

## 依据与待确认问题

TODO：规格来源、设计 owner 与 review 结论。
## 切分与硬件绑定（2026-11-16）

逻辑身份：`l2/mmio_bridge_entry`；生成 top：`MMIOBridgeEntry`。

源码位置：`XSCache/src/main/scala/coupledL2/MMIOBridge.scala:69`。

实例样本：`XSTop.core_with_l2.l2top.inner_l2cache.mmioBridge.entries_0`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
