
# 来源审查

chisel.md 第33行及末段连接同时涉及消费、取消、保持和装入。46行的 ready 和年龄许可需父级确认。47、53–54行同时约束装入数据与保持。49–51行共同规定替换及取消顺序。通用 apply 两条路径仅核对本实例适配。

```yaml
kind: line_map
dut: NewPipelineConnectPipe
sources:
  - {"path":"NewPipelineConnectPipe/README.md","lines":[{"start":1,"end":4,"checkpoint":"IGNORE","reason":"任务版本与流程目标，无信号行为约束"}]}
  - {"path":"NewPipelineConnectPipe/chisel.md","lines":[{"start":1,"end":23,"checkpoint":"IGNORE","reason":"意图说明、许可及包导入，无事件定义"},{"start":24,"end":39,"checkpoint":"CK-LOAD"},{"start":40,"end":40,"checkpoint":"CK-POP"},{"start":41,"end":41,"checkpoint":"CK-KILL"},{"start":42,"end":43,"checkpoint":"CK-LOAD"},{"start":44,"end":44,"checkpoint":"CK-KILL"},{"start":45,"end":46,"checkpoint":"CK-LOAD"},{"start":47,"end":48,"checkpoint":"CK-HOLD"},{"start":49,"end":49,"checkpoint":"CK-POP"},{"start":50,"end":50,"checkpoint":"CK-LOAD"},{"start":51,"end":52,"checkpoint":"CK-KILL"},{"start":53,"end":57,"checkpoint":"CK-HOLD"},{"start":58,"end":84,"checkpoint":"CK-LOAD"}]}
  - {"path":"NewPipelineConnectPipe/design.md","lines":[{"start":1,"end":30,"checkpoint":"IGNORE","reason":"空白合同模板与异版实例身份，缺当前功能约束"}]}
  - {"path":"NewPipelineConnectPipe/verification.md","lines":[{"start":1,"end":21,"checkpoint":"IGNORE","reason":"验证模板和历史接入状态，无新增端口承诺"}]}
```
