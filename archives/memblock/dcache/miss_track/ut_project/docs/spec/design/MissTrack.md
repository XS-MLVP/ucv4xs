
# MissTrack 设计规格

本文件记录本次 MissTrack 真实 RTL 单元验证的范围约定、输入盘点结论、责任边界、主要风险、覆盖目标与退出约定。需求细节、行为分组、检查点和场景由后续阶段在对应规格中逐步补全；本阶段不提前编写全量用例，也不声称已完成验证。

## 1. 本次 DUT、参数与版本

- **DUT**：`MissTrack`（DCache load/miss 中层推测 miss 历史表）。
- **实际验证 RTL 顶层**：`MissTrack/MissTrack.sv` 的 `MissTrack`，同次构建包含 `MissTrack/RRArbiter4_MissTrackEntry.sv`（`MissTrack/filelist.f` 列出这两个文件）。`MissTrack.scala` 为生成该 RTL 的 Chisel 源码，`DCacheWrapper.scala` 为实例化与上下游连接来源。
- **输入身份**（来自 `UTProject(action="inspect") / ut_project/results/input_inventory.json`；本次已核对，文件内容与 inspect 一致，未覆盖）：
  - `MissTrack/MissTrack.sv`: `3cfdd5c5d9d63414c060dcdf6d6a51f0b19ec28c1faf6f3a88b7d9cf8f7708ee`
  - `MissTrack/MissTrack.scala`: `c6f17dc6beaa994c031bdaf52bf74e9bfd8c10f71d9966eb0f400ae20f525d7d`
  - `MissTrack/RRArbiter4_MissTrackEntry.sv`: `fad8b63bac4dba9644eb7a329cec3791f8339aa59d6e59ae5a5fe8dc7c224f0c`
  - `MissTrack/DCacheWrapper.scala`: `c52c521b927b8a6519d8e589baf6f612d7f606bf8c9fa47ee61ea6e0cd2beb4b`
- **工程入口**：`ut_project/workspace.json` 登记 `MissTrack` 的 testbench 为 `misstrack`、environment 为 `env/__init__.py`、tests 为 `tests`、`design_spec` 为 `docs/spec/design/MissTrack.md`、`verification_spec` 为 `docs/spec/verification/MissTrack.md`；根 fixture 为 `conftest.py`，`toffee.toml` 指向 `dut` 包，`pytest.ini` 配置 `tests` 与 `scenario`/`selftest` 标记。
- **实际参数/生成配置**（由 RTL 端口与内部寄存器宽度核对，属于 inferred，不是端口清单以外的独立规格）：
  - 生成 SV 无模块级可覆写 parameter；固定生成配置为 DefaultConfig 相关参数。
  - 表项数 16（`entries_0..entries_15`）；每项含 `valid`、8-bit `idx`、44-bit `src_vline`（`vaddr[49:6]`）、2-bit `way_index`（4 way）。
  - 3 条 load lane（`io_loads_0..2`）；每条有 50-bit `s0_vaddr`、`s0_valid`、`s2_valid`、50-bit `s2_bits_vaddr`、4-bit `s2_bits_way`。
  - 输入：`io_install_valid`、50-bit `io_install_bits_vaddr`、4-bit `io_install_bits_way`；`io_invalidate_valid`、8-bit `io_invalidate_bits_idx`、4-bit `io_invalidate_bits_way`；全局 `io_clear`；异步高有效 `reset`。
  - 输出：仅有 `io_spec_0`、`io_spec_1`、`io_spec_2`（每 lane 1 bit，表示本拍允许推测 miss 请求）；`resident`、`filterHit`、`mshr_id`、`nextVictim` 等为内部信号或性能计数，不导出到本 DUT 顶层。
  - 事件构成：`install` 1 个 + 每 lane `s2` 训练 3 个，共 4 个候选事件，经 `RRArbiter4_MissTrackEntry` 单端口插入。

## 2. 输入资料盘点与冲突

本次 `document_mode=derive`，`input_inventory.json` 中 `documents={}`；工作区根目录 `MissTrack/` 还提供以下资料文件，但在本阶段均未被登记为独立确认文档：

- `MissTrack/design__README.md`
- `MissTrack/design__functional-points-miss-track.md`
- `MissTrack/verification__README.md`
- `MissTrack/verification__miss-track-20261024.md`

**已发现的关键版本冲突（必须保留两侧证据，不按 RTL 擅改文档期望）**：上述功能点与 2026-10-24 报告描述的 MissTrack 具有 8 个事件（1 install + 4 alloc + 3 training）、5-bit hash、`pending`/`mshr_id`/`age`/`retained` 状态、外部 `valid/candidate` 双输出，并引用 `MissTrackDut.v` 与 `RRArbiter8_MissTrackEntry.sv`。本次实际 RTL 只有 4 个事件（install + 3 条 s2 训练）、按完整虚行（`vaddr[49:6]`）精确匹配、无 hash/pending/mshr_id/age/retained 状态、使用 `RRArbiter4_MissTrackEntry`、顶层仅有 3 个 1-bit `io_spec_*` 输出。该冲突使本 DUT 的现有文档不能作为本 RTL 的 confirmed 独立依据，后续规格以 `inferred` 记录并从 RTL/上下游补建候选，必要时保持 `open` 等待设计 owner 确认。

## 3. 责任边界与合法输入域

- **本层责任（MissTrack）**：维护最多 16 项已确认 L1 resident 历史表；根据 3 条 load 的 s0 查询在下一拍产生 s1 预测并驱动 `io_spec_*`；响应 `install`、s2 训练、`invalidate`、`clear` 与异步复位；完成事件合并、已有表项维护、单端口轮转插入与 victim 选择。输入/输出单位为一个 cache line（`vaddr[49:6]`，64B block）。
- **上游/下游承接**：
  - `install` 来自 `DCacheWrapper` 对 MainPipe `misstrack_install` 延迟一拍的寄存器输出（`DCacheWrapper.scala:1433-1463`）；`invalidate` 来自 tag/meta 写握手；`clear` 来自延迟后的 error；`loads` 来自各 load lane 的 `io.mtrack`；`io_spec_w` 送往各 lane 的 `specmiss`。
  - 真实 miss 处理、在途事务去重、MSHR 管理由 MissQueue 负责；MissTrack 仅提供 advisory 历史预测，不负责 tag/data 阵列、probe、refill 或真正 miss 的准确判定（`MissTrack.scala:54-61` 注释）。
  - 顶层仅导出 `io_spec_*`，内部 resident/pending 等分类与性能计数不构成端口契约；若消费者需要未导出字段，只能标记未证明并记录承接方，不得改 RTL 补端口。
- **合法输入域（候选/inferred，待后续规格确认）**：
  - `install` 与 s2 训练仅在 `way` 为 one-hot（`PopCount(way)==1`）时构成合法事件；多 bit `way` 被 RTL 忽略（`MissTrack.scala:101-112`）。
  - `invalidate` 以 `idx` 与 4-bit `way` 掩码选择 resident 表项（`(inv.way & way).orR`）；`clear` 全局清表并抑制同拍 `io_spec_*`。
  - s0 有效查询应在下一拍产生 s1 决策（真实 load 流水在 s0 有效后的下一拍消费 s1）；异步复位清空表项与 s1 寄存器，因此无复位后 retained 气泡依赖。s2 训练与 install 可同拍发生，竞争单插入端口并按 RRArbiter 轮转授权，未获授权事件直接丢弃（不排队）。
  - 未明确为合法的域（例如多 bit way、同一 lane s0/s2 时序、并发事件组合的期望优先级）在后续阶段按 inferred/open 处理，不把端口压力当作正常功能反例。

## 4. 主要风险与未决项

1. **文档与 RTL 版本不一致（高风险）**：现有功能点/历史报告对应另一版 MissTrack 实现；若直接沿用旧 MT-FP ID 和旧测试期望会产生错配。后续所有要求须注明依据状态，默认 `inferred`；design owner 逐条确认前不得写 `confirmed`。
2. **无独立签核规格**：`design__README.md` 明确“整理入口，设计确认待完成”，功能点条目不等同已签核微架构规格；本轮只能建立候选规格并按工作流实测，最终报告必须如实披露未确认范围。
3. **观察点受限**：DUT 顶层只导出 1-bit `io_spec_*`，resident/pending/内部表状态不可直接观察；验证只能通过输出与后续可观察行为检查，内部语义需由独立模型推断并以端口可观察结果为准。
4. **同拍事件竞争与组合**：install/s2 训练/invalidate/clear/s0 查询并发时存在合并、遮蔽、插入仲裁与输出抑制等交叉；需在后续规格中建立类别 × 结果域矩阵与有区分性的成对样本，避免只测单事件。
5. **替换策略与 age 缺失**：实际 RTL 使用“优先最低索引空槽，否则按 nextVictim 轮转”的 victim 策略；旧文档的 age/最老替换描述不适用于本次 RTL，需按源码重新建模并核对。
6. **复位与 X 态**：采用异步高有效复位；复位后表项与输出应确定，无旧版 retained 无复位风险；仍需在真实运行中核对复位期间/复位后新身份查询。
7. **覆盖口径**：旧报告的行/分支/toggle 数字属于旧 RTL，不能作为本次证据；toggle 不作为通过标准（`verification__README.md` 第 3 节），但所有原生零点和功能 bin 缺口需逐项审阅归因。

## 5. 覆盖目标

- **功能覆盖**：为 MissTrack 的查询/预测、事件与仲裁、表项维护/替换、失效/清除/复位等行为族建立语义化覆盖组（对应参考历史中的 `miss_track.spec/event/table/lifecycle` 结构，但按本次实际 RTL 重新定义），只在实际比较通过后采样；目标覆盖全部已定义行为族、关键结果域与有区分性的交叉。
- **原生覆盖**：按 `guide_doc/ut_coverage.md` 采集并审阅当前签名全量的原生行覆盖；行覆盖目标为所有可达物理行命中，零点逐项给出合法激励缺口或依据充分的不适用/残余理由；branch/toggle 同轮采集并逐零点审阅，不把 toggle 百分比当作通过标准。
- **退出时口径**：功能覆盖、原生覆盖与场景执行均以当前签名运行与原始产物为准；不伪造、不复制旧 RTL 数字，不通过删除 bin、降低 goal、缩小交叉或扩大排除取得绿色结果。

## 6. 验收口径与退出约定

- **本次任务口径**：按 `user_instruction` 与 full configured scope，目标是完成 MissTrack 的真实 RTL 单元验证（Toffee 环境、仿真运行、功能正确性与覆盖验证）；正式判定区分：
  - **硬件验证通过**：全部已声明 active 场景真实执行，独立 oracle 比较与完成义务闭合，真实 FAIL/ERROR/INCOMPLETE 均已归因，覆盖目标与残余披露满足工作流要求，且未确认要求已明确列出（未确认项不能冒充 PASS）。
  - **允许披露未完成范围的报告交付**：若最终存在未确认要求、覆盖缺口或设计失败，可以按工作流交付如实披露这些范围与证据的报告，但报告不得声称硬件通过，也不得把 FAIL/INCOMPLETE/UNCONFIRMED 记为 PASS；是否需要仅报告交付的放宽须由用户确认，本阶段按完整验证目标推进。
- **执行约定**：
  - 后续阶段必须使用真实原生 DUT（`BuildToffeeDUT`）、真实运行（`RunToffee`）与独立 expected；不使用演示 DUT 或纯 Python 替身，不提前宣称未执行场景通过。
  - 测试只描述事务场景，优先复用 Toffee 的 Driver/Monitor/Scoreboard 与覆盖能力；已实现测试不得保留 `assert False` 占位或放宽断言掩盖失败；合法输入下真实设计失败保留 FAIL 并归因。
  - 每阶段按 Check 诊断修复，通过 `SetCurrentStageJournal` 记录实际工作与证据，先 Check 通过再推进；证据与报告统一引用本次签名运行、精确 nodeid、波形窗口与来源位置，不覆盖已签发回执/原始波形/失败证据。
  - 残余项需写明原因、影响、证据、承接方与关闭条件；必验项未验证或未确认不因登记为残余而自动豁免，也不能因工作流结束改写结论。

## 7. DUT 功能与端口理解（本阶段候选，依据状态见结构化 requirements）

本节依据实际生成 RTL `MissTrack/MissTrack.sv`、Chisel 源码 `MissTrack/MissTrack.scala`、`MissTrack/RRArbiter4_MissTrackEntry.sv` 与 `MissTrack/DCacheWrapper.scala` 的本次输入版本补建候选功能理解。由于 `document_mode=derive` 且现有 `MissTrack/design__*`、`verification__*` 文档与本 RTL 存在版本冲突（见第 2 节），本节与 YAML 中所有条目均为 `inferred` 或 `open`，不得当作 `confirmed` 独立依据；结构化 `requirements`、`behavior_groups`、`checkpoints` 是同一份理解的可检查形式。

### 7.1 时钟、复位与端口

| 信号 | 方向 | 位宽 | 语义与责任 |
|---|---|---|---|
| `clock` | 输入 | 1 | 上升沿触发所有 DUT 寄存器；无时钟使能或门控端口 |
| `reset` | 输入 | 1 | 异步高有效复位；清空全部 entries、previousInvalidate/previousClear、s1Resident/s1Sampled 与 nextVictim；`RRArbiter4` 的 lastGrant 不在复位域内 |
| `io_loads_{0..2}_s0_valid` | 输入 | 1 | 各 load lane 的 s0 查询有效样本，单拍语义，无 ready/背压 |
| `io_loads_{0..2}_s0_vaddr` | 输入 | 50 | s0 虚地址；匹配键取 `vaddr[49:6]`（完整虚行） |
| `io_loads_{0..2}_s2_valid` | 输入 | 1 | 各 load lane 的准确 resident-hit 训练有效（来自 LoadPipe `io.mtrack.s2`） |
| `io_loads_{0..2}_s2_bits_vaddr` | 输入 | 50 | 训练虚地址；`idx` 与 `src_vline` 由此派生 |
| `io_loads_{0..2}_s2_bits_way` | 输入 | 4 | 训练 way；one-hot 才接受，多 bit/全 0 忽略 |
| `io_install_valid` | 输入 | 1 | 主流水完成安装（wrapper 延迟一拍），无 ready |
| `io_install_bits_vaddr` | 输入 | 50 | 安装虚地址 |
| `io_install_bits_way` | 输入 | 4 | 安装 way；one-hot 才接受 |
| `io_invalidate_valid` | 输入 | 1 | tag/meta 写握手产生的失效请求 |
| `io_invalidate_bits_idx` | 输入 | 8 | 失效 set 索引，按 `entry.idx` 相等匹配 |
| `io_invalidate_bits_way` | 输入 | 4 | 失效 way 掩码，支持多 bit；与 `1 << way_index` 按位与非 0 即命中 |
| `io_clear` | 输入 | 1 | 延迟 error 产生的全局同步清除，并抑制当前拍 `io_spec` |
| `io_spec_{0..2}` | 输出 | 1 | 各 lane 的“允许推测 miss 请求”指示；本 DUT 唯一导出输出 |

无 `ready`、无握手、无背压、无 flush/redirect 端口；所有输入都在上升沿采样或参与当前拍组合输出。位宽与方向以生成 RTL 顶层声明 `MissTrack.sv:46-74` 为准。

### 7.2 行为摘要与时序

- **编码与槽身份**：`idx = {XOR(vaddr[47:12] 的 2-bit 对), vaddr[11:6]}`（8-bit），`src_vline = vaddr[49:6]`（44-bit），`way_index = OHToUInt(way)`（2-bit）；`sameSlot(a,b)` 为 `a.idx == b.idx && a.way_index == b.way_index`。表中 16 项 `entries_0..15` 每项含 `valid/idx/src_vline/way_index`。
- **S0→S1 预测**：t 拍对每条 lane 用 `s0_vaddr[49:6]` 与所有有效表项 `src_vline` 精确比较；恰好 1 项匹配且 t 拍 `io_clear=0` 时 `s0Resident=1`，否则 0（无匹配或 ≥2 匹配均为 0）。t 拍末保存 `s1Resident <= s0Resident`、`s1Sampled <= s0_valid`；t+1 拍输出 `io_spec = !s1Resident && s1Sampled && !io_clear`。
- **候选事件**：每拍最多 4 个事件：事件 0=install；事件 1..3=lane0..2 的 s2 训练。install 需 `valid && PopCount(way)==1 &&` 无同拍重叠 invalidate；训练需 `s2_valid && PopCount(way)==1 && !previousClear &&` 无同拍与上一拍 overlapping invalidate。
- **同槽合并与优先级**：按事件序号消除同槽后续事件（install > lane0 > lane1 > lane2）；不同槽事件保留。
- **已有槽维护**：canonical 事件与现有有效表项同槽时只刷新 `src_vline`，保持 `valid/idx/way_index`，不进入插入仲裁也不推进 `nextVictim`；同拍被 invalidate 命中的表项清 `valid`。
- **新槽插入**：不同槽 canonical 事件在 `!io_clear` 时进入 `RRArbiter4_MissTrackEntry`，每拍至多 1 个获授权写入 victim 槽，其余直接丢弃不排队；`lastGrant` 无复位，未获授权候选与复位后初始获胜者属于 `open`。
- **victim 选择**：若 `maintained`（含同拍 invalidate 后）存在无效槽，选最低索引无效槽；否则选 `nextVictim`；写入后 `nextVictim = victim==15 ? 0 : victim+1`；`io_clear` 与 `reset` 将 `nextVictim` 清 0。
- **invalidate / clear / reset**：invalidate 按 `idx` 相等与 way 掩码清表项，并抑制同拍/下一拍训练重叠事件；clear 清空全部 valid 与 `nextVictim`、阻塞同拍插入、当前拍组合拉低 `io_spec`、置 `previousClear` 抑制下一拍 s2 训练；异步 reset 清空所有 DUT 寄存器（除 RRArbiter lastGrant）。
- **时序可见性**：事件在采样沿更新表，下一拍 s0 查询可见；`io_spec` 在查询后一拍出现并受当前拍 `io_clear` 组合影响。

### 7.3 上下游责任与合法输入域（候选）

- **producer/consumer 关系（`DCacheWrapper.scala:1433-1469`）**：`install` 为 `mainPipe.io.misstrack_install` 经一拍 `RegNext` 后的 `delayedInstall`；`clear` 为 `mainPipe.io.error.valid || ldu.map(_.io.lsu.resp.bits.error_delayed).reduce(_||_)` 经一拍 `RegNext` 的 `delayedClear`；`invalidate.valid = tagWrite.fire || (metaWrite.fire && !metaWrite.bits.meta.coh.isValid())`，`idx = metaWrite.bits.idx`，`way = metaWrite.bits.way_en`；`misstrack.io.loads(w) := ldu(w).io.mtrack`；`ldu(w).io.specmiss := misstrack.io.spec(w)`。
- **责任边界**：MissTrack 只维护 advisory 历史表并输出 `io_spec`；真实 miss 判定、在途事务追踪与去重由 MissQueue 承接，准确命中由 LoadPipe S2 承接；顶层无 `resident/filterHit/mshr_id/nextVictim` 输出。
- **合法输入域假设（inferred/open）**：install 与 s2 训练在 way 为 one-hot 时视为合法事件，多 bit/全 0 way 被 RTL 忽略但是否出现于真实 producer 尚待确认；invalidate way 为 4-bit 掩码可多 bit；s0/s2 无 ready，按单拍有效驱动；s2 与 install 可同拍并竞争单端口；非 one-hot way 和并发组合的期望优先级不得把端口压力当作正常反例。
- **上游 idx 对齐缺口**：`invalidate.bits.idx` 来自 `metaWrite.bits.idx`，而 DUT 的 `get_dcache_idx(vaddr)` 是 XOR 折叠；二者在真实 DCache 中是否同一索引约定尚无独立文档确认，保留 `open`（见 7.5）。

### 7.4 观察点精度清单

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-001 | `io_spec` 预测指示 | 3 × 1 bit | `io_spec_0..2` | LoadPipe `ldu.io.specmiss`（wrapper 1449 行） | 已导出，可直接逐拍观察 | 与独立模型逐拍比较通过 | 本层 | 唯一硬件输出信用 |
| OBS-002 | 16 项 entries 内容（valid/idx/src_vline/way_index） | 内部 16 × (1+8+44+2) | 无直接端口 | 上层不需要内部字段（wrapper 只连接 io.spec） | 未导出，只能经后续 s0 查询的 `io_spec` 间接推断 | 查询响应序列与独立模型一致；不把内部状态当作 expected | 本层 | 内部字段正确性仅间接证明，需明确残余 |
| OBS-003 | `nextVictim` 4-bit 替换指针 | 内部 4 bit | 无端口 | 上层无直接消费 | 未导出，只能经填表/替换后的查询结果间接观察 | 填表/替换/clear 序列与模型一致 | 本层 | 替换策略只能间接验证 |
| OBS-004 | RRArbiter `lastGrant` 2-bit | 内部 2 bit，无复位 | 无端口 | 无直接消费 | 语义未建立（`open`），多候选获胜者不可独立确定 | 设计 owner 确认初始状态/轮转规则后补定向证据 | 本层/RRArbiter | 并发多候选精确期望未证明，不得宣称已验证 |
| OBS-005 | `filterHit`、XSPerf 计数 | 组合/仿真统计 | 无端口 | 性能统计非端口契约 | 依据 wrapper 未连接判断为非功能端口义务（inferred） | 由性能统计层承接，不作为 PASS 依据 | 上层性能统计 | 不计入功能通过范围 |
| OBS-006 | 旧文档 pending/mshr_id/age/retained/valid/candidate | 本 RTL 不存在 | 无端口 | 旧版消费者合同不适用于本次 RTL | 与本次 RTL 冲突，不写成要求，保留 open 冲突证据 | 设计 owner 确认版本取舍 | 待 owner | 旧文档不得作为 expected 或 confirmed 依据 |

### 7.5 未确认项与下一步

| 项 | 来源/缺口 | 当前状态 | 下一步 |
|---|---|---|---|
| 版本冲突：旧文档 8 事件/5-bit hash/pending/mshr_id/age/retained/valid+candidate vs 实际 RTL 4 事件/完整虚行精确匹配/仅 io_spec | `MissTrack/design__functional-points-miss-track.md`、`MissTrack/verification__miss-track-20261024.md` 与实际 RTL、生成 RTL 不一致 | open（保留两侧证据） | 向设计 owner 请求与当前 RTL 对应的独立签核规格；确认前全部保持 inferred/open |
| 多匹配时 `io_spec` 语义 | MT-REQ-004：RTL 给 1，旧 MT-FP-005 称 multi 抑制 valid=0 | open | 请 owner 确认；确认前双期望记录 |
| 气泡查询无 retained 结果 | MT-REQ-005：RTL s1Sampled 每拍更新，旧 MT-FP-009 称 retained 复用 | open | 请 owner 确认预期 |
| RRArbiter 复位后初始状态/多候选获胜者 | MT-REQ-011：`lastGrant` 无复位 | open | 请 owner 确认；定向测试不依赖固定初始优先级 |
| 上游 invalidate idx 与 get_dcache_idx 约定 | DCacheWrapper 传 `metaWrite.bits.idx`，DUT 由 vaddr XOR 派生 idx | inferred/open | 请 owner 确认 wrapper/meta index 与 MissTrack 编码一致 |
| 无独立签核规格 | `MissTrack/design__README.md` 明确“设计确认待完成” | open | 请求独立微架构合同后重启确认；不得用本轮自写文档写 confirmed |

### 7.6 本阶段来源清单

- 生成 RTL：`MissTrack/MissTrack.sv`（端口 46-74，事件/查询 148-702，表维护/仲裁 703-810，always 时序/异步复位 812-1178，initial 复位初始化 1269-1345，RRArbiter 实例 1351-1397，io_spec assign 1398-1400）。
- Chisel 源码：`MissTrack/MissTrack.scala`（IO 65-72，表维护/仲裁/victim 90-182，性能计数 184-193）。
- 仲裁器：`MissTrack/RRArbiter4_MissTrackEntry.sv`（端口 46-67，轮转选择 86-98）。
- 上下游连接：`MissTrack/DCacheWrapper.scala`（配置 74-80，wrapper 连接 1433-1469）。
- 冲突/历史参考（不作为本 RTL confirmed）：`MissTrack/design__README.md`、`MissTrack/design__functional-points-miss-track.md`、`MissTrack/verification__README.md`、`MissTrack/verification__miss-track-20261024.md`。

### 7.7 行为族归属与未分类来源留项（3.1）

- 16 条要求全部归入 5 个行为族：G-INTERFACE（MT-REQ-001/002）、G-QUERY（MT-REQ-003/004/005）、G-EVENTS（MT-REQ-006/007/008）、G-TABLE（MT-REQ-009/010/011/012/016）、G-LIFECYCLE（MT-REQ-013/014/015）；不存在未归属要求，也未使用“其他”兜底族。
- 3.2 澄清后新增 MT-REQ-016，将 RRArbiter4 中可从已知 lastGrant 独立判定的轮转授权顺序从 MT-REQ-011 的 open 初始状态中拆出；MT-REQ-011 仅保留复位后初始 lastGrant 未知这一 open 残余。
- 未分类/不作为本次 RTL 确认依据的来源留项（保持 open，待设计 owner 提供与当前 RTL 对应的独立签核规格后重新核对与分类）：
  - `MissTrack/design__functional-points-miss-track.md`：旧版 8 事件/hash/pending/mshr_id/age/retained/valid+candidate 功能点，与本次实际 RTL 冲突，未映射到任何 confirmed 要求。
  - `MissTrack/verification__miss-track-20261024.md`：旧 RTL 的历史验证报告，版本不一致，不构成本次证据或要求来源。
  - `MissTrack/design__README.md`：声明“设计确认待完成”，仅为入口说明，无独立行为条款。
  - `MissTrack/verification__README.md`：历史验证说明（toggle 不作通过标准等），不构成本次确认要求。
- 非功能性能统计（`MissTrack/MissTrack.scala#L184-L193` 的 `filterHit`/XSPerf 计数，OBS-005）：非端口契约，由上层性能统计承接，不建立功能行为族，不计入功能通过范围。
- `RRArbiter4_MissTrackEntry` 的 `lastGrant` 无复位/初始状态属于 MT-REQ-011 的 open 残余，归入 G-TABLE，未另立行为族。

### 7.8 功能点定义与可独立判定拆分（3.2）

下表逐条澄清 requirements 的可独立判定承诺、合法前提、可观察结果/时序与来源状态；只定义拟观察与拟比较，不提前要求实际采样或运行。响应结果实际由后续验证规格场景与独立模型比较，不读取 DUT 内部状态作为 expected。

| 需求 | 可独立判定的承诺 | 合法前提 | 可观察结果与时序 | 来源/依据 |
|---|---|---|---|---|
| MT-REQ-001 | 端口、地址与槽编码固定（src_vline=vaddr[49:6]，idx=XOR 折叠，way_index=OHToUInt；无 ready/背压） | 顶层端口按声明连接；install/s2 的 way one-hot 为合法事件 | 仅 io_spec_0..2 可观察；上升沿更新、异步 reset | MissTrack.sv#L46-L74 / inferred |
| MT-REQ-002 | 端口契约仅为 io_spec；内部表/指针/性能计数不导出 | 合法输入历史 | 只比较 io_spec；内部字段不作 expected | MissTrack.scala#L54-L72 / inferred |
| MT-REQ-003 | 唯一匹配→下一拍 io_spec=0；无匹配→下一拍 io_spec=1；idle 见 MT-REQ-005、多匹配见 MT-REQ-004 | s0_valid=1，t 拍 io_clear=0，表由已接受事件维护 | s0 在 t 拍采样，t+1 拍 io_spec 反映；t+1 拍 clear=1 强制 0 | MissTrack.scala#L114-L125 / inferred |
| MT-REQ-004 | ≥2 个同 src_vline 有效表项时按 RTL 候选 io_spec=1（旧文档称 multi 抑制），冲突保持 open | 两条同 src_vline 有效表项 | t+1 拍 io_spec；双期望记录，不写 confirmed | MissTrack.scala#L114-L118 / open |
| MT-REQ-005 | s0_valid=0 后一拍 io_spec=0，无 retained 气泡复用 | s0_valid 可为 0 | t+1 拍 io_spec=0 | MissTrack.scala#L121-L123 / open |
| MT-REQ-006 | install 事件需 valid、one-hot way 且同拍无重叠 invalidate；已有槽刷新 src_vline，新槽进入仲裁；多 bit/全 0 忽略 | install 来自延迟主流水；one-hot 合法 | 采样沿更新，下一拍查询可见；clear 拍被抑制 | MissTrack.scala#L90-L103 / inferred |
| MT-REQ-007 | s2 训练需 s2_valid、one-hot way、上一拍 clear=0、同拍/上一拍无重叠 invalidate | s2 来自准确命中；one-hot 合法 | 采样沿生效；被抑制条件成立时不训练 | MissTrack.scala#L104-L112 / inferred |
| MT-REQ-008 | 同槽按 install > lane0 > lane1 > lane2 只保留首个；不同槽均保留 | 同拍 4 候选事件 | 组合合并，一次写入 | MissTrack.scala#L127-L136 / inferred |
| MT-REQ-009 | 已有效槽只刷新 src_vline，不占插入端口、不动 nextVictim；同拍 invalidate 使 valid=0 | 同槽已有有效表项，事件已过过滤 | 采样沿更新，下一拍查询可见 | MissTrack.scala#L139-L152 / inferred |
| MT-REQ-010 | 新槽 canonical 事件在 !io_clear 下竞争单端口，至多 1 个写入 victim 槽，其余直接丢弃不排队 | 槽不在有效表；!io_clear | 采样沿写入，下一拍查询可见 | MissTrack.scala#L154-L159 / inferred |
| MT-REQ-011 | 复位后初始 lastGrant 未知，首次多候选获胜者无独立确定期望；单请求授权后 lastGrant 可确定 | 复位后同拍多候选；!io_clear | 仅经后续查询间接推断获胜槽；保持 open | RRArbiter4#L86-L98 / open |
| MT-REQ-016 | 已知 lastGrant 后从其后一通道起按 0→1→2→3→0 选首个有效请求；有授权才更新 lastGrant；刷新/落选不移动 | 已知 lastGrant；!io_clear | 授权同拍写入；下一拍仲裁使用新 lastGrant | RRArbiter4#L86-L98 / inferred |
| MT-REQ-012 | victim：存在无效槽取最低索引，否则取 nextVictim；写入后 nextVictim=victim+1 mod 16；clear/reset 置 0 | 插入授权存在；maintained 含本拍 invalidate 结果 | 与插入同沿生效 | MissTrack.scala#L160-L182 / inferred |
| MT-REQ-013 | invalidate 按 idx 相等且 way 掩码按位与结果非 0 清 valid；抑制同拍与下一拍重叠训练 | idx 8-bit、way 4-bit 掩码 | 采样沿生效，下一拍查询可见 | MissTrack.scala#L78-L145 / inferred |
| MT-REQ-014 | clear 清全部 valid、nextVictim=0、阻塞插入、当前拍 io_spec=0、s0Resident 捕获 0、置 previousClear 抑制下一拍训练 | clear 可单拍/连续，与其他事件并发时优先 | 同沿生效；当前拍组合抑制输出 | MissTrack.scala#L84-L180 / inferred |
| MT-REQ-015 | 异步 reset 清 entries/previous*/s1/nextVictim；释放后表空、io_spec=0 至新查询；RR lastGrant 不在复位域 | reset 任意时刻；释放后输入合法 | 异步生效；释放后按新状态运行 | MissTrack.scala#L74-L123 / inferred |

合取检查：MT-REQ-003 的无匹配放行已在 statement 与 C-003 comparison 中显式化；MT-REQ-014 的 clear 拍 s0_valid 捕获时序已在 C-014 中显式化；MT-REQ-016 的轮转顺序与 MT-REQ-011 的初始未知已分列，避免把可验证轮转与未确认初始状态混为一项。

### 7.9 检查点设计：有效相位、独立比较与完成义务（3.3）

本层检查点仅从顶层已导出端口 `io_spec_0..2` 与输入历史观察；内部 entries/nextVictim/lastGrant/filterHit 不可见（OBS-002..005），只能通过后续 s0 查询的 `io_spec` 间接推断，不得作为 expected。无 ready/背压，因此固定拍关系：t 拍 posedge 采样输入/事件；s0 查询响应在 t+1 拍有效（受 t+1 拍 `io_clear` 组合抑制）；t 拍事件的表更新对 t+1 拍发起的 s0 查询在 t+1 拍采样后于 t+2 拍响应。

| 检查点 | 需求 | 拟激励与合法前提 | 有效观察相位 | 独立比较 | 完成义务 | 未决/残余 |
|---|---|---|---|---|---|---|
| C-001 | MT-REQ-001 | 全端口位宽、地址位段、way 编码向量 | posedge 采样；下一拍读 io_spec | 独立模型编码 + 端口声明对照 | vaddr 位段/way 编码与 3 lane 均覆盖并逐拍比较 | inferred，待独立合同 |
| C-002 | MT-REQ-002 | 命中/未命中/clear/reset 输入历史 | 全运行逐拍采样 | io_spec 序列对独立模型 | 内部字段仅作残余/承接，不作 expected | inferred |
| C-003 | MT-REQ-003 | 唯一匹配、无匹配、clear 抑制对照 | t 查询→t+1 io_spec | 唯一→0；无匹配→1；clear→0 | 3 lane 均覆盖并结清每次查询 | inferred |
| C-004 | MT-REQ-004 | 同 src_vline 两条有效表项 | t 查询→t+1 io_spec | RTL 候选 1 vs 旧文档 0 双期望 | 仅双期望记录，不写 confirmed PASS | open |
| C-005 | MT-REQ-005 | 有效→s0_valid=0→恢复查询 | 空闲后一拍 io_spec=0 | s1Sampled=上一拍 s0_valid | 序列与恢复查询均比较 | open |
| C-006 | MT-REQ-006 | one-hot/非法 way、重叠 invalidate/clear | t 事件→t+1 查询→t+2 响应 | 独立事件模型 | 各合法性分支执行且确认无副作用 | inferred |
| C-007 | MT-REQ-007 | 3 lane one-hot 与各抑制条件 | t s2→t+1 查询→t+2 响应 | 逐抑制条件独立模型 | 3 lane × 抑制条件矩阵完成 | inferred |
| C-008 | MT-REQ-008 | 4 路同槽与不同槽组合 | t 事件→t+1 查询→t+2 响应 | install > lane0 > lane1 > lane2 | 同槽仅一次更新、不同槽均保留 | inferred |
| C-009 | MT-REQ-009 | 刷新、刷新与 invalidate 同拍 | t 事件→t+1 查询→t+2 响应 | 仅刷新 src_vline、不动 nextVictim | 新旧行与失效优先均已确认 | inferred |
| C-010 | MT-REQ-010 | 单/双候选新槽、clear 同拍 | t 事件→t+1 查询→t+2 响应 | 至多一次插入、落选丢弃 | 落选槽后续查询不可见 | inferred（获胜者依 011/016） |
| C-011 | MT-REQ-011 | 复位后首次多候选 | 复位释放后 t→后续查询 | 任一有效获胜通道的开放集合 | 记录 open 观察并提交 owner | open |
| C-012 | MT-REQ-012 | 填满、失效后插入、满表轮转、clear、刷新 | t 插入→t+1 查询→t+2 响应 | 最低空槽 / nextVictim+1 mod16 / clear 0 | 5 类 victim 路径与全部受影响行查询 | inferred |
| C-013 | MT-REQ-013 | 单/多 bit 掩码、错 idx、训练抑制 | t invalidate→t+1 查询→t+2 响应 | idx 相等且 way 掩码按位与结果非 0 | 5 类清除/抑制与对照行完成 | inferred |
| C-014 | MT-REQ-014 | 单/连续 clear 与 s0/s2/install 并发 | t 当前拍 io_spec 组合；t+1 查询 | 清空/抑制/下一拍训练抑制 | 并发矩阵与 clear 拍 s0 捕获时机 | inferred |
| C-015 | MT-REQ-015 | 非时钟沿异步 reset | 置高期间与释放后各拍 | 全状态复位（除 lastGrant） | reset 期间、释放首拍、install 后均比较 | inferred |
| C-016 | MT-REQ-016 | 单请求定 lastGrant 后的多通道组合 | t 仲裁→t+1 查询→t+2 响应 | 0→1→2→3→0 轮转与更新条件 | 4 起始位置、部分请求、保持、刷新/落选不移动 | inferred，待 owner 确认 |

观察精度与未决范围（3.3）：

- 本方案仅定义拟激励、拟观察与拟比较，尚未执行实际采样或运行，不构成 checked 或 PASS；后续在 `docs/spec/verification/MissTrack.md` 安排 active/deferred 场景、结果域与行为矩阵。
- OBS-001 `io_spec_0..2` 是唯一可直接逐拍观察的硬件输出信用；OBS-002 entries、OBS-003 nextVictim、OBS-004 lastGrant 不可导出，只能经后续查询的 `io_spec` 间接确认，不得由测试读取内部信号作为 expected；OBS-005 `filterHit`/XSPerf 为上层性能统计承接，不作功能判据；OBS-006 旧字段（pending/mshr_id/age/retained/valid/candidate）本 RTL 不存在，不建立检查点。
- 未决项 C-004（多匹配语义 open）、C-005（无 retained open）、C-011（复位后初始 lastGrant open）、C-016（轮转顺序 inferred 待 owner 确认）在后续验证规格中单列范围与处置，不得写成已确认通过。
- 统一完成义务：每个已接受查询在 t+1 拍被比较、每个已接受事件在下一拍可见（至迟 t+2 查询响应）后结清；每个检查点覆盖 stimulus 所列全部合法边界与至少一个对照样本；逐 lane 全通道比较，确认无额外响应或副作用。

### 7.10 来源、功能要求与检查点复核（3.4.2）

核对范围与依据：

- 本次 `document_mode=derive`，`ut_project/results/input_inventory.json` 的 `documents={}`，没有已登记的非空输入文档，因此不创建逐行映射（3.4.1 由框架跳过）；旧版 `MissTrack/design__*`、`verification__*` 为冲突/未分类来源（见 7.7），不补造逐行映射。
- 逐条对照生成 RTL `MissTrack/MissTrack.sv`（端口 46-74；事件/s0 查询/canonical 148-702；maintained/victim/插入 703-810；always 时序/异步复位 812-1178；initial 复位初始化 1269-1345；RRArbiter 实例 1351-1397；io_spec assign 1398-1400）、Chisel 源码 `MissTrack/MissTrack.scala`（74-194）、`RRArbiter4_MissTrackEntry.sv`（86-98）与 `DCacheWrapper.scala`（74-80、1433-1469）。
- 分组/要求/检查点一致性：5 个 behavior_groups 覆盖全部 16 条 requirement（G-INTERFACE 001/002、G-QUERY 003/004/005、G-EVENTS 006/007/008、G-TABLE 009/010/011/012/016、G-LIFECYCLE 013/014/015），每条 requirement 有唯一关联 checkpoint（C-001..C-016），且 checkpoint 的激励、观察相位、比较与完成义务与所属 requirement 表达同一行为；未发现未归属要求、孤立 checkpoint 或错链。
- 原文多独立要求核对：旧版功能点/历史报告中与本 RTL 不同的 8 事件/alloc/hash/pending/mshr_id/age/retained/valid+candidate 均不作为本 RTL 要求（OBS-006、7.7）；RRArbiter4 已知 lastGrant 后的轮转顺序拆为 MT-REQ-016，初始 lastGrant 未知保留 MT-REQ-011 open；多匹配语义（MT-REQ-004）与无 retained 气泡（MT-REQ-005）保持 open，未写成 confirmed。
- 实际修正：本复核把 §7.6 的复位行号引用修正为异步复位块 812-880 与 initial 复位初始化 1269-1345（原写 1269-1345 只覆盖 initial）；7.7 记录 G-TABLE 归属新增 MT-REQ-016；7.8/7.9 明确无匹配放行、clear 拍 s0 捕获、按位与结果非 0 措辞，并将 RR 轮转顺序与初始 open 分列。
- 额外观察（不改要求）：`DCacheWrapper.scala:77` 的 `missTrackHashBits = 5` 在当前 MissTrack RTL 中无消费者，是旧 hash 版本残留配置线索；不构成 DUT 行为要求，保留为版本冲突证据。
- 待确认项：与 7.5/7.9 一致，MT-REQ-004、MT-REQ-005、MT-REQ-011 为 open；MT-REQ-016 为 inferred 待设计 owner 确认；版本冲突、上游 invalidate idx 对齐与缺少独立签核规格保持 open。本阶段未运行 DUT，不声称任何场景已 PASS。

```yaml
kind: design
dut: MissTrack
behavior_groups:
- id: G-INTERFACE
  behavior: 顶层接口方向/位宽、地址与槽编码、无握手/背压语义以及仅 io_spec 可观察的边界
  source: MissTrack/MissTrack.sv#L46-L74
  responsibility: 本层 MissTrack 顶层端口；真实 miss 处理与在途去重由 MissQueue 承接，DCacheWrapper 负责延迟 install/clear 与 invalidate 选择
  requirements:
  - MT-REQ-001
  - MT-REQ-002
- id: G-QUERY
  behavior: S0→S1 预测：完整虚行唯一匹配抑制 io_spec，并覆盖无/多匹配、气泡与 clear 边界
  source: MissTrack/MissTrack.scala#L114-L125
  responsibility: 本层查询与预测输出（io_spec 送 LoadPipe specmiss）；真实 miss 与准确判定由 MissQueue/LoadPipe S2 承接
  requirements:
  - MT-REQ-003
  - MT-REQ-004
  - MT-REQ-005
- id: G-EVENTS
  behavior: install 与 3 条 s2 训练事件的形成、one-hot/invalidate/clear 过滤以及同槽合并优先级
  source: MissTrack/MissTrack.scala#L90-L136
  responsibility: 本层事件采集与过滤；install/clear 来自 DCacheWrapper 延迟寄存器，s2 来自 LoadPipe 准确命中观察
  requirements:
  - MT-REQ-006
  - MT-REQ-007
  - MT-REQ-008
- id: G-TABLE
  behavior: 已有表项刷新、单端口 RR 插入与落选丢弃、victim 选择、nextVictim 轮转及已知 lastGrant 后的 RR 轮转顺序
  source: MissTrack/MissTrack.scala#L138-L182; MissTrack/RRArbiter4_MissTrackEntry.sv#L86-L98
  responsibility: 本层 16 项历史表维护与替换；RR 复位后初始授权状态为 open 残余，已知 lastGrant 后的轮转顺序按 MT-REQ-016 独立核对
  requirements:
  - MT-REQ-009
  - MT-REQ-010
  - MT-REQ-011
  - MT-REQ-012
  - MT-REQ-016
- id: G-LIFECYCLE
  behavior: invalidate 掩码清除、clear 全局清除及输出/训练抑制、异步复位清空
  source: MissTrack/MissTrack.scala#L74-L180
  responsibility: 本层生命周期控制；invalidate 由 tag/meta 写握手产生，clear 由延迟 error 产生
  requirements:
  - MT-REQ-013
  - MT-REQ-014
  - MT-REQ-015
requirements:
- id: MT-REQ-001
  statement: DUT 端口与地址/字段编码固定为：clock 上升沿驱动、异步高有效 reset；三组 load lane 输入（s0_valid、s0_vaddr[49:0]、s2_valid、s2_bits_vaddr[49:0]、s2_bits_way[3:0]）、install（valid、bits_vaddr[49:0]、bits_way[3:0]）、invalidate（valid、bits_idx[7:0]、bits_way[3:0]）、全局
    clear，以及 3 个 1-bit 输出 io_spec_0..2；所有输入均为 valid/level 语义，无 ready/背压握手与时钟使能。表项键与编码：src_vline=vaddr[49:6]，idx={XOR(vaddr[47:12]
    的 2-bit 对), vaddr[11:6]}，way_index=OHToUInt(way)（2-bit）；invalidate 以 8-bit idx 与 4-bit way 掩码寻址。
  precondition: clock/reset 与所有输入按上述位宽连接；install/s2 训练仅在 way 为 one-hot 时视为合法事件；非 one-hot way 与并发事件的合法域在后续规格中单列。
  observation: 顶层仅 io_spec_0..2 可观察；端口清单与位宽以生成 RTL 顶层声明为准，内部 entries/nextVictim/filterHit 不导出。
  timing: 所有寄存器在 clock 上升沿更新；reset 异步生效；io_spec 由 s1 寄存器与当前 io_clear 组合产生。
  source: MissTrack/MissTrack.sv#L46-L74
  basis: inferred
  next_action: 由设计 owner 或独立接口合同确认端口清单、地址编码与合法输入域；当前仅由生成 RTL/Chisel 源码推断。
- id: MT-REQ-002
  statement: 本 DUT 仅通过每 lane 1-bit io_spec 输出表达“允许推测 miss 请求”；resident、filterHit、nextVictim、表项内容以及旧文档中的 pending/mshr_id/age/retained/valid/candidate
    与 XSPerf 计数均不是导出端口契约。不得以端口现状缩小语义要求，也不能把内部状态当作可观察输出。
  precondition: 输入历史已按合法域驱动；内部状态无直接引出。
  observation: 只比较 io_spec_0..2 与独立模型对同一输入历史的输出；内部字段仅可用于根因说明，不作为 expected。
  timing: 输出在查询后一拍以及当前 io_clear 条件下组合变化。
  source: MissTrack/MissTrack.scala#L54-L72
  basis: inferred
  next_action: 确认上层 LoadPipe/MissQueue 对 io_spec 的消费合同以及不需要导出内部字段的依据；当前仅从 DCacheWrapper 连接推断。
- id: MT-REQ-003
  statement: 对每个 load lane，在查询拍 t 若 s0_valid=1 且表中恰好 1 个有效表项的 src_vline 等于 s0_vaddr[49:6]，且 t 拍 io_clear=0，则 s0Resident=1、s1Resident
    置 1、s1Sampled 置 1，t+1 拍 io_spec=0（若 t+1 拍 io_clear=0）；无匹配（匹配数为 0 且 t 拍 io_clear=0）时 s0Resident=0、s1Sampled=1，t+1 拍 io_spec=1（若
    t+1 拍 io_clear=0）；s0_valid=0 见 MT-REQ-005，多匹配见 MT-REQ-004。匹配按完整虚行 [49:6] 精确比较，不按 idx/hash 比较，也不依赖 s2 或真实 miss 判定。
  precondition: clock 上升沿；合法复位后；输入位宽合法；表状态由已接受事件维护；无 s0 ready/背压，s0 为单拍采样。
  observation: 仅观察 t+1 拍对应 lane 的 io_spec；表项匹配不可直接观察，由后续查询序列推断。
  timing: s0 在 t 拍采样，t+1 拍 io_spec 反映查询；t+1 拍 io_clear=1 时强制为 0。
  source: MissTrack/MissTrack.scala#L114-L125
  basis: inferred
  next_action: 确认唯一匹配抑制推测、无匹配放行推测的语义与消费者合同；当前为 RTL/生成代码候选行为。
- id: MT-REQ-004
  statement: s0 查询匹配数 ≥2 时 s0Resident=0，因此 s0_valid=1 的下一拍 io_spec=1（若下一拍 io_clear=0）；该候选行为与旧版功能点 MT-FP-005“multi 时 valid=0（既不命中也不放行）”冲突，需设计
    owner 确认应以哪侧为准。
  precondition: 表中存在两个或以上有效表项且 src_vline 等于同一 s0_vaddr[49:6]（例如同一 vaddr 以不同 one-hot way 分别装入）。
  observation: t+1 拍 io_spec 为 1（RTL 候选）或旧文档的 valid=0；只能通过 io_spec 观察。
  timing: 与 MT-REQ-003 同拍关系。
  source: MissTrack/MissTrack.scala#L114-L118
  basis: open
  next_action: 请设计 owner 确认多匹配时是抑制（valid=0）还是视为未命中候选（io_spec=1）；确认前按双期望记录，不写 confirmed。
- id: MT-REQ-005
  statement: 查询 lane 的 s1 寄存器每拍更新：若 t 拍 s0_valid=0，则 t+1 拍 s1Sampled=0，io_spec=0（即使更早拍存在有效查询）；实际 RTL 不存在旧文档 MT-FP-009 的 retained
    气泡复用行为。
  precondition: clock 上升沿；s0_valid 可为 0；与前次查询历史无关。
  observation: t 拍 s0_valid=0 后 t+1 拍 io_spec=0；与旧文档 retained 描述冲突。
  timing: 单拍延迟；当前 io_clear 仍可强制输出 0。
  source: MissTrack/MissTrack.scala#L121-L123
  basis: open
  next_action: 请设计 owner 确认实际 RTL 无 retained 气泡是否符合预期，还是旧版保留语义应在独立规格中恢复。
- id: MT-REQ-006
  statement: io_install_valid=1 且 io_install_bits_way 为 one-hot（PopCount=1）且同一拍不存在与之重叠的 invalidate（idx 等于 get_dcache_idx(install.vaddr)，且
    invalidate.way 与 install.way 按位与非 0）时，产生 install 事件：idx=get_dcache_idx(vaddr)，src_vline=vaddr[49:6]，way_index=OHToUInt(way)；多
    bit 或全 0 way 的 install 不产生事件。若该槽已在表中，事件仅刷新已有表项 src_vline；若为新槽，进入单端口插入仲裁。
  precondition: 合法 install 来自延迟一拍的主流水完成事件；way one-hot；与 invalidate 同拍竞争时按上述过滤；无 ready/背压，事件在上升沿采样。
  observation: 事件结果不可直接观察，只能通过后续 s0 查询 io_spec 变化间接确认；与 clear 同拍时被抑制。
  timing: 在采样沿更新表，下一拍 s0 查询可见新/刷新表项。
  source: MissTrack/MissTrack.scala#L90-L103
  basis: inferred
  next_action: 确认 install 来源的 way one-hot 约束、延迟一拍时序和 idx 约定；当前由 RTL 与 wrapper 连接推断。
- id: MT-REQ-007
  statement: 对每条 lane，io_loads_w_s2_valid=1、s2_bits_way 为 one-hot、上拍无 io_clear（previousClear=0）、且同拍与上一拍的 invalidate 均不与该 (idx,way)
    重叠时，产生 s2 训练事件：idx=get_dcache_idx(s2_bits_vaddr)，src_vline=vaddr[49:6]，way_index=OHToUInt(way)；多 bit/全 0 way 不训练；s2 缺失或上述抑制条件成立时不训练。s2
    代表 LoadPipe 的准确 resident-hit 训练，不依赖 WPU 预测。
  precondition: s2 来自 LoadPipe io.mtrack.s2 的准确命中观察；way one-hot；与 install/其他 lane 训练按槽合并；无背压。
  observation: 通过后续查询结果推断是否已训练/刷新；无直接输出。
  timing: 事件在采样沿生效；前拍 clear 或前/当前拍重叠 invalidate 抑制；同拍 clear 亦阻止插入。
  source: MissTrack/MissTrack.scala#L104-L112
  basis: inferred
  next_action: 确认 s2 训练准确命中语义与 clear/invalidate 屏蔽窗口（含 previousInvalidate）符合预期。
- id: MT-REQ-008
  statement: 同一拍内 4 个候选事件（事件0=install，事件1=lane0训练，事件2=lane1训练，事件3=lane2训练）按“槽”合并：槽定义为 (idx, way_index) 均相同；序号更早的事件优先，后续同槽事件被遮蔽丢弃。优先级为
    install > lane0 > lane1 > lane2；不同槽的事件互不遮蔽，可同时参与已有槽维护和新槽插入仲裁。
  precondition: 同拍多个事件可能在同槽；canonical 仅消除同槽重复，不同槽仍竞争单端口。
  observation: 同槽只应有一次表项效果，可通过后续查询结果推断；被遮蔽事件不改变槽身份，不应重复插入。
  timing: 合并为组合逻辑，在采样沿一次写入。
  source: MissTrack/MissTrack.scala#L127-L136
  basis: inferred
  next_action: 确认同槽优先级 install > lane0 > lane1 > lane2 是否与系统期望一致（旧文档 MT-FP-007 声称 install > alloc0..3 > training0..2，当前 RTL
    无 alloc 事件）。
- id: MT-REQ-009
  statement: 对于已存在有效表项（按 idx 与 way_index 匹配同一槽），匹配的 canonical 事件只把该表项 src_vline 更新为事件 vaddr[49:6]；valid、idx、way_index 保持不变。刷新不消耗单端口插入机会，不移动
    nextVictim。若该表项在同一拍被 invalidate 命中，则 maintained.valid 置 0（失效优先，事件已被 invalidate 过滤防止复活）。
  precondition: 表中已有与事件同槽的有效表项；事件 canonical 有效；事件与 invalidate 的重叠在事件形成阶段已过滤。
  observation: 刷新后旧 src_vline 查询不再唯一匹配、新 src_vline 可匹配；观察 io_spec 序列。
  timing: 采样沿更新 maintained，下一拍查询可见；invalidate 同拍清除有效位。
  source: MissTrack/MissTrack.scala#L139-L152
  basis: inferred
  next_action: 确认刷新语义（只更新 src_vline、不改变槽身份、不动 nextVictim）及失效优先符合设计预期。
- id: MT-REQ-010
  statement: 对每个槽不在现有有效表项中的 canonical 有效事件，在 !io_clear 时作为 RRArbiter4 的请求；每拍 io_out.ready 恒 1，因此至多一个请求获授权并写入 victim 槽（valid=1、idx/src_vline/way_index
    取自授权事件）；该拍未获授权的其余新槽请求被直接丢弃，不排队到下一拍。
  precondition: 事件槽不在当前有效表项中（同槽已在表中的走刷新路径）；!io_clear；表可有空槽或满。
  observation: 每拍最多一个新增槽可从后续查询结果确认；落选事件在后续拍不得出现（除非再次重新驱动）。
  timing: 采样沿写入 victim 槽；新表项下一拍对 s0 查询可见。
  source: MissTrack/MissTrack.scala#L154-L159
  basis: inferred
  next_action: 确认单端口插入与落选丢弃（不排队）是预期语义而非需修正的吞吐限制。
- id: MT-REQ-011
  statement: 多个不同槽的新事件同拍竞争时，获授权者由 RRArbiter4 的轮转状态决定（轮转顺序见 MT-REQ-016）；生成 RTL 中 ctrl_validMask_grantMask_lastGrant 寄存器没有复位或
    clear 路径，因此复位后初始授权状态不确定。复位后首次多候选竞争的确切获胜者不能由现有输入资料独立确定；一旦出现过一次单请求授权，lastGrant 即被确定为该通道，后续轮转可按 MT-REQ-016 核对。
  precondition: 同一拍存在 ≥2 个新槽 canonical 事件且 !io_clear；初始授权状态未由复位确定。
  observation: 仅能通过随后查询哪个槽被插入来间接推断获胜者；lastGrant 本身不可观察。
  timing: 每拍至多一次插入；授权状态仅在存在授权（io_out_valid=1）时更新。
  source: MissTrack/RRArbiter4_MissTrackEntry.sv#L86-L98
  basis: open
  next_action: 请设计 owner 确认 RRArbiter 初始状态/复位要求；确认前不复位后首次多候选的固定优先级，先以单请求授权建立已知 lastGrant 再按 MT-REQ-016 核对轮转。
- id: MT-REQ-012
  statement: '当插入授权（插入事件在 !io_clear 下获授权）时，victim 选择为：若 maintained（含本拍 invalidate 后）存在无效槽，则选最低索引的无效槽；否则选 nextVictim 槽。写入后
    nextVictim 更新为 victim==15 ? 0 : victim+1；刷新/落选事件不移动 nextVictim；io_clear 时 nextVictim 复位为 0；异步复位也清 0。'
  precondition: 插入授权事件存在；maintained 表项来自当前 entries 加本拍 invalidate 结果；实际 RTL 无 age 字段。
  observation: victim 选择结果只能通过填充表后查询哪些行仍在/被替换来间接观察；nextVictim 不导出。
  timing: 与插入同一采样沿生效；下一个新槽插入使用更新后的 nextVictim。
  source: MissTrack/MissTrack.scala#L160-L182
  basis: inferred
  next_action: 确认无 age 的“最低空槽优先 + nextVictim 轮转”替换策略取代旧文档 age 策略；确认后关闭冲突。
- id: MT-REQ-013
  statement: io_invalidate_valid=1 时，对每个有效表项 e，若 io_invalidate_bits_idx == e.idx 且 (io_invalidate_bits_way & (1 << e.way_index))
    != 0，则本沿将该表项 valid 清 0；其余表项保持。invalidate.way 为 4-bit 掩码，多 bit 可同时清除同 idx 下多个 way 的表项。该 invalidate 同时按 MT-REQ-006/007 过滤同拍（及对训练的下一拍）重叠事件，防止同拍/下一拍训练复活被失效的行。invalidate
    无直接输出，结果经后续 s0 查询观察。
  precondition: idx 8-bit、way 4-bit 掩码；表项按 idx 与 way_index 匹配；与 clear 同时发生时 clear 的全局清除优先。
  observation: 失效结果通过后续查询同一 src_vline 的 io_spec 变化间接观察；无直接输出。
  timing: 采样沿生效；下一拍查询可见；同拍和下一拍相关训练事件被抑制。
  source: MissTrack/MissTrack.scala#L78-L145
  basis: inferred
  next_action: 确认 invalidate 以 {idx, way 掩码} 而非完整虚行匹配表项的语义，以及 previousInvalidate 一拍屏蔽窗口符合预期。
- id: MT-REQ-014
  statement: io_clear=1 为同步全局清除：在采样沿将所有表项 valid 清 0，nextVictim 清 0，阻止同拍任何新槽插入（insert 请求均被 !io_clear 屏蔽），并使当前拍 io_spec_0..2
    组合为 0；同拍 s0Resident 捕获被强制为 0（s1Sampled 仍按 s0_valid 捕获）；置 previousClear 使下一拍所有 s2 训练事件被抑制。
  precondition: io_clear 可单拍或连续多拍；与其它事件任意并发时 clear 优先。
  observation: 当前拍 io_spec 被强制 0；后续查询显示表清空；clear 后首次插入回到空表最低索引/nextVictim=0 规则。
  timing: 同步于 clock 上升沿；当前拍组合抑制输出；下一拍训练抑制。
  source: MissTrack/MissTrack.scala#L84-L180
  basis: inferred
  next_action: 确认 clear 的全局清除、输出抑制及下一拍训练抑制时序符合错误恢复设计；当前仅从 RTL 推断。
- id: MT-REQ-015
  statement: reset 为异步高有效：置高期间所有 entries（valid/idx/src_vline/way_index）、previousInvalidate、previousClear、s1Resident/s1Sampled（每
    lane）及 nextVictim 复位为 0；复位释放后表为空，io_spec_0..2=0，直到新的 s0 有效查询在下一拍体现。RRArbiter4 内部 lastGrant 不在本复位域内（未复位），见 MT-REQ-011。
  precondition: reset 可在任意时刻断言（异步）；释放后输入遵守协议；复位不要求特定时钟边沿。
  observation: 复位后 io_spec=0；释放后对任意行查询在 s0 有效下一拍得到 io_spec=1（空表不匹配）；表从空开始。
  timing: 异步立即生效；时钟上升沿后按新状态运行。
  source: MissTrack/MissTrack.scala#L74-L123
  basis: inferred
  next_action: 确认异步复位范围及复位释放后首拍查询时序；确认 RR arbiter 未复位是否可接受。
- id: MT-REQ-016
  statement: RRArbiter4 的授权顺序为从 lastGrant 之后的下一个通道开始按 0→1→2→3→0 循环选择首个有效请求（请求通道顺序固定为 0=install，1=lane0 训练，2=lane1 训练，3=lane2
    训练）；仅当本拍存在授权（任一请求有效，io_out_valid=1）时把 lastGrant 更新为被选中通道，无授权时保持不变；只有不同槽的新事件进入仲裁，已有槽刷新不进入仲裁也不改 lastGrant。
  precondition: 已知 lastGrant（可由一次单请求授权确定）；同拍请求通道集合确定；!io_clear；各候选槽不在当前有效表中。
  observation: 通过插入后下一拍对候选 src_vline 的 s0 查询判断哪个槽获授权（io_spec 反应）；lastGrant 不可直接观察，由连续授权序列间接推断。
  timing: 授权组合选择与写入同拍；lastGrant 在被授权的采样沿更新，下一拍仲裁使用更新后的 lastGrant。
  source: MissTrack/RRArbiter4_MissTrackEntry.sv#L86-L98
  basis: inferred
  next_action: 由设计 owner 确认轮转顺序与更新条件；当前依据生成 RTL 推断，旧文档 MT-FP-007 的总体轮转描述对应不同事件集合，不构成 confirmed。
checkpoints:
- id: C-001
  requirement: MT-REQ-001
  stimulus: 合法复位释放后，按端口位宽驱动可区分的 install/invalidate/clear 与 3 条 lane 的 s0/s2 向量，覆盖 vaddr 不同位段（[5:0] block offset、[11:6] idx
    低位、[47:12] XOR 折叠、[49:6] src_vline）与 one-hot way 编码。
  observation: 有效相位：每个 posedge 前记录输入快照，posedge 采样后在下一拍读取 io_spec_0..2；s0_valid 后一拍检查；不读取内部表项。
  comparison: 独立模型按 idx={XOR(vaddr[47:12] 2-bit pairs),vaddr[11:6]}、src_vline=vaddr[49:6]、way_index=OHToUInt(way) 计算预期并逐拍比较
    io_spec；核对端口位宽/方向与生成 RTL 顶层声明一致。
- id: C-002
  requirement: MT-REQ-002
  stimulus: 在相同输入历史下运行模型与 DUT，覆盖命中、未命中、clear 与复位。
  observation: 有效相位：在 posedge 后有效拍采样顶层 io_spec_0..2 与输入；不将内部 entries/nextVictim/filterHit 作为期望。
  comparison: 逐拍比较 io_spec 序列与独立模型；未导出字段（resident/filterHit/nextVictim/lastGrant）记录为残余/承接 OBS-002..005，不以端口现状缩小行为要求。
- id: C-003
  requirement: MT-REQ-003
  stimulus: 经 install 写入一个 one-hot way 的唯一行，下一拍对同 src_vline（不同 block offset）发起 s0 查询，并对不同 src_vline 发起对照查询。
  observation: 有效相位：t 拍 posedge 采样 s0_valid/s0_vaddr 与表状态；t+1 拍读取 io_spec（t+1 拍 io_clear=1 时强制 0）；覆盖 io_clear=0 与 t+1 拍 io_clear=1。
  comparison: 独立模型：唯一匹配且无 clear 时下一拍 io_spec=0；无匹配（不同 src_vline）时下一拍 io_spec=1；t+1 拍 io_clear=1 时强制为 0；逐 lane 比较。
- id: C-004
  requirement: MT-REQ-004
  stimulus: 用同一 vaddr 以不同 one-hot way 分别 install 形成两条同 src_vline 有效表项，再发起 s0 查询该行。
  observation: 有效相位：t 拍采样查询，t+1 拍读取 io_spec，并对照旧文档 MT-FP-005 的 valid=0 期望。
  comparison: 记录 RTL 候选值（io_spec=1）与文档冲突；在 owner 确认前保持 open，双期望并列，不将任一值写成 confirmed PASS。
- id: C-005
  requirement: MT-REQ-005
  stimulus: 先以 s0_valid=1 查询，再在下一拍或后续拍令 s0_valid=0，随后恢复有效查询。
  observation: 有效相位：s0_valid=0 后的下一拍采样 io_spec，并在恢复查询后的下一拍采样输出。
  comparison: 独立模型按 s1Sampled=上一拍 s0_valid 比较，确认无 retained 气泡；记录与旧 MT-FP-009 的冲突为 open。
- id: C-006
  requirement: MT-REQ-006
  stimulus: 分别驱动合法 one-hot install、多 bit/全 0 way install、与 install 同槽同拍重叠 invalidate、与 install 同拍 clear，并在后续拍以 s0 查询目标与对照行。
  observation: 有效相位：事件在 t 拍 posedge 采样；t+1 拍发起查询并在其后一拍读取 io_spec；只经 io_spec 间接观察是否写入/刷新/抑制，不读内部表项。
  comparison: 独立事件模型计算期望事件有效性与表项结果并比较 io_spec 序列；多 bit way 与重叠 invalidate 期望被忽略且不产生副作用；clear 拍全部表项无效。
- id: C-007
  requirement: MT-REQ-007
  stimulus: 逐 lane 驱动合法 one-hot s2 训练，覆盖非 one-hot way、上一拍 io_clear、同拍 invalidate 重叠、上一拍 invalidate 重叠以及 install 同槽并发，并在后续拍查询。
  observation: 有效相位：s2 在 t 拍 posedge 采样，训练结果在 t+1 拍对 s0 查询可见；通过后续查询的下一拍 io_spec 间接观察，不直接读取表项。
  comparison: 独立模型对上述抑制条件逐一计算是否训练并比较 io_spec 序列；覆盖 3 条 lane 的独立与并发。
- id: C-008
  requirement: MT-REQ-008
  stimulus: 同拍驱动同槽的 install+lane0+lane1+lane2 训练事件（相同 idx/way_index、不同或相同 src_vline），并另测不同槽组合；随后逐拍查询各候选 src_vline。
  observation: 有效相位：事件组合在 t 拍 posedge 采样；t+1 拍查询、t+2 拍比较 io_spec；观察哪个 src_vline 被写入、是否只发生一次槽更新。
  comparison: 独立模型按 install > lane0 > lane1 > lane2 计算同槽获胜事件；不同槽各自进入仲裁，比较 io_spec 序列。
- id: C-009
  requirement: MT-REQ-009
  stimulus: 先 install 某槽的旧 src_vline，再驱动同槽不同 src_vline 的训练/install 刷新，并测试刷新与 invalidate 同拍，随后逐拍查询新旧行。
  observation: 有效相位：refresh/invalidate 在 t 拍采样；t+1 拍查询、t+2 拍比较 io_spec；旧行查询应无匹配（io_spec=1）、新行查询应唯一匹配（io_spec=0）；invalidate
    同拍后槽失效。
  comparison: 独立模型仅更新 src_vline、保持 valid/idx/way_index，刷新不推进 nextVictim；逐拍比较查询输出，victim/nextVictim 只经后续取代表查询判断。
- id: C-010
  requirement: MT-REQ-010
  stimulus: 同拍驱动两个不同新槽事件，随后逐拍查询两个槽；另测试单候选及 clear 同拍。
  observation: 有效相位：t 拍采样候选；t+1 拍查询各槽、t+2 拍比较 io_spec；每拍表内仅新增一个槽，落选事件不会在后续拍自动出现。
  comparison: 独立模型断言每拍至多一次插入且未授权请求被丢弃；多候选获胜者按 MT-REQ-011（初始 open 不固定优先级）与 MT-REQ-016（已知 lastGrant 轮转）分别处理，比较 io_spec 序列。
- id: C-011
  requirement: MT-REQ-011
  stimulus: 复位后（不预先授权）驱动多个同拍新槽候选，观察获胜通道序列并记录可能的 lastGrant 状态。
  observation: 有效相位：复位释放后 t 拍采样多候选，随后查询确认被插入槽；lastGrant 不可直接观察。
  comparison: 由于 lastGrant 无复位/初始状态未知，获胜通道可为任一有效通道；记录实际序列与可能结果，保持 open 并提交 owner 确认，不把某一初始优先级写为期望。
- id: C-012
  requirement: MT-REQ-012
  stimulus: 清空后按序填满 16 槽；使部分槽 invalidate 后再插入；满表继续插入多个事件；并测试 clear 后 nextVictim 归零与刷新不移动指针。
  observation: 有效相位：每次插入在 t 拍采样，t+1 拍查询目标/牺牲行，t+2 拍比较 io_spec；通过后续查询哪些行仍在/被替换确认 victim 槽选择（nextVictim 不可直接观察）。
  comparison: 独立模型：有空槽取最低索引空槽，满表取 nextVictim 并更新 victim+1 mod 16，clear 置 0，刷新不移动指针；逐查询比较。
- id: C-013
  requirement: MT-REQ-013
  stimulus: 写入多个不同 idx/way 表项，驱动单 bit 与多 bit way 掩码 invalidate、错误 idx 对照、同拍/下一拍同槽 s2 训练，并随后查询相关与对照行。
  observation: 有效相位：invalidate 在 t 拍采样，t+1 拍查询，t+2 拍比较 io_spec；同拍/下一拍训练在对应拍采样后同样经后续查询确认。
  comparison: 独立模型按 idx 相等与 way 掩码按位与清除有效位，验证非目标槽保持、重叠训练不复活；比较 io_spec 序列。
- id: C-014
  requirement: MT-REQ-014
  stimulus: 在表非空且存在 s0 查询/s2 训练/install 事件时断言 io_clear 一拍或多拍，随后查询并观察下一拍训练；覆盖 clear 拍 s0_valid=1。
  observation: 有效相位：clear 在 t 拍采样及当前拍组合抑制；t 拍 io_spec=0；t+1 拍查询表为空且训练被抑制；clear 拍 s0_valid=1 的下一拍 s1Sampled=1/s1Resident=0。
  comparison: 独立模型按 clear 清空 valid、nextVictim=0、阻塞插入、当前 io_spec=0、s1Resident=0、下一拍 s2 训练抑制比较；clear 拍 s0_valid=1 且下一拍 io_clear=0
    时下一拍 io_spec=1；覆盖连续 clear。
- id: C-015
  requirement: MT-REQ-015
  stimulus: 运行中异步断言 reset 并释放，随后对任意行发起 s0 查询与一个 install；覆盖 reset 在非时钟沿断言。
  observation: 有效相位：reset 置高期间异步清空且 io_spec=0；释放后 t 拍采样 s0 查询，t+1 拍比较 io_spec=1（空表无匹配）；新表从空开始。
  comparison: 独立模型重置表/s1/prev/nextVictim 并与 io_spec 序列比较；RR lastGrant 不复位按 MT-REQ-011 记录为 open。
- id: C-016
  requirement: MT-REQ-016
  stimulus: 先通过单候选新槽插入（仅 lane0 或仅 install 等）确定 lastGrant 的已知取值；随后在连续拍驱动多组不同槽请求组合（含全部 4 通道、部分通道、缺失轮转首通道），每次结合后续 s0 查询确认获胜槽。
  observation: 有效相位：每次仲裁在 t 拍采样，t+1 拍查询被插入槽，t+2 拍比较 io_spec；记录请求通道集合与查询到的被插入槽；不读内部 lastGrant。
  comparison: 独立模型按已知 lastGrant 与轮转顺序计算预期获胜通道及更新后的 lastGrant，逐次授权比较查询得到的被插入槽；核对无授权拍不改变轮转状态、刷新/落选事件不移动 lastGrant；复位后首次多候选的初始状态按
    MT-REQ-011 保持 open 单列。
```
