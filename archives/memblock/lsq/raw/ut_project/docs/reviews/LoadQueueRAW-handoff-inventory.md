
# LoadQueueRAW handoff_inventory

```yaml
kind: handoff_inventory
dut: "LoadQueueRAW"
items:
- id: confirmed-requirements
  state: external
  source: ut_project/docs/spec/design/LoadQueueRAW.md
  observation: 启动时 documents={}、document_mode=derive，未提供独立权威输入；全部 15 条要求保持 inferred/open，12 条计入 unconfirmed_requirements，expected
    仅来自输入历史与推断候选规则。
  owner: 芯片设计/上游接口规格负责人
  missing_input: 带版本的 producer/consumer 接口合同、参数合同、复位与暖机、redirect/revoke/paddr/容量回收吞吐语义及合法输入域定义。
  impact: 无法将 inferred/open 要求升为 confirmed，不能给出硬件通过结论；自动摘要状态保持 INCOMPLETE。
- id: scenario-boundaries-open
  state: external
  source: ut_project/docs/spec/verification/LoadQueueRAW.md
  observation: S-RESET-INFLIGHT 保持 deferred/open，S-REVOKE-ILLEGAL 保持 out-of-domain；复位生效沿/保持/暖机与在途终态、输出窗口 redirect 过滤、revoke
    旧快照盲区、pipeline 精确相位均缺少独立合同。
  owner: 上游 LoadQueueReplay/LoadUnit 与系统规格负责人
  missing_input: 合法撤销产生规则、在途复位终态合同、输出拍 redirect 与 needFlush 时序合同、pipeline 相位与导出字段定义。
  impact: 上述场景不能转为 active 验证，相关残余保持 open/gap，不因覆盖达标或工作流推进而视为通过。
- id: static-candidates-unconfirmed
  state: external
  source: ut_project/docs/reviews/LoadQueueRAW-static-review.md
  observation: S-REDIRECT-OUTPUT、S-REVOKE-INFLIGHT、S-PADDR-ALIAS、S-PERF-RESET、S-FREELIST-RECOVERY 保持 unconfirmed；S-SQPTR-COMPARE
    在现有编码与反证范围内 ruled-out。
  owner: 芯片设计/上游接口规格负责人
  missing_input: 各候选对应的独立合同（输出拍 redirect、合法 revoke 时序、partial paddr 合法域与 alias 消费者、reset 保持与 perf 暖机、容量回收吞吐）。
  impact: 没有足够依据把这些静态候选分类为 rtl；须先取得合同并补真实波形证据。
- id: waveform-trace-unavailable
  state: stalled
  source: ut_project/docs/reviews/LoadQueueRAW-static-review.md
  observation: 所有真实 DUT 节点运行记录 Native DUT produced no waveform; check trace build and registration before simulation，WaveInfo
    返回 UT_WAVEFORM_INVALID 且 catalog 为空；无同轮原始波形可引用。
  next_action: 修复 trace/波形构建与注册后，对静态候选与失败节点定向复跑并调用 WaveInfo 采集真实窗口；当前无失败节点，不建 CASE 目录。
  impact: 无法提供波形时刻与信号取值证据，阻塞 rtl 根因确认与 waveform_evidence。
- id: report-and-coverage-reconciliation
  state: done
  source: ut_project/docs/README.md
  observation: 已调用 UTProject(action=summary) 刷新 README 与 delivery-summary.json；当前签名全量无失败节点（含设施自检），无 open 报告或 CASE 目录需对账；功能覆盖与原生
    line/branch/toggle 审阅由阶段证据和 audit(line_coverage) 复核且无阻塞 gap。
  result: 交付摘要与机器数据已在当前回执上生成；覆盖审阅通过，未将任何原始判定改为 PASS，交付结论保留 INCOMPLETE。
scope_review: 已核对当前签名全量的用例结果、缺陷报告对账（0 个失败节点，无 open CASE）、功能与原生覆盖审阅及设施首错；交付状态 INCOMPLETE 来自独立需求与未决合同缺口，不代表硬件通过。
run: results/20261226T013036Z-c7621bd9
schema_version: 2
```
