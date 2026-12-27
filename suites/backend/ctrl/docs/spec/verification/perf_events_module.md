
# perfEventsModule 验证规格

填入需求到场景、独立预期、观察点、完成义务和范围的关联。完整样例见
`guide_doc/ut_contracts.md`。场景标记只声明关联，不代表实际观察或比较已经发生。
`behavior_matrix` 每行写唯一 `id`、同一 FC 的 `scenario` 和 `checkpoint`、非空 `outcome` 及 `status`。`planned` 单元由 `ut_check` 按 id 比较；`gap`、`na` 或 `out-of-domain` 写明 `reason`。
实际 run、nodeid 和结果写入 `docs/reviews/` 或交付报告，避免回填使本轮运行输入失效。

```yaml
kind: verification
dut: perfEventsModule
behavior_matrix:
- id: M-RESET-0
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 复位清零
  status: planned
- id: M-RESET-1
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 并写被抑制
  status: planned
- id: M-HOLD-0
  scenario: S-HOLD
  checkpoint: CK-HOLD
  outcome: 数据翻转时保持
  status: planned
- id: M-DATA-0
  scenario: S-DATA
  checkpoint: CK-DATA
  outcome: 低40位事件覆盖
  status: planned
- id: M-DATA-1
  scenario: S-DATA
  checkpoint: CK-DATA
  outcome: 高六位控制覆盖
  status: planned
- id: M-OP-0
  scenario: S-OP
  checkpoint: CK-OP
  outcome: 合法段更新
  status: planned
- id: M-OP-1
  scenario: S-OP
  checkpoint: CK-OP
  outcome: 非法段保持
  status: planned
- id: M-MASK-0
  scenario: S-MASK
  checkpoint: CK-MASK
  outcome: 保留位读零
  status: planned
- id: M-MASK-1
  scenario: S-MASK
  checkpoint: CK-MASK
  outcome: 邻位不受影响
  status: planned
scenarios:
- id: S-RESET
  requirement: Q-RESET
  stimulus: 单元代上游CSR写端先异步复位再释放，按上升沿驱动单周期 w_wen 与 w_wdata，非零预装后在两沿之间拉高复位并立即稳定采样 rdata并同拍写全一，目标拍reset=1，写使能任意
  expected: 异步清零且抢占写入
  oracle: 按 chisel.md 通用字段更新意图和输入历史重组，具体位表为推断，待同版字段合同确认
  completion: 读端每个 clock 上升沿稳定后比较一次 rdata 全字，末拍后再禁写核对一次，缺样或迟到即失败
  status: active
- id: S-HOLD
  requirement: Q-HOLD
  stimulus: 单元代上游CSR写端先异步复位再释放，按上升沿驱动单周期 w_wen 与 w_wdata，写入交错图案后禁写并反转数据，目标拍复位后 reset=0 且 w_wen=0
  expected: 保持前一拍全部字段
  oracle: 按 chisel.md 通用字段更新意图和输入历史重组，具体位表为推断，待同版字段合同确认
  completion: 读端每个 clock 上升沿稳定后比较一次 rdata 全字，末拍后再禁写核对一次，缺样或迟到即失败
  status: active
- id: S-DATA
  requirement: Q-DATA
  stimulus: 单元代上游CSR写端先异步复位再释放，按上升沿驱动单周期 w_wen 与 w_wdata，连续写不同事件编号及单热控制位，目标拍reset=0 且 w_wen=1
  expected: 覆盖四个低十位事件段和高六位 OF 与禁止位
  oracle: 按 chisel.md 通用字段更新意图和输入历史重组，具体位表为推断，待同版字段合同确认
  completion: 读端每个 clock 上升沿稳定后比较一次 rdata 全字，末拍后再禁写核对一次，缺样或迟到即失败
  status: active
- id: S-OP
  requirement: Q-OP
  stimulus: 单元代上游CSR写端先异步复位再释放，按上升沿驱动单周期 w_wen 与 w_wdata，预装不同合法值后混写3、4、31并轮换，目标拍复位后非复位写入，各段独立解码
  expected: 从位40起三个五位段各自接受0、1、2、4，其余保留各段原值
  oracle: 按 chisel.md 通用字段更新意图和输入历史重组，具体位表为推断，待同版字段合同确认
  completion: 读端每个 clock 上升沿稳定后比较一次 rdata 全字，末拍后再禁写核对一次，缺样或迟到即失败
  status: active
- id: S-MASK
  requirement: Q-MASK
  stimulus: 单元代上游CSR写端先异步复位再释放，按上升沿驱动单周期 w_wen 与 w_wdata，仅翻转保留位并穿插邻位写入，目标拍复位后任意写或保持
  expected: 读值位57至55恒零，其余反映更新后字段
  oracle: 按 chisel.md 通用字段更新意图和输入历史重组，具体位表为推断，待同版字段合同确认
  completion: 读端每个 clock 上升沿稳定后比较一次 rdata 全字，末拍后再禁写核对一次，缺样或迟到即失败
  status: active
```
