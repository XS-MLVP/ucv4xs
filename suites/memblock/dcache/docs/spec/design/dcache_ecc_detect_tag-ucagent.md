
# DCacheEccDetect_160 设计规格

## 本次 DUT 与版本

| 项目 | 值 | 来源 |
| --- | --- | --- |
| DUT | DCacheEccDetect_160 | `DCacheEccDetect_160/inputs/README.md` |
| RTL 文件 | `rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv` | `results/input_inventory.json` |
| RTL SHA-256 | `a52f134a2c9ed55e352da57814963c36ad0d59140a4e98fc3c58342a3aeb03a8` | `results/input_inventory.json`、`inputs/provenance.json` |
| 基线 | `public-9b0eeb0a5`（香山 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`） | `DCacheEccDetect_160/inputs/README.md` |
| 配置 | `DefaultConfig` | `DCacheEccDetect_160/inputs/README.md`、`inputs/验证提示词.txt` |
| 工具链基线 | ucv4xs `e0673139cceded3643681e494429cb816cab0918` | `DCacheEccDetect_160/inputs/README.md` |
| 仿真器 | Verilator（登记配方） | `runtime_config.json`、`UTProject(action="inspect")` |
| 构建配方 | `source_file=rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv`，`top=DCacheEccDetect_160`，`include_dirs=["DCacheEccDetect_160/inputs/rtl"]`，`jobs=2`，`build_timeout=7200` | `runtime_config.json` |

模块声明没有 RTL 参数，位宽为固定常量：输入 `io_encoded` 43 bit、`io_valid` 1 bit；输出
`io_errorMask` 36 bit、`io_correctable` 1 bit、`io_uncorrectable` 1 bit。工作空间未登记
任何外部 `outside_review_files`，本次构建输入仅上述 RTL 源文件。

## 资料盘点与依据状态

本次 `document_mode=provided`，登记的四份资料如下：

| 资料 | 实际内容 | 能否作为行为依据 |
| --- | --- | --- |
| `DCacheEccDetect_160/inputs/README.md` | 基线、工具链版本和 RTL 来源说明 | 仅能确认 DUT 身份、基线和版本，不定义 ECC 解码行为 |
| `docs/spec/design/dcache_ecc_detect_tag.md` | 状态为草稿，职责、接口、行为全部为 `TODO` | 不能；缺少行为合同 |
| `docs/spec/verification/dcache_ecc_detect_tag.md` | 状态为草稿，范围与完成条件为 `TODO` | 不能；缺少验证判据 |
| `DCacheEccDetect_160/inputs/reference/testbenches/dcache_ecc_detect_tag/README.md` | DUT 键 `dcache_ecc_detect_tag`、RTL top `DCacheEccDetect_160`、Python 导出名 `DCacheEccDetectTagDut` 映射与旧工作入口 | 仅能确认名称映射；旧入口与 PASS 不作为本轮证据 |

结论：启动时提供的独立资料没有给出任何 ECC 编码/解码、错误掩码位映射或结果分类条款。因此，
凡由实现推导的行为（编码位布局、综合校验子生成、`correctable`/`uncorrectable` 分类、36 bit
`errorMask` 的位映射、`io_valid` 门控）在后续规格中只能标为 `inferred`（来源为 RTL，并保留
`next_action`），关键判据未定的边界标为 `open`。只有 DUT 身份、基线和资料清单类事实可用
`confirmed`。

待补齐资料：香山 `DCacheEccDetect`/ECC 编码器（`ECCEncoder` 类）的设计合同或独立算法文档，
说明 43 bit 编码字中各字段位置、综合校验位定义、36 bit 数据位到编码位置的对应关系、单错/
双错/校验位错与零校验子的预期分类，以及 `io_valid=0` 时输出的承诺。取得并经操作者登记后
重新盘点再确认。

## 接口与可观察性

| 端口 | 方向 | 位宽 | 语义（初步，RTL 推断） |
| --- | --- | --- | --- |
| `io_encoded` | 输入 | 43 | 待检的 ECC 编码字 |
| `io_valid` | 输入 | 1 | 本次输入是否有效 |
| `io_errorMask` | 输出 | 36 | 可纠正错误对应的 36 bit 数据位错误掩码 |
| `io_correctable` | 输出 | 1 | 有效输入被判为可纠正错误 |
| `io_uncorrectable` | 输出 | 1 | 有效输入被判为不可纠正错误 |

模块为纯组合逻辑，无时钟、无复位、无内部状态。所有输出均可从真实端口在激励稳定后观察；
没有需要借助内部信号才能观察的承诺。上游负责产生合法编码字，下游负责读取标志与掩码；
本 DUT 不执行数据写回或纠错动作。

## 责任边界

本层责任：对 43 bit 编码字做组合式 SECDED 错误检测与分类，输出 `correctable`、
`uncorrectable` 与 36 bit 数据位 `errorMask`，并受 `io_valid` 门控。

不属于本层：ECC 编码器实现、编码字合法性生成、真正翻转存储数据、缓存访问控制、错误注入
策略、上层对 `correctable`/`uncorrectable` 的中断或记录处理。上游编码器和下游消费者行为
不由本 DUT 证明。

合法输入域：RTL 端口对任意 43 bit `io_encoded` 与 `io_valid` 都有定义。无错输入应来自对应
编码器的合法码字；单错/双错场景由对合法码字翻转 1/2 个 bit 构造。编码器未提供时，"合法
码字"集合只能由独立 Hamming/SECDED 算法或 RTL 推断构造，须在后续规格注明适用范围。

## 观察精度与责任交接

本 DUT 的全部输出均为导出端口，无内部状态、无内部宽于端口的字段需要裁剪或借用内部信号：

| 字段/行为 | 语义宽度 | 观察端口 | 消费者需要 | 判断 |
| --- | --- | --- | --- | --- |
| 错误掩码 | 36 bit（每数据位一位） | `io_errorMask[35:0]` | 下游按位选择纠错数据位 | 可完整观察，无需内部探针 |
| 可纠正标志 | 1 bit | `io_correctable` | 下游纠错/告警控制 | 可完整观察 |
| 不可纠正标志 | 1 bit | `io_uncorrectable` | 下游异常/告警控制 | 可完整观察 |
| 编码输入 | 43 bit | `io_encoded[42:0]` | 由上游编码器产生 | 输入端口完整；编码器不在本层 |

上游编码器行为不由本 DUT 证明；下游如何使用掩码和标志也不由本 DUT 证明。当前没有因端口
裁剪而缺失的观察字段。

## 初步行为概览（RTL 推断，待确认）

从 RTL 观察到的候选结构（仅为实现推断，非独立合同）：43 bit 编码字中，`io_encoded[35:0]`
为 36 个数据位（位 j 对应数据位 j）；`io_encoded[41:36]` 为 6 个 Hamming 校验位，对应校验矩阵
列值 1、2、4、8、16、32；`io_encoded[42]` 为整体奇偶位（不进入 6 bit 综合校验子）。由 6 个
掩码奇偶式得到 6 bit 综合校验子 `syn`；对全部 43 bit 求整体奇偶 `parity = ^io_encoded`。

候选分类为：`io_valid=1` 且 `parity=1`（整体奇校验）→ `correctable=1`；`io_valid=1`、`parity=0`
且 `syn!=0` → `uncorrectable=1`；`io_valid=1`、`parity=0` 且 `syn=0` → 两个标志均为 0（无错）。
`correctable=1` 时，`errorMask` 把 `syn` 的独热值映射到 36 个数据位：数据位 j（0..35）对应
校验子值 `p(j)`（3..42 中去除 4、8、16、32 的递增序列），`errorMask[j]=1` 当且仅当
`syn=p(j)`；`syn` 为 0、校验位列（1/2/4/8/16/32）或大于 42 时 `errorMask=0`。否则
`errorMask=0`。`io_valid=0` 时三个输出均被门控为 0。以上逐条要求及依据状态见下方
`kind: design` 块中的 `requirements`。

## 功能分组与责任边界

| 行为组 | 语义与包含要求 | 来源与依据 | 本层责任 | 观察点/禁止副作用 | 上游承接 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| FG-NOERROR | 无错码字分类：`ECC-NOERR` | RTL 推断，独立合同待确认 | 合法无错码字时应两标志与掩码为 0 | 三输出端口；不产生虚假纠错/告警 | 编码器负责产生合法码字 | inferred |
| FG-SEC | 单 bit 错误分类与数据掩码：`ECC-SEC-DATA`、`ECC-SEC-CHECK`、`ECC-SEC-OVERALL` | RTL 推断，独立合同待确认 | 单 bit 翻转时 `correctable=1` 且仅数据位错时置对应掩码 | `correctable`、`uncorrectable`、`errorMask[35:0]`；不将单错报为不可纠正 | 下游负责按掩码纠错 | inferred |
| FG-DED | 双 bit 错误检测：`ECC-DED` | RTL 推断，独立合同待确认 | 任意两 bit 翻转时报 `uncorrectable=1` 且无掩码 | `correctable`、`uncorrectable`、`errorMask`；不将双错报为可纠正 | 下游负责异常告警 | inferred |
| FG-VALID | 输入有效性门控：`ECC-VALID-GATE` | RTL 推断，独立合同待确认 | `valid=0` 时三输出为 0，屏蔽无意义输入 | 三输出端口；不泄漏非零分类 | 上游负责只在有效周期使用标志 | inferred |
| FG-MULTIBIT | SECDED 范围外多重错误处置：`ECC-MULTIBIT` | 待负责人确认，当前仅 RTL 推断 | 仅登记待确认，不宣称已定义 | 三输出端口；不把多重错误当作已承诺行为 | 设计负责人/系统安全合同承接 | open |

每个要求只归入一个功能组；上游编码器与下游消费者行为不在本 DUT 功能组内。

## 检查点设计

| 检查点 | 关联要求 | 合法刺激 | 观察字段与有效相位 | 独立比较规则 | 完成义务 |
| --- | --- | --- | --- | --- | --- |
| CK-NOERR | ECC-NOERR | `io_valid=1`，按独立 SECDED 编码算法生成多个合法无错码字（全 0、全 1、单 bit 数据、交替位模式、随机数据） | 输入稳定后的组合输出 `io_correctable`、`io_uncorrectable`、`io_errorMask[35:0]` | 与独立编码/解码模型的 (0,0,0) 逐字段比较；不得出现非零标志或掩码 | 每个合法码字至少完成一次真实比较；纯组合无在途事务 |
| CK-SEC-DATA | ECC-SEC-DATA | `io_valid=1`，对合法码字逐一翻转 36 个数据位 j（0..35，覆盖多个数据背景） | 同拍采样三输出，特别核对 36 bit 掩码全字段 | 独立模型 expected `correctable=1`、`uncorrectable=0`、`errorMask == (1 << j)`；逐位比较，禁止错位或多位置位 | 36 个数据位位置全部被激励并比较；每位置至少一次 |
| CK-SEC-CHECK | ECC-SEC-CHECK | `io_valid=1`，对合法码字分别翻转 `io_encoded[36..41]` 的单个校验位 | 同拍采样三输出 | 独立模型 expected `correctable=1`、`uncorrectable=0`、`errorMask=0` | 6 个 Hamming 校验位全部被激励并比较 |
| CK-SEC-OVERALL | ECC-SEC-OVERALL | `io_valid=1`，对合法码字翻转整体校验位 `io_encoded[42]` | 同拍采样三输出 | 独立模型按整体奇校验、综合校验子为零预期 `correctable=1`、`uncorrectable=0`、`errorMask=0` | bit42 翻转至少一次比较 |
| CK-DED | ECC-DED | `io_valid=1`，对合法码字翻转任意两个不同 bit（覆盖数据-数据、数据-校验、校验-校验及含 bit42 组合，尽量覆盖全部 43 选 2 组合或受控子集并记录范围） | 同拍采样三输出 | 独立模型 expected `uncorrectable=1`、`correctable=0`、`errorMask=0`；禁止误报可纠正或置掩码 | 计划覆盖的两 bit 组合全部比较并记录分母 |
| CK-VALID-GATE | ECC-VALID-GATE | `io_valid=0`，`io_encoded` 取合法码字、单错、双错与任意随机值 | 同拍采样三输出 | 独立模型 expected 三输出全 0，与 encoded 无关 | 每种 encoded 类别至少一次 valid=0 比较 |
| CK-MULTIBIT | ECC-MULTIBIT | 待合同确认后设计（≥3 bit 翻转与任意非合法码字） | 三输出端口 | 判据未定；当前仅为 RTL 推断，不能作为已确认通过依据 | 保持未决；关闭需设计负责人确认承诺并补成对实验 |

所有检查点均只观察导出端口，与独立模型的比较在同一组合激励稳定后进行；没有时钟/复位、
无跨拍在途响应，因此完成义务为“对列出的合法刺激集合逐项比较并核对无额外响应”，不等同于
已经运行。

## 规格复核记录

- 核对范围：四份登记原文（`inputs/README.md`、reference design/verification 草稿、旧 testbench
  README）与逐行映射、5 个行为组（FG）、7 条 requirements、7 个 checkpoints。
- 一致性核对：7 条要求各自只归入一个 FG（FG-NOERROR 1 条、FG-SEC 3 条、FG-DED 1 条、
  FG-VALID 1 条、FG-MULTIBIT 1 条）；每条要求都有同名关联的检查点，全部检查点引用的要求
  均存在；分组表、要求定义与检查点描述的位宽、极性、位运算语义一致，无错链。
- 原文核对结论：四份原文均为版本/导航/草稿 TODO，逐行映射已全部标为 IGNORE 并给出理由；
  原文不含可判定的 ECC 行为承诺，故不能把任何功能要求升级为 `confirmed`，功能要求保持
  `inferred`（仅 RTL 推断）或 `open`。
- 实际修正：阶段3.2 将单 bit 校验位错误拆分为 `ECC-SEC-CHECK`（6 个 Hamming 校验位）与
  `ECC-SEC-OVERALL`（整体校验位），并同步更新 FG-SEC 引用；行映射复核未发现原文行为遗漏。
- 待确认项与残余：多重错误承诺（`ECC-MULTIBIT`）；全部 `inferred` 要求的独立合同（编码位
  布局、36 数据位到掩码位序、校验位位置、`io_valid` 门控语义）；缺设计负责人
  ECCEncoder/Decoder 独立文档。`IGNORE` 行映射不构成功能通过依据。

## 主要风险

1. 缺少独立行为规格：编码位布局、校验矩阵与 36 bit `errorMask` 的位序只能从 RTL 推断，若
   推断与设计意图不符，可能把实现错误当成正确预期。
2. 分类边界：校验子为零但整体奇偶为奇的输入会被判为可纠正且掩码为零；单 bit 落在校验位
   位置时 `correctable=1` 但 `errorMask=0`。这些是否为预期承诺缺少独立依据。
3. 多重错误：3 bit 及以上奇数错可能落入 `correctable`，偶数字重错误可能有非零校验子也可能
   校验子为零，需按合同明确本层只承诺单错纠正/双错报告。
4. 掩码映射完整性：综合校验子索引到 36 bit 位置的映射存在未选中的索引；超出映射范围的
   校验子或映射空洞处的行为与位序需要独立核对。
5. `io_valid` 门控：`io_valid=0` 时三个输出是否必须为零、是否允许组合毛刺，需要合同确认。

上述风险在后续阶段转为明确需求/检查点/待确认项；当前不预先声称任何行为已经验证。

## 覆盖目标与退出条件

覆盖目标：

- 功能覆盖：按验证规格的行为矩阵与场景实现正式覆盖组，默认目标为 100%，不得删除 bin、
  降低 `goal` 或扩大豁免来取得绿色结果；未命中需区分缺要求、缺用例、缺观察或不适用。
- 原生覆盖：当前 `ut_native_coverage_thresholds=default`，目标为行覆盖 99%、分支覆盖 99%、
  翻转覆盖 90%；未命中点逐项给出 `justified`（有独立依据）或 `gap`，`optional` 仅用于有
  项目依据的非必验项。真实缺口、未确认项和 `gap` 保留为残余。
- 所有 `planned` 行为矩阵单元须在真实原生 DUT 上通过 `ut_check` 比较；覆盖命中不替代比较。

退出条件区分两种交付：

1. **报告交付（流程完成）**：完成阶段要求的输入、规格、环境、构建、冒烟、场景、全量回归、
   覆盖审阅和中文报告；所有真实 PASS/FAIL/ERROR/XFAIL/UNCERTAIN 与覆盖缺口按原样保留并
   可追溯到 run 回执、精确 nodeid、构建与种子；问题有归因或明确残余；待确认项单列。流程
   完成不等于硬件通过。
2. **硬件验收通过**：在报告交付基础上，全部必验要求具有独立依据（`confirmed`）、每条
   `active` 场景已在真实 DUT 执行并比较通过、功能覆盖达标且无非法采集、原生覆盖满足默认
   阈值或缺口均为有依据的非必验项、无未关闭的设计 FAIL 或未偿还事务义务。`inferred`/`open`
   要求、未确认边界、任何 `FAIL` 或未覆盖必验项都使硬件验收保持未通过/INCOMPLETE。

本次独立行为资料缺失，因此若操作者未补齐规格，预计只能完成报告交付；硬件验收将因
`inferred`/`open` 行为依据与待确认项保持未完成，不将 RTL 推断结果冒充已确认硬件通过。

```yaml
kind: design
dut: DCacheEccDetect_160
behavior_groups:
  - id: FG-NOERROR
    behavior: 合法无错码字的无错分类
    source: rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv#L10-L45（RTL 推断，独立合同待确认）
    responsibility: 本层 DCacheEccDetect_160 组合解码；上游编码器产生合法码字不在本层
    requirements: [ECC-NOERR]
  - id: FG-SEC
    behavior: 单 bit 错误的可纠正分类与数据位错误掩码
    source: rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv#L10-L44（RTL 推断，独立合同待确认）
    responsibility: 本层 DCacheEccDetect_160 分类与掩码生成；下游实际纠错不在本层
    requirements: [ECC-SEC-DATA, ECC-SEC-CHECK, ECC-SEC-OVERALL]
  - id: FG-DED
    behavior: 双 bit 错误的不可纠正检测
    source: rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv#L25-L45（RTL 推断，独立合同待确认）
    responsibility: 本层 DCacheEccDetect_160 检测双错；下游异常处理不在本层
    requirements: [ECC-DED]
  - id: FG-VALID
    behavior: 输入有效信号对三个输出的门控
    source: rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv#L34-L45（RTL 推断，独立合同待确认）
    responsibility: 本层 DCacheEccDetect_160 输入门控；上游负责有效周期
    requirements: [ECC-VALID-GATE]
  - id: FG-MULTIBIT
    behavior: 超出 SECDED 保证范围的多重错误处置（待确认）
    source: pending-owner-confirmation；当前仅有 rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv#L10-L45
    responsibility: 本层仅登记待确认项；系统安全合同由设计负责人承接
    requirements: [ECC-MULTIBIT]
requirements:
  - id: ECC-NOERR
    statement: io_valid=1 且输入为合法编码字（43 bit 整体偶校验且 6 bit 综合校验子为零）时，io_correctable=0、io_uncorrectable=0、io_errorMask=0，报告无错。
    precondition: io_valid=1；io_encoded 为按推断的 SECDED 编码规则生成的无错码字（36 数据位 + 6 Hamming 校验位 + 1 整体校验位）
    observation: 组合逻辑稳定后采样输出端口 io_correctable、io_uncorrectable 与 io_errorMask[35:0]
    timing: 纯组合逻辑，无时钟与复位；输入稳定后输出在同一仿真时间步有效
    source: rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv#L10-L45（仅 RTL 推断）
    basis: inferred
    next_action: 向设计负责人确认无错码字定义与无错时两标志为 0 的合同；取得 ECC 编码/解码独立文档后复核
  - id: ECC-SEC-DATA
    statement: io_valid=1 且合法编码字的 36 个数据位（io_encoded[35:0]）中恰有一位 j 翻转时，io_correctable=1、io_uncorrectable=0，io_errorMask 仅在位 j 置 1（errorMask[j] 对应数据位 j，j∈[0,35]），其余位为 0。
    precondition: io_valid=1；输入为合法码字翻转单个数据位 j
    observation: 组合稳定后采样 io_correctable、io_uncorrectable 与 36 bit io_errorMask 全部位
    timing: 纯组合逻辑，无时钟与复位
    source: rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv#L10-L44（仅 RTL 推断）
    basis: inferred
    next_action: 向设计负责人确认数据位到校验子/掩码的位序映射；独立编码器合同到位后改为 confirmed
  - id: ECC-SEC-CHECK
    statement: io_valid=1 且单个 bit 翻转落在 6 个 Hamming 校验位 io_encoded[41:36] 之一时，io_correctable=1、io_uncorrectable=0、io_errorMask=0；综合校验子等于该位对应的 1/2/4/8/16/32，不置任何数据位掩码。
    precondition: io_valid=1；输入为合法码字翻转 io_encoded[36..41] 中的单个 bit
    observation: 组合稳定后采样 io_correctable、io_uncorrectable 与 io_errorMask[35:0]
    timing: 纯组合逻辑，无时钟与复位
    source: rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv#L10-L44（仅 RTL 推断）
    basis: inferred
    next_action: 向设计负责人确认校验位错误不置数据掩码及校验位位置映射
  - id: ECC-SEC-OVERALL
    statement: io_valid=1 且单个 bit 翻转落在整体校验位 io_encoded[42] 时，io_correctable=1、io_uncorrectable=0、io_errorMask=0；综合校验子仍为零，整体校验变为奇。
    precondition: io_valid=1；输入为合法码字翻转 bit 42
    observation: 组合稳定后采样 io_correctable、io_uncorrectable 与 io_errorMask[35:0]
    timing: 纯组合逻辑，无时钟与复位
    source: rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv#L10-L44（仅 RTL 推断）
    basis: inferred
    next_action: 向设计负责人确认整体校验位位置及“零校验子整体奇校验判可纠正且掩码为零”的承诺
  - id: ECC-DED
    statement: io_valid=1 且合法编码字恰有两个不同 bit 翻转（任意数据位/校验位组合）时，io_uncorrectable=1、io_correctable=0、io_errorMask=0。
    precondition: io_valid=1；输入为合法码字翻转任意两个不同 bit
    observation: 组合稳定后采样 io_correctable、io_uncorrectable 与 io_errorMask[35:0]
    timing: 纯组合逻辑，无时钟与复位
    source: rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv#L25-L45（仅 RTL 推断）
    basis: inferred
    next_action: 向设计负责人确认双错检测承诺及任意两 bit 翻转均报不可纠正的合同
  - id: ECC-VALID-GATE
    statement: io_valid=0 时，无论 io_encoded 取何值（合法码字、单错或多错码字），io_correctable=0、io_uncorrectable=0、io_errorMask=0。
    precondition: io_valid=0；io_encoded 为任意 43 bit 值
    observation: 组合稳定后采样三个输出端口
    timing: 纯组合逻辑，无时钟与复位
    source: rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv#L34-L45（仅 RTL 推断）
    basis: inferred
    next_action: 向设计负责人确认 io_valid=0 时输出是否强制为 0 及是否允许无关值
  - id: ECC-MULTIBIT
    statement: 超过 SECDED 保证范围（3 bit 及以上翻转或任意非合法码字）的分类承诺未定义；RTL 推断规则为按整体奇偶与综合校验子统一分类（整体奇校验→correctable，整体偶且校验子非零→uncorrectable，其余无错，errorMask 仅在可纠正且校验子对应数据位时置位）。
    precondition: io_valid=1；非合法码字且不在单错/双错范围内的输入
    observation: 组合稳定后采样 io_correctable、io_uncorrectable 与 io_errorMask[35:0]
    timing: 纯组合逻辑，无时钟与复位
    source: pending-owner-confirmation；当前仅有 rtl/dcache_ecc_detect_tag/DCacheEccDetect_160.sv#L10-L45
    basis: open
    next_action: 向设计负责人确认本层对多重错误的承诺；若合同仅要求单错纠正/双错检测，则本项作为范围外残余保留，不用于宣称硬件通过
checkpoints:
  - id: CK-NOERR
    requirement: ECC-NOERR
    stimulus: io_valid=1，按独立 SECDED 编码算法生成多个合法无错码字（全 0、全 1、单 bit 数据、交替位模式、随机数据）
    observation: 组合输入稳定后采样 io_correctable、io_uncorrectable 与 io_errorMask[35:0]
    comparison: 与独立编码/解码模型预期的 (0,0,0) 逐字段比较，确认无非零标志或掩码
  - id: CK-SEC-DATA
    requirement: ECC-SEC-DATA
    stimulus: io_valid=1，对合法码字逐一翻转 36 个数据位 j=0..35（覆盖多个数据背景）
    observation: 同拍采样 io_correctable、io_uncorrectable 与 36 bit io_errorMask 全部位
    comparison: 与独立模型预期比较 correctable=1、uncorrectable=0、errorMask==(1<<j)，逐位核对禁止错位或多位置位
  - id: CK-SEC-CHECK
    requirement: ECC-SEC-CHECK
    stimulus: io_valid=1，对合法码字分别翻转 io_encoded[36..41] 的单个校验位
    observation: 同拍采样 io_correctable、io_uncorrectable 与 io_errorMask[35:0]
    comparison: 与独立模型预期比较 correctable=1、uncorrectable=0、errorMask=0
  - id: CK-SEC-OVERALL
    requirement: ECC-SEC-OVERALL
    stimulus: io_valid=1，对合法码字翻转整体校验位 io_encoded[42]
    observation: 同拍采样 io_correctable、io_uncorrectable 与 io_errorMask[35:0]
    comparison: 与独立模型按整体奇校验且综合校验子为零预期比较 correctable=1、uncorrectable=0、errorMask=0
  - id: CK-DED
    requirement: ECC-DED
    stimulus: io_valid=1，对合法码字翻转任意两个不同 bit（覆盖数据-数据、数据-校验、校验-校验及含 bit42 组合，记录实际覆盖组合与分母）
    observation: 同拍采样 io_correctable、io_uncorrectable 与 io_errorMask[35:0]
    comparison: 与独立模型预期比较 uncorrectable=1、correctable=0、errorMask=0，禁止误报可纠正或置掩码
  - id: CK-VALID-GATE
    requirement: ECC-VALID-GATE
    stimulus: io_valid=0，io_encoded 取合法码字、单错、双错与任意随机值
    observation: 同拍采样 io_correctable、io_uncorrectable 与 io_errorMask[35:0]
    comparison: 与独立模型预期比较三输出全 0，且与 io_encoded 取值无关
  - id: CK-MULTIBIT
    requirement: ECC-MULTIBIT
    stimulus: 待设计负责人确认合同后设计（>=3 bit 翻转与任意非合法码字）
    observation: 同拍采样 io_correctable、io_uncorrectable 与 io_errorMask[35:0]
    comparison: 判据未定；当前仅有 RTL 推断，不能算作已完成检查，待合同确认后定义独立预期
```
