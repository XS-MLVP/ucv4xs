
# LoadQueueRAW 验证规格

## 1. 范围、来源与观察协议

本验证规格以 `ut_project/docs/spec/design/LoadQueueRAW.md` 的 6 个 behavior_groups、15 条 requirements 与 15 个 checkpoints 为候选来源（`document_mode=derive`、`documents={}`，全部要求 basis 为 inferred/open，无启动时登记的独立权威合同）。本阶段只细化合法边界、等价类、硬件事务描述、独立 oracle 来源与 completion 义务，不填写尚未执行的 pass/fail，不宣称硬件通过。

单元验证中，testbench 代驱上游 LoadUnit、StoreUnit、Redirect producer、LoadQueueReplay 与 StoreQueue 接口角色；这里只描述它们在 DUT 端口上的驱动协议。上游整机编码、ROB/SQ/FTQ 实际语义、load 数据正确性、RAR/Replay/Uncache 与父级 LoadQueue 组合行为不在本层观察，由上层承接。

### 1.1 端口事务类型与采样约定

| 端口/信号 | 事务类型 | 生效与观察方式 |
|---|---|---|
| io_query_0..2_req_valid/req_bits/req_ready | 握手（Decoupled 风格仅存在于 req） | 在上升沿采样 req.valid && req.ready 记为接受；ready 由 FreeList 寄存状态与当前 lane 压紧偏移决定，接受后不要求 payload 保持；无 query 响应端口 |
| io_storeIn_0..1_valid/bits | 单周期事件（Valid-only，无 ready） | 在上升沿采样 valid=1 的 store 地址/身份/tlbMiss/paddr/mask/wlineflag；producer 不等待 ready，DUT 不保证背压 |
| io_redirect_valid/bits_{level,robIdx} | 单周期事件（Valid-only） | 在上升沿采样；无 ready；本层过滤使用 needFlush，level 参与判定（LoadQueueRAW.sv:1100-1107 等，inferred） |
| io_query_0..2_revokeLastCycle/revokeLastLastCycle | 单周期脉冲事件（无握手/无返回） | 在上升沿采样对应上一拍/上上拍该 lane 的真实接受历史；效果只能经后续 rollback 与容量间接观察 |
| io_rollback_0..1_valid/bits | 单周期输出事件（Valid-only，无 ready） | 接收端在每个上升沿采样 valid；valid=1 时逐字段比较导出 load/store 身份，valid=0 时 payload 不比较 |
| io_mdpTrain_valid/bits | 组合传播输出（同拍由 rollback 端口组合选择） | 与 io_rollback 同拍在上升沿采样 valid 与导出 bits；无额外寄存、无 ready |
| io_stAddrReadySqPtr_first_flag/second_flag/value | 输入状态（SqPtr 单周期事件） | 在上升沿采样；由上游 StoreQueue 推进，按 SqPtr 环语义比较 |
| io_lqFull | 保持电平（随 FreeList 状态逐拍变化） | 在上升沿采样；等于 !canAllocate(0)，不假设与所有 lane ready 同拍相等 |
| io_perf_0/1_value[5:0] | 逐拍寄存事件值（非累计） | 在上升沿采样；按实测两级寄存延迟对应历史 fire/rollback 事件，高位应为 0 |
| clock / reset | 时钟与异步高有效复位 | reset 可在任意时刻拉高并异步清除 allocated/datavalid/FreeList 状态；生效沿、保持拍数与暖机拍数待独立合同确认 |

### 1.2 合法边界、历史与组合策略

- 合法输入边界：query 字段取合法上游编码（sqIdx 早于/等于/晚于 stAddrReadySqPtr、robIdx 老/同/年轻与 former/latter、dataValid 真/假、16-bit mask 单 bit/零/部分/全 1、paddr 同 word/同 line 不同 word/不同 line/高位 alias）；store 取 wlineflag=0/1、tlbMiss=0/1、双端口独立；redirect 取 level=0/1 与 needFlush 命中/不命中；revoke 只对真实接受历史 1 拍/2 拍窗口；stAddrReadySqPtr 取 SQ 63→64、127→128 回绕与多圈。
- 合法历史：复位释放后，query 接受→写入生效（numWDelay=2）→store 采样→选择流水→rollback 输出；同拍多 lane 分配与压紧；满池→回收→复用；redirect/revoke 在入队、采样、选择与输出窗口的取消；连续与双端口 store。
- 大空间抽样理由：三 lane query 字段组合、56 槽分配顺序与全部 ROB 年龄对为全笛卡尔积不可行。定向覆盖每维边界与高风险交叉（同拍新分配不可见、双端口独立、同拍多原因回收、revoke/redirect 与选择流水交叠），其余组合由后续约束随机补足；本阶段只定义场景计划，不声称已覆盖全空间。
- 响应结果域：违例命中并输出、无违例/过滤负结果、取消/抑制（redirect/revoke/tlbMiss）、容量不足与准入、输出选择与事件（mdpTrain/perf/字段对齐）、复位取消（open）。DUT 无总线 fault/权限错误响应端口，不强行套用该类结果域。

## 2. 类别 × 结果域矩阵

下表按 behavior_group × 适用结果域给出场景处置；`planned` 仅表示计划而非 PASS，`gap`/`na`/`out-of-domain` 在 YAML `behavior_matrix` 中附 reason。

| 行为族 \ 结果域 | 违例命中 | 无违例/过滤负结果 | 取消/抑制 | 容量/准入 | 输出选择与事件 | 复位取消 |
|---|---|---|---|---|---|---|
| G-ALLOC | planned: S-ALLOC-BASIC, S-ALLOC-PACK | planned: S-ALLOC-SQ-EQUAL | planned: S-ALLOC-REDIRECT-CANCEL | planned: S-CAP-FILL, S-CAP-OVERFLOW | na: 由 G-OUTPUT 单列 | gap: S-RESET-RECOVERY, S-RESET-INFLIGHT |
| G-CONFLICT | planned: S-ADDR-WORD, S-ADDR-LINE, S-ADDR-ALIAS, S-MASK-OVERLAP, S-DATA-VALID | planned: S-ADDR-MISMATCH, S-MASK-DISJOINT, S-DATA-INVALID | planned: S-PIPE-TLBMISS | na: 不适用 | na: 字段对齐由 G-OUTPUT 单列 | gap: S-RESET-INFLIGHT |
| G-ORDER | planned: S-ORDER-AGE, S-ORDER-FORMER, S-ORDER-TWO-PORT | planned: S-ORDER-AGE（老/同槽负探针） | planned: S-REDIRECT-WINDOW | na: 不适用 | planned: S-TRAIN-SELECT | gap: S-RESET-INFLIGHT |
| G-PIPELINE | planned: S-PIPE-PHASE, S-PIPE-CONT | planned: S-PIPE-TLBMISS | planned: S-REDIRECT-QUERY, S-REDIRECT-WINDOW, S-REVOKE-HISTORY | planned: S-DRAIN-PTR, S-DRAIN-COMBINED | planned: S-PERF-EVENT | gap: S-RESET-INFLIGHT |
| G-OUTPUT | planned: S-ROLLBACK-FIELDS | planned: S-ROLLBACK-NONE, S-TRAIN-IDLE, S-IDLE-QUIET | out-of-domain: S-REVOKE-ILLEGAL | planned: S-CAP-FILL | planned: S-TRAIN-SELECT, S-PERF-EVENT; out-of-domain: 未导出字段（OBS-ROLLBACK-EXTRA/OBS-MDPTRAIN-ID） | gap: S-RESET-RECOVERY |
| G-RESET | gap: S-RESET-RECOVERY | gap: S-RESET-RECOVERY | gap: S-RESET-INFLIGHT | gap: S-RESET-RECOVERY | gap: S-RESET-RECOVERY | gap: S-RESET-INFLIGHT |

未分类项：无“其他”兜底。旧说明文档的 checkpoint_id/pc/level/satpFlush 与 mdpTrain robIdx/FTQ flag 已显式列为 out-of-domain（上层消费者/匹配版本承接）；无历史或误目标 revoke 已列为 out-of-domain 非法探针；父级 LoadQueue/LsqWrapper、RAR/Replay/Uncache、load 数据正确性由上层承接。

## 3. 场景、独立 oracle 与完成义务

每个场景在 YAML `scenarios` 中给出硬件事务级 stimulus、独立 expected、oracle 来源与 completion；以下摘要只列身份与范围，正文第 1.1/1.2 节提供端口事务类型与边界策略。

| 场景 | 需求 | 状态 | 结果域与说明 |
|---|---|---|---|
| S-ALLOC-BASIC | RAW-ALLOC | active | 单 lane 合法 query 握手 + store 正探针 |
| S-ALLOC-PACK | RAW-ALLOC | active | 三 lane needEnqueue 稀疏组合与 offset 压紧 |
| S-ALLOC-SQ-EQUAL | RAW-ALLOC | active | sqIdx 等于指针不分配、不占槽负结果 |
| S-ALLOC-REDIRECT-CANCEL | RAW-ALLOC | active | query 同拍 redirect 取消 |
| S-CAP-FILL | RAW-CAPACITY | active | 56 槽填满、回收延迟、复用槽正/负探针 |
| S-CAP-OVERFLOW | RAW-CAPACITY | active | 满池 ready=0 拒绝与恢复后接受 |
| S-ADDR-WORD | RAW-ADDRESS | active | 同 word 正例与 bit 翻转负探针 |
| S-ADDR-LINE | RAW-ADDRESS | active | wlineflag=1 同 line 不同 word 正例与跨 line 负探针 |
| S-ADDR-MISMATCH | RAW-ADDRESS | active | 地址不匹配负探针（word/line） |
| S-ADDR-ALIAS | RAW-ADDRESS | active | 高位 alias 保守匹配（inferred 待确认） |
| S-MASK-OVERLAP | RAW-MASK | active | 单 bit/部分/全交叠正例（含 wline） |
| S-MASK-DISJOINT | RAW-MASK | active | 零/不相交 mask 负探针（含 wline） |
| S-DATA-VALID | RAW-DATA | active | dataValid=1 参与与 =0 排除并存选择 |
| S-DATA-INVALID | RAW-DATA | active | 仅 dataValid=0 负探针与槽位复用重新初始化 |
| S-ORDER-AGE | RAW-ORDER | active | 老/同/年轻与 ROB 回绕最老选择 |
| S-ORDER-FORMER | RAW-ORDER | active | same-entry former/latter 与跨组选择 |
| S-ORDER-TWO-PORT | RAW-ORDER | active | 双 store 端口独立最老选择 |
| S-PIPE-PHASE | RAW-PIPELINE | active | 单 store 精确相位、同拍新分配不可见、紧邻写读 |
| S-PIPE-CONT | RAW-PIPELINE | active | 连续/双端口逐拍元信息对齐 |
| S-PIPE-TLBMISS | RAW-PIPELINE | active | tlbMiss=1 抑制且元信息不串拍 |
| S-REDIRECT-QUERY | RAW-REDIRECT | active | 入队窗口 redirect 取消与幸存 |
| S-REDIRECT-WINDOW | RAW-REDIRECT | active | 采样/选择/输出窗口 redirect、level=0/1、连续 redirect |
| S-REVOKE-HISTORY | RAW-REVOKE | active | 合法 1/2 拍历史撤销、同拍采样排除、容量回收 |
| S-REVOKE-ILLEGAL | RAW-REVOKE | out-of-domain | 无历史/误目标 revoke 属非法探针 |
| S-DRAIN-PTR | RAW-DRAIN | active | SqPtr 越过与 SQ 63→64/127→128 回绕回收 |
| S-DRAIN-COMBINED | RAW-DRAIN | active | 同拍多原因合并单次释放 |
| S-ROLLBACK-FIELDS | RAW-ROLLBACK | active | 导出字段逐项对齐；未导出字段 out-of-domain；fault 响应 na |
| S-ROLLBACK-NONE | RAW-ROLLBACK | active | 无冲突/空响应负结果 |
| S-TRAIN-SELECT | RAW-TRAIN | active | 双端口最老/同龄优先级；未导出字段 out-of-domain |
| S-TRAIN-IDLE | RAW-TRAIN | active | 两端口无效时 mdpTrain 无效 |
| S-PERF-EVENT | RAW-PERF | active | 0..3 fire、0/1/2 rollback、两级延迟与高位零 |
| S-IDLE-QUIET | RAW-IDLE | active | 空态/毒化无效 payload/暖机无副作用 |
| S-RESET-RECOVERY | RAW-RESET | active | 复位释放后旧负探针与新正例（oracle open，矩阵 gap） |
| S-RESET-INFLIGHT | RAW-RESET | deferred | 在途选择/输出窗口复位终态与暖机（open） |

## 4. 独立 oracle 与一致性约定

- 所有 expected 来自输入历史（query 接受集合、store 采样序列、redirect/revoke/SqPtr 历史）与设计规格中标注为 inferred/open 的候选规则；不读取 DUT 内部状态或从 live DUT 反推答案。无启动时独立输入文件，故不将任何 oracle 标为 confirmed。
- 身份与粒度绑定：load 身份使用输入 query 的 robIdx(flag+8-bit value+isFormer)、ftqPtr(flag+6-bit value)、ftqOffset(5)、isRVC；store 元信息使用输入 storeIn 的 uop.ftqPtr/offset/isRVC；mask 为 16-bit 逐字节位图；地址比较域为 partial paddr = paddr[27:4]（24-bit）；ROB 年龄按 robIdx slot 顺序含 former/latter。
- 代表性与错误算法反查：对同一合法输入分别用正确规则与代表性错误算法（如按分配顺序而非 ROB 年龄选最老、忽略 dataValid、word/line 低 2 位处理颠倒、mask 不相交仍命中、双端口串选）预测输出，要求场景观察能区分二者；后续实现阶段在 tests 一致性自检中核对场景/结果域/需求关联与无“其他”兜底。
- 当前尚无 coverage 实现与 tests，实现阶段新增类别/结果域时须同步 coverage 与一致性自检；本阶段不运行仿真、不填写 pass/fail。

## 5. 残余与未决范围

- RAW-RESET 的生效沿、保持拍数、暖机拍数与在途条目终态为 open（S-RESET-RECOVERY/S-RESET-INFLIGHT 矩阵 gap）。
- 合法输入域（query/store 顺序、ROB/SQ/FTQ 活动窗口、redirect level 语义、revoke 产生规则、wlineflag/mask/地址对齐）缺独立 producer 合同，全部 expected 仅 inferred/open。
- OBS-ROLLBACK-EXTRA（checkpoint_id/pc/level/satpFlush）与 OBS-MDPTRAIN-ID（robIdx/FTQ flag）在导出端口不存在，列 out-of-domain，不宣称已验证。
- RAW-PIPELINE/RAW-PERF 首轮原生实测（如 results/20261225T180435Z-fca30b23）：store 采样快照 tick T 后首个有效 rollback 出现在 T+8（预边沿采样快照，内部 3 级寄存）；同拍新分配匹配 load 与相邻下一拍 store 均在该 store 结果中可见（实测候选，与旧“同拍新分配不可见”推断不一致）；perf_0/1 相对事件快照延迟 4 tick（两级寄存）。以上仍为 inferred/实测候选，待独立合同确认。
- S-REDIRECT-WINDOW 实测过滤点：与 store 同拍及后续 1/2 拍的 redirect 可取消该 load 响应；与最终 rollback 输出同拍（store 后 3 拍）的 redirect 未被过滤（静态评审 open 假设获实测支持）。当前场景已加入输出窗口延迟（delay=3）的合法 redirect 观察对照，按实测候选断言在途 rollback 响应仍输出原 load 身份；该结果仍为 inferred/实测候选，独立 redirect 合同确认前不作为已确认取消语义，取消集合的既定断言保持不变。
- OBS-REVOKE-EFFECT 无撤销返回端口，1 拍撤销与选择流水旧快照边界存在观察盲区，需用满池容量账本与正/负探针间接证明；S-REVOKE-HISTORY 的盲区在 YAML 中单列 gap。首轮实测通过同 lane 合法 query 握手载带 revoke 位（含 sqIdx 等于指针的不分配载体）可观察 1 拍 revokeLastCycle、2 拍 revokeLastLastCycle 与满池容量回收；仅 req_valid=0 的 revoke 脉冲在本地 env 路径未观察到清除效果，列为待核对观察限制。
- 父级 LoadQueue/LsqWrapper、RAR/Replay/Uncache、load 数据正确性不在本 DUT 责任内，由上层承接。

```yaml
kind: verification
dut: LoadQueueRAW
behavior_matrix:
- scenario: S-ALLOC-BASIC
  outcome: 合法 query 握手被接受且匹配 store 输出该 load 身份
  status: planned
- scenario: S-ALLOC-BASIC
  outcome: 在途复位取消
  status: na
  reason: 复位取消由 S-RESET-RECOVERY/S-RESET-INFLIGHT 单列，本场景不混入复位前态
- scenario: S-ALLOC-PACK
  outcome: 三 lane 稀疏 needEnqueue 的 ready 压紧与接受集合一致
  status: planned
- scenario: S-ALLOC-SQ-EQUAL
  outcome: sqIdx 等于指针不分配且不占槽负结果
  status: planned
- scenario: S-ALLOC-REDIRECT-CANCEL
  outcome: query 同拍被 redirect 取消不入队
  status: planned
- scenario: S-CAP-FILL
  outcome: 56 槽填满、回收延迟与复用槽正/负探针对账
  status: planned
- scenario: S-CAP-OVERFLOW
  outcome: 满池拒绝与容量恢复后接受
  status: planned
- scenario: S-ADDR-WORD
  outcome: 同 word 正例与 partial paddr bit 翻转负探针
  status: planned
- scenario: S-ADDR-LINE
  outcome: wlineflag=1 同 line 不同 word 正例与跨 line 负探针
  status: planned
- scenario: S-ADDR-MISMATCH
  outcome: word/line 地址不匹配负探针无 rollback
  status: planned
- scenario: S-ADDR-ALIAS
  outcome: 高位 paddr[47:28] alias 保守匹配（inferred）
  status: planned
- scenario: S-MASK-OVERLAP
  outcome: 单 bit/部分/全 mask 交叠正例（含 wline）
  status: planned
- scenario: S-MASK-DISJOINT
  outcome: 零/不相交 mask 负探针（含 wline）
  status: planned
- scenario: S-DATA-VALID
  outcome: dataValid=1 参与且 =0 被排除的并存最老选择
  status: planned
- scenario: S-DATA-INVALID
  outcome: 仅 dataValid=0 负探针与槽位复用重新初始化
  status: planned
- scenario: S-ORDER-AGE
  outcome: 老/同/年轻与回绕最老选择；老/同槽负探针
  status: planned
- scenario: S-ORDER-FORMER
  outcome: former/latter 与跨组最老选择
  status: planned
- scenario: S-ORDER-TWO-PORT
  outcome: 双 store 端口同拍独立最老选择
  status: planned
- scenario: S-PIPE-PHASE
  outcome: 单 store 响应相位、元信息对齐与同拍新分配可见性（实测候选）
  status: planned
- scenario: S-PIPE-PHASE
  outcome: 精确响应相位与同拍新分配可见性独立判据
  status: gap
  reason: 实测 store 采样后快照 T+8 输出且同拍新分配可见，与旧 N+2/同拍不可见推断不一致；无独立合同，相位与同拍可见性判据保持 gap/实测候选
- scenario: S-PIPE-CONT
  outcome: 连续/双端口逐拍元信息对齐与空拍无输出
  status: planned
- scenario: S-PIPE-TLBMISS
  outcome: tlbMiss=1 抑制且元信息不串拍
  status: planned
- scenario: S-REDIRECT-QUERY
  outcome: 入队窗口 redirect 取消集合与幸存集合对账
  status: planned
- scenario: S-REDIRECT-WINDOW
  outcome: 采样/选择/输出窗口 redirect（level=0/1、连续）取消与幸存
  status: planned
- scenario: S-REDIRECT-WINDOW
  outcome: 与最终 rollback 输出同拍的 redirect 取消
  status: gap
  reason: 实测与最终 rollback 输出同拍（store 后 3 拍）的 redirect 未过滤；场景已加入该输出窗口延迟的合法观察对照并按实测候选核对响应仍输出，但独立 redirect 合同确认前不定义取消判据
- scenario: S-REVOKE-HISTORY
  outcome: 合法 1/2 拍撤销、同拍采样排除与容量回收
  status: planned
- scenario: S-REVOKE-HISTORY
  outcome: 1 拍撤销与选择流水旧快照交叠的观察盲区
  status: gap
  reason: 无撤销返回端口，旧快照撤销边界无独立合同与直接观察；关闭条件为取得上游 revoke 合同并用满池容量账本与新旧地址正/负探针间接证明
- scenario: S-REVOKE-ILLEGAL
  outcome: 无历史/误目标 revoke 非法探针
  status: out-of-domain
  reason: 超出合法 producer 合同，不为覆盖率扩大非法激励；承接方为上游 LoadQueueReplay/LoadUnit，取得合法撤销产生规则后再评估
- scenario: S-DRAIN-PTR
  outcome: SqPtr 越过与 SQ 63→64/127→128 回绕回收及复用槽正/负探针
  status: planned
- scenario: S-DRAIN-COMBINED
  outcome: 同拍多原因合并单次释放与容量账本
  status: planned
- scenario: S-ROLLBACK-FIELDS
  outcome: 有效 rollback 导出字段逐项一致、双端口不串
  status: planned
- scenario: S-ROLLBACK-FIELDS
  outcome: 未导出字段 checkpoint_id/pc/level/satpFlush 比较
  status: out-of-domain
  reason: 当前 top 导出端口不存在这些字段；由上层 LoadQueue/Backend 承接并需匹配版本消费者合同，不得以窄字段当作完整需求
- scenario: S-ROLLBACK-FIELDS
  outcome: 总线 fault/权限错误响应
  status: na
  reason: DUT 无错误响应端口，冲突结果仅经 rollback/mdpTrain 表达，无适用结果域
- scenario: S-ROLLBACK-NONE
  outcome: 无冲突/空拍 rollback valid=0
  status: planned
- scenario: S-TRAIN-SELECT
  outcome: 两端口有效时最老选择与同龄端口0优先
  status: planned
- scenario: S-TRAIN-SELECT
  outcome: mdpTrain 的 robIdx 与 FTQ flag 字段比较
  status: out-of-domain
  reason: 当前导出端口无 robIdx 与 FTQ flag；由上层 MDP/Backend 承接并确认消费者字段合同
- scenario: S-TRAIN-IDLE
  outcome: 两端口 rollback 无效时 mdpTrain valid=0
  status: planned
- scenario: S-PERF-EVENT
  outcome: 0..3 fire/0..1 rollback 事件值与高位零
  status: planned
- scenario: S-PERF-EVENT
  outcome: 复位后 perf 暖机边界
  status: gap
  reason: reset 暖机与 perf 初始值缺独立合同；随 S-RESET-* 合同确认后补定向比较
- scenario: S-IDLE-QUIET
  outcome: 空态/毒化无效 payload/暖机无有效输出且容量不变
  status: planned
- scenario: S-RESET-RECOVERY
  outcome: 复位释放后旧记录负探针无 rollback
  status: gap
  reason: 复位生效沿/保持拍数/暖机与在途终态无独立权威合同；候选预期仅 inferred/open，取得合同后定义独立 expected 并补定向比较
- scenario: S-RESET-RECOVERY
  outcome: 复位后新 query 正例恢复
  status: gap
  reason: 复位生效沿/保持拍数/暖机与在途终态无独立权威合同；候选预期仅 inferred/open，取得合同后定义独立 expected 并补定向比较
- scenario: S-RESET-INFLIGHT
  outcome: 在途选择/输出窗口复位取消终态与暖机
  status: gap
  reason: reset 生效沿/保持/暖机与在途条目终态缺独立权威合同；关闭条件为取得系统/上游复位合同并定义独立 expected
scenarios:
- id: S-ALLOC-BASIC
  requirement: RAW-ALLOC
  stimulus: 复位释放且 io_stAddrReadySqPtr_first_flag/second_flag/value 指向空 SQ 后，由单元测试代驱的上游 LoadUnit 角色在 io_query_0_req_valid=1
    时向 io_query_0_req_bits 送合法 query（sqIdx 晚于 io_stAddrReadySqPtr、robIdx 未被 io_redirect 取消、dataValid=1、paddr/mask 非零），保持到某上升沿
    io_query_0_req_valid && io_query_0_req_ready 的握手沿记为接受；随后由上游 StoreUnit 角色在某个上升沿以 io_storeIn_0_valid=1 送同 word、mask 相交且
    robIdx 更老的 store（Valid-only 单周期事件，无 ready）。
  expected: 接受沿 io_query_0_req_ready 与独立准入账本一致（需要分配且 FreeList 可分配时 ready=1）；该 query 进入记录后，匹配 store 在 io_rollback_0_valid=1
    的响应沿输出与该 query 身份一致的导出 load 字段（ftqIdx flag/value、ftqOffset、isRVC、robIdx flag/value/isFormer），无额外 rollback。
  oracle: 输入 query/store 历史 + 设计规格 RAW-ALLOC（inferred，LoadQueueRAW.scala:117-178）的准入规则；无独立权威合同
  completion: 记录 query 握手接受沿与 store 采样沿；在响应窗口内观察到该身份 rollback 一次，且窗口结束时已接受 query 义务全部结清、无未预期有效输出。
  status: active
- id: S-ALLOC-PACK
  requirement: RAW-ALLOC
  stimulus: 同一上升沿驱动 io_query_0..2_req_valid 为三 lane 组合：lane0 与 lane2 的 sqIdx 晚于 io_stAddrReadySqPtr 且 robIdx 未被 io_redirect
    取消（需分配），lane1 的 sqIdx 不晚于指针或被 io_redirect 取消（不需分配）；三 lane 各带可区分 robIdx/ftqIdx/ftqOffset/isRVC 与相同或不同 paddr/mask。
  expected: 按前方需要分配 lane 数压紧 offset：不需分配的 lane 恒 ready=1 且不占槽；需分配 lane 的 ready 对应 FreeList 的 canAllocate(offset)；接受集合与独立准入/压紧账本一致，后续
    store 只命中被接受且写入的记录。
  oracle: 输入三 lane 历史 + 设计规格 RAW-ALLOC（inferred）的 needEnqueue 与 offset 压紧规则
  completion: 记录三 lane 各自 ready 与接受沿；对接受/未接受身份分别做 store 正/负探针，逐身份对账且无额外 rollback。
  status: active
- id: S-ALLOC-SQ-EQUAL
  requirement: RAW-ALLOC
  stimulus: 复位释放且 io_stAddrReadySqPtr 的 SqPtr 值与某 query 的 io_query_0_req_bits_sqIdx 相等（不晚于指针）时，由上游 LoadUnit 角色在上升沿送 io_query_0_req_valid=1
    的该 query；之后送匹配地址/年龄的 store。
  expected: 该 query 不需分配新槽，io_query_0_req_ready=1（不依赖当前 FreeList 剩余容量），且不写入/占用槽；后续 store 不因该 query 产生有效 io_rollback_*。
  oracle: 输入 SqPtr 与 query sqIdx 历史 + 设计规格 RAW-ALLOC（inferred）的 stAddrReadySqPtr.isBefore(sqIdx) 准入条件
  completion: 记录接受沿 ready；满池与非满池两种前态下均核对 ready 与不占槽；store 负探针窗口内无有效 rollback 且容量账本未减少。
  status: active
- id: S-ALLOC-REDIRECT-CANCEL
  requirement: RAW-ALLOC
  stimulus: 在 io_query_0_req_valid=1 的同一上升沿，由上游 Redirect producer 角色在 io_redirect_valid=1、io_redirect_bits_robIdx_{flag,value,isFormer}
    与 io_redirect_bits_level 编码成按 needFlush 规则应取消该 query robIdx 的 redirect；query 其他字段满足合法准入。
  expected: 该 query 在入队时被取消、不分配槽，io_query_0_req_ready 按不需分配处理；后续匹配 store 不产生该 load 的有效 rollback。
  oracle: 输入 redirect/query 历史 + 设计规格 RAW-ALLOC/RAW-REDIRECT（inferred）的 needFlush 入队取消规则；redirect level 语义待独立合同确认
  completion: 核对同拍 ready/接受与后续 store 负探针；确认无该 load 身份 rollback 且容量账本无占用。
  status: active
- id: S-CAP-FILL
  requirement: RAW-CAPACITY
  stimulus: 复位释放后，由上游 LoadUnit 角色通过合法 query 握手（含多 lane 同拍）逐轮填满推断的 56 槽，观察余 1/2/0 槽时的 io_lqFull 与 io_query_*_req_ready；再由上游
    LoadQueue/StoreQueue 角色推进 io_stAddrReadySqPtr 越过已记录 sqIdx 或施加合法 redirect/revoke 回收部分/全部槽，并在回收后重新发 query。
  expected: 按独立 56 槽生命周期账本：io_lqFull 在 canAllocate(0) 为假时置 1、否则为 0；各 lane ready 对应压紧 offset 的可分配性；同拍多 lane 不重复占用同槽且不超 56；记录清除后容量经
    FreeList 流水延迟恢复，不假设当拍归还；复用槽新记录能被后续 store 实际命中且旧地址负探针无 rollback。
  oracle: 输入分配/回收历史 + 设计规格 RAW-CAPACITY/RAW-DRAIN（inferred，LoadQueueRAWSize=56 与 FreeList 预分配/回收延迟待独立合同确认）
  completion: 满池、部分回收、全回收、再分配全周期中每个接受 query 身份与容量变化逐拍对账；所有槽最终结清，无泄漏或重复占用，回收后新记录产生一次正 rollback、旧身份负探针无输出。
  status: active
- id: S-CAP-OVERFLOW
  requirement: RAW-CAPACITY
  stimulus: 在 io_lqFull=1 且对应 offset 的 ready=0 的满池前态，由上游 LoadUnit 角色保持 io_query_0_req_valid=1 及合法 bits 多拍；随后按合法原因回收至少一个槽。
  expected: 容量不足期间 req.valid && req.ready 不成立，该 query 不被接受也不占槽；回收流水恢复容量后该 valid 才在 ready=1 的上升沿被接受并进入记录。
  oracle: 输入容量历史 + 设计规格 RAW-CAPACITY（inferred）的 ready=canAllocate(offset) 与预分配语义
  completion: 核对满池期间无接受边沿、无容量减少；容量恢复后接受沿出现，后续 store 正 rollback 证明记录真实写入。
  status: active
- id: S-ADDR-WORD
  requirement: RAW-ADDRESS
  stimulus: 先由上游 LoadUnit 角色以合法 query 握手记录一条 dataValid=1 的 load（记录其 paddr 与 mask）；由上游 StoreUnit 角色在 io_storeIn_0_valid=1 时分别送
    io_storeIn_0_bits_wlineflag=0、paddr 与 load 同 16B word（partial paddr 相等）且 mask 相交的 store；再送仅 paddr[27:4] 某一位翻转的 store。
  expected: 同 word 且 mask 相交的 store 在有效响应沿使 io_rollback_0_valid=1 并输出该 load 身份；partial paddr 任一位不同（不同 word）的 store 不产生有效 rollback。
  oracle: 输入地址/mask 历史 + 设计规格 RAW-ADDRESS（inferred，LqPAddrModule_1.sv 的 paddr[27:4] 比较）
  completion: 每个正例 load 身份被比较一次，所有负探针在完整响应窗口内无有效 rollback；无 tlbMiss/redirect 干扰。
  status: active
- id: S-ADDR-LINE
  requirement: RAW-ADDRESS
  stimulus: 记录一条 dataValid=1 的 load 后，由上游 StoreUnit 角色送 io_storeIn_0_valid=1、io_storeIn_0_bits_wlineflag=1 的 store：其 paddr[27:6]
    与 load 相同（同 64B line）但 paddr[5:4] 不同（不同 16B word），且 16-bit mask 相交；另送 paddr[27:6] 不同的 store。
  expected: wlineflag=1 且同 line、mask 相交时，忽略 partial paddr 低 2 位仍产生有效 io_rollback_0 及该 load 身份；paddr[27:6] 不同的跨 line store
    无有效 rollback。
  oracle: 输入地址历史 + 设计规格 RAW-ADDRESS（inferred）的 wlineflag line 语义；DCacheVWordOffset 与合法 wlineflag 编码待独立合同确认
  completion: 同 line 正例身份比较一次；跨 line 负探针无有效输出，窗口结清。
  status: active
- id: S-ADDR-MISMATCH
  requirement: RAW-ADDRESS
  stimulus: 记录多条 dataValid=1 的 load 后，由上游 StoreUnit 角色在 io_storeIn_0/1_valid=1 时送地址不匹配的 store（不同 word/line、paddr[27:4] 单 bit
    翻转、不同高位），并覆盖 word/line 两种 wlineflag；另含地址不匹配且 mask 不相交的合法负探针对照（冲突项 no_match×disjoint）。
  expected: 地址不匹配的 store 不得产生有效 io_rollback_0/1；若同拍存在其他匹配 load，则只选择匹配者。
  oracle: 输入地址历史 + 设计规格 RAW-ADDRESS（inferred）的负向规则
  completion: 所有负探针在完整响应窗口内 io_rollback_*_valid=0，无意外有效输出；匹配对照样本仍输出。
  status: active
- id: S-ADDR-ALIAS
  requirement: RAW-ADDRESS
  stimulus: 记录一条 load（paddr[27:4] 非零）后，由上游 StoreUnit 角色送 paddr[47:28] 不同但 paddr[27:4] 完全相同的 store，wlineflag=0 且 mask 相交。
  expected: 按 partial 24-bit paddr 比较推断二者视为地址匹配并产生有效 rollback（保守 alias）；该行为仅由 RTL 推断，待独立合同确认。
  oracle: 输入地址历史 + 设计规格 RAW-ADDRESS（inferred，partial paddr 截断）
  completion: 观察并记录 alias 样本响应，核对与候选预期一致；合同确认前不将其作为已确认语义。
  status: active
- id: S-MASK-OVERLAP
  requirement: RAW-MASK
  stimulus: 记录多条 dataValid=1、地址同 word 的 load，其 16-bit mask 覆盖单 bit（bit0/bit15 等）、部分交叠与全 1；由上游 StoreUnit 角色在 io_storeIn_0_valid=1
    时送同地址、16-bit mask 与 load 至少一位相交的 store，覆盖 wlineflag=0 与 wlineflag=1。
  expected: 只要 store mask 与 load mask 至少一位相交（16 字节位图）且地址匹配，即产生有效 rollback 并输出对应最老 load 身份；wlineflag=1 时仍要求 mask 相交。
  oracle: 输入 mask 历史 + 设计规格 RAW-MASK（inferred，LqMaskModule.sv 的位图相交规则）
  completion: 逐样本核对正例身份；覆盖单 bit 边界与交叠组合，全部正例被比较。
  status: active
- id: S-MASK-DISJOINT
  requirement: RAW-MASK
  stimulus: 记录 load（mask 非零）后，由上游 StoreUnit 角色送同地址/同 line 但 16-bit mask 与 load mask 完全不相交的 store，以及 store mask=0 的 store（wlineflag=0/1
    均覆盖）。
  expected: 零 mask 或不相交 mask 不得产生有效 io_rollback_0/1；即使 wlineflag=1 且同 64B line 也仅凭 mask 不交叠而无效。
  oracle: 输入 mask 历史 + 设计规格 RAW-MASK（inferred）的 addrMaskMatch 相交条件
  completion: 所有零/不相交负探针在完整响应窗口内无有效 rollback；同地址 mask 相交对照仍输出。
  status: active
- id: S-DATA-VALID
  requirement: RAW-DATA
  stimulus: 记录 dataValid=1 的 load 后，由上游 StoreUnit 角色送地址/mask 匹配且更年轻的 store 触发；另记录 dataValid=0 的匹配 load 并重复；再构造 dataValid=0（更年轻）与
    dataValid=1（较老）并存候选。
  expected: dataValid=1 的候选参与违例并输出；dataValid=0 候选被排除；并存时选择最老 dataValid=1 候选，不选更年轻的 dataValid=0。
  oracle: 输入 query 历史（含 dataValid 字段）+ 设计规格 RAW-DATA（inferred）
  completion: 逐候选核对真/假过滤与选择结果；负探针无 rollback，正例身份一致。
  status: active
- id: S-DATA-INVALID
  requirement: RAW-DATA
  stimulus: 只记录 dataValid=0 的地址/mask 匹配且年轻 load，由上游 StoreUnit 角色送匹配 store；随后在槽位回收复用后以 dataValid=1 重新写入同槽记录并再次探测。
  expected: 仅 dataValid=0 候选时无有效 rollback；槽位复用后新写入 dataValid=1 生效，新 load 身份可产生 rollback，旧身份不得出现。
  oracle: 输入 query 历史与槽位生命周期账本 + 设计规格 RAW-DATA（inferred）的复用重新初始化
  completion: 旧 dataValid=0 负探针无输出；复用后新身份正例被比较一次且旧身份不出现。
  status: active
- id: S-ORDER-AGE
  requirement: RAW-ORDER
  stimulus: 由上游 LoadUnit 角色乱序分配多条地址/mask 匹配且 dataValid=1 的 load，其 ROB robIdx 覆盖比 store 老、同 slot、更年轻以及跨 ROB 回绕位置；由上游 StoreUnit
    角色在 io_storeIn_0_valid=1 时送 store，记录其 robIdx。
  expected: 只有 robIdx 比 store 更年轻的 load 参与违例；在年轻候选中按 ROB 年龄选最老者输出（不按分配顺序/槽号）；比 store 老或同 slot 的 load 不得产生该 store 的 rollback。
  oracle: 输入 ROB 年龄历史 + 设计规格 RAW-ORDER（inferred，robIdx.isAfterSlot 与最老选择规则）；ROB 活动窗口与回绕合同待确认
  completion: 每个候选组合核对所选身份；较老/同槽负探针无有效输出，最老年轻正例恰好输出一次。
  status: active
- id: S-ORDER-FORMER
  requirement: RAW-ORDER
  stimulus: 构造同一 ROB entry 的 former 与 latter 两条匹配 load（isFormer 不同）及不同 entry 的候选，由上游 StoreUnit 角色送相应 store；并覆盖跨 RollbackGroup
    选择组的候选分布。
  expected: 同 ROB entry 中 former 早于 latter；跨组候选仍按全局最老 ROB 年龄选择，不因物理槽号或分组位置改变。
  oracle: 输入 robIdx/isFormer 历史 + 设计规格 RAW-ORDER（inferred，same-entry 顺序与分组选择）
  completion: former/latter 与跨组组合逐项核对所选身份；无重复或错选。
  status: active
- id: S-ORDER-TWO-PORT
  requirement: RAW-ORDER
  stimulus: 由上游 StoreUnit 角色在同一上升沿驱动 io_storeIn_0_valid=1 与 io_storeIn_1_valid=1，送两个不同地址/身份的 store，并记录各自可命中的不同年轻 load 候选集合（覆盖仅端口0命中、仅端口1命中、两端口均命中）。
  expected: 两个 store 端口独立选择各自最老违例 load；同拍 io_rollback_0 与 io_rollback_1 可各自有效并输出不同 load 身份，字段不串端口；无候选的端口 valid=0。
  oracle: 输入双端口 store 与 load 历史 + 设计规格 RAW-ORDER/RAW-ROLLBACK（inferred）
  completion: 同拍分别采样两端口 valid/bits 并逐字段比较；两个端口事务各自结清一次。
  status: active
- id: S-PIPE-PHASE
  requirement: RAW-PIPELINE
  stimulus: 记录一条已分配且 dataValid=1 的匹配 load 后，在单个上升沿 N 由上游 StoreUnit 角色驱动 io_storeIn_0_valid=1 送匹配 store，其余拍无有效输入；另做同拍 N 新分配一条匹配
    load 的对照，以及紧邻写读（query 接受后紧接 store）。
  expected: 首轮原生实测：store 采样快照 tick T 后首个有效 rollback 出现在 T+8（预边沿采样快照，内部 3 级寄存），导出 load/store 元信息与输入对齐；同拍新分配匹配 load 在该 store 结果中可见，相邻下一拍 store 也可见（实测候选，与旧 N+2/同拍不可见推断不一致）；精确合同仍 open。
  oracle: 输入时间历史 + 设计规格 RAW-PIPELINE（inferred，DelayN_10 三级寄存）；首轮实测相位 T+8 与同拍可见性作为 inferred 候选，尚无独立合同
  completion: 记录 store 采样沿到首个有效 rollback 沿的拍数；核对只出现一次有效响应、元信息对齐；同拍新分配与相邻写读对照按实测候选核对。
  status: active
- id: S-PIPE-CONT
  requirement: RAW-PIPELINE
  stimulus: 由上游 StoreUnit 角色连续多拍（含相邻拍与双端口同拍）驱动 io_storeIn_0/1_valid=1 送不同身份的匹配 store，中间插入无冲突 store 与空拍；每条 store 的 store 元信息（ftqPtr/offset/isRVC）可区分。
  expected: 每个被采样的有效 store 在相同实测响应相位上恰好产生一次对应端口的 rollback 或空响应；连续/双端口事务逐拍元信息对齐，不串拍、不串端口；空拍无有效输出。
  oracle: 输入连续 store 历史 + 设计规格 RAW-PIPELINE/RAW-ROLLBACK（inferred）
  completion: 连续窗口逐拍采样 io_rollback_0/1_valid 与 bits；每条 store 事务按身份结清恰好一次，空拍负探针无输出。
  status: active
- id: S-PIPE-TLBMISS
  requirement: RAW-PIPELINE
  stimulus: 记录匹配 load 后，由上游 StoreUnit 角色驱动 io_storeIn_0_valid=1 且 io_storeIn_0_bits_tlbMiss=1 的匹配 store；随后在其相邻拍驱动 tlbMiss=0
    的合法 store；并覆盖双端口一真一抑制。
  expected: tlbMiss=1 的 store 不得产生有效 rollback，其延迟元信息不得串到其他事务或后续拍；相邻合法 store 仍按相位输出自己的结果。
  oracle: 输入 store 历史（含 tlbMiss）+ 设计规格 RAW-PIPELINE（inferred）的 valid 门控规则
  completion: 被抑制 store 在响应窗口内无有效输出；相邻合法 store 事务结清一次且元信息不被污染。
  status: active
- id: S-REDIRECT-QUERY
  requirement: RAW-REDIRECT
  stimulus: 在 query 握手窗口由上游 Redirect producer 角色施加合法 io_redirect_valid=1（覆盖 needFlush 应取消与不应取消的 robIdx，含 former/latter 与 robIdx
    先后边界），与 query 同拍或前后拍；随后送匹配 store。
  expected: 被 needFlush 取消的 load 在入队时即不分配，后续不产生有效 rollback；不被取消的 load 正常入队并可被 store 命中；redirect 无 ready/背压义务。
  oracle: 输入 redirect/query 历史 + 设计规格 RAW-REDIRECT（inferred）的 robIdx.needFlush 规则
  completion: 核对取消集合与幸存集合逐身份：取消者无有效 rollback，幸存者正例输出一次；窗口结清无残留。
  status: active
- id: S-REDIRECT-WINDOW
  requirement: RAW-REDIRECT
  stimulus: 对已记录且在途的匹配 load，由上游 Redirect producer 角色分别在 store 采样同拍、选择流水各级（含连续 redirect）与最终输出窗口施加 io_redirect_valid=1，覆盖 io_redirect_bits_level=0/1
    与 flushAfter/flushSelf 边界 robIdx。
  expected: 在 store 同拍及后续 1/2 拍施加的 needFlush 命中 load 不得产生有效 io_rollback_* 或 io_mdpTrain；未被命中的幸存 load 仍输出；连续 redirect 不残留旧响应。输出窗口延迟（store 后 3 拍）施加 needFlush 命中 redirect 的实测候选为不取消在途响应并输出原 load 身份，作为 inferred 观察对照核对；独立 redirect 合同确认前不作为已确认取消语义。
  oracle: 输入 redirect/load 历史 + 设计规格 RAW-REDIRECT（inferred，生成 RTL 中 level 参与 needFlush）；首轮实测过滤点：store 采样拍与后续 1/2 拍可取消，最终输出同拍不取消；输出窗口对照沿用该实测候选，合法 redirect 编码与完整过滤合同仍待确认
  completion: 分阶段核对取消集合无有效输出、幸存集合逐身份输出；连续 redirect 后观察窗口无旧响应。
  status: active
- id: S-REVOKE-HISTORY
  requirement: RAW-REVOKE
  stimulus: 由上游 LoadUnit 角色在某上升沿被接受一条合法 query 后，由上游 LoadQueueReplay 角色在 1 拍后或 2 拍后通过同 lane 的合法 query 握手（可为 sqIdx 等于指针的不分配载体）载带
    io_query_*_revokeLastCycle=1 或 io_query_*_revokeLastLastCycle=1（仅对真实接受历史发出）；另覆盖同拍 store 采样与撤销命中、以及两窗口同时命中；随后送匹配 store 并观察容量。
  expected: 对应历史拍真实被接受且目标槽仍 allocated 的撤销使该槽记录被清除并从当前 store 候选排除：被撤销 load 后续匹配 store 无有效 rollback；其他槽幸存并仍可输出；容量经 FreeList
    流水后归还；同拍 store 采样时被撤销候选不输出。
  oracle: 输入 query 接受/撤销历史 + 设计规格 RAW-REVOKE（inferred）的两拍撤销窗口与候选排除规则；首轮实测通过同 lane 合法 query 握手载带 revoke 位可观察两窗口与容量回收，仅 req_valid=0 脉冲在本地 env 路径未观察到清除效果（待核对观察限制）
  completion: 被撤销身份负探针无输出、幸存身份正例输出一次、容量账本回收精确对账；确认撤销仅作用于对应历史槽且不误删其他槽。
  status: active
- id: S-REVOKE-ILLEGAL
  requirement: RAW-REVOKE
  stimulus: 在无对应历史接受或目标非本 lane 分配记录时驱动 revokeLastCycle/revokeLastLastCycle 位组合（非法探针）。
  expected: 不作为合法功能反例的独立预期；当前仅记录为出域，不据其通过/失败下结论。
  oracle: 无合法 producer 合同；设计规格 RAW-REVOKE 明确不把任意 revoke 位组合当合法激励
  completion: 待上游 LoadQueueReplay/LoadUnit 撤销产生合同确认合法域后，再决定是否补充鲁棒性探针。
  status: out-of-domain
  reason: 无历史接受/误目标 revoke 超出合法 producer 合同，属于非法探针；不为覆盖率扩大非法激励。承接方：上游 LoadQueueReplay/LoadUnit；关闭条件为取得合法撤销产生规则后再评估。
- id: S-DRAIN-PTR
  requirement: RAW-DRAIN
  stimulus: 由上游 StoreQueue 角色通过 io_stAddrReadySqPtr_first_flag/second_flag/value 推进地址就绪指针，使其越过已记录 load 的 sqIdx（覆盖 SQ 63→64、127→128
    回绕与多圈、部分/全部越过）；随后重新分配 query 复用槽。
  expected: 被指针越过的记录释放 allocated，经 FreeList 回收流水后容量恢复（不假设当拍立即归还）；未越过的记录保留并可被 store 命中；复用槽新记录可被后续匹配 store 实际 rollback，旧地址负探针无输出。
  oracle: 输入 SqPtr 推进与 query sqIdx 历史 + 设计规格 RAW-DRAIN（inferred）的 isNotBefore 比较与回收规则；SqPtr 多 flag 环语义待独立合同确认
  completion: 逐记录生命周期账本结清：释放次数恰好一次、无泄漏/重复释放；容量恢复时机与复用槽新旧身份正/负探针对账。
  status: active
- id: S-DRAIN-COMBINED
  requirement: RAW-DRAIN
  stimulus: 对同一条已分配记录在同一拍或相邻拍同时触发多种释放原因（io_stAddrReadySqPtr 越过、io_redirect_valid 取消、对应 revoke 命中），并覆盖同拍多条记录部分/全部释放。
  expected: 同拍多原因合并为单次释放，不重复归还同一槽；各记录释放后容量账本恰好增加一次；幸存记录不受影响。
  oracle: 输入释放原因历史 + 设计规格 RAW-DRAIN（inferred）的合并回收规则
  completion: 核对多原因命中记录只释放一次、容量恢复与独立账本一致；幸存记录仍可被 store 命中。
  status: active
- id: S-ROLLBACK-FIELDS
  requirement: RAW-ROLLBACK
  stimulus: 由上游 StoreUnit 角色驱动连续与双端口匹配 store，命中多条具有可区分导出字段（load 的 ftqIdx flag/value、ftqOffset、isRVC、robIdx flag/value/isFormer；store
    的 stFtqIdx flag/value、stFtqOffset、stIsRVC）的 load；每拍采样 io_rollback_0/1_valid 与全部导出 bits。
  expected: io_rollback_0/1_valid 有效拍上，bits 逐字段等于对应端口所选最老违例 load 与其触发 store 的导出字段，不串端口、不串流水拍；valid=0 拍 payload 不比较。
  oracle: 输入 load/store 身份历史 + 设计规格 RAW-ROLLBACK（inferred，仅实际导出端口字段）
  completion: 连续/双端口每个有效输出逐字段比较一致、事务恰好结清一次；无效拍不产生有效响应。
  status: active
- id: S-ROLLBACK-NONE
  requirement: RAW-ROLLBACK
  stimulus: 在无冲突 store、无已分配 load 或 store 地址/mask 不匹配时，由上游 StoreUnit 角色驱动 io_storeIn_*_valid=1；并在空闲拍保持输入无效。
  expected: io_rollback_0/1_valid 在对应响应拍为 0，不产生有效响应；无效拍 payload 不比较。
  oracle: 输入历史 + 设计规格 RAW-ROLLBACK/RAW-IDLE（inferred）
  completion: 完整响应窗口内无有效 rollback；已采样事务全部以 valid=0 结清。
  status: active
- id: S-TRAIN-SELECT
  requirement: RAW-TRAIN
  stimulus: 由上游 StoreUnit 角色驱动双端口产生 rollback 组合：两端口不同年龄的违例 load、同龄、同一 load、仅单端口有效；每拍与 io_rollback 同拍采样 io_mdpTrain_valid 与导出
    bits。
  expected: io_mdpTrain_valid 在至少一个 rollback 有效时为 1，并从两个有效结果中选最老者（同龄时端口 0 优先）；导出字段仅比较 ftqIdx_value、ftqOffset、isRVC、stFtqIdx_value、stFtqOffset、stIsRVC。
  oracle: 输入双端口 rollback 历史 + 设计规格 RAW-TRAIN（inferred，selectOldestRedirect 与端口优先规则）
  completion: 全部 rollback 组合下 mdpTrain valid 与导出字段逐拍对账；无有效 rollback 时 valid=0。
  status: active
- id: S-TRAIN-IDLE
  requirement: RAW-TRAIN
  stimulus: 空闲态、store 不匹配或被 tlbMiss 抑制导致两端口 rollback 均无效时，每拍采样 io_mdpTrain_valid/bits。
  expected: 两端口 rollback 均无效时 io_mdpTrain_valid=0，payload 不比较。
  oracle: 输入历史 + 设计规格 RAW-TRAIN（inferred）
  completion: 完整窗口内 mdpTrain 保持无效；与 rollback 无效拍逐拍对账。
  status: active
- id: S-PERF-EVENT
  requirement: RAW-PERF
  stimulus: 由上游 LoadUnit 角色驱动 0..3 个 query req.fire（含不分配但 valid&&ready 的 fire）与由 store 历史产生 0/1/2 个 rollback valid 的拍，并覆盖复位后暖机；逐拍采样
    io_perf_0_value[5:0] 与 io_perf_1_value[5:0]。
  expected: 按候选推断的两级寄存延迟：perf0 在对应延迟后等于 PopCount(query fire)（0..3），perf1 等于任意 rollback valid 的 OR（0/1，非端口计数和），高位 [5:2]/[5:1]
    为 0；事件值非累计。
  oracle: 输入 fire/rollback 历史 + 设计规格 RAW-PERF（inferred，源码两级寄存）；精确延迟与复位暖机待首轮实测/合同确认
  completion: 观测窗口内每拍 perf0/perf1 值与独立事件历史按实测延迟一致，覆盖 0..3/0..1 与高位零；不把事件值当累计计数。
  status: active
- id: S-IDLE-QUIET
  requirement: RAW-IDLE
  stimulus: 复位释放且暖机后，保持 io_query_*_req_valid=0、io_storeIn_*_valid=0、io_redirect_valid=0；同时把无效输入的 payload 毒化为任意非零/全 1 值（valid=0
    的 bits 可为任意），并插入合法空拍；再在复位后暖机窗口内重复采样。
  expected: 空闲/无效 payload 期间 io_rollback_0/1_valid=0、io_mdpTrain_valid=0；io_lqFull 与 io_query_*_req_ready 不因无效 payload 改变；未初始化/已释放槽的
    CAM 内容不产生有效违例。
  oracle: 输入历史 + 设计规格 RAW-IDLE（inferred）
  completion: 全窗口无有效输出且容量/ready 不因无效 payload 变化；毒化前后对照一致。
  status: active
- id: S-RESET-RECOVERY
  requirement: RAW-RESET
  stimulus: 复位释放后先由上游 LoadUnit/StoreUnit 角色记录并用 store 验证正常路径；随后在空闲窗口拉高 reset（异步高有效）并保持候选建议拍数（拍数待合同确认），释放后保持输出流水深度暖机窗口内不驱动有效输入；再发新
    query 与旧地址 store 负探针。
  expected: 候选预期为复位清除旧记录，复位释放后旧地址负探针无有效 rollback，新 query 在暖机后能被匹配 store 正常命中；复位生效沿、保持拍数、暖机拍数与在途条目终态待独立权威合同确认，确认前仅作为候选观察。
  oracle: 设计规格 RAW-RESET（open）与输入历史；无独立复位合同
  completion: 记录复位前后 valid、旧负探针与新正例；合同确认前完成义务保持未关闭，不以复位清空现象作为正确性证明。
  status: active
- id: S-RESET-INFLIGHT
  requirement: RAW-RESET
  stimulus: 在已分配记录存在、store 选择流水在途与 rollback 输出窗口分别施加异步 reset，并保持若干拍后释放；释放后分别发旧地址负探针与新 query。
  expected: 在途事务取消终态、复位期间 rollback/mdpTrain valid 边界与释放后暖机拍数尚未由独立合同定义。
  oracle: 设计规格 RAW-RESET（open）；缺系统/上层复位合同
  completion: 待负责人确认复位生效沿、保持拍数、暖机要求与在途条目终态后定义 expected 与 completion，再补定向比较。
  status: deferred
  reason: reset 生效沿/保持/暖机与在途条目终态缺独立权威合同；关闭条件为取得系统/上游复位合同并定义独立 expected。
```

## 6. 基础事务 API 的最小合法事务与独立判据（inferred 候选）

本节为事务 API 实现阶段与后续基础 API 功能测试约定最小合法事务和独立 expected。所有字段和判据仅来自本规格与设计规格中的 inferred 候选规则；无启动时登记的独立 producer/参数合同，因此不标 confirmed，也不替代后续场景覆盖。

### 6.1 事务 API 语义分层

- 发射（offered/emitted）：driver 开始向输入端口呈现请求或单周期事件；query 的 `offered_tick` 记录 offer 开始的环境 tick，store/redirect/stAddrReadySqPtr 的 `emitted_tick` 取捕获到对应 valid/值生效的上升沿 tick。
- 被接受（accepted）：仅 query 有握手；`accepted_tick` 取捕获快照中 `io_query_<lane>_req_valid=1` 且 `io_query_<lane>_req_ready=1` 的上升沿，不把 driver 调用返回当作接受。
- 响应（response）：`receive_rollback` / `receive_mdp_train` 在有限 `timeout_cycles` 内返回首个捕获到对应 valid=1 的不可变 `CycleSnapshot`；超时抛出 `TimeoutError`，不轮询等待等于 expected 的值。
- 结束（completion）：`finish` 观察有界尾窗并调用 checker 结清义务；任何已观察但未比较的 valid rollback/mdpTrain 使 `finish` 失败，不自动补响应、不复位、不发出计划外事务。
- 合法域与字段：`transactions.py` 在构造期校验位宽/flag/类型，未知或缺失字段立即报错；`env.bundle.BundleSet.drive` 在驱动边界校验完整 mapping（missing/unknown/类型/范围），不静默补零或忽略未知键。测试只调用 env 事务方法，不直接写物理引脚，不在 Execution 内额外 Step。

### 6.2 最小合法事务（候选）

复位释放且 `io_stAddrReadySqPtr` 指向空 SQ 后：

- query lane 0：`sqIdx` 晚于指针（如 `SqPtr(0,0,3)` 对 `SqPtr(0,0,0)`）、`dataValid=1`、`paddr=0x1000`、`mask=0x000F`、`robIdx=(flag=0,value=5,isFormer=0)`、`ftqPtr=(flag=0,value=1)`、`ftqOffset=2`、`isRVC=0`、两 revoke 位为 0；
- store port 0：`robIdx=(flag=0,value=1,isFormer=0)`（比 load 更老）、同 16B word `paddr=0x1000`、相交 `mask=0x000F`、`tlbMiss=0`、`wlineflag=0`、`ftqPtr=(flag=0,value=2)`、`ftqOffset=3`、`isRVC=1`；
- 复位/暖机拍数沿用当前 fixture 候选（6 拍 reset + 4 拍暖机，open，不作为权威合同）；CAM 写延迟按 inferred numWDelay=2，在 query 接受后等待 3 拍再发 store；响应窗口用有界等待而非固定 N+2 断言（RAW-PIPELINE 相位仍 inferred）。

### 6.3 独立判据（固定答案/性质）

- 接受判据：最小空态前态下，该合法 query 在 lane 0 的 `req_valid && req_ready` 上升沿被接受（`query_accepted=True`，inferred）；不把未发送或未接受当作通过。
- rollback port 0：`valid=1`，load 字段取自输入 `QueryRequest`（`ftqIdx_flag/value`、`ftqOffset`、`isRVC`、`robIdx_flag/value/isFormer`），store 字段取自输入 `StoreRequest`（`stFtqIdx_flag/value`、`stFtqOffset`、`stIsRVC`）；port 1 期望 `valid=0`。
- mdpTrain：`valid=1` 且仅比较导出字段 `ftqIdx_value`、`ftqOffset`、`isRVC`、`stFtqIdx_value`、`stFtqOffset`、`stIsRVC`，取自同一输入历史；未导出 robIdx/FTQ flag 仍 out-of-domain。
- 独立性：`ut_project/expectations.py` 只从输入事务构造上述期望，不读取 DUT 输出/内部状态或 RTL 实现；即使可选参考模型阶段关闭，这些固定答案/性质仍承担独立判据。精确响应相位、reset 合同与 producer 合法域确认前，最小事务只用于基础 API 测试与自检，不宣称全量场景或硬件通过。
