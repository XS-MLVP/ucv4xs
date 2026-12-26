
# ExceptionInfoGen 验证规格

## 1. 范围、依据与使用方式

本文件把 ut_project/docs/spec/design/ExceptionInfoGen.md 中的 5 个功能组（FG-IN、FG-SELECT、FG-HIST、FG-OUT、FG-OBS）、10 条要求（EI-*）和 10 个检查点（CK-*）展开为可执行的硬件事务场景与结果矩阵。启动时 UTProject(action="inspect") 返回 documents: {}，没有独立的 ExceptionInfoGen 行为规格；因此本文件中所有 expected 与 oracle 均保持 inferred 或 open，不冒充已确认合同，也不填写任何尚未执行的 PASS/FAIL 结果。实际运行、nodeid、波形和覆盖结果只写入 docs/reviews/ 或交付报告，不回填本文件。

本 DUT 的端口边界是生成 SV 顶层（ExceptionInfoGen/ExceptionInfoGen.sv:46-192）：输入为 clock、reset、io_redirect_*、io_fromCsr_* 与 io_req_0..7，输出只有 io_exceptionInfo_vaddr[63:0]、io_exceptionInfo_gpaddr[63:0] 和 io_exceptionInfo_isForVSnonLeafPTE。io_exceptionInfo_valid/currentValid/vstart/vl/robIdx/uopIdx/exceptionVec/vaNeedExt/isHyper 不是导出端口，只能作为观察缺口或内部波形诊断，不能作为端口级通过依据。

本规格中所有行为都是硬件事务：

- 上游生产者在本层接口上的角色只按信号名说明：请求生产者驱动 io_req_i_valid/bits_*；重定向生产者驱动 io_redirect_valid/bits_*；CSR 生产者驱动 io_fromCsr_*；消费者接收 io_exceptionInfo_*。单元测试可以代驱这些接口角色，但本层只观察 DUT 端口，不把整机上层的产生条件当作本层行为。
- 输入在 clock 上升沿采样；没有 ready 或反压，valid 是电平而不是握手。输出没有握手，currentExcp 更新后在上升沿之后组合可见；CSR 对 vaddr 的影响是组合传播。
- 每个场景写清前态、生效条件、采样沿、接收端检查的端口和完成义务；禁止副作用必须逐场景核对。

## 2. 行为族与结果域矩阵

下表是类别 × 响应结果域的计划总览；具体可执行条目在 §6 的 behavior_matrix 中逐行展开。表中 planned 表示计划比较，gap 表示独立判据或观察不足并给出残余，不表示 DUT 已通过。

| 功能组 / 要求 | 合法边界与历史域 | 正常接收/选择/保持/组合结果 | 响应归属与次数 | 时序与完成 | 未证明/范围处置 |
|---|---|---|---|---|---|
| FG-IN / EI-IN-ADMIT | 8 路 io_req_i 的合法有效电平、各端口实际导出的 exceptionVec 子集、单比特/多比特/全 0、单路与同拍多路、固定流水空拍 | valid=1 且导出位 OR 为 1 才成为候选；无效或全 0 不改变输出；有效候选 payload 整包传递 | 每路候选最多形成一个流水项，多路并发不丢失不重复；未选中者无副作用 | 输入在 T1 上升沿采样，T2 进 s2，T3 更新 currentExcp，T3 沿后输出可见；无握手 | 上游同拍多异常合法域缺 producer 合同（gap） |
| FG-IN / EI-FLUSH | io_redirect_valid=0/1、level=0/1、同槽同/不同 isFormer、flag/value 年龄关系与 0/255 回绕、redirect 分别命中 s0/s1/s2/current、同拍有/无新候选 | 命中 needFlush 的候选在对应级被过滤；未命中保持；current 命中且无新 outValid 时清 currentValid | 每个 redirect 位置独立过滤一次；被 flush 候选不得在后续成为选中结果 | s0 在输入采样沿生效；s1/s2 在其组合选择拍生效；current 在更新沿采样判定；各拍使用当前拍 io_redirect | 独立 RobPtr.needFlush 合同、同拍冲突优先级、currentValid 导出缺失（gap） |
| FG-SELECT / EI-SEL-OLDEST | 同组四路与跨两组并发、robIdx flag/value 边界与回绕、isFormer 组合、有效/无效/hasException=0 混合、单组与双组 | s1 每组选最老有效候选；s2 在两组结果间选最老并整包传递 payload | 同拍多候选只保留最老；未选中候选 payload 不得影响输出 | 组选为 s1Bits/s2Bits 寄存后的组合逻辑，结果在下一上升沿进入 currentExcp，整体 3 拍延迟 | 独立 RobPtr 循环年龄/isFormer 合同缺失（gap） |
| FG-SELECT / EI-SEL-TIE | 同组与跨组两路 robIdx(flag/value/isFormer) 完全相同而可观察 payload 不同；无 uopIdx 驱动端口 | 可观察 payload 完整来自同一被选候选且重复稳定；并列胜者顺序仅记录 RTL 推断行为 | 同组与跨组并列分别记录；不混合字段 | 与 EI-SEL-OLDEST 同拍组合选择 | 独立 tie-break 顺序、uopIdx 裁剪与观察（gap） |
| FG-HIST / EI-HIST-UPDATE | currentValid=0/1 历史链：空拍、首个候选、更老替换、较新/同身份保持、current 命中 redirect 且 outValid=0/1 | currentValid=0 时装载 s2 输出并置位；currentValid=1 时仅 outValid=1 且新候选更老才替换；命中且无 outValid 清 currentValid | 每次上升沿核对替换/保持/清空后果；无额外输出变化 | 所有更新在 posedge clock 同步发生；输出在上升沿后组合反映新 currentExcp | currentValid 未导出、同拍冲突优先级、无 outValid 装载语义（gap） |
| FG-HIST / EI-RESET | 已知历史状态后异步 reset 脉冲/保持、无时钟沿异步断言、释放后空拍、首个合法候选、构建初始化宏配置 | reset 只清 currentValid；currentExcp/s1/s2 无复位分支；首个合法候选之后按正常流水/历史规则 | reset 期间与释放后首个合法候选前不设虚假固定期望；首个候选后逐拍结清 | reset 上升沿异步清 currentValid；其余寄存器仅在 posedge clock 写入 | 复位后未初始化输出期望、在途取消边界、构建宏配置（gap） |
| FG-OUT / EI-VA-EXT | vaNeedExt=0/1、Bare/Sv39/Sv48/Sv39x4/Sv48x4 模式选择、priv_virt/isHyper/priv_dmode/satp/vsatp/hgatp 合法 0/8/9 组合、vaddr bit38/40/47/49/63 边界、CSR 同拍变化、非法模式编码 | vaNeedExt=0 原样直通；vaNeedExt=1 按模式和 isVirt 选择零扩展/符号扩展或输出 0；CSR 变化同拍组合改变 vaddr | 每个模式×边界样本完整比较 64 位输出；gpaddr/isForVSnonLeafPTE 不随 CSR 改变 | 纯组合路径，不等待时钟沿；组合稳定后读取 | 独立架构/CSR 模式编码与非法编码语义（gap） |
| FG-OUT / EI-OUT-PASS | 选中候选 gpaddr/isForVSnonLeafPTE 取可区分值；保持 current 不变时扫描 CSR；随后替换 currentExcp；空拍推进时钟 | gpaddr/isForVSnonLeafPTE 直接取 currentExcp 对应字段，CSR 变化和空拍不改变，仅替换时更新 | 每次替换后核对直通字段；无 valid/ready 握手 | 组合跟随 currentExcp 寄存器，更新沿后同拍可见 | 有效性协议、vstart/vl 未导出（gap） |
| FG-OBS / EI-OBS-VALID | 源码类型、生成顶层端口、逐字段引用三向核对；仅改变隐藏字段或有效状态的成对输入样本 | 实际可观察仅为三个导出端口；缺失字段不得用零值填充冒充结果 | 缺失字段逐项记录消费者影响、关闭条件和承接方 | 缺失字段无端口时序可核对；导出字段时序见 EI-VA-EXT/EI-OUT-PASS | valid/vstart/vl/robIdx/uopIdx/exceptionVec/vaNeedExt/isHyper 观察缺口（gap） |
| FG-OBS / EI-OBS-PORT | 按实际端口逐路驱动导出 exceptionVec 位与 vaNeedExt/isHyper/gpaddr/isForVSnonLeafPTE；未导出位/常量字段只记录结构事实 | 逐端口位集合与常量清单一致；req_5/6/7 常量字段选中时呈现清单规定值；未导出位不计为已覆盖 | 每个端口类分别核对；常量字段影响只经三个导出端口间接观察 | 输入端口宽度/常量结构固定；其余时序同 EI-IN-ADMIT/EI-SEL-OLDEST | 裁剪与常量连接意图缺配置基线、无 uopIdx/vstart/vl 输入（gap） |

## 3. 独立预期来源、身份与适用域

本文件区分“独立预期模型”“结构事实”和“仅实现观察”。因为本轮没有独立 ExceptionInfoGen 文本规格，下列 oracle 全部标为 inferred 或 open；在后续运行与报告中必须保留该依据状态。

| Oracle ID | 预期来源与模型 | 适用范围 | 身份/单位/粒度 | 依据状态与关闭条件 |
|---|---|---|---|---|
| ORA-ADMIT | 独立三级流水准入模型：上升沿采样，valid 与导出 exceptionVec 位 OR 判定，固定 s1→s2→currentExcp 延迟；不读取 DUT 内部状态 | EI-IN-ADMIT 的接收/拒绝、单/多比特、payload 传递、固定延迟 | 请求身份为端口号 i 与输入拍；地址单位为 64 位 VA/GPA；payload 字段逐项对应 | inferred；需独立 ExceptionInfoGen 行为与 producer 合法域合同 |
| ORA-FLUSH | 独立 needFlush/redirect 模型：按 RobPtr 同槽、isFormer 与循环 flag/value 年龄关系描述命中；各流水级使用当前拍 redirect | EI-FLUSH 的 s0/s1/s2/current 过滤与保持/清除后果 | redirect 身份为 RobPtr(flag,value,isFormer)，与候选身份同域；每拍一次过滤 | inferred/open；需 RobPtr.needFlush 与 redirect 协议合同，并确认同拍冲突优先级 |
| ORA-OLDEST | 独立最老选择模型：每组四路及两组之间按循环 ROB 年龄和同槽 isFormer 规则比较；空组不贡献候选；选中者整包传递 | EI-SEL-OLDEST 的组内/跨组胜者、payload 完整性和无副作用 | 年龄域为 8 位 value 加 1 位 flag 的循环指针；isFormer 为同槽先后位；uopIdx 在当前端口不可见 | inferred；需独立 RobPtr 排序/isFormer 合同；成对样本必须能区分朴素无符号比较 |
| ORA-TIE | 仅使用 payload 完整性/一致性不变量：输出三个字段来自同一个被选候选且重复样本稳定；并列胜者顺序不作正确性判定 | EI-SEL-TIE 的可观察一致性 | 两候选可观察字段需取可区分值；隐藏 uopIdx 不在端口域 | 不变量可用于 planned 比较；并列顺序与 uopIdx 项为 open，需设计负责人合同 |
| ORA-HIST | 独立异常历史状态机：currentValid=0 装载 s2 输出并置位；currentValid=1 仅 outValid=1 且新候选更老时替换；命中 current 且无 outValid 时清 currentValid；其余保持 | EI-HIST-UPDATE 的替换/保持/清空后果和输出更新拍 | 当前异常身份为 robIdx 加源码 uopIdx；有效状态为内部 1 位；输出为三个可观察字段 | inferred；需异常历史替换/保持/清空优先级合同与有效消费者协议 |
| ORA-RESET | 结构事实：reset 为异步高有效且只清 currentValid；其余寄存器无复位分支；复位后首个合法候选后的行为复用 ORA-ADMIT/ORA-HIST | EI-RESET 的复位脉冲、异步断言、首个候选 | reset 生效沿异步；寄存器初始化依赖构建宏 | open；需上层复位/启动合同、在途取消边界和构建宏配置 |
| ORA-VA | 独立地址扩展公式：Bare 零扩展 vaddr[47:0]；Sv39 符号扩展 vaddr[38:0]；Sv48 符号扩展 vaddr[47:0]；Sv39x4 零扩展 vaddr[40:0]；Sv48x4 零扩展 vaddr[49:0]；vaNeedExt=0 直通；无匹配输出 0 仅记录 | EI-VA-EXT 的模式×边界、符号方向、组合时序 | 地址单位为 64 位 VA/GPA/PA；模式为 4 位编码 0/8/9 及 dmode 2 位；bit38/40/47/49/63 为截断/扩展边界 | inferred/open；需架构/CSR 模式编码、合法域和非法编码合同 |
| ORA-PASS | 独立直通与隔离不变量：gpaddr/isForVSnonLeafPTE 等于 currentExcp 对应字段，CSR 变化和空拍不改变，仅 currentExcp 替换时更新；vaddr 可随 CSR 组合变化 | EI-OUT-PASS 的直通、保持、更新与 CSR 隔离 | gpaddr 为 64 位，isForVSnonLeafPTE 为 1 位；与 vaddr 分开比较 | inferred；需消费者采样/有效协议与 vstart/vl 交付合同 |
| ORA-OBS | 生成顶层端口清单与源码类型的三向核对；隐藏字段不进入导出端口域 | EI-OBS-VALID 的缺失字段清单与不可区分样本 | 端口域只有 vaddr/gpaddr/isForVSnonLeafPTE；隐藏字段包括 valid/vstart/vl/robIdx/uopIdx/exceptionVec/vaNeedExt/isHyper | open；需生成配置/裁剪意图与消费者合同 |
| ORA-PORT | 逐端口导出 exceptionVec 位集合和常量连接表（设计 §1.3）；只从实际导出端口驱动，未导出位与常量字段不伪造驱动 | EI-OBS-PORT 的端口域、常量字段可观察后果 | 端口号 0..7；每端口位集合与常量字段逐项映射；不把常量值当作独立覆盖 | inferred/open；需生成配置/基线或 producer 连接资料确认裁剪意图 |

### 3.1 代表性错误算法与成对对照

为避免“模型与 RTL 同源错误”和样本无区分性，后续比较器自检与场景样本需要显式覆盖以下错误算法；它们只用于证明样本有区分力，不列为 DUT 结果：

- 朴素无符号比较（只比 robIdx.value 而忽略 flag 回绕和 isFormer）在 flag 不同或 value 0/255 回绕样本上会选错；用相同输入对照 ORA-OLDEST/ORA-FLUSH 的循环模型，必须出现不同胜者/过滤结果。
- 用零扩展代替符号扩展（或把 Sv39/Sv48 符号位方向写反）在 vaddr bit38/bit47 为 1 的样本上产生不同高 16/25 位；成对取符号位 0 与 1。
- 用 2 拍或 4 拍代替固定 3 拍流水延迟会在 T2/T3 沿采样点出现不同输出；用空拍与单候选序列区分。
- 把 valid 当作握手或把输出当作需要 ready 会与“每个上升沿采样、无背压”模型冲突；用连续有效与中途撤销样本区分。
- 忽略同拍 redirect 或只在 s0 过滤会在 s1/s2/current 位置样本上留下陈旧候选；每个位置构造命中/不命中成对样本。
- 只比较低地址位或只比较 vaddr 而忽略 gpaddr/isForVSnonLeafPTE 直通，会在 CSR 扫描或替换样本上出现字段不一致；按字段独立比较。
- 把未导出 exceptionVec 位或常量连接字段当成已覆盖，会在端口位集合/常量清单核对中暴露；未导出位和常量项保留 gap，不计入覆盖信用。

## 4. 大空间抽样与定向覆盖理由

本 DUT 的组合空间来自 8 个请求端口的稀疏 exceptionVec 位、robIdx 的 10 位年龄域（flag+value）、isFormer、多路并发、四级 redirect 位置、CSR 模式组合和 vaddr 64 位。这里不要求全笛卡尔积，而是按可区分结果和边界分层：

1. 端口按导出的 exceptionVec 位集合分组：req_0/1/2/6 一组（{23,21,19,15,13,7,6,5,4,3}），req_3/4 一组（{23,19,15,7,6,3}），req_5 单独（{19,7}，vaNeedExt=1、gpaddr=0、isForVSnonLeafPTE=0），req_7 单独（全部导出位，vaNeedExt=0、isHyper=0）。每类覆盖全 0、每个导出位单 1、代表多比特组合，以及无效 valid；这能区分位集合裁剪、OR 判定错误和常量连接错误，无需逐位对所有端口做 2^10 枚举。
2. robIdx 年龄只对能区分循环关系与朴素比较的边界定向：flag 0/1 × value 0/1/254/255，同槽同/不同 isFormer，以及同拍多路中的相对顺序。其余值域留给后续约束随机在固定种子下按层抽样；本规格不把抽样声称为穷举。
3. redirect 按关系类别（level 同槽同/不同 isFormer、年龄更老/更新、flag 回绕、valid=0 对照）和位置类别（s0/s1/s2/current）交叉，但不与全部 8 路×全部年龄值做笛卡尔积；每个位置至少覆盖命中、不命中和同拍有/无 outValid 的代表样本。
4. CSR 模式按架构路径类别定向：非虚拟 dmode==3（Bare）、非虚拟 satp 0/8/9、虚拟 vsatp 8/9、虚拟 vsatp=0 时 hgatp 0/8/9、vaNeedExt=0 直通；每个模式只取能区分截断宽度与符号方向的 vaddr 边界值（bit38/40/47/49/63），非法编码另列 gap 样本，不混入合法域。
5. 历史序列按状态转换类定向：空拍、首个候选、currentValid=1 时更老替换/较新保持/同身份保持、命中 current 且无新候选、命中 current 且同拍有新候选；每段在每次上升沿后检查，不要求所有长度序列穷举。
6. 并列样本只构造同组与跨组最小两路对，payload 取可区分值；因为 uopIdx 无端口，不能声称覆盖同身份不同 uopIdx 的顺序，相关项保留 gap。

## 5. 观察缺口、禁止副作用与残余

- OBS-1（valid/currentValid 未导出）：端口不能判断 io_exceptionInfo 样本是否有效；currentValid 的清空与装载只能间接观察或用内部波形诊断。EI-OBS-VALID 与 EI-HIST-UPDATE/EI-FLUSH 的相关项保持 gap。
- OBS-2（vstart/vl 未导出）：Scala ExceptionOut 声明了 vstart/vl，生成 SV 顶层没有输出；本层无法验证其正确性，保持 gap。
- OBS-3（robIdx/uopIdx 未导出且 uopIdx 输入不存在）：无法从端口确认选中候选身份、并列 tie-break 或同身份不同 uopIdx 顺序；s2 的 uopIdx 恒接 0 只是结构事实，不构成行为覆盖。
- OBS-4/OBS-5（逐端口 exceptionVec 裁剪与常量连接）：未导出位在模块内接常量 0；req_5/6/7 的 vaNeedExt/isHyper/gpaddr/isForVSnonLeafPTE 有常量连接。只能从实际端口驱动，不能把常量值当成该端口已独立覆盖；裁剪/常量是否有意配置保持 gap。
- OBS-6（导出字段可观察但 oracle 未确认）：vaddr/gpaddr/isForVSnonLeafPTE 可完整观察，但 CSR/地址扩展语义仍是 inferred；非法模式编码与优先级保持 gap。
- 禁止副作用：无效、hasException=0、被 flush 或未选中的候选不得改变后续 currentExcp 对应输出；CSR 变化不得改变 gpaddr/isForVSnonLeafPTE；reset 不得清除 currentExcp/s1/s2；任何样本都不得产生输入端口回写或外部副作用。
- 完成义务统一要求：每个注入的合法候选在固定流水窗口（3 拍加组合稳定）内要么反映到输出、要么被更老候选或 flush 明确覆盖；每个场景在有限观察窗口内确认无额外输出变化；未确认项保持 gap，不以“已列出缺口”当作通过。

## 6. 场景、检查点与结果矩阵

本节每个场景均以 DUT 端口信号描述：请求生产者在 io_req_i_* 上驱动，重定向生产者在 io_redirect_* 上驱动，CSR 生产者在 io_fromCsr_* 上驱动；接收端在指定时钟沿或组合稳定后检查 io_exceptionInfo_vaddr/gpaddr/isForVSnonLeafPTE。输入采样是上升沿电平事件，无握手/背压；输出更新是寄存器上升沿后的组合传播，CSR 到 vaddr 是纯组合传播。每个场景的 expected 都是独立模型或明确标记的观察不变量，不来自读取 DUT 内部状态；所有未确认的判据保留 gap。

独立依据缺口与观察缺口对应的 28 个 gap 矩阵单元已归属下方 10 个 deferred 场景（S-IN-ADMIT-OPEN、S-FLUSH-OPEN、S-SEL-OLDEST-OPEN、S-SEL-TIE-OPEN、S-HIST-UPDATE-OPEN、S-RESET-OPEN、S-VA-EXT-OPEN、S-OUT-PASS-OPEN、S-OBS-VALID-OPEN、S-OBS-PORT-OPEN）；前述 active 场景仅保留 planned 单元，其事务、expected 与比较语义不变，gap 的依据、影响与关闭条件仍按各 deferred 场景的 reason 与 §8 披露，不计为通过。

### 6.1 场景硬件事务摘要

| 场景 ID | 生产者/端口/前态与生效条件 | 事务类型 | 接收端检查点与沿 | 主要禁止副作用/残余 |
|---|---|---|---|---|
| S-ADMIT-PORT-BASICS | 请求生产者在独立周期驱动 io_req_i_valid 与 io_req_i_bits_exceptionVec_*；前态无候选；上升沿有效条件 valid=1 且导出位 OR=1 | 单周期采样事件；每个周期一个样本 | 消费者在 T3 上升沿后检查三个输出字段；全 0/valid=0 时检查窗口内无输出变化 | 无效/全 0 端口不得影响输出；上游并发合法域 gap |
| S-ADMIT-PAYLOAD | 请求生产者在单一路驱动 io_req_i_valid=1、exceptionVec 非零及可区分 payload；CSR 固定为已知合法模式 | 单周期采样 + 固定 3 级流水 | 消费者在 T1/T2/T3 沿后检查输出，T3 沿后逐字段比较 vaddr/gpaddr/isForVSnonLeafPTE | 未选中端口 payload 无副作用；常量字段按端口域 |
| S-ADMIT-CONCURRENT | 请求生产者同拍在多个 io_req_i 端口驱动有效候选与可区分 payload；前态为空；同拍所有端口在上升沿同时采样 | 单周期多路并发事件 | 消费者在 T3 沿后检查输出为最老候选 payload，并在窗口内确认无额外变化 | 非最老候选无副作用；producer 同拍多异常合同 gap |
| S-FLUSH-RELATION | 重定向生产者驱动 io_redirect_valid/bits_level/robIdx，请求生产者在 io_req_i 驱动候选；生效条件为上升沿或组合选择拍使用当前拍 io_redirect | 单周期电平事件（valid 持续一拍或多拍） | 消费者在采样沿后对应流水窗口检查输出保持/更新；被过滤候选不得出现 | 独立 needFlush 公式合同 gap；不得把未命中当命中 |
| S-FLUSH-STAGES | 重定向生产者在候选位于 s0/s1/s2/current 的不同拍分别驱动 io_redirect_valid=1；前态由已注入候选建立 | 单周期重定向事件作用于对应流水级 | 消费者在对应拍及后续 3 拍窗口检查输出是否被陈旧候选改变 | 被 flush 候选不得成为选中结果；currentValid 清除不可直接观察 |
| S-FLUSH-WRAP | 重定向与请求生产者在 robIdx flag/value 边界（0/1/254/255 与 flag 翻转）驱动成对关系；同拍使用当前 redirect | 单周期边界关系事件 | 消费者在对应级与后续窗口检查过滤/保持结果，并与朴素比较反例对照 | 独立 RobPtr 合同 gap；不扩大非法协议序列 |
| S-SEL-GROUP | 请求生产者同拍在组 0（req_0..3）或组 1（req_4..7）驱动多个有效候选、无效候选与可区分 payload；上升沿采样 | 单周期组内并发选择 | 消费者在 T3 沿后检查输出为组内最老有效候选 payload | 无效/hasException=0 与未选中候选无副作用 |
| S-SEL-CROSS | 请求生产者同拍在两组各驱动至少一个候选，或仅一组驱动；payload 可区分；上升沿采样 | 单周期跨组并发选择 | 消费者在 T3 沿后检查输出为两组最老中的更老者或唯一组胜者 | 空组不贡献候选；字段不得混合 |
| S-SEL-AGE-BOUNDARY | 请求生产者在同组/跨组驱动 robIdx 回绕、flag 不同、同槽 isFormer 组合的成对候选；payload 可区分 | 单周期边界比较事件 | 消费者在 T3 沿后检查胜者 payload 与独立循环模型一致 | 朴素无符号比较应被成对样本区分；独立排序合同 gap |
| S-TIE-SAME-GROUP | 请求生产者同拍在同组两个端口驱动完全相同的 robIdx(flag/value/isFormer) 但可观察 payload 不同；前态无候选 | 单周期并列事件 | 消费者在 T3 沿后检查输出字段完整来自同一候选且重复样本稳定 | 并列胜者顺序不作正确性判定；uopIdx 无端口 |
| S-TIE-CROSS-GROUP | 请求生产者同拍在组 0 与组 1 各驱动一个 robIdx 完全相同而 payload 不同的候选；上升沿采样 | 单周期跨组并列事件 | 消费者在 T3 沿后检查 payload 完整性与重复稳定性 | 组优先级合同 gap；uopIdx 恒 0 不可观察 |
| S-HIST-REPLACE-HOLD | 请求生产者按拍序列驱动空拍、首个候选、更老候选、较新/同身份候选；前态 currentValid 与 currentExcp 由序列建立 | 多周期历史序列；每拍上升沿更新 | 消费者在每次更新沿后检查输出替换/保持，并在后续空拍确认无额外变化 | currentValid 不可见；仅更老且 outValid 时替换 |
| S-HIST-CLEAR-LOAD | 请求生产者先装载已知候选，再通过重定向命中 current 且无新候选清 currentValid；随后空拍观察装载行为 | 多周期历史 + redirect 事件 | 消费者在清空沿后与后续空拍检查输出是否按 s2 历史装载并记录 | currentValid 未导出；无 outValid 装载语义 open |
| S-HIST-REDIRECT-CONFLICT | 请求生产者建立 currentValid=1 历史，重定向生产者同拍命中 current，并分别驱动 outValid=0 或 1 的新候选 | 多周期历史 + 同拍冲突事件 | 消费者在冲突沿后检查输出保持或按最老规则更新 | 同拍冲突优先级合同 gap；currentValid 不可见 |
| S-RESET-PULSE | 系统驱动 reset 高有效脉冲/保持覆盖已知历史状态；复位释放后空拍再注入首个合法候选 | 异步复位事件 + 后续上升沿采样 | 消费者在复位期间/释放后记录输出，不设虚假固定期望；首个候选后按 3 拍检查 | currentExcp/s1/s2 无复位分支；复位后未初始化期望 open |
| S-RESET-ASYNC | 系统在两个时钟沿之间异步断言并释放 reset，随后注入更晚候选；另设不复位对照序列 | 无时钟沿异步复位事件 + 后续采样 | 消费者在首个候选后检查输出是否覆盖旧 currentExcp，并与不复位对照比较 | 异步生效沿不可直接观察；构建宏配置 gap |
| S-VA-MODE-SWEEP | CSR 生产者驱动 io_fromCsr_* 合法模式与 priv_virt/dmode/isHyper；请求生产者已装载固定 vaddr/vaNeedExt 候选；组合路径无时钟等待 | 纯组合传播（currentExcp/CSR 变化同拍） | 消费者在组合稳定后检查 io_exceptionInfo_vaddr[63:0] 全 64 位 | 非法模式另列 gap；gpaddr/isForVSnonLeafPTE 不受 CSR 影响 |
| S-VA-BOUNDARY | 请求生产者装载含 bit38/40/47/49/63 边界与高低符号位的 vaddr；CSR 固定在对应合法模式；组合稳定后检查 | 纯组合传播 | 消费者对每个边界样本检查完整 64 位 vaddr 扩展/直通结果 | 不得把零扩展与符号扩展混淆；独立架构合同 gap |
| S-VA-INVALID-CSR | CSR 生产者驱动 satp/vsatp/hgatp 非法编码（0/8/9 之外）并与合法 priv_virt/dmode/isHyper 组合；currentExcp 固定 | 纯组合传播 | 消费者记录 vaddr 观察值，同时检查 gpaddr/isForVSnonLeafPTE 直通稳定；不判定非法编码正确性 | 非法编码语义 open；RTL 输出 0 不作已确认 oracle |
| S-OUT-PASS-THRU | 请求生产者选中 gpaddr/isForVSnonLeafPTE 可区分候选；保持 current 不变时 CSR 生产者扫描 io_fromCsr_*；随后替换 currentExcp；空拍推进时钟 | 组合跟随 + 上升沿替换事件 | 消费者在 CSR 扫描、空拍和替换沿后检查 gpaddr/isForVSnonLeafPTE | 输出无 valid/ready；vstart/vl 未导出 |
| S-OUT-CSR-ISOLATION | CSR 生产者在 currentExcp 固定时扫描合法模式与 priv_virt/dmode/isHyper；请求生产者不注入新候选 | 纯组合传播 | 消费者同时检查 vaddr 随 CSR 变化而 gpaddr/isForVSnonLeafPTE 保持不变 | 两字段不得被 CSR 误改；无效协议缺口保留 |
| S-OBS-MISSING-FIELDS | 请求生产者构造仅隐藏字段（exceptionVec 原因位等）不同、可观察字段相同的成对样本；同时做源码/端口三向核对 | 单周期成对观察样本 + 静态端口核对 | 消费者在 T3 沿后比较三个导出端口是否相同；缺失字段逐项登记为 gap | 隐藏字段无端口观察；不得用零值填充冒充结果 |
| S-OBS-PORT-MAP | 请求生产者按实际端口逐路驱动导出 exceptionVec 位与可驱动 payload；未导出位/常量字段只记录结构事实不伪造驱动 | 单周期采样 + 静态端口清单核对 | 消费者在 T3 沿后检查可观察影响，并与逐端口位集合清单对账 | 裁剪/常量意图 open；未导出位不计覆盖 |
| S-OBS-CONST-OBSERVABLE | 请求生产者分别选中 req_5、req_6、req_7 的候选，驱动可区分 vaddr 及可驱动字段，使常量连接字段影响可观察 | 单周期采样 + 固定流水 | 消费者在 T3 沿后检查常量字段对应的输出后果与端口清单一致 | 常量字段不可独立驱动；不得伪造独立覆盖 |


```yaml
kind: verification
dut: ExceptionInfoGen
scenarios:
- id: S-ADMIT-PORT-BASICS
  requirement: EI-IN-ADMIT
  stimulus: 请求生产者在独立周期驱动 io_req_i_valid 与 io_req_i_bits_exceptionVec_*；前态无候选、无重定向；在 clock 上升沿按电平采样。每个端口类覆盖 valid=0、valid=1
    且导出位全 0、每个导出位单 1 和代表多比特组合；仅驱动实际导出位，不驱动未导出位。
  expected: 仅 valid=1 且导出 exceptionVec 位按位 OR 为 1 的端口成为候选；valid=0 或全 0 端口不产生候选且不改变输出；单比特与多比特组合都只形成一个候选；每类端口的可驱动位集合与设计端口表一致。
  oracle: ORA-ADMIT（独立三级流水准入模型 + 设计 §1.3 端口位集合）；依据 inferred，无独立 ExceptionInfoGen 行为合同。
  completion: 每个注入样本在 T3 上升沿后检查 io_exceptionInfo_vaddr/gpaddr/isForVSnonLeafPTE；被拒绝样本在后续有限窗口确认无输出变化；所有注入样本按端口与拍号结清，无额外输出变化。
  status: active
- id: S-ADMIT-PAYLOAD
  requirement: EI-IN-ADMIT
  stimulus: 请求生产者在单一路端口驱动 io_req_i_valid=1、exceptionVec 非零及可区分的 vaddr/gpaddr/isForVSnonLeafPTE/vaNeedExt/isHyper；CSR 生产者固定
    io_fromCsr_* 到已知合法模式；前态无候选；在 clock 上升沿采样，并保持输入一拍的合法电平。
  expected: 候选经 s1、s2、currentExcp 三级寄存器后，在输入采样沿 T1 后的 T3 上升沿后于输出可见；vaddr/gpaddr/isForVSnonLeafPTE 与候选字段逐项一致；vaNeedExt=1 时按已知
    CSR 模式扩展 vaddr；输出无 valid/ready 握手，不等待背压。
  oracle: ORA-ADMIT + ORA-VA（独立流水与地址扩展公式）；依据 inferred，CSR 模式合同待确认。
  completion: 在 T1/T2/T3 沿后采样三个导出端口，确认输出在 T3 沿后更新且不早于 T2；逐字段比较选中 payload，未选中端口 payload 不改变结果；每个端口类样本均完成比较并在窗口内确认无额外变化。
  status: active
- id: S-ADMIT-CONCURRENT
  requirement: EI-IN-ADMIT
  stimulus: 请求生产者同拍在多个 io_req_i 端口驱动有效候选与可区分 payload，混入若干 valid=0 或 exceptionVec 全 0 端口；前态为空、无重定向；所有端口在同一个 clock 上升沿采样。
  expected: 同拍所有有效候选都进入流水且不丢失不重复；仅最老候选的 payload 在 T3 上升沿后成为输出；无效或全 0 端口不参与；各候选按相同固定 3 拍延迟结清。
  oracle: ORA-ADMIT + ORA-OLDEST（独立并发准入与最老选择模型）；依据 inferred，上游同拍多异常合法域待确认。
  completion: T3 沿后检查输出为最老候选 payload，并在后续有限窗口确认无额外输出变化；所有并发候选按端口身份结清；上游同拍多异常合法域缺 producer 合同的项保持 gap。
  status: active
- id: S-FLUSH-RELATION
  requirement: EI-FLUSH
  stimulus: 重定向生产者驱动 io_redirect_valid 与 io_redirect_bits_level/robIdx_flag/robIdx_value/robIdx_isFormer，请求生产者驱动 io_req_i_valid/robIdx；覆盖
    valid=0 对照、level=0/1、同槽同 isFormer、同槽 isFormer 0→1 与 1→0、flag/value 年龄更老/更新关系。
  expected: io_redirect_valid=0 时不过滤；valid=1 时按独立 needFlush 关系过滤候选：level=1 且同槽同 isFormer 命中，level=0 同槽同 isFormer 不命中，同槽 isFormer
    0→1 命中，年龄晚于 redirect 的候选命中；未命中候选保持并继续流水；被过滤候选不得改变后续输出。
  oracle: ORA-FLUSH（独立 needFlush 模型，按 RobPtr 同槽/循环年龄/isFormer 语义）；依据 inferred/open，独立 RobPtr 合同缺失。
  completion: 每个关系样本在采样沿及后续流水窗口检查输出是否保持或按预期更新；所有候选按拍号与端口结清；未命中不得被误过滤，命中不得成为后续选中结果；公式级合同缺口保留 gap。
  status: active
- id: S-FLUSH-STAGES
  requirement: EI-FLUSH
  stimulus: 重定向生产者在候选位于 s0 输入同拍、s1 寄存拍、s2 寄存拍和 currentExcp 已装载后的不同拍分别驱动 io_redirect_valid=1；每拍使用当前拍 io_redirect；同时构造同拍有/无新
    outValid 候选；前态由请求生产者预先注入候选建立。
  expected: 各流水级分别按当前拍 io_redirect 过滤：s0 命中候选不进入 s1，s1 命中不参与组选，s2 命中不参与组间选；current 命中且同拍 outValid=0 时 currentExcp 保持并清 currentValid，同拍
    outValid=1 时新候选按最老规则更新或保持；被 flush 候选不得在后续成为输出。
  oracle: ORA-FLUSH + ORA-HIST（独立四级过滤与历史状态模型）；依据 inferred，同拍冲突优先级与 currentValid 观察合同缺失。
  completion: 对每个位置与有/无 outValid 组合，在对应拍及后续 3 拍窗口核对输出保持或更新；所有被 flush 候选确认无副作用；currentValid 清除本身与同拍冲突优先级缺独立判据的项保持 gap。
  status: active
- id: S-FLUSH-WRAP
  requirement: EI-FLUSH
  stimulus: 重定向与请求生产者在 robIdx flag/value 边界驱动成对样本：同 flag 下 value 0/255、flag 翻转且 value 0/1/254/255、相同 flag/value 不同 isFormer；同拍使用当前
    redirect，候选位于不同流水级。
  expected: 边界关系的过滤结果与独立循环 ROB 年龄模型一致；flag 回绕与 isFormer 规则能区分朴素无符号比较；未命中边界候选保持，命中边界候选被过滤；同拍 redirect 组合改变选择结果。
  oracle: ORA-FLUSH（循环 RobPtr 年龄与 isFormer 模型）；依据 inferred/open，独立 RobPtr 合同缺失。
  completion: 每个边界对在对应级与后续窗口检查过滤/保持结果，并与朴素比较反例对照确认样本有区分力；独立协议与公式合同缺失项保持 gap。
  status: active
- id: S-SEL-GROUP
  requirement: EI-SEL-OLDEST
  stimulus: 请求生产者同拍在组 0 的 io_req_0..3 或组 1 的 io_req_4..7 驱动多个有效候选、无效候选和 exceptionVec 全 0 候选，robIdx 取可区分的年龄组合，payload 字段取不同值；前态无候选，在
    clock 上升沿采样。
  expected: 每组四路内按循环 ROB 年龄与同槽 isFormer 规则选出最老有效候选，其 vaddr/gpaddr/isForVSnonLeafPTE 整包在 T3 上升沿后出现在输出；无效、全 0 与未选中候选不影响结果。
  oracle: ORA-OLDEST（独立组内最老选择模型）；依据 inferred，独立 RobPtr 排序合同缺失。
  completion: 每个组选样本在 T3 沿后比较输出 payload 与组内胜者；所有未选中候选确认无副作用；组 0 与组 1 分别结清并在窗口内确认无额外输出变化。
  status: active
- id: S-SEL-CROSS
  requirement: EI-SEL-OLDEST
  stimulus: 请求生产者同拍在组 0 与组 1 各驱动至少一个有效候选，并覆盖仅一组有效、另一组空的情况；各候选 robIdx 与 payload 取可区分值；前态无候选，在 clock 上升沿采样。
  expected: s2 在两组胜者间选出更老者并把其全部 payload 传到输出；仅一组有效时选择该组胜者，空组不贡献候选；输出字段来自同一候选不混合，并在 T3 沿后可见。
  oracle: ORA-OLDEST（独立两级最老选择模型）；依据 inferred。
  completion: 跨组两个方向与单组样本均在 T3 沿后完成 payload 比较；空组与未选中候选确认无副作用；窗口内无额外输出变化。
  status: active
- id: S-SEL-AGE-BOUNDARY
  requirement: EI-SEL-OLDEST
  stimulus: 请求生产者在同组与跨组驱动成对候选：同 flag 下 value 0 与 255、flag 不同且 value 254 与 1、相同 flag/value 不同 isFormer、同槽相同 flag/value 不同端口顺序；payload
    取可区分值，在 clock 上升沿采样。
  expected: 胜者与独立循环 ROB 年龄及 isFormer 模型一致；这些边界样本在朴素无符号比较算法下会给出相反胜者，用于证明样本具有区分力；选中 payload 在 T3 沿后完整出现。
  oracle: ORA-OLDEST（循环年龄与 isFormer 模型）+ 朴素比较反例对照；依据 inferred/open。
  completion: 每个边界对的胜者 payload 在 T3 沿后完成比较，并记录朴素算法对照差异；独立 RobPtr 排序合同缺失项保持 gap。
  status: active
- id: S-TIE-SAME-GROUP
  requirement: EI-SEL-TIE
  stimulus: 请求生产者同拍在同组两个端口驱动 robIdx_flag/value/isFormer 完全相同而 vaddr/gpaddr/isForVSnonLeafPTE 可区分的候选；前态无候选，不驱动不存在的 uopIdx，在
    clock 上升沿采样；重复相同样本。
  expected: 输出三个字段完整来自同一个被选候选且不混合，重复样本选择结果稳定；并列时选择哪个端口的顺序不作正确性判定，仅记录当前生成 RTL 的可观察行为。
  oracle: ORA-TIE（payload 完整性与重复一致性不变量）；并列顺序无独立合同，依据 open。
  completion: 每个并列样本在 T3 沿后检查输出等于两候选之一的完整 payload 且重复一致；并列胜者顺序与 uopIdx 观察缺口保留 gap。
  status: active
- id: S-TIE-CROSS-GROUP
  requirement: EI-SEL-TIE
  stimulus: 请求生产者同拍在组 0 与组 1 各驱动一个 robIdx_flag/value/isFormer 完全相同而 payload 可区分的候选；前态无候选，在 clock 上升沿采样；重复相同样本。
  expected: 输出三个字段完整来自同一被选候选且不混合，重复样本稳定；跨组并列的组优先级与 uopIdx 顺序不作正确性判定，仅记录可观察行为。
  oracle: ORA-TIE（payload 完整性不变量）；跨组 tie-break 与 uopIdx 合同缺失，依据 open。
  completion: 每个跨组并列样本在 T3 沿后检查 payload 完整性与重复稳定性；组优先级与 uopIdx 缺口保留 gap。
  status: active
- id: S-HIST-REPLACE-HOLD
  requirement: EI-HIST-UPDATE
  stimulus: 请求生产者按拍序列驱动：空拍、首个有效候选、currentValid=1 后到达更老候选、到达较新候选、到达相同 robIdx 与 isFormer 的候选；每个候选 payload 可区分；在每拍 clock 上升沿采样并保持合法电平。
  expected: currentValid=0 时首个 outValid=1 候选装载 currentExcp 并置 currentValid=1；currentValid=1 时只有 outValid=1 且新候选严格更老才替换，较新或相同身份候选保持；空拍保持；替换后
    vaddr/gpaddr/isForVSnonLeafPTE/vaNeedExt/isHyper 全取新候选并在更新沿后可见。
  oracle: ORA-HIST（独立异常历史状态机模型）；依据 inferred，替换/保持优先级合同缺失。
  completion: 在每次上升沿后检查输出替换或保持，确认无额外输出变化；历史链每个事件按拍号结清；currentValid 内部状态与同身份优先级未确认项保留 gap。
  status: active
- id: S-HIST-CLEAR-LOAD
  requirement: EI-HIST-UPDATE
  stimulus: 请求生产者先装载已知候选建立 currentExcp，再由重定向生产者命中 current 且同拍不驱动新有效候选，随后保持若干空拍；前态由序列建立，在 clock 上升沿采样。
  expected: current 命中 redirect 且 outValid=0 时 currentExcp 保持且 currentValid 清空；清空后即使 outValid=0，后续上升沿仍把 s2 选择输出装载进 currentExcp，输出按可预测的
    s2 历史改变；该装载语义在独立合同确认前只按模型记录。
  oracle: ORA-HIST + ORA-FLUSH（含 s2 历史流水模型）；依据 inferred/open，无 outValid 装载语义待确认。
  completion: 在清空沿与后续空拍检查输出保持或按 s2 历史装载；currentValid 状态只能间接观察；内部有效位与无 outValid 装载合同缺失项保留 gap。
  status: active
- id: S-HIST-REDIRECT-CONFLICT
  requirement: EI-HIST-UPDATE
  stimulus: 请求生产者建立 currentValid=1 历史，重定向生产者同拍命中 currentExcp；分别构造同拍无新有效候选、有新候选且新候选更老、有新候选且较新三种情况；在 clock 上升沿同时生效。
  expected: 命中 current 且同拍 outValid=0 时输出保持并清 currentValid；命中 current 但同拍 outValid=1 时 currentValid 不清，新候选按最老规则决定替换或保持；被过滤候选不得成为选中结果。
  oracle: ORA-HIST + ORA-FLUSH；依据 inferred，同拍冲突优先级合同缺失。
  completion: 每种冲突组合在冲突沿及后续 2 拍检查输出保持或更新；同拍优先级与 currentValid 观察缺口保留 gap。
  status: active
- id: S-RESET-PULSE
  requirement: EI-RESET
  stimulus: 系统驱动 reset 高有效脉冲并覆盖已知历史状态，覆盖跨时钟沿保持与短脉冲；释放后先保持若干空拍再注入首个合法请求候选；请求生产者按合法电平驱动 io_req_i_*。
  expected: reset 异步只清 currentValid；currentExcp/s1/s2 无复位分支，复位期间与释放后首个合法候选前的输出取决于未初始化或保持寄存器，不设虚假固定期望；首个合法候选后按 3 拍流水装载并由输出观察。
  oracle: ORA-RESET（异步只清 currentValid 的结构事实）+ ORA-ADMIT/ORA-HIST；依据 open，复位后输出与初始化宏合同缺失。
  completion: 复位期间与释放后首个合法候选前只记录输出与构建宏，不判虚假期望；首个候选后在 T3 沿后按准入与历史模型检查；复位取消边界与未初始化期望保持 gap。
  status: active
- id: S-RESET-ASYNC
  requirement: EI-RESET
  stimulus: 请求生产者先装载旧 currentExcp，系统在两个 clock 上升沿之间异步断言并释放 reset，随后注入 robIdx 更晚的新候选；另设不复位对照序列注入同样更晚候选；输入均在后续上升沿采样。
  expected: 异步 reset 在无时钟沿期间清 currentValid，使后续更晚候选可覆盖旧 currentExcp 并出现在输出；不复位对照中更晚候选保持旧 currentExcp 不替换；两种结果可区分异步复位效果。
  oracle: ORA-RESET + ORA-HIST（异步清有效位与首候选装载模型）；依据 inferred/open，复位合同与构建宏配置缺失。
  completion: 在首个候选后 T3 沿检查输出与对照序列比较；异步生效沿不可从端口直接观察的项保留 gap；复位与初始化宏配置缺口保持。
  status: active
- id: S-VA-MODE-SWEEP
  requirement: EI-VA-EXT
  stimulus: 请求生产者先装载固定 vaddr 与 vaNeedExt 的候选；CSR 生产者驱动 io_fromCsr_satp_mode/vsatp_mode/hgatp_mode 合法编码 0/8/9、priv_virt、priv_dmode
    与 isHyper，覆盖非虚拟 dmode==3 Bare、非虚拟 satp 0/8/9、虚拟 vsatp 8/9、虚拟 vsatp=0 时 hgatp 0/8/9 以及 vaNeedExt=0 直通；组合稳定后不等待时钟读取。
  expected: vaNeedExt=0 时 vaddr 原样 64 位直通；vaNeedExt=1 时按 isVirt=(priv_virt|isHyper) 与模式选择 Bare 零扩展 vaddr[47:0]、Sv39 符号扩展 vaddr[38:0]、Sv48
    符号扩展 vaddr[47:0]、Sv39x4 零扩展 vaddr[40:0]、Sv48x4 零扩展 vaddr[49:0]；模式选择互斥；CSR 或 currentExcp 变化同拍组合改变 vaddr。
  oracle: ORA-VA（独立地址扩展公式与模式选择表）；依据 inferred/open，独立架构/CSR 合同缺失。
  completion: 每个合法模式与路径样本在组合稳定后比较 io_exceptionInfo_vaddr[63:0] 全 64 位；同时确认 gpaddr/isForVSnonLeafPTE 不随 CSR 变化；非法模式项保持 gap。
  status: active
- id: S-VA-BOUNDARY
  requirement: EI-VA-EXT
  stimulus: 请求生产者装载 vaddr 含 bit38/40/47/49/63 边界及高位非零的候选；CSR 固定在各对应合法模式（Bare/Sv39/Sv48/Sv39x4/Sv48x4）；组合稳定后读取，不等待时钟。
  expected: 各模式在对应截断宽度边界正确保留/扩展：Bare 保留低 48 位零扩展，Sv39 保留低 39 位并符号扩展，Sv48 保留低 48 位并符号扩展，Sv39x4 保留低 41 位零扩展，Sv48x4 保留低 50 位零扩展；符号位
    0 与 1 两种取值的高位填充方向正确；直通模式保留全部 64 位。
  oracle: ORA-VA（独立地址扩展公式）；依据 inferred/open。
  completion: 每个模式与每个边界样本完整比较 64 位输出，覆盖符号位 0/1 与高位非零；不把零扩展与符号扩展混淆；独立合同缺口保留 gap。
  status: active
- id: S-VA-INVALID-CSR
  requirement: EI-VA-EXT
  stimulus: CSR 生产者驱动 satp/vsatp/hgatp 在 0/8/9 之外的非法编码，与合法 priv_virt/priv_dmode/isHyper 组合；currentExcp 固定；组合稳定后读取，不等待时钟。
  expected: 非法模式编码的期望语义未确认，不判定 vaddr 正确性；只要求 gpaddr/isForVSnonLeafPTE 仍直通稳定且相同输入下 vaddr 观察值可重复记录。
  oracle: ORA-PASS 隔离不变量 + 无非法编码独立合同；依据 open。
  completion: 记录非法编码组合下的 vaddr 观察值与直通稳定性；非法模式语义与优先级保持 gap，不把 RTL 输出 0 当作已确认 oracle。
  status: active
- id: S-OUT-PASS-THRU
  requirement: EI-OUT-PASS
  stimulus: 请求生产者选中 gpaddr[63:0] 与 isForVSnonLeafPTE 取可区分值的候选；current 保持期间 CSR 生产者扫描 io_fromCsr_*，并推进若干空拍；随后请求生产者注入另一个 gpaddr/isForVSnonLeafPTE
    不同的候选替换 currentExcp；在 clock 上升沿采样。
  expected: io_exceptionInfo_gpaddr 与 isForVSnonLeafPTE 直接等于 currentExcp 对应字段；CSR 扫描和空拍不改变它们；仅当 currentExcp 被替换后在更新沿后同拍可见新值；输出无
    valid/ready 握手。
  oracle: ORA-PASS（直通与隔离不变量）；依据 inferred，消费者协议缺失。
  completion: 在 CSR 扫描、空拍和替换沿后分别检查 gpaddr/isForVSnonLeafPTE；替换前后逐字段比较并确认无额外变化；无握手与 vstart/vl 缺口保留 gap。
  status: active
- id: S-OUT-CSR-ISOLATION
  requirement: EI-OUT-PASS
  stimulus: 请求生产者不注入新候选、保持 currentExcp 固定；CSR 生产者在多个合法模式与 priv_virt/priv_dmode/isHyper 组合间扫描；组合稳定后读取输出。
  expected: io_exceptionInfo_vaddr 可随 CSR 组合变化，而 io_exceptionInfo_gpaddr 与 isForVSnonLeafPTE 保持 currentExcp 原值不变；两字段与 vaddr
    路径相互隔离。
  oracle: ORA-PASS + ORA-VA（独立隔离与扩展模型）；依据 inferred。
  completion: 每个 CSR 扫描点同时比较 vaddr 响应与 gpaddr/isForVSnonLeafPTE 保持不变；确认无跨字段耦合；协议缺口保留 gap。
  status: active
- id: S-OBS-MISSING-FIELDS
  requirement: EI-OBS-VALID
  stimulus: 请求生产者构造成对输入样本：robIdx/vaddr/gpaddr/isForVSnonLeafPTE/vaNeedExt/isHyper 相同，仅可驱动 exceptionVec 原因位不同但仍为有异常；同时对照源码类型与生成顶层端口逐字段引用；在
    clock 上升沿采样并在 T3 沿后观察。
  expected: 生成 SV 只导出 io_exceptionInfo_vaddr/gpaddr/isForVSnonLeafPTE；仅隐藏原因位不同的成对样本在三个导出端口产生相同可观察结果；valid/vstart/vl/robIdx/uopIdx/exceptionVec/vaNeedExt/isHyper
    无端口可观察，不得用零值填充冒充。
  oracle: ORA-OBS（端口清单与源码三向核对）+ 可观察字段历史不变量；缺失字段依据 open。
  completion: 成对样本在 T3 沿后比较三个导出端口相同且等于可观察字段预期；逐项记录缺失字段的消费者影响、关闭条件与承接方；全部缺失字段项保持 gap。
  status: active
- id: S-OBS-PORT-MAP
  requirement: EI-OBS-PORT
  stimulus: 请求生产者按实际端口逐路驱动导出 exceptionVec 位与可驱动 payload；覆盖 req_0/1/2/6、req_3/4、req_5、req_7 四类端口域；未导出位与常量连接字段只记录结构事实不伪造驱动；在
    clock 上升沿采样。
  expected: 每端口可驱动 exceptionVec 位集合与实际端口声明一致，单比特驱动可按 OR 接收；未导出位在模块内为常量 0，不能独立驱动；常量连接字段不能独立改变；裁剪与常量是否有意配置未确认。
  oracle: ORA-PORT（逐端口位集合与常量连接表）；依据 inferred/open，配置基线缺失。
  completion: 逐端口位集合与常量清单对账并检查可观察准入影响；未导出位与常量连接意图保持 gap，不计为已覆盖。
  status: active
- id: S-OBS-CONST-OBSERVABLE
  requirement: EI-OBS-PORT
  stimulus: 请求生产者分别选中 req_5、req_6、req_7 的候选，驱动可区分 vaddr 及可驱动字段，使常量连接字段的后果可在输出观察；前态无候选，在 clock 上升沿采样。
  expected: req_5 选中时 gpaddr 输出为 0、isForVSnonLeafPTE 为 0、vaNeedExt 常量 1 的扩展效果生效；req_6 选中时 vaNeedExt 常量 1 的扩展效果生效；req_7 选中时
    vaNeedExt 常量 0 的直通效果与 isHyper 常量 0 生效；结果与端口清单一致。
  oracle: ORA-PORT + ORA-VA（端口常量表与扩展模型）；依据 inferred/open。
  completion: 分别选中三个端口候选并在 T3 沿后检查三个导出端口；确认常量字段后果与清单一致；常量不可独立驱动与裁剪意图缺口保留 gap。
  status: active
- id: S-IN-ADMIT-OPEN
  requirement: EI-IN-ADMIT
  stimulus: '上游 producer 同拍多异常产生的合法域与互斥条件成对样本；当前只按端口可独立驱动的压力域构造。 关联矩阵缺口: M-ADMIT-CONCURRENT-UNCONFIRMED。'
  expected: 待独立 producer 合同确认同拍多异常可达组合后定义；当前不判定整机可达性。
  oracle: ORA-ADMIT/ORA-OLDEST；依据 inferred/open，缺上游 producer 合同。
  completion: 取得独立 producer 合同后补可达性对照并复验；当前保持 gap，不声称已验证整机可达。
  status: deferred
  reason: 缺少上游 producer 同拍多异常合法域/互斥合同（M-ADMIT-CONCURRENT-UNCONFIRMED）；由顶层集成/上游 producer 负责人承接，提供合法域后补场景并复验。
- id: S-FLUSH-OPEN
  requirement: EI-FLUSH
  stimulus: 'RobPtr.needFlush/redirect 协议独立合同与同拍冲突优先级样本，以及 currentValid 导出的直接观察；当前仅有 RTL 推断公式。 关联矩阵缺口: M-FLUSH-FORMULA-OPEN,
    M-FLUSH-CURRENT-VALID-OBS, M-FLUSH-CONFLICT-OPEN, M-FLUSH-WRAP-PROTOCOL-OPEN。'
  expected: 待独立 RobPtr.needFlush、redirect 协议、同拍优先级与消费者有效合同确认；currentValid 清除不可从现有端口直接观察。
  oracle: ORA-FLUSH/ORA-HIST；依据 inferred/open，缺独立 RobPtr/redirect/消费者合同。
  completion: 取得独立合同并导出/确认 currentValid 后，补公式级、同拍冲突与协议序列对照并复验；当前保持 gap。
  status: deferred
  reason: 缺独立 RobPtr.needFlush/redirect 协议与同拍冲突优先级合同，且 currentValid 未导出（M-FLUSH-FORMULA-OPEN、M-FLUSH-WRAP-PROTOCOL-OPEN、M-FLUSH-CONFLICT-OPEN、M-FLUSH-CURRENT-VALID-OBS）；由
    RobPtr/redirect 负责人与消费者合同承接，确认后补定向对照与观察。
- id: S-SEL-OLDEST-OPEN
  requirement: EI-SEL-OLDEST
  stimulus: 'RobPtr 循环年龄与 isFormer 排序的独立合同对照；当前排序模型仅来自 RTL/Scala 推断。 关联矩阵缺口: M-SEL-AGE-ORACLE-OPEN。'
  expected: 待独立 RobPtr 年龄/isFormer 合同确认后重审边界期望；当前推断模型行为不作为已确认 oracle。
  oracle: ORA-OLDEST；依据 inferred/open，缺独立 RobPtr 排序合同。
  completion: 取得 RobPtr 排序合同后重审边界样本并复验；当前保持 gap。
  status: deferred
  reason: 缺独立 RobPtr 循环年龄/isFormer 排序合同（M-SEL-AGE-ORACLE-OPEN）；由 RobPtr 负责人承接，确认后重审边界期望并复验。
- id: S-SEL-TIE-OPEN
  requirement: EI-SEL-TIE
  stimulus: '同组与跨组 robIdx(flag/value/isFormer) 完全相同时的并列样本及 uopIdx 输入/输出端口核对；当前生成顶层无 uopIdx 端口且 s2 输入恒 0。 关联矩阵缺口: M-TIE-GROUP-ORDER-OPEN,
    M-TIE-CROSS-ORDER-OPEN, M-TIE-UOPIDX-OPEN。'
  expected: 待独立 tie-break 顺序与 uopIdx 裁剪语义合同确认；当前仅记录推断的端口/组优先行为，不作正确性判定。
  oracle: ORA-TIE 仅覆盖 payload 完整性与重复稳定；并列顺序与 uopIdx 依据 open。
  completion: 取得独立 tie-break 与生成配置基线后确认并列顺序及 uopIdx 语义；必要时导出/接入 uopIdx 再验证；当前保持 gap。
  status: deferred
  reason: 缺独立 tie-break 顺序合同、uopIdx 裁剪基线与端口观察（M-TIE-GROUP-ORDER-OPEN、M-TIE-CROSS-ORDER-OPEN、M-TIE-UOPIDX-OPEN）；由设计负责人/生成配置维护方与上游
    ROB 合同承接。
- id: S-HIST-UPDATE-OPEN
  requirement: EI-HIST-UPDATE
  stimulus: 'currentValid 导出观察与无 outValid 装载语义、redirect 命中+outValid 同拍冲突优先级的独立合同样本。 关联矩阵缺口: M-HIST-CLEAR-STATUS-OBS, M-HIST-NOOUT-LOAD-OPEN,
    M-HIST-CONFLICT-OPEN。'
  expected: 待独立历史更新优先级与消费者有效采样协议确认；currentValid 内部状态与无 outValid 装载语义未确认。
  oracle: ORA-HIST/ORA-FLUSH；依据 inferred/open，缺消费者协议与冲突优先级合同。
  completion: 取得消费者/优先级合同并确认 currentValid 观察路径后补对照与复验；当前保持 gap。
  status: deferred
  reason: 缺 currentValid 导出端口、无 outValid 装载语义与同拍冲突优先级合同（M-HIST-CLEAR-STATUS-OBS、M-HIST-NOOUT-LOAD-OPEN、M-HIST-CONFLICT-OPEN）；由消费者/设计负责人承接。
- id: S-RESET-OPEN
  requirement: EI-RESET
  stimulus: '复位期间与释放后首个合法候选前的未初始化输出、异步生效沿与在途取消边界观察，以及原生构建初始化宏配置记录。 关联矩阵缺口: M-RESET-CURRENT-VALID-OBS, M-RESET-UNINIT-OUTPUT,
    M-RESET-CANCEL-BOUNDARY, M-RESET-ASYNC-OBS, M-RESET-MACRO-CONF。'
  expected: 待上层复位/启动合同与构建宏配置确认；当前不设虚假固定期望，只记录输出与结构事实。
  oracle: ORA-RESET 仅记录异步只清 currentValid 的结构事实；复位后输出与取消边界依据 open。
  completion: 取得复位/启动合同与构建宏配置，并在两种初始化宏构建下记录复位断言/保持/释放后空拍；确认后补独立期望；当前保持 gap。
  status: deferred
  reason: 缺上层复位/启动与合法采样合同、currentValid 导出/内部诊断确认及原生构建初始化宏配置（M-RESET-CURRENT-VALID-OBS、M-RESET-UNINIT-OUTPUT、M-RESET-CANCEL-BOUNDARY、M-RESET-ASYNC-OBS、M-RESET-MACRO-CONF）；由系统复位/启动负责人与构建配置维护方承接。
- id: S-VA-EXT-OPEN
  requirement: EI-VA-EXT
  stimulus: '独立架构/CSR 模式编码合同与非法模式（0/8/9 之外）语义/优先级样本；当前模式与扩展公式仅来自 RTL/Scala 推断。 关联矩阵缺口: M-VA-ORACLE-OPEN, M-VA-INVALID-MODE,
    M-VA-INVALID-COMBINATION。'
  expected: 待架构/CSR 合同确认合法编码、非法编码语义与优先级；当前不把 RTL 输出 0 当已确认 oracle。
  oracle: ORA-VA 公式为 inferred；非法模式依据 open。
  completion: 取得架构/CSR 合同后重审模式与非法编码期望，将观察值升级为独立断言并复验；当前保持 gap。
  status: deferred
  reason: 缺架构/CSR 模式编码、非法编码语义与优先级合同（M-VA-ORACLE-OPEN、M-VA-INVALID-MODE、M-VA-INVALID-COMBINATION）；由架构/CSR 负责人承接。
- id: S-OUT-PASS-OPEN
  requirement: EI-OUT-PASS
  stimulus: '输出样本有效采样协议与 vstart/vl 交付需求的独立消费者合同核对；当前输出无 valid/ready，生成 SV 无 vstart/vl 端口。 关联矩阵缺口: M-OUT-NO-HANDSHAKE, M-OUT-VSTART-VL。'
  expected: 待消费者有效采样协议与 vstart/vl 是否需要交付的独立合同确认；当前无法从端口判定样本有效或验证缺失字段。
  oracle: ORA-PASS 仅覆盖已导出直通字段；有效性协议与缺失字段依据 open。
  completion: 取得消费者合同与裁剪意图后确认是否导出 valid/vstart/vl 或明确上层承接；当前保持 gap。
  status: deferred
  reason: 缺消费者有效采样协议与 vstart/vl 交付合同/生成裁剪意图（M-OUT-NO-HANDSHAKE、M-OUT-VSTART-VL）；由顶层集成/消费者协议负责人承接。
- id: S-OBS-VALID-OPEN
  requirement: EI-OBS-VALID
  stimulus: '源码类型、生成顶层端口与逐字段引用三向核对；仅改变隐藏字段或有效状态的成对输入样本检查端口可区分性。 关联矩阵缺口: M-OBS-VALID-MISSING, M-OBS-VSTART-VL-MISSING, M-OBS-IDENTITY-MISSING,
    M-OBS-INDISTINGUISHABLE。'
  expected: 实际可观察仅为三个导出端口；缺失字段（valid/currentValid/vstart/vl/robIdx/uopIdx/exceptionVec/vaNeedExt/isHyper）无端口可观察，不得用零值填充冒充。
  oracle: ORA-OBS 端口清单三向核对；缺失字段依据 open。
  completion: 逐项记录缺失字段的消费者影响、关闭条件与承接方；取得导出或消费者合同后补端口级证据；当前保持 gap。
  status: deferred
  reason: 隐藏字段无导出端口且缺生成裁剪意图/消费者合同（M-OBS-VALID-MISSING、M-OBS-VSTART-VL-MISSING、M-OBS-IDENTITY-MISSING、M-OBS-INDISTINGUISHABLE）；由顶层集成/生成配置与消费者负责人承接。
- id: S-OBS-PORT-OPEN
  requirement: EI-OBS-PORT
  stimulus: '逐端口导出 exceptionVec 位集合与常量连接结构事实核对；未导出位与常量字段不伪造独立驱动。 关联矩阵缺口: M-PORT-CROP-OPEN, M-PORT-NO-UOPIDX。'
  expected: 逐端口可驱动位集合与常量清单与实际端口一致；裁剪/常量连接是否有意配置与 uopIdx/vstart/vl 缺失意图待确认。
  oracle: ORA-PORT 端口清单；裁剪/常量意图依据 open。
  completion: 取得生成配置/基线或 producer 连接资料确认裁剪位与常量连接语义；如确认缺陷则归档并同步合法域与覆盖；当前保持 gap。
  status: deferred
  reason: 缺生成配置/基线或 producer 连接资料确认 exceptionVec 裁剪与常量连接意图，且所有端口无 uopIdx/vstart/vl（M-PORT-CROP-OPEN、M-PORT-NO-UOPIDX）；由生成配置维护方与上游
    producer 承接。
behavior_matrix:
- id: M-ADMIT-VALID-ACCEPT
  scenario: S-ADMIT-PORT-BASICS
  checkpoint: CK-ADMIT
  outcome: valid=1 且导出 exceptionVec 位按位 OR 为 1 的端口候选被接收进入 s1 流水
  status: planned
- id: M-ADMIT-INVALID-REJECT
  scenario: S-ADMIT-PORT-BASICS
  checkpoint: CK-ADMIT
  outcome: valid=0 或 exceptionVec 全 0 的端口不产生候选且不改变输出
  status: planned
- id: M-ADMIT-OR-SINGLE-MULTI
  scenario: S-ADMIT-PORT-BASICS
  checkpoint: CK-ADMIT
  outcome: exceptionVec 任一位单 1 或多位组合均按 OR 判为有异常且只形成一个候选
  status: planned
- id: M-ADMIT-PORT-BITS-0126
  scenario: S-ADMIT-PORT-BASICS
  checkpoint: CK-ADMIT
  outcome: req_0/1/2/6 仅 {23,21,19,15,13,7,6,5,4,3} 可驱动并逐位参与 OR
  status: planned
- id: M-ADMIT-PORT-BITS-34
  scenario: S-ADMIT-PORT-BASICS
  checkpoint: CK-ADMIT
  outcome: req_3/4 仅 {23,19,15,7,6,3} 可驱动，未导出位常量 0 不构成异常
  status: planned
- id: M-ADMIT-PORT-BITS-5
  scenario: S-ADMIT-PORT-BASICS
  checkpoint: CK-ADMIT
  outcome: req_5 仅 {19,7} 可驱动且 vaNeedExt 常量 1 生效
  status: planned
- id: M-ADMIT-PORT-BITS-7
  scenario: S-ADMIT-PORT-BASICS
  checkpoint: CK-ADMIT
  outcome: req_7 仅实际导出位可驱动且 vaNeedExt/isHyper 常量 0 生效
  status: planned
- id: M-ADMIT-PAYLOAD-PASS
  scenario: S-ADMIT-PAYLOAD
  checkpoint: CK-ADMIT
  outcome: 选中候选的 vaddr/gpaddr/isForVSnonLeafPTE 整包随三级流水传到输出且逐字段一致
  status: planned
- id: M-ADMIT-PAYLOAD-EXT
  scenario: S-ADMIT-PAYLOAD
  checkpoint: CK-ADMIT
  outcome: vaNeedExt=1 的选中候选在已知 CSR 模式下按扩展规则输出 vaddr
  status: planned
- id: M-ADMIT-LATENCY-FIXED
  scenario: S-ADMIT-PAYLOAD
  checkpoint: CK-ADMIT
  outcome: 输入在上升沿 T1 采样后固定经 s1/s2/currentExcp 三级寄存器，在 T3 上升沿后输出可见，无握手/背压
  status: planned
- id: M-ADMIT-NO-SIDE-EFFECT
  scenario: S-ADMIT-PAYLOAD
  checkpoint: CK-ADMIT
  outcome: 未选中或无效端口 payload 不改变输出字段
  status: planned
- id: M-ADMIT-CONCURRENT-ADMIT
  scenario: S-ADMIT-CONCURRENT
  checkpoint: CK-ADMIT
  outcome: 同拍多路有效候选全部进入流水，不丢失不重复
  status: planned
- id: M-ADMIT-CONCURRENT-ONLY-OLDEST
  scenario: S-ADMIT-CONCURRENT
  checkpoint: CK-ADMIT
  outcome: 同拍多路候选中仅最老者的 payload 成为输出，其余无副作用
  status: planned
- id: M-ADMIT-LATENCY-CONCURRENT
  scenario: S-ADMIT-CONCURRENT
  checkpoint: CK-ADMIT
  outcome: 多路并发下每个候选按同一固定 3 拍延迟结清
  status: planned
- id: M-ADMIT-CONCURRENT-UNCONFIRMED
  scenario: S-IN-ADMIT-OPEN
  checkpoint: CK-ADMIT
  outcome: 上游同拍多异常产生的合法域与互斥条件缺独立 producer 合同
  status: gap
  reason: 缺上游 producer 合同，当前只按端口可独立驱动的压力域构造，不能证明整机可达
- id: M-FLUSH-VALID-OFF
  scenario: S-FLUSH-RELATION
  checkpoint: CK-FLUSH
  outcome: io_redirect_valid=0 时所有候选与 current 状态不受过滤
  status: planned
- id: M-FLUSH-LEVEL-SAME-FORMER
  scenario: S-FLUSH-RELATION
  checkpoint: CK-FLUSH
  outcome: redirect level=1 且同槽同 isFormer 命中过滤；level=0 同槽同 isFormer 不命中
  status: planned
- id: M-FLUSH-AGE-RELATION
  scenario: S-FLUSH-RELATION
  checkpoint: CK-FLUSH
  outcome: 候选/current 与 redirect 的 flag/value 年龄关系按循环模型判定，晚于 redirect 的被过滤
  status: planned
- id: M-FLUSH-ISFORMER-TRANSITION
  scenario: S-FLUSH-RELATION
  checkpoint: CK-FLUSH
  outcome: 同槽 isFormer 0→1 命中过滤，1→0 不命中
  status: planned
- id: M-FLUSH-FORMULA-OPEN
  scenario: S-FLUSH-OPEN
  checkpoint: CK-FLUSH
  outcome: 独立 RobPtr.needFlush 接口合同未确认，公式级期望仅来自 RTL 推断
  status: gap
  reason: 缺 RobPtr.needFlush 与 redirect level/age/isFormer 的独立合同，确认后升级 oracle
- id: M-FLUSH-S0
  scenario: S-FLUSH-STAGES
  checkpoint: CK-FLUSH
  outcome: 采样沿同拍 redirect 命中时输入候选不进入 s1，后续输出不因该候选改变
  status: planned
- id: M-FLUSH-S1
  scenario: S-FLUSH-STAGES
  checkpoint: CK-FLUSH
  outcome: s1 组选拍 redirect 命中时该候选不参与组选
  status: planned
- id: M-FLUSH-S2
  scenario: S-FLUSH-STAGES
  checkpoint: CK-FLUSH
  outcome: s2 组间选拍 redirect 命中时该候选不参与组间选
  status: planned
- id: M-FLUSH-CURRENT-HOLD-NOOUT
  scenario: S-FLUSH-STAGES
  checkpoint: CK-FLUSH
  outcome: current 命中且同拍 outValid=0 时输出保持，currentValid 清除后果按模型间接观察
  status: planned
- id: M-FLUSH-CURRENT-WITH-OUT
  scenario: S-FLUSH-STAGES
  checkpoint: CK-FLUSH
  outcome: current 命中且同拍 outValid=1 时新候选按最老规则更新或保持输出
  status: planned
- id: M-FLUSH-CURRENT-VALID-OBS
  scenario: S-FLUSH-OPEN
  checkpoint: CK-FLUSH
  outcome: currentValid 清除本身未导出端口，无法直接观察
  status: gap
  reason: currentValid 未导出且缺消费者/复位合同，仅内部波形可诊断；关闭需导出 valid 或 owner 合同
- id: M-FLUSH-CONFLICT-OPEN
  scenario: S-FLUSH-OPEN
  checkpoint: CK-FLUSH
  outcome: redirect 命中、outValid 与 current 替换同拍冲突的独立优先级合同未确认
  status: gap
  reason: 缺同拍冲突优先级合同，当前只记录 RTL 推断行为
- id: M-FLUSH-WRAP-FLAG
  scenario: S-FLUSH-WRAP
  checkpoint: CK-FLUSH
  outcome: flag 翻转与 value 0/255 回绕组合下过滤结果与循环年龄模型一致，能区分朴素无符号比较
  status: planned
- id: M-FLUSH-WRAP-EQUAL
  scenario: S-FLUSH-WRAP
  checkpoint: CK-FLUSH
  outcome: 同 flag/value 不同 isFormer 的组合与 0→1/1→0 规则一致
  status: planned
- id: M-FLUSH-WRAP-PROTOCOL-OPEN
  scenario: S-FLUSH-OPEN
  checkpoint: CK-FLUSH
  outcome: redirect 与 req 同拍变化的上游合法协议序列缺独立合同
  status: gap
  reason: 缺 redirect producer 协议与合法时序合同
- id: M-SEL-GROUP0
  scenario: S-SEL-GROUP
  checkpoint: CK-SEL-OLDEST
  outcome: 组 0 req_0..3 内最老有效候选胜出并传其 payload
  status: planned
- id: M-SEL-GROUP1
  scenario: S-SEL-GROUP
  checkpoint: CK-SEL-OLDEST
  outcome: 组 1 req_4..7 内最老有效候选胜出并传其 payload
  status: planned
- id: M-SEL-INVALID-IGNORE
  scenario: S-SEL-GROUP
  checkpoint: CK-SEL-OLDEST
  outcome: 无效或 hasException=0 端口不参与组选且不影响胜者
  status: planned
- id: M-SEL-CROSS-G0WIN
  scenario: S-SEL-CROSS
  checkpoint: CK-SEL-OLDEST
  outcome: 两组均有候选且组 0 胜出者更老时最终输出组 0 payload
  status: planned
- id: M-SEL-CROSS-G1WIN
  scenario: S-SEL-CROSS
  checkpoint: CK-SEL-OLDEST
  outcome: 两组均有候选且组 1 胜出者更老时最终输出组 1 payload
  status: planned
- id: M-SEL-ONE-GROUP
  scenario: S-SEL-CROSS
  checkpoint: CK-SEL-OLDEST
  outcome: 仅一组有有效候选时输出该组胜者，空组不产生候选
  status: planned
- id: M-SEL-PAYLOAD-INTEGRITY
  scenario: S-SEL-CROSS
  checkpoint: CK-SEL-OLDEST
  outcome: 跨组选择后 vaddr/gpaddr/isForVSnonLeafPTE 来自同一候选不混合
  status: planned
- id: M-SEL-AGE-WRAP-VALUE
  scenario: S-SEL-AGE-BOUNDARY
  checkpoint: CK-SEL-OLDEST
  outcome: 同 flag 下 value 255 与 0 等回绕边界的年龄排序与循环模型一致
  status: planned
- id: M-SEL-AGE-FLAG-DIFF
  scenario: S-SEL-AGE-BOUNDARY
  checkpoint: CK-SEL-OLDEST
  outcome: flag 不同且 value 大小不同的年龄排序与循环模型一致
  status: planned
- id: M-SEL-AGE-ISFORMER
  scenario: S-SEL-AGE-BOUNDARY
  checkpoint: CK-SEL-OLDEST
  outcome: 同槽相同 flag/value 时 isFormer 决定胜者
  status: planned
- id: M-SEL-AGE-ORACLE-OPEN
  scenario: S-SEL-OLDEST-OPEN
  checkpoint: CK-SEL-OLDEST
  outcome: 独立 RobPtr 循环年龄/isFormer 排序合同未确认
  status: gap
  reason: 当前比较模型由 RTL/Scala 推断，缺独立 RobPtr 合同；确认后重审边界期望
- id: M-TIE-GROUP-PAYLOAD
  scenario: S-TIE-SAME-GROUP
  checkpoint: CK-SEL-TIE
  outcome: 同组并列时输出三个可观察字段完整来自同一被选候选且重复样本稳定
  status: planned
- id: M-TIE-GROUP-ORDER-OPEN
  scenario: S-SEL-TIE-OPEN
  checkpoint: CK-SEL-TIE
  outcome: 同组并列应选前项还是后编号端口的独立 tie-break 合同缺失
  status: gap
  reason: 仅记录 RTL 推断行为（后编号优先），无独立合同不得判正确性
- id: M-TIE-CROSS-PAYLOAD
  scenario: S-TIE-CROSS-GROUP
  checkpoint: CK-SEL-TIE
  outcome: 跨组并列时输出字段完整来自同一被选候选且重复样本稳定
  status: planned
- id: M-TIE-CROSS-ORDER-OPEN
  scenario: S-SEL-TIE-OPEN
  checkpoint: CK-SEL-TIE
  outcome: 跨组并列的组优先级无独立 tie-break 合同
  status: gap
  reason: 仅记录 RTL 推断行为（组 1 优先），需 owner 确认
- id: M-TIE-UOPIDX-OPEN
  scenario: S-SEL-TIE-OPEN
  checkpoint: CK-SEL-TIE
  outcome: uopIdx 输入不存在且 s2 输入恒 0，无法从端口区分同身份不同 uopIdx
  status: gap
  reason: 生成 SV 裁剪 uopIdx 与 vstart/vl，缺端口观察与独立裁剪基线
- id: M-HIST-FIRST-LOAD
  scenario: S-HIST-REPLACE-HOLD
  checkpoint: CK-HIST-UPDATE
  outcome: currentValid=0 时首个 outValid=1 候选装载 currentExcp 并置 currentValid=1，更新沿后输出可见
  status: planned
- id: M-HIST-REPLACE-OLDER
  scenario: S-HIST-REPLACE-HOLD
  checkpoint: CK-HIST-UPDATE
  outcome: currentValid=1 时到达更老候选替换 currentExcp，输出随更新沿改变
  status: planned
- id: M-HIST-HOLD-NEWER
  scenario: S-HIST-REPLACE-HOLD
  checkpoint: CK-HIST-UPDATE
  outcome: currentValid=1 时到达较新或相同身份候选不替换，输出保持
  status: planned
- id: M-HIST-IDLE-HOLD
  scenario: S-HIST-REPLACE-HOLD
  checkpoint: CK-HIST-UPDATE
  outcome: currentValid=1 且 outValid=0 时 currentExcp 与输出保持
  status: planned
- id: M-HIST-REPLACE-PAYLOAD
  scenario: S-HIST-REPLACE-HOLD
  checkpoint: CK-HIST-UPDATE
  outcome: 替换后 vaddr/gpaddr/isForVSnonLeafPTE/vaNeedExt/isHyper 全部取新候选
  status: planned
- id: M-HIST-CLEAR-THEN-NOOUT-LOAD
  scenario: S-HIST-CLEAR-LOAD
  checkpoint: CK-HIST-UPDATE
  outcome: currentValid 清空后即使 outValid=0，上升沿也把 s2 选择输出装载进 currentExcp，输出按可预测 s2 历史改变
  status: planned
- id: M-HIST-CLEAR-STATUS-OBS
  scenario: S-HIST-UPDATE-OPEN
  checkpoint: CK-HIST-UPDATE
  outcome: currentValid 内部状态未导出，清空与装载的因果只能由输出变化和内部波形间接核对
  status: gap
  reason: 缺 currentValid 导出端口与有效采样合同
- id: M-HIST-NOOUT-LOAD-OPEN
  scenario: S-HIST-UPDATE-OPEN
  checkpoint: CK-HIST-UPDATE
  outcome: 无 outValid 时装载 currentExcp 的语义与消费者期望未确认
  status: gap
  reason: Scala 注释无 valid 且缺消费者协议，需 owner 确认
- id: M-HIST-CLEAR-HIT-NOOUT
  scenario: S-HIST-REDIRECT-CONFLICT
  checkpoint: CK-HIST-UPDATE
  outcome: current 命中 redirect 且 outValid=0 时 currentExcp 保持且 currentValid 清除
  status: planned
- id: M-HIST-HIT-WITH-OUT
  scenario: S-HIST-REDIRECT-CONFLICT
  checkpoint: CK-HIST-UPDATE
  outcome: current 命中 redirect 但同拍 outValid=1 时新候选按最老规则更新输出
  status: planned
- id: M-HIST-CONFLICT-OPEN
  scenario: S-HIST-UPDATE-OPEN
  checkpoint: CK-HIST-UPDATE
  outcome: redirect 命中、outValid、current 替换同拍冲突优先级缺独立合同
  status: gap
  reason: 缺异常历史替换/保持/清空优先级合同
- id: M-RESET-FIRST-CANDIDATE
  scenario: S-RESET-PULSE
  checkpoint: CK-RESET
  outcome: 复位释放后首个合法候选按固定 3 拍流水装载并出现在输出
  status: planned
- id: M-RESET-CURRENT-VALID-OBS
  scenario: S-RESET-OPEN
  checkpoint: CK-RESET
  outcome: reset 异步清 currentValid 内部状态无导出端口
  status: gap
  reason: currentValid 未导出，仅内部波形诊断；需上层复位/启动合同
- id: M-RESET-UNINIT-OUTPUT
  scenario: S-RESET-OPEN
  checkpoint: CK-RESET
  outcome: reset 期间及释放后首个候选前输出取决于未初始化/保持寄存器，无独立固定期望
  status: gap
  reason: 缺上层复位/启动合同与 ENABLE_INITIAL_REG_/RANDOMIZE 构建宏配置
- id: M-RESET-CANCEL-BOUNDARY
  scenario: S-RESET-OPEN
  checkpoint: CK-RESET
  outcome: 在途条目被复位取消的终态未确认
  status: gap
  reason: 缺复位取消边界合同
- id: M-RESET-ASYNC-CONTROL
  scenario: S-RESET-ASYNC
  checkpoint: CK-RESET
  outcome: 异步 reset 在无时钟沿期间清 currentValid，使后续更晚候选可覆盖旧 currentExcp（与不复位对照）
  status: planned
- id: M-RESET-ASYNC-OBS
  scenario: S-RESET-OPEN
  checkpoint: CK-RESET
  outcome: 异步生效沿不可从导出端口直接观察
  status: gap
  reason: 输出只组合反映 currentExcp 且 currentValid 未导出；需内部诊断或导出
- id: M-RESET-MACRO-CONF
  scenario: S-RESET-OPEN
  checkpoint: CK-RESET
  outcome: 构建是否定义 RANDOMIZE/ENABLE_INITIAL_REG_ 决定上电初值，配置未确认
  status: gap
  reason: 缺原生构建初始化宏配置记录
- id: M-VA-DIRECT-PASS
  scenario: S-VA-MODE-SWEEP
  checkpoint: CK-VA-EXT
  outcome: vaNeedExt=0 时 vaddr 原样 64 位直通，与 CSR 无关
  status: planned
- id: M-VA-BARE
  scenario: S-VA-MODE-SWEEP
  checkpoint: CK-VA-EXT
  outcome: Bare 模式零扩展 vaddr[47:0] 到 64 位
  status: planned
- id: M-VA-SV39
  scenario: S-VA-MODE-SWEEP
  checkpoint: CK-VA-EXT
  outcome: Sv39 模式符号扩展 vaddr[38:0] 到 64 位
  status: planned
- id: M-VA-SV48
  scenario: S-VA-MODE-SWEEP
  checkpoint: CK-VA-EXT
  outcome: Sv48 模式符号扩展 vaddr[47:0] 到 64 位
  status: planned
- id: M-VA-SV39X4
  scenario: S-VA-MODE-SWEEP
  checkpoint: CK-VA-EXT
  outcome: Sv39x4 模式零扩展 vaddr[40:0] 到 64 位
  status: planned
- id: M-VA-SV48X4
  scenario: S-VA-MODE-SWEEP
  checkpoint: CK-VA-EXT
  outcome: Sv48x4 模式零扩展 vaddr[49:0] 到 64 位
  status: planned
- id: M-VA-MODE-PRIORITY
  scenario: S-VA-MODE-SWEEP
  checkpoint: CK-VA-EXT
  outcome: 虚拟路径 vsatp 0/8/9 与 hgatp 0/8/9、非虚拟路径 dmode==3/satp 0/8/9 的模式选择互斥且符合模型
  status: planned
- id: M-VA-COMBINATIONAL
  scenario: S-VA-MODE-SWEEP
  checkpoint: CK-VA-EXT
  outcome: currentExcp 或 io_fromCsr 变化同拍组合改变 vaddr 输出，无需等待时钟沿
  status: planned
- id: M-VA-ORACLE-OPEN
  scenario: S-VA-EXT-OPEN
  checkpoint: CK-VA-EXT
  outcome: 独立架构/CSR 地址扩展合同未确认，模式语义仅来自 RTL/Scala 推断
  status: gap
  reason: 缺架构/CSR 模式编码与地址扩展合同
- id: M-VA-BOUNDARY-WIDTH
  scenario: S-VA-BOUNDARY
  checkpoint: CK-VA-EXT
  outcome: bit38/40/47/49 等截断边界在对应模式被正确保留/扩展
  status: planned
- id: M-VA-BOUNDARY-SIGN
  scenario: S-VA-BOUNDARY
  checkpoint: CK-VA-EXT
  outcome: Sv39/Sv48 符号位 0/1 两种取值的高位填充方向正确
  status: planned
- id: M-VA-HIGH-BITS
  scenario: S-VA-BOUNDARY
  checkpoint: CK-VA-EXT
  outcome: vaddr 高位非零时扩展模式覆盖高位而直通模式保留高位
  status: planned
- id: M-VA-INVALID-MODE
  scenario: S-VA-EXT-OPEN
  checkpoint: CK-VA-EXT
  outcome: satp/vsatp/hgatp 在 0/8/9 之外的非法编码行为未确认，仅记录 RTL 输出 0
  status: gap
  reason: 缺非法编码语义与优先级合同；不得把 RTL 0 当已确认 oracle
- id: M-VA-INVALID-COMBINATION
  scenario: S-VA-EXT-OPEN
  checkpoint: CK-VA-EXT
  outcome: 非法模式与 priv_virt/dmode/isHyper 组合的期望未确认
  status: gap
  reason: 缺 CSR 合法域与组合优先级合同
- id: M-VA-INVALID-PASSTHRU-STABLE
  scenario: S-VA-INVALID-CSR
  checkpoint: CK-VA-EXT
  outcome: 非法模式编码下 gpaddr/isForVSnonLeafPTE 仍直通不变且 vaddr 在相同输入下稳定
  status: planned
- id: M-OUT-GPADDR
  scenario: S-OUT-PASS-THRU
  checkpoint: CK-OUT-PASS
  outcome: gpaddr[63:0] 直通 currentExcp.gpaddr，CSR 变化和空拍不改变
  status: planned
- id: M-OUT-PTE
  scenario: S-OUT-PASS-THRU
  checkpoint: CK-OUT-PASS
  outcome: isForVSnonLeafPTE 直通 currentExcp 对应字段，CSR 变化不改变
  status: planned
- id: M-OUT-REPLACE-UPDATE
  scenario: S-OUT-PASS-THRU
  checkpoint: CK-OUT-PASS
  outcome: 仅当 currentExcp 被替换后直通字段随更新沿改变
  status: planned
- id: M-OUT-NO-HANDSHAKE
  scenario: S-OUT-PASS-OPEN
  checkpoint: CK-OUT-PASS
  outcome: 输出无 valid/ready 握手，无法从端口判定样本有效
  status: gap
  reason: 缺消费者采样协议与 io_exceptionInfo_valid 导出
- id: M-OUT-VSTART-VL
  scenario: S-OUT-PASS-OPEN
  checkpoint: CK-OUT-PASS
  outcome: vstart/vl 未导出，本层无法验证
  status: gap
  reason: Scala 声明但生成 SV 无输出；缺裁剪意图与消费者合同
- id: M-OUT-CSR-ISOLATION
  scenario: S-OUT-CSR-ISOLATION
  checkpoint: CK-OUT-PASS
  outcome: CSR 组合扫描只改变 vaddr，gpaddr/isForVSnonLeafPTE 保持
  status: planned
- id: M-OBS-PORT-INVARIANT
  scenario: S-OBS-MISSING-FIELDS
  checkpoint: CK-OBS-VALID
  outcome: 仅隐藏 exceptionVec 原因位不同的成对输入在三个导出端口产生相同结果且等于可观察字段预期
  status: planned
- id: M-OBS-VALID-MISSING
  scenario: S-OBS-VALID-OPEN
  checkpoint: CK-OBS-VALID
  outcome: io_exceptionInfo_valid/currentValid 未导出，端口无法判定有效样本
  status: gap
  reason: 缺消费者采样合同或顶层导出
- id: M-OBS-VSTART-VL-MISSING
  scenario: S-OBS-VALID-OPEN
  checkpoint: CK-OBS-VALID
  outcome: vstart/vl 源码声明但生成 SV 无输出
  status: gap
  reason: 缺生成配置/消费者合同确认裁剪意图
- id: M-OBS-IDENTITY-MISSING
  scenario: S-OBS-VALID-OPEN
  checkpoint: CK-OBS-VALID
  outcome: robIdx/uopIdx/exceptionVec/vaNeedExt/isHyper 无输出端口
  status: gap
  reason: 缺身份/原因/扩展标志导出需求与消费者合同
- id: M-OBS-INDISTINGUISHABLE
  scenario: S-OBS-VALID-OPEN
  checkpoint: CK-OBS-VALID
  outcome: 仅改变隐藏字段或有效状态的样本在导出端口不可区分
  status: gap
  reason: 观察不足，需导出字段或明确内部诊断不能替代端口证据
- id: M-PORT-EXPOSED-BITS
  scenario: S-OBS-PORT-MAP
  checkpoint: CK-OBS-PORT
  outcome: 逐端口导出 exceptionVec 位集合与实际端口声明一致，单比特驱动可被 OR 接收
  status: planned
- id: M-PORT-CROP-OPEN
  scenario: S-OBS-PORT-OPEN
  checkpoint: CK-OBS-PORT
  outcome: 未导出位接常量 0 与常量连接是否有意配置未确认
  status: gap
  reason: 缺生成配置/基线或 producer 连接资料
- id: M-PORT-NO-UOPIDX
  scenario: S-OBS-PORT-OPEN
  checkpoint: CK-OBS-PORT
  outcome: 所有端口无 uopIdx/vstart/vl 输入且 s2 uopIdx 恒 0
  status: gap
  reason: 缺裁剪基线与端口观察
- id: M-PORT-REQ5-CONST
  scenario: S-OBS-CONST-OBSERVABLE
  checkpoint: CK-OBS-PORT
  outcome: req_5 选中时 gpaddr=0、isForVSnonLeafPTE=0、vaNeedExt=1 的可观察后果与端口清单一致
  status: planned
- id: M-PORT-REQ6-VAEXT
  scenario: S-OBS-CONST-OBSERVABLE
  checkpoint: CK-OBS-PORT
  outcome: req_6 选中时 vaNeedExt=1 的可观察后果与端口清单一致
  status: planned
- id: M-PORT-REQ7-CONST
  scenario: S-OBS-CONST-OBSERVABLE
  checkpoint: CK-OBS-PORT
  outcome: req_7 选中时 vaNeedExt=0、isHyper=0 的可观察后果与端口清单一致
  status: planned
```

## 7. 实现、比较与一致性自检约定

后续阶段按本文件实现环境、事务 API、独立模型、比较器和覆盖采样时，必须遵守以下约束：

- 每个 planned 单元在真实 DUT 上通过统一检查入口比较，第一个参数使用本文件 behavior_matrix 的唯一 id；同一结果可逐笔多次比较，拍号与端口号放在观测或诊断中，不拼进 id。gap 单元不得伪造比较或计为通过。
- 环境驱动必须只驱动实际导出端口；未导出 exceptionVec 位和常量连接字段不能通过内部强制或层次路径伪造驱动。波形只用于诊断，不能替代端口证据。
- 比较器必须分别比较 vaddr、gpaddr、isForVSnonLeafPTE，不能只比较 vaddr 或整体地址范围；vaddr 组合路径在 CSR 改变后无需时钟即可检查，流水输出在指定上升沿后检查。
- 场景标记只声明关联，不代表实际执行；实现后的一致性自检至少核对：5 个 FG、10 条 FC、10 个 CK 与 scenario/behavior_matrix 的引用闭合；每个 scenario 与 CK 至少有一条处置；planned 仅出现在 active 场景；gap 均有非空 reason；matrix id 唯一；同场景同 CK 的 outcome 不重复；所有 planned 单元都有对应真实比较节点；gap 不被采样为通过。
- 任何新增类别、结果域或端口域变化，都必须同步本文件与覆盖实现，不得用删除难验行为、扩大非法激励、删 bin 或降低目标取得绿色结果。

## 8. 退出与残余

本阶段只完成规格细化，不声称任何 DUT 行为已通过。后续执行阶段需要按 active 场景逐批运行真实 DUT，并把实际 run/nodeid/波形/覆盖写入 docs/reviews/ 或交付报告。以下残余在场景矩阵中由上述 10 个 deferred 场景的 28 个 gap 单元承载（active 场景不包含 gap），并保持 INCOMPLETE/FAIL 或 open，直到取得独立资料或补齐证据：

- 全部 10 条要求仍为 inferred/open，无 confirmed 独立 ExceptionInfoGen 行为合同。
- 独立 RobPtr.needFlush、循环年龄、isFormer 与并列 tie-break 合同缺失。
- currentValid/valid、vstart/vl、robIdx/uopIdx/exceptionVec/vaNeedExt/isHyper 的端口观察缺口。
- 复位后未初始化输出期望、在途取消边界与构建初始化宏配置未确认。
- CSR 合法模式编码、非法编码语义与优先级、地址扩展架构合同未确认。
- 逐端口 exceptionVec 裁剪与常量连接是否有意配置未确认。
- 上游 producer 同拍多异常合法域、redirect 协议与消费者采样协议未确认。
