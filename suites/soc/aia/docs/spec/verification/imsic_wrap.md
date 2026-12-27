
# IMSIC_WRAP 验证规格

填入需求到场景、独立预期、观察点、完成义务和范围的关联。完整样例见
`guide_doc/ut_contracts.md`。场景标记只声明关联，不代表实际观察或比较已经发生。
`behavior_matrix` 每行写唯一 `id`、同一 FC 的 `scenario` 和 `checkpoint`、非空 `outcome` 及 `status`。`planned` 单元由 `ut_check` 按 id 比较；`gap`、`na` 或 `out-of-domain` 写明 `reason`。
实际 run、nodeid 和结果写入 `docs/reviews/` 或交付报告，避免回填使本轮运行输入失效。

```yaml
kind: verification
dut: IMSIC_WRAP
behavior_matrix:
- id: M-MTOP-EMPTY
  scenario: S-MTOP
  checkpoint: CK-PRIORITY
  outcome: 已配置的空集合读出零
  status: planned
- id: M-MTOP-PAIR
  scenario: S-MTOP
  checkpoint: CK-PRIORITY
  outcome: 两个符合条件的身份中较小者占据两个编码字段
  status: planned
- id: M-RESET-1
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 复位值
  status: gap
  reason: 缺少 public-9b0eeb0a5 的复位值、有效沿与取消表。由设计方提供合同后核对合法前态与结果。
- id: M-RESET-2
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 首笔新响应
  status: gap
  reason: 缺少 public-9b0eeb0a5 的复位值、有效沿与取消表。由设计方提供合同后核对合法前态与结果。
- id: M-RESET-3
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 旧请求终态
  status: gap
  reason: 缺少 public-9b0eeb0a5 的复位值、有效沿与取消表。由设计方提供合同后核对合法前态与结果。
- id: M-MSI-1
  scenario: S-MSI
  checkpoint: CK-MSI
  outcome: 确认次数
  status: gap
  reason: 缺少 public-9b0eeb0a5 的请求保持期、文件号与中断号编码。由设计方提供合同后核对合法前态与结果。
- id: M-MSI-2
  scenario: S-MSI
  checkpoint: CK-MSI
  outcome: 确认与撤销时序
  status: gap
  reason: 缺少 public-9b0eeb0a5 的请求保持期、文件号与中断号编码。由设计方提供合同后核对合法前态与结果。
- id: M-MSI-3
  scenario: S-MSI
  checkpoint: CK-MSI
  outcome: 文件归属
  status: gap
  reason: 缺少 public-9b0eeb0a5 的请求保持期、文件号与中断号编码。由设计方提供合同后核对合法前态与结果。
- id: M-CSR-1
  scenario: S-CSR
  checkpoint: CK-CSR
  outcome: 响应归属
  status: gap
  reason: 缺少 public-9b0eeb0a5 的合法地址、特权及响应拍表。由设计方提供合同后核对合法前态与结果。
- id: M-CSR-2
  scenario: S-CSR
  checkpoint: CK-CSR
  outcome: 有效数据
  status: gap
  reason: 缺少 public-9b0eeb0a5 的合法地址、特权及响应拍表。由设计方提供合同后核对合法前态与结果。
- id: M-CSR-3
  scenario: S-CSR
  checkpoint: CK-CSR
  outcome: 非法标志与响应相位
  status: gap
  reason: 缺少 public-9b0eeb0a5 的合法地址、特权及响应拍表。由设计方提供合同后核对合法前态与结果。
- id: M-WRITE-1
  scenario: S-WRITE
  checkpoint: CK-WRITE
  outcome: 目标读回
  status: gap
  reason: 缺少 public-9b0eeb0a5 的操作编码、有效拍、只读位定义。由设计方提供合同后核对合法前态与结果。
- id: M-WRITE-2
  scenario: S-WRITE
  checkpoint: CK-WRITE
  outcome: 未选文件保值
  status: gap
  reason: 缺少 public-9b0eeb0a5 的操作编码、有效拍、只读位定义。由设计方提供合同后核对合法前态与结果。
- id: M-WRITE-3
  scenario: S-WRITE
  checkpoint: CK-WRITE
  outcome: 未选位保值
  status: gap
  reason: 缺少 public-9b0eeb0a5 的操作编码、有效拍、只读位定义。由设计方提供合同后核对合法前态与结果。
- id: M-PRIORITY-1
  scenario: S-PRIORITY
  checkpoint: CK-PRIORITY
  outcome: 最高中断编码
  status: gap
  reason: 缺少 public-9b0eeb0a5 的优先顺序与阈值规则。由设计方提供合同后核对合法前态与结果。
- id: M-PRIORITY-2
  scenario: S-PRIORITY
  checkpoint: CK-PRIORITY
  outcome: 阈值相等边界
  status: gap
  reason: 缺少 public-9b0eeb0a5 的优先顺序与阈值规则。由设计方提供合同后核对合法前态与结果。
- id: M-PRIORITY-3
  scenario: S-PRIORITY
  checkpoint: CK-PRIORITY
  outcome: pending 文件位
  status: gap
  reason: 缺少 public-9b0eeb0a5 的优先顺序与阈值规则。由设计方提供合同后核对合法前态与结果。
- id: M-CLAIM-1
  scenario: S-CLAIM
  checkpoint: CK-CLAIM
  outcome: 被领取项清除
  status: gap
  reason: 缺少 public-9b0eeb0a5 的claim 选路及同时到达时的更新顺序。由设计方提供合同后核对合法前态与结果。
- id: M-CLAIM-2
  scenario: S-CLAIM
  checkpoint: CK-CLAIM
  outcome: 剩余中断呈现
  status: gap
  reason: 缺少 public-9b0eeb0a5 的claim 选路及同时到达时的更新顺序。由设计方提供合同后核对合法前态与结果。
- id: M-CLAIM-3
  scenario: S-CLAIM
  checkpoint: CK-CLAIM
  outcome: 同拍更新保留
  status: gap
  reason: 缺少 public-9b0eeb0a5 的claim 选路及同时到达时的更新顺序。由设计方提供合同后核对合法前态与结果。
scenarios:
- id: S-MTOP
  requirement: FC-PRIORITY
  stimulus: CSR 源在 M 文件使用 miselect/mireg 间接访问，选择 0x70 写 delivery=1、0x72 写 threshold=0、0xc0 写 EIE=0x84、0x80 依次写 EIP=0、0x80、0x84、0x80。逐次读回并观察，不发 claim 或 MSI。fromCSR_addr_bits_addr 承载选择值，priv=3、virt=0，写操作 op=1，M 输出映射 toCSR_topeis_0；这些是本地接口推断。
  expected: 空集合为零，单独 ID7 为 0x00070007，加入 ID2 后为 0x00020002，移除 ID2 后恢复 0x00070007。
  oracle: RISC-V AIA v1.0 IMSIC interrupt-file registers and top external interrupt CSR https://docs.riscv.org/reference/aia/v1.0/IMSIC.html 。对 enabled 与 pending 的交集取最小非零身份，编码为 (id << 16) | id。用户在任务启动后指定此来源。
  completion: CSR 接收端在时钟上升沿后采样，逐次核实有效读回及稳定的完整 32 位输出。每次状态改变均允许传播，以有界等待诊断未收敛；界限不作为架构延迟要求。
  status: active
- id: S-RESET
  requirement: FC-RESET
  stimulus: 上游保持 CSR 与 MSI 静默，在空闲与请求在途两种前态置 reset，随后释放
  expected: 复位值、首笔新响应、旧请求终态须逐项与合同对照
  oracle: 缺少 public-9b0eeb0a5 的复位值、有效沿与取消表。由设计方提供合同后核对合法前态与结果。
  completion: 在合同指定的时钟沿核对复位值、首笔新响应、旧请求终态并结清所有已提交事务
  status: deferred
  reason: 缺少 public-9b0eeb0a5 的复位值、有效沿与取消表。由设计方提供合同后核对合法前态与结果。
- id: S-MSI
  requirement: FC-MSI
  stimulus: MSI 源保持 req 和 12 位负载，收到 ack 后释放，再向不同文件发送同号消息
  expected: 确认次数、确认与撤销时序、文件归属须逐项与合同对照
  oracle: 缺少 public-9b0eeb0a5 的请求保持期、文件号与中断号编码。由设计方提供合同后核对合法前态与结果。
  completion: 在合同指定的时钟沿核对确认次数、确认与撤销时序、文件归属并结清所有已提交事务
  status: deferred
  reason: 缺少 public-9b0eeb0a5 的请求保持期、文件号与中断号编码。由设计方提供合同后核对合法前态与结果。
- id: S-CSR
  requirement: FC-CSR
  stimulus: CSR 源读取不同文件的同一地址并更换特权选择，分别观察合法和非法访问
  expected: 响应归属、有效数据、非法标志与响应相位须逐项与合同对照
  oracle: 缺少 public-9b0eeb0a5 的合法地址、特权及响应拍表。由设计方提供合同后核对合法前态与结果。
  completion: 在合同指定的时钟沿核对响应归属、有效数据、非法标志与响应相位并结清所有已提交事务
  status: deferred
  reason: 缺少 public-9b0eeb0a5 的合法地址、特权及响应拍表。由设计方提供合同后核对合法前态与结果。
- id: S-WRITE
  requirement: FC-WRITE
  stimulus: CSR 源将不对称掩码作用于非零初值，再读目标与邻接寄存器
  expected: 目标读回、未选文件保值、未选位保值须逐项与合同对照
  oracle: 缺少 public-9b0eeb0a5 的操作编码、有效拍、只读位定义。由设计方提供合同后核对合法前态与结果。
  completion: 在合同指定的时钟沿核对目标读回、未选文件保值、未选位保值并结清所有已提交事务
  status: deferred
  reason: 缺少 public-9b0eeb0a5 的操作编码、有效拍、只读位定义。由设计方提供合同后核对合法前态与结果。
- id: S-PRIORITY
  requirement: FC-PRIORITY
  stimulus: CSR 源使能两个不同中断，依次改变阈值、delivery 与 guest 选择
  expected: 最高中断编码、阈值相等边界、pending 文件位须逐项与合同对照
  oracle: 缺少 public-9b0eeb0a5 的优先顺序与阈值规则。由设计方提供合同后核对合法前态与结果。
  completion: 在合同指定的时钟沿核对最高中断编码、阈值相等边界、pending 文件位并结清所有已提交事务
  status: deferred
  reason: 缺少 public-9b0eeb0a5 的优先顺序与阈值规则。由设计方提供合同后核对合法前态与结果。
- id: S-CLAIM
  requirement: FC-CLAIM
  stimulus: CSR 源在两项可领取时脉冲 claim，再与同拍到达另一个 MSI 对照
  expected: 被领取项清除、剩余中断呈现、同拍更新保留须逐项与合同对照
  oracle: 缺少 public-9b0eeb0a5 的claim 选路及同时到达时的更新顺序。由设计方提供合同后核对合法前态与结果。
  completion: 在合同指定的时钟沿核对被领取项清除、剩余中断呈现、同拍更新保留并结清所有已提交事务
  status: deferred
  reason: 缺少 public-9b0eeb0a5 的claim 选路及同时到达时的更新顺序。由设计方提供合同后核对合法前态与结果。
```
