
# AtomicsUnit 验证规格

## 1. 依据、范围与来源映射

本文件把 `docs/spec/design/AtomicsUnit.md` 的 7 个 FG、17 条 FC 与 17 个 CK 展开为可执行的硬件事务场景、独立预期、观察点、完成义务与范围处置。

- 资料模式 `derive`；`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`、`document_paths=null`、`rtl_paths=null`。没有启动时提供且内容一致的独立规格或接口合同，因此所有 FC 的 basis 保持 `inferred`（FC-REDIRECT、FC-RESET 为 `open`），本文件中的 oracle 均为由源码/RTL 推断的候选判据，不能当作已确认规格。
- 本阶段只定义场景、结果矩阵与比较计划，不填写任何 pass/fail；实际结果在后续运行后写入 `docs/reviews/` 与交付报告，并引用同轮 run/nodeid。
- 任何要求若依赖缺少独立依据的编码、位宽或取消语义，均在矩阵中保留 `gap` 或 `out-of-domain`，不得按 RTL 现状改成通过。

| 来源/事务族 | 字段与合法历史 | 本层责任 | 出域或未证明 |
|---|---|---|---|
| sta 微操作 `io_in` | `fuOpType`（操作码+尺寸+uopIdx）、`src_0`(rs1/vaddr)、`robIdx`、`pdest`；sta uopIdx 仅 0（普通）或 0/2（AMOCAS.Q，第二 uop 应在 FSM 活跃期早于 `s_finish2` 到达） | 接受、锁存、驱动后续请求/写回/异常 | 发射/重命名负责合法编码与顺序；非法编码/迟到第二 uop 仅作观测（OBS-ASSERTS） |
| std 微操作 `io_storeDataIn_0/1` | uopIdx 0..3 写入 `rd_l/rs2_l/rd_h/rs2_h`；数量 1/2/4；`data_valid` 后不再发送；同拍同 uopIdx 最多一路 | 按 uopIdx 收集、`stdCnt` 计数、阈值后置 `data_valid` | 发射级保证合法序列；非法 std 序列属域外 |
| dtlb 响应 `io_dtlb_resp` | `paddr_0/gpaddr_0/fullva/pbmt_0/miss/isForVSnonLeafPTE/excp_0.*`；进入请求状态首拍被忽略；最终非 miss | 发起/保持 `dtlb` 请求、过滤响应、锁存地址与异常字段 | 页表遍历与翻译正确性由 dtlb 承接 |
| `io_pmpResp`、`io_csrCtrl` | `pmp.ld/st/mmio`、`cacheErrorEnable`、`memTrigger.tUpdate`、`tEnableVec`、`debugMode`、`triggerCanRaiseBpExp` | `s_pm` 分类、异常门控、触发配置与匹配 | PMP/PBMT/CSR 配置由上层生成；PBMT/PMP/Trigger 编码合同待补 |
| sbuffer | `io_flush_sbuffer.empty` 电平 | 组合请求冲刷并等待清空后进入缓存请求 | 冲刷实现与最终 empty 由 sbuffer 承接 |
| dcache 响应 `io_dcache_resp` | `data/id/tl_error/miss/replay/error`；无 `resp.ready` 端口 | 生成原子请求、重发/等待、锁存响应并选择数据 | 存储阵列、原子运算、miss queue、错误注入与 SC 成功语义由 dcache/ISA 承接 |
| ROB/IntRF/FpRf/`exceptionInfo`/`feedbackSlow` | 无 ready 的 Valid 脉冲或电平、稀疏异常位、`trigger`、`isMMIO`、`pdest/data`、`feedbackSlow.valid` | 按状态输出可观察结果 | `toRob` 扩展 debug 字段、反馈身份位、FP 写回 valid 端口、SC success 与消费者背压合同未导出/未证明 |
| difftest LR/SC DPI | 仅在非综合且定义 `DIFFTEST` 时调用 `DiffLrScEvent` | 本构建未启用该宏，无外部副作用 | 系统级 difftest 回调出域 |
| `reset`、`io_redirect` | 高有效异步 `reset`；`io_redirect.valid` 一拍/电平 | 清控制状态；清 `atom_override_xtval` | 在途取消边界与数据寄存器初值缺独立合同，保持 open/gap |

## 2. 端口事务、生效条件与观察时序

所有握手与寄存状态在 `clock` 上升沿采样，`reset` 高有效异步断言。`io_in` 与 `io_dcache_req` 是 valid/ready 握手，只有上升沿 `valid && ready` 记为一次接受/完成；`io_out_toRob`、`io_out_toIntRf`、`io_dtlb_req`、`io_dcache_resp`、`io_dtlb_resp`、`io_exceptionInfo`、`io_feedbackSlow` 没有 ready，按有效电平逐拍观察（`io_dcache_resp`/`io_dtlb_resp` 隐含 DUT 始终接收，`toRob`/`toIntRf` 每个有效拍计一次事件）。

| 生产/消费角色 | 硬件端口与信号 | 传输语义 | 前态与生效条件 | 检查拍与接收端 |
|---|---|---|---|---|
| 发射级 -> DUT | `io_in`（sta）：`valid`、`ready`、`fuOpType/src_0/robIdx/pdest` | Decoupled 握手 | `state==s_invalid`，或 AMOCAS.Q 允许第二 sta 的窗口（`pdest1Valid/pdest2Valid` 未同时为 1） | 每个上升沿采样 `io_in.valid&&io_in.ready`；仅在 `s_invalid`（或允许窗口）接受一次，下一拍进入 `s_tlb_and_flush_sbuffer_req` 并锁存 `robIdx/src_0/fuOpType/pdest` |
| 发射级 -> DUT | `io_storeDataIn_0/1`：各 `valid`、`fuOpType[8:7]`、`src_0` | 逐路 Valid | 所属指令已被/正在接受，uopIdx 合法且未重收 | 每个上升沿按有效路写入对应槽并累加 `stdCnt`；达到阈值后 `data_valid` 寄存置位 |
| DUT -> dtlb | `io_dtlb_req`：`valid`、`vaddr/fullva/cmd/debug_robIdx` | 无 ready，电平保持 | `state==s_tlb_and_flush_sbuffer_req` | dtlb 在每拍上升沿采样；`valid` 持续到接受非 miss 响应，首拍响应被 `have_sent_first_tlb_req=0` 忽略 |
| dtlb -> DUT | `io_dtlb_resp`：`valid`、`paddr_0/gpaddr_0/fullva/pbmt_0/miss/isForVSnonLeafPTE/excp_0.*` | Valid 输入（DUT `resp.ready` 恒真） | `state==s_tlb_and_flush_sbuffer_req` 且 `have_sent_first_tlb_req=1` | 非 miss 响应锁存并在下一拍进入 `s_pm`；miss 保持请求状态 |
| sbuffer <-> DUT | `io_flush_sbuffer.valid`（输出）、`io_flush_sbuffer.empty`（输入） | `valid` 组合电平、`empty` 电平 | `valid = !empty && state∈{s_tlb_and_flush_sbuffer_req,s_pm,s_wait_flush_sbuffer_resp}` | sbuffer 每拍采样 `valid`；DUT 在 `s_pm` 采样 `empty` 决定直接 `s_cache_req` 或进入等待 |
| DUT -> dcache | `io_dcache_req`：`valid/ready`、`cmd/vaddr/addr/word_idx/amo_data/amo_mask/amo_cmp`；`io_dcache_block_lr` 输入电平 | Decoupled 请求；`block_lr` 电平 | `state==s_cache_req`；LR `valid=!block_lr`，其他操作 `valid=data_valid` | 接收端 dcache 在上升沿 `req.valid&&req.ready` 采样全部 req bits；握手下一拍进入 `s_cache_resp`；背压期间保持字段 |
| dcache -> DUT | `io_dcache_resp`：`valid/data/id/miss/replay/error/tl_error` | Valid 输入（DUT 隐含始终接收） | `state==s_cache_resp` | DUT 在上升沿采样 `resp.valid`；`miss&&replay` 下一拍回 `s_cache_req`，`miss&&!replay` 保持等待，非 miss 进入 `s_cache_resp_latch` |
| PMP/CSR -> DUT | `io_pmpResp.{ld,st,mmio}` 电平；`io_csrCtrl.cacheErrorEnable`；`memTrigger.tUpdate.valid/addr/tdata`、`tEnableVec[3:0]`、`debugMode`、`triggerCanRaiseBpExp` | 组合电平与上升沿寄存器写 | `s_pm` 采样 `pmpResp`/`debugMode`/`triggerCanRaiseBpExp`；`tUpdate.valid` 按 `addr[1:0]` 写对应组；`tEnableVec` 输入每拍寄存（一拍延迟） | CSR 在有效上升沿驱动；DUT 在 `s_pm` 锁存分类/触发并在 `s_cache_resp_latch` 锁存异常门控结果 |
| DUT -> ROB | `io_out_toRob`：`valid`、`robIdx`、异常稀疏位、`trigger[3:0]`、`debugInfo_isMMIO` | 无 ready Valid，逐拍事件 | `out_valid && (state==s_finish2 ? pdest2Valid : pdest1Valid)` | ROB/监视器在每个 `valid=1` 上升沿采样全部字段并计数；普通/AMOCAS 非 Q/AMOCAS.Q 预测 1/2/4 次 |
| DUT -> IntRF | `io_out_toIntRf`：`valid`、`pdest`、`data` | 无 ready Valid，逐拍事件 | `state==s_finish || state==s_finish2` | 每个 `valid=1` 上升沿采样 `pdest/data`；普通与 AMOCAS 非 Q 1 次，AMOCAS.Q 2 次（低64/高64） |
| DUT -> FpRf | `io_out_toFpRf`：仅有 `pdest/data` bits，无 `valid` 端口 | 无可观察 valid 事件 | RTL 内 `valid` 恒 false | 端口上无写回有效信号，无法据此判断 FP 写回；记录为观察缺口 |
| ROB/后端 -> DUT | `io_redirect.valid` | 输入单拍/电平 | 任意拍可到达，DUT 在上升沿采样 | `atom_override_xtval` 下一拍清 0，`io_exceptionInfo.valid` 随之为 0 |
| DUT -> 异常汇聚 | `io_exceptionInfo`：`valid`、`robIdx`、异常稀疏位、`vaddr/gpaddr/isForVSnonLeafPTE` | Valid 输出电平保持 | `valid=atom_override_xtval`；异常路径 `s_pm -> s_finish` 时置位并保持 | 接收端在 `valid=1` 的上升沿采样 bits；`valid=0` 时旧 bits 不当作有效结果 |
| DUT -> 发射队列 | `io_feedbackSlow.valid`（bits 未导出） | 单 bit 输出，逐拍电平 | `io_in.valid` 两级寄存延迟；不依赖 `ready` 或 fire | 监视器逐拍按输入 `io_in.valid` 历史延迟两拍比较；`reset` 清流水 |

## 3. 类别 × 结果域矩阵

下表逐格给出类别与结果域处置；单元为 `planned`、`gap` 或 `out-of-domain`，括号内给出关联场景。未分类的输入、字段或历史单列在第 7 节，不归入其他。

| 类别 | 正常完成 | 边界与时序 | 异常完成 | 重放与错误 | 取消与复位 | 不可观察或未证明 |
|---|---|---|---|---|---|---|
| sta 接收（FC-ACCEPT-IN / CK-ACCEPT-IN） | `planned` S-ACCEPT-IN-IDLE | `planned` S-ACCEPT-IN-BUSY、S-ACCEPT-IN-Q | — | — | — | `out-of-domain` S-ACCEPT-IN-ILLEGAL（非法编码） |
| std 收集（FC-ACCEPT-STD / CK-ACCEPT-STD） | `planned` S-ACCEPT-STD-NONCAS、S-ACCEPT-STD-CAS-D、S-ACCEPT-STD-CAS-Q | `planned` 阈值与双路/分拍（同上场景） | — | — | — | `out-of-domain` S-ACCEPT-STD-ILLEGAL（非法 std 序列） |
| TLB 请求（FC-TLB-REQ / CK-TLB-REQ） | `planned` S-TLB-REQ-FIELDS | `planned` S-TLB-REQ-FILTER（首拍忽略、miss 轮询） | — | — | — | `gap` S-TLB-REQ-DEBUG（debug.pc 未导出） |
| TLB 响应与异常（FC-TLB-RESP / CK-TLB-RESP） | `planned` S-TLB-RESP-FIELDS、S-TLB-RESP-ALIGN | `planned` 对齐边界（同 S-TLB-RESP-ALIGN） | `planned` S-TLB-RESP-PF | — | — | `gap` S-TLB-RESP-EXCVEC（未导出异常向量位） |
| sbuffer 冲刷（FC-SBUF-FLUSH / CK-SBUF-FLUSH） | `planned` S-SBUF-EMPTY | `planned` S-SBUF-WAIT | — | — | — | `gap` S-SBUF-CMO（isCmo 未导出） |
| PM/异常分类（FC-PM-CLASS / CK-PM-CLASS） | `planned` S-PM-MMIO | `planned` S-PM-PRIORITY | `planned` S-PM-AFATTR、S-PM-PRIORITY | — | — | `gap` S-PM-MISALIGN-MMIO（优先级合同缺失） |
| 缓存错误异常（FC-CACHE-EXC / CK-CACHE-EXC） | — | — | `planned` S-CACHE-EXC | `planned` S-CACHE-EXC（error/tl_error 门控） | — | — |
| 重定向（FC-REDIRECT / CK-REDIRECT） | — | `planned` S-REDIRECT-EXINFO（清 0 时序） | `planned` S-REDIRECT-EXINFO | — | `gap` S-REDIRECT-CANCEL | `pending-owner-confirmation` |
| 触发配置（FC-TRIGGER-CFG / CK-TRIGGER-CFG） | `planned` S-TRIGGER-CFG-WRITE、S-TRIGGER-CFG-DELAY | `planned` S-TRIGGER-CFG-DELAY（一拍使能延迟） | — | — | — | `out-of-domain` S-TRIGGER-CFG-TDATA（tdata 初值） |
| 触发匹配与动作（FC-TRIGGER-MATCH / CK-TRIGGER-MATCH） | `planned` S-TRIGGER-MATCH-CMP、S-TRIGGER-MATCH-ACT | `planned` S-TRIGGER-MATCH-ACT（chain/action） | `planned` S-TRIGGER-MATCH-ACT（断点 skipPm） | — | — | `gap` S-TRIGGER-MATCH-UNSPEC（matchType=1、高位、扩展 action） |
| dcache 请求（FC-CACHE-REQ / CK-CACHE-REQ） | `planned` S-CACHE-REQ-OP | `planned` S-CACHE-REQ-GATE | — | — | — | `gap` S-CACHE-REQ-CONST（请求常量字段未导出） |
| dcache 响应（FC-CACHE-RESP / CK-CACHE-RESP） | `planned` S-CACHE-RESP-DATA | `planned` S-CACHE-RESP-DATA（移位/符号扩展） | 错误由 CK-CACHE-EXC 承接 | `planned` S-CACHE-RESP-MISS | — | SC id[0] 语义见 S-LRSC-SUCCESS |
| LR/SC（FC-LRSC / CK-LRSC） | `planned` S-LRSC-BASE | `planned` S-LRSC-BASE（block_lr） | — | — | — | `gap` S-LRSC-SUCCESS；`out-of-domain` S-LRSC-DIFFTEST |
| toRob 写回（FC-WB-ROB / CK-WB-ROB） | `planned` S-WB-ROB-NORMAL、S-WB-ROB-MULTI | `gap` S-WB-ROB-DELAY（pdest2 门控迟到） | `planned` S-WB-ROB-NORMAL | — | — | `gap` S-WB-ROB-OBS（debug 扩展字段、无 ready 合同） |
| toIntRf 写回（FC-WB-INT / CK-WB-INT） | `planned` S-WB-INT-BASE | `planned` S-WB-INT-BASE（s_finish/s_finish2 时序） | — | — | — | `gap` S-WB-INT-FP、S-WB-INT-LATE |
| 反馈（FC-WB-FEEDBACK / CK-WB-FEEDBACK） | — | `planned` S-WB-FEEDBACK-VALID | — | — | `planned` S-WB-FEEDBACK-VALID（复位清流水） | `gap` S-WB-FEEDBACK-BITS（bits 未导出） |
| 复位（FC-RESET / CK-RESET） | `planned` S-RESET-IDLE | `planned` S-RESET-CLEAR | — | — | `planned` S-RESET-IDLE、S-RESET-CLEAR；`gap` S-RESET-INFLIGHT | `gap` S-RESET-INFLIGHT（在途取消、数据寄存器/tdata 初值） |

## 4. 独立 oracle 来源、适用范围与区分性样本

下表每行给出 expected 的来源类型、覆盖范围、不覆盖范围以及能区分正确/错误实现的合法样本。由于本轮无独立规格，全部 oracle 标为 `inferred`（由源码/RTL 行为归纳的候选判据）或 `open`（缺合同）；后续实现不得把 DUT 当前读数当作期望值。比较器注错（例如交换 data 半字、去掉符号扩展、忽略门控）只属于 selftest，不计为 DUT 结果。

| 需求 | oracle 来源与状态 | 适用范围 | 不覆盖/待确认 | 区分性样本与错误表现 |
|---|---|---|---|---|
| FC-ACCEPT-IN | 独立输入事务历史 + 允许接收窗口模型，`inferred` | `io_in.ready` 握手、锁存 robIdx/src_0/pdest、AMOCAS.Q 第二 sta 窗口 | 非法 sta uopIdx/尺寸；发射侧更长时序 | 在 `s_invalid` 与活跃非允许态持续 `io_in.valid=1`：正确仅空闲/允许窗口 ready=1，错误实现会误收或丢 pdest2；AMOCAS.Q 两条 sta 用不同 robIdx/src_0 以暴露覆盖 |
| FC-ACCEPT-STD | 独立 4 槽收集、阈值与按尺寸广播模型，`inferred` | uopIdx 0..3 写槽、1/2/4 阈值、`data_valid` 门控与 amo_data/amo_cmp 广播 | 非法 std 序列；内部 `stdCnt/data_valid` 无端口，仅通过请求与字段观察 | 交换 AMOCAS.B/H/W/D 两 std 的 uopIdx 和数据：错槽时 amo_cmp/amo_data 互换；AMOCAS.Q 四槽各填不同 64 位值；非 LR 缺 std 时正确不应发请求 |
| FC-TLB-REQ | 独立 uop 到 dtlb 请求字段与响应过滤模型，`inferred` | 请求 valid 保持、字段来源、首拍忽略、miss 不推进 | `debug.pc`；dtlb 请求无 ready 的消费者合同 | 首拍注入带不同 paddr/excp 的响应，最终非 miss 用另一组值：错误实现采用首拍；连续 miss 后最终非 miss 检查只产生一次写回 |
| FC-TLB-RESP | 独立地址对齐规则（B/H/W/D/Q 尺寸）+ 异常位映射（RISC-V 编号 4/5/6/7/13/15/21/23）+ 地址派生模型，`inferred` | 对齐异常仅一侧、excp_0 pf/af/gpf 映射、paddr/fullva/gpaddr/isForVSnonLeafPTE 锁存 | 未导出异常位；地址高位/50 位宽度语义；响应字段与请求不一致的非法输入 | 同一地址低位置位跨 H/W/D/Q 与 LR/非 LR 组合，检查只置 4 或 6；逐字段单独置 `excp_0` 检查映射不串位；paddr 与 fullva 取不同值区分请求 addr 与 vaddr 来源 |
| FC-SBUF-FLUSH | 独立 flush 电平与等待时序模型，`inferred` | 组合 `flush_sbuffer.valid`、empty=1 直接路径、empty=0 等待与释放 | `isCmo`（无端口）；sbuffer 内部实现 | 在 `s_tlb`/`s_pm`/等待三状态分别扫描 `empty=0/1`：错误实现会在非指定状态拉 flush 或在 empty=0 时提前发缓存请求；empty 延迟多拍后置 1 检查请求出现拍 |
| FC-PM-CLASS | 独立 PMP/PBMT 分类与异常归属模型，`inferred`（需合同替换） | `is_mmio`、PA 访问错误归属 LR/非 LR、skip 路径、对齐/页异常并存的跳过判定 | 未对齐与 MMIO/NC 并存的最终异常位优先级（FC 文本与 RTL skipPm 分支矛盾）；PBMT/PMP 编码绝对值 | 遍历 `pbmt∈{00,01,10,11}` × `pmp.{ld,st,mmio}` 并交换 LR/非 LR：错误实现会混淆 PMA/NC/IO 或把 pmp.ld 归到错误一侧；未对齐+MMIO 组合单独保留 gap |
| FC-CACHE-EXC | 独立错误门控表，`inferred` | `cacheErrorEnable` 门控、`tl_denied` 与 `error/tl_corrupt` 归属 5/7/19 | dcache 错误字段真实语义与契约 | 同一响应在 `cacheErrorEnable=0/1` 成对，错误实现忽略门控；`tl_denied` 与 `error/tl_corrupt` 同时置位，错误实现会漏 denied 优先或同时置 19 |
| FC-REDIRECT | 异常信息置位/清除时序模型，`inferred`（取消语义 `open`） | `exceptionInfo.valid` 随 `atom_override_xtval` 置位并保持、redirect 下一拍清 0、bits 内容 | redirect 是否取消在途 FSM/写回/请求 | 在异常完成后不同拍施加 `io_redirect.valid=1`，采样 valid 当拍/下一拍：错误实现会当拍清或不保持；取消边界不作正确性比较 |
| FC-TRIGGER-CFG | 独立 4 组配置状态与一拍使能延迟模型，`inferred` | `tUpdate` 按 addr 分组写、写后生效拍、`tEnableVec` 一拍延迟 | `tdata` 复位初值；CSR 上游配置时序 | 只改组 j 配置并保持其他组不变，错误实现会串组/覆盖；在到达 `s_pm` 前分别改变 `tEnableVec` 与提前一拍改变，检查当拍旧值与下一拍新值 |
| FC-TRIGGER-MATCH | 独立触发比较/门控/动作优先级模型，`inferred` | matchType 0/2/3 的 50 位比较、store/load 与 isNotLr/isNotSc、select/debugMode/tEnableVec、chain、action 0/1 优先级 | matchType=1、fullva/tdata2 高 14 位、其他 action 编码与 timing 字段 | 地址等于/大于/小于 tdata2 三边界成对；LR/SC/AMO 覆盖 store/load 分支；多组同时命中且 action/triggerCanRaiseBpExp 不同验证优先级；chain 开/关成对；select/debugMode 屏蔽 |
| FC-CACHE-REQ | 独立 op/size/地址/操作数到请求字段生成模型，`inferred` | cmd 映射、块地址/word_idx、按尺寸广播、amo_mask、block_lr/data_valid 门控、背压保持 | dcache 请求常量字段；AtomicWordIO 掩码合同 | 对 B/H/W 使用不同 paddr[2:0] 和 paddr[5:3]；对同一操作交换 rs2/rd 并逐尺寸比较广播；非对称数据检验广播位置；`req.ready=0` 多拍检查字段稳定 |
| FC-CACHE-RESP | 独立响应分支与数据选择模型，`inferred` | miss/replay/等待、移位/符号扩展、SC 取完整数据、响应锁存完成拍 | `id[0]` 成功值语义；响应无 ready 的消费者假设 | 同一 128 位数据在不同 paddr[2:0] 与尺寸下取不同切片；符号位为 1 的字节/半字/字验证扩展；Q 取满 128 位；miss&&replay 与 miss&&!replay 成对 |
| FC-LRSC | 独立 LR/SC 请求与写回数据模型，`inferred` | block_lr 门控、LR 尺寸移位扩展、SC 低 64 位写回、完成次数 | SC success(id[0]) 与 rd 成功值语义；difftest 回调 | 相同响应数据配不同 `id[0]`，检查可观察写回不依赖不可见 success；LR 在 block_lr=1/0 切换；SC 与其他操作同数据比较数据源差异 |
| FC-WB-ROB | 独立写回序列模型，`inferred` | toRob 脉冲次数（1/2/4）、每拍 robIdx/异常位/trigger/isMMIO、状态清理 | 扩展 debug 字段；消费者背压；AMOCAS.Q 第二 sta 迟到 | 普通/AMOCAS 非 Q/AMOCAS.Q 计数成对；异常路径与正常路径字段对比；不同 robIdx/pdest 排查锁存错 |
| FC-WB-INT | 独立 toIntRf 次数/身份/数据半字模型，`inferred` | 普通与 AMOCAS 非 Q 1 次、AMOCAS.Q 2 次、pdest1/pdest2、低/高 64 位、valid 相位 | `toFpRf` 写回有效（无端口）；第二 sta 迟到 | AMOCAS.Q 令 pdest1≠pdest2 且高低半字可区分；普通与 AMOCAS 非 Q 仅 1 次；核对 s_extra_wb 不产生额外 toIntRf |
| FC-WB-FEEDBACK | 独立两级寄存延迟模型，`inferred` | `feedbackSlow.valid` 两拍延迟、异步复位清零、与 ready/fire 无关 | hit/robIdx/sqIdx/lqIdx 身份位 | 单拍、连续多拍、与 `io_in.ready=0` 重叠、复位中断后恢复四类序列逐拍比较；错误实现按 fire 或一拍延迟会在边界暴露 |
| FC-RESET | 独立复位控制状态清空模型，`inferred`（在途取消/初值 `open`） | 空闲输出、`atom_override_xtval`/`trigger`/`tEnableVec`/反馈流水等可观察清零、复位后首事务 | 在途复位取消副作用、数据寄存器与 tdata 初值 | 复位前保持 `exceptionInfo.valid=1` 与 `tEnableVec=1`，复位后检查清 0 与无旧触发；空闲复位与完成后复位成对；在途复位场景保留 gap |

## 5. 场景与行为矩阵

下面的 YAML 块是本阶段的机器可读产物。`scenarios` 每项有唯一 id、单个 requirement、硬件端口级 stimulus/expected/oracle/completion 与 status；`behavior_matrix` 每行有唯一 id、同 FC 的 scenario 与 checkpoint、非空 outcome 和 status。`planned` 只用于 `active` 场景；`gap`/`out-of-domain` 均给出 reason。

```yaml
kind: verification
dut: AtomicsUnit
scenarios:
- id: S-ACCEPT-IN-IDLE
  requirement: FC-ACCEPT-IN
  status: active
  stimulus: 复位释放后空闲态 s_invalid 下，发射级在 io_in 端口置 valid=1 一拍并提供合法非 AMOCAS.Q sta uop（fuOpType 为合法 LR/SC/AMO，src_0 取可区分地址，robIdx
    与 pdest 取唯一值）；同时发射级在 io_storeDataIn_0/1 按所需数量送 std（普通 1 个 uopIdx=0）。激活条件为时钟上升沿 io_in.valid && io_in.ready；随后由 dtlb/dcache/sbuffer
    端提供合法响应使事务完成。
  expected: 空闲 s_invalid 时 io_in.ready=1；该上升沿唯一接受一次并进入 s_tlb_and_flush_sbuffer_req；锁存的 src_0 作为 vaddr/rs1 出现在 io_dtlb_req.fullva/vaddr，robIdx
    出现在 dtlb.debug_robIdx 与 toRob.robIdx，pdest 出现在 toIntRf.pdest；完成时恰好一次 toRob 与一次 toIntRf 且无额外接受或写回。
  oracle: 独立输入事务历史与允许接收窗口模型（inferred，由 FC-ACCEPT-IN 与端口时序推导；不读 DUT 内部 state/pdest 寄存器）。
  completion: 观察到一次真实接受和该事务一次 toRob、一次 toIntRf 比较后，FSM 回空闲且下一拍可再次接受；无未偿还事务或额外脉冲。
- id: S-ACCEPT-IN-BUSY
  requirement: FC-ACCEPT-IN
  status: active
  stimulus: 接受一笔合法非 AMOCAS.Q sta 事务后，使其停留在活跃状态（分别在 TLB 请求、s_pm/冲刷等待、s_cache_req 背压、s_cache_resp 等待期间），在这些拍保持 io_in.valid=1
    并提供另一条字段可区分的新合法 sta uop（src_0/robIdx/pdest 不同）；在原事务完成后继续保持 io_in.valid 观察接受时刻。
  expected: 非 AMOCAS.Q 的活跃状态期间 io_in.ready=0 且不发生第二次接受、不覆盖在途 uop 的 robIdx/src_0/fuOpType、不发起新事务请求或写回；只有回到 s_invalid 后的下一个上升沿才接受等待中的新
    sta 一次，新事务使用其自身字段完成。
  oracle: 独立事务历史 + 允许接收窗口模型（inferred）。
  completion: 原事务按预测次数完成；等待的新事务被接受并恰好一次写回；总接受次数等于注入的合法事务数，无额外事务。
- id: S-ACCEPT-IN-Q
  requirement: FC-ACCEPT-IN
  status: active
  stimulus: 复位后向 io_in 送 AMOCAS.Q 首条 sta uop（sta uopIdx=0，pdest=pdest1，src_0=rs1，robIdx=rA）；在其 FSM 活跃期间、于 s_finish2 之前向 io_in
    送第二条 sta uop（sta uopIdx=2，pdest=pdest2≠pdest1，robIdx=rB≠rA，src_0=rs1B≠rs1A）；四条 std（uopIdx 0..3）按合法顺序送齐。在第二条 sta 到达前、收齐
    pdest1/pdest2 后分别探测 io_in.ready；dcache 返回 128 位可区分高/低 64 位的数据。
  expected: AMOCAS.Q 活跃且 pdest1Valid/pdest2Valid 未同时为 1 时 io_in.ready=1；第二条 sta 在上升沿被接受后 pdest2 锁存、pdest2Valid 置位并关闭 ready；首条
    sta 的 robIdx/src_0/fuOpType 不被第二条覆盖（最终 toRob.robIdx=rA、dtlb 请求用 src_0=rs1）；二次 toIntRf 的 pdest 依次为 pdest1 与 pdest2；完成 4
    次 toRob 与 2 次 toIntRf 后回空闲。
  oracle: 独立 AMOCAS.Q 写回序列与输入 sta 历史模型（inferred）。
  completion: 4 次 toRob 与 2 次 toIntRf 逐一比较完成且回空闲；无额外接受/请求/写回。
- id: S-ACCEPT-IN-ILLEGAL
  requirement: FC-ACCEPT-IN
  status: out-of-domain
  stimulus: 提供非法 sta 编码：sta uopIdx 不为 0/2（如 1 或 3）、fuOpType 为未支持操作或尺寸、或在非 AMOCAS.Q 活跃状态强行保持 io_in.valid 直到接受。
  expected: 不定义合法功能预期；不将 DUT 响应判为 PASS/FAIL 功能结果。
  oracle: 无；合法 uop 编码与顺序由发射/重命名级保证，生成 RTL 未保留源码断言（OBS-ASSERTS）。
  completion: 仅作为合法域外声明，不要求执行；取得发射级编码合同或新增断言后再评估。
  reason: 非法 sta 编码/未支持尺寸的输入行为不属于本层合法功能域；源码 assert 在生成 RTL 中未保留（OBS-ASSERTS），不能作为正常功能证据。
- id: S-ACCEPT-STD-NONCAS
  requirement: FC-ACCEPT-STD
  stimulus: 对普通非 AMOCAS 操作（覆盖 LR、SC、AMO swap/add/xor/and/or/min/max/minu/maxu 与 B/H/W/D 尺寸）接受 sta 后，通过两路 io_storeDataIn_0/1
    送 1 个合法 std（fuOpType uopIdx=0，src_0=可区分操作数），分别覆盖在 sta 后首拍、TLB 请求期间到达以及 LR 的 std 晚于请求时刻到达；随后提供合法 dtlb/dcache/sbuffer 响应。
  expected: uopIdx=0 的 std 写入所需槽并计入 stdCnt；对 LR，io_dcache_req.valid 只取决于 !block_lr 与 s_cache_req，不等待 std；对非 LR，请求在 std 数量达到
    1 且 data_valid 寄存置位后才在 s_cache_req 拉高，不在 std 到达前出现；amo_data/amo_cmp 按操作尺寸广播该输入操作数；事务恰好一次请求握手。
  oracle: 独立单 std 槽收集与按尺寸广播模型 + 请求时序门控模型（inferred）。
  completion: 每种覆盖的操作/尺寸/到达时刻事务均完成一次请求握手与一次写回，std 槽数据广播比较通过，无重复收集或提前请求。
  status: active
- id: S-ACCEPT-STD-CAS-D
  requirement: FC-ACCEPT-STD
  stimulus: 对 AMOCAS.B/H/W/D 各尺寸，在 sta 接受后送 2 个 std：一路 uopIdx=0（rd 比较值）和一路 uopIdx=1（rs2 写入值），覆盖同拍分别经 io_storeDataIn_0 与 io_storeDataIn_1
    同时到达、以及不同拍先后到达；两个 64 位值选取可区分且符号位有 0/1 的位型；随后 dtlb/dcache 返回合法响应。
  expected: uopIdx=0/1 分别写入 rd_l/rs2_l 槽，stdCnt 每拍按有效路数累加；达到 2 后 data_valid 置位；dcache_req.amo_cmp 广播 uopIdx=0 的 rd、amo_data
    广播 uopIdx=1 的 rs2，mask/cmd 按 CAS 尺寸生成；请求不在两个 std 收齐前发起；同拍双路与分拍结果一致。
  oracle: 独立 CAS 双操作数槽与广播模型（inferred）。
  completion: 每种尺寸/到达方式事务请求一次握手、完成 2 次 toRob 与 1 次 toIntRf 并回空闲；amo_data/amo_cmp 逐字节比较正确。
  status: active
- id: S-ACCEPT-STD-CAS-Q
  requirement: FC-ACCEPT-STD
  stimulus: 对 AMOCAS.Q，接受两条 sta 后送 4 个 std：uopIdx=0(rd_l)、1(rs2_l)、2(rd_h)、3(rs2_h)，覆盖 4 个分散拍以及部分同拍双路到达；四个 64 位值互不相同；dtlb/dcache
    返回合法响应。
  expected: 四槽分别保存对应 uopIdx 的 src_0；stdCnt 累计至 4 才置 data_valid；未满 4 个前 dcache_req.valid=0；满后请求 amo_data={rs2_h,rs2_l}、amo_cmp={rd_h,rd_l}（128
    位）、amo_mask=0xFFFF、cmd=M_XA_CASQ；事务完成 4 次 toRob 与 2 次 toIntRf。
  oracle: 独立 128 位 CAS 四槽拼接与阈值模型（inferred）。
  completion: 四槽拼接与 128 位字段逐一比较正确，请求一次握手，4 次 toRob、2 次 toIntRf 后回空闲。
  status: active
- id: S-ACCEPT-STD-ILLEGAL
  requirement: FC-ACCEPT-STD
  stimulus: 在 data_valid 已置位后继续送 std、同一拍两路送相同 uopIdx、重复发送同一 uopIdx、或 std 数量超过 4/所需阈值。
  expected: 不定义合法功能预期；不判为 DUT 功能结果。
  oracle: 无；发射级保证合法 std 序列；生成 RTL 无对应断言（OBS-ASSERTS）。
  completion: 仅域外声明，不要求执行。
  status: out-of-domain
  reason: 重复/超量/data_valid 后 std 属非法输入，源码 assert（OneHot、stdCnt<=4、禁止重收）在生成 RTL 未保留（OBS-ASSERTS）。
- id: S-TLB-REQ-FIELDS
  requirement: FC-TLB-REQ
  stimulus: 复位后通过 io_in 分别接受 LR 与非 LR（SC/AMO/AMOCAS）合法 sta，并配齐 std（LR 可无）；src_0 取不同地址、robIdx 取不同值、fuOpType 覆盖不同操作码与尺寸；在 io_dtlb_resp
    给出最终非 miss 响应前，逐拍观察 io_dtlb_req。
  expected: 接受 sta 后下一拍 io_dtlb_req.valid=1，并在 s_tlb_and_flush_sbuffer_req 期间持续保持；字段 vaddr=src_0[49:0]、fullva=src_0[63:0]、cmd=LR?atom_read:atom_write、debug_robIdx=输入
    robIdx；在空闲、s_pm、s_cache_req、s_cache_resp、完成等非请求状态 io_dtlb_req.valid=0；接受非 miss 响应后下一拍离开请求状态。
  oracle: 独立 uop 到 dtlb 请求字段模型（inferred）。
  completion: 每笔事务比较 dtlb.req 字段与 valid 进出状态拍，最终恰好一次进入后续完成并一次写回；无额外 dtlb 请求波次。
  status: active
- id: S-TLB-REQ-FILTER
  requirement: FC-TLB-REQ
  stimulus: 进入 s_tlb_and_flush_sbuffer_req 首拍（have_sent_first_tlb_req=0）由 dtlb 端在 io_dtlb_resp 送一组合法响应（miss=0，带可区分 paddr/excp/fullva
    值）；随后连续送若干 miss 响应（可带另一组不同 paddr/excp/fullva），最后送最终非 miss 响应；覆盖 LR 与非 LR。
  expected: 首拍响应不决定后续 paddr/fullva/异常且不推进状态；miss 响应不推进状态、io_dtlb_req.valid 保持、期间不产生 toRob/toIntRf 或 dcache 请求；最终非 miss 响应被接受后下一拍进入
    s_pm，后续仅使用最终非 miss 响应的字段，并恰好一次完成写回。
  oracle: 独立响应过滤/最终响应决定模型（inferred）。
  completion: 观察首拍/miss 期间无推进和提前完成，最终非 miss 后只发生一次完成路径；每笔事务写回一次。
  status: active
- id: S-TLB-REQ-DEBUG
  requirement: FC-TLB-REQ
  stimulus: 观察 io_dtlb_req 的调试信息（源码 uop.pc 与 debug 字段）在请求拍的取值。
  expected: 取决于 dtlb debug 合同；生成 RTL 仅导出 debug_robIdx，未导出 debug.pc。
  oracle: 无；缺 dtlb 调试接口合同/全芯片接线证据（OBS-DTLB-DEBUG）。
  completion: 取得 dtlb debug 合同或导出 debug.pc 的 wrapper 后补充比较；当前不可观察。
  status: deferred
  reason: io_dtlb_req.debug.pc 未导出（OBS-DTLB-DEBUG），无法从实际端口核对调试 PC 语义。
- id: S-TLB-RESP-ALIGN
  requirement: FC-TLB-RESP
  stimulus: 对 B/H/W/D/Q 各尺寸与 LR/非 LR 事务，在 io_dtlb_resp 送非 miss 响应，resp.fullva 与原请求地址一致且覆盖各尺寸对齐/未对齐低位组合（B 任意；H bit0=1；W bits[1:0]
    非 0；D bits[2:0] 非 0；Q bits[3:0] 非 0）；pbmt 合法、pmp 无异常、触发屏蔽；响应后观察异常输出与是否发起 dcache 请求。
  expected: 对齐判断按操作尺寸检查地址低位；未对齐时 LR 仅置 loadAddrMisaligned(4)、非 LR 仅置 storeAddrMisaligned(6)，对侧位不置；未对齐事务走 skipPm 在 s_pm 后进入
    s_finish、不发起 dcache 请求、产生一次 toRob 并置 atom_override_xtval（io_exceptionInfo.valid=1）；对齐事务不置对齐异常并进入缓存请求流程。
  oracle: 独立尺寸对齐规则（B 任意、H 2B、W 4B、D 8B、Q 16B）与输入地址（inferred 端口映射）。
  completion: 每个尺寸与 LR/非 LR 的对齐/未对齐样本均比较异常位与是否出现 dcache 请求；未对齐事务恰好一次写回，对齐事务按正常流程一次完成。
  status: active
- id: S-TLB-RESP-PF
  requirement: FC-TLB-RESP
  stimulus: 在 io_dtlb_resp 送非 miss 且对齐的响应，对 excp_0 的 pf.ld、pf.st、af.ld、af.st、gpf.ld、gpf.st 分别单独置位、组合置位以及全 0 对照，覆盖 LR 与非 LR；paddr_0/gpaddr_0/fullva/isForVSnonLeafPTE
    取可区分值；观察 s_pm 后的完成和异常输出。
  expected: pf.ld->loadPageFault(13)、pf.st->storePageFault(15)、af.ld->loadAccessFault(5)、af.st->storeAccessFault(7)、gpf.ld->loadGuestPageFault(21)、gpf.st->storeGuestPageFault(23)
    逐位映射，未置位字段对应异常位为 0；任一页/访问/guest 异常时跳过 dcache 请求，下一拍进入 s_finish 并置 out_valid/atom_override_xtval，toRob 异常向量与 exceptionInfo
    一致；exceptionInfo 的 robIdx/vaddr/gpaddr/isForVSnonLeafPTE 来自当前事务与响应。
  oracle: 独立 RISC-V 异常编号映射表与响应字段模型（inferred 端口映射）。
  completion: 每个异常字段/组合比较异常位与 exceptionInfo/toRob 字段，异常事务恰好一次写回且无 dcache 请求；全 0 对照走正常流程。
  status: active
- id: S-TLB-RESP-FIELDS
  requirement: FC-TLB-RESP
  stimulus: 非 miss dtlb 响应携带与请求不同的 paddr_0、gpaddr_0、fullva（与请求地址一致的低位用于对齐）、isForVSnonLeafPTE 取值；覆盖正常完成（无异常、对齐）与异常路径（如页错误）两种事务；观察后续
    dcache_req.addr/vaddr/word_idx 与 exceptionInfo 输出。
  expected: 锁存 paddr=paddr_0[47:0]、gpaddr=gpaddr_0[63:0]、vaddr/fullva=resp.fullva、isForVSnonLeafPTE=resp.isForVSnonLeafPTE；正常路径中
    dcache_req.addr={paddr[47:6],6'b0}、vaddr={fullva[49:6],6'b0}、word_idx=paddr[5:3]；异常路径中 io_exceptionInfo 的 robIdx、vaddr(=fullva)、gpaddr、isForVSnonLeafPTE
    与响应一致并在 valid=1 时稳定；每笔事务恰好一次写回。
  oracle: 独立地址派生与响应字段锁存模型（inferred）。
  completion: 正常与异常事务各验证地址派生/exceptionInfo 字段，完成一次写回；无额外事务。
  status: active
- id: S-TLB-RESP-EXCVEC
  requirement: FC-TLB-RESP
  stimulus: 检查异常向量完整位宽与稀疏位在消费者侧的语义。
  expected: 生成 RTL 仅导出异常稀疏位 23/21/19/15/13/7/6/5/4/3 共 10 位；其余位恒 0 属实现推断，缺独立异常 Bundle/消费者合同。
  oracle: 无；缺异常向量 Bundle/ROB 消费者合同（OBS-EXCVEC）。
  completion: 取得完整异常向量/消费者合同或结构证明后再补充检查；当前保留 gap。
  status: deferred
  reason: 未导出异常向量位的消费者语义与恒 0 结构证明缺失（OBS-EXCVEC），不能把端口裁剪当作需求已满足。
- id: S-SBUF-EMPTY
  requirement: FC-SBUF-FLUSH
  stimulus: 复位后发起合法无异常、对齐、触发屏蔽、PMP/PBMT 正常的 LR 与 AMO 事务；sbuffer 端在整个事务期间向 io_flush_sbuffer.empty 保持 1；dtlb 返回非 miss 正常响应；观察
    s_pm 到 s_cache_req 的过渡与 io_flush_sbuffer.valid。
  expected: empty=1 时任何状态下 io_flush_sbuffer.valid=0；s_pm 分类无异常且 empty=1 时下一拍直接进入 s_cache_req 并拉高 io_dcache_req.valid（满足门控后）；事务不进入
    s_wait_flush_sbuffer_resp 停顿，最终一次请求握手与一次写回。
  oracle: 独立 sbuffer flush/empty 时序模型（inferred）。
  completion: 观察 flush.valid=0、s_pm 下一拍出现缓存请求、事务完成一次写回；无多拍等待或额外 flush。
  status: active
- id: S-SBUF-WAIT
  requirement: FC-SBUF-FLUSH
  stimulus: 对合法无异常事务，在 s_tlb_and_flush_sbuffer_req 与 s_pm 期间由 sbuffer 端将 io_flush_sbuffer.empty 保持 0 多拍，观察 io_flush_sbuffer.valid；在进入
    s_wait_flush_sbuffer_resp 后继续让 empty=0 若干拍（期间记录是否出现 dcache_req.valid），再将 empty 置 1；覆盖 LR 与 AMO、empty 在不同延迟拍释放。
  expected: 在状态属于 {s_tlb_and_flush_sbuffer_req,s_pm,s_wait_flush_sbuffer_resp} 且 empty=0 时 io_flush_sbuffer.valid 组合为高；empty=1
    或其它状态时为 0；s_pm 观察到 empty=0 进入 s_wait_flush_sbuffer_resp；等待期间 empty=0 时 io_dcache_req.valid=0；empty=1 被采样的下一拍进入 s_cache_req
    并发起请求；最终事务完成一次写回，无丢失 flush 或提前请求。
  oracle: 独立 flush 组合逻辑与等待/释放时序模型（inferred）。
  completion: 逐拍比较 flush.valid/empty/请求出现拍；empty 释放后事务恰好一次请求握手与一次写回。
  status: active
- id: S-SBUF-CMO
  requirement: FC-SBUF-FLUSH
  stimulus: 观察 io_flush_sbuffer 的 isCmo 字段在冲刷请求时的值。
  expected: 源码/RTL 定义 isCmo 恒 false，但生成 RTL 未导出该字段，无法从实际端口验证。
  oracle: 无；缺 sbuffer 消费者合同或 wrapper 字段接线证据。
  completion: 取得 sbuffer flush 合同/导出 isCmo 的 wrapper 后补充检查；当前为观察缺口。
  status: deferred
  reason: io_flush_sbuffer.isCmo 恒 false 无导出端口，本层实际端口无法观察（design 7.1）。
- id: S-PM-MMIO
  requirement: FC-PM-CLASS
  stimulus: 事务经 dtlb 非 miss 正常响应进入 s_pm；对齐地址且 excp_0 全 0、触发屏蔽（tEnableVec=0）；由 pmp 端驱动 io_pmpResp.ld/st/mmio 与 dtlb 的 pbmt_0
    取值为 {PMA(00),NC(01),IO(10),11} × {ld,st,mmio} 组合，覆盖 LR 与非 LR；观察 toRob/toIntRf/exceptionInfo 与 dcache_req.valid。
  expected: is_mmio=pbmt==IO || (pbmt==PMA && pmp.mmio)，并在 toRob.debugInfo_isMMIO 输出；exception_pa_mmio_nc=pmp.mmio||pbmt==IO||pbmt==NC；存在
    exception_pa_mmio_nc 或 pmp.ld 或 pmp.st 时不发起 dcache 请求、下一拍进入 s_finish、置 out_valid 与 atom_override_xtval（exceptionInfo.valid=1）；无
    PA 异常的组合正常进入 s_cache_req 并完成；每笔恰好一次 toRob 与一次 toIntRf。
  oracle: 独立 PMP/PBMT 分类与 is_mmio/异常跳过模型（inferred，待 PMP/PBMT 合同确认）。
  completion: 每个组合比较 is_mmio、是否跳过缓存请求与异常输出；异常事务一次写回，正常事务一次请求+写回。
  status: active
- id: S-PM-AFATTR
  requirement: FC-PM-CLASS
  stimulus: 进入 s_pm 时地址对齐、excp_0 全 0、无触发断点（skipPm=0）；仅驱动一个 PA 相关输入：pmp.ld=1、或 pmp.st=1、或 pmp.mmio=1、或 pbmt=NC、或 pbmt=IO，分别对
    LR 与非 LR；每次观察 exceptionVec 输出位与完成行为。
  expected: 在 !skipPm 路径下：loadAccessFault(5) 置位当且仅当（pmp.ld || exception_pa_mmio_nc）且为 LR；storeAccessFault(7) 置位当且仅当 pmp.st
    或（(pmp.ld || exception_pa_mmio_nc) 且非 LR）；pmp.st 只影响 storeAccessFault 不影响 LR 的 loadAccessFault；这些组合同时因 exception_pa 跳过
    dcache 请求并进入 s_finish 置 atom_override_xtval；每笔恰好一次 toRob。
  oracle: 独立 LR/非 LR 访问错误归属模型（inferred，待 PMP/PBMT 合同确认）。
  completion: 逐组合核对 5/7 位的置位与不置位、无 dcache 请求、一次写回。
  status: active
- id: S-PM-PRIORITY
  requirement: FC-PM-CLASS
  stimulus: 进入 s_pm 时分别及交叉存在：TLB 页/访问/guest 异常、对齐异常、触发断点（预先配置命中并满足 tEnableVec/select/debugMode 条件）、以及无异常对照；覆盖 LR/非 LR 与多个异常位组合；观察
    toRob/exceptionInfo、trigger/breakPoint 与 dcache_req.valid。
  expected: 当存在 skipPm（触发断点或对齐异常）、任一 exception_va（页/访问/guest 异常）或 exception_pa（pmp.st/ld/exception_pa_mmio_nc）时，不发起 dcache
    请求，下一拍进入 s_finish 并置 out_valid 与 atom_override_xtval；s_pm 锁存 trigger=triggerAction 与 exceptionVec.breakPoint(3)=triggerBreakpoint；无上述条件时正常进入
    s_cache_req 或 s_wait_flush_sbuffer_resp；异常事务每笔一次 toRob 一次 toIntRf，均无缓存请求。
  oracle: 独立优先级布尔模型（inferred；未对齐与 MMIO/NC 并存的更细优先级另列为 gap）。
  completion: 每个组合比较是否跳过缓存、trigger/breakPoint、完成次数与 exceptionInfo.valid；无异常对照走正常流程。
  status: active
- id: S-PM-MISALIGN-MMIO
  requirement: FC-PM-CLASS
  stimulus: 构造未对齐地址（如 W bits[1:0]=01）且同时 pmp.mmio=1 或 pbmt=NC/IO 的事务进入 s_pm，对 LR 与非 LR 观察 load/storeAddrMisaligned(4/6) 与
    load/storeAccessFault(5/7) 的最终位组合及是否发起缓存请求。
  expected: 待独立优先级合同确认：FC 文本称 MMIO/NC 应清除对齐位并报访问错误，但 RTL 的 skipPm 分支使 !skipPm 清除条件在未对齐时不执行；两种结果均可能，当前不定义唯一正确值。
  oracle: 无独立异常优先级合同；需 PMP/PBMT/异常负责人确认 PA 访问错误与地址未对齐的优先级。
  completion: 取得合同后补充成对实验并比较最终异常位；当前不得判定 PASS。
  status: deferred
  reason: 缺少独立异常优先级合同；FC-PM-CLASS 文本与生成 RTL 的 skipPm/!skipPm 路径对未对齐与 MMIO/NC 并存时是否清除对齐位不一致，需负责人确认后才能定义 expected。
- id: S-CACHE-EXC
  requirement: FC-CACHE-EXC
  stimulus: 事务正常通过 s_pm 进入 s_cache_req 并完成请求握手；在 s_cache_resp 由 dcache 端送非 miss 响应，遍历 (resp.error, tl_error.tl_denied, tl_error.tl_corrupt)
    组合（含全 0 对照）与 csrCtrl.cacheErrorEnable=0/1，覆盖 LR 与非 LR；其他响应数据/id 保持正常以隔离错误；观察 toRob 异常位 5/7/19 与完成。
  expected: canTriggerCacheError=(error || tl_error.orR) && cacheErrorEnable；enable=0 时缓存错误响应不置 5/7/19；enable=1 且 tl_denied
    时 LR 置 loadAccessFault(5)、非 LR 置 storeAccessFault(7)，不置 hardwareError(19)；enable=1 且 (error||tl_corrupt) 且 !tl_denied
    时置 hardwareError(19)；tl_denied 与 error/tl_corrupt 并存时仍只按 denied 置 5/7 且不置 19；每笔事务一次 toRob 一次 toIntRf。
  oracle: 独立错误门控与异常归类表（inferred，待 dcache/CSR 合同确认）。
  completion: 每种组合比较异常位 5/7/19 与写回次数；无额外异常或提前完成。
  status: active
- id: S-REDIRECT-EXINFO
  requirement: FC-REDIRECT
  stimulus: 构造异常路径事务（TLB 页错误、访问错误或对齐异常）使 s_pm 置 atom_override_xtval 并进入 s_finish；向 io_exceptionInfo 对应输出提供可区分 robIdx/vaddr/gpaddr/isForVSnonLeafPTE/异常位；在无
    redirect 时保持若干拍观察 valid；随后在异常路径完成后不同拍由重定向端在 io_redirect.valid 施加一拍高电平；再发起下一正常事务。
  expected: 异常路径置位后 io_exceptionInfo.valid=1 并保持（atom_override_xtval=1）；io_exceptionInfo 的 robIdx/vaddr/gpaddr/isForVSnonLeafPTE
    与异常稀疏向量与当前异常事务一致并在 valid=1 期间稳定；io_redirect.valid 上升沿后的下一拍 exceptionInfo.valid 清 0；取消 FSM/写回语义不在此场景判定。
  oracle: 独立异常信息置位/保持/清除时序模型（inferred；取消边界保持 open）。
  completion: 每笔异常事务观察 valid 置位、保持与 redirect 后下一拍清 0 并比较 bits；异常事务按当前 RTL 完成一次 toRob/toIntRf 仅作记录，不作为取消正确性判定。
  status: active
- id: S-REDIRECT-CANCEL
  requirement: FC-REDIRECT
  stimulus: 在事务处于 TLB 等待、s_cache_req、s_cache_resp 或 s_finish 等路径时施加 io_redirect.valid=1，观察 redirect 后是否继续产生 dcache 请求、toRob/toIntRf
    写回或 exceptionInfo，以及下一笔事务是否受影响。
  expected: 待 ROB/后端取消合同确认：应取消哪些在途事务、是否禁止已进入 s_finish/s_cache 的请求与写回、exceptionInfo 保持/清除时序；RTL 当前仅清 atom_override_xtval，不清
    FSM/out_valid/exceptionVec/stdCnt。
  oracle: 无独立取消合同（FC-REDIRECT basis=open）。
  completion: 取得 ROB/后端取消边界合同后补充成对实验与比较；当前不得判定 PASS。
  status: deferred
  reason: FC-REDIRECT basis=open；RTL 只清 atom_override_xtval 而不清 FSM/out_valid/exceptionVec，在途重定向的取消范围与副作用缺独立合同。
- id: S-TRIGGER-CFG-WRITE
  requirement: FC-TRIGGER-CFG
  stimulus: 在事务开始前通过 io_csrCtrl.memTrigger.tUpdate 在上升沿按 addr[1:0]=0、1、2、3 依次写入四组互不相同的 tdata 配置（matchType/select/action/chain/store/load/tdata2
    可区分），每轮仅修改一组、其余组保持，并把 tEnableVec 置为对应该组的合法使能；随后在 s_pm 用与该组 tdata2 匹配的 fullva 发起事务，观察 toRob.trigger 与 breakPoint。
  expected: 每次 tUpdate.valid 只把 tdata 写入 addr[1:0] 指定组，不覆盖其他组；后续匹配结果反映最近写入并保持的配置；在仅改变一组的成对实验中只有该组对应的命中/动作变化，其他组配置不被串改；四组均可独立配置并影响匹配；事务按配置产生预测的
    trigger/breakPoint 或正常完成。
  oracle: 独立 4 组配置状态模型与匹配模型（inferred）。
  completion: 四组配置分别写入并被后续匹配区分，观察 trigger/breakPoint 与是否跳过缓存；每轮事务完成一次写回。
  status: active
- id: S-TRIGGER-CFG-DELAY
  requirement: FC-TRIGGER-CFG
  stimulus: 配置一组匹配某地址且 store/load 使能的触发（tdata 已写入，tEnableVec=0），发起事务让 fullva 在 TLB 响应拍有效；在到达含匹配判定的拍前分别将 tEnableVec 由 0->1
    或 1->0，并在输入变化当拍与下一拍使事务的 fullva 处于判定拍；另在 tUpdate.valid 写配置的当拍与下一拍安排匹配事务。全部按合法时序安排；观察 toRob.trigger/breakPoint 与跳过缓存。
  expected: tEnableVec 输入每拍被寄存一拍：变化当拍的匹配仍使用旧值，下一拍起才使用新值；tUpdate.valid 在上升沿写 tdata，写拍当拍匹配不因新配置改变，下一拍起按新配置匹配；配置/使能变化导致的可区分命中差异与模型一致；事务完成一次写回。
  oracle: 独立配置写入拍与一拍使能延迟模型（inferred）。
  completion: 逐拍比较变化当拍与下一拍的命中/trigger 输出，验证延迟；每笔事务完成一次写回。
  status: active
- id: S-TRIGGER-CFG-TDATA
  requirement: FC-TRIGGER-CFG
  stimulus: 复位后未通过 tUpdate 写入任何 tdata 即启用 tEnableVec 并发起匹配地址事务。
  expected: tdata 复位初值不定义；合法环境应在使用前完成 CSR 配置。
  oracle: 无；由 CSR/上层保证 tdata 初值与先写后用。
  completion: 仅域外声明，不要求执行；取得 CSR 合同后再评估。
  status: out-of-domain
  reason: tdata 寄存器不随异步复位初始化（design 7.1/FC-TRIGGER-CFG），复位初值与未配置匹配由 CSR/上层承担，本 DUT 无读回端口也不定义其初值。
- id: S-TRIGGER-MATCH-CMP
  requirement: FC-TRIGGER-MATCH
  stimulus: 预先写入并使用一组/多组触发配置，覆盖 matchType=0(相等)、2(>=)、3(<)；对每组设置 store/load 使能并覆盖 LR、SC、AMO（isNotLr/isNotSc 组合）；fullva 与 tdata2
    覆盖低位 [49:0] 的等于、大于、小于三边界及不相等值；另覆盖 select=1、debugMode=1、tEnableVec=0 的屏蔽；地址低位 padding 合法，不改变比较低位；观察 toRob.trigger/breakPoint
    与是否跳过缓存请求。
  expected: store_hit=!select&&!debugMode&&isNotLr&&Cmp(fullva[49:0],tdata2[49:0],matchType)&&tEnableVec&&store；load_hit=!select&&!debugMode&&isNotSc&&Cmp(...)&&tEnableVec&&load；hit=store_hit||load_hit；matchType=0
    等值、2 大于等于、3 小于在边界处正确；LR 不触发 store 分支、SC 不触发 load 分支、AMO 两类分支按使能可触发；select/debugMode/tEnableVec=0 时屏蔽命中；命中按动作优先级影响 trigger/breakPoint/skipPm，未命中正常进入缓存请求。
  oracle: 独立触发比较/门控模型（inferred；matchType 1 与高位比较另列 gap）。
  completion: 每个比较边界/操作类型/屏蔽条件样本比较 trigger/breakPoint 与是否跳过缓存，每笔事务完成一次写回。
  status: active
- id: S-TRIGGER-MATCH-ACT
  requirement: FC-TRIGGER-MATCH
  stimulus: 配置多组触发，覆盖 chain=0/1 组合、action 取 0、1、其他值、triggerCanRaiseBpExp=0/1、多个触发组同时命中与先后 chain 命中/不命中、以及无命中对照；地址/使能/select/debugMode
    满足合法匹配条件；观察 toRob.trigger、异常 bit3(breakPoint)、是否发起 dcache 请求与完成拍。
  expected: backendTriggerCanFireVec 由各命中按 chain 顺序门控并延迟一拍形成；动作优先级为：任一可触发组 action==1 -> triggerAction=0x1；否则任一可触发组 action==0
    且 triggerCanRaiseBpExp=1 -> 0xA；否则 0xF；triggerAction∈{0,0xA,1} 为断点时 s_pm 锁存 trigger=triggerAction、exceptionVec.breakPoint(3)=1
    并因 skipPm 直接进入 s_finish 不发起缓存请求；无命中时 trigger=0xF、breakPoint=0，正常进入缓存流程；每笔完成一次 toRob/toIntRf。
  oracle: 独立 chain 门控与 action 优先级模型（inferred；扩展 action 编码另列 gap）。
  completion: 对 chain、action 优先级、triggerCanRaiseBpExp、多组并发与无命中样本逐一比较 trigger/breakPoint/是否跳过缓存与写回次数。
  status: active
- id: S-TRIGGER-MATCH-UNSPEC
  requirement: FC-TRIGGER-MATCH
  stimulus: 配置 matchType=1 的触发；配置 fullva/tdata2 仅在 [63:50] 高位不同而 [49:0] 相同；配置 action 为 0/1 之外的值（如 2..0xF）；观察触发命中与 trigger
    输出。
  expected: 生成 RTL 中 matchType=1 恒不匹配、比较仅使用 [49:0]、action 仅 0/1 分支生效；缺少 Sdtrig/TriggerCmp/CSR 独立合同，无法判定这些裁剪/编码是否满足需求。
  oracle: 无；需 SdtrigExt/TriggerCmp、action 编码与 50/64 位比较宽度的独立合同（OBS-TRIGGER）。
  completion: 取得 Sdtrig/CSR 合同后补充定向比较；当前仅记录 RTL 观察，不作独立正确性判定。
  status: deferred
  reason: 生成 RTL 仅比较 [49:0]、matchType=1 恒不匹配且 action 只实现 0/1 分支，缺少 SdtrigExt/TriggerCmp/CSR 合同（OBS-TRIGGER）。
- id: S-CACHE-REQ-OP
  requirement: FC-CACHE-REQ
  stimulus: 对 LR、SC 及 AMO swap/add/xor/and/or/min/max/minu/maxu 与 AMOCAS B/H/W/D/Q 发送合法 sta/std；由 dtlb 提供可区分 paddr 与 fullva，选用覆盖
    B/H/W 不同 paddr[2:0] 与 paddr[5:3] 的地址；操作数与 cmp/rd 取可区分位型；dcache 端先把 io_dcache_req.ready 拉低若干拍再拉高；在 req.valid&&req.ready
    上升沿观察全部请求字段与拍号。
  expected: req.cmd 按 opcode 与 CAS 尺寸映射为 M_XLR/M_XSC/M_XA_SWAP/ADD/XOR/AND/OR/MIN/MAX/MINU/MAXU 或 CASB/H/W/D/Q；vaddr={fullva[49:6],6'b0}、addr={paddr[47:6],6'b0}、word_idx=paddr[5:3]；amo_data
    按尺寸广播 rs2（B 16字节、H 8半字、W 4字、D 2双字、Q 128位）；amo_cmp 按尺寸广播 rd；amo_mask 为 B 1<<paddr[2:0]、H 3<<paddr[2:0]、W 0xF<<paddr[2:0]、D
    0x00FF、Q 0xFFFF；req.ready=0 背压多拍期间 req.valid 与所有 req bits 保持稳定；握手后恰好一次请求且无重复。
  oracle: 独立 op/size/地址/操作数到请求字段生成模型（inferred，待 AtomicWordIO 合同确认）。
  completion: 每种操作/尺寸/地址低位组合比较握手沿全部字段并在背压期间检查稳定；事务最终完成一次写回。
  status: active
- id: S-CACHE-REQ-GATE
  requirement: FC-CACHE-REQ
  stimulus: 对 LR 事务在 s_cache_req 等待期间将 io_dcache_block_lr 由 1 保持多拍再置 0；对非 LR 事务（SC/AMO/AMOCAS）在 std 未到齐时保持若干拍，再按合法 uopIdx
    送齐 std，覆盖最后 std 到达后 data_valid 延迟期间；记录 io_dcache_req.valid 与 std/block_lr 的拍号关系，dcache ready 可背压。
  expected: 'LR 的 req.valid=(cmd==M_XLR ? !block_lr : data_valid)&&state==s_cache_req：block_lr=1 期间无 LR 请求，撤销为 0 后发起；非 LR
    的 req.valid 仅在 data_valid 置位后出现，不在 std 数量未达阈值或 data_valid 未置位前出现；请求一旦 valid 在背压期间保持；每笔最终恰好一次请求握手。'
  oracle: 独立 block_lr/data_valid 门控与请求时序模型（inferred）。
  completion: 比较 block_lr 与 std 到达序列下的请求首现拍、保持与握手；每笔事务完成一次请求与一次写回，无提前请求。
  status: active
- id: S-CACHE-REQ-CONST
  requirement: FC-CACHE-REQ
  stimulus: 观察 io_dcache_req 的 miss/replace/probe/local_evict/probe_need_data/source 等字段在请求拍的取值。
  expected: 源码/RTL 中这些字段被常量驱动（如 miss/replace/probe/local_evict=false、source=AMO_SOURCE.U），但生成 RTL 未导出这些字段，无法从实际端口核对。
  oracle: 无；缺 AtomicWordIO/dcache 请求消费者合同与 wrapper 接线证据（OBS-DCACHE-REQ-FIELDS）。
  completion: 取得 dcache 请求字段合同或导出这些字段的 wrapper 后补充检查；当前为观察缺口。
  status: deferred
  reason: dcache 请求常量/控制字段未导出（OBS-DCACHE-REQ-FIELDS），无法验证 source/miss/replace 等消费者语义。
- id: S-CACHE-RESP-MISS
  requirement: FC-CACHE-RESP
  stimulus: 事务完成一次请求握手进入 s_cache_resp；由 dcache 端先送 miss=1,replay=1 的响应（可带无效 data/id），观察下一拍是否重新发起相同字段请求；再在另一事务中送 miss=1,replay=0
    持续多拍后送非 miss 响应；覆盖不同类型事务/尺寸，请求字段可区分。
  expected: s_cache_resp 收到 resp.valid 且 miss&&replay 时下一拍回到 s_cache_req 并以与首次完全相同的请求字段重发同一请求，重发握手后再次进入响应流程；miss&&!replay
    时保持 s_cache_resp 等待，不锁存完成数据、不产生 toRob/toIntRf 提前完成、不重复请求；非 miss 后正常锁存并完成；每笔事务最终仅一次非 miss 完成与预测写回次数。
  oracle: 独立 miss/replay 响应状态机模型（inferred）。
  completion: 比较 replay 重发字段与拍号、miss&&!replay 期间无提前完成、最终非 miss 后一次写回；无额外/丢失请求。
  status: active
- id: S-CACHE-RESP-DATA
  requirement: FC-CACHE-RESP
  stimulus: 事务进入 s_cache_resp；dcache 端送非 miss 响应，覆盖 B/H/W/D/Q 尺寸、不同 paddr[2:0]（B/H/W 关键）、不同 128 位 resp.data（字节位型可区分且覆盖符号位
    0/1）、id[0]=0/1、以及 SC 特例；观察 s_cache_resp_latch 后的写回完成与 toIntRf.data/pdest。
  expected: 非 miss 响应被锁存 data/id/tl_error/error 并进入 s_cache_resp_latch；在 s_cache_resp_latch 计算 resp_data：SC 取完整 dcache_resp_data，其他操作先按
    paddr[2:0]*8 右移得到 rdataSel，再 B/H/W/D 分别符号扩展到 128 位、Q 取完整 128 位；s_finish 输出 toIntRf.data=resp_data[63:0]、pdest=pdest1；随后非
    miss 路径产生一次 toRob 与一次 toIntRf（普通）且无提前/额外写回。
  oracle: 独立移位/符号扩展/SC 数据选择模型（inferred）。
  completion: 每种尺寸/偏移/符号位样本的 toIntRf.data 逐位比较并核对数据来源；每笔事务一次 toRob 一次 toIntRf 后回空闲。
  status: active
- id: S-LRSC-BASE
  requirement: FC-LRSC
  stimulus: 分别发送合法 LR 与 SC（覆盖适用 B/H/W/D/Q 尺寸），对 LR 在等待请求时把 io_dcache_block_lr 先置 1 再置 0；对 SC 合法送齐 std；dcache 返回非 miss 响应覆盖
    id[0]=0/1 与可区分 data；LR 的 src_0 地址与返回数据按尺寸可区分；观察请求 cmd、请求时机与 toIntRf 写回。
  expected: LR 请求 cmd=M_XLR 且仅在 block_lr=0 时发起，block_lr=1 期间无 LR 请求；SC 请求 cmd=M_XSC 并在 data_valid 后发起；LR 的 toIntRf.data 按尺寸从响应数据移位并符号扩展、pdest=pdest1；SC
    的 toIntRf.data 为 dcache_resp_data 低 64 位、pdest=pdest1；LR/SC 每笔恰好一次 toRob 与一次 toIntRf 后回空闲；id[0] 对可观察写回数据的影响按模型比较但不把 success
    当已可见。
  oracle: 独立 LR/SC 请求与写回数据模型（inferred；SC success 语义另列 gap）。
  completion: LR/SC 样本各比较请求 cmd/时机与写回 data/pdest，确认 block_lr 门控与恰好一次写回。
  status: active
- id: S-LRSC-SUCCESS
  requirement: FC-LRSC
  stimulus: 对 SC 返回 id[0]=0/1 且响应数据相同/不同，尝试从顶层端口或外部回调观察 success 位。
  expected: 源码将 success 锁存为 id[0]，但生成 RTL 顶层无 success 端口且本构建未启用 DIFFTEST 宏；无法从实际导出端口核对 SC 成功位及其对 rd 值的影响。
  oracle: 无；需 dcache id[0]/SC 成功语义合同与可观察顶层/wrapper。
  completion: 取得 SC 成功语义合同并具备观察路径后补充比较；当前保留 gap。
  status: deferred
  reason: SC success(id[0]) 无顶层端口且默认 difftest 宏关闭，成功位与 rd 成功值来源缺独立合同（OBS-SC-SUCCESS）。
- id: S-LRSC-DIFFTEST
  requirement: FC-LRSC
  stimulus: 当 toRob.fire 且 state==s_finish 且 isSC 时，若启用 Difftest 宏会触发 DiffLrScEvent 回调并携带 success。
  expected: 不适用；本构建未定义 DIFFTEST，DPI 包装无外部副作用。
  oracle: 无；由系统级 difftest 环境承接。
  completion: 仅域外声明，不要求执行。
  status: out-of-domain
  reason: Difftest LR/SC DPI 只在非综合且定义 DIFFTEST 且未定义 CONFIG_DIFFTEST_FPGA 时生效；本构建未启用，系统级回调不属于本 DUT 功能通过范围。
- id: S-WB-ROB-NORMAL
  requirement: FC-WB-ROB
  stimulus: 对普通 LR/SC/AMO 分别完成正常路径（对齐、无异常、PMP/PBMT 正常、触发屏蔽）与异常路径（TLB 页错误/访问错误/对齐异常/触发断点）；robIdx 取不同可区分值，异常位/trigger/isMMIO
    由配置或响应产生；逐拍观察 io_out_toRob.valid 与全部导出字段及完成拍数。
  expected: 普通非 AMOCAS 操作在 s_finish 产生恰好 1 次 toRob.valid；携带的 robIdx 等于输入 uop.robIdx，异常稀疏位、trigger、debugInfo_isMMIO 与独立事务模型一致；异常完成路径同样在
    s_finish 产生 1 次 toRob（因 skipPm/异常进入完成）且全程无 dcache 请求；写回后回到 s_invalid，不再有额外 toRob 脉冲，下一拍可接受新事务。
  oracle: 独立写回序列与字段模型（inferred）。
  completion: 每笔普通事务与异常事务比较 toRob 脉冲次数、每拍字段和返回空闲时序；无额外写回。
  status: active
- id: S-WB-ROB-MULTI
  requirement: FC-WB-ROB
  stimulus: 对 AMOCAS.B/H/W/D 与 AMOCAS.Q 分别完成合法事务（AMOCAS.Q 第二条 sta 及时到达、std 齐备、pdest1/pdest2 取不同值）；覆盖正常与异常完成路径及不同 robIdx/trigger/isMMIO；逐拍记录
    io_out_toRob.valid 次数与字段。
  expected: AMOCAS 非 Q：s_finish 与 s_extra_wb 各产生 1 次 toRob，共 2 次；AMOCAS.Q：s_finish、s_finish2、s_extra_wb2、s_extra_wb 各 1 次，共
    4 次；每拍 robIdx/异常稀疏位/trigger/debugInfo_isMMIO 保持一致；最后一次 toRob 后下一拍回 s_invalid，无额外 toRob；异常路径同样按预测次数完成且无缓存请求。
  oracle: 独立多 uop 写回次数/字段/状态清理模型（inferred）。
  completion: 每笔 AMOCAS 非 Q/Q 事务比较 toRob 次数与每拍字段，确认最后回空闲；无漏写或多写。
  status: active
- id: S-WB-ROB-DELAY
  requirement: FC-WB-ROB
  stimulus: 构造 AMOCAS.Q，首条 sta 与 4 个 std 合法送达，但把第二条 sta（uopIdx=2）安排在进入 s_finish2 之后、完成前才送达；逐拍观察 io_out_toRob.valid 与 io_out_toIntRf.valid。
  expected: 待合同确认：RTL 中 s_finish2 的 toRob.valid 受 pdest2Valid 门控（pdest2Valid=0 时保持 0），而 toIntRf.valid 在 s_finish2 不受 pdest2Valid
    门控；合法前提要求第二条 sta 及时到达，迟到行为仅作 RTL 观察。
  oracle: 无独立合同；设计规格仅记录该 RTL 观察（FC-WB-ROB/FC-WB-INT 注）。
  completion: 记录迟到情况下 toRob/toIntRf valid 行为；取得合同后补充预期与比较，当前 gap。
  status: deferred
  reason: AMOCAS.Q 第二 sta 迟到属于合法前提边界，FC-WB-ROB 的 pdest2Valid 门控与 FC-WB-INT 的 s_finish2 行为需合同确认，仅作 RTL 观察。
- id: S-WB-ROB-OBS
  requirement: FC-WB-ROB
  stimulus: 观察 io_out_toRob 未导出的 debugInfo 字段、lqIdx、isRVC、debug_seqNum、perfDebugInfo，以及接收端背压能力。
  expected: 生成 RTL 仅导出 robIdx、异常稀疏位、trigger 与 debugInfo_isMMIO；其余字段与 toRob/toIntRf 的 ready 端口未导出，无法从实际端口核对；消费者真实背压需求未知。
  oracle: 无；缺 MemWriteBack/ROB 消费者合同与 wrapper 接线证据（OBS-ROB-DEBUG、OBS-OUT-READY）。
  completion: 取得 ROB/后端写回合同或导出字段/ready 的 wrapper 后补充检查；当前为观察缺口。
  status: deferred
  reason: toRob 扩展 debug 字段未导出（OBS-ROB-DEBUG）且 toRob/toIntRf 无 ready 端口（OBS-OUT-READY），消费者背压与字段语义缺合同。
- id: S-WB-INT-BASE
  requirement: FC-WB-INT
  stimulus: 对普通 LR/SC/AMO（各尺寸）、AMOCAS.B/H/W/D 与 AMOCAS.Q（及时第二条 sta、pdest1≠pdest2、128 位数据高低 64 位可区分）完成正常流程；覆盖不同 pdest1/pdest2
    与数据位型；逐拍采样 io_out_toIntRf.valid/pdest/data 与 io_out_toRob.valid 的相位关系。
  expected: io_out_toIntRf.valid 仅在 state==s_finish 或 state==s_finish2 为高；普通与 AMOCAS 非 Q 恰好 1 次（s_finish）：pdest=pdest1、data=按尺寸处理的
    resp_data[63:0]；AMOCAS.Q 恰好 2 次：s_finish 输出 pdest1 与 resp_data[63:0]，s_finish2 输出 pdest2 与 resp_data[127:64]；s_extra_wb/s_extra_wb2
    与空闲状态不产生 toIntRf；每次写回与 toRob 的完成拍对应，无额外或缺失写回。
  oracle: 独立写回次数/身份/数据半字模型（inferred）。
  completion: 每笔事务比较 toIntRf 次数、pdest、data 与 valid 相位，确认无额外写回；核对 io_out_toFpRf 无 valid 端口属于接口事实并单列观察缺口。
  status: active
- id: S-WB-INT-FP
  requirement: FC-WB-INT
  stimulus: 在事务完成时观察 io_out_toFpRf 端口是否出现写回事件。
  expected: io_out_toFpRf 仅有 pdest/data bits，无 valid 端口；RTL 内 valid 恒 false。宿主端口无法观察 FP 写回是否发生，也无法仅凭 bits 判定副作用。
  oracle: 无；需 wrapper/消费者合同确认 bits 不带 valid 即不写回，或取得 FP 写回有效端口证据。
  completion: 取得 FP 写回接口合同或有效观察端口后补充检查；当前 gap。
  status: deferred
  reason: io_out_toFpRf 无 valid 端口（design 7.1），无法从实际端口确认 toFpRf 永不写回这一要求。
- id: S-WB-INT-LATE
  requirement: FC-WB-INT
  stimulus: 对 AMOCAS.Q 将第二条 sta uop（uopIdx=2）安排在进入 s_finish2 之后送达，逐拍观察 io_out_toIntRf.valid/pdest/data 与 pdest2 变化。
  expected: 待合同确认：RTL 在 s_finish2 的 toIntRf.valid 不受 pdest2Valid 门控，若第二 sta 迟到会以旧 pdest2 保持 valid 并等待 pdest2Valid；合法前提要求第二
    sta 及时到达。
  oracle: 无独立合同；设计规格注记该 RTL 行为。
  completion: 记录迟到场景下的 valid/pdest 行为；取得合同后补充预期，当前 gap。
  status: deferred
  reason: AMOCAS.Q 第二 sta 迟到属于合法前提边界，s_finish2 的 toIntRf.valid 行为仅作 RTL 观察（FC-WB-INT 注）。
- id: S-WB-FEEDBACK-VALID
  requirement: FC-WB-FEEDBACK
  stimulus: 复位释放后，由发射级在 io_in.valid 上驱动多种模式序列：单拍脉冲、连续多拍高、空闲后脉冲、与原事务活跃期（io_in.ready=0 或 ready=1）重叠的 valid、以及复位断言/释放附近的 valid；无需为所有序列完成事务，仅保持合法输入；逐拍记录
    io_in.valid、io_in.ready 与 io_feedbackSlow.valid。
  expected: io_feedbackSlow.valid 等于 io_in.valid 经过两级上升沿寄存后的值（输入后第 2 个时钟上升沿可见），不依赖 io_in.ready 或 io_in.fire；异步 reset 将两级流水清
    0，复位期间与释放后按模型从 0 重建；所有输入序列逐拍与延迟模型一致，无遗漏或额外脉冲。
  oracle: 独立两级寄存延迟与复位清零模型（inferred）。
  completion: 对所有输入 valid 模式逐拍比较 feedbackSlow.valid 与模型；覆盖复位边界；明确 bits 身份不可观察为单独 gap。
  status: active
- id: S-WB-FEEDBACK-BITS
  requirement: FC-WB-FEEDBACK
  stimulus: 在合法 io_in 事务中观察 RSFeedback 的 hit、robIdx、sqIdx、lqIdx 身份与命中信息。
  expected: 源码写入 hit=true 与 robIdx/sqIdx/lqIdx，但生成 RTL 仅导出 io_feedbackSlow.valid，bits 全部未导出，无法核对身份。
  oracle: 无；需 RSFeedback 消费者合同或全芯片 wrapper 导出 bits（OBS-FEEDBACK）。
  completion: 取得导出 bits 的 wrapper 或消费者合同后补充比较；当前 gap。
  status: deferred
  reason: feedbackSlow 的 hit/robIdx/sqIdx/lqIdx 未导出（OBS-FEEDBACK），本层实际端口不可观察。
- id: S-RESET-IDLE
  requirement: FC-RESET
  stimulus: 上电/空闲状态断言高有效异步 reset 并在时钟沿间及释放后观察；在释放后立即再次观察空闲输出；随后送入一笔合法正常事务并完成。逐拍采样 io_in.ready、io_dtlb_req.valid、io_dcache_req.valid、io_out_toRob.valid、io_out_toIntRf.valid、io_exceptionInfo.valid、io_feedbackSlow.valid。
  expected: reset 期间及释放后控制状态清空：io_in.ready=1（空闲）、所有请求/响应输出 valid=0、toRob/toIntRf valid=0、exceptionInfo.valid=0、feedbackSlow.valid=0；释放后无残留
    valid 或旧请求；首个合法事务可在空闲握手接受并按正常路径完成恰好一次 toRob 与一次 toIntRf。
  oracle: 独立复位控制状态清空与空闲输出模型（inferred；在途取消另列 gap）。
  completion: 比较复位期间/释放后各输出与空闲模型，并验证首个事务接受/完成一次；无残留活动。
  status: active
- id: S-RESET-CLEAR
  requirement: FC-RESET
  stimulus: 先在复位前完成一笔异常路径事务（如 TLB 页错误）使 atom_override_xtval 置位并保持（不发 io_redirect），并在此前配置 tEnableVec 使能与非默认触发配置（使 trigger/使能状态可区分）；随后在空闲状态断言高有效异步
    reset 并释放；观察复位后 io_exceptionInfo.valid 与随后送入的一笔无触发配置/正常响应事务的 toRob.trigger、异常位与反馈输出。
  expected: 复位清除 atom_override_xtval 使复位后 io_exceptionInfo.valid=0；复位清除 tEnableVec/backendTriggerCanFireVec/trigger，复位后新事务在无触发配置时
    toRob.trigger=0xF 且 breakPoint=0、异常位不继承旧异常（新事务无异常时应为 0），也不因旧触发使能产生命中；事务正常完成一次写回。
  oracle: 独立复位控制状态清空模型与可观察字段（inferred）。
  completion: 比较复位后 exceptionInfo.valid=0、新事务 trigger=0xF/无异常/一次写回；无旧控制状态残留。
  status: active
- id: S-RESET-INFLIGHT
  requirement: FC-RESET
  stimulus: 在事务分别处于 s_tlb_and_flush_sbuffer_req（TLB 等待）、s_pm、s_cache_req（背压）、s_cache_resp、s_finish 等阶段时异步 assert reset 并释放；记录复位前后请求/写回/exceptionInfo
    输出与数据寄存器相关后续行为；随后发起新事务观察是否受旧数据影响。
  expected: 待复位/ROB/CSR 合同确认：应取消哪些在途请求与写回、复位后数据寄存器（uop/rs1/pdest/std 槽/paddr/gpaddr/pbmtReg/resp_data/success/tdata）残留是否允许影响新事务，以及
    tdata 初值；RTL 异步复位只清控制状态不清这些数据寄存器。
  oracle: 无独立在途取消/复位初值合同（FC-RESET basis=open，OBS-RESET-DATA）。
  completion: 取得复位/CSR/ROB 合同后补充在途复位成对实验与比较；当前不得判定 PASS。
  status: deferred
  reason: FC-RESET basis=open；在途复位取消边界与数据寄存器/tdata 初值缺独立复位/CSR/ROB 合同（OBS-RESET-DATA）。
behavior_matrix:
- id: M-ACCEPT-IN-READY
  scenario: S-ACCEPT-IN-IDLE
  checkpoint: CK-ACCEPT-IN
  outcome: 空闲 s_invalid 下 io_in.ready=1 且 io_in.valid&&io_in.ready 上升沿恰好接受一次
  status: planned
- id: M-ACCEPT-IN-LATCH
  scenario: S-ACCEPT-IN-IDLE
  checkpoint: CK-ACCEPT-IN
  outcome: 接受的 robIdx/src_0/pdest 在后续 dtlb 请求、toRob、toIntRf 中逐笔一致
  status: planned
- id: M-ACCEPT-IN-BUSY-REJECT
  scenario: S-ACCEPT-IN-BUSY
  checkpoint: CK-ACCEPT-IN
  outcome: 非 AMOCAS.Q 活跃状态 io_in.ready=0，不产生第二次接受且不覆盖在途 uop
  status: planned
- id: M-ACCEPT-IN-BUSY-NEXT
  scenario: S-ACCEPT-IN-BUSY
  checkpoint: CK-ACCEPT-IN
  outcome: 等待中的新 sta 仅在回到 s_invalid 后按握手接受一次并完成
  status: planned
- id: M-ACCEPT-IN-Q-WINDOW
  scenario: S-ACCEPT-IN-Q
  checkpoint: CK-ACCEPT-IN
  outcome: AMOCAS.Q 活跃且 pdest1/pdest2 未收齐时 io_in.ready=1，收齐后 ready 关闭
  status: planned
- id: M-ACCEPT-IN-Q-LATCH
  scenario: S-ACCEPT-IN-Q
  checkpoint: CK-ACCEPT-IN
  outcome: 第二条 sta 的 pdest2 锁存、首条 sta 的 robIdx/src_0/操作类型不被覆盖且二次 toIntRf pdest 对应
  status: planned
- id: M-ACCEPT-IN-ILLEGAL-OOD
  scenario: S-ACCEPT-IN-ILLEGAL
  checkpoint: CK-ACCEPT-IN
  outcome: 非法 sta uopIdx 或未支持操作/尺寸的输入行为
  status: out-of-domain
  reason: 非法 sta 编码/未支持尺寸不属于本层合法功能域；生成 RTL 未保留断言（OBS-ASSERTS），不能作为正常功能证据
- id: M-STD-NONCAS-SLOT
  scenario: S-ACCEPT-STD-NONCAS
  checkpoint: CK-ACCEPT-STD
  outcome: 普通 AMO/LR/SC 单个 std(uopIdx=0) 写入正确槽并按尺寸广播到 amo_data/amo_cmp
  status: planned
- id: M-STD-NONCAS-WAIT
  scenario: S-ACCEPT-STD-NONCAS
  checkpoint: CK-ACCEPT-STD
  outcome: 非 LR 事务在所需 std 未收齐且 data_valid 未置位前不发起 dcache 请求
  status: planned
- id: M-STD-LR-NOWAIT
  scenario: S-ACCEPT-STD-NONCAS
  checkpoint: CK-ACCEPT-STD
  outcome: LR 事务不等待 std，可在 std 未到达前发起 dcache 请求
  status: planned
- id: M-STD-CASD-SLOT
  scenario: S-ACCEPT-STD-CAS-D
  checkpoint: CK-ACCEPT-STD
  outcome: AMOCAS.B/H/W/D 的 uopIdx0/1 两 std 分别进入 rd/rs2 槽并映射为 amo_cmp/amo_data
  status: planned
- id: M-STD-CASD-COUNT
  scenario: S-ACCEPT-STD-CAS-D
  checkpoint: CK-ACCEPT-STD
  outcome: 同拍双路与分拍到达均按有效路数累加至阈值 2 后置 data_valid 并发起请求
  status: planned
- id: M-STD-CASQ-SLOT
  scenario: S-ACCEPT-STD-CAS-Q
  checkpoint: CK-ACCEPT-STD
  outcome: AMOCAS.Q 四个 std 槽 rd_l/rs2_l/rd_h/rs2_h 组成正确的 128 位 amo_cmp/amo_data
  status: planned
- id: M-STD-CASQ-COUNT
  scenario: S-ACCEPT-STD-CAS-Q
  checkpoint: CK-ACCEPT-STD
  outcome: AMOCAS.Q 未满 4 个 std 前不请求，满后置 data_valid 并发起请求
  status: planned
- id: M-STD-ILLEGAL-OOD
  scenario: S-ACCEPT-STD-ILLEGAL
  checkpoint: CK-ACCEPT-STD
  outcome: 重复/同拍同 uopIdx/超量/data_valid 后 std 的输入行为
  status: out-of-domain
  reason: 重复、同拍同 uopIdx、超量或 data_valid 后 std 属非法输入；生成 RTL 无断言（OBS-ASSERTS）
- id: M-TLB-REQ-FIELDS
  scenario: S-TLB-REQ-FIELDS
  checkpoint: CK-TLB-REQ
  outcome: dtlb.req 的 vaddr/fullva/cmd(LR=atom_read 其他=atom_write)/debug_robIdx 与输入事务逐字段一致
  status: planned
- id: M-TLB-REQ-STATE
  scenario: S-TLB-REQ-FIELDS
  checkpoint: CK-TLB-REQ
  outcome: dtlb.req.valid 在接受 sta 后下一拍拉高并仅在请求状态为高，非请求状态为 0
  status: planned
- id: M-TLB-REQ-FIRST
  scenario: S-TLB-REQ-FILTER
  checkpoint: CK-TLB-REQ
  outcome: 请求状态首拍 dtlb.resp 被忽略，不决定 paddr/fullva/异常且不推进
  status: planned
- id: M-TLB-REQ-MISS
  scenario: S-TLB-REQ-FILTER
  checkpoint: CK-TLB-REQ
  outcome: miss 响应不推进状态且 req.valid 保持，最终仅非 miss 响应触发一次后续完成
  status: planned
- id: M-TLB-REQ-DEBUG-GAP
  scenario: S-TLB-REQ-DEBUG
  checkpoint: CK-TLB-REQ
  outcome: dtlb.req.debug.pc 与完整调试信息
  status: gap
  reason: io_dtlb_req.debug.pc 未导出（OBS-DTLB-DEBUG），缺 dtlb 调试接口合同/接线证据
- id: M-TLB-RESP-ALIGN-LR
  scenario: S-TLB-RESP-ALIGN
  checkpoint: CK-TLB-RESP
  outcome: 未对齐 LR 事务仅置 loadAddrMisaligned(4) 且不发起缓存请求
  status: planned
- id: M-TLB-RESP-ALIGN-ST
  scenario: S-TLB-RESP-ALIGN
  checkpoint: CK-TLB-RESP
  outcome: 未对齐非 LR 事务仅置 storeAddrMisaligned(6) 且不发起缓存请求
  status: planned
- id: M-TLB-RESP-ALIGN-OK
  scenario: S-TLB-RESP-ALIGN
  checkpoint: CK-TLB-RESP
  outcome: 各尺寸对齐地址不置对齐异常并继续正常流程
  status: planned
- id: M-TLB-RESP-PF-MAP
  scenario: S-TLB-RESP-PF
  checkpoint: CK-TLB-RESP
  outcome: excp_0 的 pf/af/gpf 各 ld/st 字段映射到 13/15/5/7/21/23 且全 0 时为 0
  status: planned
- id: M-TLB-RESP-PF-DONE
  scenario: S-TLB-RESP-PF
  checkpoint: CK-TLB-RESP
  outcome: TLB 页/访问/guest 异常直接完成且无 dcache 请求，exceptionInfo 与 toRob 异常一致
  status: planned
- id: M-TLB-RESP-ADDR
  scenario: S-TLB-RESP-FIELDS
  checkpoint: CK-TLB-RESP
  outcome: 锁存 paddr 派生的 req.addr/word_idx 与 fullva 派生的 req.vaddr 一致
  status: planned
- id: M-TLB-RESP-EXINFO
  scenario: S-TLB-RESP-FIELDS
  checkpoint: CK-TLB-RESP
  outcome: exceptionInfo 的 robIdx/vaddr/gpaddr/isForVSnonLeafPTE 与响应字段一致
  status: planned
- id: M-TLB-RESP-EXCVEC-GAP
  scenario: S-TLB-RESP-EXCVEC
  checkpoint: CK-TLB-RESP
  outcome: 未导出异常稀疏位按 0 处理的完整性
  status: gap
  reason: 未导出异常稀疏位及其消费者语义缺独立合同（OBS-EXCVEC）
- id: M-SBUF-EMPTY-NOFLUSH
  scenario: S-SBUF-EMPTY
  checkpoint: CK-SBUF-FLUSH
  outcome: empty=1 时 flush_sbuffer.valid=0 且 s_pm 后下一拍直接进入缓存请求
  status: planned
- id: M-SBUF-EMPTY-COMPLETE
  scenario: S-SBUF-EMPTY
  checkpoint: CK-SBUF-FLUSH
  outcome: empty=1 事务直接发起一次缓存请求并恰好一次写回
  status: planned
- id: M-SBUF-FLUSH-VALID
  scenario: S-SBUF-WAIT
  checkpoint: CK-SBUF-FLUSH
  outcome: flush_sbuffer.valid 仅在状态属于 tlb/pm/wait 且 empty=0 时为高
  status: planned
- id: M-SBUF-WAIT-GATE
  scenario: S-SBUF-WAIT
  checkpoint: CK-SBUF-FLUSH
  outcome: empty=0 等待期间不发起缓存请求，empty=1 被采样后下一拍进入请求
  status: planned
- id: M-SBUF-WAIT-DONE
  scenario: S-SBUF-WAIT
  checkpoint: CK-SBUF-FLUSH
  outcome: empty 延迟后事务恰好一次请求握手与一次写回完成且无丢失 flush
  status: planned
- id: M-SBUF-CMO-GAP
  scenario: S-SBUF-CMO
  checkpoint: CK-SBUF-FLUSH
  outcome: flush_sbuffer.isCmo 恒为 false
  status: gap
  reason: io_flush_sbuffer.isCmo 恒 false 无导出端口，无法从实际端口观察（design 7.1）
- id: M-PM-MMIO-FLAG
  scenario: S-PM-MMIO
  checkpoint: CK-PM-CLASS
  outcome: is_mmio 在 pbmt=IO 或 (PMA&&pmp.mmio) 时为 1，其他组合为 0
  status: planned
- id: M-PM-PA-SKIP
  scenario: S-PM-MMIO
  checkpoint: CK-PM-CLASS
  outcome: pmp.mmio/ld/st 或 pbmt IO/NC 时跳过缓存请求并直接异常完成
  status: planned
- id: M-PM-NORMAL
  scenario: S-PM-MMIO
  checkpoint: CK-PM-CLASS
  outcome: 无 PA 异常且无页/对齐/断点时正常进入缓存请求并完成
  status: planned
- id: M-PM-AFATTR-LR
  scenario: S-PM-AFATTR
  checkpoint: CK-PM-CLASS
  outcome: LR 事务下 pmp.ld 或 MMIO/NC 置 loadAccessFault(5)
  status: planned
- id: M-PM-AFATTR-ST
  scenario: S-PM-AFATTR
  checkpoint: CK-PM-CLASS
  outcome: 非 LR 事务下 pmp.ld/MMIO/NC 或任意 pmp.st 置 storeAccessFault(7)
  status: planned
- id: M-PM-AFATTR-SIDE
  scenario: S-PM-AFATTR
  checkpoint: CK-PM-CLASS
  outcome: 单一 PA 输入仅按规则影响对应异常位，不误置另一侧
  status: planned
- id: M-PM-PRIORITY-SKIP
  scenario: S-PM-PRIORITY
  checkpoint: CK-PM-CLASS
  outcome: TLB 异常、对齐异常或触发断点均跳过缓存请求并恰好一次完成
  status: planned
- id: M-PM-PRIORITY-LATCH
  scenario: S-PM-PRIORITY
  checkpoint: CK-PM-CLASS
  outcome: s_pm 锁存 trigger=triggerAction 与 exceptionVec.breakPoint=triggerBreakpoint
  status: planned
- id: M-PM-PRIORITY-FINISH
  scenario: S-PM-PRIORITY
  checkpoint: CK-PM-CLASS
  outcome: 异常/跳过路径下一拍进入 s_finish 并置 out_valid 与 atom_override_xtval
  status: planned
- id: M-PM-MISALIGN-MMIO-GAP
  scenario: S-PM-MISALIGN-MMIO
  checkpoint: CK-PM-CLASS
  outcome: 未对齐与 MMIO/NC 访问错误并存时最终异常位的优先级
  status: gap
  reason: 缺少独立异常优先级合同；FC 文本与 RTL skipPm/!skipPm 路径对未对齐+MMIO/NC 是否清除对齐位不一致
- id: M-CACHE-EXC-OFF
  scenario: S-CACHE-EXC
  checkpoint: CK-CACHE-EXC
  outcome: cacheErrorEnable=0 时任意 error/tl_error 组合不置异常位 5/7/19
  status: planned
- id: M-CACHE-EXC-DENIED
  scenario: S-CACHE-EXC
  checkpoint: CK-CACHE-EXC
  outcome: cacheErrorEnable=1 且 tl_denied 时 LR 置 5、非 LR 置 7
  status: planned
- id: M-CACHE-EXC-CORRUPT
  scenario: S-CACHE-EXC
  checkpoint: CK-CACHE-EXC
  outcome: cacheErrorEnable=1 且 (error||tl_corrupt) 且 !tl_denied 时置 hardwareError(19)
  status: planned
- id: M-CACHE-EXC-DENIED-PRIO
  scenario: S-CACHE-EXC
  checkpoint: CK-CACHE-EXC
  outcome: tl_denied 与 error/tl_corrupt 并存时不置 19 且仍按 LR/非 LR 置 5/7
  status: planned
- id: M-REDIRECT-SET
  scenario: S-REDIRECT-EXINFO
  checkpoint: CK-REDIRECT
  outcome: 异常路径使 exceptionInfo.valid 置 1 并保持到 redirect
  status: planned
- id: M-REDIRECT-CLEAR
  scenario: S-REDIRECT-EXINFO
  checkpoint: CK-REDIRECT
  outcome: io_redirect.valid 后下一拍 exceptionInfo.valid 清 0
  status: planned
- id: M-REDIRECT-BITS
  scenario: S-REDIRECT-EXINFO
  checkpoint: CK-REDIRECT
  outcome: exceptionInfo 的 robIdx/vaddr/gpaddr/isForVSnonLeafPTE/异常向量与异常来源一致
  status: planned
- id: M-REDIRECT-CANCEL-GAP
  scenario: S-REDIRECT-CANCEL
  checkpoint: CK-REDIRECT
  outcome: redirect 对在途事务写回与请求的取消边界
  status: gap
  reason: FC-REDIRECT basis=open；RTL 只清 atom_override_xtval，不定义在途取消与写回抑制范围
- id: M-TRIGGER-CFG-WRITE-GRP
  scenario: S-TRIGGER-CFG-WRITE
  checkpoint: CK-TRIGGER-CFG
  outcome: tUpdate 按 addr[1:0] 写入对应触发组且不覆盖其他组
  status: planned
- id: M-TRIGGER-CFG-ISO
  scenario: S-TRIGGER-CFG-WRITE
  checkpoint: CK-TRIGGER-CFG
  outcome: 仅修改一组配置时只有该组匹配结果变化（各组独立生效）
  status: planned
- id: M-TRIGGER-CFG-WRITE-EFFECT
  scenario: S-TRIGGER-CFG-DELAY
  checkpoint: CK-TRIGGER-CFG
  outcome: tUpdate.valid 写拍后下一拍起按新配置匹配，写拍不改变当拍匹配
  status: planned
- id: M-TRIGGER-CFG-ENABLE-DLY
  scenario: S-TRIGGER-CFG-DELAY
  checkpoint: CK-TRIGGER-CFG
  outcome: tEnableVec 输入变化一拍后才影响命中，变化当拍仍按旧值
  status: planned
- id: M-TRIGGER-CFG-TDATA-OOD
  scenario: S-TRIGGER-CFG-TDATA
  checkpoint: CK-TRIGGER-CFG
  outcome: tdata 复位初值与未配置匹配
  status: out-of-domain
  reason: tdata 不随异步复位初始化，初值与先写后用由 CSR/上层保证（design 7.1/FC-TRIGGER-CFG）
- id: M-TRIGGER-MATCH-MT0
  scenario: S-TRIGGER-MATCH-CMP
  checkpoint: CK-TRIGGER-MATCH
  outcome: matchType=0 的 50 位相等比较在等于/不等边界命中正确
  status: planned
- id: M-TRIGGER-MATCH-MT2
  scenario: S-TRIGGER-MATCH-CMP
  checkpoint: CK-TRIGGER-MATCH
  outcome: matchType=2 的大于等于比较在小于/等于/大于边界命中正确
  status: planned
- id: M-TRIGGER-MATCH-MT3
  scenario: S-TRIGGER-MATCH-CMP
  checkpoint: CK-TRIGGER-MATCH
  outcome: matchType=3 的小于比较在小于/等于/大于边界命中正确
  status: planned
- id: M-TRIGGER-MATCH-LDST
  scenario: S-TRIGGER-MATCH-CMP
  checkpoint: CK-TRIGGER-MATCH
  outcome: store/load 分支按 isNotLr/isNotSc 与 store/load 使能门控
  status: planned
- id: M-TRIGGER-MATCH-MASK
  scenario: S-TRIGGER-MATCH-CMP
  checkpoint: CK-TRIGGER-MATCH
  outcome: select=1、debugMode=1 或 tEnableVec=0 时屏蔽命中
  status: planned
- id: M-TRIGGER-MATCH-ACTION
  scenario: S-TRIGGER-MATCH-ACT
  checkpoint: CK-TRIGGER-MATCH
  outcome: action 优先级：action==1 -> 0x1，否则 action==0 且 triggerCanRaiseBpExp -> 0xA，否则 0xF
  status: planned
- id: M-TRIGGER-MATCH-CHAIN
  scenario: S-TRIGGER-MATCH-ACT
  checkpoint: CK-TRIGGER-MATCH
  outcome: chain 按组顺序门控并延迟一拍形成 canFire
  status: planned
- id: M-TRIGGER-MATCH-BP
  scenario: S-TRIGGER-MATCH-ACT
  checkpoint: CK-TRIGGER-MATCH
  outcome: 断点动作在 s_pm 锁存 trigger/breakPoint(3) 并 skipPm 跳过缓存请求
  status: planned
- id: M-TRIGGER-MATCH-NOHIT
  scenario: S-TRIGGER-MATCH-ACT
  checkpoint: CK-TRIGGER-MATCH
  outcome: 无命中时 trigger=0xF、无 breakPoint 且正常进入缓存请求
  status: planned
- id: M-TRIGGER-MATCH-MT1-GAP
  scenario: S-TRIGGER-MATCH-UNSPEC
  checkpoint: CK-TRIGGER-MATCH
  outcome: matchType=1 的触发匹配语义
  status: gap
  reason: matchType=1 在生成 RTL 恒不匹配，缺 SdtrigExt/TriggerCmp 合同（OBS-TRIGGER）
- id: M-TRIGGER-MATCH-HIGH-GAP
  scenario: S-TRIGGER-MATCH-UNSPEC
  checkpoint: CK-TRIGGER-MATCH
  outcome: tdata2/fullva 高 14 位比较与 action 扩展编码
  status: gap
  reason: 仅比较 [49:0] 且 action 仅 0/1 分支，缺 Sdtrig/CSR 合同（OBS-TRIGGER）
- id: M-CACHE-REQ-CMD
  scenario: S-CACHE-REQ-OP
  checkpoint: CK-CACHE-REQ
  outcome: opcode/size 到 cmd 的映射（LR/SC/各 AMO 与 CASB/H/W/D/Q）
  status: planned
- id: M-CACHE-REQ-ADDR
  scenario: S-CACHE-REQ-OP
  checkpoint: CK-CACHE-REQ
  outcome: vaddr/addr 块对齐与 word_idx 来自输入/翻译地址
  status: planned
- id: M-CACHE-REQ-DATA
  scenario: S-CACHE-REQ-OP
  checkpoint: CK-CACHE-REQ
  outcome: amo_data/amo_cmp 按尺寸广播输入操作数，Q 为 128 位拼接
  status: planned
- id: M-CACHE-REQ-MASK
  scenario: S-CACHE-REQ-OP
  checkpoint: CK-CACHE-REQ
  outcome: amo_mask 按尺寸与 paddr[2:0] 位移（B/H/W）及 D/Q 常量正确
  status: planned
- id: M-CACHE-REQ-BP
  scenario: S-CACHE-REQ-OP
  checkpoint: CK-CACHE-REQ
  outcome: req.ready=0 背压多拍期间 valid 与全部 bits 稳定且握手后不重复请求
  status: planned
- id: M-CACHE-REQ-LR-GATE
  scenario: S-CACHE-REQ-GATE
  checkpoint: CK-CACHE-REQ
  outcome: LR 请求受 !block_lr 门控：block_lr=1 期间无请求、撤销后发起
  status: planned
- id: M-CACHE-REQ-DV-GATE
  scenario: S-CACHE-REQ-GATE
  checkpoint: CK-CACHE-REQ
  outcome: 非 LR 请求在 data_valid 置位后发起且不在 std 凑齐前发起
  status: planned
- id: M-CACHE-REQ-CONST-GAP
  scenario: S-CACHE-REQ-CONST
  checkpoint: CK-CACHE-REQ
  outcome: dcache 请求 miss/replace/probe/local_evict/source 等常量字段
  status: gap
  reason: dcache 请求常量字段未导出（OBS-DCACHE-REQ-FIELDS），缺 AtomicWordIO/dcache 消费者合同
- id: M-CACHE-RESP-REPLAY
  scenario: S-CACHE-RESP-MISS
  checkpoint: CK-CACHE-RESP
  outcome: miss&&replay 后重新发起与首次相同字段的请求
  status: planned
- id: M-CACHE-RESP-WAIT
  scenario: S-CACHE-RESP-MISS
  checkpoint: CK-CACHE-RESP
  outcome: miss&&!replay 保持等待且不提前写回，直到非 miss 响应
  status: planned
- id: M-CACHE-RESP-SHIFT
  scenario: S-CACHE-RESP-DATA
  checkpoint: CK-CACHE-RESP
  outcome: 非 SC 返回数据按 paddr[2:0]*8 右移选择对应字节
  status: planned
- id: M-CACHE-RESP-SEXT
  scenario: S-CACHE-RESP-DATA
  checkpoint: CK-CACHE-RESP
  outcome: B/H/W/D 符号扩展、Q 128 位完整、SC 取完整响应低 64 位
  status: planned
- id: M-CACHE-RESP-FINISH
  scenario: S-CACHE-RESP-DATA
  checkpoint: CK-CACHE-RESP
  outcome: 非 miss 响应后经 latch 产生一次 toRob 与一次 toIntRf，无额外/提前写回
  status: planned
- id: M-LRSC-LR-CMD
  scenario: S-LRSC-BASE
  checkpoint: CK-LRSC
  outcome: LR 请求 cmd=M_XLR 且仅在 block_lr=0 时发起
  status: planned
- id: M-LRSC-SC-REQ
  scenario: S-LRSC-BASE
  checkpoint: CK-LRSC
  outcome: SC 请求 cmd=M_XSC 且在 data_valid 后发起
  status: planned
- id: M-LRSC-LR-DATA
  scenario: S-LRSC-BASE
  checkpoint: CK-LRSC
  outcome: LR 写回数据按尺寸移位并符号扩展且 pdest 正确
  status: planned
- id: M-LRSC-SC-DATA
  scenario: S-LRSC-BASE
  checkpoint: CK-LRSC
  outcome: SC 写回数据为 dcache_resp_data 低 64 位且每笔仅一次写回
  status: planned
- id: M-LRSC-SUCCESS-GAP
  scenario: S-LRSC-SUCCESS
  checkpoint: CK-LRSC
  outcome: SC success(id[0]) 与 rd 成功值来源
  status: gap
  reason: SC success(id[0]) 无顶层端口且缺 dcache/ISA 成功语义合同（OBS-SC-SUCCESS）
- id: M-LRSC-DIFFTEST-OOD
  scenario: S-LRSC-DIFFTEST
  checkpoint: CK-LRSC
  outcome: Difftest LrScEvent 外部回调与 success 传递
  status: out-of-domain
  reason: Difftest LR/SC DPI 仅非综合且定义 DIFFTEST 时生效；本构建未启用，系统级回调出域
- id: M-WB-ROB-NORMAL-COUNT
  scenario: S-WB-ROB-NORMAL
  checkpoint: CK-WB-ROB
  outcome: 普通非 AMOCAS 操作 toRob 脉冲恰好 1 次
  status: planned
- id: M-WB-ROB-NORMAL-FIELDS
  scenario: S-WB-ROB-NORMAL
  checkpoint: CK-WB-ROB
  outcome: toRob 每拍 robIdx/异常稀疏位/trigger/isMMIO 与事务模型一致
  status: planned
- id: M-WB-ROB-EXC-PATH
  scenario: S-WB-ROB-NORMAL
  checkpoint: CK-WB-ROB
  outcome: 异常路径同样恰好 1 次 toRob 且不产生缓存请求
  status: planned
- id: M-WB-ROB-NEXT
  scenario: S-WB-ROB-NORMAL
  checkpoint: CK-WB-ROB
  outcome: toRob 完成后回 s_invalid 可接受下一笔且无残留 out_valid
  status: planned
- id: M-WB-ROB-MULTI-COUNT
  scenario: S-WB-ROB-MULTI
  checkpoint: CK-WB-ROB
  outcome: AMOCAS 非 Q 恰好 2 次 toRob，AMOCAS.Q 恰好 4 次 toRob
  status: planned
- id: M-WB-ROB-MULTI-STABLE
  scenario: S-WB-ROB-MULTI
  checkpoint: CK-WB-ROB
  outcome: 多拍完成期间每拍 robIdx/异常位/trigger/isMMIO 保持一致
  status: planned
- id: M-WB-ROB-MULTI-IDLE
  scenario: S-WB-ROB-MULTI
  checkpoint: CK-WB-ROB
  outcome: 最后一步写回后回 s_invalid 且无额外 toRob 脉冲
  status: planned
- id: M-WB-ROB-PDEST2-GATE
  scenario: S-WB-ROB-DELAY
  checkpoint: CK-WB-ROB
  outcome: s_finish2 的 toRob.valid 在 pdest2Valid=0 时保持 0
  status: gap
  reason: AMOCAS.Q 第二 sta 迟到属合法前提边界，pdest2Valid 门控仅作 RTL 观察，缺合同
- id: M-WB-ROB-DEBUG-GAP
  scenario: S-WB-ROB-OBS
  checkpoint: CK-WB-ROB
  outcome: toRob 的 debugInfo 其余字段/lqIdx/isRVC 观察
  status: gap
  reason: toRob 扩展 debug 字段未导出（OBS-ROB-DEBUG），缺 MemWriteBack/ROB 消费者合同
- id: M-WB-ROB-NOREADY-GAP
  scenario: S-WB-ROB-OBS
  checkpoint: CK-WB-ROB
  outcome: toRob/toIntRf 无 ready 端口的消费者背压假设
  status: gap
  reason: toRob/toIntRf 无 ready 端口（OBS-OUT-READY），消费者背压合同未知
- id: M-WB-INT-COUNT
  scenario: S-WB-INT-BASE
  checkpoint: CK-WB-INT
  outcome: 普通与 AMOCAS 非 Q 恰好 1 次 toIntRf，AMOCAS.Q 恰好 2 次
  status: planned
- id: M-WB-INT-FIELDS
  scenario: S-WB-INT-BASE
  checkpoint: CK-WB-INT
  outcome: 每次 toIntRf 的 pdest 与 data（低64/高64及尺寸处理）逐笔一致
  status: planned
- id: M-WB-INT-TIMING
  scenario: S-WB-INT-BASE
  checkpoint: CK-WB-INT
  outcome: toIntRf.valid 仅在 s_finish/s_finish2 为高，s_extra_wb 与空闲不产生多余写回
  status: planned
- id: M-WB-INT-HALF
  scenario: S-WB-INT-BASE
  checkpoint: CK-WB-INT
  outcome: AMOCAS.Q 两拍数据分别取 resp_data 低 64 位与高 64 位且 pdest1/pdest2 对应
  status: planned
- id: M-WB-INT-FP-GAP
  scenario: S-WB-INT-FP
  checkpoint: CK-WB-INT
  outcome: toFpRf 永不写回
  status: gap
  reason: io_out_toFpRf 无 valid 端口（design 7.1），无法从实际端口确认永不写回
- id: M-WB-INT-LATE-GAP
  scenario: S-WB-INT-LATE
  checkpoint: CK-WB-INT
  outcome: AMOCAS.Q 第二 sta 迟到时 s_finish2 保持 toIntRf.valid 的行为
  status: gap
  reason: AMOCAS.Q 第二 sta 迟到属合法前提边界，s_finish2 行为仅作 RTL 观察，缺合同
- id: M-WB-FEEDBACK-DELAY
  scenario: S-WB-FEEDBACK-VALID
  checkpoint: CK-WB-FEEDBACK
  outcome: feedbackSlow.valid 等于 io_in.valid 延时两拍且与 ready/fire 无关
  status: planned
- id: M-WB-FEEDBACK-RESET
  scenario: S-WB-FEEDBACK-VALID
  checkpoint: CK-WB-FEEDBACK
  outcome: 复位清空 feedbackSlow 两级流水，复位释放后按延迟模型重建
  status: planned
- id: M-WB-FEEDBACK-BITS-GAP
  scenario: S-WB-FEEDBACK-BITS
  checkpoint: CK-WB-FEEDBACK
  outcome: feedbackSlow 的 hit/robIdx/sqIdx/lqIdx 身份与命中信息
  status: gap
  reason: feedbackSlow 的 hit/robIdx/sqIdx/lqIdx 未导出（OBS-FEEDBACK）
- id: M-RESET-IDLE-OUT
  scenario: S-RESET-IDLE
  checkpoint: CK-RESET
  outcome: 复位期间/释放后空闲输出 io_in.ready=1 且各请求/写回/exceptionInfo/feedbackSlow valid=0
  status: planned
- id: M-RESET-FIRST-TXN
  scenario: S-RESET-IDLE
  checkpoint: CK-RESET
  outcome: 释放后首个合法事务可被接受并恰好一次写回
  status: planned
- id: M-RESET-XTVAL-CLEAR
  scenario: S-RESET-CLEAR
  checkpoint: CK-RESET
  outcome: 复位清除 atom_override_xtval 使 exceptionInfo.valid 回到 0
  status: planned
- id: M-RESET-TRIGGER-CLEAR
  scenario: S-RESET-CLEAR
  checkpoint: CK-RESET
  outcome: 复位清除 tEnableVec/canFire/trigger，后续新事务无残留触发命中且 trigger=0xF
  status: planned
- id: M-RESET-NO-STALE-EXC
  scenario: S-RESET-CLEAR
  checkpoint: CK-RESET
  outcome: 复位后新事务不继承旧异常位与反馈状态，事务正常完成一次写回
  status: planned
- id: M-RESET-INFLIGHT-GAP
  scenario: S-RESET-INFLIGHT
  checkpoint: CK-RESET
  outcome: 在途事务复位取消副作用与数据寄存器残留（含 tdata 初值）
  status: gap
  reason: FC-RESET basis=open；在途复位取消与数据寄存器/tdata 初值缺独立复位/CSR/ROB 合同（OBS-RESET-DATA）
- id: M-NATIVE-TRIGGER-CFG-TOGGLE
  scenario: S-TRIGGER-CFG-WRITE
  checkpoint: CK-TRIGGER-CFG
  outcome: 四组触发配置 tdata2/action/select/chain/store/load 全 1 与全 0 合法写入后，ADD 事务无额外断点，请求/写回字段与单次完成与独立模型一致；覆盖配置位翻转的合法激励
  status: planned
- id: M-NATIVE-HARTID-TOGGLE
  scenario: S-TRIGGER-CFG-WRITE
  checkpoint: CK-TRIGGER-CFG
  outcome: hartId 输入位全 1/全 0 翻转不改变触发配置与 ADD 事务的请求/写回/单次完成（独立模型逐字段一致）
  status: planned
- id: M-NATIVE-CASQ-LANE1
  scenario: S-ACCEPT-STD-CAS-Q
  checkpoint: CK-ACCEPT-STD
  outcome: AMOCAS.Q 的 rd_h 经 storeDataIn_1 uopIdx=2 写入并进入 amo_cmp 高 64 位；pdest2[0]=1/0 两值下请求字段、四次 toRob 与两次 toIntRf 的拍号/数据与独立模型一致
  status: planned
```

## 6. 完成义务、检查实现与一致性自检

- 后续实现阶段必须为每个 `active` 场景提供真实 DUT 测试入口并标注 `@pytest.mark.scenario("<scenario-id>")`；每个 `planned` 矩阵单元必须在真实比较位置调用 `ut_check("<matrix-id>", expected=独立期望, actual=DUT 实测)`，包含实际接受/完成拍号与字段，不以场景标签代替采样。
- 每笔事务的完成义务：接受一次 → 产生预测次数的请求/响应/写回事件 → 回到空闲且无额外请求或写回；异常/跳过路径不得产生缓存请求；对响应归属、次数和时序逐笔核对；同拍多事件必须同时采样（例如同一拍采 toRob 与 toIntRf）。
- 覆盖模型必须由实际观察且已比较的事件计数建立，覆盖 bin 与场景/矩阵 id 对应；覆盖计数不能证明结果正确，断言失败与波形才是依据。consistency 自检（由 tests 代码实现）至少核对：scenario 引用 FC 存在且唯一归属；matrix 的 scenario 与 checkpoint 属于同一 FC；每个 FC 至少一个 active 场景；每个 scenario 与每个 CK 至少一行处置；`planned` 只绑定 active 场景；`gap/out-of-domain` 均有非空 reason；同一 scenario+CK 下 outcome 不重复；所有 planned id 都能在测试调用点找到；新增输入/字段/历史不得未登记。
- 独立 oracle 的实现位置、来源标注与错误模型反查（selftest）在后续阶段落实；本阶段不预写测试或覆盖代码，也不声称任何场景已通过。

## 7. 残余、未分类与退出条件

- **basis 状态**：17 条 FC 全部为 `inferred`，其中 `FC-REDIRECT` 与 `FC-RESET` 为 `open`。需用户补充 AtomicsUnit 的本地独立规格/微架构合同并重启盘点后，才能把相关 basis 升级为 `confirmed`；在此之前本验证只能支撑交付 B（如实披露未完成范围），不能宣称硬件通过。
- **独立判据缺口**：FC-PM-CLASS 的未对齐与 MMIO/NC 访问错误优先级（FC 文本称访问错误优先并清除对齐位，而 RTL 的 `skipPm` 分支使 `!skipPm` 清除条件在未对齐时不执行，二者不一致）；FC-TRIGGER-MATCH 的 matchType=1、高位比较与 action 扩展编码；FC-TRIGGER-CFG 的 tdata 复位初值；FC-REDIRECT 的在途取消边界；FC-RESET 的在途取消与数据寄存器残留；FC-LRSC 的 SC success/id[0] 与 rd 成功值语义；PBMT/PMP/AtomicWordIO 的具体编码合同。以上在矩阵中以 `gap` 或 `out-of-domain` 保留，关闭条件为取得对应合同并补充成对/边界实验。
- **观察缺口**：`io_feedbackSlow` 仅有 valid，无 hit/robIdx/sqIdx/lqIdx（OBS-FEEDBACK）；`io_out_toRob` 仅有 robIdx/异常稀疏位/trigger/isMMIO，缺 paddr/vaddr/lqIdx/isRVC/debug_seqNum 等（OBS-ROB-DEBUG）；未导出异常稀疏位按 0 处理无独立结构证明（OBS-EXCVEC）；`io_dtlb_req.debug.pc` 未导出（OBS-DTLB-DEBUG）；`io_dcache_req` 的 miss/replace/probe/source 等常量字段未导出（OBS-DCACHE-REQ-FIELDS）；`io_out_toFpRf` 无 valid；`io_out_toRob/toIntRf` 无 ready（OBS-OUT-READY）；SC `success` 无顶层端口（OBS-SC-SUCCESS）。这些缺口保持未证明，不能因端口较窄而缩小 FC 要求。
- **合法域边界**：生成 RTL 未保留源码断言（OBS-ASSERTS），非法 sta/std 编码、重复 uopIdx、`data_valid` 后继续送 std、同拍两路同 uopIdx、未支持尺寸归 `out-of-domain`，不作为正常功能证据；AMOCAS.Q 第二 sta 迟到与 toRob 的 pdest2Valid 门控仅作 RTL 观察（deferred/gap），合法前提要求第二 uop 及时到达。
- **域外承接**：difftest LR/SC DPI 回调（仅非综合且定义 `DIFFTEST` 时存在，本构建未启用）、dcache 存储/原子运算/错误注入、TLB 页表遍历、PMP/PBMT/触发 CSR 配置来源、ROB 提交与异常处理、sbuffer 冲刷实现均由相应上层承接，不出现在本层功能通过范围。
- **本阶段退出**：当本文件包含与设计规格一一对应的 scenarios 与 behavior_matrix（每条 FC 至少一个 active 场景、每个 CK 有处置、所有 gap/out-of-domain 有理由）并通过当前阶段 Check 时，规格细化阶段完成；这仅表示场景与比较计划齐备，不表示任何场景已执行或硬件已通过。后续阶段按 `ut_check` 实际执行结果另行复核。


## 8. 功能覆盖模型与采样接口实现记录

本节记录 `ut_project/coverage.py` 的已声明覆盖模型，供后续环境与用例阶段接线；本节不表示任何覆盖 bin 已在真实 DUT 上命中或比较通过。

- 正式覆盖组按设计规格 FG 组织，实例名分别为 `AtomicsUnit.FG-ACCEPT`、`AtomicsUnit.FG-TLB`、`AtomicsUnit.FG-PM-EXC`、`AtomicsUnit.FG-TRIGGER`、`AtomicsUnit.FG-CACHE`、`AtomicsUnit.FG-WB`、`AtomicsUnit.FG-RESET`，默认 `goal=100.0`；每组 `GROUP_META` 记录其 FC、CK、观察信号/事务属性与手工采样入口。
- 17 个有 planned 单元的 CK 均已在覆盖点或交叉 `description` 字面量开头以 `[CK-...]` 关联，并通过 `CK_COVERAGE_INDEX` 建立 CK→组→点/交叉索引；deferred/out-of-domain/gap 项不加入正式必达目标，保留原处置。
- 正式组统一采用 Monitor 捕获快照后的手工采样：`sample_accept/sample_tlb/sample_pm_exc/sample_trigger/sample_cache/sample_wb/sample_reset` 接受与点同名的关键字值，未参与本次采样的点使用 `coverage.NOT_APPLICABLE` 哨兵（不匹配任何 bin）。整数编码点（如 `pm_pbmt`、`trigger_cfg_group`、`sbuf_flush_site_mask`、`cache_req_mask`）按 bin 声明值传整数；整型位图契约点按位或结果传整数。目录/簇类点按声明字符串传值。
- 采样入口须在环境 Monitor 完成实际字段比较的同一消费路径调用；`GROUP_META["..."]["sampling_entry"]` 给出入口名，`GROUP_META["..."]["observation"]` 给出可观察端口来源。当前尚未接入 env/用例，实际接线、字段比较与命中计数留待环境与执行阶段核验。
- 辅助自检组 `AtomicsUnit.selftest.sampling` 以 `capture=False` 实例化，只用于局部 `report()` 自检断言，不与正式 DUT 功能覆盖合算。
