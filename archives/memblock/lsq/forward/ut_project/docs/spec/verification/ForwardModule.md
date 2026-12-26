
# ForwardModule 验证规格

## 范围与来源

本文件依据 `ut_project/docs/spec/design/ForwardModule.md` 的设计要求，细化 ForwardModule 的验证场景、行为矩阵、独立预期、观察点与完成义务。当前输入盘点为 `document_mode=derive`、`documents={}`，没有启动时提供的独立输入文档；因此全部要求与 oracle 保持 `inferred` 或 `open`，不写 `confirmed`，也不把 RTL、端口形状或本轮自写文档当作独立正确性证明。历史回归（FWD-RANGE-001、FWD-SQID-001、88fb444c5 别名场景）只作为检查线索，不是当前 RTL 已通过或已存在缺陷的证据。

本规格只覆盖 ForwardModule 本层的端口可观察行为：3 路查询 lane 的 S0/S1/S2 流水、64 槽 store bank、2 项 UnalignQueue 输入与公开队列边界。S0 上游与 S2 消费者不在本 DUT 内；单元测试代驱的 LoadQueue 侧查询生产者、PSQ store 生产者、UnalignQueue 生产者与 PSQ 边界生产者只扮演对应端口的接口角色，不代表上游整机行为，也不把上游整机行为当成本层观察。当前 top 没有 `reset`、`ready`、`s1Resp`、perf、allocated/committed/ROB 端口；这些不是本层观察义务，不能声称通过。

| oracle 来源 | 适用要求 | 适用范围与状态 |
|---|---|---|
| 独立 2 级 valid 流水/ kill 时序模型（依据 `ForwardModule/design__forward-module.md#4` 与 `NewStoreQueue.scala` 相位说明） | FWD-PIPE-ORDER、FWD-KILL、FWD-IDLE、FWD-CONCURRENT | 只建模公开端口的有效与取消；首响应相位为 inferred，首轮实测核对 |
| 独立完整 SqPtr 环形年龄/身份模型（公开 `io_ctrlInfo_deqPtr`/`physicalQueueUpper` 与完整 SqPtr 比较） | FWD-AGE-DOMAIN、FWD-AGE-WRAP、FWD-SELECT-YOUNGEST、FWD-WAIT-IDENTITY | 不按 slot 数值排序、不按 deqPtr+64 重算；128 满池端点 inferred |
| 独立字节范围与旋转/截取模型（真实 `[byteStart,byteEnd]` 与 5 位跨 16B） | FWD-BYTE-RANGE、FWD-BYTE-ROTATE、FWD-SIZE-DOMAIN、FWD-CROSS-16B | 不读取 DUT 内部 `ageMask`/`selectOH`/`vaddrForward`/`overlap*` 作 oracle；MemorySize 4~7 为 inferred |
| 独立 PA 字节范围集合与安全性质模型 | FWD-VAPA-CONSISTENCY、FWD-VAPA-ALIAS-SAFETY、FWD-LIVE-S2 | 从输入 store 历史独立计算 VA/PA 命中集合；不读取 RTL VA overlap mask |
| 独立 strict/精确 MDP 等待模型（S1 取样与 S2 实时组合分开） | FWD-WAIT-STRICT、FWD-WAIT-PRECISE、FWD-LIVE-S2 | strict 按 S1 取样；非 strict 精确 MDP 使用 S2 实时 `ctrlInfo`/`addrValid` |
| 独立 UQ 匹配规则（`unalignValidIn`、完整 `sqIdx` 早于 load、`paddr[47:4]` 相等） | FWD-CROSS-PAGE、FWD-UQ | 不包含 UQ 分配/释放与第二页整核可见性 |
| 独立 CBO 语义模型（同 cacheline 截断、zero 可转发、非 zero 要求重放） | FWD-CBO-ZERO、FWD-CBO-OTHER | `CboType` zero 编码来自未提供的 `MemCommon.scala`，当前 inferred/gap |
| 用户指令与退出约定 | FWD-INIT-OPEN、FWD-ENCODING-OPEN、FWD-SCOPE-OPEN | 无 reset 上电、编码来源、交付门槛/基线/上层承接保持 open/deferred/out-of-domain |

## 行为划分与等价类

按行为族与响应结果域划分等价类，不要求全笛卡尔积。结果域只取本合同适用项：

- **正常转发**：`s2Resp.valid=1` 且 `forwardInvalid=0`、`matchInvalid=0`，`forwardMask` 与有效 `forwardData` 字节由被选 store 旋转截取得到。
- **重放原因（forwardInvalid）**：多候选不完整覆盖（FWD-SELECT-MULTI）、非 zero CBO（FWD-CBO-OTHER）、较老有效 UQ 跨页页（FWD-CROSS-PAGE/FWD-UQ）。
- **重放原因（matchInvalid）**：VA 与 PA 命中集合不一致（FWD-VAPA-CONSISTENCY）及更年轻物理别名阻止旧值安全完成（FWD-VAPA-ALIAS-SAFETY）。
- **地址未知原因（addrInvalid）**：strict 等待（FWD-WAIT-STRICT）与非 strict 精确 MDP（FWD-WAIT-PRECISE），携带完整 SqPtr 身份。
- **数据未知原因（dataInvalid）**：被选最年轻候选 `dataValid=0` 或普通未就绪（FWD-SELECT-NODATA），携带完整 SqPtr 身份。
- **无候选/无效查询/取消**：无候选时 `dataInvalid.valid=0`；`s0Req.valid=0` 不产生义务；`s1Kill` 取消对应 UID；`s2Resp.valid=0` 拍不比较 payload。
- **无复位/无握手/上层承接**：top 无 `reset`/`ready`/`s1Resp`，不适用本层；跨页第二页整核可见性、别名架构后果与交付门槛由上层/用户承接。

下表给出行为族 × 响应结果域矩阵的规划状态（planned 仅表示计划，不代表 PASS）：

| 行为族 × 结果域 | 正常转发 | forwardInvalid 重放 | matchInvalid 重放 | addrInvalid 等待 | dataInvalid 未知 | 无候选/无效/取消 |
|---|---|---|---|---|---|---|
| 查询流水与 kill（G-PIPE） | S-PIPE-ORDER | na（无多候选/CBO/UQ 原因） | na | na | na | S-KILL、S-IDLE |
| SQ 年龄域与回绕（G-AGE） | S-AGE-DOMAIN、S-AGE-OUT-OF-RANGE、S-AGE-WRAP | na | na | S-AGE-OUT-OF-RANGE（strict 超范围由 S-WAIT-STRICT） | S-AGE-DOMAIN（addrValid=0 槽） | S-AGE-DOMAIN（无候选/年轻/已出队） |
| 最年轻选择与多候选（G-SELECT） | S-SELECT-YOUNGEST、S-SELECT-MULTI（完整覆盖对照） | S-SELECT-MULTI | na | na | S-SELECT-NODATA、S-SELECT-YOUNGEST（最年轻未就绪） | S-SELECT-NODATA（无候选） |
| 字节范围与旋转（G-BYTE） | S-BYTE-RANGE、S-BYTE-ROTATE、S-SIZE-DOMAIN（0..3） | na | na | na | na | S-BYTE-RANGE（不重叠对照） |
| 跨 16B 与跨页（G-CROSS） | S-CROSS-16B | S-CROSS-PAGE、S-UQ | S-CROSS-16B（页边界负对照按模型） | na | na | S-CROSS-16B（缩短不跨段/跨页 tag 负对照） |
| VA/PA 一致性与别名安全（G-VAPA） | S-VAPA-CONSISTENCY（集合一致） | S-VAPA-ALIAS-SAFETY（禁止旧值） | S-VAPA-CONSISTENCY、S-VAPA-ALIAS-SAFETY | S-VAPA-ALIAS-SAFETY（等待亦可禁止旧值） | na | S-VAPA-ALIAS-SAFETY（负对照） |
| 等待原因与身份（G-WAIT） | S-WAIT-STRICT/S-WAIT-PRECISE（无等待对照） | na | na | S-WAIT-STRICT、S-WAIT-PRECISE、S-WAIT-IDENTITY-ADDR | S-WAIT-IDENTITY-DATA | S-WAIT-STRICT/S-WAIT-PRECISE（无等待对照） |
| CBO（G-CBO） | S-CBO-ZERO（gap，编码待确认） | S-CBO-OTHER（gap，编码待确认） | na | na | S-CBO-ZERO（dataValid=0 对照，gap） | na |
| UnalignQueue（G-UQ） | S-UQ（负对照） | S-UQ、S-CROSS-PAGE | na | na | na | S-UQ（无效页） |
| S1 快照与 S2 live（G-LIVE） | S-LIVE-S2（data/mask 快照） | S-LIVE-S2（live 改变原因） | S-LIVE-S2（live PA/CAM） | S-LIVE-S2（live 精确 MDP） | na | na |
| 空闲与并发（G-IDLE/G-CONCURRENT） | S-CONCURRENT | na | na | na | na | S-IDLE、S-CONCURRENT（排空） |
| 初始化与外部条件（G-OPEN） | gap（FWD-INIT-OPEN/FWD-ENCODING-OPEN） | gap（CBO 编码） | gap | gap | gap | out-of-domain（FWD-SCOPE-OPEN 交付门槛/基线/上层承接） |

大空间与抽样理由：

- **字节旋转**：16 种 load 字节起点偏移 × {1,2,4,8,16} 字节长度是有限且可穷举的定向网格（80 组合），逐有效字节比较；不展开 2^16 byteMask 与全部 128 位数据取值。
- **年龄回绕**：用定向边界覆盖 64 槽物理窗口、first/second flag 多圈回绕、128 满池端点与 load 超物理窗口，不穷举全部 SqPtr 环状态；128 端点语义为 inferred，首轮实测核对。
- **并发与随机**：3 lane 同拍/背靠背与固定种子合法约束随机只补大空间，边界、取消、回绕、跨 16B/跨页、VA/PA 别名等高风险交叉由定向场景保证；随机记录种子与 run，不声称字面穷举全部状态。
- **VA/PA 别名**：用可区分的同 VA 异 PA、VA 别名同 PA、跨 word 别名与重叠/不重叠/年轻/无效成对对照，覆盖代表性错误（旧值被安全接受）而非全组合。
- **等待身份**：用 deqPtr/physicalQueueUpper 跨代与低/高年龄段定向样本覆盖完整 SqPtr 身份，不做所有指针组合笛卡尔积。

## 硬件事务与观察约定

- 时钟与相位：唯一时钟 `clock`，所有 `RegEnable/RegNext` 在时钟上升沿更新；无 `reset`/`ready`。S0 请求是单周期事件：LoadQueue 侧查询生产者在上升沿以 `io_query_<lane>_s0Req_valid=1` 及合法 payload 提交一次查询，无 ready 反压；S1 拍在同 lane `io_query_<lane>_s1Req_paddr` 给前一拍同 lane 查询的物理地址，`io_query_<lane>_s1Kill` 在 S1 拍取消该 UID。S2 输出由 LoadQueue 侧接收端在 `s2Resp.valid=1` 的上升沿采样并比较；`s2Resp.valid=0` 拍不比较 payload。
- store bank：PSQ 侧 store 生产者通过 `io_dataEntriesIn_<slot>_*`（`size`/`vaddr`/`paddrHigh`/`byteMask`/`data`/`cboType`）与 `io_ctrlEntriesIn_<slot>_*`（`dataValid`/`addrValid`/`cross16Byte`/`isCbo`）驱动 64 槽；物理地址低 12 位取 `vaddr[11:0]`，不另造 paddr 低位输入。store 输入可按 PSQ 协议逐拍更新。
- UQ 与公开边界：UnalignQueue 生产者驱动 `io_unalignEntriesIn_<0|1>_*` 与 `io_unalignValidIn_<0|1>`；PSQ 边界生产者驱动完整 SqPtr 的 `io_ctrlInfo_deqPtr_*` 与 `io_ctrlInfo_physicalQueueUpper_*`，参考按端口实际值（含 physicalQueueUpper 的一拍寄存滞后）使用，不私自按 `deqPtr+64` 重算。
- 前态与初始化：无 reset 端口；以连续 ≥2 个上升沿将 3 路 `s0Req_valid=0` 排空两级 valid 建立公开基线，不比较未初始化寄存器与无效 payload，不声称 reset 已验证。
- 事件类型：`s0Req.valid`/`s1Kill`/`s2Resp.valid` 是单周期 valid 事件；`forwardMask`/`forwardData` 在 S2 有效拍组合输出并由接收端在有效拍上升沿采样；`addrInvalid`/`dataInvalid` 的 valid 与完整 SqPtr 在有效拍比较，`dataInvalid.bits` 仅在 `dataInvalid.valid=1` 时比较；S2 实时输入（`dataEntriesIn`/`ctrlEntriesIn`/`ctrlInfo`/`addrValid`）可在 S2 拍内组合传播改变原因输出，`data/mask` 来自 S1 快照。
- 禁止副作用：无效 s0 查询、未选中 entry、`unalignValidIn=0` 的旧 UQ payload 不得产生义务或污染结果；每个已接受查询在有限窗口内结清且两级 valid 排空后无额外响应；不读取 DUT 内部 `selectOH`/`ageMask*`/`overlap*`/`vaddrForward` 作为 oracle 或观察点。

## 场景与完成义务

场景 ID、合法 stimulus、独立 expected、oracle 与 completion 见下方 YAML 的 `scenarios`，逐场景结果域与状态见 `behavior_matrix`。全部 active 场景在后续实现阶段需通过 `@pytest.mark.scenario("<id>")` 关联并在真实原生 DUT 上执行；本阶段只定义计划，不填写尚未执行的 pass/fail。每个 active 场景要求有限观察窗口内所有已接受查询结清、无泄漏到后继 UID，并在 `s2Resp.valid=1` 拍完成独立比较；deferred 与 out-of-domain 场景写明缺口、关闭条件与承接方。

## 观察点、独立判据与一致性自检

观察点限于 design 规格 7.1 节列出的公开端口：3 lane 的 `s2Resp.valid`、`forwardMask`、`forwardData`、`forwardInvalid`、`matchInvalid`、`addrInvalid` 与 `dataInvalid` 的 valid 及完整 SqPtr。独立判据由输入侧 store 历史、load 请求历史、公开边界与 UQ/CBO 规则独立计算；不通过读取 DUT 或照抄 RTL 内部掩码消除差异，也不把旧基线历史数字当作当前 oracle。后续 coverage 实现与 tests 自检需对账行为族、结果域、场景 ID 与每条 requirement 的承接关系；机械检查通过只证明资料关联一致，不证明 oracle、实际比较或行为全集正确。

## 退出与残余

按用户指令采用报告交付并如实披露局限：全部 active 且具备独立判据的场景应真实执行并保留同轮 run/nodeid/种子/构建与覆盖产物；已知真实 FAIL、环境设施错误与未证明项分别记录。FWD-INIT-OPEN（无 reset 上电/初始化约定）、FWD-ENCODING-OPEN（MemorySize 4~7 与 CboType zero 编码来源 `MemCommon.scala`）、FWD-SCOPE-OPEN（交付门槛、基线身份与上层承接）保持 open/deferred/out-of-domain，不计 PASS；128 满池端点与首响应精确相位为 inferred，需首轮实测核对；跨页第二页整核可见性与别名架构后果不由本层证明。

## 基础 API 最小合法事务与独立判据

本节为阶段 9 事务 API 实现与后续 `@pytest.mark.api` 基础事务测试确定最小合法事务与独立判据；这些条目尚未执行功能信用用例，不计入 PASS 或功能覆盖。所有字段遵循 design 规格的 inferred 合法域，仅使用 size 0..3 的字节编码；size 4..7 与 CBO 编码仍保持 FWD-ENCODING-OPEN，不纳入最小独立判据。本阶段未发现新的 producer 或终态合同空白，既有 open 项按原状态保留，不编造权威依据。

| 最小情形 | 合法事务输入 | 独立判据（不读取 DUT 实际输出） | checkpoint / requirement / scenario 追溯 |
|---|---|---|---|
| 正常转发（单 store 对齐同 16B） | `StoreEntry(slot=0, size=2(4B), vaddr=0x1000, paddr_high=1, byte_mask=0x000F, data=逐字节0x20..0x2F, data_valid=1, addr_valid=1, cross_16_byte=0, is_cbo=0)`；`CtrlInfo(deq_ptr=SqPtr(0,0,0), physical_queue_upper=SqPtr(0,1,0))`（deq+64）；`LoadQuery(lane, vaddr=0x1000, sq_idx=SqPtr(0,0,1), size=2, wait=0, s1_paddr=0x1000, s1_kill=0)` | 独立固定规则：deqPtr(0,0,0) 到 load sqIdx(0,0,1) 的年龄域仅含 slot 0；store/load 字节范围均为 [0,3]、同页 tag 且同 16B 段，唯一候选被选中；`forward_mask = store.byteMask & 0xF = 0x000F`；有效 mask 位 0..3 的 `forward_data` 为 store 字节 0..3（0x20..0x23）；`forward_invalid=0`、`match_invalid=0`、`addr_invalid.valid=0`、`data_invalid.valid=0`、`s2Resp.valid=1` | C-PIPE-ORDER / FWD-PIPE-ORDER / S-PIPE-ORDER；C-BYTE-RANGE / FWD-BYTE-RANGE / S-BYTE-RANGE；C-VAPA-CONSISTENCY 的 VA/PA 一致负对照 |
| 取消（S1 kill） | 同上 store/ctrlInfo；`LoadQuery` 同上但 `s1_kill=1`（S0 仍为合法接受请求） | 独立 kill 流水规则：S0 接受该 UID；S1 拍 `s1Kill=1` 取消，下一拍（S0 后第 2 沿）`s2Resp.valid=0`；被 kill UID 不计响应比较义务且不污染后继；checker 记 cancelled、outstanding=0，并观察其应到 S2 拍无额外有效响应 | C-KILL / FWD-KILL / S-KILL；C-PIPE-ORDER / FWD-PIPE-ORDER |
| 数据未就绪（选中候选 dataValid=0） | 同上但 `store.data_valid=0`、`addr_valid=1` | 独立选择/数据有效性规则：唯一较老候选被选中但 `data_valid=0`，`s2Resp.valid=1` 且 `data_invalid.valid=1`、`data_invalid.bits = SqPtr(0,0,0)`（slot 0 在当前 deqPtr 代的完整 SqPtr）；`addr_invalid.valid=0`、`forward_invalid=0`、`match_invalid=0`；mask/data 仍按被选 store 的 byteMask/data 独立旋转规则计算 | C-SELECT-NODATA / FWD-SELECT-NODATA / S-SELECT-NODATA；C-WAIT-IDENTITY / FWD-WAIT-IDENTITY |
| 无效 s0（空闲拍） | 3 路 `s0Req.valid=0`（payload 任意）连续至少 2 个上升沿，无排队/在途查询 | 独立 valid 门控规则：无 S0 接受、无响应义务；`s2Resp.valid=0` 拍不比较 payload；两级 valid 排空后有限观察窗口内无额外有效响应；finish 不得清债 | C-IDLE / FWD-IDLE / S-IDLE；C-PIPE-ORDER 排空义务 |
| 缺失/非法输入（准入负例） | 非 kill 查询缺独立 `ExpectedResponse`；未知字段；非法 lane/size/slot/SqPtr/地址位宽；重复 lane 计划或重复 UID claim | 环境/事务构造器或 checker 在准入边界显式报错（不补零、不默认放行），不产生 DUT 功能结论；合法对照不被误拒 | C-PIPE-ORDER 合法域前置；legal-stimulus 准入约束 |

最小判据由 `transactions.py` 的 `minimal_legal_forward_case()`、`minimal_legal_kill_query()`、`independent_minimal_expected()` 与 `LoadRequest` 构造；固定输入和固定期望来自上述独立规则，不读取 DUT 实际输出反推。环境 API 明确区分请求发射（`submit`/`enqueue`）、流水接受（`accept`/`driver.send`）、响应交付（`receive`/`offer`）与结束核对（`finish`）：`driver.send` 只等待 S0 接受而不等于响应完成；`receive` 按合同拍返回首个响应或取消应到拍观察；`finish` 只结清既有义务并核对守恒，不补响应、不复位、不清债。

```yaml
kind: verification
dut: ForwardModule
behavior_matrix:
- scenario: S-PIPE-ORDER
  outcome: 正常单/多 lane 查询响应与排空
  status: planned
- scenario: S-PIPE-ORDER
  outcome: S0 后第 2 上升沿相位实测确认
  status: planned
- scenario: S-PIPE-ORDER
  outcome: 反压 ready 握手或 S1 响应
  status: na
  reason: 当前 top 无 ready 与 s1Resp 端口，不存在握手反压或 S1 响应行为；不属本层观察义务。
- scenario: S-KILL
  outcome: S1 kill 取消对应 UID 且后继不污染
  status: planned
- scenario: S-AGE-DOMAIN
  outcome: 域内候选转发与域外/年轻/已出队/addrValid=0 排除
  status: planned
- scenario: S-AGE-OUT-OF-RANGE
  outcome: load 超 physicalQueueUpper 候选裁剪
  status: planned
- scenario: S-AGE-WRAP
  outcome: 64 槽多圈回绕与超物理窗口查询
  status: planned
- scenario: S-AGE-WRAP
  outcome: 恰好 128 个老 store 满池端点
  status: gap
  reason: 128 满池端点语义来自旧文档推断且当前源码未显式展开，独立 oracle 为 inferred；首轮实测核对前保留 gap，不作为已证明行为。
- scenario: S-SELECT-YOUNGEST
  outcome: 多候选选最年轻较老 store
  status: planned
- scenario: S-SELECT-YOUNGEST
  outcome: 最年轻未就绪不回退更老数据
  status: planned
- scenario: S-SELECT-NODATA
  outcome: 选中未就绪 dataInvalid 完整 SqPtr 身份
  status: planned
- scenario: S-SELECT-NODATA
  outcome: 无候选 dataInvalid.valid=0
  status: planned
- scenario: S-SELECT-MULTI
  outcome: 多候选不完整覆盖 forwardInvalid 重放
  status: planned
- scenario: S-SELECT-MULTI
  outcome: 单/多候选完整覆盖负对照
  status: planned
- scenario: S-BYTE-RANGE
  outcome: 未对齐/跨 16B 范围重叠转发
  status: planned
- scenario: S-BYTE-RANGE
  outcome: 缩短/对齐/不重叠负对照
  status: planned
- scenario: S-BYTE-ROTATE
  outcome: 16 偏移 x 长度旋转截取
  status: planned
- scenario: S-SIZE-DOMAIN
  outcome: size 0..3 字节范围
  status: planned
- scenario: S-SIZE-DOMAIN
  outcome: size 4..7 按 16B 语义
  status: gap
  reason: MemorySize 4~7 编码来源 MemCommon.scala 未提供（FWD-ENCODING-OPEN），独立 oracle 仅 inferred；保留 gap，确认前不计 PASS。
- scenario: S-CROSS-16B
  outcome: 同页 next 16B 跨段命中
  status: planned
- scenario: S-CROSS-16B
  outcome: 不跨段与跨页 tag 负对照
  status: planned
- scenario: S-CROSS-PAGE
  outcome: 较老有效 UQ 跨页页触发 forwardInvalid
  status: planned
- scenario: S-CROSS-PAGE
  outcome: 无效/年轻/错 SQ/错地址负对照
  status: planned
- scenario: S-VAPA-CONSISTENCY
  outcome: VA/PA 集合不一致 matchInvalid
  status: planned
- scenario: S-VAPA-CONSISTENCY
  outcome: VA/PA 集合一致正常转发
  status: planned
- scenario: S-VAPA-ALIAS-SAFETY
  outcome: 更年轻物理别名禁止旧值安全完成
  status: planned
- scenario: S-VAPA-ALIAS-SAFETY
  outcome: 非别名/年轻/无效负对照
  status: planned
- scenario: S-WAIT-STRICT
  outcome: strict 等待 addrInvalid(loadSqIdx-1)
  status: planned
- scenario: S-WAIT-STRICT
  outcome: 无等待与 load 超范围对照
  status: planned
- scenario: S-WAIT-PRECISE
  outcome: waitSqIdx 已退休/窗口内/窗口外精确 MDP
  status: planned
- scenario: S-WAIT-PRECISE
  outcome: strict 与 loadWaitBit=0 屏蔽对照
  status: planned
- scenario: S-WAIT-IDENTITY-ADDR
  outcome: addrInvalid 完整 SqPtr 身份（strict/non-strict）
  status: planned
- scenario: S-WAIT-IDENTITY-DATA
  outcome: dataInvalid 完整 SqPtr 身份（低/高年龄段）
  status: planned
- scenario: S-CBO-ZERO
  outcome: CBO.zero 零数据转发与 dataValid=0 对照
  status: gap
  reason: CboType zero 编码来自未提供的 MemCommon.scala（FWD-ENCODING-OPEN），独立 oracle 仅 inferred；按推断编码探测但保留 gap，确认前不计 PASS。
- scenario: S-CBO-OTHER
  outcome: 非 zero CBO forwardInvalid 重放
  status: gap
  reason: 非 zero 判定依赖未提供的 MemCommon.scala CboType 编码（FWD-ENCODING-OPEN），独立 oracle 仅 inferred；保留 gap，确认前不计 PASS。
- scenario: S-UQ
  outcome: 较老有效 UQ 页触发 forwardInvalid
  status: planned
- scenario: S-UQ
  outcome: 无效/年轻/错 SQ/错地址 UQ 负对照
  status: planned
- scenario: S-LIVE-S2
  outcome: S2 live 改变原因输出
  status: planned
- scenario: S-LIVE-S2
  outcome: S1 快照 data/mask 保持
  status: planned
- scenario: S-IDLE
  outcome: 无效查询、排空与禁用 UQ payload 无义务
  status: planned
- scenario: S-CONCURRENT
  outcome: 3 lane 并发/背靠背与固定种子随机结清
  status: planned
- scenario: S-INIT-OPEN
  outcome: 无 reset 上电/初始化约定
  status: gap
  reason: 无 reset 端口且上电初始化/排空约定未由用户或设计负责人确认（FWD-INIT-OPEN）；需外部确认后补齐并关闭。
- scenario: S-INIT-OPEN
  outcome: 复位取消与复位生效沿
  status: na
  reason: 当前 top 无 reset 端口，不存在复位沿或在途复位取消行为；仅上电初始化约定保留在 FWD-INIT-OPEN。
- scenario: S-ENCODING-OPEN
  outcome: MemCommon 编码独立确认
  status: gap
  reason: MemorySize 4~7 与 CboType zero 编码来源 MemCommon.scala 未提供（FWD-ENCODING-OPEN）；需用户提供权威资料后补齐独立语义。
- scenario: S-SCOPE-OPEN
  outcome: 交付门槛、基线身份与上层承接确认
  status: out-of-domain
  reason: 交付门槛、基线对齐与跨页/别名架构后果属用户与上层承接范围，不由 ForwardModule 本层硬件行为验证；本层按报告交付披露局限。
scenarios:
- id: S-PIPE-ORDER
  requirement: FWD-PIPE-ORDER
  stimulus: 前态：连续至少 2 个时钟上升沿将 3 路 io_query_<lane>_s0Req_valid=0 以排空两级 valid。激励：由单元测试代驱的 LoadQueue 侧查询生产者（仅扮演 S0/S1 端口接口角色）在某
    lane 的单个上升沿驱动 s0Req_valid=1 及合法 vaddr/sqIdx/size/loadWaitBit/loadWaitStrict/waitSqIdx 保持到下一拍（单周期事件，无 ready 握手），下一拍在同 lane
    的 s1Req_paddr 给对应物理地址且 s1Kill=0，其余拍 s0Req_valid=0；另做 3 lane 同拍有效和同 lane 背靠背连续有效。
  expected: 在 S0 有效拍后的第 2 个时钟上升沿，该 lane 的 s2Resp.valid=1 且仅该 UID 产生一次响应；无 s1Kill 的每个已接受请求恰好一个响应、不重复不丢失；连续无效 s0Req 输入后两级 valid
    在有限拍内排空、s2Resp.valid=0；valid=0 拍不比较 payload。相位以首轮实测核对（当前 inferred）。
  oracle: 独立 2 级 valid 流水时序模型（依据 ForwardModule/design__forward-module.md#4 与 NewStoreQueue.scala 相位说明；inferred，不含 RTL 内部选择逻辑）；UID
    与响应一一对应关系由输入侧 UID 历史维护。
  completion: 逐 lane 核对所有已接受查询各得到恰好一次响应，响应拍仅比较 s2Resp.valid=1 的完整输出；最后连续 >=2 拍 s0Req_valid=0 后有限观察窗口内无额外 s2Resp.valid=1，完成计数与输入接受计数相等。
  status: active
- id: S-KILL
  requirement: FWD-KILL
  stimulus: LoadQueue 侧查询生产者先在 lane L 的上升沿驱动 s0Req_valid=1（合法请求 A），下一拍（A 的 S1 拍）同 lane 驱动 s1Kill=1，同时 s1Req_paddr 给 A 的地址；再下一拍同
    lane 驱动新请求 B 的 s0Req_valid=1 且 s1Kill=0；另在另一 lane 同拍发独立请求 C，并在 A 已进入 S2 后对后续请求置 s1Kill 作对照。
  expected: A 因 S1 拍 s1Kill=1 被取消，其对应 S2 拍 s2Resp.valid=0；B 与 C 不受影响，各在自身 S0 后第 2 个上升沿产生一次 s2Resp.valid=1 且输出与独立模型一致；不回溯取消已进入
    S2 的响应；被 kill UID 不产生比较义务，也不污染后继 UID。
  oracle: 独立 kill 门控流水模型：S2 有效 = S0 有效延迟一拍后在 S1 拍未被 kill；UID 身份来自输入历史。
  completion: 核对被 kill UID 的 s2Resp.valid=0 且后继/其他 lane 请求全部结清，最终排空后有限观察窗口无额外有效响应。
  status: active
- id: S-AGE-DOMAIN
  requirement: FWD-AGE-DOMAIN
  stimulus: 前态：PSQ 侧 store 生产者经 io_dataEntriesIn_<slot>_* 与 io_ctrlEntriesIn_<slot>_* 写入可区分 store，并同时经 io_ctrlInfo_deqPtr_*、io_ctrlInfo_physicalQueueUpper_*
    给出合法公开边界；在 deqPtr 之后且在 physicalQueueUpper 物理窗口内的较老槽、deqPtr 之前的已出队槽、窗口外年轻槽、addrValid=0 槽分别布置与 load 地址重叠的 store。LoadQueue
    侧查询生产者发送匹配 load 的 s0Req_valid=1 一拍并在下一拍给 s1Req_paddr。
  expected: S2 有效拍（s2Resp.valid=1）中只有域内且 addrValid=1 的合法候选可被选：已出队/年轻/窗口外/addrValid=0 槽不参与选择或物理 CAM，不产生旧值转发；forwardMask/forwardData/dataInvalid/matchInvalid
    及完整 SqPtr 与独立年龄模型一致。
  oracle: 独立环形年龄模型：按公开 deqPtr/physicalQueueUpper 的完整 SqPtr 比较（first_flag/second_flag/value）计算候选域并按地址范围选最年轻；不读取 DUT 内部 ageMask/selectOH。
  completion: 逐候选核对域内/域外、年轻、addrValid=0 的取舍与独立模型一致；每个已接受查询结清，排空后无额外响应。
  status: active
- id: S-AGE-OUT-OF-RANGE
  requirement: FWD-AGE-DOMAIN
  stimulus: LoadQueue 侧查询生产者发送 load sqIdx 严格晚于公开 physicalQueueUpper 的合法环形查询（s0Req_valid=1 一拍），同拍由 PSQ 边界生产者提供与 load 距离小于 128
    但超出 64 物理窗口的 deqPtr/physicalQueueUpper；物理窗口中仍有与 load 地址重叠的 store。下一拍给 s1Req_paddr。
  expected: S0 捕获 loadOutOfRange=1 后以公开 physicalQueueUpper 掩码裁剪候选域，超出物理窗口的 load 不被当作与窗口内槽可比较；S2 有效拍输出原因与完整 SqPtr 身份与独立模型一致（strict
    超范围等待由 S-WAIT-STRICT 另验）。
  oracle: 独立年龄域模型以公开 physicalQueueUpper 裁剪，不按 slot 数值或 deqPtr+64 重算。
  completion: 核对超范围查询的候选裁剪、响应唯一性与完整 SqPtr 身份，全部已接受查询结清。
  status: active
- id: S-AGE-WRAP
  requirement: FWD-AGE-WRAP
  stimulus: 在 64 物理槽上让公开 deqPtr 与 physicalQueueUpper 跨越 first_flag/second_flag 多圈回绕布置 store：覆盖低/高两段候选、恰好 128 个较老 store 的满池端点、以及
    load 超出 64 项物理窗口但距 deqPtr 小于 128 的查询；LoadQueue 侧查询生产者逐 lane 在上升沿驱动 s0Req_valid=1 并在下一拍给 s1Req_paddr。
  expected: S2 有效拍中较老/年轻关系按完整 SqPtr（first_flag/second_flag/value）判定，不以 slot 数值排序；跨回绕两段候选均被正确纳入并按最年轻选择，128 满池端点行为与公开模型一致（端点语义为
    inferred，需首轮实测核对）。
  oracle: 独立完整 SqPtr 环形年龄模型；128 端点语义来自 ForwardModule/design__forward-module.md#2（inferred），不照抄 RTL 边界表达式。
  completion: 覆盖 64 槽与双 flag 多圈回绕、128 满池端点及超物理窗口查询，逐 UID 与独立 SqPtr 模型比对并结清全部响应；端点差异保留为未确认项。
  status: active
- id: S-SELECT-YOUNGEST
  requirement: FWD-SELECT-YOUNGEST
  stimulus: PSQ store 生产者布置多个均与 load 地址范围重叠且 addrValid=1 的较老 store，含最年轻 store 的 dataValid=0 未就绪、更老 store dataValid=1 就绪，以及候选分布在回绕低/高两段；LoadQueue
    侧查询生产者发送匹配 load 的 s0Req_valid=1 一拍，下一拍给 s1Req_paddr。
  expected: 存在多候选时只选完整 SqPtr 年龄最年轻的较老 store；最年轻未就绪时输出指向该最年轻 store 完整 SqPtr 的 dataInvalid.valid=1，不回退到更老 store 的旧数据；forwardData/forwardMask
    与独立模型一致。
  oracle: 独立年龄排序模型：由输入 store 历史按完整 SqPtr 选最年轻，不按 slot 号或 PA 命中数。
  completion: 多候选、最年轻未就绪与跨回绕两段候选均与独立模型逐 UID 比对并结清；确认没有旧数据回退被接受。
  status: active
- id: S-SELECT-NODATA
  requirement: FWD-SELECT-NODATA
  stimulus: 两组合法查询：A 组选中候选为普通 store 且 io_ctrlEntriesIn_<slot>_dataValid=0（addrValid=1，非 CBO.zero）；B 组不存在任何匹配候选。LoadQueue 侧查询生产者分别驱动
    s0Req_valid=1 一拍并在下一拍给 s1Req_paddr。
  expected: A 组 S2 有效拍 dataInvalid.valid=1 且 dataInvalid.bits 的完整 SqPtr（first_flag/second_flag/value）指向该被选 store；B 组 dataInvalid.valid=0，不捏造有效
    dataInvalid；forwardInvalid/matchInvalid 与独立模型一致。
  oracle: 独立选择与数据有效性模型；dataInvalid 身份来自输入 store 的完整 SqPtr 历史。
  completion: 两类样本与独立模型一致，所有已接受查询结清；dataInvalid.bits 仅在 valid=1 时比较。
  status: active
- id: S-SELECT-MULTI
  requirement: FWD-SELECT-MULTI
  stimulus: A 组：布置多个较老匹配候选，最年轻所选 store 的字节范围未完整覆盖 load 范围（byteStart > load start 或 byteEnd < load end）；B 组对照：单候选完整覆盖；C 组对照：多候选且所选最年轻完整覆盖。LoadQueue
    侧查询生产者发送 s0Req_valid=1 一拍并在下一拍给 s1Req_paddr。
  expected: A 组 S2 有效拍 forwardInvalid=1 要求重放且不拼接多个 store 的旧值；B/C 组不误报 forwardInvalid，正常转发与完整覆盖一致；matchInvalid 在多候选不完整覆盖时按独立模型门控。
  oracle: 独立字节范围覆盖模型（不读取 DUT 内部 selectOH/overlap mask）；单候选/多候选完整覆盖作为负对照。
  completion: 三组对照与独立覆盖模型逐项比对并结清；非 zero CBO 与 UQ 原因分别由 S-CBO-OTHER/S-UQ 检查，不混入本场景。
  status: active
- id: S-BYTE-RANGE
  requirement: FWD-BYTE-RANGE
  stimulus: PSQ store 生产者布置未对齐或跨 16B 的 store 与 word 对齐 load；对照含缩短 store 使其不覆盖 load 尾、store 结尾对齐、load 缩短只读首段/次段、以及地址范围完全不重叠。LoadQueue
    侧查询生产者发送 s0Req_valid=1 一拍并在下一拍给与 S0 vaddr 同页内偏移一致的 s1Req_paddr。
  expected: 重叠判断使用真实字节范围 [byteStart, byteEnd]（byteStart=vaddr[3:0]，byteEnd=byteStart+ByteOffset(size)，5 位允许跨 16B），load 命中
    next 16B 段时范围整体加 16B；不以 byteMask 位图相交替代。S2 有效拍 forwardMask/forwardData 仅对有效 mask 位字节与独立范围模型一致，不重叠对照无候选。
  oracle: 独立字节范围模型与独立旋转/截取算法；不读取 RTL 生成的 VA overlap mask。
  completion: 覆盖未对齐、跨 16B、缩短/对齐/不重叠对照，逐有效字节与独立范围模型比较且所有已接受查询结清。
  status: active
- id: S-BYTE-ROTATE
  requirement: FWD-BYTE-ROTATE
  stimulus: 对 16 种 load 字节起点偏移（vaddr[3:0]=0..15）与长度 1、2、4、8、16 字节定向组合：PSQ store 生产者在某 16B 段提供可区分的逐字节数据与 byteMask，LoadQueue
    侧查询生产者发送匹配 load 的 s0Req_valid=1 一拍并在下一拍给 s1Req_paddr。
  expected: S2 有效拍按 load 起点与所选 store 起点差值旋转/重排 16B 数据与 mask，截取 load 长度并放到 load 的 16B 偏移；仅比较有效 mask 位对应字节，无效字节不参与比较；forwardMask
    受 s2Resp.valid 门控，valid=0 拍不比较。
  oracle: 独立旋转/截取算法（输入字节数组按字节偏移平移并按 load 长度截断）；固定逐字节期望表。
  completion: 定向覆盖 16 偏移 x {1,2,4,8,16} 字节长度组合，逐有效字节与独立算法一致并结清全部响应；大空间只做该定向网格，不做全部地址/数据笛卡尔积。
  status: active
- id: S-SIZE-DOMAIN
  requirement: FWD-SIZE-DOMAIN
  stimulus: 对 size 0..7 分别施加合法 store 与 load（io_query_s0Req_size 与 io_dataEntriesIn_size），在 S0 拍驱动 s0Req_valid=1 并在下一拍给 s1Req_paddr；同拍布置与
    load 重叠的 store。
  expected: size 0/1/2/3 分别按 1/2/4/8 字节范围；size 4..7 按 16 字节语义（当前 inferred，待 MemCommon.scala 确认）。S2 有效拍字节范围、forwardMask 与有效
    forwardData 与独立范围模型一致；size 4..7 结果标记 uncertain，不当作独立 PASS。
  oracle: 独立字节范围模型参数化 MemorySize 表（0..3 来自设计说明，4..7 为 inferred，编码来源 MemCommon.scala 未提供，见 FWD-ENCODING-OPEN）。
  completion: size 0..7 样本均真实执行并结清；0..3 完成独立比较，4..7 保留 inferred/uncertain 待编码确认，不跳过 5..7。
  status: active
- id: S-CROSS-16B
  requirement: FWD-CROSS-16B
  stimulus: PSQ store 生产者布置同页跨 16B store（ctrlEntriesIn_cross16Byte=1，页内 16B 偏移为 k），LoadQueue 侧查询生产者发送页内 16B 偏移为 k+1 的 load（s0Req_valid=1
    一拍，下一拍 s1Req_paddr 与 S0 vaddr 同页偏移一致）；对照含不跨段缩短 store、以及 store 与 load 位于不同 4KB 页（页 tag 不同）。
  expected: 同页且 cross16Byte=1 且 store 页内 16B 偏移 +1 等于 load 页内 16B 偏移时 store 作为 next 16B 候选参与匹配；不跨段对照不作为 next 候选；跨页 tag 不同对照无错误长进位；S2
    有效拍 forwardMask/forwardData/matchInvalid 与独立模型一致。
  oracle: 独立页内偏移/页 tag 范围与旋转模型，按 4KB 页截断比较。
  completion: 跨段命中、缩短不跨段与页边界负对照均与独立模型比对并结清；跨页第二页可见性不属本层，由 S-CROSS-PAGE/S-UQ 与上层承接。
  status: active
- id: S-CROSS-PAGE
  requirement: FWD-CROSS-PAGE
  stimulus: UnalignQueue 生产者经 io_unalignEntriesIn_<0|1>_* 与 io_unalignValidIn_<0|1> 提供较老跨页第二页：unalignValidIn=1、条目 sqIdx 在
    load sqIdx 之前、条目 paddr[47:4] 等于同 lane S1 拍 io_query_<lane>_s1Req_paddr[47:4]；LoadQueue 侧查询生产者发送对应 load 的 s0Req_valid=1
    并在下一拍给匹配 s1Req_paddr。另做无效页、年轻页、错误 SQ、地址不匹配负对照。
  expected: 有效较老且地址/SQ 匹配的 UQ 第二页使 S2 有效拍 forwardInvalid=1 要求重放；无效/年轻/错误 SQ/地址不匹配页不产生假 forwardInvalid，正常转发输出与独立模型一致；本配置不声称支持跨页转发。
  oracle: 独立 UQ 匹配规则：valid && entry.sqIdx 早于 loadSqIdx（完整 SqPtr）&& entry.paddr[47:4]===s1Req_paddr[47:4]；不把 UQ 分配/释放当作本层行为。
  completion: 较老有效页与四类负对照覆盖两个 UQ 输入项，与独立规则比对并结清全部已接受查询。
  status: active
- id: S-VAPA-CONSISTENCY
  requirement: FWD-VAPA-CONSISTENCY
  stimulus: PSQ store 生产者布置同 VA 异 PA、VA 别名同 PA、以及 VA 候选集合与 PA 命中集合不一致的 store；并在 S1 选择后至 S2 有效拍前/拍中更新 io_dataEntriesIn_<slot>_paddr/cross16Byte
    与 io_ctrlEntriesIn_isCbo。LoadQueue 侧查询生产者发送 load 的 s0Req_valid=1 一拍并在下一拍给 s1Req_paddr。
  expected: S2 实时用 dataEntriesIn/ctrlEntriesIn 的 paddr/cross16Byte/isCbo 与 S1 捕获候选域做物理匹配，并与 VA 候选集合逐位一致性比较：集合不一致且 s2SafeForward
    时 matchInvalid=1 要求重放；多候选不完整覆盖时 matchInvalid=0 由 forwardInvalid 表达。不以内部 vaddrForward/overlap mask 作 oracle。
  oracle: 独立 PA 字节范围集合模型：独立计算同候选域的 VA 与 PA 命中集合再 XOR；不读取 DUT 内部掩码。
  completion: 同 VA 异 PA、别名同 PA、集合不一致及 S2 拍 PA 更新样本按独立集合一致性逐项比较并结清。
  status: active
- id: S-VAPA-ALIAS-SAFETY
  requirement: FWD-VAPA-ALIAS-SAFETY
  stimulus: PSQ store 生产者布置 VA1 老 store、VA2 更年轻 store（二者 PA 物理别名重叠）、load 使用 VA1；含跨 word 别名与重叠/不重叠/年轻/无效负对照。LoadQueue 侧查询生产者发送
    load 的 s0Req_valid=1 一拍并在下一拍给 s1Req_paddr。
  expected: 若存在更年轻但仍早于 load、有效且与 load 字节范围重叠的物理别名 store，则旧 VA1 store 的数据不得被安全接受：S2 有效拍必须出现 matchInvalid=1、forwardInvalid=1
    或独立模型要求的等待原因；负对照不产生假 matchInvalid/forwardInvalid。
  oracle: 独立 PA 字节范围安全性质：对同 PA 更年轻有效重叠 store 禁止旧值被安全接受；不读取 DUT VA overlap mask。
  completion: 跨 word 别名、重叠/不重叠/年轻/无效负对照均按独立安全性质判定并结清；未出现禁止结果才算安全。
  status: active
- id: S-WAIT-STRICT
  requirement: FWD-WAIT-STRICT
  stimulus: LoadQueue 侧查询生产者发送 loadWaitStrict=1 的查询（s0Req_valid=1 一拍），并在 S1 拍通过 PSQ store 生产者布置较老且 io_ctrlEntriesIn_addrValid=0
    的 store；另做 load 超出物理范围（S0 捕获 loadOutOfRange=1）对照及全部较老 addrValid=1 无等待对照。下一拍给 s1Req_paddr。
  expected: strict=1 且存在较老 addrValid=0 store 或 loadOutOfRange=1 时，S2 有效拍 addrInvalid.valid=1 且 addrInvalid.bits 为 loadSqIdx-1
    的完整 SqPtr；不因 load 超范围或 addrValid 迟到过早解除；无等待条件时 addrInvalid.valid=0。
  oracle: 独立 strict 等待模型：较老 addrValid=0 或 loadOutOfRange 的 S1 取样决定等待，身份由输入 load sqIdx-1 完整 SqPtr 计算。
  completion: strict 有等待、load 超范围与全部 addrValid=1 无等待对照均与独立模型比对并结清。
  status: active
- id: S-WAIT-PRECISE
  requirement: FWD-WAIT-PRECISE
  stimulus: LoadQueue 侧查询生产者发送 loadWaitStrict=0、loadWaitBit=1 且指定 waitSqIdx 的查询；waitSqIdx 分别取已退休（早于 deqPtr）、物理窗口内（addrValid=0
    与 =1 两态）、窗口外；并在 S2 有效拍前/拍中由 PSQ 边界生产者更新 io_ctrlInfo_deqPtr/physicalQueueUpper 及 ctrlEntriesIn_addrValid。另做 loadWaitBit=0
    与 strict=1 屏蔽对照。
  expected: strict=0 且 loadWaitBit=1 时对 waitSqIdx 精确 MDP：已退休不阻塞；窗口内读取 S2 当拍 ctrlEntriesIn[waitSqIdx.value].addrValid；窗口外等待；addrInvalid.valid=1
    时 bits 为 waitSqIdx 完整 SqPtr；strict=1 时选择 strict 结果屏蔽本路径；loadWaitBit=0 无精确等待。
  oracle: 独立精确 MDP 模型使用 S2 实时 deqPtr/physicalQueueUpper 与 addrValid，不冻结为 S1 快照。
  completion: 已退休/窗口内 addrValid=0,1/窗口外/strict 屏蔽/loadWaitBit=0 对照全部与独立模型比对并结清。
  status: active
- id: S-WAIT-IDENTITY-ADDR
  requirement: FWD-WAIT-IDENTITY
  stimulus: PSQ 边界生产者提供 deqPtr 与 physicalQueueUpper 跨代（跨 first_flag/second_flag）、load 与 deqPtr 距离 <128 但物理窗口外、低/高年龄段的边界；LoadQueue
    侧查询生产者分别发送 strict=1 与 strict=0 且需要 addrInvalid 的查询（s0Req_valid=1 一拍，下一拍 s1Req_paddr）。
  expected: addrInvalid.valid=1 的 S2 有效拍完整 SqPtr（first_flag/second_flag/value[5:0]）与独立身份模型逐位一致：strict 指向 loadSqIdx-1，非 strict
    指向 waitSqIdx；不裁剪为物理窗口内 slot。
  oracle: 独立 SqPtr 身份模型按输入 SqPtr 与公开边界计算，不使用错误 flags 或按 slot 数值排序。
  completion: deqPtr/upper 跨代、距离<128 物理窗口外、低/高线段与 strict/non-strict 身份来源均逐位比对并结清。
  status: active
- id: S-WAIT-IDENTITY-DATA
  requirement: FWD-WAIT-IDENTITY
  stimulus: 构造被选 store 数据未就绪且其 SqPtr 位于低/高年龄段、deqPtr 与 physicalQueueUpper 跨代的查询：PSQ store 生产者布置 dataValid=0 候选，LoadQueue 侧查询生产者发送匹配
    load 的 s0Req_valid=1 一拍并在下一拍给 s1Req_paddr。
  expected: dataInvalid.valid=1 的 S2 有效拍 dataInvalid.bits 完整 SqPtr（first_flag/second_flag/value[5:0]）指向被选物理槽，flags 按低/高年龄段与
    S1 当拍 deqPtr.operation_flag 独立模型确定；dataInvalid.bits 仅在 valid=1 时比较。
  oracle: 独立 SqPtr 身份模型按输入 store 身份与完整年龄段计算。
  completion: 跨代与低/高年龄段 dataInvalid 身份逐位比对并结清，valid=0 拍不比较 bits。
  status: active
- id: S-CBO-ZERO
  requirement: FWD-CBO-ZERO
  stimulus: PSQ store 生产者布置 isCbo=1 且 cboType 取推断 zero 编码的 store（addrValid=1、dataValid=1 与 dataValid=0 对照），load 与 store 同
    cacheline 但不同 16B 偏移；LoadQueue 侧查询生产者发送匹配 load 的 s0Req_valid=1 一拍并在下一拍给 s1Req_paddr。
  expected: 按推断的 CboType.zero 编码，addrValid=1/dataValid=1 的 CBO.zero 以零数据参与同 cacheline 匹配并允许转发，forwardData 零值、forwardMask 与独立模型一致，不误报重放；dataValid=0
    对照不误当有效数据。编码来源未确认前该结果保持 inferred/gap，不计独立 PASS。
  oracle: 独立 CBO 语义模型（zero 编码来自 FWD-ENCODING-OPEN 的 inferred 假设，MemCommon.scala 未提供）；同 cacheline 规则按 DCacheLineOffset 截断。
  completion: 编码确认后逐样本与独立模型比较并结清；当前按推断编码探测并保留 gap，不把未确认编码当作已通过。
  status: active
- id: S-CBO-OTHER
  requirement: FWD-CBO-OTHER
  stimulus: PSQ store 生产者布置 isCbo=1 且 cboType 取推断非 zero 编码的 store 作为被选候选，另做同 cacheline 普通 store 对照；LoadQueue 侧查询生产者发送匹配 load
    的 s0Req_valid=1 一拍并在下一拍给 s1Req_paddr。
  expected: 被选候选 isCbo=1 且 cboType 非 zero 时 S2 有效拍 forwardInvalid=1 要求重放，不把非 zero CBO 数据当作有效转发、不伪造数据；普通 store 对照正常转发。编码未确认前保持
    gap，不计独立 PASS。
  oracle: 独立 CBO 语义模型（非 zero 判定依赖未提供的 MemCommon.scala 编码，inferred）。
  completion: 编码确认后核对 forwardInvalid/forwardData/forwardMask/dataInvalid.valid 与独立模型一致并结清；当前保留 gap。
  status: active
- id: S-UQ
  requirement: FWD-UQ
  stimulus: UnalignQueue 生产者经两个输入项 io_unalignEntriesIn_<0|1> 与 io_unalignValidIn_<0|1> 依次提供：较老有效匹配页、错误 SQ 页、年轻页、以及 unalignValidIn=0
    但保留旧页 payload 的无效页；LoadQueue 侧查询生产者发送对应 load 的 s0Req_valid=1 一拍并在下一拍给与页 paddr[47:4] 匹配/不匹配的 s1Req_paddr。
  expected: 仅当 unalignValidIn=1、条目完整 sqIdx 早于 load sqIdx 且条目 paddr[47:4] 等于该 lane S1 paddr[47:4] 时 S2 有效拍 forwardInvalid=1；无效页（valid=0）、年轻页、错误
    SQ、地址不匹配均不产生假 forwardInvalid 或错误数据；覆盖两个 UQ 输入项。
  oracle: 独立 UQ 匹配规则（valid、完整 SqPtr 年龄、paddr[47:4] 相等）；UQ 分配/释放与第二页整核可见性不属本层。
  completion: 较老有效页与四类负对照覆盖两个 UQ 项，与独立规则比对并结清全部已接受查询。
  status: active
- id: S-LIVE-S2
  requirement: FWD-LIVE-S2
  stimulus: LoadQueue 侧查询生产者发送在 S1 被选择的 load（s0Req_valid=1 一拍，下一拍 s1Req_paddr）；PSQ 生产者分别在 S1->S2 边沿前、S2 有效拍前/拍中更新 io_dataEntriesIn_<slot>_paddr/cross16Byte、io_ctrlEntriesIn_<slot>_isCbo/addrValid
    以及 io_ctrlInfo_deqPtr/physicalQueueUpper，构造可改变原因输出的 live 变化。
  expected: S2 有效拍中 forwardData/forwardMask 来自 S1 快照（所选 store data/mask），而物理 CAM（paddr/cross16Byte/isCbo）、非 strict 精确 MDP
    的 addrValid 与 deqPtr/physicalQueueUpper 使用 S2 实时组合输入，变化可改变 forwardInvalid/matchInvalid/addrInvalid；strict 等待按 S1 取样。
  oracle: 独立两相位模型：S1 快照字段与 S2 live 字段分别建模，按端口每拍实际值计算；不冻结为单一快照。
  completion: 快照/实时分离、strict 按 S1 取样与 live PA/MDP 变化样本均与独立模型比对并结清。
  status: active
- id: S-IDLE
  requirement: FWD-IDLE
  stimulus: 连续多拍将 3 路 io_query_<lane>_s0Req_valid=0（含 payload 任意值），在 fixture 启动/切换空拍保持 s0Req_valid=0 至少 2 个上升沿；另在 unalignValidIn=0
    时保留旧 UQ payload；以及存在有效查询后插入空拍再发新查询。
  expected: 无效 s0 查询不产生 s2Resp.valid=1 响应；s2Resp.valid=0 拍不比较任何 payload；unalignValidIn=0 的旧 UQ payload 不影响重放判断；两级 valid 排空后有限观察窗口内无额外响应；有效查询仍按流水响应。
  oracle: 独立 valid 门控与排空模型；不比较未初始化寄存器与无效 payload。
  completion: 无效查询无有效响应、两级 valid 排空后有限窗口无响应，全部有效查询结清；无 reset 上电初始化约定保持 FWD-INIT-OPEN。
  status: active
- id: S-CONCURRENT
  requirement: FWD-CONCURRENT
  stimulus: 3 个 lane 同时（同拍有效）及背靠背连续发送不同流量的合法查询（不同 vaddr/size/sqIdx/wait 配置），并由 PSQ store 生产者按 PSQ 协议逐拍更新 store；再以固定种子合法约束随机生成多
    lane 查询序列，最后连续 >=2 拍所有 s0Req_valid=0。
  expected: 逐 lane 独立处理：每个已接受查询在有限窗口内恰好产生一次对应 UID 的 s2Resp.valid=1，lane 间互不影响，无泄漏到后继 UID；排空后有限窗口无额外响应；每个有效响应拍完整输出与独立模型一致。
  oracle: 独立逐 lane 参考模型与固定种子输入历史；随机只覆盖大空间，边界由定向场景保证，不宣称字面穷举。
  completion: 固定种子合法随机与 3 lane 并发/背靠背查询全部结清，完成计数等于接受计数，排空窗口无额外响应；记录种子与 run。
  status: active
- id: S-INIT-OPEN
  requirement: FWD-INIT-OPEN
  stimulus: 当前 top 无 reset 端口：按现有公开 bank 与连续 >=2 拍 3 路 s0Req_valid=0 排空两级 valid 建立基线；若用户/设计负责人确认初始化约定后再定义上电激励。
  expected: 在未确认初始化约定前，只观察公开端口排空行为；不比较未初始化寄存器与无效 payload，不声称 reset 或上电初值已验证。
  oracle: 尚无独立初始化合同（FWD-INIT-OPEN，basis=open）；不读取 SV 的 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT 作为规格。
  completion: 待用户或设计负责人确认无 reset 上电状态与初始化验收约定后补充并关闭；当前保持 deferred/open，不计 PASS。
  status: deferred
  reason: 无 reset 端口且上电初始化/排空约定未由用户或设计负责人确认（FWD-INIT-OPEN）；当前仅能以连续无效 s0 排空公开 valid 建立基线。
- id: S-ENCODING-OPEN
  requirement: FWD-ENCODING-OPEN
  stimulus: 待取得 MemCommon.scala 或权威编码后，对 size 4..7 与 CboType 子类型按确认编码施加合法 store/load 激励（s0Req_valid=1 一拍，下一拍 s1Req_paddr）。
  expected: 按确认编码的字节范围与 CBO 处理结果与独立语义一致；当前编码未知，不编造 expected。
  oracle: 缺少 MemCommon.scala 独立来源（FWD-ENCODING-OPEN，basis=open）；当前 inferred 编码不能作为独立 oracle。
  completion: 取得 MemCommon.scala 并确认编码后补齐独立语义与定向比较再关闭；当前 deferred/open，不计 PASS。
  status: deferred
  reason: MemorySize 4~7 与 CboType zero 编码来自未提供的 MemCommon.scala（FWD-ENCODING-OPEN）；需用户提供权威编码来源后补齐。
- id: S-SCOPE-OPEN
  requirement: FWD-SCOPE-OPEN
  stimulus: 非 DUT 硬件事务：评审交付门槛、基线身份（当前 SV sha 4dc7ad7b... 与旧文档 11476 行差异）与上层承接范围。
  expected: 按用户指令采用报告交付并如实披露局限；不把上层架构后果或未确认基线当作本层通过。
  oracle: 用户指令与 guide_doc 退出约定；无独立硬件 oracle。
  completion: 由用户确认交付门槛、基线与上层承接后才关闭；当前在最终报告披露局限。
  status: out-of-domain
  reason: 交付门槛、基线对齐与跨页/别名架构后果属用户与上层承接范围，不由 ForwardModule 本层硬件行为验证；本层按报告交付披露局限。
```
