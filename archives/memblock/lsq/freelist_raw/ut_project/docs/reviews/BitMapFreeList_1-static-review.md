
# BitMapFreeList_1 静态候选审查

## 审查范围与依据

- 本轮按 `UTProject(action="inspect")` 盘点结果逐文件审阅 3 份真实 RTL：`BitMapFreeList_1/FreeList.scala`、`BitMapFreeList_1/LoadQueueRAW.scala`、`BitMapFreeList_1/BitMapFreeList_1.sv`；对照 `ut_project/docs/spec/design/BitMapFreeList_1.md` 的 inferred/open 依据、层级责任、合法输入域与观察精度表。
- 阶段 16 已对下述静态候选完成合法可达性复核与定向动态验证：新增定向节点 `tests/test_static_candidate_targets.py::test_static_candidates_wrap_refillcap_mask_boundaries`（运行 `results/20261225T145804Z-64903891`，PASS），并核对了当前签名全量 `results/20261225T145147Z-dca6de79`（21 PASS / 0 FAIL）的既有原件与波形；三项候选均以真实运行/nodeid 与观察判为 `ruled-out`，无确认 RTL 缺陷、无新增 Bug 或伪造波形。
- 设计规格中 `R-SPEC-CONFLICT` 仍为 open：随附旧基线 `design__freelist.md` 与当前 `BitMapFreeList_1` 端口/微架构不一致，当前所有行为依据仍是 RTL 推断候选，静态审阅不把 RTL 推断升级为已确认要求。
- 导出 SV 不含 `FreeList.scala:116-122` 的 `XSError` 断言，非法输入不会被 DUT 运行时拦截；本审阅按 `LoadQueueRAW.scala:121,134,143-146` 的 producer 合法域核对，不把非法探针当作正常功能反例。

## 逐源审阅

### BitMapFreeList_1/FreeList.scala

- 参数与端口（L24-L36）：`size=56`、`allocWidth=3`、`indexWidth=6`、`countWidth=2`、`windowSize=6`；`io_freeBitmap[55:0]`、`io_allocateCount[1:0]`、`io_allocateSlot[2:0][5:0]`、`io_canAllocate[2:0]` 与导出 SV L46-L57 一致。
- 复位与状态（L38-L49）：`allocateWindow` 初始化为 [0..5]，`headPtr=0`、`tailPtr=0` 且 `tailPtr.flag=true`、`windowCount=6`、`reservedMask=0x3F`；复位后窗口与保留集合一致。
- 输出组合逻辑（L50-L57）：`readWindow` 用 `headPtr+rank` 的环形指针取值，`candidates` 取 rank 0..2；`candidateValid(rank)=windowCount>rank`，形成连续有效前缀，不组合依赖本拍 `freeBitmap`/`allocateCount`。
- 重填选择（L59-L84）：`refillBitmap=freeBitmap & ~reservedMask`；`prefixCounts` 用 `log2Ceil(56)=6` 级 Hillis-Steele 前缀和在每级饱和到 `allocWidth=3`，因饱和加法单调结合，可得到 `min(3, prefixCount)`；`refillSlotOH(rank)` 按 `precedingCount===rank` 选择第 rank+1 个空闲未保留槽位，rank 0..2 恰好对应最低编号三个空闲槽位。
- 重填资格与时序（L86-L102）：`refillReq(rank) = (saturated free count > rank) && (windowCount < windowSize-rank)`；`refillReq` 保持前缀性质，`refillCount=PopCount(refillReq)`；写入位置为 `tailPtr+rank (mod 6)`，rank 0..2 地址互不冲突；`headPtr += allocateCount`、`tailPtr += refillCount`、`windowCount += refillCount - allocateCount`。资格只用拍初 `windowCount` 与当拍 `freeBitmap`，满足一拍寄存延迟和容量不超 6 的静态检查。
- 保留位图（L104-L110）：`allocatedMask` 按 `allocateCount>rank` 清除 `candidates(rank)`，`refillMask` 加入 `refillSlotOH(rank)`；因拍初 `reservedMask` 仍包含本拍待消费候选，`refillBitmap` 不会同拍重复选中它们；合法域下 `allocateCount<=PopCount(canAllocate)` 保证 `windowCount` 不下溢。
- 断言（L112-L122）：`cachedMask` 与 7 条 `XSError` 在 Chisel 源码定义，但导出 SV 无对应断言，已按观察精度表记录为环境/独立模型承接项，不据此判定功能通过。

### BitMapFreeList_1/BitMapFreeList_1.sv

- 端口与参数（L46-L68）：导出端口与设计规格一致；寄存器位宽为 `allocateWindow_*[5:0]`、`headPtr_value[2:0]`、`tailPtr_value[2:0]`、`windowCount[2:0]`、`reservedMask[55:0]`。
- 候选输出（L69-L95、L1579-L1581）：`_GEN_0` 与 `_readPtrs_diff_T_*` 实现 `headPtr+rank` 模 6 取值；按 headPtr=0..5 逐值核对 rank 0/1/2 的回绕（headPtr=5 时 rank1→0、rank2→1；headPtr=4 时 rank2→0），条件 `$signed(diff)>-1` 与 5-bit 差值配合未发现静态错误；非 2 幂回绕已按 S-WRAP-1 纳入定向动态复核并由真实运行排除（见 candidates 证据）。
- 重填前缀与 OH 选择（L96-L993）：`refillSlotOH_selected_*` 的 `precedingCount` 条件与 Chisel 一致；`sum`、`_prefixCounts_*_T_1` 每级饱和为 2-bit 0..3；`refillSlotOH_selected_1_*`/`_2_*` 分别对应第 2/3 个空闲未保留槽位；OHToUInt 折叠（L1003-L1094、L1101-L1192、L1199-L1290）覆盖 0..55，省略的 bit 0/1/32 只出现在其二进制位恒 0 的折叠项中，静态检查未见位宽错接。
- 重填资格与写入（L994-L1002、L1095-L1198、L1312-L1347）：`refillReq_0/1/2` 分别对应 `count>0&&windowCount<6`、`count>1&&windowCount<5`、`count==3&&windowCount<4`；`_refillCount_T_2` 为三位 PopCount；写入 mux 对每个 `allocateWindow_i` 选择 rank2/1/0 且写指针不同，静态检查无同址覆盖；windowCount=4/5 且未保留空闲≥3 的边界已按 S-REFILL-CAP-1 定向动态复核并排除（见 candidates 证据）。
- 指针与计数更新（L1291-L1294、L1348-L1357）：`headPtr_new_value`/`tailPtr_new_value` 用 4-bit 中间量再做 5-bit 减 6 回绕；`windowCount` 用 3-bit 模运算，合法域下 `windowCount+refillCount<=6` 且 `allocateCount<=windowCount`，静态未见溢出/下溢；非 2 幂回绕与多拍序列已按 S-WRAP-1 复核排除。
- 保留位图更新（L1295-L1297、L1358-L1535）：`reservedMask & ~allocatedMask | refillMask` 展开为按 `io_allocateCount` 条件清位并 OR 三路 refill 掩码；同拍消费与重填组合的位图不变量按 S-MASK-1 以独立账本跨拍核对并排除。
- 复位（L1298-L1310、L1562-L1573）：异步高有效复位将 `allocateWindow` 复位为 0..5、指针为 0、`windowCount=6`、`reservedMask=0x3F`，与设计规格 R-RESET 推断一致。
- 输出有效位（L1582-L1584）：`io_canAllocate_0=|windowCount`、`_1=|windowCount[2:1]`、`_2=windowCount>2`，与 `windowCount>rank` 逐值一致；windowCount 4/5/6 的饱和盲区保留为观察限制，不把全 1 当作 4/5/6 的区分证据。

### BitMapFreeList_1/LoadQueueRAW.scala

- 实例与合法域（L117-L121、L132-L134）：`BitMapFreeList(size=LoadQueueRAWSize=56, allocWidth=LoadPipelineWidth=3)`；`freeBitmap := ~allocated.asUInt`；`allocateCount := PopCount(acceptedVec)`。
- 消费映射（L137-L175）：`offset=PopCount(needEnqueue.take(w))` 对 lane 0..2 最大为 2；`canAccept=canAllocate(offset)` 与 `allocateSlot(offset)` 只在 `needEnqueue(w)&&enq.ready` 时写入 `allocated(enqIndex)` 等状态，`acceptedVec` 的 lane 位置可稀疏但接受的压紧 offset 是连续前缀，符合本 DUT 合法域要求；`allocateCount=PopCount(acceptedVec)<=PopCount(canAllocate)` 静态成立。
- 释放/撤销与 lqFull（L183-L215）：释放与撤销通过清 `allocated` 位使下一拍 `freeBitmap` 重新为 1，DUT 只按普通空闲位重填；`lqFull := !canAllocate.head` 使用 `windowCount>0` 的饱和前缀首位。以上均为上层所有权/容量策略，不由本 DUT 单独证明；本轮未发现上层连接与 `FreeList.scala` 合同冲突。

## 静态候选与动态复核

阶段 16 新增并运行 `tests/test_static_candidate_targets.py::test_static_candidates_wrap_refillcap_mask_boundaries`（`results/20261225T145804Z-64903891`，PASS，1/1）：在合法 producer 域内覆盖 headPtr/tailPtr=4/5 与 allocateCount/refillCount=2/3 的全部组合、windowCount=4/5 且未保留空闲≥3 下的 allocateCount=0..3、以及同拍消费+重填周期；每拍与独立 `BitMapWindowModel` 比较且所有权账本闭合。当前签名全量 `results/20261225T145147Z-dca6de79` 补充既有多拍回绕、重填顺序与两轮全 56 槽位所有权证据；三项候选的最终状态与引用如下。

```yaml
kind: static_review
dut: BitMapFreeList_1
sources:
- path: BitMapFreeList_1/FreeList.scala
  review: 已逐项审阅 L24-L122 的参数/端口、复位初态、窗口读取、前缀和重填选择、指针与计数更新、reservedMask 和 XSError 断言；静态逻辑与设计规格 inferred 语义一致，未发现确定性静态缺陷，非 2
    幂回绕与同拍消费/重填组合留作候选 S-WRAP-1、S-REFILL-CAP-1、S-MASK-1 待动态核对；XSError 未导出到 SV 作为合法域环境承接项记录。阶段 16 动态复核后三项候选均由真实运行与波形观察排除（ruled-out），证据见
    candidates 及 results/20261225T145804Z-64903891、results/20261225T145147Z-dca6de79。
- path: BitMapFreeList_1/LoadQueueRAW.scala
  review: 已逐项审阅 L117-L121、L132-L134、L137-L175、L183-L215 的实例连接、freeBitmap=~allocated、allocateCount=PopCount(acceptedVec)、offset
    压紧选择和释放/撤销路径；合法域合同静态成立，未发现与 BitMapFreeList_1 端口或时序冲突的确定性缺陷；上层 allocated/lqFull 策略不在本 DUT 证明范围。阶段 16 的定向与全量真实运行均按该合法 producer
    域驱动，未出现与合法域合同相反的 DUT 行为；上层策略仍保持出域。
- path: BitMapFreeList_1/BitMapFreeList_1.sv
  review: 已逐项审阅 L46-L1585 的导出端口、寄存器位宽、readWindow 回绕、prefixCounts 饱和、refillSlotOH、refillReq/refillCount、写入 mux、headPtr/tailPtr/windowCount、reservedMask、异步复位和
    canAllocate 输出；静态核对未发现确定性位宽错接或控制错误，保留 S-WRAP-1、S-REFILL-CAP-1、S-MASK-1 三个候选用于合法激励动态复核，并记录 windowCount 4/5/6 饱和观察盲区与无导出断言的限制。阶段
    16 动态复核三项候选均为 ruled-out，证据引用定向运行 results/20261225T145804Z-64903891 与全量 results/20261225T145147Z-dca6de79 的真实 nodeid、波形窗口与观察。
candidates:
- id: S-WRAP-1
  source: BitMapFreeList_1/BitMapFreeList_1.sv
  line: 70
  hypothesis: 非 2 幂 size=6 的环形指针回绕由 5-bit 有符号差值与减 6 比较实现（L70-L95、L1000-L1002、L1095-L1200、L1291-L1294、L1348-L1355）；怀疑在 headPtr
    或 tailPtr 为 4/5 且同拍 allocateCount 或 refillCount 为 2/3 时，readWindow 取值或下一指针回绕可能错位。合法触发条件：合法 freeBitmap 下先分配 4 个槽位使 headPtr=4，再以合法
    allocateCount=3 跨过 6；另通过合法释放使 tailPtr 到 5 后触发 refillCount=3。后续实验：用独立窗口/FIFO 模型逐拍比较有效 allocateSlot 序列、canAllocate 前缀及后续重填位置。
  status: ruled-out
  evidence: 定向真实运行 results/20261225T145804Z-64903891 的 tests/test_static_candidate_targets.py::test_static_candidates_wrap_refillcap_mask_boundaries（PASS）以合法全空闲初态与独立
    BitMapWindowModel 逐拍比较，独立簿记确认实际到达 headPtr=4/5 与 allocateCount=2/3 的全部组合以及 tailPtr=4/5 与 refillCount=2/3 的全部组合；同轮波形 results/20261225T145804Z-64903891/waveforms/main/dut-0.fst
    在 t=12（pre headPtr=4、allocateCount=3、post headPtr=1）、t=14（pre tailPtr=4、refillCount=3、post tailPtr=1）、t=20（pre tailPtr=5、refillCount=3、post
    tailPtr=2）、t=28（pre tailPtr=4、refillCount=2、post tailPtr=0）等窗口均给出正确回绕且有效输出序列与独立模型一致，未见错位；当前全量 results/20261225T145147Z-dca6de79
    的 tests/test_scenario_templates.py::test_template_alloc_order_seq_full_fifo_legal_domain（PASS）亦覆盖 headPtr=5/allocateCount=3
    与 tailPtr=5/refillCount=3 的回绕，未出现反证。
- id: S-REFILL-CAP-1
  source: BitMapFreeList_1/BitMapFreeList_1.sv
  line: 994
  hypothesis: refillReq_0/1/2（L994-L998）用拍初 windowCount 与饱和空闲数决定重填，写入位置为 tailPtr+rank 模 6（L1001-L1002、L1095-L1200、L1312-L1347）；怀疑在
    windowCount=4/5 且空闲未保留槽位不少于 3 时，refillCount 或写入位置可能使窗口计数超过 6 或覆盖仍保留条目。合法触发条件：复位后消费到 windowCount=4 或 5，保持合法 freeBitmap
    且提供至少 3 个未保留空闲槽位，施加 allocateCount=0..3 的合法组合。后续实验：用独立窗口/所有权模型核对每拍 refill 后窗口计数、候选顺序和后续多拍输出。
  status: ruled-out
  evidence: 定向真实运行 results/20261225T145804Z-64903891 的 tests/test_static_candidate_targets.py::test_static_candidates_wrap_refillcap_mask_boundaries（PASS）在合法全空闲初态下由独立簿记确认到达
    windowCount=4 与 5 且未保留空闲候选≥3 的状态，并以合法 allocateCount=0/1/2/3 全覆盖比较（测试显式断言全部 wc4/wc5/un3+/a0..a3 组合命中）；同轮波形 results/20261225T145804Z-64903891/waveforms/main/dut-0.fst
    显示 t=4（pre windowCount=4、未保留空闲 50、allocateCount=2、refillCount=2、post windowCount=4）、t=8（pre windowCount=5、未保留空闲 46、allocateCount=2、refillCount=1、post
    windowCount=4）、t=18（pre windowCount=5、未保留空闲 34、allocateCount=3、refillCount=1、post windowCount=3）、t=24（pre windowCount=5、未保留空闲
    29、allocateCount=0、refillCount=1、post windowCount=6），窗口计数从未超过 6 且下一拍候选序列与独立模型一致；全量 results/20261225T145147Z-dca6de79 的
    tests/test_scenario_templates.py::test_template_refill_latency_start_of_cycle_qualification 与 test_template_alloc_order_seq_full_fifo_legal_domain
    亦 PASS。
- id: S-MASK-1
  source: BitMapFreeList_1/BitMapFreeList_1.sv
  line: 1358
  hypothesis: reservedMask 更新（L1295-L1297、L1358-L1535）在同拍按 allocateCount 清除候选位并 OR 入 refillMask；怀疑同拍消费与重填并发时，若位图清位/置位边界或指针与窗口内容不一致，可能导致某槽位被重复保留或丢失保留，进而在后续拍重复交付或漏交付。合法触发条件：windowCount>=3
    且存在未保留空闲槽位使 refillReq 有效，同拍施加合法 allocateCount=1..3，并交错释放/重填覆盖 0..55 多轮。后续实验：用独立所有权账本跨拍核对每个有效候选的空闲性、唯一性、范围 0..55 及多轮回收。
  status: ruled-out
  evidence: 定向真实运行 results/20261225T145804Z-64903891 的 tests/test_static_candidate_targets.py::test_static_candidates_wrap_refillcap_mask_boundaries（PASS）含至少
    4 个同拍 allocateCount>0 且 refillCount>0 的合法周期（如波形 results/20261225T145804Z-64903891/waveforms/main/dut-0.fst t=8 的 pre windowCount=5、allocateCount=2、refillCount=1、post
    windowCount=4，t=12 的 allocateCount=3、refillCount=3），独立所有权账本逐周期核对每个有效交付槽位空闲、范围 0..55、有效前缀内唯一且不在已持有集合，模型预测 reservedMask
    等于下一窗口槽位位集；当前全量 results/20261225T145147Z-dca6de79 的 tests/test_scenario_templates.py::test_template_ownership_rounds_two_full_slot_cycles（PASS）完成两轮全
    56 槽位交付/归还并覆盖槽位 0/5/6/55 与模 6 回绕，test_template_refill_order_ascending_unreserved_selection（PASS）覆盖 1/2/3/≥4 候选与低/高/非连续编号，均未观察到重复保留、丢失保留、重复交付或漏交付。
```

## 观察精度与未证明范围

- `windowCount` 为 3-bit 内部寄存器，导出 `canAllocate_0..2` 只表达 `windowCount>rank` 的饱和前缀；4/5/6 单拍不可区分，需由独立模型和连续多拍序列闭合，不以输出全 1 反推具体计数。
- `allocateWindow[0..5]` 的 rank>=3 尾部、`headPtr/tailPtr` 内部值与 `reservedMask` 无直接导出端口，只能通过合法候选序列与独立模型间接核对；`FreeList.scala:116-122` 的 `XSError` 未保留在导出 SV，非法输入不作为正常功能反例。
- 上层 `LoadQueueRAW` 的 `allocated` 生命周期、enqueue 接受/撤销、地址/掩码写入与 `lqFull` 策略不在本 DUT 证明范围；旧基线文档中的回收通道/`validCount`/`empty` 行为不适用当前 RTL，保持未验证/出域。
- 阶段 16 已执行定向运行 `results/20261225T145804Z-64903891` 与全量运行 `results/20261225T145147Z-dca6de79`；所有动态 PASS 仍仅针对 `inferred` 候选语义（`R-SPEC-CONFLICT` 保持 open），不构成独立确认的硬件验收，旧基线与上层行为保持未验证/出域。
