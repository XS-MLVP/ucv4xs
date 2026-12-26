
# DCacheEccDetect_160 验证规格

## 范围与依据

本验证针对 `DCacheEccDetect_160` 的组合 SECDED 错误检测与分类，接口与位布局见
`docs/spec/design/DCacheEccDetect_160.md`。被测 DUT 为纯组合逻辑，无时钟/复位，因此所有
场景都是单周期组合传播：上游角色在 `io_encoded`、`io_valid` 稳定后，接收端在同一时间步
读取 `io_correctable`、`io_uncorrectable`、`io_errorMask[35:0]`，不需要握手或跨拍等待。

独立资料状态：登记的四份原文（inputs/README.md、reference design/verification 草稿、旧
testbench README）均为版本说明、TODO 占位或旧入口，逐行映射全部为 IGNORE，没有可确认的
ECC 解码行为条款。因此本规格全部功能场景的预期来自**独立 Python 实现的 Hamming/SECDED
编码与解码算法**（按推断的 43 bit 位布局：数据位 0..35、Hamming 校验位 36..41 对应列值
1/2/4/8/16/32、整体校验位 42），不读取 DUT 内部信号、不照抄 RTL 的掩码表达式；其位布局
假设仍为 `inferred`，待设计负责人 ECC 编解码合同确认。

## 行为划分与等价类

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/nodeid | 状态 |
| --- | --- | --- | --- | --- | --- |
| 无错合法码字 | `io_valid=1`，由独立编码器生成合法码字（全 0/全 1/单 bit/交替/随机数据背景） | 无错结果域只有一种：两标志与掩码全 0；数据背景取边界和随机以区分伪告警 | 错误实现可能误报 correctable/uncorrectable 或置掩码 | 后续 tests 节点，当前待实现 | planned |
| 单数据位翻转 | `io_valid=1`，合法码字翻转数据位 j∈[0,35] | 36 个数据位位置逐一为独立等价类（掩码位不同）；标志域合并 | 错误实现可能漏报、报 uncorrectable、掩码错位或置多 bit | 待实现 | planned |
| 单 Hamming 校验位翻转 | `io_valid=1`，翻转 `io_encoded[36..41]` 之一 | 6 个校验位位置均产生非零校验子但不对应任何数据位；标志域和零掩码合并 | 错误实现可能报 uncorrectable 或置数据掩码 | 待实现 | planned |
| 整体校验位翻转 | `io_valid=1`，翻转 `io_encoded[42]` | 校验子为零且整体奇校验的特殊边界，独立于 Hamming 校验位 | 错误实现可能报无错或 uncorrectable，或置掩码 | 待实现 | planned |
| 双 bit 翻转 | `io_valid=1`，合法码字翻转任意两个不同 bit | 覆盖数据-数据、数据-校验、校验-校验、含 bit42 四类；大空间 43 选 2 可穷举，按全组合比较 | 错误实现可能报 correctable 或置掩码 | 待实现 | planned |
| 无效输入门控 | `io_valid=0`，`io_encoded` 为合法/单错/双错/随机值 | 各编码类别在 valid=0 下输出应恒 0；有效位是独立门控维度 | 错误实现可能泄漏非零输出 | 待实现 | planned |
| 多重错误（SEC 范围外） | `io_valid=1`，≥3 bit 翻转或任意非合法码字 | 无独立合同，无法定义正确预期；RTL 推断规则不作为 oracle | 未知 | 无 | gap |

## 行为矩阵

| 场景 × 检查点 × 结果域 | 必验结果 | 状态 |
| --- | --- | --- |
| S-NOERR / CK-NOERR / FLAGS | `io_correctable=0` 且 `io_uncorrectable=0` | `planned`：M-NOERR-FLAGS |
| S-NOERR / CK-NOERR / MASK | `io_errorMask=0` | `planned`：M-NOERR-MASK |
| S-SEC-DATA / CK-SEC-DATA / FLAGS | `io_correctable=1` 且 `io_uncorrectable=0` | `planned`：M-SEC-DATA-FLAGS |
| S-SEC-DATA / CK-SEC-DATA / MASK | `io_errorMask == (1<<j)`，仅对应数据位 j 置位 | `planned`：M-SEC-DATA-MASK |
| S-SEC-CHECK / CK-SEC-CHECK / FLAGS | `io_correctable=1` 且 `io_uncorrectable=0` | `planned`：M-SEC-CHECK-FLAGS |
| S-SEC-CHECK / CK-SEC-CHECK / MASK | `io_errorMask=0` | `planned`：M-SEC-CHECK-MASK |
| S-SEC-OVERALL / CK-SEC-OVERALL / FLAGS | `io_correctable=1` 且 `io_uncorrectable=0` | `planned`：M-SEC-OVERALL-FLAGS |
| S-SEC-OVERALL / CK-SEC-OVERALL / MASK | `io_errorMask=0` | `planned`：M-SEC-OVERALL-MASK |
| S-DED / CK-DED / FLAGS | `io_uncorrectable=1` 且 `io_correctable=0` | `planned`：M-DED-FLAGS |
| S-DED / CK-DED / MASK | `io_errorMask=0` | `planned`：M-DED-MASK |
| S-VALID-GATE / CK-VALID-GATE / FLAGS | `io_correctable=0` 且 `io_uncorrectable=0` | `planned`：M-VALID-FLAGS |
| S-VALID-GATE / CK-VALID-GATE / MASK | `io_errorMask=0` | `planned`：M-VALID-MASK |
| S-MULTIBIT / CK-MULTIBIT / UNSPEC | 多重错误分类承诺未定义 | `gap`：缺设计负责人对多重错误的合同与独立预期 |

完整笛卡尔积说明：无错/单错/双错/门控均按有限等价类穷举（36 数据位、6 校验位、1 整体
校验位、43 选 2 双错、valid=0 的编码类别）；数据背景取全 0、全 1、交替与固定种子随机值，
用于区分依赖数据背景的错误实现，不追求 2^36 全数据空间。多重错误空间大且无合同，单列
gap，不通过抽样冒充已确认。

## 独立 oracle 与比较判据

- 独立算法：Python 实现标准 Hamming 位置映射（数据位 j↔位置 p(j)∈{3..42}\{4,8,16,32}，
  6 个校验位↔位置 1/2/4/8/16/32，整体校验位索引 42）与 SECDED 编解码；输入由数据位和
  独立编码算法生成，预期由独立解码算法按输入码字计算，不调用 DUT 或读取内部信号。
- 判据：在组合输入稳定后同拍采集三个输出全字段，按 `ut_check` 逐单元比较 FLAGS 与 MASK；
  标志比较 `io_correctable`、`io_uncorrectable`，掩码比较完整 36 bit（不允许忽略位）。
- 适用范围与限制：位布局只能追溯到 RTL 推断，属 `inferred`；未取得独立 ECC 编解码合同
  前，即使运行全绿也不能把该行为升级为 `confirmed`。纯组合无时钟，无在途响应、无取消/
  复位义务；完成义务是对列出的刺激集合逐项比较且记录分母。

## 实现与检查

后续在 `ut_project/env/`、`ut_project/model.py`（或等效职责文件）、`ut_project/checker.py`、
`ut_project/coverage.py` 与 `ut_project/tests/` 实现 Bundle/驱动/采样、独立 oracle、比较与
覆盖组；测试通过 `ut_check` 按矩阵 id 记录每笔结果，用 `@pytest.mark.scenario(...)` 关联
场景。覆盖点描述以 `[CK-...]` 开头声明关联，自检对账行为类别、结果域、场景及矩阵 id 与
实际 collection。

## 完成条件与缺口

- 完成条件：全部 `planned` 单元在本 DUT 真实原生运行中完成比较并记录精确 nodeid；每个
  active 场景均有已执行证据；功能覆盖默认目标 100%，无非法采集；原生覆盖满足默认阈值或
  缺口有依据处置。
- 缺口：ECC-MULTIBIT（open）对应 S-MULTIBIT / CK-MULTIBIT / M-MULTI-UNSPEC 为 `gap`，缺
  设计负责人对多重错误的承诺与 ECCEncoder/Decoder 独立文档；全部 inferred 要求的位布局、
  掩码位序、整体校验位与 valid 门控语义也缺独立合同，硬件验收保持 INCOMPLETE，报告交付
  如实披露。

```yaml
kind: verification
dut: DCacheEccDetect_160
behavior_matrix:
  - id: M-NOERR-FLAGS
    scenario: S-NOERR
    checkpoint: CK-NOERR
    outcome: io_correctable=0 且 io_uncorrectable=0
    status: planned
  - id: M-NOERR-MASK
    scenario: S-NOERR
    checkpoint: CK-NOERR
    outcome: io_errorMask=0
    status: planned
  - id: M-SEC-DATA-FLAGS
    scenario: S-SEC-DATA
    checkpoint: CK-SEC-DATA
    outcome: io_correctable=1 且 io_uncorrectable=0
    status: planned
  - id: M-SEC-DATA-MASK
    scenario: S-SEC-DATA
    checkpoint: CK-SEC-DATA
    outcome: io_errorMask 仅对应数据位 j 置位（==(1<<j)），其余 35 位为 0
    status: planned
  - id: M-SEC-CHECK-FLAGS
    scenario: S-SEC-CHECK
    checkpoint: CK-SEC-CHECK
    outcome: io_correctable=1 且 io_uncorrectable=0
    status: planned
  - id: M-SEC-CHECK-MASK
    scenario: S-SEC-CHECK
    checkpoint: CK-SEC-CHECK
    outcome: io_errorMask=0
    status: planned
  - id: M-SEC-OVERALL-FLAGS
    scenario: S-SEC-OVERALL
    checkpoint: CK-SEC-OVERALL
    outcome: io_correctable=1 且 io_uncorrectable=0
    status: planned
  - id: M-SEC-OVERALL-MASK
    scenario: S-SEC-OVERALL
    checkpoint: CK-SEC-OVERALL
    outcome: io_errorMask=0
    status: planned
  - id: M-DED-FLAGS
    scenario: S-DED
    checkpoint: CK-DED
    outcome: io_uncorrectable=1 且 io_correctable=0
    status: planned
  - id: M-DED-MASK
    scenario: S-DED
    checkpoint: CK-DED
    outcome: io_errorMask=0
    status: planned
  - id: M-VALID-FLAGS
    scenario: S-VALID-GATE
    checkpoint: CK-VALID-GATE
    outcome: io_valid=0 时 io_correctable=0 且 io_uncorrectable=0
    status: planned
  - id: M-VALID-MASK
    scenario: S-VALID-GATE
    checkpoint: CK-VALID-GATE
    outcome: io_valid=0 时 io_errorMask=0
    status: planned
  - id: M-MULTI-UNSPEC
    scenario: S-MULTIBIT
    checkpoint: CK-MULTIBIT
    outcome: SEC 范围外多重错误分类承诺未定义
    status: gap
    reason: 缺少设计负责人对多重错误的合同与独立预期；RTL 推断不作为 oracle，取得合同后定义判据并补成对实验
scenarios:
  - id: S-NOERR
    requirement: ECC-NOERR
    stimulus: 上游编码器角色在 io_valid=1 时向 io_encoded 驱动多个独立 SECDED 编码器生成的合法无错码字（全 0、全 1、单 bit 数据、交替位模式、固定种子随机数据），输入稳定后由接收端读取组合输出
    expected: io_correctable=0、io_uncorrectable=0、io_errorMask=0，无虚假纠错或不可纠正告警
    oracle: 独立 Python Hamming/SECDED 编码与解码算法（inferred 位布局）生成输入与预期；不读取 DUT 内部
    completion: 列出的每个合法数据背景各完成一次稳定后三输出比较（FLAGS 与 MASK 两单元），无跳过项
    status: active
  - id: S-SEC-DATA
    requirement: ECC-SEC-DATA
    stimulus: 上游在 io_valid=1 时向 io_encoded 驱动合法码字翻转单个数据位 j（j=0..35），覆盖全 0、全 1、交替与固定种子随机数据背景；输入稳定后接收端读取组合输出
    expected: io_correctable=1、io_uncorrectable=0、io_errorMask 仅在数据位 j 置 1（严格等于 1<<j），其余位为 0
    oracle: 独立 Hamming/SECDED 解码算法由翻转位位置 j 计算预期掩码与标志（inferred 位布局）
    completion: 36 个数据位位置全覆盖且每位置至少一个数据背景完成 FLAGS 与 MASK 比较，记录实际比较数/预期分母
    status: active
  - id: S-SEC-CHECK
    requirement: ECC-SEC-CHECK
    stimulus: 上游在 io_valid=1 时驱动合法码字翻转 6 个 Hamming 校验位 io_encoded[36..41] 之一（逐位、多数据背景）；输入稳定后接收端读取组合输出
    expected: io_correctable=1、io_uncorrectable=0、io_errorMask=0
    oracle: 独立 Hamming/SECDED 解码算法（inferred 位布局）按校验子为非零校验位列/零数据掩码计算预期
    completion: 6 个校验位全部被驱动并完成 FLAGS 与 MASK 比较
    status: active
  - id: S-SEC-OVERALL
    requirement: ECC-SEC-OVERALL
    stimulus: 上游在 io_valid=1 时驱动合法码字翻转整体校验位 io_encoded[42]（多数据背景）；输入稳定后接收端读取组合输出
    expected: io_correctable=1、io_uncorrectable=0、io_errorMask=0
    oracle: 独立 Hamming/SECDED 解码算法按整体奇校验、综合校验子为零预期（inferred 位布局）
    completion: bit42 翻转在列出的数据背景上完成 FLAGS 与 MASK 比较
    status: active
  - id: S-DED
    requirement: ECC-DED
    stimulus: 上游在 io_valid=1 时驱动合法码字翻转任意两个不同 bit，穷举 43 选 2 共 903 组合并覆盖多个数据背景；输入稳定后接收端读取组合输出
    expected: io_uncorrectable=1、io_correctable=0、io_errorMask=0
    oracle: 独立 Hamming/SECDED 解码算法按偶整体校验、综合校验子非零预期（inferred 位布局）
    completion: 903 个两 bit 组合在声明的数据背景下全部完成 FLAGS 与 MASK 比较，记录实际分母
    status: active
  - id: S-VALID-GATE
    requirement: ECC-VALID-GATE
    stimulus: 上游在 io_valid=0 时向 io_encoded 驱动合法码字、单数据错、单校验位错、双 bit 错、全 1 与任意固定种子随机码字；输入稳定后接收端读取组合输出
    expected: io_correctable=0、io_uncorrectable=0、io_errorMask=0，与 io_encoded 无关
    oracle: 独立门控模型（valid=0 时强制三输出 0）
    completion: 每种编码类别在 valid=0 下完成 FLAGS 与 MASK 比较
    status: active
  - id: S-MULTIBIT
    requirement: ECC-MULTIBIT
    stimulus: 待合同确认后设计（io_valid=1 时 >=3 bit 翻转或任意非合法码字）
    expected: 判据未定；RTL 推断规则不作为独立预期
    oracle: 尚无独立依据（open）；需设计负责人 ECCEncoder/Decoder 合同
    completion: 取得合同并定义 expected 后才能运行关闭；本轮不计入 active
    status: deferred
    reason: ECC-MULTIBIT 为 open 要求，缺设计负责人对多重错误的承诺文档，无法定义独立预期与比较
```
