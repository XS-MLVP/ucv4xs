
# LqMaskModule 验证规格

## 范围、来源与责任边界

本规格承接 `ut_project/docs/spec/design/LqMaskModule.md`（阶段 3.4.2 已复核）的 8 个行为族、8 条要求（M-WRITE、M-TIMING、M-HOLD、M-MATCH、M-PORTS、M-BYTES、M-REUSE、M-INIT）与 8 个检查点。当前输入准备模式为 `derive`：`UTProject(action="inspect")` 的 `documents` 为空，没有设计 owner 批准的独立规格；除 M-INIT 为 `open` 外，其余要求保持 `inferred`，本规格只安排计划场景、合法边界、独立判据和完成义务，不填写未执行的 pass/fail。

上游生产者的接口角色（单元测试以接口角色代驱，不把父块整机行为当成本层观察）：

- 写侧：父块 `LoadQueueRAW` 仅在 `needEnqueue(w) && enq.ready` 的上升沿置 `io_wen_w=1`，`io_waddr_w` 来自 freeList 分配的槽位 0..55 且同拍互异，`io_wdata_w` 为 16 位 enqueue 字节 mask；非 enqueue 拍 `wen=0`，`waddr/wdata` 可 DontCare。单元测试以合法写口角色驱动 DUT 的 `io_wen_0..2`、`io_waddr_0..2`、`io_wdata_0..2`。
- 查询侧：父块每拍以寄存的 store mask 驱动 `io_violationMdata_0..1`（任意 16 位），并读取 `io_violationMmask_0_0..55` 与 `io_violationMmask_1_0..55`；与地址 CAM 结果相与、allocated/年龄/redirect 过滤及最老选择由父块承接，不在本层证明。单元测试只驱动 DUT 的查询数据端口并观察 2×56 输出。
- 采样与生效：DUT 无握手、无 valid/ready、无背压、无 reset。输入在下降沿后驱动并保持稳定；上升沿前为边沿前稳定窗口，上升沿 N 采样写，N 后查询仍见旧值，N+1 后新值参与组合查询；查询输出为纯组合传播，无额外寄存器或时钟接受。启动时先施加若干空闲拍（`wen=0`）清空写流水，再显式写满 56 槽位建立已知状态。
- 合法输入域：每拍 0~3 路写，启用地址在 0..55 内且同拍互异；同 bank 不同槽位并行写、跨 bank 并行写、相邻拍覆盖同槽位均合法；禁用口地址/数据可任意变化。同拍同地址多写（源码 `LoadQueueData.scala:127-132` assert 禁止，生成 RTL 无断言）与越界写 `waddr=56..63`（父块 freeList 不产生，生成 RTL 仅路由 bits[55:0]）为非法域；优化删除的 `ren/raddr/rdata/releaseMmask/releaseViolationMmask/violationCheckLine` 与 `reset` 无端口且父块未使用，属范围外。

## 行为族、合法历史与等价类

| 类/组合 ID | 行为族/要求 | 合法前提与历史 | 合并/拆分依据 | 正确/错误区分点 | 计划比较位置 | 状态 |
|---|---|---|---|---|---|---|
| EQ-W-SINGLE | G-WRITE / M-WRITE | 已知全池状态；单写口单槽位合法写，地址 0..55 | 所有槽位共享同一写存储语义；按写口与槽位边界拆定向样本 | 仅目标槽位变为 wdata，其他 55 槽位不变；错误 bank 路由会污染邻近槽位或丢写 | W-SINGLE-ALL、W-BOUNDARY-ALIAS | planned |
| EQ-W-PAR | G-WRITE / M-WRITE | 同拍 2~3 路写，同 bank 不同槽位或跨 bank，启用地址互异 | 并行写与单写共享存储但需独立检查多口同时生效与无串扰 | 同拍全部目标槽位在 N+1 同时更新，非目标不变 | W-BANK-MULTI | planned |
| EQ-T-EDGE | G-TIMING / M-TIMING | 已知状态；唯一可区分键在上升沿 N 写入，N 前后与 N+1 前后成对观察 | 所有写入共享 numWDelay=2 可见时间；边沿转换需成对区分提前/迟到 | N 后仍旧、N+1 后新键可见；错误算法为提前一拍或迟到一拍 | T-EDGE-PAIR、T-PIPE-DRAIN | planned |
| EQ-T-COMBO | G-TIMING / M-TIMING | 槽位状态不变或写生效前后；改变查询 mask 不等时钟 | 查询为纯组合，需独立于写边沿验证组合传播 | 输出随 mask 与已生效 data 立即变化，无锁存、无额外拍 | T-QUERY-COMBO | planned |
| EQ-H-IDLE | G-HOLD / M-HOLD | 全空闲拍 `wen=0`，禁用口 waddr/wdata 毒化为边界地址与全 1 数据 | 所有禁用口共享保持语义；空闲与在途写拆开以区分门控与流水 | 槽位全部保持，毒化目标不污染 | H-IDLE-POISON | planned |
| EQ-H-MIXED | G-HOLD / M-HOLD | 同拍部分口启用、部分口禁用毒化；存在在途写 | 混合口与在途写是高风险交叉，不能由纯空闲保持覆盖 | 仅启用口生效、在途写按原 N+1 完成、毒化无效 | H-MIXED-POISON | planned |
| EQ-M-SET | G-MATCH / M-MATCH | 全池已合法写入；查询 mask 覆盖零/单/多/跨 bank/极值位 | 完整 56 位候选集合是独立结果域，不能只测有没有命中 | 每槽位输出按位与或结果，完整向量一致；错误算法只报单命中或漏槽 | M-EMPTY-SINGLE-MULTI、M-FULL-POOL、M-NO-FILTER | planned |
| EQ-P-QUERY | G-PORTS / M-PORTS | 同拍两口不同 mask，含零/全 1 对照与正反例；相邻拍交换 mask | 双查询口独立是端口域核心；同拍与跨拍分别排除串用与残留 | 各口只随自身 mask 输出，无串用、无互相门控 | P-QUERY-INDEP、P-QUERY-CROSS | planned |
| EQ-P-WRITE | G-PORTS / M-PORTS | 逐写口单独遍历 0..55，其余口禁用 | 三写口均可寻址全部槽位需逐口覆盖，不能由单口代替 | 每写口均更新任意目标槽位且仅更新目标 | P-WRITE-ALL | planned |
| EQ-B-INTER | G-BYTES / M-BYTES | 存储值覆盖 0/单 bit/多 bit/全 1；查询覆盖零、不相交、部分相交、完全包含 | 按 16 位按位与或的相交分类拆分；bit 位与字节位身份显式绑定 | 零/不相交不命中，任一 bit 交集命中；高低字节与 bit0/bit15 均正确 | B-ZERO-DISJOINT、B-SINGLE-BIT-SWEEP、B-MULTI-SLOT | planned |
| EQ-R-CONSEC | G-REUSE / M-REUSE | 相邻拍同槽位连续覆盖（同口与跨口），写入可区分值 A/B/C | 连续覆盖是旧写晚到/新键提前高风险历史，需独立按可见时间排队 | 每笔按自身 N+1 生效，旧键失效，无旧写覆盖新值 | R-SAME-SLOT-CONSEC、R-CONCURRENT-PORTS | planned |
| EQ-R-INTERLEAVE | G-REUSE / M-REUSE | 跨 bank 交错写、同拍多口写不同槽位、后续覆盖旧槽位 | 跨槽位交错检查互不干扰与每槽位最终值 | 各槽位仅受自身最后可见写影响，跨 bank 无串扰 | R-CROSS-BANK | planned |
| EQ-R-RANDOM | G-REUSE / M-REUSE | 固定种子合法随机写/查询（0~3 口、地址互异、随机 mask 与毒化） | 大空间组合抽样，补定向样本之间的交互与长历史 | 逐拍全池与独立排队模型一致，无提前/迟到/旧写覆盖 | R-RANDOM | planned |
| EQ-I-UNWRITTEN | G-INIT / M-INIT | 槽位从未合法写入；无 reset 与初值定义 | 初值语义未确认，不能以仿真器零值当规格 | 无独立判据；验证侧以 None 屏蔽未写槽位 | I-UNWRITTEN-QUERY | gap |
| EQ-X-ILLEGAL | G-WRITE / M-WRITE（域外） | 同拍同地址多写；waddr 56..63 | 源码 assert 禁止与父块 freeList 约束；不属于合法功能域 | 不定义功能期望，实现观察不作为通过依据 | X-SAME-ADDR-MULTI、X-OOB-WADDR | out-of-domain |
| EQ-X-DELETED | G-PORTS / M-PORTS（域外） | 驱动已删除的 ren/raddr/rdata/release*/violationCheckLine/reset | 生成 RTL 无端口且父块未使用；无观察点 | 不可驱动/不可观察，不声明已验证 | X-DELETED-PORTS | out-of-domain |

大空间抽样理由：56 槽位 × 3 写口 × 16 位数据 × 2 查询 mask × 多拍历史无法做全笛卡尔积。定向部分覆盖全部 3×56=168 个写口×槽位组合、8 个 bank 的边界槽、16 个字节位、5 类相交分类、双查询口同拍/跨拍及连续同槽位覆盖；交互空间由固定种子的约束随机（R-RANDOM）抽样并在每拍比较全池，残余在退出范围中保留，不要求全状态穷举。

## 类别 × 结果域矩阵

结果域只取本合同适用项；当前尚未执行，矩阵仅使用 planned / gap / na / out-of-domain，不填写 pass/fail。

| 类别（要求） | 命中/更新（O-HIT） | 不命中/保持（O-MISS/HOLD） | 独立/并行（O-INDEP） | 非法域（O-ILLEGAL） | 未定义初值（O-UNDEF） | 不适用响应域（O-NA） |
|---|---|---|---|---|---|---|
| 合法写入（M-WRITE） | planned：W-SINGLE-ALL、W-BANK-MULTI、W-BOUNDARY-ALIAS | planned：W-SINGLE-ALL 非目标槽位保持 | planned：W-BANK-MULTI 多口并行、P-WRITE-ALL | out-of-domain：X-SAME-ADDR-MULTI、X-OOB-WADDR | na：写前显式初始化，写入本身不依赖初值 | na：DUT 无错误/故障响应端口 |
| 写可见延迟（M-TIMING） | planned：T-EDGE-PAIR、T-PIPE-DRAIN | planned：T-EDGE-PAIR 在 N 后仍旧 | planned：T-QUERY-COMBO 双口组合 | out-of-domain：非法域不参与时序判定 | na：未写槽位不参与时序比较 | na：无握手、背压、超时域 |
| 禁用保持（M-HOLD） | planned：H-MIXED-POISON 在途写按 N+1 完成 | planned：H-IDLE-POISON 毒化不污染 | planned：H-MIXED-POISON 部分口启用/禁用 | out-of-domain：非法域不作为保持反例 | na：保持比较前全池已写 | na：无复位取消域 |
| 候选集合（M-MATCH） | planned：M-EMPTY-SINGLE-MULTI、M-FULL-POOL | planned：M-EMPTY-SINGLE-MULTI 零/不命中 | planned：M-NO-FILTER 多命中完整集合 | out-of-domain：非法域不参与候选集合 | na：未写槽位以 None 屏蔽 | na：valid 过滤与最老选择由父块承接 |
| 端口独立（M-PORTS） | planned：P-QUERY-INDEP、P-WRITE-ALL | planned：P-QUERY-CROSS 零/反例 | planned：P-QUERY-INDEP、P-QUERY-CROSS、P-WRITE-ALL | out-of-domain：X-DELETED-PORTS | na：端口测试前全池已写 | na：无错误/握手响应端口 |
| 字节相交（M-BYTES） | planned：B-ZERO-DISJOINT、B-SINGLE-BIT-SWEEP、B-MULTI-SLOT | planned：B-ZERO-DISJOINT 零/不相交 | planned：B-MULTI-SLOT 多槽并行 | out-of-domain：非法域不参与字节分类 | na：字节比较前全池已写 | na：无错误响应端口 |
| 槽位重写（M-REUSE） | planned：R-SAME-SLOT-CONSEC、R-CROSS-BANK、R-CONCURRENT-PORTS、R-RANDOM | planned：R-SAME-SLOT-CONSEC 旧键失效 | planned：R-CROSS-BANK、R-CONCURRENT-PORTS | out-of-domain：非法域不参与重写历史 | na：重写前全池已写 | na：无复位取消域 |
| 未初始化槽位（M-INIT） | gap：I-UNWRITTEN-QUERY 缺初值与屏蔽合同 | gap：同上，缺独立判据 | na：无并行观察义务 | out-of-domain：非法域不适用 | gap：M-INIT open，待设计 owner 确认 | na：无错误/握手响应端口 |

## 硬件事务与场景计划

硬件事务约定：生产者在 DUT 端口送什么、前态与生效条件、接收端在什么相位检查哪个输出，均按信号与边沿描述；单元测试代驱的上游只写接口角色，不写测试 API 名。查询检查在上升沿前稳定窗口（边沿前）和上升沿后稳定窗口（边沿后）读取 `io_violationMmask_0_0..55` 与 `io_violationMmask_1_0..55` 的 112 位全通道；写入不直接读 DUT 内部阵列，而经两查询口以全 1 与 16 次单 bit 掩码间接还原槽位 16 位值。

| 场景 ID | 要求 | 生产者/端口/前态/生效条件 | 接收端/检查相位/输出 | 事务类型 | 状态 |
|---|---|---|---|---|---|
| W-SINGLE-ALL | M-WRITE | 父块写口角色在上升沿 N 经写口 w=0..2 驱动 `io_wen_w=1`、`io_waddr_w=j`（0..55）、`io_wdata_w` 可区分值，其余口禁用；前态全池已知 | 两查询口在 N 前与 N+1 后稳定窗口检查 112 位；N+1 后仅槽位 j 更新 | 单周期上升沿采样事件 + 组合查询 | active |
| W-BANK-MULTI | M-WRITE | 父块在上升沿 N 经 2~3 个写口同时驱动同 bank 不同槽位或跨 bank 不同槽位，启用地址互异；前态全池已知 | 两查询口在 N 后与 N+1 后稳定窗口检查全池；全部目标同时更新 | 单周期多口并行采样事件 + 组合查询 | active |
| W-BOUNDARY-ALIAS | M-WRITE | 父块经各写口依次写 bank 边界槽 0/6/7/13/14/20/21/27/28/34/35/41/42/48/49/55 及相邻槽；前态全池已知 | 两查询口在 N+1 后检查全池；相邻槽不出现别名污染 | 单周期上升沿采样事件 + 组合查询 | active |
| T-EDGE-PAIR | M-TIMING | 父块在上升沿 N 经写口写槽位 j 为新键 K1（旧键 K0 与新键在查询 mask 上可区分）；前态已知，查询 mask 在 N 前/后与 N+1 前/后保持稳定 | 两查询口在 N 前、N 后、N+1 前、N+1 后四个稳定窗口检查 112 位；N 后仍旧、N+1 后新键 | 上升沿事件 + 组合传播 | active |
| T-QUERY-COMBO | M-TIMING | 父块在下降沿后改变 `io_violationMdata_0..1`（零/单 bit/全 1），不等待上升沿；槽位状态不变或处于写生效前后 | 两查询口在上升沿前稳定窗口检查 112 位随 mask 与已生效 data 立即组合变化 | 组合传播（无时钟接受） | active |
| T-PIPE-DRAIN | M-TIMING | 父块在连续上升沿 N/N+1/N+2 写不同槽位，随后若干拍 `wen=0`；前态已知 | 两查询口每拍上升沿前后检查全池；每笔只在各自 N+1 后生效一次，排空后无迟到变化 | 连续上升沿事件 + 空闲保持 | active |
| H-IDLE-POISON | M-HOLD | 父块保持 `io_wen_0..2=0`，在下降沿后把禁用口 `io_waddr`/`io_wdata` 改为边界地址与全 1 毒化值；前态全池已知 | 两查询口每拍上升沿后检查 112 位；全池保持原值，毒化无效 | 保持电平 + 组合查询 | active |
| H-MIXED-POISON | M-HOLD | 父块在上升沿 N 经写口 0 合法写 A，写口 1/2 禁用并毒化；N+1 写口 0 禁用毒化、写口 1 合法写 C；前态已知 | 两查询口在 N 后与 N+1 后检查全池；A 于 N+1、C 于 N+2 生效，毒化不污染 | 混合上升沿事件与保持电平 | active |
| M-EMPTY-SINGLE-MULTI | M-MATCH | 父块在下降沿后驱动两查询口 mask，构造零/单/多/跨 bank/极值位命中；前态全池已合法写入且已知 | 两查询口在上升沿前稳定窗口检查完整 112 位候选集合 | 组合传播 | active |
| M-FULL-POOL | M-MATCH | 父块对 56 个可区分槽位驱动全 1、单 bit、字节模式查询；前态全池已写且含写生效前后观察 | 两查询口检查完整 56 位候选集合与独立按位模型一致 | 组合传播 | active |
| M-NO-FILTER | M-MATCH | 父块构造多槽同时命中（同 bank 与跨 bank）与单槽命中的查询；前态全池已写 | 两查询口检查完整 56 位输出，多命中全部置 1，无 valid/年龄过滤 | 组合传播 | active |
| P-QUERY-INDEP | M-PORTS | 父块同拍在 `io_violationMdata_0` 与 `io_violationMdata_1` 驱动不同 mask（含一口零、另一口全 1 对照）；前态全池已知 | 两查询口同拍在上升沿前稳定窗口各检查完整 56 位，无串用 | 组合传播（双口同拍） | active |
| P-QUERY-CROSS | M-PORTS | 父块在相邻拍交换两口 mask（M1/M2 交换），前态全池已知 | 两查询口每拍在上升沿前稳定窗口检查各自 56 位，无锁存残留 | 组合传播（相邻拍） | active |
| P-WRITE-ALL | M-PORTS | 父块逐个写口 w=0..2 单独遍历槽位 0..55，其余口禁用可毒化；前态全池已知 | 两查询口在每次写 N+1 后检查全池；每口覆盖全部 56 槽位 | 单周期上升沿采样事件 + 组合查询 | active |
| B-ZERO-DISJOINT | M-BYTES | 父块对已写全池（含存储值 0、单/多 bit、全 1）在两查询口驱动零、不相交、部分相交、完全包含 mask | 两查询口在上升沿前稳定窗口检查每槽位命中位 | 组合传播 | active |
| B-SINGLE-BIT-SWEEP | M-BYTES | 父块对每个字节位 b=0..15 写入含/不含 bit b 的槽位，驱动单 bit 与多 bit 查询；前态已知 | 两查询口检查各字节位命中/不命中，16 次单 bit 查询还原 16 位值 | 单周期写 + 组合传播 | active |
| B-MULTI-SLOT | M-BYTES | 父块对多槽位写入不同字节模式（同 bank 与跨 bank），同拍以同一 mask 查询并改变 mask | 两查询口检查完整 56 位逐槽位命中，无跨槽串扰 | 组合传播 | active |
| R-SAME-SLOT-CONSEC | M-REUSE | 父块在相邻上升沿 N/N+1/N+2 连续覆盖同一槽位 j 为 A/B/C（同口与跨口）；前态已知 | 两查询口在 N/N+1/N+2 前后稳定窗口检查槽位 j 与全池；旧键失效、新键按各自 N+1 | 连续上升沿事件 + 组合查询 | active |
| R-CROSS-BANK | M-REUSE | 父块跨 bank 交错写并覆盖旧槽位，同拍多口写不同槽位；前态全池已写 | 两查询口每拍上升沿后检查全池；各槽位按自身最后可见写更新 | 连续上升沿事件 + 组合查询 | active |
| R-CONCURRENT-PORTS | M-REUSE | 父块在上升沿 N 经写口 0 写槽位 j=A，在 N+1 经写口 1 写同一槽位 j=B，同时写口 2 写另一槽位 C；前态已知 | 两查询口每拍上升沿后检查全池；B 覆盖 A 且 C 按 N+1 生效 | 跨口连续上升沿事件 + 组合查询 | active |
| R-RANDOM | M-REUSE | 父块按固定种子每拍驱动 0~3 路合法写（地址互异、0..55）、随机 mask 与禁用口毒化；前态全池已写 | 两查询口每拍上升沿前后检查全池 112 位，与独立排队模型逐拍比较 | 约束随机上升沿事件 + 组合查询 | active |
| I-UNWRITTEN-QUERY | M-INIT | 待设计 owner 确认允许查询域与父块 allocated 过滤假设后，父块对从未合法写入槽位驱动查询 mask；当前仅记录无 reset 与初值未定义 | 未写槽位查询输出，当前以 None 屏蔽，不作通过依据 | 未定义初值（待确认） | deferred |
| X-SAME-ADDR-MULTI | M-WRITE | 同拍两个以上写口同时写同一 waddr；源码 assert 禁止、父块 freeList 保证互异 | 不定义功能期望，不纳入比较与通过范围 | 非法域 | out-of-domain |
| X-OOB-WADDR | M-WRITE | 父块接口角色在启用写口驱动 waddr=56..63；父块 freeList 只产生 0..55 | 不定义功能期望，不纳入比较与通过范围 | 非法域 | out-of-domain |
| X-DELETED-PORTS | M-PORTS | 已删除的 ren/raddr/rdata/release*/violationCheckLine/reset 无生成端口 | 不可驱动、不可观察，不声明已验证 | 域外端口 | out-of-domain |

## 独立 oracle 与判据来源

| oracle ID | 来源、版本/条款/配置 | 适用域 | 身份与粒度映射 | 代表性错误算法 | 正负对照 | 待确认 |
|---|---|---|---|---|---|---|
| OR-SLOT-MODEL | design 规格 M-WRITE/M-TIMING/M-HOLD/M-REUSE（inferred；LoadQueueData.scala:71-125、LqMaskModule.sv:640-921, 997-1404、design__cam.md） | 合法写入域：0~3 路、地址 0..55 同拍互异；无 reset | 槽位号 j=0..55（bank b 覆盖 7b..7b+6）、写口 w=0..2、字节位 b=0..15；写事务按采样沿 N 入队并在 N+1 更新槽位；未写槽位为 None | 提前一拍可见；旧写晚到覆盖新值；bank 路由偏移 7b+6/7b+7 错位 | 同一写序列用错误算法算 expected 时独立检查必须拒绝；正确算法与合法 DUT 序列一致 | 设计 owner 对 bank 路由、两拍可见性精确边沿与重写优先级的独立确认 |
| OR-MATCH-FN | design 规格 M-MATCH/M-BYTES（inferred；LoadQueueData.scala:220-225、LqMaskModule.sv:1405-1516） | 已写槽位或 None 屏蔽槽位；查询 mask 任意 16 位 | 每查询口 i=0..1、每槽位 j=0..55、每字节位 b=0..15；输出位 = OR_b(mask_i[b] & data_j[b])；bit b 对应字节掩码第 b 位，非地址对齐粒度 | 把 16 位 mask 当数值相等比较；只比较低 8 位；只返回首个命中（最老选择） | 用零/不相交/部分相交/完全包含/高字节位样本区分，错误算法产生不同向量被拒绝 | 字节位映射与候选集合语义的独立合同待设计 owner 确认 |
| OR-HOLD-MODEL | design 规格 M-HOLD（inferred；design__cam.md、LoadQueueRAW.scala:137-163） | `wen=0` 禁用口，waddr/wdata 可在合法地址范围毒化；含在途写拍 | 禁用拍不产生槽位更新；在途写仍按自身 N+1 生效 | 把禁用口毒化当有效写（污染存储）；把在途写当被取消 | 毒化序列用错误算法会改变槽位，独立检查与 DUT 保持结果产生差异 | 禁用口保持与毒化免疫的独立要求待确认 |
| OR-INIT | 无独立依据；design 规格 M-INIT 为 open | 从未合法写入槽位；无 reset | 以 None 表示未知槽位，比较屏蔽；不把仿真器零初值当规格 | 把未写槽位固定期望为 0 | 当前无可执行正负对照；取得 owner 依据后补定向比较 | 设计 owner 确认初值语义、父块 allocated 过滤假设与屏蔽规则 |
| OR-ILLEGAL | 合法域来源：LoadQueueData.scala:127-132（同拍同地址多写 assert）、LoadQueueRAW.scala freeList 分配（0..55 且互异） | 非法域仅作说明，不作功能 expected | 非法输入不建立合法身份/历史 | 不适用；若把按位或合并或越界忽略当期望即错误提升非法域 | 不纳入通过对照 | 如需定义非法行为需设计 owner 另行确认 |

独立 oracle 约束：expected 只由输入历史与上述独立模型/函数计算，不读取 DUT 内部 `data_0..55` 或 DelayN 寄存器，不从 actual 输出反推答案，不照抄 RTL 的 bank 偏移或比较表达式；模型与 DUT 相位分歧先按独立依据判定，无法判定时保留失败或未确认，不以贴近实现换绿。

## 观察点、禁止副作用与完成义务

- 观察点：查询输出 `io_violationMmask_0_0..55` 与 `io_violationMmask_1_0..55` 共 112 位在每个检查相位全通道采样；写入槽位值经 16 次单 bit 查询与全 1 查询间接还原，不把端口现状或 DUT 内部寄存器当作独立观察。
- 禁止副作用：禁用写口不得改变任何槽位；写槽位 j 不得改变其他 55 槽位；bank 边界写不得产生相邻 bank 别名污染；改变查询口 i 的 mask 不得影响查询口 1-i 的输出或槽位存储；查询不得锁存或产生额外拍；流水排空后不得出现迟到写；非法域探针不得用于扩大合法覆盖或替代合法功能验证。
- 完成义务：每个 active 场景须在真实 DUT 上执行全部声明刺激并经实际查询逐位比较；写入类 checked 必须等待对应数据经实际查询验证，未验证即被后续事务覆盖的旧写不产生完成命中；比较结束时须清空写流水、无未偿还写；每个场景的边界、结果域与完成条件以 scenario 的 completion 字段为准。

## 覆盖计划与一致性自检约定

覆盖实现将在后续阶段按行为族建立 bin 与采样点，本节只列计划映射，不把 bin 命中当正确性证明：

- 写路由：3 写口 × 56 槽位、单写/同 bank 多写/跨 bank 多写、16 个 bank 边界槽与相邻槽。
- 写可见性：N 前/后与 N+1 前/后转换、连续拍写入、流水排空、查询 mask 组合变化。
- 禁用保持：空闲毒化、混合启用/禁用、在途写与毒化共存。
- 候选集合：零/单/多命中、同键多槽、跨 bank 命中、bit0/bit15、全池完整集合。
- 端口独立：双查询同拍不同 mask、相邻拍交换、逐口 56 位覆盖、逐写口全槽位覆盖。
- 字节相交：16 个字节位命中/不命中、零查询、零存储、不相交、部分相交、完全包含、多槽并行。
- 重写与随机：连续同槽位覆盖、跨 bank 交错、跨口连续覆盖、固定种子随机。
- 未初始化：M-INIT 保持 gap/deferred，不计入覆盖达标或通过范围。

后续 coverage 实现与 tests 一致性自检须对账 behavior_matrix、scenarios、requirements、coverage collection 与真实用例标签：无漏行、无“其他”兜底、gap/na/out-of-domain 均有 reason、active 场景均有实现入口；自检通过只证明账目一致，不证明 oracle 或实际比较已执行。

## 未分类项、残余与退出

- 未分类项：当前已知来源行为均归入 8 个行为族或明确 out-of-domain/na；没有未分类的输入、字段或历史，也不使用“其他”兜底。若后续出现新的父块查询族、端口或结果域，须重新分类并同步覆盖与自检。
- 承接给上层/设计 owner：`LoadQueueRAW` 的 allocated/datavalid/年龄/redirect 过滤、与地址 CAM 相与及最老选择不在本层证明；未初始化槽位初值与父块过滤假设待设计 owner 确认；非法域语义如需定义由设计 owner 另行确认；已删除读/release/reset 端口不在本轮范围。
- 残余：本阶段仅完成场景与等价类计划，所有 active 场景尚未执行，不声称任何 PASS；I-UNWRITTEN-QUERY 为 deferred/gap，关闭条件为取得设计 owner 对初值与屏蔽规则的独立依据后补定向比较；非法域与删除端口为 out-of-domain，不纳入通过依据。
- 退出约定：只有全部 active 场景在真实原生 DUT 上执行、独立 oracle 比较与 completion 满足、必验覆盖缺口关闭或按合同处置、无未归因真实 FAIL 时，才可声明 LqMaskModule 硬件功能通过；否则报告必须列出未测/未证明范围、真实 FAIL 与残余，不把报告交付等同于硬件通过。

## 基础事务 API 契约与最小独立判据（阶段 9）

本阶段在现有环境/事务职责内提供稳定 API，不运行尚未实现的功能模板，也不修改已登记工程入口：

- 请求发射 `env.offer(CycleInput)`：在下降沿后驱动合法事务并返回上升沿 N 之前的组合稳定响应快照；发射不等于被 DUT 接受。
- 接受 `env.accept()`：推进到上升沿 N 采样该事务并返回沿后响应快照；上升沿 N 接受的启用写在 N+1 后可见，期间计为 outstanding。
- 响应 `env.respond(mask0, mask1)` / `env.query_without_clock`：只改查询数据并读取纯组合响应，不推进时钟、不接受新事务。
- 结束 `env.finish(observe_cycles)`：只发有界空闲拍（`wen=0`）排空在途写，并要求 outstanding 为零；不生成写、不复位、不伪造响应。
- `env.step(request)` 是 `offer + accept` 的组合便捷入口；`env.obligations()` 记录 issued/accepted/visible/outstanding；tests 只调用 env 事务 API，不直接写物理引脚、不在 Execution 内额外 Step。
- 事务构造校验所有必填字段与合法域：3 写口与 2 查询 mask 必须显式给出；mapping 中缺失字段与未知键均抛 `TransactionError`，不默认补零；启用写地址 0..55 且同拍互异，禁用口允许 0..63 / 0..FFFF 毒化值；16 位 mask 范围 0..0xFFFF。

后续基础 API 功能测试（`@pytest.mark.api`）使用的最小合法事务与独立判据（固定答案/性质，不依赖可选参考模型阶段；本阶段仅确定契约，未执行）：

1. 最小合法事务：启动后 `flush_pipeline(2+)` 清空流水；经单个写口 `w` 对槽位 `j`（0..55）写 16 位值 `v`（`wen=1`，其余写口禁用且可带毒化，查询 mask 任意合法值），随后 `finish`。
2. 固定答案判据：写事务在上升沿 N 接受后，N 前/N 后与 N+1 前两查询口仍只反映写入前已知值；N+1 后槽位 `j` 的命中位只由 `v` 与查询 mask 的独立按位与或结果决定。`ExpectedQuery(masks, known_slots)` 的 `known_slots` 只含由合法写历史建立且已被查询验证的槽位；未写槽位保持屏蔽（M-INIT open），不把未写槽位当作 0。
3. 性质判据：对同一已知槽位施加 16 次 `mask=1<<b` 的组合查询，可无内部寄存器访问地逐位还原其 16 位值并与写入历史 `v` 相等；改变查询 mask 不推进 cycle、不改变另一查询口语义。
4. 单错误对照：错误 expected 向量与错误输入事务须在预定检查点被 `ScoreboardMismatch` 拒绝；非法域/缺字段/未知键须在构造边界抛 `TransactionError`。

```yaml
kind: verification
dut: LqMaskModule
behavior_matrix:
  - scenario: W-SINGLE-ALL
    outcome: 单槽位更新且其他 55 槽位不变
    status: planned
  - scenario: W-SINGLE-ALL
    outcome: N 后旧值保持、写不提前可见
    status: planned
  - scenario: W-SINGLE-ALL
    outcome: 错误响应/故障域
    status: na
    reason: DUT 无错误响应端口，合法输入下不存在错误结果域
  - scenario: W-BANK-MULTI
    outcome: 同拍同 bank 与跨 bank 多目标同时更新
    status: planned
  - scenario: W-BOUNDARY-ALIAS
    outcome: bank 边界与相邻槽位无别名污染
    status: planned
  - scenario: T-EDGE-PAIR
    outcome: N 后仍旧、N+1 后新键可见
    status: planned
  - scenario: T-EDGE-PAIR
    outcome: 握手/背压/超时域
    status: na
    reason: DUT 无 valid/ready 握手与背压，查询为纯组合输出
  - scenario: T-QUERY-COMBO
    outcome: 查询组合传播无额外拍
    status: planned
  - scenario: T-PIPE-DRAIN
    outcome: 流水排空无迟到写
    status: planned
  - scenario: H-IDLE-POISON
    outcome: 禁用空闲拍保持且毒化不污染
    status: planned
  - scenario: H-IDLE-POISON
    outcome: 复位取消域
    status: na
    reason: DUT 无 reset 端口与复位逻辑，复位取消由上层或设计 owner 另行处理
  - scenario: H-MIXED-POISON
    outcome: 部分口启用与在途写按 N+1 完成、毒化不污染
    status: planned
  - scenario: M-EMPTY-SINGLE-MULTI
    outcome: 零/单/多/跨 bank/极值位命中向量
    status: planned
  - scenario: M-FULL-POOL
    outcome: 全池完整候选集合逐位一致
    status: planned
  - scenario: M-NO-FILTER
    outcome: 多命中完整集合无 valid/年龄过滤
    status: planned
  - scenario: M-NO-FILTER
    outcome: valid 过滤与最老选择
    status: na
    reason: 本层不拥有 valid/年龄状态，过滤与最老选择由父块 LoadQueueRAW 承接，不在本层证明
  - scenario: P-QUERY-INDEP
    outcome: 同拍双查询不同 mask 独立输出
    status: planned
  - scenario: P-QUERY-CROSS
    outcome: 相邻拍交换 mask 无串用或历史残留
    status: planned
  - scenario: P-WRITE-ALL
    outcome: 3 写口 × 56 槽位逐口覆盖
    status: planned
  - scenario: B-ZERO-DISJOINT
    outcome: 零/不相交/部分相交/完全包含分类
    status: planned
  - scenario: B-SINGLE-BIT-SWEEP
    outcome: 16 字节位命中/不命中与 16 位值还原
    status: planned
  - scenario: B-MULTI-SLOT
    outcome: 多槽并行按位命中无跨槽串扰
    status: planned
  - scenario: R-SAME-SLOT-CONSEC
    outcome: 相邻拍同槽位覆盖旧键失效新键按 N+1 生效
    status: planned
  - scenario: R-CROSS-BANK
    outcome: 跨 bank 交错覆盖无干扰
    status: planned
  - scenario: R-CONCURRENT-PORTS
    outcome: 跨写口连续同槽位按可见时间覆盖
    status: planned
  - scenario: R-RANDOM
    outcome: 合法随机全池逐拍与排队模型一致
    status: planned
  - scenario: I-UNWRITTEN-QUERY
    outcome: 未写槽位上电初值与查询行为
    status: gap
    reason: M-INIT 为 open，无 reset 且无独立初值/屏蔽合同；待设计 owner 确认后补定向比较，当前以 None 屏蔽不计入通过
  - scenario: I-UNWRITTEN-QUERY
    outcome: 已写 0 与从未写 0 的区分
    status: gap
    reason: 无 per-slot valid/init 位，输出均为 0 时不可区分；需独立合同或父块 allocated 过滤假设确认
  - scenario: X-SAME-ADDR-MULTI
    outcome: 同拍同地址多写
    status: out-of-domain
    reason: 源码 LoadQueueData.scala:127-132 assert 禁止且父块 freeList 保证同拍地址互异；生成 RTL 无断言且实现按位或合并非定义优先级，不作为功能要求或通过依据
  - scenario: X-OOB-WADDR
    outcome: 越界写 waddr 56..63
    status: out-of-domain
    reason: 父块 freeList 只产生 0..55；生成 RTL 仅路由 bits[55:0]，越界写被忽略，不提升为功能要求
  - scenario: X-DELETED-PORTS
    outcome: 已删除的 ren/raddr/rdata/release*/violationCheckLine/reset
    status: out-of-domain
    reason: 生成 RTL 无这些端口且实际父块 LoadQueueRAW 未使用；不可驱动或观察，不纳入覆盖或通过声明
scenarios:
  - id: W-SINGLE-ALL
    requirement: M-WRITE
    stimulus: 已知全池状态下，父块写口角色在单个上升沿 N 经写口 w（w=0,1,2）驱动 io_wen_w=1、io_waddr_w=j（j 遍历 0..55）、io_wdata_w 为可区分槽位与写口的非零 16 位 mask，其余写口 wen=0；每次写后保持到 N+1。
    expected: N 后两查询口仍返回旧值；N+1 后仅槽位 j 的 16 位值等于 wdata，其他 55 槽位保持原值；3 写口 × 56 槽位逐项一致；16 次单 bit 查询还原 j 的 16 位值且全 1 查询无额外命中。
    oracle: 独立 56×16 槽位模型 OR-SLOT-MODEL（按 port/slot/cycle 记录并按 N+1 可见时间更新），来源为 design 规格 M-WRITE/M-TIMING；不读取 DUT 内部 data_0..55 或 DelayN 寄存器。
    completion: 两查询口在 N 前与 N+1 后稳定窗口检查 112 位；3 写口 × 56 槽位全部经实际查询逐位比较；每笔写在 N+1 后被至少一次实际查询验证，未验证即被覆盖的旧写不计完成命中；结束时施加空闲拍清空写流水且无未偿还写。
    status: active
  - id: W-BANK-MULTI
    requirement: M-WRITE
    stimulus: 已知全池状态下，父块写口角色在上升沿 N 经 2~3 个写口同时驱动同一 bank b 内最多 3 个不同槽位（7b..7b+6）或跨 bank 的不同槽位，io_wen_w=1、io_waddr_w 互异且在 0..55、io_wdata_w 各不同；覆盖全部 8 个 bank。
    expected: 同拍全部目标槽位在 N+1 后同时变为各自 wdata，其他槽位不变；bank 边界槽 0/6/7/13/14/20/21/27/28/34/35/41/42/48/49/55 无跨 bank 串写或丢写。
    oracle: 独立 56×16 槽位模型 OR-SLOT-MODEL 与 bank 映射 b→7b..7b+6（design 规格 M-WRITE）。
    completion: 两查询口在 N 后与 N+1 后稳定窗口检查全池 112 位；8 个 bank 的 bank 内多写与跨 bank 多写均至少比较一次；全部 56 槽位参与并行写后的查询比较且无未偿还写。
    status: active
  - id: W-BOUNDARY-ALIAS
    requirement: M-WRITE
    stimulus: 已知全池状态下，父块经各写口依次对 bank 边界槽 j∈{0,6,7,13,14,20,21,27,28,34,35,41,42,48,49,55} 及相邻槽位写入可区分 mask，其余槽位保持已知值；每次写后等待至 N+1。
    expected: 仅目标槽位更新；相邻槽位（尤其 6/7、13/14、48/49 交界）保持原值；全池 56 位命中向量只包含预期槽位。
    oracle: 独立 56×16 槽位模型 OR-SLOT-MODEL 与 bank 边界映射。
    completion: 两查询口在 N+1 后稳定窗口检查全池；全部 16 个边界槽与相邻槽比较完成，确认无别名污染且无未偿还写。
    status: active
  - id: T-EDGE-PAIR
    requirement: M-TIMING
    stimulus: 已知状态下，父块在上升沿 N 经写口 0 写槽位 j 为新键 K1，旧键 K0 与 K1 在查询 mask 上可区分；查询 mask 在 N 前、N 后、N+1 前、N+1 后保持稳定，覆盖旧键命中到新键不命中及旧键不命中到新键命中两种转换。
    expected: N 前与 N 后输出仍反映 K0；N+1 前仍为旧值；N+1 后输出反映 K1；四个窗口成对比较，无提前、无迟到；查询组合传播不引入额外拍。
    oracle: 独立两拍可见性模型 OR-SLOT-MODEL（写事务在采样沿 N 入队并于 N+1 生效）。
    completion: 两查询口在 N 前、N 后、N+1 前、N+1 后四个稳定窗口检查 112 位；至少覆盖两种键转换方向；四个观察窗口均完成比较且无未观察边沿。
    status: active
  - id: T-QUERY-COMBO
    requirement: M-TIMING
    stimulus: 父块不改变时钟边沿与槽位存储，在下降沿后改变 io_violationMdata_0/1（含零、单 bit、全 1），在上升沿前稳定窗口读取两查询口；再保持查询 mask 并写入另一槽位，观察写生效前后组合输出变化。
    expected: 查询输出随 violationMdata 与已生效 data 立即组合变化，无需时钟接受/valid/ready；同一状态重复查询稳定；写生效前查询保持旧组合结果。
    oracle: 独立组合函数 OR-MATCH-FN 与两拍可见性模型 OR-SLOT-MODEL。
    completion: 两查询口在上升沿前稳定窗口检查 112 位；至少覆盖同一写状态下多组查询 mask 变化及写生效前后的组合变化；两口均比较。
    status: active
  - id: T-PIPE-DRAIN
    requirement: M-TIMING
    stimulus: 父块在连续上升沿 N、N+1、N+2 写入可区分键到不同槽位，随后施加若干空闲拍（wen=0）；每拍上升沿前后查询全池。
    expected: 每笔写在各自 N+1 后生效且仅生效一次，后续空闲拍不再出现额外变化（无迟到写、无流水残留）；相邻写在流水内不互相覆盖。
    oracle: 独立按可见时间排队的槽位模型 OR-SLOT-MODEL。
    completion: 两查询口每拍检查全池 112 位；连续写序列结束后空闲拍全池与模型一致，所有写入已通过查询验证且无未偿还写。
    status: active
  - id: H-IDLE-POISON
    requirement: M-HOLD
    stimulus: 已知全池状态下，父块在若干上升沿保持 io_wen_0..2=0，同时在下降沿后把禁用口 io_waddr/io_wdata 改为毒化值（waddr 取 0/55/6/7/48/49 等边界与已写槽位，wdata 为全 1 或与已有键可区分值）；每拍查询两查询口全池。
    expected: 所有槽位保持原值，毒化地址与数据不产生任何写入或污染；两查询口 112 位输出与保持模型逐位一致。
    oracle: 独立保持模型 OR-HOLD-MODEL（wen=0 不改变槽位模型）。
    completion: 两查询口每拍上升沿后检查全池 112 位；空闲禁用拍覆盖全 1 数据、边界地址与已写槽位；每拍比较完成且结束后全池一致。
    status: active
  - id: H-MIXED-POISON
    requirement: M-HOLD
    stimulus: 父块在上升沿 N 经写口 0 合法写入槽位 A，同拍写口 1/2 wen=0 且 waddr/wdata 毒化指向 B 或 A；N+1 拍写口 0 禁用并毒化、写口 1 合法写入槽位 C；每拍 N 后与 N+1 后查询全池。
    expected: 仅合法启用口目标槽位在各自 N+1 生效（A 在 N+1、C 在 N+2）；禁用口毒化不污染 A/B/C；在途写按原可见时间完成，不因后续禁用拍被取消或延迟。
    oracle: 独立按可见时间排队的槽位模型 OR-SLOT-MODEL 与保持模型 OR-HOLD-MODEL。
    completion: 两查询口在 N 后与 N+1 后稳定窗口检查全池 112 位；至少覆盖空闲禁用、混合启用/禁用、在途写加禁用毒化三种历史；全部比较完成且流水清空。
    status: active
  - id: M-EMPTY-SINGLE-MULTI
    requirement: M-MATCH
    stimulus: 显式写满 56 槽位建立已知状态（含同键多槽、可区分槽、bit0/bit15 与高低字节模式）；父块在下降沿后于两查询口驱动 mask，依次构造零命中、单槽命中、多槽同键命中、不同 bank 同时命中、最高/最低数据位区分，在上升沿前稳定窗口读取 112 位。
    expected: 每个查询口每槽位输出 OR_b(mask[b]&data[j][b])，完整 56 位向量逐位一致；无 valid 过滤与最老选择（多命中全部返回 1）；零 mask 或零存储值不命中。
    oracle: 独立 56×16 槽位模型 OR-SLOT-MODEL 与独立按位与或函数 OR-MATCH-FN，不读取 DUT 输出作为 expected。
    completion: 两查询口在上升沿前稳定窗口检查完整 112 位；全部 56 槽位至少各参与一次命中与一次不命中比较；零/单/多/跨 bank/极值位分类均完成。
    status: active
  - id: M-FULL-POOL
    requirement: M-MATCH
    stimulus: 父块在 56 槽位写入 56 个可区分 16 位模式，使用全 1、单 bit 与字节模式查询两查询口完整候选集合，并在部分写生效前后查询观察集合变化。
    expected: 完整候选集合与独立模型逐位相同；全 1 查询下所有非零槽位命中、零值槽位不命中；单 bit 查询只命中对应位为 1 的槽位；候选集合不含 valid/年龄过滤。
    oracle: 独立槽位模型 OR-SLOT-MODEL 与组合函数 OR-MATCH-FN。
    completion: 两查询口检查完整 56 位；56 槽位全部参与比较；至少覆盖一个多槽同键与一个跨 bank 集合；结束后无未偿还写。
    status: active
  - id: M-NO-FILTER
    requirement: M-MATCH
    stimulus: 父块构造多个槽位同时命中（含同 bank 与跨 bank、与最老顺序无关）的查询，并构造仅单槽命中的对照；在下降沿后驱动两查询口 mask，在上升沿前稳定窗口读取 112 位。
    expected: 输出为完整候选集合，多命中全部置 1，不因无 valid/年龄信息而过滤或只保留最老；单命中对照只置对应位。
    oracle: 独立集合语义模型 OR-MATCH-FN。
    completion: 两查询口检查完整 56 位；至少一个 3 槽及以上同时命中的完整集合比较与一个单命中对照；两口均覆盖。
    status: active
  - id: P-QUERY-INDEP
    requirement: M-PORTS
    stimulus: 同拍在 io_violationMdata_0 与 io_violationMdata_1 驱动不同 mask，使口 0 命中集合 A、口 1 命中集合 B，A 与 B 各有独有槽位并有交集；并覆盖一口零 mask、另一口全 1 的对照；前态全池已知。
    expected: 口 0 输出仅对应 A、口 1 输出仅对应 B，各自完整 56 位；无串用、无覆盖、无互相门控。
    oracle: 独立双口模型分别计算 OR_b(mask_i[b]&data[j][b])（OR-MATCH-FN）。
    completion: 两查询口同拍在上升沿前稳定窗口检查完整 112 位；至少覆盖不同 mask、零/全 1 对照与正反例同时存在。
    status: active
  - id: P-QUERY-CROSS
    requirement: M-PORTS
    stimulus: 父块在相邻拍交换两查询口 mask（口 0 用 M1、口 1 用 M2；下一拍口 0 用 M2、口 1 用 M1），可同时改变已生效槽位；每拍读取 112 位。
    expected: 每拍各口输出仅随自身当前 mask 与当前已生效槽位变化，不锁存上一拍另一口值；交换后输出随之交换；两口各自覆盖全部 56 位命中与不命中。
    oracle: 独立双口组合模型 OR-MATCH-FN。
    completion: 两查询口在交换前后每拍检查完整 112 位；每口均完成 56 位比较；无串扰或历史残留。
    status: active
  - id: P-WRITE-ALL
    requirement: M-PORTS
    stimulus: 父块逐个写口 w=0,1,2 单独遍历槽位 0..55，io_wen_w=1、io_waddr_w=j、io_wdata_w 可区分，其余写口禁用可带毒化；每次写后等待至 N+1 经两查询口读取全池。
    expected: 每个写口都能更新任意槽位且仅更新目标；三个写口行为一致，无端口遗漏或地址解码差异。
    oracle: 独立槽位模型 OR-SLOT-MODEL（按写口记录）。
    completion: 两查询口在每次写 N+1 后检查全池；3 写口 × 56 槽位 = 168 次写入均经实际查询验证；每口覆盖 bank 边界；无未偿还写。
    status: active
  - id: B-ZERO-DISJOINT
    requirement: M-BYTES
    stimulus: 显式写满槽位，包含存储值 0、单 bit、多 bit、全 1；父块在两查询口施加查询 mask=0、与存储值不相交、部分相交、完全包含（查询包含存储与存储包含查询）等分类。
    expected: 查询 mask=0、存储值=0 或按位与为 0 时不命中；存在任一位交集时命中；部分相交与完全包含均按按位与或输出 1；逐槽位分类一致。
    oracle: 独立按位与或语义模型 OR-MATCH-FN（design 规格 M-BYTES）。
    completion: 两查询口在上升沿前稳定窗口检查完整 112 位；零查询、零存储、不相交、部分相交、完全包含五类均至少比较一次；全池逐位一致。
    status: active
  - id: B-SINGLE-BIT-SWEEP
    requirement: M-BYTES
    stimulus: 父块对每个字节位 b=0..15 写入只含 bit b 的槽位与不含 bit b 的槽位，驱动单 bit 查询 mask=1<<b 与多 bit 查询；对每个槽位做 16 次单 bit 查询还原 16 位值。
    expected: bit b 对应字节掩码第 b 位；单 bit 查询只命中存储中该位为 1 的槽位；高字节位 8..15 与低字节位 0..7 均正确；16 次单 bit 查询还原值与写入一致。
    oracle: 独立按位模型 OR-MATCH-FN 与写入历史 OR-SLOT-MODEL。
    completion: 两查询口检查完整 112 位；16 个字节位各至少一次命中与不命中比较；至少一个槽位完成 16 次单 bit 还原。
    status: active
  - id: B-MULTI-SLOT
    requirement: M-BYTES
    stimulus: 父块对多个槽位写入不同字节模式（含同 bank 与跨 bank），同拍以同一查询 mask 查询两查询口，再改变查询 mask 覆盖不同字节位；前态全池已写。
    expected: 每槽位命中位独立计算，多槽并行结果与逐槽模型一致，无跨槽串扰。
    oracle: 独立按位与或模型 OR-MATCH-FN。
    completion: 两查询口检查完整 112 位；至少 8 个不同模式槽位并行比较；两口完整 56 位比较完成。
    status: active
  - id: R-SAME-SLOT-CONSEC
    requirement: M-REUSE
    stimulus: 父块在相邻上升沿 N、N+1、N+2 经同一写口以及不同写口连续覆盖同一槽位 j 为 A、B、C（字节模式可区分）；在 N/N+1/N+2 前后查询该槽位与全池。
    expected: A 于 N+1 后生效，B 于 N+2 后生效覆盖 A，C 于 N+3 后生效覆盖 B；每个时刻旧键失效、新键按自身 N+1 可见；无提前、无迟到、无旧写晚到覆盖新值。
    oracle: 独立按可见时间排队的写队列与槽位模型 OR-SLOT-MODEL。
    completion: 两查询口在 N/N+1/N+2 前后稳定窗口检查全池；至少 3 次连续同槽位覆盖；每个可见边沿后比较完成，最终值与模型一致且无未偿还写。
    status: active
  - id: R-CROSS-BANK
    requirement: M-REUSE
    stimulus: 父块执行跨 bank 交错写序列：同拍多口写不同 bank 槽位，下一拍改写另一 bank 槽位与一个旧槽位，跨 bank 交错覆盖；每拍查询全池。
    expected: 每个槽位按自身最后一次可见写入更新，旧键失效、新键在各自 N+1 后生效；不同 bank 与槽位互不干扰。
    oracle: 独立排队槽位模型 OR-SLOT-MODEL。
    completion: 两查询口每拍上升沿后检查全池；覆盖至少 8 个 bank 的交错序列，全部写入生效并比较，结束后全池一致。
    status: active
  - id: R-CONCURRENT-PORTS
    requirement: M-REUSE
    stimulus: 父块在上升沿 N 经写口 0 写槽位 j=A，在上升沿 N+1 经写口 1 写同一槽位 j=B（相邻拍合法、同拍地址互异），同时写口 2 在 N+1 写另一槽位 C；每拍查询全池。
    expected: A 在 N+1 后可见，B 在 N+2 后覆盖 A，C 在 N+2 后生效；无旧写 A 在 B 之后覆盖 B。
    oracle: 独立排队槽位模型 OR-SLOT-MODEL。
    completion: 两查询口每拍上升沿后检查全池；跨写口连续同槽位覆盖序列至少一次，所有边沿比较完成，最终值 B 与 C 正确且无未偿还写。
    status: active
  - id: R-RANDOM
    requirement: M-REUSE
    stimulus: 父块按固定种子每拍驱动 0~3 路合法写（启用地址 0..55 且同拍互异）、随机 16 位 wdata 与两查询口 mask（含零/全 1/单 bit），禁用口随机毒化；连续若干十拍，每拍 N 前与 N+1 后查询全池。
    expected: 独立排队槽位模型逐拍逐槽位逐位一致；无提前、迟到或旧写覆盖新值；结束后全池状态一致且无未偿还写。
    oracle: 独立排队槽位模型 OR-SLOT-MODEL 与组合函数 OR-MATCH-FN，不读取 DUT 内部状态。
    completion: 两查询口每拍检查全池 112 位；固定种子完整运行并与模型逐拍比较；结束时所有已生效写经查询验证；随机空间残余在退出范围说明。
    status: active
  - id: I-UNWRITTEN-QUERY
    requirement: M-INIT
    stimulus: 上电后未施加写或仅部分写时，父块接口角色对从未合法写入槽位施加任意查询 mask；允许查询域与父块 allocated 过滤假设待设计 owner 确认后定义。
    expected: 待设计 owner 确认未写槽位上电初值与屏蔽规则；当前验证侧以 None 屏蔽未写槽位，不把仿真器零初值当规格。
    oracle: 尚无独立依据；design 规格 M-INIT 保持 open，OR-INIT 无独立 expected。
    completion: 取得独立依据后定义定向比较并覆盖未写槽位查询；当前不计入通过范围，不能声明该行为已验证。
    status: deferred
    reason: 设计 owner 未确认无 reset 槽位初值语义与父块过滤假设；derive 模式无独立输入文档；关闭条件为获得 owner 确认后补定向场景。
  - id: X-SAME-ADDR-MULTI
    requirement: M-WRITE
    stimulus: 同拍两个以上写口同时驱动 io_wen=1 且 io_waddr 相同。
    expected: 不属于合法功能合同，不定义期望；源码 LoadQueueData.scala:127-132 assert 禁止且父块 freeList 保证同拍地址互异；生成 RTL 无断言且实现按位或合并非定义优先级。
    oracle: 非法域依据（源码 assert 与父块分配互异），非功能 oracle。
    completion: 不纳入合法场景完成义务与通过范围，仅保留域外说明。
    status: out-of-domain
    reason: 同拍同地址多写为源码明确禁止的非法输入；实现按位或合并结果不作为功能要求或 PASS 依据。
  - id: X-OOB-WADDR
    requirement: M-WRITE
    stimulus: 父块接口角色在启用写口驱动 io_waddr=56..63。
    expected: 不定义功能期望；父块 freeList 只产生 0..55；生成 RTL 仅路由 bits[55:0]，越界写表现为忽略。
    oracle: 合法域来源 LoadQueueRAW.scala freeList 分配（0..55），非功能 oracle。
    completion: 不纳入通过依据；如需定义非法行为需设计 owner 另行确认。
    status: out-of-domain
    reason: 越界写超出父块可达合法域且未被源码要求定义；不提升为功能要求。
  - id: X-DELETED-PORTS
    requirement: M-PORTS
    stimulus: 尝试驱动已删除的 ren/raddr/rdata/releaseMmask/releaseViolationMmask/violationCheckLine 与 reset。
    expected: 不适用；生成 RTL 无这些端口且实际父块 LoadQueueRAW 未使用，不可驱动或观察。
    oracle: LqMaskModule.sv 端口清单与 LoadQueueRAW.scala 使用位置，非功能 oracle。
    completion: 不纳入覆盖或通过声明；其他消费者需要时另立合同。
    status: out-of-domain
    reason: 源码 IO 已被生成优化移除且父块未使用，不声明同步读、release 或 reset 功能已验证。
```
