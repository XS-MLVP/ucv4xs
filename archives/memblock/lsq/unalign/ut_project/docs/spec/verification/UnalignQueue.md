
# UnalignQueue 验证规格

## 1. 范围、来源与依据状态

本验证规格承接 ut_project/docs/spec/design/UnalignQueue.md 的 11 个功能行为族与 13 条 requirements，并把它们落实为硬件事务场景、独立输入历史账本、完成义务和残余范围。DUT 是跨页 store 第二物理页地址的两槽暂存与恢复块，不是普通数据 FIFO；端口、位宽与协议语义以设计规格第 2 节为准。

本工程 document_mode=derive，启动捕获输入清单 ut_project/results/input_inventory.json 的 documents={}，没有启动时已提供且未变化的独立设计要求文件。因此设计规格中的 11 条功能行为族要求均为 inferred，UQ-EXIT-SCOPE 与 UQ-SOURCE-VERSION 为 open。下方场景的 expected 与 oracle 按候选规格 UnalignQueue/design__unalign-queue.md 第 1–4 节、UnalignQueue/design__README.md 及设计规格的独立输入历史账本建立，不冒充 confirmed 独立正确性证明；取得启动时捕获且设计负责人确认的接口规格前，整体结论仍保留依据残余。

未执行场景在矩阵中保持 planned（计划，不是 PASS），不填写尚未执行的 pass/fail；实际结果由后续实现与同轮运行回执给出。基础 API 契约实现阶段只验证接口语义与最小合法事务独立判据（2.3 节），不把 API 契约测试当作功能场景 PASS。

## 2. 硬件事务、采样相位与合法域

### 2.1 生产者、消费者与检查沿

- STA 请求生产者：在 fromStaS1[0..1] 驱动 valid、bits.sqIdx（first_flag、second_flag、value[5:0]）和 bits.paddr[47:0]。只有在上升沿前稳定采样到 fromStaS1[i].valid && fromStaS1[i].ready 时，该请求才在上升沿被接受；ready 是组合输出，来自旧占用、当前完整 SQ 比较和当前 redirect.valid，不虚构为寄存脉冲。
- SQ 指针生产者：持续驱动 fromSQ.addrReadyPtr 的完整 SqPtr（first_flag、second_flag、value[5:0]），它只是被动比较输入，无握手。
- 恢复控制生产者：以 ValidIO 驱动 redirect.valid 与完整 SqPtr（redirect.first_flag、redirect.second_flag、redirect.value[5:0]）。redirect 无 ready，不虚构反压义务；redirect.valid=1 是当拍事件：组合阻断两路 fromStaS1.ready，并在该拍上升沿按 SqPtr.needFlush（isNotBefore，等于 cutoff 也取消）更新取消状态；不要求当拍 toDeqModule.valid 组合归零。
- DeqModule 消费者：驱动 toDeqModule.ready 背压。只有在上升沿前稳定采样到 toDeqModule.valid && toDeqModule.ready 时才算真实 head 消费一次；toDeqModule.bits.paddr[47:0] 与 bits.sqIdx 三字段在该握手沿比较。
- ForwardModule 观察端：无握手，逐拍观察 forwardValid[0..1] 与 forwardEntries[0..1]；仅在对应 forwardValid=1 时比较其 paddr[47:0] 与 sqIdx 三字段。清除在消费/取消/reset 的上升沿后生效，沿前快照仍属旧分配状态。
- 系统/测试驱动：reset 为异步高有效，清除 allocated 与指针状态并中止全部旧 UID；entry payload 寄存器不复位，未分配/已取消槽内容不定义。reset 不记为 Deq 消费，未接受的 attempt 不计所有权。

### 2.2 合法输入域与禁止副作用

- 接受输入必须 one-hot：两路可同时 valid 且 SQ 不同，只有与 fromSQ.addrReadyPtr 完整 SQ 相等且 !full && !redirect.valid 的一路接受；同拍两路同 SQ 且都匹配属于非法输入域，由适配/入口静态拒绝，不作正常功能反例。
- 新请求按完整 SQ 程序顺序推进，不对仍活跃 SQ 重复分配；跨页 store 之间允许普通 store 间隙；活跃/redirect 年龄域不得跨半圈 128 的歧义边界。
- redirect 不得取消已提交 head（DeqModule committed 前缀合法域）；当在途条目均未提交（committed 前缀为空）时，cutoff 等于或早于最老未提交条目可取消全部未提交项（含两项在途 cancel_count=2）；消费同拍被取消 head 仍属非法组合；合法同拍组合是消费幸存 head 并取消年轻后缀。
- 满池由 !full 门控：即使同拍 head 被消费也不接受新请求；空池无组合直通。两项容量、full/empty 无直接端口，只能由公开 fromStaS1.ready、toDeqModule.valid、forwardValid 与独立账本间接证明，不读取 DUT 内部 allocated、enqPtr、deqPtr 作为 oracle。
- 禁止副作用：无重复消费、无额外有效响应、无丢失/乱序、无旧身份在消费/取消/reset 后以有效 head 或 forwardValid=1 出现、无效输出低 12 位恒 0 且输入 offset 不泄漏、reset 不计为消费、取消项必须与消费分账。
- 观察精度：paddr 高 36 位保存为 paddr[47:12]，有效输出低 12 位必须为 0；sqIdx 按三字段完整身份比较；top 无 full/empty 端口与 debugRobIdx 字段；未分配/已取消槽 forwardEntries 不比较；IWL-UQ-SECOND-PAGE 整核可见性不由本层证明。

### 2.3 最小合法事务、API 四阶段与独立判据

后续基础 API 测试只通过 `ut_project/env/__init__.py` 的事务 API 驱动 DUT，不直接读写物理引脚，也不额外调用 `Step`；最小合法事务与独立 expected 按本节执行（来源：本规格 2.1/2.2 与设计规格第 2、4 节，均为 inferred）。

- 前态：`await env.reset()` 产生一次异步高有效复位上升沿，中止全部旧 UID 且不记为 Deq 消费；随后 `await env.set_deq_ready(False)`、`await env.set_addr_ready_ptr(SqPtr(0, 0, 1))`。
- 最小合法请求：`await env.offer(uid=1, lane=0, sq=SqPtr(0, 0, 1), paddr=0x12345ABC)`；输入 paddr 带非零页号 0x12345 与非零低 12 位 offset 0xABC，另一路 valid=0。
- 驱动与采样相位：唯一驱动在 falling-stable 相位写入全部输入并 `refresh_comb()`；`SamplingMonitor` 在下一上升沿前的 `DriveStable` 快照同步读取所有通道与旧状态；接受/消费/取消/reset 均在对应上升沿按同一快照记入独立账本。
- 阶段一（请求发射）：`offer()`/`attempt()`/`dual_attempt()` 提交一笔或多笔合法输入意图；发射意图本身不等于 DUT 接受，`attempt()` 返回带 `accepted`/`accepted_cycle`/`cycles` 的观察结果，`dual_attempt()` 分别返回两路结果。
- 阶段二（实际接受）：只有上升沿前快照中 `fromStaS1[i].valid && fromStaS1[i].ready` 为真才在该上升沿被接受；`offer()` 返回 `accepted=True` 与 `accepted_cycle`（实际接受沿），超时抛 `EnvTimeoutError` 且不虚构接受。
- 阶段三（首个有效响应）：令 `await env.set_deq_ready(True)` 后，上升沿前快照中 `toDeqModule.valid && toDeqModule.ready` 的首个 head 消费沿即首个有效响应；`await env.wait_consume(timeout_cycles=...)` 在该合同沿返回 `ConsumeRecord`，含实际观察字段 `observed_paddr`/`observed_sq` 与身份/时序 `uid`/`slot`/`cycle`（另含输入历史推导的 `paddr`/`sq`）。测试在该合同沿直接比较字段，不得“轮询到等于 expected 才读”。
- 独立 expected（inferred，由输入历史与公开规则推导，不读取 DUT 内部 allocated/enqPtr/deqPtr，不把实际输出当答案）：首个消费沿 `cycle == accepted_cycle + 1`；`observed_paddr == {输入 paddr[47:12], 12'b0} == 0x12345000` 且低 12 位恒 0；`observed_sq` 三字段等于 `SqPtr(0, 0, 1)`；`slot == 0`（接受序号 mod 2）；`finish` 汇总 `accepted=1, consumed=1, cancelled=0, reset_aborted=0, pending_cancel_uids=(), active_uids=()`。
- 阶段四（完成/结清）：`finish(timeout_cycles=..., observe_cycles=...)` 在有限观察窗口内等待独立账本全部结清（含取消项同物理槽后续新 UID 真实消费见证），超时抛 `EnvTimeoutError`/`AssertionError` 并保留 `active_uids`/`pending_cancel_uids`；不得自动复位、补响应或清除未结清义务。`reset()` 返回 `aborted_uids`/`occupancy_before`，`redirect()` 返回 `cancel_uids`/`consumed_uids`/`cancel_count`。
- API 边界校验：事务构造器与 env API 在驱动前拒绝未知字段或缺失必填字段（`TypeError`）、非法域值（`ValueError`：lane 非 0/1、SqPtr 标志非 0/1 或 value 越 6 位、paddr 越 48 位、cycles/timeout 非正、observe_cycles 负）和非法合法域组合（`IllegalStimulusError`：重复已接受 UID、同拍双路同 SQ、会接受的重复活跃 SQ、redirect 取消 committed head、修改使能路 payload）；不静默补 0、不截断非整数输入。`redirect()` 可在同一拍携带两路合法 `LaneSample` valid 请求以验证 redirect 拍 ready=0 阻断且不接受；默认 `head_committed=True` 拒绝取消已提交 head，只有显式 `head_committed=False` 声明 committed 前缀为空时才允许取消未提交的最老条目（用于合法 cancel_count=2 场景）。
- 上述真实 DUT 接口契约节点使用 `@pytest.mark.api`，纯构造器校验使用 `@pytest.mark.selftest`/`@pytest.mark.envcheck`；它们只证明接口语义与最小合法事务的独立判据，不替代第 8 节场景模板，也不声称任何功能场景 PASS。

## 3. 类别 × 结果域矩阵

下表按事务/历史类别列出适用结果域；planned 仅表示已规划场景，不是 PASS。na 与 out-of-domain 写依据和承接，未分类项在 YAML 场景清单中单列。

| 类别 | 接受并正常消费 | 门控拒绝/阻断 | 背压/禁用保持 | 恢复取消 | 复位中止 | 槽位复用新身份 | 无义务/不适用 | 域外/未证明 |
|---|---|---|---|---|---|---|---|---|
| 复位历史 UQ-RESET | planned: S-RESET-EMPTY | na: 释放后 ready 由入口场景按公式覆盖 | planned: S-RESET-INFLIGHT | na: 与 redirect 事件分开由 UQ-REDIRECT 覆盖 | planned: S-RESET-EMPTY, S-RESET-INFLIGHT | planned: S-RESET-EMPTY 复用空槽新 UID | na: S-UNALLOCATED-NA 未分配 payload 不比较 | na: 无额外域外义务 |
| 入口门控与身份 UQ-ADMIT | planned: S-ADMIT-MATCH, S-ADMIT-SQ-IDENTITY-256 | planned: S-ADMIT-MISMATCH, S-ADMIT-DUAL-DIFF-SQ | na: 无背压响应域 | na: 由 UQ-REDIRECT 覆盖 | na: 由 UQ-RESET 覆盖 | na: 由 UQ-REUSE 覆盖 | na: 禁用 payload 由 UQ-IDLE 覆盖 | out-of-domain: S-EXCLUDED-ADMIT |
| 容量与占用 UQ-CAPACITY | planned: S-CAP-FILL-FULL, S-CAP-EMPTY-NO-BYPASS | planned: S-CAP-FILL-FULL, S-CAP-FULL-CONSUME-SAME-CYCLE | planned: S-HOLD-BACKPRESSURE | na: 由 UQ-REDIRECT 覆盖 | na: 由 UQ-RESET 覆盖 | na: 由 UQ-REUSE 覆盖 | na: 无直接 full/empty 端口，由公开输出间接证明 | na: 无额外域外义务 |
| 页号保存 UQ-PAGE | planned: S-PAGE-WALK, S-PAGE-TWO-SLOT | na: 非门控类别 | planned: S-HOLD-BACKPRESSURE | na: 由 UQ-REDIRECT 覆盖 | na: 由 UQ-RESET 覆盖 | planned: S-REUSE-AFTER-CONSUME | na: S-UNALLOCATED-NA | out-of-domain: S-UPPER-SECOND-PAGE 整核可见性 |
| 顺序与回绕 UQ-ORDER | planned: S-ORDER-SPARSE, S-ORDER-WRAP | na: 非门控类别 | planned: S-ORDER-SPARSE 含背压恢复 | na: 由 UQ-REDIRECT 覆盖 | na: 由 UQ-RESET 覆盖 | planned: S-ORDER-WRAP 槽位轮换 | na: 无未分配 payload 义务 | na: 无额外域外义务 |
| 前递可见性 UQ-FORWARD | planned: S-FORWARD-ACTIVE | na: 非门控类别 | planned: S-HOLD-BACKPRESSURE | planned: S-FORWARD-CLEAR, S-REDIRECT-PREFIX-SUFFIX | planned: S-FORWARD-CLEAR, S-RESET-INFLIGHT | planned: S-FORWARD-CLEAR, S-REUSE-AFTER-CANCEL | na: S-UNALLOCATED-NA | out-of-domain: S-UPPER-SECOND-PAGE |
| 背压保持 UQ-HOLD | planned: S-HOLD-BACKPRESSURE | na: 非门控类别 | planned: S-HOLD-BACKPRESSURE | na: 由 UQ-REDIRECT 覆盖 | na: 由 UQ-RESET 覆盖 | na: 由 UQ-REUSE 覆盖 | na: 禁用 payload 由 S-HOLD-BACKPRESSURE 与 UQ-IDLE 覆盖 | na: 无额外域外义务 |
| 恢复取消 UQ-REDIRECT | planned: S-REDIRECT-CONSUME-WITH-CANCEL | planned: S-REDIRECT-ZERO-AND-BLOCK | na: 非背压类别 | planned: S-REDIRECT-EQUAL-CUTOFF, S-REDIRECT-PREFIX-SUFFIX, S-REDIRECT-CONSECUTIVE, S-REDIRECT-SQ-FLAGS-WRAP | na: 由 UQ-RESET 覆盖 | planned: S-REUSE-AFTER-CANCEL | na: 取消 0 项由 S-REDIRECT-ZERO-AND-BLOCK 覆盖 | out-of-domain: S-EXCLUDED-REDIRECT-COMMITTED |
| 槽位复用 UQ-REUSE | planned: S-REUSE-AFTER-CONSUME, S-REUSE-SAME-PAGE | na: 非门控类别 | na: 由 UQ-HOLD 覆盖 | planned: S-REUSE-AFTER-CANCEL | na: 由 UQ-RESET 覆盖 | planned: S-REUSE-AFTER-CONSUME, S-REUSE-AFTER-CANCEL | na: 无未分配 payload 义务 | na: 无额外域外义务 |
| 空闲与未分配 UQ-IDLE | planned: S-IDLE-DISABLED-PAYLOAD 旧条目消费 | planned: S-IDLE-EMPTY | planned: S-IDLE-DISABLED-PAYLOAD | na: 由 UQ-REDIRECT 覆盖 | na: 由 UQ-RESET 覆盖 | na: 由 UQ-REUSE 覆盖 | planned: S-IDLE-EMPTY, S-UNALLOCATED-NA | na: debugRobIdx 无端口，属上层调试/验收 |
| 并发混合 UQ-CONCURRENT | planned: S-CONCURRENT-RANDOM | planned: S-CONCURRENT-RANDOM 满池/不匹配阻断 | planned: S-CONCURRENT-RANDOM 背压 | planned: S-CONCURRENT-RANDOM 合法恢复 | planned: S-CONCURRENT-RANDOM 不含 reset，reset 由 UQ-RESET 定向覆盖 | planned: S-CONCURRENT-RANDOM 多轮回绕 | na: 禁用 payload 变化由 UQ-IDLE 覆盖 | out-of-domain: S-UPPER-SECOND-PAGE |
| 交付与基线范围 UQ-EXIT-SCOPE, UQ-SOURCE-VERSION | na: 非 DUT 事务 | na: 非 DUT 事务 | na: 非 DUT 事务 | na: 非 DUT 事务 | na: 非 DUT 事务 | na: 非 DUT 事务 | na: 非 DUT 事务 | gap: S-EXIT-SCOPE, S-SOURCE-VERSION |

## 4. 抽样策略与未展开空间

- 完整 SQ 身份空间为 8 位（first_flag×second_flag×value[5:0] 共 256 编码），可定向遍历：S-ADMIT-SQ-IDENTITY-256 对全部 256 匹配编码各接受并消费一次，并对字段扰动负例抽样；不按 value 单独等价。
- 36 位页号空间用 walking-1、walking-0、全 0/全 1 边界与多组低 12 位 offset 定向覆盖，配合双槽同时占用与不同页号样本；不展开 2^36 全空间。
- redirect 按 SQ 四圈环形身份的等价类定向：first_flag/second_flag 翻转、value 在 0/63 与等/较老/较年轻 cutoff 边界、0/1/2 项在途、连续恢复和同拍消费组合；合法年龄域限制在半圈 128 内，不展开全部 256×历史笛卡尔积。
- 并发场景以大空间固定种子约束随机补高维组合，不替代上述定向边界；合法单 hot、背压、恢复与多轮回绕由 S-CONCURRENT-RANDOM 覆盖，失败保留原始节点与归因。
- 不适用与域外项保持单列（S-EXCLUDED-ADMIT、S-EXCLUDED-REDIRECT-COMMITTED、S-UPPER-SECOND-PAGE、S-UNALLOCATED-NA），不为追覆盖率扩大非法激励或删除难验行为。

## 5. 独立判据、观察点与完成义务

独立 oracle 来源与适用范围如下；所有来源均为 inferred 或 open，未达 confirmed：

| 判据 | 来源与适用范围 | 身份/粒度 | 代表性错误算法（应被区分） | 待确认 |
|---|---|---|---|---|
| 入口完整 SQ 匹配 | 候选规格 #2/#4；本轮设计规格 UQ-ADMIT | 8 位三字段完整相等，不按 value | 只看 value 或任一字段；把 Mux1H 当多请求仲裁 | 外部启动捕获接口合同 |
| 容量与门控 | 候选规格 #2/#4；UQ-CAPACITY | 旧占用 2 槽，!full 门控 | 满池同拍消费偷接；空池组合直通 | 独立容量合同 |
| 页号保存 | 候选规格 #1/#4；UQ-PAGE | paddr[47:12] 36 位，输出补 12 位 0 | 保存/输出低 12 位 offset 或高位截断 | PAddrBits/offset 接口规格 |
| 顺序与槽位归属 | 候选规格 #4；UQ-ORDER/UQ-FORWARD/UQ-REUSE | UID 接受顺序；槽位=接受序号 mod 2 与 tail 回退 | 按物理槽号排序；取消后不回退 tail | 独立槽位回绕合同 |
| 取消分类 | 候选规格 #1/#2/#4；UQ-REDIRECT | 完整 SqPtr 四圈与 isNotBefore | 按 value 比较；漏等 cutoff；取消较老前缀 | 独立 needFlush 合同 |
| 复位中止 | 候选规格 #2/#4；UQ-RESET | 全部旧 UID 中止，不计消费 | 把 reset 当消费；reset 后旧身份重现 | 复位生效与 payload 合同 |
| 背压与禁用输入 | 候选规格 #2/#4；UQ-HOLD/UQ-IDLE | 成交边沿前快照；无效槽不比较 | 背压改变 head；禁用 payload 生成新条目 | 独立背压/空闲合同 |
| 并发守恒 | 候选规格 #4；UQ-CONCURRENT | 逐拍接受=消费+取消(+reset 中止) | 覆盖命中或退出码当正确性；漏账不守恒 | 公平消费/有限窗口约定 |

- 观察点：DriveStable 在上升沿前读取组合 fromStaS1[0..1].ready、toDeqModule.valid、forwardValid[0..1] 与旧状态 bits/forwardEntries；RisingEdge 以 fromStaS1[i].valid && fromStaS1[i].ready 记接受，以 toDeqModule.valid && toDeqModule.ready 记消费，以 redirect.valid 记取消，以 reset 记中止；同一拍各通道使用同一快照。
- 独立账本只由输入历史与公开输出推算，不读取 DUT allocated/enqPtr/deqPtr；有效 head 与 forwardValid=1 的 paddr[47:0] 必须等于 {输入 paddr[47:12], 12'b0}；三字段 sqIdx 逐项比较。
- 完成义务：有限观察窗口内全部已接受 UID 结清（消费、取消或 reset 中止）；取消项须等待同物理槽后续新 UID 真实输出并消费的见证；reset 后旧 UID 不得再出现；禁止重复消费、额外有效响应与旧身份公开。
- 实现位置：独立输入历史参考模型在 `ut_project/env/model.py`，逐拍 checker/观察器在 `ut_project/env/checker.py`，事务 API 与 fixture 生命周期在 `ut_project/env/__init__.py` 与根 `conftest.py`，端口/所有权在 `ut_project/env/bundle.py`，唯一驱动在 `ut_project/env/driver.py`，功能覆盖组在 `ut_project/coverage.py`（按实际观察且已比较事件计数）。基础 API 契约节点在 `ut_project/tests/test_api_contract.py`（`@pytest.mark.api`/`selftest`）；第 8 节 active 功能场景仍为 planned，待后续测试阶段在 `ut_project/tests/` 中以 `@pytest.mark.scenario(<场景 id>)` 实现。覆盖 bin 按入口匹配/拒绝、容量满池/阻塞、页号高位/offset、forward 有效/清除、背压稳定、redirect 等 cutoff/较老/较年轻/输入阻断、复用同页/不同页、reset 中止及并发组合分组，不以 bin 命中或标签代替正确性。

## 6. 需求与场景承接清单

| Requirement | Design checkpoint | 承接场景（active/deferred/out-of-domain） |
|---|---|---|
| UQ-RESET | C-RESET | S-RESET-EMPTY, S-RESET-INFLIGHT |
| UQ-ADMIT | C-ADMIT | S-ADMIT-MATCH, S-ADMIT-MISMATCH, S-ADMIT-DUAL-DIFF-SQ, S-ADMIT-SQ-IDENTITY-256；域外 S-EXCLUDED-ADMIT |
| UQ-CAPACITY | C-CAPACITY | S-CAP-FILL-FULL, S-CAP-FULL-CONSUME-SAME-CYCLE, S-CAP-EMPTY-NO-BYPASS |
| UQ-ORDER | C-ORDER | S-ORDER-SPARSE, S-ORDER-WRAP |
| UQ-PAGE | C-PAGE | S-PAGE-WALK, S-PAGE-TWO-SLOT |
| UQ-FORWARD | C-FORWARD | S-FORWARD-ACTIVE, S-FORWARD-CLEAR；域外 S-UPPER-SECOND-PAGE |
| UQ-HOLD | C-HOLD | S-HOLD-BACKPRESSURE |
| UQ-REDIRECT | C-REDIRECT | S-REDIRECT-ZERO-AND-BLOCK, S-REDIRECT-EQUAL-CUTOFF, S-REDIRECT-PREFIX-SUFFIX, S-REDIRECT-CONSUME-WITH-CANCEL, S-REDIRECT-SQ-FLAGS-WRAP, S-REDIRECT-CONSECUTIVE；域外 S-EXCLUDED-REDIRECT-COMMITTED |
| UQ-REUSE | C-REUSE | S-REUSE-AFTER-CONSUME, S-REUSE-AFTER-CANCEL, S-REUSE-SAME-PAGE |
| UQ-IDLE | C-IDLE | S-IDLE-EMPTY, S-IDLE-DISABLED-PAYLOAD；不适用 S-UNALLOCATED-NA |
| UQ-CONCURRENT | C-CONCURRENT | S-CONCURRENT-RANDOM |
| UQ-EXIT-SCOPE | C-EXIT-SCOPE | S-EXIT-SCOPE（deferred/gap） |
| UQ-SOURCE-VERSION | C-SOURCE-VERSION | S-SOURCE-VERSION（deferred/gap） |

## 7. 退出与残余

- active 场景应在后续阶段实现并以当前签名真实运行核对，未执行前保持 planned，不写 pass/fail。
- 残余一：全部要求与场景 oracle 仍为 inferred，缺启动时捕获且未变化的独立接口/设计规格；需用户/设计负责人提供后重启确认，当前不得把候选合同当 confirmed 独立正确性证明。
- 残余二：UQ-EXIT-SCOPE 缺用户对交付验收口径的确认，UQ-SOURCE-VERSION 缺目标基线与文档 owner 权威性确认；两者保持 deferred/gap，非仿真可闭合，不自行豁免。
- 残余三：S-EXCLUDED-ADMIT、S-EXCLUDED-REDIRECT-COMMITTED 属非法输入域，由上游生产者/适配入口拒绝，不作功能反例；S-UPPER-SECOND-PAGE 属上层 ForwardModule/DeqModule 与整核可见性未证明；S-UNALLOCATED-NA 未分配/已取消槽 payload 不定义、不比较。debugRobIdx 无导出端口属上层调试/验收。
- 本规格不声称任何场景已执行或通过；最终结论须由后续同轮运行、覆盖审阅与残余清单共同给出。

## 8. 场景与行为矩阵

```yaml
kind: verification
dut: UnalignQueue
behavior_matrix:
  - scenario: S-RESET-EMPTY
    outcome: "空状态复位后旧 UID 不出现，新 UID 正常接受并消费"
    status: planned
  - scenario: S-RESET-INFLIGHT
    outcome: "在途/背压/回绕状态 reset 中止全部旧 UID，不计为消费"
    status: planned
  - scenario: S-ADMIT-MATCH
    outcome: "完整 SQ 匹配的一路入口接受并完成消费"
    status: planned
  - scenario: S-ADMIT-MISMATCH
    outcome: "first_flag/second_flag/value 任一不匹配的请求被 ready=0 拒绝"
    status: planned
  - scenario: S-ADMIT-DUAL-DIFF-SQ
    outcome: "双路 valid 不同 SQ 时仅匹配 addrReadyPtr 的一路被接受"
    status: planned
  - scenario: S-ADMIT-SQ-IDENTITY-256
    outcome: "256 种完整 SqPtr 编码的匹配/不匹配身份判定"
    status: planned
  - scenario: S-CAP-FILL-FULL
    outcome: "两项容量、满池阻塞与消费后恢复接受"
    status: planned
  - scenario: S-CAP-FULL-CONSUME-SAME-CYCLE
    outcome: "满池同拍消费不偷接新请求，下一拍恢复接受"
    status: planned
  - scenario: S-CAP-EMPTY-NO-BYPASS
    outcome: "空池无组合直通，接受后下一拍才出现 head"
    status: planned
  - scenario: S-ORDER-SPARSE
    outcome: "稀疏 SQ 间隙下按接受顺序逐项消费"
    status: planned
  - scenario: S-ORDER-WRAP
    outcome: "双物理槽多轮回绕下保持 SQ 程序顺序"
    status: planned
  - scenario: S-PAGE-WALK
    outcome: "36 位页号 walking-1/0 完整保存且低 12 位恒 0，offset 不泄漏"
    status: planned
  - scenario: S-PAGE-TWO-SLOT
    outcome: "双槽同时公开各自页号与身份不串槽"
    status: planned
  - scenario: S-FORWARD-ACTIVE
    outcome: "活跃未消费槽按独立归属公开 forwardValid 与字段"
    status: planned
  - scenario: S-FORWARD-CLEAR
    outcome: "消费/取消/reset 沿后清除 forwardValid，旧身份不再公开"
    status: planned
  - scenario: S-HOLD-BACKPRESSURE
    outcome: "toDeqModule.ready=0 期间 head 与 forward 保持稳定且释放后只消费一次"
    status: planned
  - scenario: S-IDLE-EMPTY
    outcome: "空/空闲时 ready 精确且无 head/forward 输出义务"
    status: planned
  - scenario: S-IDLE-DISABLED-PAYLOAD
    outcome: "禁用输入 payload 变化不影响旧条目与 forwardValid"
    status: planned
  - scenario: S-REDIRECT-ZERO-AND-BLOCK
    outcome: "redirect 拍两路 ready=0 阻断输入，零取消账本正确"
    status: planned
  - scenario: S-REDIRECT-EQUAL-CUTOFF
    outcome: "等 cutoff 取消（isNotBefore）且较老前缀幸存"
    status: planned
  - scenario: S-REDIRECT-PREFIX-SUFFIX
    outcome: "较老前缀幸存、年轻后缀取消并 tail 回退"
    status: planned
  - scenario: S-REDIRECT-CONSUME-WITH-CANCEL
    outcome: "同拍消费幸存 head 并取消年轻后缀，互不混淆"
    status: planned
  - scenario: S-REDIRECT-SQ-FLAGS-WRAP
    outcome: "跨四圈 SQ flag/value 边界的取消分类"
    status: planned
  - scenario: S-REDIRECT-CONSECUTIVE
    outcome: "连续恢复的逐次取消/幸存与后接新 UID"
    status: planned
  - scenario: S-REUSE-AFTER-CONSUME
    outcome: "消费后同槽新 UID 公开新身份并完成"
    status: planned
  - scenario: S-REUSE-AFTER-CANCEL
    outcome: "取消/tail 回退后同槽新 UID 真实消费见证"
    status: planned
  - scenario: S-REUSE-SAME-PAGE
    outcome: "同页不同完整 SQ 身份复用不串旧 sqIdx"
    status: planned
  - scenario: S-CONCURRENT-RANDOM
    outcome: "固定种子合法单 hot/背压/恢复组合逐拍守恒并排空"
    status: planned
  - scenario: S-EXCLUDED-ADMIT
    outcome: "同 SQ 双 valid 均匹配、重复活跃 SQ、半圈年龄越界等非法输入域"
    status: out-of-domain
    reason: "合法输入域外，生产者/适配入口静态拒绝，不作为正常功能反例；承接方为 STA/SQ 生产者与适配层。"
  - scenario: S-EXCLUDED-REDIRECT-COMMITTED
    outcome: "redirect 取消已提交 head 或消费同拍被取消 head"
    status: out-of-domain
    reason: "DeqModule committed 前缀合法域外，恢复指针由上层 SQ/ROB 生成并由适配入口拒绝；本层不证明非法组合。"
  - scenario: S-UPPER-SECOND-PAGE
    outcome: "跨页第二页释放后整核可见性 IWL-UQ-SECOND-PAGE 与 ForwardModule/DeqModule 上层行为"
    status: out-of-domain
    reason: "依赖上层模块组合，design__README.md 第 4 节未证明；承接方为 ForwardModule/DeqModule 与整核验收。"
  - scenario: S-UNALLOCATED-NA
    outcome: "未分配/已取消槽 forwardEntries payload 与原始输入 offset 的值比较"
    status: na
    reason: "未分配/已取消槽 payload 不定义，不构成本层比较义务；仅 forwardValid=1 时比较，承接方消费者按 forwardValid 使用。"
  - scenario: S-EXIT-SCOPE
    outcome: "交付验收口径确认（硬件全通过或报告交付）"
    status: gap
    reason: "缺用户确认交付口径，非 DUT 仿真可闭合；承接方为用户，确认后关闭。"
  - scenario: S-SOURCE-VERSION
    outcome: "设计基线/源码行号与文档 owner 权威性确认"
    status: gap
    reason: "缺设计负责人确认目标基线与文档权威性，非 DUT 仿真可闭合；承接方为设计负责人/用户，确认后关闭。"
scenarios:
  - id: S-RESET-EMPTY
    requirement: UQ-RESET
    stimulus: "空队列时由系统驱动 reset 为异步高有效并释放；随后 STA 生产者在一路 fromStaS1 以合法 one-hot 送 valid、bits.sqIdx 三字段等于 fromSQ.addrReadyPtr、bits.paddr[47:0] 带非零页号与低 12 位 offset 的请求，另一路 valid=0。"
    expected: "reset 有效期间及释放后 toDeqModule.valid=0、forwardValid[0..1]=00；释放后 fromStaS1[i].ready 仅当完整 bits.sqIdx 等于 addrReadyPtr 且未满、无 redirect 时为 1；该新请求在 valid&&ready 的上升沿被接受，下一拍成为真实 head，并在 toDeqModule.valid&&toDeqModule.ready 的上升沿消费一次，paddr={输入 paddr[47:12], 12'b0} 且 sqIdx 三字段相等。"
    oracle: "独立输入历史与占用账本（接受/消费/取消/reset 中止）加候选规格 UnalignQueue/design__unalign-queue.md#2,#4（inferred，未获 confirmed 独立来源；不读取 DUT 内部指针或 allocated）。"
    completion: "reset 后无旧 UID 隐藏；新 UID 真实 head 消费一次后账本在途清零，有限窗口内无额外有效输出或重复消费。"
    status: active
  - id: S-RESET-INFLIGHT
    requirement: UQ-RESET
    stimulus: "分别在 1 项、2 项在途（含背压保持中）以及物理双槽回绕若干轮后的占用状态由系统施加 reset；reset 前已接受条目的 UID、完整 sqIdx 和页号均与恢复后新提交的 UID 可区分；reset 释放后 STA 生产者重新提交合法 one-hot 新请求。"
    expected: "reset 中止全部旧 UID 且不计为 Deq 消费：reset 后 toDeqModule.valid=0、forwardValid[0..1] 均为 0，旧 UID 不再作为 head 或 forwardEntries 出现；释放后 fromStaS1.ready 按空占用、完整 sqIdx 比较与无 redirect 精确给出；新 UID 在 valid&&ready 上升沿接受并在后续真实 head 握手沿消费一次，字段与独立账本一致。"
    oracle: "独立输入历史与占用账本加候选规格 #2,#4 inferred；reset 事件与 Deq 消费分账，不把队列清空现象当正确性依据。"
    completion: "全部旧 UID 记为 reset 中止而非消费；新 UID 真实消费后在途结清，无旧身份重现。"
    status: active
  - id: S-ADMIT-MATCH
    requirement: UQ-ADMIT
    stimulus: "STA 生产者分别从 fromStaS1[0] 与 fromStaS1[1] 送合法 one-hot 请求：单路 valid=1、bits.sqIdx 三字段与 fromSQ.addrReadyPtr 完全相等、bits.paddr 携带页号与 offset，另一路 valid=0；队列未满且 redirect.valid=0。"
    expected: "匹配路 fromStaS1[i].ready 在上升沿前组合为 1，另一路按自身 sqIdx 比较与同一门控精确为 0/1；该请求在 valid&&ready 上升沿被接受；随后真实 head 在 toDeqModule.valid=1 时携带相等 paddr/sqIdx，并在 toDeqModule.ready 握手沿只消费一次。"
    oracle: "独立完整 SQ 身份账本与候选规格 #2,#4 inferred；不读取 DUT 内部 ready 或指针。"
    completion: "两个入口各至少完成一次接受与真实 head 消费；未接受路不产生条目或消费义务。"
    status: active
  - id: S-ADMIT-MISMATCH
    requirement: UQ-ADMIT
    stimulus: "STA 生产者以合法 one-hot 从 fromStaS1[i] valid=1 送请求，但 bits.sqIdx 与 fromSQ.addrReadyPtr 分别只在 first_flag、second_flag 或 value[5:0] 上不同，含 value=0/63 边界与仅最低位不同；队列未满、redirect.valid=0。"
    expected: "仅 bits.sqIdx 三字段全部相等时 ready=1；任一字段不等时对应入口 ready=0，valid&&ready 不发生接受，队列无新增 head 或消费义务；控制组的完整相等请求在相同前态下 ready=1 并被接受，构成正对照。"
    oracle: "独立完整 SQ 身份比较账本与候选规格 #2,#4 inferred。"
    completion: "每个负例字段均观察 ready=0 且无接受；正对照真实消费后账本结清，未接受 attempt 不计所有者。"
    status: active
  - id: S-ADMIT-DUAL-DIFF-SQ
    requirement: UQ-ADMIT
    stimulus: "同一拍两路 fromStaS1[0] 与 fromStaS1[1] 均 valid=1 且 bits.sqIdx 不同；恰有一路完整 sqIdx 等于 fromSQ.addrReadyPtr，另一路各字段不同；队列未满、redirect.valid=0。"
    expected: "只有匹配 addrReadyPtr 的一路 fromStaS1.ready=1 并在上升沿被接受，另一路 ready=0 且不接受；接受后仅产生一个最老 head，随后按 toDeqModule 握手消费一次；未接受请求不计队列或消费义务。"
    oracle: "独立账本与候选规格 #2,#4 inferred；合法性要求 accepted 输入 one-hot，双路同 SQ 均匹配不在合法域。"
    completion: "观察恰一路接受与后续一次消费；另一路无所有权；双路不同时产生两个条目。"
    status: active
  - id: S-ADMIT-SQ-IDENTITY-256
    requirement: UQ-ADMIT
    stimulus: "定向遍历完整 SqPtr 的 8 位编码（first_flag×second_flag×value[5:0] 共 256 组合）：STA 生产者以合法 one-hot 逐项送匹配请求与仅某字段被扰动的不匹配请求，fromSQ.addrReadyPtr 同步为对应完整指针。"
    expected: "每个编码按完整 8 位三字段匹配：匹配时 ready=1 且接受后真实 head 的 sqIdx 三字段逐位相等；任一字段扰动时不接受；不按 value 单独归类。"
    oracle: "独立 SqPtr 四圈身份全集表与候选规格 #1,#2,#4 inferred。"
    completion: "256 种匹配编码至少各真实接受并消费一次或由账本结清；不匹配样本不产生所有权。"
    status: active
  - id: S-CAP-FILL-FULL
    requirement: UQ-CAPACITY
    stimulus: "STA 生产者按 SQ 程序顺序先后接受两个带完整匹配 sqIdx 的合法请求填满两个物理槽；随后在无消费（toDeqModule.ready=0 且 head valid=1）时送第三个合法匹配请求，再令 toDeqModule.ready=1 消费 head，并在下一拍再次送合法匹配请求。"
    expected: "前两项接受后两槽均占用；满池时第三个请求对应 fromStaS1.ready=0，valid&&ready 不接受且不覆盖旧条目；消费 head 的同一拍仍因旧占用为满而不接受新请求，无同拍满池复用；消费后的下一拍合法请求 ready=1 并被接受；按 SQ 顺序最终排空且字段与账本一致。"
    oracle: "独立占用与 UID 顺序账本加候选规格 #2,#4 inferred；不读取内部 full 标志。"
    completion: "满载接受数恰为 2、满池拒绝可观察；全部已接受 UID 真实消费结清，无丢失/覆盖/重复。"
    status: active
  - id: S-CAP-FULL-CONSUME-SAME-CYCLE
    requirement: UQ-CAPACITY
    stimulus: "队列已满（两个已接受 UID 且 toDeqModule.valid=1）；同一拍 toDeqModule.ready=1 消费最老 head，同时 STA 生产者送完整匹配 addrReadyPtr 的合法新请求 valid=1。"
    expected: "该拍 fromStaS1.ready=0，新请求不在同拍被接受（满池门控使用旧占用，不偷接消费释放槽位）；在 toDeqModule.valid&&toDeqModule.ready 上升沿最老 head 消费一次，尾部释放；下一拍若未满且无 redirect，新请求 ready=1 并被接受，之后按顺序消费。"
    oracle: "独立逐拍账本记录旧占用量、消费与新接受加候选规格 #2,#4 inferred。"
    completion: "同拍消费与新请求拒绝均被观察；下一拍接受并最终全量排空，无所有权重复或遗弃。"
    status: active
  - id: S-CAP-EMPTY-NO-BYPASS
    requirement: UQ-CAPACITY
    stimulus: "队列为空（无已接受条目）时，STA 生产者送完整匹配 addrReadyPtr 的合法请求 valid=1，同时 toDeqModule.ready=1；保持到该拍结束，随后继续完成该请求的接受与消费。"
    expected: "空池当拍 toDeqModule.valid=0，不存在从 fromStaS1 到 toDeqModule 的组合直通；该拍不发生 head 消费；若 valid&&ready 在上升沿为真则请求被接受，下一拍 toDeqModule.valid=1 并携带该请求字段，随后在 ready 握手沿消费一次。"
    oracle: "独立账本与候选规格 #2,#4 inferred。"
    completion: "空池无同拍输出或同拍消费被观察；新接受 UID 最终恰好消费一次。"
    status: active
  - id: S-ORDER-SPARSE
    requirement: UQ-ORDER
    stimulus: "STA 生产者按严格 SQ 程序顺序提交至少 4 笔完整匹配请求，SQ 值之间保留不同大小的普通 store 间隙，并交替使用 fromStaS1 两路 lane；toDeqModule.ready 允许在部分拍为 0 后恢复。"
    expected: "已接受条目严格按接受顺序从 toDeqModule 输出；每次在 toDeqModule.valid&&toDeqModule.ready 上升沿消费的 paddr 与完整 sqIdx 与独立顺序账本最老 UID 逐字段相等；稀疏 SQ 间隙不产生伪条目，背压不改变顺序，不重复、不丢失。"
    oracle: "独立 UID 顺序列表与页号账本加候选规格 #4 inferred。"
    completion: "所有已接受 UID 在有限窗口内各真实 head 消费一次，最终 toDeqModule.valid=0 且 forwardValid=00。"
    status: active
  - id: S-ORDER-WRAP
    requirement: UQ-ORDER
    stimulus: "按 SQ 程序顺序连续执行超过两个物理槽容量的多轮接受-消费（例如至少 6 笔不同 UID），包含不同页号与 slot 轮换，使物理槽索引按独立账本接受序号 mod 2 多次回绕。"
    expected: "物理双槽多轮回绕不改变程序顺序；每笔头输出仍是独立账本最老 UID；forwardValid 与 forwardEntries 槽归属与独立接受序号 mod 2 推算一致（该场景无 tail 回退）；有效输出所有字段与对应原请求相等，无旧身份串入。"
    oracle: "独立接受序号/槽位归属与页号账本加候选规格 #4 inferred；不读取 DUT allocated。"
    completion: "至少覆盖 3 轮槽位回绕且全部已接受 UID 真实消费结清；最终两槽无效。"
    status: active
  - id: S-PAGE-WALK
    requirement: UQ-PAGE
    stimulus: "STA 生产者分时在两路 fromStaS1 与两个物理槽提交请求，页号 paddr[47:12] 依次取 walking-1（36 位各一位为 1）、walking-0（各一位为 0）及全 0/全 1 边界，同时每笔设置不同 paddr[11:0] 输入 offset；在无背压与有背压两种情况下观察。"
    expected: "每条目接受后在 forwardValid=1 的对应槽 forwardEntries.paddr 与真实 head 的 toDeqModule.bits.paddr 都等于 {该请求输入 paddr[47:12], 12'b0}；高 36 位逐位保持且低 12 位恒为 0，输入 offset 绝不泄漏；sqIdx 三字段同时正确。"
    oracle: "独立输入页号历史与位宽合同（PAddrBits=48、pageOffset=12）加候选规格 #1,#4 inferred。"
    completion: "72 个 walking 样本及边界样本均须经对应真实 head 或有效 forward 观察并消费结清；无效槽 payload 不比较。"
    status: active
  - id: S-PAGE-TWO-SLOT
    requirement: UQ-PAGE
    stimulus: "STA 生产者连续接受两笔不同完整 sqIdx、不同页号且不同输入低 12 位 offset 的请求，使两个物理槽同时占用并分别由 forwardValid=1 公开；随后分别消费。"
    expected: "两个槽的 forwardEntries[0] 与 [1] 同时公开各自页号和 sqIdx，值不串槽；两笔真实 head 按接受顺序输出各自页号，均以 12 位零补低；任何时刻有效输出低 12 位为 0。"
    oracle: "独立双槽归属（接受序号 mod 2）与输入历史账本加候选规格 #1,#4 inferred。"
    completion: "两槽同时有效与各自消费均被观察，第二次消费后无剩余有效槽。"
    status: active
  - id: S-FORWARD-ACTIVE
    requirement: UQ-FORWARD
    stimulus: "STA 生产者依次接受一笔和两笔合法请求，每拍上升沿前的稳定采样点观察 forwardValid[0..1] 与 forwardEntries 的 paddr/sqIdx；保持若干拍，并从 toDeqModule 消费 head。"
    expected: "每笔接受后的下一拍起，独立账本中已分配且未消费/未取消的物理槽对应 forwardValid=1，其 forwardEntries.paddr/sqIdx 与该槽独立归属的原请求逐字段相等；未分配槽 forwardValid=0 不比较 payload；toDeqModule.valid 与最老 UID 一致。"
    oracle: "独立槽位归属与输入历史账本加候选规格 #4 inferred。"
    completion: "单槽与双槽有效状态均被观察；消费后账本槽位失效，最终 forwardValid=00 且无额外有效响应。"
    status: active
  - id: S-FORWARD-CLEAR
    requirement: UQ-FORWARD
    stimulus: "在接受条目后分别经 toDeqModule 消费、redirect 取消和 reset 三种事件使槽位离开活跃状态；观察事件当拍上升沿前与沿后下一拍的 forwardValid 与 forwardEntries；并在槽位复用后继续观察新身份公开。"
    expected: "消费、取消或 reset 对 forwardValid 的清除在上升沿后生效，事件当拍上升沿前采样仍按旧分配状态；沿后下一拍被清除槽 forwardValid=0，旧 paddr/sqIdx 不再作为有效 forward 公开；复用后该槽只公开新 UID 身份；不要求 reset 或 redirect 当拍组合抑制 head valid。"
    oracle: "独立活跃槽位账本与边沿相位规则（DriveStable 读旧状态，RisingEdge 更新）加候选规格 #4 inferred。"
    completion: "三种清除事件各被观察至少一次；清除后旧身份不再以 forwardValid=1 出现，复用槽最终真实消费。"
    status: active
  - id: S-HOLD-BACKPRESSURE
    requirement: UQ-HOLD
    stimulus: "队列有 1 或 2 项已接受条目且 toDeqModule.ready=0 持续多拍（含最老 head 有效与两槽均占用）；背压期间保持或改变禁用输入 fromStaS1[i].valid=0 的 bits.paddr/sqIdx、fromSQ.addrReadyPtr 与 redirect.valid=0 的字段，随后释放 toDeqModule.ready=1。"
    expected: "背压期间每拍上升沿前：toDeqModule.valid=1（有在途）且 bits.paddr 与完整 sqIdx 三字段保持不变，forwardValid 与有效 forwardEntries 保持不变；禁用输入 payload 变化不改变旧条目或 forwardValid；释放 ready 后在 valid&&ready 上升沿 head 只消费一次，后续条目按顺序继续，无重复消费。"
    oracle: "独立账本快照与稳定不变量（旧条目不因禁用输入或背压改变）加候选规格 #2,#4 inferred。"
    completion: "连续背压窗口内稳定性逐拍比较一致；释放后所有已接受 UID 最终消费，head 计数恰等于接受数。"
    status: active
  - id: S-IDLE-EMPTY
    requirement: UQ-IDLE
    stimulus: "队列为空且无任何已接受条目时，改变禁用输入 fromStaS1[0..1].bits.paddr 与 bits.sqIdx（valid=0），改变 fromSQ.addrReadyPtr 与 redirect 其余字段（redirect.valid=0），保持若干拍；期间覆盖 addrReadyPtr 与禁用路 sqIdx 相等/不等的组合。"
    expected: "每拍上升沿前 fromStaS1.ready 仍按当前完整 sqIdx 比较、未满与无 redirect 精确计算（禁用 valid 不影响 ready 公式，但无接受发生）；toDeqModule.valid=0；forwardValid[0..1]=00；未分配槽 forwardEntries payload 与输入 offset 不产生任何输出义务或比较要求。"
    oracle: "独立空占用账本与公开 ready 门控公式加候选规格 #2,#4 inferred。"
    completion: "连续空闲窗口中 ready 逐拍精确与账本一致，无输出 valid/forwardValid 义务；未分配 payload 不比较。"
    status: active
  - id: S-IDLE-DISABLED-PAYLOAD
    requirement: UQ-IDLE
    stimulus: "存在 1 或 2 项已接受条目时，保持 fromStaS1[i].valid=0 但逐拍任意改变其 bits.paddr、bits.sqIdx，改变 fromSQ.addrReadyPtr，并保持 redirect.valid=0；toDeqModule.ready 可正常为 1 消费旧 head 或为 0 保持。"
    expected: "禁用输入的 payload 变化不改变旧条目内容、顺序或 forwardValid；fromStaS1.ready 仅按当前输入 sqIdx 与 addrReadyPtr/占用/redirect 组合公式给出但不发生接受；旧 head 在 toDeqModule 握手沿按账本消费一次，旧 forwardEntries 字段稳定直至对应槽清除。"
    oracle: "独立旧条目账本与禁用输入无所有权规则加候选规格 #2,#4 inferred。"
    completion: "禁用 payload 变化窗口内旧条目稳定且逐拍 ready 正确；旧条目全部真实消费结清，未接受 attempt 无义务。"
    status: active
  - id: S-REDIRECT-ZERO-AND-BLOCK
    requirement: UQ-REDIRECT
    stimulus: "在空队列（0 项在途）时由恢复控制生产者送 redirect.valid=1 与完整 SqPtr，同时两路 fromStaS1 送合法 valid 请求且至少一路完整 sqIdx 等于 addrReadyPtr；保持一拍后释放 redirect.valid=0 并重发请求。"
    expected: "redirect 有效当拍两路 fromStaS1.ready=0，即使完整身份匹配也不接受；0 项在途无可取消条目，redirect 后 toDeqModule.valid=0、forwardValid=00；不要求 redirect 拍 head valid 组合归零但本前态无 head；释放 redirect 后按正常门控 ready=1 并接受完成。"
    oracle: "独立账本与候选规格 #2,#4 inferred。"
    completion: "redirect 拍 ready=0 与零取消记账可观察；释放后新 UID 真实消费结清，无额外取消/消费。"
    status: active
  - id: S-REDIRECT-EQUAL-CUTOFF
    requirement: UQ-REDIRECT
    stimulus: "在存在未提交（非 committed head 约束允许取消）条目时由恢复控制生产者送 redirect.valid=1，其完整 SqPtr 等于某待取消条目的 sqIdx（等 cutoff，isNotBefore），包含 value 相等以及跨 flag/圈的同名边界；该条目不是同一 SQ 的已提交 head，满足 committed 前缀合法域。"
    expected: "等 cutoff 也取消：当拍两路 fromStaS1.ready=0；上升沿按独立环形 SQ 身份（first_flag/second_flag/value 四圈，isNotBefore）取消该条目及其更年轻后缀，较老前缀若存在则幸存且顺序不变；取消后对应槽 forwardValid 清除、tail 回退，旧条目不再作为 head 输出；后续新 UID 在回退位置接受并真实消费。"
    oracle: "独立 SQ 四圈环形身份与 isNotBefore 取消账本加候选规格 #1,#2,#4 inferred。"
    completion: "等 cutoff 取消数与账本一致；幸存前缀若有则全部结清；取消条目等待同物理槽后续新 UID 真实输出并消费后才完成 checked。"
    status: active
  - id: S-REDIRECT-PREFIX-SUFFIX
    requirement: UQ-REDIRECT
    stimulus: "队列有 2 项已接受条目（较老前缀与较年轻后缀，committed 前缀合法，较老条目为已提交前缀不可取消）时，由恢复控制生产者送 redirect.valid=1，cutoff 指向年轻后缀使其被取消而较老前缀幸存；随后观察 tail 回退后的下一次接受。"
    expected: "取消仅作用于等 cutoff 及更年轻后缀；较老前缀保留并继续作为 toDeqModule 最老 head 按原字段输出；被取消后缀对应槽 forwardValid 在沿后清除，tail 回退后下一合法新 UID 在回退槽接受；无旧后缀身份残留、无顺序颠倒。"
    oracle: "独立前缀/后缀取消账本与环形身份加候选规格 #1,#2,#4 inferred；不把取消当作 Deq 消费。"
    completion: "幸存前缀真实 head 消费一次；被取消后缀记取消而非消费，其槽等待后续新 UID 真实消费见证；最终无剩余活跃项。"
    status: active
  - id: S-REDIRECT-CONSUME-WITH-CANCEL
    requirement: UQ-REDIRECT
    stimulus: "有 2 项在途且较老 head 为已提交前缀；同一拍 toDeqModule.ready=1 使幸存 head 满足 valid&&ready，同时 redirect.valid=1 且 cutoff 取消较年轻的未提交后缀；在上升沿前采样 toDeqModule.valid/bits、forwardValid 与两路 ready，沿后下一拍继续观察。"
    expected: "当拍 redirect.valid=1 使两路 fromStaS1.ready=0 不接受新请求，但不要求 toDeqModule.valid 当拍组合被抑制：幸存 head 仍可在该上升沿按 valid&&ready 消费一次；同一上升沿按独立账本取消年轻后缀，不消费被取消 head；沿后幸存 head 前移为下一最老（若有），取消槽 forwardValid 清除、tail 回退，无重复消费或错误身份。"
    oracle: "独立同拍账本（先记 head fire，再按恢复取消后缀，不追加被阻断输入）加候选规格 #2,#4 inferred。"
    completion: "同拍 1 次消费与准确取消数对账；被取消项不计消费；所有幸存/新 UID 最终结清；非法消费同拍被取消 head 不纳入本场景。"
    status: active
  - id: S-REDIRECT-SQ-FLAGS-WRAP
    requirement: UQ-REDIRECT
    stimulus: "构造跨越 SQ 身份边界的已接受条目与恢复指针：覆盖 first_flag 与 second_flag 各翻转、value[5:0] 在 0/63 边界的相等/较老/较年轻关系以及四圈（SQ64×2×flag）身份组合，保持活跃与 redirect 年龄域不跨半圈 128 歧义边界；由恢复控制生产者逐例施加 redirect.valid=1。"
    expected: "取消分类按完整 SqPtr 的环形年龄与 isNotBefore 判定，不按 value 单独比较；等 cutoff 取消，较老前缀幸存并保持顺序，较年轻后缀取消并 tail 回退；first_flag/second_flag 不同的齐全身份区分正确；输入阻断与沿后 forwardValid/head 更新符合独立账本。"
    oracle: "独立四圈 SqPtr 环形身份表（8 位编码）与 isNotBefore 规则加候选规格 #1,#2,#4 inferred；定向覆盖边界而非全笛卡尔积（见正文抽样说明）。"
    completion: "每类边界样本的取消/幸存分类与账本一致；所有幸存项与后续新 UID 真实消费结清，取消项有同槽新 UID 消费见证。"
    status: active
  - id: S-REDIRECT-CONSECUTIVE
    requirement: UQ-REDIRECT
    stimulus: "连续多拍或相邻拍由恢复控制生产者施加 redirect.valid=1 的多次恢复，cutoff 先取消后缀、再取消后续年轻项或零取消，期间在 redirect 间隙或释放后由 STA 生产者提交新的合法 UID；覆盖 cancel 0/1 项的连续组合，并在两项在途且均未提交（committed 前缀为空）时以 cutoff 等于最老条目取消两项（cancel_count=2），随后在回退槽提交新 UID 真实消费见证。"
    expected: "每次 redirect 拍两路 ready=0；逐次取消按各自 cutoff 与当前账本独立执行，不重复取消已取消项、不误取消已幸存前缀；后续 cutoff 对剩余条目分类正确；释放拍后合法新 UID 按其完整 SqPtr 接受，forwardValid 清除与 tail 回退逐次正确，最终顺序与账本一致。"
    oracle: "独立逐步取消账本（记录每次 redirect 的 cutoff 与取消集合）加候选规格 #2,#4 inferred。"
    completion: "连续恢复中每次取消/幸存均对账；所有幸存项及新 UID 在有限窗口内真实消费结清，取消项有复用消费见证。"
    status: active
  - id: S-REUSE-AFTER-CONSUME
    requirement: UQ-REUSE
    stimulus: "一笔已接受 UID 在 toDeqModule.valid&&toDeqModule.ready 上升沿被消费后，STA 生产者按合法 SQ 顺序在独立账本推算的同一物理槽提交新 UID，携带不同完整 sqIdx 和不同页号（含相同页号对照），随后观察 forwardEntries 与真实 head 并消费。"
    expected: "被消费槽在沿后可保存新身份：forwardValid 重新为 1 且 forwardEntries 公开新 paddr/sqIdx，旧身份不串入；新 UID 成为 head 时字段与独立账本相等且低 12 位为 0；旧 UID 不重现已消费身份，新 UID 真实消费一次后槽位再清除。"
    oracle: "独立接受/消费账本与槽位归属推算加候选规格 #4 inferred。"
    completion: "同槽新 UID 真实输出并消费，旧身份不再出现；最终槽位结清。"
    status: active
  - id: S-REUSE-AFTER-CANCEL
    requirement: UQ-REUSE
    stimulus: "通过 redirect 取消一个未提交后缀（含取消导致 tail 回退的情形）使该物理槽离开活跃状态；随后 STA 生产者按合法 SQ 顺序在回退后对应槽位置提交新 UID，携带新 sqIdx 和相同或不同页号，并观察其 forward 可见性与真实 head 消费。"
    expected: "取消后 tail 回退，新 UID 按独立账本推算槽位分配并公开 forwardValid=1 与新字段；被取消旧身份不再以有效 forward/head 出现；新 UID 真实 head 消费一次，字段与独立账本相等。"
    oracle: "独立取消/tail 回退账本与槽位归属加候选规格 #4 inferred。"
    completion: "取消记账与消费记账分离；取消条目在同物理槽新 UID 真实输出并消费后才算 closed；最终排空。"
    status: active
  - id: S-REUSE-SAME-PAGE
    requirement: UQ-REUSE
    stimulus: "槽位被消费或取消后，STA 生产者以与旧条目相同页号 paddr[47:12]、不同完整 sqIdx（尤其不同 first_flag/second_flag/value 组合）的新 UID 复用同一物理槽；再与不同页号样本成对观察。"
    expected: "即使页号相同，输出身份仍按完整 sqIdx 三字段区分：forwardEntries.sqIdx 与 toDeqModule.bits.sqIdx 必须为新 sqIdx，不保留旧 sqIdx；页号与该新历史一致；旧条目不再出现，独立账本区分同页不同身份。"
    oracle: "独立完整身份与页号账本（身份不由页号推断）加候选规格 #1,#4 inferred。"
    completion: "同页不同 SQ 的复用样本真实输出并消费；旧 sqIdx 不泄漏；随后不同页样本亦结清。"
    status: active
  - id: S-CONCURRENT-RANDOM
    requirement: UQ-CONCURRENT
    stimulus: "固定一个或多个声明随机种子，由合法单 hot 流量生产者按 SQ 程序顺序生成跨页第二页请求（含稀疏 SQ 间隙、多轮物理槽回绕），消费者 toDeqModule.ready 以可复现模式随机背压/释放，恢复控制生产者偶发在合法域内施加 redirect（不取消已提交 head、年龄不跨半圈 128），不施加 reset。"
    expected: "每个上升沿前逐拍比较两路 ready、toDeqModule.valid/bits、forwardValid 与有效 forwardEntries 与独立账本一致；接受数等于消费数加取消数（reset 中止为 0）；每笔输出字段来自对应原请求身份，无丢失、重复、乱序或旧身份公开；所有成功场景在有限观察窗口内排空且 forwardValid=00。"
    oracle: "独立输入历史、SQ 环形身份、页号、槽位归属（接受序号 mod 2 与 tail 回退）和接受/消费/取消账本加候选规格 #4 inferred；不把种子、覆盖命中或退出码当正确性。"
    completion: "全部已接受 UID 在有限窗口内由消费或取消结清，取消项各有同槽新 UID 真实消费见证；逐拍账本守恒且最终无活跃项；失败保留原始节点与归因。"
    status: active
  - id: S-EXCLUDED-ADMIT
    requirement: UQ-ADMIT
    stimulus: "仅用于静态合法域说明，不驱动 DUT：同拍两路 fromStaS1 同 SQ 且都匹配 addrReadyPtr、对仍活跃 SQ 重复分配、活跃/redirect 年龄跨半圈 128 歧义边界。"
    expected: "不构成 DUT 动态检测义务；适配/参考入口必须静态拒绝这些输入，不能作为正常功能反例。"
    oracle: "候选规格 #2 的合法生产者协议（inferred）；错误算法是把非法输入当随机激励并期望 DUT 自行仲裁。"
    completion: "本场景不作硬件 checked 计数；由上游 STA/SQ 生产者与适配层承接，当前不通过仿真关闭。"
    status: out-of-domain
    reason: "合法输入域外，生产者/适配入口静态拒绝，不作为正常功能反例；承接方为 STA/SQ 生产者与适配层。"
  - id: S-EXCLUDED-REDIRECT-COMMITTED
    requirement: UQ-REDIRECT
    stimulus: "仅用于静态合法域说明，不驱动 DUT：redirect 取消已提交 head，或在同拍消费被取消 head。"
    expected: "DeqModule committed 前缀合法域不允许这些组合；适配/入口须拒绝，本层不证明非法组合。"
    oracle: "候选规格 #2 第 5 条与 DeqModule committed 前缀约束（inferred）；错误算法是把取消已提交 head 当作正常恢复样本。"
    completion: "本场景不作硬件 checked 计数；由上层 SQ/ROB 恢复逻辑与适配入口承接，当前不通过仿真关闭。"
    status: out-of-domain
    reason: "DeqModule committed 前缀合法域外，恢复指针由上层 SQ/ROB 生成并由适配入口拒绝；本层不证明非法组合。"
  - id: S-UPPER-SECOND-PAGE
    requirement: UQ-FORWARD
    stimulus: "仅声明上层次边界，不由本 DUT 单独驱动：跨页 store 第二页在 UQ 释放后的整核可见性以及 ForwardModule/DeqModule 的匹配、转发数据与消费语义。"
    expected: "不由本层端口和独立账本证明；需上层组合验证，不能因 UQ 通过而推断上层通过。"
    oracle: "UnalignQueue/design__README.md 第 4 节未证明项 IWL-UQ-SECOND-PAGE；本层无独立观察依据。"
    completion: "由 ForwardModule/DeqModule 与整核验收承接，当前不通过本层仿真关闭。"
    status: out-of-domain
    reason: "依赖上层模块组合，design__README.md 第 4 节未证明；承接方为 ForwardModule/DeqModule 与整核验收。"
  - id: S-UNALLOCATED-NA
    requirement: UQ-IDLE
    stimulus: "声明不适用比较域：未分配或已取消槽的 forwardEntries payload，以及把输入 paddr[11:0] offset 当作输出低 12 位预期。"
    expected: "无有效槽 payload 内容义务；低 12 位预期恒为 0 而非输入 offset；仅 forwardValid=1 的槽比较 paddr/sqIdx。"
    oracle: "候选规格 #1,#2,#4（inferred）与观察精度表 2.1；消费者仅在 forwardValid=1 时使用 forwardEntries。"
    completion: "不比较未分配/已取消槽 payload；该不适用项由上层消费者按 forwardValid 使用规则承接。"
    status: out-of-domain
    reason: "未分配/已取消槽 payload 不定义，不构成本层比较义务；仅 forwardValid=1 时比较，承接方消费者按 forwardValid 使用。"
  - id: S-EXIT-SCOPE
    requirement: UQ-EXIT-SCOPE
    stimulus: "无 DUT 端口事务；需要用户确认本次交付口径是硬件功能全部通过还是允许如实披露未完成范围、FAIL 与未证明项的报告交付。"
    expected: "待用户确认后定义；确认前不把未执行、未证明或 FAIL 项标为通过，不自行豁免必验缺口。"
    oracle: "用户明确确认记录；当前缺失，待用户输入。"
    completion: "取得用户确认并记录后关闭；当前保持 deferred，不参与仿真完成计数。"
    status: deferred
    reason: "缺用户对交付验收口径的权威确认，非 DUT 仿真可闭合；承接方为用户，确认后关闭。"
  - id: S-SOURCE-VERSION
    requirement: UQ-SOURCE-VERSION
    stimulus: "无 DUT 端口事务；对照设计文档引用的 NewStoreQueue.scala:1430-1515 与当前提供源码中该类位于 1501-1587 行及 input_inventory RTL 哈希。"
    expected: "需要设计负责人确认目标基线版本、文档权威性以及是否需要 owner 批准规格；确认前保留差异记录，不把历史行号或历史报告当当前证据。"
    oracle: "设计负责人/用户确认记录与当前源码/清单哈希；当前缺失权威确认。"
    completion: "设计负责人确认基线一致或记录差异影响后关闭；当前保持 deferred，不参与仿真完成计数。"
    status: deferred
    reason: "缺目标基线与文档权威性的外部确认，非 DUT 仿真可闭合；承接方为设计负责人/用户，确认后关闭。"
```
