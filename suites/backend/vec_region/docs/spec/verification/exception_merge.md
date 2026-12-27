
# VecExcpDataMergeModule 验证规格

## 行为划分

本规格把异常合并事务分成三类：生命周期（复位、触发、忙/完成、无额外副作用）、映射与读请求（RAB/RAT 收集、分段/整寄存器/跨步/索引布局）和合并写回（元素/寄存器边界、字节合并、写集合）。每个场景都从真实 DUT 的 `i_fromExceptionGen_*`、`i_fromRab_*`、`i_fromRat_*`、`i_fromVprf_rdata_*` 端口构造合法前态，并在 `o_toVPRF_r_*`、`o_toVPRF_w_*`、`o_status_busy` 上观察结果。

独立 oracle 的边界如下：Sail 提供的向量访存语义用于判断活动元素写入新值、未写元素保持旧值以及分段字段布局；Bundles 提供元素宽度与 LMUL 编码；内部 RAB/RAT 物理槽排列、状态机拍数和读写时序只能从 Chisel/RTL 推断，因此这些判据是明确的 `inferred` 验证模型，不能当作独立架构合同。比较器使用按事务输入历史和物理寄存器内容构造的期望读写集合，不读取 DUT 内部状态。

| 行为族 × 结果域 | 正常完成 | 部分合并/边界 | 资源与副作用 | 未证明或出域 |
|---|---|---|---|---|
| 生命周期 | `M-RESET`、`M-TRIGGER`、`M-BUSY` | — | `M-NO-SPURIOUS` | 无 |
| 映射与读请求 | `M-MAP-NORMAL`、`M-MAP-WHOLE-MASK`、`M-MAP-STRIDE` | `M-REMAP-INDEX`、`M-READ-ADDR` | `M-NO-SPURIOUS` | `M-VPRF-TIMING`（缺外部响应合同） |
| 合并写回 | `M-WRITE-ONCE` | `M-ARCH-ELEMENT`、`M-ARCH-REGISTER`、`M-BYTE-EEW` | `M-NO-SPURIOUS` | `M-ILLEGAL-DOMAIN`（上游拒绝） |

## 场景与完成义务

以下场景只声明计划，不代表已经执行。`active` 场景必须在真实 DUT 上逐笔比较；`deferred` 项必须在规格残余中保留，不能算 PASS。

```yaml
kind: verification
dut: VecExcpDataMergeModule
behavior_matrix:
  - id: M-RESET
    scenario: S-RESET-IDLE
    checkpoint: CK-RESET
    outcome: 复位释放后的空闲输出
    status: planned
  - id: M-TRIGGER
    scenario: S-TRIGGER-LATCH
    checkpoint: CK-TRIGGER
    outcome: 触发事务被锁存且只执行一次
    status: planned
  - id: M-MAP-NORMAL
    scenario: S-MAP-NORMAL-SEGMENT
    checkpoint: CK-MAP
    outcome: 普通与分段布局的映射和写地址
    status: planned
  - id: M-MAP-WHOLE-MASK
    scenario: S-MAP-WHOLE-MASK
    checkpoint: CK-MAP
    outcome: 整寄存器与掩码布局的映射
    status: planned
  - id: M-MAP-STRIDE
    scenario: S-MAP-STRIDE
    checkpoint: CK-MAP
    outcome: 跨步事务的映射偏移
    status: planned
  - id: M-ARCH-ELEMENT
    scenario: S-PARTIAL-ELEMENT
    checkpoint: CK-ARCH-PARTIAL
    outcome: 异常元素处的新旧元素边界
    status: planned
  - id: M-ARCH-REGISTER
    scenario: S-PARTIAL-REGISTER
    checkpoint: CK-ARCH-PARTIAL
    outcome: 异常寄存器与前后寄存器的写回范围
    status: planned
  - id: M-BYTE-EEW
    scenario: S-BYTE-EEW
    checkpoint: CK-BYTE-MERGE
    outcome: 不同 EEW 的字节级合并边界
    status: planned
  - id: M-REMAP-INDEX
    scenario: S-INDEX-REMAP
    checkpoint: CK-REMAP
    outcome: 非分段索引的 EMUL 重排
    status: planned
  - id: M-READ-ADDR
    scenario: S-READ-ISV0
    checkpoint: CK-READ
    outcome: 读请求地址、数量和 isV0
    status: planned
  - id: M-WRITE-ONCE
    scenario: S-WRITE-BATCH
    checkpoint: CK-WRITE
    outcome: 四路写回的地址、数据和单次义务
    status: planned
  - id: M-BUSY
    scenario: S-BUSY-COMPLETE
    checkpoint: CK-BUSY-COMPLETE
    outcome: 两批合并后的有界完成和 busy 撤销
    status: planned
  - id: M-NO-SPURIOUS
    scenario: S-NO-SPURIOUS
    checkpoint: CK-NO-SPURIOUS
    outcome: 空闲及活动期间无额外读写
    status: planned
  - id: M-VPRF-TIMING
    scenario: S-VPRF-TIMING
    checkpoint: CK-READ
    outcome: 任意或部分 VPRF 响应时序
    status: gap
    reason: provided 资料没有定义 VPRF 读响应延迟、部分有效响应和乱序合同；当前只验证确定性完整响应，待上游消费者合同补齐后增加延迟/部分响应场景
  - id: M-ILLEGAL-DOMAIN
    scenario: S-ILLEGAL-DOMAIN
    checkpoint: CK-MAP
    outcome: 保留 vsew/vlmul 与越界 vstart 的处理
    status: out-of-domain
    reason: 向量译码与非法指令检查由上层负责，本 DUT 没有错误响应端口；仅在合法输入域内验证，不将非法探针作为正常功能反例
scenarios:
  - id: S-RESET-IDLE
    requirement: FC-RESET
    stimulus: 在时钟上升沿施加至少两拍 reset，释放后保持所有 valid 输入为 0 至少两拍
    expected: 复位释放后的第一个空闲上升沿及后续空闲拍，所有 o_toVPRF_r/w valid 为 0，o_status_busy 为 0
    oracle: FC-RESET 的 inferred 复位/空闲契约；不读取 DUT 内部状态
    completion: 完成复位释放后的两个空闲采样窗口，逐拍比较读写 valid 与 busy
    status: active
  - id: S-TRIGGER-LATCH
    requirement: FC-TRIGGER
    stimulus: 空闲态送一次合法 e16/m1/vstart=3/nf=0 事务；下一拍把描述改为 e8/vstart=0/nf=1 但保持 valid=0；同时提供初始事务所需 RAB/RAT 映射和 VPRF 数据
    expected: 读请求、写回和完成只对初始 e16/vstart=3 事务发生一次；活动期改写不改变结果，也不启动第二笔事务
    oracle: 输入事务历史、FC-TRIGGER 的 inferred 锁存契约和独立映射模型
    completion: 初始事务全部写回并返回空闲后，再观察两拍无额外请求
    status: active
  - id: S-MAP-NORMAL-SEGMENT
    requirement: FC-MAP
    stimulus: 连续运行普通 m4/e8/nf=0/vstart=33 事务和分段 m1/e8/nf=3/vstart=2 事务；两笔事务使用互不相同的旧/新物理地址
    expected: 普通事务只处理异常所在 vd2 与未写 vd3，分段事务处理四个字段的映射；每个读/写地址与独立布局表一致
    oracle: Bundles/Chisel 推导的映射模型，明确标注内部 RAB/RAT 槽约定为 inferred
    completion: 两笔事务均完成写回并检查地址集合、数量和顺序
    status: active
  - id: S-MAP-WHOLE-MASK
    requirement: FC-MAP
    stimulus: 运行 isWhole=1/nf=3/e8/vstart=17 的整寄存器事务，以及 isVlm=1/nf=0/e8/vstart=5 的掩码事务
    expected: 整寄存器事务只写回异常及后续寄存器，掩码事务只处理单个掩码寄存器；地址与布局表一致
    oracle: Sail whole-register/mask load 语义与 Bundles 编码；内部物理槽布局为 inferred
    completion: 两笔事务的读地址、写地址和写数据均与 oracle 对账，完成后静默
    status: active
  - id: S-MAP-STRIDE
    requirement: FC-MAP
    stimulus: 运行 isStride=1/nf=3/m1/e8/vstart=2 事务，使用非零跨步映射前缀并按合法批次提供 RAB/RAT
    expected: 跨步事务跳过生产者预留槽，四个字段映射到预期旧/新物理地址并完成写回
    oracle: Chisel 推导的跨步偏移映射，作为 inferred 实现合同
    completion: 检查四个字段的读地址、写地址、写数据及完成后的空闲
    status: active
  - id: S-PARTIAL-ELEMENT
    requirement: FC-ARCH-PARTIAL
    stimulus: 运行 m4/e16/nf=0/vstart=3 的合法部分加载，旧/新向量使用可区分字节
    expected: 异常元素之前的 3 个 e16 元素取新值，异常元素及其后的 5 个元素取旧值；后续未写寄存器写旧值
    oracle: Sail 活动/未写元素语义与独立字节 oracle；具体 6 字节边界为 inferred 时序映射
    completion: 比较异常寄存器及所有未写寄存器的写回数据，完成后检查无额外写
    status: active
  - id: S-PARTIAL-REGISTER
    requirement: FC-ARCH-PARTIAL
    stimulus: 运行 m4/e8/nf=0/vstart=20 的合法部分加载
    expected: vd0 已完全写完不写回；vd1 以 4 字节为界合并；vd2、vd3 写旧值
    oracle: Sail 元素边界和独立字节模型；寄存器级处理范围为 inferred
    completion: 逐地址核对写集合与数据，并确认 vd0 无写回
    status: active
  - id: S-BYTE-EEW
    requirement: FC-BYTE-MERGE
    stimulus: 分别运行 e8/vstart=5、e16/vstart=3、e32/vstart=2、e64/vstart=1 的合法 m4 部分加载，并各补一个 vstart=0 对照
    expected: 写回数据在 EEW 对应的偏移前取新值、偏移起取旧值；vstart=0 对照全部取旧值，不能发生整字交换
    oracle: GetE8OffsetInVreg/独立字节偏移模型，明确标注实现推导；Sail 提供元素结果语义
    completion: 四种 EEW 与零偏移对照均逐字节比较，检查写地址和完成静默
    status: active
  - id: S-INDEX-REMAP
    requirement: FC-REMAP
    stimulus: 运行非分段索引 nf=0/vlmul=m1/vstart=1 的三组事务：veew=e8（ivemul=dvemul）、e16（+1）和 e32（+2），使用不同物理地址
    expected: 三组事务的旧/新读地址按 EMUL 差值重排，写回只落在对应数据结果寄存器，写数据与独立字节 oracle 一致
    oracle: 非分段索引布局模型和 Sail 索引 load 元素宽度语义；RAB/RAT 物理槽排列为 inferred
    completion: 三组事务均核对读/写地址与写数据，并检查无范围外写回
    status: active
  - id: S-READ-ISV0
    requirement: FC-READ
    stimulus: 运行 m4/e8/nf=0/vstart=2 事务，使 vd0 的 lreg=0、后续 lreg 非零；同时覆盖仅搬移的后续寄存器
    expected: 合并范围同时请求旧/新地址，搬移范围只请求旧地址；r_0/r_4 的 isV0 只在逻辑 0 的第一路请求时置位
    oracle: 读请求集合模型与映射输入；读时序为 inferred
    completion: 登记每个未偿还读请求，核对每路 valid/addr/isV0 与完成后的请求清零
    status: active
  - id: S-WRITE-BATCH
    requirement: FC-WRITE
    stimulus: 运行 nf=3/m1/e8/vstart=2 分段事务，使四路合并写回在同一窗口出现
    expected: 四个新物理地址各写一次，数据与独立 oracle 一致，未映射地址无写回
    oracle: 独立写集合 oracle 和 Sail 分段 load 语义
    completion: 在写 valid 拍逐路比较，完成后观察两拍无残留写
    status: active
  - id: S-BUSY-COMPLETE
    requirement: FC-BUSY-COMPLETE
    stimulus: 运行 nf=7/m1/e8/vstart=2 的八字段事务，外部在每批读请求后返回完整响应
    expected: 两批合并写回在有限窗口内完成；活动期间 busy 指示忙，完成后 busy 撤销且无读写请求
    oracle: 有界完成和读响应历史模型；状态机拍数为 inferred
    completion: 记录触发、两批读、两批写、busy 和空闲时间线，直到尾部静默
    status: active
  - id: S-NO-SPURIOUS
    requirement: FC-NO-SPURIOUS
    stimulus: 在 S-PARTIAL-REGISTER 同类事务前后各加入两拍空闲，并持续采样所有读写 valid
    expected: 空闲态读写 valid 为 0；活动期除 vd1/vd2/vd3 预期写和对应读之外无额外地址；完成后无残留 valid
    oracle: 事务预期读写集合和持续不变量
    completion: 对全时间线做每拍检查，完成后检查静默窗口
    status: active
  - id: S-VPRF-TIMING
    requirement: FC-READ
    stimulus: 若上游合同允许，构造读请求后延迟多拍、部分通道先返回、或响应顺序变化的 VPRF 返回
    expected: 尚不能确定；需要 VPRF 消费者合同定义允许延迟、部分响应和完成边界
    oracle: 当前 provided 资料缺少 VPRF 响应时序合同，不能用 RTL 反推为独立规则
    completion: 取得合同后明确响应集合/相位，并用成对延迟与部分响应实验关闭
    status: deferred
    reason: 当前只对确定性完整响应执行活动场景，任意延迟和部分响应仍缺少外部依据
  - id: S-ILLEGAL-DOMAIN
    requirement: FC-MAP
    stimulus: 注入保留 vsew/vlmul、越界 vstart 或不足的 RAB/RAT 映射（仅作为域外说明，不作为 active 功能激励）
    expected: 由上层译码/检查拒绝，本 DUT 不承担错误码或非法输入恢复语义
    oracle: Bundles 编码与 Sail illegal-instruction 语义，责任边界见设计规格
    completion: 不建立 DUT PASS 结论；若上游要求本层检查，需先补充本 DUT 合同与观察端口
    status: out-of-domain
    reason: 非法编码/越界/不完整映射由上层 producer 拒绝，本 DUT 没有对应错误输出，不能把非法探针当作正常功能反例
```

## 观察、对照与残余

所有活动场景在写回 valid 拍比较 `o_toVPRF_w_*_bits_newVdAddr` 与 `newVdData`，在读请求有效拍比较 `o_toVPRF_r_*_valid`、地址和可导出的 `isV0`，并在事务尾部检查无额外 valid。内部 `regMaps`、状态和 `mergedVd` 不作为预期来源；若出现失败，再用波形确认首个偏差。

已明确但尚未关闭的残余包括：`M-VPRF-TIMING` 缺少上游 VPRF 响应时序合同；`M-ILLEGAL-DOMAIN` 依赖上层拒绝；以及除 `r_0/r_4/w_0` 外未导出 `isV0` 位，当前只能依据 Chisel 源的结构性常量说明其值，不能把这些未导出位当作已动态比较字段。

## 退出条件

全部 `active` 场景必须在真实 DUT 上完成对应 `ut_check` 比较并保留日志；所有 `planned` 单元都要由本 DUT 功能用例执行。`deferred` 的 `M-VPRF-TIMING` 保持未证明，`out-of-domain` 的 `M-ILLEGAL-DOMAIN` 不进入硬件通过计数。若实测出现合法输入下的 FAIL，保留失败、波形和缺陷记录；若覆盖或证据不足，报告必须标明 INCOMPLETE，不能以场景数量或历史 PASS 替代硬件通过。
