
# DCache 验证规格

## 范围、依据状态与阅读约定

本文件细化 DCache 顶层（`DCache/DCache.sv`）的功能验证规格，承接 `docs/spec/design/DCache.md` 的 13 个行为组、DC-R-001..DC-R-024 与检查点 C-R-001..C-R-024。启动时无独立输入文档（`document_mode=derive`、`documents={}`），因此所有要求仍为 `inferred` 或 `open`，没有任何 `confirmed` 来源；本阶段未运行任何仿真，`behavior_matrix` 只使用 `planned`/`gap`/`na`/`out-of-domain`，不填写尚未执行的 pass/fail。场景的 `status` 取 `active`/`deferred`/`out-of-domain`：`active` 表示已计划在真实 DUT 上实现并执行，不代表已执行或通过；`deferred` 与 `out-of-domain` 均在 `reason` 写明缺口、承接方与关闭条件。

除异步 `reset` 外，所有握手、单周期事件、寄存输出采样均以 `clock` 上升沿为基准；组合传播只在明确说明处观察。场景文字中的 `req_valid && req_ready`、`a_valid && a_ready`、`d_valid && d_ready`、`c_valid && c_ready`、`b_valid && b_ready` 都是 DUT 端口上的真实握手；`io_lsu_load_N_resp_bits_*`、`io_lsu_store_*`、`io_lsu_atomics_*`、`io_lsu_release_*`、`io_error_*`、`io_lsu_loadWakeup_*`、`auto_spec_fabric_source_out_*`、`io_lsu_forward_*` 等输出没有 ready 对，只能按候选拍位/有效电平和完成义务观察，不为它们虚构 `resp_valid`/`resp_ready`。单元测试代驱的上游只用接口角色描述：LSU 在 `io_lsu_load_*`/`io_lsu_store_req`/`io_lsu_atomics_req` 产生请求并消费响应，L2 manager 在 `auto_client_nodes_out_0/1_*` 接受 DUT 的 A/C/E 并返回 B/D，环境负责这些上游接口角色的真实事务，不把上游整机行为当成本层观察。

## 独立 oracle 来源、身份与粒度

expected 只来自运行输入历史和独立模型/环境实际返回数据，不读取 DUT 内部阵列、队列或 live 状态作为答案；遇到无法独立确认的字段保留 gap。

| Oracle ID | 来源/类型 | 版本、条款与配置 | 适用域 | 已知局限与待确认 |
|---|---|---|---|---|
| O-BYTE | 独立字节/行内存模型，由输入 load/store 地址、mask、data 与环境实际返回的 TileLink GrantData 更新 | 当前候选几何 256 set × 4 way × 64B line、16B load 响应窗口来自设计规格 inferred；无独立配置文件 | S-LOAD-MASK/S-LOAD-BASIC/S-MISS-LOAD/S-STORE-*/S-PREFETCH/S-ATOMIC-* 的数组数据与合并结果 | 未选陈旧字节按 DC-R-003 不比较；set index/tag 映射、is128Req 窗口与 store 错误交付未独立确认；不得用 DUT 返回值反推内存 |
| O-ALU | 独立 swap/add 原子函数（swap=amo_data，add=旧值+amo_data） | 仅覆盖 DC-R-012 中已声明的 swap/add 候选语义 | S-ATOMIC-HIT/S-ATOMIC-MISS 的旧值返回与新值写回 | 命令集合、word_idx/amo_mask 映射与 LR/SC 结果编码 open（OBS-05/16） |
| O-TL | 独立 TileLink 协议检查器与 L2 manager 响应记录，按 32B beat 统计实际握手 | 协议规则来自设计规格/TileLink 常识（inferred），无启动时独立协议文件 | S-MISS-LOAD/S-STORE-MISS/S-MISS-CH/S-EVICT-*/S-PROBE/S-CMO-BASIC/S-MISSPOOL 的 A/B/C/D 通道 | 独立协议版本与 param/grow/opcode 编码待 owner 确认；环境响应器自检不能算 DUT 通过 |
| O-VICTIM | 按 set 维护 resident 行与每行字节内容的独立集合账本 | 4 way、64B line 为候选配置；替换 way 策略未指定 | S-EVICT-DIRTY/S-EVICT-CLEAN/S-EVICT-BLOCK 的 victim 地址、数据与 source 关联 | 不预设具体 way；只检查 victim 属于先前 resident 集合且数据/地址一致；不能验证未给出的替换策略偏好 |
| O-ID | 输入侧身份账本：load/store/atomic 请求身份、MSHR source 0..15、release/probeack source 0x11..0x22、D source 回显 | 身份范围来自设计规格推断；不复用 DUT 返回标签建立身份 | S-MISS-LOAD/S-STORE-*/S-EVICT-*/S-PROBE/S-ATOMIC-*/S-MISSPOOL/S-WAKEUP 的身份关联 | 16 MissEntry+4 pipe 阈值、mshr_id 有效条件与 loadWakeup 触发条件 open（OBS-03/DC-R-017/024） |
| O-ERR | 环境实际注入的 D denied/corrupt 来源 + 独立错误传播模型 | 只记录响应错误域与 io_error_valid 事件；具体 encoding 不写死 | S-ERR-REFILL 的响应错误位与 io_error 事件 | OBS-09 的 errorPaddr/severity/errorSource 与 BEU 消费合同未确认；ECC 注入无合法公开路径（S-ECC gap） |
| O-NONX | 非 X、无伪响应/无伪 ack/不干扰已规划事务的独立性质 | 适用于复位与合法空闲 tie-off 后的公开输出 | S-RST-IDLE/S-PERF-BORE/S-SIDEBAND-IDLE 的基线观察 | 只证明无 X/无伪事件，不证明 perf/bore/DFT 功能语义；空闲 tie-off 合法值仍待 owner 确认 |
| O-INPUT | 本轮生成的合法请求历史（地址、mask、data、id、cmd、wfiReq 等）与事件顺序 | 每个场景的输入事务由环境生成并记录，作为期望的独立输入侧来源 | 所有场景的地址/身份/字节账本/完成对账 | 不是启动时独立规格；合法性依据 DC-R 的 inferred/open 条件，未知编码不纳入正常激励 |

身份与粒度约定：地址/行身份在输入侧建立，逐字节语义用于 load mask 比较与 store 合并，逐 16B 窗口用于 load 响应与 atomics 数据，逐 32B beat 用于 TileLink D 数据，逐 set 集合用于 victim/probe；不能从 DUT 返回的 mshrId/标签倒推输入身份。代表性错误算法与成对控制计划：load 比较若错误地比较整个 16B 窗口会被未选字节哨兵区分；store merge 若错误地让第二笔覆盖整行或丢弃第二笔字节，会被不相交/重叠 mask 的字节账本区分；refill 若高低 beat 顺序颠倒，会被两拍不对称数据区分；atomics 若返回新值而非旧值，会被旧值≠新值样本区分；victim 若错误地假定固定 way，会被不同填充顺序与脏模式区分；CMO 若忽略 denied/corrupt，会被错误响应注入区分；上述成对控制将在实现模型/自检时落地，本阶段只定义计划。

## 行为等价类与场景映射

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 场景与观察/比较位置 | 状态 |
|---|---|---|---|---|---|
| EQ-RESET | 异步高有效 reset 后释放，无在途或存在在途事务 | 拆分为“空闲释放后首笔合法 load”与“在途复位取消”；清扫/准入合同缺失不能合并为已确认完成 | 正确应进入可用初始态并接受合法请求；错误算法假设固定 300 拍等待或忽略在途取消会产生不同观察 | S-RST-IDLE（public 输出 + 首笔握手/refill）；S-RST-CANCEL（复位前后响应/残留 miss） | planned（S-RST-IDLE）；gap（S-RST-CANCEL） |
| EQ-LOAD | reset 后合法对齐 load，地址偏移/mask/3 lane/kill/is128 历史 | 按窗口偏移、掩码、lane 独立性、同拍冲突、kill、is128 拆分；未选字节只作 don't-care | 正确只比较 mask 选中字节并保持 lane 独立；错误算法整窗比较陈旧字节、串 lane、把冲突当重试会区分 | S-LOAD-BASIC/MASK/LANE（resp_bits_data + mask 字节账本）；S-LOAD-CONFLICT（s2_*_conflict）；S-LOAD-KILL/S-LOAD-128 保留 gap | planned + gap |
| EQ-MISS-REFILL | 合法冷 miss、两条 L2 通道、full_overwrite 判定、miss 池占用历史 | 按 load/store miss、通道位、资源满身份与 loadWakeup 拆分；L2 响应由环境独立提供 | 正确 AcquireBlock/GrantData 两拍、full_overwrite→AcquirePerm、source 唯一；错误顺序/错误 opcode/重复 source 会被协议与身份账本区分 | S-MISS-LOAD/S-STORE-MISS/S-MISS-CH（A/D 通道与重放数据）；S-MISSPOOL（source 身份与满行为）；S-WAKEUP（D 事件与 wakeup） | planned + gap（满阈值/wakeup） |
| EQ-PREFETCH | 合法 io_prefetch_req 后 demand load 命中；历史含 prefetch 标记/过滤 | 拆分“请求握手+行装入可读回”与“编码/清除/CounterFilter 语义”；上层算法单独出域 | 正确装入并可读回行数据；错误算法把未选编码/清除值当合同或忽略过滤会产生不同观察 | S-PREFETCH（预取握手、A/D refill、demand 数据、meta_prefetch 记录）；S-PREFETCH-ALGO 出域 | planned + gap + out-of-domain |
| EQ-STORE | resident 行 store hit；store miss 后同 line 第二笔部分 store；历史含历史缺陷 MQ-STORE-MERGE-DATA-PENDING 线索 | 按命中、miss、连续部分 store 合并拆场景；错误交付单列 gap；Sbuffer 提交出域 | 正确按 mask 逐字节更新/合并并按序覆盖；错误算法丢第二笔字节或整行覆盖会被不相交/重叠字节对区分 | S-STORE-HIT/S-STORE-MERGE（store 响应 id、后续 load 字节账本）；S-STORE-OOD 出域；错误交付 gap | planned + gap + out-of-domain |
| EQ-EVICT | 同 set 填满 4 way 后第 5 行 miss；脏/干净 victim；C 背压历史 | 按脏/干净与 release 阻塞拆场景；不改写方式策略，使用集合 oracle | 正确 C Release/ReleaseData 地址/数据与 source/Ack 关联；错误算法固定 way、写错数据或忽略阻塞会区分 | S-EVICT-DIRTY/CLEAN/BLOCK（C/D 握手、完整行数据、同 block 阻塞、Ack 后数据） | planned + gap（精确阻塞拍位/错误） |
| EQ-PROBE | resident 行收到 B 通道合法 probe；脏/干净与 C 背压 | 按 resident 命中响应与非命中/param 细节拆分；完成语义与是否等 D Ack 单列 | 正确回 ProbeAck/ProbeAckData 且 C 握手完成；错误算法等 D Ack、地址/数据错或忽略脏数据会区分 | S-PROBE（b_valid/b_ready 握手、C 响应、D Ack 关系） | planned + gap |
| EQ-ATOMIC | resident 或 miss 的合法 swap/add；预留历史 LR/SC | swap/add hit/miss 可合并同类 ALU 比较但拆时序；LR/SC/block_lr 合同缺失单列 | 正确返回单次旧值并写回新值；错误算法返回新值、写错窗口或重复响应会区分 | S-ATOMIC-HIT/MISS（atomics resp_valid/data + 后续 load）；S-ATOMIC-LRSC 保留 gap | planned + gap |
| EQ-CMO | 合法 cmoOpReq 握手、resp_ready 背压/denied/corrupt、wfiReq 历史 | 拆分请求/响应与 A 地址、错误回传、opcode 冲突/高位、wfi；上层策略出域 | 正确响应握手后回传 denied/corrupt 并可接下一笔；错误算法写死冲突映射、忽略错误或未屏蔽 A valid 会区分 | S-CMO-BASIC（cmoOpReq/Resp + A 地址/响应）；S-WFI（wfiSafe + a_valid）；S-CMO-UPSTREAM 出域 | planned + gap + out-of-domain |
| EQ-ERR-ECC | 合法 D denied/corrupt 响应；ECC 注入条件待提供 | refill 错误可观察部分与 ECC 注入缺失部分拆分，不用后门伪装合法激励 | 正确响应错误位/io_error 事件与注入来源对应；错误算法忽略 denied/corrupt 或写死 error 编码会区分 | S-ERR-REFILL（D 握手、延迟错误位、io_error_valid）；S-ECC 保留 gap | planned + gap |
| EQ-FORWARD | LSU/Sbuffer 按合同驱动 forward_D/forward_mshr/forward_mshrStData | 合同缺失导致合法请求/响应期望无法定义；上游策略出域 | 待确认匹配/掩码/forward_D 无 mask 语义后才能定义正确与错误差异 | S-FORWARD gap；S-FORWARD-OOD 出域 | gap + out-of-domain |
| EQ-SPEC | spec_query/candidate ready 与匹配/提交/回滚合同 | 合同缺失，candidate/resolve 全部语义保留 gap | 待确认 id/commit/回滚语义后才能区分正确与错误 | S-SPEC gap | gap |
| EQ-SIDEBAND | 合法空闲 tie-off 与公开侧带端口；l2 hint/pf_ctrl/状态/perf/bore 历史 | 只将非 X/无伪事件作为可计划性质；功能语义逐项 gap/na，DFT 语义出域 | 正确空闲驱动不产生伪事件/不阻断合法事务；错误 tie-off 或误把常量当功能合同会区分 | S-SIDEBAND-IDLE/S-STATUS/S-PERF-BORE 的公开输出与合法事务并行观察；S-L2HINT gap；S-DFT-OOD 出域 | planned + gap + na + out-of-domain |

## 类别 × 结果域矩阵

下表是有限行为类别 × 适用结果域矩阵；每格均为待执行状态而非运行结果。结果域按本 DUT 的适用项选择，不虚构没有端口/合同的错误或总线 fault 列；`na` 与 `out-of-domain` 均给出依据或承接层，未执行项不标 pass/fail。

| 类别 | 干净完成 | miss/refill/重放 | 背压/冲突 | 错误/拒绝/corrupt | 复位/取消 | 资源满 | 出域/na 处置 |
|---|---|---|---|---|---|---|---|
| G-RESET | planned（S-RST-IDLE 首笔合法 load） | planned（S-RST-IDLE 接受后 refill；准入拍数 gap） | na（复位无独立背压合同） | na（复位不定义总线错误域） | gap（S-RST-CANCEL：终态/生效沿未确认） | gap（在途资源取消未确认） | na（复位规则 open，非出域） |
| G-LOAD | planned（S-LOAD-BASIC/MASK/LANE） | planned（S-MISS-LOAD 两拍 refill + 重放） | planned（S-LOAD-LANE 独立并发）+ gap（S-LOAD-CONFLICT 冲突语义） | planned（S-ERR-REFILL 错误位；编码 gap） | gap（S-LOAD-KILL 拍位；S-RST-CANCEL） | gap（S-MISSPOOL） | gap（S-LOAD-128 deferred；LSU 指令合法性/翻译由上层承接） |
| G-MISS-REFILL | planned（S-MISS-LOAD/S-STORE-MISS/S-MISS-CH） | planned（S-MISS-LOAD/S-STORE-MISS） | planned（S-MISS-CH 单通道背压恢复）+ gap（满时中断） | planned（S-ERR-REFILL） | gap（S-RST-CANCEL） | planned（S-MISSPOOL source 唯一）；gap（阈值/阻塞/恢复） | na（L2 manager/存储阵列由环境协议承接） |
| G-PREFETCH | planned（S-PREFETCH 装入并读回） | planned（S-PREFETCH） | gap（预取背压/过滤窗口未确认） | gap（预取错误路径未确认） | gap（预取在途取消未确认） | gap（预取触发 miss 满未确认） | out-of-domain（S-PREFETCH-ALGO 上层算法/L2 hint） |
| G-STORE | planned（S-STORE-HIT/MERGE） | planned（S-STORE-MISS） | planned（MERGE 数据）；gap（replay/阻塞拍位） | gap（OBS-04 store 错误交付） | gap（store 在途复位未确认） | gap（S-MISSPOOL store replay 形态） | out-of-domain（S-STORE-OOD 上层 Sbuffer/提交） |
| G-EVICT | planned（S-EVICT-DIRTY/CLEAN） | planned（第 5 行 refill 触发替换） | planned（S-EVICT-BLOCK 背压/Ack）；gap（精确阻塞字段/拍位） | gap（release denied/corrupt 未确认） | gap（在途 release 复位未确认） | gap（18 WritebackEntry 满/阻塞未确认） | na（替换 way 策略未指定，采用集合 oracle） |
| G-PROBE | planned（S-PROBE resident 响应） | gap（probe 非命中/未缓存行行为） | planned（S-PROBE C 通道背压握手） | gap（probe 错误/拒绝未确认） | gap（probe 在途复位未确认） | gap（8 ProbeEntry 满未确认） | na（L2 manager 发起 probe 协议由环境承接） |
| G-ATOMIC | planned（S-ATOMIC-HIT） | planned（S-ATOMIC-MISS） | gap（atomics 背压/并发未确认） | planned（S-ERR-REFILL atomics 错误位；字段编码 gap） | gap（S-ATOMIC-LRSC/block_lr 取消复位 open） | gap（atomic 满/重放未确认） | na（LR/SC 编码合同未提供，不作正常激励；gap） |
| G-CMO | planned（S-CMO-BASIC 握手/地址/响应） | na（CMO 不定义 refill 域） | planned（cmoOpResp_ready/c_ready 背压与下一笔接受） | planned（denied/corrupt 回传）；gap（OBS-06/07） | gap（在途 CMO 复位未定义） | na（单请求串行，无池满域） | out-of-domain（S-CMO-UPSTREAM 上层策略）；gap（映射冲突/高位） |
| G-ERROR-ECC | planned（S-MISS-LOAD 正常路径对照） | planned（S-ERR-REFILL denied/corrupt） | gap（错误+背压组合未确认） | planned（S-ERR-REFILL 事件/响应位）；gap（OBS-09 编码） | gap（错误后恢复/复位未确认） | gap（错误与资源满交互未确认） | gap（S-ECC 注入合同缺失；error 编码待确认） |
| G-FORWARD | gap（S-FORWARD 合同缺失） | gap（同上） | gap（同上） | gap（同上） | gap（同上） | gap（同上） | out-of-domain（S-FORWARD-OOD 上层策略）；gap（OBS-08） |
| G-SPEC | gap（S-SPEC fabric 合同缺失） | gap（同上） | gap（同上） | gap（同上） | gap（同上） | gap（同上） | gap（OBS-10：匹配/提交/回滚合同未提供） |
| G-SIDEBAND | planned（S-PERF-BORE/S-SIDEBAND-IDLE 仅非 X/无伪事件，非功能通过） | gap（S-STATUS/S-L2HINT 未确认） | gap（sideband 并发/背压未确认） | gap（sideband 错误未确认） | gap（sideband 复位未确认） | gap（perf/bore 资源满无合同） | out-of-domain（S-DFT-OOD）；na（S-PERF-BORE perf/bore 功能语义无合同）；gap（S-L2HINT deferred） |

## 大空间定向与抽样理由

- 地址/集合/通道空间（48-bit paddr/vaddr、256 set × 4 way × 64B line、2 条 L2 通道）：不遍历全部地址与 set/way。定向选择地址偏移 0/7/8/15 等窗口边界、`paddr[6]=0/1` 两条通道、同一 set 填 4 way 后第 5 行触发 victim，以及少量不同 set 的隔离对照；依据是同一 set/way 内行为等价、通道选择位可区分、victim 用集合账本核对而不依赖未给出的替换策略。候选 set index 映射（address[13:6]）与 tag 划分仍为 inferred，需独立文档确认；额外 set 只用于避免单 set 状态互扰，不声称穷举 256 set。
- 数据与掩码空间（64B line、64-bit store mask、16B load 窗口）：2^64 mask 与 512b data 不作笛卡尔遍历。store 定向选单字节、半字、字、低/高 8B、全 1 mask、同 line 不相交/重叠的两笔部分 mask；load 定向选窗口各边界偏移与上述 mask 代表；每行填充字节互异以区分端序、窗口偏移和合并错误。完整随机构造留待合法 mask/地址域确认后分批补充。
- 时序与背压空间（L2 A/B/C/D 延迟、`c_ready` 背压多拍、load/store/atomic 发射间隔、kill 拍位）：采用定向单拍/多拍背压与有界完成义务，覆盖“先背压后恢复”“在途 release 阻塞新 miss”“kill 后继续新事务”等关键历史；不枚举所有延迟元组。每条 active 场景在有限拍数内要求握手/响应/结清，避免无界等待；kill/is128/复位准入的未确认拍位不构造非法激励或据此判失败。
- 并发空间（3 条 load lane、16 MissEntry + 4 parallel pipe）：定向覆盖单 lane、3 lane 独立、同拍同行冲突、并发 miss 使池占用到 16/17 条及恢复；不穷举 3 lane 全时序与所有 MMHR 释放交错。并发身份用输入 source 账本核对唯一性；冲突仲裁、池满阈值与恢复拍位保留 gap。
- 操作码/命令/侧带编码空间（load cmd/instrtype、atomic cmd、CMO opcode、prefetch pf_source、forward/l2 hint/bore/DFT）：仅覆盖设计规格中已列为候选且场景明确的语义；未知命令/编码、非法 CMO/prefetch、违反 valid/ready 稳定性的输入保持 out-of-domain，不作为正常功能反例。编码冲突项（CMO OBS-07、prefetch OBS-11、atomic OBS-05/16）保留 gap，待 owner 确认。
- 随机策略：本阶段不启用随机测试；后续只有在合法输入域、独立 oracle 与边界定向场景稳定后，才用带记录 seed 的受约束随机补充大数据/地址空间；随机结果不能替代握手、边界、背压、复位和完成义务的定向检查，也不能把抽样通过宣称为全空间穷举。

## 未分类项、残余与关闭条件

所有输入接口字段与行为域均有明确归属，无“其他”兜底。未分类/未证明项及其处置如下：

| 项目 | 当前处置 | 缺什么/承接方 | 关闭条件 |
|---|---|---|---|
| 复位清扫、`coh_state` 可观察语义与释放后准入窗口（DC-R-001 open） | S-RST-IDLE 仅候选/ S-RST-CANCEL gap | 独立复位合同与 coh_state 编码；design owner | 确认复位清扫拍数、生效沿、在途终态及可观察方式后补复位中/后场景 |
| 历史 300 拍等待与 256 拍清扫描述 | 不写成合同；仅作 open 风险 | design owner 说明是否仍适用 | 取得独立文档并与当前 RTL 对照后再决定是否增加等待/清扫观察 |
| load 响应采样拍、无 `resp_valid` 的采样方式、非 miss 时 `mshr_id/handled` 有效性（OBS-02/03） | S-LOAD-BASIC gap | LSU/DCache owner 确认 s0/s1/s2/s3 与字段有效条件 | 独立采样拍/有效条件确认后，将候选拍位固定为比较规则 |
| load 16B 窗口未选陈旧字节（OBS-01） | 按 DC-R-003 作 don't-care，不比较 | 独立掩码/窗口合同（当前 inferred） | owner 确认陈旧字节语义；若不比较则保持该规则并记录已确认依据 |
| `is128Req`（OBS-17）与 kill 合法拍位（DC-R-016） | S-LOAD-128/S-LOAD-KILL gap | LSU/DCache owner 提供合法对齐/mask/拍位合同 | 确认后补 128b 窗口与 s1/s2_kill 正/反成对场景 |
| 3 lane 同拍冲突与 `s2_bank_conflict/s2_rr_bank_conflict/s2_mq_nack`（DC-R-004） | S-LOAD-CONFLICT gap | DCache owner 提供并发合法域与仲裁语义 | 确认后补同拍同行/同 bank 定向比较 |
| store 错误交付 LSU/BEU（OBS-04）与历史缺陷复验 | S-STORE-HIT gap；S-STORE-MERGE planned | owner 确认错误路径；当前 RTL 复验历史缺陷 | 错误交付合同确认；store merge 只按独立字节账本保留真实 FAIL |
| CMO opcode 映射冲突、高位地址语义（OBS-06/07） | S-CMO-BASIC gap | CMO/L2 owner 提供本次版本映射与合法地址域 | 映射冲突消解并取得独立依据后才写期望 |
| LR/SC、`block_lr`、`io_lsu_release`（OBS-05） | S-ATOMIC-LRSC gap/deferred | LSU/atomic owner 提供命令编码/结果/预留语义 | 取得合同后补成功/失败对与 release 比较 |
| ECC 检测/纠错/注入（DC-R-014） | S-ECC gap/deferred | design owner 提供合法注入方式、SECDED 配置与编码 | 不能用隐藏后门冒充；合法注入合同确认后才执行 |
| forward_D/forward_mshr/forward_mshrStData 与 forward_D 无 mask（OBS-08，DC-R-018） | S-FORWARD gap/deferred；上游 OOD | LSU/Sbuffer owner 提供触发/匹配/掩码合同 | 取得合同后补合法请求响应账本 |
| spec fabric candidate/resolve/spec_query（OBS-10，DC-R-019） | S-SPEC gap/deferred | spec fabric owner 提供匹配/提交/回滚合同 | 取得合同后补端口事务与比较 |
| wfiReq/wfiSafe（OBS-12，DC-R-020） | S-WFI gap | CMO/upper owner 提供 wfi/drain 合同 | 确认 pending 定义与寄存拍位后补比较 |
| l2_hint/l2_pf_store_only/pf_ctrl（OBS-15，DC-R-021） | S-L2HINT gap/deferred | L2/预取 owner 提供编码/过滤合同 | 确认后补合法输入与输出比较 |
| 状态/驱逐输出 `io_l1Miss/io_mshr_store_empty/io_sms_agt_evict_req`（DC-R-022） | S-STATUS gap | 上层确认语义/寄存拍位/消费者合同 | 确认后按独立账本与拍位比较 |
| perf 42×6b 与 bore/SRAM/DFT（OBS-13/14，DC-R-023） | S-PERF-BORE planned（仅 tie-off/非 X）+ na；S-DFT-OOD 出域 | perf/DFT/SRAM owner 提供语义或确认出域；合法空闲 tie-off | 空闲 tie-off 合法值确认后固化；功能语义不作为 PASS |
| loadWakeup 触发条件与 mshrId 消费（DC-R-017） | S-WAKEUP gap | LSU/DCache owner 提供触发/拍位/消费合同 | 确认后补 D 事件与 wakeup 比较 |
| 16 MissEntry + 4 pipe 池满阈值、并行 pipe 路径与恢复（DC-R-024） | S-MISSPOOL gap（source 唯一 planned） | DCache owner 确认满判定与阻塞响应语义 | 确认后补满/恢复定向比较 |
| 源码/断言层（OBS-18）及独立规格缺失 | 所有要求保持 inferred/open；整体只能 INCOMPLETE/未硬件通过 | 用户/设计 owner 提供本次 RTL 基线、独立规格与合法配置 | 提供独立输入文件并重启确认来源后才能提升 confirmed 与宣称硬件通过 |

### 每条要求的场景承接

| 要求 | 场景 | 处置摘要 |
|---|---|---|
| DC-R-001 | S-RST-IDLE、S-RST-CANCEL | active planned/gap；deferred 取消 gap |
| DC-R-002 | S-LOAD-BASIC | active；数据 planned，拍位/字段 gap |
| DC-R-003 | S-LOAD-MASK | active；选中字节 planned，未选字节 na(don't-care) |
| DC-R-004 | S-LOAD-LANE、S-LOAD-CONFLICT | active；独立 lane planned，冲突 gap |
| DC-R-005 | S-MISS-LOAD | active；A/D 两拍与重放 planned，完成拍序 gap |
| DC-R-006 | S-STORE-MISS | active；full_overwrite 选择 planned，grow/param/拍位 gap |
| DC-R-007 | S-MISS-CH | active planned（通道位依据 inferred 待确认） |
| DC-R-008 | S-PREFETCH、S-PREFETCH-ALGO | active planned/gap；上层算法 out-of-domain |
| DC-R-009 | S-STORE-HIT、S-STORE-MERGE、S-STORE-OOD | active planned/gap；上游策略 out-of-domain |
| DC-R-010 | S-EVICT-DIRTY、S-EVICT-CLEAN、S-EVICT-BLOCK | active planned；精确阻塞/错误 gap |
| DC-R-011 | S-PROBE | active planned；非命中/param/错误 gap |
| DC-R-012 | S-ATOMIC-HIT、S-ATOMIC-MISS、S-ATOMIC-LRSC | active planned；LR/SC deferred gap |
| DC-R-013 | S-CMO-BASIC、S-CMO-UPSTREAM | active planned/gap；上层策略 out-of-domain |
| DC-R-014 | S-ERR-REFILL、S-ECC | active planned/gap；ECC deferred gap |
| DC-R-015 | S-SIDEBAND-IDLE | active；空闲非 X/无伪事件 planned，功能语义 gap |
| DC-R-016 | S-LOAD-KILL、S-LOAD-128 | active gap；is128 deferred gap |
| DC-R-017 | S-WAKEUP | active gap |
| DC-R-018 | S-FORWARD、S-FORWARD-OOD | deferred gap；上游策略 out-of-domain |
| DC-R-019 | S-SPEC | deferred gap |
| DC-R-020 | S-WFI | active gap |
| DC-R-021 | S-L2HINT | deferred gap |
| DC-R-022 | S-STATUS | active gap |
| DC-R-023 | S-PERF-BORE、S-DFT-OOD | active planned(非 X/tie-off)+na；DFT 语义 out-of-domain |
| DC-R-024 | S-MISSPOOL | active；source 身份 planned，满阈值/形态 gap |

## 实现与检查约定

环境、模型、checker 与测试实现必须把本文件的 active 场景映射到真实 DUT 事务：由唯一驱动者按端口角色驱动合法请求，由监视器在真实握手/候选拍位采样输出，由独立字节/行/身份/ALU/TileLink 协议检查器比较，并在有界窗口内结清未偿还事务；`@pytest.mark.scenario(...)` 只声明场景关联，不替代实际比较。coverage 实现和 tests 自检需对本文件的 24 条要求、38 个场景与 55 条 behavior_matrix 记录做机械一致性核对（要求存在、场景引用可解析、active/deferred/out-of-domain 与 planned/gap/na/out-of-domain 取值合法、非 planned/active 有非空 reason、无未执行 pass/fail），并检查新增类别/结果域同步更新矩阵；机械自检通过只证明账目一致，不证明 oracle、实际比较或行为全集正确，也不授予阶段通过。

## 事务 API 与最小合法事务判据（阶段 9）

本节固定后续基础 API 测试使用的稳定入口与独立判据，不新增已确认来源；所有协议/字段期望仍为 inferred/open，尚未执行的功能模板不在本阶段运行。

- 边界与职责：`transactions.py` 提供 keyword-only 不可变事务类型，缺字段、未知字段、错误类型和越界编码在构造边界统一抛 `TransactionError`；宽度合法但合法域未确认的字段（load 对齐/mask 关系、atomics 命令、CMO opcode 映射、prefetch source 等）不擅自收紧，由场景显式提供并保留 gap。`env.send_load/send_store/send_atomic/send_cmo/send_prefetch` 返回 `RequestReceipt`；测试不直接驱动/轮询物理引脚，不在 Execution 外额外 Step。
- 发射（offered）与接受（accepted）：`send_*` 先记录 offered 义务，再由唯一驱动者保持 valid 至真实上升沿握手；`RequestReceipt` 的 `offered_cycle` 取窗口内首个 valid==1 快照，`accepted_cycle` 取 valid&&ready 快照，二者不混同为驱动调用返回。未观察到 valid/ready 时抛 `ApiTimeoutError`，已 offered 义务保留为未结清。
- 响应（responded）：`env.wait_for_l2_a_request` 以真实 A 通道 valid&&ready 快照返回观测事务；`env.check_l2_a_request` 用输入地址与 O-TL/O-ID 候选规则（opcode 6、size 6、source 0..15、通道位）比较；`env.send_grant_data` 在非 denied/corrupt 时把实际返回行数据按观测到的 source→address 写入独立字节内存；`env.check_load_response`/`checker.check_load_window` 在给定快照上按 16B 对齐窗口与 mask 选区比较独立字节内存期望。`env.record_response` 显式把义务从 accepted 记为 responded，仍须完成/取消才结清。
- 结束（finish）：`env.finish(timeout_cycles, observe_cycles)` 只在有限观察拍后检查义务账本无 offered/accepted/responded 残留；不自动复位、不补响应，不能把 responded 当作已结束。
- 最小合法事务（S-RST-IDLE / S-LOAD-BASIC 候选）：`LoadRequest.minimal(address, lane=0, mask=0x00FF, cmd=0, instrtype=0, uid=...)` 要求 48-bit 且 16B 对齐地址（8B 对齐候选的保守子集），令 vaddr=vaddr_dup=address、s1_paddr_dup_lsu=dcache=address、lqIdx/kill/is128 为 0，默认 mask 选中对齐 16B 窗口的字节 0..7。`StoreRequest.minimal` 要求 64B 行对齐并显式给出 64-bit mask。更宽地址偏移/mask、非零 cmd/instrtype 和原子/CMO/prefetch 编码未确认时不得作为最小合法模板。
- 独立 expected 判据（即使模型阶段关闭也必须保留）：复位空闲用 O-NONX（公开输出无 X、无伪事件）；请求接受用 O-INPUT 真实握手拍；A 请求用输入地址历史与 O-TL/O-ID 候选；load 数据用 O-BYTE 独立 64B 行字节模型，只比较 mask 选中字节（未选字节按 DC-R-003 don't-care），代表性错误为错选字节或错窗口基址；完成用逐 UID 义务账本。selftest 已提供未知/缺字段拒绝、最小事务构造、错选字节被 Scoreboard 拒绝与未选字节不影响比较的成对控制。
- 未决与适用范围：s2/s3 响应采样拍与非 miss 时 `miss/handled/mshr_id` 有效条件（OBS-02/03）、16B 窗口以外地址偏移/mask 组合、非零 cmd/instrtype、原子/CMO/prefetch 命令编码与复位准入窗口仍为 gap；基础 API 功能测试只能按候选拍快照记录并在规格中保留 gap，不能以拉长等待或缩小比较掩盖。设施自检（`selftest/envcheck`）只证明 API 边界语义，不计入 DUT 功能覆盖或硬件通过。

## 基础 API 功能测试执行记录（阶段 12）

本阶段在 `ut_project/tests/test_basic_api.py` 实现 3 个 `@pytest.mark.api` 真实 DUT 测试，并分别关联已有 scenario：

| 节点 | 场景 | 验证动作 |
|---|---|---|
| `tests/test_basic_api.py::test_reset_idle_and_first_load_after_reset` | S-RST-IDLE | 复位期间/释放后公开输出非 X、空闲事件为零；复位后首笔合法 load 握手、A 请求比较、首个 miss 响应、GrantData refill、replay 命中数据按 O-BYTE 比较、义务结清 |
| `tests/test_basic_api.py::test_load_basic_miss_refill_and_replay` | S-LOAD-BASIC | 合法 load 接受（offered/accepted 收据）、A 请求字段、首个合同响应（miss=1）、两拍 GrantData、refill 后命中响应（miss=0）与 mask 选中字节比较、有界 finish |
| `tests/test_basic_api.py::test_load_mask_selected_bytes` | S-LOAD-MASK | 预填充 resident 行后对 12 组 16B 窗口 mask（单字节偏移 0/7/8/15、半字/字、低/高 8B、全窗口）逐笔真实 load、响应采样、O-BYTE mask 选区比较与义务结清 |

测试只使用 `DCacheEnv` 公开事务 API（`reset`、`send_load`、`wait_for_l2_a_request`、`check_l2_a_request`、`send_grant_data`、`check_load_response`、`record_response`、`complete_obligation`、`finish` 及有界 `advance`），不直接驱动或轮询物理引脚。定向运行 `RunToffee(targets=["tests/test_basic_api.py"])` 的当前回执为 `results/20261225T172755Z-3a15bc07`（requested/declared seed 120779，3 PASS / 0 FAIL，原生 DUT 为 `DUTDCache`，各节点带 `api` 角色与对应 scenario 标签）。

本阶段实测确认的候选时序与限制（仍为 inferred/open，不升级为 confirmed 合同）：

- 复位后 `TagSRAMBank` 存在 256 拍逐 set 清零计数（`DCache/TagSRAMBank.sv:78-88` 的 `rst_cnt[8]`）：清扫期间 tag 写被重定向到 `rst_cnt` 指定的 set，读请求也不被服务。测试在复位释放后等待有界 260 拍建立合法前态；DC-R-001 的复位清扫/准入窗口仍为 open，设计规格中“未找到清扫计数器”的表述与当前 RTL 证据冲突（静态复核已记录该候选），后续需 design owner 确认。
- load 响应的 miss 标志与数据在 `accepted_cycle + 2` 快照出现（候选 s2 拍），本阶段据此采样；OBS-02/OBS-03 的固定拍位与无 resp_valid 条件仍为 gap。
- L2 manager 返回 GrantData 必须在 A 通道真实握手上升沿之后：监控快照首次出现 `a_valid && a_ready` 的拍是 DUT 驱动请求的周期，实际接受在下一上升沿。若在该沿同一拍返回首个 D beat，会与 miss entry 分配同拍并用到未清零的旧 `req_store_mask`，导致 refill 行字节被旧数据覆盖（已在未修复时序的定向运行 `results/20261225T172201Z-2ff2fe7a` 中观察到数据比较失败；改为先推进 1 拍再发 GrantData 后同一节点通过）。同拍返回不属于本阶段采用的合法 L2 manager 时序；该时序约束来自 RTL/波形推断，仍需独立协议依据确认。
- 最小合法 load 仍采用 16B 对齐地址与对齐窗口内 mask；更宽地址偏移、非零 cmd/instrtype、原子/CMO/prefetch 编码与复位准入窗口保持原 gap。

本阶段结论仅为：3 个基础 API 场景在候选判据与上述合法前态下通过当前签名运行；所有要求仍为 inferred/open，不构成硬件验收通过，也不宣称功能覆盖达标。

## 退出与残余

规格细化阶段（阶段 4）只完成边界与等价类细化，当时未执行仿真、未产生 run/nodeid；阶段 12 的定向 API 运行记录见上一节。后续所有 active 场景仍必须在真实 native DUT 上执行、保留合法激励/独立比较/完成义务证据；gap 未关闭前不升级为通过。由于无启动时独立输入文档，全部要求仍为 inferred/open，即使后续测试通过也只支持“报告交付/带残余披露”，不能声称硬件验收通过；关闭条件与承接方见上表。

```yaml
kind: verification
dut: DCache
behavior_matrix:
- scenario: S-RST-IDLE
  outcome: 复位释放后合法 load 经真实握手接受并返回 refill 数据
  status: planned
- scenario: S-RST-IDLE
  outcome: 复位清扫/coh_state 观察与准入固定窗口
  status: gap
  reason: DC-R-001 open；coh_state 无导出端口且 256 拍清扫/准入窗口无独立依据，需 design owner 确认后补内外部观察
- scenario: S-RST-CANCEL
  outcome: 在途事务遇异步复位的取消终态与后续准入
  status: gap
  reason: 复位取消/清扫合同未确认（DC-R-001 open），需 design owner 定义终态与生效沿
- scenario: S-LOAD-BASIC
  outcome: 合法 load 握手接受与 mask 选中字节返回
  status: planned
- scenario: S-LOAD-BASIC
  outcome: 无 resp_valid 下的 s2/s3 采样拍与 miss/handled/mshr_id 有效条件
  status: gap
  reason: OBS-02/OBS-03：固定拍位与字段有效条件未独立确认，需 LSU/DCache owner 确认
- scenario: S-LOAD-MASK
  outcome: 16B 窗口内多偏移/掩码的选中字节与独立字节账本一致
  status: planned
- scenario: S-LOAD-MASK
  outcome: 未选陈旧字节与跨窗口/非法对齐组合
  status: na
  reason: DC-R-003 明确未选陈旧字节不构成合同，比较时作 don't-care；跨窗口/非法对齐属非法输入域，不构造正常场景
- scenario: S-LOAD-LANE
  outcome: 3 lane 独立合法 load 的逐 lane 数据与握手
  status: planned
- scenario: S-LOAD-CONFLICT
  outcome: 同拍同行/同 bank 冲突信号与仲裁结果
  status: gap
  reason: DC-R-004 inferred；并发合法域与 s2_bank_conflict/s2_rr_bank_conflict/s2_mq_nack 仲裁规则未独立确认
- scenario: S-LOAD-KILL
  outcome: s1_kill/s2_kill 合法拍位与取消后效果
  status: gap
  reason: DC-R-016 inferred；kill 合法拍位与取消后响应/miss 取消语义未确认
- scenario: S-LOAD-128
  outcome: is128Req 合法对齐/mask 与 128b 响应窗口
  status: gap
  reason: OBS-17：is128Req 合法对齐、mask 关系与响应窗口合同未确认
- scenario: S-MISS-LOAD
  outcome: 冷 load miss 的 AcquireBlock/GrantData 两拍完成与重放数据
  status: planned
- scenario: S-MISS-LOAD
  outcome: Acquire/GrantData 完成拍序与重放边界独立确认
  status: gap
  reason: DC-R-005 inferred；opcode/size/source 与两拍完成边界待 owner 以独立协议确认
- scenario: S-STORE-MISS
  outcome: full_overwrite 判定的 AcquirePerm 与部分 mask AcquireBlock 选择及合并
  status: planned
- scenario: S-STORE-MISS
  outcome: A 通道 grow/param 与 store miss 完成拍位
  status: gap
  reason: DC-R-006 inferred；grow/param 编码与完成拍位未确认
- scenario: S-MISS-CH
  outcome: paddr[6] 通道选择与两通道独立完成/背压恢复
  status: planned
- scenario: S-PREFETCH
  outcome: 预取握手、行装入与 demand load 数据读回
  status: planned
- scenario: S-PREFETCH
  outcome: pf_source 编码、meta_prefetch 清除值/拍位与 CounterFilter 抑制
  status: gap
  reason: DC-R-008 inferred 与 OBS-11：pf_source/CLEAR 值/过滤窗口未确认
- scenario: S-PREFETCH-ALGO
  outcome: 上层预取算法与 L2 hint 生成
  status: out-of-domain
  reason: 属上层预取策略/L2，由上层承接；本层只验证公开 io_prefetch_req 与标记回显
- scenario: S-STORE-HIT
  outcome: store 命中按 mask 更新字节与后续 load 回读
  status: planned
- scenario: S-STORE-HIT
  outcome: store 命中 hit_resp_valid/ bits_id 身份回显
  status: planned
- scenario: S-STORE-HIT
  outcome: store 错误向 LSU/BEU 的交付语义
  status: gap
  reason: OBS-04：store 无 error 字段，错误交付 LSU/BEU 合同未确认
- scenario: S-STORE-MERGE
  outcome: 同 line 连续部分 store 合并/覆盖结果与 replay_resp id（含历史缺陷复验）
  status: planned
- scenario: S-STORE-OOD
  outcome: 上游 store 提交/Sbuffer 转发/错误消费策略
  status: out-of-domain
  reason: 属上层 LSU/Sbuffer，由上层承接；本层只验证公开 store 端口与数组字节结果
- scenario: S-EVICT-DIRTY
  outcome: 脏 victim ReleaseData 完整数据/地址/source 与 D Ack 关联
  status: planned
- scenario: S-EVICT-CLEAN
  outcome: 干净 victim Release 地址/source 与新行 refill
  status: planned
- scenario: S-EVICT-BLOCK
  outcome: release 未完成期间同 block 新 miss 不覆盖 victim
  status: planned
- scenario: S-EVICT-BLOCK
  outcome: 阻塞响应精确字段形态与 Ack 后恢复拍位
  status: gap
  reason: DC-R-010 inferred；阻塞 load/store 响应形态与恢复时序未独立确认
- scenario: S-PROBE
  outcome: resident 行 B probe 的 C ProbeAck/ProbeAckData、地址回显/数据与完成语义
  status: planned
- scenario: S-PROBE
  outcome: probe 非命中行、param 编码与 ProbeAckData 细节
  status: gap
  reason: DC-R-011 inferred；非命中行为、param 编码与 ProbeAckData 来源细节未确认
- scenario: S-ATOMIC-HIT
  outcome: swap/add 命中旧值返回、独立 ALU 写回与后续 load 校验
  status: planned
- scenario: S-ATOMIC-MISS
  outcome: swap/add miss refill 后单次响应与写回
  status: planned
- scenario: S-ATOMIC-LRSC
  outcome: LR/SC 命令编码、结果/身份、block_lr 与 io_lsu_release 语义
  status: gap
  reason: OBS-05 与 DC-R-012 open：LR/SC/block_lr/release 合同未提供
- scenario: S-CMO-BASIC
  outcome: cmoOpReq 握手、A 地址 address[47:0]、denied/corrupt 回传与下一次请求接受
  status: planned
- scenario: S-CMO-BASIC
  outcome: CMO opcode 映射（当前候选 0x6/0x7/0xE 与历史 0xC/0xD/0xE 冲突）
  status: gap
  reason: OBS-07 映射冲突未确认，不能写 confirmed 期望
- scenario: S-CMO-BASIC
  outcome: address[63:48] 高位语义与块对齐合法性
  status: gap
  reason: OBS-06 高 16 位语义与对齐约束未确认
- scenario: S-CMO-UPSTREAM
  outcome: 软件 CMO 策略、地址范围检查与上层串行化
  status: out-of-domain
  reason: 属 CSR/发起方，由上层承接；本层只验证公开 io_cmoOpReq/Resp 与 L2 A 映射
- scenario: S-ERR-REFILL
  outcome: D denied/corrupt 触发对应响应错误位与 io_error_valid 事件
  status: planned
- scenario: S-ERR-REFILL
  outcome: errorPaddr/severity/errorSource 编码、恢复与 BEU 消费
  status: gap
  reason: OBS-09 编码与 BEU 消费合同未确认
- scenario: S-ECC
  outcome: 数据/标签 ECC 检测纠错与上报
  status: gap
  reason: 无公开合法 ECC 注入路径及独立 ECC 配置合同，需 design owner；不得用内部后门冒充合法激励
- scenario: S-FORWARD
  outcome: forward_D/forward_mshr/forward_mshrStData 响应、掩码与 denied/corrupt
  status: gap
  reason: DC-R-018 open 与 OBS-08：转发触发/匹配/掩码合同未提供
- scenario: S-FORWARD-OOD
  outcome: 上游 Sbuffer/LSU 转发触发与消费策略
  status: out-of-domain
  reason: 属 LSU/Sbuffer 上层，由上游承接；本层仅观察公开 s2Resp（S-FORWARD gap）
- scenario: S-SPEC
  outcome: spec candidate/resolve/spec_query 匹配、commit 与回滚
  status: gap
  reason: DC-R-019 open 与 OBS-10：fabric 合同未提供
- scenario: S-WFI
  outcome: wfiReq/wfiSafe 在 idle/pending 与 A 通道屏蔽
  status: gap
  reason: DC-R-020 open 与 OBS-12：wfi/drain 语义与寄存拍位待 owner 确认
- scenario: S-L2HINT
  outcome: l2_hint/l2_pf_store_only 编码与 pf_ctrl 输出
  status: gap
  reason: DC-R-021 open 与 OBS-15：hint/过滤/pf_ctrl 合同未提供
- scenario: S-STATUS
  outcome: io_mshr_store_empty 与在途 store miss 状态
  status: gap
  reason: DC-R-022 open：状态语义与寄存拍位未确认
- scenario: S-STATUS
  outcome: io_l1Miss 事件与 io_sms_agt_evict_req 输出合同
  status: gap
  reason: DC-R-022 open：输出语义与消费者合同未确认
- scenario: S-PERF-BORE
  outcome: 合法空闲 tie-off 下公开输出无 X 且不阻断已规划功能事务
  status: planned
- scenario: S-PERF-BORE
  outcome: perf 42×6b 映射与 bore/SRAM sideband 功能语义
  status: na
  reason: DC-R-023 无功能通过合同；由 perf/DFT/SRAM owner 承接，仅检查 tie-off 与非 X
- scenario: S-DFT-OOD
  outcome: MBIST/DFT 功能模式与 SRAM bore 协议
  status: out-of-domain
  reason: 属 wrapper/DFT/SRAM 基础设施，由 owner 承接；本层仅提供合法 idle tie-off 并核对非 X
- scenario: S-MISSPOOL
  outcome: 并发 A 请求 source 不重复且落在合法身份范围
  status: planned
- scenario: S-MISSPOOL
  outcome: 16+4 资源满阈值、阻塞响应形态与恢复
  status: gap
  reason: DC-R-024 inferred；16+4 pipe 满判定、s2_mq_nack/store replay/handled 形态与恢复拍位未确认
- scenario: S-SIDEBAND-IDLE
  outcome: 空闲驱动下公开输出无 X、无伪响应且不干扰已规划事务
  status: planned
- scenario: S-SIDEBAND-IDLE
  outcome: 未确认侧带端口的实际功能语义
  status: gap
  reason: DC-R-015 open；各子端口语义分别登记于 S-WFI/S-L2HINT/S-STATUS/S-PERF-BORE/S-SPEC/S-FORWARD
- scenario: S-WAKEUP
  outcome: loadWakeup_N_valid/mshrId 与 D Grant/GrantData source 对应及触发语义
  status: gap
  reason: DC-R-017 open；触发条件、拍位与 mshrId 消费语义待 owner 确认
scenarios:
- id: S-RST-IDLE
  requirement: DC-R-001
  status: active
  stimulus: 单时钟 clock 域内由环境把 reset 异步拉高并保持若干拍后释放；释放后上游在 io_lsu_load_0_req_valid=1 驱动合法 8B 对齐 vaddr/vaddr_dup/mask/cmd/instrtype/lqIdx
    字段，保持到 clock 上升沿 io_lsu_load_0_req_valid && io_lsu_load_0_req_ready 握手；L2 manager 在 auto_client_nodes_out_0/1_a_valid
    && a_ready 上升沿接受 Acquire 后，经 d_valid && d_ready 返回协议 GrantData。
  expected: 复位期间公开输出无 X；复位释放后该合法 load 在有限拍内完成请求握手并经 refill 返回 mask 选中字节正确；不对释放到接受的固定拍数作未确认合同断言。
  oracle: 输入 load 地址/掩码历史 + 独立字节/行模型 + 环境返回的 L2 GrantData；复位清扫与 coh_state 语义无独立依据，保持 gap。
  completion: 观察到一次合法 req 握手、对应的 A/D TileLink 事务、响应采样与 mask 选中字节比较；有限窗口内无死锁或额外响应；未确认的复位准入窗口登记 gap 且不判通过。
- id: S-RST-CANCEL
  requirement: DC-R-001
  status: deferred
  reason: 复位清扫拍数、在途取消与释放后准入窗口未独立确认（DC-R-001 open）；承接 design owner，合同确认后补定向场景。
  stimulus: 复位释放后已存在在途 load/store/miss 事务时，由环境再次异步拉高 reset 并保持若干拍后释放，随后再发合法 load。
  expected: 待 design owner 确认复位对在途事务的取消终态、清扫拍数和释放后准入窗口后定义；当前不预设某拍前必须忽略或清除。
  oracle: 无独立复位取消/清扫合同（DC-R-001 open），需 owner 提供生效沿与终态。
  completion: 取得独立合同后补充成对实验并比较复位前后响应、残留 miss 与新请求；当前不执行、不声称通过。
- id: S-LOAD-BASIC
  requirement: DC-R-002
  status: active
  stimulus: 复位完成后上游在 clock 上升沿驱动 io_lsu_load_0_req_valid=1 与合法 vaddr/vaddr_dup/mask/cmd/instrtype/lqIdx 字段，保持到 io_lsu_load_0_req_valid
    && io_lsu_load_0_req_ready 握手；命中则直接观察响应，冷 miss 则由 L2 manager 按 auto_client_nodes_out_*_a/b/d 握手返回 GrantData 后再观察响应。
  expected: 请求在真实 valid/ready 上升沿被接受；io_lsu_load_0_resp_bits_data 的 mask 选中字节等于独立内存模型在输入地址处的值；miss 经历 refill 后仍返回正确数据；不因无
    resp_valid 端口而虚构握手。
  oracle: 请求/地址/mask 输入历史 + 独立字节内存与已返回 GrantData；s2 数据拍与 s3 delayed 字段、非 miss 时 mshr_id/handled 有效性无独立合同（OBS-02/03），保持 gap。
  completion: 观察并记录一次请求握手、必要的 A/D TileLink 事务及候选响应拍快照，完成 mask 选中字节比较；有限窗口内无未偿还 miss 或额外响应；拍位/字段语义 gap 保留。
- id: S-LOAD-MASK
  requirement: DC-R-003
  status: active
  stimulus: 复位/预热后由 LSU 在 io_lsu_load_0_req 上用合法对齐地址与 mask 发起 16B 窗口内不同偏移的 load：字节偏移 0/7/8/15 的单字节 mask、4B 对齐半字/字、低/高 8B 及覆盖全
    16B 窗口的 mask；每次保持 req_valid 直到上升沿 req_valid && req_ready 握手，并等待对应 resp 拍。
  expected: mask 选中的每个字节等于独立字节内存中该地址的值，窗口内字节顺序与地址偏移一致；未选字节不参与期望比较；不把跨窗口或非法对齐组合当正常输入。
  oracle: 独立字节内存 + 输入地址/mask 历史；未选陈旧字节依据 DC-R-003 作 don't-care，不构成合同。
  completion: 所有选定偏移/mask 样本都完成真实握手、可选 refill 及 mask 选中字节逐字节比较；未选字节显式记录为不比较；有限窗口内无额外响应。
- id: S-LOAD-LANE
  requirement: DC-R-004
  status: active
  stimulus: 复位/预热后 LSU 在 io_lsu_load_0/1/2 三个 lane 上于同一或相邻 clock 上升沿分别驱动合法 load（不同行/可并行 bank），各自 req_valid 保持至 req_valid &&
    req_ready 握手；L2 manager 按协议对所需 miss 返回 GrantData。
  expected: 每个 lane 的请求独立被接受并返回各自地址/mask 对应的字节数据；一条 lane 的 valid 或响应不污染其他 lane 数据与握手；无未请求的额外响应。
  oracle: 逐 lane 输入历史 + 独立字节内存；lane 间独立性与数据正确性不依赖 RTL 内部实现。
  completion: 三个 lane 均观察到真实握手与响应快照，逐 lane 比较 mask 选中字节，并结清所有发起请求；有限窗口内无死锁或额外响应。
- id: S-LOAD-CONFLICT
  requirement: DC-R-004
  status: active
  stimulus: 复位/预热后 LSU 在同一 clock 上升沿向 io_lsu_load_0/1（及可选 _2）驱动访问同一 cache line 或同 bank 的合法 load；各 req_valid 保持到握手，L2 响应对应
    miss。
  expected: 待确认并发合法域与仲裁后定义：候选观察 io_lsu_load_N_s2_bank_conflict、s2_rr_bank_conflict、s2_mq_nack 与各 lane 响应，不预设未确认冲突优先级为合同。
  oracle: 尚无独立并发/冲突仲裁合同（DC-R-004 inferred）；不得把未确认冲突当正常功能反例。
  completion: 先由 owner 确认同拍同行/同 bank 合法组合及冲突信号含义，再补定向比较并核对无丢请求/重复响应；当前保留 gap。
- id: S-LOAD-KILL
  requirement: DC-R-016
  status: active
  stimulus: 复位后 LSU 用合法 load 发起 io_lsu_load_0_req_valid 握手，并在该请求流水的候选 s1/s2 拍由 LSU 驱动 io_lsu_load_0_s1_kill / io_lsu_load_0_s2_kill；仅在
    owner 确认的合法 kill 拍位内施加，未确认拍位不作正常反例。
  expected: 按已确认的 kill 合同，s1_kill 取消对应响应、s2_kill 取消对应 miss 请求且不产生对后续无关事务的副作用；当前候选期望（s1 清 s2_valid、s2 取消 miss）待确认。
  oracle: 候选来自 DC-R-016；合法 kill 拍位、取消后响应与 miss 取消语义无独立依据。
  completion: owner 确认 kill 合法拍位与期望后，检查被 kill 请求无响应/无副作用且后续合法请求正常完成；当前仅记录候选激励边界，保留 gap。
- id: S-LOAD-128
  requirement: DC-R-016
  status: deferred
  reason: is128Req 的合法对齐、mask 关系及响应窗口合同未确认（OBS-17），承接 LSU/DCache owner；确认后补定向场景。
  stimulus: 复位/预热后在 io_lsu_load_0_req_valid 握手时置 io_lsu_load_0_is128Req=1，并按 owner 确认的 16B 对齐与 mask 关系驱动 vaddr/mask。
  expected: 待确认 is128Req 合法对齐、mask 与 128b 响应窗口关系后，按独立 16B 窗口模型比较选中字节与 bank 访问效果。
  oracle: is128Req 合同 open（OBS-17）；不能假定任意地址/掩码组合合法。
  completion: 取得 is128Req 独立合同后，补充合法 128b load 并核对响应与相邻字节；当前不执行、不声称通过。
- id: S-MISS-LOAD
  requirement: DC-R-005
  status: active
  stimulus: 复位后 LSU 在 io_lsu_load_0_req 上发起指向未缓存行的合法 load，并在上升沿 req_valid && req_ready 握手；环境 L2 manager 在 auto_client_nodes_out_0/1_a_valid
    && a_ready 接受 Acquire 后，经 D 通道 d_valid && d_ready 按协议分拍返回 GrantData 行数据。
  expected: A 通道出现 AcquireBlock(opcode=6, size=6) 请求，地址为目标行、source 属于 0..15 身份范围；D 通道两拍 GrantData 被正确接收/拼接后 refill 行可被重放 load
    读回，mask 选中字节与独立行数据一致；不重复产生相同 miss 响应。
  oracle: 独立 L2 协议检查器、输入地址历史与由环境实际返回的 GrantData 行数据；opcode/size/source/beat 完成约定来自 DC-R-005 inferred，待 owner 独立确认。
  completion: 观察到 A 请求与 D 两拍完成、refill 后 load 响应采样和 mask 选中字节比较；核对无遗留 miss/A 事务；有限窗口内完成。
- id: S-STORE-MISS
  requirement: DC-R-006
  status: active
  stimulus: 复位后 LSU 在 io_lsu_store_req_valid && io_lsu_store_req_ready 上升沿握手发起 store miss：一组使用全 64 bit mask（mask[63:0] 全 1）的整行覆盖，另一组使用部分掩码；环境
    L2 manager 按 A/D 握手返回所需 GrantData/Grant。
  expected: 全 1 mask 的 store miss 在 A 通道发起 AcquirePerm(opcode=7)，部分 mask 发起 AcquireBlock(opcode=6)；refill 后 store 字节按独立字节账本合并/覆盖，后续
    load 读回一致；不把未确认的 grow/param 组合当已确认期望。
  oracle: 独立 mask 全 1 判定（不看 DUT）+ 字节账本 + 环境 L2 返回行；A 通道 grow/param 与完成拍位待确认。
  completion: 观察两种 store miss 的 A 通道 opcode/地址/source、必要的 D 完成与 store 响应，随后 load 回读逐字节比较；有限窗口内无遗留事务；grow/param 与拍位 gap 保留。
- id: S-MISS-CH
  requirement: DC-R-007
  status: active
  stimulus: 复位后 LSU 分别对 paddr[6]=0 与 paddr[6]=1 的合法 miss 地址发起 load；环境 L2 manager 对两条通道独立接受 A 请求并按协议返回 D GrantData，可在其中一条通道施加背压后恢复。
  expected: 按通道选择模型，paddr[6]=0 的 Acquire 从 auto_client_nodes_out_0_a 通道发出，paddr[6]=1 从 auto_client_nodes_out_1_a 发出；两通道各自完成
    GrantData/refill 后对应 load 返回正确字节；一条通道背压不丢失另一通道响应。
  oracle: 独立地址位选择模型（address[6]）、逐通道 L2 协议检查器与独立字节内存；通道选择依据 DC-R-007 inferred，待 owner 确认。
  completion: 两条通道均观察到真实 A 握手、D 完成与 load 响应比较，通道身份与地址对应；背压恢复后全部事务结清，有限窗口内无死锁。
- id: S-PREFETCH
  requirement: DC-R-008
  status: active
  stimulus: 复位后上游在 io_prefetch_req_valid && io_prefetch_req_ready 上升沿握手发送合法对齐 paddr/vaddr 与待确认的 pf_source_value；环境 L2 manager
    按 A/D 握手返回目标行 GrantData 后，LSU 再向同一行发起 demand load 并在真实 req_valid && req_ready 握手后读取响应。
  expected: 预取请求被接受并走 miss/refill 装入目标行，后续 demand load 可按独立字节模型读回正确数据；meta_prefetch 回显、pf_source 编码、清除值与 CounterFilter 抑制等待
    owner 确认后定义，不写死 CLEAR 值。
  oracle: 输入 paddr/vaddr 历史、环境返回行数据与独立字节模型；pf_source/meta_prefetch/CounterFilter 编码和拍位无独立依据（OBS-11）。
  completion: 观察到预取请求握手、对应 A/D refill 与 demand load 数据比较，并记录 meta_prefetch 原值；编码相关判定保留 gap，不将候选值当 confirmed 期望。
- id: S-PREFETCH-ALGO
  requirement: DC-R-008
  status: out-of-domain
  reason: stride/stream 等预取算法与 L2 hint 生成属上层预取策略，由上层承接；本层只验证公开 io_prefetch_req 与标记回显（S-PREFETCH）。
  stimulus: 由上层预取器决定何时产生 io_prefetch_req 以及 stride/stream 策略，并向 L2 注入 io_l2_hint_0/1；本 DUT 只接收公开预取请求端口。
  expected: 预取算法和 L2 hint 生成策略不属于本 DUT 功能义务。
  oracle: 上层预取算法与 L2 合同。
  completion: 由上层/预取算法验证承接，本层不据此判 DCache 通过。
- id: S-STORE-HIT
  requirement: DC-R-009
  status: active
  stimulus: 复位后先将目标行经 load/refill 置为 resident，再由 LSU 在 io_lsu_store_req_valid && io_lsu_store_req_ready 上升沿握手发起命中 store，按
    64-bit 字节 mask 驱动 data/mask/addr/vaddr/id；等待 store 响应后由 LSU 在 io_lsu_load_0_req 发起同地址 load 校验。
  expected: store 命中时 mask 选中字节被写入新值、未选字节保持原值，后续 load 返回更新后的字节；store 响应按候选输出 io_lsu_store_main_pipe_hit_resp_valid 与 bits_id
    回显请求身份；不对未确认的 store 错误交付路径作断言。
  oracle: 独立字节账本（按 mask 逐字节更新）+ 请求 id 输入 + 独立 load 读回；store 错误交付合同（OBS-04）保持 gap。
  completion: 观察到 store 请求握手、store 响应事件与后续 load 响应，逐字节比较数组内容并核对 id；有限窗口内无额外响应。
- id: S-STORE-MERGE
  requirement: DC-R-009
  status: active
  stimulus: 复位后先对同一 cache line 发起 store miss，在 refill 在途或完成后由 LSU 连续在 io_lsu_store_req 握手发送第二笔部分 mask store（覆盖同一行不同字节），随后发起
    load 回读整行；记录 store replay_resp_valid/bits_id 或 hit_resp。
  expected: 按输入顺序，两笔 store 的 mask 选中字节分别合并到独立字节账本（后写覆盖同字节，不同字节均保留）；后续 load 的 mask 选中字节与最终账本一致；若复现历史 MQ-STORE-MERGE-DATA-PENDING
    则保留 FAIL 并归因，不改期望掩盖；replay_resp/hit_resp 的 id 回显请求身份。
  oracle: 独立按序字节账本 + 输入 store 请求历史 + 独立 load 模型；store merge 行为依据 DC-R-009 inferred，但最终字节结果可由请求历史独立导出。
  completion: 观察到两笔 store 请求握手、相应响应事件与后续 load 比较，逐字节核对最终行内容并结清所有请求；失败保留原始证据。
- id: S-STORE-OOD
  requirement: DC-R-009
  status: out-of-domain
  reason: Sbuffer 转发、store 提交与 store 错误消费属上层，由 LSU/Sbuffer 承接；本层只验证公开 store 接口与数组字节结果（S-STORE-HIT/MERGE）。
  stimulus: 由上层 LSU/Sbuffer 决定 store 提交、转发与错误消费策略；本 DUT 只接收公开 io_lsu_store_req 与输出 store 响应。
  expected: 上游提交/转发/错误消费策略不属于本 DUT 功能义务。
  oracle: LSU/Sbuffer 上层合同。
  completion: 由 LSU/Sbuffer 验证承接，本层不据此判 DCache 通过。
- id: S-EVICT-DIRTY
  requirement: DC-R-010
  status: active
  stimulus: 复位后 LSU 通过对同一 set 的 4 个 way 对应的 4 条不同行地址发起 load/refill 填入缓存，并用 store 将其中至少一条行标脏；再对同一 set 的第 5 条不同行发起 load，触发 victim
    替换；环境 L2 manager 允许 C 通道握手并在 D 通道按协议返回对应 ReleaseAck，同时可对 c_ready 施加背压。
  expected: 被选中的脏 victim 经 C 通道发出 ReleaseData（含完整行数据，数据等于独立账本中该 victim 行的最终内容，地址为该 victim 行地址），source 落在 0x11..0x22；D 通道 ReleaseAck
    的 source 与 C 事务关联；不预设具体替换 way，只要求 victim 是 4 条 resident 行之一且数据一致。
  oracle: 独立 set/way resident 行账本与每行字节内容 + L2 C/D 协议检查器；替换策略未指定，采用集合型独立 oracle。
  completion: 填满 4 way 后观察到一次真实 victim C 事务、C 握手与 D Ack 对应，数据/地址/源身份与账本一致；第 5 条 load 在 release 完成后返回正确字节；有限窗口内结清。
- id: S-EVICT-CLEAN
  requirement: DC-R-010
  status: active
  stimulus: 复位后填入同一 set 4 条互不相同的干净行（不经 store），再对同 set 第 5 条行发起 load miss 触发替换；环境 L2 manager 按协议接受 C 通道响应并返回 D Ack。
  expected: 干净 victim 经 C 通道发出 Release（不含数据语义），地址等于选中的 resident victim 行地址、source 属于 0x11..0x22，且该 victim 从独立 resident 账本中移除；新行
    refill 后 load 数据正确。
  oracle: 独立 resident 行集合与地址账本 + C/D 协议检查器；不预设替换 way。
  completion: 观察到干净 victim 的 C Release 握手与 D Ack 关联、新行 load 响应数据比较；victim 地址属于先前 resident 集合且非新行；有限窗口内无遗留事务。
- id: S-EVICT-BLOCK
  requirement: DC-R-010
  status: active
  stimulus: 在 S-EVICT-DIRTY/CLEAN 的 victim C 事务已发出但 c_ready 背压尚未完成或 D Ack 未返回期间，LSU 对同一 victim block 发起新的合法 load/store miss；随后释放
    c_ready 并由 L2 manager 完成 D Ack。
  expected: 未完成 release 期间不得对同一 block 发起覆盖 victim 的第二笔并发 A 事务，后续请求等待或按候选返回阻塞（load miss=1/handled=0 或 store replay_resp）；Ack
    后阻塞解除并完成新请求且数据正确；具体阻塞字段形态和恢复拍位待确认。
  oracle: 独立 block 在途 release 账本 + A/C/D 协议检查器；阻塞响应精确形态和恢复时序依据 DC-R-010 inferred，保持 gap。
  completion: 观察到 release 未完成前无同 block 冲突第二笔覆盖、阻塞期内无数据破坏、Ack 后请求最终完成并读回正确数据；精确阻塞字段/拍位 gap 保留。
- id: S-PROBE
  requirement: DC-R-011
  status: active
  stimulus: 复位后先经 load/refill（及可选 store 弄脏）使目标行 resident，再由环境 L2 manager 在 auto_client_nodes_out_0/1_b_valid 驱动合法 probe（b_ready
    由 DUT 输出，二者上升沿握手接受）；随后 DUT 在 C 通道输出响应，环境通过 c_ready 握手接受并按需要返回 D Ack。
  expected: 对 resident 行的 probe 在 C 通道产生 ProbeAck(opcode=4) 或含数据的 ProbeAckData(opcode=5)，地址回显目标行，数据等于独立行账本中该行内容（脏行含数据）；voluntary=0
    的 probe ack 在 C 握手后完成而不等待 D Ack；param 编码与 probe 非命中行行为待确认。
  oracle: 独立 resident 行目录/数据账本 + probe/C 通道协议检查器；param/ProbeAckData 细节及非命中响应依据 DC-R-011 inferred，保持 gap。
  completion: 观察到 B 通道接受、C 通道响应握手及地址/数据/opcode 比较，并确认 C 握手后不错误等待 D Ack；有限窗口内结清 probe。
- id: S-ATOMIC-HIT
  requirement: DC-R-012
  status: active
  stimulus: 复位后先使目标行 resident 并写入已知旧值；再由 LSU 在 io_lsu_atomics_req_valid && io_lsu_atomics_req_ready 上升沿握手发起合法 swap/add 命中请求，驱动
    vaddr/addr/word_idx/amo_data/amo_mask/amo_cmp/cmd；等待 io_lsu_atomics_resp_valid 后由后续 load 回读目标窗口。
  expected: swap/add 命中时 io_lsu_atomics_resp_valid 仅产生一次，resp_bits_data 的适用窗口返回旧值，写回结果等于独立 ALU 模型（swap 取 amo_data，add 为旧值+amo_data）且后续
    load 读到新值；word_idx/amo_mask 映射与命令集合待 owner 确认。
  oracle: 独立原子 ALU 模型 + 输入旧值账本 + 请求身份历史；命令/窗口映射依据 DC-R-012 inferred，待确认。
  completion: 观察到 atomics 请求握手、单次 resp_valid、旧值/新值比较及后续 load 校验；有限窗口内无额外响应。
- id: S-ATOMIC-MISS
  requirement: DC-R-012
  status: active
  stimulus: 复位后 LSU 对未缓存行在 io_lsu_atomics_req 上握手发起合法 swap/add miss，环境 L2 manager 按 A/D 协议返回 refill 行数据，随后 DUT 完成读改写并输出响应，再由
    load 回读。
  expected: miss 在 refill 后按独立 ALU 模型完成旧值返回与结果写回，响应只出现一次，后续 load 收到新值；A/D 事务地址/source 与 miss 关联。
  oracle: 独立 ALU + 环境返回行数据 + L2 协议检查器；miss 完成时序依据 DC-R-012 inferred。
  completion: 观察到合法请求握手、refill A/D 完成、单次 atomics 响应与后续 load 比较；有限窗口内无遗留事务。
- id: S-ATOMIC-LRSC
  requirement: DC-R-012
  status: deferred
  reason: LR/SC 命令集合、成功/失败结果编码与 block_lr/io_lsu_release 语义未确认（OBS-05），承接 LSU/atomic owner。
  stimulus: 在 owner 提供合法 LR/SC 命令编码、地址对齐及预留状态合同后，由 LSU 在 io_lsu_atomics_req 握手发起 LR 与 SC 序列并观察 io_lsu_atomics_block_lr / io_lsu_release。
  expected: 待确认 LR/SC 成功/失败语义、resp_bits_data[0] 与 resp_bits_id 编码、block_lr 和 io_lsu_release 含义后定义；未确认前不构造 LR/SC 正常激励。
  oracle: LR/SC 与 block_lr 合同 open（OBS-05），需 LSU/atomic owner 提供。
  completion: 取得独立合同后补成功/失败对与 block_lr/release 比较；当前不执行、不声称通过。
- id: S-CMO-BASIC
  requirement: DC-R-013
  status: active
  stimulus: 复位后上层在 io_cmoOpReq_valid && io_cmoOpReq_ready 上升沿握手发送合法 cmoOpReq_bits_opcode 与 address，并置 io_cmoOpResp_ready 接受响应；环境
    L2 manager 在 A 通道握手后返回 D Grant/Ack（可选择返回 denied/corrupt），随后再发下一笔 CMO。
  expected: cmoOpReq 被接受后 A 通道请求地址等于输入 address[47:0]，D 响应驱动 cmoOpResp_valid 并按环境响应回传 denied/corrupt，响应握手后下一笔 CMO 可再次被接受；A
    通道 opcode 映射等待 owner 确认（当前 RTL 候选与历史记录冲突），高 16 位地址合法性待确认。
  oracle: 独立 CMO 请求/响应握手与 D 响应回传模型 + L2 协议检查器；A opcode 映射（OBS-07）与高 16 位语义（OBS-06）无独立一致依据，保持 gap。
  completion: 观察到 CMO 请求握手、A 请求地址与 D 响应到 cmoOpResp 的 denied/corrupt 传递及下一次 CMO 可接受；映射/高位相关判定保留 gap，不写 confirmed 期望。
- id: S-CMO-UPSTREAM
  requirement: DC-R-013
  status: out-of-domain
  reason: CMO 软件语义、地址范围检查与上层串行化由 CSR/发起方承接；本层只验证公开 io_cmoOpReq/Resp 与 L2 A 映射（S-CMO-BASIC）。
  stimulus: 由上层 CSR/CMO 发起方决定清理/刷新/失效的软件语义、地址范围与串行化策略，本 DUT 只接收公开 io_cmoOpReq 并回传 io_cmoOpResp。
  expected: 上层 CMO 策略、范围检查与串行化不属于本 DUT 功能义务。
  oracle: 上层 CMO 发起方合同。
  completion: 由上层验证承接，本层不据此判 DCache 通过。
- id: S-ERR-REFILL
  requirement: DC-R-014
  status: active
  stimulus: 复位后 LSU 发起合法 load/store/atomics miss，环境 L2 manager 在 D 通道返回 GrantData 时按协议置 denied 或 corrupt（合法错误响应域），在 clock
    上升沿 d_valid && d_ready 完成握手；观察对应响应错误位与 io_error_valid/字段。
  expected: D denied/corrupt 被对应请求消费：load 的 io_lsu_load_N_resp_bits_tl_error_delayed_tl_denied/corrupt 或 atomics resp_bits_tl_error
    按错误域置位，io_error_valid 产生错误事件；不把 errorPaddr/severity/errorSource 的具体编码写成未确认期望。
  oracle: 环境实际返回的 D denied/corrupt 来源 + 独立错误传播模型；error 字段编码与 BEU 消费合同依据 OBS-09 待确认，ECC 另见 S-ECC。
  completion: 观察到错误 D 握手、对应请求错误字段变化与 io_error_valid 事件；记录字段快照并对照环境错误来源；编码/恢复语义 gap 保留。
- id: S-ECC
  requirement: DC-R-014
  status: deferred
  reason: 当前无公开合法 ECC 注入路径、SECDED 模式与错误编码合同未提供，承接 design owner；不得用内部后门冒充合法激励。
  stimulus: 在 owner 提供合法 ECC 错误注入接口/配置合同后，对数据/标签 SRAM 行施加可定义错误并由正常 load/store 路径观察检测、纠错与 io_error；不得用隐藏后门强制内部位作为正常功能激励。
  expected: 待确认 SECDED 模式、单/双 bit 行为、纠错/重放与 io_error/severity/source 编码后定义；当前无可用公开合法注入路径。
  oracle: ECC 配置与注入合同未提供（OBS 相关），需 design owner。
  completion: 取得独立 ECC 合同与合法注入方式后补成对实验；当前不执行、不声称通过。
- id: S-FORWARD
  requirement: DC-R-018
  status: deferred
  reason: forward 触发条件、匹配规则与 mask/denied/corrupt 语义未提供（DC-R-018 open），承接 LSU/Sbuffer owner。
  stimulus: 在 LSU/Sbuffer owner 提供合法 forward_D_0..2_0/1、forward_mshr_0..2、forward_mshrStData_0..2 请求时序与匹配合同后，由生产者按合同在 s0Req/s1Req
    输入驱动 mshrId/paddr，并观察 s2Resp 输出。
  expected: 待确认 forward s2Resp_valid/forwardData/forwardMask/denied/corrupt 与 mshrId/paddr 匹配、forward_D 无 mask 的语义后定义；当前不构造未确认请求组合。
  oracle: forward 合同 open（DC-R-018/OBS-08），需 LSU/Sbuffer owner。
  completion: 取得独立合同后补请求-响应账本比较并结清义务；当前不执行、不声称通过。
- id: S-FORWARD-OOD
  requirement: DC-R-018
  status: out-of-domain
  reason: Sbuffer/LSU 的转发触发、优先级与消费者策略属上层，由 LSU/Sbuffer 承接；本层仅观察公开 s2Resp（见 S-FORWARD gap）。
  stimulus: 上游 LSU/Sbuffer 决定何时发起转发、优先级与消费响应策略；本 DUT 仅提供公开 forward 响应端口。
  expected: 上游转发策略与消费不属于本 DUT 功能义务。
  oracle: LSU/Sbuffer 上层合同。
  completion: 由 LSU/Sbuffer 验证承接，本层不据此判 DCache 通过。
- id: S-SPEC
  requirement: DC-R-019
  status: deferred
  reason: spec fabric 匹配/提交/回滚合同与合法输入域未提供（DC-R-019 open），承接 spec fabric owner。
  stimulus: 在 spec fabric owner 提供合法 candidate ready、spec_query grant 与匹配/提交/回滚合同后，由上层驱动 auto_spec_fabric_source_out_candidate_0..2_ready
    与 spec_query 0..2 grant，观察 candidate/resolve 输出。
  expected: 待确认 candidate valid/ready 字段（vaddr/paddr/grow/id/alias/prefetch/channel）与 resolve valid/id/commit 的匹配、提交和回滚语义后定义；当前不主观断言。
  oracle: spec fabric 合同 open（DC-R-019/OBS-10），需 spec fabric owner。
  completion: 取得独立 fabric 合同后补成对实验与比较；当前不执行、不声称通过。
- id: S-WFI
  requirement: DC-R-020
  status: active
  stimulus: 复位后上层在 clock 上升沿驱动 io_wfi_wfiReq=1/0，分别在无 pending（空闲）与存在未完成 miss/CMO 的状态下保持若干拍；同时观察 io_wfi_wfiSafe 与 A 通道 a_valid。
  expected: 候选期望：无 pending 时 wfiSafe 上升、存在 pending 时 wfiSafe 为 0；wfiReq 为 1 时 CMO 等 A 通道 valid 被屏蔽，撤销后恢复；具体寄存拍位与 drain 保证待
    owner 确认，不把候选写死为 confirmed。
  oracle: DC-R-020/RTL 候选；wfiReq/wfiSafe 合同与 pending 定义 open（OBS-12），缺独立依据。
  completion: 观察到真实 wfiReq 驱动与 wfiSafe/A valid 快照并按候选 gap 记录；取得独立合同后再补比较，当前不判通过。
- id: S-L2HINT
  requirement: DC-R-021
  status: deferred
  reason: l2_hint/sourceId、l2_pf_store_only 编码与 pf_ctrl 语义未提供（DC-R-021 open），承接 L2/预取 owner。
  stimulus: 在 L2/预取 owner 提供 io_l2_hint_0/1_valid/sourceId、io_l2_pf_store_only 合法编码与时序后，由环境驱动这些输入并观察 io_pf_ctrl_0/1_enable/confidence。
  expected: 待确认 hint 编码、store_only 过滤语义及 pf_ctrl 输出含义后定义；当前不构造未确认编码组合。
  oracle: L2/预取侧带合同 open（DC-R-021/OBS-15），需 L2/预取 owner。
  completion: 取得独立合同后补定向比较；当前不执行、不声称通过。
- id: S-STATUS
  requirement: DC-R-022
  status: active
  stimulus: 复位后先观察空闲态，再由 LSU 发起含 store miss 的合法请求并在 refill 完成前后观察 io_mshr_store_empty；在发生 miss 时观察 io_l1Miss，并在触发驱逐请求时观察 io_sms_agt_evict_req_valid/bits_vaddr。
  expected: 候选期望：io_mshr_store_empty 反映 16 个 MissEntry 与 4 个 parallel pipe 均无 hasStore；io_l1Miss 为 miss 事件寄存输出；io_sms_agt_evict_req
    来自 MissQueue 驱逐；具体语义与采样拍位待 owner 确认。
  oracle: 独立在途 store/miss/驱逐账本可作为部分输入；状态输出语义与消费者合同 open（DC-R-022）。
  completion: 观察到各状态信号在 idle/store miss/miss/驱逐条件下的真实快照并记录与独立账本对应；合同未确认前保留 gap，不判通过。
- id: S-PERF-BORE
  requirement: DC-R-023
  status: active
  stimulus: 测试环境为 boreChildrenBd_bore/bore_1 与 sigFromSrams_bore_* 的 req/all/writeen/readen/be/addr/indata/ram_* 引脚提供 owner
    确认的合法空闲 tie-off（当前仅候选全 0），运行复位与一笔合法 load/store 事务，同时观察 io_perf_0..41_value、bore ack/outdata 与所有公开输出。
  expected: 在合法空闲 tie-off 下公开输出无 X、无伪 ack/outdata 或功能干扰，已规划 load/store 事务仍正确完成；perf 映射与 bore/SRAM/MBIST 功能语义无功能通过合同，不作为 PASS
    依据。
  oracle: 非 X/不干扰是独立性质；perf/bore/DFT 无功能合同（DC-R-023），tie-off 合法值待 owner 确认。
  completion: 观察到复位及一笔合法事务期间公开输出无 X、功能响应正确且无伪 bore ack；记录 tie-off 候选值与 gap；语义项标 na 并明确由 owner 承接。
- id: S-DFT-OOD
  requirement: DC-R-023
  status: out-of-domain
  reason: MBIST/DFT 模式与 SRAM bore 协议属 wrapper/DFT/SRAM 基础设施，由 owner 承接；本层只提供合法 idle tie-off 并核对非 X。
  stimulus: 由 wrapper/DFT/片上 SRAM 测试基础设施控制 MBIST/DFT 模式与 SRAM bore 协议；本层仅给合法空闲 tie-off。
  expected: DFT/MBIST 功能模式与 SRAM bore 协议不属于本次 DCache 功能 UT 范围。
  oracle: wrapper/DFT/SRAM owner 合同。
  completion: 由 DFT/SRAM 验证承接；本层仅核对合法 idle tie-off 与非 X（S-PERF-BORE）。
- id: S-MISSPOOL
  requirement: DC-R-024
  status: active
  stimulus: 复位后 LSU 连续发起指向 17 条以上不同 cache line 的合法 load/store miss，由环境 L2 manager 故意延迟 D 通道响应或仅对部分请求返回 GrantData，使 16 个 MissEntry
    及候选 parallel pipe 资源被占用；随后再发一笔新 miss，最后逐步返回 D 响应恢复。
  expected: 独立资源账本记录在途 miss 资源（最多 16 个 MissEntry 与候选 4 pipe），并发 A 请求的 source 不重复且落在 0..15/0x11..0x22 合法范围；资源满后的新 miss 按候选返回
    handled=0/miss=1 或 s2_mq_nack/store replay_resp 且不破坏已有事务；恢复后全部请求完成且数据正确。
  oracle: 独立在途事务/身份账本与 A/D 协议检查器；16+4 满判定阈值、阻塞响应精确形态与恢复拍位依据 DC-R-024 inferred，保持 gap。
  completion: 观察到池满触发、新请求阻塞响应及恢复后所有原请求完成与数据比较；核对无重复 source/丢失请求；阈值与阻塞形态 gap 保留。
- id: S-SIDEBAND-IDLE
  requirement: DC-R-015
  status: active
  stimulus: 复位后为所有未确认侧带输入（io_l2_hint_0/1、io_l2_pf_store_only、io_wfi_wfiReq、spec fabric candidate ready/spec_query grant、预取侧带及
    bore/DFT 侧带）提供候选合法空闲值，随后由 LSU 发起一笔合法 load/store 事务，同时观察所有公开输出无 X/无伪响应。
  expected: 空闲驱动下公开输出无 X，已规划 load/store 正常完成且不产生未请求的 A/C/E/error/forward/candidate/fabric 事件；各侧带端口具体功能语义仍按子要求 gap 处理，不把空闲
    tie-off 当功能合同。
  oracle: 独立非 X/无伪事件性质 + 已规划事务输入历史；侧带端口合同 open（DC-R-015），功能期望未定义。
  completion: 观察到公共输出非 X、无伪事件且已规划事务通过；各项侧带功能语义登记 gap（S-WFI/S-L2HINT/S-STATUS/S-PERF-BORE/S-SPEC/S-FORWARD）待 owner 确认。
- id: S-WAKEUP
  requirement: DC-R-017
  status: active
  stimulus: 复位后在未完成 load miss 存在期间，由环境 L2 manager 经 auto_client_nodes_out_0/1_d_valid && d_ready 返回 Grant 或 GrantData，同时观察
    io_lsu_loadWakeup_0/1_valid 与 bits_mshrId 及 D 通道 opcode/source。
  expected: 候选期望：对应通道的 loadWakeup_N_valid 在 D Grant/GrantData 事件时置位且 mshrId 等于 D source[3:0]；无 ready 握手，具体触发条件、有效拍位与消费语义待
    owner 确认。
  oracle: 输入 miss 身份历史与 D 通道实际事务（环境可观测）；触发条件/语义依据 DC-R-017 open。
  completion: 观察到未完成 miss 的 D 响应与 loadWakeup 输出快照，记录 valid/mshrId 与 D source 对应；合同未确认前保留 gap，不判通过。
```
