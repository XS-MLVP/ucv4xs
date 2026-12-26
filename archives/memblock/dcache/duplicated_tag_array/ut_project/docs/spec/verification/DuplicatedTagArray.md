
# DuplicatedTagArray 验证规格

## 范围与依据

本验证规格承接 ut_project/docs/spec/design/DuplicatedTagArray.md（全部 requirements 当前为 inferred/open，design owner 尚未签核独立规格）。本阶段只维护行为划分、类别 × 结果域矩阵、场景与独立 oracle 计划，不填写尚未执行的 pass/fail，也不宣称任何场景已验证。场景 status 为 active 表示计划执行；deferred/out-of-domain 均附 reason；behavior_matrix 的 planned 表示计划，不是 PASS。

来源：ut_project/docs/spec/design/DuplicatedTagArray.md（DTA-FP-001..008、OBS-* 与 DTA-* requirements，inferred/open）；guide_doc/ut_contracts.md；方法参考 behavior-equivalence 与 independent-oracle。本轮没有启动时已提供的独立 confirmed 规格，因此不新增 confirmed 依据。

## 硬件事务与采样约定

- 时钟与复位：clock 连续翻转；reset 高有效异步置位（不是时钟握手）。复位断言期间 io_read_3_ready=0；释放后前 256 个 clock 上升沿为扫描阶段，逐 set 0..255 写零码字，扫描完成后 io_read_3_ready = ~io_write_valid。DUT 无 reset-done/reset-ready 输出，扫描完成仅通过 ready 与合法读响应间接观察。
- 功能读事务：上游（load/store/mainPipe 接口角色）在 io_read_p_valid=1 时给出 io_read_p_bits_idx[7:0]（p=0..3）。仅 io_read_3_ready 导出，端口 0..2 ready 未导出；独立接受条件为 io_read_p_valid && ~io_write_valid && scan_done（scan_done 由独立扫描模型给出）。已接受读在下一个 clock 上升沿后由 io_resp_p_w[42:0] 返回目标 set 的 4-way 码字；io_resp_* 为 SRAM 组合输出且无 valid，只在独立判定为已接受读的下一拍具有合同语义，未接受拍（写拍、扫描拍、冲突拍、空闲拍）的响应不比较。采样沿：在每个 clock 上升沿之前采样 io_read_3_ready 与输入；在已接受读的下一个上升沿之后采样 io_resp_p_0..3。
- 功能写事务：上游在 io_write_valid=1 时给出 io_write_bits_idx[7:0]、io_write_bits_way_en[3:0]、io_write_bits_tag[35:0]。写端口无导出 ready（不虚构握手）；合法写仅在扫描完成后提交。写是单周期事件（io_write_valid=1 的周期在下一个上升沿提交）；写拍内（含 way_en=0）所有读端口不被接受，io_read_3_ready=0。way_en 位映射：bit0/1 对应 bank0 低/高 43-bit（way0/1），bit2/3 对应 bank1 低/高 43-bit（way2/3）；未置位 way 保持。io_write_valid 保持高电平多拍时每拍各提交一次（保持电平语义）。
- MBIST/DFT 事务：DFT/MBIST 控制器在 boreChildrenBd_bore_req=1 时驱动合法 bore_array（0x20..0x27）或 bore_all=1，以及 writeen/readen、be[1:0]、addr[8:0]、addr_rd[8:0]、indata[85:0]；payload 在请求捕获沿保持稳定。DUT 在捕获沿后下一拍通过 boreChildrenBd_bore_ack=1 确认（单周期事件）；boreChildrenBd_bore_outdata[85:0] 为选中 bank 的原始 86-bit 行。DFT 写/读绕过 ECC，按 2-bit 掩码操作低/高 43-bit；bore_all=1 广播读写使能到 8 个 bank，但 outdata 仍只选 arrayReg 命中 bank。功能模式下 sigFromSrams_bore_* 保持 0；MBIST 与功能事务在 owner 确认前按互斥组织。
- 观测器/比较器：消费者角色在已接受读的下一拍检查 io_resp_p_w；MBIST 控制器在请求捕获沿后的拍检查 bore_ack/bore_outdata；复位/扫描观察 io_read_3_ready 与扫描后的读响应。不读取 DUT 内部寄存器作为 expected。

## 事务 API 与最小合法事务

- API 边界：测试只通过 `ut_project/env/__init__.py` 的 `DuplicatedTagArrayEnv` 事务方法（`step`、`emit_reads`、`receive_reads`、`read`、`read_many`、`write`、`mbist`、`reset`、`idle`、`finish`）与 `ut_project/transactions.py` 的请求/回执类型交互；不得直接写物理引脚或在 Execution 内额外 `DUT.Step`。请求构造器与 driver 在边界拒绝越界编码、未知键、缺失必需字段和同拍重复读端口，不用默认零补齐。
- 相位区分：请求发射是提交一拍合法输入并由上升沿监视器采样；接受由独立模型接受条件判定（读：`io_read_p_valid && ~io_write_valid && scan_done`；写：`io_write_valid && scan_done` 在该沿提交，无 ready 握手；MBIST：`bore_req && (合法 array 或 all=1)` 在该沿捕获），分别通过 `ReadAttempt.accepted`、`WriteReceipt.committed`、`MbistReceipt.captured` 暴露，不从 DUT 输出反推；响应返回是已接受读的下一拍 `ReadResponse`（或 MBIST `outdata_valid` 可见拍）；事务结束由 `finish()` 核对，未结清的读响应、MBIST ack/读结果义务必须报 `CheckerIncompleteError`，不得自动补响应或复位清债。
- 后续基础 API 测试的最小合法事务：复位释放并完成 256 拍扫描后，用 `write(idx, way_en, tag)` 提交一次功能写，再用 `read(port, idx)` 或 `read_many` 读取目标 set；每次读的 expected 必须来自独立判据而非 DUT 读回。最小独立判据：tag=0 时 43-bit 码字全 0；非零 tag 使用设计规格 DTA-ECC 声明的线性 XOR 公式与性质（线性、单 bit 敏感、跨 set/way/端口位置不变，绝对 SECDED 编码仍为 inferred 待 owner 确认）。即使可选参考模型阶段被关闭，这些独立 expected/性质仍必须保留。
- 合法事务前提：功能写/读只在扫描完成后发射；写拍内（含 `way_en=0`）读不被接受，独立 `ReadAttempt.accepted=false` 时 `read()` 抛 `ReadNotAcceptedError` 且不产生响应义务；未接受拍的 `io_resp` 不比较。扫描中、写拍或复位组合的非法事务在驱动边界报错，不作为正常功能反例。

## 行为划分与等价类

行为族沿用设计规格的 7 个 behavior_groups：G-RESET、G-READ-CONSISTENCY、G-ADDRESSING、G-WRITE、G-CONFLICT、G-ECC、G-MBIST，覆盖 10 条 requirements：DTA-CLK-RST、DTA-RESET、DTA-RESET-INFLIGHT、DTA-READ-REP、DTA-SET-ADDR、DTA-WAY-MASK、DTA-WAR-VIS、DTA-RW-MUTEX、DTA-ECC、DTA-MBIST。

维度与等价类（只列改变可观察行为或检错能力的维度）：
- 复位/扫描相位：reset 保持、扫描中（前 256 沿）、扫描完成；复位在途为 open。
- 操作类型：功能读、功能写、同拍读写、DFT 写/读、DFT 与功能并发（未定义）。
- 身份/地址：set 0、1、127、128、254、255、中间 set、全 256 set；way 0..3；读端口 0..3；MBIST array ID 0x20..0x27。
- 掩码：way_en 16 种取值（0、4 个单 way、6 个双 way、4 个三 way、全 1）；MBIST be[1:0] 4 种取值。
- 数据/编码：tag=0、36 个单 bit、多 bit 稀疏/稠密/固定随机；43-bit 原始行（含与合法 ECC 不一致的 raw 位）。
- 历史/前态：扫描后全零、已写非零、同 set 连续部分写、同 way 覆盖、写后紧邻读、重复读、DFT 写后功能读。
- 响应结果域：读返回目标 4-way 码字、读被阻塞/不接受、写提交后可见、零掩码写不改变但占端口、MBIST ack/outdata、扫描零码字；错误/fault/valid 响应域不适用（DUT 无 error/fault 端口且响应无 valid）。

## 类别 × 结果域矩阵

每格为场景 ID 与状态（planned/gap/na/out-of-domain）。planned 只是计划，不是 PASS；非 planned 原因见格内与 YAML behavior_matrix 的 reason。无场景的格子不是已覆盖。

| 行为族 | 正常完成（planned） | 边界/前态保留（planned） | 阻塞/冲突（planned） | 复位/扫描（planned） | 未确认/观察缺口（gap） | 出域/不适用（out-of-domain/na） |
|---|---|---|---|---|---|---|
| G-RESET | S-RST-SWEEP-ALL-ZERO | S-RST-HOLD-RESCAN, S-RST-SCAN-WRITE-IGNORED | S-RST-SCAN-BLOCK-READ, S-CLK-RST-READY-MASK | S-CLK-RST-ASYNC | S-RST-INFLIGHT-READ/WRITE/MBIST（DTA-RESET-INFLIGHT open） | na：无 reset-done/reset-ready 导出端口 |
| G-READ-CONSISTENCY | S-READ-4PORT-SAME, S-READ-4PORT-DIFFSET | S-READ-NO-SIDE-EFFECT | S-MUTEX-SAME-CYCLE-RW（跨族） | S-RST-SWEEP-ALL-ZERO（跨族） | S-MBIST-VIS-CROSSPORT（OBS-MBIST-VIS） | na：无 error/fault/valid 响应域 |
| G-ADDRESSING | S-SET-UNIQUE-256 | S-SET-BOUNDARY, S-SET-ISOLATION | — | — | S-MBIST-ADDR-PATH（OBS-MBIST-ADDR） | — |
| G-WRITE | S-WAY-MASK-SINGLE/DOUBLE/TRIPLE/ALL, S-WAR-4PORT-VIS, S-WAR-OVERWRITE-SAME-WAY | S-WAR-CONSECUTIVE-PARTIAL, S-WAR-WRITE-READ-TURNAROUND, S-WAY-MASK-ZERO | S-MUTEX-ZERO-MASK-BLOCK（跨族） | — | — | — |
| G-CONFLICT | S-MUTEX-READ-ONLY, S-MUTEX-WRITE-ONLY, S-MUTEX-SCAN-BLOCK | S-MUTEX-WRITE-HOLD-LEVEL, S-MUTEX-SAME-CYCLE-RW | S-MUTEX-ZERO-MASK-BLOCK | S-MUTEX-SCAN-BLOCK | S-MUTEX-PORT0-2-READY（OBS-READY-0..2）, S-MUTEX-RESP-VALID（OBS-RSP-VALID）, S-MBIST-CONCURRENT（OBS-MBIST-CONCURRENT） | na：无 write-ready 握手端口 |
| G-ECC | S-ECC-ZERO-TAG, S-ECC-SINGLE-BIT, S-ECC-MULTI-BIT | S-ECC-LINEARITY, S-ECC-LOCATION-INVARIANT | — | — | S-ECC-ORACLE-CONFIRM（OBS-ECC-FORMULA） | — |
| G-MBIST | S-MBIST-ACK-TIMING, S-MBIST-WRITE-READ-RAW, S-MBIST-BE-MASK, S-MBIST-UNSELECTED-BANK, S-MBIST-ALL-BROADCAST, S-MBIST-OUTDATA-SELECT | S-MBIST-VIS-CROSSPORT（可见性记录） | — | — | S-MBIST-ADDR-PATH（OBS-MBIST-ADDR）, S-MBIST-READ-LATENCY（2 vs 3 拍冲突）, S-MBIST-VIS-CROSSPORT（OBS-MBIST-VIS）, S-MBIST-CONCURRENT（OBS-MBIST-CONCURRENT） | out-of-domain：S-MBIST-ILLEGAL-ARRAY, S-MBIST-DFT-CTRL |

## 场景与独立 oracle 明细

下表为场景级关联摘要（合法前提与历史、合并/拆分依据、正确/错误差异、计划比较位置与状态）；完整机器记录见 YAML scenarios。planned/active 不代表已通过，nodeid 待后续实现。

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异（可检查区分点） | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| S-CLK-RST-ASYNC | 空闲时异步断言 reset，沿间保持后释放 | 独立覆盖异步断言沿 | ready 断言后即 0、无 reset-done；错误为等沿清或虚构握手 | 待实现 | active |
| S-CLK-RST-READY-MASK | reset/扫描/空闲/写拍四相位 | 覆盖 ready 表达式四类相位 | ready=~write_valid 且复位/扫描为 0；错误为写拍 ready=1 | 待实现 | active |
| S-RST-SWEEP-ALL-ZERO | 释放后计 256 沿，读 256 set × 4 way | 全 set 定向穷举 | 全部零码字；错误为拍数偏/残留旧值 | 待实现 | active |
| S-RST-SCAN-BLOCK-READ | 扫描前 256 沿持续读 | 扫描期读阻塞边界 | ready=0、读不接受、不比较未接受拍；错误为接受读 | 待实现 | active |
| S-RST-SCAN-WRITE-IGNORED | 扫描期写非零 tag 后扫描后读 | 扫描期写不提交（inferred） | 扫描中写不改零码字、扫描后写生效 | 待实现 | active |
| S-RST-HOLD-RESCAN | reset 保持多拍后释放重扫 | reset 保持电平历史 | 保持期 ready=0、释放后从 set0 重扫 | 待实现 | active |
| S-RST-INFLIGHT-READ | 在途读遇 reset | 复位取消 open | 待 owner 确认；仅记录复位前后响应 | 待 owner | deferred |
| S-RST-INFLIGHT-WRITE | 在途写遇 reset | 复位取消 open | 待 owner 确认提交/取消边界 | 待 owner | deferred |
| S-RST-INFLIGHT-MBIST | MBIST 在途遇 reset | 复位取消 open | 待 owner 确认 ack/outdata 取消 | 待 owner | deferred |
| S-READ-4PORT-SAME | 写 4 way 后 4 端口同拍同 set 读 | 4 副本一致主结果域 | 4 端口返回相同 4-way；错误为副本不一致 | 待实现 | active |
| S-READ-4PORT-DIFFSET | 4 端口同拍读不同 set | 端口地址独立交叉 | 各返回自身 idx set；错误为 set 混淆 | 待实现 | active |
| S-READ-NO-SIDE-EFFECT | 重复/背靠背读后复读 | 读无副作用历史 | 重复读一致且存储不变 | 待实现 | active |
| S-SET-BOUNDARY | 写 set 0/1/127/128/254/255 并读对照 | 边界与 64-set 代表点 | 仅目标更新、边界同构；错误为别名/错位 | 待实现 | active |
| S-SET-ISOLATION | 写中间/255 后读其他 set | 跨 set 污染 | 非目标 set 不变 | 待实现 | active |
| S-SET-UNIQUE-256 | 256 set 唯一 tag 全遍历读 | 全 set 穷举 | 每 set 唯一可区分；错误为回绕/别名 | 待实现 | active |
| S-WAY-MASK-SINGLE | 预置 4 way，4 个单掩码写读 | popcount=1 四等价类 | 仅对应 way 更新；错误为位序/污染 | 待实现 | active |
| S-WAY-MASK-DOUBLE | 6 个双掩码写读 | popcount=2 全 6 掩码 | 两置位 way 更新；错误为 bank 映射错 | 待实现 | active |
| S-WAY-MASK-TRIPLE | 4 个三掩码写读 | popcount=3 全 4 掩码 | 3 更新 1 保留 | 待实现 | active |
| S-WAY-MASK-ALL | 1111 写读 | 全掩码 | 4 way 更新；错误为漏 way | 待实现 | active |
| S-WAY-MASK-ZERO | 预置非零，0000 写并同拍读 | 零掩码占端口边界 | ready=0、读不接受、存储不变 | 待实现 | active |
| S-WAR-4PORT-VIS | 写后 4 端口读同 set | 写后可见主结果域 | 4 端口均见新码字 | 待实现 | active |
| S-WAR-CONSECUTIVE-PARTIAL | 同 set 连续写不同 way | 部分写顺序历史 | 各 way 保留最近值 | 待实现 | active |
| S-WAR-OVERWRITE-SAME-WAY | 同 way 连续覆盖写 | 最后写者胜 | 读到最近值；错误为旧值残留 | 待实现 | active |
| S-WAR-WRITE-READ-TURNAROUND | 写拍后紧邻读拍 | 最小写读间隔 | 写拍 ready=0、下一拍读到新值 | 待实现 | active |
| S-MUTEX-READ-ONLY | 无写时单拍/背靠背读 | 读接受与延迟 | ready=1、逐笔返回目标码字 | 待实现 | active |
| S-MUTEX-WRITE-ONLY | 只写一拍后读 | 写拍阻塞与恢复 | 写拍 ready=0、写后 ready=1 | 待实现 | active |
| S-MUTEX-SAME-CYCLE-RW | 同拍读写同/不同 set | 同拍竞争两结果域 | ready=0、读不接受、写提交、不比较冲突响应 | 待实现 | active |
| S-MUTEX-WRITE-HOLD-LEVEL | write_valid 保持多拍 | 保持电平语义 | 保持期 ready 持续 0 | 待实现 | active |
| S-MUTEX-ZERO-MASK-BLOCK | 零掩码写同拍读 | 零掩码占端口 | ready=0、读不接受、存储不变 | 待实现 | active |
| S-MUTEX-SCAN-BLOCK | 扫描期读后复读 | 扫描相位阻塞 | 扫描期 ready=0、扫描后接受 | 待实现 | active |
| S-MUTEX-PORT0-2-READY | 尝试直接采样端口 0..2 ready | 观察缺口独立处置 | 无法直接观察，仅端口 3 代表间接核对 | 待 owner/生成流程 | deferred |
| S-MUTEX-RESP-VALID | 尝试直接检查响应 valid | 观察缺口独立处置 | 无 valid，只在接受读下一拍比较 | 待 owner/上层 | deferred |
| S-ECC-ZERO-TAG | tag=0 多 set/way 写读 | 零码字边界 | 43-bit 全 0 | 待实现 | active |
| S-ECC-SINGLE-BIT | 36 单 bit tag 写读 | 单 bit 敏感穷举 | tag 原样、校验差异非零 | 待实现 | active |
| S-ECC-MULTI-BIT | 全1/交替/稀疏/固定随机 | 多 bit 形态 | 匹配线性公式 | 待实现 | active |
| S-ECC-LINEARITY | 写 a、b、a^b 比较 | 独立代数性质 | c(a^b)=c(a)^c(b) | 待实现 | active |
| S-ECC-LOCATION-INVARIANT | 同 tag 跨 set/way/端口 | 位置无关性质 | 码字完全相同 | 待实现 | active |
| S-ECC-ORACLE-CONFIRM | 等待独立 SECDED 规格 | 独立依据缺口 | 绝对公式无独立判据（OBS-ECC-FORMULA） | 待 owner | deferred |
| S-MBIST-ACK-TIMING | 8 合法 array 单拍 req | 8 ID 穷举 | 下一拍 ack 单拍有效 | 待实现 | active |
| S-MBIST-WRITE-READ-RAW | 8 array 写 raw 后 DFT 读+功能读 | ECC 旁路与原始行 | raw 高低 43-bit 保留不经 ECC | 待实现 | active |
| S-MBIST-BE-MASK | be=00/01/10/11 写读 | 4 掩码穷举 | be[0]低/be[1]高，未选保留 | 待实现 | active |
| S-MBIST-UNSELECTED-BANK | 预置 8 bank 后只选一个写 | 未选 bank 隔离 | 仅选中 bank 变化 | 待实现 | active |
| S-MBIST-ALL-BROADCAST | all=1 与合法 array 读写 | all 广播结果域 | 读写广播 8 bank、outdata 仅选命中 bank | 待实现 | active |
| S-MBIST-OUTDATA-SELECT | 8 bank 不同行多 array 读 | 输出选择 | outdata=选中 bank 行；错误为混合/恒 0 | 待实现 | active |
| S-MBIST-ADDR-PATH | 可区分 addr/addr_rd 定位 set | 地址路径 characterization | 记录实现用 addr_rd[7:0]；不自动判对错 | 待 owner 确认 | active |
| S-MBIST-READ-LATENCY | 逐拍记录 ack/outdata 拍数 | 时序冲突 characterization | 记录实际拍数；2 vs 3 拍冲突保留 | 待 owner 确认 | active |
| S-MBIST-VIS-CROSSPORT | DFT 写单 bank 后 4 端口读 | 可见性记录+合同缺口 | 记录可见/不可见端口；跨端口不作无条件期望 | 待 owner 确认 | active |
| S-MBIST-CONCURRENT | ack 拍同拍驱动功能读/写 | 并发规则 open | 仅记录现象，不判功能反例 | 待 owner | deferred |
| S-MBIST-ILLEGAL-ARRAY | array 在 0x20..0x27 之外 | 出域输入独立处置 | 非合法功能对象，现象仅记录 | 不纳入功能判定 | out-of-domain |
| S-MBIST-DFT-CTRL | sigFromSrams_bore_* 非零 | 出域残余独立处置 | 非功能行为，不为覆盖制造非零 | 不纳入功能判定 | out-of-domain |

## 独立 oracle 来源与适用域

| oracle 来源（版本/条款） | 适用域 | 身份与粒度映射 | 实现位置（计划） | 代表性错误算法/反例 | 正负对照 | 待确认项 |
|---|---|---|---|---|---|---|
| DTA 设计规格（DTA-FP-001..008、DTA-* requirements；全部 inferred） | 全部功能候选合同 | set idx 8-bit × way 4 × 端口 4 × 43-bit；MBIST array 6-bit | 环境 checker/参考表（后续实现） | set 别名、way 位序交换、零掩码误写、读副作用、写不阻塞读 | 合法输入与错误模型变体产生不同观察 | 设计 owner 未签核 |
| 独立复位/扫描模型 | DTA-CLK-RST、DTA-RESET | 每上升沿；set 0..255 递增；256 沿 | checker 复位状态机 | 255/257 拍、扫描期 ready=1、扫描期写提交 | 合法释放 vs 错误拍数/未阻塞读 | 扫描生效沿/拍数 inferred |
| 独立 256×4 写历史码字表 | DTA-READ-REP、SET-ADDR、WAY-MASK、WAR-VIS | (set,way)→43-bit；端口身份独立 | checker 影子表 | 跨 set 污染、way 掩码错、旧值残留、读改变表 | 写历史 vs 丢写/多写变体 | ECC 常量 inferred |
| 独立线性 XOR 公式与代数性质 | DTA-ECC | 36 tag→7 ECC→43 码字；位序 [42:36]/[35:0] | checker ECC 函数+性质断言 | 漏 parity、位序错、非线性、位置相关 | 零/线性/单 bit 敏感/位置不变 | OBS-ECC-FORMULA |
| 独立 MBIST 流水与原始行模型 | DTA-MBIST | array 0x20..0x27→bank/副本/way；86-bit 行高低 43-bit | checker MBIST 模型 | raw 行过 ECC、be 位交换、未选 bank 被写/输出、用 addr | all=0/1、8 array、4 be 正负对照 | OBS-MBIST-ADDR/VIS/CONCURRENT、2 vs 3 拍 |
| 独立接受/时序模型 | DTA-RW-MUTEX、DTA-CLK-RST | 每拍 ~wen & read_valid；响应下一拍 | checker 采样调度与接受账本 | 写拍响应当读结果、冲突拍比较、漏接受 | 合法读/写/冲突/保持电平对照 | OBS-RSP-VALID、OBS-READY-0..2 |
| 端口与协议观察模型 | 全部 | 顶层端口位宽与方向清单 | 观察器绑定 | 虚构 write-ready/reset-done/read way_en/响应 valid | 实际端口 vs 虚构握手 | OBS-WRITE-READY-VADDR、OBS-READ-WAYEN、OBS-RESET-DONE |
| array ID 映射表 | DTA-MBIST | 0x20..0x27→array_0..3 bank0/1→端口 0..3 way0..3 与 bore_0..7 | 独立映射常量表 | 映射错位导致错 bank/端口 | 8 ID 逐一写读核对映射 | OBS-MBIST-VIS |

身份/粒度说明：读身份由输入端口号、io_read_p_bits_idx 与 way 号共同确定，不从返回数据反推；set 身份由 8-bit idx 确定；way 身份由 way_en 位与 bank 高低 43-bit 映射确定；MBIST 身份由 6-bit array ID、地址（addr_rd[7:0] 路径待确认）与 be 掩码确定。ECC 公式常量来自生成 RTL，仅作 characterization；性质检查与绝对公式确认分开记录。模型和 DUT 不共享 expected 来源，模型自检不替代 DUT 运行。

## 大空间与抽样说明

- set 空间 256：S-RST-SWEEP-ALL-ZERO 与 S-SET-UNIQUE-256 定向穷举全部 256 set；其余场景用边界 0/1/127/128/254/255 与中间代表，不做全笛卡尔积。
- way_en 空间 16：5 个 WAY-MASK 场景穷举全部 16 种掩码；与 256 set × 4 端口不展开全笛卡尔，改为边界 set × 代表掩码、连续部分写 × way 历史交叉。
- tag 空间 2^36：tag=0、36 个单 bit（穷举单 bit 敏感）、全 1/交替/稀疏/固定随机多 bit，以及线性与位置不变性质；不做随机大样本穷举（随机阶段另行安排）。
- 读端口与 set 交叉：4 端口同 set、4 端口不同 set、同拍读写（同/不同 set）、背靠背读；不穷举 4^4 组合。
- MBIST：8 个合法 array ID 与 4 个 be 掩码穷举；all=0/1 定向对照；addr/addr_rd 用可区分探针；非法 array 与非零 DFT 控制明确出域。
- 复位/扫描：覆盖异步断言、reset 保持、扫描中、扫描完成与在途（open）；扫描全 256 set 由 S-RST-SWEEP-ALL-ZERO 结清。

## 未分类输入、字段与历史

- 非法 bore_array（0x20..0x27 之外且 all=0）：S-MBIST-ILLEGAL-ARRAY（out-of-domain），不得作为功能反例。
- 非零 sigFromSrams_bore_*（56 输入）：S-MBIST-DFT-CTRL（out-of-domain，OBS-DFT-CTRL）。
- 读 way_en（Scala 存在但顶层未导出，OBS-READ-WAYEN）：未证明/裁剪候选，不要求 DUT 输出不存在字段，不形成激励。
- 写 ready 与 vaddr（OBS-WRITE-READY-VADDR）：顶层无端口，不虚构写背压握手；vaddr 属上层字段。
- 响应 valid（OBS-RSP-VALID）：S-MUTEX-RESP-VALID（deferred/gap），只在已接受读下一拍比较。
- 端口 0..2 ready（OBS-READY-0..2）：S-MUTEX-PORT0-2-READY（deferred/gap），以共享接受条件与端口 3 代表间接核对。
- 复位完成/扫描忙（OBS-RESET-DONE）：内部 rst_cnt 无导出，仅以 ready 与扫描后读响应间接核对；扫描拍数/生效沿保持 inferred。
- 复位在途取消（DTA-RESET-INFLIGHT open）：S-RST-INFLIGHT-READ/WRITE/MBIST（deferred/gap）。
- MBIST 单副本写跨端口可见性（OBS-MBIST-VIS open）：S-MBIST-VIS-CROSSPORT（gap）。
- MBIST 地址路径（OBS-MBIST-ADDR open）：S-MBIST-ADDR-PATH（gap 合同确认，characterization 计划）。
- MBIST 并发（OBS-MBIST-CONCURRENT open）：S-MBIST-CONCURRENT（deferred/gap）。
- MBIST 读延迟冲突（FP-008 2 拍 vs RTL/历史 3 拍）：S-MBIST-READ-LATENCY（gap 合同确认，实际拍数采集计划）。
- ECC 绝对编码公式（OBS-ECC-FORMULA）：S-ECC-ORACLE-CONFIRM（deferred/gap）。
- 上层责任（父级仲裁、DCacheWrapper assert、Uncache/WPU/CSR/L2、DFT 控制器与时钟门控策略）：不属本 DUT 功能验证范围，由上层/DFT 承接。

## 实现与检查（计划）

后续阶段按 @pytest.mark.scenario("<ID>") 将场景关联到真实用例；checker 使用独立写历史/扫描模型/MBIST 模型与独立采样调度，在每个已接受读的下一拍比较 io_resp_*、在每个 MBIST 请求捕获沿后检查 ack/outdata、在每沿前采样 io_read_3_ready；完成义务按场景 completion 结清（如 256 set × 4 way、全部 16 way 掩码、8 array × be 掩码、接受读逐笔对账）。功能覆盖组计划覆盖 reset、read、write、conflict、mbist 的合法 bin 与关键交叉，bin 必须来自已比较真实事务。此阶段不运行 DUT、不填写 pass/fail；后续执行结果与 nodeid 由同轮运行与报告给出。

## 退出与残余

全部 active 场景需在后续阶段实现并在当前真实 native 构建上执行，具备独立 expected、实际比较与 completion 后才可声明 checked。deferred/gap 场景（复位在途、端口 0..2 ready、响应 valid、ECC 独立公式、MBIST 地址路径/可见性/并发/读延迟）在 owner/上层确认前保持未证明；out-of-domain（非法 array、非零 DFT 控制）不计入功能通过。本阶段所有矩阵项为 planned/gap/na/out-of-domain，不声称任何行为已通过；未分类项已显式列出，不以“其他”兜底。

```yaml
kind: verification
dut: DuplicatedTagArray
behavior_matrix:
- scenario: S-CLK-RST-ASYNC
  outcome: reset 异步断言后 io_read_3_ready 立即为 0 且无 reset-done 端口
  status: planned
- scenario: S-CLK-RST-READY-MASK
  outcome: ready = ~io_write_valid 在 reset/扫描/空闲/写拍四类相位的取值
  status: planned
- scenario: S-RST-SWEEP-ALL-ZERO
  outcome: 256 拍扫描完成后全部 256 set × 4 way 读回零码字
  status: planned
- scenario: S-RST-SCAN-BLOCK-READ
  outcome: 扫描期间 ready=0 且读不被接受
  status: planned
- scenario: S-RST-SCAN-WRITE-IGNORED
  outcome: 扫描期间功能写不提交、扫描后写才生效
  status: planned
- scenario: S-RST-HOLD-RESCAN
  outcome: reset 保持多拍后释放从 set 0 重扫 256 拍
  status: planned
- scenario: S-RST-INFLIGHT-READ
  outcome: 在途读遇复位的取消/终态
  status: gap
  reason: DTA-RESET-INFLIGHT open：设计 owner 未确认复位生效沿与在途读取消语义
- scenario: S-RST-INFLIGHT-WRITE
  outcome: 在途写遇复位的提交/取消边界
  status: gap
  reason: DTA-RESET-INFLIGHT open：设计 owner 未确认未提交/已提交写终态与复位生效沿
- scenario: S-RST-INFLIGHT-MBIST
  outcome: 在途 MBIST 流水遇复位的取消/终态
  status: gap
  reason: DTA-RESET-INFLIGHT open：设计 owner 未确认 MBIST 在途复位取消与终态
- scenario: S-READ-4PORT-SAME
  outcome: 4 端口同拍同 set 读返回一致 4-way 码字
  status: planned
- scenario: S-READ-4PORT-SAME
  outcome: 读响应携带 error/fault/valid 状态的结果域
  status: na
  reason: DUT 读响应无 valid、无 error/fault 端口，合同不含错误响应结果域
- scenario: S-READ-4PORT-DIFFSET
  outcome: 4 端口同拍不同 set 读各自返回目标 set 码字
  status: planned
- scenario: S-READ-NO-SIDE-EFFECT
  outcome: 重复读不改变任何 set/way 存储
  status: planned
- scenario: S-SET-BOUNDARY
  outcome: set 0/1/127/128/254/255 独立寻址且边界同构
  status: planned
- scenario: S-SET-ISOLATION
  outcome: 写某 set 不污染其他 set
  status: planned
- scenario: S-SET-UNIQUE-256
  outcome: 256 个 set 唯一映射无别名/串扰
  status: planned
- scenario: S-WAY-MASK-SINGLE
  outcome: 单 way 掩码仅更新置位 way
  status: planned
- scenario: S-WAY-MASK-DOUBLE
  outcome: 6 种双 way 掩码更新与保留
  status: planned
- scenario: S-WAY-MASK-TRIPLE
  outcome: 4 种三 way 掩码更新与保留
  status: planned
- scenario: S-WAY-MASK-ALL
  outcome: 全 way 掩码更新 4 way
  status: planned
- scenario: S-WAY-MASK-ZERO
  outcome: 零掩码不改变存储但仍占写端口（ready=0）
  status: planned
- scenario: S-WAR-4PORT-VIS
  outcome: 写提交后 4 个读端口均可见新码字
  status: planned
- scenario: S-WAR-CONSECUTIVE-PARTIAL
  outcome: 同 set 连续部分写各 way 保留最近值
  status: planned
- scenario: S-WAR-OVERWRITE-SAME-WAY
  outcome: 同 way 覆盖写最后值胜出
  status: planned
- scenario: S-WAR-WRITE-READ-TURNAROUND
  outcome: 写拍后紧邻读拍可见新值
  status: planned
- scenario: S-MUTEX-READ-ONLY
  outcome: 只读与背靠背读均被接受并返回目标码字
  status: planned
- scenario: S-MUTEX-WRITE-ONLY
  outcome: 写拍 ready=0 写后 ready 恢复
  status: planned
- scenario: S-MUTEX-SAME-CYCLE-RW
  outcome: 同拍读写读被拒绝且写提交、未接受拍响应不比较
  status: planned
- scenario: S-MUTEX-WRITE-HOLD-LEVEL
  outcome: write_valid 保持电平期间 ready 持续 0
  status: planned
- scenario: S-MUTEX-ZERO-MASK-BLOCK
  outcome: way_en=0 写拍仍阻塞读
  status: planned
- scenario: S-MUTEX-SCAN-BLOCK
  outcome: 扫描期间读被阻塞、扫描后接受
  status: planned
- scenario: S-MUTEX-PORT0-2-READY
  outcome: 端口 0..2 独立 ready 直接比较
  status: gap
  reason: OBS-READY-0..2：顶层仅导出 io_read_3_ready，端口 0..2 ready 未导出，只能按共享接受条件与端口 3 代表间接核对
- scenario: S-MUTEX-RESP-VALID
  outcome: 读响应 valid 端口直接检查
  status: gap
  reason: OBS-RSP-VALID：io_resp 无 valid 导出，只能在独立判定已接受读的下一拍比较；未接受拍响应不具合同语义
- scenario: S-ECC-ZERO-TAG
  outcome: tag=0 码字为 0
  status: planned
- scenario: S-ECC-SINGLE-BIT
  outcome: 36 个单 bit tag 码字与校验差异非零
  status: planned
- scenario: S-ECC-MULTI-BIT
  outcome: 稀疏/稠密/固定随机 tag 码字匹配线性公式
  status: planned
- scenario: S-ECC-LINEARITY
  outcome: ecc(a^b)=ecc(a)^ecc(b) 线性性质
  status: planned
- scenario: S-ECC-LOCATION-INVARIANT
  outcome: 同 tag 跨 set/way/端口码字一致
  status: planned
- scenario: S-ECC-ORACLE-CONFIRM
  outcome: 绝对 SECDED 编码正确性的独立确认
  status: gap
  reason: OBS-ECC-FORMULA：独立 SECDED 规格未提供，当前 XOR 常量来自生成 RTL；性质与公式匹配仅作 characterization
- scenario: S-MBIST-ACK-TIMING
  outcome: 合法 array 0x20..0x27 请求下一拍 ack 单拍有效
  status: planned
- scenario: S-MBIST-WRITE-READ-RAW
  outcome: DFT 写/读绕过 ECC 保留原始 86-bit 行
  status: planned
- scenario: S-MBIST-WRITE-READ-RAW
  outcome: DFT 读延迟 2 拍 vs 3 拍冲突的正式判据
  status: gap
  reason: DTA-FP-008 写请求后第二拍，RTL 流水与历史观察为 3 拍；两侧证据保留，待设计 owner 确认
- scenario: S-MBIST-BE-MASK
  outcome: be[1:0] 高低 43-bit 部分写与保留
  status: planned
- scenario: S-MBIST-UNSELECTED-BANK
  outcome: 仅选中 bank 被写、未选中 7 bank 不变
  status: planned
- scenario: S-MBIST-ALL-BROADCAST
  outcome: all=1 广播读写到 8 bank 且 outdata 仅选 arrayReg 命中 bank
  status: planned
- scenario: S-MBIST-OUTDATA-SELECT
  outcome: outdata 仅来自选中 bank 不混合其他 bank
  status: planned
- scenario: S-MBIST-ADDR-PATH
  outcome: 可区分 addr/addr_rd 记录实际寻址路径（characterization）
  status: planned
- scenario: S-MBIST-ADDR-PATH
  outcome: DFT 写/读地址路径的独立合同确认
  status: gap
  reason: OBS-MBIST-ADDR：RTL 对读写均使用 addr_rd[7:0] 且忽略 addr/bit8，是否预期复用待 owner 确认
- scenario: S-MBIST-READ-LATENCY
  outcome: 逐拍采集 ack 与 outdata 延迟拍数
  status: planned
- scenario: S-MBIST-READ-LATENCY
  outcome: DFT 读延迟正式合同确认
  status: gap
  reason: DTA-FP-008 2 拍与 RTL/历史 3 拍冲突待 owner 确认
- scenario: S-MBIST-VIS-CROSSPORT
  outcome: 按映射记录单副本写后各端口可见性
  status: planned
- scenario: S-MBIST-VIS-CROSSPORT
  outcome: 单副本 DFT 写后跨端口一致性判定
  status: gap
  reason: OBS-MBIST-VIS：未确认 DFT 写应作用于单 bank 还是全副本，跨端口一致性待 owner 明确
- scenario: S-MBIST-CONCURRENT
  outcome: MBIST 与功能事务并发的优先级/ready 合同
  status: gap
  reason: OBS-MBIST-CONCURRENT：并发规则未定义，合法域暂按互斥组织；仅作有界现象观察
- scenario: S-MBIST-ILLEGAL-ARRAY
  outcome: 非法 array ID 请求的功能验收
  status: out-of-domain
  reason: bore_array 超出合法范围 0x20..0x27 且 all=0，不属本 DUT 合法功能对象；RTL 现象仅记录
- scenario: S-MBIST-DFT-CTRL
  outcome: 非零 DFT 控制输入的功能验收
  status: out-of-domain
  reason: OBS-DFT-CTRL：功能模式下 sigFromSrams_bore_* 应恒 0，非零门控/ram_hold 行为属 DFT 范围外残余
scenarios:
- id: S-CLK-RST-ASYNC
  requirement: DTA-CLK-RST
  stimulus: 连续驱动 clock；扫描完成后功能空闲（io_read_*_valid=0、io_write_valid=0、sigFromSrams_bore_*=0），在时钟沿之间异步将 reset 置高保持若干拍后释放；复位断言期间不等待
    clock 沿采样 io_read_3_ready。
  expected: reset 高有效异步清控制状态：断言后 io_read_3_ready 立即为 0 且不依赖 clock 沿；顶层无 reset-ready/reset-done 导出端口；释放后进入 256 拍扫描并恢复 ready=~io_write_valid。
  oracle: 设计规格 DTA-CLK-RST/DTA-RESET（inferred）+ 独立异步复位模型；顶层端口清单（无 reset-done）。
  completion: 记录 reset 断言前后逐拍 io_read_3_ready，确认断言后为 0；确认无 reset-done 端口；完成扫描后确认 ready 恢复并至少有接受读。
  status: active
- id: S-CLK-RST-READY-MASK
  requirement: DTA-CLK-RST
  stimulus: 覆盖四类相位（reset=1、扫描中 rst_cnt<256、扫描完成后 io_write_valid=0、扫描完成后 io_write_valid=1）驱动合法输入；每沿前采样 io_read_3_ready；扫描完成后分别撤销/保持
    io_write_valid 观察 ready 变化。
  expected: reset=1 与扫描中 io_read_3_ready=0；扫描完成后 io_read_3_ready=~io_write_valid（写有效 0、空闲 1）；端口 0..2 ready 无导出，仅端口 3 为 8 bank
    公共条件的导出代表。
  oracle: 独立接受条件模型 wen=~rst_cnt[8]|io_write_valid、ready=~wen（DTA-CLK-RST/DTA-RW-MUTEX inferred）。
  completion: 四类相位的 ready 采样全部与模型一致；记录端口 0..2 ready 观察缺口 OBS-READY-0..2。
  status: active
- id: S-RST-SWEEP-ALL-ZERO
  requirement: DTA-RESET
  stimulus: 施加 reset 并释放；释放后计数 256 个 clock 上升沿；扫描完成后由上游读端口角色在 io_read_0..3_valid=1 与 idx 0..255 上遍历合法读（覆盖 4 端口与全部 256 set），在已接受读的下一拍采样
    4 端口 4-way 43-bit 响应。
  expected: 释放后第 1..256 个上升沿逐 set 0..255 写全 way 43-bit 零码字；扫描期间 io_read_3_ready=0；扫描完成后全部 256 set × 4 way 读回 0x0，且 io_read_3_ready=1（write_valid=0）。
  oracle: 独立复位扫描模型（256 拍、set 递增、全 way 零码字）+ DTA-RESET（inferred）。
  completion: 256 set × 4 way 全部读取并逐项比较为零；扫描 ready 低区间与第 256 沿边界已核对；无未结清接受读。
  status: active
- id: S-RST-SCAN-BLOCK-READ
  requirement: DTA-RESET
  stimulus: reset 释放后的前 256 个 clock 上升沿内，持续在 io_read_0..3_valid=1 并给 idx；每沿前采样 io_read_3_ready；不比较未接受拍响应；扫描完成后再发起合法读。
  expected: 扫描期间 io_read_3_ready=0，所有读请求按独立接受条件均不被接受；未接受拍 io_resp 无合同语义、不比较；扫描完成后合法读被接受并返回零码字。
  oracle: 独立接受条件模型（rst_cnt[8]=0 -> ready=0）+ OBS-RSP-VALID 规则。
  completion: 扫描期间每次读尝试均判未接受且 ready=0；扫描完成后至少一次接受读比较零码字；未接受拍响应未被用于判定。
  status: active
- id: S-RST-SCAN-WRITE-IGNORED
  requirement: DTA-RESET
  stimulus: 扫描期间（rst_cnt[8]=0）在 io_write_valid=1 上驱动非零 io_write_bits_tag、way_en=0xF 与目标 idx；扫描完成后从合法读端口读取该 set；随后在扫描完成后写同
    set 再读。
  expected: 扫描期间功能写不提交（该 set 扫描后仍为 43-bit 零码字）；扫描完成后功能写提交并读回新码字；扫描期间写拍不产生有效读接受。
  oracle: 独立扫描/写选择模型（扫描时写地址/数据/掩码由扫描选择覆盖）+ DTA-RESET（inferred，扫描中写不提交待 owner 确认）。
  completion: 扫描中写拍后读目标 set 确认全零；扫描完成后写同 set 再读确认新值可见；记录该语义为 inferred 待确认。
  status: active
- id: S-RST-HOLD-RESCAN
  requirement: DTA-RESET
  stimulus: reset 保持高电平多拍且 clock 持续翻转（期间不发起功能事务）；随后释放 reset 并计 256 个 clock 上升沿；扫描完成后读取 set 0、中间 set 与 set 255 的 4 way。
  expected: reset 保持期间 io_read_3_ready=0；释放后从 set 0 重新扫描 256 拍；扫描完成后全部目标 set × 4 way 为零码字。
  oracle: 独立复位/扫描模型（异步清 rst_cnt、释放后 256 拍递增扫描）+ DTA-RESET（inferred）。
  completion: reset 保持期 ready=0 与释放后 256 拍边界核对；扫描后 set 0/中间/255 的 4-way 比较完成。
  status: active
- id: S-RST-INFLIGHT-READ
  requirement: DTA-RESET-INFLIGHT
  stimulus: 扫描完成后写入非零数据；发起合法读并在其被接受后下一拍之前或响应窗口内异步施加 reset；释放后重新扫描并读取原 set。
  expected: 待设计 owner 确认在途读响应取消/终态；当前只记录复位沿前后 io_resp_* 与重扫后码字，不将实现现象当作合同。
  oracle: 尚无独立依据（DTA-RESET-INFLIGHT open）；仅记录两侧证据。
  completion: owner 确认复位生效沿与在途读终态后定义比较规则并补充成对实验；确认前保持 deferred，不计入 checked。
  status: deferred
  reason: DTA-RESET-INFLIGHT open：设计 owner 需确认在途读取消语义、复位生效沿与终态。
- id: S-RST-INFLIGHT-WRITE
  requirement: DTA-RESET-INFLIGHT
  stimulus: 扫描完成后在 io_write_valid=1 的写拍或提交沿附近异步施加 reset；释放后重扫并读取目标 set。
  expected: 待设计 owner 确认在途/未提交写的取消边界与重扫覆盖终态。
  oracle: 尚无独立依据（DTA-RESET-INFLIGHT open）。
  completion: owner 确认后定义已提交/未提交写的终态判据并补充实验；当前 deferred。
  status: deferred
  reason: DTA-RESET-INFLIGHT open：写提交/取消边界与复位生效沿未确认。
- id: S-RST-INFLIGHT-MBIST
  requirement: DTA-RESET-INFLIGHT
  stimulus: 在 MBIST 请求捕获沿或 bore_ack 流水在途时异步施加 reset；释放后重扫并观察 bore_ack/outdata 与读回。
  expected: 待设计 owner 确认 MBIST 流水取消与复位后终态；当前只记录现象。
  oracle: 尚无独立依据（DTA-RESET-INFLIGHT open）。
  completion: owner 确认后定义 MBIST 在途复位判据；当前 deferred。
  status: deferred
  reason: DTA-RESET-INFLIGHT open：MBIST 在途复位取消与终态未确认。
- id: S-READ-4PORT-SAME
  requirement: DTA-READ-REP
  stimulus: 扫描完成后通过功能写口写入同一 set 的 4 个可区分 way 码字（way_en=0xF，4 个 way 对应可区分 tag）；随后在 io_read_0..3_valid=1 上同拍给出同一 set idx；每沿前采样
    ready，在独立判定已接受读的下一拍采样 4 端口 × 4 way 43-bit 响应。
  expected: 4 个读端口均返回相同的 4×43-bit 码字，等于独立写历史中 way0..3 的码字；4 副本一致；无额外响应。
  oracle: 独立 256×4 写历史码字表（由输入 tag 与 ECC 模型建立，不读取 DUT 内部）。
  completion: 所有发起且被接受的端口读均逐 way 比较并确认 4 端口一致；未接受拍不作判据。
  status: active
- id: S-READ-4PORT-DIFFSET
  requirement: DTA-READ-REP
  stimulus: 向多个 set（含 0/1/127/128/254/255 与中间 set）写入可区分码字；同拍在 io_read_0..3_valid=1 上分别给不同 set idx；下一拍采样各端口响应。
  expected: 每个端口返回其自身 idx 对应 set 的 4-way 码字，端口间无 set 串扰；4 副本各自按读地址返回。
  oracle: 独立 256×4 写历史表 + 输入端口/idx 历史。
  completion: 每个端口接受读均与对应 set 比较；不同 set 组合无串扰已核对。
  status: active
- id: S-READ-NO-SIDE-EFFECT
  requirement: DTA-READ-REP
  stimulus: 写入多个 set 的非零码字后，对同一 set 做跨端口重复读与背靠背读，再复读相关 set 及其邻接 set；在已接受读下一拍采样响应。
  expected: 重复读返回相同码字；所有读后存储与写历史一致（读不改变任何 set/way）；无写副作用。
  oracle: 独立写历史模型（读不更新影子表）。
  completion: 重复读与读后相关 set 比较全部结清，确认存储未变化。
  status: active
- id: S-SET-BOUNDARY
  requirement: DTA-SET-ADDR
  stimulus: 扫描完成后分别向 set 0、1、127、128、254、255 写入不同 tag（way_en=0xF）；每次写后合法读目标 set 与对照 set（邻接及跨 64-set 区间，如 0↔1/255、127↔126/128、255↔0/254）。
  expected: 仅目标 set 更新为对应码字，对照 set 保持历史值（初始零或先前写值）；set 0/255 与中间 set 行为同构。
  oracle: 独立 256×4 码字表按 8-bit idx 建模 + 写入历史。
  completion: 每个目标 set 与对照 set 的 4-way 读比较完成；边界 set 0/1/127/128/254/255 全部覆盖。
  status: active
- id: S-SET-ISOLATION
  requirement: DTA-SET-ADDR
  stimulus: 向中间 set（如 128）写一次后读取其他 set（至少 0/127/129/255）；再向 set 255 写后读取 0/254；在已接受读下一拍采样 4-way 响应。
  expected: 写某 set 不修改任何其他 set；目标外 set 保持历史值；无跨 set 污染。
  oracle: 独立写历史模型。
  completion: 所有对照 set 的 4-way 读比较完成并确认未变化。
  status: active
- id: S-SET-UNIQUE-256
  requirement: DTA-SET-ADDR
  stimulus: 为全部 256 个 set 各写入唯一可区分 tag（按 set 编号编码，覆盖不同 way_en），随后遍历合法读全部 256 set × 4 way；在已接受读下一拍采样响应。
  expected: 每个 set 读出其唯一写入码字，无地址别名、回绕或串扰；任意两 set 可区分。
  oracle: 独立 256×4 写历史码字表。
  completion: 256 set 写读全部比较结清，无遗漏/别名。
  status: active
- id: S-WAY-MASK-SINGLE
  requirement: DTA-WAY-MASK
  stimulus: 预置目标 set 的 4 个 way 为非零可区分码字；分别以 io_write_bits_way_en=0001、0010、0100、1000 写不同 tag（每次记录前态）；写拍采样 io_read_3_ready；写后合法读回
    4 way。
  expected: bit0 更新 way0、bit1 更新 way1、bit2 更新 way2、bit3 更新 way3；未置位 way 保持原值；写拍 io_read_3_ready=0。
  oracle: 独立 way 掩码模型（bit→way 映射）与写历史。
  completion: 4 个单 way 掩码各自写后 4-way 读比较完成；写拍 ready=0 已核对。
  status: active
- id: S-WAY-MASK-DOUBLE
  requirement: DTA-WAY-MASK
  stimulus: 预置 4 way 非零；覆盖 6 个双 way 掩码 0011/0101/1001/0110/1010/1100，各写不同 tag；写后合法读回 4 way。
  expected: 每个掩码仅两个置位 way 更新，其余两个保持；跨 bank 组合（0101/1010 等）按 bit 映射正确分配 bank0/bank1。
  oracle: 独立 way 掩码模型与写历史。
  completion: 6 个双掩码全部写后 4-way 比较结清。
  status: active
- id: S-WAY-MASK-TRIPLE
  requirement: DTA-WAY-MASK
  stimulus: 预置 4 way 非零；覆盖 4 个三 way 掩码 0111/1011/1101/1110，各写不同 tag；写后合法读回 4 way。
  expected: 每个掩码仅未置位 way 保持，其余 3 个更新为新码字。
  oracle: 独立 way 掩码模型与写历史。
  completion: 4 个三掩码全部写后 4-way 比较结清。
  status: active
- id: S-WAY-MASK-ALL
  requirement: DTA-WAY-MASK
  stimulus: 预置或清零 4 way；以 way_en=1111 写入 4 个可区分 tag（或相同 tag）；写后合法读回 4 way。
  expected: 4 个 way 全部更新为新码字；无 way 漏写或错位。
  oracle: 独立 way 掩码模型与写历史。
  completion: 4 way 全部比较结清。
  status: active
- id: S-WAY-MASK-ZERO
  requirement: DTA-WAY-MASK
  stimulus: 预置非零 4 way；扫描完成且无其它写时，在 io_write_valid=1、way_en=0000 与非零 tag 下写一拍，同拍驱动 io_read_p_valid=1；采样 io_read_3_ready；随后合法读回
    4 way。
  expected: way_en=0000 不改变任何 way 存储；但写拍仍占写端口：io_read_3_ready=0 且读不被接受。
  oracle: 独立掩码/互斥模型（零掩码不更新，写拍阻塞读）。
  completion: 写拍 ready=0 与读未接受已核对；写后 4-way 读比较全部等于原值。
  status: active
- id: S-WAR-4PORT-VIS
  requirement: DTA-WAR-VIS
  stimulus: 扫描完成后写 set S 的若干/全部 way；写提交后下一个合法读周期由 4 个读端口分别/同拍读 set S；在已接受读下一拍采样各端口 4-way 响应。
  expected: 4 个端口均读到新写入码字，未选中 way 保持旧值；功能写对 4 份副本可见。
  oracle: 独立写历史模型 + 公共功能写历史前提（无选择性 MBIST 写）。
  completion: 4 端口 × 4 way 全部比较完成；每次写后读结清。
  status: active
- id: S-WAR-CONSECUTIVE-PARTIAL
  requirement: DTA-WAR-VIS
  stimulus: 对同一 set 连续写不同 way（如先 way0，再 way2，再 way1/3；或先全 way 再单 way 覆盖），每次写后合法读回全部 4 way。
  expected: 每个 way 保留最近一次写入值；未选中 way 不被污染；连续写顺序结果可见。
  oracle: 独立写入历史逐 way 记录。
  completion: 每次写后 4-way 读比较完成；无丢写/旧值残留。
  status: active
- id: S-WAR-OVERWRITE-SAME-WAY
  requirement: DTA-WAR-VIS
  stimulus: 对同一 set 同一 way 连续写入两个不同 tag（两次写提交间可有合法读或背靠背写）；写后合法读回。
  expected: 读到最近一次写入的码字；旧值不残留。
  oracle: 独立写历史（最后写者胜）。
  completion: 每次覆盖写后读比较完成。
  status: active
- id: S-WAR-WRITE-READ-TURNAROUND
  requirement: DTA-WAR-VIS
  stimulus: 在写提交拍撤销 io_write_valid 并在紧邻下一拍发起 io_read_p_valid=1；每沿前采样 ready，在已接受读下一拍采样响应。
  expected: 写拍 io_read_3_ready=0；紧邻下一拍 ready=1、读被接受并返回新写入值。
  oracle: 独立写历史 + 接受/时序模型。
  completion: 写拍与紧邻读拍的 ready/响应比较结清。
  status: active
- id: S-MUTEX-READ-ONLY
  requirement: DTA-RW-MUTEX
  stimulus: 扫描完成后保持 io_write_valid=0，在 io_read_0..3_valid=1 上发起单拍与背靠背合法读（同 set/不同 set）；每沿前采样 io_read_3_ready，下一拍采样 io_resp。
  expected: 每个读周期 ready=1、读被接受，下一拍返回目标 set 4-way 码字；背靠背读每拍均接受且响应不串位；无额外响应。
  oracle: 独立接受/时序模型 + 独立 256×4 写历史表。
  completion: 每个接受读逐笔结清，无未比较接受读。
  status: active
- id: S-MUTEX-WRITE-ONLY
  requirement: DTA-RW-MUTEX
  stimulus: 扫描完成后只驱动 io_write_valid=1 一拍（或多拍），无读请求；采样写拍 io_read_3_ready；随后撤销写并发起合法读。
  expected: 写拍 io_read_3_ready=0；写提交后 ready 恢复 1；后续合法读返回写后码字。
  oracle: 独立互斥模型 ready=~io_write_valid 与写历史。
  completion: 写拍 ready=0、写后 ready=1 与后续读比较结清。
  status: active
- id: S-MUTEX-SAME-CYCLE-RW
  requirement: DTA-RW-MUTEX
  stimulus: 同一时钟周期同时驱动 io_write_valid=1（覆盖写同 set 与不同 set 两种）与 io_read_p_valid=1；每沿前采样 io_read_3_ready；沿后采样 io_resp 但不作为读结果；下一拍发起合法读。
  expected: 冲突拍 ready=0 且读不被接受；写仍提交；冲突/写拍响应不具合同语义、不比较；下一拍合法读返回写后存储值。
  oracle: 独立互斥模型（~wen & read_valid 才接受）+ OBS-RSP-VALID 规则。
  completion: 同 set/不同 set 冲突各至少一次，ready=0 与读未接受已核对；后续合法读比较完成。
  status: active
- id: S-MUTEX-WRITE-HOLD-LEVEL
  requirement: DTA-RW-MUTEX
  stimulus: io_write_valid 连续保持高电平多拍（每拍不同/相同写数据），期间 io_read_p_valid=1；逐沿采样 io_read_3_ready；撤销 write_valid 后立即发起合法读。
  expected: write_valid 保持期间 ready 持续为 0、读持续不被接受；撤销后下一拍 ready=1 且读被接受；每拍写均提交。
  oracle: 独立电平/接受模型（wen 持续有效）。
  completion: 保持区间每沿 ready=0 核对；撤销后读比较完成。
  status: active
- id: S-MUTEX-ZERO-MASK-BLOCK
  requirement: DTA-RW-MUTEX
  stimulus: 扫描完成后驱动 way_en=0000 的 io_write_valid=1 与 io_read_p_valid=1 同拍；采样 io_read_3_ready；随后合法读回。
  expected: 零掩码写仍使 ready=0、读不被接受；存储不变。
  oracle: 独立互斥+掩码模型。
  completion: ready=0、读未接受与存储不变比较完成。
  status: active
- id: S-MUTEX-SCAN-BLOCK
  requirement: DTA-RW-MUTEX
  stimulus: reset 释放后的扫描期间驱动 io_read_0..3_valid=1 并采样 io_read_3_ready；扫描完成后重复合法读。
  expected: 扫描期间 ready=0、读不被接受；扫描完成后 ready=1、读被接受并返回零码字。
  oracle: 独立扫描/接受模型。
  completion: 扫描期 ready=0 区间与扫描后接受读比较完成。
  status: active
- id: S-MUTEX-PORT0-2-READY
  requirement: DTA-RW-MUTEX
  stimulus: 在端口 0..2 发起合法读/写冲突，尝试直接采样各端口自己的 ready 信号。
  expected: 顶层仅导出 io_read_3_ready；端口 0..2 ready 未导出，无法直接比较；只能按共享接受条件与端口 3 代表间接核对。
  oracle: 独立共享接受条件模型；端口清单观察缺口 OBS-READY-0..2。
  completion: 待 owner 确认消费者是否只需端口 3 代表或生成流程导出端口 0..2 ready 后定义直接比较；当前 deferred。
  status: deferred
  reason: OBS-READY-0..2：顶层仅导出 io_read_3_ready，端口 0..2 ready 未导出，无法直接观察。
- id: S-MUTEX-RESP-VALID
  requirement: DTA-RW-MUTEX
  stimulus: 尝试在未接受拍（写拍/冲突拍/空闲拍）与已接受读下一拍直接检查响应 valid 端口以确定响应归属。
  expected: DUT 响应无 valid 端口（OBS-RSP-VALID）；仅能按独立接受模型在已接受读下一拍比较，未接受拍响应不具合同语义。
  oracle: 独立接受/采样调度模型；端口清单观察缺口 OBS-RSP-VALID。
  completion: 待 owner/上层确认响应 valid 约定或导出有效指示；当前 deferred，未接受拍不得宣称读正确或误报失败。
  status: deferred
  reason: OBS-RSP-VALID：io_resp 无 valid 导出，无法直接观察响应有效拍。
- id: S-ECC-ZERO-TAG
  requirement: DTA-ECC
  stimulus: 扫描完成后以 tag=0 写入不同 set/way（覆盖 way0..3 与多个 set），写后合法读回 43-bit 码字。
  expected: tag[35:0]=0 且 ecc[42:36]=0，整个 43-bit 码字为 0。
  oracle: 独立代数性质（tag=0 -> 码字 0）+ DTA-ECC（inferred）。
  completion: 各位置零 tag 写读码字全部比较为零。
  status: active
- id: S-ECC-SINGLE-BIT
  requirement: DTA-ECC
  stimulus: 以 36 个单 bit tag（1<<k，k=0..35）写入不同 set/way（或同 set 轮换 way），合法读回 43-bit 码字；同时用独立线性公式计算期望。
  expected: tag 原样位于 [35:0]；ecc[42:36] 匹配独立线性 XOR 公式；任意单 bit tag 差异产生非零校验差异。
  oracle: 独立线性 XOR 公式（DTA-ECC inferred，来自功能点/RTL 常量，仅 characterization）+ 单 bit 敏感性质。
  completion: 36 个单 bit tag 全部写读比较；校验差异非零性质核对。
  status: active
- id: S-ECC-MULTI-BIT
  requirement: DTA-ECC
  stimulus: 写入多 bit tag：全 1、交替 0xAAAAAAAAA/0x555555555、稀疏/稠密与固定随机种子若干；覆盖不同 set/way/端口合法读回 43-bit 码字。
  expected: tag 原样、ECC 匹配线性公式；不同 tag 产生可区分码字。
  oracle: 独立线性 XOR 公式 + 固定输入向量。
  completion: 各形态 tag 全部写读比较完成。
  status: active
- id: S-ECC-LINEARITY
  requirement: DTA-ECC
  stimulus: 选多组 tag a、b，分别写不同 set/way 并读回码字 ca、cb；再写入 a^b 并读回 c_ab；比较 codeword(a^b) 与 codeword(a)^codeword(b)。
  expected: 编码线性：tag 部分与 ECC 部分均满足 c(a^b)=c(a)^c(b)；同 tag 跨位置一致。
  oracle: 独立代数线性性质（不依赖 RTL 常量）。
  completion: 多组 a/b 的线性关系核对完成。
  status: active
- id: S-ECC-LOCATION-INVARIANT
  requirement: DTA-ECC
  stimulus: 将同一 tag 写入不同 set（0/128/255 等）、不同 way（0..3），并从不同读端口读回。
  expected: 所有位置读回完全相同的 43-bit 码字，编码与 set/way/端口无关。
  oracle: 独立不变性性质 + 写历史。
  completion: 覆盖 set/way/端口交叉后所有码字一致。
  status: active
- id: S-ECC-ORACLE-CONFIRM
  requirement: DTA-ECC
  stimulus: 等待设计 owner 提供独立 SECDED 编码规格（码长、校验矩阵/多项式、总 parity 位序）；当前不新增动态激励。
  expected: 待独立规格确认绝对编码正确性；当前 XOR 常量来自生成 RTL，性质校验不能证明绝对正确。
  oracle: 尚无独立依据（OBS-ECC-FORMULA）。
  completion: owner 提供并确认独立规格后补充固定向量比较；当前 deferred。
  status: deferred
  reason: OBS-ECC-FORMULA：独立 SECDED 编码规格未提供，绝对编码公式正确性无独立判据。
- id: S-MBIST-ACK-TIMING
  requirement: DTA-MBIST
  stimulus: 功能空闲时对每个合法 array ID 0x20..0x27 驱动 bore_req=1 单拍，payload（writeen/readen/be/addr/addr_rd/indata）在捕获沿稳定；逐拍采样 bore_ack；等待
    ack 结束后再发下一请求。
  expected: 请求在捕获沿被接受，下一拍 bore_ack=1 单拍有效；payload 仅在捕获沿采样；8 个合法 array ID 均产生 ack。
  oracle: 独立 MBIST 流水模型（reqReg<=req，ack=reqReg，捕获沿更新 arrayReg/wenReg/renReg/beReg/addrReg/addrRdReg/dataInReg）。
  completion: 8 个合法 array ID 的 ack 时序均采样核对，无遗漏。
  status: active
- id: S-MBIST-WRITE-READ-RAW
  requirement: DTA-MBIST
  stimulus: 对每个合法 array ID 0x20..0x27 发起 DFT 写（writeen=1, readen=0）将含任意 raw 位（可与合法 ECC 不一致）的 86-bit 行写入 addr_rd；ack 后发起 DFT
    读（readen=1）同地址并逐拍采样 bore_outdata[85:0]；再通过对应功能读端口读该 set 的 4 way。
  expected: DFT 写绕过 ECC 写入原始 86-bit 行；DFT 读返回该原始行，高/低 43-bit 分别对应 way 高/低；对应副本功能读端口可见原始 43-bit 码字且不重算 ECC；读延迟按实际拍数记录（FP-008
    2 拍与 RTL/历史 3 拍冲突保留）。
  oracle: 独立原始行模型（raw 86-bit 写入历史，不经 ECC）+ array ID→bank/way/端口映射表。
  completion: 8 array 的写→读原始行比较完成；对应功能读可见性记录；延迟拍数记录并标注冲突。
  status: active
- id: S-MBIST-BE-MASK
  requirement: DTA-MBIST
  stimulus: 预置原始 86-bit 行；对每个代表性合法 array 以 bore_be=00/01/10/11 发起 DFT 写不同 raw 数据；ack 后用 DFT 读或功能读核对高/低 43-bit。
  expected: be[0] 更新低 43-bit、be[1] 更新高 43-bit，未置位部分保持原值；be=00 不改变存储。
  oracle: 独立 2-bit 掩码部分写模型。
  completion: 4 种 be 掩码对代表性 array 的写后高/低 43-bit 比较完成；未选中部分保持。
  status: active
- id: S-MBIST-UNSELECTED-BANK
  requirement: DTA-MBIST
  stimulus: 先向全部 8 个 bank 预置各自可区分原始行（或功能写）；随后只选中一个合法 array ID 发起 DFT 写；再通过 DFT 读/功能读检查未选中 7 个 bank 的数据。
  expected: 仅选中 array 对应 bank 被写；未选中 bank 保持原值且不参与 outdata。
  oracle: 独立 bank 选择模型（selectedOH 与 arrayReg 比较）+ 原始行历史。
  completion: 至少覆盖低/高 bank 选中写后，全部 8 bank 数据核对；未选中 7 bank 不变。
  status: active
- id: S-MBIST-ALL-BROADCAST
  requirement: DTA-MBIST
  stimulus: 以 bore_all=1 和合法 array ID（如 0x20）发起 DFT 写/读，payload 同上；观察 bore_ack/bore_outdata；ack 后通过 4 个功能读端口读对应 set 的 4 way
    记录各 bank 是否被写。
  expected: all=1 时读写使能广播到全部 8 个 bank（同地址被写/读）；bore_outdata 仍只由 arrayReg 命中的 array 提供；all=0 对照仅选中 bank。
  oracle: 独立 all 广播/输出选择模型（doSpread=selected|all；outdata 按 arrayReg 选择）。
  completion: all=1 广播写后各 bank 数据核对；outdata 选择核对；all=0 对照完成。
  status: active
- id: S-MBIST-OUTDATA-SELECT
  requirement: DTA-MBIST
  stimulus: 在 8 个 bank 预置不同原始行；对多个合法 array ID 与 all=1 发起 DFT 读；采样 bore_outdata[85:0]。
  expected: outdata 仅等于 arrayReg 命中 bank 的 rdata；all=1 时仍只选 arrayReg 命中 bank，不混合其他 bank；非选中 bank 不贡献。
  oracle: 独立输出选择模型 + 原始行历史。
  completion: 覆盖低/高 bank 多个 array ID 与 all=1 的 outdata 比较完成。
  status: active
- id: S-MBIST-ADDR-PATH
  requirement: DTA-MBIST
  stimulus: 用可区分的 bore_addr 与 bore_addr_rd 驱动 DFT 写/读（如 addr=0x001、addr_rd=0x102，使 addr_rd[7:0] 与 addr[7:0] 不同且 bit8 置位）；通过后续
    DFT 读/功能读定位实际 set。
  expected: 记录实现行为：读写均使用 addr_rd[7:0] 作 SRAM 地址，bore_addr 未使用，addr_rd[8] 被截断；此地址路径待 owner 确认（OBS-MBIST-ADDR），不自动判定规范正确或错误。
  oracle: 两侧候选地址合同（待 owner 确认）；可区分地址探针仅作 characterization。
  completion: 用可区分地址确认实际生效 set 并记录与候选合同差异；owner 确认后转为正式判据。
  status: active
- id: S-MBIST-READ-LATENCY
  requirement: DTA-MBIST
  stimulus: 对已知原始行发起 DFT 读，逐拍记录 bore_ack 与 bore_outdata 有效/稳定拍，测量从请求捕获沿到有效数据的拍数。
  expected: 记录实际延迟拍数；FP-008 写请求后第二拍，RTL 流水与历史观察为 3 拍（ack 拍 + SRAM 读沿 + rdataReg 沿），两侧证据保留待 owner 确认。
  oracle: 实现路径时序 + 历史报告（inferred）；独立延迟合同待确认。
  completion: 实际拍数记录并与两侧证据对照；owner 确认后固定判据。
  status: active
- id: S-MBIST-VIS-CROSSPORT
  requirement: DTA-MBIST
  stimulus: 对合法 array ID（如 0x20→array_0 bank0→端口 0 way0/1；0x22→端口 1）用 DFT 写仅更新该 bank 原始行；随后从 4 个功能端口读同一 set 的 4 way，记录可见/不可见端口。
  expected: 按实现映射仅对应副本端口可见新原始行（0x20/21→端口 0，0x22/23→端口 1，0x24/25→端口 2，0x26/27→端口 3）；跨端口一致性与是否应广播待 owner 确认（OBS-MBIST-VIS），不把差异判为功能失败。
  oracle: 独立 array ID→副本/端口/way 映射表；跨端口可见性合同待 owner 确认。
  completion: 记录每个选中 array 的可见/不可见端口；owner 确认跨端口合同后定义正式比较。
  status: active
- id: S-MBIST-CONCURRENT
  requirement: DTA-MBIST
  stimulus: 在 MBIST ack 拍同时驱动功能读或写（同拍或相邻拍），记录 io_read_3_ready、io_resp、bore_ack/outdata 与后续存储变化；仅作有界现象观察。
  expected: 并发优先级/ready 合同未定义（OBS-MBIST-CONCURRENT）；不把并发响应差异判为功能反例或已验收行为；合法域按 DFT/功能互斥组织。
  oracle: 尚无独立并发合同。
  completion: owner 定义并发优先级/ready 规则后补充正式比较；当前 deferred。
  status: deferred
  reason: OBS-MBIST-CONCURRENT：MBIST 与功能事务并发规则未定义，合法域暂按互斥组织。
- id: S-MBIST-ILLEGAL-ARRAY
  requirement: DTA-MBIST
  stimulus: bore_all=0 且 bore_array 取 0x20..0x27 之外（如 0x00/0x1F/0x28/0x3F）并驱动 bore_req=1；观察 ack/outdata 与存储。
  expected: 不属于本 DUT 合法功能对象（对应 data SRAM 等阵列）；ack 可能仍脉冲但无 bank 被访问，outdata 为 0；不得作为正常功能反例或验收 PASS/FAIL。
  oracle: 合法域边界（DTA-MBIST precondition）；RTL 现象仅记录。
  completion: 仅登记 out-of-domain 观察，不纳入功能通过判定。
  status: out-of-domain
  reason: bore_array 超出合法范围 0x20..0x27 且 all=0，不属本 DUT 合法功能输入域；RTL 现象仅记录。
- id: S-MBIST-DFT-CTRL
  requirement: DTA-MBIST
  stimulus: 驱动 sigFromSrams_bore_0..7_* 中 ram_hold/bypass/bp_clken/aux_clk/aux_ckbp/mcp_hold/cgen 任一非零（功能模式下应为 0）。
  expected: 非零 DFT 控制改变门控/写使能（如 ram_hold 抑制写、cgen 为 TE），不属功能行为；不纳入功能通过。
  oracle: 范围外残余 OBS-DFT-CTRL；功能模式 tie-off 由 DFT owner 承接。
  completion: 仅登记 out-of-domain 与覆盖审阅 selector 处置；不驱动非零制造覆盖。
  status: out-of-domain
  reason: OBS-DFT-CTRL：功能模式下 sigFromSrams_bore_* 应恒 0，非零门控/ram_hold 行为属 DFT 范围外残余。
```
