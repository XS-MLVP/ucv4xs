# L2TLB 叶子功能点（MissQueue / Prefetch / PTWRepeater / PTWFilter）

> 本文为既有功能点清单，不代表 sampled bins 或旧 PASS 已证明所有语义。
> 当前 checker/归因限制与误报修正见 `reports/verification-soundness-20261025.md`。


## L2TlbMissQueue

| ID | 功能点 | 关键行为 |
|---|---|---|
| L2MQ-01 | 40 项 FIFO 保持入队顺序和完整 payload | VPN/s2xlate/source/isLLptw 原样出队 |
| L2MQ-02 | 满时 in_ready=0，空时 out_valid=0 | 容量边界与 valid 一致 |
| L2MQ-03 | flush（sfence 或 CSR changed）清空所有条目 | 输出立即无效、可重新入队 |
| L2MQ-04 | 同时入队/出队时队列推进正确 | 不丢项、不重复 |
| L2MQ-05 | isHptwReq/hptwId 在本生成配置中恒为 0 | 仅记录结构常量，不伪造 1 值 |

## L2TlbPrefetch

| ID | 功能点 | 关键行为 |
|---|---|---|
| L2PF-01 | 对输入 VPN 的下一 4KB 行发起预取 | 输出 `next_line(vpn)`，valid 保持至 ready |
| L2PF-02 | 最近 4 个已消费预取行作为历史过滤 | 重复的下一行被抑制 |
| L2PF-03 | 消费时写历史并循环 index | 4 个历史槽和 index 回绕都可达 |
| L2PF-04 | flush 清 valid 与历史；CSR mode changed 也触发 flush | 之后同一请求可重新预取 |
| L2PF-05 | s2xlate 编码由 virt/vsatp/hgatp 生成 | 0/1/2/3 四类都由实际模式组合产生 |
| L2PF-06 | next-line 加法在 VPN 高位回绕到 0 | 不走越界值 |
| L2PF-07 | 仅预取，不检查 TLB 是否已命中；历史表只做去重 | 这是预取器的功能边界 |

## 范围与已知缺口

- 本轮只验证 `L2TlbMissQueue` 和 `L2TlbPrefetch` 两个叶子；不包含 `PtwCache`、
  `PTW`、`HPTW`、`LLPTW`、`Bitmap`、`MptChecker` 或 L2TLB 顶层组合。
- 两个叶子的行覆盖均为 100%；分支各剩一个时间零 initial reset 隐式 else。
- MissQueue 的 `isHptwReq`/`hptwId` 在本配置为常量 0，toggle 的 0->1/1->0 在结构上
  不可达；其余 toggle 缺口为未构造的历史槽/输入组合。

## PTWRepeaterNB（Frontend/MemBlock 的 PTW 请求重复器）

当前实现入口：[PTWRepeaterNB 独立 testbench](../../../../testbenches/ptwrepeater/README.md)。
RPT 的环境、透传期望/checker、覆盖与场景均归该 DUT；其真实 smoke 是
`test_request_to_ptw_and_response_hold`。

真实实例：`Frontend.sv:inner_itlbRepeater2`、`MemBlock.sv:inner_itlbRepeater3`。

| ID | 功能点 | 关键行为 |
|---|---|---|
| RPT-01 | 空闲时接收一条 TLB 请求并向 PTW 发射 | `tlb_req_0_ready=~sent`；请求先锁存，再以 `ptw_req_0_valid=sent` 保持到 PTW ready |
| RPT-02 | PTW 响应寄存并保持给 TLB | `recv` 置位后 `tlb_resp_valid` 保持，直到 `tlb_resp_ready` |
| RPT-03 | 翻译阶段/payload 原样透传 | vpn、s2xlate、s1 entry、s2 entry、PPN 等均不改写 |
| RPT-04 | 单 outstanding：完成前不接受第二条请求 | 请求相位未完成时 `req_ready=0`，第二次 valid 不改变已锁存 VPN |
| RPT-05 | flush 取消请求和响应两个相位 | sfence 或 satp/vsatp/hgatp/priv-virt changed 经 1 拍延迟后同时清 sent/recv |
| RPT-06 | 全 0/全 1 payload 位保持 | 数据位压力测试下响应的 tag/PPN 与驱动值一致 |

## PTWFilter（Frontend ITLB 的 8 项 PTW 待处理过滤器）

当前实现入口：[PTWFilter 独立 testbench](../../../../testbenches/ptwfilter/README.md)。
FIL 的 Req、响应构造、环境/checker、覆盖和 14 个既有场景均归该 DUT；其真实 smoke 是
`test_single_request_issue_match_and_release`。当前实现归属不更新下述历史运行的基线或结论。

真实实例：`Frontend.sv:inner_itlbRepeater1`。它不是 L2TLB 内部实例，不能由 L2TLB
顶层结果代替。

| ID | 功能点 | 关键行为 |
|---|---|---|
| FIL-01 | 8 项待处理队列与容量 | 满时第九条独立请求不分配；验证原八条发射、返回及腾空后重发，第九条没有对外 ready 指示 |
| FIL-02 | 向 PTW 发射并按翻译键匹配响应 | PTW 响应经 tag/asid/vmid/level/valididx 命中后，下一拍产生一次 TLB 响应 |
| FIL-03 | 相同 VPN+s2xlate 的重复请求合并 | 只产生一条 PTW 请求、一个 pending entry；一次响应完成重复请求 |
| FIL-04 | 不匹配响应不释放请求 | 错误 tag 的响应不产生 TLB 响应；之后正确响应仍可完成 |
| FIL-05 | 响应 payload/getGpa/valididx/ppn_low 透传 | s1/s2 entry、getGpa、8 个 valididx/ppn_low/pteidx 与匹配响应一致 |
| FIL-06 | 四类翻译阶段都参与匹配 | noS2 / onlyStage1 / onlyStage2 / allStage 的响应键均可命中 |
| FIL-07 | flush 清空所有 pending 与 inflight 状态 | sfence 和四类 CSR changed 均独立生效；flush 后可重新入队 |
| FIL-08 | 登记响应抑制匹配重放 | 队头与响应可同拍握手，下一拍处理已登记响应时同键请求不重新分配，再次独立请求可发射 |
| FIL-09 | 8 条未完成请求 | 逐个确认 8 个不同键的发射，逆序返回均匹配；不推断内部计数器 |
| FIL-10 | 输入/输出全位扫描 | 全 0/全 1 payload、vpn、s2xlate、getGpa 位均实际翻转两方向 |

### PTWFilter 基线复核（2026-12-26 UTC）

负责人：吴天择。`M-58e09c3763d4`，`public-9b0eeb0a5` / DefaultConfig。
`Frontend.scala:214` 接入 ITLB 变体，`MMUConst.scala` 指定 8 项。`Repeater.scala:119` 的
分配规则与 `:293` 的顶层区分 valid 请求和真正分配，TLB 输入 ready 在源码恒真且未导出。
不能再以旧版 ready 拉低判断满或用模拟 ready 的转换自检证明接收。`offer_request` 仅发一拍，
自检核对沿上载荷与撤销；容量场景检查八个不同键恰好各发一次，第九个响应不匹配，重放后能发出。
`io_ptw_req_0_ready` 仍真实驱动，不能与缺失的 TLB 侧 ready 混淆。

FIL-05 原适配器的两组标量曾读取激励引脚，可能误报透传通过。现在先撤销输入并用 `CombStable`
稳定，再从独立的 TLB 输出检查响应、权限和八个扇区，额外注入错误返回值自检。
输入端点全位压力不作为合法翻译。下一步由父级核查满时重放、跨组仲裁及 DTLB 的 hint 接口。

UCAgent 自定义检查器首次等待同工程构建锁超时，未运行用例；适配前
`run-20261226T010646101860Z` 为 14 ERROR、15 PASS，旧引脚与本版不符。
`ucv build mmu --dut ptwfilter --rtl-source release --require-unified-baseline` 构建、冒烟通过，
`ucv run mmu --dut ptwfilter --workers 1 --seed 1 --require-unified-baseline` 复跑
`run-20261226T013004737388Z` 为 30 PASS（14 项 DUT，含端点压力；4 项专属、12 项共享自检）。
功能覆盖组 100%，顶层行 65/65、分支 5/6、翻转 1894/1896，未翻转的
`io_tlb_resp_bits_data_fromHwPrefetch` 在该变体恒为零。`ucv report` 仍列出 MMU 八项开放问题，
`hardware_verdict=INCOMPLETE`，UCAgent 严格通过检查未通过，不据此关闭既有问题。

## 范围与已知缺口

- 已验证的 L2 叶子/小中层块：`L2TlbMissQueue`、`L2TlbPrefetch`、`PTWRepeaterNB`、
  `PTWFilter`。四者行覆盖均为 100%。
- `PtwCache`、`PTW`、`HPTW`、`LLPTW`、`Bitmap`、`BitmapCache`、`PMP` 目前只在
  真实 L2TLB 顶层中以真实 RTL 被驱动，**尚未**建立独立 DUT 的叶级功能点闭环；
  不能把 L2TLB 顶层覆盖数字当作这些子块的独立验收。
- `PTWFilter` 的 `PTWNewFilter` 变体（带 vector/hint 端口）未单独建 DUT；本工程验证的是
  Frontend 实例化到的 8 项 `PTWFilter` 生成变体。
- `PTWRepeaterNB` 的 `passReady` 变体未覆盖；本工程使用实际生成的 non-passReady 端口。


## 第二阶段残余分类（PTWFilter）

`PTWFilter` 最终 run `ptwfilter-final-16` 为 14 PASS，行 206/206、branch 91/92、
toggle 4411/4414；残余仅 3 个 toggle：`issue_filtered_vmid_hit:1->0` 与
`ptwResp_newMatchVec_onlyS2_hit_tag_match_1/2:1->0`，属于特定并发响应/边界组合的
情况枚举，不是缺失功能点。新增 `test_high_tag_match_directions` 和
`test_only_s2_high_tag_match` 覆盖高 VPN 位 33..35、way 1..7 与 onlyStage2
tag/vmid 匹配方向。
完整未覆盖点见 `results/ptwfilter-final-16/coverage-audit.json`，known-issue
`PTWFILTER-RESIDUAL-TOGGLE` 已记录。
