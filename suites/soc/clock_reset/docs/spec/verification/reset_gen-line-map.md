
# ResetGen line_map

```yaml
kind: line_map
dut: "ResetGen"
sources:
- path: ResetGen/README.md
  lines:
  - start: 1
    end: 4
    reason: 任务基线和验证交付方法，无引脚行为约束
    checkpoint: IGNORE
- path: ResetGen/design.md
  lines:
  - start: 1
    end: 19
    reason: 草稿标题及空白职责、接口、时序和确认提示，未定义具体规则
    checkpoint: IGNORE
  - start: 20
    end: 30
    reason: 旧版实例身份与切点，明确未确认接口和行为，不能迁移时序
    checkpoint: IGNORE
- path: ResetGen/verification.md
  lines:
  - start: 1
    end: 16
    reason: 草稿模板和空场景表，未提供预期
    checkpoint: IGNORE
  - start: 17
    end: 21
    reason: 接入历史与父级协作分工，无本版信号承诺
    checkpoint: IGNORE
```
