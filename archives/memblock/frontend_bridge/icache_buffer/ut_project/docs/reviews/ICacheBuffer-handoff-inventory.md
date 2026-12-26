
# ICacheBuffer 交接清单

## 当前全量与待确认事项

已复核当前签名全量 results/20261225T124941Z-741576f1（34 PASS / 0 FAIL / 0 UNCERTAIN，full_selection=true，seed=526302）。原生覆盖审阅 state=complete、gaps=[]、unreviewed_total=0，功能覆盖 8/8 组 100% 达标，无失败节点或已签发问题报告。以下事项为当前仍未获得独立依据的残余，保留为 external，不因登记残余而视为已验证。

```yaml
kind: handoff_inventory
schema_version: 2
dut: ICacheBuffer
run: results/20261225T124941Z-741576f1
scope_review: 已核对当前全量的用例结果、功能覆盖、原生覆盖审阅（line/branch/toggle）及 stage_evidence 综合复核；无 native_gaps 阻塞项，残余为缺少独立合同或消费者定义的未证明范围。
items:
  - id: req-inferred-contracts
    state: external
    source: ut_project/docs/spec/design/ICacheBuffer.md#待确认问题
    observation: R-A-FORWARD、R-A-CONST、R-A-PASSTHRU、R-A-BUFFER、R-D-FORWARD、R-D-FIELDS、R-D-BUFFER、R-CHANNEL-INDEPENDENCE 的 basis 均为 inferred，TLBuffer 容量、时延、背压与保序合同未由独立文档确认
    owner: 设计负责人
    missing_input: 带版本号的 TLBuffer 接口/行为合同（容量、时延、背压与保序语义）
    impact: 所有 inferred 行为要求不能升级为 confirmed，交付保持 INCOMPLETE
  - id: internal-unobserved-fields
    state: external
    source: ut_project/docs/spec/design/ICacheBuffer.md#可观察性与残余
    observation: A 通道 mask/data 与 D 通道 param/size/sink 在顶层未导出且无消费者合同（A-INTERNAL-MASK-DATA、D-INTERNAL-PARAM-SIZE-SINK）
    owner: 上游/下游消费者合同负责人
    missing_input: 明确这些字段是否属于本层消费者义务及合法观察/导出方式
    impact: 无法通过合法顶层端口独立比较这些字段
  - id: reset-contract
    state: external
    source: ut_project/docs/spec/design/ICacheBuffer.md#待确认问题
    observation: R-RESET 为 open，在途复位生效沿、取消/保留语义与复位期间 IO 义务未确认（RESET-INFLIGHT）
    owner: 设计负责人
    missing_input: 复位合同（同步/异步、在途事务处置、复位期间 IO 约束）
    impact: 在途复位场景无法定义独立 expected，不计为已验证
  - id: capacity-and-full-candidates
    state: external
    source: ut_project/docs/spec/design/ICacheBuffer.md#待确认问题
    observation: A 通道候选容量 4/满条件与 D 通道 full 不可达/out.d ready 恒 1 为 RTL 结构推断，仅作观测未当确认 oracle
    owner: 设计负责人
    missing_input: 确认缓冲深度、满条件与 D 满状态可达性
    impact: A-BUFFER/D-BUFFER 精确容量与满可达性保持 gap，不宣称确认
  - id: legal-input-domain
    state: external
    source: ut_project/docs/spec/design/ICacheBuffer.md#接口、单位与合法输入域
    observation: 上游/下游 producer-consumer 合同为 TODO，合法输入域保持 open
    owner: 上游/下游接口负责人
    missing_input: producer/consumer 接口合同与合法输入域定义
    impact: 场景前置条件依据仍为 inferred/open
  - id: out-of-domain-system
    state: external
    source: ut_project/docs/spec/verification/ICacheBuffer.md#场景、行为矩阵与独立判据
    observation: OOD-UPSTREAM-PROTOCOL 与 OOD-DOWNSTREAM-RESPONSE 出域，系统级协议/仲裁由 L1I/L2 上层承接
    owner: 系统/协议层验证负责人
    missing_input: 上层承接层的真实验证结果
    impact: 本层不覆盖上游协议合法性、响应匹配/outstanding 与跨通道系统仲裁
```

- 上述事项均为外部依赖或未证明范围，不是验证侧可自行补测的缺口；当前原生覆盖无 native_gaps，功能覆盖无缺口。
