
# LoadUnitDataPath 验证规格

## 范围、来源与依据边界

本验证规格对应 Toffee UT 工程 `ut_project` 中的单模块 DUT `LoadUnitDataPath`（128 位固定配置）。输入准备路径为 `derive`：启动时没有提供独立需求文档或 owner 批准的接口/微架构合同。设计依据来自 `ut_project/docs/spec/design/LoadUnitDataPath.md` 的候选行为要求（`inferred`/`open`）；其来源是生成 RTL 与同源 Scala，只能支持 characterization，不能自动成为独立正确性证明。

本阶段只维护场景、类别 × 结果域矩阵、独立 oracle 来源、完成义务和未证明范围；**不填写尚未执行的 pass/fail**。所有 active 场景当前均为 `planned`，实际结果由后续环境、模型、checker 与测试实现后的同轮原生运行回执给出。独立判据或观察不足的部分保持 `gap` 或 `out-of-domain`，不为了追覆盖率扩大非法激励或删掉难验行为。

## 行为划分与等价类

行为族沿用设计规格的 8 个分组：G-CLK-RST、G-PIPE、G-MERGE、G-SHIFT、G-TAIL、G-EXT、G-UNKNOWN、G-DOMAIN，分别对应要求 LDP-CLK-RST、LDP-PIPE、LDP-MERGE、LDP-SHIFT、LDP-TAIL、LDP-EXT、LDP-UNKNOWN、LDP-DOMAIN。

本 DUT 是固定 2 拍延迟流水，没有 `ready`/`valid` 握手、没有输出有效标志、没有 `kill` 输入。以下事务描述均以公开端口为准：

- **接受条件**：生产者在 `io_s1Meta_valid=1` 的周期于上升沿前稳定驱动 `io_s1Meta_bits_*`，该上升沿采样即接受，无背压；空拍为 `io_s1Meta_valid=0`，使 S2 元数据保持旧值且不产生新的有效输出。
- **S2 响应条件**：被接受事务在下一周期处于 S2，S2 响应生产者在该 S2 周期把 `io_s2SqForwardResp_*`、`io_s2SbufferForwardResp_*`、`io_s2UncacheForwardResp_*`、`io_s2MSHRForwardResp_*`、`io_s2TLDForwardResp_*`、`io_s2UncacheBypassResp_bits_data`、`io_s2DCacheResp_bits_data` 与当前 S2 事务同拍对齐。合法前提：sq/sbuffer/uncache/MSHR 无响应时其 mask 置 0；rawData 在 S2 拍提供；TLD 以唯一导出的 `io_s2TLDForwardResp_valid` 作整拍选择。
- **观察条件**：DUT 未导出 `s3Valid`。接收端/观察者由 `io_s1Meta_valid` 与 `io_reset` 的公开历史维护独立影子 S2/S3 valid，仅在 `io_s1Meta_valid` 被上升沿采样后的第 2 个上升沿（影子 S3 valid=1 的 S3 拍）检查 `io_s3ShiftData[127:0]` 与 `io_s3ShiftAndExtData[127:0]`；无效拍不比较 payload，也不读取 DUT 内部寄存器作为判据。
- **身份与粒度**：事务身份按 S1 接受周期建立；数据字节 j 位于 `[8j+7:8j]`（j=0 为最低字节，j=15 为最高字节），`forwardData_j` 对应字节 j；`bankOffset` 为 4 位字节单位；扩展结果高 64 位为 `[127:64]`、低 64 位为 `[63:0]`。

| 类别/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/比较位置 | 状态 |
|---|---|---|---|---|---|
| S-RST-INFLIGHT | 复位前有已接受事务在途，异步 reset 高有效并在后续沿前释放 | 复位取消与有效位清除按独立影子 valid 模型处理 | 错误实现保留旧有效或在复位后吐出在途输出，正确实现不产生该有效输出 | 影子 S3 valid 拍比较两个输出；复位后新事务单独比较 | planned |
| S-RST-EMPTY | 空拍期间复位，释放后保持空拍再驱动新事务 | 验证复位后无伪有效输出 | 错误实现复位释放后多出有效拍 | 影子 S3 valid=0 拍不比较 payload；新事务有效拍比较 | planned |
| S-PIPE-B2B | 连续多拍 `io_s1Meta_valid=1`，每拍事务元数据与 S2 响应可区分 | 固定 2 拍延迟与连续拍身份对应 | 延迟错误、丢事务、重排或重复会在对应拍输出不同 | 每个事务第 2 个上升沿影子 S3 valid=1 拍比较 | planned |
| S-PIPE-BUBBLE | 有效事务间插入单拍或连续空拍 | 空拍保持与无额外有效输出 | 错误实现空拍产生有效输出或污染下一事务 | 影子 S3 valid 序列与输出逐拍比较 | planned |
| S-MERGE-PRIO | 非 tail、bankOffset=0，相邻优先级 mask 字节重叠且各源字节值可区分 | 六优先级逐字节合并 | 反转相邻优先级会在重叠字节输出错误来源 | S3 有效拍按字节比较 `io_s3ShiftData` | planned |
| S-MERGE-NC-MMIO | 同一非零 uncache mask 下成对切换 `isNCReplay`/`isMMIOReplay` | NC mask 门控与 MMIO rawData 选择分离 | 错误实现用 MMIO 放行 nc mask 或忽略 NC 门控 | 成对 S3 有效拍字节比较 | planned |
| S-MERGE-RAW-SEL | forward mask 全 0 且 TLD valid=0，两种 rawData 取值不同 | rawData 选择结果域 | 错误实现选错 dcache/uncacheBypass | S3 有效拍 128 位逐字节比较 | planned |
| S-MERGE-TLD | TLD valid=1 整拍数据与部分高优先级 mask 叠加 | 整拍 TLD 与逐字节优先级交叉 | 错误实现 TLD 覆盖高优先级或仅在部分字节生效 | S3 有效拍逐字节比较 | planned |
| S-MERGE-NO-RESP | 所有 forward mask=0 且 TLD valid=0，仅 rawData 提供 | 合法无响应域 | 错误实现把残留 forwardData 当有效 | S3 有效拍逐字节比较 | planned |
| S-SHIFT-OFFSETS | 非 tail，bankOffset=0..15 遍历，逐字节可区分数据 | 16 个 one-hot 移位选择与高位补零 | 左移、半字节移位、未补零或 offset 解码错误 | S3 有效拍 128 位逐位比较 | planned |
| S-SHIFT-PATTERNS | 非 tail，边界 offset 0/1/8/15 配正负与交替数据模式 | 区分位移方向、字节单位与符号位干扰 | 错误算法在边界数据上输出不同 | S3 有效拍 128 位逐位比较 | planned |
| S-TAIL-PAIR | 紧邻 head(isUnalignHead=1) 后跟 tail(isUnalignHead=0)，head offset 0/1/8/15 及 1..15 扫描 | 候选 head/tail 合并公式与 one-hot 边界 | 错用当前 shiftHead、移位量错或 offset 0 误选 | head/tail 各自 S3 有效拍比较 | planned |
| S-EXT-ZERO | 非 tail、已编码 8/16/32 位零扩展类，数据符号位正负各一 | 9 类 one-hot 扩展 | 错误符号扩展或位宽截断 | S3 有效拍 `io_s3ShiftAndExtData` 逐位比较 | planned |
| S-EXT-SIGN | 非 tail、已编码 8/16/32 位符号扩展类，数据符号位正负各一 | 9 类 one-hot 扩展 | 错误零扩展或位宽截断 | S3 有效拍 `io_s3ShiftAndExtData` 逐位比较 | planned |
| S-EXT-PASS64 | 非 tail、已编码 64 位原样类 | 原样 64 位与高 64 位为 0 | 错误截断或改变低 64 位 | S3 有效拍 128 位比较 | planned |
| S-EXT-NANBOX | 非 tail、`0x02`/`0x04` 且 `fpWen=1` | 两种 NaN box 填充 | 高 48/32 位填 0 或填错 | S3 有效拍 128 位比较 | planned |
| S-EXT-FPWEN-PAIR | 同一数据下 `0x02`/`0x04` 与 `0x42`/`0x44` 分别 `fpWen=0/1` 成对 | 编码别名与 fpWen 交互 | 错误地让 `0x42/0x44` 受 fpWen 影响或让 `0x02/0x04` 恒走符号扩展 | 成对 S3 有效拍 128 位比较 | planned |
| S-UNKNOWN-OBS | 非 tail、未编码 fuOpType 域外观察 | 未编码全 0 one-hot 候选行为 | 错误实现给未编码值非零扩展或影响移位 | S3 有效拍比较扩展全 0 与移位结果 | planned |
| S-DOMAIN-LEGAL | 仅公开端口构造合法前态，遵守 mask=0 与 S2 同拍对齐 | DUT 公开端口观察边界 | 错误实现依赖内部状态或缺失 valid 端口行为 | S3 有效拍公开输出比较 | planned |

## 类别 × 结果域矩阵

结果域按本 DUT 适用项取：正常完成（固定 2 拍延迟有效输出）、边界/历史（空拍、背靠背、边界值、tail 配对）、复位/取消、响应/重放域（forward、NC、MMIO、rawData、无响应）、域外/残余（未编码 fuOpType、缺失 valid 端口、上游责任）。每格只引用已声明场景或写明不适用/出域依据；`planned` 是计划不是 PASS，本阶段没有 pass/fail 格。

| 行为族 × 结果域 | 正常完成 | 边界/历史 | 复位/取消 | 响应/重放域 | 域外/残余 |
|---|---|---|---|---|---|
| G-CLK-RST | na：复位本身不产生正常事务结果，正常事务由 G-PIPE 承接 | S-RST-EMPTY（planned） | S-RST-INFLIGHT（planned）；S-RST-BOUNDARY（gap：独立复位/取消合同缺失） | na：DUT 无响应域端口 | na：复位释放沿与在途取消待合同确认，见 S-RST-BOUNDARY |
| G-PIPE | S-PIPE-B2B（planned） | S-PIPE-BUBBLE（planned） | na：复位域见 G-CLK-RST | na：无响应域交互 | S-PIPE-NO-HS（na：DUT 无 ready/valid 握手与背压；背压/取消由上游承接） |
| G-MERGE | S-MERGE-PRIO（planned）；S-MERGE-TLD（planned） | S-MERGE-NO-RESP（planned） | na：复位域见 G-CLK-RST | S-MERGE-NC-MMIO（planned）；S-MERGE-RAW-SEL（planned） | S-MERGE-VALID-GAP（gap：forward/rawData valid 未导出，mask=0 与同拍对齐前提未确认） |
| G-SHIFT | S-SHIFT-OFFSETS（planned） | S-SHIFT-PATTERNS（planned） | na：复位域见 G-CLK-RST | na：移位结果域不依赖响应来源 | na：移位方向/字节单位仅 inferred，独立合同待确认（记录于 S-SHIFT-OFFSETS 说明） |
| G-TAIL | S-TAIL-PAIR（planned，候选边界 0/1/8/15 与 1..15 扫描） | S-TAIL-BUBBLE（gap：head 后空拍/孤立 head 合法性未确认） | na：复位域见 G-CLK-RST | na：tail 合并使用已合并 S2 数据，响应域由 G-MERGE 承接 | S-TAIL-RANGE（gap：head offset 合法范围 (8,15] 与 RTL 1..15 的差异待上游合同确认） |
| G-EXT | S-EXT-ZERO（planned）；S-EXT-SIGN（planned）；S-EXT-PASS64（planned）；S-EXT-NANBOX（planned） | S-EXT-FPWEN-PAIR（planned，编码别名与 fpWen 成对控制） | na：复位域见 G-CLK-RST | na：扩展不依赖响应域 | S-EXT-ENCODING-GAP（gap：编码全集/高位别名合法性待译码合同确认） |
| G-UNKNOWN | na：未编码值不属于已确认正常完成域 | S-UNKNOWN-OBS（planned：域外观察候选全 0 与独立移位） | na：复位域见 G-CLK-RST | na：未编码不依赖响应域 | S-UNKNOWN-LEGAL（gap：未编码 fuOpType 是否合法待设计/译码合同确认） |
| G-DOMAIN | S-DOMAIN-LEGAL（planned） | S-DOMAIN-CONTRACT-GAP（gap：上游 LoadUnitS0/S1/S2 合同与独立接口文档缺失） | na：复位域见 G-CLK-RST | na：响应产生由上游承接，见 S-DOMAIN-UPSTREAM | S-DOMAIN-UPSTREAM（out-of-domain：响应产生、tail 注入、kill/redirect、地址/异常/权限、写回选择、整核集成）；S-DOMAIN-NO-FAULT（na：DUT 无 fault/异常输出端口） |

未分类项：无已知未归属的输入事务族；若后续新增 fuOpType 编码、响应来源或历史组合，须同步更新本矩阵、场景与一致性自检，不得放入“其他”兜底。大空间说明：`fuOpType` 12 位、五路 mask×data 与两路 rawData 的组合空间不做全笛卡尔积；采用单源基线、相邻优先级定向重叠、NC/MMIO 成对控制、字节边界 j=0/7/8/15 抽样和 9 类编码 × `fpWen` 交叉覆盖，其余组合由独立逐字节模型在后续随机/扩展用例中补充，未执行范围仍保持未证明。

## 独立 oracle 来源与适用域

本阶段按 independent-oracle 方法给每个 expected 标注来源和边界，不读取 DUT 内部信号或照抄 RTL 边界表达式作为答案。

| 判据/模型 | 独立来源与状态 | 适用域与单位/身份 | 代表性错误算法（应被区分） | 成对控制/待确认项 |
|---|---|---|---|---|
| 影子流水 valid 与事务身份 | 仅由公开 `io_s1Meta_valid`、`io_reset` 与 `io_s1Meta_bits_isUnalignHead` 历史构建；固定 2 拍延迟本身为 inferred | S1 接受周期为身份，S3 拍为比较相位 | 延迟 1/3 拍、空拍多出有效、复位后保留有效 | 复位前后有效拍成对；复位释放沿与在途取消 open（S-RST-BOUNDARY） |
| 逐字节合并模型 | 公开 S2 响应输入按优先级 sq→nc(需 isNCReplay)→sbuffer→mshr→tld→rawData 的独立函数；优先级/NC 规则 inferred | 字节 j=[8j+7:8j]，每字节独立，TLD 整拍 | 优先级反转、nc mask 未与 isNCReplay 相与、MMIO 误放行 nc mask、rawData 选择反、字节序反 | NC/MMIO 成对；j=0/15 边界；无响应 mask=0 前提 open（S-MERGE-VALID-GAP） |
| 逻辑右移模型 | 独立公式 `data >> (8*bankOffset)`，高位补零；方向与字节单位 inferred | 非 tail 事务的 128 位数据，bankOffset 0..15 | 左移、按位/半字节移位、未补零、offset one-hot 错 | offset 0/1/8/15 与 0..15 全扫；数据模式正负/交替成对 |
| head/tail 合并模型 | 由公开前一 S2 有效 head 的 isUnalignHead/bankOffset 与当前 tail 数据计算 `head_shifted OR (tail_data << (8*(16-head_offset)))`，offset=0 无 tail 选择；配对规则 open | head/tail 各自有效拍；不读取内部 s3IsUnalignTail | 使用当前 shiftHead、左移量写成 8*head_offset、offset=0 误选或 tail 未合并 | head offset 0/1/8/15 与 1..15 扫描；配对与范围 open（S-TAIL-BUBBLE/S-TAIL-RANGE） |
| 扩展/NaN box 参考函数 | 独立按 9 类编码集合计算低 64 位零扩展/符号扩展/原样/NaN box，高 64 位恒 0；编码表 inferred | s3ShiftData[63:0] 与高 64 位；`0x42/0x44` 恒整数符号扩展 | `0x42/0x44` 误随 fpWen 变 NaN box、NaN box 填 0、高 64 位非 0、位宽截断 | `0x02/0x04` 与 `0x42/0x44` × fpWen=0/1 成对；符号位正负成对；编码全集 open（S-EXT-ENCODING-GAP） |
| 未编码观察判据 | 独立移位模型 + 候选“one-hot 全 0 则扩展高低 64 位均 0”；合法性 open | 未编码 fuOpType 的域外观察 | 给未编码值非零扩展或影响移位 | 至少一个未编码值记录；不计入 confirmed PASS（S-UNKNOWN-LEGAL） |
| 公开端口责任边界 | 仅使用 `io_s1Meta_*`、`io_s2*` 输入与两个 128 位输出；上游前提来自候选 producer 合同 | 不观察内部寄存器；producer/consumer 身份按公开端口定义 | 从内部状态或缺失 valid 端口推断 DUT 已验证 | 上游合同与有效信号缺失 open（S-DOMAIN-CONTRACT-GAP） |

## 场景与完成义务

以下场景以硬件事务描述 stimulus 与 completion：S1 元数据生产者代驱上游接口角色，在 `io_s1Meta_valid=1` 的上升沿向 DUT 的 `io_s1Meta_bits_*` 送事务；S2 响应生产者在下一 S2 周期向 DUT 的 `io_s2*` 送同拍响应；S3 消费端/观察者在 `io_s1Meta_valid` 被采样后的第 2 个上升沿（影子 S3 valid=1）检查 `io_s3ShiftData[127:0]` 与 `io_s3ShiftAndExtData[127:0]`。DUT 无握手输出，有效事件是单周期采样事件；空拍为保持电平（`io_s1Meta_valid=0`）；S3 输出为寄存器驱动的组合传播结果。所有场景的 expected 均为待验证计划，不是已运行 PASS。

```yaml
kind: verification
dut: LoadUnitDataPath
behavior_matrix:
  - scenario: S-RST-INFLIGHT
    outcome: 在途事务期间异步复位清除有效位并恢复新事务有效输出
    status: planned
  - scenario: S-RST-EMPTY
    outcome: 空拍期间复位后无伪有效输出且新事务输出正确
    status: planned
  - scenario: S-RST-BOUNDARY
    outcome: 复位释放沿与在途取消语义确认
    status: gap
    reason: 缺少独立时钟/复位/取消合同，在途事务复位后是否必须消失与首拍有效性未确认；需设计负责人提供合同并补成对实验
  - scenario: S-PIPE-B2B
    outcome: 连续有效事务固定 2 拍延迟与身份对应
    status: planned
  - scenario: S-PIPE-BUBBLE
    outcome: 单拍与连续空拍保持旧值且无额外有效输出
    status: planned
  - scenario: S-PIPE-NO-HS
    outcome: ready/valid 握手与背压结果域
    status: na
    reason: DUT 无 ready 输入、无 valid 输出且无背压端口；该结果域不适用，背压与取消由上游 LoadUnitS1/S0 承接
  - scenario: S-MERGE-PRIO
    outcome: 六优先级相邻重叠字节合并与字节序
    status: planned
  - scenario: S-MERGE-NC-MMIO
    outcome: isNCReplay 门控与 isMMIOReplay rawData 选择成对控制
    status: planned
  - scenario: S-MERGE-RAW-SEL
    outcome: rawData 在 dcache 与 uncacheBypass 间按 replay 选择
    status: planned
  - scenario: S-MERGE-TLD
    outcome: TLD 整拍 valid 与高优先级 mask 交叉
    status: planned
  - scenario: S-MERGE-NO-RESP
    outcome: 合法无响应 mask=0 时仅 rawData 输出
    status: planned
  - scenario: S-MERGE-VALID-GAP
    outcome: forward/rawData valid 缺失与无响应 mask=0 前提确认
    status: gap
    reason: sq/sbuffer/uncache/MSHR forward 与 rawData 的 valid 未导出，上游 mask=0 与 S2 同拍对齐假设未由合同确认；需 LoadUnitS0/S1/S2 合同确认，确认前仅作为 producer 前提
  - scenario: S-SHIFT-OFFSETS
    outcome: bankOffset 0..15 逻辑右移与高位补零
    status: planned
  - scenario: S-SHIFT-PATTERNS
    outcome: 边界 offset 与数据模式区分移位方向/字节单位
    status: planned
  - scenario: S-TAIL-PAIR
    outcome: 候选 head/tail 成对合并与 head offset 0/1/8/15 边界
    status: planned
  - scenario: S-TAIL-BUBBLE
    outcome: head 后空拍/孤立 head/head 后无关事务的合法性
    status: gap
    reason: 上游 unaligned 注入时序与 head/tail 成对关系未确认；需 LoadUnitS0/S1 producer 合同确认，确认前不能把孤立 head 或乱序序列当正常功能反例
  - scenario: S-TAIL-RANGE
    outcome: head bankOffset 合法范围（含 0、8 边界）
    status: gap
    reason: Scala 注释称 head offset 在 (8,15]，RTL 解码 1..15 且 0 无 tail 选择位，producer 可达范围未确认；需上游合同确认并覆盖边界
  - scenario: S-EXT-ZERO
    outcome: 8/16/32 位零扩展与高 64 位为 0
    status: planned
  - scenario: S-EXT-SIGN
    outcome: 8/16/32 位符号扩展与正负符号边界
    status: planned
  - scenario: S-EXT-PASS64
    outcome: 64 位原样输出与高 64 位为 0
    status: planned
  - scenario: S-EXT-NANBOX
    outcome: 16/32 位 NaN box 高 48/32 位填 1
    status: planned
  - scenario: S-EXT-FPWEN-PAIR
    outcome: 0x02/0x04 与 0x42/0x44 的 fpWen 成对交互
    status: planned
  - scenario: S-EXT-ENCODING-GAP
    outcome: fuOpType 编码全集与高位别名合法性确认
    status: gap
    reason: 0x40/0x50/0x52/0x54/0x72/0x74 等高位别名与 9 类编码全集未由独立译码/ISA 合同确认；需设计负责人提供编码表
  - scenario: S-UNKNOWN-OBS
    outcome: 未编码 fuOpType 候选扩展全 0 与移位独立的域外观察
    status: planned
  - scenario: S-UNKNOWN-LEGAL
    outcome: 未编码 fuOpType 是否合法及要求输出 0
    status: gap
    reason: 未编码 fuOpType 合法性属设计/译码合同 open；需 owner 确认，确认前域外观察不计入 confirmed PASS
  - scenario: S-DOMAIN-LEGAL
    outcome: 仅公开端口合法前态与观察边界
    status: planned
  - scenario: S-DOMAIN-UPSTREAM
    outcome: 上游响应产生、tail 注入、kill/redirect、地址/异常/权限、写回选择与整核集成
    status: out-of-domain
    reason: 上述行为不出现在 DUT 端口或责任内，由 NewLoadUnit 其余流水、上游 producer 与整核集成承接，不能由本 DUT 的 PASS 替代
  - scenario: S-DOMAIN-NO-FAULT
    outcome: fault/异常错误结果域
    status: na
    reason: DUT 无错误/异常输出端口与 kill 输入；异常/权限与取消由上游或外部代理承接
  - scenario: S-DOMAIN-CONTRACT-GAP
    outcome: 上游 LoadUnitS0/S1/S2 合同与独立接口文档确认
    status: gap
    reason: 启动时无独立接口/微架构文档，响应同拍对齐、mask 置零、kill/redirect 语义与合法输入域仅 inferred；需用户提供独立资料后重启确认
scenarios:
  - id: S-RST-INFLIGHT
    requirement: LDP-CLK-RST
    stimulus: "S1 生产者在连续有效上升沿向 io_s1Meta_* 送入可区分事务（含 isUnalignHead=1 的 head 与随后 tail），S2 生产者按 S2 周期对齐响应；在事务已接受且在途（位于 S2/S3）时，于两个上升沿之间异步拉高 io_reset=1 并在后续上升沿前释放，随后驱动一个新的合法 s1Meta 事务；复位期间与释放后无效拍不比较 payload。"
    expected: "异步 reset 清 s2Valid、isUnalignTail、s3Valid；复位后在途旧事务不产生影子 S3 valid=1 的输出；复位不门控输出且不清 payload，但无效拍不期望确定值；释放后新接受事务在其影子 S3 valid 拍输出正确移位/扩展结果。"
    oracle: "仅由公开 io_s1Meta_valid、io_reset、io_s1Meta_bits_isUnalignHead 历史维护的影子 S2/S3 valid 与 tail 标志，加独立合并/移位/扩展模型；不读取 DUT 内部寄存器。"
    completion: "至少比较一次复位前有效拍，确认复位清影子 S2/S3 valid 且旧事务无有效输出，再比较至少一次复位后新事务有效拍；非取消事务接受数等于比较数；记录复位释放沿与在途取消 open。"
    status: active
  - id: S-RST-EMPTY
    requirement: LDP-CLK-RST
    stimulus: "S1 生产者保持 io_s1Meta_valid=0 至少 2 拍的空拍期间异步拉高并释放 io_reset，释放后继续空拍至少 2 拍，再在上升沿送入一个合法事务；S2 响应按该事务 S2 拍对齐。"
    expected: "空拍期间与复位释放后不出现影子 S3 valid=1 的伪有效输出；无效拍 payload 不比较；首个新事务在第 2 个上升沿影子 S3 valid=1 拍输出正确结果。"
    oracle: "公开 valid/reset 历史的影子 valid 模型与独立事务模型。"
    completion: "核对复位释放后至少 2 个影子 S3 valid=0 拍，再比较首个有效输出；空拍无额外有效事件，接受数等于比较数。"
    status: active
  - id: S-RST-BOUNDARY
    requirement: LDP-CLK-RST
    stimulus: "需要独立复位/取消合同定义复位释放沿（同步/异步边界）与在途事务取消义务后，在 S1/S2/S3 不同在途相位施加 reset 并观察首拍与后续事务。"
    expected: "待设计负责人合同确认：在途事务复位后是否必须消失、reset 释放沿与首拍有效性、payload 是否需确定值。"
    oracle: "当前无独立时钟/复位/取消依据；仅候选 RTL 行为，不能作为独立正确性证明。"
    completion: "取得独立合同并补充成对实验前保持未证明；本轮不声称已验证该边界。"
    status: deferred
    reason: "缺少独立时钟/复位/取消合同，复位释放沿与在途取消边界 open；需设计负责人提供合同后补场景。"
  - id: S-PIPE-B2B
    requirement: LDP-PIPE
    stimulus: "S1 生产者在连续多个上升沿保持 io_s1Meta_valid=1，逐拍送入 bankOffset/fuOpType/数据可区分的合法事务；S2 生产者在每个事务对应 S2 周期向 io_s2* 送入同拍对齐响应；观察者在每个事务被采样后的第 2 个上升沿（影子 S3 valid=1）采样两个输出。"
    expected: "每个有效事务恰好对应一个 S3 有效输出，顺序与身份无丢失/重复/重排；输出等于该事务独立模型结果；固定 2 拍延迟且无 ready/背压依赖。"
    oracle: "公开输入历史影子流水（valid 两级移位 + 事务元数据/响应快照）与独立合并/移位/扩展模型。"
    completion: "所有已接受有效事务数等于已比较有效输出数，所有影子 S3 valid 事件均已比较且无额外有效输出。"
    status: active
  - id: S-PIPE-BUBBLE
    requirement: LDP-PIPE
    stimulus: "S1 生产者在有效事务之间插入单拍 io_s1Meta_valid=0 与连续多拍空拍，空拍期间可改变或保持 io_s1Meta_bits_*；S2 生产者只为实际进入 S2 的有效事务对齐响应；随后再送合法有效事务。"
    expected: "空拍使 s2Meta 保持旧值且 s2Valid=0，不产生额外有效输出；无效拍 payload 不比较；空拍后的有效事务仍按自身 S1 采样后第 2 拍输出正确结果，不被旧值污染。"
    oracle: "公开 valid 历史影子流水与独立事务模型；空拍不作为有效身份。"
    completion: "核对每个空拍在影子 S3 valid=0 且无输出比较，全部有效事务接受数等于比较数，无空拍副作用。"
    status: active
  - id: S-PIPE-NO-HS
    requirement: LDP-PIPE
    stimulus: "DUT 无 ready/valid 握手与背压端口；上游 LoadUnitS1 的 pipeIn.valid 与 !kill 决定 io_s1Meta_valid，背压与取消由上层承接。"
    expected: "不适用本 DUT 的 ready/valid 背压结果域；不构造不存在的握手端口。"
    oracle: "仅依据公开端口清单与上游责任边界；无独立握手合同。"
    completion: "以 out-of-domain/na 处置，不在本 DUT 验证背压；由上游合同承接。"
    status: out-of-domain
    reason: "DUT 无 ready/valid 握手与背压端口，背压/取消由上游 LoadUnitS1/S0 承接。"
  - id: S-MERGE-PRIO
    requirement: LDP-MERGE
    stimulus: "前态为非 tail、bankOffset=0、已编码 fuOpType=0x06；S1 生产者送有效事务，S2 生产者在对应 S2 拍向 io_s2* 送入字节值可区分的 sq/sbuffer/uncache/MSHR forward、io_s2TLDForwardResp_valid 与 rawData，构造相邻优先级字节重叠：sq 对 nc（isNCReplay=1）、nc 对 sbuffer（isNCReplay=1）、sbuffer 对 mshr、mshr 对 TLD、TLD 对 rawData，并覆盖字节边界 j=0/7/8/15 与全 16 字节重叠；未响应源 mask 置 0。"
    expected: "每个字节 j=[8j+7:8j] 按 sq > nc(isNCReplay 门控) > sbuffer > mshr > tld(整拍 valid) > rawData 选择，forwardData_j 对应字节 j；重叠字节输出高优先级源字节，非重叠字节按下一有效来源；高 64 位扩展为 0。"
    oracle: "独立逐字节六优先级模型，仅用公开 mask/data/valid/rawData 计算 expected，不读 DUT 内部合并信号。"
    completion: "六对相邻优先级重叠、字节边界 j=0/7/8/15 与全 16 字节重叠均有已比较有效拍样本；接受数等于比较数，未响应 mask=0 前提记录在案。"
    status: active
  - id: S-MERGE-NC-MMIO
    requirement: LDP-MERGE
    stimulus: "前态为非 tail、bankOffset=0、fuOpType=0x06；S2 生产者在同一非零 uncacheForward mask 与可区分 uncache 字节值下，成对驱动 (isNCReplay=1,isMMIOReplay=0)、(isNCReplay=0,isMMIOReplay=1)、(isNCReplay=0,isMMIOReplay=0)，其余 forward mask=0、TLD valid=0，并分别给 io_s2UncacheBypassResp_bits_data 与 io_s2DCacheResp_bits_data 不同值。"
    expected: "isNCReplay=1 时 uncacheForward mask 生效且 rawData 选 uncacheBypass；isNCReplay=0 且 isMMIOReplay=1 时 uncache mask 被忽略（落到 sbuffer/mshr/TLD/rawData）但 rawData 仍选 uncacheBypass；二者为 0 时 rawData 选 dcache。"
    oracle: "独立逐字节模型显式把 uncache mask 与 isNCReplay 相与，并独立按 isNCReplay OR isMMIOReplay 选择 rawData。"
    completion: "三组成对控制事务各至少一个有效拍完成逐字节比较，确认 MMIO 不放行 nc mask；接受数等于比较数。"
    status: active
  - id: S-MERGE-RAW-SEL
    requirement: LDP-MERGE
    stimulus: "前态为非 tail、bankOffset=0、fuOpType=0x06；S2 生产者将所有 forward mask 置 0、io_s2TLDForwardResp_valid=0，使 io_s2UncacheBypassResp_bits_data 与 io_s2DCacheResp_bits_data 为不同且逐字节可区分的值；S1 元数据成对遍历 (isNCReplay,isMMIOReplay)=(0,0)、(1,0)、(0,1)、(1,1)。"
    expected: "仅 rawData 被选入 128 位合并结果：isNCReplay=1 或 isMMIOReplay=1 时选 uncacheBypass，否则选 dcache；无 forward 字节残留；字节 j=[8j+7:8j] 与对应 rawData 字节一致。"
    oracle: "独立 rawData 选择函数 (isNCReplay OR isMMIOReplay) ? io_s2UncacheBypassResp_bits_data : io_s2DCacheResp_bits_data，加非 tail bankOffset=0 恒等移位。"
    completion: "四种 replay 组合各至少一个有效拍完成 128 位比较；确认 rawData 选择与字节序；接受数等于比较数。"
    status: active
  - id: S-MERGE-TLD
    requirement: LDP-MERGE
    stimulus: "前态为非 tail、bankOffset=0、fuOpType=0x06；S2 生产者置 io_s2TLDForwardResp_valid=1 并提供与 rawData/其他源不同的 16 字节 TLD 数据，同时用 sq/uncache(isNCReplay=1)/sbuffer/mshr 的部分 mask 覆盖部分字节；另置 io_s2TLDForwardResp_valid=0 但保持 TLD forwardData 非零作为负对照，其余 mask 置 0。"
    expected: "TLD valid=1 时未被更高优先级 mask 覆盖的字节全部取 TLD forwardData 对应字节，整拍生效；更高优先级 mask 字节覆盖 TLD；TLD valid=0 时即使 forwardData 非零也不被选入。"
    oracle: "独立逐字节模型以 io_s2TLDForwardResp_valid 作整拍来源使能，仅在 sq/nc/sbuffer/mshr 未选中的字节取 TLD 字节。"
    completion: "valid=1 整拍与部分覆盖样本、valid=0 负对照样本均完成逐字节比较；接受数等于比较数。"
    status: active
  - id: S-MERGE-NO-RESP
    requirement: LDP-MERGE
    stimulus: "前态为非 tail、bankOffset=0、fuOpType=0x06；S2 生产者按合法无响应约定把所有 sq/sbuffer/uncache/MSHR forward mask 置 0、io_s2TLDForwardResp_valid=0，仅提供非零 rawData（分别选 dcache 与 uncacheBypass），forwardData 字段可保持任意非零残留值。"
    expected: "无 forward 响应时合并结果完全来自选中的 rawData，残留 forwardData 不影响任何字节；与有响应样本形成区分。"
    oracle: "独立模型按 mask=0 与 TLD valid=0 计算 rawData-only 结果；无响应 mask=0 是 producer 合法前提。"
    completion: "至少两种 rawData 选择各一个有效拍完成逐字节比较；确认无响应域行为；接受数等于比较数。"
    status: active
  - id: S-MERGE-VALID-GAP
    requirement: LDP-MERGE
    stimulus: "需要上游合同明确 sq/sbuffer/uncache/MSHR forward 与 rawData 的 ValidIO.valid 未导出时的合法约定：无响应必须 mask=0、rawData 必须在 S2 拍对齐提供、迟到/缺失响应的处置。"
    expected: "待合同确认无响应 mask=0、同拍对齐与缺失/迟到响应是否属于 DUT 输入域；当前仅作为 producer 前提，不归因 DUT 缺陷。"
    oracle: "当前无独立上游合同；仅源码读取证据显示 DUT 只读 mask/data，无独立正确性依据。"
    completion: "取得 LoadUnitS0/S1/S2 合同并确认约定前保持未证明；不得把缺失 valid 端口当作 DUT 已验证。"
    status: deferred
    reason: "forward/rawData valid 未导出，无响应 mask=0 与 S2 同拍对齐前提未由独立合同确认；需上游 producer 合同确认。"
  - id: S-SHIFT-OFFSETS
    requirement: LDP-SHIFT
    stimulus: "前态为非 tail（前一 S2 有效事务 isUnalignHead=0 或为空）、已编码 fuOpType=0x06；S1 生产者遍历 bankOffset=0..15 的合法事务，S2 生产者以 mask=0/TLD valid=0 提供逐字节可区分的 128 位 rawData 作为 s3Data 来源，使高位字节非零。"
    expected: "非 tail 事务 io_s3ShiftData 等于 s3Data 逻辑右移 (8*bankOffset) 位，高位补零；bankOffset=0 为恒等，bankOffset=15 仅保留原最高字节到最低字节；io_s3ShiftAndExtData 低 64 位为原样且高 64 位为 0。"
    oracle: "独立公式 data >> (8*bankOffset) 与独立 64 位原样扩展；expected 仅由输入数据与 bankOffset 计算。"
    completion: "bankOffset=0..15 每个值至少一个有效拍完成 128 位逐位比较，且高位补零边界有样本；接受数等于比较数。"
    status: active
  - id: S-SHIFT-PATTERNS
    requirement: LDP-SHIFT
    stimulus: "前态为非 tail、fuOpType=0x06；S1 生产者在边界 bankOffset=0/1/8/15 下分别驱动交替 0xAA/0x55、最高位为 1 与为 0、每字节唯一值（如 0x00..0x0F 扩展）的 128 位数据，S2 生产者以 rawData 提供该数据并保持无 forward 响应。"
    expected: "各数据模式下 io_s3ShiftData 均等于独立右移公式结果，高位字节补零、低位字节不被符号扩展污染；区分左移、按位/半字节移位与符号位移位错误。"
    oracle: "独立右移公式与多数据模式；不参考 RTL 移位分支表达式。"
    completion: "边界 offset 与每种数据模式均完成逐位比较；接受数等于比较数。"
    status: active
  - id: S-TAIL-PAIR
    requirement: LDP-TAIL
    stimulus: "S1 生产者在相邻两个上升沿连续送入 head（isUnalignHead=1，bankOffset 取候选边界 0/1/8/15 并扫描 1..15）与 tail（isUnalignHead=0，bankOffset 任取合法值），两事务之间无空拍；S2 生产者为每个有效事务对齐提供可区分 rawData 且无 forward 响应；fuOpType=0x06。观察者分别在 head 与 tail 各自第 2 个上升沿影子 S3 valid=1 拍采样两个输出。"
    expected: "head 拍输出独立右移结果；tail 拍 io_s3ShiftData = 前一 head 的 s4ShiftHead OR (tail s3Data << (8*(16-headBankOffset)))，headBankOffset=1..15 各对应一个 one-hot 选择，headBankOffset=0 无 tail 选择位仅输出 s4ShiftHead；tail 分支不使用当前自身 shiftHead；扩展按 tail 合并结果计算且高 64 位为 0。"
    oracle: "独立 head/tail 合并模型仅用公开前一 S2 有效 head 的 isUnalignHead/bankOffset 历史与当前 tail 数据计算，不读取内部 s3IsUnalignTail；配对/范围合法性保持 open。"
    completion: "候选成对序列的 head 与 tail 有效拍均完成 128 位比较，至少覆盖 head offset 0/1/8/15 与 1..15 one-hot 扫描；接受数等于比较数；单独登记合法配对与范围 open，不计为 confirmed PASS。"
    status: active
  - id: S-TAIL-BUBBLE
    requirement: LDP-TAIL
    stimulus: "候选对照：在 isUnalignHead=1 的 head 事务之后插入 S2 空拍（io_s1Meta_valid=0 一拍），或仅送孤立 head 无 tail，或 head 后跟 isUnalignHead=0 的无关事务；随后观察 tail 标志与输出含义。"
    expected: "候选 RTL 因 s2Valid=0 使 isUnalignTail 归零，后续事务不再作为 tail；但孤立 head、head 后空拍与乱序序列的合法性与期望输出需上游合同确认，不能作为正常功能反例。"
    oracle: "当前无独立 unaligned producer 合同；仅候选行为观察。"
    completion: "取得 LoadUnitS0/S1 producer 合同并确认配对/空拍语义前保持未证明；不将非法探针计为 DUT 反例。"
    status: deferred
    reason: "上游 unaligned 注入时序与 head/tail 成对关系未确认；孤立 head 或 head 后空拍的合法性需 LoadUnitS0/S1 合同。"
  - id: S-TAIL-RANGE
    requirement: LDP-TAIL
    stimulus: "需要上游合同确认 head bankOffset 可达范围（含 0、8、15 边界）与 tail 自身元数据要求，再构造合法 head/tail 对。"
    expected: "待确认 Scala 注释 (8,15] 与 RTL 解码 1..15 的差异；headBankOffset=0 无 tail 选择位的结果是否属于合法 ISA 语义未知。"
    oracle: "当前无独立 unaligned 合同；RTL 结构仅支持 characterization。"
    completion: "取得合同并覆盖边界 0/1/8/15 的合法样本前保持未证明。"
    status: deferred
    reason: "head offset 合法范围与 0/8 边界未确认，需上游 LoadUnitS0/S1 合同；不得把 0 或 8 的结果当作已确认 ISA 语义。"
  - id: S-EXT-ZERO
    requirement: LDP-EXT
    stimulus: "前态为非 tail、bankOffset=0；S1 生产者遍历零扩展编码类：8 位类 0x10/0x50，16 位类 0x12/0x52/0x72，32 位类 0x14/0x54/0x74；每个编码配低 64 位符号位为 0 与为 1 的两种数据，S2 生产者以 rawData 提供该数据且无 forward 响应。"
    expected: "io_s3ShiftAndExtData 高 64 位恒 0；低 64 位分别把 s3ShiftData[7:0] 零扩展至 64 位、[15:0] 零扩展至 64 位、[31:0] 零扩展至 64 位；符号位为 1 时仍高位补 0，与符号扩展区分。"
    oracle: "独立扩展参考函数按编码集合计算零扩展低 64 位并强制高 64 位为 0；编码表 inferred。"
    completion: "8/16/32 位零扩展每类至少一个编码及正负数据样本完成 128 位逐位比较，高 64 位为 0 已核对；接受数等于比较数。"
    status: active
  - id: S-EXT-SIGN
    requirement: LDP-EXT
    stimulus: "前态为非 tail、bankOffset=0；S1 生产者遍历符号扩展编码类：8 位类 0x00/0x40，16 位类 0x02(fpWen=0)/0x42，32 位类 0x04(fpWen=0)/0x44；每个编码配符号位为 0 与为 1 的两种数据，S2 生产者以 rawData 提供数据。"
    expected: "io_s3ShiftAndExtData 高 64 位恒 0；低 64 位分别对 s3ShiftData[7:0]、[15:0]、[31:0] 做符号扩展至 64 位；符号位为 1 时高位全 1，为 0 时高位全 0。"
    oracle: "独立符号扩展参考函数按编码集合计算低 64 位并强制高 64 位为 0。"
    completion: "8/16/32 位符号扩展每类至少一个编码及正负符号样本完成 128 位逐位比较；接受数等于比较数。"
    status: active
  - id: S-EXT-PASS64
    requirement: LDP-EXT
    stimulus: "前态为非 tail、bankOffset=0；S1 生产者遍历 64 位原样编码类 0x06 与 0x46，配高位字节非零的 128 位数据；S2 生产者以 rawData 提供数据且无 forward 响应。"
    expected: "io_s3ShiftAndExtData[63:0] 等于 s3ShiftData[63:0]（不截断、不扩展），[127:64] 恒 0；io_s3ShiftData 仍为合并移位结果。"
    oracle: "独立原样 64 位扩展函数与独立移位模型。"
    completion: "0x06 与 0x46 各至少一个有效拍完成 128 位比较；接受数等于比较数。"
    status: active
  - id: S-EXT-NANBOX
    requirement: LDP-EXT
    stimulus: "前态为非 tail、bankOffset=0；S1 生产者遍历 0x02 且 fpWen=1（16 位 NaN box）与 0x04 且 fpWen=1（32 位 NaN box），数据配低 16/32 位符号位为 0 与为 1 的两种模式；S2 生产者以 rawData 提供该数据且无 forward 响应。"
    expected: "io_s3ShiftAndExtData[127:64] 恒 0；0x02+fpWen=1 时低 64 位为 {48'hFFFF_FFFF_FFFF, s3ShiftData[15:0]}（高 48 位全 1）；0x04+fpWen=1 时低 64 位为 {32'hFFFF_FFFF, s3ShiftData[31:0]}（高 32 位全 1）。"
    oracle: "独立 NaN box 参考函数按编码与 fpWen 计算填充常量，不读取内部 one-hot 寄存器。"
    completion: "16 位与 32 位 NaN box 各至少正负数据样本完成 128 位逐位比较，确认高 64 位为 0；接受数等于比较数。"
    status: active
  - id: S-EXT-FPWEN-PAIR
    requirement: LDP-EXT
    stimulus: "前态为非 tail、bankOffset=0；同一 128 位数据下，S1 生产者成对驱动 (fuOpType=0x02,fpWen=0)、(0x02,1)、(0x04,0)、(0x04,1)、(0x42,0)、(0x42,1)、(0x44,0)、(0x44,1)；S2 生产者以 rawData 提供相同数据。"
    expected: "0x02/0x04 在 fpWen=0 时走 16/32 位整数符号扩展、在 fpWen=1 时走 16/32 位 NaN box；0x42/0x44 无论 fpWen 为 0 或 1 均走 16/32 位整数符号扩展；高 64 位恒 0。"
    oracle: "独立扩展参考函数显式区分 0x02/0x04 与 0x42/0x44 的 fpWen 规则；成对样本要求错误算法输出不同。"
    completion: "四组编码 × fpWen=0/1 成对样本均完成 128 位比较，确认 0x42/0x44 不受 fpWen 影响；接受数等于比较数。"
    status: active
  - id: S-EXT-ENCODING-GAP
    requirement: LDP-EXT
    stimulus: "需要独立译码/ISA 合同确认 fuOpType 9 类编码全集、高位别名 0x40/0x50/0x52/0x54/0x72/0x74 的合法性与 fpWen 交互。"
    expected: "待合同确认各别名是否合法及是否与对应基础编码等价；确认前不得用猜测编码构造期望或声称未编码值合法。"
    oracle: "当前无独立 ISA/译码合同；仅候选 RTL 编码表。"
    completion: "取得编码表并复核后补齐别名/交叉场景；当前保持 inferred/open。"
    status: deferred
    reason: "编码全集与高位别名合法性未由独立译码/ISA 合同确认；需设计负责人提供编码表。"
  - id: S-UNKNOWN-OBS
    requirement: LDP-UNKNOWN
    stimulus: "前态为非 tail、bankOffset=0；S1 生产者驱动不属于 9 类编码集合的 fuOpType（如 0x0A、0xFF、0x7FF），配可区分 rawData 数据；S2 生产者无 forward 响应。观察者按影子 S3 valid 拍采样两个输出。"
    expected: "按候选行为 9 路 one-hot 全 0，io_s3ShiftAndExtData 高 64 位与低 64 位均为 0；io_s3ShiftData 仍等于独立右移结果；仅作为域外观察，不计入 confirmed ISA 要求。"
    oracle: "独立移位模型 + 候选“未编码扩展为 0”观察判据；合法性 open。"
    completion: "至少记录一个未编码值的高低 64 位观察并独立比较移位结果，保留 open 状态，不将域外观察计入 confirmed PASS。"
    status: active
  - id: S-UNKNOWN-LEGAL
    requirement: LDP-UNKNOWN
    stimulus: "需要设计/上游合同确认未编码 fuOpType 是否为合法输入、是否要求输出 0，以及非法编码的处置责任。"
    expected: "待合同确认；当前不得作为已确认 ISA 要求或对冲已编码行为。"
    oracle: "当前无独立依据。"
    completion: "取得合同确认前保持 open；确认后决定是否转为正式场景或出域。"
    status: deferred
    reason: "未编码 fuOpType 合法性属设计/译码合同 open；需 owner 确认是否合法及要求输出 0。"
  - id: S-DOMAIN-LEGAL
    requirement: LDP-DOMAIN
    stimulus: "S1 生产者与 S2 生产者仅通过公开端口构造合法前态：io_s1Meta_* 字段齐全稳定，S2 周期对齐提供响应；sq/sbuffer/uncache/MSHR 无响应时 mask 置 0，TLD 用 io_s2TLDForwardResp_valid，rawData 按 replay 选择；观察者只读 io_s3ShiftData 与 io_s3ShiftAndExtData，不读取内部寄存器；覆盖一次混合响应事务与一次 rawData-only 事务。"
    expected: "DUT 输出与独立公开输入模型一致；合法输入域前提（mask=0、同拍对齐）由 producer 侧满足；不把缺失 forward/rawData valid 端口当作 DUT 已验证；上游未提供响应不归因为 DUT 可观察错误。"
    oracle: "仅基于公开输入历史的独立模型；上游前提作为 producer 合同条件而非 DUT 义务。"
    completion: "两个代表性合法事务完成公开输出比较；记录公开观察边界与上游前提；接受数等于比较数。"
    status: active
  - id: S-DOMAIN-UPSTREAM
    requirement: LDP-DOMAIN
    stimulus: "上游响应产生（LSQ/Sbuffer/DCache/Uncache/MSHR/TLD）、unaligned tail 注入与地址重算、kill/redirect 取消、TLB/PMP/异常/权限检查、写回寄存器选择及 NewLoadUnit 整核集成。"
    expected: "不适用本 DUT 独立 UT 的观察范围；由上游 LoadUnitS0/S1/S2 producer 合同与整核集成承接。"
    oracle: "无本 DUT 独立依据；属于出域责任。"
    completion: "以 out-of-domain 处置并在残余记录承接方；不能由本 DUT PASS 替代。"
    status: out-of-domain
    reason: "上述行为不出现在 DUT 端口或责任内，由 NewLoadUnit 其余流水、上游 producer 与整核集成承接。"
  - id: S-DOMAIN-NO-FAULT
    requirement: LDP-DOMAIN
    stimulus: "总线 fault、异常、权限失败或 kill/flush 取消等错误结果域；DUT 无对应错误输出端口与 kill 输入。"
    expected: "不适用；错误/异常结果域由上游或外部代理承接，DUT 无端口可观察。"
    oracle: "无本 DUT 依据；不构造不存在的错误端口。"
    completion: "以 na/out-of-domain 处置；不将错误域缺失算作通过或缺口。"
    status: out-of-domain
    reason: "DUT 无错误/异常输出端口与 kill 输入；异常/权限与取消由上游或外部代理承接。"
  - id: S-DOMAIN-CONTRACT-GAP
    requirement: LDP-DOMAIN
    stimulus: "需要上游 LoadUnitS0/S1/S2 合同与独立接口文档确认响应同拍对齐、无响应 mask 置零、kill/redirect 语义、tail 注入与合法输入域。"
    expected: "待独立合同确认；当前仅把端口可达性当作 producer 前提而非 DUT 义务。"
    oracle: "当前无独立接口文档；启动时 document_mode=derive、documents={}，仅有 RTL/同源 Scala 与验证侧整理说明。"
    completion: "取得独立资料并重启确认前保持 open/gap；不伪造 confirmed 来源。"
    status: deferred
    reason: "启动时无独立接口/微架构文档，上游同拍对齐、mask 置零与 kill 语义仅 inferred；需用户提供独立资料后重启确认。"
```

## 实现与检查映射（后续阶段）

本阶段只固定场景、独立判据与完成义务，不实现或运行测试。后续阶段将按下列职责接入：

- `env/`：公开端口事务驱动与唯一驱动权，按 `io_s1Meta_*` 与 `io_s2*` 构造合法前态；按公开 valid/reset 历史维护影子 S2/S3 valid，只在影子 S3 valid=1 拍采样两个输出。
- `transactions/`：定义 S1 元数据、S2 响应与 S3 输出事务身份，字段与位宽对应本规格字节 j=[8j+7:8j] 映射。
- `model/`：实现独立影子流水、逐字节六优先级合并、逻辑右移、head/tail 合并、9 类扩展/NaN box 与未编码观察函数；不读取 DUT 内部信号。
- `checker/`：在有效拍比较两个 128 位输出，检查高 64 位恒 0、正负符号边界、优先级重叠、NC/MMIO 成对控制与接受数等于比较数。
- `coverage/`：按行为族 × 结果域建立有语义 bin；覆盖命中只表示采样，不能替代实际比较；场景标签 `@pytest.mark.scenario(...)` 只声明关联。
- `tests/`：每个 active 场景有测试入口；deferred/out-of-domain 场景不伪装为 PASS；一致性自检核对行为族、结果域、场景 ID、requirement 引用与矩阵无漏行。

## 退出与残余

- 所有 active 场景当前为 `planned`，尚未执行；本阶段不声明任何 pass/fail 或硬件通过。
- 全部行为要求继承设计规格的 `inferred`/`open`；缺少启动时独立输入文档（`document_mode=derive`、`documents={}`），独立正确性证明需用户/负责人提供 owner 批准的接口/微架构/ISA 合同后重启确认。
- 保持 `gap` 的残余：复位释放沿与在途取消（S-RST-BOUNDARY）、forward/rawData valid 与无响应 mask=0 前提（S-MERGE-VALID-GAP）、tail 配对/空拍与 head offset 合法范围（S-TAIL-BUBBLE/S-TAIL-RANGE）、编码全集与高位别名（S-EXT-ENCODING-GAP）、未编码 fuOpType 合法性（S-UNKNOWN-LEGAL）、上游接口合同缺失（S-DOMAIN-CONTRACT-GAP）。
- 保持 `out-of-domain`/`na` 的范围：ready/valid 背压（S-PIPE-NO-HS）、上游响应产生/tail 注入/kill/地址异常权限/写回选择/整核集成（S-DOMAIN-UPSTREAM）、fault/异常结果域（S-DOMAIN-NO-FAULT）；排除不等于通过。
- 后续真实运行结果由同轮原生回执更新矩阵 `planned` 为 pass/fail（附 run/nodeid）或保留 gap；未执行项保持未证明。
