
# LoadQueueRAR 验证规格

## 范围与依据

本规格针对真实 DUT 闭包 LoadQueueRAR（workspace.json 登记 DUT 键 LoadQueueRAR、测试入口 loadqueuerar），在 ut_project/docs/spec/design/LoadQueueRAR.md 的 12 条 requirements、12 个 behavior_groups、27 个 checkpoints 基础上维护场景与类别 × 结果域矩阵。UTProject(action="inspect") 返回 document_mode=derive、documents={}，没有启动时已提供且未变化的独立输入文件，因此所有 expected 与 oracle 均为 inferred 或 open，不写 confirmed。本阶段只定义合法刺激、预期、独立判据、观察与完成义务；全部结果格只使用 planned/gap/na/out-of-domain，不填写尚未执行的 pass/fail，planned 也不代表已运行或 PASS。后续 RunToffee 的真实运行回执才可填写结果。

一致性基线：design 规格的 12 requirements / 12 behavior_groups / 27 checkpoints 由本文件的 27 个场景逐一承接（见检查点-场景映射）；未新增未声明需求，也未以“其他”兜底。残余与冲突见文末。

## 硬件事务与接口角色

单元测试平台只模拟上游接口角色，不把整机 LoadQueue 行为当成本层观察，也不以测试 API 名代替端口信号。所有输入在 clock 上升沿采样，reset 为异步高有效电平：

- 查询生产者（上游 LoadQueue/ldu 的 rarNukeQuery 接口角色）在上升沿驱动 io_query_{0,1,2}_req_valid 与 io_query_{0,1,2}_req_bits_{robIdx_flag,robIdx_value,robIdx_isFormer,paddr,lqIdx_flag,lqIdx_value,dataValid,nc}。接受是握手：仅当 req_valid && req_ready 的上升沿记为 fire，并在 needEnqueue 且 FreeList 可分配 offset 时接受新分配；req_ready 是当前输入与当前状态的组合输出。非 needEnqueue（lqIdx 不在 ldWbPtr 之后或 robIdx.needFlush(redirect)）时 req_ready=1 且不占槽。
- 查询响应消费者（下游 LoadQueue/ldu）在上升沿检查 io_query_{0,1,2}_resp_valid 与 io_query_{0,1,2}_resp_bits_nuke。响应无 ready 背压：resp_valid 是输入 req_valid 一拍延迟的单拍脉冲，不因 req_ready=0 或 redirect 取消而抑制；接收端只在 resp_valid=1 拍解释 nuke，resp_valid=0 的 payload 为 don't-care。
- 取消生产者（上游 LoadQueue 的 redirect 接口角色）在采样沿驱动 io_redirect_valid 与 io_redirect_bits_{level,robIdx_flag,robIdx_value,robIdx_isFormer}；这是无 ready 的单拍事件。单元测试只把它当作已 flush 的 ROB 取消输入，不推断上层如何产生 flush。
- release 生产者（cache/上层 LoadQueue 的 release 接口角色）在采样沿驱动 io_release_valid 与 io_release_bits_paddr[47:0]；这是无 ready 的单拍事件。完整 cacheline 地址参与分配窗口初值比较，16 位 hash 参与已有条目的 CAM 标记。
- 写回指针生产者（VirtualLoadQueue 接口角色）在 io_ldWbPtr_flag、io_ldWbPtr_value[6:0] 上保持合法单调推进的 LQ 写回指针；每拍被采样，无握手。
- 撤销生产者（上游 query lane 接口角色）在 io_query_{0,1,2}_revokeLastCycle 与 revokeLastLastCycle 上送无握手单拍事件，分别关联上一拍/上上拍该 lane 是否实际接受了新分配。
- 容量消费者（LoadQueueReplay 的 rarFull 角色）每拍读取 io_lqFull；它是组合电平输出（96 - PopCount(allocated) < 6，即 allocated ≥ 91），不等同于 req_ready=0。内部 allocated/released/FreeList/CAM 无公开端口，不作 expected 来源。
- 性能消费者每拍读取 io_perf_0_value[5:0] 与 io_perf_1_value[5:0]；二者是两级寄存电平输出（高 4 位恒 0），perf0 为每拍 req_valid && req_ready 数（输入沿 N 采样后 N+1 后可见），perf1 为每拍 resp_valid && resp.nuke 数（N+2 后可见）。
- 复位：reset=1 时异步清零 reset 覆盖的池状态；reset 期间所有 valid/revoke/release/redirect 输入置 0 保持 idle，释放后暖机再发首有效查询。未复位流水寄存器（uop/CAM/release2Cycle/revoke 历史/response/perf）的清理范围保持 open。

## 独立 oracle 与来源映射

所有 oracle 只由公开输入历史、端口观察和独立算法构造，不读取 DUT 内部 allocated/released/FreeList/CAM/uop，也不复用 DUT 内部 hash 或指针比较函数。每项列出代表性错误算法及能区分它的样本：

| oracle | 独立依据与算法 | 适用范围 | 代表性错误算法与区分样本 | 依据状态 |
|---|---|---|---|---|
| O-HASH | 独立 16 位 partial-address hash：忽略低 6 位 cacheline offset，paddr[47:6] 从 bit6 起每 11 位异或折叠成高 11 位，低 5 位为 paddr[10:6] 与 paddr[15:11] 反位序异或（stride=6、bits=16） | 已有条目的 query 匹配与 release CAM 命中 | 用 48 位完整相等会漏掉同 hash 不同 line 的保守 nuke；忽略高位折叠会在高位翻转对给错结果；样本为同 line 不同低 6 位、逐位翻转高位与 16 位碰撞对 | inferred；权威 hash 合同 OPEN-3/OPEN-7 |
| O-ROBAGE | 独立 160 项 ROB 环比较（flag/value/isFormer；同 slot former 早于 latter，同 slot 同类型不更年轻，跨 flag 按环比较） | nuke 年龄过滤与 redirect needFlush | 用 8 位数值大小或 128 截断会在跨 flag 回绕出错；忽略 isFormer 会在同 slot former/latter 反例出错 | inferred；RobPtr 类型定义未在闭包，参数待确认 |
| O-LQAGE | 独立 120 项非 2 幂 LQ 环 isAfter/isBefore 比较 | lqIdx 在 ldWbPtr 之后的 needEnqueue 与 ldWbPtr 释放 | 用 7 位数值比较或按 128/256 截断会在 119→0 回绕出错；样本含 ldWbPtr=119/0 与 lqIdx 邻近值 | inferred；LqPtr 类型定义待确认 |
| O-NEED | 独立 needEnqueue 式 req_valid && isAfter120(lqIdx,ldWbPtr) && !needFlush160(robIdx,redirect) 与 lane 0→1→2 压紧 offset 的 canAllocate 账本 | ready 组合输出、接受数与槽占用 | 把 ready=1 当 accepted、忽略 offset 压紧、把 redirect 取消当不响应都会产生不同观察；用三 lane 混合与容量不足边界区分 | inferred |
| O-POOL | 独立按身份的记录/槽生命周期账本：由公开 accepted、drain、redirect、revoke、release 事件推演记录存在与 released；正确抽象为身份与 probe，不比较物理槽号 | 分配、释放、撤销、复用与容量 | 用记录数直接当可用容量、假设释放同拍即可复用、把任意 fire 当历史接受撤销都会错；用容量恢复拍、负 probe 与回绕复用区分 | inferred；FreeList 回收延迟待校准 |
| O-RELEASE | 独立 release 状态账本：已有条目 release 在边沿 N 采样、N+1 置 REG、N+2 更新 released；分配初值比较当前与上一拍 release 的完整 cacheline（候选一级 release2Cycle），nc=1 恒 released | release 标记时序、粘滞保持与分配窗口初值 | 把 release 当同拍查询可见或晚一拍可见会差一拍；用 16 位 hash 代替完整 line 做分配窗口会混淆碰撞；样本覆盖 N/N+1/N+2 与 0/1/2/3 拍距及 nc/dataValid 组合 | inferred/open；窗口合同 OPEN-4 |
| O-NUKE | 独立匹配谓词：同 16 位 hash ∧ 记录 robIdx 严格晚于查询 robIdx ∧ released，基于边沿 N 前旧状态；resp.valid 为 req.valid 一拍延迟 | nuke 判定、响应 valid 与 don't-care | 用同拍新状态（新分配即参与或同拍释放不参与）会差一拍；比较 resp_valid=0 的 nuke 会产生假失败；样本含单项破坏与同拍边界 | inferred |
| O-PERF | 独立两级寄存计数：perf0 为每拍 req_valid && req_ready 数（N+1 可见），perf1 为每拍 resp_valid && resp.nuke 数（N+2 可见），两输出高 4 位恒 0 | io_perf_0_value、io_perf_1_value | 忽略高 4 位、当累计计数、用 accepted 代替 fire 计数、相位错一拍都会产生可区分差异 | inferred |
| O-WARMUP | reset-idle 后未复位流水的候选归零模型与独立输入延迟预测 | 复位暖机与首个有效查询 | 把 reset 当清空全部流水或忽略暖机拍数会与首拍观察不同；只作候选记录，暖机拍数与清理范围 open | open；OPEN-5/OPEN-7 |

### 来源与责任移交

| 输入事务/来源 | 本层责任 | 出域/承接 | 未证明或需确认 |
|---|---|---|---|
| query 请求（req_valid/bits 与 req_ready） | needEnqueue 判定、offset 压紧 ready、槽写入与身份记录 | 上游 LoadQueue/ldu 负责产生合法 query 编码与到达时机 | 上游生产合法性、乱序到达范围由 producer 合同确认 |
| query 响应（resp_valid/bits.nuke） | 一拍延迟响应与保守 nuke 判定 | 下游 LoadQueue/ldu 决定如何使用 nuke 触发 replay/执行 | 下游消费语义不由本层证明 |
| paddr 与 16 位 hash/CAM | 地址比较域与碰撞保守语义 | 叶子 LqPAddrModule 单独验证结论不替代父层；cache 一致性不由本层证明 | 权威 hash 合同与 CAM 写入延迟 OPEN-3/OPEN-7 |
| release | 已有条目粘滞标记与分配窗口初值 | cache/上层负责 release 产生时机与真实内存一致性 | release 窗口权威合同 OPEN-4 |
| ROB/LQ 指针年龄 | 160 项 ROB 环与 120 项 LQ 环比较 | RobPtr/LqPtr 类型定义与合法半环编码由上游/用户确认 | 类型源码未在闭包，参数待确认 |
| ldWbPtr 与 redirect | 释放不晚于指针的记录、flush 取消与阻止分配 | VLQ 负责单调指针推进，上层负责 flush 决策 | FreeList 回收延迟模型未确认 |
| revokeLastCycle/LastLastCycle | 仅撤销对应历史拍实际接受的新分配 | 上游 producer 负责 revoke 产生时机与 lane 关联 | 与当前新分配同拍重叠优先级推断 |
| lqFull 与 ready 容量 | allocated≥91 阈值组合输出与 FreeList canAllocate(offset) | LoadQueueReplay 消费 rarFull；FreeList 叶子单独验证 | validCount 未导出（OBS-1），内部账本不可直接观察 |
| perf 事件 | 两个 6 位两级寄存事件输出与相位 | 下游性能消费者使用事件；本层只保证公开输出 | 高 4 位恒 0 需每拍比较 |
| reset | reset 覆盖池状态与 reset-idle 暖机后的公开行为 | 设计 owner 确认未复位流水清理范围 | 未复位 uop/CAM/release2Cycle/revoke/response/perf 清理 OPEN-7 |

## 类别 × 结果域矩阵

本合同的结果域取可公开观察的响应结果：R1 正常接受/完成，R2 容量拒绝 nack（needEnqueue 且 ready=0），R3 非分配查询与无效响应，R4 nuke 命中/干净响应，R5 取消/释放/撤销，R6 复位/暖机，R7 性能事件。本合同没有 fault、总线错误或 refill 结果端口，不虚构对应列；不适用格写 na 与依据，未确认独立判据写 gap，出域项写 out-of-domain 与承接方。planned 仅为计划。

| 行为族 | R1 正常接受/完成 | R2 容量拒绝 nack | R3 非分配/无效响应 | R4 nuke 命中/干净 | R5 取消/释放/撤销 | R6 复位/暖机 | R7 性能事件 |
|---|---|---|---|---|---|---|---|
| G-RESET | planned S-RESET-POOL（空池可分配） | na：池空无 nack 边界，由 G-ALLOC/G-CAPACITY 承接 | gap：S-RESET-WARMUP 首有效响应，OPEN-7 | gap：S-RESET-POOL 旧记录负 probe，未复位流水 OPEN-7 | planned S-RESET-POOL（复位取消旧记录） | planned S-RESET-POOL；gap S-RESET-WARMUP（暖机拍数 OPEN-7） | gap：S-IDLE-WARMUP/S-RESET-WARMUP 暖机归零，OPEN-7 |
| G-ALLOC | planned S-ALLOC-NEED/WRITE/READY | planned S-ALLOC-NEED/READY | planned S-ALLOC-NEED（非 needEnqueue ready=1 不占槽） | planned S-ALLOC-WRITE | na：释放原因由 G-REVOKE/G-DRAIN 承接 | planned S-RESET-POOL | planned S-PERF-0（fire≠accepted） |
| G-NUKE | na：响应本身不分配，分配由 G-ALLOC 承接 | na | planned S-NUKE-DC | planned S-NUKE-MATCH/RESP | planned S-RACE-SAMECYCLE（同拍旧释放仍参与） | na | planned S-PERF-1 |
| G-HASH | planned S-ALLOC-WRITE | na | na | planned S-HASH-ENCODE/COLLISION | na | na | na：hash 无 perf 事件，nuke 贡献由 S-PERF-1 承接 |
| G-RELEASE | planned S-RELEASE-EXISTING | na | planned S-RELEASE-INIT（nc=0/dataValid=0 不置位） | planned S-RELEASE-EXISTING | planned S-RELEASE-EXISTING（粘滞与重分配覆盖）；gap S-RELEASE-INIT（OPEN-4） | na | na |
| G-AGE | planned S-AGE-LQ/S-ALLOC-NEED | planned S-AGE-LQ（回绕 needEnqueue） | na | planned S-AGE-ROB | planned S-AGE-LQ（ldWbPtr 释放） | na | na |
| G-DRAIN | planned S-DRAIN-REUSE | planned S-DRAIN-REUSE/S-CAP-READY（回收在途 ready） | na | na | planned S-DRAIN-LDWBP/REDIRECT/REUSE | na | na |
| G-REVOKE | planned S-REVOKE-NOOP（与当前新分配重叠） | na | na | planned S-REVOKE-HIST（撤销后负 probe） | planned S-REVOKE-HIST/NOOP | na | na |
| G-CAPACITY | planned S-CAP-LQFULL；gap OBS-1（validCount 不可直接观察） | planned S-CAP-READY/S-ALLOC-READY | planned S-ALLOC-NEED（ready=1 分离） | na | planned S-DRAIN-REUSE（释放后 lqFull 回落） | planned S-RESET-POOL（lqFull=0） | na |
| G-RACE | planned S-RACE-REUSE | planned S-RACE-SAMECYCLE | na | planned S-RACE-SAMECYCLE | planned S-RACE-SAMECYCLE/REUSE | na | na |
| G-IDLE | planned S-IDLE-HOLD | na | planned S-IDLE-HOLD（无效 payload 不比较） | planned S-IDLE-HOLD（之后旧 probe） | na | planned S-IDLE-WARMUP；gap OPEN-7 | planned S-IDLE-WARMUP/S-IDLE-HOLD（perf 归零） |
| G-PERF | na | na | planned S-PERF-0（ready=0 不计 fire） | planned S-PERF-1 | na | gap S-RESET-WARMUP（perf 复位暖机 OPEN-7） | planned S-PERF-0/S-PERF-1 |

## 定向边界、合法历史与大空间抽样理由

本层不要求也不可行全笛卡尔积，采用等价类 + 定向边界 + 关键交叉：

- 指针年龄（160 项 ROB 环、120 项 LQ 环）：等价类为严格更年轻/更早/同 slot 同类型/同 slot 前 body 与 latter/跨 flag 回绕/半环外非法。定向取样覆盖回绕邻值（119/0、flag 翻转附近）、同 slot former-latter 正反与任一侧等价类代表，说明：环比较只在回绕与同 slot 类型边界改变答案，遍历 160×160 与 120×120 不增加语义区分。跨合法半环外的编码属 out-of-domain，由上游 producer 承接，不构造非法激励追覆盖。
- 物理地址与 hash：48 位 paddr 全空间 2^48 不可穷举，hash 为 16 位折叠；等价类按低 6 位 cacheline offset（应忽略）、paddr[47:6] 逐位翻转（XOR 折叠等价）、同 16 位 hash 不同完整 line 的碰撞对以及 hash 不同对照取样，并用独立 O-HASH 预测。逐位翻转与碰撞对可区分 48 位完整相等、忽略高位折叠、错误位序等算法，不以地址数量堆覆盖。
- 池占用与容量：等价类按 allocated=0、部分、89/90/91/92 阈值邻域、91 与 ready 分离，以及回收流水在途/归零；不遍历 0..96 每个值，因为 lqFull 仅在阈值 91 变化，canAllocate 门限按剩余 6 项与 offset 0..2 边界变化。注意 OBS-1：validCount 未从 top 导出，内部计数只能由独立输入账本推证。
- 时序距离：覆盖 release 对已有条目 N/N+1/N+2/更晚，分配与 release 拍距 0/1/2/3，revoke 1 拍/2 拍，perf0/perf1 两级流水 1/2 拍；这些离散边界决定可见拍，连续更长距离属同等价类。
- 同拍并发：定向交叉新分配、旧条目查询、release、ldWbPtr、redirect、revoke 命中同槽/不同槽与槽位回绕复用，而非全组合；同拍优先级未获独立确认，差异保留 gap（OPEN-6 同类确认项）。
- 响应结果域：除 nuke 命中/干净外，显式覆盖容量 nack、非 needEnqueue、redirect 取消仍响应、resp_valid=0 的 don't-care、撤销/释放/复位/暖机与 perf 事件；不把仅有干净完成当已检查全部结果域。

## 检查点-场景映射

| 检查点 | 需求 | 场景 | 边界/交叉说明 |
|---|---|---|---|
| C-RESET-POOL | RAR-RESET | S-RESET-POOL | 在途记录 reset 后负 probe 与新记录正 probe |
| C-RESET-WARMUP | RAR-RESET | S-RESET-WARMUP | reset-idle 暖机后首拍；暖机拍数 OPEN-7 |
| C-ALLOC-NEED | RAR-ALLOC | S-ALLOC-NEED | lqIdx 前后 × redirect 命中/不命中 + 容量不足 |
| C-ALLOC-READY | RAR-ALLOC | S-ALLOC-READY | 三 lane 压紧 offset 与容量不足 offset 边界 |
| C-ALLOC-WRITE | RAR-ALLOC | S-ALLOC-WRITE | 写记录后正/负 probe |
| C-NUKE-RESP | RAR-NUKE | S-NUKE-RESP | ready=0/redirect/不分配/req_valid=0 序列 |
| C-NUKE-MATCH | RAR-NUKE | S-NUKE-MATCH | 全条件与逐项破坏 hash/年龄/released |
| C-NUKE-DC | RAR-NUKE | S-NUKE-DC | resp_valid=0 payload don't-care |
| C-HASH-ENCODE | RAR-HASH | S-HASH-ENCODE | 低 6 位忽略与逐位高位翻转；CAM 延迟 gap |
| C-HASH-COLLISION | RAR-HASH | S-HASH-COLLISION | 同 hash 不同 line 对照与完整 line 分配窗口 |
| C-RELEASE-EXISTING | RAR-RELEASE | S-RELEASE-EXISTING | N/N+1/N+2 与粘滞保持 |
| C-RELEASE-INIT | RAR-RELEASE | S-RELEASE-INIT | 0/1/2/3 拍距与 nc/dataValid；窗口 OPEN-4 gap |
| C-AGE-ROB | RAR-AGE | S-AGE-ROB | 160 环跨 flag、同 slot former/latter 与同类型反例 |
| C-AGE-LQ | RAR-AGE | S-AGE-LQ | 120 非 2 幂环回绕与错误数值比较对照 |
| C-DRAIN-LDWBP | RAR-DRAIN | S-DRAIN-LDWBP | 同拍旧状态与推进后释放 |
| C-DRAIN-REDIRECT | RAR-DRAIN | S-DRAIN-REDIRECT | 释放、阻止分配与同拍旧条目参与 |
| C-DRAIN-REUSE | RAR-DRAIN | S-DRAIN-REUSE | 回收延迟 gap 与复用重初始化 |
| C-REVOKE-HIST | RAR-REVOKE | S-REVOKE-HIST | 1 拍/2 拍正例与内部内容间接核对 gap |
| C-REVOKE-NOOP | RAR-REVOKE | S-REVOKE-NOOP | 无历史/已回收/重复/同拍重叠优先级 gap |
| C-CAP-LQFULL | RAR-CAPACITY | S-CAP-LQFULL | 89/90/91/92 阈值与 ready 分离；OBS-1 gap |
| C-CAP-READY | RAR-CAPACITY | S-CAP-READY | 近满/回收在途/三 lane；回收延迟 gap |
| C-RACE-SAMECYCLE | RAR-RACE | S-RACE-SAMECYCLE | 同槽多原因合并、同拍新旧边界、优先级 gap |
| C-RACE-REUSE | RAR-RACE | S-RACE-REUSE | 回绕复用与旧 release 流水污染 |
| C-IDLE-HOLD | RAR-IDLE | S-IDLE-HOLD | 空/部分/满池 idle 保持与旧 probe |
| C-IDLE-WARMUP | RAR-IDLE | S-IDLE-WARMUP | 暖机期间 perf/resp；OPEN-7 gap |
| C-PERF-0 | RAR-PERF | S-PERF-0 | 0/1/2/3 fire、fire≠accepted、高 4 位 0 |
| C-PERF-1 | RAR-PERF | S-PERF-1 | 正反 nuke 混合、resp_valid=0、高 4 位 0 |

## 未分类项、残余与未决

- 出域承接：上层 LoadQueue 整体组合、VLQ dispatch、ROB 提交/异常处理、cache 一致性与真实内存内容不由本层证明；叶子 BitMapFreeList/LqPAddrModule/DelayN 内部细节由叶子 UT 或上游合同承接，父层不替代叶子验证；上游何时产生特定 query/release/redirect/revoke 序列由 producer 合同承接，本层只验证端口合法输入域。
- 内部观察缺口（OBS-1/OBS-2）：validCount、allocated/released、FreeList 位图/槽号、CAM data_i 无公开端口；所有判断由公开 ready/lqFull/resp/perf 与正负 probe 按身份推证，不以内部信号作 expected 或直接断言计数/槽号。
- 未确认项保持 gap：OPEN-1 退出模式未定；OPEN-3 无 confirmed 独立来源，全部要求为 inferred/open；OPEN-4 release 窗口合同冲突（当前 SV 一级 release2Cycle vs 验证侧两级描述）；OPEN-5 覆盖目标与排除未定；OPEN-6 独立 oracle 边界；OPEN-7 reset 清理/暖机拍数与 CAM 写入延迟零延迟 vs 2 拍注释。对应 gap 行已在 behavior_matrix 逐项标注原因与下一步，不把 open/inferred 或残余登记写成 PASS。
- 其他 open 语义：FreeList 回收延迟模型、同拍多原因优先级、撤销与当前新分配重叠优先级、RobPtr/LqPtr 类型定义与参数版本；均在相应场景记为候选比较，差异保留 gap，待设计 owner/用户确认。
- 未执行声明：本阶段没有任何 RunToffee 运行，因此不存在 pass/fail 格；后续真实运行需使用同项目 fixture 与独立 checker，保留原始 FAIL，不得以计划或覆盖命中代替。

## 基础事务 API 最小合法事务与独立判据（阶段 9）

本阶段只实现并校验事务 API 与最小合法事务判据，不运行尚未实现的功能模板。下列 expected 由公开输入历史与独立 oracle 给出，不读取 DUT 内部状态；即使可选模型阶段被关闭或跳过，独立 expected 也不能取消，简单固定答案或性质同样承担该职责。

### 最小合法事务

| 事务 | 合法域 | 发射/接受/响应/结束的区分 | 独立判据来源 |
|---|---|---|---|
| 复位后空池 | reset=1 保持 ≥2 个上升沿且 query/redirect/release/revoke 全 0、ldWbPtr 不动；释放后 ≥2 拍 idle 暖机（暖机拍数 OPEN-7） | 发射不是接受，接受不是响应；暖机后首拍空池 lqFull=0 | O-WARMUP（open，仅候选）+ 复位池账本（inferred） |
| 单 lane 合法 query | 1 个 lane req_valid=1；robIdx flag∈{0,1}、value∈0..159、isFormer∈{0,1}；lqIdx flag∈{0,1}、value∈0..119；paddr∈[0,2^48)；dataValid,nc∈{0,1}；其余 lane req_valid=0；ldWbPtr 为合法 LqPtr | emitted=req_valid 在该沿为 1；fired/accepted=req_valid && req_ready；allocated=needEnqueue && canAllocate（与 fired 分开）；响应固定为下一拍单拍 resp_valid，无 ready 背压 | O-NEED（inferred）、O-HASH（inferred）、O-ROBAGE（inferred）、O-LQAGE（inferred）、O-NUKE（inferred） |
| 单拍事件 release/redirect/revoke | 无 ready 单拍；release.paddr 48 位；redirect.level/robIdx 合法；revoke 为 3 lane 0/1 元组，且仅在 reset=0 时有效 | 事件在采样沿发射，无握手；其效果按合同时序在后续拍通过 probe/ready/lqFull 观察 | O-RELEASE（open，窗口 OPEN-4）、O-POOL（inferred） |
| 结束 finish | 只发 idle 周期并保持当前 ldWbPtr；不 reset、不补响应、不发未授权查询 | 结束义务：所有已发射 query 的一拍响应必须已观察（pending=0），随后观察拍无额外 resp_valid | 响应义务账本 + O-PERF（inferred） |

### 最小独立 expected（基础 API 测试用）

- 空池查询：复位暖机后以合法 needEnqueue query 发射，expected req_ready=1、fired=true、allocated=true、lqFull=0；下一合同拍 resp_valid=1、nuke=0（池中无记录，固定答案）。
- 正 probe：先接受一条 released 记录（nc=1，身份 R、地址 P），再以更老 ROB 且同 16 位 hash 的查询发射，expected 下一拍 resp_valid=1、nuke=1；低 6 位 cacheline offset 变化不改变结果（O-HASH）。
- 负 probe：保持更老 ROB 与 released 条件，改用不同 16 位 hash 的 paddr，expected 下一拍 resp_valid=1、nuke=0。
- 非分配查询：令 lqIdx 不在 ldWbPtr 之后（或同拍 redirect 命中），expected req_ready=1、fired=true、allocated=false（不占槽，后续正 probe 应为负），且下一拍仍 resp_valid=1（响应不因未分配而抑制）。
- 无效响应拍：query req_valid=0 时 expected 下一拍 resp_valid=0，且 nuke 不比较（don't-care，OBS-4）。
- 性能输出：expected 高 4 位恒 0；perf0 在输入沿 N+1 后可见 fire 数，perf1 在 N+2 后可见有效 nuke 数（O-PERF）。

### 事务边界校验

- 合法域越界（ROB value ≥160、LQ value ≥120、paddr ≥2^48、非 0/1 位）在构造事务时抛出 `TransactionError`。
- 映射式构造（`from_mapping`）遇到缺失字段抛 `MissingFieldError`、未知字段抛 `UnknownFieldError`，不忽略或补零；reset=1 周期要求 query/redirect/release/revoke 全 idle。
- 事务 API 方法（发射、响应、结束）不直接读写物理引脚、不在 Execution 内调用额外 Step；实际发射与接受分别由同拍快照的 req_valid/req_ready 判定，响应按合同拍读取，不由轮询结果选择有利样本。
- 若后续发现 producer 合法性或终态（响应/结束）合同不清，先回补本节或相关场景，不延长等待或缩小比较范围掩盖差异；OPEN-1..7 保持 open。

## 结构化验证合同

```yaml
kind: verification
dut: LoadQueueRAR
scenarios:
  - id: "S-RESET-POOL"
    requirement: "RAR-RESET"
    stimulus: "查询生产者先在复位前于 clock 上升沿以 io_query_{0,1,2}_req_valid 与 req_bits_* 合法接受至少一条记录；随后在池含在途记录时施加异步高有效 reset=1，复位期间保持 query req_valid、release_valid、redirect_valid、revokeLastCycle、revokeLastLastCycle 全 0 且 ldWbPtr 不动，至少保持 2 个时钟上升沿；释放 reset 后以合法 query 尝试新分配，再以旧记录身份查询作负 probe、以新记录同 16 位 hash 且更老 ROB 查询作正 probe。"
    expected: "reset 置位即清空 reset 覆盖的池状态；释放后 io_lqFull=0、空池下 needEnqueue 查询的 io_query_*_req_ready 为 1 且可接受新分配；旧记录负 probe 在 resp_valid=1 拍 nuke=0；新记录正 probe 在分配边沿后的下一采样沿 resp_valid=1 且 nuke=1；暖机后窗口内无残留 resp_valid 与非零 perf。"
    oracle: "独立复位/池账本（reset 清空全部已分配记录与 released 状态，不读 DUT 内部）+ 独立 ready 与 probe 预测；reset 未覆盖流水清理范围另行标 gap。"
    completion: "复位前后各完成一个有限观察窗口；旧记录负 probe 与新记录正 probe 逐 lane 比较完成，所有已接受请求的一拍延迟 resp_valid 结清，无额外响应，perf0/perf1 两级流水归零；未确认清理范围保持 gap。"
    status: "active"
  - id: "S-RESET-WARMUP"
    requirement: "RAR-RESET"
    stimulus: "在 reset=1 期间所有有效输入为 0（idle）并保持至少 2 个 clock 上升沿后释放 reset；随后保持全 idle 暖机若干拍，再在上升沿施加首个有效合法查询（合法 ROB/LQ 指针、paddr、dataValid、nc），并在有限窗口内继续观察公开输出。"
    expected: "按 reset-idle 暖机后的候选模型，释放后暖机与首个有效查询的 io_lqFull、io_query_*_req_ready、下一拍 io_query_*_resp_valid 与 nuke、io_perf_*_value 满足预测；暖机前未复位流水的既有值不计为通过，暖机拍数作为观测假设记录。"
    oracle: "reset-idle 后两级流水归零的候选模型与独立输入延迟预测；未复位流水（uop/CAM/release2Cycle/revoke 历史/response/perf）清理合同为 OPEN-7/open，仅作候选，不作 confirmed。"
    completion: "记录首拍与暖机期间公开输出、实际暖机拍数假设及与候选模型的差异，比较响应并结清；未确认清理范围与暖机拍数保持 gap，不冒充满分通过。"
    status: "active"
  - id: "S-ALLOC-NEED"
    requirement: "RAR-ALLOC"
    stimulus: "写回指针生产者在 io_ldWbPtr_flag/value 给合法单调 ldWbPtr；查询生产者逐拍在 io_query_{0,1,2}_req_* 构造 lqIdx 在 ldWbPtr 之后/之前（含 120 项环边界）与 io_redirect_valid 同拍命中/不命中 robIdx 的组合，并让容量足够观察 ready 与占槽，再改变容量观察 nack。"
    expected: "needEnqueue = req_valid && isAfter120(lqIdx, ldWbPtr) && !needFlush160(robIdx, redirect) 时 req_ready 取 canAllocate(offset) 组合值（容量可用为 1、不足为 0）；needEnqueue=0 时 req_ready=1 且不占槽；接受时写入记录可被后续更老同 hash 正 probe 命中，非 needEnqueue 与 nack 不留下可命中记录，但均产生一拍后 resp_valid。"
    oracle: "独立 needEnqueue/isAfter120/needFlush160 公式与记录账本；redirect 与 ldWbPtr 由测试平台按合法接口角色驱动，不模拟整机上层行为。"
    completion: "每个合法组合至少一个采样沿比较 ready 与一拍后 resp_valid，并用后续正/负 probe 确认是否占槽；窗口内无额外响应或记录，结清。"
    status: "active"
  - id: "S-ALLOC-READY"
    requirement: "RAR-ALLOC"
    stimulus: "三个 query 同拍在 io_query_{0,1,2}_req_* 送混合 needEnqueue 与非 needEnqueue 请求，并在池剩余容量覆盖 offset 不足的边界（如剩余 1 槽时 lane0/1/2 依次 needEnqueue）施加；每拍在上升沿后检查三 lane req_ready。"
    expected: "按 lane 0→1→2 压紧 offset 与独立 canAllocate(offset) 账本逐 lane 预测 req_ready；只有 needEnqueue 且 canAllocate(offset) 的 lane 被接受，非 needEnqueue ready=1；实际接受数由后续 probe 与 lqFull 变化推证，无额外接受。"
    oracle: "独立 offset 计数器与 FreeList 可用容量候选账本（回收延迟参数待校准），不读 DUT 内部位图。"
    completion: "同拍三 lane ready 与接受数逐拍比较完成，后续 probe 结清全部接受记录；回收延迟未校准处保持 gap，无额外接受。"
    status: "active"
  - id: "S-ALLOC-WRITE"
    requirement: "RAR-ALLOC"
    stimulus: "复位后单 lane 在上升沿以 needEnqueue=1 的合法 query（合法 paddr、robIdx、lqIdx、dataValid、nc）被接受后，在下一采样沿用更老 robIdx 且同 16 位 hash 的查询作正 probe，并用更老但 hash 不同的查询作负 probe。"
    expected: "正 probe 在一拍后 resp_valid=1 且 nuke=1；负 probe 在 resp_valid=1 拍 nuke=0；未跨容量阈值时 io_lqFull 保持 0；lqFull 变化仅由独立 allocated 账本解释。"
    oracle: "独立记录账本 + 独立 O-HASH 编码 + 独立 ROB 年龄比较，不读 DUT 内部 allocated/CAM。"
    completion: "正 probe 命中、负 probe 不命中，记录生命周期结清，窗口内所有已接受请求的 resp_valid 一拍延迟结清且无额外响应。"
    status: "active"
  - id: "S-NUKE-RESP"
    requirement: "RAR-NUKE"
    stimulus: "三 lane 查询生产者逐拍在 io_query_*_req_valid 上施加 1/0 序列，覆盖 req_ready=0（容量不足）、同拍 io_redirect_valid 命中 robIdx 与非 needEnqueue 请求；每拍在上升沿检查三 lane req_valid 与下一拍 resp_valid/nuke。"
    expected: "每 lane io_query_*_resp_valid 精确等于上一采样沿的 req_valid（一拍延迟），不因 req_ready=0 或 redirect 取消而抑制；仅在 resp_valid=1 拍比较 nuke，resp_valid=0 不比较 payload。"
    oracle: "独立一拍延迟寄存器模型与输入历史；不读取 DUT 内部 response 寄存器。"
    completion: "每拍 resp_valid 与延迟输入核对完成，所有响应一拍后结清且无额外 valid 脉冲；各覆盖条件（ready=0/redirect/不分配/req_valid=0）均至少出现一次。"
    status: "active"
  - id: "S-NUKE-MATCH"
    requirement: "RAR-NUKE"
    stimulus: "先建立已分配记录（released=1 由 nc=1 或 release 建立），查询生产者在采样沿送更老 robIdx 且同 16 位 hash 的请求作正例；再分别施加单项破坏：hash 不同、robIdx 同或更年轻、released=0 且未 nc、dataValid=0，并施加正确对照。"
    expected: "同 hash ∧ 更老 ROB ∧ released 全满足时该查询下一拍 resp_valid=1 且 nuke=1；任一单项条件破坏时 nuke=0；响应 timing 恒为一拍延迟。"
    oracle: "独立匹配公式（独立 16 位 hash + 独立 ROB 环年龄 + 独立 released 账本）基于边沿 N 前旧状态；同拍新分配/释放边界由 S-RACE-SAMECYCLE 承接。"
    completion: "正例与每项单项破坏对照均完成比较，所有响应结清，无残留记录或额外响应。"
    status: "active"
  - id: "S-NUKE-DC"
    requirement: "RAR-NUKE"
    stimulus: "施加包含 io_query_*_req_valid=0 的拍（其余有效输入为 idle）以及其前后的有效查询拍；逐拍观察三 lane resp_valid 与 resp_bits_nuke。"
    expected: "resp_valid 逐拍等于 req_valid 一拍延迟；resp_valid=0 拍的 resp_bits_nuke 记 don't-care 不比较、不产生失败；resp_valid=1 拍正常按独立匹配公式比较。"
    oracle: "输入历史一拍延迟模型 + 合同 OBS-4 的 don't-care 规则；无效拍 nuke 不作为 expected。"
    completion: "无效拍 payload 不产生失败，resp_valid 逐拍核对，有限窗口内响应全部结清且无额外 valid。"
    status: "active"
  - id: "S-HASH-ENCODE"
    requirement: "RAR-HASH"
    stimulus: "建立一条 released 记录后，查询生产者以同一 cacheline 不同低 6 位 offset 的 paddr、以及从 bit6 起高位逐位翻转的合法地址对施加更老同 hash 候选查询；保持 ROB 年龄与 released 不破坏，仅改变地址。"
    expected: "低 6 位 offset 任意变化时匹配结果不变；匹配与否由独立 16 位 hash 编码预测（相等时 nuke=1，不等时 nuke=0）；逐位高位翻转按独立折叠规则给出正反例。"
    oracle: "独立实现的 16 位 partial-address hash（stride=6、bits=16），不调用 DUT 内部函数；CAM 写入延迟按当前闭包零延迟候选并标 OPEN-7。"
    completion: "同 line offset、逐位高位翻转正反例全部比较并结清响应；记录 CAM 写入延迟假设，差异保持 gap。"
    status: "active"
  - id: "S-HASH-COLLISION"
    requirement: "RAR-HASH"
    stimulus: "已有记录存在时，查询生产者施加与记录 paddr 同 16 位 hash 但完整 cacheline 不同的地址对，以及 hash 不同的对照（保持更老 ROB 与 released）；另在分配窗口比较完整 cacheline 与 hash 碰撞：分配拍与当前/上一拍 release 的完整 line 相等或同 hash 不同 line 各建对照。"
    expected: "已有条目查询按 16 位 hash 匹配：同 hash 不同完整 line 保守 nuke=1，hash 不同则 nuke=0；分配窗口初值按完整 cacheline paddr[47:6] 相等比较（与 16 位碰撞无关），并受 OPEN-4 候选窗口约束。"
    oracle: "独立 16 位 hash + 独立完整 cacheline 比较 + 独立 release 初值候选窗口模型；不读 DUT CAM/内部 paddr。"
    completion: "碰撞对与 hash 不同对照、分配窗口完整 line 对照均完成比较并结清响应；权威确认缺口登记在 behavior_matrix gap 行。"
    status: "active"
  - id: "S-RELEASE-EXISTING"
    requirement: "RAR-RELEASE"
    stimulus: "release 生产者在上升沿 N 以 io_release_valid=1 与 io_release_bits_paddr 送与已有记录同 hash 的 cacheline 地址；在 N+1、N+2 及更晚拍由查询生产者以更老同 hash 查询作 probe；随后在重新分配前再查询验证粘滞，并在槽位重分配后检查旧 released 被新初值覆盖。"
    expected: "N 拍 release 后 N+1 查询仍未见 released（nuke=0），N+2 及之后查询可见 released（nuke=1）；released 粘滞保持至重新分配才被新初值覆盖。"
    oracle: "独立 release 时序账本（N 采样、N+1 置 REG、N+2 更新 released）与独立记录账本；权威窗口 OPEN-4 仍开。"
    completion: "可见拍边界正反例、粘滞保持与重分配覆盖均完成比较，所有响应结清且 probe 逐身份对账。"
    status: "active"
  - id: "S-RELEASE-INIT"
    requirement: "RAR-RELEASE"
    stimulus: "新分配与 release 脉冲相隔 0/1/2/3 拍，并覆盖 nc=1、nc=0/dataValid=0、nc=0/dataValid=1 组合；分配后以更老同 hash 查询作 probe 观察 released 初值是否置位。"
    expected: "候选窗口下：nc=1 视为 released（后续 nuke=1）；dataValid=0 且 nc=0 不因分配窗口置位（nuke=0）；当前拍或上一拍 release 完整 cacheline 与分配 paddr[47:6] 相等时 released=1，更早拍距按候选窗口处理。权威窗口 OPEN-4 未定，只记录候选实测差异，不冒充满分通过。"
    oracle: "独立 release 初值候选窗口模型与完整 cacheline 比较；当前生成 SV 一级 release2Cycle 仅作候选，与验证侧两级描述冲突保持 open。"
    completion: "0/1/2/3 拍距与 nc/dataValid 组合均记录候选模型实测与差异，响应结清；OPEN-4 相关结果保持 gap，不冒充满分通过。"
    status: "active"
  - id: "S-AGE-ROB"
    requirement: "RAR-AGE"
    stimulus: "已有 released 记录（同 16 位 hash）时，查询生产者以 160 项 ROB 环（flag/value/isFormer）构造跨 flag 回绕对、同 slot former 对 latter 正反例、同 slot 同类型反例，仅改变 robIdx 相对年龄并施加查询。"
    expected: "记录 robIdx 严格晚于查询 robIdx 时 nuke=1；同 slot former/latter 精确区分（记录 latter 对查询 former 为年轻，反之为不年轻）；同 slot 同类型不算更年轻；跨 flag 回绕按 160 项环比较。"
    oracle: "独立 160 项 ROB 环年龄比较（flag/value/isFormer 语义）；RobPtr 类型定义未在闭包，参数为 inferred 待确认。"
    completion: "跨回绕、同 slot 正反例与同类型反例逐项比较并结清全部响应；非法半环外编码标 out-of-domain，不构造非法激励。"
    status: "active"
  - id: "S-AGE-LQ"
    requirement: "RAR-AGE"
    stimulus: "写回指针生产者与查询生产者构造 120 项 LQ 非 2 幂环回绕组合（如 ldWbPtr=119 与 lqIdx=0/118/119，flag 翻转邻域），并推进 ldWbPtr 跨越部分记录；观察 ready 与后续 probe 及容量变化。"
    expected: "按独立 120 项环 isAfter/isBefore 判定 lqIdx 是否在 ldWbPtr 之后（needEnqueue）以及记录是否不晚于 ldWbPtr 被释放；不得用数值大小或 128/256 截断替代。"
    oracle: "独立 120 项非 2 幂 LQ 环指针比较与独立记录账本；LqPtr 类型参数待确认。"
    completion: "回绕边界逐例比较并结清记录（正 probe 保留、负 probe 释放），容量变化与账本核对。"
    status: "active"
  - id: "S-DRAIN-LDWBP"
    requirement: "RAR-DRAIN"
    stimulus: "池中存在多条已分配记录时，写回指针生产者在上升沿推进 io_ldWbPtr_flag/value 跨越部分记录的 lqIdx，并在同一拍施加查询 probe；之后继续以 probe 检查被释放与未被释放记录。"
    expected: "同拍查询仍按边沿 N 前旧 allocated/uop/released 状态给出该拍 nuke（同拍被释放旧条目仍参与）；该沿后不晚于 ldWbPtr 的记录消失（后续负 probe nuke=0），更晚记录保留（正 probe nuke=1）。"
    oracle: "独立记录账本 + 独立 120 项环 isAfter/isBefore + 旧状态快照语义。"
    completion: "同拍旧状态与新状态分别观察；被释放记录逐身份负 probe 结清，保留记录正 probe 结清，无额外响应。"
    status: "active"
  - id: "S-DRAIN-REDIRECT"
    requirement: "RAR-DRAIN"
    stimulus: "redirect 生产者在上升沿以 io_redirect_valid=1 与 io_redirect_bits_{level,robIdx_*,isFormer} 命中在途记录，同拍查询生产者施加同 ROB 新查询；之后用 probe 检查旧记录是否释放、新查询是否被阻止分配。"
    expected: "命中记录经 needFlush 被释放（后续负 probe nuke=0）；同拍同 ROB 新查询 needEnqueue=0、ready=1、不占槽，但仍产生一拍后 resp_valid；同拍被释放旧条目仍参与该拍查询快照。"
    oracle: "独立 needFlush 判定（160 项 ROB 环与 former/latter、level）+ 记录账本 + 旧状态快照。"
    completion: "释放、阻止分配与同拍旧条目参与均核对，所有响应与 probe 结清，无额外记录。"
    status: "active"
  - id: "S-DRAIN-REUSE"
    requirement: "RAR-DRAIN"
    stimulus: "释放记录后立即继续以合法 query 分配，直至触发 FreeList 回收流水与槽位复用；逐拍观察 req_ready、io_lqFull 容量恢复，并对复用槽及旧身份施加正负 probe。"
    expected: "独立 FreeList 回收账本预测可用容量延迟（候选参数，待公开端口实测校准）；复用槽以新身份与新 released 初值重新初始化，旧身份负 probe 不命中（nuke=0），旧 released 不残留；容量恢复以 ready/lqFull 与 probe 证明。"
    oracle: "独立生命周期/槽代际账本与参数化 FreeList 回收模型；回收延迟未获确认，不把记录数当可用容量。"
    completion: "容量恢复延迟与复用槽重初始化均完成比较，旧记录负 probe 与保留记录正 probe 结清；回收延迟差异保留 gap。"
    status: "active"
  - id: "S-REVOKE-HIST"
    requirement: "RAR-REVOKE"
    stimulus: "查询生产者某 lane 在上升沿 N 被接受（acceptedVec=1）后，撤销生产者在上升沿 N+1 于对应 io_query_w_revokeLastCycle=1 或 N+2 于 revokeLastLastCycle=1 施加单拍撤销（无握手）；随后用正负 probe 与容量恢复观察。"
    expected: "仅当对应历史拍 acceptedVec=1 时该槽被撤销（allocated 清零），记录正 probe 之后不再命中（nuke=0），容量按 FreeList 账本恢复；撤销只清 allocated 不改 uop/CAM/released 内容（仅经负 probe 与复用重初始化间接核对）。"
    oracle: "独立历史账本（逐 lane 每拍记录 acceptedVec 与接受槽身份）+ 1/2 拍窗口模型；内部内容变化不直接观察。"
    completion: "1 拍/2 拍窗口各正例完成比较，被撤销记录负 probe 与复用重初始化结清，容量恢复核对；内部内容间接核对限制列 gap。"
    status: "active"
  - id: "S-REVOKE-NOOP"
    requirement: "RAR-REVOKE"
    stimulus: "在无历史接受、历史槽已回收、重复撤销、以及撤销与当前拍新分配重叠的合法输入下，撤销生产者在 io_query_w_revokeLastCycle/LastLastCycle 施加单拍事件；观察记录 probe、ready 与容量恢复。"
    expected: "无效撤销不改变任何记录、不重复归还容量；当前新分配与历史撤销同拍重叠时按独立旧状态快照模型预测（同拍优先级候选，待实测），对照记录不被误删、无重复释放。"
    oracle: "独立历史与槽位账本 + 多原因释放合并模型（同拍优先级 inferred）。"
    completion: "所有无效场景无额外副作用并完成比较，容量无虚增或泄漏，响应与 probe 结清；优先级差异保持 gap。"
    status: "active"
  - id: "S-CAP-LQFULL"
    requirement: "RAR-CAPACITY"
    stimulus: "三 lane 查询生产者逐步以合法 needEnqueue 查询填充池至独立账本 allocated=89/90/91/92，并覆盖释放后再填充；每拍观察 io_lqFull 与对应时点 req_ready。"
    expected: "独立 allocated 账本预测 allocated≥91 时 io_lqFull=1（空闲<6），≤90 为 0；lqFull 与 ready 分离：lqFull=1 时剩余槽仍可被 canAllocate(offset) 接受；释放后 lqFull 按账本回落。"
    oracle: "独立 allocated 账本（由公开 accepted 与释放历史累加）+ 阈值 6 的候选模型；validCount 未导出，只能间接推证。"
    completion: "阈值前后逐拍比较并结清填充记录，验证 ready 与 lqFull 分离及释放后回落；内部计数不可直接观察的限制列 gap。"
    status: "active"
  - id: "S-CAP-READY"
    requirement: "RAR-CAPACITY"
    stimulus: "在池接近满、回收流水在途、三 lane 同拍多 needEnqueue 与 offset 不足边界条件下逐拍施加查询；每拍比较三 lane req_ready 与 io_lqFull。"
    expected: "按独立 FreeList canAllocate(offset) 与回收延迟候选账本逐拍预测 ready；不把 RAR 记录数直接当可用容量；回收延迟候选待实测校准，差异保留。"
    oracle: "独立可用容量账本（回收延迟参数化）+ 独立 offset 压紧；不读取 DUT 内部 FreeList 位图。"
    completion: "ready 逐拍比较完成，实际接受数由后续 probe 结清；回收延迟校准结果记录，未校准差异保持 gap。"
    status: "active"
  - id: "S-RACE-SAMECYCLE"
    requirement: "RAR-RACE"
    stimulus: "同拍组合新分配、旧条目查询、release、ldWbPtr 推进、redirect 与 revoke，命中同一槽或不同槽（含多原因释放并发）；观察该拍查询响应与后续逐身份 probe、容量变化。"
    expected: "按边沿 N 前旧状态快照独立模型：同拍新分配不参与同拍查询，同拍被释放或取消的旧条目仍参与该拍采样结果；多种释放原因命中同槽合并一次回收通知；逐槽逐身份对账无串槽或重复归还。"
    oracle: "独立旧状态快照与多原因释放合并模型；同拍优先级以实测为准且未获确认，不以 RTL 结论改平。"
    completion: "逐槽逐身份对账完成，无串槽或重复归还，响应与 probe 结清；优先级差异保持 gap。"
    status: "active"
  - id: "S-RACE-REUSE"
    requirement: "RAR-RACE"
    stimulus: "池回绕复用后，在旧 release 流水仍可能影响新分配的拍，构造旧 release 流水与换代新记录重叠的并发拍；观察新记录 released 行为、旧记录负 probe 与容量。"
    expected: "独立生命周期账本确认复用槽以新身份与初值初始化；旧 release 流水不污染新记录（不因旧 release 提前置新记录 released）；旧记录负 probe 不命中（nuke=0），容量对账正确。"
    oracle: "独立槽代际/生命周期账本 + 独立 release 候选窗口模型；OPEN-4 窗口冲突保留 open。"
    completion: "复用槽重初始化与旧记录负 probe 均完成比较并结清，容量逐身份对账；release 窗口差异保持 gap。"
    status: "active"
  - id: "S-IDLE-HOLD"
    requirement: "RAR-IDLE"
    stimulus: "在空池、部分池与满池状态分别施加若干拍全 idle 输入（所有 query req_valid=0、revoke=0、release_valid=0、redirect_valid=0、ldWbPtr 保持），之后再施加有效查询 probe；观察 idle 拍公开输出与之后 nuke/probe。"
    expected: "idle 不改变任何记录（allocated/released/uop/CAM 保持），idle 拍 resp_valid=0（无效 payload 不比较），之后旧记录 probe 仍能命中；perf 输出按流水归零。"
    oracle: "独立记录账本 + 一拍延迟 resp / 两级流水模型，不读取 DUT 内部状态。"
    completion: "idle 前后记录一致性核对完成，无额外响应，之后 probe 正反例结清，perf 归零。"
    status: "active"
  - id: "S-IDLE-WARMUP"
    requirement: "RAR-IDLE"
    stimulus: "reset 释放后保持全 idle 若干拍暖机（暖机拍数按候选假设记录），再施加首个合法有效查询并继续观察有限窗口；逐拍观察暖机期间及之后 perf、resp_valid 与记录 probe。"
    expected: "未复位流水按两级归零候选模型预测（perf0/perf1 归零后首拍对应、resp_valid 随 req_valid 一拍延迟）；暖机拍数与清理范围 OPEN-7 未确认，保留 gap，不冒充满分通过。"
    oracle: "候选未复位两级流水归零模型 + 独立输入延迟预测；未确认部分标 open。"
    completion: "记录暖机观察、首有效查询的 resp/lqFull/perf 比较并结清 probe；标注未确认范围并保持 gap。"
    status: "active"
  - id: "S-PERF-0"
    requirement: "RAR-PERF"
    stimulus: "三 lane 查询生产者逐拍施加 0/1/2/3 个满足 req_valid && req_ready 的 fire，覆盖 ready=0 以及不分配查询（fire 但非 accepted）；每拍观察 io_perf_0_value[5:0]。"
    expected: "与独立两级寄存 fire 计数模型逐拍比较（输入沿 N 采样后 perf0 在 N+1 后可见，非累计计数），并核对高 4 位恒 0；fire 含非 needEnqueue 与不分配查询，与 accepted 分开。"
    oracle: "独立两级寄存 fire 计数模型，由输入历史与独立 ready 预测计算；不读 DUT 内部 perf 寄存器。"
    completion: "逐拍比较完成（覆盖 0/1/2/3 fire、fire≠accepted、ready=0），两级流水结清归零且无遗漏。"
    status: "active"
  - id: "S-PERF-1"
    requirement: "RAR-PERF"
    stimulus: "构造正反 nuke 混合、resp_valid=0 拍与连续 nuke 的查询序列，并保持 query/lane 与 release 历史使独立模型预测各拍有效 nuke 数；每拍观察 io_perf_1_value[5:0]。"
    expected: "与独立两级寄存有效 nuke 计数模型逐拍比较（resp_valid && resp.nuke，输入沿 N 后 perf1 在 N+2 后可见，非累计计数），并核对高 4 位恒 0。"
    oracle: "独立两级寄存计数模型 + 独立 O-NUKE 预测，不读 DUT 内部 perf 寄存器。"
    completion: "逐拍比较完成（覆盖正反 nuke 混合、resp_valid=0、连续 nuke），两级流水结清归零且无遗漏。"
    status: "active"
behavior_matrix:
  - scenario: "S-RESET-POOL"
    outcome: "reset 后空池公开行为（lqFull=0、可接受新分配）"
    status: "planned"
  - scenario: "S-RESET-POOL"
    outcome: "旧记录负 probe 消失、新记录正 probe 建立"
    status: "planned"
  - scenario: "S-RESET-POOL"
    outcome: "未复位流水（uop/CAM/release2Cycle/revoke/response/perf）清理范围"
    status: "gap"
    reason: "RAR-RESET 的未复位流水清理合同为 OPEN-7，无独立合同；即使公开行为可观察，也不据此宣称清理完整，需设计 owner 确认后补定向检查"
  - scenario: "S-RESET-WARMUP"
    outcome: "reset-idle 至少 2 拍释放后暖机首拍公开输出"
    status: "planned"
  - scenario: "S-RESET-WARMUP"
    outcome: "暖机拍数与未复位流水归零模型"
    status: "gap"
    reason: "OPEN-7 未确认 reset 后暖机拍数与清理范围；本场景只记录候选模型下的首拍观察，不把未确认清理范围计为通过"
  - scenario: "S-ALLOC-NEED"
    outcome: "needEnqueue=1 且容量可用→ready=1、接受并占槽（正 probe 命中）"
    status: "planned"
  - scenario: "S-ALLOC-NEED"
    outcome: "needEnqueue=0（lqIdx 不在 ldWbPtr 之后或 robIdx 被 redirect 命中）→ready=1 不占槽（负 probe）"
    status: "planned"
  - scenario: "S-ALLOC-NEED"
    outcome: "needEnqueue=1 但容量不足→ready=0（nack）不占槽"
    status: "planned"
  - scenario: "S-ALLOC-READY"
    outcome: "三 lane 混合 needEnqueue 按 lane 0→1→2 压紧 offset 的 ready 与接受数"
    status: "planned"
  - scenario: "S-ALLOC-READY"
    outcome: "剩余容量不足 offset 时部分 lane nack（ready=0）"
    status: "planned"
  - scenario: "S-ALLOC-WRITE"
    outcome: "接受写记录后更老同 hash 正 probe nuke=1"
    status: "planned"
  - scenario: "S-ALLOC-WRITE"
    outcome: "hash 不同 negative probe nuke=0（年龄不更老对照由 S-NUKE-MATCH 承接）"
    status: "planned"
  - scenario: "S-NUKE-RESP"
    outcome: "req_valid=1 下一拍 resp_valid=1（含 ready=0、redirect 取消与不分配查询）"
    status: "planned"
  - scenario: "S-NUKE-RESP"
    outcome: "req_valid=0 下一拍 resp_valid=0 且 nuke 不比较"
    status: "planned"
  - scenario: "S-NUKE-MATCH"
    outcome: "同 hash ∧ 更老 ROB ∧ released 全满足→nuke=1"
    status: "planned"
  - scenario: "S-NUKE-MATCH"
    outcome: "单项破坏 hash/年龄/released 任一条件→nuke=0"
    status: "planned"
  - scenario: "S-NUKE-DC"
    outcome: "resp_valid=0 拍 resp_bits_nuke 记 don't-care 不产生失败"
    status: "planned"
  - scenario: "S-NUKE-DC"
    outcome: "resp_valid=1 拍 nuke 正常比较"
    status: "planned"
  - scenario: "S-HASH-ENCODE"
    outcome: "同 cacheline 不同低 6 位 offset 仍匹配 nuke=1"
    status: "planned"
  - scenario: "S-HASH-ENCODE"
    outcome: "高位逐位翻转按 16 位独立 hash 预测匹配/不匹配"
    status: "planned"
  - scenario: "S-HASH-ENCODE"
    outcome: "CAM 写入延迟零延迟 vs 源码注释 2 拍"
    status: "gap"
    reason: "OPEN-7 CAM 写入延迟与注释冲突，本闭包 DelayN 为零延迟；实测以独立 hash 预测，延迟合同待设计 owner 确认"
  - scenario: "S-HASH-ENCODE"
    outcome: "48 位 paddr 全空间逐一穷举"
    status: "na"
    reason: "paddr 全空间 2^48 不可穷举；按 hash 等价类与逐位高位翻转定向覆盖，不作逐地址遍历"
  - scenario: "S-HASH-COLLISION"
    outcome: "同 16 位 hash 不同完整 line 对已有条目保守命中 nuke=1"
    status: "planned"
  - scenario: "S-HASH-COLLISION"
    outcome: "hash 不同对照 nuke=0"
    status: "planned"
  - scenario: "S-HASH-COLLISION"
    outcome: "分配窗口完整 cacheline 比较与碰撞语义（OPEN-4）"
    status: "gap"
    reason: "OPEN-4 release 窗口权威合同与验证侧描述冲突；分配窗口按当前 RTL 一级 release2Cycle 仅作候选，待设计 owner 确认"
  - scenario: "S-RELEASE-EXISTING"
    outcome: "N 拍 release 后 N+1 未见（nuke=0）、N+2 起可见（nuke=1）"
    status: "planned"
  - scenario: "S-RELEASE-EXISTING"
    outcome: "released 粘滞保持至重新分配被新初值覆盖"
    status: "planned"
  - scenario: "S-RELEASE-INIT"
    outcome: "nc=1 初值 released（后续更老同 hash 查询 nuke=1）"
    status: "planned"
  - scenario: "S-RELEASE-INIT"
    outcome: "dataValid=0 且 nc=0 不因分配窗口置位（nuke=0）"
    status: "planned"
  - scenario: "S-RELEASE-INIT"
    outcome: "分配与 release 相距 0/1/2/3 拍的窗口初值（候选与权威差异）"
    status: "gap"
    reason: "OPEN-4 当前 SV 一级 release2Cycle 与验证侧两级描述冲突，权威窗口未定；只记录候选窗口实测差异，不冒充满分通过"
  - scenario: "S-AGE-ROB"
    outcome: "160 项 ROB 环跨 flag 回绕的严格更年轻判定 nuke=1"
    status: "planned"
  - scenario: "S-AGE-ROB"
    outcome: "同 slot former/latter 与同类型反例的 nuke=1/0 区分"
    status: "planned"
  - scenario: "S-AGE-ROB"
    outcome: "超出合法半环窗口的 ROB 指针组合"
    status: "out-of-domain"
    reason: "合法 ROB 编码由上游 producer 承接；仅验证半环合法窗口内的年龄比较，不构造非法指针激励追覆盖"
  - scenario: "S-AGE-LQ"
    outcome: "120 项非 2 幂 LQ 环回绕 isAfter/isBefore 的 needEnqueue 与释放"
    status: "planned"
  - scenario: "S-AGE-LQ"
    outcome: "用 128/256 数值截断错误算法可区分的回绕边界样本"
    status: "planned"
  - scenario: "S-DRAIN-LDWBP"
    outcome: "推进 ldWbPtr 后不晚于指针的记录消失（负 probe nuke=0）"
    status: "planned"
  - scenario: "S-DRAIN-LDWBP"
    outcome: "同拍查询仍用旧状态（被释放旧条目参与该拍 nuke）"
    status: "planned"
  - scenario: "S-DRAIN-REDIRECT"
    outcome: "redirect 命中在途记录被释放且同 ROB 新查询不分配"
    status: "planned"
  - scenario: "S-DRAIN-REDIRECT"
    outcome: "同拍旧条目仍参与该拍查询快照"
    status: "planned"
  - scenario: "S-DRAIN-REUSE"
    outcome: "释放后继续分配，复用槽以新身份与 released 重初始化（旧身份负 probe nuke=0）"
    status: "planned"
  - scenario: "S-DRAIN-REUSE"
    outcome: "FreeList 回收流水延迟的精确容量恢复拍数"
    status: "gap"
    reason: "FreeList 回收延迟模型未获设计确认；独立账本参数需用公开 ready/lqFull 实测校准，校准前差异保留"
  - scenario: "S-REVOKE-HIST"
    outcome: "N+1 revokeLastCycle 撤销上一拍 acceptedVec=1 槽（负 probe 与容量恢复）"
    status: "planned"
  - scenario: "S-REVOKE-HIST"
    outcome: "N+2 revokeLastLastCycle 撤销上上拍 acceptedVec=1 槽"
    status: "planned"
  - scenario: "S-REVOKE-HIST"
    outcome: "撤销只清 allocated、不改 uop/CAM/released 内容"
    status: "gap"
    reason: "OBS-2 内部 uop/CAM/released 无公开端口；只能由负 probe 与复用重初始化间接核对，不能直接证明内部内容未变"
  - scenario: "S-REVOKE-NOOP"
    outcome: "无历史接受/已回收/重复撤销不改变记录也不重复归还容量"
    status: "planned"
  - scenario: "S-REVOKE-NOOP"
    outcome: "revoke 与当前新分配同拍重叠的优先级"
    status: "gap"
    reason: "同拍重叠优先级 inferred，未获设计确认；按旧状态快照候选模型比较，差异保留待裁决"
  - scenario: "S-CAP-LQFULL"
    outcome: "allocated 89→90→91→92 边界 io_lqFull=0/1 与释放后回落"
    status: "planned"
  - scenario: "S-CAP-LQFULL"
    outcome: "lqFull=1 时剩余槽仍可接受 needEnqueue（ready 与 lqFull 分离）"
    status: "planned"
  - scenario: "S-CAP-LQFULL"
    outcome: "allocated/validCount 内部计数或槽号直接观察"
    status: "gap"
    reason: "OBS-1 validCount 未从 top 导出；只能由输入历史独立账本推证阈值，不能直接断言内部计数或槽号"
  - scenario: "S-CAP-READY"
    outcome: "近满、回收流水在途、三 lane 多 needEnqueue 边界的 ready 逐拍比较"
    status: "planned"
  - scenario: "S-CAP-READY"
    outcome: "FreeList 回收延迟对 canAllocate(offset) 预测的校准"
    status: "gap"
    reason: "回收延迟模型未确认；公开 ready/lqFull 实测校准前保留 gap，不把记录数当可用容量"
  - scenario: "S-RACE-SAMECYCLE"
    outcome: "同拍多原因释放命中同槽合并一次回收、无串槽或重复归还"
    status: "planned"
  - scenario: "S-RACE-SAMECYCLE"
    outcome: "同拍新分配不参与同拍查询、同拍旧释放条目仍参与该拍查询"
    status: "planned"
  - scenario: "S-RACE-SAMECYCLE"
    outcome: "同拍仲裁/优先级精确规则"
    status: "gap"
    reason: "同拍优先级以实测为准且未获确认；与候选旧状态快照模型不一致时保留差异，不按 RTL 改平"
  - scenario: "S-RACE-REUSE"
    outcome: "池回绕复用槽重初始化且旧 release 流水不污染换代新记录"
    status: "planned"
  - scenario: "S-RACE-REUSE"
    outcome: "旧记录负 probe 不命中且容量逐身份对账"
    status: "planned"
  - scenario: "S-IDLE-HOLD"
    outcome: "空/部分/满池全 idle 拍不改记录，之后旧记录 probe 仍命中"
    status: "planned"
  - scenario: "S-IDLE-HOLD"
    outcome: "idle 拍 resp_valid=0 无效 payload 不比较"
    status: "planned"
  - scenario: "S-IDLE-WARMUP"
    outcome: "reset 释放后暖机期间与之后 perf/resp_valid 归零候选模型"
    status: "planned"
  - scenario: "S-IDLE-WARMUP"
    outcome: "暖机拍数与未复位流水清理范围（OPEN-5/OPEN-7）"
    status: "gap"
    reason: "OPEN-5/OPEN-7 未确认未复位流水清理与暖机拍数；只记录候选观察，不将未确认范围标为通过"
  - scenario: "S-PERF-0"
    outcome: "0/1/2/3 fire、ready=0 下逐拍两级延迟计数且高 4 位=0"
    status: "planned"
  - scenario: "S-PERF-0"
    outcome: "fire≠accepted（不分配查询计入 fire）与 accepted 分开"
    status: "planned"
  - scenario: "S-PERF-1"
    outcome: "正反 nuke 混合、resp_valid=0、连续 nuke 下逐拍两级延迟计数且高 4 位=0"
    status: "planned"
```

## 测试入口与场景追溯（模板阶段）

本节记录模板阶段的场景入口关联，不把模板 collection 或占位失败当作 DUT 功能证据。13 个已在阶段 12 实现并验证的场景位于 `tests/test_api_functional.py`，本阶段只核对 `@pytest.mark.scenario` 与 active 场景 ID 的双向对应，不重写其实现；其余 14 个 active 场景在 `tests/test_scenario_templates.py` 建立有意义的入口模板，函数体保留 `assert False, "Not implemented: ..."` 以防止意外 PASS，并在文档字符串中写明合法刺激、独立预期、完成条件与对应未决/残余。所有新模板均需在后续全面测试阶段移除占位并接入真实 DUT、独立 oracle、比较与完成义务；当前 `behavior_matrix` 仍为 `planned`，未新增 PASS 结论。

### 已实现入口（阶段 12，仅核对关联）

| 场景 | 需求 | 测试入口（ut_project/tests/） |
|---|---|---|
| S-RESET-POOL | RAR-RESET | test_api_functional.py::test_reset_pool_clears_inflight_records_and_rebuilds_ledger |
| S-ALLOC-NEED | RAR-ALLOC | test_api_functional.py::test_alloc_need_enqueue_and_redirect_cancel_rules |
| S-ALLOC-WRITE | RAR-ALLOC | test_api_functional.py::test_alloc_write_is_visible_to_positive_and_negative_probes |
| S-NUKE-RESP | RAR-NUKE | test_api_functional.py::test_response_is_exact_one_cycle_pulse_without_ready_or_redirect_gate |
| S-NUKE-MATCH | RAR-NUKE | test_api_functional.py::test_nuke_match_requires_hash_age_and_released |
| S-NUKE-DC | RAR-NUKE | test_api_functional.py::test_invalid_response_payload_is_dont_care_between_valid_pulses |
| S-HASH-ENCODE | RAR-HASH | test_api_functional.py::test_hash_encode_ignores_low_offset_and_folds_high_bits |
| S-HASH-COLLISION | RAR-HASH | test_api_functional.py::test_hash_collision_matches_conservatively_while_other_hash_does_not |
| S-RELEASE-EXISTING | RAR-RELEASE | test_api_functional.py::test_release_marks_existing_record_at_second_following_cycle_and_sticks |
| S-AGE-ROB | RAR-AGE | test_api_functional.py::test_rob_age_requires_strictly_older_query_pointer |
| S-IDLE-HOLD | RAR-IDLE | test_api_functional.py::test_idle_cycles_hold_records_and_return_pipeline_outputs_to_zero |
| S-PERF-0 | RAR-PERF | test_api_functional.py::test_perf0_reports_fire_count_two_registers_later_with_high_bits_zero |
| S-PERF-1 | RAR-PERF | test_api_functional.py::test_perf1_reports_valid_nuke_count_two_registers_later_with_high_bits_zero |

### 新建入口模板（本阶段，占位显式失败）

| 场景 | 需求 | 测试入口（ut_project/tests/） | 占位状态 |
|---|---|---|---|
| S-RESET-WARMUP | RAR-RESET | test_scenario_templates.py::test_reset_warmup_first_query_after_idle_warmup | 未实现（assert False, Not implemented） |
| S-ALLOC-READY | RAR-ALLOC | test_scenario_templates.py::test_alloc_ready_three_lane_compacted_offsets_at_capacity_boundary | 未实现（assert False, Not implemented） |
| S-RELEASE-INIT | RAR-RELEASE | test_scenario_templates.py::test_release_init_window_and_nc_datavalid_initialization | 未实现（assert False, Not implemented） |
| S-AGE-LQ | RAR-AGE | test_scenario_templates.py::test_age_lq_120_entry_wraparound_need_enqueue_and_release | 未实现（assert False, Not implemented） |
| S-DRAIN-LDWBP | RAR-DRAIN | test_scenario_templates.py::test_drain_ldwbptr_advances_in_same_cycle_as_probe | 未实现（assert False, Not implemented） |
| S-DRAIN-REDIRECT | RAR-DRAIN | test_scenario_templates.py::test_drain_redirect_hits_inflight_record_and_blocks_same_rob_alloc | 未实现（assert False, Not implemented） |
| S-DRAIN-REUSE | RAR-DRAIN | test_scenario_templates.py::test_drain_reuse_reinitializes_slot_and_recovers_capacity | 未实现（assert False, Not implemented） |
| S-REVOKE-HIST | RAR-REVOKE | test_scenario_templates.py::test_revoke_hist_one_and_two_cycle_windows_cancel_accepted_slot | 未实现（assert False, Not implemented） |
| S-REVOKE-NOOP | RAR-REVOKE | test_scenario_templates.py::test_revoke_noop_no_history_recycled_duplicate_and_overlap | 未实现（assert False, Not implemented） |
| S-CAP-LQFULL | RAR-CAPACITY | test_scenario_templates.py::test_cap_lqfull_thresholds_90_91_and_ready_separation | 未实现（assert False, Not implemented） |
| S-CAP-READY | RAR-CAPACITY | test_scenario_templates.py::test_cap_ready_near_full_recycle_and_offset_boundaries | 未实现（assert False, Not implemented） |
| S-RACE-SAMECYCLE | RAR-RACE | test_scenario_templates.py::test_race_samecycle_old_snapshot_and_multi_cause_release | 未实现（assert False, Not implemented） |
| S-RACE-REUSE | RAR-RACE | test_scenario_templates.py::test_race_reuse_generation_init_resists_stale_release_pipeline | 未实现（assert False, Not implemented） |
| S-IDLE-WARMUP | RAR-IDLE | test_scenario_templates.py::test_idle_warmup_pipeline_zero_candidate_with_open_scope_gap | 未实现（assert False, Not implemented） |

### 关联核对方法

- 正向：验证规格的 27 个 active 场景逐一在已登记测试路径 `ut_project/tests` 中拥有 `@pytest.mark.scenario("<ID>")` 入口（13 implemented + 14 template），无遗漏。
- 反向：tests 中所有非 selftest 的 scenario 标记都指向验证规格中已声明的 active 场景 ID，无额外或拼写错误 ID；selftest 不携带 scenario 标记。
- 每个模板的 docstring 均给出合法刺激、独立预期（含推断/open 状态与残余）和完成条件；未把 collection、覆盖命中或占位失败当作 DUT 功能证据。
