
# Region 验证规格

## 范围与独立判据

本轮针对 `Region` 顶层中可从真实 `io_fromDispatch_3_0` 到达并可从 `io_vtype_*`、`io_exuOut_3_0_*` 观察的 VSet 配置行为建立四类主动场景：合法 vtype 字段、普通 AVL≤VLMAX 长度计算、固定 VLMAX 同型保留、固定 VLMAX 异型拒绝。所有 expected 只来自 `Region/vext_vset_insts.sail.md` 的架构语义；`Region/vset-investigation.md` 仅用于选择可区分样本，不作为答案。

该模型不覆盖 Region 完整整数调度职责。缺少 `illegal_vtype_reserved_behavior` 的固定配置时，不判定 SetVill/Illegal/Fatal 的最终数值；缺少 RegionIO 独立协议时，不构造延迟、重放或取消判据。

## 行为覆盖矩阵

| 行为族 × 结果域 | 合法配置字段 | VL 计算与写回 | 固定 VLMAX | 非法或缺少合同 |
|---|---|---|---|---|
| FG-VSET | `planned`：M-VSET-VTYPE-FIELDS | `planned`：M-VSET-VL-AVL、M-VSET-VL-RD-X0 | `planned`：M-VSET-FIXED-SAME、M-VSET-FIXED-MISMATCH | `gap`：M-VSET-INVALID-CONFIG |
| FG-SCHED | — | — | — | `gap`：M-SCHED-META |

## 场景与完成义务

- `SC-VSET-VTYPE`：合法 `vsetivli` 在 `io_fromDispatch_3_0` 被接受后，在 `io_vtype_valid` 响应拍逐字段比较指定 `vma/vta/vsew/vlmul`，并检查 `vill=0`。
- `SC-VSET-VL-AVL`：合法 `vsetivli` 的 AVL 为 1，落在 `AVL<=VLMAX`，独立 expected 为 `vl=1`；在真实响应拍比较 `toVlRf_bits`。对照事务令 `rd=x0`，检查 `toIntRf_valid=0` 且不产生额外响应。
- `SC-VSET-FIXED-SAME`：以前置合法配置建立 e16,m1、VL=1，再发 `vsetvl x0,x0,x2` 且 x2 指定相同 e16,m1。独立 expected 为合法、vtype 保持、vl=1、无 vill；在第二条响应拍比较。
- `SC-VSET-FIXED-MISMATCH`：前置 e16,m1、VL=1，再发 `vsetvl x0,x0,x2` 指定 e8,m1。独立 expected 为不能作为合法配置成功返回，即 `legal_accept=false`；无论最终走哪种非法处理都不接受合法保留结果。
- `SC-VSET-INVALID`：待固定 `illegal_vtype_reserved_behavior` 后补 vtr/SEW/LMUL 保留编码及 SetVill/Illegal/Fatal 的精确数值判断，当前保持 deferred。
- `SC-REGION-SCHED`：待 RegionIO 协议后补接受、背压、重放、取消与有界完成，当前保持 deferred。

## 实现与完成

所有 active 场景必须通过真实 Region 顶层执行；每个 planned 矩阵 ID 在真实响应拍通过 `ut_check` 比较。比较失败时保留原生日志和波形，不通过修改 expected 消除差异。没有合法响应、没有同身份无关响应或未达到有限完成窗口分别记录。覆盖只统计已采样且已有独立预期的结果，不用场景标记代替覆盖。

## 退出与残余

- 硬件通过要求全部 active 场景完成并清空在途义务。
- 未确定的精确非法处理和 RegionIO 调度协议使整体 Region 验收保持 INCOMPLETE；真实 VSet FAIL 需要按 CASE 保存，不能计为硬件通过。
- 单次定向运行不能证明所有 vtype 编码或全部 Region 状态；扩大配置/历史组合须保持独立 oracle 并增量复验。

```yaml
kind: verification
dut: Region
behavior_matrix:
  - id: M-VSET-VTYPE-FIELDS
    scenario: SC-VSET-VTYPE
    checkpoint: CK-VSET-VTYPE
    outcome: 合法配置输出编码指定的 vtype 字段且 vill 为 0
    status: planned
  - id: M-VSET-VL-AVL
    scenario: SC-VSET-VL-AVL
    checkpoint: CK-VSET-VL-AVL
    outcome: AVL<=VLMAX 时输出 vl=AVL 并写入 VL 端口
    status: planned
  - id: M-VSET-VL-RD-X0
    scenario: SC-VSET-VL-AVL
    checkpoint: CK-VSET-VL-AVL
    outcome: rd=x0 不产生通用寄存器写回且无额外结果
    status: planned
  - id: M-VSET-FIXED-SAME
    scenario: SC-VSET-FIXED-SAME
    checkpoint: CK-VSET-FIXED-SAME
    outcome: 相同合法 vtype 的固定 VLMAX 操作保持 vtype 和非零 vl
    status: planned
  - id: M-VSET-FIXED-MISMATCH
    scenario: SC-VSET-FIXED-MISMATCH
    checkpoint: CK-VSET-FIXED-MISMATCH
    outcome: VLMAX 改变不能作为合法配置成功返回
    status: planned
  - id: M-VSET-INVALID-CONFIG
    scenario: SC-VSET-INVALID
    checkpoint: CK-VSET-INVALID
    outcome: 保留编码按配置选择进入精确非法处理
    status: gap
    reason: 缺少 DefaultConfig 对 illegal_vtype_reserved_behavior 的固定选择；补齐后补 SetVill/Illegal/Fatal 精确比较
  - id: M-SCHED-META
    scenario: SC-REGION-SCHED
    checkpoint: CK-REGION-SCHED-META
    outcome: 调度事务保持身份并在合同时限内逐次完成
    status: gap
    reason: 缺少 RegionIO/调度器合法输入域、ready/valid、重放、取消和延迟合同；由 Region 接口负责人补齐
scenarios:
  - id: SC-VSET-VTYPE
    requirement: FC-VSET-VTYPE
    stimulus: 复位释放后通过 io_fromDispatch_3_0 握手接受一条合法 vsetivli，imm 指定 vma/vta/vsew/vlmul，rd 非零。
    expected: 顶层 io_vtype_valid 响应中 illegal=0，vma/vta/vsew/vlmul 与输入编码解析值相同。
    oracle: Region/vext_vset_insts.sail.md 的 vtype 编码与 execute_vsetvl_type
    completion: 有界窗口内取得一次真实配置响应并完成逐字段比较，随后检查无额外匹配响应。
    status: active
  - id: SC-VSET-VL-AVL
    requirement: FC-VSET-VL-CALC
    stimulus: 通过 io_fromDispatch_3_0 握手依次发送合法 vsetivli（AVL=1，rd 非零）及 rd=x0 的合法配置；装载的 vtype 使 AVL<=VLMAX。
    expected: 每笔独立计算 vl=1；非零 rd 的 toVlRf_bits=1，rd=x0 的 toIntRf_valid=0。
    oracle: Region/vext_vset_insts.sail.md 的 calculate_new_vl 与 execute_vsetvl_type
    completion: 两笔均在真实顶层产生一次匹配响应并比较 vl/写使能，核对无多余响应。
    status: active
  - id: SC-VSET-FIXED-SAME
    requirement: FC-VSET-FIXED-VLMAX
    stimulus: 先发送合法 e16,m1 配置建立 VL=1，再发送 rs1=x0/rd=x0 的 vsetvl，x2 编码相同 e16,m1。
    expected: 配置合法，io_vtype_bits_illegal=0，vtype 字段保持 e16,m1，toVlRf_bits=1。
    oracle: Region/vext_vset_insts.sail.md 中 VSETVL x0,x0 的 requires_fixed_vlmax 分支
    completion: 第二条真实响应与前置 vl 比较并结清两次事务；有界窗口内无额外响应。
    status: active
  - id: SC-VSET-FIXED-MISMATCH
    requirement: FC-VSET-FIXED-VLMAX
    stimulus: 先建立 e16,m1、VL=1 前态，再发送 rs1=x0/rd=x0 且 x2 指定 e8,m1 的 vsetvl。
    expected: VLMAX 改变，因此不得作为 vill=0、保持 vl 且接受新类型的合法配置成功返回；legal_accept=false。
    oracle: Region/vext_vset_insts.sail.md 的 requires_fixed_vlmax 与 VLMAX 变化检查
    completion: 取得第二条真实响应并比较 legal_accept 布尔结果；精确非法终态交由 SC-VSET-INVALID 关闭。
    status: active
  - id: SC-VSET-INVALID
    requirement: FC-VSET-INVALID
    stimulus: 取得 illegal_vtype_reserved_behavior 固定选择后发送非零 vtr、保留 SEW/LMUL 及固定 VLMAX 不匹配输入。
    expected: 按配置选择得到确定的 SetVill、Illegal 或 Fatal 架构结果。
    oracle: Region/vext_vset_insts.sail.md 的 handle_illegal_vtype 及待提供的 DefaultConfig 选择
    completion: 配置补齐并执行正反样本后才能关闭；当前保持 deferred。
    status: deferred
    reason: DefaultConfig 对 illegal_vtype_reserved_behavior 的选择未提供，无法确认最终 vill/vl/trap 数值。
  - id: SC-REGION-SCHED
    requirement: FC-REGION-SCHED-META
    stimulus: 待 RegionIO 合同确认后发送合法接受、背压、重放和取消序列。
    expected: 逐身份有界完成且不丢失、不重复或产生越权副作用。
    oracle: 待提供的 RegionIO/调度器独立协议
    completion: 合同补齐并完成真实顶层比较后才能关闭；当前保持 deferred。
    status: deferred
    reason: 现有资料没有 RegionIO 调度延迟、背压、重放、取消和合法历史合同。
```

## 当前运行与残余（2026-12-28）

UCAgent `toffee-ut:ut` 全量运行 `20261228T033154Z-9a8fbb0a` 在真实 Region DUT 上完成
15 个用例：10 PASS / 5 FAIL；功能用例 8 个为 3 PASS / 5 FAIL，设施自检 7 PASS，
功能覆盖 100%。5 个 FAIL 分别为三个合法 `vsetivli` 的 `io_vtype_valid=0`，以及
fixed-VLMAX 同型误拒/异型误收。

构建使用登记配方和 `ut_project/DifftestMacros.svh` 无宏兼容头完成；`DIFFTEST` 未启用，
RTL 与构建语义未修改。Region 闭包有 654 个 RTL 源文件，首次 1200 秒构建超时，归档
残留包并将本地 `ut_timeout` 提高到 3600 秒后完成真实构建。

原生覆盖仍为 line 64.74%、branch 55.27%、toggle 63.83%，有 176,129 个零点和
36,233 个 mandatory gap 组；`SC-VSET-INVALID` 与 `SC-REGION-SCHED` 因合同缺失保持
deferred。RTL 失败见 [REGION-VSETIVLI-VTYPE-VALID](../../bugs/open/REGION-VSETIVLI-VTYPE-VALID.md)
和 [VSET-KEEP-OLD-VTYPE](../../bugs/open/VSET-KEEP-OLD-VTYPE.md)，覆盖与合同缺口见
[REGION-NATIVE-COVERAGE-CONTRACTS](../../bugs/open/REGION-NATIVE-COVERAGE-CONTRACTS.md)。
