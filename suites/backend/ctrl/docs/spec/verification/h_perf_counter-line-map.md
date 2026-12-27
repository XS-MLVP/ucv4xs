
# HPerfCounter line_map

```yaml
kind: line_map
dut: "HPerfCounter"
sources:
- path: HPerfCounter/README.md
  lines:
  - start: 1
    end: 4
    checkpoint: IGNORE
    reason: 指定对象和版本，要求先评审再建环境、对照和覆盖，属于验证流程与验收要求，没有输出规则
- path: HPerfCounter/design.md
  lines:
  - start: 1
    end: 30
    checkpoint: IGNORE
    reason: 前19行仅为待填模板，后续记录旧版实例切点与源位置，明确未确认合法域和行为
- path: HPerfCounter/verification.md
  lines:
  - start: 1
    end: 21
    checkpoint: IGNORE
    reason: 空场景表与历史接入状态，仅规定父子分工和变体管理，无操作码或时序定义
```
