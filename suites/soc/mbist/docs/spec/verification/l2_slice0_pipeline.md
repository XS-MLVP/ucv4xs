
# l2_slice0_pipeline 验证规格

## 范围、依据与复用边界

本规格适用于香山公开主线 `public-9b0eeb0a5`、`DefaultConfig` 下的
`dut:mbist/l2_slice0_pipeline`，生成顶层为 `L2Slice`。本轮 RTL 为
`inputs/rtl/L2Slice.sv`，共 217 行，SHA-256 为
`22fa6cc6671670f6c450561920f07299e8aea6fc294a080df3115e4ea88cfef5`。设计依据见
[设计主规格](../design/l2_slice0_pipeline.md)，覆盖门禁见
[COVERAGE-POLICY.json](../../../manifest/l2_slice0_pipeline.json)。

`UTProject(action="inspect")` 返回 `document_mode=derive` 且 `documents={}`，启动时没有
独立设计或接口合同。因此本规格中的 expected、oracle、合法输入域和产品级完成语义全部是
**inferred characterization**，不能标为 `confirmed`，也不能用当前 RTL、DUT 运行输出或本轮
自写文档反过来证明其产品正确性。

`previous_project` 只作为只读候选复用参考。其基线、RTL 哈希、历史节点、历史收据和历史
PASS 均不能作为当前基线的验证信用；本规格只复用可核对的行为分类、反例边界和稳定场景 ID，
并已按当前 217 行 RTL 重新核对。历史交付保留 `INCOMPLETE` 和六项 OPEN，不因本轮规格细化
升级为完成。历史早期手工期望缺少显式 `array=0` 产生的 FAIL 属于验证设施构造错误，作为
反例边界保留，但不计为本轮 RTL 失败或当前运行结果。

本阶段只定义实现和运行合同，没有执行构建、仿真或覆盖；所有未运行条目保持 `planned` 或
`gap`，不得填入 `pass`/`fail`。

## 硬件事件、生产者与接收者

本 DUT 是 Slice 0 MBIST 流水切点。叶端验证只驱动实际公开端口，不把控制器、L2Cache 多路
分发、目标阵列内部读写或上游消费行为当成已证明事实。

| 角色 | 实际端口 | 本层责任 |
| --- | --- | --- |
| 平台 | `clock`、`reset` | 提供同步上升沿和高有效异步复位；复位相位与在途处置的产品规则由 `OPEN-RESET-01` 承接。 |
| 父端 MBIST 命令生产者 | `mbist_array[5:0]`、`mbist_all`、`mbist_req`、`mbist_writeen`、`mbist_readen`、`mbist_be[7:0]`、`mbist_addr[12:0]`、`mbist_indata[147:0]`、`mbist_addr_rd[12:0]` | 在上升沿前给出已知输入。叶端可形成特征化样本；生产可达性、许可和字段语义由 `OPEN-CTRL-01` 承接。 |
| Directory 路 0 接收端 | `toNextPipeline_0_array[4:0]`、`all`、`req`、`writeen`、`be[7:0]`、`addr[9:0]`、`indata[147:0]`、`readen`、`addr_rd[9:0]` | 在沿后稳定窗观察本层输出；实际阵列接受、提交和副作用由 Directory 与 `OPEN-ACK-01` 承接。 |
| DataStorage 路 1 接收端 | `toNextPipeline_1_array[5:0]`、`all`、`req`、`writeen`、`be`、`addr[12:0]`、`indata[136:0]`、`readen`、`addr_rd[12:0]` | 在沿后稳定窗观察本层输出；实际阵列接受、提交和副作用由 DataStorage 与 `OPEN-ACK-01` 承接。 |
| Directory 路 0 返回生产者 | `toNextPipeline_0_ack`、`toNextPipeline_0_outdata[147:0]` | 提供实时 ACK 电平与读字；返回有效窗和请求关联由 `OPEN-RETURN-01` 承接。 |
| DataStorage 路 1 返回生产者 | `toNextPipeline_1_ack`、`toNextPipeline_1_outdata[136:0]` | 提供实时 ACK 电平与读字；返回有效窗和请求关联由 `OPEN-RETURN-01` 承接。 |
| 父端结果接收者 | `mbist_ack`、`mbist_outdata[147:0]` | 观察组合 ACK 电平和寄存读字；实际消费由控制器与 `OPEN-RETURN-01` 承接。 |

接口没有 `ready`、`valid`、请求 ID、完成计数、取消、重放、错误或 flush 端口。因此不得把
本层事件写成握手、背压或事务完成：

- **沿前快照 `E^-`**：在 `clock=0` 时驱动全部输入并保持到上升沿，冻结输入、两路子 ACK、
  两路返回以及由输入历史导出的沿前状态。
- **沿后快照 `E^+`**：上升沿后等待寄存和组合传播稳定，一次比较全部相关输出。该快照只是
  本层采样事件后的电平，不代表 Directory 或 DataStorage 已接受，也不代表父端已消费。
- **无沿稳定窗 `W`**：固定 `clock=0`，只改变指定输入并等待传播。改变两路子 ACK 时只有
  `mbist_ack` 可以组合变化；改变当前命令、载荷、请求或返回不得旁路到寄存输出。复位上升沿
  在 `W` 内异步清除九个命令/载荷/请求寄存器。
- **请求事件**：每个非复位上升沿独立采样 `mbist_req`。两路 `req` 是同一已采样电平，
  `mbist_ack` 是已采样请求与两路实时子 ACK 或值的组合相与，不是完成脉冲。
- **命令事件**：入口活动条件为
  `mbist_all | (mbist_req & (6'h11 <= mbist_array <= 6'h22))`。非复位上升沿满足活动条件时
  更新数组、广播、读写使能；活动且 `mbist_readen | mbist_writeen` 时同沿更新四个载荷字段。
- **读字事件**：上升沿满足当前入口活动条件时，按沿前已保存的完整数组选择返回：路 0 取
  148 位，路 1 取 137 位并补高 11 位零，沿前空选写 148 位零；非活动沿保持。当前数组只参与
  活动判定和沿后命令更新，不参与同沿读字选路。
- **异步复位事件**：`reset=1` 异步清零命令 4 项、载荷 4 项和请求 1 项，共九个寄存器；
  `mbist_outdata` 不在异步复位列表内。复位保持中的上升沿仍按读字规则更新或保持。

所有输入与输出位宽单位为 bit。数组、地址、掩码和数据都按无符号位图比较；地址单位、掩码
语义和位宽裁剪是否可接受属于 `OPEN-CTRL-01`、`OPEN-ACK-01`，不能由本层切片形状自行确认。

## 事务 API 合同与最小合法样本

环境公开 `await env.reset(...)`、`await env.window(frame)`、`await env.edge(frame)` 和
`await env.finish()`，参数只接受完整 `LeafInputs`（`Command`/`Payload`/`ChildResponse`），
不接受 raw-pin mapping；未知字段、部分缺失载荷、类型错误和位宽越界在构造或边界立即拒绝。
字段值合法只表示当前叶端位宽合法，不把 `OPEN-CTRL-01` 的产品许可升级为 confirmed。

| API 阶段 | 对应调用 | 实际语义与禁止扩张 |
| --- | --- | --- |
| 请求发射 | `window(frame)` / `edge(frame)` 的驱动路径 | 将完整父端命令/载荷、复位和两路子返回电平写入 DUT 输入；调用返回前不把驱动意图称作目标接受。 |
| 本地接受/沿采样 | `edge` 内的 `E^-`/`E^+` 与 `window` 的 `W` | 仅表示当前相位完成监视和独立比较；接口无 `ready`/`valid`/commit，不能给出“目标已接受”结论。 |
| 响应观察 | 调用返回的 `LeafObservation` | `directory`/`data_storage`/`ack`/`read_data` 是已比较叶端电平；`ack` 不是完成脉冲，`read_data` 不是消费者交付。 |
| 观测结束 | `await env.finish()` | 只核对所有已安排的观察义务已比较；不推进时钟、不补响应，也不表示硬件事务完成。 |

最小合法 API 事务从稳定复位开始：先调用 `await env.reset()` 比较断言和释放两个 `W`，
再向 `env.edge` 发送
`LeafInputs(command=Command(array=0x1A, request=1), directory=ChildResponse(read_data=(1 << 147) | 0x175), data_storage=ChildResponse(read_data=(1 << 136) | 0x25A))`。
`Command` 的读写使能缺省为 0、`Payload` 缺省为全零是显式 idle 域；任何非空 `Payload`
必须四字段齐全。该首个活动沿的独立固定 expected 为：

- `E^-` 时两路命令、`mbist_ack` 均为 0，`mbist_outdata` 尚无已建立历史，不参与比较。
- `E^+` 后路 0 为 `array=0x1A, req=1`，其余命令和载荷字段为 0；路 1 为
  `array=0, req=1`，其余命令和载荷字段为 0。
- `mbist_ack=0`，因为沿前采样请求为 0；`mbist_outdata=0`，因为沿前空选且当前活动沿
  将读字写零。两路子返回的异值在该沿都不应旁路到 `mbist_outdata`。
- `env.finish()` 无未结清观察；该样本只验证 API 与固定 expected，后续场景执行才可赋予
  对应真实 DUT 功能信用。

## 等价类、边界与大空间抽样

数组输入只有 64 个 6 位编码，采用完整定向扫描，不用随机替代。载荷、返回和组合历史远大于
可穷举空间，不要求全笛卡尔积；按行为改变点选取等价类和区分性交叉：

1. 数组分为路 0 段 `0x11..0x1a`、路 1 段 `0x1b..0x22`、域外值三类，并交叉广播开关、
   请求 0/1、旧资格历史和相邻端点。
2. 读写使能取 `(readen,writeen)=00/01/10/11`，交叉活动与非活动来源；载荷按保留位和裁剪
   边界位 0/1/7、9/10/12、136/137/147 及全零/全一选取，不枚举其余组合。
3. ACK 取两路实时值 `00/01/10/11`，交叉已采样请求 0/1、五种资格历史和沿间变化；请求时序
   另用撤销、恢复和连续活动沿区分。
4. 读字按沿前数组路 0、路 1、空选三类，交叉当前活动/非活动、广播、低 ACK、读写 00、
   连续双向换路和沿间返回变化。
5. 复位按断言无沿窗、复位高电平非活动沿、复位高电平活动沿、释放无沿窗、首活动沿和次活动
   沿拆分；交叉复位前读字保留或清零两种起点。

| 等价类 ID | 合法前提与历史 | 合并或拆分依据 | 正确与代表性错误差异 | 计划比较位置 | 状态 |
| --- | --- | --- | --- | --- | --- |
| `EQ-SELECT-RANGE` | 稳定释放；无广播高请求；先置可辨旧路 | 64 个数组编码有限，按两段、域外和相邻边界拆分 | 正确按完整 6 位译码；先截低 5 位会把 `0x31` 误认成 `0x11` | `CK-SELECT`，两路命令端口 `E^+` | planned |
| `EQ-SELECT-HOLD` | 单路、段内广播、域外广播四类旧资格 | 非活动沿与无沿窗是不同事件 | 正确保持沿前资格，仅独立请求更新；误清或误采当前输入会改变输出 | `CK-SELECT`、`CK-ACK`，`W` 与 `E^+` | planned |
| `EQ-SELECT-BROADCAST` | 低请求；高/低广播；段内和域外数组 | 广播来源与数组范围改变双路资格 | 正确高广播双路有资格；仅按请求激活或只放一路会漏资格 | `CK-SELECT`，两路命令端口 `E^+` | planned |
| `EQ-PAYLOAD-ENABLE` | 已知旧载荷；活动来源 × 四种读写使能 | 采样条件依赖活动与使能或值 | 正确 01/10/11 均整组装载、活动 00 保持载荷；只锁写或 00 误采会不同 | `CK-PAYLOAD`，两路载荷端口 `E^+` | planned |
| `EQ-PAYLOAD-WIDTH` | 双路资格及单路资格；可辨边界位图 | 保留位与裁剪位必须逐位区分 | 正确路 0 两地址低 10 位、路 1 掩码位 0 和数据低 137 位；反向裁剪或资格屏蔽常显字段可辨 | `CK-PAYLOAD` 联合 `CK-SELECT` | planned |
| `EQ-ACK-QUAL` | 五种资格历史；请求样本 0/1；子 ACK 四组合 | ACK 汇聚不依赖资格，须交叉覆盖 | 正确 `reqReg & (ack0 \| ack1)`；按资格门控、误用 AND 或未采样请求可辨 | `CK-ACK`，`E^+` 与 `W` | planned |
| `EQ-ACK-PHASE` | 同一请求样本；沿间改 ACK 或当前请求；低 ACK 连续活动沿 | 组合 ACK 与沿采样请求相位不同 | 正确 ACK 随子 ACK 即时变、当前请求到下一沿才变；直接旁路当前请求或把 ACK 当反压可辨 | `CK-ACK`、`CK-SELECT`、`CK-PAYLOAD` | planned |
| `EQ-RETURN-SWAP` | 已建立沿前数组；连续双向换路；两路返回异值带序号 | 读字路由用沿前数组，须用序列区分同拍与延迟 | 正确换路首沿取旧路；用新数组或延迟一拍会取错返回 | `CK-RETURN`，`mbist_outdata` `E^+` | planned |
| `EQ-RETURN-BROADCAST` | 两种沿前数组；正常请求与高广播；单路/双路旧资格 | 广播只改变命令资格，不改变读字路由 | 正确按旧路取数；按广播合并、按资格门控或看当前数组可辨 | `CK-RETURN`，`mbist_outdata` `E^+` | planned |
| `EQ-RETURN-WAIT` | 已知非零旧字；低 ACK；非活动与活动空选 | 保持和清零由当前活动与沿前空选共同决定 | 正确非活动保持、活动空选写零；活动即清零或低 ACK 冻结更新可辨 | `CK-COVER-WAIT`、`CK-RETURN` | planned |
| `EQ-RESET-CLEAR` | 非零命令、载荷、读字和高子 ACK；低相位断言 | 异步清零、无沿保持和复位中活动沿需拆开 | 正确异步清九个寄存器且读字保持；误清读字或禁止复位中活动更新可辨 | `CK-RESET`，`W` 与 `E^+` | planned |
| `EQ-RESET-RECOVER` | 复位中读字保持或已清零；低相位释放 | 释放无采样，首活动沿与次活动沿作用不同 | 正确释放不采样、首活动沿空选写零并装命令、次沿按新历史读回；释放即采样可辨 | `CK-RESET`，`W` 与连续 `E^+` | planned |
| `EQ-OPEN-GAPS` | 独立产品合同缺失 | 不能把叶端特征化升级为系统接受、提交、消费或四态结论 | 缺口见六项 OPEN，不计入 planned 行为通过 | 对应 gap 场景 | gap |
| `EQ-OUT-OF-DOMAIN` | L2 多切片集成与目标阵列内部实现 | 责任由上层或目标方承接 | 本级只比较已到达的 Slice 0 端口，不证明其他层次 | 对应 out-of-domain 场景 | out-of-domain |

## 行为类 × 结果域矩阵

`planned` 只表示已定义待执行的比较，不代表 PASS。`gap` 表示缺少独立依据或执行证据，
`out-of-domain` 表示由其他层承接。所有已运行结果必须由后续同轮签名运行补充，本阶段不填
`pass`/`fail`。

| 行为类 | 本级更新或呈现 | 本级保持或屏蔽 | 特殊相位与位宽 | 产品或集成终态 |
| --- | --- | --- | --- | --- |
| `G-SELECT` | planned：`SC-SELECT-RANGE`、`SC-SELECT-BROADCAST` 覆盖两段、广播和跨路 | planned：`SC-SELECT-HOLD` 覆盖非活动沿和无沿保持 | planned：完整 6 位分类、路 0 低 5 位投影与 `0x31` 别名对照 | gap：`SC-GAP-CTRL` 承接许可与裁剪；out-of-domain：`SC-SCOPE-L2` 承接多路分发 |
| `G-PAYLOAD` | planned：`SC-PAYLOAD-ENABLE` 覆盖四种使能和活动来源 | planned：活动 00、非活动及无沿保持 | planned：`SC-PAYLOAD-WIDTH` 覆盖两地址、掩码和数据裁剪及无资格常显 | gap：`SC-GAP-CTRL`、`SC-GAP-ACK`；out-of-domain：`SC-SCOPE-ARRAY` 承接目标阵列读写 |
| `G-ACK` | planned：`SC-ACK-QUAL` 覆盖请求扇出和两路 ACK 汇聚 | planned：零请求屏蔽、低 ACK 与撤销 | planned：`SC-ACK-PHASE` 覆盖沿间组合传播和跨沿请求采样 | gap：`SC-GAP-ACK`、`SC-GAP-RETURN` 承接接受、提交、等待和消费 |
| `G-RETURN` | planned：`SC-RETURN-SWAP`、`SC-RETURN-BROADCAST` 覆盖旧路取数和零扩展 | planned：非活动、低 ACK 和无沿保持 | planned：`SC-RETURN-WAIT-EMPTY` 覆盖活动空选写零 | gap：`SC-GAP-RETURN` 承接返回有效窗、归属和实际消费 |
| `G-RESET` | planned：`SC-RESET-CLEAR`、`SC-RESET-RECOVER` 覆盖异步清零和恢复 | planned：已知读字无沿及非活动保持、高子 ACK 屏蔽 | planned：复位中活动沿、释放首沿和次沿 | gap：`SC-GAP-RESET`、`SC-GAP-RETURN` 承接在途取消、旧返回隔离和首个消费 |
| 全部五类 | planned：上述十二个 active 场景的端口比较 | planned：各场景的无沿和保持义务 | gap：`SC-GAP-X` 承接四态和未初始化策略 | gap：`SC-GAP-EXEC` 承接当前构建、运行、覆盖和属性证据；na：本级无故障、重放或取消输出 |

## 场景级硬件事务与完成义务

以下场景均从稳定复位或已比较的预置沿建立前态。每个上升沿先冻结 `E^-` 和 expected，再取
`E^+`；无沿比较在 `W` 中完成。所有比较读取实际端口和独立输入历史，不读取 DUT 内部状态。

| 场景 | 要求 / 检查点 | 生产者输入、前态与事件 | 接收端观察与完成义务 |
| --- | --- | --- | --- |
| `SC-SELECT-RANGE` | `P-SELECT` / `CK-SELECT` | 父端在无广播、高请求下扫描 `0x00..0x3f`，并执行 `0x10→0x11`、`0x1a→0x1b`、`0x1b→0x1a`、`0x1f→0x20`、`0x22→0x23`、`0x11/0x31`。域外值先预置可辨旧命令。 | Directory 和 DataStorage 在每个 `E^+` 比较两路 `array/all/writeen/readen/addr/addr_rd/req`；域外沿保持旧命令，仅请求独立采样。完成 64 个编码和全部边界序列。 |
| `SC-SELECT-HOLD` | `P-SELECT` / `CK-SELECT` | 建立路 0、路 1、段内广播、域外广播四类旧资格；在 `W` 改变数组、广播和使能，再给域外高请求或段内低请求的非活动沿。 | 两路在 `W` 与 `E^+` 保持旧命令资格和载荷；`req` 在非活动沿仍按当前请求更新。完成四类历史 × 两类事件。 |
| `SC-SELECT-BROADCAST` | `P-SELECT` / `CK-SELECT` | 父端在 `mbist_req=0` 下对段内路 0、段内路 1、域外数组分别给 `mbist_all=1`，并用相同数组和旧历史给 `all=0` 对照。 | 高广播后两路均有资格，路 0 数组取低 5 位、路 1 保留 6 位；低广播保持旧命令。逐类完成两路命令比较。 |
| `SC-PAYLOAD-ENABLE` | `P-PAYLOAD` / `CK-PAYLOAD` | 对段内请求、低请求高广播、域外高请求、段内低请求四类来源，交叉读写使能 `00/01/10/11`；每次先置旧载荷再换新载荷，ACK 保持 00，并单改 `W` 输入。 | 活动 01/10/11 同沿更新四字段；活动 00 只更新命令资格而保留旧载荷；非活动和 `W` 均保持。完成全部交叉格和沿间对照。 |
| `SC-PAYLOAD-WIDTH` | `P-PAYLOAD` / `CK-PAYLOAD`、`CK-SELECT` | 广播放开两路，使用写址 `0x16a5`、读址 `0x0d3c`、掩码 `0xa5`、数据 `(1<<147)\|(1<<136)\|0x53`；逐次翻位 9/10/12、0/1/7、136/137/147，并取全零、全一及单路资格。 | 路 0 地址取低 10 位、掩码和数据全宽；路 1 地址全 13 位、掩码取位 0、数据取低 137 位。无资格路地址门控为零而 `be/indata` 常显。逐位完成比较。 |
| `SC-ACK-QUAL` | `P-ACK` / `CK-ACK` | 建立路 0、路 1、段内广播、域外广播、复位后空资格五种历史；各采请求 0/1，并在 `W` 遍历两路子 ACK `00/01/10/11`。 | 两路 `req` 等于最近非复位沿样本；请求 0 时 ACK 恒 0，请求 1 时仅子 ACK 00 给 0。未选路和无资格路 ACK 仍参与或值。完成 5×2×4 格和重复高电平。 |
| `SC-ACK-PHASE` | `P-ACK` / `CK-ACK`、`CK-SELECT`、`CK-PAYLOAD` | 保持单路历史与子 ACK=01，在 `W` 撤销或恢复当前 `mbist_req`，再取下一非活动沿；另在子 ACK=00 下连续给两份不同活动命令和载荷。 | `W` 中请求扇出和 ACK 只按已采样请求，当前请求到下一沿才变；子 ACK 变化在 `W` 即时反映。低 ACK 不阻止连续命令和载荷更新。完成全部窗口和沿。 |
| `SC-RETURN-SWAP` | `P-RETURN` / `CK-RETURN` | 父端以 ACK=00 连续驱动 `0x1a→0x1b→0x1a→0x1b`，读写使能取 00；两路返回按序号取不同非零值，路 0 高位和路 1 位 136 置 1，另在 `W` 单改返回。 | 每个 `E^+` 同时看到当前新命令和按沿前数组取得的旧路读字；路 1 高 11 位为零。`W` 中读字保持。完成四个换路沿和沿间对照。 |
| `SC-RETURN-BROADCAST` | `P-RETURN` / `CK-RETURN` | 分别建立路 0 和路 1 的沿前数组；对同一当前数组比较正常请求与高广播，并改变上一沿广播标记形成单路/双路资格。两路返回取互异值。 | 读字只由沿前数组决定，与当前广播来源、旧广播资格、ACK 和使能无关；同拍命令资格可不同。完成两旧路 × 活动来源 × 旧资格。 |
| `SC-RETURN-WAIT-EMPTY` | `P-RETURN` / `CK-COVER-WAIT`、`CK-RETURN` | ACK=00、已知段内旧路和非零旧读字。第一组给非活动域外请求并改变原选路返回；第二组先高广播采入域外数组且旧路给非零返回，下一沿给段内命中请求。 | 非活动沿保持旧字；广播采入域外当沿仍按旧路取非零值；下一活动沿因沿前数组域外写零。完成两组、两旧路和命令资格比较。 |
| `SC-RESET-CLEAR` | `P-RESET` / `CK-RESET` | 先建立非零命令、载荷、读字和高子 ACK；`clock=0` 时拉高 `reset`，在复位保持中分别给非活动沿和活动沿，并设未复位同输入对照。 | 断言后两路全部 18 个命令/载荷输出及 `mbist_ack` 异步为零，读字保持；复位中非活动沿保持读字，活动沿按已清零旧数组写零。完成断言前后及两类沿。 |
| `SC-RESET-RECOVER` | `P-RESET` / `CK-RESET` | 分别从复位中读字保持非零和已清零两种起点，在 `clock=0` 释放 `reset`；随后给非活动沿及两个跨路活动沿，子端提供异值返回并保持高 ACK。 | 释放无沿窗不采样；非活动沿处理独立请求并保持命令/读字；首活动沿呈现新命令且读字为空选零，次活动沿按首沿数组读回。完成两种起点和双向换路。 |

`SC-GAP-CTRL`、`SC-GAP-ACK`、`SC-GAP-RETURN`、`SC-GAP-RESET`、`SC-GAP-X` 和
`SC-GAP-EXEC` 为 `deferred`，其缺项与关闭条件见下文 OPEN。`SC-SCOPE-L2` 和
`SC-SCOPE-ARRAY` 为 `out-of-domain`，由上层或目标方承接。`deferred` 和
`out-of-domain` 都不计入本层完成，也不得替代 active 场景。

## 独立 expected 与代表性错误算法

每条 active 场景的 expected 由沿前输入快照、明确的输入事件账、固定数组区间表、位宽掩码
和相位规则独立计算，不读取 DUT 输出或内部寄存器。由于规则本身只由当前 RTL 和历史规格推断，
它仍属于 inferred characterization。地址以 13 位输入位图和两路投影分别比较，数组以完整
6 位身份比较；不能用截短后的输出反推输入身份。

| 对照 ID | 合法样本与前态 | 正确算法结果 | 代表性错误算法与可区分结果 |
| --- | --- | --- | --- |
| `ERR-ARRAY-TRUNC` | 非广播、请求 1、`array=0x31`，旧路为路 1 | 域外，命令保持旧路 1 | 先取低 5 位再译码会误认 `0x11`，错误更新为路 0 |
| `ERR-RETURN-NEW-ROUTE` | 沿前路 0，当前 `0x1b` 活动，两路返回异值 | 首沿读字取路 0 返回 | 用当前数组选路会立即取路 1 返回 |
| `ERR-ACK-QUALIFIED` | 路 1 单路资格，已采样请求 1，`ack0=1, ack1=0` | `mbist_ack=1` | 用资格门控子 ACK 或误用 AND 会得到 0 |
| `ERR-ACK-CURRENT-REQ` | 已采样请求 1，`W` 中把当前 `mbist_req` 拉低，子 ACK 仍高 | `req` 与 `mbist_ack` 保持高 | 直接使用当前请求会在无沿窗错误清零 |
| `ERR-PAYLOAD-WRITE-ONLY` | 活动、`readen=1, writeen=0`，四字段换异值 | 四个载荷字段全部更新 | 仅在写使能时采样会保留旧载荷 |
| `ERR-RESET-CLEAR-READ` | 已知非零读字，`clock=0` 时异步断言复位 | 命令域清零、读字保持 | 给读字加异步复位会在无沿窗错误清零 |
| `ERR-RESET-BLOCK-READ` | 复位高电平、旧数组为零、当前活动沿 | 读字按空选更新为零 | 误认为复位禁止所有上升沿更新会错误保留旧字 |
| `ERR-ROUTE1-WIDTH` | 广播资格，路 1 返回位 136 为 1、高位图案非零 | 位 136 保留、高 11 位为零 | 符号扩展、把路 0 高位并入或截断位 136 会产生不同位图 |

这些对照用于验证后续 checker 和模型对错误算法敏感。错误期望变体不能给真实 DUT 运行补信用，
真实 DUT 与 inferred expected 不符时必须保留原观察和失败边界，不能修改期望迎合实现。

### 参考模型合同、输入身份与自检样本

`ucagent-ut.yaml` 显式启用参考模型（`ut_reference_model: true`），`mock` 与
`ut_human_env_review` 均未启用。当前实现入口固定为：

- `ut_project/model.py:LeafModel`：唯一 expected 生成器，只接收完整输入映射和相位，不导入
  DUT、不读取 actual、不调用后端；模型自身不产生 DUT 功能或覆盖信用。
- `ut_project/checker.py:LeafChecker`：先确认 drive 身份、时钟相位、完整输入/输出端口集，
  再调用模型逐字段比较；只有比较成功才结清 occurrence 并按成功快照采样覆盖。

适用配置是 `public-9b0eeb0a5`、`DefaultConfig`、无 SV 参数、两态叶端接口。模型状态与输入
身份映射如下：

| 项目 | 模型合同 | 依据与边界 |
| --- | --- | --- |
| 父端输入身份 | 完整 6 位 `array` 先译码为路 0/1/空选，再向两路投影；13 位两地址、8 位掩码和 148 位写数据按输入事件整体记账。 | 单位均为 bit；产品编码许可、地址单位和裁剪合法性仍归 `OPEN-CTRL-01`。 |
| 状态账 | 命令 4 项（array、broadcast、write/read enable）、载荷 4 项（两地址、掩码、写数据）、已采样请求 1 项，共九项命令域状态；另存预测的本地读字。 | 读字在首个活动沿前没有已确立值，prediction 省略 `mbist_outdata`，checker 也不比较该字段；四态策略归 `OPEN-X-01`。 |
| 相位顺序 | `WINDOW(reset=1)` 清九项命令域而不清读字；`BEFORE_EDGE` 只读；`EDGE` 先按沿前数组和当前活动计算读字，再更新非复位的请求与活动命令/载荷。 | reset 相位约束、同沿及在途语义归 `OPEN-RESET-01`；当前 API 要求 reset 变化只发生在低相位窗口。 |
| 组合与资格 | `mbist_ack` 使用已采样请求与当前两路子 ACK 的实时或值；两路 `req/be/indata` 常显并按本路宽度投影，其余命令字段按已采资格门控。 | ACK 只是本地电平，不是接受、提交或完成，归 `OPEN-ACK-01`；读字返回有效窗与消费归 `OPEN-RETURN-01`。 |
| 比较自由度 | 只比较接口已定义的已知二态位图和当前 observation 的适用字段；未建立读字、未知态和产品级事务终态不作过严比较。 | 模型规则来自当前 RTL 与历史规格的 `inferred` 特征化，不是 `confirmed` 产品合同；六项 OPEN 保持不变。 |

以下固定样本供后续 `@pytest.mark.modelcheck` 自检使用。它们只使用 `LeafInputs` 和输入历史
手算，不运行或读取 DUT；当前阶段只准备样本，真实 DUT 功能信用仍须后续逐节点运行取得。

| 样本 | 合法输入与前态 | 模型 expected | 可区分错误规则 |
| --- | --- | --- | --- |
| `MV-FIRST` | 空闲后首活动沿：`array=0x1A, req=1, writeen=readen=1`，载荷 `(0x16A5, 0x0D3C, 0xA5, (1<<147)|(1<<136)|0x53)`，两路 ACK=0、返回异值。 | `E^-` 两路命令与 ACK 全零且无读字字段；`E^+` 路 0 完整装入并投影 `addr=0x2A5, addr_rd=0x13C, be=0xA5`，路 1 无资格但 `req=1`、`be=1`、`indata=(1<<136)|0x53`；`mbist_outdata=0, mbist_ack=0`。 | 用当前活动输入更新同沿读字、漏掉首沿零值、把无资格路常显载荷清零，分别产生不同字段集或位图。 |
| `MV-SWAP` | 从路 0 历史给 `array=0x1B, req=1, enables=00`；路 0/1 返回分别带 `0x12/0x82`。 | `E^+` 命令换到路 1 且四项载荷保持旧值；读字取沿前路 0 返回 `(1<<147)|0x12`，路 1 高位仍补零。 | `ERR-RETURN-NEW-ROUTE` 用当前 `0x1B` 选路会得到路 1 返回；在活动 00 时误采当前载荷也会改变结果。 |
| `MV-OUTSIDE` | 路 1 历史后给非广播 `array=0x31, req=1`。 | 活动判定为假，命令、载荷和读字保持路 1 历史，已采样请求更新为当前值，输出不得别名成 `0x11`。 | `ERR-ARRAY-TRUNC` 先截低 5 位会误把 `0x31` 当 `0x11` 并更新路 0。 |
| `MV-ACK-WINDOW` | 已采样请求 1 后，在 `W` 撤低当前 `mbist_req`，两路 ACK=`(0,1)`。 | `mbist_ack=1`、两路 `req` 仍为 1，寄存命令和读字不旁路。 | `ERR-ACK-CURRENT-REQ` 使用当前请求会清零；按资格门控或误用与值也会得到 0。 |
| `MV-RESET-WORD` | 非零命令、载荷、读字已建立后，在低相位 `W` 断言 reset。 | 两路全部命令/载荷字段和 `mbist_ack` 清零，读字保持非零。 | `ERR-RESET-CLEAR-READ` 给读字加异步清零会在无沿窗错误写零。 |
| `MV-RESET-EDGE` | 复位保持且沿前命令域已清零，当前给活动广播沿。 | 两路命令域继续为零，读字因沿前空选写成零。 | `ERR-RESET-BLOCK-READ` 误认为复位阻止所有上升沿更新会保留旧读字。 |

## 完成义务、覆盖与退出边界

1. 每个计划沿和窗口必须分别收齐 `E^-`、`E^+` 或 `W` 快照，并逐项比较适用字段；首个差异
   保留相位、字段、位号和实际/期望位图，后续正确样本不能覆盖首错。只有全部计划样本和字段
   均结清，该场景才可进入后续执行结论。
2. 保持义务和清零义务都必须实际比较。零值不能当作“未检查”；非零旧字、异值新旧载荷、两路
   不同返回和可辨旧资格是防止错误算法同答的必要条件。
3. 功能覆盖必须从实际监测且比较成功的快照采样；仅打场景标签、仅命中输入分箱或两路返回
   碰巧相同均不能计为比较信用。后续实现须按本规格场景和结果域建立覆盖组、点和交叉。
4. 覆盖门禁保持 `COVERAGE-POLICY.json` 不变：原生 line 99%、branch 99%、toggle 90%，
   正权重功能 group/point/cross 默认 100%，且最终原始行覆盖率必须严格大于 60%。不得降低
   目标、删除分箱、扩大豁免或用 DUT 自证。本阶段只定义义务，不声称覆盖已采集或达标。
5. 后续实现和测试应在现有 `env`、`transactions`、`model`、`checker`、`coverage`、`tests`
   职责中落位，并对场景、需求、检查点、结果域和 OPEN 做双向一致性检查。机械自检只证明
   账目一致，不证明 oracle 独立或硬件正确。

## OPEN、残余与历史失败边界

| OPEN | 关联场景与检查点 | 缺失依据、承接方、影响与关闭条件 |
| --- | --- | --- |
| `OPEN-CTRL-01` | `SC-GAP-CTRL`；`CK-SELECT`、`CK-PAYLOAD`、`CK-ACK`、`CK-RETURN` | 控制器及 L2 集成方需提供当前配置可达性、数组编码、请求/广播/读写许可、保持约束和裁剪合法性。缺此不能把叶端域外/广播探测升级为产品命令结论；取得本地合同和连接证据后重做合法与拒绝对照。 |
| `OPEN-ACK-01` | `SC-GAP-ACK`；`CK-ACK`、`CK-PAYLOAD`、`CK-COVER-WAIT` | Directory、DataStorage 和接口方需提供目标接受、阵列提交、ACK 归属、等待上限和广播完成规则。缺此只能证明本地电平；需以阵列选择、写使能或可区分读回见证单路、双路、等待及无资格路无副作用。 |
| `OPEN-RETURN-01` | `SC-GAP-RETURN`；`CK-RETURN`、`CK-COVER-WAIT`、`CK-ACK`、`CK-RESET` | 下游与控制器需提供返回有效窗、请求关联和实际消费条件。缺此不能证明换路、广播、低 ACK 或复位后返回被正确消费；需标签或等价消费见证。 |
| `OPEN-RESET-01` | `SC-GAP-RESET`；`CK-RESET`、`CK-ACK`、`CK-RETURN` | 平台和对端需提供复位断言/释放相位、同沿规则、在途命令取消或保留及旧返回隔离规则。缺此只能比较稳定叶端相位；需跨端记录撤销、隔离、恢复和首个有效消费。 |
| `OPEN-X-01` | `SC-GAP-X`；全部六个检查点 | 平台与接口方需定义 X/Z 允许域、传播/屏蔽、读字首次建立前初值及四态采样判据。当前只计划已知二态稳定样本，首次确定采样前的读字不比较；取得四态策略和见证后补独立 expected。 |
| `OPEN-EXEC-01` | `SC-GAP-EXEC`；全部六个检查点 | 后续阶段需在当前 RTL 上完成受管构建、冒烟、环境与模型自检、正反对照、定向及稳定全量运行、原生/功能覆盖审阅和适用属性证据。本阶段没有执行信用。 |

历史保留项包括：`previous_project` 的总体 `INCOMPLETE`、五条要求未确认、上述六项 OPEN、
API 节点无波形的历史边界，以及早期手工 expected 缺少显式 `array=0` 的验证设施 FAIL。
这些内容只作为反例和残余，不计入当前基线结果。当前没有任何 active 场景被宣称执行通过；
硬件验收仍要求真实执行、独立产品依据、消费者见证和覆盖门禁共同满足。

## 结构化验证合同

```yaml
kind: verification
dut: l2_slice0_pipeline
behavior_matrix:
- scenario: SC-SELECT-RANGE
  outcome: 无广播高请求下完整 6 位数组扫描、域外保持与相邻跨路
  status: planned
- scenario: SC-SELECT-HOLD
  outcome: 非活动上升沿和无沿窗口保持沿前命令资格，请求独立更新
  status: planned
- scenario: SC-SELECT-BROADCAST
  outcome: 低请求广播装入段内或域外数组并同时呈现两路资格
  status: planned
- scenario: SC-PAYLOAD-ENABLE
  outcome: 活动非零使能整组装载，活动 00 换路及非活动保留旧载荷
  status: planned
- scenario: SC-PAYLOAD-WIDTH
  outcome: 两路地址、掩码、数据裁剪边界及无资格路常显字段
  status: planned
- scenario: SC-ACK-QUAL
  outcome: 五种资格历史下两路请求扇出与四种实时子 ACK 组合
  status: planned
- scenario: SC-ACK-PHASE
  outcome: 请求撤销和恢复跨沿采样，子 ACK 沿间传播，低 ACK 不阻止活动沿
  status: planned
- scenario: SC-RETURN-SWAP
  outcome: 连续双向换路读取沿前旧路，路 1 高位补零且沿间保持
  status: planned
- scenario: SC-RETURN-BROADCAST
  outcome: 广播与命令资格不改变沿前数组对应的实际读字路由
  status: planned
- scenario: SC-RETURN-WAIT-EMPTY
  outcome: 低 ACK 下非活动保持、广播采入域外后下一活动沿空选写零
  status: planned
- scenario: SC-RESET-CLEAR
  outcome: 异步复位清九个命令载荷请求寄存器，读字无沿保持且复位中活动沿写零
  status: planned
- scenario: SC-RESET-RECOVER
  outcome: 低相位释放无采样，首活动沿空选并装命令，次活动沿按新历史读回
  status: planned
- scenario: SC-GAP-CTRL
  outcome: 生产可达的命令编码、时序、保持和裁剪许可
  status: gap
  reason: OPEN-CTRL-01 缺控制器及 L2 集成方的当前配置合同、生产可达证据和字段裁剪许可；取得启动时本地合同后补合法与拒绝对照。
- scenario: SC-GAP-ACK
  outcome: 目标接受或提交、ACK 归属、等待上限及广播完成
  status: gap
  reason: OPEN-ACK-01 缺 Directory、DataStorage 与接口方的接受、提交、归属和广播完成规则；需目标副作用或可区分读回见证。
- scenario: SC-GAP-RETURN
  outcome: 返回有效窗、请求关联与接收方实际消费
  status: gap
  reason: OPEN-RETURN-01 缺下游返回有效窗、请求关联和控制器消费合同；需标签或等价消费见证。
- scenario: SC-GAP-RESET
  outcome: 并发复位、在途取消或保留、旧返回隔离和首个有效消费
  status: gap
  reason: OPEN-RESET-01 缺平台断言释放相位、同沿规则及对端在途处置合同；需跨端复位和恢复见证。
- scenario: SC-GAP-X
  outcome: X/Z 输入、传播屏蔽和读字首次建立前初值
  status: gap
  reason: OPEN-X-01 缺平台与接口方四态策略及初始化规则；取得四态判据和见证后补独立 expected。
- scenario: SC-GAP-EXEC
  outcome: 当前基线的构建、运行、独立比较、覆盖和适用属性证据
  status: gap
  reason: OPEN-EXEC-01 尚未在当前 RTL 上执行受管构建、冒烟、定向、稳定全量和覆盖审阅；本阶段没有运行信用。
- scenario: SC-SCOPE-L2
  outcome: L2Cache 多切片分发、其他 Slice 和不同配置
  status: out-of-domain
  reason: L2 集成和相应 Slice 验证承接；本级只观察已到 Slice 0 的公开端口，生产可达许可仍归 OPEN-CTRL-01。
- scenario: SC-SCOPE-ARRAY
  outcome: Directory 与 DataStorage 内部阵列读写算法和数据保持
  status: out-of-domain
  reason: 目标方验证承接实际阵列读写与数据保持；本级只比较呈现字段，目标接受和无副作用仍归 OPEN-ACK-01。
scenarios:
- id: SC-SELECT-RANGE
  requirement: P-SELECT
  stimulus: 稳定释放后，父端在 mbist_all=0、mbist_req=1、读写使能非零、载荷可辨的条件下扫描 mbist_array 的全部 6 位编码 0x00..0x3f；每个域外样本先由上一活动沿预置路 0 或路 1 旧命令。另连续施加
    0x10→0x11、0x1a→0x1b、0x1b→0x1a、0x1f→0x20、0x22→0x23 及 0x11/0x31 对照。
  expected: 每个上升沿后，在 Directory 和 DataStorage 的稳定输出窗比较两路 array、all、writeen、readen、addr、addr_rd 与 req。段内路 0 只有路 0 有资格并呈现完整编号低
    5 位及地址低 10 位；段内路 1 只有路 1 有资格并保留 6 位数组及 13 位地址；域外非活动沿保持旧命令。两路 req 均等于本沿 mbist_req 样本。
  oracle: CK-SELECT。当前 RTL 与历史规格推导的 inferred characterization：使用完整 6 位区间表 0x11..0x1a 和 0x1b..0x22、沿前输入事件账、资格门控和位宽投影计算；不读取
    DUT 输出或内部状态作为答案。
  completion: 对 64 个编码及全部列出的边界序列分别收齐沿前 E^- 和沿后 E^+ 快照，比较两路所有命令、地址和请求字段；域外样本同时核对旧命令保持。全部样本逐项结清后才可记录该场景执行完成。
  status: active
- id: SC-SELECT-HOLD
  requirement: P-SELECT
  stimulus: 父端先分别建立路 0 单路、路 1 单路、段内广播双路和域外广播双路四类旧资格。固定 clock=0 时改变 mbist_array、mbist_all、读写使能和载荷取无沿快照；随后给域外高请求低广播或段内低请求低广播的非活动上升沿，使当前输入与旧资格相反。
  expected: 四类旧资格在无沿窗和随后的非活动沿后均保持两路 array、all、writeen、readen、addr、addr_rd 及旧载荷；独立请求在上升沿采样并驱动两路 req，但不改变命令资格。无资格路的门控字段仍为零，be
    与 indata 仍按本路宽度可见。
  oracle: CK-SELECT 与 CK-ACK。当前 RTL 与历史规格推导的 inferred characterization：由最近活动命令事件和当前沿活动条件决定保持，请求由每个非复位上升沿独立输入事件计算。
  completion: 对四类旧历史、两类非活动输入，分别比较无沿 W 和上升沿后 E^+ 的两路命令、地址、载荷与请求；每份历史都要同时验证保持和独立请求更新。
  status: active
- id: SC-SELECT-BROADCAST
  requirement: P-SELECT
  stimulus: 父端先建立可辨单路旧命令，再令 mbist_req=0、mbist_all=1，分别以段内路 0 数组、段内路 1 数组和非零域外数组施加活动上升沿。每组用同一当前数组、旧历史和 mbist_all=0 重建非活动对照。
  expected: 高广播沿后，两路 array、all、writeen、readen、addr、addr_rd 均有资格：路 0 array 取采样数组低 5 位，路 1 array 保留完整 6 位，两路 all 均为 1；两路 req
    仍为当前请求样本 0。低广播对照保持旧命令。域外高广播仅作叶端特征化，不宣称产品合法。
  oracle: CK-SELECT。当前 RTL 与历史规格推导的 inferred characterization：广播活动由当前 mbist_all 决定，资格由采样 allReg 决定，按两路投影和资格掩码计算；不把广播当成完成或目标接受。
  completion: 对三类数组分别完成高广播 E^+ 与低广播对照 E^+，逐项比较两路 array、all、writeen、readen、addr、addr_rd、req；无沿或后续保持由 SC-SELECT-HOLD 承接。
  status: active
- id: SC-PAYLOAD-ENABLE
  requirement: P-PAYLOAD
  stimulus: 父端先装入四个非零旧载荷，再分别以段内高请求、低请求高广播、域外高请求低广播、段内低请求低广播四类来源，交叉读写使能 (readen,writeen)=00/01/10/11。每格换用四个字段均不同的新载荷，子 ACK
    保持 00；另在固定 clock=0 的无沿窗单改四个载荷输入。
  expected: 活动且使能为 01、10 或 11 时，上升沿后两路地址、掩码和写数据均更新为完整新样本；活动且使能 00 时命令资格按本沿更新而四字段载荷保持旧值；非活动沿和无沿窗四字段均保持。沿间载荷变化不得组合旁路，低 ACK 不阻止活动沿采样。
  oracle: CK-PAYLOAD。当前 RTL 与历史规格推导的 inferred characterization：按最近一次活动且读写至少一项为 1 的输入事件维护载荷账，再按两路资格和位宽投影；四类来源与四种使能的组合是等价类代表，不声称全输入穷举。
  completion: 对全部来源与使能交叉格分别收齐 E^-、E^+，并对无沿窗取 W；比较两路两地址、掩码、写数据和关联资格。活动 00 还需验证换路后新资格路呈现旧载荷。
  status: active
- id: SC-PAYLOAD-WIDTH
  requirement: P-PAYLOAD
  stimulus: 父端以广播建立双路资格，给出写址 0x16a5、读址 0x0d3c、掩码 0xa5、写数据 (1<<147)|(1<<136)|0x53，并至少置一项读写使能。逐次只翻转地址位 9、10、12，掩码位 0、1、7，数据位
    136、137、147，另取各字段全零和全一；广播下比较数组 0x11 与 0x31，最后关闭广播形成两种单路资格。
  expected: 路 0 两地址各取低 10 位、be 保留 8 位、indata 保留 148 位；路 1 两地址保留 13 位、be 只取位 0、indata 取低 137 位。广播下两路 array 分别为采样数组低 5 位和完整
    6 位。单路资格时，无资格路的 array、all、writeen、readen、addr、addr_rd 为零，但 be 和 indata 仍按本路宽度常显。
  oracle: CK-PAYLOAD 联合 CK-SELECT。当前 RTL 与历史规格推导的 inferred characterization：以固定输入向量和位宽掩码逐位计算两路预期，地址按独立位图比较；保留位和裁剪位必须分别核对。
  completion: 对基准向量、每个单翻位、全零、全一、数组高位对照和两种单路资格分别取 E^+，逐位比较两路所有载荷与关联资格字段；发现首个差异保留位号和相位。
  status: active
- id: SC-ACK-QUAL
  requirement: P-ACK
  stimulus: 父端建立五种旧资格历史：路 0 单路、路 1 单路、段内广播双路、域外广播双路、复位后空资格。每份历史用非活动沿分别采样 mbist_req=0 和 mbist_req=1；保持 clock=0，在无沿窗依次驱动两路子
    ACK 00、01、11、10、00，并重复一次高电平稳定读数。
  expected: 两路 req 均等于最近非复位上升沿采样请求。采样请求为 0 时 mbist_ack 恒 0；采样请求为 1 时仅子 ACK 00 给 0，01、10、11 均给 1。未选路、无资格路或广播仅一路 ACK 仍参与或值，不按资格门控，也不要求
    ACK 保持单脉冲。
  oracle: CK-ACK。当前 RTL 与历史规格推导的 inferred characterization：用五种资格历史、请求事件账和固定真值表 mbist_ack = reqReg & (ack0 | ack1) 计算；ACK 只作为实时输入电平，不解释为目标提交。
  completion: 对 5×2×4 个资格、请求和子 ACK 组合逐格完成 E^+ 后 W 比较，并核对重复高电平和回到 00 的下降；每格比较两路 req 与 mbist_ack。
  status: active
- id: SC-ACK-PHASE
  requirement: P-ACK
  stimulus: 父端在保持同一单路命令历史且两路子 ACK 为 01 时，先于无沿窗把当前 mbist_req 从 1 拉低，再给非活动上升沿采样撤销；随后在无沿窗把当前 mbist_req 从 0 拉高，再给非活动上升沿采样恢复。另在子
    ACK=00 下连续给两份不同的段内活动命令和不同全组载荷。
  expected: 无沿窗撤销或恢复当前 mbist_req 时，两路 req 和 mbist_ack 仍按已采样请求保持，当前请求到下一上升沿才改变；子 ACK 在沿间变化时 mbist_ack 组合传播并在稳定窗即时变化。低 ACK=00
    不阻止后续活动沿更新命令资格和载荷。
  oracle: CK-ACK 联合 CK-SELECT、CK-PAYLOAD。当前 RTL 与历史规格推导的 inferred characterization：将沿采样请求账与实时 ACK 组合路径分离，并核对连续活动沿按当前输入独立更新。
  completion: 逐一比较两个无沿请求窗口、两个采样沿、沿间 ACK 切换窗和两个低 ACK 连续活动沿后的两路命令、载荷、req 与 mbist_ack；不得用固定等待或虚构背压替代。
  status: active
- id: SC-RETURN-SWAP
  requirement: P-RETURN
  stimulus: 稳定释放且子 ACK=00 时，父端先以活动沿建立路 0 旧数组历史。随后连续施加 0x1a→0x1b→0x1a→0x1b 四个活动沿，读写使能取 00；第 i 个比较沿令路 0 返回 (1<<147)|(0x10+i)，路
    1 返回 (1<<136)|(0x80+i)，两路低位和高位均不同。另在固定 clock=0 的无沿窗只改变两路返回。
  expected: 每个上升沿后，两路命令端口呈现当前新数组资格，而 mbist_outdata 取沿前旧数组对应的返回：首沿读路 0，次沿读路 1，再回到路 0 和路 1。路 1 返回高 11 位必须补零，位 136 保留；无沿窗返回变化不改变读字。ACK=00
    和读写使能 00 均不门控读字更新。
  oracle: CK-RETURN。当前 RTL 与历史规格推导的 inferred characterization：用沿前数组事件账、当前活动条件、固定序号返回和 148/137 位宽掩码计算；同一快照同时核对当前命令和旧路读字。
  completion: 对四个连续换路沿分别收齐 E^- 与 E^+，比较两路命令和 mbist_outdata 全部 148 位；另完成无沿返回变化窗的保持比较。每沿均须区分当前新路、旧路和延迟一拍结果。
  status: active
- id: SC-RETURN-BROADCAST
  requirement: P-RETURN
  stimulus: 父端分别建立沿前路 0 和路 1 数组历史。对同一沿前数组，比较正常请求高广播低与请求低广播高的活动沿，读写使能取 00、子 ACK=00；两路返回取互异非零图案。另保持同一沿前数组，只改变上一活动沿的广播标记以形成单路和双路旧资格，再施加相同当前活动输入。
  expected: 读字始终按沿前数组选择，只受当前活动条件决定是否更新；当前广播来源、旧广播资格、ACK 和读写使能均不改变读字路由。两种当前活动来源采到同一旧路返回，但沿后命令资格可不同；单路和双路旧资格下读字相同。
  oracle: CK-RETURN。当前 RTL 与历史规格推导的 inferred characterization：沿前 arrayReg 事件账与当前活动判定分离，广播只用于命令资格；返回图案使选中值、非选路值和按位合并值三者不同。
  completion: 对两种沿前数组、两种当前活动来源和两种旧广播资格分别收齐 E^- 与 E^+，逐位比较 mbist_outdata 及两路命令资格。
  status: active
- id: SC-RETURN-WAIT-EMPTY
  requirement: P-RETURN
  stimulus: 稳定释放且子 ACK=00 时，父端先建立路 0 或路 1 的段内旧数组历史和非零旧读字。第一组施加非广播域外高请求的非活动沿，并把原选路返回改成与旧字和零均不同的值。第二组先以高广播采入非零域外数组，同时旧路给出不同非零返回；下一沿再给段内命中请求。
  expected: 第一组非活动沿后 mbist_outdata 保持旧非零字，不取新返回或清零。第二组广播采入域外当沿仍按旧段内数组取非零返回；下一活动沿因沿前数组为域外而写零，即使子 ACK 仍为 00。沿后命令资格按对应活动输入更新。
  oracle: CK-COVER-WAIT 与 CK-RETURN。当前 RTL 与历史规格推导的 inferred characterization：以非零旧读字、沿前数组和当前活动条件计算保持或空选零，显式区分广播采入沿与下一空选活动沿。
  completion: 对两种旧路分别完成第一组非活动保持、第二组广播采入沿和下一活动空选沿，比较 mbist_outdata 全部 148 位及两路命令资格；保持和清零分别结清。
  status: active
- id: SC-RESET-CLEAR
  requirement: P-RESET
  stimulus: 父端与子端先建立非零命令、非零载荷、非零读字和至少一路高 ACK 的复位前历史。固定 clock=0 时拉高 reset 并保持，随后在复位高电平下先施加非活动上升沿，再施加活动上升沿；另设相同非零输入但未断言的对照。
  expected: reset 上升沿后在无沿稳定窗，两路全部 18 个 toNextPipeline_* 输出和 mbist_ack 均异步清零，已建立的非零 mbist_outdata 保持。复位高电平的非活动沿保持读字；复位高电平的活动沿仍按沿前已清零数组写零，命令域继续为零。未复位对照保持其正常命令和读字更新。
  oracle: CK-RESET。当前 RTL 与历史规格推导的 inferred characterization：九个命令载荷请求寄存器使用零常量，读字用独立沿前数组和当前活动事件账计算；复位与读字路径分开，不能以整体清零假设代替。
  completion: 逐项比较复位前、异步断言后 W、复位中非活动沿后、复位中活动沿后及未复位对照快照，覆盖两路全部 18 个命令载荷输出、mbist_ack 和 mbist_outdata；每个无沿窗与上升沿分别结清。
  status: active
- id: SC-RESET-RECOVER
  requirement: P-RESET
  stimulus: 父端先准备两种复位中起点：复位高电平只经历非活动沿而保留非零读字，或复位高电平经历活动沿使读字为零。固定 clock=0 释放 reset，随后施加一个非活动沿和两个跨路活动沿；两路返回给不同已知值，至少一路子 ACK
    保持高。
  expected: reset 下降沿的无沿窗不采样，命令域保持零，读字保持各自起点。释放后的非活动沿采样独立请求并保持命令和读字；首活动沿呈现新命令但读字按沿前零数组写零；次活动沿按首沿建立的新数组读取对应路返回，反向换路时同样成立。
  oracle: CK-RESET。当前 RTL 与历史规格推导的 inferred characterization：复位释放仅改变复位电平，之后由沿前输入事件账依次计算非活动沿、首活动沿和次活动沿的命令、请求、ACK 与读字。
  completion: 对两种读字起点和双向换路分别收齐释放 W、非活动 E^+、首活动 E^+、次活动 E^+；逐项比较两路命令、mbist_ack 和 mbist_outdata，区分首沿空选与次沿读回。
  status: active
- id: SC-GAP-CTRL
  requirement: P-SELECT
  stimulus: 取得当前配置独立合同后，从真实 L2Cache 命令生产者发出受许可的单路、广播、连续命令、域外拒绝及高地址/高位数组样本，并保留实际生产者前态。
  expected: 等待独立合同定义数组编码、请求与广播许可、保持约束、配置可达性以及数组和地址裁剪是否合法；当前 RTL 只能提供叶端特征化。
  oracle: 当前无独立控制器与 L2 集成合同，OPEN-CTRL-01 未关闭；当前 RTL 和历史规格不能作为 confirmed 来源。
  completion: 由控制器及 L2 集成方提供启动时可核验的本地合同、连接和配置激活证据后，重建合法与拒绝对照并逐项比较生产者、DUT 和目标字段；缺项保持 gap。
  status: deferred
  reason: OPEN-CTRL-01 缺当前配置的数组编码、许可、保持、可达性和裁剪合法性合同；影响 P-SELECT/P-PAYLOAD 的所有产品级结论。
- id: SC-GAP-ACK
  requirement: P-ACK
  stimulus: 取得目标协议后，以真实 Directory、DataStorage 和控制器接口施加受许可的单路、双路、延迟、拒绝、等待及广播命令，并保留目标前态。
  expected: 等待独立规则定义目标接受、阵列提交、ACK 归属、等待上限和广播完成；本级 ACK 电平正确不等于事务已完成。
  oracle: 当前无目标接受与提交合同，OPEN-ACK-01 未关闭；必须引入阵列选择、写使能或可区分读回等目标侧独立见证。
  completion: 由目标方和接口负责人提供本地协议后，联合观察目标接受、提交或无副作用与 mbist_ack、两路 req；逐项结清单路、双路、等待、广播和无资格路。
  status: deferred
  reason: OPEN-ACK-01 缺 Directory、DataStorage 及接口方的接受、提交、ACK 归属、等待和广播完成规则。
- id: SC-GAP-RETURN
  requirement: P-RETURN
  stimulus: 取得上下游合同后，在真实控制器和目标环境中构造带可关联身份或标签的换路、广播、低 ACK、等待及复位后返回，并保留实际消费者前态。
  expected: 等待独立规则定义返回有效窗、请求关联、旧返回隔离和实际消费；本层 mbist_outdata 位图正确不等于事务已被正确接收。
  oracle: 当前无返回有效窗和消费者合同，OPEN-RETURN-01 未关闭；需使用标签或等价消费见证，不能从 DUT 读字反推请求身份。
  completion: 由下游和控制器提供返回与消费规则后，联合观察目标返回、mbist_outdata 与真实消费者，结清换路、广播、低 ACK、等待和复位后首个有效消费。
  status: deferred
  reason: OPEN-RETURN-01 缺返回有效窗、请求关联、旧返回隔离和上游实际消费依据。
- id: SC-GAP-RESET
  requirement: P-RESET
  stimulus: 平台、控制器和两路目标确认合法复位断言与释放相位后，在存在已接受命令、在途请求和旧返回时施加并发复位，并记录跨端历史。
  expected: 等待独立规则定义复位同沿、在途命令取消或保留、旧请求撤销/重取及旧返回隔离；稳定叶端清零不足以裁定系统复位终态。
  oracle: 当前无平台及对端复位合同，OPEN-RESET-01 未关闭；需跨端接受、撤销、隔离和恢复见证。
  completion: 由平台与接口方提供复位规则后，联合比较旧命令、旧请求、旧返回、新事务和实际目标终态，结清同沿、在途取消/保留、旧返回隔离和恢复首个有效事务。
  status: deferred
  reason: OPEN-RESET-01 缺平台断言释放相位、同沿规则及在途取消或保留和旧返回隔离合同。
- id: SC-GAP-X
  requirement: P-RESET
  stimulus: 平台与接口方确认 X/Z 允许域、初始化配置和采样规则后，为各公开输入及读字首次建立前状态构造四态样本，并保留确定二态对照。
  expected: 等待独立规则定义 X/Z 传播、屏蔽、未初始化读字初值和四态采样判据；当前 active 场景只比较已知二态稳定窗。
  oracle: 当前无四态与初始化合同，OPEN-X-01 未关闭；当前 RTL 初始化分支和历史规格不能确认四态产品语义。
  completion: 由平台与接口方提供四态策略和见证后，对全部公开端口、复位、读字首次确定前及各采样相位补独立 expected 和比较；未取得前保持 gap。
  status: deferred
  reason: OPEN-X-01 缺 X/Z 允许域、传播屏蔽、读字初值和四态采样判据，影响全部检查点的合法值域。
- id: SC-GAP-EXEC
  requirement: P-RETURN
  stimulus: 后续阶段按本规格十二个 active 场景，在当前 RTL 的真实公开端口上执行受管构建、环境自检、定向样本、稳定全量和必要的属性或形式化检查。
  expected: 必须取得当前基线的真实构建、逐场景比较、完整义务、原生与功能覆盖、精确 nodeid 和残余审阅；本阶段没有执行信用，不预填通过或失败。
  oracle: 各 active 场景声明的 inferred characterization 与后续独立自检；所有结果必须绑定当前构建、RTL 哈希、选择、种子和同轮运行。
  completion: 完成真实构建和冒烟、正反自检、定向与稳定全量、逐场景比较、覆盖门禁及残余审查，保留真实 FAIL/ERROR/XFAIL/SKIP/UNCERTAIN 和未确认项；在此之前 OPEN-EXEC-01 保持。
  status: deferred
  reason: OPEN-EXEC-01 尚未执行当前基线的构建、仿真、独立比较、覆盖和审阅；当前规格细化不产生运行信用。
- id: SC-SCOPE-L2
  requirement: P-SELECT
  stimulus: 由 L2 集成环境在生产者侧触发目标切片命令，并观察真实层次中的多路分发和配置激活。
  expected: 按上层集成合同核对端到端分发、其他 Slice 和不同启用配置；不属于本 L2Slice 叶端证明范围。
  oracle: 需要 L2Cache 配置合同和真实层次采样；本级只比较已到达 Slice 0 的公开端口。
  completion: 由 L2 集成验证在各目标切片接口取证并结清多路分发、配置差异和生产可达性；本级不声明该项完成。
  status: out-of-domain
  reason: L2Cache 多路分发、其他 Slice 和配置差异由集成验证承接；本级切点只见已到 Slice 0 的一路命令。
- id: SC-SCOPE-ARRAY
  requirement: P-PAYLOAD
  stimulus: 由 Directory 与 DataStorage 的目标验证驱动真实阵列读写，并观察目标内部选通、写副作用和数据保持。
  expected: 按目标存储布局和操作合同判定阵列读写；本层只比较已呈现的命令、地址、掩码和写数据。
  oracle: 需要目标阵列规格、真实目标观测或独立读回；本层端口形状不能证明内部阵列操作。
  completion: 由目标方验证取得实际阵列接受、写使能、数据保持或可区分读回证据；本级目标接受和无副作用仍归 OPEN-ACK-01。
  status: out-of-domain
  reason: Directory 与 DataStorage 内部阵列读写算法和数据保持由目标验证承接；本级只证明呈现字段的特征化行为。
```
