
# Sbuffer 验证规格

## 1. 范围、依据与接口角色

本验证规格依据 `ut_project/docs/spec/design/Sbuffer.md`（6 个 FG、21 条 FC、21 个 CK）规划必测场景与结果矩阵。本阶段只声明待执行的硬件事务条件、独立判据与完成义务，不填写尚未执行的 PASS/FAIL。当前资料模式为 `derive`，工程未登记独立规格文件；所有要求及其 oracle 依据保持 `inferred`（`FC-RESET-02` 为 `open`），须在取得签核的 StoreQueue、DCache、Load、MemBlock 与 CSR 合同后复核，不能因场景登记而转为 confirmed。

本层位于 StoreQueue 与 DCache 之间。UT 代驱上游只承担接口角色：作为 store 生产方在 `clock` 上升沿驱动 `in.req[0/1].valid` 与 payload；作为 DCache 响应方驱动 `dcache.req.ready`、`dcache.main_pipe_hit_resp.valid/bits.id` 与 `dcache.replay_resp.valid/bits.id`；作为 Load 管线接口驱动 3 路 `forward[i].s0Req/s1Req/s1Kill`；作为父块驱动 `sqempty`、`mshr_store_empty`、`flush.valid/isCmo`、`csrCtrl.sbufferTimeout`、`force_write` 与异步 `reset`。这些驱动不代表父块、DCache、Load 或 StoreQueue 已通过验证；本层只观察 `Sbuffer` 自身端口。

每个场景的 expected 来自独立按行/lane/字节模型（仅由端口接受历史与配置推出，不读取 DUT 内部状态、内部槽号或 PLRU）以及接口信号的独立时序与协议合同；不把 PLRU 槽序或内部行索引写成固定预期。观察点只在真实端口采样，时序基准为 `clock` 上升沿；异步高有效 `reset` 立即生效。

## 2. 行为族 × 结果域划分

| 行为族 | 正常完成 | 背压/冲突 | 释放/重放 | 告警/排空 | 复位/取消 |
|---|---|---|---|---|---|
| FG-ENQ | S-ENQ-01、S-ENQ-02、S-ENQ-04 | S-ENQ-03、S-ENQ-05、S-ENQ-07 | S-ENQ-02（同 ptag inflight 不 merge） | S-ENQ-06 | S-ENQ-04 非零 wline 出域（S-ENQ-04-NZ） |
| FG-WRITE | S-WR-01、S-WR-02 | S-WR-04、S-WR-03 | S-WR-03 | S-WR-01（drain/replace 原因） | — |
| FG-RESP | S-RSP-01 | S-RSP-01（同拍 s0 竞争） | S-RSP-01、S-RSP-02 | S-RSP-02 重放窗口 gap | — |
| FG-FLUSH | S-FL-01、S-FL-02、S-FL-03、S-FL-04 | S-FL-04（背压） | S-FL-02、S-FL-03 | S-FL-03、S-FL-02 | S-FL-01（复位值） |
| FG-FWD | S-FWD-01 | S-FWD-01（无命中/多行前提 gap） | — | S-FWD-02 | — |
| FG-RESET | S-RST-01 | — | — | — | S-RST-01、S-RST-02-LOCAL，父块义务 gap（S-RST-02-OWNER） |

## 3. 区分性场景与错误可见差异

| 关键规则 | 可能错误的实现 | 可区分的合法硬件样本 | 可观察差异 |
|---|---|---|---|
| 端口 1 ready 依赖 | 端口 1 独立 ready | 端口 0 因满容量/merge 不可接受而 ready=0，同时端口 1 valid=1 | `in.req[1].ready` 在 `in.req[0].ready=0` 时应为 0；错误实现会单独接受端口 1，模型多出一笔行写入 |
| merge/insert 与 inflight | 与 inflight 同行 merge 或重复分配 | 先写出并保持 ptag P inflight，再发送同 ptag 新 store | 旧行数据/在途顺序与模型行集不同；新 store 是否写入旧行或新行由 forward 与后续 `dcache.req` 区分 |
| 同拍双端口重叠优先级 | 端口 0 覆盖端口 1 | 同拍两路同 ptag、同 lane、重叠字节但不同 data | `forward` 与 `dcache.req` 重叠字节必须等于端口 1 值，未覆盖字节保留原值 |
| lane 与字节映射 | 用错 addr[5:4] 或把 addr[3:0] 当偏移 | 固定行标签，遍历 4 个 lane、不同 `mask`/addr[3:0] | forward 的 16B lane mask/data 与 `dcache.req` 对应 lane 字节不一致 |
| 满容量与 sbFull | 满时误阻塞 merge 或 sbFull 组合直通 | 16 个不同 ptag 填满后尝试 merge 与第 17 个 insert | merge 应仍接受（ready=1），新 insert ready=0；`sbFull` 与 16 行状态相差一拍可见 |
| 跨虚标签 merge 触发 drain | 保留新 vtag、不阻塞入队或不 drain | 同 ptag 先写 vtag A，再以 vtag B merge 同一活跃行 | 随后 `in.req` ready 阻塞、写出 `vaddr` 保留原 vtag A 且数据含 B 字节 |
| 写出优先级 | 容量替换抢占 replay timeout 或 drain | 同拍构造 replay timeout、need_drain 与 coh timeout/eviction 候选 | 被选中写出的行集合与后续可观察 payload/顺序不同；不依赖槽号 |
| 同块 inflight 串行 | 同 ptag 第二条请求在 hit_resp 前发出 | 旧行 P 写请求已接受且未 hit_resp，同 ptag 新行已接受 | 同 ptag 第二笔 `dcache.req` 提前出现即可观察，hit_resp 后才应出现 |
| 背压与冲突窗口 | ready=0 时 payload 漂移或用未更新数据 | 多拍 ready=0；在行写请求与新写入冲突窗口内释放 ready | 背压期间 valid/payload/id 稳定性及 fire 时字节是否包含全部已接受写入 |
| hit_resp 释放与清 mask | mask 未清或释放错行 | 写请求接受后返回该行 hit_resp，随后 forward 与再次分配 | 旧行 forwardMask 非 0、旧行仍被写请求或旧字节残留即可观察 |
| replay 重发与窗口 | 立即重发、不发或再次 replay 不重置计数 | 写请求接受后 replay_resp；等待中再次 replay_resp；随后 hit_resp | `dcache.req` 重发拍号、payload 一致性及第二次 replay 后窗口重置可区分 |
| 两级 empty 与寄存延迟 | 组合直通 empty 或 sqempty 影响 sbempty | 逐拍改变行占用、`in.req.valid`、`mshr_store_empty`、`sqempty` | `sbempty/flush.empty/sbFull` 相对条件延迟一拍；sqempty 只改变 `flush.empty` |
| CMO 与普通 flush 完成 | CMO 仍等待 sqempty 或普通 flush 忽略 sqempty | 同条件下分别置 `flush.isCmo=1/0` 并扫 sqempty=0/1 | 完成返回时机与 `flush.empty`/ready 恢复拍不同 |
| uarch drain 完成条件 | 等待 MSHR/SQ 空才退出 | drain 中保持 `mshr_store_empty=0` 或 `sqempty=0` | 仅行集清空后是否恢复接受可区分 |
| 容量替换阈值与 force_write | 阈值错误或 force_write 无效 | ActiveCount 在 8/9/15/16 附近扫描，分别 force_write=0/1 | eviction 写请求首次出现时的活跃行计数不同 |
| forward 时序与 lane | 延迟错误或未按 addr[5:4] 选 lane | 三路在 T 发 s0、T+1 发 s1 与 kill，覆盖命中/无命中/不同 lane | `s2Resp.valid` 拍号、mask/data 与独立模型不符 |
| matchInvalid 与 kill | kill=1 仍告警，或无告警 | 有效/在飞行存在单向 vtag/ptag 不一致，分别 kill=0/1 | `s2Resp.matchInvalid`、随后 ready 阻塞与 drain 行为不同 |
| 异步复位 | 等时钟沿才清状态或残留 mask | 时钟沿之间异步拉高 reset，复位前有多行/在途/replay | 输出立即清零、旧地址 forwardMask=0，否则可见旧行/旧请求 |

## 4. 大空间与抽样策略

不要求全笛卡尔积；在合法域内用定向边界加代表性交叉覆盖可区分结果。lane 与字节组合覆盖单字节、整 lane、稀疏多字节、跨 lane 与全行写入，不穷举 2^16 mask。行标签选用可区分的多个 ptag/vtag 以观察行独立性与跨虚标签行为，不预测槽号。超时与替换边界按小值可观测窗口（如 1、2 与配置阈值附近）和典型默认值定向，超范围值不外推为合法。容量阈值按 8/9/15/16 两侧扫描并切换 `force_write`。转发三路同时以独立命中/无命中/lane 组合驱动，既检查路间独立也检查数据选择。多行同 vtag 命中、非零 wline、非法 id 高位与父块标签不一致可达性等观察不足或出域项在矩阵中保留 gap/out-of-domain，不通过扩大非法激励消除。

## 5. 场景与完成义务

场景的 stimulus 按硬件事务描述生产方、DUT 端口与前态，completion 写明接收端检查的端口、时钟沿、握手/单周期事件/保持电平/组合传播以及逐笔对账与窗口耗尽条件；expected 与 oracle 只来自独立模型与上述要求，不读取 DUT 内部。矩阵逐行用唯一 id 关联同一 FC 的场景与 CK，能独立出错的响应归属、次数、时序或结果域分项保留；尚未执行的实际 PASS/FAIL 留给后续同轮运行与报告。

```yaml
kind: verification
dut: Sbuffer
behavior_matrix:
- id: M-ENQ-01-SINGLE
  scenario: S-ENQ-01
  checkpoint: CK-ENQ-01
  outcome: 单端口与双端口 valid&&ready 接受请求按 ptag/vtag/lane 写入并在 forward/dcache.req 读回正确字节
  status: planned
- id: M-ENQ-01-PORT1-DEP
  scenario: S-ENQ-01
  checkpoint: CK-ENQ-01
  outcome: 端口 0 ready=0 时端口 1 ready=0，端口 1 不单独被接受
  status: planned
- id: M-ENQ-02-MERGE
  scenario: S-ENQ-02
  checkpoint: CK-ENQ-02
  outcome: 同 ptag 活跃行 merge 不新增行且目标字节按 mask/data 更新
  status: planned
- id: M-ENQ-02-INSERT
  scenario: S-ENQ-02
  checkpoint: CK-ENQ-02
  outcome: 新 ptag 请求 insert 分配新行且写出 id 合法唯一匹配活行
  status: planned
- id: M-ENQ-02-INFLIGHT
  scenario: S-ENQ-02
  checkpoint: CK-ENQ-02
  outcome: 同 ptag inflight 存在时新请求不 merge 覆盖在飞行而按新行/非合并处理
  status: planned
- id: M-ENQ-03-DIFF-PTAG
  scenario: S-ENQ-03
  checkpoint: CK-ENQ-03
  outcome: 同拍异 ptag 两路各自 insert/merge 且行内容独立
  status: planned
- id: M-ENQ-03-OVERLAP
  scenario: S-ENQ-03
  checkpoint: CK-ENQ-03
  outcome: 同拍同 ptag 同 lane 重叠字节端口 1 覆盖端口 0，未覆盖字节保留
  status: planned
- id: M-ENQ-03-DIFF-LANE
  scenario: S-ENQ-03
  checkpoint: CK-ENQ-03
  outcome: 同拍同 ptag 不同 lane 或非重叠字节两路均保留
  status: planned
- id: M-ENQ-04-LANE-MASK
  scenario: S-ENQ-04
  checkpoint: CK-ENQ-04
  outcome: addr[5:4] 选 lane、mask 位选字节、addr[3:0] 不改变结果，逐字节匹配
  status: planned
- id: M-ENQ-04-WLINE-ZERO
  scenario: S-ENQ-04
  checkpoint: CK-ENQ-04
  outcome: wline=1 零 payload 写满 4 lane 全 0 且整行 64-bit mask 全 1
  status: planned
- id: M-ENQ-04-WLINE-NZ
  scenario: S-ENQ-04-NZ
  checkpoint: CK-ENQ-04
  outcome: 非零 wline payload 仅模块能力观察，不纳入父块合法判据
  status: out-of-domain
  reason: 父块合法域仅 cbo.zero 零 payload 为未签核推断，缺 StoreQueue 合同；出域由 StoreQueue owner 承接。
- id: M-ENQ-05-FULL
  scenario: S-ENQ-05
  checkpoint: CK-ENQ-05
  outcome: 16 行满时 sbFull 置 1、新 ptag insert ready=0、命中活跃行 merge 仍可接受
  status: planned
- id: M-ENQ-05-RESTORE
  scenario: S-ENQ-05
  checkpoint: CK-ENQ-05
  outcome: hit_resp 释放后容量恢复、insert 重新接受且 sbFull 经寄存延迟撤回
  status: planned
- id: M-ENQ-06-DRAIN
  scenario: S-ENQ-06
  checkpoint: CK-ENQ-06
  outcome: 跨 vtag merge 后经寄存延迟进入 drain 并阻塞新入队 ready=0
  status: planned
- id: M-ENQ-06-VTAG-PRESERVE
  scenario: S-ENQ-06
  checkpoint: CK-ENQ-06
  outcome: 跨 vtag merge 后写出 vaddr 保持原行 vtag 且 data/mask 含合并字节
  status: planned
- id: M-ENQ-06-RECOVER
  scenario: S-ENQ-06
  checkpoint: CK-ENQ-06
  outcome: 所有行 hit_resp 释放后行集清空并恢复接受新请求
  status: planned
- id: M-ENQ-07-IDLE-REPLACE
  scenario: S-ENQ-07
  checkpoint: CK-ENQ-07
  outcome: x_idle/x_replace/x_drain_all 中 ready 由容量/merge 条件决定而非强制 0
  status: planned
- id: M-ENQ-07-DRAIN-SBUF
  scenario: S-ENQ-07
  checkpoint: CK-ENQ-07
  outcome: x_drain_sbuffer 中 insert 与 merge 均 ready=0，恢复后重新接受
  status: planned
- id: M-WR-01-TIMEOUT
  scenario: S-WR-01
  checkpoint: CK-WR-01
  outcome: 活跃行 cohCount 达 sbufferTimeout 后触发该行写请求
  status: planned
- id: M-WR-01-PRIO-REPLAY
  scenario: S-WR-01
  checkpoint: CK-WR-01
  outcome: 多条件同时成立时 replay timeout 候选优先于 drain、超时与替换
  status: planned
- id: M-WR-01-PRIO-DRAIN
  scenario: S-WR-01
  checkpoint: CK-WR-01
  outcome: need_drain 下选最低活跃行并优先于 coh timeout 与 eviction
  status: planned
- id: M-WR-01-EVICT
  scenario: S-WR-01
  checkpoint: CK-WR-01
  outcome: 容量替换候选写出活跃行且 payload 匹配模型，不预测 PLRU 槽号
  status: planned
- id: M-WR-01-TIMEOUT-RANGE
  scenario: S-WR-01-RANGE
  checkpoint: CK-WR-01
  outcome: sbufferTimeout 合法范围与默认值边界未确认，不宣称超范围行为
  status: gap
  reason: 缺 CSR 寄存器规格确认 sbufferTimeout 合法范围与默认值；active 场景只按选定典型值/小值推断比较，取得 CSR 合同后补边界。
- id: M-WR-02-PAYLOAD
  scenario: S-WR-02
  checkpoint: CK-WR-02
  outcome: fire 沿 512b data/64b mask 与独立行模型逐字节匹配，仅比较模型有效字节
  status: planned
- id: M-WR-02-ADDR-ID
  scenario: S-WR-02
  checkpoint: CK-WR-02
  outcome: addr/vaddr 行对齐、id[5:4]=0 且低 4 位对应唯一内容匹配活行且非 inflight
  status: planned
- id: M-WR-02-NO-DUP
  scenario: S-WR-02
  checkpoint: CK-WR-02
  outcome: 同一活行在 inflight 期间不重复出现第二条写请求
  status: planned
- id: M-WR-03-ACCEPT-ALLOC
  scenario: S-WR-03
  checkpoint: CK-WR-03
  outcome: 旧同块写请求 inflight 时同 ptag 新 store 仍被接受并分配新行
  status: planned
- id: M-WR-03-SERIAL
  scenario: S-WR-03
  checkpoint: CK-WR-03
  outcome: 旧 hit_resp 前同 ptag 新行不发出写请求；hit_resp 后才写出且 payload 正确
  status: planned
- id: M-WR-04-READY-HOLD
  scenario: S-WR-04
  checkpoint: CK-WR-04
  outcome: ready=0 非冲突背压期间 dcache.req valid 保持且 payload/id 稳定直到 fire
  status: planned
- id: M-WR-04-CONFLICT
  scenario: S-WR-04
  checkpoint: CK-WR-04
  outcome: 冲突窗口内 fire 写出 payload 包含此前全部已接受字节而不含未接受或残留旧字节
  status: planned
- id: M-WR-04-VALID-OPEN
  scenario: S-WR-04-VALID
  checkpoint: CK-WR-04
  outcome: blockDcacheWrite 冲突窗口内 ready=0 时 valid 撤销是否合法未确认
  status: gap
  reason: 缺 DCache 写请求 ready/valid 握手稳定性合同，无法判定冲突窗口 valid 撤销是否合法；当前只记录观察，取得合同后关闭。
- id: M-RSP-01-RELEASE
  scenario: S-RSP-01
  checkpoint: CK-RSP-01
  outcome: hit_resp 后该行不再被写请求/forward 命中且 mask 清零后旧字节不可见
  status: planned
- id: M-RSP-01-S0-RACE
  scenario: S-RSP-01
  checkpoint: CK-RSP-01
  outcome: hit_resp 与新 s0 候选同拍竞争时释放优先，已释放行不被同拍重发
  status: planned
- id: M-RSP-01-REALLOC
  scenario: S-RSP-01
  checkpoint: CK-RSP-01
  outcome: 同块等待标志清除、槽可重新分配并写入新数据且新数据正确可见
  status: planned
- id: M-RSP-02-RESEND
  scenario: S-RSP-02
  checkpoint: CK-RSP-02
  outcome: replay_resp 后有限窗口内经 s0/s1 重发同 id/addr/vaddr/data/mask 写请求
  status: planned
- id: M-RSP-02-COUNT-RESET
  scenario: S-RSP-02
  checkpoint: CK-RSP-02
  outcome: 等待期间再次 replay_resp 清零计数并重置重发窗口
  status: planned
- id: M-RSP-02-HIT-RELEASE
  scenario: S-RSP-02
  checkpoint: CK-RSP-02
  outcome: hit_resp 释放后无进一步重发且行撤销
  status: planned
- id: M-RSP-02-WINDOW
  scenario: S-RSP-02-WINDOW
  checkpoint: CK-RSP-02
  outcome: 重发等待精确拍数口径（约 16 拍相位）未由独立合同确认
  status: gap
  reason: SbufferReplayDelayCycles=16 的拍数起止相位仅在 RTL 推断；active 场景核对有限窗口与 payload 一致，精确相位待 DCache 重放合同确认后关闭。
- id: M-FL-01-EMPTY-DELAY
  scenario: S-FL-01
  checkpoint: CK-FL-01
  outcome: sbempty/flush.empty/sbFull 按组合条件一拍寄存更新且复位值为 0
  status: planned
- id: M-FL-01-REQ-GATE
  scenario: S-FL-01
  checkpoint: CK-FL-01
  outcome: 未被接受的 in.req.valid 阻止 cmo_empty 进而阻止 sbempty/flush.empty
  status: planned
- id: M-FL-01-SQ-SPLIT
  scenario: S-FL-01
  checkpoint: CK-FL-01
  outcome: sqempty 只影响 flush.empty，不直接影响 sbempty
  status: planned
- id: M-FL-01-FULL
  scenario: S-FL-01
  checkpoint: CK-FL-01
  outcome: ValidCount==16 时 sbFull 置 1 并在释放后延迟撤回
  status: planned
- id: M-FL-02-CMO
  scenario: S-FL-02
  checkpoint: CK-FL-02
  outcome: isCmo=1 在 sqempty=0 时按 cmo_empty 完成 flush 并返回 idle
  status: planned
- id: M-FL-02-NORMAL
  scenario: S-FL-02
  checkpoint: CK-FL-02
  outcome: isCmo=0 要求 all_empty（含 sqempty=1）才完成 flush
  status: planned
- id: M-FL-02-PULSE
  scenario: S-FL-02
  checkpoint: CK-FL-02
  outcome: flush.valid 单拍脉冲足以排空全部活跃行，完成判定不依赖当拍保持
  status: planned
- id: M-FL-02-PRIORITY
  scenario: S-FL-02
  checkpoint: CK-FL-02
  outcome: flush.valid 与 uarch drain/eviction 同时满足时进入 x_drain_all
  status: planned
- id: M-FL-03-ENTER
  scenario: S-FL-03
  checkpoint: CK-FL-03
  outcome: 两种 mismatch 触发源进入 x_drain_sbuffer 后 ready=0 并按行写出
  status: planned
- id: M-FL-03-MSHR-SQ
  scenario: S-FL-03
  checkpoint: CK-FL-03
  outcome: mshr_store_empty=0 或 sqempty=0 时仅本层行集清空即可退出 drain
  status: planned
- id: M-FL-03-EXIT
  scenario: S-FL-03
  checkpoint: CK-FL-03
  outcome: 所有行 hit_resp 后返回 idle 并恢复接受新请求
  status: planned
- id: M-FL-03-FLUSH-UPGRADE
  scenario: S-FL-03
  checkpoint: CK-FL-03
  outcome: drain_sbuffer 期间 flush.valid 转 x_drain_all 并按 isCmo 条件完成
  status: planned
- id: M-FL-04-THRESHOLD
  scenario: S-FL-04
  checkpoint: CK-FL-04
  outcome: ActiveCount 达 9（force_write=1 为 8）/15 或 ValidCount==16 触发 eviction
  status: planned
- id: M-FL-04-FORCE-SHIFT
  scenario: S-FL-04
  checkpoint: CK-FL-04
  outcome: force_write 切换仅改变 eviction 触发阈值，写出 payload 正确性不变
  status: planned
- id: M-FL-04-PAYLOAD
  scenario: S-FL-04
  checkpoint: CK-FL-04
  outcome: x_replace 写出 data/mask/id 匹配模型且不预测 PLRU 槽序
  status: planned
- id: M-FL-04-RECOVER
  scenario: S-FL-04
  checkpoint: CK-FL-04
  outcome: 响应释放后 do_eviction 撤销并返回常规 idle 行为
  status: planned
- id: M-FWD-01-TIMING
  scenario: S-FWD-01
  checkpoint: CK-FWD-01
  outcome: 三路 s0 在 T、s1 在 T+1、s2Resp.valid 在 T+2 独立有效且无 ready 背压
  status: planned
- id: M-FWD-01-LANE-DATA
  scenario: S-FWD-01
  checkpoint: CK-FWD-01
  outcome: 按 s1 paddr addr[5:4] 选 lane、vtag 匹配活跃优先，mask=1 字节 forwardData 与模型一致
  status: planned
- id: M-FWD-01-NOHIT
  scenario: S-FWD-01
  checkpoint: CK-FWD-01
  outcome: 无命中时 forwardMask=0 且 forwardData 不比较
  status: planned
- id: M-FWD-01-AMBIG
  scenario: S-FWD-01-AMBIG
  checkpoint: CK-FWD-01
  outcome: 多活行同 vtag 命中时无行身份端口且唯一性前提未确认，端口无法归因
  status: gap
  reason: OBS-08：forward 无行身份输出，多行同 vtag 命中的父块唯一性前提缺 Load 合同；需 Load 合同或允许内部核对后关闭。
- id: M-FWD-02-MATCHINV
  scenario: S-FWD-02
  checkpoint: CK-FWD-02
  outcome: 有效/在飞行 vtag 与 ptag 单向不一致且 kill=0 时 s2Resp.matchInvalid=1
  status: planned
- id: M-FWD-02-KILL
  scenario: S-FWD-02
  checkpoint: CK-FWD-02
  outcome: s1Kill=1 抑制 matchInvalid 与 drain 触发
  status: planned
- id: M-FWD-02-DATA-ALERT
  scenario: S-FWD-02
  checkpoint: CK-FWD-02
  outcome: matchInvalid=1 时 forwardMask/forwardData 仍按 vtag 命中返回
  status: planned
- id: M-FWD-02-DRAIN
  scenario: S-FWD-02
  checkpoint: CK-FWD-02
  outcome: 未 kill 不一致经寄存延迟触发 drain、阻塞入队并排空后恢复
  status: planned
- id: M-FWD-02-REACHABLE
  scenario: S-FWD-02-REACHABLE
  checkpoint: CK-FWD-02
  outcome: 标签单向不一致激励的父块可达性与合法来源未确认
  status: gap
  reason: 缺 Load/TLB 时序与父块标签一致性合同，无法确认单向不一致为父块可达合法激励；当前仅按接口时序构造观察，不作为父块可达信用。
- id: M-RST-01-ASYNC
  scenario: S-RST-01
  checkpoint: CK-RST-01
  outcome: 异步 reset 立即清零状态与输出，期间 sbempty/flush.empty/sbFull=0 且无 dcache.req.valid
  status: planned
- id: M-RST-01-STALE
  scenario: S-RST-01
  checkpoint: CK-RST-01
  outcome: 释放后旧行/旧请求/旧 mask 不可见且旧地址 forwardMask=0
  status: planned
- id: M-RST-01-RECOVER
  scenario: S-RST-01
  checkpoint: CK-RST-01
  outcome: 释放后首沿空信号按条件置位且新 store 写入正确，未初始化 data 字节不比较
  status: planned
- id: M-RST-01-MASK
  scenario: S-RST-01
  checkpoint: CK-RST-01
  outcome: mask 归零立即屏蔽旧字节，跨复位仅比较有效 mask 字节
  status: planned
- id: M-RST-02-LOCAL
  scenario: S-RST-02-LOCAL
  checkpoint: CK-RST-02
  outcome: 有在途行/写请求时复位后端口无旧行/旧请求/旧 mask 可观察
  status: planned
- id: M-RST-02-OWNER
  scenario: S-RST-02-OWNER
  checkpoint: CK-RST-02
  outcome: 已接受未写回 store 的父块取消/写回义务无法由本层证明
  status: gap
  reason: FC-RESET-02 为 open，缺 MemBlock/DCache 复位取消合同与在途状态约定；需取得合同并补成对实验后关闭。
scenarios:
- id: S-ENQ-01
  requirement: FC-ENQ-01
  stimulus: UT 作为 StoreQueue 接口在复位释放后于 clock 上升沿驱动 in.req[0/1].valid 与 bits.{vaddr,data,mask,addr,wline}：单端口请求、同拍双端口请求、端口
    0 不满足接受条件而 ready=0 时端口 1 保持 valid 的请求，以及背靠背请求。仅当上升沿 valid&&ready 同时成立时记为接受，ready=0 时保持 payload 稳定且不比较。前态：缓冲空或模型可判定可接受。
  expected: in.req[1].ready 必须在 in.req[0].ready=0 时为 0，端口 1 不单独被接受；所有 valid&&ready 的接受请求各按其 ptag/vtag/lane 进入独立模型。写入经写流水更新后，在后续
    forward 或 dcache.req 上读回的目标 lane 字节与模型一致，未接受请求不改变模型。
  oracle: 独立按行/lane/字节模型与设计规格 FC-ENQ-01（inferred）；不读取 DUT 内部行或槽状态。
  completion: 逐笔对账 valid&&ready 接受集合与模型更新；数据更新完成后对每个接受请求经 forward 或 dcache.req 比较目标字节，核对端口 1 无越权接受，并在有限空闲窗口确认无额外响应或未偿还写入。
  status: active
- id: S-ENQ-02
  requirement: FC-ENQ-02
  stimulus: 复位释放后 UT 作为 StoreQueue 依次发送：(a) 新 ptag 的 insert 请求；(b) 同 ptag 且目标行活跃（未 inflight）的 merge 请求；(c) 先让某 ptag 行写出并保持
    inflight，再发送同 ptag 新 store；(d) hit_resp 释放该行后发送同 ptag 请求。上升沿 valid&&ready 记为接受。
  expected: 同 ptag 命中活跃行时合并到该行且不新增模型行，字节按 mask/data 更新；新 ptag 或仅同 ptag 的 inflight 行存在时按 insert 分配新行而不覆盖在飞行内容。写出请求 id 在 0..15
    且对应唯一内容匹配活行。
  oracle: 独立按 ptag 活跃匹配规则维护行集合的模型与 FC-ENQ-02（inferred）；不预测具体槽号。
  completion: 每次接受后更新模型行数/内容；写入可见后经 forward 和随后 dcache.req 逐字节比较，确认 merge 不新增行且 inflight 同 ptag 不合并；所有行响应后对账模型行集与未偿还请求为空。
  status: active
- id: S-ENQ-03
  requirement: FC-ENQ-03
  stimulus: 复位释放后在同一 clock 上升沿向 in.req[0] 与 in.req[1] 同时驱动合法请求，覆盖：异 ptag 异行；同 ptag 新行且不同 lane；同 ptag 同行同 lane 且 mask 部分重叠或全字节重叠但
    data 不同。端口 1 只在端口 0 ready 时可接受。
  expected: 异 ptag 两路各自 insert/merge 且内容独立；同 ptag 同拍共同进入同一行；同一行重叠字节以端口 1 覆盖端口 0，不同字节/lane 均保留，未覆盖字节保持模型原值。
  oracle: 独立模型按接受顺序先应用端口 0 再应用端口 1 的逐字节语义与 FC-ENQ-03（inferred）；不依赖内部更新路径。
  completion: 写入可见后经 forward 读取 16B lane mask/data，并在随后 dcache.req 读取 512b data/64b mask，逐字节与模型比较；确认同拍两笔均被模型吸收且无额外行写入。
  status: active
- id: S-ENQ-04
  requirement: FC-ENQ-04
  stimulus: 复位释放后发送合法请求：addr[47:6]/vaddr[49:6] 固定为可区分行标签，遍历 addr[5:4]=0..3 四个 16B lane，mask 取单字节、整 lane、稀疏跨字节，并行改变 addr[3:0]=0..15；另发送
    wline=1 且 data=0 的全行写入请求（父块合法域推断）。
  expected: addr[5:4] 选择目标 16B lane，mask bit b 对应该 lane 第 b 字节，data 字节写入对应位置；addr[3:0] 不改变 lane/字节结果。wline=1 零 payload 时忽略
    vwordOffset，整行 4 个 lane 均写 0 且 64-bit mask 全为 1。
  oracle: 独立模型按 addr[5:4]/mask/data/wline 计算行列字节与 FC-ENQ-04（inferred）；非零 wline 不在本场景合法判据。
  completion: 数据更新后经 forward 的 16B lane mask/data 与随后 dcache.req 的对应 lane 字节逐字节比较四个 lane；wline 零 payload 比较整行 64 字节与全 1 mask，并确认
    addr[3:0] 变化不产生差异。
  status: active
- id: S-ENQ-04-NZ
  requirement: FC-ENQ-04
  stimulus: 若单独观察模块能力，可另建实验向 in.req 发送 wline=1 与非零 data；该激励不属于当前父块合法域。
  expected: 不纳入父块合法行为预期；仅记录模块能力观察，不据此判定父块可达功能通过。
  oracle: 父块合法域仅零 payload（cbo.zero）为未签核推断，缺 StoreQueue 接口合同。
  completion: 待取得 wline 编码与 payload 的 StoreQueue 合同后决定是否单列合法场景；当前保留出域处置。
  status: out-of-domain
  reason: 生成端口可驱动非零 wline，但父块合法域据未签核文档仅 cbo.zero 零 payload；缺少已签核 StoreQueue 合同，按出域记录，不作为本层必测通过证据。
- id: S-ENQ-05
  requirement: FC-ENQ-05
  stimulus: 复位释放后 UT 作为 StoreQueue 以合法请求向 16 个不同 ptag 依次 insert 填满缓冲（前态空），满时尝试第 17 个新 ptag insert 与一个命中活跃行的 merge；随后 UT 作为
    DCache 响应方对某行发出合法 main_pipe_hit_resp 释放，再重试新 ptag insert。
  expected: 填满 16 行后 sbFull 经一拍寄存暴露为 1，新 ptag insert 的 in.req ready=0，而命中活跃行的 merge 仍可接受；hit_resp 释放后容量恢复，insert 重新可接受且 sbFull
    在寄存延迟后撤回。
  oracle: 独立计数 16 行容量与释放的模型、FC-ENQ-05（inferred）；不把内部槽号当预期。
  completion: 逐拍采样 sbFull 与 in.req[*].ready 并对照模型容量；确认满时 insert 阻塞、merge 接受、释放后恢复及 sbFull 延迟，核对所有写出与响应结清模型行集。
  status: active
- id: S-ENQ-06
  requirement: FC-ENQ-06
  stimulus: 复位释放后先向 ptag P 以 vaddr A 写入字节（insert），再发送同 ptag P、不同 vaddr B 的合法 merge 请求到该活跃行；随后 UT 作为 DCache 对写出的行返回合法 hit_resp，再发送新的合法入队请求。
  expected: 跨 vtag merge 仍把 B 的数据合并到原行且行 vaddr 保持原 vtag A；merge_need_uarch_drain 经寄存延迟触发 do_uarch_drain 进入 x_drain_sbuffer；drain
    期间 in.req ready=0 阻塞新入队，按行写出并在所有行 hit_resp 释放后返回可接受。
  oracle: 独立模型预测跨 vtag merge 后行内容混合、行 vtag 仍为原值、触发 drain 后阻塞直至模型行集清空，FC-ENQ-06（inferred）。
  completion: 采样 drain 后 in.req[*].ready 与写出 dcache.req 的 vaddr/data/mask/id；核对 merge 内容与原 vtag，所有行响应后确认模型行集清空、新请求恢复接受且无旧行残留。
  status: active
- id: S-ENQ-07
  requirement: FC-ENQ-07
  stimulus: 复位释放后分别构造并识别四类公开状态：x_idle；x_replace（容量阈值触发）；x_drain_all（flush.valid 触发）；x_drain_sbuffer（跨 vtag merge 或 forward
    单向标签不一致触发）。在每个状态区间向 in.req[0/1] 发送可 merge 与可 insert 的合法请求，并同时覆盖端口 1 依赖场景。
  expected: in.req ready 组合条件为 (canInsert||canMerge) 且 sbuffer_state!=x_drain_sbuffer：x_idle/x_replace/x_drain_all 不直接强制 ready=0，仍按容量/merge
    判定；仅 x_drain_sbuffer 对 insert 与 merge 均强制 ready=0；端口 1 ready 始终依赖端口 0 ready；状态恢复后后续拍恢复接受。
  oracle: 独立模型按公开触发条件推断状态区间与容量/merge ready 条件，FC-ENQ-07（inferred）；不读取 DUT 内部 state 值，只由 flush/容量/告警与可观察 ready 区间归因。
  completion: 各状态区间逐拍采样 in.req[0/1].ready 与端口 1 依赖，核对接受笔数与模型一致；确认仅 x_drain_sbuffer 强制阻塞且恢复后重新接受，无非法或漏失接受。
  status: active
- id: S-WR-01
  requirement: FC-WRITE-01
  stimulus: 复位释放后 UT 作为 StoreQueue 写入可区分的活跃行，分别构造：csrCtrl.sbufferTimeout 小值下 cohCount 到期；容量阈值或 force_write=1 达阈值；flush.valid
    进入 x_drain_all；跨 vtag merge 或 forward mismatch 进入 x_drain_sbuffer；先接受写请求后由 DCache 发 replay_resp 等待重发超时。并覆盖同拍多条件同时成立。
  expected: 非复位时按优先级产生写候选：replay timeout 最高；有 need_drain（x_drain_all/x_drain_sbuffer）时选最低活跃行；否则 cohHasTimeOut 选最早超时活跃行；否则容量替换（do_eviction/x_replace）选
    PLRU 候选活跃行。普通候选要求 state_valid&&!state_inflight&&!w_sameblock_inflight，replay timeout 例外；写出 payload 与独立模型匹配。
  oracle: 独立模型按优先级与超时条件预测触发候选及必须写出行集合，FC-WRITE-01（inferred）；不预测 PLRU 槽号。
  completion: 在每次 dcache.req valid&&ready 沿采样触发拍号与 payload；确认各触发原因在有限窗口出现对应写出、多条件同时成立时高优先级行先出，所有行最终响应结清且模型无未偿活跃行。
  status: active
- id: S-WR-02
  requirement: FC-WRITE-02
  stimulus: 复位释放后向多行写入可区分 data/mask（单字节、跨 lane、部分 mask、wline 零 payload），覆盖同块与异块行；在 dcache.req.ready=0 背压若干拍后释放，并在每次 valid&&ready
    上升沿采样写请求。
  expected: fire 时 addr/vaddr 为行对齐基址（低 6 位 0），data 512-bit/mask 64-bit 逐字节等于独立模型中该行所有已接受且未清除字节，未初始化/已释放字节不比较；id 在 0..15 且对应唯一内容匹配活行、非
    inflight；同一在途行不重复出现第二条写请求。
  oracle: 独立按行/lane/字节模型与 FC-WRITE-02（inferred）；不照抄 RTL 槽位或 PLRU。
  completion: 对每次 dcache.req.fire 逐字节比较 payload 与模型，检查 addr/vaddr 对齐及 id 合法/唯一/非重复不变量，背压期间重复采样确认 payload/id 稳定直到 fire，最后核对所有在途行均收到响应结清。
  status: active
- id: S-WR-03
  requirement: FC-WRITE-03
  stimulus: 复位释放后先让 ptag P 的行写出并使该写请求保持 inflight（不返回 hit_resp 或先 replay），期间 UT 作为 StoreQueue 向同 ptag P 发送新 store 请求获得新行分配；随后
    UT 作为 DCache 返回旧写请求的合法 hit_resp，再继续观察写出。
  expected: 旧同块写请求 inflight 时新 store 仍可被接受并分配新行（w_sameblock_inflight 记录等待），但旧 hit_resp 释放前新行不得发出 dcache 写请求；hit_resp 后等待标志经寄存延迟清除，新行才成为候选并写出；任何时刻同一
    ptag 至多一条 inflight 写请求。
  oracle: 独立模型跟踪每 ptag inflight 状态与同块串行化合同，FC-WRITE-03（inferred）。
  completion: 逐拍检查同 ptag dcache.req 序列在旧 hit_resp 前不出现第二条；hit_resp 后新行写出时比较 payload 与模型，确认不存在两条同块 inflight 且最终全部结清。
  status: active
- id: S-WR-04
  requirement: FC-WRITE-04
  stimulus: 复位释放后在同一行写请求与接受新写入的同拍或相邻拍冲突窗口内，分别令 dcache.req.ready=0（多拍背压）与 ready=1；随后跨冲突恢复。UT 作为 StoreQueue 在冲突窗口向该行写入可区分新字节，UT
    作为 DCache 控制 ready 与响应。
  expected: ready=0 期间 dcache.req 保持有效且 payload/id 稳定直到握手；新接受写入在写流水完成后，写请求 fire 的 payload 必须包含此前全部已接受字节而非旧数据，且不反映未接受输入或已释放行残留字节。冲突窗口内
    valid 是否因内部阻止而撤销留待 DCache 合同确认并单列观察。
  oracle: 独立模型要求 fire payload 包含全部已接受写入并逐字节比较；背压稳定性按握手合同核对，FC-WRITE-04（inferred）；blockDcacheWrite 撤销 valid 的合法性属 open。
  completion: 采样冲突窗口及背压期间 dcache.req valid/payload/id 序列并核对稳定与 fire 内容；记录 valid 是否在 ready=0 时撤销以关闭接口问题，逐笔对账模型行集与在途请求结清。
  status: active
- id: S-RSP-01
  requirement: FC-RESP-01
  stimulus: 复位释放后 UT 作为 StoreQueue 写入某行，待其写请求被接受后作为 DCache 在 clock 上升沿发送合法 main_pipe_hit_resp.valid=1 且 bits.id[5:4]=0、bits.id[3:0]
    指向该 inflight 行；覆盖 hit_resp 与新 s0 候选同拍竞争、存在同块等待行情形；随后重新分配该槽并写入可区分新数据。
  expected: hit_resp 采样沿释放该行（state_valid/inflight 清零）并触发 mask 一拍后清零；该行不再发写请求、不再被 forward 命中（mask=0）；同块等待标志在 hit_resp 后经寄存延迟清除；hit_resp
    与 s0 新发射同拍竞争时释放优先；释放后可重新分配且新数据正确。
  oracle: 独立模型从行集删除该行并清 mask、解除同块等待，FC-RESP-01（inferred）；id[5:4]=0 为推断合法域。
  completion: 采样 hit_resp valid/id 及随后若干拍的 forward/写请求与空/满信号；确认旧行不可见、mask 清零拍与同块等待解除、释放优先及重新分配后新数据逐字节正确，模型行集与在途请求结清。
  status: active
- id: S-RSP-02
  requirement: FC-RESP-02
  stimulus: 复位释放后 UT 作为 StoreQueue 写入某行，待其写请求被接受后作为 DCache 发送合法 replay_resp.valid=1（id[5:4]=0 指向该 inflight 行）；在等待窗口内多次采样并可在等待中再次发送
    replay_resp 重置计数，随后发送 hit_resp 释放。
  expected: replay_resp 采样沿置该行 w_timeout 并清 missqReplayCount；计数在后续拍递增至 bit4（约 16 拍）产生 replay timeout 并经 s0/s1 重发同槽写请求，重发 id/addr/vaddr/data/mask
    与首次一致，触发后清 w_timeout；再次 replay_resp 清零计数并重置等待窗口；期间行仍可转发；hit_resp 后释放且无进一步请求。
  oracle: 独立模型记录首次请求与重发 payload 一致性、等待窗口与再次 replay 的计数重置，FC-RESP-02（inferred）；精确拍数口径标记待合同确认。
  completion: 采样重发 dcache.req 的拍号与 payload 并与首次请求逐项比较；确认重发在有限窗口出现、第二次 replay 后窗口重置、hit_resp 后行撤销且窗口耗尽无额外请求。
  status: active
- id: S-FL-01
  requirement: FC-FLUSH-01
  stimulus: UT 作为父块与 DCache 在复位期间、复位释放后逐拍改变：缓冲行占用/释放（合法入队与 hit_resp）、in.req[0/1].valid 置起/撤销、mshr_store_empty=0/1、sqempty=0/1
    的各种组合，并在 clock 上升沿采样 sbempty、flush.empty 与 sbFull。
  expected: sbempty 为 cmo_empty=(所有 state_valid==0)&&mshr_store_empty&&(in.req[0].valid==0&&in.req[1].valid==0) 的一拍寄存输出，不含
    sqempty；flush.empty 为 cmo_empty&&sqempty 的一拍寄存输出；sbFull 为 ValidCount==16 的一拍寄存输出；复位期间三者保持 0，释放后按条件在上升沿更新；未被接受的 in.req.valid
    也阻止 cmo_empty。
  oracle: 独立模型根据行集合、in.req.valid、mshr_store_empty、sqempty 与一拍寄存规则逐拍预测三输出，FC-FLUSH-01（inferred）。
  completion: 在每个时钟沿采样三输出并与模型逐拍比较，覆盖复位值 0、释放后首沿更新、寄存延迟、in.req.valid 门控与 sqempty 仅影响 flush.empty，核对无未解释偏差。
  status: active
- id: S-FL-02
  requirement: FC-FLUSH-02
  stimulus: 复位释放后存在活跃/inflight 行时，UT 作为父块驱动 flush.valid=1 且 isCmo=0 与 isCmo=1（单拍脉冲及保持），同时扫描 sqempty=0/1、mshr_store_empty=0/1；UT
    作为 StoreQueue/DCache 配合合法入队与响应所有写出；并构造与 uarch drain/eviction 同时满足。
  expected: x_idle 收到 flush.valid 进入 x_drain_all（优先于 do_uarch_drain/do_eviction）；x_drain_all 按 need_drain 选最低活跃行写出，完成条件为 isCmo?cmo_empty:all_empty，满足即返回
    x_idle；isCmo=1 在 sqempty=0 仍可完成，isCmo=0 需 all_empty（含 sqempty=1）；flush.valid 单拍脉冲足够且完成判定不依赖当拍保持；x_drain_sbuffer/x_replace
    收到 flush.valid 转 x_drain_all。
  oracle: 独立模型按 isCmo 选择 cmo_empty 或 all_empty 预测完成条件并预测所有活跃行被写出，FC-FLUSH-02（inferred）。
  completion: 逐拍采样 sbempty/flush.empty、dcache.req 序列与完成后恢复接受；比较各 isCmo/sqempty/mshr 组合的完成时机与写出 payload，确认所有活跃行被响应释放且返回 idle，SQ/CMO
    来源统计合同仍由父块承接。
  status: active
- id: S-FL-03
  requirement: FC-FLUSH-03
  stimulus: 复位释放后分别用跨 vtag merge 与 forward 单向标签不一致（s1Kill=0）触发 uarch drain；在 drain 中保持 mshr_store_empty=0 或 sqempty=0；另构造
    drain 期间 flush.valid 到来；UT 作为 DCache 响应所有写出。
  expected: x_idle/x_replace 检测到 do_uarch_drain 后进入 x_drain_sbuffer，强制 in.req ready=0 并按最低活跃行写出，不要求 MSHR/SQ 空；所有 state_valid=0
    后返回 x_idle 并恢复接受；期间 flush.valid 转 x_drain_all 并按 isCmo 条件完成。
  oracle: 独立模型要求仅本层行集合清空即退出 drain，不依赖 mshr_store_empty/sqempty；触发与恢复按公开事件推断，FC-FLUSH-03（inferred）。
  completion: 采样触发后 in.req ready=0、按行写出与 hit_resp 释放、所有行清空后恢复；在 MSHR/SQ 非空条件下确认 drain 仍能退出，flush 叠加时按 x_drain_all 条件核对 payload
    与结束状态。
  status: active
- id: S-FL-04
  requirement: FC-FLUSH-04
  stimulus: 复位释放后逐步增加活跃/有效行到阈值 8、9、15、16，分别在 force_write=0 与 1 下观察 eviction 启动；在 x_replace 期间保持 dcache.req.ready 背压；随后 UT
    作为 DCache 返回 hit_resp 释放行并观察再次触发与恢复。
  expected: do_eviction（寄存 ActiveCount>=9 或 force_write=1 时 >=8，或 ActiveCount==15，或 ValidCount==16）触发 x_idle 进入 x_replace；x_replace
    可写 PLRU 候选活跃行但被 replay timeout/coh timeout/drain 更高优先级覆盖；写出 data/mask/id 与模型匹配且不预测槽序；force_write 只改变阈值不影响 payload；do_eviction
    撤销后返回 x_idle。
  oracle: 独立模型按 ActiveCount/ValidCount 阈值与 force_write 预测 eviction 启动时刻（不预测 PLRU 槽序），FC-FLUSH-04（inferred）。
  completion: 采样写请求首次出现时的活跃行计数与 payload/id、sbFull/ready 变化及释放后返回常规行为；比较 force_write 切换前后触发点差异，核对所有写出与响应结清。
  status: active
- id: S-FWD-01
  requirement: FC-FWD-01
  stimulus: 复位释放后 UT 作为 Load 管线接口对 3 路 forward 独立并发发送：拍 T 置 s0Req.valid 与 s0Req.bits.vaddr，拍 T+1 置对应 s1Req.paddr 与 s1Kill=0；覆盖活跃行命中、inflight
    行命中、不同 paddr[5:4] lane、无命中、部分字节 mask 与多条不同 vtag 行；每路在 clock 上升沿采样 s2Resp.valid、forwardMask 与 forwardData。
  expected: s0 在 T、s1 在 T+1 对齐，s2Resp.valid 经两级寄存在 T+2 有效，三路相互独立无 ready 背压；数据按 s1 paddr addr[5:4] 选 16B lane，以 s0 vaddr 标签匹配行
    vtag，活跃行优先于 inflight 行；仅对 mask=1 字节比较 forwardData，无命中 forwardMask=0 且 forwardData 不比较。
  oracle: 独立模型按行 vtag 匹配、active 优先与 addr[5:4] lane 计算 mask/data，FC-FWD-01（inferred）；多行同 vtag 归因不足单列 gap。
  completion: 记录每路 s0->s2 实际拍数与 s2Resp.valid，逐字节比较 mask=1 的 forwardData，检查三路并发互不干扰、无命中 mask=0，并核对窗口耗尽后无额外响应。
  status: active
- id: S-FWD-02
  requirement: FC-FWD-02
  stimulus: 复位释放后存在活跃或 inflight 行时，UT 作为 Load 管线接口发送 s0Req.valid 与 vaddr、下一拍 s1Req.paddr 与 s1Kill，构造仅 vtag 匹配但 paddr tag 不同、或仅
    paddr 匹配但 vtag 不同两类单向不一致；分别在 s1Kill=0 与 1 下发送；随后 UT 作为 DCache 响应 drain 写出并观察恢复。
  expected: 某活跃/在飞行行的 vtag_match 与 ptag_match 单向不一致且 s1Kill=0 时，s2Resp.matchInvalid=1 与 s2Resp.valid 同拍寄存输出，并在寄存延迟后触发 forward_need_uarch_drain
    进入 x_drain_sbuffer（ready 阻塞、按行排空后恢复）；s1Kill=1 抑制 matchInvalid 与 drain 触发；告警不阻断按 vtag 选出的 forwardMask/forwardData。
  oracle: 独立模型按 vtag_match!=ptag_match && live && !kill 预测 matchInvalid=1 与 drain 触发，并按 vtag 命中比较 forward mask/data，FC-FWD-02（inferred）；激励的父块可达性单列
    gap。
  completion: 采样 s2Resp.matchInvalid 与同拍 mask/data，核对 kill=0/1 差异，并在 kill=0 后观察 ready 阻塞、行写出与全部响应后的恢复；记录告警时转发内容与模型一致。
  status: active
- id: S-RST-01
  requirement: FC-RESET-01
  stimulus: 复位释放后 UT 作为 StoreQueue/DCache 构造多行数据、inflight 写请求、replay 等待、非零 mask 与 pending drain 状态；在时钟沿之间异步拉高 reset 保持若干拍后释放；释放后发送新
    store 并针对旧地址发送 forward，同时逐拍采样端口输出。
  expected: 异步高有效 reset 立即清除所有行 state_valid/inflight/w_timeout/w_sameblock_inflight、cohCount、missqReplayCount、状态机到 x_idle
    与输出寄存（sbempty/flush.empty/sbFull=0），清除全部 mask；data 寄存器不复位、残留字节不比较。复位期间无 dcache.req.valid；释放后首个上升沿若空条件成立 sbempty/flush.empty=1、sbFull=0；旧地址
    forwardMask=0，无旧行/旧请求可见；新 store 正常写入。
  oracle: 独立模型复位即清空所有行/请求/mask 并按一拍寄存预测空信号，FC-RESET-01（inferred）；跨复位仅比较有效 mask 字节。
  completion: 在复位期间及释放后逐拍采样 sbempty/flush.empty/sbFull、dcache.req.valid、in.req ready 与 forward mask/data；确认异步立即清零、释放后首沿更新、旧地址不命中、新写入正确且从不比较未初始化
    data 字节。
  status: active
- id: S-RST-02-LOCAL
  requirement: FC-RESET-02
  stimulus: 复位释放后先接受若干未写回的行与至少一笔在途写请求，随后在 clock 上升沿之间异步拉高 reset 保持后释放；释放后向旧地址发送 forward 并观察 dcache.req.valid 与旧行可观察性；同时记录父块/Dcache
    对在途事务的假设。
  expected: 本层仅承诺的可观察部分：复位后旧行不再返回数据（forwardMask=0）、无旧写请求（dcache.req.valid=0）、旧 mask 不可见；不据此推断父块已释放对已接受未写回 store 的写回义务或复位前后映射一致性。
  oracle: 本层可观察取消结果由独立模型预测（旧行集清空），FC-RESET-02（open）；父块取消合同缺失，不能作 writeback 义务 PASS 结论。
  completion: 确认复位后端口无旧行/旧请求/旧 mask 可观察；父块写回义务与在途 DCache 请求关系保留待确认，不计入已证明范围。
  status: active
- id: S-RST-02-OWNER
  requirement: FC-RESET-02
  stimulus: 同上在途复位后，需结合父块复位语义核对已接受但尚未写回 DCache 的 store 是否可被父块取消。
  expected: 依赖尚未提供的父块复位取消合同；本 DUT 端口无法单独观察父块是否仍期待这些 store 写回。
  oracle: 尚无独立依据（FC-RESET-02 为 open，缺 MemBlock/DCache 复位合同）。
  completion: 取得 MemBlock/DCache 复位取消合同与在途状态约定后，补充成对实验并核对复位释放时序；当前保留 gap，不声称已验证。
  status: deferred
  reason: 缺父块复位取消合同：无法确认已接受未写回 store 的取消边界及与 DCache 在途请求的关系；由 MemBlock/DCache owner 承接。
- id: S-WR-01-RANGE
  requirement: FC-WRITE-01
  stimulus: 取得签核 CSR 合同后，在 sbufferTimeout 合法范围与默认值边界附近构造活跃行超时写请求；当前未执行。
  expected: 按确认的 CSR 合法范围与默认值核对 cohCount 到期写请求边界；超范围值不外推。
  oracle: 缺 CSR 寄存器规格（sbufferTimeout 合法范围与默认值）；当前无独立 oracle。
  completion: 取得 CSR owner 提供的合法范围/默认值后补边界定向比较，并复跑受影响节点。
  status: deferred
  reason: 缺 CSR 寄存器规格确认 sbufferTimeout 合法范围与默认值；M-WR-01-TIMEOUT-RANGE 保留 gap，不宣称超范围行为。
- id: S-WR-04-VALID
  requirement: FC-WRITE-04
  stimulus: 取得 DCache 写请求握手合同后，在 blockDcacheWrite 冲突窗口内令 dcache.req.ready=0，观察 valid 是否撤销/保持并核对合法判据。
  expected: 按签核 DCache ready/valid 合同判定冲突窗口内 valid 撤销是否合法。
  oracle: 缺 DCache 写请求 ready/valid 握手稳定性合同。
  completion: 取得 DCache 合同后补定向比较并更新 M-WR-04-VALID-OPEN。
  status: deferred
  reason: 缺 DCache 写请求 ready/valid 握手稳定性合同，无法判定冲突窗口 valid 撤销是否合法；当前只记录观察。
- id: S-RSP-02-WINDOW
  requirement: FC-RESP-02
  stimulus: 取得签核 DCache 重放合同后，在 replay_resp 后逐拍核对重发等待精确拍数与相位。
  expected: 按合同确认的 SbufferReplayDelayCycles=16 拍数起止相位预测重发时刻。
  oracle: 缺 DCache 重放响应/超时重试合同确认拍数口径。
  completion: 取得合同后补精确相位比较并关闭 M-RSP-02-WINDOW。
  status: deferred
  reason: SbufferReplayDelayCycles=16 的拍数起止相位仅在 RTL 推断；active 场景只核对有限窗口与 payload 一致。
- id: S-FWD-01-AMBIG
  requirement: FC-FWD-01
  stimulus: 取得 Load 合同确认多行同 vtag 命中唯一性前提或允许内部核对后，构造多行同 vtag forward 查询。
  expected: 按确认的 Load 合同核对命中唯一性或明确歧义处置。
  oracle: 缺 Load 合同；forward 无行身份端口（OBS-08）。
  completion: 取得合同或允许内部核对后补定向比较并关闭 M-FWD-01-AMBIG。
  status: deferred
  reason: OBS-08：forward 无行身份输出，多行同 vtag 命中的父块唯一性前提缺 Load 合同。
- id: S-FWD-02-REACHABLE
  requirement: FC-FWD-02
  stimulus: 取得 Load/TLB 时序与父块标签一致性合同后，确认单向标签不一致激励的父块可达性与合法来源。
  expected: 按确认合同判断该激励是否属于父块可达合法域并核对 matchInvalid/drain。
  oracle: 缺 Load/TLB 时序与父块标签一致性合同。
  completion: 取得合同后补可达性证据并关闭 M-FWD-02-REACHABLE。
  status: deferred
  reason: 缺 Load/TLB 时序与父块标签一致性合同，无法确认单向不一致为父块可达合法激励；当前仅按接口时序构造观察。
```

## 6. 实现与检查（后续阶段填写的约束）

后续实现阶段应为每个 active 场景建立真实 DUT 测试入口并用 `ut_check` 按矩阵 id 比较；未运行的 planned 单元不计通过，gap/out-of-domain 项保留依据与承接方。覆盖实现需按行为族与结果域登记实际采样和比较，不以场景标记代替比较。

## 7. 退出与残余

所有 active 场景须在真实生成 RTL 上以合法激励执行并完成独立比较与逐笔对账；deferred/gap/out-of-domain 项保持未关闭并记录缺什么、怎么补和承接方。由于全部要求当前为 inferred（FC-RESET-02 为 open），即使 active 场景全部执行，也只能按如实披露未完成范围的口径报告，不宣称硬件通过或 confirmed 要求已闭合。
