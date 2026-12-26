
# LoadUnitS4 验证规格

## 行为划分

本 DUT 为无时钟、无复位、无状态的组合直通级。单元测试代驱上游 S3 接口角色，在 DUT 的 `io_pipeIn_*` 端口施加 `io_pipeIn_valid` 与 43 个载荷字段（301 bit）；DUT 在 `io_unalignConcat_*` 端口以同拍组合传播方式输出 `io_unalignConcat_valid` 与同名 43 个字段。不存在时钟边沿、握手完成沿、单周期保持或背压事件；所有检查定义为组合输入稳定后对输出端口的同拍采样。接收端是测试平台的 consumer 观察者，按设计规格 §2.2 的 43 对字段映射逐字段比较输出与同拍输入快照。上述为规划的端口事务，不是已执行结果。

行为族按设计规格 G-VALID、G-PAYLOAD、G-LEGAL、G-HANDSHAKE、G-OBS-BOUNDARY 展开，每条要求至少有一个场景或显式范围处置。`planned` 表示计划而非 PASS；`gap` 表示依据或观察不足；`out-of-domain` 表示由上层承接。

### 类别 × 结果域矩阵

| 类别 | 结果域 | 场景 | 矩阵状态 | 说明/承接 |
|---|---|---|---|---|
| G-VALID | valid 0→1 / 1→0 组合边界 | S-VALID-TOGGLE | planned | 同拍组合比较 io_unalignConcat_valid 与 io_pipeIn_valid |
| G-VALID | valid 与载荷独立对照 | S-VALID-INDEP | planned | valid=0 全 1 载荷 / valid=1 全 0 载荷 |
| G-PAYLOAD | 43 字段定向边界 | S-PAYLOAD-DIRECTED | planned | 全 0/全 1/walking，逐字段 301 bit 比较 |
| G-PAYLOAD | 字段身份防交换 | S-PAYLOAD-SWAP | planned | 字段可区分载荷，按 §2.2 名称映射比较 |
| G-PAYLOAD | 输入变化同拍跟随 | S-PAYLOAD-SAMECYCLE | planned | A→B→A 组合变化，无延迟/保持 |
| G-PAYLOAD | valid=0 载荷比较口径 | S-PAYLOAD-VALID0 | gap | 文档冲突 R2 未确认；设计负责人确认后补定向比较 |
| G-LEGAL | 端口压力域直通 | S-LEGAL-PORT-PRESSURE | planned | 仅身份比较，不声明 producer 可达 |
| G-LEGAL | producer 可达合法域 | S-LEGAL-PRODUCER-CANDIDATE | gap | 缺独立 producer 合同；设计/上游负责人确认 |
| G-HANDSHAKE | ready/背压握手 | S-HANDSHAKE-NO-READY | out-of-domain | 生成端口无 ready，NewLoadUnit 父块集成承接（OBS-20） |
| G-OBS-BOUNDARY | 导出字段完整映射与观察 | S-OBS-EXPORT-MAP | planned | 44 端口对账与逐字段比较 |
| G-OBS-BOUNDARY | 未导出 LoadStageIO 字段 | S-OBS-UNEXPORTED | gap | OBS-19/OBS-21 无本层观察路径，父块/设计 owner 承接 |

未分类项：无额外未分类输入、字段或历史；已知输入字段组均归入设计规格 §2.2 的 43 个导出字段，未导出字段、valid=0 payload 口径与 producer 可达域分别由 S-OBS-UNEXPORTED、S-PAYLOAD-VALID0、S-LEGAL-PRODUCER-CANDIDATE 显式承接。

## 独立 oracle 与区分性对照

- oracle 来源：`LoadUnitS4/design__load-s4.md#2-语义` 的无状态直通与 valid/字段恒等描述，以及输入字段快照历史；`design__README.md:3,64-69` 明确未签核，`document_mode=derive` 且 `documents={}`，因此全部 expected 标为 inferred/open，不构成独立正确性证明。`LoadUnitS4/verification__README.md:80` 的 valid=0 不比较口径与 design 文档冲突，保留为 R2。
- 身份与粒度：输入/输出按设计规格 §2.2 的 43 对字段名称一一绑定（每字段位宽 1..64 bit，合计 301 bit），以原始端口位为单位逐位比较；不以字段宽度或端口顺序代替字段身份。`specialModeReplay` 是 DUT 端口名，`specialModeRequest` 是消费者别名（NewLoadUnit.scala:1621），不按别名改名比较。
- 代表性错误算法与正负对照：正确算法为组合恒等；错误算法包括（1）寄存一拍或保持旧值，（2）valid 被载荷位门控或派生，（3）相邻字段交换、改名或 lane 移位，（4）某字段恒 0 或截断高位。S-VALID-INDEP、S-PAYLOAD-SWAP、S-PAYLOAD-SAMECYCLE 与 S-PAYLOAD-DIRECTED 的可区分向量应使正确与错误算法产生不同观察；后续实现时用 expected 变体（错误模型）作负对照，要求独立比较拒绝，不能通过读取 DUT 内部或照抄 RTL assign 消除差异。
- 观察范围：本层只观察生成 DUT 导出的 44 个输出端口；源码 S3 读取但未导出的字段不在本层观察范围，也不由导出字段 PASS 推出其恒等。

## 未分类项与残余

- (a) 权威字段清单冲突：design 文档 41 字段/6 异常位/`specialModeRequest` 对 RTL 43 字段/10 异常位/`specialModeReplay`，影响 REQ-PAYLOAD 字段全集；需设计负责人确认。
- (b) valid=0 载荷是否按恒等比较（R2）；确认前 S-PAYLOAD-VALID0 保持 gap，不计入完成义务或 PASS。
- (c) producer 合法域（异常位稀疏编码、cause 位组合、trigger 槽位、specialModeReplay 及地址/身份字段范围）；确认前 S-LEGAL-PRODUCER-CANDIDATE 保持 gap，端口压力结果不能冒充合法功能 PASS。
- (d) 设计 owner 签核；全部要求保持 inferred/open。
- (e) `LoadStageIO` 定义、soc-split 裁剪依据与 OBS-19/OBS-20/OBS-21 父块承接；S-HANDSHAKE-NO-READY 出域，S-OBS-UNEXPORTED 保持 gap。
- (f) `verification__README.md:84-88` 历史三项 FAIL 的独立根因归因；不作为本 DUT 的 PASS/FAIL 依据。

## 实现与检查（后续阶段承接）

本阶段只定义场景、独立预期与完成义务，未执行任何用例，不填写 pass/fail。后续实现按场景 ID 与 `@pytest.mark.scenario(...)` 关联；checker 在组合输出稳定后同拍采样 44 个输出端口，按设计规格 §2.2 逐字段比较；功能覆盖与实际比较事件绑定，声明式 bin 命中不替代正确性证据。大空间处理：43 字段共 301 bit 的完整空间不穷举，按全 0、全 1、walking-1/walking-0、字段可区分定向向量覆盖边界与字段身份交叉，端口压力随机仅作补充并带分类标签，不替代 producer 合法域证明。

## 基础事务 API 合同（阶段 9 承接）

本节定义后续基础 API 测试（@pytest.mark.api）使用的最小合法事务与独立判据；本阶段只实现接口，不执行尚未实现的功能场景模板。

- 合法域准入：env 事务构造器只接受 port-pressure 域向量：valid 属于 {0, 1}、43 个导出载荷字段齐全且为整数、各字段值在声明位宽内；未知字段、缺失字段、越界值、非法 valid 或未知分类在写任何引脚前抛出 CheckerInputError。producer 可达合法域（异常位稀疏编码、cause/trigger/specialMode 组合、地址/身份范围）仍为 REQ-LEGAL open，不由 port-pressure 准入声称已证明。
- 生命周期语义（与生成端口无 ready 一致）：offered = 已校验事务并尝试发射；accepted = 单驱动写完整输入向量并请求 CombStable 组合求值事件（不是 ready/valid 握手）；responded/observed = 消费同一 CombStable 事件的首个输出快照；completed = 独立 checker 比较完成。finish() 仅审计 offered/accepted/observed/completed/monitor_captures 与事务记录守恒，不复位、不额外推进、不补响应。
- 最小合法事务（基础 API 测试）：(1) T-MIN-V1：valid=1 且 43 个载荷字段全 0；独立 expected 为输入快照与恒等合同（inferred）——输出 valid=1 且全部 43 字段为 0，完成义务为同事件逐名比较 valid+43 字段（301 bit）且无未结清事务；(2) T-MIN-V0：valid=0 且 43 个载荷字段全 0；独立 expected 仅比较输出 valid=0（REQ-VALID），payload 观察但不计入比较/PASS（R2 open）。
- 独立判据：expected 只来自已校验输入快照与恒等/valid 合同，不读取 DUT 输出；即使参考模型阶段未启用（ut_reference_model=false）或关闭可选模型，基础 API 测试仍须保留该独立 expected，可用固定答案（全 0 恒等）与区分性性质承担；错误算法（寄存一拍、valid 门控、字段交换/截断）须被比较拒绝。
- 未知/缺失字段与分类负例：缺失字段、额外字段、越界值、非法 valid、未知 classification 必须在准入边界报错且不增加 offered/accepted/observed/completed；分类标签当前仅允许 port-pressure，producer-reachable 等未确认分类不得伪装成合法域。

## 退出与残余

全部 active 场景应在后续阶段真实执行并逐字段比较；gap 项（S-PAYLOAD-VALID0、S-LEGAL-PRODUCER-CANDIDATE、S-OBS-UNEXPORTED）在取得独立合同或父块承接前保持未证明；S-HANDSHAKE-NO-READY 出域由 NewLoadUnit 承接。结果不能写为整个 LoadUnitS4 已通过，硬件验收条件见设计规格 §7。

```yaml
kind: verification
dut: LoadUnitS4
behavior_matrix:
- scenario: S-VALID-TOGGLE
  outcome: valid 0→1 与 1→0 组合边界同拍直通
  status: planned
- scenario: S-VALID-INDEP
  outcome: valid 与载荷位独立对照
  status: planned
- scenario: S-PAYLOAD-DIRECTED
  outcome: 43 字段全 0/全 1/walking 定向边界
  status: planned
- scenario: S-PAYLOAD-SWAP
  outcome: 字段可区分载荷防交换/改名/移位
  status: planned
- scenario: S-PAYLOAD-SAMECYCLE
  outcome: 组合输入变化同拍跟随、无延迟或保持
  status: planned
- scenario: S-PAYLOAD-VALID0
  outcome: valid=0 载荷比较口径未决
  status: gap
  reason: valid=0 是否比较 payload 的文档冲突未获设计负责人确认；取得决定后补定向比较
- scenario: S-LEGAL-PORT-PRESSURE
  outcome: 端口压力域恒等（非 producer 可达证明）
  status: planned
- scenario: S-LEGAL-PRODUCER-CANDIDATE
  outcome: producer 可达组合与合法域边界
  status: gap
  reason: 缺独立 producer 合法域合同；候选关系仅源码静态读取，需设计或上游确认后补测
- scenario: S-HANDSHAKE-NO-READY
  outcome: ready 与背压握手
  status: out-of-domain
  reason: 生成 DUT 无 ready 端口与握手沿，由 NewLoadUnit 父块集成层承接（OBS-20）
- scenario: S-OBS-EXPORT-MAP
  outcome: 43 导出字段完整映射与逐字段观察
  status: planned
- scenario: S-OBS-UNEXPORTED
  outcome: 未导出 LoadStageIO 字段恒等性
  status: gap
  reason: OBS-19/OBS-21 字段无本层观察路径，缺 LoadStageIO 定义或 soc-split 裁剪依据或父块承接合同
scenarios:
- id: S-VALID-TOGGLE
  requirement: REQ-VALID
  stimulus: 单元测试代驱上游 S3 接口角色，在 DUT 的 io_pipeIn 端口施加输入：在同一组可区分的 43 字段载荷下，按无时钟组合方式依次施加 io_pipeIn_valid=0→1→0，每次施加后保持输入稳定至组合输出稳定；无复位、无时钟边沿、无前态要求。
  expected: 接收端测试平台在 io_unalignConcat_valid 上同拍读到的值逐向量等于 io_pipeIn_valid 的当前值（0/1/0），不等待时钟沿、不跨拍保持。
  oracle: 输入历史中的 io_pipeIn_valid 取值与 LoadUnitS4/design__load-s4.md#2-语义 的 valid 恒等合同（basis=inferred，未经设计 owner 签核）；不读取 DUT
    内部。
  completion: 每个驱动的 valid 边界向量均完成一次组合输出稳定后的同拍采样与比较，并保存输入快照；无待结清的额外响应（模块无状态）。
  status: active
- id: S-VALID-INDEP
  requirement: REQ-VALID
  stimulus: 单元测试代驱上游 S3 接口角色，在 DUT 的 io_pipeIn 端口组合施加两组对照向量：(a) io_pipeIn_valid=0 且 43 个载荷字段全为 1；(b) io_pipeIn_valid=1 且 43
    个载荷字段全为 0；不涉及时钟、复位或前态。
  expected: 接收端在 io_unalignConcat_valid 上分别同拍观察到 0 与 1，与 io_pipeIn_valid 恒等；valid 不被载荷位的与/或/门控派生改变。
  oracle: 输入 valid 历史与 valid 恒等合同（LoadUnitS4/design__load-s4.md#2-语义，inferred）；该对照用于区分 valid 被载荷门控的错误算法。
  completion: 两组对照向量的组合输出均完成同拍采样与比较；无未观察的 valid 派生分支。
  status: active
- id: S-PAYLOAD-DIRECTED
  requirement: REQ-PAYLOAD
  stimulus: 单元测试代驱上游 S3 接口角色，在 DUT 的 io_pipeIn 端口且 io_pipeIn_valid=1 下，依次施加 43 个导出字段（301 bit）的全 0、全 1、逐位 walking-1 与 walking-0
    向量；无时钟、复位或前态要求。
  expected: 对每个向量，接收端在组合输出稳定后逐字段逐位比较 io_unalignConcat_bits_* 与同拍 io_pipeIn_bits_* 的设计规格 §2.2 43 对映射，全部 301 bit 相等，无延迟拍、无门控、无改名。
  oracle: 输入字段快照与 43 字段恒等合同（LoadUnitS4/design__load-s4.md#2-语义，basis=inferred）；expected 由输入历史生成，不读取 DUT 内部或照抄 RTL 赋值。
  completion: 每个定向向量的全部 43 字段（301 bit）比较完成并保存输入/输出快照；无未观察的导出字段、无待结清响应。
  status: active
- id: S-PAYLOAD-SWAP
  requirement: REQ-PAYLOAD
  stimulus: 单元测试代驱上游 S3 接口角色，在 DUT 的 io_pipeIn 端口且 io_pipeIn_valid=1 下送入字段间值互不相同的可区分载荷（各字段独立非对称位模式并含单比特差异），使交换任意两字段或整体 lane
    移位都会改变输出。
  expected: 接收端按设计规格 §2.2 的名称映射逐字段比较，每个 io_unalignConcat_bits_* 输出字段等于同名 io_pipeIn_bits_* 输入字段；字段交换、别名或 lane 移位均被检出。
  oracle: 输入字段快照与 §2.2 端口映射表（LoadUnitS4/LoadUnitS4.sv:2-91 端口名及 LoadUnitS4/design__load-s4.md#2-语义，inferred）；错误算法对照为相邻字段交换或改名模型。
  completion: 可区分载荷下 43 对字段全部比较完毕且逐字段比较事件有记录；任何字段未映射即判 gap，不得通过。
  status: active
- id: S-PAYLOAD-SAMECYCLE
  requirement: REQ-PAYLOAD
  stimulus: 单元测试代驱上游 S3 接口角色，在 DUT 的 io_pipeIn 端口且 io_pipeIn_valid=1 保持期间，于同一组合窗口内把 43 字段载荷从向量 A 改为可区分的向量 B，再改回 A；不推进时钟、不施加复位。
  expected: 接收端在每次输入稳定后同拍读取 io_unalignConcat_bits_*，输出跟随当前输入（A→B→A），不出现延迟一拍、寄存保持或旧值残留；每次变化后的组合输出等于当前输入字段。
  oracle: 输入历史序列（A,B,A）与组合直通合同（LoadUnitS4/design__load-s4.md#2-语义，inferred）；错误算法对照为寄存一拍或保持旧值模型。
  completion: 每个输入变化点后的组合输出均完成同拍比较；无时钟边沿被当作比较沿、无待结清响应。
  status: active
- id: S-PAYLOAD-VALID0
  requirement: REQ-PAYLOAD-VALID0
  stimulus: 单元测试代驱上游 S3 接口角色，在 DUT 的 io_pipeIn 端口且 io_pipeIn_valid=0 下送入覆盖 43 字段的可区分载荷，并同拍采样 43 个输出字段。
  expected: 未确定：design__load-s4.md 要求恒等，verification__README.md:80 要求 valid=0 不比较 payload；待设计负责人确认。
  oracle: 无独立确认依据；两侧文档冲突保留（R2）。
  completion: 取得设计负责人对 valid=0 比较口径的确认后定义 expected 并补充比较；当前不得计入完成义务或 PASS。
  status: deferred
  reason: valid=0 payload 比较口径在 LoadUnitS4/design__load-s4.md#2-语义 与 LoadUnitS4/verification__README.md#22 间冲突，缺设计负责人决定；承接方为设计负责人。
- id: S-LEGAL-PORT-PRESSURE
  requirement: REQ-LEGAL
  stimulus: 单元测试代驱上游 S3 接口角色，在 DUT 的 io_pipeIn 端口且 io_pipeIn_valid 取 0/1 下施加端口压力向量（全 0、全 1、walking 及固定种子随机 43 字段位模式），每个向量记录分类标签为
    port-pressure；不声称 producer 可达。
  expected: 仅按端口边界恒等合同比较 io_unalignConcat_valid 与 43 字段；结果限定为端口压力域直通，不作为生产可达合法功能 PASS。
  oracle: 输入向量历史与恒等合同（LoadUnitS4/design__load-s4.md#2-语义，inferred）；合法域本身无独立合同（REQ-LEGAL open），故 expected 不包含合法性判定。
  completion: 每个向量均带 port-pressure 分类标签与同拍比较记录；未将端口压力命中写成 producer 合法域证明。
  status: active
- id: S-LEGAL-PRODUCER-CANDIDATE
  requirement: REQ-LEGAL
  stimulus: 待独立 producer 合同确认后，由上游 S3 接口角色按候选关系构造生产可达输入：exceptionVec 合法稀疏组合、cause 位组合、trigger 槽位、specialModeReplay、headAlwaysWriteback
    与 writebackDependOnTail 互斥候选及地址/身份字段范围。
  expected: 待确认：哪些组合为生产可达及对应合法域边界；当前仅记录源码静态候选（NewLoadUnit.scala:1741-1752 等），不能作为已验证断言。
  oracle: 当前无独立 producer 合同；候选关系来自源码静态读取（inferred/open）。
  completion: 取得设计或上游对异常位稀疏编码、cause、trigger、specialMode 与地址/身份字段合法域的独立合同后，按合同构造激励并比较；当前保持 gap。
  status: deferred
  reason: REQ-LEGAL 为 open，缺独立 producer 合法域合同；候选仅源码静态读取，不能作为合法激励 oracle；承接方为设计或上游负责人。
- id: S-HANDSHAKE-NO-READY
  requirement: REQ-HANDSHAKE
  stimulus: 本 DUT 顶层无 io_pipeIn_ready 或其他 ready 端口，单元测试不施加也不观察 ready/背压握手；仅对照源码 always-ready（NewLoadUnit.scala:1916）与生成端口清单（LoadUnitS4/LoadUnitS4.sv:2-91）。
  expected: 本层不存在可观察的 ready 或握手完成沿，不建立 valid/ready 握手或背压保持义务；always-ready 行为由 NewLoadUnit 父块集成层承接。
  oracle: 源码 always-ready 与生成 RTL 端口清单的静态对照（NewLoadUnit.scala:1912-1918 对 LoadUnitS4/LoadUnitS4.sv:2-91）；无本层独立动态判据。
  completion: 由 NewLoadUnit 父块集成或设计 owner 确认生成边界裁剪意图；本 DUT 不验证也不否定该行为，当前不计入 PASS。
  status: out-of-domain
  reason: 生成 DUT 无 ready 端口与握手沿，握手/背压行为出域并由 NewLoadUnit 父块集成层承接（OBS-20）；不得虚构握手义务。
- id: S-OBS-EXPORT-MAP
  requirement: REQ-OBS-BOUNDARY
  stimulus: 单元测试代驱上游 S3 接口角色，在 DUT 的 io_pipeIn 端口且 io_pipeIn_valid=1 下送入可区分 43 字段载荷，接收端同拍采集全部 44 个输出端口；同时静态比对生成端口清单与设计规格 §2.2
    映射表。
  expected: 输入 44 端口与输出 44 端口一一对应，43 个导出载荷字段均有映射且被实际比较，无额外或未映射的导出端口；结论仅覆盖生成边界导出字段。
  oracle: 生成 RTL 端口清单（LoadUnitS4/LoadUnitS4.sv:2-91）与设计规格 §2.2 映射表（inferred）；不把导出字段恒等扩展为 source-level LoadStageIO 全量恒等。
  completion: 静态端口差集为空且每个导出输出字段都有同拍比较记录；未导出字段仍由 S-OBS-UNEXPORTED 保持 gap。
  status: active
- id: S-OBS-UNEXPORTED
  requirement: REQ-OBS-BOUNDARY
  stimulus: 不做动态激励；静态列出 S3 消费者读取但生成 DUT 未导出的字段（uop.robIdx、uop.lqIdx、hasROBEntry、perfMdpAddrValid/Strict/Hit、perfWaitStoreRetired、perfIsCmaReplay、addrInvalidSqIdx、lrqAmbReplay、sqSbufferForwarded
    及 uop 其他字段），对照生成端口清单。
  expected: 未导出字段在本 DUT 边界无观察路径，其恒等性未建立；不得写成不适用，也不得由 43 字段直通 PASS 推出 LoadStageIO 全量恒等。
  oracle: 源码读取点（NewLoadUnit.scala:1430-1436,1654-1658,1690,1822-1825）与生成端口清单的静态差集；缺 LoadStageIO 定义与 soc-split 裁剪依据。
  completion: 取得 LoadStageIO 定义、soc-split 裁剪依据或父块集成对未导出字段的承接合同后关闭；当前保持 gap 并计入残余。
  status: deferred
  reason: OBS-19/OBS-21 未导出字段无本层观察路径且缺 LoadStageIO 定义或父块承接合同；承接方为 NewLoadUnit 父块集成或设计 owner。
```
