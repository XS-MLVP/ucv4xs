
# ICacheCtrlBuffer 来源逐行映射

## 关联与残余

本次对启动草稿 ICacheCtrlBuffer/design__icache_ctrl_buffer.md（30 行）与 ICacheCtrlBuffer/verification__icache_ctrl_buffer.md（21 行）的非空物理行逐行归类。两份文档均为带 TODO 的启动草稿，只确认设计身份、来源、切点与当前验证状态，不包含独立行为合同；映射到 IGNORE 的行不产生行为覆盖信用，也不改变 O-1～O-6 的 open 状态。行号按当前工作区实际内容核对，空行不列入。

```yaml
kind: line_map
dut: ICacheCtrlBuffer
sources:
  - path: ICacheCtrlBuffer/design__icache_ctrl_buffer.md
    lines:
      - start: 1
        end: 1
        checkpoint: IGNORE
        reason: "文档标题，不含 DUT 行为或接口约束"
      - start: 3
        end: 3
        checkpoint: IGNORE
        reason: "草稿状态与基线说明，不含可验证行为"
      - start: 5
        end: 5
        checkpoint: IGNORE
        reason: "章节标题；其下职责内容为 TODO，无具体行为"
      - start: 7
        end: 7
        checkpoint: IGNORE
        reason: "TODO 占位，未给出职责或上下游行为"
      - start: 9
        end: 9
        checkpoint: IGNORE
        reason: "章节标题；其下接口与合法输入内容为 TODO"
      - start: 11
        end: 11
        checkpoint: IGNORE
        reason: "TODO 占位，未给出接口、配置或合法输入约束"
      - start: 13
        end: 13
        checkpoint: IGNORE
        reason: "章节标题，无独立行为条款"
      - start: 15
        end: 15
        checkpoint: IGNORE
        reason: "模板填写说明（要求分配稳定 ID 并记录 reset/redirect/异常及不变量），未给出本 DUT 具体行为；复位合同仍为 open 并见 C-RESET"
      - start: 17
        end: 17
        checkpoint: IGNORE
        reason: "章节标题，无独立行为条款"
      - start: 19
        end: 19
        checkpoint: IGNORE
        reason: "TODO 占位，待补规格来源与 review 结论，不含可验证行为"
      - start: 20
        end: 20
        checkpoint: IGNORE
        reason: "切分与硬件绑定章节标题"
      - start: 22
        end: 22
        checkpoint: IGNORE
        reason: "确认逻辑身份与生成 top，属于身份信息而非行为检查点"
      - start: 24
        end: 24
        checkpoint: IGNORE
        reason: "源码位置说明，不含可观察行为"
      - start: 26
        end: 26
        checkpoint: IGNORE
        reason: "实例样本路径，属于身份信息"
      - start: 28
        end: 28
        checkpoint: IGNORE
        reason: "绑定样本与配置版本说明，属于版本基线（O-5），非行为条款"
      - start: 30
        end: 30
        checkpoint: IGNORE
        reason: "说明当前仅确认设计身份、来源与切点且独立行为合同待评审，对应 O-1～O-4，不产生具体行为检查点"
  - path: ICacheCtrlBuffer/verification__icache_ctrl_buffer.md
    lines:
      - start: 1
        end: 1
        checkpoint: IGNORE
        reason: "文档标题，不含 DUT 行为或接口约束"
      - start: 3
        end: 3
        checkpoint: IGNORE
        reason: "草稿状态说明，不含可验证行为"
      - start: 5
        end: 5
        checkpoint: IGNORE
        reason: "章节标题；其下范围与假设为 TODO"
      - start: 7
        end: 7
        checkpoint: IGNORE
        reason: "TODO 占位，未给出范围或假设"
      - start: 9
        end: 9
        checkpoint: IGNORE
        reason: "要求到验证项章节标题，无独立行为条款"
      - start: 11
        end: 11
        checkpoint: IGNORE
        reason: "空表格模板表头，未填写具体设计要求、场景或判据"
      - start: 12
        end: 12
        checkpoint: IGNORE
        reason: "Markdown 表格分隔行，无内容"
      - start: 14
        end: 14
        checkpoint: IGNORE
        reason: "完成条件与缺口章节标题；其下内容为 TODO"
      - start: 16
        end: 16
        checkpoint: IGNORE
        reason: "TODO 占位，未给出完成条件或缺口"
      - start: 17
        end: 17
        checkpoint: IGNORE
        reason: "接入状态章节标题"
      - start: 19
        end: 19
        checkpoint: IGNORE
        reason: "当前验证状态说明（显式失败骨架、尚未实现环境/激励/oracle/checker/覆盖），不含具体行为要求"
      - start: 21
        end: 21
        checkpoint: IGNORE
        reason: "责任边界与验证状态说明（跨接口协作由父级承接、未执行构建与回归保持未验证）；不直接给出可观察行为，内部 A/D 独立检查见 C-INDEPENDENCE"
```
