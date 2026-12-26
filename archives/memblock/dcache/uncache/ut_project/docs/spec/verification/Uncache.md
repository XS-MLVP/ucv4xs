
# Uncache 验证规格

## 范围、来源与独立预期边界

本规格对应设计规格 `ut_project/docs/spec/design/Uncache.md` 的 10 个 behavior_groups、14 条 requirements 与 14 个 checkpoints，并保持 `kind: verification` 块为唯一结构化来源。当前 `input_inventory.json` 的 `documents` 为空，设计要求全部为 `inferred`，其中 `Q-RESET` 与 `Q-LEGAL` 为 `open`；本文件仅定义计划场景、独立 oracle 设计与完成义务，不填写任何尚未执行的 pass/fail，也不把 `inferred` 候选当作 confirmed 独立合同。

独立预期的来源与适用范围：

- 架构与字段映射：由 LSQ 请求端口 `io_lsq_req_*`、TL A/D 端口、`io_lsq_idResp_*`、`io_lsq_resp_*`、`io_forward_*`、`io_wfi_*`、`io_reriError_*` 的真实端口语义定义输入到输出的期望；不从 DUT 内部条目数组或 live DUT 状态读取答案。
- 协议不变量：接受一次请求对应一次 idResp 与对应条目一次 resp；条目在 inflight/waitSame/waitReturn 期间不重发；合并条目共享 sid 与一次 resp；这些不变量由输入事务历史与接口角色独立建模。
- 候选规则来源：所有规则文字级依据均来自 `ut_project/docs/spec/design/Uncache.md` 的候选要求，basis 为 inferred/open，不是启动时登记的独立输入文档；在取得独立规格前，oracle 仍标 inferred 并保留残余，不宣称 confirmed。
- 身份与粒度：条目号 sid/resp.id 为 4 bit 物理槽号，mid 为 7 bit 请求身份；预期以输入侧建立的条目分配/合并关系与逐字节坐标为准，不从返回标签反推身份。

## 事务类别、合法历史与响应结果域矩阵

下表为类别与适用结果域的规划矩阵；`planned` 表示计划而非 PASS，`gap`、`out-of-domain` 均给出依据与承接方，`na` 仅用于有依据的不适用项。

| 行为族/事务类别 | 正常完成 | 背压、边界或冲突 | 错误或异常结果域 | 排空、复位或域外 |
|---|---|---|---|---|
| G-SCOPE 身份范围 | planned：S-DUT-IDENTITY 静态核对 | na：无动态输入，静态核对无需背压 | na：无响应字段 | na：身份来源缺失以 inferred 残余登记 |
| G-BUFFER 接收、合并与 ID | planned：S-ACCEPT-SINGLE、S-IDRESP-ALLOC-MERGE、S-MERGE-COMPAT | planned：S-ACCEPT-SKID-BACKPRESSURE、S-ACCEPT-CONFLICT-REJECT、S-MERGE-INCOMPATIBLE、S-MERGE-BUSY-ALLOC-WAITSAME | gap：S-IDRESP-NC-GAP（OBS-IDRESP-NC） | planned：S-FLUSH-EXPLICIT；域外见 S-LEGAL-OOD-ISOLATED |
| G-ISSUE 发出与在途 | planned：S-ISSUE-FIELDS、S-OUTSTANDING-SERIAL、S-OUTSTANDING-CONCURRENT | planned：S-ISSUE-SAME-BLOCK-WAIT、S-ISSUE-STATE-EXCLUDE | na：TL A 仅承载 Get/Put | gap：S-TLRESP-OOD-SOURCE、S-LEGAL-BOUNDARY |
| G-RESP 响应接收与返回 | planned：S-TLRESP-DATA-NORMAL、S-TLRESP-WAITSAME-CLEAR、S-LSQRESP-ORDER-BACKPRESSURE、S-LSQRESP-REUSE | planned：S-LSQRESP-ORDER-BACKPRESSURE 中 ready=0 保持 | planned/gap：S-TLRESP-ERRORS、S-LSQRESP-FIELDS-GAP（未导出字段） | gap：S-TLRESP-ERRORS 的合法域待 Q-LEGAL；非在途 source 见 S-TLRESP-OOD-SOURCE |
| G-FLUSH 排空与 empty | planned：S-FLUSH-EXPLICIT、S-FLUSH-TAG-MISMATCH | planned：排空期间 req_ready 门控与已接受请求结清 | na：排空无独立错误响应端口 | gap：在途取消边界依赖 Q-RESET open，见 S-RESET-INFLIGHT |
| G-FORWARD 数据前递 | planned：S-FORWARD-HIT-PARTIAL、S-FORWARD-MISS | planned：S-FORWARD-CROSS-MASK、S-FORWARD-S1KILL | planned：S-FORWARD-TAG-MISMATCH（matchInvalid 并触发排空） | gap：s1Kill 与 loadunit 时序合法域待 Q-LEGAL |
| G-WFI 安全指示 | planned：S-WFI-IDLE、S-WFI-RELEASE | planned：S-WFI-PENDING 的未结清阻断 | na：WFI 无错误结果域端口 | na：父级 WFI 顶层控制由父级承接 |
| G-ERROR RERI 报告 | planned：S-RERI-STORE-ERROR | planned：S-RERI-NO-EVENT 的正常对照 | planned：denied/corrupt/corrupt+denied 真值表 | na：RERI 消费者处理与全局优先级由父级承接 |
| G-RESET 复位行为 | gap：S-RESET-IDLE（Q-RESET open） | gap：S-RESET-REQVALID（复位期 req.valid 前提未确认） | na：复位无独立错误结果域 | gap：S-RESET-INFLIGHT（在途取消语义未确认） |
| G-LEGAL 合法输入域 | gap：S-LEGAL-BOUNDARY（生产者合同缺失） | gap：边界样本仅隔离观察 | na：本层不定义错误结果域 | out-of-domain：S-LEGAL-OOD-ISOLATED、S-TLRESP-OOD-SOURCE |

## 定向与抽样策略（大空间不展开全笛卡尔积）

完整输入空间较大，以下维度采用定向边界 + 关键交叉 + 代表性抽样，不要求穷举；每个未抽样维度注明理由与残余：

- mask 空间（8 字节块）：合法域候选限定为连续对齐并集集合（popcount=1 或 0x03/0x0C/0x30/0xC0/0x0F/0xF0/0xFF），不枚举 255 个非空 mask；定向覆盖单字节、低/高半、全字节、相邻合并与非法非连续样本 0x05。
- 合并维度交叉：同块/不同块、cmd(load/store)、nc(0/1)、memBackTypeMM(0/1)、旧条目 free/inflight/waitReturn/waitSame、同拍 D 源/本拍发送。采用单因素与高风险交叉（合并兼容、属性不兼容、忙碌分配 waitSame、不同块独立），不对 6 维全组合展开。
- 地址与条目号：paddr/vaddr 取 0、低端、跨 8 字节/16 字节边界及高位非零代表值；mid 取 0、1、最大值及重用值；4 bit 条目号通过分配/释放覆盖低号/高号复用，不遍历全 128 mid 与全地址空间。
- 响应延迟与顺序：outstanding 响应采用顺序、逆序、混合时延、同拍冲突的代表性序列；D 响应按 source 归属；不对任意延迟排列穷举。forward 三端口逻辑同构，端口 0 做完整定向边界，端口 1/2 做独立性代表样本。
- 错误结果域：D 的 denied/corrupt 四种组合与 load/store 交叉定向覆盖（2x4 小表全枚举）；RERI 只由 store 异常触发，load 与正常响应作为负对照。
- 复位、合法域与观察缺口：不扩张激励，不把域外输入纳入功能反例；S-RESET-*、S-LEGAL-BOUNDARY、S-IDRESP-NC-GAP、S-LSQRESP-FIELDS-GAP 保持 gap/deferred，待独立合同与观察路径补齐。

## 未分类项与残余范围

- 10 个 behavior_groups 与 14 条 requirements 均已由场景或显式处置承接，无“其他”兜底类别；未展开的输入维度仅在上述抽样说明中登记，不当作通过。
- 未证明项：Q-DUT-IDENTITY 的依据为 inferred（独立文档未登记）；Q-RESET 的复位作用域/在途取消/复位期 req.valid 前提为 open；Q-LEGAL 的生产者合法域为 open；OBS-IDRESP-NC 与 OBS-RESP-FIELDS 为观察缺口；OBS-IS2LQ 编码等价性与 OBS-RESET-PAYLOAD 初值覆盖面仍待确认。
- 父级承接：RERI 消费、WFI 顶层控制、flush 全局重定向、TL 下游响应合法性、loadunit 消费时序与 difftest 事件不由本层证明。

```yaml
kind: verification
dut: Uncache
behavior_matrix:
  - scenario: S-DUT-IDENTITY
    outcome: 身份、顶层、绑定样本、RTL 指纹与登记入口静态核对一致
    status: planned
  - scenario: S-ACCEPT-SINGLE
    outcome: 单笔合法请求接受一次，下一拍一次 idResp，对应条目最终一次 resp
    status: planned
  - scenario: S-ACCEPT-SKID-BACKPRESSURE
    outcome: skid 占用或排空时 ready 门控，背压下不丢失、不重复接受
    status: planned
  - scenario: S-ACCEPT-CONFLICT-REJECT
    outcome: 同块不可合并请求不被误接，不同块/可合并请求正常接受
    status: planned
  - scenario: S-MERGE-COMPAT
    outcome: 可合并同块部分字节请求合并为单一条目、一次 A 发出与一次 resp
    status: planned
  - scenario: S-MERGE-INCOMPATIBLE
    outcome: 属性或并集不合法不误合并，不同块分配独立条目
    status: planned
  - scenario: S-MERGE-BUSY-ALLOC-WAITSAME
    outcome: 旧条目忙碌时分配新条目并 waitSame，首响应前不提前发出
    status: planned
  - scenario: S-IDRESP-ALLOC-MERGE
    outcome: 每个被接受请求一次 idResp，mid/sid/is2lq 与条目 resp 对应
    status: planned
  - scenario: S-IDRESP-NC-GAP
    outcome: idResp.nc 字段无法从生成 RTL 端口观察，保持未证明
    status: gap
    reason: "OBS-IDRESP-NC：生成 RTL 未导出 idResp.nc；缺少独立消费者合同与观察路径，关闭条件为 LSQ 接口负责人确认字段是否被消费并新增观察或确认不适用。"
  - scenario: S-ISSUE-FIELDS
    outcome: 可发送条目经 TL A 发出一次且 opcode/size/address/mask/data/user/source 正确
    status: planned
  - scenario: S-ISSUE-SAME-BLOCK-WAIT
    outcome: 同块后续条目在首响应前保持 waitSame 不发出，D 响应后解除
    status: planned
  - scenario: S-ISSUE-STATE-EXCLUDE
    outcome: inflight/waitSame/waitReturn 条目不得重发 A，可发送条目按优先序发出
    status: planned
  - scenario: S-OUTSTANDING-SERIAL
    outcome: enableOutstanding=0 时任意时刻至多一笔在途，响应后才发下一笔
    status: planned
  - scenario: S-OUTSTANDING-CONCURRENT
    outcome: enableOutstanding=1 时多笔在途且 D 按 source 正确归属、无丢失重复串扰
    status: planned
  - scenario: S-TLRESP-DATA-NORMAL
    outcome: load 响应更新 data，store 保持自身数据，error/nderr=0 且条目转 waitReturn
    status: planned
  - scenario: S-TLRESP-ERRORS
    outcome: denied 置 nderr、corrupt 且非 denied 置 derr、组合按 denied 优先
    status: planned
  - scenario: S-TLRESP-WAITSAME-CLEAR
    outcome: A 的 D 响应清除同块有效条目的 waitSame 后该条目可发出一次
    status: planned
  - scenario: S-TLRESP-OOD-SOURCE
    outcome: 非在途 source 的 D 响应属域外，不作正确性反例
    status: out-of-domain
    reason: "Q-LEGAL open：非在途 source 的 D 响应不满足候选合法域，需下游内存/LSQ 接口负责人确认合法响应 source 对应关系；由生产者合同承接。"
  - scenario: S-LSQRESP-ORDER-BACKPRESSURE
    outcome: waitReturn 条目按优先规则返回，ready=0 保持 valid/bits，逐条目恰好一次
    status: planned
  - scenario: S-LSQRESP-REUSE
    outcome: resp 握手释放后条目可复用且 flush_empty 条件与占用一致，无额外响应
    status: planned
  - scenario: S-LSQRESP-FIELDS-GAP
    outcome: resp 未导出字段 nc/miss/replay/tag_error 无法动态比较，保持未证明
    status: gap
    reason: "OBS-RESP-FIELDS：生成 RTL 未导出 nc/miss/replay/tag_error；缺少独立消费者合同与观察路径，关闭条件为 LSQ 接口负责人确认字段是否参与判定并新增可观察通道。"
  - scenario: S-FLUSH-EXPLICIT
    outcome: io_flush_valid 停止新输入、结清已接受条目并按 empty 条件解除
    status: planned
  - scenario: S-FLUSH-TAG-MISMATCH
    outcome: forward tag mismatch 在缓冲非空时置 matchInvalid 并触发排空
    status: planned
  - scenario: S-FORWARD-HIT-PARTIAL
    outcome: 命中 store 的 16 字节 mask/data 按 paddr 移位合并正确且 matchInvalid=0
    status: planned
  - scenario: S-FORWARD-MISS
    outcome: 无匹配 store 时不输出虚假命中数据、matchInvalid=0 且不排空
    status: planned
  - scenario: S-FORWARD-TAG-MISMATCH
    outcome: vaddr/paddr 标签不匹配置 matchInvalid、不输出错配命中的数据并触发排空
    status: planned
  - scenario: S-FORWARD-S1KILL
    outcome: s1Kill 抑制 forward 输出与 matchInvalid，成对非 kill 样本正常
    status: planned
  - scenario: S-FORWARD-CROSS-MASK
    outcome: 跨 8/16 字节窗口边界的 mask/data 移位逐字节正确、无错位或丢失
    status: planned
  - scenario: S-WFI-IDLE
    outcome: 空闲且 wfiReq=1 时 wfiSafe 经一拍寄存置 1，无 A/D/resp 副作用
    status: planned
  - scenario: S-WFI-PENDING
    outcome: 存在未完成内存事务时 wfiSafe=0，全部结清后按一拍延迟置 1
    status: planned
  - scenario: S-WFI-RELEASE
    outcome: wfiReq 拉低后 wfiSafe 按寄存延迟清除，重新请求后再次置位
    status: planned
  - scenario: S-RERI-STORE-ERROR
    outcome: store 异常 D 同拍 io_reriError_valid 且 paddr/severity/source 正确
    status: planned
  - scenario: S-RERI-NO-EVENT
    outcome: 正常 store 与任何 load 响应不产生 io_reriError_valid
    status: planned
  - scenario: S-RESET-IDLE
    outcome: 空闲复位清除已确认状态位并释放后可受理新请求，但复位合同未确认
    status: gap
    reason: "Q-RESET open：缺少独立复位合同（异步生效/释放相位、无复位 payload 初值、释放后首拍受理条件未确认），由设计/接口负责人提供合同后补齐。"
  - scenario: S-RESET-INFLIGHT
    outcome: 在途请求复位取消或保留语义未确认，不计通过
    status: gap
    reason: "Q-RESET open：在途/已接受请求的复位取消语义与复位生效/释放时序未确认，由设计/接口负责人提供独立复位合同。"
  - scenario: S-RESET-REQVALID
    outcome: 复位期 req.valid 是否允许及无复位寄存器写入边界未确认
    status: gap
    reason: "Q-RESET/Q-LEGAL open：复位期间 io_lsq_req_valid 合法前提与无复位 entries/idResp 寄存器写入边界未确认，由 LSQ/设计负责人确认合法域。"
  - scenario: S-LEGAL-BOUNDARY
    outcome: 候选合法域边界仅登记假设，缺生产者合同无法给确定结论
    status: gap
    reason: "Q-LEGAL open：LSQ 合法 cmd/mask/地址与保持协议、TL 下游 D 响应单拍/source 约束、loadunit forward 时序合同缺失，由各接口负责人确认后逐条核对。"
  - scenario: S-LEGAL-OOD-ISOLATED
    outcome: 候选合法域之外的输入仅隔离观察，不作功能反例
    status: out-of-domain
    reason: "Q-LEGAL open：非 XRD/XWR cmd、非连续对齐 mask、非在途 source 响应、复位期 req.valid=1 在生产者合同确认前属于域外，由 LSQ/TL/loadunit 接口合同承接。"
scenarios:
  - id: S-DUT-IDENTITY
    requirement: Q-DUT-IDENTITY
    stimulus: "无动态事务输入；静态核对 UTProject(action=inspect) 返回、ut_project/results/input_inventory.json、workspace 的 Uncache/design__uncache.md 切分与硬件绑定章节以及 RTL 文件指纹。"
    expected: "DUT 名为 Uncache、顶层模块 Uncache、逻辑身份 dcache/uncache、实例样本 XSTop.core_with_l2.core.memBlock.inner_uncache、绑定样本与 Uncache/design__uncache.md 和 input_inventory.json 一致；Uncache/Uncache.scala、Uncache/Uncache.sv、Uncache/skidBufferConnect_1.sv 的 SHA-256 与盘点一致；环境入口 env/__init__.py 与测试入口 tests 已登记。"
    oracle: "UTProject(action=inspect) 结果与 ut_project/results/input_inventory.json 的 rtl/environment/tests 字段，以及启动时提供且未变化的 Uncache/design__uncache.md；注意 input_inventory.json 的 documents 为空，故身份来源保持 inferred，不宣称 confirmed 独立合同。"
    completion: "静态身份、顶层、绑定样本、入口与 RTL 指纹逐项核对并有来源路径记录；不涉及仿真，不产生动态 pass/fail。"
    status: active
  - id: S-ACCEPT-SINGLE
    requirement: Q-REQ-ACCEPT
    stimulus: "复位释放后，作为上游 LSQ 接口角色的生产者驱动 io_lsq_req_valid=1，并在 io_lsq_req_bits_cmd/addr/vaddr/data/mask/id/nc/memBackTypeMM 上送一笔候选合法域内的请求且保持字段稳定，直到某个时钟上升沿 io_lsq_req_valid && io_lsq_req_ready 成立；随后停止新请求并把 io_lsq_resp_ready 置 1，下游 TL 接口模型提供合法 D 响应。"
    expected: "该上升沿记为一次接受；下一拍 io_lsq_idResp_valid 产生且仅产生一次，bits_mid 等于请求 id，bits_sid 为分配条目号且与后续 io_lsq_resp_bits_id 相同，bits_is2lq=(cmd!=XWR)；条目经 auto_client_out_a_valid && auto_client_out_a_ready 发出一次，收到对应 D 后经 io_lsq_resp_valid && io_lsq_resp_ready 返回一次 data/id/is2lq/error/nderr；无额外 idResp/resp。"
    oracle: "独立输入事务与条目记录表（由输入历史建立身份、条目号与一次返回义务），加上接口字段映射；规则来源为 design/Uncache.md 的 Q-REQ-ACCEPT/Q-REQ-IDRESP/Q-LSQ-RESP 候选合同（inferred），不读取 DUT 内部状态作为答案。"
    completion: "被接受请求数、idResp 计数与该条目 resp 计数各为 1；逐字段与独立记录一致；全部结清后有限观察窗口内无额外 idResp/resp 或预期外 A 发出。"
    status: active
  - id: S-ACCEPT-SKID-BACKPRESSURE
    requirement: Q-REQ-ACCEPT
    stimulus: "先使 16 条目全部有效（或使 e0 因同块冲突/排空门控暂不能接受），再由 LSQ 接口角色连续两拍在 io_lsq_req_valid=1 送两笔合法请求并保持各自字段；第一笔在 io_lsq_req_ready=1 的上升沿被接受进入 skid 后，第二笔在 io_lsq_req_ready=0 期间保持 valid 与字段不变，直到条目释放或门控解除后 ready 恢复。"
    expected: "io_lsq_req_ready 在 skid 占用或 flush/drain 停止输入期间组合为低；只有 io_lsq_req_valid && io_lsq_req_ready 的上升沿计为 LSQ 接受；未被接受的第二笔不产生 idResp/resp 或状态副作用；已进入 skid 的第一笔在后续 e0 接受时各产生一次 idResp 与对应条目 resp；16 项满时在 io_lsq_resp 握手释放条目前不分配新条目。"
    oracle: "独立接受/暂存/条目占用模型（skid 容量 1、条目容量 16），按握手沿记录接受历史并检查未接受请求无副作用；规则来源为 Q-REQ-ACCEPT 候选合同（inferred）。"
    completion: "两笔请求的接受状态逐身份对账，无丢失或重复接受；所有已进入 skid/条目的请求在有限窗口内结清；ready 门控与实际接受事件逐拍一致。"
    status: active
  - id: S-ACCEPT-CONFLICT-REJECT
    requirement: Q-REQ-ACCEPT
    stimulus: "先由 LSQ 建立同块且不可合并的有效条目（如处于 inflight/waitReturn 或属性不同），再由 LSQ 送同块另一笔请求并保持；另送一笔不同 paddr/vaddr 块的合法请求作为对照；在释放冲突条目或等待其排空后再重送被拒请求。"
    expected: "同块不可合并时该请求不被 e0 接受（不产生 idResp，保持在 skid/端口直到可处理或被拒绝），已有条目字段与状态不被修改；不同块且有可用条目时分配新条目并接受；冲突解除后重送的同请求可被接受且 id 与 sid 对账正确。"
    oracle: "独立条目占用与合并判定模型（按 paddr/vaddr 块、cmd、nc、MM、旧条目状态计算可接受性），来源为 Q-REQ-ACCEPT/Q-REQ-MERGE 候选合同（inferred）。"
    completion: "被拒绝请求无 idResp/resp 副作用；已有条目不被改写；对照请求与重送请求各有一次 idResp 与条目 resp；所有已接受请求结清且无额外响应。"
    status: active
  - id: S-MERGE-COMPAT
    requirement: Q-REQ-MERGE
    stimulus: "先由 LSQ 送一条部分 mask 的 load 或 store 合法请求形成有效条目（旧条目非 inflight/waitReturn、非本拍发送、非同拍 D 源），再送同 8 字节 paddr 与 vaddr 块、同 cmd、双方 nc=1、同 memBackTypeMM、且双方 mask 并集属于候选连续对齐集合（如 0x01+0x02=0x03、0x0F+0xF0=0xFF）的第二笔部分字节请求；覆盖 load 与 store 两种 cmd 及不同的新数据字节值。"
    expected: "第二笔请求合并到旧条目而不分配新条目；TL A 对合并结果只发出一次，auto_client_out_a_bits_mask 等于并集 mask，data 逐字节由新请求覆盖其 mask 字节、其余字节保持旧值，address 低位对齐到并集 mask 最低置位；两笔请求共享同一 sid，并共享该条目的一次 io_lsq_resp 返回。"
    oracle: "独立字节级 mask/data 合并模型与条目历史模型（由输入请求的 paddr/vaddr 块、cmd、nc、memBackTypeMM 与 mask 并集规则计算期望，独立于 DUT 内部 entries），规则来源为 Q-REQ-MERGE 候选合同（inferred）；用错误算法（例如只取旧 mask 或整字覆盖）可产生可区分差异。"
    completion: "A 发出次数为 1、resp 返回次数为 1；合并后的 mask/data/address 与独立模型逐字节一致；两笔请求各一次 idResp 且 sid 相同；无额外 A/resp。"
    status: active
  - id: S-MERGE-INCOMPATIBLE
    requirement: Q-REQ-MERGE
    stimulus: "对同块有效旧条目分别构造不可合并条件：同块不同 cmd（load 与 store）、nc 不一致、memBackTypeMM 不同、mask 并集非连续对齐（如 0x05）或不在受限 popcount 集合；另送与旧条目不同 paddr/vaddr 块的合法请求；每类请求保持到握手或可判定拒绝。"
    expected: "同块但属性或 mask 并集不满足合并条件时不得误合并：旧条目保持原 mask/data/address 不被新请求覆盖；若旧条目可接受独立条目且无冲突则分配新条目并各自发出一次 A 与返回一次 resp，若同块不可合并则拒绝且无 idResp/状态副作用；不同块请求必须分配新条目并独立返回，A 次数与条目一一对应。"
    oracle: "独立合并判定模型（合并仅当同块、同 cmd、双方 nc=1、同 memBackTypeMM、mask 并集合法且旧条目可合并等全部条件成立）与逐条目记录，来源为 Q-REQ-MERGE 候选合同（inferred）。"
    completion: "独立模型中应合并的组合为 0、应分配/拒绝的组合按预期执行；旧条目字段保持不变；每个被接受请求有 idResp 与对应条目 resp；无跨块或属性不兼容的 A 合并。"
    status: active
  - id: S-MERGE-BUSY-ALLOC-WAITSAME
    requirement: Q-REQ-MERGE
    stimulus: "先由 LSQ 建立同块旧条目，并使其处于 inflight、waitReturn、或恰在本拍被 TL A 发送、或作为同拍 D 响应 source；随后送同块且其余合并属性满足的新请求；下游 TL 接口模型控制 D 响应时延与顺序。"
    expected: "忙碌或同拍竞争旧条目不可被合并：新请求分配新条目并置 waitSame，在新条目 waitSame 期间不发出 A，直到旧条目的 D 响应拍清除同块有效条目的 waitSame；旧条目 mask/data/响应不受新请求影响；旧、新条目各自一次 A 发出与一次 resp，idResp 的 sid 分别对应各自条目。"
    oracle: "独立条目状态与同拍优先级模型（区分 free/inflight/waitReturn/waitSame、同拍 D 源与 A 发送），依据 Q-REQ-MERGE/Q-TL-ISSUE 候选合同（inferred）；用错误模型（允许合并忙碌条目）可区分 A 次数与数据后果。"
    completion: "旧条目在自身 D 响应前不被修改或重发；新条目在 waitSame 清除后恰好发出一次；两笔请求的 idResp/sid 与各自 resp 对账；有限窗口内无额外响应。"
    status: active
  - id: S-IDRESP-ALLOC-MERGE
    requirement: Q-REQ-IDRESP
    stimulus: "由 LSQ 连续多拍送多笔不同 mid、不同地址块、同时包含 load 与 store 的合法请求，保持每笔 valid/字段直到握手；其中安排至少一条可与已有条目合并的请求与多个新分配条目，使 idResp 的 sid 覆盖新分配与合并两种来源；下游 TL 模型提供合法 D 响应。"
    expected: "每个被 e0 接受的请求在下一拍产生恰好一次 io_lsq_idResp_valid 单拍脉冲，bits_mid 等于该请求 id，bits_sid 等于分配或合并条目号，bits_is2lq=(cmd!=XWR)；被合并的多个请求共享同一 sid，且对应 io_lsq_resp_bits_id 等于该 sid；未接受请求不产生 idResp；无 ready 握手，idResp 不延迟多拍或重复。"
    oracle: "独立输入事务到条目号/合并关系的映射表与字段映射，依据 Q-REQ-IDRESP 候选合同（inferred）；与后续条目 resp 的 id 交叉核对；不读取 DUT 内部 idResp 寄存器作为答案。"
    completion: "被接受请求数等于 idResp 次数；逐 request 的 mid/sid/is2lq 与独立映射一致；每条目 resp.id 与对应 sid 对应；无未匹配或重复 idResp；nc 分支另按 S-IDRESP-NC-GAP 保持 gap。"
    status: active
  - id: S-IDRESP-NC-GAP
    requirement: Q-REQ-IDRESP
    stimulus: "采用与 S-IDRESP-ALLOC-MERGE 相同的合法请求序列，其中请求 io_lsq_req_bits_nc 覆盖 0 与 1 两种取值；尝试在 io_lsq_idResp 端口观察与请求 nc 对应的字段。"
    expected: "设计合同要求 idResp.nc 等于请求 nc，但生成 RTL 未导出 io_lsq_idResp_bits_nc，本层无法动态观察该字段，因此不能判定正确或错误。"
    oracle: "Q-REQ-IDRESP 对 nc 的声明仅为候选合同；观察缺口记录为 OBS-IDRESP-NC，缺少 LSQ idResp 消费者合同与可观察通道，不能以 RTL 形状反推期望。"
    completion: "需 LSQ 接口负责人确认 idResp.nc 是否被消费；若消费则增加可观察端口/通道后补测，若不消费则明确标 na 并记录依据；在此之前保持 deferred/gap，不计通过。"
    status: deferred
    reason: "OBS-IDRESP-NC：生成 RTL 未导出 io_lsq_idResp_bits_nc，且缺少独立消费者合同与观察路径；关闭条件为确认字段语义并新增观察或确认不适用，承接方 LSQ 接口负责人。"
  - id: S-ISSUE-FIELDS
    requirement: Q-TL-ISSUE
    stimulus: "复位释放后由 LSQ 送单笔 load 与单笔 store 合法请求，覆盖不同 mask popcount（单字节、半字、全字）与 NC/MM 四种 user 组合，分别在 io_enableOutstanding=0 与 1 下运行；在 auto_client_out_a_ready 上施加背压后放行，并让请求在 io_lsq_req_* 握手接受后进入条目。"
    expected: "对每个可发送有效条目，在某个时钟上升沿 auto_client_out_a_valid && auto_client_out_a_ready 恰好发出一次：load 对应 bits_opcode=Get、store 对应 Put；size/address/mask/data 由条目请求属性与逐字节坐标决定，address 为对齐块地址；bits_source 为条目号且后续 D 响应 source 与之对应；bits_user_memPageType_NC 与 bits_user_memBackType_MM 等于请求属性；ready=0 时 valid 与全部 A bits 保持稳定；处于 inflight/waitSame/waitReturn 的条目不得重发。"
    oracle: "独立请求生成模型（从输入请求的 cmd/mask/data/addr/vaddr/nc/MM 与条目号推导 A 字段），依据 Q-TL-ISSUE 候选合同（inferred）；不使用 DUT 内部 entries 数组作为答案。"
    completion: "每个可发送条目恰好发出一次，A 握手字段与独立模型逐字段一致；A 发出 source 集合与合法 D 响应 source 集合一一对应；有限窗口内无额外 A 请求；背压期间字段稳定。"
    status: active
  - id: S-ISSUE-SAME-BLOCK-WAIT
    requirement: Q-TL-ISSUE
    stimulus: "由 LSQ 送同块首个请求 A 与不同块请求 C，并使 A 的条目可发送且被 TL A 接受；再安排同块另一有效条目 B（如旧条目忙碌导致新分配并置 waitSame），在 A 的 D 响应返回前持续保持 auto_client_out_a_ready=1 观察 A 通道，随后由 D 接口模型在合法时延返回 A 的响应（source 对应 A），再放行 B。"
    expected: "在 A 的 D 响应拍之前，同块有效非 waitReturn 条目 B 保持 waitSame 且 auto_client_out_a 不为 B 发出请求；A 的 D 响应拍清除同块有效条目的 waitSame 后，B 在后续拍变为可发送并恰好发出一次 A 请求且字段独立正确；不同块条目 C 的发出不受 B 的同块等待阻塞（仅受 outstanding 模式限制）。"
    oracle: "独立同块等待与状态机模型（按地址块维护已发出/等待条目的依赖），依据 Q-TL-ISSUE/Q-TL-RESP 候选合同（inferred）；成对检查 B 在首响应前后 A 发出次数差异。"
    completion: "B 在 A 响应前的 A 发出次数为 0，响应后恰好为 1 且结清；A、B、C 各自 resp 一次；无死锁或额外 A 发出。"
    status: active
  - id: S-ISSUE-STATE-EXCLUDE
    requirement: Q-TL-ISSUE
    stimulus: "构造已发出 inflight 但未收到 D 响应的条目、已收到 D 响应处于 waitReturn 且 io_lsq_resp_ready=0 的条目、waitSame 条目，并在此窗口持续保持 auto_client_out_a_ready=1 观察 A 通道；同时提供一个独立可发送条目 D 作为正对照。"
    expected: "inflight、waitSame、waitReturn 条目均不产生新的 auto_client_out_a 发出；仅可发送条目 D 按优先顺序发出一次；waitReturn 在 io_lsq_resp_valid && io_lsq_resp_ready 握手释放前不被重发；A valid 期间字段稳定。"
    oracle: "独立条目状态排除与优先选择模型（从输入请求、A/D 握手历史推导可发送集合），依据 Q-TL-ISSUE 候选合同（inferred）。"
    completion: "观察窗口内每个受排除状态的条目重复 A 发出次数为 0；正对照 D 恰好发出一次并结清；后续 D/resp 事件与状态转移对账一致。"
    status: active
  - id: S-OUTSTANDING-SERIAL
    requirement: Q-OUTSTANDING
    stimulus: "设 io_enableOutstanding=0；由 LSQ 连续送至少三笔不同块合法请求并保持握手，auto_client_out_a_ready=1；作为下游 TL 接口模型的 D 端按合法时延与单拍约束返回 auto_client_out_d_valid=1（d_ready 固定视为 1），source 对应已发出的条目，期间可改变响应时延与返回顺序。"
    expected: "串行模式下任意时刻在途 A 请求数不超过 1；第一笔 D 响应并完成条目结清前不发出第二笔 A、不提前通过 io_lsq_resp 返回；后续请求按串行状态机依次完成；条目 uState 随 A 握手、D 响应与 LSQ 返回推进；所有请求完成后在途计数为 0。若 RTL 在串行模式提前发出第二笔或提前 resp，独立模型给出可检查差异。"
    oracle: "独立串行在途计数与状态机参考模型（由输入请求历史与 D 响应事件驱动），依据 Q-OUTSTANDING 候选合同（inferred）；不读取 DUT 内部 uState。"
    completion: "所有已接受请求各有一次 D 响应归属与一次 LSQ resp；A 在途计数最大值为 1；无丢失、重复或跨条目错序归属；运行结束在途计数为 0 且有限窗口无额外请求/响应。"
    status: active
  - id: S-OUTSTANDING-CONCURRENT
    requirement: Q-OUTSTANDING
    stimulus: "设 io_enableOutstanding=1；由 LSQ 连续送至少四笔不同块合法请求（load/store 混合）；auto_client_out_a_ready=1；D 接口模型按不同时延与顺序返回响应，每拍至多一个合法响应且 source 匹配当前已发出的在途条目。"
    expected: "允许多笔 A 请求同时在途；每个 D 响应按 source 归属对应条目并产生对应 io_lsq_resp 结果；允许按完成或优先规则返回而不强制 D 顺序，但每条目恰好一次 resp，其 data/id/error/nderr 与该条目自身响应匹配；在途计数随 A/D 事件增减并最终回零；不存在跨 source 的数据或错误位串扰。"
    oracle: "独立多 outstanding 记录模型（按 source 维护条目身份、load data 与错误位）与 Q-OUTSTANDING/Q-TL-RESP 候选合同（inferred）；用错误算法（按 D 顺序而非 source 归属）可被乱序响应区分。"
    completion: "已发出 source 与 D 响应 source 一一对应；所有已接受请求逐条目 resp 对账且各一次；在途计数归零；有限窗口内无额外 A/D/resp。"
    status: active
  - id: S-TLRESP-DATA-NORMAL
    requirement: Q-TL-RESP
    stimulus: "对已发出的一笔 load 请求与一笔 store 请求，由下游 TL 接口模型在 auto_client_out_d_valid=1 的上升沿分别返回正常 D 响应（denied=0、corrupt=0，source 对应各自条目）；load 响应 data 装入特征字节 pattern_a，store 响应 data 装入不同特征 pattern_b；同时把 io_lsq_resp_ready 置 1。"
    expected: "load 条目收到 D 后以 D.data 更新数据，后续 io_lsq_resp_bits_data 等于 pattern_a；store 条目不被 load 规则覆盖，其 io_lsq_resp_bits_data 保持条目自身数据（与独立模型一致，不因 D.data 改写），error=0、nderr=0；两个条目均由 inflight 转 waitReturn 并随后各返回一次 LSQ resp；状态后果在后续 resp 可见。"
    oracle: "独立 D 响应与条目数据模型（仅 load 更新 data，store 保留自身数据；正常响应无错误标志），依据 Q-TL-RESP 候选合同（inferred）；以不同 pattern 区分是否错误套用 load 更新规则。"
    completion: "每个已发出请求恰好一次 D 响应归属；后续 resp.data/error/nderr 逐项与独立模型一致；条目释放后无额外响应。"
    status: active
  - id: S-TLRESP-ERRORS
    requirement: Q-TL-RESP
    stimulus: "对已发出的 load 与 store 请求，由 D 接口模型按 source 分别返回四种单拍组合：denied=1/corrupt=0、denied=0/corrupt=1、denied=1/corrupt=1、denied=0/corrupt=0；每笔 source 对应在途条目，抖动 data 值与错误位无关。"
    expected: "按 source 更新条目：denied=1 置 nderr=1；corrupt=1 且 denied=0 置 derr(error)=1、nderr=0；denied=1 且 corrupt=1 时 nderr=1、error=0（denied 优先，corrupt 不置 derr）；正常响应 error=0、nderr=0；inflight 转 waitReturn；后续 io_lsq_resp_bits_error/nderr 呈现对应值，且错误标志不串扰其他条目。"
    oracle: "独立错误真值表（按 denied/corrupt 优先级规则）与按 source 归属的在途记录，依据 Q-TL-RESP 候选合同（inferred）；错误算法（corrupt 无条件置 derr 或 denied/corrupt 同时置位）可被组合样本区分。"
    completion: "每种组合的每个已发出请求恰好一次 D 响应与一次后续 resp；error/nderr 与真值表逐项一致；无标志串扰、无丢失或重复响应；有限窗口无额外事件。"
    status: active
  - id: S-TLRESP-WAITSAME-CLEAR
    requirement: Q-TL-RESP
    stimulus: "建立同块首个 inflight 条目 A 与同块等待条目 B（因 A 忙碌而分配并置 waitSame），另建立不同块条目 C；由 D 接口模型对 A 返回单拍 D 响应（source=A，denied/corrupt 取正常或异常代表组合之一），持续观察 auto_client_out_a 与后续条目发出。"
    expected: "A 的 D 响应拍将 A 状态由 inflight 转为 waitReturn 并清除同块有效条目 B 的 waitSame；B 在后续拍变为可发送并恰好发出一次 A 请求（source=B）；A 与 B 各自后续 resp 一次；C 的状态与响应不受 B 的等待清除影响；被改为 waitReturn 的 A 不会在 resp 握手释放前重发。"
    oracle: "独立同块等待清除模型（按 8 字节地址块匹配有效非 waitReturn 条目，仅在 D 响应拍清除 waitSame），依据 Q-TL-RESP/Q-TL-ISSUE 候选合同（inferred）。"
    completion: "B 的 A 发出从 0 变为 1 且仅发生在 A 的 D 响应拍之后；A、B、C 全部条目 resp 各一次；无状态残留或额外请求。"
    status: active
  - id: S-TLRESP-OOD-SOURCE
    requirement: Q-TL-RESP
    stimulus: "在不存在对应在途条目（空闲或该 source 条目已结清）时，由下游 D 接口角色向 auto_client_out_d_valid 送入一个 source 不属于当前已发出条目集合的单拍响应；随后回到合法流继续观察是否产生额外副作用。"
    expected: "候选合法域未定义该输入的正确响应；Q-LEGAL open，非在途 source 响应属于域外，不能把其被忽略、被接受或是否改变条目状态当作 RTL 功能反例或通过依据。"
    oracle: "无独立合法响应域合同；仅记录隔离观察与假设，不建立 pass/fail 期望。"
    completion: "记录该域外样本的观察与合法域待确认项；待下游内存/LSQ 接口负责人明确合法 D 响应集合后再决定分类，本阶段保持 out-of-domain。"
    status: out-of-domain
    reason: "Q-LEGAL open：非在途 source 的 D 响应不在候选合法域内；需下游内存/LSQ 接口负责人确认合法响应对应关系，由生产者合同承接。"
  - id: S-LSQRESP-ORDER-BACKPRESSURE
    requirement: Q-LSQ-RESP
    stimulus: "通过已接受的 load/store 请求与对应 D 响应，使多个条目同时处于 waitReturn，覆盖 load/store 两种 is2lq、正常与 denied/corrupt 导致的 error/nderr 组合；先置 io_lsq_resp_ready=0 持续多拍并向 io_lsq_resp_valid 观察，再置 ready=1 逐条放行；同时在释放后送入新请求观察复用。"
    expected: "io_lsq_resp_valid 与 bits 由 waitReturn 条目组合选出并按优先规则返回；ready=0 期间 valid 与 data/id/is2lq/error/nderr 保持稳定不变；每个 io_lsq_resp_valid && io_lsq_resp_ready 上升沿消费一个条目：data 为该条目负载（load 为 D 更新值、store 为自有数据），id 等于分配/合并条目号，is2lq=(cmd==XRD)，error=resp_derr、nderr=resp_nderr；每条目恰好返回一次，合并请求共享该条目一次 resp。"
    oracle: "独立条目级响应模型（按条目保存 cmd/data/error/nderr、分配号与等待顺序，按输入请求与 D 事件推导），依据 Q-LSQ-RESP 候选合同（inferred）；错误算法如按 id 顺序或按 D 顺序返回可被优先/乱序样本区分。"
    completion: "条目级已分配与已返回逐条对账，所有 waitReturn 条目各一次握手返回；背压窗口内 valid 与 bits 无抖动；释放后条目可复用且无额外响应；有限观察窗口无未匹配 resp。"
    status: active
  - id: S-LSQRESP-REUSE
    requirement: Q-LSQ-RESP
    stimulus: "使一个条目完成 io_lsq_resp_valid && io_lsq_resp_ready 握手释放后，立即由 LSQ 送一笔新的合法请求（同块或不同块）并观察 idResp、后续 resp；同时在无有效条目且 skid 未占用时观察 io_flush_empty，在有暂存/有效条目时对照观察。"
    expected: "释放后的条目号可被重新分配且新请求的 sid 与后续 resp.id 对应；前一条目释放后不再产生额外 resp，旧 resp 计数保持 1；新条目有恰好一次 idResp 与一次 resp；io_flush_empty 仅在无有效条目且 skid 未占用时为真，与条目/skid 占用状态逐拍一致。"
    oracle: "独立条目分配/释放/复用计数模型与空条件模型，依据 Q-LSQ-RESP/Q-FLUSH 候选合同（inferred）；以旧条目 resp 计数不增加验证释放语义。"
    completion: "旧条目无新增 resp；新条目恰好一次 idResp 与一次 resp 且身份字段正确；flush_empty 条件与模型逐拍一致；无限窗口内无额外响应。"
    status: active
  - id: S-LSQRESP-FIELDS-GAP
    requirement: Q-LSQ-RESP
    stimulus: "使 load/store 条目返回并通过 io_lsq_resp 可导出端口观察 data/id/is2lq/error/nderr；同时核对设计源中未导出的响应字段 nc/miss/replay/tag_error 的语义与可观察性。"
    expected: "设计源中 miss/replay/tag_error 恒 0、nc 来自请求/条目字段；生成 RTL 未导出这些字段，无法在本层端口动态比较，因此不能依据端口现状声明这些字段正确或将其删出要求。"
    oracle: "Q-LSQ-RESP 对字段语义的声明仅为候选合同；观察缺口 OBS-RESP-FIELDS，缺少 LSQ 响应对端消费者合同与可观察通道。"
    completion: "需 LSQ 接口负责人确认 nc/miss/replay/tag_error 是否参与判定；若参与则新增可观察路径后补动态比较，若不参与则记录依据标 na；当前保持 deferred/gap，不计通过。"
    status: deferred
    reason: "OBS-RESP-FIELDS：生成 RTL 未导出 nc/miss/replay/tag_error，缺少独立消费者合同与观察路径；关闭条件为确认字段是否被消费并新增观察或确认不适用，承接方 LSQ 接口负责人。"
  - id: S-FLUSH-EXPLICIT
    requirement: Q-FLUSH
    stimulus: "在缓冲中存在 inflight 条目与 waitReturn 条目，并另有请求在 skid 暂存或等待 e0 时，由控制端在时钟沿前拉高 io_flush_valid 并保持；同时由 LSQ 接口角色继续送新请求 valid 探测 io_lsq_req_ready；观察 io_flush_empty、auto_client_out_a/d、io_lsq_resp，直到 empty 后释放 flush 并观察自动解除与新请求恢复。"
    expected: "排空触发后 skid 停止接受新 LSQ 请求（io_lsq_req_ready 门控为低，已进入 skid 的请求仍可在后续周期进入 e0）；已进入缓冲的已接受条目继续完成 A/D/resp 直至全部结清；io_flush_empty 为组合输出，仅在无有效条目且 skid 未占用时为真；empty 后自动清除排空/drain 状态并恢复接受新输入；flush 不丢失或重复已接受请求的 resp。"
    oracle: "独立排空/占用模型（按已接受条目、已完成 resp 与 skid 占用计算 empty 与接受门控），依据 Q-FLUSH 候选合同（inferred）；在途取消边界不纳入本场景判定，另见 S-RESET-INFLIGHT。"
    completion: "每个已进入条目的已接受请求在有限窗口内 resp 一次；flush 期间无新请求被接受；empty 条件与条目/skid 占用逐拍一致；empty 后新合法请求可重新被接受并完成。"
    status: active
  - id: S-FLUSH-TAG-MISMATCH
    requirement: Q-FLUSH
    stimulus: "由 LSQ 建立至少一个有效 store 条目使缓冲非空；作为 loadunit 接口角色的生产者按 s0 拍驱动 io_forward_0_s0Req_valid 与某块 s0Req_vaddr，s1 拍驱动指向不同块的 s1Req_paddr 且 s1Kill=0，观察 s2 拍 matchInvalid 与后续排空；再在缓冲为空时注入一次同样标签不匹配的请求作对照。"
    expected: "缓冲非空时 forward vaddr/paddr 标签不匹配置 s2Resp_bits_matchInvalid 并触发排空：停止新 LSQ 输入，已接受条目结清，io_flush_empty 按无有效条目且 skid 空条件置真后自动解除；缓冲为空时同样请求不产生虚假条目、不挂死且不影响后续正常请求。"
    oracle: "独立排空触发与空缓冲判定模型（标签比较器按块比较 vaddr/paddr，缓冲非空作为排空条件），依据 Q-FLUSH/Q-FORWARD 候选合同（inferred）。"
    completion: "观察 matchInvalid 拍与排空触发拍的因果对应；所有已接受请求结清；empty 后系统恢复接受新请求；无残留排空或死锁；空缓冲对照无错误排空。"
    status: active
  - id: S-FORWARD-HIT-PARTIAL
    requirement: Q-FORWARD
    stimulus: "先由 LSQ 建立一条或多条有效 store 条目（覆盖 inflight、waitReturn、waitSame 状态及不同 mask/数据字节），随后作为 loadunit 接口角色的生产者在 io_forward_0_s0Req_valid 拍送同块或部分覆盖的 s0Req_vaddr，次拍送匹配的 s1Req_paddr 且 s1Kill=0，在 s2 拍（两级流水后）观察 s2Resp_valid、forwardMask_0..15、forwardData_0..15 与 matchInvalid。"
    expected: "s2Resp_valid 在 s0Req 有效后经两级流水出现；forwardMask_0..15 为命中的 store 字节掩码按 paddr 对齐到 16 字节窗口后的结果，forwardData_0..15 在 mask=1 的字节等于独立模型合并后的 store 数据（old=inflight/waitReturn 与 new=waitSame 的状态合并规则按候选合同），mask=0 的字节不参与数据判定（数据未受 valid 门控可为旧值）；matchInvalid=0；未命中时不输出错配数据。"
    oracle: "独立字节级 store 数据/掩码合并与 16 字节 paddr 移位模型，来源 Q-FORWARD 候选合同（inferred）；不读取 DUT 内部条目或 forward 寄存器；错误字节坐标/覆盖算法可被部分 mask 样本区分。"
    completion: "每个注入 forward 请求在有界窗口内最多一次 s2Resp 应答；mask=1 字节的 data 逐字节与模型一致且 mask 完整；s2Resp_valid 时序与两级流水一致；无残留 matchInvalid 或排空。"
    status: active
  - id: S-FORWARD-MISS
    requirement: Q-FORWARD
    stimulus: "在缓冲无匹配 store 条目（无有效条目或 vaddr/paddr 指向不同块/不同字节范围）时，由 loadunit 接口角色按 s0 拍驱动 io_forward_0_s0Req_valid 与 s0Req_vaddr、s1 拍驱动 s1Req_paddr 且 s1Kill=0，在 s2 拍观察 s2Resp_valid、forwardMask_0..15、forwardData_0..15 与 matchInvalid。"
    expected: "请求按 s0→s2 两级流水得到有界应答一次；无匹配时 s2Resp_bits_forwardMask_0..15 无有效命中位（全 0），有效数据字节无输出；matchInvalid=0；不触发排空，不产生虚假命中数据或修改任何条目。"
    oracle: "独立命中判定与逐字节 mask 模型（无匹配则 mask 全 0），依据 Q-FORWARD 候选合同（inferred）；与命中样本 S-FORWARD-HIT-PARTIAL 成对区分错误置位。"
    completion: "每个无匹配请求有界响应一次、mask 全 0、matchInvalid=0、无排空或额外输出；缓冲条目状态不被改变。"
    status: active
  - id: S-FORWARD-TAG-MISMATCH
    requirement: Q-FORWARD
    stimulus: "在缓冲存在有效 store 条目时，由 loadunit 接口角色在 s0 拍送 s0Req_valid 与某块 s0Req_vaddr，s1 拍送指向不同块的 s1Req_paddr 且 s1Kill=0；在 s2 拍观察 s2Resp_bits_matchInvalid、forwardMask/Data 与后续排空状态。"
    expected: "s2Resp_bits_matchInvalid=1 且在 matchInvalid 报告拍不把错配 store 数据作为命中输出；缓冲非空时触发排空（与 S-FLUSH-TAG-MISMATCH 联动）；若 s1Kill=1 则按 S-FORWARD-S1KILL 抑制该请求的输出与 matchInvalid。"
    oracle: "独立标签匹配比较器模型（按 vaddr/paddr 块比较得到匹配/不匹配）与 Q-FORWARD/Q-FLUSH 候选合同（inferred）；错误算法（忽略 paddr 或只看低位）可被不同块标签样本区分。"
    completion: "每个错配请求得到一次 matchInvalid 标记（在 s2 报告拍），排空最终 empty；无错配数据被当作命中消费；无残留排空或挂死。"
    status: active
  - id: S-FORWARD-S1KILL
    requirement: Q-FORWARD
    stimulus: "在存在匹配有效 store 条目时注入 forward 请求，在 s1 拍置 io_forward_0_s1Kill=1；与相同 vaddr/paddr/store 状态下 s1Kill=0 的请求做配对对照，在 s2 拍观察 s2Resp_valid、forwardMask/Data 与 matchInvalid。"
    expected: "s1Kill=1 抑制该请求的 forward 有效输出：不产生命中 mask/有效数据，不因该被 kill 请求产生 matchInvalid 或触发排空；同条件 s1Kill=0 对照产生正常命中输出；kill 不改变 store 条目状态或数据。"
    oracle: "独立两级流水 kill 抑制模型（s1Kill 在第二级抑制输出），依据 Q-FORWARD 候选合同（inferred）；成对样本可区分是否实际应用 kill。"
    completion: "kill 样本无有效 s2Resp 命中输出/无 matchInvalid/无排空；非 kill 对照有一次正确输出；条目后续 resp 不受影响；无残留状态。"
    status: active
  - id: S-FORWARD-CROSS-MASK
    requirement: Q-FORWARD
    stimulus: "构造跨 8 字节或 16 字节窗口边界、以及靠近 16 字节窗口低端/高端的不同 paddr 低位偏移 store 条目（含部分字节 mask）；由 loadunit 接口角色按 s0/s1 流水送匹配 paddr/vaddr 的 forward 请求，s1Kill=0，在 s2 拍观察 forwardMask_0..15/forwardData_0..15。"
    expected: "forwardMask/forwardData 按 paddr 在 16 字节窗口内正确移位对齐，mask=1 的每个字节对应独立模型中源 store 的正确字节坐标，移出/未命中位不置位，无字节错位、重复或丢失；与同块非跨界样本对照可区分错误移位。"
    oracle: "独立按字节地址坐标的移位/对齐模型，依据 Q-FORWARD 候选合同（inferred）；选取代表性边界偏移而非穷举，抽样理由见正文定向与抽样策略。"
    completion: "跨界代表样本逐字节 mask/data 与模型一致；每个请求有界响应最多一次；无误命中、无排空残留；配对非跨界样本保持正确。"
    status: active
  - id: S-WFI-IDLE
    requirement: Q-WFI
    stimulus: "复位释放后在无有效条目、无在途内存请求的时钟周期，由控制端把 io_wfi_wfiReq 置 1 并保持至少两个上升沿；TL A ready=1、D valid=0、io_lsq_req_valid=0，观察 io_wfi_wfiSafe。"
    expected: "io_wfi_wfiSafe 为寄存输出，在 wfiReq 有效且全部条目 noPending 为真时于下一拍（一拍寄存延迟）置 1；在 wfiReq 拉高前的寄存拍不提前为 1；该过程中不产生 auto_client_out_a、D 消费、io_lsq_resp 或 io_lsq_idResp 副作用。"
    oracle: "独立 WFI 寄存模型 safe_registered = wfiReq && all(noPending)，依据 Q-WFI 候选合同（inferred）；以拉高拍与输出拍关系检查一拍延迟。"
    completion: "观察 wfiSafe 从 0 到 1 的拍与 wfiReq 的对应关系满足一拍寄存延迟；空闲窗口无 A/D/resp/idResp 产生；wfiReq 保持时 wfiSafe 稳定为 1。"
    status: active
  - id: S-WFI-PENDING
    requirement: Q-WFI
    stimulus: "分别在一笔请求已进入条目但尚未发出（noPending 未清零）、已发出处于 inflight 未返回 D、以及已收 D 处于 waitReturn 但未完成 LSQ resp 的阶段，由控制端置 io_wfi_wfiReq=1；随后由下游 D 接口模型与 io_lsq_resp_ready 依次完成响应返回，持续观察 io_wfi_wfiSafe 与 A/D/resp 时序。"
    expected: "只要存在任何未完成内存事务（noPending 为假或有未结清条目），io_wfi_wfiSafe 不得置 1；请求在 A 握手发出时清 noPending，D 响应恢复 noPending；全部事务结清后且 wfiReq 仍为 1 时，safe 经一拍寄存延迟置 1；不得通过组合路径在结清前提前出现 safe。"
    oracle: "独立未完成事务与 noPending 计数模型（由接受、A 发出、D 响应与 resp 完成事件驱动），依据 Q-WFI 候选合同（inferred）；与 S-WFI-IDLE 成对检查条件切换。"
    completion: "所有存在未完成事务的观察拍 wfiSafe=0；全部结清后按一拍延迟置 1；所有请求完成且在途计数归零；无漏检提前置位或永久不置位。"
    status: active
  - id: S-WFI-RELEASE
    requirement: Q-WFI
    stimulus: "在 io_wfi_wfiSafe 已为 1 后，由控制端把 io_wfi_wfiReq 拉低并保持若干上升沿；随后在无未完成事务时再拉高 wfiReq，持续观察 io_wfi_wfiSafe 以及 A/D/resp 是否变化。"
    expected: "wfiReq 拉低后 io_wfi_wfiSafe 经一拍寄存输出清除为 0，不再保持 1；重新拉高且无未完成事务后按一拍寄存延迟再次置 1；释放与重新请求过程中不产生 A 请求、D 错误或 LSQ resp 副作用。"
    oracle: "独立寄存 WFI 模型，依据 Q-WFI 候选合同（inferred）；检查清除与置位沿与 wfiReq 的延迟关系及无额外事件。"
    completion: "wfiSafe 随 wfiReq 释放与重新请求的延迟关系与模型一致；无额外 A/D/resp；重复拉高不产生毛刺或错误状态。"
    status: active

  - id: S-RERI-STORE-ERROR
    requirement: Q-RERI
    stimulus: "由 LSQ 接受 store 请求并经 TL A 发出后，下游 D 接口模型分别返回 denied=1/corrupt=0、denied=0/corrupt=1、denied=1/corrupt=1 的单拍响应（source 对应在途 store 条目）；在 auto_client_out_d_valid 有效的上升沿同拍观察 io_reriError_valid 与 bits_errorPaddr/severity/errorSource。"
    expected: "仅 store 且 denied 或 corrupt 时，io_reriError_valid 与 D valid 同拍有效单拍事件；bits_errorPaddr 等于该 store 请求 paddr 按 64 字节块对齐（低 6 位为 0）；bits_severity 为合同定义的 UEC 编码；bits_errorSource 在 denied=1 时为 addressError，denied=0 且 corrupt=1 时为 dataError；每个异常响应恰好一次同拍事件，不延迟或重复。"
    oracle: "独立 store 事务记录（paddr、denied/corrupt）与错误编码真值表，依据 Q-RERI 候选合同（inferred）；错误算法（未对齐地址、denied/corrupt 优先级颠倒或延迟一拍）可被区分。"
    completion: "每个 store 异常 D 响应恰好一次同拍 io_reriError_valid，字段与模型逐项一致；无多拍或重复事件；后续 io_lsq_resp 的 error/nderr 与 S-TLRESP-ERRORS 模型一致。"
    status: active
  - id: S-RERI-NO-EVENT
    requirement: Q-RERI
    stimulus: "由 LSQ 接受 store 与 load 请求并发出；下游 D 接口模型对 store 返回正常响应（denied=0、corrupt=0），对 load 分别返回正常、denied=1、corrupt=1、denied=1 且 corrupt=1 的响应；在每个 D valid 拍观察 io_reriError_valid。"
    expected: "正常 store 与所有 load 响应均不得产生 io_reriError_valid（valid=0）；不出现额外错误事件或多拍脉冲；未受 valid 门控的 bits 字段不参与 valid=0 时的判定；异常 store 样本作为正对照可置 valid=1。"
    oracle: "独立事件生成规则（仅 store 且 denied/corrupt 异常 D 触发），依据 Q-RERI 候选合同（inferred）；与正对照 S-RERI-STORE-ERROR 成对检查。"
    completion: "所有负对照样本的 D 响应拍 io_reriError_valid=0；正对照异常 store 样本恰好一次事件；无错误事件副作用或额外响应。"
    status: active

  - id: S-RESET-IDLE
    requirement: Q-RESET
    stimulus: "系统处于空闲（无有效条目、无在途请求、skid 未占用）时，由复位源在任意时刻拉高异步 reset 并保持若干拍；复位期间保持 io_lsq_req_valid=0、auto_client_out_a_ready=1、auto_client_out_d_valid=0、io_wfi_wfiReq=0；随后释放 reset 并由 LSQ 送一笔合法新请求，观察复位期间与释放后的 A/D/resp/idResp/flush.empty/wfiSafe 及条目状态。"
    expected: "按候选实现观察：reset 高期间 states_*/uState/noPending_*/do_uarch_drain/wfiSafe 寄存值清除，io_flush_empty 为真、无 A/D/resp/idResp 输出；entries payload/idResp 字段/forward 寄存器/skid 数据无复位不被清零，不能假定为 0 而须由状态位门控。复位作用域、释放相位与释放后首拍受理行为仍需独立合同确认，当前不判为已确认正确。"
    oracle: "缺少独立复位合同（Q-RESET basis open）；仅 RTL 候选观察，无法作为独立正确性 oracle。需设计/接口负责人确认异步复位作用域、复位释放相位、无复位 payload 初值与释放后首拍受理条件。"
    completion: "在独立复位合同确认前仅记录观察到的状态清除与无复位寄存器现象，保持 deferred/gap 不计通过；合同确认后补成对检查并要求释放后合法请求正常完成。"
    status: deferred
    reason: "Q-RESET open：缺少独立复位合同（异步生效/释放相位、无复位 payload 初值、释放后首拍受理条件未确认）；关闭条件为负责人确认合同后补动态比较，承接方设计/接口负责人。"
  - id: S-RESET-INFLIGHT
    requirement: Q-RESET
    stimulus: "在存在 inflight、waitReturn、waitSame 条目或 skid 占用请求时，由复位源拉高异步 reset 并保持若干拍后释放；复位期按候选假设保持 io_lsq_req_valid=0；记录复位前后 auto_client_out_a/d、io_lsq_resp/idResp、io_flush_empty、io_wfi_wfiSafe 以及释放后新请求的响应。"
    expected: "待独立合同确认：已接受/在途请求在复位时是取消（不再响应）还是保留并在释放后重发，复位期间输出是否必须全静默，以及复位释放后首次请求接受时序；当前任何终态均不得当作已确认正确，也不得仅凭状态位清零现象反推取消语义正确。"
    oracle: "无独立复位取消合同（Q-RESET basis open）；不得从 RTL 状态清零或现有行为反推正确 oracle。"
    completion: "取得设计/接口负责人对在途/已接受事务复位取消或保留语义与复位释放时序的确认后，补充定向动态对比与完成义务；此前保持 deferred/gap 不计通过。"
    status: deferred
    reason: "Q-RESET open：在途/已接受请求的复位取消语义与复位生效/释放时序未确认；需负责人提供独立复位合同，承接方设计/接口负责人。"
  - id: S-RESET-REQVALID
    requirement: Q-RESET
    stimulus: "在 reset 高有效期间由 LSQ 接口角色驱动并保持 io_lsq_req_valid=1 与合法请求字段，复位释放后观察 io_lsq_idResp 与后续条目状态；另以复位期 io_lsq_req_valid=0 作对照，比较无复位 entries/idResp 寄存器是否在复位沿写入。"
    expected: "复位期间 io_lsq_req_valid=1 是否属于合法输入、是否可写入无复位寄存器尚无独立合同；若生产者合同要求复位期 req.valid=0，则该输入属域外，不得作为 RTL 功能缺陷反例，也不能作为通过依据。"
    oracle: "缺少生产者合同与复位输入前提（Q-LEGAL/Q-RESET open）；仅有候选假设，无独立合法域。"
    completion: "向 LSQ/设计负责人确认复位期 req.valid 合法前提与无复位寄存器写入边界后，再决定纳入定向场景或以域外处置；当前保持 deferred/gap。"
    status: deferred
    reason: "Q-RESET/Q-LEGAL open：复位期间 req.valid 是否允许及无复位 entries/idResp 寄存器写入边界未确认；关闭条件为取得生产者/设计合同，承接方 LSQ/设计负责人。"
  - id: S-LEGAL-BOUNDARY
    requirement: Q-LEGAL
    stimulus: "在复位释放与通道保持假设下，由 LSQ/TL/loadunit 接口角色逐项构造候选合法域边界并隔离观察：req.cmd 编码（XRD、XWR 与其他编码）、mask 连续对齐与 popcount 集合、addr/vaddr 块关系、D 响应单拍且 source 匹配已发条目、各通道 valid/ready 保持、forward s0/s1 时序；每类边界记录输入假设与响应快照。"
    expected: "独立生产者合同缺失时不建立确定 pass/fail 判定；仅登记候选合法边界、输入假设与端口快照，不把观察一致当作合同已确认，也不把域外行为判为 RTL 缺陷。"
    oracle: "缺少 LSQ、TL 下游与 loadunit 生产者合同（Q-LEGAL basis open）；仅有候选假设表，不作为独立 oracle。"
    completion: "取得各接口负责人确认的合法域合同后，逐条核对边界样本并更新假设与分类；此前保持 deferred/gap 并记录 next_action。"
    status: deferred
    reason: "Q-LEGAL open：LSQ 合法 cmd/mask/地址与保持协议、TL 下游 D 响应单拍/source 约束、loadunit forward 时序合同缺失；关闭条件为取得各接口生产者合同后逐条核对，承接方 LSQ/内存/loadunit 接口负责人。"
  - id: S-LEGAL-OOD-ISOLATED
    requirement: Q-LEGAL
    stimulus: "对候选合法域以外的代表性输入做隔离观察：req.cmd 取非 XRD/XWR 编码、mask 取非连续对齐或 popcount 不在受限集合、D 响应 source 不匹配在途条目、复位期 io_lsq_req_valid=1；每类输入单独隔离，不纳入功能通过/失败判定。"
    expected: "仅记录观察与隔离结果，不定义正确性结论；在独立生产者合同明确前这些输入属于域外，不能作为 RTL 功能反例，也不得为追求覆盖命中而扩大合法激励。"
    oracle: "候选合法域之外；无独立合法域合同，不建立 pass/fail oracle。"
    completion: "记录隔离观察与待确认项；合同确认后若属于非法输入则永久 out-of-domain，由生产者/环境合同承接；本阶段保持 out-of-domain。"
    status: out-of-domain
    reason: "Q-LEGAL open：非 XRD/XWR cmd、非连续对齐 mask、非在途 source 响应、复位期 req.valid=1 在生产者合同确认前属于域外，由 LSQ/TL/loadunit 接口合同承接。"
```

## 基础 API 最小合法事务与独立判据

基础 API 阶段只实现事务接口与最小合法事务，不替代后续场景测试，也不宣称任何场景已通过。当前 `Q-LEGAL` 的生产者合同仍为 open，因此以下最小合法事务只属于候选合法域（`cmd` 仅 `XRD=0`/`XWR=1`，连续对齐 mask 集合见正文）；若负责人后续给出独立生产者或终态合同，应回补本节并更新相关测试，不通过延长等待或缩小比较范围掩盖合同缺口。

| 最小合法事务 | 字段取值 | 用途 |
|---|---|---|
| load | `cmd=XRD(0)`、`addr=0x1000`、`vaddr=0x1000`、`data=0`、`mask=0xFF`、`id=7`、`nc=1`、`memBackTypeMM=0` | 单笔 load 端到端 API 阶段 |
| store | `cmd=XWR(1)`、`addr=0x2000`、`vaddr=0x2000`、`data=0x0123456789ABCDEF`、`mask=0xFF`、`id=3`、`nc=1`、`memBackTypeMM=0` | 单笔 store 数据保持与 API 阶段 |

独立判据（固定答案或性质，由输入字段与端口语义推导，不读取 DUT 内部状态或实际输出）：

- 发射/接受：`env.issue` 仅在 `io_lsq_req_valid && io_lsq_req_ready` 的上升沿返回；返回表示接受，不表示响应完成，也不产生 idResp/resp 副作用。
- idResp：接受后下一拍恰好一次 `io_lsq_idResp_valid`，`mid == request.id`、`is2lq == (cmd != XWR)`、`0 <= sid <= 15`；后续 TL A `source` 与 `io_lsq_resp_bits_id` 均等于该 `sid`。
- TL A 发出：load 为 `opcode=Get(4)`、store 为 `opcode=Put(1)`；`size=log2(mask popcount)`（0xFF 时为 3）；`address` 为 8 字节块地址加 mask 最低置位偏移（全字对齐块地址）；`mask`、`nc`、`memBackTypeMM` 等于请求；store 的 `data` 等于请求 `data`。
- LSQ 响应：正常 D（`denied=0`、`corrupt=0`）后，load 的 `resp.data == D.data`，store 的 `resp.data == request.data`；`resp.id == sid`、`is2lq == (cmd == XRD)`、`error == 0`、`nderr == 0`。
- 结束义务：`finish` 校验待处理 idResp、有效条目与在途集合为空，且接受数等于 idResp 数、分配条目数等于返回数；不自动补响应、不复位清债。存在未结清条目时 `finish` 必须在对应检查点失败，且不得被超时等待或缩小比较掩盖。

## 实现与检查

本阶段只维护场景与矩阵，不宣称任何测试已实现或已执行；上述 planned 是计划而非 PASS。后续 tests 中每个 active 场景按 `@pytest.mark.scenario` 关联本文件场景 ID，checker 按独立 oracle 逐字段比较并履行 completion；deferred/gap 与 out-of-domain 项不得被测试或覆盖命中误记为通过。

## 功能覆盖模型修订（refine_tests）

本轮按功能点复核当前全量功能覆盖报告（`ut_project/coverage.py` 与采样路径），在不删除场景、不放宽断言、不降低 goal 的前提下修正以下采样与不可达 bin，并记录独立依据与影响：

- `forward.match_kind`：原模型对所有 s2 响应固定采样 `miss`，且单列 `hit_wait_same` bin。按候选合同 Q-REQ-MERGE/Q-TL-ISSUE，waitSame 新条目只能通过 `canMergePrimary && !canMergeSecondary` 在同块旧 inflight 条目存在时分配，旧、新条目同 vaddr/paddr 块且均参与 forward 匹配，因此 waitSame 命中必然同时命中旧条目，归入 `hit_mixed`；单独的 `hit_wait_same` 在候选合同下不可达，从该组移除并由 `hit_mixed` 覆盖 waitSame 路径。采样改为按独立条目模型（inflight/waitReturn/waitSame）计算 match class，不读取 DUT 内部状态。
- `forward.mask_span`：8 字节块 mask 按 paddr[3] 移位到 16 字节窗口的低/高半区，单个 8 字节块不可能同时占据两半区。采样分类修正为 none（mask=0）、within_block（低半区）、crosses_boundary（高半区，跨 16 字节窗口内的 8 字节边界），与 S-FORWARD-CROSS-MASK 的跨界偏移样本一致。
- `reri.paddr_align`：Q-RERI 要求 `errorPaddr` 按 64 字节块对齐；生成 RTL 的 `errorPaddr={addr[47:6],6'h0}` 恒对齐，misaligned 属违反合同的异常结果域而非可达覆盖目标，故移除 `misaligned` bin，由独立模型 `reri_error_paddr` 断言直接检查对齐，不以覆盖命中替代检查。
- `flush.trigger`/`flush.lifecycle`：补充 forward vaddr/paddr 标签不匹配在非空缓冲（触发排空）与空缓冲对照（不触发排空）两种采样，以及排空后 empty 清除并恢复接受新请求（recovered/accepting）的采样；不改变任何 PASS/FAIL 判据。
- `buffer.merge`：在 skid 请求 e0 评估拍按独立条目模型采样 decision/relation/mask_union（含同块不兼容/非连续并集/waitReturn 冲突拒绝、同拍 A 争用分配 waitSame），并补合法场景覆盖被拒与同拍争用；`buffer.accept` 补 store 背压样本、`buffer.idresp` 补 mid=0/127 极值、`tl.issue` 补 store 单字节 size=0、`forward` 补端口 1/2 代表样本。

上述修订仅修正采样与不可达 bin 定义，不改变 active 场景集合、独立 oracle 或完成义务；新增/扩展用例的合法刺激与期望均来自同一候选合同，原有 FAIL（BUG-001/002/003）保留原始断言与判定。

## 退出与残余

全部 active 场景须在后续真实 DUT 运行中执行并结清完成义务；`Q-RESET` 的 S-RESET-IDLE/S-RESET-INFLIGHT/S-RESET-REQVALID、`Q-LEGAL` 的 S-LEGAL-BOUNDARY 与 S-LEGAL-OOD-ISOLATED、观察缺口 S-IDRESP-NC-GAP/S-LSQRESP-FIELDS-GAP 保持 deferred/gap/out-of-domain 并需外部独立合同或观察通道。`ut_project/docs/spec/verification/Uncache-line-map.md` 记录来源文档非空物理行的逐行归类。

