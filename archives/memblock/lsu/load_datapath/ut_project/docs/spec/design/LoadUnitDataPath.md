
# LoadUnitDataPath 设计规格

## 范围与来源

本规格对应 Toffee UT 工程 `ut_project`。当前输入准备路径为 `derive`：`UTProject(action="inspect")` 返回 `document_mode: derive` 且 `documents: {}`，启动时工作区没有登记为独立需求文档的规格；原文 README 引用的 `contracts/load-datapath.md` 未随本次工作区提供。本轮实际可用输入如下（`ut_project/results/input_inventory.json` 已核对，指纹与文件一致）：

| 资料 | 路径与指纹 | 用途与可信边界 |
|---|---|---|
| 生成 RTL | `LoadUnitDataPath/LoadUnitDataPath.sv`，716 行，SHA-256 `cf1a96805b4f961f16064d1d80f4514aef80fd08d8f9441d2bc4fda90d52e9d7` | 本 DUT 的唯一可执行实现；只能支持 inferred 候选行为，不能成为独立正确性依据 |
| Chisel 源逻辑 | `LoadUnitDataPath/NewLoadUnit.scala`，2405 行，SHA-256 `02e6616754d9c8a414fcb56357c8f9d77e2ffa3f9f9432a2af38c4fae5e1bf05` | `LoadUnitDataPathMeta`/`LoadUnitDataPath` 在 1921–2033 行；`NewLoadUnit` 在 2108 行实例化 `dataPath`，`:2123`、`:2233-2245` 给出真实端口连接。与生成 RTL 同源，仍非独立需求 |
| 验证侧整理说明 | `LoadUnitDataPath/design__load-datapath.md`、`design__README.md`、`verification__README.md` | 验证侧由 RTL/固定源码整理的候选说明，未声明设计 owner 批准；只用于交叉核对，不构成 `confirmed` 来源 |
| 构建与工程入口 | `ut_project/workspace.json`、`toffee.toml`、`pytest.ini`、`results/input_inventory.json` | DUT `LoadUnitDataPath`，testbench `loadunitdatapath`，environment `env/__init__.py`，tests `tests`，design/verification spec 路径已登记 |

因此本设计文档中的行为要求一律保持 `inferred`；尚未确定的关键点保持 `open` 并写 `next_action`，取得启动时已提供的独立设计资料并重启后才可改为 `confirmed`。仅从 RTL 或同源 Scala 推断的结果不能成为独立正确性证明。

## DUT、参数与版本

- **DUT / top**：`LoadUnitDataPath`（`LoadUnitDataPath/LoadUnitDataPath.sv:46`）。
- **版本**：CIRCT `firtool-1.162.0-param` 生成的 `soc-split/rtl/LoadUnitDataPath.sv` 固定副本；上游源逻辑为工作区 `NewLoadUnit.scala` 的 `LoadUnitDataPath` 类（`:1896`、`:1930-2033`），层次位置为 `XSTop.core_with_l2.core.memBlock.inner_LoadUnit_0.dataPath`（来自验证侧 README，作为候选映射）。
- **参数**：RTL 模块无参数/宏配置，位宽固定：数据 128 位（VLEN=128，16 字节），`bankOffset` 4 位（`DCacheVWordOffset`），`fuOpType` 12 位，forward mask 每字节 1 位（16 路）。
- **端口**：输入 `clock`、`reset`；`io_s1Meta_{valid,bits_bankOffset[3:0],bits_fuOpType[11:0],bits_fpWen,bits_isNCReplay,bits_isMMIOReplay,bits_isUnalignHead}`；五组 forward 响应 `io_s2SqForwardResp` / `io_s2SbufferForwardResp` / `io_s2UncacheForwardResp`（以上含 16 位 mask 与 16×8 位 data）、`io_s2MSHRForwardResp`（同）、`io_s2TLDForwardResp_{valid,forwardData}`；原始数据 `io_s2UncacheBypassResp_bits_data[127:0]`、`io_s2DCacheResp_bits_data[127:0]`。输出仅 `io_s3ShiftData[127:0]` 与 `io_s3ShiftAndExtData[127:0]`；没有 ready/valid 等握手输出，是固定延迟流水。
- **流水与复位（inferred）**：`s2Valid <= s1Meta.valid`；`s2Meta_*` 仅在 `s1Meta.valid` 时更新；`isUnalignTail <= s2Meta.isUnalignHead & s2Valid`；`unalignHeadBankOffset <= s2Meta.bankOffset`（当 `s2Meta.isUnalignHead & s2Valid`）；`s3Valid <= s2Valid`；`s3Data`、`s3IsUnalignTail`、`s3RdataTypeOH_*`、`s3RdataSelByOffset_*`、`s3TailRdataSelByHeadOffset_*` 仅在 `s2Valid` 时更新；`s4ShiftHead <= s3ShiftHead` 仅在 `s3Valid` 时更新。`reset` 异步高有效，只清 `s2Valid`、`isUnalignTail`、`s3Valid`；其余寄存器依赖生成 RTL 的 `ENABLE_INITIAL_REG_`/`RANDOMIZE_REG_INIT` 初始块，因此 payload 只在对应有效拍比较。
- **输出有效拍（inferred）**：从 `s1Meta_valid` 被采样起，目标事务在 2 拍后的 `s3` 阶段输出；DUT 未导出内部 `s3Valid`，测试侧必须用独立影子流水由输入 `s1Meta_valid` 推导输出有效拍，不能在无效拍把寄存器内容当作功能结果。

## 时钟、复位、接口与位宽核对

- **时钟**：单一时钟 `clock`，所有寄存器在 `posedge clock` 采样；RTL 中没有其他时钟域、门控时钟或负沿逻辑。
- **复位**：`reset` 为异步高有效（`always @(posedge clock or posedge reset)`），只清除 `s2Valid`、`isUnalignTail`、`s3Valid` 三个 valid/控制寄存器；`s2Meta_*`、`unalignHeadBankOffset`、`s3Data`、`s3IsUnalignTail`、`s3RdataTypeOH_*`、`s3RdataSelByOffset_*`、`s3TailRdataSelByHeadOffset_*`、`s4ShiftHead` 不在复位域内。`initial` 块在 `RANDOMIZE_REG_INIT` 下随机初始化这些寄存器，`if (reset)` 只再清 s2Valid、isUnalignTail、s3Valid 三个复位寄存器。复位不门控输出端口，复位期间和释放后的无效拍 payload 不确定。
- **握手、背压与取消**：DUT 没有 `ready`/`valid` 握手端口、没有输出有效标志、没有 `kill`/flush 输入；固定延迟流水，输出始终由寄存器组合驱动，只有内部 `s3Valid`（未导出）标识有效拍。上游 `NewLoadUnit` 以 `pipeIn.valid && !kill` 产生 `dataPath.io.s1Meta.valid`，并把 `s1.io.kill`、`s2.io.kill`、`s3.io.kill` 固定为 `false.B`；取消只能通过上游停发 `s1Meta.valid` 或 `reset` 体现。
- **流水时序**：输入在周期 k（上升沿前）驱动 `s1Meta`；上升沿采样后进入 S2（周期 k+1），再经一级寄存于周期 k+2 的 S3 输出，即相对 S1 周期固定 2 拍延迟。`s2Valid <= s1Meta_valid`、`s3Valid <= s2Valid`；`s2Meta_*` 仅在 `s1Meta_valid=1` 时更新；`s3Data`/`s3IsUnalignTail`/`s3RdataTypeOH_*`/`s3RdataSelByOffset_*`/`s3TailRdataSelByHeadOffset_*` 仅在 `s2Valid=1` 时更新；`s4ShiftHead` 仅在 `s3Valid=1` 时更新；`isUnalignTail <= s2Meta_isUnalignHead & s2Valid` 与 `unalignHeadBankOffset`（当 `s2Meta_isUnalignHead & s2Valid`）按 S2 事务更新。

| 端口组 | 方向 | 实际导出位宽 | 说明 |
|---|---|---|---|
| `clock`, `reset` | 输入 | 1, 1 | 上升沿时钟；异步高有效复位 |
| `io_s1Meta_valid` | 输入 | 1 | S1 事务有效；DUT 无 `ready`，采样即接受 |
| `io_s1Meta_bits_bankOffset` | 输入 | 4 | 对应上游 `paddr.take(DCacheVWordOffset)` |
| `io_s1Meta_bits_fuOpType` | 输入 | 12 | 指令/扩展编码 |
| `io_s1Meta_bits_fpWen` | 输入 | 1 | 浮点写回标记，参与 LH/LW 与 NaN box 选择 |
| `io_s1Meta_bits_isNCReplay` | 输入 | 1 | NC replay：启用 uncache forward mask 并选择 uncache bypass rawData |
| `io_s1Meta_bits_isMMIOReplay` | 输入 | 1 | MMIO replay：只选择 uncache bypass rawData，不放行 uncache forward mask |
| `io_s1Meta_bits_isUnalignHead` | 输入 | 1 | 标记当前 S2 事务为 unaligned head，使下一 S2 事务成为 tail |
| `io_s2SqForwardResp_bits_forwardMask_0..15` | 输入 | 16×1 | 每字节 1 位，mask[j] 对应字节 j |
| `io_s2SqForwardResp_bits_forwardData_0..15` | 输入 | 16×8 | forwardData_j 对应字节 j（j=15 为最高字节） |
| `io_s2SbufferForwardResp_bits_forwardMask/Data_0..15` | 输入 | 16×1 + 16×8 | 同上；Scala 的 `ValidIO.valid` 未导出 |
| `io_s2UncacheForwardResp_bits_forwardMask/Data_0..15` | 输入 | 16×1 + 16×8 | mask 与 `isNCReplay` 相与后使用；Scala 的 `valid` 未导出 |
| `io_s2MSHRForwardResp_bits_forwardMask/Data_0..15` | 输入 | 16×1 + 16×8 | 同上；Scala 的 `valid` 未导出 |
| `io_s2TLDForwardResp_valid` | 输入 | 1 | 唯一导出的 forward valid，作为整拍 128 位来源选择 |
| `io_s2TLDForwardResp_bits_forwardData_0..15` | 输入 | 16×8 | 字节 j 对应 forwardData_j |
| `io_s2UncacheBypassResp_bits_data` | 输入 | 128 | rawData 候选；Scala `valid` 未导出 |
| `io_s2DCacheResp_bits_data` | 输入 | 128 | rawData 候选；Scala `valid` 未导出 |
| `io_s3ShiftData` | 输出 | 128 | 移位及 head/tail 合并结果；供向量写回 `toVecRf/toV0Rf` |
| `io_s3ShiftAndExtData` | 输出 | 128 | 扩展结果，高 64 位恒 0；供标量写回 `toIntRf/toFpRf` 低 64 位 |

- **上游 producer**：`NewLoadUnit.scala:774-780` 给出 `s1Meta` 各字段来源（`bankOffset` 取自 `paddr` 低 4 位，`fuOpType`/`fpWen` 取自 uop，`isNCReplay/isMMIOReplay` 取自 replay 状态，`isUnalignHead` 取自 `in.unalignHead`，`valid=pipeIn.valid && !kill`）；`:2123` 连接 `s1.io.dataPathMeta`；`:2233-2241` 连接 S2 各 forward/rawData 响应；`:2124-2131` 合并多路 TLD forward 并断言至多一路 valid。
- **下游 consumer**：`NewLoadUnit.scala:2242-2245` 把 `s3ShiftAndExtData` 的低 64 位接到 `toIntRf/toFpRf` 数据，把完整 128 位 `s3ShiftData` 接到 `toVecRf/toV0Rf`；DUT 自身不负责写回选择与 S3 级 valid 判定。

## 观察点精度与缺口

三向核对来源：独立语义（缺失，见范围与来源）、源码读写者（`NewLoadUnit.scala`）、生成 RTL 实际端口（`LoadUnitDataPath.sv:46-205`）。

| id | 字段/行为 | 内部语义宽度/来源 | 实际导出端口 | 消费者需要 | 判断与处置 | 关闭条件与承接 | 对结论的影响 |
|---|---|---|---|---|---|---|---|
| OBS-1 | S3 输出有效标志 `s3Valid` | 1 位（RTL `:217,318,323`；Scala `:1997`） | 无 | 下游 S3 写回需要知道哪拍有效 | 有合法观察路径：由输入 `s1Meta_valid` 历史与 `reset` 维护影子 S3 valid；但 DUT 未导出有效位 | 关闭需父块/消费者合同确认有效拍定义；当前测试用影子 valid 门控比较 | 无效拍比较会假失败/假通过；不能声称 DUT 端口自证有效拍 |
| OBS-2 | sq/sbuffer/uncache/MSHR forward 的 `valid` | 各 1 位（Scala `ValidIO` `:1933-1936`，但源码仅读 `.bits.forwardMask/forwardData` `:1965-1974`） | 无（生成端口只有 mask/data） | 上游响应有效性 | 已证明 DUT 消费者不需要：源码未读 valid；但对合法域留下约束：无响应时上游须把 mask 置 0，DUT 无法区分 valid=0 与非零 mask | 源码读取证据 `NewLoadUnit.scala:1965-1974`、RTL `:330-361,377-568`；上游合同确认 mask=0 约定 | 不能把缺少 valid 端口当作 DUT 已验证；合法激励必须保证 mask 与响应一致 |
| OBS-3 | `s2UncacheBypassResp`/`s2DCacheResp` 的 `valid` 及其他字段 | Scala `ValidIO`（`:1938-1939`），源码仅读 `.bits.data`（`:1961-1963`）；父块把 `io.dcache.resp.valid` 接到 DUT（`:2240`）但 DUT 未读 | 只有 `bits_data[127:0]` | rawData 同拍数据 | 对 DUT 行为关闭：源码只读 data；合法域要求上游在 S2 拍提供对应 rawData，DUT 不检测缺失/迟到响应 | 源码证据 `NewLoadUnit.scala:1961-1963`、RTL `:326-329`；上游响应时序由 S2 合同承接 | 响应缺失不能作为 DUT 可观察错误；只能作为 producer 前提 |
| OBS-4 | `s1Meta` 全部字段 | valid 1 + bankOffset 4 + fuOpType 12 + fpWen 1 + isNCReplay 1 + isMMIOReplay 1 + isUnalignHead 1 | 全部导出，位宽一致 | S2 合并/移位/扩展均需要 | 关闭：无裁剪、无未接线 | 端口清单 `LoadUnitDataPath.sv:46-55`；producer `NewLoadUnit.scala:774-780,2123` | 无缺口 |
| OBS-5 | 两个 128 位输出与消费者切片 | DUT 输出各 128 位；Scala `:2242-2245` 标量只取 `s3ShiftAndExtData` 低 64 位，向量取完整 `s3ShiftData` | `io_s3ShiftData[127:0]`、`io_s3ShiftAndExtData[127:0]` | 标量/向量写回 | 关闭：DUT 完整导出 128 位；`s3ShiftAndExtData[127:64]==0` 仍可在 DUT 端口观察；父块切片宽度属上层责任 | 端口与连接证据 `LoadUnitDataPath.sv:203-204`、`NewLoadUnit.scala:2242-2245` | 不能因父块只取低 64 位而缩小 DUT 检查到 64 位 |
| OBS-6 | `isUnalignTail`/`unalignHeadBankOffset`/`s3IsUnalignTail`/`s3TailRdataSelByHeadOffset_*` | 内部 1 位 + 4 位 + 1 位 + 15 位 one-hot | 无 | tail 合并控制 | 无直接端口；只能通过有效拍输出行为推断；合法 head/tail 配对依赖上游 producer 合同 | 取得上游 S0/S1 unaligned 合同确认配对与可达 offset；当前只按候选序列测试并核对输出差异 | 不能直接断言内部 tail 状态；孤立 head/乱序序列不能当正常功能反例 |
| OBS-7 | 非复位 payload 寄存器与上电/复位初值 | `s2Meta_*`、`unalignHeadBankOffset`、`s3Data`、`s3IsUnalignTail`、`s3RdataTypeOH_*`、`s3RdataSelByOffset_*`、`s3TailRdataSelByHeadOffset_*`、`s4ShiftHead` 均未复位；`initial` 随机化 | 通过两个输出间接可见 | 有效拍结果 | 保留为已知未定义：只在影子 S3 valid=1 时比较 payload；复位后未经过有效输入前不得期望确定输出 | 若独立复位合同要求复位后输出确定值，需重新判定并回补规格；当前无端口可区分初值 | 不得把无效拍输出与 0 比较；不得声称复位已清零 payload |
| OBS-8 | `headOffset=0` 与 `1..15` 的 tail 选择 | 4 位 `unalignHeadBankOffset`；RTL `:597-611` 对 1..15 生成 one-hot，0 无选择位；Scala 注释 `:1987` 称 unaligned head offset 在 `(8,15]` | 间接经 `io_s3ShiftData` 可见 | 非对齐 load 结果 | 合法域 open：RTL 结构上 0 只输出 `s4ShiftHead`，1..15 分别左移 8..120 位；producer 可达范围未确认 | 上游合同确认 head offset 合法范围（含 0、8 边界）；确认后构造合法 head/tail 对覆盖边界 | 不能把 0 或 8 的结果当作已确认 ISA 语义 |
| OBS-9 | `fuOpType` 编码别名与 `fpWen` 交互 | 12 位 `fuOpType` + 1 位 `fpWen` → 9 路 one-hot（RTL `:570-580`） | 经 `io_s3ShiftAndExtData` 可见 | 标量/FP 写回扩展 | 编码合法性与别名规则 open：`0x02/0x04` 随 `fpWen` 在 LH/LW 与 LH_FP/LW_FP 间切换，`0x42/0x44` 固定整数扩展，高位别名 `0x40/0x50/0x52/0x54/0x72/0x74` | 取得译码/ISA 合同确认编码全集与 `fpWen` 交互；确认前按候选表比较并保留 open | 不能用猜测编码构造期望或声称未编码值合法 |

## 检查点与完成义务方案

本节把 8 个已声明检查点与真实端口、观察精度和独立语义对照。全部检查点只通过公开端口采样：输入为 `io_s1Meta_*` 与 `io_s2*_bits_*`，输出为 `io_s3ShiftData[127:0]` 与 `io_s3ShiftAndExtData[127:0]`；不读取内部 `s2Valid`/`s3Valid`/`s3Data`/`s3IsUnalignTail`/`s3RdataTypeOH_*` 作为判据。有效相位统一由输入 `s1Meta_valid` 与 `reset` 维护的影子 S2/S3 valid 标定（OBS-1），只在影子 S3 valid=1 的拍比较 payload。

| 检查点 | 关联要求 | 观察字段与有效相位 | 独立比较依据 | 完成义务 | 未决项 / 对结论影响 |
|---|---|---|---|---|---|
| C-CLK-RST | LDP-CLK-RST | 影子 S3 valid=1 的 S3 拍；`io_s3ShiftData`/`io_s3ShiftAndExtData` | 独立影子 valid 模型与复位事件历史 | 复位前后有效拍输出比较，确认影子 valid 清零 | 复位释放沿与在途取消 open（OBS-7） |
| C-PIPE | LDP-PIPE | `s1Meta_valid` 采样后第 2 拍影子 S3 valid=1；两个输出 | 独立输入历史影子流水 | 已接受数=已比较数，全部影子有效事件已比较 | 固定 2 拍延迟与空拍保持仍 inferred |
| C-MERGE | LDP-MERGE | 对应事务影子 S3 valid=1；`io_s3ShiftData` 字节 [8j+7:8j] 与 `io_s3ShiftAndExtData` | 独立按字节六优先级模型，显式输入 mask 与 rawData | 相邻优先级、NC/MMIO 成对控制及 rawData 两类选择均比较 | 无响应 mask=0 前提由上游承接（OBS-2/3） |
| C-SHIFT | LDP-SHIFT | 非 tail 事务影子 S3 valid=1；`io_s3ShiftData` | 独立右移公式 s3Data >> (8*bankOffset) | bankOffset 0..15 全覆盖且高位补零有样本 | 移位方向/字节单位仍 inferred |
| C-TAIL | LDP-TAIL | head/tail 各自影子 S3 valid=1；两个输出 | 独立 head/tail 合并模型，不使用内部 tail 标志 | 候选成对序列 head/tail 均比较并登记 open 项 | 配对与 head bankOffset 范围 open（OBS-6/8） |
| C-EXT | LDP-EXT | 影子 S3 valid=1；`io_s3ShiftAndExtData[127:0]` 与 `io_s3ShiftData` | 独立扩展/NaN box 参考函数 | 9 类编码及 fpWen 交叉均比较，核对高 64 位为 0 | 编码别名与合法集合 open（OBS-9） |
| C-UNKNOWN | LDP-UNKNOWN | 未编码事务影子 S3 valid=1；两个输出 | 独立移位模型 + 候选全 0 扩展行为 | 记录域外观察并保留 open，不计入 confirmed PASS | 未编码是否合法 open |
| C-DOMAIN | LDP-DOMAIN | 公开端口任意合法事务影子 S3 valid=1；仅公开字段 | 仅基于公开输入历史的独立模型 | 公开观察边界与上游前提记录完整 | 缺失 forward/rawData valid 端口为承接风险（OBS-2/3） |

上述检查点仅是设计和比较方案，不表示已经采样或运行通过；无法在端口直接观察的内部状态、复位取消边界与未确认编码保持 open，待验证规格安排场景或范围处置。

## 责任边界

本 DUT 位于 `NewLoadUnit` 的 `dataPath` 子块：接收 S1 元数据，在 S2 用五路 forward 与两路原始数据做按字节合并，延迟到 S3 完成按 bank offset 的逻辑右移、head/tail 合并和按 `fuOpType`/`fpWen` 的 64 位扩展，输出给 S3/写回侧使用。

| 行为族 ID（关联要求） | 来源与本层责任 | 观察点 / 禁止副作用 | 出域与上层承接 | 状态 |
|---|---|---|---|---|
| G-CLK-RST（LDP-CLK-RST）：时钟、异步复位与有效位清除 | RTL `:207-225,314-325`；本层异步高有效 reset 只清 s2Valid/isUnalignTail/s3Valid，不清 payload 且不门控输出 | 由输入 valid 与 reset 维护影子 valid；仅在影子 S3 valid=1 比较输出，无效拍不比较 payload | 复位释放沿、在途取消与首拍有效性待独立合同确认 | open |
| G-PIPE（LDP-PIPE）：元数据寄存、valid 链、空拍保持 | `NewLoadUnit.scala:1949-1959,1997-2002`、RTL `:207-259,314-325,364-374,613-614`；本层保存 S1→S2→S3 元数据与两拍延迟，无空拍副作用 | 连续有效拍与插入空拍后每次 `s3` 有效拍对应正确输入的 `s3ShiftData`/`s3ShiftAndExtData`；无效拍不比较 payload | 上游 `LoadUnitS1` 决定 `s1Meta.valid` 与 `!kill` 门控；下游写回/向量寄存器选择不在本 DUT | inferred |
| G-MERGE（LDP-MERGE）：六优先级按字节合并 | `NewLoadUnit.scala:1961-1984,2021-2032`、RTL `:326-361,375-568`；本层按字节优先 sq → nc（需 isNCReplay 掩码）→ sbuffer → mshr → tld（整拍 valid）→ rawData | 每个有效 S2 拍后两拍的输出字节内容；rawData 在 `isNCReplay \| isMMIOReplay` 时选 uncache bypass，否则选 dcache；字节 j 位于 `[8j+7:8j]` | forward 响应与原始数据的产生、地址命中与合法性由上游 LSQ/Sbuffer/DCache/Uncache/MSHR/TLD 负责 | inferred |
| G-SHIFT（LDP-SHIFT）：16 个 bank offset 的逻辑右移 | `NewLoadUnit.scala:2004-2006`、RTL `:260-294,581-596`；本层 one-hot 选 0..15 字节右移，高位补零 | 非 tail 拍 `s3ShiftData == s3Data >> (8*bankOffset)`；tail 拍 head 部分也来自该移位 | bank offset 的地址来源与对齐检查由上游 `LoadUnitS1` 负责 | inferred |
| G-TAIL（LDP-TAIL）：head/tail 合并 | `NewLoadUnit.scala:1958-1959,1990-1994,2005-2013`、RTL `:296-313,597-611,613-614`；本层用前一拍记录的 head offset 将 tail 数据左移并与上一拍已移位的 head OR | `s3IsUnalignTail` 为 1 的拍输出 `s4ShiftHead \| (s3Data << (8*(16-headOffset)))`；`headOffset=0` 无 tail 选择位；`headOffset=1..15` 有对应 one-hot | unaligned tail 的注入时序与 head/tail 成对关系由 `LoadUnitS0/S1` 的 producer 协议保证；DUT 自身不检查也不生成 tail | inferred / 合法域待确认 |
| G-EXT（LDP-EXT）：扩展与 NaN boxing | `NewLoadUnit.scala:1985,2014-2015`、RTL `:570-580,704-714`；低 64 位按 9 路 one-hot 做 8/16/32/64 位零扩展、符号扩展及两种 NaN box；高 64 位恒 0 | 有效拍 `s3ShiftAndExtData[63:0]` 的位宽与符号/NaN 填充，`[127:64]==0` | `fuOpType`/`fpWen` 的指令编码合法性由译码/上游提供 | inferred |
| G-UNKNOWN（LDP-UNKNOWN）：未编码 `fuOpType` | RTL `:570-580,704-714` 中 9 路 one-hot 全 0 时低 64 位为 0 | 合法域外编码只观察为 0；不得将其当作已确认 ISA 要求 | 未确认编码是否合法属于设计/上游合同；需 owner 确认 | inferred / open |
| G-DOMAIN（LDP-DOMAIN）：DUT 责任边界与合法输入域 | RTL `:46-205`、`NewLoadUnit.scala:774-780,2123-2245`；本层只对公开端口负责，输入同拍对齐、mask=0 与响应时序由上游 producer 保证 | 仅从公开端口观察；不把缺失的 forward/rawData valid 端口当作 DUT 已验证 | 上游 LoadUnitS0/S1/S2 合同、tail 注入、kill/redirect、地址与权限由上层承接 | inferred |

明确不在本 DUT 责任内的内容：`NewLoadUnit` 其余 S0–S4 级流水、unaligned tail 的注入与地址重算、forward/DCache/Uncache 数据与 mask 的产生、TLB/PMP/异常/执行失败、`kill`/redirect 取消（DUT 无 `kill` 端口，取消仅通过上游停止 `s1Meta.valid` 或 `reset` 体现）、写回寄存器选择与整核集成。这些由上层或外部代理承接，不能由本 DUT 的 PASS 替代。

## 主要风险与待确认假设

- **独立来源缺失**：本次无 owner 批准的接口/微架构合同，`fuOpType` 扩展表、合并优先级、字节序与 unaligned 语义均来自同源 RTL/Scala 及验证侧整理；在此之前任何 PASS 只证明实现与候选模型一致，不能自动成为独立正确性证明。
- **unaligned head/tail 时序依赖**：`s3IsUnalignTail` 与 `s3TailRdataSelByHeadOffset` 实际取自上一拍 S2 事务的 `isUnalignHead` 与锁存的 `unalignHeadBankOffset`，依赖 head 后紧跟 tail 的 producer 顺序；构造单拍孤立 head 或乱序序列时输出含义需按合同确认，不能用非法探针当作正常功能反例。
- **head offset 合法域**：Scala 注释（`:1987`）称 unaligned head offset 在 `(8,15]`，而 RTL one-hot 覆盖 `:597-611` 的 `1..15`，且 `0` 没有 tail 选择位；实际 producer 可达范围需从上游合同确认，并覆盖边界 1、8、15 与 0 的处置。
- **空拍与旧值保持**：`s2Meta_*` 在 `s1Meta.valid=0` 时保持旧值，`unalignHeadBankOffset` 在非 head 拍保持旧值；back-to-back、单拍气泡、仅 head 无 tail 等历史可能导致旧值参与输出，必须按合法输入域核对并在无效拍不比较 payload。
- **无 `valid` 导出与上电随机**：输出端口无有效标志；生成 RTL 的非复位寄存器依赖 `initial` 随机块，仿真上电/复位后的无效拍 payload 不确定，比较必须带影子 valid 门控，禁止把未定义拍与 0 比较造成假失败或假通过。
- **扩展编码别名与 `fpWen` 交互**：`0x02/0x04` 在 `fpWen` 为 0/1 时分别走 LH/LW 与 LH_FP/LW_FP NaN box；`0x42/0x44` 固定按整数扩展；`0x40/0x50/0x52/0x54/0x72/0x74` 为带高位别名编码，`fpWen` 与别名组合可能产生交叉或未定义分支，需独立确认。
- **NC mask 条件与 rawData 选择**：`uncacheForward` mask 需与 `isNCReplay` 相与；`isMMIOReplay` 只影响 rawData 选择而不放行 nc forward mask，这一差异需用成对控制样本区分。
- **复位取消边界**：`reset` 仅清 s2Valid、isUnalignTail、s3Valid 三个复位寄存器，不清 payload 与锁存 offset；复位期间/释放后第一拍的历史依赖与输出有效性需按候选行为验证并保持 open，除非获得独立复位合同。
- **端口裁剪与上游合法域**：Scala 中 sq/sbuffer/uncache/MSHR forward 以及 uncacheBypass/dcacheResp 的 `ValidIO.valid` 未出现在生成 RTL 端口（源码未读取这些 valid）；合法激励必须由上游保证“无响应时 mask=0、S2 拍 rawData 与事务对齐”，否则 DUT 会把残留数据当作有效输入，这不是可归因的 DUT 缺陷。
- **tail 配对与空拍清除**：`s3IsUnalignTail` 与 `s3TailRdataSelByHeadOffset` 取自前一 S2 有效事务的 `isUnalignHead` 与锁存 `bankOffset`；head 后必须紧跟 tail 事务（中间空拍会因 `s2Valid=0` 使 `isUnalignTail` 归零，后续事务不再作为 tail）。仅 head 无 tail 或 head 后跟无关事务属于需合同确认的边界，不能当作正常功能反例。
- **无效拍不可比较**：`s3Valid` 未导出且非复位 payload 寄存器上电/复位后不确定；必须由 `s1Meta_valid` 与 `reset` 维护影子 S3 valid，只在有效拍比较两个输出。

## 规格复核记录

- **复核阶段与范围**：阶段 3.4.2（functional_specification_review）。本次为 `derive` 模式且启动时无独立输入文档，3.4.1 逐行映射不适用（`document_mode=derive`、`documents={}`），不补造来源行映射；本阶段对照真实 RTL（`LoadUnitDataPath.sv:46-205,207-259,260-294,296-325,326-614,704-714`）、同源 `NewLoadUnit.scala` 端口连接和验证侧候选说明，核对 `behavior_groups`、`requirements` 与 `checkpoints` 是否表达同一件事。
- **覆盖闭合核对**：8 个行为族 G-CLK-RST/G-PIPE/G-MERGE/G-SHIFT/G-TAIL/G-EXT/G-UNKNOWN/G-DOMAIN 共引用全部 8 条 requirements；8 条 requirements 均各有一个检查点 C-CLK-RST/C-PIPE/C-MERGE/C-SHIFT/C-TAIL/C-EXT/C-UNKNOWN/C-DOMAIN，且 `requirement` 链接均指向已声明 ID；不存在未归属要求、悬空检查点或“其他”兜底组。
- **原文含义逐条核对**：合并优先级 sq → uncache(isNCReplay 门控) → sbuffer → mshr → TLD valid → rawData 及 rawData 的 isNCReplay||isMMIOReplay 选择与 RTL `:326-361,375-568` 一致；移位 0..15 字节右移及补零与 `:260-294,581-596` 一致；tail 选择 `s4ShiftHead | (s3Data << (8*(16-headBankOffset)))`、offset 0 无选择位与 `:296-313,597-611` 一致；9 路扩展编码、fpWen 与 0x42/0x44 规则及高 64 位为 0 与 `:570-580,704-714` 一致；复位仅清 s2Valid/isUnalignTail/s3Valid 与 `:314-325` 一致。
- **实际修正**：把复位描述中含糊的“三个 valid 位”统一改为明确的 `s2Valid、isUnalignTail、s3Valid 三个复位寄存器`（`isUnalignTail` 为控制标志而非 valid 位）；把 tail 合并比较中“或上”的表述改为“与 … 相或”，避免把 OR 误读为算术加法；检查点补齐字段名、有效相位和完成义务，并与 OBS-1..9 未决项对应。
- **待确认项（保持 open/inferred，不伪造 confirmed）**：独立设计资料缺失导致全部行为要求仍为 inferred/open；复位释放沿与在途事务取消边界（LDP-CLK-RST）；固定 2 拍延迟与空拍保持（LDP-PIPE）；无响应 mask=0 与同拍响应前提（LDP-MERGE/LDP-DOMAIN）；tail 合法配对与 head bankOffset 可达范围含 0/8 边界（LDP-TAIL）；fuOpType 编码合法性与别名（LDP-EXT）；未编码 fuOpType 是否合法（LDP-UNKNOWN）；有效相位由影子 valid 标定（OBS-1）。
- **复核结论**：规格内部一致性、引用闭合与端口/源码语义对应已核对；这只是设计规格复核，不表示任何场景已采样、执行或通过。

## 覆盖目标与退出约定

- **本次 DUT 与参数**：仅 `LoadUnitDataPath` 单模块独立 UT（128 位固定配置），不含 `NewLoadUnit` 父块及 LSU/整核集成。
- **功能覆盖目标**：按后续验证规格声明的行为族 × 结果域矩阵，全部 active 场景须由真实原生 DUT 执行、独立模型/输入历史比较并满足完成义务；已声明功能 bin 的 100% 仅表示采样命中，不能替代真实比较；不得删 bin、降 goal、缩交叉或扩大排除范围来取得绿色结果。
- **原生覆盖目标**：保留行/分支/toggle 独立分母并按 `guide_doc/ut_coverage.md` 审阅当前签名全量的零点；缺口区分缺要求、缺用例、缺观察与有依据的不适用，逐项记录依据/承接方/关闭条件，不得只登记残余就视作通过。
- **退出约定（区分两种交付）**：
  1. **要求硬件通过**：仅当所有 `confirmed` 要求对应的 active 场景在当前 RTL/构建/种子/运行回执下真实执行、独立 oracle 比较通过、完成义务结清、覆盖缺口按合同关闭且无未归因设施错误时，才可声称对应范围硬件通过。当前因独立来源缺失，行为要求仍为 `inferred/open`，因此无法满足“整个 DUT 硬件通过”的独立证明条件。
  2. **允许披露未完成范围的报告交付**：可按用户任务要求交付包含真实运行结果、覆盖证据与未证明范围/残余的验证报告；报告中必须明确列出已执行通过项、真实 FAIL、未运行项、来源未确认项及下一步条件，不得把 `inferred`/`open`、未执行场景、覆盖缺口或报告交付本身写成 PASS 或硬件验收通过。
- **待用户/负责人确认的关键条件**：（a）提供启动时可用的独立设计资料（如 owner 批准的 `contracts/load-datapath.md`、ISA/微架构规格）以确认扩展表、合并优先级、字节序、unaligned 合法域与复位边界；（b）确认本次验收是坚持硬件通过（需先补独立来源），还是接受如实披露未证明范围的报告交付。在确认前保持上述项目为 open/inferred，不伪造 confirmed 依据。
- **当前阶段范围**：已完成输入准备与 DUT 功能理解，并在下方 `requirements` 登记带合法前提、观察点、时序与来源/依据状态的候选要求；行为分组、检查点、场景矩阵、环境、模型与用例由后续阶段按工作流补全，当前不声称任何行为已验证。

```yaml
kind: design
dut: LoadUnitDataPath
behavior_groups:
  - id: G-CLK-RST
    behavior: 单时钟 clock 上升沿采样，异步高有效 reset 只清除 s2Valid、isUnalignTail、s3Valid，不清除 payload 寄存器且不门控输出端口
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L207-L225,L314-L325"
    responsibility: 本层 LoadUnitDataPath 的时钟/复位响应；复位释放沿、在途事务取消边界与复位后首拍有效性由上层合同确认
    requirements: [LDP-CLK-RST]
  - id: G-PIPE
    behavior: S1 元数据在 s1Meta_valid=1 的上升沿采样，经 S2、S3 两级寄存于 2 拍后输出；空拍保持旧值且不产生额外有效输出，无 ready/valid 握手与背压
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L207-L259,L314-L375,L613-L614"
    responsibility: 本层 LoadUnitDataPath 保存 S1→S2→S3 元数据与流水有效链；s1Meta_valid 产生与 kill 门控由上游 LoadUnitS1 负责
    requirements: [LDP-PIPE]
  - id: G-MERGE
    behavior: S2 有效拍对 128 位数据逐字节按 sq → nc（需 isNCReplay 掩码）→ sbuffer → mshr → tld（整拍 valid）→ rawData 六优先级合并；rawData 在 isNCReplay 或 isMMIOReplay 时选 uncache bypass，否则选 dcache
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L326-L361,L375-L568"
    responsibility: 本层 LoadUnitDataPath 执行按字节合并与 rawData 选择；forward 响应与原始数据的产生、地址命中及同拍对齐由上游 LSQ/Sbuffer/DCache/Uncache/MSHR/TLD 负责
    requirements: [LDP-MERGE]
  - id: G-SHIFT
    behavior: S3 非 tail 拍输出 s3Data 按 8*bankOffset 位逻辑右移且高位补零；4 位 bankOffset 的 0..15 均有 one-hot 选择
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L260-L294,L581-L596"
    responsibility: 本层 LoadUnitDataPath 执行按 bankOffset 的字节逻辑右移；bankOffset 的地址来源与对齐检查由上游 LoadUnitS1 负责
    requirements: [LDP-SHIFT]
  - id: G-TAIL
    behavior: 紧邻前一 S2 有效 head 事务（isUnalignHead=1）的当前有效事务在 S3 作为 tail，输出 s4ShiftHead 与当前 s3Data 按 16-headBankOffset 字节左移的结果相或；headBankOffset=0 无 tail 选择位
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L296-L313,L597-L611,L613-L614"
    responsibility: 本层 LoadUnitDataPath 用前一有效 head 的 s4ShiftHead 与锁存 bankOffset 合并 tail；head/tail 成对时序、合法 bankOffset 范围与 tail 注入由上游 LoadUnitS0/S1 合同保证
    requirements: [LDP-TAIL]
  - id: G-EXT
    behavior: S3 有效拍 io_s3ShiftAndExtData 高 64 位恒 0，低 64 位按 9 路 one-hot 对 s3ShiftData[63:0] 做 8/16/32 位零扩展、16/32 位符号扩展、8 位符号扩展、原样 64 位及 16/32 位 NaN box；0x42/0x44 无论 fpWen 均走整数符号扩展
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L570-L580,L704-L714"
    responsibility: 本层 LoadUnitDataPath 按 fuOpType/fpWen 选择扩展与 NaN box；指令编码合法性与别名规则由上游译码合同提供
    requirements: [LDP-EXT]
  - id: G-UNKNOWN
    behavior: fuOpType 不属于 9 类已编码集合时 9 路 one-hot 全 0，io_s3ShiftAndExtData 高低 64 位均为 0，io_s3ShiftData 仍按移位/tail 结果输出
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L570-L580,L704-L714"
    responsibility: 本层 LoadUnitDataPath 在编码集合外输出全 0；未编码 fuOpType 是否为合法输入及其要求由设计/上游合同确认
    requirements: [LDP-UNKNOWN]
  - id: G-DOMAIN
    behavior: DUT 只对公开端口可见的 S1 元数据寄存、S2 字节合并、S3 移位/head-tail 合并与扩展负责；响应同拍对齐、tail 注入、kill/redirect 取消、地址与异常/权限检查不出现在 DUT 端口或责任内
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L46-L205"
    responsibility: 本层 LoadUnitDataPath 仅从公开端口观察与验证；上游 NewLoadUnit 其余流水、响应产生与整核集成由上层承接，不能由本 DUT 的 PASS 替代
    requirements: [LDP-DOMAIN]
requirements:
  - id: LDP-CLK-RST
    statement: "DUT 仅使用单时钟 clock 的上升沿；reset 为异步高有效，只清除 s2Valid、isUnalignTail、s3Valid，不清除 s2Meta_*、unalignHeadBankOffset、s3Data、s3IsUnalignTail、s3RdataTypeOH_*、s3RdataSelByOffset_*、s3TailRdataSelByHeadOffset_*、s4ShiftHead 等 payload 寄存器；复位不门控输出端口。"
    precondition: "clock 正常翻转；reset 可在任意拍异步拉高并在任意沿释放；复位后首个有效输入前 payload 寄存器可保持旧值或上电随机值。"
    observation: "s3Valid 未导出，需由输入 s1Meta_valid 与 reset 事件维护影子 S3 valid；仅在影子 valid=1 的 S3 拍比较 io_s3ShiftData/io_s3ShiftAndExtData，无效拍不比较 payload。"
    timing: "reset 高有效时异步清 s2Valid、isUnalignTail、s3Valid 三个复位寄存器；reset 释放后 s1Meta_valid 在上升沿采样，按 S1→S2→S3 两级流水传播；在途事务取消边界和复位释放沿要求未确认。"
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L314-L325"
    basis: open
    next_action: "向设计负责人取得独立时钟/复位/取消合同，确认在途事务复位后是否必须消失、reset 释放沿与首拍有效性；确认前只按候选行为核对影子 valid 清零与 payload 不比较。"
  - id: LDP-PIPE
    statement: "DUT 无 ready 输入、无 valid 输出且无背压；s1Meta 在 s1Meta_valid=1 的上升沿采样并写入 s2Meta_*，s2Valid 每拍跟随 s1Meta_valid，s3Valid 跟随 s2Valid；有效事务在 S1 周期驱动后经 S2、S3 两级寄存，于 2 拍后的 S3 周期在 io_s3ShiftData/io_s3ShiftAndExtData 上可见。s1Meta_valid=0 的空拍使 s2Meta_* 保持旧值、s2Valid=0、s3 payload 寄存器保持旧值，不产生额外有效输出。"
    precondition: "reset=0；s1Meta_valid 与全部 s1Meta 位在上升沿前稳定；S2 响应与当前 S2 事务同拍对齐（由上游保证）。"
    observation: "由输入 s1Meta_valid 序列与 reset 维护影子 S2/S3 valid；仅当影子 S3 valid=1 时比较 io_s3ShiftData/io_s3ShiftAndExtData，空拍与无效拍不比较 payload。"
    timing: "周期 k 驱动的 s1Meta 在上升沿采样后进入 S2（周期 k+1），再于周期 k+2 的 S3 输出；s2Meta_* 仅在 s1Meta_valid 时更新；s3Data/s3IsUnalignTail/s3RdataTypeOH_*/s3RdataSelByOffset_*/s3TailRdataSelByHeadOffset_* 仅在 s2Valid 时更新；s4ShiftHead 仅在 s3Valid 时更新。"
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L314-L375"
    basis: inferred
    next_action: "取得独立接口/微架构合同确认固定 2 拍延迟、空拍保持、无背压和无 kill 端口语义；确认前按影子 valid 与输入历史核对。"
  - id: LDP-MERGE
    statement: "在 S2 有效拍，对 128 位数据的每个字节 j（[8j+7:8j]，j=0..15）独立按固定优先级选择来源：sqForward mask[j] → (uncacheForward mask[j] & isNCReplay) → sbufferForward mask[j] → mshrForward mask[j] → TLD valid（整拍 128 位）→ rawData。rawData = (isNCReplay || isMMIOReplay) ? io_s2UncacheBypassResp_bits_data : io_s2DCacheResp_bits_data。forwardData_j 对应字节 j，j=15 为最高字节 [127:120]，j=0 为最低字节 [7:0]。"
    precondition: "s2Valid=1；五路 forward mask/data 与两路 rawData 在 S2 拍有效并满足上游合法域；isMMIOReplay 仅选择 uncacheBypass rawData，不放行 uncacheForward mask；sq/sbuffer/uncache/MSHR 无响应时上游把 mask 置 0（生成端口未导出其 valid，DUT 只读 mask）。"
    observation: "S2 合并结果不直接导出；在对应事务 S3 有效拍观察 io_s3ShiftData（非 tail 且 bankOffset=0 时等于合并结果）与 io_s3ShiftAndExtData。"
    timing: "S2 合并组合逻辑在 s2Valid=1 时于下一上升沿写入 s3Data，S3 周期输出。"
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L326-L568"
    basis: inferred
    next_action: "取得独立合同确认六路优先级、NC mask 条件、rawData 选择与字节序；用成对控制样本区分 isNCReplay/isMMIOReplay 与各 mask。"
  - id: LDP-SHIFT
    statement: "S3 非 tail 事务输出 s3ShiftHead = s3Data 逻辑右移 (8*bankOffset) 位，高位补零；4 位 bankOffset 的全部 16 个值 0..15 均被 one-hot 解码并对应 0..15 字节右移；s3ShiftData 在 s3IsUnalignTail=0 时等于 s3ShiftHead。"
    precondition: "s2Valid=1 使 s3Data、s3RdataSelByOffset 与事务同拍寄存；bankOffset 为 S1 元数据的 4 位值；s3IsUnalignTail=0。"
    observation: "对应事务 S3 有效拍的 io_s3ShiftData[127:0]；bankOffset=0 时等于 s3Data。"
    timing: "S3 有效拍组合输出；s3Data 与 s3RdataSelByOffset_* 在 S2→S3 上升沿更新。"
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L260-L294"
    basis: inferred
    next_action: "取得独立合同确认右移方向、补零与 bankOffset 的字节单位；确认前用全部 16 个 bankOffset 与不同数据模式核对。"
  - id: LDP-TAIL
    statement: "当紧邻前一 S2 有效事务被标记 isUnalignHead=1 时，当前 S2 有效事务在 S3 被视为 tail（s3IsUnalignTail=1）：io_s3ShiftData = s4ShiftHead | (s3Data << (8*(16 - headBankOffset)))，其中 s4ShiftHead 为前一 S3 有效拍（head）的 s3ShiftHead，headBankOffset 为前一 S2 有效 head 事务的 bankOffset；headBankOffset=1..15 各有一个 tail 选择位，headBankOffset=0 时无 tail 选择位，输出仅为 s4ShiftHead；tail 分支不使用当前事务自身的 s3ShiftHead。"
    precondition: "合法序列为 isUnalignHead=1 的 head 事务在 S2 有效拍出现后，其 tail 事务在紧邻的下一 S2 有效拍出现（中间无空拍、无其他有效事务）；tail 事务自身 isUnalignHead=0；headBankOffset 合法域待上游合同确认（Scala 注释称 (8,15]，RTL 解码 1..15）。"
    observation: "head 事务与 tail 事务各自 S3 有效拍的 io_s3ShiftData/io_s3ShiftAndExtData；s3IsUnalignTail 与 s3TailRdataSelByHeadOffset_* 不导出，只能通过有效拍输出推断。"
    timing: "head 在 S2 拍记录 unalignHeadBankOffset 并置 isUnalignTail；tail 在下一 S2 拍进入 S3 时使用前拍 head 的 s4ShiftHead 与 head offset；S2 空拍会因 s2Valid=0 使 isUnalignTail 归零，后续事务不再作为 tail。"
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L296-L313"
    basis: open
    next_action: "从上游 LoadUnitS0/S1 producer 合同确认 unaligned head/tail 的成对顺序、head bankOffset 可达范围（含 0、8 边界）及 tail 自身元数据要求；确认后构造合法成对激励并核对。"
  - id: LDP-EXT
    statement: "在 S3 有效拍，io_s3ShiftAndExtData 高 64 位恒 0；低 64 位由 s3ShiftData[63:0] 按 9 路 one-hot 选择：fuOpType∈{0x10,0x50} 零扩展 8 位；{0x12,0x52,0x72} 零扩展 16 位；{0x14,0x54,0x74} 零扩展 32 位；{0x06,0x46} 原样 64 位；{0x00,0x40} 符号扩展 8→64；{0x02 且 fpWen=0, 0x42} 符号扩展 16→64；{0x04 且 fpWen=0, 0x44} 符号扩展 32→64；{0x02 且 fpWen=1} NaN box 16 位（高 48 位全 1）；{0x04 且 fpWen=1} NaN box 32 位（高 32 位全 1）。0x42/0x44 无论 fpWen 均走整数符号扩展。"
    precondition: "S3 有效拍；s3ShiftData 与 s3RdataTypeOH_* 已按该事务寄存；编码合法性由上游译码合同定义。"
    observation: "S3 有效拍的 io_s3ShiftAndExtData[127:0]，逐位比较低 64 位扩展结果与高 64 位零。"
    timing: "S3 有效拍组合输出；s3RdataTypeOH_* 在 S2→S3 上升沿由 s2Meta_fuOpType 与 s2Meta_fpWen 更新。"
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L570-L580"
    basis: inferred
    next_action: "取得独立 ISA/微架构扩展表确认 9 类编码、fpWen 与 0x42/0x44 交互及 NaN box 常量；确认前只按候选表比较。"
  - id: LDP-UNKNOWN
    statement: "当 fuOpType 不属于上述 9 类编码集合时，9 路 one-hot 全为 0，io_s3ShiftAndExtData 低 64 位与高 64 位均为 0；io_s3ShiftData 仍按移位/尾合并结果输出，不受扩展编码影响。"
    precondition: "S3 有效拍；fuOpType 为 12 位未编码值（是否合法未确认）。"
    observation: "S3 有效拍 io_s3ShiftAndExtData==0 与 io_s3ShiftData 独立比较。"
    timing: "同 LDP-EXT 的 S3 有效拍。"
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L570-L580"
    basis: open
    next_action: "向设计/上游确认未编码 fuOpType 是否为合法输入、是否要求输出 0；确认前不得作为已确认 ISA 要求，仅可作为合法域外观察。"
  - id: LDP-DOMAIN
    statement: "本 DUT 只负责 S1 元数据寄存、S2 字节合并、S3 移位/head-tail 合并与扩展；bankOffset 来自 S1 paddr 低 4 位，fuOpType/fpWen 来自 uop，isNCReplay/isMMIOReplay 来自 replay 状态，isUnalignHead 来自上游 unalign 标记，s1Meta_valid=pipeIn.valid && !kill。forward/DCache/Uncache/TLD 响应的产生与同拍对齐、unaligned tail 注入、kill/redirect 取消、地址与异常/权限检查均由上游或外部代理负责，不在本 DUT 责任内。"
    precondition: "上游按 NewLoadUnit 的 S1/S2 连接在 S2 拍提供与 s2Meta 对应的事务响应；DUT 无 kill 输入，取消只能通过上游停止 s1Meta_valid 或 reset 体现。"
    observation: "仅从 DUT 公开端口观察：s1Meta 输入、S2 响应输入与 S3 两个输出；不观察内部寄存器。"
    timing: "S1 元数据与 S2 响应由父块按流水节拍对齐；DUT 不检查响应是否缺失或迟到。"
    source: "LoadUnitDataPath/LoadUnitDataPath.sv#L46-L205"
    basis: inferred
    next_action: "取得上游 LoadUnitS0/S1/S2 合同与独立接口文档，确认响应同拍对齐、mask 置零、kill 语义与合法输入域；确认前把端口可达性当作 producer 前提而非 DUT 义务。"
checkpoints:
  - id: C-CLK-RST
    requirement: LDP-CLK-RST
    stimulus: 在有效拍、空拍和在途事务存在时异步拉高 reset 并按候选时序释放，随后驱动合法 s1Meta 事务；复位取消边界作为候选观察而非已确认行为
    observation: 字段为 io_s3ShiftData 与 io_s3ShiftAndExtData；有效相位由输入 s1Meta_valid/reset 维护的影子 S3 valid=1 标定，仅在影子 valid=1 拍采样，无效拍不读取 payload
    comparison: 与独立影子流水比较，核对 reset 清空 s2Valid/isUnalignTail/s3Valid 三个复位寄存器、不门控输出端口且无效拍不比较 payload；payload 寄存器初值/复位保持不作确定值断言，复位释放沿与在途取消保持 open
    valid_phase: 复位释放且影子 S3 valid=1 的 S3 拍
    completion: 至少执行复位前后各一次有效输出比较并确认影子 valid 清零，记录复位边界未确认项
  - id: C-PIPE
    requirement: LDP-PIPE
    stimulus: 驱动连续有效、单拍气泡、纯空拍和背靠背的合法 s1Meta 序列，保证 S2 响应与事务同拍对齐
    observation: 字段为 io_s3ShiftData 与 io_s3ShiftAndExtData；有效相位为影子 S3 valid=1（s1Meta_valid 采样沿后固定 2 拍），只在影子有效拍采样
    comparison: 与独立输入历史影子模型按事务身份、两拍延迟和连续拍对应关系逐拍比较；空拍不比较 payload，确认无额外有效输出且无 ready/背压依赖
    valid_phase: s1Meta_valid 在上升沿采样后第 2 拍的影子 S3 valid=1
    completion: 已接受有效事务数等于已比较数，所有影子 S3 valid 事件均已比较且无未结清空拍副作用
  - id: C-MERGE
    requirement: LDP-MERGE
    stimulus: 合法前态固定 bankOffset=0 且非 tail；遍历 sq/sbuffer/uncache/MSHR forward mask 与 TLD valid、rawData 的单路与多路字节重叠组合，并对 isNCReplay/isMMIOReplay 做成对控制
    observation: 字段为对应事务 S3 有效拍的 io_s3ShiftData 字节 j=[8j+7:8j]（j=0..15）及 io_s3ShiftAndExtData；有效相位为影子 S3 valid=1 且该拍对应被比较事务
    comparison: 与独立按字节六优先级模型比较每字节来源、字节序、NC mask 与 isNCReplay 相与的门控和 rawData 选择；不使用 DUT 内部合并信号作 expected
    valid_phase: 该 S2 事务进入 S3 后的影子 S3 valid=1 拍
    completion: 六优先级每一对相邻优先级、NC/MMIO 成对控制及 rawData 两选择均有已比较样本，未响应 mask=0 前提记录在案
  - id: C-SHIFT
    requirement: LDP-SHIFT
    stimulus: 合法非 tail 事务遍历 bankOffset 0..15 全部取值，配合至少正负/交替等不同 128 位数据模式并使用已编码 fuOpType
    observation: 字段为对应事务 S3 有效拍的 io_s3ShiftData 与 io_s3ShiftAndExtData；有效相位为影子 S3 valid=1 的非 tail 拍
    comparison: 与独立逻辑右移参考模型 s3Data >> (8*bankOffset) 逐位比较，核对 4 位全 16 个 one-hot 选择与高位补零；expected 由输入数据与 bankOffset 独立计算
    valid_phase: 对应事务影子 S3 valid=1 且 tail 标志为 0 的拍
    completion: bankOffset=0..15 每个值至少一个有效拍输出完成逐位比较，且高位补零边界有样本
  - id: C-TAIL
    requirement: LDP-TAIL
    stimulus: 合法候选中构造 isUnalignHead=1 的 head 事务后紧跟 isUnalignHead=0 的 tail 事务，覆盖候选 head bankOffset 边界 0、1、8、15；另设 head 后插入空拍作为候选对照；合法域未确认部分保持 open
    observation: 字段为 head 与 tail 各自 S3 有效拍的 io_s3ShiftData 与 io_s3ShiftAndExtData；有效相位分别为 head/tail 对应事务的影子 S3 valid=1 拍
    comparison: 与独立 head/tail 合并模型比较，tail 输出为 s4ShiftHead 与 (s3Data << (8*(16-headBankOffset))) 相或，headBankOffset=0 无 tail 选择位；不读取内部 s3IsUnalignTail 作为判据
    valid_phase: head 与 tail 各自影子 S3 valid=1 拍
    completion: 候选 head/tail 成对序列的 head/tail 输出均完成比较，并单独登记合法配对与 head bankOffset 范围 open 项，不将该检查点计为 confirmed PASS
  - id: C-EXT
    requirement: LDP-EXT
    stimulus: 合法已编码 fuOpType 遍历 9 类编码集合与 fpWen=0/1 交叉，含 0x02/0x04 和 0x42/0x44 成对控制，并配覆盖符号位的正负数据模式
    observation: 字段为 S3 有效拍 io_s3ShiftAndExtData[127:0] 与用于该事务的 io_s3ShiftData；有效相位为影子 S3 valid=1 拍
    comparison: 与独立扩展/NaN box 参考函数逐位比较低 64 位的 8/16/32 位零扩展、符号扩展、原样 64 位和两种 NaN box 填充，并核对高 64 位恒 0；不看内部 one-hot 寄存器
    valid_phase: 对应事务影子 S3 valid=1 拍
    completion: 9 类编码每类及 fpWen 交叉均有已比较样本，高 64 位恒 0 与正负符号扩展边界均已核对；编码合法性保持 inferred 待独立合同确认
  - id: C-UNKNOWN
    requirement: LDP-UNKNOWN
    stimulus: 驱动不属于 9 类编码集合的 fuOpType 值，明确标注为未确认合法性的域外观察
    observation: 字段为 S3 有效拍 io_s3ShiftAndExtData 与 io_s3ShiftData；有效相位为影子 S3 valid=1 拍
    comparison: 按候选行为比较扩展输出高低 64 位均为 0，并独立比较移位结果；该检查点仅记录合法域外观察，不当作 confirmed ISA 要求，不用于对冲已编码行为
    valid_phase: 对应未编码 fuOpType 事务的影子 S3 valid=1 拍
    completion: 至少记录一个未编码值的高低 64 位观察并保留 open 状态，不将域外观察计入 confirmed PASS
  - id: C-DOMAIN
    requirement: LDP-DOMAIN
    stimulus: 仅通过公开 S1 元数据与 S2 响应端口构造合法前态，遵守上游 producer 的同拍响应与无响应时 mask=0 前提；不施加 DUT 不存在的 kill 或背压端口
    observation: 字段为公开端口 io_s1Meta_*、io_s2*_bits_* 与两个 S3 输出；有效相位为影子 S3 valid=1；不观察内部寄存器
    comparison: 与仅基于公开端口输入历史的独立模型比较，并核对 DUT 端口不存在 ready/valid/kill；上层响应产生、tail 注入和整核行为不计入本层判定
    valid_phase: 公开端口驱动的任意合法事务影子 S3 valid=1 拍
    completion: 公开端口观察边界与上游前提记录完整，缺失的 forward/rawData valid 端口和内部状态保持为风险/承接项而非 DUT 已验证
```
