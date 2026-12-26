
# LoadUnitS3 设计规格

## 1. 本次 DUT、参数与版本

- DUT / RTL top：`LoadUnitS3`（`LoadUnitS3/LoadUnitS3.sv` 的 module LoadUnitS3，无 module 参数；生成器标记 CIRCT firtool-1.162.0-param）。
- RTL 与文件清单：`LoadUnitS3/filelist.f` 只列 `LoadUnitS3.sv`；`LoadUnitS3/LoadUnitS3.sv` SHA-256 = `6bd9a3189607c8bc98cc3d45f4f2535299a6da8e11040db0a3e036ab5c18d00b`，`LoadUnitS3/NewLoadUnit.scala` SHA-256 = `02e6616754d9c8a414fcb56357c8f9d77e2ffa3f9f9432a2af38c4fae5e1bf05`；与 `ut_project/results/input_inventory.json` 记录一致。
- 端口规模：`LoadUnitS3.sv` 声明 383 个端口（147 input、236 output），全部端口均被模块引用，无悬空未用端口。
- Chisel 源位置：`LoadUnitS3/NewLoadUnit.scala` 的 `class LoadUnitS3` 定义在 :1304（`design__README.md` 与 `design__load-s3.md` 写 :1291，为 S2 结束附近偏移，存在版本行号差异，以当前源码 :1304 为准）。
- 工程入口：project `ut_project`，testbench `loadunits3`，environment `env/__init__.py`，tests `tests`，design_spec `docs/spec/design/LoadUnitS3.md`，verification_spec `docs/spec/verification/LoadUnitS3.md`，`document_mode=derive`，`documents={}`。
- 资料状态：启动时提供 `LoadUnitS3/design__load-s3.md`（S3 合同摘要，自述“验证侧整理，依据生成 RTL 和固定源码，未声明设计 owner 批准”）、`LoadUnitS3/design__README.md`（自述无设计 owner 逐项签核）、`LoadUnitS3/verification__README.md`（历史索引，历史结论绑定旧基线）以及 RTL/Chisel 源码。没有任何设计 owner 签核的独立规格或本次配置的文档，因此本规格全部行为要求保持 `inferred` 或 `open`，不写 `confirmed`；后续取得独立依据前不能把推断当 oracle。

## 2. 时钟、复位、接口形状与上下游责任

- 时钟：单时钟 `clock`，所有寄存器仅由 `posedge clock` 触发；DUT 其余逻辑为纯组合逻辑，无内部状态机、无多拍延迟流水。
- 复位：`reset` 为高有效异步复位，但仅复位 `pipeOutValid`（`LoadUnitS3.sv:637-642`，`always @(posedge clock or posedge reset)` 中 `if (reset) pipeOutValid <= 1'h0`）。`pipeOutBits` 在独立的 `always @(posedge clock)` 块内更新，**没有复位分支**（`:643-690`）；首次 `io_pipeIn_valid=1` 的时钟沿之前其值不确定（若定义 `RANDOMIZE_REG_INIT`，`:691-756` 会随机初始化，但这是仿真选项不是接口合同）。复位期间若 `pipeIn_valid=1`，`pipeOutBits` 仍会随 `posedge clock` 更新；复位只保证 `io_pipeOut_valid=0`。合法场景不得依赖首次 `pipeIn_valid` 前的 `pipeOutBits` 值。
- 提取后的握手形状（对照 `LoadUnitS3.sv:46-430` 与 `NewLoadUnit.scala:1308-1375`）：
  - `pipeIn`：只有 `io_pipeIn_valid` 输入与 `io_pipeIn_bits_*` 载荷，**没有 `io_pipeIn_ready` 输出**；Scala 的 `pipeIn.fire` 在生成 RTL 中简化为 `io_pipeIn_valid`。
  - `pipeOut`：只有 `io_pipeOut_valid` 输出与 `io_pipeOut_bits_*` 载荷，**没有 `io_pipeOut_ready` 输入**；下一拍 `pipeOutValid = ~(kill | ~cancel_T) & pipeIn_valid`。
  - `lqWrite`：只有 `io_lqWrite_valid` 输出与 `io_lqWrite_bits_*`，**没有 `io_lqWrite_ready` 输入**；Scala 的 `lqWrite.fire` 相关反压语义不在本提取接口中。
  - `fastReplay`：有 `io_fastReplay_valid` 输出与 `io_fastReplay_ready` 输入，是本 DUT 唯一保留的 valid/ready 事务对；其载荷只导出 `io_fastReplay_bits_*` 子集。
  - 其余事务输出（`ldout_toRob`、`ldout_toIntRf`、`ldout_toFpRf`、`vldout_toRob`、`vldout_toVecRf`、`vldout_toV0Rf`、`vldS3WakeUp`、`revokeLastCycle`、`revokeLastLastCycle`、`rollback`、`exceptionInfo`、`cancel`）均为单向 valid/wen 或纯组合信号，无 ready 握手。
  - 输入侧：`io_redirect_valid/bits`、`io_unalignConcat_valid/bits`、`io_rarNukeQueryResp_valid/bits` 为 valid+payload 输入（无 ready 输出）；`io_unalignTailValid`、`io_dcacheError/Denied/Corrupt/Replay`、`io_csrCtrl_*` 为裸控制输入；`io_pipeIn_bits_accessType_pftType/pftCoh` 仅透传到 fastReplay，不参与 S3 控制判断。
- 输入分组与位宽（`LoadUnitS3.sv:46-429`）：`clock`(1)、`reset`(1)；`pipeIn`：valid(1)、entrance[7:0]、accessType_instrType[2:0]、pftType[1:0]、pftCoh(1)、uop_exceptionVec 10 位（23/21/19/15/13/7/6/5/4/3）、uop_trigger[3:0]、uop_isRVC(1)、ftqPtr_flag(1)/value[5:0]、ftqOffset[4:0]、fuOpType[11:0]、rfWen/fpWen/vecWen/v0Wen(1 each)、pdest[7:0]、robIdx_flag(1)/value[7:0]/isFormer(1)、storeSetHit(1)、waitSqIdx_first_flag/second_flag(1)/value[5:0]、loadWaitBit(1)/loadWaitStrict(1)、lqIdx_flag(1)/value[6:0]、sqIdx_first_flag/second_flag(1)/value[5:0]、vaddr[49:0]、fullva[63:0]、size[2:0]、mask[15:0]、paddr[47:0]、unalignHead(1)、tlbException_vaNeedExt(1)/isHyper(1)、gpaddr[63:0]、isForVSnonLeafPTE(1)、pmp_mmio(1)、nc(1)、mmio(1)、mshrId[3:0]、replayQueueIdx[5:0]、cause 11 位（0..6,8..11）、specialModeReplay(1)、handledByMSHR(1)、dataInvalidSqIdx/addrInvalidSqIdx（各 first_flag/second_flag/value[5:0]）、tlbId[3:0]、tlbFull(1)、uncacheReplay(1)/ncReplay(1)、shouldFastReplay(1)/causeOrR(1)/troubleMaker(1)/rrBankConflictFastReplay(1)/rrBankConflictFastReplayGrant(1)、matchInvalid(1)/shouldWakeup(1)/shouldWriteback(1)；`redirect`：valid(1)、level(1)、robIdx_flag(1)/value[7:0]/isFormer(1)；`unalignTailValid`(1)；dcacheError/Denied/Corrupt/Replay(1 each)；`unalignConcat`：valid(1)、entrance[7:0]、uop_exceptionVec 10 位、uop_trigger[3:0]、vaddr[49:0]、fullva[63:0]、mask[15:0]、paddr[47:0]、tlbException_vaNeedExt(1)、gpaddr[63:0]、isForVSnonLeafPTE(1)、mshrId[3:0]、replayQueueIdx[5:0]、cause 11 位、specialModeReplay(1)、handledByMSHR(1)、tlbId[3:0]、tlbFull(1)、causeOrR(1)、matchInvalid(1)、shouldWakeup(1)、hasException(1)、headAlwaysWriteback(1)、writebackDependOnTail(1)、shouldRarViolation(1)；`fastReplay_ready`(1)；`rarNukeQueryResp`：valid(1)/bits_nuke(1)；`csrCtrl`：ldldVioCheckEnable(1)/cacheErrorEnable(1)。注意 `unalignConcat` 输入不含 accessType/size/uop.robIdx/lqIdx/tlbException.isHyper/pmp/nc/mmio/troubleMaker/rr 标志等字段（见 OBS-13）。
- 输出分组与位宽（`LoadUnitS3.sv:135-429`）：`pipeOut`：valid(1)、entrance[7:0]、uop_exceptionVec 10 位、uop_trigger[3:0]、vaddr[49:0]、fullva[63:0]、mask[15:0]、paddr[47:0]、tlbException_vaNeedExt(1)、gpaddr[63:0]、isForVSnonLeafPTE(1)、mshrId[3:0]、replayQueueIdx[5:0]、cause 11 位（0..6,8..11）、specialModeReplay(1)、handledByMSHR(1)、tlbId[3:0]、tlbFull(1)、causeOrR(1)、matchInvalid(1)、shouldWakeup(1)、hasException(1)、headAlwaysWriteback(1)、writebackDependOnTail(1)、shouldRarViolation(1)；`vldS3WakeUp`：wen(1)、pdest[6:0]；`ldout_toRob`：valid(1)、robIdx_flag(1)/value[7:0]/isFormer(1)、exceptionVec 10 位、trigger[3:0]、debugInfo_isMMIO(1)/isNCIO(1)；`ldout_toIntRf`：valid(1)、bits_pdest[7:0]；`ldout_toFpRf`：valid(1)、bits_pdest[7:0]；`vldout_toRob`：valid(1)、robIdx_flag(1)/value[7:0]/isFormer(1)、exceptionVec 10 位、trigger[3:0]；`vldout_pdest`[7:0]；`vldout_toVecRf_valid`(1)、`vldout_toV0Rf_valid`(1)；`lqWrite`：valid(1) 与 bits 字段（exceptionVec 10 位、uop 字段、vaddr/fullva/paddr/gpaddr/mask/nc/mmio/memBackTypeMM/isHyper/isForVSnonLeafPTE/specialModeRequest/isvec/alignedType/isLoadReplay/handledByMSHR/schedIndex/updateAddrValid、rep_info_*）；`fastReplay`：valid(1) 与 bits 子集（entrance、accessType、uop_exceptionVec 5 位、uop 字段、vaddr/fullva/size/mask/paddr/mshrId/replayQueueIdx/uncacheReplay/ncReplay）；`revokeLastCycle`(1)、`revokeLastLastCycle`(1)；`rollback`：valid(1)、ftqIdx_flag(1)/value[5:0]、ftqOffset[4:0]、isRVC(1)、level(1)、robIdx_flag(1)/value[7:0]/isFormer(1)；`exceptionInfo`：valid(1)、robIdx_flag(1)/value[7:0]/isFormer(1)、exceptionVec 10 位、vaddr[63:0]、vaNeedExt(1)、isHyper(1)、gpaddr[63:0]、isForVSnonLeafPTE(1)；`cancel`(1)。
- 恒 0 位：`io_lqWrite_bits_rep_info_cause_7` 与 `io_lqWrite_bits_rep_info_cause_12` 由 `lqWriteCauseOH_enc` 的第 7/12 位直接导出，结构上恒 0（`LoadUnitS3.sv:555-590,940-945`）；其余输出无常量绑定。
- 上下游责任：上游 S2 提供 pipeIn 事务及 shouldWakeup/shouldWriteback/cause/shouldFastReplay/rr 标志；S4 提供 unalignConcat head 与 unalignTailValid；前端提供 redirect；DCache/ECC 外部代理提供 dcache* 与 rarNukeQueryResp；CSR 提供 csrCtrl；下游 ROB/RF/LQ/replay queue/前端回滚/异常处理承接本 DUT 输出。上述外部 producer 编码、合法域、时序与消费者合同不在本 DUT 证明范围内。

## 3. 责任边界与行为清单

本 DUT 是 load 流水 S3 提交级：消费 S2 处理结果（`pipeIn`）、S4 的 unaligned head（`unalignConcat`）、redirect、DCache 响应、RAR 查询响应和 CSR 控制；输出 ROB/向量写回、RF 唤醒写使能、LQ 写、fastReplay、两级 revoke、rollback、exceptionInfo、pipeOut 寄存器及 cancel。上游 S2/S4/LRQ/前端与下游 ROB/LQ/RF/异常处理/回滚逻辑不在本 DUT 责任内，不由本 DUT 证明。

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| G-DOMAIN | 端口表、Scala 断言与时钟/复位结构；本层检查合法输入前提、复位与提取后 valid-only 握手形状 | R-DOMAIN-001 | 上游 producer 编码、合法域、可达性与提取接口合同未确认 |
| G-KILL | design__load-s3.md §2；本层按当前拍 redirect kill 并抑制 pipeOut/fastReplay | R-KILL-001 | 前端 redirect 生成与 RobPtr.needFlush 精确定义未确认 |
| G-CANCEL | design__load-s3.md §2；本层取消 head 写回并门控 pipeOut | R-CANCEL-001 | S4 合并 beat 消费者不在本 DUT；isScalar 编码未确认 |
| G-CONCAT | design__load-s3.md §2；本层按 tail 异常/causeOrR 替换字段 | R-CONCAT-001 | tail 载荷与 head/tail 身份由 S4 上游提供 |
| G-WB | design__load-s3.md §3；本层决定写回武装与 ldout/vldout 分流 | R-WB-001 | ROB/后端接收不在本 DUT |
| G-RFW | design__load-s3.md §3/§8；本层产生四条 RF 写使能 | R-RFW-001 | RF 与发射队列不在本 DUT |
| G-LQ | design__load-s3.md §4；本层产生 LQ 写使能与字段 | R-LQ-001, R-LQ-002 | LQ 存储与消费者不在本 DUT；缺失 LQ 字段见 OBS-07 |
| G-REPLAY | design__load-s3.md §5；本层产生 fastReplay 与 RR 许可 | R-REPLAY-001 | replay 目标队列与仲裁器不在本 DUT；载荷缺失见 OBS-08 |
| G-REVOKE | design__load-s3.md §5；本层产生两级 revoke | R-REVOKE-001 | replay queue 的撤销动作由消费者承接 |
| G-ROLLBACK | design__load-s3.md §6；本层产生 rollback 与 level | R-ROLLBACK-001 | 前端回滚执行不在本 DUT；level 编码见 OBS-03 |
| G-EXCINFO | design__load-s3.md §7；本层输出标量非 MMIO 异常信息 | R-EXCINFO-001 | 异常处理与 CSR 不在本 DUT |
| G-FAULT | RTL/Scala；本层处理 DCache fault 与 ECC replay 门控 | R-FAULT-001 | 资料合同未列；DCache/ECC 响应由外部代理提供 |
| G-REG | design__load-s3.md §9；本层寄存 pipeOut 与空拍保持 | R-REG-001 | 下游 S4 采样不在本 DUT；pipeOutBits 无复位 |
| G-SPECIAL | 资料与 RTL 冲突；specialModeRequest 字段来源待确认 | R-SPECIAL-001 | 设计 owner 确认前不形成 PASS |
| G-OBS | Scala 写者/读者与 RTL 导出端口三向核对；本层记录缺字段、位宽裁剪与断言移除 | R-OBS-001 | 缺失字段与位宽裁剪的消费者合同/导出需求待 owner 与上层确认 |

## 3.1 独立承诺拆分与禁止副作用

以下为 3.2 功能点定义：把每条 requirement 拆成可独立判定的承诺、合法前提与禁止副作用。所有条目依据当前资料/RTL 推断（inferred）或待确认（open），不因本表存在而变为 confirmed。

| 要求 ID | 独立可判定承诺 | 合法前提 | 禁止副作用/失败判据 | 时序与观察点 |
|---|---|---|---|---|
| R-DOMAIN-001 | 复位异步清 pipeOutValid=0；pipeOutBits 无复位且首拍前不比较；提取接口仅 fastReplay 有 ready，其余事务只以 valid 表达 | reset 已释放；输入在公开位宽内且身份/许可前提成立 | 复位误清 pipeOutBits、依赖未初始化 pipeOutBits、假定不存在的反压端口 | 复位沿与时钟上升沿；pipeOutValid/bits、各 valid 输出 |
| R-KILL-001 | 当前拍 redirect 命中时 kill 抑制下一拍 pipeOutValid 与当前拍 fastReplay_valid | redirect_valid=1；robIdx 字段有效 | 误抑制当前拍 ldout/vldout/lqWrite/RF/rollback；或未抑制 pipeOut/fastReplay | 组合与下一拍寄存；pipeOutValid、fastReplay_valid、同拍写回输出 |
| R-CANCEL-001 | cancel_T=unalignHead&unalignTailValid 抑制写回类 valid 与 updateAddrValid；cancel 公式；pipeOutValid 仅在 cancel_T 且 ~kill 时为 1 | pipeIn_valid=1；unalign/编码按定义 | cancel_T=1 时仍发起 ldout/vldout/lqWrite/RF/rollback 写回 | 当前拍组合与下一拍 pipeOutValid；io_cancel 及各 valid |
| R-CONCAT-001 | hasException 与 causeOrR 分离决定两组字段来源；pipeOut 只寄存 head 字段 | unalignConcat_valid=1；head/tail 身份一致（上游保证） | 互换 hasException 与 causeOrR、将 tail 字段混入 pipeOut | 组合输出与下一拍 pipeOutBits；ldout/vldout/lqWrite/exceptionInfo/pipeOut |
| R-WB-001 | s3ShouldWakeup/s3ShouldWriteback/shouldWakeup/shouldWriteback 公式；ldout/vldout 按 vecWen 互斥分流；异常 head 立即写回、否则依赖 tail | pipeIn_valid=1；concat 字段有效 | ldout 与 vldout 同时有效；RF 写依赖 shouldWriteback | 当前拍组合；ldout/vldout_valid、updateAddrValid、pipeOut 相关字段 |
| R-RFW-001 | 四条 RF 写 valid 由各自 wen 与 shouldWakeup/~cancel_T 门控；pdest 透传与 vldS3WakeUp_pdest 7 位裁剪 | pipeIn_valid=1；8 位 pdest 合法 | RF 写受 shouldWriteback 门控或 pdest 位宽错位 | 当前拍组合；四条 RF valid、vldS3WakeUp_wen/pdest、pdest 输出 |
| R-LQ-001 | lqWrite_valid 条件（含 ~exception/~eccReplay/~cancel_T 及被接受 fastReplay 排除）与全部已导出 LQ 字段来源 | pipeIn_valid=1；concat 身份合法；fastReplay_ready/allowRR 按许可 | 被接受 fastReplay 时仍写 LQ；字段取错 head/tail 来源 | 当前拍组合；lqWrite_valid 与 bits |
| R-LQ-002 | replay cause one-hot 优先级、bit7/12 恒 0、rep_info 的 need_rep/last_beat/mshr_id/tlb_id/tlb_full 选择 | pipeIn_valid=1；cause 输入仅 0..6,8..11 | 非 one-hot 或 bit7/12 置 1；last_beat 取错 paddr 来源 | 当前拍组合；rep_info_* 全部输出 |
| R-REPLAY-001 | allowRR 与 fastReplay_valid 条件（含 ~kill/~exception/~eccReplay/shouldFastReplay）及 head 载荷透传 | pipeIn_valid=1；grant 仅在 rrBankConflictFastReplay=1 时合法 | 无 grant/被 kill/有异常仍 fastReplay；透传 tail 字段 | 当前拍组合；fastReplay_valid/bits、lqWrite_valid |
| R-REVOKE-001 | 两级 revoke 按 s3Revoke、concat.valid 与 s4HeadRevoke 编码，输出互斥/可同时情形按公式 | pipeIn/concat 输入合法 | 漏掉 concat.valid 门控或拼错两级条件 | 当前拍组合；revokeLastCycle、revokeLastLastCycle |
| R-ROLLBACK-001 | s3RarViolation/s3MatchInvalid/matchInvalid 与 rollback_valid；level=matchInvalid；s3Exception 仅屏蔽 s3 侧 | pipeIn_valid=1；rar/csr 合法 | concat 侧被异常屏蔽或 s3 侧未屏蔽；level 编码错误 | 当前拍组合；rollback_valid 与 bits |
| R-EXCINFO-001 | exceptionInfo_valid 排除 MMIO replay；字段来源含 vaNeedExt 条件选择、isHyper 始终取 head | pipeIn_valid=1；ldoutValid=1；编码合法 | isHyper 随 concat 替换；MMIO replay 仍置 exceptionInfo_valid | 当前拍组合；exceptionInfo_valid/bits |
| R-FAULT-001 | dcacheFault/eccReplay 产生及对异常、wakeup/writeback、LQ、fastReplay、revoke 的门控；denied 优先 corrupt | pipeIn_valid=1；dcache/csr 同拍合法 | denied 与 corrupt 优先级互换；eccReplay 漏掉 concat head exception 条件 | 当前拍组合与下一拍 pipeOut 修正字段；exceptionVec_5/19、cause_5/causeOrR 等 |
| R-REG-001 | pipeOutValid 复位/更新公式；pipeOutBits 仅在 pipeIn_valid=1 时更新（含 kill/cancel 拍）、空拍保持 | 时钟/复位按端口驱动；首拍后读取 | 空拍改写 bits 或复位清 bits；kill/cancel 拍漏更新 bits | 时钟上升沿/异步复位；pipeOut_valid 与全部 bits |
| R-SPECIAL-001 | 资料 specialModeEligible 与 RTL specialModeRequest 冲突待 owner 确认 | — | 未确认前不得形成 PASS | 静态与预留观察 io_lqWrite_bits_specialModeRequest |
| R-OBS-001 | 静态记录 OBS-01..OBS-15 缺失字段、位宽裁剪、断言移除与编码映射 | 仅静态对照 | 不得按现有端口缩小需求或把静态核对当动态 PASS | 端口清单与源码写者/读者位置 |

## 4. 观察精度三向核对（规格语义 / 源码读写者 / 实际导出端口）

源码写者/读者位置：`LoadUnitS3/NewLoadUnit.scala:1304-1880`（S3 主体 :1377-1808，IO 定义 :1308-1375，pipeOut 寄存 :1734-1760）；实际端口清单位置：`LoadUnitS3/LoadUnitS3.sv:46-430`；生成 RTL 组合/寄存实现位置：`:434-1037`。源码内部信号（s3ExceptionVec、s3ShouldWakeup、s3ShouldWriteback、useS4HeadReplay、lqWriteCauseOH、_loadFromLrqAmbForwardSuccess_T_9、allowRRBankConflictFastReplay 等）不直接导出，只能由对应输出字段间接观察；Scala 中的 `assert`/`XSError` 未出现在生成 RTL 中，不能作为运行期检查。

| id | 字段/行为 | 内部语义/宽度与源码写者 | 实际观察端口 | 消费者需要/判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|
| OBS-01 | pipeIn/pipeOut/lqWrite ready 握手 | Scala `pipeIn.fire`/`pipeOut.fire`、`lqWrite.ready`（:1595,:1734-1761）；RTL 仅保留 valid | 无 io_pipeIn_ready/io_pipeOut_ready/io_lqWrite_ready；仅 io_fastReplay_ready | 提取接口事实；上游/下游反压合同未确认（留下） | owner 确认 valid-only 提取合同或补充 ready 端口 | 设计 owner / 上层环境 | 无法验证反压/stall 行为；合法输入须假定无反压 |
| OBS-02 | vldS3WakeUp.pdest 与 delay | Scala `io.vldS3WakeUp.pdest := vldout.pdest`（:1769）、`delay := delay0`（:1770）；RTL 仅导出 pdest[6:0] | io_vldS3WakeUp_pdest[6:0]=pipeIn.pdest[6:0]（:802）；无 delay 端口 | 向量发射队列唤醒可能需要完整 pdest 与 delay（留下/位宽裁剪） | owner 确认高位与 delay 是否消费者需要或导出 | 设计 owner / 向量发射队列 | 无法验证 pdest 第 7 位与 delay 字段；其余 8 位 pdest 端口可对照 |
| OBS-03 | rollback.level 编码 | Scala `rollbackLevel = Mux(matchInvalid, RedirectLevel.flush, RedirectLevel.flushAfter)`（:1541）；RTL 1 位 `io_rollback_bits_level = matchInvalid`（:1008） | io_rollback_bits_level[0] | 前端回滚需要区分 flush/flushAfter；1 位枚举编码未独立确认（留下） | owner 提供 RedirectLevel 编码及 level 语义 | 设计 owner / 前端回滚 | 只能按 level=matchInvalid 推断比较，不能证明 flush/flushAfter 极性 |
| OBS-04 | rep_info cause_7 / cause_12 恒 0 | Scala `PriorityEncoderOH(lqWriteCause)`（:1603）；RTL 13 位编码 bit7/12 恒 0（:555-590,940-945） | io_lqWrite_bits_rep_info_cause_7/12 恒 0；cause 输入端口无 7/12 | 资料称 cause7/12 不存在；结构证明 bit7/12 恒 0（留下/待 owner 确认编码全集） | owner 确认 LoadReplayCauses 不含 7/12 且 LQ 不需要该位 | 设计 owner / LQ | 不能把恒 0 解释为动态覆盖；只能做常量结构观察 |
| OBS-05 | ldout_toRob 缺失字段 | Scala 写 lqIdx(:1569)、isRVC(:1571)、debugInfo.isPerfCnt/paddr/vaddr/perfDebugInfo/debug_seqNum(:1574-1578)；RTL 未导出 | 仅导出 valid、robIdx、exceptionVec、trigger、debugInfo_isMMIO/isNCIO（:803-820） | ROB 消费者是否需要这些字段未确认（留下） | owner/ROB 合同确认字段需求或导出端口 | 设计 owner / ROB | 无法验证上述字段正确性；不得按现有端口缩小需求 |
| OBS-06 | ldout_toIntRf.isFromLoadUnit | Scala `port.bits.isFromLoadUnit := true.B`（:1559）；RTL 仅导出 valid 与 pdest | io_ldout_toIntRf_valid、bits_pdest[7:0]（:821-823） | RF 是否需要 isFromLoadUnit 未确认（留下） | owner/RF 合同确认该字段是否必需 | 设计 owner / RF | 无法观察 isFromLoadUnit 常量；只能比较 valid/pdest |
| OBS-07 | lqWrite 缺失字段 | Scala 写 uop.trigger(:1610)、is128bit(:1624)、elemIdx(:1627)、mbIndex(:1629)、reg_offset(:1630)、elemIdxInsideVd(:1631)；RTL 无对应输出 | io_lqWrite_bits_* 无 uop_trigger/is128bit/elemIdx/mbIndex/reg_offset/elemIdxInsideVd | LQ 消费者可能需要上述字段（留下） | owner/LQ 合同确认需求或导出端口 | 设计 owner / LQ | 无法验证 LQ 写触发字段与向量元数据；已导出字段仍逐项比较 |
| OBS-08 | fastReplay 载荷缺失与 cause 置 0 | Scala `connectSamePort(fastReplay,in)`（:1513-1514）、`fastReplay.cause := 0`（:1515）；RTL 仅导出子集 | io_fastReplay_bits_* 缺 exceptionVec_21/13/5/4/3、uop_trigger、tlbException_vaNeedExt/isHyper、gpaddr、isForVSnonLeafPTE、pmp_mmio、nc、mmio、cause_*、specialModeReplay、handledByMSHR、troubleMaker、matchInvalid、shouldWakeup、shouldWriteback、dataInvalidSqIdx、addrInvalidSqIdx、tlbId、tlbFull、rr 标志等 | S0/replay 目标需要完整重放载荷（留下） | owner/S0 合同确认导出子集是否足够及 cause 清零义务 | 设计 owner / replay 路径 | 无法验证被省略载荷字段与 cause 清零；仅比较已导出子集 |
| OBS-09 | pipeOut 缺失 LoadStageIO 字段 | Scala `stageInfo` clone LoadStageIO 并写修正字段（:1741-1752）；RTL 仅导出子集 | io_pipeOut_bits_* 缺 accessType、size、unalignHead、tlbException_isHyper、pmp_mmio、nc、mmio、dataInvalid/addrInvalidSqIdx、troubleMaker、shouldWriteback 及 uop 的 robIdx/lqIdx/pdest/rfWen/fpWen/vecWen/v0Wen/isRVC/ftqPtr/ftqOffset/fuOpType/sqIdx 等 | S4 消费者需要完整 LoadStageIO（留下） | owner/S4 合同确认缺失字段是否由其他路径提供或需导出 | 设计 owner / S4 | 无法验证 S4 接收的完整 LoadStageIO；仅比较已导出 pipeOut 字段 |
| OBS-10 | exceptionInfo 常量字段缺失 | Scala 写 uopIdx=0、vl=0、vstart=0（:1727-1729）；RTL 未导出 | io_exceptionInfo_bits_* 无 uopIdx/vl/vstart | 异常处理可能依赖这些常量（留下） | owner/异常处理确认常量值由消费者默认还是需导出 | 设计 owner / 异常处理 | 无法观察 uopIdx/vl/vstart；只能比较已导出字段 |
| OBS-11 | rollback 缺失字段 | Scala 写 satpFlush=false(:1789)、tracertlInfo(:1793)、debug_runahead_checkpoint_id(:1794)；RTL 未导出 | io_rollback_bits_* 仅 ftqIdx/ftqOffset/isRVC/level/robIdx | 前端回滚可能依赖 debug/tracertl 字段（留下） | owner/前端确认字段需求或导出 | 设计 owner / 前端 | 无法验证 satpFlush 与 debug 字段 |
| OBS-12 | Scala assert/XSError 未保留 | `assert(!pipeIn.valid || !isPrefetch)`（:1392）、head/tail 身份 XSError（:1430-1433）、rr grant 无 marker XSError（:1506-1509） | 生成 RTL 无对应断言/错误输出 | 合法输入域检查不能由 DUT 执行（留下） | owner 确认这些前提为正式合法域并指定检查责任方 | 设计 owner / 环境 | 非法输入不会在 DUT 报错；测试只能按前提构造合法激励并记录未证明域 |
| OBS-13 | unalignConcat 输入缺失字段与身份检查 | Scala s4Head 为完整 LoadStageIO，含 uop.robIdx/lqIdx、accessType、size、tlbException.isHyper、pmp/nc/mmio、troubleMaker、rr 标志、shouldWriteback、dataInvalid/addrInvalidSqIdx 等；XSError 比较 robIdx/lqIdx/replayQueueIdx | RTL concat 输入缺上述字段（:189-232），仅含 replayQueueIdx 等子集；身份 XSError 无法表达 | 上游 S4 编码与 head/tail 合法身份合同未确认（留下） | owner/S4 确认 concat 合法域与身份由谁保证 | 设计 owner / S4 | DUT 无法检查 head/tail ROB/LQ 身份；测试需在合法域假设下构造或保持 open |
| OBS-14 | reset/pipeOutBits 未初始化 | RTL pipeOutValid 异步复位 0；pipeOutBits 无复位（:637-690） | io_pipeOut_valid、io_pipeOut_bits_*；首次 pipeIn_valid 前 bits 不确定 | 上电/复位值合同未确认（留下） | owner 确认 pipeOutBits 无复位是否为接口合同及是否需要首拍前屏蔽 | 设计 owner / S4 | 首次 pipeIn_valid 前不能比较 bits；复位期间 bits 仍可更新 |
| OBS-15 | 输入编码映射推断 | RTL 使用 instrType[0] 作 isScalar、instrType[1] 作 isvec、entrance[1]/[3] 作 isReplay、cause_6 作 C_DM、bit5/bit19 作 loadAccessFault/hardwareError | 对应输入/输出端口 | 编码定义来自枚举源码，未在本工作区独立提供（留下） | owner 提供 InstrType/LoadEntrance/LoadReplayCauses/ExceptionVec 枚举定义 | 设计 owner / 上游 S2/S4 | 相关字段解释与合法编码组合不能独立确认 |

## 4.1 检查点细化与完成义务（3.3）

本表细化 §YAML checkpoints 的合法刺激、观察字段与有效相位、独立比较规则和完成义务；未决项保持 open，不在本阶段宣称已 checked。

| 检查点 | 要求 | 合法刺激 | 观察字段与有效相位 | 独立比较规则 | 完成义务与未决项 |
|---|---|---|---|---|---|
| C-DOMAIN | R-DOMAIN-001 | 复位后合法 pipeIn/redirect/concat/fastReplay_ready 组合；reset 异步清 pipeOutValid、首次 pipeIn_valid 前 pipeOutBits 未初始化、空拍保持 | 异步复位沿与时钟上升沿后稳定窗口：pipeOut_valid、首拍后 pipeOut_bits、全部 io_* | 端口位宽与合法域模型；pipeOutBits 首拍前不比较 | 每类复位/空拍/valid-only 至少观察一次并结清输入事务；prefetch/身份不一致/grant 无 marker 记 open 不计 PASS |
| C-KILL | R-KILL-001 | redirect level/flag/value/isFormer 组合，robIdx 同项与环比较 | 当前拍组合：fastReplay_valid、ldout/vldout/lqWrite/RF/rollback；下一拍：pipeOut_valid | 独立 kill 公式与作用范围 | kill=1/0 成对核对 pipeOut 与 fastReplay 被抑制、同拍写回不被抑制；needFlush 语义待确认 |
| C-CANCEL | R-CANCEL-001 | unalignHead 与 unalignTailValid 四种组合，shouldWakeup 与 instrType[0] 变化 | 当前拍组合：io_cancel、写回类 valid、updateAddrValid；下一拍：pipeOut_valid | 独立 cancel_T 与 io_cancel 公式 | 覆盖 cancel_T=1/0 与 cancel 触发/不触发且无写回副作用；isScalar=instrType[0] 为推断 |
| C-CONCAT | R-CONCAT-001 | concat_valid × hasException × causeOrR 八组合，head/tail 字段取不同可区分值 | 当前拍：ldout/vldout/lqWrite/exceptionInfo bits；下一拍：pipeOut_bits | hasException 与 causeOrR 分离的字段来源表；pipeOut 仅 head | 覆盖两条件独立/同时/均 0，核对 exceptionVec_5/19 与 s3Exception 分离；身份一致由上游保证 |
| C-WB | R-WB-001 | shouldWriteback、dcacheFault/eccReplay、headAlwaysWriteback/writebackDependOnTail、vecWen、cancel_T 组合 | 当前拍：ldout/vldout_valid、updateAddrValid；下一拍：pipeOut 相关字段 | 独立写回武装公式与 vecWen 互斥分流 | 覆盖立即写回/依赖 tail/无写回/ldout-vldout 互斥；fault/ECC 门控待确认 |
| C-RFW | R-RFW-001 | rfWen/fpWen/v0Wen/vecWen × shouldWakeup × cancel_T，pdest bit7 与低位不同值 | 当前拍：四条 RF valid、pdest[7:0]、vldS3WakeUp_wen/pdest[6:0] | 独立使能公式与 pdest 位宽裁剪 | 覆盖四写通路及 pdest 高低位并核对 RF 写不依赖 shouldWriteback；isFromLoadUnit 缺失 open |
| C-LQ-1 | R-LQ-001 | 被接受/反压/无 grant 的 fastReplay、concat_valid/hasException/causeOrR、cancel_T 与不同字段来源 | 当前拍：lqWrite_valid 与全部 io_lqWrite_bits_* 已导出字段 | 独立 LQ 写条件（含 ~exception/~eccReplay/~cancel）与字段来源表 | 核对被接受 fastReplay 时 lqWrite_valid=0、其余写 LQ；缺 uop_trigger/is128bit 等 open |
| C-LQ-2 | R-LQ-002 | cause 单 bit 与多 bit 优先级冲突、useS4HeadReplay=0/1 两侧差异、concat.cause_6、paddr[5] 变化 | 当前拍：io_lqWrite_bits_rep_info_* 全部输出 | 独立 one-hot 优先级 0>1>2>3>4>5>6>8>9>10>11；bit7/12 恒 0 | 覆盖每种 cause 与冲突组合，核对 need_rep/last_beat/mshr/tlb 选择；编码待确认 |
| C-REPLAY | R-REPLAY-001 | shouldFastReplay/rrBankConflictFastReplay/grant/fastReplay_ready/kill/exception/eccReplay 组合 | 当前拍：fastReplay_valid/bits、lqWrite_valid | 独立 allowRR/fastReplay 公式与 head 载荷透传 | 覆盖接受/反压/无 grant/kill/exception/eccReplay 并核对接受时 LQ 不写；缺失载荷与 cause 清零 open |
| C-REVOKE | R-REVOKE-001 | s3Exception/causeOrR/eccReplay × concat hasException/causeOrR，concat_valid/pipeIn_valid 组合 | 当前拍：io_revokeLastCycle、io_revokeLastLastCycle | 独立两级 revoke 编码 | 覆盖 pipeIn_valid=0 仍组合决定及两输出组合情形；valid 门控边界待确认 |
| C-ROLLBACK | R-ROLLBACK-001 | rarNukeQueryResp_valid/nuke、csrCtrl、pipeIn.matchInvalid、concat.matchInvalid/shouldRarViolation、s3Exception、cancel_T | 当前拍：rollback_valid 与全部 bits | 独立条件；s3Exception 仅屏蔽 s3 侧；level=matchInvalid | 覆盖 s3 屏蔽/不屏蔽 concat、cancel 抑制、level 两值；level 编码与缺失字段 open |
| C-EXCINFO | R-EXCINFO-001 | ldoutValid 条件、uncacheReplay/ncReplay 组合、concat hasException 下 fullva/gpaddr/isForVSnonLeafPTE/vaNeedExt 差异、isHyper | 当前拍：exceptionInfo_valid 与 bits 全部已导出字段 | 独立有效条件（排除 MMIO replay）与字段来源（isHyper 始终 head） | 覆盖 MMIO replay 排除与 tail/head 字段选择；uopIdx/vl/vstart 缺失 open |
| C-FAULT | R-FAULT-001 | cacheErrorEnable/troubleMaker/dcacheDenied/Corrupt/Error/Replay（含 denied 与 corrupt 同时、已有异常、concat head exception） | 当前拍：lqWrite_valid、rep_info_cause_5、fastReplay_valid、revokeLastCycle；下一拍：pipeOut 修正字段、ldout exceptionVec_5/19 | 独立 fault/ECC 门控与 denied 优先 | 覆盖各门控组合并与资料冲突分开记录；dcacheReplay 合法时序待确认 |
| C-REG | R-REG-001 | 连续多拍 pipeIn_valid=1/0、kill/cancel_T、concat 与 s3 修正字段变化，并施加 reset | 每拍时钟上升沿后：pipeOut_valid 与全部 pipeOut_bits | 独立寄存模型（bits 仅 pipeIn_valid=1 更新、空拍保持） | 覆盖 kill/cancel 拍 bits 更新、空拍保持与复位行为，首拍前不比较；无复位值 open |
| C-SPECIAL | R-SPECIAL-001 | useS4HeadReplay 与 head/tail specialModeReplay 不同值及资料 cause3/5/6 组合 | 当前拍：io_lqWrite_bits_specialModeRequest | 资料与 RTL 两侧预期并列记录 | owner 确认前不形成 PASS；当前 open |
| C-OBS | R-OBS-001 | 静态对照 NewLoadUnit.scala 写者/读者与 LoadUnitS3.sv:46-430 端口清单 | 静态：端口清单、缺失字段、位宽裁剪、断言/XSError 移除与编码映射 | 对照 OBS-01..OBS-15 的关闭条件/承接/影响 | 静态记录不作为动态 PASS，不按现有端口缩小需求；本检查点不运行 DUT |

## 5. 主要风险、资料/RTL 冲突与本阶段新发现

以下两侧证据均保留，不自动按 RTL 改平资料；所有条目保持 inferred/open，待设计 owner 确认。

1. `s3Exception` 与 trigger：`design__load-s3.md` §3（line 38）写 `|{exc23,21,19,15,13,7,6,5,4,3} | (trigger == 1)`；RTL `LoadUnitS3.sv:454-464,528-530` 与 Scala `NewLoadUnit.scala:1455-1456,1493-1496` 只对 10 个异常位取或并叠加 dcacheDenied/dcacheCorrupt，没有 `trigger == 1` 项（trigger 在 S1 已折算为 breakPoint 异常位，见 `:717`）。该冲突保持 open，C-FAULT 与 C-OBS 记录待确认。
2. `shouldWakeup` / `shouldWriteback` 的 fault/ECC 门控：资料 §3（line 41）写 `shouldWakeup = pipe.shouldWakeup & (~concat.valid | concat.shouldWakeup)`，未含 `~dcacheFault & ~eccReplay`；RTL `:523-527` 与 Scala `:1484-1491` 为 `s3ShouldWakeup = pipe.shouldWakeup & ~dcacheFault & ~eccReplay`，`shouldWakeup = s3ShouldWakeup & (~concat.valid | concat.shouldWakeup)`。资料 §3 也未写 `s3ShouldWriteback = (pipe.shouldWriteback | dcacheFault) & ~eccReplay`。归入 R-FAULT-001/R-WB-001（inferred）。
3. `eccReplay` 条件细化：资料未列该门控；RTL `:499-512` 的 `_loadFromLrqAmbForwardSuccess_T_9` 是 11 位全零比较，包含 `unalignConcat_valid & unalignConcat_bits_hasException` 与 head 的 10 个 s3 异常位（s3ExceptionVec_5/19 已含 dcache fault），因此 `eccReplay = pipeIn.troubleMaker & io_dcacheReplay & ~(s3Exception | concat.valid&concat.hasException)`；Scala `:1463,1466` 同样用 `!exception`。上一版“无 s3 异常”表述不完整，已按 R-FAULT-001 修正。
4. `lqWriteValid` / `fastReplayValid` 的 `~exception` 与 `~eccReplay`：资料 §4/§5（lines 61,99）省略这些条件；RTL `:846-849,951-953` 与 Scala `:1463,1512,1594` 要求 `~exception`（含 concat head exception）与 `~eccReplay`；`fastReplay_valid` 另含 `~kill`。归入 R-LQ-001/R-REPLAY-001/R-FAULT-001（inferred）。
5. `specialMode`：资料 §4（line 83）写 `specialModeEligible = concat.valid & (cause3|cause5|cause6)`；RTL `:898-901` 与 Scala `:1621` 输出 `specialModeRequest = useS4HeadReplay ? concat.specialModeReplay : head.specialModeReplay`。字段名、来源与条件不一致，单列 R-SPECIAL-001（open）。
6. `schedIndex`：资料 §4（line 81）写 `schedIndex = replayQueueIdx`；RTL `:912-915` 与 Scala `:1638` 按 `unalignConcat_valid` 在 concat/head 的 replayQueueIdx 间选择；归入 R-LQ-001（inferred）。
7. `pipeOutBits` 字段与空拍语义：资料 §9（line 147）写 `pipeOutBits <= pipeIn 字段 (pipeIn.valid 时)` 且称“只带 head 的原样字段”；RTL `:643-690` 在 `pipeIn_valid` 时寄存并写入 s3 修正后的 exceptionVec_5/19、cause_5、causeOrR、shouldWakeup、matchInvalid、hasException、headAlwaysWriteback、writebackDependOnTail、shouldRarViolation；且在 kill=1 或 cancel_T=0 时只要 pipeIn_valid=1 也更新 bits（pipeOutValid 同时为 0）。归入 R-REG-001（inferred）。
8. `rollback` 异常屏蔽范围：资料 §6（line 121）笼统称“异常会屏蔽 RAR violation 与 match-invalid”；RTL `:537-542` 只对 head 的 `s3RarViolation` 与 `s3MatchInvalid` 加 `~s3Exception`，concat 侧 `unalignConcat_bits_shouldRarViolation` 与 `unalignConcat_bits_matchInvalid` 直接参与 OR，无额外异常屏蔽。归入 R-ROLLBACK-001（inferred）。
9. `exceptionInfo.vaNeedExt`：资料 §7（line 129）写“tail 优先”；RTL `:1028-1031` 与 Scala `:1478-1482` 仅在 `unalignConcat_valid & unalignConcat_bits_hasException` 时取 tail，否则取 head；`isHyper` 始终取 head `pipeIn.tlbException_isHyper`（RTL `:1032`，Scala `:1726`），不随 concat 替换。归入 R-EXCINFO-001/R-CONCAT-001（inferred）。
10. `handledByMSHR` / `rep_info_mshr_id` 选择条件：RTL `:591-592,908-918` 用 `unalignConcat_bits_cause_6 & unalignConcat_valid` 选择 concat/head，不是 `useS4HeadReplay`（=concat.valid & concat.causeOrR）；Scala `:1605-1606` 用 `s4HeadCacheMiss && s4HeadValid`，对应 C_DM=cause_6 为推断映射。归入 R-LQ-001/R-LQ-002（inferred）。
11. `rep_info_last_beat`：RTL `:931` 取合并后 `paddr[5]`（`paddr = concat.valid ? concat.paddr : pipeIn.paddr`），不是固定 head paddr[5]；归入 R-LQ-002（inferred）。
12. `rep_info_cause_5` 来源：RTL `:568` 在 head 侧使用 `cause_5 = pipeIn.cause_5 | eccReplay`，在 concat 侧使用原始 `concat.cause_5`；`cause_5`/`causeOrR` 同时写入 pipeOut 的 cause_5/causeOrR。归入 R-LQ-002/R-FAULT-001/R-REG-001（inferred）。
13. `exceptionVec_5/19` 合并交互：`exceptionVec` 在 `unalignConcat_valid & unalignConcat_bits_hasException` 时整体取 concat 原始异常向量（含 bit5/19），而 `s3Exception` 仍由 head 的 `s3ExceptionVec_5/19` 计算；`pipeOutBits` 的 exceptionVec_5/19 取 s3 修正值而非合并值。归入 R-CONCAT-001/R-FAULT-001/R-REG-001（inferred）。
14. `io_cancel` 与 `pipeOutValid`：`io_cancel = pipeIn_valid & (cancel_T | (~shouldWakeup & instrType[0]))`（RTL `:1035-1037`，Scala `:1547` 用 `!endPipe || !shouldWakeup && isScalar`）；isScalar 映射为 instrType[0] 为推断。`pipeOutValid` 下一拍仅当 `~kill & cancel_T & pipeIn_valid` 为 1。归入 R-CANCEL-001/R-DOMAIN-001（inferred）。
15. `revoke` 有效门控：`s4HeadRevoke = concat.hasException | concat.causeOrR` 内部定义未用 concat.valid 门控，但两个输出分别以 `concat.valid & s4HeadRevoke` 与 `concat.valid & ~s4HeadRevoke & s3Revoke` 使用；两输出均不额外受 pipeIn_valid 门控。归入 R-REVOKE-001（inferred）。
16. `debugInfo_isMMIO/isNCIO`：`isMMIO = uncacheReplay & ~ncReplay`；`isNCIO = uncacheReplay & ncReplay & pmp_mmio`（RTL `:818-820`）；Scala `:1572-1573` 用 `in.isMMIOReplay()` 与 `in.isNCReplay() && in.pmp.get.mmio`，对应 `uncacheReplay&~ncReplay` 与 `uncacheReplay&ncReplay` 的编码映射为推断。归入 R-WB-001/R-RFW-001/R-LQ-001（inferred）。
17. 其他风险：kill/cancel 优先级、RF 写不依赖 writebackArmed、replay cause one-hot 优先级与 bit7/12 恒 0、RR grant 许可、异常屏蔽边界、pipeOut 空拍保持与无复位位、缺观察字段/位宽裁剪（见 OBS-01..OBS-15）。

## 6. 覆盖目标

- 功能目标：设计规格中全部 requirement 至少有一个 active 场景（后续阶段细化），场景必须真实驱动合法输入并与独立预期比较、结清完成义务；不以 bin 命中、退出码 0 或目录完整代替比较。
- 原生覆盖：按工作流默认开启原生行覆盖，并审阅已采集的 branch/toggle 零点；每个零点按实际物理行/位分类为已覆盖、有依据不适用或必验 gap。本任务未给出具体百分比门槛，不预设 100%，但不允许通过删 bin、降低 goal、缩小交叉或扩大排除取得绿色。
- 未证明范围（inferred/open 要求、无独立 owner 规格、输入合法域、外部 DCache/ECC/上游生产者行为、OBS-01..OBS-15 的缺失观察与编码映射）必须在最终报告如实披露。

## 7. 退出约定

依据本轮 `user_instruction` 明确要求“Report verified outcomes and limitations”，本次交付约定为**报告交付**：允许如实披露已验证范围与未完成/未证明范围，不要求以“硬件功能全部通过”作为交付前提；但任何 PASS/FAIL/INCOMPLETE 必须基于真实运行与 Checker 验收，真实设计 FAIL 保留并归因，不得用残余登记或工作流结束豁免必验缺口，也不得把报告交付写成硬件验收通过。若后续要求升级为硬件全功能验收，需要设计 owner 提供独立规格并确认范围与退出条件。

## 8. 未证明范围与下一步

- 全部要求当前为 inferred/open：需要设计 owner 签核的 LoadUnitS3 独立规格或条款级确认，尤其是第 5 节列出的资料/RTL 冲突、dcacheFault/eccReplay 门控、提取后无 ready 接口形状、输入合法域与编码映射（OBS-15）。
- 观察精度缺口：OBS-01..OBS-14 中缺失端口/位宽裁剪/断言移除的消费者合同尚未确认；不得按现有端口缩小需求，后续模型/测试只对已导出字段建立比较，对缺失字段保留 open 与 next_action。
- 独立 oracle 尚未建立：后续模型阶段必须以资料/owner 合同为依据，不得照抄 RTL；在 owner 确认前，冲突项只能记录两侧证据，不能宣称 PASS。
- 本阶段不运行 DUT、不编写全量用例、不声称已验证或已通过。

## 9. 功能规格复核记录（3.4.2）

核对范围：LoadUnitS3/design__load-s3.md 全文（173 行）、LoadUnitS3/design__README.md（范围、真实层次、合同索引与基线说明）、LoadUnitS3/verification__README.md（历史基线、历史问题与完成条件）、LoadUnitS3/LoadUnitS3.sv（组合逻辑与 pipeOut 寄存 :434-1037）、本规格 §1-§8 与 YAML behavior_groups/requirements/checkpoints。

1. 来源语义与语义功能点逐条核对：design__load-s3.md §1–§9 的可观察行为均能追到 behavior_groups → requirement → checkpoint；§10 的 11 个语义功能点映射如下：S3-KILL→G-KILL/R-KILL-001/C-KILL；S3-CANCEL→G-CANCEL/R-CANCEL-001/C-CANCEL；S3-CONCAT→G-CONCAT/R-CONCAT-001/C-CONCAT；S3-WB→G-WB/R-WB-001/C-WB；S3-RFW→G-RFW/R-RFW-001/C-RFW；S3-LQ→G-LQ/R-LQ-001,R-LQ-002/C-LQ-1,C-LQ-2；S3-REPLAY→G-REPLAY/R-REPLAY-001/C-REPLAY；S3-REVOKE→G-REVOKE/R-REVOKE-001/C-REVOKE；S3-ROLLBACK→G-ROLLBACK/R-ROLLBACK-001/C-ROLLBACK；S3-EXCINFO→G-EXCINFO/R-EXCINFO-001/C-EXCINFO；S3-REG→G-REG/R-REG-001/C-REG。RTL/Scala 补充的 G-DOMAIN、G-FAULT、G-SPECIAL、G-OBS 不在原 11 项内，已单列为行为族并各有 requirement/checkpoint。
2. 实际修正：
   - 来源 §8 lines 139-140 的 io_ldout_toRob_bits_debugInfo_isMMIO/isNCIO 公式原先只在 §5 冲突条目出现、未进入 requirement statement：已补入 R-WB-001 statement，并更新观察、C-WB stimulus/comparison，同时补充 ldout/vldout 的 robIdx 直通与 exceptionVec/trigger 合并来源。
   - RTL :896 导出的 io_lqWrite_bits_isHyper = pipeIn.tlbException_isHyper 未列入 R-LQ-001 字段表：已补入 R-LQ-001 statement，并更新 C-LQ-1 stimulus/comparison。
   - §5 冲突 1（资料 s3Exception 含 trigger==1、RTL/Scala 不含）原先指向 C-DOMAIN，与检查点内容不一致：已改指向 C-FAULT/C-OBS，并在 R-FAULT-001 statement 与 C-FAULT stimulus/comparison 明确并列两侧预期、保持 open，owner 确认前不形成 PASS。
3. 其余核对：kill/cancel/concat 条件与优先级、写回武装、四条 RF 写、LQ valid/字段/one-hot/rep_info、fastReplay 与 RR grant、两级 revoke、rollback 条件与 level、exceptionInfo 有效条件与字段、pipeOut 寄存字段与空拍/复位行为均与 RTL :434-1037 和 Scala 读点逐条对照，无其余遗漏；资料与 RTL 的 17 项差异保持 §5 的 inferred/open，不按 RTL 改平。
4. 历史索引核对：verification__README.md §4 的 LSU-S3-KILL-WB-001、LSU-MATCHINV-CAUSE-001 属旧基线问题且当前基线未复验，仅作为 C-KILL/C-ROLLBACK/C-LQ-2 的风险关注候选，不作为本轮 PASS 或 FAIL 证据；其余历史结论绑定旧基线，不承接为本轮证据。
5. 待确认项：全部 requirement 仍为 inferred/open；输入合法域与编码映射（OBS-15）、提取接口缺 ready/缺字段/位宽裁剪（OBS-01..OBS-14）、specialModeRequest 冲突（R-SPECIAL-001）、trigger 冲突与 17 项资料/RTL 差异需设计 owner 签核；本阶段未运行 DUT，不宣称 PASS。
6. 逐行映射：input_inventory.json 记录 document_mode=derive、documents={}，框架跳过 3.4.1 逐行映射子阶段；本轮未补造 LoadUnitS3-line-map.md，核对范围以文件名、章节与行号记录如上。

```yaml
kind: design
dut: LoadUnitS3
behavior_groups:
  - id: G-DOMAIN
    behavior: 输入合法域、身份/索引一致性、复位与提取 DUT 的 valid-only 接口形状
    source: LoadUnitS3/LoadUnitS3.sv
    responsibility: 本层 LoadUnitS3 检查输入前提；上游 S2/S4/LRQ 的生产者编码、可达性与提取接口合同不由本 DUT 证明
    requirements: [R-DOMAIN-001]
  - id: G-KILL
    behavior: 当前拍 redirect 按 ROB 环比较与同项条件 kill 本拍事务并抑制 pipeOut 与 fastReplay
    source: LoadUnitS3/design__load-s3.md
    responsibility: 本层 LoadUnitS3；前端 redirect 生成与 RobPtr.needFlush 精确定义由上层承接
    requirements: [R-KILL-001]
  - id: G-CANCEL
    behavior: unalignHead 与 unalignTailValid 同时有效时取消 head 写回/写 LQ/写 RF，且 pipeOut 只在合并时有效
    source: LoadUnitS3/design__load-s3.md
    responsibility: 本层 LoadUnitS3；S4 消费合并 beat 的行为不在本 DUT
    requirements: [R-CANCEL-001]
  - id: G-CONCAT
    behavior: unalignConcat 有效时按 tail 异常与 causeOrR 选择替换字段，pipeOut 只寄存 head 字段
    source: LoadUnitS3/design__load-s3.md
    responsibility: 本层 LoadUnitS3；tail 载荷与 head/tail 身份由 S4 上游提供
    requirements: [R-CONCAT-001]
  - id: G-WB
    behavior: 写回武装条件与 ldout/vldout 按 vecWen 分流
    source: LoadUnitS3/design__load-s3.md
    responsibility: 本层 LoadUnitS3；ROB/后端接收不在本 DUT
    requirements: [R-WB-001]
  - id: G-RFW
    behavior: int/fp/v0/vec 四条 RF 写使能只受 shouldWakeup 与 valid/cancel 门控
    source: LoadUnitS3/design__load-s3.md
    responsibility: 本层 LoadUnitS3；RF 与发射队列不在本 DUT
    requirements: [R-RFW-001]
  - id: G-LQ
    behavior: LQ 写使能、字段合并、replay cause one-hot 与 rep_info 提示
    source: LoadUnitS3/design__load-s3.md
    responsibility: 本层 LoadUnitS3；LQ 存储与消费者不在本 DUT
    requirements: [R-LQ-001, R-LQ-002]
  - id: G-REPLAY
    behavior: fastReplay 有效条件、RR bank-conflict grant 许可与载荷透传
    source: LoadUnitS3/design__load-s3.md
    responsibility: 本层 LoadUnitS3；replay 目标队列与仲裁器不在本 DUT
    requirements: [R-REPLAY-001]
  - id: G-REVOKE
    behavior: 两级 revoke（last cycle 与 last-last cycle）编码
    source: LoadUnitS3/design__load-s3.md
    responsibility: 本层 LoadUnitS3；replay queue 的撤销动作由消费者承接
    requirements: [R-REVOKE-001]
  - id: G-ROLLBACK
    behavior: RAR violation 与 matchInvalid 触发 rollback，异常屏蔽 s3 侧二者并决定 level
    source: LoadUnitS3/design__load-s3.md
    responsibility: 本层 LoadUnitS3；前端回滚执行不在本 DUT
    requirements: [R-ROLLBACK-001]
  - id: G-EXCINFO
    behavior: 标量非 MMIO 写回的异常信息输出
    source: LoadUnitS3/design__load-s3.md
    responsibility: 本层 LoadUnitS3；异常处理与 CSR 不在本 DUT
    requirements: [R-EXCINFO-001]
  - id: G-FAULT
    behavior: dcacheDenied/dcacheCorrupt 与 ECC replay 对异常、wakeup/writeback、LQ 与 fastReplay 的门控
    source: LoadUnitS3/LoadUnitS3.sv
    responsibility: 本层 LoadUnitS3；DCache/ECC 响应由外部代理提供，资料合同未列出该门控
    requirements: [R-FAULT-001]
  - id: G-REG
    behavior: pipeOutValid/pipeOutBits 寄存、复位清 valid、空拍保持与 s3 修正字段
    source: LoadUnitS3/design__load-s3.md
    responsibility: 本层 LoadUnitS3；下游 S4 采样不在本 DUT
    requirements: [R-REG-001]
  - id: G-SPECIAL
    behavior: specialModeRequest 字段来源在资料与 RTL 间存在冲突
    source: LoadUnitS3/design__load-s3.md
    responsibility: 本层 LoadUnitS3；字段语义与条件待设计 owner 确认
    requirements: [R-SPECIAL-001]
  - id: G-OBS
    behavior: 源码写者/读者与实际导出端口的三向核对：缺失字段、位宽裁剪、断言移除与编码映射
    source: LoadUnitS3/NewLoadUnit.scala
    responsibility: 本层 LoadUnitS3 导出接口；消费者合同、导出需求与 RTL/断言责任由设计 owner 与上层承接
    requirements: [R-OBS-001]
requirements:
  - id: R-DOMAIN-001
    statement: |-
      DUT 为单时钟上升沿触发的组合+单寄存器提交级；输入输出端口按公开位宽与身份/索引一致性前提给出可判定结果。复位（高有效异步）仅清 pipeOutValid=0，pipeOutBits 无复位分支，首次 pipeIn_valid=1 的时钟沿前值不确定；合法场景不得依赖未初始化值。提取接口无 pipeIn.ready/pipeOut.ready/lqWrite.ready 端口，除 fastReplay_valid/ready 外所有事务只以 valid 表达；fastReplay_ready 是唯一输入 ready。输入不满足合法域（如 pipeIn_valid=1 且 accessType 为 prefetch、同拍 unalignTail 与 unalignConcat 身份不一致、rrBankConflictFastReplayGrant=1 而无 rrBankConflictFastReplay）时无定义/未证明。
    precondition: |-
      reset 已施加并释放；pipeIn_valid=1 时各字段满足公开位宽；同拍 unalignTail 与 unalignConcat 的 ROB/LQ/replayQueueIdx 身份一致；rr grant 带 marker；非 prefetch；fastReplay_ready 按消费者许可驱动。
    observation: |-
      io_pipeOut_valid/bits 与全部 io_* 输出端口；复位沿前后 pipeOutValid/pipeOutBits；合法与非法输入边界。
    timing: |-
      组合输出同拍响应；pipeOutValid/pipeOutBits 在时钟上升沿更新；pipeOutBits 仅在 pipeIn_valid=1 时更新，pipeOutValid 在 reset 时异步清 0。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      向设计 owner 取得 LoadUnitS3 提取接口契约（无 ready 握手、pipeOutBits 无复位/上电值、输入合法域与身份前提）并确认是否保留 Scala 断言/XSError 作为环境检查；对照 NewLoadUnit.scala:1308-1375,1392,1430-1433,1506-1509。
  - id: R-KILL-001
    statement: |-
      kill = io_redirect_valid & ( (io_redirect_bits_level & sameFlag & sameValue & (pipe.robIdx_isFormer == redirect.isFormer)) | (pipe.robIdx_flag ^ redirect.robIdx_flag ^ (pipe.robIdx_value > redirect.robIdx_value)) | (sameFlag & sameValue & ~pipe.robIdx_isFormer & redirect.isFormer) )，其中 sameFlag/sameValue 为 flag/value 相等；无 io.kill 输入，kill 只来自当前拍 redirect。kill 抑制下一拍 io_pipeOut_valid，并抑制当前拍 io_fastReplay_valid；不抑制同拍 ldout/vldout/lqWrite/RF/rollback 等组合输出（这些输出公式本身不含 kill）。
    precondition: |-
      当前拍 io_redirect_valid=1；pipeIn 的 robIdx 字段有效；redirect.level/flag/value/isFormer 按合法编码。
    observation: |-
      下一拍 io_pipeOut_valid、当前拍 io_fastReplay_valid，以及同拍 ldout/vldout/lqWrite/RF/rollback 输出以确认 kill 的作用范围。
    timing: |-
      kill 组合作用于当前拍 fastReplay_valid 与 pipeOutValid 的下一拍寄存值。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      取得 owner 对 redirect/kill 公式、RobPtr.needFlush 语义及 kill 是否应抑制同拍写回输出的确认；对照 NewLoadUnit.scala:1397-1399。
  - id: R-CANCEL-001
    statement: |-
      cancel_T = pipeIn.unalignHead & io_unalignTailValid。cancel_T 抑制 ldout_toRob_valid、vldout_toRob_valid、四条 RF 写 valid、lqWrite_valid、rollback_valid；io_lqWrite_bits_updateAddrValid=ldoutValid|vldoutValid 亦随之为 0。io_cancel = pipeIn_valid & (cancel_T | (~shouldWakeup & pipeIn.accessType_instrType[0]))，其中 shouldWakeup 为合并 s3ShouldWakeup 与 concat.shouldWakeup 后的值；Scala 的 isScalar 被映射为 instrType[0] 为推断。io_pipeOut_valid 下一拍 = ~(kill | ~cancel_T) & pipeIn_valid，即只有 tail 到达（cancel_T=1）且未 kill 时才为 1。Scala cancel 还含 pipeIn.valid 门控，RTL io_cancel 含 pipeIn_valid；cancel_T 内部本身不受 pipeIn_valid 门控但所有使用处受 pipeIn_valid 或输出门控。
    precondition: |-
      pipeIn_valid=1；unalignHead/unalignTailValid 合法组合；标量/向量编码按 instrType 位定义。
    observation: |-
      io_cancel、io_pipeOut_valid、io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_valid、四条 RF 写 valid、io_rollback_valid、io_lqWrite_bits_updateAddrValid。
    timing: |-
      当前拍组合输出；pipeOutValid 在下一时钟沿更新。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      取得 owner 对 cancel 定义、isScalar=instrType[0] 编码、以及 cancel_T 在 pipeIn_valid=0 时不影响输出（除 io_cancel 被 valid 门控）的确认；对照 NewLoadUnit.scala:1399,1547。
  - id: R-CONCAT-001
    statement: |-
      _exceptionVec_WIRE_0 = unalignConcat_valid & unalignConcat_bits_hasException。该条件为 1 时：exceptionVec_3/4/5/6/7/13/15/19/21/23 取 concat 的对应异常位（否则 5/19 取 s3ExceptionVec_5/19，其余取 pipeIn 原始位）；triggerAction 取 concat.uop_trigger（否则 pipeIn.uop_trigger）；exceptionFullva/exceptionGpaddr/exceptionIsForVSnonLeafPTE 取 concat 对应字段（否则 pipeIn）；exceptionInfo.vaNeedExt 取 concat.tlbException_vaNeedExt（否则 pipeIn）。useS4HeadReplay = unalignConcat_valid & unalignConcat_bits_causeOrR；为 1 时 LQ 的 replay cause/tlb_id/tlb_full/specialModeRequest/rep_from_unalign_head 取 concat，否则取 head/pipeIn。unalignConcat_valid=1 时 LQ 的 vaddr/mask/paddr/schedIndex 取 concat，isLoadReplay 的 tail 项使能，handledByMSHR 与 rep_info_mshr_id 在 concat.cause_6=1 时取 concat。pipeOut 寄存器只寄存 head(pipeIn) 字段与 s3 修正字段，不合并 concat/tail 字段。触发 tail 替换的异常条件与 causeOrR 条件不同，不能互换。
    precondition: |-
      unalignConcat_valid=1；head/tail 属于同一 ROB/LQ/replayQueueIdx 身份（提取接口缺少 concat 的 robIdx/lqIdx，身份由上游保证）；concat 各字段有效。
    observation: |-
      io_ldout_toRob_bits_*、io_vldout_toRob_bits_*、io_lqWrite_bits_*、io_exceptionInfo_bits_* 与下一拍 io_pipeOut_bits_*。
    timing: |-
      当前拍组合输出；pipeOutBits 在时钟沿寄存 head 值。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      取得 owner 对 head/tail 字段替换条件（hasException 与 causeOrR 分离）、specialModeRequest 选择、以及身份一致前提的完整确认；对照 NewLoadUnit.scala:1441-1482,1597-1651。
  - id: R-WB-001
    statement: |-
      s3ShouldWakeup = pipeIn.shouldWakeup & ~dcacheFault & ~eccReplay；s3ShouldWriteback = (pipeIn.shouldWriteback | dcacheFault) & ~eccReplay；shouldWakeup = s3ShouldWakeup & (~unalignConcat_valid | unalignConcat_bits_shouldWakeup)。shouldWriteback（RTL _vldoutValid_T 内）= pipeIn_valid & (unalignConcat_valid ? (concat.headAlwaysWriteback | concat.writebackDependOnTail & s3ShouldWriteback) : s3ShouldWriteback)。ldoutValid = shouldWriteback & ~pipeIn.vecWen & ~cancel_T；vldoutValid = shouldWriteback & pipeIn.vecWen & ~cancel_T。有异常 head（headAlwaysWriteback=1）不等待 tail 立即写回；无异常 head 依赖 tail 的 writebackDependOnTail 与 s3ShouldWriteback。ldout_toRob 与 vldout_toRob 由 vecWen 互斥分流；RF 写不依赖 shouldWriteback。ldout_toRob/vldout_toRob 的 robIdx 取 pipeIn.uop.robIdx 直通，exceptionVec/trigger 取合并后的 exceptionVec/triggerAction；io_ldout_toRob_bits_debugInfo_isMMIO = pipeIn.uncacheReplay & ~pipeIn.ncReplay，io_ldout_toRob_bits_debugInfo_isNCIO = pipeIn.uncacheReplay & pipeIn.ncReplay & pipeIn.pmp_mmio。
    precondition: |-
      pipeIn_valid=1；concat 时 tail 提供 headAlwaysWriteback/writebackDependOnTail/shouldWakeup；dcacheFault/eccReplay 按当前拍输入计算。
    observation: |-
      io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_bits_updateAddrValid、io_pipeOut_bits_headAlwaysWriteback/writebackDependOnTail/shouldWakeup/hasException。
    timing: |-
      当前拍组合输出；pipeOut 相关字段下一拍可见。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      取得 owner 对写回武装、fault/eccReplay 门控与 tail 依赖条件的确认；对照 NewLoadUnit.scala:1484-1491,1553-1584。
  - id: R-RFW-001
    statement: |-
      io_ldout_toIntRf_valid = pipeIn.rfWen & pipeIn_valid & ~cancel_T & shouldWakeup；io_ldout_toFpRf_valid = pipeIn.fpWen & pipeIn_valid & ~cancel_T & shouldWakeup；io_vldout_toVecRf_valid = io_vldS3WakeUp_wen = pipeIn.vecWen & pipeIn_valid & ~cancel_T & shouldWakeup；io_vldout_toV0Rf_valid = pipeIn.v0Wen & pipeIn_valid & ~cancel_T & shouldWakeup。四条 RF 写使能均不依赖 shouldWriteback/writebackArmed。pdest：io_ldout_toIntRf_bits_pdest、io_ldout_toFpRf_bits_pdest、io_vldout_pdest、lqWrite/fastReplay 的 uop_pdest 均为 pipeIn.pdest[7:0]；io_vldS3WakeUp_pdest 仅为 pipeIn.pdest[6:0]（位宽裁剪，高位未导出）。Scala ldout.toIntRf.bits.isFromLoadUnit 固定 true.B 但 RTL 无该输出字段。
    precondition: |-
      pipeIn_valid=1；shouldWakeup 为合并后的唤醒许可；pdest 8 位合法。
    observation: |-
      io_ldout_toIntRf_valid/bits_pdest、io_ldout_toFpRf_valid/bits_pdest、io_vldout_toVecRf_valid、io_vldout_toV0Rf_valid、io_vldS3WakeUp_wen/pdest、io_vldout_pdest。
    timing: |-
      当前拍组合输出。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      取得 owner 对四条 RF 写通路、vldS3WakeUp_pdest 7 位裁剪及 isFromLoadUnit 缺字段的消费者合同确认；对照 NewLoadUnit.scala:1555-1565,1585-1591,1768-1769。
  - id: R-LQ-001
    statement: |-
      io_lqWrite_valid = pipeIn_valid & ~(~exception & pipeIn.shouldFastReplay & io_fastReplay_ready & allowRR & ~eccReplay) & ~cancel_T，其中 ~exception = ~(s3Exception | (unalignConcat_valid & unalignConcat_bits_hasException))（RTL 内部信号 _loadFromLrqAmbForwardSuccess_T_9 为 11 位全零比较，含 concat head exception 位）；被接受的 fastReplay（doFastReplay）跳过 LQ 写。allowRR = ~(pipeIn.shouldFastReplay & pipeIn.rrBankConflictFastReplay) | pipeIn.rrBankConflictFastReplayGrant。LQ 字段：exceptionVec 取合并后 exceptionVec_*；uop 的 isRVC/ftqPtr/ftqOffset/fuOpType/rfWen/fpWen/vecWen/v0Wen/pdest/robIdx/storeSetHit/waitSqIdx/loadWaitBit/loadWaitStrict/lqIdx/sqIdx 来自 pipeIn（无 uop_trigger 输出）；vaddr/mask/paddr 在 concat.valid 时取 concat 否则 head；fullva/gpaddr/isForVSnonLeafPTE 取 exceptionFullva/exceptionGpaddr/exceptionIsForVSnonLeafPTE（concat.valid&hasException 时 tail）；nc = pipeIn.nc | (uncacheReplay & ncReplay)；mmio = pipeIn.mmio；memBackTypeMM = ~pipeIn.pmp_mmio；isHyper = pipeIn.tlbException_isHyper（始终取 head）；isvec = pipeIn.accessType_instrType[1]；alignedType = pipeIn.size；isLoadReplay = pipeIn.entrance[1] | pipeIn.entrance[3] | (concat.entrance[1] | concat.entrance[3]) & concat.valid；handledByMSHR = (concat.cause_6 & concat.valid) ? concat.handledByMSHR : pipeIn.handledByMSHR；schedIndex = concat.valid ? concat.replayQueueIdx : pipeIn.replayQueueIdx；updateAddrValid = ldoutValid | vldoutValid。
    precondition: |-
      pipeIn_valid=1；被接受的 fastReplay 需 fastReplay_ready=1 且 allowRR=1；concat 身份合法。
    observation: |-
      io_lqWrite_valid 与全部 io_lqWrite_bits_* 输出（注意缺 uop_trigger 与部分向量元数据字段，见 R-OBS-001）。
    timing: |-
      当前拍组合输出。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      取得 owner 对 LQ 写条件（含 ~exception/~eccReplay/~cancel）、各字段来源及 schedIndex/handledByMSHR 选择条件的确认；对照 NewLoadUnit.scala:1594-1651。
  - id: R-LQ-002
    statement: |-
      lqWriteCauseOH 为 13 位 one-hot：优先选择 useS4HeadReplay（=concat.valid & concat.causeOrR）为 1 时的 concat cause 位，否则 pipeIn cause 位（pipeIn 侧 cause_5 = pipeIn.cause_5 | eccReplay）；优先级 cause_0 > 1 > 2 > 3 > 4 > 5 > 6 > 8 > 9 > 10 > 11，分别映射 bit0..6、bit8..11；无 cause 有效时全 0；bit7 与 bit12 恒 0（无 cause 7/12 输入端口，结构上恒 0）。rep_info_need_rep = useS4HeadReplay | causeOrR（causeOrR = pipeIn.causeOrR | eccReplay）；rep_info_last_beat = paddr[5]，其中 paddr 为 concat.valid 选择后的合并 paddr；rep_info_rep_from_unalign_head = useS4HeadReplay；rep_info_mshr_id = (concat.cause_6 & concat.valid) ? concat.mshrId : pipeIn.mshrId；rep_info_tlb_id/tlb_full = useS4HeadReplay ? concat.tlbId/tlbFull : pipeIn；rep_info_data_inv_sq_idx/addr_inv_sq_idx 来自 pipeIn 对应字段。
    precondition: |-
      pipeIn_valid=1；cause 输入仅提供 0..6,8..11；concat 时字段有效。
    observation: |-
      io_lqWrite_bits_rep_info_* 全部输出，含 cause_7/cause_12 恒 0 的观察。
    timing: |-
      当前拍组合输出。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      取得 owner 对 replay cause 优先级、bit7/12 恒 0、last_beat 取合并 paddr、mshr/tlb 选择条件的确认；对照 NewLoadUnit.scala:1597-1651。
  - id: R-REPLAY-001
    statement: |-
      allowRR = ~(pipeIn.shouldFastReplay & pipeIn.rrBankConflictFastReplay) | pipeIn.rrBankConflictFastReplayGrant；io_fastReplay_valid = pipeIn_valid & ~kill & ~exception & pipeIn.shouldFastReplay & allowRR & ~eccReplay，其中 ~exception = ~(s3Exception | (unalignConcat_valid & unalignConcat_bits_hasException))。fastReplay 载荷取自 pipeIn（head）的导出子集：entrance、accessType_instrType/pftType/pftCoh、uop_exceptionVec_23/19/15/7/6、uop 的 isRVC/ftqPtr/ftqOffset/fuOpType/rfWen/fpWen/vecWen/v0Wen/pdest/robIdx/storeSetHit/waitSqIdx/loadWaitBit/loadWaitStrict/lqIdx/sqIdx、vaddr/fullva/size/mask/paddr/mshrId/replayQueueIdx/uncacheReplay/ncReplay；Scala 将 fastReplay.cause 置 0 但 RTL 未导出 cause 字段，且缺多个 LoadStageIO 字段（见 R-OBS-001）。被接受的 fastReplay 时 io_lqWrite_valid=0；被反压或未获 RR grant 时仍写 LQ。
    precondition: |-
      pipeIn_valid=1；io_fastReplay_ready 为消费者许可；rrBankConflictFastReplayGrant 仅在 rrBankConflictFastReplay=1 时合法（Scala XSError，RTL 未保留）。
    observation: |-
      io_fastReplay_valid、io_fastReplay_bits_*、io_lqWrite_valid。
    timing: |-
      当前拍组合输出。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      取得 owner 对 fastReplay 许可/异常/eccReplay 抑制、RR grant 合同及导出载荷缺字段的确认；对照 NewLoadUnit.scala:1501-1515,1772-1774。
  - id: R-REVOKE-001
    statement: |-
      s3Revoke = s3Exception | causeOrR（causeOrR = pipeIn.causeOrR | eccReplay）；s4HeadRevoke = unalignConcat_bits_hasException | unalignConcat_bits_causeOrR（内部定义不额外用 concat.valid 门控）；io_revokeLastCycle = s3Revoke | (unalignConcat_valid & s4HeadRevoke)；io_revokeLastLastCycle = unalignConcat_valid & ~s4HeadRevoke & s3Revoke。两个 revoke 输出不额外受 pipeIn_valid 门控，按当前拍输入组合计算；revokeLastLastCycle 表示 tail 自身无 revoke 但前一拍 s3 有 revoke。
    precondition: |-
      pipeIn 与 concat 输入按合法域驱动；revoke 输出可在 pipeIn_valid=0 时由输入组合决定（需 owner 确认该接口语义）。
    observation: |-
      io_revokeLastCycle、io_revokeLastLastCycle。
    timing: |-
      当前拍组合输出。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      取得 owner 对两级 revoke 编码、valid 门控边界及 causeOrR 含 eccReplay 的确认；对照 NewLoadUnit.scala:1520-1525。
  - id: R-ROLLBACK-001
    statement: |-
      s3RarViolation = rarNukeQueryResp_valid & rarNukeQueryResp_bits_nuke & csrCtrl_ldldVioCheckEnable & ~s3Exception；s3MatchInvalid = pipeIn.matchInvalid & ~s3Exception；matchInvalid = s3MatchInvalid | (unalignConcat_valid & unalignConcat_bits_matchInvalid)；io_rollback_valid = pipeIn_valid & (s3RarViolation | (unalignConcat_valid & unalignConcat_bits_shouldRarViolation) | matchInvalid) & ~cancel_T；io_rollback_bits_level = matchInvalid（合并后的 matchInvalid，含 concat 侧）。注意：s3Exception 只屏蔽 s3RarViolation 与 s3MatchInvalid；concat 侧 shouldRarViolation 与 matchInvalid 无额外异常屏蔽（由上游保证合法）。payload 取 head(pipeIn) 的 ftqPtr_flag/value、ftqOffset、isRVC、robIdx_flag/value/isFormer；Scala 还写 satpFlush=false、tracertlInfo、debug_runahead_checkpoint_id 但 RTL 未导出（见 R-OBS-001）。Scala rollbackLevel = Mux(matchInvalid, RedirectLevel.flush, RedirectLevel.flushAfter)，RTL 仅 1 位 level=matchInvalid，枚举编码映射未独立确认。
    precondition: |-
      pipeIn_valid=1；rarNukeQueryResp 与 csrCtrl 合法；concat 字段合法。
    observation: |-
      io_rollback_valid、io_rollback_bits_ftqIdx_flag/value、ftqOffset、isRVC、level、robIdx_flag/value/isFormer。
    timing: |-
      当前拍组合输出。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      取得 owner 对 rollback 条件、s3 异常屏蔽范围（concat 侧不屏蔽）、level 编码与缺失字段的确认；对照 NewLoadUnit.scala:1532-1541,1785-1792。
  - id: R-EXCINFO-001
    statement: |-
      io_exceptionInfo_valid = ldoutValid & ~(pipeIn.uncacheReplay & ~pipeIn.ncReplay)，即排除 MMIO replay（isMMIOReplay）；ldoutValid 已含 shouldWriteback/vecWen/cancel_T 条件。字段：robIdx 取 pipeIn.robIdx_flag/value/isFormer；exceptionVec_* 取合并后的 exceptionVec_*；vaddr(64) = exceptionFullva（合并后 fullva）；vaNeedExt = (unalignConcat_valid & unalignConcat_bits_hasException) ? concat.tlbException_vaNeedExt : pipeIn.tlbException_vaNeedExt；isHyper = pipeIn.tlbException_isHyper（head，不被 concat 替换）；gpaddr(64) = exceptionGpaddr；isForVSnonLeafPTE = exceptionIsForVSnonLeafPTE。Scala 还写 uopIdx=0/vl=0/vstart=0 但 RTL 未导出（见 R-OBS-001）。
    precondition: |-
      pipeIn_valid=1；ldoutValid=1；uncacheReplay/ncReplay 按合法编码。
    observation: |-
      io_exceptionInfo_valid 与 io_exceptionInfo_bits_* 全部输出。
    timing: |-
      当前拍组合输出。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      取得 owner 对 exceptionInfo 有效条件（MMIO replay 排除）、vaNeedExt/isHyper 来源与缺失常量字段的确认；对照 NewLoadUnit.scala:1718-1726。
  - id: R-FAULT-001
    statement: |-
      _dcacheCorrupt_T = csrCtrl_cacheErrorEnable & pipeIn.troubleMaker；dcacheDenied = _dcacheCorrupt_T & dcacheDenied_i；dcacheCorrupt = _dcacheCorrupt_T & (dcacheCorrupt_i | dcacheError_i)；dcacheFault = dcacheDenied | dcacheCorrupt。s3ExceptionVec_5 = pipeIn.exceptionVec_5 | dcacheDenied；s3ExceptionVec_19 = (pipeIn.exceptionVec_19 | dcacheCorrupt) & ~dcacheDenied（denied 优先于 corrupt）；s3Exception = OR(exceptionVec_23,21,s3ExceptionVec_19,15,13,7,6,s3ExceptionVec_5,4,3)。eccReplay = pipeIn.troubleMaker & io_dcacheReplay & ~exception，其中 ~exception = ~(s3Exception | (unalignConcat_valid & unalignConcat_bits_hasException))（Scala 的 dcacheReplay = troubleMaker & io.dcacheReplay，且 exception 含 concat head exception；资料未列此门控）。cause_5 = pipeIn.cause_5 | eccReplay；causeOrR = pipeIn.causeOrR | eccReplay。s3ShouldWakeup = pipeIn.shouldWakeup & ~dcacheFault & ~eccReplay；s3ShouldWriteback = (pipeIn.shouldWriteback | dcacheFault) & ~eccReplay。eccReplay 置 cause_5/causeOrR 并屏蔽 wakeup、writeback、LQ 写与 fastReplay；dcacheFault 屏蔽 wakeup、强制 s3ShouldWriteback=1（无 eccReplay 时）。exceptionVec 合并时若 concat.valid&hasException，ldout/vldout/lqWrite/exceptionInfo 的 exceptionVec_5/19 取 concat 原始值，但 s3Exception 仍由 head s3ExceptionVec_5/19 计算。资料 design__load-s3.md line 38 的 s3Exception 另含 (trigger == 1)，与 RTL/Scala 只对异常位取或冲突，列为 open 待 owner 确认。
    precondition: |-
      pipeIn_valid=1；csrCtrl_cacheErrorEnable、troubleMaker、dcacheDenied/Corrupt/Error/Replay 由外部代理按合同同拍提供。
    observation: |-
      io_pipeOut_bits_uop_exceptionVec_5/19、cause_5、causeOrR、shouldWakeup、hasException；io_ldout_toRob_bits_exceptionVec_5/19；io_lqWrite_valid、io_lqWrite_bits_rep_info_cause_5、io_fastReplay_valid、io_revokeLastCycle。
    timing: |-
      当前拍组合输出；pipeOut 下一拍寄存 s3 修正值。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      资料合同未列 dcache fault/ECC 门控且 eccReplay 条件与资料/源码存在细化差异；向 owner 确认正式要求、dcacheReplay/dcacheError 合法时序与 denied 优先级；对照 NewLoadUnit.scala:1449-1512。
  - id: R-REG-001
    statement: |-
      pipeOutValid 异步高有效复位清 0；非复位时下一拍 = ~(kill | ~cancel_T) & pipeIn_valid。pipeOutBits 无复位分支，仅在时钟上升沿且 pipeIn_valid=1 时更新（即使 kill=1 或 cancel_T=0 也更新，pipeOutValid 同时为 0）；pipeIn_valid=0 时保持旧值；首次 pipeIn_valid=1 前值不确定（若定义 RANDOMIZE_REG_INIT 则随机初始化）。寄存字段：entrance、uop_exceptionVec_23/21/s3ExceptionVec_19/15/13/7/6/s3ExceptionVec_5/4/3、uop_trigger(原始 pipeIn 值)、vaddr/fullva/mask/paddr/tlbException_vaNeedExt/gpaddr/isForVSnonLeafPTE/mshrId/replayQueueIdx、cause_0..6(其中 cause_5 取修正 cause_5)/8..11、specialModeReplay、handledByMSHR、tlbId、tlbFull、causeOrR(修正值)、matchInvalid=s3MatchInvalid、shouldWakeup=s3ShouldWakeup、hasException=s3Exception、headAlwaysWriteback=s3Exception|s3MatchInvalid、writebackDependOnTail=s3ShouldWriteback&~s3Exception&~s3MatchInvalid、shouldRarViolation=s3RarViolation。pipeOut 不寄存 concat/tail 字段，也不导出 LoadStageIO 的其余字段（见 R-OBS-001）。
    precondition: |-
      时钟与复位按端口驱动；pipeIn_valid=0 时输出字段保持，读取需在首次 pipeIn_valid 之后。
    observation: |-
      io_pipeOut_valid 与全部 io_pipeOut_bits_* 字段。
    timing: |-
      时钟上升沿更新；pipeOutValid 异步复位；pipeOutBits 无复位。
    source: LoadUnitS3/LoadUnitS3.sv
    basis: inferred
    next_action: |-
      取得 owner 对 pipeOut 寄存字段、无复位值、空拍保持与 kill/cancel 时仍更新 bits 的确认；对照 NewLoadUnit.scala:1734-1754。
  - id: R-SPECIAL-001
    statement: |-
      资料 LoadUnitS3/design__load-s3.md §4（line 83）写 specialModeEligible = concat.valid & (cause3|cause5|cause6)，而 RTL LoadUnitS3.sv:898-901 与 NewLoadUnit.scala:1621 输出 io_lqWrite_bits_specialModeRequest = useS4HeadReplay ? concat.specialModeReplay : pipeIn.specialModeReplay；字段名、来源与条件均不一致，待设计 owner 确认。
    precondition: |-
      pipeIn_valid=1；concat.valid/causeOrR 与 head/tail specialModeReplay 不同组合。
    observation: |-
      io_lqWrite_bits_specialModeRequest（以及输入 pipeIn.specialModeReplay、concat.specialModeReplay）。
    timing: |-
      当前拍组合输出。
    source: LoadUnitS3/design__load-s3.md
    basis: open
    next_action: |-
      向设计 owner 确认 specialModeRequest 是否按 RTL 选择 tail/head specialModeReplay，并确认资料中 specialModeEligible 的含义/是否存在独立输出。
  - id: R-OBS-001
    statement: |-
      源码写者/读者与实际导出端口的三向核对发现：提取 DUT 省略或裁剪了若干源码字段/断言，正确性未建立，不得按现有端口缩小需求：(1) 无 pipeIn.ready/pipeOut.ready/lqWrite.ready 端口；(2) io_vldS3WakeUp_pdest=pipeIn.pdest[6:0]（源码 vldout.pdest/8 位上下文，位宽裁剪），且无 vldS3WakeUp.delay；(3) ldout_toRob 缺 lqIdx、isRVC、debugInfo.isPerfCnt/paddr/vaddr/perfDebugInfo/debug_seqNum；ldout_toIntRf 缺 isFromLoadUnit；(4) lqWrite 缺 uop_trigger、is128bit、elemIdx、mbIndex、reg_offset、elemIdxInsideVd 等；(5) fastReplay 仅导出部分 LoadStageIO 字段（缺 exceptionVec_21/13/5/4/3、uop_trigger、tlbException_vaNeedExt/isHyper、gpaddr、isForVSnonLeafPTE、pmp_mmio、nc、mmio、cause_*、specialModeReplay、handledByMSHR、troubleMaker、matchInvalid、shouldWakeup、shouldWriteback、dataInvalidSqIdx、addrInvalidSqIdx、tlbId、tlbFull、rr 标志等；Scala 将 cause 置 0 但未导出）；(6) pipeOut 缺 accessType、size、unalignHead、tlbException_isHyper、pmp_mmio、nc、mmio、dataInvalidSqIdx、addrInvalidSqIdx、troubleMaker、shouldWriteback 及 uop 的 robIdx/lqIdx/pdest/rfWen/fpWen/vecWen/v0Wen/isRVC/ftqPtr/ftqOffset/fuOpType/sqIdx 等；(7) exceptionInfo 缺 uopIdx/vl/vstart（Scala 常量 0）；rollback 缺 satpFlush/tracertlInfo/debug_runahead_checkpoint_id；(8) concat 输入缺 robIdx/lqIdx 等字段，导致 Scala XSError 的身份一致性检查无法在 DUT 内表达；Scala 的 prefetch assert 与 rr grant-without-marker XSError 未保留在生成 RTL；(9) rollback.level 1 位编码、isScalar=instrType[0]、entrance[1]/[3] 为 replay、C_DM=cause_6 等编码映射为从源码/RTL 推断。
    precondition: |-
      静态对照 LoadUnitS3/NewLoadUnit.scala 与 LoadUnitS3/LoadUnitS3.sv 端口清单；未执行 DUT。
    observation: |-
      实际导出端口清单（LoadUnitS3.sv:46-430）与 Scala 写者/读者位置（NewLoadUnit.scala:1304-1808）。
    timing: |-
      静态核对，不形成动态 PASS。
    source: LoadUnitS3/NewLoadUnit.scala
    basis: open
    next_action: |-
      向设计 owner 与消费者（ROB/RF/LQ/replay queue/S4/前端）确认各缺失字段/位宽裁剪是否需要、由谁承接或导出；确认编码映射与断言责任；确认前这些字段的正确性保持未证明。
checkpoints:
  - id: C-DOMAIN
    requirement: R-DOMAIN-001
    stimulus: |-
      复位后驱动合法 pipeIn/redirect/concat/fastReplay_ready 组合；覆盖 reset 异步清 pipeOutValid、首次 pipeIn_valid 前 pipeOutBits 未初始化、空拍保持、非法边界（prefetch/身份不一致/grant 无 marker）仅作为 open 记录不进入 PASS。
    observation: |-
      复位沿前后 io_pipeOut_valid 与首次 pipeIn_valid 前 pipeOutBits；全部 io_* 输出端口；无 ready 端口下的 valid 行为。
    comparison: |-
      按端口位宽与已确认合法域核对 pipeOutValid 复位/更新；未确认合法域项记录为 open 不作为 PASS；pipeOutBits 首拍前不比较。
  - id: C-KILL
    requirement: R-KILL-001
    stimulus: |-
      构造 redirect level=0/1、flag/value 同项与环比较、isFormer 不同组合的不同 robIdx；同时观察 kill 对 pipeOutValid 与 fastReplay_valid 的抑制及对同拍写回组合输出的不抑制。
    observation: |-
      当前拍组合输出（ldout/vldout/lqWrite/RF/rollback/fastReplay）与下一拍 io_pipeOut_valid。
    comparison: |-
      与独立 kill 公式比较并核对 kill 时 pipeOutValid/fastReplay_valid 被抑制、同拍写回输出不被 kill 抑制（按 RTL 推断，待 owner 确认）。
  - id: C-CANCEL
    requirement: R-CANCEL-001
    stimulus: |-
      驱动 unalignHead & unalignTailValid 同时有效/单独有效，以及标量 shouldWakeup=0/1、concat.shouldWakeup 不同组合与 instrType[0] 变化。
    observation: |-
      io_cancel、io_pipeOut_valid、io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_valid、四条 RF 写 valid、io_rollback_valid、io_lqWrite_bits_updateAddrValid。
    comparison: |-
      与独立 cancel/cancel_T 定义比较，核对 cancel 时无写回副作用、pipeOut 仅在 cancel_T=1 且 ~kill 时为 1；isScalar=instrType[0] 作为推断项记录。
  - id: C-CONCAT
    requirement: R-CONCAT-001
    stimulus: |-
      驱动 unalignConcat_valid 与 hasException/causeOrR 的不同组合（含两者独立、同时、均 0）及 head/tail 不同字段值，覆盖 exceptionVec_5/19、trigger、fullva/gpaddr/isForVSnonLeafPTE/vaNeedExt、vaddr/mask/paddr/schedIndex/entrance/cause_6。
    observation: |-
      io_ldout_toRob_bits_*、io_vldout_toRob_bits_*、io_lqWrite_bits_*、io_exceptionInfo_bits_* 与下一拍 io_pipeOut_bits_*。
    comparison: |-
      按 hasException 与 causeOrR 分离的字段来源表逐字段与独立预期比较，并核对 pipeOut 不混入 tail 字段、exceptionVec_5/19 合并与 s3Exception 计算分离。
  - id: C-WB
    requirement: R-WB-001
    stimulus: |-
      组合 pipeIn.shouldWriteback、dcacheFault/eccReplay、concat headAlwaysWriteback/writebackDependOnTail、vecWen、cancel_T 与异常输入；覆盖 uncacheReplay/ncReplay/pmp_mmio 对 debugInfo_isMMIO/isNCIO 的组合。
    observation: |-
      io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_bits_updateAddrValid、io_pipeOut_bits_headAlwaysWriteback/writebackDependOnTail/shouldWakeup/hasException。
    comparison: |-
      与独立写回武装公式比较并核对 ldout/vldout 互斥分流、异常 head 立即写回、无异常 head 依赖 tail、fault/ECC 门控，以及 ldout/vldout robIdx 直通与 ldout debugInfo_isMMIO/isNCIO 公式。
  - id: C-RFW
    requirement: R-RFW-001
    stimulus: |-
      独立组合 rfWen/fpWen/v0Wen/vecWen、shouldWakeup（含 concat.shouldWakeup）、cancel_T 与 8 位 pdest 不同取值（含高位 bit7 与低位）。
    observation: |-
      四条 RF 写 valid、io_vldS3WakeUp_wen/pdest[6:0]、io_ldout_toIntRf/FpRf_bits_pdest[7:0]、io_vldout_pdest[7:0]。
    comparison: |-
      与独立使能公式及 pdest 位宽裁剪预期逐项比较，并核对 RF 写不依赖 shouldWriteback；isFromLoadUnit 缺失保持 open。
  - id: C-LQ-1
    requirement: R-LQ-001
    stimulus: |-
      构造被接受/被反压/无 RR grant 的 fastReplay、cancel_T、concat.valid 与 hasException/causeOrR 不同组合、不同 LQ 字段来源输入（含 head/tail isHyper 差异）。
    observation: |-
      io_lqWrite_valid 与全部 io_lqWrite_bits_* 已导出字段。
    comparison: |-
      与独立 LQ 写条件（含 ~exception/~eccReplay/~cancel）及字段来源表逐字段比较（含 isHyper 取 head）；缺失 uop_trigger/is128bit 等字段保持 open。
  - id: C-LQ-2
    requirement: R-LQ-002
    stimulus: |-
      遍历不同 cause 单 bit/多 bit 优先级冲突、useS4HeadReplay=0/1 两侧 cause 差异、concat.cause_6 选择 mshrId/handledByMSHR、paddr[5] 合并选择、tlbId/tlbFull 选择。
    observation: |-
      io_lqWrite_bits_rep_info_* 全部输出，含 cause_7/cause_12 恒 0。
    comparison: |-
      与独立 one-hot 优先级编码（0>1>2>3>4>5>6>8>9>10>11）、bit7/12 恒 0、need_rep/last_beat/mshr_id/tlb_id/tlb_full/rep_from_unalign_head 预期比较。
  - id: C-REPLAY
    requirement: R-REPLAY-001
    stimulus: |-
      组合 shouldFastReplay、rrBankConflictFastReplay、grant、fastReplay_ready、kill、s3Exception/concat head exception、eccReplay 与 fastReplay 导出载荷字段不同取值。
    observation: |-
      io_fastReplay_valid、io_fastReplay_bits_* 已导出字段、io_lqWrite_valid。
    comparison: |-
      与独立 allowRR/fastReplay 公式及 head 载荷透传预期比较，并核对被接受 fastReplay 不写 LQ、被反压/无 grant 仍写 LQ；缺失载荷字段与 cause 清零保持 open。
  - id: C-REVOKE
    requirement: R-REVOKE-001
    stimulus: |-
      组合 s3Exception/causeOrR/eccReplay 与 concat hasException/causeOrR 的多种情形，以及 concat.valid=0/1、pipeIn_valid=0/1。
    observation: |-
      io_revokeLastCycle、io_revokeLastLastCycle。
    comparison: |-
      与独立两级 revoke 编码比较并核对互斥/同时置位情形及 pipeIn_valid=0 时仍由输入组合决定（按 RTL 推断）。
  - id: C-ROLLBACK
    requirement: R-ROLLBACK-001
    stimulus: |-
      组合 rarNukeQueryResp_valid/nuke、csrCtrl_ldldVioCheckEnable、pipeIn.matchInvalid、concat.matchInvalid/shouldRarViolation、s3Exception、cancel_T 与 level 相关输入。
    observation: |-
      io_rollback_valid、io_rollback_bits_ftqIdx_flag/value、ftqOffset、isRVC、level、robIdx_flag/value/isFormer。
    comparison: |-
      与独立 rollback 条件比较，核对 s3Exception 仅屏蔽 s3 侧、concat 侧不屏蔽、level=matchInvalid（含 concat 侧）、cancel_T 抑制 rollback；level 枚举映射与缺失字段保持 open。
  - id: C-EXCINFO
    requirement: R-EXCINFO-001
    stimulus: |-
      驱动 ldoutValid 相关条件（shouldWriteback/vecWen/cancel_T）、uncacheReplay/ncReplay 组合、s3/异常字段及 concat hasException 下 fullva/gpaddr/isForVSnonLeafPTE/vaNeedExt 差异、isHyper。
    observation: |-
      io_exceptionInfo_valid 与全部 io_exceptionInfo_bits_* 已导出字段。
    comparison: |-
      与独立有效条件（MMIO replay 排除）及字段来源表逐字段比较；uopIdx/vl/vstart 缺失保持 open。
  - id: C-FAULT
    requirement: R-FAULT-001
    stimulus: |-
      组合 csrCtrl_cacheErrorEnable、troubleMaker、dcacheDenied/Corrupt/Error/Replay（含 denied 与 corrupt 同时、已有 head 异常、concat head exception）、uop_trigger==1 与 shouldWakeup/shouldWriteback。
    observation: |-
      io_pipeOut_bits_uop_exceptionVec_5/19、cause_5、causeOrR、shouldWakeup、hasException；io_ldout_toRob_bits_exceptionVec_5/19；io_lqWrite_valid、io_lqWrite_bits_rep_info_cause_5、io_fastReplay_valid、io_revokeLastCycle。
    comparison: |-
      与独立 fault/ECC 门控预期比较，核对 denied 优先、eccReplay 含 concat head exception、cause_5/causeOrR 置位与 wakeup/writeback/LQ/fastReplay 屏蔽，并与资料冲突项分开记录；s3Exception 的 trigger==1 资料/RTL 冲突并列记录，owner 确认前不形成 PASS。
  - id: C-REG
    requirement: R-REG-001
    stimulus: |-
      连续多拍驱动 pipeIn_valid=1/0、kill=0/1、cancel_T=0/1、concat 与 s3 修正字段变化，并施加 reset；覆盖首次 pipeIn_valid 前 pipeOutBits 未初始化。
    observation: |-
      每拍 io_pipeOut_valid 与全部 io_pipeOut_bits_* 字段。
    comparison: |-
      与独立寄存模型比较下一拍 valid/字段及复位行为，核对 pipeOutBits 仅在 pipeIn_valid=1 更新（含 kill/cancel 时）、空拍保持旧值、首拍前不比较。
  - id: C-SPECIAL
    requirement: R-SPECIAL-001
    stimulus: |-
      构造 useS4HeadReplay（concat.valid & concat.causeOrR）与 head/tail specialModeReplay 不同取值，以及资料所述 cause3/5/6 组合。
    observation: |-
      io_lqWrite_bits_specialModeRequest。
    comparison: |-
      先记录资料与 RTL 两侧预期冲突；owner 确认前不形成 PASS。
  - id: C-OBS
    requirement: R-OBS-001
    stimulus: |-
      静态对照 LoadUnitS3/NewLoadUnit.scala 写者/读者字段与 LoadUnitS3/LoadUnitS3.sv:46-430 实际导出端口；逐项核对 OBS-01..OBS-15，不运行 DUT。
    observation: |-
      端口清单、缺失字段清单、位宽裁剪、断言/XSError 移除与编码映射表。
    comparison: |-
      对照观察精度表确认每项关闭条件/承接方/影响；未取得消费者合同或 owner 确认前保持 open，不作为 PASS，也不按现有端口缩小需求。
```
