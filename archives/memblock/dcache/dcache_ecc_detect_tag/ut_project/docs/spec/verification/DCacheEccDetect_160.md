

# DCacheEccDetect_160 验证规格

## 范围与来源

本验证规格依据 `ut_project/docs/spec/design/DCacheEccDetect_160.md`（下称设计规格）细化场景与行为矩阵。本次输入盘点为 `document_mode=derive`、`documents={}`，设计规格中全部 10 条要求均为 `inferred`（`confirmed=0`）：缺少独立 tagCode/Code 定义、接口合同与消费者接线，因此本规格中的独立预期均标为候选 SECDED 模型的推断来源，不能作为独立正确性证明。本阶段只登记场景、独立预期、完成义务和结构化状态；所有 `planned` 均为计划而非 PASS，不填写尚未执行的 pass/fail，实际结果由后续同轮运行和报告给出。

本 DUT 为纯组合模块：端口只有 `io_encoded[42:0]`、`io_valid` 输入与 `io_errorMask[35:0]`、`io_correctable`、`io_uncorrectable` 输出，无时钟、复位、握手、背压或内部状态。单元测试环境只作为上游接口角色在 DUT 端口驱动输入；本层接收端为同拍组合观察者在输入稳定后的同一组合评估中同时读取三个输出。以下所有“采样”均指输入稳定后同拍读取组合输出，不虚构时钟沿、复位沿或握手义务；代驱上游 LoadPipe 的接口角色不等于把上层整机行为当成本层观察。

## 行为划分与等价类

按输入语义与响应结果域划分，覆盖设计规格的 4 个行为组和 10 条要求：

- `io_valid=0` 门控域：三个输出恒 0，与 `io_encoded` 取值无关。
- `io_valid=1` 且无错（P=0、S=0）：`correctable=0`、`uncorrectable=0`、`errorMask=0`。
- `io_valid=1` 且数据位单错（P=1、S=col(i)，i=0..35）：`correctable=1`、`uncorrectable=0`、`errorMask=1<<i`，逐位 one-hot。
- `io_valid=1` 且 Hamming 校验位单错（P=1、S∈{1,2,4,8,16,32}）：`correctable=1`、`uncorrectable=0`、`errorMask=0`。
- `io_valid=1` 且总校验位单错（P=1、S=0）：`correctable=1`、`uncorrectable=0`、`errorMask=0`。
- `io_valid=1` 且双错（P=0、S!=0）：`correctable=0`、`uncorrectable=1`、`errorMask=0`。
- `io_valid=1` 且受控多比特未检出（P=0、S=0）：三输出全 0，与无错不可区分，按 SECDED 未检出边界记录。
- `io_valid=1` 且受控多比特误纠（P=1，S 为数据列/校验位列/0/43..63）：`correctable=1`、`uncorrectable=0`，`errorMask=map(S)`，按误纠边界记录，不作为独立纠错通过依据。
- 组合无状态：同一输入重复求值三输出一致，输入序列切换后无跨拍残留，无副作用。

大空间抽样与定向依据：`io_encoded` 有 2^43 个取值，不能穷举，但本层输出仅由 `io_valid`、总奇偶 `P` 与 6 位 syndrome `S` 决定（推断模型）。因此单比特错误对全部 43 个位置定向穷举（36 数据位 + 6 校验位 + 1 总校验位），双错对全部 43 选 2 = 903 个组合定向穷举，多比特错误按 `P`、`S` 的结果域边界（S=0、数据列、校验位列、S∈43..63）各取受控代表向量；`io_errorMask` 逐位核对 36 位 one-hot 与清零规则。该抽样覆盖全部单错/双错位置与所有 syndrome 结果类别，未对 2^43 码字空间做笛卡尔穷举；残余范围与适用范围在结果与报告中披露。

## 类别与结果域矩阵

| 行为类别 × 结果域 | 适用场景 | 结构化状态 | 说明 |
|---|---|---|---|
| valid=0 门控（任意 encoded） | S-VALID-GATE | planned | 计划覆盖无错/单错/双错/多比特代表，三输出清零 |
| valid=1 无错（P=0,S=0） | S-NOERR | planned | 独立候选编码器生成码字，三输出全 0 |
| valid=1 数据位单错（36 个） | S-SBE-DATA | planned | 逐位 one-hot 掩码，36 位全比较 |
| valid=1 校验位单错（6 个） | S-SBE-PARITY | planned | correctable=1、errorMask=0 |
| valid=1 总校验位单错（1 个） | S-SBE-OVERALL | planned | correctable=1、errorMask=0 |
| valid=1 双错（903 个组合） | S-DBE | planned | uncorrectable=1、errorMask=0 |
| valid=1 多比特未检出（P=0,S=0） | S-UNDETECTED | planned | 标注未检出边界 |
| valid=1 多比特误纠（P=1 各类 S） | S-MISCORRECT | planned | 标注误纠边界，覆盖 S=数据列/校验列/0/43..63 |
| 组合无状态与无副作用 | S-COMB-STATELESS | planned | 重复求值与输入序列切换一致 |
| 36 位掩码映射与清零规则 | S-MASK-MAP | planned | 联合全部类别逐位比较 map(S) |
| 上层 errorMask 接线与位序（OBS-ERRORMASK） | S-OBS-ERRORMASK | out-of-domain | 本 DUT 无对应端口，属上层责任 |
| 校验位错误位置诊断（OBS-PARITY-POS） | S-PARITY-POS | out-of-domain | 端口未导出位置，本层不可观察 |

未分类项：当前没有未归属的行为族或未分类输入；设计规格中“纠错与消费”明确由上层或其它实例承接，不进入本 DUT 场景。原生仿真为 2 态，X/Z 传播不在本层场景与观察范围内，作为残余披露。

## 场景与硬件事务定义

下列场景均以硬件事务描述：生产者为单元测试环境，在 DUT 的 `io_encoded[42:0]`、`io_valid` 端口施加激励并保持稳定；接收端为同拍组合观察者，在输入稳定后的同一组合评估中同时读取 `io_errorMask[35:0]`、`io_correctable`、`io_uncorrectable`。不存在时钟沿、复位或握手；禁止副作用为不写存储/CSR/状态、不改变上游状态、相同输入重复求值结果一致。

### S-VALID-GATE（门控）

生产者在 `io_valid=0` 时向 `io_encoded` 依次送入无错码字、数据位单错、校验位单错、总校验位单错、双错和受控多比特代表；随后在 `io_valid` 上做 0→1→0 切换并复测同一编码字。接收端在每次输入稳定后同拍读取三个输出，期望恒为全 0。完成义务为每类代表输入在 `io_valid=0` 下均完成一次三输出采样并比较，切换后复测一致。独立预期来自设计规格 REQ-VALID-GATE 的门控规则（推断）。

### S-COMB-STATELESS（组合无状态）

生产者在 `io_valid=1` 下先驱动不同 `io_encoded`（无错、数据单错、双错、多比特）构成序列，并对同一输入重复驱动、中间穿插其它输入；同时核对端口清单无 clk/rst/ready 端口。接收端逐次同拍读取三输出，期望每次仅由当前输入决定、重复输入结果完全一致。完成义务为同一输入至少两次求值一致、序列每次切换后按当前输入预期比较，且无跨拍残留。独立预期来自设计规格 REQ-COMB-STATELESS 的组合函数模型与端口清单（推断）。

### S-NOERR（无错）

生产者在 `io_valid=1` 时向 `io_encoded` 驱动由独立候选编码器生成的多个无错 43 位码字（覆盖不同 36 位数据模式，含全 0 与全 1 数据）。接收端同拍读取三输出，期望 `correctable=0`、`uncorrectable=0`、`errorMask=0`。完成义务为每个生成的无错码字完成一次采样与比较，且重复求值无差异。独立预期来自按推断列映射构造 P=0、S=0 的候选编码器（推断）。

### S-SBE-DATA（数据位单错）

生产者在 `io_valid=1` 时，对每个数据位 `i=0..35` 驱动无错码字异或单比特错误 `1<<i`（翻转 `io_encoded[i]`）。接收端同拍读取三输出并逐位检查 `io_errorMask`，期望 `correctable=1`、`uncorrectable=0`、`errorMask=1<<i` 且其余 35 位为 0。完成义务为全部 36 个数据位各至少执行一次、逐位比较掩码并核对两个标志。独立预期来自候选 SECDED 模型按列映射 `col(i)` 计算的 `map(S)`（推断）。

### S-SBE-PARITY（Hamming 校验位单错）

生产者在 `io_valid=1` 时，对 6 个 Hamming 校验位 `io_encoded[36..41]` 分别驱动无错码字异或单比特错误。接收端同拍读取三输出，期望 `correctable=1`、`uncorrectable=0`、`errorMask=0`，不得置位任何数据位。完成义务为 6 个校验位各完成一次采样与逐位比较。独立预期来自候选 SECDED 模型：S 为校验位列 1/2/4/8/16/32 时 `map(S)=0`（推断）。

### S-SBE-OVERALL（总校验位单错）

生产者在 `io_valid=1` 时，驱动无错码字异或 `io_encoded[42]`。接收端同拍读取三输出，期望 `correctable=1`、`uncorrectable=0`、`errorMask=0`。完成义务为完成该输入稳定后的三输出采样与逐位比较。独立预期来自候选 SECDED 模型：总校验位单错产生 P=1、S=0，`map(0)=0`（推断）。

### S-DBE（双错）

生产者在 `io_valid=1` 时，对 43 个编码位中全部 903 个不同两比特组合（43 选 2），依次驱动无错码字异或 `(1<<a)|(1<<b)`。接收端同拍读取三输出，期望 `correctable=0`、`uncorrectable=1`、`errorMask=0`。完成义务为 903 个组合全部执行并逐一比较；若后续仅执行代表样本则必须记录未覆盖组合，当前计划为全 903 组合。独立预期来自候选 SECDED 模型：两不同位置列互异，P=0 且 S!=0（推断）。

### S-UNDETECTED（未检出多比特边界）

生产者在 `io_valid=1` 时，驱动受控偶多比特错误向量使 P=0 且 S=0，例如翻转列 1、2、3（数据位 i=0）与总校验位 `io_encoded[42]` 共 4 位（列异或 1^2^3^0=0，4 位翻转 P=0），并补充其它同构偶位组合。接收端同拍读取三输出，期望 `correctable=0`、`uncorrectable=0`、`errorMask=0`，与无错不可区分。完成义务为至少执行一个受控 P=0、S=0 多比特向量并核对三输出全零，结果标注未检出边界。独立预期来自候选 SECDED 模型与列异或为 0 的代数不变量（推断）。

### S-MISCORRECT（误纠多比特边界）

生产者在 `io_valid=1` 时，驱动受控 P=1 多比特错误向量（无错码字异或奇数位错误），分别构造 S 为数据列（列 1、2、5 异或得 6，对应数据位 i=2）、S 为校验位列（列 2、3、5 异或得 4）、S=0（列 1、2、3 异或得 0）与 S∈43..63（列 1、2、40 异或得 43）。接收端同拍读取三输出并逐位检查掩码，期望均 `correctable=1`、`uncorrectable=0`；`errorMask` 按 `map(S)`：S 为数据列时仅对应数据位 one-hot，S 为校验位列、0 或 43..63 时为 0。完成义务为上述四类 S 的受控 P=1 多比特向量各至少执行一次并比较，结果标注误纠边界。独立预期来自候选 SECDED 模型按 P、S 计算的分类与 `map(S)`（推断）。

### S-MASK-MAP（掩码映射与清零）

生产者在 `io_valid=1` 时联合驱动全部数据位单错（36 个）、6 个校验位单错、总校验位单错、双错及覆盖 S=0..63 各类别的受控多比特向量。接收端同拍读取三输出并逐位检查 `io_errorMask`，期望仅当 `correctable=1` 且 S 等于数据列 `col(i)` 时第 i 位为 1；S=0、校验位列、S∈43..63 或非 correctable 时 `errorMask=0`，不得有其它位置 1。完成义务为全部 36 个数据列、6 个校验位列、S=0、S∈43..63 各至少一个向量完成逐位比较，36 位全位核对。独立预期来自候选列映射表 `map(S)` 与数据位掩码语义（推断）。

### 范围处置（out-of-domain）

- S-OBS-ERRORMASK（REQ-MASK-MAP，out-of-domain）：上游 `LoadPipe` 对 `io_errorMask` 的接线与 `DCacheEccCorrect` 的 tag 位序 XOR 不在本 DUT 端口观察范围；提供的 `LoadPipe` 快照未接 `errorMask`，需上层接线合同与上层测试承接。本 DUT 仅验证 36 位掩码对推断映射的符合性。
- S-PARITY-POS（REQ-SBE-PARITY，out-of-domain）：6 个 Hamming 校验位与总校验位错误位置未单独导出，本 DUT 仅承诺校验位单错时 `correctable=1`、`errorMask=0`；若上层诊断需要位置，需独立消费者/诊断合同或新增导出后另行验证。

## 事务 API 契约与最小合法事务（阶段 9）

基础事务 API 在 `ut_project/transactions.py` 与 `ut_project/env/__init__.py` 内提供，测试只描述事务场景，不直接驱动 `io_valid`/`io_encoded` 物理引脚，也不在 `Execution` 内额外调用 `Step` 或自行推进组合评估。

- **请求与响应类型**：`EccRequest(valid, encoded, error_vector=None)` 与 `EccResponse(error_mask, correctable, uncorrectable)` 校验字段合法域；`valid` 只接受整数 0/1（拒绝 bool、字符串、浮点和越界值），`encoded`/`error_vector` 为 43 位无符号整数 `[0, 2^43)`，`error_mask` 为 36 位无符号整数。缺少必填字段（`valid`、`encoded`）或出现未知字段时立即报错，不补零、不忽略；`EccRequest.from_fields(mapping)` 对缺失/未知键给出显式 `ValueError`。`error_vector` 只是激励来源记录，不参与独立预期计算。
- **请求发射（offer/emission）**：`await env.offer(request)` 只校验请求类型、登记 offered/pending 并驱动真实输入端口，返回 `EccEvaluation` 句柄；尚未读取、比较或结清响应。
- **接受（acceptance）**：驱动后等待一次 `CombStable`（`XEventKind.COMB_STABLE`/`XPhase.COMB_STABLE`）组合评估事件返回，即视为该请求被组合 DUT 接受（`accepted` 计数）；本 DUT 无 ready/valid 握手，不以等待次数或额外 Step 解释接受。
- **响应（receive/response）**：`await env.receive(evaluation)` 从 `SamplingMonitor` 取回与评估事件同 tick 的五端口快照，先核对采样输入与发射请求一致，再以独立候选 SECDED 模型 `predict_response(valid, encoded)` 比较 `io_errorMask` 36 位、`io_correctable`、`io_uncorrectable` 三个字段，并在同一快照上采样功能覆盖；随后移除该 pending 义务并返回 `EccTransactionResult`。`env.transact(request)` 是 offer+receive 的原子组合入口，语义相同。
- **结束（finish）**：`await env.finish()` 不驱动、不补响应、不复位、不额外推进时钟，只核对 `offered == accepted == observed == checked` 且 `pending` 为空，并确认比较器无失败；存在未结清请求或未比较响应即失败。

后续基础 API 测试（`@pytest.mark.api`）的最小合法事务与独立判据：

- 最小无错事务：`EccRequest(valid=1, encoded=encode_data(data), error_vector=0)`，其中 `encode_data` 来自独立候选编码器（按推断列映射构造 P=0、S=0 码字）；独立期望为 `EccResponse(0, 0, 0)`（REQ-NOERR，basis: inferred）。
- 最小可纠正单错事务：`EccRequest(valid=1, encoded=encode_data(data) ^ (1 << i), error_vector=1 << i)`（`i=0..35` 或校验位 `36..42`）；独立期望由 `predict_response` 按候选列映射逐位给出：数据位单错 `EccResponse(1 << i, 1, 0)`，校验位/总校验位单错 `EccResponse(0, 1, 0)`（REQ-SBE-DATA/REQ-SBE-PARITY/REQ-SBE-OVERALL，basis: inferred）。
- 最小门控事务：`EccRequest(valid=0, encoded=任意 43 位)`；独立期望固定为三输出全零（REQ-VALID-GATE，basis: inferred）。

独立性说明：即使可选模型阶段关闭，后续基础 API 测试仍必须保留上述独立 expected（固定答案或候选 SECDED 模型的代数性质），不得改为读取 DUT 实际输出生成期望；全部要求的独立来源仍为 `inferred`，缺独立 tagCode/Code 定义与参数/消费者合同时的 `next_action` 保持原规格记录。`error_vector` 与码字同源时仅用于覆盖分类，不替代由原始 `encoded` 推导的独立预期。

## 结构化场景与行为矩阵

```yaml
kind: verification
dut: DCacheEccDetect_160
behavior_matrix:
  - scenario: S-VALID-GATE
    outcome: "io_valid=0 时三输出恒 0（无错/单错/双错/多比特代表）"
    status: planned
  - scenario: S-COMB-STATELESS
    outcome: "组合无状态：重复输入一致、输入序列切换无残留"
    status: planned
  - scenario: S-NOERR
    outcome: "无错码字（P=0,S=0）三输出全 0"
    status: planned
  - scenario: S-SBE-DATA
    outcome: "36 个数据位单错：correctable=1、errorMask=1<<i"
    status: planned
  - scenario: S-SBE-PARITY
    outcome: "6 个校验位单错：correctable=1、errorMask=0"
    status: planned
  - scenario: S-SBE-OVERALL
    outcome: "总校验位单错：correctable=1、errorMask=0"
    status: planned
  - scenario: S-DBE
    outcome: "903 个双错组合：uncorrectable=1、errorMask=0"
    status: planned
  - scenario: S-UNDETECTED
    outcome: "受控 P=0,S=0 多比特未检出边界三输出全 0"
    status: planned
  - scenario: S-MISCORRECT
    outcome: "受控 P=1 多比特误纠边界覆盖 S=数据列/校验列/0/43..63"
    status: planned
  - scenario: S-MASK-MAP
    outcome: "36 位 errorMask 逐位 map(S) 与清零规则"
    status: planned
  - scenario: S-OBS-ERRORMASK
    outcome: "上层 errorMask 接线与位序映射不在本层观察范围"
    status: out-of-domain
    reason: "OBS-ERRORMASK：LoadPipe 快照未接 errorMask，需上层接线合同与上层测试承接"
  - scenario: S-PARITY-POS
    outcome: "校验位错误具体位置诊断不在本层端口范围"
    status: out-of-domain
    reason: "OBS-PARITY-POS：端口未导出校验位位置，需独立诊断合同或新增导出后另行验证"
scenarios:
  - id: S-VALID-GATE
    requirement: REQ-VALID-GATE
    stimulus: "单元测试环境作为上游接口角色在 io_valid=0 时向 io_encoded 驱动无错码字、数据位单错、校验位单错、总校验位单错、双错与受控多比特代表，并做 io_valid 0→1→0 切换后复测同一编码字"
    expected: "每次 io_valid=0 时组合输出 io_correctable=0、io_uncorrectable=0、io_errorMask=36'h0，且不随 io_encoded 变化"
    oracle: "设计规格 REQ-VALID-GATE 的门控规则（basis: inferred，来自 DCacheEccDetect_160.sv#L34-L45 候选模型，非独立确认）"
    completion: "每类代表输入在 io_valid=0 下完成一次输入稳定后的同拍三输出采样并比较，valid 往返切换后复测一致"
    status: active
  - id: S-COMB-STATELESS
    requirement: REQ-COMB-STATELESS
    stimulus: "io_valid=1 下先后驱动不同 io_encoded 构成序列，对同一输入重复驱动并穿插不同输入，同时核对端口清单无 clk/rst/ready 端口"
    expected: "每次输入稳定后三输出仅由当前 io_encoded/io_valid 决定；同一输入重复求值结果完全一致；输入切换后无跨拍残留"
    oracle: "设计规格 REQ-COMB-STATELESS 的组合函数模型与端口清单（basis: inferred）"
    completion: "同一输入至少两次求值一致，输入序列每次切换后按当前输入预期比较三输出，且确认无时钟/复位/握手端口与状态副作用"
    status: active
  - id: S-NOERR
    requirement: REQ-NOERR
    stimulus: "io_valid=1 时向 io_encoded 驱动独立候选编码器生成的多个无错 43 位码字，覆盖不同 36 位数据模式（含全 0 与全 1 数据）"
    expected: "每个无错码字得到 io_correctable=0、io_uncorrectable=0、io_errorMask=36'h0"
    oracle: "独立候选 SECDED 编码器按推断列映射构造 P=0、S=0 码字（basis: inferred，待独立 tagCode/Code 定义确认）"
    completion: "每个生成的无错码字完成一次输入稳定后的同拍三输出采样与比较，重复求值无差异"
    status: active
  - id: S-SBE-DATA
    requirement: REQ-SBE-DATA
    stimulus: "io_valid=1 时对每个数据位 i=0..35 驱动无错码字异或单比特错误 1<<i（翻转 io_encoded[i]）"
    expected: "对每个 i 得到 io_correctable=1、io_uncorrectable=0、io_errorMask=1<<i，且其余 35 位为 0"
    oracle: "独立候选 SECDED 模型按列映射 col(i) 计算 S 与 map(S) 给出逐位 one-hot 掩码预期（basis: inferred）"
    completion: "i=0..35 全部 36 个数据位各至少执行一次，逐位比较 io_errorMask 并核对两个标志"
    status: active
  - id: S-SBE-PARITY
    requirement: REQ-SBE-PARITY
    stimulus: "io_valid=1 时对 6 个 Hamming 校验位 io_encoded[36..41] 分别驱动无错码字异或单比特错误"
    expected: "每次得到 io_correctable=1、io_uncorrectable=0、io_errorMask=36'h0，不得置位任何数据位"
    oracle: "独立候选 SECDED 模型：S 为校验位列 1/2/4/8/16/32 时 map(S)=0 且 correctable=1（basis: inferred）"
    completion: "6 个校验位各完成一次输入稳定后的同拍三输出采样并逐位比较 errorMask"
    status: active
  - id: S-SBE-OVERALL
    requirement: REQ-SBE-OVERALL
    stimulus: "io_valid=1 时驱动无错码字异或 io_encoded[42]（总校验位单错）"
    expected: "得到 io_correctable=1、io_uncorrectable=0、io_errorMask=36'h0"
    oracle: "独立候选 SECDED 模型：总校验位单错产生 P=1、S=0，map(0)=0（basis: inferred）"
    completion: "完成总校验位单错输入稳定后的同拍三输出采样与逐位比较"
    status: active
  - id: S-DBE
    requirement: REQ-DBE
    stimulus: "io_valid=1 时对 43 个编码位中全部 903 个不同两比特组合（43 选 2），依次驱动无错码字异或 (1<<a)|(1<<b)"
    expected: "每个组合得到 io_correctable=0、io_uncorrectable=1、io_errorMask=36'h0"
    oracle: "独立候选 SECDED 模型：两不同位置列互异，P=0 且 S!=0，故 uncorrectable=1（basis: inferred）"
    completion: "903 个两比特组合全部执行并逐一比较三输出；若仅执行代表样本须记录未覆盖组合，当前计划为全 903 组合"
    status: active
  - id: S-UNDETECTED
    requirement: REQ-UNDETECTED
    stimulus: "io_valid=1 时驱动受控偶多比特错误向量使 P=0 且 S=0，例如翻转列 1、2、3（数据位 i=0）与总校验位 io_encoded[42] 共 4 位（列异或 1^2^3^0=0，4 位翻转 P=0），并补充同构偶位组合"
    expected: "得到 io_correctable=0、io_uncorrectable=0、io_errorMask=36'h0，与无错不可区分；记录为 SECDED 未检出边界，不作为纠错通过依据"
    oracle: "独立候选 SECDED 模型计算 P=0、S=0 并输出全零，同时以列异或为 0 的代数不变量交叉核对（basis: inferred）"
    completion: "至少执行一个受控 P=0、S=0 多比特向量并核对三输出全零，结果标注未检出边界"
    status: active
  - id: S-MISCORRECT
    requirement: REQ-MISCORRECT
    stimulus: "io_valid=1 时驱动受控 P=1 多比特错误向量（奇数位错误），分别构造 S 为数据列（列 1、2、5 异或得 6，对应数据位 i=2）、S 为校验位列（列 2、3、5 异或得 4）、S=0（列 1、2、3 异或得 0）与 S∈43..63（列 1、2、40 异或得 43）"
    expected: "各输入均得到 io_correctable=1、io_uncorrectable=0；io_errorMask 按 map(S)：S 为数据列时仅对应数据位 one-hot，S 为校验位列、0 或 43..63 时为 0；记录为误纠边界，不作为独立纠错通过依据"
    oracle: "独立候选 SECDED 模型按 P、S 计算分类与 map(S)，用多比特列异或构造控制向量（basis: inferred）"
    completion: "S 为数据列、校验位列、0、43..63 四类受控 P=1 多比特向量各至少执行一次并逐位比较三输出，结果标注误纠边界"
    status: active
  - id: S-MASK-MAP
    requirement: REQ-MASK-MAP
    stimulus: "io_valid=1 时联合驱动全部数据位单错（36 个）、6 个校验位单错、总校验位单错、双错及覆盖 S=0..63 各类别的受控多比特向量"
    expected: "仅当 io_correctable=1 且 S 等于数据列 col(i) 时 io_errorMask 第 i 位为 1；S=0、校验位列、S∈43..63 或非 correctable 时 io_errorMask=36'h0；不得有其它位置 1"
    oracle: "独立候选列映射表 map(S) 与数据位掩码语义按输入计算期望掩码（basis: inferred）"
    completion: "全部 36 个数据列与 6 个校验位列、S=0、S∈43..63 各至少一个向量完成逐位比较，36 位 errorMask 全位核对"
    status: active
  - id: S-OBS-ERRORMASK
    requirement: REQ-MASK-MAP
    stimulus: "不适用于本 DUT：上游 LoadPipe 对 io_errorMask 的接线与 DCacheEccCorrect 的 tag 位序 XOR 不在本层端口观察范围"
    expected: "不定义本层预期；由上层接线合同确认"
    oracle: "尚无独立消费者合同（提供的 LoadPipe 快照未接 errorMask）"
    completion: "需上层接线合同与上层测试承接；本 DUT 仅验证 36 位掩码对推断映射的符合性"
    status: out-of-domain
    reason: "OBS-ERRORMASK：消费者接线/位序映射属上层责任，本 DUT 无对应端口；需提供完整上层接线或独立位序合同后由上层验证"
  - id: S-PARITY-POS
    requirement: REQ-SBE-PARITY
    stimulus: "不适用于本 DUT 可观察范围：6 个 Hamming 校验位与总校验位错误位置未单独导出，仅通过 io_correctable 与 io_errorMask 观察"
    expected: "本 DUT 仅承诺校验位单错时 io_correctable=1、io_errorMask=0；不要求区分具体校验位位置"
    oracle: "设计规格 OBS-PARITY-POS 指出该位置未导出；若上层诊断需要须独立合同"
    completion: "不设本 DUT 完成义务；由上层诊断需求或合同承接"
    status: out-of-domain
    reason: "OBS-PARITY-POS：端口未导出校验位错误位置，本层不可观察；需独立消费者/诊断合同或新增导出后另行验证"
```

## 一致性说明

- 要求覆盖：设计规格的 10 条要求（REQ-VALID-GATE、REQ-COMB-STATELESS、REQ-NOERR、REQ-SBE-DATA、REQ-SBE-PARITY、REQ-SBE-OVERALL、REQ-DBE、REQ-UNDETECTED、REQ-MISCORRECT、REQ-MASK-MAP）均有至少一个 active 场景承接；每个场景声明唯一 requirement，无未归属要求，无含义不明的“其他”兜底。
- 结果域覆盖：无错、数据位单错、校验位单错、总校验位单错、双错、未检出多比特、误纠多比特、valid=0 门控与组合无状态均在场景与矩阵中单列；多比特边界按 P、S 类别定向抽样，并在正文说明未穷举 2^43 空间的依据与残余。
- 状态语义：`planned` 表示计划而非 PASS；`out-of-domain` 项已写 reason 与承接方；本阶段未填写 pass/fail，所有实际比较结果待后续真实运行产生。
- oracle 与残余：全部独立预期均为 `basis: inferred`，独立 tagCode/Code 定义缺失，即使后续执行一致也仅证明对推断码定义的符合性；独立确认、上层 errorMask 接线、校验位位置诊断与 X/Z 2 态范围保留为未证明项。
- 实现同步：后续 coverage 与 tests 中的一致性自检将按本规格的场景 ID、要求关联与结果域核对，但自检通过只证明账目一致，不替代真实 DUT 比较。
