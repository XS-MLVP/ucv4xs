
# Uncache 设计规格

## 范围、身份与来源

本次验证对象是 XiangShan DCache 子模块 **Uncache**（逻辑身份 `dcache/uncache`），生成顶层模块为 `Uncache`，对应源码 `Uncache/Uncache.scala:204`（`UncacheImp`）与生成 RTL `Uncache/Uncache.sv`、`Uncache/skidBufferConnect_1.sv`。实例样本为 `XSTop.core_with_l2.core.memBlock.inner_uncache`。

| 项目 | 当前值 | 依据状态 |
|---|---|---|
| DUT / 顶层 | Uncache / `Uncache` | confirmed：`Uncache/design__uncache.md#切分与硬件绑定` |
| 逻辑身份 | `dcache/uncache` | confirmed：同上 |
| 源码位置 | `Uncache/Uncache.scala:204`（`UncacheImp`） | confirmed：同上 |
| 实例样本 | `XSTop.core_with_l2.core.memBlock.inner_uncache` | confirmed：同上 |
| 绑定样本 | `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen` | confirmed：同上 |
| 输入文件 | `Uncache/Uncache.scala`、`Uncache/Uncache.sv`、`Uncache/skidBufferConnect_1.sv`、`Uncache/filelist.f` | confirmed：`ut_project/results/input_inventory.json` 文件指纹 |
| 文档模式 | `derive`；现有 `Uncache/design__uncache.md`、`Uncache/verification__uncache.md` 为 TODO 草稿 | confirmed：`UTProject(action="inspect")` |

从生成 RTL 的端口与寄存器结构推断的实例参数（仅作候选，需独立规格确认）：

| 参数 | 生成 RTL 可观察值 | 依据状态 |
|---|---|---|
| UncacheBufferSize / 条目数 | 16（`entries_0..15`、`states_0..15`、source/id 4 bit） | inferred：`Uncache/Uncache.sv:226-434`、`Uncache/Uncache.sv:48-54` |
| XLEN / DataBytes | 64 bit / 8 byte；块地址按 8 字节（addr[47:3]）匹配 | inferred：`Uncache/Uncache.sv:53-58`、`Uncache/Uncache.sv:459` |
| 地址宽度 | paddr 48 bit，vaddr 50 bit | inferred：`Uncache/Uncache.sv:52-58` |
| LoadPipelineWidth | 3 个 forward 端口（`io_forward_0..2`） | inferred：`Uncache/Uncache.sv:88-201` |
| forward 宽度 | VDataBytes = 16 byte（128 bit），按 paddr 移位对齐 | inferred：`Uncache/Uncache.sv:4403-4504` |
| 请求/响应 id | 请求 mid 7 bit；sid/响应 id 4 bit 条目号 | inferred：`Uncache/Uncache.scala:383-391`、`Uncache/Uncache.sv:78-84` |
| 复位 | 顶层 `Uncache` 主时序块使用异步高有效复位（`posedge clock or posedge reset`）；条目 payload 寄存器不复位 | inferred：`Uncache/Uncache.sv:3458-3543` |

## 行为清单与责任边界

Uncache 位于 DCache 与 TileLink-UL 下游内存之间，接收 LSQ 发出的非缓存/MMIO 字请求，在 16 项缓冲中合并与排队，通过 TL client A/D 通道完成访存，并把结果返回 LSQ、把 store 数据前递到 load 流水线、报告 store 访问错误、配合 flush/uarch drain 与 WFI。

| 行为族 | 来源与依据状态 | 本层责任 | 上下游承接与未证明范围 |
|---|---|---|---|
| G-SCOPE 身份与范围 | `Uncache/design__uncache.md#切分与硬件绑定`（confirmed 部分） | 确认 DUT、顶层、绑定样本和输入指纹 | 参数与功能合同仍需独立资料确认 |
| G-BUFFER 请求接收、合并与分配 | `Uncache/Uncache.scala:258-391`（inferred） | 单条 skid 接收、16 项缓冲分配/合并、冲突拒绝、idResp 返回 | LSQ 请求合法性、保持与背压协议待上游合同确认 |
| G-ISSUE 请求发出与在途控制 | `Uncache/Uncache.scala:315-331,405-450`（inferred） | 选择可发送条目、生成 TL Get/Put A 通道、维护 inflight/waitSame/noPending | TL-UL 协议与下游 L2 接受/响应语义不属本层证明 |
| G-RESP 响应接收与返回 LSQ | `Uncache/Uncache.scala:467-503`（inferred） | 按 source 更新条目数据与错误标志、按序返回 LSQ、释放条目 | 数据内容正确性依赖下游内存合同；LSQ 响应消费待确认 |
| G-FLUSH 排空与 empty | `Uncache/Uncache.scala:244-264,369-373,510-512`（inferred） | flush/uarch drain 停止新输入、结清已接受请求、给出 empty | flush 与全局流水线/重定向的协作由父级负责；在途取消边界 open |
| G-FORWARD load 数据前递 | `Uncache/Uncache.scala:522-592`（inferred） | 检查 store 条目的 vaddr/paddr 匹配，合并并移位输出 16 字节 mask/data，报告 matchInvalid | loadunit 消费语义与 s1Kill/s2Resp 时序合同待确认 |
| G-WFI WFI 安全指示 | `Uncache/Uncache.scala:492`（inferred） | 在无未完成内存事务且 wfiReq 有效时寄存输出 wfiSafe | WFI 模块对 safe 的采样时机与时钟域由父级负责 |
| G-ERROR RERI 错误报告 | `Uncache/Uncache.scala:484-490`（inferred） | store 响应 denied/corrupt 时同拍输出对齐 paddr、severity、errorSource | RERI 消费者处理与全局错误优先级不属本层证明 |
| G-RESET 复位行为 | `Uncache/Uncache.sv:3458-3543`（open） | 复位后控制状态清零、条目有效位失效 | 在途事务取消语义与复位释放后时序未确认 |
| G-LEGAL 合法输入域 | `pending-producer-contract`（open） | 明确 LSQ/TL/forward 合法输入边界 | 缺少生产者合同；未确认前不得将域外行为判为 RTL 缺陷 |

### 主要接口、方向、位宽与握手

以下逐端口核对自 `Uncache/Uncache.sv:46-208`，并有 skid 子模块接口 `Uncache/skidBufferConnect_1.sv:46-71`。时钟与复位：`clock`（input, 1 bit）、`reset`（input, 1 bit，异步高有效）。所有时序器件随 `clock` 上升沿；仅 `states_*`、`uState`、`noPending_*`、`do_uarch_drain`、`io_wfi_wfiSafe_last_REG` 位于异步复位块（`Uncache/Uncache.sv:3458-3543`），其余寄存器（`entries_*`、`idResp` 输出寄存器、forward 流水寄存器、skid 数据缓冲）没有复位（`Uncache/Uncache.sv:2272-3252`、`Uncache/skidBufferConnect_1.sv:85-104`）。

| 接口/方向 | 端口与位宽（生成 RTL） | 握手/时序性质 |
|---|---|---|
| 时钟复位 | `clock`（in1）、`reset`（in1，异步高有效） | 见 Q-RESET；复位块外寄存器不被 reset 清零 |
| TL client A（输出） | `auto_client_out_a_ready`（in1）；`valid`（out1）、`opcode`（out[3:0]）、`size`（out[1:0]）、`source`（out[3:0]）、`address`（out[47:0]）、`user_memPageType_NC`（out1）、`user_memBackType_MM`（out1）、`mask`（out[7:0]）、`data`（out[63:0]） | 标准 valid/ready 握手；仅 `valid && ready` 记为发出请求 |
| TL client D（输入） | `auto_client_out_d_valid`（in1）、`source`（in[3:0]）、`denied`（in1）、`data`（in[63:0]）、`corrupt`（in1）；无 B/C/E 通道导出 | 无导出 `d_ready`：源码把 `d.ready` 固定为 1（`Uncache/Uncache.scala:469`），`valid` 每拍即视为接受；响应须单拍完成 |
| 控制 | `io_enableOutstanding`（in1）、`io_flush_valid`（in1）、`io_flush_empty`（out1） | 电平信号，无握手；`flush.empty` 为组合输出 |
| LSQ req（输入） | `io_lsq_req_ready`（out1）、`io_lsq_req_valid`（in1）、`cmd`（in[4:0]）、`addr`（in[47:0]）、`vaddr`（in[49:0]）、`data`（in[63:0]）、`mask`（in[7:0]）、`id`（in[6:0]）、`nc`（in1）、`memBackTypeMM`（in1） | 标准 valid/ready 握手，经 skid 进入 e0；`ready` 组合依赖 skid 占用与 `flush/drain` |
| LSQ idResp（输出） | `io_lsq_idResp_valid`（out1）、`mid`（out[6:0]）、`sid`（out[3:0]）、`is2lq`（out1） | 单拍寄存有效脉冲（`RegNext(e0_fire)`），无 ready 握手；生成 RTL 未导出 `nc`（源码 `Uncache/Uncache.scala:387-391` 有该字段） |
| LSQ resp（输出） | `io_lsq_resp_ready`（in1）、`io_lsq_resp_valid`（out1）、`data`（out[63:0]）、`id`（out[3:0]）、`is2lq`（out1）、`error`（out1）、`nderr`（out1） | 标准 valid/ready 握手；`valid` 与 bits 由 waitReturn 条目组合选出；未导出 `nc/miss/replay/tag_error` |
| forward 0..2（输入+输出） | 每路：`s0Req_valid`（in1）、`s0Req_vaddr`（in[49:0]）、`s1Req_paddr`（in[47:0]）、`s1Kill`（in1）、`s2Resp_valid`（out1）、`forwardMask_0..15`（out1×16）、`forwardData_0..15`（out[7:0]×16）、`matchInvalid`（out1） | 只有输入 valid 和输出 valid，无 ready 握手；固定两级流水后给出 s2Resp |
| WFI | `io_wfi_wfiReq`（in1）、`io_wfi_wfiSafe`（out1） | 电平信号，无握手；`wfiSafe` 为寄存输出 |
| RERI | `io_reriError_valid`（out1）、`errorPaddr`（out[47:0]）、`severity`（out[1:0]）、`errorSource`（out1） | 无 ready；`valid` 与 D `valid` 同拍组合有效，为单拍事件 |

### 观察精度与未证明缺口

按“规格语义、源码读写者、实际导出端口”三向核对，缺口保持 open/gap，不按现有端口改小要求：

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-RESP-FIELDS | `UncacheWordResp` 的 `nc`、`miss`、`replay`、`tag_error` | 各 1 bit（`Uncache/Uncache.scala:118-129`；源中 miss/replay/tag_error 恒 0） | 生成 RTL 未导出 | LSQ/上游响应消费者是否需要未确认 | 未证明缺口（open） | 取得消费者合同或新增观察路径，确认恒 0 字段是否参与判定 | LSQ 接口负责人 | 不能断言这些字段在端口侧正确，也不能因端口缺失将其删出要求 |
| OBS-IDRESP-NC | `idResp.nc` | 1 bit（`Uncache/Uncache.scala:391`） | 生成 RTL 未导出 `io_lsq_idResp_bits_nc` | LSQ 对 idResp 是否需要 nc 未确认 | 未证明缺口（open） | 取得 LSQ idResp 合同，确认该字段是否被消费 | LSQ 接口负责人 | Q-REQ-IDRESP 中的 nc 断言不可动态核对 |
| OBS-IS2LQ-ENC | `resp.is2lq` 与 `idResp.is2lq` 编码 | 1 bit；源中 `resp.is2lq=(cmd==XRD)`、`idResp.is2lq=(cmd!=XWR)` | `io_lsq_resp_bits_is2lq`、`io_lsq_idResp_bits_is2lq` | LSQ 依赖合法 cmd 编码 | 未证明缺口（open） | 确认 cmd 合法域仅 XRD(0)/XWR(1) 且两定义等价 | LSQ/设计负责人 | 域外 cmd 下两输出可能不一致，不得据此判 RTL 缺陷 |
| OBS-RESET-PAYLOAD | 条目 payload、`idResp` 字段、forward 寄存器无复位 | `entries_*`（10 字段×16）、idResp 输出寄存器等 | 端口只可观察结果，无复位初值保证 | 复位后在途取消语义与释放后首拍行为 | 未证明缺口（open） | 确认复位前提（如 `req.valid=0`）和释放后由 valid 状态位门控的义务 | 设计负责人/环境 | 不能假定 payload 为 0，复位后首次使用前必须经状态位门控 |
| OBS-DIFFTEST | `hartId` 与 difftest MM store 事件 | `hartId` 输入；difftest 仅 `env.EnableDifftest` 时生成 | 生成 RTL 未导出 `io_hartId` 或 difftest 端口 | 全局 difftest 一致性 | 构建期裁剪/父级承接（open） | 确认当前绑定关闭 difftest，不由本层证明 | 父级/构造配置 | 本层不能证明 difftest 事件 |
| OBS-ASSERT | Chisel `assert` 对应的性质 | 合并唯一、D 响应单拍、发出 size 合法等（`Uncache/Uncache.scala:362,418,475`） | 生成 RTL 无 assert/\$error（`Uncache/Uncache.sv` 搜索无匹配） | 需要 checker/monitor 显式检查 | 未证明缺口（gap） | 在 checker 中显式监视这些不变量并实际执行 | 验证侧 | 不能假定 RTL 自动检查内部假设 |

附加端口观察注意：

- `forwardData_*` 不受 `s2Resp_valid` 门控，只有 `forwardMask_*` 由 `f1_fwdValid` 门控（`Uncache/Uncache.sv:4403-4435`）；未命中或无效拍的数据可能为旧值，比较须结合 `s2Resp_valid` 与 mask。
- 复位期间 skid 的 `occupied_state` 异步清零使 `io_lsq_req_ready` 组合等于 `~io_flush_valid`；若 `io_lsq_req_valid` 在复位期间有效，无复位的 entries/idResp 寄存器仍可能在时钟沿写入（异步复位块只清状态位），合法前提是否要求复位期 `req.valid=0` 待确认（见 Q-LEGAL/Q-RESET）。

## 候选要求、行为组与检查点

以下 structured 合同为 derive 模式下的候选内容：input_inventory.json 的 documents 为空，全部要求（含身份绑定）均从工作区草稿资料与 RTL 推断（`inferred`），合法输入域、观察缺口与复位取消语义保持 `inferred`/`open`，须取得独立规格/负责人确认后才能升级为 `confirmed`。候选不构成 oracle，也不代表已执行验证。

```yaml
kind: design
dut: Uncache
behavior_groups:
  - id: G-SCOPE
    behavior: "验证对象、顶层、绑定样本与输入指纹的身份范围"
    source: "Uncache/design__uncache.md#切分与硬件绑定"
    responsibility: "本层 Uncache；参数与功能合同待独立确认"
    requirements: [Q-DUT-IDENTITY]
  - id: G-BUFFER
    behavior: "LSQ 请求经 skid 进入 16 项缓冲，按条件合并、分配、拒绝并返回 idResp"
    source: "Uncache/Uncache.scala#L258-L391"
    responsibility: "本层 Uncache；LSQ 合法请求协议待上游确认"
    requirements: [Q-REQ-ACCEPT, Q-REQ-MERGE, Q-REQ-IDRESP]
  - id: G-ISSUE
    behavior: "从可发送条目选择请求，通过 TL A 通道发出并维护在途与同块等待状态"
    source: "Uncache/Uncache.scala#L315-L331,L405-L450"
    responsibility: "本层 Uncache；TL-UL 与下游内存响应语义不属本层证明"
    requirements: [Q-TL-ISSUE, Q-OUTSTANDING]
  - id: G-RESP
    behavior: "接收 TL D 响应更新条目，并按优先规则通过 LSQ resp 返回与释放条目"
    source: "Uncache/Uncache.scala#L467-L503"
    responsibility: "本层 Uncache；下游数据内容与 LSQ 消费行为由对方承接"
    requirements: [Q-TL-RESP, Q-LSQ-RESP]
  - id: G-FLUSH
    behavior: "flush 或 forward tag mismatch 触发排空，停止新输入并结清已接受请求后报告 empty"
    source: "Uncache/Uncache.scala#L244-L264,L369-L373,L510-L512"
    responsibility: "本层 Uncache 的排空与 empty；全局重定向与在途取消语义待确认"
    requirements: [Q-FLUSH]
  - id: G-FORWARD
    behavior: "对有效 store 条目进行 vaddr/paddr 检查与 16 字节数据前递，报告 tag mismatch"
    source: "Uncache/Uncache.scala#L522-L592"
    responsibility: "本层 Uncache 的 forward 输出；loadunit 消费与 kill 时序由上游确认"
    requirements: [Q-FORWARD]
  - id: G-WFI
    behavior: "在无未完成内存事务且请求 WFI 时输出寄存后的 wfiSafe"
    source: "Uncache/Uncache.scala#L492"
    responsibility: "本层 Uncache 的 WFI 安全指示；WFI 顶层控制由父级承接"
    requirements: [Q-WFI]
  - id: G-ERROR
    behavior: "store 响应异常时输出 RERI 错误信息"
    source: "Uncache/Uncache.scala#L484-L490"
    responsibility: "本层 Uncache 的错误事件；RERI 消费与全局错误处理由父级承接"
    requirements: [Q-RERI]
  - id: G-RESET
    behavior: "异步复位清除控制/有效状态并界定在途事务取消及无复位寄存器的初值行为"
    source: "Uncache/Uncache.sv#L3458-L3543,L2272-L3252; Uncache/skidBufferConnect_1.sv#L85-L104"
    responsibility: "本层复位响应；在途取消语义、复位期 valid 前提与生效沿待负责人确认"
    requirements: [Q-RESET]
  - id: G-LEGAL
    behavior: "明确 LSQ、TL、forward 的合法输入域与假设"
    source: "pending-producer-contract"
    responsibility: "上游生产者与协议合同；本层不以 RTL 形状代替合法域依据"
    requirements: [Q-LEGAL]
requirements:
  - id: Q-DUT-IDENTITY
    statement: "验证对象为逻辑身份 dcache/uncache 的 Uncache，顶层模块 Uncache，绑定样本与 RTL 文件指纹与启动输入一致"
    precondition: "工作区提供的绑定信息与 RTL 文件未变化"
    observation: "UTProject inspect 结果、input_inventory.json（rtl 指纹、environment、tests）与工作区设计草稿"
    timing: "规划阶段静态核对，不涉及动态执行"
    source: "Uncache/design__uncache.md#切分与硬件绑定"
    basis: inferred
    next_action: "input_inventory.json 的 documents 为空，该设计文档是未登记为启动独立输入的工作区草稿；请负责人提供并登记独立设计资料后重启盘点，再将身份绑定升级为 confirmed"
  - id: Q-REQ-ACCEPT
    statement: "LSQ req 握手接受的合法 uncache 请求先进入单条 skid 缓冲，再于后续周期进入 e0 分配/合并；io_lsq_req_ready 反映 skid 未占用且未处于 flush/drain 停止输入；e0 在存在空闲条目或可合并条目且无同块冲突时接受（否则内部拒绝并保持背压），被接受请求不丢失、不产生副作用"
    precondition: "复位释放后 req.valid 按握手协议保持，请求满足候选合法域；drain 期间仅已进入 skid 的请求可继续进入 e0"
    observation: "io_lsq_req_ready/valid 握手沿、skid 占用（内部 occupied_state，顶层经 io_lsq_req_ready/io_flush_empty 间接观察）、io_lsq_idResp_* 与后续 LSQ resp"
    timing: "LSQ 握手在时钟沿采样；skid 到 e0 为后续周期；e0_fire 到 idResp 为下一拍寄存输出"
    source: "Uncache/Uncache.scala#L258-L264,L346-L391; Uncache/skidBufferConnect_1.sv#L84-L91"
    basis: inferred
    next_action: "向 LSQ/接口负责人取得请求保持、拒绝与合法输入合同并确认本候选要求"
  - id: Q-REQ-MERGE
    statement: "当新请求与已有有效条目同 8 字节 paddr 块且同 vaddr 块、同 cmd、双方 nc=1、同 memBackTypeMM、mask 并集为连续对齐模式（popcount=1 或 0x03/0x0C/0x30/0xC0/0x0F/0xF0/0xFF）、旧条目不处于 inflight/waitReturn 且不是同拍 D 返回源或本拍被发送条目时，合并到该条目并按新字节覆盖合并 data/mask、将地址低位对齐到并集 mask 最低置位；同块可合并但旧条目暂不可合并（canMergeSecondary 不满足）时分配新条目并置 waitSame；同块不可合并时拒绝；不同块分配新条目且不得误合并"
    precondition: "存在有效条目；新请求满足候选合法域；旧条目与新请求地址块、属性和 mask 组合满足上述条件"
    observation: "TL A 的 address/mask/data/opcode/size/source、条目返回数据与 LSQ resp 次数；条目状态 inflight/waitSame/waitReturn"
    timing: "e0 在请求接受拍决定合并/分配/拒绝；waitSame 在匹配块的 D 响应拍清除；同拍 mem_acquire 发送的条目不可被合并"
    source: "Uncache/Uncache.scala#L35-L41,L88-L98,L283-L309,L350-L384"
    basis: inferred
    next_action: "向设计负责人确认可合并条件与同块冲突处理，并取得独立字节合并参考"
  - id: Q-REQ-IDRESP
    statement: "请求被接受（e0_fire）后下一拍产生一次 idResp，mid 等于请求 id，sid 为分配或合并的条目号，is2lq=(cmd!=XWR) 表示非 store，nc 等于请求 nc，且 sid 与后续 LSQ resp.id 对应；合并到同一条目的多个请求可共享同一 sid"
    precondition: "req 握手发生且请求未被拒绝"
    observation: "io_lsq_idResp_valid 与 mid/sid/is2lq，结合后续 LSQ resp 的 id；nc 在生成 RTL 未导出，见 OBS-IDRESP-NC"
    timing: "idResp 为 e0_fire 后一拍寄存输出，无 ready 握手"
    source: "Uncache/Uncache.scala#L386-L391"
    basis: inferred
    next_action: "向 LSQ 负责人确认 idResp 对合并请求的语义、sid 使用方式及 nc 是否被消费/需增加观察"
  - id: Q-TL-ISSUE
    statement: "从 valid 且非 inflight/waitSame/waitReturn 的条目中按优先顺序选择，在 enableOutstanding 为真或串行状态 idle 且 wfiReq 为假时经 TL A 通道发出与条目一致的 Get/Put 请求；发出后置 inflight、清 noPending，并将同块其他有效非 waitReturn 条目标记 waitSame"
    precondition: "存在可发送条目且 TL A 通道 ready 允许握手"
    observation: "auto_client_out_a_* 在 valid/ready 握手沿的字段与后续同块请求行为"
    timing: "选择与 A 握手可在同一拍完成；状态更新在时钟沿生效"
    source: "Uncache/Uncache.scala#L405-L450"
    basis: inferred
    next_action: "取得 TL-UL 请求字段与 Get/Put 编码合同并确认优先级与同块等待规则"
  - id: Q-OUTSTANDING
    statement: "enableOutstanding 为假时串行只允许一笔在途请求，enableOutstanding 为真时允许多笔并发；uState 随 A 握手、D 响应与 LSQ 返回推进"
    precondition: "候选合法请求与对应 D 响应，enableOutstanding 设置稳定"
    observation: "TL A 在途请求数、D source 与 LSQ resp 完成顺序"
    timing: "状态转换在时钟沿生效；串行时下一笔需等待上一笔在协议状态下完成"
    source: "Uncache/Uncache.scala#L315-L331,L408"
    basis: inferred
    next_action: "向设计负责人确认 uState 推进与 resp 完成的确切时序及 outstanding 模式下的允许顺序"
  - id: Q-TL-RESP
    statement: "接受 TL D 响应并按 source 更新对应条目：load 更新 data，denied 置 nderr，corrupt 且非 denied 置 derr；inflight 转 waitReturn，清除同块有效条目的 waitSame；响应按单拍完成且只针对在途条目"
    precondition: "响应 source 对应已发出的在途条目，D 响应为合法的单拍 Get/Put 响应"
    observation: "D 通道握手、LSQ resp 的 data/error/nderr 与同块条目的后续发出"
    timing: "D 握手当时更新条目状态并在下一拍可返回 LSQ"
    source: "Uncache/Uncache.scala#L100-L106,L467-L483"
    basis: inferred
    next_action: "取得下游内存响应合同并确认 denied/corrupt 组合、单拍约束与未在途响应处理"
  - id: Q-LSQ-RESP
    statement: "waitReturn 条目按优先顺序通过 LSQ resp 返回 data（cmd==XRD 时由 D 更新，否则为条目旧数据）、id=条目号、is2lq=(cmd==XRD)、error=resp_derr、nderr=resp_nderr；resp 握手后释放该条目，每个条目恰好返回一次且不产生额外响应；被合并到同一条目的多个已接受请求共享该条目的一次 idResp sid 与一次 resp 返回"
    precondition: "至少一个条目处于 waitReturn，LSQ resp.ready 可背压"
    observation: "io_lsq_resp_valid/ready 与可导出 bits（data/id/is2lq/error/nderr；nc/miss/replay/tag_error 未导出见 OBS-RESP-FIELDS，is2lq 编码差异见 OBS-IS2LQ-ENC），resp 握手后的条目复用及 io_flush_empty"
    timing: "resp.valid 组合输出，fire 后条目状态在时钟沿清除；背压期间 valid/bits 保持"
    source: "Uncache/Uncache.scala#L113-L130,L467-L503"
    basis: inferred
    next_action: "向 LSQ 负责人确认 resp 字段语义（尤其 is2lq/error/nderr）与背压协议"
  - id: Q-FLUSH
    statement: "io_flush_valid 或 forward tag mismatch 触发排空时停止在 skid 输入接受新 LSQ 请求，继续处理已进入 skid/缓冲的请求；io_flush_empty 仅当无有效条目且 skid 未占用时为真，清空后自动解除排空"
    precondition: "缓冲中存在有效条目或 skid 已占用，或存在触发排空的 tag mismatch"
    observation: "io_flush_valid/empty、io_lsq_req_ready、A/D/LSQ resp 与 skid 占用（skidBufferConnect_1.sv occupied_state 内部信号；顶层经 io_flush_empty/io_lsq_req_ready 间接观察）"
    timing: "empty 为组合判定；排空触发在时钟沿寄存，empty 后清除"
    source: "Uncache/Uncache.scala#L244-L264,L369-L373,L510-L512"
    basis: inferred
    next_action: "确认 flush 与 skid 中已接受请求的保留义务、empty 判定及排空期间背压合同"
  - id: Q-FORWARD
    statement: "每个 forward 端口在 s0Req 有效后经两级流水匹配有效 store 条目的 vaddr/paddr，合并 old（inflight/waitReturn）与 new（waitSame）的 data/mask，按 paddr 移位输出 16 字节 forwardMask/forwardData 和 s2Resp.valid；vaddr/paddr 匹配不一致时置 matchInvalid（s1Kill 抑制）并在缓冲非空时触发排空"
    precondition: "存在有效 store 条目，forward 请求时序满足候选流水假设"
    observation: "每路 io_forward_<0..2>_s2Resp_valid、io_forward_<0..2>_s2Resp_bits_forwardMask_0..15、io_forward_<0..2>_s2Resp_bits_forwardData_0..15（数据未受 valid 门控，须结合 valid/mask 解释）、io_forward_<0..2>_s2Resp_bits_matchInvalid 与后续排空状态"
    timing: "s0 请求后经两拍寄存到 s2Resp；s1Kill 在流水第二级抑制"
    source: "Uncache/Uncache.scala#L522-L592"
    basis: inferred
    next_action: "向 loadunit/设计负责人确认 forward 流水级数、paddr/vaddr 移位规则、s1Kill 语义与 store 前递条件"
  - id: Q-WFI
    statement: "io_wfi_wfiSafe 在 wfiReq 为真、所有条目 noPending 均为真时经寄存输出为真；请求发出清 noPending，收到 D 响应恢复 noPending"
    precondition: "系统处于 WFI 请求状态或测试显式驱动 wfiReq"
    observation: "io_wfi_wfiSafe、TL A 发出、D 响应与 LSQ resp 的时序"
    timing: "wfiSafe 为组合条件经寄存后输出，存在一拍延迟"
    source: "Uncache/Uncache.scala#L241,L442,L474,L492"
    basis: inferred
    next_action: "向 WFI/设计负责人确认 noPending 定义、wfiReq 保持条件与 wfiSafe 采样时序"
  - id: Q-RERI
    statement: "store 请求的 D 响应发生 denied 或 corrupt 时，io_reriError.valid 在 D 握手拍有效，errorPaddr 按 64 字节块对齐，severity 为 UEC，errorSource 依 denied 选择 addressError 否则 dataError；load 或正常响应不产生错误事件"
    precondition: "store/load 条目已发出且对应 source 返回含对应标志的 D 响应"
    observation: "io_reriError_valid 与 bits 在 D 握手同拍的取值"
    timing: "与 D 握手同拍组合有效"
    source: "Uncache/Uncache.scala#L484-L490"
    basis: inferred
    next_action: "向 RERI/设计负责人确认错误编码、地址对齐、denied 与 corrupt 优先级及事件时序"
  - id: Q-RESET
    statement: "复位清除条目状态位、uState、noPending、do_uarch_drain 与 wfiSafe 寄存值；条目 payload、idResp 字段寄存器、forward 寄存器与 skid 数据缓冲没有复位。在途/已接受请求在复位时的取消或保留语义、复位期间 req.valid 有效时的行为与复位释放后接受新请求的条件需由负责人确认"
    precondition: "空闲或存在在途/等待/暂存状态时施加 reset；复位期输入 valid 的合法要求未确认"
    observation: "复位期间与释放后 A/D/resp/idResp/flush.empty/wfiSafe 及后续新请求；状态位复位与无复位寄存器初值"
    timing: "reset 为异步高有效，状态位立即清零；复位块外寄存器不被 reset 清零，释放后下一 clock 沿起按状态位受理"
    source: "Uncache/Uncache.sv#L3458-L3543,L2272-L3252; Uncache/skidBufferConnect_1.sv#L85-L104"
    basis: open
    next_action: "向设计负责人确认复位作用域、在途事务取消语义、复位期间 req.valid 前提、无复位寄存器初值与复位释放后首拍行为"
  - id: Q-LEGAL
    statement: "合法输入域尚未确认，包括 req.cmd 编码、mask 连续对齐与 popcount 约束、addr/vaddr 关系、D 响应单拍且匹配已发 source、各通道 valid/ready 保持与 forward 时序"
    precondition: "取得 LSQ、TL 下游与 loadunit 的接口合同"
    observation: "输入域边界样本的握手与响应对照表"
    timing: "确认后作为所有场景的合法前态与激励约束"
    source: "pending-producer-contract"
    basis: open
    next_action: "向 LSQ/内存/loadunit 接口负责人取得生产者合同；在确认前仅使用候选合法激励并显式登记假设，不将域外行为判为 RTL 缺陷"
checkpoints:
  - id: C-DUT-IDENTITY
    requirement: Q-DUT-IDENTITY
    stimulus: "静态核对输入盘点、UTProject(inspect) 返回、workspace.json/ucv.json、输入指纹与登记构建/测试入口"
    observation: "DUT 名称 Uncache、顶层模块、绑定样本、RTL/文档文件列表与 SHA-256 指纹（静态核对，不涉及动态运行）"
    comparison: "与启动时提供的 Uncache/design__uncache.md 和 input_inventory.json 逐项一致；不以 RTL 形状替代功能要求；完成义务：身份与指纹核对结论有来源记录"
  - id: C-REQ-ACCEPT
    requirement: Q-REQ-ACCEPT
    stimulus: "合法复位释放后按 valid/ready 协议提交单笔请求并保持 valid 直至接受，另在 16 项缓冲满、同块冲突或排空时提交请求"
    observation: "时钟上升沿 req.valid&&req.ready 为接受事件，记录 ready/valid 拍、下一拍 io_lsq_idResp_valid 与 mid/sid/is2lq，及后续 io_lsq_resp_*"
    comparison: "与独立已接受事务记录比较接受次数、身份字段与字段值；未接受请求不得产生 idResp/resp 或状态副作用；完成义务：每个已接受请求各产生一次 idResp，每个条目（含合并条目）在有限窗口内恰好返回一次 resp 且无额外响应"
  - id: C-REQ-MERGE
    requirement: Q-REQ-MERGE
    stimulus: "构造可合并的部分字节 load/store 组合（同 8 字节 paddr/vaddr 块、同 cmd、nc=1、同 memBackTypeMM、mask 并集连续对齐），以及同块不同 cmd/nc/MM、非连续 mask、条目 inflight/waitReturn 等不可合并组合"
    observation: "TL A 握手拍（a_valid&&a_ready）的 address/mask/data/opcode/size/source/user 与最终 LSQ resp；条目状态 inflight/waitSame/waitReturn"
    comparison: "与独立字节合并/条目模型比较合并后 mask/data/address 与 A 发出次数；同块可合并旧条目暂不可合并时分配新条目并置 waitSame，同块不可合并时拒绝，不同块分配新条目；满缓冲按合同背压；完成义务：每个条目只发一次 A 并返回一次结果，被合并的多个请求共享该条目的一次 resp"
  - id: C-REQ-IDRESP
    requirement: Q-REQ-IDRESP
    stimulus: "连续提交多笔不同 mid、地址、cmd（load/store）的合法请求，覆盖分配新条目与合并已有条目"
    observation: "e0_fire 后下一拍 io_lsq_idResp_valid 及 mid/sid/is2lq；nc 未导出（见 OBS-IDRESP-NC）；后续 io_lsq_resp_* 的 id"
    comparison: "与独立事务记录逐身份比较：每个被接受请求恰好一次 idResp，mid 等于请求 id，sid 等于分配/合并条目号且与后续 resp.id 一致，被合并请求共享同一 sid 与同一条目的一次 resp，is2lq=(cmd!=XWR)；完成义务：idResp 数与已接受请求数对账，未接受请求不产生 idResp；nc 分支保持 open 不计通过"
  - id: C-TL-ISSUE
    requirement: Q-TL-ISSUE
    stimulus: "提交单笔 load/store、不同 mask popcount、NC/MM 组合及同块多笔请求，分别覆盖 enableOutstanding=0 与 1"
    observation: "时钟上升沿 auto_client_out_a_valid&&auto_client_out_a_ready 记录 auto_client_out_a_bits_opcode/size/source/address/mask/data/user_memPageType_NC/user_memBackType_MM；并观察同块条目的后续发出与 waitSame 解除"
    comparison: "与独立请求生成模型比较 A 字段、opcode(Get/Put) 与 size；同块后续请求在首响应前不得发出；完成义务：每个可发送有效条目被发出恰好一次或被记录为合法阻塞，发出请求与 D 响应 source 对账"
  - id: C-OUTSTANDING
    requirement: Q-OUTSTANDING
    stimulus: "在 enableOutstanding=0 与 1 下发送多笔不同块请求并变化 D 响应延迟与顺序"
    observation: "TL A 在途请求计数、D 握手 source（d_ready 固定为 1，Uncache.scala:469）、uState 推进与 LSQ resp 完成顺序"
    comparison: "与独立在途计数/串行状态机比较：串行模式不提前发出第二笔或提前完成，outstanding 模式可在途多笔且无丢失、重复、错序归属；完成义务：所有已接受请求完成且在途计数回到零"
  - id: C-TL-RESP
    requirement: Q-TL-RESP
    stimulus: "对已发出的 load/store 请求返回正常、denied、corrupt、corrupt+denied 的 D 响应，并覆盖同块 waitSame 等待条目"
    observation: "D valid 拍（d_ready 恒 1，Uncache.scala:469）的 source/denied/data/corrupt；后续 LSQ resp 的 data/error/nderr 及同块条目后续发出"
    comparison: "与独立在途记录按 source 映射比较：load 更新 data，denied->nderr，corrupt 且非 denied->derr，inflight->waitReturn，清除同块有效条目 waitSame；非在途 source 响应属域外（Q-LEGAL）不得作为通过；完成义务：每个已发出请求恰好一次 D 响应归属且状态后果在后续 resp 可见"
  - id: C-LSQ-RESP
    requirement: Q-LSQ-RESP
    stimulus: "使多个 waitReturn 条目返回并施加 io_lsq_resp_ready 背压与放行，覆盖不同 id/is2lq/error/nderr 组合"
    observation: "时钟上升沿 io_lsq_resp_valid&&io_lsq_resp_ready 的 data/id/is2lq/error/nderr；未导出 nc/miss/replay/tag_error 见 OBS-RESP-FIELDS；释放后条目复用与 io_flush_empty"
    comparison: "与独立条目模型比较字段和每条目恰好一次返回，id 与分配/合并条目号对应（合并请求共享一次 resp），释放后可复用且有限窗口内无额外响应；完成义务：条目级已分配与已返回逐条对账，背压期间 valid/bits 保持"
  - id: C-FLUSH
    requirement: Q-FLUSH
    stimulus: "在存在 inflight、waitReturn、skid 占用请求时拉高 io_flush_valid，或制造 forward paddr/vaddr tag mismatch 触发排空"
    observation: "io_flush_empty、io_lsq_req_ready、A/D/LSQ resp 与 skid 占用（skidBufferConnect_1.sv occupied_state 内部信号，顶层经 io_flush_empty/io_lsq_req_ready 间接观察）；排空触发与解除拍"
    comparison: "与独立在途/暂存记录比较 empty 条件（无有效条目且 skid 未占用）、skid 停止接受新输入、已接受请求全部结清；完成义务：empty 后无待返条目且排空依合同解除；在途取消边界按 Q-RESET open"
  - id: C-FORWARD
    requirement: Q-FORWARD
    stimulus: "对有效 store 条目注入命中、不命中、部分字节、跨 8 字节对齐、多状态（inflight/waitReturn/waitSame）条目与 s1Kill 的 forward 请求"
    observation: "s0Req 后两级流水的 s2Resp_valid 拍：io_forward_<0..2>_s2Resp_bits_forwardMask_0..15、io_forward_<0..2>_s2Resp_bits_forwardData_0..15（数据未受 valid 门控，须结合 valid/mask 解释）、io_forward_<0..2>_s2Resp_bits_matchInvalid 与后续排空状态"
    comparison: "与独立 store 数据/mask 及 paddr 移位模型比较字节级 mask/data 与 s2Resp_valid 时序；s1Kill 抑制输出，vaddr/paddr 不匹配置 matchInvalid 且不输出错配数据；完成义务：每个 forward 请求有界期内最多一次 s2Resp 应答且无残留排空"
  - id: C-WFI
    requirement: Q-WFI
    stimulus: "在请求发出前、inflight、等待响应与全部完成后分别驱动 io_wfi_wfiReq，并覆盖 wfiReq=0 与实测释放"
    observation: "时钟上升沿 io_wfi_wfiSafe 寄存输出、noPending_* 状态、TL A/D 与 LSQ resp 时序"
    comparison: "与独立在途/noPending 计数比较：safe 仅在 wfiReq 有效且所有 noPending 为真时寄存置位，存在一拍寄存延迟；完成义务：存在未完成内存事务时不得出现 safe，全部结清且 wfiReq 有效后按一拍延迟置位"
  - id: C-RERI
    requirement: Q-RERI
    stimulus: "对 store 与 load 请求分别返回 denied、corrupt、corrupt+denied、正常 D 响应"
    observation: "D 握手同拍 io_reriError_valid 及 errorPaddr/severity/errorSource 快照"
    comparison: "与独立事务记录按 source 比较：仅 store 且 denied/corrupt 时 valid，errorPaddr 按 64 字节块对齐，severity=UEC，denied 选 addressError 否则 dataError；load 与正常响应不得产生；完成义务：每个 store 异常 D 响应恰好一次事件且与 D 同拍"
  - id: C-RESET
    requirement: Q-RESET
    stimulus: "在空闲、inflight、waitReturn 与 skid 占用状态施加异步 reset 并释放，复位后按状态门控提交新请求"
    observation: "复位期间与释放后 A/D/resp/idResp/flush.empty/wfiSafe、states_*/uState/noPending_*/do_uarch_drain 的清除，以及无复位 payload/idResp/forward/skid 数据初值"
    comparison: "确认的复位作用域逐项核对：states_*/uState/noPending_*/do_uarch_drain/wfiSafe 清零；entries payload/idResp/forward/skid 数据无复位不清零；在途取消语义、复位期 req.valid 前提与释放后首拍待负责人确认；完成义务：仅已确认状态清除与释放后合法受理可计通过，未确认部分保持 open"
  - id: C-LEGAL
    requirement: Q-LEGAL
    stimulus: "依据候选合法域枚举 req.cmd 编码、mask 连续对齐/popcount、addr/vaddr 关系、D 单拍与 source 匹配、通道保持与 forward 时序边界样本；域外样本仅隔离观察"
    observation: "边界样本的握手与响应快照及假设清单（不将域外行为作反例）"
    comparison: "取得独立生产者合同后逐条核对；未确认项保持 open 且不计通过；完成义务：所有使用假设有显式记录及 next_action，合法域明确前不将域外行为判为 RTL 缺陷"
```

## 主要风险与待确认问题

1. **缺少独立功能规格**：现有 `Uncache/design__uncache.md` 与 `Uncache/verification__uncache.md` 仅给出身份绑定，功能合同为 TODO；本文件功能要求全部 `inferred`，需要设计/接口负责人提供独立规格或确认后才能建立可信 oracle。
2. **合法输入域未确认（Q-LEGAL）**：req.cmd 编码、mask 连续对齐与 popcount、地址与 vaddr/paddr 关系、D 响应单拍与 source 约束、通道保持协议均需上游合同；在此之前只能构造候选合法激励。
3. **同块合并与竞争（Q-REQ-MERGE/Q-FLUSH/Q-OUTSTANDING）**：paddr 与 vaddr 双匹配、inflight/waitSame/waitReturn 状态、满缓冲拒绝、排空与 skid 暂存、同拍 D 响应/A 发出等交叉条件容易产生错合并、漏发或死锁。
4. **响应与错误映射（Q-TL-RESP/Q-RERI）**：denied 与 corrupt 的组合优先级、load 不更新 store 数据、单拍响应假设，以及响应字段裁剪（未见 `nc/miss/replay/tag_error` 端口）需要与消费者确认。
5. **forward 流水与排空联动（Q-FORWARD）**：两级流水、16 字节高位对齐、old/new 状态合并、s1Kill 抑制、tag mismatch 触发排空均影响正确性与性能；loadunit 消费时序未确认。
6. **复位与在途取消（Q-RESET）**：异步复位只清控制/状态位，条目 payload 不复位；在途事务取消语义、empty/wfiSafe 复位后行为及释放后首拍受理条件待确认。
7. **断言与观察缺口**：生成 RTL 中无 assert 逻辑，源码中的内部假设需由 checker/monitor 显式验证；`io_lsq_resp_bits_is2lq` 与 idResp 的 is2lq 仅在合法 cmd 编码下等价，需确认后使用。
8. **无独立 diff/父级协作证据**：RERI 消费、WFI 顶层控制、flush 全局重定向、TL 下游响应合法性由父级/环境承接，本层不能替代。

## 覆盖目标与退出约定

- **任务目标**：按用户指令与 `toffee-ut:ut` 工作流，以真实 DUT 仿真与覆盖达标作为完成目标完成 Uncache 的功能正确性验证；不是仅交付报告或骨架。全部后续阶段仍须按实际工具执行和 Checker 验收，不以文档完成冒充硬件通过。
- **功能覆盖目标**：后续验证规格须为每个 requirement 建立 active 场景或有依据的处置，完整划分事务/历史类别 × 响应结果域，激活的定向场景与边界组合真实执行并完成任务义务（接受/返回对账、无丢失重复、无额外响应、排空结清）。场景与 requirement、独立 oracle、checker、覆盖 bin 一一可追溯。
- **原生覆盖目标**：按 `ut_line_coverage` 默认要求保留真实原生覆盖采集与逐缺口审阅；后续阶段以当前签名全量运行的实际覆盖为准，全部零计数点须有精确位置、独立依据与处置（gap/justified/optional），不得删除 bin、降低 goal、缩小交叉或扩大排除获取绿色结果。缺口须区分缺要求、缺用例、缺观察或有依据的不适用。
- **退出约定**：
  1. 本阶段（需求分析与规划）仅完成输入盘点、范围约定与候选设计规格；不提前编写全量用例，不声称任何功能已验证。
  2. 完成标准分为文档完成、执行完成与功能通过，三者独立判定；只有真实 DUT 构建/运行、独立 oracle 比较、完成义务与覆盖达标同时满足，且通过阶段 Check 与审计后，才可声明对应已确认范围通过。
  3. `inferred` 要求与 `open` 项（尤其 Q-LEGAL、Q-RESET）在取得独立依据并完成动态核对前保持未证明，计入残余并阻止整体 PASS；每项已给出 `next_action` 与关闭条件。
  4. 若真实运行暴露设计失败，保留原始 FAIL 并按规定归因与记录，不删除断言、不放宽检查、不伪造 PASS；设施/环境问题先修复并保留证据。
  5. 未确认项、推断项、覆盖缺口与父级承接范围须在本规格和后续验证规格/报告中显式登记承接方与关闭条件；报告交付或工作流结束不自动把未证明范围变为通过。

## 依据与待确认问题

- 未登记独立文档：`ut_project/results/input_inventory.json` 的 `documents` 为空，工作区 `Uncache/design__uncache.md` 为未登记为启动独立输入的草稿，因此本轮没有 `confirmed` 要求；身份绑定与 RTL 文件指纹来自 `UTProject(action="inspect")` 与 `input_inventory.json` 的核对结果，保持 `inferred` 并附 `next_action`。
- 推断：`Uncache/Uncache.scala` 与 `Uncache/Uncache.sv`、`Uncache/skidBufferConnect_1.sv` 中列出的接口、位宽、复位作用域、状态、合并、发出、响应、排空、forward、WFI、RERI 行为；仅作为候选，不构成独立正确性证明。
- 待确认：独立设计规格/接口合同、合法输入域（cmd/mask/地址/响应/保持）、合并与竞争规则、forward 时序、RERI 编码、复位在途取消语义、响应字段裁剪与 is2lq 语义。取得资料后重启盘点与规格复核，再按影响范围补充/升级 basis。


## 规格复核（3.4.2）

复核范围与结论：

- 输入盘点 `ut_project/results/input_inventory.json` 的 `documents` 为空，工作区 `Uncache/design__uncache.md` 与 `Uncache/verification__uncache.md` 仅为 TODO 草稿/接入状态，不含可逐行归类的功能合同；按工作流 3.4.1 逐行映射被跳过，本轮不补造物理行映射，来源仍为 RTL 候选（inferred/open）。
- 对照 `Uncache/Uncache.scala`、`Uncache/Uncache.sv`、`Uncache/skidBufferConnect_1.sv` 逐项核对 10 个 behavior_groups、14 条 requirements 与 14 个 checkpoints 的语义、端口字段、采样相位、比较规则和完成义务。

实际修正：

- Q-REQ-ACCEPT/C-REQ-ACCEPT：区分 LSQ 接口 `io_lsq_req_ready`（skid 占用与 flush/drain 门控）与内部 e0 接受/拒绝条件，补充 skid `occupied_state` 不可顶层直接观察、需经端口间接判定的说明；完成义务从“已接受请求各结算一次”修正为“每个已接受请求一次 idResp、每个条目（含合并条目）一次 resp”。
- Q-REQ-MERGE/C-REQ-MERGE：补齐精确合并条件（同 paddr 与 vaddr 块、双方 nc=1、mask 并集限定集合、旧条目非 inflight/waitReturn/同拍 D 源/本拍被发送），明确同块不可合并拒绝、同块暂不可合并分配并置 waitSame、不同块分配；补充 doMerge/update 源行号。
- Q-REQ-IDRESP/Q-LSQ-RESP/C-REQ-IDRESP/C-LSQ-RESP：补充 `is2lq=(cmd!=XWR)`（idResp）与 `is2lq=(cmd==XRD)`（resp）、resp data 的 load/store 来源；修正“每已接受请求一次 resp”为条目级一次返回，合并请求共享 sid 与同次 resp；补入 toUncacheWordResp 源行号。
- Q-TL-RESP：补入条目 update 源行号（L100-L106）；确认 denied→nderr、corrupt&&!denied→derr、load 才更新 data 与 RTL 一致。
- Q-WFI：补入 noPending 复位初值与 A 发出/ D 响应更新源行号（L241,L442,L474,L492）。
- Q-FLUSH/Q-FORWARD/C-FLUSH/C-FORWARD/C-TL-ISSUE：将观察字段改为生成 RTL 精确端口名（`auto_client_out_a_bits_*`、`io_forward_<0..2>_s2Resp_bits_forwardMask_0..15/forwardData_0..15/matchInvalid`），注明 skid 占用为内部信号及顶层间接观察路径。
- 确认 `io_reriError_bits_errorPaddr` 在生成 RTL 为 `{addr[47:6],6'h0}`（64 字节对齐）、`errorSource=~denied` 与 `severity={2{valid}}`，与 Q-RERI/C-RERI 一致。

未确认项（保持 open/inferred）：

- 独立功能规格、生产者合法域（Q-LEGAL）、复位在途取消语义与复位期 req.valid 前提（Q-RESET）、`resp` 裁剪字段 `nc/miss/replay/tag_error` 与 `idResp.nc` 观察缺口（OBS-RESP-FIELDS/OBS-IDRESP-NC）、is2lq 编码等价性（OBS-IS2LQ-ENC）、无复位 payload 初值（OBS-RESET-PAYLOAD）、difftest 不导出（OBS-DIFFTEST）、Chisel 断言未保留于生成 RTL（OBS-ASSERT）。所有 inferred/open 项保留 `next_action`，不计为已确认通过。
