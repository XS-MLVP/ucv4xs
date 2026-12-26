# ResetGen — Design spec

验证侧合同，设计方尚未签核。复核对象为 `public-9b0eeb0a5` 的 DefaultConfig。

## 职责与上下游

`utility/src/main/scala/utility/ResetGen.scala:28` 定义异步置位、同步释放的复位源。
`src/main/scala/top/Top.scala:333` 用它同步系统复位，另有 JTAG、RTC 和子树实例。
本切点不证明这些时钟域之间的顺序，也不证明物理同步器的亚稳态指标。

## 接口、配置与合法输入

`clock` 上升沿有效。`reset` 高有效，`dft_lgc_rst_n` 低有效。两个模式位各自独立，
`dft_mode` 选择内部复位源，`dft_scan_mode` 选择输出。均为一位二值输入；先给有效复位
建立已知前态，不假设上电寄存器内容。驱动在边沿之外稳定后采样，不模拟建立/保持时间。

## 行为要求、时序与并发

- RG1：普通模式只接受系统复位，DFT 模式只接受逻辑复位。选中源有效当下即置位，
  不需要上升沿；释放期间的再次置位（包括两个边沿之间的脉冲）重新开始计时。
- RG2：选中源持续无效，沿前输出保持复位，前两个上升沿后仍有效，第三个沿后释放，
  此后保持释放，直到再次置位。保持复位期间的边沿不计入释放延迟。
- RG3：扫描模式下 `o_reset` 立即等于逻辑复位，与内部源选择无关。内部计时仍继续；
  离开扫描时必须看到当前计时结果，而非进入扫描时的值。

## 依据与待确认问题

来源为上述 Scala 定义及其 `SYNC_NUM=3` 默认实例。生成的 `ResetGen.sv` 只导出
`o_reset`，不把被消除的 `o_raw_reset` 当作观察点。模式切换覆盖的是独立模块的数字行为，
不代表所有组合都由当前父级驱动。其他参数值、时钟毛刺和 DFT 系统协议待独立评审。

## 切分与硬件绑定（2026-11-16）

逻辑身份：`clock_reset/reset_gen`；生成 top：`ResetGen`。

源码位置：`utility/src/main/scala/utility/ResetGen.scala:28`。

实例样本：`XSTop.reset_sync_resetSync`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
