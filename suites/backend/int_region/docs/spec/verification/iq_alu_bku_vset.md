
# IssueQueueAluBkuVset 验证规格

## 验证范围与依据

本规格验证 `IssueQueueAluBkuVset` 的 20 条目共享 ALU/BKU/VSET 发射队列切片，不验证下游 FU 的算术结果、ROB/CSR 写入或整核端到端。行为矩阵以 [设计规格](../design/iq_alu_bku_vset.md) 的 FG/FC/CK 和 [逐行来源映射](iq_alu_bku_vset-line-map.md) 为依据。

当前没有独立确认的发射队列时序合同，因此除 `FC-COUNT` 保持 open 之外，队列行为预期均为 `inferred`。VSET 的 `oldVType` 与架构 VL 保留/更新属于上层 VSetUnit/CSR 合同，`FC-VSET-ARCH` 在本切片为 out-of-domain；本切片只比较出队字段、年龄顺序和可见载荷。

## 行为划分与独立预期

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/比较位置 | 状态 |
|---|---|---|---|---|---|
| ENQ | 复位后 ready 可接受，enq_0/enq_1 分别有效、双路有效或无有效 | 单路/双路影响接受身份数 | 正确保留每个合法接受项；错误丢项或错记接受 | `deqDelay_0_valid` 身份集合与输入历史 | active |
| FLUSH-ENQ | ready 高时 flush 与 valid 同拍 | flush 压制同拍准入是独立边界 | 错误接受会多出一个身份 | 该拍不在期望历史中 | active |
| ISSUE | 多条目已就绪，覆盖入队/简单/复杂条目与源未就绪对照 | 年龄和可发射资格决定不同选择 | 错误会选错身份、重复发射或永不完成 | `deqDelay_0_bits_robIdx/pdest/fuType` 与软件队列模型 | active |
| SOURCE | 一个或多个源初始 busy，再用合法 WB/IQ 唤醒匹配 pdest | 源门控和唤醒路由是不同结果域 | 过早发射或唤醒后仍不发射 | 选择前禁止 valid；唤醒后按模型完成 | active |
| PAYLOAD | 接受具有互异 robIdx/pdest/vlWen/psrc/imm/selImm/vtype 的合法 uop | 不同字段可独立被裁剪或错配 | 任何字段被改写都会与输入历史不同 | `deqDelay_0_bits_*`、`deqOg1Payload_0_*` 逐字段 | active |
| VSET | 普通合法 VSET 与定向 x0,x0,x2 形态，在队列中与普通 uop 按年龄竞争 | 普通配置和保留 VL 形态需区分 | VSET 字段错配或顺序违背可发射规则 | 出队 VSET 字段与输入事务绑定 | active |
| BUSY | 忙表对应位置位/清零，随后合法 OG 响应 | 门控与忙表写是两个独立结果域 | 阻塞失效或写回位错配 | 忙表输出与出队资格逐拍 | active |
| CONTROL | 匹配/不匹配 ROB 的 flush，以及 OG0/load cancel/无取消对照 | flush 同时包含取消和保留两类 | 误杀保留项或不取消匹配项 | 后续出队/唤醒身份集合 | active |
| RESET | 队列非空且完成过发射后复位，释放后接新事务 | 清理与恢复是两个结果域 | 旧项复活、残留 valid 或新项不可用 | 复位窗口及释放后有限完成 | active |
| COUNT | 空/单条/多条/发射后 | 计数定义尚未获得独立确认 | 无法判定正确/错误 | `io_validCntDeqVec_0` | deferred |
| VSET-ARCH | 更高层 VSetUnit/CSR 的合法配置切换 | 本切片无 oldVType/CSR 端口 | 本层无法观察架构保持结果 | 仅在父实例/CSR 边界扩展 | out-of-domain |

## 场景与完成义务

以下 `stimulus` 是端口事务和时序，不是测试 API 名称。生产者与消费者角色只描述单元环境中的协议位置；场景结束必须满足对应完成义务，不能只看一次 `valid` 命中。

```yaml
kind: verification
dut: IssueQueueAluBkuVset
behavior_matrix:
  - id: M-ENQ-SINGLE
    scenario: S-ENQ-SINGLE
    checkpoint: CK-ENQ-SINGLE
    outcome: 单路与双路合法 enqueue 的身份均被接受且在有限窗口内各完成一次
    status: planned
  - id: M-ENQ-FLUSH
    scenario: S-ENQ-SINGLE
    checkpoint: CK-ENQ-FLUSH
    outcome: flush 同拍的 enqueue 输入不出现在后续出队或期望身份中
    status: planned
  - id: M-ISSUE-AGE
    scenario: S-ISSUE
    checkpoint: CK-ISSUE-AGE
    outcome: 年龄仲裁在入队/简单/复杂条目间选择最老可发射项
    status: planned
  - id: M-ISSUE-COMPLETE
    scenario: S-ISSUE
    checkpoint: CK-ISSUE-COMPLETE
    outcome: 连续合法请求逐身份完成且无重复、无丢失
    status: planned
  - id: M-SOURCE-BLOCK
    scenario: S-SOURCE
    checkpoint: CK-SOURCE-GATE
    outcome: 未就绪源使条目在观察窗口内不发射
    status: planned
  - id: M-SOURCE-WAKE
    scenario: S-SOURCE
    checkpoint: CK-SOURCE-GATE
    outcome: 合法写回或队列唤醒匹配后，条目转为可发射并完成
    status: planned
  - id: M-WAKEUP-RFWEN
    scenario: S-WAKEUP
    checkpoint: CK-WAKEUP-ROUTE
    outcome: wakeupToIQ 的 valid、pdest 与 rfWen 对应已发射选择 uop
    status: planned
  - id: M-WAKEUP-LAT
    scenario: S-WAKEUP
    checkpoint: CK-WAKEUP-ROUTE
    outcome: ALU/VSET 与 BKU 的唤醒在各自预期拍距出现，is0Lat 与类型一致
    status: planned
  - id: M-PAYLOAD-DEQ
    scenario: S-PAYLOAD
    checkpoint: CK-PAYLOAD-FIELDS
    outcome: deqDelay 输出的 fuType、ROB、pdest、写使能、源选择、依赖和 rcIdx 与对应输入一致
    status: planned
  - id: M-PAYLOAD-OG1
    scenario: S-PAYLOAD
    checkpoint: CK-PAYLOAD-FIELDS
    outcome: deqOg1Payload 的 opType、imm、selImm、vtype 与 psrc 与对应输入一致
    status: planned
  - id: M-VSET-ORDINARY
    scenario: S-VSET
    checkpoint: CK-VSET-FIELDS
    outcome: 普通合法 VSET 的 fuType、opType、vtype 与 vlWen 在出队拍保持
    status: planned
  - id: M-VSET-X0X2
    scenario: S-VSET
    checkpoint: CK-VSET-FIELDS
    outcome: 定向 x0,x0,x2 形态的合法 VSET 字段被原样转发，且相对年龄符合队列模型
    status: planned
  - id: M-BUSY-BLOCK
    scenario: S-BUSY
    checkpoint: CK-BUSY-GATE
    outcome: 对应忙表位置位时匹配条目被阻塞且不产生出队
    status: planned
  - id: M-BUSY-ALLOW
    scenario: S-BUSY
    checkpoint: CK-BUSY-GATE
    outcome: 忙表未阻塞时同一合法条目可以完成
    status: planned
  - id: M-BUSY-WRITE
    scenario: S-BUSY
    checkpoint: CK-BUSY-RESPONSE
    outcome: 合法出队与响应后的 wbBusyTableWrite 位状态符合独立忙表模型
    status: planned
  - id: M-FLUSH-MATCH
    scenario: S-FLUSH
    checkpoint: CK-FLUSH-BLOCK
    outcome: 匹配 flush 的条目不产生后续出队或派生唤醒
    status: planned
  - id: M-FLUSH-PRESERVE
    scenario: S-FLUSH
    checkpoint: CK-FLUSH-BLOCK
    outcome: 未被 flush 匹配的条目仍保留并可完成
    status: planned
  - id: M-CANCEL-OG
    scenario: S-CANCEL
    checkpoint: CK-CANCEL-BOUNDARY
    outcome: 合法 OG0 cancel 对被选/在途条目的可见发射结果与无取消对照不同
    status: planned
  - id: M-CANCEL-LOAD
    scenario: S-CANCEL
    checkpoint: CK-CANCEL-BOUNDARY
    outcome: 匹配 load dependency 的 cancel 抑制相关发射/唤醒，未匹配对照保留
    status: planned
  - id: M-CANCEL-CONTROL
    scenario: S-CANCEL
    checkpoint: CK-CANCEL-BOUNDARY
    outcome: 无取消对照正常完成，证明取消不是恒定屏蔽输出
    status: planned
  - id: M-RESET-CLEAR
    scenario: S-RESET
    checkpoint: CK-RESET-CLEAR
    outcome: 复位后无遗留 deqDelay valid 或 wakeupToIQ 宣告
    status: planned
  - id: M-RESET-RECOVER
    scenario: S-RESET
    checkpoint: CK-RESET-RECOVER
    outcome: 复位释放后新 uop 可接受并完成一次，旧 uop 不复活
    status: planned
  - id: M-COUNT-MODEL
    scenario: S-COUNT
    checkpoint: CK-COUNT-MODEL
    outcome: validCntDeqVec 与独立状态计数关系
    status: gap
    reason: 缺少有效计数的独立定义（下溢/饱和、已发射与 final response 修正），无法判定预期；由设计 owner 确认后补定向比较
  - id: M-VSET-ARCH
    scenario: S-VSET-ARCH
    checkpoint: CK-VSET-ARCH-BOUNDARY
    outcome: VSET 架构 oldVType 与 VL 保持
    status: out-of-domain
    reason: 本切片顶层不含 oldVType/VL CSR，须在 IssueQueue 父实例、VSetUnit 与 CSR 边界验证
scenarios:
  - id: S-ENQ-SINGLE
    requirement: FC-ENQ
    stimulus: 复位释放后分别在 enq_0 和 enq_1 送入不同 robIdx/pdest 的合法 uop，再在 ready 拍同时送两路；另在 ready 高拍拉高 flush 与 valid
    expected: 仅 ready&&valid&&!flush 的项进入队列；单路/双路接受身份集合与输入历史一致
    oracle: 上层 dispatcher ready 合同与独立输入事务历史；当前因缺少确认合同按 inferred 比较
    completion: 所有合法接受且未取消身份在有限窗口内恰好出队一次；flush 同拍身份为零次
    status: active
  - id: S-ISSUE
    requirement: FC-COMPLETE
    stimulus: 依序送入覆盖入队条目、简单条目和复杂条目的多组可发射 uop，保持所有源就绪且不让 flush/cancel 参与
    expected: 单路每拍最多一个出队，优先选择最老的可发射身份，最终全部各完成一次
    oracle: 独立年龄队列与可发射资格模型；不读取 DUT 内部条目作 expected
    completion: 输入已接受集合与出队已比较身份集合相等，循环结束后空队列观察窗口无额外 valid
    status: active
  - id: S-SOURCE
    requirement: FC-SOURCE
    stimulus: 送入源状态 busy 的条目，先观察无唤醒窗口，再以匹配 pdest 的合法 WB/IQ wakeup 使源就绪；覆盖单源与双源
    expected: 源未全就绪前无发射；全部匹配源就绪后按队列模型可发射
    oracle: 独立按 psrc/pdest 和 rfWen 维护的源依赖状态机
    completion: 未就绪期间的零出队和唤醒后的完成都观察到，超时即失败
    status: active
  - id: S-WAKEUP
    requirement: FC-SOURCE
    stimulus: 发送 rfWen=0/1 的 ALU、VSET、BKU 合法 uop，记录 deqDelay 与 wakeupToIQ 的首有效拍和载荷
    expected: 仅应写回的选择 uop 产生对应 pdest/rfWen 唤醒；ALU/VSET 与 BKU 的拍距符合独立延迟模型
    oracle: 队列发射历史、FuType 类别和独立 wakeup 延迟表
    completion: 每类节点已比较且无额外伪造唤醒；未实现合同部分保留 UNCERTAIN
    status: active
  - id: S-PAYLOAD
    requirement: FC-PAYLOAD
    stimulus: 接受多条每个可导出现端口字段均互异的合法 uop，逐项标记 robIdx/pdest 身份并在出队拍读取两个输出 bundle
    expected: 同一被选输入项的可见字段逐项保持不变，跨端口字段属于同一身份
    oracle: 输入事务记录与字段宽度/编码表，而非生成 RTL 输出
    completion: 所有 planned 字段比较完成，且没有以常量或另一份 expected 替代 DUT 快照
    status: active
  - id: S-VSET
    requirement: FC-VSET
    stimulus: 先送入普通合法 VSET，再送入 decoder 形态的 x0,x0,x2 目标 uop 和一条普通 ALU 对照，均满足合法源就绪；分别标记两种编码来源以避免混用 package 两段式与单 uop
    expected: VSET fuType/opType/vtype/vlWen/pdestVl 原样出现在对应输出拍，非 VSET 对照仍按年龄模型发射；不读取 oldVType 作为本层 expected
    oracle: Opcode/VsetDecoder 资料给出的合法编码字段和独立输入顺序历史
    completion: 普通配置与定向形态各自完成字段/顺序比较；oldVType/CSR 行为保持上层未验证
    status: active
  - id: S-BUSY
    requirement: FC-BUSY
    stimulus: 先对某 fuType 发对应忙表置位并送入可发射 uop，再清忙表/发合法响应并送入相同条目；同时记录 deq 与 OG 响应后的忙表写输出
    expected: 忙表位对应条目被阻塞，清除后完成；写输出符合独立忙表状态模型
    oracle: FuBusyTable 语义与独立一位忙表/延迟模型，具体脉冲规则未确认时保持 uncertain
    completion: 阻塞、允许和响应三部分均实际观察；未确认响应规则不标为 PASS
    status: active
  - id: S-FLUSH
    requirement: FC-FLUSH
    stimulus: 入队可发射 A（robIdx=3）与暂不可发射 B（robIdx=5），对 A 的 ROB 发定向 flush，并检查 B 后续恢复发射
    expected: A 及其派生唤醒不出现；B 保留并在源就绪后完成；同拍入队不进入队列
    oracle: 独立 ROB 匹配谓词（当前 inferred）与输入事务集合
    completion: A 零次、B 一次、flush 同拍入队零次都完成比较
    status: active
  - id: S-CANCEL
    requirement: FC-FLUSH
    stimulus: 对合法在途 uop 分别施加匹配 OG0 cancel、匹配 load dependency cancel 和无取消对照
    expected: 取消样本不得产生相应完成/唤醒；对照样本正常完成。取消谓词未独立确认的部分保留 uncertain
    oracle: 独立取消事件与待完成事务关系模型
    completion: 三种结果均观察，取消不存在时不得误杀；未决规则不冒充 PASS
    status: active
  - id: S-RESET
    requirement: FC-RESET
    stimulus: 在队列非空并已产生一次出队后拉高 reset 保持，释放后立即送入一个新事务
    expected: 复位有效后旧 valid/唤醒清零，释放后新事务可接受并完成一次，旧事务不复活
    oracle: 复位瞬态/恢复时序模型和输入历史
    completion: 复位窗口无残留有效输出，旧事务零次、新事务一次
    status: active
  - id: S-COUNT
    requirement: FC-COUNT
    stimulus: 空、单条、多条、发射后和响应组合均在各拍记录 validCntDeqVec
    expected: 等待设计 owner 确认精确定义后再判定
    oracle: 尚无独立计数合同
    completion: 取得计数定义并完成逐拍模型比较后才可关闭
    status: deferred
    reason: FC-COUNT 为 open；不能从不完整实现公式反推预期，保留 blocked 直至合同确认
  - id: S-VSET-ARCH
    requirement: FC-VSET-ARCH
    stimulus: 在更高层 VSetUnit/CSR 边界创建合法旧配置与新配置切换
    expected: 由 VSetUnit/CSR 事务合同与 Sail 语义判定；本切片不产生该响应
    oracle: vext_vset_insts.sail.md 的非法配置、AVL/VLMAX 与 VL 写回语义
    completion: 上层边界有观察端口并完成动态比较后关闭；当前仅登记责任
    status: out-of-domain
    reason: 本 DUT 顶层无 oldVType 与 VL CSR 输出，不能在本切片收口

```

## 退出与残余

三个交付边界必须分开：测试环境/报告交付可完成，但功能验收只有在全部 active 场景和 planned 矩阵均真实运行并比较通过、没有真实 FAIL 或设施错误时才成立。`S-COUNT` 因 open 缺口保持 deferred 并使整体硬件验收 INCOMPLETE；`S-VSET-ARCH` 在本切片为 out-of-domain，需要父实例补充证据。真实 DUT 上出现的设计差异保留为 FAIL，不用文档残余抹平。

所有 active 场景使用当前原生构建和本任务固定运行记录；逐例 PASS/FAIL、nodeid 与覆盖统计写入 `docs/reviews/` 和最终报告，不回写本规格正文。
