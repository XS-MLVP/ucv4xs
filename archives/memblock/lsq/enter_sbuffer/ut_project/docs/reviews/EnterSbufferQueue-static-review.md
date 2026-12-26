
# EnterSbufferQueue 静态候选审查

## 范围与来源

本次盘点 RTL 为 `EnterSbufferQueue/EnterSbufferQueue.sv`（298 行，sha256 `ba82175bb4d6d9829c09c729c931bfa37f4a0d0d6f1ad1e52a3d1c15edc07601`）与 `EnterSbufferQueue/NewStoreQueue.scala`（2271 行，sha256 `4a073d45faa202ca8a608c85de8555b679c6308535c093899322ecdb1cbbdf4d`）。本阶段为 `document_mode=derive`，工作区无独立设计合同文档，静态分析仅记录怀疑、合法触发条件与后续实验。

## 动态复核基线（阶段 16 静态候选动态验证）

本轮复用当前签名全量运行 `results/20261225T171904Z-f671555f`（seed=563577，full_selection=true，41 PASS / 0 FAIL / 0 UNCERTAIN）核对候选的合法可达性、独立要求与既有原件，未为单个候选重复完整仿真。下列候选的 evidence 明确引用该 run 的真实 nodeid 与独立判据位置；本轮未声称任何 `rtl` 根因确认。

## 逐源审阅

### EnterSbufferQueue/EnterSbufferQueue.sv

- 端口与位宽：17 个输入、17 个输出；payload 为 addr[47:0]、vaddr[49:0]、data[127:0]、mask[15:0]、wline；仅 lane0 有 `io_fromDeqModule_0_bits_deqPtrMove`，lane1 无该输入。
- 状态与复位：`allocated_0/1`、`enqPtrVec_0/1`、`deqPtrVec_0/1` 位于 `always @(posedge clock or posedge reset)`（170-201 行），异步高有效 reset 清零 allocated 并把 enq/deq 两路指针复位为 0 与 1；`entries_0/1` 的 payload 与 deqPtrMove 位于 `always @(posedge clock)`（130-163 行），无复位。
- 控制：`canEnq_0/1` 为输入握手；`_io_deqPtrMove_0/1_T` 为输出握手；`deqSameCycle_0/1` 由当前 deqPtrVec 的 value 位与输出 fire 生成；`ready_0`（117-119 行）为 `!allocated(enqPtrVec_0.value) || deqSameCycle(enqPtrVec_0.value)`，`ready_1`（120-123 行）在相同判断外再与 `ready_0` 相与；entries 写使能 `_GEN/_GEN_0/_GEN_1/_GEN_2`（126-129 行）按 enqPtrVec value 选择槽位，lane1 写 deqPtrMove 固定为 1；`allocated_0/1` 更新（184-191 行）实现入队优先于出队清除；指针按 enqNum/doDeqNum 做 2-bit 模 4 更新（164-169、192-199 行）。
- 输出：两路 valid 由 deqPtrVec value 选择 allocated（124-125 行）；两路 payload 由 deqPtrVec value 在 entries_0/1 间选择（268-288 行）；`io_deqPtrMove_0/1` 由对应请求保存的 deqPtrMove 与输出 fire 相与（289-294 行）；`io_empty` 比较 enqPtrVec_0 与 deqPtrVec_0 的 value 与 flag（295-296 行）。
- 时序：输出、ready、deqPtrMove 与 empty 均为旧状态的组合函数；新请求在 posedge 写入 entries 并更新 allocated 与指针，静态上保持无组合直通；同拍复用槽位时当拍输出仍读旧 entries。

### EnterSbufferQueue/NewStoreQueue.scala

- 类定义与实例：`EnterSbufferQueue` 位于 749-867 行，在 `DeqModule` 内 923 行实例化；`EnsbufferWidth == 2` 的 require 位于 1253 行，与生成 RTL 固定的 2 槽、2 路接口一致。
- 字段与端口差异：`WriteToSbufferReqEntry`（178-187 行）含 addr、prefetch、vecValid、wline、vaddr、data、mask、deqPtrMove；`ToSbufferConnect`（758-768 行）向 Sbuffer sink 传递 data、mask、vaddr、wline、addr、vecValid、prefetch；`full` 与 `freeCount` 在 755-756 与 854-856 行产生。生成顶层 `EnterSbufferQueue.sv` 46-81 行未导出 prefetch、vecValid、full、freeCount。
- 状态与行为核对：`entries` 注释明确 no need to reset（773 行）；`allocated` 与 enq/deq 指针为 RegInit（774-776 行）；empty/full 比较（779-780 行）；入队写 entries（786-790 行）；deqSameCycle（795-799 行）；allocated 的 enq 优先更新（808-821 行）；指针更新（824-829 行）；ready 前缀门控（834-844 行）；输出 valid/payload 连接（846-852 行）；deqPtrMove 门控（858-860 行）均与生成 RTL 对应。
- 上游与边界：`toSbufferValid` 前缀与 cross16B 条件（1255-1283 行）；lane0 `deqPtrMove := !headCross16B && !headIsCboZero`、lane1 固定 true（1298-1305 行）；`dataQueue.io.fromDeqModule <> writeSbufferWire` 与 `io.writeToSbuffer <> dataQueue.io.toSbuffer`（1312-1316 行）；credit 语义说明（1322-1341 行）。
- 断言与观察：源码 831、850、1472 行的 XSError/assert 未出现在生成 RTL 中，相关不变量需由测试环境独立检查。

## 可证伪候选与后续实验

```yaml
kind: static_review
dut: EnterSbufferQueue
sources:
  - path: EnterSbufferQueue/EnterSbufferQueue.sv
    review: 已逐项审阅 298 行生成 RTL 的端口、复位、allocated 与指针状态、ready 容量公式、entries 写入选择、输出 lane 选择、deqPtrMove 门控和 empty 比较；核对位宽 addr48、vaddr50、data128、mask16、wline1 与 2 项队列、2 路前缀接口一致；静态检查未发现确定的逻辑缺陷，疑点见下方候选 S-ADMIT-1、S-RESET-1、S-CREDIT-1、S-PTR-1。
  - path: EnterSbufferQueue/NewStoreQueue.scala
    review: 已审阅 EnterSbufferQueue 类体 749-867、WriteToSbufferReqEntry 178-187、ToSbufferConnect 758-768、DeqModule 实例化 923 及上游 toSbufferValid 1255-1283、deqPtrMove 生成 1298-1305、边界连接 1312-1316 与断言 831、850、1472；核对源码字段 prefetch、vecValid、full、freeCount 与生成顶层端口差异、lane1 credit 固定 true、EnsbufferWidth 等于 2 约束和 entries 无复位；疑点见下方候选 S-ASSERT-1、S-OBS-1。
candidates:
  - id: S-ASSERT-1
    source: EnterSbufferQueue/NewStoreQueue.scala
    line: 850
    hypothesis: 源码在 831、850、1472 行的 XSError 或 assert 检查未保留在生成 RTL EnterSbufferQueue.sv 中；若合法前缀输入与合法 ready 下出现 io_toSbuffer_req_1_valid 为真而 req_0_valid 为假，或 req_1.fire 为真而 req_0.fire 为假，或指针顺序异常，生成 RTL 不会自身报错，需由测试环境独立检查。
    status: ruled-out
    evidence: 动态复核完成：生成 RTL 确实未保留源码 assert（静态事实），但“缺少独立检查或合法前缀输入会触发可观察违例”的假设在本轮证据下不成立。当前签名全量 run=results/20261225T171904Z-f671555f（seed=563577）中 checker.py:88-116 每拍以独立队列长度 n 计算 expected out_valid=(n>=1,n>=2) 并由 Scoreboard 与端口比较，checker.py:133-140 拒绝 lane1 valid 无 lane0 valid，checker.py:193-201 拒绝 lane1 fire 无 lane0 fire，同时逐拍比较 empty、FIFO 顺序与有效 lane payload；覆盖合法前缀输入与合法 ready 组合的真实 nodeids：tests/test_basic_api.py::test_dual_lane_accept_and_fifo_order（PASS）、tests/test_basic_api.py::test_same_cycle_reuse_no_bypass_and_credit_isolation（PASS）、tests/test_basic_api.py::test_full_queue_two_fire_two_input_reuse（PASS）、tests/test_scenario_templates.py::test_concurrent_random_uid_conservation（PASS）、tests/test_scenario_templates.py::test_concurrent_sustained_throughput（PASS）。执行范围内未观察到 valid1 无 valid0、fire1 无 fire0、顺序或 empty 异常；结论限于已执行合法场景，不泛化为所有输入。
  - id: S-RESET-1
    source: EnterSbufferQueue/EnterSbufferQueue.sv
    line: 130
    hypothesis: entries_0/1 的 payload 与 deqPtrMove 寄存器在 130-163 行只有时钟沿写入而无复位，而 allocated 与读写指针在 170-201 行异步复位；当 1 或 2 项在途时断言 reset，旧请求被取消后未重写槽位中的旧 deqPtrMove 或旧 payload 可能泄漏，或影响复位后首拍状态。
    status: ruled-out
    evidence: 动态复核完成：1 项与 2 项在途断言 reset 均已在合法流程执行并 PASS（run=results/20261225T171904Z-f671555f，seed=563577）。nodeids：tests/test_basic_api.py::test_reset_cancels_outstanding_and_new_request_completes（2 项在途 lane0 credit=false、lane1 credit=true，reset 保持 2 拍后检查复位期间与释放后的 empty/ready/valid/deqPtrMove，旧 UID 0/1 记 cancelled 且无输出/脉冲，新 UID 5 的 payload 与 credit 正确且恰好消费一次）、tests/test_scenario_templates.py::test_reset_edge_phase_observation（1 项在途 credit=false 与 credit=true 两种前态分别在延迟相位与 near-edge 相位复位，释放后新 UID 1 的 payload 与 credit 脉冲正确）。checker.py:77-86、142-148、181-186 在 reset 拍逐拍比较并独立记录取消账本。执行范围内未见旧 payload 或旧 deqPtrMove credit 泄漏；R-RESET-EDGE 的独立复位边沿/保持拍合同仍为 open，本项 ruled-out 不外推为复位合同已确认。
  - id: S-CREDIT-1
    source: EnterSbufferQueue/EnterSbufferQueue.sv
    line: 289
    hypothesis: 同拍输出 fire 并复用同一物理槽位接受新请求时，io_deqPtrMove_0/1 在 289-294 行由当前 entries 与输出 fire 组合生成，而新 entries 在 130-162 行于 posedge 写入；若同一拍出现新旧 credit 混用，旧请求消费脉冲可能被新 credit 覆盖或新 credit 提前生效。
    status: ruled-out
    evidence: 动态复核完成：同拍旧请求真实输出 fire 并复用同一物理槽位接受新请求，新旧 credit 两种方向均已在合法流程执行并 PASS（run=results/20261225T171904Z-f671555f，seed=563577）。nodeids：tests/test_basic_api.py::test_same_cycle_reuse_no_bypass_and_credit_isolation（旧 credit=true、新 credit=false：复用拍 deqPtrMove=(1,0) 对应旧 credit，下一拍新请求消费拍 deqPtrMove=(0,0) 对应新 credit）、tests/test_basic_api.py::test_same_cycle_reuse_old_false_new_true_credit（旧 credit=false、新 credit=true：复用拍 (0,0)，下一拍新请求消费拍 (1,0)）；满队列同拍复用路径另有 tests/test_basic_api.py::test_full_queue_one_fire_compaction_with_new_input（n=2,d=1）与 tests/test_basic_api.py::test_full_queue_two_fire_two_input_reuse（n=2,d=2）PASS。checker.py:103-108 用边沿前旧账本 credit 与 fire 计算当拍 expected，checker.py:190-241 在比较后才按边沿事件先消费旧项再追加新接受项；未观察到旧/新 credit 混用或新 credit 提前生效。适用范围限于已执行合法场景。
  - id: S-PTR-1
    source: EnterSbufferQueue/EnterSbufferQueue.sv
    line: 295
    hypothesis: enqPtrVec 与 deqPtrVec 为 2-bit 模 4 指针且 empty 在 295-296 行仅比较 head 指针的 value 与 flag；当连续流量跨越 flag 翻转和槽位回绕时，若指针更新或 empty 比较存在边界错误，可能提前或延迟报告空队列。
    status: ruled-out
    evidence: 动态复核完成：带记录种子与持续合法前缀流量跨越多次 2-bit 指针回绕已执行并 PASS（run=results/20261225T171904Z-f671555f，seed=563577）。nodeids：tests/test_scenario_templates.py::test_concurrent_sustained_throughput（12 拍连续双路合法前缀、持续 ready=(1,1)，接受并消费共 24 UID，跨越多轮回绕，每拍以独立计数模型比较 out_valid、ready 容量 2-n+d 与 empty 守恒，最终排空 empty=1）、tests/test_scenario_templates.py::test_concurrent_random_uid_conservation（记录 seed=563577，64 拍随机合法前缀 offer/ready，逐拍比较空标志、容量与 UID 守恒并公平排空）、tests/test_basic_api.py::test_payload_fields_roundtrip_with_slot_wrap（4 UID 经压紧与槽位回绕后 payload 逐字段正确且最终 empty=1）、tests/test_basic_api.py::test_minimal_legal_transaction_accept_first_response_and_finish（空队列 empty/ready 逐拍比较）。checker.py:88-116 与 181-241 在每拍用独立队列长度 n 计算 expected empty 并与端口快照比较；未观察到提前或延迟空标志。适用范围限于已执行合法序列。
  - id: S-ADMIT-1
    source: EnterSbufferQueue/EnterSbufferQueue.sv
    line: 117
    hypothesis: ready0 与 ready1 容量在 117-123 行依赖同拍输出 fire 的 deqSameCycle_0/1；满队列时若下游违反 ready 前缀驱动 io_toSbuffer_req_1_ready 为真而 req_0_ready 为假，lane1 可单独 fire 并提前消费旧第二项，破坏顺序语义；该情形只在非法 ready 前缀输入域可触发。
    status: out-of-domain
    evidence: 保持 out-of-domain：R-DOMAIN-LEGAL 为 open，非法 ready 前缀 (0,1) 不属于合法输入域，不计入 DUT 动态反例；承接范围与独立依据为适配层静态域拒绝及独立 Sbuffer 接口合同。真实 run=results/20261225T171904Z-f671555f（seed=563577）中 tests/test_scenario_templates.py::test_static_legal_domain_rejection（PASS）与 tests/test_env_selftest.py::test_envcheck_real_dut_illegal_ready_prefix_rejected（PASS）确认：(0,1) 在写引脚前由 LegalDomainError 拒绝且 driver ready 状态保持不变，动态记录仅使用 (0,0)/(1,0)/(1,1)，合法 ready 组合的容量 2-n+d 由 checker 逐拍比较。关闭所需外部材料：Sbuffer.scala 或 Sbuffer 接口合同（设计 owner/上层接口提供）确认 ready1 蕴含 ready0 的来源。
  - id: S-OBS-1
    source: EnterSbufferQueue/NewStoreQueue.scala
    line: 758
    hypothesis: 源码 WriteToSbufferReqEntry 178-187 与 ToSbufferConnect 758-768 包含 prefetch 与 vecValid 传递，755-756 与 854 行生成 full 与 freeCount，但生成顶层 EnterSbufferQueue.sv 46-81 行未导出这些字段；若上层消费者或 Sbuffer 需要这些字段，本 DUT 当前端口无法证明其传递正确性。
    status: unconfirmed
    evidence: 观察缺口仍未关闭：EnterSbufferQueue.sv 当前顶层未导出 prefetch、vecValid、full、freeCount（源码侧 NewStoreQueue.scala:178-187、755-756、758-768、854-856 与生成端口差异已记录）；设计规格 docs/spec/design/EnterSbufferQueue.md:43-44 已登记 full/freeCount 与 prefetch/vecValid 观察缺口，验证规格 docs/spec/verification/EnterSbufferQueue.md:422-423 保留 gap/out-of-domain 及承接方，当前签名全量 run=results/20261225T171904Z-f671555f 也无这些端口的可比较真实节点。缺失项为独立消费者合同或含该字段的新 top；下一动作：由设计 owner/上层 Sbuffer 提供接口合同，或导出包含 prefetch、vecValid、full、freeCount 的新 top 后补传递与值比较。当前不把端口缺失当作不适用。
```

## 后续动作与残余

- S-ASSERT-1、S-RESET-1、S-CREDIT-1、S-PTR-1 已在当前签名全量 `results/20261225T171904Z-f671555f` 的合法场景中获得独立 checker 比较与真实 nodeid 反证，状态更新为 `ruled-out`，适用范围限于已执行合法场景。
- S-ADMIT-1 保持 `out-of-domain`：非法 ready 前缀由适配层静态拒绝自检（`results/20261225T171904Z-f671555f` 中 `tests/test_scenario_templates.py::test_static_legal_domain_rejection` 与 `tests/test_env_selftest.py::test_envcheck_real_dut_illegal_ready_prefix_rejected` 均 PASS），不计入 DUT 动态反例；需 Sbuffer 接口合同确认 ready 前缀来源。
- S-OBS-1 保持 `unconfirmed`：prefetch、vecValid、full、freeCount 未导出到当前 top，需取得 Sbuffer 消费者合同或导出含该字段的新 top 后补测。
- 残余合同项 R-RESET-EDGE、R-RESET-DATA-OPEN、R-DOMAIN-LEGAL 仍为 open，不因本阶段 `ruled-out` 结论而关闭；本轮不声称任何 `rtl` 根因。
