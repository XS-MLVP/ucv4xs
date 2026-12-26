
# SbufferData 验证规格

## 1. 范围与行为划分

本验证规格把 `ut_project/docs/spec/design/SbufferData.md` 的 4 个行为组、15 条功能要求（FC）与 15 个检查点（CK）展开为可执行的硬件事务场景与结果矩阵。全部要求当前均为 `basis: inferred`（`UTProject(action="inspect")` 返回 `documents: {}`，无设计 owner 签核的独立规格），因此本文件只声明“待验证什么、怎样判对错、何时算完成”，不记录尚未执行的 pass/fail；实际结果留在 `docs/reviews/` 或交付报告并引用同轮 run/nodeid。

硬件事务约定（端口级，非测试 API 名）：

- **写请求事务**：写请求生产者在 `io_writeReq_0_*` / `io_writeReq_1_*` 上驱动 `valid=1` 及 `bits_wvec[15:0]`、`bits_data[127:0]`、`bits_mask[15:0]`、`bits_vwordOffset[43:0]`、`bits_wline`。接口为 Valid-only（无 ready），请求在 `clock` 上升沿被 s1 捕获，下一上升沿由 s2 提交到存储；捕获沿后输出不得提前变化。单元测试代驱的上游仅承担“写请求生产者”接口角色，不把父块整机入队/行分配行为当作本层观察。
- **清理请求事务**：清理请求生产者在 `io_maskFlushReq_0_*` 上驱动 `valid=1` 与 `bits_wvec[15:0]`，同为 Valid-only，固定两拍（捕获沿 s1、下一上升沿 s2 提交）。
- **复位事件**：环境在 `reset` 端口施加异步高有效脉冲，清空全部 mask 并取消在途流水项；data 阵列无复位。
- **消费者观察**：消费者在 `io_dataOut_<line>_<lane>_<byte>` 与 `io_maskOut_<line>_<lane>_<byte>`（16 行 × 4 lane × 16 字节）上，于捕获沿后与提交沿后采样输出快照并比较。输出为寄存器驱动，提交沿后更新、空闲拍保持。
- **结果域**：捕获沿不提前变化、提交沿精确更新、未选中行/lane/字节保持、无效请求无副作用、同拍组合优先级、固定两拍延迟、空闲保持、复位清 mask 与未初始化 data 不比较。

### 1.1 行为族 × 结果域矩阵

| 行为族 × 结果域 | 正常字节写 | 整行广播 / lane / 多位图 | 无效请求无副作用 | 同拍组合 | 复位 | 时序与未初始化边界 |
|---|---|---|---|---|---|---|
| 写请求（FC-BYTE-MASK-WRITE、FC-WLINE-BROADCAST、FC-LANE-SELECT、FC-WVEC-MULTILINE、FC-INVALID-WRITE、FC-DUAL-PORT、FC-WRITE-ACCUM） | `planned`：S-BYTE-MASK-WRITE、S-WRITE-ACCUM | `planned`：S-WLINE-ZERO、S-LANE-SELECT、S-WVEC-MULTILINE；`gap`：S-WLINE-NONZERO、S-LANE-ALIAS | `planned`：S-INVALID-WRITE | `planned`：S-DUAL-PORT-MERGE；`gap`：S-DUAL-PORT-OVERLAP | — | — |
| 清理请求（FC-FLUSH-LINE、FC-FLUSH-WVEC、FC-FLUSH-WRITE-CONCURRENT、FC-FLUSH-INVALID） | `planned`：S-FLUSH-LINE | `planned`：S-FLUSH-WVEC | `planned`：S-FLUSH-INVALID | `planned`：S-FLUSH-WRITE-SAME、S-FLUSH-WRITE-DIFF | — | — |
| 复位（FC-RESET） | — | — | — | — | `planned`：S-RESET-IDLE；`gap`：S-RESET-INFLIGHT | — |
| 时序与观察边界（FC-TIMING-LATENCY、FC-IDLE-STABLE、FC-DATA-UNINIT） | — | — | — | — | — | `planned`：S-TIMING-LATENCY、S-IDLE-STABLE、S-DATA-UNINIT |

表中 `planned` 表示场景已安排、待后续同轮运行实际比较；`gap` 表示当前缺独立规格判据、暂不声称已验证，关闭条件见第 6 节。本表不包含尚未分类的输入：模块级合法域（多行 wvec、wline 非零 payload、双端口同字节重叠、vwordOffset 高位 don't-care）均已单列处置，不放入“其他”兜底。

## 2. 来源映射与独立 oracle

### 2.1 行为族到场景的来源映射

| 行为组 | 要求（FC） | 场景 | 来源定位（inferred） | 本层 / 出域 / 未证明 |
|---|---|---|---|---|
| FG-WRITE | FC-BYTE-MASK-WRITE | S-BYTE-MASK-WRITE | Sbuffer.scala:133-161；SbufferData.sv:4177-4187,11057-11080,16423-16435 | 本层字节级 merge；父块入队/行分配出域 |
| FG-WRITE | FC-WLINE-BROADCAST | S-WLINE-ZERO、S-WLINE-NONZERO | Sbuffer.scala:150-156；SbufferData.sv:4185-4187,11057-11061,16423-16424 | 零 payload 本层；非零 payload 模块能力未证明 |
| FG-WRITE | FC-LANE-SELECT | S-LANE-SELECT、S-LANE-ALIAS | Sbuffer.scala:141,151；SbufferData.sv:15158,4177-4187 | 低 2 位选 lane 本层；高位 don't-care 未证明 |
| FG-WRITE | FC-WVEC-MULTILINE | S-WVEC-MULTILINE | Sbuffer.scala:136；SbufferData.sv:4177-4178,7425-7426 | 模块级多位图本层；父块 one-hot 出域 |
| FG-WRITE | FC-INVALID-WRITE | S-INVALID-WRITE | Sbuffer.scala:136-137；SbufferData.sv:4177-4178 | 本层 |
| FG-WRITE | FC-DUAL-PORT | S-DUAL-PORT-MERGE、S-DUAL-PORT-OVERLAP | Sbuffer.scala:133-161；SbufferData.sv:11057-11070,15154-15165,15250-15255 | 非重叠合并本层；同字节优先级未证明 |
| FG-WRITE | FC-WRITE-ACCUM | S-WRITE-ACCUM | Sbuffer.scala:154-157；SbufferData.sv:11057-11070,16423-16435 | 本层 |
| FG-FLUSH | FC-FLUSH-LINE | S-FLUSH-LINE | Sbuffer.scala:118-130；SbufferData.sv:18855-18886,16423-16424 | 本层；DCache 响应到 wvec 映射出域 |
| FG-FLUSH | FC-FLUSH-WVEC | S-FLUSH-WVEC | Sbuffer.scala:120；SbufferData.sv:18855-18886 | 模块级多位图本层；父块 one-hot 出域 |
| FG-FLUSH | FC-FLUSH-WRITE-CONCURRENT | S-FLUSH-WRITE-SAME、S-FLUSH-WRITE-DIFF | Sbuffer.scala:123-157；SbufferData.sv:16423-16424 | 本层同拍优先级；父块并发调度出域 |
| FG-FLUSH | FC-FLUSH-INVALID | S-FLUSH-INVALID | Sbuffer.scala:120；SbufferData.sv:18855-18856 | 本层 |
| FG-RESET | FC-RESET | S-RESET-IDLE、S-RESET-INFLIGHT | Sbuffer.scala:109-115；SbufferData.sv:15347-16421 | 清 mask 本层；在途取消边界未证明 |
| FG-TIMING | FC-TIMING-LATENCY | S-TIMING-LATENCY | Sbuffer.scala:137-138；SbufferData.sv:11057-11070,16423-16424,18887-18918 | 本层固定两拍 |
| FG-TIMING | FC-IDLE-STABLE | S-IDLE-STABLE | Sbuffer.scala:187-188；SbufferData.sv:22398-24445 | 本层 |
| FG-TIMING | FC-DATA-UNINIT | S-DATA-UNINIT | SbufferData.sv:11057-15153,18926-18955；Sbuffer.scala:107 | 本层 known 账本；未写字节无预期 |

### 2.2 oracle 来源、适用范围与独立性

| oracle 项 | 来源与版本 | 适用域 | 独立性说明 | 待确认 |
|---|---|---|---|---|
| 字节级 data/mask/known 输入历史模型 | `ut_project/docs/spec/design/SbufferData.md` 第 5 节 inferred 要求，对应真实 RTL 行段 | 全部 15 条 FC 的已声明合法域 | 模型只由已接受端口事务历史（`valid`、`wvec`、`mask`、`data`、`vwordOffset`、`wline`、`reset`）维护，不读取 DUT 内部寄存器/输出自证；但语义本身来自 RTL 推断，属 characterization 候选，不是 confirmed 独立规格 | 设计 owner 签核规格并登记 `ut_documents` 后复核 |
| 固定两拍相位期望 | 同上 FC-TIMING-LATENCY | 写与清理请求 | 按“捕获沿 s1、下一上升沿 s2 提交”逐拍推导，不采样 DUT 内部 s1/s2 | 独立规格确认固定延迟 |
| 复位清 mask 固定期望 | 同上 FC-RESET | 复位期间与释放后 maskOut | mask 全 0 由合同定义，不从 DUT 输出反推 | 复位生效沿与在途取消 |
| 同拍 flush+write 最终 mask | 同上 FC-FLUSH-WRITE-CONCURRENT | 同行/异行同拍 | 模型按先清后写（写置位覆盖）计算，与 RTL 行段一致但为推断 | 独立规格确认优先级 |
| 双端口同字节优先级 | 生成 RTL 赋值顺序推断 | S-DUAL-PORT-OVERLAP | 无独立 oracle，保留 gap | 独立规格确认端口优先级 |

**禁止自证**：任何场景都不得用 DUT 当前输出初始化 expected，不得读取 DUT 内部信号作为答案；比较基准只来自输入历史与已声明要求。未写字节的 data 不在 known 账本中，不比较也不判错。

## 3. 场景清单与结果矩阵

以下 YAML 块为机器可读的场景与结果矩阵；每行唯一 `id`，`scenario` 与 `checkpoint` 属于同一 FC，`outcome` 不重复，`planned` 仅用于 `active` 场景，`gap` 附关闭条件 `reason`。

```yaml
kind: verification
dut: SbufferData
behavior_matrix:
  - id: M-BYTE-SINGLE
    scenario: S-BYTE-MASK-WRITE
    checkpoint: CK-BYTE-MASK-WRITE
    outcome: 单字节 mask 写：捕获沿输出不变，提交沿仅该字节 data 与 mask 更新
    status: planned
  - id: M-BYTE-ZERO
    scenario: S-BYTE-MASK-WRITE
    checkpoint: CK-BYTE-MASK-WRITE
    outcome: 全 0 mask 有效写：请求被接受进入流水，捕获沿与提交沿后 data 与 mask 均保持原值，无字节被置位
    status: planned
  - id: M-BYTE-MULTI
    scenario: S-BYTE-MASK-WRITE
    checkpoint: CK-BYTE-MASK-WRITE
    outcome: 多字节子集 mask 写：命中字节更新、未命中字节 data 与 mask 保持
    status: planned
  - id: M-BYTE-ALL
    scenario: S-BYTE-MASK-WRITE
    checkpoint: CK-BYTE-MASK-WRITE
    outcome: 全 1 mask 写：目标 lane 16 字节与 16 mask 位全部更新
    status: planned
  - id: M-BYTE-UNSELECTED
    scenario: S-BYTE-MASK-WRITE
    checkpoint: CK-BYTE-MASK-WRITE
    outcome: 未选中行与未选中 lane 保持原值
    status: planned
  - id: M-WLINE-ZERO
    scenario: S-WLINE-ZERO
    checkpoint: CK-WLINE-BROADCAST
    outcome: wline=1 零 payload：目标行 4 lane 全部 data 为 0 且 64 mask 位全为 1
    status: planned
  - id: M-WLINE-IGNORE-MASK
    scenario: S-WLINE-ZERO
    checkpoint: CK-WLINE-BROADCAST
    outcome: wline=1 忽略原 mask（mask=0 与部分置位均广播整行）
    status: planned
  - id: M-WLINE-OTHER-ROWS
    scenario: S-WLINE-ZERO
    checkpoint: CK-WLINE-BROADCAST
    outcome: wline 广播时未置位行 data 与 mask 不变
    status: planned
  - id: M-WLINE-NONZERO
    scenario: S-WLINE-NONZERO
    checkpoint: CK-WLINE-BROADCAST
    outcome: wline=1 非零 payload 广播到目标行 4 lane
    status: gap
    reason: 设计 owner 未确认 wline=1 非零 payload 是否属于模块级合同（父块仅发零 payload）；取得独立规格后补定向比较，当前不声称已验证
  - id: M-LANE-EACH
    scenario: S-LANE-SELECT
    checkpoint: CK-LANE-SELECT
    outcome: vwordOffset[1:0] 取 0..3 分别选中对应 lane，其余 3 个 lane 不变
    status: planned
  - id: M-LANE-HIGH-ALIAS
    scenario: S-LANE-ALIAS
    checkpoint: CK-LANE-SELECT
    outcome: vwordOffset[43:2] 不同但低 2 位相同时落到同一 lane
    status: gap
    reason: 设计 owner 未确认 44-bit vwordOffset 高位 don't-care 与 lane 别名属于模块合同；取得独立规格后补定向比较
  - id: M-WVEC-TWO
    scenario: S-WVEC-MULTILINE
    checkpoint: CK-WVEC-MULTILINE
    outcome: wvec 两行位图：两个置位行同步更新、未置位行不变
    status: planned
  - id: M-WVEC-MANY
    scenario: S-WVEC-MULTILINE
    checkpoint: CK-WVEC-MULTILINE
    outcome: wvec 多行与全 16 行位图：全部置位行同步更新且无遗漏
    status: planned
  - id: M-INVALID-WRITE
    scenario: S-INVALID-WRITE
    checkpoint: CK-INVALID-WRITE
    outcome: writeReq.valid=0 且 wvec/mask/data 任意时请求拍及后续空闲拍无任何更新
    status: planned
  - id: M-INVALID-WRITE-WLINE
    scenario: S-INVALID-WRITE
    checkpoint: CK-INVALID-WRITE
    outcome: writeReq.valid=0 且 wline=1 时不产生整行广播副作用
    status: planned
  - id: M-DUAL-DIFFLINE
    scenario: S-DUAL-PORT-MERGE
    checkpoint: CK-DUAL-PORT
    outcome: 两端口同拍异行写入各自生效且互不干扰
    status: planned
  - id: M-DUAL-DIFFLANE
    scenario: S-DUAL-PORT-MERGE
    checkpoint: CK-DUAL-PORT
    outcome: 两端口同拍同行异 lane 写入各自生效
    status: planned
  - id: M-DUAL-DISJOINT
    scenario: S-DUAL-PORT-MERGE
    checkpoint: CK-DUAL-PORT
    outcome: 两端口同拍同 lane 不重叠字节合并生效且互不破坏
    status: planned
  - id: M-DUAL-OVERLAP
    scenario: S-DUAL-PORT-OVERLAP
    checkpoint: CK-DUAL-PORT
    outcome: 两端口同拍同字节重叠时 1 号端口覆盖 0 号端口
    status: gap
    reason: 设计 owner 未确认双端口同字节优先级是否为模块合同要求及父块合法并发域；取得独立规格后补定向比较，不把同字节竞争当父块常规并发域
  - id: M-ACCUM-MASK
    scenario: S-WRITE-ACCUM
    checkpoint: CK-WRITE-ACCUM
    outcome: 同一行连续多拍跨 lane 与子集 mask 写时 mask 逐拍累积
    status: planned
  - id: M-ACCUM-OVERWRITE
    scenario: S-WRITE-ACCUM
    checkpoint: CK-WRITE-ACCUM
    outcome: 同一 lane 后写只替换命中字节，未命中字节 data 与 mask 保持
    status: planned
  - id: M-FLUSH-LINE-CLEAR
    scenario: S-FLUSH-LINE
    checkpoint: CK-FLUSH-LINE
    outcome: 目标行 64 个 mask 位提交沿后清 0 且已知 data 字节保留
    status: planned
  - id: M-FLUSH-LINE-OTHER
    scenario: S-FLUSH-LINE
    checkpoint: CK-FLUSH-LINE
    outcome: 清理未置位行的 mask 与 data 不变
    status: planned
  - id: M-FLUSH-WVEC-MULTI
    scenario: S-FLUSH-WVEC
    checkpoint: CK-FLUSH-WVEC
    outcome: wvec 两行、多行与全 16 行位图的所有置位行 mask 清 0
    status: planned
  - id: M-FLUSH-WVEC-UNSET
    scenario: S-FLUSH-WVEC
    checkpoint: CK-FLUSH-WVEC
    outcome: 清理多位图时未置位行 mask 与 data 保持
    status: planned
  - id: M-FLUSH-WRITE-SAME-MASK
    scenario: S-FLUSH-WRITE-SAME
    checkpoint: CK-FLUSH-WRITE-CONCURRENT
    outcome: 同行同拍清理加部分 mask 写：先清后写，仅写命中位 mask=1、未写位 mask=0、data 保留并更新
    status: planned
  - id: M-FLUSH-WRITE-SAME-WLINE
    scenario: S-FLUSH-WRITE-SAME
    checkpoint: CK-FLUSH-WRITE-CONCURRENT
    outcome: 同行同拍清理加 wline 广播：整行 64 个 mask 置 1 且 data 广播
    status: planned
  - id: M-FLUSH-WRITE-DIFF
    scenario: S-FLUSH-WRITE-DIFF
    checkpoint: CK-FLUSH-WRITE-CONCURRENT
    outcome: 异行同拍清理与写互不影响
    status: planned
  - id: M-FLUSH-INVALID
    scenario: S-FLUSH-INVALID
    checkpoint: CK-FLUSH-INVALID
    outcome: maskFlushReq.valid=0 且 wvec 任意时请求拍及后续空闲拍 mask 无变化
    status: planned
  - id: M-RESET-MASK-CLEAR
    scenario: S-RESET-IDLE
    checkpoint: CK-RESET
    outcome: 复位期间与释放后全部 1024 个 maskOut 位清 0
    status: planned
  - id: M-RESET-NEW-WRITE
    scenario: S-RESET-IDLE
    checkpoint: CK-RESET
    outcome: 复位释放后新写请求按固定两拍延迟出现
    status: planned
  - id: M-RESET-INFLIGHT-CANCEL
    scenario: S-RESET-INFLIGHT
    checkpoint: CK-RESET
    outcome: 写或清理在途时复位：在途请求被取消、释放后不写回旧 payload
    status: gap
    reason: 设计 owner 未确认复位生效沿、在途写与清理取消语义及 data 无复位要求；取得独立规格后补定向比较，当前不声称已验证在途取消
  - id: M-LATENCY-WRITE
    scenario: S-TIMING-LATENCY
    checkpoint: CK-TIMING-LATENCY
    outcome: 写请求捕获沿后输出不变、下一上升沿提交精确更新
    status: planned
  - id: M-LATENCY-FLUSH
    scenario: S-TIMING-LATENCY
    checkpoint: CK-TIMING-LATENCY
    outcome: 清理请求捕获沿后输出不变、下一上升沿提交精确清 mask
    status: planned
  - id: M-LATENCY-NO-EARLY
    scenario: S-TIMING-LATENCY
    checkpoint: CK-TIMING-LATENCY
    outcome: 背靠背请求各按固定两拍依次提交，无提前一拍或延迟一拍
    status: planned
  - id: M-IDLE-STABLE
    scenario: S-IDLE-STABLE
    checkpoint: CK-IDLE-STABLE
    outcome: 无有效请求且无在途提交时连续空闲拍 dataOut 与 maskOut 逐位保持
    status: planned
  - id: M-UNINIT-KNOWN
    scenario: S-DATA-UNINIT
    checkpoint: CK-DATA-UNINIT
    outcome: 已写字节 dataOut 与输入历史 known 账本逐字节一致
    status: planned
  - id: M-UNINIT-UNWRITTEN
    scenario: S-DATA-UNINIT
    checkpoint: CK-DATA-UNINIT
    outcome: 未写字节不比较 dataOut 且对应 maskOut 必须为 0
    status: planned
scenarios:
  - id: S-BYTE-MASK-WRITE
    requirement: FC-BYTE-MASK-WRITE
    stimulus: "复位释放后，写请求生产者在上升沿前于 io_writeReq_0 驱动 valid=1、wvec 选中单行（如行 0）、wline=0、vwordOffset[1:0]=0、mask 依次取全 0 16'h0000、单字节 16'h0001、多字节子集 16'h0089、全 1 16'hFFFF，payload 各字节取互不相同非零值；io_writeReq_1.valid=0，请求间留空闲拍以观察提交。"
    expected: "捕获上升沿后 dataOut/maskOut 相对请求前不变；下一上升沿提交后，仅 wvec 选中行、低 2 位选中 lane 内 mask[b]=1 的字节 data 更新为 payload 对应字节且 mask 置 1，mask[b]=0 字节保持原 data/mask，其他行与 lane 完全不变；mask=0 时请求仍按固定两拍被接受但无任何字节或 mask 更新；未写过字节不比较。"
    oracle: "由已接受 writeReq 输入历史维护的字节级 data/mask/known 账本模型（不读取 DUT 内部状态），语义依据 inferred 要求 FC-BYTE-MASK-WRITE。"
    completion: "逐请求比较捕获沿快照（应等于前态）与提交沿快照（应等于模型）；全部请求后等待一个提交窗口并确认无残留未提交更新且未选中位置未变。"
    status: active
  - id: S-WLINE-ZERO
    requirement: FC-WLINE-BROADCAST
    stimulus: "复位释放后，写请求生产者在上升沿前于 io_writeReq_0 驱动 valid=1、wvec 选中单行、wline=1、payload 全 0、mask 分别取 16'h0000 与部分置位 16'h0001；io_writeReq_1.valid=0，请求间留空闲拍。"
    expected: "捕获沿后输出不变；提交沿后目标行 4 个 lane 的 16 字节均为 0、该行 64 个 mask 位全为 1（忽略原 mask），其余行 data/mask 不变。"
    oracle: "输入历史模型按 wline=1 分支对目标行做整行广播并置全 mask，语义依据 inferred 要求 FC-WLINE-BROADCAST 及父块零 payload 可达域。"
    completion: "对零 payload 与部分 mask 各请求比较捕获沿与提交沿快照；确认提交沿后目标行 4 lane 全 0 与 64 mask 全 1，其余行未变。"
    status: active
  - id: S-WLINE-NONZERO
    requirement: FC-WLINE-BROADCAST
    stimulus: "复位释放后，写请求生产者在上升沿前于 io_writeReq_0 驱动 valid=1、wvec 选中单行、wline=1、payload 为互不相同的非零 128-bit 数据（如按字节 0x01..0x10），mask 任意。"
    expected: "按生成 RTL 推断应把 16 字节 payload 复制到目标行 4 个 lane 并置该行 64 个 mask 位全 1；该行为是否属于模块合同及是否允许父块外非零 payload 尚待确认。"
    oracle: "仅从生成 RTL 推断的候选行为，无设计 owner 签核的独立规格，当前不作为独立 oracle。"
    completion: "取得独立规格确认模块级非零 payload 合法域后按该合同补定向比较并关闭；当前保留 gap，不计入已证明。"
    status: deferred
    reason: "设计 owner 未确认 wline=1 非零 payload 是否属于模块级合同（父块仅发零 payload）；需独立规格确认后再补定向比较。"
  - id: S-LANE-SELECT
    requirement: FC-LANE-SELECT
    stimulus: "复位释放后，写请求生产者在上升沿前于 io_writeReq_0 驱动 valid=1、wvec 选中同一行、wline=0、mask=16'hFFFF、payload 各 lane 取可区分不同值，vwordOffset[43:2]=0 且 vwordOffset[1:0] 依次遍历 0、1、2、3；每次请求间留空闲拍。"
    expected: "每次请求捕获沿后输出不变；提交沿后仅 vwordOffset[1:0] 选中的 lane 的 16 字节 data 与 16 mask 位更新为对应 payload，其余 3 个 lane 保持原值。"
    oracle: "输入历史模型按 vwordOffset[1:0] 选择 lane 并对 4 个 lane 分别记录 data/mask，语义依据 inferred 要求 FC-LANE-SELECT。"
    completion: "遍历 4 个低 2 位取值，逐请求比较捕获沿与提交沿快照，确认每个 lane 恰被其索引选中且其他 lane 未被误写。"
    status: active
  - id: S-LANE-ALIAS
    requirement: FC-LANE-SELECT
    stimulus: "复位释放后，写请求生产者在上升沿前于 io_writeReq_0 驱动 valid=1、wvec 选中同一行、wline=0、mask=16'hFFFF，保持 vwordOffset[1:0] 相同（如 0）而令 vwordOffset[43:2] 取不同非零高位（如 0x1、0x2），payload 取可区分值。"
    expected: "按生成 RTL 推断高位不参与选择、两次写应落到同一 lane；高位 don't-care 是否属于模块合同尚待确认。"
    oracle: "仅从生成 RTL 捕获切片 vwordOffset[1:0] 推断，无独立签核规格。"
    completion: "独立规格确认 vwordOffset[43:2] don't-care 与 lane 别名语义后补定向比较并关闭；当前保留 gap。"
    status: deferred
    reason: "设计 owner 未确认 44-bit vwordOffset 高位 don't-care 与 lane 别名属于模块合同；需独立规格确认后补定向比较。"
  - id: S-WVEC-MULTILINE
    requirement: FC-WVEC-MULTILINE
    stimulus: "复位释放后，写请求生产者在上升沿前于 io_writeReq_0 驱动 valid=1、wline=0、mask=16'hFFFF、vwordOffset[1:0]=0、payload 固定，wvec 依次取两行位图 16'h0005、多行位图 16'hAAAA 与全 16 行 16'hFFFF；请求间留空闲拍。"
    expected: "捕获沿后输出不变；提交沿后 wvec 每个置位行在目标 lane 按 payload 更新且 mask 置 1，未置位行 data/mask 完全不变。"
    oracle: "输入历史模型对 wvec 每个置位行独立应用同一写操作，语义依据 inferred 要求 FC-WVEC-MULTILINE。"
    completion: "对两行、多行、全 16 行位图逐请求比较提交沿快照，确认所有置位行更新、未置位行未变且无遗漏行。"
    status: active
  - id: S-INVALID-WRITE
    requirement: FC-INVALID-WRITE
    stimulus: "复位释放并建立已知非零 mask 后，写请求生产者在上升沿前于 io_writeReq_0 驱动 valid=0，同时 wvec、mask、data、vwordOffset 取任意非零值并覆盖 wline=0 与 wline=1；io_writeReq_1.valid=0；请求拍后连续保持空闲两拍。"
    expected: "请求拍及后续空闲拍的 dataOut/maskOut 与请求前已知快照逐位逐字节一致；无效请求不进入流水、不产生任何延迟更新或整行广播。"
    oracle: "输入历史模型在 valid=0 时不改变任何行、lane 或字节，语义依据 inferred 要求 FC-INVALID-WRITE。"
    completion: "比较请求拍、捕获沿后、提交沿后与再一空闲拍快照均保持不变，确认两拍窗口内无副作用。"
    status: active
  - id: S-DUAL-PORT-MERGE
    requirement: FC-DUAL-PORT
    stimulus: "复位释放后，同一上升沿前由两个写请求生产者分别在 io_writeReq_0 与 io_writeReq_1 驱动 valid=1，分别覆盖异行（行 0 与行 1）、同行异 lane（行 2 lane 0 与 lane 1）、同行同 lane 不重叠字节（mask 16'h00FF 与 16'hFF00）；请求间留空闲拍。"
    expected: "捕获沿后输出不变；提交沿后两端口各自命中的字节都更新且互不破坏，非重叠字节合并结果与输入历史一致，未选中位置不变。"
    oracle: "输入历史模型对两端口同拍事务按不同字节并集合并，语义依据 inferred 要求 FC-DUAL-PORT 的非重叠部分。"
    completion: "对异行、异 lane、同 lane 不重叠三类同拍组合逐项比较提交沿快照，确认两端口写入均生效且无覆盖丢失。"
    status: active
  - id: S-DUAL-PORT-OVERLAP
    requirement: FC-DUAL-PORT
    stimulus: "复位释放后，同一上升沿前两个写请求生产者分别在 io_writeReq_0 与 io_writeReq_1 驱动 valid=1，命中同一行同一 lane 的同一字节（重叠 mask 位），payload 取不同值，并包含部分重叠与全重叠。"
    expected: "按生成 RTL 赋值顺序推断 1 号端口覆盖 0 号端口；该同字节优先级是否为模块合同及父块合法并发域尚待确认。"
    oracle: "仅从生成 RTL 赋值顺序推断的候选优先级，无独立签核规格。"
    completion: "独立规格确认同字节端口优先级合同后补定向比较并关闭；当前保留 gap，不把同字节竞争当作父块常规并发域。"
    status: deferred
    reason: "设计 owner 未确认双端口同字节重叠的端口优先级是否为模块合同要求及父块合法并发域；需独立规格确认后补定向比较。"
  - id: S-WRITE-ACCUM
    requirement: FC-WRITE-ACCUM
    stimulus: "复位释放后，写请求生产者连续多拍在 io_writeReq_0 驱动 valid=1、wvec 选中同一行、wline=0，依次写 lane 0 子集 mask 16'h0001、lane 0 另一子集 16'h0002、lane 1 全字节、lane 2 与 lane 3 部分字节，再对 lane 0 已写字节用新 payload 与子集 mask 复写；每拍均记录输入。"
    expected: "每个请求在其提交沿后只更新命中字节 data 与置位 mask，后写不清除未命中字节的 data/mask，整行 mask 随各拍累积，各 lane 独立。"
    oracle: "输入历史模型按拍序维护逐字节 data/mask/known，语义依据 inferred 要求 FC-WRITE-ACCUM。"
    completion: "对每个请求提交沿后整行 4 lane mask 与已知 data 逐拍比较，确认累积与子集覆盖正确，最后一拍提交后无残留更新。"
    status: active
  - id: S-FLUSH-LINE
    requirement: FC-FLUSH-LINE
    stimulus: "复位释放后先由写请求生产者向目标行 3 写多个 lane 建立已知非零 mask 与 data 并等待提交；再由清理请求生产者在上升沿前于 io_maskFlushReq_0 驱动 valid=1、wvec 仅置位行 3；请求间留空闲拍。"
    expected: "清理请求捕获沿后输出不变；提交沿后行 3 全部 64 个 mask 位为 0，行 3 已知 data 字节保持写入值，其余行 mask/data 不变。"
    oracle: "输入历史模型对 maskFlushReq 置位行清 mask 且保留 data，语义依据 inferred 要求 FC-FLUSH-LINE。"
    completion: "比较清理捕获沿与提交沿快照，确认目标行 64 mask 清零、已知 data 保留、其他行未变且无残留在途清理。"
    status: active
  - id: S-FLUSH-WVEC
    requirement: FC-FLUSH-WVEC
    stimulus: "复位释放后由写请求生产者为多行建立已知非零 mask 并等待提交；再由清理请求生产者在上升沿前于 io_maskFlushReq_0 驱动 valid=1，wvec 依次取两行 16'h0003、多行 16'h0F0F 与全 16 行 16'hFFFF；请求间留空闲拍。"
    expected: "捕获沿后输出不变；提交沿后所有置位行 64 个 mask 位清 0、已知 data 保留，未置位行 mask/data 保持。"
    oracle: "输入历史模型对 wvec 每个置位行独立清 mask，语义依据 inferred 要求 FC-FLUSH-WVEC。"
    completion: "对两行、多行、全 16 行位图逐请求比较提交沿快照，确认置位行清零、未置位行保持、data 不变。"
    status: active
  - id: S-FLUSH-WRITE-SAME
    requirement: FC-FLUSH-WRITE-CONCURRENT
    stimulus: "复位释放后先为行 4 建立已知非零 mask 与 data 并提交；随后同一上升沿前由清理请求生产者于 io_maskFlushReq_0 驱动 valid=1、wvec 置位行 4，同时由写请求生产者于 io_writeReq_0 驱动 valid=1、wvec 置位行 4、wline=0 且 mask 为部分子集 16'h00F0；另一次同拍改用 wline=1。"
    expected: "捕获沿后输出不变；提交沿后行 4 mask 为清理后按写置位的结果（部分 mask 时仅写命中位为 1、其余位为 0；wline=1 时整行 64 位为 1），被写字节 data 更新、未被写字节 data 保留。"
    oracle: "输入历史模型按同拍清理优先、写置位覆盖规则计算最终 mask 与 data，语义依据 inferred 要求 FC-FLUSH-WRITE-CONCURRENT。"
    completion: "对部分 mask 与 wline 两种同行同拍组合比较提交沿快照，确认先清后写且 data 保留并更新命中字节，捕获沿未提前变化。"
    status: active
  - id: S-FLUSH-WRITE-DIFF
    requirement: FC-FLUSH-WRITE-CONCURRENT
    stimulus: "复位释放后先为行 5 与行 6 建立已知非零 mask 与 data 并提交；随后同一上升沿前由清理请求生产者于 io_maskFlushReq_0 驱动 valid=1、wvec 置位行 5，同时由写请求生产者于 io_writeReq_0 驱动 valid=1、wvec 置位行 6、wline=0、mask 部分置位。"
    expected: "捕获沿后输出不变；提交沿后行 5 mask 清 0 且 data 保留，行 6 按写 mask 更新 data/mask 且原 mask 保留未被写字节，两行互不影响。"
    oracle: "输入历史模型对异行清理与写分别应用，语义依据 inferred 要求 FC-FLUSH-WRITE-CONCURRENT。"
    completion: "比较提交沿快照，确认行 5 清零、行 6 按写更新且其余行不变，无跨行串扰。"
    status: active
  - id: S-FLUSH-INVALID
    requirement: FC-FLUSH-INVALID
    stimulus: "复位释放并建立已知非零 mask 后，清理请求生产者在上升沿前于 io_maskFlushReq_0 驱动 valid=0、wvec 取任意非零位图 16'hFFFF，请求拍后连续保持空闲两拍。"
    expected: "请求拍及后续空闲拍全部 1024 个 mask 位与请求前已知快照一致，无效清理不进入流水、不产生延迟清除。"
    oracle: "输入历史模型在 maskFlushReq.valid=0 时不改变任何 mask 位，语义依据 inferred 要求 FC-FLUSH-INVALID。"
    completion: "比较请求拍、捕获沿后、提交沿后与再一空闲拍 maskOut 快照均保持不变，确认两拍窗口内无副作用。"
    status: active
  - id: S-RESET-IDLE
    requirement: FC-RESET
    stimulus: "复位释放后先由写请求生产者写入多行多 lane 建立已知非零 mask 与 data 并提交；在空闲拍由环境在 reset 端口施加异步高有效复位脉冲，保持若干拍后释放；释放后再由写请求生产者发送新的合法写请求。"
    expected: "复位生效期间及释放后全部 1024 个 maskOut 位为 0；data 阵列无复位要求，不比较其保持或清零；复位释放后新写请求按固定两拍延迟更新对应 data/mask。"
    oracle: "输入历史模型在 reset 生效时清空全部 mask 并清空流水在途项，data 未知账本保留但按设计不要求比较，语义依据 inferred 要求 FC-RESET。"
    completion: "比较复位期间与释放后 maskOut 全 0，复位后新写按预期出现；不把 data 未初始化值判错。"
    status: active
  - id: S-RESET-INFLIGHT
    requirement: FC-RESET
    stimulus: "复位释放后，在写请求或清理请求已被捕获上升沿采样但尚未到达提交上升沿的窗口内，由环境在 reset 端口施加异步复位脉冲；释放后保持空闲并观察旧 payload 是否写回，再发送新请求。"
    expected: "按生成 RTL 推断复位会清 s2 在途有效标志与清理标志、取消在途写与清理，释放后旧 payload 不写回；在途取消语义与生效沿尚待独立规格确认。"
    oracle: "仅从生成 RTL 的异步复位分支推断，无设计 owner 签核的独立规格。"
    completion: "独立规格确认复位生效沿与在途取消语义后补定向比较并关闭；当前保留 gap，不声称已验证在途取消。"
    status: deferred
    reason: "设计 owner 未确认复位生效沿、在途写与清理取消及 data 无复位要求；需独立规格确认后补定向比较。"
  - id: S-TIMING-LATENCY
    requirement: FC-TIMING-LATENCY
    stimulus: "复位释放并处于已知空闲状态，由写请求生产者在上升沿前于 io_writeReq_0 驱动合法写请求（wline=0、wvec 单行、mask 单字节），在捕获上升沿后与下一上升沿后分别采样；再由清理请求生产者在另一空闲前态于 io_maskFlushReq_0 驱动合法清理请求同样采样；并发送背靠背两拍请求以区分固定两拍与提前或延迟。"
    expected: "每个请求捕获上升沿后输出相对请求前不变；提交上升沿（捕获沿后下一个上升沿）后精确出现该请求的 data/mask 更新；背靠背请求各自在其提交沿依次生效。"
    oracle: "输入历史模型按固定两拍（捕获沿进入 s1、下一上升沿 s2 提交）逐拍计算期望，语义依据 inferred 要求 FC-TIMING-LATENCY。"
    completion: "对写与清理分别比较捕获沿与提交沿快照，确认无提前变化、提交沿精确更新；背靠背序列逐拍比较完成且无额外拍更新。"
    status: active
  - id: S-IDLE-STABLE
    requirement: FC-IDLE-STABLE
    stimulus: "复位释放并完成若干写入与清理使输出稳定且无在途提交后，保持 io_writeReq_0/1.valid=0、io_maskFlushReq_0.valid=0 连续多拍空闲，每拍上升沿后采样 dataOut/maskOut。"
    expected: "连续空闲拍每个上升沿后的 dataOut/maskOut 与上一拍快照逐字节逐位一致，无自发变化。"
    oracle: "上一拍真实输出快照作为保持基准（无新输入则不改变状态），语义依据 inferred 要求 FC-IDLE-STABLE。"
    completion: "连续空闲拍逐拍比较输出快照相等，确认空闲期间无任何位变化。"
    status: active
  - id: S-DATA-UNINIT
    requirement: FC-DATA-UNINIT
    stimulus: "复位释放后仅由写请求生产者向某行某 lane 的若干字节（如 mask=16'h0001 与 16'h0100）写入已知非零 data，保留同 lane 其余字节及同行未写 lane 未写；等待提交后采样。"
    expected: "已写字节 dataOut 等于写入值且对应 maskOut=1；未写字节不比较其 dataOut（无复位且初始值未定义）但对应 maskOut 必须为 0；未写字节不被模型当作预期值判错。"
    oracle: "输入历史模型维护 known 账本，仅对已知字节比较 data、对全部 1024 个 mask 位比较 mask，语义依据 inferred 要求 FC-DATA-UNINIT。"
    completion: "比较已写字节 data 与全部 mask 位；确认未写字节未参与 data 比较且其 mask 为 0，未写字节 data 差异不判失败。"
    status: active
```

## 4. 观察点、禁止副作用与比较位置

| 观察项 | 端口/位置 | 采样沿 | 禁止副作用 | 比较方式 |
|---|---|---|---|---|
| dataOut 字节 | `io_dataOut_<line>_<lane>_<byte>`（16×4×16×8 bit） | 捕获沿后、提交沿后、空闲拍 | 未选中行/lane/字节不得改变；未写字节不比较 | 与 known 账本逐字节比较 |
| maskOut 位 | `io_maskOut_<line>_<lane>_<byte>`（16×4×16 bit） | 捕获沿后、提交沿后、空闲拍 | 未选中位置保持；无效请求无变化 | 全 1024 位逐位比较 |
| 写请求接受 | `io_writeReq_0/1_*` | 捕获上升沿 | Valid-only 无 ready，不得等待 ready | 输入历史记录每拍 `valid=1` 事务 |
| 清理请求接受 | `io_maskFlushReq_0_*` | 捕获上升沿 | Valid-only 无 ready | 输入历史记录每拍 `valid=1` 事务 |
| 复位 | `reset` | 异步生效沿 | 复位期间不驱动新事务（专门复位场景除外） | 复位期间与释放后 mask 全 0 |
| 相位 | 输出相对请求沿 | 捕获沿 vs 提交沿 | 捕获沿后输出不得提前变化 | 两沿快照分别与模型比较 |

- **checker/模型位置**：输入历史字节级参考模型与比较器在后续环境/参考模型阶段实现；本阶段只声明其职责与判据。比较器不读取 DUT 内部寄存器，不把 DUT 当前输出当作 expected。
- **每笔约束**：每个被接受请求按其捕获顺序逐笔核对；重复事务按拍序逐笔比较，不以最终快照代替中间拍。
- **仅一次/次数**：每个请求只在其提交沿产生一次更新；提交沿后仍无预期更新即判响应丢失/失败，出现额外更新即判副作用失败。
- **时序**：固定两拍，捕获沿不更新、提交沿更新；可变时延不适用（本 DUT 无 ready、固定延迟）。
- **完成义务**：每个 active 场景在真实 DUT 执行后，其全部 `planned` 矩阵单元都经 `ut_check` 以独立预期与实测值比较；失败后未走到的单元仍记缺证据。deferred/gap 场景在关闭前不计入通过。

## 5. 覆盖 bin 计划

后续覆盖组按 FC 与结果域建立，只在实际比较成功后采样，保留全部已定义 bin 分母，不因未命中删除 bin 或降低目标：

- 写：mask 单字节/多字节子集/全 1/全 0；wline=0/1 与 payload 零/非零；lane 0..3；wvec 单行/两行/多行/全 16 行；valid=0 的 wline=0/1；双端口异行/异 lane/同 lane 不重叠/同字节重叠；连续写累积与子集覆盖。
- 清理：单行/两行/多行/全 16 行；valid=0；同行同拍写（部分 mask/wline）；异行同拍写。
- 复位：空闲复位清 mask、释放后新写；在途写/清理复位取消（gap，确认后再设必验 bin）。
- 时序与边界：写与清理的捕获沿/提交沿相位；连续空闲拍保持；已写/未写字节（known/unknown 账本）。
- 交叉与结果域：只选合同适用结果域（完成更新、无副作用、保持、gap 边界），不为没有错误端口的 DUT 强加总线 fault 列。

## 6. 缺口、大空间抽样与残余范围

### 6.1 当前 gap 与关闭条件

| 场景 / 矩阵项 | 缺口 | 关闭条件 | 承接 |
|---|---|---|---|
| S-WLINE-NONZERO / M-WLINE-NONZERO | 无独立规格确认 wline=1 非零 payload 是否属模块合同 | 设计 owner 签核规格登记 `ut_documents` 并重启核对后补定向比较 | 设计 owner / 操作者 |
| S-LANE-ALIAS / M-LANE-HIGH-ALIAS | 无独立规格确认 vwordOffset[43:2] don't-care 与 lane 别名 | 同上 | 设计 owner |
| S-DUAL-PORT-OVERLAP / M-DUAL-OVERLAP | 无独立规格确认双端口同字节优先级与父块合法并发域 | 同上；同时说明父块 one-hot 与同字节竞争边界 | 设计 owner / 父块 |
| S-RESET-INFLIGHT / M-RESET-INFLIGHT-CANCEL | 无独立规格确认复位生效沿与在途写/清理取消 | 同上；补复位生效沿与取消后新事务比较 | 设计 owner |

### 6.2 大空间抽样理由

状态空间为 16 行 × 4 lane × 16 字节 × 2^16 mask × 2^128 data，不做全笛卡尔积。采用定向边界加代表性组合：mask 取单字节/多字节子集/全 1/全 0，data 取 0x00、0xFF、0xA5 与逐字节可区分值，wvec 取单行/两行/多行/全 16 行，lane 取 0..3，双端口取异行/异 lane/不重叠/重叠四类，复位取空闲与在途。该抽样能区分正确与常见错误实现（例如把 wline 当普通 mask、忽略 lane 低位、清理覆盖写、捕获沿提前更新、端口合并丢失、未写字节误比较）。高维随机组合与更多边界在后续约束随机阶段按场景补充；本阶段不声称已穷举全部状态。

### 6.3 残余与验收口径

- 全部 15 条 FC 仍为 `basis: inferred`，缺设计 owner 签核的独立 SbufferData 规格；即使全部 active 场景运行通过，按设计规格退出条件仍保持 INCOMPLETE，不得声称硬件通过。
- 4 个 deferred/gap 边界在独立资料确认前保持未证明，不计入已测。
- 本文件不填尚未执行的 pass/fail；实际 run、nodeid、覆盖计数与失败归因写入 `docs/reviews/` 与交付报告，并引用同轮证据。
- 本阶段只交付场景与结果矩阵；测试环境、参考模型、覆盖组与真实 DUT 运行由后续阶段完成。
