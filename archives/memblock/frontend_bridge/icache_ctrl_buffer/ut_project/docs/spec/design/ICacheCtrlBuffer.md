
# ICacheCtrlBuffer 设计规格

## 范围与来源

本文件记录本次真实 RTL 单元验证对象 `ICacheCtrlBuffer`（逻辑身份 `frontend_bridge/icache_ctrl_buffer`，生成 top `ICacheCtrlBuffer`）的身份、接口、责任边界、主要风险、覆盖目标与退出约定。本次输入准备模式为 `derive`：启动时提供的 `ICacheCtrlBuffer/design__icache_ctrl_buffer.md` 与 `ICacheCtrlBuffer/verification__icache_ctrl_buffer.md` 是带 TODO 的草稿，仅确认设计身份、来源与切点，不构成独立行为合同。凡由 RTL、端口形状或本轮自写文档得到的行为结论均为 `inferred` 或 `open`，不能作为独立正确性证明，也不得写成 `confirmed`。

### 资料盘点与来源状态

| 来源 | 实际内容/版本 | 可作为何种依据 |
|---|---|---|
| `ICacheCtrlBuffer/design__icache_ctrl_buffer.md` | 草稿；声明逻辑身份、生成 top、源码位置、实例样本与绑定样本 | 仅确认设计身份与切点（confirmed） |
| `ICacheCtrlBuffer/verification__icache_ctrl_buffer.md` | 草稿；声明尚未完成环境、合法激励、独立 oracle、checker 或覆盖 | 确认当前验证状态（confirmed） |
| `ICacheCtrlBuffer/MemBlock.scala` | 305–315 行定义 `ICacheCtrlBuffer`/`ICacheCtrlBufferImpl`；311–312 行对 A、D 两个方向各串联两级 `BufferParams.default` | 实现来源（inferred） |
| `ICacheCtrlBuffer/ICacheCtrlBuffer.sv` | 生成 top（CIRCT firtool-1.162.0-param）；A、D 通道各例化两级 `Queue2_*` | 实现来源（inferred） |
| `ICacheCtrlBuffer/Queue2_TLBundleA_9.sv`、`Queue2_TLBundleD_10.sv` | 2 深 FIFO（1 位读写指针 + maybe_full；RAM 2x117 / 2x80） | 实现来源（inferred） |
| `ICacheCtrlBuffer/ram_2x80.sv`、`ICacheCtrlBuffer/ram_2x117.sv` | 2 项存储，写同步、读组合，RAM 无复位 | 实现来源（inferred） |
| `ICacheCtrlBuffer/filelist.f` | 5 个 `.sv` 文件的编译顺序 | 构建入口（confirmed） |
| `ut_project/results/input_inventory.json` | `UTProject(action="inspect")` 生成的 DUT 映射、RTL 指纹与工程入口 | 工程输入盘点（confirmed） |

### DUT 身份、层次、参数与版本

- 逻辑身份：`frontend_bridge/icache_ctrl_buffer`；生成 top：`ICacheCtrlBuffer`。
- 实例样本：`XSTop.core_with_l2.core.memBlock.inner_frontendBridge.icachectrl`。
- 源码位置：草稿记为 `src/main/scala/xiangshan/mem/MemBlock.scala:310`；本次工作区文件 `ICacheCtrlBuffer/MemBlock.scala` 中类定义在 305–315 行，`ICacheCtrlBufferImpl` 在 309–315 行，连接体在 310–313 行。两处位置均按原样保留。
- 绑定样本：`public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。
- 生成器标识：`CIRCT firtool-1.162.0-param`。
- 参数与规模：源码以 `TLBufferNode(BufferParams.default, BufferParams.default, BufferParams.default, BufferParams.default, BufferParams.default)` 实例化；生成的 RTL 中 A 通道 payload 为 117 bit、D 通道 payload 为 80 bit；每个 `Queue2` 深度为 2（1 位读写指针），A、D 两个方向各串联两级。`BufferParams.default` 的具体参数值未在启动输入中独立给出，见 open 项。
- 生成 top 无 parameter 列表；时钟单域 `clock`，异步高有效复位 `reset`（`always @(posedge clock or posedge reset)`），无扫描或测试端口。

### 责任边界与上下游承接

| 行为族 ID | 行为 | 来源条款 | 本层责任 | 上下游承接 | 关联要求 | 状态与证据 |
|---|---|---|---|---|---|---|
| G-A-BUFFER | A 通道请求经两级 2 深 FIFO 从 `in.a` 接受并按 FIFO 顺序从 `out.a` 交付，含容量、背压、字段保真与无组合直通边界 | `ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L108`；`ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L75-L147` | 本层 ICacheCtrlBuffer 的 A 通道缓冲；按不透明 payload 接受合法握手 | 上游前端/L1I 侧经 `in.a` 提交请求；下游 L2/总线侧以 `out.a_ready` 接收；事务配对/仲裁/一致性归父级 `frontend_bridge` 与上下游节点 | REQ-A-ORDER, REQ-A-CAPACITY, REQ-A-BACKPRESSURE, REQ-A-FIELDS, REQ-A-NO-BYPASS, REQ-A-SIMUL | inferred（MemBlock.scala:311；ICacheCtrlBuffer.sv:61-108） |
| G-D-BUFFER | D 通道响应经两级 2 深 FIFO 从 `out.d` 接受并按 FIFO 顺序从 `in.d` 交付，含容量、背压、绑零字段边界与无组合直通 | `ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L109-L156`；`ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L75-L147` | 本层 ICacheCtrlBuffer 的 D 通道缓冲；按不透明 payload 接受合法握手 | 下游 L2/总线侧经 `out.d` 返回响应；上游前端经 `in.d_ready` 消费；上游消费与一致性语义由父级与下游 TileLink 节点承接 | REQ-D-ORDER, REQ-D-CAPACITY, REQ-D-BACKPRESSURE, REQ-D-FIELDS, REQ-D-NO-BYPASS, REQ-D-SIMUL | inferred（MemBlock.scala:312；ICacheCtrlBuffer.sv:109-156） |
| G-RESET | 异步高有效复位清除每级队列指针与 `maybe_full` 使队列为空；在途条目取消与 RAM 未初始化可见性待合同确认 | `ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L80-L94`；`ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L80-L94`；`ICacheCtrlBuffer/ram_2x117.sv#L71-L75`；`ICacheCtrlBuffer/ram_2x80.sv#L71-L75` | 本层 ICacheCtrlBuffer 复位响应；复位合同与系统取消边界未确认 | 设计 owner/协议 owner 确认复位生效沿与取消语义；系统级复位与在途事务由父级承接 | REQ-RESET | open |
| G-INDEPENDENCE | A 通道与 D 通道使用彼此独立的两级队列实例，无共享缓冲状态，单侧活动或背压不阻塞另一侧 | `ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L156` | 本层 ICacheCtrlBuffer 两方向独立缓冲 | 跨通道事务协作归父级 `frontend_bridge`；未导出跨通道依赖待接口合同确认 | REQ-INDEPENDENCE | inferred |
| G-FIELD-BOUNDARY | A 通道导出端口丢弃 `param`/`corrupt`；D 通道输入侧 `param`/`sink`/`denied`/`corrupt` 绑 0 及其未证明范围 | `ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L101,L107,L115,L118-L121` | 本层仅验证可观察字段；裁剪是否为预期接口合同未确认 | 设计 owner 与 TileLink 接口 owner 承接接口裁剪确认 | REQ-FIELD-A-CROP, REQ-FIELD-D-ZERO | open |
| 跨通道与事务协作（out-of-domain） | 不属于本 DUT：A/D 独立缓冲，不实现事务配对、重排序、仲裁、一致性或死锁避免 | 不适用（无本层行为来源条款） | 明确 out-of-domain，不归入 requirements | 父级 `frontend_bridge` 与上下游 TileLink 节点承接 | 无（out-of-domain） | out-of-domain |

### 未分类来源留项

以下来源不直接产生本层可验证行为族，明确留项而非用“其他”兜底：

- `ICacheCtrlBuffer/design__icache_ctrl_buffer.md`：仅确认设计身份、来源与切点；职责/接口/行为章节仍为 TODO（O-1），不产生行为要求。
- `ICacheCtrlBuffer/verification__icache_ctrl_buffer.md`：仅确认验证状态；无独立行为合同（O-1、O-4）。
- `ICacheCtrlBuffer/MemBlock.scala:305-315`：定义实例化与 `BufferParams.default` 串联；参数具体值未独立确认（O-1）。
- `ICacheCtrlBuffer/filelist.f`：编译顺序入口，非行为来源。
- `ICacheCtrlBuffer/ram_2x117.sv`、`ICacheCtrlBuffer/ram_2x80.sv`：存储原语实现，无独立行为；RAM 无复位、空态内容未定义（O-3）。
- 跨通道事务配对/仲裁/一致性/死锁避免：out-of-domain，父级 `frontend_bridge` 承接。

### 接口、配置与合法输入域

生成 top 的端口（`ICacheCtrlBuffer.sv:2-39`）如下：

| 端口组 | 方向 | 位宽/字段 | 说明 |
|---|---|---|---|
| `clock`, `reset` | 输入 | 1, 1 | 单时钟域；`reset` 为异步高有效 |
| `auto_in_a_ready` | 输出 | 1 | 对上游 A 请求的就绪 |
| `auto_in_a_valid` | 输入 | 1 | 上游 A 请求有效 |
| `auto_in_a_bits_*` | 输入 | opcode[3:0], param[2:0], size[1:0], source[4:0], address[29:0], mask[7:0], data[63:0], corrupt | 117 bit A payload |
| `auto_in_d_ready` | 输入 | 1 | 上游 D 响应就绪 |
| `auto_in_d_valid` | 输出 | 1 | 对上游 D 响应有效 |
| `auto_in_d_bits_*` | 输出 | opcode[3:0], param[1:0], size[1:0], source[4:0], sink, denied, data[63:0], corrupt | 80 bit D payload |
| `auto_out_a_ready` | 输入 | 1 | 下游 A 请求就绪 |
| `auto_out_a_valid` | 输出 | 1 | 发往下游的 A 请求有效 |
| `auto_out_a_bits_*` | 输出 | opcode[3:0], size[1:0], source[4:0], address[29:0], mask[7:0], data[63:0] | 输出不含 `param`/`corrupt` |
| `auto_out_d_ready` | 输出 | 1 | 对下游 D 响应的就绪 |
| `auto_out_d_valid` | 输入 | 1 | 下游 D 响应有效 |
| `auto_out_d_bits_*` | 输入 | opcode[3:0], size[1:0], source[4:0], data[63:0] | 输出侧输入不含 `param`/`sink`/`denied`/`corrupt` |

合法输入域（当前均为 inferred/open，待独立合同确认）：

- 端口层面 `ready`/`valid` 可取任意 0/1；DUT 不校验 opcode/source/address/mask 的编码合法性，按不透明 payload 缓冲。
- 作为合法 TileLink 生产者，`valid` 拉高后 payload 应保持到 `ready` 握手；该协议约束来自 TileLink 惯例，本次启动输入未提供独立协议文档，保持 open。
- 复位为异步高有效；复位期间及释放后的准入规则与在途条目取消语义待独立确认，保持 open。
- 存储 RAM 无复位，空状态时读指针处数据未定义；只在 `valid` 有效时消费输出数据。

### 主要风险

1. **字段截断与常量绑线**：A 输出丢弃 `param`/`corrupt`，D 输出侧将 `param`/`sink`/`denied`/`corrupt` 固定为 0；若上下游合同要求透传，这些字段不可由导出端口观察，须独立确认责任归属。
2. **容量、延迟与指针边界**：每方向两级 2 深 FIFO，合计最多 4 项；空队列入队到出队最小延迟为 2 拍且无组合直通；满/空判定、同时入队出队、满时出队（`enq_ready=~full` 仍为 0）是核心边界风险。
3. **复位在途取消**：异步复位清除指针与 `maybe_full`，RAM 内容不重置；复位前后未结清条目的终态与可见性需专门检查。
4. **跨通道独立性**：A 与 D 各自独立缓冲；一侧背压不得阻塞另一侧。
5. **顺序与数据完整性**：连续、随机 `valid`/`ready` 下的多条目顺序、不丢失、不重复及 payload 字段保真是主要功能风险。
6. **合法激励前提未确认**：TileLink 通道合法性、上游 producer 约束与字段编码域缺少独立来源。
7. **版本与切点一致性**：绑定样本与当前 RTL 指纹的对应关系仅有草稿声明，缺少独立构建/版本证明。

### 覆盖目标

- 功能覆盖：A、D 两个方向均覆盖空、单项、多条目、满容量、背压、同时入队/出队、在途复位、跨通道独立性与可观察字段保真；以独立输入历史和 FIFO 语义比较，不以 bin 命中或退出码 0 代替比较。
- 原生覆盖：采集全部 5 个 RTL 源文件的 line/branch/toggle；原生覆盖零点须按 `guide_doc/ut_coverage.md` 逐项审阅并区分缺用例、缺观察或有依据的不适用，不以删 bin、降低 goal 或扩大排除取得绿色。
- 未执行前不得宣称覆盖达标；覆盖目标不默认要求所有指标 100%。

### 退出约定与两类验收口径

- **要求硬件通过的验收口径**：需有独立且已确认的行为合同；全部 active 场景在真实原生 DUT 上执行并通过独立 oracle 比较，完成义务（已接受条目逐身份结清、无额外响应、无副作用）满足；无未关闭的真实 FAIL；原生覆盖已采集并完成零点复核且无未解决的必验缺口。当前 `derive` 模式缺少独立行为合同，尚不满足该口径，不得宣称硬件通过。
- **允许如实披露未完成范围的报告交付口径**：在独立合同缺失或范围未完成时，允许交付如实反映现状的验证报告，但必须逐项区分已执行结果、confirmed 依据与 inferred/open 范围，保留真实 FAIL，列出未运行/未证明范围及 `next_action`、责任方与影响；该口径不是硬件 PASS，不关闭硬件验收，也不把未证明项写成通过。
- 每阶段按 Check 诊断修复并记录 `SetCurrentStageJournal` 后推进；不提前编写全量用例或声称已验证。

### Open / Pending 项

| ID | 未明确条件 | 缺什么 | next_action |
|---|---|---|---|
| O-1 | 独立行为合同：TileLink Buffer 语义、`BufferParams.default` 具体值、期望容量/延迟/复位行为 | 启动输入只有带 TODO 的草稿，无独立合同文档 | 向设计 owner/用户索取本地独立规格并确认；在取得前行为要求保持 inferred/open |
| O-2 | 字段透传边界：A.`param`/`corrupt` 被丢弃，D.`param`/`sink`/`denied`/`corrupt` 被绑 0 是否为预期切点 | 无独立接口合同或设计确认 | 请设计 owner 确认导出接口合同；未确认前只验证可观察字段，不把裁剪当需求 |
| O-3 | 复位语义：异步/同步、复位沿、在途条目取消与 RAM 未初始化可见性 | 无独立复位/协议合同 | 请设计 owner 确认复位边界后再补定向比较 |
| O-4 | 合法输入域：valid/payload 在背压下的保持要求、ready 允许模式、未知 opcode/source 处理 | 无独立 TileLink 协议文档或 producer 合同 | 请用户提供协议/上游约束或确认采用 TileLink 标准条款 |
| O-5 | 版本基线：绑定样本 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC` 与当前 RTL 的对应关系 | 仅草稿声明，无独立构建记录 | 请操作者确认当前 RTL 与该绑定样本一致 |
| O-6 | 验收口径选择：独立合同无法补齐时是否接受“如实披露未完成范围”的报告交付 | 用户未显式选择 | 请用户确认本次目标是硬件通过还是有限范围报告交付 |

### 观察精度表（规格语义 × 源码写者/读者 × 实际导出端口）

| ID | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-A-PASS | A 通道 opcode[3:0]、size[1:0]、source[4:0]、address[29:0]、mask[7:0]、data[63:0] | 每级队列 117 bit payload 的可见子集 | `auto_out_a_bits_*` 共 113 bit，可在两级缓冲后可观察 | 下游 TileLink A 侧需要 A 通道完整 payload | 可观察字段保留，按两队列 FIFO 验证 | 取得独立接口合同后保持本行有效 | 本层（ICacheCtrlBuffer） | 这些字段的传递/顺序/保持可在本层证明 |
| OBS-A-PARAM-CORRUPT | A.param[2:0]、A.corrupt | 内部 117 bit 中 3+1 bit（Queue2_TLBundleA_9.sv:129-136 打包，112:110 与 0 位） | 导出端口无对应位（ICacheCtrlBuffer.sv:101,107 标注 unused） | 下游 TileLink A 完整 payload（含 param/corrupt）可能需要 | 留下（源码有存储但生成端口裁剪，是否为预期切点未确认） | 独立接口合同或设计 owner 确认裁剪预期；否则需父级/接口层额外观察路径或修复 | 父级 `frontend_bridge` / TileLink 接口 owner | 无法在本层证明 A.param/corrupt 的端到端透传；不得把裁剪当需求 |
| OBS-D-PASS | D 通道 opcode[3:0]、size[1:0]、source[4:0]、data[63:0] | 每级队列 80 bit payload 的可见子集（其中输入侧部分字段被绑 0） | `auto_in_d_bits_*` 可观察（opcode/size/source/data 透传） | 上游前端需要 D 通道响应 payload | opcode/size/source/data 可观察；被绑 0 字段见下 | 取得独立接口合同后核对 | 本层（ICacheCtrlBuffer） | 可证明被驱动字段的顺序/保持/传递 |
| OBS-D-ZERO | D.param[1:0]、sink、denied、corrupt | 内部 80 bit 中 param 2 + sink 1 + denied 1 + corrupt 1；输入侧均绑 0（ICacheCtrlBuffer.sv:115,118-119,121） | `auto_in_d_bits_param/sink/denied/corrupt` 存在但恒 0 | 上游前端/一致性协议可能需要真实 denied/corrupt 等语义 | 留下（输入端口无源字段，绑定常量；是否为预期切点未确认） | 独立接口合同确认；若需真实值须由设计 owner 提供端口或父级承接 | 父级 `frontend_bridge` / 设计 owner | 只能检查输出恒 0 的结构性事实；无法证明非零语义，不把绑 0 当功能通过 |
| OBS-RESET | 异步复位行为：指针/maybe_full 清零与在途条目终态 | 状态 bit 不在顶层端口暴露，RAM 无复位 | 复位后 `out/in valid` 与 `enq_ready` 可观察；在途 payload 是否再现可通过后续流量间接观察 | 系统复位协议需要明确取消边界 | 留下（复位合同未独立提供） | 独立复位/协议合同确认生效沿与取消语义 | 设计 owner / 协议 owner | 不虚构同步复位或清空 RAM 义务；取消行为仅列为 open |
| OBS-INDEP | A/D 通道独立背压与独立性 | 两方向各自独立两级状态 | 通过两侧 ready/valid 组合可观察 | 上层需要两方向互不阻塞 | 可观察，按属性检查 | 无（若合同另有共享仲裁需要则另行说明） | 本层 | 可证明 A/D 无共享状态导致的互相阻塞 |

### 检查点设计说明

以下检查点均为待实现方案，不是已执行或已通过（checked）的结论：

- **采样相位**：所有握手判断以时钟上升沿前的稳定值为准，`valid && ready` 同时为 1 记为一次接受/交付；A 输入侧为 `auto_in_a_*`、A 输出侧为 `auto_out_a_*`；D 输入侧为 `auto_out_d_*`、D 输出侧为 `auto_in_d_*`。异步复位单独在复位期间与释放后采样。
- **观察字段**：A 导出字段 `opcode[3:0]`、`size[1:0]`、`source[4:0]`、`address[29:0]`、`mask[7:0]`、`data[63:0]`（共 113 bit）；D 导出字段 `opcode[3:0]`、`size[1:0]`、`source[4:0]`、`data[63:0]`（共 75 bit），以及恒零位 `param[1:0]`、`sink`、`denied`、`corrupt`。A 的 `param`/`corrupt` 无导出端口，保持 open。
- **独立比较器**：期望来自仅按已记录输入握手历史推进的软件 FIFO 参考模型（容量 4、两级 2 深、无组合直通），不读取 DUT 内部状态或端口反推答案；逐身份比较字段，并按阶段 3.2 定义的合法前态注入。
- **完成义务**：每个已接受条目必须恰好交付一次并在有限观察窗口内结清；最后一条交付后无额外响应；背压期间无覆盖/丢失；单侧活动不得造成另一侧副作用。
- **未决范围**：REQ-RESET 的复位沿与在途取消、REQ-FIELD-A-CROP 的端到端透传、REQ-FIELD-D-ZERO 的绑零是否为预期切点，以及合法输入域（O-4）和 `BufferParams.default` 参数值（O-1）均保持 open；对应检查点只记录观察，不判 PASS。

### 规格复核记录

- **核对范围**：`ICacheCtrlBuffer/design__icache_ctrl_buffer.md`、`ICacheCtrlBuffer/verification__icache_ctrl_buffer.md`（均为带 TODO 草稿，仅身份/状态信息）、`ICacheCtrlBuffer/ICacheCtrlBuffer.sv`、`Queue2_TLBundleA_9.sv`、`Queue2_TLBundleD_10.sv`、`ram_2x117.sv`、`ram_2x80.sv`、`MemBlock.scala:305-315`、`filelist.f`、`ut_project/results/input_inventory.json`，以及本文件 5 个 behavior_groups、16 条 requirements、16 个 checkpoints。
- **一致性与修正**：逐条对照 RTL 语义与引用行号，确认 5 个行为族覆盖全部 16 条要求且无遗漏归类；每条要求恰有一个对应 checkpoint；核对来源行号落在对应 RTL 结构上。本轮修正包括：补齐责任矩阵的 ID/来源/上下游/关联要求与未分类来源留项；新增 REQ-A-SIMUL/REQ-D-SIMUL 及 C-A-SIMUL/C-D-SIMUL；CAPACITY 精确为 4 项；ORDER 补充最小 2 周期延迟；NO-BYPASS 补充输出 valid 不依赖同拍对侧 ready；修正 A 导出位宽 108→113 bit；细化 16 个检查点的合法刺激、采样相位、比较字段与完成义务。
- **逐行映射**：本次输入盘点 `documents` 为空且文档均为 TODO 草稿，不生成 `ICacheCtrlBuffer-line-map.md`，不补造逐行映射；来源以 RTL 文件与行号记录。
- **未确认项**：O-1（独立行为合同/`BufferParams.default` 参数值）、O-2（字段裁剪切点）、O-3（复位语义与在途取消）、O-4（合法输入域/TileLink 协议）、O-5（版本基线）、O-6（验收口径）。全部行为要求保持 inferred/open，不写 confirmed；本阶段不声称任何场景已执行或通过。

```yaml
kind: design
dut: ICacheCtrlBuffer
behavior_groups:
  - id: G-A-BUFFER
    behavior: A 通道请求经两级 2 深 FIFO 从 in.a 接受并按 FIFO 顺序从 out.a 交付，含容量、背压、字段保真与无组合直通边界
    source: ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L108; ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L75-L147
    responsibility: 本层 ICacheCtrlBuffer 的 A 通道缓冲；TileLink 事务配对/仲裁/一致性归父级 frontend_bridge 与上下游节点，不在本层范围
    requirements: [REQ-A-ORDER, REQ-A-CAPACITY, REQ-A-BACKPRESSURE, REQ-A-FIELDS, REQ-A-NO-BYPASS, REQ-A-SIMUL]
  - id: G-D-BUFFER
    behavior: D 通道响应经两级 2 深 FIFO 从 out.d 接受并按 FIFO 顺序从 in.d 交付，含容量、背压、绑零字段边界与无组合直通
    source: ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L109-L156; ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L75-L147
    responsibility: 本层 ICacheCtrlBuffer 的 D 通道缓冲；上游消费与一致性语义由父级与下游 TileLink 节点承接，不在本层范围
    requirements: [REQ-D-ORDER, REQ-D-CAPACITY, REQ-D-BACKPRESSURE, REQ-D-FIELDS, REQ-D-NO-BYPASS, REQ-D-SIMUL]
  - id: G-RESET
    behavior: 异步高有效复位清除每级队列指针与 maybe_full 使队列为空，在途条目是否取消及 RAM 未初始化可见性待合同确认
    source: ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L80-L94; ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L80-L94; ICacheCtrlBuffer/ram_2x117.sv#L71-L75; ICacheCtrlBuffer/ram_2x80.sv#L71-L75
    responsibility: 本层 ICacheCtrlBuffer 复位响应；复位合同与系统取消边界由设计 owner/协议 owner 确认
    requirements: [REQ-RESET]
  - id: G-INDEPENDENCE
    behavior: A 通道与 D 通道使用彼此独立的两级队列实例，无共享缓冲状态，单侧活动或背压不阻塞另一侧
    source: ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L156
    responsibility: 本层 ICacheCtrlBuffer 两方向独立缓冲；跨通道事务协作归父级 frontend_bridge
    requirements: [REQ-INDEPENDENCE]
  - id: G-FIELD-BOUNDARY
    behavior: A/D 导出端口的字段裁剪与常量绑线边界及其未证明范围
    source: ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L101-L107,L115,L118-L121
    responsibility: 本层仅验证可观察字段；裁剪是否为预期接口合同由设计 owner 与 TileLink 接口 owner 承接
    requirements: [REQ-FIELD-A-CROP, REQ-FIELD-D-ZERO]
requirements:
  - id: REQ-A-ORDER
    statement: "在合法复位后与正常输入前提下，每个于 auto_in_a_valid 且 auto_in_a_ready 同时为 1 的时钟上升沿被接受的 A 通道请求，按接受先后顺序从 auto_out_a_valid/auto_out_a_ready 握手交付且恰好交付一次；不丢失、不重复、不乱序，除缓冲投射外不改变其余未被声明裁剪的字段。"
    precondition: "时钟运行且无复位；上游在 valid 拉高期间保持 payload 直到握手（TileLink 合法 producer 假设，当前为 open）；DUT 按不透明 payload 接受任意 opcode/source/address/mask 取值。"
    observation: "在 auto_in_a_* 与 auto_out_a_* 端口分别记录每次 valid&&ready 上升沿的 payload 快照，并与独立 FIFO 参考模型逐身份比对。"
    timing: "两级 2 深 FIFO 串联且无组合直通：接受沿写入第一级，最早经下一级捕获沿后 auto_out_a_valid 才可见，最小接受沿到输出握手沿为 2 个时钟周期；仅在 auto_out_a_valid&&auto_out_a_ready 的上升沿消费；允许任意背压等待。"
    source: "ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L108; ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L75-L93,L138-L147"
    basis: inferred
    next_action: "向设计 owner/用户索取本地独立 TileLink Buffer 行为合同并确认；确认前本要求仅作为 RTL 推断候选 oracle"
  - id: REQ-A-CAPACITY
    statement: "A 通道每级队列深度为 2、两级串联总容量为 4 个条目；某级满时其 io_enq_ready 为 0 且不接受新条目；空时 io_enq_ready 为 1，io_deq_valid 为 0。"
    precondition: "时钟运行且无复位；以合法握手序列注入和消费条目。"
    observation: "观察 auto_in_a_ready 与 auto_out_a_valid 的时序，以及连续接受条目数与后续交付条目数。"
    timing: "满/空由当前已寄存的 1 位读写指针与 maybe_full 组合决定并在上升沿后更新；容量边界在时域上逐拍检查。"
    source: "ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L72-L93,L138-L139; ICacheCtrlBuffer/ram_2x117.sv#L71"
    basis: inferred
    next_action: "取得独立规格确认 BufferParams.default 的实际大小与期望容量后复核对容量要求"
  - id: REQ-A-BACKPRESSURE
    statement: "当 auto_out_a_ready 为 0 且队列非空时，auto_out_a_valid 必须保持为 1 且输出 payload 保持稳定直到下游就绪握手；背压解除后按原顺序继续交付；背压期间上游接受以队列实际空闲容量为界，不丢失或覆盖未消费条目。"
    precondition: "时钟运行且无复位；存在未消费 A 条目，下游可任意拉低 ready。"
    observation: "在连续周期采样 auto_out_a_valid、auto_out_a_ready 与全部输出字段，检查稳定性和后续交付顺序。"
    timing: "valid 直接由寄存状态 ~empty 导出；payload 由读指针组合读取，指针仅在握手沿推进；保持义务在每次 out 未握手周期生效。"
    source: "ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L75-L93,L138-L147; ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L85-L108"
    basis: inferred
    next_action: "结合独立 TileLink 合同确认下游 ready 允许模式与背压协议要求"
  - id: REQ-A-FIELDS
    statement: "A 通道中导出端口存在的字段（opcode、size、source、address、mask、data）必须从接受到交付逐项保持原值；两队列均按 117 bit 完整存储包含 param 与 corrupt 在内的字段（内部 param/corrupt 不可从顶层端口观测，见 REQ-FIELD-A-CROP）。"
    precondition: "合法 A 请求负载由输入端口驱动，输入侧无字段裁剪。"
    observation: "比较 auto_out_a_bits_opcode/size/source/address/mask/data 与独立输入历史中对应字段。"
    timing: "在每个 auto_out_a_valid&&auto_out_a_ready 上升沿比较该次交付的字段。"
    source: "ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L108; ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L120-L147"
    basis: inferred
    next_action: "取得独立接口合同核对字段映射顺序与期望透传范围"
  - id: REQ-A-NO-BYPASS
    statement: "A 通道不存在从输入端口到输出 valid 或 ready 的组合直通，且输出 valid 不依赖同拍下游 ready：空队列时同拍入队不会产生同拍 deq_valid；满队列时即使同拍下游 deq_ready 为 1，io_enq_ready 仍为 0，不接受同拍入队。"
    precondition: "时钟运行且无复位；分别构造空队列单拍入队与满队列同时请求出队入队的合法边界。"
    observation: "检查入队后下一拍之前 out_valid 的相位，以及满时 auto_in_a_ready 与 auto_out_a_ready 同拍的组合关系。"
    timing: "ready/valid 仅由已寄存的 full/empty 状态决定，不依赖同拍 io_deq_ready。"
    source: "ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L75-L93,L138-L139"
    basis: inferred
    next_action: "与独立 Buffer 合同确认是否允许满时同拍出队再入队及最小延迟定义"
  - id: REQ-A-SIMUL
    statement: "当 A 通道两级队列均未满且下游 auto_out_a_ready 为 1、输出级非空时，DUT 可在同一时钟上升沿同时接受一个新 A 请求并交付一个最早条目，不插入额外空拍；同拍入出队不丢失、不重复、不覆盖，接受顺序保持。"
    precondition: "时钟运行且无复位；两级队列均未满（每级最多 1 项），输出级非空（auto_out_a_valid=1），上游提供合法新请求，下游 auto_out_a_ready=1。"
    observation: "在同一上升沿同时采样 auto_in_a_valid/auto_in_a_ready 与 auto_out_a_valid/auto_out_a_ready 及两端 payload，并跟踪下一拍剩余条目。"
    timing: "同一上升沿按 do_enq 与 do_deq 同时更新两级指针；do_enq 与 do_deq 相等时 maybe_full 保持不变，队列占用总数不变；稳态可达每拍 1 项接受与 1 项交付。"
    source: "ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L75-L93,L138-L147; ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L108"
    basis: inferred
    next_action: "向设计 owner/用户确认 Buffer 合同对同拍入出队与吞吐的定义；确认前作为 RTL 推断候选"
  - id: REQ-D-ORDER
    statement: "在合法复位后与正常输入前提下，每个于 auto_out_d_valid 且 auto_out_d_ready 同时为 1 的时钟上升沿被接受的 D 通道响应，按接受先后顺序从 auto_in_d_valid/auto_in_d_ready 握手交付且恰好交付一次；不丢失、不重复、不乱序。"
    precondition: "时钟运行且无复位；下游生产者（经 auto_out_d_*）在 valid 拉高期间保持 payload 直到握手（TileLink 合法 producer 假设，当前为 open）；DUT 按不透明 payload 接受任意 opcode/size/source/data 取值。"
    observation: "在 auto_out_d_* 与 auto_in_d_* 端口分别记录每次 valid&&ready 上升沿的 payload 快照，并与独立 FIFO 参考模型逐身份比对。"
    timing: "两级 2 深 FIFO 串联且无组合直通：接受沿写入第一级，最早经下一级捕获沿后 auto_in_d_valid 才可见，最小接受沿到输出握手沿为 2 个时钟周期；仅在 auto_in_d_valid&&auto_in_d_ready 的上升沿消费；允许任意背压等待。"
    source: "ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L109-L156; ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L75-L93,L138-L147"
    basis: inferred
    next_action: "向设计 owner/用户索取本地独立 TileLink Buffer 行为合同并确认；确认前本要求仅作为 RTL 推断候选 oracle"
  - id: REQ-D-CAPACITY
    statement: "D 通道每级队列深度为 2、两级串联总容量为 4 个条目；某级满时其 io_enq_ready 为 0 且不接受新条目；空时 io_enq_ready 为 1，io_deq_valid 为 0。"
    precondition: "时钟运行且无复位；以合法握手序列注入和消费响应。"
    observation: "观察 auto_out_d_ready 与 auto_in_d_valid 的时序，以及连续接受条目数与后续交付条目数。"
    timing: "满/空由当前已寄存的 1 位读写指针与 maybe_full 组合决定并在上升沿后更新。"
    source: "ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L72-L93,L138-L139; ICacheCtrlBuffer/ram_2x80.sv#L71"
    basis: inferred
    next_action: "取得独立规格确认 BufferParams.default 的实际大小与期望容量后复核对容量要求"
  - id: REQ-D-BACKPRESSURE
    statement: "当 auto_in_d_ready 为 0 且队列非空时，auto_in_d_valid 必须保持为 1 且输出 payload 保持稳定直到上游侧就绪握手；背压解除后按原顺序继续交付；背压期间 auto_out_d_ready 以队列实际空闲容量为界，不丢失或覆盖未消费条目。"
    precondition: "时钟运行且无复位；存在未消费 D 条目，上游侧可任意拉低 in.d_ready。"
    observation: "在连续周期采样 auto_in_d_valid、auto_in_d_ready 与全部输出字段，检查稳定性和后续交付顺序。"
    timing: "valid 直接由寄存状态 ~empty 导出；payload 由读指针组合读取，指针仅在握手沿推进；保持义务在每次输出侧（auto_in_d）未握手周期生效。"
    source: "ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L75-L93,L138-L147; ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L133-L156"
    basis: inferred
    next_action: "结合独立 TileLink 合同确认 ready 允许模式与背压协议要求"
  - id: REQ-D-FIELDS
    statement: "D 通道中导出端口存在的字段（opcode、size、source、data）必须从接受到交付逐项保持原值（恒零位 param/sink/denied/corrupt 见 REQ-FIELD-D-ZERO）。"
    precondition: "合法 D 响应负载由 auto_out_d_bits_* 驱动，输入侧仅提供 opcode/size/source/data。"
    observation: "比较 auto_in_d_bits_opcode/size/source/data 与独立输入历史中对应字段。"
    timing: "在每个 auto_in_d_valid&&auto_in_d_ready 上升沿比较该次交付的字段。"
    source: "ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L109-L156; ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L120-L147"
    basis: inferred
    next_action: "取得独立接口合同核对字段映射顺序与期望透传范围"
  - id: REQ-D-NO-BYPASS
    statement: "D 通道不存在从输入端口到输出 valid 或 ready 的组合直通，且输出 valid 不依赖同拍上游 ready：空队列时同拍入队不会产生同拍 deq_valid；满队列时即使同拍上游 in.d_ready 为 1，auto_out_d_ready 仍为 0，不接受同拍入队。"
    precondition: "时钟运行且无复位；分别构造空队列单拍入队与满队列同时请求出队入队的合法边界。"
    observation: "检查入队后下一拍之前 in.d_valid 的相位，以及满时 auto_out_d_ready 与 auto_in_d_ready 同拍的组合关系。"
    timing: "ready/valid 仅由已寄存的 full/empty 状态决定，不依赖同拍 io_deq_ready。"
    source: "ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L75-L93,L138-L139"
    basis: inferred
    next_action: "与独立 Buffer 合同确认是否允许满时同拍出队再入队及最小延迟定义"
  - id: REQ-D-SIMUL
    statement: "当 D 通道两级队列均未满且上游 auto_in_d_ready 为 1、输出级非空时，DUT 可在同一时钟上升沿同时接受一个新 D 响应并交付一个最早条目，不插入额外空拍；同拍入出队不丢失、不重复、不覆盖，接受顺序保持。"
    precondition: "时钟运行且无复位；两级队列均未满（每级最多 1 项），输出级非空（auto_in_d_valid=1），下游提供合法新响应，上游 auto_in_d_ready=1。"
    observation: "在同一上升沿同时采样 auto_out_d_valid/auto_out_d_ready 与 auto_in_d_valid/auto_in_d_ready 及两端 payload，并跟踪下一拍剩余条目。"
    timing: "同一上升沿按 do_enq 与 do_deq 同时更新两级指针；do_enq 与 do_deq 相等时 maybe_full 保持不变，队列占用总数不变；稳态可达每拍 1 项接受与 1 项交付。"
    source: "ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L75-L93,L138-L147; ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L109-L156"
    basis: inferred
    next_action: "向设计 owner/用户确认 Buffer 合同对同拍入出队与吞吐的定义；确认前作为 RTL 推断候选"
  - id: REQ-RESET
    statement: "异步高有效 reset 有效期间及释放后，每级队列的指针与 maybe_full 被清零，队列表现为空（deq_valid=0、enq_ready=1）；在途条目是否取消、部分写入条目的终态及 RAM 未初始化内容的可见性尚无独立合同确认。"
    precondition: "时钟运行；可包含在途条目或空队列状态；reset 异步断言并释放。"
    observation: "在 reset 期间与释放后观察 auto_in_a_ready、auto_out_a_valid、auto_out_d_ready、auto_in_d_valid，并跟踪复位后新注入条目的交付；在途条目是否出现需按合同确认后比较。"
    timing: "复位为异步高有效敏感沿（always @(posedge clock or posedge reset)）；生效与释放后的准入拍边界待合同确认。"
    source: "ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L80-L94; ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L80-L94; ICacheCtrlBuffer/ram_2x117.sv#L71-L75; ICacheCtrlBuffer/ram_2x80.sv#L71-L75"
    basis: open
    next_action: "请设计 owner/协议 owner 确认复位生效沿、释放后准入规则与在途条目取消语义；确认前不得把队列清空现象当作正确性证明"
  - id: REQ-INDEPENDENCE
    statement: "A 通道与 D 通道各自使用独立实例与状态：一侧持续背压、满队列或进行入出队活动时，另一侧的接受、交付与顺序不受影响。"
    precondition: "时钟运行且无复位；两侧独立合法驱动。"
    observation: "在一侧保持背压或满/空边界操作时，同时检查另一侧 valid/ready 与 payload 的独立进展。"
    timing: "两侧状态仅由各自时钟沿更新，无跨通道组合或寄存耦合。"
    source: "ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L156"
    basis: inferred
    next_action: "与独立接口合同确认是否存在未导出的跨通道依赖"
  - id: REQ-FIELD-A-CROP
    statement: "A 通道输入的 param[2:0] 与 corrupt 位被两级队列完整存储但在导出端口 auto_out_a_bits_* 中不可观察；是否为预期接口裁剪尚未确认。"
    precondition: "任何合法 A 请求；当前端口形状固定。"
    observation: "导出端口不含对应位，只能观察其余字段；内部字段不可从顶层端口直接观测。"
    timing: "不适用（无可用输出观察端口）。"
    source: "ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L101,L107; ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L129-L136,L141,L147"
    basis: open
    next_action: "请设计 owner 确认 A.param/corrupt 丢弃是否为预期切点并提供接口合同；未确认前该字段端到端透传保持未证明"
  - id: REQ-FIELD-D-ZERO
    statement: "D 通道输入侧不存在 param、sink、denied、corrupt 字段，生成 RTL 将对应存储位分别绑定常量 0（param=2'h0、sink=0、denied=0、corrupt=0），故 auto_in_d 输出这些位恒为 0；是否为预期接口裁剪尚未确认。"
    precondition: "任何合法 D 响应；当前端口形状固定。"
    observation: "可观察 auto_in_d_bits_param/sink/denied/corrupt 恒为 0；无法以输入驱动非零值。"
    timing: "绑 0 为组合常量，不随握手或数据变化。"
    source: "ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L115,L118-L119,L121; ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L140-L147"
    basis: open
    next_action: "请设计 owner 确认 D 侧常量绑零是否为预期切点；若上游需要 denied/corrupt 等语义则须由设计 owner 承接修复"
checkpoints:
  - id: C-A-ORDER
    requirement: REQ-A-ORDER
    stimulus: "复位释放后在合法 A 握手序列下注入若干互不相同 payload（opcode/size/source/address/mask/data 取不同值，param/corrupt 可任意），覆盖连续接受、下游 auto_out_a_ready 随机背压后恢复与排空；上游 valid 拉高时保持 payload 直至握手。"
    observation: "在 auto_in_a_valid&&auto_in_a_ready 的每个上升沿记录输入 payload 身份（至少 data/source/address 唯一）与接受序号；在 auto_out_a_valid&&auto_out_a_ready 的每个上升沿采样 auto_out_a_bits_opcode/size/source/address/mask/data 及输出序号；所有判断使用上升沿前稳定采样值。"
    comparison: "以独立输入 FIFO 参考模型（仅由已记录输入握手历史推进，不读取 DUT 状态）按接受顺序逐身份比较每次输出握手；比较字段为 opcode/size/source/address/mask/data；完成后核对全部已接受条目恰好交付一次、无丢失/重复/乱序、最后一条交付后有限窗口内无额外响应，且其他通道无副作用。"
  - id: C-A-CAPACITY
    requirement: REQ-A-CAPACITY
    stimulus: "复位释放后下游保持 auto_out_a_ready=0，连续多拍以合法握手向 A 通道注入互不相同条目直到 auto_in_a_ready=0，再拉高 auto_out_a_ready 排空。"
    observation: "逐拍记录 auto_in_a_ready、auto_in_a_valid 与 auto_out_a_valid；统计 auto_in_a_valid&&auto_in_a_ready 的接受次数与 auto_out_a_valid&&auto_out_a_ready 的交付次数，并检查空队列时 auto_out_a_valid=0。"
    comparison: "独立 FIFO 模型容量为 4（2 级×2 深）；检查背压下恰接受 4 项后 auto_in_a_ready=0 且第 5 项不被接受，释放下游后逐项交付且 ready 恢复为 1；排空后核对已接受 4 项全部结清、无额外响应。"
  - id: C-A-BACKPRESSURE
    requirement: REQ-A-BACKPRESSURE
    stimulus: "复位释放后在 A 队列非空（含 1 项与多项）时拉低 auto_out_a_ready 持续若干拍后再释放，期间可继续尝试注入；保持上游合法 valid/payload。"
    observation: "在每个未握手周期（auto_out_a_valid=1 且 auto_out_a_ready=0）采样 auto_out_a_valid 与 auto_out_a_bits_opcode/size/source/address/mask/data；记录释放后每次输出握手序列及背压期间 auto_in_a_ready 的接受情况。"
    comparison: "独立模型检查：背压期间 auto_out_a_valid 保持 1 且输出 payload 逐位稳定（不随输入新条目变化），未消费条目不被覆盖；释放后按接受顺序逐项交付，不丢不重；背压期间接受的条目数不超过空闲容量；完成后所有已接受条目结清、无额外响应。"
  - id: C-A-FIELDS
    requirement: REQ-A-FIELDS
    stimulus: "复位释放后注入多条 A 请求，逐条覆盖 opcode/size/source/address/mask/data 的 0、全 1 及不同位模式，使每条可唯一识别。"
    observation: "在 auto_out_a_valid&&auto_out_a_ready 的每个上升沿采样 auto_out_a_bits_opcode/size/source/address/mask/data 全部导出字段；在 auto_in_a 握手沿记录对应输入字段作为独立历史。"
    comparison: "与独立输入历史按接受顺序逐字段（opcode/size/source/address/mask/data，位宽 4/2/5/30/8/64）比较，要求逐位相等；核对每条恰好交付一次、无额外响应。"
  - id: C-A-NO-BYPASS
    requirement: REQ-A-NO-BYPASS
    stimulus: "复位释放后分两段：空队列单拍向 A 注入 1 项并保持 auto_out_a_ready=1，观察同拍与后续拍输出；随后在背压下填满 4 项，再令 auto_out_a_ready=1 并在同拍请求新入队，观察 auto_in_a_ready 与输出相位。"
    observation: "在同一上升沿（上升沿前采样）同时记录 auto_in_a_valid/ready、auto_out_a_valid/ready 及 payload；检查空队列入队沿的 auto_out_a_valid 必须为 0，以及满队列出队沿 auto_in_a_ready 必须为 0；检查入队后有效输出出现的拍相位。"
    comparison: "独立模型（2 级×2 深且无组合直通）核对：空队列入队沿不同拍出现 out_valid；满队列同拍 ready=1 时 enq_ready 仍为 0、仅下一拍释放容量；输出 valid 不依赖同拍 auto_out_a_ready；无丢失/重复且完成后结清。"
  - id: C-A-SIMUL
    requirement: REQ-A-SIMUL
    stimulus: "复位释放后注入 A 条目使两级队列处于非满状态（覆盖总 1 项与两级各 1 项），在 auto_out_a_ready=1 时同拍保持 auto_in_a_valid=1 并持续多拍注入互不相同条目。"
    observation: "在同一上升沿同时检查 auto_in_a_valid&&auto_in_a_ready 与 auto_out_a_valid&&auto_out_a_ready 及两端 payload，并记录每拍接受/交付序号与下一拍剩余条目。"
    comparison: "独立 FIFO 模型核对：同拍接受新请求并交付最早条目，不丢不重不乱序；连续拍保持 1 项/拍接受与交付，无额外空拍；排空后全部已接受条目结清、无额外响应。"
  - id: C-D-ORDER
    requirement: REQ-D-ORDER
    stimulus: "复位释放后在合法 D 握手序列下注入若干互不相同 payload（opcode/size/source/data 取不同值），覆盖连续接受、上游 auto_in_d_ready 随机背压后恢复与排空；下游 valid 拉高时保持 payload 直至握手。"
    observation: "在 auto_out_d_valid&&auto_out_d_ready 的每个上升沿记录输入 payload 身份与接受序号；在 auto_in_d_valid&&auto_in_d_ready 的每个上升沿采样 auto_in_d_bits_opcode/size/source/data 及输出序号；所有判断使用上升沿前稳定采样值。"
    comparison: "以独立输入 FIFO 参考模型（仅由已记录输入握手历史推进，不读取 DUT 状态）按接受顺序逐身份比较每次输出握手；比较字段为 opcode/size/source/data；完成后核对全部已接受条目恰好交付一次、无丢失/重复/乱序、最后一条交付后有限窗口内无额外响应，且其他通道无副作用。"
  - id: C-D-CAPACITY
    requirement: REQ-D-CAPACITY
    stimulus: "复位释放后上游保持 auto_in_d_ready=0，连续多拍以合法握手向 D 通道注入互不相同响应直到 auto_out_d_ready=0，再拉高 auto_in_d_ready 排空。"
    observation: "逐拍记录 auto_out_d_ready、auto_out_d_valid 与 auto_in_d_valid；统计 auto_out_d_valid&&auto_out_d_ready 的接受次数与 auto_in_d_valid&&auto_in_d_ready 的交付次数，并检查空队列时 auto_in_d_valid=0。"
    comparison: "独立 FIFO 模型容量为 4（2 级×2 深）；检查背压下恰接受 4 项后 auto_out_d_ready=0 且第 5 项不被接受，释放上游后逐项交付且 ready 恢复为 1；排空后核对已接受 4 项全部结清、无额外响应。"
  - id: C-D-BACKPRESSURE
    requirement: REQ-D-BACKPRESSURE
    stimulus: "复位释放后在 D 队列非空（含 1 项与多项）时拉低 auto_in_d_ready 持续若干拍后再释放，期间可继续尝试注入；保持下游合法 valid/payload。"
    observation: "在每个未握手周期（auto_in_d_valid=1 且 auto_in_d_ready=0）采样 auto_in_d_valid 与 auto_in_d_bits_opcode/size/source/data（以及恒零字段）；记录释放后每次输出握手序列及背压期间 auto_out_d_ready 的接受情况。"
    comparison: "独立模型检查：背压期间 auto_in_d_valid 保持 1 且输出 payload 逐位稳定（不随输入新响应变化），未消费条目不被覆盖；释放后按接受顺序逐项交付，不丢不重；背压期间接受的条目数不超过空闲容量；完成后所有已接受条目结清、无额外响应。"
  - id: C-D-FIELDS
    requirement: REQ-D-FIELDS
    stimulus: "复位释放后注入多条 D 响应，逐条覆盖 opcode/size/source/data 的 0、全 1 及不同位模式，使每条可唯一识别。"
    observation: "在 auto_in_d_valid&&auto_in_d_ready 的每个上升沿采样 auto_in_d_bits_opcode/size/source/data 全部导出字段；在 auto_out_d 握手沿记录对应输入字段作为独立历史。"
    comparison: "与独立输入历史按接受顺序逐字段（opcode/size/source/data，位宽 4/2/5/64）比较，要求逐位相等；核对每条恰好交付一次、无额外响应。"
  - id: C-D-NO-BYPASS
    requirement: REQ-D-NO-BYPASS
    stimulus: "复位释放后分两段：空队列单拍向 D 注入 1 项并保持 auto_in_d_ready=1，观察同拍与后续拍输出；随后在背压下填满 4 项，再令 auto_in_d_ready=1 并在同拍请求新入队，观察 auto_out_d_ready 与输出相位。"
    observation: "在同一上升沿（上升沿前采样）同时记录 auto_out_d_valid/ready、auto_in_d_valid/ready 及 payload；检查空队列入队沿的 auto_in_d_valid 必须为 0，以及满队列出队沿 auto_out_d_ready 必须为 0；检查入队后有效输出出现的拍相位。"
    comparison: "独立模型（2 级×2 深且无组合直通）核对：空队列入队沿不同拍出现 valid；满队列同拍 ready=1 时 enq_ready 仍为 0、仅下一拍释放容量；输出 valid 不依赖同拍 auto_in_d_ready；无丢失/重复且完成后结清。"
  - id: C-D-SIMUL
    requirement: REQ-D-SIMUL
    stimulus: "复位释放后注入 D 响应使两级队列处于非满状态（覆盖总 1 项与两级各 1 项），在 auto_in_d_ready=1 时同拍保持 auto_out_d_valid=1 并持续多拍注入互不相同响应。"
    observation: "在同一上升沿同时检查 auto_out_d_valid&&auto_out_d_ready 与 auto_in_d_valid&&auto_in_d_ready 及两端 payload，并记录每拍接受/交付序号与下一拍剩余条目。"
    comparison: "独立 FIFO 模型核对：同拍接受新响应并交付最早条目，不丢不重不乱序；连续拍保持 1 项/拍接受与交付，无额外空拍；排空后全部已接受条目结清、无额外响应。"
  - id: C-RESET
    requirement: REQ-RESET
    stimulus: "分别在空队列与有在途条目（A/D 各若干项）状态下异步断言并释放 reset（含非时钟沿断言），随后注入新条目并尝试消费。"
    observation: "在 reset 有效期间与释放后逐拍采样 auto_in_a_ready、auto_out_a_valid、auto_out_d_ready、auto_in_d_valid；记录复位前已接受条目身份与复位后新条目身份，检查旧条目是否在后续输出出现。"
    comparison: "可观察部分核对：复位期间与释放后队列表现为空（A in_ready=1、out_valid=0；D out_ready=1、in_valid=0）且可重新接受并交付新条目；在途条目终态与释放后准入拍边界待独立合同确认，当前仅记录观察，不判 PASS、不把清空现象当正确性证明。"
  - id: C-INDEPENDENCE
    requirement: REQ-INDEPENDENCE
    stimulus: "复位释放后一侧（A 或 D）保持持续背压或满队列，同时另一侧注入并消费若干互不相同条目；两侧分别覆盖 A 背压/D 活动与 D 背压/A 活动。"
    observation: "在每拍同时采样两侧 valid/ready 与握手 payload 快照，记录两侧接受/交付序号与时间。"
    comparison: "独立模型分别核对两侧：受测侧背压/满队列不改变另一侧的接受、交付、顺序与完成时间（无额外阻塞）；两侧各自条目全部结清、无额外响应、互不覆盖。"
  - id: C-FIELD-A-CROP
    requirement: REQ-FIELD-A-CROP
    stimulus: "复位释放后注入携带非零 param[2:0] 与 corrupt=1 的 A 请求，并让其完成 A 通道握手交付。"
    observation: "导出端口 auto_out_a_bits_* 无 param/corrupt 位，只能观察其余字段（opcode/size/source/address/mask/data）；记录无法从顶层观察内部 117 bit 中 param/corrupt 的存储与透传。"
    comparison: "无独立可观察判据，不伪造 PASS；在取得独立接口合同或合法观察路径前保持未证明（open），其余字段行为归 C-A-FIELDS。"
  - id: C-FIELD-D-ZERO
    requirement: REQ-FIELD-D-ZERO
    stimulus: "复位释放后完成若干合法 D 响应握手，覆盖不同 opcode/size/source/data 取值。"
    observation: "在每个 auto_in_d_valid&&auto_in_d_ready 上升沿采样 auto_in_d_bits_param/sink/denied/corrupt。"
    comparison: "记录这些位恒为 0 的结构事实（与输入无源字段一致）；裁剪是否预期待独立合同确认，不将绑 0 计为功能透传通过，保持 open。"
```
