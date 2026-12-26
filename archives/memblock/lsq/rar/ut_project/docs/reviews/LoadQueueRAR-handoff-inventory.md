
# LoadQueueRAR handoff_inventory

```yaml
kind: handoff_inventory
dut: "LoadQueueRAR"
items:
- id: open-1-exit-mode
  state: external
  source: ut_project/docs/spec/design/LoadQueueRAR.md#待用户确认项
  observation: OPEN-1 未定：用户指令要求构建 Toffee UT、运行仿真、验证功能与覆盖并报告已验证结果与局限，未明确选择模式 A（要求硬件通过）还是模式 B（允许披露未完成范围的报告交付）。
  owner: 用户/任务负责人
  missing_input: 明确的退出模式与硬件 PASS 要求或有限报告交付授权
  impact: 决定交付结论是继续阻塞于未确认合同，还是按已披露范围的 INCOMPLETE 报告交付；当前保持 INCOMPLETE。
- id: open-2-config-version
  state: external
  source: ut_project/docs/spec/design/LoadQueueRAR.md#待用户确认项
  observation: OPEN-2 未定：本闭包按 96 项 RAR、3 查询 lane、LQ=120、ROB=160、PAddr=48 参数域核对，缺少设计/配置基线与版本清单的独立确认。
  owner: 设计 owner/用户
  missing_input: 目标配置基线或版本清单，确认当前生成 RTL 闭包即目标配置
  impact: 决定参数域、覆盖分母与 expected 的有效范围是否与目标产品一致。
- id: open-3-confirmed-source
  state: external
  source: ut_project/docs/spec/design/LoadQueueRAR.md#待用户确认项
  observation: OPEN-3 未关闭：document_mode=derive，启动时未提供独立输入文档，UTProject(action="inspect") 返回 documents={}，12 条 requirements
    均为 inferred/open；验证侧 expected 仅由生成 RTL、Scala 源码与候选资料推导。
  owner: 设计 owner/用户
  missing_input: 设计 owner 批准的独立需求/接口合同文档（带版本、路径与条款），可登记为 confirmed 来源
  impact: 全部 12 条 requirements 无法升级为 confirmed，无法构成独立正确性证明，交付状态保持 INCOMPLETE。
- id: open-4-release-window
  state: external
  source: ut_project/docs/spec/design/LoadQueueRAR.md#待用户确认项
  observation: OPEN-4 未关闭：当前生成 SV 中 release2Cycle_valid_REG/bits 仅一级寄存（LoadQueueRAR.sv:7770-7772），与验证侧资料所称两级 release2Cycle
    描述冲突；静态候选 S-RELEASE-WINDOW-1 动态实验（results/20261225T171412Z-afdd152a，当前全量中同节点亦 PASS）确认实测拍距 0/1 置 released、2/3 不置位，与当前 RTL
    一级窗口一致，但缺权威合同而不能改标 rtl 或 ruled-out。
  owner: 设计 owner
  missing_input: 权威 release 窗口合同及对当前 RTL 与验证侧描述冲突的裁定
  impact: RAR-RELEASE、S-RELEASE-INIT 与 S-HASH-COLLISION 的分配窗口预期只能按候选窗口记录，相关 gap 保持 open，S-RELEASE-WINDOW-1 保持 unconfirmed。
- id: open-5-coverage-scope
  state: external
  source: ut_project/docs/spec/design/LoadQueueRAR.md#待用户确认项
  observation: OPEN-5 未关闭：当前已按运行时配置的 99/99/90 原生阈值完成采集与审阅（审阅 complete、有效覆盖达标、61 个零点逐项 justified），但设计规格的覆盖目标与允许排除范围仍标为候选待确认。
  owner: 用户/负责人
  missing_input: 确认覆盖目标判据与允许排除范围（例如是否要求特定指标 100%、哪些零点属于有依据不适用）
  impact: 当前覆盖审阅与配置阈值满足，但若负责人要求不同范围需重审阈值、排除依据和覆盖验收结论。
- id: open-6-oracle-boundary
  state: external
  source: ut_project/docs/spec/design/LoadQueueRAR.md#待用户确认项
  observation: OPEN-6 未关闭：独立模型 LoadQueueRARModel 由本轮验证侧按规格候选合同编写，未读取 DUT 内部状态；其允许的独立 oracle 来源与共享设施边界未获用户/负责人确认。
  owner: 用户/负责人
  missing_input: 对独立参考模型允许来源与共享设施边界的确认（不得读取 DUT 内部或导入其他工程领域模型）
  impact: oracle 的独立性与可接受性保持未确认，不能在无进一步确认时宣称独立正确性证明已完成。
- id: open-7a-cam-write-latency
  state: external
  source: ut_project/docs/spec/design/LoadQueueRAR.md#观察点精度与缺口（observation-precision）
  observation: OPEN-7/CAM 延迟未关闭：当前闭包 DelayN_159/DelayNWithValid_14/17 为零延迟透传，LqPAddrModule 的 data_i 在分配边沿写入，查询组合比较可在下一采样边沿匹配；LoadQueueRAR.scala:124
    注释称 PAddr write needs 2 cycles，两者冲突。静态候选 S-CAM-LATENCY-1 实测 N+1/N+2 均可见，保持 unconfirmed。
  owner: 设计 owner
  missing_input: 权威 CAM 写入延迟合同（零延迟或 2 拍），或提供带文档延迟参数的对照构建
  impact: RAR-HASH/S-HASH-ENCODE/S-ALLOC-WRITE 的 CAM 延迟预期只能按零延迟候选记录，S-CAM-LATENCY-1 保持 unconfirmed。
- id: open-7b-reset-cleanup-warmup
  state: external
  source: ut_project/docs/spec/design/LoadQueueRAR.md#观察点精度与缺口（observation-precision）
  observation: OPEN-7/OBS-5 未关闭：异步复位仅覆盖 allocated/released/lastCanAccept（LoadQueueRAR.sv:4586-4783），uop、release2Cycle、revoke
    历史、REG_i、resp_valid、perf 等位于无复位 always 块（5753-9919）。静态候选 S-RESET-PIPE-1 实测 warmup=0 首拍 perf1 残留、warmup>=2 候选域内首拍干净，保持
    unconfirmed。
  owner: 设计 owner
  missing_input: reset 权威清理范围与复位释放后最小暖机拍数合同
  impact: RAR-RESET、S-RESET-WARMUP、S-IDLE-WARMUP 与 S-PERF/S-NUKE-RESP 复位后首拍预期只能按候选模型观察，未确认清理范围保持 gap，S-RESET-PIPE-1 保持 unconfirmed。
- id: obs-1-validcount
  state: external
  source: ut_project/docs/spec/design/LoadQueueRAR.md#观察点精度与缺口（observation-precision）
  observation: OBS-1 未关闭：validCount（PopCount(allocated)）未从生成 top 导出（LoadQueueRAR.sv:46-103），接收消费者 LoadQueue.io.rarValidCount
    的真实接口合同缺失；当前仅能由公开 ready/lqFull/resp/perf 与独立输入账本间接推证 allocated/lqFull 阈值。
  owner: 设计 owner/上层 LoadQueue 负责人
  missing_input: 在 LoadQueue 集成层导出 validCount 的观测途径，或确认公开端口推证足以替代的权威消费者合同
  impact: 不能直接断言 allocated 计数或槽位号，也不能将内部 validCount 作为 expected；容量场景的直接计数观察保持缺口。
- id: obs-2-internal-state
  state: external
  source: ut_project/docs/spec/design/LoadQueueRAR.md#观察点精度与缺口（observation-precision）
  observation: OBS-2 未关闭：allocated[95:0]、released[95:0]、FreeList 位图/槽号与 CAM data_i 无公开端口；当前所有判断由公开 ready/lqFull/resp/revoke
    与正负 probe 按身份推证，不将内部信号作 expected。
  owner: 设计 owner
  missing_input: 内部状态观测手段，或由权威合同确认仅以公开 probe 与复用重初始化间接裁定内部状态的验收方式
  impact: 撤销只清 allocated、不改 uop/CAM/released 内容等内部语义只能间接核对，不能直接证明内部内容未变。
- id: freelist-recycle-priority-ptr-params
  state: external
  source: ut_project/docs/spec/verification/LoadQueueRAR.md#未分类项、残余与未决
  observation: 未确认语义保持 gap：FreeList 回收流水延迟模型（window/refill 参数）、同拍多原因释放与同拍新旧边界优先级、revoke 与当前新分配重叠优先级、RobPtr/LqPtr 类型定义（闭包未含类型源码）与参数版本均缺独立确认；当前以候选账本与实测校准记录。
  owner: 设计 owner/上游 RobPtr/LqPtr 负责人
  missing_input: FreeList 回收延迟与同拍优先级权威规则，以及 RobPtr（160 项环且 former/latter）与 LqPtr（120 项非 2 幂环）类型定义/参数版本
  impact: RAR-AGE、RAR-DRAIN、RAR-REVOKE、RAR-CAPACITY、RAR-RACE 的候选预期与回收延迟模型差异保留 gap，不能宣称这些边界语义已经确认。
scope_review: 已对照当前签名全量 results/20261225T180405Z-1afcac62（full_selection=true，当前完整运行 53 节点：45 功能候选 + 8 selftest，无失败节点；functional
  coverage 12/12 达标；native line/branch/toggle 已采集且审阅 complete，剩余零点均 justified、无 gap_points）核对报告、覆盖审阅、静态候选与设施首错。当前无失败 nodeid，故不建
  CASE/BUG。余项全部是缺少设计 owner/用户权威输入才能关闭的 OPEN/OBS 合同缺口，已逐项登记为 external；未将 inferred/open/unconfirmed 写为 PASS。
run: results/20261225T180405Z-1afcac62
schema_version: 2
```
