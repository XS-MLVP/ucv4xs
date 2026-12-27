
# ExuBlock 设计规格

## 本次对象与版本

本次验证对象为 `ExuBlock`，生成顶层文件为 `ExuBlock/rtl/ExuBlock.sv`，基线标识为 `public-9b0eeb0a5 DefaultConfig`。输入盘点确认工程入口为 `ut_project/`，环境文件为 `ut_project/env/__init__.py`，用例目录为 `ut_project/tests/`，仿真器与完整源码清单由运行配置中的 Verilator 构建配方给出。

顶层在本次配置中实例化九个执行单元：`ALU0`（ALU/CSR/Fence/Link）、`BJU0`、`ALU1`（ALU/Div）、`BJU1`、`ALU2`（ALU/I2F）、`BJU2`、`ALU3`（ALU/BKU/VSet）、`ALU4`（ALU/Mul）和 `ALU5`（ALU/Mul）。每个执行单元具有固定输入槽和对应输出通道；顶层还传递 flush、CSR/Fence、向量配置、跨整数/浮点数据与唤醒以及前端分支解析接口。上述实例及连接来自生成 RTL，属于实现盘点，不单独构成已确认需求。

## 资料与依据边界

| 资料 | 可支持的结论 | 不能支持的结论 |
| --- | --- | --- |
| `ExuBlock/README.md` | 指定本次 DUT、基线及先评审后验证的交付要求 | 不定义逐项功能语义 |
| `ExuBlock/design.md` | 确认逻辑身份 `int_region/exu_block`、切点、父实例样本和 DefaultConfig 配置身份 | 正文中的接口、合法域与行为合同仍为待评审草稿 |
| `ExuBlock/chisel.md` | 提供 `ExuBlock` 及 `ExuBlockIO` 的内部设计意图和层次连接 | 明确声明不能替代独立协议预期 |
| `ExuBlock/FuType.scala.md`、`ExuBlock/Opcode.scala.md`、`ExuBlock/package.scala.md` | 提供功能单元、操作码和字段编码的内部参考 | 明确声明只代表内部编码和设计意图，不能自动确认外部合同 |
| `ExuBlock/vext_vset_insts.sail.md` | 对已匹配的 VSETVLI/VSETVL/VSETIVLI 操作提供独立 Sail 架构语义，包括合法域、`vill`、VL 计算与写回结果 | 不定义本 DUT 的内部时序，也不证明其他执行单元或全部向量扩展 |
| `ExuBlock/vset-investigation.md` | 记录 VSet 定向调查假设、操作码线索和候选检查点 | 明确声明是调查材料而非设计签核结果 |
| `ExuBlock/verification.md` | 说明当前为显式失败骨架、尚未完成真实环境或验证 | 不提供 PASS 证据 |

因此，本轮只有与 Sail 精确匹配的 VSet 功能点可标为 `confirmed`。其他执行单元、flush/redirect、CSR/Fence、跨区唤醒和父级接口在没有独立行为合同的情况下只能标为 `inferred` 或 `open`；推断结果可用于暴露疑点，但不能替代独立 oracle 或宣称完整硬件验收通过。

## 责任边界与外部前提

`ExuBlock` 负责把各固定输入槽的指令事务送入对应执行单元，完成本层执行后形成带 ROB 身份、目的寄存器标识、结果写口和分支重定向信息的事务，并按配置传递 flush、向量状态及跨区通信。输入侧的生产者负责指令合法性、操作数就绪、来源编码、源值与旁路一致性；输出侧的 ROB、物理寄存器堆、向量寄存器堆、前端分支单元和 CSR 状态机负责消费这些结果并处理体系结构提交。跨模块 CSR 状态、父级重定向仲裁、存储器协议及整核正确性不属于本层单独证明范围。

合法激励必须满足对应通道的生产者编码、固定槽功能集合、复位/flush 边界和时钟握手前提。未知或违反生产者合同的编码不会被当作正常功能反例；端口压力与生产可达压力分别记录。对没有独立来源确定的边界，必须在功能点中保持 `open` 并写明需要的确认资料，不能因 RTL 有某条分支就视作合同。

## 主要风险

- 输入资料明确缺少完整接口和微架构行为合同，除匹配的 VSet 架构语义外，多数预期只能从内部设计意图或生成 RTL 推断。
- 顶层包含九个并行执行通道以及大量 CSR、重定向和跨区字段，通道固定映射、同拍并发和共享控制广播容易漏检或误驱动。
- 顶层可见结果只覆盖本层输出，CSR 内部状态、提交、物理寄存器堆和前端消费不在当前切点内；消费者需要的字段若未导出，只能登记观察缺口。
- 生成 RTL 附带大量未被当前执行路径使用的 CSR 子模块；只观察顶层端口时不能把内部连线或代码可达性当作动态功能证据。
- `vset-investigation.md` 指向一个需要区分 `x0,x0` 保留配置与普通 VL 计算的具体边界，必须用独立 Sail 语义和成对合法样本核验。

## 接口与功能要求

顶层包含九个固定执行通道：`io_in_0_0`/`io_out_0_0` 为 ALU0（ALU/CSR/Fence/Link），`io_in_0_1`/`io_out_0_1` 为 BJU0，`io_in_1_0`/`io_out_1_0` 为 ALU1（ALU/Div），`io_in_1_1`/`io_out_1_1` 为 BJU1，`io_in_2_0`/`io_out_2_0` 为 ALU2（ALU/I2F），`io_in_2_1`/`io_out_2_1` 为 BJU2，`io_in_3_0`/`io_out_3_0` 为 ALU3（ALU/BKU/VSet），`io_in_4_0`/`io_out_4_0` 与 `io_in_5_0`/`io_out_5_0` 为 ALU4/ALU5（ALU/Mul）。仅 ALU0 与 ALU1 导出输入 `ready`；其余输入槽在当前顶层以 `valid` 驱动。所有通道共享 `clock`、`reset` 与 `io_flush_*`，并共享 CSR、Fence、跨区及向量配置相关端口。

下表先记录已确认或可从实现/内部编码推断的功能要求。`confirmed` 只用于与 Sail 匹配的 VSet 架构语义；其余条目是候选合同，下一动作均需补充独立行为合同或生产/消费接口确认。

```yaml
kind: design
dut: ExuBlock
behavior_groups:
  - id: FG-ALU-BASIC
    behavior: 固定整数 ALU 通道计算算术、逻辑、移位和比较结果，并保持写回元数据
    source: ExuBlock/Opcode.scala.md
    responsibility: ExuBlock 的整数 ALU 子路径；不负责源操作数就绪、寄存器堆提交或旁路仲裁
    requirements: [FC-ALU-BASIC]
  - id: FG-BJU
    behavior: 固定分支通道比较源操作数，生成 taken、目标、mispredict 与重定向/resolve 信息
    source: ExuBlock/rtl/BranchUnit.sv
    responsibility: ExuBlock 的三条 BJU 路径；父级重定向仲裁和前端取指不属于本层
    requirements: [FC-BJU]
  - id: FG-DIV
    behavior: ALU1 在 ready/valid 允许时执行整数除法/余数运算并返回原事务身份
    source: ExuBlock/rtl/DivUnit.sv
    responsibility: ExuBlock 的 ALU1 DIV/REM 执行路径；除法结果消费和提交由上层承担
    requirements: [FC-DIV]
  - id: FG-MUL
    behavior: ALU4/ALU5 执行整数乘法并输出指定半宽或字宽结果
    source: ExuBlock/rtl/MulUnit.sv
    responsibility: ExuBlock 的两条乘法路径；操作数准备和结果提交由上层承担
    requirements: [FC-MUL]
  - id: FG-I2F
    behavior: ALU2 执行整数转浮点并产生结果、异常标志和跨区唤醒
    source: ExuBlock/rtl/ExeUnitImp_4.sv
    responsibility: ExuBlock 的 I2F 子路径与导出唤醒；浮点寄存器堆和异常 CSR 更新由上层承担
    requirements: [FC-I2F]
  - id: FG-BKU
    behavior: ALU3 执行位操作/加密操作，并在 VSet 操作上返回 VL/VType 结果
    source: ExuBlock/rtl/Bku.sv
    responsibility: ExuBlock 的 BKU 子路径；不负责向量配置 CSR 的体系结构持久化
    requirements: [FC-BKU]
  - id: FG-VSET
    behavior: 按匹配的 RVV VSET 语义计算 VL/vtype，区分普通计算、x0/x0 保持旧配置和 read-VL
    source: ExuBlock/vext_vset_insts.sail.md
    responsibility: ExuBlock 的 VSet 计算与导出结果；上游必须提供合法旧 vtype/VL 前态，CSR 更新和整核语义由上层承担
    requirements: [FC-VSET-LEGAL, FC-VSET-PRESERVE, FC-VSET-READVL]
  - id: FG-CONTROL
    behavior: 共享 flush 取消、跨区转发、复位释放和输入/输出握手按事务身份一致工作
    source: ExuBlock/rtl/ExuBlock.sv
    responsibility: ExuBlock 的共享控制与导出交接；父级仲裁、ROB 提交和跨模块状态机不属于本层
    requirements: [FC-FLUSH, FC-CROSS, FC-RESET-HANDSHAKE]
requirements:
  - id: FC-ALU-BASIC
    statement: 固定 ALU 通道对合法整数 ALU 操作码计算 64 位结果，并保持输入 ROB 身份、pdest 和写使能语义
    precondition: 输入来自对应固定执行槽的生产者，操作码属于该槽登记的 ALU 操作集合，源值与旁路一致
    observation: 对应 io_out_*_bits_toIntRf_bits、toIntRf_valid、pdest 与 toRob_* 身份字段
    timing: 有效事务按通道固定执行时序输出，结果只对应被接受的输入事务
    source: ExuBlock/Opcode.scala.md#AluOpcodes
    basis: inferred
    next_action: 取得独立整数 ALU/写回协议合同并核对每类操作码的位宽、截断和符号扩展规则；同时对照 ExuBlock/rtl/AluDataModule.sv
  - id: FC-BJU
    statement: 固定 BJU 通道按合法分支比较结果产生 taken/mispredict、目标地址、重定向及前端 resolve 信息
    precondition: 输入满足 BJU 生产者合同，pc、立即数、预测信息与源操作数来自同一事务
    observation: 对应 io_out_*_bits_redirect_*、io_toFrontendBJUResolve_* 及 ROB 身份字段
    timing: 仅在输入有效且完成本层计算时给出对应 resolve/redirect，分支方向与目标属于同一拍结果
    source: ExuBlock/rtl/BranchUnit.sv
    basis: inferred
    next_action: 取得 BJU/前端 resolve 合同，确认有符号/无符号比较、PC 扩展、预测匹配和重定向优先级
  - id: FC-DIV
    statement: 固定 ALU1 通道在 busy/ready 允许时完成合法 DIV/REM 操作，并输出商或余数及原事务身份
    precondition: 输入满足 ALU1 的 DIV/REM 生产合同，操作数宽度、符号和商/余数选择符合操作码编码
    observation: io_in_1_0_ready、io_out_1_0_valid、io_out_1_0_bits_toIntRf_*、pdest 与 ROB 身份
    timing: 仅当 ready 与 valid 同拍时接受；结果在有限执行窗口内输出，flush 可取消未完成事务
    source: ExuBlock/rtl/DivUnit.sv
    basis: inferred
    next_action: 取得除法器接口合同，确认除零、溢出、有符号边界、固定延迟和 flush 取消条件
  - id: FC-MUL
    statement: 固定 ALU4/ALU5 通道对合法 MUL 操作产生低半、高半或字宽结果，并保持事务身份
    precondition: 输入满足 MUL 生产者合同，操作码属于当前配置支持的 MUL 集合
    observation: io_out_4_0 与 io_out_5_0 的 toIntRf_bits、toIntRf_valid、pdest、toRob 身份
    timing: 输入有效后按乘法流水窗口产生结果，连续事务不得互相覆盖元数据
    source: ExuBlock/rtl/MulUnit.sv
    basis: inferred
    next_action: 取得乘法器/写回合同，确认有符号/无符号高半、字宽截断和流水延迟
  - id: FC-I2F
    statement: 固定 ALU2 通道对合法整数转浮点操作产生浮点结果、异常标志和正确的目的寄存器类别
    precondition: 输入满足 I2F 生产者合同，源整数宽度、目标浮点格式、舍入模式与异常控制合法
    observation: io_out_2_0_bits_toFpRf_*、toIntRf_*、fflags/fflagsWen、pdest、ROB 身份及 io_cross_I2FWakeupOut_*
    timing: 结果与标志对应同一输入事务；唤醒输出只针对有效且写浮点寄存器的 I2F 事务
    source: ExuBlock/rtl/ExeUnitImp_4.sv
    basis: inferred
    next_action: 取得 I2F 转换、舍入与异常合同，并确认与浮点寄存器堆和跨区唤醒消费者的字段约定
  - id: FC-BKU
    statement: 固定 ALU3 通道对合法位操作/加密操作产生指定整数结果，并保持原事务写回元数据
    precondition: 输入满足 ALU3 的 BKU 操作集合，操作数、立即数和目的寄存器编码合法
    observation: io_out_3_0_bits_toIntRf_*、pdest 与 toRob 身份字段
    timing: 结果与写回有效位、ROB 身份和目的寄存器对应同一输入事务
    source: ExuBlock/rtl/Bku.sv
    basis: inferred
    next_action: 取得 BKU 位操作/加密合同，确认支持集合、位宽截断、加密立即数和结果语义
  - id: FC-VSET-LEGAL
    statement: 对合法的 VSETVLI、VSETVL、VSETIVLI 输入，按目标 SEW/LMUL、AVL 和保留位规则计算 VL 与 vtype，非法 vtype 设置 vill 且 VL 为零
    precondition: 指令属于匹配 Sail 条款的 RVV VSET 操作，源 AVL、vtype 编码、立即数和当前有效 vtype 前态满足架构合同
    observation: io_out_3_0_bits_toIntRf_bits 的 VL、io_out_3_0_bits_toVlRf_bits、io_vtype_valid/bits_illegal/vma/vta/vsew/vlmul
    timing: 在对应 VSet 事务的有效输出拍同时比较 VL 和 vtype 字段；无效配置不得产生有效 VL 写回
    source: ExuBlock/vext_vset_insts.sail.md#execute-vsetvl-type
    basis: confirmed
  - id: FC-VSET-PRESERVE
    statement: 当 VSETVLI/VSETVL 使用 rs1=x0 且 rd=x0 时，必须按旧有效 vtype 检查 LMUL/SEW 比例，并在合法时保留当前 VL 且更新目标 vtype
    precondition: 存在合法旧 vtype 和当前 VL，输入为匹配 Sail 条款的 rs1=x0、rd=x0 操作
    observation: io_out_3_0_bits_toIntRf_bits、io_out_3_0_bits_toVlRf_*、io_vtype_*；同时需要核对旧 vtype 是否被本层接收
    timing: 结果必须基于旧 vtype 与当前 VL 的同一前态计算，不能把旧 vtype 默认为零配置
    source: ExuBlock/vext_vset_insts.sail.md#execute-vsetvl-type
    basis: confirmed
  - id: FC-VSET-READVL
    statement: read-vl 类 VSet 操作返回当前 VL 而不改写配置状态
    precondition: 输入操作码属于 VSet read-VL 类，当前 VL 与事务合法
    observation: io_out_3_0_bits_toIntRf_bits 与 io_vtype_valid/相关写使能
    timing: 在读 VL 事务的有效输出拍返回当前 VL，不产生不应有的配置更新
    source: ExuBlock/rtl/VSetUnit.sv
    basis: inferred
    next_action: 取得 read-VL 操作与顶层写口合同，确认 read-vl 的 opcode 映射和副作用边界
  - id: FC-FLUSH
    statement: 有效 flush 根据 level 与 ROB 身份取消匹配或更晚的在途事务，取消后不得产生有效写回或重定向
    precondition: flush 信号来自合法重定向/取消生产者，ROB 身份与在途事务匹配
    observation: 被取消事务对应通道的 io_out_*_valid、写使能、redirect 和后续新事务输出
    timing: 取消边界以 flush 生效拍及其后的流水状态为准；被取消事务不得在后续拍恢复
    source: ExuBlock/rtl/DivUnit.sv
    basis: inferred
    next_action: 取得 flush/redirect 合同，确认 level 含义、边界 ROB 比较、同拍输入/输出优先级及取消后的恢复
  - id: FC-CROSS
    statement: 跨整数/浮点区域的 I2F wakeup、F2I 数据输入与相关输出按有效事务身份转发，不得混用不同 ROB 或目的寄存器
    precondition: 跨区生产者提供合法 valid/pdest/data，目标 EXU 处于对应执行路径
    observation: io_cross_I2FWakeupOut_*、io_cross_F2IDataIn_* 对 io_out_2_0/io_out_3_0 的对应关系
    timing: 跨区信号与源事务有效窗口对齐，消费者未接受时按接口合同保持或取消
    source: ExuBlock/rtl/ExuBlock.sv
    basis: inferred
    next_action: 取得跨区握手与身份保持合同，确认 F2I 输入进入哪个执行单元及其取消边界
  - id: FC-RESET-HANDSHAKE
    statement: 复位后执行单元的临时有效状态不向外部产生伪事务；有 ready 的输入只在 ready&&valid 时接受，所有输出字段保持事务身份
    precondition: 复位从合法时钟沿施加；输入符合通道 valid 与操作数前提
    observation: 复位释放后的 io_out_*_valid/写使能，io_in_0_0_ready/io_in_1_0_ready，以及输出 ROB/pdest/结果字段
    timing: 复位期间及释放后的有限观察窗口内无残留事务；接收沿和输出沿按对应执行单元时序
    source: ExuBlock/rtl/ExuBlock.sv
    basis: inferred
    next_action: 取得顶层握手和复位合同，确认各通道 ready/valid、无 ready 通道的接受规则及复位释放后的首事务约束
checkpoints:
  - id: CK-ALU-BASIC
    requirement: FC-ALU-BASIC
    stimulus: 在 ALU0 固定槽依次送入 add/sub/and/sll 的合法操作码、不同源操作数和唯一 ROB/pdest
    observation: 在对应 io_out_0_0_valid 有效拍采样 toIntRf_valid/bits、pdest 与 toRob 身份
    comparison: 用不读取 DUT 的整数运算 oracle 比较结果，并逐字段核对写使能和事务身份；在有限窗口内无多余响应
  - id: CK-BJU
    requirement: FC-BJU
    stimulus: 在 BJU0 送入 beq 的 taken/not-taken、预测一致/不一致合法样本，带唯一 ROB、PC、立即数和预测目标
    observation: 在 io_out_0_1_valid 与 io_toFrontendBJUResolve_0_valid 同事务拍采样 redirect 与 resolve 字段
    comparison: 用独立分支比较和 PC+imm 公式核对 taken、mispredict、pc/target 与 ROB/FTQ 身份；不匹配预测必须产生对应重定向
  - id: CK-DIV
    requirement: FC-DIV
    stimulus: 在 io_in_1_0_ready 与 valid 同拍送入合法 divu 操作数，记录被接受事务
    observation: 等待 io_out_1_0_valid，采样结果、pdest、ROB 身份和写使能
    comparison: 与独立无符号除法 oracle 比较商和元数据；限定执行窗口内必须完成一次且只完成一次
  - id: CK-MUL
    requirement: FC-MUL
    stimulus: 在 ALU4 和 ALU5 分别送入合法 mul 操作数，使用不同 ROB/pdest 身份
    observation: 在各自 io_out_4_0/io_out_5_0_valid 拍采样结果和元数据
    comparison: 与独立 64 位低半乘法 oracle 比较并核对 ROB/pdest；两个通道结果不得串线或覆盖
  - id: CK-I2F
    requirement: FC-I2F
    stimulus: 在 io_in_2_0 送入合法 I2F 操作，选择可独立计算的整数到浮点边界值及合法舍入模式
    observation: 在 io_out_2_0_valid 拍采样 toFpRf、toIntRf、fflags/fflagsWen、pdest、ROB，并核对 I2FWakeupOut
    comparison: 与独立 IEEE-754 转换 oracle 比较位模式、标志和写口类别；唤醒仅在写浮点结果有效时出现
  - id: CK-BKU
    requirement: FC-BKU
    stimulus: 在 io_in_3_0 送入合法 BKU 位操作样本，选择可独立计算的源操作数和唯一目的寄存器
    observation: 在 io_out_3_0_valid 拍采样 toIntRf_bits/valid、pdest 和 ROB 身份
    comparison: 与独立位操作 oracle 比较结果并核对元数据；未支持或未确认的加密子类不作为本轮确认依据
  - id: CK-VSET-LEGAL
    requirement: FC-VSET-LEGAL
    stimulus: 通过 io_in_3_0 送入合法 vsetivli/vsetvli 与非法 vtype 编码，覆盖 AVL 小于、等于、大于 VLMAX 及保留位
    observation: 在 io_out_3_0_valid 拍同时采样 toIntRf_bits 的 VL、toVlRf、pdestVl 与 io_vtype_valid/bits_*
    comparison: 按 Sail execute_vsetvl_type 独立计算 VLMAX、VL、vill、vma/vta/vsew/vlmul 并逐字段比较；非法 vtype 必须 vill=1 且 VL=0
  - id: CK-VSET-PRESERVE
    requirement: FC-VSET-PRESERVE
    stimulus: 对 x0,x0 保持配置路径先覆盖可由零值旧 vtype 代表的 e8/m1 合法样本；另列 e16/m1 等非默认旧配置为观察缺口
    observation: 采样 io_out_3_0_valid、VL/VType 写口与 io_vtype_*；同时记录顶层没有旧 vtype 输入这一事实
    comparison: 对 e8/m1 与 Sail 比较保留 VL 和合法比例；对非默认旧配置不得宣称通过，关闭需上层旧 vtype 证据
  - id: CK-VSET-READVL
    requirement: FC-VSET-READVL
    stimulus: 送入合法 read-VL 操作并改变当前 VL 前态，观察返回值和写使能
    observation: 在 io_out_3_0_valid 拍采样 toIntRf_bits、pdest、toVlRf 与 io_vtype_valid
    comparison: 返回值必须等于输入当前 VL；read-VL 不得产生配置更新或 VL 写回，超出完成窗口即失败
  - id: CK-FLUSH
    requirement: FC-FLUSH
    stimulus: 在 ALU1 接受一个长延迟 DIV 事务后，在完成前发送匹配 ROB 的合法 flush，再送入不同 ROB 的后续事务
    observation: 持续采样 io_out_1_0_valid 与 io_in_1_0_ready；记录被取消 ROB 与后续 ROB
    comparison: 被取消 ROB 不得产生有效结果/写回；后续事务必须按独立结果完成，flush 不得破坏无关事务
  - id: CK-CROSS
    requirement: FC-CROSS
    stimulus: 在 io_in_2_0 送入写浮点目的寄存器的合法 I2F 事务，并驱动同身份的跨区输入；再送入不写浮点的对照事务
    observation: 在对应输入/输出有效窗口采样 io_cross_I2FWakeupOut_*、io_cross_F2IDataIn_* 和 io_out_2_0 元数据
    comparison: 唤醒 valid、fpWen、pdest 必须只对应写浮点事务且与 ROB/目的身份一致；对照事务不得产生唤醒
  - id: CK-RESET-HANDSHAKE
    requirement: FC-RESET-HANDSHAKE
    stimulus: 在流水存在事务时施加复位，释放后保持输入无效若干拍，再送入 ALU0 与 ALU1 合法单事务
    observation: 复位期间/释放后采样所有 io_out_*_valid，以及 io_in_0_0_ready/io_in_1_0_ready 和两笔后续输出
    comparison: 复位后有限窗口内不得出现旧事务；有 ready 的通道仅在 ready&&valid 沿接受，后续事务结果与元数据正确且无额外响应
```

## 观察点精度与未证明义务

| ID | 字段/行为 | 内部语义宽度或来源 | 实际观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接与影响 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OBS-VSET-OLDVTYPE | VSet 旧配置 `oldVType` | `VSetFuncUnit` 读取旧 SEW/LMUL；`VSetUnit` 当前把其固定为零 | 顶层没有旧 vtype 输入，只有 `io_vtype_*` 输出 | `vsetvl x0,x0` 保留旧 VLMAX 与检查旧比例 | 未验证/候选缺陷线索 | 暴露或由上层提供与事务同身份的旧 vtype，或用独立消费者证据证明输入等价 | VSet 上层/顶层接口；`FC-VSET-PRESERVE` 不能靠当前端口单独确认 |
| OBS-VSET-PDST | VSet 的整数与 VL 写口身份 | `pdest` 8 位、`pdestVl` 5 位、`rfWen/vlWen` | `io_out_3_0_bits_pdest/pdestVl/toIntRf_*/toVlRf_*` | 整数堆与 VL 堆按身份写入 | 可由当前端口观察 | 对合法事务逐项比较写使能与目的身份 | 本层 VSet 验证可观察 |
| OBS-BJU-PC | 分支 PC/目标宽度 | 输入 PC 50 位，内部重定向 PC 51 位并扩展 | `io_out_*_bits_redirect_bits_pc/target/fullTarget`、前端 resolve 地址 | 前端按 51/64 位重定向 | 当前端口可见，但宽位扩展语义仍需合同 | 以 BJU 消费者合同确认符号扩展和地址域 | BJU/前端接口；无独立合同时不能确认 |
| OBS-FLUSH-META | flush 携带的重定向元数据 | 顶层输入包含 ftq/rob/level/fullTarget 等字段，各子单元实际使用范围不同 | `io_flush_*` 输入与各输出重定向 | 取消后不产生旧事务 | 当前端口可见，取消范围仍待合同 | 对 level/ROB 比较边界做动态反例并确认消费者合同 | 各 EXU/顶层；未确认前 `FC-FLUSH` 保持 inferred |
| OBS-CSR | CSR/Fence 内部状态 | `CSR` 子模块含大量内部寄存器与状态输出 | 顶层导出部分 CSR/Fence 端口 | CSR 状态机与上游消费者 | 当前切点不能把内部状态等同于整核正确性 | 只验证导出端口和独立 CSR/Fence 合同，内部状态由上层承接 | 本层仅验证 ExuBlock 可见交接，不宣称整核 CSR |
| OBS-EXCEPTION | ALU0 异常元数据 | 输出仅导出部分 `exceptionVec_*` 位 | `io_out_0_0_bits_toRob_bits_exceptionVec_*` | ROB 异常判定 | 当前端口只支持已导出位 | 对导出的异常位做合法操作码比较，其余位需上层或补端口 | 本层异常范围有限，不能写成全异常验证 |

## 规格复核

已逐项对照 `ExuBlock/vext_vset_insts.sail.md`、`ExuBlock/Opcode.scala.md`、`ExuBlock/chisel.md`、`ExuBlock/package.scala.md`、`ExuBlock/FuType.scala.md`、`ExuBlock/vset-investigation.md` 与 8 个 FG、12 个 FC、12 个 CK。复核结果如下：

- Sail 的 VSETVLI/VSETVL/VSETIVLI 合法配置、非法 vtype、AVL 到 VL 计算以及 x0,x0 固定 VLMAX 条款，分别覆盖在 `FC-VSET-LEGAL`、`FC-VSET-PRESERVE` 与 `CK-VSET-LEGAL`、`CK-VSET-PRESERVE`；read-VL 行为依据内部编码和 RTL 保持 `inferred`，没有冒充 Sail 已确认条款。
- 复核中发现并修正 `FC-BKU` 原先把 VSet 写口混入 BKU 的问题，现由 `FG-VSET` 独占 VSet 承诺，`FG-BKU` 只覆盖 BKU 结果和元数据。
- `Opcode.scala.md` 中 jump/link、CSR/Fence、存储器路径和未实例化浮点操作码没有当前独立检查点；行映射将其标为 `IGNORE` 并写明残余，不把它们算作已经验证。
- `vset-investigation.md` 只作为定位线索；`chisel.md` 和编码资料不升级为 `confirmed`。当前只有 Sail 条款作为 confirmed 来源。
- 仍待确认的外部条件包括非 VSet 执行单元的独立合同、BJU 地址扩展/预测合同、flush 取消边界、跨区握手、复位释放规则，以及顶层缺失的 `oldVType` 输入；这些缺口保留在各 FC 的 `next_action` 与观察精度表中。

## 覆盖与退出条件

覆盖目标按本次启用配置执行：所有登记为 `active` 的行为矩阵单元必须在真实 DUT 上到达并经过 `ut_check` 比较；功能覆盖模型必须反映实际观察到的合法输入类别、操作类别、结果域和关键边界，不以仅打标签或仅达到行覆盖率代替结果正确性。未命中项要区分缺需求、缺用例、缺观察和有依据的不适用；不得删除合法 bin、降低目标或扩大排除来取得绿色结果。

本轮区分两种交付：

1. **报告交付**：记录本轮真实构建、真实用例运行、通过/失败/待测范围、设施自检、证据位置和残余问题；存在已证实的 RTL FAIL 时必须保留 CASE，存在缺少独立依据或未运行范围时必须标为 INCOMPLETE 或未验证。
2. **硬件通过交付**：所有 `active` 且属于本 DUT 必验范围的要求均有独立来源、合法激励、真实 DUT 观察和逐项比较，运行中无未归因设施错误或开放失败，必需观察点完整，功能覆盖目标满足，且交付报告与机器摘要一致。资料缺口导致的 `inferred`/`open` 要求、未验证边界和真实 FAIL 都阻止硬件通过声明。

当前阶段的退出标准是完成输入盘点、固定对象/版本/责任边界和上述交付口径；逐条功能定义、检查点、场景与覆盖目标在后续阶段按证据逐步补齐。
