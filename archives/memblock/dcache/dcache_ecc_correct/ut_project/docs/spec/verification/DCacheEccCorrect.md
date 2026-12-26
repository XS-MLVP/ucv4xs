
# DCacheEccCorrect 验证规格

## 范围与依据状态

本验证规格覆盖 `DCacheEccCorrect` 的三个行为族（`G-TAG-CORRECT`、`G-DATA-CORRECT`、`G-MASK-BOUNDARY`）与全部 7 条要求（`REQ-TAG-ENABLE`、`REQ-TAG-HOLD`、`REQ-RESET`、`REQ-DATA-XOR`、`REQ-BANK-INDEPENDENT`、`REQ-MASK-APPLY`、`REQ-LEGAL-DOMAIN`）。本次输入盘点为 `document_mode=derive`、`documents={}`：工作区两份 TODO 草稿没有可确认条款，设计规格中的所有要求均为 `inferred`，合法输入域与复位合同保持 `open`。因此本规格中的独立判据均标明来源与适用范围，不把实现推断冒充 `confirmed` 或硬件通过。

本阶段只维护验证规格中的 `scenarios` 与 `behavior_matrix`，所有未执行条目只写 `planned`、`gap`、`na` 或 `out-of-domain`，不填写尚未执行的 `pass`/`fail`；实际结果由后续同轮运行与报告给出。

| 行为族 | 关联要求 | 场景承接 | 依据状态 |
|---|---|---|---|
| `G-TAG-CORRECT` | `REQ-TAG-ENABLE`、`REQ-TAG-HOLD`、`REQ-RESET` | `S-TAG-ENABLE-BASIC`、`S-TAG-ENABLE-BOUNDARY`、`S-TAG-HOLD`、`S-TAG-HOLD-REENABLE`、`S-RESET-TAG`、`S-RESET-DATA-PATH` | inferred/open |
| `G-DATA-CORRECT` | `REQ-DATA-XOR`、`REQ-BANK-INDEPENDENT` | `S-DATA-XOR-BASIC`、`S-DATA-XOR-INDEPENDENT`、`S-INTERLEAVE-WAY-BANK`、`S-RESET-DATA-PATH` | inferred/open |
| `G-MASK-BOUNDARY` | `REQ-MASK-APPLY`、`REQ-LEGAL-DOMAIN` | `S-MASK-APPLY-TAG`、`S-MASK-APPLY-DATA`、`S-LEGAL-DOMAIN`、`S-UPSTREAM-FLAGS` | inferred/open，合法域 deferred |

## 事务模型与观察约定

本 DUT 没有 valid/ready、req/resp、背压、flush/redirect、取消或超时接口，不构造这些不存在的握手义务。以下均以硬件事务描述，单元测试代驱的上游只代表接口角色，不代表 MainPipe 整机流水线行为，也不把上游分类逻辑当作本层观察。

| 路径 | 生产者与 DUT 端口 | 接受/生效条件 | 接收端与观察输出 | 时序类型 |
|---|---|---|---|---|
| tag 寄存与纠正 | 上游 MainPipe s1 接口角色（或单元测试代驱的接口驱动）向 `io_tag_0..3`（4×36 bit）、`io_tagErrorMask_0..3`（4×36 bit）送值，并在 `io_tagEnable` 上置 1 | 仅在 `clock` 上升沿采样 `io_tagEnable=1` 的输入；`reset=1` 优先清除寄存器；`io_tagEnable=0` 沿保持旧值 | 下游 MainPipe s2 接口角色在使能沿后的下一拍（下一次上升沿前）读取 `io_correctedTag_0..3` 全部 4×36 bit | 单周期采样事件 + 保持电平；不是握手 |
| data 组合纠正 | 上游 SRAM/DataArray ECC 接口角色向 `io_data_0..31`（32×16 bit）、`io_dataErrorMask_0..31`（32×16 bit）送值 | 任意稳定组合输入，无需上升沿；不受 `reset` 与 `io_tagEnable` 影响 | 下游 MainPipe s3 接口角色在输入稳定后的同一组合拍读取 `io_correctedData_0..31` 全部 32×16 bit | 组合传播（电平），无时钟延迟 |
| 复位 | SoC/模块复位接口角色驱动 `reset`（当前 RTL 为异步高有效） | 任意时刻断言/释放；仅清零 8 个 tag/tagErrorMask 寄存器，不清 data 组合路径 | 外部观察者在 `reset=1`、释放后未使能、复位后新使能三相位读取 `io_correctedTag_0..3`；同拍读取 `io_correctedData_0..31` | 异步电平，优先于 `io_tagEnable`；独立复位合同 open |
| 掩码应用与分类边界 | 上游 DCacheEccDetect/tagCode 与 DataArray ECC 接口角色产生掩码；本层直接使用端口掩码 | 本层对任意给定位模式逐位 XOR，不做分类或内部抑制；分类标志无本层输出端口 | 本层只观察 `io_correctedTag_0..3` / `io_correctedData_0..31` 的逐位结果；`correctable`/`uncorrectable` 由上游 DCacheEccDetect/DataArray ECC 与下游 MainPipe s1/s3 承接 | 组合传播（data）或使能采样后一拍（tag）；分类 out-of-domain |

## 基础事务 API 与独立判据（阶段 9）

阶段 9 在 `ut_project/env/transactions.py` 定义稳定的事务 API，并在 `ut_project/env/oracle.py` 提供不读取 DUT 输出的最小独立输入历史判据；`tests` 通过 `env.submit*` 与 `env.check_outcome` 使用该接口，不直接驱动或轮询物理引脚，也不在 `Execution` 内额外 `Step`。

| 请求类型 | 必需字段 | 可选字段 | 最小合法事务 | 发射/接受/响应/结束 |
|---|---|---|---|---|
| `TagRequest` | `tags[4]`、`masks[4]`、`enable`、`reset` | 无 | `tags=合法 4×36 bit`、`masks=零或单 bit 候选`、`enable=1`、`reset=0` | 发射后仅当 `reset=0 && enable=1` 在上升沿接受（`enabled_edge`）；`enable=0` 为 `hold_disabled`，`reset=1` 为 `reset_priority` 且不接受；响应用使能沿后一拍 `io_correctedTag_0..3` 全 144 bit 快照；`check_outcome` 比较并结清，`finish` 拒绝未消费快照或未比较结果 |
| `DataRequest` | `data[32]`、`masks[32]` | `reset`、`tag_enable`、`tags`、`tag_masks`（未给保持原值） | `data=合法 32×16 bit`、`masks=零或单 bit 候选` | 无握手接受（`accepted=None`，`combinational_settled`）；输入稳定后同拍读取 `io_correctedData_0..31` 全 512 bit；`check_outcome` 比较并结清 |
| `ControlRequest` | 至少 `reset`、`tag_enable` 或 `clock_level` 之一 | 其余控制字段 | `{"reset": 1}`、`{"reset": 0, "tag_enable": 0}` 或 `{"clock_level": 0}` | 异步控制输入立即生效；`clock_level` 通过下降/上升沿将时钟相位切到指定电平（单变量控制，不改变 reset/tag_enable 与输入）；响应为 `CombStable` 快照；`check_outcome` 比较并结清 |
| `ResetRequest` | `tag_enable` | 无 | `{"tag_enable": 0}`（复位断言后以空闲电平释放） | 断言 `reset=1` 并采样清零相位，再以 `reset=0, tag_enable=0` 释放并采样保持相位；两相位均比较并结清 |

请求在 `from_mapping` 边界校验精确字段集合：未知字段、缺失必需字段、向量长度/位宽、0/1 控制值均在触碰任何引脚前抛 `TransactionValidationError`；可选控制字段为 `None` 时保持先前驱动值，不以默认零补齐。响应快照为不可变 `OutputSnapshot`；`check_outcome` 只用 `DCacheEccReference` 从输入历史计算 `expected_tags` / `expected_data`（`O-TAG-XOR`、`O-HOLD`、`O-RESET`、`O-DATA-XOR`、`O-MASK`），不读取 DUT 内部状态或输出生成 expected；比较通过后按 `tag_event`、逐 way/bank 与掩码类别采样功能覆盖。多位掩码仅记录为 `port_stress`，生产可达性仍保持 `S-LEGAL-DOMAIN` 的 deferred/open，复位异步语义与 data 路径不受复位影响仍为 inferred/open。

## 行为等价类、边界与抽样理由

### 等价类与区分性样本

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异（代表错误算法） | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| `S-TAG-ENABLE-BASIC` | reset 后四 way 输入稳定，单个使能上升沿；零掩码或单 bit 掩码 | 四 way 各自独立 36 bit，统一按同一逐位 XOR 规则判定，但逐 way 比较不可合并 | 正确为 captured tag XOR mask；忽略 mask、用 OR/AND、跨 way 共享 mask 或错一拍输出均产生不同观察 | 待实现；当前无 nodeid | planned |
| `S-TAG-ENABLE-BOUNDARY` | 连续使能沿，全 0/全 1/单 bit（覆盖每个 way 与位位置）/交替位模式 | 逐位 XOR 的边界值；大空间不穷举，按位位置与值域抽样并向每 way 分配单 bit 翻转 | 位宽截断、位序翻转、高位丢失或位间串扰会区别于逐位 XOR | 待实现；当前无 nodeid | planned |
| `S-TAG-HOLD` | 使能捕获非零值后多个非使能上升沿，当前输入被持续改变 | 保持历史仅取决于最近使能沿；非使能周期输入变化不改变状态 | 每沿锁存或组合直通当前输入会在保持窗口产生不同输出 | 待实现；当前无 nodeid | planned |
| `S-TAG-HOLD-REENABLE` | 使能 A → 非使能改 B → 再使能 C 的历史序列 | 历史序列改变的是捕获相位；“使能→保持→重使能”与纯保持不等价 | 忽略使能、非使能沿采纳 B、或切换延迟一拍无法与正确序列同答 | 待实现；当前无 nodeid | planned |
| `S-RESET-TAG` | 已捕获非零值后断言复位，覆盖 `io_tagEnable=1` 与 0，保持若干拍后释放，再新使能 | 复位清零与使能捕获是不同优先级结果域；异步断言/释放相位与两个使能电平分别覆盖 | 同步复位、复位被使能覆盖、只清部分 way 或释放后仍残留旧值均产生不同观察 | 待实现；当前无 nodeid | planned |
| `S-RESET-DATA-PATH` | 复位断言与释放期间改变 data/mask，覆盖 `io_tagEnable=0/1` | data 是组合路径，复位是否影响需单独结果域判定 | 若 data 被复位清零或门控，非零输入下输出为 0 而不是 XOR | 待实现；当前无 nodeid | planned |
| `S-DATA-XOR-BASIC` | 32 bank 稳定组合输入，零或单 bit 掩码，不需时钟 | 32 bank 共享同一逐位 XOR 规则但按 bank/位独立比较 | OR、位宽截断、bank 索引错位或寄存一拍与逐位 XOR 不同 | 待实现；当前无 nodeid | planned |
| `S-DATA-XOR-INDEPENDENT` | 固定 data/mask，单变量改变 clock、`io_tagEnable`、`reset`、tag 输入 | 交叉依赖检查：data 输出不应依赖这些控制/时钟 | 把 data 寄存、受 enable 门控或受 reset 清零会改变同拍输出 | 待实现；当前无 nodeid | planned |
| `S-INTERLEAVE-WAY-BANK` | 轮换单个 way（4 个）与单个 bank（32 个）改变输入/掩码，其余保持 | 隔离性义务：逐 way、逐 bank 差分，不能由聚合结果代替 | 广播掩码、共享寄存器或 bank/way 索引错误会改变非目标输出 | 待实现；当前无 nodeid | planned |
| `S-MASK-APPLY-TAG` | 固定 tag，施加全 0、单 bit、多 bit 掩码（多 bit 为端口压力） | 按掩码位数分域；多位合法域 open，与生产可达样本分开记录 | 忽略多位、仅取最低位或用掩码作 OR 会选择不同翻转集合 | 待实现；当前无 nodeid | planned |
| `S-MASK-APPLY-DATA` | 固定 data，施加全 0、单 bit、多 bit 掩码（多 bit 为端口压力） | 同上，data mask 生成器不在工作区，合法域 open | 同上，且 data 掩码若错误截断/错 bank 可区分 | 待实现；当前无 nodeid | planned |
| `S-LEGAL-DOMAIN` | 独立合同确认后按生产可达域送掩码并单列端口压力 | 合法域是未确认前提，不与已定义 XOR 行为混为通过 | 当前不预设多 bit、非法编码、未初始化输入的预期 | 无 | gap |
| `S-UPSTREAM-FLAGS` | 上游正确/不可纠正分类与下游选择 | 本 DUT 无分类输出端口，属于上游/下游责任 | 本层无对应输出，不将上游整机行为算作本层证据 | 无 | out-of-domain |

### 大空间定向与抽样理由

本 DUT 有 4×36 tag 输出位与 32×16 data 输出位，输入空间达数亿至 2^656 量级，逐位 XOR 又对每位独立，全笛卡尔积和全 2^位宽穷举不可行且不增加区分力。因此采用：每个 way 与每个 bank 至少一次单 bit 翻转覆盖所有位位置；全 0、全 1、交替位模式覆盖边界；使能历史覆盖单次、连续、非使能保持与再使能；复位覆盖两个使能电平及断言/释放/新使能相位；data 路径覆盖无时钟/有沿、enable 开关、reset 断言与 tag 输入变化的单变量控制；多位掩码仅作为端口压力单列，不声称生产可达。每个样本仍比较全部 4×36=144 与 32×16=512 bit，不以抽样位宽代替全位比较。

## 类别 × 结果域矩阵

| 类别（行为族） | 正常完成（零/单 bit 合法候选） | 非使能保持/再使能 | 复位清零与释放 | 多位掩码端口压力 | 合法域确认 | 分类/上游行为 |
|---|---|---|---|---|---|---|
| `G-TAG-CORRECT` | planned：`S-TAG-ENABLE-BASIC`、`S-TAG-ENABLE-BOUNDARY` | planned：`S-TAG-HOLD`、`S-TAG-HOLD-REENABLE` | planned：`S-RESET-TAG`、`S-RESET-DATA-PATH` | planned：`S-MASK-APPLY-TAG`，仅端口压力 | gap：`S-LEGAL-DOMAIN` 待独立 tagCode/DCacheEccDetect 合同 | out-of-domain：`S-UPSTREAM-FLAGS`，DCacheEccDetect 分类与 MainPipe 承接 |
| `G-DATA-CORRECT` | planned：`S-DATA-XOR-BASIC`、`S-DATA-XOR-INDEPENDENT`、`S-INTERLEAVE-WAY-BANK` | na：data 为组合路径，无保持历史结果域 | planned：`S-RESET-DATA-PATH` | planned：`S-MASK-APPLY-DATA`，仅端口压力 | gap：`S-LEGAL-DOMAIN` 待 DataArray ECC 合同 | out-of-domain：`S-UPSTREAM-FLAGS`，DataArray ECC/MainPipe 承接 |
| `G-MASK-BOUNDARY` | planned：`S-MASK-APPLY-TAG`、`S-MASK-APPLY-DATA` 的零/单 bit 样本 | na：掩码应用无独立保持历史，相关保持由 tag 行承接 | na：无独立复位结果域，复位由 tag/data 行承接 | planned：`S-MASK-APPLY-TAG`、`S-MASK-APPLY-DATA` 的多位样本，仅端口压力 | gap：`S-LEGAL-DOMAIN` 待上游独立合同 | out-of-domain：可纠/不可纠分类不在本 DUT 端口，由 DCacheEccDetect 与 DataArray ECC 承接 |

未分类输入/字段/历史单列：工作区两份 TODO 草稿当前没有可归属条款，不写入行为族也不作为覆盖；`correctable`/`uncorrectable` 分类标志（OBS-FLAGS）无本层输出端口，已显式标为 out-of-domain；内部 tag/tagErrorMask 寄存器（OBS-TAG-STATE）只能通过 XOR 输出观察，不能据此分别证明存储值；掩码合法域与复位同步/异步语义保持 open。背压、flush/redirect、取消与超时对本 DUT 不适用，不虚构场景。

## 独立 oracle 与代表性错误对照

下表给出每条 oracle 的来源、适用范围、身份/粒度绑定和代表性错误算法。全部来源为 `inferred` 或 `open`，因为启动时没有已提供的独立规格文件；不得把本表或自写文档当作 `confirmed`。

| oracle ID | 来源与依据状态 | 适用范围与身份/粒度 | 独立 expected 算法 | 代表性错误算法与区分方式 |
|---|---|---|---|---|
| `O-TAG-XOR` | `DCacheEcc.scala#L55-L61`、`DCacheEccCorrect.sv#L168-L230`（inferred；确认动作见设计规格） | 4 way，way 索引 `i`=0..3，每 way 36 bit（bit 0..35）；以 `io_tagEnable=1` 上升沿捕获的输入历史为身份，不读取 DUT 内部寄存器 | `io_correctedTag_i[b] = captured_tag_i[b] ^ captured_mask_i[b]` | 忽略 mask、OR/AND、跨 way 共用 mask、位序翻转、只处理低位；均与逐位 XOR 产生不同输出 |
| `O-HOLD` | `DCacheEcc.scala#L55-L56`、`DCacheEccCorrect.sv#L179-L188`（inferred） | 最近一次使能沿的状态历史；非使能上升沿不更新 | 仅在 `io_tagEnable=1 && !reset` 的上升沿更新捕获值，否则保持 | 每沿锁存、组合直通当前输入、enable 反相；保持窗口与再使能边界可区分 |
| `O-RESET` | `DCacheEccCorrect.sv#L168-L178, L227-L262`（inferred；复位同步/异步与 data 路径语义 open） | 8×36 tag/mask 寄存器清零；data 组合路径不引用 reset | `reset=1` 时 `io_correctedTag=0` 且优先于 enable；释放后未使能保持 0；data 仍为当前 XOR | 同步复位、enable 覆盖复位、部分清零、复位清零 data；复位相位与 enable 电平可区分 |
| `O-DATA-XOR` | `DCacheEcc.scala#L63-L66`、`DCacheEccCorrect.sv#L231-L262`（inferred） | 32 bank，bank 索引 `i`=0..31，每 bank 16 bit（bit 0..15）；同拍组合输入为身份 | `io_correctedData_i[b] = io_data_i[b] ^ io_dataErrorMask_i[b]` | OR/AND、截断位宽、bank 错位、寄存一拍、受 enable/reset 门控；组合窗口或单变量控制可区分 |
| `O-ISOLATION` | `DCacheEcc.scala#L59-L66`、`DCacheEccCorrect.sv#L227-L262`（inferred） | 4 way 与 32 bank 的逐单元隔离，按 way/bank 索引和位位置绑定 | 仅目标 way/bank 的输出随其输入/掩码改变，其余输出保持逐位不变 | 共享寄存器、广播掩码、索引交换、位串扰；变化前后全位差分可区分 |
| `O-MASK` | `DCacheEcc.scala#L58-L66`、`DCacheEccCorrect.sv#L227-L262`、`MainPipe.scala#L668-L680`（inferred；多位合法域 open） | tag 36 bit 与 data 16 bit 掩码逐位应用；分类标志无本层端口 | 掩码位 1 翻转、0 保持；多位不内部抑制；不产生本层可观察分类 | 只翻最低位、忽略多位、把多位当非法清零；多位 XOR 输出可区分 |

独立判据只从输入历史与上表数学规则产生，禁止读取 DUT 内部寄存器或复制其边界表达式作为 expected。正负对照通过代表性错误算法在规划样本上产生不同输出模式来检验区分性；本阶段未运行 DUT，相关 nodeid 留待后续执行阶段绑定。

## 未证明范围、残余与关闭条件

- `S-LEGAL-DOMAIN` 保持 deferred / matrix gap：缺 DCacheEccDetect/tagCode 与 DataArray ECC 的独立合同，无法确认 tag 非零掩码仅在 `valid && correctable && !uncorrectable` 时产生以及 data 掩码合法域；需用户提供独立资料后更新来源并补生产可达与端口压力分离的成对比较。
- `S-RESET-TAG` 与 `S-RESET-DATA-PATH` 的 oracle 依据为当前 RTL 推断（异步高有效、仅清 tag 寄存器）；复位同步/异步、释放时序和 data 路径是否应受复位影响仍需设计负责人确认，当前不声称已确认。
- `S-UPSTREAM-FLAGS` 为 out-of-domain：本 DUT 无 `correctable`/`uncorrectable` 输出端口，分类正确性由上游 DCacheEccDetect/DataArray ECC 模块及其合同承接，不能由本 DUT 验证结果推断。
- 所有 active 场景当前均为 planned（尚无已执行运行与 nodeid）；本文件不填写任何未执行的 pass/fail，也不把 planned 当作通过。后续阶段需按本规格实现环境/检查器/用例并运行真实 DUT，再以同轮 run/nodeid 回填矩阵，保留实际 FAIL 与攻击/端口压力单独归因。

```yaml
kind: verification
dut: DCacheEccCorrect
behavior_matrix:
  - scenario: S-TAG-ENABLE-BASIC
    outcome: 正常使能后 io_correctedTag_0..3 等于捕获 tag XOR mask（4×36 bit，逐 way 独立）
    status: planned
  - scenario: S-TAG-ENABLE-BOUNDARY
    outcome: 全 0、全 1、单 bit 与交替位边界模式下的逐位 XOR 及逐 way 独立性
    status: planned
  - scenario: S-TAG-HOLD
    outcome: 非使能上升沿保持最近一次捕获的 XOR 输出，不随当前 tag/mask 输入变化
    status: planned
  - scenario: S-TAG-HOLD-REENABLE
    outcome: 使能→非使能保持→再使能序列的捕获相位与取值切换
    status: planned
  - scenario: S-RESET-TAG
    outcome: 复位清零 tag 寄存器且优先于 enable，释放后未使能保持 0，复位后可重新捕获
    status: planned
  - scenario: S-RESET-DATA-PATH
    outcome: 复位断言与释放期间 io_correctedData 仍等于 data XOR mask，不受复位影响
    status: planned
  - scenario: S-DATA-XOR-BASIC
    outcome: 32 bank 全部 512 bit 的组合 XOR 正常完成，无时钟延迟
    status: planned
  - scenario: S-DATA-XOR-INDEPENDENT
    outcome: data 输出不受时钟、io_tagEnable、reset 与 tag 输入的单变量变化影响
    status: planned
  - scenario: S-INTERLEAVE-WAY-BANK
    outcome: 4 个 tag way 与 32 个 data bank 逐单元独立、无跨 way/bank 串扰
    status: planned
  - scenario: S-MASK-APPLY-TAG
    outcome: tag 零/单 bit 掩码逐位翻转（生产可达候选）及多位掩码端口压力样本
    status: planned
  - scenario: S-MASK-APPLY-DATA
    outcome: data 零/单 bit 掩码逐位翻转（生产可达候选）及多位掩码端口压力样本
    status: planned
  - scenario: S-LEGAL-DOMAIN
    outcome: 掩码合法输入域与生产可达性确认
    status: gap
    reason: 缺少 DCacheEccDetect/tagCode 与 DataArray ECC 独立合同；无法确认多 bit、非法编码与未初始化输入是否合法及生产可达，需用户提供资料后补生产可达与端口压力分离的成对比较
  - scenario: S-UPSTREAM-FLAGS
    outcome: 可纠/不可纠分类标志与上游整机行为
    status: out-of-domain
    reason: 本 DUT 无 correctable/uncorrectable 输出端口，分类由上游 DCacheEccDetect/DataArray ECC 与下游 MainPipe 承接；不在本层观察范围
scenarios:
  - id: S-TAG-ENABLE-BASIC
    requirement: REQ-TAG-ENABLE
    stimulus: 完成一次 reset 后，上游 MainPipe s1 接口角色（单元测试代驱只代表该接口角色）在 io_tag_0..3 与 io_tagErrorMask_0..3 上稳定给出零掩码或单 bit 掩码的四 way 值，并在一个 clock 上升沿驱动 io_tagEnable=1 作为单周期采样事件；沿前后输入保持稳定
    expected: 使能上升沿后的下一拍（下一次上升沿前），io_correctedTag_0..3 全部 4×36 bit 等于该沿捕获的 io_tag_i XOR io_tagErrorMask_i；使能沿当拍仍为上一捕获值；4 个 way 结果相互独立
    oracle: 独立输入历史寄存器模型按使能沿保存的 tag/mask 做逐位 XOR（O-TAG-XOR；来源 DCacheEcc.scala#L55-L61、DCacheEccCorrect.sv#L168-L230，inferred，独立规格 open）；不读取 DUT 内部寄存器
    completion: 每个使能样本在采样沿后的下一拍对全部 144 bit 完成逐位比较，并核对未变化 way 不受影响；覆盖复位后首次使能与连续使能两拍
    status: active
  - id: S-TAG-ENABLE-BOUNDARY
    requirement: REQ-TAG-ENABLE
    stimulus: reset 释放后，上游 MainPipe s1 接口角色在连续使能上升沿依次送全 0、全 1、覆盖每个 way 与位位置的单 bit、以及交替位模式的 io_tag_i 与单 bit/零掩码；io_tagEnable=1 每个上升沿采样，输入从沿前稳定到沿后
    expected: 每个使能沿后的下一拍，io_correctedTag_i 全 36 bit 与该沿捕获值逐位 XOR 相同，掩码位 1 翻转、0 保持，无位宽裁剪或跨 way 位串扰
    oracle: 独立逐位 XOR 模型与输入采样历史（O-TAG-XOR，O-ISOLATION；inferred/open）
    completion: 逐样本比较全部 144 bit；4 个 way 与 36 个 bit 位置均有非零翻转样本，每样本比较完成后才推进下一使能沿
    status: active
  - id: S-TAG-HOLD
    requirement: REQ-TAG-HOLD
    stimulus: 一次 io_tagEnable=1 上升沿捕获非零 tag/mask 后，在随后多个 clock 上升沿保持 io_tagEnable=0（保持电平），同时改变 io_tag_0..3 与 io_tagErrorMask_0..3；全程无 reset
    expected: 每个非使能上升沿后的周期，io_correctedTag_i 保持最近一次使能沿捕获值的 XOR 全部位不变，不随当前 io_tag/io_tagErrorMask 变化；使能沿当拍输出仍为旧值
    oracle: 独立历史模型仅在 io_tagEnable=1 且 reset 无效的上升沿更新捕获值（O-HOLD；inferred）
    completion: 对保持窗口内每个上升沿后的周期比较全部 144 bit，至少覆盖两个连续非使能沿并确认没有新捕获
    status: active
  - id: S-TAG-HOLD-REENABLE
    requirement: REQ-TAG-HOLD
    stimulus: 由上游接口角色在 clock 上升沿按“使能捕获 A → 非使能并改输入为 B（保持电平）→ 再次使能捕获 C”的顺序驱动 io_tagEnable 与 io_tag_0..3/io_tagErrorMask_0..3；无 reset
    expected: 捕获 A 后输出 A 的 XOR，非使能窗口保持 A 的 XOR 而不采纳 B，再次使能沿后的下一拍切换为 C 的 XOR
    oracle: 独立输入历史与采样沿序列模型（O-HOLD；inferred）
    completion: 逐拍比较 A、保持窗口、C 三阶段全部 144 bit，确认切换边界正确且无旧值残留
    status: active
  - id: S-RESET-TAG
    requirement: REQ-RESET
    stimulus: 已由使能沿捕获非零 tag/mask 后，SoC/模块复位接口角色在 clock 边沿之间（异步）与边沿上断言 reset=1，分别覆盖 io_tagEnable=1 与 io_tagEnable=0 两种电平；保持 reset 若干拍后释放，释放后先保持 io_tagEnable=0，再由一次使能沿送新非零值
    expected: reset 为高期间 io_correctedTag_0..3 全 0 且优先于 io_tagEnable=1（使能沿不能写入）；reset 释放后未使能期间保持 0；新使能沿后恢复新捕获值 XOR；reset 仅作用于 tag 寄存器
    oracle: 按当前生成 RTL 推断的异步高有效优先清零模型（O-RESET；inferred；独立复位合同 open）；不读取 DUT 内部状态
    completion: 分别比较 reset 断言中（含 enable=1 与 enable=0）、释放后未使能、复位后新使能三阶段全部 144 bit
    status: active
  - id: S-RESET-DATA-PATH
    requirement: REQ-RESET
    stimulus: reset 断言期间与释放后，data 生产者接口角色持续改变 io_data_0..31 与 io_dataErrorMask_0..31（组合输入），覆盖 io_tagEnable=0/1，不依赖 clock 沿
    expected: io_correctedData_0..31 在 reset 断言与释放期间始终等于当前 io_data_i XOR io_dataErrorMask_i（512 bit），不被 reset 清零或门控；tag 清零不改变 data 行为
    oracle: 独立组合 XOR 模型（O-DATA-XOR、O-RESET；inferred，data 路径复位语义 open）
    completion: 在 reset=1、reset 释放、io_tagEnable=0/1 各至少一个稳定组合窗口比较全部 512 bit
    status: active
  - id: S-DATA-XOR-BASIC
    requirement: REQ-DATA-XOR
    stimulus: 上游 SRAM/DataArray ECC 接口角色在 io_data_0..31 与 io_dataErrorMask_0..31 上稳定给出零掩码或单 bit 掩码的 32 bank 数据（组合电平，无需 clock 沿），下游 MainPipe s3 接口角色同拍读取 io_correctedData_0..31
    expected: 输入稳定后的同一组合拍，io_correctedData_i 等于 io_data_i XOR io_dataErrorMask_i，对全部 32×16=512 bit 逐位成立，无时钟延迟或寄存
    oracle: 独立逐位 XOR 模型（O-DATA-XOR；来源 DCacheEcc.scala#L63-L66、DCacheEccCorrect.sv#L231-L262，inferred）
    completion: 每个组合向量在输入稳定后对全部 512 bit 逐位比较；覆盖全部 32 bank 与每 bank 16 bit 位置，含全 0、全 1、单 bit
    status: active
  - id: S-DATA-XOR-INDEPENDENT
    requirement: REQ-DATA-XOR
    stimulus: 固定 io_data/io_dataErrorMask 后，分别单变量改变 clock 电平、io_tagEnable（0/1）、reset（0/1）以及 tag 输入，在同拍组合窗口观察
    expected: io_correctedData_0..31 始终仅由当前 io_data 与 io_dataErrorMask 决定，不随 clock、io_tagEnable、reset 或 tag 输入改变
    oracle: 独立组合函数模型与单变量控制（O-DATA-XOR；inferred）
    completion: 每个单变量控制窗口比较全部 512 bit，确认无额外依赖且无时钟延迟
    status: active
  - id: S-INTERLEAVE-WAY-BANK
    requirement: REQ-BANK-INDEPENDENT
    stimulus: tag 侧在使能沿场景中单独改变一个 way 的 io_tag/io_tagErrorMask（其余 3 way 固定），依次轮换全部 4 way；data 侧在组合场景中单独改变一个 bank 的 io_data/io_dataErrorMask（其余 31 bank 固定），依次轮换全部 32 bank
    expected: tag 路径仅目标 way 的 36 bit correctedTag 变化，其余 3 way 保持；data 路径仅目标 bank 的 16 bit correctedData 变化，其余 31 bank 保持；无跨 way/bank 串扰
    oracle: 独立逐位 XOR 模型与单变量差分对照（O-ISOLATION；inferred）
    completion: 4 个 way 与 32 个 bank 分别完成变化前后全位比较（tag 144 bit 在使能后一拍，data 512 bit 同拍）；每次变更须实际翻转目标输出
    status: active
  - id: S-MASK-APPLY-TAG
    requirement: REQ-MASK-APPLY
    stimulus: 固定 io_tag_i，在 io_tagEnable=1 的上升沿分别施加全 0、单 bit、多 bit 的 io_tagErrorMask_i；多位样本标注为端口压力，不声称生产可达
    expected: io_correctedTag_i 与 io_tag_i 按位 XOR：mask=0 保持原值、单 bit 翻转对应位、多 bit 全部对应位翻转且不被内部抑制；本层无分类标志端口（OBS-FLAGS 出域）
    oracle: 独立按位 XOR 模型（O-MASK；inferred；多位合法域 open）
    completion: 全 0、单 bit、多 bit 每类在使能后一拍比较全部 144 bit；零与单 bit 记生产可达候选，多位仅记端口压力
    status: active
  - id: S-MASK-APPLY-DATA
    requirement: REQ-MASK-APPLY
    stimulus: 固定 io_data_i，在组合输入上分别施加全 0、单 bit、多 bit 的 io_dataErrorMask_i（多位标注端口压力），无需 clock 沿
    expected: io_correctedData_i 逐位等于 io_data_i XOR mask，掩码位 1 翻转、0 保持，多位不抑制；本层无分类端口输出
    oracle: 独立按位 XOR 模型（O-MASK、O-DATA-XOR；inferred；data ECC 掩码合法域 open）
    completion: 每类向量同拍比较全部 512 bit；零/单 bit 与多位分开记录，不把多位当生产可达通过
    status: active
  - id: S-LEGAL-DOMAIN
    requirement: REQ-LEGAL-DOMAIN
    stimulus: 待取得独立合同后，由 DCacheEccDetect/tagCode 与 DataArray ECC 的生产者接口角色按生产可达域送掩码：tag 仅在 valid && correctable && !uncorrectable 时非零，data 来自 data_ecc.errorMask；并单列端口压力实验
    expected: 合法输入域由独立合同确认，当前未定义；不预设多 bit、非法编码或未初始化输入的预期
    oracle: 尚无独立依据；DCacheEcc.scala#L27-L41 与 MainPipe.scala#L412-L422 仅 inferred，需独立合同
    completion: 取得合同并补充生产可达与端口压力分离的成对比较后才能关闭；当前保持 deferred
    status: deferred
    reason: 缺少 DCacheEccDetect/tagCode 与 DataArray ECC 的独立规格，无法确认掩码合法域与生产可达性；需用户提供独立资料后重启确认并补定向比较
  - id: S-UPSTREAM-FLAGS
    requirement: REQ-MASK-APPLY
    stimulus: 上游 DCacheEccDetect 与 DataArray ECC 产生 correctable/uncorrectable 标志并在 MainPipe s1/s3 使用；本 DUT 无该输出端口
    expected: 本层不观察也不承诺分类标志；由上游 DCacheEccDetect/DataArray ECC 与下游 MainPipe 承接
    oracle: 无本层端口；MainPipe.scala#L415-L419 与 #L668-L673 为上游/下游承接，非本 DUT 证据
    completion: 不在本层完成；若需分类正确性须在上游模块及其独立合同中验证
    status: out-of-domain
    reason: 本 DUT 无 correctable/uncorrectable 输出端口，分类属于上游 DCacheEccDetect 与 DataArray ECC 责任；不把上游整机行为当作本层观察
```
