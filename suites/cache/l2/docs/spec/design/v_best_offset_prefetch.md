
# v_best_offset_prefetch 设计规格与复验范围

## 当前阶段与结论边界

本文记录 `l2/v_best_offset_prefetch`（top `VBestOffsetPrefetch`）在功能规格分析阶段的固定输入、节点对应、行为族、功能要求、检查点、端口合同、合法前提、责任边界、观察精度和逐行追溯。本文以上一阶段已验收的 `input_inventory`、范围约定和 RTL 身份为基线；本阶段不编写激励代码、不运行构建或仿真，也不产生本轮硬件 PASS/FAIL 结论。

本次资料模式为 `derive`。`ut_project/results/input_inventory.json` 的 `documents` 为空，工作区没有启动时提供的独立接口、算法或微架构规格。`baseline.json`、`COVERAGE-POLICY.json` 和 `input_inventory.json` 只确认基线身份、RTL 文件集合、哈希及验收政策，不能证明模块功能正确。因此，所有由当前 RTL 推导的功能条目都保持 `inferred` 或 `open`；不得把 RTL、端口形状、上一版报告、suite scaffold 或本文自身升级为 `confirmed` oracle。

`previous_project` 仅作只读历史参考。其最终报告记录的上一轮总体结论仍为 `INCOMPLETE`：58 个执行节点为 PASS、22 个 FC/CK 语义保持 UNCERTAIN、没有记录到真实 FAIL，15 个静态候选仍为 `unconfirmed`。这些历史结果都不得作为本次 `public-9b0eeb0a5` 基线的通过凭据；本轮必须使用本工作区的新构建和新结果目录重新取证。

## 固定输入、参数与工程入口

| 项目 | 本轮约定 |
| --- | --- |
| DUT | `l2/v_best_offset_prefetch`，RTL top 为 `VBestOffsetPrefetch` |
| 固定主线 | 香山公开主线 `public-9b0eeb0a5`，完整提交 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` |
| 配置 | `DefaultConfig` |
| RTL 生成信息 | 全部 20 个登记文件头均为 `CIRCT firtool-1.162.0-param` |
| RTL 范围 | `COVERAGE-POLICY.json` 与 `input_inventory.json` 登记的 20 个只读 `inputs/rtl/*.sv` 文件，共 7936 条物理行 |
| 顶层文件身份 | `inputs/rtl/VBestOffsetPrefetch.sv`，SHA-256 `0f296c56d2041be85fbc30044117324b3b6e7ef34c4deac069e5dfcaed374b56` |
| 参数 | 在 20 个登记 RTL 文件中未发现 Verilog `parameter` 或 `localparam`；本轮只验证固定接口宽度 |
| 工程布局 | `ut_project/workspace.json` 登记 schema 2、`environment=env/__init__.py`、`tests=tests` |
| 设计/验证规格 | `docs/spec/design/v_best_offset_prefetch.md`、`docs/spec/verification/v_best_offset_prefetch.md` |
| 受管构建配方 | `ucagent-ut.yaml` 已登记 `source_file=inputs/rtl/VBestOffsetPrefetch.sv`、`top=VBestOffsetPrefetch`、其余 19 个 RTL 作为 `filelist` |
| 执行参数 | 后续受管构建使用 `jobs=2`、`timing=false`、`build_timeout=14400`；运行种子 `1`、单 worker、超时 1800 秒 |
| 盘点结果 | `ut_project/results/input_inventory.json` 与实际 `UTProject inspect` 的 20 个哈希、DUT 映射和入口一致，本阶段不覆盖该盘点原件 |

## 节点对应与历史版本差异

清单中的 20 个文件形成以下真实层次，后续行为与覆盖项必须按该边界归属：

| 模块节点 | 文件与实例关系 | 本层职责 |
| --- | --- | --- |
| `VBestOffsetPrefetch` | `inputs/rtl/VBestOffsetPrefetch.sv`，top 层级实例 1 个 | 聚合训练入口、候选形成/门控、五个子模块和顶层可观察端口 |
| `DelayQueue_1` | top 下 1 个实例 | 延迟反馈 FIFO、倒计时和输出保持 |
| `RecentRequestTable_1` | top 下 1 个实例，内含 `SRAMTemplate_317` 及底层 `sram_array_1p256x13...`、`array_256x13` | 最近请求集合/标签查写、读写仲裁和响应流水 |
| `OffsetScoreTable_1` | top 下 1 个实例 | 72 候选教师扫描、评分、阶段提交与 offset/disable 状态 |
| `PrefetchReqBuffer` | top 下 1 个实例，内含 `TwoLevelRRArbiter_13/14` 及 `FastArbiter_27/29` | 16 槽请求缓冲、同页/TLB 路径、过滤、重放和输出仲裁 |
| `StudentCoverageLearner_1` | top 下 1 个实例，内含 `StudentFilterTable_1`、`SelectByFn_3/4/5` | 学生池、过滤表查询/更新、排序与候选选择 |
| `StudentFilterTable_1` | 学生层下 1 个实例，内含 4 个 `SRAMTemplate_318`、底层 `sram_array_1p64x64...` 与 `array_64x64` | 四张 64x64 覆盖位图及外部 SRAM/MBIST 透传 |

上一版只读参考记录的旧身份为提交 `5c80ed989e73627875fc0d7ff03516daee0aec84`、CIRCT `firtool-1.149.0`、20 个 RTL 共 7912 条物理行、顶层 SHA-256 `5549f1cbbbadeaa780dcd3d183d5d9147d98bf939b8903b10edba08cce9a488a`。本轮为 `9b0eeb0a5`、`firtool-1.162.0-param`、7936 行、顶层哈希 `0f296c...4b56`，确实是新 RTL 输入。

可确认的保守对应如下：

- 文件集合、20 个模块名、顶层主要端口名/方向和 7 个功能域与上一版规格保持一致，因此本轮沿用 `FG-TRAIN`、`FG-ISSUE`、`FG-TEACHER`、`FG-STUDENT`、`FG-REQUEST`、`FG-RESET`、`FG-MEM` 及既有 `FC-*` ID 作为迁移锚点。
- `previous_project` 只包含旧验证源码与报告，不包含旧 RTL 原文或逐文件旧哈希。除上述已记录元数据外，不能声称完成逐行源码 diff 或证明生成器升级无语义变化。
- 后续设计理解和静态复核必须直接重读当前 20 个文件，按节点登记新增、修改、删除及受影响要求；任何未由当前 RTL 复核的旧条目保持候选状态。受管构建和真实运行必须全部重做，不能复用旧 receipt、旧 package 或旧结果目录。

## 依据状态与独立来源

`ut_project/results/input_inventory.json` 的 `documents` 为空，本轮启动时没有提供独立接口、协议、算法或微架构规格。`baseline.json`、`COVERAGE-POLICY.json` 和盘点清单只确认基线身份、输入哈希与验收政策，不能作为功能 oracle。因此本阶段不产生任何 `confirmed` 功能要求：从当前 RTL 直接推导的行为记为 `inferred`，涉及系统意图、合法输入域、外部协议时序或缺少导出观察的条目记为 `open`，并保留 `next_action`。

| 来源 | 本轮核对内容 | 证据等级与限制 |
| --- | --- | --- |
| `ut_project/results/input_inventory.json` | DUT、工程入口、20 个 RTL 文件及逐文件 SHA-256 | 只确认本轮输入身份，不证明模块功能 |
| `inputs/rtl/VBestOffsetPrefetch.sv:46-163` | 全部顶层端口、方向与位宽 | 端口形状不等于接口语义 |
| `inputs/rtl/VBestOffsetPrefetch.sv:165-431` | 训练握手、候选地址计算、issue gate、五个子模块互连 | 仅 RTL，行为只能记为 `inferred` 或 `open` |
| `inputs/rtl/OffsetScoreTable_1.sv:66-194,279-407,540-545,546-1386,1572-1581` | 72 个候选 offset、分数更新、阶段终止和提交、测试请求关联 | 候选集合和系统意图无独立资料 |
| `inputs/rtl/DelayQueue_1.sv:46-180,181-352,476-478` | 16 项延迟反馈环、默认延迟、倒计时和背压 | 反馈是否应溢出丢失无独立资料 |
| `inputs/rtl/RecentRequestTable_1.sv:78-108,137-171` | 256 项最近请求表、集合/标签映射、读写互斥和响应流水 | 哈希/标签定义与读延迟只有 RTL 依据 |
| `inputs/rtl/StudentCoverageLearner_1.sv:129-328,420-589` | 四条目学生池、过滤查询/更新、训练提交、选择与替换 | 排名、信心和覆盖意图无独立资料 |
| `inputs/rtl/StudentFilterTable_1.sv:143-316,381-510` | 四张 64x64 bitmap 表的查询、更新、清除和环回索引 | 内部存储编码只有 RTL 依据 |
| `inputs/rtl/PrefetchReqBuffer.sv:258-740,1042-1093,1299-1531` | 16 项请求缓冲、去重/丢弃、TLB/PMP 过滤、miss 重放与输出仲裁 | 无输入 ready、无响应标签、输出稳定性需独立协议确认 |
| `inputs/rtl/TwoLevelRRArbiter_13.sv:46-242`、`inputs/rtl/TwoLevelRRArbiter_14.sv:46-451`、`inputs/rtl/FastArbiter_27.sv`、`inputs/rtl/FastArbiter_29.sv` | 16 路两级轮询仲裁与 payload 选择 | 只证明实现策略 |
| `inputs/rtl/SRAMTemplate_317.sv:78-166`、`inputs/rtl/SRAMTemplate_318.sv:76-146`、`inputs/rtl/sram_array_*`、`inputs/rtl/array_*` | 五组单端口 SRAM、读写封装、MBIST mux、复位清扫 | MBIST 控制协议与无有效位的读返回为 `open` |
| `previous_project/docs/spec/design/v_best_offset_prefetch.md`、`previous_project/docs/Report.md` | 上一基线 `5c80ed989e73627875fc0d7ff03516daee0aec84` 的历史设计理解、场景和 58 个历史 PASS、22 个 UNCERTAIN、15 个未确认静态候选 | 只作只读历史参考；旧 RTL 原文、旧 receipt 和旧结论均不能确认本轮基线 |
| `COVERAGE-POLICY.json` | 覆盖率目标和缺口复核要求 | 验收政策，不是 DUT 行为规格 |

## 模块层次与接口责任

当前 20 个登记 RTL 形成以下实例闭包，后续行为分组、节点追溯和覆盖率归属必须按该边界划分：

```text
VBestOffsetPrefetch
  DelayQueue_1
  RecentRequestTable_1
    SRAMTemplate_317
      sram_array_1p256x13m13s1h0l1b_l2_pftch_rrt
        array_256x13
  OffsetScoreTable_1
  PrefetchReqBuffer
    TwoLevelRRArbiter_13
      FastArbiter_27 x2
    TwoLevelRRArbiter_14
      FastArbiter_29 x2
  StudentCoverageLearner_1
    StudentFilterTable_1
      SRAMTemplate_318 x4
        sram_array_1p64x64m1s1h0l1b_l2_pftch x4
          array_64x64 x4
    SelectByFn_3 / SelectByFn_4 / SelectByFn_5
```

| 节点 | 直接接口与关键内部交接 | 本层责任与边界 |
| --- | --- | --- |
| `VBestOffsetPrefetch` | 顶层训练、配置、TLB/PMP、输出 ready、五组 SRAM/MBIST 端口 | 聚合并分发训练；形成候选地址与门控；不产生独立功能 oracle |
| `DelayQueue_1` | `io_pfCtrlOfDelayLatency[9:0]`、44 位输入地址、`io_out_ready`、50 位输出地址；无 full/ready/drop 导出 | 16 项延迟 FIFO、倒计时和头项保持；满队列策略保持 `open` |
| `RecentRequestTable_1` | 50 位写数据、50 位读地址加 10 位 test offset 与 7 位 ptr、7 位 ptr/hit 响应；外接 `bore` 256x13 SRAM | 最近集合/标签查写、读优先和两拍响应；复位清扫窗口不向上层导出 |
| `OffsetScoreTable_1` | 50 位训练基址、`io_req_ready`、10 位 prefetch offset/disable、阶段脉冲/提交值、测试请求与响应 | 72 候选扫描、5 位饱和分数、严格更优替换、阶段终止和提交 |
| `PrefetchReqBuffer` | 候选输入无 ready；50 位虚拟候选、needT/source、同页标志和 48 位物理候选；TLB/PMP 响应；输出 ready/valid 与六字段 payload | 16 槽去重/分配、同页或 TLB 路径、异常/PMP/PBMT 过滤、miss 重放、轮询交付 |
| `StudentCoverageLearner_1` | 训练 ready/valid 与 50 位地址、延迟反馈、教师阶段提交、selectedOffset/selectedEnable；外接四张过滤表 SRAM | 四条目学生池、覆盖统计、信心/排序、注入/替换和选择；内部池不直接导出 |
| `StudentFilterTable_1` | 50 位查询、四张 64x64 表、四路 10 位 offset 与 valids 更新、clear；外部四组 MBIST 端口 | 地址折叠、位图查询、延迟反馈置位和逻辑有效标记清除 |
| `SRAMTemplate_317/318` | 内部单端口读写、外部 MBIST `ack` 覆盖、`ram_hold`、mask 与 `rdata` | 包装器路由和流水；真实宏时序、未用控制位和并发所有权需外部合同 |

## 功能模型

以下描述是当前固定 RTL 的可复现组合关系和时序推断，不是已确认的系统需求。后续检查点必须通过真实顶层端口或明确承接的子模块接口观察，不能读取内部状态作为 expected。

### 训练与四路并行后果

顶层把训练 `vaddr[43:0]` 左移 6 位形成 50 位内部地址：`s0_oldFullAddr = {io_train_bits_vaddr, 6'h0}`。顶层 `s0_ready = _scoreTable_io_req_ready & _student_io_train_ready`，`s0_fire = s0_ready & io_train_valid`，并直接赋值 `io_train_ready = s0_ready`。教师评分器 `io_req_ready` 等于其 `state`；学生 `io_train_ready` 等于“非学生提交拍、非教师阶段结束脉冲且过滤表查询 ready”的与；顶层 ready 不检查 `io_enable`、`io_fdbkDegree`、延迟队列满状态或最近请求表复位清扫完成。

一次真实训练握手并行产生四类根事务：

1. 在上升沿锁存 `needT`、`source`、候选虚拟地址、候选物理地址和同页标志，下一拍进入候选门控与请求缓冲入口；
2. 向 `DelayQueue_1` 写入未加 offset 的 44 位 `vaddr`，配置延迟后用于学生过滤更新和最近请求表写入；
3. 在教师 `state=1` 时向 `OffsetScoreTable_1` 发出一次测试请求，携带当前 `ptr`、测试 offset 和基址；
4. 在学生非提交拍且非教师阶段结束时查询 `StudentFilterTable_1` 的四张位图，统计当前候选覆盖。

`io_enable=0` 不阻止训练握手、延迟入队、教师评分或学生查询；它只阻止候选进入请求缓冲。候选路径的 `io_enable` 当前在两处参与门控：接受沿写入 `s1_req_valid` 时一次，下一拍请求缓冲入口再次与门；因此接受拍或下一拍任一为 0 都会抑制该候选。`io_fdbkDegree=0` 也只在下一拍缓冲入口抑制候选，不回滚已经发生的学习副作用。

### 教师候选扫描

教师评分表保存 72 个 10 位候选 offset、各候选 5 位饱和命中分数、当前 `ptr[6:0]`、已完成轮数 `round[5:0]`、当前最佳 offset/分数和阶段输出。`ptr=0..71` 依次遍历 `OffsetScoreTable_1.sv:66-194` 的 72 个候选值，`ptr==7'h47` 后回绕并把 `round` 加一。每次测试请求只在教师 `state=1` 且顶层训练真正接受时有效；测试响应携带原始 `ptr` 与 `hit`。

命中时对应分数饱和加一，最大为 31；只有 `newScore > bestScore` 才替换 `bestOffset`，同分保持先到候选。`phaseEndCommit` 在当前 `state` 且“命中后新分数达到 31”或 `round > 49` 时成立；阶段提交值 `phaseBestOffset` 为本次严格更优的新候选或原最佳，`phaseIssueEnable` 只在所选分数至少为 2（`score[4:1] != 0`）时为 1。阶段结束后，下一次非教师 `state` 拍才把 `bestOffset` 写入 `prefetchOffset`，并以 `bestScore < 2` 更新 `prefetchDisable`。复位初值为 `prefetchOffset=2`、`prefetchDisable=0`；复位释放后的首个非教师 `state` 拍会把禁用状态更新为 1。

需要保留的未确认语义包括：最近请求表测试查询使用 `base - sign_extend(testOffset) * 64`，而预取候选使用 `base + sign_extend(issueOffset) * 64`，符号方向相反；阶段在 `round` 或饱和条件满足时结束，终止边界附近尚未返回的测试响应在 `state=0` 时被忽略。上述两点在没有独立算法合同前不得静默改写为正确规则。

### 延迟反馈与最近请求表

`DelayQueue_1` 是 16 项环形 FIFO。入队时加载 10 位倒计数值：`io_pfCtrlOfDelayLatency` 非零时使用该值，为 0 时使用固定值 300；每个非复位上升沿对非零计数减一。头项计数到 0 后保持输出直到 `io_out_ready`，输出地址恢复低 6 位零，即 `{vaddr, 6'h0}`。队列满时顶层训练仍可握手，但该延迟项被内部条件静默丢弃。

延迟输出先尝试写入最近请求表，同时作为学生过滤更新事件。最近请求表读优先：存在教师测试读时写请求被屏蔽，延迟项等待无读空拍；读和写都把地址折叠为 256 个集合之一（`addr[13:6] ^ addr[21:14]`），存储 1 位有效位和 12 位标签（`addr[25:14]`）。测试查询先用 26 位回绕地址 `io_r_req_bits_addr[25:0] - sign_extend(testOffset) * 64`，再按相同集合异或和标签比较，并经过内部 `s1/s2` 有效流水返回原始 `ptr` 与 `hit`。

最近请求表的 `SRAMTemplate_317` 在复位释放后扫描 256 个地址写清零。扫描期间内部读写 ready 为 0，但顶层 `io_train_ready` 不反映该窗口；扫描地址仍每拍推进，若 `ram_hold=1` 阻止当拍写，扫描不会重试该地址，仍在第 256 拍后退出扫描。合法恢复窗口和早训练后果需要独立合同确认。

### 学生池与过滤表

学生维护四个池条目，每项包含有效位、10 位有符号 offset、10 位绝对 offset、2 位信心、12 位当前阶段覆盖和 12 位上一阶段覆盖。四张 64x64 位图分别对应四个池条目：

- 正常阶段收到训练地址时，以 `addr[11:6]` 为位号、按 `addr[14:12] ^ addr[17:15] ^ ... ^ addr[47:45]` 折叠高 3 位并与 `addr[49:48]` 异或，形成查询集合；响应有效且逻辑行有效时，对应池条目当前覆盖加一；
- 延迟反馈可用时，对每个有效池条目计算 50 位回绕地址 `baseAddr + sign_extend(offset) * 64` 并写入对应表；逻辑行首次使用时用全 1 写掩码写入单热数据，从而清行并置目标位，后续只置目标位；
- 教师阶段结束脉冲或学生提交拍把四张表的逻辑有效行标记清零，并阻止查询/更新；SRAM 物理内容不要求同步清零；
- 教师阶段结束且教师 `issueEnable=1` 时，若最佳 offset 尚不在池中则注入：优先最低编号空槽，否则按“信心低、上一阶段覆盖低、绝对 offset 大、有符号 offset 小”选择 victim；若最佳 offset 已在池中则记录匹配而不重复注入；
- 学生选择按“当前覆盖高、信心高、绝对 offset 小、有符号 offset 小”排名；学生提交拍更新 `selectedOffset/selectedEnable` 时使用提交前池状态，因此新注入 offset 要到后续阶段才可能被选中；
- 阶段更新信心时，best 与 worst 不同时 best 槽写 `2'b01`、worst 槽写 `2'b11`，其余有效槽保持；best 与 worst 相同时不改信心。

### 候选地址与发出门控

训练握手时选择 `issueOffset`：学生 `selectedEnable=1` 时使用 `selectedOffset`，否则使用教师 `prefetchOffset`。内部候选虚拟地址为 50 位回绕加法 `{train_vaddr, 6'b0} + sign_extend(issueOffset) << 6`；候选物理地址为 48 位回绕加法 `{train_tag, train_set, 6'b0} + sign_extend(issueOffset) << 6`。`samePagePaddrValid` 在候选内部虚拟地址 `[49:12]` 等于训练基址 `vaddr[43:6]` 时为 1，即候选未跨 4 KiB 页边界。

下一拍候选进入请求缓冲的条件是：训练握手已发生、接受沿 `io_enable=1`、学生选中有效或教师 `prefetchDisable=0`、`issueGate_conf[3:1] != 3'h7`；此外缓冲入口拍 `io_enable=1` 且 `io_fdbkDegree != 0`。`issueGate_conf` 是 4 位门控计数器，异步复位为 0，只在教师 `phaseEndPulse` 时更新：教师禁用为真时加 2 并封顶 15，否则减 1 并在 0 停止；14 和 15 使 `[3:1]=7` 并阻断候选。由于阶段脉冲拍读到的 `prefetchDisable` 仍是上一阶段值，门控计数相对新阶段有一拍偏差，这一语义保持 `open`。

`io_fdbkDegree` 在顶层只参与“是否非零”的缓冲入口门控，未传给请求缓冲；输出仲裁所有槽位的 `cdpPfDepth` 固定为 `2'b00`。输入编码 1、2、3 与期望预取深度之间没有可证明映射。

### 请求缓冲、TLB/PMP 与输出

请求缓冲有 16 个槽位，没有输入 ready，也不返回接受/丢弃信号。内部候选在下列条件同时成立时才进入下一拍分配：

- `io_in_req_valid=1`，且当前输入页号 `full_vaddr[49:6]` 不同于上一拍有效输入页号（连续同页静默丢弃）；
- 当前所有有效槽位中没有与输入 `(vaddr[49:6], needT, source)` 完全相同的三元组；
- 存在至少一个无效且不是当前待分配目标的槽位。

满足时选择最低编号空槽；分配控制晚一拍，槽位有效位与 payload 再下一拍写入。不满足时输入被静默丢弃，后续无法仅凭输出区分连续同页、完整键重复、满槽或过滤丢弃。

每个槽位有两条路径：

- `samePagePaddrValid=1`：分配时直接保存同页物理地址页号并置 `paddrValid=1`，不发 TLB 请求；
- `samePagePaddrValid=0`：清除 `paddrValid`，向 TLB 仲裁器提供 `{vaddrNoOffset, 6'h0}`，等待响应。

TLB 请求由 `TwoLevelRRArbiter_13` 选择，输出经寄存器形成单拍 `io_tlb_req_req_valid`，没有 ready；内部用 `s1/s2/s3_tlb_fire_oh` 抑制同一槽位在途重复请求，并把响应与固定流水级配对。非 miss 响应在 GPF、PF、AF、PMP load、PMP MMIO、PBMT=1 或 PBMT=2 任一成立时丢弃；否则把 `paddr_0[47:6]` 写入槽位并置 `paddrValid=1`。首次 miss 将 `replayEn=1`、重放计数置 10；计数非零时该槽位不参加 TLB 仲裁，计数到 0 后重试一次；同一槽位第二次 miss 丢弃。PMP 两个输入没有独立 valid，也不在响应寄存器中，而是在下游判断拍直接采样；响应延迟、顺序、outstanding 与 PMP 对齐合同均为 `open`。

`paddrValid=1` 的槽位参加 `TwoLevelRRArbiter_14` 两级轮询输出。`io_req_valid` 为仲裁有效，`io_req_ready` 低时槽位不消费；仅在 `io_req_valid && io_req_ready` 的上升沿清除被选槽位并更新轮询状态。输出字段为：`tag=paddr[47:16]`、`set=paddr[15:6]`、`vaddr=candidate_vaddr[49:6]`、原 `needT/source`，以及常量 `cdpPfDepth=2'b00`。若背压期间没有新槽位变得可输出，选择保持；若期间新增更高优先 eligible 槽位，组合仲裁可能改变等待中的 payload，稳定性语义保持 `open`。

### 复位与初始化

顶层和主要子模块的控制状态使用高有效异步复位：清除顶层 `s1_req_valid` 与 `issueGate_conf`，教师状态/分数/阶段脉冲，学生池/提交状态/过滤表逻辑有效标记，延迟队列有效位和指针，请求缓冲 16 个 valids、TLB 发射流水与输出仲裁有效项，以及最近请求表读流水和 SRAM 包装器响应有效位。若干 payload 寄存器没有复位分支，只在对应 valid 或握手时写入，在 valid=0 时不得作为功能区解释；SRAM 物理阵列没有统一异步清零。

最近请求表的 256x13 SRAM 在复位释放后自行扫描 256 拍。扫描完成前其内部读写 ready 为 0，但顶层 `io_train_ready` 不反映该窗口；若 `ram_hold=1`，被阻止的清扫写不会重试。正常观测前提是复位后至少等待 256 个上升沿且清扫期间 `ram_hold=0`；更早训练、reset release 相位或被 hold 跳过的地址应保留为 `open` 的恢复检查，而不是正常学习结果。

### 五组 SRAM/MBIST 接口

- `bore` 对应最近请求表的 256x13 SRAM；`bore_1` 至 `bore_4` 对应学生四张 64x64 位图 SRAM；
- 内部读写使用单端口阵列；`ack=1` 时外部 MBIST 控制覆盖内部访问：256x13 组使用 `addr_rd[7:0]`（忽略高位 `addr[8]`）、`re/we/wdata`，`wmask` 与 `selectedOH` 未参与该阵列写入；64x64 组使用 `addr_rd[5:0]`（忽略 `addr[6]`）、`re/we/wdata`，并在 `selectedOH=1` 时采用外部 `wmask`，否则写掩码为 0；
- 两组包装器的 `..._array` 输入未参与实际阵列寻址；`..._addr` 在当前 MBIST 路径也未使用；`ram_bypass`、`ram_bp_clken` 传入底层包装器但当前模块内未使用；`ram_aux_clk`、`ram_aux_ckbp`、`ram_mcp_hold`、`cgen` 在 `SRAMTemplate_317/318` 中未使用；
- `ram_hold` 阻断写（包括复位清扫写和外部写），不阻断读；内部读返回来自阵列寄存地址路径，外部 MBIST `..._rdata` 经 `respReg/rdataReg` 流水，二者均没有独立 valid；
- 正常业务与 MBIST 并发时的所有权、地址裁剪、mask 和完成时刻没有独立合同，不能把未使用控制位默认为“已验证”，也不能据此删除端口。

## 端口合同

### 时钟、控制与训练接口

| 端口 | 方向与位宽 | 当前 RTL 驱动/采样关系 |
| --- | --- | --- |
| `clock` | input 1 | 所有控制寄存器在上升沿采样；SRAM 单端口在上升沿访问 |
| `reset` | input 1 | 高有效异步复位；主要 valid/state 立即清除，SRAM 256 项清理由释放后的时钟扫描完成 |
| `io_enable` | input 1 | 接受沿和下一拍缓冲入口均参与候选门控；不阻止训练学习或延迟入队 |
| `io_pfCtrlOfDelayLatency` | input [9:0] | 延迟队列入队拍解释；0 映射为 300，其余按无符号倒计数 |
| `io_fdbkDegree` | input [1:0] | 请求进入缓冲的拍用于 `!=0` 门控；具体深度语义未证明，不复用于 `cdpPfDepth` |
| `io_train_ready` | output 1 | 教师评分 ready 与学生训练 ready 的与；不反映最近请求表初始化 ready、延迟队满、`io_enable` 或 `io_fdbkDegree` |
| `io_train_valid` | input 1 | 仅在 `valid && ready` 的上升沿构成训练握手 |
| `io_train_bits_tag` | input [31:0] | 握手拍捕获，与 `set` 拼接并加偏移，形成同页物理候选 |
| `io_train_bits_set` | input [9:0] | 握手拍捕获，与 `tag` 拼接并加偏移 |
| `io_train_bits_needT` | input 1 | 握手拍捕获，随候选请求传递并参与请求去重键 |
| `io_train_bits_source` | input [7:0] | 握手拍捕获，随候选请求传递并参与请求去重键 |
| `io_train_bits_vaddr` | input [43:0] | 握手拍左移 6 位形成内部地址；进入延迟队列、教师测试读、学生查询和候选计算 |

### TLB、PMP 与输出接口

| 端口 | 方向与位宽 | 当前 RTL 驱动/采样关系 |
| --- | --- | --- |
| `io_tlb_req_req_valid` | output 1 | 请求缓冲 TLB 仲裁有效项的寄存单拍输出；外部无 ready，RTL 视为发出即受理 |
| `io_tlb_req_req_bits_vaddr` | output [49:0] | 候选内部虚拟地址页基址，低 6 位固定为 0 |
| `io_tlb_req_resp_valid` | input 1 | 无 ready；按请求缓冲 `s3_tlb_fire_oh` 流水配对，精确延迟合同为 `open` |
| `io_tlb_req_resp_bits_paddr_0` | input [47:0] | 与响应 valid 同拍捕获；成功时只保留 `[47:6]` 作为页地址 |
| `io_tlb_req_resp_bits_pbmt` | input [1:0] | 与响应同拍捕获；非 miss 时值 1 或 2 导致丢弃 |
| `io_tlb_req_resp_bits_miss` | input 1 | 与响应同拍捕获；控制首次重放或第二次丢弃 |
| `io_tlb_req_resp_bits_excp_0_gpf_ld` | input 1 | 与响应同拍捕获；非 miss 时导致丢弃 |
| `io_tlb_req_resp_bits_excp_0_pf_ld` | input 1 | 与响应同拍捕获；非 miss 时导致丢弃 |
| `io_tlb_req_resp_bits_excp_0_af_ld` | input 1 | 与响应同拍捕获；非 miss 时导致丢弃 |
| `io_tlb_req_pmp_resp_ld` | input 1 | 无独立 valid；在下游判断拍直接采样，1 导致丢弃 |
| `io_tlb_req_pmp_resp_mmio` | input 1 | 无独立 valid；采样时机同 `pmp_resp_ld`，1 导致丢弃 |
| `io_req_ready` | input 1 | 与 `io_req_valid` 构成输出接受；低时当前 eligible 槽位不消费 |
| `io_req_valid` | output 1 | 至少一个槽位 `valids && paddrValid` 时为 1；由两级轮询仲裁选择 |
| `io_req_bits_tag` | output [31:0] | 被选槽位物理地址 `[47:16]` |
| `io_req_bits_set` | output [9:0] | 被选槽位物理地址 `[15:6]` |
| `io_req_bits_vaddr` | output [43:0] | 被选槽位候选内部虚拟地址 `[49:6]` |
| `io_req_bits_needT` | output 1 | 训练输入原值，随槽位保存并在输出消费 |
| `io_req_bits_source` | output [7:0] | 训练输入原值，随槽位保存并在输出消费 |
| `io_req_bits_cdpPfDepth` | output [1:0] | 当前 RTL 所有请求路径均固定为 `2'b00`；与 `io_fdbkDegree` 的关系为 `open` |

### 五组 SRAM/MBIST 可变端口

下表覆盖 `bore` 与 `bore_1..bore_4` 五个实例。读写请求由外部在对应 `ack=1` 时驱动，数据返回没有 valid。

| 端口族 | `bore`（256x13） | `bore_1..bore_4`（各 64x64） |
| --- | --- | --- |
| `..._addr` | input [8:0] | input [6:0]；当前 MBIST 路径未使用 |
| `..._addr_rd` | input [8:0]；`ack=1` 时取低 8 位寻址 | input [6:0]；`ack=1` 时取低 6 位寻址 |
| `..._wdata` | input [12:0] | input [63:0] |
| `..._wmask` | input 1；当前 256x13 阵列不使用 | input [63:0]；`ack=1 && selectedOH=1` 时生效，否则为全 0 |
| `..._re` | input 1；`ack=1` 时驱动外部读 | input 1；`ack=1` 时驱动外部读 |
| `..._we` | input 1；`ack=1` 且未被 `ram_hold` 阻止时写 | input 1；`ack=1` 且未被 `ram_hold` 阻止时写 |
| `..._rdata` | output [12:0]；MBIST 返回寄存器 | output [63:0]；MBIST 返回寄存器 |
| `..._ack` | input 1；选择外部 MBIST 读/写并覆盖内部访问 | input 1；选择外部 MBIST 读/写并覆盖内部访问 |
| `..._selectedOH` | input 1；当前 256x13 路径未使用 | input 1；控制外部 `wmask` 是否传入阵列 |
| `..._array` | input [3:0]；当前路径未使用 | input [3:0]；当前路径未使用 |

### 五组 SRAM/MBIST 共享控制端口

每个后缀 `bore`、`bore_1`、`bore_2`、`bore_3`、`bore_4` 都有下列独立一位输入：

| 端口模式 | 方向与位宽 | 当前 RTL 观察 |
| --- | --- | --- |
| `sigFromSrams_<group>_ram_hold` | input 1 | 阻止该实例写使能；不阻止读 |
| `sigFromSrams_<group>_ram_bypass` | input 1 | 传到最底层包装器，但当前模块内未使用，无可观察效应证明 |
| `sigFromSrams_<group>_ram_bp_clken` | input 1 | 传到最底层包装器，但当前模块内未使用，无可观察效应证明 |
| `sigFromSrams_<group>_ram_aux_clk` | input 1 | SRAM 包装器端口存在但未使用；不能假定其时钟门控语义 |
| `sigFromSrams_<group>_ram_aux_ckbp` | input 1 | SRAM 包装器端口存在但未使用；不能假定其时钟门控语义 |
| `sigFromSrams_<group>_ram_mcp_hold` | input 1 | SRAM 包装器端口存在但未使用 |
| `sigFromSrams_<group>_cgen` | input 1 | SRAM 包装器端口存在但未使用 |

## 责任边界与合法输入约定

本 DUT 接收训练事务、外部 TLB/PMP 响应和下游 ready，并输出候选预取请求与五组 SRAM/MBIST 可观察端口。DUT 责任与外部承接必须分开：

| 行为域 | 本层责任 | 上游/下游或外部承接 | 当前依据状态 |
| --- | --- | --- | --- |
| 训练与候选生成 | 按自己的 ready/门控规则接受训练，形成延迟反馈、教师/学生学习与候选输出 | 上游须提供一致且可接受的 `tag/set/vaddr/needT/source` 及允许的配置切换；该协议尚无独立合同 | inferred/open |
| 延迟反馈与最近表 | 维护内部 FIFO、集合/标签状态、读优先和响应流水 | 延迟单位、满队列策略、哈希/标签和复位恢复窗口需系统侧确认 | inferred/open |
| 教师学习 | 维护候选分数并在阶段边界提交 offset/issue-enable | 固定候选集合、50 轮边界、迟到响应丢弃及 `base-offset` 匹配方向需算法合同确认 | inferred/open |
| 学生学习 | 查询/更新四张位图，维护四项池并选择/替换 offset | 过滤编码、排名、信心和替换意图需算法合同确认；内部状态不得作为 expected | inferred/open |
| 请求缓冲与 TLB/PMP | 在 DUT 内去重、筛选、重放并按轮询交付 | 外部须保证 TLB/PMP 响应时序、顺序和 PMP 对齐；当前接口缺少请求 ID 与独立 PMP valid，不能凭空追加协议保证 | inferred/open |
| 输出握手 | 在 `io_req_ready` 下交付所选槽位完整字段并消费一次 | 下游背压稳定性和公平性合同缺失；只能区分本层 observed behavior 与已确认协议义务 | open |
| 复位与恢复 | 异步复位撤销可见控制状态；释放后初始化内部存储 | 顶层 ready 不暴露最近表清扫完成；合法早训练窗口和 reset release 合同缺失 | inferred/open |
| 五组 SRAM/MBIST | 暴露包装器读写、hold、ack、mask 和原始 rdata | 真实宏/MBIST 时序、rdata valid、地址裁剪、未用控制位和并发所有权由存储/SoC 层确认 | open |

合法输入域只能从后续独立合同或明确标注的 RTL 推断中取得。端口可表示值不自动等于系统可达合法值；复位初始状态、同拍竞争、背压、满队列、flush/cancel 边界、TLB miss 重试、异常优先级、MBIST 与内部访问并发等，没有确认前均不得作为已确认功能反例。来自 RTL 的 characterization 结果可以记录，但必须保留其推断来源与适用范围。

### 合法输入前提与责任移交

| 输入/行为 | 当前 RTL 可表示的域 | 尚未确认的合法前提 | 上下游责任 |
| --- | --- | --- | --- |
| 训练字段 | 各端口全位宽 | `tag/set` 与 `vaddr` 的映射、对齐单位、无效编码、源字段含义 | 上游产生一致缓存请求；DUT 不校验一致性 |
| `io_enable` 与 `io_fdbkDegree` | `enable` 0/1，`fdbkDegree` 0..3 | 动态改变配置的许可、与训练拍的绑定、深度编码 | 系统配置方负责；当前 RTL 仅观察布尔门控 |
| TLB 请求/响应 | 请求 vaddr 50 位；响应字段任意位型 | 接受 backpressure、精确响应延迟、顺序/标签、outstanding 上限 | 外部 TLB 负责按流水返回；DUT 不产生请求 ID |
| PMP/MMIO | 两个独立输入 | 与 TLB 响应的有效位和拍级绑定 | 外部 TLB/PMP 负责对齐；当前 RTL 无独立 PMP valid |
| 预取输出背压 | `io_req_ready` 任意变化 | valid/payload 等待稳定性、取消、重复或丢弃许可 | 下游负责接受和系统副作用；DUT 记录已分配槽位 |
| 延迟周期 | 0..1023 | 0 映射 300 是否符合系统意图、队列满是否允许静默丢弃 | 配置方选择；DUT 不报告溢出 |
| SRAM 正常业务与 MBIST | `ack` 0/1，各数据/地址全宽 | 正常业务与 MBIST 是否互斥、`array/addr` 编码、rdata 返回延迟 | 外部 MBIST/存储控制器负责；内部 ready 不感知 `ack` |
| 地址 | 固定 44/48/50 位观察面 | 地址空间、4 KiB 页、64B 粒度、进位和回绕是否合法 | 上游地址/页表合同负责；验证应同时保留边界和回绕检查 |

上述“尚未确认的合法前提”在取得独立资料前只能作为 `open` 或 `inferred` 前提，不能从端口可表示值直接升级为系统合法输入。DUT 不负责产生 TLB/PMP 响应、不负责规定下游背压协议、不负责在 MBIST 与内部访问并发时仲裁所有权；这些行为由上游、下游或存储/SoC 层承接，承接本身也不等于已经验证。

## 主要风险与未决项

| 风险 | 影响 | 当前处置与关闭条件 |
| --- | --- | --- |
| 没有独立功能规格或协议文档 | 无法确认任何系统语义，正确 PASS 缺少独立 oracle | 保持全部功能条目为 inferred/open；由设计/系统负责人提供固定版本规格后重新 inspect 并复核 |
| 新主线与生成器版本变化，旧 RTL 不可逐字节比较 | 旧测试可能未覆盖真实新增或变化语义 | 后续逐文件重读当前 RTL，重建新包并执行冒烟、定向、稳定全量；禁止旧收据迁移 |
| 上一轮总体为 INCOMPLETE，22 个语义项 UNCERTAIN | 58 个历史 PASS 可能只证明端口表征而非契约正确 | 保留 UNCERTAIN/open；本轮回执必须逐项绑定自主独立依据或继续标不确定 |
| ready 与后台状态解耦 | 过早训练可能落在最近表清扫、学生查询或队列满窗口而丢失学习后果 | 先做当前 RTL 的明确时序观察；要求上层/系统负责人确认恢复窗口及 ready 语义 |
| 地址符号、页边界和回绕 | `base+offset` 预取与 `base-offset` 教师测试方向不同，易产生同源模型错误 | 用独立二补码/位宽 oracle 和错误算法对照；系统确认后再转 confirmed |
| 教师阶段终止与迟到响应 | 阶段边界可能忽略未返回响应，影响最佳 offset | 通过真实响应流水和边界场景观察；需算法负责人确认末尾响应义务 |
| 学生内部过滤/池状态不可直接观察 | 容易读取内部状态自证或只能验证总后果 | expected 仅来自外部历史和独立模型；必要时只做端到端可分历史或保留 open |
| TLB/PMP 无请求 ID 且 PMP 无 valid | 无法从端口独立证明任意 outstanding/乱序正确性 | 定义可观察的合法响应窗口或向接口负责人索取协议；不得扩大合法域 |
| SRAM/MBIST 无 rdata valid 和宏合同 | hold、ack、mask、地址裁剪及并发所有权无法确认 | 后续仅做有界实现表征，取得宏/SoC 合同后再定义严格完成义务 |

## 观察精度与未证明义务

| id | 字段/行为 | 内部语义宽度 | 实际观察端口 | 判断 | 关闭条件 | 承接 | 影响 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `OBS-OFFSET` | 教师/学生选择 offset | 10 位有符号 | 无直接端口；只可经 `io_req` 的 tag/set/vaddr 间接推断，且可能被门控或过滤 | 留下 | 取得独立算法合同并构造能由输出偏移唯一反推选择的合法历史 | 设计与系统规格负责人 | 不能仅凭输出判定池内排名与分数 |
| `OBS-READY-REASON` | 训练受阻原因 | 教师 state、学生 state、过滤 ready、RRT/延迟状态 | 只有聚合 `io_train_ready` | 留下 | 明确 ready 原因是否需要导出，或提供独立时序合同 | DUT 接口负责人 | 低 ready 不能唯一归因 |
| `OBS-ISSUE-CONF` | `issueGate_conf` | 4 位 | 无直接输出 | 留下 | 用独立事件历史建立输出抑制 oracle，或补充观察 | 教师门控规格负责人 | 间接观测需要长历史 |
| `OBS-DELAY-FULL` | 延迟队列满与静默丢弃 | 16 项占用/指针 | 无 full/ready/drop 输出 | 承接 | 明确上游背压合同或导出满状态 | 上层接口/设计负责人 | 连续 16+ 反馈可能丢失且不可直接观察 |
| `OBS-REQ-DROP` | 请求缓冲接受/丢弃原因 | 16 槽占用、重复键、上一拍页 | 只有 `io_in_req` 无 ready，外部只见后续输出 | 承接 | 独立请求缓冲合同或内部可观察点 | 上层与请求缓冲负责人 | 无法仅凭未输出区分重复、满、连续同页和过滤 |
| `OBS-TEACHER-PTR` | 分数、`ptr`、`round`、末尾未返回响应 | 5 位分数、7 位 ptr、6 位 round | 无直接端口 | 留下 | 独立扫描合同；端到端构造可区分候选 | 教师算法负责人 | 阶段边界行为无法直接结清 |
| `OBS-STUDENT-STATE` | 四池 offset/信心/覆盖/替换原因 | 4 项多字段 | 无直接端口；仅输出间接反映 | 留下 | 独立算法合同和可区分输入序列 | 学生算法负责人 | 不能读取 DUT 内部当 oracle |
| `OBS-TLB-ASSOC` | TLB 请求与响应关联 | 内部三级 one-hot kicker | 只有无 ID 的 valid 和响应 | 留下 | 取得 TLB/PMP 接口合同或增加可验证关联机制 | TLB 接口负责人 | 延迟响应可能误配或重复请求 |
| `OBS-PMP-ALIGN` | PMP/MMIO 采样时机 | 两个 1 位直采输入 | 无 valid；与延迟响应不同流水 | 留下 | 明确 PMP 响应协议并做逐请求对账 | TLB/PMP 接口负责人 | 不能独立判断拒绝属于哪次预取 |
| `OBS-FDBK-DEPTH` | `io_fdbkDegree` 与输出深度 | 输入 2 位，输出 2 位常量 0 | 两端均导出，但值之间无可证明映射 | 留下 | 取得反馈预取深度/`cdpPfDepth` 编码合同 | 预取接口负责人 | 当前 RTL 可能只支持启用/禁用；不能声称各深度区别已验证 |
| `OBS-OUTPUT-STABLE` | 背压期间仲裁 payload | 16 个候选槽位 | `io_req_valid` 与 payload 均可见 | 做定向探针，不称缺陷 | 明确总线稳定性合同并在背压中新增更高优先槽位做双向复验 | 下游接口负责人 | 新 eligible 槽位可能改变等待中的 payload |
| `OBS-RESET-SCAN` | 最近请求表 256 拍初始化 ready | 8 位扫描地址/状态 | 顶层无初始化 ready | 承接 | 明确复位后允许训练时间或导出初始化完成 | DUT 复位/接口负责人 | 过早训练可能握手但测试读被丢 |
| `OBS-MBIST-VALID` | 五组 MBIST rdata 何时有效 | 包装器 `respReg` 与 `rdataReg` | `..._rdata` 无 valid | 留下 | 取得 MBIST 包装器协议并定义 `ack/re/we/wmask` 时序 | MBIST 负责人 | 不能从返回数据单独判定一次 MBIST 读完成 |
| `OBS-MBIST-FIELDS` | 未使用地址高位、array、mask 和控制位 | 端口全宽 | 有导出输入，但无内部效果 | 留下 | 对照宏真实端口合同确认哪些位合法裁剪 | 存储/MBIST 负责人 | 当前 RTL 未消费这些位；是否合法裁剪不能由 RTL 自身证明 |

源码写者/读者定位：顶层选择与门控在 `inputs/rtl/VBestOffsetPrefetch.sv:185-227,259-431`；教师状态在 `inputs/rtl/OffsetScoreTable_1.sv:195-545,546-1386,1572-1581`；学生状态在 `inputs/rtl/StudentCoverageLearner_1.sv:129-328,511-589`；缓冲/过滤在 `inputs/rtl/PrefetchReqBuffer.sv:258-740,1042-1093,1299-1531`；SRAM MBIST 控制在 `inputs/rtl/SRAMTemplate_317.sv:78-166` 与 `inputs/rtl/SRAMTemplate_318.sv:76-146`。

## 覆盖目标与完整退出约定

验收政策来自本次启动时提供的 `COVERAGE-POLICY.json`，不得修改或放宽：

- 最终原始行覆盖率必须严格大于 60%。
- 原生覆盖率目标保持行 99%、分支 99%、toggle 90%，不得降低。
- 功能覆盖按 Toffee 默认目标执行：除验证合同给出并证明的例外外，每个正权 cover group、point、cross 为 100%。
- 覆盖缺口必须逐项区分为缺要求、缺用例、缺观察、合法不可达或外部合同缺失；不得删 bin、缩交叉、降目标或扩大豁免。

后续完整复验至少必须完成：

1. 使用 `BuildToffeeDUT` 按登记配方为当前 20 个 RTL 文件建立新原生包，保留当前构建 receipt；失败、超时或输入变化原样保留。
2. 在新结果目录完成冒烟、定向反例、正常/边界/复位/背压场景以及稳定全量，真实 DUT 必须以当前 receipt 构建执行；不得使用 mock、纯 Python 模型或旧包冒充当前 RTL。
3. 每个 active 场景必须有真实接受/完成义务和独立 expected；推断条目只能做 characterization，仍标 UNCERTAIN/OPEN；设施错误先修复，合法输入下真实设计失败保留 FAIL 并归因。
4. 完整保留 PASS/FAIL/ERROR/XFAIL/XPASS/SKIP/UNCERTAIN 及未确认项。功能覆盖、原始行/分支/toggle、构建身份、精确 nodeid、seed 与波形必须来自同一轮有效 full。
5. 执行当前策略要求的原生覆盖审阅、功能覆盖复核和证据审计；>60% 行覆盖率只是硬下限，不能替代 99/99/90、功能目标、独立 oracle 或完整场景义务。

本任务的用户目标是完整 ToffeeUT 重验并交付，不是允许把未完成项改写成 PASS 的报告任务。可以如实交付带缺口且总体 `INCOMPLETE` 的验证报告，但这不等于硬件验收通过；若缺少独立规格使功能结论无法 confirmed，必须保留 open/UNCERTAIN 和关闭条件。只有所有必验场景、独立判据、真实全量、覆盖门禁与证据审查均满足时，才可声明所选硬件验证目标达成。

## 本阶段交付与后续阶段接口

功能规格分析阶段只维护独立要求、责任边界、检查点和追溯，不把功能候选、静态阅读或未执行的检查点当作验证结果。后续阶段以本文的模块层次、功能模型、端口合同、合法前提、观察精度、`behavior_groups`、`requirements` 和 `checkpoints` 为输入，补充验证场景与结果域矩阵、独立模型、检查器、覆盖定义和真实运行；任何新增或修改要求都必须同步更新本规格与验证规格的关联，并按影响范围重新检查。缺少独立资料时继续保留 `inferred`/`open`，不得用后续 PASS 或覆盖率反推硬件合同。

### 检查点采样与完成约定

所有同步握手与 payload 以 `clock` 上升沿前的稳定值为准，并按该沿的 valid/ready 条件解释；复位项同时核对 `reset=1` 期间的异步控制效果和释放后的新会话。`io_train_valid && io_train_ready` 才构成训练接受，`io_req_valid && io_req_ready` 才构成预取输出消费；`io_tlb_req_req_valid` 没有 ready，因此只能把该拍 `io_tlb_req_req_bits_vaddr` 记录为发出请求。valid 为 0 或非握手拍的 payload 不得解释为事务值。五组 `..._rdata` 没有独立 valid，只有在已知读写命令、相位和独立存储模型允许的窗口内才可比较；窗口外数值保持 `open`。完成义务必须同时包含命令接受、预期交付/过滤结果、未偿还事务清零和有界静默；任一独立判据或观察窗口缺失时只登记为 `open`/`UNCERTAIN`，不计入已检查 PASS。

### 逐项 RTL 依据定位

下表只用于人类追溯，不作为 Checker 解析的结构化路径。结构化 `source` 每项只填写一个实际存在的主工作区相对路径；跨文件或具体行范围保留在来源表和功能模型中。`检查点` 列与下方 YAML 的 `checkpoints[].requirement` 双向对账，保证每条 FC 至少有一个可执行 CK。

| 要求 | 检查点 | 非结构化 RTL 定位 |
| --- | --- | --- |
| `FC-TRAIN-HANDSHAKE` | `CK-TRAIN-HANDSHAKE` | `inputs/rtl/VBestOffsetPrefetch.sv:185-195,259-269,301-319,349-354,431` |
| `FC-TRAIN-CONCURRENT` | `CK-TRAIN-CONCURRENT` | `inputs/rtl/VBestOffsetPrefetch.sv:186-228,259-354` |
| `FC-ISSUE-CALC` | `CK-ISSUE-ADDRESS` | `inputs/rtl/VBestOffsetPrefetch.sv:188-228` |
| `FC-ISSUE-GATING` | `CK-ISSUE-GATES` | `inputs/rtl/VBestOffsetPrefetch.sv:194-217,320-348` |
| `FC-FDBK-DEPTH` | `CK-FDBK-DEPTH` | `inputs/rtl/VBestOffsetPrefetch.sv:323-348`；`inputs/rtl/PrefetchReqBuffer.sv:1371-1528` |
| `FC-DELAY-FEEDBACK` | `CK-DELAY-LATENCY`、`CK-DELAY-BACKPRESSURE` | `inputs/rtl/DelayQueue_1.sv:107-180,181-352,476-478` |
| `FC-RECENT-MATCH` | `CK-RECENT-MATCH` | `inputs/rtl/RecentRequestTable_1.sv:78-108,137-171` |
| `FC-TEACHER-PHASE` | `CK-TEACHER-PHASE` | `inputs/rtl/OffsetScoreTable_1.sv:66-194,540-545,546-1386,1572-1581` |
| `FC-STUDENT-FILTER` | `CK-STUDENT-FILTER` | `inputs/rtl/StudentFilterTable_1.sv:143-316,381-510`；`inputs/rtl/StudentCoverageLearner_1.sv:420-441` |
| `FC-STUDENT-POOL` | `CK-STUDENT-POOL` | `inputs/rtl/StudentCoverageLearner_1.sv:129-328,511-589`；`inputs/rtl/SelectByFn_3.sv:84-170`；`inputs/rtl/SelectByFn_4.sv:84-170`；`inputs/rtl/SelectByFn_5.sv:84-171` |
| `FC-REQ-ACCEPT` | `CK-REQ-DEDUP` | `inputs/rtl/PrefetchReqBuffer.sv:258-290,614-681,1042-1083` |
| `FC-REQ-TLB-FILTER` | `CK-REQ-TLB-PATH`、`CK-REQ-MISS-REPLAY` | `inputs/rtl/PrefetchReqBuffer.sv:291-533,614-740,1042-1093` |
| `FC-REQ-OUTPUT` | `CK-REQ-OUTPUT` | `inputs/rtl/PrefetchReqBuffer.sv:534-702,1371-1530`；`inputs/rtl/TwoLevelRRArbiter_14.sv:46-451` |
| `FC-OUTPUT-STABILITY` | `CK-OUTPUT-BACKPRESSURE` | `inputs/rtl/PrefetchReqBuffer.sv:534-702,1371-1530`；`inputs/rtl/TwoLevelRRArbiter_14.sv:46-451` |
| `FC-TLB-PROTOCOL` | `CK-TLB-ALIGNMENT` | `inputs/rtl/PrefetchReqBuffer.sv:530-533,666-700,1084-1092,1299-1370` |
| `FC-RESET-CONTROL` | `CK-RESET-ACTIVE`、`CK-RESET-RECOVERY` | `inputs/rtl/VBestOffsetPrefetch.sv:195-211`；`inputs/rtl/DelayQueue_1.sv:181-233`；`inputs/rtl/PrefetchReqBuffer.sv:534-557`；`inputs/rtl/RecentRequestTable_1.sv:91-100` |
| `FC-RESET-SCAN` | `CK-RESET-SRAM-SCAN` | `inputs/rtl/SRAMTemplate_317.sv:89-110,143-164`；`inputs/rtl/RecentRequestTable_1.sv:137-168`；`inputs/rtl/VBestOffsetPrefetch.sv:194-195,301-319` |
| `FC-SRAM-WRAPPER` | `CK-SRAM-HOLD` | `inputs/rtl/SRAMTemplate_317.sv:78-166`；`inputs/rtl/SRAMTemplate_318.sv:76-146`；`inputs/rtl/sram_array_1p64x64m1s1h0l1b_l2_pftch.sv:2-215` |
| `FC-MBIST-CONTRACT` | `CK-MBIST-ACCESS` | `inputs/rtl/SRAMTemplate_317.sv:80-97,143-165`；`inputs/rtl/SRAMTemplate_318.sv:78-99,127-145` |

```yaml
kind: design
dut: v_best_offset_prefetch
behavior_groups:
- id: FG-TRAIN
  behavior: 训练握手被接受时并行驱动教师测试、延迟反馈、学生查询和候选快照；拒绝拍不得产生对应副作用
  source: inputs/rtl/VBestOffsetPrefetch.sv
  responsibility: VBestOffsetPrefetch 聚合层；上游一致训练 payload 与配置切换许可尚无独立合同
  requirements:
  - FC-TRAIN-HANDSHAKE
  - FC-TRAIN-CONCURRENT
- id: FG-ISSUE
  behavior: 按学生或教师 offset 形成候选地址，并按 enable、disable、退避和反馈度门控请求
  source: inputs/rtl/VBestOffsetPrefetch.sv
  responsibility: 本层负责选择和门控；反馈深度、退避和系统配置语义尚未确认
  requirements:
  - FC-ISSUE-CALC
  - FC-ISSUE-GATING
  - FC-FDBK-DEPTH
- id: FG-TEACHER
  behavior: 延迟反馈经最近请求表形成命中，教师扫描固定候选并提交阶段最佳 offset
  source: inputs/rtl/OffsetScoreTable_1.sv
  responsibility: 本层负责反馈与教师阶段；延迟单位、匹配方向和末尾响应义务需独立确认
  requirements:
  - FC-DELAY-FEEDBACK
  - FC-RECENT-MATCH
  - FC-TEACHER-PHASE
- id: FG-STUDENT
  behavior: 学生用四张位图记录覆盖，维护四项 offset 池并选择或替换候选
  source: inputs/rtl/StudentCoverageLearner_1.sv
  responsibility: 本层负责过滤和池状态；算法意图不可由内部状态自证
  requirements:
  - FC-STUDENT-FILTER
  - FC-STUDENT-POOL
- id: FG-REQUEST
  behavior: 缓冲候选请求，按同页或 TLB/PMP 路径过滤，并在下游背压下交付
  source: inputs/rtl/PrefetchReqBuffer.sv
  responsibility: 本层负责缓冲和交付；TLB/PMP 时序、请求关联及 stalled payload 稳定性合同缺失
  requirements:
  - FC-REQ-ACCEPT
  - FC-REQ-TLB-FILTER
  - FC-REQ-OUTPUT
  - FC-OUTPUT-STABILITY
  - FC-TLB-PROTOCOL
- id: FG-RESET
  behavior: 异步复位撤销可见控制状态，释放后扫描初始化最近请求表
  source: inputs/rtl/VBestOffsetPrefetch.sv
  responsibility: 本层负责复位和恢复；合法早训练窗口及顶层 ready 义务需系统确认
  requirements:
  - FC-RESET-CONTROL
  - FC-RESET-SCAN
- id: FG-MEM
  behavior: 五组 SRAM 包装器提供内部访问、外部 MBIST 选择、hold、mask 与原始返回
  source: inputs/rtl/SRAMTemplate_317.sv
  responsibility: 本层负责包装器路由；真实宏/MBIST 时序、裁剪和并发所有权由外部合同确认
  requirements:
  - FC-SRAM-WRAPPER
  - FC-MBIST-CONTRACT
requirements:
- id: FC-TRAIN-HANDSHAKE
  statement: 仅当 reset=0 且 io_train_valid 与 io_train_ready 同拍为 1 时接受一次训练；拒绝拍不得提交该次训练后果
  precondition: clock 运行且 reset=0；字段一致性和配置切换许可尚缺独立合同；ready 当前为教师评分 ready 与学生训练 ready 的与，不反映 io_enable、io_fdbkDegree、延迟队满或最近表复位清扫
  observation: 在上升沿核对 io_train_ready、io_train_valid 及后续顶层输出和学习后果，不读取内部状态作 expected
  timing: 接受只在 valid&&ready 的上升沿计数；ready 不保证候选最终能发出，也不保证最近表初始化完成
  source: inputs/rtl/VBestOffsetPrefetch.sv
  basis: inferred
  next_action: 取得训练接口和复位恢复合同，确认 ready 应覆盖的内部条件
- id: FC-TRAIN-CONCURRENT
  statement: 一次训练握手并行形成候选快照、延迟入队、教师测试读和学生过滤查询；io_enable=0 只能抑制候选发出，不得撤销学习副作用
  precondition: reset=0 且发生一次训练握手；延迟队列满的单项策略由 FC-DELAY-FEEDBACK 单列
  observation: 从后续 io_tlb_req_req_valid、io_req_valid、最近表命中与教师/学生后果间接核对根事务
  timing: 快照与根事务在接受沿提交，候选在下一拍门控，其他后果按各自流水延迟生效
  source: inputs/rtl/VBestOffsetPrefetch.sv
  basis: inferred
  next_action: 取得训练事务与学习流水合同，确认 enable 是否只控制候选发出
- id: FC-ISSUE-CALC
  statement: 学生 selectedEnable=1 时取 selectedOffset，否则取教师 prefetchOffset；虚拟和物理地址分别在 50/48 位域加 sign_extend(offset)*64并形成同页判定
  precondition: reset=0 且发生合法训练握手；offset 按 10 位二补码解释，生产可达的地址边界与回绕尚待确认
  observation: 核对后续 io_tlb_req_req_bits_vaddr、io_req_bits_tag、io_req_bits_set 和 io_req_bits_vaddr
  timing: 候选地址和同页位在接受沿锁存，后续候选不得改用较晚训练输入
  source: inputs/rtl/VBestOffsetPrefetch.sv
  basis: inferred
  next_action: 取得地址粒度、符号方向、4 KiB 页边界和回绕语义的独立合同
- id: FC-ISSUE-GATING
  statement: 候选进入缓冲需训练握手、接受沿与下一拍缓冲入口的 io_enable 均为 1、学生选择或教师未禁用、issue gate 许可（issueGate_conf[3:1] != 3'h7）以及下一拍 io_fdbkDegree 非零；教师阶段结束脉冲更新退避计数
  precondition: 发生合法训练且配置按端口宽度驱动；连续失败退避、动态配置切换和反馈度编码系统合法性未知
  observation: 通过 io_tlb_req_req_valid、io_req_valid 与候选 payload 的出现和抑制观察门控，同时核对被抑制训练的后续学习副作用
  timing: 学生/教师使能与 issueGate_conf 在训练接受沿决定 s1_req_valid；io_enable 在接受沿和下一拍缓冲入口各采样一次，io_fdbkDegree 仅在下一拍缓冲入口采样；阶段脉冲更新影响后续握手
  source: inputs/rtl/VBestOffsetPrefetch.sv
  basis: inferred
  next_action: 取得预取门控、退避和反馈度输入合同并建立可区分端到端历史
- id: FC-FDBK-DEPTH
  statement: 当前实现只按 io_fdbkDegree 是否非零门控，1/2/3 之间未见分支差异且输出 cdpPfDepth 为常量 2'b00；不得据此声称深度传播正确
  precondition: 保持同一请求序列并分别驱动 io_fdbkDegree=0、1、2、3；系统合法切换顺序未知
  observation: 成对核对请求是否进入缓冲、是否交付及每个 io_req_bits_cdpPfDepth
  timing: 反馈度在下一拍缓冲入口采样，cdpPfDepth 在最终交付时观察
  source: inputs/rtl/PrefetchReqBuffer.sv
  basis: open
  next_action: 向预取配置负责人取得反馈深度与 cdpPfDepth 编码合同；合同缺失前保持 OPEN
- id: FC-DELAY-FEEDBACK
  statement: 训练握手向 16 项延迟 FIFO 提交未偏移 vaddr；配置值非零时作为倒计数，0 映射为 300；头项到期后在 out_ready 前保持，满队列当前实现静默丢弃
  precondition: reset 释放且发生训练；延迟单位和满队列策略尚无独立合同
  observation: 由延迟导致的最近表命中和学生过滤后果的首拍与顺序间接核对，不读取内部 FIFO
  timing: 接受沿入队，随后每个非复位拍倒计数；到期头项保持直到消费者 ready
  source: inputs/rtl/DelayQueue_1.sv
  basis: inferred
  next_action: 取得延迟单位、首消费相位和队满静默丢弃的独立合同
- id: FC-RECENT-MATCH
  statement: 最近表用 addr[13:6]^addr[21:14] 形成 256 项集合索引并保存 12 位标签 addr[25:14]；教师测试先以 26 位回绕地址减 sign_extend(testOffset)*64，再按同式匹配并经两拍有效流水返回原 ptr 与 hit
  precondition: 最近表复位清扫完成且读写满足 ready 关系；减 offset 方向和地址空间合法性未确认
  observation: 通过教师分数、最终提交 offset 和后续候选间接观察，内部表项不得作为 expected
  timing: 测试读存在时不推进写；命中经流水返回原 ptr 和 hit，写仅在没有测试读的空拍接受
  source: inputs/rtl/RecentRequestTable_1.sv
  basis: inferred
  next_action: 取得匹配集合与标签编码、减 offset 方向及响应延迟的独立合同
- id: FC-TEACHER-PHASE
  statement: 教师扫描 72 个固定候选；命中令 5 位分数饱和加一且仅严格大于 bestScore 时替换最佳；命中后新分数为 31 或 round 大于 49 时提交阶段，phaseIssueEnable 仅在所选分数至少为 2 时有效；非教师阶段拍把最佳结果更新到 prefetchOffset/prefetchDisable，复位初值为 offset=2、disable=0
  precondition: reset=0 且最近表可响应合法训练历史；候选集合、终止轮数、复位默认值和迟到响应义务缺独立规格
  observation: 由真实训练握手、候选请求和最终 offset 间接观察，不读取内部 ptr 或分数
  timing: 每次接受训练推进一个候选，响应可延迟返回；阶段脉冲后由学生和顶层门控采样，下一次非教师 state 拍刷新 prefetchOffset/prefetchDisable
  source: inputs/rtl/OffsetScoreTable_1.sv
  basis: inferred
  next_action: 取得候选表、同分选择、饱和、终止轮数和末尾响应合同
- id: FC-STUDENT-FILTER
  statement: 学生按地址位异或折叠查询四张 64x64 位图，并在延迟反馈时用 baseAddr 加 sign_extend(offset)*64 更新；阶段结束和提交拍清逻辑有效标记
  precondition: 学生不在提交拍且 clear=0 时允许查询或更新，仅有效池项参与更新；折叠语义未确认
  observation: 仅通过后续池选择、offset 和候选地址间接观察，不把内部位图作为 oracle
  timing: 训练查询按流水返回；延迟更新经命令流水写入，首次使用集合先清行再置位
  source: inputs/rtl/StudentCoverageLearner_1.sv
  basis: inferred
  next_action: 取得过滤地址折叠、更新相位和清除语义的独立合同
- id: FC-STUDENT-POOL
  statement: 学生维护四项 offset 池，选择按当前覆盖高、信心高、绝对 offset 小、有符号 offset 小排序，victim 按信心低、上一阶段覆盖低、绝对 offset 大、有符号 offset 小排序；教师提交时在无重复时注入，空槽优先否则替换 victim，并更新选择输出
  precondition: 已有合法学生历史且教师阶段结束与随后提交拍完整到达；排序和信心意图未知
  observation: 通过后续候选地址反推调用学生 offset 和使能，不读取池内容作为 expected
  timing: 阶段结束锁存候选，下一拍冻结查询与更新并提交池和选择，再下一正常拍才传输
  source: inputs/rtl/StudentCoverageLearner_1.sv
  basis: inferred
  next_action: 取得池排名、信心编码、去重和 victim 替换合同，并用可区分 offset 历史验证
- id: FC-REQ-ACCEPT
  statement: 16 槽请求缓冲无输入 ready，按最低空槽分配；当前输入页号与上一有效输入相同、活跃槽位存在相同 (vaddr[49:6],needT,source) 三元组或没有可分配空槽时，当前实现静默丢弃
  precondition: 候选来自通过顶层门控的合法训练；上游丢弃与容量策略未确认
  observation: 由后续 TLB 请求和 io_req 输出项数及身份核对，不直接观察丢弃原因
  timing: 输入有效拍判定连续页和完整键重复，下一拍分配并写入最低编号可用空槽，槽位有效与 payload 再下一拍生效
  source: inputs/rtl/PrefetchReqBuffer.sv
  basis: inferred
  next_action: 取得缓冲容量、去重键、连续页丢弃和 silent drop 合同
- id: FC-REQ-TLB-FILTER
  statement: 同页候选直接保存同页物理地址；跨页候选发 TLB 请求，并在非 miss 响应上按 GPF/PF/AF、PMP load、MMIO、PBMT=1/2 过滤，首次 miss 重放一次，第二次 miss 丢弃，成功响应写入 42 位物理页号
  precondition: 槽位跨页且 TLB/PMP 响应按当前 RTL 流水对齐；外部响应协议尚未确认
  observation: 核对 io_tlb_req_req_valid 与 vaddr、响应输入，以及最终 io_req 是否交付及物理 tag/set
  timing: 每槽请求经 s1/s2/s3 流水禁重；首次 miss 倒计数到 0 后重试一次，第二次 miss 丢弃
  source: inputs/rtl/PrefetchReqBuffer.sv
  basis: inferred
  next_action: 取得 TLB/PMP 过滤优先级、PBMT 编码、重试次数和响应时序合同
- id: FC-REQ-OUTPUT
  statement: 物理地址有效槽位经两级轮询仲裁交付；握手拍只消费一个槽位并输出 tag=paddr[47:16]、set=paddr[15:6]、vaddr=candidate[49:6]、原 needT/source 和常量 cdpPfDepth=2'b00
  precondition: 至少一个槽位有效且物理地址有效；输出字段来自已接受训练历史
  observation: 在每个 valid&&ready 上升沿前采样全部 io_req_bits 并逐身份比较
  timing: 仅在 valid&&ready 同沿消费并更新轮询状态，排空后不得出现额外输出
  source: inputs/rtl/PrefetchReqBuffer.sv
  basis: inferred
  next_action: 取得下游 ready/valid、公平性和完整输出字段合同
- id: FC-OUTPUT-STABILITY
  statement: io_req_ready=0 且 eligible 集合不变时当前实现保持选择；背压期间新增 eligible 后 payload 是否必须保持尚未确认
  precondition: io_req_valid=1 且 io_req_ready=0，随后注入新槽位或改变 eligibility
  observation: 逐拍采样等待期间的 io_req_valid 和全部 payload，以及恢复 ready 后的首次握手
  timing: 轮询状态只在握手更新，但组合选择会随当下 eligible 集合变化
  source: inputs/rtl/PrefetchReqBuffer.sv
  basis: open
  next_action: 向总线负责人确认 stalled payload 稳定性；合同缺失前保留 OPEN
- id: FC-TLB-PROTOCOL
  statement: TLB 请求无 ready 或事务 ID，响应按内部 fire one-hot 流水配对且 PMP 输入无独立 valid；合法延迟、顺序和 outstanding 尚未确定
  precondition: 存在跨页请求并改变响应到达时刻；外部响应协议未知
  observation: 核对请求序列、响应输入时刻、重发次数、过滤结果和最终输出
  timing: 暴露响应需与内部发出流水对应，PMP 在判定拍直接采样
  source: inputs/rtl/PrefetchReqBuffer.sv
  basis: open
  next_action: 向 TLB/PMP 接口负责人取得延迟、顺序、请求关联和 PMP 对齐合同
- id: FC-RESET-CONTROL
  statement: 高有效异步复位清除顶层和子模块可见控制有效位、阶段、延迟、缓冲、仲裁和响应流水；valid=0 时 payload 不作语义解释
  precondition: 正常状态或各类事务在途时拉高并释放 reset
  observation: 核对复位中及释放后的 io_train_ready、io_req_valid、io_tlb_req_req_valid 和重新发起事务
  timing: reset 上升沿清除异步控制状态；释放后首个有效沿重新演化
  source: inputs/rtl/VBestOffsetPrefetch.sv
  basis: inferred
  next_action: 取得在途事务取消、输出撤销和 reset release 时序的独立合同
- id: FC-RESET-SCAN
  statement: 最近请求表 SRAM 在复位释放后推进 256 个地址清扫；顶层 ready 不反映该窗口，ram_hold 可跳过清扫写但不延长扫描
  precondition: 在复位后早期或等待超过 256 拍时输入训练，并比较 ram_hold=0/1；早训练合法性未知
  observation: 通过顶层握手、候选请求和教师学习后果观察，不直接读取 SRAM ready 或扫描地址
  timing: 释放后每个上升沿推进一个清扫地址，写完成前包装器未 ready；hold 跳过不重试
  source: inputs/rtl/RecentRequestTable_1.sv
  basis: open
  next_action: 向 DUT/系统负责人确认训练恢复窗口、清扫 hold 语义或导出初始化完成
- id: FC-SRAM-WRAPPER
  statement: 五个 SRAM 包装器正常服务内部单端口访问，ack=1 时选择外部 MBIST 访问；ram_hold 阻断写但不阻断读，低功耗/旁路/array 等部分输入当前未参与行为
  precondition: reset 完成并分别覆盖内部访问、外部访问、hold 和冲突
  observation: 只观察顶层五组 rdata 以及后续学生、教师、预取后果，不把内部 array 当实测
  timing: 内部读写地址在上升沿进入阵列，内部读数据经寄存地址返回；外部 MBIST rdata 经 respReg/rdataReg 流水，二者均无独立 valid
  source: inputs/rtl/SRAMTemplate_317.sv
  basis: inferred
  next_action: 取得 SRAM 包装器读写延迟、hold 范围、未用控制位及 rdata 完成合同
- id: FC-MBIST-CONTRACT
  statement: 外部 MBIST 端口可用 ack 覆盖内部访问，但 256x13 组忽略 addr[8]/wmask/selectedOH/array，64x64 组忽略 addr[6]/array 且仅 selectedOH=1 时采用外部 wmask；rdata 无 valid，业务与 MBIST 并发所有权未定义
  precondition: 五组端口按合法位宽驱动，覆盖 ack、hold、addr/addr_rd、array、mask 和业务冲突
  observation: 核对各组 rdata 稳定值/时刻及切换后的内部业务后果，不读取内部宏状态
  timing: ack=1 时外部 re/we 替代内部读写，ram_hold 阻断外部写；外部 rdata 经 respReg/rdataReg 流水但完成时刻未定义
  source: inputs/rtl/SRAMTemplate_317.sv
  basis: open
  next_action: 取得 MBIST/宏时序、合法地址裁剪、mask、ack 完成和并发所有权合同
checkpoints:
- id: CK-TRAIN-HANDSHAKE
  requirement: FC-TRAIN-HANDSHAKE
  stimulus: 后续在不同教师/学生 ready、io_enable、io_fdbkDegree、延迟满与最近表清扫相位驱动训练 valid，并加入 valid=1 且 ready=0 的保持负控制
  observation: 在上升沿前采样 io_train_valid、io_train_ready，并从顶层输出与学习后果核对真实接受
  timing: 只有 reset=0 且 valid&&ready 的上升沿构成一次接受
  comparison: 以独立接受历史为账本，对照接受与拒绝保持，核对无额外候选或学习副作用
  completion: 覆盖扫描、提交和写冲突相位，接受与拒绝历史均排空并逐项对账
- id: CK-TRAIN-CONCURRENT
  requirement: FC-TRAIN-CONCURRENT
  stimulus: 后续分别以 io_enable=0 和 1 接受训练，构造可区分候选、教师命中与学生覆盖后果
  observation: 从真实 io_train_valid&&io_train_ready 接受沿出发，核对后续 io_tlb_req_req_valid/vaddr、io_req_valid 及其六字段，以及教师/学生可观察后果，不读取内部队列作 expected
  timing: 训练接受沿提交快照和根事务，候选下一拍门控，其他后果按流水延迟出现
  comparison: 独立同历史模型预测 enable 只抑制发出、不删除学习；比较真实输出与后续命中
  completion: 两种 enable 均完成并排空，每项根事务有独立可观察证据且无重复查询或入队
- id: CK-ISSUE-ADDRESS
  requirement: FC-ISSUE-CALC
  stimulus: 后续从教师和学生历史产生正、负和边界 offset，并覆盖同页与跨页候选
  observation: 逐拍采集 io_tlb_req_req_bits_vaddr、io_req_bits_tag、set 和 vaddr
  timing: 地址在接受沿按当时 offset 锁存，后续输出不得改用较晚输入
  comparison: 用扩展位宽独立二补码算术计算虚拟/物理地址和同页路径，并设置错误符号方向对照
  completion: 所有可达 offset 类别及页路径均绑定真实输出并完成排空；不可达零 offset 保留 OPEN
- id: CK-ISSUE-GATES
  requirement: FC-ISSUE-GATING
  stimulus: 后续在 enable、disable、教师阶段结束和反馈度变化处接受可区分训练
  observation: 采集候选是否出现在 TLB 或输出路径以及真实 payload 和后续学习后果
  timing: 学生/教师使能与 issueGate_conf 在训练接受沿采样，io_enable 在接受沿和下一拍缓冲入口各采样一次，io_fdbkDegree 在下一拍缓冲入口采样
  comparison: 独立逐拍门控模型预测请求出现或抑制，同时确认被抑制训练仍可产生学习副作用
  completion: 门控原因、结果和后续请求全部排空；缺少系统合法性的退避组合保持 OPEN
- id: CK-FDBK-DEPTH
  requirement: FC-FDBK-DEPTH
  stimulus: 后续保持同一训练序列并分别驱动 io_fdbkDegree=0、1、2、3
  observation: 对同一训练历史，从 io_tlb_req_req_valid/io_tlb_req_req_bits_vaddr 与真实 io_req_valid&&io_req_ready 拍核对请求是否出现及 io_req_bits_cdpPfDepth；不直接观察内部缓冲入口
  timing: 反馈度在缓冲入口采样，cdpPfDepth 随最终请求交付
  comparison: 成对比较只确认当前实现的零/非零门控和常量输出，不推断深度传播语义
  completion: 四个编码均有真实同历史结果；取得独立深度合同前整体保持 UNCERTAIN/OPEN
- id: CK-DELAY-LATENCY
  requirement: FC-DELAY-FEEDBACK
  stimulus: 后续以 io_pfCtrlOfDelayLatency=0（映射 300）、1、上界和满队配置接受训练，构造可被最近表或学生过滤观察的不同后果
  observation: 通过可观察命中或覆盖后果定位延迟项首次消费，不读取内部 FIFO 计数
  timing: 接受沿入队并倒计数，到期后由消费者 ready 决定保持或推进
  comparison: 独立延迟 FIFO 模型预测首个外部后果的顺序和上界，并保留外部观察不够精确的盲区
  completion: 正常延迟和边界延迟均运行到后果排空；延迟单位或首消费契约缺失时不标 confirmed PASS
- id: CK-DELAY-BACKPRESSURE
  requirement: FC-DELAY-FEEDBACK
  stimulus: 后续填满延迟队列并在头部到期时阻塞读优先消费者，再加入队和弹出尝试
  observation: 观察实际可观察到的最多一次性后果、顺序与恢复后的输出
  timing: 头项在 ready 前保持，队列满时仍可能接受训练但当前实现静默丢弃新延迟项
  comparison: 独立 16 项容量模型核对保持、弹出和溢出策略；若静默丢弃不属外部合同则保持 OPEN
  completion: 满、阻塞和同拍弹出边界均有真实运行；队满策略确认前不得把丢项改写为 PASS
- id: CK-RECENT-MATCH
  requirement: FC-RECENT-MATCH
  stimulus: 后续构造哈希碰撞、不同标签、读优先冲突及完整复位清扫后的匹配历史
  observation: 通过教师命中和最终候选间接核对，不读取内部 SRAM 或数组
  timing: 写仅在没有测试读的空拍推进，命中经响应流水返回原 ptr
  comparison: 用独立最近表集合/标签和流水模型计算命中，不共享 RTL 内部状态
  completion: 碰撞、未命中和读写冲突均完成并排空；减 offset 语义缺合同前保持 inferred/OPEN
- id: CK-TEACHER-PHASE
  requirement: FC-TEACHER-PHASE
  stimulus: 后续覆盖复位默认与首个非教师空闲拍、无命中、严格更优、同分、分数 31 饱和、round 边界、issueEnable 的分数 1/2 阈值和迟到响应历史
  observation: 核对真实训练握手、候选请求和最终由 io_req_bits_tag/set/vaddr 暴露的 offset 后果，不读取内部分数或 ptr
  timing: 响应可晚于测试发出，阶段结束脉冲后仅允许合同规定的后果
  comparison: 独立教师扫描模型预测默认值、最佳、饱和、阶段终止和 issueEnable 阈值，并用 >= 替换等同源错误对照
  completion: 所有条件类均真实执行；候选表、50 轮和迟到响应缺独立依据时保持 OPEN
- id: CK-STUDENT-FILTER
  requirement: FC-STUDENT-FILTER
  stimulus: 后续覆盖地址高位折叠组合、首次建行、重复置位、位 0/63、多池更新、clear 和提交拍冲突
  observation: 只通过后续池选择、offset 和候选地址观察覆盖影响
  timing: 查询与更新按各自流水推进，clear 拍不得接受查询或写入
  comparison: 独立过滤编码和位图模型预测覆盖变化，不读取 DUT 内部位图
  completion: 所有过滤边界完成并排空；没有唯一端到端可分历史的结果保持 OPEN
- id: CK-STUDENT-POOL
  requirement: FC-STUDENT-POOL
  stimulus: 后续覆盖空槽写入、重复 offset、满池 victim、best/worst 同槽、信心/覆盖排序、绝对 offset 与有符号 offset tie-break 和跨阶段选择
  observation: 通过后续候选地址和使能反推学生选择，不直接读取池
  timing: 阶段结束锁存，下一拍提交池和选择，再下一正常拍传输
  comparison: 独立池排序模型预测选择并设置比较方向错误对照
  completion: 所有可达排序与替换组合完成；不可达完全并列保留诊断，算法合同缺失时保持 OPEN
- id: CK-REQ-DEDUP
  requirement: FC-REQ-ACCEPT
  stimulus: 后续提交连续同页、完整键重复、不同 needT/source 以及满载候选
  observation: 统计后续 TLB 请求和 io_req 输出身份与次数
  timing: 输入拍判连续重复，后续一拍分配并写入不含已消费槽位的空槽
  comparison: 独立请求身份账本预测静默接受/丢弃和 every-once 输出
  completion: 去重键各维度、容量边界与排空均完成；不能只按总数而忽略身份
- id: CK-REQ-TLB-PATH
  requirement: FC-REQ-TLB-FILTER
  stimulus: 后续分别提交同页、跨页、正常翻译、GPF/PF/AF、PMP load/MMIO 和 PBMT=1/2 过滤候选，并以 PBMT=0/3 作保留对照
  observation: 在请求发出拍采集 io_tlb_req_req_valid 与 io_tlb_req_req_bits_vaddr，记录 io_tlb_req_resp_bits_* 和 io_tlb_req_pmp_resp_* 输入，并在真实 io_req_valid&&io_req_ready 沿比较最终六字段是否出现
  timing: 每槽请求经固定流水禁重，响应在对应阶段过滤或写入物理地址
  comparison: 独立路由与过滤模型预测每条候选是否发 TLB、是否交付及物理地址
  completion: 所有过滤原因与同页/跨页路径均完成并排空；无故障端口不虚构 fault 响应
- id: CK-REQ-MISS-REPLAY
  requirement: FC-REQ-TLB-FILTER
  stimulus: 后续对同一跨页槽位依次返回首次 miss、再次 miss 以及首次 miss 后正常响应
  observation: 统计真实 TLB 请求次数、重放间隔和最终输出
  timing: 首次 miss 后经固定延迟重试一次，第二次 miss 丢弃
  comparison: 独立重放状态机核对请求数和最终交付，不读取内部计数
  completion: 三条分支均运行至无未偿还请求；外部位序合同缺失时保持 OPEN
- id: CK-REQ-OUTPUT
  requirement: FC-REQ-OUTPUT
  stimulus: 后续在多个有效槽位、不同 ready 节奏和完整字段组合下消费全部请求
  observation: 在每个真实 io_req_valid&&io_req_ready 上升沿前采样 io_req_bits_tag、set、vaddr、needT、source、cdpPfDepth 六个完整字段，按请求身份与次数比较
  timing: 每握手只消费一个槽位，排空后必须静默
  comparison: 以独立已接受输入集合核对完整 payload 和 exactly-once，并设置重复/漏项对照
  completion: 已接受与已比较请求逐身份对账，所有槽位排空且有界静默
- id: CK-OUTPUT-BACKPRESSURE
  requirement: FC-OUTPUT-STABILITY
  stimulus: 后续在 ready=0 时保持 eligible 集合不变，再注入新 eligible 槽位后恢复 ready
  observation: 逐拍保存 io_req_valid 和全部 payload，并比较恢复后首个握手
  timing: 轮询状态只在握手更新，组合仲裁可能随 eligible 集合改变
  comparison: 区分集合不变稳定与新增 eligible 两类观察；只有确认下游稳定性合同后才能判漂移为 FAIL
  completion: 两类背压均到达真实握手或排空；稳定性合同缺失时保持 OPEN/UNCERTAIN
- id: CK-TLB-ALIGNMENT
  requirement: FC-TLB-PROTOCOL
  stimulus: 后续发出一个或多个跨页请求，并在期望流水级和更晚时刻提供响应及 PMP 值
  observation: 关联请求序列、响应时刻、重复请求数与最终输出，不读取内部 one-hot
  timing: 只有合同定义的响应窗口可认作该请求合法回包，PMP 是否同拍有效待确认
  comparison: 独立 TLB/PMP 协议模型判定响应归属与过滤结果；窗口外探针只作鲁棒性描述
  completion: 取得延迟、顺序、outstanding 和 PMP 对齐合同前全部结果保持 OPEN
- id: CK-RESET-ACTIVE
  requirement: FC-RESET-CONTROL
  stimulus: 后续在教师扫描、学生提交、延迟、TLB 在途和输出背压时施加复位并在释放后注入新会话
  observation: 在 reset=1 期间及释放后逐拍采集 io_train_ready、io_req_valid、io_tlb_req_req_valid；仅在有效握手拍比较新会话 io_req_bits_*，并检查旧事务无伪完成
  timing: reset 上升沿撤销异步控制状态，释放后按新历史重新演化
  comparison: 独立复位模型核对旧事务取消和相同新历史结果
  completion: 各在途状态均完成撤销与新会话，不得有旧事务伪完成
- id: CK-RESET-RECOVERY
  requirement: FC-RESET-CONTROL
  stimulus: 后续在多个 reset release 相位后先以 ram_hold=0 等待完整初始化窗口，再运行相同新历史
  observation: 比较真实握手、TLB/请求输出和 payload，并检查旧会话残留
  timing: 新会话仅在约定恢复窗口结束后启动
  comparison: 独立软件模型对不同释放相位生成相同预期，不拿第二次 DUT 作 oracle
  completion: 每个释放相位均完成清扫、同历史和输出排空，无残留才可关闭
- id: CK-RESET-SRAM-SCAN
  requirement: FC-RESET-SCAN
  stimulus: 后续在复位释放后的早、边界和晚相位启动训练，并覆盖 ram_hold=0/1
  observation: 核对训练握手、候选请求和教师学习后果，不读取 SRAM ready 或扫描地址
  timing: 释放后每拍推进一个清扫地址，被 hold 阻止的写不重试
  comparison: 独立 256 地址清扫与 hold 模型预测早训练后果和可能的旧数据风险
  completion: 各启动相位与 hold 均运行到排空；合法恢复窗口缺失前保持 OPEN，不判硬件缺陷
- id: CK-SRAM-HOLD
  requirement: FC-SRAM-WRAPPER
  stimulus: 后续对五组 SRAM 通过业务和外部访问写入可区分值，在 hold=0/1 下执行读写与业务冲突，并翻转 bypass/bp_clken/aux_clk/aux_ckbp/mcp_hold/cgen 和 array 输入
  observation: 在已知命令相位后采集顶层 bore/bore_1..bore_4 rdata，并核对后续学生、教师和预取握手/payload 后果；不读取内部 array 或把无 valid 的 rdata 单独当完成
  timing: 写地址在上升沿进入阵列，hold 阻断写不阻断读，rdata 无独立 valid
  comparison: 独立每实例存储模型区分写被阻止、读已接受和返回尚未出现
  completion: 五组业务写、外部写、读与 hold 组合均执行；无合法等待上界时保留 INCOMPLETE
- id: CK-MBIST-ACCESS
  requirement: FC-MBIST-CONTRACT
  stimulus: 后续对五组覆盖 ack=0/1、addr 与 addr_rd 不同、256 组 addr[8]/wmask/selectedOH、64 组 addr[6]/selectedOH 与 wmask、array、re/we、hold 及恢复业务
  observation: 逐组采集 ack、addr/addr_rd、wdata、wmask、selectedOH、re、we、hold 与顶层 rdata 的稳定值和时刻，并核对恢复后的业务握手/payload；不读取宏或包装器内部，也不把 rdata 变化当独立完成信号
  timing: ack=1 时外部访问覆盖内部，hold 阻断外部写，完成时刻无独立指示
  comparison: 缺少 MBIST 宏时序、裁剪、mask 和并发所有权合同，不能建立 confirmed PASS/FAIL
  completion: 所有控制组合只做有界表征并保持 OPEN，取得独立宏合同后才定义完成义务
```

## 功能规格复核记录

本轮在功能规格分析收尾阶段复核了 `input_inventory.json` 登记的 20 个当前 RTL 文件、7 个 `FG-*`、19 个 `FC-*` 和 22 个 `CK-*`，并仅把 `previous_project` 的设计规格和最终报告作为旧基线参考。逐项对照确认：每个 `FC-*` 至少归入一个行为族且至少关联一个检查点；每个检查点的 `requirement` 都能解析到已声明要求；功能要求、行为族责任、合法前提、观察字段、采样相位、比较规则与完成义务表达同一行为，不以历史测试名、旧收据或端口形状替代独立要求。

本轮复核修正了以下规格缺口：为行为族保留单一实际 RTL `source` 并在正文维护跨文件定位；在 `CK-*` 中补齐 `io_train_ready` 独立性、延迟值 0→300、教师复位默认与 `issueEnable` 分数阈值、学生过滤高位折叠和池 tie-break、PBMT=0/3 保留对照、低功耗/旁路/array 控制以及 MBIST `selectedOH`/地址裁剪组合；统一 `io_req` 六字段、复位有效相位和无 valid SRAM rdata 的观察边界，并移除不可观察的内部缓冲入口表述。

待确认项保持不变：本次资料模式为 `derive`，没有启动时提供的独立接口、算法或微架构文档，因此全部功能要求仍为 `inferred` 或 `open`；`ut_project/docs/spec/verification/v_best_offset_prefetch.md` 后续必须把无法独立观察、缺少外部时序合同和缺少合法恢复窗口的范围安排为场景或显式 gap，不能把本设计规格或静态检查当作已通过证据。由于输入盘点 `documents` 为空，本阶段不补造原始文档物理行映射；本节的 RTL 行定位仅用于当前实现追溯，不升级为独立 oracle。
