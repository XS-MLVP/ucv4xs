
# HPerfCounter 设计规格

## 范围与退出条件

按 HPerfCounter/README.md 第 2–4 行验证 public-9b0eeb0a5 DefaultConfig 的 HPerfCounter，哈希见 results/input_inventory.json。HPerfCounter/design.md 的前端实例属于 public-e716c7658，仅供定位。两份规格均为草稿。

据 HPerfCounter/rtl/HPerfCounter.sv 推断，clock 每个上升沿按 64 位 io_hpm_event 选择并组合 26 路六位事件中的四项，第 4 个沿后观察六位 io_perf_0_value。无复位或握手。责任边界外包括 CSR 写入、事件生成、累计及其他参数。主要风险为启动未知、越界、优先级、进位截断和连续换配置错拍。端口压力单列。

覆盖目标为必测选择边界、各运算、溢出和连续流均达到且逐拍检查，原生行、分支和翻转按配置审阅。硬件通过要求合同确认、真实 DUT 独立比较全通过、错误对照被拒绝、全部义务排空且无未解必测项。报告允许披露 FAIL 或 INCOMPLETE，列明证据与关闭条件。当前待测，需设计方提供本版事件表、编码和延迟合同后重启核对。

```yaml
kind: design
dut: HPerfCounter
behavior_groups:
- id: FG-SEL
  requirements:
  - FC-SEL
  source: HPerfCounter/rtl/HPerfCounter.sv
  behavior: 四个事件索引映射
  responsibility: 本层选择输入，上游保证事件定义
- id: FG-OP
  requirements:
  - FC-OP
  source: HPerfCounter/rtl/HPerfCounter.sv
  behavior: 六位分组归约
  responsibility: 本层计算增量，下游负责累计
- id: FG-PIPE
  requirements:
  - FC-PIPE
  source: HPerfCounter/rtl/HPerfCounter.sv
  behavior: 配置随数据逐拍传播
  responsibility: 本层保证固定延迟，消费者处理启动无效期
requirements:
- id: FC-SEL
  statement: io_hpm_event 的位 0、10、20、30 起各五位分别选择一路，0 返回零，1 至 26 取对应 io_events_sets_N_value，允许重复。其余选择字段高位的变化不影响结果
  precondition: 上升沿前配置和26个六位输入稳定，索引0至26，编码0/1/2/4为候选域，多热及高位变化仅作压力，27至31合法性待定
  observation: 其他项选零并用或透传，比较输出 io_perf_0_value 全六位
  timing: 第 n 上升沿采入，第 n+3 上升沿稳定后比较
  basis: inferred
  source: HPerfCounter/rtl/HPerfCounter.sv
  next_action: 请设计方补充 public-9b0eeb0a5 事件表与保留索引规则后重新盘点
- id: FC-OP
  statement: 位 40、45、50 起各五位依次控制前两项、后两项和两组结果。低三位按最低置位依次选择按位与、异或、模64加，无置位为或。高两位和配置位55至63不影响结果
  precondition: 上升沿前配置和26个六位输入稳定，索引0至26，编码0/1/2/4为候选域，多热及高位变化仅作压力，27至31合法性待定
  observation: 用非对称操作数隔离两支和末级，比较输出 io_perf_0_value 全六位
  timing: 第 n 上升沿采入，第 n+3 上升沿稳定后比较
  basis: inferred
  source: HPerfCounter/rtl/HPerfCounter.sv
  next_action: 请设计方补充 public-9b0eeb0a5 操作码优先级和截断规格后重新盘点
- id: FC-PIPE
  statement: 每沿采入一组配置与事件，保持逐拍对应，无空泡或重排，前三沿无确定输出要求
  precondition: 上升沿前配置和26个六位输入稳定，索引0至26，编码0/1/2/4为候选域，多热及高位变化仅作压力，27至31合法性待定
  observation: 用相邻不同结果标记顺序，比较输出 io_perf_0_value 全六位
  timing: 第 n 上升沿采入，第 n+3 上升沿稳定后比较
  basis: inferred
  source: HPerfCounter/rtl/HPerfCounter.sv
  next_action: 请设计方补充 public-9b0eeb0a5 启动及消费延迟协议后重新盘点
checkpoints:
- id: CK-SEL
  requirement: FC-SEL
  stimulus: 每个槽遍历0至26，各路赋唯一标签，其余槽取零，全或，另测重复选择
  observation: 输入沿 n 后第三个上升沿稳定读取 io_perf_0_value 六位，按输入序号登记
  comparison: 按标签直接查值，错选相邻编号应被拒绝。到期缺样立即失败，尾拍核对全部目标数。仅检验推断，待独立合同确认。
- id: CK-OP
  requirement: FC-OP
  stimulus: 选择1至4，三节点遍历0/1/2/4，覆盖互补、重叠、63加1，多热单列压力
  observation: 输入沿 n 后第三个上升沿稳定读取 io_perf_0_value 六位，按输入序号登记
  comparison: 按位集合交、对称差、并与整数余数表求值，饱和加错误须检出。到期缺样立即失败，尾拍核对全部目标数。仅检验推断，待独立合同确认。
- id: CK-PIPE
  requirement: FC-PIPE
  stimulus: 连续交替选择和操作，构造相邻不同结果并追加三拍零
  observation: 输入沿 n 后第三个上升沿稳定读取 io_perf_0_value 六位，按输入序号登记
  comparison: 输入预期按到期沿排队，错移一拍须检出。到期缺样立即失败，尾拍核对全部目标数。仅检验推断，待独立合同确认。
```

## 来源复核

已核对 line-map 的三份原文。README 规定评审、实现及正反对照顺序，两份草稿未给出三组行为的独立定义。复核发现透传与运算样本还需区分高位影响。CK-SEL 对同一输入成对翻转每个十位字段的高五位，CK-OP 同样翻转各运算字段高两位及配置最高九位，结果应不变。多热以最低置位对应的单热作对照。均为压力假设。CK-PIPE 只检查首个已知输入到期后的顺序。生产端许可和消费端延迟仍待确认。
