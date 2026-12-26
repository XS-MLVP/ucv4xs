# MMU Design Spec

状态：按 XiangShan 9b0eeb0a5 公开 RTL 核对组件边界。生成配置为 DefaultConfig、单核。每个可构建组件都有独立 UCV DUT 入口。

## 1. 范围与真实层次

Frontend ITLB 使用 TLB、TlbStorageWrapper 和 TLBFA。MemBlock 的 load、store、prefetch 分别使用 TLB_1、TLB_2、TLB_3，并各自包含独立的 TlbStorageWrapper 和 TLBFA 变体。Frontend 和 MemBlock 各有独立 PTWFilter 顶层，MemBlock 的 PTWFilter 包含三个独立 PTWFilterEntry 变体。MemBlock 还包含 PMPChecker_9。

L2TLBWrapper 包含 L2TLB。L2TLB 相关组件包括 L2TlbMissQueue、PtwCache、PTW、HPTW、LLPTW、Bitmap、BitmapCache 和 L2TlbPrefetch。

每个 RTL 变体都按其真实父实例登记独立 testbench。完整组件键、RTL top、模块 ID、直接父实例和工作入口见[MMU 组件拆分表](component-split-9b0eeb0a5.md)。

## 2. 组件边界

| 组件族 | 独立入口 |
|---|---|
| 地址翻译 | TLB、TLB_1、TLB_2、TLB_3 |
| TLB 存储包装 | TlbStorageWrapper、TlbStorageWrapper_1、TlbStorageWrapper_2、TlbStorageWrapper_3 |
| TLB 存储叶 | TLBFA、TLBFA_1、TLBFA_2、TLBFA_3 |
| 请求过滤 | PTWFilter、PTWFilter_1、PTWFilterEntry、PTWFilterEntry_1、PTWFilterEntry_2、PTWFilterEntry_3、PTWRepeaterNB |
| 页表遍历与 L2 翻译 | L2TLBWrapper、L2TLB、L2TlbMissQueue、L2TlbPrefetch、PTW、HPTW、LLPTW、PtwCache、Bitmap、BitmapCache |
| 保护检查 | PMP、PMPChecker、PMPChecker_9 |

PTWFilterEntry 变体使用独立的 testbench 和验证规格。底层 TLB storage 变体也各自独立选跑。父子组件结果分别记录，不自动推导父级集成结果。

## 3. 当前基线可用性

当前有 32 个实际存在的 MMU RTL top。TLBNonBlock 不存在于 XiangShan 9b0eeb0a5 RTL，因此旧测试的归档和历史规格用于追溯，不属于当前可构建组件集合。

## 4. 验证范围

规格和独立验证目标按每个 DUT 维护在 docs/spec/design 和 docs/spec/verification。设计合同、测试计划、构建、测试运行及覆盖结果分别记录。组件已拆分只代表存在单独选跑入口，不代表功能通过。

## 历史设计确认和接口说明

以下条目沿用历史记录的适用基线。

- 支持 noS2xlate / onlyStage1 / onlyStage2 / allStage；访问权限、A/D、PBMT/PMA/PMP 和 sfence/hfence 作用域按功能点与报告逐项检查。
- PTW 完成/取消/异常边界见 [ptw-completion-contract.md](contracts/ptw-completion-contract.md)；更细的微架构行为在 [functional-points](../verification/functional-points) 中按层记录。
- 隐式 VS 页表 G-stage 读取的权限（必须 R=1，MXR 只作用于 explicit access）及当前 a0c2 裁剪 `io_csr_priv_mxr` 的适配边界见 [implicit-gstage-mxr-contract.md](contracts/implicit-gstage-mxr-contract.md)。该文件是当前基线合同；`ptw-completion-contract.md` 仍是 893e 历史身份，不能互相冒充。

- 生成 RTL 只使用公开端口（memory-direct；无 VPI/internal signal config）。内部条目的观察通过响应、way 选择和覆盖推断，不能直接读内部状态。
- **待设计确认/开放**：`TLBFA-LEVEL3-FAKE-PTE-UNREACHABLE` 的 fake-PTE level 3 分支；`WRAPPER-PLRU-NO-INVALID-PRIORITY` 的冷启动替换顺序（性能/老化，不是 ISA 功能失败）；`L2TLB-SATP-NO-SFENCE-STALE` 的 satp/sfence 合法激励定性。
- **已撤回的旧设计根因**：共享叶表零间隔停顿、多 outstanding 停顿、LLPTW 多 allStage、Bitmap back-to-back 等旧 RTL 归因已被修正后的全边沿监视/harness 反证；不得重新当作当前设计结论。
- **范围边界**：MBIST/DFT、物理 way 放置、A/D/privilege 交叉、fake-PTE 架构 fault/GPA、条件化 no-fence liveness、HFENCE.GVMA 定点 GPA 等仍未闭合；详见 [residuals.md](../verification/residuals.md)。
- ISA 对照见 [isa-confirmation-20261026.md](../verification/evidence/reports/isa-confirmation-20261026.md)；ISA 允许 over-fence，也允许 satp inactive 后某些在途翻译不终止，不能把邻页保留或所有 no-fence 完成当作普遍要求。
