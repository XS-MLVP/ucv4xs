
# IssueQueueStdMoud 验证规格

## 验证范围与预期来源

本规格围绕 12 条设计要求建立 14 个 active 场景与 1 个 deferred 场景。所有 `planned` 单元都应在真实 DUT 上由 `ut_check` 比较 accept 历史、独立年龄/响应模型与端口快照；场景标记和覆盖计数不能替代字段断言。11 条行为要求仍基于 RTL 推断，唯一 confirmed 项为实例身份，因此后续即使用例运行通过，整体硬件结论仍需保留独立合同缺口。

## 结果域与残余

| 行为族 × 结果域 | 正常完成 | 阻塞/负对照 | 取消或未证明 |
|---|---|---|---|
| 配置与复位 | `planned`：M-IDENTITY、M-RESET | — | — |
| 入队与容量 | `planned`：M-ENQ0、M-ENQ1、M-ENQ-DUAL、M-ENQ-READY-SHARED | `planned`：M-ENQ-READY-FULL | — |
| 源与调度 | `planned`：M-ISSUE-ACCEPT、M-SOURCE-MATCH、M-ORDER-READY | `planned`：M-ISSUE-REJECT、M-SOURCE-MISMATCH、M-ORDER-BLOCKED | — |
| 发射交付 | `planned`：M-PAYLOAD-FIELDS、M-PAYLOAD-SOURCE、M-LRQ-MATCH | `planned`：M-LRQ-QUIET | — |
| 生命周期 | `planned`：M-FLUSH-UNRELATED、M-RESPONSE-RETRY、M-RESPONSE-UNTIL-SUCCESS | `planned`：M-FLUSH-CANCELED、M-RESPONSE-NO-DUP | `gap`：M-CANCEL-TARGET 缺少合法取消编码合同 |
| 取消控制 | `planned`：M-CANCEL-CONTROL | — | `gap`：匹配目标与窗口未定义 |

`S-CANCEL-TARGET` 保持 deferred，不作为本轮未执行场景的 PASS 证据。实际 run、nodeid、失败与覆盖结果只在 `docs/reviews/` 或交付报告中记录，避免改写验证输入。

```yaml
kind: verification
dut: IssueQueueStdMoud
behavior_matrix:
- id: M-IDENTITY
  scenario: S-IDENTITY
  checkpoint: CK-IDENTITY
  outcome: 构建与实例身份一致
  status: planned
- id: M-RESET
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 复位清队列且 ready 恢复
  status: planned
- id: M-ENQ-READY-SHARED
  scenario: S-ENQ-READY
  checkpoint: CK-ENQ-READY
  outcome: 两路共享寄存 ready
  status: planned
- id: M-ENQ-READY-FULL
  scenario: S-ENQ-READY
  checkpoint: CK-ENQ-READY
  outcome: 容量耗尽后不虚接受
  status: planned
- id: M-ENQ0
  scenario: S-ENQ0-ACCEPT
  checkpoint: CK-ENQ-ACCEPT
  outcome: enq0 单路接受并发射
  status: planned
- id: M-ENQ1
  scenario: S-ENQ1-ACCEPT
  checkpoint: CK-ENQ-ACCEPT
  outcome: enq1 单路接受并发射
  status: planned
- id: M-ENQ-DUAL
  scenario: S-ENQ-DUAL
  checkpoint: CK-ENQ-ACCEPT
  outcome: 双路同拍接受两项
  status: planned
- id: M-ISSUE-ACCEPT
  scenario: S-ISSUE-ELIGIBLE
  checkpoint: CK-ISSUE-ELIGIBLE
  outcome: 合法 fuType 与 ready 源可发射
  status: planned
- id: M-ISSUE-REJECT
  scenario: S-ISSUE-ELIGIBLE
  checkpoint: CK-ISSUE-ELIGIBLE
  outcome: 非合法/未就绪对照不发射
  status: planned
- id: M-SOURCE-MISMATCH
  scenario: S-SOURCE-WAKEUP
  checkpoint: CK-SOURCE-READY
  outcome: 不匹配唤醒保持阻塞
  status: planned
- id: M-SOURCE-MATCH
  scenario: S-SOURCE-WAKEUP
  checkpoint: CK-SOURCE-READY
  outcome: 匹配唤醒后发射
  status: planned
- id: M-ORDER-READY
  scenario: S-ORDER
  checkpoint: CK-ORDER
  outcome: eligible 条目按接受年龄发射
  status: planned
- id: M-ORDER-BLOCKED
  scenario: S-ORDER
  checkpoint: CK-ORDER
  outcome: 阻塞条目跳过且不阻塞后继
  status: planned
- id: M-PAYLOAD-FIELDS
  scenario: S-PAYLOAD
  checkpoint: CK-PAYLOAD
  outcome: 身份与命令字段逐项保留
  status: planned
- id: M-PAYLOAD-SOURCE
  scenario: S-PAYLOAD
  checkpoint: CK-PAYLOAD
  outcome: 源派生字段符合独立规则
  status: planned
- id: M-LRQ-MATCH
  scenario: S-WAKEUP-LRQ
  checkpoint: CK-WAKEUP-LRQ
  outcome: 发射拍匹配唯一 LRQ 唤醒
  status: planned
- id: M-LRQ-QUIET
  scenario: S-WAKEUP-LRQ
  checkpoint: CK-WAKEUP-LRQ
  outcome: 无发射拍无 LRQ 唤醒
  status: planned
- id: M-FLUSH-CANCELED
  scenario: S-FLUSH
  checkpoint: CK-FLUSH
  outcome: 匹配 ROB 被重定向取消
  status: planned
- id: M-FLUSH-UNRELATED
  scenario: S-FLUSH
  checkpoint: CK-FLUSH
  outcome: 未命中与后入队条目继续
  status: planned
- id: M-RESPONSE-NO-DUP
  scenario: S-RESPONSE
  checkpoint: CK-RESPONSE
  outcome: 未收到终态时不重复发射
  status: planned
- id: M-RESPONSE-RETRY
  scenario: S-RESPONSE
  checkpoint: CK-RESPONSE
  outcome: failed 后同 ROB 重发
  status: planned
- id: M-RESPONSE-UNTIL-SUCCESS
  scenario: S-RESPONSE
  checkpoint: CK-RESPONSE
  outcome: finalSuccess 后不重发并释放容量
  status: planned
- id: M-CANCEL-CONTROL
  scenario: S-CANCEL-CONTROL
  checkpoint: CK-CANCEL
  outcome: 无关 cancel 输入不误伤条目
  status: planned
- id: M-CANCEL-TARGET
  scenario: S-CANCEL-TARGET
  checkpoint: CK-CANCEL
  outcome: 命中 cancel 精确抑制目标
  status: gap
  reason: 缺少 og0Cancel/ldCancel 生产者合法编码与取消窗口合同，当前不能形成合法 expected 或动态反例
scenarios:
- id: S-IDENTITY
  requirement: FC-IDENTITY
  stimulus: 以 input_inventory.json 登记的 IssueQueueStdMoud.sv 和完整 rtl 目录构建并加载真实 DUT；复核实例端口名，运行空队列时钟拍
  expected: 构建顶层为 IssueQueueStdMoud，固定接口与 2 enq/1 deq 端口可见，真实实例可在 reset 后运行
  oracle: 启动时提供的 issueQueueStdMoud/design.md 切分绑定与 input_inventory.json 身份记录
  completion: 构建回执和 DUT 实例身份一致，且一次真实时钟推进被 native 运行接收
  status: active
- id: S-RESET
  requirement: FC-RESET
  stimulus: 将 reset 拉高两个时钟沿后释放，保持两路 enq valid=0、flush=0、cancel=0，观察三个空队列周期
  expected: reset 生效后 deqDelay valid 与 wakeupToLRQ valid 均为 0；reset 释放后共享 ready 在状态更新拍恢复为 1
  oracle: 复位状态寄存器和空队列下一状态模型；规则来源为 RTL 推断，尚缺 owner 独立确认
  completion: 至少一个复位沿和复位释放后 3 个上升沿均完成真实端口采样且与期望一致
  status: active
- id: S-ENQ-READY
  requirement: FC-ENQ-READY
  stimulus: 复位释放后保持 srcState=0 逐条送入条目以阻止发射，观察 ready 变化；在 ready=0 时继续给出 valid 并改变 payload
  expected: 两路共享同一 ready；可接受容量的条目保留，超过容量或不可接纳条件的 valid 不产生接受
  oracle: 跟踪实际 valid&&ready 接受历史；容量上限来自 16 项绑定与 RTL 推断
  completion: 观察到 ready 由 1 到 0 的边界，超额 valid 被保持/丢弃且既存条目集合未被覆盖；在有限周期内无虚接受
  status: active
- id: S-ENQ0-ACCEPT
  requirement: FC-ENQ-ACCEPT
  stimulus: 在 ready=1 时仅置 io_enq_0_valid 一个拍，送入带唯一 ROB/opcode/sqIdx 的 ready 条目
  expected: 该 enq0 条目被接受并仅发射一次，导出身份和字段与输入一致
  oracle: 独立输入历史队列；只把 valid&&ready 拍登记为 accepted
  completion: 在有限等待拍内观察一次匹配身份 deqDelay，并核对无额外重复发射
  status: active
- id: S-ENQ1-ACCEPT
  requirement: FC-ENQ-ACCEPT
  stimulus: 在 ready=1 时仅置 io_enq_1_valid 一个拍，送入与 enq0 对照不同的 ROB/opcode/sqIdx
  expected: enq1 条目被接受并仅发射一次，导出身份与 enq1 输入一致
  oracle: 独立输入历史队列与实际两路握手记录
  completion: 在有限等待拍内观察一次匹配身份 deqDelay，且没有把未置 valid 的 enq0 接收
  status: active
- id: S-ENQ-DUAL
  requirement: FC-ENQ-ACCEPT
  stimulus: 在 ready=1 同拍置两路 enq valid，送入不同 ROB/opcode/sqIdx 的两个 ready 条目
  expected: 两个握手事务均被接受，每项在唯一 deq 端口恰好发射一次且字段各自保留
  oracle: 独立输入集合与唯一端口发射计数；双路相对年龄在本轮按接受拍标记并检查集合和数量，顺序不确定性保留
  completion: 两个身份均在有限窗口内发射一次，无覆盖、遗漏或跨身份字段混用
  status: active
- id: S-ISSUE-ELIGIBLE
  requirement: FC-ISSUE-ELIGIBLE
  stimulus: 依次接受 srcState=1 且 fuType 分别为 1<<17、1<<18、两者均置位的条目；另送 fuType=0 的未就绪对照
  expected: 前三个合法可发射条目在有限窗口内各发射一次；fuType=0 条目在无合法发射条件时不发射
  oracle: 固定配置类型域和独立 accepted/issued 状态模型；类型域来源于 RTL 推断
  completion: 每个正例得到一次 deqDelay，反例在观察窗口内保持静默且未被算作接受后发射
  status: active
- id: S-SOURCE-WAKEUP
  requirement: FC-SOURCE-READY
  stimulus: 接受 srcState=0、srcType=xp、psrc=0x2a 的条目；先给 pdest=0x2b 的不匹配 rfWen，再给 pdest=0x2a 的匹配 rfWen
  expected: 不匹配唤醒后仍不发射；匹配唤醒后条目在有界拍内发射一次，源数据来源与 reg/zero/imm 规则一致
  oracle: 独立寄存器就绪集合，仅在匹配有效唤醒时置 ready
  completion: 不匹配阶段至少 3 拍静默，匹配阶段有限窗口内出现同 ROB 发射且无重复
  status: active
- id: S-ORDER
  requirement: FC-ORDER
  stimulus: 连续 accept ROB-A、ROB-B、ROB-C，其中 B 的 srcState=0；先让 A/C 发射，再唤醒 B
  expected: eligible 条目按接受年龄 A、C、B 发射；阻塞 B 不会阻止后继 eligible C；每项一次
  oracle: 独立年龄 FIFO 与 ready 集合，选择最小年龄 eligible 项
  completion: 三个真实 deqDelay 的 ROB 序列与模型一致并在有限拍内结清
  status: active
- id: S-PAYLOAD
  requirement: FC-PAYLOAD
  stimulus: 接受一个互异字段的 ready 条目：ROB flag/value/isFormer、chanelIdx、fuType、isRVC、fuOpType、psrc、srcType、sqIdx、regCacheIdx 和 loadDependency
    均取可区分值
  expected: deqDelay 与 deqOg1Payload 对应字段逐项等于该握手输入；dataSources/rfBankRen/fpRen/loadDependency 派生值符合独立规则
  oracle: 该次握手保存的输入事务及独立字段派生函数，不读取 DUT 内部状态
  completion: 同一次 deqDelay valid 上完成全字段比较并确认只发射一次
  status: active
- id: S-WAKEUP-LRQ
  requirement: FC-WAKEUP-LRQ
  stimulus: 接受一个 ready store 条目并给出唯一 sqIdx；旁路保留一个 srcState=0 阻塞条目，使某拍无实际发射
  expected: 真实发射拍 wakeupToLRQ valid=1 且 sqIdx 与条目一致；无发射拍 wakeupToLRQ valid=0
  oracle: accepted 条的发射事件历史与 sqIdx 记录，按同拍 deqDelay 进行配对
  completion: 观察到一次发射对应一次 LRQ valid，以及至少一个静默拍无 LRQ valid
  status: active
- id: S-FLUSH
  requirement: FC-FLUSH
  stimulus: 接受 ROB-X 和 ROB-Y 且先阻塞；用 level=1、同三元组 ROB-X 触发 flush，随后释放源并序列化新 ROB-Z
  expected: ROB-X 不再发射；ROB-Y 与 flush 后新 ROB-Z 可正常发射，identity 不混淆
  oracle: 独立 ROB 精确匹配规则和未命中条目集合；跨环/older 边界未确认
  completion: flush 后观察窗口内 ROB-X 零发射，ROB-Y 和 ROB-Z 各发射一次
  status: active
- id: S-RESPONSE
  requirement: FC-RESPONSE
  stimulus: 发射一个 ready 条目。阶段一不置响应并观察静默；阶段二置 failed=1；再次发射后置 finalSuccess=1，再尝试入队新 ROB
  expected: 无终态时不重复发射；failed 后同 ROB 可重发一次；finalSuccess 后不再重发且容量释放接受新 ROB
  oracle: 独立 issued 状态机：发射置 issued，failed 清 issued，finalSuccess 清 valid
  completion: 依次完成静默窗口、失败后重发和成功后接纳新条目三个结果并逐拍核对
  status: active
- id: S-CANCEL-CONTROL
  requirement: FC-CANCEL
  stimulus: 接受 ready 条目并保持所有会命中该条目的 og0Cancel/ldCancel 为 0；另在无关位施加 cancel 但保持控制位不匹配
  expected: 无关取消输入不抑制 ready 条目的正常发射，也不产生额外 LRQ 唤醒
  oracle: 只检验无关身份不被错误取消的控制性质；匹配取消目标与窗口不声称已定义
  completion: 在无关 cancel 条件下 ready 条目发射一次，且无 lrq/cancel 副作用误伤
  status: active
- id: S-CANCEL-TARGET
  requirement: FC-CANCEL
  stimulus: 待 owner 给出 og0Cancel 位和 ldCancel/loadDependency 合法编码与取消窗口后，构造命中与未命中成对事务
  expected: 命中事务被精确抑制，未命中事务正常发射；精确目标由独立合同确定
  oracle: 缺少独立合同，当前不能定义正确 expected
  completion: 取得上游合同、确认编码并用成对控制复验后才可关闭
  status: deferred
  reason: 固定顶层虽有 cancel 端口，但现有资料没有生产者编码和取消时机合同；禁止自行指定非法探针
```
