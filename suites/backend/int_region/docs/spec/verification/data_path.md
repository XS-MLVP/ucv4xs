# DataPath — Verification spec

状态：子模块边界已作验证侧评审，父级 DUT 仍待实现和回归。负责人：吴天择。

## 范围与假设

`public-9b0eeb0a5` / DefaultConfig，`M-7f5a511fdee7`。以 `Region.intDataPath` 为切点，
以下证据是源码与 release 的**结构证据**，不代表已执行测试。引用路径相对香山 `backend/` 或 release `rtl/`。
父级条款中，除被测资源外均令其他资源可用，关闭取消、冲刷和旁路干扰，再单独加入冲刷对照。
检查 `DataPath.scala:614` 起的 OG0 反压和 `:648` 起的失败反馈，按 ROB 身份追踪到有效 EXU 源值；
不能把 `ready` 缺失补成常真，也不能从无效拍载荷推断读成功。

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| DP-RD | 同一物理读口，同/异 bank、年龄反转、撤销再发 | 读口配置与已登记优先序 | OG0 failed、获胜者源值 | 同 bank 只接收一个，异 bank 可并行；错胜者反例 |
| DP-WB | 有效 rfWen 与无写请求；其他资源畅通 | 本实例实际接线 | OG0 与发射记录 | 不凭空阻塞；独立冲突另验 |
| DP-RF | 先写后读、零号、并行不同目的、同址时序 | 独立物理号→数据记分板 | 有效整数 src 全 64 位 | bank×边界、相邻行隔离、旧值反例 |
| DP-RC | 先分配再写，按 valid 历史读 | 分区与三拍索引协议 | 唤醒索引、EXU 数据 | 两分区、替换、迟一拍写错索引反例 |

## 子模块接入决定（2026-12-26 UTC）

### DP-RD · IntRFBankReadArbiter · `M-9ffbdabadc3b`

**本配置的发射效果由 DataPath 承接**。`DataPath.sv:4843` 的 `intRFReadArbiter` 有 12×4 个
读口/bank 出口；`IntRFBankReadArbiter.sv` 的 `arbiters_0_0` 同时接 `0_0_0` 与 `11_0_0`，
`DataPath.sv:5172,5448` 均可独立激励。对 readReg 源给与 psrc 低两位相符的一热 bank，行号取高六位，
无读源清 bank；不可只拉低 issueValid 而残留 bank 请求。ROB 指针和通道必须给出无歧义年龄。
`datapath/RFReadArbiter.scala:49,191` 按端口优先序分组，单源直通，多源使用历史优先级；
不能假定当前最老者立即获胜。复位后记录初始胜者，保持两路请求并交换年龄，检查 T0→T2 调整、
失败重试和解除冲突。须在四个 bank 都证明地址和获胜身份对应，再给一条错 bank 负对照。
这不承接 NoRD 之外的未连接请求或其他调度区配置。

### DP-WB · IntRFWBCollideChecker · `M-306d175c2991`

**端口冲突需独立接入**。`DataPath.scala:180` 形成有效写意图，而非比较物理目的号；
`DataPath.sv:4541` 的 `intWbBusyArbiter` 有 26 路 valid 和 9 个出口。`IntRFWBCollideChecker.sv`
中仅 `arbiters_3` 的 3/13 和 `arbiters_4` 的 4/17 各接两个请求；`DataPath.sv:4555,4563`
把 17 和 13 固定为零。DP-WB 只验接线，不能承诺冲突活性。后续用
`ucv init int_region --group backend --dut int_rf_wb_collide_checker --top IntRFWBCollideChecker --export-name IntRFWBCollideCheckerDut --module-id M-306d175c2991`
建立独立切点，不在评审中加入失败骨架。按 `datapath/RFWBConflictChecker.scala:54,132`，
逐对覆盖单发、双发、两组并发、无请求和撤销。复位清历史，拒绝时计数加二饱和至七、成功减一至零、
空闲保持；按更新前六/七的标志延迟提升优先级。必须逐拍比较两路 ready 和出口 valid，覆盖进入、退出、
满标志但无请求及重置，能检出固定优先级和提前提升，不能由父级单发通过抵扣。

### DP-RF · IntRegFile · `M-3014b3c143b7`

**由 DataPath 承接本版整数寄存器的可见读写**。`DataPath.sv:7102` 的 `intRegFile` 接 9 写、
12×4 读地址，实际为 224×64（`Parameters.scala:123` 与 `IntRegFile.sv` 的 `mem_223`）。
`regfile/Regfile.scala:145,434` 固定零号，按物理号模四分 bank；8 位地址不意味着 256 项。
不读未初始化非零项，不允许同拍多写同一项。先提供不同的 64 位标签，按 `DataPath.scala:301`
的写回寄存多计一沿，再按读地址登记和 `:545` 的 bank 选择比较；用错开一沿和同一写入沿读对照
区分旧值与新值。须覆盖零号、1..4、220..223、九个写入口、每个可达读口和取消后不误发；
不把同时重复写声明为有固定胜者。旁路与上层物理号分配另验。

### DP-RC · RegCache · `M-ac2c4a0a82f9`

**由 DataPath 承接索引到操作数的往返**。`DataPath.sv:7460` 的 `regCache` 接 25 读、9 写，
`RegCache.sv:1059,1155` 为 24 项整数区与 12 项访存区。依据 `regcache/RegCache.scala:63,107`
检查前六个唤醒口为 0..23，后三个为 32..43；最高位区分分区，低五位不全合法。
按口记录分配，三拍后以对应 bypass 写使能和不同标签建立有效表，不把 DUT 返回源数据作为预期。
只对已写有效槽发 readRegCache，不允许同槽双写（`RegCacheDataModule.scala:61`）。
检查读地址登记后一拍数据、同低位跨区隔离、多口同时写不同槽、重用槽不返旧标签；
必须在分配与真实写入之间插入无写空拍。精确年龄排序未被该往返性质证明，若要验收替换策略，
须另建独立年龄模型并核对每拍候选顺序，不能把观察到的索引本身当作正确答案。

## 完成条件与缺口

四项决定按 `docs/modules.json` 的直接父子边及当前子端口复核。UCAgent 自定义评审检查器只核对
版本、模块目录、源码文件、规格中的 ID 和 release 实例边。上述用例、功能覆盖和错误注入都是
**待实现的验收要求**，尚无本轮 DUT 运行结论；独立写冲突验证不计入 DataPath 完成率。

## 接入状态（2026-11-16）

`int_region/data_path` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
