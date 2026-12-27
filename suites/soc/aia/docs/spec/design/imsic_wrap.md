
# IMSIC_WRAP 设计规格

本次验证对象是 public-9b0eeb0a5 / DefaultConfig 的 IMSIC_WRAP，逻辑身份 aia/imsic_wrap。目标来自 IMSIC_WRAP/README.md 第 2–4 行。IMSIC_WRAP/design.md 第 20–30 行的绑定样本属于 public-e716c7658；该文档未给出当前版本的合法域或独立时序判据。三份资料与六份 RTL 的启动指纹见 results/input_inventory.json。工程入口为 env/__init__.py 与 tests/。

## 职责与验收边界

顶层将 CSR 地址、虚拟化与特权选择、写操作、claim 和 MSI 请求连接至 IMSIC；向 CSR 导出读响应、illegal、9 位 pending 和三组 32 位 TOPEI，向 MSI 源导出 ack。接口宽度取自 IMSIC_WRAP/rtl/IMSIC_WRAP.sv 第 2–25 行。CSR 指令提交与外部 MSI 源的生成由上游承担。本层需在合法事务下检查目标文件的状态后果、其他文件的隔离及可观察响应。

风险包括把 12 位 MSI 负载误解为单一中断号、混淆地址和数据的有效拍、选错 guest 文件、遗漏 claim 与到达的竞争、复位后遗留响应。当前独立资料缺少请求保持与确认、CSR 编码及合法组合、竞争优先级和复位生效时序。需由设计方提供本基线的 CSR 与 MSI 上下游协议及配置表，重启盘点后再确认这些要求。

功能覆盖目标包括复位、MSI 接收、CSR 访问与文件选择、pending/TOPEI 和 claim 的状态转换。硬件通过要求每项必测行为在当前 RTL 上用合法输入到达，有独立预期、明确比较拍与完成条件，正反对照有效，且无未解释失败或未履行事务。报告可交付实测失败和未覆盖范围，须给出证据、影响和关闭条件。当前均待测。

```yaml
kind: design
dut: IMSIC_WRAP
behavior_groups:
- id: FG-RESET
  behavior: 复位与恢复
  source: IMSIC_WRAP/rtl/IntFile.sv
  responsibility: 本层在顶层端口检查复位与恢复，上游负责产生合法事务
  requirements:
  - FC-RESET
- id: FG-MSI
  behavior: 消息接收与路由
  source: IMSIC_WRAP/rtl/IMSICGateWay.sv
  responsibility: 本层在顶层端口检查消息接收与路由，上游负责产生合法事务
  requirements:
  - FC-MSI
- id: FG-CSR
  behavior: CSR 文件访问与状态更新
  source: IMSIC_WRAP/rtl/IMSIC.sv
  responsibility: 本层在顶层端口检查CSR 文件访问与状态更新，上游负责产生合法事务
  requirements:
  - FC-CSR
  - FC-WRITE
- id: FG-DELIVERY
  behavior: 中断呈现与领取
  source: IMSIC_WRAP/rtl/IntFile.sv
  responsibility: 本层在顶层端口检查中断呈现与领取，上游负责产生合法事务
  requirements:
  - FC-PRIORITY
  - FC-CLAIM
requirements:
- id: FC-RESET
  statement: 复位清除网关应答与文件状态
  precondition: 复位有效，输入静默
  observation: ack、pending、TOPEI，释放后读回文件
  timing: 异步置位及释放后的首笔有效操作
  source: IMSIC_WRAP/rtl/IntFile.sv#L696
  basis: inferred
  next_action: 补充本基线复位与在途操作终止合同并核对合法输入和独立期望
- id: FC-MSI
  statement: 请求经同步后锁存中断号并按文件号投递
  precondition: 源保持请求与负载，目标文件存在；保持区间待确认
  observation: ack 电平及目标与非目标文件的 EIP 读回
  timing: 观察请求到应答、释放到应答撤销和后续读回
  source: IMSIC_WRAP/rtl/IMSICGateWay.sv#L60
  basis: inferred
  next_action: 补充本基线MSI 握手时序和编码表并核对合法输入和独立期望
- id: FC-CSR
  statement: 文件选择和地址决定读返回及非法标志
  precondition: 地址有效，给出特权、虚拟化和 guest 选择
  observation: rdata_valid、64 位数据和 illegal
  timing: 上升沿寄存文件结果
  source: IMSIC_WRAP/rtl/IMSIC.sv#L180
  basis: inferred
  next_action: 补充本基线CSR 地址与响应相位合同并核对合法输入和独立期望
- id: FC-WRITE
  statement: 写操作按选定文件与寄存器更新状态
  precondition: 地址及写数据满足配对规则
  observation: 后续 CSR 读回并复核其他文件
  timing: 操作生效后读回，配对有效拍待定
  source: IMSIC_WRAP/rtl/IntFile.sv#L696
  basis: inferred
  next_action: 补充本基线写操作编码、有效拍与掩码并核对合法输入和独立期望
- id: FC-PRIORITY
  statement: 待处理与使能及阈值共同决定最高可交付中断
  precondition: 文件具备已建立的 EIP、EIE、阈值与 delivery 状态
  observation: 九个 pending 位和三组 32 位 TOPEI
  timing: 配置或待处理中断变化后观察
  source: IMSIC_WRAP/rtl/IntFile.sv#L818
  basis: inferred
  next_action: 补充本基线优先级、阈值边界和 guest 选择规则并核对合法输入和独立期望
- id: FC-CLAIM
  statement: claim 改变选中文件的待处理中断集合
  precondition: 已存在可领取中断且选中文件
  observation: claim 前后 EIP 与 TOPEI、其他文件状态
  timing: 领取沿后读回；同拍到达的优先关系待定
  source: IMSIC_WRAP/rtl/IntFile.sv#L696
  basis: inferred
  next_action: 补充本基线claim 的文件选择和同拍冲突优先级并核对合法输入和独立期望
checkpoints:
- id: CK-RESET
  requirement: FC-RESET
  stimulus: 静默复位，另以在途请求复位作边界
  observation: 复位前后逐拍取 ack/pending/TOPEI
  comparison: 按复位表逐字段比较，跟踪释放后首笔事务及旧请求终态。独立合同及允许完成窗口待补，当前保持未决。
- id: CK-MSI
  requirement: FC-MSI
  stimulus: 在两个合法文件交替提交同号消息，保持负载到确认
  observation: 逐拍 ack 并在确认后读回两文件 EIP
  comparison: 按提交序列与文件号建立集合，检查唯一投递及非目标文件不变。独立合同及允许完成窗口待补，当前保持未决。
- id: CK-CSR
  requirement: FC-CSR
  stimulus: 对两个已置入不同数据的文件提出同地址读，再提交规范定义的非法访问
  observation: 逐拍同时记录 valid、illegal 与 64 位数据
  comparison: 按已发地址逐笔匹配文件，比较响应相位、合法标志、有效数据和响应总数。独立合同及允许完成窗口待补，当前保持未决。
- id: CK-WRITE
  requirement: FC-WRITE
  stimulus: 使用不同初值与非对称数据发起各合法写操作
  observation: 生效后读回目标寄存器和邻接寄存器
  comparison: 按操作真值表独立计算全宽结果，同时检查未选寄存器保值。独立合同及允许完成窗口待补，当前保持未决。
- id: CK-PRIORITY
  requirement: FC-PRIORITY
  stimulus: 设置两个可区分的待处理中断，分别跨越阈值并切换 delivery
  observation: 状态生效后同时采集 pending 及各 TOPEI 完整字
  comparison: 从逻辑候选集合按规范优先级选择，逐个比较编码与通知位。独立合同及允许完成窗口待补，当前保持未决。
- id: CK-CLAIM
  requirement: FC-CLAIM
  stimulus: 建立两个可领取中断，选择目标文件领取一次
  observation: 领取前后采样 TOPEI，再读两文件 EIP
  comparison: 逐次从模型集合移除获选项并核对剩余项和非目标文件。独立合同及允许完成窗口待补，当前保持未决。
```

## 来源复核

已对照三份输入、四个功能组和六对 FC/CK。原文中并列的职责评审、正反对照和覆盖属于验证交付要求，已反映在退出条件中。六项行为均只获得实现侧线索。复位异步清零的推断只适用于有复位的状态；IMSIC.sv 第 180–205 行的响应寄存器在时钟沿采样，不能据此要求异步清除全部 CSR 输出。
