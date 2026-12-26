
# LoadQueueUncache Toffee UT 验证报告

## 当前结论与交付范围

- 当前有效完整运行：`results/20261226T014804Z-dfc647b5`（seed 571376，选择 `tests` 全量），78/78 个节点原始判定 PASS，其中非 selftest 功能/API/随机/模型候选 57 个、selftest/envcheck 设施自检 21 个；`uncertain=0`，无 FAIL/ERROR/SKIP。
- 本轮完整运行没有失败节点，因此 `docs/bugs/open/` 与 `docs/bugs/closed/` 均不建立 CASE 目录，也没有逐例缺陷报告。
- 交付状态为 INCOMPLETE：启动时输入盘点为 `document_mode=derive` 且 `documents={}`，没有启动时已提供且未变化的独立原始规格文件；设计规格与验证规格中的全部要求仍为 inferred 或 open，不能作为 confirmed 独立正确性证明。报告交付不等于硬件验收通过。
- 实际执行覆盖了全部 44 个 active 场景、6 个 `@pytest.mark.random` 节点与 21 个设施自检节点；每个节点的原始判定与诊断以同轮 `results/20261226T014804Z-dfc647b5/cases.json` 为准。

## 覆盖与设施状态

- 功能覆盖目标已满足（functional coverage target met: true），对应 `results/20261226T014804Z-dfc647b5/functional-coverage.json`。
- 原生覆盖已要求、已采集并已完成审阅：line 3146/3148（raw 99.94%，effective 100.00%，2 个 justified，目标 99% met）；branch 420/442（raw 95.02%，effective 100.00%，22 个 justified，目标 99% met）；toggle 31207/33086（raw 94.32%，effective 94.88%，196 个 justified、1683 个 optional gaps，目标 90% met）。审阅状态 complete，详见生成区覆盖表与 `results/20261226T014804Z-dfc647b5/coverage.html`。
- 设施自检（21 个 selftest/envcheck 节点）全部 PASS，没有设施首错；本轮未记录原生波形（receipt `waveforms: {}`），因无失败节点，未做波形根因分析，也不以日志代替采样沿。
- 已实现的 API、模型、checker、采样与随机用例在本次完整选择中全部运行；结果收据与构建身份见 `results/20261226T014804Z-dfc647b5/receipt.json` 与 `manifest.json`。

## 已知 gap 与下一步

- 生成区列出的 unconfirmed requirements、scope exclusions 与 static candidates 是仍未证明的范围；主要缺口包括复位合同（LQU-RESET）、redirect 取消/flush（LQU-FLUSH）、redirect 过滤窗口、FreeList 内部延迟与容量拒绝周期、rollback checkpoint 字段、多 MMIO 边界与 8/16 位 mask 映射、内部接受/外部握手与 bypass/wakeup/exceptionInfo 精确相位、SID 重叠重用与已取消回包、req/resp 无 ready 背压、gpaddr 50/64 位冲突及 `uncache.req.bits.data` 常量 0 的消费者需求。
- 这些缺口的关闭条件与承接方记录在 `docs/spec/verification/LoadQueueUncache.md` 第 7 节；需要设计负责人或用户提供独立规格/接口合同（或导出观察点）后，才能把相应 inferred/open 升级为 confirmed 并补做对应场景与复验。
- 当前完整运行没有 FAIL/ERROR/UNCERTAIN/SKIP 节点；下一步应先补齐上述独立输入，再按变更影响重建或定向复验受影响用例，并运行新的完整选择。硬件通过、RTL 根因确认等目标在独立依据补齐前仍处于阻塞状态。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T014804Z-dfc647b5](../results/20261226T014804Z-dfc647b5)
- Full selection: true; requested seed: 571376
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 78 | PASS: 78 |
| functional | 57 | PASS: 57 |
| selftest | 21 | PASS: 21 |

### Scope and evidence gaps

- Unconfirmed requirements: LQU-RESET, LQU-SORT, LQU-FILTER, LQU-ALLOC, LQU-CAPACITY, LQU-ROLLBACK, LQU-ARB, LQU-PIPE, LQU-ID, LQU-WAKE, LQU-BYPASS, LQU-EXCEPTION, LQU-FLUSH, LQU-REUSE, LQU-IDLE, LQU-OBS-READY, LQU-OBS-GPADDR, LQU-OBS-REQDATA
- Scope exclusions: FILTER-REDIRECT-WINDOW, FILTER-NC-MMIO-BOTH, ALLOC-FREELIST-LATENCY, CAP-REJECT-CYCLE, RB-REDIRECT-WINDOW, RB-CHECKPOINT, ARB-MASK-MAP, ARB-MMIO-MULTI, PIPE-PHASE, ID-RESP-CANCELLED, ID-PROTOCOL-DUP, WAKE-CANCEL-VISIBILITY, BYP-PHASE, EXC-TIMING, RESET-INFLIGHT, FLUSH-STAGES, REUSE-OVERLAP, OBS-READY, OBS-GPADDR, OBS-REQDATA, static:S-MMIO-MULTI-1, static:S-ID-STALE-1, static:S-REDIR-WAKE-1, static:S-REDIR-OUT-1, static:S-EXC-MULTI-1, static:S-FILTER-WIN-1, static:S-FILTER-CAUSE-1, static:S-RESET-TOP-1, static:S-OBS-MASK-1, static:S-OBS-EXC-FIELDS-1, static:S-OBS-REQDATA-1
- Static candidates: id: S-MMIO-MULTI-1; source: LoadQueueUncache/LoadQueueUncache.sv; status: unconfirmed, id: S-SID-REUSE-1; source: LoadQueueUncache/LoadQueueUncache.sv; status: ruled-out, id: S-ID-STALE-1; source: LoadQueueUncache/UncacheEntry.sv; status: out-of-domain, id: S-REDIR-WAKE-1; source: LoadQueueUncache/UncacheEntry.sv; status: unconfirmed, id: S-REDIR-OUT-1; source: LoadQueueUncache/UncacheEntry.sv; status: unconfirmed, id: S-EXC-MULTI-1; source: LoadQueueUncache/LoadQueueUncache.sv; status: unconfirmed, id: S-FILTER-WIN-1; source: LoadQueueUncache/LoadQueueUncache.sv; status: unconfirmed, id: S-FILTER-CAUSE-1; source: LoadQueueUncache/LoadQueueUncache.sv; status: unconfirmed, id: S-RESET-TOP-1; source: LoadQueueUncache/LoadQueueUncache.sv; status: unconfirmed, id: S-OBS-MASK-1; source: LoadQueueUncache/UncacheEntry.sv; status: unconfirmed, id: S-OBS-EXC-FIELDS-1; source: LoadQueueUncache/LoadQueueUncache.scala; status: out-of-domain, id: S-OBS-REQDATA-1; source: LoadQueueUncache/LoadQueueUncache.sv; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 3146 / 3148 | 2 | 99.94% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 420 / 442 | 22 | 95.02% | 100.00% | 22 | 0 | 99% (met) |
| toggle | collected | 31207 / 33086 | 1879 | 94.32% | 94.88% | 196 | 1683 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/results/20261226T014804Z-dfc647b5/functional-coverage.json](../results/20261226T014804Z-dfc647b5/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/results/20261226T014804Z-dfc647b5/coverage.html](../results/20261226T014804Z-dfc647b5/coverage.html); [/home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/results/20261226T014804Z-dfc647b5/native/0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66/coverage.dat](../results/20261226T014804Z-dfc647b5/native/0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LoadQueueUncache.md); [verification](spec/verification/LoadQueueUncache.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| ALLOC-COMPRESS-123 | LQU-ALLOC / inferred | [LoadQueueUncache/LoadQueueUncache.scala](../../LoadQueueUncache/LoadQueueUncache.scala) | active | [C17](#case-17), [C22](#case-22), [C32](#case-32), [C48](#case-48), [C45](#case-45) | PASS: 5 |
| ALLOC-FILL16 | LQU-ALLOC / inferred | [LoadQueueUncache/LoadQueueUncache.scala](../../LoadQueueUncache/LoadQueueUncache.scala) | active | [C45](#case-45), [C51](#case-51) | PASS: 2 |
| ALLOC-FREE-REUSE | LQU-ALLOC / inferred | [LoadQueueUncache/LoadQueueUncache.scala](../../LoadQueueUncache/LoadQueueUncache.scala) | active | [C29](#case-29), [C30](#case-30), [C48](#case-48), [C45](#case-45), [C52](#case-52) | PASS: 5 |
| ALLOC-FREELIST-LATENCY | LQU-ALLOC / inferred | [LoadQueueUncache/LoadQueueUncache.scala](../../LoadQueueUncache/LoadQueueUncache.scala) | deferred / 顶层无 spare/validCount/slot 编号端口，真实 FreeList 预分配与回收延迟缺独立合同与直接观察。关闭条件：提供独立 FreeList 合同或导出观察点；承接方：设计负责人/本层验证环境。 | No matching call-phase candidates recorded | — |
| ARB-CAND-WITHDRAW | LQU-ARB / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C54](#case-54), [C53](#case-53) | PASS: 2 |
| ARB-MASK-MAP | LQU-ARB / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | deferred / 输入 mask 16 位与输出 mask 8 位，独立来源未定义映射规则。关闭条件：设计负责人确认位选择/扩展合同；承接方：设计负责人。 | No matching call-phase candidates recorded | — |
| ARB-MMIO-MULTI | LQU-ARB / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | deferred / 历史 LQU-MMIO-IF-001 为多 MMIO selector 同时活动的接口边界，合法 ROB 架构流量可达性与优先级未确认。关闭条件：设计负责人确认可达性与优先级；承接方：设计负责人。 | No matching call-phase candidates recorded | — |
| ARB-MMIO-PERMIT | LQU-ARB / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C15](#case-15), [C16](#case-16), [C32](#case-32) | PASS: 3 |
| ARB-MMIO-SELECT-BLOCK | LQU-ARB / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C55](#case-55) | PASS: 1 |
| ARB-NC-RR | LQU-ARB / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C49](#case-49), [C56](#case-56) | PASS: 2 |
| ARB-REQ-FIELDS | LQU-ARB / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C18](#case-18), [C15](#case-15), [C17](#case-17), [C19](#case-19), [C48](#case-48), [C49](#case-49) | PASS: 6 |
| BYP-ERROR-DOMAIN | LQU-BYPASS / inferred | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | active | [C10](#case-10), [C11](#case-11), [C12](#case-12), [C9](#case-9), [C20](#case-20), [C21](#case-21), [C32](#case-32), [C48](#case-48), [C50](#case-50), [C46](#case-46) | PASS: 10 |
| BYP-MATCH-TYPE | LQU-BYPASS / inferred | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | active | [C47](#case-47), [C57](#case-57) | PASS: 2 |
| BYP-NONMATCH-NOSIDE | LQU-BYPASS / inferred | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | active | [C14](#case-14), [C47](#case-47) | PASS: 2 |
| BYP-PHASE | LQU-BYPASS / inferred | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | deferred / 整理文档的 s0→s1→s2 固定拍数待独立确认，不能用 RTL 寄存器相位作为 oracle。关闭条件：设计负责人确认固定拍距；承接方：设计负责人。 | No matching call-phase candidates recorded | — |
| BYP-REPEAT-LANE | LQU-BYPASS / inferred | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | active | [C58](#case-58) | PASS: 1 |
| BYP-RESP-FIELDS | LQU-BYPASS / inferred | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | active | [C18](#case-18), [C15](#case-15), [C10](#case-10), [C11](#case-11), [C12](#case-12), [C9](#case-9), [C20](#case-20), [C13](#case-13), [C19](#case-19), [C28](#case-28), [C32](#case-32), [C48](#case-48), [C50](#case-50), [C46](#case-46) | PASS: 14 |
| CAP-CONCURRENT-FREE | LQU-CAPACITY / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C59](#case-59) | PASS: 1 |
| CAP-MULTI-ROUND | LQU-CAPACITY / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C45](#case-45), [C60](#case-60) | PASS: 2 |
| CAP-REJECT-CYCLE | LQU-CAPACITY / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | deferred / 整理文档未定义容量拒绝与 rollback 产生的精确周期关系。关闭条件：设计负责人确认拒绝/回退周期；承接方：设计负责人。 | No matching call-phase candidates recorded | — |
| CAP-REMAIN-012 | LQU-CAPACITY / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C45](#case-45), [C61](#case-61) | PASS: 2 |
| EXC-META | LQU-EXCEPTION / inferred | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | active | [C18](#case-18), [C15](#case-15), [C10](#case-10), [C11](#case-11), [C12](#case-12), [C9](#case-9), [C48](#case-48), [C46](#case-46) | PASS: 8 |
| EXC-MULTI-PRIORITY | LQU-EXCEPTION / inferred | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | active | [C46](#case-46), [C62](#case-62) | PASS: 2 |
| EXC-TIMING | LQU-EXCEPTION / inferred | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | deferred / 消费后异常输出的保持/脉冲语义与精确相位未独立确认，高索引未获选信息后续去向亦未定义。关闭条件：设计负责人确认时序与竞争合同；承接方：设计负责人。 | No matching call-phase candidates recorded | — |
| EXC-VECTOR-10BITS | LQU-EXCEPTION / inferred | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | active | [C18](#case-18), [C48](#case-48), [C46](#case-46) | PASS: 3 |
| FILTER-ATTR | LQU-FILTER / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C63](#case-63) | PASS: 1 |
| FILTER-EXCEPTION | LQU-FILTER / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C47](#case-47), [C64](#case-64) | PASS: 2 |
| FILTER-MIXED-COMPRESS | LQU-FILTER / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C47](#case-47), [C65](#case-65) | PASS: 2 |
| FILTER-NC-MMIO-BOTH | LQU-FILTER / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | deferred / 整理文档将 nc 与 mmio 同置列为边界且正常事务择一；合法域与预期未由独立上游编码合同确认。关闭条件：取得 LDU 编码合同；承接方：上游 LDU/设计负责人。 | No matching call-phase candidates recorded | — |
| FILTER-NEEDREP | LQU-FILTER / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C66](#case-66) | PASS: 1 |
| FILTER-REDIRECT-NOW | LQU-FILTER / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C47](#case-47), [C67](#case-67) | PASS: 2 |
| FILTER-REDIRECT-WINDOW | LQU-FILTER / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | deferred / 设计整理文档 §2 与 §6 对 redirect 过滤窗口来源冲突；独立窗口合同缺失。关闭条件：设计负责人确认窗口并由本层验证环境补前 1/2 拍对照；承接方：设计负责人。 | No matching call-phase candidates recorded | — |
| FLUSH-STAGES | LQU-FLUSH / open | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | deferred / redirect 取消生效沿与各阶段释放延迟未定义且顶层无 flush 输入端口（LQU-FLUSH open）。关闭条件：设计负责人确认取消与 flush 合同；承接方：设计负责人。 | No matching call-phase candidates recorded | — |
| ID-MID-OOR | LQU-ID / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C13](#case-13), [C31](#case-31) | PASS: 2 |
| ID-MID-ROUTE | LQU-ID / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C18](#case-18), [C15](#case-15), [C20](#case-20), [C23](#case-23), [C13](#case-13), [C21](#case-21), [C19](#case-19), [C48](#case-48) | PASS: 8 |
| ID-PROTOCOL-DUP | LQU-ID / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | out-of-domain / 外部 uncache 代理按协议对每个已发请求只返回一次 idResp/resp；重复或对无对应事务的响应属代理协议违规，由外部代理协议层承接，不属本层合法输入域。 | No matching call-phase candidates recorded | — |
| ID-RESP-CANCELLED | LQU-ID / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | deferred / 已取消待回包映射依赖 LQU-FLUSH redirect 取消/延迟释放合同（open）。关闭条件：设计负责人确认取消边界与回包处理；承接方：设计负责人。 | No matching call-phase candidates recorded | — |
| ID-RESP-MERGE | LQU-ID / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C20](#case-20), [C30](#case-30), [C28](#case-28), [C48](#case-48), [C50](#case-50) | PASS: 5 |
| ID-RESP-OUT-OF-ORDER | LQU-ID / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C20](#case-20), [C48](#case-48) | PASS: 2 |
| ID-RESP-UNMATCHED | LQU-ID / inferred | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C23](#case-23), [C31](#case-31) | PASS: 2 |
| IDLE-MMIO-BUSY | LQU-IDLE / inferred | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | active | [C18](#case-18), [C15](#case-15), [C16](#case-16), [C14](#case-14), [C32](#case-32), [C48](#case-48) | PASS: 6 |
| IDLE-NO-SIDE-EFFECT | LQU-IDLE / inferred | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | active | [C14](#case-14), [C48](#case-48) | PASS: 2 |
| OBS-GPADDR | LQU-OBS-GPADDR / open | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | deferred / 设计整理文档称 gpaddr 仅 50 位截断，实际 io&#95;exceptionInfo&#95;bits&#95;gpaddr 为 64 位，两来源冲突（LQU-OBS-GPADDR open）。关闭条件：设计负责人确认语义位宽/截断合同；承接方：设计负责人。 | No matching call-phase candidates recorded | — |
| OBS-READY | LQU-OBS-READY / open | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | deferred / 顶层无 io&#95;req&#95;&#42;&#95;ready 与 io&#95;uncache&#95;resp&#95;ready，上游是否要求输入背压缺独立接口合同（LQU-OBS-READY open）。关闭条件：取得上游接口合同并确认导出点；承接方：用户/设计负责人。 | No matching call-phase candidates recorded | — |
| OBS-REQDATA | LQU-OBS-REQDATA / open | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | deferred / Chisel 侧 req.bits.data 为 DontCare 且生成件接常量 0，下游消费者是否需要该字段未确认（LQU-OBS-REQDATA open）。关闭条件：确认下游消费者合同；承接方：设计负责人/用户。 | No matching call-phase candidates recorded | — |
| PIPE-HOLD | LQU-PIPE / inferred | [LoadQueueUncache/PipelineRegModule.sv](../../LoadQueueUncache/PipelineRegModule.sv) | active | [C19](#case-19) | PASS: 1 |
| PIPE-MMIO-PRIORITY | LQU-PIPE / inferred | [LoadQueueUncache/PipelineRegModule.sv](../../LoadQueueUncache/PipelineRegModule.sv) | active | [C68](#case-68) | PASS: 1 |
| PIPE-PHASE | LQU-PIPE / inferred | [LoadQueueUncache/PipelineRegModule.sv](../../LoadQueueUncache/PipelineRegModule.sv) | deferred / 整理文档未确认内部接受（entry 侧）与外部握手的确切拍分离;仅确认未握手 payload 保持。关闭条件：设计负责人确认时序合同；承接方：设计负责人。 | No matching call-phase candidates recorded | — |
| PIPE-REDIRECT-KEEP | LQU-PIPE / inferred | [LoadQueueUncache/PipelineRegModule.sv](../../LoadQueueUncache/PipelineRegModule.sv) | active | [C70](#case-70), [C69](#case-69) | PASS: 2 |
| RB-CHECKPOINT | LQU-ROLLBACK / open | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | deferred / 文档称 rollback 保留 checkpoint 字段，但顶层 io&#95;rollback&#95;bits&#95;&#42; 无对应端口，无观察点。关闭条件：设计负责人确认是否本层保留字段并补导出；承接方：设计负责人/用户。 | No matching call-phase candidates recorded | — |
| RB-MULTI-REUSE | LQU-ROLLBACK / open | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | active | [C45](#case-45), [C71](#case-71) | PASS: 2 |
| RB-OLDEST-IDENTITY | LQU-ROLLBACK / open | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | active | [C33](#case-33), [C45](#case-45), [C72](#case-72) | PASS: 3 |
| RB-REDIRECT-COVER | LQU-ROLLBACK / open | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | active | [C73](#case-73) | PASS: 1 |
| RB-REDIRECT-WINDOW | LQU-ROLLBACK / open | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | deferred / rollback 前两拍 redirect 过滤窗口来源冲突且与 LQU-FLUSH open 关联。关闭条件：设计负责人确认窗口与覆盖语义；承接方：设计负责人。 | No matching call-phase candidates recorded | — |
| RESET-INFLIGHT | LQU-RESET / open | [LoadQueueUncache/LoadQueueUncache.sv](../../LoadQueueUncache/LoadQueueUncache.sv) | deferred / 提供资料未定义复位有效沿、同步/异步属性及在途 entry/总线/bypass/rollback 终态（LQU-RESET open）。关闭条件：设计负责人确认复位合同；承接方：设计负责人/用户。 | No matching call-phase candidates recorded | — |
| REUSE-NORMAL | LQU-REUSE / open | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | active | [C21](#case-21), [C48](#case-48) | PASS: 2 |
| REUSE-OVERLAP | LQU-REUSE / open | [LoadQueueUncache/design&#95;&#95;load-queue-uncache.md](../../LoadQueueUncache/design__load-queue-uncache.md) | deferred / SID 重用上游 Uncache.scala 合同不在工作区输入中（LQU-REUSE open），历史 LQU-SID-001 需当前 RTL 重新核对。关闭条件：提供上游合同并确认合法重用窗口；承接方：用户/提供上游源码。 | No matching call-phase candidates recorded | — |
| SORT-FORMER-WRAP | LQU-SORT / inferred | [LoadQueueUncache/LoadQueueUncache.scala](../../LoadQueueUncache/LoadQueueUncache.scala) | active | [C48](#case-48), [C76](#case-76), [C75](#case-75), [C74](#case-74) | PASS: 4 |
| SORT-LANE-PERM | LQU-SORT / inferred | [LoadQueueUncache/LoadQueueUncache.scala](../../LoadQueueUncache/LoadQueueUncache.scala) | active | [C17](#case-17), [C34](#case-34), [C48](#case-48) | PASS: 3 |
| SORT-SPARSE | LQU-SORT / inferred | [LoadQueueUncache/LoadQueueUncache.scala](../../LoadQueueUncache/LoadQueueUncache.scala) | active | [C22](#case-22), [C34](#case-34), [C48](#case-48) | PASS: 3 |
| WAKE-CANCEL-VISIBILITY | LQU-WAKE / inferred | [LoadQueueUncache/LoadQueueUncache.scala](../../LoadQueueUncache/LoadQueueUncache.scala) | deferred / 取消中的 entry 是否提供 Out/wakeup 可见性及 redirect 生效/释放延迟未确认（LQU-FLUSH open）。关闭条件：设计负责人确认取消可见性合同；承接方：设计负责人。 | No matching call-phase candidates recorded | — |
| WAKE-CROSS-TYPE | LQU-WAKE / inferred | [LoadQueueUncache/LoadQueueUncache.scala](../../LoadQueueUncache/LoadQueueUncache.scala) | active | [C20](#case-20), [C48](#case-48) | PASS: 2 |
| WAKE-MMIO-MULTI | LQU-WAKE / inferred | [LoadQueueUncache/LoadQueueUncache.scala](../../LoadQueueUncache/LoadQueueUncache.scala) | active | [C50](#case-50), [C77](#case-77) | PASS: 2 |
| WAKE-NC-MULTI | LQU-WAKE / inferred | [LoadQueueUncache/LoadQueueUncache.scala](../../LoadQueueUncache/LoadQueueUncache.scala) | active | [C28](#case-28), [C50](#case-50), [C78](#case-78) | PASS: 3 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T014804Z-dfc647b5/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;contract.py::test&#95;agent&#95;ledger&#95;merge&#95;overlap&#95;and&#95;out&#95;of&#95;range</summary>

- selftest: true; roles: modelcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010135117918252945 | not recorded |
| call | passed | 0.00030071893706917763 | not recorded |
| teardown | passed | 0.00011045183055102825 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;minimal&#95;mmio&#95;roundtrip&#95;wiring</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.127840121043846 | not recorded |
| call | passed | 0.048716295044869184 | not recorded |
| teardown | passed | 0.2141824511345476 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;minimal&#95;nc&#95;roundtrip&#95;wiring</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.14295358303934336 | not recorded |
| call | passed | 0.050484425853937864 | not recorded |
| teardown | passed | 0.23799276794306934 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;rejects&#95;illegal&#95;requests&#95;without&#95;driving</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10824416088871658 | not recorded |
| call | passed | 0.011913113994523883 | not recorded |
| teardown | passed | 0.21023012697696686 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;contract.py::test&#95;independent&#95;minimal&#95;expected&#95;fields</summary>

- selftest: true; roles: modelcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010616402141749859 | not recorded |
| call | passed | 0.00023950310423970222 | not recorded |
| teardown | passed | 0.00010891887359321117 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;contract.py::test&#95;minimal&#95;request&#95;domain&#95;and&#95;filter&#95;predicate</summary>

- selftest: true; roles: modelcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013460800983011723 | not recorded |
| call | passed | 0.0013023489154875278 | not recorded |
| teardown | passed | 0.00013031112030148506 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;contract.py::test&#95;payload&#95;parsing&#95;rejects&#95;missing&#95;extra&#95;and&#95;width</summary>

- selftest: true; roles: modelcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0003567722160369158 | not recorded |
| call | passed | 0.0005030189640820026 | not recorded |
| teardown | passed | 0.00015944591723382473 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;min.py::test&#95;min&#95;plain&#95;env</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11281788698397577 | not recorded |
| call | passed | 0.014199233846738935 | not recorded |
| teardown | passed | 0.21982889715582132 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;bypass&#95;error&#95;domains&#91;both&#93;</summary>

- selftest: false; roles: api; scenario tags: BYP-ERROR-DOMAIN, BYP-RESP-FIELDS, EXC-META
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11395350401289761 | not recorded |
| call | passed | 0.05791608989238739 | not recorded |
| teardown | passed | 0.2230570639949292 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;bypass&#95;error&#95;domains&#91;clean&#93;</summary>

- selftest: false; roles: api; scenario tags: BYP-ERROR-DOMAIN, BYP-RESP-FIELDS, EXC-META
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11422860692255199 | not recorded |
| call | passed | 0.0583209739997983 | not recorded |
| teardown | passed | 0.2210879831109196 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;bypass&#95;error&#95;domains&#91;derr&#93;</summary>

- selftest: false; roles: api; scenario tags: BYP-ERROR-DOMAIN, BYP-RESP-FIELDS, EXC-META
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11287950095720589 | not recorded |
| call | passed | 0.06091409386135638 | not recorded |
| teardown | passed | 0.22199564217589796 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;bypass&#95;error&#95;domains&#91;nderr&#93;</summary>

- selftest: false; roles: api; scenario tags: BYP-ERROR-DOMAIN, BYP-RESP-FIELDS, EXC-META
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11236754711717367 | not recorded |
| call | passed | 0.0594044029712677 | not recorded |
| teardown | passed | 0.2207007040269673 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;id&#95;mid&#95;out&#95;of&#95;range&#95;no&#95;misroute</summary>

- selftest: false; roles: api; scenario tags: BYP-RESP-FIELDS, ID-MID-OOR, ID-MID-ROUTE
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11828898312523961 | not recorded |
| call | passed | 0.06659213500097394 | not recorded |
| teardown | passed | 3.3831477100029588 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;idle&#95;disabled&#95;inputs&#95;and&#95;nonmatch&#95;no&#95;side&#95;effect</summary>

- selftest: false; roles: api; scenario tags: BYP-NONMATCH-NOSIDE, IDLE-MMIO-BUSY, IDLE-NO-SIDE-EFFECT
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11447720811702311 | not recorded |
| call | passed | 0.03460822603665292 | not recorded |
| teardown | passed | 0.2846654481254518 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;mmio&#95;full&#95;roundtrip</summary>

- selftest: false; roles: api; scenario tags: ARB-MMIO-PERMIT, ARB-REQ-FIELDS, BYP-RESP-FIELDS, EXC-META, ID-MID-ROUTE, IDLE-MMIO-BUSY
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11234177881851792 | not recorded |
| call | passed | 0.06125633395276964 | not recorded |
| teardown | passed | 0.2196129581425339 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;mmio&#95;pendingptr&#95;gate</summary>

- selftest: false; roles: api; scenario tags: ARB-MMIO-PERMIT, IDLE-MMIO-BUSY
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11190906912088394 | not recorded |
| call | passed | 0.07448535109870136 | not recorded |
| teardown | passed | 0.2213235180824995 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;multi&#95;lane&#95;compress&#95;and&#95;age&#95;order</summary>

- selftest: false; roles: api; scenario tags: ALLOC-COMPRESS-123, ARB-REQ-FIELDS, SORT-LANE-PERM
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11321569187566638 | not recorded |
| call | passed | 0.10942953103221953 | not recorded |
| teardown | passed | 0.22873252490535378 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;nc&#95;full&#95;roundtrip&#95;with&#95;metadata</summary>

- selftest: false; roles: api; scenario tags: ARB-REQ-FIELDS, BYP-RESP-FIELDS, EXC-META, EXC-VECTOR-10BITS, ID-MID-ROUTE, IDLE-MMIO-BUSY
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11178518109954894 | not recorded |
| call | passed | 0.0633006920106709 | not recorded |
| teardown | passed | 0.24374728393740952 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;pipe&#95;hold&#95;backpressure</summary>

- selftest: false; roles: api; scenario tags: ARB-REQ-FIELDS, BYP-RESP-FIELDS, ID-MID-ROUTE, PIPE-HOLD
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11656756908632815 | not recorded |
| call | passed | 0.06657722219824791 | not recorded |
| teardown | passed | 0.25821666209958494 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;shared&#95;sid&#95;merge&#95;and&#95;out&#95;of&#95;order</summary>

- selftest: false; roles: api; scenario tags: BYP-ERROR-DOMAIN, BYP-RESP-FIELDS, ID-MID-ROUTE, ID-RESP-MERGE, ID-RESP-OUT-OF-ORDER, WAKE-CROSS-TYPE
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11403945414349437 | not recorded |
| call | passed | 0.10498503805138171 | not recorded |
| teardown | passed | 0.2767381761223078 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;sid&#95;reuse&#95;after&#95;completion</summary>

- selftest: false; roles: api; scenario tags: BYP-ERROR-DOMAIN, ID-MID-ROUTE, REUSE-NORMAL
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1508411499671638 | not recorded |
| call | passed | 0.09589846199378371 | not recorded |
| teardown | passed | 0.23932854901067913 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;sparse&#95;lane&#95;offer&#95;and&#95;age&#95;order</summary>

- selftest: false; roles: api; scenario tags: ALLOC-COMPRESS-123, SORT-SPARSE
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11281032487750053 | not recorded |
| call | passed | 0.12212186795659363 | not recorded |
| teardown | passed | 0.23928280011750758 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;unmatched&#95;sid&#95;response&#95;ignored</summary>

- selftest: false; roles: api; scenario tags: ID-MID-ROUTE, ID-RESP-UNMATCHED
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.14426310686394572 | not recorded |
| call | passed | 0.06456925603561103 | not recorded |
| teardown | passed | 0.2569153842050582 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;bundle&#95;ports.py::test&#95;bundle&#95;covers&#95;real&#95;dut&#95;ports</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11294590891338885 | not recorded |
| call | passed | 0.002671774011105299 | not recorded |
| teardown | passed | 0.26646679104305804 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;bundle&#95;ports.py::test&#95;bundle&#95;rejects&#95;missing&#95;extra&#95;wrong&#95;width&#95;and&#95;direction</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10295800887979567 | not recorded |
| call | passed | 0.002187364036217332 | not recorded |
| teardown | passed | 0.22175116022117436 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;bundle&#95;ports.py::test&#95;bundle&#95;schema&#95;width&#95;check&#95;and&#95;drive&#95;shape</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10415306314826012 | not recorded |
| call | passed | 0.0027778770308941603 | not recorded |
| teardown | passed | 0.2374483379535377 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;bundle&#95;ports.py::test&#95;port&#95;ownership&#95;unique&#95;claim</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00020618410781025887 | not recorded |
| call | passed | 0.00042108609341084957 | not recorded |
| teardown | passed | 0.00011584092862904072 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;coverage&#95;fsm&#95;refine.py::test&#95;refine&#95;nc&#95;wakeup&#95;contention&#95;state4&#95;wait&#95;and&#95;complete</summary>

- selftest: false; roles: api; scenario tags: BYP-RESP-FIELDS, ID-RESP-MERGE, WAKE-NC-MULTI
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11326456302776933 | not recorded |
| call | passed | 0.5939395329914987 | not recorded |
| teardown | passed | 0.260572497965768 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;coverage&#95;fsm&#95;refine.py::test&#95;refine&#95;redirect&#95;cancel&#95;state0&#95;and&#95;state1&#95;all&#95;entries</summary>

- selftest: false; roles: api; scenario tags: ALLOC-FREE-REUSE
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11322547099553049 | not recorded |
| call | passed | 0.18454997800290585 | not recorded |
| teardown | passed | 0.2792386580258608 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;coverage&#95;fsm&#95;refine.py::test&#95;refine&#95;redirect&#95;cancel&#95;state3&#95;all&#95;entries</summary>

- selftest: false; roles: api; scenario tags: ALLOC-FREE-REUSE, ID-RESP-MERGE
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11434598709456623 | not recorded |
| call | passed | 0.4123739209026098 | not recorded |
| teardown | passed | 0.24008903605863452 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;coverage&#95;refine.py::test&#95;refine&#95;mid&#95;boundaries&#95;and&#95;unmatched&#95;sid</summary>

- selftest: false; roles: api; scenario tags: ID-MID-OOR, ID-RESP-UNMATCHED
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11348610301502049 | not recorded |
| call | passed | 0.07008747686631978 | not recorded |
| teardown | passed | 0.24929486494511366 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;coverage&#95;refine.py::test&#95;refine&#95;mmio&#95;lane2&#95;zero&#95;data&#95;consume</summary>

- selftest: false; roles: api; scenario tags: ALLOC-COMPRESS-123, ARB-MMIO-PERMIT, BYP-ERROR-DOMAIN, BYP-RESP-FIELDS, IDLE-MMIO-BUSY
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11480554682202637 | not recorded |
| call | passed | 0.05766235594637692 | not recorded |
| teardown | passed | 0.23234970518387854 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;coverage&#95;refine.py::test&#95;refine&#95;rollback&#95;rob&#95;is&#95;former&#95;high</summary>

- selftest: false; roles: api; scenario tags: RB-OLDEST-IDENTITY
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11361206811852753 | not recorded |
| call | passed | 0.5258212271146476 | not recorded |
| teardown | passed | 0.23667800379917026 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;coverage&#95;refine.py::test&#95;refine&#95;sparse&#95;lane&#95;masks&#95;and&#95;permutation</summary>

- selftest: false; roles: api; scenario tags: SORT-LANE-PERM, SORT-SPARSE
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.12087734299711883 | not recorded |
| call | passed | 0.39524449803866446 | not recorded |
| teardown | passed | 0.24509210791438818 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;driver&#95;rejects&#95;malformed&#95;payload&#95;without&#95;pin&#95;write</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11168781504966319 | not recorded |
| call | passed | 0.000754110049456358 | not recorded |
| teardown | passed | 0.2314289219211787 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;duplicate&#95;driver&#95;claim&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10916772484779358 | not recorded |
| call | passed | 0.006409939844161272 | not recorded |
| teardown | passed | 0.22486765403300524 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;finish&#95;blocks&#95;unsettled&#95;without&#95;reset&#95;or&#95;extra&#95;response</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10824303980916739 | not recorded |
| call | passed | 0.0038156509399414062 | not recorded |
| teardown | passed | 0.21570082590915263 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;fixture&#95;single&#95;execution&#95;and&#95;ownership</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10946461092680693 | not recorded |
| call | passed | 0.0005816859193146229 | not recorded |
| teardown | passed | 0.2610965019557625 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;multi&#95;cycle&#95;hold&#95;and&#95;bounded&#95;observe</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11138572311028838 | not recorded |
| call | passed | 0.017741630086675286 | not recorded |
| teardown | passed | 3.287190629169345 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;same&#95;edge&#95;snapshot&#95;and&#95;idle&#95;return</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10997607209719718 | not recorded |
| call | passed | 0.009121160954236984 | not recorded |
| teardown | passed | 0.2607682729139924 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;scoreboard&#95;positive&#95;and&#95;negative</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10807277681306005 | not recorded |
| call | passed | 0.0006289950106292963 | not recorded |
| teardown | passed | 0.21748656313866377 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;obligation&#95;ledger&#95;positive&#95;and&#95;negative</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011575291864573956 | not recorded |
| call | passed | 0.0003810049965977669 | not recorded |
| teardown | passed | 0.00011138804256916046 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;protocol&#95;checker&#95;bus&#95;hold&#95;positive&#95;and&#95;negative</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017676083371043205 | not recorded |
| call | passed | 0.0007329459767788649 | not recorded |
| teardown | passed | 0.00011122412979602814 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;probe.py::test&#95;native&#95;dut&#95;fixture&#95;lifecycle</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10838685720227659 | not recorded |
| call | passed | 0.00045611802488565445 | not recorded |
| teardown | passed | 0.21529980399645865 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;capacity&#95;and&#95;rollback</summary>

- selftest: false; roles: random; scenario tags: ALLOC-COMPRESS-123, ALLOC-FILL16, ALLOC-FREE-REUSE, CAP-MULTI-ROUND, CAP-REMAIN-012, RB-MULTI-REUSE, RB-OLDEST-IDENTITY
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11465490120463073 | not recorded |
| call | passed | 1.41182048083283 | not recorded |
| teardown | passed | 0.22200822387821972 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;exception&#95;priority</summary>

- selftest: false; roles: random; scenario tags: BYP-ERROR-DOMAIN, BYP-RESP-FIELDS, EXC-META, EXC-MULTI-PRIORITY, EXC-VECTOR-10BITS
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11266443599015474 | not recorded |
| call | passed | 0.23511812812648714 | not recorded |
| teardown | passed | 0.26665952685289085 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;filtered&#95;redirect&#95;and&#95;bypass&#95;mismatch</summary>

- selftest: false; roles: random; scenario tags: BYP-MATCH-TYPE, BYP-NONMATCH-NOSIDE, FILTER-EXCEPTION, FILTER-MIXED-COMPRESS, FILTER-REDIRECT-NOW
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1546737051103264 | not recorded |
| call | passed | 0.5825418049935251 | not recorded |
| teardown | passed | 0.22710067802108824 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;legal&#95;traffic&#95;roundtrips</summary>

- selftest: false; roles: random; scenario tags: ALLOC-COMPRESS-123, ALLOC-FREE-REUSE, ARB-REQ-FIELDS, BYP-ERROR-DOMAIN, BYP-RESP-FIELDS, EXC-META, EXC-VECTOR-10BITS, ID-MID-ROUTE, ID-RESP-MERGE, ID-RESP-OUT-OF-ORDER, IDLE-MMIO-BUSY, IDLE-NO-SIDE-EFFECT, REUSE-NORMAL, SORT-FORMER-WRAP, SORT-LANE-PERM, SORT-SPARSE, WAKE-CROSS-TYPE
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11547474004328251 | not recorded |
| call | passed | 1.0260625041555613 | not recorded |
| teardown | passed | 0.31952594220638275 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;nc&#95;rr&#95;waiter&#95;sets</summary>

- selftest: false; roles: random; scenario tags: ARB-NC-RR, ARB-REQ-FIELDS
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11373679991811514 | not recorded |
| call | passed | 0.6395003551151603 | not recorded |
| teardown | passed | 0.22257648897357285 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wake&#95;multi&#95;shared&#95;sid</summary>

- selftest: false; roles: random; scenario tags: BYP-ERROR-DOMAIN, BYP-RESP-FIELDS, ID-RESP-MERGE, WAKE-MMIO-MULTI, WAKE-NC-MULTI
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11360076698474586 | not recorded |
| call | passed | 0.5404701950028539 | not recorded |
| teardown | passed | 0.22225126600824296 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;alloc&#95;fill16</summary>

- selftest: false; roles: —; scenario tags: ALLOC-FILL16
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11357763106934726 | not recorded |
| call | passed | 0.45520969084464014 | not recorded |
| teardown | passed | 0.2604748238809407 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;alloc&#95;free&#95;reuse</summary>

- selftest: false; roles: —; scenario tags: ALLOC-FREE-REUSE
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11535430001094937 | not recorded |
| call | passed | 0.6937950029969215 | not recorded |
| teardown | passed | 0.22317108302377164 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;arb&#95;cand&#95;withdraw&#95;cross&#95;group</summary>

- selftest: false; roles: —; scenario tags: ARB-CAND-WITHDRAW
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.14003007696010172 | not recorded |
| call | passed | 0.30748320603743196 | not recorded |
| teardown | passed | 0.24813017412088811 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;arb&#95;cand&#95;withdraw&#95;intra&#95;group</summary>

- selftest: false; roles: —; scenario tags: ARB-CAND-WITHDRAW
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1151310820132494 | not recorded |
| call | passed | 0.12966935010626912 | not recorded |
| teardown | passed | 0.25293123815208673 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;arb&#95;mmio&#95;select&#95;block</summary>

- selftest: false; roles: —; scenario tags: ARB-MMIO-SELECT-BLOCK
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16316721611656249 | not recorded |
| call | passed | 0.10590419708751142 | not recorded |
| teardown | passed | 0.22076347703114152 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;arb&#95;nc&#95;rr</summary>

- selftest: false; roles: —; scenario tags: ARB-NC-RR
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11575035005807877 | not recorded |
| call | passed | 0.2679334571585059 | not recorded |
| teardown | passed | 0.24193015811033547 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;byp&#95;match&#95;type</summary>

- selftest: false; roles: —; scenario tags: BYP-MATCH-TYPE
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11397007387131453 | not recorded |
| call | passed | 0.139983399072662 | not recorded |
| teardown | passed | 0.31179358111694455 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;byp&#95;repeat&#95;lane</summary>

- selftest: false; roles: —; scenario tags: BYP-REPEAT-LANE
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11427684896625578 | not recorded |
| call | passed | 0.20475443708710372 | not recorded |
| teardown | passed | 0.2266076640225947 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;cap&#95;concurrent&#95;free</summary>

- selftest: false; roles: —; scenario tags: CAP-CONCURRENT-FREE
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.13122131419368088 | not recorded |
| call | passed | 0.6369346231222153 | not recorded |
| teardown | passed | 0.2672222009859979 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;cap&#95;multi&#95;round</summary>

- selftest: false; roles: —; scenario tags: CAP-MULTI-ROUND
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11416586418636143 | not recorded |
| call | passed | 0.9011204270645976 | not recorded |
| teardown | passed | 0.2259649420157075 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;cap&#95;remain&#95;012</summary>

- selftest: false; roles: —; scenario tags: CAP-REMAIN-012
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11476299702189863 | not recorded |
| call | passed | 0.953586207004264 | not recorded |
| teardown | passed | 0.25979826715774834 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;exc&#95;multi&#95;priority</summary>

- selftest: false; roles: —; scenario tags: EXC-MULTI-PRIORITY
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11578583810478449 | not recorded |
| call | passed | 0.31928981794044375 | not recorded |
| teardown | passed | 0.22603003797121346 | not recorded |

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;filter&#95;attr</summary>

- selftest: false; roles: —; scenario tags: FILTER-ATTR
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11545412405394018 | not recorded |
| call | passed | 0.5091409687884152 | not recorded |
| teardown | passed | 0.2279487820342183 | not recorded |

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;filter&#95;exception</summary>

- selftest: false; roles: —; scenario tags: FILTER-EXCEPTION
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1153610129840672 | not recorded |
| call | passed | 1.2527706560213119 | not recorded |
| teardown | passed | 0.22190259583294392 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;filter&#95;mixed&#95;compress</summary>

- selftest: false; roles: —; scenario tags: FILTER-MIXED-COMPRESS
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1138427359983325 | not recorded |
| call | passed | 0.5565535831265152 | not recorded |
| teardown | passed | 0.2416463999543339 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;filter&#95;needrep</summary>

- selftest: false; roles: —; scenario tags: FILTER-NEEDREP
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11335523496381938 | not recorded |
| call | passed | 0.14699327503331006 | not recorded |
| teardown | passed | 0.22254352900199592 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;filter&#95;redirect&#95;now</summary>

- selftest: false; roles: —; scenario tags: FILTER-REDIRECT-NOW
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11440446204505861 | not recorded |
| call | passed | 0.07213645800948143 | not recorded |
| teardown | passed | 0.2217943430878222 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;pipe&#95;mmio&#95;priority</summary>

- selftest: false; roles: —; scenario tags: PIPE-MMIO-PRIORITY
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1226355591788888 | not recorded |
| call | passed | 0.11292375694029033 | not recorded |
| teardown | passed | 0.2665106439962983 | not recorded |

</details>

<a id="case-69"></a>

<details><summary>C69 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;pipe&#95;redirect&#95;keep&#95;mmio</summary>

- selftest: false; roles: —; scenario tags: PIPE-REDIRECT-KEEP
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.12356470478698611 | not recorded |
| call | passed | 0.13771305186674 | not recorded |
| teardown | passed | 0.2889611350838095 | not recorded |

</details>

<a id="case-70"></a>

<details><summary>C70 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;pipe&#95;redirect&#95;keep&#95;nc</summary>

- selftest: false; roles: —; scenario tags: PIPE-REDIRECT-KEEP
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11502477712929249 | not recorded |
| call | passed | 0.12627944606356323 | not recorded |
| teardown | passed | 3.1301871940959245 | not recorded |

</details>

<a id="case-71"></a>

<details><summary>C71 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;rb&#95;multi&#95;reuse</summary>

- selftest: false; roles: —; scenario tags: RB-MULTI-REUSE
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11234906478784978 | not recorded |
| call | passed | 0.5944140369538218 | not recorded |
| teardown | passed | 0.2273023659363389 | not recorded |

</details>

<a id="case-72"></a>

<details><summary>C72 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;rb&#95;oldest&#95;identity</summary>

- selftest: false; roles: —; scenario tags: RB-OLDEST-IDENTITY
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11313156480900943 | not recorded |
| call | passed | 0.8130720120389014 | not recorded |
| teardown | passed | 0.22585810511372983 | not recorded |

</details>

<a id="case-73"></a>

<details><summary>C73 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;rb&#95;redirect&#95;cover</summary>

- selftest: false; roles: —; scenario tags: RB-REDIRECT-COVER
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11511405697092414 | not recorded |
| call | passed | 0.5931968179065734 | not recorded |
| teardown | passed | 0.22684316989034414 | not recorded |

</details>

<a id="case-74"></a>

<details><summary>C74 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sort&#95;former&#95;wrap&#95;flag&#95;value&#95;wrap</summary>

- selftest: false; roles: —; scenario tags: SORT-FORMER-WRAP
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11457137297838926 | not recorded |
| call | passed | 0.10023703402839601 | not recorded |
| teardown | passed | 3.03853565803729 | not recorded |

</details>

<a id="case-75"></a>

<details><summary>C75 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sort&#95;former&#95;wrap&#95;lane&#95;tie</summary>

- selftest: false; roles: —; scenario tags: SORT-FORMER-WRAP
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11793626798316836 | not recorded |
| call | passed | 0.12234099581837654 | not recorded |
| teardown | passed | 0.22782341786660254 | not recorded |

</details>

<a id="case-76"></a>

<details><summary>C76 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sort&#95;former&#95;wrap&#95;same&#95;value&#95;former</summary>

- selftest: false; roles: —; scenario tags: SORT-FORMER-WRAP
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1433303840458393 | not recorded |
| call | passed | 0.13064114493317902 | not recorded |
| teardown | passed | 0.24163493583910167 | not recorded |

</details>

<a id="case-77"></a>

<details><summary>C77 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;wake&#95;mmio&#95;multi</summary>

- selftest: false; roles: —; scenario tags: WAKE-MMIO-MULTI
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.12376580596901476 | not recorded |
| call | passed | 0.1873243369627744 | not recorded |
| teardown | passed | 0.3138094290625304 | not recorded |

</details>

<a id="case-78"></a>

<details><summary>C78 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;wake&#95;nc&#95;multi</summary>

- selftest: false; roles: —; scenario tags: WAKE-NC-MULTI
- declared_native_seed: 571376; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueUncache; source: /home/piyan/XS/workspace/output/task-000033/workspace/ut&#95;project/dut/LoadQueueUncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.12875568913295865 | not recorded |
| call | passed | 0.19100978691130877 | not recorded |
| teardown | passed | 0.32077828305773437 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 71; sha256: 7db89705230e9f8cef28903be1ed8d53cd4919720d8c70146a787374345218f5
- Receipt signature: a463076e35ede0643d78d6ab0b4d52f48f20fb90e6834c6b3f5d952787a8aba7

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T014804Z-dfc647b5/cases.json](../results/20261226T014804Z-dfc647b5/cases.json)
- [results/20261226T014804Z-dfc647b5/junit.xml](../results/20261226T014804Z-dfc647b5/junit.xml)
- [results/20261226T014804Z-dfc647b5/manifest.json](../results/20261226T014804Z-dfc647b5/manifest.json)
- [results/20261226T014804Z-dfc647b5/receipt.json](../results/20261226T014804Z-dfc647b5/receipt.json)
- [results/20261226T014804Z-dfc647b5/stderr.log](../results/20261226T014804Z-dfc647b5/stderr.log)
- [results/20261226T014804Z-dfc647b5/stdout.log](../results/20261226T014804Z-dfc647b5/stdout.log)

<!-- toffee-ut-summary:end -->
