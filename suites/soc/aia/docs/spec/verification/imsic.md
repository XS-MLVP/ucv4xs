
# IMSIC 验证规格

填入需求到场景、独立预期、观察点、完成义务和范围的关联。完整样例见
`guide_doc/ut_contracts.md`。场景标记只声明关联，不代表实际观察或比较已经发生。
`behavior_matrix` 每行写唯一 `id`、同一 FC 的 `scenario` 和 `checkpoint`、非空 `outcome` 及 `status`。`planned` 单元由 `ut_check` 按 id 比较；`gap`、`na` 或 `out-of-domain` 写明 `reason`。
实际 run、nodeid 和结果写入 `docs/reviews/` 或交付报告，避免回填使本轮运行输入失效。

```yaml
kind: verification
dut: IMSIC
behavior_matrix:
- id: M-MSI-1
  scenario: SC-MSI
  checkpoint: CK-MSI
  outcome: 每次 MSI 请求在有限窗口内确认并撤销
  status: planned
- id: M-MSI-2
  scenario: SC-MSI
  checkpoint: CK-MSI
  outcome: MSI 身份置位目标文件且不改写其他文件
  status: planned
- id: M-CSR-1
  scenario: SC-CSR
  checkpoint: CK-CSR
  outcome: 合法与非法 CSR 访问均结清一次响应
  status: planned
- id: M-CSR-2
  scenario: SC-CSR
  checkpoint: CK-CSR
  outcome: M、S、VS 与客体选择返回各自文件数据
  status: planned
- id: M-CSR-3
  scenario: SC-CSR
  checkpoint: CK-CSR
  outcome: 非法权限、客体和写操作报告 illegal
  status: planned
- id: M-WRITE-1
  scenario: SC-WRITE
  checkpoint: CK-WRITE
  outcome: write、set、clear 得到目标字结果
  status: planned
- id: M-WRITE-2
  scenario: SC-WRITE
  checkpoint: CK-WRITE
  outcome: 其他字和其他文件保持原值
  status: planned
- id: M-PRIORITY-1
  scenario: SC-PRIORITY
  checkpoint: CK-PRIORITY
  outcome: 已使能且待决的 ID 5 和 37 竞争时完整 mtopei 为 0x00050005
  status: planned
- id: M-PRIORITY-EMPTY
  scenario: SC-PRIORITY
  checkpoint: CK-PRIORITY
  outcome: 无合格身份时完整 mtopei 为零
  status: planned
- id: M-PRIORITY-SINGLE
  scenario: SC-PRIORITY
  checkpoint: CK-PRIORITY
  outcome: 仅 ID 37 合格时完整 mtopei 为 0x00250025
  status: planned
- id: M-PRIORITY-2
  scenario: SC-PRIORITY
  checkpoint: CK-PRIORITY
  outcome: 九个文件的 pending 通知向量与实际可投递状态一致
  status: planned
- id: M-CLAIM-1
  scenario: SC-CLAIM
  checkpoint: CK-CLAIM
  outcome: claim 返回并清除当前最高优先级身份
  status: planned
- id: M-CLAIM-2
  scenario: SC-CLAIM
  checkpoint: CK-CLAIM
  outcome: 剩余身份顺序、pending 和其他文件保持不变
  status: planned
- id: M-RESET-1
  scenario: SC-RESET
  checkpoint: CK-RESET
  outcome: 复位期间 pending、topei 和 ack 清零
  status: planned
- id: M-RESET-2
  scenario: SC-RESET
  checkpoint: CK-RESET
  outcome: 在途 MSI 被复位取消且释放后无迟到 pending 或 ack
  status: planned
- id: M-RESET-3
  scenario: SC-RESET
  checkpoint: CK-RESET
  outcome: 复位释放后新的 MSI 可接收并置位
  status: planned
scenarios:
- id: SC-MSI
  requirement: FC-MSI
  stimulus: MSI 源依次向九个文件保持非零身份请求，观察有界 ack 后撤销并等待 ack 返回
  expected: 每次请求接受一次；目标文件 EIP 置位，其他文件 EIP 与 pending 不被改写
  oracle: RISC-V AIA v1.0 IMSIC 的 MSI pending 语义；12 位负载映射与同步窗口由当前暴露接口推断，用例标为 uncertain
  completion: 每次请求在预算内 ack 并撤销，读回目标文件四个 EIP 字并比较九位 pending，全部事务结清后结束
  status: active
- id: SC-CSR
  requirement: FC-CSR
  stimulus: 依次选择 M、S、VS1 至 VS7，执行合法读、非法权限、越界客体和保留写操作
  expected: 合法访问返回目标文件数据；非法上下文与操作报告 illegal 且不改写状态
  oracle: RISC-V AIA v1.0 IMSIC 间接寄存器语义；权限编码、响应有效位与逐拍延迟由当前接口推断，用例标为 uncertain
  completion: 每个访问结清一次响应并核对完整 64 位数据或 illegal，比较全部文件路由后结束
  status: active
- id: SC-WRITE
  requirement: FC-WRITE
  stimulus: 对九个文件的四个 EIE 与四个 EIP 字依次执行 write、set、clear 和保留操作
  expected: 三种合法操作按掩码更新目标字，ID 0 保持保留零位，其他字与其他文件不变
  oracle: RISC-V AIA v1.0 IMSIC 寄存器位定义与 CSR write/set/clear 语义；操作编码由当前接口推断，用例标为 uncertain
  completion: 每次操作后读回目标字，并在整批操作后复核全部八个字与邻文件，比较结束后结束
  status: active
- id: SC-PRIORITY
  requirement: FC-PRIORITY
  stimulus: RV64 M 文件经 miselect/mireg 写 eidelivery(0x70)=1、eithreshold(0x72)=0、eie0(0xc0) 的位 5 和 37；分别写 eip0(0x80) 为空、仅位 37、两位；另在九个文件上由 MSI 建立通知状态
  expected: 依次得到零、ID 37、ID 5；九位 pending 仅在有可投递身份的文件置位
  oracle: RISC-V AIA v1.0 IMSIC 章的间接寄存器、优先级和通知语义；从激励集合求最小合格非零 ID，编码为 ID 左移 16 位加 ID，pending 按文件聚合
  completion: 配置读回后逐上升沿采样 toCSR_topeis_0，留出稳定窗口再比较完整值；通知向量在每次 MSI 撤销后比较，窗口为仿真预算
  status: active
- id: SC-CLAIM
  requirement: FC-CLAIM
  stimulus: 在九个文件各预置四个字中的多个待决身份，依次脉冲 M、S 和 VS1 至 VS7 的 claim
  expected: 每次 claim 返回并清除当前最高优先级身份，随后 top 前进到下一身份，其他文件 pending 保持不变
  oracle: RISC-V AIA v1.0 IMSIC 的 claim 清除当前最高优先级语义；claim 脉冲相位由当前接口推断，用例标为 uncertain
  completion: 每个文件逐次 claim 至空，比较 claim 前 top、claim 后 top、九位 pending 和最终四个 EIP 字后结束
  status: active
- id: SC-RESET
  requirement: FC-RESET
  stimulus: 分别在空闲和有在途 MSI 请求时断言 reset，释放后重新配置并发送新的 MSI
  expected: 复位期间 pending、topei、ack 和配置读回清零；旧请求不产生迟到影响；释放后新请求可完成
  oracle: RISC-V AIA v1.0 IMSIC 复位值语义；异步断言、逐域释放与取消窗口由当前接口推断，用例标为 uncertain
  completion: 复位断言和释放逐拍采样，读回复位寄存器，再发送新 MSI 并核对 EIP 后结束
  status: active
```
