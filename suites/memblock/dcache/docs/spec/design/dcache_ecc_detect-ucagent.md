
# DCacheEccDetect 设计规格

## 范围与版本

本次验证对象是固定香山基线 `public-9b0eeb0a5` / `DefaultConfig` 下的叶块
`DCacheEccDetect`。登记身份如下：

- 任务工作区：`DCacheEccDetect/inputs/`
- 源基线：xiangshan commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`（见 `DCacheEccDetect/inputs/provenance.json`）
- RTL 主文件：`rtl/dcache_ecc_detect/DCacheEccDetect.sv`
  （SHA-256 `12869ee6797ae24262fb6ae6aac5c9dbd1678a53894d5e03c258a25d07889306`，
  `firtool-1.162.0-param` 生成）
- RTL 文件列表：`rtl/dcache_ecc_detect/filelist.f`
- ToffeeUT 工程：`ut_project/`，测试入口 `ut_project/tests`，环境入口
  `ut_project/env/__init__.py`，DUT 键 `dcacheeccdetect`
- 资料模式：`provided`；本次 `UTProject(action="inspect")` 登记的资料为
  `DCacheEccDetect/inputs/README.md`、参考设计骨架、参考验证骨架和参考测试入口说明。
  参考 `dcache_ecc_detect.md` 的设计/验证正文目前均为 TODO 草稿，尚未给出可确认的
  行为、接口或判据；其内容与本次 RTL 比对留待后续规格阶段。

盘点结果没有报告缺失构建输入；`ut_project/results/input_inventory.json` 保持盘点
原样。参考目录下的其他 DCache 材料只作背景，不作为本 DUT 的已确认合同。

## 接口、参数与合法输入

RTL 顶层只有以下公开端口，无时钟、复位或其他状态端口：

| 端口 | 方向 | 位宽 | 含义（当前依据） |
|---|---|---|---|
| `io_encoded` | 输入 | 22 | 待检测的 22-bit 数据 ECC 编码字 |
| `io_valid` | 输入 | 1 | 输入编码字有效门控 |
| `io_errorMask` | 输出 | 16 | 建议纠正的 16-bit 数据错误位掩码 |
| `io_correctable` | 输出 | 1 | 可纠正错误标志 |
| `io_uncorrectable` | 输出 | 1 | 不可纠正错误标志 |

当前等价类只能由 RTL 端口和公开 RTL 结构推断：编码字低 16 位对应原始数据位
`0..15`，`[20:16]` 为 5 位校验位，`[21]` 为整体奇偶位；解码输出 `io_errorMask`
的 bit i 对应数据位 i。输入合法域按端口压力取全部 22-bit 编码字及两种 `io_valid`
取值；上游实际编码器产生的合法码字与错误注入后的码字关系尚未有独立确认资料。

## 行为与责任边界（当前推断）

`DCacheEccDetect` 是纯组合的数据阵列 ECC 检测叶块。其本层职责是根据 22-bit 编码字
报告无错、可纠正单比特错误（含数据位位置掩码）或不可纠正错误，并由 `io_valid` 门控：
`io_valid=0` 时三个输出均应为 0。RTL 推断的判定规则为：

- 整体奇偶与 5-bit 校验子均为 0：无错误，`io_correctable=0`、`io_uncorrectable=0`、`io_errorMask=0`。
- 整体奇偶为 1：`io_valid=1` 时 `io_correctable=1`、`io_uncorrectable=0`；
  若校验子对应某数据位 `i`，`io_errorMask` 只置 bit i，否则（校验位或整体奇偶位出错）为 0。
- 整体奇偶为 0 且校验子非 0：`io_valid=1` 时 `io_uncorrectable=1`、`io_correctable=0`、`io_errorMask=0`。

本层不负责：ECC 编码器的码字生成、`DCacheEccCorrect` 的纠错回写、伪错误注入寄存器、
缓存阵列控制与上层错误处理。上层如何消费 `io_errorMask`、`io_correctable`、
`io_uncorrectable` 不属于本 DUT 的已证明范围。DUT 无复位、背压、取消、状态保持和
同拍顺序语义；这些项不适用。SEC 码固有的三比特及更高阶错误误判边界是否属于外部
合同要求，当前列为待确认项。

## 依据与待确认问题

本次启动时提供的独立资料中没有已经写实的 `DCacheEccDetect` 设计或验证规格，因此当前
所有行为要求只能从生成 RTL 推断（`basis: inferred`），不能作为已确认 oracle 或硬件
验收签署依据。待设计 owner 或规格负责人补齐并确认以下内容：

1. 22-bit 码字位序、5 位校验子列映射、数据位/校验位/整体奇偶位的定义；
2. 无错、单比特可纠、双比特/多比特不可纠以及奇偶与校验子组合的正式判据；
3. 单比特错误落在校验位或整体奇偶位时 `io_errorMask=0`、`io_correctable=1` 是否是约定行为；
4. 上层对 `DCacheEccDetect` 输出与 `io_valid` 门控、错误注入后的输入域约定；
5. 是否需要覆盖三比特及以上错误模式的预期语义。

在确认前，任何从 RTL 反推的期望都只作为候选 oracle，并保留 `inferred` 记录。

## 主要风险与覆盖目标

主要风险：

- 参考规格为空，独立预期与 RTL 之间可能存在同源风险；需要独立 SECDED 模型而不是照抄 RTL。
- `io_errorMask` 的 16-bit 数据位映射若错位，单比特错误仍可能被误判为校验位错误；
  必须逐数据位核对。
- `io_valid=0` 时的门控与 `io_valid=1` 时的输出必须分别覆盖，避免组合门控遗漏。
- 单个和成对错误之外的组合空间很大，必须按等价类选样，同时保留无法确认的边界。

功能覆盖目标：对当前规格阶段声明的每个 active 场景与检查点，计划功能覆盖 bin 必须全部
命中并由独立模型比较，不能用场景标签代替实际观察。原生行/分支/toggle 覆盖按工程
`runtime_options.ut_native_coverage_thresholds: default` 和 `guide_doc/ut_coverage.md`
审阅；未命中项逐项归因为缺口、可接受残余或不适用，不得删除 bin、降低目标或扩大豁免。

## 退出条件

本次任务区分两种交付结论，分别报告：

- **流程完成（报告交付）**：全部启用的 ToffeeUT 阶段完成并留下有效回执，覆盖原生构建、
  冒烟、场景用例、全量回归、原生/功能覆盖审阅和中文报告；真实 FAIL、ERROR、XFAIL、
  UNCERTAIN 与覆盖缺口按原样保留并归因；未确认规格和尚未验证的范围在报告与残余表
  中单列。此交付允许在诚实披露未完成/未确认范围的情况下成立，不等于硬件通过。
- **硬件验收（必须硬件通过）**：只有在独立确认的设计要求与合法输入合同齐备后，所有
  active 场景和检查点在真实 DUT 上以独立 oracle 比较通过，功能覆盖计划项全部命中，
  原生覆盖缺口均按 `guide_doc/ut_coverage.md` 给出并关闭，且没有阻塞性的未确认要求、
  真实 FAIL 或未偿还证据缺口时，才可声明该约定范围内的硬件通过。

当前因缺少独立确认的 `DCacheEccDetect` 规格，硬件验收结论不能仅凭本轮 RTL 推断给出；
本轮按任务要求先以流程完成与如实披露为目标推进后续阶段。

## 观察精度与责任矩阵

| id | 字段/行为 | 语义宽度 | 实际导出端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-MASK | 单比特数据错误位置掩码 | 16 | `io_errorMask[15:0]` | 纠错器按掩码翻转数据位 | 端口足够，但位序映射待确认 | 设计 owner 确认掩码位序与数据位对应 | DCacheEccDetect 本层 | 仅能检查掩码值，不能在本层观察纠错后数据 |
| OBS-FLAGS | 可纠/不可纠分类 | 各 1 | `io_correctable`、`io_uncorrectable` | 上层错误上报/重试策略 | 端口完整，判据待确认 | 规格确认错误分类合同 | DCacheEccDetect 本层 | 错误分类正确性依赖 SECDED 约定 |
| OBS-VALID | 有效门控 | 1 | `io_valid` 输入 | 上游在有效读取时置 1，否则置 0 | 端口完整 | 上游时序合同确认 | 上层生产者 | 无时钟，组合门控只在采样拍可观察 |
| OBS-CORRECTED | 纠错后数据 | 16 | 无 | 由 `DCacheEccCorrect` 消费 | 不在本层观察范围，承接上层 | 上层纠错器验证 | `DCacheEccCorrect`（本轮未验证） | 不能把掩码正确当成纠错后数据正确 |
| OBS-SYNDROME | 5-bit 校验子中间量 | 5 | 无（内部） | 仅用于产生输出 | 非公开观察点，不单列需求 | 通过输出等价类间接覆盖 | 本层内部 | 不以内部信号替代公开输出比较 |

DUT 无时钟与复位输入：所有输出为组合结果，观察在输入稳定并满足仿真传播后的同一组合
拍进行；不存在跨拍状态保持、复位清除或背压要求。缺省观察为三个公开输出端口，不引入
内部信号。

## 结构化设计要求

以下 `kind: design` 块逐条列出当前从 RTL 推断的行为要求；`basis: inferred` 表示缺少独立
确认资料，`next_action` 记录需要补充的确认动作。行为分组与检查点在后续独立阶段补齐。

功能点语义约定：三个错误结果在任一输入下互斥，{io_correctable, io_uncorrectable}
不可同时为 1；io_valid=0 时三者同时为 0。io_errorMask 仅在 io_correctable=1 且校验子
对应数据位时 one-hot，其余情况为 0。要求均针对单次组合输入求值，DUT 不修改内部或
外部状态、不产生额外副作用；相同输入重复求值必须得到相同输出（无状态纯函数）。
单位与身份：io_encoded 是单个 22-bit 码字，不是多拍事务或缓存行；不存在排队、背压、
取消、复位、异常优先级或同拍顺序；唯一时间关系是组合传播，输入稳定后同拍输出成立。

```yaml
kind: design
dut: DCacheEccDetect
behavior_groups:
  - id: FG-VALID
    behavior: io_valid 作为组合输出门控，无效输入时三个输出全部清零
    source: rtl/dcache_ecc_detect/DCacheEccDetect.sv#L31-L41
    responsibility: 本层 DCacheEccDetect 的组合门控；上游有效时序由上层生产者负责
    requirements: [FC-VALID-GATE]
  - id: FG-CLEAN
    behavior: 合法无错 SECDED 码字的零错误输出
    source: rtl/dcache_ecc_detect/DCacheEccDetect.sv#L23-L41
    responsibility: 本层 DCacheEccDetect 对整体偶校验且校验子为 0 的码字判无错；上游生成合法码字的行为不在本层
    requirements: [FC-NO-ERROR]
  - id: FG-CORRECTABLE
    behavior: 整体奇校验输入分类为可纠正，并在数据位单错时输出对应 16-bit errorMask
    source: rtl/dcache_ecc_detect/DCacheEccDetect.sv#L10-L41
    responsibility: 本层 DCacheEccDetect 报告可纠正标志与数据位掩码；实际数据纠错回写由上层 DCacheEccCorrect 负责
    requirements: [FC-SINGLE-DATA, FC-SINGLE-PARITY, FC-ODD-PARITY-GENERAL]
  - id: FG-UNCORRECTABLE
    behavior: 整体偶校验且校验子非 0 的输入分类为不可纠正并屏蔽掩码
    source: rtl/dcache_ecc_detect/DCacheEccDetect.sv#L23-L41
    responsibility: 本层 DCacheEccDetect 报告不可纠正标志并保持 io_errorMask 为 0；上层错误处理策略不在本层
    requirements: [FC-DOUBLE-ERROR, FC-EVEN-NONZERO-SYNDROME]
requirements:
  - id: FC-VALID-GATE
    statement: io_valid=0 时 io_errorMask、io_correctable、io_uncorrectable 均为 0，与 io_encoded 内容无关
    precondition: io_valid=0，io_encoded 为任意 22-bit 值
    observation: 在同一组合输入下读取 io_errorMask[15:0]、io_correctable、io_uncorrectable
    timing: 组合输出，输入稳定后同拍成立，不依赖时钟或复位
    source: rtl/dcache_ecc_detect/DCacheEccDetect.sv#L31-L41
    basis: inferred
    next_action: 向设计 owner 确认 io_valid 门控语义及是否存在上游有效时序约定
  - id: FC-NO-ERROR
    statement: io_valid=1 且输入为合法 SECDED 码字（整体奇偶为偶且 5-bit 校验子为 0）时三个输出均为 0
    precondition: io_valid=1；io_encoded 为上游编码器产生的无错 22-bit 码字
    observation: 读取 io_errorMask、io_correctable、io_uncorrectable 均为 0
    timing: 组合输出，输入稳定后同拍成立
    source: rtl/dcache_ecc_detect/DCacheEccDetect.sv#L23-L41
    basis: inferred
    next_action: 需要独立编码器/码字规范确认合法码字集合与零错误判据
  - id: FC-SINGLE-DATA
    statement: io_valid=1 且合法码字的数据位 i（i=0..15）发生单比特翻转时，io_correctable=1、io_uncorrectable=0、io_errorMask 仅置 bit i
    precondition: io_valid=1；输入相对某合法码字仅 bit i（0<=i<=15）不同
    observation: 读取 io_correctable、io_uncorrectable 与 io_errorMask[15:0] 的 one-hot 位置
    timing: 组合输出，输入稳定后同拍成立
    source: rtl/dcache_ecc_detect/DCacheEccDetect.sv#L10-L41
    basis: inferred
    next_action: 向设计 owner 确认 16-bit 数据位到校验子列与掩码位序的映射
  - id: FC-SINGLE-PARITY
    statement: io_valid=1 且合法码字的校验位 [20:16] 或整体奇偶位 [21] 发生单比特翻转时，io_correctable=1、io_uncorrectable=0、io_errorMask=0
    precondition: io_valid=1；输入相对某合法码字仅 bit 16..21 中一位不同
    observation: 读取 io_correctable、io_uncorrectable 与 16-bit io_errorMask 全 0
    timing: 组合输出，输入稳定后同拍成立
    source: rtl/dcache_ecc_detect/DCacheEccDetect.sv#L15-L41
    basis: inferred
    next_action: 确认校验位/整体奇偶位单错时掩码为 0 且仍报可纠是否为约定行为
  - id: FC-DOUBLE-ERROR
    statement: io_valid=1 且合法码字任意两个不同位同时翻转时，io_uncorrectable=1、io_correctable=0、io_errorMask=0
    precondition: io_valid=1；输入相对某合法码字恰有两位不同
    observation: 读取 io_uncorrectable=1、io_correctable=0、io_errorMask=0
    timing: 组合输出，输入稳定后同拍成立
    source: rtl/dcache_ecc_detect/DCacheEccDetect.sv#L23-L41
    basis: inferred
    next_action: 确认双比特错误的必测组合集合及不可纠正分类合同
  - id: FC-ODD-PARITY-GENERAL
    statement: io_valid=1 且 22-bit 输入整体奇偶为奇时，io_correctable=1、io_uncorrectable=0；仅当 5-bit 校验子等于某数据位列值时 io_errorMask 对应位为 1，否则 io_errorMask=0
    precondition: io_valid=1；任意 22-bit 输入且其整体奇偶位为奇
    observation: 读取 io_correctable、io_uncorrectable 及 io_errorMask 的 one-hot 或全零结果
    timing: 组合输出，输入稳定后同拍成立
    source: rtl/dcache_ecc_detect/DCacheEccDetect.sv#L10-L41
    basis: inferred
    next_action: 设计 owner 确认任意 22-bit 输入的完整分类语义及无效校验子值时的输出
  - id: FC-EVEN-NONZERO-SYNDROME
    statement: io_valid=1、整体奇偶为偶且 5-bit 校验子非 0 时，io_uncorrectable=1、io_correctable=0、io_errorMask=0
    precondition: io_valid=1；任意 22-bit 输入且整体奇偶为偶、校验子非 0
    observation: 读取 io_uncorrectable=1、io_correctable=0、io_errorMask=0
    timing: 组合输出，输入稳定后同拍成立
    source: rtl/dcache_ecc_detect/DCacheEccDetect.sv#L23-L41
    basis: inferred
    next_action: 设计 owner 确认偶校验非零校验子的不可纠正分类语义
checkpoints:
  - id: CK-VALID-GATE
    requirement: FC-VALID-GATE
    stimulus: 保持 io_valid=0，对 io_encoded 施加无错码字、数据位单错、校验位单错、双比特及任意随机 22-bit 值
    observation: 输入稳定后的同一组合拍读取 io_errorMask[15:0]、io_correctable、io_uncorrectable
    comparison: 与独立门控判据比较，三个输出必须全为 0；与 io_encoded 取值无关
  - id: CK-NO-ERROR
    requirement: FC-NO-ERROR
    stimulus: 用独立 SECDED 编码器生成多种 16-bit 数据（含全 0、全 1、walking、随机）的无错 22-bit 码字，置 io_valid=1
    observation: 组合输入稳定后同拍读取三个输出
    comparison: 与独立编码器/零错误判据比较，要求 io_correctable=0、io_uncorrectable=0、io_errorMask=0
  - id: CK-SINGLE-DATA
    requirement: FC-SINGLE-DATA
    stimulus: 对独立编码得到的无错码字，逐位翻转低 16 位数据位 i（i=0..15），置 io_valid=1
    observation: 组合输入稳定后同拍读取 io_errorMask、io_correctable、io_uncorrectable
    comparison: 与独立 SECDED 模型比较，要求 io_correctable=1、io_uncorrectable=0、io_errorMask == (1<<i)，逐位核对 16 个数据位
  - id: CK-SINGLE-PARITY
    requirement: FC-SINGLE-PARITY
    stimulus: 对独立编码得到的无错码字，逐位翻转 bit 16..21（5 个校验位与 1 个整体奇偶位），置 io_valid=1
    observation: 组合输入稳定后同拍读取三个输出
    comparison: 与独立 SECDED 模型比较，要求 io_correctable=1、io_uncorrectable=0、io_errorMask=0，逐位核对 6 个非数据位
  - id: CK-DOUBLE-ERROR
    requirement: FC-DOUBLE-ERROR
    stimulus: 对无错码字的任意两个不同位同时翻转（覆盖数据-数据、数据-校验、校验-校验、含整体奇偶位等 231 对），置 io_valid=1
    observation: 组合输入稳定后同拍读取三个输出
    comparison: 与独立 SECDED 模型比较，每对均要求 io_uncorrectable=1、io_correctable=0、io_errorMask=0，并结清所有计划对
  - id: CK-ODD-GENERAL
    requirement: FC-ODD-PARITY-GENERAL
    stimulus: 置 io_valid=1，构造整体奇偶为奇的任意 22-bit 输入，覆盖全部 16 个数据位校验子、5 个校验位列值、0 及未映射校验子值
    observation: 组合输入稳定后同拍读取 io_correctable、io_uncorrectable、io_errorMask
    comparison: 与独立 SECDED 模型比较，要求 io_correctable=1、io_uncorrectable=0；校验子为数据位列时掩码对应一位，否则掩码为 0
  - id: CK-EVEN-NONZERO
    requirement: FC-EVEN-NONZERO-SYNDROME
    stimulus: 置 io_valid=1，构造整体奇偶为偶且校验子非 0 的 22-bit 输入，覆盖多比特错误与未映射校验子
    observation: 组合输入稳定后同拍读取三个输出
    comparison: 与独立 SECDED 模型比较，要求 io_uncorrectable=1、io_correctable=0、io_errorMask=0
```

## 规格复核记录

复核范围：`ut_project/results/input_inventory.json` 登记的 4 份原文、来源逐行映射
`docs/spec/verification/DCacheEccDetect-line-map.md`，以及本文档的 4 个 FG、7 条 FC 与
7 个 CK。逐项核对结果如下：

- 原文核对：4 份原文都是版本、流程说明或 TODO 骨架，没有给出本 DUT 的具体行为承诺；
  来源映射将全部非空物理行标为 IGNORE 并写明理由，未发现被漏掉的独立条款。所有要求的
  依据保持 `inferred`（来自生成 RTL），未把骨架或 RTL 本身冒充 confirmed 依据。
- 一致性与引用：FG-VALID → FC-VALID-GATE → CK-VALID-GATE；FG-CLEAN → FC-NO-ERROR →
  CK-NO-ERROR；FG-CORRECTABLE → FC-SINGLE-DATA → CK-SINGLE-DATA、FC-SINGLE-PARITY →
  CK-SINGLE-PARITY、FC-ODD-PARITY-GENERAL → CK-ODD-GENERAL；FG-UNCORRECTABLE →
  FC-DOUBLE-ERROR → CK-DOUBLE-ERROR、FC-EVEN-NONZERO-SYNDROME → CK-EVEN-NONZERO。
  每条 FC 只归属一个 FG，每条 FC 至少有一个 CK，且 CK 的刺激、观察和比较与对应要求
  一致。
- 实际修正：前序阶段已补齐 requirements/checkpoints；本次复核未发现需要改链的内容，
  未改动逐行映射。原文没有逐行确认条款，故不补造 confirmed 映射。
- 待确认项：码字位序与校验子/数据位映射、无错/可纠/不可纠判定合同、校验位与整体奇偶位
  单错的掩码约定、上游 valid 与消费接口约定、三比特及以上错误语义，均缺少独立资料；
  后续场景和 oracle 必须保留该残余，不能据此宣称硬件验收通过。
