
# BitMapFreeList_3 来源逐行映射

## 关联与残余

本次按 `ut_project/results/input_inventory.json` 的实际盘点路径（`input_documents_present`）对四份非空输入文档逐行归类；映射指向设计规格已声明的 checkpoint 或带理由的 IGNORE。输入文档未注册为权威独立依据（`document_mode=derive`，`documents={}`），因此映射只建立来源关联，不把文档内容升级为 `confirmed`；`FL-ORDER` 冲突、基线/批准缺口与待用户确认项保持 `open`/`inferred`。

```yaml
kind: line_map
dut: "BitMapFreeList_3"
sources:
- path: BitMapFreeList_3/design__freelist.md
  lines:
  - start: 1
    end: 1
    checkpoint: C-RETURN
  - start: 3
    end: 5
    checkpoint: IGNORE
    reason: 基线/来源声明与章节标题，不新增 DUT 行为约束
  - start: 7
    end: 7
    checkpoint: C-ALLOC
  - start: 9
    end: 9
    checkpoint: C-ORDER
  - start: 11
    end: 11
    checkpoint: C-PREFETCH
  - start: 13
    end: 13
    checkpoint: C-ORDER
  - start: 15
    end: 15
    checkpoint: IGNORE
    reason: 章节标题，无独立行为约束
  - start: 17
    end: 17
    checkpoint: C-ALLOC
  - start: 18
    end: 18
    checkpoint: C-CONGESTION
  - start: 19
    end: 19
    checkpoint: C-RESET
  - start: 20
    end: 20
    checkpoint: IGNORE
    reason: 采样相位/checker 方法要求，已纳入设计规格 3.3 与各 checkpoint observation
  - start: 21
    end: 21
    checkpoint: C-CAPACITY
  - start: 23
    end: 27
    checkpoint: IGNORE
    reason: 表格头/分隔行与其他 FreeList 变体行（rar/raw/replay），不在本 DUT 范围
  - start: 28
    end: 30
    checkpoint: C-CAPACITY
  - start: 32
    end: 35
    checkpoint: IGNORE
    reason: 章节标题/表格头与分隔行，无独立行为约束
  - start: 36
    end: 36
    checkpoint: C-RESET
  - start: 37
    end: 37
    checkpoint: C-ALLOC
  - start: 38
    end: 38
    checkpoint: C-IDLE
  - start: 39
    end: 39
    checkpoint: C-CAPACITY
  - start: 40
    end: 40
    checkpoint: C-RETURN
  - start: 41
    end: 41
    checkpoint: C-CONGESTION
  - start: 42
    end: 42
    checkpoint: C-OVERLAP
  - start: 43
    end: 43
    checkpoint: C-WRAP
  - start: 44
    end: 44
    checkpoint: C-PREFETCH
  - start: 45
    end: 45
    checkpoint: C-ORDER
  - start: 47
    end: 49
    checkpoint: IGNORE
    reason: 功能覆盖 reached/checked 方法要求与章节标题，不新增 DUT 行为
  - start: 51
    end: 51
    checkpoint: C-RETURN
  - start: 53
    end: 53
    checkpoint: C-ORDER
  - start: 54
    end: 54
    checkpoint: C-CONGESTION
  - start: 55
    end: 55
    checkpoint: C-RESET
  - start: 56
    end: 56
    checkpoint: C-RETURN
  - start: 58
    end: 58
    checkpoint: C-RETURN
  - start: 60
    end: 62
    checkpoint: IGNORE
    reason: 章节标题与首轮/补例流程规则，不新增 DUT 行为
- path: BitMapFreeList_3/design__README.md
  lines:
  - start: 1
    end: 8
    checkpoint: IGNORE
    reason: 文档标题、来源/批准状态与工程层次范围说明，不新增 BitMapFreeList_3 行为约束
  - start: 9
    end: 26
    checkpoint: IGNORE
    reason: 真实层次树/相邻模块与出域说明，不含 BitMapFreeList_3 行为约束
  - start: 27
    end: 36
    checkpoint: IGNORE
    reason: 源码定义与实例化身份/基线信息（含本 DUT 生成名），已在设计规格 1 记录，无行为约束
  - start: 37
    end: 43
    checkpoint: IGNORE
    reason: 工程接口与事务模型概述（Wrapper 层），不在本叶块 BitMapFreeList_3 行为范围
  - start: 44
    end: 59
    checkpoint: IGNORE
    reason: 合同目录索引与维护规则，不新增 DUT 行为
  - start: 60
    end: 65
    checkpoint: IGNORE
    reason: 设计确认与未确认边界说明（其他模块缺口），不新增本 DUT 行为；来源缺口已记录于设计规格 1.1
  - start: 66
    end: 75
    checkpoint: IGNORE
    reason: 当前切分/基线身份说明与映射表头，不新增 DUT 行为
  - start: 76
    end: 78
    checkpoint: IGNORE
    reason: 其他 FreeList 变体（rar/raw/replay）映射行，不在本 DUT 范围
  - start: 79
    end: 79
    checkpoint: IGNORE
    reason: 本 DUT 实例身份/放置位置映射，已在设计规格 1 记录，不含行为约束
  - start: 80
    end: 115
    checkpoint: IGNORE
    reason: 其他 DUT 映射行与映射免责声明，不在本 DUT 行为范围
- path: BitMapFreeList_3/verification__README.md
  lines:
  - start: 1
    end: 14
    checkpoint: IGNORE
    reason: 文档标题、工作索引说明与表头，不新增 DUT 行为
  - start: 15
    end: 17
    checkpoint: IGNORE
    reason: 其他 FreeList 变体工作索引行，不在本 DUT 范围
  - start: 18
    end: 18
    checkpoint: IGNORE
    reason: 本 DUT 工作索引/接入状态（历史骨架、合同与环境待实现），无行为约束
  - start: 19
    end: 54
    checkpoint: IGNORE
    reason: 其他 DUT 工作索引行与索引标记，不在本 DUT 行为范围
  - start: 55
    end: 62
    checkpoint: IGNORE
    reason: 验证侧状态、工程范围与历史基线说明，不新增本 DUT 行为
  - start: 63
    end: 70
    checkpoint: IGNORE
    reason: Wrapper 功能点/交互窗口与自检说明，不新增本 DUT 行为
  - start: 71
    end: 80
    checkpoint: IGNORE
    reason: 工程覆盖与证据索引，不新增本 DUT 行为
  - start: 81
    end: 88
    checkpoint: IGNORE
    reason: 工程当前问题与缺口（其他 DUT），不新增本 DUT 行为
  - start: 89
    end: 100
    checkpoint: IGNORE
    reason: 工程级验收完成条件与计划入口，不新增本 DUT 行为；本 DUT 退出约定见设计规格第6节
  - start: 101
    end: 125
    checkpoint: IGNORE
    reason: 事务适配限定接受范围与历史收据说明，不新增本 DUT 行为
- path: BitMapFreeList_3/verification__plan.md
  lines:
  - start: 1
    end: 75
    checkpoint: IGNORE
    reason: 计划标题、状态、工程层次、实例化位置与真实层次树上下文（含本 DUT 实例位置），不含 BitMapFreeList_3 行为约束
  - start: 76
    end: 76
    checkpoint: C-ALLOC
  - start: 77
    end: 87
    checkpoint: IGNORE
    reason: FreeList 家族与其他 DUT 变体映射/身份信息（含本 DUT 定义与实例化），已在设计规格 1 记录，不含行为约束
  - start: 88
    end: 88
    checkpoint: C-CAPACITY
  - start: 89
    end: 112
    checkpoint: IGNORE
    reason: 实施顺序、DUT 清单与功能组检查清单说明，不新增本 DUT 行为
  - start: 113
    end: 113
    checkpoint: C-ALLOC
  - start: 114
    end: 120
    checkpoint: IGNORE
    reason: 其他功能组必查项（CAM/Age/UncacheEntry/ESB/UQ/FWD），不在本 DUT 行为范围
  - start: 121
    end: 121
    checkpoint: C-RETURN
  - start: 122
    end: 179
    checkpoint: IGNORE
    reason: LoadQueue/StoreQueue 分支、组合层验收、通用合同门禁与采样/模型要求（其他 DUT 与通用流程），不新增本 DUT 行为；通用门禁已在设计规格 2/3 节承接
  - start: 180
    end: 180
    checkpoint: C-PREFETCH
  - start: 181
    end: 182
    checkpoint: IGNORE
    reason: 通用功能点观察/结果检查门禁要求，不新增本 DUT 行为
  - start: 183
    end: 183
    checkpoint: C-RETURN
  - start: 184
    end: 201
    checkpoint: IGNORE
    reason: 分层通过标准、完成条件与历史材料说明，不新增本 DUT 行为
```
