
# perfEventsModule line_map

Chisel 56 行的许可对应 CK-HOLD，编码过滤对应 CK-OP，其他更新源在本切点无独立输入。21 至 24 行的掩码读由 CK-MASK 检查，原始 regOut 未导出，无法确认内部未掩码值。26 行仅说明条件初始化，具体清零值仍待确认。

```yaml
kind: line_map
dut: "perfEventsModule"
sources:
- path: perfEventsModule/README.md
  lines:
  - start: 1
    end: 4
    checkpoint: IGNORE
    reason: 基线及任务流程说明
- path: perfEventsModule/chisel.md
  lines:
  - start: 1
    end: 16
    checkpoint: IGNORE
    reason: 包导入和泛型模块命名
  - start: 17
    end: 20
    checkpoint: CK-DATA
  - start: 21
    end: 24
    checkpoint: CK-MASK
  - start: 25
    end: 26
    checkpoint: CK-RESET
  - start: 27
    end: 33
    checkpoint: CK-DATA
  - start: 34
    end: 37
    checkpoint: CK-OP
  - start: 38
    end: 45
    checkpoint: CK-DATA
  - start: 46
    end: 51
    checkpoint: CK-MASK
  - start: 52
    end: 61
    checkpoint: CK-OP
  - start: 62
    end: 77
    checkpoint: CK-HOLD
  - start: 78
    end: 89
    checkpoint: IGNORE
    reason: 调试字段与地址元数据不参与端口更新
  - start: 90
    end: 100
    checkpoint: CK-DATA
  - start: 101
    end: 109
    checkpoint: IGNORE
    reason: 独立中断束及围栏
- path: perfEventsModule/design.md
  lines:
  - start: 1
    end: 30
    checkpoint: IGNORE
    reason: 空白合同和旧版实例定位记录
- path: perfEventsModule/verification.md
  lines:
  - start: 1
    end: 21
    checkpoint: IGNORE
    reason: 历史接入状态和验证模板
```
