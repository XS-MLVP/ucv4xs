
# FrontendBridge 设计规格

## 本次 DUT、版本与来源

- 逻辑身份：`frontend_bridge/frontend_bridge`；RTL top：`FrontendBridge`（`FrontendBridge/FrontendBridge.sv`，CIRCT firtool-1.162.0-param 生成，无模块参数，端口位宽固定）。
- 源码切点：`src/main/scala/xiangshan/mem/MemBlock.scala:318–325`（实例创建于 `:323`，`MemBlockInlined` 内 `inner_frontendBridge`）。
- 绑定样本：`public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`；实例路径 `XSTop.core_with_l2.core.memBlock.inner_frontendBridge`。
- RTL 闭包（`FrontendBridge/filelist.f`，16 个文件）：`FrontendBridge.sv`、`ICacheBuffer.sv`、`ICacheCtrlBuffer.sv`、`InstrUncacheBuffer.sv`、6 个 `Queue2_TLBundle*`、6 个 `ram_2x*`。`MemBlock.scala` 为 Scala 来源，不参与 Verilator 构建。
- 输入盘点：`ut_project/results/input_inventory.json` 由 `UTProject(action="inspect")` 生成，包含全部 RTL 文件 SHA-256、工程入口（`env/__init__.py`、`tests`）和规格路径；`ut_document_mode=derive`，`documents={}`，启动时未提供独立接口/协议/时序文档。因此本轮所有要求只能标 `inferred` 或 `open`，不能写 `confirmed`。
- 现有 `FrontendBridge/design__frontend_bridge.md` 与 `verification__frontend_bridge.md` 自述状态为“草稿，待设计确认 / 尚未实现验证”，仅作为候选来源，不构成已确认的独立正确性依据。

## 结构、参数与接口

`FrontendBridge` 为纯结构桥：自身不含逻辑或跨路耦合，仅例化三路缓冲并共享 `clock`/`reset`。每个缓冲含 A、D 两条独立通路，每条通路为两条串联的 2 深 `Queue2`（每项由 `ram_2x*` 存储），候选总容量 4 项/方向。`Queue2` 中 `io_enq_ready=~full`、`io_deq_valid=~empty`、`do_enq=~full & io_enq_valid`、`do_deq=io_deq_ready & ~empty`，非满/非空时允许同拍入队与出队。`reset` 为高有效异步复位（`always @(posedge clock or posedge reset)`），只清空 `enq_ptr_value`/`deq_ptr_value`/`maybe_full`，不清 RAM 内容。以上均为 RTL 观察（inferred），不是独立时序合同。

### 实例层次

```text
FrontendBridge
├─ icache (ICacheBuffer)
│  ├─ nodeOut_a_q (Queue2_TLBundleA_7)  -> nodeOut_a_q_1 (Queue2_TLBundleA_7)  -> ram_2x358
│  └─ nodeIn_d_q  (Queue2_TLBundleD_7)  -> nodeIn_d_q_1  (Queue2_TLBundleD_7)  -> ram_2x281
├─ icachectrl (ICacheCtrlBuffer)
│  ├─ nodeOut_a_q (Queue2_TLBundleA_9)  -> nodeOut_a_q_1 (Queue2_TLBundleA_9)  -> ram_2x117
│  └─ nodeIn_d_q  (Queue2_TLBundleD_10) -> nodeIn_d_q_1  (Queue2_TLBundleD_10) -> ram_2x80
└─ instr_uncache (InstrUncacheBuffer)
   ├─ nodeOut_a_q (Queue2_TLBundleA_11) -> nodeOut_a_q_1 (Queue2_TLBundleA_11) -> ram_2x133
   └─ nodeIn_d_q  (Queue2_TLBundleD_12) -> nodeIn_d_q_1  (Queue2_TLBundleD_12) -> ram_2x76
```

### 顶层时钟与复位

| 端口 | 方向 | 位宽 | RTL 观察（inferred） |
|---|---|---|---|
| clock | input | 1 | 三路缓冲共用；指针与 RAM 写入同步于 posedge clock |
| reset | input | 1 | 高有效异步复位；复位期间指针/maybe_full 清零，组合得到 ready=1、valid=0（RTL 观察，合同 open） |

### 通路接口与字段映射

下表方向为 DUT 视角（`in` 为 DUT 输入，`out` 为 DUT 输出）；固定/透传关系来自对应缓冲与顶层连线。

#### ICache 通路（实例 `icache`，模块 `ICacheBuffer`）

| 通道 | 顶层端口前缀 | 方向与字段（位宽） |
|---|---|---|
| A 上游入 | `auto_icache_in_a_*` | ready(out,1), valid(in,1), bits_source(in,4), bits_address(in,48), bits_user_alias(in,2) |
| A 下游出 | `auto_icache_out_a_*` | ready(in,1), valid(out,1), bits_opcode(out,4,固定 4'h4), bits_param(out,3,固定 3'h0), bits_size(out,3,固定 3'h6), bits_source(out,4,透传), bits_address(out,48,透传), bits_user_alias(out,2,透传), bits_user_reqSource(out,5,固定 5'h1), bits_corrupt(out,1,固定 0)；内部 enq 还固定 mask=32'hFFFFFFFF、data=256'h0，顶层未导出 |
| D 下游入 | `auto_icache_out_d_*` | ready(out,1), valid(in,1), bits_opcode(in,4), bits_param(in,2), bits_size(in,3), bits_source(in,4), bits_sink(in,10), bits_denied(in,1), bits_data(in,256), bits_corrupt(in,1) |
| D 上游出 | `auto_icache_in_d_*` | valid(out,1), bits_opcode(out,4,透传), bits_source(out,4,透传), bits_denied(out,1,透传), bits_data(out,256,透传), bits_corrupt(out,1,透传)；无 in_d_ready 端口，内部第二级 io_deq_ready=1'h1；内部 param(2)/size(3)/sink(10) 未导出 |

#### ICacheCtrl 通路（实例 `icachectrl`，模块 `ICacheCtrlBuffer`）

| 通道 | 顶层端口前缀 | 方向与字段（位宽） |
|---|---|---|
| A 上游入 | `auto_icachectrl_in_a_*` | ready(out,1), valid(in,1), bits_opcode(in,4), bits_param(in,3), bits_size(in,2), bits_source(in,5), bits_address(in,30), bits_mask(in,8), bits_data(in,64), bits_corrupt(in,1) |
| A 下游出 | `auto_icachectrl_out_a_*` | ready(in,1), valid(out,1), bits_opcode(out,4,透传), bits_size(out,2,透传), bits_source(out,5,透传), bits_address(out,30,透传), bits_mask(out,8,透传), bits_data(out,64,透传)；内部 param(3)/corrupt(1) 未导出 |
| D 下游入 | `auto_icachectrl_out_d_*` | ready(out,1), valid(in,1), bits_opcode(in,4), bits_size(in,2), bits_source(in,5), bits_data(in,64)；无 param/sink/denied/corrupt 输入端口，内部 enq 固定 param=2'h0、sink=1'h0、denied=1'h0、corrupt=1'h0 |
| D 上游出 | `auto_icachectrl_in_d_*` | ready(in,1,真实背压端口), valid(out,1), bits_opcode(out,4,透传), bits_param(out,2,固定 0), bits_size(out,2,透传), bits_source(out,5,透传), bits_sink(out,1,固定 0), bits_denied(out,1,固定 0), bits_data(out,64,透传), bits_corrupt(out,1,固定 0) |

#### InstrUncache 通路（实例 `instr_uncache`，模块 `InstrUncacheBuffer`）

| 通道 | 顶层端口前缀 | 方向与字段（位宽） |
|---|---|---|
| A 上游入 | `auto_instr_uncache_in_a_*` | ready(out,1), valid(in,1), bits_address(in,48), bits_user_memPageType_NC(in,1), bits_user_memBackType_MM(in,1) |
| A 下游出 | `auto_instr_uncache_out_a_*` | ready(in,1), valid(out,1), bits_param(out,3,固定 3'h0), bits_address(out,48,透传), bits_user_memPageType_NC(out,1,透传), bits_user_memBackType_MM(out,1,透传), bits_corrupt(out,1,固定 0)；内部 enq 固定 opcode=4'h4、param=3'h0、size=2'h3、source=1'h0、mask=8'hFF、data=64'h0、corrupt=1'h0，顶层未导出 opcode/size/source/mask/data |
| D 下游入 | `auto_instr_uncache_out_d_*` | ready(out,1), valid(in,1), bits_opcode(in,4), bits_param(in,2), bits_size(in,2), bits_source(in,1), bits_sink(in,1), bits_denied(in,1), bits_data(in,64), bits_corrupt(in,1) |
| D 上游出 | `auto_instr_uncache_in_d_*` | valid(out,1), bits_source(out,1,透传), bits_denied(out,1,透传), bits_data(out,64,透传), bits_corrupt(out,1,透传)；无 in_d_ready 端口，内部第二级 io_deq_ready=1'h1；内部 opcode(4)/param(2)/size(2)/sink(1) 未导出 |

### 固定字段来源对照

- ICache A：`ICacheBuffer.sv:65-74` 在 `nodeOut_a_q` enq 处固定 opcode=4'h4、param=3'h0、size=3'h6、user_reqSource=5'h1、mask=32'hFFFFFFFF、data=256'h0、corrupt=1'h0；顶层 `FrontendBridge.sv:77-86` 未导出 mask/data。
- InstrUncache A：`MemBlock.scala:281-287` 显式赋 data=0、mask 全 1、opcode=4(Get)、size=log2Ceil(MmioBusBytes)、source=0，注释说明只允许 a.valid/a.ready/a.address 变化；`InstrUncacheBuffer.sv:61-70` 生成常量 4'h4/3'h0/2'h3/1'h0/8'hFF/64'h0/1'h0（与 MmioBusBytes=8 一致，但 MmioBusBytes 定义不在本闭包内，保持 inferred）。
- ICacheCtrl D：`ICacheCtrlBuffer.sv:115-121` 在 `nodeIn_d_q` enq 处固定 param=2'h0、sink=1'h0、denied=1'h0、corrupt=1'h0；opcode/size/source/data 来自 `auto_icachectrl_out_d_bits_*` 输入。
- ICache A 的 opcode/param/size/user_reqSource/corrupt 与 ICacheCtrl A 的 param/corrupt 在 `MemBlock.scala` 未显式赋值；前者由生成 RTL 边界常量传播得到，后者仅内部存储而未导出，均需设计 owner 确认。

### 合法输入域与合法前提（候选）

- 复位前提：动态检查应以复位建立已知状态；RTL 复位为高有效异步，复位期间与释放沿的合同未确认（见 FBR-INT-04）。不得在未复位随机寄存器状态下假设空缓冲。
- 握手与接受：A 输入以 `in_a_valid && in_a_ready` 在时钟上升沿为唯一接受事件（RTL `do_enq=~full & io_enq_valid`）；上游在 valid=1 且 ready=0 时须保持 valid 与 payload 稳定。D 输入以 `out_d_valid && out_d_ready` 在上升沿为接受事件。下游 `out_a_ready` 与 ICacheCtrl `in_d_ready` 可任意拉低；输入 ready 是唯一可依赖的接受指示，不得在 ready=0 时假设已接受。
- D 输出消费者：ICacheCtrl 有真实 `in_d_ready`，消费者可背压；ICache 与 InstrUncache 无 `in_d_ready`，内部第二级 `io_deq_ready=1'h1`，`in_d_valid=1` 的每拍均被内部消费，消费者须每拍可接收（候选前提，未获独立合同确认）。
- 字段合法域：TL opcode/param/size/address 对齐/mask/source 范围/user 位组合等合法性规则未在本地文档给出；仅使用端口位宽内的值并保持背压稳定，不假设 TL 特定编码合法或非法。ICacheCtrl out_d 仅有 opcode/size/source/data 端口，其余字段由 DUT 内部固定为 0；InstrUncache A 仅有 address/NC/MM 可由顶层驱动。
- 容量与背压：每路每方向候选容量 4；上游在 ready=0 时不得继续依赖接受，满/空/同拍读写边界按实际握手记账。下游最终需消费以结清在途条目；无外部 liveness 保证。
- 同拍与跨路：三路及 A/D 方向可同时活动，无跨路/跨方向顺序保证；同拍事件须全通道先采样后记账。
- 禁止副作用：本层不得改写或丢弃已接受且未复位条目，不得把一路事务输出到另一路，不得改变导出字段（固定字段按推断规则保持常量，透传字段按接受值保持）。

### 观察精度与未证明义务

内部存储宽度按 `Queue2` 的 `ram_2x*` 数据位宽核对，顶层导出宽度按 `FrontendBridge.sv` 实际端口求和：

| 通路方向 | 内部存储宽度(bit) | 顶层导出宽度(bit) | 未导出字段（宽度） | 观察判定 |
|---|---|---|---|---|
| ICache A | 358 | 70 | mask(32), data(256) | 未导出，未证明 |
| ICache D | 281 | 266 | param(2), size(3), sink(10) | 未导出，未证明 |
| ICacheCtrl A | 117 | 113 | param(3), corrupt(1) | 未导出，未证明 |
| ICacheCtrl D | 80 | 80 | 无 | 导出完整；固定字段语义仍 inferred |
| InstrUncache A | 133 | 54 | opcode(4), size(2), source(1), mask(8), data(64) | 未导出，未证明 |
| InstrUncache D | 76 | 67 | opcode(4), param(2), size(2), sink(1) | 未导出，未证明 |

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-ICA-MASK | ICache A mask | 32（固定全 1） | 无（out_a 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | MemBlock/L2 上层（未确认） | 不能断言顶层 mask 输出正确 |
| OBS-ICA-DATA | ICache A data | 256（固定 0） | 无（out_a 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | MemBlock/L2 上层（未确认） | 不能断言顶层 data 输出正确 |
| OBS-ICD-PARAM | ICache D param | 2 | 无（in_d 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | 上层消费者（未确认） | 不能断言 D param 透传正确 |
| OBS-ICD-SIZE | ICache D size | 3 | 无（in_d 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | 上层消费者（未确认） | 不能断言 D size 透传正确 |
| OBS-ICD-SINK | ICache D sink | 10 | 无（in_d 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | 上层消费者（未确认） | 不能断言 D sink 透传正确 |
| OBS-IC-IN-D-READY | ICache in_d ready | 无端口（内部恒 1） | 仅 in_d_valid/payload | 消费者能否恒接受未确认 | 保留交接面限制，反压能力未证明 | 消费者合同确认恒接受或补端口 | 上层消费者 | 不能声称支持下游反压 |
| OBS-ICCA-PARAM | ICacheCtrl A param | 3 | 无（out_a 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | MemBlock/L2 上层（未确认） | 不能断言 A param 透传正确 |
| OBS-ICCA-CORRUPT | ICacheCtrl A corrupt | 1 | 无（out_a 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | MemBlock/L2 上层（未确认） | 不能断言 A corrupt 透传正确 |
| OBS-IUA-OPCODE | InstrUncache A opcode | 4（固定 4'h4） | 无（out_a 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | MemBlock/L2 上层（未确认） | 不能断言 Get opcode 输出正确 |
| OBS-IUA-SIZE | InstrUncache A size | 2（固定 2'h3） | 无（out_a 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | MemBlock/L2 上层（未确认） | 不能断言 size 输出正确 |
| OBS-IUA-SOURCE | InstrUncache A source | 1（固定 0） | 无（out_a 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | MemBlock/L2 上层（未确认） | 不能断言 source 输出正确 |
| OBS-IUA-MASK | InstrUncache A mask | 8（固定 8'hFF） | 无（out_a 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | MemBlock/L2 上层（未确认） | 不能断言 mask 输出正确 |
| OBS-IUA-DATA | InstrUncache A data | 64（固定 0） | 无（out_a 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | MemBlock/L2 上层（未确认） | 不能断言 data 输出正确 |
| OBS-IUD-OPCODE | InstrUncache D opcode | 4 | 无（in_d 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | 上层消费者（未确认） | 不能断言 D opcode 透传正确 |
| OBS-IUD-PARAM | InstrUncache D param | 2 | 无（in_d 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | 上层消费者（未确认） | 不能断言 D param 透传正确 |
| OBS-IUD-SIZE | InstrUncache D size | 2 | 无（in_d 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | 上层消费者（未确认） | 不能断言 D size 透传正确 |
| OBS-IUD-SINK | InstrUncache D sink | 1 | 无（in_d 未导出） | 未提供上层合同 | 无端口且无合法观察路径，未验证 | 取得消费者合同或补导出点后复核 | 上层消费者（未确认） | 不能断言 D sink 透传正确 |
| OBS-IU-IN-D-READY | InstrUncache in_d ready | 无端口（内部恒 1） | 仅 in_d_valid/payload | 消费者能否恒接受未确认 | 保留交接面限制，反压能力未证明 | 消费者合同确认恒接受或补端口 | 上层消费者 | 不能声称支持下游反压 |
| OBS-FIXED-SEMANTICS | 导出固定字段（ICache A opcode/param/size/user_reqSource/corrupt；InstrUncache A param/corrupt；ICacheCtrl D param/sink/denied/corrupt） | 见接口表 | 顶层导出 | TL/上层合法性合同未提供 | 已导出但独立语义未确认（inferred） | 取得 TL/接口合同并核对字段合法性 | 设计 owner/协议 review | 只能做一致性检查，不能作独立正确性证明 |

## 责任边界与观察精度

- 本层责任：三条独立通路在各自 A/D 端口上的合法握手传输、保序、背压稳定、字段保持/固定生成、候选容量 4 与复位可观察行为，以及三路互不干扰。
- 出域：TL 协议上层合法性、Frontend 取指语义及取指取消合同、L2/MemBlock 集成、总线死锁/活性与真实缓存一致性不属本 DUT；子缓冲各自的 DUT 合同与结果独立，不互相替代。上游/下游仅由 `MemBlock.scala:317-324` 与端口命名推断，未提供独立集成合同。
- 响应身份与配对：本 DUT 为纯结构桥，不含 A/D 配对或请求终结状态逻辑；响应身份相关导出字段的保持由 FBR-INT-09 覆盖，未导出身份字段保持 OBS；请求-响应配对与终结状态属上层（MemBlock/Frontend），不在本 DUT 证明范围。
- 未证明的观察缺口（不因端口现状而豁免，保留为残余）：
  - ICache A 的 mask、data 无导出端口；
  - ICache D 的 param/size/sink 无导出端口；
  - ICacheCtrl A 的 param/corrupt 无导出端口；
  - InstrUncache A 的 opcode/size/source/mask/data 无导出端口；
  - InstrUncache D 的 opcode/param/size/sink 无导出端口；
  - ICache 与 InstrUncache 的 in_d 无 ready 端口，只能按恒接受观察。
  上述字段若有消费者要求，须由上层承接或补导出点，当前保持未证明。
- 时钟/复位义务：DUT 有 `clock` 与高有效异步 `reset`，但没有独立 reset/时序合同；不虚构额外握手、时钟域或固定延迟义务。三路共享同一时钟与复位。

## 主要风险

- 无独立协议/时序规格：`document_mode=derive` 且 `documents={}`，仅由草稿文档、Scala 源码与生成 RTL 推断，expected 均标 `inferred`/`open`，不能声称独立确认。
- 复位语义未确认：在途事务被 reset 取消的生效沿、取消范围与复位后行为无独立合同，属 `open`。
- 背压/容量边界：两段 Queue2 串联候选容量为 4，满/空与同拍读写边界是易错点，容量合同待确认。
- 固定字段合法性：非缓存固定 Get 的 size/mask/source/opcode 等仅来自 RTL/Scala 观察，TL 合法性待确认。
- 观察缺口：多组字段未导出且 ICache/InstrUncache in_d 无 ready，顶层无法建立这些字段/反压能力的正确性。
- 跨路并发与串路：三路同拍并发、不同背压相位下是否存在串扰需动态对照。
- 构建与输入身份：`ut_native_build_recipe` 未登记，需用显式 `BuildToffeeDUT` 构建；`.scala` 也计入输入指纹，改动须重新盘点与复验。

## 覆盖目标与退出约定

- 覆盖目标：全部声明为 active 的场景必须在真实原生 DUT 上执行并有独立预期比较；覆盖每条通路的 A/D 正常传输、背压、容量边界、复位、固定字段与三路并发；启用原生行覆盖（`ut_line_coverage=true`），按 `guide_doc/ut_coverage.md` 对当前签名全量的零点逐项审阅，不删 bin、不降 goal、不扩大排除范围。
- 退出约定：本次交付为验证报告，须如实报告已验证结果与局限（用户要求“Report verified outcomes and limitations”）；不将报告交付等同于完整硬件验收。硬件通过需所有 active 场景真实执行且比较通过、要求有独立依据、必验缺口关闭；当前 reset 合同与未导出字段保持 open/未证明并披露，不能写成整体通过。

## 行为清单（初始候选）

| 行为族 | 来源与依据状态 | 本层责任 | 关联要求 | 未证明/承接 |
|---|---|---|---|---|
| 三路 A 请求传输 | 草稿文档 + RTL 推断，inferred | 各缓冲 A 通道合法握手后按序输出并保持导出字段，背压期间稳定 | FBR-INT-01, FBR-INT-07, FBR-INT-08 | TL A 合法域与延迟/背压时序待确认 |
| 三路 D 响应传输 | 草稿文档 + RTL 推断，inferred | 各缓冲 D 通道按序输出并保持导出字段，ICacheCtrl 背压稳定、无 ready 通路恒接受 | FBR-INT-02, FBR-INT-09, FBR-INT-10 | TL D 合同、在途上限与无 ready 通路消费者前提待确认 |
| 固定字段生成 | RTL + Scala 推断，inferred | ICache A、InstrUncache A、ICacheCtrl D 的固定字段生成 | FBR-INT-03 | TL Get 字段合法性与未导出字段消费者要求待确认 |
| 在途复位 | 草稿文档，open | 复位对空/非空缓冲的清理与后续新事务 | FBR-INT-04 | 取消语义、生效沿与复位后行为待负责人确认 |
| 三路独立性 | 草稿文档 + RTL 推断，inferred | 一路的流量/背压不改变另一路的顺序、字段与完成 | FBR-INT-05 | 跨路并发边界待动态验证 |
| 容量与背压边界 | RTL 推断，inferred | 每路每方向候选容量 4，满时 ready 拉低不覆盖，排空后按序交付 | FBR-INT-06 | 容量上限、同拍读写与恢复时序合同待确认 |

### 来源归属与未分类项

现有 10 条要求 FBR-INT-01..10 均归入且仅归入一个行为族（G-A-TRANSPORT、G-D-TRANSPORT、G-FIXED-FIELDS、G-RESET、G-INDEPENDENCE、G-CAPACITY），无要求悬空。已读来源的归属与未分类留项如下，不以“其他”合并：

| 来源 | 归属 | 状态与说明 |
|---|---|---|
| `FrontendBridge/design__frontend_bridge.md` | G-FIXED-FIELDS、G-RESET | 草稿文档，仅作候选来源，basis 保持 inferred/open |
| `FrontendBridge/verification__frontend_bridge.md` | G-A-TRANSPORT、G-D-TRANSPORT、G-INDEPENDENCE | 草稿文档，仅作候选来源 |
| `FrontendBridge/FrontendBridge.sv` | G-A-TRANSPORT、G-D-TRANSPORT、G-FIXED-FIELDS | 顶层连线、导出端口与固定字段；RTL 观察不构成独立确认 |
| `FrontendBridge/ICacheBuffer.sv`、`ICacheCtrlBuffer.sv`、`InstrUncacheBuffer.sv` | G-A-TRANSPORT、G-D-TRANSPORT、G-FIXED-FIELDS | 三路缓冲固定/透传字段映射 |
| `FrontendBridge/Queue2_TLBundle*.sv` | G-CAPACITY、G-RESET | 两段 2 深 Queue2 串联结构、ready/valid 与指针复位逻辑 |
| `src/main/scala/xiangshan/mem/MemBlock.scala:200-339` | G-FIXED-FIELDS、G-A-TRANSPORT | 上游实例创建与 A 通道固定字段；集成/上层调度出域 |
| `FrontendBridge/ram_2x*.sv` | G-CAPACITY（存储支撑） | 存储队列条目，不单列为独立行为族 |
| `FrontendBridge/filelist.f` | 未分类留项：构建清单 | 非行为来源；不赋予功能或验证信用 |
| `ut_project/results/input_inventory.json` | 未分类留项：输入盘点记录 | 仅记录指纹与入口，非行为来源 |
| OBS-*（见“观察精度与未证明义务”） | 附着于对应行为族的观察缺口 | 非独立行为族；未导出字段与无 ready 通路保持未证明，不因未分类而豁免 |

### 检查点字段、有效相位与完成义务

- 有效采样相位：所有检查点在 reset=0 且 posedge clock 时按沿前（pre-edge）valid/ready/payload 判定；valid&&ready 的上升沿为唯一接受/交付事件；同拍全通道采样后统一记账，避免读取顺序影响。异步 reset 事件单独按 FBR-INT-04 处理。
- 字段范围：只比较顶层实际导出的字段（见“通路接口与字段映射”）；未导出字段（ICache A mask/data、ICacheCtrl A param/corrupt、InstrUncache A opcode/size/source/mask/data、ICache D param/size/sink、InstrUncache D opcode/param/size/sink）不纳入比较并保持 OBS 未证明。
- 独立比较器：每路每方向维护独立软件 FIFO 账本（输入握手沿快照入账、输出握手沿出账），expected 来自输入历史与固定字段规则表，不读取 DUT 内部状态或 RAM。
- 完成义务：所有 active 场景结束时已接受条目必须逐身份结清（账本为空），并在有界空闲窗口内确认无额外输出；背压窗口逐拍核对稳定；FBR-INT-04 在独立 reset 合同确认前不赋予通过信用。

| 检查点 | 要求 | 观察字段（导出） | 有效相位 | 独立比较器 | 完成义务 |
|---|---|---|---|---|---|
| C-A-TRANSPORT | FBR-INT-01 | in_a/out_a valid、ready、身份与顺序 | posedge, reset=0, pre-edge | 独立输入 FIFO 账本 | 三路 A 账本结清，有界窗口无额外输出 |
| C-A-FIELDS | FBR-INT-07 | out_a 透传字段 | out_a 握手沿 | 输入历史按身份逐字段 | 所有已接受请求字段比较一次 |
| C-A-BACKPRESSURE | FBR-INT-08 | out_a_valid、out_a_ready、out_a 导出 payload | 背压窗口每拍 + 恢复握手沿 | 逐拍稳定性比较器 + 账本 | 解除后背压期间已接受条目结清 |
| C-D-TRANSPORT | FBR-INT-02 | out_d/in_d valid、ready、身份与顺序 | posedge, reset=0, pre-edge | 独立响应 FIFO 账本 | 三路 D 账本结清，有界窗口无额外 in_d_valid |
| C-D-FIELDS | FBR-INT-09 | in_d 透传字段 | in_d 握手沿 / 无 ready 逐拍 | 输入历史按身份逐字段 | 所有已接受响应字段比较一次 |
| C-D-BACKPRESSURE | FBR-INT-10 | ICacheCtrl in_d_valid/ready/payload；无 ready 通路 in_d_valid/payload | 背压窗口每拍 + 握手沿 | 逐拍稳定性比较器 + 账本 | ICacheCtrl 恢复后结清；无 ready 通路逐拍对账 |
| C-FIXED-FIELDS | FBR-INT-03 | 三个输出方向的导出固定字段 | out_a/in_d 握手沿 | 固定字段规则表（inferred） | 导出固定字段均比较；未导出保持未证明 |
| C-RESET | FBR-INT-04 | reset 前后 valid/payload/ready | reset 沿前后与释放后 | 待独立 reset 合同确认 | open，确认前不计通过 |
| C-INDEPENDENCE | FBR-INT-05 | 三路同拍 in/out 握手与字段 | 同拍 posedge, reset=0 | 三路独立账本互相对照 | 三路账本均结清且无跨路影响 |
| C-CAPACITY | FBR-INT-06 | in_a_ready/out_a_valid 与 out_d_ready/in_d_valid 每拍及握手字段 | 空/未满/满/同拍读写边界 | 独立 FIFO 账本 | 满期间不接受不覆盖；恢复后全部结清 |

```yaml
kind: design
dut: FrontendBridge
behavior_groups:
  - id: G-A-TRANSPORT
    behavior: 三个缓冲的 A 通道在 in_a valid&&ready 握手沿接受请求，按接受顺序在 out_a 输出；背压期间 valid/payload 稳定，无丢失、重复或串路
    source: FrontendBridge/FrontendBridge.sv
    responsibility: 本层 FrontendBridge 三路 A 通道；TL 上层合法域、延迟与下游协议语义不属本层
    requirements: [FBR-INT-01, FBR-INT-07, FBR-INT-08]
  - id: G-D-TRANSPORT
    behavior: 三个缓冲的 D 通道在 out_d valid&&ready 握手沿接受响应，按接受顺序在 in_d 输出导出字段；ICacheCtrl 受 in_d_ready 背压时保持稳定，ICache/InstrUncache 无 in_d_ready 按恒接受观察
    source: FrontendBridge/FrontendBridge.sv
    responsibility: 本层 FrontendBridge 三路 D 通道；未导出字段与上层响应语义不属本层
    requirements: [FBR-INT-02, FBR-INT-09, FBR-INT-10]
  - id: G-FIXED-FIELDS
    behavior: ICache A、InstrUncache A、ICacheCtrl D 按 RTL/Scala 生成的固定字段输出，导出字段可观察，未导出字段保持未证明
    source: FrontendBridge/design__frontend_bridge.md#接口、配置与合法输入
    responsibility: 本层 FrontendBridge 固定字段生成；TL Get/响应字段合法性待确认
    requirements: [FBR-INT-03]
  - id: G-RESET
    behavior: 高有效异步复位对空/非空缓冲指针与在途条目的清理及复位后新事务行为
    source: FrontendBridge/design__frontend_bridge.md#依据与待确认问题
    responsibility: 本层 FrontendBridge 复位响应；取消语义、生效沿与复位后合同待负责人确认
    requirements: [FBR-INT-04]
  - id: G-INDEPENDENCE
    behavior: 三路缓冲相互独立，一路的流量、背压、满/停顿不改变其他路的顺序、导出字段与完成
    source: FrontendBridge/verification__frontend_bridge.md#要求到验证项
    responsibility: 本层 FrontendBridge 三路独立性；上层调度与共享资源不属本层
    requirements: [FBR-INT-05]
  - id: G-CAPACITY
    behavior: 每路每方向候选容量为 4 项（两条 2 深 Queue2 串联）；满时 ready 拉低、不覆盖已存条目，恢复消费后按序交付全部已接受条目
    source: FrontendBridge/Queue2_TLBundleA_7.sv#75-98
    responsibility: 本层 FrontendBridge 缓冲容量与握手边界；容量/时序合同待确认
    requirements: [FBR-INT-06]
requirements:
  - id: FBR-INT-01
    statement: 三个缓冲的 A 通道在 in_a valid&&ready 的时钟上升沿接受请求，按接受顺序从 out_a 以 valid&&ready 握手交付；已接受请求不丢失、不重复、不串路（不输出到其他缓冲）
    precondition: reset 已释放（reset=0）；上游遵守 valid/ready 协议，valid=1 且 ready=0 时保持 valid 与 payload 直到握手沿；仅使用顶层实际导出的 A 输入字段；不在未确认复位或非法 TL 编码下假设行为
    observation: 各缓冲 auto_*_in_a_valid/ready 与 auto_*_out_a_valid/ready 在真实握手沿的快照；三路独立账本的接受/交付顺序与身份
    timing: 不预设无独立合同依据的固定延迟；仅按实际握手沿记账；在下游最终 ready 的有限窗口内结清全部已接受请求
    source: FrontendBridge/verification__frontend_bridge.md#要求到验证项
    basis: inferred
    next_action: 向设计 owner 确认 TL A 通道合法输入域、每路在途上限与延迟/背压时序合同
  - id: FBR-INT-02
    statement: 三个缓冲的 D 通道在 out_d valid&&ready 的时钟上升沿接受响应，按接受顺序从 in_d 交付；已接受响应不丢失、不重复、不串路（不输出到其他缓冲）
    precondition: reset 已释放；下游在 out_d 遵守 valid/ready 协议；仅使用顶层实际导出的 out_d 输入字段
    observation: 各缓冲 out_d 与 in_d 真实握手沿快照与顺序；ICache/InstrUncache 无 in_d_ready，逐拍观察 in_d_valid/payload；独立响应 FIFO 账本
    timing: 不预设固定延迟；按实际握手沿记账；ICacheCtrl 受 in_d_ready 背压，ICache/InstrUncache 内部第二级恒接受
    source: FrontendBridge/verification__frontend_bridge.md#要求到验证项
    basis: inferred
    next_action: 向设计 owner 确认 TL D 响应合同、各缓冲在途上限与无 ready 通路的消费者恒接受前提
  - id: FBR-INT-03
    statement: 固定字段生成（导出字段）：ICache A 导出 opcode=4'h4、param=3'h0、size=3'h6、user_reqSource=5'h1、corrupt=1'h0，内部还固定 mask=32'hFFFFFFFF、data=256'h0 但未导出；InstrUncache A 导出 param=3'h0、corrupt=1'h0，内部固定 opcode=4'h4、size=2'h3、source=1'h0、mask=8'hFF、data=64'h0 但未导出；ICacheCtrl D 导出 param=2'h0、sink=1'h0、denied=1'h0、corrupt=1'h0
    precondition: 合法 A/D 事务通过对应通路；reset 已释放
    observation: 对应输出端口的导出固定字段在真实握手沿快照；未导出字段只能从 RTL/内部 RAM 推断，不在顶层观察范围
    timing: 在对应 out_a/in_d 真实握手沿观察；背压期间保持
    source: FrontendBridge/design__frontend_bridge.md#接口、配置与合法输入
    basis: inferred
    next_action: 向设计 owner 与协议 review 确认 TL Get/响应固定字段合法性（尤其 size/mask/source/opcode），并确认未导出字段消费者需求；确认前仅按 RTL 推断做一致性检查
  - id: FBR-INT-04
    statement: 高有效异步复位对空/非空缓冲状态、在途条目与复位后新事务的行为；取消范围、生效沿与复位后可见输出尚未由独立合同确认
    precondition: 缓冲为空或存在在途条目时施加 reset，含与时钟沿异步/同步两种可能；复位释放后发送新事务
    observation: reset 前后各 out_a_valid/out_a_bits、in_d_valid/in_d_bits、ready 端口与复位后新事务握手；RTL 中 reset 仅清空指针与 maybe_full，不清 RAM
    timing: 生效沿、取消范围与释放后恢复时间待确认；不得凭 RTL 实现推定合法取消语义
    source: FrontendBridge/design__frontend_bridge.md#依据与待确认问题
    basis: open
    next_action: 向设计/接口负责人确认复位生效沿、在途条目终态、复位期间输出要求与复位后新事务行为，并取得可引用的独立 reset 合同后补齐检查点
  - id: FBR-INT-05
    statement: 三路缓冲相互独立，一路的流量、背压、满/停顿不改变其他路的接受顺序、导出字段、完成与稳定性；三路及 A/D 方向可同时有合法事务与不同背压相位（含 A/D 交错）
    precondition: 三路同时有合法事务与不同背压相位；reset 已释放
    observation: 三路各自 in/out 握手快照与独立账本；同拍全通道采样
    timing: 各通道按自身合同完成，无跨路额外延迟保证；仅按各自实际握手记账
    source: FrontendBridge/verification__frontend_bridge.md#范围与假设
    basis: inferred
    next_action: 通过三路并发动态对照验证，并向设计 owner 确认三路无共享存储/仲裁资源约束
  - id: FBR-INT-06
    statement: 每路每方向的候选容量上限为 4 项（两条 2 深 Queue2 串联）；满时输入 ready 为 0，不接收新条目、不覆盖已存条目；下游消费后可在有限窗口内恢复接收并交付全部已接受条目
    precondition: reset 已释放；下游持续或间歇背压；上游遵守 valid/ready，不在 ready=0 时假设接受
    observation: in_a_ready/out_a_valid 与 out_d_ready/in_d_valid 在空、未满、满与同拍读写边界的握手和字段快照
    timing: 容量与同拍读写时序来自 RTL 结构推断，未由独立合同确认；仅在真实握手沿记账，不预设固定恢复延迟
    source: FrontendBridge/Queue2_TLBundleA_7.sv#75-98
    basis: inferred
    next_action: 向设计 owner 确认每路每方向在途容量上限、满时 ready 行为与同拍读写/吞吐合同；确认前容量 4 仅作候选边界
  - id: FBR-INT-07
    statement: 三路 A 通道 out_a 的透传导出字段（ICache 透传 source/address/user_alias；ICacheCtrl 透传 opcode/size/source/address/mask/data；InstrUncache 透传 address/user_memPageType_NC/user_memBackType_MM）与对应接受请求逐字段相同；固定字段按 FBR-INT-03；未导出字段不纳入顶层观察并保持未证明
    precondition: reset 已释放；合法 A 请求在 in_a 握手沿被接受；仅使用顶层实际导出的输入字段；背压期间上游保持 payload
    observation: 各 out_a 真实握手沿导出字段与独立输入历史按身份逐字段比较
    timing: 在 out_a 真实握手沿观察；背压期间 payload 保持
    source: FrontendBridge/FrontendBridge.sv
    basis: inferred
    next_action: 向设计 owner 确认 TL A 字段透传合同与未导出字段（ICache A mask/data、ICacheCtrl A param/corrupt、InstrUncache A opcode/size/source/mask/data）的消费者要求
  - id: FBR-INT-08
    statement: 三路 A 通道在 out_a_ready=0 且 out_a_valid=1 时 out_a_valid 不得撤销且 out_a 全部导出 payload 字段保持不变，直到 out_a_ready=1 的握手沿；背压解除后按序交付
    precondition: reset 已释放；下游可任意拉低 out_a_ready；上游遵守 valid/ready
    observation: out_a 每拍 valid/ready 与导出 payload；背压窗口逐拍比较
    timing: 背压期间持续保持；解除后按实际握手沿交付，不预设恢复延迟
    source: FrontendBridge/FrontendBridge.sv
    basis: inferred
    next_action: 向设计 owner 确认下游 A 背压合同与允许的等待上限
  - id: FBR-INT-09
    statement: 三路 D 通道 in_d 的透传导出字段（ICache 透传 opcode/source/denied/data/corrupt；ICacheCtrl 透传 opcode/size/source/data；InstrUncache 透传 source/denied/data/corrupt）与对应接受响应逐字段相同；固定字段按 FBR-INT-03；未导出字段不纳入顶层观察并保持未证明
    precondition: reset 已释放；合法 D 响应在 out_d 握手沿被接受；仅使用顶层实际导出的输入字段
    observation: 各 in_d 真实握手沿导出字段与独立输入历史按身份逐字段比较
    timing: 在 in_d 真实握手沿观察；背压期间 payload 保持
    source: FrontendBridge/FrontendBridge.sv
    basis: inferred
    next_action: 向设计 owner 确认 TL D 字段透传合同与未导出字段（ICache D param/size/sink、InstrUncache D opcode/param/size/sink）的消费者要求
  - id: FBR-INT-10
    statement: ICacheCtrl D 通道在 in_d_ready=0 且 in_d_valid=1 时 in_d_valid 不得撤销且导出 payload 保持不变直到握手沿；ICache 与 InstrUncache 无 in_d_ready 端口，内部第二级 io_deq_ready=1'h1，in_d_valid=1 的每拍按恒接受消费，消费者须每拍可接收（候选前提）
    precondition: reset 已释放；ICacheCtrl 消费者可任意拉低 in_d_ready；ICache/InstrUncache 消费者每拍可接收
    observation: ICacheCtrl in_d 每拍 valid/ready/payload；无 ready 通路逐拍 in_d_valid/payload
    timing: ICacheCtrl 背压期间保持；无 ready 通路恒接受
    source: FrontendBridge/FrontendBridge.sv
    basis: inferred
    next_action: 向设计 owner 确认 ICache/InstrUncache 无 in_d_ready 的消费者合同与反压能力要求
checkpoints:
  - id: C-A-TRANSPORT
    requirement: FBR-INT-01
    stimulus: 三路 A 通道分别发送可区分身份（address/source/user_alias 等导出字段组合唯一）的合法请求，覆盖单条、连续多条、out_a_ready 背压、满/空边界与三路并发；仅当 reset=0 且 posedge clock 时 in_a_valid&&in_a_ready 记为接受；上游 valid=1 且 ready=0 时保持 valid 与 payload
    observation: 在 posedge clock 沿前采样 in_a_valid/ready、out_a_valid/ready 与全部导出字段（ICache 的 source/address/user_alias；ICacheCtrl 的 opcode/size/source/address/mask/data；InstrUncache 的 address/NC/MM），逐拍记录三路 out_a 握手，同拍采集全通道
    comparison: 独立软件 FIFO 账本按接受顺序记录请求身份；在 out_a 真实握手沿按身份出队比较顺序；核对未接受请求不入账、已接受请求不丢失/不重复/不串路；完成义务为测试结束时三路账本均为空且在有界空闲窗口内无额外 out_a_valid 或输出；oracle 来自输入历史与 valid/ready 握手合同（inferred）
  - id: C-A-FIELDS
    requirement: FBR-INT-07
    stimulus: 三路 A 通道各发送多条合法请求，透传字段取互不相同的合法值（ICache 的 source/address/user_alias；ICacheCtrl 的 opcode/size/source/address/mask/data；InstrUncache 的 address/NC/MM），驱动 out_a_ready 完成输出握手；仅在 in_a 握手沿记接受
    observation: 在 out_a 真实握手沿沿前采样全部导出透传字段与身份；未导出字段（ICache mask/data、ICacheCtrl param/corrupt、InstrUncache opcode/size/source/mask/data）无顶层端口，不纳入观察
    comparison: 独立输入历史按身份逐字段比较 out_a 透传字段等于接受时快照；固定字段按 C-FIXED-FIELDS 规则另核；未导出字段按 OBS 清单保持未证明；完成义务为每个已接受请求的导出透传字段均被比较一次且账本结清
  - id: C-A-BACKPRESSURE
    requirement: FBR-INT-08
    stimulus: 三路 A 通道先接受至少 1 条合法请求（可至候选容量），在 out_a_valid=1 时拉低 out_a_ready 保持若干拍（覆盖 1 拍与多拍、不同相位）后恢复；上游合法驱动且不在 ready=0 时假设接受
    observation: 在 out_a 背压窗口每拍沿前采样 out_a_valid、out_a_ready 与全部导出 payload；记录恢复后的真实握手沿
    comparison: 独立逐拍比较器核对背压期间 out_a_valid 不撤销且全部导出 payload 字段逐拍不变，直到 out_a_ready=1 的握手沿；恢复后按独立账本顺序交付且无丢失/重复；完成义务为背压解除后全部已接受请求结清，有界空闲窗口内无额外输出
  - id: C-D-TRANSPORT
    requirement: FBR-INT-02
    stimulus: 在三路 out_d 注入可区分身份（ICache 的 opcode/source/denied/data/corrupt；ICacheCtrl 的 opcode/size/source/data；InstrUncache 的 source/denied/data/corrupt）的合法响应，覆盖连续响应、ICacheCtrl in_d_ready 背压、ICache/InstrUncache 无 in_d_ready 恒接受与 out_d 产生停顿；仅当 reset=0 且 posedge clock 时 out_d_valid&&out_d_ready 记为接受
    observation: 在 out_d 与 in_d 真实握手沿沿前采样 valid/ready 与全部导出字段；ICache/InstrUncache 无 in_d_ready，逐拍记录 in_d_valid/payload 并按每拍消费处理
    comparison: 独立软件响应 FIFO 账本按接受顺序出队比较 in_d 顺序与身份；核对未接受不记账、已接受响应不丢失/不重复/不串路；完成义务为三路账本结清且在有界空闲窗口内无额外 in_d_valid；未导出字段不比较并保持未证明
  - id: C-D-FIELDS
    requirement: FBR-INT-09
    stimulus: 三路 out_d 注入透传字段互不相同的合法响应（ICache 的 opcode/source/denied/data/corrupt；ICacheCtrl 的 opcode/size/source/data；InstrUncache 的 source/denied/data/corrupt），驱动输出握手
    observation: 在 in_d 真实握手沿沿前采样全部导出透传字段与身份；无 ready 通路逐拍采样 in_d_valid/payload；未导出字段（ICache D param/size/sink、InstrUncache D opcode/param/size/sink）无端口不观察
    comparison: 独立输入历史按身份逐字段比较 in_d 透传字段等于接受时快照；固定字段按 C-FIXED-FIELDS；未导出字段按 OBS 清单保持未证明；完成义务为每个已接受响应的导出透传字段均被比较一次且账本结清
  - id: C-D-BACKPRESSURE
    requirement: FBR-INT-10
    stimulus: ICacheCtrl D 通道先接受至少 1 条合法响应，在 in_d_valid=1 时拉低 in_d_ready 若干拍（覆盖 1 拍/多拍）后恢复；ICache/InstrUncache 每拍保持可接收以观察无 ready 通路恒接受
    observation: ICacheCtrl in_d 背压窗口每拍沿前采样 in_d_valid、in_d_ready 与全部导出 payload；ICache/InstrUncache 逐拍采样 in_d_valid/payload
    comparison: ICacheCtrl 核对 in_d_valid 不撤销、payload 逐拍不变直到 in_d_ready=1 的握手沿，恢复后按独立账本交付；无 ready 通路按每拍 in_d_valid 对账且不声称支持反压；完成义务为所有已接受响应结清、有界空闲窗口内无额外 in_d_valid
  - id: C-FIXED-FIELDS
    requirement: FBR-INT-03
    stimulus: 在 ICache A、InstrUncache A、ICacheCtrl D 发送合法事务并驱动输出握手，含背压；透传输入取不同值以确认固定字段不随输入改变
    observation: 在 out_a（ICache/InstrUncache）与 in_d（ICacheCtrl）真实握手沿沿前采样导出固定字段（ICache A 的 opcode/param/size/user_reqSource/corrupt；InstrUncache A 的 param/corrupt；ICacheCtrl D 的 param/sink/denied/corrupt）；未导出字段不观察
    comparison: 与独立固定规则表（inferred 自 RTL/Scala）逐字段比较（ICache A opcode=4'h4/param=3'h0/size=3'h6/user_reqSource=5'h1/corrupt=1'h0；InstrUncache A param=3'h0/corrupt=1'h0；ICacheCtrl D param=2'h0/sink=1'h0/denied=1'h0/corrupt=1'h0）并确认不随透传输入变化；完成义务为三个输出方向的导出固定字段均在真实握手沿比较，未导出字段按 OBS 清单保持未证明，独立 TL 合法性待合同确认
  - id: C-RESET
    requirement: FBR-INT-04
    stimulus: 合同确认前只可作有界探测且不记为通过；合同确认后在空/非空缓冲状态下于时钟沿同步或异步施加 reset，并随后发送新事务
    observation: reset 沿前后及释放后逐拍采样 out_a_valid/out_a 导出字段、in_d_valid/in_d 导出字段、in_a_ready/in_d_ready 与复位后新事务握手；RTL 观察 reset 仅清指针与 maybe_full 不清 RAM
    comparison: 待负责人确认取消语义、生效沿与复位后行为后定义；当前 basis=open，不得计为已完成检查；完成义务为取得独立 reset 合同并定义期望前不赋予通过信用
  - id: C-INDEPENDENCE
    requirement: FBR-INT-05
    stimulus: 三路及 A/D 方向并发发送不同身份事务并施加不同背压相位（含 A/D 交错、某路满/停顿而另一路持续传输），同拍驱动
    observation: 同拍 posedge 沿前采样三路各自 in/out 握手与导出字段快照，写入各自独立账本
    comparison: 每路独立账本按本路接受历史核对顺序、导出字段、背压稳定与完成，确认某路满/停顿不改变其他路账本（无串扰或额外延迟/丢失）；完成义务为三路账本均结清且对比无跨路影响
  - id: C-CAPACITY
    requirement: FBR-INT-06
    stimulus: 在每路每方向下游 ready=0 时连续送入超过候选容量 4 的可区分条目，记录 in_a_ready/out_d_ready 拉低时刻，再恢复下游 ready 排空；覆盖空、未满、满、同拍入出边界；仅握手沿接受
    observation: 每拍沿前采样 in_a_ready/out_a_valid 与 out_d_ready/in_d_valid 及真实握手沿字段；记录满时 ready=0 期间输入保持情况
    comparison: 与独立 FIFO 账本核对仅握手接受、ready=0 时不接受且不覆盖已存条目、恢复后按序交付全部已接受条目；容量 4 与同拍读写时序为 RTL 推断候选边界，独立合同确认前不声称合同正确性；完成义务为所有已接受条目结清且满期间未接受条目不入账
```

## 规格复核记录（3.4.2）

- 核对范围：原始草稿 `FrontendBridge/design__frontend_bridge.md`、`FrontendBridge/verification__frontend_bridge.md`（无独立输入文档，`documents={}`）；真实 RTL `FrontendBridge.sv`、`ICacheBuffer.sv`、`ICacheCtrlBuffer.sv`、`InstrUncacheBuffer.sv`、`Queue2_TLBundle*.sv`、`ram_2x*.sv`、`filelist.f`；`MemBlock.scala:200-339`；设计规格 6 个行为族、10 条要求、10 个检查点。
- 来源含义核对：草稿设计“三路独立保序、背压稳定、请求/响应守恒、非缓存固定字段合法性及 reset 边界、不是 Frontend 取指取消合同”逐项对应 FBR-INT-01/02/05/08/10、FBR-INT-03、FBR-INT-04 与出域声明；草稿验证 FBR-INT-01..04 的要求（独立/同时接受、入口与出口背压、字段合法性、reset 空/非空边界）均已覆盖并拆分为可独立判定要求；草稿“响应身份/配对”明确为本层仅保持导出身份字段（FBR-INT-09），配对/终结状态属上层（出域）。无原始文本输入文档，不补造逐行映射（3.4.1 按工作流跳过）。
- 实际修正：3.1 增补来源归属与未分类留项；3.2 将复合要求拆分为 FBR-INT-01..10 并同步行为族与检查点初稿；3.3 细化 10 个检查点的字段、沿前采样相位、独立账本比较器与完成义务；本阶段补充 A/D 交错与响应身份/配对边界、出域中的取指取消合同，并新增本复核记录。
- 待确认项（均保持 inferred/open，无 confirmed）：TL A/D 合法输入域与字段合法性（FBR-INT-01/02/03/07/09）；每路每方向容量与同拍读写合同（FBR-INT-06，容量 4 仅 RTL 推断）；复位生效沿、在途取消语义与复位后行为（FBR-INT-04，open）；未导出字段消费者要求（OBS-ICA-*/OBS-ICD-*/OBS-ICCA-*/OBS-IUA-*/OBS-IUD-*）；ICache/InstrUncache 无 in_d_ready 的消费者恒接受前提（OBS-IC-IN-D-READY、OBS-IU-IN-D-READY、FBR-INT-10）；固定字段 TL 语义（OBS-FIXED-SEMANTICS）。取得独立资料前不宣称独立正确性。

## 退出与残余（初始）

- 交付形式：验证报告，如实披露已验证结果、未验证范围与局限；不宣称硬件全部通过。
- 必验残余：FBR-INT-04 复位取消语义为 open，取得负责人确认前保持未证明；未导出字段（OBS-*，见“观察精度与未证明义务”）保持未证明并注明承接层；FBR-INT-06 容量 4 为 RTL 推断候选，待合同确认。
- 后续阶段：功能规格分析、静态分析、环境/模型/用例实现、原生覆盖审阅与最终复核按工作流继续补全；后续若取得独立接口/协议/reset 合同，应回补本规格的 basis/source 并同步受影响场景与检查点。
