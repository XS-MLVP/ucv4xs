
# MissReadyGen 验证规格

## 行为划分与观察边界

本 DUT 为纯组合直通模块，无时钟、无复位、无内部状态。上游（LoadPipe ×3 与 MainPipe）在 `io_in_i_valid`/`io_in_i_bits_*` 驱动请求，下游 MissQueue 在 `io_queryMQ_i_ready` 驱动背压；DUT 在 `io_queryMQ_i_req_valid`/`io_queryMQ_i_req_bits_*` 输出查询请求，在 `io_in_i_ready` 输出背压。由于没有时钟沿，“有效采样点”为输入稳定后同一组合求值点（原生 `Step` 后整组采样，不逐引脚读取）。

按行为族与结果域划分：本 DUT 只有一种成功结果域（组合直通输出等于当前输入），没有错误/故障/重试/取消结果端口；非法上游协议编码不属于本层结果域，不构造为功能反例。合法输入域为全部公开端口位模式；上游协议合法性由上游模块承接。

| 行为族 × 结果域 | 组合直通（输出=当前输入） | 保持/即时/历史无关 | 观察缺口 |
|---|---|---|---|
| 请求/ready 透明与字段保真（FG-REQ-READY） | `planned`: SC-001/SC-002/SC-004 | — | 无，公开端口完整可观察 |
| 通道间独立（FG-CHANNEL-INDEP） | `planned`: SC-003 | — | 无 |
| 零状态组合语义（FG-ZERO-STATE） | — | `planned`: SC-005 | 无，但需多次组合求值而非单拍 |

## 独立预期来源

expected 来自 `docs/spec/design/functional-points-miss-ready-gen.md`（MRG-FP-001..005，启动时提供且未变化）与独立的输入向量恒等映射：对每个通道，期望 `req_valid=io_in_i_valid`、`req_bits_*=同名输入字段`、`io_in_i_ready=io_queryMQ_i_ready`。预期不读取 DUT 输出或内部状态反推，也不照抄 RTL 的边界表达式。代表性错误算法（例如漏接某字段、位序反转、通道串扰、把 ready 与 valid 相与、寄存一拍）会在对应场景中产生可区分的输出差异。

## 场景

- **SC-001（FC-001）**：上游驱动 4 路 `io_in_i_valid` 与全部 `io_in_i_bits_*` 取全零、全一、walking-bit 与随机向量，下游 `io_queryMQ_i_ready` 任意组合；在输入稳定后的同一组合求值点整组比较 `io_queryMQ_i_req_valid` 与全部 `io_queryMQ_i_req_bits_*`。预期逐通道逐位等于当前输入；完成义务为 4 路所有字段均完成比较。
- **SC-002（FC-002）**：下游驱动 `io_queryMQ_i_ready` 遍历全部 16 种 4-bit 组合，并与 valid/payload 变化交叉；同拍比较 `io_in_0_ready..io_in_3_ready` 与对应 `io_queryMQ_i_ready`。预期逐路相等、背压不跨路且与 valid/payload 无关；完成义务为 16 种组合均完成 4 路比较。
- **SC-003（FC-003）**：逐路单独改变 valid/payload/ready 而保持其它路固定，再覆盖 4 路同时有效/无效与不同 ready 位图；同拍比较全部 4 路输出。预期固定通道输出仅由其自身输入决定，其它通道变化不改变该通道输出；完成义务为 4 路各自隔离比较及至少一组 4 路同时有效组合比较。
- **SC-004（FC-004）**：对每通道每字段分别施加全零、全一、单 bit walking（遍历每一位）与随机值，覆盖通道 0 的 `store_data[511:0]`、`store_mask[63:0]`、`amo_data/amo_cmp[127:0]`、`amo_mask[15:0]`、`pf_source/word_idx/full_overwrite` 与通道 1..3 的 `isSpecMiss`；比较对应输出字段全部位。预期逐位相等，无位序颠倒、裁剪、扩展或跨字段串扰；完成义务为每通道每字段四类形态完成比较，宽字段每一位翻转覆盖。
- **SC-005（FC-005）**：保持同一输入向量连续多个组合求值点，再改变输入并在同一求值周期观察；穿插任意历史随机序列后重放同一输入；比较全部输出向量。预期保持期间输出不变、改变后立即等于新输入期望、历史不影响结果；完成义务为保持、切换、历史重放三类均完成比较。

## 验证判据与完成条件

- 每个 `planned` 单元通过 `ut_check` 在真实比较位置以独立 expected 与 DUT 快照比较；比较失败保留真实 FAIL。
- 本 DUT 无未偿还事务：组合求值后输出即时有效，不存在“等待响应丢失”的时间窗口；完成义务是每个场景声明的全部通道/字段/组合均已比较。
- 覆盖统计只在比较路径执行后采样真实观察，不以场景标签代替采样。

```yaml
kind: verification
dut: MissReadyGen
behavior_matrix:
  - id: M-001
    scenario: SC-001
    checkpoint: CK-001
    outcome: 四路请求 valid 与全部 payload 逐位直通（全零/全一/walking/随机）
    status: planned
  - id: M-002
    scenario: SC-002
    checkpoint: CK-002
    outcome: 全部 16 种 ready 组合逐路反向直通且与 valid/payload 无关
    status: planned
  - id: M-003
    scenario: SC-003
    checkpoint: CK-003
    outcome: 单路/多路变化下通道间输出互不影响
    status: planned
  - id: M-004
    scenario: SC-004
    checkpoint: CK-004
    outcome: 通道 0 全字段与宽载荷逐位保真
    status: planned
  - id: M-005
    scenario: SC-004
    checkpoint: CK-004
    outcome: 通道 1..3 字段逐位保真（含 isSpecMiss）
    status: planned
  - id: M-006
    scenario: SC-005
    checkpoint: CK-005
    outcome: 同一输入多求值周期保持稳定且历史无关
    status: planned
  - id: M-007
    scenario: SC-005
    checkpoint: CK-005
    outcome: 输入改变后同一求值周期立即反映
    status: planned
scenarios:
  - id: SC-001
    requirement: FC-001
    stimulus: 上游驱动 4 路 io_in_i_valid 与全部 io_in_i_bits_* 取全零、全一、walking-bit 与随机向量，下游 io_queryMQ_i_ready 任意组合，输入稳定后同一组合求值点观察。
    expected: io_queryMQ_i_req_valid 等于 io_in_i_valid，全部 io_queryMQ_i_req_bits_* 逐位等于同名 io_in_i_bits_*，无门控、延迟或通道串扰。
    oracle: MRG-FP-001 与独立输入向量恒等映射，不读取 DUT 内部或输出反推。
    completion: 4 路所有 valid 与全部 payload 字段在同一组合求值点完成逐位比较，无未比较字段。
    status: active
  - id: SC-002
    requirement: FC-002
    stimulus: 下游驱动 io_queryMQ_i_ready 遍历全部 16 种 4-bit 组合，并与多组 valid/payload 变化交叉，输入稳定后同一组合求值点观察。
    expected: io_in_i_ready 逐位等于对应 io_queryMQ_i_ready，背压不跨路传播且与 valid/payload 无关。
    oracle: MRG-FP-002 与独立 ready 恒等映射。
    completion: 全部 16 种 ready 组合完成 4 路 ready 比较，并与 valid/payload 组合交叉验证。
    status: active
  - id: SC-003
    requirement: FC-003
    stimulus: 逐路单独改变 valid/payload/ready 而保持其它路固定，再覆盖 4 路同时有效/无效与不同 ready 位图，同拍观察全部 4 路输出。
    expected: 固定通道输出仅由自身输入决定，其它通道输入变化不改变该通道输出；同拍 4 路各自独立有效/无效。
    oracle: MRG-FP-003 与独立逐通道恒等映射及前后快照对照。
    completion: 4 路各自完成单路变化隔离比较，并完成至少一组 4 路同时有效组合比较。
    status: active
  - id: SC-004
    requirement: FC-004
    stimulus: 对每通道每字段分别施加全零、全一、单 bit walking（遍历每一位）与随机值，覆盖通道 0 宽载荷与通道 1..3 字段，比较对应输出字段全部位。
    expected: 每个输出字段逐位等于输入对应字段，无位序颠倒、裁剪、扩展或跨字段串扰。
    oracle: MRG-FP-004 与独立字段位向量恒等映射。
    completion: 每通道每字段完成全零/全一/walking/随机比较，宽字段每一位被翻转覆盖。
    status: active
  - id: SC-005
    requirement: FC-005
    stimulus: 保持同一输入向量连续多个组合求值点，再改变输入并在同一求值周期观察，穿插任意历史随机序列后重放同一输入。
    expected: 保持期间输出不变；输入改变后输出立即等于新输入期望；任意历史后相同输入产生相同输出。
    oracle: MRG-FP-005 与独立无状态函数模型（output=f(current input)）。
    completion: 保持多周期、输入切换、随机历史重放三类均完成全部输出比较。
    status: active
```
