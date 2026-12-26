
# BitMapFreeList 验证规格

## 1. 范围、来源映射与依据状态

本规格依据 `ut_project/docs/spec/design/BitMapFreeList.md` 的 7 个 behavior_groups 与 7 条 requirements 展开；BMF-RESET、BMF-ALLOC、BMF-CAPACITY、BMF-REFILL、BMF-OVERLAP、BMF-WRAP 为 inferred，BMF-CONTRACT 为 open。`UTProject(action="inspect")` 返回 `document_mode=derive` 且 `documents={}`，没有启动时提供的独立 confirmed 输入文档，因此不把 RTL 推断写成 confirmed，也不把计划场景写成 PASS。

旧基线文档与当前 RTL 冲突的两侧证据继续保留：`BitMapFreeList/design__freelist.md`、`BitMapFreeList/verification__README.md`、`BitMapFreeList/design__README.md`、`BitMapFreeList/verification__plan.md` 描述的回收通道、四变体与额外端口不同于当前唯一 top `BitMapFreeList`（96/3）的位图窗口 RTL；不按 RTL 擅改要求，也不以旧文档充当当前 oracle。

| 输入事务/行为族 | 本层映射 | 出域与承接方 | 尚未证明或待确认 |
|---|---|---|---|
| 复位上升沿与释放后初态 | BMF-RESET，G-RESET；检查窗口 [0..5]、head/tail/windowCount/reservedMask 初值 | 复位期间有效事务由调用者禁止，上层承接 | 复位生效沿与旧在途事务终态无独立规格确认 |
| 确认前缀分配 io_allocateCount 与候选输出 io_allocateSlot/io_canAllocate | BMF-ALLOC、BMF-CAPACITY，G-ALLOC/G-CAPACITY；检查前缀消费、顺序交付与容量阈值 | 稀疏 lane 压紧 offset 与 allocated 状态维护由 LoadQueueRAR 承接 | 精确内部 windowCount 3..6 不可由单拍 canAllocate 区分，只能经后续拍间接观察 |
| 空闲所有权位图 io_freeBitmap | BMF-REFILL，G-REFILL；检查拍前位图按编号升序回填最多 3 个且去重 | 调用者维护 freeBitmap 合法性与释放历史 | reservedMask 无导出端口，只能经去重与再分配序列间接观察 |
| 同拍分配与释放 | BMF-OVERLAP，G-OVERLAP；检查净更新与回填空间按拍初 windowCount 判定 | 上层同拍分配/释放集成由父块承接 | 无独立规格确认拍初判定语义 |
| 多轮分配/释放复用 | BMF-WRAP，G-WRAP；检查 6 项环形窗口与 96 位位图的回绕和非 2 幂边界 | 上层多轮生命周期复用承接 | 无独立规格确认回绕与边界语义 |
| 独立要求来源 | BMF-CONTRACT，G-CONTRACT；保留旧文档与当前 RTL 冲突证据 | 用户/设计负责人确认目标语义或提供对应基线独立规格 | 全部正确性结论的独立依据未确认 |

## 2. 合法输入域与硬件事务时序

本层接口没有 valid/ready 握手，也没有 flush、redirect、取消或错误响应端口。单元测试中由代驱上游 agent 在 DUT 端口扮演调用者（生产者）角色，仅表示接口角色，不代表 LoadQueueRAR 整机行为。

- 生产者在 `clock` 上升沿前的稳态拍驱动 `io_freeBitmap[95:0]` 与 `io_allocateCount[1:0]`；DUT 在 `clock` 上升沿采样输入并更新窗口、指针、计数与保留位图。
- 输出 `io_allocateSlot_0..2[6:0]` 与 `io_canAllocate_0..2` 由当前寄存器组合产生；拍 t 上升沿前读到当前拍候选，上升沿后拍 t+1 读到更新后的候选。接收端与 checker 在有效前缀 `io_canAllocate_r=1` 上比较 `io_allocateSlot_r`，`io_canAllocate_r=0` 时为 don't-care 不比较。
- 合法分配域：`io_allocateCount` 取 0..3 且不超过 `io_canAllocate` 自第 0 位起的连续前缀长度（等价于不超过 windowCount 与 3）。调用者只按已确认前缀驱动计数；超连续前缀或超前缀计数为非法域。
- 合法位图域：`io_freeBitmap` 的 1 表示调用者当前空闲可回填；已缓存槽位（reservedMask 位）必须保持 1，已分配槽位为 0；释放表现为对应位由 0 变 1；不重复释放、不释放未持有槽位。
- 复位域：`reset` 为高有效异步复位；复位期间不发起有效分配或释放；复位释放后窗口初值已为 [0..5]，无额外预初始化拍。
- 回填时序：回填资格只看拍初 windowCount 与拍前 `io_freeBitmap & ~reservedMask`；新置 1 的空闲位在写入上升沿被采样并写入窗口，下一拍才作为 offer 可见，不在同拍组合可见；每拍最多回填 3 个最低编号槽位。
- 身份与粒度：槽位编号为 0..95 的 7 位整数，窗口保存槽位身份而非位号映射结果；独立账本以槽位编号集合、6 项窗口 FIFO 顺序与保留集合建模，不读取 DUT 内部信号。

## 3. 行为族 × 响应结果域矩阵

结果域只取本合同适用项。DUT 无错误、故障、重放、反压、取消或 flush 端口，这些域标为 na 并注明承接方；非法输入域单列为 out-of-domain，不用于追覆盖率。下表中的 planned 仅表示计划，尚未执行，不是 PASS。

| 行为族 × 结果域 | 正常分配完成 | 容量/前缀边界 | 回填接受与去重 | 同拍重叠净更新 | 复位与回绕 | 非法输入域 | 独立来源确认 |
|---|---|---|---|---|---|---|---|
| G-RESET | planned：S-RESET-INIT | planned：S-RESET-INIT 初值满窗 | na：复位期不发起有效释放，旧回填不保留由 S-RESET-MIDOP 观察 | na：复位期无有效同拍事务 | planned：S-RESET-INIT、S-RESET-MIDOP | out-of-domain：S-OOD-UPPER-BLOCK（复位期有效事务由调用者禁止） | gap：S-CONTRACT-SOURCE-GAP |
| G-ALLOC | planned：S-ALLOC-COUNT1/2/3 | planned：S-ALLOC-COUNT0 | na：本族只观察分配前缀 | planned：S-OVERLAP-ROOM/FULL/SUSTAIN | planned：S-RESET-MIDOP | out-of-domain：S-OOD-OVERALLOC | gap：S-CONTRACT-SOURCE-GAP |
| G-CAPACITY | planned：S-CAPACITY-FULL | planned：S-CAPACITY-ZERO/ONE/TWO/THREE/FULL | planned：S-REFILL-FULL-SUPPRESS | planned：S-OVERLAP-FULL | planned：S-RESET-INIT | out-of-domain：S-OOD-OVERALLOC | gap：S-CONTRACT-SOURCE-GAP |
| G-REFILL | planned：S-REFILL-SINGLE-LOW | planned：S-REFILL-FULL-SUPPRESS | planned：S-REFILL-MULTI-ASC/HIGH-BOUNDARY/DEDUP-RESERVED/NEXT-CYCLE | planned：S-OVERLAP-ROOM/FULL | planned：S-RESET-MIDOP | out-of-domain：S-OOD-FREEBITMAP | gap：S-CONTRACT-SOURCE-GAP |
| G-OVERLAP | planned：S-OVERLAP-ROOM | planned：S-OVERLAP-FULL | planned：S-OVERLAP-SUSTAIN | planned：S-OVERLAP-ROOM/FULL/SUSTAIN | planned：S-RESET-MIDOP | out-of-domain：S-OOD-OVERALLOC | gap：S-CONTRACT-SOURCE-GAP |
| G-WRAP | planned：S-WRAP-MULTI-ROUND | planned：S-WRAP-MULTI-ROUND 全池耗尽 | planned：S-WRAP-MULTI-ROUND | planned：S-OVERLAP-SUSTAIN | planned：S-WRAP-RING-ROTATE/EDGE-SLOTS/MULTI-ROUND | out-of-domain：S-OOD-FREEBITMAP | gap：S-CONTRACT-SOURCE-GAP |
| G-CONTRACT | gap：S-CONTRACT-SOURCE-GAP | gap：S-CONTRACT-SOURCE-GAP | gap：S-CONTRACT-SOURCE-GAP | gap：S-CONTRACT-SOURCE-GAP | gap：S-CONTRACT-SOURCE-GAP | out-of-domain：S-OOD-UPPER-BLOCK | gap：S-CONTRACT-SOURCE-GAP |

错误/故障响应、反压/取消/flush 作为适用性 na 在 behavior_matrix 中给出 reason；上层 LoadQueueRAR 父块集成与旧文档变体属于出域，见 S-OOD-UPPER-BLOCK。

## 4. 等价类划分与区分性样本

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言与 nodeid | 状态 |
|---|---|---|---|---|---|
| S-RESET-INIT | reset 释放后合法空闲位图与 allocateCount=0 | 复位初值固定来源单列 | 正确初值 [0..5] 与 111；错误算法输出全零或旧保留集 | 待后续实现并绑定同轮 run/nodeid | planned |
| S-RESET-MIDOP | 先分配/回填产生非初值窗口，再复位 | 活动期复位与上电复位历史不同，不能合并 | 正确回到 [0..5] 且无旧槽位；错误保留旧窗口 | 待后续实现并绑定同轮 run/nodeid | planned |
| S-ALLOC-COUNT0/1/2/3 | allocateCount 为合法前缀长度 0..3 | 不同确认数导致不同消费宽度与下一拍窗口头，分别拆分 | 正确按前缀顺序交付；错误跳项、重复或消费非法前缀外槽位 | 待后续实现并绑定同轮 run/nodeid | planned |
| S-CAPACITY-ZERO/ONE/TWO/THREE/FULL | windowCount 精确为 0/1/2/3/6 的合法前态 | canAllocate 单拍只区分 0/1/2/≥3，需拆分并用后续分配确认精确占用 | 正确阈值 >0/>1/>2；错误非连续前缀或 2 幂截断 | 待后续实现并绑定同轮 run/nodeid | planned |
| S-REFILL-SINGLE-LOW/MULTI-ASC/HIGH-BOUNDARY | 窗口有空位，拍前释放一个或多个未保留槽位 | 单/多槽位、编号升序、每拍上限与高编号边界形成不同等价类 | 正确升序最低 3 个；错误按释放顺序、每拍超过 3 个或编号截断 | 待后续实现并绑定同轮 run/nodeid | planned |
| S-REFILL-DEDUP-RESERVED | 已缓存槽位保持 freeBitmap=1，或释放后再次保持 1 | 保留集去重语义单列 | 正确不重复回填；错误把保留位再次回填导致重复交付 | 待后续实现并绑定同轮 run/nodeid | planned |
| S-REFILL-FULL-SUPPRESS/NEXT-CYCLE | 满窗有空闲位，或空窗在拍前置位 | 回填资格与可见拍不同，不能合并 | 正确满窗抑制且写入沿后下一拍可见；错误同拍提前可见或满窗溢出 | 待后续实现并绑定同轮 run/nodeid | planned |
| S-OVERLAP-ROOM/FULL/SUSTAIN | 同拍合法分配与释放，覆盖有余量、满窗与持续 3 项 | 拍初空间判定与同拍腾空判定在满窗和持续序列上可区分 | 正确 refillCount 只看拍初 windowCount；错误用同拍 allocateCount 立即腾空回填 | 待后续实现并绑定同轮 run/nodeid | planned |
| S-WRAP-MULTI-ROUND/RING-ROTATE/EDGE-SLOTS | 多轮耗尽并释放全池，含槽位 0/95 与 6 项指针回绕 | 多轮回绕、环形顺序与边界身份分别拆分 | 正确 0..95 每轮各一次；错误按 64 取模、4 项窗口或出现陈旧/重复槽位 | 待后续实现并绑定同轮 run/nodeid | planned |
| S-CONTRACT-SOURCE-GAP | 独立规格未确认 | open 来源单列，不作为功能反例 | 无独立 oracle，不得定义 pass/fail | 待独立规格确认 | gap |
| S-OOD-OVERALLOC/FREEBITMAP/UPPER-BLOCK | 非法输入域或出域上层/变体 | 非法域与出域单列，不制造合法功能信用 | 不定义本层预期；由调用者/上层承接 | 不适用 | out-of-domain |

## 5. 独立 oracle、来源与成对控制

当前没有 confirmed 独立文档，全部 oracle 标 inferred，来源为设计规格所引用的 `BitMapFreeList/FreeList.scala` 与 `BitMapFreeList/BitMapFreeList.sv` 语义推断；独立账本不读取 DUT 内部寄存器，也不把 RTL 边界表达式直接抄进模型。待用户提供并确认独立规格后重核全部 oracle 与检查点。

| oracle 项 | 来源与版本 | 适用域 | 身份与粒度 | 代表性错误算法 | 区分场景 |
|---|---|---|---|---|---|
| 复位初态窗口与保留集 | FreeList.scala:40-49；BitMapFreeList.sv:2541-2553（inferred） | 复位释放后 | 槽位编号 0..95；低 6 位保留 | 复位后窗口全零、保留集为空或保留旧窗口 | S-RESET-INIT、S-RESET-MIDOP |
| 窗口 FIFO 顺序与前缀消费 | FreeList.scala:50-57,100-106（inferred） | 合法前缀分配 | 槽位身份按确认顺序 | 后进先出、跳过前缀或重复交付 | S-ALLOC-COUNT1/2/3、S-WRAP-RING-ROTATE |
| 容量与前缀有效阈值 | FreeList.scala:53-57,91,118；BitMapFreeList.sv:2649-2651（inferred） | 任意拍 | windowCount 0..6 | 非连续前缀、按 2 幂截断或容量超过 6 | S-CAPACITY-ZERO/ONE/TWO/THREE/FULL |
| 回填排序、上限与去重 | FreeList.scala:59-62,62-99,120-122（inferred） | freeBitmap 变化拍 | 96 位位图与槽位编号 | 按释放顺序而非编号升序、每拍超过 3 个、重复回填已保留位 | S-REFILL-MULTI-ASC、S-REFILL-HIGH-BOUNDARY、S-REFILL-DEDUP-RESERVED |
| 拍初空间与下一拍可见时序 | FreeList.scala:61-62,86-102（inferred） | 同拍分配/释放 | 拍与槽位身份 | 用同拍 allocateCount 腾出空间立即回填、同拍组合可见 | S-OVERLAP-FULL、S-REFILL-NEXT-CYCLE |
| 环形窗口与 96 非 2 幂边界 | FreeList.scala:27-29,41-51,94-102（inferred） | 多轮生命周期 | 6 项指针与 7 位槽位编号 | 按 64 取模、4 项窗口回绕或编号截断 | S-WRAP-MULTI-ROUND、S-WRAP-RING-ROTATE、S-WRAP-EDGE-SLOTS |

成对控制计划（待模型与测试阶段执行，不在本阶段声称已运行）：同一合法刺激分别由正确独立模型与上表代表性错误算法预测，要求在对应区分场景上产生不同可检查观察，并由独立 checker 拒绝错误模型；覆盖命中或场景标签不能替代实际比较。

## 6. 结构化场景与行为矩阵

下列 YAML 为当前规格的机器可读来源。active 表示计划执行但尚未执行；deferred 与 out-of-domain 必须保留 reason 与关闭条件或承接方；不填写尚未执行的 pass/fail。

```yaml
kind: verification
dut: BitMapFreeList
behavior_matrix:
  - scenario: S-RESET-INIT
    outcome: "复位后初始窗口与保留集正常重建"
    status: planned
  - scenario: S-RESET-MIDOP
    outcome: "活动期复位重建且无旧槽位残留"
    status: planned
  - scenario: S-RESET-INIT
    outcome: "复位期有效事务与错误故障响应"
    status: na
    reason: "DUT 无错误或故障端口，复位期间有效分配与释放由调用者禁止，由上层调用者承接。"
  - scenario: S-ALLOC-COUNT0
    outcome: "零确认不消耗槽位"
    status: planned
  - scenario: S-ALLOC-COUNT1
    outcome: "单槽位有效前缀正常完成"
    status: planned
  - scenario: S-ALLOC-COUNT2
    outcome: "双槽位有效前缀正常完成"
    status: planned
  - scenario: S-ALLOC-COUNT3
    outcome: "满带宽三槽位有效前缀正常完成"
    status: planned
  - scenario: S-ALLOC-COUNT1
    outcome: "错误故障响应"
    status: na
    reason: "DUT 无错误、故障或重放响应端口；非法确认计数已列为 out-of-domain，由上层调用者承接。"
  - scenario: S-CAPACITY-ZERO
    outcome: "窗口零可用容量边界"
    status: planned
  - scenario: S-CAPACITY-ONE
    outcome: "窗口单可用容量边界"
    status: planned
  - scenario: S-CAPACITY-TWO
    outcome: "窗口双可用容量边界"
    status: planned
  - scenario: S-CAPACITY-THREE
    outcome: "窗口精确三项容量边界"
    status: planned
  - scenario: S-CAPACITY-FULL
    outcome: "窗口满六项容量边界"
    status: planned
  - scenario: S-REFILL-SINGLE-LOW
    outcome: "单槽位低编号回填正常完成"
    status: planned
  - scenario: S-REFILL-MULTI-ASC
    outcome: "多槽位升序回填与每拍上限"
    status: planned
  - scenario: S-REFILL-HIGH-BOUNDARY
    outcome: "高编号与非 2 幂边界回填"
    status: planned
  - scenario: S-REFILL-DEDUP-RESERVED
    outcome: "已保留槽位去重不重复回填"
    status: planned
  - scenario: S-REFILL-FULL-SUPPRESS
    outcome: "满窗抑制回填与腾空后回填"
    status: planned
  - scenario: S-REFILL-NEXT-CYCLE
    outcome: "回填写入沿后下一拍可见时序"
    status: planned
  - scenario: S-REFILL-SINGLE-LOW
    outcome: "反压取消与 flush 响应"
    status: na
    reason: "DUT 无 valid/ready 握手、flush、redirect 或取消端口，相关语义由上层承接。"
  - scenario: S-OVERLAP-ROOM
    outcome: "有余量时同拍分配与回填净更新"
    status: planned
  - scenario: S-OVERLAP-FULL
    outcome: "满窗时同拍分配与释放按拍初空间判定"
    status: planned
  - scenario: S-OVERLAP-SUSTAIN
    outcome: "连续满带宽分配与回填持续完成"
    status: planned
  - scenario: S-WRAP-MULTI-ROUND
    outcome: "多轮全池分配释放回绕"
    status: planned
  - scenario: S-WRAP-RING-ROTATE
    outcome: "六项环形窗口指针回绕顺序"
    status: planned
  - scenario: S-WRAP-EDGE-SLOTS
    outcome: "槽位 0 与 95 边界身份复用"
    status: planned
  - scenario: S-CONTRACT-SOURCE-GAP
    outcome: "独立要求来源未确认"
    status: gap
    reason: "BMF-CONTRACT 为 open；旧基线文档与当前 RTL 冲突且无 confirmed 输入文档；需用户或设计负责人确认目标语义或提供对应基线独立规格；由用户与设计负责人承接。"
  - scenario: S-OOD-OVERALLOC
    outcome: "超连续前缀或超前缀确认计数"
    status: out-of-domain
    reason: "非法输入域；调用者 LoadQueueRAR 保证 allocateCount 合法且导出 SV 无 XSError 断言；由调用者与上层承接。"
  - scenario: S-OOD-FREEBITMAP
    outcome: "非法空闲位图或重复释放"
    status: out-of-domain
    reason: "非法输入域；freeBitmap 与 reservedMask 不变式由调用者维护且导出 SV 无断言；由调用者与上层承接。"
  - scenario: S-OOD-UPPER-BLOCK
    outcome: "上层集成与旧文档变体"
    status: out-of-domain
    reason: "出域；LoadQueueRAR 父块多拍集成与旧基线变体不在本单 top BitMapFreeList 责任范围；由上层与对应基线验证承接。"
scenarios:
  - id: S-RESET-INIT
    requirement: BMF-RESET
    stimulus: "在 reset=1、io_allocateCount=0、io_freeBitmap 仅低 6 位为 1（其余 0）的合法空闲前态下保持至少一个上升沿，然后释放 reset=0；复位释放后调用者 agent 保持 io_freeBitmap 低 6 位为 1、io_allocateCount=0，并在上升沿后的稳态拍读取 io_canAllocate_0..2 与 io_allocateSlot_0..2。"
    expected: "复位释放后首个稳态拍 io_canAllocate_0..2 全为 1，io_allocateSlot_0..2 依次为 0、1、2；独立初始窗口模型为 [0,1,2,3,4,5] 且保留集为低 6 位，无旧槽位残留。"
    oracle: "独立初始窗口模型 [0..5] 与保留集低 6 位，来源 FreeList.scala:40-49 与 BitMapFreeList.sv:2541-2553 推断（inferred，待独立规格确认），不读取 DUT 内部信号。"
    completion: "复位释放后至少一拍比较 io_canAllocate_0..2 与有效前缀上的 io_allocateSlot_0..2，并与独立初值模型对账；确认无旧分配或旧回填残留后结清。"
    status: active
  - id: S-RESET-MIDOP
    requirement: BMF-RESET
    stimulus: "先经合法分配与回填推进窗口（例如分配 3 个槽位并释放一个高位槽位使窗口含非初值内容），随后在拍间施加 reset=1 至少一个上升沿，再释放 reset=0；复位期间与释放后调用者 agent 保持 io_freeBitmap 合法且 io_allocateCount=0，并在释放后稳态拍读取有效前缀输出。"
    expected: "复位释放后首个稳态拍 io_canAllocate_0..2 全为 1、io_allocateSlot_0..2 依次为 0、1、2；先前分配与回填产生的槽位身份不再出现，独立模型窗口重置为 [0..5]。"
    oracle: "复位重建语义的独立模型（inferred，FreeList.scala:40-49；不读取 DUT 内部信号）。"
    completion: "复位释放后至少一拍完成有效前缀比较，并核对后续分配序列从独立模型 [0..5] 重新开始且无旧槽位。"
    status: active
  - id: S-ALLOC-COUNT0
    requirement: BMF-ALLOC
    stimulus: "复位后调用者 agent 在上升沿前保持 io_freeBitmap 合法空闲（低 6 位为 1、其余 0）并驱动 io_allocateCount=0，连续保持若干拍；在每拍上升沿前读取 io_canAllocate_0..2 与 io_allocateSlot_0..2。"
    expected: "每拍 io_canAllocate_0..2 仍全为 1，io_allocateSlot_0..2 仍为 0、1、2；不消耗槽位，独立模型窗口与保留集不变。"
    oracle: "独立窗口 FIFO 模型（inferred，FreeList.scala:100-106；不读取 DUT 内部信号）。"
    completion: "比较连续拍的 io_canAllocate 与有效前缀 io_allocateSlot，并核对独立模型未发生消耗或重复交付。"
    status: active
  - id: S-ALLOC-COUNT1
    requirement: BMF-ALLOC
    stimulus: "复位后调用者 agent 在上升沿前驱动 io_allocateCount=1、io_freeBitmap 仅低 6 位为 1；该上升沿确认消耗有效前缀第 0 位候选，随后调用者按已分配槽位更新 io_freeBitmap 并保持 io_allocateCount=0，在上升沿前读取确认拍有效前缀输出并在上升沿后读取下一拍输出。"
    expected: "确认拍 io_canAllocate_0=1 时 io_allocateSlot_0 为 0，checker 记录槽位 0 被消耗一次；上升沿后下一拍 io_canAllocate_0..2 全为 1，io_allocateSlot_0..2 为 1、2、3；独立模型窗口头部推进 1 项。"
    oracle: "独立槽位所有权账本与窗口 FIFO（inferred，FreeList.scala:50-57,100-106）。"
    completion: "逐身份核对槽位 0 在独立账本中恰好结清一次，比较确认拍与下一拍有效前缀输出，确认无重复。"
    status: active
  - id: S-ALLOC-COUNT2
    requirement: BMF-ALLOC
    stimulus: "复位后调用者 agent 在上升沿前驱动 io_allocateCount=2、io_freeBitmap 合法（低 6 位为 1、其余 0）；该上升沿确认消耗有效前缀第 0、1 位候选，随后更新 io_freeBitmap 并读取下一拍有效前缀输出。"
    expected: "确认拍 io_canAllocate_0=1、io_canAllocate_1=1 时 io_allocateSlot_0、io_allocateSlot_1 为 0、1；下一拍有效前缀为 2、3、4 且 io_canAllocate_0..2 全为 1；槽位 0、1 各恰好结清一次。"
    oracle: "独立槽位所有权账本与窗口 FIFO（inferred，FreeList.scala:50-57,100-106）。"
    completion: "核对槽位 0、1 在独立账本中各恰好结清一次，比较确认拍与下一拍有效前缀输出。"
    status: active
  - id: S-ALLOC-COUNT3
    requirement: BMF-ALLOC
    stimulus: "复位后调用者 agent 在上升沿前驱动 io_allocateCount=3、io_freeBitmap 合法（低 6 位为 1、其余 0）；该上升沿确认消耗有效前缀 3 项，随后更新 io_freeBitmap 并读取下一拍有效前缀输出。"
    expected: "确认拍 io_allocateSlot_0..2 为 0、1、2 且 io_canAllocate_0..2 全为 1；下一拍 io_allocateSlot_0..2 为 3、4、5 且 io_canAllocate_0..2 全为 1（windowCount 由 6 变 3，无回填因拍初满窗）；槽位 0、1、2 各恰好结清一次。"
    oracle: "独立槽位所有权账本与窗口 FIFO（inferred，FreeList.scala:50-57,100-106）。"
    completion: "核对槽位 0、1、2 在独立账本中各恰好结清一次，比较确认拍与下一拍有效前缀输出。"
    status: active
  - id: S-CAPACITY-ZERO
    requirement: BMF-CAPACITY
    stimulus: "复位后经两拍合法分配耗尽 6 项窗口：第一拍 io_freeBitmap=0x3F（低 6 位保留=1，其余 0）、io_allocateCount=3；下一拍按已分配槽位 0、1、2 将对应位清 0 为 io_freeBitmap=0x38、io_allocateCount=3（保留位 3..5 保持 1，无未保留空闲位可回填）；随后调用者 agent 保持 io_allocateCount=0、io_freeBitmap=0x00，并在上升沿前的稳态拍读取 io_canAllocate_0..2。"
    expected: "耗尽后 io_canAllocate_0..2 全为 0；独立模型 windowCount=0；此拍不消费任何槽位，io_allocateSlot 为 don't-care 不比较。"
    oracle: "独立容量模型 windowCount 阈值 >0/>1/>2（inferred，FreeList.scala:53-57；不读取 DUT 内部信号）。"
    completion: "比较耗尽后 io_canAllocate_0..2 为 000 与独立模型 windowCount=0，并确认无额外槽位被消耗。"
    status: active
  - id: S-CAPACITY-ONE
    requirement: BMF-CAPACITY
    stimulus: "复位后先经合法分配将窗口从 6 项降至 1 项：第一拍 io_freeBitmap=0x3F、io_allocateCount=3（消耗 0、1、2）；第二拍清除已分配位后 io_freeBitmap=0x38、io_allocateCount=2（消耗 3、4，保留位 5 保持 1，无未保留空闲位可回填）；随后按已分配槽位更新 io_freeBitmap=0x20、保持 io_allocateCount=0 并读取稳态输出。"
    expected: "窗口为 1 项时 io_canAllocate_0=1、io_canAllocate_1=0、io_canAllocate_2=0；io_allocateSlot_0 为独立模型窗口头部槽位 5，io_allocateSlot_1、io_allocateSlot_2 为 don't-care 不比较。"
    oracle: "独立容量模型与窗口 FIFO（inferred，FreeList.scala:53-57）。"
    completion: "比较 io_canAllocate_0..2 为 100 与独立模型 windowCount=1，并比较有效前缀槽位身份。"
    status: active
  - id: S-CAPACITY-TWO
    requirement: BMF-CAPACITY
    stimulus: "复位后经一拍 io_allocateCount=3 与一拍 io_allocateCount=1 的合法分配将窗口降至 2 项：第一拍 io_freeBitmap=0x3F、io_allocateCount=3（消耗 0、1、2）；第二拍清除已分配位后 io_freeBitmap=0x38、io_allocateCount=1（消耗 3，保留位 4、5 保持 1，无未保留空闲位可回填）；随后按已分配槽位更新 io_freeBitmap=0x30、保持 io_allocateCount=0 并读取稳态输出。"
    expected: "窗口为 2 项时 io_canAllocate_0=1、io_canAllocate_1=1、io_canAllocate_2=0；io_allocateSlot_0、io_allocateSlot_1 为独立模型窗口头部 4、5，io_allocateSlot_2 为 don't-care 不比较。"
    oracle: "独立容量模型与窗口 FIFO（inferred，FreeList.scala:53-57）。"
    completion: "比较 io_canAllocate_0..2 为 110 与独立模型 windowCount=2，并比较有效前缀槽位身份。"
    status: active
  - id: S-CAPACITY-THREE
    requirement: BMF-CAPACITY
    stimulus: "复位后经一拍 io_allocateCount=3 的合法分配将窗口从 6 项降至 3 项：第一拍 io_freeBitmap=0x3F、io_allocateCount=3（消耗 0、1、2）；下一拍清除已分配位后 io_freeBitmap=0x38、保持 io_allocateCount=0 读取稳态输出（保留位 3、4、5 保持 1，无未保留空闲位可回填）；再用一拍 io_freeBitmap=0x38、io_allocateCount=3 耗尽剩余 3 项，下一拍更新 io_freeBitmap=0x00 并读取输出。"
    expected: "windowCount=3 时 io_canAllocate_0..2 全为 1，io_allocateSlot_0..2 为 3、4、5；耗尽后下一拍 io_canAllocate_0..2 全为 0，证明精确占用为 3 而非 4..6。"
    oracle: "独立容量模型 windowCount 与窗口 FIFO（inferred，FreeList.scala:53-57）。"
    completion: "比较 3 项状态与耗尽后的 000 输出，核对独立模型 windowCount 3 到 0 且有效槽位 3、4、5 各结清一次。"
    status: active
  - id: S-CAPACITY-FULL
    requirement: BMF-CAPACITY
    stimulus: "复位释放后调用者 agent 保持 io_allocateCount=0、io_freeBitmap=0x3F（低 6 位保留=1，其余 0）；随后连续两拍各驱动 io_allocateCount=3 耗尽 6 项：第一拍 io_freeBitmap=0x3F，第二拍清除已分配槽位 0、1、2 后 io_freeBitmap=0x38；再下一拍更新 io_freeBitmap=0x00 并读取稳态输出。"
    expected: "复位后满窗 windowCount=6 时 io_canAllocate_0..2 全为 1，io_allocateSlot_0..2 为 0、1、2；连续两拍各确认 3 项后槽位 0..5 各恰好交付一次，下一拍 io_canAllocate_0..2 全为 0，证明满窗精确占用为 6 且不超过容量。"
    oracle: "独立容量模型 windowCount 与槽位账本（inferred，FreeList.scala:53-57,100-106）。"
    completion: "核对满窗有效前缀输出、三拍耗尽序列与独立账本中槽位 0..5 各结清一次，确认无第 7 项溢出或重复。"
    status: active
  - id: S-REFILL-SINGLE-LOW
    requirement: BMF-REFILL
    stimulus: "复位后先经两拍合法分配腾空窗口至 windowCount=0：第一拍 io_freeBitmap=0x3F、io_allocateCount=3（消耗 0、1、2）；第二拍清除已分配位后 io_freeBitmap=0x38、io_allocateCount=3（消耗 3、4、5，无回填）；耗尽后 io_freeBitmap=0x00；随后调用者 agent 在上升沿前将 io_freeBitmap 第 6 位置 1（释放槽位 6，即 io_freeBitmap=0x40）并保持 io_allocateCount=0，在释放沿前读取输出并在上升沿后下一拍读取输出。"
    expected: "释放沿前 io_canAllocate_0..2 为 000；上升沿采样 io_freeBitmap[6]=1 后，下一拍独立模型窗口含槽位 6 且 io_canAllocate_0=1、io_allocateSlot_0=6；释放位不在同拍提前出现。"
    oracle: "独立回填账本（升序最低编号、下一拍可见，inferred，FreeList.scala:62-99,107-110）。"
    completion: "比较释放前 000 与释放后下一拍有效前缀槽位 6，核对独立账本中槽位 6 回填并随后恰好结清一次。"
    status: active
  - id: S-REFILL-MULTI-ASC
    requirement: BMF-REFILL
    stimulus: "复位后先经两拍合法分配耗尽窗口至 windowCount=0（第一拍 io_freeBitmap=0x3F、io_allocateCount=3；第二拍清除已分配位后 io_freeBitmap=0x38、io_allocateCount=3；耗尽后 io_freeBitmap=0x00）；随后在一个上升沿前将 io_freeBitmap 的第 20、7、6、95 位同时置 1（即 io_freeBitmap=(1<<6)|(1<<7)|(1<<20)|(1<<95)，释放四个未保留槽位）并保持 io_allocateCount=0，连续多拍读取输出，再逐拍合法分配读取全部回填槽位。"
    expected: "释放沿后第一拍按编号升序回填最低 3 个未保留槽位 6、7、20，io_canAllocate_0..2 全为 1 且 io_allocateSlot_0..2 为 6、7、20；下一拍因 windowCount=3 仍有空间回填剩余槽位 95，窗口变为 6、7、20、95；槽位 95 不在释放沿同拍出现，每拍回填不超过 3 个，所有槽位按升序且无重复。"
    oracle: "独立回填账本与 6 项窗口 FIFO（inferred，FreeList.scala:62-99,107-110；不读取 DUT 内部信号）。"
    completion: "核对第一拍仅 6、7、20 三个槽位回填且顺序升序，后续分配读取槽位 95 时核对身份，全部释放槽位在独立账本中各回填并结清一次。"
    status: active
  - id: S-REFILL-HIGH-BOUNDARY
    requirement: BMF-REFILL
    stimulus: "复位后经两拍合法分配耗尽窗口至 windowCount=0（第一拍 io_freeBitmap=0x3F、io_allocateCount=3；第二拍清除已分配位后 io_freeBitmap=0x38、io_allocateCount=3；耗尽后 io_freeBitmap=0x00）；调用者 agent 在上升沿前释放高编号与跨 64 边界槽位（仅将 io_freeBitmap 第 95、64、63 位置 1，其余位 0）并保持 io_allocateCount=0，随后逐拍合法分配读取全部回填槽位。"
    expected: "独立模型按编号升序回填 63、64、95，io_allocateSlot 以 7 位完整保留 63、64、95 身份，不按 64 取模或 6 位截断；随后分配序列与独立账本逐身份一致。"
    oracle: "独立回填账本与槽位身份账本（inferred，FreeList.scala:62-99,107-110）。"
    completion: "核对回填顺序 63、64、95 与 7 位身份无截断，全部释放槽位在独立账本中各结清一次。"
    status: active
  - id: S-REFILL-DEDUP-RESERVED
    requirement: BMF-REFILL

    stimulus: "复位后保持 io_freeBitmap=0x3F 且 io_allocateCount=0 若干拍；随后一拍驱动 io_allocateCount=3 并将 io_freeBitmap 第 6 位置 1（释放槽位 6，即 io_freeBitmap=0x7F）；下一拍按已分配槽位 0、1、2 清 0 后 io_freeBitmap=0x78、io_allocateCount=0，使槽位 6 回填进入保留集（保留位 3、4、5、6 保持 1）；再一拍驱动 io_allocateCount=1（io_freeBitmap=0x78，保留位保持 1）腾出空间，读取各拍窗口输出与独立账本。"
    expected: "已保留槽位（如 3、4、5 与回填后的槽位 6）在 io_freeBitmap 中保持 1 时不被重复回填；已分配槽位 0、1、2 在 free_bitmap 中清 0；窗口输出每个槽位身份最多出现一次，独立账本无重复保留或重复交付；腾出空间后窗口计数按独立模型增加且无重复槽位。"
    oracle: "独立保留集账本与回填去重语义（inferred，FreeList.scala:59-62,120-122）。"
    completion: "多拍比较有效前缀输出与独立账本，确认已保留槽位未重复回填且槽位 6 回填后仅结清一次。"
    status: active
  - id: S-REFILL-FULL-SUPPRESS
    requirement: BMF-REFILL
    stimulus: "复位释放后 windowCount=6 满窗，调用者 agent 在上升沿前保持 io_allocateCount=0 并将 io_freeBitmap 低 6 位与第 6、7、8 位置 1（io_freeBitmap=0x1FF），读取稳态输出；随后一拍驱动 io_allocateCount=3 并保持 io_freeBitmap=0x1FF，读取下一拍输出；再一拍按已分配槽位 0、1、2 清 0 后 io_freeBitmap=0x1F8、保持 io_allocateCount=0，读取后续输出并继续合法分配读出全部窗口槽位。"
    expected: "满窗拍 io_canAllocate_0..2 全为 1、io_allocateSlot_0..2 仍为 0、1、2，独立模型 windowCount 保持 6 且不回填溢出；分配 3 项后的下一拍 windowCount=3、输出为 3、4、5 且 6、7、8 尚未回填；再下一拍拍初 windowCount=3 时回填 6、7、8，独立模型窗口为 [3,4,5,6,7,8]，继续分配依次读出 3、4、5、6、7、8，容量不超过 6。"
    oracle: "独立容量与回填模型（拍初 windowCount 判定回填资格，inferred，FreeList.scala:86-102）。"
    completion: "比较满窗拍无回填、腾出空间后的回填槽位顺序与独立模型，核对窗口不超过 6 且槽位 6、7、8 最终按序结清。"
    status: active
  - id: S-REFILL-NEXT-CYCLE
    requirement: BMF-REFILL
    stimulus: "复位后先经两拍合法分配耗尽窗口至 windowCount=0（第一拍 io_freeBitmap=0x3F、io_allocateCount=3；第二拍清除已分配位后 io_freeBitmap=0x38、io_allocateCount=3；耗尽后 io_freeBitmap=0x00）；在上升沿前一个稳态拍将 io_freeBitmap 第 6 位置 1（io_freeBitmap=0x40）并保持 io_allocateCount=0；在采样该释放位的同一拍读取输出，并在上升沿后下一拍读取输出。"
    expected: "释放位所在拍上升沿前 io_canAllocate_0..2 仍为 000，槽位 6 不在同拍组合可见；上升沿采样后下一拍 io_canAllocate_0=1、io_allocateSlot_0=6，独立模型在写入沿后的下一拍才把槽位 6 作为 offer。"
    oracle: "独立回填时序模型（写入沿后下一拍可见，inferred，FreeList.scala:61-62,86-102）。"
    completion: "对比同一释放刺激在采样沿前后的输出，确认无同拍提前可见且下一拍有效前缀槽位 6 被观察并随后恰好结清一次。"
    status: active
  - id: S-OVERLAP-ROOM
    requirement: BMF-OVERLAP
    stimulus: "复位后先经一拍 io_allocateCount=3（io_freeBitmap=0x3F）使 windowCount=3 且保留集清除槽位 0、1、2；下一拍按已分配位清 0 后 io_freeBitmap=0x38；在下一个上升沿前同时驱动合法 io_allocateCount=3（消耗 3、4、5）并将 io_freeBitmap 第 6、7 位置 1（释放 2 个空闲槽位，即 io_freeBitmap=0xF8，拍初 windowCount=3 有余量），保持其余位合法；再下一拍清除已分配位 3、4、5 后 io_freeBitmap=0xC0 读取输出。"
    expected: "拍初 windowCount=3 允许回填 3 个空间；独立模型该拍 refillCount=2（仅 6、7 可用）、allocateCount=3，净 windowCount=3+2-3=2；下一拍独立模型窗口为 [6,7] 且 io_canAllocate_0=1、io_canAllocate_1=1、io_canAllocate_2=0，io_allocateSlot_0、io_allocateSlot_1 为 6、7；槽位 3、4、5 各结清一次。"
    oracle: "独立窗口 FIFO 与保留集净更新模型（inferred，FreeList.scala:86-110）。"
    completion: "比较同拍后 windowCount、下一拍有效前缀与独立模型净更新，核对槽位 3、4、5 各结清一次且 6、7 按序成为候选。"
    status: active
  - id: S-OVERLAP-FULL
    requirement: BMF-OVERLAP
    stimulus: "复位释放后 windowCount=6 满窗；在同一个上升沿前驱动 io_allocateCount=3（确认消耗槽位 0、1、2）并将 io_freeBitmap 第 6、7、8 位置 1（释放 3 个新槽位，其余非保留位 0，即 io_freeBitmap=0x1FF）；下一拍清除已分配位 0、1、2 后 io_freeBitmap=0x1F8 并保持 io_allocateCount=0。"
    expected: "回填资格按拍初 windowCount=6 判定，本拍 refillCount=0，独立模型下一拍 windowCount=6-3=3、窗口为 [3,4,5]；槽位 6、7、8 不在此拍回填；下一拍保持空闲位并驱动 io_allocateCount=0 时，因拍初 windowCount=3 才回填 6、7、8，再下一拍窗口为 [3,4,5,6,7,8]。错误算法若用同拍 allocateCount 腾出空间会在本拍立即回填 6、7、8，与本观察不同。"
    oracle: "独立回填模型（拍初 windowCount 判定，inferred，FreeList.scala:86-102）。"
    completion: "比较本拍下一状态 windowCount=3 与无新槽位出现，再观察后续回填 6、7、8 的拍次与独立模型一致，核对槽位 0、1、2 各结清一次。"
    status: active
  - id: S-OVERLAP-SUSTAIN
    requirement: BMF-OVERLAP
    stimulus: "复位后拍 A 以 io_freeBitmap=0x3F 驱动 io_allocateCount=3 且无新释放；下一拍按已分配槽位 0、1、2 清 0 得 io_freeBitmap=0x38；拍 B 将第 6、7、8 位释放置 1（io_freeBitmap=0x1F8）并驱动 io_allocateCount=3，连续观察 A、B 后的稳态输出，下一拍清除已分配槽位 3、4、5 后 io_freeBitmap=0x1C0。"
    expected: "拍 A 拍初 windowCount=6 无回填，下一拍 windowCount=3、窗口 [3,4,5]；拍 B 拍初 windowCount=3 允许回填 3 个（6、7、8）并同时分配 3 个（3、4、5），下一拍 windowCount=3、窗口 [6,7,8]；实现每拍 3 个的持续分配率且无重复或遗漏。"
    oracle: "独立窗口 FIFO 与拍初空间模型（inferred，FreeList.scala:86-110）。"
    completion: "逐拍比较 A、B 后有效前缀槽位身份与独立模型，核对槽位 3、4、5 各结清一次且 6、7、8 持续回填。"
    status: active
  - id: S-WRAP-MULTI-ROUND
    requirement: BMF-WRAP
    stimulus: "复位后调用者 agent 以合法 io_allocateCount=3（不足时更小计数）连续耗尽 96 个槽位，期间每次分配后按独立账本将已分配位 io_freeBitmap 置 0、保留位保持 1；耗尽后一次性或分拍释放全部已分配槽位（将对应位由 0 置 1），重复至少两轮完整分配与释放循环。"
    expected: "每轮 96 个槽位编号 0..95 各恰好交付一次，无重复、无遗漏、无陈旧槽位；6 项环形窗口与 head/tail 指针跨多轮回绕后顺序与独立生命周期账本一致；非 2 幂边界 95 与槽位 0 正常复用。"
    oracle: "独立全池生命周期账本与 6 项环形窗口 FIFO（inferred，FreeList.scala:27-29,41-51,94-102）。"
    completion: "每轮核对已分配槽位集合与 0..95 完全相等且每个身份恰好结清一次，至少完成两轮回绕并核对最后一轮无未偿还槽位。"
    status: active
  - id: S-WRAP-RING-ROTATE
    requirement: BMF-WRAP
    stimulus: "复位后通过多拍合法分配与释放使窗口内容轮转跨越 6 项环形边界（例如分配 3 项、释放 3 个新槽位回填、再分配 3 项），保持 io_allocateCount 不超过连续前缀且 io_freeBitmap 合法；逐拍读取有效前缀输出。"
    expected: "每次轮转后窗口头部按独立 FIFO 模型读取环形位置，跨越位置 5 到 0 时仍保持槽位顺序与身份，不出现重复或跳项；io_canAllocate 连续前缀与独立 windowCount 一致。"
    oracle: "独立 6 项环形窗口 FIFO 模型（inferred，FreeList.scala:41-51,94-102）。"
    completion: "覆盖 head 值跨越 5 到 0 至少一次，逐拍比较有效前缀槽位身份与独立模型并结清所有已确认槽位。"
    status: active
  - id: S-WRAP-EDGE-SLOTS
    requirement: BMF-WRAP
    stimulus: "复位后先经两拍合法分配耗尽窗口使槽位 0..5 已分配（耗尽后 io_freeBitmap=0x00），再将槽位 0 释放（io_freeBitmap 第 0 位由 0 置 1，槽位 0 已不在保留集）并配合释放高编号槽位 95（io_freeBitmap=(1<<0)|(1<<95)），观察回填顺序与后续分配；随后再次分配槽位 0 与 95 并核对身份。"
    expected: "槽位 0 与 95 在 7 位槽位编号上完整保留，不按 2 幂或 6 位截断；释放后按编号升序回填（0 优先于 95），再分配时依次返回 0 与 95，各恰好交付一次。"
    oracle: "独立槽位身份账本（槽位编号 0..95，inferred，FreeList.scala:27-29,62-99）。"
    completion: "核对槽位 0 与 95 的释放、回填、再分配全生命周期在独立账本中各恰好结清一次，确认无编号截断或重复。"
    status: active
  - id: S-CONTRACT-SOURCE-GAP
    requirement: BMF-CONTRACT
    stimulus: "待用户或设计负责人提供并确认当前 BitMapFreeList 基线的独立规格后，按确认条款定义合法硬件事务；当前无独立 oracle，不施加有效激励作为通过依据。"
    expected: "待独立规格确认；当前不定义 pass/fail，旧基线文档与当前 RTL 冲突保留为证据。"
    oracle: "尚无独立依据（pending-owner-confirmation；旧基线文档与当前 RTL 冲突）。"
    completion: "独立规格确认后重核全部 oracle、场景与检查点，并补充相应硬件事务场景；关闭前保持 gap 且不计入通过范围。"
    status: deferred
    reason: "BMF-CONTRACT 为 open，缺少独立 confirmed 来源；旧基线文档 design__freelist.md 等与当前单 top BitMapFreeList RTL 在端口和语义上冲突；需用户或设计负责人确认目标语义或提供对应基线规格；由用户与设计负责人承接，关闭条件为取得独立规格并重核 oracle。"
  - id: S-OOD-OVERALLOC
    requirement: BMF-ALLOC
    stimulus: "非法输入域：io_allocateCount 超过 io_canAllocate 连续前缀长度或超过 windowCount（例如 windowCount=1 时驱动 io_allocateCount=2，或 canAllocate=000 时驱动非零计数）。"
    expected: "不定义正确性预期；导出 BitMapFreeList.sv 无 XSError 或 assert，非法计数可能导致 windowCount 下溢或未定义状态，不作为合法功能反例。"
    oracle: "无独立依据；合法域由 FreeList.scala:116-117 的 XSError 语义与 LoadQueueRAR 调用约束推导（inferred）。"
    completion: "本场景不执行、不计入通过范围；由调用者与上层保证 allocateCount 合法，关闭条件为独立规格确认非法域义务（若适用）。"
    status: out-of-domain
    reason: "非法输入域；调用者 LoadQueueRAR 以 PopCount(acceptedVec) 且仅在 canAllocate(offset) 为真时确认，DUT 导出 RTL 无 XSError 断言捕获；非法域由调用者与上层承接，不用于追覆盖率。"
  - id: S-OOD-FREEBITMAP
    requirement: BMF-REFILL
    stimulus: "非法输入域：io_freeBitmap 清除已缓存槽位（reservedMask 位为 0，即缓存项被标记已分配），或重复释放、释放未持有槽位、释放期间位图违反所有权不变式。"
    expected: "不定义正确性预期；非法 freeBitmap 破坏保留位图前提，可能造成重复回填或错误槽位交付，不作为合法功能反例。"
    oracle: "无独立依据；合法不变式由 FreeList.scala:120 与 LoadQueueRAR 所有权维护推导（inferred）。"
    completion: "本场景不执行、不计入通过范围；由调用者维护 freeBitmap 合法性，关闭条件为独立规格确认非法域义务（若适用）。"
    status: out-of-domain
    reason: "非法输入域；reservedMask 与 freeBitmap 一致性由调用者保证（FreeList.scala:120），导出 SV 无断言；由调用者与上层承接。"
  - id: S-OOD-UPPER-BLOCK
    requirement: BMF-CONTRACT
    stimulus: "范围外出域：LoadQueueRAR 父块的多拍释放与分配集成、稀疏 lane 压紧 offset、allocated/uop/paddr 状态维护，以及旧基线文档所述 freelist_raw/replay/uncache 等变体。"
    expected: "不定义本 DUT 层预期；这些行为不属于当前单 top BitMapFreeList 责任。"
    oracle: "LoadQueueRAR.scala:117-180 与旧基线文档仅作边界证据，非本 DUT oracle（inferred）。"
    completion: "不执行、不计入本 DUT 通过范围；由 LoadQueueRAR 父块与对应变体验证承接。"
    status: out-of-domain
    reason: "出域；当前工作区只有单 top BitMapFreeList（96/3），上层集成与旧文档变体不在本层责任；由 LoadQueueRAR 父块及对应基线验证承接。"
```

## 7. 未分类项、观察限制与残余

- 已分类输入字段：`clock`、`reset`、`io_freeBitmap`、`io_allocateCount` 与全部导出输出均已映射到上述行为族或非法/出域项；当前无未分类输入或字段。
- 观察限制：`allocateWindow_0..5`、`headPtr_value`、`tailPtr_value`、`windowCount`、`reservedMask` 未导出，只能经多拍有效前缀输出与独立账本间接核对；`canAllocate_r=0` 的 `io_allocateSlot_r` 不比较。
- 源码 `XSError` 断言在导出 `BitMapFreeList.sv` 中不存在，非法输入不会由 RTL 报错；合法域由激励与独立模型保证，非法域保持 out-of-domain。
- BMF-CONTRACT 为 open，全部 inferred 要求缺少独立 confirmed 来源；即使后续 active 场景全部执行，也不能宣称本 DUT 硬件 PASS，只能按允许披露未完成范围的报告交付。
- 覆盖模型（ut_project/coverage.py）已建立 8 个正式覆盖组与一致性自检；基础 API 测试与场景实现待后续阶段接入；一致性自检 PASS 只证明账目一致，不证明 oracle 或实际比较正确。

## 8. 退出与残余承接

- 全部 active 场景为计划执行范围：环境、checker 与事务 API 接口已在阶段 8/9 实现；模型阶段按本任务配置关闭时，后续基础 API 与场景测试仍必须提供显式独立 expected（固定答案或性质）并在同轮运行中比较；真实 pass/fail 与 run/nodeid 由同轮运行给出，不填写尚未执行的结果。
- S-CONTRACT-SOURCE-GAP 在独立规格确认前保持 deferred/gap，不计入通过范围；S-OOD-OVERALLOC、S-OOD-FREEBITMAP 与 S-OOD-UPPER-BLOCK 不计入合法验证范围。
- 大空间说明：96 槽位、6 项窗口与多拍历史的全笛卡尔积不逐格穷举；按上述等价类与关键交叉（容量 0/1/2/3/6、回填单/多/去重/高边界、同拍重叠满窗与持续、环形与多轮回绕）定向覆盖，其余组合由合法随机与多轮序列在后续阶段补充，残余范围继续披露。

## 9. 基础 API 最小合法事务与独立判据（阶段 9 接口约定）

阶段 9 只实现事务 API 接口，不执行功能模板；以下最小合法事务供后续 `@pytest.mark.api` 基础 API 测试使用。所有 expected 为固定答案或性质，来源仍为 §5 的 inferred oracle（不读取 DUT 内部或实际输出生成 expected）；BMF-CONTRACT 保持 open，测试 PASS 不构成硬件验收。合法 `io_freeBitmap` 必须随已分配槽位清 0、保留（已缓存）槽位保持 1，下面的事务均按该合法域更新位图。

| 最小事务 ID | 合法输入（上升沿前稳态拍） | 独立 expected 快照（同沿响应/下一拍） | 判据与完成义务 | 关联场景 |
|---|---|---|---|---|
| A-RESET-INIT | reset 释放后 `io_freeBitmap=0x3F`（低 6 位保留=1）、`io_allocateCount=0` | 首稳态拍 `can=(1,1,1)`、`allocate_slots=(0,1,2)` | 固定初值窗口 [0..5]；reset 释放拍比较一次 | S-RESET-INIT |
| A-ALLOC-COUNT0 | 复位后 `free_bitmap=0x3F`、`allocate_count=0` | 同沿 `can=(1,1,1)`、`slots=(0,1,2)`；下一拍不变 | 不消费槽位；两次快照分别比较 | S-ALLOC-COUNT0 |
| A-ALLOC-COUNT1 | 复位后 `free_bitmap=0x3F`、`allocate_count=1` | 确认拍 `slots=(0,1,2)`；下一拍（更新 `free_bitmap=0x3E`，位 0 清 0）`slots=(1,2,3)`、`can=(1,1,1)` | 槽位 0 恰好消费一次；下一拍头部前移 1 项 | S-ALLOC-COUNT1 |
| A-ALLOC-COUNT2 | 复位后 `free_bitmap=0x3F`、`allocate_count=2` | 确认拍 `slots=(0,1,2)`；下一拍（`free_bitmap=0x3C`）`slots=(2,3,4)`、`can=(1,1,1)` | 槽位 0、1 各消费一次 | S-ALLOC-COUNT2 |
| A-ALLOC-COUNT3 | 复位后 `free_bitmap=0x3F`、`allocate_count=3` | 确认拍 `slots=(0,1,2)`；下一拍（`free_bitmap=0x38`）`slots=(3,4,5)`、`can=(1,1,1)` | 槽位 0、1、2 各消费一次；拍初满窗不回填 | S-ALLOC-COUNT3 |
| A-REFILL-NEXT | 复位后第一拍 `free_bitmap=0x3F`、`count=3`；第二拍 `free_bitmap=0x38`、`count=3` 耗尽窗口（`free_bitmap=0x00`）；随后 `free_bitmap=0x40`（释放槽位 6）、`count=0` | 耗尽后 `can=(0,0,0)`；释放拍（同沿）仍 `can=(0,0,0)`；下一拍 `can=(1,0,0)`、`slots[0]=6` | 释放位不在同拍组合可见，下一拍可见；有效前缀仅槽位 6 | S-REFILL-NEXT-CYCLE |

事务阶段约定（`env` API）：

- 发射（`launch`）：校验字段（拒绝未知/缺失字段）与编码/合法域（96 位位图、0..3 计数；可选 `valid_prefix_len`、`reserved_mask`、`allocated_mask` 检查）后把请求写到请求通道；发射不等于被 DUT 接受。
- 接受（`accept`）：等待上升沿并读取同沿观测，确认采样请求与发射请求一致且 `reset=0`；接受不等于响应比较或结束。
- 响应（`response`）：返回同沿不可变 `CandidateSnapshot`；仅对 `canAllocate_r=1` 的有效前缀比较 `allocateSlot_r`，`canAllocate_r=0` 为 don't-care。
- 结束（`complete`/`finish`）：`complete` 用独立 expected 通过 checker 比较并标记该事务完成；`finish` 要求所有已接受拍均已比较、所有已发射事务均已接受并完成，不自动补响应、复位或清债。

独立判据约束：模型阶段在本任务配置中关闭时，上表固定 expected 快照与性质（窗口头部顺序、`canAllocate` 连续前缀、下一拍可见性）仍必须由测试显式提供并比较；不得用 DUT 实际输出生成 expected，也不得因无模型而取消比较。`canAllocate_r=0` 的槽位不比较。
