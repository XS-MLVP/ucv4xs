

# DCacheEccDetect 验证规格

## 来源、依据等级与范围

本验证规格与 `ut_project/docs/spec/design/DCacheEccDetect.md` 保持一致，覆盖其全部 5 个
`behavior_groups` 与 8 条 `requirements`（R-VALID-GATE、R-NO-ERROR、
R-SEC-DATA-MASK、R-SEC-PARITY-MASK、R-DED、R-CLASS-MUTEX、R-COMB-NOCLK、
R-MULTI-OPEN）。本次输入盘点 `documents: {}`，没有可引用的独立权威需求文件；
`utility.Code` 与 `dcacheParameters.dataCode` 定义未随工作区提供，两份源码目录草稿仍为
TODO。因此本规格全部 expected 与 oracle 保持 `inferred`/`open`，不构成独立正确性
证明；需要设计负责人补充带版本的权威规格后才能转为 `confirmed`。

DUT 为生成顶层 `DCacheEccDetect`，纯组合逻辑，无时钟、复位、握手/背压、取消、事务
身份或内部状态。输入端口为 `io_encoded[21:0]` 与 `io_valid`（电平使能，非握手），
输出端口为 `io_errorMask[15:0]`、`io_correctable` 与 `io_uncorrectable`。
真实上游生产者为 `BankedDataArray` 的数据读返回路径：它在读侧以
`Cat(ecc[5:0], raw_data[15:0])` 组装 22 位编码字并驱动 `io_encoded`，同时由上层
读使能/流水寄存器给出 `io_valid`；真实下游消费者读取三个输出并在后续阶段执行纠正
（`DCacheEccCorrect` 执行 `data ^ errorMask`）或错误上报。本层验证只观察该 DUT 的
导出端口：单元测试中的上游由“接口角色”代驱，仅表示向 `io_encoded`/`io_valid` 送
事务，不代表、也不证明 `BankedDataArray` 整机行为；下游同样以接口角色在组合输出
稳定窗口内采样，不把上游行为算作本层观察。每个场景的输入在变化后保持稳定，输出经
组合传播在同一个组合求值窗口内采样一次，不以时钟沿、复位序列或寄存器延迟作为前提。

## 行为划分、合法边界与大空间抽样

- **有效门控（G-VALID-GATE）**：`io_valid` 为 0 电平或 1 电平。`io_valid=0` 时三路
  输出被组合清零，与 `io_encoded` 的 22 位取值无关；`io_valid=1` 时译码结果经组合
  传播到三路输出。这是电平门控而非握手事务，没有 ready/ack。
- **合法输入域（G-DECODE-CLASS、G-ERROR-MASK）**：上游以 SECDED 数据码产生合法码字，
  存储/读取至多引入 0、1、2 比特错误属于正常语义域。按输入与合法码字的关系划分响应
  结果域：无错（0 比特）、数据位单错（可纠正、16 位 one-hot 数据掩码）、校验位/总奇偶
  位单错（可纠正、数据掩码为 0）、两位错误（不可纠正、掩码为 0）。`io_errorMask` 仅在
  `io_correctable=1` 时表示数据位错误位置；校验位/总奇偶位错误位置未导出，能否区分不在
  端口观察范围内。
- **边界与组合**：无错场景取 `16'h0000`、`16'hFFFF`、`16'hAAAA`、`16'h5555` 及定向
  遍历值作为数据边界；单错场景要求覆盖全部 16/16 数据位位置与 6/6 校验位+总奇偶位位置；
  双错场景要求覆盖全部 C(22,2)=231 个位对（含位 21）。这些位置/位对集合是有限且完备的
  保证域边界，逐项覆盖；数据值空间 2^16 与“数据值 × 位对”的笛卡尔积不要求全枚举，
  采用边界值加结构化遍历的定向抽样，并用多个数据值与代表性错误类别交叉以覆盖数据相关
  的编码别名差异。该抽样策略的残余在“未证明范围与残余”中说明。
- **组合历史（G-COMB-STRUCTURE）**：无状态组合关系，用 A→B→A→C→A 的输入历史验证同一
  `(io_valid, io_encoded)` 在不同历史位置输出一致；只证明当前输入决定输出，不声称时序
  收敛或寄存器行为。
- **多比特未定义域（G-MULTI-BIT-BOUNDARY）**：≥3 比特翻转不属于 SECDED 保证域，当前
  缺少独立规格与 oracle，仅保留为 deferred 观测范围，不伪造 expected，也不作为设计反例。

## 类别 × 结果域矩阵

下表逐格给出处置；“planned”仅表示计划，尚未执行，不代表 PASS。非本行承接的结果域标为
“na”并说明依据。

| 行为类别 / 输入前态（来源依据） | 门控清零（valid=0→0/0/0） | 无错（valid=1, 0 错→0/0/0） | 数据位可纠正单错（one-hot 掩码） | 校验位可纠正单错（掩码 0） | 不可纠正双位（掩码 0） | 分类互斥不变量 | 组合历史一致 | ≥3 位未定义 |
|---|---|---|---|---|---|---|---|---|
| G-VALID-GATE：`io_valid=0`，`io_encoded` 任意 22 位（R-VALID-GATE） | planned：S-VALID-GATE-ZERO | na：valid=0 门控清零覆盖全部编码字，分类结果域被抑制 | na：同左，门控清零覆盖 | na：同左，门控清零覆盖 | na：同左，门控清零覆盖 | na：valid=0 时两分类均为 0，互斥由清零直接保证，不单独判定 | na：有效门控由 S-VALID-GATE-ZERO 覆盖 | na：valid=0 不进入错误分类 |
| G-DECODE-CLASS：`io_valid=1`，合法无错码字（R-NO-ERROR） | na：valid=1 不进入清零域 | planned：S-NO-ERROR-BOUNDARY | na：该输入类固定为无错域 | na：该输入类固定为无错域 | na：该输入类固定为无错域 | na：分类互斥样本由 S-CLASS-MUTEX 统一覆盖 | na：历史一致性由 S-COMB-HISTORY 以含 A 的序列覆盖 | na：该输入类为 0 位错误 |
| G-DECODE-CLASS + G-ERROR-MASK：`io_valid=1`，数据位单错（R-SEC-DATA-MASK） | na：valid=1 不进入清零域 | na：该输入类固定为单错可纠正域 | planned：S-SEC-DATA-BIT | na：该输入类固定为数据位单错域 | na：该输入类固定为数据位单错域 | na：互斥由 S-CLASS-MUTEX 统一覆盖 | na：历史一致性由 S-COMB-HISTORY 以含单错字 B 的序列覆盖 | na：该输入类为 1 位错误 |
| G-DECODE-CLASS + G-ERROR-MASK：`io_valid=1`，校验位/总奇偶位单错（R-SEC-PARITY-MASK） | na：valid=1 不进入清零域 | na：该输入类固定为校验位单错域 | na：该输入类固定为校验位单错域 | planned：S-SEC-PARITY-BIT；校验位错误位置是否需报告为 gap（OBS-PARITY-MASK） | na：该输入类固定为校验位单错域 | na：互斥由 S-CLASS-MUTEX 统一覆盖 | na：历史一致性由 S-COMB-HISTORY 以含单错字 B 的序列覆盖 | na：该输入类为 1 位错误 |
| G-DECODE-CLASS：`io_valid=1`，任意两位翻转（R-DED） | na：valid=1 不进入清零域 | na：该输入类固定为不可纠正域 | na：该输入类固定为不可纠正域 | na：该输入类固定为不可纠正域 | planned：S-DED-ALL-PAIRS | na：互斥由 S-CLASS-MUTEX 统一覆盖 | na：历史一致性由 S-COMB-HISTORY 以含双位错字 C 的序列覆盖 | na：该输入类为 2 位错误 |
| G-DECODE-CLASS：`io_valid∈{0,1}`，含非常规 22 位字（R-CLASS-MUTEX） | na：清零域由 S-VALID-GATE-ZERO 覆盖 | na：该场景只判互斥不变量，不重复分类期望 | na：同左，只判互斥不变量 | na：同左，只判互斥不变量 | na：同左，只判互斥不变量 | planned：S-CLASS-MUTEX | na：历史一致性由 S-COMB-HISTORY 覆盖 | na：不把未定义多比特值当作分类期望 |
| G-COMB-STRUCTURE：`io_valid=1`，A→B→A→C→A 历史序列（R-COMB-NOCLK） | na：valid=0 不在本序列必需项中，其清零由 S-VALID-GATE-ZERO 独立覆盖 | na：A 点的无错期望由 S-NO-ERROR-BOUNDARY 另行覆盖 | na：B 点单错期望由单错场景另行覆盖 | na：B 点单错期望由单错场景另行覆盖 | na：C 点双错期望由 S-DED-ALL-PAIRS 另行覆盖 | na：互斥由 S-CLASS-MUTEX 另行覆盖 | planned：S-COMB-HISTORY | na：≥3 位不在本序列必需项中 |
| G-MULTI-BIT-BOUNDARY：`io_valid=1`，≥3 位翻转（R-MULTI-OPEN） | na：valid=0 由门控清零场景覆盖 | na：≥3 位不属于无错域 | na：不属于可纠正保证域 | na：不属于可纠正保证域 | na：不属于可纠正保证域 | na：互斥不变量由 S-CLASS-MUTEX 覆盖，但不代表多比特期望已定义 | na：历史一致性由 S-COMB-HISTORY 覆盖 | gap：S-MULTI-BIT-OPEN 为 deferred；缺 ≥3 比特保证域与期望的独立合同 |

不适用项说明：本 DUT 无时钟、复位、背压、握手、事务身份、flush/redirect、异常优先级
或取消边界，对应的结果域为 **na**，依据是设计规格“时序关系与不适用项”及 RTL 端口表
（无这些端口/状态），不编造复位或握手场景。

## 场景与独立判据

每个场景的 YAML 字段、独立 oracle 与 completion 如下；这里不使用测试 API 名代替信号名。

### 场景覆盖登记

| 场景 ID | 要求 | 检查点 | 状态 | 说明 |
|---|---|---|---|---|
| S-VALID-GATE-ZERO | R-VALID-GATE | C-VALID-GATE | active | io_valid=0 电平清零 |
| S-NO-ERROR-BOUNDARY | R-NO-ERROR | C-NO-ERROR | active | 合法无错码字边界/遍历 |
| S-SEC-DATA-BIT | R-SEC-DATA-MASK | C-SEC-DATA-MASK | active | 16/16 数据位单错 |
| S-SEC-PARITY-BIT | R-SEC-PARITY-MASK | C-SEC-PARITY-MASK | active | 6/6 校验位+总奇偶位单错 |
| S-DED-ALL-PAIRS | R-DED | C-DED | active | 231/231 位对双错 |
| S-CLASS-MUTEX | R-CLASS-MUTEX | C-CLASS-MUTEX | active | 分类互斥不变量 |
| S-COMB-HISTORY | R-COMB-NOCLK | C-COMB-NOCLK | active | 组合历史一致性 |
| S-MULTI-BIT-OPEN | R-MULTI-OPEN | C-MULTI-OPEN | deferred | ≥3 位语义 open，仅登记待确认 |

### S-VALID-GATE-ZERO（active）

上游接口角色在 DUT 的 `io_encoded[21:0]` 端口依次给出全 0、全 1、合法无错码字、数据位
单错字、校验位单错字、双位错字及非常规 22 位字；在每个码字上把 `io_valid` 保持为 0
电平（非握手、无沿），输入稳定后组合传播。下游接口角色在同一个组合求值窗口内采样
`io_correctable`、`io_uncorrectable` 与 `io_errorMask[15:0]`，期望三者恒为
`0/0/16'h0000`，与 `io_encoded` 无关。oracle 为 inferred 的 `io_valid` 门控合同
（`DCacheEccDetect.sv#L31-L41`），不读取 DUT 内部。completion：上述每一类码字各完成
一次稳定窗口采样与逐位比较并记录样本数，全部一致才结清。

### S-NO-ERROR-BOUNDARY（active）

上游接口角色在 `io_valid=1` 时向 `io_encoded[21:0]` 送入由独立软件 SECDED 编码器生成
的合法码字，数据值覆盖 `16'h0000`、`16'hFFFF`、`16'hAAAA`、`16'h5555` 及定向边界/
遍历值；输入保持稳定、无位翻转，经组合传播后由下游接口角色采样三路输出。期望
`io_correctable=0`、`io_uncorrectable=0`、`io_errorMask=16'h0000`。oracle 为不读取
DUT 的独立软件 SECDED 编码/译码模型，码矩阵按当前 inferred 定义：编码位 0..15 对应
Hamming 位置 3,5,6,7,9,10,11,12,13,14,15,17,18,19,20,21；编码位 16..20 对应位置
1,2,4,8,16；编码位 21 为总奇偶位；因权威 `utility.Code`/`dataCode` 未提供，oracle
保持 inferred。completion：全部选定数据值的合法码字均完成施加、稳定窗口采样与逐位比较，
无例外，并记录样本数与抽样边界。

### S-SEC-DATA-BIT（active）

`io_valid=1`；上游接口角色送合法码字，并分别翻转编码位 `e=0..15` 中的单个数据位
（每次恰一位、其余位不变），覆盖全部 16 个数据位位置，每个位置与选定数据值配对；输入
稳定后经组合传播，由下游接口角色采样完整三路输出。期望
`io_correctable=1`、`io_uncorrectable=0` 且 `io_errorMask` 为 one-hot
（`io_errorMask == 16'h0001 << e`，popcount 为 1），逐位核对位序映射。oracle 为独立
软件 SECDED 模型（inferred 数据位序与 syndrome 映射），不读 DUT 内部或 RTL 输出。
completion：16/16 数据位位置均完成采样与比较并记录覆盖位图，每个 e 至少与一个数据值
配对，任一差异保留证据。

### S-SEC-PARITY-BIT（active）

`io_valid=1`；上游接口角色送合法码字，分别翻转编码位 16..20（5 个 Hamming 校验位）与
编码位 21（总奇偶位），共 6 个单校验位错误位置，每次恰一位且 16 个数据位保持不变；
输入稳定后经组合传播由下游接口角色采样三路输出。期望每个位置
`io_correctable=1`、`io_uncorrectable=0`、`io_errorMask=16'h0000`。oracle 为独立
软件 SECDED 模型（inferred）；校验位错误位置是否需报告以及具体位置不可从输出端口区分
（OBS-PARITY-MASK 保持未决，不按端口现状关闭需求）。completion：6/6 位置完成采样与
逐位比较并记录计数；位置报告义务仍保持未决。

### S-DED-ALL-PAIRS（active）

`io_valid=1`；上游接口角色送合法码字，任意翻转两个不同编码位，遍历全部
C(22,2)=231 种位对（含总奇偶位 21 与数据位/校验位的全部组合），每次恰翻转两位；输入
稳定后经组合传播由下游接口角色采样三路输出。期望每个位对
`io_correctable=0`、`io_uncorrectable=1`、`io_errorMask=16'h0000`。oracle 为独立
软件 SECDED 模型（inferred），仅覆盖 SECDED 保证域内 2 位错误。completion：
231/231 位对全部完成采样、逐位比较并记录位对唯一性、无遗漏无重复；任一失败保留原始
证据。

### S-CLASS-MUTEX（active）

`io_valid` 覆盖 0 与 1 两种电平；上游接口角色向 `io_encoded[21:0]` 覆盖合法无错码字、
数据位/校验位单错代表、双位错代表及任意非常规 22 位组合（含全 0、全 1、定向/抽样
随机字），每种输入保持稳定后组合传播。下游接口角色在稳定窗口内采样两分类输出并逐样本
判定不变量 `!(io_correctable && io_uncorrectable)`。oracle 为独立接口不变量（inferred），
只判定互斥，不替代分类/掩码期望。completion：所有选定 `(io_valid, io_encoded)` 组合
完成采样与不变量比较并记录样本数；可与其他场景共享激励但须独立判定。

### S-COMB-HISTORY（active）

不施加时钟、复位、握手或背压序列；上游接口角色按 A→B→A→C→A 顺序改变
`io_valid`/`io_encoded`（A 为合法无错码字，B 为单错字，C 为双位错或非常规字），每个
输入保持稳定后在组合求值窗口内由下游接口角色采样三路输出；A 在不同历史位置重复出现。
期望同一 `(io_valid, io_encoded)` 的各 A 点三路输出逐位一致，输出仅由当前输入决定。
oracle 为独立组合关系性质（同输入→同输出，inferred），不检验时序收敛、延迟或寄存器
行为。completion：至少一组 A→B→A→C→A 历史序列的所有稳定点完成采样与相等比较并记录
重复输入一致性结果。

### S-MULTI-BIT-OPEN（deferred）

`io_valid=1`；上游接口角色送合法码字翻转 3 个及以上不同位（覆盖奇数/偶数翻转数及含/
不含总奇偶位的组合）。当前缺少独立合同与 expected，仅记录输入稳定后三路输出的实际
观测值，不定义 PASS/FAIL，也不把 RTL 行为当作正常期望或设计反例。oracle：
`basis: open`（RTL 观测仅作 characterization）。completion：本阶段不结清为通过；需设计
负责人确认 ≥3 比特是否属于保证域及期望行为后，定义独立 oracle 后转为 active 场景并
执行。reason：≥3 比特翻转不在 SECDED 保证域，缺少独立规格；当前保持 deferred。

## 基础事务 API、最小合法事务与结束条件

本阶段在既有 `env/`、`transactions.py` 与 `checker.py` 职责内提供稳定的基本事务 API，
不新增测试直接操作物理引脚或额外时序 Step。上游接口角色只在 `io_encoded[21:0]` 与
`io_valid` 上送稳定组合输入，下游接口角色在同一组合求值窗口内采样三路输出。

### 接口分层与四阶段语义

- **请求发射（emission）**：`env.build_request(fields)` / `DetectRequest.from_mapping(...)`
  校验字段并构造不可变 `DetectRequest`；`env.emit(request)`（别名 `env.submit`）登记
  offered 事务并返回带唯一 `transaction_id` 的 `TransactionHandle`，只进入 `emitted`
  阶段，不写任何物理引脚，不产生响应。
- **请求接受（acceptance）**：`await env.accept(handle)` 通过唯一 driver 把合法向量施加到
  真实 `io_encoded`/`io_valid` 引脚。DUT 无 ready/ack/背压，合法请求在接受时同步到达；
  同一时刻最多一笔已接受但未完成的事务在途，重复接受、越序响应或重叠接受被拒绝。
- **响应（response）**：`await env.respond(handle)`（别名 `env.receive`）驱动真实组合求值
  稳定并经唯一 monitor 在一次稳定窗口内抓取 `io_errorMask`、`io_correctable`、
  `io_uncorrectable` 的不可变快照，同时从同一快照采样功能覆盖；响应阶段只采集，不提前
  运行独立比较。
- **结束（completion）**：`await env.complete(handle, mode=...)` 用 `checker.DetectChecker`
  对同一快照与独立 expected 逐字段比较（full 模式比较三路输出，mutex 只判互斥，observe
  只记录 open 观测），随后把事务置为 `completed` 并计入已结清义务。
  `env.finish()` 核对 `emitted == accepted == responded == completed == evaluations`、
  `driven == captured == checked` 且 checker failures 为零；存在未结清事务时抛错并保留
  账本，不自动补响应、不复位、不清空义务。`env.transact/evaluate/apply/offer` 是上述四
  阶段的便捷组合，测试仍只通过该 API 交互。

### 合法域与字段校验

- `DetectRequest` 必需字段为 `encoded`（22 位无符号）与 `valid`（1 位 0/1）；可选字段为
  激励元数据 `stimulus_error_domain`∈{0..4}、`single_error_bit`∈{0..22}、
  `history_phase`∈{0..5}、`flip_count_parity`∈{0,1,2}、`label`、`context`。缺失必需字段、
  未知字段、越界值、错误类型（含用 bool 冒充 int）均显式拒绝，不截断、不静默补零、不忽略
  拼写错误字段。`DetectResponse`/`ExpectedResult` 同样要求三个输出字段齐全且位宽合法。
- 端口绑定层继续按设计规格核对真实导出端口、方向与位宽；缺失/额外/宽度或方向不符的端口
  在 `env/bundle.py` 拒绝。

### 最小合法事务与独立 expected 判据

- **最小合法事务**：一次稳定的组合求值窗口，`io_valid=1` 且 `io_encoded` 为独立软件
  SECDED 编码器（`model.encode_codeword(data)`，`data`∈0..0xFFFF）生成的无错合法码字，
  不注入位翻转；上游合法生产路径为 `BankedDataArray` 的 `Cat(ecc[5:0], raw_data[15:0])`，
  本层只以接口角色驱动并核对到达端口。`io_valid=0` 加任意 22 位 `io_encoded` 的门控清零
  是另一可直接判定的基础输入类；两者都属于当前 inferred/open 合法域记录，不扩展到 ≥3 比特
  open 域。
- **独立 expected 判据**：每个请求的 expected 只由 `SECDEDModel.decode(request.encoded,
  request.valid)` 根据请求向量与设计规格的 inferred SECDED 码矩阵推导，不读取 DUT 内部
  或实际输出，不按 actual 改写预期；对最小合法事务固定期望三路输出为
  `io_errorMask=16'h0000`、`io_correctable=0`、`io_uncorrectable=0`，`io_valid=0` 门控
  期望同为三路清零。关闭可选模型阶段的验证不取消该独立 expected（固定答案或独立性质均可
  承担）。模型与 checker 的 oracle 仍标 `inferred`，取得权威 `utility.Code`/
  `dcacheParameters.dataCode` 前不构成 confirmed 正确性证明。
- **结束条件**：每笔事务必须恰好经历发射、接受、响应、完成各一次并结清全部三字段比较；
  测试结束时 `env.finish()` 必须确认无 outstanding、无 checker failure、无重复完成或缺失
  响应。任一阶段错误（未知句柄、越序调用、重复调用、未响应即完成、在途未结清）均显式
  报错并保留原始证据，故障不被自动清理掩盖。
- **阶段 9 验证产物**：`tests/test_transaction_api.py` 中真实 DUT 的最小合法事务经完整四
  阶段 API 执行并标记 `api`；缺失/未知字段、越界值与生命周期负对照标记 `selftest`。本阶段
  不提前实现或运行后续场景模板。

## 实现与检查（后续阶段承接）

本阶段只细化验证规格与场景矩阵，不运行 DUT，不填写尚未执行的 pass/fail。后续实现将
在 `env/`、`transactions/`、`model/`、`checker/`、`coverage/`、`tests/` 分别承接
驱动接口角色、独立 SECDED 模型、逐场景比较与 completion、行为族 × 结果域覆盖 bin
及一致性自检；模型 self-check 与负对照须证明错误算法会被拒绝，不能用标签或覆盖命中
代替真实比较。每条 requirement 均已有 active 场景承接（R-MULTI-OPEN 以 deferred 明确
处置）。

## 未证明范围与残余

- **R-MULTI-OPEN / S-MULTI-BIT-OPEN**：≥3 比特翻转语义 open，保持 deferred/gap；需设计
  负责人确认保证域与期望行为，缺独立 oracle，不能冒充已验证或已出域。
- **OBS-PARITY-MASK**：校验位/总奇偶位单错时是否需要报告错误位置尚未确认；输出端口无
  校验位位置的独立字段，无法区分具体位置，未按端口现状关闭。
- **OBS-VALID**：`io_valid` 门控语义与上层 valid 时序合同为 RTL 推断，待确认。
- **OBS-ENC-LAYOUT / OBS-MASK-MAP / OBS-CLASS**：码矩阵、编码位序、syndrome 映射与
  分类语义仅有 RTL 推断；`utility.Code` 与 `dcacheParameters.dataCode` 未提供。
  所有 active 场景的独立 oracle 因而保持 inferred，不构成 confirmed 正确性证明。
- **大空间抽样残余**：数据值 2^16 与错误位对的全笛卡尔积未全枚举；按完整位位置/位对
  边界加定向数据值交叉抽样，数据相关的 syndrome/编码别名差异仅由所选数据值覆盖，
  不作为全数据空间穷举的结论。
- **不适用项（na）**：时钟、复位、背压、握手、事务身份、flush/redirect、异常优先级、
  取消边界在多处矩阵标为 na，依据为无相应端口/内部状态，不编造合同。

```yaml
kind: verification
dut: DCacheEccDetect
behavior_matrix:
  - scenario: S-VALID-GATE-ZERO
    outcome: io_valid=0 时三路输出组合清零，与 io_encoded 取值无关
    status: planned
  - scenario: S-NO-ERROR-BOUNDARY
    outcome: 合法无错码字判为无错，三路输出全 0
    status: planned
  - scenario: S-SEC-DATA-BIT
    outcome: 数据位单错判可纠正且 errorMask 为对应位 one-hot
    status: planned
  - scenario: S-SEC-PARITY-BIT
    outcome: 校验位/总奇偶位单错判可纠正且 errorMask 为 0
    status: planned
  - scenario: S-DED-ALL-PAIRS
    outcome: 任意两位翻转判不可纠正且 errorMask 为 0
    status: planned
  - scenario: S-CLASS-MUTEX
    outcome: correctable 与 uncorrectable 互斥不变量成立
    status: planned
  - scenario: S-COMB-HISTORY
    outcome: 同一输入跨不同历史位置的组合输出逐位一致
    status: planned
  - scenario: S-MULTI-BIT-OPEN
    outcome: ≥3 比特翻转的分类与掩码语义未定义，仅待观测、不作正常期望
    status: gap
    reason: 缺少 ≥3 比特保证域与期望行为的独立合同（basis=open）；需设计负责人确认后补独立 oracle 与场景，当前不能标为 planned 或 PASS
scenarios:
  - id: S-VALID-GATE-ZERO
    requirement: R-VALID-GATE
    stimulus: 上游接口角色在 io_valid=0 电平下向 io_encoded[21:0] 依次送入全 0、全 1、合法无错码字、数据位单错字、校验位单错字、双位错字及非常规 22 位字，输入稳定后经组合传播观察；无握手与沿。
    expected: 每个 io_encoded 下 io_correctable=0、io_uncorrectable=0、io_errorMask=16'h0000。
    oracle: 独立 io_valid 门控合同（inferred，DCacheEccDetect.sv#L31-L41）；不读取 DUT 内部。
    completion: 每一类码字在 io_valid=0 稳定组合窗口内由下游接口角色采样一次三路输出并逐位比较，记录样本数，全部一致才结清。
    status: active
  - id: S-NO-ERROR-BOUNDARY
    requirement: R-NO-ERROR
    stimulus: io_valid=1；上游接口角色向 io_encoded[21:0] 送入独立软件 SECDED 编码器生成的合法码字，数据值含 16'h0000、16'hFFFF、16'hAAAA、16'h5555 及定向边界/遍历值，不注入位翻转，输入稳定后经组合传播观察。
    expected: io_correctable=0、io_uncorrectable=0、io_errorMask=16'h0000。
    oracle: 独立软件 SECDED 编码/译码模型（inferred 码矩阵：编码位 0..15 对应 Hamming 位置 3,5,6,7,9,10,11,12,13,14,15,17,18,19,20,21；编码位 16..20 对应位置 1,2,4,8,16；编码位 21 为总奇偶位）；不读取 DUT 内部或 RTL 输出。
    completion: 全部选定数据值的合法码字完成施加、稳定窗口采样与逐位比较，无例外，记录样本数与抽样边界。
    status: active
  - id: S-SEC-DATA-BIT
    requirement: R-SEC-DATA-MASK
    stimulus: io_valid=1；上游接口角色送合法码字，并分别翻转编码位 e=0..15 的单个数据位（每次恰一位、其余位不变），覆盖 16/16 数据位位置，每个位置与选定数据值配对，输入稳定后经组合传播观察。
    expected: 每个位置 io_correctable=1、io_uncorrectable=0、io_errorMask == 16'h0001 << e（one-hot，popcount=1）。
    oracle: 独立软件 SECDED 模型（inferred 数据位序与 syndrome 映射），期望由合法码字与翻转位 e 独立推导，不读 DUT 内部。
    completion: 下游接口角色在稳定组合窗口内对每次注入采样并逐位比较；16/16 数据位全部完成并记录覆盖位图，任一失败保留证据。
    status: active
  - id: S-SEC-PARITY-BIT
    requirement: R-SEC-PARITY-MASK
    stimulus: io_valid=1；上游接口角色送合法码字，分别翻转编码位 16..20（5 个 Hamming 校验位）与编码位 21（总奇偶位），共 6 个单校验位错误位置，每次恰一位且数据位不变，输入稳定后经组合传播观察。
    expected: 每个位置 io_correctable=1、io_uncorrectable=0、io_errorMask=16'h0000；校验位错误位置是否需报告及具体位置不可从输出区分（OBS-PARITY-MASK 未决）。
    oracle: 独立软件 SECDED 模型（inferred），期望由合法码字与单校验位翻转独立推导；不按端口现状关闭位置报告需求。
    completion: 6/6 校验位/总奇偶位位置在稳定组合窗口内完成采样与逐位比较并记录计数；位置定位报告义务保持未决。
    status: active
  - id: S-DED-ALL-PAIRS
    requirement: R-DED
    stimulus: io_valid=1；上游接口角色送合法码字，任意翻转两个不同编码位，遍历全部 C(22,2)=231 种位对（含总奇偶位 21，以及数据/校验位全部组合），每次恰两位，输入稳定后经组合传播观察。
    expected: 每个位对 io_correctable=0、io_uncorrectable=1、io_errorMask=16'h0000。
    oracle: 独立软件 SECDED 模型（inferred），期望由合法码字与两位翻转独立推导，不读 DUT；仅覆盖 SECDED 保证域内 2 位错误。
    completion: 231/231 位对全部完成采样、逐位比较并记录位对唯一性与计数，无遗漏无重复；任一失败保留原始证据。
    status: active
  - id: S-CLASS-MUTEX
    requirement: R-CLASS-MUTEX
    stimulus: io_valid 覆盖 0 与 1 电平；上游接口角色向 io_encoded[21:0] 覆盖合法无错码字、数据/校验位单错代表、双位错代表及任意非常规 22 位组合（含全 0、全 1、定向/抽样随机字），每种输入稳定后经组合传播观察。
    expected: 所有样本满足 !(io_correctable && io_uncorrectable)。
    oracle: 独立接口不变量（inferred）：两分类输出互斥；只判定互斥，不替代其它场景的分类/掩码期望。
    completion: 每个选定 (io_valid, io_encoded) 组合在稳定组合窗口内由下游接口角色采样两分类输出并逐样本判定不变量、记录样本数；可与其它场景共享激励但须独立判定。
    status: active
  - id: S-COMB-HISTORY
    requirement: R-COMB-NOCLK
    stimulus: 不施加时钟、复位、握手或背压序列；上游接口角色按 A→B→A→C→A 顺序改变 io_valid/io_encoded（A 为合法无错码字、B 为单错字、C 为双位错或非常规字），每点输入保持稳定后组合传播，A 在不同历史位置重复出现。
    expected: 同一 (io_valid, io_encoded) 的 A 点在不同历史位置下三路输出 io_correctable、io_uncorrectable、io_errorMask 逐位一致；输出仅由当前输入决定。
    oracle: 独立组合关系性质（同输入→同输出，inferred）；不检验时序收敛、延迟或寄存器行为。
    completion: 至少一组 A→B→A→C→A 历史序列的所有稳定点由下游接口角色完成采样与相等比较，记录重复输入一致性结果。
    status: active
  - id: S-MULTI-BIT-OPEN
    requirement: R-MULTI-OPEN
    stimulus: io_valid=1；上游接口角色送合法码字翻转 3 个及以上不同位（覆盖奇数/偶数翻转数及含/不含总奇偶位的组合），输入稳定后经组合传播观察；当前仅登记观测，不作正常功能反例。
    expected: 独立期望未定义；≥3 比特翻转的保证域与分类/掩码语义待设计负责人确认，当前仅记录 RTL 实际观测值，不定义 PASS/FAIL。
    oracle: 缺少独立合同（basis=open）；RTL 观测仅作 characterization，不作正确性 oracle。
    completion: 当前不结清为通过；需设计负责人确认 ≥3 比特是否属于保证域及期望行为后，再定义独立 oracle、补场景并执行；在此之前保持 deferred/gap。
    status: deferred
    reason: ≥3 比特翻转不在 SECDED 保证域，缺少独立规格或权威码定义；需设计负责人提供保证域与期望行为后方可转为 active 场景。
```
