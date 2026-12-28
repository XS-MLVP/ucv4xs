
# HPerfCounter 验证规格

填入需求到场景、独立预期、观察点、完成义务和范围的关联。完整样例见
`guide_doc/ut_contracts.md`。场景标记只声明关联，不代表实际观察或比较已经发生。
`behavior_matrix` 每行写唯一 `id`、同一 FC 的 `scenario` 和 `checkpoint`、非空 `outcome` 及 `status`。`planned` 单元由 `ut_check` 按 id 比较；`gap`、`na` 或 `out-of-domain` 写明 `reason`。
实际 run、nodeid 和结果写入 `docs/reviews/` 或交付报告，避免回填使本轮运行输入失效。

```yaml
kind: verification
dut: HPerfCounter
behavior_matrix:
- id: M-SEL
  scenario: S-SEL
  checkpoint: CK-SEL
  outcome: 输出所选编号，零选择输出零
  status: planned
- id: M-MASK
  scenario: S-MASK
  checkpoint: CK-SEL
  outcome: 仍为26
  status: planned
- id: M-OPS
  scenario: S-OPS
  checkpoint: CK-OP
  outcome: 两对分别运算后按末级组合
  status: planned
- id: M-WRAP
  scenario: S-WRAP
  checkpoint: CK-OP
  outcome: 63及0，排除饱和
  status: planned
- id: M-PRIO
  scenario: S-PRIO
  checkpoint: CK-OP
  outcome: 低位置位优先，高位无效
  status: planned
- id: M-FLOW
  scenario: S-FLOW
  checkpoint: CK-PIPE
  outcome: 首项及后续各项一一对应，无串拍
  status: planned
- id: M-DOMAIN
  scenario: S-DOMAIN
  checkpoint: CK-SEL
  outcome: 27至31索引响应
  status: gap
  reason: 需设计方提供 public-9b0eeb0a5 保留编码语义、合法域与响应后，再补定向比较并复跑全量；本轮不将保留索引计为通过
scenarios:
- id: S-SEL
  requirement: FC-SEL
  stimulus: 上游在每个 clock 上升沿 n 前稳定 io_hpm_event 和 io_events_sets_N_value，无握手，其余槽零，全或，每槽遍历0至26及重复选择，各路值为编号
  expected: 输出所选编号，零选择输出零
  oracle: 编号标签与或的幂等性，编码和时序仅为推断
  completion: 接收端在 n+3 上升沿后比较一次 io_perf_0_value 全六位，末项后驱动三拍零，逐序号核销，缺样立即失败
  status: active
- id: S-MASK
  requirement: FC-SEL
  stimulus: 上游在每个 clock 上升沿 n 前稳定 io_hpm_event 和 io_events_sets_N_value，无握手，固定透传26号，仅变每槽高五位
  expected: 仍为26
  oracle: 与未变配置的标签26配对，编码和时序仅为推断
  completion: 接收端在 n+3 上升沿后比较一次 io_perf_0_value 全六位，末项后驱动三拍零，逐序号核销，缺样立即失败
  status: active
- id: S-OPS
  requirement: FC-OP
  stimulus: 上游在每个 clock 上升沿 n 前稳定 io_hpm_event 和 io_events_sets_N_value，无握手，前三个运算码遍历0/1/2/4，选择1至4，输入交叠位图及交换对照
  expected: 两对分别运算后按末级组合
  oracle: 位集合交、对称差、并及整数模64，编码和时序仅为推断
  completion: 接收端在 n+3 上升沿后比较一次 io_perf_0_value 全六位，末项后驱动三拍零，逐序号核销，缺样立即失败
  status: active
- id: S-WRAP
  requirement: FC-OP
  stimulus: 上游在每个 clock 上升沿 n 前稳定 io_hpm_event 和 io_events_sets_N_value，无握手，分别隔离三个加法节点，输入62、63与1并交换
  expected: 63及0，排除饱和
  oracle: 整数和除64的余数，编码和时序仅为推断
  completion: 接收端在 n+3 上升沿后比较一次 io_perf_0_value 全六位，末项后驱动三拍零，逐序号核销，缺样立即失败
  status: active
- id: S-PRIO
  requirement: FC-OP
  stimulus: 上游在每个 clock 上升沿 n 前稳定 io_hpm_event 和 io_events_sets_N_value，无握手，三节点分别注入多热、操作高位及配置最高九位变化，使用3和5
  expected: 低位置位优先，高位无效
  oracle: 与单热手算与1、异或6、加8、或7对照，编码和时序仅为推断
  completion: 接收端在 n+3 上升沿后比较一次 io_perf_0_value 全六位，末项后驱动三拍零，逐序号核销，缺样立即失败
  status: active
- id: S-FLOW
  requirement: FC-PIPE
  stimulus: 上游在每个 clock 上升沿 n 前稳定 io_hpm_event 和 io_events_sets_N_value，无握手，自首沿连续切换选择与操作，使相邻值不同
  expected: 首项及后续各项一一对应，无串拍
  oracle: 手算标签序列按输入沿排期，编码和时序仅为推断
  completion: 接收端在 n+3 上升沿后比较一次 io_perf_0_value 全六位，末项后驱动三拍零，逐序号核销，缺样立即失败
  status: active
- id: S-DOMAIN
  requirement: FC-SEL
  stimulus: 待设计方明确 public-9b0eeb0a5 中索引27至31是否属于合法生产域后，再按实际许可构造定向输入
  expected: 待保留编码语义与响应合同确认，当前不得填成由 RTL 推断的值
  oracle: 尚无独立资料；不能读取 RTL 作为保留索引的预期答案
  completion: 取得同基线事件表或编码合同，补定向比较并复跑当前全量后关闭
  status: deferred
  reason: 保留索引的合法性与响应未确认，必须保持未验证并阻塞硬件验收
```
