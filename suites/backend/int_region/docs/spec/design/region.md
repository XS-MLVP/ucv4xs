
# Region 设计规格

## 本次对象与版本

- DUT：`Region`，顶层模块 [Region.sv](Region/rtl/Region.sv)，生成工具标记为 `CIRCT firtool-1.162.0-param`。
- 基线及配置：`public-9b0eeb0a5 / DefaultConfig`。骨架输入记录的单核切分身份为 `int_region/region`，生成源码位置为 `xiangshan/backend/Region.scala:40`。
- 资料模式：`provided`。原始输入清单见 [input_inventory.json](/home/wutianze/ucv4xs/results/wtz-ut/88-Region/task-1@Region@toffee-ut@ut/ut_project/results/input_inventory.json)。
- 构建输入：登记配方以 `Region/rtl/Region.sv` 为顶层源并携带同目录全部依赖，本阶段盘点未报告缺失输入或 `outside_review` 依赖。

## 职责边界

Region 的真实顶层是整数调度区域，包含发射队列、数据通路、旁路网络、执行单元写回及前递接口。其公开输出和输入绝大多数是同拍控制/数据总线；环境必须提供上游派发、寄存器堆读写、前端/后端状态和其他调度区域的接口值，不能把未驱动的端口当作合法事务。

本轮可依据现有独立资料确认的责任边界仅覆盖 RISC-V V 扩展的 `vsetvli`/`vsetivli`/`vsetvl` 配置语义。上游译码合法性、异常提交、寄存器堆副作用及完整 SystemVerilog 端口协议仍由外围模块或后续合同承接；本 DUT 的调度、仲裁、旁路、队列表、取消、积压和其他指令族行为没有独立合同，任何只从 RTL 推断的行为都必须标为 `inferred` 或 `open`，不得作为验收 oracle。

## 合法域与主要风险

- 合法输入必须满足真实 producer 的握手、字段一致性和复位后初态要求；未由独立资料证明的字段组合不升级为可确认功能要求。
- VSet 行为的关键风险是保留 `vl`/`VLMAX` 的 `vsetvl x0,x0,...` 是否使用旧 `vtype`、非法配置是否设置 `vill` 并清零 `vl`、以及最高边界实际输出是否来自受验 RTL。
- Region 顶层许多可选功能/调试端口可能被常量连接；仅观察内部子模块不等于通过 Region 验收。必须至少从真实 Region 顶层输入驱动并在顶层输出或登记的观察点比较。
- `DefaultConfig` 的具体参数由生成 RTL 固化；当前资料没有独立参数清单，不能由端口形状反推全部参数。

## 覆盖目标与退出条件

- 对能够引用独立 Sail 规范的行为建立正向和边界对照：普通配置、给定 RVV 规则的 `vsetvl x0,x0` 保配置、非法 `vtype`/`vill`、以及 `vsetvl`/`vsetvli`/`vsetivli` 的支持域。
- 对 Region 其他整数调度职责保留缺口并写明承接责任；如无法取得独立合同，最终交付必须明确限定为“有依据部分通过、其余未证明”，不能宣称 Region 整体硬件通过。
- 硬件通过型退出要求：所有确认需求都有合法顶层激励、独立预期、真实比较、有界完成/无额外副作用检查，且全部 active 场景执行通过。
- 有限报告型退出允许保留有证据的真实 FAIL、已执行但依据不足的 UNCERTAIN，或独立资料缺失导致的未验证范围；前提是报告逐项说明原因、影响、证据和下一步，不把结构就绪或历史 PASS 当作当前硬件通过。

## 接口、状态与可观察精度

- `clock` 与 `reset` 均为 1-bit 输入；所有事务在 `clock` 上升沿采样，环境在复位释放后发起请求。
- 待测配置类事务从 `io_fromDispatch_3_0_valid/bits_*` 进入；接受点为 `valid && ready`。`bits_fuType`、`bits_fuOpType`、`bits_rfWen`、`bits_vlWen`、`bits_pdest`、`bits_pdestVl`、`bits_imm`、`bits_robIdx_*` 必须来自一致的真实派发语义，不能任意填值。
- VSet 结果由真实顶层 `io_vtype_valid`、`io_vtype_bits_*` 以及 VSet 出队槽 `io_exuOut_3_0_valid`、`io_exuOut_3_0_bits_toVlRf_valid/bits`、`io_exuOut_3_0_bits_pdest/pdestVl` 观察。比较只在有效响应拍进行。
- `io_vtype` 不含 `vl`、`vstart` 或完整 64-bit `vtype` 保留位；`vl` 由向量长度寄存器写端口观察。`vstart` 清零责任在 Region 顶层没有对应独立输出，按 CSR/提交侧承接，当前不宣称已由 Region 证明。
- 其他派发、寄存器堆读写、唤醒、总线 ready、写回和取消输入构成合法前态。缺少这些字段的 producer 合同是实际风险，不由零常量或未驱动端口补齐。

| id | 行为族 | 来源与本层责任 | 观察/禁止副作用 | 上层承接或缺口 |
|---|---|---|---|---|
| FG-VSET | `vsetvli`/`vsetivli`/`vsetvl` 配置语义 | Sail 独立架构语义；Region 负责接受并将计算结果送至向量配置/长度写端口 | 顶层 `io_vtype_*` 与 VSet `io_exuOut_3_0_*`；合法配置不得置 `vill` | `vstart`/提交异常由 CSR/ROB 侧承接 |
| FG-SCHED | 整数调度、发射与写回 | 仅有真实 RTL 和设计源码线索，缺少 RegionIO 独立协议合同 | 顶层接受、执行响应与写使能 | 等级/延迟/仲裁/取消合同尚待负责人提供 |

## 功能要求

```yaml
kind: design
dut: Region
behavior_groups:
  - id: FG-VSET
    behavior: 向量配置指令的类型、长度和固定 VLMAX 语义
    source: Region/vext_vset_insts.sail.md#execute_vsetvl_type
    responsibility: 本层 Region 负责在合法整数派发事务上产生 VSet 结果；CSR 提交与 vstart 清零由上层承接
    requirements: [FC-VSET-VTYPE, FC-VSET-VL-CALC, FC-VSET-FIXED-VLMAX, FC-VSET-INVALID]
  - id: FG-SCHED
    behavior: 整数调度事务的身份保持、有界完成与副作用约束
    source: pending-owner-confirmation
    responsibility: 本层 Region 负责调度与写回；合法输入域和延迟协议待负责人确认
    requirements: [FC-REGION-SCHED-META]
requirements:
  - id: FC-VSET-VTYPE
    statement: 合法的 vsetvli/vsetivli/vsetvl 指令应输出其编码指定的 vma、vta、vsew 和 vlmul，并清除 vill。
    precondition: 输入指令已由合法译码路径产生，编码中的 vtr、SEW、LMUL 在 Sail 支持范围内。
    observation: 在顶层 io_vtype_valid 为 1 的响应拍采样 io_vtype_bits_illegal/vma/vta/vsew/vlmul。
    timing: 对应配置事务被 Region 接受并到达执行输出后生效；环境以有界等待结束。
    source: Region/vext_vset_insts.sail.md#execute_vsetvl_type
    basis: confirmed
  - id: FC-VSET-VL-CALC
    statement: 合法配置在 AVL <= VLMAX 时令 vl=AVL，在 AVL >= 2*VLMAX 时令 vl=VLMAX；非零 rd 写回该 vl，rd=x0 不写通用寄存器。
    precondition: 配置可合法确定 VLMAX，且 AVL 位于 Sail 规则中不依赖 vl_use_ceil 配置的两个区间。
    observation: 在 io_exuOut_3_0_valid 拍比较 toVlRf_valid/bits 与 toIntRf_valid。
    timing: 配置事务执行完成并产生写回时；不得产生额外或重复有效响应。
    source: Region/vext_vset_insts.sail.md#calculate_new_vl
    basis: confirmed
  - id: FC-VSET-FIXED-VLMAX
    statement: vsetvl/vsetvli 的 rs1=x0 且 rd=x0 是 VLMAX 不变操作；新配置与原配置合法且 VLMAX 相同时保持原 vl，VLMAX 不同时进入非法 vtype 处理。
    precondition: 存在已建立的原 vtype/vl 状态，原配置可由前置合法配置指令建立；输入仍遵循真实派发字段编码。
    observation: 比较前置配置后的原 vl、固定 VLMAX 指令后的 io_vtype_*、toVlRf_*；用不同 VLMAX 的成对样例区分是否错误地接受变化。
    timing: 两条指令均按顺序到达执行输出后，以第二条响应与第一条响应关联。
    source: Region/vext_vset_insts.sail.md#execute_vsetvl_type
    basis: confirmed
  - id: FC-VSET-INVALID
    statement: vtr 非零、SEW/LMUL 保留编码或固定 VLMAX 不匹配时进入非法 vtype 处理；若配置选择 SetVill，则 vtype.vill=1 且 vl=0。
    precondition: 需要先取得本配置的 illegal_vtype_reserved_behavior 选择及真实 vtype/vl 状态初始化方式。
    observation: 比较非法指令后的 io_vtype_bits_illegal 与 toVlRf_bits。
    timing: 非法配置事务完成时；不以 RTL 当前实现代替规范配置选择。
    source: Region/vext_vset_insts.sail.md#execute_vsetvl_type
    basis: open
    next_action: 提供 DefaultConfig 对 illegal_vtype_reserved_behavior 的固定选择以及 RegionIO 派发编码合同。
  - id: FC-REGION-SCHED-META
    statement: 已接受的整数指令应保持其身份并在有界时序内产生且只产生一次匹配的执行/写回结果。
    precondition: 仍需独立 RegionIO 输入域、ready/valid、唤醒、重放、取消和延迟保证。
    observation: 顶层 dispatch acceptance、io_exuOut_*、io_toIntPreg_* 与取消输出的逐身份关系。
    timing: RegionIO 独立合同尚未提供，不能从当前 RTL 反推固定拍数。
    source: pending-owner-confirmation
    basis: open
    next_action: 提供 RegionIO/调度器接口协议和合法重放、取消、背压规则。
checkpoints:
  - id: CK-VSET-VTYPE
    requirement: FC-VSET-VTYPE
    stimulus: 通过 io_fromDispatch_3_0 接受一条在 Sail 支持域内的 vsetvli 或 vsetivli 合法配置事务。
    observation: 在 io_vtype_valid=1 的同一响应拍取得 illegal/vma/vta/vsew/vlmul，并记录对应输入接受拍。
    comparison: 将实际字段与由输入编码独立解码出的 vma/vta/vsew/vlmul 逐项比较；合法配置要求 illegal=0。
  - id: CK-VSET-VL-AVL
    requirement: FC-VSET-VL-CALC
    stimulus: 发送合法 vsetivli，使 AVL 明确处于 AVL<=VLMAX 区间且 rd 非零；另发一条 rd=x0 对照。
    observation: 在 io_exuOut_3_0_valid 拍采样 toVlRf_valid/bits、toIntRf_valid、pdest/pdestVl。
    comparison: 比较独立 Sail 计算出的每事务 vl 与 toVlRf_bits；非零 rd 允许对应写回，rd=x0 不允许通用寄存器写回；有界窗口内不得出现额外同身份响应。
  - id: CK-VSET-FIXED-SAME
    requirement: FC-VSET-FIXED-VLMAX
    stimulus: 先以前置合法配置建立非零 vl 和已知 vtype，再发 rs1=x0/rd=x0 且 SEW、LMUL 与旧配置相同的 vsetvl 或 vsetvli。
    observation: 记录两条响应各自的 io_vtype_* 与 toVlRf_*，第二条作为比较点。
    comparison: 由 Sail 固定 VLMAX 规则独立推出第二条合法且 vtype 不变、vl 保持前置值；不得置 vill 或产生不同 vtype 字段。
  - id: CK-VSET-FIXED-MISMATCH
    requirement: FC-VSET-FIXED-VLMAX
    stimulus: 先建立 e16,m1 且 vl 非零的前态，再发 rs1=x0/rd=x0 的 e8,m1 配置事务，制造 VLMAX 改变。
    observation: 在第二条 io_vtype_valid/io_exuOut_3_0_valid 响应拍采样非法标志和配置字段。
    comparison: Sail 要求进入 illegal-vtype 处理，不得产生 vill=0 且保持旧 vl 的成功配置结果；最终 vl/vill 数值判定依赖 FC-VSET-INVALID 所缺配置选择。
  - id: CK-VSET-INVALID
    requirement: FC-VSET-INVALID
    stimulus: 取得本配置 illegal_vtype_reserved_behavior 合同后，分别发送保留 SEW/LMUL、非零 vtr 与固定 VLMAX 不匹配输入。
    observation: 在真实顶层响应拍采集 io_vtype_*、toVlRf_* 与通用寄存器写使能。
    comparison: 当前待合同确定；不得以 Region 当前 RTL 的 SetVill 路径代替配置依据，也不得将未运行样本标为 PASS。
  - id: CK-REGION-SCHED-META
    requirement: FC-REGION-SCHED-META
    stimulus: 待 RegionIO/调度协议确认后构造接受、背压、重放和取消序列。
    observation: 逐身份跟踪 dispatch acceptance、io_exuOut_*、io_toIntPreg_* 及取消输出。
    comparison: 当前无法给出有界拍数和合法重放规则；保留为未证明，不能从 RTL 固定延迟倒推 oracle。
```

## 规格复核记录

复核范围覆盖 `Region/vext_vset_insts.sail.md` 的编码表、VL 计算、合法性判断和三个指令 clause，以及 `Region/vset-investigation.md` 暴露的旧 `vtype` 线索。独立承诺均已分别落入行为组、FC 和 CK；其中 `calculate_new_vl` 的中段允许值依赖 `vl_use_ceil`，因此 active 场景只取 `AVL <= VLMAX` 与 `AVL >= 2*VLMAX` 两个无歧义区间。`illegal_vtype_reserved_behavior` 未在输入中固定，故完整非法处理期望保持 `open`；但“VLMAX 不同不能作为成功固定 VLMAX 配置”仍可由 Sail 判定。Region 调度协议没有独立资料，保持 `open`，不以源码快照构造 PASS。行映射复核时已修正 `Region/vset-investigation.md` 超出 100 行的区间，当前 6/6 来源映射有效。
