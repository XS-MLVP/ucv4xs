
# LoadQueueUncache 静态候选审查

## 范围与输入

本阶段对照 `ut_project/docs/spec/design/LoadQueueUncache.md` 审阅 `UTProject(action="inspect")` 盘点的全部 24 份 RTL 输入（22 个 SystemVerilog 文件与 2 个 Scala 结构依据）。当前资料均为验证侧整理，行为要求 basis 为 inferred 或 open；以下候选只表示源码静态怀疑、合法触发条件与后续实验，不声称动态确认，也不制造 Bug 或波形占位。

## 逐源与待确认事项

已完成对每个文件的控制、状态、位宽、时序与并发路径审阅；来源路径与审阅要点见下方 typed YAML。观察精度三向核对（规格语义、源码读写者、生成端口）结果在后续章节单列。

```yaml
kind: static_review
dut: LoadQueueUncache
sources:
  - path: LoadQueueUncache/LoadQueueUncache.sv
    review: "顶层 7649 行生成件。核对端口（46-241）：无 io_req_*_ready 与 io_uncache_resp_ready，仅 io_uncache_req_ready；req 输入含 10 位异常向量与 rep_info_cause_0；gpaddr 64 位、vaddr 50 位、fullva 64 位、mask 16 位。核对排序（2061-2148）按 ROB flag/value/isFormer 计算 rank，同年龄同 isFormer 时 lane 0 先于 lane 1 先于 lane 2；s2_enqueue（1261-1344）过滤当前与上一拍 redirect、10 异常位、need_rep 与 cause_0、mmio/nc 属性；freelist 驱动（1345-1366）按压缩 offset 选 canAllocate/allocateSlot；MMIO 仲裁（1406、6568-6908）按 mmioSelect 最高索引选 bits/valid 但 mmioReq_ready 发给所有 mmioSelect entry；NC 仲裁与 pipelineReg 输入选择（6372-6562）；bypass 匹配与 s1/s2 寄存器（1423-2059、2645-2915）确认 128 位复制 data 与低索引优先；rollback（1824-1889、3496-3541）当前与前两拍 redirect 过滤；exceptionInfo（7087-7647）低索引优先单输出；reset 仅覆盖 io_rollback_valid_last_REG（3508-3541），顶层其余寄存器在 2248-3495 无 reset。候选见 S-MMIO-MULTI-1、S-SID-REUSE-1、S-EXC-MULTI-1、S-FILTER-WIN-1、S-FILTER-CAUSE-1、S-RESET-TOP-1、S-OBS-REQDATA-1。"
  - path: LoadQueueUncache/UncacheEntry.sv
    review: "entry 0 生成件（492 行）。状态机 s_idle/s_req/s_resp/s_wakeup/s_wait（200-210、254-282），flush 组合逻辑（207-210）在 s_resp 延迟到 resp 到达；needFlushReg（287）保持取消状态。req_valid/slaveAccept/slaveId 更新（252-253、327-330），slaveAck（180-181）仅按 req_valid、idResp.valid 与 mid==0 判定且无 slaveAccept 守卫。resp 捕获（212、331-332）用 resp_valid & ~respAccept，respAccept 清除条件（285-286）。nc/mmio wakeup 有效条件（215-217）仅排除 needFlushReg，未排除当前拍 needFlush；s_wait 的 ncOut/mmioOut valid（213-214）未受 needFlush/needFlushReg 门控。mask 导出（470）按 paddr[3] 选 16 位 mask 的高/低 8 位。entry 0 无 wakeup_ready 端口，状态转移按 valid 直接 fire（278），与 Arbiter16 对 in_0 恒许可一致。候选见 S-ID-STALE-1、S-REDIR-WAKE-1、S-REDIR-OUT-1、S-OBS-MASK-1。"
  - path: LoadQueueUncache/UncacheEntry_1.sv
    review: "entry 1 生成件。与 UncacheEntry.sv 同一状态机、位宽与时序模板；已核对 slaveAck（183）mid 常量为 7'h1，wakeup 状态转移（280）通过 io_mmioWakeup_ready/io_ncWakeup_ready 与 arbiter 握手（entry 0 为常量许可的等价展开），其余控制、resp、exception 与 mask 逻辑与 entry 0 一致。共享候选见 S-ID-STALE-1、S-REDIR-WAKE-1、S-REDIR-OUT-1、S-OBS-MASK-1，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_2.sv
    review: "entry 2 生成件。核对 slaveAck（183）mid 常量为 7'h2，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_3.sv
    review: "entry 3 生成件。核对 slaveAck（183）mid 常量为 7'h3，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_4.sv
    review: "entry 4 生成件。核对 slaveAck（183）mid 常量为 7'h4，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_5.sv
    review: "entry 5 生成件。核对 slaveAck（183）mid 常量为 7'h5，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_6.sv
    review: "entry 6 生成件。核对 slaveAck（183）mid 常量为 7'h6，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_7.sv
    review: "entry 7 生成件。核对 slaveAck（183）mid 常量为 7'h7，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_8.sv
    review: "entry 8 生成件。核对 slaveAck（183）mid 常量为 7'h8，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_9.sv
    review: "entry 9 生成件。核对 slaveAck（183）mid 常量为 7'h9，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_10.sv
    review: "entry 10 生成件。核对 slaveAck（183）mid 常量为 7'hA，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_11.sv
    review: "entry 11 生成件。核对 slaveAck（183）mid 常量为 7'hB，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_12.sv
    review: "entry 12 生成件。核对 slaveAck（183）mid 常量为 7'hC，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_13.sv
    review: "entry 13 生成件。核对 slaveAck（183）mid 常量为 7'hD，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_14.sv
    review: "entry 14 生成件。核对 slaveAck（183）mid 常量为 7'hE，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/UncacheEntry_15.sv
    review: "entry 15 生成件。核对 slaveAck（183）mid 常量为 7'hF，wakeup ready 门控（280）与 entry 1 一致；状态、位宽、时序与 entry 0 模板一致，无本实例新增候选。"
  - path: LoadQueueUncache/BitMapFreeList_3.sv
    review: "570 行生成件。窗口大小 6，reset 预分配 allocateWindow_0..5=0..5、reservedMask=16'h3F、windowCount=6（402-414）。核对 refill 选择（96-289）为 freeBitmap & ~reservedMask 的低 3 个不同槽，refillReq_0/1/2 按 windowCount 阈值限制不超过 6（290-292）；allocateSlot 回绕使用 head+offset 减 6 判定（69-95），canAllocate_0/1/2 分别为 >=1/>=2/>=3（566-568）；reservedMask 更新（462-519）按 allocateCount 0/1/2/3 清对应槽并置入 refill 槽；allocateCount 为 2 位可覆盖 3 路 PopCount。未发现独立候选；refill 与 allocate 同拍时已分配槽 reservedMask 仍为 1 不会被重复选入。"
  - path: LoadQueueUncache/Arbiter16_LqPtr.sv
    review: "166 行纯组合固定优先级仲裁器。io_out_valid 为 16 路 valid 或，输出 bits 从 0 到 15 依次选择首个 valid；io_in_1..15_ready 为更低索引全无效，in_0 无 ready 端口（恒许可）。与 spec 的 wakeup 低索引优先一致；entry 0 的 wakeup ready 因此被生成器常量化。无候选。"
  - path: LoadQueueUncache/FastArbiter_2.sv
    review: "337 行 8 路轮询仲裁器。pendingMask/rrGrantMask 仅在 io_out_ready & io_out_valid 时更新（228-245）；chosenOH 优先 rrGrantMask & pendingMask 中首个 valid，否则回退最低有效索引（197-226）；ready 为 chosenOH & out_ready（269-276）。pendingMask 只记录握手当拍其余 valid，新到达等待者由回退路径处理，未发现可证伪缺陷候选。"
  - path: LoadQueueUncache/TwoLevelRRArbiter_1.sv
    review: "499 行两级仲裁器。lowArb 接 in_0..7，highArb 接 in_8..15，selLow reset=0 初始偏好高组（247-252）；finalSelLow 为两组并存时按 selLow、否则选有效组（243-245）；握手后 selLow 切向另一有请求组（250-251）。输出 id 按实例槽位硬编码 7'h0..7'hF（284-464），未使用输入 bits_id；当前顶层 entry 的 id 恰等于槽位索引，未发现本层候选。"
  - path: LoadQueueUncache/PipelineRegModule.sv
    review: "161 行弹性寄存器。io_in_ready = ~pipeline_reg_valid | io_out_ready（80），io_out_valid 取 pipeline_reg_valid（148）；payload 在 in_ready & in_valid 时捕获（100-112）；valid 异步 reset 清 0（92-98），payload 寄存器无 reset 但被 valid 门控。顶层以 AddPipelineReg(..., false.B) 例化，无 flush 输入，与 spec 的 flush 接常量 false 一致；未发现独立候选。"
  - path: LoadQueueUncache/LoadQueueUncache.scala
    review: "630 行 Chisel 结构依据。核对排序 HwSort 与 isBeforeSlot（343-347）、s2_valid 仅检查当前与上一拍 redirect（355-359）、s2_need_replay 使用 rep_info.need_rep && !mmioOrNc（360-366）、freelist 压缩 offset（368-377）、MMIO/NC 仲裁与多 mmioSelect 覆盖赋值（390-451）、AddPipelineReg flush=false（454）、wakeup arbiter（457-466）、exceptionInfo 低索引 ParallelPriorityMux（468-481）、bypass s1/s2（492-550）、rollback 当前/前两拍 redirect（576-606）。另见 ncOutValidVecRem 与 NC_WB_MOD（387、395-396）计算后未使用，matchedAddrOffset（499、530）未用于输出，属未消费逻辑观察。候选见 S-MMIO-MULTI-1、S-FILTER-WIN-1、S-FILTER-CAUSE-1、S-EXC-MULTI-1、S-OBS-EXC-FIELDS-1。"
  - path: LoadQueueUncache/LoadQueue.scala
    review: "363 行父块结构依据。uncacheBuffer 实例化于 236，连接 redirect/bypass/rob/uncache/exceptionInfo（271-276）；req 生产者以 ldin.valid && ldinBits.rep_info.mmioOrNc 驱动 buff.valid（278-283），说明系统级合法输入均已带 mmioOrNc；uncache.resp.ready 在父块置 true（285）；rollback 接到 nack_rollback(0)（288）；mmioWakeup/ncWakeup 送往 loadQueueReplay（328-329）。无本文件独立候选；用于核对 S-FILTER-CAUSE-1 的生产可达性与 S-SID-REUSE-1 的外部代理责任边界。"
candidates:
- id: S-MMIO-MULTI-1
  source: LoadQueueUncache/LoadQueueUncache.sv
  line: 1406
  hypothesis: 多个 entry 同时 mmioSelect 为高时，pipelineReg 的 valid/bits 按最高索引 mmioSelect entry 选择（6568-6908），但 mmioReq_ready = mmioSelect
    & pipeline_in_ready 会驱动所有 mmioSelect entry 的 io_uncache_req_ready（如 3858）。较低索引且 valid 的 MMIO entry 可在其 bits 未被送入 pipelineReg
    的情况下观测到 valid&&ready，从 s_req 错误进入 s_resp 并等待永不到达的响应；较高索引非 s_req 的 MMIO entry 甚至可使 pipeline valid=0 而 ready=1。
  status: unconfirmed
  evidence: 当前 RTL 的静态路径仍存在：LoadQueueUncache.sv:1406 的 mmioReq_ready 同时驱动各 mmioSelect entry 的 ready（3858 等），6568-6908 只选最高索引
    mmioSelect 的 valid/bits，6372-6562 的 NC 仲裁在 mmioSelect 下禁止 NC。本轮未做双 MMIO 定向运行；当前签名全量 results/20261225T183317Z-d65b2d20
    的 tests/test_scenario_templates.py::test_arb_mmio_select_block 仅覆盖单个活动 MMIO 阻塞 NC，不能区分多 selector 并发。规范 ARB-MMIO-MULTI（verification/LoadQueueUncache.md:577-584，矩阵
    :201-204）仍为 deferred，历史 LQU-MMIO-IF-001 的合法 ROB 可达性与多 MMIO 优先级未由设计负责人确认；无 confirmed requirement，不能标 rtl。缺失：合法双 MMIO 可达性/优先级合同与独立完成义务。下一实验：负责人确认合法域后，用受控双
    MMIO interface-boundary 观察两 entry 的 s_req/ready、总线 payload 身份与后续响应消费；若进入正常功能域再建立独立账本比较，不将非法 pending 序列冒充正常流量。
- id: S-SID-REUSE-1
  source: LoadQueueUncache/LoadQueueUncache.sv
  line: 3873
  hypothesis: resp 按 slaveId_valid & slaveId_bits == io_uncache_resp_bits_id 广播给所有匹配 entry（3872-3874 等 16 处）。外部代理在旧 entry
    完成 response 但尚未被 bypass 消费时重用同一 SID 并返回新 response，新数据/错误会覆盖旧 entry 的 uncacheData/nderr/derr，破坏旧消费结果。
  status: ruled-out
  evidence: 针对“新同号 SID 覆写旧 entry 数据/错误”原假设，当前 RTL 有具体反证：UncacheEntry.sv:212 的 _GEN_8 = io_uncache_resp_valid & ~respAccept，331-332
    仅在 _GEN_8 捕获 uncacheData，283-284 仅在 _GEN_8 更新 nderr/derr；285-286 的首个 resp 后 respAccept 保持 1，直到 _GEN_7=needFlush|writeback（206）才清除。旧
    entry 在 s_wakeup/s_wait 保持返回数据期间 respAccept=1，因此后续同 SID 广播到达时不会重写旧数据/错误；writeback 或 flush 后 req_valid/slaveAccept 同步清除（252-255），旧
    entry 不再保留数据。UncacheEntry_1..15.sv 同构（如 UncacheEntry_1.sv:214,286-289）。当前签名全量 results/20261225T183317Z-d65b2d20 中 tests/test_basic_api.py::test_basic_api_sid_reuse_after_completion
    与 test_basic_api_shared_sid_merge_and_out_of_order 均 PASS，覆盖正常完成后的重用与共享 SID 合并；重叠重用因 REUSE-OVERLAP 合同 open 未做原生定向运行。适用范围仅否定旧
    data/error 覆盖假设，不泛化取消/flush 后回包或其它 SID 边界；LQU-REUSE 上游合同仍 open。
- id: S-ID-STALE-1
  source: LoadQueueUncache/UncacheEntry.sv
  line: 181
  hypothesis: slaveAck 仅由 req_valid、idResp.valid 与 mid==entryIndex 决定，无事务代次/epoch 且无 !slaveAccept 守卫；entry 被 redirect flush
    后重新分配给新请求时，旧事务延迟到达的 idResp（相同 mid）会把旧 sid 绑定到新 entry，或重复 idResp 覆盖 slaveId，使后续 resp 路由错误。
  status: out-of-domain
  evidence: 合法外部代理对每个已发请求只返回一次 idResp/resp（重复或无对应事务 response 已在 verification/LoadQueueUncache.md:241-244 的 ID-PROTOCOL-DUP
    标为 out-of-domain，承接方为外部 uncache 代理协议层）。结合当前 RTL：UncacheEntry.sv:207-210,271-274 表明已发请求处于 s_resp(state2) 时 redirect 采用延迟
    flush，仅在 io_uncache_resp_valid 到达时释放；释放同时 252-255 清除 req_valid/slaveAccept，因此合法 idResp-before-resp 顺序下旧 entry 不会在响应前被重新分配。s_req(state1)
    被 redirect 取消时请求尚未被总线接受（state1 才等待 req_ready，267-272），合法代理不会为该未接受请求返回 idResp。故本假设所需的“旧事务延迟/重复 idResp 命中已重用 entry”属于外部代理协议违规，不在当前层合法输入域；承接方为外部
    uncache 代理协议层。若设计负责人对 LQU-FLUSH/取消回包（ID-RESP-CANCELLED）给出不同合同，需重开该场景并按独立账本复核。本层不声称系统已排除该协议风险。
- id: S-REDIR-WAKE-1
  source: LoadQueueUncache/UncacheEntry.sv
  line: 216
  hypothesis: s_wakeup 状态下 ncWakeup/mmioWakeup valid 只排除 needFlushReg，不排除当前拍 needFlush（216-217）。当 redirect 命中处于 s_wakeup 的
    entry 时，同拍仍可能向 LDU 输出 wakeup，同时状态机在 276-277 转为 idle 并 flush，导致已取消请求出现可见 wakeup。
  status: unconfirmed
  evidence: 当前 RTL 静态路径仍为：UncacheEntry.sv:187-194 生成 needFlush，215-217 的 wakeup valid 仅用 uncacheState==3 与 ~needFlushReg 门控、未用
    needFlush，275-280 在 s_wakeup 收到 needFlush|needFlushReg 时转 idle。当前签名全量 results/20261225T183317Z-d65b2d20 的 tests/test_scenario_templates.py::test_wake_mmio_multi
    与 test_wake_nc_multi 只覆盖无取消的多 entry 唤醒（PASS），不覆盖 redirect 同拍，不能区分本假设。verification/LoadQueueUncache.md:258-261,694-700
    将 WAKE-CANCEL-VISIBILITY 列为 gap，LQU-WAKE/LQU-FLUSH 对取消同拍可见性未定义；无 confirmed independent requirement。缺失：设计负责人对取消同拍可见性/抑制规则及
    redirect 生效沿的确认，以及独立取消模型。下一实验：取得合同后构造 entry 完成响应进入 s_wakeup 的同拍施加覆盖该 entry robIdx 的 redirect，记录 wakeup valid、lqIdx、下一拍
    state/req_valid 与后续 bypass/exception，与独立取消模型比较并保留 WaveInfo 窗口；确认前不判 PASS/FAIL。
- id: S-REDIR-OUT-1
  source: LoadQueueUncache/UncacheEntry.sv
  line: 213
  hypothesis: s_wait 状态下 ncOut/mmioOut valid 为 req_nc 或 ~req_nc 与 state==s_wait 的组合，不受 needFlush 或 needFlushReg 门控（213-214）。redirect
    命中 s_wait entry 的同一拍，若 bypass 也命中同一 lqIdx，writeback 会与 flush 同时发生，已取消数据可能被消费并产生 s2 响应/异常脉冲。
  status: unconfirmed
  evidence: 当前 RTL 静态路径仍为：UncacheEntry.sv:213-214 的 ncOut/mmioOut valid 仅由 req_nc/~req_nc 与 state==s_wait(3'h4) 组成，178-179
    writeback 取自 Out ready&valid，206/281-282 的 s_wait flush 条件为 needFlush|writeback，未明确同拍优先级。当前签名全量 results/20261225T183317Z-d65b2d20
    的 tests/test_scenario_templates.py::test_pipe_redirect_keep_nc 与 test_pipe_redirect_keep_mmio PASS 只验证 s_resp 中 redirect
    不删除已捕获总线请求，不覆盖 s_wait 同拍 redirect+bypass 消费，不能区分本假设。verification/LoadQueueUncache.md:306-313,793-801 将 FLUSH-STAGES 及取消/writeback
    边界列为 gap（LQU-FLUSH open）；无 confirmed 取消优先级要求。缺失：redirect 与 bypass/writeback 同拍优先级合同及独立取消模型。下一实验：合同确认后令 entry 在 s_wait
    且已回包，同拍施加匹配 redirect 与匹配 bypass s0Req，采集 Out valid/writeback、s1/s2 valid、exceptionInfo valid、entry 释放与后续状态，用独立取消模型比较并保留
    WaveInfo 窗口。
- id: S-EXC-MULTI-1
  source: LoadQueueUncache/LoadQueueUncache.sv
  line: 7087
  hypothesis: 每个 entry 的 exception 是单拍脉冲（UncacheEntry.sv 333 RegNext(writeback)），顶层只按低索引优先输出一个有效 entry（7087-7647）且无缓冲。若同拍多个
    entry 完成数据消费（例如 3 路 bypass 同时命中不同 entry），未获选 entry 的异常脉冲永久丢失，与每个被消费 load 的异常均需上报的预期冲突。
  status: unconfirmed
  evidence: 当前 RTL 静态路径仍为：UncacheEntry.sv:333 的 io_exception_valid_REG <= writeback 为单拍脉冲，LoadQueueUncache.sv:7087-7103 的
    valid 为各 entry 或，7104-7647 按低索引优先单输出。已有原生证据：当前签名全量 results/20261225T183317Z-d65b2d20 的 tests/test_scenario_templates.py::test_exc_multi_priority
    为 PASS，观测 2/3 entry 同拍消费仅输出一个最低索引 exceptionInfo，且未获选 entry 在有界观察窗口内无后续补报（测试残留）。缺失：verification/LoadQueueUncache.md:43（EXC-MULTI-PRIORITY
    未获选信息无后续补报义务确认）与 :783-784（EXC-TIMING 高索引未获选信息后续去向未定义、承接方设计负责人），父块/ExceptionInfoGen 的完成义务未提供；没有 confirmed requirement 表明未获选异常必须补报，也没有独立依据表明丢失可接受，故不标
    rtl/ruled-out，保留 unconfirmed。下一实验：取得父块 ExceptionInfoGen/MemBlock 对同拍多消费异常完成与补报的合同后，再决定是否需增加跨拍补报或系统边界用例；当前已有全量覆盖低索引优先正例。
- id: S-FILTER-WIN-1
  source: LoadQueueUncache/LoadQueueUncache.sv
  line: 1270
  hypothesis: s2_enqueue 的 redirect 过滤只检查 s2 当拍 io_redirect 与上一拍 s2_valid_REG_1（1263-1276），而设计文档 §6 与 LQU-FILTER 提及两拍 redirect
    窗口；若预期窗口包含输入拍之前第二拍，则该拍 redirect 命中的请求仍可能被分配 entry。
  status: unconfirmed
  evidence: 当前 RTL 静态行为：LoadQueueUncache.sv:1261-1276 的 s2_enqueue 比较 io_redirect_valid（s2 分配拍）与 s2_valid_REG_1（2627-2632
    在请求进入 s2 前一拍捕获的 io_redirect），即分配拍与上一拍两个采样；未保留请求输入拍之前的更早 redirect 历史。已有原生证据：results/20261225T183317Z-d65b2d20 的 tests/test_scenario_templates.py::test_filter_redirect_now
    PASS，但只覆盖当前拍 redirect 覆盖与不覆盖对照，不扫描 N-1/N-2。verification/LoadQueueUncache.md:116-119,395-410 将 FILTER-REDIRECT-WINDOW 列为
    gap（§2 当前/上一拍与 §6 两拍窗口来源差异），设计负责人尚未确认窗口定义；不能仅由 RTL 选择表达式确定要求的窗口长度。缺失：设计负责人对 redirect 过滤窗口（是否包含输入拍前第二拍/分配拍前再一拍）的独立确认。下一实验：合同确认后，在拍
    N 提交合法请求，分别在 N-1/N-2 施加覆盖其 robIdx 的 redirect 并在 N 撤回，扫描 entry/总线输出并与独立过滤谓词比较；若确认窗口仅为分配拍当前+上一拍，再关闭为 ruled-out。
- id: S-FILTER-CAUSE-1
  source: LoadQueueUncache/LoadQueueUncache.sv
  line: 1287
  hypothesis: s2_enqueue 的 replay 过滤实现为 need_rep && !cause_0（1287 等 3 路），输入仅导出单比特 rep_info_cause_0；设计文档写 need_rep 且非 C_UNCACHE
    原因。若 LqWriteBundle 的 cause 编码或多 bit cause 不等价于 cause_0 语义（或合法输入可呈 need_rep=1 且 cause_0=0 同时带 mmio/nc），过滤准入集合会与独立过滤规则不同。
  status: unconfirmed
  evidence: 当前 RTL 静态行为：LoadQueueUncache.sv:1287,1315,1343 三路均过滤 s2_req_*_rep_info_need_rep & ~s2_req_*_rep_info_cause_0；输入端口仅导出
    rep_info_need_rep 与 rep_info_cause_0（如 :88-89）。已有原生证据：results/20261225T183317Z-d65b2d20 的 tests/test_scenario_templates.py::test_filter_needrep
    PASS，覆盖 (need_rep,cause_0)=00/01/10/11 四组合的准入/过滤推断；但该预期来自 inferred predicate，不能证明 cause_0 与 C_UNCACHE 编码等价。输入闭包与工作区均无
    LqWriteBundle/RepInfo cause 多 bit 定义，父块 LoadQueue.scala:278-283 仅证明系统级 producer 用 mmioOrNc 门控，未定义 cause_0 与 C_UNCACHE
    关系。缺失：独立 LqWriteBundle/RepInfo cause 编码合同（cause_0 是否等价非 C_UNCACHE）与合法组合域。下一实验：取得编码合同后扩展枚举全部 cause/mmioOrNc 组合并与独立过滤谓词比较；当前保持
    unconfirmed，不计为已验证过滤语义。
- id: S-RESET-TOP-1
  source: LoadQueueUncache/LoadQueueUncache.sv
  line: 2248
  hypothesis: 顶层大部分保存状态位于无 reset 的 always @(posedge clock)（2248-3495），包括 s2_valid_REG、s2_req、bypass s1RespValid/s2RespValid
    与数据、lastCycle/lastLastCycleRedirect；只有 io_rollback_valid_last_REG 有异步 reset（3508-3541）。短复位或复位前在途 bypass 可在复位释放后留下 s2RespValid
    脉冲或过期 redirect 历史，与 spec LQU-RESET 清空总线/bypass/rollback 在途义务的要求不一致。
  status: unconfirmed
  evidence: 当前 RTL 静态行为确认：LoadQueueUncache.sv:2248-3495 的 always @(posedge clock) 无 reset，覆盖 s2_req/s2_valid_REG 与 2627-2632、2916-3474
    的 bypass/redirect 历史寄存器；仅 3508-3541 的 always @(posedge clock or posedge reset) 复位 io_rollback_valid_last_REG。已有全量 results/20261225T183317Z-d65b2d20（69
    PASS）只含各 fixture 初始 reset，没有在途（s1RespValid=1 或 redirect 历史非空）复位场景，不能区分本假设。verification/LoadQueueUncache.md:298-305,785-792
    的 RESET-INFLIGHT 为 gap/deferred：复位有效沿、同步/异步属性及各在途 entry/总线/bypass/rollback 终态未定义（LQU-RESET open）。缺失：设计负责人复位合同（有效沿、属性、终态、输出无效要求）。下一实验：取得合同后，在
    s1RespValid=1（bypass 命中后一拍）施加 1 拍复位并释放，观察 s2RespValid/数据/后续输出；另在 redirect 历史非空时复位后再触发 rollback，核对过期过滤与身份残留，并保留 WaveInfo
    窗口。
- id: S-OBS-MASK-1
  source: LoadQueueUncache/UncacheEntry.sv
  line: 470
  hypothesis: 16 位请求 mask 仅按 paddr[3] 选择 req_mask[15:8] 或 req_mask[7:0] 导出为 8 位 io_uncache_req_bits_mask（470；各 entry 变体同构），其余
    8 位与 paddr[2:0] 信息被丢弃。若合法 LDU 请求的 mask 位分布在另一半或需按地址低位移位，总线 mask 会错误。
  status: unconfirmed
  evidence: '当前 RTL 静态行为确认：UncacheEntry.sv:470（及 _1..15 同构）assign io_uncache_req_bits_mask = req_paddr[3] ? req_mask[15:8]
    : req_mask[7:0]；顶层输入 io_req_*_bits_mask 为 16 位（如 :82）而总线 io_uncache_req_bits_mask 为 8 位（:169）。checker.py:234-243 明确将 bits_mask
    列为 ORACLE_UNVERIFIED_FIELDS，当前全量 results/20261225T183317Z-d65b2d20 不对 mask 建独立预期，无法证明/反证映射正确性。verification/LoadQueueUncache.md:197-200,569-576
    的 ARB-MASK-MAP 为 deferred（LDU 16→8 mask 映射未定义、承接方设计负责人）；无 confirmed requirement。缺失：LDU mask 编码/位选择合同。下一实验：取得合同后对 paddr[3]=0/1、paddr[2:0]
    非零偏移与跨半区 16 位 mask 逐 bit 扫描，与独立预期比较并记录握手 payload；确认前不将 RTL 选择表达式当 oracle。'
- id: S-OBS-EXC-FIELDS-1
  source: LoadQueueUncache/LoadQueueUncache.scala
  line: 477
  hypothesis: Scala 对 exceptionInfo 赋值的 vaNeedExt=true、uopIdx=0、vl=0、vstart=0（477-481）在生成顶层端口清单（223-240）中完全缺失，同时 MemExceptionInfo
    的其余常量/元信息字段也被裁剪；若下游 ExceptionInfoGen 依赖 vaNeedExt 或向量元信息，则本层导出接口无法提供其语义值。
  status: out-of-domain
  evidence: 源码事实：LoadQueueUncache.scala:477-481 在 exceptionInfo 上赋 vaNeedExt/uopIdx/vl/vstart，顶层端口 LoadQueueUncache.sv:223-240
    未导出这些字段；design__load-queue-uncache.md:20 列出的本层 exceptionInfo 导出为 ROB/10 异常位/vaddr/gpaddr/isHyper/isForVSnonLeafPTE，不含上述向量元信息字段。verification__plan.md:66-72
    表明 ExceptionInfoGen 是相邻 MemBlock 子块、不在 LsqWrapper/本层内，其中明确“ExceptionInfoGen、LsqEnqCtrl 虽在 mem/lsqueue/ 源目录定义，却不是 LsqWrapper
    的子模块；前者留给 MemBlock 异常汇聚专项”。因此“下游是否需要 vaNeedExt/uopIdx/vl/vstart 并由本层导出”属于父块 MemBlock/ExceptionInfoGen 的接口合同范围，当前层不负责，承接方为
    MemBlock/ExceptionInfoGen 消费者与 Chisel 顶层端口生成责任方。当前层不声称系统已排除：若设计负责人确认本层必须导出这些字段，应重开为接口缺口并补 requirement 与比较。
- id: S-OBS-REQDATA-1
  source: LoadQueueUncache/LoadQueueUncache.sv
  line: 6773
  hypothesis: pipelineReg 输入数据固定为 64'h0（6773），uncache.req.bits.cmd 固定为 5'h0（6704），与 Chisel 侧 data DontCare、cmd M_XRD 对应；若下游
    uncache 代理需要真实 store 数据或非零 cmd 语义，本层无法提供且请求内容可能不符合消费者预期。
  status: out-of-domain
  evidence: 源码事实：LoadQueueUncache.sv:6704 固定 io_in_bits_cmd=5'h0，:6773 固定 io_in_bits_data=64'h0；design__load-queue-uncache.md:10
    说明当前 cmd 固定 M_XRD=0，data 端口由原始生成件接 0 但源语义为读请求 don't-care，不将其当作有效 store 数据；LoadQueue.scala:278-283 显示本层 req 仅由 io.ldu.ldin（load
    路径）驱动，本 DUT 不含 store 数据生产者。下游 uncache 代理对 cmd/data 的消费与服务合同（如上游 Uncache.scala/Store 路径）不在工作区输入闭包内，也不属于 LoadQueueUncache
    层的 load-only 责任；verification/LoadQueueUncache.md:45 仅列 OBS-REQDATA 为 gap（消费者需求），design 规格 :229-236 记 next_action 确认消费者是否需要。故该消费者需求超出本层责任域，承接方为外部
    uncache 代理/上游消费者合同责任方。当前层不声称系统已排除：若消费者需要非零 cmd 或真实 data，应重开并建立独立 requirement 后比较。
```

## 观察精度三向核对

| 项 | 规格/源码语义 | 源码读写者 | 生成端口实际 | 判断与关闭条件 |
|---|---|---|---|---|
| 输入背压 ready | 规格 LQU-OBS-READY 记录无 req/resp ready 端口 | LoadQueueUncache.scala 349-351 将 io.req.ready 置 true；顶层 resp.ready 赋值被生成器常量化 | LoadQueueUncache.sv 仅 io_uncache_req_ready（160）；无 io_req_*_ready 与 io_uncache_resp_ready | open；需上游接口合同确认是否要求背压 |
| exceptionInfo.gpaddr | 设计整理文档称 50 位截断 | 顶层 7584-7615 取 entry 64 位 gpaddr | io_exceptionInfo_bits_gpaddr 为 64 位（239） | open；保留文档与端口冲突，需设计负责人确认位宽/截断合同 |
| exceptionInfo 常量元信息 | Scala 赋 vaNeedExt=true、uopIdx/vl/vstart=0（477-481） | 仅在本层赋值，无输出端口 | 生成端口 223-240 不含这些字段 | 未证明；见 S-OBS-EXC-FIELDS-1，需下游消费者合同 |
| uncache.req.data/cmd | Chisel DontCare/M_XRD；生成件常量 0 | 顶层 6704、6773 固定常量 | io_uncache_req_bits_data 64 位、cmd 5 位 | open；见 S-OBS-REQDATA-1，不当作有效 store 数据 |
| req mask 宽度 | 输入 mask 16 位，总线 mask 8 位 | UncacheEntry.sv 470 按 paddr[3] 选半区 | 输入 16 位（82 等）、输出 8 位（169） | 未证明；见 S-OBS-MASK-1，需 LDU mask 编码合同 |
| wakeup 握手 | 输出为 valid-only LqPtr | entry 0 无 ready 端口（恒许可），entry 1..15 接 Arbiter16 ready | 顶层 io_mmioWakeup/ncWakeup 仅 valid 与 bits | 已证明生成端口行为与固定优先级仲裁一致；取消同拍可见性仍见 S-REDIR-WAKE-1 |

## 阶段 16 静态候选动态复核记录

本轮以当前签名全量 `results/20261225T183317Z-d65b2d20`（69 PASS、0 FAIL）为已有原生原件，未覆盖任何旧结果；未新增或修改测试、未新建定向运行，亦未声称执行过新的动态实验。复核结论：8 项 `unconfirmed`（S-MMIO-MULTI-1、S-REDIR-WAKE-1、S-REDIR-OUT-1、S-EXC-MULTI-1、S-FILTER-WIN-1、S-FILTER-CAUSE-1、S-RESET-TOP-1、S-OBS-MASK-1）、1 项 `ruled-out`（S-SID-REUSE-1）、3 项 `out-of-domain`（S-ID-STALE-1、S-OBS-EXC-FIELDS-1、S-OBS-REQDATA-1），无 `rtl` 项。设计规格 18 条 requirement 仍全部为 inferred/open，没有 confirmed requirement，且当前签名全量没有对应失败节点，因此本轮不生成 rtl 标签，也不调用 WaveInfo 伪造波形证据。

已有全量中可直接引用的相关节点均为 PASS：`tests/test_scenario_templates.py::test_arb_mmio_select_block`（单 MMIO 阻塞 NC，不区分多 MMIO selector 并发）、`test_filter_needrep`（need_rep/cause_0 四组合，推断谓词）、`test_filter_redirect_now`（当前拍 redirect，不覆盖 N-1/N-2 窗口）、`test_exc_multi_priority`（2/3 entry 同拍消费低索引优先且未获选未补报）、`tests/test_basic_api.py::test_basic_api_sid_reuse_after_completion` 与 `test_basic_api_shared_sid_merge_and_out_of_order`（正常完成重用与共享 SID 合并）、`test_wake_mmio_multi` / `test_wake_nc_multi`、`test_pipe_redirect_keep_nc` / `test_pipe_redirect_keep_mmio`。这些原件支持的观察范围已分别写入候选 `evidence`，不把未运行场景写为通过。

逐项要点：S-SID-REUSE-1 的原假设（新同号 SID 响应覆写旧 entry data/error）由当前 RTL 的 `respAccept` 捕获门控（UncacheEntry.sv:212、283-286、331-332 及 15 个同构 entry）直接反证，故记 `ruled-out`，但仅限该覆写假设，重叠重用的上游 SID 合同仍 open；S-ID-STALE-1 需要重复/无对应事务的 idResp，且当前 s_resp 延迟 flush 使合法 idResp-before-resp 流程不会命中已重用 entry，按外部代理协议域记 `out-of-domain`；S-OBS-EXC-FIELDS-1 与 S-OBS-REQDATA-1 的消费者分别属于 MemBlock/ExceptionInfoGen 与外部 uncache 代理/load-only 边界，按承接域记 `out-of-domain`，不声称系统已排除。其余 8 项保留 `unconfirmed`，缺失证据与下一实验已逐项写入候选。

## 后续实验

1. 向设计负责人/上游补齐独立合同：复位有效沿与在途终态（S-RESET-TOP-1、LQU-RESET）、redirect 过滤窗口（S-FILTER-WIN-1）、取消同拍 wakeup/Out 可见性与 writeback 优先级（S-REDIR-WAKE-1、S-REDIR-OUT-1、LQU-FLUSH）、LqWriteBundle/RepInfo cause 编码（S-FILTER-CAUSE-1）、多 MMIO selector 合法可达性与优先级（S-MMIO-MULTI-1、LQU-MMIO-IF-001）、16→8 位 mask 映射（S-OBS-MASK-1）、未获选异常完成/补报义务（S-EXC-MULTI-1、父块 ExceptionInfoGen/MemBlock）；SID 重叠重用需补齐上游 Uncache.scala 合同后再决定是否新增独立运行。
2. 合同确认后仅对能区分假设的条目安排定向 RunToffee（精确 targets）与独立账本；若出现真实失败节点，先核实 confirmed requirement 与原波形窗口再决定 classification，不使用标签或评语替代证据。
3. 对每个观察精度缺口继续保留来源路径与行号，不按现有端口缩小要求，也不以端口现状单独关闭缺口；out-of-domain 项明确承接方但不声称系统已排除。
