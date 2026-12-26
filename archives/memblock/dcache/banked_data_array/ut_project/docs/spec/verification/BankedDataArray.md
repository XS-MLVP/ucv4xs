
# BankedDataArray 验证规格

## 范围、来源与依据状态

本文件在 derive 模式下从 ut_project/docs/spec/design/BankedDataArray.md 的 9 个行为族、19 条要求、19 个检查点细化验证场景与类别×结果域矩阵。当前没有登记为独立来源的已确认设计合同，所有要求依据仅为 inferred 或 open；本文件不写 confirmed，不把 RTL 推断、端口形状或历史报告当作独立 oracle。

结构化矩阵的 status 仅取 planned/gap/na/out-of-domain；planned 表示计划，不代表已执行或 PASS。本文件不填写 pass/fail；真实执行结果由 results 中的签名运行与报告给出。场景 status 取 active/deferred/out-of-domain；deferred 与 out-of-domain 均写明关闭条件、承接与影响。

## 行为族 × 响应结果域矩阵

下表按行为族（类别）与适用响应结果域列出场景归属；同一场景跨域引用不改变其唯一 requirement 绑定。

| 行为族 | 正常完成 | 冲突/慢路径 | ECC/错误 | 复位/初始化 | 未确认/范围外 |
|---|---|---|---|---|---|
| G-STORAGE 写入与存储 | planned: S-WRITE-INDEP-ISOLATION, S-WRITE-INDEP-MATRIX, S-WRITE-GATE-COMBINED, S-WRITE-TIMING-SAMECYCLE, S-WRITE-TIMING-COMMIT | planned: S-CONFLICT-WR-READ, S-CONFLICT-WR-LINE（冲突域归 G-CONFLICT） | na: 写路径无合法错误注入；clean 写往返见 G-ECC | na: 复位语义见 G-INIT | gap: S-WRITE-GATE-UNALIGNED；out-of-domain: S-WRITE-BACKPRESSURE |
| G-READ 读端口与返回窗口 | planned: S-READ-WINDOW-BASE, S-READ-WINDOW-PARALLEL, S-READ-WAY-EACH | planned: S-CONFLICT-RR-DETECT, S-CONFLICT-RR-NOCONFLICT, S-CONFLICT-LINE-DETECT, S-CONFLICT-LINE-NOCONFLICT | planned: S-ECC-LOAD-FLAGS-CLEAN, S-ECC-LOAD-FLAGS-SLOW | na: 复位后初值见 G-INIT | gap: S-READ-ADDRDUP-HALF, S-READ-ADDRDUP-HASH, S-READ-HOLD-UNSELECTED, S-READ-HOLD-OVERLAP |
| G-LINE 整线读 | planned: S-LINE-DATA-WAY, S-LINE-DATA-RMASK, S-LINE-CTRL-TYPICAL | planned: S-CONFLICT-LINE-DETECT, S-CONFLICT-LINE-NOCONFLICT | planned: S-ECC-LINE-CLEAN；gap: S-ECC-LINE-CORRUPT | na: 复位见 G-INIT | gap: S-LINE-DATA-RMASK-ZERO, S-LINE-CTRL-ATYPICAL |
| G-CONFLICT 冲突与慢路径 | planned: S-CONFLICT-RR-NOCONFLICT | planned: S-CONFLICT-RR-DETECT, S-CONFLICT-LINE-DETECT, S-CONFLICT-LINE-NOCONFLICT, S-CONFLICT-WR-READ, S-CONFLICT-WR-LINE；gap: S-CONFLICT-RR-TIE, S-CONFLICT-LINE-EFFECT | planned: S-ECC-LOAD-FLAGS-SLOW（slow 抑制） | na | gap: S-CONFLICT-RR-TIE, S-CONFLICT-LINE-EFFECT |
| G-ECC data ECC | planned: S-ECC-ROUNDTRIP-PATTERN, S-ECC-ROUNDTRIP-ALL-ROWS, S-ECC-LOAD-FLAGS-CLEAN, S-ECC-LINE-CLEAN | planned: S-ECC-LOAD-FLAGS-SLOW | gap: S-ECC-LOAD-FLAGS-CORRUPT, S-ECC-LINE-CORRUPT, S-ECC-ROUNDTRIP-PATTERN 错误行纠错语义 | na | gap: S-PSEUDO-INJECT |
| G-INIT 复位与未初始化存储 | planned: S-INIT-PRIMED-NONPRIMED（已写行） | na | na: 未写行随机值与 ECC 无对应，仅记录 | planned: S-INIT-PRIMED-NONPRIMED（复位后基线）；gap: S-INIT-INFLIGHT-RESET | gap: S-INIT-INFLIGHT-RESET |
| G-PSEUDO 伪错误注入 | gap: S-PSEUDO-INJECT | na | gap: S-PSEUDO-INJECT | na | gap: S-PSEUDO-INJECT |
| G-MBIST-DFT 存储宏侧带 | na: 无功能合同 | na | na: 可能注入路径未确认 | na | gap: S-MBIST-DFT-SCOPE |
| G-DELIVERY 交付与退出 | gap: S-DELIVERY-GATE | na | na | na | gap: S-DELIVERY-GATE |

## 独立 oracle 来源与身份粒度映射

所有 oracle 当前均为候选或性质，不冒充 confirmed；来源和适用域如下。

| 标识 | 来源与版本 | 条款/配置 | 适用域 | 不适用/残余 | 状态 |
|---|---|---|---|---|---|
| O-ROW | 独立 256 set x 4 way x 32 bank x 16-bit 行模型；按 design/BankedDataArray.md 的候选公式建模 | 候选 bankBase/way/wmask/dup 门控；DCacheSetDiv=1 | 低地址可确认 set 的写入、读窗口、way、行隔离、clean 往返 | 高地址 hash、任意 addr_dup 差异、共享 bank 保持值、未写行随机值 | inferred |
| O-ECC | 独立 SECDED 模型（16-bit 数据 + 6-bit 校验码字） | 候选 22-bit 码字与 DCacheEccDetect 语义 | clean 行编码写入后读回与 clean 标志为 0 | 错误行注入缺失，correctable/uncorrectable 与 errorMask 位映射未确认 | inferred/open |
| O-TIMING | 独立写时序与接受模型 | 写 valid 拍采样、下一拍使能、下一上升沿提交；读按 valid&&ready 接受 | 提交前后旧/新值、同拍写读 ready 独立、阻塞恢复 | 写提交沿与写无 ready 接口待确认 | inferred |
| O-CONFLICT | 独立冲突规则模型 | bankMask 交集、set 不同、上一拍寄存 wmask 交集、DCacheSetDiv=1 | 读-读、读-线、写-读/写-线冲突标志与 ready | lqIdx_flag XOR/value 与数值最小差异、同 lqIdx 并列、保守写阻塞合同待确认 | inferred/open |
| O-CTRL | 独立控制序列模型 | 候选典型 can_go/can_resp/stall 序列 | 典型捕获与保持 | 非典型组合与无对应 readline 的 can_resp 语义未定义 | open |
| O-INIT | 独立初始化基线；仅对已 prime 行断言 | 复位后先 prime 再读 | 已写行确定值与环境初始化步骤 | 复位取消/保持、未复位寄存器初值与 SRAM 随机内容无合同 | open |

### 身份与粒度映射

- 存储身份：set[7:0] x way[1:0] x bank[4:0] 对应一个 16-bit 行；身份在写入侧由 write_dup_i_bits_addr 的 set、write_dup_i_bits_way_en 单 hot 的 way 与 wmask 的绝对 bit 号（bank）建立，不从读回标签或响应槽位倒推。
- 读返回槽位：端口 p 的 8 个槽位 j=0..7 对应绝对 bank = bankBase + j，bankBase = {addr[5:4], 3'b000}；槽位号不是 bankMask 的相对编号，bankMask 按绝对 bank 31..0 编号。
- 读线槽位：io_readline_resp_{0..31} 的槽位号是绝对 bank 号；way 来自 2-bit 输入 bits_way，不是 way_en 单 hot。
- 数据粒度：每 bank 行 16-bit，整线 32 x 16 = 512 bit（64B）；addr[0] 为 2B 行内字节选择，不参与 bank/set 计算。
- 端口事务：读端口无返回 tag/lqIdx 回传，身份按端口 p 与接受拍唯一绑定；写入由 MainPipe 接口角色驱动，读/整线读由 LoadPipe/MainPipe 接口角色驱动，观察者按真实接受沿采样。

### 代表性错误算法与成对控制

| 错误算法/推断 | 正确预期或反证 | 可区分样本 | 对照性质 |
|---|---|---|---|
| 把 wmask 当全局写使能，忽略 write_dup valid/way_en | 只有同拍 valid、wmask[i]、write_dup_i_valid、way_en 均满足才写 bank i | S-WRITE-GATE-COMBINED | 正负门控成对 |
| 把读窗口起点当 bank(addr) 而非 bankBase = bank(addr) & ~7 | 槽位 j 对应 bankBase+j，超出 8 槽的 bank 不进入本端口窗口 | S-READ-WINDOW-BASE | 窗口内/跨窗口成对 |
| 忽略写提交拍，认为同拍写对读可见 | 写 valid 拍采样，下一拍使能，下一上升沿提交，提交前读旧值 | S-WRITE-TIMING-SAMECYCLE, S-WRITE-TIMING-COMMIT | 旧值/新值成对 |
| 把读回 raw_data 当已纠错数据 | raw_data 为未纠正原始 16-bit；clean 行二者同值，错误行需注入才能区分 | S-ECC-ROUNDTRIP-PATTERN 错误行结果域 gap | 当前不可区分，保留 gap |
| 用数值最小 lqIdx 规则替代 RTL flag XOR/value 比较 | 两种算法在并列/flag 不同样本上给出不同胜者 | S-CONFLICT-RR-TIE | 待合同确认后成对 |
| 把 delayed ECC 标志当电平保持或忽略 slow 抑制 | 候选为读接受后第 2 拍单拍脉冲且 slow 抑制；clean 行恒 0 不能区分 | S-ECC-LOAD-FLAGS-CLEAN, S-ECC-LOAD-FLAGS-SLOW, S-ECC-LOAD-FLAGS-CORRUPT | 错误行路径 gap |

## 未分类输入与未决项

以下输入/字段/历史尚未被当前场景完全分类，不放入含义不明的“其他”：
- 地址侧：addr[47:12] 高地址 hash 切片与 addr_dup 生产者合法域（S-READ-ADDRDUP-*，open）；addr[0] 字节选择由 S-READ-WINDOW-BASE 验证不参与 bank/set。
- 写侧：write_dup valid 与主写 valid 错拍（S-WRITE-GATE-UNALIGNED，deferred）；无写 ready 的写反压（S-WRITE-BACKPRESSURE，out-of-domain）。
- 读侧：多 hot way_en 仅作为端口压力，不进入正常功能范围（不建 active 场景，源码断言在生成 RTL 未保留）；跨端口共享 bank 重叠（S-READ-HOLD-OVERLAP，deferred）。
- 控制侧：rmask=0（S-LINE-DATA-RMASK-ZERO，deferred）；非典型 can_go/can_resp/stall（S-LINE-CTRL-ATYPICAL，deferred）。
- 冲突侧：同 lqIdx 并列与 LqPtr 顺序（S-CONFLICT-RR-TIE，deferred）；readline 读使能副作用（S-CONFLICT-LINE-EFFECT，deferred）。
- 错误注入与复位：伪错误注入端口缺失（S-PSEUDO-INJECT，deferred）；错误行 ECC 注入（S-ECC-LOAD-FLAGS-CORRUPT、S-ECC-LINE-CORRUPT、S-ECC-ROUNDTRIP-PATTERN 错误行，deferred）；在途复位（S-INIT-INFLIGHT-RESET，deferred）。
- 侧带与交付：MBIST/DFT 侧带（S-MBIST-DFT-SCOPE，deferred）；交付门禁类型（S-DELIVERY-GATE，deferred）。

## 实现位置、检查与一致性自检约定

- 环境、事务 API、模型、独立比较器与覆盖组在后续阶段登记到 ut_project 的 env、transactions、model、checker、coverage、tests；本阶段不预建实现文件。
- 每个 active 场景实现时使用 @pytest.mark.scenario 关联 ID；场景标签只声明关联，真实采样、独立比较与完成义务由环境和用例执行。
- 一致性自检（覆盖率/测试实现时同步）：检查 9 个行为族 × 适用结果域无漏行；每个 requirement 至少有一个场景或显式处置；behavior_matrix 的 scenario 均存在于 scenarios；非 planned 项有 reason；active/deferred/out-of-domain 与正文矩阵一致；场景 ID 与 checkpoint 引用一致。自检仅证明账目一致，不证明 oracle 或行为全集正确。
- 观察边界：只使用实际导出端口；不读内部寄存器或 SRAM 宏内部信号作为期望来源；写侧无 ready，不声称验证写反压；错误行与未写行的随机值不作为缺陷或期望 0。
- 功能覆盖采样复核（refine_tests）：`write_gate_cross` 形式化为 wmask 类（none/all/single/contiguous/noncontiguous）× dup valid 类（none/single/multi）× 探针/目标 bank 的 per-bank dup_valid 位是否置位；`dup=none × selected` 的 5 个交叉单元逻辑上不可能成立（无任何 dup 位可选目标 bank），不实例化，保留其余 25 个可达单元并在 `test_api_write_gate_mask_cross` 中用合法写后读回逐组比较；`wmask=none` 拍使用 bank 0 作为显式未写探针。`write_timing` 从真实观察关系采样（samecycle_old / next_cycle_blocked / post_commit_new / unblocked_read），`wr_read_pattern` 的 set_way_diff_block 与 recovery_allow、`wr_line_pattern` 的 recovery_allow 从实际阻塞与恢复拍采样，`ecc_line_phase` 的 hold 在 can_resp=1 且 can_go=0 取保持寄存器的拍采样。S-READ-WINDOW-BASE 增补多位窗口外 bankMask 样本，S-LINE-DATA-RMASK 增补相邻部分 rmask 样本。

## 基础事务 API 与最小合法事务

本节记录后续基础 API 测试使用的事务入口、合法域边界、最小合法事务和独立判据；它与 `ut_project/env/__init__.py`、`ut_project/transactions.py`、`ut_project/model.py`、`ut_project/checker.py` 的实际实现一一对应。接口不改变上述行为和场景状态：当前仍无已执行场景，也不因接口实现宣称任何 PASS。

### 请求发射、接受、响应观察与结束

| 阶段 | 入口 | 合同 |
|---|---|---|
| 发射/接受（写） | `env.write(WriteRequest, wait_commit=...)` | 顶层无写 ready：valid 拍发射即接受；`wait_commit=True` 推进下一上升沿提交，`wait_commit=False` 把提交义务留给后续事务或 `finish`；返回 `WriteOutcome`。 |
| 发射/接受（读） | `env.read`、`env.read_batch`、`env.read_cycle` | 保持 valid 直到 `valid&&ready` 被接受；`read_cycle` 是单拍 attempt，返回逐端口观测 ready 且不重试；`read`/`read_batch` 返回 `ReadOutcome` 标记真实接受端口。 |
| 响应观察 | checker 快照比较；`env.read_response(port)`、`env.readline_response()` | 同一 SamplingMonitor 消费者从不可变快照取响应并比较；API 返回最近一次冻结快照，测试不直接读引脚、不另抢 Monitor 响应流。 |
| 事务结束 | `env.finish(observe_cycles=...)` | 有界尾部观察后调用 `assert_settled()` 检查未结清读响应/写提交/readline 捕获；不自动补响应、不自动复位、不自动清债。 |

### 最小合法事务

- 写：复位释放并应用低地址（`addr[47:12]=0`，`set=addr[11:6]`，`addr[0]` 字节位）后，`WriteRequest.single_bank(bank, addr, way, data)`：`wmask` 与 `dup_valid` 均只置目标 bank，`write_dup.way_en` 单 hot 选目标 way，`write_dup.addr` 与 `wmask` 目标 bank 同一 set；`valid` 必须显式给出。
- 读：`ReadRequest(port, addr, addr_dup, way_en, bank_mask, lqidx_flag, lqidx_value)`：端口 0..2、`addr_dup==addr`（低地址可确认范围）、`way_en` 单 hot、`bank_mask` 32-bit 绝对 bank 编号；所有字段必填，缺字段/未知键在构造器报错。
- 整线读：`ReadlineRequest(addr, rmask, way)`：`way` 为 2-bit 索引（不是单 hot），`rmask` 为绝对 bank 位图；`ReadlineControl(can_go, stall, can_resp)` 每拍显式给出。
- 初始化/前态：每个用例由 `native_dut` 夹具复位；主动复位路径用 `env.reset()`；目标行须先经合法写路径 prime，未写行无确定期望只记录（S-INIT-PRIMED-NONPRIMED）。
- 所有权/状态：`Bundle` 绑定检查 563 端口的方向/位宽/重复 claim；`SignalDriver` 唯一 claim 同一 XData 叶；`env` 在未 start 时拒绝事务，请求类型、端口归属、长度、`max_cycles`、bool 标志在驱动前显式校验；事务构造器拒绝越界、多 hot `way_en`、错长度元组和错误类型，不静默补零或截断。

### 独立判据与完成义务

- 最小合法读写事务的 expected 来自独立行模型 O-ROW、写时序 O-TIMING 和冲突规则 O-CONFLICT（basis=inferred），从真实输入历史计算；不读取 DUT 输出构造 expected，也不从 actual 反向修改模型。即使模型/模型自检阶段保持可选或关闭，独立 expected 仍必须存在；固定答案或性质可承担单点判据。
- 检查由 `checker.py` 在同一快照消费路径完成：读接受拍 T 的 `valid&&ready` 与下一拍 8 槽比较；写 valid 拍 T 采样、T+1 提交；`T` 后延迟 ECC 在 T+2 比较；readline 在 `can_resp` 沿捕获比较；首个不匹配立即抛 `CheckerMismatch`。
- 完成义务：已接受写与已比较读身份对账；`finish` 确认无未观察响应/提交/捕获；不把目录完整、bins 命中或退出码 0 当作设计正确。
- 本阶段不运行尚未实现的全部功能模板；未确认的 producer/终态合同（write_dup 与主写错拍、addr_dup 高地址 set hash、共享 bank 保持、readline 非典型控制、复位在途取消、错误注入/伪错误端口、MBIST/DFT、交付门禁）继续保留 deferred/gap/open 状态，未因接口实现升级为 confirmed。

## 场景实现范围与抽样残余

- S-WRITE-INDEP-MATRIX 以低地址 set 0 覆盖全部 32 bank x 4 way = 128 个行身份，并以 set 1 的一个对照行核对跨 set 不串扰；其余 set 与高地址 hash 不在本场景确定期望内。
- S-ECC-ROUNDTRIP-ALL-ROWS 抽样可确认低地址 set 0 与 set 21：每个 set 写入并读回全部 128 个 (bank, way) 行身份（2 x 128 行），经 3 个 load 读端口窗口与 readline 全 32 bank 两条路径逐行比较；未覆盖其余 254 个 set 及高地址 hash 的 set 映射，保留为抽样残余，不因本用例通过而视为已证明。
- S-WRITE-TIMING-SAMECYCLE、S-CONFLICT-RR-DETECT、S-CONFLICT-RR-NOCONFLICT、S-CONFLICT-LINE-DETECT、S-CONFLICT-LINE-NOCONFLICT、S-ECC-LOAD-FLAGS-SLOW 使用低地址可确认 set；读-读/读-线冲突的 lqIdx 样本限定为同 flag、不同 value，使数值最小与 RTL flag XOR/value 候选规则给出同一胜者；S-CONFLICT-RR-TIE 的并列/flag 不同顺序仍保持 deferred/open。
- 冲突败者/受影响读端口的响应数据不作为合法数据比较（checker 在预期 slow 有效拍跳过该端口数据比较并记录跳过计数），其读使能抑制由可观察响应与 slow 标志共同确认。

## 退出与残余

结构化 status 保持计划/处置含义（planned 不等于 PASS）；active 场景已在本轮实现并按批执行定向用例，实际结果以 results 中当前签名运行与报告为准，全量验收与残余处置由后续阶段复核。deferred/gap 场景保持未证明并带关闭条件；独立判据不足（hash/addr_dup、共享 bank 保持、LqPtr、非典型控制、错误注入、复位合同、MBIST/DFT、交付门禁）在取得 owner/用户确认前不得外推为通过。FAIL 保留归因，覆盖与残余如实披露。


```yaml
kind: verification
dut: BankedDataArray
behavior_matrix:
  - scenario: S-WRITE-INDEP-ISOLATION
    outcome: "正常完成-单行写入后读回与其余行保持"
    status: planned
  - scenario: S-WRITE-INDEP-MATRIX
    outcome: "正常完成-32x4 行独立身份写入后读回"
    status: planned
  - scenario: S-WRITE-GATE-COMBINED
    outcome: "正常完成-门控选中行更新"
    status: planned
  - scenario: S-WRITE-GATE-COMBINED
    outcome: "抑制-未门控 bank/way 保持原值"
    status: planned
  - scenario: S-WRITE-GATE-UNALIGNED
    outcome: "未确认-错拍 write_dup valid"
    status: gap
    reason: "write_dup valid 与主写 valid 对齐前提未确认，错拍激励可能为非法探针；待 owner 确认后决定合法场景或 out-of-domain 端口压力"
  - scenario: S-WRITE-TIMING-SAMECYCLE
    outcome: "正常完成-同拍写读旧值与 ready 独立"
    status: planned
  - scenario: S-WRITE-TIMING-COMMIT
    outcome: "正常完成-提交前后新旧值切换与阻塞恢复"
    status: planned
  - scenario: S-WRITE-BACKPRESSURE
    outcome: "协议-写反压"
    status: out-of-domain
    reason: "签名顶层无 io_write_ready 与 write_dup_*_ready 端口，本层不可观察写反压；由 MainPipe/接口合同承接（OBS-WRITE-READY）"
  - scenario: S-READ-WINDOW-BASE
    outcome: "正常完成-窗口返回与绝对 bankMask"
    status: planned
  - scenario: S-READ-WINDOW-BASE
    outcome: "边界-全 0/窗口外 mask 不进入响应槽位"
    status: planned
  - scenario: S-READ-WINDOW-PARALLEL
    outcome: "正常完成-三端口并行独立窗口"
    status: planned
  - scenario: S-READ-WAY-EACH
    outcome: "正常完成-way 0..3 数据选择"
    status: planned
  - scenario: S-READ-ADDRDUP-HALF
    outcome: "未确认-bank 0..15 与 16..31 地址分工"
    status: gap
    reason: "精确 set hash 与 addr_dup 生产者合法域未提供；任意改变 addr_dup 可能为非法探针，待设计 owner 提供合同"
  - scenario: S-READ-ADDRDUP-HASH
    outcome: "未确认-高地址 set hash"
    status: gap
    reason: "hashBitPairs 定义不在工作区，仅有 RTL 推断，无独立 oracle"
  - scenario: S-READ-HOLD-UNSELECTED
    outcome: "未确认-未选 bank 共享保持值"
    status: gap
    reason: "共享 bank 保持语义未由独立合同定义；当前只记录实际值，不以 RTL 值作确定期望"
  - scenario: S-READ-HOLD-OVERLAP
    outcome: "未确认-跨端口重叠共享 bank 更新"
    status: gap
    reason: "跨端口共享 bank 更新与未置位槽位观察责任未确认"
  - scenario: S-LINE-DATA-WAY
    outcome: "正常完成-整线读 2-bit way 0..3"
    status: planned
  - scenario: S-LINE-DATA-RMASK
    outcome: "正常完成-rmask 全选/单/部分选中 bank"
    status: planned
  - scenario: S-LINE-DATA-RMASK-ZERO
    outcome: "未确认-rmask 全 0 行为"
    status: gap
    reason: "独立资料未定义 rmask=0 的输出与读使能含义，待设计 owner 确认"
  - scenario: S-LINE-CTRL-TYPICAL
    outcome: "正常完成-can_resp 捕获与 stall 保持典型序列"
    status: planned
  - scenario: S-LINE-CTRL-ATYPICAL
    outcome: "未确认-非典型控制组合"
    status: gap
    reason: "can_go=0&stall=0 与无对应 readline 的 can_resp=1 语义未由独立合同定义（OBS-READLINE-CTRL）"
  - scenario: S-CONFLICT-RR-DETECT
    outcome: "冲突-败者 slow 与读使能抑制"
    status: planned
  - scenario: S-CONFLICT-RR-DETECT
    outcome: "正常完成-胜者数据与 ready 不受 rr 冲突影响"
    status: planned
  - scenario: S-CONFLICT-RR-NOCONFLICT
    outcome: "无冲突-无交集/同 set/单端口"
    status: planned
  - scenario: S-CONFLICT-RR-TIE
    outcome: "未确认-lqIdx 并列与 LqPtr 顺序"
    status: gap
    reason: "RTL lqIdx_flag XOR/value 比较与文档数值最小不等价，同 lqIdx 并列与 LqPtr 定义未确认（OBS-LQIDX）"
  - scenario: S-CONFLICT-LINE-DETECT
    outcome: "冲突-读端口 slow"
    status: planned
  - scenario: S-CONFLICT-LINE-NOCONFLICT
    outcome: "无冲突-无交集/同 set"
    status: planned
  - scenario: S-CONFLICT-LINE-EFFECT
    outcome: "未确认-readline 读使能副作用与冲突比较范围"
    status: gap
    reason: "readline 读使能不被 ready 门控的副作用及是否比较 way/addr_dup 未确认"
  - scenario: S-CONFLICT-WR-READ
    outcome: "冲突-写后读 ready 阻塞"
    status: planned
  - scenario: S-CONFLICT-WR-READ
    outcome: "无冲突-无交集放行与恢复"
    status: planned
  - scenario: S-CONFLICT-WR-LINE
    outcome: "冲突-写后 readline ready 阻塞"
    status: planned
  - scenario: S-CONFLICT-WR-LINE
    outcome: "无冲突-无交集 readline 放行"
    status: planned
  - scenario: S-ECC-ROUNDTRIP-PATTERN
    outcome: "正常完成-模式往返逐位一致"
    status: planned
  - scenario: S-ECC-ROUNDTRIP-PATTERN
    outcome: "错误行-raw_data 是否纠错语义"
    status: gap
    reason: "无合法错误注入路径，clean 行无法区分 raw 与 corrected 语义；待 SECDED 合同与注入路径确认（OBS-RAW-DATA）"
  - scenario: S-ECC-ROUNDTRIP-ALL-ROWS
    outcome: "正常完成-32x4 行写入后读回"
    status: planned
  - scenario: S-ECC-LOAD-FLAGS-CLEAN
    outcome: "正常完成-clean 行 delayed 标志为 0"
    status: planned
  - scenario: S-ECC-LOAD-FLAGS-SLOW
    outcome: "冲突-slow 抑制 delayed 标志"
    status: planned
  - scenario: S-ECC-LOAD-FLAGS-CORRUPT
    outcome: "错误行-correctable/uncorrectable 脉冲"
    status: gap
    reason: "错误注入路径 open，无法构造合法 corrupt 行；clean 行通过不能外推错误行标志（OBS-LOAD-ECC）"
  - scenario: S-ECC-LINE-CLEAN
    outcome: "正常完成-clean 行 readline ECC 全 0"
    status: planned
  - scenario: S-ECC-LINE-CORRUPT
    outcome: "错误行-readline errorMask/correctable/uncorrectable"
    status: gap
    reason: "错误注入路径 open，无法构造合法 corrupt 行（OBS-READLINE-ECC/OBS-PSEUDO）"
  - scenario: S-PSEUDO-INJECT
    outcome: "未确认-伪错误 XOR 注入"
    status: gap
    reason: "生成顶层无 io_pseudo_error_0_mask/valid 与 read_error_delayed_* 端口，需求与 RTL 冲突待用户/设计 owner 确认（OBS-PSEUDO）"
  - scenario: S-INIT-PRIMED-NONPRIMED
    outcome: "初始化-已写行确定读回"
    status: planned
  - scenario: S-INIT-PRIMED-NONPRIMED
    outcome: "初始化-未写行随机输出"
    status: na
    reason: "未写行随机值与 ECC 无对应关系，无确定期望，仅记录且不作为缺陷或期望 0"
  - scenario: S-INIT-INFLIGHT-RESET
    outcome: "复位-在途请求取消/保持"
    status: gap
    reason: "独立复位合同缺失，仅把复位作为环境初始化；在途取消/保持与未复位寄存器初值未确认（OBS-RESET）"
  - scenario: S-MBIST-DFT-SCOPE
    outcome: "未确认-MBIST/DFT 侧带"
    status: gap
    reason: "MBIST/DFT 与存储宏侧带功能合同缺失，范围未确认（OBS-MBIST）"
  - scenario: S-DELIVERY-GATE
    outcome: "未确认-交付门禁类型"
    status: gap
    reason: "交付门禁类型尚未由用户确认（BDA-DELIVERY），当前不得宣称硬件通过"
scenarios:
  - id: S-WRITE-INDEP-ISOLATION
    requirement: BDA-WRITE-INDEP
    stimulus: "合法前提：复位释放且目标行先经编码写路径 prime 为基线模式。前态：32 bank x 4 way 均有基线值，再选单个 (set,way) 写入可区分的 16-bit 新值。生产者（MainPipe 接口角色）在上升沿驱动 io_write_valid=1、io_write_bits_wmask 仅对应 bank 位为 1、io_write_bits_data_i 为新值、对应 io_write_dup_i_valid=1、io_write_dup_i_bits_way_en 单 hot 选目标 way、io_write_dup_i_bits_addr 选目标 set。"
    expected: "写提交后，接收端（LoadPipe 接口角色）在 io_read_p_valid&&io_read_p_ready 上升沿接受读，下一拍观察 io_read_resp_p_{0..7}_raw_data 中目标 bank 的 bankBase+j 槽位等于新值；其余 bank/way 保持基线值；不读取内部寄存器。"
    oracle: "独立 256 set x 4 way x 32 bank x 16-bit 行模型 O-ROW（候选公式，basis=inferred），按写入历史更新单个 (set,way,bank) 单元。"
    completion: "目标 (bank,way) 与至少一个未写对照行各完成一次真实读比较；已接受写与已比较读身份对账；有限观察窗口内无额外响应。"
    status: active
  - id: S-WRITE-INDEP-MATRIX
    requirement: BDA-WRITE-INDEP
    stimulus: "合法前提：复位释放。生产者对 32 bank x 4 way 的 128 个行身份依次写入互不相同的 16-bit 模式（单 bank 写入与跨 bank 同拍写入混合；write_dup valid 与主写 valid 同拍；way_en 单 hot；set 取可确认低地址范围），并为每行记录独立身份。"
    expected: "接收端经各 way 与窗口读回全部已写行身份，逐行与写入值逐位一致且无行间串扰；未覆盖的 set 行保持各自独立值。"
    oracle: "独立行模型 O-ROW 与身份映射（set,way,bank 由写入侧建立），basis=inferred。"
    completion: "32x4 行身份均至少一次真实读回或显式记录未覆盖身份；已接受写与已读回身份对账；无额外响应。"
    status: active
  - id: S-WRITE-GATE-COMBINED
    requirement: BDA-WRITE-GATE
    stimulus: "合法前提：目标行已 prime 为基线值。生产者构造写门控交叉：io_write_valid=1 与 =0 两种拍；io_write_bits_wmask 取全 0、全 1、单 bank、连续与非连续部分 bank；io_write_dup_i_valid 取全 0、单 bank、多 bank；io_write_dup_i_bits_way_en 取选中与未选中目标 way（单 hot）；写数据来自对应 io_write_bits_data_i；write_dup addr 与 wmask 选中 bank 对齐到同一 set。"
    expected: "仅当 io_write_valid=1 且 wmask[i]=1 且 write_dup_i_valid=1 且 way_en 选中目标 way 时，(set,way,bank=i) 更新为 io_write_bits_data_i；wmask=0、dup valid=0 或 way 未选中的 bank/way 保持原值；提交后经读端口或整线读观察。"
    oracle: "独立行模型 O-ROW 按 wmask[i] & write_dup_i_valid & io_write_valid & way_en 门控计算，basis=inferred；write_dup 地址来源与 way_en 合法域待 owner 确认。"
    completion: "wmask/dup valid/way 选择的每个门控组合至少一次真实写后读比较；未门控行无意外变化；顶层无写 ready，不观察写反压。"
    status: active
  - id: S-WRITE-GATE-UNALIGNED
    requirement: BDA-WRITE-GATE
    stimulus: "候选非法/未确认探针：io_write_valid=0 拍驱动 write_dup_i_valid=1，或 write_dup valid 与主写 valid 错拍，随后再发对齐写并读回。"
    expected: "按 RTL 候选错拍 write_dup 只更新 way/addr 寄存器而不产生写；独立合同未确认该激励合法，不作为正常功能反例。"
    oracle: "无独立合同，仅 RTL 观察（characterization）。"
    completion: "关闭条件：owner 确认 write_dup valid 与主写 valid 对齐是否为合法域前提后，决定纳入合法场景或 out-of-domain 端口压力。"
    status: deferred
    reason: "write_dup valid 与主写 valid 对齐前提未确认；错拍激励可能为非法探针，不能作为正常功能反例。"
  - id: S-WRITE-TIMING-SAMECYCLE
    requirement: BDA-WRITE-TIMING
    stimulus: "合法前提：目标行已 prime 为旧值；前态无上一拍寄存写。生产者在同一上升沿前驱动 io_write_valid=1 与 io_read_p_valid=1，bankMask 含目标 bank，way_en 单 hot。"
    expected: "同拍读 ready 不依赖同拍 io_write_valid（应按无上一拍写返回 ready=1 并接受）；被接受读下一拍观察到旧值；同拍写在该沿采样、下一拍写使能有效、下一上升沿提交。"
    oracle: "独立写时序模型 O-TIMING 与行模型 O-ROW，basis=inferred。"
    completion: "同拍写读的 ready、旧值读回与随后提交后新值各至少一次真实观察；已接受请求身份对账。"
    status: active
  - id: S-WRITE-TIMING-COMMIT
    requirement: BDA-WRITE-TIMING
    stimulus: "合法前提：目标行已 prime 为旧值。生产者先发读取得旧值，再驱动写 valid 拍，随后一拍（寄存写有效期）发含目标 bank 的读，最后于提交且阻塞解除后重发读取得新值。"
    expected: "写前及同拍读旧值；提交前（写 valid 下一拍）bankMask 与上一拍寄存 wmask 有交集的读 ready=0；提交且阻塞条件消失后读 ready=1 并返回新值；写 valid 拍后读 mask 无交集时 ready 不受阻。"
    oracle: "独立时序模型 O-TIMING 与冲突模型 O-CONFLICT，basis=inferred；写提交沿与写无 ready 接口待 owner 确认。"
    completion: "旧值读、阻塞读（ready=0 未接受）与提交后新值读成对出现；阻塞解除后读完成；有限窗口内无未结清读。"
    status: active
  - id: S-WRITE-BACKPRESSURE
    requirement: BDA-WRITE-TIMING
    stimulus: "无合法输入端口可构造：签名顶层无 io_write_ready 与 io_write_dup_*_ready，生产端无法被 DUT 反压。"
    expected: "不适用；本层只按 valid 采样建模，写反压协议不是本层可观察行为。"
    oracle: "无独立观察端口；设计规格 OBS-WRITE-READY 记录接口裁剪。"
    completion: "关闭条件：设计 owner 或 MainPipe 接口合同确认写路径无背压设计后，作为已确认接口前提引用，不构造激励。"
    status: out-of-domain
    reason: "生成顶层无写 ready 端口，无法在本层观察写反压；由 MainPipe/接口合同承接（OBS-WRITE-READY）。"
  - id: S-READ-WINDOW-BASE
    requirement: BDA-READ-WINDOW
    stimulus: "合法前提：目标行已 prime、way_en 单 hot、低地址 set 可确认。生产者（LoadPipe 接口角色）对读端口 p=0/1/2 各发合法读：addr[5:4] 取 0/1/2/3 使 bankBase 覆盖 0/8/16/24；bankMask 取全 0、单 bank、窗口内多位、跨窗口多位、仅窗口外 bit；addr[0] 取 0/1 验证不参与 bank/set。"
    expected: "读在 valid&&ready 上升沿被接受，下一拍 io_read_resp_p_{0..7}_raw_data 槽位 j 对应绝对 bank=bankBase+j 的所选 way 数据，仅 bankMask 置位 bank 被使能；槽位窗口外的 bit 不影响 8 个响应槽位；无冲突下 ready=1。"
    oracle: "独立行模型 O-ROW 按 bankBase={addr[5:4],3'b000} 与 bankMask 绝对索引计算，basis=inferred；高地址 set hash 不适用。"
    completion: "3 个端口 x bankBase 0/8/16/24 与全 0/单/窗口内/跨窗口/窗口外 mask 均至少一次真实接受与比较；已接受请求结清；无额外响应。"
    status: active
  - id: S-READ-WINDOW-PARALLEL
    requirement: BDA-READ-WINDOW
    stimulus: "合法前提：目标行已 prime。生产者同拍对 3 个读端口发请求，bankMask 互不相交或窗口不同，way_en 单 hot 且 way 可不同；也发非重叠窗口交错请求。"
    expected: "3 个端口分别按各自 bankBase/way_en/bankMask 返回独立数据，互不覆盖对方窗口槽位；未选 bank 的共享 bank 影响见 S-READ-HOLD-OVERLAP；无冲突下各端口 ready=1。"
    oracle: "独立行模型 O-ROW 按端口独立窗口计算，basis=inferred；跨端口共享 bank 场景单列。"
    completion: "3 端口并行接受与比较；各端口身份与窗口槽位对账；有限窗口内无额外响应。"
    status: active
  - id: S-READ-WAY-EACH
    requirement: BDA-READ-WAY
    stimulus: "合法前提：同 set 的 4 个 way 预写互不相同的 16-bit 数据。生产者对端口 p=0/1/2 分别以 way_en=4'b0001/0010/0100/1000（单 hot）发合法读，addr 指向该 set。"
    expected: "每次读返回 way_en 对应 way 的 bank 行数据；4 个 way 返回值互不相同且逐位匹配独立模型；无 way 索引输出端口。"
    oracle: "独立行模型 O-ROW 按 way_en one-hot 到 way 索引映射计算，basis=inferred；way_en 单 hot 合同待确认。"
    completion: "3 端口 x 4 way 各至少一次真实接受与比较；way 数据区分性核对；多 hot 输入不进入通过范围。"
    status: active
  - id: S-READ-ADDRDUP-HALF
    requirement: BDA-READ-ADDRDUP
    stimulus: "待确认后：构造 addr 与 addr_dup 指向不同 set 的合法读，使目标 bank 分别位于 0..15（set 取 addr_dup）与 16..31（set 取 addr），并成对比较。"
    expected: "bank 0..15 的 set 由 addr_dup 决定、bank 16..31 由 addr 决定；需独立 set 定义才能给出确定期望，当前仅 RTL 推断。"
    oracle: "缺少独立地址函数与 addr_dup 生产者合法域，当前无独立 oracle。"
    completion: "关闭条件：设计 owner 提供 hashBitPairs 定义与 addr_dup 合法域后，补齐成对读写地址样本并逐 bank 比较。"
    status: deferred
    reason: "精确 set hash 与 addr_dup 生产者合法域未提供；任意改变 addr_dup 可能制造非法探针。"
  - id: S-READ-ADDRDUP-HASH
    requirement: BDA-READ-ADDRDUP
    stimulus: "待确认后：使用 addr[47:12] 非零且两两 XOR 切片不同的高地址，成对验证 set 映射与 bank 选择。"
    expected: "按独立 hash 定义计算 8-bit set；当前无法从独立资料确认。"
    oracle: "无独立 oracle（hashBitPairs 不在工作区）。"
    completion: "关闭条件：取得独立地址函数规范后，对高地址 hash 与低地址 set 做区分性样本比较。"
    status: deferred
    reason: "hashBitPairs 定义不在工作区，仅有 RTL 推断，不能标 confirmed。"
  - id: S-READ-HOLD-UNSELECTED
    requirement: BDA-READ-HOLD
    stimulus: "合法前提：共享 bank 已 prime。生产者对端口 p 发 bankMask 仅置部分位的读，记录未置位 bank 的响应槽位以及同拍无其他端口/readline 更新时的值。"
    expected: "未置位 bank 不触发该端口读使能；候选语义为共享 bank 输出上一次读出值，但独立语义未确认，不设确定期望。"
    oracle: "无独立共享 bank 保持合同；仅记录实际值（characterization）。"
    completion: "关闭条件：owner 确认未置位 bank 的共享保持语义与观察责任后定义比较规则并执行。"
    status: deferred
    reason: "共享 bank 保持语义未由独立合同定义；当前只记录实际值，不以 RTL 值作确定期望。"
  - id: S-READ-HOLD-OVERLAP
    requirement: BDA-READ-HOLD
    stimulus: "合法前提：多端口窗口重叠。生产者同拍让端口 q 读共享 bank（不同 set 或同 set 无冲突）而端口 p 的 bankMask 未置该 bank，记录 p 的该槽位与 q 的读更新。"
    expected: "p 的未置位 bank 值可能被同拍共享 bank 更新影响；跨端口观察责任未确认，不设确定期望。"
    oracle: "无独立共享 bank 合同。"
    completion: "关闭条件：owner 确认跨端口重叠窗口观察责任后，按确认语义比较。"
    status: deferred
    reason: "跨端口共享 bank 更新与未置位槽位观察责任未确认。"
  - id: S-LINE-DATA-WAY
    requirement: BDA-LINE-DATA
    stimulus: "合法前提：同 set 的 4 个 way 预写 32 bank 互不相同数据。生产者（MainPipe 接口角色）驱动 io_readline_valid=1、io_readline_bits_rmask=32'hFFFFFFFF、io_readline_bits_way=2'b00/01/10/11、io_readline_bits_addr 指向该 set，按典型控制序列（接受拍后 can_go=1 且 can_resp=1 捕获）。"
    expected: "readline 在 io_readline_valid&&io_readline_ready 上升沿被接受（ready=~wrl_bank_conflict），随后 can_resp 沿 io_readline_resp_{0..31}_raw_data 等于所选 2-bit way 的 32 bank 行数据；way 为 2-bit 索引而非 way_en 单 hot。"
    oracle: "独立行模型 O-ROW 按 2-bit way 选择与 rmask 计算，basis=inferred。"
    completion: "4 个 way 各至少一次真实 readline 接受并在 can_resp 沿逐 bank 比较；响应捕获与保持观察；无额外响应。"
    status: active
  - id: S-LINE-DATA-RMASK
    requirement: BDA-LINE-DATA
    stimulus: "合法前提：32 bank 行已 prime 为可区分数据。生产者发 readline valid，io_readline_bits_rmask 取全选、单 bank、相邻与非相邻部分 bank，io_readline_bits_way 覆盖 0..3，按典型序列捕获；同拍可有无冲突读端口并行使其他 bank 更新。"
    expected: "rmask 置位 bank 的响应槽位返回该 bank/way 行数据；未置位 rmask bank 的响应/保持按共享 bank 语义记录，确定期望仅对选中 bank 断言。"
    oracle: "独立行模型 O-ROW 按 rmask 选中 bank 计算，basis=inferred；未选 bank 保持残余单列。"
    completion: "rmask 全选/单/部分形态各至少一次真实接受与比较；选中 bank 逐块对账；未选 bank 差异记录。"
    status: active
  - id: S-LINE-DATA-RMASK-ZERO
    requirement: BDA-LINE-DATA
    stimulus: "候选边界：io_readline_bits_rmask=32'h0 的合法 readline 请求，按典型序列捕获。"
    expected: "rmask=0 时响应输出含义与是否触发读未由独立合同定义；只记录实际输出。"
    oracle: "无独立 oracle。"
    completion: "关闭条件：owner 确认 rmask=0 语义（保持/更新/无读使能）后定义比较。"
    status: deferred
    reason: "独立资料未定义 rmask=0 的输出与读使能含义。"
  - id: S-LINE-CTRL-TYPICAL
    requirement: BDA-LINE-CTRL
    stimulus: "合法前提：目标行已 prime。生产者按候选典型序列控制：readline 接受拍后一拍 can_go=1 且 can_resp=1 捕获响应与 ECC；随后一拍 can_go=1 且 stall=1 更新保持寄存器；随后 can_go=0 且 can_resp=1 取保持值；can_resp=0 保持输出。"
    expected: "响应与 io_readline_ecc_* 仅在 can_resp=1 时更新；can_go=1 取当前 bank 结果、can_go=0 取保持寄存器值；保持寄存器仅在 stall&can_go=1 时更新；readline_r_way_addr 仅在 ~wrl_bank_conflict & valid 接受拍捕获。"
    oracle: "独立控制序列模型 O-CTRL，basis=inferred；典型序列由 RTL 推断，合法序列合同待 owner 确认。"
    completion: "捕获、保持寄存器更新、can_go=0 取保持值三个行为各至少一次真实观察；控制输入序列与输出沿一一对账。"
    status: active
  - id: S-LINE-CTRL-ATYPICAL
    requirement: BDA-LINE-CTRL
    stimulus: "待确认后：构造非典型组合 can_go=0 且 stall=0、can_resp=1 且 can_go=0 且无对应已接受 readline、以及 stall=1 而 can_resp=0 的序列。"
    expected: "独立资料未定义非典型组合输出含义；当前只记录实际输出，不计为通过。"
    oracle: "无独立 oracle。"
    completion: "关闭条件：设计 owner 提供 can_go/can_resp/stall 完整合法序列合同及无对应 readline 时 can_resp 含义后，定义期望并补例。"
    status: deferred
    reason: "非典型控制组合及无对应 readline 的 can_resp 语义未由独立合同定义（OBS-READLINE-CTRL）。"
  - id: S-CONFLICT-RR-DETECT
    requirement: BDA-CONFLICT-RR
    stimulus: "合法前提：合法读事务，DCacheSetDiv=1，way_en 单 hot。生产者同拍对两或三个读端口发 valid=1，bankMask 有交集且 set(addr) 不同，lqIdx_flag/value 取非并列且在两候选比较下胜者一致的样本（比较顺序本身见 S-CONFLICT-RR-TIE）。"
    expected: "冲突成立：败者下一拍 io_rr_bank_conflict_slow_p=1 且 io_bank_conflict_slow_p=1，其读使能被抑制、响应数据不保证对应请求；胜者读使能正常并按独立模型返回数据；无写阻塞时各端口同拍 ready=1，不受 rr 冲突影响。"
    oracle: "独立冲突规则模型 O-CONFLICT 按 bankMask 交集与 set 不同判定，胜者按已确认顺序（当前候选，basis=inferred）；败者响应不作合法数据比较。"
    completion: "有/无交集与同/不同 set 成对样本、两端口与三端口冲突样本均至少一次真实观察；slow 标志与 ready 关系核对；败者读使能抑制经后续可观察响应/无额外响应确认。"
    status: active
  - id: S-CONFLICT-RR-NOCONFLICT
    requirement: BDA-CONFLICT-RR
    stimulus: "合法前提：两/三读端口同拍 valid，分别构造 bankMask 无交集、bankMask 有交集但 set(addr) 相同、或仅单端口有效；way_en 单 hot。"
    expected: "不构成读-读冲突：下一拍 io_rr_bank_conflict_slow_p=0 与 io_bank_conflict_slow_p=0，各端口读使能正常；同 set 读按共享 bank 语义返回相应数据。"
    oracle: "独立冲突规则模型 O-CONFLICT，basis=inferred。"
    completion: "无交集、同 set、单端口三种对照均真实执行并比较 slow 标志与数据；已接受请求结清。"
    status: active
  - id: S-CONFLICT-RR-TIE
    requirement: BDA-CONFLICT-RR
    stimulus: "待确认后：两端口同拍 valid、bankMask 交集且 set 不同，构造 lqIdx_flag/value 组合使 RTL 表达式 flag1^flag2^(value1>value2) 与数值最小文档规则给出不同胜者，以及同 lqIdx 并列。"
    expected: "胜者规则与并列处理缺独立合同，当前不能给出确定期望；只记录候选实际输出。"
    oracle: "无独立 oracle（LqPtr 定义不在工作区，OBS-LQIDX）。"
    completion: "关闭条件：设计 owner 提供 LqPtr 定义与并列规则并确认是否比较 way_en/addr_dup 后，补齐区分性样本并定义期望。"
    status: deferred
    reason: "RTL lqIdx_flag XOR/value 比较与文档数值最小不等价，同 lqIdx 并列与 LqPtr 顺序未确认。"
  - id: S-CONFLICT-LINE-DETECT
    requirement: BDA-CONFLICT-LINE
    stimulus: "合法前提：合法读与 readline，DCacheSetDiv=1。生产者同拍驱动 readline_valid=1（rmask 置位）与读端口 p valid=1，rmask&bankMask 有交集且 set 不同，readline 无写冲突。"
    expected: "读端口下一拍 io_bank_conflict_slow_p=1；readline ready=~wrl_bank_conflict（无写冲突时为 1）并被接受；冲突响应数据不作合法数据比较。"
    oracle: "独立冲突规则模型 O-CONFLICT 按 rmask&bankMask 交集与 set 不同预测，basis=inferred。"
    completion: "有交集/不同 set 触发与下一应对照均至少一次真实观察；slow 标志与 readline ready 采样对账。"
    status: active
  - id: S-CONFLICT-LINE-NOCONFLICT
    requirement: BDA-CONFLICT-LINE
    stimulus: "对照：同拍 readline_valid 与读端口 valid，分别构造 rmask&bankMask 无交集、有交集但 set 相同、或 readline_valid=0。"
    expected: "不置读端口 io_bank_conflict_slow；readline ready 不受读端口影响并正常接受。"
    oracle: "独立冲突规则模型 O-CONFLICT，basis=inferred。"
    completion: "三种对照真实执行并比较 slow 标志与 readline ready；无额外慢标志。"
    status: active
  - id: S-CONFLICT-LINE-EFFECT
    requirement: BDA-CONFLICT-LINE
    stimulus: "待评估：readline_valid=1 但被写冲突 ready=0 的拍，其读使能是否仍作用于共享 bank 及对同拍/后续读响应的副作用；以及读-线冲突是否应比较 way/set_addrs_dup。"
    expected: "RTL 候选显示 readline 读使能不被 ready 门控；独立合同未确认，只记录实际副作用。"
    oracle: "无独立 oracle。"
    completion: "关闭条件：owner 确认读-线冲突条件与 readline 读使能门控副作用后，定义观察与比较。"
    status: deferred
    reason: "readline 读使能不被 ready 门控的副作用及冲突比较范围未确认。"
  - id: S-CONFLICT-WR-READ
    requirement: BDA-CONFLICT-WR
    stimulus: "合法前提：合法写与读时序，DCacheSetDiv=1。生产者在写 valid 拍后一拍对读端口 p 发 valid=1，分别构造 wmask&bankMask 有交集（含 set/way 相同与不同）和无交集；写 valid 拍同拍另发读验证未被同拍写阻塞。"
    expected: "写 valid 下一拍（write_valid_reg=1）若上一拍寄存 wmask 与 bankMask 有交集则读端口 ready=0（不比较 set/way）；无交集时 ready=1 被接受；同拍写读 ready 不受同拍写影响；阻塞解除后下一拍读可接受并看到提交值。"
    oracle: "独立冲突模型 O-CONFLICT 按上一拍寄存 wmask 与 bankMask 交集预测，basis=inferred；保守阻塞合同待确认。"
    completion: "交集阻塞、无交集放行、set/way 不同仍阻塞、同拍不阻塞与恢复样本均真实观察；读请求身份与接受沿对账。"
    status: active
  - id: S-CONFLICT-WR-LINE
    requirement: BDA-CONFLICT-WR
    stimulus: "合法前提：合法写与 readline 时序。生产者在写 valid 拍后一拍发 readline valid=1，分别构造 wmask&rmask 有交集与无交集。"
    expected: "有交集时 io_readline_ready=0（readline 未被接受，不进入响应捕获）；无交集时 ready=1 被接受；阻塞解除后可接受。"
    oracle: "独立冲突模型 O-CONFLICT 按上一拍寄存 wmask 与 rmask 交集预测，basis=inferred。"
    completion: "交集阻塞与无交集放行的成对样本真实观察；readline 接受/未接受状态与 ready 采样对账。"
    status: active
  - id: S-ECC-ROUNDTRIP-PATTERN
    requirement: BDA-ECC-ROUNDTRIP
    stimulus: "合法前提：复位释放且目标行经编码写路径 prime。生产者写入全 0、全 1/0xFFFF、0xA5A5、0x5A5A、walking-1、walking-0 及随机 16-bit 模式；随后接收端经 3 个读端口（不同 bankBase/way）与整线读读回。"
    expected: "读回 raw_data 与写入 16-bit 数据逐位一致；raw_data 为未纠正原始 16-bit 数据（clean 行下与数据相等）；不同模式可区分位宽、位序与存储槽错误。"
    oracle: "独立行模型 O-ROW 与独立 SECDED 模型 O-ECC（16-bit 数据 + 6-bit 校验码字），basis=inferred；未写行不比较。"
    completion: "每种模式至少一次真实写入与经 load 及 readline 读回比较；已接受写与已比较读身份对账；有限窗口无额外响应。"
    status: active
  - id: S-ECC-ROUNDTRIP-ALL-ROWS
    requirement: BDA-ECC-ROUNDTRIP
    stimulus: "合法前提：复位释放。生产者对 32 bank x 4 way 每一行写入该行独立随机 16-bit 数据（set 取可确认低地址范围并在多个可确认 set 间抽样，避免 128 行 x 256 set 的机械笛卡尔积），记录行身份。"
    expected: "全部已写行经 load 端口与 readline 至少一次读回与该行写入值逐位一致且无行间串扰；独立码字模型预测 clean 行无错误。"
    oracle: "独立行模型 O-ROW 与 O-ECC，basis=inferred；多 set 抽样理由：set hash 未确认前只覆盖可确认低地址并记录抽样残余。"
    completion: "32x4 行身份均至少一次真实读回或显式记录未覆盖；写入与读回对账；抽样范围与残余在正文说明。"
    status: active
  - id: S-ECC-LOAD-FLAGS-CLEAN
    requirement: BDA-ECC-LOAD-FLAGS
    stimulus: "合法前提：目标行经编码写路径 prime 为 clean 行。生产者对读端口 p=0/1/2 发合法读（无冲突、无 slow），接收端在读接受沿后连续 4 拍采样 io_read_correctable_delayed_p 与 io_read_uncorrectable_delayed_p。"
    expected: "clean 行 delayed 标志在接受后第 2 拍为 0 且始终为 0（候选时序为单拍脉冲随后回 0，clean 行无可纠正/不可纠正错误）；单 bit 聚合无 bank/bit 定位。"
    oracle: "独立时序模型 O-TIMING 预测 clean 行延迟标志恒 0 与候选脉冲/清除相位，basis=inferred；错误行注入路径 open，clean 行无法区分脉冲语义。"
    completion: "3 个端口各至少一次真实读与 4 拍标志采样；确认标志回 0 且无未结清读；错误行独立留 gap。"
    status: active
  - id: S-ECC-LOAD-FLAGS-SLOW
    requirement: BDA-ECC-LOAD-FLAGS
    stimulus: "合法前提：clean 行已 prime。生产者制造 bank_conflict_slow（读-读或读-线冲突）且被接受与被抑制读并存，接收端在 slow 有效拍及前一拍采样 delayed 标志。"
    expected: "bank_conflict_slow 有效时延迟 ECC 标志被抑制为 0（RTL 候选 readAccepted=RegNext(fire)&~bank_conflict_slow）；clean 行无错误标志脉冲。"
    oracle: "独立时序/冲突模型 O-TIMING 与 O-CONFLICT，basis=inferred。"
    completion: "至少一次 slow 抑制样本与无 slow 对照均真实采样；标志与 slow 相位对账。"
    status: active
  - id: S-ECC-LOAD-FLAGS-CORRUPT
    requirement: BDA-ECC-LOAD-FLAGS
    stimulus: "错误注入合法路径缺失，无法构造合法 corrupt 行；待 owner 提供注入或原始码字写入合同后，注入可纠正/不可纠正错误并经 3 读端口采样 delayed 标志。"
    expected: "correctable 行应触发 correctable 脉冲、uncorrectable 行触发 uncorrectable 脉冲（相位与持续需合同确认）；当前不可定义。"
    oracle: "无独立可注入 oracle；错误注入路径 open（OBS-PSEUDO/OBS-LOAD-ECC）。"
    completion: "关闭条件：确认合法错误注入路径与脉冲/清除合同后，分别覆盖 correctable/uncorrectable 与 slow 抑制组合。"
    status: deferred
    reason: "错误注入路径 open，无法构造合法 corrupt 行；clean 行通过不能外推错误行标志。"
  - id: S-ECC-LINE-CLEAN
    requirement: BDA-ECC-LINE
    stimulus: "合法前提：32 bank 行经编码写路径 prime 为 clean 行。生产者发合法 readline（rmask/way 覆盖多 bank 与 4 way），在 can_resp 捕获沿采样 io_readline_ecc_{0..31}_{errorMask,correctable,uncorrectable}。"
    expected: "clean 行在 can_resp 沿 errorMask=0、correctable=0、uncorrectable=0，且与同沿 io_readline_resp raw_data 对应；保持拍按典型序列保持。"
    oracle: "独立 SECDED 模型 O-ECC 预测 clean 行 errorMask/correctable/uncorrectable 全 0，basis=inferred；错误行路径 open。"
    completion: "覆盖 32 bank 槽位与 can_resp 捕获/保持拍，clean 行全 0 比较；无未结清 readline。"
    status: active
  - id: S-ECC-LINE-CORRUPT
    requirement: BDA-ECC-LINE
    stimulus: "错误注入路径缺失，无法构造合法 corrupt 行；待合同确认后构造单 bit/多 bit 错误行并发 readline。"
    expected: "errorMask、correctable、uncorrectable 应由独立 SECDED 规则决定；当前不可定义。"
    oracle: "无独立可注入 oracle。"
    completion: "关闭条件：确认合法错误注入或原始行写入合同后，对 correctable/uncorrectable 与 errorMask 位映射逐项比较。"
    status: deferred
    reason: "错误注入路径 open（OBS-READLINE-ECC/OBS-PSEUDO）；clean 行全 0 不能外推错误行。"
  - id: S-PSEUDO-INJECT
    requirement: BDA-PSEUDO
    stimulus: "功能点原文要求通过 io_pseudo_error_0_mask/valid 按 bank 注入伪错误；签名顶层 563 端口无该端口，无法构造合法激励。待用户/设计 owner 确认是旧文档残留、改用已确认注入路径还是标未证明。"
    expected: "若确认保留该行为并恢复注入端口，按原文期望 io_read_resp = 原值 XOR mask，覆盖所有 32 bank、单/全 bank 注入、mask=0xFFFF/0xA5A5/0 等形态并检查读结束后错误标志回 0；当前无合法端口不可定义执行。"
    oracle: "独立 XOR 期望需待接口确认；当前无合法输入端口与观察路径。"
    completion: "关闭条件：用户/设计 owner 确认需求与替代注入路径后执行；当前保持未证明，不声称已执行。"
    status: deferred
    reason: "生成顶层无 io_pseudo_error_0_mask/valid 与 read_error_delayed_* 端口（OBS-PSEUDO）；需求与 RTL 冲突待用户确认。"
  - id: S-INIT-PRIMED-NONPRIMED
    requirement: BDA-INIT
    stimulus: "合法前提：复位释放后施加足够空闲拍。生产者分别对已编码写路径 prime 的行与未写过的行发合法读；同时观察复位释放后各输出端口初值仅作环境基线记录。"
    expected: "已 prime 行读回与写入一致；未写行读出随机数据与 ECC 标志不可作为期望 0 或缺陷，只记录；复位后未复位寄存器输出初值不作为功能期望。"
    oracle: "独立行模型 O-INIT 仅对已 prime 行断言确定值；未写与未复位行为无独立合同（characterization）。"
    completion: "已写行读回一致样本与未写行记录均执行；环境初始化步骤可复现；不把随机初值判为通过或缺陷。"
    status: active
  - id: S-INIT-INFLIGHT-RESET
    requirement: BDA-INIT
    stimulus: "待确认后：在有在途读/写/readline 或延迟 ECC 标志时施加异步高有效 reset，并在复位释放后发新合法读/写。"
    expected: "RTL 仅 wen_reg_REG[31:0] 异步清零，其余寄存器与 SRAM 无复位；在途请求取消/保持、输出初值与已写行保持语义无独立合同，不能断言。"
    oracle: "无独立复位合同（OBS-RESET）。"
    completion: "关闭条件：设计 owner 提供复位合同（生效沿、在途请求终态、未复位寄存器初值、SRAM 保持）后定义并执行。"
    status: deferred
    reason: "独立资料未定义在途复位取消/保持范围及未复位寄存器初值（OBS-RESET）；当前只把复位作为环境初始化。"
  - id: S-MBIST-DFT-SCOPE
    requirement: BDA-MBIST-DFT
    stimulus: "待用户/设计 owner 明确范围与合法驱动后，按合同构造 boreChildrenBd_* 11 端口与 sigFromSrams_* 224 端口侧带/MBIST 激励；确认前仅保持默认非激活值。"
    expected: "功能合同未定义；历史报告的 32 槽位 x 88-bit 原始行 MBIST 读写、all 广播与 3 拍读回仅为候选，不能作为 oracle；当前不计入功能通过。"
    oracle: "无独立合同（OBS-MBIST）。"
    completion: "关闭条件：用户/设计 owner 明确 MBIST/DFT 是否纳入必验、合法驱动及是否可用于 ECC 注入后定义场景；当前仅核对非激活不干扰正常读写。"
    status: deferred
    reason: "MBIST/DFT 与存储宏侧带功能合同缺失，范围未确认（OBS-MBIST）。"
  - id: S-DELIVERY-GATE
    requirement: BDA-DELIVERY
    stimulus: "非硬件激励；交付前核对用户确认的交付门禁类型、当前签名全量运行、未关闭 bug 与残余声明的一致性。"
    expected: "用户未确认门禁类型前，按不降低验收标准处理：不得宣称硬件通过，如实披露未完成/未证明范围；无法给出 PASS 判定。"
    oracle: "用户确认的交付门禁合同（待提供）；设计规格 BDA-DELIVERY。"
    completion: "关闭条件：用户确认交付门禁后，按确认门禁复核最终报告、运行回执、覆盖审阅与残余清单。"
    status: deferred
    reason: "交付门禁类型尚未由用户确认（BDA-DELIVERY）。"
```
