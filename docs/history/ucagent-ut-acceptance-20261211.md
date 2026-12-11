# UCAgent UT 入库验收 · 2026-12-11

基线：`public-292ba8ef6 / DefaultConfig`，香山
`292ba8ef6aa8095595a480d08030cbfbd1947259`。只统计 ToffeeUT 的
`succeeded / accepted`；不把 RTL2Spec、取消、排队或执行中的任务计为 UT 交付。
8800 有 13 条，8801 有 5 条，按 DUT 去重共 16 个。此前已有 7 个 DUT；
本轮新增 9 个，BusErrorUnit 原 task60 和 SinkC task81/86 不重复计入。

| Master / 任务 | DUT | 仓库复验（seed 1） | 产品语义 |
| --- | --- | --- | --- |
| 8800 / 87 | [LCredit2Decoupled](../../suites/cache/l2/docs/spec/verification/l_credit2_decoupled.md) | 51 PASS，14 UNCERTAIN | INCOMPLETE |
| 8800 / 92 | [StashPrefetcher](../../suites/cache/l2/docs/spec/verification/stash_prefetcher.md) | 72 PASS | INCOMPLETE |
| 8800 / 97 | [L2 Slice 0 MBIST](../../suites/soc/mbist/docs/spec/verification/l2_slice0_pipeline.md) | 186 PASS | INCOMPLETE |
| 8800 / 116 | [Decoupled2LCredit](../../suites/cache/l2/docs/spec/verification/decoupled2_l_credit.md) | 33 PASS | INCOMPLETE |
| 8801 / 1 | [L2 Slice 2 MBIST](../../suites/soc/mbist/docs/spec/verification/l2_slice2_pipeline.md) | 25 PASS | INCOMPLETE |
| 8801 / 2 | [L2 Slice 3 MBIST](../../suites/soc/mbist/docs/spec/verification/l2_slice3_pipeline.md) | 51 PASS | INCOMPLETE |
| 8801 / 3 | [RXRSP](../../suites/cache/l2/docs/spec/verification/rxrsp.md) | 24 PASS | INCOMPLETE |
| 8801 / 4 | [TXSNP](../../suites/cache/llc/docs/spec/verification/txsnp.md) | 30 PASS | INCOMPLETE |
| 8801 / 5 | [IntBuffer](../../suites/soc/plic/docs/spec/verification/int_buffer.md) | 20 PASS | INCOMPLETE |

## 验收口径

- 9 个 DUT 各保留唯一 schema2 testbench、设计主规格、验证主规格和来源清单，
  四类产物的路径与哈希见 [门检记录](ucagent-ut-acceptance-20261211.json)。
  逐节点复验共 492 个 PASS、14 个 UNCERTAIN，结果与签名交付一致；
  同时逐文件验证 Master 锁定 RTL 与仓库 DUT 构建闭包的 SHA-256 一致。
  9 个新交付的 Master 收据共核对 1,731 项原始归档文件。
- 逐 DUT 清单保留不同端口的 Master/client 身份、RTL2Spec 或 derive 路径、节点对照、
  归档输入与正文哈希、原生覆盖原始/判定结果及独立仓库复验。Slice 2/3 的旧版 task99/100
  已取消，未继承验证信用；5 个新版任务的历史补证与已验收快照分开留档。
- 签名功能覆盖 100% 只涵盖已登记计分项，不覆盖 OPEN 或主动排除的场景。
  RXRSP/TXSNP 的分支不适用，不记为 100% 分支覆盖；生成包装的 DPI finish
  行保留在原始计数中。Slice 0/3 的历史签名回执没有逐例波形，
  仓库复验产物不能追认成历史波形。硬件语义仍为 `INCOMPLETE`。
- BusErrorUnit task60 的签名、运行 ID 和交付摘要哈希与原清单相同，只补归档索引。
  仓库当前归并包在固定宿主环境复验 303 PASS；未启用本机 libc++/SWIG 兼容设置时，
  迭代器转换在进程内中止，失败日志保留。该问题不归为 RTL 缺陷。
- L2 pytest 根不再在收集时载入 MMIOBridgeEntry 的原生库；其夹具延迟到实际运行时加载，
  避免独立选跑其他 DUT 依赖未构建的库。MMIOBridgeEntry 复验 184 PASS，
  原清单保留前一版 fixture 哈希及本次新哈希。

## 补证及边界

- **LCredit2Decoupled**：任务包装器的层次名与仓库 Picker 包不同。
  仓库直接绑定 `queue.io_count`，它是 `LCredit2Decoupled.sv` 中父级
  `_queue_io_count` 的驱动端，不从参考模型合成观测。14 条 UNCERTAIN
  保留三地址来源、FIFO 歧义与独立生产者/消费者合同的边界。
- **StashPrefetcher**：保留 Arm CHI E.b §7.3 与锁定 XSCache 的提示、发送、完成边界。
  任务的 QoS/TgtID 常量审阅附有正负对照、包装同名网映射及逐点选择器
  的原始哈希。原始翻转与审阅后的有效分母分开；不能以地址匹配或 Comp
  推断实际缓存填充、系统地址合法域、公平性或跨复位隔离。
- **MBIST Slice 0/2/3**：锁定 Utility `MbistPipeline.scala:191-214,255-271` 及
  XSCache `CoupledL2.scala:1058-1072` 区分叶级采样、两路地址/字宽转换、
  组合 ACK 与系统完成。Slice 2/3 补证覆盖低相复位与保留读回；Slice 3 的
  重复场景由场景声明 UID，不读取 agent 私有计数。内存真实访问、ACK 消费、
  读回身份、系统复位及控制器接线仍未由本轮证明。
- **RXRSP/TXSNP**：Arm CHI E.b 附录 A.2、A.4 给出字段合法域。
  叶级只验证 RXRSP 的 TxnID 投影和字段映射、TXSNP 的 valid/ready 与地址/字段投影。
  信用、交易匹配、父级路由和消费完成仍需集成实测。
- **IntBuffer**：`XSTop.sv:2045-2058` 确认 BEU 到默认单级缓冲及同域 ResetGen；
  `MemMisc.sv:3889-3892`、`TLPLIC.sv:2034-2040` 确认 PLIC 接收端和
  LevelGateway 64。RISC-V PLIC 的电平触发 gateway 规则约束父级测试，
  不证明当前叶级输出已经被 gateway 消费。板级脉宽、上电与 CDC、完整
  pending/claim/complete 路径保持开放。

## 仓库检查

`ucv check all`、`ucv modules check`、资产审计、严格布局审计及
skill/framework 检查通过。在固定宿主环境执行根测试，503 PASS。
复审 16 个已登记 DUT，全部 `ucv accept` PASS，共留档 64 项产物哈希。
事务边界加严审计在本次 9 个新 DUT 未发现静态越界；全仓仍有 Queue
的 23 处环境内部访问及 LSQ 的 3 处引脚层表达式，不把全仓检查记作全绿。

本记录证明工作区产物验收和独立复跑，不是对外发布或产品签核。
原归档、波形和日志继续留在任务/运行存储中，不纳入 Git。
