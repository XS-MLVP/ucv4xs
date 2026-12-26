# GetE8OffsetInVreg — Design spec

验证侧合同，待设计确认。基线：`public-9b0eeb0a5` / DefaultConfig。

## 职责与上下游

`VecExcpDataMergeModule.scala:80` 附近由父级选出目的数据元素宽度，结合 `vstart` 定位
首个异常元素在寄存器中的字节位置。父级负责 indexed/整寄存器/掩码等指令语义和是否使用此结果。

## 接口、配置与合法输入

VLEN=128。`in_idx` 为 7 位无符号元素序号；`in_eewOH` 为 4 位独热码，最低至最高位依次
表示 8、16、32、64 位元素。零和多热不属合法域。`out_offset` 是 4 位无符号字节偏移。

## 行为要求、时序与并发

- EO1：元素从零编号，每增加一个元素，起始字节前进一个元素宽度。
- EO2：每寄存器 16 字节，跨寄存器时只保留寄存器内位置。组合输出无状态，输入稳定后即生效。

## 依据与待确认问题

`src/main/scala/xiangshan/backend/VecExcpDataMergeModule.scala:575` 定义该模块，
其中 32 位元素序号 1 对应偏移 4。测量单位为字节，不是位或元素。其他 VLEN 不在本合同内。

## 切分与硬件绑定（2026-11-16）

逻辑身份：`vec_region/get_e8_offset_in_vreg`；生成 top：`GetE8OffsetInVreg`。

源码位置：`src/main/scala/xiangshan/backend/VecExcpDataMergeModule.scala:575`。

实例样本：`XSTop.core_with_l2.core.backend.inner_vecExcpMod.GetE8OffsetInVreg`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
