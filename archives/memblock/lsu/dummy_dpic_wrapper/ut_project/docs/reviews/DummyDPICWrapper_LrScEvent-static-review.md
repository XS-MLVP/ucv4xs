
# DummyDPICWrapper_LrScEvent 静态候选审查

## 范围与依据

本文件是阶段 5-static_bug_analysis 的 RTL 静态候选审查工件。审查对象为 `UTProject(action="inspect")` 与 `ut_project/results/input_inventory.json` 列出的 3 个已盘点源文件，逐份阅读真实源码，对照 `ut_project/docs/spec/design/DummyDPICWrapper_LrScEvent.md` 的已确认身份/来源与 inferred/open 候选合同（R-LRSC-001..007）检查控制、状态、位宽、时序、宏门控与并发。

当前 `document_mode=derive`、`documents={}`，没有启动时提供的独立需求/接口文档。所有行为依据仍是 inferred/open，候选只说明静态怀疑、合法触发条件与后续实验，不生成 Bug 或波形占位。阶段 5 仅完成静态分析；阶段 16 已结合当前真实构建（`results/build-20261226T042345Z-884b92a9`，`rtl_defines=[]`）与当前全量运行（`results/20261226T051627Z-0df7b77c`，40 PASS）逐项复核，候选状态与证据见下方结构化块和“阶段 16 动态复核”一节：当前构建未编入 DIFFTEST DPI 分支、无测试侧 DPI 桩、DUT 无输出端口，候选均不可动态区分，保持 `unconfirmed` 或按责任边界标为 `out-of-domain`，未安排无区分力的新仿真。

## 逐源与待确认事项

### DummyDPICWrapper_LrScEvent/DummyDPICWrapper_LrScEvent.sv

- 文件共 19 行，CIRCT firtool 生成顶层；无 Verilog 参数、无输出端口、无内部状态寄存器、无锁存器。
- 端口 `clock`、`reset`、`io_valid`、`io_bits_valid`、`io_bits_success`、`io_bits_coreid[7:0]` 与设计规格端口表一致；唯一子模块实例 `DiffExtLrScEvent dpic` 在 #L11-L17。
- 控制/时序：`enable = io_valid & ~reset` 为组合表达式，直接送 `dpic.enable`；`reset` 只出现在该表达式，不接 `dpic`、无状态清除；`clock` 直连。不存在同沿多驱动、握手或背压逻辑。
- 读写者核对：`io_bits_valid` 连到 `dpic.io_valid`（#L14），`io_bits_success` 连到 `dpic.io_success`（#L15），8 位 `io_bits_coreid` 全宽连到 `dpic.io_coreid`（#L16），未见位宽裁剪。
- 与生成器对照：`DPIC.scala#L376` 的 `dpic.enable := io.valid && control.enable && !reset.asBool` 中的 `control.enable` 未出现在本文件端口或 enable 表达式；这是父级绑定/生成合并层面的责任，记为候选 S-LRSC-CTRLEN-1，不在本层直接判为缺陷。
- 其余未发现异常：无并发路径、无未使用驱动冲突、无延迟/初始化逻辑。

### DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v

- 文件共 33 行。宏门控：#L2-L6 在 `!SYNTHESIS && DIFFTEST` 时 `include "DifftestMacros.svh"`；#L15-L31 在 `!SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA` 时生成 DPI-C import 与 `always` 调用逻辑。
- 端口：`clock`、`enable`、`io_valid`、`io_success`、`io_coreid[7:0]`（#L7-L13）；`_dummy_unused` 为惰性占位 wire。
- DPI 原型 #L19-L22：`import "DPI-C" function void v_difftest_LrScEvent(input bit io_success, input byte io_coreid);`。函数名与 `DPIC.scala#L79` 的 `v_difftest_${desiredName.replace("DiffExt","")}` 推导一致；1 位 `io_success`、8 位 `io_coreid` 宽度匹配。
- 时序与并发 #L25-L28：`always @(posedge clock)` 中 `if (enable)` 单拍调用一次；无内部状态、无返回路径、无握手/背压/取消；不存在非阻塞赋值或同沿竞争的内部逻辑。仿真与测试平台同沿驱动属环境采样相位问题（Q6），不是 RTL 内部并发缺陷。
- `io_valid`（#L10）在模块函数体无读者，也不在 DPI 参数中；结合 `DPIC.scala#L198-L202` 在 `hasValid` 时过滤 `io_valid` 与 `DPIC.scala#L219` 无条件 `packet->valid = true`，记为候选 S-LRSC-VALID-1 与 S-LRSC-VALID-2。其需求语义 Q3 未确认。
- 类型边界：SV 形式参数 `byte`（#L21）按 `DPIC.scala#L44` 生成的 C 原型为 `uint8_t`；对 `io_coreid >= 0x80` 的符号解释差异记为候选 S-LRSC-COREID-TYPE-1（Q5）。
- 依赖缺口：权威 `DifftestMacros.svh` 未在工作区提供（#L4；当前仅 `ut_project/rtl_include/DifftestMacros.svh` 的 UT 构建闭包桩，定义无 `CONFIG_DIFFTEST_*`）；该头文件同时决定 `CONFIG_DIFFTEST_FPGA` 是否定义，从而决定 #L15-L31 是否生成 DPI 逻辑，记为候选 S-LRSC-MACRO-1（Q1）。未发现其他控制、位宽或时序异常。

### DummyDPICWrapper_LrScEvent/DPIC.scala

- 已阅读 742 行生成器源码。类型映射 #L41-L63：1 位参数 SV `bit` / C `uint8_t`，2-8 位参数 SV `byte` / C `uint8_t`；`moduleBody` #L126-L171 与已生成的 `DiffExtLrScEvent.v` 的 include、宏门控与 `always @(posedge clock) if (enable)` 模板一致。
- 端口与参数过滤 #L191-L202：`DPIC` 生成 `io_*` 端口；当 `gen.bits.hasValid` 时从 `dpicFuncArgs` 过滤 `io_valid`，但模块端口仍保留 `io_valid`，与 RTL 中无读者的 `io_valid` 一致（S-LRSC-VALID-1）。
- 消费者函数生成 #L117-L124：`if (!diffstate_buffer) return;` 及 packet 赋值；#L204-L227 生成 packet 赋值与 `validAssign`，在 `hasValid` 且非 flatten 时无条件生成 `packet->valid = true;`（#L219），记为候选 S-LRSC-VALID-2。实际 C/C++ 实现与 `difftest-dpic.h` 未提供，consumer 副作用按设计规格 O-LRSC-CONSUMER 出域（不列为候选）。
- 过滤器 #L204-L210 有意从 packet 体赋值中排除 `io_coreid`、`io_index`、`io_address`，其中 `io_coreid` 通过 `getPacketDecl` #L89-L99 的 `DUT_BUF(io_coreid, ...)` 作为缓冲区索引使用，与生成器设计一致；该索引路径的 `byte`/`uint8_t` 转换与 S-LRSC-COREID-TYPE-1 相关。
- `DummyDPICWrapper` #L370-L379：`dpic.enable := io.valid && control.enable && !reset.asBool` 包含 `control.enable`，而盘点到的生成顶层无 `control` 端口且 enable 只剩 `io_valid & ~reset`，记为候选 S-LRSC-CTRLEN-1（父级绑定合同缺失，Q8）。
- 非功能观察：#L112 `perfCnt` 用 `getWidth / 8` 计算字节数，对 1 位参数 `io_success` 得 0 字节，仅影响 `CONFIG_DIFFTEST_PERFCNT` 诊断计数，不涉及本 DUT 功能要求，不升级为候选。
- 未发现参数越界、位宽截断、锁存或与生成 RTL 不一致的模板分支；`#L149` 同样在 `DIFFTEST` 分支生成 `include "DifftestMacros.svh"`，与 S-LRSC-MACRO-1 一致。

## 结构化静态审查

以下为本阶段唯一的 `kind: static_review` 块：`sources` 与盘点清单三份 RTL 一一对应；所有候选保持 `unconfirmed`，因为尚无动态运行、无独立判据且部分需求仍为 open。

```yaml
kind: static_review
dut: DummyDPICWrapper_LrScEvent
sources:
  - path: DummyDPICWrapper_LrScEvent/DummyDPICWrapper_LrScEvent.sv
    review: "已逐行审阅 19 行顶层 wrapper：无参数、无输出端口、无内部状态与锁存；唯一子模块 DiffExtLrScEvent dpic，clock 直连，enable=io_valid & ~reset 为组合门控，reset 只出现在 enable 表达式且不接 dpic；io_bits_valid、io_bits_success、io_bits_coreid[7:0] 分别连到 dpic.io_valid、io_success、io_coreid 且无位宽裁剪。DPIC.scala#L376 的 control.enable 未出现在本层端口或 enable 表达式，记为候选 S-LRSC-CTRLEN-1；无同沿多驱动、握手或背压逻辑，其余未发现控制、状态、位宽或时序异常。"
  - path: DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v
    review: "已逐行审阅 33 行：宏门控 #L2-L6 在 !SYNTHESIS && DIFFTEST 时 include DifftestMacros.svh（权威头文件缺失、仅有 UT 闭包桩，候选 S-LRSC-MACRO-1），#L15-L31 在 !SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA 时生成 DPI import 与 always 调用；DPI 原型 #L19-L22 为 void v_difftest_LrScEvent(input bit io_success, input byte io_coreid)，与 DPIC.scala 函数名及宽度映射一致；#L25-L28 在 posedge clock 上按组合 enable 单拍调用，无内部状态、输出端口、并发或多驱动。io_valid 端口 #L10 在函数体无读者且不在 DPI 实参中（候选 S-LRSC-VALID-1）；byte 与 C uint8_t 映射存在 Q5 类型边界（候选 S-LRSC-COREID-TYPE-1）。"
  - path: DummyDPICWrapper_LrScEvent/DPIC.scala
    review: "已审阅 742 行生成器源码：#L41-L63 类型映射、#L126-L171 moduleBody 模板与已生成 DiffExtLrScEvent.v 的 include/宏门控/posedge 调用一致；#L117-L124 dpicFunc 的 diffstate_buffer 与 packet 赋值属消费者副作用（O-LRSC-CONSUMER 出域）；#L191-L202 hasValid 时从 DPI 参数过滤 io_valid，与 RTL 未读 io_valid 一致（候选 S-LRSC-VALID-1）；#L219 在 hasValid 时无条件生成 packet->valid = true（候选 S-LRSC-VALID-2）；#L204-L227 通过 DUT_BUF(io_coreid,...) 使用 coreid 作缓冲区索引，与 S-LRSC-COREID-TYPE-1 相关；#L370-L379 DummyDPICWrapper 的 control.enable 未出现在生成顶层（候选 S-LRSC-CTRLEN-1）。#L112 getWidth/8 对 1 位参数计 0 字节仅影响 CONFIG_DIFFTEST_PERFCNT 诊断计数，未列为功能候选；未发现越界、锁存或未声明连接。"
candidates:
  - id: S-LRSC-VALID-1
    source: DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v
    line: 26
    hypothesis: "io_bits_valid 经 dpic.io_valid 传入模块后，io_valid 端口在函数体中没有任何读者，调用条件 if (enable) 仅取外层 enable=io_valid&~reset；当 io_valid=1、reset=0、io_bits_valid=0 的上升沿仍会发生 DPI 调用。若 LrScEvent bundle 的 valid 字段要求抑制或标记无效事件，该调用为非法副作用。"
    status: unconfirmed
    evidence: "DiffExtLrScEvent.v#L7-L28 中 io_valid 仅声明无引用；DummyDPICWrapper_LrScEvent.sv#L14 将 io_bits_valid 连到 dpic.io_valid；DPIC.scala#L198-L202 在 hasValid 时从 DPI 参数过滤 io_valid；设计规格 R-LRSC-003/Q3 与验证规格 S-LRSC-VALID-IGNORED 保持 inferred/gap，缺少独立 bundle 合同。当前真实全量 results/20261226T051627Z-0df7b77c（40 PASS，含节点 tests/test_basic_api_functional.py::test_api_valid_field_characterization_sequence）在构建 results/build-20261226T042345Z-884b92a9（rtl_defines=[]）上运行；编译产物无 v_difftest_LrScEvent 符号，env.dpi_observation_available=False，该节点只核对 6 引脚输入快照与候选使能性质，未观察 DPI 调用，不能区分 io_bits_valid=0/1 时是否调用。缺少目标宏构建/测试侧 DPI 桩与 Q3/Q1 确认，无动态可区分证据，保持 unconfirmed。"
  - id: S-LRSC-VALID-2
    source: DummyDPICWrapper_LrScEvent/DPIC.scala
    line: 219
    hypothesis: "生成器在 hasValid 为真且非 flatten 时无条件生成 packet->valid = true，并把 io_valid 从 DPI 实参中过滤；因此当外层 io_valid=1 而 io_bits_valid=0 时，消费者收到的 packet 仍被标记 valid=true，内部 valid 位信息丢失。"
    status: out-of-domain
    evidence: "DPIC.scala#L198-L202 过滤 io_valid、#L219 生成 packet->valid = true；已生成 DiffExtLrScEvent.v#L19-L27 的 DPI 实参只有 io_success 与 io_coreid。承接范围：packet->valid 赋值作用于未提供的 difftest 消费者缓冲/参考状态，设计规格 O-LRSC-CONSUMER 与验证规格 S-LRSC-CONSUMER-EFFECT 已将该层效果划为 out-of-domain，归 difftest 运行库与 valid 字段需求负责人（Q3）承接；独立依据为上述已验收规格条目及 DPIC.scala#L117-L124 的 diffstate_buffer 路径。当前全量 results/20261226T051627Z-0df7b77c 的 S-LRSC-VALID-IGNORED 节点 tests/test_basic_api_functional.py::test_api_valid_field_characterization_sequence 在 rtl_defines=[] 构建下仅核对输入链，不能证明或排除消费者 packet 标记行为；本层 io_bits_valid 端口行为仍见 S-LRSC-VALID-1（unconfirmed），残余未关闭。"
  - id: S-LRSC-COREID-TYPE-1
    source: DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v
    line: 21
    hypothesis: "DPI 原型把 8 位 io_coreid 声明为 SV 有符号 byte，而 DPIC.scala#L44 为 C 侧生成 uint8_t；当 io_coreid 为高位值（如 0x80、0xFF）时，符号扩展或符号比较可能使消费者收到或索引到与原始 8 位位型不同的 coreid。"
    status: unconfirmed
    evidence: "DiffExtLrScEvent.v#L21 声明 input byte io_coreid；DPIC.scala#L44 将 2-8 位 SV 参数映射为 byte、C 参数映射为 uint8_t，#L89-L99 以 io_coreid 作 DUT_BUF 索引；设计规格 Q5 与 R-LRSC-004 仅有推断，无独立 LrScEvent 字段合同。当前真实全量 results/20261226T051627Z-0df7b77c（40 PASS，含节点 tests/test_basic_api_functional.py::test_api_payload_observable_sequence）在构建 results/build-20261226T042345Z-884b92a9（rtl_defines=[]）上运行；该节点只验证驱动到 6 引脚输入快照的原始 8 位 0x80/0xFF 不含符号扩展，当前构建无 DIFFTEST 分支、无 C 桩与 DPI 实参观察，不能证明或排除 byte→uint8_t 传递差异；保持 unconfirmed，下一实验目标宏构建接入按 uint8_t 记录的测试侧桩。"
  - id: S-LRSC-MACRO-1
    source: DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v
    line: 4
    hypothesis: "在 !SYNTHESIS && DIFFTEST 组合下 include 的 DifftestMacros.svh 在工作区缺失，目标构建会因预处理缺头失败；若外部提供的头文件定义 CONFIG_DIFFTEST_FPGA，则 #L15-L31 的 DPI import 与 always 调用被整体编译掉，DUT 无可观察行为，R-LRSC-001..005 不适用于该构建。"
    status: unconfirmed
    evidence: "DiffExtLrScEvent.v#L2-L6 与 #L15-L31 的宏门控；DPIC.scala#L149 生成同一 include；权威 DifftestMacros.svh 仍缺失，当前仅 ut_project/rtl_include/DifftestMacros.svh 的 UT 构建闭包桩（无 CONFIG_DIFFTEST_* 定义）。当前原生构建 results/build-20261226T042345Z-884b92a9 在 rtl_defines=[] 下成功（build.json ok=true，include_dirs 指向 ut_project/rtl_include），DIFFTEST 未定义故 #L4 未 include、#L15-L31 被编译掉；当前全量 results/20261226T051627Z-0df7b77c 40 PASS 也仅代表无 DPI 分支的输入链运行。设计规格 Q1/R-LRSC-007 仍为 open，目标宏配置与权威头文件未确认，无法验证目标构建缺头失败或 CONFIG_DIFFTEST_FPGA 分支，保持 unconfirmed。"
  - id: S-LRSC-CTRLEN-1
    source: DummyDPICWrapper_LrScEvent/DPIC.scala
    line: 376
    hypothesis: "生成器 DummyDPICWrapper 以 io.valid && control.enable && !reset.asBool 生成 dpic.enable，而盘点到的生成顶层没有 control 端口且 enable 只剩 io_valid & ~reset；若该绑定中父级 control.enable 并非恒为常量真，则生成 RTL 丢失 control 门控，在 control 禁用期间仍可能调用 DPI。"
    status: out-of-domain
    evidence: "DPIC.scala#L370-L379 显示 control.enable；DummyDPICWrapper_LrScEvent.sv#L11-L17 无 control 端口且 enable=io_valid & ~reset。承接范围：control.enable 由父级实例 XSTop...difftest_lrsc_1 产生且未导出到本层端口，设计规格 O-LRSC-CTRLEN（Q8）与验证规格 S-LRSC-PARENT-CTRLEN 已判定该责任属父级实例与绑定合同（out-of-domain）；独立依据为上述已验收规格条目。当前全量 results/20261226T051627Z-0df7b77c 的构建 results/build-20261226T042345Z-884b92a9（rtl_defines=[]）无 control 端口且无 DPI 分支，本层无法动态区分；本层不证明 control.enable，若父级确认其非恒定真则转父级集成验证，残余不关闭。"
```

## 阶段 16 动态复核

- 复核依据：当前原生构建 `ut_project/results/build-20261226T042345Z-884b92a9`（`build.json` 中 `ok=true`、`options.rtl_defines=[]`、`include_dirs=[ut_project/rtl_include]`，仅有 4 行 UT 构建闭包桩 `DifftestMacros.svh` 且不定义任何 `CONFIG_DIFFTEST_*`）；当前全量 `ut_project/results/20261226T051627Z-0df7b77c`（`manifest.json` 为 committed、`tests.PASS=40`、`functional_groups=5`，`receipt.json` seed=472562、signature=`e6586845418b3a58e908aa1e5e159c994154c86e5f1337ad9266361e3b761cf4`）。
- 复核节点：`tests/test_basic_api_functional.py::test_api_valid_field_characterization_sequence`、`tests/test_basic_api_functional.py::test_api_payload_observable_sequence`、`tests/test_basic_api_functional.py::test_api_no_call_observable_sequence`、`tests/test_env_selftest.py::test_env_dpi_observation_boundary_is_explicit`、`tests/test_native_fixture_selftest.py::test_native_dut_fixture`，均在上述全量 40 PASS 中。这些用例只核对 6 引脚输入快照、候选使能 `enable = io_valid & ~reset` 与 `env.dpi_observation_available=False` 的观察边界，不观察 DPI 调用次数、时刻或实参。
- 观察边界核对：`rtl_defines=[]` 未启用 `DIFFTEST`，`DiffExtLrScEvent.v#L15-L31` 不编入编译产物；在 `ut_project/dut` 编译产物中检索 `v_difftest_LrScEvent` 仅命中 RTL 源文件 `DiffExtLrScEvent.v`，无测试侧 DPI 桩，DUT 无输出端口。
- 候选判定汇总：S-LRSC-VALID-1 保持 `unconfirmed`（Q3 缺独立合同且当前构建无法观察调用）；S-LRSC-VALID-2 标为 `out-of-domain`（packet->valid 属 O-LRSC-CONSUMER 消费者层，DUT 侧端口语义仍在 S-LRSC-VALID-1 保留残余）；S-LRSC-COREID-TYPE-1 保持 `unconfirmed`（Q5 无独立合同、无 C 桩与 DPI 实参观察）；S-LRSC-MACRO-1 保持 `unconfirmed`（Q1 目标宏配置与权威头文件未确认，当前仅证明 `rtl_defines=[]` 可构建且无 DPI 分支）；S-LRSC-CTRLEN-1 标为 `out-of-domain`（父级实例与绑定合同责任，本层无 control 端口）。无候选具备 `rtl` 或 `ruled-out` 所需的当前 `run`、失败 `nodeids` 与 `waveform_evidence` 反证，不生成 Bug，不臆造新实验或伪称排除。

## 后续实验

- S-LRSC-VALID-1：取得 LrScEvent `valid` 字段合同（Q3）并确认目标宏配置/权威头文件（Q1）后，在启用 DIFFTEST 的目标原生构建接入测试侧 `v_difftest_LrScEvent` 桩，对比 `io_bits_valid=0/1` 两种使能沿的调用次数与参数。
- S-LRSC-VALID-2：由 difftest 运行库/需求负责人按 O-LRSC-CONSUMER 与 Q3 提供消费者实现及 valid 语义后，在消费者侧验证 packet->valid；本层不关闭。
- S-LRSC-COREID-TYPE-1：按 S-LRSC-PAYLOAD 场景驱动 `io_bits_coreid` 的 0x80、0xFF 等高位边界，在目标构建中由 C 桩按 `uint8_t` 记录原始位型并与输入历史逐身份比较（Q5）。
- S-LRSC-MACRO-1：请用户/设计负责人确认目标宏配置（`!SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA`）并提供权威 `DifftestMacros.svh` 的受控来源，登记 `ut_native_build_recipe` 后在不编造头文件或宏的前提下核对预处理分支与 DPI 符号解析（Q1/R-LRSC-007）。
- S-LRSC-CTRLEN-1：请父级/设计负责人提供 `XSTop...difftest_lrsc_1` 实例中 `control.enable` 的取值与生成配置，确认其为常量真或被正确合并；若为变量，转到父级集成合同验证，本层不自行关闭。
