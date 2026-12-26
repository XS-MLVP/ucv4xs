# DCache UCAgent 验证报告（public-9b0eeb0a5）

- 统计时间（UTC）2026-12-26 20:02:46
- 验证工具 UCAgent 2.7.2，ToffeeUT，基线 public-9b0eeb0a5。
- 本次提交 13 个 DUT 的验证环境、测试源码及补充规格。其中 12 个工作流结束，BankedDataArray 停留 Stage 35，等待设计合同确认。
- 根据大模块预估单次超过八小时的提交截止约定，在三个大模块完整签发之前提交。Uncache 已进入运行队列，DCache、DCacheWrapper 依次等待。
- 每个 DUT 统计取自其最新完整运行索引及 delivery-summary.json。流程完成状态与交付判定分别记录。矩阵比较进度为实际比较单元数/计划数，不能替代检查点 PASS 比例。原生覆盖率使用原始点位 hit/found，未扣除已审阅的排除点。

## 完整运行汇总

| DUT | 运行 ID（UTC） | 工作流 | 交付 | 全量 P/F/U | 功能候选 P/F/U | 比较单元 | 检查点 P/F/I/U | 行覆盖 | 分支覆盖 | 翻转覆盖 |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [BankedDataArray](../../../../../testbenches/banked_data_array/README.md) | 20261226T194458Z-81b20755 | Stage 35 待外部确认 | FAIL | 44/3/0 | 42/3/0 | 54/54 | 11/3/2/9 | 99.87% (1530/1532) | 98.93% (645/652) | 98.65% (103011/104424) |
| [CounterFilter](../../../../../testbenches/counter_filter/README.md) | 20261226T171324Z-5bbe42f9 | 完成 | FAIL | 14/1/0 | 12/1/0 | 16/16 | 6/1/0/0 | 99.43% (350/352) | 98.00% (49/50) | 100.00% (764/764) |
| [DCacheEccCorrect](../../../../../testbenches/dcache_ecc_correct/README.md) | 20261226T180340Z-58aac02c | 完成 | INCOMPLETE | 12/0/0 | 9/0/0 | 11/11 | 0/0/0/4 | 94.12% (32/34) | 75.00% (3/4) | 100.00% (8460/8460) |
| [DCacheEccDetect](../../../../../testbenches/dcache_ecc_detect/README.md) | 20261226T161450Z-6c19ce1e | 完成 | INCOMPLETE | 17/0/0 | 13/0/0 | 8/8 | 0/0/0/7 | 75.00% (6/8) | 100.00% (2/2) | 100.00% (170/170) |
| [DCacheEccDetect_160](../../../../../testbenches/dcache_ecc_detect_tag/README.md) | 20261226T162239Z-364daa60 | 完成 | INCOMPLETE | 15/0/0 | 14/0/0 | 12/12 | 0/0/0/7 | 75.00% (6/8) | 100.00% (2/2) | 100.00% (334/334) |
| [DuplicatedTagArray](../../../../../testbenches/duplicated_tag_array/README.md) | 20261226T134554Z-51435fd6 | 完成 | INCOMPLETE | 18/0/0 | 15/0/0 | 27/27 | 8/0/0/2 | 97.89% (93/95) | 96.15% (75/78) | 96.88% (16952/17498) |
| [LoadPipe](../../../../../testbenches/load_pipe/README.md) | 20261226T132236Z-b7b3eadc | 完成 | INCOMPLETE | 25/0/0 | 22/0/0 | 23/23 | 8/0/0/12 | 98.41% (124/126) | 96.67% (29/30) | 93.58% (7387/7894) |
| [MainPipe](../../../../../testbenches/main_pipe/README.md) | 20261226T145651Z-3198c29b | 完成 | FAIL | 59/3/0 | 54/3/0 | 41/41 | 16/2/0/3 | 98.49% (2414/2451) | 98.76% (794/804) | 82.59% (56955/68962) |
| [MissQueue](../../../../../testbenches/miss_queue/README.md) | 20261226T174242Z-13d9777c | 完成 | FAIL | 50/2/0 | 46/2/0 | 53/53 | 11/2/1/2 | 85.27% (1482/1738) | 89.90% (863/960) | 79.59% (37227/46772) |
| [MissReadyGen](../../../../../testbenches/miss_ready_gen/README.md) | 20261226T163645Z-a79b69f9 | 完成 | PASS | 13/0/0 | 9/0/0 | 7/7 | 5/0/0/0 | 60.00% (3/5) | N/A | 100.00% (7024/7024) |
| [MissTrack](../../../../../testbenches/miss_track/README.md) | 20261226T141808Z-e108055e | 完成 | INCOMPLETE | 27/0/0 | 25/0/0 | 38/38 | 5/0/0/13 | 79.58% (300/377) | 98.81% (83/84) | 100.00% (4566/4566) |
| [ProbeQueue](../../../../../testbenches/probe_queue/README.md) | 20261226T180903Z-8cf2a84e | 完成 | INCOMPLETE | 29/0/0 | 26/0/0 | 45/45 | 5/0/2/14 | 98.73% (155/157) | 94.87% (74/78) | 89.82% (7162/7974) |
| [WritebackQueue](../../../../../testbenches/writeback_queue/README.md) | 20261226T185143Z-76ac580a | 完成 | INCOMPLETE | 21/0/0 | 16/0/0 | 23/23 | 5/0/0/9 | 99.56% (454/456) | 98.92% (275/278) | 95.82% (6328/6604) |

- 13 个 DUT 的全量回执均记录功能覆盖组覆盖率 100%。检查点结论仍包括 FAIL、INCOMPLETE、UNCERTAIN，完整交付判定见上表。
- 合计全量 P/F/U 为 344/9/0，功能候选 P/F/U 为 303/9/0。
- 矩阵比较 358/358，检查点 P/F/I/U 为 80/8/5/82。
- 交付判定 FAIL 4 个 DUT、INCOMPLETE 8 个 DUT、PASS 1 个 DUT。
- P = PASS，F = FAIL，I = INCOMPLETE，U = UNCERTAIN。N/A 表示该覆盖度量无可统计点。

## 全量失败节点与处置

### BankedDataArray

- 失败节点 tests/test_scenarios_batch1.py::test_sc_rl_rd
- 失败节点 tests/test_scenarios_batch1.py::test_sc_rr_cond
- 失败节点 tests/test_scenarios_batch1.py::test_sc_rr_age
- 原生覆盖审阅仍有 65 项 gap，涉及 713 个零点。未确认的 MBIST/DFT 时序、ECC 注入和标志、readline 保持及 RR 条件/年龄、复位合同需要设计 owner 确认；保留失败节点与未关闭状态。

### CounterFilter

- 失败节点 tests/test_scenarios.py::test_reset_pipe
- rtl 分类（短复位后入队身份提前失效-当前全量复现）。call 阶段 M-RESET-PIPE-OFFSET 首错 expected=(1,0,0)、actual=(0,0,0)，比较点之后波形 t=25 观察 valids_0=0、deqPtrExt_0_value=0011 超过 enqPtrExt_0_value=0001 且无复位流水残留。后续 设计 owner 确认 CF-RESET-PIPE 修复或系统前提；验证侧在修后构建复跑 test_reset_pipe 及 S-RESET-EMPTY/S-LIFETIME 邻近控制。

### MainPipe

- 失败节点 tests/test_batch1_cases.py::test_extra_meta_error_report
- 失败节点 tests/test_batch1_cases.py::test_extra_meta_error_report_corrupt
- 失败节点 tests/test_batch2_cases.py::test_refill_error_marks
- rtl 分类（extra-meta-denied-no-io-error-r2）。call 中 M-016-ERR 的 wb 完成比较 PASS，io_error 比较 error_count expected 1 actual 0；当前全量波形 t=15 wb_valid/corrupt 与 s3_flag_error_wb_tl_denied 为 1 而 io_error_valid=0、s3_uec_event=0。后续 设计侧将 extra_meta denied/corrupt 汇入 io_error 上报；验证侧修复后复跑本节点与无错误控制。
- rtl 分类（extra-meta-corrupt-no-io-error-r2）。call 中 M-016-ERR 的 wb 比较 PASS，io_error error_count expected 1 actual 0；当前全量波形 t=15 s3_flag_error_wb_tl_corrupt 与 wb_corrupt=1 而 io_error_valid=0、s3_uec_event=0。后续 设计侧将 extra_meta corrupt/denied 汇入 io_error 上报；验证侧修复后复跑本节点与无错误控制。
- rtl 分类（refill-tl-error-no-io-error-r2）。call 中 M-010-ERR 的 flag 比较 PASS，error_out_count [1,1,1] expected actual [0,0,0]；当前全量波形 t=15 refill error_tl_corrupt=1、error_flag corrupt=1、s3_l2_error_wb_tl_corrupt=1 而 io_error_valid=0。后续 设计侧将 refill L2 错误汇入 io_error 上报；验证侧修后复跑本节点与 refill 00 控制。

### MissQueue

- 失败节点 tests/test_batch_cases.py::test_block_probe_replace_early_match_and_mismatch
- 失败节点 tests/test_batch_cases.py::test_wbq_other_port_accepts_normally
- rtl 分类（未完成refill提前拉高replace_block）。当前全量 M-BLOCK-EARLY 比较 replace expected 0 actual 1；同轮波形 t=29 显示 entries_0.req_valid=1、w_grantfirst=0、entries_0.io_replace_block=1、顶层 io_replace_block=1、io_probe_block=0，且 io_mem_grant_0/1_valid=0。。后续 设计侧确认并修复 MissEntry.io_replace_block 的完成门控，重建后复跑原节点及 S-BLOCK 相邻控制。。
- rtl 分类（WBQ阻塞端口0仍占用最低空闲id）。当前全量 M-WBQ-OTHER 比较 source expected 0 actual 1；同轮波形 t=25 显示 wbq_block_miss_req_0=1、notCancel_0=0、demandAllocCandidates_0=1、parallel_pipe_regs_1_alloc=1、parallel_pipe_regs_1_mshr_id=0001、io_mem_acquire_1_bits_source=000001，端口 0 未分配。。后续 设计侧修复被 wbq 阻塞端口进入分配候选排名的逻辑，重建后复跑原节点及 M-WBQ-BLOCK/M-WBQ-RELEASE 等相邻控制。。

## 完整运行证据索引

运行 ID 与下列实际本地文件的 SHA-256 可用于核对原始证据。仓库中的验证源码已按现有 testbench 包结构接入，原生生成物与波形留在验证工作区。

| DUT | 完整运行 | delivery-summary SHA-256 | cases SHA-256 | receipt SHA-256 |
| --- | --- | --- | --- | --- |
| BankedDataArray | 20261226T194458Z-81b20755 | 31b7670e8332af7c4f69381beec961fb5e1e4d688494c7129d751a7e723f5a3a | bfc788763f4cf98ab17016652c50e5a86aba5e5617a7b7d98f18ba35eeb5e004 | 32c1ea1d35e8582e417a2b3a5b88bc4411d7c81c754f552ec6e562d7ea91d013 |
| CounterFilter | 20261226T171324Z-5bbe42f9 | f5d6eb171dd5ccaf45eccd7555c65db950b21396c221cee6a512a4eb2a82a4d7 | 19925d8dc3a7977cc72da75ea10e1edac6089cc155c003a8ce98bb88e1d26299 | 09918eff66ff8f9e19f56b89b5f1756f7d5bd853248dcc5d53278b98b8a0ac50 |
| DCacheEccCorrect | 20261226T180340Z-58aac02c | ee57d362b152a498a3ada16fd927b0b18c112665a4b95c83f00cea48d4d1face | 2a085f98ec15921ec8b7c1f2817b182af49c7773e8b334200247e7bb484494e6 | 9bb6ca464123868f1b0252bffe7214ad40d026ed59ab3a9cc4976746d150b5da |
| DCacheEccDetect | 20261226T161450Z-6c19ce1e | 0dc173e9cb93a137ee7f8792f39a9702025801b1dbf7574e1cb64e0e3d12ecf2 | d4b876fb12acb8dcb25b23b1c4043939cbaaf181b25c7b55f7bb0dc7e9ea498e | bb06e6abfa325ba36615ecdd5f7d4c23d0e782d44947d3f9e332481b8456253e |
| DCacheEccDetect_160 | 20261226T162239Z-364daa60 | 7746ec1b1ccb026037707f8a405dda9e0dad0f89413ef582c5e92ddc1868526d | 8dea5de475b0ec9de41e8a663a85bcec41ef7d8b6c245c8d8d3c6bbb4a6dc956 | 865be941175b6aa0cb92ed0d91f29805d32d26c0015a3794f98c954da3eb3f35 |
| DuplicatedTagArray | 20261226T134554Z-51435fd6 | 58a9b51a7973860a13265ed16990e9c6958c10c2db212382b5bf8a179ccd5600 | 5503f8a8a47d49966b1815694d7f570ef9d77458a0fc2d52ba578e4c18f377cb | 08e0486b2f249ec53788084362cc2c394f32ef21b5db6f9b3883257080fac69e |
| LoadPipe | 20261226T132236Z-b7b3eadc | ea54bfdaa19b0d1ef58d377a5d09ab8b3b7ab7f3d29dd87802b5d34cabe75372 | 8281b12f9651d818b0f9e64555e7d4fa3e55dc0686e560ea4d8371778a49a453 | db07b9fd37fa7ae882998138129eba2fda897b08ab76539931608d507095b24f |
| MainPipe | 20261226T145651Z-3198c29b | 25741a2d98b459beba2a5b4b10102359bdcee4b872fbc33d38584519534dcde3 | ff62bb5b468f6795b55b94c1448e96c364c1205b333eedeafb4daf5921e02de1 | 57bb2036670e31f80755505b7e63b919ccbe0074ac4027c574e2834b0dbfc491 |
| MissQueue | 20261226T174242Z-13d9777c | 769cec219d3caf6de73c38d008fa9c3ba4740d5a71a95a3726be74bd6e501c3b | 16442789930c56fe67e3438d00d0fb95b4ce22e46b4a2d0ea1ce97d40a607391 | 928097f22578fa1194ed75478ca6fdace894b95c3ca019fc0fcffe6c88c3c37e |
| MissReadyGen | 20261226T163645Z-a79b69f9 | e1c0dfe750acbb5163acb8bc092cdec0c7f4830f8a07945d9e22a54c068ed718 | f18fee1615d9851733b241f62b423d538ff428bde1cd407867ff221846d1991f | ddab34fa9d31cd35709d19dab0a5aeabe40039d0c1398d97be895eb83479e7aa |
| MissTrack | 20261226T141808Z-e108055e | be64b31ab220c7dfadf97c60c9199acc603ca7a7477928f93a0b207731243ca3 | c92bddccb1eb2dfc6bdc69621ffcf71c7fd66f05fdd1ac5dd902d59d98bebacf | 4592e58427610878a1084f38123fb1dbb4cfb842971295231b727871cd22ad26 |
| ProbeQueue | 20261226T180903Z-8cf2a84e | 1fb53a6161a3eaa0366ff17e9c0900e6da3c70a462d704f3ca1ae4ae530f5156 | 4e6331a0e78a3f9b5fd3f1b8576569684d11f6efe4a3af57428c564549df07d1 | 841e5af1b5ce507726eebb80b5c7a8970ad6b74ed5487a613bb33eb2c0e99c31 |
| WritebackQueue | 20261226T185143Z-76ac580a | 7dd6e7a289a20995a8ecc0729798463ca44b30e4b77f0a7df6e8b73fb11a2e75 | 3bcb1ec121e25dab4a99d481e3f8cac75e6ccbbae0a595a8085dbe2dff95a005 | a51502bb1b32e0d7923655be872eee2652ee56931c06e2e55815e018016c5a93 |

## 仓库接入验证

- 新增 env/ucagent/、独立 fixture、角色模块、test_*_ucagent* 及补充设计/验证规格，保留既有 testbench 用例。
- 上表属于 UCAgent 运行环境。迁移后的 ucv4xs 运行环境独立核查，不能用上表替代仓库全量复跑。
- Toffee 2.3.0 环境中，63 个新增测试文件共收集 353 个测试，pytest 收集通过。DCacheEccCorrect 12 PASS、MissReadyGen 13 PASS 的迁移后独立运行使用相同基线和本机现有 Picker。
- ucv check dcache --require-unified-baseline 结构检查通过，严格 suite-layout 审计通过（transaction boundary 栏 needs-adapter），公开资产审计通过。当前仓库未按锁定 Picker 全量重建及复跑 13 个 DUT。
