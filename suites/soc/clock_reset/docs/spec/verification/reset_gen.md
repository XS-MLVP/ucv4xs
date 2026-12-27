
# ResetGen 验证规格

以相反源电平区分选错源，以第二至第四沿区分早放和迟放，以扫描与背景不同值识别旁路失效。均为待测的数字端口候选行为。生产许可与独立时序判据仍有缺口，由设计方补本版协议后复核。无握手或背压。

```yaml
kind: verification
dut: ResetGen
scenarios:
- id: S-SELECT
  requirement: FC-SELECT
  stimulus: 复位控制器先置 reset 初始化，再稳定驱动 reset、dft_mode、dft_lgc_rst_n 和 dft_scan_mode，两模式分别使两源相反，翻转非选源再置位选源
  expected: 正常模式由高有效 reset 置位，DFT 模式由低有效 dft_lgc_rst_n 置位，非选源变化无效
  oracle: 依据推断规则以输入事件计龄和真值表建模，不读内部状态，独立合同缺失
  completion: 接收端在电平稳定后和每个 clock 上升沿后比较 o_reset，按模式真值表检查非选源不改变释放值，置位当相即高，缺任一采样即失败，独立合同待补，最终撤销四沿结束
  status: active
- id: S-RELEASE
  requirement: FC-RELEASE
  stimulus: 复位控制器先置 reset 初始化，再稳定驱动 reset、dft_mode、dft_lgc_rst_n 和 dft_scan_mode，撤销后在第二沿后重新置位再连续撤销四沿
  expected: 有效源撤销后保持两沿，第三沿释放，再次置位重启等待
  oracle: 依据推断规则以输入事件计龄和真值表建模，不读内部状态，独立合同缺失
  completion: 接收端在电平稳定后和每个 clock 上升沿后比较 o_reset，从最后有效事件计龄，前两沿高第三及第四沿低，缺任一采样即失败，独立合同待补，最终撤销四沿结束
  status: active
- id: S-SCAN
  requirement: FC-SCAN
  stimulus: 复位控制器先置 reset 初始化，再稳定驱动 reset、dft_mode、dft_lgc_rst_n 和 dft_scan_mode，扫描覆盖正常源，切换低有效输入并在释放后退出
  expected: 扫描时直接输出 dft_lgc_rst_n 反相，退出后恢复同期复位历史
  oracle: 依据推断规则以输入事件计龄和真值表建模，不读内部状态，独立合同缺失
  completion: 接收端在电平稳定后和每个 clock 上升沿后比较 o_reset，旁路期按低有效极性检查，退出当相按隐藏的连续撤销沿数检查，缺任一采样即失败，独立合同待补，最终撤销四沿结束
  status: active
behavior_matrix:
- id: M-00
  scenario: S-SELECT
  checkpoint: CK-SELECT
  outcome: 非选源隔离
  status: planned
- id: M-01
  scenario: S-SELECT
  checkpoint: CK-SELECT
  outcome: 选源立即置高
  status: planned
- id: M-10
  scenario: S-RELEASE
  checkpoint: CK-RELEASE
  outcome: 撤销首两沿保持
  status: planned
- id: M-11
  scenario: S-RELEASE
  checkpoint: CK-RELEASE
  outcome: 第三沿及后续低
  status: planned
- id: M-12
  scenario: S-RELEASE
  checkpoint: CK-RELEASE
  outcome: 重置重启等待
  status: planned
- id: M-20
  scenario: S-SCAN
  checkpoint: CK-SCAN
  outcome: 扫描直接高
  status: planned
- id: M-21
  scenario: S-SCAN
  checkpoint: CK-SCAN
  outcome: 扫描直接低
  status: planned
- id: M-22
  scenario: S-SCAN
  checkpoint: CK-SCAN
  outcome: 退出恢复历史
  status: planned
```
