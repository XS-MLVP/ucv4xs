
# LoadPipe 验证规格

## 范围、依据与责任边界

本验证规格承接 `ut_project/docs/spec/design/LoadPipe.md`，覆盖工作区固定 RTL 快照
的生成顶层 `LoadPipe`。本次选择为 full configured scope，但功能范围仍受设计规格中
已声明的主数据通路和尚未确认项约束。输入盘点为 `document_mode: derive`、
`documents: {}`，没有额外登记为独立输入的规格文档；因此本文件中所有 expected/oracle
最多为 `inferred` 或 `open`，不将设计规格自身、生成 RTL 或本轮自写说明提升为
`confirmed`。

| 依据/来源 | 本阶段用途 | 不能承担的角色 |
|---|---|---|
| `ut_project/docs/spec/design/LoadPipe.md` | 提取 LP-REQ-001..010、LP-FP-001..008、行为边界与观察缺口 | 不是独立签核 oracle；其中要求仍为 inferred/open |
| `LoadPipe/design__functional-points-load-pipe.md` | 功能点文字与原始缺口 | 设计确认待完成，只能作为候选来源 |
| `LoadPipe/LoadPipe.sv`、`LoadPipe/DCacheEccDetect_160.sv` | 生成端口、位宽、复位和组合/时序语义核对 | “实现如此”不能反证需求或消除 expected 缺口 |
| `LoadPipe/LoadPipe.scala`、`LoadPipe/DCacheWrapper.scala` | 生产者/消费者身份和缺失字段线索 | 源码意图与生成顶层存在差异，不是本轮已证明事实 |
| `ut_project/results/input_inventory.json` | 输入身份与路径 | 仅证明输入盘点，不证明功能正确性 |

本层责任边界如下：本层验证 S0 请求接受与 tag/meta 读、S1 响应与 bank data 读、S2 响应/
miss/冲突/mtrack/speculative miss，以及明确要求的 kill/掩码/地址导出。以下项目不在本层
通过范围，只作为残余或上层承接：三条 LoadPipe 之间的 bank 仲裁和真实 BankedDataArray
阵列；MissQueue 的 MSHR 分配、refill 与写回；WPU 预测/回写与 replay；prefetch 源完整
flag/access/latency 更新；tag/data ECC 伪错误注入路径；LSU 队列的 replay/重发射和请求
身份管理；完整 MemBlock 组合。上述范围外不等于已证明无缺陷。

本阶段只细化验证规格，不运行 DUT，不填写尚未执行的 pass/fail 结果。

## 硬件事务约定与矩阵口径

下列场景中的 stimulus 和 completion 均以硬件事务和真实端口描述：LSU 请求生产者通过
`io_lsu_req_valid/ready` 与 `io_lsu_req_bits_*` 提交请求；tag/meta/extra_meta 阵列通过
`io_tag_resp_*`、`io_meta_resp_*`、`io_extra_meta_resp_*` 在对应 S1 拍返回响应；
banked data 阵列通过 `io_banked_data_resp_*_raw_data` 在对应 S2 拍返回数据；
MissQueue/WBQ 通过 `io_miss_req_ready`、`io_miss_resp_*`、`io_wbq_block_miss_req`
以及 spec grant 输入接口返回控制；LSU 通过 `io_lsu_s1_kill`/`io_lsu_s2_kill` 施加取消。
接收端检查点位于 S0 接受沿、S1 有效拍、S2 单拍窗口和适用的 S3 旁路拍。单元测试代驱的
上游只按下表声明的接口角色提供合法输入，不把上游整机功能当作本层观察或 expected。

| 传输类型 | 本阶段判定口径 |
|---|---|
| 握手/接受 | 仅在上升沿 `io_lsu_req_valid && io_lsu_req_ready` 记为 S0 接受；未接受时请求字段应保持稳定 |
| 单周期事件 | S1 请求、S2 响应/miss/spec 判定域、S2→S3 副作用均按请求身份和拍序号绑定，不假定跨拍保持 |
| 保持电平/取消 | kill 按对应 S1/S2 拍有效解释；未确认持续宽度时按单拍事件记录并要求合同确认 |
| 组合传播 | bank conflict 输出、S0 tag/meta idx、S2 响应字段等按同一拍输入稳定后的组合关系检查；不假定寄存延迟或无效拍默认值 |

### 类别 × 响应结果域矩阵

本矩阵逐行为族列出适用结果域和场景处置；`planned` 仅表示计划，不表示已执行通过，
`gap` 必须保留关闭条件，`na` 表示该结果域不适用于本层检查，`out-of-domain` 表示
由非法前提或范围外责任承接。完整逐场景状态以文末 `behavior_matrix` 为准。

| 行为族（要求） | 适用结果域、场景与状态 |
|---|---|
| 请求接收与两级流水窗口（LP-REQ-001） | 单请求正常完成：LP-SC-PIPE-SINGLE（planned）；ready 门控、背靠背/间隙与无丢失：LP-SC-PIPE-STREAM（planned）；S1 占用反压：gap（LP-FP-001 与生成 RTL 冲突，待合同确认）；S2 响应 valid/ready 与背压：gap（OBS-001，缺少导出端口与消费者合同） |
| 地址分解（LP-REQ-002） | S0 idx、S1 bank 地址、S2 miss 地址与派生字段：LP-SC-ADDR-MAP（planned）；hash/offset/对齐边界定向：LP-SC-ADDR-BOUNDARY（planned）；vaddrSet 来源差异：gap（生成 RTL 使用 s1_req_vaddr[11:6] 的候选差异待确认）；跨页不一致 duplicate paddr：out-of-domain（违反合法输入前提，不作正常反例） |
| 命中判断与响应数据（LP-REQ-003） | 单 way 命中、one-hot way_en、resp.miss=0、128-bit data 拼接：LP-SC-HIT-WAY（planned）；无匹配 way 与 coh_state=0：LP-SC-HIT-MISS（planned）；权限/coh 不满足结果域：gap（独立规则待 owner 确认）；tag ECC 合法编码与错误码字：gap（OBS-010）；多 way 同时匹配：out-of-domain（违反合法 cache 状态前提）；按 mask 截取 resp.data：na（本层输出约定为 128-bit 拼接，不按 mask 截取）；S2 独立 way_en：gap（OBS-005，仅可间接观察） |
| miss 请求与抑制/确认（LP-REQ-004） | 正常 S2 miss 字段与 handled/mshr_id：LP-SC-MISS-NORMAL（planned）；ready=0、mshr_full、wbq_block、miss_resp_handled 组合：LP-SC-MISS-BLOCK（planned）；ready=0 后 valid 不保持与 mq_nack：planned；缺失 replay/id/pc/lqIdx/pf_source/merged 字段：gap（OBS-002/OBS-004） |
| S1 kill（LP-REQ-005） | kill 后不产生 S2 响应/miss/mtrack/spec query 且相邻新请求正常：LP-SC-KILL-S1（planned）；kill 同拍 banked_data_read.valid 副作用：gap（OBS-007，是否允许待确认） |
| S2 kill 与 cancel（LP-REQ-010） | s2_kill 下 miss_req.valid/cancel 表示、handled/mq_nack 及 evict/S3 副作用：LP-SC-KILL-S2（deferred，矩阵为 gap；OBS-008，取消语义 open） |
| bank 冲突（LP-REQ-006） | 有效 S2 窗口内 00/01/10/11 同拍组合直通：LP-SC-CONFLICT（planned）；无 S2 有效请求时的输出限定：gap（OBS-012，消费者是否要求无效拍为 0 待确认） |
| 掩码、load128 与 prefetch 排除（LP-REQ-007） | 普通 mask 成对 OR + vaddr[5:4] 移位与 lqIdx 透传：LP-SC-MASK-NORMAL（planned）；load128 连续 8 bank 与低 4 位清零：LP-SC-MASK-LOAD128（planned）；instrtype=3 排除 bank 读 valid：LP-SC-MASK-PREFETCH（planned）；bank ready/valid 握手后果：gap（OBS-006）；未对齐 load128：out-of-domain（违反合法 16B 对齐前提）；完整 prefetch 旁路：out-of-domain（OBS-013，上层/后续任务承接） |
| speculative miss（LP-REQ-008） | spec_query 发出条件、mshr_full/kill 抑制、grant→isSpecMiss/id 条件：LP-SC-SPEC-QUERY（planned）；candidate 单 bit 语义、grow 编码：gap（OBS-011）；非 spec miss 时 grant_bits 默认值：gap（OBS-011） |
| 复位边界（LP-REQ-009） | 复位期间输出默认值、在途取消和释放后首笔事务：LP-SC-RESET（deferred，矩阵为 gap；OBS-009，复位合同 open） |

### 大空间定向与抽样理由

不穷举 50-bit vaddr、16-bit mask、4 way 与 8×16-bit bank 数据的全笛卡尔积；按行为等价类
和区分性边界选择样本，并在结果阶段报告实际覆盖：

- 地址空间按 8-bit set index 边界、`vaddr[11:6]` 的 64B 线内选择、`vaddr[47:12]`
  哈希输入变化、`vaddr[5:4]` 的 16B 偏移类和 load128 对齐边界定向；不声称覆盖全部 50-bit 地址。
- mask 空间按 16-bit 每对 2-bit 的 pair-OR 边界（全 0、单 pair、全 1、pair 内单 bit）与
  `vaddr[5:4]=0..3` 的 4 个移位类交叉选择，足以区分错误移位或遗漏 pair-OR 的模型。
- way 空间只取合法“至多一个 way 匹配”的 4 个单 way 与无匹配类；多 way 同时匹配不纳入正常
  反例。数据空间取 8 个 bank 的全 0、全 1、walking-one 与 per-bank 唯一 ID 形态，用于发现
  拼接顺序、位宽截断和 bank 混叠，不穷举 128-bit 数据。
- miss/阻塞控制为小规模布尔域，采用定向覆盖和成对控制覆盖 ready、mshr_full、wbq_block、
  miss_resp_handled 与 kill 的关键组合，不将它们合并成单一“无阻塞”样本。
- speculative 域为少量单 bit 控制，覆盖 specmiss/mshr_full/s1_kill/grant 的关键交叉及无
  query 对照；grow 编码与缺省 grant_bits 因缺少独立依据保留 gap。

## 独立 oracle、身份与粒度

所有 expected 均标为候选人判据；实现阶段不得读取 DUT 内部寄存器、响应输出或照抄 RTL
边界表达式来补齐答案。独立模型的输入只取已接受请求历史、测试生产者实际驱动的阵列/控制
接口和本规格中的候选公式。

| 要求 | 独立 oracle 候选与适用域 | 依据状态 | 代表性错误算法 → 区分样本 | 待确认关闭条件 |
|---|---|---|---|---|
| LP-REQ-001 | 独立接受沿队列 + S0→S1→S2 两拍对齐模型，按请求身份检查匹配与结清 | inferred | 把 valid 或 ready 单独当接受、允许无接受请求产生响应 → ready=0/1 切换与背靠背序列 | S1 占用反压、响应 valid/ready 与消费者窗口 |
| LP-REQ-002 | 独立地址分解/哈希模型：`get_dcache_idx(modeId=1)` 候选公式、bank addr/addr_dup 低位、64B 对齐 miss 地址 | inferred | bank 地址错用 vaddr 或未清 load128 低 4 位、miss addr 未 64B 对齐、vaddrSet 错用更新前字段 → 改变 offset/duplicate paddr/对齐类 | hash 细节、duplicate 页内一致前提、vaddrSet 来源 |
| LP-REQ-003 | 独立输入 tag/coh/extra-meta 匹配表 + 128-bit bank 数据顺序拼接模型 | inferred | 忽略 coh_state 或 tag ECC、将 match 任一当成合法命中、按 mask 截取 data → way0..3/无匹配/coh=0 成对样本 | 合法 tag ECC 编码、权限/coh 转移语义、至多一 way 前提 |
| LP-REQ-004 | 独立 miss 字段映射与确认模型：由请求历史、地址模型、ready/block/handled 输入决定 valid/handled/mshr_id/mq_nack | inferred | mshr_full 误压低普通 miss、wbq_block 误压低 valid、handled 忽略 block/cancel、mshr_id 错用旧 ID → 控制组合与 id 变化样本 | 缺失 replay/id/pc/lqIdx/pf_source/merged 字段及 ready 失败重放 |
| LP-REQ-005 | 独立 S1 kill 取消模型：kill 拍后 S2 响应/miss/mtrack/spec query 被抑制，新请求独立结清 | inferred | kill 后仍发错误 miss/mtrack/spec query 或误丢相邻新请求 → hit/miss/spec 三类 kill 与紧邻新请求 | 同拍 banked_data_read.valid 是否应抑制及完整取消边界 |
| LP-REQ-006 | 独立同拍组合直通模型（输出=同拍输入，限定 S2 窗口） | inferred | 把冲突输出当寄存一拍或强制在无效 S2 拍置 0 → 00/01/10/11 输入组合、同拍/下一拍观察 | 无请求拍输出要求、rr 冲突独立定义 |
| LP-REQ-007 | 独立位级 mask 模型（pair OR → 按 vaddr[5:4] 移位）、load128 连续 8 bank 模型、lqIdx 透传和 instrtype 谓词 | inferred | mask 未 pair-OR、移位量错、load128 仅覆盖 1 个或 7 个 bank、prefetch 仍发 bank 读 → offset 与 pair 边界成对样本 | bank ready/valid 握手、load128/预取合法输入合同 |
| LP-REQ-008 | 独立 candidate/grant/query 时序模型：query 条件、mshr_full/kill 抑制、grant 后 isSpecMiss/id 条件 | inferred | 无 query 仍置 isSpecMiss、忽略 grant、mshr_full 不抑制 query、id 硬编码 → query/grant 有无成对控制 | io_specmiss candidate 语义、grow 编码、grant 时序和非 spec grant_bits 默认值 |
| LP-REQ-009 | 无独立 oracle；设计规格仅记录生成 RTL 清三条 valid 链 | open | 不适用：不得由旧值/零值反推正确性 | 复位极性/同步异步/宽度、在途取消、默认输出和释放后首笔窗口 |
| LP-REQ-010 | 无独立 oracle；LP-FP-005 取消文字与生成 RTL 冲突 | open | 不适用：不得把 valid 保持或 cancel 置位任一侧当判据 | s2_kill 的 valid/cancel 表示、handled/mq_nack/evict/S3 副作用 |

### 身份、顺序与粒度映射

- **请求身份**：在接受沿由输入时间顺序、vaddr/dup 与请求字段建立；响应、miss_req、
  mtrack 和 spec query 都按该身份与拍序号对账，不能从返回的 way、mshr_id 或 grant_bits
  反推请求身份。无法导出的字段保持观察缺口。
- **架构结果与物理槽**：地址/set/tag/way 命中是架构或归档位置语义；bank 0..7 与 way 0..3
  是物理槽观察。way_en one-hot 和 8 bank data 拼接必须按物理槽观察，但不得以“某个 way
  被命中”替代对输入地址、合法前提和请求身份的独立建模。
- **单位和粒度**：mask 的 16 bit 按 2 bit 一对折叠为 8 个 2B bank，再按 `vaddr[5:4]`
  移位形成 32-bit bankMask；banked_data_resp 每 bank 16 bit，8 个 bank 按固定顺序拼接为
  128-bit；miss_req.addr 为 64B 对齐物理地址，页内 6-bit 低位来自合同指定 duplicate 输入。
  不能把字节 mask、bank mask、128-bit payload 混为同一粒度。
- **协议与架构分开**：S0 接受、S1/S2 单拍对齐、ready/valid 和 kill/cancel 属协议/时序义务；
  data/miss/miss_req 字段属架构结果。协议端口缺失（OBS-001/OBS-006）不能用“数据对上了”
  替代握手正确性，掩码/地址结果也不能替代取消和完成义务。
- **成对控制与错误算法**：每个候选错误算法都选择至少一个会改变观察值的合法样本；例如
  way 匹配样本切换 coh_state、mask 样本切换 pair 与 vaddr[5:4]、miss 样本切换 ready/
  wbq_block、spec 样本切换 grant/mshr_full。样本只在合法输入域内构造，不通过非法输入
  制造假反例。

## 未分类项、缺口与关闭条件

以下项在独立依据或可观察性补齐前保持 gap/deferred，不写成通过：

1. **OBS-001 响应握手与 S1 反压**：生成顶层没有 `io_lsu_resp_valid/ready`，且
   `io_lsu_req_ready` 仅等于 `io_tag_read_ready`，与 LP-FP-001 的 S1 占用反压文字冲突。
   关闭条件：设计/接口负责人确认响应采样窗口、是否存在应导出的 valid/ready/背压义务及
   S1 占用语义。
2. **OBS-002/003/004/005 缺失响应/请求字段与 way 观察**：源码的 replay/id/real_way_en、
   pc/lqIdx/pf_source/merged 等未导出，S2 无独立 way_en。关闭条件：消费者合同确认这些
   字段是否需要导出或由上层承接；在关闭前只保留间接观察，不能计为已验证。
3. **OBS-006 banked_data_read ready/valid 握手**：生成 RTL 的 valid 不由 ready/kill 门控，
   失败后果无导出 replay。关闭条件：阵列 ready 合同和上层重放路径确认；在此之前
   `valid=1` 不能当成握手成功。
4. **OBS-007 S1 kill 同拍 bank 读副作用**：生成 RTL 在 `s1_kill=1` 拍仍可能发出
   `io_banked_data_read_valid`。关闭条件：owner 确认该同拍读是否允许；确认前只记录、不判错。
5. **OBS-008 S2 kill/cancel 语义**：LP-REQ-010 与生成 RTL 的 valid/cancel/副作用清单
   未定，LP-SC-KILL-S2 保持 deferred。关闭条件：设计/接口负责人给出取消表示和完整副作用。
6. **OBS-009 复位合同**：仅清 valid 链，缺少默认值、在途取消和释放后首笔窗口合同，
   LP-SC-RESET 保持 deferred。关闭条件：设计/接口负责人给出复位合同。
7. **OBS-010 tag ECC 合法编码**：43-bit tag_resp 的合法码字和错误码字边界未给出；
   LP-SC-HIT-MISS 的 ECC 结果域保持 gap。关闭条件：阵列/设计负责人提供编码规则或明确
   合法激励范围。
8. **OBS-011 speculative candidate/grow/grant 边界**：`io_specmiss` 单 bit 语义、grow
   编码、grant 时序和非 spec `grant_bits` 默认值未确认；LP-SC-SPEC-QUERY 的对应结果域
   保持 gap。关闭条件：MissTrack/MissQueue 生产者确认。
9. **OBS-012 conflict 无请求拍限定**：冲突输出未整体受 s2_valid 门控；无有效请求时输出
   是否要求为 0 未确认。关闭条件：消费者确认采样窗口；当前只在 S2 有效窗口判定直通。
10. **OBS-013 旁路范围**：prefetch 完整 flag/access/latency、counter/perf、evict、ECC
    伪错误等未纳入主通路；由设计 owner/后续任务承接，不计入本轮功能覆盖分母。

本阶段所有 active 场景尚待后续环境/模型/用例阶段实现并真实运行；planned 只是计划，
deferred/gap 不属于通过范围。退出目标是让 active 场景在真实 native DUT 上逐身份比较、
完成义务和独立 oracle 均可追溯，并在最终结果中如实保留上述缺口与范围外责任。

```yaml
kind: verification
dut: LoadPipe
behavior_matrix:
- scenario: LP-SC-PIPE-SINGLE
  outcome: 单请求接受与 S0→S1→S2 对齐完成
  status: planned
- scenario: LP-SC-PIPE-SINGLE
  outcome: S2 响应 valid/ready 握手与背压
  status: gap
  reason: 生成顶层没有 io_lsu_resp_valid/ready，只有内部 s2_valid；无法直接观察握手/背压，需 owner 确认响应消费合同（OBS-001）
- scenario: LP-SC-PIPE-STREAM
  outcome: tag_read_ready 门控的接受边界与背靠背/间隙流水
  status: planned
- scenario: LP-SC-PIPE-STREAM
  outcome: S1 占用反压
  status: gap
  reason: LP-FP-001 文字声称 S1 占用反压与生成 RTL 的 io_lsu_req_ready=io_tag_read_ready 冲突，无独立合同；需设计/接口负责人确认（LP-REQ-001/OBS-001）
- scenario: LP-SC-ADDR-MAP
  outcome: S0 idx、S1 bank 地址与 S2 miss 地址/派生字段一致
  status: planned
- scenario: LP-SC-ADDR-MAP
  outcome: vaddrSet 使用更新前后低 6 位的来源差异
  status: gap
  reason: 生成 RTL 使用 s1_req_vaddr[11:6] 而非更新后 s1_vaddr 低 6 位的候选差异，需合同确认（LP-REQ-002）
- scenario: LP-SC-ADDR-BOUNDARY
  outcome: set/tag/offset 与 load128 对齐边界定向样本
  status: planned
- scenario: LP-SC-ADDR-BOUNDARY
  outcome: 跨页不一致 duplicate paddr 与未对齐非法地址
  status: out-of-domain
  reason: 违反上游 duplicate 页内一致/对齐合法前提，不作为正常功能反例；由上游合法输入合同承接
- scenario: LP-SC-HIT-WAY
  outcome: 4 个单 way 命中、one-hot way_en、resp.miss=0 与 128-bit bank 拼接
  status: planned
- scenario: LP-SC-HIT-WAY
  outcome: resp.data 按 mask 截取或字节 lane 重排
  status: na
  reason: LP-REQ-003 明确本层输出为 bank0..bank7 的 128-bit 拼接且不按 mask 截取；mask 粒度在 S1 bankMask 域检查
- scenario: LP-SC-HIT-WAY
  outcome: tag 匹配但权限/coh 转移不满足时的 resp.miss 与 miss_req 关系
  status: gap
  reason: LP-REQ-003 仅记录 tag 匹配但权限/coh 不满足时候选行为，独立 expected 需 owner 确认
- scenario: LP-SC-HIT-WAY
  outcome: S2 独立 resp.way_en 直接观察
  status: gap
  reason: 生成顶层 S2 无独立 way_en，只能通过 S1 way_en、mtrack_s2_bits_way 或 miss_req.occupy_way 间接关联（OBS-005）
- scenario: LP-SC-HIT-MISS
  outcome: 无匹配 way 时 way_en=0、resp.miss=1 且 data 仍为 bank 拼接
  status: planned
- scenario: LP-SC-HIT-MISS
  outcome: tag ECC 合法 43-bit 编码与错误码字
  status: gap
  reason: 缺少 tag_resp ECC 合法编码合同；需阵列/设计负责人提供合法码字与错误码字边界（OBS-010）
- scenario: LP-SC-HIT-MISS
  outcome: 多 way 同时匹配
  status: out-of-domain
  reason: 违反合法 cache 状态至多一个 way 匹配前提，属于非法输入而非正常反例；若需容错行为须独立合同
- scenario: LP-SC-MISS-NORMAL
  outcome: S2 miss_req 全导出字段与 handled/mshr_id/mq_nack 正常确认
  status: planned
- scenario: LP-SC-MISS-NORMAL
  outcome: 缺失 pc/lqIdx/pf_source/miss_resp.merged 字段检查
  status: gap
  reason: 生成顶层未导出这些源码字段，无法动态检查；需消费者合同/owner 确认（OBS-004）
- scenario: LP-SC-MISS-BLOCK
  outcome: ready=0/1、mshr_full、wbq_block、handled 组合的阻塞与 nack 行为
  status: planned
- scenario: LP-SC-MISS-BLOCK
  outcome: ready=0 后 miss_req.valid 保持及 replay/id 字段
  status: gap
  reason: 生成 RTL 为单拍 valid 且无导出 resp.replay/id；缺独立冲突重放合同（OBS-002/OBS-004）
- scenario: LP-SC-KILL-S1
  outcome: s1_kill 抑制下一拍 S2 响应/miss/mtrack/spec query 且相邻新请求正常
  status: planned
- scenario: LP-SC-KILL-S1
  outcome: s1_kill 同拍 io_banked_data_read_valid 副作用
  status: gap
  reason: 生成 RTL bank read valid 未受 s1_kill 门控，功能点未明确是否允许该同拍读；需 owner 确认（OBS-007）
- scenario: LP-SC-KILL-S2
  outcome: s2_kill 下 miss_req.valid/cancel、handled 与 evict/S3 副作用终态
  status: gap
  reason: LP-REQ-010/OBS-008 取消语义 open：valid 与 cancel 表示、handled/mq_nack/mtrack/evict/S3 写副作用无独立合同，场景 deferred
- scenario: LP-SC-CONFLICT
  outcome: S2 有效窗口内两个冲突输入的 00/01/10/11 同拍直通
  status: planned
- scenario: LP-SC-CONFLICT
  outcome: 无 S2 有效请求时冲突输出限定
  status: gap
  reason: 冲突输出未整体 s2_valid 门控，消费者是否要求无请求拍为 0 待确认；当前只记录直通值（OBS-012）
- scenario: LP-SC-MASK-NORMAL
  outcome: 普通 16-bit mask 成对 OR 后按 vaddr[5:4] 移位与 lqIdx 透传
  status: planned
- scenario: LP-SC-MASK-NORMAL
  outcome: banked_data_read ready=0/1 的握手成功/重放语义
  status: gap
  reason: 生成 valid 不由 ready/kill 门控且无导出 replay；需阵列 ready 合同（OBS-006）
- scenario: LP-SC-MASK-LOAD128
  outcome: load128Req=1 连续 8 个 2B bank mask 与低 4 位清零
  status: planned
- scenario: LP-SC-MASK-LOAD128
  outcome: 未对齐 load128 或非法 mask 组合
  status: out-of-domain
  reason: 违反合法 load128 16B 对齐与上游 mask 合法前提，不作为正常反例；待上游合同后再定义负向检查
- scenario: LP-SC-MASK-PREFETCH
  outcome: instrtype=3 时 banked_data_read.valid 排除，非 3 对照正常
  status: planned
- scenario: LP-SC-MASK-PREFETCH
  outcome: 完整 prefetch flag/access/latency 更新与计数旁路
  status: out-of-domain
  reason: prefetch 完整旁路不在本轮必验范围，由上层/后续任务承接（OBS-013）；本场景只检查 bank read 排除
- scenario: LP-SC-SPEC-QUERY
  outcome: spec_query 发出条件、mshr_full/kill 抑制与 S2 grant→isSpecMiss/id 条件
  status: planned
- scenario: LP-SC-SPEC-QUERY
  outcome: io_specmiss 上游 candidate 语义与 grow 独立编码
  status: gap
  reason: io_specmiss 仅为单 bit，candidate 语义和 grow 编码无独立来源（OBS-011）
- scenario: LP-SC-SPEC-QUERY
  outcome: 非 spec miss 时 grant_bits 默认值/id 关系
  status: gap
  reason: 需要 MissTrack/MissQueue 生产者确认 grant 时序与非 spec grant_bits 默认值（OBS-011）
- scenario: LP-SC-RESET
  outcome: 复位期间默认值、在途取消与释放后首笔事务
  status: gap
  reason: LP-REQ-009/OBS-009 复位合同 open，生成 RTL 只清 valid 链，无法定义 expected；场景 deferred
scenarios:
- id: LP-SC-PIPE-SINGLE
  requirement: LP-REQ-001
  stimulus: 复位按当前合同释放后，LSU 请求生产者在 io_lsu_req_valid=1 且 io_tag_read_ready=1 的拍提交一笔合法非 kill 请求（io_lsu_req_bits_cmd/vaddr/vaddr_dup/mask/instrtype/lqIdx_flag/lqIdx_value
    稳定到接受沿）；tag/meta 阵列在下一拍、banked data 阵列在再下一拍按同一请求身份返回稳定响应；io_lsu_s1_kill=0、io_lsu_s2_kill=0。
  expected: 接受沿后第 1 个上升沿为 S1：io_meta_read_valid 与 io_tag_read_valid 为 1 且 idx 等于独立地址模型；再下一拍为 S2 单拍窗口：io_lsu_resp_bits_miss/data、io_miss_req_valid/字段与独立请求历史一致，不产生额外响应；每个已接受请求在有限窗口内恰好结清一次。
  oracle: 独立接受沿队列与 S0→S1→S2 两拍对齐模型，按输入时间顺序、接受沿和请求字段建立身份；来源 LP-REQ-001(inferred)/LP-FP-001，不读取 DUT 内部 s1/s2 寄存器。
  completion: 观察并比较 1 笔请求的 S0 接受沿、S1 拍和 S2 窗口；结束时接受数=结清数、额外响应数=0；OBS-001 的响应 valid/ready 观察边界单列 gap，不把按拍推断当握手证明。
  status: active
- id: LP-SC-PIPE-STREAM
  requirement: LP-REQ-001
  stimulus: LSU 请求生产者以 io_lsu_req_valid 连续或间隙驱动多笔可区分请求，覆盖 io_tag_read_ready 交替 0/1、背靠背、1/2 拍间隙以及未接受时字段保持稳定的历史；每笔请求的阵列响应按自身对齐拍返回；不额外假定
    S1 占用反压。
  expected: 只有在 io_lsu_req_valid && io_lsu_req_ready 的上升沿产生 S0 接受；每笔接受请求在固定 S0→S1→S2 窗口出现一次，无丢失、重复或字段混叠；io_tag_read_ready=0
    的拍不产生新接受或新读请求；独立模型能按身份逐笔对账。
  oracle: 独立输入历史 FIFO 与两拍对齐时间模型，不含 DUT 内部状态；来源 LP-REQ-001(inferred)；LP-FP-001 的 S1 占用反压与生成 RTL 的差异保持 open。
  completion: 覆盖 ready 0/1 接受边界与背靠背/间隙序列，所有接受请求在有限窗口内逐身份比较并结清、额外响应=0；S1 占用反压与响应背压结果域单独保持 gap。
  status: active
- id: LP-SC-ADDR-MAP
  requirement: LP-REQ-002
  stimulus: LSU 请求生产者提交不同 vaddr/vaddr_dup、set/tag/offset 与 load128Req=0/1 的合法请求；S1 同时驱动满足页内一致前提的 io_lsu_s1_paddr_dup_dcache
    与 io_lsu_s1_paddr_dup_lsu；S2 banked data 返回可识别模式，miss 场景下 MissQueue 返回确认输入。
  expected: S0 io_meta_read_bits_idx/io_tag_read_bits_idx 等于独立 get_dcache_idx(modeId=1) 候选公式；S1 io_banked_data_read_addr/addr_dup
    的高位和低 6 位符合 LP-REQ-002，load128Req=1 时地址低 4 位清零；S2 miss_req.addr 为 64B 对齐且 vaddr/vaddrAlias/vaddrSet 与独立地址模型一致。
  oracle: 独立地址分解与哈希模型，按 LP-FP-002(modeId=1) 文字候选公式和输入 duplicate paddr 记录计算；地址 hash、vaddrSet 来源与 duplicate 页内一致规则当前均为 inferred，不读取
    DUT 内部地址寄存器。
  completion: 对每个采样请求逐字段比较 S0 idx、S1 addr/addr_dup、S2 miss_req 地址与派生字段；vaddrSet 来源差异及未确认 hash 细节保持 gap 并写关闭条件。
  status: active
- id: LP-SC-ADDR-BOUNDARY
  requirement: LP-REQ-002
  stimulus: 选择覆盖 8-bit set index 边界（0/255 及相邻）、vaddr[11:6] 变化、vaddr[47:12] 哈希输入比特变化、vaddr[5:4]=0..3 偏移类及 duplicate paddr 低
    6 位组合的合法地址样本；所有样本满足页内一致前提，不构造跨页不一致输入。
  expected: 独立模型按候选公式计算 idx/addr/addr_dup/vaddr/vaddrAlias/vaddrSet；相邻边界与不同架构地址产生可区分预期，64B 对齐和 duplicate 页内一致前提被检查；不以未确认 hash
    细节强行判对错。
  oracle: 独立地址算法与边界选择表；来源 LP-FP-002 文字(inferred) 和合法输入域模板；只覆盖所选等价类与边界，不声称穷举 50-bit 地址空间。
  completion: 对所选边界集逐项比较 idx、bank 地址和 miss 派生字段并记录未覆盖地址空间；跨页不一致/未对齐非法输入登记 out-of-domain，hash 细节缺口保持 gap。
  status: active
- id: LP-SC-HIT-WAY
  requirement: LP-REQ-003
  stimulus: 合法 LSU 请求进入 S1；tag/meta/extra_meta 阵列分别让 way0/1/2/3 单 way 匹配（合法 tag_resp[35:0] 等于 duplicate paddr tag、coh_state
    非零），其余 way 不匹配；banked_data_resp 8×16-bit 返回全 0、全 1、walking-one 与 per-bank 唯一 ID 等可区分模式；S2 拍数据对应同一请求。
  expected: S1 io_banked_data_read_bits_way_en 为匹配 way 的 one-hot 且无其他位置位；S2 io_lsu_resp_bits_miss=0、io_lsu_resp_bits_data
    等于 bank0..bank7 的 128-bit 固定顺序拼接；适用时 io_mtrack_s2_bits_way/io_miss_req_bits_occupy_way 与 way 一致；命中请求只结清一次。
  oracle: 独立输入历史、输入 tag/coh/extra-meta 匹配表和 128-bit bank 拼接模型；来源 LP-REQ-003(inferred)，不读取 DUT way_en 作为匹配答案；合法 43-bit tag/ECC
    码字仍需确认。
  completion: 4 个单 way 命中及选定 bank 数据形态全部比较 way_en one-hot、resp.miss、128-bit data 与结清义务；S2 无独立 way_en、按 mask 截取 data 不适用以及
    ECC/权限缺口按矩阵单列。
  status: active
- id: LP-SC-HIT-MISS
  requirement: LP-REQ-003
  stimulus: 合法 LSU 请求进入 S1；4 路 tag_resp[35:0] 均不等于 paddr tag，或匹配 way 的 coh_state=0；S2 返回可识别 banked_data_resp。另设 tag 匹配但权限/coh
    转移不满足的定向组合；所有样本保持至多一个 way 匹配的合法前提。
  expected: 无有效匹配 way 时 S1 way_en=0、S2 resp.miss=1，resp.data 仍按 S2 拍 8 bank 原始数据拼接且不按 mask 截取；tag 匹配但权限/coh 不满足的结果按独立规则单独核对，不能由端口现状推断；tag
    ECC 错误样本在合法编码合同确认前不作为正常反例。
  oracle: 独立 tag/coh/权限匹配模型与 bank 拼接模型；来源 LP-REQ-003(inferred)；合法 tag ECC 编码、权限/coh 语义和多 way 前提尚未独立确认。
  completion: 无匹配与 coh_state=0 样本逐项比较 way_en/miss/data 并结清；权限不足、ECC 错误和多 way 同时匹配分别保持 gap/out-of-domain，不伪造 expected。
  status: active
- id: LP-SC-MISS-NORMAL
  requirement: LP-REQ-004
  stimulus: S2 存在需发 miss 的合法请求；MissQueue/WBQ 生产者在 S2 同拍驱动 io_miss_req_ready=1、io_miss_resp_id 为可区分值、io_miss_resp_handled=1、io_wbq_block_miss_req=0、io_lsu_s2_kill=0；下游在
    miss_req 窗口接收并按字段记录。
  expected: io_miss_req_valid=1 且 source/cmd/addr/vaddr/vaddrAlias/vaddrSet/req_coh_state/id/isBtoT/occupy_way/cancel/isSpecMiss
    与独立请求历史/地址模型一致；resp.handled=1 且 resp.mshr_id 等于同拍 io_miss_resp_id；io_lsu_s2_mq_nack 与独立确认模型一致；miss_req 单拍不保持。
  oracle: 独立 miss 字段映射与确认模型，由已接受请求历史、地址模型、grant/resp id 和 WBQ 输入决定；来源 LP-REQ-004(inferred)，不读取 DUT 内部 s2 寄存器；非 spec miss 的
    grant_bits 默认值保持待确认。
  completion: 完整比较每笔 S2 miss 请求的导出字段、handled/mshr_id/mq_nack 并确认请求结清；缺失 pc/lqIdx/pf_source/miss_resp.merged 字段按 OBS-004 保持
    gap。
  status: active
- id: LP-SC-MISS-BLOCK
  requirement: LP-REQ-004
  stimulus: 在 S2 miss 请求窗口驱动或成对遍历 io_miss_req_ready=0/1、io_mshr_full=0/1、io_wbq_block_miss_req=0/1、io_miss_resp_handled=0/1、io_miss_resp_id
    变化且 io_lsu_s2_kill=0 的合法组合；在 ready=0 后下一拍检查 miss_req.valid；同时保留正常 miss 与无 miss 请求拍作为对照。
  expected: mshr_full 只抑制 S1 spec_query、不压低普通 miss_req.valid；wbq_block_miss_req 不压低 miss_req.valid 但使 resp.handled=0 并进入 mq_nack
    条件；ready=0 使 handled=0、反映为 nack 指示且 valid 不跨拍保持；resp.mshr_id 直接取同拍 io_miss_resp_id；逐控制组合按独立确认模型核对。
  oracle: 独立字段/布尔确认模型与输入历史表；来源 LP-REQ-004(inferred)；不把 DUT 的 mq_nack/handled 输出反推模型；缺失 replay/id 字段及 ready 失败重放合同未确认。
  completion: 覆盖所列控制组合中每个合法 S2 请求的 valid/字段/handled/mshr_id/mq_nack 并检查单拍性与无额外 miss；缺失重放/id/pc 字段保持 gap，不宣称已证明。
  status: active
- id: LP-SC-KILL-S1
  requirement: LP-REQ-005
  stimulus: 请求在 S1 有效拍时，LSU 控制生产者在对应拍使 io_lsu_s1_kill=1，覆盖命中、未命中与 specmiss 候选中至少三类形态；在相邻拍继续提交可区分的新请求。kill 拍同时保持合法阵列响应，并记录
    io_banked_data_read_valid/way_en/addr/bankMask。
  expected: kill 请求下一拍不产生有效 S2 响应窗口，io_lsu_resp 相关响应不出现、io_miss_req_valid=0、io_mtrack_s2_valid=0、io_spec_query_req_valid=0；紧随的新请求按自身对齐窗口正常结清且无丢失或重复；同拍
    io_banked_data_read_valid 仍按生成 RTL 记录但不作为通过判据。
  oracle: 独立 S1 kill 取消模型，按 S1 请求身份与 kill 输入决定后续应抑制的输出；来源 LP-REQ-005(inferred)；同拍 bank 读副作用和完整取消边界无独立合同。
  completion: 对三类 kill 样本检查 kill 后 S2 窗口无响应/miss/mtrack/spec query、相邻新请求正常；同拍 banked_data_read.valid 副作用按 OBS-007 保持 gap，不写成通过。
  status: active
- id: LP-SC-KILL-S2
  requirement: LP-REQ-010
  stimulus: 待设计/接口负责人确认并在规格中落定 s2_kill 取消合同后，在 S2 有 miss 请求的拍由 LSU 驱动 io_lsu_s2_kill=1，覆盖无 tag error/btot fail 以及同时存在 error/fail
    的组合，并观察后续 S3 写与 evict 旁路。
  expected: 当前待确认：io_miss_req_valid 与 bits_cancel 哪个表达取消、resp.handled/data/miss、io_lsu_s2_mq_nack、io_mtrack_s2_valid、io_tag_evict_valid/io_data_evict_valid
    与 S3 flag 写的终态均无独立判据。
  oracle: 尚无独立依据；LP-REQ-010 为 open，LP-FP-005 取消文字与生成 RTL 的 valid/cancel 冲突（OBS-008）。
  completion: 取得独立合同并明确取消表示及完整副作用清单后，补充逐字段比较和有界完成义务；当前 deferred，不进入执行通过范围。
  status: deferred
  reason: LP-REQ-010/OBS-008 取消语义 open：s2_kill 下 miss_req.valid 与 bits_cancel 关系、handled/mq_nack/mtrack/evict/S3 写副作用无独立合同；需设计/接口负责人确认，当前不运行也不声称验证。
- id: LP-SC-CONFLICT
  requirement: LP-REQ-006
  stimulus: 在合法 S2 请求拍，由冲突/仲裁生产者驱动 io_bank_conflict_slow 与 io_rr_bank_conflict_slow 的 00/01/10/11 组合并在同一拍采样输出；另在无有效 S2 请求拍改变两个输入以观察组合直通现象，同时记录请求身份与拍对齐。
  expected: S2 有效窗口内 io_lsu_s2_bank_conflict 与 io_lsu_s2_rr_bank_conflict 同拍组合等于对应输入，无额外寄存延迟；观察者只按 S2 请求窗口限定解释；无请求拍输出不假定为
    0，只记录其随输入变化的组合现象。
  oracle: 独立同拍组合直通模型（输出=同拍输入，限定 S2 窗口）与请求对齐记录；来源 LP-REQ-006(inferred)；无请求拍消费者要求和 rr 冲突独立定义待确认。
  completion: 00/01/10/11 全部在有效 S2 拍逐值比较并绑定请求身份；无请求拍直通现象按 OBS-012 记录为 gap/观察边界，不判错也不当默认值合同。
  status: active
- id: LP-SC-MASK-NORMAL
  requirement: LP-REQ-007
  stimulus: LSU 请求生产者提交非 prefetch 合法请求，覆盖 16-bit mask 全 0、单 pair、全 1、pair 内单 bit 与 vaddr[5:4]=0..3 移位类，并带不同 lqIdx_flag/value；S1
    采样 io_banked_data_read_bits_bankMask/lqIdx/valid/addr/addr_dup，同时切换 io_banked_data_read_ready=0/1 观察 valid 是否被门控。
  expected: 16-bit mask 先成对 OR 为 8 bit，再按 vaddr[5:4] 左移 0/8/16/24 位形成 32-bit bankMask；lqIdx_flag/value 透传；非 prefetch 请求在 S1
    有效时 io_banked_data_read_valid 按 inferred 公式为 1 且不因 ready=0 自动压低；addr/addr_dup 低 6 位按独立地址模型。
  oracle: 独立位级 mask 模型（pair OR 后移位）、lqIdx 透传模型和地址模型；来源 LP-REQ-007(inferred)；bank ready/valid 握手语义为 OBS-006 缺口，不把 valid=1 当成握手成功。
  completion: 选定 mask/offset 组合逐项比较 bankMask、lqIdx、addr/addr_dup；完成 ready=0/1 边界观察并登记握手 gap；不声称 ready 失败重放已验证。
  status: active
- id: LP-SC-MASK-LOAD128
  requirement: LP-REQ-007
  stimulus: LSU 请求生产者提交合法 16B 对齐的 load128Req=1 请求，覆盖 vaddr 低 4 位清零、vaddr[5:4]=0..3 对应 base bank 0/8/16/24 与 mask 成对变化；S1 采样
    io_banked_data_read_bits_bankMask/addr/addr_dup，并以同一地址 load128Req=0 作为成对控制。
  expected: load128Req=1 时地址低 4 位清零，bankMask 从 vaddr[5:1] 对应起始 2B bank 起置连续 8 个 bank 且不越界；该 mask 与普通 mask 位移结果可区分；addr/addr_dup
    低 6 位按独立模型；合法对齐下不产生随机 wrap 假设。
  oracle: 独立 load128 掩码/地址模型（base one-hot 扩展 8 个连续 bank），输入只来自合法接受请求；来源 LP-REQ-007(inferred)；load128 对齐与 wrap/异常规则尚未由独立合同确认。
  completion: 覆盖 4 个合法 16B 偏移类与 mask 边界，逐请求比较 bankMask/addr/addr_dup 并与普通 load 对照；未对齐 load128 保持 out-of-domain，不构造为正常反例。
  status: active
- id: LP-SC-MASK-PREFETCH
  requirement: LP-REQ-007
  stimulus: LSU 请求生产者以相同地址/mask 分别提交 instrtype=4'h3（DCACHE_PREFETCH_SOURCE）与非 3 的合法请求成对进入 S1；保持其他字段可区分，采样 io_banked_data_read_valid
    与 S2 主响应通路。
  expected: instrtype=3 时 io_banked_data_read_valid 在 S1 被排除为 0 或不发出 bank 读；非 3 对照请求 valid=1 且读字段正常；完整 prefetch flag/access/latency
    更新不在本层检查。
  oracle: 独立 instrtype 谓词模型（仅判断合法编码 3 与非 3 对 bank 读的影响）；来源 LP-REQ-007(inferred)；prefetch 完整旁路无独立合同并登记范围外。
  completion: 成对比较 prefetch 与非 prefetch 的 banked_data_read.valid 及对照请求无误抑制；完整 prefetch 行为按 OBS-013 保持 out-of-domain。
  status: active
- id: LP-SC-SPEC-QUERY
  requirement: LP-REQ-008
  stimulus: S1 请求拍由上游按候选语义驱动 io_specmiss=0/1、io_mshr_full=0/1、io_lsu_s1_kill=0/1；S2 对齐拍驱动 io_spec_query_grant_valid=0/1 与不同
    io_spec_query_grant_bits；保持合法 tag/meta 响应且至多一个 way 匹配，并包含无 query 的独立对照。
  expected: 仅当 io_specmiss=1、io_mshr_full=0、s1_valid=1、s1_kill=0 且请求为合法 candidate 时，S1 io_spec_query_req_valid=1 并导出 vaddr/paddr/grow；mshr_full
    或 kill 抑制 query；无 query 不产生有效 query 请求；S2 仅在合法 query 后 grant 有效且无 tag 匹配/error/btot fail/s2_kill 时置 io_miss_req_bits_isSpecMiss=1，io_miss_req_bits_id={2'b0,grant_bits}。
  oracle: 独立 candidate/grant/query 时序模型与输入表；来源 LP-REQ-008(inferred)；io_specmiss 单 bit 语义、grow 编码、grant 时序与非 spec grant_bits
    默认值为 open（OBS-011），grow 比较保留 gap。
  completion: 覆盖 specmiss/mshr_full/kill/grant 关键合法组合及无 query 对照，逐拍比较 query valid/字段、isSpecMiss/id；grow 和非 spec grant_bits
    结果域保持 gap，不伪造 expected。
  status: active
- id: LP-SC-RESET
  requirement: LP-REQ-009
  stimulus: 待复位合同确认后，在空闲态与 S1/S2 存在在途请求的状态施加不同宽度 reset；复位期间与释放后由 LSU 提交新身份请求，并按确认的采样窗口观察 io_lsu_req_ready、tag/meta/banked
    read valid、resp 字段、miss_req、mtrack 与 spec query。
  expected: 当前待确认：复位生效沿/极性/宽度、在途请求是否取消、复位期间与释放后各输出默认值和首笔新请求采样窗口；不把复位后旧值或零值直接当作正确性依据。
  oracle: 无独立复位合同；LP-REQ-009 为 open（OBS-009），生成 RTL 仅清 s1_valid/s2_valid/s2_valid_dup 不足以作为 oracle。
  completion: 取得设计/接口负责人确认的复位合同后，补充复位前后逐字段比较、在途取消和释放后首笔事务结清；当前 deferred，不进入执行通过范围。
  status: deferred
  reason: LP-REQ-009/OBS-009 复位合同 open：生效沿/极性、在途取消、输出默认值和释放后首笔窗口未定义，生成 RTL 仅清 valid 链；需设计/接口负责人确认，当前不运行也不声称验证。
```

## 基础 API 合同与最小合法事务

### 生命周期入口与区别

- `LoadPipeEnv.submit(req, s1, s2, s3=None, ready_pattern=(1,))` 返回 `TransactionOutcome`：`launched` 表示已发射（`launch_cycles` 非空）；`accepted` 仅在上升沿 `io_lsu_req_valid && io_lsu_req_ready` 为真时成立并记录 `accept_cycle`；`response_snapshot` 是接受后的 S2 对齐窗口；`completion_snapshot` 是随后的 S3 窗口；`completed`/`cancelled` 来自 checker 逐 UID 账本。未接受（如 `tag_read_ready=0`）的发射不生成响应/完成窗口，只有同一请求字段与 S1 输入保持稳定后在后续 ready 拍才被接受。
- `offer(...)` 保留为 `ready=1` 的快照兼容入口；`offer_many(...)` 用于共享 S1 响应/duplicate paddr 的背靠背接受；`run_plan(...)` 仅用于显式发射/接受边界（例如 ready 门控）；`finish(...)` 只校验逐 UID 守恒，不复位、不补响应。测试不访问物理引脚，也不访问 `env.dut` 或在 Execution 内调用额外 `DUT.Step`。
- 构造器与 `from_mapping(...)` 进行严格字段校验：未知字段抛 `UnknownTransactionFieldError`，缺失字段抛 `MissingTransactionFieldError`；宽度、`vaddr`/duplicate paddr 页内偏移一致和 load128 16B 对齐在 `LoadRequest` 边界抛 `TransactionError`。尚无独立合同的域（ECC 错误码字 OBS-010、非零 cmd/权限/coh 转移、s2_kill OBS-008、复位 OBS-009、grow 编码 OBS-011）由独立模型显式报告 open/unconfirmed，不靠默认零或缩小比较范围补齐。

### 最小合法事务与独立固定判据

后续基础 API 测试的最小合法事务（当前为 inferred 候选合同，仅用于合法输入域）：

- 请求：`uid=0x101`，`cmd=0`、`instrtype=0`、`load128Req=0`，`vaddr=0x000123456740`、`vaddr_dup=0x000123416740`、`mask=0x00F0`、`lqIdx_flag=1`、`lqIdx_value=0x2A`；`paddr_dup_lsu=paddr_dup_dcache=0x00012345740`（与 `vaddr` 页内偏移 `0x740` 一致）。
- S1 阵列：way1 的 `tag_resp` 为 `encode_tag_ecc(0x12345)` 的合法 SECDED 码字且 `coh_state=1`，其余 way 使用不匹配的合法码字且 `coh_state=0`；extra_meta 全 0；`s1_kill=0`、`banked_data_read_ready=1`、`specmiss=0`、`mshr_full=0`。
- S2/S3：8 个 bank raw_data 为 `0xA000,0xA111,...,0xA777`；`miss_req_ready=1`、`miss_resp_handled=1`、`miss_resp_id=0x5`、`wbq_block_miss_req=0`、`occupy_fail=0`；`grant_valid=0`、两个 conflict 输入为 0、`s2_kill=0`、delayed error 输入为 0。

独立固定 expected（由输入公式或常量直接得到，不读取 DUT 输出，也不依赖可选模型阶段存在）：

| 阶段/位置 | 字段 | 独立 expected |
|---|---|---|
| S0 接受拍 | `req_ready` / `meta_read_valid` / `tag_read_valid` | `1` / `1` / `1` |
| S0 接受拍 | `meta_read_idx` / `tag_read_idx` | `0x9D`（`get_dcache_idx(modeId=1)` 候选公式：`hash_pairs(vaddr)=2`，`vaddr[11:6]=0x1D`） |
| S0 接受拍 | `mtrack_s0_valid` / `mtrack_s0_vaddr` | `1` / `0x000123456740` |
| S1 拍 | `bank_read.valid` / `way_en` / `bankMask` | `1` / `0x2`（way1 one-hot）/ `0x0C`（`mask` 成对 OR 后按 `vaddr[5:4]=0` 不移位） |
| S1 拍 | `addr` / `addr_dup` / `lqIdx` | `0x000123456740` / `0x000123416740` / `flag=1,value=0x2A` |
| S1 拍 | `spec.query_valid` / `query_vaddr` / `query_paddr` | `0` / `0x000123456740` / `0x00012345740` |
| S2 响应拍 | `resp.miss` / `resp.data` | `0` / `0xA777A666A555A444A333A222A111A000`（bank7..bank0 拼接） |
| S2 响应拍 | `resp.mshr_id` / `resp.handled` / `resp.meta_prefetch` | `0x5` / `0`（命中不发 miss）/ `0` |
| S2 响应拍 | `miss_req_valid` / `miss_isSpecMiss` / `s2_mq_nack` / conflict 输出 | `0` / `0` / `0` / `0,0` |
| S2 响应拍 | `mtrack_s2_valid` / `mtrack_s2_vaddr` / `mtrack_s2_way` | `1` / `0x000123456740` / `0x2` |
| S3 拍 | `error_delayed` / `ecc_replay_delayed` / `tl_denied_delayed` / `tl_corrupt_delayed` / `data_evict_valid` | 全部 `0` |
| 结束账本 | offered / accepted / completed / cancelled / outstanding / unaccepted_offers | `1 / 1 / 1 / 0 / 0 / 0` |

生命周期独立性质：`tag_read_ready=0` 的单拍发射必须得到 `accepted=false`、无 response/completion 窗口且账本 `unaccepted_offers=1`；保持同一请求字段与 S1 输入在下一拍 `tag_read_ready=1` 接受后，才出现 S2 响应与 S3 完成窗口，最终 `accepted=1, completed=1, outstanding=0`。上述固定 expected/性质可在后续模型阶段关闭时继续充当独立判据；未确认的 OBS-001/006/008/009/010/011 仍按前文保留 gap/deferred，不因最小合法事务通过而关闭。
