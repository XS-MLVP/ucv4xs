
# ResetGen 设计规格

依据 ResetGen/README.md 指定 public-9b0eeb0a5 DefaultConfig，验证 ResetGen/rtl/ResetGen.sv 单一无外部参数 top ResetGen。工程 ut_project 的 resetgen 使用 env/__init__.py 和 tests。ResetGen/design.md 的 public-e716c7658 实例只作历史定位，两份草稿缺当前复位协议。

本层检查复位源选择、异步置位、同步撤销和扫描旁路的 o_reset。主要风险为极性错误、提前释放、重置丢失和模式切换泄漏。父级负责时钟品质、DFT 切换许可和下游分发，模拟亚稳态不在数字验证内。

目标为各必测行为和边界均有功能命中及逐拍比较，逐项审查行、分支、翻转缺口。硬件通过要求本版独立合同确认、合法输入真实运行、正反对照有效、所有义务按时完成且无未决必测项或失败。允许报告交付保留 FAIL 或 INCOMPLETE，逐项列证据、影响及补证动作。当前尚未执行。

```yaml
kind: design
dut: ResetGen
behavior_groups:
- id: FG-SELECT
  behavior: 正常模式由高有效 reset 置位，DFT 模式由低有效 dft_lgc_rst_n 置位，非选源变化无效
  source: ResetGen/rtl/ResetGen.sv
  responsibility: 本层检查 o_reset，父级承担模式许可和跨域分发
  requirements:
  - FC-SELECT
- id: FG-RELEASE
  behavior: 有效源撤销后保持两沿，第三沿释放，再次置位重启等待
  source: ResetGen/rtl/ResetGen.sv
  responsibility: 本层检查 o_reset，父级承担模式许可和跨域分发
  requirements:
  - FC-RELEASE
- id: FG-SCAN
  behavior: 扫描时直接输出 dft_lgc_rst_n 反相，退出后恢复同期复位历史
  source: ResetGen/rtl/ResetGen.sv
  responsibility: 本层检查 o_reset，父级承担模式许可和跨域分发
  requirements:
  - FC-SCAN
requirements:
- id: FC-SELECT
  statement: 正常模式由高有效 reset 置位，DFT 模式由低有效 dft_lgc_rst_n 置位，非选源变化无效
  precondition: dft_scan_mode=0，dft_mode 稳定，先建立释放态
  observation: 一位输出 o_reset 在输入稳定后与 clock 上升沿后取值
  timing: 无须时钟沿即可置高，保持期间逐沿检查
  source: ResetGen/rtl/ResetGen.sv
  basis: inferred
  next_action: 请设计方补 public-9b0eeb0a5 复位及 DFT 时序合同和模式许可表，重启核对
- id: FC-RELEASE
  statement: 有效源撤销后保持两沿，第三沿释放，再次置位重启等待
  precondition: 非扫描且选源已置位，输入避开采样沿
  observation: 一位输出 o_reset 在输入稳定后与 clock 上升沿后取值
  timing: 连续无复位上升沿计数至三并检查后续保持
  source: ResetGen/rtl/ResetGen.sv
  basis: inferred
  next_action: 请设计方补 public-9b0eeb0a5 复位及 DFT 时序合同和模式许可表，重启核对
- id: FC-SCAN
  statement: 扫描时直接输出 dft_lgc_rst_n 反相，退出后恢复同期复位历史
  precondition: 已初始化，dft_scan_mode=1 后退出，切换仅作端口压力
  observation: 一位输出 o_reset 在输入稳定后与 clock 上升沿后取值
  timing: 两沿之间组合响应，退出立即检查
  source: ResetGen/rtl/ResetGen.sv
  basis: inferred
  next_action: 请设计方补 public-9b0eeb0a5 复位及 DFT 时序合同和模式许可表，重启核对
checkpoints:
- id: CK-SELECT
  requirement: FC-SELECT
  stimulus: 两模式分别使两源相反，翻转非选源再置位选源
  observation: 一位输出 o_reset 在输入稳定后与 clock 上升沿后取值
  comparison: 按模式真值表检查非选源不改变释放值，置位当相即高，缺任一采样即失败，独立合同待补
- id: CK-RELEASE
  requirement: FC-RELEASE
  stimulus: 撤销后在第二沿后重新置位再连续撤销四沿
  observation: 一位输出 o_reset 在输入稳定后与 clock 上升沿后取值
  comparison: 从最后有效事件计龄，前两沿高第三及第四沿低，缺任一采样即失败，独立合同待补
- id: CK-SCAN
  requirement: FC-SCAN
  stimulus: 扫描覆盖正常源，切换低有效输入并在释放后退出
  observation: 一位输出 o_reset 在输入稳定后与 clock 上升沿后取值
  comparison: 旁路期按低有效极性检查，退出当相按隐藏的连续撤销沿数检查，缺任一采样即失败，独立合同待补
```

所有端口均为一位。输入 clock 提供上升沿，reset、dft_lgc_rst_n 为两路复位输入，dft_mode 选源，dft_scan_mode 控制旁路。唯一输出 o_reset 无握手。首次有效置位前无上电值承诺。上游许可组合、最小脉宽与下游采样要求待确认。
