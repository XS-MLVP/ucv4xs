
# NewPipelineConnectPipe_6 line_map

```yaml
kind: line_map
dut: "NewPipelineConnectPipe_6"
sources:
- path: NewPipelineConnectPipe_6/README.md
  lines:
  - start: 1
    end: 4
    checkpoint: IGNORE
    reason: 版本和验证交付目标，无事务级规则
- path: NewPipelineConnectPipe_6/design.md
  lines:
  - start: 1
    end: 19
    checkpoint: IGNORE
    reason: 草稿空栏和编写提示，未定义行为
  - start: 20
    end: 30
    checkpoint: IGNORE
    reason: 旧基线切点和身份，不能确定本版本握手
- path: NewPipelineConnectPipe_6/verification.md
  lines:
  - start: 1
    end: 16
    checkpoint: IGNORE
    reason: 未填写的场景表头及空栏
  - start: 17
    end: 21
    checkpoint: IGNORE
    reason: 历史接入状态及父级分工，无输出判据
- path: NewPipelineConnectPipe_6/chisel.md
  lines:
  - start: 1
    end: 22
    checkpoint: IGNORE
    reason: 意图声明、许可、导入，无端口时序
  - start: 24
    end: 27
    checkpoint: CK-LOAD
  - start: 28
    end: 28
    checkpoint: CK-POP
  - start: 29
    end: 29
    checkpoint: CK-FLUSH
  - start: 30
    end: 34
    checkpoint: CK-OVER
  - start: 36
    end: 39
    checkpoint: CK-LOAD
  - start: 40
    end: 40
    checkpoint: CK-POP
  - start: 41
    end: 41
    checkpoint: CK-FLUSH
  - start: 42
    end: 43
    checkpoint: CK-OVER
  - start: 44
    end: 44
    checkpoint: CK-RESET
  - start: 46
    end: 46
    checkpoint: CK-OVER
  - start: 47
    end: 47
    checkpoint: CK-HOLD
  - start: 49
    end: 49
    checkpoint: CK-POP
  - start: 50
    end: 50
    checkpoint: CK-SWAP
  - start: 51
    end: 51
    checkpoint: CK-FLUSH
  - start: 53
    end: 57
    checkpoint: CK-LOAD
  - start: 59
    end: 61
    checkpoint: CK-LOAD
  - start: 62
    end: 62
    checkpoint: CK-POP
  - start: 63
    end: 63
    checkpoint: CK-FLUSH
  - start: 64
    end: 66
    checkpoint: CK-OVER
  - start: 67
    end: 70
    checkpoint: CK-LOAD
  - start: 71
    end: 71
    checkpoint: CK-POP
  - start: 72
    end: 72
    checkpoint: CK-FLUSH
  - start: 73
    end: 75
    checkpoint: CK-OVER
  - start: 76
    end: 84
    checkpoint: IGNORE
    reason: 无实例分支和返回语法，不是本次具名模块
```

chisel.md 第33行汇合载荷、消费、冲刷与年龄许可。46–47行同时涉及 CK-OVER、CK-LOAD 与 CK-HOLD。49–51行按 CK-POP、CK-SWAP、CK-FLUSH 分别检查单独消费、连续接收与取消优先级。53–54行输出同时供所有检查点观察。通用连接不能确认裁剪后许可。
