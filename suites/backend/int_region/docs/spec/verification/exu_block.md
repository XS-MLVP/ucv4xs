
# ExuBlock 验证规格

## 行为划分与独立预期

本规格覆盖 `ExuBlock` 的固定执行通道和共享控制。VSet 的架构结果以 `ExuBlock/vext_vset_insts.sail.md` 为独立依据；其他执行单元目前缺少独立架构/协议合同，使用与 RTL 不同的软件运算公式或协议不变量作为候选 oracle，并在结果中保留 `inferred` 范围。身份、目的寄存器和写使能按输入事务建立，不从 DUT 返回值反推。

| 行为族 × 结果域 | 正常完成 | 边界/异常 | 取消、复位与交接 |
| --- | --- | --- | --- |
| 整数 ALU/BJU | `planned`：M-ALU-BASIC、M-BJU-TAKEN | `planned`：M-BJU-MISPREDICT | — |
| DIV/MUL | `planned`：M-DIV-U32、M-MUL-LOW | — | `planned`：M-FLUSH-CANCEL |
| I2F/BKU | `planned`：M-I2F-ZERO、M-BKU-CLZ | — | `planned`：M-CROSS-WAKEUP |
| VSet | `planned`：M-VSET-AVL-LT、M-VSET-AVL-EQ、M-VSET-AVL-GT、M-VSET-READVL | `planned`：M-VSET-ILLEGAL、M-VSET-PRESERVE-DEFAULT；`gap`：M-VSET-PRESERVE-OLD-CONFIG | — |
| 共享复位/握手 | `planned`：M-RESET-NO-RESIDUAL | — | `planned`：M-HANDSHAKE-READY |

未展开的操作码、异常位和加密子类保留为残余，不因矩阵有行就声明全覆盖。每个 `planned` 单元必须在真实 DUT 输出拍以 `ut_check` 比较；没有独立依据的非 VSet 结果在报告中保持 inferred 范围。

```yaml
kind: verification
dut: ExuBlock
behavior_matrix:
- id: M-ALU-BASIC
  scenario: SC-ALU-BASIC
  checkpoint: CK-ALU-BASIC
  outcome: ALU add 结果与写回元数据正确
  status: planned
- id: M-BJU-TAKEN
  scenario: SC-BJU
  checkpoint: CK-BJU
  outcome: beq 相等时 taken 且 resolve 身份正确
  status: planned
- id: M-BJU-MISPREDICT
  scenario: SC-BJU
  checkpoint: CK-BJU
  outcome: 预测不一致时产生匹配目标的重定向
  status: planned
- id: M-BJU-OPCODE
  scenario: SC-BJU
  checkpoint: CK-BJU
  outcome: bne/blt/bge/bltu/bgeu 的比较结果、重定向与 resolve 身份正确
  status: planned
- id: M-DIV-U32
  scenario: SC-DIV
  checkpoint: CK-DIV
  outcome: divu 商和事务身份正确
  status: planned
- id: M-DIV-SIGNED
  scenario: SC-DIV
  checkpoint: CK-DIV
  outcome: 有符号 64 位 div 商与事务身份正确
  status: planned
- id: M-DIV-REM
  scenario: SC-DIV
  checkpoint: CK-DIV
  outcome: 有符号 64 位 rem 余数与事务身份正确
  status: planned
- id: M-DIV-W
  scenario: SC-DIV
  checkpoint: CK-DIV
  outcome: 32 位有/无符号 div/rem 字宽结果、符号扩展与身份正确
  status: planned
- id: M-MUL-LOW
  scenario: SC-MUL
  checkpoint: CK-MUL
  outcome: 两条乘法通道低半结果与身份正确
  status: planned
- id: M-MUL-HIGH
  scenario: SC-MUL
  checkpoint: CK-MUL
  outcome: mulh/mulhsu/mulhu 高半结果与两条通道身份正确
  status: planned
- id: M-MUL-W
  scenario: SC-MUL
  checkpoint: CK-MUL
  outcome: mulw 低 32 位符号扩展结果与身份正确
  status: planned
- id: M-I2F-ZERO
  scenario: SC-I2F
  checkpoint: CK-I2F
  outcome: 整数零转换结果、写口和唤醒正确
  status: planned
- id: M-I2F-NONZERO
  scenario: SC-I2F
  checkpoint: CK-I2F
  outcome: 非零有符号 32/64 位整数到 FP16/FP32/FP64 结果与身份正确
  status: planned
- id: M-I2F-MOVE
  scenario: SC-I2F
  checkpoint: CK-I2F
  outcome: I2F move 路径按目标格式 NaN-boxing 且写口身份正确
  status: planned
- id: M-BKU-CLZ
  scenario: SC-BKU
  checkpoint: CK-BKU
  outcome: clz 结果与事务身份正确
  status: planned
- id: M-VSET-AVL-LT
  scenario: SC-VSET-LEGAL
  checkpoint: CK-VSET-LEGAL
  outcome: AVL 小于 VLMAX 时 VL=AVL
  status: planned
- id: M-VSET-AVL-EQ
  scenario: SC-VSET-LEGAL
  checkpoint: CK-VSET-LEGAL
  outcome: AVL 等于 VLMAX 时 VL=VLMAX
  status: planned
- id: M-VSET-AVL-GT
  scenario: SC-VSET-LEGAL
  checkpoint: CK-VSET-LEGAL
  outcome: AVL 大于 VLMAX 时按架构规则裁剪到 VLMAX
  status: planned
- id: M-VSET-IMMEDIATE
  scenario: SC-VSET-LEGAL
  checkpoint: CK-VSET-LEGAL
  outcome: vsetvli/vsetivli 立即数 vtype 与 AVL 得到正确 VL/vtype 输出
  status: planned
- id: M-VSET-ILLEGAL
  scenario: SC-VSET-LEGAL
  checkpoint: CK-VSET-LEGAL
  outcome: 非法 vtype 置 vill 且 VL 为零
  status: planned
- id: M-VSET-PRESERVE-DEFAULT
  scenario: SC-VSET-PRESERVE
  checkpoint: CK-VSET-PRESERVE
  outcome: 默认旧配置下 x0,x0 保持 VL 和比例检查正确
  status: planned
- id: M-VSET-PRESERVE-OLD-CONFIG
  scenario: SC-VSET-PRESERVE-NONDEFAULT
  checkpoint: CK-VSET-PRESERVE
  outcome: 非默认旧 vtype 的 x0,x0 保持行为
  status: gap
  reason: 顶层没有 oldVType 输入，VSetUnit 将旧 vtype 固定为零；需上层提供同事务旧配置或补观察接口
- id: M-VSET-READVL
  scenario: SC-VSET-READVL
  checkpoint: CK-VSET-READVL
  outcome: read-vl 返回当前 VL 且无配置写副作用
  status: planned
- id: M-FLUSH-CANCEL
  scenario: SC-FLUSH
  checkpoint: CK-FLUSH
  outcome: 匹配 ROB 的 DIV 被取消且后续事务不受影响
  status: planned
- id: M-CROSS-WAKEUP
  scenario: SC-CROSS
  checkpoint: CK-CROSS
  outcome: I2F 写浮点事务产生对应唤醒，对照事务不产生唤醒
  status: planned
- id: M-RESET-NO-RESIDUAL
  scenario: SC-RESET-HANDSHAKE
  checkpoint: CK-RESET-HANDSHAKE
  outcome: 复位释放后无旧事务输出
  status: planned
- id: M-HANDSHAKE-READY
  scenario: SC-RESET-HANDSHAKE
  checkpoint: CK-RESET-HANDSHAKE
  outcome: ready/valid 只接受一次且后续单事务结果正确
  status: planned
- id: M-ALU-SUB
  scenario: SC-ALU-EXTENDED
  checkpoint: CK-ALU-BASIC
  outcome: ALU sub 结果与写回元数据正确
  status: planned
- id: M-ALU-AND
  scenario: SC-ALU-EXTENDED
  checkpoint: CK-ALU-BASIC
  outcome: ALU and 结果与写回元数据正确
  status: planned
- id: M-ALU-SLL
  scenario: SC-ALU-EXTENDED
  checkpoint: CK-ALU-BASIC
  outcome: ALU sll 结果与写回元数据正确
  status: planned
- id: M-BKU-CTZ
  scenario: SC-BKU-COUNT
  checkpoint: CK-BKU
  outcome: BKU ctz 结果与事务身份正确
  status: planned
- id: M-BKU-CPOP
  scenario: SC-BKU-COUNT
  checkpoint: CK-BKU
  outcome: BKU cpop 结果与事务身份正确
  status: planned
- id: M-BKU-CLMUL
  scenario: SC-BKU-COUNT
  checkpoint: CK-BKU
  outcome: BKU clmul 结果与事务身份正确
  status: planned
- id: M-BKU-CLMULH
  scenario: SC-BKU-COUNT
  checkpoint: CK-BKU
  outcome: BKU clmulh 高半无进位乘积结果与事务身份正确
  status: planned
- id: M-BKU-CLMULR
  scenario: SC-BKU-COUNT
  checkpoint: CK-BKU
  outcome: BKU clmulr 反向无进位乘积结果与事务身份正确
  status: planned
- id: M-BKU-XPERMN
  scenario: SC-BKU-COUNT
  checkpoint: CK-BKU
  outcome: BKU xpermn 半字节置换结果与事务身份正确
  status: planned
- id: M-BKU-XPERMB
  scenario: SC-BKU-COUNT
  checkpoint: CK-BKU
  outcome: BKU xpermb 字节置换与越界选择器清零结果正确
  status: planned
- id: M-ALU-PIPES
  scenario: SC-ALU-EXTENDED
  checkpoint: CK-ALU-BASIC
  outcome: ALU1/ALU2 通道全宽操作结果与 ROB/目的元数据正确
  status: planned
- id: M-I2F-ROUNDING
  scenario: SC-I2F
  checkpoint: CK-I2F
  outcome: 非精确/溢出转换结果、fflags 与合法舍入模式正确
  status: planned
- id: M-BJU-METADATA
  scenario: SC-BJU
  checkpoint: CK-BJU
  outcome: 高 PC/目标位与 ROB/FTQ 元数据重定向及 resolve 正确
  status: planned
- id: M-CROSS-F2I
  scenario: SC-CROSS
  checkpoint: CK-CROSS
  outcome: F2I 跨区输入有效时按身份转发数据与目的寄存器
  status: planned
- id: M-BKU-CLZ-COUNT
  scenario: SC-BKU-COUNT
  checkpoint: CK-BKU
  outcome: clz 边界（1<<23、1<<47）与 clz(0)=64 计数结果与身份正确
  status: planned
scenarios:
- id: SC-ALU-BASIC
  requirement: FC-ALU-BASIC
  stimulus: 在 io_in_0_0 送入合法 add 操作，源操作数取 0x123456789abcdef0 与 0x0000000011111111，ROB 和 pdest 唯一
  expected: 结果为 0x12345678acccd001，toIntRf_valid 有效，pdest 与 ROB 身份匹配且无多余响应
  oracle: Python 无符号 64 位加法，与 RTL 实现无关；操作码注释来自 ExuBlock/Opcode.scala.md，依据范围 inferred
  completion: 在 io_out_0_0_valid 拍比较结果与身份；有限窗口内只出现一次目标事务
  status: active
- id: SC-BJU
  requirement: FC-BJU
  stimulus: 在 io_in_0_1 送入 beq 预测 taken/not-taken 样本，bne/blt/bge/bltu/bgeu 合法比较样本，以及携带高 PC/目标位、符号扩展负立即数和 robIdx_flag/isFormer/ftqIdx_flag/ftqIdx_value/ftqOffset
    元数据的样本；PC、立即数和 FTQ 身份唯一
  expected: 各样本 taken 与独立比较结果一致；预测不一致时 mispredict=1、target=PC+imm，redirect 与 resolve 的 PC/目标/ROB/FTQ 字段匹配输入身份
  oracle: 独立整数相等/有符号/无符号比较与 PC+sign-extended imm；操作码依据 ExuBlock/Opcode.scala.md，依据范围 inferred
  completion: 对每次 io_out_0_1_valid 与 io_toFrontendBJUResolve_0_valid 比较，等待全部样本结清
  status: active
- id: SC-DIV
  requirement: FC-DIV
  stimulus: 等待 io_in_1_0_ready 后依次送入 divu、div、rem、divw、remw、divuw、remuw 合法样本，含全宽源操作数、pdest bit7 以及 robIdx_flag/isFormer 元数据样本；使用唯一
    ROB/pdest
  expected: 输出分别匹配独立商/余数结果，toIntRf_valid 有效、pdest 和 ROB 身份（含 robIdx_flag/isFormer）与输入相同，W 操作按 32 位符号扩展
  oracle: Python 截断向零有符号/无符号整数除法和余数运算；操作码依据 ExuBlock/Opcode.scala.md，依据范围 inferred
  completion: 在每次被接受后的有界执行窗口内观察到一次 io_out_1_0_valid 并比较全部字段
  status: active
- id: SC-MUL
  requirement: FC-MUL
  stimulus: 在 io_in_4_0 与 io_in_5_0 送入 mul 低半样本，以及 mulh/mulhsu/mulhu/mulw 高半与字宽样本，ROB/pdest 不同
  expected: 低 64 位、高 64 位与 32 位符号扩展乘积分别匹配独立整数乘法结果，通道间不串线
  oracle: Python 64/128 位有符号/无符号乘法并截取对应半区；操作码依据 ExuBlock/Opcode.scala.md，依据范围 inferred
  completion: 分别等待 io_out_4_0_valid、io_out_5_0_valid，比较结果与各自身份并检查无额外响应
  status: active
- id: SC-I2F
  requirement: FC-I2F
  stimulus: 在 io_in_2_0 送入整数零转换、非零有符号 32/64 位整数到 FP16/FP32/FP64 的精确与非精确/溢出转换样本（含 RTZ 合法舍入模式与高结果位样本），以及 FP32 NaN-boxing move
    路径样本；fpWen=1、唯一 pdest/ROB
  expected: 转换结果匹配独立 IEEE-754 编码与 RISC-V NaN-boxing，精确样本 fflags=0、非精确置 NX、溢出置 OF|NX，move 路径保留低 32 位并高位填 1，写口与身份正确
  oracle: Python struct 的 IEEE-754 FP16/FP32/FP64 编码、RISC-V 舍入模式与 fflags 语义及固定 NaN-boxing；move 编码依据 I2F RTL 线索，依据范围 inferred
  completion: 在 io_out_2_0_valid 拍比较结果、fflags、写口和唤醒；有限窗口内只完成一次
  status: active
- id: SC-BKU
  requirement: FC-BKU
  stimulus: 在 io_in_3_0 送入合法 clz 操作，源操作数取 0x0001000000000000，唯一 ROB/pdest
  expected: 结果 15（64 位字中从 MSB 起有 15 个前导零）、toIntRf_valid 有效、pdest 与 ROB 身份匹配
  oracle: 独立二进制前导零计数（64 位中首个 1 位于 bit 48）；依据范围 inferred
  completion: 在 io_out_3_0_valid 拍比较并等待响应结清
  status: active
- id: SC-VSET-LEGAL
  requirement: FC-VSET-LEGAL
  stimulus: 在 io_in_3_0 送入合法 vsetvl，覆盖当前绑定推得的 e32,m1 VLMAX=4 下 AVL=3/4/5、合法配置字段及一个保留编码；另送入 vsetvli/vsetivli 立即数 vtype 与 AVL
    样本（含 e8/e16/e32/e64、m1/m2/m4、vta/vma 与非法保留编码）；携带唯一 pdest/pdestVl/ROB
  expected: 当前 VLEN=128 绑定下各合法 vtype 的 VLMAX 与 AVL 裁剪结果符合 Sail 规则；非法 vtype 得 vill=1、VL=0，其余字段按 Sail 输出。VLEN=128 目前由 RTL 映射推断，上游参数合同确认前不作为
    confirmed 参数
  oracle: ExuBlock/vext_vset_insts.sail.md 的 execute_vsetvl_type/calculate_new_vl 独立计算；confirmed 仅限匹配操作，VLEN 参数范围仍为 inferred
  completion: 每个 io_out_3_0_valid 拍同时比较 VL、vtype 和写口；全部样本均到达并结清
  status: active
- id: SC-VSET-PRESERVE
  requirement: FC-VSET-PRESERVE
  stimulus: 在可由默认旧配置代表的 e8,m1 前态下，通过 io_in_3_0 送入 x0,x0 且保持 LMUL/SEW 比例的合法配置，当前 VL 取 1
  expected: 合法时保持 VL=1、vill=0，VType 字段更新为新配置
  oracle: ExuBlock/vext_vset_insts.sail.md 的 VSETVLI/VSETVL x0,x0 固定 VLMAX 条款
  completion: 对可表示的默认旧配置样本比较 VL 和 VType；该完成不关闭非默认旧配置缺口
  status: active
- id: SC-VSET-PRESERVE-NONDEFAULT
  requirement: FC-VSET-PRESERVE
  stimulus: 计划在旧 vtype=e16,m1、当前 VL=1 时送入 x0,x0 操作，但当前顶层没有 oldVType 输入
  expected: 按 Sail 必须基于 e16,m1 的旧 VLMAX 检查比例并保留 VL；当前无法把该前态传入 DUT
  oracle: ExuBlock/vext_vset_insts.sail.md#execute-vsetvl-type
  completion: 暴露旧 vtype 或提供同身份上层前态证据后，才能重跑并关闭
  status: deferred
  reason: 顶层缺少 oldVType 输入且 VSetUnit 将其固定为零；不能把该缺口算作 PASS
- id: SC-VSET-READVL
  requirement: FC-VSET-READVL
  stimulus: 在 io_in_3_0 送入 read-vl 类操作，当前 VL 输入取 0x2a/0x55/0x80/0x01，使用唯一 pdest/pdestVl/ROB
  expected: 返回对应 VL，不产生 VType 配置更新或 VL 写回
  oracle: 当前 VL 的直接架构读回语义与 ExuBlock/Opcode.scala.md 的 read-vl 编码线索；依据范围 inferred
  completion: 在 io_out_3_0_valid 拍比较返回值和写使能，观察窗口内无配置更新
  status: active
- id: SC-FLUSH
  requirement: FC-FLUSH
  stimulus: 在 ALU1 接受一个 divu 事务后、结果完成前，发送 level=0 且 ROB 匹配的 flush；随后送入不同 ROB 的 divu
  expected: 被取消 ROB 不产生有效输出；后续不同 ROB 按独立商完成
  oracle: 取消边界不变量和独立除法 oracle；取消细节依据范围 inferred
  completion: 持续观察到后续事务输出且被取消 ROB 在完成窗口内无有效响应
  status: active
- id: SC-CROSS
  requirement: FC-CROSS
  stimulus: 在 io_in_2_0 送入 fpWen=1 的合法 I2F 零转换，随后送入 fpWen=0 的对照事务；另驱动 io_cross_F2IDataIn_valid/pdest/data 合法跨区输入并保持对应输出窗口
  expected: 仅 fpWen=1 事务产生 io_cross_I2FWakeupOut_valid=1 且 pdest 一致；对照事务不唤醒；F2I 跨区输入在输出有效拍按身份转发 pdest 与 data，撤销后无残留响应
  oracle: 顶层 I2F 唤醒选择合同、输入身份保持与跨区数据直通不变量；依据范围 inferred
  completion: 在对应输入/输出有效窗口核对唤醒、pdest/data 与残留静默并等待输出结清
  status: active
- id: SC-RESET-HANDSHAKE
  requirement: FC-RESET-HANDSHAKE
  stimulus: 在流水存在事务时施加 reset；释放后先保持输入无效若干拍，再分别送入 ALU0 与 ALU1 合法单事务
  expected: 复位释放后无旧事务有效输出；ready 通道只在 ready&&valid 同拍接受一次，后续两笔结果和身份正确
  oracle: 复位清除临时有效状态与输入/输出事务身份不变量；依据范围 inferred
  completion: 无残留窗口结束，两笔后续事务各自完成且总响应数等于输入数
  status: active
- id: SC-ALU-EXTENDED
  requirement: FC-ALU-BASIC
  stimulus: 在 io_in_0_0 依次送入合法 sub、and、sll（移位 63/33/0）操作，在 io_in_3_0 的共享 ALU3 路径送入合法 and 操作，并在 io_in_1_0/io_in_2_0 送入全宽 ALU
    and/add 操作；携带唯一 ROB/pdest 及 robIdx_flag/isFormer 元数据
  expected: 分别得到独立 64 位减、按位与、逻辑左移、加法结果，写使能、robIdx_flag、isFormer 和身份匹配
  oracle: Python 整数运算与移位掩码，不读取 DUT；操作码依据 ExuBlock/Opcode.scala.md，依据范围 inferred
  completion: 每次在对应 io_out_valid 拍比较首个响应并结清全部样本
  status: active
- id: SC-BKU-COUNT
  requirement: FC-BKU
  stimulus: 在 io_in_3_0 依次送入合法 ctz、cpop（含高 32 位 24 个 1 的计数样本）、clz（含 1<<23、1<<47 与 0 边界样本）、clmul、clmulh、clmulr、xpermn、xpermb
    操作，源操作数取可独立计算的位模式并携带唯一 ROB/pdest
  expected: 各操作分别得到独立位计数（含 clz(0)=64）、64/128 位无进位乘积对应切片、半字节/字节置换（xpermb 越界选择器输出字节清零）结果，写使能和身份匹配
  oracle: Python 位计数、GF(2) 无进位乘法和半字节/字节置换独立计算；操作码依据 ExuBlock/Opcode.scala.md，依据范围 inferred
  completion: 每次在 io_out_3_0_valid 拍比较首个响应并结清全部样本
  status: active
```

## 完成义务与残余

全部 `planned` 单元必须在当前 DUT 的真实原生运行中到达并通过 `ut_check`；任一合法样本失败都保留 FAIL，不能因其他场景通过而删除。`M-VSET-PRESERVE-OLD-CONFIG` 由于缺少旧 vtype 输入保持 gap，非默认旧配置不能宣称通过。除 VSet 匹配条款外，其他场景的 oracle 为软件候选公式，合同依据仍为 inferred；即使动态结果一致，也只能报告有限范围内的行为一致性，不能关闭独立合同缺口。

## 退出与残余

硬件通过要求所有 active 场景和 planned 单元真实执行、无开放 FAIL、独立依据足够且功能覆盖目标满足。报告交付要求如实列出真实构建、运行节点、PASS/FAIL、未执行/未观察范围和 CASE 位置。当前明确残余包括：非默认 oldVType 不可输入、CSR/Fence 内部状态未证明、jump/link 与非 VSet 操作全集未展开、异常元数据导出不完整以及非 VSet 独立合同缺失。

2026-12-27 的 UCAgent `toffee-ut:ut` 全量运行
`20261227T041809Z-6c0d2b8b` 为 36/36 PASS，功能覆盖 8 组/56 bin 达 100%；但原生
line/branch/toggle 分别为 79.20%/57.65%/64.95%，仍有 63,780 个零点和 10,113 个
gap 组。`I2F FLI` 缺少立即数编码/表常数合同，Mul 内部部分积位与 clock-gate TE
缺少独立观察或合同，流程因此停在阶段 35 并保持 `INCOMPLETE`。该残余见
[EXUBLOCK-COVERAGE-CONTRACT](../../bugs/open/EXUBLOCK-COVERAGE-CONTRACT.md)。
