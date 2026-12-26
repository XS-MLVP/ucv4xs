
# LoadUnitS3 验证规格

## 范围与来源

本规格依据 `ut_project/docs/spec/design/LoadUnitS3.md` 的 `behavior_groups`、`requirements`、`checkpoints` 与 §3/§4 行为表，将每条 requirement 落到硬件事务场景；所有场景均为本阶段计划，不代表已执行或已通过。工程处于 `document_mode=derive`、`input_inventory.json` 的 `documents={}`，不存在设计 owner 签核的独立规格，因此所有 oracle 均为 `inferred` 或 `open` 候选，不写 `confirmed`。`guide_doc/ut_stages.md` 规定没有输入文档时核对设计依据即可，本阶段不生成 `LoadUnitS3-line-map.md`，也不伪造行号。

行为矩阵只使用 `planned`、`gap`、`na`、`out-of-domain` 四种状态；`planned` 是待执行计划而非 PASS，`gap`/`na`/`out-of-domain` 均写明原因与承接方。实际 pass/fail 只能由后续真实运行与 Checker 给出。

## 行为族 × 响应结果域矩阵

下表行列对应 `behavior_groups` × 适用于本 DUT 的结果域；每格写明状态与场景/理由，不留空。场景细节见 YAML `scenarios` 与本文件后续等价类表。

| 行为族 | 正常完成 | 异常与tail合并 | 取消与kill | 重放与ECC | 故障与denied | 复位空拍保持 | 未证明/出域 |
|---|---|---|---|---|---|---|---|
| G-DOMAIN | planned: S3-DOMAIN-IFACE | na: 由 G-CONCAT/G-FAULT 承接 | na: 由 G-CANCEL/G-KILL 承接 | na: 由 G-REPLAY 承接 | na: 由 G-FAULT 承接 | planned: S3-DOMAIN-RESET | gap: S3-DOMAIN-ILLEGAL-DOMAIN（合法域/身份未确认） |
| G-KILL | planned: S3-KILL-PAIR 对照拍 | na: 由 G-CONCAT/G-FAULT 承接 | planned: S3-KILL-PAIR 命中拍 | na: 由 G-REPLAY 承接 | na: 由 G-FAULT 承接 | planned: S3-KILL-PAIR 恢复空拍 | gap: RobPtr.needFlush 精确定义未确认（R-KILL-001 next_action） |
| G-CANCEL | planned: S3-CANCEL-WRITEBACK 非取消对照 | na: 由 G-CONCAT 承接 | planned: S3-CANCEL-WRITEBACK,S3-CANCEL-SIGNAL | na: 由 G-REPLAY 承接 | na: 由 G-FAULT 承接 | na: 复位/空拍由 G-REG 承接 | gap: isScalar=instrType[0] 映射未独立确认（OBS-15） |
| G-CONCAT | planned: S3-CONCAT-FIELDS valid=0 对照 | planned: S3-CONCAT-FIELDS,S3-CONCAT-PIPEOUT | na: 由 G-CANCEL/G-KILL 承接 | na: replay 选择在 G-LQ/G-REPLAY 核 | na: 由 G-FAULT 承接 | na: 空拍保持由 G-REG 承接 | gap: specialModeRequest 冲突见 S3-SPECIAL-CONFLICT；缺失字段 OBS-07/OBS-09/OBS-13 |
| G-WB | planned: S3-WB-ARM,S3-WB-DEBUGINFO | planned: S3-WB-ARM 异常 head 立即写回 | planned: S3-WB-ARM cancel_T 抑制 | na: 由 G-FAULT 承接 eccReplay 门控输入（S3-WB-ARM 仅对照写回公式） | na: 由 G-FAULT 承接 dcacheFault 门控输入 | na: 空拍由 G-REG 承接 | gap: fault/ECC 门控与资料差异待 owner 确认（§5 第2项） |
| G-RFW | planned: S3-RFW-ENABLE,S3-RFW-PDEST | na: RF 写不看异常合并字段 | na: 由 G-CANCEL 承接 cancel_T 抑制 | na: 不依赖 replay | na: 不依赖 shouldWriteback（S3-RFW-ENABLE 对照） | na: 空拍无 RF 写由 G-REG 承接 | gap: isFromLoadUnit/pdest 高位与 delay 缺失（OBS-02/OBS-06） |
| G-LQ | planned: S3-LQ-VALID,S3-LQ-UOP-HEAD | planned: S3-LQ-ADDR-SELECT,S3-LQ-CAUSE-PRIORITY | planned: S3-LQ-VALID cancel_T | planned: S3-LQ-VALID,S3-LQ-REPINFO,S3-LQ-CAUSE-PRIORITY | planned: eccReplay 门控见 S3-FAULT-ECC | na: 空拍不写由 G-REG 承接 | gap: S3-LQ-MISSING-FIELDS（OBS-07）与 specialMode 冲突 |
| G-REPLAY | planned: S3-REPLAY-PAYLOAD | na: 异常抑制见 S3-REPLAY-ACCEPT | planned: S3-REPLAY-ACCEPT kill 抑制 | planned: S3-REPLAY-ACCEPT,S3-REPLAY-PAYLOAD | planned: eccReplay 门控见 S3-FAULT-ECC | na: 空拍无 fastReplay 由 G-REG 承接 | gap: S3-REPLAY-MISSING-FIELDS（OBS-08） |
| G-REVOKE | na: revoke 仅由异常/causeOrR/ecc 决定 | planned: S3-REVOKE-ENCODE | na: 与 kill/cancel 独立 | planned: S3-REVOKE-ENCODE ecc 侧 | na: 由 G-FAULT 承接输入源 | na: pipeIn_valid=0 组合行为在 S3-REVOKE-ENCODE 内覆盖 | gap: valid 门控边界待 owner 确认（R-REVOKE-001 next_action） |
| G-ROLLBACK | planned: S3-ROLLBACK-LEVEL-PAYLOAD RAR 触发拍 | planned: S3-ROLLBACK-TRIGGER,S3-ROLLBACK-LEVEL-PAYLOAD | planned: S3-ROLLBACK-TRIGGER cancel_T 抑制 | na: 不依赖 replay | na: RAR/matchInvalid 非 dcache fault | na: 空拍无 rollback 由 G-REG 承接 | gap: RedirectLevel 编码 OBS-03 与缺失字段 OBS-11 |
| G-EXCINFO | planned: S3-EXCINFO-VALID 非 MMIO 写回拍 | planned: S3-EXCINFO-FIELDS | planned: S3-EXCINFO-VALID cancel_T 对照 | na: 非 MMIO replay 排除见 S3-EXCINFO-VALID | na: 由 G-FAULT 承接 fault 输入 | na: 空拍由 G-REG 承接 | gap: uopIdx/vl/vstart 缺失 OBS-10 |
| G-FAULT | planned: S3-FAULT-DCACHE 无 fault 对照 | planned: S3-FAULT-ECC concat head exception 门控 | na: 由 G-CANCEL 承接 | planned: S3-FAULT-ECC | planned: S3-FAULT-DCACHE,S3-FAULT-ECC | na: 空拍由 G-REG 承接 | gap: S3-FAULT-TRIGGER-CONFLICT（资料 trigger==1 与 RTL 冲突） |
| G-REG | planned: S3-REG-BITS 合法拍 | na: 由 G-CONCAT 承接合并字段 | planned: S3-REG-BITS kill/cancel 拍仍更新 bits | na: 不单独区分 | na: 由 G-FAULT 承接 | planned: S3-REG-VALID,S3-REG-BITS | gap: pipeOutBits 无复位值与缺失字段（OBS-09/OBS-14） |
| G-SPECIAL | gap: S3-SPECIAL-CONFLICT 无独立判据 | na: 同左，无独立结果分支 | na: 同左 | na: 同左 | na: 同左 | na: 同左 | gap: S3-SPECIAL-CONFLICT（资料 specialModeEligible 与 RTL specialModeRequest 冲突） |
| G-OBS | na: 静态核对非事务仿真 | na: 静态核对非事务仿真 | na: 静态核对非事务仿真 | na: 静态核对非事务仿真 | na: 静态核对非事务仿真 | na: 静态核对非事务仿真 | out-of-domain: S3-OBS-STATIC（端口/源码静态对照，动态端口不可观察缺失字段） |


## 等价类划分与区分性样本

按行为族 × 合法历史 × 响应结果域划分等价类；单维遍历后用定向交叉补边界，不对全部字段做笛卡尔积。大输入空间只抽样可区分代表值并保留残余。

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异（可区分点） | 计划场景/比较位置 | 状态 |
|---|---|---|---|---|---|
| EC-DOMAIN-IFACE | reset 已释放；合法非 prefetch 输入；仅 fastReplay 有 ready | 提取接口形状对全部事务相同，合并一类 | 若有 ready 输出或组合输出误在时钟沿后变化，可被端口与相位检查区分 | S3-DOMAIN-IFACE：全端口组合窗口与 posedge 采样 | planned |
| EC-DOMAIN-RESET | 有/无在途事务时异步 reset，随后空拍后首次合法 pipeIn | reset 对 pipeOutValid 与 pipeOutBits 语义不同，拆两类并在同场景成对检查 | 若把 pipeOutBits 无复位误当有复位清 0，可在首拍前比较或复位后首拍检查暴露 | S3-DOMAIN-RESET：reset 沿与 posedge 采样 | planned |
| EC-DOMAIN-ILLEGAL | prefetch/身份不一致/grant 无 marker | 合法域未确认，拆出未证明，不混入合法类 | DUT 无断言输出，不能区分正误；只能登记 open | S3-DOMAIN-ILLEGAL-DOMAIN：无执行 | gap |
| EC-KILL-PAIR | redirect valid=0/1；robIdx 同项/环比较/isFormer 边界成对 | kill 作用范围同时影响 pipeOutValid 下一拍与当前 fastReplay，拆出与写回对照 | 若 kill 误抑制同拍写回，或漏抑制 fastReplay/pipeOut，成对拍可区分 | S3-KILL-PAIR：组合窗口 + 下一沿 pipeOutValid | planned |
| EC-CANCEL-T | unalignHead×unalignTailValid 四组合；pipeIn_valid 0/1 | cancel_T 抑制写回类与 updateAddrValid，单独拆出 io_cancel 公式 | 若 swap cancel 与 kill 作用或写回仍有效，成对可区分 | S3-CANCEL-WRITEBACK,S3-CANCEL-SIGNAL：组合窗口 + 下一沿 | planned |
| EC-CANCEL-IO | shouldWakeup（含 concat 合并）×instrType[0] | io_cancel 有独立公式，与 cancel_T 分开 | 若仅用 cancel_T 算 io_cancel 或漏 shouldWakeup 合并，向量/标量对照可区分 | S3-CANCEL-SIGNAL：组合窗口 | planned |
| EC-CONCAT-FIELDS | concat_valid × hasException × causeOrR 四组合，head/tail 值不同 | 两控制位语义独立，必须分开并含同时/均 0 交叉 | 若互换 hasException 与 causeOrR，exception 字段/地址/replay 字段来源产生不同答案 | S3-CONCAT-FIELDS：合并输出字段比较 | planned |
| EC-CONCAT-PIPEOUT | 连续拍 head/tail 变化并覆盖 kill/cancel/空拍 | pipeOut 只寄存 head，与组合合并输出不同 | 若把 tail 字段混入 pipeOut 或 kill/cancel 拍漏更新 bits，下一拍字段可区分 | S3-CONCAT-PIPEOUT：posedge 后 pipeOut bits | planned |
| EC-WB-ARM | shouldWriteback/fault/ecc/concat 武装字段/vecWen/cancel 组合 | 立即写回、依赖 tail、无写回是不同结果域 | 若 ldout/vldout 同时有效或依赖 shouldWriteback 门控 RF，成对拍可区分 | S3-WB-ARM：组合窗口 + 下一沿 | planned |
| EC-WB-DEBUGINFO | uncacheReplay×ncReplay×pmp_mmio 八组合 | isMMIO/isNCIO 公式独立于写回武装 | 若把 isNCIO 当 uncacheReplay&ncReplay 或漏 pmp_mmio，八组合可区分 | S3-WB-DEBUGINFO：ldout/vldout 字段比较 | planned |
| EC-RFW-ENABLE | 四 wen × shouldWakeup × cancel_T × shouldWriteback 对照 | 四条通路公式同构但位独立，合并遍历并拆分 pdest 类 | 若 RF 写误依赖 shouldWriteback 或 cancel_T 门控错，成对可区分 | S3-RFW-ENABLE：组合窗口 | planned |
| EC-RFW-PDEST | pdest bit7=0/1 与低 7 位不同值 | 8 位透传与 7 位裁剪是不同粒度 | 若高位错位或 vldS3WakeUp 应为 8 位，可区分 | S3-RFW-PDEST：输出字段位比较 | planned |
| EC-LQ-VALID | 接受/反压/无 grant/kill 无关/exception/ecc/cancel/空拍 | 接受 fastReplay 跳过 LQ 是禁止副作用 | 若被接受 fastReplay 仍写 LQ 或反压不写，成对可区分 | S3-LQ-VALID：lqWrite_valid 比较 | planned |
| EC-LQ-ADDR | concat_valid × hasException × cause_6，head/tail 地址身份不同 | vaddr/mask/paddr 按 concat_valid，fullva/gpaddr 按 hasException，schedIndex 按 concat_valid，需拆分字段组 | 若把 isHyper 随 tail 替换或 schedIndex 固定=head，可区分 | S3-LQ-ADDR-SELECT：LQ 字段逐项比较 | planned |
| EC-LQ-UOP | 合法 LQ 写/不写拍，head uop 字段与 updateAddrValid | uop 字段来自 head，缺观察字段另列 | 若无效拍误写 LQ 或字段串位，可区分 | S3-LQ-UOP-HEAD：LQ 字段与 valid 比较 | planned |
| EC-LQ-MISSING | 缺 uop_trigger/is128bit 等字段的输入 | 端口不可观察，不能与已导出字段合并为已证明 | 无动态区分点，不能判正误 | S3-LQ-MISSING-FIELDS：无执行 | gap |
| EC-LQ-CAUSE | 单 bit cause 0..6,8..11 及多 bit 冲突，useS4HeadReplay 切换 | one-hot 优先级与来源切换两类 | 若优先级顺序错或 bit7/12 置 1，冲突样本可区分 | S3-LQ-CAUSE-PRIORITY：rep_info cause 逐位 | planned |
| EC-LQ-REPINFO | concat_valid × causeOrR × cause_6 × paddr[5] × tlb 选择 | need_rep/last_beat/mshr/tlb/inv sq idx 各有选择条件 | 若 last_beat 固定取 head paddr[5] 或 mshr 用 useS4HeadReplay，可区分 | S3-LQ-REPINFO：rep_info 字段逐项 | planned |
| EC-REPLAY-ACCEPT | shouldFastReplay × marker × grant × ready × kill/exception/ecc | 接受/反压/无 grant/抑制是不同结果域 | 若 grant 不许可或无 marker 仍 fastReplay，或接受仍写 LQ，可区分 | S3-REPLAY-ACCEPT：fastReplay_valid 与 lqWrite_valid | planned |
| EC-REPLAY-PAYLOAD | 被接受 fastReplay 拍，head 与 concat 字段取不同值 | 已导出子集来自 head；缺失字段拆出 | 若透传 tail 字段或字段错位，可区分 | S3-REPLAY-PAYLOAD：fastReplay bits 逐字段 | planned |
| EC-REPLAY-MISSING | 缺 exceptionVec 子集/cause_*/rr 标志等字段 | 端口不可观察 | 无动态区分点，不能判正误 | S3-REPLAY-MISSING-FIELDS：无执行 | gap |
| EC-REVOKE | s3Revoke×s4HeadRevoke 四组合，concat_valid 0/1，pipeIn_valid 0/1 | 两级输出互斥/同时条件不同 | 若漏 concat_valid 门控或把 pipeIn_valid 当门控，组合可区分 | S3-REVOKE-ENCODE：两输出组合窗口 | planned |
| EC-ROLLBACK-TRIGGER | rarResp×csrCtrl×pipeIn.matchInvalid×concat 侧×cancel_T×s3Exception | s3 侧受异常屏蔽而 concat 侧不受，拆出边界 | 若异常误屏蔽 concat 侧或漏屏蔽 s3 侧，成对可区分 | S3-ROLLBACK-TRIGGER：rollback_valid 条件比较 | planned |
| EC-ROLLBACK-PAYLOAD | matchInvalid=0/1，head 与 concat payload 不同 | level 编码与 head payload 透传 | 若 level 取错或 payload 取 tail，可区分 | S3-ROLLBACK-LEVEL-PAYLOAD：rollback bits 比较 | planned |
| EC-EXCINFO-VALID | ldoutValid 条件 × uncacheReplay×ncReplay | 非 MMIO 写回触发，MMIO 排除 | 若 MMIO replay 仍置 valid 或漏排除，四组可区分 | S3-EXCINFO-VALID：exceptionInfo_valid 比较 | planned |
| EC-EXCINFO-FIELDS | concat_valid × hasException，head/tail vaNeedExt 与 isHyper 不同 | vaNeedExt 仅 hasException 选 tail，isHyper 始终 head，拆开 | 若 isHyper 随 concat 替换或 vaNeedExt 无条件取 tail，可区分 | S3-EXCINFO-FIELDS：bits 字段比较 | planned |
| EC-FAULT-DCACHE | cacheErrorEnable/troubleMaker × denied/corrupt/error，含 denied 与 corrupt 同拍 | denied 优先 corrupt，fault 影响 exception/wakeup/writeback | 若优先级互换或 fault 未强制 s3ShouldWriteback，可区分 | S3-FAULT-DCACHE：exceptionVec/cause/pipeOut/wakeup/writeback | planned |
| EC-FAULT-ECC | troubleMaker×dcacheReplay×exception（含 concat head exception） | eccReplay 受 ~exception 门控并注入 cause_5/causeOrR | 若 eccReplay 忽略 concat head exception 或未屏蔽 LQ/fastReplay，可区分 | S3-FAULT-ECC：cause/rep_info/valid/wakeup | planned |
| EC-FAULT-TRIGGER | 资料 s3Exception 含 trigger==1 vs RTL 不含 | 两侧预期冲突，须并列而非二选一 | 若只按 RTL 判 PASS 会吞掉资料差异 | S3-FAULT-TRIGGER-CONFLICT：无执行 | gap |
| EC-REG-VALID | 连续拍 pipeIn_valid/kill/cancel/reset 序列 | pipeOutValid 与 pipeOutBits 更新条件不同 | 若空拍改 valid 或复位清 bits，序列可区分 | S3-REG-VALID,S3-REG-BITS：posedge 后比较 | planned |
| EC-SPECIAL | useS4HeadReplay 与 head/tail specialModeReplay 不同值 | 资料公式与 RTL 选择冲突 | 无独立正确算法，不能归一 | S3-SPECIAL-CONFLICT：无执行 | gap |
| EC-OBS | 端口清单与源码写者/读者静态对照 | 非动态事务输出 | 静态缺失字段不能由动态端口判正误 | S3-OBS-STATIC：静态记录 | out-of-domain |

## 独立 oracle 来源与适用范围

| Oracle ID | 来源与版本 | 依据级别 | 适用域与粒度 | 不适用/残余 |
|---|---|---|---|---|
| O-CONTRACT | LoadUnitS3/design__load-s3.md（启动时提供，自述验证侧整理、未声明 owner 签核）§1-§9 | inferred（非 confirmed；该文件非设计 owner 签核） | DUT 顶层已描述行为、字段来源与 kill/cancel/concat/写回/LQ/replay/revoke/rollback/excInfo/register 规则 | 不得作为 owner 独立签核；与 RTL 的 17 项差异保持 open/§5 记录 |
| O-DESIGN | ut_project/docs/spec/design/LoadUnitS3.md 的 R-* / C-* 条目（本轮派生结构化工件） | inferred/open（自写派生，不构成独立确认） | 作为行为族→requirement→checkpoint 的追踪骨架及字段选择表 | 不能引用自身作为 confirmed 来源；需 owner 原资料复核 |
| O-RTL | LoadUnitS3/LoadUnitS3.sv:434-1037 与 NewLoadUnit.scala:1304-1880 | inferred/characterization（实现观察） | 用于确定已导出端口的具体公式与组合/寄存相位，辅助发现资料差异 | 不构成独立正确性证明；不能以 RTL 答案反推期望来掩盖差异 |
| O-CONFLICT | design/LoadUnitS3.md §5 第 1-17 项（trigger、specialMode、eccReplay、lqWrite/fastReplay 门控、schedIndex 等） | open | 仅在冲突条目中并列记录两侧候选，不作为单一 golden | owner 确认前不形成 PASS；对应 S3-FAULT-TRIGGER-CONFLICT/S3-SPECIAL-CONFLICT 等 gap |
| O-STATIC | NewLoadUnit.scala 写者/读者位置与 LoadUnitS3.sv:46-430 端口清单 | static（仅静态核对） | 仅用于 S3-OBS-STATIC 与残余清单 | 不产生动态 PASS；缺失字段的消费者合同由 owner/消费者承接 |

所有场景的 expected 均由上述候选公式与输入历史计算，不读取 DUT 实际输出作为答案；身份、单位与粒度分别绑定：ROB/LQ/FTQ 索引按输入身份构造，paddr/fullva/gpaddr 按位宽字段直接传递，exceptionVec/cause 按位映射，valid/ready 握手仅 fastReplay 消费。代表性错误算法包括：互换 hasException 与 causeOrR、把 isHyper 随 tail 替换、denied/corrupt 优先级互换、RF 写错误依赖 shouldWriteback、被接受 fastReplay 仍写 LQ、vldS3WakeUp_pdest 错位、kill 误抑制同拍写回；后续模型自检需用这些反向对照验证独立检查能拒绝错误答案。

## 未分类项与残余

| 残余 ID | 缺什么/未分类内容 | 处置与承接方 | 影响 |
|---|---|---|---|
| U-01 | prefetch + pipeIn_valid=1 合法域；head/tail 身份不一致（OBS-13）；rr grant 无 marker（OBS-12） | deferred S3-DOMAIN-ILLEGAL-DOMAIN；设计 owner/S4/前端确认合法域与检查责任 | 非法域无法动态判正误，不列入 PASS |
| U-02 | trigger==1 是否计入 s3Exception（资料 vs RTL 冲突） | gap S3-FAULT-TRIGGER-CONFLICT；设计 owner 确认 | affected s3Exception/exceptionVec/cause/pipeOut 解释保持 open |
| U-03 | specialModeRequest 字段名/来源/条件（资料 specialModeEligible vs RTL） | gap S3-SPECIAL-CONFLICT；设计 owner 确认 | specialModeRequest 不形成 PASS |
| U-04 | OBS-01..OBS-14 缺失字段、位宽裁剪、断言移除、无复位初值、valid-only 提取合同 | 各场景仅比较已导出字段；残余由 design spec §4/§8 记录，设计 owner/消费者承接 | 未导出字段（OBS-05..11）无法动态观察；不得按端口缩小需求 |
| U-05 | 输入编码映射（OBS-15：instrType[0]/[1]、entrance[1]/[3]、cause_6、exceptionVec 位映射） | 按推断编码构造合法激励并在相邻场景记录；设计 owner 提供枚举 | 编码确认前相关行为均为 inferred |
| U-06 | dcacheReplay/dcacheError 合法时序、fault/ECC 门控与资料差异（§5 第2-3项） | S3-FAULT-* 仅按 inferred 公式计划；owner 确认后升级 | fault/ECC 相关 PASS 受限，冲突项 open |
| U-07 | 重放/异常时未导出载荷字段（OBS-07/OBS-08/OBS-10/OBS-11） | deferred S3-LQ-MISSING-FIELDS/S3-REPLAY-MISSING-FIELDS；owner/消费者承接 | 缺失字段正确性保持未证明，不删除相关需求 |
| U-08 | 一致性与覆盖实现尚未建立 | 后续阶段在 tests/coverage 实现中核对 behavior_matrix 场景 ID 与实际 collection；本阶段仅账目计划 | 当前不声称已执行或已通过 |
| U-09 | 事务 API 无法校验的上游合法域：prefetch 编码（OBS-15）、concat 身份（OBS-13）、grant 依赖 marker 仅按 inferred 规则（OBS-12） | API 边界拒绝可确定项，其余在 `OPEN_LEGAL_DOMAIN_RESIDUALS` 与本节登记；设计 owner/上游确认后升级为 confirmed 校验 | 相关行为保持 inferred/open，不形成超出范围的 PASS |
| U-10 | pipeIn 输入无 ready，接受语义只能定义为上升沿捕获；pipeOutBits 无复位初值（OBS-14） | API 明确区分 accepted/completed/cancelled/idle；首次有效捕获前不比较 pipeOutBits | 不能声称反压或首次复位值已验证 |
| U-11 | 资料与 RTL 在 trigger==1、specialMode、fault/ECC 门控等 17 项差异保持 open；最小合法事务避开这些字段 | 最小事务与固定判据仅覆盖无冲突条款；冲突项继续 gap | 冲突字段不形成 PASS |

## 基础事务 API 与最小合法事务判据

本节记录阶段 9（basic_api_implementation）的事务 API 合同、最小合法事务与独立判据；工程仍为 derive 模式，所有条目 basis=inferred/open，不构成 owner 确认或动态 PASS。

### API 语义与职责

- 事务构造：`env.request(inputs=...)` 必须提供全部 146 个可驱动输入字段；缺字段抛 `MissingTransactionFieldError`，未知字段/通道抛 `UnknownTransactionFieldError`，驱动输出/clock 分别抛 `IllegalDriveError`/`ClockOwnershipError`，越界值抛 `ValueRangeError`。`env.request(pipe_in=..., redirect=..., ...)` 以显式零模板为基线应用通道覆盖；`pipe_in.valid=1` 时必须显式提供身份字段 `entrance`、`uop_robIdx_flag/value/isFormer`、`vaddr`，`redirect.valid=1` 时必须提供 `level/robIdx_flag/value/isFormer`，`rar_nuke.valid=1` 时必须提供 `nuke`；未知键与越界值同样拒绝。
- 身份：`TransactionIdentity` 由 `(uop_robIdx_flag, uop_robIdx_value, uop_robIdx_isFormer, entrance, vaddr)` 组成，与 checker 的 pipeOut 身份一致；可选 `identity=` 声明必须与实际输入身份完全一致，否则 `IllegalInputDomainError`。
- 合法域（inferred/open）：`rrBankConflictFastReplayGrant=1` 仅在 `rrBankConflictFastReplay=1` 时接受；其余未确认规则保持残差（见下表与 `OPEN_LEGAL_DOMAIN_RESIDUALS`），不以 RTL 端口现状补规则。
- 生命周期：`env.issue(request)` 只驱动一圈输入并抓取/比较组合快照，不推进时钟；`env.accept(issued)` 由唯一 Execution 推进一个 `posedge clock`，先比较寄存 `pipeOut` 与完成义务再采样覆盖，返回 accepted 状态；`env.response(accepted)`/`env.complete(accepted)` 读取类型化响应并结清 API 账本；`env.submit(request)` 串联 issue→accept→complete；`env.finish()` 拒绝未结清的事务/驱动/响应义务，不自动补响应、复位或发新事务。accepted（请求在上升沿被捕获）不等于 completed（寄存 `pipeOut_valid=1` 响应已核对）；`pipeIn_valid=1` 且无 `pipeOut` 义务时记 cancelled，`pipeIn_valid=0` 记 idle。
- 测试不直接驱动/采样物理引脚，不在 Execution 内额外 Step，不轮询 DUT 输出构造 expected；所有期望来自独立输入语义与固定手算判据。

### 最小合法事务与独立判据

最小合法事务固定值（全部未列出的可驱动输入为 0，`reset=0`）：`pipeIn.valid=1`，`entrance=0x05`，`accessType_instrType=0b001`（标量编码推断，OBS-15），`uop_robIdx_flag=1/value=0x34/isFormer=0`，`vaddr=0x1234`，`fullva=0x5678`，`mask=0x00F0`，`paddr=0x0020`，`size=0b010`，`shouldWriteback=1`，`shouldWakeup=1`，`uop_rfWen=1`，`uop_fpWen=1`，`uop_v0Wen=1`，`uop_pdest=0xA5`，其余字段 0；无 redirect/concat/dcache/CSR/rar/fastReplay 动作。

- 判据一（writeback 最小事务，`minimal_legal_request("writeback")`）：同拍组合输出固定性质为 `io_ldout_toRob_valid=1`、`io_vldout_toRob_valid=0`、`io_ldout_toIntRf_valid=1`/`bits_pdest=0xA5`、`io_ldout_toFpRf_valid=1`、`io_vldout_toV0Rf_valid=1`、`io_vldS3WakeUp_pdest=0x25`、`io_lqWrite_valid=1`/`vaddr=0x1234`/`paddr=0x0020`/`mask=0x00F0`/`memBackTypeMM=1`/`updateAddrValid=1`、`io_exceptionInfo_valid=1`、`io_cancel=0`、`io_fastReplay_valid=0`、`io_revokeLastCycle=0`、`io_revokeLastLastCycle=0`、`io_rollback_valid=0`；上升沿 `io_pipeOut_valid=0`（`cancel_T=0`），义务记 cancelled。
- 判据二（pipeOut 最小事务，`minimal_legal_request("pipe_out")`）：同一组字段加 `pipeIn.unalignHead=1` 与 `io_unalignTailValid=1`（`cancel_T=1`、`kill=0`）；同拍写回类/RF/LQ/exceptionInfo valid 全 0，`io_cancel=1`；上升沿 `io_pipeOut_valid=1` 且 `pipeOut` 载荷按 head 原值及 s3 修正字段固定为 `entrance=0x05`、`vaddr=0x1234`、`fullva=0x5678`、`mask=0x00F0`、`paddr=0x0020`、`shouldWakeup=1`、`writebackDependOnTail=1`、`hasException=0`、`headAlwaysWriteback=0`、`matchInvalid=0`、`causeOrR=0`、`cause_0..11=0`。
- 独立来源：上述固定答案由 `design__load-s3.md` 公式与 RTL/资料的共同条款手算而得，不读取 DUT 输出；`env` 另外以 `semantics.py` 的全量输入派生公式独立比较全部组合输出与寄存 `pipeOut`，两者互为独立检查。判据与事务以 `env.minimal_legal_request/expectation` 暴露，供后续基础 API 功能测试与模型关闭时的独立 expected 使用；本阶段只以 `@pytest.mark.selftest/envcheck` 核对 API 边界，不计入 DUT 功能场景 PASS。

## 场景与 YAML

以下 YAML 为 `kind: verification` 的唯一本 DUT 块；所有场景状态为 active/deferred/out-of-domain，`deferred`/`out-of-domain` 附 reason。场景只描述硬件事务，不使用测试 API 名称。

```yaml
kind: verification
dut: LoadUnitS3
behavior_matrix:
  - scenario: S3-DOMAIN-RESET
    outcome: 复位空拍保持
    status: planned
  - scenario: S3-DOMAIN-IFACE
    outcome: 正常完成
    status: planned
  - scenario: S3-DOMAIN-ILLEGAL-DOMAIN
    outcome: 未证明/出域
    status: gap
    reason: prefetch/身份/grant 合法域未确认（OBS-12/OBS-13/OBS-15），DUT 无错误输出；待设计 owner 签核后补测
  - scenario: S3-KILL-PAIR
    outcome: 取消与kill
    status: planned
  - scenario: S3-CANCEL-WRITEBACK
    outcome: 取消与kill
    status: planned
  - scenario: S3-CANCEL-SIGNAL
    outcome: 取消与kill
    status: planned
  - scenario: S3-CONCAT-FIELDS
    outcome: 异常与tail合并
    status: planned
  - scenario: S3-CONCAT-PIPEOUT
    outcome: 异常与tail合并
    status: planned
  - scenario: S3-WB-ARM
    outcome: 正常完成
    status: planned
  - scenario: S3-WB-DEBUGINFO
    outcome: 正常完成
    status: planned
  - scenario: S3-RFW-ENABLE
    outcome: 正常完成
    status: planned
  - scenario: S3-RFW-PDEST
    outcome: 正常完成
    status: planned
  - scenario: S3-LQ-VALID
    outcome: 正常完成
    status: planned
  - scenario: S3-LQ-ADDR-SELECT
    outcome: 异常与tail合并
    status: planned
  - scenario: S3-LQ-UOP-HEAD
    outcome: 正常完成
    status: planned
  - scenario: S3-LQ-MISSING-FIELDS
    outcome: 未证明/出域
    status: gap
    reason: lqWrite 缺失字段 uop_trigger/is128bit/elemIdx/mbIndex/reg_offset/elemIdxInsideVd（OBS-07）无导出端口，无法动态观察比较
  - scenario: S3-LQ-CAUSE-PRIORITY
    outcome: 重放与ECC
    status: planned
  - scenario: S3-LQ-REPINFO
    outcome: 重放与ECC
    status: planned
  - scenario: S3-REPLAY-ACCEPT
    outcome: 重放与ECC
    status: planned
  - scenario: S3-REPLAY-PAYLOAD
    outcome: 重放与ECC
    status: planned
  - scenario: S3-REPLAY-MISSING-FIELDS
    outcome: 未证明/出域
    status: gap
    reason: fastReplay 缺失载荷字段与 cause 清零（OBS-08）未导出，无法动态验证
  - scenario: S3-REVOKE-ENCODE
    outcome: 重放与ECC
    status: planned
  - scenario: S3-ROLLBACK-TRIGGER
    outcome: 异常与tail合并
    status: planned
  - scenario: S3-ROLLBACK-LEVEL-PAYLOAD
    outcome: 异常与tail合并
    status: planned
  - scenario: S3-EXCINFO-VALID
    outcome: 异常与tail合并
    status: planned
  - scenario: S3-EXCINFO-FIELDS
    outcome: 异常与tail合并
    status: planned
  - scenario: S3-FAULT-DCACHE
    outcome: 故障与denied
    status: planned
  - scenario: S3-FAULT-ECC
    outcome: 重放与ECC
    status: planned
  - scenario: S3-FAULT-TRIGGER-CONFLICT
    outcome: 未证明/出域
    status: gap
    reason: 资料 design__load-s3.md §3 写 s3Exception 含 trigger==1，而 RTL/Scala 只取 10 个异常位并加 dcache fault；owner 确认前两侧并列不形成 PASS
  - scenario: S3-REG-VALID
    outcome: 复位空拍保持
    status: planned
  - scenario: S3-REG-BITS
    outcome: 复位空拍保持
    status: planned
  - scenario: S3-SPECIAL-CONFLICT
    outcome: 未证明/出域
    status: gap
    reason: 资料 specialModeEligible=concat.valid&(cause3|cause5|cause6) 与 RTL specialModeRequest=useS4HeadReplay?concat.specialModeReplay:pipeIn.specialModeReplay 冲突，缺独立判据
  - scenario: S3-OBS-STATIC
    outcome: 未证明/出域
    status: out-of-domain
    reason: 端口/源码写者读者静态对照由设计规格 OBS-01..OBS-15 承接，不属于 DUT 硬件事务仿真；缺失字段无动态观察端口
scenarios:
  - id: S3-DOMAIN-RESET
    requirement: R-DOMAIN-001
    stimulus: |-
      前态：时钟 clock 连续运行，前端与外部代理不驱动事务。先在非时钟沿把 reset 从 0 拉高并保持，观察异步响应；随后在 posedge clock 前释放 reset，先驱动 io_pipeIn_valid=0 连续空拍，再首次驱动合法 io_pipeIn_valid=1 与 io_pipeIn_bits_*（非 prefetch、已导出合法字段）。所有输入在 posedge clock 前稳定。
    expected: |-
      reset=1 时 io_pipeOut_valid 异步变为 0 且不依赖 clock 沿；reset=0 后空拍各拍保持 io_pipeOut_valid=0；首次 io_pipeIn_valid=1 捕获前 io_pipeOut_bits_* 不比较（允许未初始化/随机值）；首次合法 pipeIn 后 bits 按 R-REG-001 寄存。接口不存在 io_pipeIn_ready、io_pipeOut_ready、io_lqWrite_ready 输出，DUT 不以 ready 反压接受输入。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-DOMAIN-001 与 #R-REG-001（由 LoadUnitS3.sv:637-690 与 design__load-s3.md §2/§9 推断，basis=inferred，非 confirmed/owner 签核）；适用异步 reset、空拍与有效输出观察；不用于证明首次 pipeIn_valid 前 bits 值。
    completion: |-
      在 reset 上升沿后稳定窗口与每个 posedge clock 后采样 io_pipeOut_valid/bits 并核对端口清单无 ready；确认异步清零、空拍保持、首拍前不比较；输入在首次有效捕获后结清；OBS-14 的无复位合同保持 open，不形成超出推断范围的 PASS。
    status: active
  - id: S3-DOMAIN-IFACE
    requirement: R-DOMAIN-001
    stimulus: |-
      上游 S2 producer 在 posedge clock 前驱动合法 io_pipeIn_valid=1 与 io_pipeIn_bits_*；前端、S4、DCache/ECC、CSR 代理同时驱动合法可区分的 io_redirect_*、io_unalignConcat_*、io_unalignTailValid、io_dcache*、io_csrCtrl_*；仅 io_fastReplay_ready 由 replay 消费者代理驱动 0/1。覆盖当前拍组合输出稳定传播，以及下一 posedge clock 前撤下输入改为空拍。
    expected: |-
      除 io_fastReplay_valid && io_fastReplay_ready 外，所有事务输出仅以 valid/wen/payload 表达且无 ready 输入/输出；同拍组合输出由当前输入唯一决定并在输入稳定后同拍可见；io_pipeOut_valid/bits 只在 posedge clock 更新；io_fastReplay_ready 只影响 fastReplay 接受及相应 io_lqWrite_valid，不改变其他写回/唤醒/LQ 输出。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-DOMAIN-001 与 §2 端口形状（由 LoadUnitS3.sv:46-430 与 NewLoadUnit.scala:1308-1375 推断，inferred）；适用已导出端口集合与组合/时序相位；不证明未导出字段或上游生产者行为。
    completion: |-
      在一个合法事务拍与随后空拍，于组合稳定窗口采样全部已导出输出端口，在下一 posedge clock 后采样 io_pipeOut_*；逐端口核对 valid-only 形状、无 ready 端口、组合传播和寄存拍；空拍后无额外响应，事务结清。
    status: active
  - id: S3-DOMAIN-ILLEGAL-DOMAIN
    requirement: R-DOMAIN-001
    stimulus: |-
      计划覆盖非法/未确认边界：io_pipeIn_valid=1 且 accessType 为 prefetch；同拍 io_unalignTailValid=1 与 io_unalignConcat_valid=1 但 head/tail 身份不一致（concat 输入缺 robIdx/lqIdx，不能完整表达）；io_rrBankConflictFastReplayGrant=1 而 rrBankConflictFastReplay=0。当前不生成非法激励，保留为未证明域。
    expected: |-
      无法独立定义（资料未确认合法域与 DUT 行为）；不得把这些输入当作正常功能反例或 PASS。
    oracle: |-
      LoadUnitS3/NewLoadUnit.scala:1392,1430-1433,1506-1509 的断言/XSError 未保留在生成 RTL（OBS-12/OBS-13）；仅 RTL/源码推断（inferred），无 owner 确认，不构成 confirmed oracle。
    completion: |-
      缺设计 owner 对 prefetch 合法域、head/tail 身份前提与 RR grant marker 的独立合同；承接方：设计 owner/S4/前端；关闭条件：取得签核合法域后补合法/非法对照与观察责任；当前不影响其余合法域场景，但该域不计入 PASS。
    status: deferred
    reason: 合法输入域与身份前提未确认（OBS-12/OBS-13/OBS-15）且 DUT 无相应错误输出；待设计 owner 签核后补测。
  - id: S3-KILL-PAIR
    requirement: R-KILL-001
    stimulus: |-
      上游 S2 驱动合法 io_pipeIn_valid=1（含非零 uop_robIdx_*、shouldFastReplay=1 与可写回条件使当前拍有 ldout/vldout/lqWrite/RF/rollback 输出）；前端 redirect producer 在同拍组合稳定前驱动 io_redirect_valid=1 与 io_redirect_bits_{level,robIdx_flag,robIdx_value,isFormer} 的成对样本：命中 kill 的同项/环比较组合与不命中对照，覆盖 flag/value/isFormer/level 边界；随后撤 redirect 并保持 pipeIn 空拍作恢复对照。
    expected: |-
      按独立 kill 公式：kill = io_redirect_valid & ((level & sameFlag & sameValue & (pipe.robIdx_isFormer == redirect.isFormer)) | (pipe.robIdx_flag ^ redirect.robIdx_flag ^ (pipe.robIdx_value > redirect.robIdx_value)) | (sameFlag & sameValue & ~pipe.robIdx_isFormer & redirect.isFormer))。kill=1 时当前拍 io_fastReplay_valid=0、下一拍 io_pipeOut_valid=0；同拍 ldout/vldout/lqWrite/RF/rollback valid 不被 kill 额外抑制（仍按各自公式）；kill=0 对照允许相应输出，下一拍 pipeOutValid 按 ~(kill | ~cancel_T) & pipeIn_valid。空拍后恢复公式值。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-KILL-001（由 design__load-s3.md §2 与 LoadUnitS3.sv 推断，inferred，非 confirmed）；适用已导出 fastReplay_valid、pipeOut_valid 与同拍写回组合输出；RobPtr.needFlush 精确定义与 kill 是否应抑制同拍写回待 owner 确认。
    completion: |-
      在当前拍输入稳定组合窗口采样 fastReplay_valid 与 ldout/vldout/lqWrite/RF/rollback 输出，在下一 posedge clock 后采样 io_pipeOut_valid；确认 kill=1/0 成对差异、作用范围与恢复拍；每个 pipeIn 事务在恢复空拍后结清且无多余 valid。
    status: active
  - id: S3-CANCEL-WRITEBACK
    requirement: R-CANCEL-001
    stimulus: |-
      上游 S2 驱动 io_pipeIn_valid=1、shouldWriteback=1、shouldWakeup=1、rfWen/fpWen/v0Wen/vecWen 至少一路置位、matchInvalid=1 且 rollback 条件成立的合法输入；S4 驱动 io_unalignHead 与 io_unalignTailValid 四组合（00/01/10/11），cancel_T=1 时覆盖 hasException=0/1；保持 io_redirect_valid=0。另加 io_pipeIn_valid=0 且 unalignHead=unalignTailValid=1 的空拍对照。
    expected: |-
      cancel_T = io_pipeIn_bits_unalignHead & io_unalignTailValid。cancel_T=1 且 pipeIn_valid=1 时：io_ldout_toRob_valid=0、io_vldout_toRob_valid=0、io_ldout_toIntRf_valid=0、io_ldout_toFpRf_valid=0、io_vldout_toVecRf_valid=0、io_vldout_toV0Rf_valid=0、io_lqWrite_valid=0、io_rollback_valid=0、io_lqWrite_bits_updateAddrValid=0；其余组合按原公式。下一拍 io_pipeOut_valid = ~(kill | ~cancel_T) & pipeIn_valid。pipeIn_valid=0 时组合 cancel_T 不产生输出副作用（io_cancel 另见 S3-CANCEL-SIGNAL）。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-CANCEL-001（design__load-s3.md §2 与 RTL 推断，inferred）；适用 cancel_T 对写回类 valid 与 updateAddrValid 的抑制及 pipeOutValid 下一拍关系；isScalar=instrType[0] 仅作推断项记录。
    completion: |-
      每个输入拍在组合稳定窗口采样上述写回类 valid、io_lqWrite_bits_updateAddrValid、io_cancel 及取消相关 bits，在下一 posedge clock 后采样 io_pipeOut_valid；确认 cancel_T=1 无写回副作用、取消拍无未结清事务、恢复空拍无额外响应。
    status: active
  - id: S3-CANCEL-SIGNAL
    requirement: R-CANCEL-001
    stimulus: |-
      前端不施加 kill；上游 S2 在 posedge clock 前驱动合法 io_pipeIn_valid=1，覆盖 shouldWakeup（含 concat.valid 且 io_unalignConcat_bits_shouldWakeup=0/1 的合并组合）、accessType_instrType[0]（标量/向量编码推断）与 unalignHead/unalignTailValid 四组合；同时驱动可区分的 concat.valid 与相关位字段。
    expected: |-
      io_cancel = pipeIn_valid & (cancel_T | (~shouldWakeup & instrType[0]))，其中 shouldWakeup = (pipe.shouldWakeup & ~dcacheFault & ~eccReplay) & (~concat_valid | concat.shouldWakeup)；仅条件成立时为 1。下一拍 io_pipeOut_valid 仍仅为 ~(kill | ~cancel_T) & pipeIn_valid，不因 io_cancel 单独置 1 而变为 1（cancel_T=0 时下一拍 0）。无未声明的写回/回滚有效响应。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-CANCEL-001、#R-WB-001（inferred，来自 design__load-s3.md §2/§3/§8 与 RTL:1035-1037）；适用 io_cancel 组合公式与 pipeOutValid；isScalar 映射与 concat.shouldWakeup 合并条件待 owner 签核。
    completion: |-
      同拍组合稳定窗口采样 io_cancel、相关写回 valid 与 shouldWakeup 影响输出，下一 posedge clock 后采样 io_pipeOut_valid；核对全部组合与清零条件、确认无额外响应并结清输入。
    status: active
  - id: S3-CONCAT-FIELDS
    requirement: R-CONCAT-001
    stimulus: |-
      上游 S2 驱动合法 head io_pipeIn_valid=1 与字段值 A；S4 在同拍驱动 io_unalignConcat_valid=1，遍历 hasException×causeOrR 四组合（00/01/10/11），并让 tail 的 exceptionVec_23/21/19/15/13/7/6/5/4/3、uop_trigger、fullva/gpaddr/isForVSnonLeafPTE/tlbException_vaNeedExt、vaddr/mask/paddr、tlbId/tlbFull、mshrId/handledByMSHR、entrance、replayQueueIdx、nc/mmio 与 head 取可区分值；另驱动 io_unalignConcat_valid=0 对照。
    expected: |-
      条件分离：E = unalignConcat_valid & hasException。E=1 时合并 exceptionVec_3/4/5/6/7/13/15/19/21/23、triggerAction、exceptionFullva/exceptionGpaddr/exceptionIsForVSnonLeafPTE 来自 concat；E=0 时 5/19 取 s3ExceptionVec_5/19、其余取 pipeIn 原始位。useS4HeadReplay = unalignConcat_valid & causeOrR 为 1 时 LQ replay cause/tlb_id/tlb_full/rep_from_unalign_head 取 concat，否则取 head/pipeIn。concat_valid=1 时 LQ 的 vaddr/mask/paddr/schedIndex 取 concat，isLoadReplay tail 项使能，handledByMSHR 与 rep_info_mshr_id 在 concat.cause_6=1 时取 concat。E 与 useS4HeadReplay 不得互换。specialModeRequest 不在此判定（见 S3-SPECIAL-CONFLICT）。exceptionVec_5/19 合并值与 s3Exception 分离。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-CONCAT-001、#R-LQ-001、#R-LQ-002、#R-WB-001（由 design__load-s3.md §2/§4 与 RTL 推断，inferred）；适用已导出的 ldout/vldout/lqWrite/exceptionInfo 合并字段；tail 身份与缺失字段（OBS-13/OBS-07）不由本场景证明。
    completion: |-
      每个输入拍在组合稳定窗口采样 ldout_toRob/vldout_toRob/lqWrite/exceptionInfo 已导出合并字段，逐字段对照条件来源表；下一拍 pipeOut=head 由 S3-CONCAT-PIPEOUT 核对；确认 E 与 causeOrR 独立/同时/均零四组合可区分，无额外响应并结清每个输入事务。
    status: active
  - id: S3-CONCAT-PIPEOUT
    requirement: R-CONCAT-001
    stimulus: |-
      上游 S2 驱动合法 io_pipeIn_valid=1、head 字段 A；S4 在连续拍分别驱动 io_unalignConcat_valid=1 且 tail 字段 B 与 A 明显不同（覆盖 hasException=1 与 causeOrR=1），覆盖 cancel_T=0/1 与 kill=0/1，随后驱动空拍；信号均在 posedge clock 前稳定。
    expected: |-
      io_pipeOut_bits_* 在 posedge clock 寄存的始终是 head(pipeIn) 字段与 s3 修正字段（exceptionVec_23/21/s3ExceptionVec_19/15/13/7/6/s3ExceptionVec_5/4/3、cause_5 修正、causeOrR 修正、shouldWakeup=s3ShouldWakeup、matchInvalid=s3MatchInvalid、hasException=s3Exception、headAlwaysWriteback=s3Exception|s3MatchInvalid、writebackDependOnTail=s3ShouldWriteback&~s3Exception&~s3MatchInvalid、shouldRarViolation=s3RarViolation），不得混入 concat/tail 的 vaddr/mask/paddr/fullva/gpaddr/entrance 等值；pipeIn_valid=1 时即使 kill=1 或 cancel_T=0 也更新 bits；pipeIn_valid=0 空拍保持旧 bits；io_pipeOut_valid 单独按 ~(kill|~cancel_T)&pipeIn_valid。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-CONCAT-001、#R-REG-001（design__load-s3.md §2/§9 与 RTL:643-690 推断，inferred）；适用已导出 pipeOut 字段集；pipeOut 缺失字段（OBS-09）与非复位初值（OBS-14）保持 open。
    completion: |-
      每个 posedge clock 后采样 io_pipeOut_valid 与全部已导出 io_pipeOut_bits_*，与 head 历史寄存模型逐字段比较；确认 tail 字段绝不出现在 pipeOut、kill/cancel 拍 bits 仍更新、空拍保持，输入事务结清且无未预期 valid。
    status: active
  - id: S3-WB-ARM
    requirement: R-WB-001
    stimulus: |-
      上游 S2 驱动合法 io_pipeIn_valid=1，覆盖 shouldWriteback=0/1、vecWen=0/1、dcacheFault/eccReplay（由 csrCtrl_cacheErrorEnable/troubleMaker/dcacheDenied/Corrupt/Error/Replay 及 concat 异常组合产生）、cancel_T=0/1；S4 驱动 io_unalignConcat_valid=0/1 并设置 headAlwaysWriteback、writebackDependOnTail、io_unalignConcat_bits_shouldWakeup、hasException；head 带不同 s3Exception/s3MatchInvalid 来源。
    expected: |-
      s3ShouldWakeup = pipeIn.shouldWakeup & ~dcacheFault & ~eccReplay；s3ShouldWriteback = (pipeIn.shouldWriteback | dcacheFault) & ~eccReplay；shouldWakeup = s3ShouldWakeup & (~concat_valid | concat.shouldWakeup)；shouldWriteback = pipeIn_valid & (concat_valid ? (concat.headAlwaysWriteback | concat.writebackDependOnTail & s3ShouldWriteback) : s3ShouldWriteback)；ldoutValid = shouldWriteback & ~pipeIn.vecWen & ~cancel_T；vldoutValid = shouldWriteback & pipeIn.vecWen & ~cancel_T；updateAddrValid = ldoutValid | vldoutValid。ldout 与 vldout 互斥；异常 head（headAlwaysWriteback=1）不等待 tail 立即写回；无异常 head 依赖 writebackDependOnTail 与 head s3ShouldWriteback。RF 写 valid 不随 shouldWriteback 归零（由 S3-RFW-ENABLE 核对）。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-WB-001、#R-FAULT-001（design__load-s3.md §3 与 RTL 推断，inferred）；适用 ldout/vldout/updateAddrValid 与武装条件；fault/ECC 门控与资料差异待 owner 确认，仅作推断预期记录。
    completion: |-
      每个合法输入拍在组合稳定窗口采样 ldout/vldout/updateAddrValid 及四条 RF valid（对照不被 writeback 门控），下一 posedge clock 后采样 pipeOut 相关字段；确认互斥、立即/依赖/无写回与 cancel 抑制、fault/ECC 门控各组合正确，事务结清。
    status: active
  - id: S3-WB-DEBUGINFO
    requirement: R-WB-001
    stimulus: |-
      上游 S2 在合法写回拍驱动 io_pipeIn_valid=1、vecWen=0/1、可区分的 uop_robIdx_*、exceptionVec/uop_trigger，并遍历 uncacheReplay×ncReplay×pmp_mmio 合法组合（000..111，含 isMMIO/isNCIO 边界），同时 head/tail 取不同值以检查 robIdx 与 exceptionVec/trigger 来源。
    expected: |-
      io_ldout_toRob_bits_debugInfo_isMMIO = uncacheReplay & ~ncReplay；io_ldout_toRob_bits_debugInfo_isNCIO = uncacheReplay & ncReplay & pmp_mmio；io_ldout_toRob_bits_robIdx_* 与 io_vldout_toRob_bits_robIdx_* 取 pipeIn.uop.robIdx 直通；ldout/vldout 的 exceptionVec_* 与 trigger 取合并后的 exceptionVec/triggerAction（合并规则见 S3-CONCAT-FIELDS）；debugInfo 仅在 ldout valid 时作为事务内容比较，invalid 拍不得出现伪写回。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-WB-001、#R-CONCAT-001（design__load-s3.md §8 lines 139-140 与 RTL:803-820 推断，inferred）；适用已导出 ldout/vldout 字段；未导出 debugInfo 子字段（OBS-05）open。
    completion: |-
      在 ldout/vldout valid 的有效事务拍组合稳定窗口采样 debugInfo_isMMIO/isNCIO、robIdx、exceptionVec/trigger 并逐位对照独立公式；确认 8 种组合与 invalid 边界无伪 valid，消除杂散响应并结清事务。
    status: active
  - id: S3-RFW-ENABLE
    requirement: R-RFW-001
    stimulus: |-
      上游 S2 在 posedge clock 前驱动合法 io_pipeIn_valid=0/1，独立遍历 rfWen/fpWen/v0Wen/vecWen 单 bit 与多路组合、shouldWakeup（含 dcacheFault/eccReplay 抑制与 concat.shouldWakeup 合并）0/1、cancel_T=0/1；同时设置 shouldWriteback=0 与 1 证明 RF 写不依赖 writeback；head 与 concat 给不同 pdest[7:0]。
    expected: |-
      io_ldout_toIntRf_valid = pipeIn.rfWen & pipeIn_valid & ~cancel_T & shouldWakeup；io_ldout_toFpRf_valid = pipeIn.fpWen & pipeIn_valid & ~cancel_T & shouldWakeup；io_vldout_toVecRf_valid = io_vldS3WakeUp_wen = pipeIn.vecWen & pipeIn_valid & ~cancel_T & shouldWakeup；io_vldout_toV0Rf_valid = pipeIn.v0Wen & pipeIn_valid & ~cancel_T & shouldWakeup。四条使能不依赖 shouldWriteback/writebackArmed；无效时对应 valid/wen=0。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-RFW-001（design__load-s3.md §3 lines 55-56 与 RTL 推断，inferred）；适用四条已导出 RF valid/wen；isFromLoadUnit 缺失（OBS-06）open。
    completion: |-
      每个输入拍组合稳定窗口采样四条 RF valid、vldS3WakeUp_wen 与 shouldWriteback 独立性对照；确认所有 wen/shouldWakeup/cancel/valid 组合与 fault/ECC 门控正确，无额外有效脉冲，输入事务结清。
    status: active
  - id: S3-RFW-PDEST
    requirement: R-RFW-001
    stimulus: |-
      上游 S2 在合法有效拍驱动 8 位 io_pipeIn_bits_pdest，覆盖 bit7=0/1 且低位与高位不同的可区分值（如 0x00、0x7F、0x80、0xA5），同时使 rfWen/fpWen/vecWen/v0Wen 通路请求有效并设置可写回与 shouldWakeup=1。
    expected: |-
      io_ldout_toIntRf_bits_pdest[7:0]、io_ldout_toFpRf_bits_pdest[7:0]、io_vldout_pdest[7:0]、合法 LQ 写拍的 io_lqWrite_bits_uop_pdest[7:0] 与合法 fastReplay 拍的 io_fastReplay_bits_uop_pdest[7:0] 均逐位等于 pipeIn.pdest[7:0]；io_vldS3WakeUp_pdest[6:0] 仅等于 pipeIn.pdest[6:0]（bit7 不导出）；各路径使用同一 head pdest，不随 concat/tail 替换。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-RFW-001（RTL:802,821-823 等与 Scala:1768-1769 推断，inferred）；适用已导出 pdest 位宽与裁剪；vldS3WakeUp.pdest 高位/delay 与 isFromLoadUnit 缺失（OBS-02/OBS-06）open。
    completion: |-
      在对应输出 valid 的组合稳定窗口采样各 pdest 字段；确认 8 位透传与 7 位裁剪位映射、无位错位，对每个有效请求结清且无额外写使能。
    status: active
  - id: S3-LQ-VALID
    requirement: R-LQ-001
    stimulus: |-
      上游 S2 驱动合法 io_pipeIn_valid=0/1、shouldFastReplay=0/1、rrBankConflictFastReplay=0/1、rrBankConflictFastReplayGrant（仅 marker=1 时合法驱动 0/1）；replay 消费者驱动 io_fastReplay_ready=0/1；S4 驱动 concat.valid/hasException/shouldWakeup 与 unalignHead/unalignTailValid；DCache/ECC 代理驱动产生 eccReplay 的合法组合。覆盖被接受 fastReplay、反压（ready=0）、无 grant、exception、eccReplay、cancel_T 与 pipeIn_valid=0。
    expected: |-
      allowRR = ~(shouldFastReplay & rrBankConflictFastReplay) | rrBankConflictFastReplayGrant；io_lqWrite_valid = pipeIn_valid & ~(~exception & shouldFastReplay & io_fastReplay_ready & allowRR & ~eccReplay) & ~cancel_T，其中 ~exception = ~(s3Exception | (concat_valid & concat.hasException))。被接受 fastReplay（doFastReplay）拍 io_lqWrite_valid=0；反压、无 RR grant、无 shouldFastReplay、pipeIn_valid=0、cancel_T=1 时 io_lqWrite_valid=0；除被接受 fastReplay 外，pipeIn_valid=1 且 ~cancel_T 且无 eccReplay/exception 时写 LQ；updateAddrValid = ldoutValid | vldoutValid。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-LQ-001、#R-REPLAY-001（design__load-s3.md §4 与 RTL 推断，inferred）；适用 lqWrite_valid 条件与写回 valid 关系；~exception/~eccReplay 条件相对资料补充为推断，待 owner 确认。
    completion: |-
      每个输入拍组合稳定窗口采样 io_lqWrite_valid、io_fastReplay_valid/ready、updateAddrValid 与写回 valid；确认接受/反压/无 grant/异常/ecc/cancel/空拍全部条件及被接受 fastReplay 跳过 LQ 的禁止副作用，事务结清。
    status: active
  - id: S3-LQ-ADDR-SELECT
    requirement: R-LQ-001
    stimulus: |-
      上游 S2 驱动合法 head io_pipeIn_valid=1，head/tail 对 vaddr/mask/paddr/fullva/gpaddr/isForVSnonLeafPTE/nc/mmio/pmp_mmio/accessType_instrType[1]/size/entrance[1]/[3]/handledByMSHR/replayQueueIdx/uncacheReplay/ncReplay 取可区分值；S4 驱动 io_unalignConcat_valid=0/1，valid=1 时覆盖 hasException=0/1 与 cause_6=0/1；保持 cancel_T=0 与合法 LQ 写使能。
    expected: |-
      LQ 写拍字段：vaddr/mask/paddr 在 concat_valid=1 时取 concat 否则 head；fullva/gpaddr/isForVSnonLeafPTE 取合并值（仅 concat_valid&hasException 时取 tail）；nc = pipeIn.nc | (uncacheReplay & ncReplay)；mmio = pipeIn.mmio；memBackTypeMM = ~pmp_mmio；isvec = accessType_instrType[1]；alignedType = size；isLoadReplay = pipeIn.entrance[1] | pipeIn.entrance[3] | (concat.entrance[1] | concat.entrance[3]) & concat_valid；handledByMSHR = (concat.cause_6 & concat_valid) ? concat.handledByMSHR : pipeIn.handledByMSHR；schedIndex = concat_valid ? concat.replayQueueIdx : pipeIn.replayQueueIdx；isHyper = pipeIn.tlbException_isHyper 始终取 head。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-LQ-001、#R-CONCAT-001（design__load-s3.md §4 与 RTL:896-918 等推断，inferred）；适用已导出 LQ 字段；缺失 uop_trigger/is128bit/向量元数据（OBS-07）open；specialModeRequest 另见 gap。
    completion: |-
      在 LQ 写拍组合稳定窗口采样 io_lqWrite_valid 与全部上述已导出字段，按条件来源表逐字段比较；确认 head/tail 区分、isHyper=head、schedIndex/handledByMSHR 选择、cancel/反压不误写并结清输入。
    status: active
  - id: S3-LQ-UOP-HEAD
    requirement: R-LQ-001
    stimulus: |-
      上游 S2 驱动合法 io_pipeIn_valid=1 与可区分 uop 字段（isRVC/ftqPtr/ftqOffset/fuOpType/rfWen/fpWen/vecWen/v0Wen/pdest/robIdx/storeSetHit/waitSqIdx/loadWaitBit/loadWaitStrict/lqIdx/sqIdx）与 pmp_mmio/nc/mmio/uncacheReplay/ncReplay；S4 驱动 concat.valid 且其字段取不同值；出现写回有效与无效拍各一次并覆盖 cancel_T=0/1。
    expected: |-
      LQ 写有效拍的所有已导出 head uop 字段（isRVC/ftqPtr/ftqOffset/fuOpType/rfWen/fpWen/vecWen/v0Wen/pdest/robIdx/storeSetHit/waitSqIdx/loadWaitBit/loadWaitStrict/lqIdx/sqIdx）逐位等于 pipeIn 输入；isHyper=pipeIn.tlbException_isHyper；updateAddrValid=ldoutValid|vldoutValid 随写回有效条件正确；LQ 写无效拍 io_lqWrite_valid=0 且不把无效拍值当作已接受 LQ 写；specialModeRequest 不在此判定。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-LQ-001（design__load-s3.md §4 表格与 RTL:846-951 推断，inferred）；适用已导出 LQ uop/字段；uop_trigger、is128bit、elemIdx、mbIndex、reg_offset、elemIdxInsideVd 等缺失（OBS-07）open。
    completion: |-
      在 LQ 写有效拍组合稳定窗口采样 io_lqWrite_bits_* 全部已导出 uop 字段与 updateAddrValid，逐字段对照 head 输入历史；确认无效拍无 LQ 写、有效拍字段无串位且被接受事务结清。
    status: active
  - id: S3-LQ-MISSING-FIELDS
    requirement: R-LQ-001
    stimulus: |-
      计划针对 RTL 未导出的 lqWrite 字段 uop.trigger、is128bit、elemIdx、mbIndex、reg_offset、elemIdxInsideVd（Scala 写者见 NewLoadUnit.scala:1610,1624-1631）构造 head/tail 合法输入并尝试从 DUT 端口观察；当前端口清单无这些字段。
    expected: |-
      无法从 DUT 已导出端口观察；不得以现有端口缩小需求或宣称通过。
    oracle: |-
      LoadUnitS3/NewLoadUnit.scala:1610-1631 与 LoadUnitS3.sv:135-429 端口清单（OBS-07，open/inferred）；无 owner/LQ 消费者独立合同，不构成动态 oracle。
    completion: |-
      缺 LQ 消费者字段合同与导出端口；承接方：设计 owner/LQ；关闭条件：确认是否需要导出并补充模型与比较；当前只记录静态残余，不形成 PASS。
    status: deferred
    reason: 观察端口缺失（OBS-07），无法在本层事务上观察或比较；需 owner/LQ 合同决定是否新增导出。
  - id: S3-LQ-CAUSE-PRIORITY
    requirement: R-LQ-002
    stimulus: |-
      上游 S2 在合法 LQ 写拍驱动 io_pipeIn_bits_cause_* 单 bit 样本（0..6、8..11）与多 bit 优先级冲突样本（至少覆盖 0>1>2>3>4>5>6>8>9>10>11 相邻/跨级冲突，如 cause0&cause5、cause4&cause11、cause6&cause8）；S4 驱动 io_unalignConcat_valid=0/1 与 causeOrR=0/1 切换 useS4HeadReplay 侧来源（两侧 cause 不同），并切换 head/tail 的 cause_6；同时覆盖 eccReplay=0/1 使 head cause_5 被修正注入。
    expected: |-
      lqWriteCauseOH 为 13 位 one-hot：useS4HeadReplay=1 时取 concat cause，否则取 pipeIn cause；优先级 0>1>2>3>4>5>6>8>9>10>11 分别映射 bit0..6、bit8..11；无 cause 有效时全 0；io_lqWrite_bits_rep_info_cause_7 与 _cause_12 恒 0；head 侧 cause_5 = pipeIn.cause_5 | eccReplay 参与优先级与输出；rep_info_need_rep = useS4HeadReplay | causeOrR（causeOrR = pipeIn.causeOrR | eccReplay）；rep_info_rep_from_unalign_head = useS4HeadReplay。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-LQ-002、#R-FAULT-001（design__load-s3.md §4 one-hot 列与 RTL:555-592,940-945 推断，inferred）；适用已导出 rep_info cause/need_rep/rep_from_unalign_head；LoadReplayCauses 编码待 owner 确认（OBS-15），bit7/12 为结构常量。
    completion: |-
      在 LQ 写拍组合稳定窗口采样全部 io_lqWrite_bits_rep_info_cause_*、need_rep、rep_from_unalign_head，逐位对照独立优先级编码；确认 bit7/12 恒 0、useS4HeadReplay 两侧切换与 ecc 注入可区分，无多热/无热错误，事务结清。
    status: active
  - id: S3-LQ-REPINFO
    requirement: R-LQ-002
    stimulus: |-
      上游 S2 驱动合法 LQ 写拍，head/tail 给 mshrId、replayQueueIdx、tlbId、tlbFull、paddr[5]、dataInvalidSqIdx、addrInvalidSqIdx、handledByMSHR 取不同可区分值；S4 驱动 io_unalignConcat_valid=0/1、causeOrR=0/1、cause_6=0/1、shouldWakeup，并切换 headAlwaysWriteback/writebackDependOnTail；覆盖健康写回与异常/ECC 拍。
    expected: |-
      rep_info_need_rep = useS4HeadReplay | causeOrR；rep_info_last_beat = paddr[5]，其中 paddr 为 concat.valid 选择后的合并 paddr；rep_info_mshr_id = (concat.cause_6 & concat.valid) ? concat.mshrId : pipeIn.mshrId；rep_info_tlb_id/tlb_full = useS4HeadReplay ? concat.tlbId/tlbFull : pipeIn.tlbId/tlbFull；rep_info_data_inv_sq_idx/addr_inv_sq_idx 取 pipeIn 对应字段；handledByMSHR 同 mshr 选择条件；以上仅在 LQ 写有效拍消费。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-LQ-002、#R-LQ-001（design__load-s3.md §4 与 RTL:591-592,908-932 推断，inferred）；适用已导出 rep_info/mshr/sched 字段；cause_6=C_DM 与 tlb/mshr 编码映射推断（OBS-15），待 owner 确认。
    completion: |-
      在 LQ 写拍组合稳定窗口采样全部已导出 rep_info_*、handledByMSHR、schedIndex 与相关字段，逐字段按选择条件比较；确认 need_rep/last_beat/mshr/tlb 选择与 invalid 拍无伪写，事务结清。
    status: active
  - id: S3-REPLAY-ACCEPT
    requirement: R-REPLAY-001
    stimulus: |-
      上游 S2 在 posedge clock 前驱动合法 io_pipeIn_valid=0/1、shouldFastReplay=0/1、rrBankConflictFastReplay=0/1 与合法 rrBankConflictFastReplayGrant（仅 marker=1 时可为 1/0）；replay 消费者驱动 io_fastReplay_ready=0/1；前端在独立拍驱动 io_redirect_* 命中/不命中 kill；S4 驱动 hasException=0/1；DCache/ECC 驱动 eccReplay 相关合法条件；同时布置可写回/LQ 条件观察副作用。
    expected: |-
      allowRR = ~(shouldFastReplay & rrBankConflictFastReplay) | rrBankConflictFastReplayGrant；io_fastReplay_valid = pipeIn_valid & ~kill & ~exception & shouldFastReplay & allowRR & ~eccReplay，~exception = ~(s3Exception | (concat_valid & concat.hasException))；io_fastReplay_valid=1 且 io_fastReplay_ready=1 为被接受 fastReplay，此时 io_lqWrite_valid=0；被反压（ready=0）、无 RR grant（marker=1 且 grant=0）或 shouldFastReplay=0 时 io_fastReplay_valid=0，满足 LQ 条件时应写 LQ；kill/s3Exception/concat head exception/eccReplay 均抑制 fastReplay；无 grant 时不得输出 fastReplay。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-REPLAY-001、#R-LQ-001（design__load-s3.md §4/§5 与 RTL:846-853,951-953 推断，inferred）；适用 fastReplay_valid 与 lqWrite_valid 互斥/门控；RR grant marker 合法性由上游保证（OBS-12），接口语义待 owner 确认。
    completion: |-
      每个输入拍组合稳定窗口采样 fastReplay_valid/ready、fastReplay_bits 是否有有效事务、lqWrite_valid 与写回/RF 输出；确认接受/反压/无 grant/kill/exception/eccReplay/shouldFastReplay 组合的抑制与 LQ 写互斥关系，输入事务结清且无假 valid。
    status: active
  - id: S3-REPLAY-PAYLOAD
    requirement: R-REPLAY-001
    stimulus: |-
      上游 S2 在合法 fastReplay 被接受拍（shouldFastReplay=1、io_fastReplay_ready=1、marker/grant 许可、无 kill/exception/eccReplay）为全部已导出 fastReplay 子集字段（entrance、accessType_instrType/pftType/pftCoh、uop_exceptionVec_23/19/15/7/6、uop 字段集、vaddr/fullva/size/mask/paddr/mshrId/replayQueueIdx/uncacheReplay/ncReplay）设置与 head 可区分值，同时让 S4 concat 字段取不同值。
    expected: |-
      io_fastReplay_bits_* 所有已导出字段逐位等于 pipeIn（head）对应字段透传，不取 concat/tail 字段；io_fastReplay_valid=1 且 io_fastReplay_ready=1 时 io_lqWrite_valid=0；未导出字段（OBS-08）不比较也不以端口当前形状缩小需求。Scala 的 fastReplay.cause=0 未被 RTL 导出，不在本场景声称验证。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-REPLAY-001（design__load-s3.md §5 与 RTL:951-1000 等推断，inferred）；适用 io_fastReplay_bits_* 已导出子集与 head 透传；缺失载荷字段/cause 清零（OBS-08）open。
    completion: |-
      在被接受 fastReplay 拍组合稳定窗口采样全部导出 fastReplay bits 字段并与 head 输入历史逐字段比较，同时确认 lqWrite_valid 被抑制；覆盖被接受与空字段区分值，事务结清且无额外有效输出。
    status: active
  - id: S3-REPLAY-MISSING-FIELDS
    requirement: R-REPLAY-001
    stimulus: |-
      计划验证 fastReplay 未导出载荷字段（exceptionVec_21/13/5/4/3、uop_trigger、tlbException_vaNeedExt/isHyper、gpaddr、isForVSnonLeafPTE、pmp_mmio、nc、mmio、cause_*、specialModeReplay、handledByMSHR、troubleMaker、matchInvalid、shouldWakeup、shouldWriteback、dataInvalidSqIdx/addrInvalidSqIdx、tlbId、tlbFull、rr 标志）及 Scala cause 清零义务；当前 DUT 端口无这些字段。
    expected: |-
      无法从已导出端口观察；不得按现有端口缩小需求或声称这些字段正确/清零。
    oracle: |-
      LoadUnitS3/NewLoadUnit.scala:1513-1515 与 LoadUnitS3.sv 端口清单（OBS-08，open/inferred）；无独立 owner/S0 消费者合同。
    completion: |-
      缺 S0/replay 消费者字段合同与导出端口；承接方：设计 owner/replay 路径；关闭条件：确认导出子集是否充分及 cause 清零义务后补模型比较；当前只记录静态残余，不形成 PASS。
    status: deferred
    reason: fastReplay 导出字段缺失（OBS-08）与 cause 清零不可观察；待 owner/S0 合同确认。
  - id: S3-REVOKE-ENCODE
    requirement: R-REVOKE-001
    stimulus: |-
      上游 S2 驱动合法 pipeIn 输入（含 s3Exception 由异常位/dcache fault 生成、pipeIn.causeOrR、troubleMaker/dcacheReplay 生成 eccReplay）；S4 驱动 io_unalignConcat_valid=0/1、hasException=0/1、causeOrR=0/1；覆盖 io_pipeIn_valid=0/1，重点成对样本使 s3Revoke 与 s4HeadRevoke 各为 0/1 的四种组合；输入在 posedge clock 前稳定。
    expected: |-
      s3Revoke = s3Exception | causeOrR（causeOrR = pipeIn.causeOrR | eccReplay）；s4HeadRevoke = concat.hasException | concat.causeOrR（内部定义不另受 concat_valid 门控）；io_revokeLastCycle = s3Revoke | (concat_valid & s4HeadRevoke)；io_revokeLastLastCycle = concat_valid & ~s4HeadRevoke & s3Revoke；两输出互斥（合法组合不同时为 1）；pipeIn_valid=0 时若输入组合使条件成立仍按公式置位（inferred，owner 待确认）；concat_valid=0 时输出退化为 s3Revoke 与 0。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-REVOKE-001、#R-FAULT-001（design__load-s3.md §5 与 RTL:462-474,531-536 推断，inferred）；适用两个已导出 revoke 输出；pipeIn_valid 门控边界与 causeOrR 含 eccReplay 待 owner 确认，当前按推断公式记录。
    completion: |-
      每个输入拍组合稳定窗口采样 io_revokeLastCycle 与 io_revokeLastLastCycle，逐组合对照独立布尔公式；确认互斥、concat_valid 门控、s3/s4 侧独立与 pipeIn_valid=0 行为，覆盖全部四种组合，事务结清且无额外 valid 依赖。
    status: active
  - id: S3-ROLLBACK-TRIGGER
    requirement: R-ROLLBACK-001
    stimulus: |-
      上游 S2 驱动合法 io_pipeIn_valid=0/1、matchInvalid=0/1、head 异常（s3Exception=0/1）；外部代理驱动 io_rarNukeQueryResp_valid/bits_nuke 与 io_csrCtrl_ldldVioCheckEnable；S4 驱动 io_unalignConcat_valid、io_unalignConcat_bits_matchInvalid、io_unalignConcat_bits_shouldRarViolation、hasException；覆盖 cancel_T=0/1；分组使 s3Exception=1 时 s3RarViolation/s3MatchInvalid 被屏蔽而 concat 侧仍可触发，及无反例对照。
    expected: |-
      s3RarViolation = rarNukeQueryResp_valid & rarNukeQueryResp_bits_nuke & csrCtrl_ldldVioCheckEnable & ~s3Exception；s3MatchInvalid = pipeIn.matchInvalid & ~s3Exception；matchInvalid = s3MatchInvalid | (concat_valid & concat.matchInvalid)；io_rollback_valid = pipeIn_valid & (s3RarViolation | (concat_valid & concat.shouldRarViolation) | matchInvalid) & ~cancel_T；io_rollback_bits_level = matchInvalid（含 concat 侧）；s3Exception 不屏蔽 concat 侧 shouldRarViolation/matchInvalid；cancel_T=1 抑制 rollback_valid；payload 的 ftqIdx_flag/value、ftqOffset、isRVC、robIdx_flag/value/isFormer 来自 head(pipeIn)。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-ROLLBACK-001、#R-CONCAT-001（design__load-s3.md §6 与 RTL:537-542,1008 推断，inferred）；适用 rollback_valid 条件、s3 屏蔽边界、level 与已导出 payload；RedirectLevel 枚举编码（OBS-03）与 satpFlush/debug 字段（OBS-11）open。
    completion: |-
      每个输入拍组合稳定窗口采样 io_rollback_valid 与全部已导出 bits（ftqIdx/ftqOffset/isRVC/level/robIdx）；逐条件对照并确认 s3Exception 屏蔽仅限 s3 侧、concat 侧独立、cancel_T 抑制、level=matchInvalid，输入事务结清且无额外 rollback。
    status: active
  - id: S3-ROLLBACK-LEVEL-PAYLOAD
    requirement: R-ROLLBACK-001
    stimulus: |-
      上游 S2 驱动合法 rollback 有效拍（由 s3RarViolation、concat.shouldRarViolation 或 matchInvalid 触发），使 matchInvalid=0 与 matchInvalid=1 两种情形各出现，并为 head 的 ftqPtr_flag/value、ftqOffset、isRVC、robIdx_flag/value/isFormer 及 concat 对应字段设置不同值；覆盖 pipeIn_valid=1 且 cancel_T=0。
    expected: |-
      io_rollback_bits_level = matchInvalid：仅 concat matchInvalid 触发时 level=1，否则（含仅 RAR violation 触发）level=0；payload 全部取 head(pipeIn) 的 ftqPtr_flag/value、ftqOffset、isRVC、robIdx_flag/value/isFormer，不随 concat 字段改变；无效拍 io_rollback_valid=0 且 bits 不作为已接受事务。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-ROLLBACK-001（design__load-s3.md §6 与 RTL:1008-1019 推断，inferred）；适用已导出 rollback payload 与 level=matchInvalid 映射；RedirectLevel 真实枚举（OBS-03）不独立确认。
    completion: |-
      在 rollback_valid=1 拍组合稳定窗口采样全部已导出 rollback bits 与 level，按 head 输入历史与 matchInvalid 条件逐字段比较；确认 level 两值与 payload 透传，无效拍无伪响应，事务结清。
    status: active
  - id: S3-EXCINFO-VALID
    requirement: R-EXCINFO-001
    stimulus: |-
      上游 S2 驱动合法 io_pipeIn_valid=1，覆盖使 ldoutValid=1/0 的 shouldWriteback/dcacheFault/eccReplay/vecWen/cancel_T 组合；遍历 uncacheReplay×ncReplay 四组合（特别 uncacheReplay=1,ncReplay=0 即 MMIO replay）与 pmp_mmio=0/1；S4 驱动 concat 与 head 异常向量以区分合并来源；其余合法输入。
    expected: |-
      io_exceptionInfo_valid = ldoutValid & ~(uncacheReplay & ~ncReplay)：仅当 ldoutValid=1 且非 MMIO replay（非 uncacheReplay=1&ncReplay=0）时为 1；ldoutValid=0（含 vecWen=1、cancel_T=1、无写回武装）时为 0；MMIO replay 即便 ldoutValid=1 也必须 io_exceptionInfo_valid=0；NCIO/普通 uncache 与普通 load 的 ldout 拍为 1；无效拍不消费 exceptionInfo bits。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-EXCINFO-001、#R-WB-001（design__load-s3.md §7 与 RTL:828-853 等推断，inferred）；适用 exceptionInfo_valid 条件与 MMIO replay 排除；未导出常量字段（OBS-10）open。
    completion: |-
      组合稳定窗口采样 io_exceptionInfo_valid 与 ldout/vldout valid、相关字段；逐组合对照确定 MMIO replay 排除与 ldoutValid 条件，确认无效拍无伪 valid，事务结清。
    status: active
  - id: S3-EXCINFO-FIELDS
    requirement: R-EXCINFO-001
    stimulus: |-
      上游 S2 驱动合法 ldoutValid=1 拍（非 MMIO replay），head 与 concat 的 exceptionVec、fullva/gpaddr/isForVSnonLeafPTE、tlbException_vaNeedExt、tlbException_isHyper、robIdx 取不同可区分值；S4 覆盖 io_unalignConcat_valid=0/1 × hasException=0/1，特别 hasException=1 且 tail isHyper/vaNeedExt 与 head 不同；取消/非写回拍作无效对照。
    expected: |-
      io_exceptionInfo_bits_robIdx_flag/value/isFormer = pipeIn.robIdx_*；exceptionVec_* 取合并后的异常向量（concat_valid&hasException 时取 tail 值）；io_exceptionInfo_bits_vaddr[63:0] = exceptionFullva（合并后 fullva）；io_exceptionInfo_bits_gpaddr[63:0] = exceptionGpaddr；io_exceptionInfo_bits_isForVSnonLeafPTE = exceptionIsForVSnonLeafPTE；vaNeedExt = (unalignConcat_valid & hasException) ? concat.tlbException_vaNeedExt : pipeIn.tlbException_vaNeedExt；isHyper = pipeIn.tlbException_isHyper（head，不随 concat 替换）；无效拍不消费 bits。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-EXCINFO-001、#R-CONCAT-001（design__load-s3.md §7/§10 与 RTL:828-... 推断，inferred）；适用已导出 exceptionInfo 字段；uopIdx/vl/vstart 缺失（OBS-10）open。
    completion: |-
      在 ldoutValid=1 拍组合稳定窗口采样 io_exceptionInfo_bits_* 全部已导出字段，按合并来源与 head/tail 条件逐字段比较；确认 vaNeedExt 两条件与 isHyper 始终 head 可区分，无效拍无伪响应，事务结清。
    status: active
  - id: S3-FAULT-DCACHE
    requirement: R-FAULT-001
    stimulus: |-
      上游 S2 驱动合法 io_pipeIn_valid=1，覆盖 uop_exceptionVec_5/19 初始 0/1、shouldWakeup=0/1、shouldWriteback=0/1；CSR 驱动 csrCtrl_cacheErrorEnable=0/1；DCache 代理驱动 troubleMaker=0/1、dcacheDenied/Corrupt/Error=0/1 的关键组合，含 denied 与 corrupt 同拍、已有异常时再 fault；同时覆盖 cancel_T 与写回路径；无 eccReplay 对照单独标注。
    expected: |-
      _dcacheCorrupt_T = csrCtrl_cacheErrorEnable & pipeIn.troubleMaker；dcacheDenied = _dcacheCorrupt_T & dcacheDenied_i；dcacheCorrupt = _dcacheCorrupt_T & (dcacheCorrupt_i | dcacheError_i)；dcacheFault = dcacheDenied | dcacheCorrupt；s3ExceptionVec_5 = pipeIn.exceptionVec_5 | dcacheDenied；s3ExceptionVec_19 = (pipeIn.exceptionVec_19 | dcacheCorrupt) & ~dcacheDenied（denied 优先于 corrupt）；s3Exception 为 10 个异常位与修正 5/19 的 OR（本场景不判 trigger==1 冲突）；s3ShouldWakeup = shouldWakeup & ~dcacheFault & ~eccReplay；s3ShouldWriteback = (shouldWriteback | dcacheFault) & ~eccReplay；ldout/vldout 的 exceptionVec_5/19 按合并规则输出；pipeOut 寄存 s3ExceptionVec_5/19 修正值。无 cacheErrorEnable/troubleMaker 时 denied/corrupt 不置异常位。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-FAULT-001、#R-WB-001（design__load-s3.md §3/§5 与 RTL:454-530 推断，inferred）；适用 dcache fault 生成、denied 优先级与 wakeup/writeback/exception 门控；资料 trigger==1 冲突不在本场景判定（见 S3-FAULT-TRIGGER-CONFLICT），fault 合同待 owner 确认。
    completion: |-
      每个输入拍组合稳定窗口采样 exceptionVec_5/19、pipeOut 相关修正字段、wakeup/writeback 相关输出与 ldout/vldout valid；下一 posedge clock 后核对 pipeOut 修正值；确认 denied/corrupt 优先级、cacheErrorEnable/troubleMaker 门控、wakeup 屏蔽与 writeback 强制，事务结清。
    status: active
  - id: S3-FAULT-ECC
    requirement: R-FAULT-001
    stimulus: |-
      上游 S2 驱动合法 io_pipeIn_valid=1、troubleMaker=0/1；DCache 代理驱动 io_dcacheReplay=0/1；同时构造 s3Exception=0/1（含 uop_exceptionVec_5/19 与 fault）及 S4 concat_valid&hasException=0/1 以覆盖 eccReplay 的 exception 门控；shouldWakeup/shouldWriteback/shouldFastReplay 与 cause_5/causeOrR 取 0/1，观察 LQ/fastReplay/revoke/wakeup/writeback 门控。
    expected: |-
      eccReplay = pipeIn.troubleMaker & io_dcacheReplay & ~exception，~exception = ~(s3Exception | (concat_valid & concat.hasException))；eccReplay=1 时 cause_5 = pipeIn.cause_5 | eccReplay、causeOrR = pipeIn.causeOrR | eccReplay；s3ShouldWakeup=0、s3ShouldWriteback=0、LQ 写与 fastReplay 被屏蔽（按 R-LQ-001/R-REPLAY-001 的 ~eccReplay 项）；s3Revoke/revokeLastCycle 置位；pipeOut 寄存修正 cause_5/causeOrR 等字段。hasException=1 时即便 troubleMaker&dcacheReplay 也不得产生 eccReplay；eccReplay=0 时上述信号不被注入。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-FAULT-001、#R-LQ-001、#R-REPLAY-001、#R-REVOKE-001（design__load-s3.md §5 与 RTL:499-512,568,846-853,951-953 推断，inferred）；适用 eccReplay 条件、cause 注入与门控；资料未列该细化门控与 dcacheReplay 合法时序待 owner 确认。
    completion: |-
      每个输入拍组合稳定窗口采样 cause_5/causeOrR、rep_info_cause_5、revokeLastCycle、lqWrite_valid、fastReplay_valid、wakeup/writeback 相关字段；下一 posedge clock 后采样 pipeOut 修正字段；确认 eccReplay 的 ~exception 门控（含 concat head exception）与各屏蔽副作用，事务结清。
    status: active
  - id: S3-FAULT-TRIGGER-CONFLICT
    requirement: R-FAULT-001
    stimulus: |-
      计划对同一合法输入（uop_trigger=1 且其余异常位为 0、无 dcache fault）分别按资料与 RTL 两侧候选预期观察 s3Exception 及下游 exceptionVec/cause/pipeOut 字段；当前仅记录冲突，不生成裁决性 PASS 激励。
    expected: |-
      资料 design__load-s3.md §3 line 38 写 s3Exception 含 (trigger == 1) 项；RTL LoadUnitS3.sv:454-464,528-530 与 Scala:1455-1456,1493-1496 仅对 10 个异常位取或并叠 dcache fault，不含 trigger==1。两侧预期并列，owner 确认前不得判 PASS/FAIL。
    oracle: |-
      design__load-s3.md §3 line 38 与 RTL/Scala 侧证据冲突（design/LoadUnitS3.md §5 第 1 项，open）；无独立 owner 裁决，不构成单一 oracle。
    completion: |-
      缺设计 owner 对 trigger==1 是否计入 s3Exception 的签核；承接方：设计 owner；关闭条件：取得确认后选择一侧并补定向比较及回归；影响 s3Exception、exceptionVec/cause/pipeOut 相关场景的 PASS 声明。
    status: deferred
    reason: 资料与 RTL 对 s3Exception 的 trigger==1 项冲突未确认（§5 第1项）；当前并列记录、不形成 PASS。
  - id: S3-REG-VALID
    requirement: R-REG-001
    stimulus: |-
      连续多拍驱动 io_pipeIn_valid=1/0，配合 io_redirect_* 使 kill=0/1、unalignHead/unalignTailValid 使 cancel_T=0/1，并在中途施加 reset 高有效异步脉冲；复位后空拍再驱动首拍合法 pipeIn；所有输入在 posedge clock 前稳定。覆盖首次 pipeIn_valid 前空拍。
    expected: |-
      reset=1 时 io_pipeOut_valid 异步清 0；reset=0 时每个 posedge clock 后 io_pipeOut_valid = ~(kill | ~cancel_T) & pipeIn_valid；pipeIn_valid=1 而 kill=1 或 cancel_T=0 时 pipeOut_valid=0；连续空拍保持 0；pipeOutBits 首次 pipeIn_valid=1 前不比较，之后按 S3-REG-BITS 更新/保持；无额外 valid 脉冲。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-REG-001、#R-DOMAIN-001（design__load-s3.md §2/§9 与 RTL:637-642 推断，inferred）；适用 pipeOut_valid 时序与复位；pipeOutBits 无复位值（OBS-14）open。
    completion: |-
      每个 posedge clock 后与 reset 沿后采样 io_pipeOut_valid；核对连续拍序列、kill/cancel 抑制、空拍保持与异步复位；首拍前不比较 bits；序列结束后无残留事务。
    status: active
  - id: S3-REG-BITS
    requirement: R-REG-001
    stimulus: |-
      连续多拍在 posedge clock 前驱动合法 io_pipeIn_valid=1/0、kill=0/1、cancel_T=0/1，并改变 s3 修正字段相关输入（uop_exceptionVec_5/19、cause_5、causeOrR、shouldWakeup、matchInvalid、s3Exception、s3ShouldWriteback、s3RarViolation）及 concat/tail 字段；随后空拍并施加 reset。
    expected: |-
      pipeOutBits 无复位分支；每个 pipeIn_valid=1 的 posedge clock 后更新为 head(pipeIn) 字段与 s3 修正字段（exceptionVec_23/21/s3ExceptionVec_19/15/13/7/6/s3ExceptionVec_5/4/3、uop_trigger 原始 pipeIn 值、cause_0..6（cause_5 修正）/8..11、causeOrR 修正、shouldWakeup=s3ShouldWakeup、hasException=s3Exception、matchInvalid=s3MatchInvalid、headAlwaysWriteback=s3Exception|s3MatchInvalid、writebackDependOnTail=s3ShouldWriteback&~s3Exception&~s3MatchInvalid、shouldRarViolation=s3RarViolation 等已导出字段），即使 kill=1 或 cancel_T=0 也更新；pipeIn_valid=0 空拍保持旧 bits；不混入 concat/tail 字段；reset 不清 pipeOutBits（首拍前或复位后无有效捕获前不比较未初始化值）。
    oracle: |-
      ut_project/docs/spec/design/LoadUnitS3.md#R-REG-001、#R-CONCAT-001（design__load-s3.md §9 与 RTL:643-690 推断，inferred）；适用已导出 pipeOut bits 字段与更新/保持条件；缺失字段（OBS-09）与无复位值（OBS-14）open。
    completion: |-
      每个 posedge clock 后采样全部已导出 io_pipeOut_bits_* 与 io_pipeOut_valid，和 head 输入历史寄存模型逐字段比较；确认 kill/cancel 拍仍更新、空拍保持、reset 不清 bits（只判可观察范围）、tail 字段不混入；序列结束无额外捕获。
    status: active
  - id: S3-SPECIAL-CONFLICT
    requirement: R-SPECIAL-001
    stimulus: |-
      计划在合法 LQ 写拍构造 useS4HeadReplay（concat.valid & concat.causeOrR）为 0/1 与 head/tail specialModeReplay 取不同值，并覆盖资料所述 cause3/cause5/cause6 组合，观察 io_lqWrite_bits_specialModeRequest；当前无独立判据，不形成 PASS。
    expected: |-
      两侧并列：资料 design__load-s3.md §4 line 83 写 specialModeEligible = concat.valid & (cause3|cause5|cause6)；RTL:898-901 与 Scala:1621 输出 specialModeRequest = useS4HeadReplay ? concat.specialModeReplay : head.specialModeReplay；字段名、来源与条件均不一致，owner 确认前不得选边。
    oracle: |-
      design__load-s3.md §4 line 83 与 RTL/Scala 侧证据冲突（design/LoadUnitS3.md §5 第5项，R-SPECIAL-001 basis=open）；无独立 owner 合同，不构成 oracle。
    completion: |-
      缺设计 owner 对 specialModeRequest/specialModeEligible 字段语义、来源与条件的确认；承接方：设计 owner；关闭条件：取得签核后按确认公式补字段比较；影响 lqWrite specialModeRequest 字段与 C-SPECIAL 检查点。
    status: deferred
    reason: 资料 specialModeEligible 与 RTL specialModeRequest 字段/来源/条件冲突（§5 第5项），缺独立判据，owner 确认前不形成 PASS。
  - id: S3-OBS-STATIC
    requirement: R-OBS-001
    stimulus: |-
      静态对照 LoadUnitS3/NewLoadUnit.scala 写者/读者位置与 LoadUnitS3.sv:46-430 实际导出端口；逐项核对 OBS-01..OBS-15 的缺失字段、位宽裁剪、断言/XSError 移除与编码映射；不运行 DUT 端口事务。
    expected: |-
      记录每项缺失字段/裁剪/断言/编码映射的当前端口与源码写者证据；不得按现有端口缩小需求，不得把静态记录当作动态 PASS；关闭每项需 owner/消费者合同或独立证据。
    oracle: |-
      LoadUnitS3/NewLoadUnit.scala:1304-1880 与 LoadUnitS3/LoadUnitS3.sv:46-430（静态核对，basis=open；design/LoadUnitS3.md §4 OBS-01..OBS-15）；仅静态，不产生动态 oracle。
    completion: |-
      对照 design 规格 §4 与 §9 复核 OBS-01..OBS-15 每项状态与承接方；缺消费者合同/owner 确认的项保持 open；不形成动态 PASS，不因本场景处置而删除相关需求。
    status: out-of-domain
    reason: 静态端口/源码对照不属于 DUT 硬件事务仿真（无动态观察端口），由设计规格 OBS-01..OBS-15 与设计 owner/消费者承接。
```
