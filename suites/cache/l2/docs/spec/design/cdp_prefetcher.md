
# cdp_prefetcher 设计规格

## 本轮范围与版本

本轮验证对象是香山公开主线 `public-9b0eeb0a5`、`DefaultConfig` 下的 `dut:l2/cdp_prefetcher`，逻辑 DUT 键为 `cdp_prefetcher`，实际 RTL top 为 `CDPPrefetcher`。`baseline.json` 记录提交 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` 和 25 个 RTL 文件的 SHA-256；`ucagent-ut.yaml` 的受管构建配方以 `inputs/rtl/CDPPrefetcher.sv` 为主源，其余 24 个 RTL 为有序 filelist，`jobs=2`、`timing=false`、`build_timeout=14400`、无宏定义或 include 目录。配置针对给定生成字节，不引入参数覆盖。

当前 RTL 为 CIRCT `firtool-1.162.0-param` 产物，顶层文件 2784 行。端口声明位于 `inputs/rtl/CDPPrefetcher.sv` 第 46–177 行，共 130 个展开端口，其中 116 个输入、14 个输出；没有显式参数端口。`COVERAGE-POLICY.json` 记录本闭包共 25 个 RTL 文件、17640 个物理行。受管 `UTProject(action="inspect")` 与本轮 `UTProject(action="scaffold")` 已确认工程入口为 `ut_project/env/__init__.py`、`ut_project/tests`、`ut_project/docs/spec/design/cdp_prefetcher.md` 和 `ut_project/docs/spec/verification/cdp_prefetcher.md`。输入盘点保存在 `ut_project/results/input_inventory.json`，`document_mode=derive` 且 `documents={}`。

## 历史工程对应与真实变更

`previous_project/` 是上一轮只读交付参考，`baseline.json` 将其中文件摘要列为 `prior_files`，并记录 `prior_verdict=INCOMPLETE`。该目录中的规格、模型、检查器、覆盖和测试只能作为候选实现参考，不能作为本轮通过证据或独立正确性来源。

| 项目 | 上一轮参考 | 本轮基线 | 处置 |
| --- | --- | --- | --- |
| 提交与配置 | `public-292ba8ef6` / `DefaultConfig` | `public-9b0eeb0a5` / `DefaultConfig` | 重建受管原生包，使用新结果目录 |
| RTL 生成工具 | 参考规格记录 `firtool-1.149.0` | 当前文件头为 `firtool-1.162.0-param` | 不沿用旧构建身份与旧行号结论 |
| RTL 文件集合 | 25 个文件 | 25 个文件，逐文件 SHA-256 已由盘点登记 | 文件集合一致不证明实现等价 |
| 顶层摘要 | 参考规格记录旧摘要 `a95c8727...` | `CDPPrefetcher.sv` 摘要 `c5aed5d5...` | 需对新字节重新构建和复验 |
| 闭包物理行 | 参考规格记录 17687 行 | `COVERAGE-POLICY.json` 记录 17640 行 | 旧源码行号映射不可直接作为当前证据 |
| 顶层接口形状 | 参考规格记录 130 个端口、116 输入、14 输出 | 当前声明逐项计数相同 | 端口集合和位宽仍需由构建后 wrapper 检查 |
| 历史判定 | `INCOMPLETE` | 尚未执行本轮构建、测试或覆盖 | 保留旧失败、反例和 OPEN，不升级为 PASS |

后续阶段应从 `previous_project` 选择性迁移实现文件，并在同一份来源清单中登记旧测试/模型节点到当前场景、检查器和运行节点的对应。凡受 RTL 字节、生成工具、行号或端口绑定影响的条目都需复核；旧 nodeid 和旧收据不得绑定到本轮构建。

## 输入依据与未知项

本轮没有启动时提供的独立架构、生产者、TLB/PMP、L2 或 DFT 合同；`baseline.json` 只能确认版本与字节身份，不能提供功能 oracle。因此本文件中的具体算法、容量、字段截断、固定相位和复位行为均保持 `inferred`，跨边界协议保持 `open`。后续动态检查可使用输入历史、算术关系、协议事件和成对控制建立局部判据，但不得用 DUT 回读、测试自写文档或上一轮结论冒充独立正确性依据。

| 开放项 | 影响 | 承接与关闭证据 |
| --- | --- | --- |
| `OPEN-BASELINE` | 当前父实例、完整生成命令和上下游连接未在启动输入中提供 | 集成方提供当前版本生成与连接证据；本轮先绑定给定 RTL 字节 |
| `OPEN-INGRESS` | 合法检测/训练突发、满时丢失、动态 enable 和重送规则未知 | L2 生产者提供合法发射与许可合同，验证侧用内部接纳和出队对账 |
| `OPEN-ENCODING` | 地址域、对齐、来源/深度编码、保留值和裁剪字段语义未知 | 架构与接口负责人提供编码表及真实消费者证据 |
| `OPEN-PROTOCOL` | TLB 响应纪律、PMP 对齐、L2 停顿容忍、进度与取消规则未知 | TLB/PMP 和 L2 负责人提供对端合同及同版本父层波形 |
| `OPEN-RESET` | 系统复位隔离、旧响应处理、首次共享竞争与恢复窗口未知 | 集成方提供复位协议和在途复位波形 |
| `OPEN-DFT` | 功能/MBIST 并发、合法 bank/地址/选择序列及物理宏行为未知 | DFT 与存储负责人提供控制器和宏规格 |
| `OPEN-DYNAMIC` | 本轮尚无构建、冒烟、定向、稳定全量、功能覆盖和原生覆盖结果 | 后续授权阶段使用新构建和新结果目录完成 |

## 责任边界与固定参数

| 范围 | 本 DUT 候选职责 | 对端或观察限制 |
| --- | --- | --- |
| 检测与训练入口 | 接收四路每路 512 位检测数据和独立 VPN/过滤训练事件；四路检测缓冲、四路度数缓冲及两条训练 FIFO 各为 8 项候选 | 入口是 valid-only，精确接纳、部分写和逻辑提交需内部观察；合法突发与丢弃归 L2 生产者 |
| 检测、VPN 与过滤 | 从检测半行和 VPN 历史构造候选，管理 VPN 表与共享过滤表，区分提出更新、实际写入、查询接受和响应消费 | 地址分类、训练策略、替换和刷新规则尚无独立合同 |
| 翻译与发送 | 发送跟踪项对虚拟行去重、向 TLB 提出请求、消费翻译与保护信息并形成预取候选；跟踪项容量 16、VA 请求 50 位、PA 响应 48 位为候选参数 | TLB 负责翻译，PMP 提供实时属性；响应无 ID 且无 ready，不能只靠顶层输出关联 |
| L2 出站 | 输出 tag、set、vaddr、needT、source、pfSource 和深度，以 valid/ready 握手移交 L2 | L2 负责后续访问、仲裁、填充和端到端完成；本层无填充完成回执 |
| 存储、复位与 DFT | 三组公开 SRAM 测试口宽度为 100/256/256 位；复位控制本地有效历史并在候选窗口中遍历 64 行 | 系统负责旧响应隔离，测试控制器负责模式隔离；物理宏和旁带行为需独立 DFT 证据 |

## 真实端口、方向、位宽与接受边界

逐项核对 `inputs/rtl/CDPPrefetcher.sv:46-177` 的当前声明，顶层共有 130 个展开端口，其中 116 个输入、14 个输出，没有显式参数端口。下表按通道归并，表中位宽均为单个字段位宽。唯一主时钟为 `clock`，`reset` 为高有效；同步状态在 `posedge clock` 的沿前值上采样。`io_enable` 只门控检测入口和两类训练入口，不门控已提交队列、TLB 响应、PMP 或 L2 握手。检测和训练输入均为 valid-only，没有 ready 或接受回执；TLB 请求和 L2 预取请求只在 `valid && ready` 的上升沿构成对端接受。

| 接口与源码行 | DUT 输入 | DUT 输出 | 上下游责任与接受边界 |
| --- | --- | --- | --- |
| 控制，47-49 | `clock`、`reset`、`io_enable` 各 1 | 无 | 系统提供主时钟和高有效复位，配置侧驱动入口使能；使能关闭不撤销已提交的队列项。 |
| 检测入口，50-69 | `io_l2DetectTriggers_{0..3}` 各有 valid 1、data 512、pfDepth 2、pfSource 4、isHit 1 | 无 | L2 生产者按 lane 提供检测尝试；入口没有 ready，尝试、内部提交和实际出队必须分开记账。 |
| VPN 与过滤训练入口，70-103 | `io_vpnTrain`、`io_filterTrain` 各有 valid 1、tag/evict_tag 各 32、set/evict_set 各 10、vaddr 44、source 8、pfsource 4、reqsource 5，needT、hit、prefetched、cdp_vpn_train_valid、cdp_filter_train_hit、cdp_filter_train_evict、is_cdp_train、is_other_train 各 1 | 无 | L2 分别提供两类 valid-only 事件；两条入口各有独立队列和消费者，入口字段是否被保留或裁剪需按消费者合同核对。 |
| TLB 请求，104-107 | `io_tlbReq_req_ready` 1 | `io_tlbReq_req_valid` 1、`vaddr` 50、`isPrefetch` 1 | DUT 向 TLB 提出请求；TLB 只在 valid 与 ready 同拍时接受，停顿期间必须保持或按合同重试。 |
| TLB 结果与 PMP，108-116 | `resp_valid` 1、`paddr_0` 48、`pbmt` 2、`miss` 1、`excp_0_gpf_ld`/`pf_ld`/`af_ld` 各 1、`pmp_resp_ld`/`pmp_resp_mmio` 各 1 | 无 | TLB 提供 valid-only 翻译结果，PMP 提供同拍属性；没有响应 ID、响应 ready 或 PMP valid，归属只能由已接受请求历史和相位建立。 |
| L2 预取请求，117-125 | `io_pftReq_ready` 1 | `io_pftReq_valid` 1、tag 32、set 10、vaddr 44、needT 1、source 8、pfSource 5、cdpPfDepth 2 | DUT 向 L2 提出物理预取请求；L2 在 valid 与 ready 同拍接受，负责后续仲裁、访问和填充，顶层没有填充完成回执。 |
| MBIST/SRAM 测试口，126-155 | `boreChildrenBd_bore{,_1,_2}` 每组 addr/addr_rd 各 7、wdata 为 100/256/256、wmask 4、re/we/ack/selectedOH 各 1，array 为 4/4/5 | 每组 `rdata` 为 100/256/256 | 测试控制器负责模式选择、合法 bank/地址和隔离；模型只在候选相位返回寄存读回，公开口没有读回 valid 或完成信号。 |
| SRAM 侧带，156-176 | 每组 `sigFromSrams_bore{,_1,_2}` 的 `ram_hold`、`ram_bypass`、`ram_bp_clken`、`ram_aux_clk`、`ram_aux_ckbp`、`ram_mcp_hold`、`cgen` 各 1 | 无 | 侧带由存储集成侧驱动；当前行为模型只显式消费 `ram_hold`，其余旁带是否在物理宏中消费必须由宏和控制器合同证明。 |

## 观察点精度与未证明义务

当前启动输入没有独立的架构、生产者、TLB/PMP、L2 或 DFT 合同，`document_mode=derive` 且 `documents={}`。以下三向核对分别记录“应有语义待确认”“源码读写者”“实际顶层观察面”；不能因为当前端口较窄就把消费者需求改小，也不能把当前 RTL 的形状当作规范。表中的 `source` 定位到可追溯实现，不构成 `confirmed` 依据。

| id | 字段或行为 | 内部语义宽度与读写者 | 观察端口 | 消费者需求或缺口 | 判断 | 关闭条件 | 承接 | 对结论的影响 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| OP-CDP-ADMIT | 检测/训练接纳与部分写 | 四路检测缓冲和两条训练 FIFO 各 8 项；`MIMOQueue` 与 `Queue8_PrefetchTrain` 内部保存写使能、指针和提交 | 只有 valid 与 payload，没有 ready、接受位或队列水位 | L2 生产者需要知道合法突发、满时丢失和是否重送 | 顶层无法直接观察接纳；内部 `do_enq`/指针可作模型证据，合法域仍为 open | 提供 L2 生产者合同，并用内部提交与出队对账 | L2 生产者、验证环境 | 不能仅凭顶层无后继请求判定事件被丢弃或被拒绝 |
| OP-CDP-DETECT | 检测半行到候选的裁剪 | 512 位输入拆成两个 256 位半行，再拆成四个 64 位槽；候选输出取低 50 位，深度和命中条件在流水内计算 | 顶层只到 TLB 请求；没有 lane、槽号、被筛掉槽或 64 位原字 | 架构/地址消费者需要高位、对齐、槽身份和过滤资格 | 高 14 位、被筛槽和 `pfSource` 在候选后不可恢复；地址规则未独立确认 | 提供地址/编码合同并观察内部槽和候选 | 架构、L2、验证环境 | 不能用最终 TLB 请求证明每个槽的检测判断或高地址语义 |
| OP-CDP-TRAIN | 训练入口字段保真 | 入口每类事件包含多组属性；`Queue8_PrefetchTrain` 实际组包为 135 位，只保存 tag、set、vaddr、hit、pfsource、evict_tag、evict_set 和两个 filter 位 | 顶层没有出队或表写确认 | VPN 消费者需要 vaddr/hit/pfsource，过滤消费者需要物理 tag/set、驱逐身份和 filter 位 | `needT`、`source`、`prefetched`、`reqsource`、`cdp_vpn_train_valid`、`is_cdp_train`、`is_other_train` 未进入组包；可能是有意裁剪，但缺少消费者证据 | 取得两类事件的字段合同和真实消费者读取，必要时由上层承接 | L2、设计/架构 | 不能把被裁剪字段当作已验证，也不能用零值补齐期望 |
| OP-CDP-VPN | VPN 表状态和刷新 | 候选实现按 2 位主索引、2 位子索引和四 way 保存 10 位折叠标签、有效、热度与引用计数；刷新计数到阈值后重评并抑制同拍训练写 | 顶层没有 VPN 查询/写端口 | 训练、检测和替换策略需要独立状态语义 | 容量、索引折叠、热度和刷新策略只能作候选刻画 | 取得 VPN 设计和架构合同，并观察内部查询、提议、实际写和刷新 | 架构、设计、验证环境 | 不能以内部查回或刷新现象自证替换政策正确 |
| OP-CDP-FILTER | 过滤身份与共享查询归属 | 42 位物理行被压成 24 位过滤标签、6 位组索引和 6 位组内偏移；共享表有四 way 元数据和 4x64 个 2 位饱和计数；两路查询由内部仲裁器选择 | 顶层只有最终 L2 请求，没有过滤查询接受、归属、响应或表写 | L2 和设计需要过滤碰撞、饱和、驱逐和双路响应归属 | 过滤压缩、饱和和共享仲裁均缺少独立合同；内部响应归属可见但顶层不可见 | 提供过滤表合同，并用内部请求归属、响应和实际写记录复核 | 架构、过滤设计、验证环境 | 不能仅凭最终没有预取请求判定过滤结果正确 |
| OP-CDP-TLB-ID | TLB 响应归属与地址精度 | 请求为 50 位 VA 和 1 位预取标志；响应为 48 位 PA、2 位 PBMT、miss/异常位；候选结果以 `{PA[47:12], VA[11:6]}` 形成 42 位物理行，消费时再取实时 PMP | 顶层没有响应 ID、响应 ready 或 PMP valid | TLB/PMP 必须证明同页多行、乱序、异常和保护属性的归属 | 同页并存和相邻拍响应无法仅靠公开端口唯一配对；PMP 消费拍只能从内部相位推断 | 提供 TLB/PMP 对端合同和同版本父层波形，或增加只读内部观察 | TLB/PMP、集成、验证环境 | 不能把任一无主或过期响应当作某个已接受请求的成功结果 |
| OP-CDP-L2-FIELDS | L2 请求字段和虚拟身份 | 内部保存 42 位物理行和候选深度；出站 tag/set 取物理行高位与低位，虚拟地址、needT、source 为固定零，pfSource 为候选常量 5'h10 | 顶层完整给出 tag 32、set 10、vaddr 44、needT 1、source 8、pfSource 5、深度 2 | L2 消费者可能依赖原始虚拟地址、来源、needT 或过滤旁带；本接口没有填充完成回执 | 物理行可由 tag/set 重构，但虚拟身份和旁带在顶层被常量替代；其消费者语义未确认 | 提供 L2 消费者字段合同和真实父层读取；若消费者需要缺失字段，保留端口需求缺口 | L2、架构 | 不能用出站零值反推上游虚拟地址或来源，也不能把 L2 握手当作缓存填充完成 |
| OP-CDP-SRAM-DFT | 模型可观察性与物理 SRAM 旁带 | 三组 64 行模型使用 `addr_rd[5:0]` 选择行，读回经 `respReg` 后寄存；写受 `hold` 和 `selectedOH` 约束；`array` 和多数 SRAM 侧带在模型中未被消费 | 顶层三组 rdata 及测试控制口；没有 rdata valid 或扫表完成位 | DFT 控制器和物理宏需要合法模式、旁路、时钟、保持和完成语义 | 只能证明当前模型的有条件读写；物理宏/DFT 行为和读回新鲜度未证明 | 提供 DFT 控制器与物理宏规格，记录访问相位、hold、旁带和完成 | DFT、存储集成 | 不能将模型 rdata 当作物理宏旁路或时钟切换证据，也不能把旧 rdata 当作新读结果 |
| OP-CDP-COMPLETION | 完成、取消和复位代际 | `reset` 清除多数顶层有效状态，但 `DetectPipeline`、`RRArbiter2_FtQueryReq` 及部分 VPN/过滤流水寄存器没有显式 reset；元数据模型在释放后遍历 64 行 | 顶层没有扫表完成、跨代 ID、取消回执或 L2 填充完成 | 集成和系统进度合同需要区分旧代、在途、已接受和已完成 | 局部清空与扫表只能作候选；复位后旧流水有效位和首次共享仲裁结果可能保留，跨代隔离为 open | 提供复位协议和父层在途复位波形，并观察内部有效位、扫表最后一行和新代请求 | 集成、系统架构、验证环境 | 不能用复位后无公开请求推断旧代义务已清空，也不能在缺少完成合同时宣告有界完成 |

上述观察项与要求中的 `R-CDP-INGRESS-DOMAIN`、`R-CDP-ENCODING`、`R-CDP-PEER-TIMING`、`R-CDP-RESET-EPOCH` 和 `R-CDP-DFT-DOMAIN` 对应。后续动态阶段若增加只读内部观察，只能补充本层状态后果，不能替代缺失的生产者/消费者合同；若消费者确实需要未导出字段，应保留端口或上层承接缺口。

## 合法输入与主要风险

- **入口与身份。** 检测和训练入口没有 ready；顶层事件不能单独证明内部接纳。测试身份需组合复位代、尝试沿、lane 或训练类型、半行/槽序号及实际提交序号。低半行物理写、逻辑提交、消费者取走和表写必须分别记账。
- **容量与竞争。** 检测/训练队列和发送跟踪项的满、同拍读写、部分写及仲裁优先级尚无生产者合同。端口压力样本可以刻画实现，但不能自动成为正常功能反例；生产可达性必须单独记录。
- **地址与字段精度。** 检测数据、训练 vaddr、TLB 请求/响应、PMP 属性和 L2 出站字段具有不同宽度与坐标。不得把 64 字节行、4 KiB 页、虚拟行、物理行、组索引和组内偏移混用，也不得用裁剪后的零值反推未导出语义。
- **无 ID 对端。** TLB 响应、PMP 属性和共享过滤查询归属缺少公开事务 ID。检查必须依据预先接受历史、同拍快照和内部只读观察关联；无主、错代或重复响应不得计作成功。
- **复位与扫表。** 复位期间旧 payload 即使仍出现在端口也不得形成新事务；释放后的 64 行扫表、最后一行的写以及功能查询恢复需分别观察。系统旧响应静默和首次竞争仍是 OPEN。
- **SRAM 与物理宏。** 顶层测试口只证明给定模型的读写、掩码和读回相位；hold、bypass、辅助时钟、功能/测试并发及宏完成不能由未消费侧带推断。
- **历史迁移风险。** 上一轮交付为 `INCOMPLETE`，且生成工具、提交、顶层摘要和闭包行数已变化。直接复制旧检查器或旧期望可能引入同源错误、过时行号或旧节点绑定；迁移后必须用本轮 RTL 和本轮运行重新验证。

## 覆盖目标与退出约定

- **原生覆盖。** 保持 `COVERAGE-POLICY.json` 的原始目标：行覆盖至少 99%、分支覆盖至少 99%、翻转覆盖至少 90%。用户附加的硬下界是最终原始行覆盖率必须严格大于 60%；该下界不放宽 99/99/90，也不把达到 60% 视为硬件通过。
- **功能覆盖。** 每个正权重 cover group、point 和 cross 默认目标为 100%；不得删除分箱、降低目标、缩小交叉或扩大豁免。缺口须区分为缺要求、缺场景、缺观察或有依据的不适用，并保留证据、影响、承接方和关闭条件。
- **执行范围。** 本轮选择 `full configured scope`。后续必须按受管入口完成原生构建、冒烟、定向、稳定全量和证据审查，使用本工作区新结果目录；旧收据、旧包、旧 nodeid 和旧波形不能证明新基线通过。
- **结果保留。** 保留真实 `FAIL`、`ERROR`、`XFAIL`、`XPASS`、`SKIP` 和适用的 `UNCERTAIN`。真实设计失败、未确认项、不可观察范围和未运行场景不得因工作流结束改写为 PASS。
- **报告交付与硬件判定。** 允许交付如实披露 `FAIL` 或 `INCOMPLETE` 的报告，但报告交付不等于硬件验收通过。只有所有必验要求具有独立预期、合法前态、实际到达、逐项比较、完成义务和同轮功能/原生覆盖证据，才可对相应范围判定 PASS。当前阶段仅完成输入与范围合同，不进行构建、仿真或覆盖声明。

## 行为族与要求

```yaml
kind: design
dut: cdp_prefetcher
behavior_groups:
  - id: G-CDP-INGRESS
    behavior: 入口资格、沿前容量、内部提交和出队
    source: inputs/rtl/CDPPrefetcher.sv
    responsibility: 顶层门控、四路检测缓冲和两条训练 FIFO 负责尝试、内部提交与出队；合法突发、禁发和重送归 L2 生产者，仍待确认。
    requirements: [R-CDP-DETECT-ADMIT, R-CDP-TRAIN-ADMIT, R-CDP-INGRESS-DOMAIN]
  - id: G-CDP-DETECT
    behavior: 检测槽关联、VPN 查询和度数提交
    source: inputs/rtl/CDPPrefetcher.sv
    responsibility: 本层检测流水和两级仲裁把半行槽映射为候选，并区分物理写、提交、选中和发送分配；地址、来源编码以及多 lane 仲裁公平性和等待上界由上层定义。
    requirements: [R-CDP-DETECT-SLOTS, R-CDP-DEGREE-COMMIT, R-CDP-VPN-STATE, R-CDP-ENCODING, R-CDP-PEER-TIMING]
  - id: G-CDP-VPN
    behavior: VPN 训练、组合查询和刷新
    source: inputs/rtl/CDPPrefetcher.sv
    responsibility: 本层区分训练消费者接收、更新提议、刷新覆盖和查询后果；生产事件与地址语义待当前版本合同。
    requirements: [R-CDP-TRAIN-ADMIT, R-CDP-VPN-TRAIN, R-CDP-VPN-STATE, R-CDP-ENCODING]
  - id: G-CDP-FILTER
    behavior: 过滤训练、共享查询和响应归属
    source: inputs/rtl/CDPPrefetcher.sv
    responsibility: 本层负责选择训练键、写接受、查询阻塞、记录归属和按有效限定返回；系统训练语义、首次竞争和等待保证待证。
    requirements: [R-CDP-FILTER-TRAIN, R-CDP-FILTER-QUERY, R-CDP-ENCODING, R-CDP-RESET-EPOCH, R-CDP-PEER-TIMING]
  - id: G-CDP-TRANSLATE
    behavior: 发送跟踪、翻译请求和响应处理
    source: inputs/rtl/CDPPrefetcher.sv
    responsibility: 本层分配、去重、提出请求并消费受匹配约束的结果；TLB 翻译结果、PMP 对齐和系统进度由对应对端提供合同。
    requirements: [R-CDP-SEND-ALLOC, R-CDP-TLB-REQUEST, R-CDP-TLB-MISS-RETRY, R-CDP-TLB-RESULT-PMP, R-CDP-PEER-TIMING, R-CDP-ENCODING]
  - id: G-CDP-L2
    behavior: 过滤终局、预取提议和 L2 接受
    source: inputs/rtl/CDPPrefetcher.sv
    responsibility: 本层执行过滤和回收并提出物理请求，以双端握手移交 L2；缓存填充、端到端完成和停顿容忍归消费者。
    requirements: [R-CDP-FILTER-QUERY, R-CDP-L2-RESULT, R-CDP-ENCODING, R-CDP-PEER-TIMING]
  - id: G-CDP-SRAM
    behavior: 功能 SRAM、MBIST 和隔离
    source: inputs/rtl/CDPPrefetcher.sv
    responsibility: 本层模型负责读写、掩码、读回和测试选择；集成 DFT 控制器、物理宏和时钟侧带行为仍待证。
    requirements: [R-CDP-SRAM-ACCESS, R-CDP-DFT-DOMAIN, R-CDP-RESET-LOCAL]
  - id: G-CDP-RESET
    behavior: 局部有效性清除与系统恢复
    source: inputs/rtl/CDPPrefetcher.sv
    responsibility: 本层负责复位控制、扫表和建立查询新历史；停止入口、清空旧响应和开始新 epoch 归系统协议。
    requirements: [R-CDP-RESET-LOCAL, R-CDP-RESET-EPOCH, R-CDP-PEER-TIMING, R-CDP-DFT-DOMAIN]
requirements:
  - id: R-CDP-RESET-LOCAL
    basis: inferred
    statement: 高有效 reset 清除队列逻辑占用、发送项、请求/结果级有效位和过滤响应有效；元数据 bank 在释放后按候选时序逐行清零。DetectPipeline、部分 VPN/过滤流水 valid 和共享过滤仲裁的上次授予没有显式 reset，不能假定复位会清空全部内部历史。
    precondition: 复位期间继续供给主时钟，入口和 TLB 响应保持静默；元数据初始化窗口使用 ack=0、hold=0 的功能设置；系统是否保证复位时无旧响应仍见 OPEN-RESET。
    observation: 记录复位沿前后 TLB/L2 valid 与接受；队列指针、发送项和请求/结果有效、过滤响应 valid、扫表地址、检测/VPN/过滤流水 valid 及共享仲裁上次授予需内部只读观察。
    timing: 带 reset 的顶层、队列、发送和过滤响应状态可异步置零；DetectPipeline、RRArbiter2_FtQueryReq 及 VtTrainPipeline/FtTrainPipeline 的部分流水级只在 posedge clock 推进，复位不直接清除。候选扫表窗口为释放后的 64 个上升沿，地址 0 到 63 各写一次，公开口无完成信号。
    prohibited_side_effects: 旧 payload 即使仍在端口也不得形成新事务；旧占用、无效标签和未写数据不得变成新事务副作用。
    applicability: 给定闭包的本地复位候选；系统旧响应隔离和跨代恢复见 R-CDP-RESET-EPOCH。
    source: inputs/rtl/SRAMTemplate_322.sv
    next_action: 后续阶段以空闲和在途复位、新旧身份及扫表最后一行建立可执行检查，并按 OPEN-RESET 核对系统边界。
  - id: R-CDP-DETECT-ADMIT
    basis: inferred
    statement: 实时 enable 与入口资格允许检测尝试写入每路 8 项缓冲；候选资格为 hit=1 时 pfSource=4'h9 且 pfDepth 为 1 或 3，hit=0 时 pfDepth=0。每个 512 位触发按低 256 位、高 256 位顺序尝试写入，资格表达式本身仍为 inferred。
    precondition: 非复位且功能设置有效，四路使用可区分的 512 位内容和沿前占用状态。
    observation: 顶层记录 valid、enable、hit、深度、来源和数据；内部记录 lane 写使能、enq_ptr、deq_ptr、逻辑提交和实际授予。
    timing: 候选实现按沿前空位决定写 0/1/2 项，低半单写不提交完整项，满时同拍出队不补充当前写容量；空时无直通。
    prohibited_side_effects: 失配或关闭入口不产生新提交；一空位部分写不得成为有效队头；关闭 enable 不取消已提交队头。
    applicability: 四路检测缓冲的候选行为；合法突发、允许丢失和动态使能合同见 R-CDP-INGRESS-DOMAIN。
    source: inputs/rtl/MIMOQueue.sv
    next_action: 后续阶段按 lane、半行和沿前容量核对尝试、物理写、提交与出队，不把下游缺席当作未接纳。
  - id: R-CDP-TRAIN-ADMIT
    basis: inferred
    statement: VPN 与过滤训练分别由各自 valid 和实时 enable 形成尝试；两条独立 8 项 FIFO 保存有效组包，非满接纳，消费者 ready 时释放有效队头。
    precondition: 非复位且存在可区分的 VPN/过滤训练历史；两入口是否允许并发由生产者合同约束。
    observation: 顶层记录输入字段；内部记录两条 FIFO 的 do_enq、do_deq、沿前容量及消费者实际接收字段。
    timing: 候选实现中入出队同沿更新，满时即使同拍出队仍拒收，空时无直通，非空非满可同拍入出并保序。
    prohibited_side_effects: 一个入口的满或冲突不得记作另一个入口丢失；关闭 enable 不冲掉队头；被裁剪字段不得凭猜测恢复。
    applicability: 两条训练 FIFO 及当前实际字段连接；合法字段组合和满时策略见 OPEN-INGRESS 与 OPEN-ENCODING。
    source: inputs/rtl/Queue8_PrefetchTrain.sv
    next_action: 后续阶段分别核对两条 FIFO 的接纳、消费和保序，并把表写与逻辑出队分开记账。
  - id: R-CDP-DETECT-SLOTS
    basis: inferred
    statement: 检测仲裁从四路有效队列取一个半行，按低到高四个 64 位槽并行检测。候选实现要求槽低两位为零、槽[20:12] 非零、按实时 Sv39/Sv48/Sv57 地址状态做高位零检查，并以 [49:25] 折叠出的 10 位标签命中有效且 hot 的 VPN 子项；通过后取槽低 50 位为候选 VA。候选深度由输入 hit 与 pfDepth 映射：hit=1 为 1，未命中且输入深度 0 为 3，其余为 pfDepth+1。
    precondition: 存在已提交半行、可追踪 VPN 历史及可区分的槽内容，覆盖边界地址、命中/未命中和冷热对照；地址模式来自当前版本的合法训练历史。
    observation: 内部记录 lane 授予、槽号、原始槽字、VPN 查回、有效/热度、s1–s3 身份、候选地址和深度；顶层 TLB 请求仅补充后继结果。
    timing: 沿 n 取半行进入 s1，n+1 寄存槽内容和 VPN 查回到 s2，n+2 形成 s3 候选；地址状态由 VPN 训练流水更新，复位后的首次模式切换时点仍待系统合同确认。
    prohibited_side_effects: 无效或未选半行不得当作候选出队；冷项、未匹配槽和被入口拒绝的组合不得据此提交候选。
    applicability: 本层检测判定与流水；地址域、高位规则和折叠方式由 R-CDP-ENCODING 承接。
    source: inputs/rtl/DetectPipeline.sv
    next_action: 后续阶段从原始字节独立拆槽，并以单变量对照验证资格、查回和候选深度。
  - id: R-CDP-DEGREE-COMMIT
    basis: inferred
    statement: 每个检测候选向对应 8 项度数队列尝试写入基址、基址加 50'h40、基址加 50'h80（按 50 位截断），并复制候选深度；四路度数队列通过共享仲裁向发送端提出候选。
    precondition: 非复位且存在可识别的检测候选，以沿前空位区分 0、1、2、至少 3 项及多 lane 竞争。
    observation: 内部记录每 lane 物理写、enq_ptr、有效队头、实际授予和发送分配；TLB 请求只显示后继处理的一部分。
    timing: 候选队列每路 8 项，物理写数量可为 0、1、2 或 3；第三项成功写入时才逻辑提交 3 项，只有完整提交才建立后继出队义务。空时无旁路，同拍出队不补充当前写容量。
    prohibited_side_effects: 部分写不得产生孤立候选；全空不得记授予；选择编码或无效数据不得计作出队；被仲裁取走不等于已发送。
    applicability: 当前闭包的度数列与仲裁；跨页、地址溢出和合法压力边界仍待独立证据。
    source: inputs/rtl/MIMOQueue_4.sv
    next_action: 后续阶段对空位边界、部分写、指针提交和实际授予逐项对账。
  - id: R-CDP-VPN-TRAIN
    basis: inferred
    statement: VPN 消费者在队头与四个有效流水级中的任一项同主索引且同折叠标签时阻塞；接受后按组合查回区分新主项、已有主项的新子项和已匹配项，形成 allocMain/allocSub、目标 way、2 位主/子索引、10 位标签，以及 hit 且 pfsource=4'h9 的候选训练请求。
    precondition: 已有有效 VPN FIFO 队头，使用同索引异标签、同标签不同子项及重复事件等可区分历史。
    observation: 内部记录 FIFO 出队、流水有效、索引/标签、分配类别、目标 way 和训练请求有效；表写与刷新另行观察。
    timing: 队头在可接受沿进入 s1，随后经过 s2、s3、s4 形成训练请求；四级中同主索引且同折叠标签的有效项会阻挡新队头。训练请求有效不等于 VPN 表实际写入，刷新拍可能抑制写入。
    prohibited_side_effects: 同索引异标签不得仅凭索引视为重复；冲突等待不得假定已消费；更新提议不得替代表实际写入。
    applicability: 当前 VPN 学习流水与 FIFO 的候选边界；冲突、替换和刷新政策仍待独立确认。
    source: inputs/rtl/VtTrainPipeline.sv
    next_action: 后续阶段以不同年龄和索引冲突历史核对接受、提议、实际写和刷新覆盖。
  - id: R-CDP-VPN-STATE
    basis: inferred
    statement: 候选 VPN 表按 2 位主索引、2 位子索引和四 way 保存 10 位折叠标签、有效性、热度、上一引用计数与当前引用计数，并向检测提供组合查询 0 到 3、向训练提供查询 4。32 位刷新计数达到 128（`refreshCnt[31:7]` 非零）时重评热度、清零引用计数并抑制同拍训练写。
    precondition: 功能窗口中已建立可区分训练与查询历史，覆盖命中、无效、异索引和刷新前后。
    observation: 内部记录主/子索引、标签、有效、热度、刷新计数和实际写，配合同一身份组合查询；顶层只有后续候选。
    timing: 查询组合读取当前状态且无读握手；表在上升沿更新或刷新。刷新计数到 128 后进入刷新拍，重评热度并抑制同拍训练写；独立替换和热度政策仍待确认。
    prohibited_side_effects: 刷新优先拍不得把提议更新算作已写；无效项或旧值不得误用于另一笔查询。
    applicability: 给定 VPN 表候选实现；独立替换、热度和刷新政策见 OPEN-ENCODING。
    source: inputs/rtl/VpnTable.sv
    next_action: 后续阶段跨刷新阈值记录实际写、被抑制和前后查回，不用 DUT 查回生成期望。
  - id: R-CDP-FILTER-TRAIN
    basis: inferred
    statement: 过滤训练以 `cdp_filter_train_evict` 选择需求或驱逐键；候选键由 24 位过滤标签、6 位组索引和 6 位组内偏移组成（忽略输入 set 的低 6 位）。共享表在有效 s1 到 s3 中阻挡同键；查询命中时提议写，未命中仅在驱逐事件时分配。命中时仅选定偏移的 2 位饱和计数按已用标志递减或递增，分配时其余偏移为 2、目标偏移按已用标志为 1 或 3。
    precondition: 功能 bank 已初始化，FIFO 有有效队头，并具有可区分的标签、组、偏移、需求和驱逐历史。
    observation: 内部记录训练取走、共享查询接受/归属、训练写提议、实际元数据与计数 bank 写、目标 way 和偏移；后续过滤结果仅作间接线索。
    timing: 候选实现将训练查回经流水形成写提议，表在实际写使能沿改变状态；元数据未就绪时提出写不等于 SRAM 已改变。
    prohibited_side_effects: 非驱逐未命中不得分配；未选中 way 或偏移的逻辑计数不得改变；同一物理过滤身份不等于同一外部访问事件。
    applicability: 当前过滤训练候选策略；合法事件组合和计数政策见 OPEN-ENCODING。
    source: inputs/rtl/FtTrainPipeline.sv
    next_action: 后续阶段用已知计数和不同偏移/way 的对照核对实际写、饱和和邻项隔离。
  - id: R-CDP-FILTER-QUERY
    basis: inferred
    statement: 训练和发送两方共享过滤查询。只有三只 bank 均可读且训练写 valid 为低时共享查询才开放接受；接受沿最多给一方并记录归属，随后按响应 valid 与归属限定两方数据，接口没有响应 ready。
    precondition: 正常功能模式，分别建立单方请求、双路竞争、bank 未就绪、训练写阻塞及连续接受历史。
    observation: 内部记录两方 valid/ready、共享仲裁选择、表响应 valid、归属和实际消费；顶层 TLB/L2 看不到查询接受本身。
    timing: 接受沿 n 发生共享查询握手后，表在 n+1 返回寄存响应；没有响应 ready。未握手时归属与上次授予保持，当拍可能仍显示上一笔响应；首次双路竞争受无 reset 的上次授予影响，见 R-CDP-RESET-EPOCH。
    prohibited_side_effects: 无接受不得生成该请求的后继响应；响应不得双重归属或串给另一轮；首次双路竞争的优先级不得凭猜测确定。
    applicability: 当前共享查询和响应路由；公平性、等待保证和复位后首次选择见 R-CDP-PEER-TIMING 与 R-CDP-RESET-EPOCH。
    source: inputs/rtl/FilterTable.sv
    next_action: 后续阶段以单方和竞争历史核对接受、归属、返回和消费，禁止把无主响应计作成功。
  - id: R-CDP-SEND-ALLOC
    basis: inferred
    statement: 发送端以 VA[49:6] 作为虚拟行身份，对有效度数候选在 16 项跟踪器中按有效项去重；只有存在空项且不命中任何有效项时才分配，并保留 44 位 vTag、2 位候选深度和目标物理槽。
    precondition: 非复位，以可区分虚拟行建立历史，覆盖同一行不同低位、同页不同行、重复、满载和同拍回收。
    observation: 顶层可间接观察 TLB 请求；内部记录度数出队、free 索引、valids、逐项 vTag 和候选深度。
    timing: 候选分配与翻译请求暂存、外部请求握手是不同事件；满或重复候选可能已被度数仲裁取走但未分配。
    prohibited_side_effects: 重复或满不得改写其他跟踪项；满时不得把同拍释放当作沿前已有空位；未分配候选不得形成翻译义务。
    applicability: 16 项发送跟踪器的候选准入；系统无丢失和去重保证仍待 OPEN-INGRESS/OPEN-PROTOCOL。
    source: inputs/rtl/SentUnit.sv
    next_action: 后续阶段以重复、接近满和满载可区分项核对分配、无关项保持和回收。
  - id: R-CDP-TLB-REQUEST
    basis: inferred
    statement: 对有效、未翻译且满足等待条件的跟踪项提出 TLB 请求；候选资格包含 `valids`、未置位 `paddrValid`、`~retryEn || retryTimer > 9`，并排除同页位于 s1、s2、s3 的在途项。输出为 44 位 vTag 补六个零形成的 50 位虚拟地址和 `isPrefetch=1`，寄存后在停顿时保持有效载荷。
    precondition: 非复位，至少一个已分配跟踪项且无同页在途候选阻挡；TLB 对端可施加 ready 停顿，重试计数只由本地候选规则提供。
    observation: 顶层记录 req valid、ready、vaddr、isPrefetch；内部记录仲裁授予、暂存装入和同页阻挡。
    timing: 暂存为空或当拍被接受时才能装入新提议；外部接受只在 valid 与 ready 同拍成立。
    prohibited_side_effects: 停顿未接受不得推进对端历史；内部装入不得算外部握手；同页不同行不得因物理别名被合并。
    applicability: DUT 产出的请求候选协议；响应承诺、最大停顿和系统进度见 OPEN-PROTOCOL。
    source: inputs/rtl/SentUnit.sv
    next_action: 后续阶段以持续停顿、接受沿换入和同页控制历史核对握手、保持与地址。
  - id: R-CDP-TLB-MISS-RETRY
    basis: inferred
    statement: 原始 TLB miss 匹配已接受请求在 s2 的页历史与有效项；首个匹配 miss 设置 retryEn 并清零 retryTimer，retryEn 保持时每拍递增到 10，retryTimer 大于 9 才重新开放请求资格；已有 retryEn 的有效项再次遇到匹配 miss 时取消该项。
    precondition: 请求在沿 n 握手，原始 miss 在 n+1 随 valid 到达，并具有同页、异页及可区分有效项历史；对端相位仍为 inferred。
    observation: 顶层记录请求接受、miss 到达和后续再提议；内部记录页匹配、retryEn、retryTimer、valids 和仲裁授予。
    timing: 原始 miss 在请求接受沿 n 的 n+1 沿按 s2 延迟请求页消费；retryTimer 到 10 只开放重试资格，仍受同页在途、仲裁和 ready 限制，系统最大重试时延仍为 OPEN。
    prohibited_side_effects: miss 不得形成成功翻译或预取接受；异页项不得误取消；单独 miss 脉冲不得建立无主请求身份。
    applicability: 本地重试、取消和候选时间门限；系统响应必达和最大重试时延保持 OPEN-PROTOCOL。
    source: inputs/rtl/SentUnit.sv
    next_action: 后续阶段分别核对首 miss、重试后恢复、再次 miss 取消和异页对照。
  - id: R-CDP-TLB-RESULT-PMP
    basis: inferred
    statement: 在 n+1 锁存原始响应，n+2 在 s3 有效时按已接受请求页匹配有效项。匹配的非 miss 响应以 `{PA[47:12], vTag[5:0]}` 更新 42 位物理行和 `paddrValid`；若加载 gpf/pf/af、PBMT 为 1 或 2，或 PMP 的 ld/mmio 为高，则丢弃结果并取消匹配项，异页项保持。
    precondition: 响应按候选相位到达，PMP 在消费相位提供同一请求属性，历史包含同页多项、异页、异常和保护变体。
    observation: 顶层同时记录请求接受、响应字段、PMP 和后续 L2 接受；内部记录同页更新、取消及其他页保持。
    timing: 原始响应和结果消费分属不同沿，保护属性在结果消费沿取值，不得使用早一沿 PMP 代替。
    prohibited_side_effects: 被阻断翻译不得变成成功出站；异页项和无主响应不得误配；本地页复用不得伪装成多个独立外部回执。
    applicability: 当前翻译消费与保护抑制候选；地址、异常和 PMP 语义见 OPEN-ENCODING/OPEN-PROTOCOL。
    source: inputs/rtl/SentUnit.sv
    next_action: 后续阶段以相邻结果改变保护属性、同页多项和异页历史核对身份、物理地址和抑制。
  - id: R-CDP-L2-RESULT
    basis: inferred
    statement: 发送端结合共享过滤查询归属和物理行字段决定放行或抑制；候选放行条件为没有有效标签命中，或命中偏移的饱和计数不为 3。放行时输出 tag=`pTag[41:10]`、set=`pTag[9:0]`、vaddr=0、needT=0、source=0、pfSource=5'h10 和候选深度；只有过滤放行且 L2 接受，或过滤抑制时，才回收对应跟踪项。
    precondition: 存在可发送物理行及对应查询历史，过滤状态由已知训练或独立模型建立，L2 可独立施加 ready 停顿。
    observation: 顶层记录 pftReq valid/ready 和全部输出字段；内部记录查询归属、过滤结果、结果级推进、重新竞争和跟踪项释放。
    timing: 过滤查询接受沿 q 保存候选，q+1 采样响应并进入结果级，最早在 q+2 沿被 L2 接受；低 ready 时结果级不保持，候选可能撤销或换笔。被接受或依据合同抑制后才回收对应跟踪项。
    prohibited_side_effects: 未接受提议不得记作 L2 完成；过滤抑制不得泄露未放行请求；不同虚拟身份对应同一物理行时不得混淆回收。
    applicability: 本层过滤终局和 L2 移交；L2 填充、停顿容忍、字段语义和系统进度分别见 OPEN-PROTOCOL/OPEN-ENCODING。
    source: inputs/rtl/SentUnit.sv
    next_action: 后续阶段以独立输入映射和过滤历史逐字段核对请求，按实际握手结清或保留在途身份。
  - id: R-CDP-SRAM-ACCESS
    basis: inferred
    statement: 三组 64 行 SRAM 模型在测试 ack=1 时由测试口接管访问，读写行地址取 `addr_rd[5:0]`（7 位地址只使用低 6 位），写掩码仅在 selectedOH=1 时生效，hold 抑制写；读触发在下一周期把模型读值寄存到 rdata，无新读时保持旧值。功能窗口 ack=0 时元数据写优先并阻塞功能读。
    precondition: 功能或测试窗口已隔离，bank、地址和写入历史已知，数据使用可区分片段，覆盖掩码、首尾地址和相邻 bank/行。
    observation: 顶层记录测试地址、wdata、wmask、re/we、ack、selectedOH、array 和 rdata；内部记录实际功能读写、hold 和读回寄存。
    timing: 主时钟沿 n 捕获实际读地址和读触发，沿 n+1 将模型读值寄存到 rdata；功能读和测试读共用该读回寄存器，无新读时保持旧值。写掩码只更新选中片段，hold 抑制写；功能读与测试读回需分别取证。
    prohibited_side_effects: 旧读回不得当作新结果；零掩码、未选 bank 或 hold 期间不得被记作已写；测试访问不得污染无关坐标。
    applicability: 给定 SRAM 模型候选；物理宏和 DFT 合法模式见 R-CDP-DFT-DOMAIN。
    source: inputs/rtl/SRAMTemplate_322.sv
    next_action: 后续阶段按 bank/行/掩码/相位独立记账，并单列功能读与测试读回。
  - id: R-CDP-INGRESS-DOMAIN
    basis: open
    statement: L2 生产者的检测和两类训练事件合法域、允许突发、队列饱和时是否允许丢失以及动态 enable 义务尚未确定。
    precondition: 当前父实例真实非复位功能流，包含并发事件、满容量、已有事务和 enable 变化。
    observation: 顶层只能看尝试，缺少接受/拒收回执；需用内部提交和后继出队与生产历史对照。
    timing: 缺少禁发/重送时点、瞬时许可和吞吐约束；局部队列沿前容量规则仅作为候选。
    prohibited_side_effects: 未经合同确认的压力输入不得作为正常功能反例；合法已接纳事件不得归错 lane 或训练类型。
    applicability: OPEN-INGRESS 与 OPEN-BASELINE，影响检测和训练容量断言。
    source: inputs/rtl/CDPPrefetcher.sv
    next_action: 由 L2 负责人提供当前实例的事件产生、去抖、突发和 enable 合同，再用真实事件与内部接纳历史对账。
  - id: R-CDP-ENCODING
    basis: open
    statement: 当前版本的检测/训练源编码、地址域、上下文、保留值以及 L2 输出字段语义未获确认。候选实现将 L2 输出 vaddr、needT、source 置零，pfSource 置为 5'h10，并用 `{PA[47:12], VA[11:6]}` 生成物理行；这些固定值、裁剪位和折叠规则的消费者语义均需独立证据。
    precondition: 来自真实 L2 生产和消费的地址、事件类及模式历史，包含高位、边界对齐、碰撞和保留值。
    observation: 三向对照生产者编码、实际顶层和消费者读取；裁剪位在本边界不可恢复，不能用猜测补齐。
    timing: 需对齐检测/训练模式状态、请求地址拼装、接受沿和输出字段更新。
    prohibited_side_effects: 未导出位不可凭猜测补齐；规范未知的编码不得用于判错；消费者若依赖缺失字段必须保持缺口。
    applicability: OPEN-ENCODING 与 OPEN-BASELINE，影响身份、合法地址域和字段级独立 oracle。
    source: inputs/rtl/CDPPrefetcher.sv
    next_action: 由接口和架构负责人提供当前字段类型、编码表、消费者读取和上层重组证据。
  - id: R-CDP-PEER-TIMING
    basis: open
    statement: TLB 响应纪律、PMP 相位、L2 对停顿或候选改写的容忍、合法节奏下进度和取消边界尚未获得独立合同。四路检测/度数队列及过滤共享查询仲裁的公平性、优先级和等待上界同样缺少独立合同；本地轮转现象只作候选。
    precondition: 当前父实例真实 TLB、PMP、L2 参与，包含连续请求、停顿、miss、异常、同页并存、输出未接受、多 lane 同时有效和两方过滤查询竞争。
    observation: 顶层可见握手和输入到达；没有响应 ID、PMP valid 或 L2 完成，需要父级接受/响应同拍记录、内部仲裁授予序列/上次授予、等待项和内部请求归属。
    timing: 外部超时、响应顺序、重试上界、停顿约束、内部仲裁顺序/等待上界和业务完成期限均待定；本地候选相位不能替代系统合同。
    prohibited_side_effects: 仅提议、无主或过期响应、内部回收不得计作外部完成；未确认期限不得判及时、超时或无饥饿。
    applicability: OPEN-PROTOCOL 与 OPEN-BASELINE，影响匹配、死等、重试、内部仲裁公平性、L2 双边一致性和端到端完成判定。
    source: inputs/rtl/SentUnit.sv
    next_action: 由 TLB/PMP、L2 及仲裁接口负责人提供对端与公平性合同、同版本父层波形，确定相位、取消、优先级和进度条件。
  - id: R-CDP-RESET-EPOCH
    basis: open
    statement: 系统应明确在途事务的跨复位隔离、未复位有效历史的排出、首次共享查询竞争和恢复服务窗口；当前 RTL 中 DetectPipeline、共享过滤仲裁上次授予与顶层 `ftQueryChosen`、以及部分 VPN/过滤流水 valid 不由顶层 reset 清除，因此这些历史必须在合同和观察中单列。
    precondition: 复位前已有接受请求和内部在途候选，复位后建立不同身份的新历史；外部旧响应在合同确认前保持静默。
    observation: 外部看复位、TLB/L2 接受和新响应；共享上次授予、归属及无显式复位的流水级需内部或父级观测，缺少跨代 ID。
    timing: 本地近端清除和候选扫表见 R-CDP-RESET-LOCAL；系统恢复最早时点、首次竞争优先级和重发时点待合同。
    prohibited_side_effects: 旧翻译不得配入新代；复位前历史不得导致新代误发；控制器已发 reset 或无效载荷清零不得代替隔离证据。
    applicability: OPEN-RESET，影响首次竞争、时序和跨复位义务。
    source: inputs/rtl/CDPPrefetcher.sv
    next_action: 由集成方提供复位协议、旧响应清空和重新发送条件，并在真实在途复位中核对新旧身份。
  - id: R-CDP-DFT-DOMAIN
    basis: open
    statement: 功能与 MBIST 是否允许重叠、合法 bank/地址/选择序列、旁路及物理 SRAM 时钟/保持义务需要控制器和宏合同。
    precondition: 模型内测试读写使用已知数据和隔离窗口；物理实现和模式切换必须符合该配置的独立约束。
    observation: 顶层可按候选相位读出模型数据；宏旁路、辅助时钟、控制器完成和功能并发保护缺少可信观察路径。
    timing: 窗口开始/退出、读写冲突、hold 释放和物理宏时序均待 DFT 定义。
    prohibited_side_effects: 未消费的模型侧带不得声称实现旁路或时钟切换；旧读回或测试覆盖期间的屏蔽功能写不得计作成功。
    applicability: OPEN-DFT 与 OPEN-BASELINE，影响模型结论的集成适用范围。
    source: inputs/rtl/SRAMTemplate_322.sv
    next_action: 由 DFT 和存储负责人提供控制器合同、物理宏规格和连接，在适用层记录隔离、地址、位宽和完成证据。
checkpoints:
  - id: CP-CDP-RESET-LOCAL
    requirement: R-CDP-RESET-LOCAL
    stimulus: 在隔离功能窗口建立不同身份的旧 TLB 接受和内部在途项，并设空闲复位对照；入口和旧响应静默，扫表窗口保持 ack=0、hold=0。
    observation: 逐沿记录 reset、TLB/L2 valid 与接受，以及内部队列有效、过滤响应 valid、扫表行号、写掩码、功能读就绪、检测/VPN/过滤流水 valid 与共享仲裁上次授予。
    comparison: 以旧/新输入身份和实际接受历史检查隔离；本地清除、64 沿扫表和饱和 bank 行为先按候选刻画，系统恢复由独立合同判定。
    completion: 记录扫表遍历和每行实际写，单独核对最后一行与功能读恢复；无法识别的内部历史保留观察缺口。
  - id: CP-CDP-DETECT-ADMIT
    requirement: R-CDP-DETECT-ADMIT
    stimulus: 使用可区分的 512 位原始缓存行和生产事件，覆盖使能开关、积压、0/1/至少 2 空位及满时同拍出队；无生产依据的压力单独标记。
    observation: 同沿记录四路 valid、enable、hit、深度、来源和两半数据，以及内部物理写、指针、逻辑提交和有效授予后队头。
    comparison: 从原始输入独立拆低高 256 位，与每路已提交清单逐项比较；低半写但未提交不得增加接纳数。
    completion: 消费已提交半行，核对关闭入口时旧项仍可退出、空时无误出、被拒身份无新增有效出队。
  - id: CP-CDP-TRAIN-ADMIT
    requirement: R-CDP-TRAIN-ADMIT
    stimulus: 使用各自合法生产历史和可区分字段，覆盖空、沿前满且同拍出队、非满同沿入出及关闭入口后的积压。
    observation: 记录两个 valid-only 输入、两条 FIFO 的 do_enq/do_deq、消费者接收及沿前容量，并按实际组包字段对账。
    comparison: 每支用独立输入历史比较有效队头身份、保序和字段；满时拒收、空无旁路先按候选刻画。
    completion: 已提交项逐笔取走或由适用复位取消，检查无凭空队头、重复或跨队列消费。
  - id: CP-CDP-DETECT-SLOTS
    requirement: R-CDP-DETECT-SLOTS
    stimulus: 以已提交半行和可追踪训练为前提，使用原始字节中不同的 64 位槽及边界配对，并改变单一位、有效性和热度条件。
    observation: 在取数、查回和候选边沿记录 lane、槽号、完整槽字、索引、有效/热度、候选地址和深度；顶层 TLB 请求仅补充结果。
    comparison: 槽切分由源字节产生，禁止从候选反填；地址高位、折叠、资格和深度计算等待独立规格后作正式判定。
    completion: 每个有效槽归为形成候选或有据抑制，并检查邻槽无误配；不可见槽保持未证明。
  - id: CP-CDP-DEGREE-COMMIT
    requirement: R-CDP-DEGREE-COMMIT
    stimulus: 源于已识别检测候选，建立 0、1、2、至少 3 空位及非空并发/回绕，空态作为负对照。
    observation: 内部逐沿记录候选物理写、地址、深度、指针提交、实际仲裁授予和出队；全空只检查 valid。
    comparison: 用来源槽和独立字节步长算术对账有效项与顺序；具体步长、截断和仲裁优先级需独立依据后判定。
    completion: 已提交项到达合法出队或取消；部分写无新增可出队项；送达发送端与实际分配分开记录。
  - id: CP-CDP-VPN-TRAIN
    requirement: R-CDP-VPN-TRAIN
    stimulus: 以实际接受的有效队头构造新标签、新子项、重复、同索引异标签和同标签竞争。
    observation: 记录 FIFO 取走、流水身份、索引/标签、分配类别、目标 way、训练标志和 trainReq valid。
    comparison: 从输入历史跟踪不同事件，独立合同到位后比较训练资格、冲突和目标 way；候选索引/标签仅用于关联。
    completion: 区分仍受阻、已提出更新、实际写和刷新覆盖，禁止用提议证明条目可读或异标签必阻塞。
  - id: CP-CDP-VPN-STATE
    requirement: R-CDP-VPN-STATE
    stimulus: 从已知训练构造命中、无效、异索引和刷新前后历史，覆盖阈值边界与单变量差异。
    observation: 记录沿前有效请求、实际写和沿后组合查询的主/子索引、标签、有效与热度；查询无请求回执。
    comparison: 用独立训练账本检查地址身份和不相关项，阈值、引用/热度政策、替换和刷新覆盖待独立依据后判定。
    completion: 对每笔提议记录实际写、被覆盖或无法判定，并按前后状态复核；无内部观察时仅保留间接线索。
  - id: CP-CDP-FILTER-TRAIN
    requirement: R-CDP-FILTER-TRAIN
    stimulus: 依据同一物理需求和驱逐历史建立标签命中、未命中、已用/未用及不同偏移/way 对照，三个 bank 在功能窗口已知。
    observation: 记录训练取走、查询返回、写提议、trainFire、元数据和计数 bank 实际写，跟踪标签、组、偏移、目标 way 和邻偏移。
    comparison: 由输入需求/驱逐身份选择对照，计数增减、饱和、初始化和分配政策取得独立定义后比较完整字和非目标位。
    completion: 每笔训练归类为无写、已写或被阻断，并核对无关 way、偏移和 bank 未发生副作用。
  - id: CP-CDP-FILTER-QUERY
    requirement: R-CDP-FILTER-QUERY
    stimulus: 建立训练/发送单方、双路竞争、bank 未就绪、训练写阻塞、连续接受及复位后单请求历史。
    observation: 记录两方 valid/ready、共享仲裁选择、表响应 valid、归属、数据屏蔽和消费，顶层请求/接受仅补充后续行为。
    comparison: 用接受历史核对归属和下一拍响应，分别检查阻塞与响应共存；首次竞争和等待保证待合同确认。
    completion: 每个已接受查询恰好消费或明确取消一次，检查无无主、重复、跨方响应。
  - id: CP-CDP-SEND-ALLOC
    requirement: R-CDP-SEND-ALLOC
    stimulus: 以不同虚拟行、同页不同行、重复行、接近满、满载和同拍回收建立历史，保留可区分的候选深度。
    observation: 内部记录度数出队、free 索引、valids、vTag、深度、TLB 请求和外部接受；顶层端口仅作补充。
    comparison: 用独立虚拟行集合核对去重和空位准入；满时同拍释放及溢出压力是否生产合法另列。
    completion: 每个候选归为已分配、重复、满或观察不足；已分配项后继接受/回收结清，未分配项不得产生翻译义务。
  - id: CP-CDP-TLB-REQUEST
    requirement: R-CDP-TLB-REQUEST
    stimulus: 在已分配有效项上施加 ready 持续停顿、单拍接受、接受沿换入、同页多行和异页候选。
    observation: 顶层记录 req valid/ready、50 位 vaddr 和 isPrefetch；内部记录仲裁授予、暂存装入、同页阻挡和请求身份。
    comparison: 以独立地址历史和握手规则比较接受时刻与载荷保持；本地相位和固定标志先按候选刻画。
    completion: 每个提出项最终接受或被明确阻挡；停顿期间不得推进接受历史，无主响应不得结清请求。
  - id: CP-CDP-TLB-MISS-RETRY
    requirement: R-CDP-TLB-MISS-RETRY
    stimulus: 在请求接受后的候选相位注入同页/异页 miss，覆盖首次标记、计数门槛、重试后再 miss 和恢复。
    observation: 记录请求接受、原始 miss、延迟页历史、retryEn、retryTimer、valids、再提议及外部接受。
    comparison: 用独立请求身份和页匹配关系核对 miss 归属、retryTimer 到 10 的候选资格和再次 miss 取消；系统最大重试时间与响应纪律待合同确认。
    completion: 每个 miss 归为标记、取消、忽略或观察不足，检查无错误成功、异页误取消和重复释放。
  - id: CP-CDP-TLB-RESULT-PMP
    requirement: R-CDP-TLB-RESULT-PMP
    stimulus: 注入同页多行、异页、非 miss、miss、加载异常、PBMT 和 PMP 组合，并改变相邻拍 PMP 属性。
    observation: 顶层记录请求接受、响应字段、PMP 和后续 L2 接受；内部记录匹配项、物理行更新、取消和其他页保持。
    comparison: 用独立页/行算术核对 `{PA[47:12], VA[11:6]}`、消费相位、异常/PBMT/PMP 阻断和同页各项更新；无 ID 时按已接受请求历史建立归属。
    completion: 每个响应归为更新、抑制、重试或观察不足，检查被阻断项无出站、异页无误配、物理槽复用身份清晰。
  - id: CP-CDP-L2-RESULT
    requirement: R-CDP-L2-RESULT
    stimulus: 用同组不同 tag、匹配计数边界、过滤抑制和 ready 停顿建立可区分的发送历史。
    observation: 记录内部过滤归属、结果级推进、跟踪项释放和顶层 pftReq valid/ready 及全部字段。
    comparison: 由独立输入映射和过滤历史生成 tag/set/depth，核对 vaddr/needT/source 为零、pfSource=5'h10 的候选语义；停顿恢复按独立身份集合结清，具体仲裁顺序和旁带语义待合同确认。
    completion: 每个跟踪项归为 L2 接受、有据抑制或未决；检查无重复发送、错误字段和无关项释放。
  - id: CP-CDP-SRAM-ACCESS
    requirement: R-CDP-SRAM-ACCESS
    stimulus: 三组 bank 分别覆盖首尾/相邻行、全掩码、交错掩码、零掩码、相邻 bank/行和读写间隔，功能与测试窗口隔离。
    observation: 记录测试口和内部功能访问的 bank、地址、读写、掩码、hold、实际写及候选相位读回。
    comparison: 用独立 bank/行/片段账本计算期望，比较整字和非目标片段；功能读与测试读回分开。
    completion: 所有已写坐标按历史读回或保留未决，检查旧读回、hold 和无关坐标不产生副作用。
  - id: CP-CDP-INGRESS-DOMAIN
    requirement: R-CDP-INGRESS-DOMAIN
    stimulus: 从真实 L2 生产者历史采集合法突发、并发、满容量、enable 变化和可能重送；压力探针单独标记。
    observation: 对照顶层尝试与内部队列提交、容量和消费，保存生产者同拍来源。
    comparison: 仅用独立生产者合同判断允许丢失、保持和重送；无合同时只记录实际事件和缺口。
    completion: 取得合同后逐项归为已接受、允许拒绝或未决，不把非法探针作为正常功能反例。
  - id: CP-CDP-ENCODING
    requirement: R-CDP-ENCODING
    stimulus: 从真实生产与消费历史采集地址、来源、深度、上下文、保留值、边界对齐和碰撞样本。
    observation: 三向核对生产者编码、顶层端口和消费者读取，标记每个裁剪字段及固定值。
    comparison: 用独立编码表和地址示例判断，不从 RTL 常量反推规范，也不以缺失字段补齐期望。
    completion: 已确认字段逐项比较；未确认语义保持 OPEN，并记录对身份、地址和过滤判据的影响。
  - id: CP-CDP-PEER-TIMING
    requirement: R-CDP-PEER-TIMING
    stimulus: 在当前父实例采集连续 TLB/PMP/L2 请求、停顿、miss、异常、同页并存、输出未接受、取消窗口，以及多 lane 度数/检测持续积压和两方过滤查询竞争。
    observation: 保存同拍顶层握手、响应到达、父级接受、内部仲裁授予序列/等待时长及内部请求身份，区分接受与完成。
    comparison: 用独立对端与公平性合同判断响应纪律、PMP 相位、L2 停顿、进度、取消、内部仲裁优先级和等待上界；本地 RTL 相位及轮转现象只作候选。
    completion: 每个父级事务按合同结清或标为观察不足；缺少系统波形、期限或公平性合同时保持 OPEN，不判定无进展、无饥饿或完成。
  - id: CP-CDP-RESET-EPOCH
    requirement: R-CDP-RESET-EPOCH
    stimulus: 在存在已接受请求和内部在途候选时施加系统复位，复位后建立不同代的新请求；另设空闲复位和静默旧响应对照。
    observation: 记录复位沿、旧/新请求接受、TLB/L2 响应、共享查询归属及内部有效历史，按代区分。
    comparison: 用独立复位协议判断旧响应静默、首次竞争、重新发射和恢复窗口；无跨代 ID 时保留归属缺口。
    completion: 旧代义务逐项取消或确认不再影响新代，新代可恢复推进；缺少系统合同或观察时保持 OPEN。
  - id: CP-CDP-DFT-DOMAIN
    requirement: R-CDP-DFT-DOMAIN
    stimulus: 从真实 DFT 模式合同取得可并发性、访问、选择和模式切换规则后，用不同 bank、窗口和阵列对象作对照。
    observation: 记录控制器选择、物理宏时钟/侧带、访问地址/掩码及完成；模型读回只作补充。
    comparison: 由控制器、宏规格和连接确定隔离、旁路与完成，模型未消费侧带不得作为功能证据。
    completion: 取得适用窗口、访问和完成证据后关闭；缺少物理行为证据时保持 OPEN。
```


## 规格与来源复核

本轮输入盘点为 `document_mode=derive` 且 `documents={}`，没有启动时提供的独立规格文本，因此不补造逐行来源映射，也不将当前 RTL、上一轮只读交付或本文件自身标为 `confirmed`。复核范围覆盖当前闭包 25 个 RTL 文件、`ut_project/results/input_inventory.json`、`previous_project` 只读设计规格及本文件全部 8 个行为族、20 条 requirement 和 20 个 checkpoint；上一轮工程仅用于交叉检查 ID、行为边界与残余是否被遗漏，不提供本轮正确性信用。

| 行为族 | 已关联 requirement | 对应 checkpoint | 来源复核结论 |
| --- | --- | --- | --- |
| `G-CDP-INGRESS` | `R-CDP-DETECT-ADMIT`、`R-CDP-TRAIN-ADMIT`、`R-CDP-INGRESS-DOMAIN` | 同名 `CP-CDP-*` | 入口门控、沿前容量、物理写/逻辑提交/出队分离；合法突发与允许丢失仍为 open。 |
| `G-CDP-DETECT` | `R-CDP-DETECT-SLOTS`、`R-CDP-DEGREE-COMMIT`、`R-CDP-VPN-STATE`、`R-CDP-ENCODING`、`R-CDP-PEER-TIMING` | 同名 `CP-CDP-*` | 四槽候选、度数队列和仲裁均有归属；多 lane 公平性与等待上界已补入 open 的 peer-timing。 |
| `G-CDP-VPN` | `R-CDP-TRAIN-ADMIT`、`R-CDP-VPN-TRAIN`、`R-CDP-VPN-STATE`、`R-CDP-ENCODING` | 同名 `CP-CDP-*` | 训练取走、更新提议、实际写、刷新覆盖与组合查询分开；替换和热度政策未确认。 |
| `G-CDP-FILTER` | `R-CDP-FILTER-TRAIN`、`R-CDP-FILTER-QUERY`、`R-CDP-ENCODING`、`R-CDP-RESET-EPOCH`、`R-CDP-PEER-TIMING` | 同名 `CP-CDP-*` | 训练压缩、饱和、共享查询归属和首次竞争已纳入；过滤政策及公平性保持 open。 |
| `G-CDP-TRANSLATE` | `R-CDP-SEND-ALLOC`、`R-CDP-TLB-REQUEST`、`R-CDP-TLB-MISS-RETRY`、`R-CDP-TLB-RESULT-PMP`、`R-CDP-PEER-TIMING`、`R-CDP-ENCODING` | 同名 `CP-CDP-*` | 本地分配、请求握手、miss 重试、响应/PMP 与回收分别可观察；TLB/PMP 相位和字段语义未确认。 |
| `G-CDP-L2` | `R-CDP-FILTER-QUERY`、`R-CDP-L2-RESULT`、`R-CDP-ENCODING`、`R-CDP-PEER-TIMING` | 同名 `CP-CDP-*` | 过滤终局、L2 握手、字段和停顿分开；无填充完成口，消费者语义和进度保持 open。 |
| `G-CDP-SRAM` | `R-CDP-SRAM-ACCESS`、`R-CDP-DFT-DOMAIN`、`R-CDP-RESET-LOCAL` | 同名 `CP-CDP-*` | 模型读写、掩码、读回和扫表可观察；物理宏、侧带及合法 DFT 并发仍为 open。 |
| `G-CDP-RESET` | `R-CDP-RESET-LOCAL`、`R-CDP-RESET-EPOCH`、`R-CDP-PEER-TIMING`、`R-CDP-DFT-DOMAIN` | 同名 `CP-CDP-*` | 本地清除、64 沿扫表、未显式复位历史及跨代恢复均单列；系统隔离与恢复窗口未确认。 |

交叉复核发现并修正一处归属遗漏：四路检测/度数队列及过滤共享查询的仲裁公平性、优先级和等待上界此前只散落在局部 applicability/comparison，未显式纳入 `R-CDP-PEER-TIMING`，且 `G-CDP-DETECT` 未引用该要求。现已扩展 `R-CDP-PEER-TIMING` 与 `CP-CDP-PEER-TIMING` 的合法竞争、观察序列和完成义务，并把该要求加入 `G-CDP-DETECT`；由于没有独立公平性合同，该部分保持 `open`，不能由本地轮转现象自证。

复核结果为：8 个行为族覆盖全部 20 条 requirement，每条 requirement 恰有一个 checkpoint，20 个 checkpoint 均回到其 requirement；其中 15 条为 `inferred`、5 条为 `open`、0 条为 `confirmed`。当前仍未确认的来源限制包括 `OPEN-BASELINE`、`OPEN-INGRESS`、`OPEN-ENCODING`、`OPEN-PROTOCOL`、`OPEN-RESET`、`OPEN-DFT`，以及本轮尚未执行动态构建/测试/覆盖的 `OPEN-DYNAMIC`；这些缺口不被本阶段结构检查关闭。由于没有原始文本输入，逐行映射不适用；若后续提供独立规格，应重新执行来源逐行映射并更新受影响的 requirement、checkpoint 与状态。
