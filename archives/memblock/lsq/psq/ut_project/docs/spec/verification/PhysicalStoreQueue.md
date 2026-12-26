
# PhysicalStoreQueue 验证规格

## 行为划分与范围

本规格依据 ut_project/docs/spec/design/PhysicalStoreQueue.md 的 15 个 behavior_groups、27 条 requirements 与 27 个 checkpoints，细化验证场景与类别 × 结果域矩阵。输入盘点 documents 为空（derive），设计依据仍为 inferred/open；本阶段只定义合法刺激、独立预期、观察点与完成义务，不填写尚未执行的 pass/fail。

场景按事务/历史类别划分，覆盖空队列、单条、乱序就绪、背压多拍、环绕、取消恢复、特殊路径与合法并发。大空间（size×offset、3 lane forward、64 槽×双 lane、特殊路径×背压、混合随机）采用定向边界加代表性组合与固定种子抽样，不要求全笛卡尔积；未覆盖格在矩阵中保留 gap 并说明补法与承接方。

独立预期来源统一为公开输入历史与接口合同，不从 DUT 内部数组读取答案；RTL/Scala 仅用于候选行为与相位核对，不冒充 confirmed。下表中每个 planned 表示计划中的检查义务，不是 PASS。

## 类别 × 结果域矩阵

| 类别 | 正常完成域 | 背压/保持域 | 取消/复位域 | 错误/异常域 | 未确认或出域 |
|---|---|---|---|---|---|
| G-IFACE | PSQ-IFACE-VALIDONLY planned | PSQ-IFACE-DECOUPLED planned | PSQ-RESET-INFLIGHT planned | na：接口组无独立错误端口 | out-of-domain：上游 producer 非法发射与虚构 ready |
| G-RESET | PSQ-RESET-IDLE planned | PSQ-RESET-INFLIGHT planned | PSQ-RESET-INFLIGHT planned | gap：复位取消终态合同 open | gap：启动未知窗口精确边界 |
| G-WRITE | PSQ-WRITE-STA-LANE planned、PSQ-WRITE-STD-LANE planned | PSQ-WRITE-STA-LANE planned | PSQ-WRITE-STA-CANCEL planned | gap：同拍取消优先级独立依据 | out-of-domain：同拍同槽双写 |
| G-STAGE | PSQ-STAGE-S2-PAIR planned、PSQ-STAGE-CROSS16 planned | PSQ-STAGE-UQ-READY planned | PSQ-WRITE-STA-CANCEL planned | PSQ-STAGE-S2-PAIR planned（hasException） | gap：DevicePbmtNc 编码 5 张力；out-of-domain：伪造第二页 |
| G-READY | PSQ-READY-VEC planned、PSQ-READY-EMPTY-FULL planned | PSQ-READY-WRAP planned | PSQ-READY-REDIRECT planned | na：无独立错误域 | gap：full 阈值 >128 与 >=128 |
| G-PERMIT | PSQ-PERMIT-GATE planned | PSQ-PERMIT-EXCEPTION planned | PSQ-PERMIT-EXCEPTION planned | PSQ-STAGE-S2-PAIR planned（异常不提交） | gap：异常项取消/恢复政策 |
| G-BYTE | PSQ-BYTE-SIZE-OFFSET planned、PSQ-BYTE-WB-NC planned | PSQ-DEQ-ESB planned | na：字节路径无独立取消域 | gap：vector offset-free 不可达 | out-of-domain：非法 size 编码 |
| G-FORWARD | PSQ-FORWARD-PIPE planned | PSQ-FORWARD-SAFETY planned（wait） | PSQ-READY-REDIRECT planned | PSQ-FORWARD-SAFETY planned（invalid） | gap：VA/PA 别名与 MDP 合同；历史 alias FAIL |
| G-DEQ | PSQ-DEQ-ORDINARY planned、PSQ-DEQ-ESB planned | PSQ-DEQ-ESB planned | PSQ-DEQ-MIXED-ORDER planned | gap：special order 历史 FAIL | gap：credit/接收合同与完成身份顺序 |
| G-SPECIAL | PSQ-SPECIAL-NC-IO planned、PSQ-SPECIAL-CBO planned | PSQ-SPECIAL-WB planned | PSQ-SPECIAL-WB planned | PSQ-SPECIAL-EXCEPTION planned（CBO denied/corrupt） | gap：Uncache resp 错误位与 idResp 身份缺端口；gap：wb_error/zero_owner/split_wline |
| G-RECOVER | PSQ-RECOVER-REUSE planned | PSQ-RECOVER-REDIRECT planned | PSQ-RECOVER-REDIRECT planned | PSQ-RECOVER-REUSE planned（旧异常不泄漏） | gap：取消沿与晚到写归属 open |
| G-CAPACITY | PSQ-CAPACITY-BOUNDS planned | PSQ-CAPACITY-FORCEWRITE planned | na：无独立取消域 | gap：full 阈值与缺端口 | out-of-domain：越界发行超过 64/128 |
| G-CONCURRENT | PSQ-CONCURRENT-CONTROLLED planned | PSQ-CONCURRENT-SEEDED planned | PSQ-CONCURRENT-SEEDED planned | gap：历史完整域随机 FAIL | gap：完整域合法性与特殊项发射约束 open |
| G-CHILD | PSQ-CHILD-REAL-INST planned | PSQ-CHILD-FAIL-REPRO planned | na：子块组合无独立取消域 | gap：历史子块失败复现 | out-of-domain：子块单测替代父级组合 |
| G-OBSERVATION | PSQ-OBS-AUDIT planned | na：静态核对无背压域 | na：静态核对无取消域 | gap：缺失字段合同待确认 | out-of-domain：perf/debug/diffStore；na：vecInactive/WFI |

未分类项：当前无未归类输入或字段；所有 27 条 requirement 均由上表与 scenarios 承接。大空间抽样说明与残余见各 scenario 的 completion 与 gap 条目。

## 场景与完成义务

以下 YAML 中 planned 仅为计划，gap/na/out-of-domain 均写明原因；pass/fail 待后续真实运行与同轮回执填写。

```yaml
kind: verification
dut: PhysicalStoreQueue
behavior_matrix:
- scenario: PSQ-IFACE-VALIDONLY
  outcome: Valid-only 端口按发射拍采样且无 ready 依赖
  status: planned
- scenario: PSQ-IFACE-VALIDONLY
  outcome: valid=0 拍 payload 不参与状态更新
  status: planned
- scenario: PSQ-IFACE-VALIDONLY
  outcome: 为 Valid-only 输入虚构 ready 接受义务
  status: out-of-domain
  reason: 端口无 ready，属于接口合同错误，不是 DUT 行为域
- scenario: PSQ-IFACE-DECOUPLED
  outcome: valid&&ready 上升沿传递与背压保持
  status: planned
- scenario: PSQ-IFACE-DECOUPLED
  outcome: 输出端口仅观察不驱动
  status: planned
- scenario: PSQ-IFACE-DECOUPLED
  outcome: 上游 producer 未按 valid 保持的非法事务
  status: out-of-domain
  reason: 违反 producer 合同，由上层代理保证不产生
- scenario: PSQ-RESET-IDLE
  outcome: 空队列复位后新 UID 完成
  status: planned
- scenario: PSQ-RESET-IDLE
  outcome: 启动未知窗口与复位生效沿精确合同
  status: gap
  reason: 复位边界待设计负责人确认，当前仅按 RTL 观察窗口记录
- scenario: PSQ-RESET-INFLIGHT
  outcome: 活动事务复位后旧事务无副作用且新 UID 完成
  status: planned
- scenario: PSQ-RESET-INFLIGHT
  outcome: 复位取消终态与等待响应取消边界
  status: gap
  reason: 独立复位合同缺失（PSQ-RESET-001 open），需 owner 确认终态
- scenario: PSQ-WRITE-STA-LANE
  outcome: 双 lane 不同槽 STA 写入与一拍延迟 ready 位图
  status: planned
- scenario: PSQ-WRITE-STA-LANE
  outcome: isLastRequest=0 首请求不置 addrValid、末请求置位
  status: planned
- scenario: PSQ-WRITE-STA-LANE
  outcome: tlbMiss=1 抑制 addrValid 且重试同 UID
  status: planned
- scenario: PSQ-WRITE-STA-LANE
  outcome: 64 槽递增与环绕
  status: planned
- scenario: PSQ-WRITE-STA-LANE
  outcome: 两 lane 同拍写同一物理槽
  status: out-of-domain
  reason: 违反同拍互斥合法域，外部发行账本保证不产生
- scenario: PSQ-WRITE-STA-CANCEL
  outcome: 同拍 STA set 优先于 deqCancel/needCancel
  status: planned
- scenario: PSQ-WRITE-STA-CANCEL
  outcome: 取消与新写同拍跨接口优先级独立依据
  status: gap
  reason: 依据为 inferred，需 owner 确认竞争优先级
- scenario: PSQ-WRITE-STD-LANE
  outcome: 双 lane STD 128-bit 数据与 dataValid 独立置位
  status: planned
- scenario: PSQ-WRITE-STD-LANE
  outcome: cbo.zero 强制写 0
  status: planned
- scenario: PSQ-WRITE-STD-LANE
  outcome: STA 先/STD 先/同拍及 64 槽覆盖无残留
  status: planned
- scenario: PSQ-STAGE-S2-PAIR
  outcome: S2 同 lane 配对写入属性并清 waitStoreS2
  status: planned
- scenario: PSQ-STAGE-S2-PAIR
  outcome: hasException 抑制提交与写出
  status: planned
- scenario: PSQ-STAGE-S2-PAIR
  outcome: 无前拍 STA 的 S2 不写入任何槽
  status: planned
- scenario: PSQ-STAGE-S2-PAIR
  outcome: TLB miss 重试与 S2 producer 相位合同
  status: gap
  reason: S2 producer 合同待接口负责人确认（PSQ-STAGE-001 inferred）
- scenario: PSQ-STAGE-TLB-RETRY
  outcome: tlbMiss 不提前置 ready、重试成功后完成
  status: planned
- scenario: PSQ-STAGE-TLB-RETRY
  outcome: 重试 UID 身份与延迟边界
  status: gap
  reason: producer 重试合同未独立确认
- scenario: PSQ-STAGE-MEMTYPE
  outcome: 可缓存 000 走 Sbuffer
  status: planned
- scenario: PSQ-STAGE-MEMTYPE
  outcome: MemoryPbmtNc 001 与 MemoryPbmtIo 010 走 Uncache 请求且字段一致
  status: planned
- scenario: PSQ-STAGE-MEMTYPE
  outcome: DevicePbmtIo 111 走 Uncache 请求
  status: planned
- scenario: PSQ-STAGE-MEMTYPE
  outcome: DevicePbmtNc 101 与源码注释编码 5 张力
  status: gap
  reason: 源码属性表与断言存在张力（PSQ-STAGE-002 open），待设计负责人确认
- scenario: PSQ-STAGE-CROSS16
  outcome: 跨 16B 非跨页首末请求两段字节
  status: planned
- scenario: PSQ-STAGE-CROSS16
  outcome: 跨页首末请求经真实 UQ 第二 PA
  status: planned
- scenario: PSQ-STAGE-CROSS16
  outcome: 首请求不提前 addrValid 且 deqPtr 仅尾段移动一次
  status: planned
- scenario: PSQ-STAGE-CROSS16
  outcome: 非跨页请求伪造第二页 PA
  status: out-of-domain
  reason: 违反合法输入域，不产生非法第二页
- scenario: PSQ-STAGE-UQ-READY
  outcome: UQ ready 仅在非满、addrReadyPtr 匹配且无 redirect 时有效
  status: planned
- scenario: PSQ-STAGE-UQ-READY
  outcome: 双 lane 入队与 Deq 消费或取消结清
  status: planned
- scenario: PSQ-STAGE-UQ-READY
  outcome: UQ 第二页命中时 forwardInvalid=1
  status: planned
- scenario: PSQ-READY-VEC
  outcome: 就绪位图一拍寄存且对应独立账本
  status: planned
- scenario: PSQ-READY-VEC
  outcome: 连续前缀每拍最多跨 4 且不越过 physicalUpper
  status: planned
- scenario: PSQ-READY-VEC
  outcome: 乱序就绪洞不被跨过
  status: planned
- scenario: PSQ-READY-VEC
  outcome: 64 槽环绕 flag 与 value 正确
  status: planned
- scenario: PSQ-READY-REDIRECT
  outcome: redirect 一拍寄存后 ready 指针回拨
  status: planned
- scenario: PSQ-READY-REDIRECT
  outcome: 取消未 committed 槽不视为就绪
  status: planned
- scenario: PSQ-READY-REDIRECT
  outcome: 区间内 committed 槽保持
  status: planned
- scenario: PSQ-READY-EMPTY-FULL
  outcome: empty 三指针相等判定
  status: planned
- scenario: PSQ-READY-EMPTY-FULL
  outcome: physicalUpper 一拍寄存随 deq 推进
  status: planned
- scenario: PSQ-READY-EMPTY-FULL
  outcome: full 由虚拟距离判定且不等于物理 64 满
  status: planned
- scenario: PSQ-READY-EMPTY-FULL
  outcome: full 阈值 >128 与 >=128 边界
  status: gap
  reason: 阈值口径待设计负责人确认（PSQ-READY-002 inferred）
- scenario: PSQ-READY-WRAP
  outcome: 128 虚拟项多圈环绕与四圈身份
  status: planned
- scenario: PSQ-READY-WRAP
  outcome: 越界发行超过 64 物理窗口或 128 虚拟项
  status: out-of-domain
  reason: 违反合法发行域，由 VSQ 代理保证不产生
- scenario: PSQ-PERMIT-GATE
  outcome: 未许可或未 allValid 槽不写出不释放
  status: planned
- scenario: PSQ-PERMIT-GATE
  outcome: preCommit 或 retired 许可后按序提交且每拍最多 4 项
  status: planned
- scenario: PSQ-PERMIT-GATE
  outcome: sqDeq 释放清 committed 并允许同槽新代
  status: planned
- scenario: PSQ-PERMIT-GATE
  outcome: 异常项不提交后的取消或恢复政策
  status: gap
  reason: 独立政策待 owner 确认（PSQ-PERMIT-001 inferred）
- scenario: PSQ-PERMIT-EXCEPTION
  outcome: hasException 与 waitStoreS2 阻塞 commit 前缀
  status: planned
- scenario: PSQ-PERMIT-EXCEPTION
  outcome: 阻塞期间写出释放为 0 且取消后无副作用
  status: planned
- scenario: PSQ-BYTE-SIZE-OFFSET
  outcome: size 0..4 与 offset 0..15 对齐移位与掩码
  status: planned
- scenario: PSQ-BYTE-SIZE-OFFSET
  outcome: 跨 word 与跨 16B 首末段 mask 及地址
  status: planned
- scenario: PSQ-BYTE-SIZE-OFFSET
  outcome: 跨页次段地址来自真实 UQ
  status: planned
- scenario: PSQ-BYTE-SIZE-OFFSET
  outcome: cbo.zero 写零并置 wline
  status: planned
- scenario: PSQ-BYTE-SIZE-OFFSET
  outcome: vector 连续 store offset-free 特例
  status: gap
  reason: vecInactive 恒 0 且向量非连续不支持（OBS-05），当前构建不可达
- scenario: PSQ-BYTE-SIZE-OFFSET
  outcome: size 编码大于 4 或非法对齐
  status: out-of-domain
  reason: 超出合法 size 编码域，不产生非法激励
- scenario: PSQ-BYTE-WB-NC
  outcome: NC 与 WB 按 vaddr[3] 选择 64-bit data 与 mask
  status: planned
- scenario: PSQ-BYTE-WB-NC
  outcome: 跨 word 边界字节不落错半区
  status: planned
- scenario: PSQ-FORWARD-PIPE
  outcome: 3 lane S0 到 S1 到 S2 固定两拍响应
  status: planned
- scenario: PSQ-FORWARD-PIPE
  outcome: s1Kill 取消对应拍响应
  status: planned
- scenario: PSQ-FORWARD-PIPE
  outcome: 年龄域与最年轻匹配、无匹配全 0
  status: planned
- scenario: PSQ-FORWARD-PIPE
  outcome: LoadUnit 两拍时延与 s1Req.paddr、s1Kill 相位合同
  status: gap
  reason: 接口相位待 LoadUnit 负责人确认（PSQ-FORWARD-001 inferred）
- scenario: PSQ-FORWARD-ALIAS
  outcome: VA/PA 别名查询观察 matchInvalid、forwardMask 与 forwardData
  status: planned
- scenario: PSQ-FORWARD-ALIAS
  outcome: VA/PA 别名正确性与 matchInvalid 语义及历史 FAIL 复现
  status: gap
  reason: 独立别名规则未确认（PSQ-FORWARD-002 open），历史老 PA 数据返回 FAIL 须真实复现
- scenario: PSQ-FORWARD-SAFETY
  outcome: 多重叠非完全覆盖时 forwardInvalid=1
  status: planned
- scenario: PSQ-FORWARD-SAFETY
  outcome: CBO 非 zero 不提供 dataValid
  status: planned
- scenario: PSQ-FORWARD-SAFETY
  outcome: UQ 第二页命中时 forwardInvalid=1
  status: planned
- scenario: PSQ-FORWARD-SAFETY
  outcome: 选中槽无 dataValid 时置 dataInvalid 并给 SqPtr
  status: planned
- scenario: PSQ-FORWARD-SAFETY
  outcome: loadWaitStrict 与 loadWaitBit 等待及 addrInvalid 身份
  status: planned
- scenario: PSQ-FORWARD-SAFETY
  outcome: MDP 等待合同与 CBO 转发策略
  status: gap
  reason: wait 与 MDP 合同待 owner 确认（PSQ-FORWARD-003 inferred）
- scenario: PSQ-DEQ-ORDINARY
  outcome: 普通 store 写 Sbuffer 与 sqDeq 单次释放
  status: planned
- scenario: PSQ-DEQ-ORDINARY
  outcome: 双 lane 与 Sbuffer 背压及 credit 一拍延迟
  status: planned
- scenario: PSQ-DEQ-ORDINARY
  outcome: cross16B 尾段接受仅一次释放
  status: planned
- scenario: PSQ-DEQ-ORDINARY
  outcome: sqDeq 反馈一拍寄存与 sqDeqPtr 一致
  status: planned
- scenario: PSQ-DEQ-ORDINARY
  outcome: Sbuffer 接收合同与 credit 反馈精确时序
  status: gap
  reason: credit 与接收合同待 Sbuffer 负责人确认（PSQ-DEQ-001 inferred）
- scenario: PSQ-DEQ-ESB
  outcome: 背压期间 writeToSbuffer valid 与 bits 稳定
  status: planned
- scenario: PSQ-DEQ-ESB
  outcome: 双端口顺序与 port1 依赖 port0 fire
  status: planned
- scenario: PSQ-DEQ-ESB
  outcome: 同拍出入复用与指针按 PopCount 推进
  status: planned
- scenario: PSQ-DEQ-ESB
  outcome: cross16B 占两端口
  status: planned
- scenario: PSQ-DEQ-MIXED-ORDER
  outcome: 混合队列逐拍核对 deqPtr 不提前移动
  status: planned
- scenario: PSQ-DEQ-MIXED-ORDER
  outcome: 完成身份连续前缀释放合同与历史 DEQ-FINISH-ORDER-001 复现
  status: gap
  reason: 合同待设计负责人确认（PSQ-DEQ-003 open），历史提前释放 FAIL 须最小复现
- scenario: PSQ-SPECIAL-NC-IO
  outcome: NC 请求字段与 idResp 完成释放
  status: planned
- scenario: PSQ-SPECIAL-NC-IO
  outcome: IO 与 MMIO 请求经 resp 到 writeback 完成
  status: planned
- scenario: PSQ-SPECIAL-NC-IO
  outcome: req 背压保持与 idResp.is2lq=1 不完成
  status: planned
- scenario: PSQ-SPECIAL-NC-IO
  outcome: mmioBusy 与 uncache FSM 非 idle 同拍
  status: planned
- scenario: PSQ-SPECIAL-NC-IO
  outcome: Uncache resp denied/corrupt 与 idResp nc/mid 未导出
  status: gap
  reason: 生成端口缺失错误位与身份字段（OBS-01/02），NC 与 IO 错误语义不可观察
- scenario: PSQ-SPECIAL-CBO
  outcome: CBO clean/flush/inval 经 flushSb 到 DCache req 到 resp 到 WB
  status: planned
- scenario: PSQ-SPECIAL-CBO
  outcome: CBO zero 先零写 wline=1 再 flushSb 到 WB
  status: planned
- scenario: PSQ-SPECIAL-CBO
  outcome: flush 输出仅在 flushSb 状态有效
  status: planned
- scenario: PSQ-SPECIAL-CBO
  outcome: DCache denied/corrupt 响应锁存错误位
  status: planned
- scenario: PSQ-SPECIAL-CBO
  outcome: zero_owner 与 split_wline 历史语义复核
  status: gap
  reason: 历史 zero owner 与 split wline 场景未验收（PSQ-SPECIAL-002 inferred），须以当前构建复核
- scenario: PSQ-SPECIAL-EXCEPTION
  outcome: hasException 项不提交不写出
  status: planned
- scenario: PSQ-SPECIAL-EXCEPTION
  outcome: CBO denied 置 exceptionVec_7、corrupt 置 exceptionVec_19
  status: planned
- scenario: PSQ-SPECIAL-EXCEPTION
  outcome: writeBack 与 exceptionInfo 的 robIdx/vaddr/isHyper 字段及 valid
  status: planned
- scenario: PSQ-SPECIAL-EXCEPTION
  outcome: Uncache resp denied/corrupt 缺失导致 NC 与 IO 错误语义未证明
  status: gap
  reason: 端口未导出 denied 与 corrupt（OBS-01），不伪造输入
- scenario: PSQ-SPECIAL-WB
  outcome: writeBack 背压期间 valid 与 payload 稳定且 fire 后退出
  status: planned
- scenario: PSQ-SPECIAL-WB
  outcome: exceptionInfo.valid 与 writeBackValid 同拍且字段一致
  status: planned
- scenario: PSQ-SPECIAL-WB
  outcome: 背压时错误位丢失历史 wb_error 复现
  status: gap
  reason: 历史 WB 错误丢失为 open，需真实父级背压组合复现
- scenario: PSQ-RECOVER-REDIRECT
  outcome: 区间外槽取消清控制位且区间内 committed 保留
  status: planned
- scenario: PSQ-RECOVER-REDIRECT
  outcome: UQ 取消回退且 redirect 拍不入 UQ
  status: planned
- scenario: PSQ-RECOVER-REDIRECT
  outcome: ready 指针回拨与环绕 redirect
  status: planned
- scenario: PSQ-RECOVER-REDIRECT
  outcome: 取消回退精确沿与 committed 例外
  status: gap
  reason: 取消沿与 committed 例外待 owner 确认（PSQ-RECOVER-001 inferred）
- scenario: PSQ-RECOVER-REUSE
  outcome: 取消后同槽新 UID 显式写入并完整完成
  status: planned
- scenario: PSQ-RECOVER-REUSE
  outcome: 旧数据、异常与属性不污染新代
  status: planned
- scenario: PSQ-RECOVER-REUSE
  outcome: 取消槽晚到写合法性与归属
  status: gap
  reason: 晚到写归属规则待设计或上层确认（PSQ-RECOVER-002 open）
- scenario: PSQ-CAPACITY-BOUNDS
  outcome: 物理 64 槽填满与环绕
  status: planned
- scenario: PSQ-CAPACITY-BOUNDS
  outcome: 虚拟 128 项边界与 full 判定
  status: planned
- scenario: PSQ-CAPACITY-BOUNDS
  outcome: physicalUpper 一拍寄存随 deq 推进
  status: planned
- scenario: PSQ-CAPACITY-BOUNDS
  outcome: full 阈值 >128 与 >=128 及 physicalStoreQueueFull 缺端口
  status: gap
  reason: 阈值口径待确认且端口未导出（OBS-03）
- scenario: PSQ-CAPACITY-FORCEWRITE
  outcome: forceWrite 阈值滞回且超过 0x3B 置位、超过 0x36 保持
  status: planned
- scenario: PSQ-CAPACITY-FORCEWRITE
  outcome: forceWrite 常量阈值基配置确认
  status: gap
  reason: ForceWriteUpper 与 Lower 为硬编码常量，待配置负责人确认（OBS-11）
- scenario: PSQ-CONCURRENT-SEEDED
  outcome: 固定种子混合流量公平排空与 UID 守恒
  status: planned
- scenario: PSQ-CONCURRENT-SEEDED
  outcome: 完成身份与 sqDeq 反馈对账
  status: planned
- scenario: PSQ-CONCURRENT-SEEDED
  outcome: 完整域合法激励与特殊项发射约束及历史随机 FAIL
  status: gap
  reason: 完整域边界待确认（PSQ-CONCURRENT-001 open），历史 zero、wline 与身份 FAIL 保留
- scenario: PSQ-CONCURRENT-CONTROLLED
  outcome: 必要条件对照公平排空且不替代完整域
  status: planned
- scenario: PSQ-CONCURRENT-CONTROLLED
  outcome: 以必要条件对照替代完整域 seeded 结论
  status: na
  reason: 对照范围不含 zero 且最多 48 owner，不能覆盖完整域
- scenario: PSQ-CHILD-REAL-INST
  outcome: 五文件真实 RTL 构建与 top 真实子块实例确认
  status: planned
- scenario: PSQ-CHILD-REAL-INST
  outcome: 以子块单测或 Python 模型替代父级组合验收
  status: out-of-domain
  reason: 子块单测承接在独立 DUT，不能替代本层组合
- scenario: PSQ-CHILD-FAIL-REPRO
  outcome: 顶层端口观察历史子块失败结果与波形绑定
  status: planned
- scenario: PSQ-CHILD-FAIL-REPRO
  outcome: 历史子块与组合失败在当前构建最小复现或 producer 不可达证据
  status: gap
  reason: 历史失败为 open，需当前构建真实父级复现或不可达证明
- scenario: PSQ-OBS-AUDIT
  outcome: OBS-01..13 静态三向核对与观察表一致
  status: planned
- scenario: PSQ-OBS-AUDIT
  outcome: Uncache resp denied/corrupt、NC idResp nc/mid、sbufferCtrl physicalStoreQueueFull 等缺字段合同
  status: gap
  reason: 缺字段关闭条件待接口或设计负责人确认（PSQ-OBS-001 open）
- scenario: PSQ-OBS-AUDIT
  outcome: perf、debug 与 diffStore 字段功能验证
  status: out-of-domain
  reason: OBS-06 确认无功能义务且被配置裁剪
- scenario: PSQ-OBS-AUDIT
  outcome: vecInactive 与 WFI 常数分支动态验证
  status: na
  reason: OBS-04/05 常量已优化删除，不构成动态义务
scenarios:
- id: PSQ-IFACE-VALIDONLY
  requirement: PSQ-IFACE-001
  stimulus: 合法复位释放后，外部 STA/STD 生产者仅在上升沿前将 io_storeDataIn_0/1_valid 与完整 fuOpType、data、sqIdx_value，io_fromStoreUnit_storeAddrIn_0/1_valid 与完整地址属性，同 lane 下一拍 io_fromStoreUnit_storeAddrInRe_0/1_* 属性，io_forward_0/1/2_s0Req、s1Req、s1Kill，io_fromVirtualStoreQueue_* 指针，io_sbufferCtrl_resp_empty 与 io_toUncacheBuffer_idResp/resp_valid 按 Valid-only 单周期或保持电平驱动；这些输入无 ready，发射拍即视为事务输入
  expected: DUT 在有效拍上升沿采样上述输入并在后续寄存相位反映；不因缺少 ready 而丢弃或改变事务；valid=0 拍 payload 不参与状态更新；所有输出端口保持只观察不被测试驱动
  oracle: design spec PSQ-IFACE-001 与 PhysicalStoreQueue.sv 端口声明；独立 producer 合同账本记录每拍发射事务，不读取 RTL 内部状态
  completion: 每个 Valid-only 接口组至少完成一次真实有效发射并在有限窗口内观察到对应寄存输出或下游有效响应；无未解释的 ready 依赖，所有发射 UID 已对账结清
  status: active
- id: PSQ-IFACE-DECOUPLED
  requirement: PSQ-IFACE-001
  stimulus: 生产者向 io_fromStoreUnit_unalignQueueReq_0/1_valid 与 io_writeToSbuffer_req_0/1_ready、io_toDCache_req_ready、io_toDCache_resp_valid、io_toUncacheBuffer_req_ready、io_writeBack_ready 施加合法 valid 与 ready 组合（含持续多拍 ready=0 背压后释放）；接收端在上升沿采样 DUT 输出 io_*_valid 与 payload
  expected: 仅当上升沿 valid&&ready 同拍为 1 视为该接口一次传递；背压期间 DUT 输出 valid 与全部 payload 保持稳定直至 fire；未 fire 拍不推进对应状态；io_toDCache_resp_ready 与 io_fromStoreUnit_unalignQueueReq_*_ready 按寄存状态输出
  oracle: design spec PSQ-IFACE-001 与 PSQ-DEQ-002、PSQ-SPECIAL-001 接口握手语义；独立逐接口握手账本
  completion: 每个 Decoupled 端口组完成至少一次背压保持与一次 fire；fire 次数与下游请求或响应身份账本一致，无早释放或重复 fire
  status: active
- id: PSQ-RESET-IDLE
  requirement: PSQ-RESET-001
  stimulus: 在队列为空且无在途请求时，测试在非时钟沿时刻将 reset 拉高并保持至少一个上升沿后释放；释放后外部 STA/STD 生产者向同一物理槽 sqIdx_value=0 写入新 VA 与 data 并走 S2、许可与写出
  expected: 复位有效期间控制位、deq/rdata/commit/addrReady/dataReady 指针、CBO/Uncache FSM、错误位与 sbuffer credit 清零；io_empty=1 且 io_sqDeqPtr 与 io_physicalUpperSqIdx 处于空队列初态；释放后新 UID 完成一次且无旧响应
  oracle: design spec PSQ-RESET-001 候选复位终态与 PhysicalStoreQueue.sv 异步复位寄存器清单；复位后新 UID 由独立输入历史账本预期
  completion: 复位释放后新 UID 在公开 Sbuffer、WB、sqDeq 端口完成一次并核对身份，有限观察窗口内旧事务无任何 valid 响应
  status: active
- id: PSQ-RESET-INFLIGHT
  requirement: PSQ-RESET-001
  stimulus: 预置普通 store 已 STA/STD 写入并等待 Sbuffer 背压，或预置 NC/CBO 已发 toUncacheBuffer/toDCache 请求等待响应；在事务未完成时将 reset 异步拉高并保持，再释放并发行同槽新 UID
  expected: 复位清除在途控制位与 FSM 状态；复位后旧 UID 不再产生 writeToSbuffer、toUncacheBuffer、toDCache、writeBack、exceptionInfo 或 sqDeq 响应；新 UID 从空队列状态正常完成；首个启动未知窗口单独记录不作为完成依据
  oracle: design spec PSQ-RESET-001 与 OBS 启动窗口说明；独立 UID 账本把旧 UID 记为复位中止、新 UID 记为完成
  completion: 复位后旧 UID 响应计数为 0，新 UID 在公开端口完成一次并释放；启动未知窗口拍单独标注，后续每拍检查
  status: active
- id: PSQ-WRITE-STA-LANE
  requirement: PSQ-WRITE-001
  stimulus: 合法复位后，外部 STA 生产者在同一拍向 io_fromStoreUnit_storeAddrIn_0 与 _1 写入不同 sqIdx_value 槽（可区分 vaddr、paddr、size、isHyper、isUnalign、cross16Byte），覆盖 isLastRequest=0/1、tlbMiss=0/1 与 64 槽递增及环绕；下一拍同 lane 驱动 storeAddrInRe_* 属性
  expected: STA valid 且非取消拍在上升沿写入对应物理槽属性；仅 isLastRequest=1 且 !tlbMiss 且非 needCancel 时置 addrValid；tlbMiss=1 不置 addrValid 且同 UID 重试后置位；isLastRequest=0 首请求仅保存地址不置 ready；同拍 set 优先于 deqCancel 与 needCancel；io_toLoadQueue_stAddrReadyVec 在下一拍按寄存延迟反映，stAddrReadySqPtr 只推进连续就绪前缀
  oracle: design spec PSQ-WRITE-001 与独立槽位账本（按输入历史记录每槽 VA、PA、size、属性、addrValid 与 ready 前缀），不读取 DUT dataEntries
  completion: 所有已发射 STA UID 在 ready 位图或前缀或取消清理中逐一结清；64 槽环绕完成后无悬空 addrValid；同拍同槽非法组合不进入本场景
  status: active
- id: PSQ-WRITE-STA-CANCEL
  requirement: PSQ-WRITE-001
  stimulus: 在物理槽已有取消标记（needCancel 或 deqCancel 生效）的同一上升沿，STA 生产者向该槽发射合法 storeAddrIn 事务，分别覆盖首请求与末请求；随后检查该槽 ready 与转发
  expected: 同拍 STA set 优先于 deqCancel 与 needCancel，槽属性按新事务保存；若该拍为合法末请求且非 tlbMiss 则 addrValid 置位，否则保持未就绪；取消不误清除同拍新写入的合法事务
  oracle: design spec PSQ-WRITE-001 同拍优先级条款与独立槽位事件账本
  completion: 同拍竞争样本后该槽 ready 位图与后续 forward 或写出结果与新事务一致，旧取消事件无残余副作用
  status: active
- id: PSQ-WRITE-STD-LANE
  requirement: PSQ-WRITE-002
  stimulus: 外部 STD 生产者在同一拍向 io_storeDataIn_0 与 _1 写入不同 sqIdx_value 槽的 128-bit 可区分数据（含全 0、全 1 与交错字节），覆盖 fuOpType 普通与 cbo.zero、STA 先或 STD 先或同拍，以及 64 槽覆盖
  expected: STD valid 拍上升沿把 data 写入对应槽并置 dataValid，cbo.zero 强制写 0；dataValid 与 addrValid 独立置位；io_toLoadQueue_stDataReadyVec 一拍寄存反映，stDataReadySqPtr 只推进连续就绪前缀；后续 forwardData 与 Mask 及 writeToSbuffer data 与 mask 使用该原始数据；无旧槽数据残留
  oracle: design spec PSQ-WRITE-002 与独立字节来源账本（由输入 data、fuOpType、sqIdx 构造每槽 16 字节）
  completion: 每个已发射 STD UID 在 data ready 位图或前缀或 forward 或 Sbuffer 写出中至少一处真实观察到原字节；全部 64 槽无未结清 dataValid 或旧数据污染
  status: active
- id: PSQ-STAGE-S2-PAIR
  requirement: PSQ-STAGE-001
  stimulus: 外部 STA 生产者于 T 拍在 lane0 与 lane1 发射合法 storeAddrIn（非 tlbMiss），并在 T+1 拍仅对上一拍有效 lane 在 io_fromStoreUnit_storeAddrInRe_0/1 提供 nc、mmio、memBackTypeMM、hasException、isLastRequest 属性；对无前拍 STA 的 lane 施加非零 S2 字段以检查不配对；覆盖 hasException=0/1 组合
  expected: S2 属性仅在上一拍同 lane STA valid 且 !tlbMiss 且非取消槽时写入对应槽，并清 waitStoreS2；memoryType 由该 S2 属性编码；hasException=1 的槽不进入 committed、不产生 Sbuffer、NC、CBO、writeBack 或 sqDeq；无前拍 STA 的 S2 字段不写入任何槽、不改变已有属性
  oracle: design spec PSQ-STAGE-001 与独立 UID 属性账本（按 S1 与 S2 发射历史生成每槽 memoryType、hasException、waitStoreS2 预期）
  completion: 每个合法 S2 样本在属性路由端口（toUncacheBuffer、toDCache、Sbuffer）或异常抑制结果中可见；异常项全生命周期无写出且最终由取消或排空结清
  status: active
- id: PSQ-STAGE-TLB-RETRY
  requirement: PSQ-STAGE-001
  stimulus: 外部 STA 生产者先对某 sqIdx_value 发射 tlbMiss=1 的 storeAddrIn（isLastRequest=1），随后数拍后对同一 UID 重发 tlbMiss=0 的合法请求并完成 S2 属性与 STD 数据
  expected: tlbMiss=1 拍不置 addrValid 且不产生就绪前缀推进；重试成功拍按正常规则置 addrValid 并推进 ready 位图与前缀；重试期间该槽不被写出或释放；重试保持同一 UID 身份且最终数据与属性一致
  oracle: design spec PSQ-STAGE-001 与 PSQ-WRITE-001 及独立 UID 重试账本
  completion: 重试 UID 最终在公开写出端口完成一次，tlbMiss 拍与重试拍之间无提前 ready 或写出
  status: active
- id: PSQ-STAGE-MEMTYPE
  requirement: PSQ-STAGE-002
  stimulus: 外部 STA/STD 生产者对不同槽写入合法 S2 属性组合，分别产生可缓存（nc=0、mmio=0、memBackTypeMM=1）、MemoryPbmtNc（nc=1、mmio=0、memBackTypeMM=1）、MemoryPbmtIo（nc=0、mmio=1、memBackTypeMM=1）与 DevicePbmtIo（nc=1、mmio=1、memBackTypeMM=0）候选，并完成提交与出队
  expected: 可缓存项走 Sbuffer 写出；非 cacheable 项走 toUncacheBuffer req 且 req_bits_nc 与 req_bits_memBackTypeMM 与独立属性表一致；writeBack debugInfo_isMMIO 与 isNCIO 与属性对应；CBO 路径按 cboType 走 toDCache；DevicePbmtNc 编码 5 与源码注释的张力只记录候选不判 confirmed
  oracle: design spec PSQ-STAGE-002 属性编码表（inferred 与 open）与独立输入属性账本
  completion: 各已确认属性类别的请求或写出端口完成一次并核对字段；DevicePbmtNc 类别保持 gap，不因未观察而宣称通过
  status: active
- id: PSQ-STAGE-CROSS16
  requirement: PSQ-STAGE-003
  stimulus: 外部 STA 生产者对跨 16B 槽先发 isUnalign=1、cross16Byte=1、isLastRequest=0 首请求，随后发 isLastRequest=1 末请求；分别构造不跨页与跨页两种情况，跨页时通过 io_fromStoreUnit_unalignQueueReq_0/1_valid 向真实 UnalignQueue 保存第二页 paddr；同时驱动 STD 数据并完成许可与写出
  expected: 首请求保存原 VA、PAHigh、byteMask、size 但不置 addrValid；末请求按规则置 addrValid 且不覆盖已保存地址；跨页第二页 PA 由真实 UQ 保存并在 Deq 消费；写 Sbuffer 占两端口，port0 为首段、port1 为尾段且地址加 16B，deqPtr 仅尾段 fire 移动一次；非跨页不产生第二页请求；forward 对 UQ 第二页命中返回 forwardInvalid=1
  oracle: design spec PSQ-STAGE-003 与独立双段字节及双页地址账本（按输入 VA、PA、size 与 UQ 入队记录生成两段预期）
  completion: 两段字节在 writeToSbuffer 端口逐一核对且尾段 fire 后仅一次 sqDeq 释放；UQ 中该 UID 项被消费或取消结清；非跨页场景无第二页端口请求
  status: active
- id: PSQ-STAGE-UQ-READY
  requirement: PSQ-STAGE-003
  stimulus: 外部 STA 生产者在 UQ 非满且 addrReadyPtr 等于目标 sqIdx 且无 redirect 时发射跨页 UQ 请求；并构造 UQ 已满、addrReadyPtr 不匹配、redirect 有效三种条件检查 io_fromStoreUnit_unalignQueueReq_0/1_ready；双 lane 并发入队
  expected: UQ 仅在 !full 且 addrReadyPtr===sqIdx 且 !redirect 时对 unalignQueueReq 输出 ready=1；不满足时 ready=0 且不保存；双 lane 合法入队均被保存并可被 Deq 消费；redirect 拍不入队
  oracle: design spec PSQ-STAGE-003 与独立 UQ 容量及指针账本
  completion: 每个入队 UQ 项在 Deq 消费或 redirect 取消中结清；拒绝条件下无幽灵 UQ 项导致后续错误第二页地址
  status: active
- id: PSQ-READY-VEC
  requirement: PSQ-READY-001
  stimulus: 外部 STA/STD 生产者以乱序顺序向多个槽写入地址与数据，形成就绪洞与连续前缀；并施加每拍超过 4 项的连续就绪前缀、以及 physicalUpper 边界附近写入
  expected: io_toLoadQueue_stAddrReadyVec 与 stDataReadyVec 各 bit 在写入后按 GatedValidRegNext 一拍延迟等于对应 addrValid 与 dataValid（vecInactive 恒 0 不置位）；stAddrReadySqPtr 与 stDataReadySqPtr 每拍最多跨过 4 个连续就绪槽且不越过 physicalUpper、不早于 deqPtr；洞不被跨过；指针含 first_flag、second_flag、value[5:0] 环绕正确
  oracle: design spec PSQ-READY-001 与独立位图及前缀账本（由公开输入历史更新，按一拍延迟投影）
  completion: 所有已写入槽的 ready 位图与连续前缀在公开端口逐一核对；指针回绕与边界停顿后无悬空或越界指针
  status: active
- id: PSQ-READY-REDIRECT
  requirement: PSQ-READY-001
  stimulus: 在若干槽已就绪或未 committed 时，外部 VSQ 代理在 T 拍将 io_fromVirtualStoreQueue_redirectPtr_valid 拉高并给出目标指针，T+1 拍撤销；同时可伴随同拍 STA 与 STD 写入
  expected: redirectPtr 经 GatedRegNext 一拍后作用于 ready 指针；stAddrReadySqPtr 与 stDataReadySqPtr 若不早于 redirect 则回拨到 redirect；被取消未 committed 槽在 ready 位图中清除且不被视为就绪；区间内 committed 槽保持；同拍 set 优先规则按 PSQ-RECOVER-001 保持
  oracle: design spec PSQ-READY-001 与 PSQ-RECOVER-001 及独立就绪与取消账本
  completion: 回拨后 ready 位图与指针等于独立账本；取消槽无后续 forward 有效匹配或写出；幸存 committed 槽最终完成
  status: active
- id: PSQ-READY-EMPTY-FULL
  requirement: PSQ-READY-002
  stimulus: 外部 VSQ 代理递增 io_fromVirtualStoreQueue_physicalQueueEnqPtr 并推进 retired、preCommit、redirect 指针，DUT 侧通过普通 store 写入与 Sbuffer 写出推进 deqPtr；构造空队列、物理 64 槽填满但虚拟距离未超 128、虚拟距离达到 128 边界与 deq 推进后恢复等状态
  expected: io_empty 在 deqPtr==commitPtr 且 deqPtr==retiredPtr 时为 1；io_physicalUpperSqIdx 等于 deqPtrExtNext.head+64 且一拍寄存；io_full 按注册后 virtualValidCount 判定而非物理 64 满；ready 指针不越过 physicalUpper 且不早于 deqPtr；io_sqDeqPtr 与释放账本一致
  oracle: design spec PSQ-READY-002 与 PSQ-CAPACITY-001 及独立环形指针与容量账本
  completion: 所有构造状态在 io_empty、io_full、physicalUpperSqIdx、sqDeqPtr 与 ready 指针端口逐拍核对；full 阈值边界样本保留 open 记录而非判 confirmed
  status: active
- id: PSQ-READY-WRAP
  requirement: PSQ-READY-002
  stimulus: 在物理窗口环绕跨越 first_flag 与 second_flag 边界处，外部生产者连续写入与释放超过 128 个虚拟项，形成多圈 SqPtr 身份；保持合法 [deq,physicalUpper) 发行
  expected: SqPtr first_flag、second_flag、value[5:0] 编码随环绕正确递增；ready 指针、physicalUpper、sqDeqPtr 的四圈身份与独立账本一致；不把旧圈槽误认作当前圈；不越界发行
  oracle: design spec PSQ-READY-002 与 OBS-12 及独立四圈身份账本
  completion: 跨越至少一次完整虚拟环绕后全部已接受 UID 完成并释放，指针身份无错圈或悬空
  status: active
- id: PSQ-PERMIT-GATE
  requirement: PSQ-PERMIT-001
  stimulus: 外部 VSQ 代理设置 io_fromVirtualStoreQueue_preCommitPtr_valid 与 retiredPtr 指针，在槽 allValid 且无异常时分别处于未许可、部分许可、已 retired 状态；并让若干槽存在 hasException 或 waitStoreS2；观察 commit 前缀与写出
  expected: commitPtr 仅对满足 preCommit 之前或 retired 之前、且不等于 physicalQueueUpper、!hasException、!waitStoreS2、allValid 的槽进入 committed 连续前缀；每拍最多推进 4 项；未 committed 槽不产生 writeToSbuffer、toUncacheBuffer req、toDCache req、writeBack 或 sqDeq；sqDeqCnt 大于 i 时清对应 committed；许可输入经 GatedRegNext 一拍生效
  oracle: design spec PSQ-PERMIT-001 与独立许可及提交前缀账本（由 VSQ 指针历史与 UID 状态生成）
  completion: 未许可阶段所有写出与释放端口 valid=0；许可后全部 UID 按序完成并释放；commitPtr 推进步长与边界逐拍核对
  status: active
- id: PSQ-PERMIT-EXCEPTION
  requirement: PSQ-PERMIT-001
  stimulus: 在已写入且地址与数据就绪的槽上，通过 S2 hasException=1 或保持 waitStoreS2=1 构造阻塞头，并提供合法 preCommit 与 retired 指针；随后通过 redirect 取消该槽或让其保持阻塞
  expected: hasException=1 或 waitStoreS2=1 的槽不进入 committed、不产生任何写出或释放；后续已就绪槽不得越过阻塞头提交；取消后阻塞解除且该槽无副作用；不因 preCommit 或 retired 指针越过就误提交异常项
  oracle: design spec PSQ-PERMIT-001 与 PSQ-STAGE-001 及独立阻塞与许可账本
  completion: 阻塞期间写出与释放计数为 0；取消或排空后所有非阻塞 UID 完成，阻塞槽结清为取消或无写出
  status: active
- id: PSQ-BYTE-SIZE-OFFSET
  requirement: PSQ-BYTE-001
  stimulus: 外部 STA/STD 生产者以可区分 16 字节数据向普通 store 槽写入，遍历 size=0..4 与 vaddr[3:0]=0..15 的定向样本（含跨 word、跨 16B 首末段与跨页 UQ 第二页），并通过真实许可与 Sbuffer 握手出队；另构造 cbo.zero 项
  expected: writeToSbuffer_req_0/1 的 bits_data 与 bits_mask 为数据按 vaddr[3:0] 右旋转对齐 16B 后的有效字节，bits_addr 为对应 PA，bits_vaddr 保留原 VA；跨 16B 首段 mask=mask&unalignMask、次段 mask=mask&~unalignMask 且地址加 16B；跨页次段地址来自 UQ；仅有效 low 段保留；cbo.zero 写出全零 data 且 wline=1；writeBack 与 NC 的 64-bit data 与 mask 按 vaddr[3] 选择
  oracle: design spec PSQ-BYTE-001 与独立字节来源 oracle（由输入 VA、data、size 计算有效 PA 字节集合与对齐结果，不读取 DUT 内部数组）
  completion: 所有已覆盖 size 与 offset 样本的 Sbuffer、WB、NC 字节与独立字节集合逐字节一致；每个 store UID 仅一次释放；跨页两段均结清
  status: active
- id: PSQ-BYTE-WB-NC
  requirement: PSQ-BYTE-001
  stimulus: 构造普通 cacheable 跨 word 与非 cacheable 或 IO store，分别让 Deq 经 Sbuffer 与 Uncache/WB 路径完成；覆盖 vaddr[3]=0 与 1、低 64-bit 与高 64-bit 数据与 mask
  expected: writeToSbuffer 两端口按端口顺序给出对齐字节；toUncacheBuffer req_bits_data 与 bits_mask 为按 vaddr[3] 选择的高或低 64-bit；writeBack 路径对应 store 的 data 与 mask 与独立字节来源一致；无字节重复或丢失
  oracle: design spec PSQ-BYTE-001 与 PSQ-SPECIAL-001 及独立字节与路由账本
  completion: 每条路径样本在对应公开端口完成一次并逐字节核对；跨 word 边界样本无字节落错 64-bit 半区
  status: active
- id: PSQ-FORWARD-PIPE
  requirement: PSQ-FORWARD-001
  stimulus: 外部 Load 代理在 T 拍向 io_forward_0/1/2_s0Req 提供合法 vaddr、sqIdx、size、loadWaitBit、loadWaitStrict、waitSqIdx 查询，并在 T+1 拍同 lane 提供 io_forward_*_s1Req_paddr 与 s1Kill=0/1；分别覆盖有匹配、无匹配、跨 16B 与年龄域边界（deqPtr、physicalUpper 环绕）
  expected: 每个 lane 的 io_forward_*_s2Resp_valid 在 s0Req 后第 2 拍出现，s1Kill=1 取消该拍响应；年龄域 [deqPtr, min(sqIdx,physicalUpper)) 内最年轻匹配槽决定 forwardMask 与 forwardData 字节；无匹配时 mask=0 且无 invalid 误报；3 lane 响应相互独立且字段全宽导出
  oracle: design spec PSQ-FORWARD-001 与 OBS-10 及独立转发参考（按公开 STA 与 STD 输入历史重建每槽 VA、PA、data、mask 后计算最年轻匹配）
  completion: 每个已发射查询在 S2 拍与独立参考逐 lane 逐字段核对一次；s1Kill 查询无响应；所有查询在有限窗口内收到或取消，无额外响应
  status: active
- id: PSQ-FORWARD-ALIAS
  requirement: PSQ-FORWARD-002
  stimulus: 用真实父级输入构造 VA 与 PA 别名历史，即同 VA 标签不同 PA 的老 store（翻译变化）或两个 VA 别名到同 PA，随后外部 Load 代理在物理窗口内发起命中查询并记录 s2Resp；同时保存原始输入、构建与种子
  expected: matchInvalid 在 PA 匹配向量与 VA 转发掩码不一致时置位且不把部分匹配当作安全转发；独立别名规则预期为需要重放而不是返回老 PA 数据；若观察到老 PA 字节返回且无 matchInvalid 或 forwardInvalid 则保留 FAIL 并绑定波形归因
  oracle: design spec PSQ-FORWARD-002（open，待设计负责人确认别名与 matchInvalid 语义）与独立别名预期；历史材料只作候选不复用为通过
  completion: 别名查询的 s2Resp 全字段与独立预期比较并记录真实结果；未确认语义保持 open 或 gap，历史 FAIL 在当前构建复现或保留
  status: active
- id: PSQ-FORWARD-SAFETY
  requirement: PSQ-FORWARD-003
  stimulus: 外部 Load 代理发起查询，覆盖多重叠 store（部分与完全覆盖）、CBO clean/inval/zero 槽、UQ 第二页命中、选中槽无 dataValid、loadWaitStrict 与 loadWaitBit 及 waitSqIdx 越界或已退休组合、字节旋转边界
  expected: 多匹配非完全覆盖时 forwardInvalid=1；CBO 非 zero 不提供 dataValid；UQ 第二页命中时 forwardInvalid=1；选中槽无 dataValid 时 dataInvalid.valid=1 且 SqPtr 指向该槽；loadWaitStrict 等待所有更老未就绪 addrInvalid 槽并报告 waitSqIdx-1；loadWaitBit 命中未就绪或越界或已退休槽按 MDP 规则报告 addrInvalid；旋转不越过 load mask
  oracle: design spec PSQ-FORWARD-003 与独立安全及 MDP 参考（由公开输入历史和 wait 指针计算预期）
  completion: 每类安全样本在 3 lane s2Resp 上核对 mask、data、invalid 字段一次；等待样本最终收到非等待响应或按独立规则确认阻塞；无未结清查询
  status: active
- id: PSQ-DEQ-ORDINARY
  requirement: PSQ-DEQ-001
  stimulus: 普通 cacheable 非 CBO store 完成 STA、S2、STD 并获许可后，Sbuffer 接收端在 io_writeToSbuffer_req_0/1_ready 上施加合法 ready 序列（含背压），接收端在 fire 拍消费完整 store；覆盖单条与多条、双 lane、跨 16B 与 credit 累积消耗；另构造 CBO.zero
  expected: Sbuffer 接受完整 store（deqPtrMove）后在下一拍产生 1 个可用 sq 释放 credit；deqMask 取连续就绪前缀；deqCount 推进 deqPtrExt 并驱动 sqDeqCnt；io_sqDeq_valid 与 bits 在 deq 后一拍反映计数且 io_sqDeqPtr 一致；cross16B 仅尾段接受计一次；CBO.zero 不计 Sbuffer credit 但经 writeback 完成；无早释放、重复或丢失
  oracle: design spec PSQ-DEQ-001 与 OBS-13 及独立释放账本（按 Sbuffer fire 历史与 UID 身份计算 credit 与 sqDeq）
  completion: 全部已接受普通 store UID 各释放一次且 sqDeq 计数与 deqPtr 对齐；背压解除后有限窗口内排空；无多释放
  status: active
- id: PSQ-DEQ-ESB
  requirement: PSQ-DEQ-002
  stimulus: Sbuffer 接收端对 io_writeToSbuffer_req_0/1_ready 施加全不 ready、仅 port0 ready、两端口 ready、交替背压模式；在 Deq 有连续 committed 前缀与 cross16B 请求时运行；并构造同拍 dequeue 与 enqueue
  expected: writeToSbuffer_req_0/1_valid 与 bits 在背压期间保持稳定直至 fire；port1 valid 不先于 port0 且 port1 fire 依赖 port0 fire；输出顺序按 EnterSbufferQueue allocated 顺序；enq 与 deq 指针在 fire 拍上升沿按 PopCount 推进；同拍 dequeue 后槽可被 enq 复用；双端口可同拍接受 0、1、2 个请求
  oracle: design spec PSQ-DEQ-002 与独立顺序队列参考（按请求入队与 ready 序列预测输出顺序与 payload）
  completion: 每个入队请求在 fire 或取消中结清；背压期间无 payload 变化；两端口 fire 计数与 deqPtr 推进一致
  status: active
- id: PSQ-DEQ-MIXED-ORDER
  requirement: PSQ-DEQ-003
  stimulus: 构造混合队列，较老普通 store 仍因 Sbuffer 背压未消费，较年轻 NC、MMIO、CBO 特殊项先收到响应完成（idResp、resp、writeBack）；保持合法 ROB 与 preCommit 顺序，逐拍观察 deqPtr、sqDeq 与 Sbuffer、NC、WB 端口
  expected: 只有完成身份的连续年龄前缀才可释放；旧普通项未获自身 Sbuffer credit 前，年轻特殊项完成不得使 deqPtr 越过旧项或提前释放；特殊项完成到释放允许合法延迟而非固定下一拍；同槽新代重用不提前发生
  oracle: design spec PSQ-DEQ-003（open，待设计负责人确认完成身份顺序合同）与独立完成身份连续前缀参考
  completion: 逐拍核对 deqPtr 在旧普通项 fire 前不移动；若观察到提前释放保留 FAIL 并绑定回执与波形；最终全部 UID 完成或保留真实 FAIL
  status: active
- id: PSQ-SPECIAL-NC-IO
  requirement: PSQ-SPECIAL-001
  stimulus: 构造非 cacheable 非 CBO 非异常 committed head（NC 与 MMIO 或 IO），UncacheBuffer 接收端在 io_toUncacheBuffer_req_ready 施加背压后释放，并返回合法 io_toUncacheBuffer_idResp_valid 与 bits_is2lq 及 resp_valid；覆盖 idResp.is2lq=0/1 与响应延迟
  expected: toUncacheBuffer_req_valid 保持到 ready fire，cmd、addr、vaddr、data、mask、robIdx、memBackTypeMM、nc、id 与独立请求账本一致；NC 仅在 idResp_valid 且 !is2lq 后完成回 idle 并释放，is2lq=1 不完成 store 侧；非 NC（MMIO 或 IO）等 resp_valid 后进入 writeback 并在 writeBack fire 后完成；io_toRob_mmioBusy 与 uncache FSM 非 idle 同拍
  oracle: design spec PSQ-SPECIAL-001 与独立 Uncache 请求及完成账本（由特殊项属性与输入响应历史生成）
  completion: 每个特殊项 UID 在公开端口完成一次并释放；背压期间请求稳定；is2lq 负例无提前释放；NC 错误语义因缺端口保持 gap
  status: active
- id: PSQ-SPECIAL-CBO
  requirement: PSQ-SPECIAL-002
  stimulus: 通过外部 STA cbo fuOpType 分类与 STD data 构造 CBO clean、flush、inval、zero 项（zero 数据强制 0），Sbuffer 接收端延迟 io_sbufferCtrl_resp_empty 并在数据队列消费后拉高，DCache 接收端对 io_toDCache_req_ready 背压后释放并返回 resp_valid；观察全状态序列
  expected: clean、flush、inval 直接进入 flushSb；zero 先经 dataQueue 发出 data=0 且 wline=1 的 writeToSbuffer 请求再进入 flushSb；flushSb 等待 resp_empty 且 dataQueue 空；flushSb 状态内 io_sbufferCtrl_req_flush=1；clean、flush、inval 之后发 toDCache_req（opcode=cboType，address=paddr）并等 resp_valid 后进入 writeback；zero 直接进入 writeback；writeBack fire 后回 idle；zero 需自己的零写与 WB 完成
  oracle: design spec PSQ-SPECIAL-002 与独立 CBO 状态及完成账本（由 cboType 与输入响应序列预测）
  completion: 四类 CBO UID 各完成一次并释放；zero 的零写身份属于当前 UID 且 wline=1；flush 仅在 flushSb 有效；历史 zero_owner 与 split_wline 保持复核
  status: active
- id: PSQ-SPECIAL-EXCEPTION
  requirement: PSQ-SPECIAL-003
  stimulus: 构造 S2 hasException=1 项并给予合法许可；构造 CBO 路径 io_toDCache_resp_valid 分别携带 bits_denied=1 或 bits_corrupt=1 的合法响应；检查 writeBack 与 exceptionInfo 输出与 valid 相位
  expected: hasException 项不 commit、不写出、不释放；CBO resp fire 拍锁存 corrupt 到 exceptionVec_19、denied 到 exceptionVec_7；writeBack 与 exceptionInfo 在对应拍输出 headRobIdx（flag、value、isFormer）、exceptionVec_19/7、vaddr（64b 零扩展）、isHyper 与 debugInfo_isMMIO 及 isNCIO；exceptionInfo_valid 与 writeBackValid 同拍；Uncache resp 无 denied 与 corrupt 端口，NC 与 IO 错误不伪造输入也不宣称验证
  oracle: design spec PSQ-SPECIAL-003 与 OBS-01、OBS-09 及独立异常预期账本（由输入 S2 属性与 DCache 响应错误位推导）
  completion: hasException 项无写出且最终取消或排空结清；denied 与 corrupt 各完成一次并在对应错误位观察到；NC 与 IO 错误语义保持 gap 记录
  status: active
- id: PSQ-SPECIAL-WB
  requirement: PSQ-SPECIAL-004
  stimulus: 在 CBO、NC、IO 项进入 writeback 状态前将 io_writeBack_ready 拉低并保持多拍，期间携带 denied 或 corrupt 错误位与合法 headRobIdx 输入，随后释放 ready 一个上升沿；逐拍采样 writeBack 与 exceptionInfo
  expected: writeBack_valid 在 uncache 或 cbo writeback 状态为 1，背压期间 valid 与全部 payload（robIdx、exceptionVec_19/7、debugInfo_isMMIO、isNCIO）保持稳定，ready fire 后退出 writeback；错误位在背压期间不丢失；exceptionInfo_valid 与 bits 和 writeBack 同拍一致；robIdx 取当前 VSQ headRobIdx 输入
  oracle: design spec PSQ-SPECIAL-004 与独立写回保持合同（按响应错误位与 headRobIdx 历史预测稳定 payload）
  completion: 背压样本完成至少一次 fire 且 payload 稳定；若观察到错误位丢失（历史 wb_error）保留 FAIL 与波形归因；所有 UID 完成或保留真实 FAIL
  status: active
- id: PSQ-RECOVER-REDIRECT
  requirement: PSQ-RECOVER-001
  stimulus: 在存在区间内与区间外槽（含未提交与已 committed）以及并发 STA、S2、STD、UQ 活动时，外部 VSQ 代理在 T 拍驱动 io_fromVirtualStoreQueue_redirectPtr_valid=1 与目标指针（覆盖环绕区间与早于或等于各指针），T+1 拍撤销；保持合法输入域
  expected: redirectPtr 经 GatedRegNext 一拍后计算 keepRange=[deqPtrExt.head, redirect)；区间外槽置 needCancel 并清 addrValid、dataValid、hasException；区间内 committed 槽保留；UnalignQueue 取消 allocated 且 sqIdx.needFlush(redirect) 项并回退 enqPtr；redirect 拍不接收 UQ 入队；addrReadyPtr 与 dataReadyPtr 若不早于 redirect 则回拨到 redirect；旧事务无 Sbuffer、WB 或 fire
  oracle: design spec PSQ-RECOVER-001 与独立保活区间及取消账本（由公开指针与发射历史计算取消集合）
  completion: 取消槽在后续 ready、forward、写出端口无有效结果；幸存槽完成或保持未取消；指针回拨与独立账本一致；无旧事务写出或释放
  status: active
- id: PSQ-RECOVER-REUSE
  requirement: PSQ-RECOVER-002
  stimulus: 在 redirect 取消某槽后，外部 STA 与 STD 生产者以新 UID 向同一 sqIdx_value 写入可区分的新 VA、data、属性并完成 S2、许可与写出；另在合法范围内安排旧 UID 晚到写或相邻拍写入以观察归属
  expected: 新 UID 必须显式覆盖旧地址、数据、属性并完整完成；旧 UID 数据、异常或属性不得污染新代 forward、写出或 exceptionInfo；晚到旧写是否合法及归属按 owner 合同判定，未确认前只记录候选不判通过
  oracle: design spec PSQ-RECOVER-002（open）与独立新 UID 账本
  completion: 新 UID 在公开端口完成一次且字节与属性与输入一致；旧值泄漏检查无命中；晚到写场景保留 open 或 gap 或真实 FAIL
  status: active
- id: PSQ-CAPACITY-BOUNDS
  requirement: PSQ-CAPACITY-001
  stimulus: 外部 VSQ 代理推进 physicalQueueEnqPtr 至虚拟 128 项边界与环绕，STA 与 STD 生产者填满物理 64 槽并保持合法 [deq,physicalUpper) 发行；通过 Sbuffer 消费推进 deqPtr，观察 empty、full、physicalUpper、ready 指针与 sqDeqPtr
  expected: SqPtr 为 PhysicalSize=64 乘 Multiple=2 共 128 虚拟项；physicalUpper=RegNext(deqPtrExtNext.head+64) 一拍寄存；validCount 为 addrReady 与 dataReady 和 deq 的环形距离不超过 64；virtualValidCount=enqPtr-deqPtr 不超过 128；empty=(deq==commit)&&(deq==retired)；full=allowEnqueue_REG>8'h80 且不等价物理 64 满；不越界发行
  oracle: design spec PSQ-CAPACITY-001 与 PSQ-READY-002 及独立容量与环形指针账本
  completion: 物理 64 满与虚拟边界样本在公开状态端口逐拍核对；全部 UID 排空后指针与账本一致；full 阈值张力与缺失 physicalStoreQueueFull 字段保持 gap
  status: active
- id: PSQ-CAPACITY-FORCEWRITE
  requirement: PSQ-CAPACITY-001
  stimulus: 在合法 store 流量下推进与释放队列使虚拟或有效计数跨越 0x36 与 0x3B 阈值（约 54 与 59 附近），持续采样 io_sbufferCtrl_req_forceWrite
  expected: io_sbufferCtrl_req_forceWrite 由常量阈值寄存器滞回驱动，超过 0x3B 置位、超过 0x36 保持、低于阈值清除；该输出与独立计数账本预测一致；不检查缺失的 physicalStoreQueueFull 字段
  oracle: design spec PSQ-CAPACITY-001 与 OBS-11 及独立阈值滞回账本
  completion: 阈值上下穿越与保持区间各观察到一次；forceWrite 状态与账本一致；常量基配置待确认项保留 open 记录
  status: active
- id: PSQ-CONCURRENT-SEEDED
  requirement: PSQ-CONCURRENT-001
  stimulus: 固定种子下外部 VSQ、ROB、STA、STD 与总线代理按合法域并发注入普通、NC、IO、CBO、cross-word、page、背压、重试、redirect 流量，独立代理维护 UID 账本并公平排空；逐拍采样全部公开输出
  expected: 每个已接受 UID 要么按序恰好完成一次（Sbuffer fire、writeBack fire、NC idResp、对应 sqDeq 释放），要么被 redirect 或 reset 取消且无副作用；旧数据不污染新槽；普通 store 不早释放、不重复释放；观察窗口内公平排空且 UID 守恒
  oracle: design spec PSQ-CONCURRENT-001（open）与独立 UID 生命周期及顺序 oracle（仅由公开输入历史推导，不读 DUT 内部）
  completion: 运行结束所有已启动 UID 在独立账本中结清（完成或取消）；已知失败保留普通 FAIL 并绑定种子、构建、回执；必要条件对照单列不替代完整域
  status: active
- id: PSQ-CONCURRENT-CONTROLLED
  requirement: PSQ-CONCURRENT-001
  stimulus: 固定种子下构造不含 zero 项、最多 48 个活动 owner、load 落在当前物理窗口内的合法混合流量（含 NC、IO、其他 CBO、跨 word 与 page、重试、独立写入与背压），由外部代理公平排空
  expected: 所有已接受 UID 在独立账本中守恒且公平排空；完成身份与 sqDeq 释放一致；无旧数据污染与早释放；该必要条件对照不填补完整域 seeded 或错误功能
  oracle: design spec PSQ-CONCURRENT-001 必要条件对照定义与独立 UID 账本
  completion: 固定种子运行结束所有 UID 结清；该结果仅作为必要条件对照单独记录，不替代完整域结论
  status: active
- id: PSQ-CHILD-REAL-INST
  requirement: PSQ-CHILD-001
  stimulus: 按 PhysicalStoreQueue/filelist.f 五文件真实 RTL 构建 DUT；通过真实顶层输入驱动 STA、STD、forward、写出流量，并在诊断中确认顶层实例包含真实 ForwardModule、DeqModule（含 EnterSbufferQueue）与 UnalignQueue
  expected: DUT 为五文件真实 RTL 构建，顶层层次实例为真实子块且未被 Python 模型替代；顶层端口响应由真实子块组合产生；子块单独通过结果不替代本层组合结果；层次实例仅作诊断不作 oracle
  oracle: PhysicalStoreQueue/filelist.f、顶层端口清单与构建身份指纹；独立父级预期由公开输入历史生成
  completion: 真实构建与层次诊断记录绑定源码与构建哈希；至少一条顶层组合事务完成并核对；确认无模型替身
  status: active
- id: PSQ-CHILD-FAIL-REPRO
  requirement: PSQ-CHILD-001
  stimulus: 针对历史子块与组合失败（Forward alias、range、身份，Deq WB 错误、zero owner、split wline、special order）用真实父级输入构造最小激励并逐拍采样顶层端口；对无法构造的失败记录具体 producer 不可达分析
  expected: 每个历史失败在当前构建中要么有真实父级最小复现并保留顶层端口观察与波形，要么有具体 producer 不可达证据；不把子块单测通过当作父级通过；不扩大为系统后果
  oracle: design spec PSQ-CHILD-001 与历史失败清单；独立父级预期与当前构建源码及种子绑定
  completion: 每个历史失败条目有复现回执与波形或不可达证据；复现的真实 FAIL 保留归因，不因工作流结束改判 PASS
  status: active
- id: PSQ-OBS-AUDIT
  requirement: PSQ-OBS-001
  stimulus: 静态对照 PhysicalStoreQueue.sv 与 DeqModule.sv 端口声明、源码读写者、design spec 4.1 观察表 OBS-01..13 与 27 条 requirements；不驱动虚构字段、不为缺失端口造动态输入
  expected: 每个观察字段完成三向分类并记录关闭条件、承接方与影响；缺失或裁剪字段（Uncache resp denied 与 corrupt、NC idResp nc 与 mid、sbufferCtrl physicalStoreQueueFull、wfi、diffStore、debug、vecInactive、forward s1Resp、perf 等）不被伪造为动态检查点；要求不按端口改小；后续动态只检查导出字段
  oracle: design spec 4.1 观察表与 PSQ-OBS-001；PhysicalStoreQueue.sv 与 DeqModule.sv 实际端口声明
  completion: OBS-01..13 与 requirements 引用逐项核对并记录一致；缺失字段保持 gap 与 next_action，静态核对不冒充动态验证
  status: active
```

## 实现与检查

本阶段只定义验证规格；环境、模型、checker、覆盖组与测试在后续实现阶段按上述 scenario ID 与 requirement 关联落地。实现时须在 tests 中通过场景标记声明关联，但标记不替代真实比较与完成义务；checker 使用公开输入历史独立重建预期，不读取 DUT 内部数组。覆盖实现需对账 behavior_groups、结果域、scenario ID 与实际 collection，新增类别时同步一致性自检。

## 退出与残余

所有 planned 条目仍为计划，尚无同轮运行回执，因此本规格不声明任何 PASS。gap 条目集中于：独立设计或协议规格缺失（documents 为空，全部依据 inferred 或 open）；复位取消终态与启动未知窗口；memoryType device NC 编码 5 与 full 阈值 >128 或 >=128；VA/PA 别名与 MDP 等待合同；完成身份释放顺序与 credit 接收合同；Uncache resp 错误位、idResp 身份、sbufferCtrl physicalStoreQueueFull 等缺失端口；以及历史 Forward、Deq、WB、zero owner、split wline、special order 失败需在当前构建真实父级复现或提供 producer 不可达证据。out-of-domain 与 na 项均写明承接方或依据，不计入通过范围。后续阶段须将 planned 场景真实执行并填入同轮 run 与 nodeid 结果，未确认与真实 FAIL 保持 INCONCLUSIVE 或 FAIL，不改写为 PASS。
