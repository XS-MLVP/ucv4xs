

## 跨基线复用范围

本工程绑定 `public-9b0eeb0a5 / DefaultConfig`。以下正文保留 `public-292ba8ef6` 上 `task-000091` 的原始规格及结论。两个基线的 `MbistIntfL2.sv` 仅首行生成器版本注释不同，顶层与原生构建选项一致。复用仅覆盖该叶级 RTL，父级行为和产品合同仍需独立确认。

原任务全选 62 PASS，原始行覆盖率 3/5（60%），验证结论为 **INCOMPLETE**，保留 14 项未确认要求。该覆盖率来自旧任务。原件哈希、收据及用例映射见[来源清单](../../../manifest/mbist_intf_l2.json)。

# mbist_intf_l2 验证规格

## 对象、端点和证据

本阶段为 `public-292ba8ef6 / DefaultConfig` 的 `MbistIntfL2` 叶级切片制定二值结构场景。场景沿用已验收的四个 `P-*` 条款、四个行为组、11 条结构需求与检查点，三个外部 OPEN，以及跟踪执行证据的 `OPEN-EXEC-01`。逐行映射覆盖两份受理原件，每行的代表检查点与设计规格的完整关联表配合使用。下表中的文档行号为受理设计文档的物理行号。[设计规格与检查点](../design/mbist_intf_l2.md#检查点执行约定) · [来源逐行映射](../../../manifest/mbist_intf_l2.json) · [受理设计文档](../../../manifest/mbist_intf_l2.json) (L158) · [质量复核](../../../manifest/mbist_intf_l2.json) (L8)

| 条款与行为组 | 逻辑生产者、观察侧及叶级端口路径 | 需求 → 检查点 → 场景 | 原件范围 |
| --- | --- | --- | --- |
| `P-SELECT` / `G-SELECT` | MBIST 控制端提供阵列位串、全选电平和请求电平，L2 流水线接口观察 `mbist_array[6:0] → toPipeline_0_array[6:0]`、`mbist_all → toPipeline_0_all`、`mbist_req → toPipeline_0_req`。| `REQ-FWD-ARRAY → C-FWD-ARRAY → SC-SELECT-ARRAY`、`REQ-FWD-ALL → C-FWD-ALL → SC-SELECT-ALL`、`REQ-FWD-REQ → C-FWD-REQ → SC-SELECT-REQ` | 75–89、173、182、343–355，分别承接 `P-SELECT`、`FC/CK/COV/CASE-SELECT`。[RTL 27–29](../../../manifest/mbist_intf_l2.json) (L27) |
| `P-WRITE` / `G-WRITE` | MBIST 控制端提供写使能、原始掩码、写地址和写载荷，流水线接口观察 `mbist_writeen → toPipeline_0_writeen`、`mbist_be[63:0] → toPipeline_0_be[63:0]`、`mbist_addr[12:0] → toPipeline_0_addr[12:0]`、`mbist_indata[255:0] → toPipeline_0_indata[255:0]`。| `REQ-FWD-WRITEEN → C-FWD-WRITEEN → SC-WRITE-ENABLE`、`REQ-FWD-BE → C-FWD-BE → SC-WRITE-MASK`、`REQ-FWD-ADDR → C-FWD-ADDR → SC-WRITE-ADDR`、`REQ-FWD-INDATA → C-FWD-INDATA → SC-WRITE-DATA` | 91–105、174、183、357–369，分别承接 `P-WRITE`、`FC/CK/COV/CASE-WRITE`。[RTL 30–33](../../../manifest/mbist_intf_l2.json) (L30) |
| `P-READ` / `G-READ` | MBIST 控制端提供读使能和专用读地址，流水线接口观察 `mbist_readen → toPipeline_0_readen`、`mbist_addr_rd[12:0] → toPipeline_0_addr_rd[12:0]`。| `REQ-FWD-READEN → C-FWD-READEN → SC-READ-ENABLE`、`REQ-FWD-ADDR-RD → C-FWD-ADDR-RD → SC-READ-ADDR` | 107–121、175、184、371–383，分别承接 `P-READ`、`FC/CK/COV/CASE-READ`。[RTL 34–35](../../../manifest/mbist_intf_l2.json) (L34) |
| `P-RETURN` / `G-RETURN` | L2 流水线端提供确认电平和返回位串，MBIST 控制端观察 `toPipeline_0_ack → mbist_ack`、`toPipeline_0_outdata[255:0] → mbist_outdata[255:0]`。| `REQ-RET-ACK → C-RET-ACK → SC-RETURN-ACK`、`REQ-RET-OUTDATA → C-RET-OUTDATA → SC-RETURN-DATA` | 123–137、176、185、385–397，分别承接 `P-RETURN`、`FC/CK/COV/CASE-RETURN`。[RTL 36–37](../../../manifest/mbist_intf_l2.json) (L36) |

表中角色描述接口信号的流向。单元激励代驱九个 `mbist_*` 正向输入和两个 `toPipeline_0_*` 反向输入，分别在流水线侧和控制侧的叶级输出口观测。五个控制字段为一位保持电平，其余为表内宽度的无符号位串。两方向以组合求值完成且双侧输入仍稳定为采样条件。叶端无本地时钟、握手接受、单周期完成事件或在途事务。`req=0`、`ack=0` 和读写使能同高只用作叶端组合传播探针。阵列编码、全选优先级、地址单位、掩码粒度、并发许可、确认归属和消费者生效沿按外部开放项追踪。旧基线的完整层次路径提供定位线索，当前操作员旁证及待证义务见本规格的缺口章节。[本层端口事实](../design/mbist_intf_l2.md#可追踪需求) · [当前父级连线旁证](../design/mbist_intf_l2.md#当前父级连线旁证)

## 稳定窗口、预期与完成义务

1. 每个计划向量分配唯一窗口 ID，冻结九个控制侧输入与两个流水线侧输入的完整二值向量，并由同窗计划确定 11 个输出预期。首窗、前态窗和每个目标窗都写齐两侧输入，保持至组合求值完成且读完快照。每窗先调用一次原生 `RefreshComb`，随即完成同窗读回。求值与读回采用 2 秒设施预算，原生调用若阻塞，由 RunToffee 的运行超时终止进程。
2. 在同一稳定窗口内，组合求值完成后读取一次真实的 11 个输入和 11 个输出，求值未完成或无法取得完整同窗快照时报设施诊断。先逐一核对九个正向和两个反向输入读回与冻结计划一致，再按上表已核对的方向和位宽完成九个正向、两个反向的全宽精确相等比较。保持字段也比较，比较不依赖 `req`、`ack`、使能或数值是否变化。无符号位值不作掩蔽、截断或对齐转换。输出期望不读取 DUT 输出或内部状态。实际输入读回用于确认驱动和采样。
3. 对每个场景登记的 `N` 个窗口，结算 `N` 份唯一的 22 字段快照和 `11 × N` 个唯一的（窗口 ID，检查点 ID）比较。相邻窗口即使同值，仍各结算一次。记录缺失、重复、意外、跨窗或超出稳定预算的项，结束时逐键核销并确认没有悬挂义务。输入错值、字段缺失、越宽或快照错误先保留设施诊断。有效快照的输出差异须保留窗口、检查点、完整输入、预期、实际及差异位，供后续归因。未执行窗口和未结清比较按实际记录。

字段与位索引配对取自受理设计文档的四组条款、附录 A 和原始 RTL 第 27–37 行。文档、端口表、逐行映射和复核均来自同一 RTL，配对证据等级为 `inferred`。数值取自冻结输入，模型自检另用手写固定答案和错误规则对照核验投影。运行结果适用于已驱动、稳定观察并逐项比较的二值叶级结构。独立产品协议、父级事务和四态由下文三个外部缺口及其判据承接。[受理文档附录 A](../../../manifest/mbist_intf_l2.json) (L242) · [原始 RTL](../../../manifest/mbist_intf_l2.json) (L27) · [开放项](../design/mbist_intf_l2.md#开放项与关闭条件)

执行入口为根 fixture 提供的 `env.execute(vectors)`。调用方构造冻结的 `MbistLevels`，显式提供两侧全部 11 个逻辑字段。构造时，缺失字段和未知字段报 `TypeError`。负数、非整数和超出原始位宽的值报 `ValueError`，错误指出逻辑字段和宽度。字段没有默认值，构造和发射均按原值处理。环境先将输入迭代对象固化为批次，验证非空且每项均为 `MbistLevels`，再分配窗口 ID 和获取 Bundle claim。混入字典等未经事务构造校验的对象会报告其批内位置，前面的合法向量也暂不发射。[事务定义](../../../manifest/mbist_intf_l2.json) · [环境入口](../../../manifest/mbist_intf_l2.json) · [准入对照](../../../manifest/mbist_intf_l2.json)

根 fixture 建立已知初态。每窗发射由唯一 driver 写齐两侧 11 个电平，随后由环境调用一次 `RefreshComb`。monitor 紧接着读取输入回读和输出，形成一份不可变 `StableSnapshot`。输入回读匹配确认发射值已达叶端。叶级没有握手接受事件，`req` 和 `ack` 是同窗观测的两个电平，叶端也不产生可按请求身份配对的协议响应。API 的响应是稳定快照，成功返回按计划顺序排列的快照元组，表示每窗 11 个全宽检查和整批结束对账均已通过。只有同窗比较全部通过，覆盖组才接收该窗口。场景使用逻辑事务及其结果，端口读写和求值时机由环境管理。设施自检的覆盖样本只留在本地组实例中。[设施自检](../../../manifest/mbist_intf_l2.json)

## 基础 API 冒烟判据

真实 DUT 基础冒烟执行一笔完整的二值叶级事务。唯一计划窗口同时观察两个方向，以上述 fixture 初态作为起点。以下向量用异值地址和载荷区分等宽路径，在阵列、地址、掩码和载荷最高位设置哨兵，同时让请求与确认电平不同。

```python
from env import MbistLevels

vector = MbistLevels(
    array=0x45, all=0, req=1, writeen=1, be=(1 << 63) | 0x92,
    addr=0x1123, indata=(1 << 255) | 0x1234, readen=0, addr_rd=0x1405,
    ack=0, outdata=(1 << 255) | 0x21,
)
```

`tests/test_api.py::test_fixed_vector_a_first_stable_window` 标记 `api`，并关联上表 11 个叶级场景。本用例通过 `env.execute((vector,))` 取得恰好一份首个稳定快照，核对窗口 ID 和全部 11 个输入读回。全部 11 个输出逐键匹配下表的全宽固定答案 A，包括零电平、读使能低时的读地址和确认低时的返回数据。用例成功返回要求环境完成窗口义务对账，逐例原生清理由 fixture 负责。固定答案的字段配对来自受理文档及 RTL 的同源映射，证据等级为 `inferred`，适用范围为叶端已知二值。生产者编码、许可与历史、父级接受、响应归属、消费及存储效果、四态由 `OPEN-PROTOCOL-01`、`OPEN-PARENT-01` 和 `OPEN-X-01` 承接。[用例](../../../manifest/mbist_intf_l2.json) · [受理 RTL](../../../manifest/mbist_intf_l2.json) (L27) · [受理源集](../../../manifest/mbist_intf_l2.json) (L26)

成对设施对照使用合法事务作为正例，各负例只改变一项。未知字段、缺失字段和越界数值在构造边界被拒绝。错误对象位于合法向量之后的批次必须在 claim 前失败。观测端对照只翻转返回数据 bit 255，要求全宽比较在 `C-RET-OUTDATA` 处报差异，同时保留缺失窗口和未结算窗口的结束检查。功能冒烟使用原始 DUT 快照，设施注入结果单独保留。[事务准入对照](../../../manifest/mbist_intf_l2.json) · [已执行的观测与完成对照](../../../manifest/mbist_intf_l2.json)

## 模型判据审阅

`model.expected_outputs(levels)` 接受一个冻结的 `MbistLevels`，返回此窗口的 11 项逻辑预期。它只投影输入字段，使用逻辑键和值，无需物理端口、DUT 读数、绑定表、窗口计数或前态。固定样本的数值由测试指定，逐字段配对的来源见下表。适用域为 `public-292ba8ef6 / DefaultConfig` 受理单文件闭包的已知二值稳定窗口。配对均为 `inferred` 的叶级结构假设，受理资料无独立的当前版本协议规范。阵列、地址、掩码和载荷以位索引为单位，保留所有位及其原始位置。五个控制字段各为一位电平。地址单位、掩码对应的存储粒度、阵列编码及返回消费条件由外部合同定义。[模型](../../../manifest/mbist_intf_l2.json) · [逻辑输入](../../../manifest/mbist_intf_l2.json) · [设计检查点](../design/mbist_intf_l2.md#检查点执行约定)

表中的固定答案对应上节的冒烟向量 **A**。数值由测试手写为逻辑键到整值的常量字典，直接比对模型输出。它与模型的输入投影、`as_fields()`、物理端口绑定和仿真读数彼此独立。字段配对的依据仍为原件条款与 RTL，固定答案只核验该配对假设在代表性向量上的实现。

| 逻辑键 | 检查点 | 比较粒度 | 配对来源 | A 的固定答案 |
| --- | --- | --- | --- | --- |
| `array` | `C-FWD-ARRAY` | 阵列位串 [6:0] | [P-SELECT](../../../manifest/mbist_intf_l2.json) (L75) · [RTL 27](../../../manifest/mbist_intf_l2.json) (L27) | `0x45` |
| `all` | `C-FWD-ALL` | 全选电平 1 位 | [RTL 28](../../../manifest/mbist_intf_l2.json) (L28) | `0` |
| `req` | `C-FWD-REQ` | 请求电平 1 位 | [RTL 29](../../../manifest/mbist_intf_l2.json) (L29) | `1` |
| `writeen` | `C-FWD-WRITEEN` | 写使能电平 1 位 | [P-WRITE](../../../manifest/mbist_intf_l2.json) (L91) · [RTL 30](../../../manifest/mbist_intf_l2.json) (L30) | `1` |
| `be` | `C-FWD-BE` | 掩码位串 [63:0] | [RTL 31](../../../manifest/mbist_intf_l2.json) (L31) | `0x8000_0000_0000_0092` |
| `addr` | `C-FWD-ADDR` | 原始写地址位串 [12:0] | [RTL 32](../../../manifest/mbist_intf_l2.json) (L32) | `0x1123` |
| `indata` | `C-FWD-INDATA` | 写载荷位串 [255:0] | [RTL 33](../../../manifest/mbist_intf_l2.json) (L33) | `0x8000000000000000_0000000000000000_0000000000000000_0000000000001234` |
| `readen` | `C-FWD-READEN` | 读使能电平 1 位 | [P-READ](../../../manifest/mbist_intf_l2.json) (L107) · [RTL 34](../../../manifest/mbist_intf_l2.json) (L34) | `0` |
| `addr_rd` | `C-FWD-ADDR-RD` | 原始读地址位串 [12:0] | [RTL 35](../../../manifest/mbist_intf_l2.json) (L35) | `0x1405` |
| `ack` | `C-RET-ACK` | 确认电平 1 位 | [P-RETURN](../../../manifest/mbist_intf_l2.json) (L123) · [RTL 36](../../../manifest/mbist_intf_l2.json) (L36) | `0` |
| `outdata` | `C-RET-OUTDATA` | 返回载荷位串 [255:0] | [RTL 37](../../../manifest/mbist_intf_l2.json) (L37) | `0x8000000000000000_0000000000000000_0000000000000000_0000000000000021` |

`MbistAgent.execute` 在发射前把每个冻结向量与唯一的 `PlannedWindow.window_id` 绑定。全量发射后调用一次 `RefreshComb`，立即抓取同一窗口的不可变 22 字段快照，在下一窗口写入前完成检查。检查器按计划 ID 核对快照身份与 11 项输入读回，再把冻结计划交给模型，以 `Scoreboard.check` 逐检查点比较完整输出。在比较中，快照读数只作为实际值。两个内容相同的窗口也各有 11 项义务。`finish()` 核对全部计划快照和每项比较，无缺项才结算。叶端结构性质是同一输入在不同前态后收敛为同一输出，模型无需保存前态。仿真窗口 ID 只标识观测与比较，外部协议的请求身份、接受、响应、取消和复位恢复另有待证义务。[唯一事务入口](../../../manifest/mbist_intf_l2.json) · [快照](../../../manifest/mbist_intf_l2.json) · [比较与完成](../../../manifest/mbist_intf_l2.json)

协议、父级与四态的判据和关闭条件列在下文缺口表。`OPEN-EXEC-01` 跟踪当前构建、实际执行、比较及覆盖证据。

## 模型自检向量

以下固定样本和错误规则均基于上表的有限结构假设。零向量 **Z** 在 11 项中显式驱动零，固定答案为 11 项零。以 A 为基准，**F** 只将控制端 `addr` 改为 `0x1A56`，**R** 只将流水线端 `outdata` 改为 `0x42`。F、R 的固定答案在 A 的答案上各只改同名字段，其余十项逐键核对。保留既有设施、准入和历史样本。

| 好对照 | 单一错误规则 | 固定答案拒绝的差异 |
| --- | --- | --- |
| A 的互异地址、互异载荷和互补控制 | 每次独立交换一对 `addr/addr_rd`、`indata/outdata`、`all/req` 或 `req/ack` | 对应两键调换。地址原值为 `0x1123/0x1405`，两路载荷低位分别为 `0x1234/0x21`，两组控制原值分别为 `0/1` 和 `1/0` |
| A 的六个多位字段 | 每次只清除一条路径的最高位 | `array` 变 `0x05`，`be` 变 `0x92`，`addr` 变 `0x0123`，`addr_rd` 变 `0x0405`，`indata` 变 `0x1234`，`outdata` 变 `0x21`。每次分别核对原全宽答案 |
| A 的 `req=1`、`ack=0` 和非对称 `array=0x45` | 独立反相 `req` 或 `ack`，或倒序排列七个阵列位 | `req` 变 0，`ack` 变 1，位序倒转的 `array` 变 `0x51` |
| A 的 `readen=0`、`ack=0`，分别从 A 只降低 `req` 或 `writeen` | 按读使能清零读地址、按确认清零返回数据、按请求或写使能清零写载荷 | `addr_rd` 保持 `0x1405`，`outdata` 与 `indata` 仍保有各自的 bit 255 和低位。控制独变时其余十项保持 A |
| A → F → F → A 与 A → R → R → A | 独立忽略一侧变化，或把另一侧稳定字段随之改变。例如令 F 的 `addr` 仍为 `0x1123`，或把 R 的 `indata` 错写为 `0x42` | F 仅写地址变为 `0x1A56`，R 仅返回载荷变为 `0x42`。两次相同 F 或 R 各自有独立观测和比较义务 |
| Z → A、F → A 与 R → A 的 A 窗口 | 沿用前窗全零结果、旧写地址或旧返回载荷 | 三个 A 的 11 项结果都等于表中的固定答案，能区分残留的零、`0x1A56` 或 `0x42` |

模型自检同时标记 `selftest` 和 `modelcheck`，通过根 `reference_model` fixture 调用纯逻辑模型。自检用手写常量检查全部 11 个逻辑输出，再用同一判据确认每种错误规则恰在指定字段产生差异。模型无会话状态，输入冻结且每次求值返回独立的输出字典。自检无原生实例或覆盖采样。窗口身份、漏采、重复及真实观测比较由既有设施对照核验。[模型自检](../../../manifest/mbist_intf_l2.json) · [根 fixture](../../../manifest/mbist_intf_l2.json) · [既有设施对照](../../../manifest/mbist_intf_l2.json) · [设施定向运行回执](../../../manifest/mbist_intf_l2.json)

## 样本、控制交叉和历史

- 对每个 1 位字段检查 `0`、`1` 及两个翻转方向。对 7、13、64、256 位字段逐字段使用全零、全一、逐位单置一（每个向量从全零基准独立置一位，遍历最低至最高位）、两个非对称混合码型。全一是该字段宽度的最大无符号值。混合码型避免位反转后仍同值，且同宽的其他字段保持互异。全输入零和全输入一各取一个有效窗口，再以互异码型检查这些统一背景会掩盖的串线。
- 混合例中阵列用 `0x25`、`0x52`。写地址用 `0x0123`、`0x14C1`，读地址用 `0x1204`、`0x06E2`。掩码用 `0x96E21740B509C36A`、`0x35108D2F4AC7E9B6`。256 位写数据的 32 位基字取 `0x96E2174B` 或 `0x45A1C268`，返回数据的基字取 `0x531DC8A6` 或 `0x8B640FE3`。每个 32 位字由基字与 `j × 0x01020408` 按位异或形成，`j=0..7` 从最低到最高的 32 位字排列，以区分字槽和方向。逐位扫掠中，同宽的对端字段保持混合值，便于发现地址或数据交换。
- 控制交叉分两层。格内固定控制并独变目标字段，或固定非零载荷而逐一翻转控制。格间选异值载荷与控制同窗并变。低电平格使用非零或最高位置位的载荷，以区分原样传播与错误清零。每个控制格至少做代表性变化，逐位扫掠在有区分力的固定背景完成。
- 每个目标字段使用 `A → B → B → A`，此节 A 取第一套混合向量，B 只用第二套混合向量的同名字段替换。变化字段随当前输入，其他十个输出保持对应值，两个 B 各有窗口 ID 并各做完整比较。随后以双侧全零 H1 和双侧全一 H2 分别先行，再给同一目标向量 T（第一套混合码型，`req=1, all=0, writeen=0, readen=1, ack=0`）。两个 T 都须逐项等于冻结的 T，且完整输出彼此一致。前态窗口也各自全量驱动、观测与结算。这些顺序模拟叶级电平变化及稳定采样。
- 单置一向量逐一辨认各位去向，全零、全一及非对称码型暴露常值、截断和多位串线。列明的有限控制格全部安排样本。六个多位字段共 609 位，另有五个单比特字段，单窗已有 `2^614` 个可能向量，前态组合进一步扩大空间。定向样本优先选互异同宽字段、互补控制、最高位及同窗多位变化。现有随机阶段可用记录种子的全宽二值联合样本补充交互，逐窗沿用同一判据。高维联合值和任意长历史仍属未穷尽空间。

| 行为族 | 二值码型的结果域 | 控制交叉、同窗并行变化的结果域 | 单边改变、保持及前态收敛的结果域 |
| --- | --- | --- | --- |
| 选择与请求 | `planned`。阵列 7 位端值、逐位及混合码型原样传播，全选与请求各覆盖两档。`SC-SELECT-ARRAY`、`SC-SELECT-ALL`、`SC-SELECT-REQ` | `planned`。`req × all` 四格各改变阵列。格间让两控制与阵列同窗变化。三个输出各随对应输入。| `planned`。阵列、全选和请求分别独变，保持两个反向输出及其他前向输出匹配。从不同两侧前态收敛到 T。|
| 写路径 | `planned`。掩码 64 位、写地址 13 位、写数据 256 位执行端值、逐位及混合。写使能各覆盖两档。`SC-WRITE-ENABLE`、`SC-WRITE-MASK`、`SC-WRITE-ADDR`、`SC-WRITE-DATA` | `planned`。`req × writeen` 四格各独立改变掩码、写地址和写数据，再同窗改变三个写载荷并并行改变读地址和返回数据。写输出无请求或使能门控。| `planned`。写使能、掩码、写地址和写数据分别独变，读地址与返回数据保持互异。从不同两侧前态收敛到 T。|
| 读路径 | `planned`。读地址 13 位执行端值、逐位及混合。读使能各覆盖两档。`SC-READ-ENABLE`、`SC-READ-ADDR` | `planned`。在 `req=0/1` 各遍历 `readen × writeen` 四格。每格固定写地址并改变读地址。另取控制与两个互异地址同窗变化的样本。两地址输出对应各自输入，同高格也比较。| `planned`。读使能、读地址分别独变，写路径及反向路径匹配其保持值。从不同两侧前态收敛到 T。|
| 确认与返回数据 | `planned`。确认各覆盖两档，256 位返回数据执行端值、逐位及混合，与写载荷有不同位形。`SC-RETURN-ACK`、`SC-RETURN-DATA` | `planned`。`req × ack` 四格各独变返回数据，再同窗改变写载荷和返回数据。另比较读写使能独变、同变及同高时的双侧输出，涵盖反向字段保持与双向数据并变。确认与返回数据分别传播。| `planned`。固定数据翻转确认，在确认低和高分别独变返回数据。只动流水线侧仍比较九个正向字段。只动控制侧仍比较两个反向字段。从不同两侧前态收敛到 T。|

每个 active 场景的主目标由唯一需求 ID 决定，共用全字段比较与稳定历史。结果域为当前向量即时传播、保持字段一致，以及从不同前态到同一目标的收敛。额外的本地背压、取消、重放、故障响应及复位终态为 `na`，依据为叶级端口和状态边界。相应的外部合法拒绝、请求应答、实际存储结果和恢复归协议及父级 `gap`。生产者编码、未见的协议结果和父级历史待取得适用合同及观察后分类。

## 区分性与检查器对照

| 好对照 | 同一输入下的坏对照 | 应捕获的观察 |
| --- | --- | --- |
| `req=0, all=1, mbist_array=0x40` 且保持至稳定 | 请求低清零、全选覆盖阵列、截去 `array[6]`。另用 `req≠all` 的四格中两格检交换 | `toPipeline_0_array` 应为 `0x40`，能区分清零或全一覆盖。`req` 与 `all` 各逐字段匹配 |
| `req=0, writeen=0`，掩码 bit 63、写地址 bit 12、写数据 bit 255 同窗置一 | 低请求或低写使能门控。分别注入三字段的单个最高位清零 | 对应字段保有其最高位，错误快照在相应检查点报差异。混合及逐位样本再区分位序错误 |
| `req=1, readen=1, writeen=1`，写地址 `0x0123`、读地址 `0x1204` | 读写地址互换，写优先时清零读使能或读地址 | 两个地址各自全 13 位匹配，读使能应为 1，读地址应为 `0x1204` |
| 写使能与读使能取 `(0,1)`、`(1,0)`，另取两者同高且请求为低 | 读写使能错接，或请求低时把一个使能清零 | 相反电平格的两个输出分别等于各自输入，低请求同高格的两个输出仍都是 1。两种写控制和读控制场景均逐窗核对载荷和反向输出 |
| `req=0, ack=0` 时保持非零返回数据，写载荷取不同混合值。另取 `req=0, ack=1` 与 `req=1, ack=0` | 根据请求或确认清零返回数据，写数据与返回数据互换，以请求值代替确认 | `mbist_outdata` 复制反向输入，完整 256 位匹配非零预期，`toPipeline_0_indata` 复制正向输入，`mbist_ack` 复制流水线侧确认 |
| `H1 → T` 与 `H2 → T` 的两个 T，以及带重复值的两个独立 B 窗 | 滞后一窗、保留旧字段、同值跳采。分别注入缺失、重复、意外或跨窗记录 | T 的 `req` 为 1，能区别零前态残留；`ack` 为 0，能区别全一前态残留。各 T 的 11 项还须都等于冻结预期。两个 B 有不同的窗口 ID ，合计 22 个比较键 |

表中列的是场景判据及拟用的区分性对照。模型自检中的错误答案和设施自检中的错误快照用于检查判据与记账路径，实际拒绝范围由对应自检记录定位。原生场景比较未注入错误的稳定快照。叶级结构结论的适用域以实际输入、取样和完成记录为准。

## 机器可读场景与结果域

```yaml
kind: verification
dut: mbist_intf_l2
behavior_matrix:
  - scenario: SC-SELECT-ARRAY
    outcome: "阵列端值、逐位和混合传播，以及 req × all 四格的阵列随动"
    status: planned
  - scenario: SC-SELECT-ALL
    outcome: "全选的双向翻转及全选与请求独立"
    status: planned
  - scenario: SC-SELECT-REQ
    outcome: "请求的双向翻转、保持及与全选和确认解耦"
    status: planned
  - scenario: SC-WRITE-ENABLE
    outcome: "写使能的双向翻转以及与请求和读使能独立"
    status: planned
  - scenario: SC-WRITE-MASK
    outcome: "全 64 位掩码的端值、逐位、混合及低请求或低使能下传播"
    status: planned
  - scenario: SC-WRITE-ADDR
    outcome: "写地址全 13 位随动并与同宽读地址独立"
    status: planned
  - scenario: SC-WRITE-DATA
    outcome: "全 256 位写载荷的端值、逐位、混合及与返回数据独立"
    status: planned
  - scenario: SC-READ-ENABLE
    outcome: "读使能的双向翻转及与写使能独立"
    status: planned
  - scenario: SC-READ-ADDR
    outcome: "读地址全 13 位随动及双使能同高的叶端探针"
    status: planned
  - scenario: SC-RETURN-ACK
    outcome: "确认双向翻转、保持及与请求独立"
    status: planned
  - scenario: SC-RETURN-DATA
    outcome: "全 256 位返回数据的端值、逐位、混合及四格无门控传播"
    status: planned
  - scenario: SC-OPEN-PROTOCOL
    outcome: "合法编码、许可、请求与应答协议"
    status: gap
    reason: "缺独立协议和合法生产者历史。位宽内叶级探针不足以证明生产合法性或应答语义。MBIST 接口负责人提供版本匹配的本地合同并按输入流程重启后，按实际收发窗口核对独立答案及正反对照。"
  - scenario: SC-OPEN-PARENT
    outcome: "当前父级连线、实际接收和存储结果及恢复"
    status: gap
    reason: "已有设计规格登记的操作员静态旁证，工作区缺可核验的父级原件和完整生产者、消费者路径。L2 集成负责人须按当前合同复核端接与配置适用性，并提交应可达路径的接受、响应归属、消费、存储副作用和恢复证据。"
  - scenario: SC-OPEN-X
    outcome: "启动和运行四态传播与采样"
    status: gap
    reason: "现有场景只定义已知二值。缺允许出现 X/Z 的合同及支持四态的观测证据。接口负责人给出四态规则，验证方提供保留 X/Z 的执行、同窗逐位比较和完成对账。"
scenarios:
  - id: SC-SELECT-ARRAY
    requirement: REQ-FWD-ARRAY
    stimulus: "MBIST 控制端在 mbist_array[6:0] 施加全零、全一、7 位逐位单置一和混合码型。在 mbist_req × mbist_all 四个固定背景内改变阵列并做同窗并变和独变历史。"
    expected: "流水线侧 toPipeline_0_array 全 7 位等于冻结的 mbist_array，各控制保持自身数值，所有通路随对应输入传播。"
    oracle: "值取自冻结驱动输入，字段配对见 C-FWD-ARRAY。inputs/rtl/MbistIntfL2.sv#L27 是同源结构映射依据。等级为 inferred，适用域为二值叶级结构。"
    completion: "每个登记窗口在两侧完整二值输入稳定、组合求值完成后采一份快照。核对九个控制侧和两个流水线侧输入读回，再完成九个正向和两个反向的全宽比较。以窗口和检查点逐键对账，含前态与重复同值窗口。"
    status: active
  - id: SC-SELECT-ALL
    requirement: REQ-FWD-ALL
    stimulus: "MBIST 控制端在 mbist_all 送 0 和 1，固定非零 mbist_array 逐向翻转全选。两个 mbist_req 背景各做一次双向翻转，再跨格并变阵列和控制。"
    expected: "流水线侧 toPipeline_0_all 跟随 mbist_all，切换全选时不覆盖阵列值，也不改变请求的对应传播。"
    oracle: "值取自冻结驱动输入，字段配对见 C-FWD-ALL。inputs/rtl/MbistIntfL2.sv#L28 是同源结构映射依据。等级为 inferred，适用域为二值叶级结构。"
    completion: "每个登记窗口在两侧完整二值输入稳定、组合求值完成后采一份快照。核对九个控制侧和两个流水线侧输入读回，再完成九个正向和两个反向的全宽比较。以窗口和检查点逐键对账，含前态与重复同值窗口。"
    status: active
  - id: SC-SELECT-REQ
    requirement: REQ-FWD-REQ
    stimulus: "MBIST 控制端在 mbist_req 送 0 和 1，独变时固定 mbist_all、非零正向负载和流水线侧确认与返回。覆盖 req 与 all 和 req 与输入 ack 的相反电平。"
    expected: "流水线侧 toPipeline_0_req 跟随 mbist_req，正向载荷和两个反向输出仍符合各自输入。"
    oracle: "值取自冻结驱动输入，字段配对见 C-FWD-REQ。inputs/rtl/MbistIntfL2.sv#L29 是同源结构映射依据。等级为 inferred，适用域为二值叶级结构。"
    completion: "每个登记窗口在两侧完整二值输入稳定、组合求值完成后采一份快照。核对九个控制侧和两个流水线侧输入读回，再完成九个正向和两个反向的全宽比较。以窗口和检查点逐键对账，含前态与重复同值窗口。"
    status: active
  - id: SC-WRITE-ENABLE
    requirement: REQ-FWD-WRITEEN
    stimulus: "MBIST 控制端在 mbist_writeen 送 0 和 1，在两个 mbist_req 背景独变，使三个写字段保持非零。再在两个 req 档下各遍历四个读写使能组合，再使用控制和载荷同窗变化的异值样本。"
    expected: "流水线侧 toPipeline_0_writeen 等于对应输入，独变时写载荷和读通路保持对应值，并变时各通路随自身输入。"
    oracle: "值取自冻结驱动输入，字段配对见 C-FWD-WRITEEN。inputs/rtl/MbistIntfL2.sv#L30 是同源结构映射依据。等级为 inferred，适用域为二值叶级结构。"
    completion: "每个登记窗口在两侧完整二值输入稳定、组合求值完成后采一份快照。核对九个控制侧和两个流水线侧输入读回，再完成九个正向和两个反向的全宽比较。以窗口和检查点逐键对账，含前态与重复同值窗口。"
    status: active
  - id: SC-WRITE-MASK
    requirement: REQ-FWD-BE
    stimulus: "MBIST 控制端在 mbist_be[63:0] 送全零、全一、64 位逐位单置一和混合值，在 req × writeen 四格各独变掩码，再并行改变写地址与数据。"
    expected: "流水线侧 toPipeline_0_be 的 64 位原样传播，包括 bit 63。掩码变化不改变其他保持字段，也不遮盖写数据。"
    oracle: "值取自冻结驱动输入，字段配对见 C-FWD-BE。inputs/rtl/MbistIntfL2.sv#L31 是同源结构映射依据。等级为 inferred，适用域为二值叶级结构。"
    completion: "每个登记窗口在两侧完整二值输入稳定、组合求值完成后采一份快照。核对九个控制侧和两个流水线侧输入读回，再完成九个正向和两个反向的全宽比较。以窗口和检查点逐键对账，含前态与重复同值窗口。"
    status: active
  - id: SC-WRITE-ADDR
    requirement: REQ-FWD-ADDR
    stimulus: "MBIST 控制端在 mbist_addr[12:0] 送全零、全一、13 位逐位单置一和混合值。遍历 req × writeen 四格各独变写地址，再与不同的读地址及写载荷同窗变化。"
    expected: "流水线侧 toPipeline_0_addr 按写地址全 13 位变化，独变时读地址保持，两个地址并变时分别对应自身输入。"
    oracle: "值取自冻结驱动输入，字段配对见 C-FWD-ADDR。inputs/rtl/MbistIntfL2.sv#L32 是同源结构映射依据。等级为 inferred，适用域为二值叶级结构。"
    completion: "每个登记窗口在两侧完整二值输入稳定、组合求值完成后采一份快照。核对九个控制侧和两个流水线侧输入读回，再完成九个正向和两个反向的全宽比较。以窗口和检查点逐键对账，含前态与重复同值窗口。"
    status: active
  - id: SC-WRITE-DATA
    requirement: REQ-FWD-INDATA
    stimulus: "MBIST 控制端在 mbist_indata[255:0] 送全零、全一、256 位逐位单置一和混合值。req × writeen 四格各独变写数据，并与掩码、写地址、不同位形的流水线返回数据同窗变更。"
    expected: "流水线侧 toPipeline_0_indata 全 256 位等于写输入，既无控制门控或按 be 遮盖，也与 mbist_outdata 保持独立。"
    oracle: "值取自冻结驱动输入，字段配对见 C-FWD-INDATA。inputs/rtl/MbistIntfL2.sv#L33 是同源结构映射依据。等级为 inferred，适用域为二值叶级结构。"
    completion: "每个登记窗口在两侧完整二值输入稳定、组合求值完成后采一份快照。核对九个控制侧和两个流水线侧输入读回，再完成九个正向和两个反向的全宽比较。以窗口和检查点逐键对账，含前态与重复同值窗口。"
    status: active
  - id: SC-READ-ENABLE
    requirement: REQ-FWD-READEN
    stimulus: "MBIST 控制端在两个 mbist_req 背景分别遍历 mbist_readen × mbist_writeen 四格。先固定非零读地址并单独翻转读使能，再在控制变化时更新读写载荷。"
    expected: "流水线侧 toPipeline_0_readen 等于对应输入。读写使能同高时两个输出仍均为高，两地址与其他通路各自匹配。"
    oracle: "值取自冻结驱动输入，字段配对见 C-FWD-READEN。inputs/rtl/MbistIntfL2.sv#L34 是同源结构映射依据。等级为 inferred，适用域为二值叶级结构。"
    completion: "每个登记窗口在两侧完整二值输入稳定、组合求值完成后采一份快照。核对九个控制侧和两个流水线侧输入读回，再完成九个正向和两个反向的全宽比较。以窗口和检查点逐键对账，含前态与重复同值窗口。"
    status: active
  - id: SC-READ-ADDR
    requirement: REQ-FWD-ADDR-RD
    stimulus: "MBIST 控制端在 mbist_addr_rd[12:0] 送全零、全一、13 位逐位单置一和混合值。在 req 两档分别遍历 readen × writeen 四格，各格保持写地址并独变读地址。另取双使能同高的异值地址和读写地址同窗变化的样本。"
    expected: "流水线侧 toPipeline_0_addr_rd 全宽跟随专用读地址，包括读使能低及双使能高，写地址始终匹配写输入。"
    oracle: "值取自冻结驱动输入，字段配对见 C-FWD-ADDR-RD。inputs/rtl/MbistIntfL2.sv#L35 是同源结构映射依据。等级为 inferred，适用域为二值叶级结构。"
    completion: "每个登记窗口在两侧完整二值输入稳定、组合求值完成后采一份快照。核对九个控制侧和两个流水线侧输入读回，再完成九个正向和两个反向的全宽比较。以窗口和检查点逐键对账，含前态与重复同值窗口。"
    status: active
  - id: SC-RETURN-ACK
    requirement: REQ-RET-ACK
    stimulus: "流水线端在 toPipeline_0_ack 送 0 和 1，在两个 mbist_req 背景固定非零 toPipeline_0_outdata 独变确认。另在确认保持时切换请求及读写使能。"
    expected: "MBIST 控制端侧 mbist_ack 等于流水线端确认输入，mbist_outdata 仍等于反向数据输入。确认保持的每个登记窗口仍有一次比较。"
    oracle: "值取自冻结驱动输入，字段配对见 C-RET-ACK。inputs/rtl/MbistIntfL2.sv#L36 是同源结构映射依据。等级为 inferred，适用域为二值叶级结构。"
    completion: "每个登记窗口在两侧完整二值输入稳定、组合求值完成后采一份快照。核对九个控制侧和两个流水线侧输入读回，再完成九个正向和两个反向的全宽比较。以窗口和检查点逐键对账，含前态与重复同值窗口。"
    status: active
  - id: SC-RETURN-DATA
    requirement: REQ-RET-OUTDATA
    stimulus: "流水线端在 toPipeline_0_outdata[255:0] 送全零、全一、256 位逐位单置一和混合值。req × ack 四格各独变数据，再在读写使能变化时检查返回保持和双向数据并变。"
    expected: "MBIST 控制端侧 mbist_outdata 全 256 位等于流水线侧数据，即使确认低或请求低也按位传播，写数据和确认分别匹配自身输入。"
    oracle: "值取自冻结驱动输入，字段配对见 C-RET-OUTDATA。inputs/rtl/MbistIntfL2.sv#L37 是同源结构映射依据。等级为 inferred，适用域为二值叶级结构。"
    completion: "每个登记窗口在两侧完整二值输入稳定、组合求值完成后采一份快照。核对九个控制侧和两个流水线侧输入读回，再完成九个正向和两个反向的全宽比较。以窗口和检查点逐键对账，含前态与重复同值窗口。"
    status: active
  - id: SC-OPEN-PROTOCOL
    requirement: OPEN-PROTOCOL-01
    stimulus: "待合同定义后，真实 MBIST 控制端和流水线按合法配置、编码、事件及并发条件提供成对片段。"
    expected: "待独立合同定义阵列和全选、地址单位和位宽、掩码粒度、权限与并发、非法场景、请求保持、应答归属和时限。"
    oracle: "C-OPEN-PROTOCOL-01。缺当前版本独立 producer/consumer 合同。inputs/rtl2spec/MbistIntfL2_design_document_zh.md#L227 记录合同缺口。"
    completion: "MBIST 接口负责人提供版本匹配的本地合同并按输入流程重启后，按实际收发窗口核对独立答案及正反对照。"
    status: deferred
    reason: "缺独立协议和合法生产者历史。位宽内叶级探针不足以证明生产合法性或应答语义。MBIST 接口负责人提供版本匹配的本地合同并按输入流程重启后，按实际收发窗口核对独立答案及正反对照。"
  - id: SC-OPEN-PARENT
    requirement: OPEN-PARENT-01
    stimulus: "先依据合同、可核验的当前父级实例和完整连线识别应可达的配置。由真实控制端发起合法读写，并按合同构造适用的复位或取消后恢复历史。"
    expected: "按独立合同判定配置应禁用或应可达。对可达配置，以请求身份核对实际接受、存储生效、同身份返回、消费及恢复。"
    oracle: "C-OPEN-PARENT-01，来源 inputs/rtl2spec/MbistIntfL2_design_document_zh.md#L228。设计规格的当前父级连线旁证提供静态线索，独立合同和父级原件待取得。"
    completion: "L2 集成负责人提交可校验 SHA-256 的父级原件、完整当前 elaboration 及生产者和消费者路径。用合同和连线核实应禁用配置，对应可达配置以真实事件和请求身份结清接受、存储、响应、消费和恢复。"
    status: deferred
    reason: "已有设计规格登记的操作员静态旁证，工作区缺可核验的父级原件和完整生产者、消费者路径。L2 集成负责人须按当前合同复核端接与配置适用性，并提交应可达路径的接受、响应归属、消费、存储副作用和恢复证据。"
  - id: SC-OPEN-X
    requirement: OPEN-X-01
    stimulus: "四态合同确认后在其允许的启动或运行窗口对指定叶端端口施加 X/Z 并驱动其余输入。"
    expected: "按四态合同核对约定位值及采样，区分 X、Z、0、1。"
    oracle: "C-OPEN-X-01。缺独立四态合同。inputs/rtl2spec/MbistIntfL2_design_document_zh.md#L229 标记原件缺口。"
    completion: "接口负责人给出四态规则，验证方提供保留 X/Z 的执行、同窗逐位比较和完成对账。"
    status: deferred
    reason: "现有场景只定义已知二值。缺允许出现 X/Z 的合同及支持四态的观测证据。接口负责人给出四态规则，验证方提供保留 X/Z 的执行、同窗逐位比较和完成对账。"
```

## 逐场景 pytest 入口

2026-12-08 UTC 阶段 12 的签名定向运行只执行 `tests/test_api.py::test_fixed_vector_a_first_stable_window`，以登记的 seed 1 和 `api` 标记得到 1 PASS、0 FAIL、0 ERROR。它在固定 A 的一个稳定窗口完成全部字段比较并结算，场景标记将该窗口关联到下面 11 项。这一历史冒烟回执只覆盖固定 A 的一个窗口。回执绑定的规格原件可按 SHA-256 `2eb4e8bff4039c3e965a31c3edfa5f74659255876c2957cdbd2bd8698df7a5b0` 复核。[签名回执](../../../manifest/mbist_intf_l2.json) · [逐例结果](../../../manifest/mbist_intf_l2.json) · [当轮规格原件](../../../manifest/mbist_intf_l2.json)

这 11 个 active 场景各有一个专用原生用例。各用例通过根 fixture 的 `env.execute` 提交完整、冻结的二值 `MbistLevels`。激励为位宽合法的叶端电平，生产者编码、许可和历史由协议与父级开放项追踪。预期数值取自冻结的驱动向量，字段对应沿用上文的 `inferred` 结构映射。环境在每个稳定窗口核对 11 项输入读回和 11 项全宽输出，并在返回前结清全部已分配窗口。用例再检查返回的 ID 与计划逐一对应，检查全零和全一前态后两个 T 的完整输出各自都等于冻结的 T，且两个输出相同。两个 B 各自结算。定向结果通过签名运行按精确节点关联。[用例源码](../../../manifest/mbist_intf_l2.json) · [逻辑事务 API](../../../manifest/mbist_intf_l2.json) · [逐窗检查器](../../../manifest/mbist_intf_l2.json)

| 场景 | 需求与主检查点 | `tests/test_leaf_scenarios.py` 中的测试函数 | 计划稳定窗口 |
| --- | --- | --- | ---: |
| `SC-SELECT-ARRAY` | `REQ-FWD-ARRAY` → `C-FWD-ARRAY` | [test_select_array_bit_patterns_and_control_cross](../../../manifest/mbist_intf_l2.json) (L106) | 35 |
| `SC-SELECT-ALL` | `REQ-FWD-ALL` → `C-FWD-ALL` | [test_select_all_transitions_with_array_and_request](../../../manifest/mbist_intf_l2.json) (L121) | 18 |
| `SC-SELECT-REQ` | `REQ-FWD-REQ` → `C-FWD-REQ` | [test_select_request_transitions_with_independent_return](../../../manifest/mbist_intf_l2.json) (L135) | 24 |
| `SC-WRITE-ENABLE` | `REQ-FWD-WRITEEN` → `C-FWD-WRITEEN` | [test_write_enable_transitions_in_read_write_control_cross](../../../manifest/mbist_intf_l2.json) (L150) | 26 |
| `SC-WRITE-MASK` | `REQ-FWD-BE` → `C-FWD-BE` | [test_write_mask_all_bits_across_request_and_enable](../../../manifest/mbist_intf_l2.json) (L165) | 91 |
| `SC-WRITE-ADDR` | `REQ-FWD-ADDR` → `C-FWD-ADDR` | [test_write_address_all_bits_with_distinct_read_address](../../../manifest/mbist_intf_l2.json) (L178) | 40 |
| `SC-WRITE-DATA` | `REQ-FWD-INDATA` → `C-FWD-INDATA` | [test_write_data_all_bits_with_independent_mask_and_return](../../../manifest/mbist_intf_l2.json) (L194) | 284 |
| `SC-READ-ENABLE` | `REQ-FWD-READEN` → `C-FWD-READEN` | [test_read_enable_transitions_in_read_write_control_cross](../../../manifest/mbist_intf_l2.json) (L212) | 26 |
| `SC-READ-ADDR` | `REQ-FWD-ADDR-RD` → `C-FWD-ADDR-RD` | [test_read_address_all_bits_with_distinct_write_address](../../../manifest/mbist_intf_l2.json) (L226) | 51 |
| `SC-RETURN-ACK` | `REQ-RET-ACK` → `C-RET-ACK` | [test_return_ack_transitions_with_request_and_enables_held_or_changed](../../../manifest/mbist_intf_l2.json) (L244) | 20 |
| `SC-RETURN-DATA` | `REQ-RET-OUTDATA` → `C-RET-OUTDATA` | [test_return_data_all_bits_across_request_and_ack](../../../manifest/mbist_intf_l2.json) (L264) | 284 |

## 缺口、覆盖和执行交付

| 需求与检查点 | 场景及处置 | 关闭所需证据 |
| --- | --- | --- |
| `OPEN-PROTOCOL-01 → C-OPEN-PROTOCOL-01` | `SC-OPEN-PROTOCOL`，`deferred / gap` | MBIST 接口负责人提供版本匹配的独立协议并登记为本地启动输入，补生产合法历史和可区分的协议结果。[原件第 227 行](../../../manifest/mbist_intf_l2.json) (L227) |
| `OPEN-PARENT-01 → C-OPEN-PARENT-01` | `SC-OPEN-PARENT`，`deferred / gap` | L2 集成负责人提供可校验原件、当前完整 elaboration 及生产者和消费者路径。按合同及连线核对配置适用性，在应可达配置中对账真实请求的接受、存储副作用、响应归属、消费与恢复。[原件第 228 行](../../../manifest/mbist_intf_l2.json) (L228) |
| `OPEN-X-01 → C-OPEN-X-01` | `SC-OPEN-X`，`deferred / gap` | 接口负责人补四态合同，验证侧用保留 X/Z 的执行设施按合同窗口完成逐位比较与对账。[原件第 229 行](../../../manifest/mbist_intf_l2.json) (L229) |
| `OPEN-EXEC-01` | 执行证据缺口，跟踪全部 active 场景及其完成义务。 | 按后续授权阶段绑定当前构建、原生端口和位宽、签名全量与精确节点、种子、实际比较及结算、原生与功能覆盖和必要波形。综合、断言与形式属性按各自执行记录关闭，保留未运行项及真实差异。[原件第 230 行](../../../manifest/mbist_intf_l2.json) (L230) |

已验收的 3.4.2 设计规格登记了操作员提供的 `public-292ba8ef6 / DefaultConfig` 父级静态旁证。所报 `CoupledL2.sv` SHA-256 为 `ff61fd5984cae38c6fcf79c80df19417f2976a3c72f5777cbfc684c966eec4d7`，第 6353–6376 行的 `l2MbistIntf` 九个 `mbist` 控制侧输入绑 0，`mbist_ack` 和 `mbist_outdata` 无控制端消费者，`toPipeline_0_ack` 与 `toPipeline_0_outdata` 来自 `_mbistPl`。按旁证描述，该端接无法从控制侧形成活动请求。受理闭包只有叶文件，父级原件、行内容和散列均待在可读原件上核验。生产可达性、实际接受、响应归属及消费、存储效果和恢复仍依 `SC-OPEN-PARENT` 的关闭证据。[设计规格的当前父级连线旁证](../design/mbist_intf_l2.md#当前父级连线旁证) · [开放项与关闭条件](../design/mbist_intf_l2.md#开放项与关闭条件)

覆盖维持已验收目标。原生行 99%、分支 99%、翻转 90%，每个正权重功能组、点及交叉的默认目标 100%。覆盖样本绑定真实、有效的稳定快照和已完成的字段比较，保留比较结果。只有符合受理文档有效性保护且比较匹配的样本才计入该结构分箱。后续在 `coverage` 和 `tests` 对账类别、适用结果域、场景 ID、实际收集节点和比较义务。遗漏、未采集、已观察未完成比较、实测差异与有范围依据的项应各自报告。[覆盖策略](../../../manifest/mbist_intf_l2.json) · [受理文档覆盖计划](../../../manifest/mbist_intf_l2.json) (L180)

2026-12-08 UTC 历史签名全量 `20261208T043815Z-e1f3dde3` 对当轮收集的全部 61 个节点记录 61 PASS，选择 `tests`，seed 1，含上表 11 个精确叶级节点。该回执绑定的是修订前规格 SHA-256 `eb1c26c5ab39fa8a5058bc278db3f420faa2bf3d2c1659d8f9aefad4cdf9cffc` 和当时的构建及源码。矩阵在本阶段只登记计划和缺口。本阶段没有新增 DUT 执行结果。[历史全量回执](../../../manifest/mbist_intf_l2.json) · [逐例结果](../../../manifest/mbist_intf_l2.json) · [执行清单](../../../manifest/mbist_intf_l2.json) · [修订前规格原件](../../../manifest/mbist_intf_l2.json)

早期组合采样的设施异常及环境自检保留在各自的运行原件中。[原生构建](../../../manifest/mbist_intf_l2.json) · [组合采样异常](../../../manifest/mbist_intf_l2.json) · [阶段 8 设施自检](../../../manifest/mbist_intf_l2.json)
