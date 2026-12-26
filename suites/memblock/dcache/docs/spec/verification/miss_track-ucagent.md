
# MissTrack 验证规格

## 行为划分与来源

本验证针对固定基线 `public-9b0eeb0a5` / DefaultConfig 的真实 `MissTrack` RTL，依据
`ut_project/docs/spec/design/MissTrack.md` 的 18 条 requirements 与 18 个 checkpoints。
当前端口只有 3 lane S0/S2、install、invalidate、clear 与每 lane 单 bit `io_spec_<n>`；
旧基线合同中的 `paddr`、`hash`、`io_alloc_*`、`owners`、`mshr_id`、`s2_hit`、age、
retained 与 `valid/candidate` 双输出在引脚上不存在，不作为当前端口可执行行为；其冲突与
未证明范围见设计规格 OBS-01..04 与待确认项。旧基线 PASS/失败证据仅作历史参考，本轮结论
必须来自当前 native 构建与真实 DUT 运行。

生产/前态约定：单测直接驱动 DUT 端口，不模拟完整 DCache；合法安装/S2 训练使用
4-bit way，只有 popcount==1 的事件形成写入；所有 S0 查询在 t 拍送入 `s0_valid/s0_vaddr`，
在 t+1 拍读取该 lane `io_spec_<n>`；表中状态只由之前合法事件、reset/clear/invalidate
或模型维护。S2 训练按真实 load 流水语义只对已发过 S0 的 lane 在后续拍给出（本层不驱动
无 S0 历史的 S2；多 lane 同时训练用于合法端口压力）。expected 来自独立 Python 模型
`ut_project/model.py`（按设计要求/当前 RTL 推断公式重写，不读取 DUT 内部状态），失败时
保留真实 FAIL，不用改期望掩盖差异。

行为族 × 结果域概览：

| 行为族 \ 结果域 | 命中/保留 | 未命中/候选 | 清除/抑制 | 丢弃/替换 |
|---|---|---|---|---|
| 查询（FG-QUERY） | S-QUERY-UNIQUE | S-QUERY-MISS、S-QUERY-MULTI | S-CLEAR、S-QUERY-BUBBLE | — |
| 安装/训练（FG-EVENT-ENTRY） | S-INSTALL、S-S2TRAIN | S-INSTALL 多 bit 忽略、S-S2TRAIN 多 bit 忽略 | S-INSTALL-INV、S-CLEAR-SUPP | — |
| 维护（FG-MAINT） | S-INVALIDATE 不重叠保留 | S-CLEAR 后无历史 | S-INVALIDATE、S-CLEAR | — |
| 合并/仲裁/替换（FG-EVENT-MERGE-ARB） | S-EVENT-MERGE 更新 | S-ARB-ORDER、S-EVENT-MERGE | — | S-EVENT-ARB、S-REPLACE |
| 复位/索引（FG-RESET-INDEX） | S-INDEX、S-LANES | S-RESET | — | — |

## 逐场景定义

各场景的 `stimulus` 以端口事务为单位，`expected` 与 `oracle` 独立于 DUT 输出；
`completion` 说明何时算观察完成。`M-*` 行为矩阵单元在真实测试中用 `ut_check` 按 id
比较；失败后未走到的单元仍为缺口。

- **S-INDEX / CK-INDEX**：构造只改变 `vaddr[11:6]` 与只改变高位 XOR 对的两组地址，分别
  install 后 S0 查询，再对指定 idx 施加 invalidate；与独立 index 公式模型比较命中/清除。
- **S-RESET / CK-RESET**：先填表并采样一个 S0，再拉高 `reset`，释放后查询旧 vline 并
  采样 `io_spec`；核对表清空与 s1 状态复位。仲裁器无复位只记录可观察行为，不假设固定
  上电优先级。
- **S-LANES / CK-LANES**：同拍对 3 lane 驱动不同 S0 vaddr 与 S2 事件，下一拍同时采样
  3 lane 输出并逐项核对共享表写入，检查无跨 lane 串扰。
- **S-INSTALL / CK-INSTALL**：单 bit way（0001/0010/0100/1000）install 后查询命中；
  多 bit way（0011/1111/0000）install 后查询仍候选；核对同拍 S0 使用旧表。
- **S-INSTALL-INV / CK-INSTALL-INV**：同拍 install+invalidate 覆盖 idx 相同/不同与 way
  重叠/不重叠；核对同 idx 重叠安装不写入、既有重叠项被清除、不同 idx 保留。
- **S-S2TRAIN / CK-S2TRAIN**：合法单 bit S2 训练命中、多 bit way 忽略；覆盖当前拍
  invalidate 命中、上一拍 invalidate 命中、上一拍 clear 与无抑制对照。
- **S-QUERY-UNIQUE / CK-QUERY-UNIQUE**：安装/训练后有效 S0 查询相同 vline，下一拍
  核对 `io_spec=0`；不同 vline 对照为候选，且 t/t+1 拍 clear 条件按合同处理。
- **S-QUERY-MISS / CK-QUERY-MISS**：空表或仅有其他 vline 时有效 S0，下一拍核对
  `io_spec=1`；复位/清除/失效后旧 vline 查询应回候选。
- **S-QUERY-MULTI / CK-QUERY-MULTI**：用不同 way_index 安装两条相同 src_vline（合并键
  不同可共存），S0 查询下一拍看 `io_spec=1`；移除一条后同一查询变 0。
- **S-QUERY-BUBBLE / CK-QUERY-BUBBLE**：先命中后让 lane 连续 `s0_valid=0`，检查下一拍
  `io_spec=0`，恢复有效查询后按表内容输出；确认无旧 retained 语义。
- **S-INVALIDATE / CK-INVALIDATE**：多 idx/way 表项施加重叠/不重叠 invalidate，核对
  命中项清除、未命中项保留及不同 way_index 的 4-bit 掩码解码。
- **S-CLEAR / CK-CLEAR**：表非空且 S0 在途时拉高 clear 一拍，检查当拍三 lane
  `io_spec=0`、上升沿全表清空、同拍事件不写入、下一拍查询无历史。
- **S-CLEAR-SUPP / CK-CLEAR-SUPP**：clear 后紧接一拍合法 S2 训练，之后查询应仍无历史；
  与无 clear 的同刺激对照组（查询命中）比较。
- **S-EVENT-MERGE / CK-EVENT-MERGE**：同拍 install+3 lane S2 覆盖同 {idx,way_index}
  不同 vline、同 vline、与既有表项同键；核对规范事件优先级、更新既有表项 src_vline
  且不占插入端口、合并后只增加一次占用。
- **S-EVENT-ARB / CK-EVENT-ARB**：同拍多个不同键未命中事件竞争；后续逐项查询确认
  同拍只新增一个键，其余丢弃不排队，必要时重复多拍观察轮转。
- **S-ARB-ORDER / CK-ARB-ORDER**：连续同拍多事件改变请求编号与有效组合，反推每次
  授权并按 RRArbiter4 lastGrant 轮转公式比较；reset 后首次顺序只观察/记录，保存为 gap。
- **S-REPLACE / CK-REPLACE**：16 项填满后继续插入观察 nextVictim 轮转淘汰；空槽时
  最低索引优先；invalidate 制造空槽后插入；clear 后重置 nextVictim 再验证。
- **S-WAY-ENCODE / CK-WAY-ENCODE**：四种单 bit way 安装/训练后按不同 invalidate 掩码
  核对编码解码关系；多 bit way 事件作负对照，不产生表项。

## 场景与完成义务

```yaml
kind: verification
dut: MissTrack
behavior_matrix:
  - id: M-INDEX-LOW
    scenario: S-INDEX
    checkpoint: CK-INDEX
    outcome: 低 6 bit vaddr[11:6] 不同地址映射到不同 idx，查询命中/失效清除符合预期
    status: planned
  - id: M-INDEX-XOR
    scenario: S-INDEX
    checkpoint: CK-INDEX
    outcome: 高位 vaddr[47:12] 2-bit 对各 XOR 得到预期 idx，失效按 idx 命中/不命中
    status: planned
  - id: M-RESET-SPEC
    scenario: S-RESET
    checkpoint: CK-RESET
    outcome: 复位后 S0 有效查询输出候选 io_spec=1 且无旧表项命中
    status: planned
  - id: M-RESET-TABLE
    scenario: S-RESET
    checkpoint: CK-RESET
    outcome: 复位清除全部表项，复位后旧安装/训练 vline 不再命中
    status: planned
  - id: M-LANES-OUT
    scenario: S-LANES
    checkpoint: CK-LANES
    outcome: 同拍 3 lane 不同 S0 输入各自输出独立 io_spec，互不串扰
    status: planned
  - id: M-LANES-SHARED
    scenario: S-LANES
    checkpoint: CK-LANES
    outcome: 多 lane S2 事件写入共享表并可被其他 lane 查询命中/按规则丢弃
    status: planned
  - id: M-INSTALL-SINGLE
    scenario: S-INSTALL
    checkpoint: CK-INSTALL
    outcome: 四种单 bit way 安装后对同 vline S0 查询 io_spec=0
    status: planned
  - id: M-INSTALL-MULTI
    scenario: S-INSTALL
    checkpoint: CK-INSTALL
    outcome: 多 bit way 安装被忽略，查询保持候选 io_spec=1
    status: planned
  - id: M-INSTALL-INV-SUPP
    scenario: S-INSTALL-INV
    checkpoint: CK-INSTALL-INV
    outcome: 同拍 idx 相同且 way 重叠的 invalidate 抑制安装，该项不写入
    status: planned
  - id: M-INSTALL-INV-OTHER
    scenario: S-INSTALL-INV
    checkpoint: CK-INSTALL-INV
    outcome: 同拍 idx 不同或 way 不重叠的 invalidate 不抑制安装
    status: planned
  - id: M-TRAIN-BASIC
    scenario: S-S2TRAIN
    checkpoint: CK-S2TRAIN
    outcome: 合法单 bit way S2 训练后同 vline 查询命中
    status: planned
  - id: M-TRAIN-MULTI
    scenario: S-S2TRAIN
    checkpoint: CK-S2TRAIN
    outcome: 多 bit way S2 训练不产生表项，查询保持候选
    status: planned
  - id: M-TRAIN-SUPP
    scenario: S-S2TRAIN
    checkpoint: CK-S2TRAIN
    outcome: 训练被当前/上一拍 invalidate 或上一拍 clear 抑制，无表项写入
    status: planned
  - id: M-QUERY-UNIQUE-HIT
    scenario: S-QUERY-UNIQUE
    checkpoint: CK-QUERY-UNIQUE
    outcome: 表中唯一 src_vline 匹配时下一拍 io_spec=0
    status: planned
  - id: M-QUERY-UNIQUE-CONTROL
    scenario: S-QUERY-UNIQUE
    checkpoint: CK-QUERY-UNIQUE
    outcome: 不同 vline 或 clear 条件不返回唯一命中（按模型为 1 或 0 压制）
    status: planned
  - id: M-QUERY-MISS-EMPTY
    scenario: S-QUERY-MISS
    checkpoint: CK-QUERY-MISS
    outcome: 空表有效 S0 查询下一拍 io_spec=1
    status: planned
  - id: M-QUERY-MISS-OTHER
    scenario: S-QUERY-MISS
    checkpoint: CK-QUERY-MISS
    outcome: 仅存在其他 vline 或旧项已失效时查询仍为候选 io_spec=1
    status: planned
  - id: M-QUERY-MULTI-SAMEVLINE
    scenario: S-QUERY-MULTI
    checkpoint: CK-QUERY-MULTI
    outcome: 两条同 src_vline 不同 way_index 的表项使查询输出候选 io_spec=1
    status: planned
  - id: M-QUERY-MULTI-REMOVE
    scenario: S-QUERY-MULTI
    checkpoint: CK-QUERY-MULTI
    outcome: 多命中移除一条后同 vline 查询恢复唯一命中 io_spec=0
    status: planned
  - id: M-QUERY-BUBBLE-IDLE
    scenario: S-QUERY-BUBBLE
    checkpoint: CK-QUERY-BUBBLE
    outcome: s0_valid=0 气泡下一拍 io_spec=0，不保留上一次结果
    status: planned
  - id: M-QUERY-BUBBLE-RESUME
    scenario: S-QUERY-BUBBLE
    checkpoint: CK-QUERY-BUBBLE
    outcome: 气泡后恢复有效 S0 查询，下一拍按当前表内容输出
    status: planned
  - id: M-INVALIDATE-HIT
    scenario: S-INVALIDATE
    checkpoint: CK-INVALIDATE
    outcome: idx 相同且 way 掩码重叠的 invalidate 清除对应表项
    status: planned
  - id: M-INVALIDATE-MISS
    scenario: S-INVALIDATE
    checkpoint: CK-INVALIDATE
    outcome: idx 不同或 way 掩码不重叠的 invalidate 保留表项
    status: planned
  - id: M-CLEAR-SUPPRESS
    scenario: S-CLEAR
    checkpoint: CK-CLEAR
    outcome: io_clear 当拍所有 lane io_spec=0
    status: planned
  - id: M-CLEAR-EMPTY
    scenario: S-CLEAR
    checkpoint: CK-CLEAR
    outcome: clear 上升沿清空全表，之后查询旧/新 vline 均无历史
    status: planned
  - id: M-CLEAR-NOINSERT
    scenario: S-CLEAR
    checkpoint: CK-CLEAR
    outcome: clear 同拍 install/S2 不写入表项
    status: planned
  - id: M-CLEAR-SUPP-TRAIN
    scenario: S-CLEAR-SUPP
    checkpoint: CK-CLEAR-SUPP
    outcome: clear 后下一拍 S2 训练被抑制，之后查询无历史
    status: planned
  - id: M-CLEAR-SUPP-CONTROL
    scenario: S-CLEAR-SUPP
    checkpoint: CK-CLEAR-SUPP
    outcome: 相同 S2 刺激在无 clear 前拍时正常写入并命中，区分抑制效果
    status: planned
  - id: M-MERGE-SAMEKEY
    scenario: S-EVENT-MERGE
    checkpoint: CK-EVENT-MERGE
    outcome: 同拍同 {idx,way_index} 多事件合并，只有顺序最早规范事件生效
    status: planned
  - id: M-MERGE-EXISTING-UPDATE
    scenario: S-EVENT-MERGE
    checkpoint: CK-EVENT-MERGE
    outcome: 事件键匹配已有表项时更新 src_vline 且不占用新插入端口
    status: planned
  - id: M-ARB-ONEINSERT
    scenario: S-EVENT-ARB
    checkpoint: CK-EVENT-ARB
    outcome: 同拍多个不同键未命中事件只授权一个插入，其余不写入
    status: planned
  - id: M-ARB-DROP
    scenario: S-EVENT-ARB
    checkpoint: CK-EVENT-ARB
    outcome: 未获授权事件直接丢弃，后续拍不会自动补写
    status: planned
  - id: M-ARB-ROTATE
    scenario: S-ARB-ORDER
    checkpoint: CK-ARB-ORDER
    outcome: 连续多事件竞争按 RRArbiter4 lastGrant 轮转规则选择下一次授权
    status: planned
  - id: M-ARB-RESET-OBS
    scenario: S-ARB-RESET-OBS
    checkpoint: CK-ARB-ORDER
    outcome: 复位/上电后首次授权顺序缺少独立合同与仲裁器复位保证
    status: gap
    reason: RRArbiter4 lastGrant 无复位端口且设计合同未确认上电/复位授权顺序；后续实验仅记录可观察结果，关闭需设计 owner 确认
  - id: M-REPLACE-EMPTY
    scenario: S-REPLACE
    checkpoint: CK-REPLACE
    outcome: 存在 invalid 表项时插入选择最低索引空槽
    status: planned
  - id: M-REPLACE-FULL
    scenario: S-REPLACE
    checkpoint: CK-REPLACE
    outcome: 表满后插入按 nextVictim 淘汰旧项并推进指针 (victim+1)%16
    status: planned
  - id: M-REPLACE-PTR-RESET
    scenario: S-REPLACE
    checkpoint: CK-REPLACE
    outcome: clear 复位 nextVictim 后满表替换轮转从预期位置开始
    status: planned
  - id: M-WAY-ENCODE-MAP
    scenario: S-WAY-ENCODE
    checkpoint: CK-WAY-ENCODE
    outcome: 四种单 bit way 的 way_index 编码与 invalidate 4-bit 掩码解码互相匹配
    status: planned
  - id: M-WAY-ENCODE-MULTI
    scenario: S-WAY-ENCODE
    checkpoint: CK-WAY-ENCODE
    outcome: popcount!=1 的事件不产生 way 表项且不影响既有表
    status: planned
scenarios:
  - id: S-INDEX
    requirement: MT-INDEX
    stimulus: 单拍 install 不同 vaddr（分别改变 vaddr[11:6] 与 vaddr[47:12] 的 2-bit XOR 对），随后 S0 查询并按模型 idx 施加 invalidate。
    expected: 只有 idx 相等的表项按 invalidate 被清除，查询命中/候选与独立 XOR index 模型一致。
    oracle: 独立 Python 模型的 index(vaddr) 公式与当前端口 io_spec 预测；旧功能点地址函数为 confirmed 来源。
    completion: 至少覆盖低位索引与高位 XOR 两类地址的安装、查询、失效观察并全部完成 ut_check 比较。
    status: active
  - id: S-RESET
    requirement: MT-RESET
    stimulus: 填充若干表项并让 lane 采样一个 S0，随后驱动 reset 有效至少一个上升沿，释放后查询旧/新 vline。
    expected: 复位后 s1 采样状态清零，旧项不再命中，S0 有效查询输出候选 1；表字段与 nextVictim 复位。
    oracle: 独立模型在 reset 时清空模型表/状态并预测后续 io_spec；RTL 复位分支为 inferred 来源。
    completion: 复位当拍与释放后首拍/后续查询均完成采样比较，记录仲裁器观察值。
    status: active
  - id: S-LANES
    requirement: MT-LANES
    stimulus: 同拍对 3 lane 分别驱动不同 s0_vaddr 与不同 s2_vaddr/way，覆盖一个 lane 命中、一个未命中、一个 S2 事件。
    expected: 下一拍 io_spec_0/1/2 各自符合模型独立预测，S2 事件按共享表规则写入或丢弃。
    oracle: 独立模型按 lane 保存 s1Resident/s1Sampled 并共享一张表。
    completion: 至少一次三 lane 同拍输出比较与后续跨 lane 查询比较，确认共享与独立部分。
    status: active
  - id: S-INSTALL
    requirement: MT-INSTALL
    stimulus: 依次用四种单 bit way 安装不同 vline，再用多 bit way 安装；安装后对同 vline 发 S0 查询并采样下一拍输出。
    expected: 单 bit 安装项命中 io_spec=0；多 bit 安装无表项 io_spec=1；同拍 S0 使用更新前表。
    oracle: 独立模型仅对 popcount(way)==1 生成写入并预测 io_spec。
    completion: 四种单 bit way 与至少三种多 bit/零 way 负对照均完成查询比较。
    status: active
  - id: S-INSTALL-INV
    requirement: MT-INSTALL-INV
    stimulus: 同拍驱动 install 与 invalidate，覆盖 idx 相等/不等、way 重叠/不重叠，并同时预置一个将被 invalidate 清除的既有表项。
    expected: 仅 idx 相等且 way 重叠时安装被抑制；既有重叠项被清除；不重叠安装写入成功。
    oracle: 独立模型按事件有效方程与 invalidate 清除集合预测最终表和行为。
    completion: 四类交叉组合均完成查询比较并核对无残留覆盖写入。
    status: active
  - id: S-S2TRAIN
    requirement: MT-S2TRAIN
    stimulus: 在 lane0/1/2 驱动单 bit 与多 bit way S2 事件，并分别叠加当前拍 invalidate 命中、上一拍 invalidate 命中、上一拍 clear。
    expected: 仅满足条件（单 bit way、非 previousClear、当前/上一拍 invalidate 不重叠）的训练写入并命中；其余不写入。
    oracle: 独立模型按训练有效条件和跨拍 previous 寄存器预测。
    completion: 3 lane 单 bit 成功、多 bit 负对照及三种抑制条件均有后续查询比较。
    status: active
  - id: S-QUERY-UNIQUE
    requirement: MT-QUERY-UNIQUE
    stimulus: 安装或训练一条 vline 后发有效 S0 查询；另以不同 vline、带 clear 的对照发 S0。
    expected: 唯一匹配且无 clear 时下一拍 io_spec=0；不同 vline 为 1（当前 clear 拍输出 0）。
    oracle: 独立模型按 src_vline 精确唯一匹配、s1Sampled 与 clear 预测。
    completion: 命中与对照组均完成 S0→下一拍 io_spec 比较，覆盖至少一次安装在先与训练在先。
    status: active
  - id: S-QUERY-MISS
    requirement: MT-QUERY-MISS
    stimulus: 空表或仅含其它 vline 时发有效 S0 查询；再覆盖复位/清除/失效后查询旧 vline。
    expected: 无匹配时下一拍 io_spec=1。
    oracle: 独立模型匹配计数为 0 时输出候选 1。
    completion: 空表、他项存在、旧项清除后三类查询均完成比较。
    status: active
  - id: S-QUERY-MULTI
    requirement: MT-QUERY-MULTI
    stimulus: 用相同 vaddr 但不同单 bit way 安装两条表项（同 idx、不同 way_index 合并键），S0 查询该 vline；再用 invalidate 清除其中一条后复查。
    expected: 两条匹配时下一拍 io_spec=1；移除一条后同一查询 io_spec=0。
    oracle: 独立模型按 src_vline 匹配计数 >1 预测候选 1、=1 预测 0。
    completion: 多匹配与恢复到唯一匹配两次查询均完成 io_spec 比较。
    status: active
  - id: S-QUERY-BUBBLE
    requirement: MT-QUERY-BUBBLE
    stimulus: 先用有效 S0 命中某 vline，再让该 lane 连续 s0_valid=0 两拍，随后恢复有效 S0 查询。
    expected: 气泡拍之后下一拍 io_spec=0；恢复后按当前表内容输出，不沿用旧 retained 结果。
    oracle: 独立模型 s1Sampled=s0_valid 每拍更新并预测输出。
    completion: 命中→连续气泡→恢复查询全过程的每拍三 lane 输出均完成比较。
    status: active
  - id: S-INVALIDATE
    requirement: MT-INVALIDATE
    stimulus: 安装多条不同 idx/way 的表项，逐次施加匹配 idx 与匹配/不匹配 way 的 invalidate，检查不同 way_index 解码。
    expected: 仅 idx 相等且 way 掩码与 (1<<way_index) 相交的项被清除，其余项仍命中。
    oracle: 独立模型按 idx 相等与 way_index 解码预测有效表项集合。
    completion: 至少覆盖 idx 命中/未命中与 way 命中/未命中组合及四种 way_index。
    status: active
  - id: S-CLEAR
    requirement: MT-CLEAR
    stimulus: 表非空且 S0 采样在途时拉高 io_clear 一拍，同时可叠加 install/S2 事件；观察当拍与后续查询。
    expected: clear 当前拍所有 io_spec=0；上升沿清空表并复位 nextVictim；同拍事件不写入；之后查询候选 1。
    oracle: 独立模型在当前 clear 拍组合压制输出并清空状态。
    completion: clear 当拍、清空后查询、同拍事件不写入三项均完成比较。
    status: active
  - id: S-CLEAR-SUPP
    requirement: MT-CLEAR-SUPP
    stimulus: 先拉高 clear 一拍，下一拍在 lane 施加合法单 bit way S2 训练；用无 clear 前拍的同刺激作对照。
    expected: clear 后一拍训练被 previousClear 抑制，后续查询无历史；无 clear 对照组训练写入并命中。
    oracle: 独立模型按 previousClear 有效方程预测写入与否。
    completion: 抑制组与对照组均完成后续 S0 查询比较，区分真抑制与未驱动。
    status: active
  - id: S-EVENT-MERGE
    requirement: MT-EVENT-MERGE
    stimulus: 同拍组合 install 与 3 lane S2，构造相同 {idx,way_index} 不同 vline、相同 vline、与既有表项同键，以及部分事件无效的场景。
    expected: 按 install > lane0 > lane1 > lane2 选择最早有效规范事件；同键只更新一条表项 src_vline 且不占插入端口；合并/覆盖结果符合模型。
    oracle: 独立模型按 idx+way_index 键合并与规范事件优先级预测最终 src_vline 和占用。
    completion: 覆盖既有项更新、空表插入合并、多事件同键与负对照，并逐项查询比较。
    status: active
  - id: S-EVENT-ARB
    requirement: MT-EVENT-ARB
    stimulus: 同拍所有 4 事件位（install+3 lane S2）指向不同未命中键；记录插入后表变化并在后续拍查询全部键。
    expected: 一拍只授权一个事件写入，未授权事件直接丢弃不排队；重复多拍呈轮转效果。
    oracle: 独立模型实现 RRArbiter4 选择并只提交 chosen 事件。
    completion: 至少一次四事件竞争与一次后续无新事件拍查询，确认仅一个键存在且其余仍候选。
    status: active
  - id: S-ARB-ORDER
    requirement: MT-ARB-ORDER
    stimulus: 连续多拍以不同请求编号子集驱动多事件竞争，覆盖 lastGrant=0..3 的轮转。
    expected: 授权结果符合从 lastGrant 之后扫描的轮转规则。
    oracle: 独立模型在进入测试前通过合法单事件授权建立已知 lastGrant 后预测后续轮转。
    completion: 已知 lastGrant 的轮转序列完成预测与查询比较。
    status: active
  - id: S-ARB-RESET-OBS
    requirement: MT-ARB-ORDER
    stimulus: 复位/上电后在未先建立已知 lastGrant 的情况下驱动多个不同键事件竞争，记录首次授权顺序。
    expected: 待设计 owner 确认；RRArbiter4 lastGrant 无复位端口，当前无法用已确认独立合同定义固定首次授权期望。
    oracle: 无独立依据（仅 RTL 静态观察与可记录端口行为）；M-ARB-RESET-OBS 保持 gap，不能用模型推定值冒充 confirmed。
    completion: 设计 owner 确认上电/复位授权顺序与 lastGrant 初值合同后补定向比较；当前仅保留缺口。
    status: deferred
    reason: RRArbiter4 lastGrant 无复位端口且设计合同未确认上电/复位授权顺序；后续实验仅记录可观察结果，关闭需设计 owner 确认
  - id: S-REPLACE
    requirement: MT-REPLACE
    stimulus: 通过 install 填充 16 个不同键；另在有空槽、失效制造空槽、clear 重置后继续插入，跟踪淘汰与保留项。
    expected: 有空槽时选最低索引空槽；满表时按 nextVictim 替换并更新 (victim+1)%16；clear 重置指针。
    oracle: 独立模型维护空槽/nextVictim 指针预测 victim 与最终命中集合。
    completion: 空槽优先、满表轮转、clear 重置三类插入后查询比较均完成。
    status: active
  - id: S-WAY-ENCODE
    requirement: MT-WAY-ENCODE
    stimulus: 四种单 bit way 分别安装/训练，再以各 way 组合掩码 invalidate；同时用多 bit way 事件负对照。
    expected: 单 bit way 编码与 invalidate 解码一致，命中正确 way 的项被清除；多 bit 事件不写入。
    oracle: 独立模型 way_index 编码表与 (1<<way_index) 掩码预测失效集合。
    completion: 四种 way 与多 bit 负对照均完成查询/失效比较。
    status: active
```

## 独立预期、比较位置与完成义务

- 独立 oracle：`ut_project/model.py` 为独立软件状态机，基于设计规格与当前 RTL 推断规则
  实现；不读取 DUT 内部信号，不使用 DUT 输出作为 expected。模型包含索引/way 编码、
  每 lane S0/S2 状态、16 项表、previousClear/previousInvalidate、nextVictim 与 RRArbiter4。
- 比较位置：所有 planned 单元在真实 DUT 驱动一/多拍后，在采样点读取 `io_spec_0/1/2`
  并通过 `ut_check(id, expected=模型值, actual=实测值)` 比较；失败保留真实 FAIL。比较值
  与实测值分开记录，不使用常量或两份预期。
- 完成义务：每个 active 场景至少被一个真实 DUT 节点执行并完成其 planned 单元比较；
  未走到的单元保持未完成而不是 PASS。`M-ARB-RESET-OBS` 为 gap，需设计 owner 确认仲裁器
  复位语义后再补定向检查。旧基线 paddr/hash/owners/alloc/pending/age/retained 与双输出
  行为在当前端口无对应输入/输出，列为 out-of-domain/未证明（设计规格 OBS-01/03），不纳入
  当前 active 场景，也不据此声称整个 MissTrack 已全功能验证。

## 退出与残余

本轮终点以当前 native 构建的全量运行与覆盖审阅为准：若全部 active 场景在真实 DUT 上
执行、所有 planned 单元有比较记录且覆盖缺口已逐项处置，则可报告流程完成；但
`inferred` 要求未得到设计 owner 确认、`M-ARB-RESET-OBS` 仍为 gap，以及旧合同冲突字段
未证明时，硬件验收保持未通过/INCOMPLETE，报告需明确列出缺失资料、未覆盖端口行为和后续
补测/确认动作。
