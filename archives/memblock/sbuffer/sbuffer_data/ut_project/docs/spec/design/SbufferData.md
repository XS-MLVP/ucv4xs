
# SbufferData 设计规格

## 1. 本次任务与输入盘点

- DUT：`SbufferData`（RTL top `SbufferData`）；工程 `ut_project`；testbench `sbufferdata`；资料模式 `derive`。
- 输入盘点：已调用 `UTProject(action="inspect")` 与 `UTProject(action="scaffold")`，核对 `ut_project/results/input_inventory.json`，内容与 inspect 返回一致，保持原样不覆盖。
- 真实 RTL：`SbufferData/SbufferData.sv`（SHA-256 `8a973b1919634fbb75a4a4629dc32003a8eeca1cbaec079f214b14153c5e8f6e`）、`SbufferData/Sbuffer.scala`（SHA-256 `0193d035f93d2197eb04298f505d1787e3506941d430c0472ee37eaf8fa7f6da`）；`SbufferData/filelist.f` 仅列 `SbufferData.sv`。生成 RTL 头为 `CIRCT firtool-1.162.0-param`。
- 资料：inspect 返回 `documents: {}`。工作区随源码提供 `SbufferData/design__README.md`、`SbufferData/design__functional-points-sbuffer-data.md`、`SbufferData/verification__README.md`、`SbufferData/verification__sbuffer-data-20261024.md`，但前两份自述为“整理入口，设计确认待完成 / 依据来自 RTL 与已有验证合同”，历史报告绑定 `public-893e1580b` 等旧基线，均不是设计 owner 签核的独立微架构规格；因此本轮所有要求按 `inferred` 处理，不标 `confirmed`。
- 版本与基线：历史文档出现 `public-893e1580b`、`public-a0c2a26cb`、`public-e716c7658` 等基线，均不代表本次 RTL 已被独立复验；本次版本身份以输入清单中的两个 RTL 文件哈希为准，需独立规格时由操作者登记并重启核对。
- 构建与范围外依赖：`runtime_config.json` 中 `ut_native_build_recipe: null`、`ut_simulator: verilator`；inspect 未报告缺失构建输入，也未返回 `outside_review_count`（按 0 记录）。无审阅范围外构建依赖；若后续登记配方，需重新核对缺失文件与 `outside_review_files`。

## 2. DUT、端口与参数

`SbufferData` 是 MemBlock 中位于 StoreQueue 与 DCache 之间的 16 行写合并缓冲的数据/掩码阵列（Chisel 定义见 `SbufferData/Sbuffer.scala:97-189`，父块实例化见 `SbufferData/Sbuffer.scala:215`；生成 RTL 端口见 `SbufferData/SbufferData.sv:46-2111`）。

| 项 | 值 | 依据 |
|---|---|---|
| 时钟 `clock` | 上升沿采样 | `SbufferData.sv:47`；`always @(posedge clock)`（`SbufferData.sv:11057,15347`） |
| 复位 `reset` | 异步高有效，仅清 mask 与流水 valid，不清 data | `SbufferData.sv:48,15347-16421` |
| 行数 `StoreBufferSize` | 16 | `Sbuffer.scala:39-65,97-105`；`wvec` 与端口索引 0..15 |
| 写端口数 `EnsbufferWidth` | 2（`writeReq[0..1]`） | `Sbuffer.scala:100,133`；`SbufferData.sv:49-60` |
| 清理端口数 `NumDcacheWriteResp` | 1（`maskFlushReq[0]`） | `Sbuffer.scala:49,102`；`SbufferData.sv:61-62` |
| 每行 lane 数 `CacheLineVWords` | 4（16B/lane，64B cacheline） | `Sbuffer.scala:53,61-62`；输出端口 `lane=0..3` |
| 每 lane 字节数 `VDataBytes` | 16 | `Sbuffer.scala:63,103-104`；`io_dataOut_L_lane_byte` 为 8-bit |
| 写数据宽度 `VLEN` | 128 bit | `Sbuffer.scala:87`；`io_writeReq_*_bits_data[127:0]` |
| 写字节掩码宽度 | 16 bit | `Sbuffer.scala:86`；`io_writeReq_*_bits_mask[15:0]` |
| `vwordOffset` 宽度 | 44 bit（仅低 2 位选 lane） | `Sbuffer.scala:64,141,151`；`SbufferData.sv:53,59,15158` |
| 行级写使能 `wvec` | 16 bit 位图 | `Sbuffer.scala:84,136`；`SbufferData.sv:50,56` |
| 整行写 `wline` | 1 bit，忽略 `mask` 广播整行 | `Sbuffer.scala:89,152-156` |
| 输出 `dataOut` | 16 行 × 4 lane × 16 字节（1024 字节） | `Sbuffer.scala:103,187`；`SbufferData.sv:63-2110,22398-23421` |
| 输出 `maskOut` | 16 行 × 4 lane × 16 bit（1024 位） | `Sbuffer.scala:104,188`；`SbufferData.sv:2110,23422-24445` |
| 固定延迟 | 请求在上升沿被 s1 捕获，下一上升沿由 s2 提交到存储；捕获沿后输出不提前变化 | `Sbuffer.scala:117-161`；`SbufferData.sv:4177-4186,11057-11070,15154-15159,18887-18918` |

端口方向核对：`clock`、`reset`、`io_writeReq_0/1_*`、`io_maskFlushReq_0_*` 均为 input；`io_dataOut_*`、`io_maskOut_*` 均为 output（`SbufferData.sv:46-2111`）。无 `ready` 输出，写与清理均为 Valid-only。以上参数与端口由真实 RTL 与 Chisel 源码核对得到（`basis: inferred`），尚无独立配置/参数文档确认。

## 3. 责任边界与合法输入域

- **本 DUT 负责**：按 `writeReq`（两路、Valid-only、无 ready）对 16 行数据/掩码阵列做字节级 merge 与整行 `wline` 广播；按 `maskFlushReq` 清除指定行的全部 mask 位；复位清空所有 mask 并取消在途写；固定两拍后更新输出。
- **不由本 DUT 负责（上层 Sbuffer/父块承接）**：入队握手与 ready/valid 流控、行分配与 merge 行选择、`wvec` 在父块中的 one-hot 生成、tag/状态机/排空/replay、DCache 写回与响应匹配、`wline` 在父块仅由 `cbo.zero` 产生且 payload 为 0 的合法域约束。父块行为不构成本 DUT 的功能证据，本 DUT 通过也不代表父块、DCache 或 MemBlock 通过。
- **模块级合法输入域（inferred）**：`writeReq.valid=0` 不产生任何更新；`wvec`/`maskFlushReq.wvec` 在模块级允许多行位图（父块实际 one-hot，但模块合同不限制）；`vwordOffset[43:2]` 为 don't-care，仅 `[1:0]` 选择 lane；双端口同字节竞争时按生成 RTL 赋值顺序 1 号端口覆盖 0 号端口（`SbufferData.sv` 数据分支 `if (write_byte_1024) ... else if (write_byte)`），该优先级是模块级行为，不把同字节竞争当作父块常规并发域；`wline=1` 时忽略 `mask`，非零 payload 广播属于模块能力，但父块可达域仅零 payload，不能作为父块证据；复位期间除专门复位用例外不驱动新事务。
- **环境假设**：测试环境在复位释放后的空闲拍开始驱动；未写过的 `dataOut` 字节在 RTL 中无复位且可能未初始化（`SbufferData.sv` 数据寄存器无复位，仅 mask 有异步复位），比较器只比较模型标记为“已写入/已知”的字节，不能把未初始化值当预期；`maskOut` 复位后全部为 0 可直接比较。复位后 `dataOut` 不要求初始化，但已写入过的字节在 flush 后应保留（flush 只清 mask 不改 data）。

## 4. 观察点与观察精度

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-DATA-OUT | 全部数据字节 | 16×4×16×8 bit | `io_dataOut_0..15_0..3_0..15`（`SbufferData.sv:63-2109,22398-23421`） | 父块 `data(evictionIdx)` 写回 DCache（`Sbuffer.scala:705`） | 已导出，可完整观察 | 无需关闭；独立规格确认端口合同 | 本层 | 无 |
| OBS-MASK-OUT | 全部 mask 位 | 16×4×16×1 bit | `io_maskOut_0..15_0..3_0..15`（`SbufferData.sv:2110,23422-24445`） | 父块 `mask(evictionIdx)` 写回 DCache（`Sbuffer.scala:706`） | 已导出，可完整观察 | 无需关闭；独立规格确认端口合同 | 本层 | 无 |
| OBS-VWORD-OFFSET | lane 选择 | 44 bit 输入，仅 `[1:0]` 参与选择 | 输入端口完整 44 bit；RTL 捕获切片 `[1:0]`（`SbufferData.sv:15158` 等） | 父块传 `pa(PAddrBits-1,4)` 44 bit；lane 索引只需 2 bit | 有理由裁剪：高位不参与选择，低 2 位决定 lane | 独立规格确认高位 don't-care 与 lane 别名语义 | 本层 | 高位差异不能作为功能差异；不能据此声称验证了 44-bit 全地址 |
| OBS-UNINIT-DATA | 未写字节的 data | 数据寄存器无复位（`SbufferData.sv:11057-15153`） | `io_dataOut_*` 上电/复位后可能未定义 | 父块仅在对应 mask=1 时消费字节；测试模型需 known 账本 | 未验证：无复位且无独立初始化要求 | 独立规格确认未写字节无要求；模型维护 known 并只比较已知字节 | 本层/环境 | 不能把未写字节比较失败当 DUT 缺陷，也不能把跳过比较当已证明 |
| OBS-NO-BACKPRESSURE | 写/清理接受 | Valid-only，无 ready | `io_writeReq_*_valid`、`io_maskFlushReq_0_valid` | 父块按固定流水提交，不等待 DUT ready | 已确认无握手端口；接受语义由固定两拍延迟定义 | 独立规格确认固定延迟合同 | 本层 | 测试不得等待 ready；每拍输入都按合法请求提交 |
| OBS-WVEC-BITMAP | `wvec` 行位图 | 16 bit | 输入端口 `io_writeReq_*_bits_wvec` / `io_maskFlushReq_0_bits_wvec` | 父块 one-hot；模块允许任意位图 | 模块级允许多行，父块可达域另列 | 独立规格确认模块级位图与父块 one-hot 边界 | 本层/父块 | 多行广播是模块能力证据，不替代父块 one-hot 场景 |

## 5. 稳定行为组、要求与检查点

以下为从真实 RTL 与 Chisel 源码推导的稳定 `FG → FC → CK` 结构，全部 `basis: inferred`；设计 owner 签核独立规格并登记到 `runtime_options.ut_documents` 后，重启任务重新 `inspect` 核对再决定是否提升为 `confirmed`。后续验证规格中的场景必须引用这里声明的 `FC-` 与 `CK-`。

| 行为组 | 行为 | 要求 ID | 来源定位 |
|---|---|---|---|
| FG-WRITE | 字节掩码写 | FC-BYTE-MASK-WRITE | `Sbuffer.scala:133-161`；`SbufferData.sv:4177-4187,11057-11080,16423-16435` |
| FG-WRITE | 整行写广播 `wline` | FC-WLINE-BROADCAST | `Sbuffer.scala:150-156` |
| FG-WRITE | lane 选择（仅低 2 位） | FC-LANE-SELECT | `Sbuffer.scala:141,151`；`SbufferData.sv:15158` |
| FG-WRITE | `wvec` 行位图多行写 | FC-WVEC-MULTILINE | `Sbuffer.scala:136`；`SbufferData.sv:4178,7426` |
| FG-WRITE | 无效写不改变状态 | FC-INVALID-WRITE | `Sbuffer.scala:136-137`；`SbufferData.sv:4178` |
| FG-WRITE | 双端口同拍写入与同字节优先级 | FC-DUAL-PORT | `Sbuffer.scala:133-161`；`SbufferData.sv:11057-11070` |
| FG-WRITE | 连续写累积与部分覆盖 | FC-WRITE-ACCUM | `Sbuffer.scala:154-157`；`SbufferData.sv:16423-16424` |
| FG-FLUSH | 命中后按行清 mask 保 data | FC-FLUSH-LINE | `Sbuffer.scala:118-130`；`SbufferData.sv:18855-18886,16423-16424` |
| FG-FLUSH | 清理行位图多行生效 | FC-FLUSH-WVEC | `Sbuffer.scala:120`；`SbufferData.sv:18855-18886` |
| FG-FLUSH | 同拍清理与写组合 | FC-FLUSH-WRITE-CONCURRENT | `Sbuffer.scala:123-157`；`SbufferData.sv:16423-16424` |
| FG-FLUSH | 无效清理不生效 | FC-FLUSH-INVALID | `Sbuffer.scala:120`；`SbufferData.sv:18855-18856` |
| FG-RESET | 异步复位清 mask 并取消在途写 | FC-RESET | `Sbuffer.scala:109-115`；`SbufferData.sv:15347-16421` |
| FG-TIMING | 固定两拍提交延迟 | FC-TIMING-LATENCY | `Sbuffer.scala:137-138`；`SbufferData.sv:11057-11070,16423-16424,18887-18918` |
| FG-TIMING | 空闲保持 | FC-IDLE-STABLE | `Sbuffer.scala:187-188`；`SbufferData.sv:22398-24445` |
| FG-TIMING | 未初始化 data 字节不比较 | FC-DATA-UNINIT | `SbufferData.sv:11057-15153,18926-18955` |

```yaml
kind: design
dut: SbufferData
behavior_groups:
  - id: FG-WRITE
    behavior: 按两路 writeReq 对 16 行×4 lane×16 字节的 data/mask 阵列做字节级 merge 或整行广播
    source: SbufferData/Sbuffer.scala#L97-L161
    responsibility: 本层 SbufferData；入队握手、行分配与 wvec one-hot 生成由父块 Sbuffer 承接
    requirements: [FC-BYTE-MASK-WRITE, FC-WLINE-BROADCAST, FC-LANE-SELECT, FC-WVEC-MULTILINE, FC-INVALID-WRITE, FC-DUAL-PORT, FC-WRITE-ACCUM]
  - id: FG-FLUSH
    behavior: 按 maskFlushReq 清除指定行全部 mask 位并保留 data，可与同拍写组合
    source: SbufferData/Sbuffer.scala#L117-L130
    responsibility: 本层 SbufferData；DCache 响应到 wvec 的映射由父块 Sbuffer 承接
    requirements: [FC-FLUSH-LINE, FC-FLUSH-WVEC, FC-FLUSH-WRITE-CONCURRENT, FC-FLUSH-INVALID]
  - id: FG-RESET
    behavior: 异步复位清空全部 mask 并取消在途写，不复位 data 阵列
    source: SbufferData/SbufferData.sv#L15347-L16424
    responsibility: 本层 SbufferData；复位脉冲生成与复位后上层状态由父块/环境承接
    requirements: [FC-RESET]
  - id: FG-TIMING
    behavior: 固定两拍提交延迟、空闲保持与未初始化数据观察边界
    source: SbufferData/Sbuffer.scala#L132-L161
    responsibility: 本层 SbufferData；消费者 Sbuffer 负责采样与写回
    requirements: [FC-TIMING-LATENCY, FC-IDLE-STABLE, FC-DATA-UNINIT]
requirements:
  - id: FC-BYTE-MASK-WRITE
    statement: 对 writeReq 置位行，仅当 lane 选择匹配且 mask[b]=1 时，把 payload 对应字节写入 data 并将 mask 置 1；未选中行、lane、字节保持原值
    precondition: writeReq.valid=1，wvec 为 16 位行位图且目标行置位；wline=0；vwordOffset[1:0] 选目标 lane；mask 为任意 16 位
    observation: dataOut[line][lane][byte] 与 maskOut[line][lane][byte]，16×4×16 个字节与 1024 个 mask 位均由导出端口直接观察
    timing: 请求在捕获上升沿进入 s1，下一上升沿由 s2 提交；捕获沿后输出不提前变化
    source: SbufferData/Sbuffer.scala#L133-L161; SbufferData/SbufferData.sv#L4177-L4187,L11057-L11080,L16423-L16435
    basis: inferred
    next_action: 设计 owner 登记签核的 SbufferData 规格后重启任务重新 inspect 核对并决定是否提升为 confirmed
  - id: FC-WLINE-BROADCAST
    statement: wline=1 时忽略 mask，把 128-bit payload 的 16 字节复制到目标行全部 4 个 lane，并把该行 64 个 mask 位全部置 1
    precondition: writeReq.valid=1，目标行 wvec 置位，wline=1；payload 可为零或任意非零（模块级能力，父块可达域仅零）
    observation: 目标行 4 个 lane 的全部 data 字节与 64 个 mask 位；其余行不变
    timing: 与写请求相同的固定两拍延迟，捕获沿后输出不提前变化
    source: SbufferData/Sbuffer.scala#L150-L156; SbufferData/SbufferData.sv#L4185-L4187,L11057-L11061,L16423-L16424
    basis: inferred
    next_action: 设计 owner 登记签核规格并确认非零 payload 是否属于模块级合同及父块零 payload 边界
  - id: FC-LANE-SELECT
    statement: vwordOffset[1:0] 选择 4 个 16B lane 之一；vwordOffset[43:2] 不参与选择，相同低 2 位但高位不同的写落在同一 lane
    precondition: writeReq.valid=1，wline=0；mask 对应位为 1
    observation: 目标 lane 的 dataOut/maskOut 变化，其余 3 个 lane 不变；对比不同高位取值的结果
    timing: 固定两拍延迟；lane 在捕获沿从 vwordOffset[1:0] 锁存
    source: SbufferData/Sbuffer.scala#L141,L151; SbufferData/SbufferData.sv#L15158,L4177-L4187
    basis: inferred
    next_action: 设计 owner 确认高位 don't-care 与 lane 别名属于模块合同
  - id: FC-WVEC-MULTILINE
    statement: wvec 为行级位图；同一请求可同时更新所有置位行，未置位行完全不受影响
    precondition: writeReq.valid=1；wvec 为任意非零 16 位位图（模块级允许多行；父块实际 one-hot）
    observation: 所有置位行的 dataOut/maskOut 按同一 payload 更新，其余行保持
    timing: 每个置位行独立走相同固定两拍流水
    source: SbufferData/Sbuffer.scala#L136; SbufferData/SbufferData.sv#L4177-L4178,L7425-L7426
    basis: inferred
    next_action: 设计 owner 确认模块级多位图合法域与父块 one-hot 责任边界
  - id: FC-INVALID-WRITE
    statement: writeReq.valid=0 时，即使 wvec、mask、data、vwordOffset、wline 任意，也不更新任何行
    precondition: writeReq.valid=0，其余 payload 任意
    observation: 全部 1024 个 mask 位与已知 data 字节在请求拍及其后保持
    timing: 无效请求不进入 s1/s2 流水，不产生延迟副作用
    source: SbufferData/Sbuffer.scala#L136-L137; SbufferData/SbufferData.sv#L4177-L4178
    basis: inferred
    next_action: 设计 owner 登记签核规格后重新核对
  - id: FC-DUAL-PORT
    statement: 两个 writeReq 端口同一拍可各自写入；不同行、不同 lane、同一 lane 不重叠字节互不破坏；同一字节被两端口同时写时 1 号端口覆盖 0 号端口
    precondition: writeReq_0 与 writeReq_1 同拍有效；wvec 与 mask 可重叠
    observation: 合并后的 dataOut/maskOut；重点检查重叠字节最终值与未重叠字节
    timing: 两端口在同一提交沿生效，最终值由端口优先级决定
    source: SbufferData/Sbuffer.scala#L133-L161; SbufferData/SbufferData.sv#L11057-L11070,L15154-L15165,L15250-L15255
    basis: inferred
    next_action: 设计 owner 确认同字节端口优先级是否为模块合同要求及父块合法并发域
  - id: FC-WRITE-ACCUM
    statement: 同一行不同 lane 的连续写累积 mask；同一 lane 的后续写只替换其 mask 覆盖字节，未覆盖字节的 data 与 mask 保持
    precondition: 复位后同一行连续多拍 writeReq，wline=0；后写 mask 可为子集或不同 lane
    observation: 每次提交后的整行 4×16 mask 与已知 data 字节
    timing: 各请求分别按固定两拍延迟依次提交，后写覆盖其命中字节
    source: SbufferData/Sbuffer.scala#L154-L157; SbufferData/SbufferData.sv#L11057-L11070,L16423-L16435
    basis: inferred
    next_action: 设计 owner 登记签核规格后重新核对
  - id: FC-FLUSH-LINE
    statement: maskFlushReq 置位的行在两拍后清空该行全部 64 个 mask 位，data 保持最后一次写入值；未置位行不变
    precondition: maskFlushReq.valid=1，wvec(line)=1；该行已有写入或 mask 非零
    observation: 目标行 4 个 lane 的全部 maskOut 为 0，已知 dataOut 字节仍等于写入值；其余行不变
    timing: 清理请求在捕获上升沿锁存，下一上升沿提交清 mask；捕获沿后输出不提前变化
    source: SbufferData/Sbuffer.scala#L118-L130; SbufferData/SbufferData.sv#L18855-L18886,L16423-L16424
    basis: inferred
    next_action: 设计 owner 登记签核规格后重新核对
  - id: FC-FLUSH-WVEC
    statement: maskFlushReq.wvec 为行级位图，可同拍清理多行；16 个行槽均可独立清理
    precondition: maskFlushReq.valid=1；wvec 为任意非零 16 位位图（父块实际 one-hot）
    observation: 所有置位行 maskOut 清零，未置位行保持
    timing: 各置位行独立按固定两拍延迟清理
    source: SbufferData/Sbuffer.scala#L120; SbufferData/SbufferData.sv#L18855-L18886
    basis: inferred
    next_action: 设计 owner 确认模块级多位图合法域与父块 one-hot 责任边界
  - id: FC-FLUSH-WRITE-CONCURRENT
    statement: 同一行同拍既有清理又有写时，先清空整行 mask，再按写请求置位被写字节的 mask；data 保留并更新被写字节。清理与写作用于不同行时互不影响
    precondition: maskFlushReq.valid=1 且写请求 valid=1 同拍有效；wvec 可同行或异行
    observation: 提交后的整行 maskOut 为清理后 0 再按写 mask/wline 置位；dataOut 保留未写字节并更新被写字节
    timing: 清理与写在同一提交沿生效，清理优先、写置位覆盖
    source: SbufferData/Sbuffer.scala#L123-L157; SbufferData/SbufferData.sv#L16423-L16424
    basis: inferred
    next_action: 设计 owner 登记签核规格后重新核对清理与写的优先级合同
  - id: FC-FLUSH-INVALID
    statement: maskFlushReq.valid=0 时 wvec 不产生清理效果
    precondition: maskFlushReq.valid=0，wvec 任意
    observation: 全部 maskOut 位保持
    timing: 无效清理不进入清理流水
    source: SbufferData/Sbuffer.scala#L120; SbufferData/SbufferData.sv#L18855-L18856
    basis: inferred
    next_action: 设计 owner 登记签核规格后重新核对
  - id: FC-RESET
    statement: 异步复位清空所有行所有 lane 的 mask；复位清 s2 在途有效标志与清理标志，在途写与在途清理被取消，不在复位释放后写回；data 阵列不复位
    precondition: reset 上升沿；复位前可存在在途写或非零 mask
    observation: 复位期间及释放后 maskOut 全 0；复位后继续写新数据时旧 payload 不出现；已写 data 字节复位后不要求保持或清零
    timing: reset 异步生效；清 mask 与流水标志立即生效，data 保持原值
    source: SbufferData/Sbuffer.scala#L109-L115; SbufferData/SbufferData.sv#L15347-L16421
    basis: inferred
    next_action: 设计 owner 确认复位生效沿、在途写取消语义与 data 无复位要求
  - id: FC-TIMING-LATENCY
    statement: 写请求与清理请求都在捕获上升沿进入 s1，在下一上升沿由 s2 提交到存储；捕获沿后输出不得提前变化
    precondition: 合法请求在捕获沿前驱动并在捕获沿有效
    observation: 捕获沿后与提交沿后的 dataOut/maskOut 快照
    timing: 捕获沿（第 1 上升沿）不更新存储；提交沿（第 2 上升沿）更新
    source: SbufferData/Sbuffer.scala#L137-L138; SbufferData/SbufferData.sv#L11057-L11070,L16423-L16424,L18887-L18918
    basis: inferred
    next_action: 设计 owner 登记签核规格后重新核对固定延迟定义
  - id: FC-IDLE-STABLE
    statement: 没有有效请求时，dataOut/maskOut 保持上一拍值，不自发变化
    precondition: 无有效 writeReq 与 maskFlushReq，且无在途提交
    observation: 连续空闲拍的 dataOut/maskOut 与上一拍快照完全一致
    timing: 空闲拍每个上升沿后保持
    source: SbufferData/Sbuffer.scala#L187-L188; SbufferData/SbufferData.sv#L22398-L24445
    basis: inferred
    next_action: 设计 owner 登记签核规格后重新核对
  - id: FC-DATA-UNINIT
    statement: 未写入过的 dataOut 字节无复位、初始值未定义；验证只比较模型标记为已知的字节，不得把未初始化值当预期或当缺陷
    precondition: 复位后未对某字节执行有效写
    observation: dataOut 对应字节无确定预期；maskOut 对应位为 0
    timing: 从复位到首次有效写之前均不比较该字节
    source: SbufferData/SbufferData.sv#L11057-L15153,L18926-L18955; SbufferData/Sbuffer.scala#L107
    basis: inferred
    next_action: 设计 owner 确认未初始化 data 无功能要求；模型维护 known 账本并记录比较边界
checkpoints:
  - id: CK-BYTE-MASK-WRITE
    requirement: FC-BYTE-MASK-WRITE
    stimulus: 复位后对目标行、目标 lane 发送 mask 为全 0、单字节、多字节与全 1 的 writeReq（wline=0）
    observation: 捕获沿与提交沿后采样目标行/ lane 及其余未选位置的 dataOut/maskOut
    comparison: 与按输入历史维护的字节级 data/mask/known 模型逐字节比较：捕获沿后输出应不变，提交沿（下一上升沿）后目标位置精确更新、未选行/lane/字节保持；未写字节不比较。提交沿后仍无预期更新即判定响应丢失/失败
  - id: CK-WLINE-BROADCAST
    requirement: FC-WLINE-BROADCAST
    stimulus: 发送 wline=1 且 mask 为部分或全 0、payload 为零与非零的 writeReq
    observation: 目标行 4 个 lane 的全部 dataOut 字节与 maskOut 位，以及其余行
    comparison: 与模型比较：捕获沿后输出不变，提交沿后整行 64 个 mask 全 1、4 个 lane 字节等于 payload 对应字节、其余行不变；提交沿后未出现整行广播即判定响应丢失/失败
  - id: CK-LANE-SELECT
    requirement: FC-LANE-SELECT
    stimulus: 对同一行分别用低 2 位相同、高位不同的 vwordOffset 写入不同 payload，并遍历 4 个低 2 位取值
    observation: 提交后 4 个 lane 的 dataOut/maskOut
    comparison: 与模型比较：捕获沿后输出不变，提交沿后仅低 2 位选中 lane 更新、高位变化不改变 lane 选择；若选中 lane 错误或提交沿未出现更新即失败
  - id: CK-WVEC-MULTILINE
    requirement: FC-WVEC-MULTILINE
    stimulus: 发送 wvec 置位两行及多行的 writeReq，覆盖不同行组合
    observation: 所有置位行与未置位行的 dataOut/maskOut
    comparison: 与模型比较：捕获沿后输出不变，提交沿后所有置位行同步更新、未置位行完全不变；提交沿后任一置位行未更新或未置位行被改即失败
  - id: CK-INVALID-WRITE
    requirement: FC-INVALID-WRITE
    stimulus: valid=0 且 wvec/mask/data/wline 任意非零的 writeReq
    observation: 请求拍及后续空闲拍的 dataOut/maskOut 快照
    comparison: 与模型比较全部 1024 mask 位与已知 data 字节在请求拍及后续空闲拍保持不变；若请求后两拍内出现任何更新即判定无效写产生副作用/失败
  - id: CK-DUAL-PORT
    requirement: FC-DUAL-PORT
    stimulus: 两端口同拍有效，分别覆盖异行、同行异 lane、同 lane 不重叠字节与同字节重叠
    observation: 提交后合并的 dataOut/maskOut
    comparison: 与模型比较：捕获沿后输出不变，提交沿后非重叠字节各自生效、同字节最终值等于 1 号端口 payload；提交沿后合并结果不符即失败
  - id: CK-WRITE-ACCUM
    requirement: FC-WRITE-ACCUM
    stimulus: 同一行连续多拍写入覆盖 4 个 lane 与部分 mask 子集
    observation: 每拍提交后的整行 maskOut 与已知 dataOut 字节
    comparison: 与模型比较：每拍请求在其提交沿后 mask 累积、后写覆盖其命中字节且不清除未命中字节；任一提交沿后值不符即失败
  - id: CK-FLUSH-LINE
    requirement: FC-FLUSH-LINE
    stimulus: 先写入目标行使其 mask 非零，再发送 maskFlushReq 单行有效
    observation: 提交后目标行与其余行的 maskOut 及已知 dataOut
    comparison: 与模型比较：捕获沿后输出不变，提交沿后目标行 64 个 mask 清 0、已知 data 字节保留、其余行不变；提交沿后 mask 未清零或 data 被改即失败
  - id: CK-FLUSH-WVEC
    requirement: FC-FLUSH-WVEC
    stimulus: 发送 maskFlushReq.wvec 置位两行、多行及全 16 行的清理请求
    observation: 所有行 maskOut 与已知 dataOut
    comparison: 与模型比较：捕获沿后输出不变，提交沿后所有置位行 mask 清 0、未置位行保持、data 不变；任一置位行未清或未置位行被清即失败
  - id: CK-FLUSH-WRITE-CONCURRENT
    requirement: FC-FLUSH-WRITE-CONCURRENT
    stimulus: 同拍发送 maskFlushReq 与 writeReq，覆盖同行与异行、mask 部分置位与 wline
    observation: 提交后整行 maskOut 与已知 dataOut
    comparison: 与模型比较：捕获沿后输出不变，提交沿后同行先清后写（未写字节 mask=0、被写字节 mask=1）、异行互不影响、data 保留并更新被写字节；提交沿后结果不符即失败
  - id: CK-FLUSH-INVALID
    requirement: FC-FLUSH-INVALID
    stimulus: maskFlushReq.valid=0 且 wvec 任意非零
    observation: 请求拍及后续拍的 maskOut 快照
    comparison: 与模型比较全部 mask 位在请求拍及后续空闲拍保持不变；若请求后两拍内出现任何 mask 变化即判定无效清理产生副作用/失败
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: 在空闲、mask 非零、写或清理在途时分别施加 reset
    observation: 复位期间与释放后的 maskOut、dataOut，以及复位后新写入的结果
    comparison: 与模型比较：复位期间及释放后 mask 全 0、旧在途请求不写回、复位后新写数据按预期出现；释放并等待一个提交窗口后仍有旧 payload 写回或 mask 非 0 即失败
  - id: CK-TIMING-LATENCY
    requirement: FC-TIMING-LATENCY
    stimulus: 在已知空闲状态前驱动合法写/清理请求
    observation: 捕获沿后与提交沿后的 dataOut/maskOut 快照
    comparison: 与模型比较：捕获沿后输出必须不变、提交沿后精确出现预期更新；捕获沿提前变化或提交沿未出现预期更新即判定时序失败/响应丢失
  - id: CK-IDLE-STABLE
    requirement: FC-IDLE-STABLE
    stimulus: 在无请求且无在途提交时保持多拍空闲
    observation: 连续空闲拍的 dataOut/maskOut
    comparison: 与上一拍快照逐字节逐位比较保持相等：连续空闲拍每个上升沿后 dataOut/maskOut 均一致；任一拍自发变化即失败
  - id: CK-DATA-UNINIT
    requirement: FC-DATA-UNINIT
    stimulus: 复位后仅写部分字节，保留其他字节未写
    observation: 已写字节与未写字节的 dataOut，以及对应 maskOut
    comparison: 仅比较模型 known 账本标记为已知的字节；未写字节不比较且不据此判错，但对应 maskOut 必须为 0；未写字节 mask 非 0 或已写字节不符即失败
```

### 3.4.2 来源、要求与检查点复核记录

- 核对范围：无独立登记文档（inspect `documents: {}`），以工作区真实源文件 `SbufferData/Sbuffer.scala:97-189` 与 `SbufferData/SbufferData.sv:46-2111,4177-4187,11057-11080,15154-15165,15347-16435,18855-18920,22398-24445` 为原文依据，对照 4 个 FG、15 条 FC 与 15 个 CK 的含义、归属与可执行判据。
- 一致性结论：15 条 FC 全部唯一归入 FG-WRITE/FG-FLUSH/FG-RESET/FG-TIMING，无遗漏或“其他”兜底；每条 FC 的 statement/precondition/observation/timing 与对应 CK 的 stimulus/observation/comparison 描述同一行为与同一合法域；捕获沿不更新、提交沿更新、mask 清理与写同拍时写置位优先、双端口字节合并与端口 1 优先、异步复位清 mask 与流水标志而不复位 data 均与生成 RTL 行级一致。
- 实际修正：为 3.3 全部 15 个 CK 的 comparison 补充捕获沿/提交沿相位与有界完成/响应丢失判据；为 FC-WLINE-BROADCAST、FC-WRITE-ACCUM、FC-TIMING-LATENCY 的 source 补齐数据/掩码提交行段（`SbufferData.sv:11057-L11070`、`16423-16424`），同步更新对应表格来源；未改变任何 requirement/checkpoint 的 ID 或归属。
- 未做逐行映射：`UTProject(action="inspect")` 返回 `documents: {}`，无 `.md/.txt/.rst`/PDF 文本原文可映射，按流程跳过 `functional_line_mapping_gap_analysis`，不补造映射。
- 待确认项：全部 FC 仍为 `basis: inferred`（缺设计 owner 签核的独立 SbufferData 规格）；复位在途取消边界、双端口同字节优先级、`wline` 非零 payload、`vwordOffset` 高位 don't-care 四项需独立资料确认；确认前不计作 hardware PASS。

## 6. 主要风险与未决项

1. **缺少独立签核规格**：inspect `documents: {}`，现有资料自述派生/待确认，全部要求只能标 `inferred`；关键 expected 若后续无法由独立资料确认，需保留 `open`/INCOMPLETE，不伪造 `confirmed`。`next_action`：由设计 owner 提供并登记独立 SbufferData 规格（`runtime_options.ut_documents`），重启任务后重新 `inspect` 核对。
2. **复位边界**：RTL 异步复位清 mask、清 s2 在途标志但不复位 data 寄存器与 line_write_buffer；复位取消在途写的语义目前仅由 RTL 推断，需独立确认复位生效沿、在途写取消和 data 未初始化要求。
3. **双端口同字节优先级**：来自生成 RTL 赋值顺序（端口 1 覆盖端口 0），属于实现推断；需确认模块合同是否要求该优先级，以及父块合法并发域是否排除同字节重叠。
4. **`wline` 非零 payload**：模块 RTL 接受任意 payload，但父块只发零 payload；需区分“模块能力验证”和“父块可达行为证据”，不得混用。
5. **`vwordOffset` 高位 don't-care**：44 位中仅低 2 位参与 lane 选择，其余高位别名行为需在合法域中明确，避免把端口压力当生产可达。
6. **工具/构建边界**：无登记原生构建配方（`ut_native_build_recipe: null`）；首次构建需按真实 RTL 调用 `BuildToffeeDUT` 并记录成功回执。生成 RTL 的 `initial` 块仅时间 0 执行，其中 `if(reset)` 的另一分支不可由运行期激励到达，后续覆盖审阅需按工具边界归因，不得删分母或伪造命中。
7. **未初始化输出**：`dataOut` 未写字节不可比较，模型需维护 known 账本，避免假通过或假失败。

## 7. 覆盖目标与退出条件

- **功能覆盖**：后续阶段为每个 planned 行为/结果域建立覆盖组与 bin；只在实际比较成功后采样，保留全部已定义 bin 的分母，不因未命中删除 bin、降低 goal、缩小交叉或扩大排除范围。
- **原生覆盖**：Verilator 启用行覆盖（`ut_line_coverage: true`），后续用 `CoverageInfo` 审阅本轮原生行/分支/toggle 零点并逐项归因；缺口区分缺要求、缺用例、缺观察或有依据的不适用，不把“未命中”直接当 PASS。
- **退出条件（两种交付口径）**：
  - **A. 必须硬件通过**：所有 active 场景在真实 DUT 上执行并完成独立预期比较；所有 planned `ut_check` 单元通过，或真实 FAIL 已按 `docs/bugs/open` 与波形证据正确归因（非设施错误）；无 `assert False`/空模板；所有 required 覆盖达标或有依据的残余关闭；未确认要求（`inferred/open`）已由独立资料关闭或明确阻断。未满足时不得声称硬件通过。
  - **B. 可如实披露未完成范围的报告交付**：当独立规格缺失、必验项未完成、覆盖缺口或真实 FAIL 尚未关闭时，可以交付报告，但必须逐项写明已测/未测场景、通过/失败计数、`inferred/open` 要求、覆盖缺口与残余责任及关闭条件，不得把报告交付写成硬件通过或“没有 bug”。本阶段仅做输入准备与范围约定，不提前编写全量用例、不声称已验证。
