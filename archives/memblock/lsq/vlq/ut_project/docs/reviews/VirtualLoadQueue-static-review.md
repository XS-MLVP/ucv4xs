
# VirtualLoadQueue RTL 静态候选审查

本文件记录 5-static_bug_analysis 对已盘点真实 RTL 的逐源静态审阅。输入盘点由 UTProject(action="inspect") 得到，document_mode=derive、documents={}，三份来源为 VirtualLoadQueue/VirtualLoadQueue.scala、VirtualLoadQueue/LoadQueue.scala、VirtualLoadQueue/VirtualLoadQueue.sv。静态阶段只做源码级可证伪假设，不运行激励、不生成波形；16-static_bug_validation 的动态复核结论见文末，未将任何候选确认为 rtl。

## 判据与边界

- 对照 ut_project/docs/spec/design/VirtualLoadQueue.md 的观察边界、13 条 requirements 与 contract 推断条款；合同本身未获 owner 独立批准，因此结论保持 inferred，不当作独立正确性证明。
- 实际 top 观察面只看 VirtualLoadQueue/VirtualLoadQueue.sv 第 46–130 行；未导出的 canAccept、sqCanAccept、needAlloc、resp、lqFull、ldin.ready 不当作已测或必须存在。
- 合法输入域按设计规格与合同约束：容量活跃加预留不超过 120；WB 指向当前生命周期的已占用未完成槽位且同拍三路地址不同；dispatch 的 ROB 年龄在单环半区内；reset 期间输入 idle 且至少保持 6 拍并留空拍。
- 生成 RTL 中检索不到 assert、$error 或 $fatal（源码 XSError/assert 未保留），因此静态分析不能假设硬件会拒绝非法输入。

## 逐源分析

### VirtualLoadQueue/VirtualLoadQueue.scala

已逐行读取全部 289 行。

- 接口与观察边界：第 41–58 行定义 io，其中 redirect、enq（LqEnqIO）、ldin（3 路 DecoupledIO）、ldWbPtr、lqFull、lqEmpty、lqDeq、lqRedirect、lqRecoverStall；实际生成 top 只导出其中部分端口。第 52 行声明 lqEmpty，第 156 行赋值 io.lqEmpty := RegNext(validCount === 0.U)，但生成 top 没有 io_lqEmpty，形成 S-PORT-LQEMPTY。
- 状态与复位：第 68 行 allocated 为带初始值的 120 位寄存器（RegInit false）；第 69 行 robIdx、第 71 行 committed 为普通 Reg，无显式复位；第 70 行 isvec、76–77 行 debug_mmio/debug_paddr 在生成 top 中因无消费者被裁剪。allocated 的写入顺序为 entryCanEnq 置 1（第 174–195 行），之后 commitCount 清 0（第 210–215 行）与 needCancel 清 0（第 219–223 行）；同一拍优先级为取消/释放覆盖分配。合法域下新分配不会覆盖已占用槽位，且 enqCancel 排除同拍 redirect 取消的新请求。
- 指针与位宽：LqPtr 为 flag 1 位 + value 7 位，容量 120 非 2 幂。第 88–89 行 lastCycleRedirect/lastLastCycleRedirect 为两拍延迟；第 91 行 validCount、92 行 allowEnqueue、95–97 行 needCancel；第 99–107 行 enqCancel/enqCancelNum/lastEnqCancel/lastCycleCancelCount/redirectCancelCount；第 110–130 行 enqPtrExt 的 +enqNumber 与 -redirectCancelCount 回退，以及 isAfter 比较后的 deqPtrNext 下界钳位。按第 120 项取模回绕静态展开核对：+n 与 -(120-c) 的 flag 翻转与减借位一致，c=0 与 c=120 边界也自洽。
- 完成、释放与恢复时序：第 135–142 行 deqLookupVec/deqLookup/deqInSameRedirectCycle/commitCount；第 144–149 行两拍释放流水（commitCount 选批清 allocated，lastCommitCount 下一拍推进 deqPtr）；第 151–158 行 lqDeq、lqRedirect、ldWbPtr 与 lqRecoverStall 输出寄存器；第 156 行 lqEmpty 的 RegNext 与合同“上一拍指针距离为空”一致但无导出端口。第 234–263 行 WB 仅以 valid && !need_rep && updateAddrValid 置 committed，未检查 allocated 或 index<120；非法域由合同约束，列为 S-WB-UNALLOC。
- 静态未发现其他越界或位宽截断：enqCancelNum 与 enqNumber 的 8 位加和在合法容量 <=120 内不进位溢出；redirectCancelCount 8 位可容纳 old canceled + same-cycle canceled <=120；commitCount 4 位可表示 0..8。

### VirtualLoadQueue/VirtualLoadQueue.sv

已按控制、状态、位宽与时序逐段读取并交叉搜索，覆盖端口表、声明、取消与地址命中逻辑、释放与分配更新、WB 提交、复位与输出流水。

- 端口：第 46–130 行模块声明。输入 clock、reset、io_redirect_*、8 路 io_enq_req_0..7_*、3 路 io_ldin_0..2_*；输出 io_ldWbPtr_flag/value[6:0]、io_lqDeq_valid/bits[3:0]、io_lqRedirect_valid/flag/value[6:0]、io_lqRecoverStall。没有 io_lqEmpty、io_lqFull、canAccept、sqCanAccept、needAlloc、resp、ldin.ready；与设计规格观察边界一致，唯独合同 §1/§3 要求的 lqEmpty 缺失（见 S-PORT-LQEMPTY）。
- 取消逻辑：第 868–963 行 enqCancel_0..7 为 valid && redirect_valid && (level 同 slot 同 isFormer | 环形更年轻 | 同 entry 的 former 指向 latter)；第 9863–11171 行 needCancel_0..119 同一比较式并额外 & allocated_i。环形年龄式 (flag_a ^ flag_b ^ (value_a > value_b)) 在 RobSize=160/full value<160 半环合法域内与环形顺序一致；同 flag/value 不同 isFormer 按规则区分。
- 入队命中：第 1019–11171 行 enqUpBound 用 +numLsElem 得 7 位回绕值与 reverse flag；第 1066–11171 行 entryCanEnqSeq 对每个槽位展开 low<=i / i<up 的跨环条件，抽查 0、1、118、119 槽位与生成式一致；稀疏 lane 不产生洞，numLsElem=0 不命中。entryCanEnq 在第 1141 行等由 8 路 OR 得到，并排除 enqCancel。
- 分配更新：第 13844–14443 行 allocated_0..119 的次态为 ~needCancel & (commitCount 前缀清除后的保持/置位)。按 _GEN_150.._GEN_995、_GEN_270/_GEN_391/_GEN_512/_GEN_633/_GEN_754/_GEN_875/commitCount[3] 逐层核对：语义等价于对 i=0..7 依次 when(commitCount>i) 清 (deqPtr+i).value，再按 needCancel 清，再按 entryCanEnq 置；未发现可证伪的位宽/环绕缺口。deqPtr+i 的第 11177–11223 行归一化与 120 减法正确。
- 释放选择：第 11612–11647 行 _commitCount_T 与 deqLookup 用 deqLookupVec 的 8 个位置（含 full LqPtr 标志与 deqPtr 比较），逐项为 allocated & committed & (ptr != enqPtrExt(0)) & ~needCancel；第 11648–11661 行 commitCount 返回队头起连续真值个数 0..8。指针、计数与有效位宽匹配。释放两阶段时序对照合同 §3：轮次 N 选批并清 allocated，N+1 更新 deqPtr 并报告 lqDeq，符合合同以决策沿编号的 N/N+1；发报告同拍 ldWbPtr 与 lqDeq 同步。
- 指针运算：第 966–1015 行回退减法使用 8'h78=120 与 reverse flag，静态穷举边界 c=0、c=120、value=0/119 均得到正确 flag/value；第 978–1012 行加法与 120 取模减法同理。第 1444–1445 行 enqPtrExt 按 _GEN_8（isAfter）选择新尾或 deqPtrNext 下界，符合不落后于新释放头的合同。
- 恢复流水：第 14806–14809 行 lastEnqCancel_next_r 与 redirectCancelCount 捕获；第 22145–22155 行 lastCycleRedirect_valid、lastLastCycleRedirect_valid、io_lqRedirect_valid_REG、io_lqRedirect_bits_r、io_lqRecoverStall_REG。按边沿展开与合同 §4 表一致：N 取消并拉高 stall，N+1 捕获取消流数且 dispatch 必须停，N+2 回退尾部并给出 lqRedirect.valid/ptr，N+3 无新 redirect 时 stall 解除；连续/相邻 redirect 可由 lastLast 流水保住各自恢复响应。
- 复位与输出流水：第 13592–13842 行异步复位块复位 allocated_0..119、enqPtrExt_0、lastNeedCancel_0..119、lastEnqCancel_next_r、redirectCancelCount、lastCommitCount_next_r、deqPtr_r_*、io_lqDeq_bits_next_r；第 22145–22155 行所在 always @(posedge clock) 无复位，lastCycleRedirect_valid、lastLastCycleRedirect_valid、io_lqDeq_valid_REG、io_lqRedirect_valid_REG、io_lqRedirect_bits_r_*、io_lqRecoverStall_REG 均无复位，形成 S-RESET-PIPE。committed/robIdx 等普通 Reg 也不在复位块中，但 allocated 复位 0 且重新分配同拍清 committed、写 robIdx，合法空闲复位域内不继承旧状态；非法 WB 可提前置 committed（见 S-WB-UNALLOC）。
- WB 提交：第 15541–15543、15300 与第 21545–22144 行按 7 位 lqIdx 分别匹配 0..119，门控为 valid && !need_rep && updateAddrValid，同拍三路按 OR 汇合并保留未匹配项；输出端口仅提供 uop_lqIdx_value，未对 allocated 或越界 120..127 做检查，且生成 RTL 无断言；合法域由上游保证。
- 输出赋值：第 23161–23168 行 io_ldWbPtr/io_lqDeq/io_lqRedirect/io_lqRecoverStall 均为寄存输出；未发现组合直通或位宽裁剪错误。第 22147–22148 行 lqDeq_valid 与 lqRedirect_valid 寄存器更新相位与上述流水一致；无 lqEmpty 赋值端口可核对。

### VirtualLoadQueue/LoadQueue.scala

已逐行读取全部 363 行。该文件是父级 LoadQueue 集成与共享 Bundle/Helper，不是本 DUT top 的生成实现。

- LqPtr：第 36–60 行定义 LqPtr 扩展 CircularQueuePtr 与 addWrapCircles/isRotateBy；第 39–57 行非 2 幂加环绕按 entries=120 计算 maxWrapCount、wrapHit、wrapBase、flag 异或 wrapCount(0)，静态推演在 7 位 value 宽度下对 0..255 的 newV 结果正确；本 top 生成 RTL 使用等价自写回绕表达式，不调用该 helper。
- 父级连接：第 172–230 行 LoadQueue io 包含 lqFull、lqDeq、lqRedirect、lqRecoverStall、lqEmpty；第 235、258–266 行实例化并连接 virtualLoadQueue，其中第 261 行连 lqFull、第 265 行连 lqEmpty。父级源码期望 lqEmpty 存在，而生成 top 的端口表缺少它，支撑 S-PORT-LQEMPTY。
- 共享 Helper：第 73–139 行 rdataHelper/genRdataOH/newRdataHelper 等属于数据返回路径；第 85–87 行 LookupTree 三个分支均写 LSUOpType.unsign ## LSUOpType.W 却分别 ZeroExt 7:0、15:0、31:0，形成重复键；这不在 VirtualLoadQueue top 的任何端口或调用链上（生成 RTL 无 fuOpType/rdata 逻辑），列为 S-RDATA-UNSIGN（out-of-domain，承接 LoadUnit/LoadQueue 数据路径）。
- 其余 LoadQueue 子模块连接（RAR/RAW/Replay/Uncache）属于父级集成，不在本 DUT 顶层观察域，未发现影响本 top 的未连接或位宽问题。

## 静态审阅数据

```yaml
kind: static_review
dut: VirtualLoadQueue
sources:
  - path: VirtualLoadQueue/VirtualLoadQueue.scala
    review: >-
      逐行读取 289 行，核对 io 声明与生成 top 的观察边界、allocated/committed/robIdx 状态与复位域、
      LqPtr 7 位 value 加 1 位 flag 的 120 项非 2 幂回绕、needCancel/enqCancel 的 ROB 年龄与
      former/latter 规则、enqPtrExt 累加与 redirectCancelCount 回退钳位、commitCount 两拍释放流水、
      ldin 完成门控和输出寄存器相位。源码 lqEmpty 声明与赋值未导出到 top，列为 S-PORT-LQEMPTY；
      WB 缺少 allocated/越界检查但合同合法域排除，列为 S-WB-UNALLOC。未发现其他位宽或状态缺口。
  - path: VirtualLoadQueue/VirtualLoadQueue.sv
    review: >-
      逐段读取并交叉检索生成 top 的端口 46-130、取消与命中逻辑 868-11171、释放选择 11172-11662、
      allocated/指针更新 11780-14818、复位块 13592-13842、WB 提交与输出流水 15544-22156、输出赋值
      23161-23168。核对 120 项取模、8 路稀疏 lane 命中、needCancel 排除与连续前缀上限 8、两阶段
      释放 N/N+1、redirect 恢复 N..N+3、lastEnqCancel 与 redirectCancelCount 捕获、以及寄存输出
      与无复位流水寄存器。发现 lqEmpty 端口缺失与输出流水寄存器无复位两项候选；WB 域受限项列为
      out-of-domain。生成 RTL 未保留 assert/$error，不能依赖内部断言拒绝非法输入。
  - path: VirtualLoadQueue/LoadQueue.scala
    review: >-
      逐行读取 363 行，核对 LqPtr.addWrapCircles 的 120 项环绕算术、LqEnqIO/LoadQueue 对
      virtualLoadQueue 的连接（第 258-266 行含 lqFull 与 lqEmpty），以及 HasLoadHelper 的 rdataHelper。
      确认父级连接期望 lqEmpty 而生成 top 无该端口；rdataHelper 第 85-87 行存在三个重复
      unsign ## W 键且位于数据返回路径，不属于 VirtualLoadQueue top，列为 out-of-domain。
candidates:
- id: S-PORT-LQEMPTY
  source: VirtualLoadQueue/VirtualLoadQueue.scala
  line: 52
  hypothesis: 源码在第 52 行声明 lqEmpty 为输出并在第 156 行驱动 io.lqEmpty := RegNext(validCount === 0.U)，父级 LoadQueue.scala 第 218/265 行也保留并连接该端口，但实际生成
    top 的端口表没有 io_lqEmpty；因此合同 §1/§3 的 empty 时序要么因导出裁剪不可观察，要么合同已过期。
  status: unconfirmed
  evidence: '动态复核（16-static_bug_validation）：当前签名全量 results/20261225T165736Z-9c278adc（seed=17，54/54 PASS，full_selection=true）未绑定
    io_lqEmpty，实际 top 端口表（VirtualLoadQueue/VirtualLoadQueue.sv:46-130，SHA-256 fca2139930ccebe7d2c01f56927320debd59adba36eac4b9b14d714465b164f0）无该端口；UTProject(action="inspect")
    的源码 SHA-256 与运行回执 source_after 一致，cases.json 记录 waveforms=[]（waveform_errors: Native DUT produced no waveform），无真实失败 nodeid，无法用当前
    top 做区分性动态实验，也不能据此判为 rtl 或 ruled-out。缺独立依据：设计规格 OBS-LQEMPTY/VLQ-EMPTY 仍 open，验证规格 S-EMPTY-PORT 仍 deferred；需设计 owner/用户确认合同过期还是导出裁剪。下一实验：若
    owner 确认需验证，提供含 io_lqEmpty 的 top 或重新导出后，在合法分配→完成→释放序列上用定向节点核对 N+2 释放头推进与下一拍 empty 读出对应关系。'
- id: S-RESET-PIPE
  source: VirtualLoadQueue/VirtualLoadQueue.sv
  line: 22145
  hypothesis: 输出流水寄存器 lastCycleRedirect_valid、lastLastCycleRedirect_valid、io_lqDeq_valid_REG、io_lqRedirect_valid_REG、io_lqRedirect_bits_r_flag/value、io_lqRecoverStall_REG
    位于无复位的 posedge always 块（第 13592-13842 的异步复位块只复位 allocated/enqPtrExt/lastNeedCancel/lastEnqCancel/redirectCancelCount/lastCommitCount/deqPtr/lqDeq_bits_next_r）；若
    reset 在 redirect/释放流水在途时施加且释放后未留足空闲拍，旧的 valid/bits/stall 可在复位后残留 2~3 拍。
  status: ruled-out
  evidence: 动态复核（16-static_bug_validation）：在 inferred 合法复位合同（VirtualLoadQueue/design__virtual-load-queue.md#2 第 26 行：reset
    期输入 idle、保持至少 6 拍并留出空拍清空非复位观察流水；设计规格 VLQ-RESET precondition）内，当前签名全量 results/20261225T165736Z-9c278adc（seed=17，54/54 PASS，full_selection=true）的合法在途复位节点给出实际反证：tests/test_scenario_templates.py::test_template_s_reset_recover（恢复流水中施加
    reset，断言复位期间最多 1 个 lq_redirect_valid 且只在 reset 沿，post_reset lqRedirect_valid=0、lqRecoverStall=0、指针基线，并完成新生命周期释放）、tests/test_scenario_templates.py::test_template_s_reset_nosyncpipe（复位前带复位寄存器与无复位输出流水均非初态，断言
    reset 沿观察到旧 lq_deq_valid=1 或 lq_recover_stall=1，6 拍 idle reset 加 3 拍 settle 后 post_reset 全部输出回到空池基线并完成新释放）、tests/test_scenario_templates.py::test_template_s_reset_inflight
    与 tests/test_scenario_templates.py::test_template_s_reset_inflight_only（准备释放批次/纯在途复位后无旧 lqDeq 或指针泄漏，新事务从 0 号槽开始）均 PASS。旧值只出现在复位生效早期沿，未在复位释放后残留，故假设中“释放后残留
    2~3 拍”在合法域内不成立。假设要求的短于 6 拍复位、reset 期非 idle 或释放后不留空拍违反上述 inferred 合法前提，env.reset 亦拒绝 cycles<6，属域外刺激，不作为正常功能反例；若 owner 确认更短/非
    idle 复位合法，需重开定向实验。当前全量未采集波形（cases.json waveforms=[]），但无真实失败 nodeid，故不声明 rtl。
- id: S-WB-UNALLOC
  source: VirtualLoadQueue/VirtualLoadQueue.scala
  line: 244
  hypothesis: WB 完成分支无条件执行 committed(loadWbIndex) := true.B（第 244-245 行），未以 allocated 或 lqIdx.value < 120 门控；生成 RTL 第 21545-22144
    行也只按 7 位 lqIdx 比较 0..119 后置位。若上游发送指向未分配/越界/旧生命周期槽位的 WB，可提前把 committed 置位并影响后续释放。
  status: out-of-domain
  evidence: 动态复核（16-static_bug_validation）：承接与合法域判定不变。独立依据为 VirtualLoadQueue/design__virtual-load-queue.md#2 第 21-22 行：enabled
    writeback 只能指向当前生命周期拥有且未完成的槽位，同拍三路地址不同；top 已删除 WB 的 ROB/LQ-flag 身份字段，不要求拒绝 stale/wrong-epoch WB。实际 top（VirtualLoadQueue/VirtualLoadQueue.sv:110-121）仅导出
    valid/uop_lqIdx_value/updateAddrValid/need_rep，无身份字段可判，生成 RTL 也无 assert。当前签名全量 results/20261225T165736Z-9c278adc（seed=17，54/54
    PASS，full_selection=true）的合法激励由独立账本约束 WB 指向已分配当前生命周期且 lqIdx 在 0..119，未注入非法 WB；因此该候选不在本 top 合法功能域，不能动态确认或作为本层 FAIL。下一实验：在父级
    LoadQueue/上游写回协议层用非法 WB（未分配/越界/旧生命周期）验证外部保护责任，不在本 top 合法域随机注入。
- id: S-RDATA-UNSIGN
  source: VirtualLoadQueue/LoadQueue.scala
  line: 85
  hypothesis: 'HasLoadHelper.rdataHelper 的 LookupTree 第 85-87 行三个分支都使用 LSUOpType.unsign ## LSUOpType.W 作为键，却分别返回 ZeroExt(rdata(7:0))、ZeroExt(rdata(15:0))、ZeroExt(rdata(31:0))；重复键会使
    unsigned byte/half 的返回大小映射不可达或取错分支，可能使 LBU/LHU 数据返回错误。'
  status: out-of-domain
  evidence: 动态复核（16-static_bug_validation）：承接范围不变。VirtualLoadQueue/LoadQueue.scala 第 85-87 行的 rdataHelper 重复键位于父级数据返回路径；实际
    top 端口表 VirtualLoadQueue/VirtualLoadQueue.sv:46-130 无 fuOpType/rdata/opcode 端口，生成 RTL 无 rdata 选择逻辑，VirtualLoadQueue.scala
    也未调用 rdataHelper。当前签名全量 results/20261225T165736Z-9c278adc（seed=17，54/54 PASS，full_selection=true）所有节点均无法触达该路径，不能据此声称该候选已被动态排除。下一实验：在父级
    LoadQueue/LoadUnit 或独立数据路径验证中用合法 LBU/LHU/LWU 与有符号对照检查 rdataHelper 的键映射和返回位宽，再决定是否上报父级缺陷。
```

## 动态复核记录（16-static_bug_validation）

- 复核基线：当前签名全量 results/20261225T165736Z-9c278adc（seed=17，54 collected / 54 PASS，full_selection=true，manifest state=committed）；UTProject(action="inspect") 的三份 RTL SHA-256 与运行回执 source_after 一致（VirtualLoadQueue.sv fca21399...，VirtualLoadQueue.scala 086e2494...，LoadQueue.scala 92514a1c...），当前测试与 env 源码 SHA-256 亦与回执一致。cases.json 中全部节点 waveforms=[]（waveform_errors: Native DUT produced no waveform），无真实失败 nodeid。
- S-PORT-LQEMPTY：保持 unconfirmed。当前 top 无 io_lqEmpty 端口，全量未绑定该端口；无可观察路径，缺 owner 对合同与导出裁剪的独立确认，无法动态确认或排除。下一实验需 owner 确认并提供含端口 top 后，在合法分配→完成→释放序列核对 N+2 释放头与下一拍 empty。
- S-RESET-PIPE：在 inferred 合法复位合同（合同 §2 第 26 行）内 ruled-out。现有签名全量合法在途复位节点 tests/test_scenario_templates.py::test_template_s_reset_recover、tests/test_scenario_templates.py::test_template_s_reset_nosyncpipe、tests/test_scenario_templates.py::test_template_s_reset_inflight、tests/test_scenario_templates.py::test_template_s_reset_inflight_only 全部 PASS：旧 lq_deq_valid/lq_recover_stall 只出现在复位生效早期沿，6 拍 idle reset 后（含 settle 空拍）post_reset 输出回到空池基线且新生命周期正常释放；假设的“释放后残留 2~3 拍”在合法域内不成立。短于 6 拍复位、reset 期非 idle 或释放后不留空拍违反 inferred 合法前提（env.reset 拒绝 cycles<6），属域外刺激；若 owner 确认更短/非 idle 复位合法需重开定向实验。无真实失败 nodeid，未声称 rtl。
- S-WB-UNALLOC：保持 out-of-domain。合同 §2 第 21-22 行将合法 WB 限定为当前生命周期已占用未完成槽位且同拍三路地址不同，top 已删除身份字段；签名全量只在合法域驱动 WB，未注入非法 WB。承接父级 LoadQueue/上游写回协议层。
- S-RDATA-UNSIGN：保持 out-of-domain。rdataHelper 位于父级 LoadQueue/LoadUnit 数据返回路径，当前 top 无 fuOpType/rdata/opcode 端口且生成 RTL 无 rdata 逻辑；签名全量所有节点不可触达该路径。承接父级数据路径验证。
- 本轮未新增 RunToffee 运行（沿用当前已签名全量原件，未改动 RTL、测试或构建）；未调用 WaveInfo，因为没有真实失败 nodeid 且全量未录制波形；不把静态分析或 PASS 节点写成 rtl 根因确认。

## 后续实验与未决

1. S-PORT-LQEMPTY：由设计 owner/用户确认合同 §1/§3 的 lqEmpty 要求是否仍适用，或提供包含 io_lqEmpty 的 top；确认前保持设计规格 OBS-LQEMPTY/VLQ-EMPTY 的 open 与验证规格 S-EMPTY-PORT 的 deferred。
2. S-RESET-PIPE：若 owner 确认短于 6 拍或 reset 期非 idle 属于合法协议，则重开定向实验；当前按 inferred 合同已在合法域 ruled-out，不改变 VLQ-RESET 的 inferred 状态。
3. S-WB-UNALLOC 与 S-RDATA-UNSIGN：均为父级/上游承接的域外项；本 top 合法激励继续以独立账本约束 WB 指向当前生命周期且只使用 0..119 的 lqIdx；父级数据路径重复键留待父级/相关数据路径验证。
4. 源文件版本或导出端口变化时，按 UTProject(action="inspect") 的新 SHA-256 只重审受影响文件再 Check。
