# MMU 组件拆分（XiangShan 9b0eeb0a5）

该表按最新公开 RTL 的真实顶层与父实例拆分。每个 UCV DUT 有独立的 `testbenches/<dut>/`、构建选择和运行选择。模块变体共用稳定的 `module_id`，各 DUT 仍单独维护环境和测试。组件归属以父实例列和版本模块树为准。

当前有 32 个在场 RTL 组件入口。标为「本轮接入」的入口是此次从既有变体族拆出的独立选跑项，具有独立测试源码。表中负责人全部标为待认领。组件拆分本身不表示功能已验证。

## 地址翻译

| 组件 | RTL top | DUT key | 模块 ID | 直接父模块与实例 | 负责人 | 工作入口 |
|---|---|---|---|---|---|---|
| Frontend instruction TLB | TLB | tlb | M-ae5b9e186177 | FrontendInlined · inner_itlb | 待认领 | [tlb](../../../testbenches/tlb/README.md) · 沿用入口 |
| Load DTLB | TLB_1 | dtlb_load | M-8d0d9d09a016 | MemBlockInlined · inner_dtlb_ld_tlb_ld | 待认领 | [dtlb_load](../../../testbenches/dtlb_load/README.md) · 沿用入口 |
| Store DTLB | TLB_2 | dtlb_store | M-eb6dbf2d79a1 | MemBlockInlined · inner_dtlb_st_tlb_st | 待认领 | [dtlb_store](../../../testbenches/dtlb_store/README.md) · 沿用入口 |
| Prefetch DTLB | TLB_3 | dtlb_prefetch | M-5d010f536091 | MemBlockInlined · inner_dtlb_prefetch_tlb_prefetch | 待认领 | [dtlb_prefetch](../../../testbenches/dtlb_prefetch/README.md) · 沿用入口 |

## TLB 存储包装层

| 组件 | RTL top | DUT key | 模块 ID | 直接父模块与实例 | 负责人 | 工作入口 |
|---|---|---|---|---|---|---|
| Instruction TLB storage wrapper | TlbStorageWrapper | wrapper | M-e8e1b1bb2b5b | TLB · entries | 待认领 | [wrapper](../../../testbenches/wrapper/README.md) · 沿用入口 |
| Load DTLB storage wrapper | TlbStorageWrapper_1 | wrapper_dtlb_load | M-e8e1b1bb2b5b | TLB_1 · entries | 待认领 | [wrapper_dtlb_load](../../../testbenches/wrapper_dtlb_load/README.md) · 本轮接入 |
| Store DTLB storage wrapper | TlbStorageWrapper_2 | wrapper_dtlb_store | M-e8e1b1bb2b5b | TLB_2 · entries | 待认领 | [wrapper_dtlb_store](../../../testbenches/wrapper_dtlb_store/README.md) · 本轮接入 |
| Prefetch DTLB storage wrapper | TlbStorageWrapper_3 | wrapper_dtlb_prefetch | M-e8e1b1bb2b5b | TLB_3 · entries | 待认领 | [wrapper_dtlb_prefetch](../../../testbenches/wrapper_dtlb_prefetch/README.md) · 本轮接入 |

## TLB 存储叶

| 组件 | RTL top | DUT key | 模块 ID | 直接父模块与实例 | 负责人 | 工作入口 |
|---|---|---|---|---|---|---|
| Instruction TLB fully associative storage | TLBFA | tlbfa | M-6bdb43c82992 | TlbStorageWrapper · page_itlb_storage_fa | 待认领 | [tlbfa](../../../testbenches/tlbfa/README.md) · 沿用入口 |
| Load DTLB fully associative storage | TLBFA_1 | tlbfa_dtlb_load | M-6bdb43c82992 | TlbStorageWrapper_1 · page_ldtlb_storage_fa | 待认领 | [tlbfa_dtlb_load](../../../testbenches/tlbfa_dtlb_load/README.md) · 本轮接入 |
| Store DTLB fully associative storage | TLBFA_2 | tlbfa_dtlb_store | M-6bdb43c82992 | TlbStorageWrapper_2 · page_sttlb_storage_fa | 待认领 | [tlbfa_dtlb_store](../../../testbenches/tlbfa_dtlb_store/README.md) · 本轮接入 |
| Prefetch DTLB fully associative storage | TLBFA_3 | tlbfa_dtlb_prefetch | M-6bdb43c82992 | TlbStorageWrapper_3 · page_pftlb_storage_fa | 待认领 | [tlbfa_dtlb_prefetch](../../../testbenches/tlbfa_dtlb_prefetch/README.md) · 本轮接入 |

## PTW 请求转发与过滤

| 组件 | RTL top | DUT key | 模块 ID | 直接父模块与实例 | 负责人 | 工作入口 |
|---|---|---|---|---|---|---|
| Instruction PTW filter | PTWFilter | ptwfilter | M-58e09c3763d4 | FrontendInlined · inner_itlbRepeater1 | 待认领 | [ptwfilter](../../../testbenches/ptwfilter/README.md) · 沿用入口 |
| Data PTW filter | PTWFilter_1 | ptwfilter_dtlb | M-58e09c3763d4 | MemBlockInlined · inner_dtlbRepeater | 待认领 | [ptwfilter_dtlb](../../../testbenches/ptwfilter_dtlb/README.md) · 本轮接入 |
| Load PTW filter entry | PTWFilterEntry_1 | ptwfilter_entry | M-27259dccb84a | PTWFilter_1 · PTWFilterEntry | 待认领 | [ptwfilter_entry](../../../testbenches/ptwfilter_entry/README.md) · 沿用入口 |
| Instruction PTW filter entry | PTWFilterEntry | ptwfilter_entry_itlb | M-27259dccb84a | PTWFilter · PTWFilterEntry | 待认领 | [ptwfilter_entry_itlb](../../../testbenches/ptwfilter_entry_itlb/README.md) · 本轮接入 |
| Store PTW filter entry | PTWFilterEntry_2 | ptwfilter_entry_store | M-27259dccb84a | PTWFilter_1 · PTWFilterEntry_1 | 待认领 | [ptwfilter_entry_store](../../../testbenches/ptwfilter_entry_store/README.md) · 本轮接入 |
| Prefetch PTW filter entry | PTWFilterEntry_3 | ptwfilter_entry_prefetch | M-27259dccb84a | PTWFilter_1 · PTWFilterEntry_2 | 待认领 | [ptwfilter_entry_prefetch](../../../testbenches/ptwfilter_entry_prefetch/README.md) · 本轮接入 |
| PTW repeater | PTWRepeaterNB | ptwrepeater | M-476c05f9fe7c | FrontendInlined · inner_itlbRepeater2 | 待认领 | [ptwrepeater](../../../testbenches/ptwrepeater/README.md) · 沿用入口 |

## 页表遍历与二级翻译

| 组件 | RTL top | DUT key | 模块 ID | 直接父模块与实例 | 负责人 | 工作入口 |
|---|---|---|---|---|---|---|
| L2 TLB wrapper | L2TLBWrapper | l2tlbwrapper | M-0ad48d45bc2f | MemBlockInlined · inner_ptw | 待认领 | [l2tlbwrapper](../../../testbenches/l2tlbwrapper/README.md) · 沿用入口 |
| L2 TLB | L2TLB | l2tlb | M-302e424f800d | L2TLBWrapper · ptw | 待认领 | [l2tlb](../../../testbenches/l2tlb/README.md) · 沿用入口 |
| L2 TLB miss queue | L2TlbMissQueue | l2mq | M-90a1edd3f240 | L2TLB · missQueue | 待认领 | [l2mq](../../../testbenches/l2mq/README.md) · 沿用入口 |
| L2 TLB prefetch | L2TlbPrefetch | l2pf | M-d325679d0bb8 | L2TLB · prefetch | 待认领 | [l2pf](../../../testbenches/l2pf/README.md) · 沿用入口 |
| Page table walker | PTW | ptw | M-b4c97703ad89 | L2TLB · ptw | 待认领 | [ptw](../../../testbenches/ptw/README.md) · 沿用入口 |
| Hypervisor page table walker | HPTW | hptw | M-b328ad36efa5 | L2TLB · hptw | 待认领 | [hptw](../../../testbenches/hptw/README.md) · 沿用入口 |
| Last level page table walker | LLPTW | llptw | M-9dc85483845e | L2TLB · llptw | 待认领 | [llptw](../../../testbenches/llptw/README.md) · 沿用入口 |
| Page table cache | PtwCache | ptwcache | M-0bd071c56f9e | L2TLB · cache | 待认领 | [ptwcache](../../../testbenches/ptwcache/README.md) · 沿用入口 |
| Page table bitmap checker | Bitmap | bitmap | M-2770571682a1 | L2TLB · bitmap | 待认领 | [bitmap](../../../testbenches/bitmap/README.md) · 沿用入口 |
| Page table bitmap cache | BitmapCache | bitmapcache | M-57460b639a61 | L2TLB · bitmapcache | 待认领 | [bitmapcache](../../../testbenches/bitmapcache/README.md) · 沿用入口 |

## 内存保护

| 组件 | RTL top | DUT key | 模块 ID | 直接父模块与实例 | 负责人 | 工作入口 |
|---|---|---|---|---|---|---|
| PMP array | PMP | pmp | M-943c432defd5 | FrontendInlined · inner_pmp | 待认领 | [pmp](../../../testbenches/pmp/README.md) · 沿用入口 |
| SoC PMA checker | PMPChecker | pmp_checker | M-d029f33aaf88 | TLPMA · PMPChecker | 待认领 | [pmp_checker](../../../testbenches/pmp_checker/README.md) · 沿用入口 |
| MemBlock PMP checker | PMPChecker_9 | pmp_checker_memblock | M-d029f33aaf88 | MemBlockInlined · inner_pmp_checkers_0 | 待认领 | [pmp_checker_memblock](../../../testbenches/pmp_checker_memblock/README.md) · 本轮接入 |

## 历史对象

| RTL top | 处理 |
|---|---|
| TLBNonBlock | 当前 9b0eeb0a5 RTL 中不存在。旧测试保留在 ucv4xs 提交 `e0673139cced`，本地副本归档在当前项目的 `legacy/tlbn/`。当前 load、store、prefetch TLB 分别使用 TLB_1、TLB_2、TLB_3。 |

## 运行单个组件

从仓库根目录运行对应 key，例如：

    ./scripts/ucv info mmu --dut ptwfilter_entry_store
    ./scripts/ucv prepare mmu --dut ptwfilter_entry_store --require-unified-baseline
    ./scripts/ucv build mmu --dut ptwfilter_entry_store --require-unified-baseline
    ./scripts/ucv run mmu --dut ptwfilter_entry_store --workers 1

新入口的测试文件保留明确失败占位，完成对应组件的环境和用例后再运行功能验证。
