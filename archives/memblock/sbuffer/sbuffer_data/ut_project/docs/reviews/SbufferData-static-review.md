
# SbufferData static_review

```yaml
kind: static_review
dut: "SbufferData"
candidates:
- id: S-SBUF-PRIO-1
  source: SbufferData/SbufferData.sv
  line: 11058
  hypothesis: 双端口同拍写同一行同一 lane 的同一字节且两端口 mask 对应位均为 1 时，dataOut 最终取 1 号端口 payload（端口 1 覆盖端口 0），mask 为两端口并集；若独立模块合同要求 0 号端口优先或禁止同字节并发，则当前生成
    RTL 的 if(write_byte_1024) else if(write_byte) 赋值顺序（SbufferData.sv:11057-11070）构成优先级偏差。
  status: unconfirmed
  evidence: "相关要求 FC-DUAL-PORT 仅为 basis: inferred，缺设计 owner 签核的独立合同；当前全量 results/20261226T053312Z-d9caea0e 中 active 场景 S-DUAL-PORT-MERGE 的 test_scenario_templates.py::test_dual_port_merge（M-DUAL-DIFFLINE、M-DUAL-DIFFLANE、M-DUAL-DISJOINT 均 PASS）只覆盖异行、异 lane 与同 lane 不重叠字节，不能区分同字节重叠时端口 0/1 优先级；S-DUAL-PORT-OVERLAP / M-DUAL-OVERLAP 在验证规格中为 deferred/gap。缺失证据是独立合同对端口优先级与父块合法并发域的确认。下一实验：合同确认后按 S-DUAL-PORT-OVERLAP 构造同拍同行同 lane 同字节、不同 payload 的合法写，并对照端口 0 优先与端口 1 优先两种预期比较提交沿 dataOut/maskOut。"
- id: S-SBUF-FLUSH-WRITE-1
  source: SbufferData/SbufferData.sv
  line: 16424
  hypothesis: 同一行同拍既有清理请求又有写请求时，提交沿 mask 结果应为清理后按写命中位置 1（未写位清 0），data 仅更新写命中字节且保留其余；若共享 mask 更新表达式 write_byte | ~line_mask_clean_flag
    & mask（SbufferData.sv:16423-16424）与 clean flag/write_byte 相位错开，则同拍或相邻拍组合可能出现清覆盖写、写位漏置或 data 被清。
  status: unconfirmed
  evidence: "相关要求 FC-FLUSH-WRITE-CONCURRENT 仅为 basis: inferred，缺独立签核规格；当前全量 results/20261226T053312Z-d9caea0e 的 active 场景 S-FLUSH-WRITE-SAME（test_scenario_templates.py::test_flush_write_same_line，M-FLUSH-WRITE-SAME-MASK 与 M-FLUSH-WRITE-SAME-WLINE 均 PASS）与 S-FLUSH-WRITE-DIFF（test_scenario_templates.py::test_flush_write_different_lines，M-FLUSH-WRITE-DIFF PASS）在真实 DUT 上逐拍比较捕获沿保持与提交沿整行 4 lane mask/data：同行同拍部分 mask 写得到仅写命中位 mask=1、其余位清 0 且 data 保留并更新命中字节，wline=1 得到整行 64 mask=1 且 data 广播，异行互不影响；实测未见清覆盖写、写位漏置或 data 被清。因 requirement 未独立确认，不能提升为 ruled-out。缺失证据是独立合同对清理与写优先级及同拍相位的确认。下一实验：独立规格登记后复跑 S-FLUSH-WRITE-SAME 与 S-FLUSH-WRITE-DIFF，并补相邻拍组合对照。"
- id: S-SBUF-RESET-INFLIGHT-1
  source: SbufferData/SbufferData.sv
  line: 15347
  hypothesis: 写请求在捕获沿进入 s1 后、下一上升沿 s2 提交前若异步 reset 置位，复位分支清 sbuffer_in_s2_line_wen_last_REG 与 line_mask_clean_flag_last_REG（SbufferData.sv:16373-16420）应取消在途写/清理且释放后不写回旧
    payload；但 data 与 line_write_buffer_* 无复位，若复位释放后首个时钟沿误用残留 buffer 或 s2 标志未清，则可能写回旧数据或残留清理。
  status: unconfirmed
  evidence: "相关要求 FC-RESET 仅为 basis: inferred，缺复位生效沿、在途写与清理取消及 data 无复位的独立规格；当前全量 results/20261226T053312Z-d9caea0e 中 active 场景 S-RESET-IDLE（test_scenario_templates.py::test_reset_idle_clears_mask_and_allows_new_write，M-RESET-MASK-CLEAR 与 M-RESET-NEW-WRITE PASS）只在空闲拍施加复位，比较到复位期间与释放后 mask 全 0、复位后新写按固定两拍出现，不能区分 s1 捕获后、s2 提交前复位是否取消在途写/清理或残留 line_write_buffer 写回；S-RESET-INFLIGHT / M-RESET-INFLIGHT-CANCEL 为 deferred/gap。缺失证据是独立合同对复位生效沿、在途取消语义与 data 无复位要求的确认，以及针对在途窗口的动态观察。下一实验：合同确认后按 S-RESET-INFLIGHT 在捕获沿后、提交沿前施加异步复位，释放后观察旧 payload 与残留清理，再发送新请求比较。"
- id: S-SBUF-OFFSET-TRUNC-1
  source: SbufferData/SbufferData.sv
  line: 15158
  hypothesis: 44 位 vwordOffset 在捕获时仅锁存低 2 位（line_write_buffer_offset_* <= vwordOffset[1:0]），高位 [43:2] 不参与 lane 选择；相同低 2 位、不同高位的写应落到同一
    lane。若独立模块合同要求高位参与地址匹配或不同高位视为不同 lane，则当前切片行为与合同不符。
  status: unconfirmed
  evidence: "相关要求 FC-LANE-SELECT 仅为 basis: inferred，缺独立规格确认 vwordOffset[43:2] don't-care 与 lane 别名语义；当前全量 results/20261226T053312Z-d9caea0e 的 active 场景 S-LANE-SELECT（test_scenario_templates.py::test_lane_select_sweep，M-LANE-EACH PASS）遍历低 2 位 0..3 并逐 lane 比较 data/mask，确认低 2 位选中对应 lane 且其余 lane 保持；该场景固定高位为 0，不能区分高位不同但低 2 位相同的别名假设，S-LANE-ALIAS / M-LANE-HIGH-ALIAS 为 deferred/gap。缺失证据是独立合同对 44 位地址高位语义的确认。下一实验：合同确认后按 S-LANE-ALIAS 保持低 2 位不变、改变 vwordOffset[43:2] 并比较两次写是否落到同一 lane。"
- id: S-SBUF-WLINE-NONZERO-1
  source: SbufferData/SbufferData.sv
  line: 4187
  hypothesis: wline=1 时 write_byte 表达式中的 | line_write_buffer_wline 使目标行 4 个 lane×16 字节全部命中，忽略 mask 与 offset，把 payload 的 16
    字节复制到全部 lane 并置 64 个 mask 位为 1；若模块合法域只允许零 payload 或要求非零 payload 不广播，则该分支行为与合同不同。
  status: unconfirmed
  evidence: "相关要求 FC-WLINE-BROADCAST 仅为 basis: inferred，缺独立规格确认 wline=1 非零 payload 是否属于模块级合同；当前全量 results/20261226T053312Z-d9caea0e 的 active 场景 S-WLINE-ZERO（test_scenario_templates.py::test_wline_zero_broadcast，M-WLINE-ZERO、M-WLINE-IGNORE-MASK、M-WLINE-OTHER-ROWS 均 PASS）只驱动零 payload，比较到目标行 4 lane 全 0 且 64 mask 全 1、其余行不变，不能区分非零 payload 广播假设；S-WLINE-NONZERO / M-WLINE-NONZERO 为 deferred/gap（父块可达域仅零 payload）。缺失证据是独立合同对模块级非零 payload 合法域的确认。下一实验：合同确认后按 S-WLINE-NONZERO 驱动互不相同的非零 128-bit payload 并比较 4 lane data 与 64 mask 位。"
- id: S-SBUF-PIPELINE-1
  source: SbufferData/SbufferData.sv
  line: 18887
  hypothesis: 同一行同一端口背靠背两拍写时，第一笔在提交沿读取旧 line_write_buffer 并由 s2 标志提交，同时该行 buffer 被第二笔覆盖；若非阻塞赋值或 s2 标志延迟错位，可能出现第一笔丢失、第二笔提前或顺序颠倒。
  status: unconfirmed
  evidence: "相关要求 FC-WRITE-ACCUM 与 FC-TIMING-LATENCY 仅为 basis: inferred，缺独立签核规格；当前全量 results/20261226T053312Z-d9caea0e 的 active 场景 S-WRITE-ACCUM（test_scenario_templates.py::test_write_accum_and_overwrite，M-ACCUM-MASK 与 M-ACCUM-OVERWRITE PASS）与 S-TIMING-LATENCY（test_scenario_templates.py::test_timing_latency_two_edges，M-LATENCY-WRITE、M-LATENCY-FLUSH、M-LATENCY-NO-EARLY PASS）在真实 DUT 上逐拍比较：同一行同一端口背靠背写时第一笔在下一上升沿提交、第二笔在再下一上升沿提交，逐拍 data/mask 与输入历史模型一致，未见第一笔丢失、第二笔提前或顺序颠倒。因 requirement 未独立确认，不能提升为 ruled-out。缺失证据是独立合同对固定两拍相位与连续写累积语义的确认。下一实验：独立规格登记后复跑上述背靠背序列并补更多同线连续拍对照。"
- id: S-SBUF-MULTILINE-1
  source: SbufferData/SbufferData.sv
  line: 4178
  hypothesis: wvec 为多行位图时每个置位行由独立 s1/s2 标志与每行缓冲更新，应同拍更新全部置位行且不误写未置位行；若 wvec 位与行索引映射或展开存在错位，可能漏更新某行或串扰相邻行。
  status: unconfirmed
  evidence: "相关要求 FC-WVEC-MULTILINE 仅为 basis: inferred，缺独立规格确认模块级多位图合法域与父块 one-hot 边界；当前全量 results/20261226T053312Z-d9caea0e 的 active 场景 S-WVEC-MULTILINE（test_scenario_templates.py::test_wvec_multiline，M-WVEC-TWO 与 M-WVEC-MANY PASS）驱动两行 0x0005、多行 0xAAAA 与全 16 行 0xFFFF 位图，逐行比较 data/mask：所有置位行在提交沿同步更新、未置位行保持，未见漏行或相邻行串扰。因 requirement 未独立确认，不能提升为 ruled-out。缺失证据是独立合同对模块级多位图合法域的确认。下一实验：独立规格确认后复跑多位图序列并补与 flush 组合的逐行比较。"
- id: S-SBUF-UNINIT-1
  source: SbufferData/SbufferData.sv
  line: 18934
  hypothesis: data 寄存器无异步复位且 RANDOMIZE_REG_INIT 下初值随机（SbufferData.sv:11057-15153、18926-18934），复位后未写字节的 dataOut 无确定预期；若比较器把未写字节纳入预期或把其随机值判错，会产生假失败/假通过，而
    maskOut 必须为 0。
  status: unconfirmed
  evidence: "相关要求 FC-DATA-UNINIT 仅为 basis: inferred，缺独立规格确认未写 data 无功能要求；当前全量 results/20261226T053312Z-d9caea0e 的 active 场景 S-DATA-UNINIT（test_scenario_templates.py::test_data_uninit_known_ledger，M-UNINIT-KNOWN 与 M-UNINIT-UNWRITTEN PASS）只写部分字节，比较器按 known 账本只比较已写字节 data 与全部 1024 个 mask 位，未写字节 data 不参与比较且 maskOut 全为 0；实测已写字节 0xA5/0x5A 与 mask 一致，未写字节未被误判。因 requirement 未独立确认，不能提升为 ruled-out。缺失证据是独立合同对未写字节观察边界的确认。下一实验：独立规格确认后复跑 known 账本比较并核对随机初值下未写字节仍不参与判定。"
- id: S-SBUF-IDLE-1
  source: SbufferData/SbufferData.sv
  line: 22398
  hypothesis: 全部 io_dataOut/io_maskOut 仅为 data/mask 寄存器直连（SbufferData.sv:22398-24445），无有效请求且无在途提交时输出不应自发变化；若存在未覆盖的组合路径或未初始化传播，空闲拍会出现输出变化。
  status: unconfirmed
  evidence: "相关要求 FC-IDLE-STABLE 仅为 basis: inferred，缺独立签核规格；当前全量 results/20261226T053312Z-d9caea0e 的 active 场景 S-IDLE-STABLE（test_scenario_templates.py::test_idle_outputs_stable，M-IDLE-STABLE PASS）在两笔写入与一笔清理提交完成、无在途项后连续 4 个空闲拍逐拍采样 dataOut/maskOut，与上一拍快照逐字节逐位比较均相等，未见空闲拍自发变化。因 requirement 未独立确认，不能提升为 ruled-out。缺失证据是独立合同对空闲保持语义的确认。下一实验：独立规格登记后复跑连续空闲拍并补更长空闲窗口对照。"
sources:
- path: SbufferData/Sbuffer.scala
  review: 逐项审阅 SbufferData 定义与父块约束：常量 HasSbufferConst（Sbuffer.scala:39-65）给出 StoreBufferSize=16、EnsbufferWidth=2、NumDcacheWriteResp=1、CacheLineVWords=4、VDataBytes=16、VLEN=128、VWordsWidth=2、VWordOffsetWidth=44；IO
    端口（Sbuffer.scala:98-105）为 writeReq(2 路 Valid-only)、maskFlushReq(1 路 Valid-only)、dataOut/maskOut 全阵列。控制与状态（Sbuffer.scala:107-130）：data
    为无复位寄存器，mask 为 RegInit 全 0；每行 line_mask_clean_flag=GatedValidRegNext(valid && wvec(line))，下一拍清该行 4×16 个 mask 位。写路径（Sbuffer.scala:133-161）：每行每端口独立计算
    sbuffer_in_s1_line_wen=valid&&wvec(line)，用 RegEnable 锁存 data/wline/mask/vwordOffset[1:0]，sbuffer_in_s2_line_wen 为其一拍延迟；提交条件
    write_byte = s2 && ((mask(byte) && offset==word) || wline)，命中时写 data 并置 mask=1。位宽与时序（Sbuffer.scala:86-89, 141, 151, 187-188）：vwordOffset
    44 位仅取低 2 位；固定两拍（捕获沿 s1、下一上升沿 s2 提交）；dataOut/maskOut 直接由寄存器导出。合法触发条件：复位释放后 valid=1 且 wvec(line)=1，wline=0 时由 mask 与 offset
    选字节，wline=1 时忽略 mask/offset 广播整行；flush valid=1 且 wvec(line)=1 时清该行 mask；同拍可组合写与清理。静态疑点见候选 S-SBUF-PRIO-1、S-SBUF-FLUSH-WRITE-1、S-SBUF-RESET-INFLIGHT-1、S-SBUF-OFFSET-TRUNC-1、S-SBUF-WLINE-NONZERO-1、S-SBUF-PIPELINE-1、S-SBUF-MULTILINE-1、S-SBUF-UNINIT-1、S-SBUF-IDLE-1；动态复核见候选条目，当前全量 results/20261226T053312Z-d9caea0e 已覆盖 active 场景，但因全部要求仍为 basis 为 inferred 且缺独立签核资料，全部候选保持 unconfirmed。
- path: SbufferData/SbufferData.sv
  review: 逐项审阅生成 RTL（CIRCT firtool-1.162.0-param，24447 行）：端口（SbufferData.sv:46-62）含 writeReq_0/1 的 valid、wvec[15:0]、mask[15:0]、data[127:0]、vwordOffset[43:0]、wline
    与 maskFlushReq_0 的 valid、wvec[15:0]；输出 io_dataOut/io_maskOut 为 16×4×16 字节/位。写控制与缓冲（SbufferData.sv:4177-4183, 7425-7431,
    15154-15345）：每行每端口 s1 使能为 valid&wvec[line]，锁存 128-bit data、wline、16-bit mask 与 offset[1:0]，s2 标志由 s1 延迟一拍。提交条件（SbufferData.sv:4184-4187,
    7432-7435, 7422-7424）：write_byte = s2 && ((mask[byte] && offset==word) || wline)，wline 对每个 lane/byte 都成立。data 更新（SbufferData.sv:11057-11070,
    15140-15153）：always @(posedge clock) 无复位，端口 1 的 write_byte_1024.. 优先于端口 0 的 write_byte..（if/else if），未命中字节保持。异步复位（SbufferData.sv:15347-16421）：if(reset)
    清 1024 个 mask 位、16 个 line_mask_clean_flag_last_REG 与 32 个 sbuffer_in_s2_line_wen_last_REG（15349-16420 共 1072 条赋值），data
    与 line_write_buffer_* 不在复位分支。mask 更新（SbufferData.sv:16423-16424, 18852-18854）：mask <= write_byte_port1 | write_byte_port0
    | (~line_mask_clean_flag_last_REG & mask)。标志更新（SbufferData.sv:18855-18886）：clean flag <= flush.valid && flush.wvec[line]；s2
    flag <= s1 line_wen（18887-18918）。初始化（SbufferData.sv:18926-18934）：RANDOMIZE_REG_INIT 下 data 随机化，mask 与标志置 0。输出（SbufferData.sv:22398-24445）：全部
    io_dataOut/io_maskOut 直接 assign 自 data/mask 寄存器。合法触发：有效写按 wvec 行位图与端口 0/1 组合；flush 按 wvec 行位图；reset 异步上升沿。静态疑点见候选 S-SBUF-PRIO-1、S-SBUF-FLUSH-WRITE-1、S-SBUF-RESET-INFLIGHT-1、S-SBUF-OFFSET-TRUNC-1、S-SBUF-WLINE-NONZERO-1、S-SBUF-PIPELINE-1、S-SBUF-MULTILINE-1、S-SBUF-UNINIT-1、S-SBUF-IDLE-1；动态复核见候选条目，当前全量 results/20261226T053312Z-d9caea0e 已覆盖 active 场景，但因全部要求仍为 basis 为 inferred 且缺独立签核资料，全部候选保持 unconfirmed。
```

## 逐源与待确认事项

本次静态审阅覆盖输入清单中的两份真实 RTL：`SbufferData/Sbuffer.scala` 与 `SbufferData/SbufferData.sv`，对照 `ut_project/docs/spec/design/SbufferData.md` 的控制、状态、位宽与时序。动态复核以当前有效全量 `results/20261226T053312Z-d9caea0e` 为准（31/31 用例 PASS，功能覆盖 100%，34/34 planned 矩阵单元 PASS）。

- 控制与状态：写路径按行/端口独立 s1 捕获、s2 提交；flush 经 clean flag 延迟一拍清 mask；异步 reset 清全部 1024 个 mask 位与 16+32 个流水标志，不复位 data 与 line_write_buffer。
- 位宽：mask 16 bit 与每 lane 16 字节一致；data 128 bit 按字节映射到目标 lane；vwordOffset 44 位仅低 2 位选 lane。
- 时序：捕获沿不更新，下一上升沿提交；输出直接由 data/mask 寄存器导出；背靠背与同拍双端口/清理组合已由 active 场景逐拍比较。
- 候选裁决：9 个候选全部保持 `unconfirmed`。其中 S-SBUF-FLUSH-WRITE-1、S-SBUF-PIPELINE-1、S-SBUF-MULTILINE-1、S-SBUF-UNINIT-1、S-SBUF-IDLE-1 对应的 active 场景已在真实 DUT 上逐拍比较并 PASS，实际观察未出现各自假设的错误行为；但相关 FC 均为 `basis: inferred`，缺设计 owner 签核的独立资料，按 `guide_doc/ut_static_review.md` 与 `guide_doc/ut_contracts.md` 不能提升为 `ruled-out`（独立来源确认后才能复核）。S-SBUF-PRIO-1、S-SBUF-RESET-INFLIGHT-1、S-SBUF-OFFSET-TRUNC-1、S-SBUF-WLINE-NONZERO-1 对应的 S-DUAL-PORT-OVERLAP、S-RESET-INFLIGHT、S-LANE-ALIAS、S-WLINE-NONZERO 在验证规格中仍为 `deferred/gap`，缺独立合同且无定向比较；相邻 active 场景不能区分其特定假设。未新增仿真：5 项已有当前全量原件覆盖行为面，4 项缺的是独立预期而非仿真观察。

## 后续实验

- 设计 owner 登记签核的 SbufferData 独立规格并重启任务、重新 `inspect` 核对后，按对应关系补定向比较：S-DUAL-PORT-OVERLAP / M-DUAL-OVERLAP（S-SBUF-PRIO-1）、S-RESET-INFLIGHT / M-RESET-INFLIGHT-CANCEL（S-SBUF-RESET-INFLIGHT-1）、S-LANE-ALIAS / M-LANE-HIGH-ALIAS（S-SBUF-OFFSET-TRUNC-1）、S-WLINE-NONZERO / M-WLINE-NONZERO（S-SBUF-WLINE-NONZERO-1）。
- 对已有 active 场景的 5 项，待对应 FC 的 `basis` 可依据独立资料确认后，重新复核同一当前运行或按变更影响定向复跑，再决定是否更新为 `ruled-out`；在此之前保留 `unconfirmed` 与原始 PASS 证据。
