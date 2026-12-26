
# DCacheEccDetect 验证规格

## 范围与假设

本规格对应设计规格 `docs/spec/design/DCacheEccDetect.md` 中的 4 个功能组、7 条要求
（FC-VALID-GATE、FC-NO-ERROR、FC-SINGLE-DATA、FC-SINGLE-PARITY、FC-DOUBLE-ERROR、
FC-ODD-PARITY-GENERAL、FC-EVEN-NONZERO-SYNDROME）和 7 个检查点。DUT 为
`DCacheEccDetect`（基线 `public-9b0eeb0a5` / DefaultConfig，RTL SHA-256 `12869ee...`），
是单次组合求值的 22-bit 数据 ECC 检测叶块，公开输入为 `io_encoded[21:0]` 与
`io_valid`，公开输出为 `io_errorMask[15:0]`、`io_correctable`、`io_uncorrectable`。

假设与边界：

- 上游生产者角色由单元测试平台在 `io_encoded`/`io_valid` 上直接驱动；当前没有独立
  上游合同，输入合法域按端口压力取全部 22-bit 编码字与 `io_valid` 两种电平，不能把
  “只送合法码字”当成合法域限制。
- 下游纠错/上报（含 `DCacheEccCorrect`）不在本层观察范围；本层只看公开输出端口。
- DUT 无时钟、复位、背压、取消、状态历史、并发或同拍顺序；这些维度标为不适用，
  不纳入功能点，也不以缺少端口为由削弱已声明的组合输出要求。
- 所有错误分类与码字位序依据目前为 RTL 推断（`inferred`）；在独立设计合同补齐前，
  本规格的场景是候选合同下的计划验证，不能据此宣称硬件验收通过。

## 行为划分与结果矩阵

事务/行为类别按 FG 划分为：有效门控（FG-VALID）、无错码字（FG-CLEAN）、可纠正分类
（FG-CORRECTABLE）、不可纠正分类（FG-UNCORRECTABLE）。结果域取本合同适用的输出组合：
无错 `(corr=0, uncorr=0, mask=0)`、可纠且数据位掩码 one-hot、可纠且掩码为 0、不可纠且
掩码为 0、无效门控全零。

| 行为族 × 结果域 | 无错 | 可纠-数据位掩码 | 可纠-非数据位零掩码 | 不可纠零掩码 | 无效门控全零 |
|---|---|---|---|---|---|
| FG-VALID | — | — | — | — | `planned`：M-VALID-GATE |
| FG-CLEAN | `planned`：M-NO-ERROR | — | — | — | — |
| FG-CORRECTABLE | — | `planned`：M-SINGLE-DATA、M-ODD-MAP | `planned`：M-SINGLE-PARITY、M-ODD-UNMAP | — | — |
| FG-UNCORRECTABLE | — | — | — | `planned`：M-DOUBLE-ERROR、M-EVEN-NONZERO | — |

表中 “—” 表示该结果域对该行为族不适用：FG-VALID 只产生门控全零；FG-CLEAN 只产生无错；
FG-CORRECTABLE 的奇校验输入只产生可纠标志与数据位/零掩码；FG-UNCORRECTABLE 只产生
不可纠标志与零掩码。未分类输入维度：任意 22-bit 编码字均已由奇/偶整体奇偶与 5-bit
校验子覆盖，包括不是单比特错误列的校验子值（10 个未映射值），分别由 S-ODD-GENERAL
与 S-EVEN-NONZERO 覆盖；三比特及以上错误按同一组合规则分类，其外部合同语义仍待确认，
不另造“其他”兜底类。无复位/背压/取消/状态历史输入，均属不适用。

## 独立预期与 oracle

独立预期来自 `model.py`（实现阶段落地）中的 SECDED 独立计算模型，不读取 DUT 内部或
输出作为答案：

- 编码/解码码字定义：22-bit 码字 bit 0..15 为数据位，bit 16..20 对应列 `1,2,4,8,16`，
  bit 21 为整体奇偶位（列 0）；数据位 i 对应第 i 个非 2 的幂的位置 `p_i`（从 3 起：
  `3,5,6,7,9,10,11,12,13,14,15,17,18,19,20,21`），即 5-bit 校验子列值。
- 独立算法：对任意 22-bit `encoded`，计算整体奇偶 `^encoded` 和校验子（各数据/校验位
  列值按位异或）；再按 SECDED 规则判定：偶校验且校验子 0 为无错；奇校验为可纠，且仅
  当校验子等于某数据位列值时掩码置该数据位，否则掩码 0；偶校验且校验子非 0 为不可纠
  且掩码 0。`io_valid=0` 时所有输出强制为 0。
- 独立编码器：给定 16-bit 数据，按同一列定义生成无错码字（校验位令校验子为 0，整体
  奇偶位令 22-bit 异或为 0），用作各场景的干净输入基准。
- 来源与适用范围：列映射和位序是由 RTL 结构推断的候选合同（`inferred`），并非启动时
  已确认的独立设计资料；计算部分按标准 Hamming SECDED 代数独立实现，不直接复制 RTL
  的表达式。待设计 owner 提供正式码字规范后重新核对并更新依据。
- 正反对照计划：在模型/环境自检中用错误算法（例如忽略整体奇偶、掩码位错位、把校验位
  单错也置数据掩码）和成对控制验证检查会拒绝错误 expected；模型自检通过只证明检查
  路径有区分性，不替代真实 DUT 比较。

## 场景

每个场景均在公开输入端口施加组合刺激，输出在输入稳定后的同一组合拍读取；无时钟沿
握手，检查器在每个刺激的比较点读取 DUT 三个公开输出，并核对应有结果域，完成后结清
该场景全部计划样本，无遗漏或额外响应。

```yaml
kind: verification
dut: DCacheEccDetect
behavior_matrix:
  - id: M-VALID-GATE
    scenario: S-VALID-GATE
    checkpoint: CK-VALID-GATE
    outcome: io_valid=0 时三个输出均为 0，与 io_encoded 无关
    status: planned
  - id: M-NO-ERROR
    scenario: S-NO-ERROR
    checkpoint: CK-NO-ERROR
    outcome: 合法无错码字输出无错（corr=0、uncorr=0、mask=0）
    status: planned
  - id: M-SINGLE-DATA
    scenario: S-SINGLE-DATA
    checkpoint: CK-SINGLE-DATA
    outcome: 数据位单错输出 corr=1、uncorr=0、mask=1<<i
    status: planned
  - id: M-SINGLE-PARITY
    scenario: S-SINGLE-PARITY
    checkpoint: CK-SINGLE-PARITY
    outcome: 校验位或整体奇偶位单错输出 corr=1、uncorr=0、mask=0
    status: planned
  - id: M-DOUBLE-ERROR
    scenario: S-DOUBLE-ERROR
    checkpoint: CK-DOUBLE-ERROR
    outcome: 任意两位错误输出 corr=0、uncorr=1、mask=0
    status: planned
  - id: M-ODD-MAP
    scenario: S-ODD-GENERAL
    checkpoint: CK-ODD-GENERAL
    outcome: 整体奇校验且校验子映射到数据位时 corr=1、uncorr=0、mask 为对应 one-hot
    status: planned
  - id: M-ODD-UNMAP
    scenario: S-ODD-GENERAL
    checkpoint: CK-ODD-GENERAL
    outcome: 整体奇校验且校验子不映射到数据位时 corr=1、uncorr=0、mask=0
    status: planned
  - id: M-EVEN-NONZERO
    scenario: S-EVEN-NONZERO
    checkpoint: CK-EVEN-NONZERO
    outcome: 整体偶校验且校验子非 0 时 corr=0、uncorr=1、mask=0
    status: planned
scenarios:
  - id: S-VALID-GATE
    requirement: FC-VALID-GATE
    stimulus: 测试平台保持 io_valid=0，在 io_encoded 上依次施加无错码字、数据位/校验位单错、双比特错误及固定种子随机 22-bit 值
    expected: io_errorMask=0、io_correctable=0、io_uncorrectable=0；对每组输入组合成立
    oracle: 独立门控规则（io_valid=0 强制全零）与 model.py 的 expected 计算
    completion: 对全部列出的 io_encoded 刺激完成真实 DUT 比较，三个输出均与独立门控结果一致且无遗漏
    status: active
  - id: S-NO-ERROR
    requirement: FC-NO-ERROR
    stimulus: 测试平台置 io_valid=1，在 io_encoded 上施加独立编码器对 16-bit 数据模式（全 0、全 1、0xA5A5、0x5A5A、walking 1/0 及固定种子随机）生成的无错 22-bit 码字
    expected: io_correctable=0、io_uncorrectable=0、io_errorMask=0
    oracle: model.py 独立 SECDED 编码器与零错误判据
    completion: 对全部计划数据模式完成真实 DUT 比较，均判无错并无额外位被置起
    status: active
  - id: S-SINGLE-DATA
    requirement: FC-SINGLE-DATA
    stimulus: 测试平台置 io_valid=1，在若干独立编码的无错码字基础上，按数据位 i=0..15 逐位翻转 io_encoded[i] 后送入
    expected: io_correctable=1、io_uncorrectable=0、io_errorMask[15:0] == 1<<i（逐位对应）
    oracle: model.py 的 SECDED 解码与数据位列/掩码映射
    completion: 覆盖 16 个数据位在计划基准码字上的全部单错样本，逐样本比较掩码位置并结清
    status: active
  - id: S-SINGLE-PARITY
    requirement: FC-SINGLE-PARITY
    stimulus: 测试平台置 io_valid=1，在独立编码的无错码字基础上，按 bit j=16..21（5 个校验位与整体奇偶位）逐位翻转后送入
    expected: io_correctable=1、io_uncorrectable=0、io_errorMask=0
    oracle: model.py 的 SECDED 解码与校验位/整体奇偶位列定义
    completion: 覆盖全部 6 个非数据位的单错样本并逐样本比较，全部结清
    status: active
  - id: S-DOUBLE-ERROR
    requirement: FC-DOUBLE-ERROR
    stimulus: 测试平台置 io_valid=1，对选定的无错基准码字同时翻转任意两个不同位（含数据-数据、数据-校验、校验-校验及涉及整体奇偶位的组合，至少一个基准覆盖全部 231 对），并按固定种子补充其他基准的成对样本
    expected: io_correctable=0、io_uncorrectable=1、io_errorMask=0
    oracle: model.py 独立 SECDED 模型的双比特错误判定
    completion: 选定的 231 对样本及额外抽样逐对完成比较且全部结清；未穷举的其他基准组合在残余中说明抽样策略
    status: active
  - id: S-ODD-GENERAL
    requirement: FC-ODD-PARITY-GENERAL
    stimulus: 测试平台置 io_valid=1，构造整体奇偶为奇的 22-bit 输入，覆盖 32 个 5-bit 校验子值（含 16 个数据位列值、5 个校验位列值、0 及 10 个未映射值）并补充固定种子奇校验随机字
    expected: io_correctable=1、io_uncorrectable=0；校验子为数据位列值 p_i 时 io_errorMask=1<<i，否则 io_errorMask=0
    oracle: model.py 独立 SECDED 奇校验解码与列映射
    completion: 32 个校验子分类及随机样本全部实际比较；映射与未映射结果的 mask 均逐项核对
    status: active
  - id: S-EVEN-NONZERO
    requirement: FC-EVEN-NONZERO-SYNDROME
    stimulus: 测试平台置 io_valid=1，构造整体偶校验且校验子非 0 的 22-bit 输入，覆盖多比特错误模式、未映射校验子及固定种子偶校验随机字
    expected: io_correctable=0、io_uncorrectable=1、io_errorMask=0
    oracle: model.py 独立 SECDED 偶校验非零校验子判据
    completion: 计划校验子类别与随机样本全部实际比较，确认三输出与不可纠结果一致
    status: active
```

## 观察点、禁止副作用与检查器

观察点是每个刺激在输入稳定后的 `io_errorMask[15:0]`、`io_correctable`、
`io_uncorrectable` 公开端口快照；不读取内部信号，不把 `io_encoded` 直接当作期望输出。
检查器使用 Toffee Scoreboard/`ut_check` 将独立 expected 与实测快照逐字段比较，保留
真实 FAIL，不使用常量或第二份 DUT 快照代替预期。禁止副作用：DUT 不得产生额外输出位、
不得改变未在场景中声明的端口值或以 `io_valid` 之外的方式掩盖错误；比较三项输出全字段
以捕获错误分类、掩码错位和状态残留（尽管本 DUT 无状态）。每个 `planned` 单元对应
测试中的 `ut_check` 比较，场景标签与实际采样分开记录；覆盖模型采样真实输入等价类与
已比较的结果域，不以场景标签代替观察。

## 一致性自检与完成条件

测试/覆盖实现中保留可执行一致性自检：核对 `behavior_matrix` 的每个 `id` 对应唯一
scenario/checkpoint、同一 FC 关联、每个 active 场景和 CK 有 planned 行、每个 planned
单元有实际比较入口；新增类别或结果域时同步更新矩阵和自检。自检 PASS 只证明账目一致，
不证明 oracle 或硬件行为正确。

完成条件：

- 所有 active 场景在真实 DUT 上执行，全部 `planned` 单元在各自比较点调用 `ut_check`
  并与独立模型一致；任一计划单元未执行或因首错未走到时保留为未完成/FAIL 证据，不记为
  PASS。
- 功能覆盖计划的类别/结果域/数据位/校验子/双错类别全部命中；原生行/分支/toggle 覆盖
  按 `guide_doc/ut_coverage.md` 审阅并处置缺口。
- 真实 FAIL、ERROR、XFAIL、UNCERTAIN 及未确认规格项按原样保留；未验证范围在交付报告
  中明确标为残余，不将本规格完成当成硬件验收通过。

## 残余与待确认项

- 缺少已确认的独立 `DCacheEccDetect` 设计/验证规格：码字位序、校验子列映射、无错/
  可纠/不可纠判定、校验位与整体奇偶位单错掩码约定、上游 valid/消费合同和三比特及以上
  错误语义均需设计 owner 确认，当前全部 expected 属于 `inferred` 候选合同。
- 纠错后数据与上层错误处理由 `DCacheEccCorrect` 等上层承接，本轮不验证其正确性。
- 双比特及其他大输入空间按代表基准和固定种子抽样，未穷举全部 2^44 种双错组合；
  S-DOUBLE-ERROR 的 231 对与随机补充样本的完成范围在报告中如实记录。
- 若后续实际运行出现与独立模型不一致，先在 `docs/bugs/open/` 记录真实证据与根因，
  不通过放宽断言或改 expected 跟随 RTL 消除差异。
