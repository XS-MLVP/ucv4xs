
# 来源复核

chisel.md 第33行同时接入数据传递 CK-LOAD、消费 CK-POP、取消 CK-FLUSH 和年龄许可 CK-OVER。有效寄存器无事件时和数据无使能时的保持同属 CK-HOLD。第46行空槽许可对应 CK-LOAD，满槽许可对应 CK-OVER。第47行写入与保持分别查 CK-LOAD 和 CK-HOLD。49–51 行顺序由 CK-POP、CK-LOAD、CK-FLUSH 交叉核对。53–54 行输出还供所有资格和数据检查。59–84 行两条构造路径均传递消费与冲刷，关联 CK-POP、CK-FLUSH 及 CK-LOAD，命名和旁路返回值不在顶层。通用接口不能证明特化实例的许可条件。

```yaml
kind: line_map
dut: NewPipelineConnectPipe_4
sources:
- path: NewPipelineConnectPipe_4/README.md
  lines:
  - start: 1
    end: 4
    checkpoint: IGNORE
    reason: 任务基线与验证步骤，无接口值约束
- path: NewPipelineConnectPipe_4/chisel.md
  lines:
  - start: 1
    end: 23
    checkpoint: IGNORE
    reason: 来源声明、许可证及导入，无事务行为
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
  - start: 35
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
  - start: 45
    end: 46
    checkpoint: CK-OVER
  - start: 47
    end: 47
    checkpoint: CK-LOAD
  - start: 48
    end: 49
    checkpoint: CK-POP
  - start: 50
    end: 50
    checkpoint: CK-LOAD
  - start: 51
    end: 51
    checkpoint: CK-FLUSH
  - start: 52
    end: 57
    checkpoint: CK-HOLD
  - start: 58
    end: 84
    checkpoint: CK-OVER
- path: NewPipelineConnectPipe_4/design.md
  lines:
  - start: 1
    end: 18
    checkpoint: IGNORE
    reason: 草稿栏目和待填要求，无确定时序
  - start: 19
    end: 30
    checkpoint: IGNORE
    reason: 历史实例身份与切点，不定义当前版本行为
- path: NewPipelineConnectPipe_4/verification.md
  lines:
  - start: 1
    end: 21
    checkpoint: IGNORE
    reason: 空场景表和历史接入状态，父级协作归属不定义输出
```
