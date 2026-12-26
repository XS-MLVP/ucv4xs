
# MainPipe 验证规格

本规格把 `docs/spec/design/MainPipe.md` 的 21 条要求展开为可执行场景、结果矩阵、独立预期来源、观察点、完成义务和残余。场景标签只声明关联，实际 PASS/FAIL 与 run/nodeid 由后续同轮运行和报告给出。

## 1. 合法域与独立预期来源

- 设计依据：`docs/spec/design/functional-points-main-pipe.md`（MP-FP-001..018，confirmed）与 `MainPipe/inputs/reference/rtl-supplement.md`（MP-RTL-01..03，inferred，候选域）。
- 独立 oracle：64B 行的字节数组模型（store 合并、掩码覆盖、refill 整行、probe 的 C 通道数据）；tag/meta/coh 状态模型（Trunk/Branch/Nothing/Dirty、BtoT 占用计数、LR/SC 保留集）；独立 AMO 语义（swap/add/各宽度 CAS 与比较前窗口）；独立地址索引函数（`hash(vaddr[47:12])` 与 `vaddr[11:6]`，按功能点 MP-FP-012 定义）；错误上报按 `errorSource`/`severity` 导出编码核对。
- expected 不读取 DUT 内部状态，不从 DUT 输出反推；tag/meta/data SRAM 响应由测试按独立模型生成（tag 码字用独立 SECDED 模型或固定合法码字；未确定时保留 inferred/gap）。
- 规范缺失或候选项（local_evict 并发/仲裁、ECC retry、伪错误注入、`tl_error` 注入时序、sms/bloom_filter、replace_block、真实跨模块握手）不按猜测变绿，保持 deferred/out-of-domain 并在第 4 节列残余。

## 2. 行为族 × 结果域矩阵

| 行为族 | 正常完成 | 部分/边界 | 反压/重放 | 错误/异常 | 范围外 |
|---|---|---|---|---|---|
| store | S-STORE-HIT（合并/id） | S-STORE-MASK（整 bank/部分/整行）、S-BTOT（增长） | S-STORE-REPLAY、S-BTOT（拒绝） | S-STORE-MISS（MSHR） | 真实跨模块握手（S-XMOD-OOD） |
| atomic | S-AMO-HIT、S-AMO-CAS（匹配） | S-AMO-CAS（不等/宽度） | S-AMO-MISS（反压 replay） | S-AMO-MISS（完成） | tl_error 注入时序（S-TLERR-OOD） |
| probe/local_evict | S-PROBE-DEGRADE、S-PROBE-MISS、S-LOCALEVICT | S-LOCALEVICT-WAY（取消选路） | S-LOCALEVICT-DONE（wb_ready 阻塞） | S-EXTRAERR、S-ECC | local_evict 并发（S-LOCALEVICT-CONC deferred） |
| refill/flag | S-REFILL、S-PREFETCH | S-REFILL-ERR（清零/透传） | — | S-REFILL-ERR（io_error） | sms/bloom_filter（S-PREFETCH-OOD）、跨模块握手（S-XMOD-OOD） |
| address/way | S-ADDR（set/way 边界） | S-ADDR | — | — | replace_block（S-REPLACE-OOD） |
| lrsc | S-LRSC（SC 匹配） | S-LRSC（不匹配/清除） | — | S-LRSC（无预留） | — |
| pipeline | S-SAMESET（有序完成） | S-SAMESET（skid 反压） | — | — | — |

## 3. 观察点、禁止副作用与完成义务

- 每个场景通过 Toffee env 在公开端口驱动请求/响应，并在真实握手沿保存不可变快照；checker 调用 `ut_check("<matrix-id>", expected=..., actual=...)` 逐笔比较。
- 必须检查的禁止副作用：store/AMO/refill 写路径的 `tag_write`/`meta_write`/`data_write` 有无与字段；probe miss/local_evict 不产生普通 `probe_resp`；LR/SC 失败不写 data；AMO miss 被接收当拍不返回 `atomic_resp`。
- 完成义务：每笔已接受事务在有限观察窗口内按合同结清（响应一次、无重复、无残留）；有响应的场景逐字段比较，不仅看 valid；反压场景核对 stall 期间不误完成、释放后单次完成。
- 观察限制：`store_hit_resp.miss` 未导出（以 miss_req 与同 id hit_resp 间接核对）；`probe_resp.id` 为 3 位而请求 id 为 6 位；local_evict 候选域以 S1/S2/S3 可见输出和 wb/evict_done 核对。
- 覆盖实现待 7.x/8.x 阶段建立，覆盖 bin 只在行为比较成功后采样；场景名不代替采样。

## 3.1 基础 API 最小合法事务与独立判据

- store 最小合法事务：`StoreRequest(vaddr, addr, data, mask, id)`，掩码非零；实际接受以 `io_store_req_valid && io_store_req_ready` 沿为准，响应以 `io_store_hit_resp_valid`/`io_data_write_valid` 的真实快照按 64B 行模型比较。
- atomic/probe/refill/prefetch 事务分别由 `AtomicRequest`、`ProbeRequest`、`RefillRequest+RefillInfo`、`PrefetchRequest` 表达；构造器校验位宽、未知/缺失字段，local_evict 候选域校验 way one-hot、64B 对齐、cmd=0x10/probe_param=2/need_data=1/id 低 3 位。
- 发出（submit 前配置）、被接受（`submit_*` 返回的接受快照）、返回响应（`wait_*`/`observe` 返回首个有效快照）和结束（有限观察窗 `settle`，不清债、不自动补响应）四件事分开记录。

## 4. 残余与待确认

| 项 | 类别 | 影响 | 证据/关闭条件 | 承接/下一动作 |
|---|---|---|---|---|
| local_evict 并发/仲裁、ECC retry | 缺合同（deferred） | MP-RTL-01..03 候选域不能证明系统级并发 | rtl-supplement.md 声明待设计方确认 | 需设计方提供合同；当前保留 deferred/gap |
| local_evict 受 S016 类 extra_meta 错误相关历史失败影响 | 待复现 | 可能产生真实 FAIL | 需本轮真实 DUT 定向复现与 WaveInfo 归因 | 保留 FAIL，不豁免 |
| pseudo_* 伪错误注入 | 范围外（out-of-domain） | 未证明注入路径 | functional-points-main-pipe.md 未纳入本轮 | DCache 顶层/后续 |
| tl_error 注入时序 | 范围外 | 未证明响应错误注入时序 | 同上 | DCache 顶层/后续 |
| sms/bloom_filter 预取、replace_block | 范围外 | 未证明专用预取/替换路径 | 同上 | 后续专项 |
| WBQ/MissQueue 真实跨模块握手 | 范围外 | 单 DUT UT 只覆盖接口契约 | 同上 | DCache 顶层用例 |

```yaml
kind: verification
dut: MainPipe
scenarios:
- id: S-STORE-HIT
  requirement: MP-FP-001
  stimulus: 复位后在 store_req 握手沿提交合法 store，测试提供已驻留 way 的 tag/meta（Trunk 或 Dirty）与行数据响应
  expected: S3 data_write 按掩码与原行合并，store_hit_resp 对该事务只出现一次且 id 匹配，不写 tag；仅 coh 变化时 meta_write 更新对应 set/way
  oracle: 独立 64B 行字节模型与 coh 状态表（functional-points-main-pipe.md#MP-FP-001）
  completion: 比较 data_write、store_hit_resp 与 meta/tag 写，并在有限观察窗口内确认无额外响应或写副作用
  status: active
- id: S-STORE-MASK
  requirement: MP-FP-002
  stimulus: 分别提交整 8B 字覆盖、单字节部分覆盖与整行 64B 全 1 掩码的合法 store_req
  expected: 每个被写 bank 均整 bank 覆盖时不发 data_readline；存在部分覆盖 bank 时发 data_readline 且 rmask 仅含这些 bank，S3 写回保留未掩码字节
  oracle: 独立 bank 全覆盖判据与 64B 行合并模型（MP-FP-002）
  completion: 对三种掩码形态逐笔核对 data_readline.valid/rmask 与合并后整行字节
  status: active
- id: S-STORE-MISS
  requirement: MP-FP-003
  stimulus: 提交 tag 不匹配或 coh 无写权限的合法 store_req，令 miss_req_ready=1 并观察 miss_req 与 hit_resp
  expected: S2 的 miss_req 带 64B 对齐 addr、原 vaddr、store_data/store_mask/source/cmd/id；整行全 1 时 full_overwrite=1；S3 返回同 id 的 store_hit_resp
    且不产生 data_write
  oracle: MP-FP-003 字段合同与独立请求历史记录
  completion: 逐字段比较 miss_req 与 hit_resp.id，并确认无 data_write/tag_write/meta_write
  status: active
- id: S-STORE-REPLAY
  requirement: MP-FP-004
  stimulus: 在 store miss 路径分别设置 miss_req_ready=0 或 wbq_block_miss_req=1，保持合法请求后释放
  expected: S2 产生带原 id 的 store_replay_resp，不产生 store_hit_resp 且无写副作用
  oracle: MP-FP-004 replay 合同与独立 id 记录
  completion: 核对 replay 响应 id、hit_resp 保持无效与无写副作用，释放后仍能按合同处理
  status: active
- id: S-AMO-HIT
  requirement: MP-FP-005
  stimulus: 对命中行提交合法 AMO swap 与 add 请求（各 word_idx/amo_mask 样本）
  expected: atomic_resp 返回包含目标字的 16B 原值窗口且 miss=0/replay=0；S3 data_write 写 ALU 结果并按 bank 掩码保留未掩码字节
  oracle: 独立 16B 行窗口与 AMOALU 语义（swap/add、字节掩码），MP-FP-005
  completion: 逐字节比较响应窗口与写回行，核对原子响应只出现一次
  status: active
- id: S-AMO-MISS
  requirement: MP-FP-006
  stimulus: 提交命中失败/无权限的合法 AMO miss 并由测试提供 refill_info 完成；另做 miss_req_ready=0 反压样本
  expected: 被接收的 AMO miss 当拍不返回 atomic_resp；refill 完成后只返回一次 atomic_resp（miss=0、replay=0、data 为操作前窗口并写回 ALU）；反压时 atomic_resp.valid=1、miss=1、replay=1、data=0
  oracle: MP-FP-006 合同与独立 16B 原窗口模型
  completion: 核对 miss_req 字段、响应次数/相位/字段与写回数据，确认无重复响应
  status: active
- id: S-AMO-CAS
  requirement: MP-FP-014
  stimulus: 提交 AMOCAS B/H/W/D/Q 的相等与不相等样本，覆盖目标宽度与 amo_mask
  expected: 相等时按宽度写 amo_data（B/H/W/D 按 bank 合并，Q 覆盖 16B 窗口）；不相等不产生 data_write；atomic_resp.data 始终为比较前窗口
  oracle: 独立宽度比较与写回模型（MP-FP-014）
  completion: 逐笔比较 atomic_resp.data 与 data_write 的有无/字节，确认匹配与不匹配两向
  status: active
- id: S-BTOT
  requirement: MP-FP-015
  stimulus: store 命中 Branch 行，分别在 set 中 BtoT 占用数为 0 与已满 3 的合法前态提交请求
  expected: 可增长时 miss_req.isBtoT=1 且 s2_next_evict_way 指向最低空闲 way；已满时 miss_req.cancel=1 并产生带 id 的 store_replay_resp
  oracle: 独立 BtoT 占用计数与 way 选择规则（MP-FP-015）
  completion: 比较 isBtoT/cancel/occupy_way 与 next_evict_way/replay 响应
  status: active
- id: S-PROBE-DEGRADE
  requirement: MP-FP-007
  stimulus: 对命中行按 probe_param（toT/toB/toN）与 probe_need_data、coh（Dirty/Branch/Trunk）提交合法 probe_req
  expected: 按独立 coh 降级表产生 meta_write 与 wb（param/voluntary=0/hasData/数据/块地址）；脏行 hasData=1，need_data=1 时干净行也带整行数据；coh 未变化时不写
    meta
  oracle: 独立 coh 降级表与 64B 行数据（MP-FP-007）
  completion: 逐字段比较 wb 与 meta_write，确认仅实际变化时写 meta 且数据来自行模型
  status: active
- id: S-PROBE-MISS
  requirement: MP-FP-008
  stimulus: 提交 tag 不匹配的合法 probe_req
  expected: wb 返回 NtoN 且 hasData=0，不产生 meta_write/tag_write/data_write
  oracle: MP-FP-008 合同
  completion: 核对 wb.param/hasData 与所有写输出无效
  status: active
- id: S-LOCALEVICT
  requirement: MP-RTL-01
  stimulus: 按 rtl-supplement 候选域提交单笔在途 local_evict=1 probe_req，覆盖 data/tag 与 one-hot way_en，测试提供稳定 meta/tag/data 响应
  expected: 请求按候选编码被接受并在 S1/S2/S3 跟踪到对应事务，产生相应写回与 evict_done（按 MP-RTL-03 判定），不产生普通 probe_resp
  oracle: MainPipe/inputs/reference/rtl-supplement.md#MP-RTL-01（inferred）
  completion: 记录输入握手、S1/S2/S3 可见输出与 wb/evict_done，按候选规格比较，保留推断状态
  status: active
- id: S-LOCALEVICT-CONC
  requirement: MP-RTL-01
  stimulus: 在 local_evict 与普通 probe/replace/miss 并发或多路条件下的合法输入（合同未确认）
  expected: 并发仲裁/ECC retry 语义尚无独立合同
  oracle: pending designer confirmation
  completion: 需设计方确认并给出独立判据后才能关闭
  status: deferred
  reason: local_evict 并发/仲裁与 ECC reentry 的外部合同未确认（rtl-supplement.md 声明）
- id: S-LOCALEVICT-WAY
  requirement: MP-RTL-02
  stimulus: local_evict 指定有效/无效 way 并在其它有效 way 放不同 tag/coh/data 作干扰；另做 clean_only=0/1 与所选 extra_meta 错误组合
  expected: 所选有效 way 且未命中 clean_only&selected_error 时 S1 hit_way_en 等于请求 one-hot；否则为 0；data_readline.way 与数据来自所选路；clean_only
    两方向形成可区分差异
  oracle: rtl-supplement.md#MP-RTL-02（inferred）与独立 way 数据模型
  completion: 核对 S1 hit_way_en、data_readline.way、所选 way 数据与取消选路，保留推断依据
  status: active
- id: S-LOCALEVICT-DONE
  requirement: MP-RTL-03
  stimulus: local_evict 选中 coh=0 / coh!=0 的有效元数据，分别在 wb_ready=0 保持至少两个 S3 周期后释放，覆盖 data/tag 两种被逐出类型
  expected: coh=0 不等待 wb_ready 直接退休；coh!=0 在 wb_ready=0 时不完成，释放后单次 io_evict_done_valid 且 payload=local_evict_tag；普通 probe_resp
    不产生
  oracle: rtl-supplement.md#MP-RTL-03（inferred）与独立 wb 握手记录
  completion: 记录 wb valid/ready、stall 周期与 evict_done，比较单次退休和 payload
  status: active
- id: S-REFILL
  requirement: MP-FP-009
  stimulus: 提交合法 refill_req 并与测试提供的 refill_info（整行数据、全 1 mask、load/store 来源、不同 set/way）握手
  expected: S3 写 tag(paddr[47:12]、replacer way、set)、整行 data、meta（load→Trunk，store→Dirty），输出 s3_refill_resp 并按来源写 access/prefetch/latency
    flag
  oracle: 独立行/标签模型与 MP-FP-009 合同
  completion: 逐字段比较 tag/data/meta/flag 写与 s3_refill_resp，确认 replace_access 参数匹配
  status: active
- id: S-REFILL-ERR
  requirement: MP-FP-010
  stimulus: 在合法 refill 完成下分别给出 error_tl_denied/corrupt 的 00/01/10/11 组合
  expected: 错误位原样写入 error_flag_write 并产生一拍 io_error.valid（错误非零时），00 时 error_flag 清零；错误来源/严重度按导出编码核对
  oracle: MP-FP-010 合同与独立错误组合表
  completion: 比较 error_flag_write 与 io_error.valid/errorSource/severity，确认无遗漏拍或重复
  status: active
- id: S-PREFETCH
  requirement: MP-FP-011
  stimulus: 提交合法 prefetch 请求（命中与 miss，覆盖 pf_source 取值）并由测试完成对应 refill_info
  expected: 命中只更新 access_flag_write；miss 以 source=PREFETCH_SOURCE、cmd=M_PFR、pf_source 透传进入 miss_req，refill 安装时写 prefetch_flag_write
    来源与 access flag
  oracle: MP-FP-011 合同与独立请求/来源记录
  completion: 比较命中 flag 写、miss_req 字段与 refill flag 写
  status: active
- id: S-ADDR
  requirement: MP-FP-012
  stimulus: 选择 set 0/低位/高位/255 与 way 0..3 的地址执行 store/refill，并由测试固定 replacer 返回 way
  expected: tag/meta 读 index 等于独立地址索引函数结果；store 命中 way_en 为命中 way one-hot；refill 的 replace_access set/way 与 replace_way 驱动的
    tag/data/meta way_en 一致
  oracle: 独立地址分解函数与 one-hot way 规则（MP-FP-012）
  completion: 逐字段比较读 idx、replace_access/way 与各写 way_en
  status: active
- id: S-LRSC
  requirement: MP-FP-013
  stimulus: 依次执行 M_XLR 命中、匹配块地址的 M_XSC、不同块地址的 M_XSC 以及 invalid_resv_set 后 M_XSC
  expected: LR 返回窗口数据不写数据并建立保留集（valid=1、block_lr=1）；匹配 SC 写回 4 bank 字并清除保留集；不匹配或已清除时 SC 仍响应但不写数据
  oracle: 独立保留集模型与 MP-FP-013 合同
  completion: 核对每次响应 data、data_write 有无、lrsc_locked_block/update_resv_set/block_lr
  status: active
- id: S-EXTRAERR
  requirement: MP-FP-016
  stimulus: 在命中 way 的 extra_meta_resp 中置 error_tl_denied 或 error_tl_corrupt，提交合法 probe/store
  expected: S2 汇入错误并在 S3 产生一拍 io_error.valid（非 BEU 来源语义按导出编码核对），probe 仍按合同完成降级/写回
  oracle: MP-FP-016 合同与独立 coh 降级模型
  completion: 核对 io_error 字段/拍数与 probe 完成输出，保留与 S016 历史失败的对照记录
  status: active
- id: S-ECC
  requirement: MP-FP-017
  stimulus: 分别向 tag_resp 提供 ECC 错误码字与在 data_resp/ecc 置 readline 错误，提交合法 probe
  expected: tag ECC 错误按 probe miss 处理（NtoN、wb.corrupt=1）；data ECC 错误使写回行 corrupt=1；两者产生 io_error.valid 且 BEU 来源语义、paddr 为块地址
  oracle: MP-FP-017 合同与独立错误响应模型
  completion: 比较 wb.param/corrupt、io_error 字段与 paddr
  status: active
- id: S-SAMESET
  requirement: MP-FP-018
  stimulus: 对同一 set 背靠背提交两笔合法 store_req（不同 id/数据）
  expected: 第一笔占用冲突时 store_req_ready 拉低、第二笔保持到释放后按序接受；两次 store_hit_resp id 与各自写回索引对应
  oracle: MP-FP-018 合同与独立请求 id/索引记录
  completion: 核对 ready 握手序列、两次响应 id 与 data/meta 写对应关系
  status: active
- id: S-PSEUDO-OOD
  requirement: MP-FP-017
  stimulus: 伪错误注入寄存器路径（本轮不驱动）
  expected: 不在本轮范围
  oracle: functional-points-main-pipe.md 未纳入本轮范围
  completion: 由上层或后续专项验证
  status: out-of-domain
  reason: pseudo_* 注入时序明确未纳入本轮单 DUT 范围
- id: S-PREFETCH-OOD
  requirement: MP-FP-011
  stimulus: sms/bloom_filter 预取请求路径（本轮不驱动）
  expected: 不在本轮范围
  oracle: functional-points-main-pipe.md 未纳入本轮范围
  completion: 由顶层/后续专项验证
  status: out-of-domain
  reason: sms/bloom_filter 预取未纳入本轮范围
- id: S-REPLACE-OOD
  requirement: MP-FP-012
  stimulus: replace_block 专用替换路径（本轮不驱动）
  expected: 不在本轮范围
  oracle: functional-points-main-pipe.md 未纳入本轮范围
  completion: 由后续专项验证
  status: out-of-domain
  reason: replace_block 专用路径未纳入本轮范围
- id: S-XMOD-OOD
  requirement: MP-FP-009
  stimulus: 与 WBQ/MissQueue 真实跨模块握手（本轮由测试提供受控接口响应）
  expected: 不在单 DUT UT 范围
  oracle: functional-points-main-pipe.md 未纳入本轮范围
  completion: 由 DCache 顶层用例验证
  status: out-of-domain
  reason: 真实跨模块握手由 DCache 顶层承接
- id: S-TLERR-OOD
  requirement: MP-FP-006
  stimulus: refill 后 tl_error 对 atomic_resp/store_hit_resp 的注入时序（本轮不驱动）
  expected: 不在本轮范围
  oracle: functional-points-main-pipe.md 未纳入本轮范围
  completion: 由后续专项验证
  status: out-of-domain
  reason: tl_error 注入时序未纳入本轮范围
behavior_matrix:
- id: M-001-MERGE
  scenario: S-STORE-HIT
  checkpoint: CK-MP-001
  outcome: store 命中合并写回并返回匹配 id，不写 tag
  status: planned
- id: M-001-COH
  scenario: S-STORE-HIT
  checkpoint: CK-MP-001
  outcome: Trunk→Dirty 仅产生 meta_write
  status: planned
- id: M-002-NOREAD
  scenario: S-STORE-MASK
  checkpoint: CK-MP-002
  outcome: 整 bank 覆盖不发起 data_readline
  status: planned
- id: M-002-PARTIAL
  scenario: S-STORE-MASK
  checkpoint: CK-MP-002
  outcome: 部分 bank 触发 data_readline 且保留未掩码字节
  status: planned
- id: M-002-FULLLINE
  scenario: S-STORE-MASK
  checkpoint: CK-MP-002
  outcome: 整行 64B 掩码覆盖写回
  status: planned
- id: M-003-FIELDS
  scenario: S-STORE-MISS
  checkpoint: CK-MP-003
  outcome: miss_req 字段/full_overwrite 与同 id hit_resp
  status: planned
- id: M-004-MQBLOCK
  scenario: S-STORE-REPLAY
  checkpoint: CK-MP-004
  outcome: miss_req_ready=0 产生 replay 且无 hit_resp
  status: planned
- id: M-004-WBQBLOCK
  scenario: S-STORE-REPLAY
  checkpoint: CK-MP-004
  outcome: wbq_block_miss_req=1 产生 replay 且无写副作用
  status: planned
- id: M-005-SWAP
  scenario: S-AMO-HIT
  checkpoint: CK-MP-005
  outcome: swap 返回旧 16B 窗口并写新值
  status: planned
- id: M-005-ADDMASK
  scenario: S-AMO-HIT
  checkpoint: CK-MP-005
  outcome: add 按 bank 掩码合并未覆盖字节
  status: planned
- id: M-006-MISS
  scenario: S-AMO-MISS
  checkpoint: CK-MP-006
  outcome: 被接收 miss 当拍无响应，refill 后唯一响应 miss=0 replay=0 data=原窗口
  status: planned
- id: M-006-REPLAY
  scenario: S-AMO-MISS
  checkpoint: CK-MP-006
  outcome: MQ 反压返回 miss=1 replay=1 data=0
  status: planned
- id: M-014-MATCH
  scenario: S-AMO-CAS
  checkpoint: CK-MP-014
  outcome: CAS 相等按宽度/掩码写回
  status: planned
- id: M-014-MISMATCH
  scenario: S-AMO-CAS
  checkpoint: CK-MP-014
  outcome: CAS 不等不写 data 且响应返回比较前窗口
  status: planned
- id: M-015-GROW
  scenario: S-BTOT
  checkpoint: CK-MP-015
  outcome: Branch 增长 isBtoT=1 且 next_evict_way 指向最低空闲 way
  status: planned
- id: M-015-BLOCK
  scenario: S-BTOT
  checkpoint: CK-MP-015
  outcome: 3 个 BtoT 时 cancel=1 并产生 replay
  status: planned
- id: M-007-DIRTY
  scenario: S-PROBE-DEGRADE
  checkpoint: CK-MP-007
  outcome: 脏行降级 wb 参数/数据/hasData 与 meta 更新
  status: planned
- id: M-007-CLEAN
  scenario: S-PROBE-DEGRADE
  checkpoint: CK-MP-007
  outcome: 干净行 need_data 与 coh 未变不写 meta
  status: planned
- id: M-008-MISS
  scenario: S-PROBE-MISS
  checkpoint: CK-MP-008
  outcome: probe miss 返回 NtoN、hasData=0、无 meta 写
  status: planned
- id: M-019-DATA
  scenario: S-LOCALEVICT
  checkpoint: CK-MP-019
  outcome: data local_evict 接受并按候选域完成
  status: planned
- id: M-019-TAG
  scenario: S-LOCALEVICT
  checkpoint: CK-MP-019
  outcome: tag local_evict 接受并按候选域完成
  status: planned
- id: M-019-CONC
  scenario: S-LOCALEVICT-CONC
  checkpoint: CK-MP-019
  outcome: local_evict 并发/仲裁（合同未确认）
  status: gap
  reason: local_evict 并发与仲裁外部合同未确认；rtl-supplement 声明待设计方确认后补
- id: M-020-SELECT
  scenario: S-LOCALEVICT-WAY
  checkpoint: CK-MP-020
  outcome: 指定有效 way 选中并读取其数据
  status: planned
- id: M-020-INVALID
  scenario: S-LOCALEVICT-WAY
  checkpoint: CK-MP-020
  outcome: 所选无效 way 取消选路
  status: planned
- id: M-020-CLEANERR
  scenario: S-LOCALEVICT-WAY
  checkpoint: CK-MP-020
  outcome: clean_only 与所选 extra_meta 错误两方向选路差异
  status: planned
- id: M-021-COH0
  scenario: S-LOCALEVICT-DONE
  checkpoint: CK-MP-021
  outcome: coh=0 不等待 wb_ready 直接退休
  status: planned
- id: M-021-STALL
  scenario: S-LOCALEVICT-DONE
  checkpoint: CK-MP-021
  outcome: coh!=0 stall 时不完成，释放后单次 evict_done
  status: planned
- id: M-021-TAGBITS
  scenario: S-LOCALEVICT-DONE
  checkpoint: CK-MP-021
  outcome: evict_done payload=local_evict_tag 且无普通 probe resp
  status: planned
- id: M-009-LOAD
  scenario: S-REFILL
  checkpoint: CK-MP-009
  outcome: load refill 安装 Trunk tag/data/meta 与 s3_refill_resp
  status: planned
- id: M-009-STORE
  scenario: S-REFILL
  checkpoint: CK-MP-009
  outcome: store refill 安装 Dirty 及 flags
  status: planned
- id: M-010-ERR
  scenario: S-REFILL-ERR
  checkpoint: CK-MP-010
  outcome: denied/corrupt 透传写 error_flag 并上报 io_error
  status: planned
- id: M-010-CLEAR
  scenario: S-REFILL-ERR
  checkpoint: CK-MP-010
  outcome: 无错误 refill 写清零 error flag
  status: planned
- id: M-011-HIT
  scenario: S-PREFETCH
  checkpoint: CK-MP-011
  outcome: prefetch 命中只写 access flag
  status: planned
- id: M-011-MISS
  scenario: S-PREFETCH
  checkpoint: CK-MP-011
  outcome: prefetch miss 字段与 refill prefetch flag 来源
  status: planned
- id: M-012-IDX
  scenario: S-ADDR
  checkpoint: CK-MP-012
  outcome: set 边界地址索引与 way one-hot/replace 选择
  status: planned
- id: M-013-LR
  scenario: S-LRSC
  checkpoint: CK-MP-013
  outcome: LR 命中返回窗口、不写数据、建立保留集
  status: planned
- id: M-013-SC
  scenario: S-LRSC
  checkpoint: CK-MP-013
  outcome: SC 匹配写回并清除保留集
  status: planned
- id: M-013-SCFAIL
  scenario: S-LRSC
  checkpoint: CK-MP-013
  outcome: SC 不匹配或已清除时响应但无写数据
  status: planned
- id: M-016-ERR
  scenario: S-EXTRAERR
  checkpoint: CK-MP-016
  outcome: extra_meta 错误产生 io_error 且 probe 仍完成
  status: planned
- id: M-017-TAG
  scenario: S-ECC
  checkpoint: CK-MP-017
  outcome: tag ECC 错误按 probe miss + corrupt 写回 + BEU 上报
  status: planned
- id: M-017-DATA
  scenario: S-ECC
  checkpoint: CK-MP-017
  outcome: data readline ECC 错误写回 corrupt + BEU 上报
  status: planned
- id: M-018-SKID
  scenario: S-SAMESET
  checkpoint: CK-MP-018
  outcome: 同 set 背靠背 store 被 skid 反压后按序完成
  status: planned
- id: M-017-PSEUDO
  scenario: S-PSEUDO-OOD
  checkpoint: CK-MP-017
  outcome: pseudo_* 伪错误注入时序（范围外）
  status: out-of-domain
  reason: 未纳入本轮单 DUT 范围，由 DCache 顶层/后续承接
- id: M-011-SMS
  scenario: S-PREFETCH-OOD
  checkpoint: CK-MP-011
  outcome: sms/bloom_filter 预取路径（范围外）
  status: out-of-domain
  reason: 未纳入本轮范围，由顶层/后续承接
- id: M-012-REPLBLOCK
  scenario: S-REPLACE-OOD
  checkpoint: CK-MP-012
  outcome: replace_block 专用路径（范围外）
  status: out-of-domain
  reason: 未纳入本轮范围，由后续专项承接
- id: M-009-XMOD
  scenario: S-XMOD-OOD
  checkpoint: CK-MP-009
  outcome: WBQ/MissQueue 真实跨模块握手（范围外）
  status: out-of-domain
  reason: 由 DCache 顶层用例承接
- id: M-006-TLERR
  scenario: S-TLERR-OOD
  checkpoint: CK-MP-006
  outcome: refill 后 tl_error 注入时序（范围外）
  status: out-of-domain
  reason: 未纳入本轮范围，由后续专项承接
```
