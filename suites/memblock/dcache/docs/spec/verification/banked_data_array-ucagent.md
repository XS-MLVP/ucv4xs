
# BankedDataArray 验证规格

## 1. 范围、来源与责任映射

本验证规格针对 `BankedDataArray`（32 bank × 4 way × 16-bit 行、256 set、2 个 16B vword/64B line、单写端口 + 32 个 per-bank 复制写端口、3 个 load 读端口 + 1 个整线读端口、data ECC 开启，固定配置 `div=0` / `DCacheSetDiv=1`）。功能依据为 `docs/spec/design/functional-points-banked-data-array.md`（BDA-FP-001..008）及设计规格中的接口差异记录；历史证据只作参考，不充当本轮 expected。

以下按硬件事务描述生产者和消费者：生产者在 DUT 端口驱动信号，仅在明确的有效/接受条件下发生事务；消费者在指定的时钟上升沿采样 DUT 输出。所有读/写/冲突/整线读场景均以 `clock` 上升沿为采样沿、`reset` 为异步高有效前提（复位合同仍待确认，见 `SC-RESET`）。`io_read_<p>_valid && io_read_<p>_ready` 为读端口接受条件；`io_readline_valid && io_readline_ready` 为整线读接受条件；`io_write_valid` 为写请求发出拍（其提交与同拍/下一拍关系按 `BDA-WR-VIS`/`BDA-WR-RD`/`BDA-RL-WR`）。未接受读、保持条件和组合 `ready` 是单周期事件或电平，不按测试 API 名称推断。

| 事务/行为族 | 来源与本层责任 | 合法前提与历史 | 出域/未证明 | 关联 FC |
|---|---|---|---|---|
| 读端口事务 | BDA-FP-001；本层 3 个读端口返回 8-bank 窗口 | 生产者驱动 `io_read_<p>_valid/way_en[3:0]/addr[47:0]/addr_dup[47:0]/bankMask[31:0]/lqIdx_flag/lqIdx_value[6:0]`；消费者在响应拍采样 `io_read_resp_<p>_<j>_raw_data[15:0]` | 精确读响应延迟与未接受读保持合同待确认（BDA-READ-PIPE inferred）；上游地址生成/仲裁出域 | BDA-RD-MAP、BDA-RD-ADDR、BDA-RD-WAY、BDA-READ-PIPE |
| 写端口事务 | BDA-FP-002/003/004；本层存储写入与写后可见性 | 生产者驱动 `io_write_valid/bits_wmask[31:0]/bits_data_0..31[15:0]` 与 32 个 `io_write_dup_<b>_valid/bits_way_en[3:0]/bits_addr[47:0]`；消费者经读端口/整线读回读 | 替换、回写、refill 策略由上层承接 | BDA-WR-STORE、BDA-WR-MASK、BDA-WR-DUP、BDA-WR-ADDR、BDA-WR-VIS |
| 整线读事务 | BDA-FP-005；本层 readline 数据选择与输出保持 | 生产者驱动 `io_readline_valid/addr[47:0]/rmask[31:0]/way[1:0]/can_go/stall/can_resp`；消费者在 fire 后一拍及保持序列采样 `io_readline_resp_0..31_raw_data[15:0]` | 旧 `way_en` 单 hot/单 `readline_resp` 与新 2-bit way/32 bank 输出映射待确认（BDA-LINE-IF open）；上层 readline 调度出域 | BDA-LINE-RD、BDA-LINE-CTRL、BDA-LINE-IF |
| 冲突与慢路径 | BDA-FP-006/007；本层 rr/读线/写读冲突判定、标志和 ready | 生产者同拍驱动两个读端口、readline 或已寄存写请求；消费者在下一拍采样 `io_rr_bank_conflict_slow_<p>`、`io_bank_conflict_slow_<p>`、`io_read_<p>_ready`、`io_readline_ready` | lqIdx 条件、set_addrs/set_addrs_dup 与年龄表达式差异待设计 owner 确认（BDA-RR-DISCREPANCY open）；冲突后重放由上层承接 | BDA-RR-COND、BDA-RR-AGE、BDA-RR-DISCREPANCY、BDA-RL-RD、BDA-RL-WR、BDA-WR-RD |
| ECC 与错误观测 | BDA-FP-008；本层编码写路径、数据往返及现有 ECC 标志 | 读前经编码写路径初始化目标 set/way；消费者采样读回数据与 ECC 标志；已用 MBIST 原始写做单/双比特注入的 inferred 特征化（读端口 0..2 与整线读 32 bank，非合同验收） | 伪错误注入端口缺失（BDA-ECC-PSEUDO open）；旧逐 bank/整线标志映射未确认（BDA-ECC-FLAGS-LEGACY open）；新接口标志语义/时序为 inferred；错误恢复由上层承接 | BDA-ECC-ROUNDTRIP、BDA-ECC-PSEUDO、BDA-ECC-FLAGS-LEGACY、BDA-ECC-RD-FLAGS、BDA-ECC-LINE-FLAGS |
| MBIST/DFT 旁路 | RTL `boreChildrenBd_*` 端口；本层原始行读写候选 | 需先确认 `bore_array[4:0]`/`all`/`req`/`ack`/`writeen`/`readen`/`be[87:0]`/`addr_rd[8:0]`/`outdata[87:0]` 与 `sigFromSrams_bore_*` 时钟门控合法域；已按 RTL 推断以功能 idle、DFT 全 0、all=0 单 array 做 0..31 写读及单/双比特 ECC 注入特征化（非合同验收） | MBIST 是否纳入本次范围、协议与读回时延待确认（BDA-MBIST open）；MBIST 控制器出域 | BDA-MBIST |
| 复位 | pending-owner-confirmation；本层 reset 响应 | 异步高有效 `reset` 有效/释放期间观察 ready、冲突/ECC 标志、输出与后续新事务 | 复位生效沿与流水/标志终态合同未确认（BDA-RESET open） | BDA-RESET |

以下不属于本 DUT 功能证据，由上层/外部承接，不放入 `behavior_matrix`：DCache 上层仲裁、替换、refill/writeback、TileLink 协议、SRAM 宏单元随机初值与物理时序、整核功能。当前没有未分类的输入事务族；新增类别必须重新分类并同步矩阵。

## 2. 行为等价类与结果域矩阵

下表是规划矩阵（`planned` 表示后续 `ut_check` 要实际比较的单元，`gap` 表示独立判据/观察/合法激励尚缺，均不是本轮 PASS/FAIL）。同一场景、同一 CK 下不同必验结果分行，完整记录见 §4 YAML。类别按“事务/历史 × 响应结果域”划分，不为追求笛卡尔积扩大非法激励。

| 行为类 × 结果域 | 正常完成 | 边界/掩码/选择 | 冲突/拒绝/保持 | 错误/未确认 |
|---|---|---|---|---|
| 读窗口/地址/way | `planned`：M-RD-MAP-FULL、M-RD-ADDR-MIXED、M-RD-WAY-ALL | `planned`：M-RD-MAP-PARTIAL、M-RD-MAP-BOUNDARY、M-RD-ADDR-LOW/HIGH、M-RD-WAY-PORT-INDEP | `planned`：M-RD-MAP-HOLD | `gap`：M-READ-PIPE-ACCEPT-LATENCY、M-READ-PIPE-NOT-ACCEPTED-HOLD（延迟/保持合同待确认） |
| 写存储/掩码/dup/地址 | `planned`：M-WR-STORE-DATA、M-WR-DUP-ACCEPT、M-WR-ADDR-PERBANK | `planned`：M-WR-MASK-ALL1/SINGLE/MULTI/ZERO、M-WR-DUP-REJECT/WMASK0、M-WR-ADDR-WAY/ISOLATE | `planned`：M-WR-STORE-ISOLATION、M-WR-VIS-OLD/NEW/SAME-CYCLE | 无当前适用错误域（写端口无 fault 响应）；写冲突由冲突类覆盖 |
| 整线读数据/控制 | `planned`：M-LINE-RD-RMASK-FULL、M-LINE-CTRL-UPDATE/RESUME | `planned`：M-LINE-RD-RMASK-PARTIAL、M-LINE-RD-WAY、M-LINE-CTRL-HOLD | `planned`：M-LINE-CTRL-HOLD | `gap`：M-LINE-RD-UNSEL、M-LINE-CTRL-OTHER、M-LINE-IF-WAYENC/PERBANK（未选 bank/控制组合/接口映射待确认） |
| 读-读/读-线/线-写/写-读冲突 | `planned`：M-RR-AGE-OLDER-WINS/SWAP、M-RL-RD-CONFLICT、M-RL-WR-READY0、M-WR-RD-READY0 | `planned`：M-RR-COND-POS、M-RR-COND-NO-INTERSECT/SAME-SET/SAME-LQIDX、M-RR-AGE-FLAG-BOUNDARY、M-RL-RD-NO-INTERSECT/SAME-SET、M-RL-WR-READY1-NO-INTERSECT/NO-WRITE、M-WR-RD-READY1-NO-INTERSECT/NO-WRITE | `planned`：M-RR-AGE-FAIL-FLAGS/READY、M-RL-RD-READY-DATA、M-WR-RD-HOLD/RECOVER | `gap`：M-RR-DISC-LQIDX-EQ、M-RR-DISC-DUPSET、M-RR-DISC-AGE-EXPR（RTL/合同差异待确认） |
| ECC 数据与标志 | `planned`：M-ECC-RT-PATTERNS、M-ECC-RT-BANKWAY、M-ECC-RT-LINE | `planned`：M-ECC-RT-PATTERNS（全 0/全 1/交替/单 bit）；已做 inferred MBIST 单/双比特注入特征化（读端口 0..2 与整线读 32 bank，非合同验收） | 无当前独立错误注入路径 | `gap`：M-ECC-PSEUDO-PORT/XOR、M-ECC-LEGACY-RD/LINE/TIMING、M-ECC-RD-FLAGS-CLEAN/SINGLE/DOUBLE、M-ECC-LINE-FLAGS-CLEAN/SINGLE/DOUBLE（注入/旧标志/新标志语义待确认；inferred 特征化已核对 RTL 一致性） |
| MBIST/DFT | 无已确认正常结果；已有 inferred array 0..31 写读及单/双比特 ECC 注入特征化（非合同验收） | 无已确认边界 | 无已确认拒绝结果 | `gap`：M-MBIST-WRITE/READ/COEXIST（范围/协议/时序/并发边界待确认） |
| 复位 | 无已确认正常结果 | 无已确认边界 | 无已确认拒绝结果 | `gap`：M-RESET-IDLE/INFLIGHT/RELEASE（复位合同待确认） |

未展开的大空间按以下策略处理：bank/way/set/数据位宽是有限小空间，读窗口、写掩码、dup valid、rmask、冲突组合按边界与关键交叉定向覆盖；数据模式只取能区分位错误/ECC 编解码破坏的代表值（全 0、全 1、交替、单 bit、随机种子样本），不声称穷举全部 2^16 数据；多事务历史覆盖接受/未接受、提交前后、保持/恢复、冲突正反例，不穷举任意长序列。

## 3. 独立 oracle、身份与粒度

| 答案/判据 | 独立来源与适用域 | 身份、单位、粒度 | 实现位置（规划） | 代表性错误算法与正负对照 | 待确认/残余 |
|---|---|---|---|---|---|
| 读窗口与 bank 映射 | BDA-FP-001（confirmed）；32 bank/4 way/256 set/16-bit 行；`bankBase=bank&~7`，`bankMask` 按绝对 bank 号 | `addr` 单位字节；`bank=addr[5:1]` 绝对 0..31；`j=bank-bankBase` 仅作窗口内索引；响应按 `(p,j)` 逐 bank 16-bit 比较 | 后续 env 参考存储/地址模型 | 错用 `addr[10:6]` 作 bank 或把 bankMask 当窗口偏移；用同 set 不同 bank 的成对地址与窗口边界 0/24 正负对照区分 | `set` 的 `hash(addr[47:12])` 具体位函数未在 BDA 合同展开；需在独立地址模型确认（不读取 DUT `set_addrs` 作为 oracle） |
| bank 0..15/16..31 地址来源 | BDA-FP-001（confirmed）；低半区取 `addr_dup`，高半区取 `addr` | 同一端口窗口内按绝对 bank 分段；分别改变 `addr` 与 `addr_dup` 的 set 字段 | 后续 env 地址模型 | 错把整个窗口都用 `addr` 或都用 `addr_dup`；构造 `addr`/`addr_dup` 不同 set 的跨半区窗口区分 | hash 位函数同上待确认 |
| 写掩码/dup 生效 | BDA-FP-003（confirmed）；`wmask[b] && write_dup_b_valid` 才写 bank b | 每个 `(bank,way,set)` 16-bit 行独立；bank 身份绝对号 | 后续 env 参考存储模型 | 错把 `wmask=1` 当作必写（忽略 dup valid）或忽略 wmask；成对控制仅翻转一个 bank 的 wmask/dup valid | 无 |
| 写后读可见性与提交沿 | BDA-FP-004（confirmed）；写请求下一时钟沿提交，提交前读旧值、提交后读新值 | 按 `(bank,way,set)` 身份和请求拍号逐笔记录旧值/新值；不以响应拍号替代提交沿 | 后续 env 参考存储模型与拍级采样 | 错把写有效拍当提交沿或同拍读返回新值；在提交沿前后各发合法读形成正负对照 | 同拍写读冲突判据由 BDA-WR-RD/RL-WR 覆盖 |
| 整线读数据/保持 | BDA-FP-005（confirmed）；fire 后一拍 `can_go&&can_resp` 更新、`can_go=0&&stall=1` 保持 | 32 个 bank 各自 16-bit；rmask 按绝对 bank 号；way 由合同合法编码选择 | 后续 env 参考存储模型与逐拍输出保持监视 | 错在 `stall` 拍更新输出或忽略 `can_resp`；连续两笔不同数据 + 控制组合形成更新/保持正负对照 | 新 2-bit way/逐 bank 输出与旧合同映射（BDA-LINE-IF open）；未选 bank 保持语义待确认 |
| 冲突条件/年龄/标志/ready | BDA-FP-006/007（confirmed）；rr 需同拍、div=0、bankMask 交集、set 不同、lqIdx 不同；最老最小 lqIdx 获胜；失败端口下一拍两标志置位；ready 不受 rr 影响 | lqIdx 身份 `{flag,value[6:0]}` 在输入侧建立，不由返回数据反推；set 按地址模型；bankMask/rmask 绝对 bank 粒度 | 后续 env 独立冲突模型与拍级监视 | 错选较大 lqIdx、忽略 lqIdx 不同条件、把 `set_addrs` 当 `set_addrs_dup`、或把 rr 冲突反映到 ready；交换 lqIdx/端口和同 lqIdx 成对控制区分 | RTL 条件/年龄表达式差异由 BDA-RR-DISCREPANCY 单列，不按 RTL 改 expected |
| ECC 数据往返 | BDA-FP-008（confirmed）；编码写后读回 16-bit 原始数据逐位一致；未初始化行随机读出错属正常 | 按 `(bank,way,set)` 初始化后逐位比较；不把未写行随机值纳入；inferred 单/双比特注入按 SECDED 数据位 one-hot/uncorrectable 预期核对 | 后续 env 参考存储模型 | 错在 ECC 编解码翻转数据位或把未初始化行当已知值；全 0/全 1/交替/单 bit 模式区分 | 伪注入/旧标志/新标志语义分别保持 open/inferred；inferred 注入特征化不关闭合同 |
| 复位与 MBIST | 尚无独立合同；仅 RTL 观察/旧历史线索与显式 inferred 特征化，不作为合同 oracle | 复位按沿和状态；MBIST 按 bank/all、88-bit 行和 RTL 推断写读时序（F0 驱动、R2 请求捕获、R3 SRAM 访问、R4 rdataReg 捕获、F4 采样 outdata），旧 3 拍历史仅参考；inferred 单/双比特 ECC 注入经功能读/整线读核对原始响应与标志 | 待合同确认后再实现正式 oracle | 待确认后构造前态/协议正负对照；当前不以 RTL 行为消除差异，inferred 特征化仅核对可达性与 RTL 一致性 | BDA-RESET、BDA-MBIST 保持 open |

`oracle` 字段均写明独立来源或 pending 状态；后续测试不得通过读取 DUT 内部 `set_addrs`、流水寄存器或 live DUT 状态来补 expected。比较器注错属于 selftest，不计为 DUT 结果。

## 4. 场景、检查点与行为矩阵（结构化）

以下 `planned` 为规划执行与比较单元，`gap` 为尚未具备独立判据/观察/合法激励的残余；本轮不填写任何实际 PASS/FAIL。实际运行结果后续写入 `docs/reviews/` 或交付报告并引用同轮 run/nodeid。

```yaml
kind: verification
dut: BankedDataArray
behavior_matrix:
  - id: M-RD-MAP-FULL
    scenario: SC-RD-MAP
    checkpoint: CK-RD-MAP
    outcome: "窗口内全 bankMask 读返回 bankBase+j 对应 8 bank 数据"
    status: planned
  - id: M-RD-MAP-PARTIAL
    scenario: SC-RD-MAP
    checkpoint: CK-RD-MAP
    outcome: "部分 bankMask 仅更新置位 bank，未置位 bank 保持上次输出"
    status: planned
  - id: M-RD-MAP-BOUNDARY
    scenario: SC-RD-MAP
    checkpoint: CK-RD-MAP
    outcome: "bankBase 边界 0 与 24 的 8-bank 窗口映射正确"
    status: planned
  - id: M-RD-MAP-HOLD
    scenario: SC-RD-MAP
    checkpoint: CK-RD-MAP
    outcome: "仅单 bank 置位后再次改变地址读，未置位 bank 仍保持上一次值"
    status: planned
  - id: M-RD-ADDR-LOW
    scenario: SC-RD-ADDR
    checkpoint: CK-RD-ADDR
    outcome: "bank 0..15 数据来自 addr_dup 对应 set"
    status: planned
  - id: M-RD-ADDR-HIGH
    scenario: SC-RD-ADDR
    checkpoint: CK-RD-ADDR
    outcome: "bank 16..31 数据来自 addr 对应 set"
    status: planned
  - id: M-RD-ADDR-MIXED
    scenario: SC-RD-ADDR
    checkpoint: CK-RD-ADDR
    outcome: "跨半区窗口在 addr 与 addr_dup set 不同时分别取正确来源"
    status: planned
  - id: M-RD-WAY-ALL
    scenario: SC-RD-WAY
    checkpoint: CK-RD-WAY
    outcome: "4 个 way 写入可区分数据后按 way_en 隔离读回"
    status: planned
  - id: M-RD-WAY-PORT-INDEP
    scenario: SC-RD-WAY
    checkpoint: CK-RD-WAY
    outcome: "3 个读端口同拍不同 way/set/bankMask 响应互不覆盖"
    status: planned
  - id: M-READ-PIPE-ACCEPT-LATENCY
    scenario: SC-READ-PIPE
    checkpoint: CK-READ-PIPE
    outcome: "接受读后下一拍输出对应 8 bank 数据"
    status: gap
    reason: "读响应精确延迟仅有 RTL 推断（BDA-READ-PIPE inferred），接口合同未确认；取得合同后补定向比较"
  - id: M-READ-PIPE-NOT-ACCEPTED-HOLD
    scenario: SC-READ-PIPE
    checkpoint: CK-READ-PIPE
    outcome: "未被接受读不改变输出选择"
    status: gap
    reason: "未接受读的保持合同未确认，不能按 RTL 自证；确认后补接受/未接受成对比较"
  - id: M-WR-STORE-DATA
    scenario: SC-WR-STORE
    checkpoint: CK-WR-STORE
    outcome: "多种 16-bit 数据写入后读回逐位一致"
    status: planned
  - id: M-WR-STORE-ISOLATION
    scenario: SC-WR-STORE
    checkpoint: CK-WR-STORE
    outcome: "写入目标 bank/way/set 不影响其它 bank/way/set"
    status: planned
  - id: M-WR-MASK-ALL1
    scenario: SC-WR-MASK
    checkpoint: CK-WR-MASK
    outcome: "wmask 全 1 时所有 bank 被写入"
    status: planned
  - id: M-WR-MASK-SINGLE
    scenario: SC-WR-MASK
    checkpoint: CK-WR-MASK
    outcome: "单 bank wmask 仅该 bank 被改写"
    status: planned
  - id: M-WR-MASK-MULTI
    scenario: SC-WR-MASK
    checkpoint: CK-WR-MASK
    outcome: "非连续多 bank wmask 仅置位 bank 被改写"
    status: planned
  - id: M-WR-MASK-ZERO
    scenario: SC-WR-MASK
    checkpoint: CK-WR-MASK
    outcome: "wmask 全 0 时所有 bank 保持原值"
    status: planned
  - id: M-WR-DUP-REJECT
    scenario: SC-WR-DUP
    checkpoint: CK-WR-DUP
    outcome: "wmask=1 但 dup valid=0 的 bank 不被写入"
    status: planned
  - id: M-WR-DUP-ACCEPT
    scenario: SC-WR-DUP
    checkpoint: CK-WR-DUP
    outcome: "wmask=1 且 dup valid=1 的 bank 被写入"
    status: planned
  - id: M-WR-DUP-WMASK0
    scenario: SC-WR-DUP
    checkpoint: CK-WR-DUP
    outcome: "wmask=0 且 dup valid=1 的 bank 仍保持原值"
    status: planned
  - id: M-WR-ADDR-PERBANK
    scenario: SC-WR-ADDR
    checkpoint: CK-WR-ADDR
    outcome: "不同 bank 的 dup 地址/way 可将数据写入各自不同 set/way"
    status: planned
  - id: M-WR-ADDR-WAY
    scenario: SC-WR-ADDR
    checkpoint: CK-WR-ADDR
    outcome: "dup way_en 覆盖 4 个 one-hot way 且写入对应 way"
    status: planned
  - id: M-WR-ADDR-ISOLATE
    scenario: SC-WR-ADDR
    checkpoint: CK-WR-ADDR
    outcome: "dup 目标相邻 set/way 不被额外改写"
    status: planned
  - id: M-WR-VIS-OLD
    scenario: SC-WR-VIS
    checkpoint: CK-WR-VIS
    outcome: "写提交前被接受读返回旧值"
    status: planned
  - id: M-WR-VIS-NEW
    scenario: SC-WR-VIS
    checkpoint: CK-WR-VIS
    outcome: "写提交后被接受读返回新值"
    status: planned
  - id: M-WR-VIS-SAME-CYCLE
    scenario: SC-WR-VIS
    checkpoint: CK-WR-VIS
    outcome: "写有效拍同拍读按 ready 门控，未接受读不返回错误新值"
    status: planned
  - id: M-LINE-RD-RMASK-FULL
    scenario: SC-LINE-RD
    checkpoint: CK-LINE-RD
    outcome: "rmask 全 1 时 readline 返回 32 bank 同一 way 的 16-bit 行"
    status: planned
  - id: M-LINE-RD-RMASK-PARTIAL
    scenario: SC-LINE-RD
    checkpoint: CK-LINE-RD
    outcome: "rmask 单 bank/多 bank 时按绝对 bank 选择返回数据"
    status: planned
  - id: M-LINE-RD-WAY
    scenario: SC-LINE-RD
    checkpoint: CK-LINE-RD
    outcome: "way 0..3 分别选中对应 way 且互不串扰"
    status: planned
  - id: M-LINE-RD-UNSEL
    scenario: SC-LINE-RD
    checkpoint: CK-LINE-RD
    outcome: "rmask 未置位 bank 的输出保持/掩码语义"
    status: gap
    reason: "提供合同只写 rmask 逐 bank 选择，未明确未选 bank 输出保持或清零语义；待接口 owner 确认后补比较"
  - id: M-LINE-CTRL-UPDATE
    scenario: SC-LINE-CTRL
    checkpoint: CK-LINE-CTRL
    outcome: "fire 后一拍 can_go=1 且 can_resp=1 时输出更新为该次读数据"
    status: planned
  - id: M-LINE-CTRL-HOLD
    scenario: SC-LINE-CTRL
    checkpoint: CK-LINE-CTRL
    outcome: "can_go=0 且 stall=1 时输出保持上次结果"
    status: planned
  - id: M-LINE-CTRL-RESUME
    scenario: SC-LINE-CTRL
    checkpoint: CK-LINE-CTRL
    outcome: "保持后恢复 can_go=1 且 can_resp=1 时更新为后续读数据"
    status: planned
  - id: M-LINE-CTRL-OTHER
    scenario: SC-LINE-CTRL
    checkpoint: CK-LINE-CTRL
    outcome: "can_go/can_resp/stall 其它组合下的输出语义"
    status: gap
    reason: "合同仅定义 can_go=1&&can_resp=1 更新与 can_go=0&&stall=1 保持，其它组合未定义；待确认后补比较"
  - id: M-LINE-IF-WAYENC
    scenario: SC-LINE-IF
    checkpoint: CK-LINE-IF
    outcome: "io_readline_bits_way[1:0] 编码与旧单 hot way_en 的映射"
    status: gap
    reason: "BDA-LINE-IF open：2-bit way 编码/与旧合同单 hot 对应未确认，确认前不按 RTL 反推 expected"
  - id: M-LINE-IF-PERBANK
    scenario: SC-LINE-IF
    checkpoint: CK-LINE-IF
    outcome: "32 bank 逐 bank readline_resp 与旧单 readline_resp 的映射/保持语义"
    status: gap
    reason: "BDA-LINE-IF open：旧合同单响应未展开逐 bank 映射与保持语义；确认后补逐 bank 比较"
  - id: M-RR-COND-POS
    scenario: SC-RR-COND
    checkpoint: CK-RR-COND
    outcome: "同拍、div=0、bankMask 交集、set 不同且 lqIdx 不同构成 rr 冲突"
    status: planned
  - id: M-RR-COND-NO-INTERSECT
    scenario: SC-RR-COND
    checkpoint: CK-RR-COND
    outcome: "bankMask 不相交时不构成 rr 冲突"
    status: planned
  - id: M-RR-COND-SAME-SET
    scenario: SC-RR-COND
    checkpoint: CK-RR-COND
    outcome: "set 相同时不构成 rr 冲突"
    status: planned
  - id: M-RR-COND-SAME-LQIDX
    scenario: SC-RR-COND
    checkpoint: CK-RR-COND
    outcome: "lqIdx 相同时按提供合同不构成 rr 冲突"
    status: planned
  - id: M-RR-AGE-OLDER-WINS
    scenario: SC-RR-AGE
    checkpoint: CK-RR-AGE
    outcome: "rr 冲突中数值最小 lqIdx 的端口获胜并返回正确数据"
    status: planned
  - id: M-RR-AGE-FAIL-FLAGS
    scenario: SC-RR-AGE
    checkpoint: CK-RR-AGE
    outcome: "失败端口下一拍 rr_bank_conflict_slow=1 且 bank_conflict_slow=1"
    status: planned
  - id: M-RR-AGE-READY
    scenario: SC-RR-AGE
    checkpoint: CK-RR-AGE
    outcome: "rr 冲突不改变两端口当拍 ready"
    status: planned
  - id: M-RR-AGE-SWAP
    scenario: SC-RR-AGE
    checkpoint: CK-RR-AGE
    outcome: "交换两端口 lqIdx 后胜负与失败标志反转"
    status: planned
  - id: M-RR-AGE-FLAG-BOUNDARY
    scenario: SC-RR-AGE
    checkpoint: CK-RR-AGE
    outcome: "lqIdx_flag/value 边界组合按最老数值语义判定胜者"
    status: planned
  - id: M-RR-DISC-LQIDX-EQ
    scenario: SC-RR-DISC
    checkpoint: CK-RR-DISCREPANCY
    outcome: "lqIdx 相同条件下合同与 RTL 冲突判定的差异"
    status: gap
    reason: "BDA-RR-DISCREPANCY open：RTL 缺少合同要求 lqIdx 不同条件；待设计 owner 确认前仅可记录诊断，不判通过"
  - id: M-RR-DISC-DUPSET
    scenario: SC-RR-DISC
    checkpoint: CK-RR-DISCREPANCY
    outcome: "set_addrs 与 set_addrs_dup 不同时冲突判定差异"
    status: gap
    reason: "BDA-RR-DISCREPANCY open：RTL 使用 addr 派生 set_addrs 而非低半区实际读取的 set_addrs_dup；待确认"
  - id: M-RR-DISC-AGE-EXPR
    scenario: SC-RR-DISC
    checkpoint: CK-RR-DISCREPANCY
    outcome: "lqIdx 年龄比较表达式优先级/语义差异"
    status: gap
    reason: "BDA-RR-DISCREPANCY open：flag^flag^value1>value2 存在优先级歧义；待设计 owner 确认"
  - id: M-RL-RD-CONFLICT
    scenario: SC-RL-RD
    checkpoint: CK-RL-RD
    outcome: "读与 readline 同拍、rmask/bankMask 交集且 set 不同时读端口下一拍 bank_conflict_slow=1"
    status: planned
  - id: M-RL-RD-NO-INTERSECT
    scenario: SC-RL-RD
    checkpoint: CK-RL-RD
    outcome: "rmask 与 bankMask 不相交时读端口下一拍 bank_conflict_slow=0"
    status: planned
  - id: M-RL-RD-SAME-SET
    scenario: SC-RL-RD
    checkpoint: CK-RL-RD
    outcome: "rmask/bankMask 相交但 set 相同时不置 bank_conflict_slow"
    status: planned
  - id: M-RL-RD-READY-DATA
    scenario: SC-RL-RD
    checkpoint: CK-RL-RD
    outcome: "读-线冲突判定不破坏 ready 与读回数据正确性"
    status: planned
  - id: M-RL-WR-READY0
    scenario: SC-RL-WR
    checkpoint: CK-RL-WR
    outcome: "写有效后的下一拍 wmask 与 rmask 交集时 readline_ready=0"
    status: planned
  - id: M-RL-WR-READY1-NO-INTERSECT
    scenario: SC-RL-WR
    checkpoint: CK-RL-WR
    outcome: "wmask 与 rmask 不相交时 readline_ready=1"
    status: planned
  - id: M-RL-WR-READY1-NO-WRITE
    scenario: SC-RL-WR
    checkpoint: CK-RL-WR
    outcome: "无已寄存写请求时 readline_ready=1"
    status: planned
  - id: M-WR-RD-READY0
    scenario: SC-WR-RD
    checkpoint: CK-WR-RD
    outcome: "写有效后的下一拍读 valid 且 bankMask 与 wmask 交集时 io_read_<p>_ready=0"
    status: planned
  - id: M-WR-RD-READY1-NO-INTERSECT
    scenario: SC-WR-RD
    checkpoint: CK-WR-RD
    outcome: "bankMask 与 wmask 不相交时 io_read_<p>_ready=1"
    status: planned
  - id: M-WR-RD-READY1-NO-WRITE
    scenario: SC-WR-RD
    checkpoint: CK-WR-RD
    outcome: "写无效或 wmask=0 时 io_read_<p>_ready=1"
    status: planned
  - id: M-WR-RD-HOLD
    scenario: SC-WR-RD
    checkpoint: CK-WR-RD
    outcome: "ready=0 拍读不被接受且读响应保持上一结果"
    status: planned
  - id: M-WR-RD-RECOVER
    scenario: SC-WR-RD
    checkpoint: CK-WR-RD
    outcome: "冲突拍后后续拍 ready 恢复并接受新读返回正确数据"
    status: planned
  - id: M-ECC-RT-PATTERNS
    scenario: SC-ECC-ROUNDTRIP
    checkpoint: CK-ECC-ROUNDTRIP
    outcome: "全 0/全 1/交替/单 bit 数据经编码写后读回逐位一致"
    status: planned
  - id: M-ECC-RT-BANKWAY
    scenario: SC-ECC-ROUNDTRIP
    checkpoint: CK-ECC-ROUNDTRIP
    outcome: "不同 bank/way/set 经编码写后经读端口读回一致"
    status: planned
  - id: M-ECC-RT-LINE
    scenario: SC-ECC-ROUNDTRIP
    checkpoint: CK-ECC-ROUNDTRIP
    outcome: "已初始化行经 readline 读回与写入值逐位一致"
    status: planned
  - id: M-ECC-PSEUDO-PORT
    scenario: SC-ECC-PSEUDO
    checkpoint: CK-ECC-PSEUDO
    outcome: "io_pseudo_error_0_mask/valid 注入路径存在且可按 bank 异或"
    status: gap
    reason: "BDA-ECC-PSEUDO open：本 RTL 端口清单无 pseudo_error 输入，无法施加合同刺激；待接口 owner 确认是否移除或替代"
  - id: M-ECC-PSEUDO-XOR
    scenario: SC-ECC-PSEUDO
    checkpoint: CK-ECC-PSEUDO
    outcome: "注入 mask=0xFFFF/0xA5A5/0 后 read_resp 等于原值 XOR mask"
    status: gap
    reason: "缺少合法注入端口与独立可观察映射；确认替代注入方式后再定义 expected"
  - id: M-ECC-LEGACY-RD
    scenario: SC-ECC-LEGACY
    checkpoint: CK-ECC-FLAGS-LEGACY
    outcome: "旧 read_error_delayed_<port>_<j> 逐 bank 错误标志可观察"
    status: gap
    reason: "BDA-ECC-FLAGS-LEGACY open：本 RTL 无该旧端口，新端口映射/聚合语义未确认"
  - id: M-ECC-LEGACY-LINE
    scenario: SC-ECC-LEGACY
    checkpoint: CK-ECC-FLAGS-LEGACY
    outcome: "旧 readline_error_delayed 整线错误标志可观察"
    status: gap
    reason: "BDA-ECC-FLAGS-LEGACY open：本 RTL 无 readline_error_delayed，逐 bank 新标志映射未确认"
  - id: M-ECC-LEGACY-TIMING
    scenario: SC-ECC-LEGACY
    checkpoint: CK-ECC-FLAGS-LEGACY
    outcome: "读后两拍反映解码结果、已写行无错、读后保持 0"
    status: gap
    reason: "旧端口缺失且新标志延迟拍数/比较口径待设计 owner 确认；不得用新端口直接断言旧合同通过"
  - id: M-ECC-RD-FLAGS-CLEAN
    scenario: SC-ECC-RD-FLAGS
    checkpoint: CK-ECC-RD-FLAGS
    outcome: "经编码写路径初始化的干净行读端口 correctable=0 且 uncorrectable=0"
    status: gap
    reason: "BDA-ECC-RD-FLAGS inferred：已做 inferred 干净行读端口特征化，但新接口标志语义/延迟未确认，不能作为合同 oracle 计入通过"
  - id: M-ECC-RD-FLAGS-SINGLE
    scenario: SC-ECC-RD-FLAGS
    checkpoint: CK-ECC-RD-FLAGS
    outcome: "单比特错误读端口 correctable=1 且 uncorrectable=0"
    status: gap
    reason: "新接口标志合同与合法单比特注入方式未确认（伪错误端口缺失，MBIST 注入路径仅 inferred 特征化通过）"
  - id: M-ECC-RD-FLAGS-DOUBLE
    scenario: SC-ECC-RD-FLAGS
    checkpoint: CK-ECC-RD-FLAGS
    outcome: "双比特错误读端口 uncorrectable=1"
    status: gap
    reason: "新接口标志合同与合法双比特注入方式未确认；MBIST 双比特注入 inferred 特征化通过但仍待接口/设计 owner 确认"
  - id: M-ECC-LINE-FLAGS-CLEAN
    scenario: SC-ECC-LINE-FLAGS
    checkpoint: CK-ECC-LINE-FLAGS
    outcome: "干净行 readline 各 bank errorMask/correctable/uncorrectable 为 0"
    status: gap
    reason: "BDA-ECC-LINE-FLAGS inferred：已做 32 bank inferred 干净行整线特征化，但新接口整线 ECC 标志语义/时序未确认"
  - id: M-ECC-LINE-FLAGS-SINGLE
    scenario: SC-ECC-LINE-FLAGS
    checkpoint: CK-ECC-LINE-FLAGS
    outcome: "单比特错误对应 bank correctable=1 并给出 errorMask"
    status: gap
    reason: "合法单比特注入路径与新接口整线 ECC 标志合同未确认；MBIST 注入 inferred 32 bank 特征化通过"
  - id: M-ECC-LINE-FLAGS-DOUBLE
    scenario: SC-ECC-LINE-FLAGS
    checkpoint: CK-ECC-LINE-FLAGS
    outcome: "双比特错误对应 bank uncorrectable=1"
    status: gap
    reason: "合法双比特注入路径与新接口整线 ECC 标志合同未确认；MBIST 注入 inferred 32 bank uncorrectable 特征化通过"
  - id: M-MBIST-WRITE
    scenario: SC-MBIST
    checkpoint: CK-MBIST
    outcome: "按 array/all、writeen、be 掩码与 addr 写入 88-bit 原始行"
    status: gap
    reason: "BDA-MBIST open：MBIST 是否纳入范围、合法协议与 sigFromSrams_bore_* 时钟门控设置未确认；已做 inferred 单 array 全掩码写读特征化（非合同验收）"
  - id: M-MBIST-READ
    scenario: SC-MBIST
    checkpoint: CK-MBIST
    outcome: "MBIST 读回 outdata/ack 与后续功能读回一致"
    status: gap
    reason: "BDA-MBIST open：读回时延、outdata 语义与期望合同未确认；旧基线 3 拍历史仅参考；已按 RTL 推断特征化 outdata（F4 采样，非合同验收）"
  - id: M-MBIST-COEXIST
    scenario: SC-MBIST
    checkpoint: CK-MBIST
    outcome: "功能事务与 MBIST 不并发边界下的行为"
    status: gap
    reason: "BDA-MBIST open：并发/切换合法前提与时钟门控时序未确认；特征化仅在功能端口 idle 下执行"
  - id: M-RESET-IDLE
    scenario: SC-RESET
    checkpoint: CK-RESET
    outcome: "无在途事务时 reset 有效/释放后 ready、标志、输出状态"
    status: gap
    reason: "BDA-RESET open：复位生效沿与流水/标志/输出终态合同未确认"
  - id: M-RESET-INFLIGHT
    scenario: SC-RESET
    checkpoint: CK-RESET
    outcome: "有在途读写/标志状态时 reset 取消/保留边界"
    status: gap
    reason: "BDA-RESET open：在途事务复位终态未定义，不能把 RTL 仅清 wen_reg_REG 当作正确"
  - id: M-RESET-RELEASE
    scenario: SC-RESET
    checkpoint: CK-RESET
    outcome: "reset 释放后首拍新事务行为"
    status: gap
    reason: "BDA-RESET open：释放后首拍状态与合法新事务合同待接口 owner 确认"
scenarios:
  - id: SC-RD-MAP
    requirement: BDA-RD-MAP
    stimulus: "生产者先经编码写路径向 bank 0..31 的不同 set/way 写入可区分 16-bit 数据；随后在读端口 p 的 io_read_<p>_valid=1 且 io_read_<p>_ready=1 的上升沿送出合法 way_en/addr/bankMask，分别覆盖 bankBase=0、bankBase=8/16/24 窗口以及 bankMask 全窗口、部分、单 bank、全 0；下一笔读改变地址但保留部分 bankMask。消费者在每个响应拍采样 io_read_resp_<p>_<j>_raw_data[15:0] 与 io_read_<p>_ready，并记录请求 bank、bankBase、bankMask 与拍号。"
    expected: "被接受读的响应按 bankBase=bank(addr)&~7 返回 8 个连续 bank 数据；bankMask[b]=1 的 j=bank-bankBase 位置等于独立存储模型值，bankMask[b]=0 的位置保持该端口上一拍输出；全 0 掩码不改变任何输出。"
    oracle: "独立存储模型 + 地址模型（BDA-FP-001 confirmed；bank=addr[5:1]、bankBase=bank&~7、bankMask 绝对 bank 索引）；不读取 DUT 内部 set_addrs。"
    completion: "每个读端口至少完成全窗口、部分掩码、单 bank、全 0 与边界 bankBase 0/24 的接受读并逐 bank 比较；核对未置位 bank 保持与无额外输出变化。"
    status: active
  - id: SC-RD-ADDR
    requirement: BDA-RD-ADDR
    stimulus: "生产者用编码写路径在 bank 0..15 与 16..31 分别写入不同 set 的不同数据；对读端口 p 构造 addr 与 addr_dup 在 bank 字段一致但 set 不同/相同的合法读请求，读窗口分别落在低半区、高半区与跨半区（如 bankBase=8、24）。消费者在被接受读的响应拍逐 bank 采样 io_read_resp_<p>_<j>_raw_data[15:0]。"
    expected: "窗口内 bank 0..15 的 set 取 io_read_<p>_bits_addr_dup，bank 16..31 的 set 取 io_read_<p>_bits_addr；跨半区窗口同一笔响应同时体现两个来源，改变 addr 只影响高半区期望、改变 addr_dup 只影响低半区期望。"
    oracle: "独立地址/存储模型（BDA-FP-001 confirmed）；hash 高位公式按独立地址模型确认，禁止读取 DUT set_addrs/set_addrs_dup。"
    completion: "低半区、高半区、跨半区窗口各至少一次真实接受读并逐 bank 比较，且包含 addr 与 addr_dup set 不同的样本。"
    status: active
  - id: SC-RD-WAY
    requirement: BDA-RD-WAY
    stimulus: "生产者对同一 set 的 4 个 way 写入互不相同数据，并对不同 set/bank 写入可区分数据；3 个读端口 p=0..2 同拍或连续驱动合法读，使用不同 way_en/bankMask/set，在 io_read_<p>_valid&&io_read_<p>_ready 的上升沿接受；消费者在各自响应拍采样三个端口的 io_read_resp_<p>_<j>_raw_data。"
    expected: "way_en[3:0] one-hot 选择对应 way 的 16-bit 行；三个端口各自返回自身请求的 way/set/bankMask 数据，端口间互不覆盖，4 个 way 数据互不串扰。"
    oracle: "独立存储模型按每个端口的 way_en/set/bankMask 计算期望（BDA-FP-001 confirmed）。"
    completion: "覆盖全部 4 个 one-hot way 与 3 个端口并发/连续读，所有接受读响应逐端口逐 bank 比较完成。"
    status: active
  - id: SC-READ-PIPE
    requirement: BDA-READ-PIPE
    stimulus: "生产者先向读端口 p 发送合法读 A 并在接受沿后观察输出；下一拍发送合法读 B 或通过 io_read_<p>_valid=0/写冲突使 ready=0，再恢复接受读 C；消费者逐拍采样 io_read_<p>_ready 与 io_read_resp_<p>_<j>_raw_data。"
    expected: "待接口合同确认：接受沿后输出延迟拍数、未接受读保持语义与连续接受行为；当前仅记录 RTL 推断候选，不将候选时序当作已确认通过。"
    oracle: "尚无独立确认合同；BDA-READ-PIPE 为 inferred（RTL 推断），需接口负责人确认后建立独立 expected。"
    completion: "确认延迟/保持合同后，补齐接受、未接受保持、连续接受三拍序列并逐拍比较；确认前保持 deferred/gap。"
    status: deferred
    reason: "读响应精确延迟与未接受读时输出保持合同未确认（BDA-READ-PIPE inferred）。"
  - id: SC-WR-STORE
    requirement: BDA-WR-STORE
    stimulus: "生产者以 io_write_valid=1 并令目标 bank 的 io_write_dup_<b>_valid=1/wmask=1，向多个 (bank,way,set) 写入互不相同 16-bit 数据，覆盖 32 bank 与 4 way；写提交后经读端口与 readline 读回目标及相邻未写位置，消费者在响应拍采样数据。"
    expected: "每个 (bank,way,set) 独立存储最后写入值；读回逐位一致，未写 (bank,way,set) 保持原值，无跨 bank/way/set 副作用。"
    oracle: "独立存储模型（BDA-FP-002 confirmed），按 (bank,way,set) 身份记录最后写入值。"
    completion: "覆盖全部 32 bank、4 way 与多个 set 的写入后读回比较，并核对相邻未写位置保持。"
    status: active
  - id: SC-WR-MASK
    requirement: BDA-WR-MASK
    stimulus: "生产者先经编码写路径把全部 bank 初始化为已知旧值；随后发送 io_write_valid=1、dup valid 全 1、way/addr 合法的写请求，io_write_bits_wmask 分别取全 1、单 bank、非连续多 bank、全 0；写提交后读回全部 bank 的 16-bit 数据。"
    expected: "仅 wmask[b]=1 的 bank 被写入新值；wmask[b]=0 的 bank 保持旧值，全 0 时所有 bank 保持。"
    oracle: "独立存储模型仅对 wmask[b]=1 的 bank 更新期望（BDA-FP-003 confirmed）。"
    completion: "覆盖全 1/单 bank/非连续多 bank/全 0 四种 wmask，每次写提交后读回全部目标 bank 并逐位比较。"
    status: active
  - id: SC-WR-DUP
    requirement: BDA-WR-DUP
    stimulus: "生产者先初始化全部 bank；发送 io_write_valid=1、wmask 全 1 或部分置位、way/addr 合法的写请求，同时将部分 bank 的 io_write_dup_<b>_valid 置 0（其余为 1），再反向设置；写提交后读回各 bank 数据。"
    expected: "仅 wmask[b]=1 且 io_write_dup_<b>_valid=1 的 bank 更新；wmask=1 且 dup valid=0 的 bank 保持原值，wmask=0 且 dup valid=1 的 bank 也保持原值。"
    oracle: "独立存储模型按 wmask[b]&&dup_valid[b] 更新期望（BDA-FP-003 confirmed）。"
    completion: "覆盖 wmask=1&&dup=0 拒绝、wmask=0&&dup=1 拒绝、两者均 1 接受三类样本，全部读回逐 bank 比较。"
    status: active
  - id: SC-WR-ADDR
    requirement: BDA-WR-ADDR
    stimulus: "生产者为不同 bank 的 io_write_dup_<b>_bits_addr 设置不同合法 set 地址、为 io_write_dup_<b>_bits_way_en 设置不同 one-hot way，发送一次写请求；写提交后经读端口/readline 按独立地址模型读回各目标 set/way 及相邻 set/way。"
    expected: "每个 bank 的写入位置由该 bank 的 dup addr 计算 set、由 dup way_en 选择 way；数据只出现在对应 (bank,set,way)，相邻 set/way 与其它 bank 保持原值。"
    oracle: "独立地址/存储模型（BDA-FP-003 confirmed）；hash 位函数待独立地址模型确认，禁止读取 DUT 内部 set 逻辑。"
    completion: "覆盖同一写请求内不同 bank 使用不同 set/way、覆盖全部 4 个 one-hot way，读回比较并核对无额外改写。"
    status: active
  - id: SC-WR-VIS
    requirement: BDA-WR-VIS
    stimulus: "生产者先写入旧值并提交；随后在写请求有效拍、提交沿后下一拍、再下一拍分别向读端口发合法读（同拍写读按 ready 处理），再写新值重复；消费者逐拍采样 io_read_<p>_ready、io_read_resp_<p>_<j>_raw_data、io_bank_conflict_slow_<p> 与写/提交拍号。"
    expected: "写请求在下一时钟沿提交：提交前被接受的读返回旧值，提交后被接受的读返回新值；同拍写读若 ready=0 则该拍读不被接受且不返回错误新值，后续恢复正确。"
    oracle: "独立存储模型按合同提交沿记录旧/新值，并结合 BDA-WR-RD 的 ready 条件判定读是否被接受（BDA-FP-004 confirmed）。"
    completion: "覆盖旧值读、提交沿前后读、新值读与同拍写读样本，记录拍号并完成比较。"
    status: active
  - id: SC-LINE-RD
    requirement: BDA-LINE-RD
    stimulus: "生产者先经编码写路径初始化 32 bank 同一 set 的不同 way 数据；随后驱动 io_readline_valid=1、合法 addr/way/rmask，覆盖 rmask 全 1、单 bank、多 bank 与 way 0..3，在 io_readline_valid&&io_readline_ready 的上升沿接受；消费者在 fire 后一拍采样 io_readline_resp_0..31_raw_data[15:0] 与 io_readline_ready。"
    expected: "被接受 readline 按 rmask 逐 bank 选择、按 way 选择同一 way，返回 32 个 bank 的 16-bit 行；被选 bank 与独立存储模型一致；未选 bank 的保持/掩码语义待确认。"
    oracle: "独立存储模型按 rmask/way/set 计算 32 bank 期望（BDA-FP-005 confirmed）；新 2-bit way 编码映射见 BDA-LINE-IF，未确认前不按 RTL 反推旧合同。"
    completion: "覆盖 rmask 形态与 4 个 way，至少一次全 32 bank 读回逐 bank 比较；未选 bank 语义未确认时保留 gap 子项。"
    status: active
  - id: SC-LINE-CTRL
    requirement: BDA-LINE-CTRL
    stimulus: "生产者连续发送合法 readline 请求，并驱动 io_readline_can_go/io_readline_stall/io_readline_can_resp 序列：先 can_go=1&&can_resp=1 更新，再 can_go=0&&stall=1 保持，再恢复 can_go=1&&can_resp=1，并覆盖 can_resp=0 等组合；消费者在每次 fire 后一拍及保持序列逐拍采样 io_readline_resp_0..31_raw_data 与三控制信号。"
    expected: "fire 后一拍，can_go=1&&can_resp=1 时输出更新为该次读的 32 bank 期望数据；can_go=0&&stall=1 时输出逐位保持上次结果；恢复后更新为后续读数据；其它组合语义待确认。"
    oracle: "独立存储模型计算每次 readline 的 32 bank 数据，结合合同控制规则预测更新/保持（BDA-FP-005 confirmed）。"
    completion: "覆盖更新、保持、恢复与已定义控制组合，逐拍比较输出变化；未定义组合保持 gap 子项。"
    status: active
  - id: SC-LINE-IF
    requirement: BDA-LINE-IF
    stimulus: "待接口合同确认后，生产者对 4 个 way 写入可区分数据，用 io_readline_bits_way[1:0] 遍历合法编码并保持 rmask 不变，逐拍采样 32 bank io_readline_resp_0..31_raw_data 与 io_readline_ready；确认前仅记录端口映射差异。"
    expected: "按确认后的 2-bit way 编码与逐 bank 响应映射建立独立模型；确认前不定义 expected，不按 RTL 行为判通过。"
    oracle: "尚无独立合同；BDA-LINE-IF open，需接口/设计 owner 确认旧单 hot way_en/单 readline_resp 与新 2-bit way/32 bank 输出的映射及保持语义。"
    completion: "确认编码/映射前保持 deferred/gap；确认后补齐 4 way 遍历、逐 bank 数据比较与保持语义检查。"
    status: deferred
    reason: "BDA-LINE-IF open：2-bit way 编码及 32 bank 响应与旧 readline_resp 映射/保持语义未确认。"
  - id: SC-RR-COND
    requirement: BDA-RR-COND
    stimulus: "生产者同拍在两个读端口 p=0/1 驱动合法读请求，固定配置 div=0，逐项变化 bankMask 相交/不相交、set 相同/不同、lqIdx 相同/不同（lqIdx={flag,value}），在上升沿采样 io_rr_bank_conflict_slow_<p>、io_bank_conflict_slow_<p> 与 io_read_resp。"
    expected: "按提供合同：同拍、div=0、bankMask 有交集、set 不同且 lqIdx 不同时构成 rr bank conflict，下一拍相关慢标志有效；任一条件不满足（包括 lqIdx 相同）则不构成 rr 冲突。"
    oracle: "独立冲突合同模型（BDA-FP-006 confirmed）；RTL 与合同差异样本另列 BDA-RR-DISCREPANCY，不按 RTL 改 expected。"
    completion: "覆盖每个条件的真/假边界与至少一个正例，下一拍标志逐项比较；lqIdx 相同样本按合同期望比较，差异归入待确认/失败证据。"
    status: active
  - id: SC-RR-AGE
    requirement: BDA-RR-AGE
    stimulus: "生产者构造满足 BDA-RR-COND 的两端口同拍冲突，交换两端口 lqIdx 大小（含 flag/value 边界），并保持请求数据可区分；消费者采样两端口下一拍 io_rr_bank_conflict_slow_<p>、io_bank_conflict_slow_<p>、当拍 io_read_<p>_ready 与读回数据。"
    expected: "数值最小（最老）lqIdx 的端口获胜并返回自身正确数据；失败端口下一拍 rr_bank_conflict_slow=1 且 bank_conflict_slow=1；两端口 ready 不受 rr 冲突影响；交换 lqIdx 后胜负与失败标志反转。"
    oracle: "独立冲突/存储模型按输入 lqIdx 数值比较预测胜者（BDA-FP-006 confirmed）；lqIdx 身份在输入侧建立，不由返回数据反推。"
    completion: "至少两组成对交换样本覆盖胜者/失败端口，比较标志、ready 与数据；覆盖 flag/value 边界；lqIdx 语义未确认时保留 open 标注。"
    status: active
  - id: SC-RR-DISC
    requirement: BDA-RR-DISCREPANCY
    stimulus: "合同确认前，生产者按诊断目的构造 bankMask 交集、set_addrs 相同/不同、set_addrs_dup 不同、lqIdx 相同/不同与 flag/value 组合的两端口同拍读请求，逐拍记录慢标志与读回数据。"
    expected: "不定义通过期望：并排记录提供合同预测与 RTL 观察，差异保持 open，不将 RTL 行为判为正确。"
    oracle: "尚无确认的统一 oracle；BDA-RR-DISCREPANCY open，提供合同与 RTL 差异两侧证据均保留。"
    completion: "确认前保持 deferred/gap，仅可归档诊断证据；设计 owner 确认 rr 条件、dup set 用法与年龄比较后转为正式比较。"
    status: deferred
    reason: "BDA-RR-DISCREPANCY open：RTL 缺 lqIdx 不同条件、使用 set_addrs 而非 set_addrs_dup、年龄表达式优先级歧义待确认。"
  - id: SC-RL-RD
    requirement: BDA-RL-RD
    stimulus: "生产者同拍驱动读端口 p 合法请求与 io_readline_valid=1 请求，覆盖 rmask 与 bankMask 相交/不相交、set 相同/不同（固定 div=0）及 valid 组合；消费者在下一拍采样 io_bank_conflict_slow_<p>、io_read_<p>_ready、io_readline_ready 与读回数据。"
    expected: "同拍、div=0、rmask 与 bankMask 有交集且 set 不同时，读端口下一拍 bank_conflict_slow=1；不相交或 set 相同则不置位；ready 与读回数据不因该标志被错误破坏。"
    oracle: "独立冲突/存储模型（BDA-FP-007 confirmed）。"
    completion: "覆盖相交/不相交与 set 同/异边界，下一拍标志逐项比较，并核对 ready 与数据正确性。"
    status: active
  - id: SC-RL-WR
    requirement: BDA-RL-WR
    stimulus: "生产者先发送合法 io_write_valid=1 写请求使下一拍写已寄存；随后/同拍驱动 io_readline_valid=1，覆盖 wmask 与 rmask 相交/不相交、写有效/无效；消费者在写有效后的下一拍采样 io_readline_ready、io_readline_resp 与写信号/拍号。"
    expected: "写有效后的下一拍若 wmask 与 rmask 有交集则 io_readline_ready=0，该拍 readline 不被接受且不产生新响应；无交集或写无效时 ready=1。"
    oracle: "独立冲突模型与存储模型（BDA-FP-007 confirmed）。"
    completion: "覆盖相交/不相交与写有效/无效，逐拍比较 ready 与 readline 响应保持。"
    status: active
  - id: SC-WR-RD
    requirement: BDA-WR-RD
    stimulus: "生产者先发送合法 io_write_valid=1 写请求（wmask 覆盖目标 bank）；下一拍对重叠/不重叠 bankMask 驱动读端口 valid 请求，覆盖写有效/无效与 wmask=0；消费者在写有效后的下一拍及后续拍采样 io_read_<p>_ready、io_read_resp_<p>_<j>_raw_data 与写信号/拍号。"
    expected: "写有效后的下一拍，若读端口 valid 且 bankMask 与 wmask 有交集则 io_read_<p>_ready=0；无交集、写无效或 wmask=0 时 ready=1；ready=0 拍读不被接受且读响应保持上一结果，后续拍恢复接受并返回正确数据。"
    oracle: "独立冲突/存储模型（BDA-FP-007 confirmed）。"
    completion: "覆盖重叠/不重叠、写有效/无效、wmask=0，逐拍比较 ready、响应保持与后续恢复。"
    status: active
  - id: SC-ECC-ROUNDTRIP
    requirement: BDA-ECC-ROUNDTRIP
    stimulus: "生产者经编码写路径向不同 bank/way/set 写入全 0、全 1、交替、单 bit 及种子随机 16-bit 模式；写提交后经读端口与 readline 读回，消费者在响应拍采样原始数据并与独立存储模型比较。"
    expected: "已初始化行的 16-bit 原始数据逐位等于写入值，ECC 编解码不改变数据通路；不把未初始化行随机值纳入比较。"
    oracle: "独立存储模型保存写入的原始 16-bit 值（BDA-FP-008 confirmed）；未初始化行不作 oracle。"
    completion: "覆盖数据模式与 bank/way/set 分布，所有写入行经读端口/readline 读回逐位比较完成。"
    status: active
  - id: SC-ECC-PSEUDO
    requirement: BDA-ECC-PSEUDO
    stimulus: "合同要求先初始化目标行并驱动 io_pseudo_error_0_mask/valid；本 RTL 端口清单无该端口，当前无法施加合法刺激。"
    expected: "合同期望读出的 read_resp 等于原值 XOR mask，覆盖全 bank 与 mask=0xFFFF/0xA5A5/0；缺少端口时不能定义可执行 expected。"
    oracle: "尚无可用观察路径；BDA-ECC-PSEUDO open，需接口负责人确认新接口是否移除或提供替代注入方式。"
    completion: "确认前保持 deferred/gap，不以其它信号伪造注入；确认后补齐注入、观察与比较。"
    status: deferred
    reason: "BDA-ECC-PSEUDO open：本 RTL 无 io_pseudo_error_0_mask/valid 端口。"
  - id: SC-ECC-LEGACY
    requirement: BDA-ECC-FLAGS-LEGACY
    stimulus: "合同要求经编码写路径写入后读，并观察两拍后的 read_error_delayed_<port>_<j>/readline_error_delayed；本 RTL 无这些端口，只能记录现有 correctable/uncorrectable/errorMask 作为候选映射诊断。"
    expected: "按旧合同：已编码写入行解码无错（error_delayed=0），读结束后保持 0；旧端口缺失时不能建立正式比较。"
    oracle: "尚无确认的新旧映射 oracle；BDA-ECC-FLAGS-LEGACY open，需设计 owner 确认映射、拍数与比较口径。"
    completion: "确认前保持 deferred/gap，仅记录诊断证据，不计入旧合同通过。"
    status: deferred
    reason: "BDA-ECC-FLAGS-LEGACY open：旧 read_error_delayed_<port>_<j>/readline_error_delayed 端口缺失且新旧映射未确认。"
  - id: SC-ECC-RD-FLAGS
    requirement: BDA-ECC-RD-FLAGS
    stimulus: "经编码写路径初始化目标行后读；尝试通过未初始化行或确认合法的 MBIST 原始写注入单/双比特错误；覆盖 bankMask/way_en 掩码组合，逐拍采样 io_read_correctable_delayed_<p>/io_read_uncorrectable_delayed_<p>。"
    expected: "按 RTL/DCacheEccDetect 推断的候选：干净行两标志为 0，单比特 correctable=1/uncorrectable=0，双比特 uncorrectable=1，按 bankMask/way_en 聚合；新接口合同未确认前不作为独立 oracle。"
    oracle: "BDA-ECC-RD-FLAGS inferred（RTL 推断）；需取得新接口 ECC 合同并确认错误注入方式与延迟拍数。"
    completion: "取得独立合同与合法注入路径后补定向比较；确认前保持 deferred/gap。"
    status: deferred
    reason: "BDA-ECC-RD-FLAGS inferred：新接口标志语义/时序与合法错误注入方式未确认。"
  - id: SC-ECC-LINE-FLAGS
    requirement: BDA-ECC-LINE-FLAGS
    stimulus: "经编码写路径初始化 32 bank 目标行后 readline 读；尝试通过未初始化行或确认合法的 MBIST 原始写注入单/双比特错误；覆盖 rmask/way，逐拍采样 io_readline_ecc_<bank>_errorMask[15:0]/correctable/uncorrectable。"
    expected: "按 RTL 推断候选：干净行各 bank 标志为 0；单比特对应 bank correctable=1 并给 errorMask；双比特 uncorrectable=1；新接口合同未确认前不作为独立 oracle。"
    oracle: "BDA-ECC-LINE-FLAGS inferred（RTL 推断）；需取得新接口整线 ECC 标志合同并确认错误注入方式与延迟拍数。"
    completion: "取得独立合同与合法注入路径后补逐 bank 比较；确认前保持 deferred/gap。"
    status: deferred
    reason: "BDA-ECC-LINE-FLAGS inferred：新接口整线 ECC 标志语义/时序与合法错误注入方式未确认。"
  - id: SC-MBIST
    requirement: BDA-MBIST
    stimulus: "待确认合法协议与 sigFromSrams_bore_* 时钟门控后，生产者按 bore_array[4:0]/all 选择单 bank 或全部、驱动 writeen/readen/be[87:0]/addr[8:0]/addr_rd[8:0]/indata[87:0]；消费者采样 boreChildrenBd_bore_ack、boreChildrenBd_bore_outdata[87:0] 及随后功能读端口/整线读回。已执行显式 inferred 特征化（tests/test_mbist_characterization.py）：功能端口 idle、DFT 控制全 0、all=0、单 array 0..31；array0/1 在同一地址 0x5A 以 88-bit 全掩码写读不同数据并核对 ack 成对释放与 outdata 隔离；互补/部分 be 掩码、零掩码、互补地址 0x05A/0x0A5/9-bit 0x15A 与另一地址 0x033 写读并逐位比较 88-bit 行。"
    expected: "待确认 MBIST 范围与协议后定义 88-bit 原始行写掩码/地址/读回与 ack 时序期望；当前不定义合同 expected，不以旧基线 3 拍历史记录作 oracle。inferred 特征化按实际 SRAM RTL 核对：ack=reqReg，addr_rd[7:0] 为行地址，be 与 88-bit 行按位一一映射，F0 驱动后 R2 捕获请求、R3 gated clock 访问 SRAM、R4 捕获 rdataReg、F4 可采样 outdata；仅作可达性与 RTL 一致性核对。"
    oracle: "尚无独立合同；BDA-MBIST open，需接口 owner 确认是否纳入范围、协议、时钟门控与期望时序。inferred 特征化依据来自 SRAMTemplate/array_256x88/MbistPipe RTL，不是合同 oracle。"
    completion: "确认前保持 deferred/gap；确认后补齐合法激励、读回比较与并发边界检查。当前已完成单 array 0..31 的全掩码、部分/互补掩码、零掩码与多地址写读特征化；未覆盖 all=1 广播、selectedOH/activated 等 DFT 模式与功能并发。"
    status: deferred
    reason: "BDA-MBIST open：MBIST 范围、合法协议、时钟门控设置与读回时序未确认；已有 inferred 单 array 全掩码/部分掩码/多地址特征化，不关闭合同。"
  - id: SC-RESET
    requirement: BDA-RESET
    stimulus: "在无在途事务与有在途读写/冲突/ECC 标志状态两种前态下，由环境施加异步高有效 reset 并释放，随后发合法新事务；消费者采样 reset 前后 io_read_<p>_ready、冲突/ECC 标志、输出数据与释放后新事务响应。"
    expected: "复位合同未定义：不能把复位后输出 0/随机当作正确；待接口 owner 确认复位生效沿、流水/标志/数据终态与验证范围后定义 expected。"
    oracle: "尚无独立复位合同；BDA-RESET open（仅记录 RTL 仅清 wen_reg_REG 的观察，不作为正确性依据）。"
    completion: "确认前保持 deferred/gap；确认后补齐空闲/在途前态、复位期间输入保持与释放后新事务比较。"
    status: deferred
    reason: "BDA-RESET open：复位生效沿、流水/冲突/ECC 标志终态与验证范围未确认。"
```

## 5. 观察点、禁止副作用与覆盖关联

- 读端口：观察 `io_read_<p>_ready`、`io_read_resp_<p>_<j>_raw_data[15:0]`、`io_bank_conflict_slow_<p>`、`io_rr_bank_conflict_slow_<p>` 与 ECC 标志；禁止把未接受读当作已接受、禁止读请求改写存储或其它端口输出。
- 写端口：观察写提交后经读端口/readline 读回的数据与 `ready`/冲突信号；禁止 `wmask=0`、`dup valid=0` 的 bank 被改写，禁止写入越过目标 `(bank,way,set)`。
- 整线读：观察 32 bank 输出与 `io_readline_ready`/控制信号；禁止在 `can_go=0&&stall=1` 保持拍改变输出，禁止未确认控制组合被当作已定义。
- 冲突/ECC：观察慢路径标志、`ready` 与读回数据；禁止把 RTL 差异当 oracle，禁止用未初始化行随机值或 MBIST 未确认路径伪造 ECC 错误通过。
- 后续覆盖组计划关联：`bda.read` 对应读端口/bankMask/way/bankBase/bank 槽位；`bda.write` 对应 wmask/dup valid/way/bank 槽位；`bda.line` 对应整线读 way/rmask/can_go/stall 保持；`bda.conflict` 对应 rr 胜者/败者、读线、写读冲突；`bda.ecc` 对应功能数据往返、注入/错误标志可观测性。后续实现 coverage 与 tests 时需加入一致性自检，核对 FG→FC→CK→场景/矩阵 ID、planned 单元与 `ut_check` 单元对应、gap 理由非空；机械对账通过不等于 oracle 或行为全集正确。

## 6. 退出与残余

- 本阶段仅定义场景、结果矩阵、独立 oracle 来源与完成义务；尚未执行任何 DUT 仿真，不填写 PASS/FAIL。
- 后续实现阶段需让全部 `active` 场景在真实原生 DUT 上执行并逐 `planned` 单元比较；当前 `gap` 子项与全部 `deferred` 场景保持未证明，不能计入硬件通过。
- 待确认残余：读响应延迟/未接受保持（BDA-READ-PIPE inferred）、整线读 2-bit way/逐 bank 输出映射（BDA-LINE-IF open）、rr 条件/dup set/年龄表达式（BDA-RR-DISCREPANCY open）、伪错误注入缺失（BDA-ECC-PSEUDO open）、旧 ECC 标志映射（BDA-ECC-FLAGS-LEGACY open）、新读端口/整线 ECC 标志语义与注入路径（BDA-ECC-RD-FLAGS/LINE-FLAGS inferred）、MBIST 范围/协议/时序（BDA-MBIST open）、复位合同（BDA-RESET open）。取得确认后需更新规格、line-map（如涉及原文/来源）、场景矩阵与后续测试。
