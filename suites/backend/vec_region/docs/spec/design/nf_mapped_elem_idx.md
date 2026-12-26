# NfMappedElemIdx — Design spec

验证侧合同，待设计确认。`public-9b0eeb0a5` / DefaultConfig，VLEN=128。

## 职责与上下游

父级 `VecExcpDataMergeModule` 在异常合并前根据目的元素宽度、段内字段数求各槽覆盖的
元素范围，以定位 `vstart`。父级负责整寄存器时 NF 归零、indexed 宽度选择及掩码特例。

## 接口、配置与合法输入

`in_nf` 为字段数减一（3 位）；`in_eewOH` 的 4 个独热位依次对应 1、2、4、8 字节。
不定义零码与多热。`out_idxRangeVec` 八槽均输出 8 位 `from` 与 `until`，上界能表示 128。

## 行为要求、时序与并发

- NF1：每寄存器容纳 16 字节，区间从零开始，左闭右开，长度为一寄存器的元素数。
- NF2：同一组的各字段共享区间，组间首尾相接。即使字段数不能整除八，末组剩余槽也必须正确。
  组合逻辑无时钟、复位和有效位，按输入稳定后的当前值比较。

## 依据与待确认问题

`src/main/scala/xiangshan/backend/VecExcpDataMergeModule.scala:84` 附近给出调用，
`:533` 定义映射，`:640` 的 `HWRange.inRange` 约定上界不包含。父级实际使用哪些槽需单独确认。

## 切分与硬件绑定（2026-11-16）

逻辑身份：`vec_region/nf_mapped_elem_idx`；生成 top：`NfMappedElemIdx`。

源码位置：`src/main/scala/xiangshan/backend/VecExcpDataMergeModule.scala:533`。

实例样本：`XSTop.core_with_l2.core.backend.inner_vecExcpMod.NfMappedElemIdx`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
