
# LoadPipe 验证规格

## 行为划分与结果域矩阵

LoadPipe 的行为按设计规格 4 个 FG 划分为：请求/流水/地址/掩码/冲突（FG-LP-REQ）、miss 请求与取消/权限升级（FG-LP-MISS）、tag/数据 ECC 与延迟错误（FG-LP-ECC）、mtrack/flag/perf 旁路（FG-LP-SIDE）。下表是待执行的行为族 × 结果域矩阵，不表示已经运行或比较；实际结果见 `docs/reviews/` 与交付报告。

| 行为族 × 结果域 | 正常命中/完成 | miss/重放 | 取消/错误/特例 | 范围处置 |
| --- | --- | --- | --- | --- |
| 请求与流水 | `planned`：M-LP-FP-001-TIMING、M-LP-FP-002-ADDR、M-LP-FP-003-HIT | `planned`：M-LP-FP-003-MISS | `planned`：M-LP-FP-005-S1KILL、M-LP-RST-001-CLEAR | S1 占用反压声明冲突 `gap`：M-LP-RTL-11-BP（open） |
| 掩码/load128/冲突 | `planned`：M-LP-FP-007-MASK、M-LP-FP-006-CONFLICT | — | — | 定向覆盖单字节/连续/全掩码/load128 |
| miss 请求与确认 | `planned`：M-LP-FP-004-FIELDS | `planned`：M-LP-FP-004-SUPPRESS、M-LP-FP-008-GRANT | `planned`：M-LP-FP-005-S2KILL、M-LP-RTL-04-MISSKILL、M-LP-RTL-03-BTOT、M-LP-RTL-03-NONBTOT | 组合按 mshr_full/wbq/handled/grant/occupy_fail 分层 |
| coherence/BtoT | `planned`：M-LP-RTL-03-BTOT、M-LP-RTL-03-NONBTOT | — | — | 上游合法命令集合待确认，按 inferred 记录 |
| tag ECC | `planned`：M-LP-RTL-02-CE | — | `planned`：M-LP-RTL-02-UE | 干净/单/双比特三类码字定向覆盖 |
| 延迟错误与 evict | — | — | `planned`：M-LP-RTL-08-DELAYED | data CE/UE、coh!=3/3、TL denied/corrupt 定向组合 |
| mtrack/alias/set | `planned`：M-LP-RTL-06-MTRACK、M-LP-RTL-07-ADDR | — | — | 普通 load 与排除条件成对覆盖 |
| prefetch/flag/perf | `planned`：M-LP-RTL-09-FLAGS、M-LP-RTL-10-PERF | — | — | query_resp/instrtype=3/kill 成对抑制 |
| 多路重复 tag | `gap`：M-LP-RTL-01-MULTI | — | — | open：重复 tag 合法性与 one-hot/报错约束待设计 owner 确认 |

## 独立预期、观察与完成义务

- 已确认来源（`confirmed`）：`docs/spec/design/functional-points-load-pipe.md` 的 LP-FP-001..008；oracle 由该合同与独立地址/握手/数据拼接模型计算，不读取 DUT 输出生成 expected。
- 新 RTL 推导项（`inferred`）：LP-RST-001、LP-RTL-02..10；oracle 来自 `LoadPipe/inputs/reference/rtl-supplement.md` 与真实 RTL 公式，已标注待设计 owner 确认。SECDED 编码由外部码字生成器按 43-bit 码合同产生，错误分类用 0/1/2 比特翻转独立判定。
- 待确认项（`open`）：LP-RTL-01（重复 tag 多路命中合法性）与 LP-RTL-11（旧文档 S1 占用反压 vs 当前 RTL）；两者保留 deferred 场景与 `gap` 矩阵行，不制造正式覆盖命中。
- 观察相位：S0 接受沿检查 tag/meta read valid/idx 与 req_ready；S1 检查 tag/meta/bank 读请求与 bankMask/way_en；S2 检查 resp 与 miss_req 字段；S3 检查延迟错误/evict/flag 与两拍后的 perf 脉冲。响应无 valid 端口，按固定相位采样。
- 完成义务：每个 active 场景在真实 DUT 上执行并通过 `ut_check` 比较对应矩阵 id；同一事务在 S2 后结清、无额外未结请求；功能覆盖组按实际比较事件采样。`gap` 行不计入通过范围，硬件 verdict 保持 INCOMPLETE。

## 定向与抽样说明

大空间（vaddr/paddr/mask/cmd/coh 组合）采用定向边界加固定种子随机：定向覆盖单/多路命中、miss、load128、ECC 0/1/2 比特、coh 1/2/3、BtoT、S2 kill、延迟错误与 prefetch 条件；随机用例在合法域内抽样并用同一独立 oracle 比较，未声称穷举全笛卡尔积。

```yaml
kind: verification
dut: LoadPipe
behavior_matrix:
- id: M-LP-FP-001-TIMING
  scenario: S-LP-FP-001
  checkpoint: CK-LP-FP-001
  outcome: S0 接受→S1 采样→S2 固定两拍响应与字段
  status: planned
- id: M-LP-FP-002-ADDR
  scenario: S-LP-FP-002
  checkpoint: CK-LP-FP-002
  outcome: tag/meta idx 哈希与 miss addr/vaddr 对齐
  status: planned
- id: M-LP-FP-003-HIT
  scenario: S-LP-FP-003
  checkpoint: CK-LP-FP-003
  outcome: 四路单路命中 data 拼接与 way_en
  status: planned
- id: M-LP-FP-003-MISS
  scenario: S-LP-FP-003
  checkpoint: CK-LP-FP-003
  outcome: 无 tag 匹配 resp.miss=1
  status: planned
- id: M-LP-FP-004-FIELDS
  scenario: S-LP-FP-004
  checkpoint: CK-LP-FP-004
  outcome: miss 请求字段与 handled/mshr_id
  status: planned
- id: M-LP-FP-004-SUPPRESS
  scenario: S-LP-FP-004
  checkpoint: CK-LP-FP-004
  outcome: mshr_full/wbq_block/miss_handled 抑制与透传
  status: planned
- id: M-LP-FP-005-S1KILL
  scenario: S-LP-FP-005
  checkpoint: CK-LP-FP-005
  outcome: S1 kill 丢弃请求无 miss
  status: planned
- id: M-LP-FP-005-S2KILL
  scenario: S-LP-FP-005
  checkpoint: CK-LP-FP-005
  outcome: S2 kill 取消 miss 且无 mtrack
  status: planned
- id: M-LP-FP-006-CONFLICT
  scenario: S-LP-FP-006
  checkpoint: CK-LP-FP-006
  outcome: bank/rr 冲突输出反映输入
  status: planned
- id: M-LP-FP-007-MASK
  scenario: S-LP-FP-007
  checkpoint: CK-LP-FP-007
  outcome: mask/load128 bankMask 与 lqIdx 透传
  status: planned
- id: M-LP-FP-008-GRANT
  scenario: S-LP-FP-008
  checkpoint: CK-LP-FP-008
  outcome: grant_valid 控制 isSpecMiss 与 id
  status: planned
- id: M-LP-RST-001-CLEAR
  scenario: S-LP-RST-001
  checkpoint: CK-LP-RST-001
  outcome: 复位清除在途请求无残留
  status: planned
- id: M-LP-RTL-01-MULTI
  scenario: S-LP-RTL-01
  checkpoint: CK-LP-RTL-01
  outcome: 重复 tag 多路命中特征
  status: gap
  reason: LP-RTL-01 open：重复 tag 合法性与 one-hot/报错约束待设计 owner 确认；本轮只记录 RTL 特征
- id: M-LP-RTL-02-CE
  scenario: S-LP-RTL-02
  checkpoint: CK-LP-RTL-02
  outcome: 单比特 tag ECC correctable evict/ecc_replay
  status: planned
- id: M-LP-RTL-02-UE
  scenario: S-LP-RTL-02
  checkpoint: CK-LP-RTL-02
  outcome: 双比特 tag ECC uncorrectable error_delayed
  status: planned
- id: M-LP-RTL-03-BTOT
  scenario: S-LP-RTL-03
  checkpoint: CK-LP-RTL-03
  outcome: BtoT 候选 miss 字段与 occupy_fail 取消
  status: planned
- id: M-LP-RTL-03-NONBTOT
  scenario: S-LP-RTL-03
  checkpoint: CK-LP-RTL-03
  outcome: 非 BtoT occupy_fail 不取消
  status: planned
- id: M-LP-RTL-04-MISSKILL
  scenario: S-LP-RTL-04
  checkpoint: CK-LP-RTL-04
  outcome: 真实 miss S2 kill cancel/handled/mq_nack/mtrack
  status: planned
- id: M-LP-RTL-05-QUERY
  scenario: S-LP-RTL-05
  checkpoint: CK-LP-RTL-05
  outcome: spec_query_req 字段/grow 与 grant/id
  status: planned
- id: M-LP-RTL-06-MTRACK
  scenario: S-LP-RTL-06
  checkpoint: CK-LP-RTL-06
  outcome: mtrack S0/S2 有效条件与 way
  status: planned
- id: M-LP-RTL-07-ADDR
  scenario: S-LP-RTL-07
  checkpoint: CK-LP-RTL-07
  outcome: vaddrAlias/vaddrSet 与 banked addr/addr_dup
  status: planned
- id: M-LP-RTL-08-DELAYED
  scenario: S-LP-RTL-08
  checkpoint: CK-LP-RTL-08
  outcome: data/TL 延迟错误与 evict/clean_only
  status: planned
- id: M-LP-RTL-09-FLAGS
  scenario: S-LP-RTL-09
  checkpoint: CK-LP-RTL-09
  outcome: meta_prefetch/access/prefetch/latency flag 与 counter filter
  status: planned
- id: M-LP-RTL-10-PERF
  scenario: S-LP-RTL-10
  checkpoint: CK-LP-RTL-10
  outcome: perf_0..6 两拍延迟脉冲
  status: planned
- id: M-LP-RTL-11-BP
  scenario: S-LP-RTL-11
  checkpoint: CK-LP-RTL-11
  outcome: req_ready 与旧文档 S1 反压声明对比
  status: gap
  reason: LP-RTL-11 open：旧文档与当前 RTL 冲突，待设计 owner 确认
scenarios:
- id: S-LP-FP-001
  requirement: LP-FP-001
  stimulus: 复位后上游 LSU 在 S0 驱动 io_lsu_req_valid=1 且 io_tag_read_ready=1，同时提供合法 cmd/vaddr/mask/lqIdx；S1 驱动对应 tag/meta 响应与 8
    个 bank 原始数据。
  expected: S0 接受请求并输出 tag/meta read valid 与 idx；S1 输出 bank/meta 读请求；S2 输出与独立模型一致的 resp.data/miss/mshr_id/handled/meta_prefetch
    与 miss_req 字段；S0 到 S2 固定两拍。
  oracle: provided functional-points-load-pipe.md#LP-FP-001 与独立三级时序模型；不读取 DUT 输出生成期望。
  completion: 在 S0、S1、S2 保存快照并比较；随后一个观察周期无额外未结事务。
  status: active
- id: S-LP-FP-002
  requirement: LP-FP-002
  stimulus: 驱动带明确 vaddr 与一致 TLB 副本 paddr 的合法请求，分别构造 tag 命中与无匹配 miss。
  expected: S0 tag/meta idx 等于独立 dcache_index(vaddr)；S2 miss_req.addr 为 paddr 向下 64B 对齐、vaddr 与输入一致。
  oracle: provided functional-points-load-pipe.md#LP-FP-002 与独立地址函数。
  completion: S0 与 S2 快照比较完成且唯一事务结清。
  status: active
- id: S-LP-FP-003
  requirement: LP-FP-003
  stimulus: 对 way0..way3 分别构造 clean tag ECC、coh_state 非零的单路命中，并构造无 tag 匹配 miss；8 个 bank 数据取可区分值。
  expected: S1 way_en 为对应命中路 one-hot；S2 resp.miss=0 且 resp.data 为 bank0..bank7 拼接；无匹配时 resp.miss=1。
  oracle: provided functional-points-load-pipe.md#LP-FP-003；bank 拼接与 one-hot 由输入历史独立计算。
  completion: 逐路与 miss 共 5 个事务比较完成。
  status: active
- id: S-LP-FP-004
  requirement: LP-FP-004
  stimulus: 合法 miss 下分别组合 mshr_full=1、wbq_block_miss_req=1、miss_handled=0、miss_req_ready=0 与 miss_id 变化。
  expected: miss_req.valid=1 且 source/cmd/addr/vaddr/vaddrSet/vaddrAlias/coh/occupy_way/cancel/isSpecMiss 按输入与独立公式得到；mshr_full
    不抑制请求；wbq_block 清 handled；handled=ready&valid&~cancel&~wbq&miss_resp_handled；mshr_id 等于 miss_resp_id。
  oracle: provided functional-points-load-pipe.md#LP-FP-004 与独立握手公式。
  completion: 每个组合在 S2 比较并结清 miss 请求。
  status: active
- id: S-LP-FP-005
  requirement: LP-FP-005
  stimulus: 命中与 miss 请求分别在其 S1 周期置 s1_kill=1，或在其 S2 周期置 s2_kill=1；保留 kill=0 对照。
  expected: S1 kill 不产生 S2 有效响应与 miss 请求；S2 kill 使 cancel=1、handled=0 且不更新 mtrack_s2；下一笔不受影响。
  oracle: provided functional-points-load-pipe.md#LP-FP-005 与独立 kill 语义。
  completion: kill 与对照事务快照比较完成，后续观察周期无残留。
  status: active
- id: S-LP-FP-006
  requirement: LP-FP-006
  stimulus: 在 S2 分别置位 bank_conflict_slow 与 rr_bank_conflict_slow，并保留全零对照。
  expected: io_lsu_s2_bank_conflict 等于 bank_conflict_slow；io_lsu_s2_rr_bank_conflict 等于 rr_bank_conflict_slow。
  oracle: provided functional-points-load-pipe.md#LP-FP-006。
  completion: 三个组合的 S2 快照比较完成。
  status: active
- id: S-LP-FP-007
  requirement: LP-FP-007
  stimulus: 覆盖单字节、连续字节、全掩码与 load128Req=1 的不同 vaddr，并变化 lqIdx_flag/value。
  expected: S1 bankMask 与独立 mask/vaddr 公式一致；load128 覆盖 16B；addr/addr_dup 与输入地址副本一致；lqIdx 透传。
  oracle: provided functional-points-load-pipe.md#LP-FP-007 与独立掩码/地址公式。
  completion: 各 mask/load128/lqIdx 组合在 S1 比较完成。
  status: active
- id: S-LP-FP-008
  requirement: LP-FP-008
  stimulus: 对 miss 请求分别提供 specmiss=1 与 spec_query_grant_valid=0/1，以及 mshr_full=0/1 组合。
  expected: 仅 grant_valid=1 且无错误/取消时 miss_req.isSpecMiss=1；未 grant 时 isSpecMiss=0；miss_req.id 低 4 位等于 grant_bits。
  oracle: provided functional-points-load-pipe.md#LP-FP-008 与独立 grant 关联规则。
  completion: 每个组合在 S2 比较完成。
  status: active
- id: S-LP-RST-001
  requirement: LP-RST-001
  stimulus: 在途请求到达 S1/S2 或 S3 副作用周期拉高 reset，保持若干周期后释放，再发送新请求。
  expected: 复位释放后无旧请求的 miss_req_valid/mtrack_s2_valid/flag/evict/perf 残留；新请求可正常推进。
  oracle: RTL 异步复位合同（inferred）与独立清空期望。
  completion: 释放后观察多个周期无旧事务残留，并比较新请求。
  status: active
- id: S-LP-RTL-01
  requirement: LP-RTL-01
  stimulus: 构造单路匹配对照与两路以上重复 tag 且 coh 相同的请求。
  expected: way_en 为匹配位 OR；multi-hot 是否合法待设计 owner 确认。
  oracle: rtl-supplement.md#LP-RTL-01（inferred/open）；仅作 RTL 特征记录。
  completion: 确认规范前不作为正式验收依据；确认后补成对控制与断言。
  status: deferred
  reason: 重复 tag 激励系统合法性与应否 one-hot/报错待设计 owner 确认（LP-RTL-01 open）。
- id: S-LP-RTL-02
  requirement: LP-RTL-02
  stimulus: 同一 tag 构造 clean 码字、单比特翻转与双比特翻转，coh_state 非零。
  expected: clean 命中；单比特 correctable 排除命中路并触发 tag_evict 与 S3 ecc_replay_delayed；双比特 uncorrectable 触发 S3 error_delayed 且无 tag_evict；S2
    tag_error 使 cancel=1、handled=0、mq_nack=1。
  oracle: SECDED 独立分类（0/1/2 bit 翻转）与 rtl-supplement.md#LP-RTL-02（inferred）。
  completion: 三类码字在 S2/S3 快照比较完成。
  status: active
- id: S-LP-RTL-03
  requirement: LP-RTL-03
  stimulus: 构造 cmd=0x1、coh=1、clean 匹配 tag 的 BtoT 候选并配对 occupy_fail=0/1；另构造非 BtoT 请求 occupy_fail=1 对照。
  expected: BtoT 候选产生 miss valid/isBtoT=1/req_coh_state=1/occupy_way 命中路/cancel=0；occupy_fail=1 时 cancel=1/handled=0/mq_nack=1；非
    BtoT occupy_fail 不取消。
  oracle: rtl-supplement.md#LP-RTL-03 的许可索引表与 BtoT 条件（inferred）。
  completion: 三种组合在 S2 比较完成。
  status: active
- id: S-LP-RTL-04
  requirement: LP-RTL-04
  stimulus: 真实 miss 在 S2 施加 s2_kill，配对 ready/handled 与 kill=0/1，并随后发送下一笔请求。
  expected: kill 请求 cancel=1、handled=0、mq_nack=1、mtrack_s2_valid=0；未 kill 对照按普通 miss 处理；下一笔不受前笔 kill 影响。
  oracle: rtl-supplement.md#LP-RTL-02 的取消判据（inferred）。
  completion: S2 快照比较及后续周期清空观察完成。
  status: active
- id: S-LP-RTL-05
  requirement: LP-RTL-05
  stimulus: 在 S1 变化 io_specmiss、mshr_full、s1_kill 与 cmd，并在 S2 变化 grant_valid/bits。
  expected: spec_query_req_valid = specmiss&~mshr_full&s1_valid&~s1_kill；bits vaddr/paddr/grow 按独立 cmd 类别表；miss_req.id 与 grant_bits
    一致。
  oracle: RTL spec_query 公式与 rtl-supplement.md 的 cmd 类别（inferred）。
  completion: S1/S2 快照比较完成。
  status: active
- id: S-LP-RTL-06
  requirement: LP-RTL-06
  stimulus: 正常 load 命中/miss、load128、instrtype=3、cmd!=0 与 s2_kill 配对。
  expected: mtrack_s0_valid = s0_valid&~load128&cmd==0&instrtype==0；mtrack_s2_valid 仅在普通 load 命中、有许可、无错误无 kill 时有效；bits_vaddr/way
    与输入一致。
  oracle: RTL mtrack 条件公式（inferred）与独立输入历史。
  completion: 各组合在 S0/S2 比较完成。
  status: active
- id: S-LP-RTL-07
  requirement: LP-RTL-07
  stimulus: 选择不同高位 vaddr、vaddr_dup 与 paddr_dup 低 6 位，含 load128 与非 load128。
  expected: vaddrAlias 为 vaddr[47:12] 两两异或；vaddrSet={alias,vaddr[11:6]}；banked addr/addr_dup 按独立拼接公式；load128 低 4 位清零。
  oracle: RTL alias/set 与地址拼接公式（inferred）。
  completion: S1/S2 快照比较完成。
  status: active
- id: S-LP-RTL-08
  requirement: LP-RTL-08
  stimulus: 命中请求下注入 read_correctable/uncorrectable_delayed、extra_meta_resp TL denied/corrupt，并配对 coh=1/2/3。
  expected: correctable 触发 data_evict 与 ecc_replay；coh!=3 uncorrectable 触发 clean_only evict 与 ecc_replay；coh=3 uncorrectable
    与 TL 错误触发 error_delayed；tag_evict 仅 correctable-only 且无 kill。
  oracle: RTL 延迟错误/evict 公式与独立错误分类（inferred）。
  completion: 各注入组合在 S2/S3 比较完成。
  status: active
- id: S-LP-RTL-09
  requirement: LP-RTL-09
  stimulus: 命中请求下变化匹配路 extra_meta_resp prefetch、instrtype=3/0、counter_filter_query_resp=0/1 与 s2_kill。
  expected: meta_prefetch 为匹配路 prefetch OR；access_flag_write_valid 与 replace_access_valid 按条件；prefetch/latency flag 与 counter_filter
    query/enq 按 hit_prefetch[2:1] 与 query_resp 条件；instrtype=3 不写 access flag；kill 抑制 flag/replace。
  oracle: RTL flag/counter filter 条件公式（inferred）。
  completion: 各组合在 S2/S3 比较完成。
  status: active
- id: S-LP-RTL-10
  requirement: LP-RTL-10
  stimulus: 构造 s0 接受、replay 的 nack_data/nack_no_mshr/bank_conflict 分支与普通 miss/命中/prefetch 请求。
  expected: perf_0..6 为对应事件延迟两拍的单周期脉冲，脉冲值与独立事件模型一致。
  oracle: RTL perf 事件公式（inferred）。
  completion: 事件后连续多拍采样并逐脉冲比较。
  status: active
- id: S-LP-RTL-11
  requirement: LP-RTL-11
  stimulus: 在 S1 占用期间连续送入请求，并变化 tag_read_ready=0/1。
  expected: 记录当前 RTL req_ready=tag_read_ready 的实际行为，与旧文档 S1 占用反压声明对比。
  oracle: 旧文档 functional-points-load-pipe.md#LP-FP-001 与当前 RTL（冲突 open）。
  completion: 设计 owner 确认后确定验收判据；确认前不作通过/失败结论。
  status: deferred
  reason: 旧文档与当前 RTL 的 S1 占用反压声明冲突，待设计 owner 确认（LP-RTL-11 open）。
```
