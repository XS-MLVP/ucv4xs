
# LoadUnitS4 静态候选审查

## 范围与依据

本轮依据 `UTProject(action="inspect")` 的盘点结果，对 LoadUnitS4 的两份已盘点 RTL 来源逐文件审阅，对照 `ut_project/docs/spec/design/LoadUnitS4.md` 的控制、状态、位宽、连接与时序要求记录分析与可证伪候选。盘点身份：`LoadUnitS4/LoadUnitS4.sv` SHA-256 `52714405bef947da44184e6f5755ce4f7a1bfd4ac8f8c0cd75f5ec8d5850f343`，`LoadUnitS4/NewLoadUnit.scala` SHA-256 `02e6616754d9c8a414fcb56357c8f9d77e2ffa3f9f9432a2af38c4fae5e1bf05`。当前规格为 derive 模式，要求依据仍为 inferred/open；以下候选只表示静态怀疑，不表示已动态确认的设计缺陷。阶段 16 动态复核沿用同一盘点身份与当前签名全量 `results/20261226T050637Z-9aa016dd`，未改写 RTL、测试或构建。

## 逐源分析

### LoadUnitS4/LoadUnitS4.sv

已逐行审阅 :1-140。:2-91 声明 44 个输入与 44 个输出端口（各 1+301=302 bit）；输入输出前缀分别为 `io_pipeIn_` 与 `io_unalignConcat_`，后缀、方向与位宽一一对应，无 clk/reset 端口、无 ready 端口、无内部状态。:93-138 共 44 条连续 `assign`，逐字段检查 valid、entrance、10 个 exceptionVec 稀疏位、trigger、vaddr、fullva、mask、paddr、tlbException_vaNeedExt、gpaddr、isForVSnonLeafPTE、mshrId、replayQueueIdx、11 个 cause 稀疏位、specialModeReplay、handledByMSHR、tlbId、tlbFull、causeOrR、matchInvalid、shouldWakeup、hasException、headAlwaysWriteback、writebackDependOnTail、shouldRarViolation，全部为同拍逐位恒等赋值，未发现条件门控、位交换、截断、延迟寄存或未连线；模块无 branch/if/case。接口边界上的稀疏 cause 缺位见候选 S-CAUSE-1。阶段 16 复核原生包装 `ut_project/dut/LoadUnitS4/LoadUnitS4_top.sv:4-91` 与 RTL 端口一致：只声明 44 个输入与 44 个输出引脚，无 ready、无 cause_7/cause_12、无未导出 LoadStageIO 字段端口。

### LoadUnitS4/NewLoadUnit.scala

已审阅 LoadUnitS4 类（:1908-1919）、LoadUnitStage 基类 IO 规则（:2295-2311）、父块 NewLoadUnit 的 S3/S4 连线（:2100-2119）以及 S3 对 `s4Head` 的消费者读取（:1411-1428、:1431-1436、:1457-1463、:1598-1605、:1638、:1654-1659、:1689-1690、:1822-1825）。:1912-1914 仅声明 ValidIO 的 `unalignConcat`；:1916 将 Flipped DecoupledIO 的 `io_pipeIn.get.ready` 恒置 true；:1917-1918 将 `io_pipeIn.get.valid` 与完整 `io_pipeIn.get.bits` 直接赋给 `unalignConcat`，类内无状态、无门控、无额外控制分支。父块 :2115 以 `s4 <> s3` 连接 S3 pipeOut 到 S4 pipeIn，:2119 连接 `s3.io.unalignConcat <> s4.io.unalignConcat`。源码主体与生成 RTL 的直通语义一致，但生成端口较源码 LoadStageIO 明显裁剪，且源码 always-ready 无导出口，形成 S-FIELDS-1 与 S-READY-1 两个接口边界候选。文件内另有多处 S3 消费的未导出字段、性能字段与稀疏 cause 使用点，均按其实际物理行归入候选证据。阶段 16 另核对 S2 的 cause 赋值 `:1126-1142`：共 13 个具名 cause，其中 `C_WF` 与 `C_MF` 恒置 false.B，其余 11 个有组合驱动条件；因未提供 `LoadReplayCauses` 定义，无法从源码确定导出索引 0..6、8..11 与具名 cause 的对应，也无法判断缺失索引 7/12 是否保留不使用。

## 结构化静态审阅

```yaml
kind: static_review
dut: LoadUnitS4
sources:
  - path: LoadUnitS4/LoadUnitS4.sv
    review: 已逐行审阅 :1-140；:2-91 的 44 入/44 出端口位宽与后缀一一对应且无 clk/reset/ready；:93-138 的 44 条 assign 均为同拍逐位恒等直通，无状态、无门控、无位交换或延迟；接口边界疑点见 S-CAUSE-1。阶段 16 核对原生包装 LoadUnitS4_top.sv:4-91 仅含同样的 44 对引脚，无隐藏的 ready、cause_7/12 或未导出字段端口。
  - path: LoadUnitS4/NewLoadUnit.scala
    review: 已审阅 :1908-1919 LoadUnitS4 类、:2295-2311 LoadUnitStage IO 规则、:2100-2119 父块 S3/S4 连线、S3 消费者 :1411-1428/:1431-1436/:1457-1463/:1598-1605/:1638/:1654-1659/:1689-1690/:1822-1825；类内 valid/ready/bits 为组合直通且无状态，生成端口裁剪与 always-ready 缺失构成 S-FIELDS-1、S-READY-1 静态候选；阶段 16 补查 S2 cause 赋值 :1126-1142（13 个具名 cause，C_WF/C_MF 恒为 false.B），缺 LoadReplayCauses 定义无法映射缺失索引 7/12。
candidates:
  - id: S-FIELDS-1
    source: LoadUnitS4/NewLoadUnit.scala
    line: 1918
    hypothesis: "源码 :1918 将完整 io_pipeIn.get.bits 直通给 unalignConcat.bits，但生成 LoadUnitS4.sv:2-91 仅导出 43 个载荷字段；S3 在 :1431/:1436/:1654-1658/:1690/:1822/:1825 读取的 uop.robIdx、uop.lqIdx、hasROBEntry、perfMdpAddrValid/Strict/Hit、perfWaitStoreRetired、perfIsCmaReplay、addrInvalidSqIdx、lrqAmbReplay、sqSbufferForwarded 等字段无对应 DUT 端口，若该生成边界用于完整集成，这些字段可能未驱动或被常量替代，导致 S3 行为偏离源语义"
    status: out-of-domain
    evidence: "阶段 16 复核：本层生成的 LoadUnitS4.sv:2-91 与原生包装 LoadUnitS4_top.sv:4-91 均只有 44 对输入/输出端口，不含 uop.robIdx、uop.lqIdx、hasROBEntry、perfMdpAddrValid/Strict/Hit、perfWaitStoreRetired、perfIsCmaReplay、addrInvalidSqIdx、lrqAmbReplay、sqSbufferForwarded 的引脚；这些字段的 S3 消费点在父块 NewLoadUnit.scala:1431/:1436/:1654-1658/:1690/:1822/:1825，不在本 DUT 顶层。设计规格 §3.1/OBS-19/OBS-21 与验证规格 S-OBS-UNEXPORTED 将该生成边界差集归 NewLoadUnit 父块集成/设计 owner 承接，本层无合法激励或观察路径，无法用定向 RunToffee 区分该假设。现有签名全量 results/20261226T050637Z-9aa016dd 的 tests/test_api_functional.py::test_api_exported_field_map_all_compared 与 tests/test_bundle_selftest.py::test_bundle_binds_all_real_ports_with_unique_ownership 为 PASS，仅证明已导出的 44 端口映射和绑定（后者为自检，不计功能信用），不覆盖未导出字段。残余：缺 LoadStageIO 完整定义与 soc-split 裁剪依据；下一步由设计 owner 提供合同并在 NewLoadUnit 父块集成上以互异合法字段向量与独立模型比较相关输出。"
  - id: S-READY-1
    source: LoadUnitS4/NewLoadUnit.scala
    line: 1916
    hypothesis: "源码 :1916 将 Flipped DecoupledIO 的 io_pipeIn.get.ready 恒置 true，但生成 LoadUnitS4.sv:2-91 无 io_pipeIn_ready 端口；父块 :2115 以 s4 <> s3 连接 S3 pipeOut，若生成边界裁剪 ready 后上游 S3 的 pipeOut.ready 未获驱动或被常量替代，可能改变 S3 pipeOut 的接收与 valid 保持行为"
    status: out-of-domain
    evidence: "阶段 16 复核：本层生成 RTL LoadUnitS4.sv:2-91 与原生包装 LoadUnitS4_top.sv:4-91 无 io_pipeIn_ready 或任何 ready 端口；源码 :1916 的 always-ready 输出依赖 LoadUnitStage.io_pipeIn 的 Flipped DecoupledIO（:2301-2303）与父块 :2115 的 s4 <> s3 连接，握手行为不在本 DUT 顶层。设计规格 §2.3/OBS-20/REQ-HANDSHAKE 与验证规格 S-HANDSHAKE-NO-READY 已将其判为出域并由 NewLoadUnit 父块集成/设计 owner 承接。现有签名全量 results/20261226T050637Z-9aa016dd 的 tests/test_bundle_selftest.py::test_bundle_binds_all_real_ports_with_unique_ownership 为 PASS，确认实际引脚仅 44 对且无 ready（自检，不计功能信用）；本层无 ready 激励/观察路径，未运行定向实验。残余：缺父块完整生成网表/soc-split 裁剪说明；下一步由 NewLoadUnit 父块集成或设计 owner 核对 s3.io_pipeOut.ready 的实际驱动，并在父块层以合法 load 序列和独立模型比较 S3→S4 接受与 pipeOut.valid 保持/清除。"
  - id: S-CAUSE-1
    source: LoadUnitS4/LoadUnitS4.sv
    line: 25
    hypothesis: "生成 LoadUnitS4.sv:25-35 与 :69-79 只导出 cause_0..6 与 cause_8..11 共 11 位，缺少 cause_7 与 cause_12；源码 :1918 整包直通 cause 且在 NewLoadUnit.scala:1417/:1467-1469/:1598/:1603 被 S3 读取并进入 PriorityEncoderOH，若源级 cause 向量存在可合法置位的 bit 7 或 bit 12，则生成边界会丢失这些重放原因并改变 S3 原因优先级或重复判定"
    status: out-of-domain
    evidence: "阶段 16 复核：本层生成 RTL LoadUnitS4.sv:25-35、:69-79 与原生包装 LoadUnitS4_top.sv:26-36、:70-80 的输入和输出都只有 cause_0..6、8..11，缺少 cause_7 与 cause_12 引脚，本层无法激励或观察这两位；源码 :1918 整包直通，S3 的读取与 PriorityEncoderOH 位于父块 :1417/:1467-1469/:1598/:1603。源码 S2 cause 赋值 :1126-1142 显示 13 个具名 cause 中 C_WF 与 C_MF 恒为 false.B，但缺 LoadReplayCauses 定义，不能确认索引 7/12 是否对应这两个恒零原因或生产可达原因；LoadUnitS4/verification__README.md:104 仅记录历史未覆盖 toggle 含 LQ cause 7/12，不构成可达或不可达证明。设计规格 OBS-13/OBS-19 与验证规格 S-OBS-UNEXPORTED 将未导出 cause 位及合法组合归 NewLoadUnit 父块集成/设计 owner 承接。现有签名全量 results/20261226T050637Z-9aa016dd 的 tests/test_api_functional.py::test_api_payload_directed_boundaries 与 tests/test_api_functional.py::test_api_payload_swap_identity 为 PASS，确认已导出的 11 个 cause 位在 walking-1/walking-0 与互异字段载荷下逐位比较通过，但不能测试缺失位；本层无区分 bits 7/12 的定向实验，未重跑。残余：缺 LoadReplayCauses 枚举定义与 soc-split 裁剪依据；下一步由设计 owner 确认 bit 7/12 对应原因及生产可达性，若可达则在父块层构造仅 bit 7/12 与邻近位不同的合法重放原因，用独立原因映射 oracle 比较 S3 的 rep_info.cause 与 need_rep。"
```

## 候选详情与后续实验

### S-FIELDS-1（接口字段裁剪）

- 怀疑依据：源码按完整 LoadStageIO 整包直通（`LoadUnitS4/NewLoadUnit.scala:1918`），但生成 RTL 仅 43 个导出载荷字段（`LoadUnitS4/LoadUnitS4.sv:2-91`），而 S3 仍读取多个无端口字段（`:1431`、`:1436`、`:1654-1658`、`:1690`、`:1822`、`:1825`）。
- 合法触发条件：完整 `NewLoadUnit` 集成中，合法 load 到达 S3 且 `s4HeadValid=1`、kill=0 时，S3 的错误/性能/重放路径读取上述字段（例如 unalign head/tail 身份匹配、perfMdpAddr 统计、LRQ 歧义重放与 store-set 检查）。独立 DUT 顶层无对应端口，无法直接触发。
- 阶段 16 复核结论：`out-of-domain`。本层生成 RTL（`LoadUnitS4/LoadUnitS4.sv:2-91`）与原生包装（`ut_project/dut/LoadUnitS4/LoadUnitS4_top.sv:4-91`）均无这些字段的输入/输出引脚，独立 DUT 无法施加或观察；S3 消费点位于父块 `NewLoadUnit.scala:1431/:1436/:1654-1658/:1690/:1822/:1825`，设计规格 §3.1/OBS-19/OBS-21 与验证规格 S-OBS-UNEXPORTED 均将该差集归 NewLoadUnit 父块集成/设计 owner 承接。现有签名全量 `results/20261226T050637Z-9aa016dd` 的 `tests/test_api_functional.py::test_api_exported_field_map_all_compared` 与 `tests/test_bundle_selftest.py::test_bundle_binds_all_real_ports_with_unique_ownership` 为 PASS，只证明已导出的 44 端口映射与绑定（后者为自检，不计功能信用），不能观察未导出字段；没有可在本层区分该假设的定向实验，故本轮未重跑。
- 缺失证据与下一实验：缺 `LoadStageIO` 完整定义与 soc-split 裁剪依据；由设计 owner 提供合同，在 NewLoadUnit 父块集成中以互异合法字段值向量和独立模型比较相关输出（robIdx/lqIdx/hasROBEntry/perfMdpAddr*/addrInvalidSqIdx/lrqAmbReplay/sqSbufferForwarded）。不据此宣称系统已排除该风险。

### S-READY-1（always-ready 端口缺失）

- 怀疑依据：`LoadUnitS4/NewLoadUnit.scala:1916` 的 `io_pipeIn.get.ready := true.B` 为 Flipped DecoupledIO 的 ready 输出，生成 RTL 无 `io_pipeIn_ready`（`LoadUnitS4/LoadUnitS4.sv:2-91`）；父块 `:2115` 依赖 `s4 <> s3` 完成连接。
- 合法触发条件：父块 `NewLoadUnit` 中 S3 产生 `io_pipeOut.valid` 的合法 load 事务，特别在 S3 `pipeOut.valid=1` 持续或受 kill/endPipe 影响的相邻周期，观察上游 ready 驱动与 `pipeOut.valid` 的保持/清除。
- 阶段 16 复核结论：`out-of-domain`。本层生成 RTL（`LoadUnitS4/LoadUnitS4.sv:2-91`）与原生包装（`LoadUnitS4_top.sv:4-91`）无 `io_pipeIn_ready` 或任何 ready 端口；源码 `:1916` 的 always-ready 输出依赖 `LoadUnitStage.io_pipeIn` 的 Flipped DecoupledIO（`:2301-2303`）与父块 `:2115` 的 `s4 <> s3` 连接，握手行为不在本 DUT 顶层。设计规格 §2.3/OBS-20/REQ-HANDSHAKE 与验证规格 S-HANDSHAKE-NO-READY 已将其判为出域并由 NewLoadUnit 父块集成/设计 owner 承接。现有签名全量 `results/20261226T050637Z-9aa016dd` 的 `tests/test_bundle_selftest.py::test_bundle_binds_all_real_ports_with_unique_ownership` 为 PASS，确认实际引脚仅 44 对、无 ready（自检，不计功能信用）；本层无 ready 激励/观察路径，故未运行定向实验。
- 缺失证据与下一实验：缺父块完整生成网表/soc-split 裁剪说明；由 NewLoadUnit 父块集成或设计 owner 核对 `s3.io_pipeOut.ready` 的实际驱动（恒 1、未驱动或其他逻辑），并在父块层以合法 load 序列和独立模型比较 S3→S4 接受与 `pipeOut.valid` 保持/清除。不虚构本层 ready 端口或握手义务。

### S-CAUSE-1（稀疏 cause 位缺失）

- 怀疑依据：生成端口只含 cause_0..6、8..11（`LoadUnitS4/LoadUnitS4.sv:25-35`、`:69-79`），源码整包直通 cause（`LoadUnitS4/NewLoadUnit.scala:1918`），S3 在 `:1417`、`:1467-1469`、`:1598`、`:1603` 读取并做优先级编码；`LoadUnitS4/verification__README.md:104` 记有历史未覆盖的 LQ cause 7/12 toggle。
- 合法触发条件：若独立 `LoadReplayCauses` 合同确认 bit 7 或 bit 12 对应生产可达重放原因，则在父块集成中由合法 load 事务产生该原因时需要保持原样到达 S3 的 `lqWriteCause`/输出。
- 阶段 16 复核结论：`out-of-domain`。本层生成 RTL（`LoadUnitS4/LoadUnitS4.sv:25-35`、`:69-79`）与原生包装（`LoadUnitS4_top.sv:26-36`、`:70-80`）的输入和输出都只有 cause_0..6、8..11，缺少 cause_7 与 cause_12 引脚，本层无法激励或观察这两位；源码 `:1918` 整包直通，S3 的读取与 `PriorityEncoderOH` 位于父块 `:1417/:1467-1469/:1598/:1603`。源码 S2 的 cause 赋值 `:1126-1142` 显示 13 个具名 cause 中 `C_WF` 与 `C_MF` 恒为 false.B，但缺 `LoadReplayCauses` 定义，不能确认索引 7/12 是否对应这两个恒零原因或生产可达原因；`LoadUnitS4/verification__README.md:104` 仅记录历史未覆盖 toggle 含 LQ cause 7/12，不构成可达或不可达证明。设计规格 OBS-13/OBS-19 与验证规格 S-OBS-UNEXPORTED 将未导出 cause 位及合法组合归 NewLoadUnit 父块集成/设计 owner 承接。现有签名全量 `results/20261226T050637Z-9aa016dd` 的 `tests/test_api_functional.py::test_api_payload_directed_boundaries` 与 `tests/test_api_functional.py::test_api_payload_swap_identity` 为 PASS，确认已导出的 11 个 cause 位在 walking-1/walking-0 与互异字段载荷下逐位比较通过，但不能测试缺失位；本层无区分 bits 7/12 的定向实验，故未重跑。
- 缺失证据与下一实验：缺 `LoadReplayCauses` 枚举定义与 soc-split 裁剪依据；由设计 owner 确认 bit 7/12 对应的原因及是否生产可达（若保留不使用，可关闭为裁剪等价；若可达，需在父块层构造仅 bit 7/12 与邻近位不同的合法重放原因，用独立原因映射 oracle 比较 S3 的 `rep_info.cause` 与 `need_rep`）。不把端口缺失直接定为缺陷。

## 动态复核记录（阶段 16）

- 复核输入：`UTProject(action="inspect")` 确认盘点身份未变；`UTProject(action="runs")` 当前签名全量为 `results/20261226T050637Z-9aa016dd`（22 PASS，7 个 active 功能节点 + 15 个自检，`comparison_run` 为上一全量，`delta_count=0`）。
- 逐候选结论：S-FIELDS-1、S-READY-1、S-CAUSE-1 均涉及本 DUT 生成边界未导出字段/位或父块握手连接；本层没有相应合法激励或观察引脚，无法通过定向 RunToffee 区分其假设，因此三项均标 `out-of-domain` 并写明承接方与缺失合同，未改标 `rtl`、未声称做过新的动态实验、未发布 CASE。
- 现有原件支持范围：当前全量的 7 个 active 功能节点与端口绑定自检只证明已导出的 44 对端口、43 个载荷字段/301 bit（含 11 个 cause 位）的映射、同拍比较与完成性；不证明未导出 LoadStageIO 字段、always-ready 或 cause_7/12 的恒等性，也不替代父块集成验收。
- 未决项保持：`design__load-s4.md:10-13` 字段数/异常位冲突（R1）、valid=0 payload 比较口径（R2）、producer 合法域（R4）与设计 owner 签核仍按设计规格 §5.2/§7 和验证规格未分类项保持 open/inferred。

## 静态已核对项与未决说明

- 已在静态层面核对且未发现缺陷的部分：44 条 assign 的字段名称、位宽、方向、位序逐位对应；无 valid 门控导致的数据条件变化；无寄存器/时钟/复位状态；无分支表达式。故没有为纯生成直通逻辑制造缺陷标记或波形占位。
- 不构成静态 Bug 候选、但保留为要求合同未决项的事项：`design__load-s4.md:10-13` 的 41 字段/6 异常位/specialModeRequest 与 RTL 的 43 字段/10 异常位/specialModeReplay 冲突；`verification__README.md:80` 的 valid=0 不比较 payload 与 `design__load-s4.md:10-13` 全部恒等冲突；合法 producer 输入域与设计 owner 签核状态未确认。这些项在 `ut_project/docs/spec/design/LoadUnitS4.md` 的 R1/R2/R4 与 REQ-PAYLOAD-VALID0/REQ-LEGAL 中保持 open/inferred，本阶段不把它们写成已验证或已确认缺陷。
