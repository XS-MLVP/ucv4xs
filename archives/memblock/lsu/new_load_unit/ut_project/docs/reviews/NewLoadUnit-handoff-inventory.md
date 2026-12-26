
# NewLoadUnit 交接清单

## 当前全量与待确认事项

已核对当前签名全量 results/20261226T081053Z-168ecd33 的用例结果、Checker 诊断、覆盖审阅（docs/reviews/NewLoadUnit-stage-evidence.md 的 line_coverage 与 review 条目）及设施自检：66 PASS / 0 FAIL / 0 uncertain（59 功能节点 + 7 环境自检），功能覆盖目标达标且原生覆盖审阅 state=complete，无必验 gap；docs/bugs/open 无 CASE 目录，无失败节点需逐例归因。下列均为需要外部权威输入或决定才能关闭的残余；当前没有验证侧可独立执行且尚未完成的修正。

```yaml
kind: handoff_inventory
schema_version: 2
dut: NewLoadUnit
run: results/20261226T081053Z-168ecd33
scope_review: "已核对当前签名全量的用例结果、失败清单、功能覆盖和原生覆盖审阅；无失败节点、无设施首错、无必验覆盖 gap，当前无 ready 的独立修正项。未闭合项均为缺少外部合同或签核的 inferred/open 残余。"
items:
  - id: r1-baseline-config
    state: external
    source: "ut_project/docs/spec/verification/NewLoadUnit.md#R1"
    observation: "提供文档含多个基线标识（public-a0c2a26cb/public-e716c7658/public-9b0eeb0a5 等），实际生成 NewLoadUnit.sv 头不含提交号，也无设计 owner 逐项签核记录；权威基线与 elaboration 配置不一致保持 open。"
    owner: "设计 owner / 提供方"
    missing_input: "与生成 RTL 一一对应的提交号、elaboration 配置及逐项签核的独立行为合同"
    impact: "全部 26 条 requirements 的 oracle 仅为 inferred/open，不能确认 RTL 违反已确认要求；所有 PASS 只表示候选判据通过。"
  - id: r2-output-count-273-276
    state: external
    source: "ut_project/docs/spec/verification/NewLoadUnit.md#R2"
    observation: "实际 NewLoadUnit.sv 顶层有 276 个 output 端口，design 摘要称父块 273 个输出全部被检查；S-PORT-01-STATIC/S-OBS-01-STATIC 记录 276 与 273 差异为 gap（OBS-11）。"
    owner: "提供方"
    missing_input: "273 vs 276 的逐组核对结论及是否全部 276 输出纳入检查的确认"
    impact: "输出检查范围未闭合，不能把 276 个输出全部已检查写成已验证。"
  - id: r3-load-subcontracts
    state: external
    source: "ut_project/docs/spec/verification/NewLoadUnit.md#未分类项、open 项回应与残余"
    observation: "工作区未提供 load-s0.md、load-s1.md、load-s2.md、load-s3.md、load-s4.md、load-datapath.md、load-arbiter.md、load_trigger 子合同、gaps/load_*.json、manifest/baseline.json、manifest/toolchain.json 与旧 testbenches/new_load_unit/；全部 oracle basis 为 inferred/open。"
    owner: "设计 owner / 提供方"
    missing_input: "带版本号的 load-* 子合同、gaps/manifest 与设计 owner 签核"
    impact: "48 个 active 场景仅按候选规则执行，不能宣称按独立合同 checked。"
  - id: r4-producer-consumer-domain
    state: external
    source: "ut_project/docs/spec/verification/NewLoadUnit.md#R4"
    observation: "LSQ/DCache/TLB/PMP/ROB/CSR producer/consumer 合法域不完整；端口压力只记边界不冒充生产可达，G-PORT legal_contract bin 保持未确认。"
    owner: "LSQ/DCache/TLB/PMP/ROB/CSR 接口合同负责人"
    missing_input: "各 producer 编码/许可/年龄/撤销合法域合同，或受限合法域与排除范围的确认"
    impact: "S-PORT-03-LEGAL、S-S0-02-ADDR、S-S0-03-REQ、S-REPLAY-*、S-TRIG-*、S-NUKE-02-STA 不能作为生产可达依据。"
  - id: r5-same-source-oracle
    state: external
    source: "ut_project/docs/spec/verification/NewLoadUnit.md#R5"
    observation: "独立 oracle 仅来自输入事务历史、设计摘要候选规则与静态端口清单（inferred）；缺独立 ISA/微架构语义与错误算法负对照所依据的权威条款。"
    owner: "设计 owner / 架构负责人"
    missing_input: "独立 ISA/微架构语义合同与量测/字段定义版本"
    impact: "同源 oracle 风险不能排除，需要独立依据与错误算法控制。"
  - id: r6-complex-timing-contract
    state: external
    source: "ut_project/docs/spec/verification/NewLoadUnit.md#R6"
    observation: "复杂时序、tail 环回与取消边界（S-RST-02-PIPE、S-TAIL-01、S-REPLAY-02-FAST、S-KILL-01-DELAY）依赖的时序/环回合同缺失；来源表 t2 与 3 个时钟沿注记冲突未确认。"
    owner: "设计 owner"
    missing_input: "流水拍位、tail 环回相位、fast replay 与延迟 redirect 的时序合同"
    impact: "这些场景只记录候选 reached，时序偏差不被承认为已确认检查。"
  - id: r8-history-not-reverified
    state: external
    source: "ut_project/docs/spec/verification/NewLoadUnit.md#R8"
    observation: "历史问题 LSU-HWPF-MISS-001、LSU-MATCHINV-CAUSE-001、LSU-S3-KILL-WB-001 在当前基线尚未归因闭合；软件预取写回历史 FAIL 未归因。"
    owner: "设计 owner / 历史问题归档方"
    missing_input: "历史失败日志/波形、原始配置与当前基线复验所需独立合同"
    impact: "不能以旧 PASS 替代当前复验，也不能把未归因历史问题标为关闭。"
  - id: r9-observation-and-coverage-boundary
    state: external
    source: "ut_project/docs/spec/verification/NewLoadUnit.md#R9"
    observation: "当前功能覆盖 14/14 组达标、原生覆盖审阅 complete 且无必验 gap；但 OBS-1..13 的观察精度与 producer 编码合同缺口仍未闭合，19 条 unconfirmed 静态候选没有独立动态证据。"
    owner: "提供方 / 消费者合同负责人"
    missing_input: "OBS-1..13 裁剪或消费者合同、producer 编码合同及静态候选所需独立预期"
    impact: "覆盖达标不关闭未观察范围，也不能把静态候选直接判为 RTL 缺陷或排除。"
  - id: obs-1-4-unexported-ports
    state: external
    source: "ut_project/docs/spec/design/NewLoadUnit.md#观察精度与未证明缺口"
    observation: "prefetchReq（OBS-1）、debugInfo/topDownInfo（OBS-2）、perfRobHeadPtr/perfLqHeadPtr/perfLqFull/perfMdpAddr（OBS-3）与 sourceExecuteFailRobHead（OBS-4）在生成 SV 顶层未导出。"
    owner: "顶层/提供方"
    missing_input: "确认裁剪依据或补充带这些端口的 RTL；消费者对性能/调试事件的定义"
    impact: "硬件预取请求注入及这些性能/调试/失败观察不可驱动或不可观察。"
  - id: obs-5-12-consumer-contracts
    state: external
    source: "ut_project/docs/spec/design/NewLoadUnit.md#观察精度与未证明缺口"
    observation: "exceptionVec 仅导出 10 位子集（OBS-5）、LQ cause bit7/12 恒 0（OBS-6）、V0 写回仅 64 位（OBS-7）、vldS3WakeUp_pdest 7 位（OBS-8）、ldout_toRob 无 vaddr/paddr/data（OBS-9）、tlb_req pmp_addr 语义未确认（OBS-10）、io_lqWrite 无 trigger 字段（OBS-12）。"
    owner: "ROB/LQ/向量 RF/向量 IQ/TLB/PMP 消费者与提供方"
    missing_input: "各消费者字段宽度/语义合同，或补充导出端口与 cause 7/12 定义"
    impact: "未导出位、高位裁剪与 cause 7/12 无法检查，不能计为已验证。"
  - id: obs-11-output-count
    state: external
    source: "ut_project/docs/spec/design/NewLoadUnit.md#观察精度与未证明缺口"
    observation: "观察精度对账记录 276 实测输出 vs 273 文档输出（OBS-11），S-OBS-01-STATIC 与 S-PORT-01-STATIC 只能记录 reached。"
    owner: "提供方"
    missing_input: "输出数量差异的逐组核对结论"
    impact: "观察范围不能闭合为已验证。"
  - id: obs-13-internal-observation
    state: external
    source: "ut_project/docs/spec/design/NewLoadUnit.md#观察精度与未证明缺口"
    observation: "align、unalignHead、pbmt、tlbAccessResult、troubleMaker、shouldFastReplay、pipeOutValid 与内部 unalignTail/fastReplay 握手均无顶层端口；当前只采样真实顶层导出端口。"
    owner: "提供方 / 观察路径负责人"
    missing_input: "确认无需直接观察的依据或增加受支持的观察路径"
    impact: "只能经导出后果验证，内部状态级不变量不可直接观察。"
  - id: s-rst-01-inflight
    state: external
    source: "ut_project/docs/spec/verification/NewLoadUnit.md#S-RST-01-INFLIGHT"
    observation: "deferred 场景 S-RST-01-INFLIGHT 的在途复位取消终态与生效沿未确认，当前全量中没有匹配的 call-phase 节点。"
    owner: "设计 owner"
    missing_input: "reset 合同（在途 beat 取消/保留终态与生效沿定义）"
    impact: "该场景不计 covered/checked，在途复位行为未验证。"
```

## 与 StageWork 和回执的对账

本轮环境未提供 StageWork 工具；清单以当前签名回执 results/20261226T081053Z-168ecd33、results/20261226T081053Z-168ecd33/cases.json 与 docs/reviews/NewLoadUnit-stage-evidence.md 的当前审阅核对。当前无 ready 或 stalled 的独立修正项；需要负责人提供的外部输入均列于上述 items。旧报告与旧回执保留历史原义，不覆盖。
