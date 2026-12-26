

# NewLoadUnit 来源逐行映射

## 关联与残余

本映射覆盖本次工作区实际提供的三份来源文档：`NewLoadUnit/design__new-load-unit.md`、`NewLoadUnit/design__README.md`、`NewLoadUnit/verification__README.md`。每条非空物理行映射到已声明检查点或带理由的 IGNORE；多主题总览行以 IGNORE 列出覆盖检查点，不制造覆盖信用。缺失的 load-* 子合同与 manifest 仍为 open。

```yaml
kind: line_map
dut: NewLoadUnit
sources:
  - path: NewLoadUnit/design__new-load-unit.md
    lines:
      - {start: 1, end: 1, checkpoint: IGNORE, reason: "文档标题，无 DUT 行为约束"}
      - {start: 2, end: 14, checkpoint: C-PORT-01}
      - {start: 15, end: 19, checkpoint: C-PORT-03}
      - {start: 20, end: 35, checkpoint: C-RST-02}
      - {start: 36, end: 44, checkpoint: C-WB-02}
      - {start: 45, end: 47, checkpoint: C-TLB-01}
      - {start: 48, end: 49, checkpoint: C-WB-02}
      - {start: 50, end: 53, checkpoint: C-TAIL-01}
      - {start: 54, end: 56, checkpoint: C-REPLAY-02}
      - {start: 57, end: 61, checkpoint: IGNORE, reason: "§4 标题/表头与 S0 职责总览行；S0 行为由 C-S0-01/C-S0-02/C-S0-03 覆盖"}
      - {start: 62, end: 62, checkpoint: C-S0-01}
      - {start: 63, end: 63, checkpoint: IGNORE, reason: "S1 职责总览行；覆盖于 C-KILL-01/C-TLB-01/C-TRIG-01/C-TAIL-01/C-REPLAY-01/C-REPLAY-03"}
      - {start: 64, end: 64, checkpoint: IGNORE, reason: "S2 职责总览行；覆盖于 C-FWD-01/C-UNCACHE-01/C-REPLAY-02/C-NUKE-01/C-NUKE-02/C-WB-01"}
      - {start: 65, end: 65, checkpoint: IGNORE, reason: "S3 职责总览行；覆盖于 C-WB-01/C-WB-03/C-VEC-01/C-NUKE-01/C-NUKE-02/C-TAIL-01"}
      - {start: 66, end: 66, checkpoint: C-TAIL-01}
      - {start: 67, end: 68, checkpoint: C-WB-02}
      - {start: 69, end: 72, checkpoint: C-S0-01}
      - {start: 73, end: 73, checkpoint: C-KILL-01}
      - {start: 74, end: 75, checkpoint: C-TAIL-01}
      - {start: 76, end: 77, checkpoint: C-PREFETCH-01}
      - {start: 78, end: 79, checkpoint: C-OBS-01}
      - {start: 80, end: 81, checkpoint: IGNORE, reason: "§6 输出合同表头，无独立行为"}
      - {start: 82, end: 82, checkpoint: C-S0-01}
      - {start: 83, end: 86, checkpoint: C-S0-03}
      - {start: 87, end: 87, checkpoint: C-KILL-01}
      - {start: 88, end: 88, checkpoint: C-NUKE-01}
      - {start: 89, end: 91, checkpoint: C-WB-01}
      - {start: 92, end: 95, checkpoint: C-PERF-01}
      - {start: 96, end: 99, checkpoint: C-PORT-01}
      - {start: 100, end: 100, checkpoint: C-RST-02}
      - {start: 101, end: 101, checkpoint: C-TAIL-01}
      - {start: 102, end: 102, checkpoint: C-REPLAY-01}
      - {start: 103, end: 103, checkpoint: C-REPLAY-02}
      - {start: 104, end: 104, checkpoint: C-KILL-01}
      - {start: 105, end: 105, checkpoint: C-TLB-01}
      - {start: 106, end: 106, checkpoint: C-UNCACHE-01}
      - {start: 107, end: 107, checkpoint: C-VEC-01}
      - {start: 108, end: 108, checkpoint: C-TRIG-01}
      - {start: 109, end: 109, checkpoint: C-NUKE-01}
      - {start: 110, end: 112, checkpoint: C-PERF-01}
      - {start: 113, end: 117, checkpoint: C-OBS-01}
  - path: NewLoadUnit/design__README.md
    lines:
      - {start: 1, end: 1, checkpoint: IGNORE, reason: "文档标题，无 DUT 行为约束"}
      - {start: 2, end: 4, checkpoint: C-OBS-01}
      - {start: 5, end: 7, checkpoint: C-PORT-03}
      - {start: 8, end: 19, checkpoint: IGNORE, reason: "NewStoreUnit 层次与代码围栏，不属 NewLoadUnit 行为"}
      - {start: 20, end: 27, checkpoint: C-PORT-01}
      - {start: 28, end: 31, checkpoint: IGNORE, reason: "StdExeUnit 行与代码围栏，不属 NewLoadUnit 行为"}
      - {start: 32, end: 37, checkpoint: C-PORT-01}
      - {start: 38, end: 38, checkpoint: IGNORE, reason: "NewStoreUnit 源码位置，不属 NewLoadUnit 行为"}
      - {start: 39, end: 39, checkpoint: C-PORT-01}
      - {start: 40, end: 40, checkpoint: IGNORE, reason: "StdExeUnit 源码位置，不属 NewLoadUnit 行为"}
      - {start: 41, end: 41, checkpoint: C-TRIG-01}
      - {start: 42, end: 42, checkpoint: C-S0-01}
      - {start: 43, end: 44, checkpoint: IGNORE, reason: "实例命名后缀约定，无独立行为"}
      - {start: 45, end: 47, checkpoint: C-OBS-01}
      - {start: 48, end: 52, checkpoint: IGNORE, reason: "表头及 Store 合同索引行，不属 NewLoadUnit 行为"}
      - {start: 53, end: 54, checkpoint: C-OBS-01}
      - {start: 55, end: 56, checkpoint: IGNORE, reason: "StdExe 合同索引行，不属 NewLoadUnit 行为"}
      - {start: 57, end: 60, checkpoint: C-PORT-03}
      - {start: 61, end: 61, checkpoint: C-OBS-01}
      - {start: 62, end: 63, checkpoint: C-PORT-03}
      - {start: 64, end: 68, checkpoint: C-OBS-01}
      - {start: 69, end: 70, checkpoint: C-PORT-03}
      - {start: 71, end: 72, checkpoint: C-PORT-01}
      - {start: 73, end: 76, checkpoint: C-PORT-03}
      - {start: 77, end: 78, checkpoint: C-OBS-01}
      - {start: 79, end: 82, checkpoint: C-PORT-01}
      - {start: 83, end: 94, checkpoint: IGNORE, reason: "映射表头与 Store/StdExe 行，不属 NewLoadUnit 行为"}
      - {start: 95, end: 95, checkpoint: C-S0-01}
      - {start: 96, end: 96, checkpoint: C-TRIG-01}
      - {start: 97, end: 97, checkpoint: C-WB-02}
      - {start: 98, end: 98, checkpoint: C-S0-01}
      - {start: 99, end: 99, checkpoint: C-TLB-01}
      - {start: 100, end: 100, checkpoint: C-FWD-01}
      - {start: 101, end: 101, checkpoint: C-WB-01}
      - {start: 102, end: 102, checkpoint: C-TAIL-01}
      - {start: 103, end: 103, checkpoint: C-PORT-01}
      - {start: 104, end: 108, checkpoint: IGNORE, reason: "其他 DUT（select_oldest/dummy_dpic/atomics/memblock）映射行，不属本 DUT 行为"}
      - {start: 109, end: 109, checkpoint: C-OBS-01}
  - path: NewLoadUnit/verification__README.md
    lines:
      - {start: 1, end: 1, checkpoint: IGNORE, reason: "文档标题，无 DUT 行为约束"}
      - {start: 2, end: 12, checkpoint: C-OBS-01}
      - {start: 13, end: 24, checkpoint: IGNORE, reason: "工作索引表头与 Store/StdExe DUT 行，不属 NewLoadUnit 行为"}
      - {start: 25, end: 32, checkpoint: IGNORE, reason: "其他 Load DUT 工作索引行，不属本 DUT 行为"}
      - {start: 33, end: 33, checkpoint: C-PORT-01}
      - {start: 34, end: 40, checkpoint: IGNORE, reason: "其他 DUT 工作索引行及索引结束标记，不属本 DUT 行为"}
      - {start: 41, end: 42, checkpoint: C-OBS-01}
      - {start: 43, end: 48, checkpoint: C-PORT-03}
      - {start: 49, end: 57, checkpoint: C-OBS-01}
      - {start: 58, end: 72, checkpoint: C-OBS-01}
      - {start: 73, end: 85, checkpoint: C-OBS-01}
      - {start: 86, end: 86, checkpoint: C-PREFETCH-01}
      - {start: 87, end: 88, checkpoint: C-OBS-01}
      - {start: 89, end: 111, checkpoint: C-OBS-01}
      - {start: 112, end: 112, checkpoint: C-PERF-01}
      - {start: 113, end: 113, checkpoint: IGNORE, reason: "多问题总览行；覆盖于 C-UNCACHE-01/C-KILL-01/C-NUKE-01/C-NUKE-02/C-PREFETCH-01，当前均 unverified"}
      - {start: 114, end: 114, checkpoint: IGNORE, reason: "StdExe 性能计数器问题，不属 NewLoadUnit 行为"}
      - {start: 115, end: 128, checkpoint: C-OBS-01}
```
