
# MissReadyGen 静态候选审查

## 范围与来源

本轮按 `UTProject(action="inspect")` 的 RTL 盘点（sha256 与 `ut_project/results/input_inventory.json` 一致）逐文件阅读两份真实源码，并对照 `ut_project/docs/spec/design/MissReadyGen.md` 的控制、状态、位宽、时序、连接与观察精度要求。两份源码版本与设计规格登记一致：`MissReadyGen/MissReadyGen.sv` sha256 `dd24eafdb1aa93ecc4f5613b4da22d9a43ff57872a620ec1bab4b59447163489`，`MissReadyGen/DCacheWrapper.scala` sha256 `c52c521b927b8a6519d8e589baf6f612d7f606bf8c9fa47ee61ea6e0cd2beb4b`。

逐文件结构核对结果：

- `MissReadyGen/MissReadyGen.sv`（195 行）：端口 2-129 行；131-134 行为 4 路 `io_in_i_ready = io_queryMQ_i_ready`；135-154、155-167、168-180、181-193 行为各通道 valid 与全部 payload 字段的逐字段恒等 `assign`。共 63 个输出，每个输出恰有一条连续赋值；共 63 个输入（4 路 ready 与 4 路 valid+payload），每个输入恰被使用一次；所有字段输入/输出声明位宽一致（source 4、pf_source 3、cmd 5、addr 48、vaddr 50、vaddrAlias 2、vaddrSet 8、full_overwrite 1、word_idx 3、amo_data 128、amo_mask 16、amo_cmp 128、req_coh_state 2、id 6、isBtoT 1、occupy_way 4、cancel 1、store_data 512、store_mask 64、isSpecMiss 1）。无寄存器、无时钟/复位端口、无 always/initial、无断言、无组合环或未驱动/多驱动输出。静态上未发现控制、状态、位宽、时序或连接缺陷；`cancel` 只是 payload 透传位，不存在取消/清除逻辑。
- `MissReadyGen/DCacheWrapper.scala`（审阅片段 860-1039、1060-1149、1540-1659 行及 `MissReq`/`MissReqPortCount` 引用检索）：969-988 行 `class MissReadyGen(val n: Int)` 中 `io.in = Vec(n, Flipped(DecoupledIO(new MissReq)))`、`io.queryMQ = Vec(n, new DCacheMQQueryIOBundle)`；977-982 行逐通道 `q.req.valid := io.in(idx).valid` 与 `q.req.bits := io.in(idx).bits` 整体赋值；983-987 行逐通道 `r.ready := mqReadyVec(idx)`，无 valid 依赖、无跨通道耦合、无状态元件、无 assert。935-939 行下游 `DCacheMQQueryIOBundle(req = ValidIO(new MissReq), ready = Input(Bool()))`。1577-1593 行父层以 `MissReqPortCount` 实例化并绑定 MainPipe/LDU/STU 通道，1611 行 `queryMQ` 对接 `missQueue.io.queryMQ`；1075-1085 行显示 `StorePrefetchL1Enabled` 与 `MetaReadPort/TagReadPort` 关系，1113-1117 行注释给出“启用 store prefetch 时 main pipe*1 + load pipe*3 + store pipe*1，否则 main pipe*1 + load pipe*3”的通道数口径。检索整个提供片段未见 `class MissReq`、`MissReqPortCount`、`LduCnt`、`StaCnt`、`StorePrefetchL1Enabled` 的定义。

## 静态候选

候选均为静态怀疑，已在阶段 16 依据当前签名全量 `results/20261225T112834Z-8a2d71b3`（18/18 PASS，0 FAIL，0 UNCERTAIN）复核合法可达性、独立要求与现有原件；无候选的方面已在逐源审阅中如实记录，不制造 Bug 或波形占位。导出端口可观察部分已有真实 DUT 的独立比较证据，未导出字段、`MissReq` 定义与父层配置参数仍不可由本层动态观察；无真实失败节点，不声称 `rtl`，不虚构 FAIL 或波形证据。

```yaml
kind: static_review
dut: MissReadyGen
sources:
  - path: MissReadyGen/MissReadyGen.sv
    review: 已逐行审阅 195 行真实源码；核对 63 个输出的单驱动恒等 assign、63 个输入的完整使用、各通道字段位宽一致、无时钟/复位/状态/断言/组合环，无控制、状态、位宽或时序缺陷候选；通道字段集不对称与未导出字段候选见 S-FIELD-ASYM 与 S-TYPE-WIDTH。
  - path: MissReadyGen/DCacheWrapper.scala
    review: 已审阅 MissReadyGen 类（969-988）、DCacheMQQueryIOBundle（935-939）、父层实例与通道绑定（1577-1593,1611）、通道数注释与端口配置（1075-1085,1113-1117）及相关引用检索；逐通道整体 valid/bits 与 ready 赋值无状态、无跨通道耦合、无断言；发现导出端口与统一 Vec(new MissReq) 类型不一致及父层配置/索引依赖候选，见 S-FIELD-ASYM、S-TYPE-WIDTH、S-CONFIG-PORT。
candidates:
- id: S-FIELD-ASYM
  source: MissReadyGen/MissReadyGen.sv
  line: 37
  hypothesis: 导出端口通道 0 有 19 个字段（含 pf_source/full_overwrite/word_idx/amo_*/store_*）但无 isSpecMiss，通道 1..3 各 12 个字段（含 isSpecMiss）但无通道
    0 的 store/amo 等字段；而 Chisel 源 DCacheWrapper.scala:971 对全部 n 通道使用同一 MissReq 类型并整体赋值 q.req.bits := io.in(idx).bits（:980），生成
    RTL 的字段集不对称无法由该源直接导出，可能为端口裁剪或源/生成版本不一致，导致缺失字段的透传正确性在本层不可观察。
  status: unconfirmed
  evidence: 阶段 16 复核：合法可达性：导出端口可驱动 4 通道全部字段，但通道 0 缺失 isSpecMiss、通道 1..3 缺失 store/amo/pf_source/word_idx/full_overwrite 等字段在导出端口不存在，本层无法驱动或观察；独立要求：提供功能点仅描述导出字段集且非
    owner 确认规格，设计规格 OP-CH0/OP-CH1 保持 inferred/open，class MissReq 定义与生成时 firtool 端口清单/版本记录仍缺失。现有原件：签名全量 results/20261225T112834Z-8a2d71b3
    18/18 PASS，其中 nodeid tests/test_basic_api.py::test_api_field_asymmetry 在真实 DUT 上确认通道 0 独有字段逐位透传且通道 1..3 isSpecMiss 归属正确、无补零/错接/泄漏，test_api_field_ch0_shapes
    与 test_api_field_ch1_shapes、test_api_field_ch2_shapes、test_api_field_ch3_shapes 覆盖各通道全部导出字段全零/全一/逐位 walking/随机并 PASS；导出端口范围内无动态失败节点，不构成
    rtl，无失败波形可引。缺失证据：class MissReq 定义与生成端口清单，无法区分统一 MissReq 的端口裁剪、通道差异化类型还是源/生成版本不一致。下一实验：由设计 owner/上游类型 owner 提供 MissReq
    定义与生成时端口清单，逐字段比对导出端口集；确认导出字段集完整且为有意裁剪则关闭本候选，否则在生成源/父层承接核对版本不一致。
- id: S-TYPE-WIDTH
  source: MissReadyGen/DCacheWrapper.scala
  line: 937
  hypothesis: 提供片段仅引用 MissReq（:937,971,980）而未包含其定义，内部语义宽度可能宽于导出端口或存在未导出字段，本层仅证明导出位宽内的恒等透传，不能证明未导出字段/更宽语义未被裁剪。
  status: unconfirmed
  evidence: 阶段 16 复核：合法可达性：导出端口全部位可驱动观察且已由真实 DUT 比较；内部更宽语义或未导出字段在无对应端口时不可观察。现有原件：签名全量 results/20261225T112834Z-8a2d71b3 18/18
    PASS；nodeid tests/test_basic_api.py::test_api_field_ch0_shapes 对真实 DUT 通道 0 全部 19 字段施加全零/全一/逐位 walking（含 store_data[511]、amo_data/amo_cmp[127]、store_mask[63]、addr[47]、vaddr[49]
    等高位）与随机值，test_api_field_ch1_shapes、test_api_field_ch2_shapes、test_api_field_ch3_shapes 对各 12 字段同样逐位比较并 PASS，反证导出位宽内的截断/错位/零扩展，但不覆盖内部类型。缺失证据：提供
    DCacheWrapper.scala 仅引用 MissReq（:937,:971,:980）而不含 class MissReq 定义，无法核对内部语义宽度与未导出字段；设计规格 OP-CH0/OP-CH1/OP-WD 保持未证明。下一实验：由上游类型
    owner 提供 class MissReq 定义或确认导出字段集完整，逐字段核对语义宽度与导出宽度，确认后更新 OP 表并决定本层或父层承接。
- id: S-CONFIG-PORT
  source: MissReadyGen/DCacheWrapper.scala
  line: 1589
  hypothesis: 父层在 StorePrefetchL1Enabled 为真时以 missReadyGen.io.in(1 + backendParams.LduCnt + w) 绑定 STU 通道（:1589），而导出顶层固定 4
    通道；若基线配置 LduCnt=3、StaCnt>0 且启用 store prefetch，则通道索引 4 超出 4 通道导出范围，且 MissReqPortCount 应为 1+LduCnt+StaCnt（注释 :1114 口径为 main
    pipe*1+load pipe*3+store pipe*1）与导出 4 通道不一致；若该配置禁用 store prefetch（:1115 为 main pipe*1+load pipe*3=4）则导出 4 通道一致。
  status: unconfirmed
  evidence: 阶段 16 复核：合法可达性：本层导出顶层固定 4 通道，单 DUT 动态无法驱动或观察第 5 通道及父层连接；父层绑定属于导出范围外。现有原件/源码：DCacheWrapper.scala:1577 以 MissReqPortCount
    实例化 MissReadyGen，:1580-1582 绑定 MainPipe(0)+LduCnt load 通道，:1587-1589 在 StorePrefetchL1Enabled 为真时绑定 1+LduCnt+w 的 STU 通道；提供文件仍无
    MissReqPortCount、LduCnt、StaCnt、StorePrefetchL1Enabled 定义（仅 :1075,:1078,:1117,:1577 处使用）。签名全量 results/20261225T112834Z-8a2d71b3
    18/18 PASS，nodeid tests/test_basic_api.py::test_api_ready_bitmap 与 test_api_indep_distinguish 等证明导出 4 通道逐通道直通/ready/独立行为正确，但不能证明父层配置参数或通道绑定；设计规格
    MRG-CONFIG/G-CONFIG 保持 open。缺失证据：基线配置常量与父层 elaboration/通道绑定的独立来源（提供 README 仅称 DefaultConfig 与 3 条 load 流水，非 owner 确认依据）。下一实验：由设计
    owner/父层提供 MissReqPortCount、LduCnt、StaCnt、StorePrefetchL1Enabled 基线定义与通道绑定并静态核对；若基线禁用 store prefetch 且 MissReqPortCount=4，则本候选在该配置下
    ruled-out；若启用则需在父层 elaboration/集成验证中检查 1+LduCnt+w 是否越界及通道数不一致。
```

## 阶段 16 动态复核摘要

- 当前签名全量：`results/20261225T112834Z-8a2d71b3`（`full_selection=true`，seed 968268，18/18 PASS），由真实 `DUTMissReadyGen` 运行。
- 与候选直接相关的原始节点：`tests/test_basic_api.py::test_api_field_asymmetry` PASS（通道 0 独有字段与通道 1..3 `isSpecMiss` 归属、无补零/错接/泄漏）；`tests/test_basic_api.py::test_api_field_ch0_shapes` 与 `test_api_field_ch1_shapes`、`test_api_field_ch2_shapes`、`test_api_field_ch3_shapes` PASS（逐通道全部导出字段全零/全一/逐位 walking/随机，含宽字段高位）；`tests/test_basic_api.py::test_api_indep_distinguish` 与 `test_api_ready_bitmap` PASS（通道身份与 16×16 ready/valid 交叉）。
- 复核结论：上述原件已覆盖并排除导出端口范围内的字段不对称错接、补零、高位截断/错位与通道串扰；无失败节点，故三候选均不升级为 `rtl`，不引用任何波形证据。残余分别为 `class MissReq` 定义/生成端口清单缺失（S-FIELD-ASYM、S-TYPE-WIDTH）与父层基线配置常量/绑定缺失（S-CONFIG-PORT），保持 `unconfirmed`。
- 不新增定向仿真的理由：候选的可区分部分已由当前真实 DUT 的签名全量节点覆盖；其余部分在导出端口不可观察或属于父层集成，追加同范围仿真不能增加证据等级。

## 后续实验

1. 向设计负责人/上游类型 owner 取得 `class MissReq` 定义与生成时 firtool 端口清单/版本记录，逐字段比对导出端口集与内部语义宽度；据此关闭 S-FIELD-ASYM、S-TYPE-WIDTH 或转父层承接。
2. 向设计负责人/父层取得 `MissReqPortCount`、`LduCnt`、`StaCnt`、`StorePrefetchL1Enabled` 的基线定义与通道绑定，静态核对父层 elaboration 与 4/5 通道选择；若基线禁用 store prefetch 且通道数为 4，则 S-CONFIG-PORT 在该配置下可 ruled-out；若启用，则需在父层集成验证中检查通道索引越界与通道数不一致。
3. 若后续出现真实动态失败节点，再按 `guide_doc/ut_waveform.md` 为对应候选记录 `requirement`、`run`、`nodeids` 与 `waveform_evidence`；当前无失败节点，不虚构 FAIL 或波形证据。导出 4 通道动态范围以 `results/20261225T112834Z-8a2d71b3` 为准。
