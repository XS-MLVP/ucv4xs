
# PhysicalStoreQueue 交接清单

## 当前全量与待确认事项

已核对当前签名全量 results/20261226T035330Z-c65dd2e1 的用例结果、缺陷报告与覆盖审阅；原生行覆盖两个零点为 wrapper harness justified，功能覆盖目标达成。保留真实 FAIL 与 inferred/open 残余，不将验证交付等同于硬件通过。

```yaml
kind: handoff_inventory
schema_version: 2
dut: PhysicalStoreQueue
run: results/20261226T035330Z-c65dd2e1
scope_review: 当前签名全量 73 PASS / 2 FAIL（功能候选 48 PASS / 2 FAIL，selftest 25 PASS）；功能覆盖 15 组 100% 达成；原生 line 9234/9236（2 个 wrapper harness 零点 justified）、branch 830/830、toggle 45855/45855；line_coverage/random/groups/checkpoints/refine audit 通过；两失败节点各有当前 run 的 open CASE 与同轮波形证据。
items:
  - id: current-full-and-coverage
    state: done
    source: ut_project/docs/README.md
    result: 当前签名全量 results/20261226T035330Z-c65dd2e1 已汇总，73 PASS / 2 FAIL；功能覆盖 100%，原生覆盖审阅完整，两个失败节点分别由 BUG-001-CASE-003 与 BUG-002-CASE-003 记录。
  - id: bug-001-writeback-hold-contract
    state: external
    source: ut_project/docs/bugs/open/BUG-001-CASE-003-CBO写回背压第二拍错误位丢失当前全量复现/report.md
    observation: CBO denied/corrupt 写回背压第二拍 exceptionVec_19/7 由 1 变 0，当前全量 call FAIL；独立要求 PSQ-SPECIAL-WB 仍为 inferred/open，分类 unconfirmed。
    owner: 设计/接口负责人
    missing_input: 确认写回背压期间 valid 与完整 payload（含 exceptionVec_19/7）保持稳定直至 fire 的独立规格条款及对应 RTL 修复
    impact: BUG-001-CASE-003 无法关闭，硬件通过目标不能达成
  - id: bug-002-esb-port-order-contract
    state: external
    source: ut_project/docs/bugs/open/BUG-002-CASE-003-ESB端口1在端口0未就绪时提前出队当前全量复现/report.md
    observation: 两槽 allocated 时仅 req_1_ready=1、req_0_ready=0，端口 1 在端口 0 未 fire 时单独 fire 并携带 slot1 地址 0x82000；当前全量 call FAIL；独立要求 PSQ-DEQ-ESB 仍为 inferred/open，分类 unconfirmed。
    owner: 设计/接口负责人
    missing_input: 确认 EnterSbufferQueue 端口 1 valid/fire 对端口 0 fire 的依赖及 FIFO 交付顺序的独立规格条款与对应 RTL 修复
    impact: BUG-002-CASE-003 无法关闭，硬件通过目标不能达成
  - id: missing-independent-specs
    state: external
    source: ut_project/docs/spec/verification/PhysicalStoreQueue.md
    observation: 27 条 requirement 全部仍为 inferred/open；derive 模式启动时未提供独立输入文档，不能将 RTL 或本轮自写文档作为 confirmed 依据。
    owner: 设计/接口负责人
    missing_input: 带版本的独立设计/协议规格文档（含接口、复位、写入、转发、出队、恢复、容量等合同）
    impact: 所有 requirement 只能保持 inferred/open，失败分类保持 unconfirmed，无法完成硬件验收
  - id: uqpair-dynamic-experiment
    state: ready
    source: ut_project/docs/reviews/PhysicalStoreQueue-static-review.md
    observation: 静态候选 S-DEQ-UQPAIR-1 尚无 deqCount=2 且 cross16B 位于 deqPtrExt_1 的合法动态实验，UQ allocated/enqPtr 泄漏未验证。
    next_action: 构造 slot X 普通项 + slot X+1 跨页 cross16B 项同拍 deqCount=2，逐拍核对 unalignQueueReq ready、UQ 第二页消费与 forwardInvalid/后续 ready，并与独立 UQ 占用账本比较。
  - id: forward-cross16-producer-contract
    state: external
    source: ut_project/docs/reviews/PhysicalStoreQueue-static-review.md
    observation: S-FWD-X16-1 与 S-DEQ-UNCX16-1 的跨 16B load 查询域及 NC/IO 跨 16B store producer 合法性缺少独立合同，无法判定截断/单请求是否在合法域外。
    owner: LoadUnit/StoreUnit 接口负责人
    missing_input: 跨 16B load 查询域与重放义务合同；非 cacheable/IO store 是否允许跨 16B 的 producer 合同
    impact: 两个候选保持 unconfirmed，不能确认或排除 RTL 缺陷
  - id: reset-phase-contract
    state: external
    source: ut_project/docs/reviews/PhysicalStoreQueue-static-review.md
    observation: S-FWD-RESET-1、S-PSQ-STARE-1、S-PSQ-RSTOUT-1 涉及异步复位脉宽/相位与启动未知窗口，缺独立复位相位合同。
    owner: 设计负责人
    missing_input: 复位生效沿、最小脉宽及复位后启动窗口的独立合同
    impact: 复位后陈旧状态是否违约无法确认，候选保持 unconfirmed
  - id: redirect-commit-contract
    state: external
    source: ut_project/docs/reviews/PhysicalStoreQueue-static-review.md
    observation: S-PSQ-CANCEL-1 涉及 redirect 取消已 committed 槽且可能带陈旧 handleFinish 的组合，缺 redirect/commitPtr 合法关系与 committed 取消例外规则。
    owner: 设计负责人
    missing_input: redirect 与 commitPtr 合法关系、committed 槽位于 keepRange 外及 handleFinish 组合的独立合同
    impact: 候选保持 unconfirmed，不能确认或排除提前释放缺陷
```