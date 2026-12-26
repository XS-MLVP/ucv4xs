
# LoadQueueRAW 设计规格

## 1. 本次 DUT、参数与版本

本次验证的 DUT 为开源 XiangShan 层的 LoadQueueRAW（leaf 级 RAW 违例检测队列），工程登记 top 为 LoadQueueRAW，testbench 为 loadqueueraw，测试入口为 ut_project/tests。RTL 盘点以 UTProject(action="inspect") 的指纹为准：LoadQueueRAW/LoadQueueRAW.sv（CIRCT firtool-1.162.0-param 生成）、LoadQueueRAW/LoadQueueRAW.scala、LoadQueueRAW/LoadQueue.scala、LoadQueueRAW/LqMaskModule.sv、LoadQueueRAW/LqPAddrModule_1.sv、LoadQueueRAW/BitMapFreeList_1.sv 及 DelayN*/DelayNWithValid* 辅助模块，构建依赖清单为 LoadQueueRAW/filelist.f。

本次实际参数（由当前 RTL 端口与生成物观测，标记为 inferred，尚缺独立参数文档确认）：

- LoadQueueRAWSize = 56（CAM 槽位 0..55 与 6-bit 分配索引；多份工作区附带说明文档也记为 56）；
- LoadPipelineWidth = 3（io_query_0..2）、StorePipelineWidth = 2（io_storeIn_0..1 与两个 io_rollback_*）；
- PartialPAddrWidth = 24、地址比较域为 paddr[27:4]（LoadQueueRAW.scala:60-64,93-103；DCacheVWordOffset 定义未随本次输入提供，按 4 推断）；
- 16 字节 mask（io_query_*_req_bits_mask 与 io_storeIn_*_bits_mask 均为 16-bit）；paddr 48-bit；
- 指针/身份位宽：ROB flag + 8-bit value + isFormer、SQ first_flag + second_flag + 6-bit value、FTQ flag + 6-bit value + 5-bit offset；
- 选择流水：写 CAM/pAddr/mask 的 numWDelay=2；最老选择级数由 TotalSelectCycles = ceil(log2Ceil(LoadQueueRAWSize)/log2Ceil(RollbackGroupSize)) + 1 决定（LoadQueueRAW.scala:249-251），当前 56 项下推断 RollbackGroupSize=8、TotalSelectCycles=3；生成物 DelayN_10.sv:52-58 确认为 3 级寄存，首轮需用最小原生用例实测响应相位。

版本来源：工作区未提供启动时登记为独立文档的规格文件（input_inventory.json 的 documents={}、document_mode="derive"）；工作区附带的 LoadQueueRAW/design__load-queue-raw.md、design__README.md、verification__README.md、verification__plan.md 记录了相互不一致的基线编号（public-a0c2a26cb、public-e716c7658、public-9b0eeb0a5），且明确自述为验证侧整理、未声明设计 owner 批准。因此这些文档和 RTL 推断只作为候选来源，不能作为 confirmed 的独立依据。旧文档中提到的 DelayNWithValid_160 与 checkpoint_id 等字段在当前输入快照（DelayNWithValid_113/159/65/62/158）和导出端口中不存在，引用时以当前 RTL 为准并保留差异。

## 2. 输入盘点与来源状态

| 输入类别 | 实际位置与观测 | 依据状态与缺口 |
|---|---|---|
| 项目入口 | ut_project/workspace.json、pytest.ini、toffee.toml；UTProject(action="inspect") 返回 dut=LoadQueueRAW、project=ut_project、testbench=loadqueueraw、environment=env/__init__.py、tests=tests | 已由工具盘点；尚无环境文件与用例（后续阶段实现） |
| RTL 源码 | input_inventory.json 的 14 个文件及 SHA-256；LoadQueueRAW/filelist.f 列出 12 个 .sv 编译单元 | confirmed 为工作区当前实际输入文件；变化须重新盘点 |
| 独立需求文档 | documents={}；工作区附带 Markdown 说明仅为验证侧旧材料 | open：缺启动时登记的权威合同；后续要求/场景只能先标 inferred/open |
| 构建配方 | runtime_options.ut_native_build_recipe=null、ut_dut_package=null | open：构建阶段需按实际 RTL 调用 BuildToffeeDUT；没有已登记配方复用 |
| 已有验证产物 | ut_project/results/input_inventory.json、docs/spec/design/LoadQueueRAW.md、docs/spec/verification/LoadQueueRAW.md、docs/bugs/issue_template.md | 本轮保留输入盘点原件不覆盖；规格骨架待后续阶段补全；尚无 run/构建/用例产物 |

输入盘点文件 ut_project/results/input_inventory.json 已存在且与 UTProject(action="inspect") 的真实返回一致，本阶段不覆盖、不虚构不存在的输入。

## 3. DUT 功能、端口与责任边界

### 3.1 功能概述与真实端口核对

LoadQueueRAW 是 LoadQueue 下的 RAW 检测叶子块：它在老 store 尚未获得地址时记录可能需要检查的 load（query），在 store 地址到达时按地址/字节 mask 与年龄筛选出最年轻于该 store 且已有数据的冲突 load，为每个 store 端口输出其最老违例 load 的 rollback，并从两个 rollback 中选择最老者输出 mdpTrain，同时输出 lqFull 和两个性能事件值。

| 端口组 | 方向与实际位宽（LoadQueueRAW.sv:46-166） | 语义与协议义务 |
|---|---|---|
| clock / reset | input 各 1-bit | 唯一时钟 clock；reset 为高有效异步复位（LoadQueueRAW.sv:6177 always @(posedge clock or posedge reset)，BitMapFreeList_1.sv:1298 同）；无 reset 输出或握手；复位保持拍数、释放后暖机与在途条目终态无权威合同（open） |
| io_redirect_valid / bits_level / bits_robIdx_{flag,value[7:0],isFormer} | input，Valid-only（valid + bits） | 无 ready、无背压义务；本模块过滤使用 robIdx.needFlush(redirect)，生成 RTL 中 io_redirect_bits_level 参与 needFlush 判定（LoadQueueRAW.sv:1100-1107、1533-1539、2477-2500 等），bits_level 不是无关字段；合法 redirect 编码与 level 语义来自上游，缺独立合同 |
| io_query_0..2_req_valid / req_bits / req_ready | input valid + bits，output ready（每 lane） | Decoupled 风格仅存在于 req：在上升沿 req.valid && req.ready 记为接受；bits 含 robIdx(flag,8,isFormer)、paddr[47:0]、sqIdx(first_flag,second_flag,6)、dataValid、mask[15:0]、isRVC、ftqPtr(flag,6)、ftqOffset[4:0]；没有 query 响应端口 |
| io_query_0..2_revokeLastCycle / revokeLastLastCycle | input 各 1-bit（每 lane） | 无握手、无返回；两拍撤销历史窗口，合法时序来自上游 producer，未提供合同 |
| io_storeIn_0..1_valid / bits | input，Valid-only（每 lane） | 无 ready、无背压义务；bits 含 uop.robIdx(flag,8,isFormer)、uop.ftqPtr(flag,6)、uop.ftqOffset[4:0]、uop.isRVC、tlbMiss、paddr[47:0]、mask[15:0]、wlineflag；不虚构 ready/保持约束 |
| io_rollback_0..1_valid / bits | output，Valid-only（每 lane） | 无 ready；bits 仅导出 load ftqIdx(flag,6)、ftqOffset[4:0]、isRVC、robIdx(flag,8,isFormer) 与 store stFtqIdx(flag,6)、stFtqOffset[4:0]、stIsRVC；内部 Redirect 的 level/satpFlush/checkpoint/tracertl 等未导出，见第 4 节 |
| io_mdpTrain_valid / bits | output，Valid-only | 无 ready；bits 仅导出 ftqIdx_value[5:0]、ftqOffset[4:0]、isRVC、stFtqIdx_value[5:0]、stFtqOffset[4:0]、stIsRVC；无 robIdx 与 FTQ flag 字段，见第 4 节 |
| io_stAddrReadySqPtr_first_flag / second_flag / value[5:0] | input，SqPtr | 6-bit value + 两个 flag 位；合法多 flag 环语义与推进规则来自 StoreQueue/上游，未提供合同 |
| io_lqFull | output 1-bit | 等于 !freeList.io.canAllocate(0)（LoadQueueRAW.sv:19034）；与预分配 ready 不同，不假设与所有 ready 同拍相等 |
| io_perf_0_value / io_perf_1_value | output 各 6-bit | 事件值（非累计）：perf0 = PopCount(io.query.map(_.req.fire)) 两级寄存，perf1 = 任意 rollback 有效的 OR 两级寄存（LoadQueueRAW.scala:383-400；LoadQueueRAW.sv:19035-19036）；高位恒 0 为源码推断 |

参数、时钟与复位核对结论：clock 为唯一时钟；reset 异步高有效并清除 allocated、datavalid 与 FreeList 窗口等状态；UopEntry 数据寄存器（pc/robIdx/... 及部分 DelayN/DelayNWithValid 数据寄存器）无复位，输出有效依赖复位清零的 valid 路径，因此复位后需覆盖输出流水深度的暖机窗口（具体拍数待合同确认）。生成 RTL 未保留 Scala 源码中的 assert/XSError 检查（当前 .sv 无 assert/fatal），源码断言不能作为产物检查依据。

### 3.2 责任边界与行为族

| 行为族 / 语义 | 来源版本/条款 | 本层责任与输入前提 | 观察点/禁止副作用 | 上层承接 | 状态与证据 |
|---|---|---|---|---|---|
| 入队与容量（RAW-ALLOC/RAW-CAPACITY） | LoadQueueRAW.scala:117-178,215；BitMapFreeList_1.sv:1581-1585；design__load-queue-raw.md#2（候选） | 仅当 query 请求有效、SQ 位于 stAddrReadySqPtr 之后且未被当前 redirect 取消时分配槽；3 lane 按前方需要分配的 lane 数压紧 offset；FreeList 预分配 ready；lqFull 表达当前空闲窗口为零 | io_query_*_req_ready、io_lqFull；同拍新分配不参与当前 store 检查 | LoadQueue/Backend 提供合法 query 与 SQ 指针（不在本层证明） | inferred；需独立合同确认合法域 |
| 地址/mask/data 冲突（RAW-ADDRESS/RAW-MASK/RAW-DATA） | LoadQueueRAW.scala:60-64,105-115,160-174,305-316；LqPAddrModule_1.sv:1407-1412；LqMaskModule.sv；design__load-queue-raw.md#3（候选） | 比较 24-bit partial paddr 与 16-bit mask，wlineflag 切换 word/line 语义；仅更年轻、已 dataValid、未被当前 redirect/revoke 排除的已分配 load 可命中 | 违例以 io_rollback_*_valid/bits 观察；不匹配地址/mask/较老 load/无效 dataValid 禁止产生有效 rollback | 上游保证合法 paddr/mask/wlineflag、dataValid 与身份编码 | inferred；word/line 高位 alias 与 mask 相交细节需实测确认 |
| 最老选择与年龄（RAW-ORDER） | LoadQueueRAW.scala:90,249-301,311-323；design__load-queue-raw.md#3（候选） | 在每个 store 端口按 ROB 年龄选最老违规 load；只针对比 store 年轻的 load；same-ROB former/latter 顺序；两端口独立 | 输出 rollback 的 ROB/FTQ/isRVC 字段；无效 payload 不比较 | 上游保证 ROB/SQ/FTQ 合法活动窗口 | inferred；活动窗口与回绕边界待合同确认 |
| 写入/选择流水与取消（RAW-PIPELINE/RAW-REDIRECT/RAW-REVOKE/RAW-DRAIN） | LoadQueueRAW.scala:137-214,287-334,336-380；DelayN_10.sv:52-80；design__load-queue-raw.md#4（候选） | CAM 写有 2 级延迟；store 地址/元信息与旧状态对齐；redirect 与 load revoke（1/2 拍）在采样/选择/输出窗口过滤候选；选择流水不取消已采样的旧快照；stAddrReadySqPtr/redirect/revoke 合并回收记录 | rollback 相位与字段对齐；被取消 load 不得再输出有效 rollback；记录清除不等于容量立即归还 | LoadQueue 提供 redirect、revoke、指针与 store 输入 | inferred；精确 N+2 相位及 revoke 删除边界需首轮实测确认 |
| 输出与性能（RAW-ROLLBACK/RAW-TRAIN/RAW-PERF/RAW-IDLE） | LoadQueueRAW.scala:336-400；LoadQueueRAW.sv:129-165,19034-19036；design__load-queue-raw.md#5（候选） | 两个 store 端口独立输出最老违例；mdpTrain 从有效 rollback 中选最老（年龄相同按 RTL 优先级）；perf 两路事件按实际寄存延迟计数；空闲/无效输入禁止副作用 | 仅导出端口可见字段：rollback 的 ftqIdx/offset/isRVC/robIdx、stFtq/stIsRVC；mdpTrain 的 ftqIdx_value/offset/isRVC 与 st*；io_perf_0/1_value | 使用 rollback/mdpTrain 的 LoadQueue/Backend 不在本层验证 | inferred；旧文档声称的 checkpoint_id/pc/level 等在导出端口中不存在，见第 4 节 |
| 复位与空闲（RAW-RESET/RAW-IDLE） | LoadQueueRAW.scala:91,115,183-213；LoadQueueRAW.sv:6177-6179；design__load-queue-raw.md#5（候选） | reset 应取消旧义务并回到空状态；空闲时不得产生分配/恢复 | reset 后新条目实际 rollback 与旧条目负探针；空闲输出无有效 rollback | 系统复位/上层提供合法 reset 序列 | open：reset 保持拍数、生效沿与旧条目终态缺独立权威合同 |

**责任边界（本层负责）**：query 入队判定与容量反馈、地址/mask 冲突检测、年龄过滤与最老选择、rollback/mdpTrain 输出、性能事件输出及本层状态按 redirect/revoke/stAddrReadySqPtr 的释放。

**责任边界（不在本层）**：load/store 指令产生与合法编码、ROB/SQ/FTQ 实际语义与活动窗口、RAR/Replay/Uncache 行为、load 数据正确性与 load 响应（本 DUT 无 load 响应端口）、父级 LoadQueue/LsqWrapper 组合验收、FreeList/CAM 叶子作为独立 DUT 的验收。上述责任移交不等于已验证，父级尚未验收。

**合法输入域（候选，待确认）**：query 与 store 输入的到来顺序、ROB/SQ/FTQ 年龄关系、revoke 时序、redirect 编码、wlineflag/mask/地址对齐、reset 序列与同拍多事件组合均须追到上游 producer 合同；当前只能从 RTL 和旧说明文档推断，确认前不把端口压力场景当作合法生产可达场景。当前 RTL 的 query/store 输入仅存在 Valid 或 Valid/ready 接口，没有额外 payload 保持或 ready 回传义务。

### 3.3 未分类来源与留项

以下来源不单独成立行为族，显式留项避免以“其他”兜底：

- 旧说明文档（LoadQueueRAW/design__load-queue-raw.md、design__README.md、verification__README.md、verification__plan.md）：自述为验证侧整理、基线编号不一致且未经设计 owner 批准，仅作候选参考；其描述的行为已按当前 RTL 归入 G-ALLOC/G-CONFLICT/G-ORDER/G-PIPELINE/G-OUTPUT/G-RESET，与当前 RTL 的差异（DelayNWithValid_160、checkpoint_id/pc/level 等）保留在 4.1 OBS-ROLLBACK-EXTRA 与 OBS-MDPTRAIN-ID，不计入已证明行为。
- LoadQueueRAW/filelist.f 与 results/input_inventory.json：构建依赖与输入盘点清单，不是行为来源，不产生独立行为族。
- LoadQueueRAW/LoadQueue.scala、LqPAddrModule_1.sv、LqMaskModule.sv、BitMapFreeList_1.sv、DelayN_10.sv 与 DelayNWithValid_*：被 LoadQueueRAW 引用的辅助模块，其语义已分别归入 G-CONFLICT（地址/mask）、G-ALLOC/RAW-CAPACITY（FreeList）与 G-PIPELINE（流水/延迟），不另立行为族。
- 导出端口未导出字段与复位/合法输入域合同：见 4.1 OBS-ROLLBACK-EXTRA、OBS-MDPTRAIN-ID、OBS-CLOCK-RESET 与第 6 节未决项，保留为未证明范围；behavior_groups 只声明本层可观察责任，不宣称这些缺口已验证。
- 现有 15 条 requirements（RAW-ALLOC、RAW-CAPACITY、RAW-ADDRESS、RAW-MASK、RAW-DATA、RAW-ORDER、RAW-PIPELINE、RAW-REDIRECT、RAW-REVOKE、RAW-DRAIN、RAW-ROLLBACK、RAW-TRAIN、RAW-PERF、RAW-IDLE、RAW-RESET）全部被 6 个 behavior_groups 引用，无未归类要求；每条要求均有对应 checkpoints 项。

## 4. 可观察性与主要风险

### 4.1 观察点精度清单（语义、源码读写者、实际端口三向核对）

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-ROLLBACK-LOAD-ID | rollback 的 load 身份：robIdx、ftqIdx、ftqOffset、isRVC | robIdx flag+8+isFormer；ftqPtr flag+6；ftqOffset 5；isRVC 1 | 全部导出（LoadQueueRAW.sv:129-152） | LoadQueue/Backend 恢复 load 所需 | 可观察，关闭 | 动态逐字段比较并结清义务 | 本层 | 可验证 rollback 身份 |
| OBS-ROLLBACK-STORE-ID | rollback 的 store 元信息：stFtqIdx、stFtqOffset、stIsRVC | ftqPtr flag+6；offset 5；isRVC 1 | 全部导出（LoadQueueRAW.sv:137-140,149-152） | 消费者定位触发 store | 可观察，关闭 | 动态逐字段比较 | 本层 | 可验证 store 元信息对齐 |
| OBS-ROLLBACK-EXTRA | 旧文档声称的 checkpoint_id（64-bit）、pc、level、satpFlush 等 | 内部 Redirect 有 level/satpFlush/checkpoint/tracertl，UopEntry 有 pc(VAddrBits)/debugInfo/tracertlInfo | 当前 top 导出端口不存在（LoadQueueRAW.sv:129-152 无这些字段） | 若上层消费者需要 checkpoint_id/pc/level，则端口装不下 | 保留未证明/缺口，不按端口现状缩小需求 | 取得与当前 RTL 匹配的消费者合同或版本说明；确认消费者是否仍需这些字段 | 上层 LoadQueue/Backend 承接 | 不能把导出窄字段当作完整需求，相关字段不得宣称已验证 |
| OBS-MDPTRAIN-ID | mdpTrain 的 load/store 身份字段 | 内部 Redirect 含 robIdx、ftqIdx flag、stFtqIdx flag、level 等 | 仅导出 ftqIdx_value[5:0]、ftqOffset、isRVC、stFtqIdx_value[5:0]、stFtqOffset、stIsRVC（LoadQueueRAW.sv:153-159） | MDP 消费者若需要 robIdx 或 FTQ flag 则不足 | 保留交接面限制，确认承接层 | 核对 MDP 消费者字段合同；确认是否只消费 value/offset | 上层 MDP/Backend 承接 | 不能把 mdpTrain 当作完整重定向身份；不比较未导出字段 |
| OBS-PC-DEBUG | UopEntry.pc/debugInfo/tracertlInfo | pc VAddrBits；debugInfo/tracertlInfo 结构 | 未导出到 top | 仅调试/跟踪；公开功能端口未要求 | 未导出/不参与公开判定 | 若消费者需要须确认；当前按非公开字段处理，不虚构绑定 | 上层/调试 | 不声称已验证 pc/debug；不影响公开身份比较 |
| OBS-REVOKE-EFFECT | revokeLastCycle/revokeLastLastCycle 撤销效果 | 内部 lastAllocIndex 6-bit 与 lastCanAccept 历史 | 输入可驱动，无撤销返回端口；效果经后续 rollback/容量间接观察 | LoadUnit/LoadQueueReplay 产生合法撤销 | 间接观察（有盲区：1 拍 revoke 早于 N+2 正 rollback） | 用满池精确容量证明 + 新记录正 rollback + 旧地址负探针 | 本层 | 不能仅凭参考对象变化或内部位图判定已检查 |
| OBS-STORE-NO-READY | storeIn 为 Valid-only | uop 身份 + paddr/mask/wlineflag/tlbMiss | 输入面完整可驱动，无 ready | 上游 StoreUnit 直接给 valid | 端口现状，非缺口；不虚构握手/背压义务 | 无需关闭 | 本层 | 合法 producer 只保证 valid 时序 |
| OBS-CLOCK-RESET | clock/reset 驱动与复位语义 | clock 1；reset 异步高有效 | 输入存在；无 reset 状态输出 | 系统/上层提供 reset 序列 | 保留 open（生效沿/保持/暖机/在途终态） | 取得系统复位合同并补定向场景 | 上层 | 复位场景不提前宣称通过 |
| OBS-PERF | perf_0/1 事件值 | 内部事件 0..3 与 0..1；导出 6-bit | io_perf_0/1_value 导出完整，高位应为 0 | 性能统计消费者 | 可观察，语义 inferred | 取得性能事件合同后确认；实测延迟与高位零 | 本层 | 仅按源码事件语义验证，不把事件当累计计数 |
| OBS-QUERY-READY | query 接受与容量 | req.ready 输出，内部 FreeList 窗口 | io_query_*_req_ready、io_lqFull | LoadUnit 决定是否重发/阻塞 | 可观察；预分配语义 inferred | 独立容量账本比较 ready/lqFull 与回收时机 | 本层 | 不能以当拍空闲数替代预分配容量语义 |

### 4.2 主要风险

- **观察点缺口**：实际 top 导出端口只有 io_query_*（req/ready/revoke）、io_redirect_、io_storeIn_*、io_rollback_*、io_mdpTrain_、io_stAddrReadySqPtr_、io_lqFull、io_perf_0/1_value 及 clock/reset。旧说明文档声称的比较字段（如 64-bit checkpoint_id、pc、robIdx 在 mdpTrain 上、level 等）在当前生成 RTL 导出端口中不存在，不能作为可验证义务；相关消费者需求若仍需这些字段，应保留未证明并请负责人确认匹配版本。
- **地址截断与保守 alias**：genPartialPAddr 只取 24-bit partial paddr，高地址位被丢弃可能产生保守 alias；wlineflag=true 的 line 语义（忽略 partial paddr 低 2 位）与低位忽略规则需由实际 RTL/独立合同交叉核对，不能断言不同 48-bit 地址永不冲突。
- **流水相位与取消窗口**：CAM 写 2 级延迟、选择流水 3 级寄存（推断 N+2 响应）、同拍新分配不可见、连续/双 store 端口、同拍 revoke/redirect 与旧快照边界均是高概率错对齐点；首轮必须用最小原生用例确认 input→rollback 的精确拍数。
- **容量与回收**：FreeList 预分配 ready、lqFull 与真实可用容量关系、revoke/redirect/stAddrReadySqPtr 多原因合并回收、槽位复用对在途选择的影响，均需真实容量与先正后负探针证明，不能用内部状态变化代替公开输出证据。
- **来源冲突风险**：input_inventory.json 登记 documents={} 且多份旧 Markdown 基线不一致；任何 confirmed 要求都缺独立文件依据，只能保持 inferred/open，这会阻塞“硬件功能全部通过”的独立 oracle 证明。
- **复位边界风险**：reset 期间/在途事务的取消终态与暖机要求未由权威输入确认；DelayN_10 与部分元信息寄存器无复位，需按输出流水深度确认暖机；不能把 reset 清空现象当作正确性证明，也不能用 reset 消除未完成回收或旧响应。

## 5. 覆盖目标与退出约定

- **功能与语义覆盖**：后续阶段依据独立合同/候选需求建立行为族、检查点和类别 × 结果域矩阵；所有 active 场景必须在真实原生 DUT 上执行、使用独立 expected 比较并结清在途义务。reached 只表示激励到达，checked 必须由公开输出比较与完成义务支撑；未执行、未确认和排除范围分别记录，不能写成 PASS。
- **原生覆盖**：本次 runtime_options.ut_line_coverage=true（ut_native_coverage_thresholds=default），需采集当前构建/当前全量的原生行覆盖（以及工具实际采集的 branch/toggle 计数），用 CoverageInfo 逐零点定位并按 guide_doc/ut_coverage.md 复核；不能靠删 bin、降低 goal、缩小交叉或扩大排除取得绿色结果。功能覆盖与行覆盖缺口要区分缺要求、缺用例、缺观察与有依据的不适用。
- **退出约定（本次规划）**：
  1. **要求硬件功能通过**：主目标是完成当前 configured full scope 的真实 RTL 功能验证与覆盖复核，使已声明 active 场景在独立 oracle 下全部通过、无真实 FAIL/INCOMPLETE/未确认必验缺口，并保留当前构建/运行/覆盖原件。这需要独立权威需求输入确认关键规则；当前缺该输入，相关项保持 open。
  2. **允许披露未完成范围的报告交付**：如果后续阶段确有关键规则无法由权威输入确认或存在真实设计 FAIL，允许形成如实披露已验证范围、未证明项、FAIL 根因与残余责任的报告交付；该交付不代表硬件通过，不授权放宽检查、删除断言或把未通过项写成 PASS。是否有权以“仅报告交付”作为最终验收替代，缺少用户/权威输入的明确授权，已列为 open 待确认项，不擅自视为批准。
- **完成判定分列**：文档完成、构建完成、仿真执行完成、功能比较通过、原生覆盖复核分别判定；不得用文档或覆盖命中数代替真实功能通过。

## 6. 待确认事项与未证明范围

| 未决项 | 缺什么/为什么 | 影响 | 下一步与关闭条件 |
|---|---|---|---|
| 独立需求与参数来源 | document_mode=derive、documents={}；附带旧文档基线互相矛盾且自述未经设计 owner 批准 | 所有要求只能 inferred/open，不能作为独立正确性证明 | 请用户/负责人提供与当前 RTL 匹配的独立规格/参数文档并重启盘点；取得后逐条补 confirmed 依据 |
| reset 与合法输入域 | 缺 reset 生效沿/保持拍数/暖机要求、revoke/redirect/年龄窗口的权威规则；候选旧文档 design__load-queue-raw.md#5 建议 reset 至少保持 6 拍并暖机，但未经设计 owner 批准，不能作为 confirmed | reset/取消/年龄边界场景的 expected 未定 | 取得上游合同后补场景；在此之前保留 open，不编造 expected |
| 导出端口观察缺口 | 旧文档比较字段（checkpoint_id/pc/level 等）在当前 top 端口不存在；mdpTrain 缺 robIdx/flag | 消费者需要的字段无法从本 DUT 证明 | 核对匹配版本或由上层消费者合同说明；缺口保持未证明，必要时报责任移交 |
| 报告交付授权 | 用户未明确说明是否接受“仅报告未完成范围”作为最终替代 | 影响最终验收声明口径 | 向用户确认；未确认前只按主目标推进并如实披露受限范围 |
| 顶层父块与相邻缺陷 | LoadQueue/RAR 等父级问题不在本 DUT 责任内（旧文档提到 RAR 开放问题） | 本 DUT 通过不代表父块通过 | 保持父级承接与残余记录，不扩大本 DUT 结论 |

## 7. 结构化设计合同

以下 behavior_groups、requirements、checkpoints 为阶段 2 功能理解的结构化记录。全部条目的 basis 为 inferred 或 open（document_mode=derive、documents={}，无启动时登记的独立输入文件，RTL 与旧 Markdown 不能构成 confirmed）；每条 inferred/open 都给出 next_action 与后续验证方式。

```yaml
kind: design
dut: LoadQueueRAW
behavior_groups:
  - id: G-ALLOC
    behavior: 未就绪老 store 存在时记录 load 查询，按 lane 压紧分配并正确表达容量
    source: LoadQueueRAW/LoadQueueRAW.scala
    responsibility: 本层 LoadQueueRAW 的入队判定、分配与 lqFull；上游 LoadUnit/Backend 提供合法 query 与 SQ 指针，不在本层证明
    requirements: [RAW-ALLOC, RAW-CAPACITY]
  - id: G-CONFLICT
    behavior: store 地址到达时按 partial 地址、16B mask 和 dataValid 筛选可违例的年轻 load
    source: LoadQueueRAW/LoadQueueRAW.scala
    responsibility: 本层地址/mask/CAM 比较；上游保证合法 paddr/mask/wlineflag/dataValid 与身份编码
    requirements: [RAW-ADDRESS, RAW-MASK, RAW-DATA]
  - id: G-ORDER
    behavior: 只在比 store 更年轻的已分配有效 load 中按 ROB 年龄选最老违例项
    source: LoadQueueRAW/LoadQueueRAW.scala
    responsibility: 本层年龄过滤与最老选择；ROB/SQ/FTQ 语义与合法活动窗口由上游保证
    requirements: [RAW-ORDER]
  - id: G-PIPELINE
    behavior: 写入/选择流水相位、redirect/revoke 取消过滤和槽位回收
    source: LoadQueueRAW/LoadQueueRAW.scala
    responsibility: 本层流水对齐、取消过滤与回收；上游提供合法 redirect/revoke/SqPtr 时序
    requirements: [RAW-PIPELINE, RAW-REDIRECT, RAW-REVOKE, RAW-DRAIN]
  - id: G-OUTPUT
    behavior: 输出每端口最老违例 rollback、mdpTrain 选择、性能事件与空闲禁止副作用
    source: LoadQueueRAW/LoadQueueRAW.sv
    responsibility: 本层公开输出；消费 rollback/mdpTrain 的 LoadQueue/Backend 不在本层验证
    requirements: [RAW-ROLLBACK, RAW-TRAIN, RAW-PERF, RAW-IDLE]
  - id: G-RESET
    behavior: 复位取消旧记录并回到空状态，复位后只响应新记录
    source: LoadQueueRAW/LoadQueueRAW.scala
    responsibility: 本层可观察复位行为；复位生效沿、保持拍数与暖机要求缺独立权威合同
    requirements: [RAW-RESET]
requirements:
  - id: RAW-ALLOC
    statement: 仅当 query.req.valid=1、query.sqIdx 位于 stAddrReadySqPtr 之后（stAddrReadySqPtr.isBefore(sqIdx)）且 query.robIdx 不被当前 redirect 取消时才需要新槽；三 lane 的 offset 按前方需要分配的 lane 数压紧，需要分配时 ready 等于对应偏移的 FreeList canAllocate、不需要分配时恒为 1；被接受的 lane 写入分配槽的 partial paddr、mask、元信息与 dataValid，同拍新分配不参与当前 store 的旧状态检查。
    precondition: 复位释放后；query 字段（robIdx/sqIdx/paddr/mask/dataValid/isRVC/ftqPtr/ftqOffset）来自合法上游 producer 编码；stAddrReadySqPtr 只向前推进；当前 redirect 为合法 flush 请求；上游合同未提供，合法域待确认。
    observation: io_query_0..2_req_ready 与 req.valid 组合的公开接受边沿、io_lqFull，以及被接受/未接受记录在后续合法 store 违例中的 rollback 身份（不读取内部 allocated/uop）。
    timing: 在上升沿采样 req.valid && req.ready；CAM paddr/mask 写入有 numWDelay=2 写延迟；接受后到可被 store 命中的相位需首轮实测确认。
    source: LoadQueueRAW/LoadQueueRAW.scala
    basis: inferred
    next_action: 取得上游 LoadUnit/Backend 的 query 合法域与 SQ/ROB 年龄合同后确认；首轮用最小原生用例核对 ready 压紧、稀疏 needEnqueue 与写入生效相位。
  - id: RAW-CAPACITY
    statement: 容量为 56 槽（LoadQueueRAWSize 推断）；io_lqFull = !canAllocate(0)，即 FreeList 当前窗口无可用槽时为 1；预分配语义下 ready 依赖已预告容量（offset 0/1/2 对应 canAllocate），回收存在流水延迟，记录清除不等于容量立即归还；同拍多 lane 分配不重复占用同槽且不超容量。
    precondition: 复位后；分配/回收来自合法 query、stAddrReadySqPtr、redirect 与 revoke 组合；不假设当拍 free 立即可用；不把端口压力当合法生产激励。
    observation: io_query_*_req_ready、io_lqFull，以及满池后归还指定数量时 ready/lqFull 的变化与后续新记录能否实际 rollback。
    timing: ready 与 lqFull 随 FreeList 窗口寄存状态变化；回收流水延迟待实测。
    source: LoadQueueRAW/BitMapFreeList_1.sv
    basis: inferred
    next_action: 取得独立参数与容量合同；首轮实测预分配等待、lqFull 阈值和回收延迟。
  - id: RAW-ADDRESS
    statement: 冲突比较使用 24-bit partial paddr = paddr[27:4]（paddrOffset 推断为 4，高于 bit27 的地址位被丢弃，可产生保守 alias）；wlineflag=false 要求 partial paddr[23:2] 与低 2 位均相等（同一 16B word）；wlineflag=true 只要求 partial paddr[23:2] 相等（同一 64B line）并忽略低 2 位；地址不匹配不得产生有效 rollback。
    precondition: storeIn(i).valid=1；load 已分配且通过年龄/dataValid/redirect/revoke 过滤；paddr 与 wlineflag 来自合法上游。
    observation: io_rollback_0/1_valid 及 bits 中的 load 身份字段（ftqIdx/offset/isRVC/robIdx）；不匹配时无有效 rollback（负探针需有效 store 且无 tlbMiss/在途 redirect 干扰）。
    timing: store 地址/mask/wlineflag 先经 RegEnable 寄存，再进入后续选择流水；精确响应相位见 RAW-PIPELINE。
    source: LoadQueueRAW/LqPAddrModule_1.sv
    basis: inferred
    next_action: 取得 DCacheVWordOffset 定义与地址合法域后确认；用 word/line 边界、bit4..27 逐位翻转、高位 alias 与 offset 低 2 位变化做正反例实测。
  - id: RAW-MASK
    statement: 违例要求 store mask 与 load mask 在至少一个字节位上相交（addrMaskMatch = paddrMatch & maskMatch，mask 为 16-bit 对应 16 字节）；零 mask 或不相交 mask 不得产生有效 rollback；wlineflag=true 时仍要求 mask 相交，不能仅凭同 line 判违例。
    precondition: storeIn(i).valid=1 且地址匹配；load mask 为写入时的 16-bit mask；load dataValid=1。
    observation: io_rollback_0/1_valid 与 load 身份字段；零/不相交 mask、同 line 但无重叠时为负探针，无有效 rollback。
    timing: 与地址比较同拍进入选择流水，响应相位同 RAW-PIPELINE。
    source: LoadQueueRAW/LqMaskModule.sv
    basis: inferred
    next_action: 取得 mask 编码与合法域合同；用 16 个单 bit、零 mask、部分/完全交叠和 wline 组合实测。
  - id: RAW-DATA
    statement: 只有 dataValid=1 的已分配 load 才可能触发违例；dataValid=0 的 load 即使地址/mask 匹配且年龄更年轻也不得产生有效 rollback；数据有效标志由 query 写入时捕获并在槽位复用后重新初始化。
    precondition: 该 load 经合法 query 分配并写入 dataValid 字段；storeIn 有效且通过 tlbMiss/redirect 过滤。
    observation: io_rollback_*_valid 及被选 load 身份；dataValid=false 时为负探针，存在另一 dataValid=true 候选时选择结果符合年龄规则。
    timing: dataValid 与槽位元信息同拍写入；检查在 store 采样时使用已写入值，同拍新分配不参与。
    source: LoadQueueRAW/LoadQueueRAW.scala
    basis: inferred
    next_action: 取得上游 dataValid 语义合同；用真/假、仅假候选、过滤后选次老有效项和槽位复用重新初始化实测。
  - id: RAW-ORDER
    statement: 只有 ROB slot 比 store 更年轻（uop.robIdx.isAfterSlot(storeIn.bits.uop.robIdx)）的已分配 load 才参与违例；每个 store 端口独立选择最老的违例 load（按 ROB 年龄，same-entry former 早于 latter），不按分配先后或物理槽号；较老或同 slot 的 load 不得产生该 store 的 rollback；两个 store 端口彼此独立，可同拍各自输出不同违例 load。
    precondition: 合法 ROB 年龄编码与活动窗口（ROB 160 项，flag + 8-bit value + isFormer）；load 已分配且通过 dataValid/redirect/revoke 过滤。
    observation: io_rollback_0/1_valid 及 bits.robIdx/ftqIdx/ftqOffset/isRVC；同拍两端口输出。
    timing: 候选在 store 采样后经最老选择流水（推断 TotalSelectCycles=3，见 RAW-PIPELINE）输出。
    source: LoadQueueRAW/LoadQueueRAW.scala
    basis: inferred
    next_action: 取得 ROB 年龄窗口与 same-slot 合同；用老/同/年轻、former/latter、ROB 回绕、乱序分配与跨组选择实测。
  - id: RAW-PIPELINE
    statement: store 地址/mask/wlineflag 在 storeIn(i).valid 时经 RegEnable 采样；CAM 写入 numWDelay=2；最老选择为分组年龄矩阵流水，当前配置推断 TotalSelectCycles=3（DelayN_10 有 3 级寄存），即输入在上升沿 N 接受后预期在 N+2 边沿后输出 rollback（含 N 共三个边沿）；同拍新分配不参与当前 store 的旧状态检查；store 采样同拍的 revoke 显式排除候选；连续与双 store 端口各自保持相位与元信息对齐；tlbMiss=1 或被抑制的 store 不得产生有效 rollback，其延迟元信息不得串到其他事务。
    precondition: 合法 store 输入、已分配 load 状态、合法 redirect/revoke；精确相位待首轮原生实测确认。
    observation: io_rollback_0/1_valid 与 bits 的 load/store 元信息、输入到输出的拍数；空响应与连续事务的相位。
    timing: 推断 N 输入、N+2 输出（3 级）；valid 由 DelayN(storeIn.valid && !tlbMiss, TotalSelectCycles) 门控；元信息经 DelayNWithValid 对齐。
    source: LoadQueueRAW/DelayN_10.sv
    basis: inferred
    next_action: 首轮最小原生用例实测 input→rollback 精确拍数、同拍新分配不可见、连续/双端口与 tlbMiss 抑制。
  - id: RAW-REDIRECT
    statement: 当前 redirect 按 robIdx.needFlush 取消被 flush 的 load：needFlush 判定含 redirect.bits.level（生成 RTL LoadQueueRAW.sv:1100-1107 等）、robIdx 先后与 former/latter 关系；入队时取消（不分配新槽）；候选采样时与选择流水各级（当前 redirect 与 RegNext(io.redirect)）均过滤；最终输出被 redirect 取消的 load 不得有效；幸存 load 的 rollback 仍须输出；flushAfter/flushSelf 与连续 redirect 行为需按实际规则确认。
    precondition: 合法 redirect ValidIO（valid + robIdx），可能在 query、store 采样、选择流水或输出窗口同拍/连续出现；合法 redirect 编码与 level 语义来自上游。
    observation: 被取消 load 无有效 rollback（负探针），幸存/新 load 仍正确输出；io_rollback_* 与 io_mdpTrain。
    timing: redirect 在候选采样、组选择、最终输出窗口均参与过滤；被过滤的具体阶段待实测。
    source: LoadQueueRAW/LoadQueueRAW.scala
    basis: inferred
    next_action: 取得 Redirect/needFlush 语义与合法 redirect 合同；分阶段施加 flushAfter/flushSelf redirect 与连续 redirect 实测。
  - id: RAW-REVOKE
    statement: 每个 query lane 提供 revokeLastCycle 与 revokeLastLastCycle 两拍撤销；仅当对应历史拍该 lane 真正被接受且目标槽仍 allocated 时撤销该槽并置 willRevoke 以从当前 store 候选排除；无历史接受或目标非本 lane 分配时不得误删其他记录；同拍新分配与撤销边界按实际旧状态规则处理。
    precondition: 合法 query.revoke 输入时序（对应上一拍/上上拍的真实分配历史）；不把任意 revoke 位组合当作合法生产激励。
    observation: 被撤销槽后续对地址匹配 store 的负探针、其他槽幸存、容量/ready 回收效果，以及当前 store 采样同拍的候选排除。
    timing: revokeLastCycle 对应上一拍分配、revokeLastLastCycle 对应上上拍分配；撤销生效沿与选择流水边界待实测。
    source: LoadQueueRAW/LoadQueueRAW.scala
    basis: inferred
    next_action: 取得 LoadQueueReplay/LoadUnit 的 revoke 产生合同；用两窗口、无历史、误目标、同拍新分配与晚撤销旧快照边界实测。
  - id: RAW-DRAIN
    statement: 已分配记录在 stAddrReadySqPtr 越过其 sqIdx（isNotBefore(uop.sqIdx)）、当前 redirect 取消（needFlush）或 revoke 命中时释放 allocated；同拍多原因合并为单次释放；记录清除后最终恰好回收其槽（不重复释放、不泄漏），回收经 FreeList 流水后才恢复容量；地址就绪指针按 SqPtr（first_flag + second_flag + 6-bit value）比较，需覆盖回绕边界。
    precondition: 合法 SqPtr 编码（SQ 64 物理 × 2 逻辑，first_flag/second_flag 区分 128 项环与逻辑第 6 位，活动窗口 <128）；合法 redirect/revoke。
    observation: io_lqFull 与 io_query_*_req_ready 的容量恢复时机、满池后指定数量归还的精确变化、回收后新记录可被复用槽实际 rollback；不读取内部位图/索引。
    timing: allocated 清除在时钟沿生效；FreeList 回收流水延迟需实测；记录清除不等于容量立即归还。
    source: LoadQueueRAW/LoadQueueRAW.scala
    basis: inferred
    next_action: 取得 SqPtr 多 flag 语义与回收合同；用部分/全部回收、SQ 63→64/127→128 与多圈、合并回收和全池复用实测。
  - id: RAW-ROLLBACK
    statement: io_rollback_0/1 为每个 store 端口的 Valid 输出；valid 有效时 bits 携带所选最老违例 load 的 ftqIdx(flag+6-bit value)、ftqOffset(5)、isRVC、robIdx(flag+8-bit value+isFormer) 与对应 store 的 stFtqIdx(flag+6-bit value)、stFtqOffset(5)、stIsRVC；字段逐项对应不得串端口或串流水拍；valid 无效时 payload 不比较。
    precondition: 合法 store 输入与其触发的违例 load；导出端口见 LoadQueueRAW.sv:129-152。
    observation: io_rollback_0/1_valid 与全部导出 bits 字段。
    timing: 与 RAW-PIPELINE 响应相位一致；连续/双端口事务逐拍对齐。
    source: LoadQueueRAW/LoadQueueRAW.sv
    basis: inferred
    next_action: 取得消费者（LoadQueue/Backend）字段合同；逐字段比较连续/双端口与空响应；旧文档的 checkpoint_id/pc/level 等字段在当前导出端口不存在（见 4.1 观察清单）。
  - id: RAW-TRAIN
    statement: io_mdpTrain 从两个 rollback 端口的有效结果中选最老者（Redirect.selectOldestRedirect），年龄相同时端口 0 优先；仅当至少一个 rollback 有效时 valid=1；导出 bits 只含 ftqIdx_value、ftqOffset、isRVC、stFtqIdx_value、stFtqOffset、stIsRVC（无 robIdx、无 ftq flag/st flag）；无有效 rollback 时 valid=0 且 payload 不比较。
    precondition: 两个 store 端口各自合法输入；端口内最老选择见 RAW-ORDER。
    observation: io_mdpTrain_valid 与全部导出 bits 字段。
    timing: 与 io_rollback 同拍组合选择（Mux1H oldestOH），无额外寄存。
    source: LoadQueueRAW/LoadQueueRAW.scala
    basis: inferred
    next_action: 取得 MDP 消费者字段/优先级合同；用两端口正反组合、不同年龄、同龄和全部无效实测，只比较实际导出字段。
  - id: RAW-PERF
    statement: io_perf_0_value 与 io_perf_1_value 为 6-bit 事件值（非累计）：perf0 为 PopCount(io.query.map(_.req.fire)) 的两级寄存（0..3，含不分配但 valid&&ready 的 fire）；perf1 为任意 rollback valid 的 OR 两级寄存（0/1，不是两端口计数和）；高位应为 0；复位后暖机前值待确认。
    precondition: 合法 query/store 输入与复位序列；性能事件定义来自源码，缺独立性能合同。
    observation: io_perf_0_value[5:0]、io_perf_1_value[5:0] 与已知 fire/rollback 历史的相位对应。
    timing: 源码显示两级寄存（io_perf_*_value_REG 与 REG_1），需实测与 fire/rollback 的精确延迟及 reset 暖机。
    source: LoadQueueRAW/LoadQueueRAW.scala
    basis: inferred
    next_action: 取得性能事件消费者/计数合同；实测 0..3 fire、0/1/2 个 rollback、两级延迟与高位零。
  - id: RAW-IDLE
    statement: 空闲（无已分配记录/无有效 store）或无效/被抑制输入下不得产生有效 rollback 或 mdpTrain；禁用 payload（valid=0 的 query/storeIn/redirect）不得改变已分配记录或容量；合法空拍推进不得误判；未初始化/已释放槽的 CAM 内容不得作为有效违例来源。
    precondition: 复位释放后；valid=0 输入 payload 可为任意（don't-care）；空闲态无在途义务。
    observation: io_rollback_*_valid=0、io_mdpTrain_valid=0、io_lqFull 与 ready 不因无效 payload 改变。
    timing: 空闲输出在所有拍保持无效；复位后暖机窗口内不把未初始化 X 当有效。
    source: LoadQueueRAW/LoadQueueRAW.scala
    basis: inferred
    next_action: 用空态、毒化无效 payload 和复位后暖机窗口实测；确认无效 payload 不比较。
  - id: RAW-RESET
    statement: reset 为高有效异步复位（LoadQueueRAW.sv:6177 always @(posedge clock or posedge reset)），清除 allocated、datavalid 与 FreeList 窗口等状态；复位应取消旧义务并回到空状态，复位后只响应复位释放后的新 query，旧记录不得产生 rollback；复位期间/复位后的 rollback 与 perf 有效边界、最小保持拍数与暖机要求缺独立权威合同。
    precondition: 复位可在空闲、占用或在途选择/输出时施加；reset 序列由系统/上层提供，合法拍数与同步关系未确认。
    observation: 复位后旧条目地址/身份的负探针、新条目实际 rollback、io_lqFull 与 ready 恢复；io_rollback_*/mdpTrain 在复位与暖机窗口的 valid 行为。
    timing: 复位异步生效；生效沿、保持拍数与释放后暖机拍数待合同确认（DelayN_10 与部分元信息寄存器无复位，依赖复位清零的 valid 门控，需至少覆盖输出流水深度的暖机）。
    source: LoadQueueRAW/LoadQueueRAW.scala
    basis: open
    next_action: 向系统/上游负责人确认 reset 生效沿、保持拍数、暖机要求与在途条目终态；确认前不以 reset 清空现象作为正确性证明，相关场景保持未证明。
checkpoints:
  - id: C-ALLOC
    requirement: RAW-ALLOC
    stimulus: 复位释放后按合法 lane 组合提交 query（needEnqueue 真/假、sqIdx 相对 stAddrReadySqPtr 早/等/晚、当前 redirect 取消），合法 producer 保持 req 至接受；随后用唯一合法 store 探测被接受/未接受记录，不把端口压力组合当合法激励。
    observation: 每个上升沿记录 io_query_0..2_req_valid/ready 与 req bits；有效响应相位按 RAW-PIPELINE 实测相位（推断 N+2）观察 io_rollback_0/1_valid 及导出 load 身份字段（ftqIdx flag/value、ftqOffset、isRVC、robIdx flag/value/isFormer），仅比较公开导出字段。
    comparison: 与独立账本（由输入历史判定 needEnqueue、offset 压紧与接受集合）逐拍比较 ready，并用独立 store 冲突预测比较正/负探针，同拍新分配不参与当前 store；完成义务为全部已接受与未接受 query 身份逐项对账且观察窗口内无额外 rollback。
  - id: C-CAPACITY
    requirement: RAW-CAPACITY
    stimulus: 逐步填满 56 槽（含多 lane 分配）、观察余 1/2/0、触发回收（指针/redirect/revoke）后再分配多轮，回收按合法原因组合。
    observation: io_lqFull、各 lane ready 压紧值、后续新记录实际 rollback 身份；有效相位按实测回收流水延迟，不读取内部位图/索引。
    comparison: 独立 56 槽可用账本核对 lqFull、ready 压紧和回收流水后的容量恢复；完成义务为满池/回收/再分配全周期槽位身份与容量账本结清、无泄漏或重复占用。
  - id: C-ADDRESS
    requirement: RAW-ADDRESS
    stimulus: 同 word/不同 word/同 line 不同 word、地址 bit4..27 逐位翻转、bit28..47 高位 alias、wlineflag 开关、offset 低 2 位变化。
    observation: 有效 store 响应相位后观察 io_rollback_0/1_valid 与导出 load 身份（ftqIdx/offset/isRVC/robIdx）；负探针需无 tlbMiss/在途 redirect 干扰。
    comparison: 按独立 partial paddr/wline 语义（word 16B / line 64B 且忽略低 2 位）逐对比较正例身份与负探针无响应；完成义务为全部正例 load 身份被比较且全部负探针确认无有效 rollback。
  - id: C-MASK
    requirement: RAW-MASK
    stimulus: 16 个单 bit、零 mask、部分/完全交叠、不交叠、wline=true 且 mask 不交叠。
    observation: 有效响应相位观察 io_rollback_0/1_valid 与导出 load 身份字段。
    comparison: 独立 mask 相交判定逐对比较，wline 下仍需 mask 相交；完成义务为正例身份全部比较且零/不相交 mask 负探针无有效 rollback。
  - id: C-ORDER
    requirement: RAW-ORDER
    stimulus: 多条 load 乱序分配，ROB 老/同/年轻、former/latter、同槽多候选、跨选择组、双 store 端口同拍。
    observation: 每端口 rollback 有效相位上的导出 load 身份与 ROB 年龄字段，双端口同拍分别采样。
    comparison: 独立 ROB 年龄序（slot 顺序含 former/latter）选出最老违例，核对选择结果与双端口独立；完成义务为每个候选组合均比较所选身份且较老/同槽 load 无有效 rollback。
  - id: C-DATA
    requirement: RAW-DATA
    stimulus: dataValid 真/假组合、仅假候选、假候选更年轻/更老、槽位复用后重新写入 dataValid。
    observation: 有效响应相位观察 io_rollback_0/1_valid 与导出 load 身份字段。
    comparison: 独立账本仅允许 dataValid=true 的候选参与，假候选必须负探针，存在真候选时选最老真候选；完成义务为真假候选身份逐项对账且槽位复用后新 dataValid 生效。
  - id: C-PIPELINE
    requirement: RAW-PIPELINE
    stimulus: 最小单 store 违例与无冲突、同拍新分配、连续 store、双 store、tlbMiss=1、紧邻写读。
    observation: 从输入上升沿到 io_rollback_0/1_valid 与导出 bits 的拍数及逐拍元信息；推断 N+2 相位须由首轮最小原生用例实测确认，确认前不宣称相位已验证。
    comparison: 与独立历史按实测确认相位和逐字段元信息比较，核对 tlbMiss 抑制与空响应；完成义务为连续/双端口每个事务恰好一次响应、无串拍/串端口且空响应无有效输出。
  - id: C-REDIRECT
    requirement: RAW-REDIRECT
    stimulus: 在 query、store 采样、选择各级与输出窗口施加 flushAfter/flushSelf redirect（含 redirect.bits.level=0/1）、连续 redirect、同 ROB 边界。
    observation: 被取消 load 的负探针与幸存 load 的正 rollback、io_mdpTrain_valid 与导出字段，按有效响应相位采样。
    comparison: 独立 needFlush 规则预测取消集合，核对被取消项不出现且幸存项仍出现；完成义务为取消集合与幸存集合逐身份对账，连续 redirect 不残留旧响应。
  - id: C-REVOKE
    requirement: RAW-REVOKE
    stimulus: 真实接受后 1 拍/2 拍撤销、同时窗口、无历史、非本 lane 目标、同拍新分配、晚撤销旧快照；不把非法 revoke 组合当合法激励。
    observation: 被撤销槽负探针、其他槽幸存、同拍 store 采样排除与容量变化，按有效响应相位与容量观测相位采样。
    comparison: 独立分配/撤销历史账本核对被撤销身份与过滤窗口；完成义务为撤销身份、幸存项与容量回收对账，旧快照不产生有效 rollback。
  - id: C-DRAIN
    requirement: RAW-DRAIN
    stimulus: 指针推进越过、redirect、revoke 单原因与同拍多原因回收，部分/全部回收，SQ 63→64/127→128 与多圈。
    observation: io_lqFull、ready 恢复时机、复用槽新记录实际 rollback 与旧地址负探针；回收延迟按实测确认。
    comparison: 独立槽位生命周期账本核对单次释放、无泄漏/重复释放与回收流水后的容量恢复；完成义务为生命周期账本结清且复用槽新旧身份正/负探针对账。
  - id: C-ROLLBACK
    requirement: RAW-ROLLBACK
    stimulus: 连续/双端口违例与空响应、不同 load/store 身份字段。
    observation: 有效相位逐拍采样 io_rollback_0/1_valid 与全部导出 bits（load ftqIdx/offset/isRVC/robIdx 与 store stFtqIdx/stFtqOffset/stIsRVC）；无效 payload 不比较。
    comparison: 与独立历史逐字段比较上述导出字段；完成义务为每个有效输出逐字段一致、连续/双端口事务全部结清且无效拍不产生有效响应。
  - id: C-TRAIN
    requirement: RAW-TRAIN
    stimulus: 两端口不同年龄、同龄、同一 load、单端口有效、全部无效。
    observation: 与 rollback 同拍采样 io_mdpTrain_valid 与全部导出 bits（ftqIdx_value、ftqOffset、isRVC、stFtqIdx_value、stFtqOffset、stIsRVC）；无 robIdx/FTQ flag 字段不比较。
    comparison: 独立最老规则（同年龄端口 0 优先）核对 valid 与导出字段，无有效时 valid=0 且 payload 不比较；完成义务为全部 rollback 组合的 mdpTrain 逐项对账。
  - id: C-PERF
    requirement: RAW-PERF
    stimulus: 0..3 fire（含不分配 fire）、0/1/2 个 rollback、复位暖机。
    observation: 逐拍采样 io_perf_0/1_value[5:0]，有效相位按实测两级寄存延迟确认；复位暖机边界保持 open。
    comparison: 与独立 fire/rollback 历史按实测延迟核对 0..3/0..1 值和高位零；完成义务为观测窗口内每拍事件值与历史一致，不把事件值当累计计数。
  - id: C-IDLE
    requirement: RAW-IDLE
    stimulus: 空态、禁用 payload 毒化、合法空拍、复位后暖机窗口。
    observation: 每拍采样 io_rollback_0/1_valid、io_mdpTrain_valid、io_lqFull 与 ready。
    comparison: 独立空闲/有效条件预测无有效输出且状态不变；完成义务为空态/毒化无效 payload/暖机窗口全程无有效输出且容量与 ready 不因无效 payload 改变。
  - id: C-RESET
    requirement: RAW-RESET
    stimulus: 空闲/占用/在途选择与输出窗口施加异步 reset 并保持若干拍，释放后发新 query。
    observation: 复位前后 rollback/mdpTrain valid、复位后旧地址负探针与新记录正 rollback、lqFull/ready；复位有效边界与暖机拍数保持 open。
    comparison: 待负责人确认生效沿/保持/暖机与在途终态后定义；当前仅保留观察计划，不宣称已验证。
```

## 8. 功能点独立判定核对（阶段 3.2）

- 15 条 requirements 均按可独立判定的承诺定义，以行为/前提/可观察结果/时序/来源/依据/next_action 字段表达，不以端口名或既有 TC 名替代功能定义：RAW-ALLOC（入队准入与 ready 压紧）、RAW-CAPACITY（容量与 lqFull/回收）、RAW-ADDRESS（partial paddr 与 wline 语义）、RAW-MASK（mask 相交）、RAW-DATA（dataValid 过滤）、RAW-ORDER（年轻于 store 的最老选择）、RAW-PIPELINE（写/选择流水相位与 tlbMiss 抑制）、RAW-REDIRECT（needFlush 取消）、RAW-REVOKE（两拍撤销）、RAW-DRAIN（释放/回收与 SqPtr 回绕）、RAW-ROLLBACK（每端口字段对齐）、RAW-TRAIN（两端口最老 mdpTrain）、RAW-PERF（事件值）、RAW-IDLE（空闲/无效 payload 无副作用）、RAW-RESET（复位终态，保持 open）。
- 每条要求均已有当前格式的 checkpoint 初稿（stimulus/observation/comparison），仅确定拟激励、拟观察与拟比较，不含实际采样或运行结论；basis 保持 inferred/open，未伪造 confirmed。

## 9. 检查点设计与观察精度（阶段 3.3）

- 15 个 checkpoint 均有唯一 ID（C-ALLOC、C-CAPACITY、C-ADDRESS、C-MASK、C-ORDER、C-DATA、C-PIPELINE、C-REDIRECT、C-REVOKE、C-DRAIN、C-ROLLBACK、C-TRAIN、C-PERF、C-IDLE、C-RESET）并一一关联对应 requirement；每项已写明合法刺激、观察字段与有效相位、独立比较规则和完成义务。
- 观察面仅限实际导出端口（LoadQueueRAW.sv:46-166）：io_query_*_req_valid/ready/bits、io_rollback_0/1_valid/bits、io_mdpTrain_valid/bits、io_lqFull、io_perf_0/1_value、io_stAddrReadySqPtr_*；不比较未导出字段。
- 保留未决项：OBS-ROLLBACK-EXTRA（checkpoint_id/pc/level 等内部字段未导出）、OBS-MDPTRAIN-ID（mdpTrain 无 robIdx 与 FTQ flag）、OBS-CLOCK-RESET（reset 生效沿/保持/暖机 open）、OBS-REVOKE-EFFECT（无撤销返回端口，仅经后续 rollback/容量间接观察，1 拍 revoke 存在观察盲区）、RAW-PIPELINE 的 N+2 相位与 RAW-PERF 的两级延迟为 inferred 待首轮实测确认。上述缺口在后续 verification 规格中安排场景或范围处置，本阶段不把设计方案冒充 checked，也不宣称仿真或硬件验证通过。

## 10. 规格一致性复核（阶段 3.4.2）

- 核对范围：对照当前候选来源（LoadQueueRAW/LoadQueueRAW.scala 全文、LoadQueueRAW/LoadQueueRAW.sv 端口 46-166、reset 6177、lqFull/perf 19034-19036 与 redirect level 参与 1100-1107、LqPAddrModule_1.sv 1408-1452、DelayN_10.sv 52-80、旧文档 design__load-queue-raw.md 全文）逐项复核 6 个 behavior_groups、15 条 requirements 与 15 个 checkpoints 的语义对应。输入盘点 documents={}，没有启动时登记的独立原始文档，按阶段约定不补造逐行映射，只核对分组/要求/检查点及候选依据。
- 实际修正：发现 3.1 端口表原称 io_redirect_bits_level “不参与本层判定”与生成 RTL 不符（LoadQueueRAW.sv:1100-1107 等实际参与 needFlush），已更正该表并同步 RAW-REDIRECT statement 与 C-REDIRECT stimulus 加入 level=0/1 情形；在待确认事项中补充候选旧文档 design__load-queue-raw.md#5 的 reset 至少 6 拍建议为未经批准的候选来源。其余要求与检查点均一一对应，未发现遗漏或错链。
- 待确认项：独立规格/参数合同缺失（全部要求保持 inferred/open）；reset 生效沿/保持/暖机与在途终态；导出端口缺口（checkpoint_id/pc/level、mdpTrain robIdx/FTQ flag）；RAW-PIPELINE 的 N+2 相位与 RAW-PERF 两级延迟需首轮实测确认；1 拍 revoke 存在观察盲区。本阶段未运行仿真，不宣称硬件功能通过。
