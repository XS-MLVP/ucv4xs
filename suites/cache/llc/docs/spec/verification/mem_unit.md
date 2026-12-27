
# mem_unit 验证规格

## 范围、版本与阶段边界

本文件把当前设计规格 `docs/spec/design/mem_unit.md` 中的 9 个行为族、26 条 `FC-*` 要求和 26 个 `CK-*` 检查点展开为硬件事务场景、结果域矩阵、独立 oracle、完成义务与未证明范围。基线为香山公开主线 `public-9b0eeb0a5`、提交 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`、`DefaultConfig`；RTL 指纹与生成器信息以设计规格为准。

资料模式为 `derive`：`results/input_inventory.json` 的 `documents` 为空，没有独立接口、CHI 编码或微架构合同。因此本文件的 expected 与 oracle 均为 **inferred** characterization，关键合法域和外部协议条件保持 **open/gap**；没有 `confirmed` 要求，也不能从 RTL 或本文件自证硬件正确性。

本阶段只维护验证规格，不构建、不仿真、不填写尚未执行的 PASS/FAIL。后续真实运行结果必须使用本工作区的新构建、新结果目录、精确 nodeid、种子、波形与覆盖回执，不能沿用 `previous_project/` 的旧包、旧收据或旧 PASS。旧交付的 `INCOMPLETE`、旧失败、反例、排除项和 open 项保持其历史含义，不因本轮规格细化升级为 PASS。

## 行为划分与端口责任

全部时序以 `clock` 上升沿为采样沿，`reset` 为高有效异步复位。生产者与消费者只描述接口角色，不代表 MainPipe、NoC/Home 或 CHI 整机行为：

- MainPipe 驱动 `io_fromMainPipe_alloc_s4_*`、`io_fromMainPipe_alloc_s6_*`、`io_urgentRead_*`、`io_respInfo_0..15_*`，消费 `io_memInfo_0..15_*` 与 `io_bypassData_0/1_*`。
- NoC/Home 驱动 `io_snRxrsp_*`、`io_rnRxdat_*`、`io_rnRxrsp_*`、`io_txreq_ready`、`io_txdat_ready`，消费 `io_txreq_*` 与 `io_txdat_*`。
- `alloc_s4`/`alloc_s6` 和三类响应没有 ready/ack；只有 `io_urgentRead_ready`、`io_txreq_valid/ready`、`io_txdat_valid/ready` 形成显式握手或受理信号。

| 行为族 | 本层可观察责任 | 出域与承接 | 未证明 / 待确认 | 关联要求 |
|---|---|---|---|---|
| `FG-ALLOC` | `alloc_s4`/`alloc_s6` 在 `clock` 上升沿写入 16 槽，最低编号空槽优先；下一拍经 `memInfo` 观察 | MainPipe 负责生产可达性和满载/拒绝策略；本层不做反压 | 无 ready/ack；满载或 bypass 静默不写入的上游合同未确认（R-03）；空槽判定不包含同拍释放 | `FC-ALLOC-S6`, `FC-ALLOC-S4`, `FC-ALLOC-FULL`, `FC-ALLOC-SIMUL` |
| `FG-STATE` | 每槽 `s_issueReq`/`s_issueDat`/`w_datRsp`/`w_dbid`/`w_comp` 在分配、握手、响应、释放中的转移 | NoC/Home 保证合法响应与完成语义；MainPipe 承担上层回收 | 四个状态位不直接导出（OBS-04）；`0x1D` 与响应编码语义待确认（R-02/R-05） | `FC-STATE-ISSUEREQ`, `FC-STATE-ISSUEDAT`, `FC-STATE-WDATRSP`, `FC-STATE-WDBID`, `FC-STATE-WCOMP`, `FC-STATE-FREE-0X1D`, `FC-STATE-FREE-OTHER` |
| `FG-TXREQ` | `valid & w_datRsp & ~s_issueReq` 槽的 16 路轮询、`urgentRead` 直通覆盖、`respInfo` 组合阻塞与负载组装 | NoC 以 `io_txreq_ready` 接收；MainPipe 提供 `urgentRead`/`respInfo` | ready=0 的稳定性合同未确认（R-06）；`respInfo` 阻塞期间仲裁推进及复位期组合直通未确认（R-10/OBS-08） | `FC-TXREQ-ARB`, `FC-TXREQ-URGENT`, `FC-TXREQ-BLOCK`, `FC-TXREQ-STABLE` |
| `FG-TXDAT` | `valid & w_datRsp & opcode==0x1D & s_issueReq & w_dbid & ~s_issueDat` 槽的 16 路轮询与两拍数据输出 | NoC 以 `io_txdat_ready` 接收数据并回送响应 | 单次发送/无重传合同未确认（R-03/R-05）；内部拍有效集合无直接端口（OBS-05） | `FC-TXDAT-ARB`, `FC-TXDAT-HS` |
| `FG-RESP` | `snRxrsp`、`rnRxdat`、`rnRxrsp` 按槽身份与状态谓词匹配最低编号槽，更新状态、写拍或释放；未匹配无副作用 | NoC/Home 保证编码、身份唯一性和同拍合法性；本层只承担匹配与状态更新 | 响应编码语义、`resp[2]` 语义、重复 `reqID` 与同拍多响应无独立合同（R-05） | `FC-RESP-SN`, `FC-RESP-RNXDAT`, `FC-RESP-RNXRSP` |
| `FG-BYPASS` | `urgentRead` 或 s4 `0x04` 与同 `{tag,set}` 的有效 `0x1D` 槽或同拍 s6 `0x1D` 项冲突时，下一拍输出两拍旁路数据并抑制对应分配/请求 | MainPipe 消费旁路数据并完成归并；NoC 不接收该旁路请求 | 冲突键只含 `{tag,set}`（R-04）；`bypassData_1.dataID=2'h2` 与无 ready 脉冲语义未确认（R-08/OBS-06） | `FC-BYPASS-UR`, `FC-BYPASS-S4` |
| `FG-MEMINFO` | 16 组 `io_memInfo_i_*` 持续组合反映每槽 `valid/set/tag/opcode/reqID/w_datRsp` | MainPipe 作为消费者按合同采样 | 是否还需要 `bank/size/txnID/状态位/beatValids` 未确认（OBS-01..05/R-09） | `FC-MEMINFO` |
| `FG-RESET` | 高有效异步复位清空 16 槽、旁路寄存器和两个仲裁器状态；释放后可重新分配 | 上层负责复位时机、在途事务清理与外部取消语义 | 在途取消、生效沿和复位期间组合输出无独立合同（R-10/OBS-09） | `FC-RESET`, `FC-RESET-INFLIGHT` |
| `FG-CONTRACT` | 合法输入域、CHI opcode/响应编码、握手稳定性与身份唯一性等外部前提 | MainPipe、NoC/Home 与 CHI 接口负责人提供独立资料 | 无独立文档，不能从 RTL 推导 confirmed oracle（R-01/R-02/R-05/R-06） | `FC-LEGAL-DOMAIN` |

## 等价类、合法边界与关键历史

以下划分面向可区分正误的有限样本，不要求槽位、地址、数据与状态的全笛卡尔积。每个场景必须在硬件信号上完成刺激、观察和结清，测试 API 只可作为后续实现包装，不能代替本文件的端口与时间关系。

| 类/组合 ID | 合法前态与关键历史 | 合并/拆分依据 | 正确/代表性错误差异 | 对应场景/矩阵 | 状态 |
|---|---|---|---|---|---|
| `EQ-ALLOC-SLOT` | 复位释放；空槽、部分占用或空洞；单路 s4/s6 alloc | 最低编号空槽与字段直传是独立规则 | 错误取最高槽或固定槽时，`io_memInfo_*` 槽号和后续仲裁可见差异 | `S-ALLOC-S6`, `S-ALLOC-S4`, `S-ALLOC-SIMUL` | planned |
| `EQ-ALLOC-FULL` | 16 槽全满、仅 1 空槽、同拍释放+分配 | 满载、唯一空槽和同拍释放不可复用是三个边界 | 错误覆盖已有槽或同拍复用释放槽时，分配拍与下一拍 `memInfo` 可见差异 | `S-ALLOC-FULL`, `S-ALLOC-FREE-NEXT`, `S-ALLOC-ONLYONE` | planned |
| `EQ-STATE-SOURCE` | s4 输入状态与 s6 固定初值分别建立槽 | 来源不同导致 `s_issueDat/w_datRsp/w_dbid/w_comp` 初值不同 | 错误清零 s4 状态或 s6 不清旧状态时，后续候选与释放时机不同 | `S-STATE-ISSUEDAT-ALLOC`, `S-STATE-WDATRSP-ALLOC`, `S-STATE-WDBID-ALLOC`, `S-STATE-WCOMP-ALLOC` | planned |
| `EQ-STATE-REPLY` | `0x1D` 槽完成 txreq 后送 `snRxrsp`，opcode 取 `0x05/0x06/0x04/其他` | 三个已用编码对 `w_dbid/w_comp/txnID` 更新不同 | 错误映射在 txdat 候选、txdat `txnID` 与释放时机可见差异 | `S-STATE-WDBID-SN`, `S-STATE-WCOMP-SN`, `S-RESP-SN-05/06/04/OTHER` | planned |
| `EQ-STATE-RELEASE` | `0x1D` 槽五条件齐全、`rnRxrsp` 匹配、`rnRxdat resp[2]=0`，以及逐项缺条件对照 | 正常完成、协议响应、错误响应与不释放控制是不同结果域 | 错误提前/延后释放或漏释放时，下一拍 `memInfo.valid` 与后续仲裁可见差异 | `S-STATE-FREE-0X1D-5COND`, `S-STATE-FREE-0X1D-RNXRSP`, `S-STATE-FREE-0X1D-RNXDATERR`；同拍竞态 `S-STATE-FREE-0X1D-RACE` 保持 gap | planned + gap |
| `EQ-STATE-NON1D-FREE` | 非 `0x1D` `w_datRsp=1` 槽；真实 txreq 握手与 `urgentRead` 占用对照 | 非 `0x1D` 的释放/副作用与 `0x1D` 不同 | 错误无条件释放或设置 `s_issueReq` 时，下一拍 `valid`/txdat 可见差异 | `S-STATE-FREE-OTHER`, `S-STATE-ISSUEREQ-NON1D` | planned |
| `EQ-RESP-MATCH` | 三类响应的逐项匹配谓词；无匹配、`s_issueReq=0`、`w_datRsp=1` 对照 | 每个匹配字段可独立出错；重复 `reqID` 合法域未定 | 错误忽略 `opcode`/`txnID`/状态谓词时会误改或误释放非目标槽 | `S-RESP-SN-OTHER`, `S-RESP-RNXDAT-NOMATCH`, `S-RESP-RNXRSP`；重复 ID `S-RESP-SN-DUPID` 保持 gap | planned + gap |
| `EQ-RESP-RNXDAT` | `0x1D & ~w_datRsp` 槽，`resp[2]=1` 正序/乱序/重复与 `resp[2]=0` 错误响应 | 拍号由 `dataID[1]` 决定，双拍集合与到达顺序不同；错误响应属另一结果域 | 错误按到达序写拍、重复拍误判齐全或错误响应写数据时，`memInfo.w_datRsp` 与 txdat 两拍数据可见差异 | `S-STATE-WDATRSP-RNXDAT`, `S-RESP-RNXDAT-BEATS`, `S-RESP-RNXDAT-ORDER`, `S-RESP-RNXDAT-ERR` | planned |
| `EQ-TXREQ-ARB` | 多候选、空洞槽、无候选，`io_txreq_ready` 交替 0/1 | 候选筛选、轮询顺序和内部 `io_out_ready=1` 推进是独立规则 | 错误固定最低优先级或仅在 ready 时推进时，停顿/交替周期的选择序列不同 | `S-TXREQ-ARB`；停顿保持 `S-TXREQ-STABLE` 仅作 open characterization | planned + gap |
| `EQ-TXREQ-URGENT` | `urgentRead_valid` 有效/无效、非冲突直通、旁路、与 `bypass_s4` 同拍 | 直通、旁路和 s4 优先是不同历史；固定编码与透传字段分别核对 | 错误未抢占、编码错、ready 公式错或旁路仍发 txreq 时，`io_txreq_bits`/`io_urgentRead_ready`/旁路可见差异 | `S-TXREQ-URGENT-DIRECT`, `S-TXREQ-URGENT-READY`, `S-TXREQ-URGENT-BYPASS` | planned |
| `EQ-TXREQ-BLOCK` | 选中 `0x1D` 槽；`respInfo` 精确命中、逐字段否定、非 `0x1D` 与 `urgentRead` 对照 | 阻塞是五字段合取且作用域仅 `0x1D` | 错误过宽/过窄阻塞或阻塞 `urgentRead` 时，`io_txreq_valid` 与选择序列可见差异 | `S-TXREQ-BLOCK` | planned |
| `EQ-TXDAT` | 六条件候选与逐项缺条件；`ready=0/1` 交替与握手后保持 ready | 候选条件、ready 推进和单次发送是独立结果 | 错误候选过滤、ready=0 改变选择或握手后重复发送时，`io_txdat_valid/bits` 与握手计数可见差异 | `S-TXDAT-ARB`, `S-TXDAT-HS` | planned |
| `EQ-BYPASS` | 已缓冲单个/多个同 `{tag,set}` `0x1D` 槽或同拍 s6 `0x1D` 项；urgentRead 与 s4 `0x04` 触发 | 冲突键、最低槽、s6 索引（不要求可分配）与 s4 优先可独立出错 | 错误比较 `bank/off/size`、取最高槽、要求 `canAlloc_s6` 或 s4 让位时，`bypassData` 与 `ready` 可见差异 | `S-BYPASS-UR-BUFFERED`, `S-BYPASS-UR-LOWEST`, `S-BYPASS-UR-S6`, `S-BYPASS-UR-S4PRIO`, `S-BYPASS-S4-BUFFERED`, `S-BYPASS-S4-S6`；粒度 `S-BYPASS-ADDR-GAP` 保持 gap | planned + gap |
| `EQ-MEMINFO` | 分配、状态变化、响应、释放与未触及槽的连续序列 | 组合持续映射、字段完整和无串扰分别检查 | 错误延迟一拍、漏 `w_datRsp` 或槽间串扰时，逐拍 16 组 `memInfo` 可见差异 | `S-MEMINFO` | planned |
| `EQ-RESET` | 非空且输出活跃时异步复位；释放后重新分配与仲裁 | 清零范围、异步生效、仲裁初态与组合直通是不同结果域 | 错误同步复位、漏清旁路/仲裁时，复位期输出与释放后首选槽可见差异；组合直通与在途取消另立 gap | `S-RESET`；`S-RESET-URGENT`, `S-RESET-INFLIGHT` 仅作 open characterization | planned + gap |

## 类别 × 结果域矩阵

结果域只取本层适用项。`—` 表示该行为族在合同内不适用该结果域并注明原因；`planned` 是计划而非 PASS；`gap` 必须在 YAML 行的 `reason` 中写明缺口、关闭条件与承接方。

| 行为族 × 结果域 | 正常完成 | 边界与同拍竞争 | 错误/替代响应 | 背压停顿 | 旁路 / 请求遮蔽 | 复位 |
|---|---|---|---|---|---|---|
| `FG-ALLOC` | `planned`：`M-ALLOC-S6-SLOT`, `M-ALLOC-S4-SLOT`, `M-ALLOC-S6-DATA` | `planned`：`M-ALLOC-FULL-S6`, `M-ALLOC-FREE-NEXT-NOSAME`, `M-ALLOC-ONLYONE-S4`, `M-ALLOC-SIMUL-PAIR` | `—`（alloc 无响应/错误端口） | `—`（alloc 无 ready/背压端口） | `planned`：`M-BYPASS-S4-NOALLOC`, `M-BYPASS-UR-S6` | `planned`：`M-RESET-CLEAR`, `M-RESET-REALLOC` |
| `FG-STATE` | `planned`：`M-STATE-ISSUEREQ-SET`, `M-STATE-ISSUEDAT-HS`, `M-STATE-WDATRSP-DONE`, `M-STATE-WDBID-05`, `M-STATE-WCOMP-05`, `M-FREE-0X1D-COMPLETE` | `planned`：`M-FREE-0X1D-NOREALLOC`, `M-ALLOC-SIMUL-FIELDS` | `planned`：`M-FREE-0X1D-RNXDATERR`, `M-STATE-WCOMP-06`, `M-FREE-OTHER-NORESP`；`gap`：`M-FREE-0X1D-RACE` | `planned`：`M-STATE-ISSUEREQ-URGENT`, `M-FREE-OTHER-URGENT` | `planned`：`M-TXREQ-BLOCK-SCOPE` | `planned`：`M-RESET-CLEAR` |
| `FG-TXREQ` | `planned`：`M-TXREQ-ARB-ROTATE`, `M-TXREQ-ARB-FIELDS`, `M-TXREQ-URGENT-ENCODING`, `M-TXREQ-URGENT-FIELDS` | `planned`：`M-TXREQ-ARB-CAND`, `M-TXREQ-ARB-NOCAND` | `planned`：`M-TXREQ-BLOCK-MATCH`, `M-TXREQ-BLOCK-MISMATCH`, `M-TXREQ-BLOCK-RELEASE` | `planned`：`M-TXREQ-ARB-INTERNAL-ADV`；`gap`：`M-TXREQ-STABLE-GAP` | `planned`：`M-TXREQ-URGENT-OVERRIDE`, `M-TXREQ-URGENT-NOSIDE`, `M-TXREQ-BLOCK-URGENT`, `M-TXREQ-URGENT-DIRECT` | `planned`：`M-RESET-ARB`；`gap`：`M-RESET-URGENT-COMB` |
| `FG-TXDAT` | `planned`：`M-TXDAT-ARB-FIELDS`, `M-TXDAT-HS-ONCE`, `M-TXDAT-HS-ADVANCE` | `planned`：`M-TXDAT-ARB-CAND`, `M-TXDAT-ARB-NOCAND` | `—`（txdat 无错误响应端口） | `planned`：`M-TXDAT-ARB-HOLD`, `M-TXDAT-HS-READY0` | `—`（数据通道无请求遮蔽；旁路见 FG-BYPASS） | `planned`：`M-RESET-OUTPUTS` |
| `FG-RESP` | `planned`：`M-RESP-SN-05-DBID`, `M-RESP-SN-06-DBID`, `M-RESP-SN-04-COMP`, `M-RESP-RNXDAT-BEAT0`, `M-RESP-RNXDAT-BEAT1` | `planned`：`M-RESP-RNXDAT-REV`, `M-RESP-RNXDAT-DUP`；`gap`：`M-RESP-SN-DUPID` | `planned`：`M-RESP-RNXDAT-ERR`, `M-RESP-RNXRSP-MATCH`, `M-RESP-SN-OTHER` | `—`（响应输入无 ready/背压） | `planned`：`M-RESP-SN-NEED-SISSUEREQ`, `M-RESP-RNXDAT-NOMATCH`, `M-RESP-RNXRSP-NOMATCH` | `planned`：`M-RESET-CLEAR` |
| `FG-BYPASS` | `planned`：`M-BYPASS-UR-FIELDS`, `M-BYPASS-S4-DATA` | `planned`：`M-BYPASS-UR-LOWEST`, `M-BYPASS-UR-S6-FULL`, `M-BYPASS-S4-S6-FULL`, `M-BYPASS-ADDR-SAME-SETDIFFBANK`；`gap`：`M-BYPASS-ADDR-GAP` | `—`（旁路输出无响应/错误端口） | `—`（bypassData 单拍且无 ready） | `planned`：`M-BYPASS-UR-S4PRIO`, `M-BYPASS-UR-NOTXREQ`, `M-BYPASS-UR-NON1D` | `planned`：`M-RESET-OUTPUTS` |
| `FG-MEMINFO` | `planned`：`M-MEMINFO-ALLOC`, `M-MEMINFO-STATE`, `M-MEMINFO-FREE`, `M-MEMINFO-UNCHANGED` | `planned`：`M-MEMINFO-UNCHANGED` | `—`（只读状态输出） | `—`（组合输出无 ready） | `—`（不适用） | `planned`：`M-RESET-CLEAR` |
| `FG-RESET` | `planned`：`M-RESET-REALLOC` | `planned`：`M-RESET-ARB` | `—`（复位无错误响应域） | `—`（不适用） | `planned`：`M-RESET-OUTPUTS` | `planned`：`M-RESET-CLEAR`；`gap`：`M-RESET-URGENT-COMB`, `M-RESET-INFLIGHT-GAP` |
| `FG-CONTRACT` | `gap`：`M-LEGAL-DOMAIN-GAP` | `gap`：`M-LEGAL-DOMAIN-GAP` | `gap`：`M-LEGAL-DOMAIN-GAP` | `gap`：`M-LEGAL-DOMAIN-GAP` | `gap`：`M-LEGAL-DOMAIN-GAP` | `gap`：`M-LEGAL-DOMAIN-GAP` |

## 独立 oracle 与正负对照

所有 oracle 均为 **inferred**（`document_mode=derive`，无独立合同），后续实现必须将其标注为 characterization，并从输入侧事务账本、固定映射表、协议不变量或独立参考算法计算 expected，不能读取 DUT 内部或 actual 反推答案。独立资料提供并重启盘点后，必须重新核对 oracle 独立性、合法域和所有受影响场景。

| oracle ID | 来源与适用域 | 身份与粒度映射 | 计划实现位置 | 代表性错误算法与区分样本 | 状态 / 待确认 |
|---|---|---|---|---|---|
| `ORA-ALLOC` | `docs/spec/design/mem_unit.md` 分配与同拍优先级；当前 `inputs/rtl/MemUnit.sv` SHA-256 `90a9d9fe...` | 槽号是物理索引 0..15，不是架构身份；地址身份为 `{tag[26:0], set[12:0]}`；数据为 2×256 位 | 根级 `model.py` 独立 16 槽占用账本；候选实现位置，本轮不执行 | 错误取最高空槽、空槽顺序反、同拍复用释放槽；样本 `M-ALLOC-S6-SLOT`, `M-ALLOC-FREE-NEXT-NOSAME` | inferred；R-03 与合法域 open |
| `ORA-STATE` | 同上，状态转移、释放与响应章节 | 事务身份由输入 `task_reqID/task_txnID/task_dbID` 建立；槽状态为 5 位账本 | 根级 `model.py` 独立状态账本；候选实现位置，本轮不执行 | 错误让 `0x06` 置 `w_comp`、txreq 握手无条件释放、以到达序代替 `dataID` 写拍；样本 `M-STATE-WCOMP-06`, `M-FREE-OTHER-TXREQ` | inferred；R-02 编码语义 open |
| `ORA-ARB` | 同上，txreq/urgentRead/respInfo 章节；`FastArbiter_119.sv` | 候选身份为槽号加当前任务字段；轮询顺序按槽索引；数据通道独立 | 根级 `model.py` 独立轮询仲裁与阻塞谓词模型；候选实现位置，本轮不执行 | 错误固定最低优先级、仅在外部 ready 时推进、阻塞过宽；样本 `M-TXREQ-ARB-ROTATE`, `M-TXREQ-BLOCK-MISMATCH` | inferred；R-06/R-07 open |
| `ORA-TXDAT` | 同上，txdat 与握手副作用章节；`FastArbiter_121.sv` | 拍号由 `dataID[1]` 映射 `data_0/data_1`；每拍 256 位；任务字段逐项透传 | 独立 txdat 候选/仲裁模型与握手计数；本轮不执行 | 错误忽略 `w_dbid`、包含 `s_issueDat` 候选、握手后重复发送；样本 `M-TXDAT-ARB-CAND`, `M-TXDAT-HS-ONCE` | inferred；R-03/R-05 open |
| `ORA-RESP` | 同上，响应与释放章节 | 响应身份用 `txnID` 对 `task_reqID`；拍号用 `dataID[1]`；`resp[2]` 区分写拍与错误释放 | 独立响应匹配与数据拍账本；本轮不执行 | 错误让 `0x04` 置 `w_dbid`、`rnRxdat` 不检查 `opcode==0x1D`、错误响应仍写数据；样本 `M-RESP-SN-04-NODBID`, `M-RESP-RNXDAT-ERR` | inferred；R-02/R-05 open |
| `ORA-BYPASS` | 同上，旁路规则与冲突索引章节 | 冲突键为 40 位 `{tag,set}`（推断不含 `bank/off/size`）；数据整拍复制；`bypassData_1.dataID=2'h2` | 独立冲突表、最低索引与 s4 优先模型；本轮不执行 | 错误按 bank 比较、取最高冲突槽、要求 `canAlloc_s6`、s4 让位 urgentRead；样本 `M-BYPASS-UR-LOWEST`, `M-BYPASS-UR-S6-FULL`, `M-BYPASS-UR-S4PRIO` | inferred；R-04/R-08 open |
| `ORA-MEMINFO` | 同上，`memInfo` 映射与端口章节 | 16 槽逐组 6 个导出字段，组合反映当前寄存器 | 独立 16 槽账本生成 6 字段视图；本轮不执行 | 错误寄存延迟一拍、漏 `w_datRsp`、槽间串扰；样本 `M-MEMINFO-STATE`, `M-MEMINFO-UNCHANGED` | inferred；OBS-01..05/R-09 open |
| `ORA-RESET` | 同上，时钟复位章节与两仲裁器复位段 | 全 16 槽、旁路寄存器与两仲裁器轮询状态 | 独立复位模型预测全零槽与仲裁初态；本轮不执行 | 错误同步复位、漏清旁路寄存器/仲裁器；样本 `M-RESET-CLEAR`, `M-RESET-ARB` | inferred；R-10 open |
| `ORA-CONTRACT` | 无独立资料（`results/input_inventory.json` `documents={}`） | 不适用 | 无 | 不适用（缺合同） | open / gap；R-01/R-02 |

## 未分类与未确认项

以下项目在独立资料到位前不归入 `na` 或 `out-of-domain`，也不作为已确认合法域；它们必须保留为 `gap`/`deferred` 或 open characterization，并进入后续报告：

| 未分类项 | 当前影响 | 关闭条件 | 承接方 |
|---|---|---|---|
| `U-01` `io_txreq_ready=0` 多拍停顿 | 不能判定 valid/bits 保持还是允许轮转，也不能从轮转推断协议缺陷 | 提供 CHI/NoC ready-valid 与仲裁公平合同，建立保持/重试判据 | NoC/CHI 接口负责人 |
| `U-02` 在途事务遇 `reset` | 不能把寄存器清零等同于完整取消/完成语义 | 确认复位生效沿、在途终态和释放后重用规则 | LLC/MainPipe 接口负责人 |
| `U-03` alloc/urgentRead/响应合法域与 CHI opcode | 当前所有合法域、编码映射和 `resp[2]` 语义仅为 RTL 推断 | 提供启动前独立接口文档与 CHI 编码表并重启盘点 | MainPipe/NoC/CHI 接口负责人 |
| `U-04` 同 `reqID` 多槽与未知响应 | 重复身份命中最低槽的行为及可达性未确认 | 定义身份唯一性、重复响应与未知响应处置 | NoC/Home 接口负责人 |
| `U-05` 同拍多响应命中同槽 | `rnRxrsp` 与 `rnRxdat(resp[2]=1)` 等组合的优先级和合法性未确认 | 定义同拍响应许可与优先级 | NoC、Home、CHI 接口负责人 |
| `U-06` 旁路冲突键粒度 | 当前 `{tag,set}` 不含 `bank/off/size`，不同粒度可能被合并 | 确认冲突键与生产可达条件 | MainPipe 接口负责人 |
| `U-07` 复位期间 `urgentRead` 组合直通 | 组合路径未受 reset 门控，输入静默要求未确认 | 明确复位期间输入静默和组合输出要求 | MainPipe/LLC 接口负责人 |
| `U-08` OBS-01..09 观察精度缺口 | `txreq` 悬空字段、`memInfo` 缺字段、状态位和 `beatValids` 无直接观察 | 取得消费者合同和必要导出路径；不足部分保留上层承接 | MainPipe/NoC/验证环境 |

## 硬件事务、合法前态与 completion 约定

- **分配事务**：MainPipe 在 `clock` 上升沿以 `io_fromMainPipe_alloc_s6_valid=1` 或 `io_fromMainPipe_alloc_s4_valid=1` 驱动一拍；无 ready/ack，持续高电平会每拍重新尝试。合法前态由槽占用、s6/s4 优先级和 `bypass_s4` 共同决定；下一拍观察 16 组 `io_memInfo_*`，后续经 txreq/txdat/bypass 结清字段和数据。
- **txreq 握手**：NoC 在 `clock` 上升沿采样 `io_txreq_valid && io_txreq_ready`；`io_txreq_bits` 当拍组合有效。`urgentRead` 占用时按 `io_urgentRead_ready` 判定受理，不把 `io_txreq_valid` 单独当作槽的签发副作用。
- **txdat 握手**：NoC 在 `clock` 上升沿采样 `io_txdat_valid && io_txdat_ready`；`io_txdat_ready=0` 时不推进仲裁，不把组合 valid 当作发送完成。
- **响应事件**：NoC/Home 在上升沿采样 `io_snRxrsp_valid`、`io_rnRxdat_valid`、`io_rnRxrsp_valid`，无 ready；匹配身份、槽状态、opcode 和拍号后更新槽，下一拍或后续仲裁/释放中核对副作用。
- **旁路事件**：冲突当拍寄存，下一拍 `io_bypassData_0/1_valid=1` 且只持续一拍；无 ready。`io_bypassData_0` 无 dataID，`io_bypassData_1.dataID=2'h2`，两拍数据必须逐位核对。
- **memInfo 与 respInfo**：`io_memInfo_i_*` 是组合输出，无握手；`io_respInfo_0..15_*` 是 level 输入，组合参与 `io_txreq_valid` 阻塞。每个场景都要写明发送端、DUT 端口、前态/生效条件、采样沿、接收端观察点和 completion。
- **completion**：每个 active/planned 场景必须同时核对目标输出/状态和禁止副作用，并在有界窗口内确认无额外请求、重复发送、错误释放或残留槽；只看到场景标签、覆盖 bin 或退出码不算完成。

## 大空间划分与抽样理由

- **槽号空间（16 槽）**：定向覆盖最低/最高槽、单个空洞、15/16 满载、仅 1 空槽、同拍释放与分配、旁路多冲突槽的最低索引与槽 15 回绕；不枚举全部 2^16 占用组合。
- **地址空间（40 位 `{tag,set}` + `bank/off/size`）**：定向覆盖 `{tag,set}` 全等、set/tag 单比特不同、同 `{tag,set}` 不同 `bank/off/size` 的推断冲突边界；大空间在推断合法域内按固定种子抽样，不穷举。`FC-LEGAL-DOMAIN` open，抽样不扩大非法域。
- **数据空间（2×256 位）**：定向使用全 0/全 1、单比特走位、两拍互异且可区分的模式确认拍映射与逐位透传；随机只补充字段空间。
- **CHI opcode / 响应域**：定向覆盖设计规格引用的关键值 `0x1D`、`0x04`、`0x05`、`0x06`、`0x07`、`0x26`，并以 `0x00/0x01/0x7F` 等其他值作为负对照；完整编码表缺失时按 `M-LEGAL-DOMAIN-GAP` 保留。
- **状态位与并发**：按来源和完成谓词枚举有意义子集（s4 四位状态组合、s6 固定初值、txreq/txdat 握手、snRxrsp 各 opcode、rnRxdat 拍序、rnRxrsp、完成条件逐项缺失）；高风险 pairwise 覆盖同拍 s6+s4、同拍释放+分配、urgentRead+bypass_s4、respInfo+仲裁、双响应同槽，不要求全笛卡尔积。

## 场景与行为矩阵

```yaml
kind: verification
dut: mem_unit
behavior_matrix:
  - id: M-ALLOC-S6-SLOT
    scenario: S-ALLOC-S6
    checkpoint: CK-ALLOC-S6
    outcome: 空缓冲 s6 分配在最低编号空槽 0 落位，其余 15 槽保持空
    status: planned
  - id: M-ALLOC-S6-FIELDS
    scenario: S-ALLOC-S6
    checkpoint: CK-ALLOC-S6
    outcome: memInfo 槽 0 逐字段反射 set/tag/opcode/reqID 且 w_datRsp=1
    status: planned
  - id: M-ALLOC-S6-PAYLOAD
    scenario: S-ALLOC-S6
    checkpoint: CK-ALLOC-S6
    outcome: 后续 txreq/txdat 或旁路读取时任务字段与两拍数据逐位等于 s6 输入
    status: planned
  - id: M-ALLOC-S6-COUNT
    scenario: S-ALLOC-S6
    checkpoint: CK-ALLOC-S6
    outcome: 单次 s6 alloc 恰接受 1 项，无重复槽或额外槽写入
    status: planned
  - id: M-ALLOC-S6-DATA
    scenario: S-ALLOC-S6
    checkpoint: CK-ALLOC-S6
    outcome: s6 接受的全零/全一/单比特两拍数据经 txreq 与 txdat 逐位透传
    status: planned
  - id: M-ALLOC-S4-SLOT
    scenario: S-ALLOC-S4
    checkpoint: CK-ALLOC-S4
    outcome: 非 bypass 的 s4 分配在最低编号空槽落位并反射 set/tag/opcode/reqID
    status: planned
  - id: M-ALLOC-S4-FORCED
    scenario: S-ALLOC-S4
    checkpoint: CK-ALLOC-S4
    outcome: txreq 输出 s4 强制字段 size=6/order=0/expCompAck=0/allowRetry=1/memAttr*=0/snpAttr=0
    status: planned
  - id: M-ALLOC-S4-STATE
    scenario: S-ALLOC-S4
    checkpoint: CK-ALLOC-S4
    outcome: s4 输入的 s_issueDat/w_datRsp/w_dbid/w_comp 决定初始状态，s_issueReq 恒为 0
    status: planned
  - id: M-ALLOC-S4-DATA
    scenario: S-ALLOC-S4
    checkpoint: CK-ALLOC-S4
    outcome: s4 分配 beatValids<=0 且不清数据，残留数据可经 0x1D 旁路观察（inferred）
    status: planned
  - id: M-ALLOC-FULL-S6
    scenario: S-ALLOC-FULL
    checkpoint: CK-ALLOC-FULL
    outcome: 16 槽全满时 s6 alloc 不分配且 16 槽字段保持不变
    status: planned
  - id: M-ALLOC-FULL-S4
    scenario: S-ALLOC-FULL
    checkpoint: CK-ALLOC-FULL
    outcome: 16 槽全满时 s4 alloc 不分配且 16 槽字段保持不变
    status: planned
  - id: M-ALLOC-FULL-COUNT
    scenario: S-ALLOC-FULL
    checkpoint: CK-ALLOC-FULL
    outcome: 满载并重发 alloc 后仍为 16 个有效项，无覆盖或重复
    status: planned
  - id: M-ALLOC-FREE-NEXT-NOSAME
    scenario: S-ALLOC-FREE-NEXT
    checkpoint: CK-ALLOC-FULL
    outcome: 同拍被 txreq 释放的槽当拍仍计占用，s6 alloc 当拍不分配
    status: planned
  - id: M-ALLOC-FREE-NEXT-LATER
    scenario: S-ALLOC-FREE-NEXT
    checkpoint: CK-ALLOC-FULL
    outcome: 下一拍被释放槽进入空槽向量并接收 s6 alloc
    status: planned
  - id: M-ALLOC-ONLYONE-S6
    scenario: S-ALLOC-ONLYONE
    checkpoint: CK-ALLOC-FULL
    outcome: 仅剩 1 个空槽时 s6 占用该槽
    status: planned
  - id: M-ALLOC-ONLYONE-S4
    scenario: S-ALLOC-ONLYONE
    checkpoint: CK-ALLOC-FULL
    outcome: 同拍 s4 因 freeVec_s4 为空静默不分配且不覆盖 s6
    status: planned
  - id: M-ALLOC-SIMUL-PAIR
    scenario: S-ALLOC-SIMUL
    checkpoint: CK-ALLOC-SIMUL
    outcome: 同拍 s6/s4 分落最低与次低空槽且互不覆盖
    status: planned
  - id: M-ALLOC-SIMUL-FIELDS
    scenario: S-ALLOC-SIMUL
    checkpoint: CK-ALLOC-SIMUL
    outcome: 两槽字段与状态分别对应 s6 与 s4 输入
    status: planned
  - id: M-ALLOC-SIMUL-HOLE
    scenario: S-ALLOC-SIMUL
    checkpoint: CK-ALLOC-SIMUL
    outcome: 空槽不连续时两路仍取各自最低可用空槽
    status: planned
  - id: M-STATE-ISSUEREQ-SET
    scenario: S-STATE-ISSUEREQ-SET
    checkpoint: CK-STATE-ISSUEREQ
    outcome: 0x1D 槽 txreq 握手后置 s_issueReq，下一拍仍存活且不再作为 txreq 候选
    status: planned
  - id: M-STATE-ISSUEREQ-REALLOC
    scenario: S-STATE-ISSUEREQ-SET
    checkpoint: CK-STATE-ISSUEREQ
    outcome: 释放后再分配清 s_issueReq=0，不继承旧 txdat 资格
    status: planned
  - id: M-STATE-ISSUEREQ-NON1D
    scenario: S-STATE-ISSUEREQ-NON1D
    checkpoint: CK-STATE-ISSUEREQ
    outcome: 非 0x1D 槽 txreq 握手不置 s_issueReq 且下一拍释放
    status: planned
  - id: M-STATE-ISSUEREQ-URGENT
    scenario: S-STATE-ISSUEREQ-URGENT
    checkpoint: CK-STATE-ISSUEREQ
    outcome: urgentRead 占用 txreq 的握手不改变仲裁槽状态、不置 s_issueReq
    status: planned
  - id: M-STATE-ISSUEDAT-HS
    scenario: S-STATE-ISSUEDAT-TX
    checkpoint: CK-STATE-ISSUEDAT
    outcome: txdat 握手当拍置 s_issueDat，下一拍该槽不再出现在 txdat 候选
    status: planned
  - id: M-STATE-ISSUEDAT-FREE
    scenario: S-STATE-ISSUEDAT-TX
    checkpoint: CK-STATE-ISSUEDAT
    outcome: 其余完成条件就绪时 txdat 握手后下一拍释放
    status: planned
  - id: M-STATE-ISSUEDAT-S4
    scenario: S-STATE-ISSUEDAT-ALLOC
    checkpoint: CK-STATE-ISSUEDAT
    outcome: s4 分配按 state_s_issueDat 设置初值并决定 txdat 候选资格
    status: planned
  - id: M-STATE-ISSUEDAT-S6
    scenario: S-STATE-ISSUEDAT-ALLOC
    checkpoint: CK-STATE-ISSUEDAT
    outcome: s6 分配清 s_issueDat=0，恢复 txdat 候选资格
    status: planned
  - id: M-STATE-WDATRSP-S6
    scenario: S-STATE-WDATRSP-ALLOC
    checkpoint: CK-STATE-WDATRSP
    outcome: s6 分配后 memInfo.w_datRsp=1
    status: planned
  - id: M-STATE-WDATRSP-S4
    scenario: S-STATE-WDATRSP-ALLOC
    checkpoint: CK-STATE-WDATRSP
    outcome: s4 分配后 memInfo.w_datRsp 等于 state_w_datRsp 输入
    status: planned
  - id: M-STATE-WDATRSP-WAIT
    scenario: S-STATE-WDATRSP-RNXDAT
    checkpoint: CK-STATE-WDATRSP
    outcome: 单拍 rnRxdat 后 w_datRsp 保持 0
    status: planned
  - id: M-STATE-WDATRSP-DONE
    scenario: S-STATE-WDATRSP-RNXDAT
    checkpoint: CK-STATE-WDATRSP
    outcome: 双拍齐全后 w_datRsp=1 并进入 txreq 候选
    status: planned
  - id: M-STATE-WDATRSP-DUP
    scenario: S-STATE-WDATRSP-RNXDAT
    checkpoint: CK-STATE-WDATRSP
    outcome: 重复同一 dataID[1] 拍不置双拍齐全，w_datRsp 保持 0
    status: planned
  - id: M-STATE-WDBID-05
    scenario: S-STATE-WDBID-SN
    checkpoint: CK-STATE-WDBID
    outcome: snRxrsp 0x05 置 w_dbid=1 并进入 txdat 候选
    status: planned
  - id: M-STATE-WDBID-06
    scenario: S-STATE-WDBID-SN
    checkpoint: CK-STATE-WDBID
    outcome: snRxrsp 0x06 置 w_dbid=1 并进入 txdat 候选
    status: planned
  - id: M-STATE-WDBID-04
    scenario: S-STATE-WDBID-SN
    checkpoint: CK-STATE-WDBID
    outcome: snRxrsp 0x04 不置 w_dbid，槽不进入 txdat 候选
    status: planned
  - id: M-STATE-WDBID-OTHER
    scenario: S-STATE-WDBID-SN
    checkpoint: CK-STATE-WDBID
    outcome: snRxrsp 其他 opcode 不改变 w_dbid 与候选资格
    status: planned
  - id: M-STATE-WDBID-S4
    scenario: S-STATE-WDBID-ALLOC
    checkpoint: CK-STATE-WDBID
    outcome: s4 分配按 state_w_dbid 决定 txdat 候选资格
    status: planned
  - id: M-STATE-WDBID-S6
    scenario: S-STATE-WDBID-ALLOC
    checkpoint: CK-STATE-WDBID
    outcome: s6 分配清 w_dbid=0，需 snRxrsp 0x05/0x06 后置位
    status: planned
  - id: M-STATE-WCOMP-05
    scenario: S-STATE-WCOMP-SN
    checkpoint: CK-STATE-WCOMP
    outcome: snRxrsp 0x05 置 w_comp=1，五条件齐全后下一拍释放
    status: planned
  - id: M-STATE-WCOMP-04
    scenario: S-STATE-WCOMP-SN
    checkpoint: CK-STATE-WCOMP
    outcome: snRxrsp 0x04 置 w_comp=1，五条件齐全后下一拍释放
    status: planned
  - id: M-STATE-WCOMP-06
    scenario: S-STATE-WCOMP-SN
    checkpoint: CK-STATE-WCOMP
    outcome: snRxrsp 0x06 不置 w_comp，缺 w_comp 不释放
    status: planned
  - id: M-STATE-WCOMP-OTHER
    scenario: S-STATE-WCOMP-SN
    checkpoint: CK-STATE-WCOMP
    outcome: snRxrsp 其他 opcode 不置 w_comp，缺 w_comp 不释放
    status: planned
  - id: M-STATE-WCOMP-S4
    scenario: S-STATE-WCOMP-ALLOC
    checkpoint: CK-STATE-WCOMP
    outcome: s4 分配按 state_w_comp 决定释放
    status: planned
  - id: M-STATE-WCOMP-S6
    scenario: S-STATE-WCOMP-ALLOC
    checkpoint: CK-STATE-WCOMP
    outcome: s6 分配清 w_comp=0，缺 w_comp 不释放
    status: planned
  - id: M-FREE-0X1D-COMPLETE
    scenario: S-STATE-FREE-0X1D-5COND
    checkpoint: CK-STATE-FREE-0X1D
    outcome: 0x1D 槽五完成条件齐全后下一拍 valid=0
    status: planned
  - id: M-FREE-0X1D-ARB-GONE
    scenario: S-STATE-FREE-0X1D-5COND
    checkpoint: CK-STATE-FREE-0X1D
    outcome: 释放后该槽不再进入 txreq 或 txdat 仲裁
    status: planned
  - id: M-FREE-0X1D-PARTIAL
    scenario: S-STATE-FREE-0X1D-5COND
    checkpoint: CK-STATE-FREE-0X1D
    outcome: 缺任一完成条件时槽保持有效不释放
    status: planned
  - id: M-FREE-0X1D-RNXRSP
    scenario: S-STATE-FREE-0X1D-RNXRSP
    checkpoint: CK-STATE-FREE-0X1D
    outcome: 匹配 rnRxrsp 的 ~w_datRsp 0x1D 槽下一拍释放
    status: planned
  - id: M-FREE-0X1D-RNXRSP-NOMATCH
    scenario: S-STATE-FREE-0X1D-RNXRSP
    checkpoint: CK-STATE-FREE-0X1D
    outcome: rnRxrsp txnID 不匹配或谓词不满足时无副作用
    status: planned
  - id: M-FREE-0X1D-NOREALLOC
    scenario: S-STATE-FREE-0X1D-RNXRSP
    checkpoint: CK-STATE-FREE-0X1D
    outcome: 同拍释放出的槽当拍不接收新分配
    status: planned
  - id: M-FREE-0X1D-RNXDATERR
    scenario: S-STATE-FREE-0X1D-RNXDATERR
    checkpoint: CK-STATE-FREE-0X1D
    outcome: rnRxdat resp[2]=0 匹配槽下一拍释放且不产生 txreq/txdat
    status: planned
  - id: M-FREE-0X1D-RACE
    scenario: S-STATE-FREE-0X1D-RACE
    checkpoint: CK-STATE-FREE-0X1D
    outcome: 同拍 rnRxrsp 与 rnRxdat(resp[2]=1) 命中同槽的释放归属
    status: gap
    reason: 缺同拍多响应生产可达性与终态合同（R-05）；关闭条件为 NoC/Home 明确同拍许可和优先级并重启盘点；承接方为 NoC/Home 与 CHI 接口负责人；当前只记录 4 值参考模型实测，不判 PASS/FAIL
  - id: M-FREE-OTHER-TXREQ
    scenario: S-STATE-FREE-OTHER
    checkpoint: CK-STATE-FREE-OTHER
    outcome: 非 0x1D 槽真正 txreq 握手后下一拍 valid=0
    status: planned
  - id: M-FREE-OTHER-NOISSUE
    scenario: S-STATE-FREE-OTHER
    checkpoint: CK-STATE-FREE-OTHER
    outcome: 非 0x1D 槽握手后不置 s_issueReq 且无 txdat 候选
    status: planned
  - id: M-FREE-OTHER-URGENT
    scenario: S-STATE-FREE-OTHER
    checkpoint: CK-STATE-FREE-OTHER
    outcome: urgentRead 占用 txreq 的握手不释放非 0x1D 槽
    status: planned
  - id: M-FREE-OTHER-NORESP
    scenario: S-STATE-FREE-OTHER
    checkpoint: CK-STATE-FREE-OTHER
    outcome: 非 0x1D 槽不因 rnRxdat/rnRxrsp 匹配条件被释放
    status: planned
  - id: M-TXREQ-ARB-CAND
    scenario: S-TXREQ-ARB
    checkpoint: CK-TXREQ-ARB
    outcome: 仅 valid&w_datRsp&~s_issueReq 的槽进入 txreq 候选
    status: planned
  - id: M-TXREQ-ARB-ROTATE
    scenario: S-TXREQ-ARB
    checkpoint: CK-TXREQ-ARB
    outcome: 多候选轮询选择与独立 RR 模型逐拍一致
    status: planned
  - id: M-TXREQ-ARB-FIELDS
    scenario: S-TXREQ-ARB
    checkpoint: CK-TXREQ-ARB
    outcome: io_txreq_bits 逐字段等于被选槽任务字段
    status: planned
  - id: M-TXREQ-ARB-INTERNAL-ADV
    scenario: S-TXREQ-ARB
    checkpoint: CK-TXREQ-ARB
    outcome: io_txreq_ready=0 时因 io_out_ready=1 仍每拍推进轮询（记录 R-06 行为）
    status: planned
  - id: M-TXREQ-ARB-NOCAND
    scenario: S-TXREQ-ARB
    checkpoint: CK-TXREQ-ARB
    outcome: 无 txreq 候选时 io_txreq_valid=0
    status: planned
  - id: M-TXREQ-URGENT-OVERRIDE
    scenario: S-TXREQ-URGENT-DIRECT
    checkpoint: CK-TXREQ-URGENT
    outcome: urgentRead 有效且非 bypass 时优先驱动 io_txreq 输出
    status: planned
  - id: M-TXREQ-URGENT-ENCODING
    scenario: S-TXREQ-URGENT-DIRECT
    checkpoint: CK-TXREQ-URGENT
    outcome: urgentRead txreq 固定编码 chiOpcode=0x04/size=6/allowRetry=1/order=0/expCompAck=0/memAttr*=0/snpAttr=0
    status: planned
  - id: M-TXREQ-URGENT-FIELDS
    scenario: S-TXREQ-URGENT-DIRECT
    checkpoint: CK-TXREQ-URGENT
    outcome: urgentRead 的 set/bank/tag/tgtID/srcID/txnID/pCrdType 透传到 io_txreq_bits
    status: planned
  - id: M-TXREQ-URGENT-NOSIDE
    scenario: S-TXREQ-URGENT-DIRECT
    checkpoint: CK-TXREQ-URGENT
    outcome: urgentRead 占用 txreq 不产生仲裁槽的 s_issueReq 或释放副作用
    status: planned
  - id: M-TXREQ-URGENT-DIRECT
    scenario: S-TXREQ-URGENT-DIRECT
    checkpoint: CK-TXREQ-URGENT
    outcome: 空缓冲时 urgentRead 直接驱动 txreq 输出与 ready，撤销后输出归零且不写入任何槽
    status: planned
  - id: M-TXREQ-URGENT-READY-IDLE
    scenario: S-TXREQ-URGENT-READY
    checkpoint: CK-TXREQ-URGENT
    outcome: urgentRead_valid=0 时 io_urgentRead_ready 仍等于 io_txreq_ready
    status: planned
  - id: M-TXREQ-URGENT-READY-DIRECT
    scenario: S-TXREQ-URGENT-READY
    checkpoint: CK-TXREQ-URGENT
    outcome: bypass_ur=0 且 urgentRead_valid=1 时 io_urgentRead_ready 等于 io_txreq_ready
    status: planned
  - id: M-TXREQ-URGENT-BYPASS-NOTXREQ
    scenario: S-TXREQ-URGENT-BYPASS
    checkpoint: CK-TXREQ-URGENT
    outcome: bypass_ur=1 时 urgentRead 不经 txreq 发送
    status: planned
  - id: M-TXREQ-URGENT-BYPASS-READY
    scenario: S-TXREQ-URGENT-BYPASS
    checkpoint: CK-TXREQ-URGENT
    outcome: bypass_ur=1 且 bypass_s4=0 时 io_urgentRead_ready=1
    status: planned
  - id: M-TXREQ-URGENT-BYPASS-S4
    scenario: S-TXREQ-URGENT-BYPASS
    checkpoint: CK-TXREQ-URGENT
    outcome: bypass_ur 与 bypass_s4 同拍时 io_urgentRead_ready=0
    status: planned
  - id: M-TXREQ-BLOCK-MATCH
    scenario: S-TXREQ-BLOCK
    checkpoint: CK-TXREQ-BLOCK
    outcome: respInfo 精确命中时 0x1D 仲裁输出被压住，io_txreq_valid=0
    status: planned
  - id: M-TXREQ-BLOCK-MISMATCH
    scenario: S-TXREQ-BLOCK
    checkpoint: CK-TXREQ-BLOCK
    outcome: respInfo 任一限定字段不满足时不阻塞 txreq
    status: planned
  - id: M-TXREQ-BLOCK-SCOPE
    scenario: S-TXREQ-BLOCK
    checkpoint: CK-TXREQ-BLOCK
    outcome: respInfo 阻塞只作用于 0x1D 选中槽，非 0x1D 槽不被阻塞
    status: planned
  - id: M-TXREQ-BLOCK-URGENT
    scenario: S-TXREQ-BLOCK
    checkpoint: CK-TXREQ-BLOCK
    outcome: respInfo 阻塞不影响 urgentRead 直通
    status: planned
  - id: M-TXREQ-BLOCK-ADVANCE
    scenario: S-TXREQ-BLOCK
    checkpoint: CK-TXREQ-BLOCK
    outcome: 阻塞期间 txreqArb 仍每拍推进选择
    status: planned
  - id: M-TXREQ-BLOCK-RELEASE
    scenario: S-TXREQ-BLOCK
    checkpoint: CK-TXREQ-BLOCK
    outcome: 阻塞撤销后 io_txreq_valid 恢复
    status: planned
  - id: M-TXREQ-STABLE-GAP
    scenario: S-TXREQ-STABLE
    checkpoint: CK-TXREQ-STABLE
    outcome: ready=0 多拍期间 txreq valid/bits 的保持行为
    status: gap
    reason: 缺 io_txreq_ready=0 期间 valid/bits 保持合同（R-06）；关闭条件为 NoC/CHI 明确 ready-valid 稳定与重试规则并重启盘点；承接方为 NoC/CHI 接口负责人；当前仅记录停顿序列，不判 PASS/FAIL
  - id: M-TXDAT-ARB-CAND
    scenario: S-TXDAT-ARB
    checkpoint: CK-TXDAT-ARB
    outcome: 仅 valid&w_datRsp&opcode=0x1D&s_issueReq&w_dbid&~s_issueDat 的槽进入 txdat 候选
    status: planned
  - id: M-TXDAT-ARB-ROTATE
    scenario: S-TXDAT-ARB
    checkpoint: CK-TXDAT-ARB
    outcome: 多候选轮询选择与独立 RR 模型一致
    status: planned
  - id: M-TXDAT-ARB-HOLD
    scenario: S-TXDAT-ARB
    checkpoint: CK-TXDAT-ARB
    outcome: io_txdat_ready=0 期间选择与负载保持
    status: planned
  - id: M-TXDAT-ARB-FIELDS
    scenario: S-TXDAT-ARB
    checkpoint: CK-TXDAT-ARB
    outcome: io_txdat_bits 任务字段与两拍数据等于被选槽
    status: planned
  - id: M-TXDAT-ARB-NOCAND
    scenario: S-TXDAT-ARB
    checkpoint: CK-TXDAT-ARB
    outcome: 无 txdat 候选时 io_txdat_valid=0
    status: planned
  - id: M-TXDAT-HS-ONCE
    scenario: S-TXDAT-HS
    checkpoint: CK-TXDAT-HS
    outcome: 握手槽只发送一次，不重复出现在 io_txdat
    status: planned
  - id: M-TXDAT-HS-ADVANCE
    scenario: S-TXDAT-HS
    checkpoint: CK-TXDAT-HS
    outcome: 握手置 s_issueDat=1 推进完成条件，其余就绪时下一拍释放
    status: planned
  - id: M-TXDAT-HS-READY0
    scenario: S-TXDAT-HS
    checkpoint: CK-TXDAT-HS
    outcome: io_txdat_ready=0 期间不置 s_issueDat 且无 txdat 握手
    status: planned
  - id: M-RESP-SN-05-DBID
    scenario: S-RESP-SN-05
    checkpoint: CK-RESP-SN
    outcome: snRxrsp 0x05 置 w_dbid=1、txnID 更新为 dbID 并进入 txdat 候选
    status: planned
  - id: M-RESP-SN-05-COMP
    scenario: S-RESP-SN-05
    checkpoint: CK-RESP-SN
    outcome: snRxrsp 0x05 置 w_comp=1，其余条件齐全时下一拍释放
    status: planned
  - id: M-RESP-SN-05-NOMATCH
    scenario: S-RESP-SN-05
    checkpoint: CK-RESP-SN
    outcome: txnID 不匹配的 snRxrsp 0x05 无状态或候选副作用
    status: planned
  - id: M-RESP-SN-06-DBID
    scenario: S-RESP-SN-06
    checkpoint: CK-RESP-SN
    outcome: snRxrsp 0x06 置 w_dbid=1、txnID 更新为 dbID 并进入 txdat 候选
    status: planned
  - id: M-RESP-SN-06-NOCOMP
    scenario: S-RESP-SN-06
    checkpoint: CK-RESP-SN
    outcome: snRxrsp 0x06 不置 w_comp，缺 w_comp 时不释放
    status: planned
  - id: M-RESP-SN-04-COMP
    scenario: S-RESP-SN-04
    checkpoint: CK-RESP-SN
    outcome: snRxrsp 0x04 仅置 w_comp=1，不改变 w_dbid 与 txnID
    status: planned
  - id: M-RESP-SN-04-NODBID
    scenario: S-RESP-SN-04
    checkpoint: CK-RESP-SN
    outcome: snRxrsp 0x04 不使 w_dbid=0 的槽进入 txdat 候选
    status: planned
  - id: M-RESP-SN-OTHER
    scenario: S-RESP-SN-OTHER
    checkpoint: CK-RESP-SN
    outcome: snRxrsp 其他 opcode 不改变 w_dbid/w_comp/txnID 与候选
    status: planned
  - id: M-RESP-SN-NEED-SISSUEREQ
    scenario: S-RESP-SN-OTHER
    checkpoint: CK-RESP-SN
    outcome: s_issueReq=0 的同 reqID 槽不被 snRxrsp 匹配
    status: planned
  - id: M-RESP-SN-DUPID
    scenario: S-RESP-SN-DUPID
    checkpoint: CK-RESP-SN
    outcome: 同 reqID 多槽时 snRxrsp 最低编号槽匹配
    status: gap
    reason: 缺同 reqID 多槽匹配合法域与最低槽命中合同（R-05）；关闭条件为 NoC/Home 明确身份唯一性和重复响应处置并重启盘点；承接方为 NoC/Home 接口负责人；当前不构造未确认域激励
  - id: M-RESP-RNXDAT-BEAT0
    scenario: S-RESP-RNXDAT-BEATS
    checkpoint: CK-RESP-RNXDAT
    outcome: dataID[1]=0 的 rnRxdat 拍写入 data_0 且单拍后 w_datRsp 保持 0
    status: planned
  - id: M-RESP-RNXDAT-BEAT1
    scenario: S-RESP-RNXDAT-BEATS
    checkpoint: CK-RESP-RNXDAT
    outcome: dataID[1]=1 的 rnRxdat 拍写入 data_1，双拍齐全后 w_datRsp=1
    status: planned
  - id: M-RESP-RNXDAT-DATA
    scenario: S-RESP-RNXDAT-BEATS
    checkpoint: CK-RESP-RNXDAT
    outcome: 最终 txdat 两拍数据与 rnRxdat 逐拍输入逐位一致
    status: planned
  - id: M-RESP-RNXDAT-REV
    scenario: S-RESP-RNXDAT-ORDER
    checkpoint: CK-RESP-RNXDAT
    outcome: 乱序 dataID[1]=1 后 0 仍映射到对应拍并置 w_datRsp
    status: planned
  - id: M-RESP-RNXDAT-DUP
    scenario: S-RESP-RNXDAT-ORDER
    checkpoint: CK-RESP-RNXDAT
    outcome: 重复同一 dataID[1] 拍不使双拍齐全
    status: planned
  - id: M-RESP-RNXDAT-ERR
    scenario: S-RESP-RNXDAT-ERR
    checkpoint: CK-RESP-RNXDAT
    outcome: rnRxdat resp[2]=0 匹配槽下一拍释放且不写数据
    status: planned
  - id: M-RESP-RNXDAT-NOMATCH
    scenario: S-RESP-RNXDAT-NOMATCH
    checkpoint: CK-RESP-RNXDAT
    outcome: rnRxdat txnID 不匹配/opcode!=0x1D/w_datRsp=1 时无副作用
    status: planned
  - id: M-RESP-RNXRSP-MATCH
    scenario: S-RESP-RNXRSP
    checkpoint: CK-RESP-RNXRSP
    outcome: 匹配 rnRxrsp 的 ~w_datRsp 0x1D 槽下一拍 valid=0
    status: planned
  - id: M-RESP-RNXRSP-NOMATCH
    scenario: S-RESP-RNXRSP
    checkpoint: CK-RESP-RNXRSP
    outcome: rnRxrsp 不匹配或谓词不满足时无副作用
    status: planned
  - id: M-BYPASS-UR-VALID
    scenario: S-BYPASS-UR-BUFFERED
    checkpoint: CK-BYPASS-UR
    outcome: 冲突当拍寄存，下一拍 bypassData_0/1_valid 同拍有效且仅一拍
    status: planned
  - id: M-BYPASS-UR-FIELDS
    scenario: S-BYPASS-UR-BUFFERED
    checkpoint: CK-BYPASS-UR
    outcome: 旁路 txnID=urgentRead txnID、opcode=0x04、两拍数据来自冲突缓冲槽
    status: planned
  - id: M-BYPASS-UR-B1DATAID
    scenario: S-BYPASS-UR-BUFFERED
    checkpoint: CK-BYPASS-UR
    outcome: bypassData_1.dataID 固定 2'h2 且 bypassData_0 无 dataID
    status: planned
  - id: M-BYPASS-UR-NOTXREQ
    scenario: S-BYPASS-UR-BUFFERED
    checkpoint: CK-BYPASS-UR
    outcome: 触发旁路的 urgentRead 不经 txreq 发送
    status: planned
  - id: M-BYPASS-UR-NONCONFLICT
    scenario: S-BYPASS-UR-BUFFERED
    checkpoint: CK-BYPASS-UR
    outcome: 非 0x1D 缓冲槽或 {tag,set} 不同不触发旁路，urgentRead 仍经 txreq
    status: planned
  - id: M-BYPASS-UR-LOWEST
    scenario: S-BYPASS-UR-LOWEST
    checkpoint: CK-BYPASS-UR
    outcome: 多冲突缓冲槽时旁路数据源取最低编号冲突槽
    status: planned
  - id: M-BYPASS-UR-NON1D
    scenario: S-BYPASS-UR-LOWEST
    checkpoint: CK-BYPASS-UR
    outcome: 同 {tag,set} 但非 0x1D 的缓冲槽不构成旁路冲突
    status: planned
  - id: M-BYPASS-UR-S6
    scenario: S-BYPASS-UR-S6
    checkpoint: CK-BYPASS-UR
    outcome: 无缓冲冲突且同拍 s6 0x1D 同 {tag,set} 时旁路取 s6 两拍数据
    status: planned
  - id: M-BYPASS-UR-S6-FULL
    scenario: S-BYPASS-UR-S6
    checkpoint: CK-BYPASS-UR
    outcome: 满缓冲时仅同拍 s6 冲突仍触发旁路（不要求 canAlloc_s6）
    status: planned
  - id: M-BYPASS-UR-S4PRIO
    scenario: S-BYPASS-UR-S4PRIO
    checkpoint: CK-BYPASS-UR
    outcome: bypass_s4 与 bypass_ur 同拍时 s4 优先取数据与 txnID，urgentRead_ready=0
    status: planned
  - id: M-BYPASS-S4-NOALLOC
    scenario: S-BYPASS-S4-BUFFERED
    checkpoint: CK-BYPASS-S4
    outcome: s4 0x04 与缓冲 0x1D 冲突时不分配新槽
    status: planned
  - id: M-BYPASS-S4-DATA
    scenario: S-BYPASS-S4-BUFFERED
    checkpoint: CK-BYPASS-S4
    outcome: 旁路输出 s4 txnID/opcode=0x04 与最低冲突槽两拍数据，valid 仅一拍
    status: planned
  - id: M-BYPASS-S4-NOCONFLICT
    scenario: S-BYPASS-S4-BUFFERED
    checkpoint: CK-BYPASS-S4
    outcome: 无同 {tag,set} 的 0x1D 冲突时 s4 正常分配且无旁路
    status: planned
  - id: M-BYPASS-S4-S6
    scenario: S-BYPASS-S4-S6
    checkpoint: CK-BYPASS-S4
    outcome: 同拍 s6 0x1D 同 {tag,set} 冲突时 s4 旁路取 s6 数据且不分配
    status: planned
  - id: M-BYPASS-S4-S6-FULL
    scenario: S-BYPASS-S4-S6
    checkpoint: CK-BYPASS-S4
    outcome: 满缓冲仅 s6 冲突时仍触发 s4 旁路（不要求 canAlloc_s6）
    status: planned
  - id: M-BYPASS-ADDR-SAME-SETDIFFBANK
    scenario: S-BYPASS-ADDR
    checkpoint: CK-BYPASS-S4
    outcome: 同 {tag,set} 不同 bank/off/size 的 0x1D 槽按 40 位 {tag,set} 判冲突（推断行为）
    status: planned
  - id: M-BYPASS-ADDR-GAP
    scenario: S-BYPASS-ADDR-GAP
    checkpoint: CK-BYPASS-S4
    outcome: 冲突比较是否应含 bank/off/size 的粒度边界
    status: gap
    reason: 缺旁路冲突键粒度与同 {tag,set} 不同 bank 并发可达性合同（R-04）；关闭条件为 MainPipe 明确冲突键和地址粒度并重启盘点；承接方为 MainPipe 接口负责人；当前只记录推断行为，不判 PASS/FAIL
  - id: M-MEMINFO-ALLOC
    scenario: S-MEMINFO
    checkpoint: CK-MEMINFO
    outcome: 分配后下一拍 memInfo 对应槽 valid 与新字段正确
    status: planned
  - id: M-MEMINFO-STATE
    scenario: S-MEMINFO
    checkpoint: CK-MEMINFO
    outcome: w_datRsp 等状态变化逐拍反映到 memInfo
    status: planned
  - id: M-MEMINFO-FREE
    scenario: S-MEMINFO
    checkpoint: CK-MEMINFO
    outcome: 释放后下一拍 memInfo.valid=0
    status: planned
  - id: M-MEMINFO-UNCHANGED
    scenario: S-MEMINFO
    checkpoint: CK-MEMINFO
    outcome: 未涉及的 14/15 组 memInfo 逐拍保持，无串槽
    status: planned
  - id: M-RESET-CLEAR
    scenario: S-RESET
    checkpoint: CK-RESET
    outcome: 复位期间 16 槽 valid/字段/状态/数据/beatValids 与旁路寄存器全清 0
    status: planned
  - id: M-RESET-OUTPUTS
    scenario: S-RESET
    checkpoint: CK-RESET
    outcome: 复位期间 memInfo.valid/io_txdat_valid/bypassData_*_valid=0
    status: planned
  - id: M-RESET-ARB
    scenario: S-RESET
    checkpoint: CK-RESET
    outcome: 复位清两个仲裁器轮询状态，释放后多候选从最低编号重新开始
    status: planned
  - id: M-RESET-REALLOC
    scenario: S-RESET
    checkpoint: CK-RESET
    outcome: 复位释放后重新分配与仲裁行为正常
    status: planned
  - id: M-RESET-URGENT-COMB
    scenario: S-RESET-URGENT
    checkpoint: CK-RESET
    outcome: 复位期间 urgentRead 组合直通下的 txreq_valid/ready 行为
    status: gap
    reason: 缺复位期间 urgentRead 输入静默要求与组合直通合同（R-10）；关闭条件为 MainPipe/LLC 明确复位期输入和输出语义并重启盘点；承接方为 MainPipe/LLC 接口负责人；当前仅记录 txreq_valid/ready 实测
  - id: M-RESET-INFLIGHT-GAP
    scenario: S-RESET-INFLIGHT
    checkpoint: CK-RESET-INFLIGHT
    outcome: 在途事务遇复位的取消终态与生效沿
    status: gap
    reason: 缺在途事务复位取消、终态与生效沿合同（R-10）；关闭条件为 LLC/MainPipe 明确在途取消和释放后重用规则并重启盘点；承接方为 LLC/MainPipe 接口负责人；当前仅记录 characterization，不判 PASS
  - id: M-LEGAL-DOMAIN-GAP
    scenario: S-LEGAL-DOMAIN
    checkpoint: CK-LEGAL-DOMAIN
    outcome: alloc/urgentRead/响应接口与 CHI 编码的合法输入域
    status: gap
    reason: 缺独立接口文档与 CHI 编码表（R-01/R-02）；关闭条件为用户提供启动前独立资料并重启盘点后复核全部合法域与 oracle；承接方为 MainPipe、NoC/Home 与 CHI 接口负责人；当前不扩大非法输入域
scenarios:
  - id: S-ALLOC-S6
    requirement: FC-ALLOC-S6
    stimulus: 复位释放后空缓冲（16 槽 valid=0）；MainPipe 在 io_fromMainPipe_alloc_s6_* 以 valid=1 单拍驱动可区分的 set/tag/bank/off/reqID/txnID/dbID/chiOpcode/size/CHI 属性及两拍 data_0/data_1；同拍 io_fromMainPipe_alloc_s4_valid=0、io_urgentRead_valid=0 且响应通道静默；时钟上升沿采样分配，下一拍观察 16 组 io_memInfo_*，后续经仲裁或旁路读取负载
    expected: 槽 0 的 io_memInfo_0_valid=1 且 set/tag/opcode/reqID 等于输入、w_datRsp=1；其余 15 槽 valid=0；后续被仲裁或旁路读取时任务字段与两拍数据逐位一致；单次 alloc 恰产生 1 个有效槽
    oracle: inferred：独立 16 槽占用账本按最低编号空槽与字段直传预测槽号/字段/数据；依据 docs/spec/design/mem_unit.md 的 derived 规格，非独立接口合同（FC-LEGAL-DOMAIN open）
    completion: 在分配后下一拍核对 16 组 memInfo 与输入一致，并在有界窗口内经后续 txreq/txdat 或旁路核对任务字段与两拍数据；确认无其他槽被占用
    status: active
  - id: S-ALLOC-S4
    requirement: FC-ALLOC-S4
    stimulus: 复位释放后空缓冲；MainPipe 在 io_fromMainPipe_alloc_s4_* 以 valid=1 单拍驱动 chiOpcode!=0x04 且与有效槽无 {tag,set} 冲突的 set/tag/bank/reqID/txnID 与四个状态位，逐组遍历 state_s_issueDat/state_w_datRsp/state_w_dbid/state_w_comp 的边界组合；s6/urgentRead/响应静默；上升沿采样，下一拍与后续观察 io_memInfo_* 与输出
    expected: 最低编号空槽反射 s4 的 set/tag/opcode/reqID；txreq 强制 size=6/order=0/expCompAck=0/allowRetry=1/memAttr*=0/snpAttr=0；s_issueReq=0，s_issueDat/w_datRsp/w_dbid/w_comp 等于 s4 输入；beatValids<=0 且不清原有数据（残留数据可经 0x1D 旁路观察）
    oracle: inferred：独立事务模型按 s4 输入与固定默认编码表推算槽字段、状态初值与数据保持；依据 derived 设计规格
    completion: 对每个状态组合观察下一拍 memInfo 与后续候选/释放差异；在无冲突控制下确认 s4 强制字段且无旁路；有界窗口内无其它槽变化
    status: active
  - id: S-ALLOC-FULL
    requirement: FC-ALLOC-FULL
    stimulus: 复位释放后经 16 次 s6 alloc 填满全部 16 槽（两拍数据与字段互异），随后在 io_fromMainPipe_alloc_s6_valid=1 与 io_fromMainPipe_alloc_s4_valid=1 同时或分别驱动新的可区分任务一拍；观察 io_memInfo_0..15
    expected: 16 槽仍全部有效且字段/数据保持填满时的内容；新的 s6/s4 均未写入任何槽，无覆盖、无重复事务；有效项计数保持 16
    oracle: inferred：独立 16 槽占用账本在当前 buffer_valid 全 1 时拒绝 alloc，不覆盖已占用槽
    completion: 核对分配前后 16 组 memInfo 逐字段相同且有效计数为 16；确认后续仲裁观察不到新事务；有界窗口内无变化
    status: active
  - id: S-ALLOC-FREE-NEXT
    requirement: FC-ALLOC-FULL
    stimulus: 15 槽由 s4 0x1D state_w_datRsp=0 占用，1 槽由 s6 非 0x1D w_datRsp=1 占用使全满；在 NoC 侧使 io_txreq_valid=1 且 io_txreq_ready=1 握手释放该非 0x1D 槽的同一拍，MainPipe 驱动 io_fromMainPipe_alloc_s6_valid=1 新任务；下一拍再驱动 s6 alloc；逐拍观察 memInfo
    expected: 同拍 buffer_valid 仍全 1，s6 当拍不分配且不覆盖；下一拍被释放槽 valid=0 后才接收新 s6 任务，槽号等于该释放槽
    oracle: inferred：独立占用账本按空槽判定只读当前 buffer_valid 预测当拍拒绝、下一拍接收
    completion: 观察同拍无新槽写入、下一拍新事务落到被释放的槽；确认 15 个原占用槽不被覆盖
    status: active
  - id: S-ALLOC-ONLYONE
    requirement: FC-ALLOC-FULL
    stimulus: 15 槽被占用，仅余 1 个最低可用空槽；同拍驱动 io_fromMainPipe_alloc_s6_valid=1 与 io_fromMainPipe_alloc_s4_valid=1（s4 无 bypass_s4 冲突）；观察下一拍与后续 memInfo
    expected: s6 占用该唯一空槽，s4 因 freeVec_s4 排除 s6 槽后为空而静默不分配；无槽被覆盖，s4 任务未进入缓冲
    oracle: inferred：独立占用账本按同拍 s6 先占、s4 取排除后空槽预测
    completion: 核对 s6 落到唯一空槽且 s4 输入不产生第二个槽或覆盖；有界窗口内无额外分配
    status: active
  - id: S-ALLOC-SIMUL
    requirement: FC-ALLOC-SIMUL
    stimulus: 空缓冲（并另构造既有占用槽造成空洞的前态）下，同拍驱动互异的 io_fromMainPipe_alloc_s6_valid=1 与 io_fromMainPipe_alloc_s4_valid=1（s4 chiOpcode!=0x04，无旁路）；s6/s4 字段与状态位可区分；观察下一拍 memInfo 与后续输出
    expected: s6 分配到当前最低编号空槽，s4 分配到排除 s6 槽后的最低编号空槽，两槽号互异且字段分别等于各自输入；不覆盖已有占用槽
    oracle: inferred：独立占用账本按同拍双分配规则预测两槽号与各自字段
    completion: 核对两槽同时有效、槽号与字段归属正确，且无第三个槽变化；对空缓冲与含空洞两种前态分别完成观察
    status: active
  - id: S-STATE-ISSUEREQ-SET
    requirement: FC-STATE-ISSUEREQ
    stimulus: s6 分配 0x1D 槽（w_datRsp=1、w_dbid=w_comp=s_issueReq=s_issueDat=0）；让 NoC 在 io_txreq_valid=1 时于某上升沿给出 io_txreq_ready=1 完成真实 txreq 握手；随后经响应完成并释放该槽，再 s6 分配同槽 0x1D；逐拍观察 memInfo、io_txreq、io_txdat
    expected: 握手后下一拍该 0x1D 槽仍 valid，不再作为 txreq 候选（不重复 txreq），并因 s_issueReq=1 具备进入 txdat 候选的条件；释放重分配后 s_issueReq 清 0，不继承旧 txdat 资格
    oracle: inferred：独立状态账本仅在真正 txreq 握手且选中槽 opcode=0x1D 时置 s_issueReq，重分配清 0
    completion: 观察到握手后槽存活且排除于 txreq 选择；经后续 snRxrsp 满足 w_dbid 后观察其进入 txdat 候选；重分配后确认不出现旧状态延续
    status: active
  - id: S-STATE-ISSUEREQ-NON1D
    requirement: FC-STATE-ISSUEREQ
    stimulus: s6 分配非 0x1D 槽（w_datRsp=1，可进入 txreq 候选）；NoC 完成一次 txreq 握手；观察下一拍 memInfo、后续 txreq/txdat
    expected: 非 0x1D 槽 txreq 握手后不置 s_issueReq，并在下一拍 valid=0 释放；后续不出现该槽的 txdat
    oracle: inferred：独立状态账本按非 0x1D 的签发即完成规则预测下一拍释放且无 txdat
    completion: 观察到握手后下一拍 valid=0 且没有任何后续该槽请求/数据；有界窗口内不再出现
    status: active
  - id: S-STATE-ISSUEREQ-URGENT
    requirement: FC-STATE-ISSUEREQ
    stimulus: 缓冲一个可仲裁的 0x1D 槽（w_datRsp=1）作为对照；MainPipe 拉高 io_urgentRead_valid=1（{tag,set} 不与缓冲槽冲突，bypass_ur=0）且 NoC 使 io_txreq_ready=1 形成上升沿握手；随后撤销 urgentRead 并完成一次正常 txreq 握手；观察槽状态与候选
    expected: urgentRead 占用 txreq 的那次握手不给仲裁槽置 s_issueReq、不释放槽、不改变其状态；撤销后正常 txreq 握手才产生该槽的 s_issueReq
    oracle: inferred：独立状态账本区分 urgentRead 直通与仲裁槽握手，前者无槽副作用
    completion: 确认 urgentRead 握手期间槽保持 txreq 候选并仍有效；撤销后正常握手出现预期状态推进
    status: active
  - id: S-STATE-ISSUEDAT-TX
    requirement: FC-STATE-ISSUEDAT
    stimulus: 构造 0x1D 槽并使其满足 valid、w_datRsp=1、s_issueReq=1、w_dbid=1、w_comp=1、s_issueDat=0（txdat 候选，完成条件仅差 s_issueDat）；NoC 在 io_txdat_valid=1 时给出 io_txdat_ready=1 完成一次握手；观察下一拍 memInfo/txdat
    expected: 握手当拍把该槽 s_issueDat 置 1，下一拍该槽不再出现在 txdat 候选且不重复发送；因其余完成条件已就绪，五条件齐全后下一拍 valid 清 0
    oracle: inferred：独立状态账本在 txdat 握手时置 s_issueDat 并检查完成谓词
    completion: 核对握手后无重复 txdat，且该槽按完成谓词下一拍释放；有界窗口内不再仲裁
    status: active
  - id: S-STATE-ISSUEDAT-ALLOC
    requirement: FC-STATE-ISSUEDAT
    stimulus: s4 分配 0x1D 槽，分别取 state_s_issueDat=1 与 0、state_w_datRsp=1；完成 txreq 握手并送 io_snRxrsp 0x06 置 w_dbid，观察是否出现 txdat 候选；另将 state_s_issueDat=1 的 s4 槽释放后用 s6 分配 0x1D 并重复流程；逐拍观察 memInfo/txdat
    expected: s4 分配按 state_s_issueDat 设置初值：=1 时即使其余 txdat 条件满足也不进入 txdat 候选，=0 时进入；s6 分配清 s_issueDat=0，使其可进入 txdat 候选
    oracle: inferred：独立状态账本按分配来源初始化 s_issueDat（s4 取输入、s6 清 0）并预测候选资格
    completion: 两种 s4 取值与 s6 清除各完成一次候选对照，确认只有 s_issueDat=0 时出现 txdat
    status: active
  - id: S-STATE-WDATRSP-ALLOC
    requirement: FC-STATE-WDATRSP
    stimulus: s6 分配 0x1D 槽；另分别以 s4 分配 0x1D 槽且 state_w_datRsp=0 与 1（输入状态可区分）；观察分配后下一拍 memInfo 的 w_datRsp
    expected: s6 分配后 w_datRsp=1；s4 分配后 w_datRsp 等于输入 state_w_datRsp（0 或 1）
    oracle: inferred：独立状态账本按分配来源决定 w_datRsp 初值
    completion: 每个来源/取值完成下一拍 memInfo.w_datRsp 核对，且无状态位串扰
    status: active
  - id: S-STATE-WDATRSP-RNXDAT
    requirement: FC-STATE-WDATRSP
    stimulus: s4 分配 0x1D 槽且 state_w_datRsp=0；NoC 分拍驱动 io_rnRxdat_valid=1、resp[2]=1、dataID[1]=0 与 1 逐拍写入（另做同一 dataID[1] 重复两次的对照），每拍上升沿采样，下一拍观察 memInfo.w_datRsp 与后续 txreq/txdat
    expected: 单拍或重复同拍后 w_datRsp 保持 0；dataID[1]=0 与 1 两拍均到达后 w_datRsp=1，槽进入 txreq 候选（s_issueReq=0、w_datRsp=1）
    oracle: inferred：独立响应账本按 dataID[1] 记录两拍集合与 beatValids，全部齐备才置 w_datRsp
    completion: 核对单拍/重复拍未置位、双拍齐备置位并出现 txreq 候选；后续数据与拍号映射核对见 S-RESP-RNXDAT-BEATS
    status: active
  - id: S-STATE-WDBID-SN
    requirement: FC-STATE-WDBID
    stimulus: 构造 0x1D 槽并完成 txreq 握手使其 s_issueReq=1、w_datRsp=1（w_dbid=0）；NoC 分别单拍驱动 io_snRxrsp_valid=1、txnID=槽 task_reqID、opcode=0x05/0x06/0x04/其他，每例用新槽并在之后完成 txdat 握手；逐拍观察 txdat 候选与释放
    expected: 0x05 与 0x06 置 w_dbid=1 使槽进入 txdat 候选；0x04 与其他 opcode 保持 w_dbid=0、无 txdat 候选；仅 0x05/0x04 置 w_comp（释放时刻见 FC-STATE-WCOMP）
    oracle: inferred：独立响应映射表把 snRxrsp opcode 映射到 w_dbid/w_comp 更新，不复制 RTL 表达式
    completion: 逐 opcode 完成候选对照；确认 0x05/0x06 出现 txdat 而 0x04/其他不出现；有界窗口内无其它槽变化
    status: active
  - id: S-STATE-WDBID-ALLOC
    requirement: FC-STATE-WDBID
    stimulus: 分别以 s4 分配 0x1D 槽且 state_w_datRsp=1、state_s_issueDat=0、state_w_dbid=1 与 0（state_w_comp 固定 0）；完成 txreq 握手后观察 txdat 候选；另以 s6 分配 0x1D 后完成 txreq 握手，观察 txdat 候选
    expected: s4 槽的 w_dbid 等于输入，=1 时 txreq 握手后进入 txdat 候选，=0 时不进入；s6 槽 w_dbid 清 0，握手后不进入 txdat 候选，需 snRxrsp 0x05 或 0x06 置位
    oracle: inferred：独立状态账本按分配来源设 w_dbid 初值并预测 txdat 候选
    completion: 两个 s4 初值与 s6 清除各完成一次候选对照；确认只有 w_dbid=1 时出现 txdat
    status: active
  - id: S-STATE-WCOMP-SN
    requirement: FC-STATE-WCOMP
    stimulus: 构造 0x1D 槽并依次使 s_issueReq=1、w_datRsp=1、w_dbid=1、s_issueDat=1 已就绪，仅 w_comp 待定；NoC 分别单拍驱动 io_snRxrsp_valid=1、txnID=task_reqID、opcode=0x05/0x04/0x06/其他，逐例观察下一拍 memInfo
    expected: 0x05 与 0x04 置 w_comp=1，五条件齐全后下一拍 valid=0；0x06 与其他 opcode 不置 w_comp，槽保持有效且不释放
    oracle: inferred：独立状态账本把 0x05/0x04 计入 w_comp 并检查完成谓词
    completion: 逐 opcode 核对释放与不释放；确认仅 w_comp 置位可使已满足其余四条件的槽下一拍释放
    status: active
  - id: S-STATE-WCOMP-ALLOC
    requirement: FC-STATE-WCOMP
    stimulus: s4 分配 0x1D 槽分别取 state_w_comp=1 与 0（state_w_datRsp=1、state_s_issueDat=0）；完成 txreq 握手并以 io_snRxrsp 0x06 置 w_dbid、完成 txdat 握手；另以 s6 分配 0x1D 走同流程；观察释放时机
    expected: s4 槽以 state_w_comp 为初值，=1 时其余条件齐全后下一拍释放，=0 时不释放；s6 槽清 w_comp=0，缺 w_comp 时不释放（需 0x04 或 0x05）
    oracle: inferred：独立状态账本按分配来源设 w_comp 初值并检查完成谓词
    completion: 两个 s4 初值及 s6 清 0 各完成一次释放/驻留对照；确认无其它释放路径干扰
    status: active
  - id: S-STATE-FREE-0X1D-5COND
    requirement: FC-STATE-FREE-0X1D
    stimulus: 以 s4 分配 0x1D 槽且 state_w_datRsp=1、state_w_dbid=1、state_w_comp=1、state_s_issueDat=0；txreq 握手置 s_issueReq=1，随后 txdat 握手置 s_issueDat=1；另构造只缺 w_comp 或只缺 s_issueDat 的对照；逐拍观察 memInfo 与后续仲裁
    expected: 五条件同时满足后的下一拍该槽 valid=0 且不再出现在 txreq/txdat；只缺任一条件时不释放并继续驻留
    oracle: inferred：独立状态账本按五条件合取检查释放谓词
    completion: 核对齐全时下一拍释放及仲裁消失，并核对缺条件对照不释放；有界窗口内该槽不再出现
    status: active
  - id: S-STATE-FREE-0X1D-RNXRSP
    requirement: FC-STATE-FREE-0X1D
    stimulus: 以 s4 分配 0x1D 槽且 state_w_datRsp=0（~w_datRsp），并另填满 16 槽构造同拍释放+alloc 边界；NoC 单拍驱动 io_rnRxrsp_valid=1 匹配该槽 task_reqID（并做不匹配 txnID、w_datRsp=1、非 0x1D 三个对照），同拍可另驱动 io_fromMainPipe_alloc_s6_valid=1；下一拍观察 memInfo
    expected: 匹配的 ~w_datRsp 0x1D 槽下一拍 valid=0；不匹配或谓词不满足的槽不受影响；满缓冲同拍释放的槽当拍不接收 s6 分配，下一拍才可分配
    oracle: inferred：独立状态账本按 rnRxrsp 匹配谓词预测释放，并按当前 buffer_valid 预测空槽
    completion: 核对匹配释放与三个对照无副作用，以及同拍不重分配、下一拍可分配；有界窗口内无额外释放
    status: active
  - id: S-STATE-FREE-0X1D-RNXDATERR
    requirement: FC-STATE-FREE-0X1D
    stimulus: 以 s4 分配 0x1D 槽且 state_w_datRsp=0；NoC 单拍驱动 io_rnRxdat_valid=1、txnID=task_reqID、resp[2]=0、dataID 与 data 为可区分模式；下一拍观察 memInfo、txreq、txdat
    expected: 匹配槽下一拍 valid=0（释放），不产生 txreq/txdat 请求，也不输出该响应的数据
    oracle: inferred：独立响应账本把 resp[2]=0 视为错误完成并预测释放、无后续数据发送
    completion: 核对下一拍 valid=0 且后续无该槽仲裁；有界窗口内无数据输出
    status: active
  - id: S-STATE-FREE-0X1D-RACE
    requirement: FC-STATE-FREE-0X1D
    stimulus: 以 s4 分配 0x1D 槽且 state_w_datRsp=0；同一上升沿同时驱动 io_rnRxrsp_valid=1 与 io_rnRxdat_valid=1（resp[2]=1、dataID[1]=0）且 txnID 均匹配该槽；记录下一拍 memInfo 与数据内容
    expected: 待合同确认：RTL 推断为 rnRxrsp 路径覆盖并使槽释放（即使 rnRxdat resp[2]=1 也释放）；本场景只按 4 值参考模型记录实测，不判定 PASS/FAIL
    oracle: 无独立合同（并发响应是否可达未确认）；仅以设计规格中的 4 值参考模型记录 characterization
    completion: 记录该拍输入与下一拍 valid/数据状态供合同确认后判定；当前保持 gap，不作为功能通过依据
    status: deferred
    reason: 缺同拍 rnRxrsp 与 rnRxdat(resp[2]=1) 命中同槽的生产可达性与终态合同（R-05）；关闭条件为 NoC/Home 明确同拍许可、优先级和终态；承接方为 NoC/Home 与 CHI 接口负责人；当前只保留 4 值参考模型记录
  - id: S-STATE-FREE-OTHER
    requirement: FC-STATE-FREE-OTHER
    stimulus: s6 分配非 0x1D 槽（w_datRsp=1）；NoC 完成一次 txreq 握手（并另在 urgentRead 占用 txreq 时做同样握手）；另对同槽驱动 io_snRxrsp_valid=1、io_rnRxdat_valid=1 与 io_rnRxrsp_valid=1 匹配其 task_reqID 作对照；观察下一拍与后续输出
    expected: 真正 txreq 握手（不受 urgentRead 占用影响）后下一拍 valid=0；urgentRead 占用 txreq 时不释放；不设置 s_issueReq 且无 txdat 候选；rnRxdat/rnRxrsp 对非 0x1D 槽无释放副作用
    oracle: inferred：独立状态账本按非 0x1D 的 txreq 握手释放规则与响应作用域预测
    completion: 分别核对握手释放、urgentRead 不释放、响应无副作用；有界窗口内槽不再出现
    status: active
  - id: S-TXREQ-ARB
    requirement: FC-TXREQ-ARB
    stimulus: 复位后构造 2 至 3 个 txreq 候选槽（valid、w_datRsp=1、s_issueReq=0，字段与 {tag,set} 可区分），包含最低与最高槽号；NoC 令 io_txreq_ready 逐拍在 0/1 间交替；逐拍记录 io_txreq_valid/bits 与握手
    expected: 仅 valid 且 w_datRsp=1 且 s_issueReq=0 的槽进入候选；io_txreq_valid/bits 每拍等于独立轮询模型预测的被选槽任务字段；io_txreq_ready=0 时因仲裁器 io_out_ready=1 仍每拍推进轮询；无候选时 io_txreq_valid=0
    oracle: inferred：独立轮询仲裁模型维护候选集合与轮转游标，按每拍内部推进及外部握手副作用预测选择
    completion: 在有候选与无候选、ready=0/1 交替的完整序列上逐拍比较 io_txreq_valid/bits；确认无漏选/重发并记录 R-06 停顿行为
    status: active
  - id: S-TXREQ-URGENT-DIRECT
    requirement: FC-TXREQ-URGENT
    stimulus: 缓冲一个 txreq 候选槽；MainPipe 拉高 io_urgentRead_valid=1（{tag,set} 不与缓冲槽冲突，bypass_ur=0）并给可区分的 set/bank/tag/tgtID/srcID/txnID/pCrdType；NoC 先给 io_txreq_ready=0 再给 1；随后撤销 urgentRead；逐拍观察 io_txreq_valid/bits、io_urgentRead_ready 与槽状态
    expected: urgentRead 有效且非 bypass 时 io_txreq_valid=1 且 bits 抢占仲裁输出，set/bank/tag/tgtID/srcID/txnID/pCrdType 透传自 urgentRead，固定编码 size=6/chiOpcode=0x04/allowRetry=1/order=0/expCompAck=0/memAttr*=0/snpAttr=0；握手不改变仲裁槽状态；撤销后恢复仲裁输出
    oracle: inferred：独立输出选择模型按 urgentRead 优先规则与固定编码表预测；槽状态账本核对无副作用
    completion: 在 txreq_ready=0/1 两拍分别核对 valid/bits/ready 与固定编码；撤销后核对仲裁恢复正常且原槽未变
    status: active
  - id: S-TXREQ-URGENT-READY
    requirement: FC-TXREQ-URGENT
    stimulus: 复位后空缓冲；MainPipe 分别保持 io_urgentRead_valid=0 与 1（无冲突，bypass_ur=0），NoC 使 io_txreq_ready=0 与 1 各若干拍；逐拍观察 io_urgentRead_ready 与 io_txreq_valid
    expected: bypass_ur=0 时 io_urgentRead_ready 恒等于 io_txreq_ready，不依赖 io_urgentRead_valid；urgentRead_valid=1 且 ready=1 时 io_txreq_valid=1 并形成握手
    oracle: inferred：独立组合公式模型按 txreq_ready 与 bypass 条件预测 ready，不复制 RTL 表达式形式
    completion: 在四种 urgentRead_valid×txreq_ready 组合下逐拍核对 ready 与握手；确认空缓冲下无仲裁槽被误改
    status: active
  - id: S-TXREQ-URGENT-BYPASS
    requirement: FC-TXREQ-URGENT
    stimulus: 缓冲一个 0x1D 槽并使 {tag,set} 与随后 io_urgentRead 输入相同（触发 bypass_ur=1，且缓冲槽数据已知）；NoC 使 io_txreq_ready 取值 0 与 1，先无同拍 s4 冲突、再有同拍 bypass_s4 冲突；逐拍观察 io_txreq_valid/bits、io_urgentRead_ready、io_bypassData_*
    expected: bypass_ur=1 时 urgentRead 不经 txreq 发送（io_txreq_valid 仅由仲裁候选与 respInfo 决定）；bypass_ur=1 且 bypass_s4=0 时 io_urgentRead_ready=1；同拍 bypass_s4=1 时 ready=0 且 s4 优先；旁路数据下一拍经 bypassData 输出
    oracle: inferred：独立旁路优先级模型按 bypass_ur/bypass_s4 组合预测 txreq/ready/bypassData
    completion: 对两种同拍组合逐拍核对 ready 与 txreq 归属，并在下一拍核对旁路数据；有界窗口内无该 urgentRead 的 txreq
    status: active
  - id: S-TXREQ-BLOCK
    requirement: FC-TXREQ-BLOCK
    stimulus: 缓冲并仲裁选中一个 0x1D 槽（reqID=R）；MainPipe 在 io_respInfo_i 分别给出精确命中项（valid=1、w_compdata=0、w_snpRsp=1、opcode=0x07 或 0x26、reqID=R）与逐字段否定对照（valid=0、w_compdata=1、w_snpRsp=0、opcode 其他、reqID 不同），另做非 0x1D 选中槽、urgentRead 同时有效、阻塞撤销的对照；NoC 保持 io_txreq_ready=1；逐拍观察 io_txreq_valid/bits 与后续选择
    expected: 仅 0x1D 仲裁结果且 respInfo 五字段全部满足时 io_txreq_valid=0；任一字段不满足或选中槽非 0x1D 时不阻塞；urgentRead 不受阻塞；阻塞期间仲裁器仍每拍推进；撤销阻塞后 valid 恢复
    oracle: inferred：独立阻塞谓词模型（仅 0x1D、五字段合取）与轮询仲裁模型联合预测 valid 与选择
    completion: 逐项核对精确命中、逐字段否定、作用域与撤销恢复；记录阻塞期间选择的推进；有界窗口内无被阻塞请求泄露
    status: active
  - id: S-TXREQ-STABLE
    requirement: FC-TXREQ-STABLE
    stimulus: 构造多个 txreq 候选槽（至少 2 个，字段可区分），NoC 连续多拍保持 io_txreq_ready=0；逐拍记录 io_txreq_valid、io_txreq_bits 与 io_txreq_ready；不发送响应或分配，以隔离停顿历史
    expected: 独立保持合同未确认；本 active 场景只执行合法停顿观测并记录 valid/bits 是否轮转或保持，不定义 PASS/FAIL，不把当前 RTL 轮转行为当作协议正确性
    oracle: 无独立合同；仅以设计规格的 characterization 记录停顿序列，不能从 DUT 自身输出推导保持规则
    completion: 记录连续停顿周期逐拍 valid/bits/ready 与仲裁选择；取得 NoC/CHI 保持合同后关闭 M-TXREQ-STABLE-GAP 并补成对比较
    status: active
  - id: S-TXDAT-ARB
    requirement: FC-TXDAT-ARB
    stimulus: 构造 2 至 3 个 txdat 候选槽：0x1D、w_datRsp=1、s_issueReq=1（经 txreq 握手）、w_dbid=1（经 io_snRxrsp 0x06）、s_issueDat=0，任务字段与两拍数据可区分；另为每个候选条件各构造缺一项的对照槽；NoC 令 io_txdat_ready 逐拍 0/1 交替；逐拍观察 io_txdat_valid/bits
    expected: 仅六条件全满足的槽进入候选；多候选按独立轮询模型选择；io_txdat_ready=0 期间选择与负载保持；io_txdat_ready=1 握手后推进；负载任务字段（tgtID/srcID/txnID/homeNID/dbID/resp/fwdState）与两拍 data_0/data_1 等于被选槽；无候选时 valid=0
    oracle: inferred：独立轮询模型与数据账本按六条件候选、ready 控制推进预测
    completion: 对多候选、缺条件对照、ready=0 保持、无候选逐拍核对 valid/bits；有界窗口内选择与负载一致
    status: active
  - id: S-TXDAT-HS
    requirement: FC-TXDAT-HS
    stimulus: 构造一个 txdat 候选槽（其余完成条件视需要配置），NoC 先保持 io_txdat_ready=0 一拍，再拉高 io_txdat_ready=1 一拍形成握手并继续保持 ready=1 多拍；逐拍观察 io_txdat_valid/bits 与下一拍 memInfo
    expected: ready=0 期间不发生握手、不置 s_issueDat、不发第二次；握手当拍置 s_issueDat=1，下一拍该槽不再出现在 txdat 候选；若其余完成条件已就绪，下一拍释放
    oracle: inferred：独立状态账本与握手计数模型预测 s_issueDat 推进、单次发送与释放
    completion: 核对整序列中该槽 txdat 握手恰 1 次、无重复；核对状态推进与释放；有界窗口内无再次出现
    status: active
  - id: S-RESP-SN-05
    requirement: FC-RESP-SN
    stimulus: 构造 0x1D 槽（s6 分配后完成 txreq 握手使其 s_issueReq=1、w_datRsp=1，task_reqID=R、task_txnID=T0、task_dbID=D 且 T0!=D）；NoC 单拍驱动 io_snRxrsp_valid=1、txnID=R、dbID=D、opcode=0x05；另做 txnID 不同的一拍对照；随后观察 txdat 候选、txdat txnID 与释放
    expected: 匹配 0x05 置 w_dbid=1 并进入 txdat 候选，txdat 输出 txnID=D；同时置 w_comp=1，使 txdat 握手后五条件齐全并在下一拍释放；txnID 不匹配的对照无状态变化
    oracle: inferred：独立响应映射与状态账本（0x05 映射为 w_dbid+w_comp、txnID=dbID）预测候选、txdat txnID 与释放
    completion: 核对 txdat 候选出现、输出 txnID 为 dbID、释放时机以及不匹配对照无副作用
    status: active
  - id: S-RESP-SN-06
    requirement: FC-RESP-SN
    stimulus: 同 S-RESP-SN-05 的 0x1D s_issueReq 槽；NoC 单拍驱动 io_snRxrsp_valid=1、txnID=R、dbID=D、opcode=0x06；随后完成 txdat 握手并观察是否释放
    expected: 0x06 置 w_dbid=1 并使 txdat 候选出现，txdat txnID=D；不置 w_comp，故 txdat 握手置 s_issueDat 后因缺 w_comp 仍保持有效不释放
    oracle: inferred：独立响应映射与状态账本（0x06 映射为 w_dbid、txnID=dbID，不改 w_comp）预测
    completion: 核对 txdat 候选与 txnID，核对握手后槽仍驻留；有界窗口内无释放
    status: active
  - id: S-RESP-SN-04
    requirement: FC-RESP-SN
    stimulus: 以 s4 分配 0x1D 槽且 state_w_datRsp=1、state_w_dbid=1、state_w_comp=0、state_s_issueDat=0，完成 txreq 握手；NoC 单拍驱动 io_snRxrsp_valid=1、txnID=R、dbID=D、opcode=0x04；另以 w_dbid=0 的 s4 槽做同样输入对照；观察 txdat 候选、txdat txnID（保持原 txnID）与释放
    expected: 0x04 只置 w_comp=1，不改变 w_dbid 与 txnID：w_dbid=1 的槽保持 txdat 候选且 txdat txnID 仍为原 txnID（非 dbID）；w_dbid=0 的槽不因 0x04 进入 txdat 候选
    oracle: inferred：独立响应映射与状态账本（0x04 映射为仅 w_comp）预测
    completion: 核对 w_comp 置位后的释放与 w_dbid/txnID 不变，以及 w_dbid=0 对照不出现 txdat
    status: active
  - id: S-RESP-SN-OTHER
    requirement: FC-RESP-SN
    stimulus: 构造 s_issueReq=1 的 0x1D 槽与 s_issueReq=0 的同 reqID 0x1D 槽；NoC 分别单拍驱动 io_snRxrsp_valid=1、txnID=R、opcode 为非 0x04/0x05/0x06 的可区分值（如 0x00/0x01/0x7F）；逐拍观察 txdat 候选、txnID 与释放
    expected: 其他 opcode 不改变 w_dbid/w_comp/txnID 与候选资格；s_issueReq=0 的同 reqID 槽不满足匹配谓词，snRxrsp 对其无副作用
    oracle: inferred：独立响应映射表对未知/其他 opcode 预测无变化，并以 s_issueReq 作为匹配前提
    completion: 逐例核对无状态变化与无候选出现；有界窗口内槽保持原样
    status: active
  - id: S-RESP-SN-DUPID
    requirement: FC-RESP-SN
    stimulus: 待确认后定义：构造两个同 task_reqID 且 s_issueReq=1 的 0x1D 槽，送一次 snRxrsp 观察命中槽
    expected: 无独立合同；设计规格推断上游应保证在途 reqID 唯一，重复身份多槽匹配最低槽的行为与可达性待确认
    oracle: 无独立合同（FC-LEGAL-DOMAIN open）；当前不构造未确认域样本作为功能反例
    completion: 取得 reqID 唯一性/重复匹配合同后再定义激励与比较；当前保持 gap
    status: deferred
    reason: 缺同 reqID 多槽匹配合法域与最低槽命中合同（R-05）；关闭条件为 NoC/Home 明确身份唯一性和重复响应处置；承接方为 NoC/Home 接口负责人；当前不构造未确认域激励
  - id: S-RESP-RNXDAT-BEATS
    requirement: FC-RESP-RNXDAT
    stimulus: 以 s4 分配 0x1D 槽且 state_w_datRsp=0、task_reqID=R（数据残留已知模式）；NoC 分两拍驱动 io_rnRxdat_valid=1、txnID=R、resp[2]=1、dataID[1]=0 后 dataID[1]=1，每拍 data 为互异 256 位模式；每拍观察 memInfo.w_datRsp；两拍齐全后完成 txreq 握手、io_snRxrsp 0x06 与 txdat 观察数据
    expected: 单拍后 w_datRsp=0；dataID[1]=0 写入 data_0、dataID[1]=1 写入 data_1，两拍齐全后 w_datRsp=1 并进入 txreq 候选；最终 txdat 的 data_0/data_1 与对应拍输入逐位一致
    oracle: inferred：独立响应/数据账本按 dataID[1] 映射到拍 0/1、双拍齐备置 w_datRsp，按输入原样预测两拍数据
    completion: 核对每拍 w_datRsp、双拍置位与 txdat 两拍数据逐位一致；确认无拍错位或数据串扰
    status: active
  - id: S-RESP-RNXDAT-ORDER
    requirement: FC-RESP-RNXDAT
    stimulus: 同 S-RESP-RNXDAT-BEATS 的 s4 0x1D ~w_datRsp 槽；NoC 以乱序 dataID[1]=1 后 0 驱动两拍 resp[2]=1，另构造同一 dataID[1] 拍重复两次的对照；随后观察 w_datRsp 与 txdat 两拍数据
    expected: 乱序到达仍按 dataID[1] 写入对应拍，两拍齐全后 w_datRsp=1 且 txdat 数据与拍号对应正确；重复同一拍不构成双拍齐全，w_datRsp 保持 0 直至另一拍到达
    oracle: inferred：独立响应/数据账本按拍号集合而非到达顺序判定齐全与写入目标
    completion: 核对乱序后 w_datRsp 与数据映射，以及重复拍不置位；有界窗口内无错误发送
    status: active
  - id: S-RESP-RNXDAT-ERR
    requirement: FC-RESP-RNXDAT
    stimulus: s4 分配 0x1D 槽且 state_w_datRsp=0、data 残留已知模式；NoC 单拍驱动 io_rnRxdat_valid=1、txnID=task_reqID、resp[2]=0、dataID 与 data 为可区分值；下一拍及后续观察 memInfo/txreq/txdat
    expected: resp[2]=0 视为错误响应，匹配槽下一拍 valid=0 释放；不更新数据、不产生 txreq/txdat
    oracle: inferred：独立响应账本把 resp[2]=0 映射为释放而非写拍，并按槽释放预测无后续仲裁
    completion: 核对下一拍 valid=0、无 txreq/txdat 与数据不被后续输出；有界窗口内无副作用
    status: active
  - id: S-RESP-RNXDAT-NOMATCH
    requirement: FC-RESP-RNXDAT
    stimulus: 构造 0x1D ~w_datRsp 槽（reqID=R）后，NoC 分别单拍驱动 io_rnRxdat_valid=1 且 txnID!=R、opcode!=0x1D 的槽、w_datRsp=1 的槽三类对照（resp[2]=1 与 0 各一组）；逐拍观察 memInfo 与数据
    expected: 任一匹配谓词不满足时 rnRxdat 无副作用：不写拍、不改 w_datRsp、不释放；目标槽保持原状态
    oracle: inferred：独立匹配谓词模型（valid & ~w_datRsp & opcode==0x1D & reqID==txnID）预测无匹配则不动作
    completion: 三类对照逐项核对 memInfo/数据无变化；有界窗口内无意外释放或写拍
    status: active
  - id: S-RESP-RNXRSP
    requirement: FC-RESP-RNXRSP
    stimulus: 以 s4 分配 0x1D 槽且 state_w_datRsp=0（reqID=R）；NoC 单拍驱动 io_rnRxrsp_valid=1、txnID=R；另做 txnID 不匹配、w_datRsp=1 与非 0x1D 槽三个对照；下一拍观察 memInfo
    expected: 匹配的 ~w_datRsp 0x1D 槽下一拍 valid=0；三个不匹配/谓词不满足的对照槽保持原状态
    oracle: inferred：独立匹配谓词模型（仅 valid & ~w_datRsp & opcode==0x1D & reqID==txnID）预测释放目标与范围
    completion: 核对匹配槽下一拍释放且对照槽均不变；有界窗口内无其它槽受影响
    status: active
  - id: S-BYPASS-UR-BUFFERED
    requirement: FC-BYPASS-UR
    stimulus: 先以 s6 分配 1 个 0x1D 槽（已知 set/tag 与两拍数据 A0/A1），再拉高 io_urgentRead_valid=1 且 set/tag 与之相同（bank/off 等可不同）触发 bypass_ur；同拍可调 io_txreq_ready；下一拍观察 io_bypassData_0/1 与 io_txreq，其后一拍确认 valid 仅持续一拍；另做 set 或 tag 单比特不同、缓冲槽非 0x1D 的对照
    expected: 冲突当拍寄存，下一拍 io_bypassData_0/1_valid=1 且仅一拍，txnID=urgentRead txnID、opcode=0x04；bypassData_0.data=A0、bypassData_1.data=A1 且 bypassData_1.dataID=2'h2；该 urgentRead 不经 txreq 发送；不同 {tag,set} 或非 0x1D 槽不构成冲突，urgentRead 仍走 txreq（非 bypass）
    oracle: inferred：独立冲突表以 {tag,set} 为键、仅对有效 0x1D 槽匹配，按匹配槽数据预测旁路输出与 txreq 归属
    completion: 核对冲突与对照两路的 bypassData valid/bits 与持续拍数、txnID/opcode/dataID 与 txreq 是否发送；有界窗口内无额外旁路
    status: active
  - id: S-BYPASS-UR-LOWEST
    requirement: FC-BYPASS-UR
    stimulus: s6 分配 2 个及以上同 {tag,set} 的 0x1D 槽（数据互异，含槽 0 与更高槽号、以及高编号槽先分配的对照）；拉高 io_urgentRead_valid=1 匹配该 {tag,set}；观察下一拍 bypassData_0/1 数据
    expected: 多个冲突缓冲槽时数据源取最低编号冲突槽（如槽 0 优先于更高槽），bypassData_0/1 两拍取自同一冲突槽；不因分配先后改变
    oracle: inferred：独立冲突索引表按最低编号匹配槽选择数据源，不复制 RTL 优先级编码结构
    completion: 核对多组前态下旁路数据均来自最低编号冲突槽；有界窗口内数据稳定一拍
    status: active
  - id: S-BYPASS-UR-S6
    requirement: FC-BYPASS-UR
    stimulus: 缓冲为空时，同拍驱动 io_fromMainPipe_alloc_s6_valid=1（chiOpcode=0x1D、{tag,set} 与 urgentRead 相同、两拍数据 B0/B1）与 io_urgentRead_valid=1（匹配 {tag,set}）；另在缓冲已满（无空槽，canAlloc_s6=0）时重复该组合；观察下一拍 io_bypassData_0/1 与 memInfo
    expected: 无缓冲冲突但有同拍 s6 0x1D 同 {tag,set} 时触发 bypass_ur，下一拍旁路数据取自 s6 的两拍数据（B0/B1），且不要求 canAlloc_s6（满缓冲同样触发）；s6 是否实际分配按 canAlloc_s6 独立预测，旁路与分配互不混淆
    oracle: inferred：独立冲突表包含同拍 s6 输入项（索引 16），不要求有空槽；旁路数据取 s6 数据，分配按独立占用账本预测
    completion: 空缓冲与满缓冲两种前态下核对旁路 valid/数据与槽分配结果；确认仅 s6 冲突也能旁路
    status: active
  - id: S-BYPASS-UR-S4PRIO
    requirement: FC-BYPASS-UR
    stimulus: 缓冲 0x1D 槽与 urgentRead 同 {tag,set}（bypass_ur=1），同拍再驱动 io_fromMainPipe_alloc_s4_valid=1、chiOpcode=0x04、同 {tag,set}（bypass_s4=1），s4 与 urgentRead 的 txnID 与已知数据源可区分；观察下一拍 bypassData_0/1 与 io_urgentRead_ready
    expected: bypass_s4 优先于 bypass_ur：下一拍 bypassData txnID 取 s4 txnID、数据源按 s4 冲突索引（仍最低编号）；io_urgentRead_ready=0（bypass_ur 与 bypass_s4 同拍时不表示接受）；urgentRead 不经 txreq 也不产生自己的旁路输出
    oracle: inferred：独立旁路优先级模型预测 s4 覆盖 urgentRead 的数据源与 txnID，并计算 ready=0
    completion: 核对旁路输出归属 s4 与 ready=0；有界窗口内无 urgentRead 独立旁路或 txreq 发送
    status: active
  - id: S-BYPASS-S4-BUFFERED
    requirement: FC-BYPASS-S4
    stimulus: 先以 s6 分配 0x1D 槽（同 {tag,set}，两拍数据已知）或多个冲突槽；随后同拍驱动 io_fromMainPipe_alloc_s4_valid=1、chiOpcode=0x04、同 {tag,set}，另做不同 {tag,set} 与非 0x1D 缓冲槽的无冲突对照；观察下一拍 io_bypassData_0/1 与 memInfo
    expected: 冲突时 s4 不分配新槽（16 槽占用不变），下一拍 bypassData_0/1_valid=1 一拍，txnID=s4 txnID、opcode=0x04，数据取最低编号冲突槽两拍；无冲突时执行正常 s4 分配（见 S-ALLOC-S4）且无旁路
    oracle: inferred：独立冲突表与占用账本预测旁路去向、数据源与是否分配
    completion: 核对冲突时 memInfo 无新增槽且旁路有效一拍、无冲突时正常分配；有界窗口内无额外旁路
    status: active
  - id: S-BYPASS-S4-S6
    requirement: FC-BYPASS-S4
    stimulus: 无缓冲冲突时，同拍驱动 io_fromMainPipe_alloc_s6_valid=1（0x1D、同 {tag,set}、数据 C0/C1）与 io_fromMainPipe_alloc_s4_valid=1（0x04、同 {tag,set}）；另在缓冲满 16 槽（canAlloc_s6=0）时重复该组合；观察下一拍 bypassData_0/1 与 memInfo
    expected: 同拍 s6 0x1D 同 {tag,set} 冲突时 s4 不分配，下一拍旁路数据取 s6 两拍数据（C0/C1）；满缓冲仅 s6 冲突仍触发旁路（不要求 canAlloc_s6）；s6 自身是否分配按独立占用账本预测
    oracle: inferred：独立冲突表含同拍 s6 项且不以 canAlloc_s6 为前提，预测旁路与占用
    completion: 空缓冲与满缓冲两种前态下核对旁路 valid/数据及 memInfo 槽数；确认旁路不依赖 s6 有空槽
    status: active
  - id: S-BYPASS-ADDR
    requirement: FC-BYPASS-S4
    stimulus: 对比同 {tag,set} 但 bank/off/size 不同、与 {tag,set} 单比特不同的 0x1D 槽，分别以 urgentRead 与 s4 0x04 触发冲突判断；观察下一拍 bypassData valid 与 memInfo
    expected: 按设计规格推断，冲突键仅 {tag,set}：同 {tag,set} 不同 bank/off/size 仍判冲突并旁路，{tag,set} 不同则不旁路；bank/off 是否应参与冲突待独立合同确认（R-04）
    oracle: inferred：独立冲突键模型（仅 40 位 {tag,set}）预测；bank/off 粒度属未确认扩展，另立 gap
    completion: 核对同 {tag,set} 不同 bank 与 {tag,set} 不同的两路对照；R-04 合同确认前只记录推断行为
    status: active
  - id: S-BYPASS-ADDR-GAP
    requirement: FC-BYPASS-S4
    stimulus: 待独立合同确认后定义：以同 {tag,set} 但 bank/off/size 不同的 0x1D 缓冲槽，分别触发 urgentRead 与 s4 0x04 旁路，并与 {tag,set} 单比特不同的对照比较
    expected: 无独立合同；需确认冲突键是否应包含 bank/off/size 及该并发组合的生产可达性，不能把当前 RTL 的 40 位 {tag,set} characterization 当作合同
    oracle: 无独立接口/协议合同（R-04）；当前仅保留推断行为记录，不定义 PASS/FAIL
    completion: 取得冲突粒度与并发合法域合同后定义激励、独立 oracle 与有界完成判据并补测；当前保持 gap
    status: deferred
    reason: 缺旁路冲突键粒度与同 {tag,set} 不同 bank 并发可达性合同（R-04）；关闭条件为 MainPipe 明确冲突键和地址粒度并重启盘点；承接方为 MainPipe 接口负责人；当前保持 gap
  - id: S-MEMINFO
    requirement: FC-MEMINFO
    stimulus: 连续序列覆盖空缓冲、逐次分配至多个槽（s4/s6）、状态位变化（txreq/txdat/snRxrsp/rnRxdat）、响应释放与再分配；每拍采样全部 16 组 io_memInfo_i_*（valid/set/tag/opcode/reqID/w_datRsp）
    expected: 每组 memInfo 与独立账本维护的对应槽状态逐拍一致（组合反映当前寄存器），包括 w_datRsp 随响应变化与释放后 valid=0；未被操作的槽逐拍保持原值无串扰
    oracle: inferred：独立 16 槽账本按输入与响应更新，按 6 个导出字段逐拍生成期望；不读取 DUT 内部状态
    completion: 在完整序列每拍逐槽比较 16 组 memInfo；核对分配/状态/释放/未触及四类事件的组合映射；有界窗口内无偏差
    status: active
  - id: S-RESET
    requirement: FC-RESET
    stimulus: 复位释放后建立非空缓冲（多槽，含已发 txreq/txdat/旁路活跃状态与仲裁历史），在输出可能活跃时拉高 reset 若干拍（覆盖时钟边沿与边沿间）后释放；随后重新分配并观察仲裁首选槽；逐拍记录所有输出
    expected: 复位期间及释放后 16 槽 valid/字段/状态/数据/beatValids 与 bypassData 有效寄存器、fakeRsp 寄存器全清 0，io_memInfo_*.valid=0、io_txdat_valid=0、io_bypassData_*_valid=0；两个仲裁器轮询状态清 0，使释放后多候选时从最低编号重新轮询；释放后可正常分配并进入仲裁（S-ALLOC-*、S-TXREQ-ARB）
    oracle: inferred：独立复位模型预测全零缓冲与仲裁初态；依据设计规格复位章节，缺独立合同确认复位期输入静默要求
    completion: 在复位有效期间与释放后核对清零范围及输出，释放后重分配并核对轮询初态；有界窗口内无残余槽或旁路
    status: active
  - id: S-RESET-URGENT
    requirement: FC-RESET
    stimulus: 在复位有效期间分别保持 io_urgentRead_valid=0 与 1（无缓冲槽，bypass_ur=0），并令 io_txreq_ready 取 0 与 1；逐拍观察 io_txreq_valid、io_urgentRead_ready、io_memInfo_*.valid
    expected: 待合同确认：RTL 推断 io_txreq_valid=(仲裁输出 & ~respInfo_block) | (urgentRead_valid & ~bypass_ur)，故复位期间 urgentRead_valid=1 时 io_txreq_valid 可为 1；io_urgentRead_ready=io_txreq_ready（bypass_ur=0）。输入静默时 io_txreq_valid=0；复位期输入是否必须静默未确认（R-10）
    oracle: 无独立合同；仅以设计规格的组合直通 characterization 记录，不判 PASS/FAIL
    completion: 记录复位期 urgentRead_valid×txreq_ready 各组合的 txreq_valid/ready 实测，待合同确认后判定
    status: deferred
    reason: 缺复位期间 urgentRead 输入静默要求与组合直通合同（R-10）；关闭条件为 MainPipe/LLC 明确复位期输入和输出语义；承接方为 MainPipe/LLC 接口负责人；当前仅记录实测，不定义 PASS/FAIL
  - id: S-RESET-INFLIGHT
    requirement: FC-RESET-INFLIGHT
    stimulus: 复位释放后先分配一个在途 0x1D 槽并使其经 txreq 握手进入等待响应状态，再在输出可能活跃时拉高 reset 若干拍后释放；NoC/Home 不补响应，逐拍记录槽 valid、txreq/txdat/bypass 输出及复位后重新分配结果
    expected: 无独立合同；本 active 场景只记录在途槽在复位前后的终态、组合输出和重新分配行为，不把寄存器清零当作取消语义 PASS，也不定义在途事务应否完成
    oracle: 无独立合同（FC-RESET-INFLIGHT open）；仅以设计规格 characterization 记录，不从 DUT 自证
    completion: 记录复位生效沿、在途槽终态、输出和释放后重用序列；取得 LLC/MainPipe 取消合同后关闭 M-RESET-INFLIGHT-GAP 并补成对比较
    status: active
  - id: S-LEGAL-DOMAIN
    requirement: FC-LEGAL-DOMAIN
    stimulus: 不引入未知编码；仅在复位释放后由 MainPipe 驱动一次已在 S-ALLOC-S6 中作为 inferred 候选的 alloc_s6（chiOpcode=0x1D）并保持 NoC/响应静默，随后复位；逐拍观察 io_memInfo_*、io_txreq_* 与 io_txdat_*，不发送未确认 opcode 或重复 reqID 反例
    expected: 无独立合法域合同；本 active 场景只建立候选域控制观测，不把 alloc/CHI 编码、响应编码或握手条件升级为 confirmed，也不据 RTL 行为声称完整合法域正确
    oracle: 无独立合同（document_mode=derive；R-01/R-02）；当前仅记录候选控制 trace，不定义 PASS/FAIL
    completion: 保留候选控制观测；用户提供 XiangShan LLC MemUnit 接口文档与 CHI 编码表并重启盘点后，复核并重定义全部合法域边界，关闭 M-LEGAL-DOMAIN-GAP
    status: active
```

## 一致性核对与退出残余

本阶段的 YAML 是后续模板、覆盖、测试与复核的唯一账本。后续实现时必须在 tests 或 coverage 中落地以下一致性自检；自检通过只证明资料关联一致，不证明 oracle、实际比较或行为全集正确：

- 需求闭包：设计规格 26 条 `FC-*` 均有至少一个场景和至少一个 active 场景；26 个 `CK-*` 均被至少一条 `behavior_matrix` 行引用；9 个 `FG-*` 归属完整。
- 引用与归属：矩阵行引用的场景与检查点必须存在且同属一个 `FC`；`planned` 行只能指向 `active` 场景；`gap`/`na`/`out-of-domain` 行必须有非空 `reason`，并写明关闭条件与承接方；同一场景与检查点下 `outcome` 不重复；所有 `id` 唯一。
- 场景状态：只使用 `active`/`deferred`/`out-of-domain`；`deferred`/`out-of-domain` 必须有具体 `reason`、关闭条件与承接方；本文件有 4 个 deferred 场景，分别保留同拍响应竞态、重复 `reqID`、旁路地址粒度、复位期 `urgentRead` 组合路径的独立资料缺口。
- open 项执行边界：`S-TXREQ-STABLE`、`S-RESET-INFLIGHT`、`S-LEGAL-DOMAIN` 以 active characterization 记录合法候选观测，但其矩阵行保持 `gap`，不得计为 PASS，也不得把覆盖命中当作合同确认。
- 执行关联：后续每个 active 场景必须有真实 DUT 测试入口和 `@pytest.mark.scenario` 关联；每个 planned 行必须能在真实比较位置以 `ut_check` 或等价严格 Scoreboard 调用核对；场景标签、覆盖 bin 或退出码不能代替实际比较和 completion。
- 覆盖关联：功能覆盖组/点/交叉按 `FG/FC/CK` 组织，并与 `planned` 单元对应；只在真实采样并比较后计数。新增等价类或结果域时必须同步更新本文件、coverage 与 tests。
- 尚未执行的范围：本阶段无构建、无仿真、无 PASS/FAIL 证据；全部 `planned` 行、active characterization、deferred gap 和 OBS-01..09 仍未由本轮真实运行确认。
- 退出残余：所有 oracle 为 inferred；`document_mode=derive` 且无独立资料，因此即使后续全部 planned 比较通过，也只能形成如实披露的复验报告，不能宣称硬件验收通过。`confirmed` 要求与合法域需用户补齐 XiangShan LLC MemUnit 接口/CHI 文档后重启任务重新核对。
