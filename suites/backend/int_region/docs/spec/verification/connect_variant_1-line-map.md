
# NewPipelineConnectPipe_1 line_map

```yaml
kind: line_map
dut: "NewPipelineConnectPipe_1"
sources:
- path: NewPipelineConnectPipe_1/README.md
  lines:
  - start: 1
    end: 4
    checkpoint: IGNORE
    reason: 任务基线与验证交付要求，无硬件转换规则
- path: NewPipelineConnectPipe_1/chisel.md
  lines:
  - start: 1
    end: 22
    checkpoint: IGNORE
    reason: 设计意图免责声明、许可、包和导入声明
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
    checkpoint: CK-SWAP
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
    checkpoint: CK-SWAP
  - start: 44
    end: 44
    checkpoint: CK-RESET
  - start: 46
    end: 46
    checkpoint: CK-SWAP
  - start: 47
    end: 47
    checkpoint: CK-LOAD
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
    checkpoint: CK-HOLD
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
    checkpoint: CK-SWAP
  - start: 76
    end: 84
    checkpoint: IGNORE
    reason: 未命名内联分支与结束符，不属当前具名顶层
- path: NewPipelineConnectPipe_1/design.md
  lines:
  - start: 1
    end: 19
    checkpoint: IGNORE
    reason: 待填模板与编写提示，无确定行为
  - start: 20
    end: 30
    checkpoint: IGNORE
    reason: 旧基线切点元数据，未确认本版协议
- path: NewPipelineConnectPipe_1/verification.md
  lines:
  - start: 1
    end: 16
    checkpoint: IGNORE
    reason: 空白场景表与待填章节
  - start: 17
    end: 21
    checkpoint: IGNORE
    reason: 历史接入状态和父级分工，未定义信号时序
```

chisel.md 第 33 行汇合全部接口。46 行同时影响空槽装载和换入许可，47 行包含写入及未写保持，49–51 行联合限定消费、替换和冲刷优先级，53–54 行是全部六项共用观察面。ready 和年龄路径仍需父级连接证明。
