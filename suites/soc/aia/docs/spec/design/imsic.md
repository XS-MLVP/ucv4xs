
# IMSIC 设计规格

## 对象、来源和切点

本轮目标为 public-9b0eeb0a5 DefaultConfig 的 aia/imsic，生成顶层 IMSIC。IMSIC/README.md 指定验收基线；IMSIC/design.md 的 public-e716c7658 实例只用于定位历史切点。输入清单固定了三份资料与五份 SystemVerilog 的摘要。工程入口 env/__init__.py，pytest 根目录 tests。

顶层连接 CSR 请求方、中断文件和 MSI 网关。按 IMSIC/rtl/IMSIC.sv 的端口与实例，输入包括复位、12 位 MSI 数据及请求、CSR 地址、权限、虚拟化状态、客体编号、写操作与 claim。观察 MSI 应答、64 位读回及有效、非法指示、9 位 pending 与三个 32 位 topei。文件间状态隔离、选择切换时的响应归属、重复接收、claim 与到达重叠、复位后迟到响应均有误判风险。父级承担 CSR 指令生成及最终中断消费，端口刺激的系统可达性须由生产方合同证明。

## 验收和证据边界

覆盖目标包括 MSI 接受和文件路由、CSR 访问与权限、pending/enable/阈值的可见后果、优先级和 claim，以及复位和并发。逐类核对合法前态、独立预期、逐拍观察和结束条件，并以错误对照验证比较器能发现错文件、错值或丢失响应。原生覆盖缺口逐项处置。硬件通过须在本基线真实 RTL 上完成全部必测义务并消除未解释的失败。报告可列出 FAIL、INCOMPLETE、未运行项和补证动作。

IMSIC/design.md 的合法输入与时序章节仍为草稿，IMSIC/verification.md 仅记录接入状态。需提供当前基线 CSR 和 MSI 两侧协议、配置与适用 AIA 条款，明确握手、地址和写数据的拍关系、claim 优先级及合法并发。取得证据前实现推断保持 inferred，未定义规则保持 open。

当前已用 RISC-V AIA v1.0 的寄存器、pending、优先级、claim 和复位语义实现推断性真实执行用例，并将接口编码与逐拍时序标为 uncertain。它们可以暴露设计差异并增加原生覆盖，但不能替代缺失的本基线接口、权限和时序合同。

```yaml
kind: design
dut: IMSIC
behavior_groups:
- id: FG-GW
  behavior: 接收 MSI 并投递至目标文件
  responsibility: 本层接收 MSI 并投递至目标文件
  source: IMSIC/rtl/IMSICGateWay.sv
  requirements:
  - FC-MSI
- id: FG-ACCESS
  behavior: 按权限选择文件，读写间接寄存器
  responsibility: 本层按权限选择文件，读写间接寄存器
  source: IMSIC/rtl/IMSIC.sv
  requirements:
  - FC-CSR
  - FC-WRITE
- id: FG-DELIVERY
  behavior: 筛选待决身份、通知和认领
  responsibility: 本层筛选待决身份、通知和认领
  source: IMSIC/rtl/IntFile.sv
  requirements:
  - FC-PRIORITY
  - FC-CLAIM
- id: FG-RESET
  behavior: 复位中断文件和接收状态
  responsibility: 本层复位中断文件和接收状态
  source: IMSIC/rtl/IMSIC.sv
  requirements:
  - FC-RESET
requirements:
- id: FC-MSI
  statement: 请求传送打包的文件号和中断号，接收后置目标文件 pending 位
  precondition: 请求端保持负载至确认，再撤请求
  observation: ack 和目标及相邻文件的 EIP 读回
  timing: 跨同步器采集；握手周期界限待定
  source: IMSIC/rtl/IMSICGateWay.sv
  basis: inferred
  next_action: 请提供本基线 MSI 源请求/应答时序和文件编码，登记为独立资料后重启核对。
- id: FC-CSR
  statement: 权限与客体编号选择文件，间接读返回选择寄存器，非法访问报告 illegal
  precondition: addr_valid，区分 M、S、VS 及越界 VGEIN
  observation: rdata_valid、64 位数据与 illegal 同拍采集
  timing: 地址提交后跟踪寄存响应
  source: IMSIC/rtl/IMSIC.sv
  basis: inferred
  next_action: 请提供本基线 CSR 生产方地址许可和响应延迟，登记为独立资料后重启核对。
- id: FC-WRITE
  statement: 写、置位、清位按操作和掩码更新选中文件，其他文件保留
  precondition: 已选地址且写阶段有效
  observation: 目标与非目标寄存器读回
  timing: 写入沿后以新的独立读事务检查
  source: IMSIC/rtl/IntFile.sv
  basis: inferred
  next_action: 请提供本基线 写操作编码、保留位和地址/数据相位，登记为独立资料后重启核对。
- id: FC-PRIORITY
  statement: 由 EIP、EIE 与阈值筛选优先身份，delivery 控制中断通知
  precondition: 同文件存在可区分的两个待决身份
  observation: 9 位 pending 和相应的 32 位 topei
  timing: 状态改变后检查可见结果及切换过程
  source: IMSIC/rtl/IntFile.sv
  basis: inferred
  next_action: 请提供本基线 AIA 优先级、阈值边界与通知合同，登记为独立资料后重启核对。
- id: FC-CLAIM
  statement: claim 清除指定文件的当前优先身份，保留其他待决项
  precondition: 合法 claim 指向 M、S 或当前客体
  observation: EIP 与 topei 的下一身份以及相邻文件读回
  timing: 观察 claim 沿前后，并保留同拍 MSI 的未决排序
  source: IMSIC/rtl/IntFile.sv
  basis: inferred
  next_action: 请提供本基线 claim、MSI 和 CSR 写同拍仲裁，登记为独立资料后重启核对。
- id: FC-RESET
  statement: 复位清理中断文件与网关的接收状态
  precondition: 分别在空闲和有在途请求时置 reset
  observation: ack、pending、topei 与释放后首次读回
  timing: 异步置位，释放过程按各时钟域观察
  source: IMSIC/rtl/IMSIC.sv
  basis: inferred
  next_action: 请提供本基线 复位释放约束及在途事务终态，登记为独立资料后重启核对。
checkpoints:
- id: CK-MSI
  requirement: FC-MSI
  stimulus: 向两个文件连续提交不同身份，跨同步窗口保持数据
  observation: 每拍采 req/ack，握手结束后读取各文件 EIP
  comparison: 逐次登记请求身份及目标，以独立位集合比对目标和邻文件，协议窗口待补
- id: CK-CSR
  requirement: FC-CSR
  stimulus: 交替 M、S、VS 和越界客体，预置不同读值
  observation: 逐拍联合采 rdata_valid、rdata、illegal
  comparison: 依权限表计算应答身份、合法性及数据，每个已接受地址结清一次；许可表与延迟待补
- id: CK-WRITE
  requirement: FC-WRITE
  stimulus: 已选寄存器预置混合位，写入非对称数据并分别置位和清位
  observation: 写沿前后分别读目标和相邻字
  comparison: 按授权位掩码分别计算新旧值，保留保留位与邻字；地址相位和写许可待补
- id: CK-PRIORITY
  requirement: FC-PRIORITY
  stimulus: 配置两个已使能身份，改变阈值至优先身份两侧并翻转 delivery
  observation: 每步稳定后采九位 pending 和三个完整 topei 字
  comparison: 以独立集合排序选取合格身份，分开比较通知及身份编码；阈值等号与打包规则待补
- id: CK-CLAIM
  requirement: FC-CLAIM
  stimulus: 两个文件设置不同待决集合，对含两个候选的文件发起一次 claim
  observation: claim 前后采全通道，读回 EIP 和新 topei
  comparison: 以 claim 前优先身份更新目标集合，检查其他身份和文件保留；同拍到达的次序待定
- id: CK-RESET
  requirement: FC-RESET
  stimulus: 分别从空闲状态及握手在途状态置复位，再发新的独立身份
  observation: 持续采 ack、pending、topei 及首次读应答
  comparison: 对照复位值表和撤销义务检查旧身份无迟到影响，新请求可完成；复位表及释放窗口待补
```
