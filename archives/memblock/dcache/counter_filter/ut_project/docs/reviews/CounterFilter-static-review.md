
# CounterFilter static_review

```yaml
kind: static_review
dut: "CounterFilter"
candidates:
- id: S-CF-RESET-PIPE-1
  source: CounterFilter/CounterFilter.sv
  line: 608
  hypothesis: last3CycleAlloc_REG/_REG_1/_REG_2 位于无复位的 always @(posedge clock)（L608-L612），仅末级 last3CycleAlloc 被异步复位；若复位未在释放前以足够空闲沿冲刷该流水，残留值会在复位后首沿驱动
    deqPtr 前进并清除槽位，可能使 deqPtr 越过 enqPtr 导致后续 query 永久 miss。
  status: unconfirmed
  evidence: 静态确认复位域分裂（L260-L318 与 L608-L612）。定向实验 results/20261225T120502Z-7959e64b，nodeid tests/probe_static_short_reset.py::test_short_reset_pipeline_probe：清洁复位后入队
    3 端口（allocNum=3），无空闲沿短复位释放，再入队唯一 line (0xD1,2)；run 在 cycle_index=6/edge_index=4 报 resp expected 1 actual 0（call FAIL），此前
    cycle_index=3..5 观测到 (1,0,1) 命中，对照 line (0xD2,3) 恒 0。该运行是所有公开端口与独立 clean-reset 模型的真实定向比较；WaveInfo 查询返回 UT_WAVEFORM_INVALID（Native
    DUT produced no waveform），无同轮波形可作 waveform_evidence。当前 CF-RESET-PIPELINE 为 basis=open，缺少已确认的短复位独立需求和 RTL 根因波形；不能据此标注 rtl。
  next_action: 请设计负责人/系统负责人确认短复位后的独立期望及复位清洁合同；需 RTL 根因确认时先解决原生波形采集或按 guide_doc/ut_waveform.md 补采同节点窗口；修后以原节点及清洁长复位对照（tests/test_basic_api.py::test_reset_long_control）复验。
- id: S-CF-SAME-SLOT-2
  source: CounterFilter/CounterFilter.sv
  line: 500
  hypothesis: valids 更新为 ~(dequeue 清除命中) & (enqueue 置位 | 原 valid)（L500-L574 为 valids_0，其余槽同构 L505-L574），同拍同槽 dequeue/enqueue
    时清除优先，新 payload 写入 entries 但 valid 被清 0，与 CF-FP-006 所述‘以新入队为准’相反；若碰撞可达，下一拍 query 对新 line 为 miss。
  status: unconfirmed
  evidence: 静态确认 L500-L574 清除优先与 CF-FP-006 文本相反。清洁合法域静态可达性分析：每拍最多 3 个有效入队端口、条目可见 4 个周期，任一上升沿前占用 occupancy≤12 且 dequeue 数 d≤occupancy；入队槽位相对
    deqPtr 位于 [occupancy, occupancy+k-1]（k≤3，最大 14 不回绕），出队槽位位于 [0,d-1]，因 occupancy≥d 两者不重叠，合法清洁流量下同槽碰撞不可达。现有签名全量 results/20261225T115647Z-f9c65216
    中 tests/test_basic_api.py::test_capacity_wrap、test_same_cycle_enq_query、test_legal_domain_max 均 PASS，覆盖占用 12/回绕/同拍查询/同拍入队不可见，未观察到碰撞。缺少
    owner 对 CF-FP-006 与 RTL 优先级冲突及合法域可达性（是否允许 ≥13 占用或复位破坏指针）的独立确认；未构造非清洁/越界碰撞探针。
  next_action: 先由设计 owner 确认同槽优先级与碰撞可达性并提供独立合同；若确认可达，需在新的诊断环境/独立期望下构造同槽 dequeue/enqueue 碰撞前后拍 query 并保留原件；若确认合法域不可达，再按 out-of-domain
    收口并保留对 CF-FP-006 的修正记录。
- id: S-CF-OVERFLOW-3
  source: CounterFilter/FDP.scala
  line: 110
  hypothesis: FDP.scala L110 的入队接受断言未保留在生成 CounterFilter.sv；当端口 valid=1 但 canAlloc_i=0（FIFO 满或 enqPtr 比较失败）时请求被静默丢弃且无 ready/error/occupancy
    端口，多端口近满时仅部分端口被接受，外部无法区分拒绝与接受。
  status: out-of-domain
  evidence: 静态确认生成 RTL 仅有 canAlloc 门控（CounterFilter.sv L128-L145）且无 assert/ready/error/occupancy 端口，FDP.scala L110 assert
    未出现在生成文件。独立于实现的接口边界与上限算术：3 个固定入队端口×4 拍可见期使清洁状态下稳态在途最大 12（<15 物理槽），合法/公开流量无法到达 FIFO 满分支；现有签名全量 results/20261225T115647Z-f9c65216
    的 tests/test_basic_api.py::test_legal_domain_max、test_capacity_wrap PASS 实测占用 12/回绕无丢失。越界/满溢出的接受或拒绝语义不属于本 DUT 合法功能域，公开端口也无拒绝反馈可作观察；canAlloc=0
    的另一路径（指针越位）仅可能源于 S-CF-RESET-PIPE-1 的短复位流水残留。承接地为 producer（LoadPipe/DCache）与设计 owner：合法在途上限、溢出处置及是否增加观察接口由上层合同确认；当前不能作为合法功能反例或
    rtl 缺陷。
  next_action: 请 LoadPipe/DCache producer owner 确认合法在途上限 12、溢出处置及是否需要额外观察接口；若合同要求覆盖溢出/拒绝，再定义独立期望与诊断场景（并与 S-CF-RESET-PIPE-1
    的指针越位路径分开）后复验。
sources:
- path: CounterFilter/CounterFilter.sv
  review: 已逐项审阅 846 行生成 RTL：端口与位宽（L46-L70，3 路 ld_in + 3 路 query，idx[7:0]/way[1:0]）、异步高有效复位（L260-L318，entries/valids/enqPtr/deqPtr/last3CycleAlloc；L608-L612
    三级出队计数流水无复位）、canAlloc 与多端口分配索引（L128-L145，index=popcount(ld_in_0_valid,ld_in_1_valid)，各端口使用 enq+k 槽位）、payload 写入优先级（L149-L224,L320-L499）、valid
    清除与置位（L500-L574，dequeue 清除项先取反再与 enqueue/hold，同槽时清除优先）、指针回绕与 flag（L225-L259,L575-L605）、组合查询（L749-L844，15 槽全等比较并由 req_valid
    门控）以及 initial 随机初始化（L613-L845）。静态确认：query 为纯组合且 req_valid=0 恒为 0；多端口按有效端口数索引不同 enq+k 槽位；指针比较表达式在合法占用 0..14/满 15 的常规环形语义下表现为非满判定（依赖指针未被越界打乱）。候选见
    S-CF-RESET-PIPE-1、S-CF-SAME-SLOT-2。公开端口未导出 entry/occupancy/指针/错误，观察只能通过 resp 间接进行。
- path: CounterFilter/FDP.scala
  review: 已审阅 202 行 Chisel 源码：CounterFilterDataBundle 的 idx/way（L50-L53）、IO 定义（L61-L65，ld_in/query 均为 Vec(LoadPipelineWidth)）、SIZE=(4+1)*3=15
    与 CircularQueuePtr（L67-L77）、entries/valids 复位（L79-L81）、enq/deq 指针初始化（L86-L96）、canAlloc 与断言（L99-L112）、4 级出队计数延迟（L119 的
    RegNext 链与 L128 deqPtr 推进）、查询 OR 匹配与 req_valid 门控（L130-L142）及 XSPerf 统计（L145-L146）。源码与生成 RTL 的端口、位宽、复位域对应；其中 L110 的 assert(!needAlloc(i)
    || canAlloc(i)) 未出现在生成 CounterFilter.sv，对应候选 S-CF-OVERFLOW-3。查询循环上界 LduCnt+HyuCnt 在本配置生成 3 个 query 端口，当前配置未见越界迹象。
- path: CounterFilter/DCacheWrapper.scala
  review: 已审阅与 CounterFilter 相关的全部引用：L1108 实例化 val counterFilter = Module(new CounterFilter)；L1766 将 ldu(w).io.counter_filter_enq
    接到 counterFilter.io.ld_in(w)；L1767 将 ldu(w).io.counter_filter_query 与 counterFilter.io.query(w) 双向连接（w=0..LoadPipelineWidth-1）。Wrapper
    仅做实例化与端口互连，不包含 CounterFilter 的状态或控制逻辑；producer/consumer 的 LoadPipe 源码不在本工作区，合法流量上限与复位清洁条件仍为开放边界。本文件未发现 CounterFilter 侧可证伪候选。
```

## 逐源审阅说明

- `CounterFilter/CounterFilter.sv`（846 行生成 RTL）：逐段检查端口声明、异步复位、指针与 flag、多端口入队仲裁、payload 写入、valid 清除/置位、4 级出队计数延迟链、组合查询及 initial 随机初始化；已静态确认的结构与疑点记录在 typed YAML 的 `sources` 和 `candidates`。
- `CounterFilter/FDP.scala`（202 行 Chisel 源码）：核对 IO、FIFO 深度、指针比较、入队断言、延迟出队与查询语义；确认生成 RTL 丢弃了 L110 的入队断言，其余状态/位宽与生成 RTL 对应。
- `CounterFilter/DCacheWrapper.scala`：核对 L1108、L1766-L1767 的实例化与双向连线，仅承担接线责任，本文件未发现可证伪候选；LoadPipe producer 源码不在工作区，合法域仍为开放边界。
- 说明：三份文件均以本轮 `UTProject(action="inspect")` 登记的 RTL 路径与文件指纹为审阅对象；未把功能点文档、历史报告或生成 RTL 任一侧当作独立需求 oracle。

## 观察精度核对

沿用设计规格 OBS 系列判断，仅从静态源码/端口三向核对补充：

| id | 字段/行为 | 内部语义宽度与读写者 | 实际导出端口 | 静态判断 |
|---|---|---|---|---|
| OBS-RESP | query 命中响应 | 1 bit 组合逻辑，`CounterFilter.sv#L749-L844` 读 valids/entries | `io_query_{0..2}_resp` | 可完整观察布尔命中；不暴露条目内容 |
| OBS-ENTRY-PAYLOAD | 15 个 entry 的 idx/way/valid | 15×(8+2+1) bit，`L260-L574` 写、`L749-L844` 读 | 无直接端口，仅经 resp 间接观察 | 仅命中关系可观察，原始 entry/重复条目不可直接观察 |
| OBS-OCCUPANCY | enq/deq 指针、flag 与 last3CycleAlloc | 指针与延迟计数内部寄存器，`L117-L127,L225-L259,L575-L605` | 无导出端口 | 占用/满/溢出不可直接观察，只能由独立输入历史推算 |
| OBS-OVERFLOW | 满/越界时 canAlloc 静默拒绝 | `L128-L145` 组合门控；FDP.scala L110 assert 未进入生成 RTL | 无 ready/error | 拒绝行为不可直接观察，对应候选 S-CF-OVERFLOW-3 |
| OBS-RESET-PIPE | 无复位出队计数流水残留 | last3CycleAlloc_REG/_1/_2，`L608-L612` | 无直接端口，短复位后仅 query 间接可见 | 对应候选 S-CF-RESET-PIPE-1，已做短复位定向对照但独立预期与波形未齐，仍 unconfirmed |
| OBS-SAME-SLOT | 同槽 dequeue/enqueue 优先级 | `L500-L574` dequeue 清除优先 | 无直接端口 | 与 CF-FP-006 文本冲突，对应候选 S-CF-SAME-SLOT-2 |

观察精度结论：本 DUT 对外只有 3 位组合命中响应，不能直接证明 payload 保存、占用、拒绝或同槽优先级；这些行为只能通过合法输入历史与 query 响应时序间接推断，相关未证明边界保留并承接至后续动态阶段。

## 候选与后续实验

本阶段已完成候选的定向复核与已有原件核对，未将任何静态怀疑改标为 `rtl`：

1. **S-CF-RESET-PIPE-1**（`CounterFilter/CounterFilter.sv#L608`）：已执行真实定向实验 `results/20261225T120502Z-7959e64b`（nodeid `tests/probe_static_short_reset.py::test_short_reset_pipeline_probe`，非全量收集的诊断探针）。清洁复位后入队 3 端口预置 `allocNum=3` 流水，无空闲沿短复位释放，再入队唯一 line (0xD1,2)；公开查询在 `cycle_index=3..5` 观测到 `(1,0,1)` 命中，在 `cycle_index=6/edge_index=4` 首次偏离 clean-reset 模型：`resp: expected 1, actual 0`（原始 call FAIL）。该实验区分了“残留流水改变可见期/指针”假设，但 CF-RESET-PIPELINE 仍为 basis=open；`WaveInfo` 返回 `UT_WAVEFORM_INVALID` 无同轮波形，缺 `rtl` 所需的 confirmed requirement 与 `waveform_evidence`，故保持 `unconfirmed`。后续：请设计/系统负责人确认短复位独立期望与复位清洁合同；解决原生波形采集后按 `guide_doc/ut_waveform.md` 补采同节点窗口；修后以本节点及清洁长复位对照 `tests/test_basic_api.py::test_reset_long_control` 复验。
2. **S-CF-SAME-SLOT-2**（`CounterFilter/CounterFilter.sv#L500`）：静态优先级冲突仍在；清洁合法域可达性分析显示，3 端口×4 拍可见期下 occupancy≤12 且每沿 dequeue 数 d≤occupancy，入队槽位相对 deqPtr 位于 `[occupancy, occupancy+k-1]`（k≤3，最大 14 不回绕），出队槽位位于 `[0,d-1]`，因 occupancy≥d 两者不重叠，同槽碰撞在清洁合法流量不可达（需 ≥13 占用或复位破坏指针）。现有签名全量 `results/20261225T115647Z-f9c65216` 的 `test_capacity_wrap`、`test_same_cycle_enq_query`、`test_legal_domain_max` PASS，覆盖占用 12/回绕/同拍查询但未触发碰撞。缺少 owner 对 CF-FP-006 与 RTL 优先级及可达性的独立确认，保持 `unconfirmed`；未构造非清洁/越界碰撞探针。后续：owner 确认优先级与合法域；若确认可达，在独立期望与隔离诊断环境下构造碰撞前后拍 query；若确认合法域不可达，再按 out-of-domain 收口并保留 CF-FP-006 冲突修订记录。
3. **S-CF-OVERFLOW-3**（`CounterFilter/FDP.scala#L110`）：生成 RTL 缺 assert 且无 ready/error/occupancy 反馈已静态确认；3 端口×4 拍使清洁状态稳态在途上限 12（<15 物理槽），公开流量不可达 FIFO 满分支，现有签名全量 `test_legal_domain_max`/`test_capacity_wrap` PASS 实测占用 12/回绕无丢失。越界/满溢出接受或拒绝语义由 producer 合法域承接且公开端口无可观察拒绝，故判 `out-of-domain`；`canAlloc=0` 的指针越位路径承接 S-CF-RESET-PIPE-1。后续：请 LoadPipe/DCache producer owner 确认在途上限 12、溢出处置及是否新增观察接口；合同要求时再定义独立期望诊断场景复验。

## 动态验证记录（本阶段）

- 定向运行 `results/20261225T120502Z-7959e64b`，选择 `tests/probe_static_short_reset.py`（文件名不匹配 `test_*.py`，全量目录收集不包含；探针保留供复现），声明 seed 960186（任务默认），call FAIL 1/1。`cases.json` 记录精确 nodeid `tests/probe_static_short_reset.py::test_short_reset_pipeline_probe`、首个 `ScoreboardMismatch`（`cycle_index=6, edge_index=4, port=0, req_valid=1, req_idx=209, req_way=2, resp: expected 1, actual 0`）及 captured stdout 的 `cycle_index=3..5` 观测 `(1,0,1)`。
- 对照与既有原件：签名全量 `results/20261225T115647Z-f9c65216` 仍为 40/40 PASS；其中 `tests/test_basic_api.py::test_reset_long_control`、`test_capacity_wrap`、`test_same_cycle_enq_query`、`test_legal_domain_max` 分别作为清洁长复位、满带宽回绕、同拍可见性与合法占用 12 的现行控制，保持有效且未被本次定向实验替换。
- 波形与根因：对探针 nodeid 调 `WaveInfo(test_case_name="tests/probe_static_short_reset.py::test_short_reset_pipeline_probe", run="results/20261225T120502Z-7959e64b")` 返回 `UT_WAVEFORM_INVALID: Native DUT produced no waveform; check trace build and registration before simulation`；该 run 的 `cases.json` 记 `waveforms: []` 与同一 `waveform_errors`。因此未声称 RTL 根因已确认，也未把日志观测写成 `waveform_evidence`。
- 原件冻结：本阶段未修改测试输入、既有全量运行或已有结果；新增探针运行以新目录发布，原始 FAIL 保留。

## 当前阶段边界

本阶段完成逐源静态审阅、候选可达性/原件核对与 S-CF-RESET-PIPE-1 的定向动态实验；S-CF-SAME-SLOT-2 保持 `unconfirmed`，S-CF-OVERFLOW-3 判 `out-of-domain`，S-CF-RESET-PIPE-1 虽有真实定向 FAIL 观测但因 CF-RESET-PIPELINE basis=open 且无波形证据保持 `unconfirmed`。未确认任何 `rtl` 根因；独立需求资料、producer 合同、波形采集与修复复验仍是后续关闭条件。
