# TopDownGen — Design spec

验证侧合同，待设计方确认。`public-9b0eeb0a5` / DefaultConfig。

## 职责与上下游

`Backend.scala:662` 汇集整数和浮点发射、已对齐的访存阻塞信息，向性能监视器提供六项增量。
向量侧接零，在该 RTL 中消去。上游延迟不应在 DUT 事务中再次加入。

## 接口、配置与合法输入

`DataPath.scala:809` 与 `FltRegionModule.scala` 用前一周期 fire 的 OR 和 PopCount 给出各自
issued 与 5 位计数，因此二者须一致；整数 noStoreIssued 则来自当前 fire，其反值为真时，
下一拍整数计数必须非零。没有复位/使能；6 个输出各宽 6 位，仅低位表达布尔增量。

## 行为要求、时序与并发

令连续四个上升沿为 A、B、C、D，D 后读出以下事件（次序同端口 0..5）：

- TD-01：C 的整数与浮点计数之和小于 4 则执行停顿，求和不得截成 5 位。
- TD-02：B 没有发射且 C 有 replayAllocate 则为任意 load 停顿。
- TD-03：B 合计 1..3 且 A 无 store 发射，C 的 SQ 或 SB 满则为 store 停顿。
- TD-04：load 停顿且 C 的 L1、L1+L2、L1+L2+L3 分别全 miss，产生三级前缀事件。

## 依据与待确认问题

阈值见 `Parameters.scala:313`；归因见 `TopDownGen.scala:9`；两级输出见
`utility/HardwarePerfMonitor.scala` 的 HasPerfEvents。未定义上电初值，不向第一拍填入假定历史。

## 切分与硬件绑定（2026-11-16）

逻辑身份：`ctrl/top_down_gen`；生成 top：`TopDownGen`。

源码位置：`src/main/scala/xiangshan/backend/TopDownGen.scala:9`。

实例样本：`XSTop.core_with_l2.core.backend.inner_topDownMod`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
