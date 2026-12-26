
# ExceptionInfoGen 静态候选审查

本文件记录 Stage 5（static_bug_analysis）对已盘点真实 RTL 的逐源静态审阅，以及 Stage 16（static_bug_validation）在真实 DUT 当前有效运行上的逐项动态复核。静态部分保留原始假设与证据；动态复核只追加当前 run、nodeid 与 WaveInfo 观察，不改动 RTL、测试或断言。输入依据为 `ut_project/docs/spec/design/ExceptionInfoGen.md`（全部 10 条要求为 inferred/open，启动时无独立资料）与四份盘点源文件。

## 动态复核基线

当前有效全量运行为 `results/20261226T070340Z-87481832`（`full_selection=true`，seed 44741，73 PASS / 0 FAIL；包含定向/闭合/随机用例与自检，stdout 记录 73 passed in 15.20s）。原始 Stage 16 动态复核在历史全量 `results/20261226T063242Z-98fecd7e`（56 PASS）上完成，其候选条目引用的 WaveInfo 窗口仍指向该保留原件；当前全量已包含其中全部节点并全部 PASS，RTL 哈希与激励/期望未变，因此引用的动态结论仍成立。输入指纹与 `results/input_inventory.json` 一致：`ExceptionInfoGen/ExceptionInfoGen.sv` 7430a60f33ef4190536c4dc45748eef74c9c127d1e4a5c4a3d19b2310c28733b，`ExceptionInfoGen/SelectOldest.sv` dcf32d48ce42212cfb85aa4154d6a142c152a59eacfa527ca4ff3f4d5e7bd237，`ExceptionInfoGen/SelectOldest_2.sv` 9b181fe98a11008cd63129ea721ce2fb277b741fe74a4d270ed85a6bba035a3f，`ExceptionInfoGen/ExceptionInfoGen.scala` 101c425f81e4e508fdfe1d6c6a602fc71887cfcd193d90a5d3f489042d59e7c2。

复核结论：当前 run 没有失败节点，且全部 10 条要求仍为 inferred/open、没有 confirmed 独立合同，因此没有候选可以标为 `rtl`，也没有候选满足 `ruled-out` 所需的已确认 requirement 门槛；全部候选保留 `unconfirmed` 或按责任边界标为 `out-of-domain`。已复现的候选行为与原始假设一致，没有发现被当前样本推翻的假设；未能判定的原因均为缺少独立合同或端口域不可达，而不是静态假设被证伪。

## 逐源审阅

### ExceptionInfoGen/ExceptionInfoGen.sv

已逐项检查顶层端口与逐路常量/裁剪（L46-L192）、复位与 currentValid 更新（L466-L480）、s0 采样与 redirect 过滤（L481-L606、L535-L729）、s1/s2 组选与再次过滤（L981-L1408）、currentExcp 历史更新（L517-L534）、初始化宏（L782-L980）以及地址扩展与直通输出（L1409-L1432）。控制路径：s0 在上升沿以 `req_valid & ~(redirect_valid & needFlush)` 记 s1Valid，s1/s2 组合地再次用当前拍 redirect 与 exceptionVec 单元 OR 门控，currentValid 用 470-479 的布尔式在异步复位外更新。状态：仅 currentValid 有异步复位（466-468）；currentExcp、s1Bits/s1Valid、s2Bits/s2Valid 只在 posedge 写入，无复位分支，只在 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT 下初始化。位宽：输出 64/64/1 位；s1/s2/current 复制稀疏 exceptionVec 位与实际端口子集；uopIdx 在 s2 两端接 0（1363、1392）且 currentExcp_uopIdx 来自其输出（528）。时序：输入经 s0->s1->s2 选择后进入 currentExcp 更新（3 级寄存），地址扩展为纯组合且 CSR 变化可同拍改变输出；全局没有 output valid。静态疑点见候选 S-EI-*。

### ExceptionInfoGen/SelectOldest.sv

已逐项检查模块端口（L2-L98）、比较谓词三点实例（L100-L107、L115-L122、L130-L137）、valid 默认分支与 4 路两两淘汰树（L108、L123、L138）以及全部 payload 的嵌套三目 mux（L109-L114、L139-L204）。控制/时序：纯组合模块，无时钟状态；`_GEN/_GEN_0/_GEN_1` 在双方 valid 时用 robIdx flag/value/isFormer 比较，一方有效时选有效方，均无效时默认选 `in_1`（两路）或 port 3（4 路组）。位宽：输入输出字段宽与顶层一致，exceptionVec 只保留顶层实际连接的稀疏位。未发现组合环或越界索引；可证伪疑点集中在并列次序、uopIdx 缺失和无效时 bits 选择。

### ExceptionInfoGen/SelectOldest_2.sv

已逐项检查端口（L2-L33）、比较与 valid 选择（L35-L46）、uopIdx 参与的同槽比较（L44）及所有字段输出 mux（L47-L59）。控制/时序：纯组合两路选择，`_oldest_oldest_T_6/_T_7` 预计算 flag/value 相等；双方 valid 时谓词包含循环 robIdx 比较、isFormer 0->1 规则和 `uopIdx <` 比较，否则按 `in_0_valid & ~in_1_valid` 选择；默认（含并列与全无效）选 `in_1`。位宽：uopIdx 为 3 位输入输出，但顶层实例两输入恒 0（ExceptionInfoGen.sv:1363、1392），使 uopIdx 分支不可达、输出恒 0。疑点见 S-S2-*。

### ExceptionInfoGen/ExceptionInfoGen.scala

已作为上游设计参考逐项核对（L1-L231，不参与编译）：MemExceptionInfo/ExceptionOut 字段（L32-L53）、请求/重定向/CSR 接口（L55-L63）、isOlder（L64-L66）、GenExceptionVa 五模式与地址截取（L68-L124）、s0/s1/s2 流水与选择（L131-L181）、currentExcp 与 currentValid 更新（L183-L197）、地址扩展调用与 vstart/vl 赋值（L203-L210）。与生成 SV 逐项对照发现：输出端口少了 vstart/vl/valid，模块端口少了 uopIdx/vstart/vl 且逐路 exceptionVec 被裁剪，s2 uopIdx 常量化；currentExcp 替换条件在 SV 中新增显式 isFormer 项而 uopIdx 比较两端恒 0。这些差异是观察精度/生成配置疑点来源，是否缺陷需独立资料判定，见 S-SCALA-*。

## 静态审阅 YAML

```yaml
kind: static_review
dut: ExceptionInfoGen
sources:
  - path: ExceptionInfoGen/ExceptionInfoGen.sv
    review: 已检查顶层端口与逐路裁剪/常量（L46-L192）、异步复位与 currentValid 更新（L466-L480）、s0/s1/s2 redirect 与 hasException 过滤（L481-L606、L981-L1408）、currentExcp 历史更新（L517-L534）、初始化宏（L782-L980）、VA 扩展与直通输出（L1409-L1432）。重点疑点：仅 currentValid 复位、currentValid=0 时无条件装载无效选择位、flush 与 outValid 同拍交互、循环 ROB 比较表达式、uopIdx 常量化、常量连接与无 valid 输出端口。
  - path: ExceptionInfoGen/SelectOldest.sv
    review: 已检查 4 路组选端口（L2-L98）、三级比较谓词（L100-L107、L115-L122、L130-L137）、valid 选择与无效默认分支（L108、L123、L138）及 payload mux（L109-L204）。纯组合无状态；疑点集中在相同 robIdx/isFormer 并列时默认选后项、uopIdx 端口缺失，以及全无效时仍输出固定输入 bits。
  - path: ExceptionInfoGen/SelectOldest_2.sv
    review: 已检查两路组间选择端口（L2-L33）、比较谓词与 valid 选择（L35-L46）、uopIdx 同槽比较（L44）及输出 mux（L47-L59）。纯组合；疑点为顶层 uopIdx 两端恒 0 使 uopIdx 分支不可达，以及并列/全无效时默认选组 1（后项）。
  - path: ExceptionInfoGen/ExceptionInfoGen.scala
    review: 已作为参考源码核对类型与接口（L32-L63）、isOlder（L64-L66）、GenExceptionVa（L68-L124）、流水与选择（L131-L181）、历史/有效更新（L183-L197）和输出赋值（L203-L210），并与生成 SV 对照。疑点为 ExceptionOut 声明的 vstart/vl/valid 未导出、isOlder 的 uopIdx 次序在生成 RTL 退化、生成比较谓词与源码同槽规则的差异；源码不参与编译，无动态端口可独立驱动其中缺失字段。
candidates:
  - id: S-EI-RESET-1
    source: ExceptionInfoGen/ExceptionInfoGen.sv
    line: 467
    hypothesis: reset 仅异步清 currentValid（466-468），currentExcp 与 s1/s2 流水寄存器无复位分支，复位期间与释放后首个有效候选前 io_exceptionInfo 可能输出先前异常或未初始化随机值，且 currentValid=0 无端口可见。
    status: unconfirmed
    evidence: "原始静态证据：未运行 DUT；当前无独立复位/启动与合法采样合同（design 文档 EI-RESET 为 open）。动态复核（run results/20261226T063242Z-98fecd7e，seed 44741）：S-RESET-PULSE 与 S-RESET-ASYNC 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_reset_pulse、tests/test_scenario_templates.py::test_scenario_reset_async、tests/test_coverage_closure.py::test_cov_reset、tests/test_coverage_closure.py::test_cov_reset_async 已执行复位前后、保持跨时钟沿与无时钟沿异步复位对照。WaveInfo 查看同 run 的 waveforms/main/dut-42.fst（nodeid tests/test_scenario_templates.py::test_scenario_reset_pulse，窗口 0-25）显示 t=0..4 复位期间 currentValid=0 而 io_exceptionInfo_* 为非零未初始化值，t=11 装载旧候选后 t=12 异步复位将 currentValid 清 0 但输出仍保持旧候选 0x0000500000000050/0x5050000000000050/1，t=13 上升沿后输出变为 0。结构事实与波形观察均支持原假设所述现象存在；但 EI-RESET 为 open，缺少独立复位/启动合同与构建宏配置，无法判断该现象是否违约，故保持 unconfirmed，不标 ruled-out 或 rtl。"
    missing_evidence: "独立上层复位/启动与合法采样合同；原生构建 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT 宏配置；复位期间与释放后首个候选前的期望值；在途取消边界合同。"
    next_experiment: "向设计负责人/操作者取得复位与构建宏合同；在两种初始化宏构建下记录复位断言、保持、释放后空拍及首个合法候选前后的输出与内部 currentValid/currentExcp 波形，再按确认合同判定。"
  - id: S-EI-INVALID-LOAD-1
    source: ExceptionInfoGen/ExceptionInfoGen.sv
    line: 518
    hypothesis: currentValid=0 时 currentExcp 无条件装载 s2 选择输出（即使 outValid=0），来自 valid=0 请求的 payload 可沿 s1Bits->SelectOldest 默认 mux->s2Bits->currentExcp 传播到 io_exceptionInfo。
    status: unconfirmed
    evidence: "原始静态证据：未运行 DUT；当前无消费者有效判定合同（EI-HIST-UPDATE/EI-OBS-VALID 为 inferred/open）。动态复核（run results/20261226T063242Z-98fecd7e）：S-HIST-CLEAR-LOAD 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_hist_clear_load 与 tests/test_coverage_closure.py::test_cov_hist_clear_load 驱动 valid=0 的 req_7 带唯一 payload 0x6666...，随后 redirect 命中 current 清 currentValid，并在 c2 比较实际输出等于该无效 payload 的独立模型预期 p_exp；DUT 实测与模型一致，说明 currentValid=0 时无条件装载 s2 默认选择位并使 valid=0 payload 传播到 io_exceptionInfo 的现象确实存在。"
    missing_evidence: "独立消费者有效采样协议与无 outValid 装载语义的 owner 合同（EI-HIST-UPDATE 为 inferred；M-HIST-NOOUT-LOAD-OPEN/M-HIST-CLEAR-STATUS-OBS 为 gap）。"
    next_experiment: "向消费者/设计负责人确认无 outValid 时装载 currentExcp 是否允许及 valid 消费者协议；若需判定违约，增加独立有效检查或导出 valid 的对照，并保留当前行为证据。"
  - id: S-EI-FLUSH-CURRENT-1
    source: ExceptionInfoGen/ExceptionInfoGen.sv
    line: 478
    hypothesis: 同拍 redirect 命中 currentExcp 且 outValid=1 时 currentValid 保持 1（470-479），currentExcp 是否替换取决于 518-524 的 isAfter/isFormer 谓词；若存活候选不满足该谓词，被 flush 的旧 current 可能以 currentValid=1 残留并持续输出。
    status: unconfirmed
    evidence: "原始静态证据：未运行 DUT；缺 RobPtr needFlush/isAfter 独立合同，且必须核对合法在途窗口下是否存在此组合。动态复核（run results/20261226T063242Z-98fecd7e）：tests/test_coverage_closure.py::test_cov_hist_redirect_conflict（原生非自检 PASS）的 hit_with_out_hold 分支构造 current robIdx(0,100)、redirect level=0 robIdx(0,50) 命中 current、在途更年轻候选 robIdx(1,75) 未被 flush 且 outValid=1 但不更老，断言 t3/t4 输出保持旧 current；同 run WaveInfo 查看 waveforms/main/dut-17.fst（窗口 45-56）显示 t=51 上升沿时 redirect_valid=1/level=0/robIdx_value=50，currentValid 保持 1、currentExcp robIdx 仍为 0/100、输出仍为旧候选 0x1111/0x2222，t=52..55 持续保持。原假设所述被 flush 的旧 current 以 currentValid=1 残留并持续输出的现象已被真实 DUT 复现。"
    missing_evidence: "redirect 命中 current 与 outValid=1 更年轻候选同拍冲突的独立优先级合同（M-FLUSH-CONFLICT-OPEN/M-HIST-CONFLICT-OPEN gap），以及 currentValid 未导出的消费者合同。"
    next_experiment: "取得 owner 的同拍冲突优先级合同；若合同要求替换或清空，则以本定向样本作为真实失败并用 WaveInfo 记录波形证据；若允许保持，则把本行为写入确认要求。"
  - id: S-EI-CMP-WRAP-1
    source: ExceptionInfoGen/ExceptionInfoGen.sv
    line: 540
    hypothesis: needFlush 与替换比较使用 flag^flag^(value>value) 组合表达循环 ROB 年龄（537-543、994-1001、1352-1359、472-478、518-524）；在 flag 翻转/255→0 回绕边界若上游 RobPtr 合法在途窗口与朴素比较不同，可能误判 flush 或替换方向。
    status: unconfirmed
    evidence: "原始静态证据：未运行 DUT；RobPtr 顺序与合法在途窗口合同缺失（EI-FLUSH/EI-SEL-OLDEST inferred）。动态复核（run results/20261226T063242Z-98fecd7e）：S-FLUSH-WRAP 与 S-SEL-AGE-BOUNDARY 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_flush_wrap、tests/test_coverage_closure.py::test_cov_flush_wrap、tests/test_scenario_templates.py::test_scenario_sel_age_boundary、tests/test_coverage_closure.py::test_cov_select_age 执行了 flag 翻转与 value 0/255/254/1 边界对，并在 naive_differs 处验证朴素无符号比较与推断循环模型相反；DUT 在 needFlush s0 与 s1/s2 组选上均与推断循环模型一致。未发现与循环表达式相反的实测，但 currentExcp 替换谓词的回绕边界对未在当前 run 中动态执行（现有 hist 测试使用同 flag 或非 0/255 回绕的 flag 差）。"
    missing_evidence: "独立 RobPtr 循环年龄/needFlush/isFormer 合同（EI-FLUSH/EI-SEL-OLDEST 为 inferred；M-FLUSH-FORMULA-OPEN/M-SEL-AGE-ORACLE-OPEN gap）；currentExcp 替换在 255→0/flag 翻转边界的独立期望。"
    next_experiment: "取得 RobPtr 合同；补充 currentExcp 替换谓词的回绕边界合法对（例如 flag0/value255 与 flag1/value0 及邻近值）并配同 flag 控制，按独立循环模型比较替换/保持结果。"
  - id: S-EI-TIE-UOP-1
    source: ExceptionInfoGen/ExceptionInfoGen.sv
    line: 524
    hypothesis: currentExcp 替换比较包含 currentExcp_uopIdx > oldestBits.uopIdx，但 s2 的 uopIdx 两端均接 3'h0（1363、1392），currentExcp_uopIdx 始终为 0，使相同 robIdx/isFormer 的新候选即使 payload 不同也永不替换 currentExcp。
    status: unconfirmed
    evidence: "原始静态证据：未运行 DUT；独立 tie-break 与 uopIdx 裁剪语义未确认（EI-SEL-TIE/EI-OBS-VALID 为 open）。动态复核（run results/20261226T063242Z-98fecd7e）：已核对 RTL 两处 uopIdx 常量连接（ExceptionInfoGen.sv:1363、1392 均为 3'h0）与替换谓词（:522-524 中 currentExcp_uopIdx > out_bits_uopIdx 恒为 0>0 假）；S-HIST-REPLACE-HOLD 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_hist_replace_hold 与 tests/test_coverage_closure.py::test_cov_hist_replace_hold 先装载 robIdx(0,100,0) payload A，再送同 robIdx 同 isFormer 的 payload B 并断言输出保持 A，DUT 与模型一致。原假设所述同身份同 isFormer 新候选永不替换已被动态复现。"
    missing_evidence: "独立 tie-break/uopIdx 语义合同与生成配置基线（EI-SEL-TIE 为 open，OBS-3，M-TIE-UOPIDX-OPEN gap）；当前端口无 uopIdx 输入，无法构造不同 uopIdx 的直接对照。"
    next_experiment: "取得生成基线/producer uopIdx 合同并确认同身份多 uop 是否需要按 uopIdx 区分；如需要，则要求导出/接入 uopIdx 后补定向样本，否则记录为配置裁剪语义。"
  - id: S-EI-VA-MODE-1
    source: ExceptionInfoGen/ExceptionInfoGen.sv
    line: 1411
    hypothesis: vaNeedExt=1 且 CSR 模式不匹配五条路径（例如 !isVirt、dmode!=3 且 satp_mode 为 1..7；或 isVirt 且 vsatp_mode 为 1..7）时 io_exceptionInfo_vaddr 被强制为 64'h0，而不是原样直通 vaddr。
    status: unconfirmed
    evidence: "原始静态证据：未运行 DUT；独立 CSR 模式合法编码与非法编码预期缺失（EI-VA-EXT inferred、design §3 open）。动态复核（run results/20261226T063242Z-98fecd7e）：S-VA-INVALID-CSR 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_va_invalid_csr 与 tests/test_coverage_closure.py::test_cov_va_invalid_csr 驱动 satp/vsatp/hgatp 1..15 非法编码，并仅检查 gpaddr/isForVSnonLeafPTE 直通稳定与 vaddr 重复性（按规格未判 vaddr 正确性）；同 run WaveInfo 查看 waveforms/main/dut-46.fst（窗口 0-14）显示 t=12-13 在 priv_virt=1、vsatp=0、hgatp=1111 非法编码下 io_exceptionInfo_vaddr 为全 0，而 gpaddr=0x13579BDF2468ACE0 与 isForVSnonLeafPTE=1 保持所选候选值。原假设所述非法/不匹配模式强制输出 0 而非直通已在 RTL 与波形复现。"
    missing_evidence: "独立架构/CSR 模式编码合同与非法编码/优先级语义（EI-VA-EXT 为 inferred；M-VA-INVALID-MODE/M-VA-INVALID-COMBINATION gap）。"
    next_experiment: "取得架构/CSR 合同确认非法编码应输出 0 还是直通；确认后在 S-VA-INVALID-CSR 中把观察值升级为独立断言并保留 gpaddr/isForVSnonLeafPTE 隔离检查。"
  - id: S-EI-VA-HYPER-1
    source: ExceptionInfoGen/ExceptionInfoGen.sv
    line: 1416
    hypothesis: 虚拟地址扩展由 priv_virt|isHyper（460）选择，即使 priv_virt=0 而 isHyper=1 也走 vsatp/hgatp 虚拟转换路径，可能对非虚拟态 hyper 指令产生不符合架构合同的符号/零扩展。
    status: unconfirmed
    evidence: "原始静态证据：未运行 DUT；架构/CSR 合同缺失（EI-VA-EXT inferred）。动态复核（run results/20261226T063242Z-98fecd7e）：RTL 选择式 _exceptionVa_T = io_fromCsr_priv_virt | currentExcp_isHyper（ExceptionInfoGen.sv:460）已核对；S-VA-MODE-SWEEP 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_va_mode_sweep 与 tests/test_coverage_closure.py::test_cov_va_mode_sweep 构造 priv_virt=0、isHyper=1、vaNeedExt=1 候选并扫描 vsatp=0/8/9 与 hgatp=0/9，DUT 输出与推断 isVirt=priv_virt|isHyper 虚拟路径模型逐项一致；S-VA-BOUNDARY 原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_va_boundary 与 tests/test_coverage_closure.py::test_cov_va_boundary 亦在多种模式覆盖边界位。"
    missing_evidence: "独立架构/CSR 合同确认 priv_virt=0 且 isHyper=1 时是否必须走虚拟地址扩展路径（EI-VA-EXT inferred，M-VA-ORACLE-OPEN gap）。"
    next_experiment: "取得架构/CSR 合同；在 S-VA-MODE-SWEEP 中保留 priv_virt=0/isHyper=1 与 priv_virt=1/isHyper=0 的成对控制，并按确认合同复核符号/零扩展方向。"
  - id: S-EI-PORT-CONST-1
    source: ExceptionInfoGen/ExceptionInfoGen.sv
    line: 1224
    hypothesis: 生成顶层对逐路 exceptionVec 裁剪并对 vaNeedExt/isHyper/gpaddr/isForVSnonLeafPTE 常量连接（1116-1123、1186-1193、1213-1227、1262、1300-1301）；若与生成基线或上游 producer 语义不符，则 req_5/6/7 等端口的相应 payload 字段被静默覆盖或丢失（如 req_5 vaNeedExt 恒 1、gpaddr/isForVSnonLeafPTE 恒 0）。
    status: out-of-domain
    evidence: "原始静态证据：未运行 DUT；生成配置/基线与 producer 合同缺失（EI-OBS-PORT open，documents 为空）。动态复核（run results/20261226T063242Z-98fecd7e）：S-OBS-PORT-MAP/S-OBS-CONST-OBSERVABLE 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_obs_port_map、tests/test_coverage_closure.py::test_cov_obs_port、tests/test_scenario_templates.py::test_scenario_obs_const_observable、tests/test_coverage_closure.py::test_cov_obs_const 已核对逐端口导出 exceptionVec 位集合与端口声明一致，并实测 req_5 选中时 gpaddr=0/isForVSnonLeafPTE=0/vaNeedExt=1 扩展、req_6 vaNeedExt=1 扩展、req_7 vaNeedExt=0 直通与 isHyper=0 的可观察后果，均与端口清单一致；S-ADMIT-PORT-BASICS 原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_admit_port_basics 与 tests/test_coverage_closure.py::test_cov_admit 亦逐位验证可驱动位。当前没有观察到与端口清单不一致的行为。"
    basis: "生成 SV 顶层是本次验收入口；逐端口 exceptionVec 裁剪与 vaNeedExt/isHyper/gpaddr/isForVSnonLeafPTE 常量连接固定在生成物中，判断其是否为有意配置需要生成配置/基线或上游 producer 合同；启动时 documents={} 且未提供这些独立资料，本层无法从端口单独证明上游 producer 语义。残余仍保持 EI-OBS-PORT open、OBS-4/OBS-5、M-PORT-CROP-OPEN，不因标签消除。"
    handoff: "顶层生成配置/基线维护方与上游 producer（及操作者）确认裁剪位与常量连接意图；若确认缺陷则归档并同步合法域与覆盖，若确认为有意裁剪则关闭 OBS-4/OBS-5。"
  - id: S-EI-NOVALID-1
    source: ExceptionInfoGen/ExceptionInfoGen.sv
    line: 189
    hypothesis: 顶层仅导出 vaddr/gpaddr/isForVSnonLeafPTE（189-191），没有 exceptionInfo valid/vstart/vl；currentValid 仅内部（242、466），flush 清空 currentValid 后 currentExcp 仍驱动输出，消费者无法从端口区分有效、陈旧与未初始化数据。
    status: out-of-domain
    evidence: "原始静态证据：未运行 DUT；消费者有效采样合同与生成裁剪意图缺失（EI-OBS-VALID open）。动态复核（run results/20261226T063242Z-98fecd7e）：S-OBS-MISSING-FIELDS 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_obs_missing_fields 与 tests/test_coverage_closure.py::test_cov_obs_valid 核对导出端口仅 io_exceptionInfo_vaddr/gpaddr/isForVSnonLeafPTE，且仅隐藏 exceptionVec 原因位不同的成对样本在三个导出端口结果相同；S-FLUSH-STAGES 与 S-HIST-CLEAR-LOAD 原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_flush_stages、tests/test_coverage_closure.py::test_cov_flush_stages、tests/test_scenario_templates.py::test_scenario_hist_clear_load、tests/test_coverage_closure.py::test_cov_hist_clear_load 显示 current 命中 redirect 且 outValid=0 时输出保持旧 currentExcp、currentValid 清除后的下一拍装载 s2 历史输出；S-OUT-PASS-THRU 原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_out_pass_thru 与 tests/test_coverage_closure.py::test_cov_out_pass 亦显示无 valid/ready 握手。"
    basis: "当前生成顶层没有 io_exceptionInfo_valid/currentValid/vstart/vl 端口（ExceptionInfoGen.sv:189-191）；是否必须导出有效标志/向量字段以及消费者如何采样属于顶层集成与消费者合同责任（design §7.1 OBS-1/OBS-2，EI-OBS-VALID open，M-OBS-VALID-MISSING/M-OUT-NO-HANDSHAKE/M-OBS-VSTART-VL-MISSING gap）。本层已记录输出在 currentValid 清除后仍驱动的端口行为，残余不被排除。"
    handoff: "顶层集成/生成配置与消费者协议负责人确认是否导出 valid/vstart/vl 及有效采样条件；本层保留观察缺口与已记录的端口行为，待合同后补端口或内部诊断证据。"
  - id: S-SEL-TIE-1
    source: ExceptionInfoGen/SelectOldest.sv
    line: 104
    hypothesis: 比较谓词在两路 robIdx/isFormer 完全相等时不成立而默认选择 io_in_1（后编号端口），4 路淘汰树在等价候选下最终偏向 port 3；若独立并列规则要求低编号端口或按 uopIdx 区分，则选中 payload 可能不同。
    status: unconfirmed
    evidence: "原始静态证据：未运行 DUT；独立 tie-break 合同与上游同拍多异常许可缺失（EI-SEL-TIE open）。动态复核（run results/20261226T063242Z-98fecd7e）：S-TIE-SAME-GROUP 与 S-TIE-CROSS-GROUP 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_tie_same_group、tests/test_coverage_closure.py::test_cov_tie_same_group、tests/test_scenario_templates.py::test_scenario_tie_cross_group、tests/test_coverage_closure.py::test_cov_tie_cross_group 构造同组 (0,1) 与跨组 (0,4) 完全相同 robIdx/isFormer 而 payload 可区分样本，验证输出字段完整来自同一候选且重复稳定；coverage 中 weight=0 诊断 tie_order_diag 记录到实际选中后编号端口/组 1 的 RTL 行为（当前 run functional-coverage.json），与 SelectOldest/SelectOldest_2 默认选后项的结构一致。"
    missing_evidence: "独立 tie-break 合同（EI-SEL-TIE open，M-TIE-GROUP-ORDER-OPEN/M-TIE-CROSS-ORDER-OPEN gap）与上游同拍多异常合法性合同；无独立规则不能判定后项优先是否正确。"
    next_experiment: "向设计负责人取得独立并列优先级合同；按合同比较现有同组/跨组样本的选中项，并补充不同端口顺序与 8 路同身份样本。"
  - id: S-SEL-UOP-1
    source: ExceptionInfoGen/SelectOldest.sv
    line: 2
    hypothesis: SelectOldest 端口定义（2-98）没有 uopIdx 字段，Scala isOlder 的同槽 uopIdx 次序（ExceptionInfoGen.scala:65）在 s1 组选被移除，同 robIdx/isFormer 不同 uopIdx 的候选只能按端口顺序裁决，可能偏离源码语义。
    status: out-of-domain
    evidence: "原始静态证据：未运行 DUT；生成配置/基线与 uopIdx 语义合同缺失（EI-SEL-TIE/EI-OBS-PORT open）。动态复核（run results/20261226T063242Z-98fecd7e）：已核对 SelectOldest.sv 端口无 uopIdx 字段（L2-L98）及生成顶层无 uopIdx 输入；S-TIE-SAME-GROUP/S-TIE-CROSS-GROUP 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_tie_same_group、tests/test_coverage_closure.py::test_cov_tie_same_group、tests/test_scenario_templates.py::test_scenario_tie_cross_group、tests/test_coverage_closure.py::test_cov_tie_cross_group 仅能用同 robIdx/isFormer 不同 payload 观察端口序裁决；S-OBS-PORT-MAP 原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_obs_port_map 与 tests/test_coverage_closure.py::test_cov_obs_port 核对实际端口清单。"
    basis: "uopIdx 不在生成 SV 顶层端口域（无输入、s1 无端口、s2 恒接 0）；Scala 源码不参与编译，无法在当前端口域构造不同 uopIdx。uopIdx 同槽次序语义与裁剪意图属于生成配置基线和上游 RobPtr/producer 合同（design §7.1 OBS-3，EI-SEL-TIE open，M-PORT-NO-UOPIDX gap）。残余不被排除。"
    handoff: "生成配置/基线维护方与上游 ROB/producer 合同负责人确认 uopIdx 裁剪是否有意及同槽次序语义；若必须验证，需导出或接入 uopIdx 后再补定向实验。"
  - id: S-SEL-INVALID-BITS-1
    source: ExceptionInfoGen/SelectOldest.sv
    line: 108
    hypothesis: 输入全无效时 io_out_valid=0 但 io_out_bits 仍按固定默认路径选择无效输入位（两路选 in_1，4 路树选 port 3），若下游未按 valid 门控（currentValid=0 时无条件装载）会把无效或陈旧 payload 传入 s2/currentExcp。
    status: unconfirmed
    evidence: "原始静态证据：未运行 DUT；下游有效门控与消费者协议未确认（EI-HIST-UPDATE/EI-OBS-VALID inferred/open）。动态复核（run results/20261226T063242Z-98fecd7e）：S-HIST-CLEAR-LOAD 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_hist_clear_load 与 tests/test_coverage_closure.py::test_cov_hist_clear_load 实际驱动 valid=0 的 req_7 payload，经 current 清空后 currentValid=0 的下一拍输出等于该无效 payload 的独立模型预期；S-SEL-GROUP/S-SEL-CROSS 原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_sel_group、tests/test_coverage_closure.py::test_cov_select_group、tests/test_scenario_templates.py::test_scenario_sel_cross、tests/test_coverage_closure.py::test_cov_select_cross 验证无效/all-zero 端口在有效组选时被忽略。原假设所述全无效时默认选后项且下游 currentValid=0 无条件装载会把无效 payload 传入 s2/currentExcp 的现象已被动态复现。"
    missing_evidence: "下游有效门控与消费者协议、无 outValid 装载语义的独立合同（EI-HIST-UPDATE inferred，M-HIST-NOOUT-LOAD-OPEN/M-HIST-CLEAR-STATUS-OBS gap）。"
    next_experiment: "取得消费者协议/owner 对无 outValid 装载语义的确认；在独立合同下增加带 valid 的消费者检查，确认无效 payload 是否允许出现在输出。"
  - id: S-S2-UOP-1
    source: ExceptionInfoGen/SelectOldest_2.sv
    line: 44
    hypothesis: SelectOldest_2 虽含 uopIdx 同槽比较（44）并输出 uopIdx（53），但顶层两个 uopIdx 输入恒接 3'h0（ExceptionInfoGen.sv:1363、1392），使该比较分支不可达且输出 uopIdx 恒 0，同 robIdx/isFormer 不同 uop 的先后被退化为组 1 优先。
    status: out-of-domain
    evidence: "原始静态证据：未运行 DUT；顶层无 uopIdx 端口，无法构造真正不同的 uopIdx 输入（观察精度缺口 OBS-3，EI-SEL-TIE open）。动态复核（run results/20261226T063242Z-98fecd7e）：已核对 ExceptionInfoGen.sv:1363 与 :1392 两个 SelectOldest_2 uopIdx 输入均接 3'h0，SelectOldest_2.sv:44 的 uopIdx 比较分支在顶层不可达；S-TIE-CROSS-GROUP 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_tie_cross_group、tests/test_coverage_closure.py::test_cov_tie_cross_group 与 S-TIE-SAME-GROUP 原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_tie_same_group、tests/test_coverage_closure.py::test_cov_tie_same_group 仅能观察 robIdx/isFormer 相同下的组/端口优先行为。"
    basis: "当前顶层无 uopIdx 输入，无法注入不同 uopIdx 使 SelectOldest_2 的 uopIdx 比较分支可达；uopIdx 常量化与裁剪意图属于生成配置/上游 producer 合同（OBS-3，EI-SEL-TIE open，M-TIE-UOPIDX-OPEN gap）。残余保持 open，未以标签消除。"
    handoff: "生成配置/基线维护方与上游 producer/ROB 合同负责人确认 uopIdx 常量化是否缺陷；如需验证同槽 uop 次序，需在生成物中导出或接入 uopIdx 后补实验。"
  - id: S-S2-TIE-1
    source: ExceptionInfoGen/SelectOldest_2.sv
    line: 38
    hypothesis: 两路 robIdx/isFormer/uopIdx 全相等时 _GEN=0 选择 io_in_1（组 1），结合 s1 组内后项优先，8 路全同身份时最坏选中 req_7 的 payload；若独立并列规则不同则结果错误。
    status: unconfirmed
    evidence: "原始静态证据：未运行 DUT；独立 tie-break 合同缺失（EI-SEL-TIE open）。动态复核（run results/20261226T063242Z-98fecd7e）：已核对 SelectOldest_2.sv:38 在并列时选择 io_in_1（组 1）；S-TIE-CROSS-GROUP 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_tie_cross_group 与 tests/test_coverage_closure.py::test_cov_tie_cross_group 验证组 0 与组 1 并列时输出完整来自同一候选、重复稳定，且 weight=0 诊断记录实际选中高编号组；当前 run 未执行 8 路全同身份的定向样本（仅两路同组与跨组）。"
    missing_evidence: "独立 tie-break 合同（EI-SEL-TIE open，M-TIE-CROSS-ORDER-OPEN/M-TIE-UOPIDX-OPEN gap）；8 路全同身份且 payload 可区分的定向执行证据。"
    next_experiment: "取得 tie-break 合同；补充 8 路 robIdx/isFormer 全同且 payload 可区分的定向样本，确认 s1/s2 树的最坏选择 req_7 行为是否满足合同。"
  - id: S-SCALA-VSTART-VL-1
    source: ExceptionInfoGen/ExceptionInfoGen.scala
    line: 49
    hypothesis: 参考源码 ExceptionOut 声明并赋值 vstart/vl（49-50、206-207），生成 SV 顶层缺少这两个输出（ExceptionInfoGen.sv:189-191）；若消费者需要向量起止字段，则生成物丢失必交付信息。
    status: out-of-domain
    evidence: "原始静态证据：未运行 DUT；该 Scala 文件不参与编译且当前顶层无对应端口，无法从端口驱动或观察；生成配置/基线与消费者合同缺失（EI-OBS-VALID open）。动态复核（run results/20261226T063242Z-98fecd7e）：S-OBS-MISSING-FIELDS 的原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_obs_missing_fields 与 tests/test_coverage_closure.py::test_cov_obs_valid 核对生成顶层实际导出仅 io_exceptionInfo_vaddr/gpaddr/isForVSnonLeafPTE；S-OUT-PASS-THRU 原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_out_pass_thru 与 tests/test_coverage_closure.py::test_cov_out_pass 覆盖三个导出字段的直通/保持/替换行为，未发现其他端口。"
    basis: "ExceptionInfoGen.scala 不参与编译，生成 SV 顶层没有 vstart/vl 端口（ExceptionInfoGen.sv:189-191）；当前验收入口端口域无法驱动或观察 vstart/vl，无法从端口证明其正确性。是否需要导出 vstart/vl 属于生成配置/消费者交付合同（EI-OBS-VALID open，OBS-2，M-OBS-VSTART-VL-MISSING/M-OUT-VSTART-VL gap）。残余保持 open，不声称已排除。"
    handoff: "顶层生成配置/基线维护方与消费者合同负责人确认 vstart/vl 裁剪是否有意以及是否必须导出；若需要交付，则补顶层导出后在当前端口域验证。"
  - id: S-SCALA-UOP-ORDER-1
    source: ExceptionInfoGen/ExceptionInfoGen.scala
    line: 65
    hypothesis: 源码 isOlder 在同槽比较 left.uopIdx < right.uopIdx，而生成 RTL s1 SelectOldest 无 uopIdx 端口（SelectOldest.sv:2-98）、s2 uopIdx 两端恒 0（ExceptionInfoGen.sv:1363、1392），源码同槽次序语义在生成物中退化甚至不可实现。
    status: out-of-domain
    evidence: "原始静态证据：未运行 DUT；顶层无 uopIdx 输入，不能直接注入不同 uopIdx（EI-SEL-TIE/EI-OBS-PORT open）。动态复核（run results/20261226T063242Z-98fecd7e）：已核对 Scala isOlder 同槽 uopIdx 次序（ExceptionInfoGen.scala:65）与生成 RTL SelectOldest.sv 无 uopIdx 端口、ExceptionInfoGen.sv:1363/1392 uopIdx 恒 0；S-TIE-SAME-GROUP/S-TIE-CROSS-GROUP 原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_tie_same_group、tests/test_coverage_closure.py::test_cov_tie_same_group、tests/test_scenario_templates.py::test_scenario_tie_cross_group、tests/test_coverage_closure.py::test_cov_tie_cross_group 仅能观察生成 RTL 的端口序/组优先裁决，S-OBS-PORT-MAP 原生非自检 PASS 用例 tests/test_scenario_templates.py::test_scenario_obs_port_map 与 tests/test_coverage_closure.py::test_cov_obs_port 核对端口无 uopIdx。"
    basis: "Scala 参考源码不参与编译；生成顶层无 uopIdx 输入，无法构造不同 uopIdx 输入比较源码与生成 RTL 次序。该差异是否缺陷取决于生成配置/基线及 RobPtr/producer 合同（EI-SEL-TIE open，OBS-3，M-PORT-NO-UOPIDX/M-TIE-UOPIDX-OPEN gap）。残余保持 open，未靠标签消除。"
    handoff: "生成配置/基线维护方与上游 ROB/producer 合同负责人确认 uopIdx 裁剪与同槽次序语义；必要时导出/接入 uopIdx 后对照源码与生成物重验。"
```

## 后续实验与残余

当前运行 `results/20261226T070340Z-87481832` 已执行全部 24 个 active 场景及其覆盖闭合用例和 17 个随机节点（73 PASS / 0 FAIL），并保存了每例原生波形；28 个未解决判据/观察缺口由 10 个 deferred 场景承载并保持未验证。逐项复核后：

- 全部 16 个候选的原始假设都未被现有样本推翻；可观察的行为类候选（复位期输出、无效 payload 装载、flush 命中 current 且 outValid=1 更年轻候选、非法 CSR 输出 0、同身份不替换、并列后项优先）已在真实 DUT 上复现，但 10 条要求仍全部为 inferred/open，没有 confirmed 独立合同，因此没有 `ruled-out` 或 `rtl` 结论。
- 6 个涉及生成端口/消费者/上游合同的候选按责任边界标为 `out-of-domain`，其残余（EI-OBS-PORT/EI-OBS-VALID/OBS-2/OBS-3/OBS-4/OBS-5/M-PORT-CROP-OPEN/M-OBS-VSTART-VL-MISSING 等）仍在规格中保持 open，未以标签消除。
- 仍需补齐的独立证据：复位/启动合同与初始化宏配置；RobPtr needFlush/循环年龄/isFormer 合同；tie-break 与 uopIdx 裁剪基线；CSR 合法/非法编码合同；生成配置/基线及上游 producer 端口语义；消费者有效采样与 vstart/vl 交付合同；上游同拍多异常合法域。
- 仅对确有区分必要的项安排后续定向实验：两种初始化宏构建下复位期输出；currentExcp 替换的回绕边界合法对；8 路同身份并列样本；在独立消费者合同下检查无 outValid 装载与有效门控；取得合同后把非法 CSR 的 vaddr 观察升级为独立断言；如需要再接入/导出 uopIdx 并对照源码与生成物。
- 本轮未修改 RTL、测试、断言或模型；未覆盖旧运行记录、波形或既有证据。当前结论为报告交付状态：已验证的 active 场景与比较均 PASS，但独立依据与若干边界仍为 open/未确认。
