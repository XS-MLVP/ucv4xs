
# 来源审阅

README 第三行的职责评审、事务设施、正反对照与覆盖属于验证任务。三份资料均未规定端口结果，三个检查点只能追溯到设计规格中的 RTL 行号。

```yaml
kind: line_map
dut: MbistIntfFrontend
sources:
  - path: MbistIntfFrontend/README.md
    lines:
      - start: 1
        end: 4
        checkpoint: IGNORE
        reason: 指定基线与验证交付流程，无硬件字段承诺
  - path: MbistIntfFrontend/design.md
    lines:
      - start: 1
        end: 30
        checkpoint: IGNORE
        reason: 合同章节空缺，旧版实例仅定位，未确认本版行为
  - path: MbistIntfFrontend/verification.md
    lines:
      - start: 1
        end: 21
        checkpoint: IGNORE
        reason: 空场景表与历史接入状态仅界定验证责任和证据范围
```
