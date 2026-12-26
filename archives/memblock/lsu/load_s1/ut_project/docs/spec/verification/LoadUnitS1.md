
# LoadUnitS1 验证规格

## 范围、来源与责任边界

本验证规格依据 ut_project/docs/spec/design/LoadUnitS1.md 的 15 个 behavior_groups、22 条 requirements（S1-KILL、S1-REDIR-PIPE、S1-PADDR、S1-TLB、S1-EXC、S1-TRIG、S1-BP、S1-KILLPATH、S1-SPECIAL、S1-TLBREQKILL、S1-TAIL、S1-TAIL-PASS、S1-REPLAY、S1-NUKE-CAUSE、S1-NUKE-FAST、S1-META、S1-PREF、S1-PIPEOUT-PASS、S1-REG、S1-PERF、S1-RESET、S1-LEGAL）和 22 个 checkpoints 维护场景与行为矩阵。本次输入为 derive 模式、inspect documents 为空、无设计负责人签核；按设计规格约定，全部 requirements 保持 inferred 或 open，本规格中的 expected/oracle 均为候选独立判据，不升级为 confirmed，也不作为已观察结论。

职责边界：本层只观察生成顶层 LoadUnitS1 的公开端口（真实子模块 MemTrigger 保留在 DUT 内）。TLB 响应正确性/miss 重填、CSR trigger 配置合法性、StoreUnit nuke 查询合同、S0 tail 重翻译与身份识别、父层 ready/反压/外部 io.kill/mshr 与 tld forward kill、TraceRTL 配置分支、完整异常向量与 perf 计数语义由相应上游/下游或父层承接，见设计规格 OBS-* 观察缺口，不按现有端口缩小要求。

### 硬件事务与采样约定

- 无 ready 握手：S0（上游）在 DUT 输入端口驱动 io_pipeIn_valid 与 io_pipeIn_bits_*；每个上升沿都被消费，有效事务的“接受沿”就是 io_pipeIn_valid=1 的时钟上升沿，不构造 valid&&ready 握手义务。父层/其它生产者分别驱动 io_redirect_*、io_specialMode/io_lqHeadPtr_*、io_csrTrigger_*、io_tlbResp_*、io_uncacheBypassResp_*、io_unalignTail_ready、nuke 查询槽等输入。
- 采样相位：每拍先记录边沿前输入；时钟上升沿后采样当拍组合输出（tlbReqKill、tlbPAddr、dcachePAddr、dcacheKill、forward kill/paddr、dataPathMeta*、unalignTail*、prefetchTrainHint、swInstrPrefetch*）；在下一上升沿后采样寄存器输出（io_pipeOut_valid/bits_*、io_perf_*_value）。kill 组合使用当拍输入与边沿后的 redirectNext/redirectNextNext 寄存器；寄存器更新使用边沿前 kill 与输入，禁止混用相位。
- reset 为高有效异步复位，立即清 redirectNext_valid、redirectNextNext_valid、pipeOutValid；pipeOutBits、redirect bits、perf 寄存器无复位。环境固定寄存器初始化语义；首次有效写（perf 为首次两拍已知输入）前不比较无复位 payload/perf。
- 本阶段不填写 pass/fail；下列 planned 仅表示计划，deferred/gap 保持未证明，out-of-domain 表示由其它层承接。每个 active 场景后续在有限窗口内逐拍比较全部采样拍、核对无额外响应/残留 kill 或 valid，并结清在途拍；结果由后续真实运行给出 run/nodeid。

### 来源到 DUT 映射与未分类项

| 上游/来源事务 | 本层观察与责任 | 出域承接 | 未证明/缺口 |
|---|---|---|---|
| S0 load 请求（pipeIn.valid、entrance、accessType、uop、vaddr/fullva/mask/paddr/noQuery、unalignHead、uncacheReplay/ncReplay） | 透传/计算后写入 pipeOut、tail 注入组合输出 | S0 tail 重翻译、S2/S3 replay 消费 | producer 可达编码（entrance、instrType/pftType/fuOpType）未确认 |
| TLB 响应（paddr_0/1、fullva、gpaddr_0、pbmt_0、excp_0_*、miss/fastMiss、isForVSnonLeafPTE） | paddr 合并、TLB 字段选择、tlbHit/tlbMiss | TLB 响应正确性与重填 | OBS-TRACERTL、OBS-PBMT（Pbmt.pma 常量假设） |
| 父层 redirect（当前/延迟 1/2 拍） | 三级 kill 与 redirect 流水 | redirect 产生、更年轻请求处理 | OBS-KILL-IN（外部 io.kill 无端口） |
| CSR trigger 四槽配置 | 真实 MemTrigger 集成、triggerAction/bp 写入 | CSR 配置合法性、TriggerAction 编码 | matchType=1/非法链、OBS-VEC、OBS-TRIG-ACTION |
| StoreUnit nuke 查询四槽 | cause_11、fastReplayNukeFirst | StoreUnit 查询合同、HasNukePAddrMatch | OBS-S2NUKE-MT、查询槽范围冲突 |
| 父层 specialMode/lqHeadPtr | specialModeReplay | specialMode 产生 | 比较字段文档对源码/RTL 冲突（无 robHeadPtr 端口） |
| 异常/trigger/replay 输出 | pipeOut 异常位、uop_trigger、shouldFastReplay、nuke 标志 | ROB/CSR 提交与完整异常向量 | OBS-EXCVEC、S1-BP 冲突 |
| 预取提示 | prefetchTrainHint、swInstrPrefetch | 预取器消费 | entrance/accessType 编码可达性 |
| reset/clock | 三个 valid 控制位异步清零、寄存器沿更新 | 复位释放同步、父层性能聚合 | 初始块宏/未定义初值由环境固定；OBS-PERF 6 位计数语义 |

未分类来源：LoadUnitS1/design__load-s1.md#11 指向的 docs/spec/design/contracts/load-trigger.md 不在本次工作区输入；design__README.md 与 verification__README.md 仅为上下文/元数据，不含独立 DUT 行为条款；无可用独立输入文档，因此不建立逐物理行映射，全部 inferred/open 需设计负责人确认。

### 行为族 × 结果域矩阵

说明：planned 仅表示已安排 active 场景，不是 PASS；gap 表示缺独立依据或观察；na 表示该结果域不适用于该行为族（理由列于格内）；out-of-domain 表示由其它层承接。括号内为行为矩阵对应场景。

| 行为族（requirements） | 正常有效拍 | 空拍/保持 | kill/redirect | miss/noQuery/bypass | 异常/trigger/replay/nuke | 复位 | 未证明/出域 |
|---|---|---|---|---|---|---|---|
| G-KILL（S1-KILL, S1-REDIR-PIPE） | planned（SC-KILL-REDIR） | planned（SC-KILL-REDIR 含 valid=0） | planned（SC-KILL-REDIR, SC-KILL-BOUNDARY, SC-REDIR-PIPE） | na（kill 公式不含 tlbResp/noQuery 字段） | na（kill 不依赖异常/trigger/nuke） | planned（SC-REDIR-PIPE 覆盖 redirect valid 清零） | gap（OBS-KILL-IN 外部 io.kill 无端口）；out-of-domain（redirect 产生由父层承接） |
| G-TLB（S1-PADDR, S1-TLB） | planned（SC-PADDR-SELECT, SC-TLB-MERGE） | planned（SC-PADDR-SELECT 含 valid=0 与 payload 保持） | planned（SC-REG 覆盖 kill 拍写入；组合 paddr 与 kill 无关） | planned（SC-PADDR-SELECT, SC-TLB-MERGE） | na（不产生异常/trigger/nuke 判定；透传位在 SC-EXC 检查） | na（组合 paddr 无复位状态；payload 由 SC-RESET） | gap（OBS-TRACERTL, OBS-PBMT）；out-of-domain（TLB 响应正确性由 TLB 承接） |
| G-EXC（S1-EXC） | planned（SC-EXC-FLAGS） | planned（SC-REG 覆盖有效拍后空拍保持） | planned（SC-EXC-FLAGS 含 kill 拍仍写） | planned（SC-EXC-FLAGS 覆盖 tlbHit=0 清零） | planned（pf/af/gpf 在 SC-EXC-FLAGS；bp 项转 SC-BP-ACTION） | na（payload 无复位，由 SC-RESET 检查保持） | gap（OBS-EXCVEC 其余位无端口；bp 项 defer）；out-of-domain（异常提交由 ROB/CSR 承接） |
| G-TRIG（S1-TRIG） | planned（SC-TRIG-SCALAR, SC-TRIG-VECTOR, SC-TRIG-CHAIN） | planned（SC-REG 覆盖空拍保持） | planned（SC-REG 覆盖 kill 拍仍写 uop_trigger） | planned（SC-TRIG-SCALAR 含 noQuery 强制 F） | planned（SC-TRIG-*；bp 结果转 S1-BP） | na（组合 triggerAction 无复位，payload 由 SC-RESET） | gap（SC-TRIG-UNKNOWN, OBS-VEC, OBS-TRIG-ACTION）；out-of-domain（CSR 配置合法性由 CSR 承接） |
| G-BP（S1-BP） | gap（S1-BP 动作集合文档/RTL 冲突，SC-BP-ACTION） | na（bp 为组合/有效拍写入，不涉空拍保持） | na（bp 不进入 killDCache/tlbReqKill） | gap（noQuery 强制 F 但 bp 权威定义仍待确认） | gap（bp 项参与 shouldFastReplay，SC-REPLAY-BP） | na（无独立复位状态） | gap（open S1-BP，无独立 oracle）；out-of-domain（isBreakpoint 定义由设计负责人/上层承接） |
| G-KILLPATH（S1-KILLPATH） | planned（SC-KILLPATH-COMB） | planned（SC-KILLPATH-COMB 含 valid=0→kill=1） | planned（SC-KILLPATH-COMB） | planned（SC-KILLPATH-COMB 覆盖 tlbMiss/tlbException） | planned（tlbException 项 active；specialModeReplay 项转 SC-SPECIAL deferred） | planned（SC-RESET 覆盖复位期间组合 kill） | gap（OBS-FWDKILL；specialModeReplay 项 open）；out-of-domain（下游消费 kill 由下游承接） |
| G-SPECIAL（S1-SPECIAL） | gap（S1-SPECIAL 字段冲突，SC-SPECIAL-REPLAY） | na（组合判定，空拍保持由 SC-REG） | gap（specialModeReplay 参与 kill，公式未确认） | na（公式不含 TLB 响应字段） | gap（pipeOut 写入，公式未确认） | na（无独立复位状态） | gap（open S1-SPECIAL，文档 robIdx/robHeadPtr 对 RTL lqIdx/lqHeadPtr）；out-of-domain（specialMode 产生由父层承接） |
| G-TLBREQKILL（S1-TLBREQKILL） | gap（扩展项权威性未确认，SC-TLBREQKILL-EXT） | gap（pipeIn.valid=0 扩展项行为未确认） | gap（kill\|specialModeReplay 基础项由 SC-KILLPATH 观察，扩展项未确认） | gap（涉及 tlbResp.valid/fastMiss 抑制，未确认） | gap（instrType[2]/pftType[1] 编码与门控未确认） | na（组合输出无复位状态） | gap（open S1-TLBREQKILL）；out-of-domain（isSwPrefetch 编码由上层/CSR 承接） |
| G-TAIL（S1-TAIL, S1-TAIL-PASS） | planned（SC-TAIL-ADDR-MASK, SC-TAIL-PASS） | planned（SC-TAIL-ADDR-MASK 含 unalignHead=0/valid=0） | planned（SC-TAIL-ADDR-MASK/SC-TAIL-PASS 含被 kill head） | na（tail 不依赖 tlbResp/noQuery；paddr 透传未翻译原值） | planned（tail exceptionVec 子集透传在 SC-TAIL-PASS） | na（纯组合输出，无复位状态） | gap（OBS-TAIL-META；tail mask 文档冲突保留 inferred）；out-of-domain（S0 重翻译/tail 身份由 S0 承接） |
| G-REPLAY（S1-REPLAY） | planned（SC-REPLAY） | planned（SC-REPLAY 含 pipeIn.valid=0） | planned（SC-REPLAY 核对不依赖 kill） | planned（SC-REPLAY 覆盖 tlbMiss 不受 noQuery 门控） | gap（bp 项受 S1-BP open；tlbException 项 active 覆盖） | na（payload 无复位，由 SC-RESET） | gap（SC-REPLAY-BP）；out-of-domain（S2/S3 replay 消费由下游承接） |
| G-NUKE（S1-NUKE-CAUSE, S1-NUKE-FAST） | gap（槽范围与 S2Head matchType 冲突，SC-NUKE-CAUSE-MATCH/SC-NUKE-FAST-MATCH） | gap（写入条件由 SC-REG 可观察但公式未确认） | na（nuke 判定不进入 kill 组合） | gap（cause_11 受 tlbHit\|noQuery 门控，规则待确认） | gap（cause_11/fastReplayNukeFirst 为 replay 标志且公式未确认） | na（无独立复位状态，payload 由 SC-RESET） | gap（open S1-NUKE-CAUSE/S1-NUKE-FAST，OBS-S2NUKE-MT）；out-of-domain（StoreUnit nuke 合同由 StoreUnit/父层承接） |
| G-META（S1-META） | planned（SC-META） | planned（SC-META 含 valid=0→valid=0） | planned（SC-META 含 kill=1→valid=0） | planned（SC-META 含 noQuery 与 paddr 选择） | na（dataPathMeta 不含异常/trigger/nuke 判定） | planned（SC-RESET 覆盖复位期间组合输出） | gap（OBS-TRACERTL, OBS-FWDKILL）；out-of-domain（DataPath/DCache 消费由下游/父层承接） |
| G-PREF（S1-PREF） | planned（SC-PREF） | planned（SC-PREF 含 valid=0） | planned（SC-PREF 含 kill 置起/清除） | na（预取提示公式不含 tlbResp/noQuery） | planned（isSwInstrPrefetch 标志组合在 SC-PREF） | na（纯组合输出，无复位状态） | gap（entrance/accessType 编码可达性，SC-LEGAL-DOMAIN）；out-of-domain（预取器消费由上层承接） |
| G-REG（S1-REG, S1-PIPEOUT-PASS, S1-PERF, S1-RESET） | planned（SC-REG, SC-PIPEOUT-PASS, SC-PERF, SC-RESET） | planned（SC-REG, SC-PIPEOUT-PASS, SC-PERF） | planned（SC-REG/SC-PIPEOUT-PASS 覆盖 kill 拍仍写） | planned（SC-PERF 覆盖 miss 位、SC-PIPEOUT-PASS 覆盖透传） | planned（写入时序在 SC-REG/SC-PIPEOUT-PASS，值由对应族比较） | planned（SC-RESET） | gap（OBS-PERF 6 位计数语义，SC-PERF-WIDTH）；out-of-domain（父层 perf 聚合/复位释放同步由父层承接） |
| G-LEGAL（S1-LEGAL） | gap（合法域合同未确认，SC-LEGAL-DOMAIN） | gap（合法域约束适用于每个采样拍，尚未确认） | gap（外部 io.kill 缺端口，合法域未确认） | gap（源码断言未保留在生成 RTL，是否强制未确认） | gap（matchType=1/非法链/ring 年龄边界等可达性未确认） | gap（复位释放沿同步关系未规定） | out-of-domain（ready/反压/外部 io.kill/mshr/tld forward 由父层承接，SC-LEGAL-READY）；gap（核心合法域与未知编码 SC-LEGAL-DOMAIN） |

## 场景与独立判据

以下 YAML 为 scenario 与 behavior_matrix 的结构化定义。所有主动场景的 共同约定见“硬件事务与采样约定”；oracle 均为从候选规格推导的独立模型，不读取 DUT 内部寄存器。

```yaml
kind: verification
dut: LoadUnitS1
behavior_matrix:
  - scenario: SC-KILL-REDIR
    outcome: 正常有效拍与 kill/redirect 取消
    status: planned
  - scenario: SC-KILL-BOUNDARY
    outcome: kill/redirect 匹配边界（level/isFormer/ring 年龄/entrance[0]）
    status: planned
  - scenario: SC-REDIR-PIPE
    outcome: redirect 流水自身匹配与复位清零
    status: planned
  - scenario: SC-PADDR-SELECT
    outcome: miss/noQuery/bypass 地址选择与 pipeOut paddr
    status: planned
  - scenario: SC-TLB-MERGE
    outcome: 正常有效拍 TLB 字段合并
    status: planned
  - scenario: SC-TLB-TRACE-RTL
    outcome: traceRTL 分支的 paddr/gpaddr 选择
    status: gap
    reason: |-
      生成顶层无 tracertlInfo/memoryAddrPA 端口（OBS-TRACERTL），无法激励或观察该分支；
      关闭条件：父层确认 traceRTL 是否在本次范围并提供端口或配置合同；承接方：父层/设计负责人。
  - scenario: SC-EXC-FLAGS
    outcome: 异常置位与透传
    status: planned
  - scenario: SC-TRIG-SCALAR
    outcome: trigger 标量匹配与动作升级
    status: planned
  - scenario: SC-TRIG-VECTOR
    outcome: trigger 向量 unit-stride 匹配
    status: planned
  - scenario: SC-TRIG-CHAIN
    outcome: trigger 链式/时序组合
    status: planned
  - scenario: SC-TRIG-UNKNOWN
    outcome: 未知编码 matchType=1 与非法链组合
    status: gap
    reason: |-
      matchType=1 与非法 chain 组合的合法域/producer 可达性未确认，缺少独立依据（S1-TRIG/S1-LEGAL）；
      关闭条件：CSR/设计负责人确认编码与可达性后补定向比较；承接方：CSR/设计负责人。
  - scenario: SC-TRIG-VEC-PORT
    outcome: 向量 trigger 偏移/掩码输出
    status: gap
    reason: |-
      生成端口无 vecBaseVaddr/vecVaddrOffset/vecTriggerMask/triggerVaddr/triggerMask（OBS-VEC），且缺独立 MemTrigger 合同；
      关闭条件：导出字段或提供消费者合同与独立证据；承接方：父层/向量单元。
  - scenario: SC-BP-ACTION
    outcome: bp 动作集合与 exceptionVec_3
    status: gap
    reason: |-
      文档 triggerAction==0 与 RTL triggerAction={0,A,1} 冲突且 TriggerAction.isBreakpoint 定义缺失（S1-BP）；
      关闭条件：设计负责人确认权威动作集合；承接方：设计负责人。
  - scenario: SC-KILLPATH-COMB
    outcome: 下游 kill 组合与 dataPathMeta.valid
    status: planned
  - scenario: SC-KILLPATH-FWDKILL
    outcome: mshr/tld forward kill
    status: gap
    reason: |-
      生成顶层无 mshrForwardKill/tldForwardKill 输出端口（OBS-FWDKILL）；
      关闭条件：消费者合同或导出端口；承接方：父层/MSHR/TLD。
  - scenario: SC-SPECIAL-REPLAY
    outcome: specialModeReplay 判定与 kill 贡献
    status: gap
    reason: |-
      文档比较字段 robIdx/robHeadPtr 与源码/RTL lqIdx/lqHeadPtr 冲突且无 robHeadPtr 端口（S1-SPECIAL）；
      关闭条件：设计负责人确认比较字段与端口；承接方：设计负责人。
  - scenario: SC-TLBREQKILL-EXT
    outcome: tlbReqKill 软件预取/fastMiss 抑制扩展项
    status: gap
    reason: |-
      扩展项权威性与 AccessType.isSwPrefetch 编码未确认（S1-TLBREQKILL）；
      关闭条件：设计负责人确认扩展项与门控条件；承接方：设计负责人/CSR。
  - scenario: SC-TAIL-ADDR-MASK
    outcome: tail 下一行地址与溢出掩码注入
    status: planned
  - scenario: SC-TAIL-META-GAP
    outcome: tail 身份/大小/noQuery 字段
    status: gap
    reason: |-
      生成端口无 tail entrance/size/align/unalignHead/noQuery/readWholeBank 字段（OBS-TAIL-META）；
      关闭条件：导出字段或提供 S0 消费者合同与独立证据；承接方：S0/父层。
  - scenario: SC-TAIL-PASS
    outcome: tail 已导出透传字段
    status: planned
  - scenario: SC-REPLAY
    outcome: shouldFastReplay 条件组合
    status: planned
  - scenario: SC-REPLAY-BP
    outcome: shouldFastReplay 的 bp 项
    status: gap
    reason: |-
      shouldFastReplay 中 bp 项依赖 open 的 S1-BP 定义；
      关闭条件：设计负责人确认 bp 动作集合后补定向比较；承接方：设计负责人。
  - scenario: SC-NUKE-CAUSE-MATCH
    outcome: cause_11 nuke 匹配
    status: gap
    reason: |-
      查询槽范围与 S2Head matchType 处理在文档/源码/RTL 间冲突（S1-NUKE-CAUSE, OBS-S2NUKE-MT）；
      关闭条件：设计负责人确认槽范围与 HasNukePAddrMatch 定义；承接方：设计负责人/StoreUnit。
  - scenario: SC-NUKE-FAST-MATCH
    outcome: fastReplayNukeFirst 匹配
    status: gap
    reason: |-
      查询槽范围（是否含 S2Head 槽）权威性未确认（S1-NUKE-FAST）；
      关闭条件：设计负责人确认查询槽范围与 SQ 身份语义；承接方：设计负责人/StoreUnit。
  - scenario: SC-META
    outcome: dataPathMeta 与 forward paddr 映射
    status: planned
  - scenario: SC-PREF
    outcome: prefetchTrainHint 与 swInstrPrefetch
    status: planned
  - scenario: SC-PIPEOUT-PASS
    outcome: pipeOut 透传字段与空拍保持
    status: planned
  - scenario: SC-REG
    outcome: pipeOutValid 与寄存器写入/保持时序
    status: planned
  - scenario: SC-PERF
    outcome: perf 两拍移位脉冲
    status: planned
  - scenario: SC-PERF-WIDTH
    outcome: perf 6 位计数语义
    status: gap
    reason: |-
      RTL 仅 bit0 为两拍脉冲、bits[5:1] 恒 0，generatePerfEvent 6 位计数语义未确认（OBS-PERF）；
      关闭条件：父层/性能提供 generatePerfEvent 与消费者合同；承接方：父层/性能。
  - scenario: SC-RESET
    outcome: 异步复位范围与释放后首次有效写
    status: planned
  - scenario: SC-LEGAL-DOMAIN
    outcome: 合法域/源码断言/未知可达性
    status: gap
    reason: |-
      无独立输入合同、源码断言未保留在生成 RTL、未知编码可达性未确认（S1-LEGAL）；
      关闭条件：父层/S0/StoreUnit/CSR 确认合法输入合同与断言强制性；承接方：父层/S0/StoreUnit/CSR。
  - scenario: SC-LEGAL-READY
    outcome: ready/反压与外部 io.kill/mshr/tld forward
    status: out-of-domain
    reason: |-
      生成顶层无 pipeIn/pipeOut/tlbResp ready 端口、无 io.kill 输入、无 mshr/tld forward kill 输出（OBS-READY, OBS-KILL-IN, OBS-FWDKILL）；反压/停顿与外部 kill 属父层合同范围，本层不虚构 ready 完成义务；承接方：父层/S0/S2。
scenarios:
  - id: SC-KILL-REDIR
    requirement: S1-KILL
    stimulus: |-
      由 S0 在每个时钟拍驱动 io_pipeIn_valid 与 io_pipeIn_bits_*（含 robIdx_flag/value/isFormer、entrance、accessType 等）；由父层驱动 io_redirect_valid 与 io_redirect_bits_{level,robIdx_flag,robIdx_value,robIdx_isFormer}。先施加当前拍 redirect 命中，再在随后两拍保持 io_redirect_valid=0 并送入新的 pipeIn 有效拍以观察延迟 1 拍与延迟 2 拍 redirect 命中，同时插入 io_pipeIn_valid=0 空拍；合法域要求 pipeIn.valid=1 且 noQuery=0 时 io_tlbResp_valid=1。
    expected: |-
      kill = ~io_pipeIn_valid | (io_redirect_valid & match(当前)) | (延迟1拍 valid & match) | (延迟2拍 valid & match & io_pipeIn_bits_entrance[0])。边沿后当拍组合输出 io_dcacheKill/io_sqForwardKill/io_sbufferForwardKill/io_uncacheForwardKill 及固定无扩展项/无 special 条件下的 io_tlbReqKill 等于 kill，io_dataPathMeta_valid = io_pipeIn_valid & ~kill；下一沿后 io_pipeOut_valid = ~kill & io_pipeIn_valid。空拍 kill=1、dataPathMeta_valid=0、pipeOut_valid=0。
    oracle: |-
      独立组合/寄存器 kill 判定模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-KILL 与 #S1-REDIR-PIPE 候选公式（inferred）；只由边沿前输入历史计算，不读取 DUT 内部 redirect 寄存器。
    completion: |-
      有限窗口（>=6 拍）覆盖当前/延迟1/延迟2/空拍，逐拍比较全部采样；末尾 drain 2 拍确认无残留 redirect kill 或额外 valid 脉冲；首次有效写前不比较 payload。
    status: active
  - id: SC-KILL-BOUNDARY
    requirement: S1-KILL
    stimulus: |-
      由 S0 与父层逐项构造 match 判定边界：io_redirect_bits_level=0/1；robIdx_flag/value 相同、flag 不同而 value 拖尾、value 前/后相邻 ring 边界；pipeIn.isFormer 与 redirect.isFormer 四种组合；延迟 2 拍 redirect 下 entrance[0]=0/1；以及 pipeIn.valid=0 空拍。
    expected: |-
      match 模型为：level=1 项要求 same(r) 且 pipeIn.isFormer==r.isFormer；第二项为 pipeIn.robIdx_flag ^ r.robIdx_flag ^ (pipeIn.robIdx_value > r.robIdx_value)；第三项为 same(r) & ~pipeIn.isFormer & r.isFormer（与 level 无关）；延迟 2 拍项还需 entrance[0]=1。据此比较组合 kill 输出与下一拍 pipeOut_valid；验证 level=1 同 entry 不同 isFormer 仅在第三项成立时命中。
    oracle: |-
      独立 match 谓词模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-KILL 公式及“主要风险与资料冲突”第 6 项；按 inferred 公式建模而非文档文字，不读取 DUT 内部。
    completion: |-
      有限窗口内覆盖 level、isFormer 四种组合、same entry、flag ring 与 value 严格大小边界、entrance[0]=0/1；逐拍比较所有 kill 输出与 pipeOut_valid，确认样本能区分正确与反转匹配规则；末尾无残留 kill。
    status: active
  - id: SC-REDIR-PIPE
    requirement: S1-REDIR-PIPE
    stimulus: |-
      父层连续多拍驱动 io_redirect_valid 序列（含 1/0 交替）及互不相同的 io_redirect_bits_*，在 valid=0 拍确认 bits 保持；随后拉高 reset 一个异步脉冲再释放；释放后在延迟 1/2 拍位置送入 entrance[0]=0/1 的 pipeIn 有效拍。
    expected: |-
      redirectNext_valid<=io_redirect_valid、redirectNextNext_valid<=旧 redirectNext_valid，reset 异步立即清 0；redirectNext bits 仅在 io_redirect_valid=1 的沿装载，redirectNextNext bits 仅在旧 redirectNext_valid=1 的沿装载，否则保持旧值。仅通过与 S1-KILL 相同的公开组合 kill 输出与 io_pipeOut_valid 间接比较延迟匹配行为。
    oracle: |-
      独立两级 valid/bits 流水模型，来源 design spec #S1-REDIR-PIPE 候选装载条件（inferred）；不读取 DUT 内部寄存器；reset 清 valid 后不再使用旧 bits 作预期。
    completion: |-
      覆盖连续 redirect 序列、valid=0 保持拍、异步 reset 清零与释放后至少 3 拍；逐拍比较延迟 1/2 拍 kill 行为，确认 reset 后无陈旧 redirect kill 残留。
    status: active
  - id: SC-PADDR-SELECT
    requirement: S1-PADDR
    stimulus: |-
      S0 驱动不同的 io_pipeIn_bits_paddr、io_pipeIn_bits_noQuery=0/1、io_pipeIn_valid=0/1；bypass 生产者驱动 io_uncacheBypassResp_valid=0/1 及 bits_paddr；TLB 生产者驱动 io_tlbResp_valid=0/1、io_tlbResp_bits_paddr_0/paddr_1；四路 paddr 取互不相同值。
    expected: |-
      noQueryPAddr = io_uncacheBypassResp_valid ? io_uncacheBypassResp_bits_paddr : io_pipeIn_bits_paddr；paddr = io_pipeIn_bits_noQuery ? noQueryPAddr : io_tlbResp_bits_paddr_0；io_tlbPAddr = noQueryPAddr；io_dcachePAddr = noQuery ? noQueryPAddr : io_tlbResp_bits_paddr_1；io_storeForwardReq_paddr = io_mshrForwardReq_paddr = io_tldForwardReq_paddr = paddr；下一沿后 io_pipeOut_bits_paddr 在有效拍等于 paddr。选择不依赖 io_tlbResp_valid，空拍不更新 payload。
    oracle: |-
      独立三选一与双端口选择模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-PADDR（inferred）；直接由公开输入计算，不读取 DUT 内部 paddr 线网。
    completion: |-
      覆盖 noQuery×bypass.valid×tlbResp.valid×pipeIn.valid 代表组合及 tlbResp.valid=0 选择；逐拍比较全部组合输出与下一拍 pipeOut.paddr，核对 valid=0 拍保持；末尾无多余更新。
    status: active
  - id: SC-TLB-MERGE
    requirement: S1-TLB
    stimulus: |-
      io_pipeIn_valid=1 拍由 S0 驱动 io_pipeIn_bits_fullva 与 noQuery，由 TLB 驱动 io_tlbResp_valid=0/1、miss=0/1、fullva、gpaddr_0、pbmt_0、excp_0_{vaNeedExt,isHyper,gpf_ld,pf_ld,af_ld}、isForVSnonLeafPTE；pipeIn.fullva 与 tlbResp.fullva 取不同值以区分来源。
    expected: |-
      tlbHit = tlbResp.valid & ~miss & ~noQuery；tlbMiss = tlbResp.valid & miss；下一沿后 io_pipeOut_bits_fullva = io_tlbResp_bits_fullva（非 pipeIn.fullva）；tlbAccessResult = noQuery ? 1 : tlbHit ? 2 : 4；pbmt = tlbHit ? tlbResp.pbmt_0 : 2'h0；gpaddr = io_tlbResp_bits_gpaddr_0；tlbException_vaNeedExt/isHyper = tlbResp.excp_0_*；isForVSnonLeafPTE = tlbResp.isForVSnonLeafPTE。
    oracle: |-
      独立字段合并模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-TLB（inferred）；非 hit pbmt=0 属 OBS-PBMT 常量假设，仅作候选判据；不读取 DUT 内部。
    completion: |-
      覆盖 tlbAccessResult 三态 1/2/4、pbmt hit/non-hit、tlbResp.valid=0 且 pipeIn.valid=1、excp/isForVSnonLeafPTE 各真/假；逐拍比较全部导出字段，核对 fullva 来源；首次有效写前不比较 payload。
    status: active
  - id: SC-TLB-TRACE-RTL
    requirement: S1-TLB
    stimulus: |-
      尝试以 traceRTL 模式配置激励 paddr/gpaddr 选择分支。
    expected: |-
      无独立可观察预期：生成顶层无 tracertlInfo/memoryAddrPA 端口。
    oracle: |-
      无独立依据（OBS-TRACERTL 未证明，源码 TraceRTLChoose 分支无端口）。
    completion: |-
      关闭条件：父层确认 traceRTL 是否在本次验证范围并提供端口或配置合同；承接方：父层/设计负责人；关闭前不得用非 traceRTL 行为替代或计为通过。
    status: deferred
    reason: |-
      生成端口裁剪（OBS-TRACERTL）导致该配置分支无法激励与观察；需父层提供 traceRTL 合同或确认不属本层范围。
  - id: SC-EXC-FLAGS
    requirement: S1-EXC
    stimulus: |-
      io_pipeIn_valid=1 拍驱动 io_tlbResp_valid=0/1、miss=0/1、noQuery=0/1、excp_0_{pf_ld,af_ld,gpf_ld} 全部置位/清除组合；驱动 io_pipeIn_bits_uop_exceptionVec_{23,19,15,7,6} 不同模式及 unalignHead=0/1 以观察 tail 子集；含一个 kill 拍。
    expected: |-
      pf = tlbHit & pf_ld、af = tlbHit & af_ld、gpf = tlbHit & gpf_ld、tlbException = pf|af|gpf；下一沿后 io_pipeOut_bits_uop_exceptionVec_13=pf、_5=af、_21=gpf，_23/_19/_15/_7/_6 逐位等于边沿前 pipeIn 输入；io_unalignTail_bits_uop_exceptionVec_{23,19,15,7,6} 当拍组合等于 pipeIn 对应位。exceptionVec_3(bp) 属 S1-BP 未决范围，不在本场景独立比较。
    oracle: |-
      独立布尔异常置位与透传模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-EXC（inferred）；bp 位不建模为确定答案；不读取 DUT 内部。
    completion: |-
      覆盖 tlbHit=0/1 与 pf/af/gpf 各组合、透传位模式、tail 子集；逐拍比较导出异常位，确认非 tlbHit 时产生位清零；首次有效写前不比较；未导出位保持未证明。
    status: active
  - id: SC-TRIG-SCALAR
    requirement: S1-TRIG
    stimulus: |-
      由 CSR 配置 io_csrTrigger_tdataVec_0..3 与 tEnableVec_0..3（合法 enable、load=1、select=0、debugMode=0/1、action=0/1、triggerCanRaiseBpExp=0/1）；由 S0/TLB 驱动标量输入：io_pipeIn_bits_accessType_instrType[2]=0（isPrf=0）、instrType[1]=0 使非 vector unit-stride、io_tlbResp_bits_fullva[49:0] 作 trigger vaddr 且与 io_pipeIn_bits_vaddr 取不同值、io_pipeIn_bits_mask 使 mask[tdata2[3:0]]=1；matchType=0/2/3 及等值/小于/大于边界；含 noQuery=0/1。
    expected: |-
      triggerAction 当拍组合：noQuery=1 恒 4'hF；否则任一合法槽 action==1 命中→4'h1；否则任一合法槽 action==0 命中且 triggerCanRaiseBpExp=1→4'hA；否则 4'hF。标量命中条件：~select & ~debugMode & tEnableVec & tdataVec.load & ~isPrf 且 matchType==3 时 vaddr<tdata2[49:0]、matchType==2 时 vaddr>=tdata2[49:0]、matchType==0 时 vaddr==tdata2[49:0]；下一沿后 io_pipeOut_bits_uop_trigger=triggerAction。vaddr 取 tlbResp.fullva[49:0]。
    oracle: |-
      独立 MemTrigger 行为模型，按公开 CSR 与 load 输入由 design spec #S1-TRIG 语义推导（inferred），不调用或读取 DUT 内真实 MemTrigger 子模块内部信号。
    completion: |-
      覆盖 matchType=0/2/3 相对边界、action=0/1、raiseBpExp=0/1、debugMode、noQuery、四槽逐槽命中/不命中；逐拍比较 uop_trigger；matchType=1 与非法链转 SC-TRIG-UNKNOWN；有限窗口后无残留。
    status: active
  - id: SC-TRIG-VECTOR
    requirement: S1-TRIG
    stimulus: |-
      配置 CSR 槽 load=1、select=0、debugMode=0、tEnableVec=1、action=0/1；S0 驱动 io_pipeIn_bits_accessType_instrType[1]=1 且 io_pipeIn_bits_uop_fuOpType[6:5]=2'h0（isVectorUnitStride=1）；TLB 驱动 fullva[49:0] 使 {14'h0,vaddr[49:4]} 等于或不等于 tdata2[63:4]；io_pipeIn_bits_mask 使 mask[tdata2[3:0]]=1/0；instrType[2](isPrf)=0/1。
    expected: |-
      向量 unit-stride 槽命中条件：~select & ~debugMode & tEnableVec & tdataVec.load & ({14'h0,io_tlbResp_bits_fullva[49:4]} == tdata2[63:4]) & io_pipeIn_bits_mask[tdata2[3:0]]，不要求 ~isPrf。命中后 action==1→4'h1；action==0 且 triggerCanRaiseBpExp=1→4'hA；否则 4'hF；noQuery=1 强制 4'hF；下一沿后 uop_trigger 等于该值。
    oracle: |-
      独立向量分支语义模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-TRIG（inferred，向量编码映射待确认）；只由公开 CSR 与 load 字段计算。
    completion: |-
      覆盖地址高位相等/不等、mask 索引位 1/0、isPrf 0/1、action/升级与 noQuery；逐拍比较 uop_trigger；向量偏移/掩码输出缺口转 SC-TRIG-VEC-PORT；有限窗口后无残留。
    status: active
  - id: SC-TRIG-CHAIN
    requirement: S1-TRIG
    stimulus: |-
      配置槽 0 与槽 1 的合法 chain 组合：chain0=0/1，chain1=0，timing0/timing1 相等或不等；使槽 0/1 命中或未命中，槽 2/3 关闭或作独立槽；驱动 action 与 triggerCanRaiseBpExp 以区分优先级。
    expected: |-
      槽 0 输出命中条件为 hit0 & ~chain0；槽 i(i>0) 要求 chain_i=0，且 chain_{i-1}=1 时要求 hit_{i-1} 且 timing_{i-1}==timing_i，chain_{i-1}=0 时槽独立命中。按此计算最终 triggerAction（action=1 优先→1；action=0 且升级→A；否则 F）并与下一沿后 uop_trigger 比较；非法链组合转 SC-TRIG-UNKNOWN。
    oracle: |-
      独立四槽链式/时序优先级模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-TRIG（inferred，链式合法性待确认）；不复制 RTL 逐分支代码。
    completion: |-
      覆盖 chain0=0/1、timing 相等/不等、前槽 hit 真/假、槽优先级冲突；逐拍比较 uop_trigger；非法链单列 deferred；有限窗口后无残留。
    status: active
  - id: SC-TRIG-UNKNOWN
    requirement: S1-TRIG
    stimulus: |-
      构造 matchType=1、链式槽 chain_i=1 或前槽缺失的非法/未确认组合。
    expected: |-
      无独立确认预期：matchType=1 在候选语义中不命中，但可达性与权威编码未确认；非法链组合的优先级/行为未确认。
    oracle: |-
      无独立依据（未知编码/非法链可达性未确认，design spec S1-LEGAL/S1-TRIG next_action）。
    completion: |-
      关闭条件：CSR/设计负责人确认 matchType=1 与 chain 合法域及可达性后再补定向比较；承接方：CSR/设计负责人；确认前不得作为功能反例或通过证据。
    status: deferred
    reason: |-
      matchType=1 与非法 chain 组合属于未确认合法输入域（S1-LEGAL/S1-TRIG），缺少独立依据和 producer 可达性确认。
  - id: SC-TRIG-VEC-PORT
    requirement: S1-TRIG
    stimulus: |-
      尝试驱动向量 trigger 基址/偏移并观察 triggerVaddr/triggerMask/vecVaddrOffset/vecTriggerMask。
    expected: |-
      无端口预期：生成顶层无 vecBaseVaddr 输入及 vecVaddrOffset/vecTriggerMask/triggerVaddr/triggerMask 输出。
    oracle: |-
      无独立依据（OBS-VEC）。
    completion: |-
      关闭条件：导出对应字段或父层/向量单元提供消费者合同与独立证据；承接方：父层/向量单元；关闭前保持未证明。
    status: deferred
    reason: |-
      生成端口裁剪（OBS-VEC）使向量触发偏移/掩码不可观察且缺少独立 MemTrigger 合同。
  - id: SC-BP-ACTION
    requirement: S1-BP
    stimulus: |-
      配置 triggerAction 为 0/1/A/F 的合法场景及 triggerCanRaiseBpExp=0/1，观察 io_pipeOut_bits_uop_trigger 与 io_pipeOut_bits_uop_exceptionVec_3。
    expected: |-
      无独立确认预期：design__load-s1.md#4 写 bp=(triggerAction==0)，RTL 写 bp=(triggerAction∈{0,A,1})，生成 MemTrigger 只输出 1/A/F；两种模型在 triggerAction=1/A 时相反，不能任选一侧。
    oracle: |-
      无独立依据（TriggerAction.isBreakpoint 定义不在工作区，来源冲突）。
    completion: |-
      关闭条件：设计负责人确认 bp 权威动作集合与 TriggerAction.isBreakpoint 定义，再定义独立 expected 并补 exceptionVec_3 与 shouldFastReplay bp 项比较；承接方：设计负责人；关闭前不得计为通过。
    status: deferred
    reason: |-
      S1-BP 来源冲突（文档 triggerAction==0 对 RTL action∈{0,A,1}），无独立 oracle。
  - id: SC-KILLPATH-COMB
    requirement: S1-KILLPATH
    stimulus: |-
      在 specialMode=0 且软件预取扩展项禁用的合法输入下，分别置起/清除 kill（空拍或 redirect 命中）、tlbMiss（io_tlbResp_valid=1 & miss=1）、tlbException（tlbHit 下 pf/af/gpf=1），覆盖普通有效拍、各条件单独置起拍、全 1 组合拍与 io_pipeIn_valid=0 空拍。
    expected: |-
      killDCache = kill | tlbMiss | tlbException（specialMode=0 且扩展禁用）；io_dcacheKill = io_sqForwardKill = io_sbufferForwardKill = killDCache；io_uncacheForwardKill = kill；io_dataPathMeta_valid = io_pipeIn_valid & ~kill；io_tlbReqKill = kill（固定无 special/扩展项）。空拍时 kill=1 使 dcache/sq/sbuffer/uncache kill=1、dataPathMeta_valid=0。
    oracle: |-
      独立布尔组合模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-KILLPATH（inferred）；specialModeReplay 与扩展项分别在 deferred 场景处理，本场景固定为 0/禁用以免用未确认公式作 oracle。
    completion: |-
      覆盖各置起源真/假、普通拍、空拍及复位期间组合输出；逐拍比较各 kill 与 dataPathMeta_valid；mshr/tld forward kill 无端口部分转 SC-KILLPATH-FWDKILL；有限窗口后无残留。
    status: active
  - id: SC-KILLPATH-FWDKILL
    requirement: S1-KILLPATH
    stimulus: |-
      任意有效/空拍下尝试观察 mshrForwardKill 与 tldForwardKill。
    expected: |-
      无端口预期：生成顶层无这两个输出端口。
    oracle: |-
      无独立依据（OBS-FWDKILL）。
    completion: |-
      关闭条件：消费者合同或导出端口；承接方：父层/MSHR/TLD；关闭前不得声明 forward kill 已验证。
    status: deferred
    reason: |-
      生成端口裁剪（OBS-FWDKILL）导致 mshr/tld forward kill 不可观察。
  - id: SC-SPECIAL-REPLAY
    requirement: S1-SPECIAL
    stimulus: |-
      specialMode=0/1 下构造 lqIdx 与 lqHeadPtr 相等/不等及 flag/value 边界；文档所称 robIdx 与不存在的 robHeadPtr 语义无法激励。
    expected: |-
      无独立确认预期：文档写 specialMode & pipeIn.robIdx != robHeadPtr，源码/RTL 写 specialMode & {lqIdx_flag,lqIdx_value} != {lqHeadPtr_flag,lqHeadPtr_value}；DUT 无 robHeadPtr 端口，不能按单侧判定。
    oracle: |-
      无独立依据（S1-SPECIAL 冲突，robIdx.needFlush/权威比较字段未确认）。
    completion: |-
      关闭条件：设计负责人确认比较字段与端口，再补 specialModeReplay 在 pipeOut 与各 kill/tlbReqKill 中的定向比较；承接方：设计负责人；关闭前不得计为通过。
    status: deferred
    reason: |-
      S1-SPECIAL 文档与源码/RTL 冲突且缺 robHeadPtr 端口，无独立 oracle。
  - id: SC-TLBREQKILL-EXT
    requirement: S1-TLBREQKILL
    stimulus: |-
      构造 instrType[2]、pftType[1:0]、io_pipeIn_valid、io_tlbResp_valid、io_tlbResp_bits_fastMiss 与 specialMode/lqHeadPtr 组合，覆盖 pipeIn.valid=0 拍。
    expected: |-
      无独立确认预期：文档仅 kill|specialRequest，RTL/源码含 instrType[2]&pftType[1]&~(pipeIn.valid&tlbResp.valid&fastMiss) 扩展项；扩展项权威性及编码映射未确认。
    oracle: |-
      无独立依据（S1-TLBREQKILL 冲突，AccessType.isSwPrefetch 编码未提供）。
    completion: |-
      关闭条件：设计负责人确认扩展项是否权威、精确位与门控条件后定义独立 expected 并补比较；承接方：设计负责人/CSR；关闭前不得计为通过。
    status: deferred
    reason: |-
      S1-TLBREQKILL 扩展项的权威性与编码未确认，缺少独立 oracle。
  - id: SC-TAIL-ADDR-MASK
    requirement: S1-TAIL
    stimulus: |-
      S0 驱动 io_pipeIn_valid=0/1、io_pipeIn_bits_unalignHead=0/1、io_pipeIn_bits_vaddr[3:0] 取 0/1/12/15 等跨行点且 vaddr[49:4] 取近满值以测进位回绕、io_pipeIn_bits_fullva 取高位近回绕值作用于 fullva[63:4]+1、io_pipeIn_bits_uop_fuOpType[3]=0/1 及 fuOpType[3:1]=0..7 各尺寸编码；包含被 redirect/kill 命中的 head 拍以测 tail 不被 kill 门控。
    expected: |-
      当拍组合输出：io_unalignTail_valid = io_pipeIn_valid & io_pipeIn_bits_unalignHead（不受 kill 门控）；io_unalignTail_bits_vaddr = {46'(vaddr[49:4]+1),4'h0}（50 位回绕）；io_unalignTail_bits_fullva = {60'(fullva[63:4]+1),4'h0}（64 位回绕）；base = fuOpType[3] ? 16'hFFFF : ((16'h1 << (1 << fuOpType[3:1])) - 1)；io_unalignTail_bits_mask = ((base << vaddr[3:0]) >> 16) & 16'h7FFF，bit15=0 且低 4 位可非零。
    oracle: |-
      独立下一行地址与字节溢出掩码模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-TAIL 候选公式（inferred；文档“低 4 位恒 0”与公式冲突保留为待确认，不按文档改平）；不读取 DUT 内部。
    completion: |-
      覆盖 fuOpType 各尺寸编码、vaddr[3:0] 边界（含 12、15）、vaddr/fullva 回绕、unalignHead=0 与被 kill head；逐拍比较 valid/vaddr/fullva/mask，确认 tail 不被 kill 门控；缺失 tail 字段转 SC-TAIL-META-GAP；有限窗口后无残留。
    status: active
  - id: SC-TAIL-META-GAP
    requirement: S1-TAIL
    stimulus: |-
      尝试观察 tail 的 entrance/size/align/unalignHead/noQuery/readWholeBank 身份字段。
    expected: |-
      无端口预期：生成 io_unalignTail_bits_* 无上述字段。
    oracle: |-
      无独立依据（OBS-TAIL-META）。
    completion: |-
      关闭条件：导出对应字段或提供 S0 消费者合同与独立证据；承接方：S0/父层；关闭前 tail 注入身份与重新翻译义务保持未证明。
    status: deferred
    reason: |-
      生成端口裁剪（OBS-TAIL-META）使 tail 身份/大小/noQuery 字段不可观察。
  - id: SC-TAIL-PASS
    requirement: S1-TAIL-PASS
    stimulus: |-
      io_pipeIn_valid=1、io_pipeIn_bits_unalignHead=1 拍驱动全部已导出透传字段的可区分取值（含全 0/全 1/交替模式）：accessType_instrType/pftType/pftCoh、uop 子集、exceptionVec_{23,19,15,7,6}、paddr、mshrId、replayQueueIdx、uncacheReplay、ncReplay；包含被 kill 的 head 拍。
    expected: |-
      io_unalignTail_bits_* 的 accessType_*、uop 子集（isRVC/ftqPtr/ftqOffset/fuOpType/rfWen/fpWen/vecWen/v0Wen/pdest/robIdx/storeSetHit/waitSqIdx/loadWaitBit/loadWaitStrict/lqIdx/sqIdx）、exceptionVec_{23,19,15,7,6}、paddr（未翻译原值）、mshrId、replayQueueIdx、uncacheReplay、ncReplay 当拍组合逐字段等于边沿前 pipeIn 输入，且不受 kill 门控。
    oracle: |-
      由 design spec #S1-TAIL-PASS（inferred）定义的对边沿前 pipeIn 输入的逐字段透传比较，不读取 DUT 内部。
    completion: |-
      覆盖全部已导出透传字段的不同取值及被 kill head 拍；逐拍逐字段比较；缺失 entrance/size/noQuery 等字段转 SC-TAIL-META-GAP；有限窗口后无残留。
    status: active
  - id: SC-REPLAY
    requirement: S1-REPLAY
    stimulus: |-
      组合 unalignTailInjectValid（io_pipeIn_valid & io_pipeIn_bits_unalignHead）、io_unalignTail_ready=0/1、tlbMiss（io_tlbResp_valid & miss，含 noQuery=0/1）、tlbException（tlbHit 下 pf/af/gpf）、pipeIn.valid=0；CSR trigger 配置保证 triggerAction=F 使 bp 项在文档与 RTL 下均为 0。
    expected: |-
      shouldFastReplay = unalignTailInjectValid & ~io_unalignTail_ready & ~tlbMiss & ~(tlbException | bp)，本场景 bp=0；tlbMiss 不受 noQuery 门控；在 pipeIn.valid=1 时于下一沿后写入 io_pipeOut_bits_shouldFastReplay；不依赖 kill。
    oracle: |-
      独立布尔模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-REPLAY（inferred）；固定 triggerAction=F 以隔离 open 的 bp 项；不读取 DUT 内部。
    completion: |-
      覆盖各条件真/假组合、noQuery=0/1、pipeIn.valid=0；逐拍比较 shouldFastReplay；bp 触发路径转 SC-REPLAY-BP；有限窗口后无残留。
    status: active
  - id: SC-REPLAY-BP
    requirement: S1-REPLAY
    stimulus: |-
      配置 triggerAction=1/A 使 bp 候选为 1，驱动 unalignTailInjectValid/ready/tlbMiss/tlbException 组合并观察 io_pipeOut_bits_shouldFastReplay。
    expected: |-
      无独立确认预期：shouldFastReplay 的 bp 项取决于 S1-BP 权威定义（文档 vs RTL 动作集合冲突）。
    oracle: |-
      无独立依据（依赖 open 的 S1-BP）。
    completion: |-
      关闭条件：设计负责人确认 bp 定义后补 bp=1 时 shouldFastReplay 的定向比较；承接方：设计负责人；关闭前不得计为通过。
    status: deferred
    reason: |-
      shouldFastReplay 的 bp 项依赖 open 的 S1-BP 定义，缺少独立 oracle。
  - id: SC-NUKE-CAUSE-MATCH
    requirement: S1-NUKE-CAUSE
    stimulus: |-
      构造 staNukeQueryReq_0/1（matchType=0/1/2/3）与 staS2HeadNukeQueryReq_0/1 的 paddr/mask/ROB 年龄匹配组合，以及 tlbHit/noQuery 门控组合。
    expected: |-
      无独立确认预期：查询槽范围（是否含 S2Head）与 S2Head 的 paddr matchType 规则在文档/源码/RTL 间冲突，HasNukePAddrMatch 定义不在工作区。
    oracle: |-
      无独立依据（S1-NUKE-CAUSE 冲突，OBS-S2NUKE-MT）。
    completion: |-
      关闭条件：设计负责人确认查询槽范围与 S2Head 匹配规则，再定义独立 expected 并补 cause_11 比较；承接方：设计负责人/StoreUnit；关闭前不得计为通过。
    status: deferred
    reason: |-
      S1-NUKE-CAUSE 槽范围/S2Head matchType 冲突且缺独立定义。
  - id: SC-NUKE-FAST-MATCH
    requirement: S1-NUKE-FAST
    stimulus: |-
      构造四个 nuke 查询槽 valid=0/1、sqIdx 身份匹配/不匹配与 storeSetHit/waitSqIdx 组合。
    expected: |-
      无独立确认预期：是否纳入 staS2HeadNukeQueryReq_0/1 的槽范围权威性未确认。
    oracle: |-
      无独立依据（S1-NUKE-FAST 槽范围冲突）。
    completion: |-
      关闭条件：设计负责人确认查询槽范围与 SQ 身份字段语义后补 fastReplayNukeFirst 比较；承接方：设计负责人/StoreUnit；关闭前不得计为通过。
    status: deferred
    reason: |-
      S1-NUKE-FAST 查询槽范围权威性未确认，缺少独立 oracle。
  - id: SC-META
    requirement: S1-META
    stimulus: |-
      覆盖 io_pipeIn_valid=0/1、io_pipeIn_bits_uncacheReplay/ncReplay 四种组合、paddr[3:0]、fuOpType、fpWen、unalignHead、noQuery；同时置起/清除 kill（empty 或 redirect 命中），观察边沿后当拍 dataPathMeta 输出与 forward paddr。
    expected: |-
      io_dataPathMeta_valid = io_pipeIn_valid & ~kill；io_dataPathMeta_bits_bankOffset = paddr[3:0]；bits_fuOpType = io_pipeIn_bits_uop_fuOpType；bits_fpWen = io_pipeIn_bits_uop_fpWen；bits_isUnalignHead = io_pipeIn_bits_unalignHead；bits_isNCReplay = io_pipeIn_bits_uncacheReplay & io_pipeIn_bits_ncReplay；bits_isMMIOReplay = io_pipeIn_bits_uncacheReplay & ~io_pipeIn_bits_ncReplay；forward paddr 按 S1-PADDR。valid=0 或 kill=1 时 dataPathMeta_valid=0。
    oracle: |-
      独立字段映射模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-META（inferred）；paddr/forward 部分复用 #S1-PADDR 独立选择模型；不读取 DUT 内部。
    completion: |-
      覆盖 uncacheReplay/ncReplay 全组合、paddr 低位、fuOpType/fpWen/unalignHead、noQuery 与 valid=0/kill=1；逐拍比较全部 dataPathMeta 字段；traceRTL 与缺失 forward kill 转各自 deferred 场景；有限窗口后无残留。
    status: active
  - id: SC-PREF
    requirement: S1-PREF
    stimulus: |-
      覆盖 io_pipeIn_bits_entrance[6:5] 四种组合、io_pipeIn_bits_accessType_instrType[2]、io_pipeIn_bits_accessType_pftType[1:0] 全组合、kill 置起/清除与 io_pipeIn_valid=0/1，驱动不同 vaddr 以区分 swInstrPrefetch_bits_vaddr。
    expected: |-
      isSwInstrPrefetch = instrType[2] & pftType[1] & pftType[0]；io_prefetchTrainHint = io_pipeIn_valid & ~kill & (entrance[6] | entrance[5]) & ~isSwInstrPrefetch；io_swInstrPrefetch_valid = io_pipeIn_valid & isSwInstrPrefetch；io_swInstrPrefetch_bits_vaddr = io_pipeIn_bits_vaddr。注意 prefetchTrainHint 受 ~kill 门控，swInstrPrefetch_valid 不被 kill 门控。
    oracle: |-
      独立布尔模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-PREF（inferred，entrance/accessType 编码映射待确认）；不读取 DUT 内部。
    completion: |-
      覆盖 entrance[6:5]、instrType[2]、pftType[1:0] 全组合及 kill 门控差异；逐拍比较三组输出；编码可达性转 SC-LEGAL-DOMAIN；有限窗口后无残留。
    status: active
  - id: SC-PIPEOUT-PASS
    requirement: S1-PIPEOUT-PASS
    stimulus: |-
      连续有效拍送入可区分的 pipeIn 字段取值（全 0、全 1、交替模式），并在有效拍间插入 io_pipeIn_valid=0 空拍及一个 kill=1 拍；每拍记录边沿前 pipeIn 字段。
    expected: |-
      在 pipeIn.valid=1 的时钟沿后，io_pipeOut_bits_entrance、accessType_*、uop 子集（isRVC/ftqPtr/ftqOffset/fuOpType/rfWen/fpWen/vecWen/v0Wen/pdest/robIdx/storeSetHit/waitSqIdx/loadWaitBit/loadWaitStrict/lqIdx/sqIdx）、vaddr/size/mask/align/unalignHead、replayQueueIdx/uncacheReplay/ncReplay 逐字段等于边沿前 pipeIn 对应值；空拍保持旧值；kill=1 有效拍仍写入。计算字段（exceptionVec 生成位/trigger/paddr/fullva/gpaddr/pbmt/tlbAccessResult/flags）由各自场景比较。
    oracle: |-
      由 design spec #S1-PIPEOUT-PASS（inferred）定义的对边沿前 pipeIn 输入的逐字段透传比较；不读取 DUT 内部。
    completion: |-
      覆盖全部已导出透传字段的不同取值、空拍保持与 kill 拍仍写；首次有效写前不比较 payload；逐拍比较并在有限窗口内确认无额外更新。
    status: active
  - id: SC-REG
    requirement: S1-REG
    stimulus: |-
      连续驱动有效拍/空拍/kill 拍序列及不同 io_tlbResp_* 字段组合；每拍记录边沿前 io_pipeIn_valid、kill 条件与输入字段，并在时钟沿后采样 io_pipeOut_valid 与 io_pipeOut_bits_*。
    expected: |-
      io_pipeOut_valid <= ~kill & io_pipeIn_valid（复位外）；pipeOutBits 仅在 io_pipeIn_valid=1 的沿写入（即使 kill=1 也写），io_pipeIn_valid=0 空拍保持旧值；payload 无复位；首次有效写前不比较未定义 payload；pipeOutValid 采边沿前 kill 与输入。
    oracle: |-
      独立寄存器时序模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-REG（inferred）；不读取 DUT 内部寄存器。
    completion: |-
      覆盖 valid-idle-kill 序列与空拍保持、kill 拍写入；逐拍比较 pipeOutValid 与 payload 写入条件；确认首次有效写前不比较；有限窗口后无残留 valid。
    status: active
  - id: SC-PERF
    requirement: S1-PERF
    stimulus: |-
      构造 io_pipeIn_valid 与 io_tlbResp_bits_miss/io_tlbResp_valid 连续序列，覆盖 io_pipeIn_valid=0 且 miss=1、io_tlbResp_valid=0 且 miss=1、valid=1 且 miss=0/1 等模式；每拍采样 io_perf_0_value 与 io_perf_1_value（6 位）。
    expected: |-
      io_perf_0_value = {5'h0, Reg2(io_pipeIn_valid)}；io_perf_1_value = {5'h0, Reg2(io_pipeIn_valid & io_tlbResp_bits_miss)}（直接用 miss 位，不经 tlbResp.valid 门控，不用 tlbMiss）；bits[5:1] 恒 0；输出相对输入延迟两拍，空拍移入 0 而非保持旧值。
    oracle: |-
      独立两拍移位模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-PERF（inferred）；在首次两拍已知输入更新前不比较未定义值；不读取 DUT 内部。
    completion: |-
      覆盖 valid/miss 模式及 valid=0&miss=1 区分样本；逐拍比较 perf_0/perf_1 与 bits[5:1]=0，确认两拍延迟与移位清零；6 位计数语义转 SC-PERF-WIDTH。
    status: active
  - id: SC-PERF-WIDTH
    requirement: S1-PERF
    stimulus: |-
      尝试观察 6 位 perf 累计计数语义（source 定义 generatePerfEvent）。
    expected: |-
      无独立确认预期：生成 RTL 仅 bit0 为两拍脉冲、bits[5:1] 恒 0，是否应为 6 位计数未确认。
    oracle: |-
      无独立依据（OBS-PERF，generatePerfEvent 定义不在工作区）。
    completion: |-
      关闭条件：父层/性能提供 generatePerfEvent 与消费者合同，确认位宽与累计语义后补比较；承接方：父层/性能；关闭前只能验证两拍脉冲，不能宣称 6 位计数正确。
    status: deferred
    reason: |-
      OBS-PERF 6 位计数语义未确认，缺少独立依据。
  - id: SC-RESET
    requirement: S1-RESET
    stimulus: |-
      在时钟运行且存在已写入 payload/在途 valid 状态时拉高 reset（包括在时钟沿之间异步拉高）并保持后释放，随后送入首次有效输入与多拍空拍/有效拍；每拍采样 io_pipeOut_valid、组合输出（io_tlbReqKill/io_dcacheKill/io_sqForwardKill/io_sbufferForwardKill/io_uncacheForwardKill/io_dataPathMeta_valid/io_unalignTail_valid）及首次有效写后的 io_pipeOut_bits_*。
    expected: |-
      reset 异步立即清 redirectNext_valid、redirectNextNext_valid、pipeOutValid 为 0；pipeOutBits、redirect bits、perf 寄存器不被 reset 改变（已写入 payload 保持不变）；reset 期间组合输出仍按当前输入与清零后的 valid 寄存器计算；释放后按正常时钟沿更新。首次有效写前不比未定义 payload/perf。
    oracle: |-
      独立复位时序模型，来源 ut_project/docs/spec/design/LoadUnitS1.md#S1-RESET（inferred）；固定环境寄存器初始化语义，只比较已定义写历史后的 payload；不读取 DUT 内部寄存器。
    completion: |-
      覆盖异步置起、保持、释放、释放后空拍与首次有效写；逐拍比较 pipeOutValid 与组合输出；核对已写 payload 在复位期间保持；有限窗口后无残留 valid。
    status: active
  - id: SC-LEGAL-DOMAIN
    requirement: S1-LEGAL
    stimulus: |-
      构造源码断言允许/约束的合法组合（pipeIn.valid & ~noQuery => tlbResp.valid；pipeIn.valid & uncacheReplay & ~kill => uncacheBypassResp.valid）以及单列的未知/非法探针（未知编码、非法链、ring 边界、非法断言组合）。
    expected: |-
      无独立确认预期：合法域合同、两条源码断言是否强制、未知编码/producer 可达性均未由设计负责人确认；生成 RTL 无断言，不能自动检测违反。
    oracle: |-
      无独立依据（S1-LEGAL open；源码断言在生成 RTL 未保留，见 design spec 冲突第 8 项与 next_action）。
    completion: |-
      关闭条件：父层/S0/StoreUnit/CSR 确认合法输入合同、两条断言强制性与生产可达域限制后再补合法域边界比较；承接方：父层/S0/StoreUnit/CSR；非法探针不得作为正常功能反例或通过证据。
    status: deferred
    reason: |-
      S1-LEGAL 合法输入合同与断言强制性未确认，缺少独立依据。
  - id: SC-LEGAL-READY
    requirement: S1-LEGAL
    stimulus: |-
      尝试施加 pipeIn/pipeOut/tlbResp ready 反压、外部 io.kill 及 mshr/tld forward kill 观察。
    expected: |-
      超出本层生成端口范围：无 ready、io.kill、mshr/tld forward kill 端口；本层每拍推进，无反压状态与外部 kill 响应可观察。
    oracle: |-
      无独立依据（OBS-READY, OBS-KILL-IN, OBS-FWDKILL）；按父层固定 ready=1 的推断假设解释，但不作为本层已验证行为。
    completion: |-
      移交父层/S0/S2 以合同方式定义反压与外部 kill 行为；本层不虚构 ready 完成义务；该范围保持未证明。
    status: out-of-domain
    reason: |-
      生成顶层无 ready/io.kill/mshr/tld forward kill 端口（OBS-READY/OBS-KILL-IN/OBS-FWDKILL），反压/停顿与外部 kill 属父层合同范围，本层不虚构完成义务。
```

## 基础事务 API 最小合法事务与独立判据（9-basic_api_implementation）

本小节记录 `ut_project/transactions.py` 与 `ut_project/model.py` 为后续基础 API 测试（12-basic_api_functional_test）确定的最小合法事务、准入校验与独立判据。全部判据仍为候选（inferred）来源，不升级为 confirmed，也不在本阶段声明任何功能场景 PASS。

### 事务边界与生命周期区分

- 事务由 `CycleRequest` 组合全部生产者通道（pipeIn、redirect、specialMode/lqHeadPtr、tlbResp、uncacheBypassResp、unalignTail_ready、两槽 staNukeQueryReq、两槽 staS2HeadNukeQueryReq、csrTrigger 四槽配置），字段名与位宽从 `env/bundle.py` 的真实端口表派生；未知字段、缺失字段、非整数与越界值分别报错，不默认补零。
- `offer()` 只接受 `pipeIn.valid=1` 的请求发射；`cycle()` 可发射含空拍的合法周期；`drain()` 发射显式空拍。测试不直接写物理引脚，也不在 Execution 外额外 Step。
- 生命周期明确区分：`offered`（当拍发射 `pipeIn.valid=1`）、`cancelled`（offered 且独立 kill 模型判定被取消）、`accepted`（offered 且未取消）、`response`（边沿后 `io_pipeOut_valid` 与 `io_pipeOut_bits_*` 快照解码）、`completed`（accepted 且响应有效并经 checker 比较）、`finish()`（结清义务账本，不自动补响应或复位）。

### 最小合法事务（`CycleRequest.minimal_legal`）

- pipeIn：`valid=1`、`noQuery=1`、`unalignHead=0`、`uncacheReplay=0`、`ncReplay=0`、`accessType_instrType=0`、`accessType_pftType=0`、`entrance=0`；其余透传字段显式取值。
- 其余通道显式空闲：redirect 全 0、specialMode=0、uncacheBypassResp.valid=0、unalignTail_ready=0、CSR trigger 四槽关闭、nuke 查询槽 valid=0；tlbResp 可携带 fullva/gpaddr_0/excp_0_*/isForVSnonLeafPTE 透传字段，但 `miss=0`。
- 合法域校验（候选 inferred）：API 在驱动前拒绝 `pipeIn.valid=1 & noQuery=0 & tlbResp.valid=0` 与 `pipeIn.valid=1 & uncacheReplay=1 & ~kill & uncacheBypassResp.valid=0` 两个源码断言冲突；后者使用独立 redirect 流水/kill 模型判定 kill。非法请求被拒绝时不推进时钟或改变 DUT 状态。
- 未确认的 producer 编码（entrance/accessType/fuOpType 非标准组合、prf/vector unit-stride 等）不在最小事务中声称可达，SC-LEGAL-DOMAIN 与 SC-LEGAL-READY 保持原 gap/out-of-domain 处置。

### 独立判据（`model.py`）

- `expected_minimal_noquery(request)` 仅从公开输入与候选规格公式计算固定预期，不读取 DUT 内部或实际输出：kill=0；tlbHit=0（noQuery）、tlbMiss=0（miss=0）、tlbException=0；paddr=pipeIn.paddr 且 tlbPAddr/dcachePAddr/三路 forward paddr/pipeOut.paddr 一致；tlbAccessResult=1；pbmt=0（OBS-PBMT 常量假设）；uop_trigger=4'hF；exceptionVec_13/5/21/3=0；fullva=tlbResp.fullva、gpaddr=tlbResp.gpaddr_0、tlbException_* 与 isForVSnonLeafPTE 取 tlbResp 对应输入；dataPathMeta 与各 kill 按 S1-META/S1-KILLPATH 公式；pipeOut 透传字段逐字段等于 pipeIn 对应输入（S1-PIPEOUT-PASS）。
- `expected_idle_cycle()` 给出 `pipeIn.valid=0` 空拍的独立控制预期：pipeOutValid=0、各下游 kill=1、dataPathMeta_valid=0、tail/prefetch/swInstrPrefetch valid=0；payload 保持旧值，不在空拍预期中重比。
- 不在最小判据范围：perf 两拍移位（首次两拍已知输入前不比较，见 SC-PERF/SC-PERF-WIDTH）、unalignTail 有效载荷位（unalignHead=0）、以及 bp/specialMode/nuke/swPrefetch 等 open 冲突项。
- 最小判据仅作为后续基础 API 测试的候选独立预期（basis=inferred）；它不替代各 active 场景的完整比较，也不把未执行场景标为 PASS。

## 不变量与禁止副作用

- pipeIn.valid=0 时 kill=1，dcache/sq/sbuffer/uncache kill 均为 1、dataPathMeta_valid=0，下一拍 pipeOutValid=0；payload 寄存器保持旧值（首次有效写前不比较）。
- pipeIn.valid=1 且 kill=1 时 pipeOutValid=0，但 payload 仍在该沿写入；不得把 kill 误解为禁止 payload 更新。
- unalignTail.valid = pipeIn.valid & unalignHead，不受 kill 门控；paddr 选择与 tail paddr 透传不受 tlbResp.valid 影响。
- perf_0/perf_1 为两拍移位脉冲，空拍移入 0，不保持旧值；bits[5:1] 恒 0。
- 每个 active 场景在有限窗口内比较所有采样拍，窗口末尾至少 drain 2 拍，核对无未观测的额外 kill/valid 脉冲、无未结清在途拍；不以单一命中信号或退出码代替逐拍比较。

## 覆盖目标与一致性约定

- 功能覆盖目标：后续在 coverage 中实现声明式 covergroup/bin，由本规格的场景/结果域推导，目标 100%；原生行/分支/翻转覆盖按 guide_doc/ut_coverage.md 默认目标（行 90%、分支 90%、翻转 90%）执行，零点逐项给出 justified/optional/gap 依据。不得通过删 bin、降低 goal、缩小交叉或扩大排除取得绿色结果。
- 测试与覆盖实现须维护来源映射、类别 × 结果域矩阵与场景 ID 的一致性自检：检查每条 requirement 有场景或范围处置、场景 ID 唯一、behavior_matrix 引用的场景存在、active/deferred/out-of-domain 与 planned/gap/na/out-of-domain 状态合法且非 planned 有 reason。自检通过只证明账目一致，不替代真实 DUT 运行、独立 oracle 比较或完成义务。

## 退出与残余

- 本阶段只完成验证规格细化，未执行任何 DUT 运行，不填写 pass/fail，不声称任何行为已验证。
- open requirements：S1-BP、S1-SPECIAL、S1-TLBREQKILL、S1-NUKE-CAUSE、S1-NUKE-FAST、S1-LEGAL 继承设计规格 open 状态，确认并补测前不计入通过范围；对应场景均保持 deferred/out-of-domain。
- 观察缺口保持未证明：OBS-EXCVEC、OBS-TAIL-META、OBS-KILL-IN、OBS-READY、OBS-FWDKILL、OBS-DEBUG、OBS-VEC、OBS-TRACERTL、OBS-PERF、OBS-PBMT、OBS-S2NUKE-MT，各自在 deferred 场景或行为矩阵中写明关闭条件与承接方，不按端口现状写成不适用或通过。
- 未分类来源与资料缺失：design__load-s1.md#11 指向的 contracts/load-trigger.md 未提供；无独立输入文档导致全部 requirements 保持 inferred/open；待用户/设计负责人提供权威合同与基线后再升级 basis 并复核本规格。
