
# DCacheWrapper 设计规格

## 范围与来源

本次 DUT 为 `DCacheWrapper`（工作区 RTL `DCacheWrapper/DCacheWrapper.sv`，顶层模块 `DCacheWrapper`，文件清单 `DCacheWrapper/filelist.f`）。`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，所以本规格的行为要求全部由当前 RTL、Chisel 源码与工作区既有分析文档（`design__*.md`、`verification__*.md`，2026-10-25/2026-11-16 基线）推导；在取得设计 owner 确认前，`basis` 只使用 `inferred` 或 `open`，不作为独立正确性证明。

当前 RTL 为 CIRCT `firtool-1.162.0-param` 生成（本次核对日期 2026-12-25）。`DCacheWrapper.sv` 模块端口在 46-904 行，内部唯一实例 `DCache dcache` 在 1221-2079 行；wrapper 自身唯一的时序逻辑是 42 组 perf 两级寄存器（声明 948-1031 行，`always @(posedge clock)` 1032-1117 行，输出赋值 2080-2121 行，共 84 个 6 位寄存器），**没有 reset 分支**。对 `DCacheWrapper.sv` 与 `DCache.sv` 的实测结果如下：

| 项 | 当前 RTL 实测 | 既有分析文档（2026-10-25） | 处理 |
|---|---|---|---|
| wrapper 对外端口数 | 857（437 输入 + 420 输出） | 861 | 以当前 RTL 实测为准，差异列为 R-BASELINE-CONFLICT |
| DCache 实例端口数 | 857（437 输入 + 420 输出），名称与方向逐项对照一致 | 861 | 当前 wrapper 与 DCache 端口数完全相同 |
| 同名直连 | 779（含 clock/reset 与 302 个 bore/SRAM 直连端口） | 766 | 重新自动提取核对 |
| 改名端口 | 36：`auto_spec_fabric_source_out_*` → `auto_dcache_spec_fabric_source_out_*`（3 组 candidate + 3 组 resolve） | 53（14 cacheCtrlOpt + 39 spec fabric） | 当前 RTL 无 `auto_uncache_in_*`、`cacheCtrlOpt`、`committed_*` 端口，列为 open |
| perf 连接 | 42：DCache `.io_perf_N_value(_dcache_io_perf_N_value)`，再经两级寄存器输出到 `io_perf_N_value` | 42 | 一致，但两级寄存器无复位 |
| 其他新增端口 | 302：22 个 `boreChildrenBd_bore_*`（18 入/4 出）+ 280 个 `sigFromSrams_bore_*`（全输入） | 未单列 | 当前基线新增同名直连，需 owner 确认 |

## 端口、时钟与复位

- **时钟与复位**：wrapper 只有 1 个 `clock` 输入与 1 个 `reset` 输入（各 1 位），在 `DCacheWrapper.sv:1222-1223` 直接连到唯一 DCache 实例；没有其他 wrapper 级时钟或复位端口。`sigFromSrams_bore_*_ram_aux_clk`、`ram_aux_ckbp`、`cgen` 是外部 SRAM 宏 sideband 输入，直连 DCache，不驱动 wrapper 逻辑。DCache 侧复位为高有效异步复位（例如 `DCache.sv:13998` 的 `always @(posedge clock or posedge reset)`），wrapper 原样透传；wrapper 的 42 个两级 perf 寄存器只有 `always @(posedge clock)`，没有 reset 分支。
- **接口方向与位宽**：87 个非 perf 外部端口组共 815 个端口，按功能分组如下；总计 437 输入 + 420 输出 = 857 端口，与 `DCache.sv` 端口数、方向、位宽逐项相同。

| 端口组 | 总数 | 输入 | 输出 | 位宽/说明 |
|---|---:|---:|---:|---|
| `clock`、`reset` | 2 | 2 | 0 | 各 1 位 |
| `auto_client_nodes_out_0_*` | 39 | 17 | 22 | A/B/C/D/E 五通道；data 256 位、address 48 位、source 6 位、sink 10 位、user_vaddr 44 位、user_alias 2 位 |
| `auto_client_nodes_out_1_*` | 39 | 17 | 22 | 同通道 0 |
| `auto_dcache_spec_fabric_source_out_*` | 36 | 3 | 33 | 3 组 candidate（ready 入，valid/vaddr 50/paddr 48/grow 2/id 4/alias 50/prefetch 1/channel 2 出）+ 3 组 resolve（valid/id 4/commit 出） |
| `io_lsu_load_0/1/2_*` | 78 | 39 | 39 | 3 lane × 26 字段；req mask 16 位、vaddr 50 位、resp data 128 位、mshr_id 4 位 |
| `io_lsu_store_*` | 11 | 6 | 5 | req data 512 位、mask 64 位、addr 48 位、vaddr 50 位；hit/replay 响应各含 id 6 位 |
| `io_lsu_atomics_*` | 18 | 8 | 10 | req amo_data/amo_cmp 128 位、amo_mask 16 位、addr 48 位；resp data 128 位 |
| `io_lsu_forward_*` | 252 | 33 | 219 | D_{0..2}_{0,1} 六组各 22 字段 + mshr_{0..2} 各 38 字段 + mshrStData_{0..2} 各 2 字段 |
| `io_lsu_loadWakeup_0/1_*` | 4 | 0 | 4 | valid + mshrId 4 位 |
| `io_lsu_release_*` | 2 | 0 | 2 | valid + paddr 48 位 |
| `io_cmoOpReq/Resp_*` | 8 | 4 | 4 | opcode 3 位、address 64 位；resp denied/corrupt |
| `io_error_*` | 4 | 0 | 4 | valid + errorPaddr 48 位 + severity 2 位 + errorSource 1 位 |
| `io_l2_hint_*` | 4 | 4 | 0 | 2 组 valid + sourceId 4 位 |
| `io_l2_pf_store_only` | 1 | 1 | 0 | 1 位 |
| `io_prefetch_*` | 5 | 4 | 1 | req valid/ready、paddr 48 位、vaddr 50 位、pf_source_value 3 位 |
| `io_wfi_*` | 2 | 1 | 1 | wfiReq/wfiSafe 各 1 位 |
| `io_l1Miss`、`io_mshr_store_empty` | 2 | 0 | 2 | 各 1 位 |
| `io_pf_ctrl_0/1_*` | 4 | 0 | 4 | enable/confidence 各 1 位 |
| `io_sms_agt_evict_*` | 2 | 0 | 2 | valid + vaddr 50 位 |
| `io_perf_0..41_value` | 42 | 0 | 42 | 各 6 位，两级寄存器输出 |
| `boreChildrenBd_bore_*` | 22 | 18 | 4 | 2 组 SRAM bore；array/all/req/ack/writeen/readen/be/addr/indata/outdata，宽 88/86 位 |
| `sigFromSrams_bore_*` | 280 | 280 | 0 | 40 bank × 7 个 SRAM sideband（hold/bypass/bp_clken/aux_clk/aux_ckbp/mcp_hold/cgen），各 1 位 |

- **握手与无握手边界**：存在 valid/ready 的接口为 LSU load（3 lane）、store、atomics 的请求通道、CMO req/resp、prefetch req、L2 A（valid 出/ready 入）、B（ready 出/valid 入）、C（valid 出/ready 入）、D（valid 入/ready 出）、E（ready 入/valid 出）、spec candidate（valid 出/ready 入）。load 响应仅有 bits 输出、无 valid/ready 端口；store hit/replay 与 atomics resp 为 valid-only 事件（无 ready）；resolve 只有 valid/id/commit 输出，无 ready 输入；当前 RTL 无 `committed_*` 输入。`io_error_*`、`io_lsu_loadWakeup_*`、`io_lsu_release_*`、`io_l1Miss`、`io_mshr_store_empty`、`io_pf_ctrl_*`、`io_sms_agt_evict_*`、`io_perf_*` 无 ready 握手；不得为这些端口虚构握手义务。
- **上下游责任**：上游为 LSU（3 条 load lane、store、atomics）、CMO 发起方、预取、WFI 与 L2 hint；下游为两条 TileLink L2 通道（0/1 各 A/B/C/D/E）及 SRAM 宏 bore 接口。wrapper 不包含 Uncache/仲裁/flush/drain/第三条 L2 通道，唯一自有逻辑是 42 个 perf 两级寄存器；其余均为 1:1 直连或改名连接。

## 责任边界

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| 端口映射完整性 | 当前 `DCacheWrapper.sv` 实例化文本与 `DCache.sv` 端口列表；本层保证唯一 DCache 实例的连接完整性 | R-PORTMAP-EXTERNAL, R-PORTMAP-INSTANCE | 分类需 owner 确认；不证明 DCache 内部功能 |
| 基线冲突（未分类来源留项） | 当前 RTL 与既有文档 `design__functional-points-dcache-wrapper.md`/`verification__dcache-wrapper-20261025.md` 对比；本层登记版本差异 | R-BASELINE-CONFLICT | 旧文档 WFP-001 的 861 端口、WFP-002 的 cacheCtrlOpt→uncache 14 改名、WFP-003 的 committed_* 输入在当前 RTL 中不存在；权威基线与 cache-control 入口由用户/owner 确认，确认前不归入任何已验证行为族 |
| 地址字段域 | 当前 wrapper 端口与 `MissEntry.sv` 赋值；本层按语义域核对地址宽度 | R-ADDR-DOMAIN | user_vaddr/user_alias/paddr 协议语义需 owner 确认 |
| spec fabric 改名透传 | 当前 `DCacheWrapper.sv`；本层保证 36 个改名端口值与时序不变 | R-RENAME-SPEC | candidate 握手、resolve 与空闲值合同待 owner 确认 |
| load 路径回放 | 当前 `DCache.sv` 与既有功能点；本层负责 3 lane load 请求/响应、冷 miss 到 refill 重放的边界保真 | R-LOAD-HIT, R-LOAD-MISS-REFILL | 独立内存行模型 expected 需在后续阶段提供 |
| store/atomic/CMO 路径回放 | 当前 `DCache.sv` 与既有功能点；本层负责 store/atomics/CMO 请求、响应与 A/D/C 事务的边界保真 | R-STORE-PATH, R-ATOMIC-PATH, R-CMO-PATH | 独立内存/协议模型与已知缺陷归因需在后续阶段提供 |
| probe/evict 路径回放 | 当前 `DCache.sv` 与既有功能点；本层负责 B/C/E 通道 probe/release 生命周期边界保真 | R-PROBE-ACK, R-VICTIM-EVICT | 独立 TileLink 合同核对需在后续阶段提供 |
| 错误上报回放 | 当前 `DCache.sv` 与既有功能点；本层负责 denied/corrupt 错误的 `io_error_*` 与响应错误位透传 | R-ERROR-PROP | errorPaddr/severity/errorSource 映射与上报时序待 owner 合同 |
| 双 L2 通道选择与身份 | 当前 `DCacheWrapper.sv` 与既有功能点；本层负责通道 0/1 选择、source/sink 与字段保持 | R-DUAL-CHANNEL | 通道选择位与 source/sink 语义待独立合同确认 |
| 预取/hint/WFI/agent 路径透传 | 当前 `DCacheWrapper.sv` 端口与既有功能点；本层负责 prefetch、l2_hint、pf_store_only、pf_ctrl、sms_agt_evict、wfi 端口直连与握手保持 | R-PREFETCH-HINT, R-WFI-PATH | prefetch 过滤、hint 优先级、pf_ctrl/agent evict 语义与 wfi 合同待 owner 确认 |
| LSU forward/wakeup/release sideband | 当前 `DCacheWrapper.sv` 端口与既有功能点；本层负责 forward/wakeup/release/l1Miss/mshr_store_empty 端口直连与身份保持 | R-LSU-FORWARD, R-LSU-EVENT | 消费方合同与 forward 字段语义待 owner 确认 |
| perf 两级寄存 | 当前 `DCacheWrapper.sv`；本层负责 42 个 perf 输出的两级寄存器结构 | R-PERF-LATENCY | 两级延迟设计承诺、复位值假设与内部 perf 源需独立确认 |
| 复位与空闲边界 | 当前 `DCacheWrapper.sv` 与既有层次文档；本层负责复位/时钟连线与空闲输出边界 | R-RESET-SCRUB-IDLE | 清扫周期数与复位生效沿需独立确认 |
| 时钟复位边界 | 当前 `DCacheWrapper.sv` 端口与直连关系 | R-CLOCK-RESET | 单时钟/复位边界与 SRAM aux clock 端口归属待 owner 确认 |
| SRAM bore 边界 | 当前 `DCacheWrapper.sv` 端口与直连关系 | R-BORE-SRAM | SRAM 宏协议、时序与 bank 语义待 owner 确认 |
| Uncache/DCache 仲裁、flush/drain、CSR/中断、第三条 L2 通道 | 当前 `DCacheWrapper.sv` 无相应实例或状态机 | 不设本层要求 | 由 MemBlock 或对应子块承接；不属于本 DUT 缺陷 |

## 主要风险与未决项

1. 基线漂移：既有文档的 861 端口、53 改名（含 14 个 cacheCtrlOpt 到 uncache）与 3 个 committed 输入在当前 RTL 中不存在；当前为 857 端口（437 输入 + 420 输出）、36 改名、无 committed 输入、新增 302 个 bore/SRAM 直连端口（22 boreChildrenBd + 280 sigFromSrams）。必须由用户/设计 owner 确认权威基线，不能为迎合旧文档擅改要求。
2. 无独立规格输入：`document_mode=derive` 且 `documents={}`，当前所有 expected 只能先保持 inferred/open；独立 oracle 必须来自后续阶段建立的软件模型/协议检查，不能照抄 RTL。既有分析文档是历史基线的派生文档，不是 owner 签核规格。
3. 观察精度：只使用公开端口，不启用 VPI 或内部信号配置；内部 `_dcache_io_perf_N_value`、DCache 内部 perf 源、队列/阵列状态不可直接观察。wrapper perf 两级延迟可从静态结构确认，但“公开事件到输出的 2 拍延迟”与“复位后立即为 0”都不是当前公开端口可直接证明的合同。
4. perf 复位缺口：`DCacheWrapper.sv:1032-1117` 的 42 组两级寄存器没有 reset 分支（仅在 `ENABLE_INITIAL_REG_`/随机初始化块中赋值）；wrapper 输出在 reset 断言时不会由 wrapper 清零，只能等待 DCache 源值经 2 个时钟沿传播。必须由 owner 确认这是否为设计承诺。
5. 已知缺陷继承：既有文档记录 `MQ-STORE-MERGE-DATA-PENDING`（同一 cache line 第二笔部分 store 合并丢字节），若在当前基线复现必须保留严格 FAIL/xfail 并归因，不得当作 PASS。
6. 复位清扫：既有文档称复位释放后需 256 拍逐 set 清扫，当前 RTL 未独立核对；清扫完成前不发起功能事务，周期数待确认。
7. SRAM/bore 合同缺失：302 个 bore/SRAM 直连端口的方向/位宽/连接已核对，但 SRAM 宏读写时序、bank 语义和边带信号合同未提供，保持 open。

## 覆盖目标

- 功能覆盖：wrapper 语义组（portmap/baseline-conflict/addr-domain/rename-spec/load/store-atomic-cmo/probe-evict/error/dual-channel/prefetch/lsu-sideband/perf/reset-idle/iface）；所有 active 场景必须在真实 native DUT 上执行并完成独立比较，场景标签和 bin 命中本身不算验证信用。
- 结构覆盖：端口映射检查必须达到 857 端口 / 437 输入 + 420 输出、857 条实例连接 = 779 identity + 36 rename + 42 perf wire、重复和悬空连接均为 0，并输出可审计的提取结果。
- 原生覆盖：`ut_line_coverage=true`（见 `.ucagent/runtime_config.json`）。按当前 `CoverageInfo` 的签名全量结果报告 line/branch/toggle 与功能组，逐项区分缺要求、缺用例、缺观察、配置/工具限制与有依据的不适用；不得删 bin、降低 goal、缩小交叉或扩大排除范围来取得绿色结果。必验缺口未关闭时保持 INCOMPLETE。
- 任务未要求所有指标 100%；目标是在约定范围内完成真实比较并如实披露残余。

## 退出约定

- 硬件通过要求：所有 active 场景在当前签名全量运行中真实执行并通过独立 oracle 比较，无 FAIL/ERROR/UNCERTAIN；约定覆盖目标达到；必验缺口关闭或有独立依据的不适用结论；已知缺陷保持如实归因。只有满足这些条件才可声明约定范围内的硬件通过。
- 报告交付：若存在 open/deferred 场景（例如 R-BASELINE-CONFLICT、cacheCtrl 入口缺失、perf 复位/延迟未确认、SRAM bore 合同缺失、已知缺陷、未关闭覆盖缺口），允许交付明确披露未完成范围的验证报告；报告必须列出缺口、影响、承接方、下一动作，并保持 FAIL/INCOMPLETE 判定，不得把工作流完成或报告交付表述为硬件通过。
- 本阶段（DUT 功能与端口理解）退出条件：设计规格包含行为族、要求、检查点且 basis 仅为 inferred/open；端口方向/位宽、时钟复位、握手与上下游责任已核对；不提前编写全量用例或宣称已验证；验证规格与场景由后续阶段补全。

## 可观察性与观察精度

下表按“规格语义、源码读写者、实际导出端口”三向核对；观察端口列均来自当前 wrapper 公开端口。

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| O-PERF-SRC | perf 两级延迟 | DCache 侧 42 路 6 位 perf 输出，wrapper 再 2 级 | `io_perf_0..41_value`（各 6 位） | 独立 perf 模型/owner 合同 | 保留：内部 `_dcache_io_perf_*` 不可见，公开事件到输出总延迟未知 | owner 确认 perf 语义并提供独立事件模型 | 设计 owner / 本层 perf 场景 | 不能声称“公开事件后 2 拍”或复位后立即为 0 |
| O-PERF-RESET | wrapper perf 复位 | 42 组 × 2 级 = 84 个 6 位寄存器，无 reset | 复位断言前后 `io_perf_*` | 复位行为合同 | 保留 open：wrapper 无 reset 分支，输出随源经 2 拍变化 | owner 确认复位值承诺，或在动态中观察并独立解释初始值 | 设计 owner / 本层 reset 场景 | 不得把复位后立即为 0 写成已确认要求 |
| O-USER-VADDR | L2 A user_vaddr/user_alias | LSU vaddr 50 位；`MissEntry.sv:1327` 赋 `req_vaddr[49:6]`（44 位），alias 2 位 | `auto_client_nodes_out_0/1_a_bits_user_vaddr[43:0]`、`user_alias[1:0]` | L2 通道协议 | 源码显示 44 位为去掉低 6 位 offset 的派生字段，非端口裁剪；仍待 owner 确认协议语义 | owner 确认 user_vaddr/user_alias 字段定义 | 设计 owner / L2 场景 | 比较时按字段语义核对，不静默截断 50 位 vaddr |
| O-PADDR-48 | A 通道 address / atomic addr | 48 位物理地址，与 50 位 vaddr 域不同 | `auto_client_nodes_out_0/1_a_bits_address[47:0]`、`io_lsu_atomics_req_bits_addr[47:0]` | L2/atomic 协议 | 域差异已由 RTL 端口核对；高位约定待 owner 确认 | owner 确认 48 位 paddr 与 50 位 vaddr 映射 | 设计 owner / L2 场景 | 不得用 vaddr 高位推断 paddr 或反向裁剪要求 |
| O-LSU-DATA | LSU 数据与掩码粒度 | load resp 128 位/lane、store 512 位/64 位 mask、L2 256 位 | `io_lsu_load_*_resp_bits_data`、`io_lsu_store_req_bits_data`、A/D/C data | 字节级内存模型 | 字段可从公开端口完整观察；字节序与 mask 语义需独立模型 | 后续阶段建立独立行模型并确认字节粒度 | 后续核心场景 | 不能以端口齐全代替逐字节比较 |
| O-ERROR | 错误上报字段 | errorPaddr 48 位、severity 2 位、errorSource 1 位 | `io_error_*` 与 LSU/CMO tl_error 位 | 异常/协议检查 | 映射与严重级别未提供独立合同，保留 open | owner 提供错误字段与等级映射合同 | 设计 owner / 错误场景 | 不得仅凭 valid 断言错误语义正确 |
| O-SPEC-FABRIC | candidate/resolve 透传 | 36 个端口 | `auto_dcache_spec_fabric_source_out_*` | 推测 miss fabric 消费者 | 连接与方向已核对；candidate 握手、resolve 无 ready、空闲值未确认 | owner 提供 fabric 协议合同 | 设计 owner / spec 场景 | 不能虚构 committed 输入或 resolve ready |
| O-BORE-SRAM | 302 个 bore/SRAM 直连端口 | 22 boreChildrenBd（位宽至 88）+ 280 sigFromSrams（1 位） | 同名 wrapper 端口 | SRAM 宏/DCache 内部 | 仅确认直连；宏协议、时序和 bank 语义缺失，保留 open | owner 提供 SRAM/bore 合同或明确承接 | SRAM 宏/DCache 内部 UT | 不能将端口直连当作 SRAM 行为已验证 |

## 设计合同

```yaml
kind: design
dut: DCacheWrapper
behavior_groups:
  - id: G-PORTMAP
    behavior: 'DCacheWrapper 仅实例化一个 DCache；857 个对外端口由 815 个直连/改名边界端口和 42 个经两级寄存的 perf 输出组成；DCache 实例侧 857 条连接为 779 identity + 36 rename + 42 perf 内部 wire'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    responsibility: '本层 DCacheWrapper 的端口连接完整性；不证明 DCache 内部功能正确'
    requirements: [R-PORTMAP-EXTERNAL, R-PORTMAP-INSTANCE]
  - id: G-BASELINE-CONFLICT
    behavior: '既有分析文档（WFP-001 861 端口、WFP-002 cacheCtrlOpt→uncache 14 改名、WFP-003 committed_* 输入）与当前 RTL 的版本差异留项；当前 RTL 无 cacheCtrlOpt/uncache/committed 端口，新增 302 个 bore/SRAM 直连端口'
    source: 'DCacheWrapper/design__functional-points-dcache-wrapper.md'
    responsibility: '对照 verification__dcache-wrapper-20261025.md 与 DCacheWrapper.sv；本层登记未分类来源与版本冲突，不把旧文档行为归入已验证行为族；权威基线与 cache-control/committed 入口归属待 owner 确认'
    requirements: [R-BASELINE-CONFLICT]
  - id: G-ADDR-DOMAIN
    behavior: '跨边界地址字段按语义域区分：50 位 vaddr、48 位 paddr、L2 A user_vaddr 44 位（MissEntry.sv 取 req_vaddr[49:6]）与 user_alias 2 位，不静默截断'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    responsibility: '结合 MissEntry.sv 的字段赋值，本层按语义域核对 wrapper 边界地址字段；协议语义由 L2/LSU 合同承接'
    requirements: [R-ADDR-DOMAIN]
  - id: G-RENAME-SPEC
    behavior: '36 个 speculative-miss fabric 改名端口组透传，不改变值、方向与同拍时序'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    responsibility: '本层 auto_spec_fabric_source_out_* 到 auto_dcache_spec_fabric_source_out_* 的改名连接'
    requirements: [R-RENAME-SPEC]
  - id: G-LOAD
    behavior: '3 条 load lane 的命中、并行查询、冷 miss 到 refill 重放在 wrapper 边界的响应字段与数据与独立内存行模型一致'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    responsibility: '本层负责 load 路径边界保真与端到端回放；DCache.sv 内部微架构正确性由 DCache 及其子块合同承接'
    requirements: [R-LOAD-HIT, R-LOAD-MISS-REFILL]
  - id: G-STORE-ATOMIC-CMO
    behavior: 'store（512 位数据/64 位 mask/48 位 addr）、atomics（amo_data/amo_cmp/amo_mask/block_lr）与 CMO（opcode/address）经 wrapper 的响应与 A/D/C 事务与独立模型一致'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    responsibility: '本层负责 store/atomic/CMO 路径边界保真（DCache.sv 内部行为由 DCache 合同承接）；已知 MQ-STORE-MERGE-DATA-PENDING 缺陷复现时保留 FAIL 归因'
    requirements: [R-STORE-PATH, R-ATOMIC-PATH, R-CMO-PATH]
  - id: G-PROBE-EVICT
    behavior: 'B 通道 probe 到 C 通道 ProbeAck/Release 与 E 通道的协议、值、握手顺序在 wrapper 边界保持不变'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    responsibility: '本层负责 probe/evict 路径边界保真（DCache.sv 内部行为由 DCache 合同承接）；TileLink 生命周期正确性由独立协议合同核对'
    requirements: [R-PROBE-ACK, R-VICTIM-EVICT]
  - id: G-ERROR
    behavior: 'denied/corrupt refill 产生的错误经 wrapper 在 io_error_* 与 LSU 响应错误位如实上报'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    responsibility: '本层负责错误字段透传（DCache.sv 内部错误源由 DCache 合同承接）；severity/errorSource 映射与上报时序由独立错误合同确认'
    requirements: [R-ERROR-PROP]
  - id: G-DUAL-CHANNEL
    behavior: '双 L2 通道（auto_client_nodes_out_0/1_*）按地址选择，A/D source/sink 与请求身份保持，另一通道空闲，wrapper 不重排不缓冲'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    responsibility: '本层负责通道映射与身份保持（DCache.sv 内部通道逻辑由 DCache 合同承接）；通道选择位与 source/sink 语义由独立合同确认'
    requirements: [R-DUAL-CHANNEL]
  - id: G-PREFETCH
    behavior: 'io_prefetch_req_*、io_l2_hint_0/1_*、io_l2_pf_store_only、io_pf_ctrl_0/1_*、io_sms_agt_evict_req_* 与 io_wfi_wfiReq/wfiSafe 在 wrapper 边界直连透传并保持握手'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    responsibility: '本层负责预取/hint/WFI/agent 端口的直连与方向位宽；prefetch 过滤、hint 优先级与 wfi 语义由 DCache 内部及上游合同承接'
    requirements: [R-PREFETCH-HINT, R-WFI-PATH]
  - id: G-LSU-SIDEBAND
    behavior: 'io_lsu_forward_*、io_lsu_loadWakeup_0/1_*、io_lsu_release_*、io_l1Miss、io_mshr_store_empty 在 wrapper 边界直连透传，不额外寄存或改写身份'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    responsibility: '本层负责 forward/wakeup/release/l1Miss/mshr_store_empty 端口直连；字段语义与消费方合同由 LSU/DCache 内部承接'
    requirements: [R-LSU-FORWARD, R-LSU-EVENT]
  - id: G-PERF
    behavior: '42 个 perf 计数输出经 wrapper 内两级时钟寄存器延迟后输出'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    responsibility: '本层两级寄存器结构与无复位事实；计数事件语义与总延迟由 DCache 内部 perf 逻辑承接'
    requirements: [R-PERF-LATENCY]
  - id: G-RESET-IDLE
    behavior: '复位释放后 DCache 的清扫与空闲边界行为经 wrapper 原样呈现；wrapper 不新增复位、清扫或输出门控逻辑'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    responsibility: '本层复位后清扫与空闲可观察边界；清扫周期数与复位生效沿待确认'
    requirements: [R-RESET-SCRUB-IDLE]
  - id: G-IFACE
    behavior: '单时钟/单复位边界与 302 个 bore/SRAM 直连端口的透传'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    responsibility: '本层只负责单时钟/复位边界与 302 个 bore/SRAM 端口直连及方向位宽一致性；不定义 SRAM 宏协议'
    requirements: [R-CLOCK-RESET, R-BORE-SRAM]
requirements:
  - id: R-PORTMAP-EXTERNAL
    statement: 'DCacheWrapper 对外模块端口为 857 个 = 437 输入 + 420 输出；其名称、方向与位宽与唯一 DCache 实例的 857 个端口一一对应（36 个 spec fabric 端口按改名映射对应，42 个 io_perf_N_value 为 6 位输出）'
    precondition: '当前工作区 DCacheWrapper.sv 与 DCache.sv 内容不变；静态文本核对'
    observation: '两个模块的端口声明：端口总数、输入/输出方向、位宽及改名映射对应关系'
    timing: '静态结构检查，不涉及时钟时序'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '请设计 owner 确认 857 端口、437 输入/420 输出为预期封装边界'
  - id: R-PORTMAP-INSTANCE
    statement: 'DCacheWrapper 内唯一 DCache 实例的 857 条连接分类为 779 identity + 36 rename + 42 perf 内部 wire；每条对外端口恰好连接一次，重复连接与悬空连接均为 0'
    precondition: '当前工作区 DCacheWrapper.sv 内容不变；静态文本核对'
    observation: '实例连接文本的连接总数、唯一连接数、identity/rename/perf 分类及重复/悬空计数'
    timing: '静态结构检查，不涉及时钟时序'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '请设计 owner 确认 779 identity + 36 rename + 42 perf wire 分类与零重复/零悬空为预期封装'
  - id: R-BASELINE-CONFLICT
    statement: '既有文档记录 861 端口、53 改名（含 cacheCtrlOpt 到 uncache）和 committed 输入，当前 RTL 为 857 端口、36 改名、无 committed 输入并新增 302 个 bore/SRAM 直连端口（22 boreChildrenBd + 280 sigFromSrams）；权威基线与是否仍需 wrapper 控制寄存器入口未确定'
    precondition: '当前工作区 RTL 与既有分析文档同时存在'
    observation: '对比既有文档端口数与当前 DCacheWrapper.sv 端口列表、改名组、committed/cacheCtrl 端口存在性和 bore 端口数量'
    timing: '版本核对，不涉及运行'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: open
    next_action: '请用户/设计 owner 提供权威基线版本并确认当前 RTL 是否仍要求 cache-control 寄存器入口与 committed 输入；确认前不声称对应行为已覆盖'
  - id: R-ADDR-DOMAIN
    statement: '跨边界地址字段按语义域区分：LSU/prefetch/spec candidate 使用 50 位 vaddr；外部 L2 A 通道 address 为 48 位 paddr、user_vaddr 为 44 位（MissEntry.sv 中取 req_vaddr[49:6]）、user_alias 为 2 位；不得以端口现状替代语义或互相静默截断'
    precondition: '合法请求地址输入与当前工作区 RTL 不变'
    observation: 'wrapper 的 LSU/prefetch/spec/L2 端口字段以及 MissEntry.sv 的 user_vaddr/user_alias/user_reqSource/user_needHint 赋值关系'
    timing: '字段随请求组合透传；user_vaddr 等字段在 L2 A 通道与请求同拍'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '请设计 owner 确认 user_vaddr[43:0]=vaddr[49:6]、user_alias 与 48 位 paddr 的协议语义和高位约定'
  - id: R-RENAME-SPEC
    statement: '36 个 speculative-miss fabric 端口在 wrapper 边界保持 1:1 改名透传：3 组 candidate 的 ready 输入（各 1 位）与 valid/vaddr(50)/paddr(48)/grow(2)/id(4)/alias(50)/prefetch(1)/channel(2) 输出，3 组 resolve 的 valid/id(4)/commit(1) 输出；不额外寄存、不改写；当前 RTL 无 committed 输入且 resolve 无 ready 输入'
    precondition: '合法 DCache speculative fabric 驱动且复位与清扫已完成；candidate_ready 由外部按协议驱动'
    observation: 'wrapper 端口 auto_dcache_spec_fabric_source_out_* 的值与同拍握手；candidate valid/ready 与 payload 字段'
    timing: '与 DCache 实例对应端口组合直连同拍，不额外寄存；payload 仅在 valid 时可作为有效样本'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '请设计 owner 确认 speculative fabric 空闲值、candidate 握手和 resolve 仅输出语义；确认旧文档的 committed_* 输入是否已删除'
  - id: R-LOAD-HIT
    statement: '3 条 load lane（io_lsu_load_0/1/2_*）的命中、并行查询与 partial mask 请求，在 wrapper 边界返回的 128 位数据及 miss/mshr_id/handled/tl_error 等响应字段与独立内存行模型一致；wrapper 不改变握手和时序'
    precondition: '3 lane 合法 LSU load 请求（valid/ready 协议）；目标行已在缓存中；复位与清扫完成'
    observation: 'io_lsu_load_0/1/2_* 的 req/resp 字段与命中响应；同拍多 lane 的请求与响应'
    timing: 'req 按 valid/ready 握手沿采样；load resp 仅输出 bits 字段、无 valid/ready 端口，响应有效窗口/相位待 owner 确认（open），不得虚构 resp 握手；同拍多 lane 先采样后记账'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '后续阶段用独立行模型与 TileLink 合同确定 expected，并请 owner 确认 load 响应有效相位/字段与 s1_kill/s2_kill 语义'
  - id: R-LOAD-MISS-REFILL
    statement: '冷 miss load 经 wrapper 边界在对应 L2 通道发出 Acquire，并在 D 通道 refill 后重放命中，返回的 128 位数据及响应字段与独立内存行模型一致；允许背压与重放，不丢失或重复响应'
    precondition: '合法 load 请求命中冷行；L2 D 响应符合协议；复位与清扫完成'
    observation: 'io_lsu_load_0/1/2_* 的 resp 字段与 auto_client_nodes_out_0/1_* A/D 通道事务'
    timing: 'req 与 A/D 按 valid/ready 握手沿采样；load resp 仅输出 bits、无 valid/ready 端口，重放响应有效相位待 owner 确认（open）；冷 miss 到 refill 完成之间允许背压，最终必须完成重放'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '后续阶段用独立行模型与 TileLink 合同确定 refill/重放 expected，并请 owner 确认 miss 响应与 kill 语义'
  - id: R-STORE-PATH
    statement: 'store（512 位数据、64 位 mask、addr 48 位）命中/掩码合并与 store miss 经 wrapper 的 hit/replay 响应（各含 6 位 id）及 A/D/C 通道事务与独立模型一致；已知 MQ-STORE-MERGE-DATA-PENDING 缺陷复现时保留 FAIL 归因'
    precondition: '合法 store 请求与合法 L2 响应；复位与清扫完成'
    observation: 'io_lsu_store_req_*、io_lsu_store_main_pipe_hit_resp_*、io_lsu_store_replay_resp_* 与 A/D/C 通道字段及握手'
    timing: '按 valid/ready 握手沿采样，请求保持到接受；hit/replay 响应用 id 区分'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '后续阶段建立独立内存/协议模型；已知 MQ-STORE-MERGE-DATA-PENDING 若在 wrapper 复现必须保留 FAIL 并归因'
  - id: R-ATOMIC-PATH
    statement: 'atomics（amo_data/amo_cmp 128 位、amo_mask 16 位、word_idx 3 位及 block_lr 指示）命中与 miss/refill 完成经 wrapper 的 128 位响应及 A/D 通道事务与独立模型一致'
    precondition: '合法 atomic 请求与合法 L2 响应；复位与清扫完成'
    observation: 'io_lsu_atomics_req_*、io_lsu_atomics_resp_*、io_lsu_atomics_block_lr 与 A/D 通道字段及握手'
    timing: 'req 按 valid/ready 握手沿采样，请求保持到接受；atomics resp 为 valid-only 事件（无 ready），block_lr 无 ready 握手，不虚构握手义务'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '后续阶段建立独立 AMO 模型并请 owner 确认 block_lr 语义'
  - id: R-CMO-PATH
    statement: 'CMO（opcode 3 位、address 64 位）clean/flush/inval 请求经 wrapper 的 io_cmoOpReq/Resp_* 握手与 A/C 通道事务及 denied/corrupt 响应与独立模型一致'
    precondition: '合法 CMO 请求与合法 L2 响应；复位与清扫完成'
    observation: 'io_cmoOpReq_*、io_cmoOpResp_* 与 A/C 通道字段及握手'
    timing: '按 req/resp valid/ready 握手沿采样，请求保持到接受'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '后续阶段建立独立 CMO/协议模型并请 owner 确认 opcode 与响应编码语义'
  - id: R-PROBE-ACK
    statement: 'B 通道 probe（param 2 位、address 48 位、data 256 位）到 C 通道 ProbeAck（opcode 3 位、param 3 位、size 3 位、source 6 位、address 48 位、data 256 位、corrupt 1 位）在 wrapper 边界保持协议、值和握手顺序不变；E 通道（sink 10 位）属 refill grantack finish，不由 probe 产生'
    precondition: '合法 B 通道 probe 与 C 通道 ready/ack 响应；复位与清扫完成'
    observation: 'auto_client_nodes_out_0/1_b_* 输入、c_*/e_* 输出握手与字段'
    timing: '按 B/C/E 握手沿采样；ProbeAck 未接受时不得提前消费或改写'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '后续阶段依据独立 TileLink 合同核对 probe ack 生命周期与数据；E sink 在 refill 场景核对'
  - id: R-VICTIM-EVICT
    statement: 'dirty/clean victim 替换经 wrapper 的 C 通道 Release(Data)（opcode/param/size/source/address/data/corrupt）与独立模型一致，并遵守写回阻塞契约：Release 未接受时同 block 被拒、drain 与 ReleaseAck 后恢复'
    precondition: '合法缓存行替换与 C 通道 ready/ReleaseAck 响应；复位与清扫完成'
    observation: 'auto_client_nodes_out_0/1_c_* 输出握手与字段、A/D 通道后续事务'
    timing: '按 C 通道握手沿采样；Release 未接受时不得提前消费或改写，阻塞恢复后事务可继续'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '后续阶段依据独立 TileLink/写回合同核对 Release 数据、阻塞与恢复语义'
  - id: R-ERROR-PROP
    statement: 'denied/corrupt refill 产生的错误经 wrapper 在 io_error_valid/io_error_bits_errorPaddr(48)/io_error_bits_severity(2)/io_error_bits_errorSource(1) 及相应 load/atomic 响应的 tl_error 位中如实上报'
    precondition: '合法 L2 响应中注入 denied 或 corrupt 标志'
    observation: 'io_error_* 与 LSU load/atomic 响应中的 tl_error_tl_denied/tl_error_tl_corrupt 位'
    timing: '错误在约定响应窗口内可见并保持到被观察；severity/errorSource 映射未提供'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '请 owner 提供独立协议合同确认错误字段与 severity/errorSource 映射及上报时序'
  - id: R-DUAL-CHANNEL
    statement: '双 L2 通道（auto_client_nodes_out_0/1_*，各 39 端口：17 输入/22 输出）按地址选择；A/D 通道 source(6)/sink(10) 与请求身份原样保持，另一通道空闲；wrapper 不重排、不缓冲 A/D/C 通道'
    precondition: '分别对通道 0/1 对应地址发起合法 refill 请求；复位与清扫完成'
    observation: '两通道 A/B/C/D/E 的 valid/ready、source/sink、address(48)、data(256) 与 user 字段'
    timing: '按 A/D/B/C/E 握手沿采样；请求保持到接受'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '后续阶段用独立通道映射合同确认地址到通道的选择位（既有文档称 paddr[6]）及 source/sink 语义'
  - id: R-PREFETCH-HINT
    statement: 'io_prefetch_req_*（req valid/ready、paddr 48、vaddr 50、pf_source 3）、io_l2_hint_0/1_*（valid/sourceId 4）、io_l2_pf_store_only、io_pf_ctrl_0/1_*（enable/confidence）与 io_sms_agt_evict_req_*（valid/vaddr 50）在 wrapper 边界直连透传，方向位宽不变、不额外寄存、不改变 valid/ready 握手时序'
    precondition: '合法复位与清扫完成；上游按接口协议驱动 prefetch/hint/pf_store_only；下游对 prefetch req 的观察在约定窗口内'
    observation: 'wrapper 的 io_prefetch_req_*、io_l2_hint_0/1_*、io_l2_pf_store_only、io_pf_ctrl_0/1_*、io_sms_agt_evict_req_* 端口及对应 A/D 通道事务'
    timing: '组合直连同拍；prefetch req 在 valid/ready 握手沿接受；无 ready 的 hint/pf_store_only/pf_ctrl/sms_agt_evict 不得虚构握手义务'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '请设计 owner 确认 prefetch 过滤与 hint 优先级语义、pf_ctrl/agent evict 字段定义；确认前只对直连与方向位宽作结构核对'
  - id: R-WFI-PATH
    statement: 'io_wfi_wfiReq（1 位输入）与 io_wfi_wfiSafe（1 位输出）在 wrapper 边界直连透传，不额外寄存、不改变时序'
    precondition: '合法复位与清扫完成；上游驱动 wfiReq，下游观察 wfiSafe'
    observation: 'wrapper 的 io_wfi_wfiReq 与 io_wfi_wfiSafe 端口值及对应 LSU 空闲状态'
    timing: '组合直连同拍；两端口无 ready 握手，不得虚构握手义务；wfiSafe 语义待合同确认'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '请设计 owner 确认 wfiReq/wfiSafe 语义与安全判定窗口；确认前只对直连与方向位宽作结构核对'
  - id: R-LSU-FORWARD
    statement: 'io_lsu_forward_*（D_0..2_0/1、mshr_0..2、mshrStData_0..2）在 wrapper 边界直连透传，不额外寄存或改写请求/响应字段与 mshrId 身份'
    precondition: '合法复位与清扫完成；LSU load/store miss 或 mshr 生命周期场景驱动 forward；消费方按接口协议观察'
    observation: 'wrapper 的 io_lsu_forward_* 端口值与对应 LSU 响应/A-D 事务'
    timing: '组合直连同拍；forward 请求/响应按 valid 语义核对，无 ready 的字段不得虚构握手义务'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '请设计 owner 确认 forward 字段与 mshrStData 语义；确认前只对直连与方向位宽作结构核对'
  - id: R-LSU-EVENT
    statement: 'io_lsu_loadWakeup_0/1_*（valid/mshrId 4）、io_lsu_release_*（valid/paddr 48）、io_l1Miss 与 io_mshr_store_empty 在 wrapper 边界直连透传，不额外寄存或改写身份'
    precondition: '合法复位与清扫完成；LSU load/store miss 或 mshr 生命周期场景驱动 wakeup/release；消费方按接口协议观察'
    observation: 'wrapper 的 io_lsu_loadWakeup_0/1_*、io_lsu_release_*、io_l1Miss、io_mshr_store_empty 端口值与对应 LSU/A-D 事务'
    timing: '组合直连同拍；wakeup/release/l1Miss/mshr_store_empty 无 ready 握手，不得虚构握手义务'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '请设计 owner 确认 loadWakeup/release 时机及 l1Miss/mshr_store_empty 定义；确认前只对直连与方向位宽作结构核对'
  - id: R-PERF-LATENCY
    statement: '42 个 io_perf_N_value（各 6 位）是 DCache 实例输出 io_perf_N_value 经 wrapper 内两级 posedge clock 寄存器后的值；wrapper 两级寄存器无复位分支，仿真的随机初始化仅在 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT 块中；DCache 自身 perf 输出也已两级寄存，公开触发事件到 wrapper perf 的总延迟不等同于 2 拍'
    precondition: '复位释放后驱动可触发 perf 事件的合法事务；如断言复位值需先确认寄存器初始化条件'
    observation: 'wrapper 的 io_perf_0..41_value；内部 _dcache_io_perf_* 与 DCache 内部 perf 源不可由公开端口直接观察'
    timing: 'wrapper 层从内部 wire 到对外输出严格延迟 2 个 posedge clock；reset 断言不会立即清零 wrapper 输出，需等 DCache 源经 2 拍传播'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: open
    next_action: '请设计 owner 确认 perf 两级延迟设计承诺、复位值假设和 42 个计数事件语义；在缺少内部观察点时，不得把公开事件后 2 拍或复位后立即为 0 当作已确认 expected'
  - id: R-RESET-SCRUB-IDLE
    statement: 'wrapper 不新增复位、清扫或输出门控逻辑；复位释放后 DCache 的清扫与空闲边界行为经 wrapper 原样呈现（A/C valid、B/D ready、LSU 响应、清扫后首个 load），wrapper 不驱动也不改变这些输出'
    precondition: '对 wrapper 施加 reset 并保持合法空闲输入；复位释放后等待清扫完成'
    observation: 'wrapper 的 reset 连线、A/C valid、B/D ready、清扫期间与清扫后的 LSU 响应及首个 load'
    timing: 'DCache 侧 reset 为异步高有效（always @(posedge clock or posedge reset)）；复位生效沿与清扫周期数在既有文档称 256 拍，当前未独立确认'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: open
    next_action: '请设计 owner 确认复位生效沿、清扫周期数、空闲边界合同，以及 wrapper 是否需要为 perf 输出增加复位；确认前保持 open'
  - id: R-CLOCK-RESET
    statement: 'wrapper 只有单时钟 clock 与单复位 reset（各 1 位输入），无其他 wrapper 级时钟域或复位端口；42 个 perf 寄存器由 posedge clock 驱动且无 reset；sigFromSrams_bore_* 中的 aux_clk/aux_ckbp/cgen 是 SRAM 宏 sideband 输入直连，不驱动 wrapper 逻辑'
    precondition: '当前工作区 RTL 静态文本不变'
    observation: '模块端口 clock/reset 与 DCache 实例连接；Wrapper 内全部 always 块与寄存器声明'
    timing: '静态结构；reset 直连 DCache 的异步高有效复位'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: inferred
    next_action: '请 owner 确认单时钟/单复位边界与 SRAM aux clock 端口归属；确认前不虚构额外时钟域或握手'
  - id: R-BORE-SRAM
    statement: '302 个 bore/SRAM 端口（22 个 boreChildrenBd_bore_* 含 18 输入/4 输出、280 个 sigFromSrams_bore_* 全输入）在 wrapper 边界直连 DCache；wrapper 不修改其值；SRAM 宏协议、读写时序和 bank 语义需由独立 SRAM 合同或 DCache 内部验证承接'
    precondition: '当前 RTL 与合法 SRAM/bore 输入'
    observation: 'wrapper 端口 boreChildrenBd_bore_*（req/ack/writeen/readen/be/addr/indata/outdata）与 sigFromSrams_bore_*（hold/bypass/bp_clken/aux_clk/aux_ckbp/mcp_hold/cgen）'
    timing: '直连透传；SRAM 宏时序与位宽语义未提供独立合同'
    source: 'DCacheWrapper/DCacheWrapper.sv'
    basis: open
    next_action: '请 owner 提供 SRAM/bore 宏接口合同并确认 302 端口是否属于 wrapper 期望边界；确认前不把端口存在当作 SRAM 行为已验证'
checkpoints:
  - id: C-PORTMAP-EXTERNAL
    requirement: R-PORTMAP-EXTERNAL
    stimulus: '静态解析 DCacheWrapper.sv 与 DCache.sv 的模块端口声明，按 36 个 spec fabric 改名映射对照'
    observation: '端口总数、输入/输出方向、位宽（含 42 个 io_perf_N_value 各 6 位）及改名映射对应关系'
    timing: '静态结构核对（不涉及时钟时序）'
    comparison: '独立解析两份端口文本并逐项配对；要求 DCacheWrapper 对外端口 857 = 437 输入 + 420 输出，方向/位宽一致、无缺漏或多余端口'
    completion: '全部 857 端口配对完成并输出可审计计数；差异数为 0 或逐项登记为 open'
  - id: C-PORTMAP-INSTANCE
    requirement: R-PORTMAP-INSTANCE
    stimulus: '静态解析 DCacheWrapper.sv 中唯一 DCache 实例的连接文本'
    observation: '连接总数、唯一连接数、identity/rename/perf 分类及重复/悬空连接'
    timing: '静态结构核对'
    comparison: '要求 857 条实例连接 = 779 identity + 36 rename（3 candidate + 3 resolve）+ 42 perf wire；重复与悬空均为 0'
    completion: '连接集合与端口集合双向对账完成，每端口恰连接一次'
  - id: C-BASELINE-CONFLICT
    requirement: R-BASELINE-CONFLICT
    stimulus: '对比既有分析文档的端口/改名/committed 记录与当前 RTL 实测端口列表'
    observation: '端口数、改名组、cacheCtrlOpt/committed 端口是否存在、bore/SRAM 端口数量与方向'
    timing: '版本核对（不涉及运行）'
    comparison: '记录 861 vs 857、53 vs 36 改名、committed/cacheCtrl 缺失与 302 bore/SRAM 端口差异；待 owner 确认前不声称对应旧行为已验证'
    completion: '差异清单与 owner 确认问题登记完成；该项保持 open，不作为通过信用'
  - id: C-ADDR-DOMAIN
    requirement: R-ADDR-DOMAIN
    stimulus: '静态对照 wrapper 地址端口与 MissEntry.sv 字段赋值，并在合法请求中同时观察 50 位 vaddr、48 位 paddr、44 位 user_vaddr 与 2 位 alias'
    observation: 'io_lsu_load_*_req_bits_vaddr[49:0]、io_lsu_store_req_bits_vaddr[49:0]/addr[47:0]、A 通道 a_bits_address[47:0]/a_bits_user_vaddr[43:0]/a_bits_user_alias[1:0]、spec candidate bits_vaddr[49:0]/bits_paddr[47:0]/bits_alias[49:0]'
    timing: '静态字段核对 + 请求组合同拍观察（A 通道与请求握手沿）'
    comparison: '按字段语义核对位段（user_vaddr=vaddr[49:6]），禁止跨域静默截断或把端口宽度当作语义；协议语义待 owner 确认'
    completion: '静态位段对账完成，动态样本与字段同拍快照留存；未确认语义保留 open'
  - id: C-RENAME-SPEC
    requirement: R-RENAME-SPEC
    stimulus: '在合法复位与清扫后驱动 speculative fabric 场景（含空闲、candidate 产生与 resolve 响应），candidate_ready 按协议驱动'
    observation: 'auto_dcache_spec_fabric_source_out_candidate_0..2_{ready,valid,bits_vaddr[49:0],bits_paddr[47:0],bits_grow[1:0],bits_id[3:0],bits_alias[49:0],bits_prefetch,bits_channel[1:0]} 与 resolve_0..2_{valid,bits_id[3:0],bits_commit}'
    timing: '与 DCache 实例对应端口组合同拍；payload 仅在 valid 时可作为有效样本'
    comparison: '与独立预期的空闲值及同拍透传值逐字段比较，禁止额外寄存/改写；确认无 committed 输入与 resolve ready'
    completion: '空闲、candidate、resolve 三类样本均有同拍快照且无额外延迟；candidate 握手语义待 owner 确认'
  - id: C-LOAD-HIT
    requirement: R-LOAD-HIT
    stimulus: '合法 load 命中（单 lane、3 lane 并行、partial mask）'
    observation: 'io_lsu_load_0/1/2_req_{ready,valid,bits_cmd[4:0],bits_vaddr[49:0],bits_mask[15:0],bits_lqIdx_flag,bits_lqIdx_value[6:0]} 与 resp_bits_data[127:0]/resp_bits_miss/resp_bits_mshr_id[3:0]/resp_bits_meta_prefetch[2:0]/resp_bits_handled/resp_bits_error_delayed/resp_bits_ecc_replay_delayed/resp_bits_tl_error_delayed_tl_denied/resp_bits_tl_error_delayed_tl_corrupt、s2_bank_conflict/s2_rr_bank_conflict/s2_mq_nack'
    timing: 'req 按 valid/ready 握手沿采样；load resp 仅输出 bits、无 valid/ready 端口，响应有效相位/计数判据 open，不得虚构 resp 握手；同拍多 lane 先采样后记账'
    comparison: '与独立内存行模型逐字节比较 resp_bits_data 及掩码语义，核对响应字段；不读取 DUT 内部状态作为答案'
    completion: '所有已接受 load 请求按 req 握手结清；响应相位/计数判据在 owner 确认前保持 open，有界窗口内无额外响应的判据不得虚构'
  - id: C-LOAD-MISS-REFILL
    requirement: R-LOAD-MISS-REFILL
    stimulus: '合法冷 miss load，经对应 L2 通道完成 Acquire 与 D refill 后重放'
    observation: 'io_lsu_load_0/1/2_* req/resp 字段与 auto_client_nodes_out_0/1 a_*/d_* 的 valid/ready/source/sink/address/data'
    timing: 'req 与 A/D 按 valid/ready 握手沿采样，允许背压与重放；load resp 无 valid/ready 端口，重放响应有效相位 open'
    comparison: '与独立内存行模型及 TileLink 合同逐字节比较 refill 后重放数据与响应；响应计数判据 open，不得虚构握手'
    completion: '每个已接受 miss 请求完成 req 与 A/D 握手结清；refill 数据与模型一致，load resp 相位/计数保持 open'
  - id: C-STORE-PATH
    requirement: R-STORE-PATH
    stimulus: '合法 store 命中/掩码合并与 store miss'
    observation: 'io_lsu_store_req_{ready,valid,bits_vaddr[49:0],bits_addr[47:0],bits_data[511:0],bits_mask[63:0],bits_id[5:0]}、main_pipe_hit_resp_{valid,bits_id[5:0]}、replay_resp_{valid,bits_id[5:0]} 与 A/D/C 通道请求及写回数据'
    timing: 'req 按 valid/ready 握手沿采样；hit/replay 响应为 valid-only 事件（无 ready），用 id 区分'
    comparison: '与独立内存/L2 模型比较最终字节、opcode 和响应；已知 MQ-STORE-MERGE-DATA-PENDING 复现时保留 FAIL 归因'
    completion: '已接受 store 的 hit/replay 响应按 id 结清；最终内存字节与模型一致或保留 FAIL'
  - id: C-ATOMIC-PATH
    requirement: R-ATOMIC-PATH
    stimulus: '合法 AMO swap/add 命中与 miss/refill 完成'
    observation: 'io_lsu_atomics_req_{ready,valid,bits_cmd[4:0],bits_vaddr[49:0],bits_addr[47:0],bits_word_idx[2:0],bits_amo_data[127:0],bits_amo_mask[15:0],bits_amo_cmp[127:0]}、resp_{valid,bits_data[127:0],miss,replay,error,tl_error_tl_denied,tl_error_tl_corrupt,id[5:0]}、block_lr 与 A/D 通道'
    timing: 'req 按 valid/ready 握手沿采样；atomics resp 为 valid-only 事件（无 ready），block_lr 无 ready 握手'
    comparison: '与独立 AMO 模型比较运算结果、响应字段与 A/D 事务，并核对 block_lr 语义（待 owner 确认）'
    completion: '每个已接受 atomic 请求收到响应并结清；数据与独立模型一致'
  - id: C-CMO-PATH
    requirement: R-CMO-PATH
    stimulus: '合法 CMO clean/flush/inval 请求与 denied/corrupt 响应'
    observation: 'io_cmoOpReq_{ready,valid,bits_opcode[2:0],bits_address[63:0]}、io_cmoOpResp_{ready,valid,bits_denied,bits_corrupt} 与 A/C 通道'
    timing: '按 req/resp valid/ready 握手沿采样'
    comparison: '与独立 CMO/L2 模型比较 opcode、地址、响应编码与通道事务'
    completion: '每个已接受 CMO 请求收到响应并结清；响应 denied/corrupt 与注入一致'
  - id: C-PROBE-ACK
    requirement: R-PROBE-ACK
    stimulus: '对已缓存行发合法 B 通道 probe（含命中与未命中）'
    observation: 'auto_client_nodes_out_0/1 b_{ready,valid,bits_param[1:0],bits_address[47:0],bits_data[255:0]}、c_{valid,ready,bits_opcode[2:0],bits_param[2:0],bits_size[2:0],bits_source[5:0],bits_address[47:0],bits_data[255:0],bits_corrupt}；E sink 属 refill grantack finish，不要求由 probe 产生'
    timing: '按 B/C/E 握手沿采样'
    comparison: '与独立 TileLink 合同比较 C ProbeAck 的 opcode、地址、数据、source 及握手顺序，核对 ProbeAck 接受前不提前消费；E sink 按 refill grantack 合同单独核对'
    completion: '每个已接受 probe 收到完整 C ProbeAck 响应并结清；无额外 ack'
  - id: C-VICTIM-EVICT
    requirement: R-VICTIM-EVICT
    stimulus: '触发 dirty/clean victim 替换，并覆盖 Release 未接受时的阻塞与 ReleaseAck 后恢复'
    observation: 'wrapper 的 C 通道 Release 握手字段与 A/D 后续事务'
    timing: '按 C 通道握手沿采样；核对 Release 接受前不提前消费、阻塞期间同 block 被拒及恢复'
    comparison: '与独立 TileLink/写回模型比较 Release 数据、地址、source/sink 与阻塞/恢复行为'
    completion: 'victim 写回完成且 ReleaseAck 后阻塞解除，后续同 block 事务成功'
  - id: C-ERROR-PROP
    requirement: R-ERROR-PROP
    stimulus: '合法 refill 响应中注入 denied 或 corrupt 标志'
    observation: 'io_error_{valid,bits_errorPaddr[47:0],bits_severity[1:0],bits_errorSource} 与 load resp_bits_tl_error_delayed_tl_denied/tl_error_delayed_tl_corrupt、atomic resp_bits_tl_error_tl_denied/tl_error_tl_corrupt、CMO resp_bits_denied/bits_corrupt'
    timing: '错误在约定响应窗口内可见并保持到被观察；severity/errorSource 映射未提供'
    comparison: '与独立预期错误字段和观察窗口比较，确认错误被如实上报；severity/errorSource 映射待合同确认'
    completion: '每个注入错误在对应响应与 io_error 被观察到；未确认映射保留 open'
  - id: C-DUAL-CHANNEL
    requirement: R-DUAL-CHANNEL
    stimulus: '分别对通道 0 和通道 1 对应地址发起 refill'
    observation: 'auto_client_nodes_out_0/1 A/B/C/D/E 的 valid/ready、source[5:0]/sink[9:0]、address[47:0]、data[255:0] 与 user 字段'
    timing: '按 A/D/B/C/E 握手沿采样；请求保持到接受'
    comparison: '与独立通道映射比较，确认只有目标通道活动且 source/sink 原样回显'
    completion: '两通道各自完成 refill 且另一通道无活动；请求身份逐项保持'
  - id: C-PREFETCH-HINT
    requirement: R-PREFETCH-HINT
    stimulus: '静态提取 io_prefetch_req_*、io_l2_hint_0/1_*、io_l2_pf_store_only、io_pf_ctrl_0/1_*、io_sms_agt_evict_req_* 的方向位宽；动态在合法复位/清扫后施加合法 prefetch 请求（含 ready 背压）、hint 与 pf_store_only'
    observation: 'io_prefetch_req_{ready,valid,bits_paddr[47:0],bits_vaddr[49:0],bits_pf_source_value[2:0]}、io_l2_hint_0/1_{valid,bits_sourceId[3:0]}、io_l2_pf_store_only、io_pf_ctrl_0/1_{enable,confidence}、io_sms_agt_evict_req_{valid,bits_vaddr[49:0]} 及 A/D 通道事务'
    timing: '静态结构；动态按 valid/ready 握手沿采样；无 ready 端口同拍观察'
    comparison: '静态要求直连端口方向位宽与 DCache 实例连接一致；动态要求直连端口值同拍透传且不虚构无 ready 握手；prefetch 过滤/hint 优先级待 owner 合同确认'
    completion: '静态 100% 端口对账；动态样本记录透传值；未确认语义保持 open'
  - id: C-WFI-PATH
    requirement: R-WFI-PATH
    stimulus: '静态提取 io_wfi_wfiReq/wfiSafe 方向位宽；动态在合法复位/清扫后施加 wfiReq 并观察 wfiSafe'
    observation: 'io_wfi_wfiReq 与 io_wfi_wfiSafe 端口值及 LSU 空闲状态'
    timing: '静态结构；动态按同拍透传观察'
    comparison: '静态要求直连方向位宽一致；动态要求同拍透传；wfiSafe 安全判定窗口待 owner 合同确认'
    completion: '静态对账完成，动态样本记录透传；未确认语义保持 open'
  - id: C-LSU-FORWARD
    requirement: R-LSU-FORWARD
    stimulus: '静态提取 io_lsu_forward_* 的方向位宽；动态在合法 load/store miss 与 mshr 生命周期场景中观察'
    observation: 'io_lsu_forward_{D_0..2_0/1,mshr_0..2,mshrStData_0..2} 的 s0Req_{valid,bits_mshrId[3:0]}、s1Req_paddr[47:0]、s2Resp_{valid,bits_forwardData_0..15[7:0],bits_forwardMask_0..15,bits_denied,bits_corrupt}'
    timing: '静态结构；动态按同拍透传观察'
    comparison: '静态要求直连方向位宽一致；动态要求字段与身份同拍透传、不额外寄存；forward 字段与 mshrStData 语义待 owner 消费方合同确认'
    completion: '静态对账完成；动态请求/响应样本逐身份比对；未确认语义保持 open'
  - id: C-LSU-EVENT
    requirement: R-LSU-EVENT
    stimulus: '静态提取 io_lsu_loadWakeup_0/1_*、io_lsu_release_*、io_l1Miss、io_mshr_store_empty 的方向位宽；动态在合法 load/store miss 与 mshr 生命周期场景中观察'
    observation: 'io_lsu_loadWakeup_0/1_{valid,bits_mshrId[3:0]}、io_lsu_release_{valid,bits_paddr[47:0]}、io_l1Miss、io_mshr_store_empty 端口值与身份'
    timing: '静态结构；动态按同拍透传观察'
    comparison: '静态要求直连方向位宽一致；动态要求字段与身份同拍透传；wakeup/release 时机与 l1Miss/mshr_store_empty 定义待 owner 合同确认'
    completion: '静态对账完成；动态样本记录透传与身份；未确认语义保持 open'
  - id: C-PERF-LATENCY
    requirement: R-PERF-LATENCY
    stimulus: '复位后触发会累加 perf 的公开事件（例如一次 load miss），并保持一段观察窗口'
    observation: 'wrapper 的 io_perf_0..41_value 在复位前后和事件后的逐拍值'
    timing: '逐拍在 posedge clock 后采样；wrapper 内部两级寄存器结构静态核对'
    comparison: '静态核对 wrapper 两级寄存器结构与无 reset 事实；动态只核对输出确定性和与独立模型的可见行为，不把 2 拍公开延迟或复位后立即为 0 当作已确认要求'
    completion: '静态结构核对完成；动态窗口记录输出变化；公开总延迟/复位值保持 open'
  - id: C-RESET-SCRUB-IDLE
    requirement: R-RESET-SCRUB-IDLE
    stimulus: '施加复位并保持合法空闲输入，等待清扫后发起 load 命中'
    observation: 'wrapper 的 A/C valid、B/D ready、清扫期间与清扫后的 LSU 响应及首个 load 结果'
    timing: '复位断言/释放沿与释放后逐拍观察；清扫周期数与复位生效沿待确认'
    comparison: '与独立预期空闲值和清扫后 load 结果比较；清扫周期数与复位生效沿确认前不得把未确认窗口当作通过'
    completion: '空闲边界样本与清扫后首个 load 结果记录；未确认窗口保持 open'
  - id: C-CLOCK-RESET
    requirement: R-CLOCK-RESET
    stimulus: '静态检查 wrapper 端口、实例连接与全部 always 块'
    observation: 'clock/reset 端口数量与位宽、DCache 连接、perf 寄存器时钟与 reset 分支、SRAM aux clock 端口'
    timing: '静态结构核对'
    comparison: '要求仅一个 clock 与一个 reset 输入直连 DCache；perf 两级寄存器为 posedge clock 且无 reset；不虚构额外时钟域'
    completion: '全部 always 块与端口核对完成；差异为 0 或逐项登记'
  - id: C-BORE-SRAM
    requirement: R-BORE-SRAM
    stimulus: '静态提取并逐项对照 302 个 bore/SRAM 端口的方向、位宽与直连关系'
    observation: 'boreChildrenBd_bore_* 与 sigFromSrams_bore_* 端口清单及 wrapper/DCache 两侧值'
    timing: '静态结构核对；SRAM 宏动态时序未提供合同'
    comparison: '要求 302 端口全部直连同名无改写；SRAM 宏协议与动态行为保持未证明'
    completion: '302 端口对账完成；动态 SRAM 行为保持 open'
```
