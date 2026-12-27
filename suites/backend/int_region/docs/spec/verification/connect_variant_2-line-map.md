
# NewPipelineConnectPipe_2 line_map

```yaml
kind: line_map
dut: "NewPipelineConnectPipe_2"
sources:
- path: NewPipelineConnectPipe_2/README.md
  lines:
  - start: 1
    end: 4
    checkpoint: IGNORE
    reason: 基线与任务范围，无数据路径规则
- path: NewPipelineConnectPipe_2/chisel.md
  lines:
  - start: 1
    end: 23
    checkpoint: IGNORE
    reason: 版权、版本和导入，无时序承诺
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
    end: 39
    checkpoint: CK-SWAP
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
  - start: 45
    end: 46
    checkpoint: CK-OVER
  - start: 47
    end: 47
    checkpoint: CK-HOLD
  - start: 48
    end: 49
    checkpoint: CK-POP
  - start: 50
    end: 50
    checkpoint: CK-SWAP
  - start: 51
    end: 51
    checkpoint: CK-FLUSH
  - start: 52
    end: 54
    checkpoint: CK-LOAD
  - start: 55
    end: 84
    checkpoint: IGNORE
    reason: 通用构造与接线选择，父级实例绑定未提供
- path: NewPipelineConnectPipe_2/design.md
  lines:
  - start: 1
    end: 30
    checkpoint: IGNORE
    reason: 空白草稿及旧版实例定位，无现版协议
- path: NewPipelineConnectPipe_2/verification.md
  lines:
  - start: 1
    end: 21
    checkpoint: IGNORE
    reason: 历史验证状态及职责分工，无信号约束
```

## 并发语义

chisel.md 第33行同时接入消费、提交和冲刷，分别关联 CK-POP、CK-LOAD、CK-FLUSH。46行许可影响 CK-OVER 与 CK-LOAD，47行同时检查写入及保持，49至51行组合优先级见 CK-SWAP 和 CK-FLUSH。70至75行是通用接线，未证明本版父级许可。
