
# BitMapFreeList static_review

## 逐源与待确认事项

本次按 `UTProject(action="inspect")` 盘点的三份 RTL 逐份核对：`BitMapFreeList.sv`（生成 RTL 的控制、状态、位宽与时序）、`FreeList.scala`（语义来源与断言）、`LoadQueueRAR.scala`（生产者/消费者合同）。静态推导表明复位初值、6 项环绕窗口、饱和前缀回填与 reservedMask 净更新在合法输入域内自洽。动态复核阶段已用当前全量 run `results/20261225T145143Z-70d777a6` 与定向区分运行 `results/20261225T145644Z-79736b10` 逐项复核候选：S-WRAP-1 与 S-REFILL-ORDER-1 由真实 DUT 多拍输出反证为 `ruled-out`，S-ASSERT-1 归为 `out-of-domain`（仅合法域外，承接调用者与验证侧），S-TIMING-1 已实测为拍初 windowCount 规则但仍因 BMF-CONTRACT open 保留 `unconfirmed`，S-CALLER-1 维持 `ruled-out`。所有行为依据仍为 inferred（BMF-CONTRACT open），且源码 7 条 XSError 未在生成 SV 中保留，合法输入域由环境/checker 强制；未声称硬件 PASS。

```yaml
kind: static_review
dut: "BitMapFreeList"
candidates:
- id: S-ASSERT-1
  source: BitMapFreeList/FreeList.scala
  line: 116
  hypothesis: FreeList.scala:116-122 的 7 条 XSError 不变量/输入检查（候选连续性、超分配、windowCount 容量、指针距离、保留位图与 freeBitmap 一致、缓存项去重与计数）在生成
    BitMapFreeList.sv 中全部缺失；若激励越出合法输入域（allocateCount 超过连续前缀或 freeBitmap 清掉已缓存位），DUT 不会报错而是静默产生覆盖/下溢等错误状态，可能造成伪结论。
  status: out-of-domain
  evidence: 静态复核确认：当前 BitMapFreeList.sv 全文件检索 assert/$error/$fatal/XSError 为 0 匹配，生成 SV 仍无运行期断言，FreeList.scala:116-122 的 7
    条 XSError 未保留。合法可达性：仅越出合法输入域可达；合法输入域约束来自 FreeList.scala:116-122 与 LoadQueueRAR.scala:143-166，验证规格 §3/§6 已将 S-OOD-OVERALLOC、S-OOD-FREEBITMAP
    列为 out-of-domain，设计规格 OBS-ASSERT/OBS-COUNTIN/OBS-FREEBITMAP 将合法域约束归验证侧与上层调用者。承接范围：上层调用者 LoadQueueRAR 保证 allocateCount
    来自 acceptedVec 且不超过连续前缀、维护 freeBitmap 保留位为 1/已分配位为 0；本验证侧 env/model/checker 在发射与比较前拒绝越域输入（当前全量 run results/20261225T145143Z-70d777a6
    中 tests/test_api_contract_selftest.py::test_request_legal_domain_relations、tests/test_env_selftest.py::test_checker_rejects_overallocated_request、tests/test_env_selftest.py::test_env_launch_rejects_bad_fields_and_domain_before_clock
    均 PASS）。本候选不执行非法域探针；若后续要求确认非法域响应，须先取得独立合同并另建 out-of-domain 探针记录实际输出，不计入合法功能通过。
- id: S-TIMING-1
  source: BitMapFreeList/FreeList.scala
  line: 90
  hypothesis: 回填资格只按拍初 windowCount 与 prefixCounts.last.last 判定（refillReq 90-92，生成 SV 1786-1788），不提前使用同拍 allocateCount 释放的空间；若调用者或独立预期认为同拍分配会立即扩大回填容量，窗口满/近满同拍分配+释放时可见
    offer 序列会相差拍数。
  status: unconfirmed
  run: results/20261225T145644Z-79736b10
  nodeids:
  - tests/test_scenario_cases.py::test_s_overlap_full_preedge_staggered_release
  evidence: 静态复核：FreeList.scala:90-93 与生成 SV 1786-1790 的 refillReq 只依赖 windowCount 寄存器与 prefixCounts，不含 io_allocateCount；windowCount
    更新 2599-2600 为拍初 windowCount + refillCount - allocateCount。动态区分实验（run results/20261225T145644Z-79736b10，nodeid tests/test_scenario_cases.py::test_s_overlap_full_preedge_staggered_release，PASS）：满窗拍同拍分配
    0..2 并释放高槽位 10，下一拍释放低槽位 6，随后观察到的有效槽位顺序为 (6,10)；若以同拍 allocateCount 腾出的空间回填则会是 (10,6)。另当前全量 run results/20261225T145143Z-70d777a6
    中 tests/test_scenario_cases.py::test_s_overlap_full、test_s_overlap_sustain、test_s_refill_full_suppress、test_s_refill_dedup_reserved
    均 PASS，逐拍比较有效前缀与独立模型一致。缺少：独立 confirmed 合同（BMF-CONTRACT 仍 open）判定目标语义是拍初 windowCount 还是同拍空间；故保留 unconfirmed，不把实测行为当作缺陷确认。下一实验：取得独立合同后按合同语义建立拍初/同拍对照模型并复跑该定向节点；若合同要求同拍扩容，则该实测序列即构成
    rtl 候选。
- id: S-WRAP-1
  source: BitMapFreeList/BitMapFreeList.sv
  line: 2591
  hypothesis: CircularQueuePtr 的 flag 位在生成 SV 中未保留（65-66 仅 3 位 headPtr_value/tailPtr_value），满窗（windowCount=6）与空窗（windowCount=0）均出现
    tail==head；若同拍分配+回填在 head/tail 值 4/5 附近使指针模 6 折回与 windowCount 净更新失配，窗口写指针可能覆盖尚未消费的已缓存槽位或留下陈旧槽位。
  status: ruled-out
  run: results/20261225T145143Z-70d777a6
  nodeids:
  - tests/test_scenario_cases.py::test_s_wrap_ring_rotate
  - tests/test_scenario_cases.py::test_s_wrap_multi_round
  - tests/test_scenario_cases.py::test_s_wrap_edge_slots
  - tests/test_scenario_cases.py::test_s_overlap_sustain
  evidence: 静态复核：生成 SV 65-66 确实仅保留 3 位 value 而无 flag，但 headPtr/tailPtr 更新 2236-2239、2591-2598 与 windowCount 更新 2599-2600 均由同一拍初计数和
    modulo-6 折回共同推进，占用判定使用 windowCount 而非指针相等。动态反证（当前全量 run results/20261225T145143Z-70d777a6）：tests/test_scenario_cases.py::test_s_wrap_ring_rotate
    PASS，head 覆盖 {0,1,2,3,4,5} 且在 head/tail 4/5 附近持续同拍 alloc1+refill1 跨越 5->0 回绕，输出序列 0..7 与独立模型逐拍一致；tests/test_scenario_cases.py::test_s_wrap_multi_round
    PASS，两轮各 96 个槽位 0..95 恰好交付一次、窗口无重复且每拍 checker 比较通过；test_s_wrap_edge_slots（0/95 边界）与 test_s_overlap_sustain（持续同拍分配回填）均
    PASS。未观察到覆盖未消费缓存槽位、陈旧槽位、重复或遗漏。适用范围：已执行合法多轮/回绕序列反证原假设的指针失配后果，不外推为全部未执行序列无缺陷；独立要求 BMF-CONTRACT 仍 open。
- id: S-REFILL-ORDER-1
  source: BitMapFreeList/BitMapFreeList.sv
  line: 1785
  hypothesis: refillSlotOH 依赖 7 级饱和前缀计数（countWidth=2，饱和于 3）与 precedingCount==rank 的等值选择；当 refillBitmap 含 3 个以上分散置位或高编号边界（slot
    63/64/95）时，可能存在高编号条目因最后一级饱和/折回逻辑而漏选、重选或顺序错误，导致窗口尾部回填非最低三个编号。
  status: ruled-out
  run: results/20261225T145143Z-70d777a6
  nodeids:
  - tests/test_scenario_cases.py::test_s_refill_multi_asc
  - tests/test_scenario_cases.py::test_s_refill_high_boundary
  - tests/test_scenario_cases.py::test_s_wrap_multi_round
  - tests/test_scenario_cases.py::test_s_wrap_edge_slots
  evidence: 静态复核：FreeList.scala:63-84 的 7 级 Hillis-Steele 饱和扫描对每位给出一位置位；rank 0..2 的 precedingCount==rank 在饱和到 3 时恰选择最低三个置位，生成
    SV 96-1785 的 0..95 选择链覆盖高编号条目且与推导一致。动态反证（当前全量 run results/20261225T145143Z-70d777a6，均真实 DUT 逐拍经 checker 比较）：tests/test_scenario_cases.py::test_s_refill_multi_asc
    PASS，同时释放 {6,7,20,95} 四个置位（超过 3 个且含 95），第一拍回填 6,7,20、下一拍回填 95，输出顺序与独立模型一致；test_s_refill_high_boundary PASS，释放 {63,64,95}
    按升序完整返回 63,64,95，7 位身份无截断；test_s_wrap_multi_round PASS，一次释放全部 0..95 并跨轮按升序回填交付所有槽位；test_s_wrap_edge_slots PASS，{0,95}
    按升序 0,95 回填。未观察到高编号漏选、重选或顺序错误。适用范围：已执行分散多点、3+ 饱和、63/64/95 及全位图序列反证原假设；独立要求 BMF-CONTRACT 仍 open。
- id: S-CALLER-1
  source: BitMapFreeList/LoadQueueRAR.scala
  line: 152
  hypothesis: 上层用 offset=PopCount(needEnqueue.take(w)) 索引 canAllocate/allocateSlot，稀疏 needEnqueue 且前序 lane 未接受时，offset 可能指向未被
    allocateCount 消耗的候选位置，造成 accept 的 enqIndex 与 DUT 消费前缀不一致。
  status: ruled-out
  run: results/20261225T145143Z-70d777a6
  nodeids:
  - tests/test_scenario_cases.py::test_s_capacity_zero
  - tests/test_scenario_cases.py::test_s_capacity_one
  - tests/test_scenario_cases.py::test_s_capacity_two
  - tests/test_scenario_cases.py::test_s_capacity_three
  - tests/test_scenario_cases.py::test_s_capacity_full
  evidence: 静态反证（维持）：canAllocate(r)=windowCount>r 为从 0 起的连续前缀（BitMapFreeList.sv:2649-2651），若某前序 needEnqueue lane 因 canAllocate(offset)=0
    被拒，则所有更大 offset 的后续 lane 也必为 0；已接受 lane 的 offset 严格递增且都小于最终 allocateCount=PopCount(acceptedVec)，因此 enqIndex 恰对应被消耗前缀的槽位，不构成本
    DUT 合法域内候选缺陷。动态佐证：当前全量 run results/20261225T145143Z-70d777a6 中 test_s_capacity_zero/one/two/three/full 均 PASS，DUT 输出 canAllocate
    始终为连续前缀 000/100/110/111 且与独立模型一致。承接：LoadQueueRAR 父块稀疏 lane 压力与多拍集成属于验证规格 S-OOD-UPPER-BLOCK（out-of-domain），由上层验证承接，不在本单
    top 验收范围。
sources:
- path: BitMapFreeList/BitMapFreeList.sv
  review: '逐段审阅当前盘点版本（2653 行）：端口与寄存器声明 46-68（freeBitmap 96 位、allocateCount 2 位、slot 7 位×3、canAllocate 3 位）；复位块 2541-2553（窗口初值
    0..5、head/tail=0、windowCount=6、reservedMask=96''h3F，与 FreeList.scala:40-49 一致）；组合候选读与 6 项环绕多路 69-95、2646-2648（headPtr
    取 0..5，rank1/rank2 值 6/7 折回 0/1，与 CircularQueuePtr 语义一致）；refillBitmap/饱和前缀计数/三 rank OH 选择 96-1785（前缀计数在 allocWidth=3 饱和，rank
    选择按 precedingCount==0/1/2，高编号条目同样覆盖到 slot 95）；refillReq 与 refillCount 1786-1790（rank0: count>0 且 windowCount<6；rank1:
    count>1 且 <5；rank2: count==3 且 <4，保证 windowCount+refillCount<=6）；窗口写优先级与写指针 1938-1943、2087-2092、2555-2590（rank2>rank1>rank0，活跃
    rank 的写指针互不相同）；head/tail 模 6 折回 2236-2239、2591-2598；windowCount 更新 2599-2600（3 位算术，合法域内保持 0..6）；reservedMask 更新 2243-2540、2601（(reserved
    & ~allocatedMask) | refillMask，候选位与回填位不相交）；canAllocate 输出 2649-2651（windowCount 阈值 0/1/2 与 >2）。生成文件仅含 always/initial 块，检索不到
    assert/$error/$fatal/XSError。静态未发现确定性控制、位宽或时序错误；疑点见 candidates，均需独立合同与后续动态实验确认。'
- path: BitMapFreeList/FreeList.scala
  review: 逐行审阅 24-123：参数约束 allocWidth>0 && size>=allocWidth（26），indexWidth=log2Ceil(96)=7，countWidth=log2Ceil(4)=2，windowSize=2*allocWidth=6（27-29）；IO
    32-36；复位初值 40-49（窗口 0..5、headPtr=0、tailPtr value=0 且 flag=true、windowCount=6、reservedMask 低 6 位）；readWindow/candidates/candidateValid
    50-57（candidateValid(r)=windowCount>r，连续前缀）；refillBitmap=freeBitmap & ~reservedMask 62；Hillis-Steele 饱和前缀计数 63-77（每级 +&
    后 Mux(sum>3,3,sum)，2 位输出不溢出）；refillSlotOH 78-84（precedingCount==rank，饱和到 3 使 rank 0..2 恰为最低三个置位）；refillReq 只使用拍初 windowCount
    与 prefixCounts.last.last 90-93，回填更新 94-99；head/tail/windowCount 同拍更新 100-102；allocatedMask/refillMask 与 reservedMask 净更新
    104-110；cachedMask 与 7 条 XSError 112-122。静态逻辑与设计规格 inferred 行为一致；关键未决：7 条 XSError 在当前生成的 BitMapFreeList.sv 中未保留（检索 0 匹配），且全部预期仍无独立
    confirmed 合同（BMF-CONTRACT open）。
- path: BitMapFreeList/LoadQueueRAR.scala
  review: 审阅生产者/消费者合同：实例化 BitMapFreeList(size=LoadQueueRARSize=96, allocWidth=LoadPipelineWidth=3) 117-120；freeBitmap := ~allocated.asUInt
    121（allocated 为 96 位 RegInit false，满足窗口缓存槽位 freeBitmap 保持 1 的前提）；allocateCount := PopCount(acceptedVec) 143-145；每 lane
    offset=PopCount(needEnqueue.take(w)) 152-154、enq.ready=canAllocate(offset) 155，仅 needEnqueue && canAccept 时 acceptedVec、allocated(enqIndex)、paddr/uop/released
    更新 158-181；canAllocate 为连续前缀（BitMapFreeList.sv:2649-2651）且 offset 随 accepted 前序 lane 单调，稀疏 lane 与 acceptedVec 计数一致（静态核验，见候选
    S-CALLER-1）；释放/撤销 191-218、release 更新 249-259 仅清 allocated，不改写 DUT 内部状态；lqFull/validCount 265-268 与 DUT 无关。未发现当前 DUT 合法输入域会被正常上层路径破坏的静态证据；同拍接受/释放集成与父块行为不属本单
    top 验收范围。
```

## 动态复核结果与后续实验

已按候选下一实验在既有全量与一次定向区分运行中核对：S-TIMING-1 的拍初 vs 同拍空间序列由 `tests/test_scenario_cases.py::test_s_overlap_full_preedge_staggered_release`（run `results/20261225T145644Z-79736b10`）区分并 PASS；S-WRAP-1、S-REFILL-ORDER-1、S-CALLER-1 引用当前全量 `results/20261225T145143Z-70d777a6` 的对应 nodeid 反证。仍需：取得独立 confirmed 合同关闭 BMF-CONTRACT 后重核全部 inferred oracle 与 S-TIMING-1 语义；若要求非法域响应，另行确认 S-ASSERT-1 的 out-of-domain 承接并另建探针，不计入合法功能通过。
