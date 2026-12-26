
# LoadPipe RTL 静态候选审查

## 逐源与待确认事项

本阶段按 `guide_doc/ut_static_review.md`、`guide_doc/ut_waveform.md` 与
`guide_doc/ut_contracts.md` 的 derive 路径，对 `ut_project/results/input_inventory.json`
盘点的 4 份 RTL/设计源码逐份阅读真实源文件，并与
`ut_project/docs/spec/design/LoadPipe.md` 中的 LP-REQ-001..010、OBS-001..013 及
`ext/toffee-ut/observation-precision` 的三向核对方法对照。本轮 `UTProject(action="inspect")`
确认 4 份源码路径与 SHA-256 仍与 inventory 一致，未发生源版本变化。

动态复核以当前签名全量 `results/20261225T115516Z-db93080f`（`full_selection=true`，
25/25 PASS，functional coverage 3/3 组 100%）为现有原件，按 triage-and-evidence 方法
逐候选核对合法可达性、独立要求与真实 run/nodeid。该全量未采集到原生波形
（`cases.json` 的 `waveform_errors` 记录 `Native DUT produced no waveform; check trace
build and registration before simulation`），因此本阶段不声称任何 `rtl` 根因，也不填写
`waveform_evidence`。10 个候选中 8 个保持 `unconfirmed`、1 个为 `out-of-domain`、
1 个为 `ruled-out`；没有候选同时具备合法输入、已确认 requirement、失败 nodeid 与
waveform_evidence 的 `rtl` 条件。

```yaml
kind: static_review
dut: LoadPipe
sources:
  - path: LoadPipe/LoadPipe.sv
    review: >-
      逐段阅读生成顶层 L46-L193 端口表、L204-L217 s0 地址与 bank 掩码、L219-L250 tag ECC 与
      way 匹配、L251-L346 grow/cancel/miss 控制、L391-L402 异步复位与 valid 链、L403-L515
      S0/S1 流水寄存、L516-L613 S2/S3 寄存与旁路、L705-L921 输出与 ECC 实例。核对要点：
      复位只清 s1_valid/s2_valid/s2_valid_dup；resp.miss 仅取 real_miss；s2_kill 不压低
      miss_req.valid 而置 cancel；banked_data_read.valid 不受 s1_kill 门控；req_ready 仅等于
      tag_read_ready；conflict 输出为组合直通；data_evict 不受 s3_kill 门控；isSpecMiss 直接
      使用原始 grant_valid；Scala 源码中的多条断言未保留。详细候选见下方 candidates。
      动态复核引用签名全量 results/20261225T115516Z-db93080f 的逐候选 nodeid 与缺失合同。
  - path: LoadPipe/DCacheEccDetect_160.sv
    review: >-
      阅读 L1-L47 全部逻辑：6 组 syndrome 奇偶校验、uncorrectable_1 全字奇偶、
      uncorrectable_2 与 io_valid 门控、io_correctable/io_uncorrectable 分类及 io_errorMask
      位选择。SEC-DED 分类与 parity+syndrome 语义一致；io_errorMask 在 LoadPipe.sv 中未连接
      (unused)，不影响 tag 匹配的 valid/correctable/uncorrectable 三路输出。未发现独立可证伪
      候选；合法 ECC 编码合同仍是 OBS-010 缺口，需外部确认后构造合法 tag_resp 激励。
  - path: LoadPipe/LoadPipe.scala
    review: >-
      阅读全部 745 行：DCacheLoadIO/DCacheWordIO 接口、S0-S3 流水寄存器与握手
      (L103-L198, L328-L365, L404-L444, L578-L638)、tag 匹配与权限 (L202-L321)、miss/
      specmiss/响应输出 (L451-L571)、ECC 与旁路输出 (L612-L673)。与生成顶层对照确认：源
      req.ready 含 meta_read.ready && tag_read.ready && s1_ready 与 nack 分支，生成顶层只保留
      tag_read_ready；源响应含 valid/ready、replay、real_way_en、id、pc、lqIdx、pf_source 等
      字段，生成顶层缺失；s2_kill 以 cancel 位表达；assertion L103/L276/L478-L481/L559-L561/
      L571 未在生成 RTL 保留。另注意 L396-L399 的 s2_grow_perm_btot 在 S1 RegEnable 中引用
      s2_wpu_pred_fail，生成顶层 enWPU=false 路径已优化掉该信号。相关差异已作为候选或规格缺口。
  - path: LoadPipe/DCacheWrapper.scala
    review: >-
      阅读参数与地址辅助函数 (L41-L396)、DCacheLoadIO 定义 (L681-L696) 及 LoadPipe 实际接线
      (L1121, L1162-L1200, L1289-L1294, L1352-L1362, L1433-L1469, L1475-L1485, L1584-L1600,
      L1611-L1614, L1766-L1767)。确认：ldu 实例化并接 tag/meta/extra_meta/banked_data 阵列；
      nack 恒为 false.B；load128Req 取 lsu.load.is128Req；tag_read.ready 来自 !tag_write_intend
      而 meta_read.ready 来自 meta 阵列；dwpu 端口在生成顶层被裁剪；wbq/conflict 与
      spec_query 通过 wrapper 接线。作为源码意图与 producer/consumer 参考，不充当独立 oracle；
      生成顶层缺少的 meta_read.ready 等接线差异见候选 S-REQ-READY-CROP 与 OBS 缺口。
candidates:
  - id: S-PERM-MISS
    source: LoadPipe/LoadPipe.sv
    line: 743
    hypothesis: >-
      resp.miss 仅等于 real_miss(s2_real_way_en==0)，未包含 s2_has_permission 与
      coh_state==new_hit_coh 条件；当 S1 tag 匹配但权限不足或 coh 转移不满足时，S2 仍输出
      miss=0 且 s2_can_send_miss_req=1，可能出现 resp.miss=0 与 miss_req.valid=1 同时成立，
      LSU 消费者可能把权限失败误当命中并使用 resp.data。
    status: unconfirmed
    evidence: >-
      合法可达性：L346 real_miss=s2_real_way_en==0，而 L490 s1_will_send_miss_req 额外要求
      s1_has_permission 且 coh_state==new_hit_coh；tag 匹配时 coh_state 必须非零（1/2/3），
      故权限/coh 转移不满足只能经非零 cmd 的 onAccess 权限表触发。model.py L140-L153 的
      will_send_miss 对非零 cmd 或未确认 coh 转移主动抛 ModelUnconfirmedError；现有签名全量
      results/20261225T115516Z-db93080f 的 LP-SC-HIT-WAY/LP-SC-HIT-MISS
      (tests/test_basic_api.py::test_hit_way_one_hot_and_data_patterns、
      tests/test_basic_api.py::test_hit_miss_no_match_and_zero_coh) 25/25 PASS 仅覆盖 cmd=0
      与 coh_state=0/1..3 的合法子域，不能区分权限失败分支。缺少：设计/接口负责人对
      onAccess(cmd) 权限表、合法 coh 转移与非零 cmd 合法编码的独立确认（LP-REQ-003）。
      下一实验：取得合法 cmd 与 coh 转移表后，构造 S1 tag 匹配且权限/coh 不满足的合法请求，
      在 S2 同拍采样 resp.miss/data 与 miss_req.valid/bits_cancel/handled，并配对 cmd=0
      命中对照；证据未齐不判 PASS/FAIL，不标 rtl。
  - id: S-S2KILL-MISS
    source: LoadPipe/LoadPipe.sv
    line: 335
    hypothesis: >-
      s2_kill 不抑制 io_miss_req_valid(valid=s2_valid & s2_can_send_miss_req)，只在
      s2_request_cancel 中置位 miss_req.bits.cancel 并压低 handled/mtrack/tag_evict；与
      LP-FP-005 “s2_kill 取消 S2 miss 请求”的文字存在语义冲突，若下游只看 valid 会接受被取消
      的 miss。
    status: unconfirmed
    evidence: >-
      静态可达：L333-L336 与 L843-L858 显示 io_lsu_s2_kill 进入 s2_request_cancel 并置
      miss_req.bits.cancel，但不压低 io_miss_req_valid=s2_valid & s2_can_send_miss_req；
      LP-REQ-010/OBS-008 为 open。现有签名全量 results/20261225T115516Z-db93080f 的 25 个
      用例均未驱动 s2_kill=1：LP-SC-KILL-S2 保持 deferred，checker.py L540-L543 与
      model.py L211-L214 对 s2_kill 主动抛 ModelUnconfirmedError，env/__init__.py L444-L448
      要求重叠流水 accept 间 s2_kill 恒定。缺少：owner 对 valid 抑制与 cancel 字段表示、
      handled/mq_nack/mtrack/evict/S3 副作用清单及下游消费者合同的确认。下一实验：合同确认后，
      在 S2 miss 窗口驱动 s2_kill=1 并配对 s2_kill=0，同拍记录 miss_req.valid/bits_cancel、
      resp.handled、mq_nack、mtrack_s2、tag_evict 与下一拍 S3 写；当前无动态 nodeid 可引用。
  - id: S-S1KILL-BANKREAD
    source: LoadPipe/LoadPipe.sv
    line: 803
    hypothesis: >-
      io_banked_data_read_valid 仅由 s1_valid 与 instrtype!=3 决定，未受 io_lsu_s1_kill 门控；
      S1 拍被 kill 的非 prefetch 请求仍会向 banked data 阵列发出读请求及地址/way_en/bankMask，
      可能产生未取消的阵列读副作用。
    status: unconfirmed
    evidence: >-
      合法可达性：S1 拍 s1_kill=1 是合法输入；L803 io_banked_data_read_valid=s1_valid &
      s1_req_instrtype!=4'h3 与 LoadPipe.scala L312 均未被 s1_kill 门控。现有签名全量
      results/20261225T115516Z-db93080f 的
      tests/test_basic_api.py::test_kill_s1_suppresses_s2_and_next_request_completes
      (LP-SC-KILL-S1) PASS，驱动 hit/miss/spec 三类 S1 kill 并确认下一拍无 S2 响应/miss/
      mtrack/spec query；但 checker.py L574-L577 对 s1_kill 拍显式 skip=("bank_read_valid",)
      (OBS-007)，且该全量 cases.json 记录 waveform_errors（无原生波形），现有原件未断言
      同拍 banked_data_read_valid/way_en/addr/bankMask 的实际值。缺少：owner 对 s1_kill
      同拍 bank 读是否允许及其取消边界的确认（LP-REQ-005/OBS-007）。下一实验：合同确认后，
      在 hit/miss 非 prefetch 的 s1_kill 拍显式采样/断言 bank 读各字段，配对 s1_kill=0
      邻近拍，并在启用 trace 的构建上补采波形。
  - id: S-REQ-READY-CROP
    source: LoadPipe/LoadPipe.sv
    line: 733
    hypothesis: >-
      io_lsu_req_ready 直接等于 io_tag_read_ready，源码 LoadPipe.scala L109-L121 的
      meta_read.ready && tag_read.ready && s1_ready 与 nack 分支在生成顶层缺失（也无
      io_meta_read_ready 端口）；当 meta 阵列 ready=0 时生成接口无法反压，可能接受源设计
      不会接受的请求，属于端口裁剪/未接线候选。
    status: unconfirmed
    evidence: >-
      端口裁剪：L733 io_lsu_req_ready=io_tag_read_ready，生成顶层 L46-L193 无
      meta_read.ready/s1_ready/nack 对应端口，而 LoadPipe.scala L109-L121/L157-L166 的
      meta_read.ready && tag_read.ready && s1_ready 与 nack 分支缺失；LP-REQ-001/OBS-001
      记录该冲突。现有签名全量 results/20261225T115516Z-db93080f 的
      tests/test_basic_api.py::test_pipe_stream_ready_gating_gap_and_back_to_back
      (LP-SC-PIPE-STREAM) PASS，覆盖 tag_read_ready 0→1 门控、ready=0 时无 meta/tag/bank
      读以及背靠背/间隙流水，checker.py L250-L257 每拍核对 req_ready==tag_read_ready；
      但 meta 反压与 S1 占用路径在生成端口不可驱动。缺少：设计/接口负责人确认生成端口裁剪
      是否有意、S1 占用反压是否为本轮要求及上层承接范围。下一实验：owner 导出
      meta_read.ready/s1_ready 或给出上层合同后，驱动 meta ready=0 与 S1 占用状态比较接受沿；
      当前无法用生成端口区分。
  - id: S-DATAEVICT-KILL
    source: LoadPipe/LoadPipe.sv
    line: 881
    hypothesis: >-
      io_data_evict_valid 由 s3_valid 与 S3 数据 ECC 条件决定，未受 s3_kill 门控，而
      access/prefetch/latency flag 与 replace_access 均被 s3_kill 抑制；被 S2 kill 的请求
      在 S3 仍可能触发 data_evict 旁路副作用，与 LP-REQ-010 的取消副作用清单可能不一致。
    status: unconfirmed
    evidence: >-
      静态上 L881-L888 io_data_evict_valid 仅由 s3_valid 与 S3 数据 ECC 条件产生、不含
      s3_kill，而 L814-L842/L861 的 access/prefetch/latency flag 与 replace_access 均含
      ~s3_kill。现有签名全量 results/20261225T115516Z-db93080f 全部用例只驱动无错误
      io_read_correctable_delayed=0/io_read_uncorrectable_delayed=0 且未驱动 s2_kill=1
      (LP-SC-KILL-S2 deferred；model.py L282-L286 对 delayed error 输入抛
      ModelUnconfirmedError，checker.py L540-L543 对 s2_kill 抛错)，无法区分该分支。
      缺少：LP-REQ-010 对 s2_kill 副作用清单（是否要求抑制 data_evict）与 OBS-013 对
      delayed ECC 错误合法注入域的确认。下一实验：合同确认后，在命中请求的 S2 拍驱动
      s2_kill=1 并在 S3 驱动合法的 read_correctable/uncorrectable_delayed，配对 kill=0，
      采样 data_evict_valid/bits_clean_only 与 flag/replace 写。
  - id: S-SPEC-GRANT-ALIGN
    source: LoadPipe/LoadPipe.sv
    line: 855
    hypothesis: >-
      io_miss_req_bits_isSpecMiss 使用原始 io_spec_query_grant_valid 而不检查 S2 请求是否来自
      上一拍 S1 spec candidate；源码 L478-L481 的 grant 对齐断言未在生成 RTL 保留。若上游在
      非 candidate 的 S2 拍给出 spurious grant_valid，且无 tag 匹配/错误/kill，isSpecMiss
      可能被错误置 1。
    status: out-of-domain
    evidence: >-
      原假设的触发条件是在“非 S1 spec candidate 的 S2 拍给出 spurious grant_valid”。按
      ut_project/docs/spec/design/LoadPipe.md 的合法输入域与 LP-REQ-008 precondition，
      io_spec_query_grant_valid/grant_bits 只能对上一拍合法 query 在 S2 对齐驱动；spurious
      grant 违反上游合法输入前提，不属于本层正常功能反例，承接给 MissTrack/MissQueue
      生产者合同（OBS-011）确认 grant 时序。合法对齐域已由签名全量
      results/20261225T115516Z-db93080f 的
      tests/test_basic_api.py::test_spec_query_conditions_and_grant_qualified_is_spec_miss
      (LP-SC-SPEC-QUERY) 动态覆盖并 PASS：query+grant 的 miss 置 isSpecMiss=1 且 id=0x9，
      query+grant 的 hit 保持 isSpecMiss=0，query 无 grant 时 isSpecMiss=0 且 id 取
      grant_bits，mshr_full/kill/无 specmiss 抑制 query；未用非法 spurious grant 制造反例。
  - id: S-RESET-PAYLOAD
    source: LoadPipe/LoadPipe.sv
    line: 391
    hypothesis: >-
      异步复位分支只清 s1_valid/s2_valid/s2_valid_dup，其余 payload/侧带/S3 寄存器与组合输出
      不在复位范围；复位释放后、新请求进入前，miss_req/resp/flag 等输出可能保留旧值或未初始化
      值，复位期间在途请求的取消与默认输出语义未定义。
    status: unconfirmed
    evidence: >-
      静态上 L391-L402 异步复位分支只清 s1_valid/s2_valid/s2_valid_dup，其余 payload、S3 与
      侧带寄存器不在复位分支；LP-REQ-009/OBS-009 为 open，LP-SC-RESET deferred。现有签名
      全量 results/20261225T115516Z-db93080f 仅在每个用例起始、任何被监视事务前调用
      env.reset()（env/__init__.py L242-L255 明确禁止监视事务后复位），checker 不检查复位
      期间/释放后默认输出或在途取消，没有区分在途复位行为的动态 nodeid。缺少：owner 对复位
      极性/沿/宽度、在途请求是否取消、输出默认值与释放后首笔窗口的合同。下一实验：合同确认
      后，在空闲和存在 S1/S2 在途请求两种状态施加复位并释放，采样 req_ready、各读 valid、
      resp/miss_req/mtrack/spec_query 与释放后首笔请求窗口。
  - id: S-CONFLICT-UNGATED
    source: LoadPipe/LoadPipe.sv
    line: 758
    hypothesis: >-
      io_lsu_s2_bank_conflict 与 io_lsu_s2_rr_bank_conflict 为输入组合直通，未被 s2_valid
      门控；无有效 S2 请求时冲突输入变化会直达输出，消费者若不在 S2 有效窗口限定采样可能
      观察到伪冲突。
    status: unconfirmed
    evidence: >-
      合法可达性：无 S2 有效请求时翻转冲突输入是合法观察条件；L758-L759 显示两个冲突输出
      为输入组合直通、未受 s2_valid 门控。现有签名全量
      results/20261225T115516Z-db93080f 的
      tests/test_basic_api.py::test_conflict_same_cycle_passthrough_combinations
      (LP-SC-CONFLICT) PASS：在有效 S2 窗口逐项比较 00/01/10/11 直通，并在无 S2 请求拍
      驱动 bank_conflict_slow=1, rr=0 明确断言 s2_bank_conflict=1、s2_rr_bank_conflict=0
      （动态确认未门控直通），checker.py L258-L268 每拍持续核对输出等于同拍输入。缺少：
      owner 对无 S2 有效请求拍输出是否必须为 0、消费者是否只在 S2 窗口采样及 rr 冲突独立
      定义的确认（LP-REQ-006/OBS-012）。下一实验：合同确认后，若无请求拍默认值要求则增加
      对应断言；当前按 OBS-012 只记录直通，不把直通本身判为缺陷。
  - id: S-MISS-ID-GRANT
    source: LoadPipe/LoadPipe.sv
    line: 851
    hypothesis: >-
      io_miss_req_bits_id 恒取 {2'h0, io_spec_query_grant_bits}，非 speculative miss 也使用
      该输入；若非 spec 场景下 grant_bits 没有确定默认值，miss_req.id 可能携带未约定值，
      并与 miss_resp_id/mshr_id 的消费者关系不一致。
    status: unconfirmed
    evidence: >-
      合法可达性：非 spec miss 下 grant_valid=0 而 grant_bits 取不同值是现有合法测试的驱动
      形态；L851 io_miss_req_bits_id={2'h0, io_spec_query_grant_bits} 不依赖 grant_valid。
      现有签名全量 results/20261225T115516Z-db93080f 动态确认该行为：
      tests/test_basic_api.py::test_miss_normal_fields_and_handled_ack (grant_valid=0,
      grant_bits=0x5 → miss_id=0x5)、
      tests/test_basic_api.py::test_miss_block_control_combinations (7 组 grant_bits 均等于
      miss_id)、
      tests/test_basic_api.py::test_spec_query_conditions_and_grant_qualified_is_spec_miss
      (grant_valid=1, grant_bits=0x9 → id=0x9；grant_valid=0, grant_bits=0x6 → id=0x6)
      全部 PASS；mshr_id 直接取 io_miss_resp_id (L744) 也在 MISS-BLOCK 多组 id 下比较通过。
      缺少：MissQueue/MissTrack 消费者对非 spec miss 时 grant_bits 默认值以及 miss_req.id
      与 miss_resp_id/mshr_id 关系的独立合同（LP-REQ-008/OBS-011）。下一实验：取得合同后，
      对非 spec miss 驱动多组 grant_bits 与独立期望比较，并配对 spec grant 场景；当前不能
      仅凭 RTL 现状判 PASS/FAIL。
  - id: S-VADDRSET-SOURCE
    source: LoadPipe/LoadPipe.sv
    line: 529
    hypothesis: >-
      怀疑 s2_vaddr_set 低 6 位取自 s1_req_vaddr[11:6] 而非更新后的 s1_vaddr 低位，可能与
      LoadPipe.scala addr_to_dcache_set(s1_vaddr) 不一致。
    status: ruled-out
    evidence: >-
      静态反证：L217 s1_vaddr={s1_req_vaddr[49:6], _GEN} 仅替换低 6 位 [5:0]，因此
      s1_vaddr[11:6]==s1_req_vaddr[11:6]；s2_vaddr_set (L529-L536) 为 hash(2-bit)+
      s1_req_vaddr[11:6]，与 LoadPipe.scala/DCacheWrapper.scala addr_to_dcache_set(s1_vaddr)
      在 modeId=1 下的 hash(vaddr[47:12])+vaddr[11:6] 恒等（hash 输入 [47:12] 不受低 6 位
      更新影响），不构成来源差异缺陷。动态复核：签名全量
      results/20261225T115516Z-db93080f 的
      tests/test_basic_api.py::test_addr_map_miss_fields_match_independent_address_model 与
      tests/test_basic_api.py::test_addr_boundary_set_hash_and_duplicate_addresses 以独立
      地址/哈希模型比较 miss_vaddrSet==dcache_idx(vaddr)（含 0x00/0xFF/0xFE 等边界）并 PASS。
      适用范围：仅排除“更新前后低 6 位导致 vaddrSet 不一致”的原假设，不泛化为其他地址字段无缺陷。
```

## 后续实验

1. 签名全量 `results/20261225T115516Z-db93080f` 已覆盖合法确认域内与候选相关的场景
   （LP-SC-KILL-S1、LP-SC-CONFLICT、LP-SC-SPEC-QUERY、LP-SC-MISS-NORMAL/MISS-BLOCK、
   LP-SC-ADDR-MAP/ADDR-BOUNDARY、LP-SC-PIPE-STREAM），无需重复仿真；本阶段不新增定向
   全量，也不把任何候选改标为 `rtl`。
2. S-SPEC-GRANT-ALIGN 的 spurious grant 属于非法输入域，承接 MissTrack/MissQueue 生产者
   合同（OBS-011）；若上游合同改变再重评。
3. S-PERM-MISS、S-S2KILL-MISS、S-S1KILL-BANKREAD、S-REQ-READY-CROP、S-DATAEVICT-KILL、
   S-RESET-PAYLOAD、S-CONFLICT-UNGATED、S-MISS-ID-GRANT 分别缺少权限/coh 编码、s2_kill
   取消表示与副作用、s1_kill 同拍 bank 读许可、生成端口裁剪、delayed ECC 合法域、复位合同、
   无 S2 拍输出默认值、非 spec grant_bits 默认值等独立合同；取得 owner 确认后按各候选
   “下一实验”安排最小合法定向对照并补齐波形/断言。
4. ECC 编码（OBS-010）与 duplicate paddr 页内一致、至多一个 way 匹配等合法输入前提需
   外部合同或独立证据支撑；非法探针不当作正常功能反例。
