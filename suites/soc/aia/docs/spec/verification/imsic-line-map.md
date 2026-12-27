
# IMSIC line_map

```yaml
kind: line_map
dut: "IMSIC"
sources:
- path: IMSIC/README.md
  lines:
  - start: 1
    end: 2
    checkpoint: IGNORE
    reason: 标识 DUT 及目标配置
  - start: 3
    end: 4
    checkpoint: IGNORE
    reason: 规定工程交付和验收过程，无接口判据
- path: IMSIC/design.md
  lines:
  - start: 1
    end: 3
    checkpoint: IGNORE
    reason: 文档标题及草稿版本
  - start: 5
    end: 11
    checkpoint: IGNORE
    reason: 尚待填写职责、协议及合法域
  - start: 13
    end: 19
    checkpoint: IGNORE
    reason: 撰写规格的要求和待确认事项，无复位值或并发优先规则
  - start: 20
    end: 28
    checkpoint: IGNORE
    reason: 历史版本的命名、源码和实例样本
  - start: 30
    end: 30
    checkpoint: IGNORE
    reason: 说明历史证据只确认切点
- path: IMSIC/verification.md
  lines:
  - start: 1
    end: 7
    checkpoint: IGNORE
    reason: 草稿及空白范围章节
  - start: 9
    end: 12
    checkpoint: IGNORE
    reason: 追溯表头，没有数据行
  - start: 14
    end: 19
    checkpoint: IGNORE
    reason: 既有工程接入状态及待填缺口
  - start: 21
    end: 21
    checkpoint: IGNORE
    reason: 层级职责与回归管理要求，无可计算的行为预期
```
