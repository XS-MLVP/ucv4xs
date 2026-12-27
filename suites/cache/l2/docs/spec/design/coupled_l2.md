# coupled_l2 设计规格与验证范围

## public-9b0eeb0a5 · DefaultConfig

`CoupledL2` · [来源和运行证据](../../../manifest/coupled_l2.json)

四路 A 通道各增加一个 echo_isKeyword 输入。旧父级回放先核对原 150 个非时钟输入与来源哈希，再为四个新增端口补零。新场景独立驱动关键字位，检查提示分组、仲裁、负载和握手间隔。在采样沿对照四个子实例及上层输出，检查 miss 的一级寄存与 64 个性能信号的两级映射。翻译请求沿用受控地址历史和权限对照，实际同时竞争的可达性和各性能事件的业务定义仍待确认。

## 原工程合同与历史边界（task-000059）

旧基线的路径、端口与结论仅适用于记录版本。当前行为及变化以上文为准。

## DUT、参数与版本

- DUT 键：`coupled_l2`；RTL 顶层：`CoupledL2`，定义于 `inputs/rtl/CoupledL2.sv:46`。
- 基线：香山公开主线 `public-9b0eeb0a5`，commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，配置 `DefaultConfig`，见 `baseline.json`。
- 生成器：CIRCT `firtool-1.162.0-param`，见 `inputs/rtl/CoupledL2.sv:1` 及各生成 RTL 头。
- 输入规模：`inputs/rtl/` 下 241 个 `.sv` 文件，`COVERAGE-POLICY.json` 记录 176,532 个 RTL 物理行；逐文件 SHA-256 与路径清单位于 `ut_project/results/input_inventory.json`。
- 模块级 Verilog 参数：无；`CoupledL2` 端口声明从 `inputs/rtl/CoupledL2.sv:46` 开始，配置已在生成 RTL 中展开为常量。
- 顶层结构事实：4 个 L2 slice 实例 `slices_0..3`（`inputs/rtl/CoupledL2.sv:3025`、`3495`、`3965`、`4435`），各对应一个 L1 侧 `auto_in_N` 端口。
- L1 端口：`auto_in_0..3` 包含 A/B/C/D/E 通道；地址 48 位、数据 256 位、source/sink 8 位，A 通道另含 `user_reqSource[4:0]`、`user_alias[1:0]`、`user_vaddr[43:0]`、`user_needHint`、`corrupt`。
- MMIO 端口：`auto_mmioBridge_mmio_in_*` 包含 A/D 通道，地址 48 位、数据 64 位、source 5 位、mask 8 位、sink 1 位。
- CHI 端口：`io_lcreditCHI_*` 包含 TX req/rsp/dat 与 RX rsp/dat/snp；TX flit 位宽分别为 162/73/422 位，RX rsp/dat/snp 分别为 73/422/115 位，并带链路激活、sysco、flitv/flitpend/lcrdv 与 `io_nodeID[10:0]`。
- 预取与提示端口：`auto_pf_recv_in_*`、`auto_l3_pf_recv_in_*`、`io_pfCtrlFromCore_*`、`io_l2_fdbk_pf_ctrl_*Degree`、`io_l2_hint_0/1_*`。
- TLB 端口：`io_l2_tlb_req_*`，请求虚拟地址 50 位，响应物理地址 48 位并带 `pbmt`、`miss`、异常与 PMP/MMIO 属性。
- 状态端口：`io_l2Miss`、`io_error_valid/address[45:0]` 及已实例化的 `io_perf_1..68_value[5:0]`；全局编号 3、20、37、54 未导出。
- 时钟与复位：功能时钟为 `clock`；`reset` 为异步高有效。`CoupledL2.sv:2276-2288` 的顶层复位块仅显式复位 `grantCnt` 与两个 Hint ready 寄存器；`Slice.sv:2146-2155` 的 slice 顶层块仅显式复位 `mainPipe_io_releaseBufResp_s3_valid_REG` 与 `io_error_valid_REG`。全 DUT 并非无复位：多个子模块也含异步复位块（例如 `LinkMonitor.sv:226-259`、`Decoupled2LCredit.sv:97-112`、`LCredit2Decoupled.sv:81-100`、`Prefetcher.sv:547-559`），但各模块并非所有寄存器都被复位，且顶层 `always @(posedge clock)` 中的性能与 `io_l2Miss` 寄存器没有异步复位。因此不能由端口初值或顶层复位块推断完整内部状态。
- 构建与运行登记：`ucagent-ut.yaml` 登记 `source_file: inputs/rtl/CoupledL2.sv`、240 个附加 `filelist` 文件、`top: CoupledL2`、`jobs: 2`、`timing: false`、`build_timeout: 14400`、`rtl_defines: []`、`include_dirs: []`、`ut_run_seed: 1`、`ut_workers: 1`、`ut_timeout: 1800`、`ut_line_coverage: true`。

### 顶层端口、方向与位宽核对

以下端口清单以 `inputs/rtl/CoupledL2.sv:46-372` 为准，方向均从 CoupledL2 顶层视角描述；位宽写成生成 RTL 的声明宽度。`auto_in_0..3` 四组端口形状相同，分别连接 `slices_0..3`。

| 接口组 | 方向与位宽（RTL 事实） | 有效采样或握手 | 上下游责任 |
|---|---|---|---|
| 功能时序 | `clock` 输入；`reset` 输入，异步高有效 | 时序逻辑在 `posedge clock` 采样；显式复位寄存器在 `posedge reset` 清零 | 上层提供功能时钟与复位；`io_dft_ram_aux_clk` 是独立 DFT 输入，不作为普通功能时钟 |
| L1 A（每端口） | 输出 `a_ready`；输入 `a_valid`、`opcode[3:0]`、`param[2:0]`、`size[2:0]`、`source[7:0]`、`address[47:0]`、`user_reqSource[4:0]`、`user_alias[1:0]`、`user_vaddr[43:0]`、`user_needHint`、`echo_isKeyword`、`corrupt` | `a_valid && a_ready` 的上升沿接受；非 ready 时上游保持规则待独立合同确认 | L1 提供合法请求；CoupledL2 进入对应 slice |
| L1 B（每端口） | 输入 `b_ready`；输出 `b_valid`、`opcode[2:0]`、`param[1:0]`、`address[47:0]`、`data[255:0]` | `b_valid && b_ready` 的上升沿交付 | CoupledL2 产生探测或授权；L1 消费 |
| L1 C（每端口） | 输出 `c_ready`；输入 `c_valid`、`opcode[2:0]`、`param[2:0]`、`size[2:0]`、`source[7:0]`、`address[47:0]`、`data[255:0]`、`corrupt` | `c_valid && c_ready` 的上升沿接受 | L1 返回一致性数据或确认；CoupledL2 消费 |
| L1 D（每端口） | 输入 `d_ready`；输出 `d_valid`、`opcode[3:0]`、`param[1:0]`、`source[7:0]`、`sink[7:0]`、`denied`、`echo_isKeyword`、`data[255:0]`、`corrupt` | 只有顶层 `d_valid && d_ready` 的上升沿才算有效交付；顶层 `d_valid` 还受内部门控，见 `OP-DVALID` | CoupledL2 产生响应；L1 消费并可背压 |
| L1 E（每端口） | 输入 `e_valid`、`sink[7:0]`；没有 `e_ready` | `e_valid=1` 的拍由 DUT 采样；E 的确认、取消和是否要求保持的规则待独立合同确认 | L1 提供最终一致性确认；CoupledL2 消费 |
| MMIO A/D | A：输出 `a_ready`，输入 `a_valid`、`opcode[3:0]`、`param[2:0]`、`size[1:0]`、`source[4:0]`、`address[47:0]`、`user_memBackType_MM`、`user_memPageType_NC`、`mask[7:0]`、`data[63:0]`、`corrupt`；D：输入 `d_ready`，输出 `d_valid`、`opcode[3:0]`、`param[1:0]`、`size[1:0]`、`source[4:0]`、`sink`、`denied`、`data[63:0]`、`corrupt` | A、D 均为 `valid && ready` 上升沿 | 核侧提供 MMIO/非缓存请求并消费 D；MMIOBridge 与 CHI 对端承接转换和响应 |
| 预取接收 | 输入 `auto_pf_recv_in_addr[63:0]`、`pf_source[4:0]`、`addr_valid`；输入 `auto_l3_pf_recv_in_addr[63:0]`、`addr_valid`、`pf_en` | `addr_valid=1` 的拍采样；顶层没有接收 ready 输出，是否可重复、背压和接受语义为 `open` | 上游/核侧提供预取提示；Prefetcher 消费 |
| 预取控制与反馈 | 输入 `l2_pf_master_en`、`pf_recv_en`、`pbop_en`、`vbop_en`、`cdp_en`、`pf_delay_latency[9:0]`；输出 `streamDegree[1:0]`、`strideDegree[1:0]`、`bertiDegree[1:0]`、`smsDegree[1:0]` | 电平控制，无握手；输出反馈无 ready | 核侧配置；Prefetcher 产生反馈；配置生效拍与 degree 语义 `open` |
| L1 Hint | 输出 `io_l2_hint_0/1_valid`、`bits_sourceId[7:0]`、`bits_isKeyword` | 无 L1 ready；`valid` 受内部 `out_ready_REG` 门控，至多形成单拍 fire | D-cache 路径产生；L1 消费，消费合同 `open` |
| TLB 请求/响应 | 输出 `req_valid`、`req_bits_vaddr[49:0]`、`req_bits_isPrefetch`；输入 `resp_valid`、`paddr_0[47:0]`、`pbmt[1:0]`、`miss`、`excp_0_gpf_ld`、`excp_0_pf_ld`、`excp_0_af_ld`、`pmp_resp_ld`、`pmp_resp_mmio` | 请求和响应均只有 `valid`，顶层没有 ready，也没有显式事务号；配对与在途数量待确认 | Prefetcher/请求路径发起；TLB/MMU 提供翻译与属性 |
| 状态与性能 | 输出 `io_l2Miss`、`io_error_valid`、`io_error_address[45:0]`、已实例化的 `io_perf_*_value[5:0]`；全局 perf 编号 3、20、37、54 没有端口 | 输出有效拍或逐拍值采样，无握手 | CoupledL2 聚合；软件/上层解释错误与性能事件 |
| CHI 链路 | 输出 `txsactive`、`syscoreq`、`tx_linkactivereq`、`tx_{req,rsp,dat}_flitpend/flitv/flit`（flit 分别 162/73/422 位）；输入 `rxsactive`、`syscoack`、`tx_linkactiveack`、`tx_{req,rsp,dat}_lcrdv`；输入 `rx_linkactivereq`、`rx_{rsp,dat,snp}_flitpend/flitv/flit`（73/422/115 位）；输出 `rx_linkactiveack`、`rx_{rsp,dat,snp}_lcrdv`；输入 `io_nodeID[10:0]` | 没有顶层通用 ready；按 linkactive/sysco、`flitv`、`flitpend`、`lcrdv` 与 CHI 协议拍级关系采样，具体合同 `open` | CoupledL2 LinkMonitor 与 CHI 对端交互；对端负责响应、信用和网络延迟 |
| DFT | 输入 `io_dft_ram_hold`、`ram_bypass`、`bp_clken`、`aux_clk`、`aux_ckbp`、`mcp_hold`、`io_dft_cgen` | 测试设施输入，无普通功能握手 | 实现/生产测试流程承接，不纳入普通功能正确性目标 |

## 输入盘点、依据状态与历史快照

- `UTProject(action="inspect")` 返回 `document_mode: "derive"`、`documents: {}`。任务启动时没有提供独立的 CoupledL2 微架构、接口或协议规格。
- `ut_project/results/input_inventory.json` 已由受管盘点生成；其 DUT 映射为 `dut: coupled_l2`、`testbench: coupled_l2`、`environment: env/__init__.py`、`tests: ["tests"]`、`design_spec: docs/spec/design/coupled_l2.md`、`verification_spec: docs/spec/verification/coupled_l2.md`。本阶段保留该文件，不覆盖工具生成的盘点原件。
- `baseline.json` 和 `COVERAGE-POLICY.json` 是任务版本与覆盖门禁输入，不是独立的功能正确性 oracle。`inputs/rtl/` 只能用于反查端口、状态与候选行为，不能把 RTL 自身当作独立 expected。
- 因而本阶段所有行为要求均为 `inferred` 或 `open`，没有可标记为 `confirmed` 的独立设计合同。升级为 `confirmed` 必须由用户提供启动时纳入、内容未变化的本地独立资料，并重新执行 `UTProject(action="inspect")`。
- `previous_project/` 是只读历史资产快照，`baseline.json` 标明 `prior_verdict: NO_DELIVERY`、`prior_scope: asset snapshot only`。历史规格、模型、用例和覆盖定义可用于复用思路，但不得沿用旧运行收据或旧原生包判定本基线通过。

### 相对历史快照已核实的当前差异

| 项目 | 历史快照线索 | 当前基线事实 | 影响 |
|---|---|---|---|
| 源码基线 | `previous_project` 规格记载旧 commit 与旧配置 | 当前为 `public-9b0eeb0a5`、commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`、`DefaultConfig` | 所有节点对应、测试预期和覆盖映射须按当前 RTL 重新核实 |
| RTL 规模 | 历史规格记载 197,703 物理行 | 当前 `COVERAGE-POLICY.json` 为 241 文件、176,532 行 | 旧覆盖分母与百分比不可复用 |
| 生成器 | 历史规格记载 `firtool-1.149.0` | 当前为 `firtool-1.162.0-param` | 行号、内部命名和生成结构不可直接沿用 |
| Hint 仲裁 | 历史规格记载固定低编号优先 | 当前 `CoupledL2.sv:5774`、`5804` 实例化 `RRArbiter4_L2ToL1HintInsideL2`；该模块在 `RRArbiter4_L2ToL1HintInsideL2.sv:96-119` 维护 `lastGrant` 并按掩码轮转 | 必须按轮询模型检查竞争、连续争用、载荷与恢复，不能沿用固定优先级预期 |
| Hint 输出门控 | 历史规格同样记录脉冲门控 | 当前 `hintFire_0/1` 在 `CoupledL2.sv:2096-2101` 受 `~out_ready_REG`、`isDcache` 与 `hasData` 门控；`out_ready_REG` 在 `2276-2287` 更新 | 连续两拍不重复触发，仍需独立 L1 hint 合同确认消费规则 |
| 构建预算 | 历史规格记载 10,800 秒 | 当前登记 `build_timeout: 14400` | 构建预算按当前配置执行，仍不得绕过 `BuildToffeeDUT` |

## 责任边界

| 行为域 | 本层 CoupledL2 责任 | 上层或外部环境承接 | 状态 |
|---|---|---|---|
| L1 请求与一致性 | 接收 `auto_in_0..3` 的 A/B/C/D/E 通道事务，完成命中/缺失、目录与数据更新、D 响应、B/C/E 一致性与身份回显 | L1/核侧产生合法请求与 C/E 响应；独立 TileLink 编码、保持规则和排序合同 | inferred |
| 缓存存储与替换 | 4 个 slice 的目录 tag/set/way/meta、数据阵列、替换/驱逐、refill/写回/release | 地址交织与外部一致性状态合同 | inferred；内部状态不可直接观察 |
| 缺失与流水线 | MSHR 跟踪、合并、重放、请求流水和有限窗口完成 | CHI 对端响应与信用；超时上界需独立合同 | inferred |
| CHI 链路 | 链路初始化、TX 仲裁与编码、RX 解包与路由、信用握手 | 对端 CHI 协议行为、信用初值/发放与网络延迟 | inferred；信用语义 open |
| MMIO | 接受 MMIO/非缓存 A 请求，转换到 CHI，并将响应返回 D 通道 | 外设行为、地址映射、权限与 denied/corrupt 语义 | inferred |
| 预取 | 接收训练/外部预取输入，产生预取请求、hint、配置反馈 | 预取策略是否作为功能承诺及配置寄存器语义 | inferred；策略与配置 open |
| TLB | 发出翻译请求，消费物理地址、异常、PMP/MMIO 与 `pbmt` 属性 | TLB/MMU 翻译正确性、请求配对与异常优先级 | open |
| 状态上报 | 聚合缺失、错误、性能事件到顶层端口 | 软件/上层事件定义与错误处理 | inferred；性能事件定义待确认 |
| 复位 | 显式异步复位寄存器进入确定初态，释放后恢复可运行 | 在途取消、对端协同、复位期间输入约束 | open |
| DFT/MBIST/时钟门控 | 物理测试与实现设施，不作为普通功能正确性目标 | 生产测试向量与实现流程 | 范围外；不得据此扩大功能通过声明 |

## 观察点精度与未证明义务

| ID | 观察项 | 当前可观察事实 | 精度限制或未证明义务 | 关闭条件 |
|---|---|---|---|---|
| OP-DVALID | L1 D 顶层有效门控 | `auto_in_N_d_valid` 不是 slice `io_in_d_valid` 的裸连线；`CoupledL2.sv:1550-1611` 由 `sliceCanFire`、`allCanFire`、`releaseSourceD` 组合门控，随后在 `5932-5943` 与对应 slice 输出相与。这些状态又由 `hintFire`、`io_chosen` 和流水寄存器驱动（`2088-2140`） | `d_valid=0` 可能是门控压低，不能单独判作响应丢失；D 只在顶层 `d_valid && d_ready` 的上升沿构成交付 | 独立 TileLink 响应仲裁/门控合同；片内 slice 到端口的时序解释 |
| OP-SLICE-ADDR | slice 路由地址位 | L1 B 与 `io_error_address` 在 bits[7:6] 插入 slice 号（`CoupledL2.sv:5745-5773`、`5932-5943`）；RX snoop 用 `addr[4:3]` 选 slice（`1612-1615`、`5589-5593`）；RX rsp/dat 用 `txnID[10:9]` 选 slice（`1947-1959`） | 三处位域是否属于同一独立地址/路由合同尚未确认；不能从端口形状自行统一编码 | 独立 TileLink/CHI 地址、slice 交织与路由合同 |
| OP-TXNID | CHI txnID 编解码 | TX `LinkMonitor` 输入处按 `txreq_arb` 选择重拼 txnID：MMIO（chosen=4）置 bit11=1，slice（chosen=0..3）令 bits[10:9]=chosen 且 bit8=0，stash（chosen=5）透传 prefetcher 的 txnID（`CoupledL2.sv:5479-5487`、`5042-5055`）；RX 用 bit11 与 bit8 区分 MMIO/stash，再用 bits[10:9] 路由 slice（`1616-1620`、`1947-1959`） | 位域编码和保留值待 CHI 合同确认；只看顶层 flit 不能证明内部配对无错 | CHI 协议与 txnID 路由合同；请求/响应身份配对场景 |
| OP-SOURCE | 请求身份与回显 | L1 A `source[7:0]` 与 MMIO A `source[4:0]` 从顶层输入进入；D 端口分别导出 8/5 位 source。CHI TX `srcID[10:0]` 直接取 `io_nodeID`（`LinkMonitor.sv:309-376`） | source/sink 的合法范围、跨 slice 唯一性和回显规则未独立确认；CHI `srcID` 与 L1 source 不是同一宽度 | L1/MMIO 身份合同与 CHI 节点身份合同 |
| OP-CHI-FLIT | CHI 信用与 flit 时序 | TX 方向 `Decoupled2LCredit` 的 `lcreditPool[3:0]` 复位为 0，`flitv` 消耗信用，`io_out_lcrdv` 归还信用，`flitpend` 复位 0 后首个非复位拍置 1 并保持（`Decoupled2LCredit.sv:89-112`）；RX 方向 `LCredit2Decoupled` 的 `lcreditPool[2:0]` 复位为 4、`lcreditInflight[2:0]` 复位为 0（`LCredit2Decoupled.sv:75-100`）；顶层 flit 由 `LinkMonitor` 连接（`CoupledL2.sv:5609-5642`） | `flitpend` 不是进度或完成指示；信用初值、发放/消费、链路激活和溢出/下溢语义待 CHI 合同确认 | CHI 协议合同；逐拍信用与链路模型 |
| OP-HINT | Hint 字段裁剪与门控 | slice 内部 hint 有 `sourceId`、`isKeyword`、`hasData`、`isDcache`；顶层只导出 `valid`、`sourceId[7:0]`、`isKeyword`。`hintFire_0/1` 受 `~out_ready_REG`、`isDcache`、`hasData` 与仲裁器输出门控（`CoupledL2.sv:2088-2101`、`2276-2288`、`5944-5945`） | 无 L1 ready；`hasData`/`isDcache` 被裁剪后，消费者是否需要这些位以及 `valid` 的消费规则未确认 | L1 hint 合同；字段语义与消费时序确认 |
| OP-HINT-PRIO | Hint 轮询仲裁 | `l1HintArbs_0` 仅启用 slice 0/2，`l1HintArbs_1` 仅启用 slice 1/3（`CoupledL2.sv:5774-5833`）。`RRArbiter4_L2ToL1HintInsideL2` 的 `lastGrant` 复位 0，并在 `io_out_ready && io_out_valid_0` 时更新（`RRArbiter4_L2ToL1HintInsideL2.sv:96-119`）；顶层把 `io_out_ready` 接为 `~out_ready_REG`（`CoupledL2.sv:5797`、`5827`） | 当前 RTL 可推断为轮询：持续双源争用时组 0 从 slice2 开始、组 1 从 slice1 开始交替；连续 fire 至少隔一拍。该顺序不是独立合同，不能按历史固定优先级模型判定 | L1 hint 仲裁与消费合同；竞争、连续争用和恢复场景 |
| OP-TLB | TLB 请求/响应接口 | 顶层只有 `req_valid` 与 `req_bits_vaddr[49:0]`/`isPrefetch` 输出、`resp_valid` 与 48 位物理地址/属性输入（`CoupledL2.sv:253-264`、`2763-2774`）；无 `req_ready`、`resp_ready` 或显式事务号 | 请求/响应配对、在途数量、异常优先级、`pbmt`/PMP 到 D/错误/MMIO 的映射均未确认 | TLB/MMU 接口与属性映射合同 |
| OP-PFRCV-EN | 预取接收使能、无 ready 与地址映射 | `Prefetcher.sv:503-558` 的 `pfRcv_en_REG`/`pfRcv_en` 复位为 1，随后由 `l2_pf_master_en & l2_pf_recv_en` 延迟传播；`PrefetchReceiver.sv:13-16` 以 `io_enable & addr_valid` 产生内部请求，并把 `addr[47:16]` 映射为 tag、`addr[15:6]` 映射为 set、透传 `pfSource`；L3 输入接 `StashPrefetcher`（`Prefetcher.sv:642-669`） | 顶层没有接收 ready；重复输入、背压、`pf_en` 和复位初值语义待合同确认；内部预取请求不可直接观察 | 预取接收接口合同；外部输入与后续 CHI/hint/degree 后果核对 |
| OP-STATUS-PERF | 状态与性能端口映射 | `io_l2Miss` 为四个 slice `io_l2Miss` 的顶层寄存 OR（`CoupledL2.sv:2272-2274`、`5946`）；`io_error_valid` 为错误仲裁 `io_out_valid & io_out_bits_valid`（`5745-5772`、`5947`）；slice 顶层对错误 valid/address 各寄存一级（`Slice.sv:2146-2158`），对 perf 各寄存两级（`2159-2191`），顶层再对 perf 加两级（`CoupledL2.sv:2144-2274`、`5948-6011`） | 性能事件定义、计数窗口、回绕/饱和与 perf 2 的缺失语义未确认；错误来源、多错优先级与地址位域仍待合同确认；3/20/37/54 无端口，不能观察 | 性能事件合同与错误报告合同；顶层映射/延迟已按 RTL 记录 |
| OP-RESET | 复位范围和初态 | 顶层异步复位块只复位 `grantCnt` 与两个 Hint ready 寄存器（`CoupledL2.sv:2276-2288`）；slice 顶层块只复位 `mainPipe_io_releaseBufResp_s3_valid_REG` 与 `io_error_valid_REG`（`Slice.sv:2146-2155`）；子模块另有异步复位，如 `LinkMonitor.sv:226-259`、`Decoupled2LCredit.sv:97-112`、`LCredit2Decoupled.sv:81-100`、`Prefetcher.sv:547-559` | 不能把顶层复位块当作全 DUT 复位范围，也不能断言所有内部状态清零；顶层 perf、`io_l2Miss` 等 `always @(posedge clock)` 寄存器没有异步复位 | 复位合同；逐模块复位清单、在途取消、对端协同和释放后首个请求 |
| OP-DIR-META | 目录、replacer、MSHR 与 CMO 内部状态 | 只能从后续 D/B/C 响应、CHI snoop/写回/请求、hint 与数据完整性间接观察；顶层无内部 meta/way/CMO/MSHR 端口 | 目录状态机、CMO all/way、嵌套 snoop、替换策略、合并/重放和 retry 的内部转移不能由顶层直接证明；RTL 现状不是独立 oracle | 独立微架构/一致性合同；必要时增加合法观察点，不改 RTL |
| OP-PF-TRAIN | 预取训练与策略内部路径 | 顶层只能观察后续 CHI 请求、hint、degree 和需求数据完整性 | 训练事件、各策略状态机、stash 内部队列与算法正确性不可由 DUT 自身证明；预取命中率不作为功能承诺 | 预取接口/策略合同；使能/禁用对照与可观察后果 |

### 本阶段双向核对结论

- 从端口与实例层次反查：顶层为 4 个同形 L1 端口及对应 `slices_0..3`，另有 MMIO、预取、TLB、CHI、状态/性能与 DFT；功能时钟只有 `clock`，`io_dft_ram_aux_clk` 单列为 DFT 输入。A/B/C/D 和 MMIO A/D 有 ready，E、Hint、TLB、预取接收、状态/性能与 CHI 顶层没有通用 ready。
- 从行为与上下游责任反查：L1 请求/响应、CMO/一致性、目录/数据/替换、MSHR/retry、CHI 链路/stash/信用、MMIO、预取、TLB、状态与复位均归入 10 个行为族；CHI 对端、TLB/MMU、L1 消费规则和生产测试流程分别承接外部责任，未把端口压力或 DUT 内部状态当作正确性 oracle。
- 已按当前 RTL 补强：D 顶层门控、slice/txnID 路由位、CHI txnID 重拼与信用初值、Hint 轮询初值和连续 fire 间隔、E/TLB/预取接收无 ready、预取地址映射、perf 四级寄存器路径、错误 valid 门控以及逐模块复位差异。
- 仍未关闭：启动时没有独立规格或协议合同，因此全部 FG/FC/CK 保持 `inferred` 或 `open`；CMO/嵌套 snoop、CHI 信用/retry、TLB 配对与属性、Hint 消费和完整复位范围都保留 `next_action`，不构成硬件通过结论。

## 主要风险

1. **独立依据缺失**：没有启动时提供的规格或协议文档，所有 expected 只能保持 `inferred/open`，不能形成完整的独立正确性证明。
2. **新基线未复验**：历史快照明确为 `NO_DELIVERY`，且当前 commit、生成器和 Hint 仲裁行为已变化；旧节点和旧覆盖不能直接沿用。
3. **规模与并发复杂度**：4 个 slice、MSHR、预取器、MMIO、TLB、CHI 与多级仲裁并存；同拍竞争、背压、乱序响应和取消副作用容易产生假完成或次生清理掩盖。
4. **合法激励域未确认**：TileLink/CHI opcode、param、size、地址对齐、source/sink、信用、TLB 属性与预取配置均缺少独立合法域合同。
5. **观察盲区**：目录 meta、replacer、MSHR、信用计数器与预取训练状态不可直接观察；必须区分“本层不负责”和“当前未证明”。
6. **复位与初始化边界**：顶层和多个子模块只有部分寄存器带异步复位，不能以顶层输出为 0 推断内部状态已复位，也不能在合同缺失时宣称在途取消正确。
7. **覆盖门禁误读**：branch/toggle 的阈值 0 只表示保留采集和报告，不表示可删除覆盖点；功能覆盖默认目标仍为 100%，原始行覆盖率以未排除 hit/found 计算。

## 覆盖目标与功能目标

- 原生覆盖比例以当前完整运行、未排除任何点的原始 `hit/found` 判定；行覆盖率最低 60%，恰好 60% 达标。
- branch 与 toggle 必须继续采集、报告和逐项审查，但本任务不设置比例硬门槛；配置中的 0 不得被解释为允许删除分箱或把必验项降为可选。
- 功能覆盖遵循 `toffee-default-goals`：除验证合同另有明确依据并经用户确认外，每个正权重 cover group、cover point 与 cross 的目标均为 100%。
- 必验场景、行为矩阵、缺口复核与逐项残余审查保持原要求；禁止删除 bin、降低 goal、缩小交叉、扩大豁免或以 DUT 自证。
- 达到行覆盖率 60% 后，只为尚未完成的必验义务和证据要求补验，不因提高百分比额外重跑。

## 采样与完成口径

- 除特殊说明外，均在 `posedge clock` 采样；DFT `io_dft_ram_aux_clk` 不参与普通功能场景。复位断言与释放拍必须记录。存在 ready 的 L1/MMIO 通道仅在 `valid && ready` 时记为接受或交付，`valid && !ready` 期间检查稳定性。
- E、Hint、TLB、预取接收、状态/性能和 CHI 顶层接口没有通用 ready，不得虚构握手；按各自 `valid`、`flitv`、`lcrdv` 或链路 req/ack 规则采样，具体接受条件保持 `open`。
- L1 D 响应在 `auto_in_N_d_valid && auto_in_N_d_ready` 握手沿比较，并记录顶层 `d_valid` 门控；CHI TX 在对应 `flitv=1` 拍采样；CHI RX 需核对信用与接受条件；Hint 在 `io_l2_hint_0/1_valid=1` 拍采样。
- 每个被接受或触发的事务必须在场景显式配置的有限观察窗口 `T_max` 内结清；当前没有已确认的协议超时上界，超时保留 FAIL/INCOMPLETE，不得以未观察到错误放行。
- 禁止副作用包括重复响应、丢失响应、身份错配、背压期间 payload 变化、未请求的 hint/error/CHI 流量，以及复位后旧事务残留。
- 任何 RTL 推导的 expected 都必须在验证规格中标注独立 oracle 来源；没有独立依据时只能保留 `inferred/open` 或 `uncertain`，不能标为 PASS。

## 退出与残余约定

### 工作流报告交付

- 工作流完成并可纳入本批交付的条件：所有授权阶段 Check 通过；最新原始完整运行未排除行覆盖率至少 60%；branch/toggle 已采集并报告；功能覆盖、必验场景和逐项缺口审查未被删除或放宽。
- 必须保留真实 `FAIL`、`ERROR`、`XFAIL`、`XPASS`、`SKIP`、`UNCERTAIN`、`INCOMPLETE` 与 `OPEN`；真实设计失败不得被清理错误、旧回执或退出码 0 掩盖。
- 报告交付不等于硬件通过：若仍存在未确认规格、未执行必验场景、未关闭缺口或真实失败，交付结论必须保持相应未通过状态并说明影响与下一动作。

### 硬件通过

- 全部 active 场景在真实原生 DUT、登记构建与登记种子上完成独立比较；无未解释 FAIL/ERROR/UNCERTAIN；所有必验行为具有独立 oracle。
- 功能覆盖每个正权重 group/point/cross 达到合同目标；所有必验 gap 已关闭或有独立依据；branch/toggle 虽无比例门槛，但缺口仍须分类和审查。
- 所有 `open` 要求获得独立确认资料，所有 `inferred` 项明确适用域；真实缺陷修复或取得用户明确处置。未满足时不得宣称硬件通过。

### 初始残余与关闭条件

| 残余 | 类别 | 影响 | 承接与下一动作 | 是否阻塞硬件通过 |
|---|---|---|---|---|
| 无启动时独立规格 | 缺要求/依据 | 无法建立 `confirmed` expected | 用户提供本地微架构/接口/协议合同并重启盘点 | 是 |
| 在途复位取消语义未定 | 缺要求 | 不能判定复位后旧响应是否允许 | 接口负责人确认生效沿、取消与对端收敛规则 | 是 |
| CHI 信用与 txnID 语义未定 | 缺要求 | 无法独立判定信用边界和路由 | 提供 CHI 协议版本、信用初值、路由编码 | 是 |
| TLB 请求配对与属性映射未定 | 缺要求 | 无法验证并发和异常优先级 | 提供 TLB/MMU 接口合同 | 是 |
| L1 hint 消费合同与字段语义未定 | 缺要求/观察 | 只能核对当前轮询与脉冲行为，不能证明消费正确 | 提供 L1 hint 合同并补轮询场景 | 是 |
| 目录/replacer/MSHR 内部状态不可见 | 缺观察 | 只能通过协议后果间接判断 | 独立微架构合同；评估合法观察路径 | 是 |
| perf 事件定义未确认 | 缺要求 | 只能检查寄存关系与不变量 | 提供性能事件表与计数窗口 | 是 |
| DFT/MBIST 未纳入功能目标 | 范围外 | 不证明功能，也不作为失败 | 由实现/生产测试流程承接 | 否，需在报告声明 |

## 结构化设计合同

以下 FG/FC/CK ID 沿用历史快照的稳定命名，便于后续复用节点；所有行为内容已按当前 RTL 重新核对，特别是 Hint 仲裁改为轮询语义。任何条目的 `basis` 都不是独立确认。

```yaml
kind: design
dut: coupled_l2
behavior_groups:
  - id: FG-L1-A-REQ
    behavior: 4 个 L1 端口各自经 valid/ready 握手接受 A 通道请求并进入对应 slice
    source: inputs/rtl/CoupledL2.sv
    responsibility: 本层 4 个 slice 的 A 通道接收；L1 请求合法性、排序与重试策略由上层承接
    requirements: [FC-L1-A-ACCEPT]
  - id: FG-L1-RESP
    behavior: L1 读/写响应、B/C/E 一致性通道、CMO clean-down 与背压下的身份保持
    source: inputs/rtl/CoupledL2.sv
    responsibility: 本层 slice 的响应与一致性通道；L1 对 B/C 握手与 E valid-only 的配合由上游承接，CMO opcode 与嵌套 snoop 语义待合同确认
    requirements: [FC-L1-READ-HIT, FC-L1-WRITE, FC-L1-B-C-E, FC-L1-ORDER-BACKPRESSURE]
  - id: FG-CACHE-STORE
    behavior: 4 个 slice 的目录查找与更新、数据阵列读写、CMO 与替换驱逐
    source: inputs/rtl/Directory.sv
    responsibility: 本层目录与数据阵列；地址交织、CMO 范围与外部一致性状态由上层或内存侧承接
    requirements: [FC-DIR-LOOKUP, FC-DIR-META-UPDATE, FC-DATA-ARRAY, FC-REPLACE]
  - id: FG-MISS-PIPE
    behavior: 缺失请求在 MSHR 中跟踪、合并、重放和 retry，并在有限观察窗口内完成
    source: inputs/rtl/Slice.sv
    responsibility: 本层 MSHR 与请求流水；CHI 对端响应、retry 许可与信用由对端承接
    requirements: [FC-MISS-TRACK, FC-PIPE-COMPLETION]
  - id: FG-CHI-LINK
    behavior: CHI 链路初始化、TX 仲裁编码、RX 解包路由、信用管理及 prefetch stash 往返
    source: inputs/rtl/CoupledL2.sv
    responsibility: 本层 LinkMonitor 与仲裁器；对端 CHI 行为、信用和网络延迟由对端承接
    requirements: [FC-CHI-LINK-INIT, FC-CHI-TX-ARB, FC-CHI-RX-ROUTE, FC-CHI-CREDIT]
  - id: FG-MMIO
    behavior: MMIO 桥接受 A 请求、转换为 CHI 请求并返回 D 响应
    source: inputs/rtl/CoupledL2.sv
    responsibility: 本层 MMIOBridge；外设、地址映射与权限策略由上层承接
    requirements: [FC-MMIO-REQ, FC-MMIO-RESP]
  - id: FG-PREFETCH
    behavior: 预取训练、请求、L1 hint、配置反馈、外部预取接收与 CHI stash
    source: inputs/rtl/CoupledL2.sv
    responsibility: 本层 Prefetcher 的可观察行为；预取算法命中率不作为功能承诺
    requirements: [FC-PF-TRAIN, FC-PF-REQ, FC-PF-HINT, FC-PF-CTRL, FC-PF-RECV]
  - id: FG-TLB
    behavior: TLB 翻译请求、响应以及异常/PMP/MMIO 属性使用
    source: inputs/rtl/CoupledL2.sv
    responsibility: 本层请求发起与属性消费；TLB/MMU 翻译正确性和页表/PMP 配置由上层承接
    requirements: [FC-TLB-REQ, FC-TLB-ATTR]
  - id: FG-STATUS
    behavior: 错误、缺失与性能状态的上报和聚合
    source: inputs/rtl/CoupledL2.sv
    responsibility: 本层状态端口；软件或上层对错误和性能事件的解释由上层承接
    requirements: [FC-STATUS-ERROR, FC-STATUS-MISS, FC-STATUS-PERF]
  - id: FG-RESET
    behavior: 功能时钟上升沿与异步高有效复位的状态初态和在途边界
    source: inputs/rtl/CoupledL2.sv
    responsibility: 本层复位响应；在途取消语义和对端复位协同待外部合同确认
    requirements: [FC-RESET-STATE, FC-RESET-INFLIGHT]
requirements:
  - id: FC-L1-A-ACCEPT
    statement: 每个 L1 端口在 a_valid 与 a_ready 同时为高的上升沿接受一个 A 通道请求，并将字段送入对应 slice，source 身份不得静默丢失
    precondition: 复位已释放；L1 在 a_valid=1 时提供合法请求，并在 valid 且非 ready 期间保持字段稳定
    observation: auto_in_N_a_ready 与后续 D/B/C/E 响应中的 source、sink、地址和数据
    timing: 在 clock 上升沿握手；a_ready 可由背压延迟
    source: inputs/rtl/CoupledL2.sv
    basis: inferred
    next_action: 取得 TileLink 接口合同以确认合法 opcode、param、size、对齐和保持规则
  - id: FC-L1-READ-HIT
    statement: 读类 A 请求命中缓存行时，在 D 通道按事务 size 与 beat 粒度返回与命中行一致的数据和响应字段
    precondition: 目标行命中、目录状态允许返回数据，且 L1 在 D 通道消费响应
    observation: 顶层 auto_in_N_d_valid/d_ready 握手拍上的 opcode/param/source/sink/denied/echo_isKeyword/data[255:0]/corrupt 及 beat 顺序；d_valid 先受顶层门控
    timing: 响应延迟由流水线决定；d_ready 可反压；顶层 D 数据宽度为 256 位，64 字节行是否需要两拍及 beat 编号规则待独立确认
    source: inputs/rtl/CoupledL2.sv
    basis: inferred
    next_action: 独立确认 TileLink D 通道编码、size/beat 映射、命中数据比较域与顶层 d_valid 门控
  - id: FC-L1-WRITE
    statement: 写类 A 请求按合法 size/掩码更新目标缓存数据或目录状态，并在 D 通道完成响应；需要写回时产生对应 CHI 写回
    precondition: 合法写请求且目录状态允许写，地址、size、掩码和字节使能映射已确认
    observation: 后续读回数据、D 响应以及 CHI TX req/dat 写回 flit 的地址、数据和字节使能
    timing: 写完成后按流水线返回；写后读须看到更新值，部分写不得破坏无关字节
    source: inputs/rtl/Slice.sv
    basis: inferred
    next_action: 确认写事务 opcode、param、大小、掩码、端序、写回顺序与 D 响应语义
  - id: FC-L1-B-C-E
    statement: B 通道探测/授权与 C 通道一致性输入按 valid/ready 关联，E 通道按 valid-only sink 采样；CMO clean-down、嵌套 snoop 和对应 D 响应不得重复、丢失或错配
    precondition: L1 与 CoupledL2 在合法 TileLink/一致性状态和 CMO 编码下交互；B/C 为 valid/ready，E 没有 ready
    observation: 顶层 auto_in_N_b_valid&&b_ready、c_valid&&c_ready、e_valid 拍的 sink，以及对应 D 响应和 CHI snoop/写回；B 地址 bits[7:6] 插入 slice 编号
    timing: B/C 在各自 valid&&ready 的上升沿交付或接受；E 仅在 valid=1 拍采样，不得虚构 e_ready 握手；D 在 valid&&ready 时交付
    source: inputs/rtl/CoupledL2.sv
    basis: inferred
    next_action: 确认 TileLink B/C/E 编码、CMO clean-down opcode、嵌套 snoop 元数据、E 无 ready 的保持/取消规则和地址位域合同
  - id: FC-L1-ORDER-BACKPRESSURE
    statement: 对存在 ready 的 L1 B/C/D 与 MMIO D 通道，背压期间已呈现的 valid 和 payload 保持稳定；已接受事务不得丢失、重复或产生未请求响应
    precondition: B/C/D 响应端口出现 valid 且对应 ready 被拉低，随后恢复；E、Hint、TLB、CHI 等无顶层 ready 的接口不套用 ready 握手规则
    observation: 每拍 valid/ready 与全部响应 payload；在途事务账本的开始和结清；无 ready 通道按其独立 valid 规则采样
    timing: valid 与非 ready 期间逐拍稳定；恢复后继续交付；不得用不存在的 ready 信号制造完成条件
    source: inputs/rtl/CoupledL2.sv
    basis: inferred
    next_action: 确认各 ready-bearing 通道的保持规则、允许的重排范围和无 ready 通道的独立接受语义
  - id: FC-DIR-LOOKUP
    statement: 每个 slice 对请求地址执行目录查找并区分命中、缺失和需要替换的状态
    precondition: 合法地址与已初始化或由合法访问建立的目录状态
    observation: 后续 D 响应、CHI 请求和可区分的数据后果
    timing: 按 slice 流水线延迟发生
    source: inputs/rtl/Directory.sv
    basis: inferred
    next_action: 取得目录几何、tag/set/way 位域与状态编码合同
  - id: FC-DIR-META-UPDATE
    statement: 命中、refill、写入、snoop、CMO all/way clean-down 与驱逐按合同更新目录 meta、clients/alias、wayMask 与嵌套 snoop 状态
    precondition: 合法请求进入相应目录状态转换，CMO 范围与 snoop 编码已确认
    observation: 后续访问命中/缺失、CHI snoop/写回/release、B/C/D/E 一致性响应、CMO completion 与数据完整性等间接后果
    timing: 随流水线状态转换发生；内部 meta 端口不可直接观察；嵌套 snoop 和 CMO completion 的拍序待确认
    source: inputs/rtl/Directory.sv
    basis: inferred
    next_action: 提供目录状态机、clients/alias、CMO all/way、嵌套 snoop 与替换状态合同；评估合法观察路径
  - id: FC-DATA-ARRAY
    statement: 数据阵列按地址、字节使能和访问大小读写，写入数据在后续读取中保持一致
    precondition: 合法对齐、大小与掩码
    observation: 后续读回数据、写回 flit 数据与字节使能
    timing: 写后读按流水线可见；背压不得改变数据内容
    source: inputs/rtl/DataStorage.sv
    basis: inferred
    next_action: 确认字节使能、端序和不同 size 的数据映射
  - id: FC-REPLACE
    statement: 目录满且需要分配时选择受害者，并按状态完成写回、释放或覆盖
    precondition: 目标 set 已满且发生需要替换的合法访问
    observation: 受害者相关 CHI 写回/释放、后续命中与数据完整性
    timing: 在分配前或合同允许的流水线阶段完成
    source: inputs/rtl/Slice.sv
    basis: inferred
    next_action: 确认替换策略、脏行写回顺序和受害者选择规则
  - id: FC-MISS-TRACK
    statement: 缺失请求进入 MSHR 跟踪，允许的合并请求共享结果，CHI retry/重放后重新发出且身份不混淆
    precondition: 合法缺失访问，资源与对端响应可用，CHI 对端按合同给出正常或 retry 响应
    observation: 后续 D 响应数量与身份、CHI TX 请求数量与内容、RX retry/响应、重放后的完成及无重复交付
    timing: 在 T_max 内完成；同地址合并、不同地址并发、retry 后重发和顺序规则待确认
    source: inputs/rtl/MSHR.sv
    basis: inferred
    next_action: 确认 MSHR 容量、合并规则、retry/allowRetry 语义、重放顺序和超时上界
  - id: FC-PIPE-COMPLETION
    statement: 每个被接受请求在有限观察窗口内完成或被合同明确取消，结束时无未偿还在途义务
    precondition: 合法请求、响应方可用、无未确认复位取消
    observation: 请求账本与所有响应/CHI/hint 通道的最终结清状态
    timing: 以场景显式 T_max 检查；当前无独立协议超时上界
    source: inputs/rtl/Slice.sv
    basis: inferred
    next_action: 确认协议允许的最大完成时间和取消边界
  - id: FC-CHI-LINK-INIT
    statement: 链路按 CHI linkactive/sysco 握手推进，未激活时不得发送非法 CHI flit，激活后允许合法传输并保持 io_nodeID 身份
    precondition: 复位释放；对端按合法顺序驱动 rx_linkactivereq、tx_linkactiveack、syscoack 与 rxsactive
    observation: 顶层 io_lcreditCHI_tx_linkactivereq/ack、rx_linkactivereq/ack、syscoreq/ack、txsactive/rxsactive、io_nodeID 与各 TX flitv
    timing: 按 LinkMonitor 状态机拍级推进；复位与释放后初态、各握手次序和超时待合同确认
    source: inputs/rtl/LinkMonitor.sv
    basis: inferred
    next_action: 确认 CHI 链路状态机、复位初态、握手顺序和超时规则
  - id: FC-CHI-TX-ARB
    statement: TX req 在 4 个 slice、MMIOBridge 与 Prefetcher stash 共 6 路间仲裁，TX rsp 在 4 个 slice 间仲裁，TX dat 在 4 个 slice 与 MMIOBridge 共 5 路间仲裁；选中 flit 的字段和身份与源事务一致且不丢失、不重复
    precondition: 链路激活、对应方向信用可用、至少一个源有待发事务
    observation: 顶层 io_lcreditCHI_tx_{req,rsp,dat}_flitv/flitpend/flit 与 tx_*_lcrdv；flit 内完整字段；txnID 重拼按 MMIO bit11、slice bits[10:9] 与 stash 透传规则检查
    timing: 在对应 flitv=1 的拍采样，没有顶层通用 ready；flitpend 不是完成指示；仲裁顺序、公平性与信用边界待合同确认
    source: inputs/rtl/CoupledL2.sv
    basis: inferred
    next_action: 确认 CHI flit 字段编码、L-credit 语义、txnID 路由位、TX 仲裁公平性和允许的重排
  - id: FC-CHI-RX-ROUTE
    statement: 接收的 CHI rsp/dat/snp 按顶层路由规则分发：rsp/dat 用 txnID[11] 与 bit8 区分 MMIO/stash，用 bits[10:9] 选 slice；rsp opcode=5'h7 走 PCrdGrant 路径；snp 用 addr[4:3] 选 slice，并按接收条件返回 rx lcrdv
    precondition: 链路激活、对端发送合法 CHI flit，且对应接收路径具备信用/可接受状态
    observation: 顶层 RX flitv/flit、rx_{rsp,dat,snp}_lcrdv，以及对应 slice/MMIO/Prefetcher 的可观察后果；PCrdGrant 的内部路径仅可间接观察
    timing: 解包、管道和分发按流水线拍数；信用/背压决定是否接受；具体 CHI 协议与路由编码待独立确认
    source: inputs/rtl/CoupledL2.sv
    basis: inferred
    next_action: 确认 CHI opcode/字段编码、txnID 与 snoop 地址路由、PCrdGrant 语义及 RX 信用/背压规则
  - id: FC-CHI-CREDIT
    statement: TX/RX 信用按 CHI 合同更新，信用不足时不得发送或接受 flit，且不得溢出或下溢；当前 RTL 的 TX 信用池复位为 0、RX 信用池复位为 4 且 inflight 为 0，需由独立合同核实
    precondition: 对端按协议发放和消费信用；复位释放后从可确认的信用初值开始
    observation: 顶层 tx/rx lcrdv、flitv、flitpend 与 flit 的拍级关系；内部信用计数器不可直接观察
    timing: 信用更新在 clock 上升沿；flitpend 在 TX 复位后首个非复位拍置 1 并保持，不能作为进度指示
    source: inputs/rtl/Decoupled2LCredit.sv
    basis: open
    next_action: 提供 CHI 信用合同，确认初值、发放/消费时机、flitpend 语义、溢出/下溢保护和链路状态约束
  - id: FC-MMIO-REQ
    statement: MMIO A 通道握手接受请求并转换为对应 CHI 请求
    precondition: 地址属于合法 MMIO/非缓存域；复位已释放
    observation: auto_mmioBridge_mmio_in_a_ready 与对应 CHI txreq flit
    timing: 接受后按流水线发出，可背压
    source: inputs/rtl/CoupledL2.sv
    basis: inferred
    next_action: 确认 MMIO 地址映射、合法 opcode/size/mask 与 txnID 标记
  - id: FC-MMIO-RESP
    statement: 对应 CHI 响应到达后，MMIO D 通道返回匹配的 source、size、数据及 denied/corrupt 状态
    precondition: MMIO 请求已发出且对端返回合法响应
    observation: auto_mmioBridge_mmio_in_d_valid 与 d_bits_* 握手拍快照
    timing: 收到响应后产生；d_ready 可背压
    source: inputs/rtl/CoupledL2.sv
    basis: inferred
    next_action: 确认 MMIO D 响应编码、denied/corrupt 传播和错误码
  - id: FC-PF-TRAIN
    statement: 合法访问或 refill 训练事件进入预取器并影响后续预取行为
    precondition: 预取策略使能且访问事件合法
    observation: 后续 CHI 预取请求、L1 hint 和 degree 反馈
    timing: 训练在访问完成后送入；内部训练端口不可从顶层直接观察
    source: inputs/rtl/CoupledL2.sv
    basis: inferred
    next_action: 确认训练字段含义、策略使能和允许的观察后果
  - id: FC-PF-REQ
    statement: 预取器依据训练与配置生成合法预取请求并进入对应 slice
    precondition: 预取使能、训练或外部预取输入合法且 slice 可接受
    observation: 后续 CHI 请求、命中变化、L1 hint 和 degree
    timing: 受预取延迟与内部状态影响
    source: inputs/rtl/CoupledL2.sv
    basis: inferred
    next_action: 确认预取请求字段、延迟语义和策略是否属于功能判据
  - id: FC-PF-HINT
    statement: D-cache 路径产生的 hint 经两个 RRArbiter4_L2ToL1HintInsideL2 轮询仲裁，在 out_ready_REG 门控下输出 sourceId 与 isKeyword，连续 fire 至少间隔一拍
    precondition: slice 产生 isDcache=1 的 hint；仲裁器对应输入 valid 且 hasData=1；内部 io_out_ready=~out_ready_REG=1 允许 fire；L1 没有 ready
    observation: 顶层 io_l2_hint_0/1_valid、bits_sourceId、bits_isKeyword；组 0 仅启用 slice 0/2，组 1 仅启用 slice 1/3；顶层不导出 hasData/isDcache
    timing: hintFire 在组合拍有效；out_ready_REG 寄存 hintFire，下一拍抑制再次 fire；lastGrant 复位 0 并在内部 io_out_ready && out_valid 时更新。按当前 RTL 推断，持续双源争用时组 0 从 slice2 开始交替，组 1 从 slice1 开始交替
    source: inputs/rtl/RRArbiter4_L2ToL1HintInsideL2.sv
    basis: inferred
    next_action: 取得 L1 hint 消费合同，确认 hasData/isDcache 裁剪、轮询初值/公平、连续 fire 间隔和字段语义
  - id: FC-PF-CTRL
    statement: 核侧使能、策略与延迟配置影响预取行为，并产生对应 degree 反馈；控制端口无握手
    precondition: 配置在运行中或复位后按合法值写入，配置与策略映射已确认
    observation: 顶层 io_pfCtrlFromCore_* 输入、io_l2_fdbk_pf_ctrl_*Degree 输出与配置变化后的预取/CHI 后果
    timing: 配置生效拍和反馈延迟待确认；无 ready/valid 握手义务
    source: inputs/rtl/CoupledL2.sv
    basis: open
    next_action: 提供预取配置寄存器、使能组合、生效拍与 degree 定义合同
  - id: FC-PF-RECV
    statement: 外部预取接收和 L3 预取输入在合法使能条件下被消费并影响预取行为；顶层仅以 valid 采样，没有接收 ready
    precondition: 对应使能有效、地址合法且 addr_valid=1；`pfRcv_en_REG`/`pfRcv_en` 复位为 1 后由 master_en & recv_en 延迟传播，L3 输入走 StashPrefetcher
    observation: 后续预取请求、hint、degree、CHI stash 请求/响应与需求数据完整性；内部接收请求和队列不可直接观察；普通接收将 addr[47:16] 映射为 tag、addr[15:6] 映射为 set 并透传 pfSource
    timing: addr_valid=1 的拍采样；无顶层 ready；使能延迟、重复输入、背压与地址域语义待确认
    source: inputs/rtl/CoupledL2.sv
    basis: open
    next_action: 提供 pf_recv/l3_pf_recv 接口合同，确认无 ready 的接受/重复/取消语义、使能关系与地址域
  - id: FC-TLB-REQ
    statement: 请求路径发出翻译请求并在收到响应后继续处理；请求与响应配对不得混淆；顶层没有 req_ready、resp_ready 或显式事务号
    precondition: TLB/MMU 返回合法响应；请求/响应的合法配对和在途数量待确认
    observation: io_l2_tlb_req_req_valid、req_bits_vaddr[49:0]、req_bits_isPrefetch；resp_valid、paddr_0[47:0] 与属性输入；响应消费后的 D/MMIO/错误后果
    timing: 请求/响应拍关系、是否流水、无 ready 时的保持规则和在途数量待确认
    source: inputs/rtl/CoupledL2.sv
    basis: open
    next_action: 提供 TLB 请求/响应协议、在途数量、配对规则和地址对齐合同
  - id: FC-TLB-ATTR
    statement: miss、异常、PMP/MMIO 与 pbmt 属性按合同影响物理地址、MMIO 路径、denied/corrupt 和错误上报
    precondition: TLB 响应字段合法且异常优先级按合同确定
    observation: D 响应 denied/corrupt、io_error_valid/address 与 MMIO/CHI 路径
    timing: 属性在请求处理流水线中生效
    source: inputs/rtl/CoupledL2.sv
    basis: open
    next_action: 提供异常、PMP、pbmt 到响应和错误上报的映射合同
  - id: FC-STATUS-ERROR
    statement: 4 个 slice 的 `error_valid` 与 `error_bits_valid/address` 经固定优先级 Slice0>Slice1>Slice2>Slice3 仲裁，`io_error_valid` 仅在仲裁 valid 与 bits_valid 同时为真时置起，地址 bits[7:6] 标记 slice 编号
    precondition: 至少一个 slice 产生 valid 错误且对应 error bits valid；多错同拍时仲裁策略已确认
    observation: 顶层 io_error_valid 与 io_error_address[45:0] 的拍级值；slice 内部错误不可直接观察
    timing: slice 错误先在 slice 顶层寄存，随后组合仲裁到顶层；具体错误源、脉冲宽度和固定优先级待独立确认
    source: inputs/rtl/Arbiter4_L2CacheErrorInfo.sv
    basis: inferred
    next_action: 确认错误来源、error valid/bits valid 关系、地址位域、多错误仲裁策略和上报时延
  - id: FC-STATUS-MISS
    statement: io_l2Miss 为 4 个 slice 缺失信号的顶层寄存 OR，在至少一个 slice 产生缺失时置起
    precondition: 至少一个 slice 在对应拍产生 io_l2Miss；命中/缺失定义已确认
    observation: 顶层 io_l2Miss 在相邻时钟拍的输出，与 A 握手、D 响应和 CHI 请求建立因果
    timing: 顶层寄存一拍；缺失定义、脉冲宽度和 slice 内部产生时刻待确认
    source: inputs/rtl/CoupledL2.sv
    basis: inferred
    next_action: 确认缺失事件定义、脉冲宽度、多 slice 同拍 OR 语义和与访问的时序关系
  - id: FC-STATUS-PERF
    statement: 各 slice 性能事件经 Slice 内两级寄存与顶层两级寄存映射到已实例化 io_perf_* 端口；全局编号 3、20、37、54 无导出端口
    precondition: 对应性能事件发生；perf 编号事件定义已确认
    observation: 已实例化 io_perf_*_value[5:0] 逐拍值；slice0→1,2,4..17，slice1→18,19,21..34，slice2→35,36,38..51，slice3→52,53,55..68；无端口编号不可观察
    timing: 从 slice 内部事件到顶层输出经过四级寄存器；事件定义、计数窗口与回绕/饱和规则待确认
    source: inputs/rtl/CoupledL2.sv
    basis: inferred
    next_action: 提供性能事件编号、计数窗口、回绕/饱和规则及 perf 2/未导出编号的处置合同
  - id: FC-RESET-STATE
    statement: 功能时钟为 clock，reset 为异步高有效；显式异步复位寄存器进入确定初态，但顶层、slice 与各子模块的复位范围不一致，未复位寄存器初态待确认
    precondition: reset 在功能时钟任意相位断言并随后释放；DFT aux_clk 不参与普通功能时序
    observation: 复位期间及释放后的全部顶层输出；顶层显式复位、slice 显式复位和子模块显式复位分别记录
    timing: 异步复位立即作用于有异步复位块的寄存器；无异步复位寄存器保持原值或依赖初始化；释放后恢复时序待确认
    source: inputs/rtl/CoupledL2.sv
    basis: inferred
    next_action: 确认复位期间输入约束、释放后最小空闲拍、完整复位清单和无复位寄存器处置
  - id: FC-RESET-INFLIGHT
    statement: 存在在途请求、响应或 CHI 事务时断言 reset 的取消语义、生效沿和对端收敛尚未确定；不同子模块的异步复位可能只清除部分状态
    precondition: MSHR、队列或 CHI 事务尚未结清时发生复位
    observation: 复位前后 D 响应、CHI flit、hint、error、l2Miss 与释放后首个新事务；逐模块复位行为需区分
    timing: 生效沿和旧事务允许残留的时间窗口待确认
    source: inputs/rtl/CoupledL2.sv
    basis: open
    next_action: 向接口负责人确认在途复位取消、逐模块状态处置和对端协同合同
checkpoints:
  - id: CK-L1-A-ACCEPT
    requirement: FC-L1-A-ACCEPT
    stimulus: 复位后在 4 个 L1 端口提交可区分的合法 A 请求，覆盖单端口、跨端口与背压保持
    observation: 在 a_valid&&a_ready 上升沿记录请求，并在后续响应中核对 source、地址和身份
    comparison: 以每端口独立请求账本比较接受、响应和最终结清，禁止丢失、重复或身份串扰
    completion: 所有被接受请求在 T_max 内结清；编码合法性未确认部分保持 inferred
  - id: CK-L1-READ-HIT
    requirement: FC-L1-READ-HIT
    stimulus: 建立可区分的缓存行后提交命中读，覆盖 D 背压与恢复
    observation: 在顶层 d_valid&&d_ready 拍保存完整 D payload、beat 顺序与响应顺序；同时记录顶层 d_valid 门控状态
    comparison: 与独立输入/内存模型预测的数据、source、大小、beat 映射和响应域逐项比较
    completion: 每个命中读的预期 beat 均在 T_max 内完成且无额外响应；背压期间 payload 稳定；size/beat 合同未确认部分保持 inferred
  - id: CK-L1-WRITE
    requirement: FC-L1-WRITE
    stimulus: 提交覆盖不同字节、地址和 size 的合法写，随后读回并覆盖需要写回的状态
    observation: D 完成响应、读回数据以及相关 CHI TX 写回 flit 的地址、数据和字节使能
    comparison: 独立字节存储模型核对写后读和写回内容，不得读取 DUT 内部阵列作为 oracle
    completion: 写入、读回和必要写回在 T_max 内结清且无额外副作用；字节使能/端序未确认部分保持 inferred
  - id: CK-L1-B-C-E
    requirement: FC-L1-B-C-E
    stimulus: 构造需要 B/C/E 交互的一致性事务、CMO clean-down 与嵌套 snoop，覆盖不同 slice 和 B/C 背压
    observation: B/C 的 valid&&ready 握手与 payload、E 的 valid-only sink 拍、对应 D 响应和 CHI snoop/写回；不得为 E 虚构 ready
    comparison: 独立协议模型核对身份、地址 slice 位、CMO/嵌套 snoop 状态、顺序和无重复确认
    completion: 每个一致性事务的所有通道义务结清；CMO/E 编码及无 ready 规则未确认部分保持 inferred/open
  - id: CK-L1-ORDER-BACKPRESSURE
    requirement: FC-L1-ORDER-BACKPRESSURE
    stimulus: 同时或连续提交多个不同身份请求，在 B/C/D 等存在 ready 的通道制造长短背压，并单独记录无 ready 通道
    observation: 逐拍记录 ready-bearing 通道的 valid/ready 与 payload 稳定性，以及请求/响应账本；E/Hint/TLB/CHI 按各自 valid 规则记录
    comparison: 独立队列或协议模型核对稳定、无丢失、无重复和允许的顺序；不把无 ready 通道当作握手
    completion: 恢复后全部在途请求在 T_max 内结清，观察窗口内无未请求响应
  - id: CK-DIR-LOOKUP
    requirement: FC-DIR-LOOKUP
    stimulus: 在空、已填充和跨 set/way 地址上执行命中与缺失访问
    observation: D 响应、CHI 请求和后续命中差异
    comparison: 独立目录几何模型预测命中/缺失及必要内存交互
    completion: 可观察的命中/缺失后果与模型一致；内部目录状态不可见项保持残余
  - id: CK-DIR-META-UPDATE
    requirement: FC-DIR-META-UPDATE
    stimulus: 覆盖命中、refill、写、snoop、CMO all/way clean-down、嵌套 snoop 和驱逐的状态序列
    observation: 后续访问行为、CHI snoop/写回/release、B/C/D/E 一致性响应和 CMO completion
    comparison: 独立状态机模型预测允许的后续行为；不得读取 DUT 内部 meta 作为 expected
    completion: 每个状态序列的可观察后果结清；缺少独立 CMO/snoop/状态合同的项保持 open
  - id: CK-DATA-ARRAY
    requirement: FC-DATA-ARRAY
    stimulus: 对不同地址、字节使能、size 和连续写后读施加合法访问
    observation: 后续 D 读回数据与 CHI 写回数据/字节使能
    comparison: 独立字节存储模型逐字节比较，不读取 DUT 阵列
    completion: 所有写入可正确读回且无关字节不被破坏
  - id: CK-REPLACE
    requirement: FC-REPLACE
    stimulus: 填满目标 set 后触发需要分配的访问，覆盖不同状态受害者
    observation: 受害者相关 CHI 写回/释放、后续命中和数据
    comparison: 独立替换模型预测受害者与必要写回；策略未确认时只核对可观察不变量
    completion: 替换链在 T_max 内结清且不破坏未涉及行；策略正确性按合同确认
  - id: CK-MISS-TRACK
    requirement: FC-MISS-TRACK
    stimulus: 提交单缺失、不同地址并发缺失、合同允许的同地址合并及正常/retry CHI 响应
    observation: CHI TX 请求数量与内容、RX retry/响应、重放和最终 D 响应身份
    comparison: 独立 MSHR 账本核对合并、retry 后重发、请求与响应的一一对应，禁止重复或身份串扰
    completion: 所有缺失事务在 T_max 内结清；容量、合并和 retry 规则未确认部分保持 inferred/open
  - id: CK-PIPE-COMPLETION
    requirement: FC-PIPE-COMPLETION
    stimulus: 在并发和背压条件下提交有限批合法事务
    observation: 请求账本、所有输出通道及最终静默窗口
    comparison: 独立完成义务检查每个已接受事务恰有一次终态或合法取消，且无额外响应
    completion: 结束账本为零；超时、挂起或残留均保留 FAIL/INCOMPLETE
  - id: CK-CHI-LINK-INIT
    requirement: FC-CHI-LINK-INIT
    stimulus: 复位后按合法对端序列驱动 linkactive/sysco 并覆盖延迟
    observation: 每拍采样链路 req/ack、sactive、flitv 和 nodeID，区分顶层方向
    comparison: 独立 CHI 链路状态机核对握手推进、激活门控和 nodeID 传递
    completion: 在 T_max 内达到预期链路状态；状态机细节未确认部分保持 inferred/open
  - id: CK-CHI-TX-ARB
    requirement: FC-CHI-TX-ARB
    stimulus: 同时产生 6 路 TX req、4 路 TX rsp 与 5 路 TX dat 源，施加信用变化与合法背压
    observation: tx_*_flitv 拍的完整 flit、flitpend、lcrdv 输入与 txnID 重拼；不虚构 ready
    comparison: 独立事务与仲裁模型核对每笔 flit 的来源、字段、txnID、唯一性和无饥饿；flitpend 不作完成信号
    completion: 所有待发事务在 T_max 内发出或处于合法等待；字段/仲裁合同未确认项保持 inferred/open
  - id: CK-CHI-RX-ROUTE
    requirement: FC-CHI-RX-ROUTE
    stimulus: 向不同 slice、MMIO、stash 和 PCrdGrant 路径发送合法 RX rsp/dat/snp，覆盖并发和信用变化
    observation: RX flit、rx_*_lcrdv 与对应顶层响应、MMIO、预取或内部 PCrdGrant 后果
    comparison: 独立解包路由模型核对 txnID/bit11/bit8/bits[10:9]、snoop addr[4:3]、PCrdGrant 路径、信用和禁止的跨目标副作用
    completion: 每个注入 flit 产生预期后果或被合法拒绝；路由编码未确认项保持 open/inferred
  - id: CK-CHI-CREDIT
    requirement: FC-CHI-CREDIT
    stimulus: 在合同确认后覆盖信用从零/四初值累积、连续发放/消费、背压和边界
    observation: tx/rx lcrdv 与 flitv/flitpend 的逐拍关系；内部信用池不可直接观察
    comparison: 独立信用计数模型核对不超发、不欠发、不溢出和下溢；flitpend 不作为进度或完成
    completion: 当前合同未确认，保持 open；取得合同后补场景和逐拍对账
  - id: CK-MMIO-REQ
    requirement: FC-MMIO-REQ
    stimulus: 提交合法 MMIO/非缓存 A 请求并覆盖背压
    observation: A 握手字段与随后 CHI txreq flit
    comparison: 独立 MMIO 转换模型核对请求数量、字段映射和 txnID 标记
    completion: 每个被接受 MMIO 请求在 T_max 内发出对应 CHI 请求
  - id: CK-MMIO-RESP
    requirement: FC-MMIO-RESP
    stimulus: 为已发出 MMIO 请求返回正常、denied 和 corrupt 变体并施加 D 背压
    observation: D 握手拍完整 payload 与对应 RX 响应
    comparison: 独立 MMIO 响应模型核对 source、size、data、denied/corrupt 和唯一响应
    completion: 每个请求恰有一个 D 响应，背压恢复后无丢失或重复
  - id: CK-PF-TRAIN
    requirement: FC-PF-TRAIN
    stimulus: 构造不同命中/缺失/预取来源的训练访问序列，并覆盖使能/禁用对照
    observation: 后续 CHI 请求、hint、degree 与需求响应
    comparison: 独立因果模型核对可观察预取后果和不破坏需求数据；策略正确性未确认
    completion: 每个训练序列有可观察后果或合法无预取；内部不可见项保持残余
  - id: CK-PF-REQ
    requirement: FC-PF-REQ
    stimulus: 在合法预取配置下产生训练或外部预取输入，使预取路径被触发
    observation: 后续 CHI 预取请求、命中变化、hint 和 degree
    comparison: 独立模型核对地址合法、请求最终结清且不破坏有效需求数据
    completion: 可观察预取请求在 T_max 内完成或被合法终止；策略细节未确认项保持 open
  - id: CK-PF-HINT
    requirement: FC-PF-HINT
    stimulus: 让同组两个 slice 同时及连续产生 D-cache hint，覆盖 hasData/isDcache 门控、reset 后首轮竞争与恢复
    observation: io_l2_hint_0/1_valid、sourceId、isKeyword 逐拍快照；记录内部 out_ready_REG 对应的间隔与无 L1 ready 事实
    comparison: 按当前 RTL 的 RRArbiter4_L2ToL1HintInsideL2 轮询状态模型核对 lastGrant、来源、载荷和至少一拍间隔；组 0 双源持续争用推断从 slice2 开始、组 1 从 slice1 开始，但不得当作独立合同
    completion: 竞争、连续争用与恢复窗口内无丢失、重复或载荷错配；L1 消费/字段裁剪未确认项保持 inferred/open
  - id: CK-PF-CTRL
    requirement: FC-PF-CTRL
    stimulus: 在合同确认后逐项改变策略使能和延迟配置
    observation: degree 反馈及后续预取/需求行为；无控制 ready/valid 握手
    comparison: 独立配置模型核对生效拍、门控和 degree 映射
    completion: 当前配置语义未确认，保持 open；取得合同后补逐项变化
  - id: CK-PF-RECV
    requirement: FC-PF-RECV
    stimulus: 在合同确认后驱动普通与 L3 预取接收输入，覆盖使能切换、重复 valid、地址域边界和 reset 初值
    observation: 后续预取请求、hint、degree、CHI stash 与需求数据完整性；记录无接收 ready 以及内部请求不可见
    comparison: 独立接收模型核对 addr[47:16]→tag、addr[15:6]→set、pfSource 透传、使能延迟和不破坏需求数据
    completion: 当前无 ready/使能/重复输入语义未确认，保持 open；取得合同后补场景
  - id: CK-TLB-REQ
    requirement: FC-TLB-REQ
    stimulus: 在合同确认后发起单个和允许的并发翻译请求，覆盖响应延迟
    observation: TLB 请求/响应端口及后续请求处理；记录无 req_ready、resp_ready 和显式事务号
    comparison: 独立 TLB 配对模型核对 vaddr/isPrefetch、paddr 和事务一一对应
    completion: 当前配对、无 ready 保持和在途数量未确认，保持 open；取得合同后补场景
  - id: CK-TLB-ATTR
    requirement: FC-TLB-ATTR
    stimulus: 在合同确认后组合 miss、异常、PMP/MMIO 与 pbmt 响应属性
    observation: D 响应 denied/corrupt、错误上报和 MMIO/CHI 路径
    comparison: 独立属性映射与优先级模型逐项比较
    completion: 当前映射未确认，保持 open；取得合同后补正反对照
  - id: CK-STATUS-ERROR
    requirement: FC-STATUS-ERROR
    stimulus: 触发单 slice 错误及多 slice 同拍错误，并覆盖 error_valid 与 error_bits_valid 的组合
    observation: io_error_valid 与 io_error_address 在输出拍的值；记录两个仲裁 valid 条件
    comparison: 独立错误仲裁模型核对地址 slice 位、固定优先级及 valid 门控，当前固定优先级仍待合同确认
    completion: 每个错误事件按合同在 T_max 内上报；来源和仲裁未确认项保持 inferred
  - id: CK-STATUS-MISS
    requirement: FC-STATUS-MISS
    stimulus: 构造命中、单缺失和多 slice 缺失访问
    observation: io_l2Miss 与对应访问事件相邻拍的值
    comparison: 独立缺失模型核对寄存 OR 关系及因果，脉冲宽度未确认时只记录不判通过
    completion: 已确认的寄存 OR 关系无漏报/误报；定义未确认部分保持 open/inferred
  - id: CK-STATUS-PERF
    requirement: FC-STATUS-PERF
    stimulus: 在事件定义确认后覆盖已实例化编号与未导出编号对照
    observation: io_perf_*_value 的逐拍值与静默窗口；覆盖 slice0→1,2,4..17、slice1→18,19,21..34、slice2→35,36,38..51、slice3→52,53,55..68
    comparison: 独立性能事件模型核对映射、Slice 与顶层各两级寄存、计数和回绕；未导出 3/20/37/54 标记不可观察
    completion: 事件定义未确认，保持 open/inferred；不得把内部计数器作为 oracle
  - id: CK-RESET-STATE
    requirement: FC-RESET-STATE
    stimulus: 在功能时钟不同相位断言异步 reset，保持若干拍后释放并提交首个合法请求；DFT aux_clk 不混入普通功能场景
    observation: 复位期间与释放后全部顶层输出和首个请求结果；分别记录顶层、slice 与子模块的显式复位
    comparison: 独立复位期望核对有合同的输出、无复位前残留及释放后恢复；不推断无复位内部寄存器
    completion: 可定义输出和首个请求符合期望；未确认复位范围保持残余
  - id: CK-RESET-INFLIGHT
    requirement: FC-RESET-INFLIGHT
    stimulus: 在 MSHR、响应或 CHI 事务未结清时断言 reset，覆盖不同在途类型与复位拍
    observation: 复位前后 D/MMIO 响应、CHI flit、hint、error、l2Miss 和后续新事务
    comparison: 独立在途取消合同定义旧事务是否丢弃及对端如何收敛；当前无法判定
    completion: 当前保持 open；取得取消合同后补在途场景并逐拍核对
```
