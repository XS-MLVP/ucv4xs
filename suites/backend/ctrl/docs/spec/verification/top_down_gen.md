
# TopDownGen 验证规格

逐沿替代后端发射和访存统计源，无握手。以两域计数拆分和阈值相邻点区分截断及偏一，用相邻异值历史排查错拍，用缺失前缀和断链区分漏门控，用单满和双满排查与或错误。按影响事件的历史窗口划分，无关远期历史不作全排列。所有场景待测，端口模型只验证候选规则，生产约束和输出延迟待独立确认。

```yaml
kind: verification
dut: TopDownGen
behavior_matrix:
- id: M-EXEC-0
  scenario: SC-EXEC
  checkpoint: CK-EXEC
  outcome: 事件条件不成立时全宽输出0
  status: planned
- id: M-EXEC-1
  scenario: SC-EXEC
  checkpoint: CK-EXEC
  outcome: 事件条件成立时全宽输出1
  status: planned
- id: M-LOAD-0
  scenario: SC-LOAD
  checkpoint: CK-LOAD
  outcome: 事件条件不成立时全宽输出0
  status: planned
- id: M-LOAD-1
  scenario: SC-LOAD
  checkpoint: CK-LOAD
  outcome: 事件条件成立时全宽输出1
  status: planned
- id: M-STORE-0
  scenario: SC-STORE
  checkpoint: CK-STORE
  outcome: 事件条件不成立时全宽输出0
  status: planned
- id: M-STORE-1
  scenario: SC-STORE
  checkpoint: CK-STORE
  outcome: 事件条件成立时全宽输出1
  status: planned
- id: M-L1-0
  scenario: SC-L1
  checkpoint: CK-L1
  outcome: 事件条件不成立时全宽输出0
  status: planned
- id: M-L1-1
  scenario: SC-L1
  checkpoint: CK-L1
  outcome: 事件条件成立时全宽输出1
  status: planned
- id: M-L2-0
  scenario: SC-L2
  checkpoint: CK-L2
  outcome: 事件条件不成立时全宽输出0
  status: planned
- id: M-L2-1
  scenario: SC-L2
  checkpoint: CK-L2
  outcome: 事件条件成立时全宽输出1
  status: planned
- id: M-L3-0
  scenario: SC-L3
  checkpoint: CK-L3
  outcome: 事件条件不成立时全宽输出0
  status: planned
- id: M-L3-1
  scenario: SC-L3
  checkpoint: CK-L3
  outcome: 事件条件成立时全宽输出1
  status: planned
scenarios:
- id: SC-EXEC
  requirement: FC-EXEC
  stimulus: 上游在 clock 上升沿前稳定 int/fp 发射与 topDownInfo，四拍总数4无访存后，两域拆分总数3和4，另压测31+1
  expected: 整数与浮点计数按自然数求和，小于4产生执行停顿，成立输出1，否则输出零
  oracle: 按 chisel.md 事件意图从输入历史查表，自然数总和分区，延迟为推断
  completion: 性能接收端每拍在 n+1 上升沿后核对 io_perf_0_value 单拍值，追加四拍总数4无访存，全通道无残留
  status: active
- id: SC-LOAD
  requirement: FC-LOAD
  stimulus: 上游在 clock 上升沿前稳定 int/fp 发射与 topDownInfo，四拍总数4无访存后，零发射后切换重放，与一次发射对照
  expected: 前拍低发射且两个 issued 均低，本拍 replayAllocate 时产生 load，成立输出1，否则输出零
  oracle: 按 chisel.md 事件意图从输入历史查表，无发射历史与重放配对，延迟为推断
  completion: 性能接收端每拍在 n+1 上升沿后核对 io_perf_1_value 单拍值，追加四拍总数4无访存，全通道无残留
  status: active
- id: SC-STORE
  requirement: FC-STORE
  stimulus: 上游在 clock 上升沿前稳定 int/fp 发射与 topDownInfo，四拍总数4无访存后，交替 noStoreIssued 后一次发射，遍历两满位
  expected: 仅取 n-2 拍的 noStoreIssued 高、前拍低发射且任一 issued 高、本拍 sqFull 或 sbFull 产生 store，成立输出1，否则输出零
  oracle: 按 chisel.md 事件意图从输入历史查表，按两拍前标记与满位集合判定，延迟为推断
  completion: 性能接收端每拍在 n+1 上升沿后核对 io_perf_2_value 单拍值，追加四拍总数4无访存，全通道无残留
  status: active
- id: SC-L1
  requirement: FC-L1
  stimulus: 上游在 clock 上升沿前稳定 int/fp 发射与 topDownInfo，四拍总数4无访存后，空发射后重放并开关一级
  expected: 本拍 load 事件与 l1Miss 同时成立产生一级缺失，成立输出1，否则输出零
  oracle: 按 chisel.md 事件意图从输入历史查表，连续缺失深度至少1且发生加载阻塞，延迟为推断
  completion: 性能接收端每拍在 n+1 上升沿后核对 io_perf_3_value 单拍值，追加四拍总数4无访存，全通道无残留
  status: active
- id: SC-L2
  requirement: FC-L2
  stimulus: 上游在 clock 上升沿前稳定 int/fp 发射与 topDownInfo，四拍总数4无访存后，重放下切换一级且二级置位
  expected: 一级事件与 l2Miss 同时成立产生二级缺失，成立输出1，否则输出零
  oracle: 按 chisel.md 事件意图从输入历史查表，连续缺失深度至少2且发生加载阻塞，延迟为推断
  completion: 性能接收端每拍在 n+1 上升沿后核对 io_perf_4_value 单拍值，追加四拍总数4无访存，全通道无残留
  status: active
- id: SC-L3
  requirement: FC-L3
  stimulus: 上游在 clock 上升沿前稳定 int/fp 发射与 topDownInfo，四拍总数4无访存后，重放下三级全置与缺二级对照
  expected: 二级事件与 l3Miss 同时成立产生三级缺失，成立输出1，否则输出零
  oracle: 按 chisel.md 事件意图从输入历史查表，连续缺失深度为3且发生加载阻塞，延迟为推断
  completion: 性能接收端每拍在 n+1 上升沿后核对 io_perf_5_value 单拍值，追加四拍总数4无访存，全通道无残留
  status: active
```
