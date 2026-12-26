
# InstrUncacheBuffer 来源逐行映射

## 关联与残余

本次 `UTProject(action="inspect")` 与 `ut_project/results/input_inventory.json` 显示 `documents` 为空，无启动时提供且可逐物理行审阅的独立输入文档；阶段 3.4.1 因无输入文档被框架跳过。因此 `sources` 为空数组，不编造行映射。设计依据（RTL 源码、队列模板与 MemBlock.scala 切分）已在阶段 3.4.2 复核，功能要求与检查点的一致性见 `ut_project/docs/spec/design/InstrUncacheBuffer.md` 与阶段日志。后续如提供可追溯的 .md/.txt/.rst 独立规格，应重启并补齐逐行映射。

```yaml
kind: line_map
dut: InstrUncacheBuffer
sources: []
```
