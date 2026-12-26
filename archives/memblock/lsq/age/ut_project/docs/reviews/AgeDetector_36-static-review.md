
# AgeDetector_36 静态候选审查

## 范围与依据

本审查最初对应静态 Bug 分析阶段，只做真实 RTL 源码与当前设计规格的静态核对；在 16-static_bug_validation 阶段已逐项复核两个候选的合法可达性、独立要求依据与当前签名全量证据（`results/20261225T143341Z-a38b40a0`，24 PASS / 0 FAIL，receipt 记录的 requested/declared seed 为 `289297`）。两个候选的合法触发在当前合同下均不可达，因此不新增动态仿真、不生成波形；未声称动态实验或 rtl 根因确认。已调用 `UTProject(action="inspect")` 确认本次盘点的两份 RTL：`AgeDetector_36/AgeDetector_36.sv`（SHA-256 `e394737d65a42339d64a91680f69b12bde7a703ede3046d6b50f85a0b360c29d`）与 `AgeDetector_36/LoadQueueReplay.scala`（SHA-256 `4991d110ed6c1f1095e7a29ddc5c911d171dd2373a2521b40a4f0a9157b3fe6b`）。对照文件为 `ut_project/docs/spec/design/AgeDetector_36.md`、`ut_project/docs/spec/verification/AgeDetector_36.md` 与工作区输入 `AgeDetector_36/design__age.md`；当前 `document_mode=derive`、`documents={}`，因此候选要求仍为 `inferred/open`，不冒充独立确认来源。

已知的 **12-entry 实际 RTL 与 40-entry `design__age.md` 合同冲突**保留为显式来源/范围差异，不在本审查中按 RTL 改平；`AGE-POOL` 继续为 `open`。

## 逐源分析

### AgeDetector_36/AgeDetector_36.sv

- **端口与状态规模**：模块第 46–55 行为 12-bit 端口（`io_enq_0/1/2`、`io_deq`、`io_ready`、`io_out`）；第 57–134 行声明 78 个年龄/对角寄存器 `age_0_0`..`age_11_11`，即 12 个对角有效位加 66 个严格上三角年龄位。设计规格正文写“66 个上三角年龄位（`age_0_0`..`age_11_11`）”，计数与实际寄存器声明不一致，记录为规格文字差异（不改变公开 `io_out` 观察通道）。
- **复位**：第 156–236 行与初始化块第 1010–1089 行在异步高有效 `reset` 下把全部 78 个寄存器清 0；复位期间不执行年龄更新。复位只清内部状态，`io_out` 仍由当前 `io_ready` 与年龄寄存器组合产生（第 1095–1239 行）。
- **状态转移与删除/入队优先级**：第 238–915 行的下一状态方程与 Scala `AgeDetector` 第 139–163 行逐项对应。`deq[i]` 经外层 `~io_deq[i]` 清空第 i 行；`deq[j]` 分支把 `age(i,j)` 置为 `thisValid_i`；入队分支使用 `~age_j_j & ~ParallelMux(...)`，在合法 one-hot 入队下实现旧项保持、新项为年轻项；同拍同 ID 删除优先由外层 `~deq[i]` 与 `isEnqueued` 中的 `~deq[i]` 实现。对角线在合法入队下按 `~age_i_i` 翻转；多端口同 ID 项仅影响合同禁止的非法重复入队，不作为合法触发。
- **顺序语义**：同拍多端口年龄由 `enq_1[i] & enq_0[j]` 与 `enq_2[i] & (enq_0[j] | enq_1[j])` 的“前序端口”项建立，端口 0 早于端口 1 早于端口 2，符合规格的端口顺序而非 ID 数值顺序。
- **输出组合与时序**：第 1095–1239 行 `io_out` 只引用 `io_ready` 与当前寄存的 `age_*`，不引用本拍 enq/deq 的 next-age，符合 `regOut=true` 的“当前寄存年龄组合选择”。对每对 (i,j)，i<j 使用 `age_i_j`，i>j 使用 `~age_j_i`，与 Scala `get_age` 和 `getOldest` 第 165–171 行一致；合法 ready 为存活子集时输出最老项 one-hot，空 ready 输出全 0。非法 ready 与删除后未撤回 ready 的 post-edge 属于规格声明的域外。
- **断言导出**：Scala apply helper 第 710 行的一热断言未出现在生成 RTL 中，`OBS-ASSERT` 仍未证明，必须由外部对 `io_out` 的比较承接。

### AgeDetector_36/LoadQueueReplay.scala

- **AgeDetector 类**（第 113–174 行）：`age(i)(j)` 定义为 entry i 早于 entry j；`get_age` 只读取上三角并以取反表示下三角；`isEnqueued(i, n)` 的 `take(n)` 语义使端口 k 只检查更早端口 0..k-1；`nextAge` 循环按 `isFlushed(i)`、`isFlushed(j)`、`isEnqueued(i)`、默认保持的优先级更新；`getOldest` 使用 `ready(i)` 与所有 `!ready(j) || get(i,j)` 的合取。逐项核对生成 RTL 未发现额外索引、位宽或极性偏差。
- **apply helper 与实例化**（第 176–187、625–729 行）：apply helper 固定 `regOut = true` 并输出 `valid = out.orR`；第 709 行按 rport 实例化 `AgeDetector(LoadQueueReplaySize / LoadPipelineWidth, ...)`；`getRemBits` 第 626–628 行按步长 `LoadPipelineWidth` 采样每 bank 的 12-bit 切片。上游 `s0_remEnqSelVec` 来自分配掩码，`s0_remFreeSelVec` 来自延迟释放掩码，`s0_remPriorityReplaySelVec` 来自 `replayEligible` 优先级子集；第 650–651 行已有“LRQ entry reused before age cleanup”错误检查。生产者的合法性约束属于上层责任，未发现 DUT 内部新增的静态控制/状态缺陷。
- **来源与规格不一致**：合同 `design__age.md` 第 3、34 行记录 40 entries，而实际 Scala 实例化表达式与实际 RTL 12-bit 端口、78 个寄存器一致地体现 12-entry 切片；该差异继续按 `AGE-POOL` 未决处理，需负责人确认。

## 来源与规格不一致（保留两侧证据）

| 项目 | 合同/规格一侧 | 实际 RTL/Scala 一侧 | 处置 |
|---|---|---|---|
| 池规模 | `AgeDetector_36/design__age.md:3,34`：40 entries、3 enq，不要误用 36 entries | `AgeDetector_36/AgeDetector_36.sv:49-54` 为 12-bit 端口，第 57–134 行为 12×13/2=78 个寄存器；Scala 第 709 行按 `LoadQueueReplaySize / LoadPipelineWidth` 实例化 | 保留双方证据，`AGE-POOL` 保持 `open`；不静默按 RTL 改合同，待负责人确认目标规模与对应 RTL |
| 内部年龄位数文字 | 设计规格第 8 行写 66 个上三角年龄位并列出 `age_0_0`..`age_11_11` | RTL 第 57–134 行实际 78 个寄存器（12 个对角位 + 66 个严格上三角位） | 记录为规格文字计数差异；内部寄存器不作为 oracle，公开输出观察不变 |
| 断言导出 | Scala 第 710 行要求 `ageOldest.valid` 时 one-hot 断言 | 生成 `AgeDetector_36.sv` 无该断言 | 保持 `OBS-ASSERT` 未证明，由外部 `io_out` 比较承接 |

## 候选静态假设

以下均为静态候选，`status` 只表示当前静态审查状态，不代表动态确认；本阶段未运行仿真、未生成波形，也不以占位证据填补缺失实验。

```yaml
kind: static_review
dut: AgeDetector_36
sources:
  - path: AgeDetector_36/AgeDetector_36.sv
    review: |
      已逐项核对第 46-55 行 12-bit 端口、第 57-134 行 78 个年龄/对角寄存器、第 135-155 行 thisValid 与入队掩码、第 156-236 行异步复位清空、第 238-915 行全部上三角下一状态方程、第 1095-1239 行组合输出。控制优先级、位宽、端口顺序、复位与 regOut=true 时序与 Scala AgeDetector 一致；发现 12-entry 与 40-entry 合同冲突、规格 66/78 计数文字差异、以及导出 RTL 缺少 Scala 一热断言。
  - path: AgeDetector_36/LoadQueueReplay.scala
    review: |
      已核对 AgeDetector 类第 113-174 行（age 上三角表示、isEnqueued 的端口前缀语义、nextAge 优先级、getOldest 选择）、apply helper 第 176-187 行、生产者与实例化第 625-729 行。生成 RTL 与类逻辑逐项一致；确认 apply helper 第 710 行一热断言未导出、第 709 行按 LoadQueueReplaySize / LoadPipelineWidth 实例化为 12-entry 切片，与 design__age.md 的 40-entry 文字冲突；未发现 DUT 内部额外控制或索引缺陷。
candidates:
  - id: S-POOL-1
    source: AgeDetector_36/AgeDetector_36.sv
    line: 49
    hypothesis: "怀疑实际 RTL 固定为 12 entries（12-bit 端口、78 个年龄/对角位），与 design__age.md 第 3、34 行的 40-entry 合同不一致；合法触发前提是按合同对索引 12..39 或完整 40 项池发起 enq/ready 选择，此时 RTL 无对应端口或状态可表示，AGE-POOL 无法满足。可证伪点：若负责人确认目标就是 12-entry 切片或提供 40-entry 参数化 RTL，则本项仅保留为已解释的范围冲突。"
    status: out-of-domain
    evidence: "当前层合法接口不可达：实际 RTL 仅导出 12-bit io_enq_0/1/2、io_deq、io_ready、io_out（AgeDetector_36.sv:49-55），合法驱动无法表达索引 12..39，因此 40-entry 契约在 AgeDetector_36 端口属域外；承接范围为设计/接口负责人确认目标规模与 40-entry RTL（AGE-POOL 保持 open，S-POOL-40 deferred/gap），本层不称该冲突已被动态排除。独立依据：design__age.md:3,34 记 40 entries，而 RTL:49-55 与 LoadQueueReplay.scala:709 体现实例化 12-entry 切片，设计规格 AGE-POOL 记 open。现有当前签名全量 results/20261225T143341Z-a38b40a0 的 tests/test_basic_api.py::test_pool_12_slots_reverse_fill_and_endpoints PASS 只证 12-entry 可观察域（槽位 0..11）；未安排新动态实验，待负责人确认 40-entry 目标/RTL 后可重开定向实验。"
  - id: S-RESET-OUT-1
    source: AgeDetector_36/AgeDetector_36.sv
    line: 1095
    hypothesis: "怀疑 io_out 为纯组合逻辑且不被 reset 门控；若 reset=1 时 io_ready 非零，输出可能非零而非被复位清零。合法触发前提：reset=1 且 io_ready!=0；当前 design__age.md 第 18-19 行与设计规格只把 reset 中 ready=0 列为合法输入域，因此该触发在现有合同下属域外。"
    status: out-of-domain
    evidence: "合法输入域外：design__age.md:19 与设计规格合法域明确 reset 中 enq/deq/ready 均为 0，设计规格复位观察边界同时说明 io_out 仍由 io_ready 与年龄位组合产生、只有合法 ready=0 才观察全 0，不把 reset 期输出 0 当作旧生命周期清除的唯一证明。承接范围：由消费者/系统负责人另行给出 reset 期间任意 ready 的输出合同后再定义定向样本；在此之前不比较、不采样、不计 PASS，保留 OBS-RESETOUT 域外，本项不称已排除。现有当前签名全量 results/20261225T143341Z-a38b40a0 的合法复位场景 tests/test_basic_api.py::test_reset_init_rebuild_order 与 tests/test_basic_api.py::test_active_reset_clears_and_rebuilds_reverse_order 均 PASS（reset=1 且 ready=0 后按新顺序重建比较）；仅作合法域证据，未运行 reset=1 且 ready!=0 的域外实验。"
```

## 观察精度与未证明义务

| id | 字段/行为 | 内部语义宽度 | 实际观察端口 | 消费者需要 | 判断 | 关闭条件/承接 | 影响 |
|---|---|---|---|---|---|---|---|
| OBS-OUT | 最老项 one-hot 选择 | 12-bit | `io_out[11:0]` | 上游按 one-hot/全 0 解释 rport 最老 eligible 项 | 已导出，可逐位比较 | 用独立有序 ID 模型逐拍比较全部合法样本 | 不证明三个 bank 实例的组合行为 |
| OBS-LIVE | 条目存活/占用状态 | 12 个对角位 `age_i_i` | 无公开 valid/occupancy | 上游需知道存活项并约束 `io_ready` 子集 | 未导出（隐藏义务） | 由上游 allocated 合同与合法输入域承接；直接验证需独立端口 | 本层不单独证明 occupancy/valid |
| OBS-AGE | 66 个严格上三角年龄关系 | 66-bit（另有 12 个对角位） | 无 | 仅供实现/调试 | 不作为 oracle | 不以内部寄存器或复制年龄矩阵作为 expected | 读取内部状态不能作为正确性证明 |
| OBS-ASSERT | 消费者一热断言 | Scala assert | 导出 RTL 无断言 | 消费者期望 `io_out` 在 valid 时 one-hot | 断言被裁剪，未启用 | 由实际 `io_out` 比较覆盖 | 不能依赖源码断言证明 one-hot |
| OBS-WIDTH | 池规模/索引边界 | 合同 40 entries vs RTL 12 entries | 12-bit 端口 | 上游当前只连接 12-bit 切片 | 参数冲突 open | 负责人确认 12-entry RTL 或 40-entry 参数化 | 池两端与索引边界未定，AGE-POOL 保持 open |
| OBS-RESETOUT | 复位期输出门控 | 组合输出 | `io_out[11:0]` 与 `io_ready` | 合法域要求 reset 中 ready=0 | 合法域外（S-RESET-OUT-1） | 取得独立消费者复位输出合同后再判定 | 不把 reset 期输出 0 当作旧生命周期已清除的证明 |

## 动态复核与后续实验

16-static_bug_validation 阶段对两个候选逐项复核合法可达性、独立要求依据和当前原件，结论如下：

1. **S-POOL-1 → out-of-domain**：合同 `AgeDetector_36/design__age.md:3,34` 记 40 entries，而实际 `AgeDetector_36/AgeDetector_36.sv:49-55` 仅 12-bit 端口、`LoadQueueReplay.scala:709` 实例化 12-entry 切片；合法驱动无法访问索引 12..39，40-entry 行为在当前层不可达。承接方为设计/接口负责人确认目标规模与对应 RTL；`AGE-POOL` 保持 `open`，验证规格 `S-POOL-40` 保持 `deferred`，本层 `S-POOL-RTL12` 仅在 12-entry 可观察域内计证据。当前签名全量 `results/20261225T143341Z-a38b40a0`（receipt `requested_seed=289297`、declared seed 一致）中 `tests/test_basic_api.py::test_pool_12_slots_reverse_fill_and_endpoints` 为 PASS，仅支持 12 槽 0..11 的实际选择；不声称验证了 40-entry 合同，也不为该候选新增全量仿真。
2. **S-RESET-OUT-1 → out-of-domain**：`design__age.md:19` 与设计规格合法域要求 reset 中 enq/deq/ready 全 0，且规格说明复位期 io_out 仍由 io_ready 与年龄位组合产生；reset=1 且 io_ready!=0 不属于合法输入域。`OBS-RESETOUT` 保持域外、不比较不采样不计 PASS；当前签名全量 `results/20261225T143341Z-a38b40a0` 中合法复位场景 `tests/test_basic_api.py::test_reset_init_rebuild_order` 与 `tests/test_basic_api.py::test_active_reset_clears_and_rebuilds_reverse_order` 为 PASS，只证明合法 ready=0 复位及释放后反向重建，不排除域外触发，也不据此改判。
3. **未安排定向实验的依据**：两个候选的合法触发都需要当前 12-bit 端口的越界索引或 reset 期间非零 ready，均被现行合同/接口宽度排除；判别 40-entry 行为需负责人提供 40-entry RTL/参数化，判别 reset 期输出需消费者提供独立合同。当前无真实失败节点，因此没有 `rtl` 候选、没有 `WaveInfo` 波形窗口证据，也不以静态怀疑冒充动态缺陷；receipt 记录 `waveforms: {}`，未使用历史或伪造波形。
4. **后续触发条件**：若负责人确认 40-entry 目标并提供对应 RTL，则重新盘点/静态审查并设计索引 12..39 与 0/39 两端的定向实验；若负责人提供 reset 期间任意 ready 的输出合同，则构造 reset=1 且 ready≠0 的定向样本与合法 ready=0 对照并检查是否需要修订合法域；若后续合法运行出现真实 FAIL，保留原始失败并按 `guide_doc/ut_waveform.md` 用真实节点与时间窗口 `WaveInfo` 归因。
