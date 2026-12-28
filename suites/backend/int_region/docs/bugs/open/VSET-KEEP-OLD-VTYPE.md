# VSET-KEEP-OLD-VTYPE — VSETVL 保持 e16,m1 时错误置 vill 并清零 VL

```ucv-bug
{
  "id": "VSET-KEEP-OLD-VTYPE",
  "title": "VSETVL 保持 e16,m1 时旧类型按 e8,m1 参与比较，导致 vill=1、VL=0",
  "kind": "rtl",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "VSetUnit / tests/test_vector.py::test_keep / 20261226T042843Z-4a4c62c7 / M-KEEP-0",
        "VSetUnit / tests/test_vector.py::test_keep / 20261226T043249Z-42e0cf39 / seed 150427 / FAIL",
        "Region / tests/test_vset.py::test_vsetvl_x0_x0_same_vlmax and test_vsetvl_x0_x0_changed_vlmax / run 20261228T033154Z-9a8fbb0a / FAIL"
      ]
    }
  ]
}
```

## 复现范围

在 `public-9b0eeb0a5 / DefaultConfig` 的 `VSetUnit` 组合端口复现。
该模块属于 `int_region` 的边界评审对象 `M-ea15841006d0`。
独立切点没有旧 VTYPE 输入。旧配置是解释指令的架构前提，不能用本次端口测试证明上游已建立该前态。
还需在整核上检查指令提交、VL CSR 和后继向量指令。

软件复现时，先令 x2=8，用非零 rs1 提供 AVL=1，执行普通 VSETVL 建立 e16,m1、VL=1。
确认旧配置合法，再执行 `vsetvl x0, x0, x2`。前后 VLMAX 都是 8，VL 应保持 1。
该软件序列是整核复验建议，未在本轮执行。

独立依据为 riscv/sail-riscv 的 `63268e3e764eba0fb5b2ae508a1ef15f25d35b33`，
`model/extensions/V/vext_vset_insts.sail` 中的 VSETVL 和 `execute_vsetvl_type`。
rd 和 rs1 同为 x0 时以旧 VL 作为 AVL，本例没有改变 SEW 与 LMUL 比值。
微操作来源见香山 `backend/vector/Decoder/DecodeChannel/VsetDecoder.scala` 第 90–91 行和
`backend/decode/opcode/Opcode.scala` 的 `uvset_vtypex_vll`。

## ToffeeUT 反例

UCAgent 2.7.2 的 `toffee-ut:ut` 工作流用 Picker 3.2.1、Verilator 5.020 和 uc-toffee 2.5.0 执行。
输入来自发布包中的 `VSetUnit.sv` 和 `VSetFuncUnit.sv`，未改写 RTL。
每组向量设置后执行一次 `Step(1)`，在输出有效时比较 VL 写回及类型广播。该模块无时钟。

固定 `io_in_valid=1`、`io_in_bits_ctrl_fuOpType=6`、`vlWen=1`、`rfWen=0`。
ROB 的 flag、value、isFormer 为 0、1、1，pdest 和 pdestVl 为 3 和 1，src_0 与 imm 清零。
按顺序输入下列组合，最后一组触发 `ScoreboardMismatch`。

| src_1 | 输入 vl | 前提 | 预期 res_data | 实测 res_data |
|---|---|---|---|---|
| 0xc0 | 0、1、8、16 | e8,m1 保持容量 | 各自输入值 | 各自输入值 |
| 0x08 | 1 | e16,m1 保持容量 | 1 | 0 |

最后一组的 `io_vtype_bits_illegal` 应为 0，波形中为 1。
`io_out_bits_res_data` 是 VL 结果，整数寄存器写使能关闭。

## 定位与关闭条件

- Scala 的 `backend/fu/wrapper/VSet.scala` 第 145–146 行使旧类型有效并连接 `in.ctrl.oldVType`。
- 发布的 `VSetUnit.sv` 第 52–54 行将旧类型有效位置 1，旧 vsew 和 vlmul 均固定为 0，即 e8,m1。
- `VSetFuncUnit.sv` 第 278–280 行在双零操作中检查容量。固定的旧容量为 16，新容量为 8，按位与为零，触发非法路径。此处只能定位到生成后的常量连接，常量最早引入的位置待查。

修复后应重复原例和 e8,m1 对照，补查不同 SEW/LMUL 但容量相同的合法切换，并在上级确认旧类型、VL 写使能及广播随同一事务传递。不同基线分别留证。
