
# TopDownGen line_map

```yaml
kind: line_map
dut: "TopDownGen"
sources:
- path: TopDownGen/README.md
  lines:
  - start: 1
    end: 4
    checkpoint: IGNORE
    reason: 任务与基线及工作方法，无事件规则
- path: TopDownGen/chisel.md
  lines:
  - start: 1
    end: 12
    checkpoint: IGNORE
    reason: 源码版本说明、导入和类声明，未定义具体事件条件
  - start: 13
    end: 16
    checkpoint: CK-EXEC
  - start: 17
    end: 18
    checkpoint: CK-STORE
  - start: 19
    end: 20
    checkpoint: CK-EXEC
  - start: 21
    end: 21
    checkpoint: CK-LOAD
  - start: 22
    end: 23
    checkpoint: CK-STORE
  - start: 24
    end: 24
    checkpoint: CK-LOAD
  - start: 25
    end: 26
    checkpoint: CK-STORE
  - start: 27
    end: 27
    checkpoint: CK-LOAD
  - start: 28
    end: 29
    checkpoint: CK-STORE
  - start: 30
    end: 30
    checkpoint: CK-L1
  - start: 31
    end: 31
    checkpoint: CK-L2
  - start: 32
    end: 33
    checkpoint: CK-L3
  - start: 34
    end: 34
    checkpoint: CK-LOAD
  - start: 35
    end: 35
    checkpoint: CK-STORE
  - start: 36
    end: 36
    checkpoint: CK-L1
  - start: 37
    end: 37
    checkpoint: CK-L2
  - start: 38
    end: 38
    checkpoint: CK-L3
  - start: 40
    end: 40
    checkpoint: CK-EXEC
  - start: 41
    end: 41
    checkpoint: CK-LOAD
  - start: 42
    end: 42
    checkpoint: CK-STORE
  - start: 43
    end: 43
    checkpoint: CK-L1
  - start: 44
    end: 44
    checkpoint: CK-L2
  - start: 45
    end: 45
    checkpoint: CK-L3
  - start: 48
    end: 48
    checkpoint: CK-EXEC
  - start: 49
    end: 49
    checkpoint: CK-LOAD
  - start: 50
    end: 50
    checkpoint: CK-STORE
  - start: 51
    end: 51
    checkpoint: CK-L1
  - start: 52
    end: 52
    checkpoint: CK-L2
  - start: 53
    end: 53
    checkpoint: CK-L3
  - start: 47
    end: 47
    checkpoint: CK-EXEC
  - start: 54
    end: 61
    checkpoint: CK-EXEC
  - start: 62
    end: 65
    checkpoint: CK-LOAD
- path: TopDownGen/design.md
  lines:
  - start: 1
    end: 30
    checkpoint: IGNORE
    reason: 待填设计模板及异版切点样本，不能约束本版事件
- path: TopDownGen/verification.md
  lines:
  - start: 1
    end: 21
    checkpoint: IGNORE
    reason: 历史接入状态和验证分工，未给出判定规则
```
