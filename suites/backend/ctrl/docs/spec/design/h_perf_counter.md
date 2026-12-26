# HPerfCounter — Design spec

验证侧合同，待设计方确认。`public-9b0eeb0a5` / DefaultConfig。

## 职责与上下游

`Frontend.scala:293` 在事件表前置 noEvent，`HPerfMonitor.sv:169` 起八个 `hpc` 实例共享事件表，
各自接一项配置。本 top 输出的是一个组合增量，不做累计、地址译码或特权抑制。

## 接口、配置与合法输入

本变体有 26 个 6 位输入，索引从 1 起，0 固定为零。64 位配置低 40 位从低到高四个 10 位索引，
仅承诺 0..26，允许重复。随后是三组 5 位算子，取 0/1/2/4；[57:55] 保留为零，
[63:58] 的 OF 和 inhibit 不是这里的门控。输入每沿可换，无复位、无 ready/valid。

## 行为要求、时序与并发

- HPC-01：四个槽各从同拍事件表取值，零源、边界源、重复源均参与运算。
- HPC-02：槽 0/1 用算子 0，槽 2/3 用算子 1，再以算子 2 合并两组。
  0/1/2/4 分别为按位 OR/AND/XOR 与模 64 加法；不饱和、不产生第七位。
- HPC-03：以采入为第一沿，第二沿保存两组，第三、四沿为性能事件输出寄存，第四沿后检查。
  复用吞吐为每沿一组，无需稳定保持至结果返回。

## 依据与待确认问题

`utility/HardwarePerfMonitor.scala:70` 的 HPerfCounter 与同文件 HasPerfEventInfos 给出分组及延迟；
`NewCSR/MachineLevel.scala` 的 OPTYPE 定义合法编码。只约束合法索引，不把 RTL 的索引截断或补零当越界规范。

## 切分与硬件绑定（2026-11-16）

逻辑身份：`ctrl/h_perf_counter`；生成 top：`HPerfCounter`。

源码位置：`utility/src/main/scala/utility/HardwarePerfMonitor.scala:46`。

实例样本：`XSTop.core_with_l2.core.frontend.inner_perfEvents_hpm.perfEvents_hpc`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
