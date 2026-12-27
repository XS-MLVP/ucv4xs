
# int_buffer 设计规格

## 本次范围与版本

本阶段对象为 `dut:plic/int_buffer`，实际 RTL top 为 `IntBuffer`，工作流 DUT 键和 testbench 均为 `int_buffer`，当前选择范围为 full configured scope。本次基线为香山公开主线 `public-9b0eeb0a5` 的 `DefaultConfig`，XiangShan commit 为 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`；这些版本信息来自启动时提供且未变化的 [baseline.json](../../../manifest/int_buffer.json) (L1-L7)。[COVERAGE-POLICY.json](../../../manifest/int_buffer.json) (L1-L16) 确认当前只有一个 RTL 文件、82 个物理行以及未放宽的原生和功能覆盖目标。

- `UTProject(action="inspect")` 与 `UTProject(action="scaffold")` 已执行。盘点模式为 `derive`，独立设计或验证文档为空；当前 RTL 闭包只有 [inputs/rtl/IntBuffer.sv](../../../manifest/int_buffer.json)，其 SHA-256 为 `d317ae2322b50f7e8499c1c0a5a97afab344f3d1f7433a26c60d38e3246d8fdf`，与 [ut_project/results/input_inventory.json](../../../manifest/int_buffer.json) (L8-L10) 和 `baseline.json` 一致。
- 工程入口为 `ut_project/workspace.json`：唯一 DUT 为 `int_buffer`，bench 为工程根 `.`，环境入口为 `env/__init__.py`，测试根为 `tests`，设计规格和验证规格分别固定为 `docs/spec/design/int_buffer.md` 与 `docs/spec/verification/int_buffer.md`。当前阶段只确认入口与责任范围，不在本规格中声称环境、模型、检查器或用例已经实现。
- 已登记的受管构建配方为单文件 `inputs/rtl/IntBuffer.sv`、top `IntBuffer`、无附加 filelist/include/宏、`timing=false`、`jobs=2`、`build_timeout=14400` 秒；运行配置为 seed 1、单 worker、启用参考模型和原生覆盖。该配方只登记未来执行方式，不构成构建或功能通过证据。

## 实际输入与历史参考核对

`previous_project/` 是只读的历史交付参考，不是本次独立硬件要求，也不能为当前基线提供构建、运行或覆盖信用。其 [workspace.json](../../../manifest/int_buffer.json)、[model.py](../../../manifest/int_buffer.json)、[checker.py](../../../manifest/int_buffer.json)、[coverage.py](../../../manifest/int_buffer.json)、[design spec](../../../manifest/int_buffer.json)、[verification spec](../../../manifest/int_buffer.json) 和 [delivery summary](../../../manifest/int_buffer.json) 的实读 SHA-256 均与 `baseline.json` 的 `prior_files` 登记一致。

| 核对项 | 历史参考 | 本次输入 | 处置与影响 |
|---|---|---|---|
| 基线 | 历史规格记录 `public-292ba8ef6`，commit `292ba8ef6aa8095595a480d08030cbfbd1947259` | `public-9b0eeb0a5`，commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` | 基线已变化，历史结论只作定位；本轮必须重新构建并产生新运行证据。 |
| RTL 指纹 | 历史设计规格记录 `63ce888d484db0d8ce154d084c376fcfa1b592178e7ff62da3d6aea21009a850` 与 firtool `1.149.0` | 当前 `d317ae2322b50f7e8499c1c0a5a97afab344f3d1f7433a26c60d38e3246d8fdf`，文件头 firtool `1.162.0-param` | 字节身份明确不同。当前工作区未提供历史 RTL 原件，不能在本阶段伪造逐行 diff；后续只能复用历史结构线索，并以当前 RTL 重新核实行为、构建和覆盖。 |
| 端口与顶层 | 历史为 `IntBuffer`，端口 `clock/reset/auto_in_0/auto_out_0` 均 1 位 | 当前 RTL 第 46–51 行同样声明该 top 与四个 1 位端口 | 端口表面形状一致，但不得据此推定内部更新语义等价；后续需重新做 wrapper、模型和动态比较。 |
| 历史交付结论 | `task-000005` 的交付摘要为 `INCOMPLETE`，20 个测试记录为 PASS，但四条生产域/集成要求仍为 OPEN | 本轮尚未构建或执行 | 历史 PASS 数量不迁移为本轮信用；四条 OPEN 与失败/反例按实际新证据逐项处理。 |
| 历史可复用件 | 事务、环境、候选模型、检查器、覆盖定义、规格和测试均存在 | 当前工程仅完成 scaffold | 后续实现阶段可在核对当前 RTL、接口和 Checker 要求后复用；禁止原样沿用旧收据或把历史覆盖产物绑定到新基线。 |

## 固定配置与观察面

当前生成 top 没有可覆盖的 Verilog 参数，端口均为单比特。下表是当前 RTL 的静态观察事实，只用于界定叶级数字实验边界，不构成独立功能合同。

| 端口 | 方向及位宽 | 叶级观察边界 |
|---|---|---|
| `clock` | 输入，1 位 | 可驱动并记录上升沿、下降沿和稳定相位；精确同刻事件的生产规则仍为 OPEN。 |
| `reset` | 输入，1 位 | RTL 第 54–56 行含高有效异步复位候选；最小脉宽、恢复时间、复位树及与活动沿同刻规则未提供。 |
| `auto_in_0` | 输入，1 位 | 可驱动二值并记录事件前后电平；真实 producer、编码、合法变化和稳定窗口未提供。 |
| `auto_out_0` | 输出，1 位 | 由内部单比特寄存器连续驱动；父级消费者、字段宽度、时钟域和采样许可未提供。 |

端口没有地址、事务 ID、`valid`、`ready`、`enable`、响应确认、背压、flush/redirect 或异常信号。因此本层不能凭空建立握手、重放或背压语义。可重复实验必须显式建立并结算复位或已知前态；沿前快照在事件前稳定区取得，沿后快照在更新与输出传播结算后、下一次驱动前取得。模拟瞬态、X/Z、亚稳态、物理脉宽和未采样脉冲不在当前可证明范围。

## 责任边界

本 DUT 的叶级责任是通过真实导出端口观察 `clock`、`reset` 和 `auto_in_0` 在已明确安排的二值事件历史下的 `auto_out_0` 电平，并将运行结果绑定到当前构建、实际 seed、精确 nodeid、波形和原生覆盖。实现质量责任还包括合法激励、独立 expected 的计算来源、逐事件比较、完成义务、负对照和证据一致性。

以下事项不由本叶级自证，当前也没有同基线独立输入可以关闭：

- Producer 的真实接线、数据含义、编码、生产可达历史和稳定窗口；由接口/设计负责人提供同基线资料。
- 生产复位拓扑、极性映射、最小脉宽、恢复约束以及复位与时钟精确同刻的允许顺序；由复位/父级负责人提供。
- 上电启动序列、条件初始化的生产含义、首个有效输出和消费者首次获准读取时刻；由复位与消费者负责人提供。
- 父级实例层次、实际字段映射、消费者读点、时钟域与交接延迟；由集成负责人提供同基线父级证据。
- 系统级功能、功耗、物理时序、模拟行为和上游未提供的协议；不属于当前叶级动态证明范围。

当前盘点仍没有任何独立行为要求文件，`document_mode=derive` 且 `documents={}`。因此，本规格只把当前生成 RTL 直接支持的结构和数字事件写成 `inferred` 候选；缺少同基线 producer、reset、启动或父级消费者资料的四类条款保持 `open`。`previous_project/docs/spec/design/int_buffer.md` 仅用于核对稳定 ID 与历史缺口，不构成本轮独立依据，也不为当前基线提供 `confirmed` 信用。

## 行为族与责任归属

| 行为族 | 本层候选行为与观察责任 | 独立来源缺口 | 状态 |
|---|---|---|---|
| `IB-G-SAMPLE` | `reset=0` 时，在 `posedge clock` 结算后交付该沿 `auto_in_0` 样本；沿前仍为旧样本。 | Producer 接线、数据编码、稳定窗口和允许历史未提供。 | `inferred`，关联 `IB-OPEN-INPUT-DOMAIN` |
| `IB-G-HOLD` | 两个活动更新事件之间保持上一已结算样本，包括静止时钟和下降沿。 | 生产可达扰动与独立保持义务未提供。 | `inferred`，关联 `IB-OPEN-INPUT-DOMAIN` |
| `IB-G-RESET-ASSERT` | 时钟固定时，已分离的 `reset` 上升使已知高输出清零。 | 复位源、极性映射、最小脉宽和同刻规则未提供。 | `inferred`，关联 `IB-OPEN-RESET-TIMING` |
| `IB-G-RESET-PRIORITY` | `reset` 已稳定为高并跨过活动沿时，输出维持零且不采入数据。 | 生产复位保持纪律与活动沿关系未提供。 | `inferred`，关联 `IB-OPEN-RESET-TIMING` |
| `IB-G-RESET-RELEASE` | 无时钟沿时释放复位保留已清零电平，直到下一次活动沿。 | 父级释放纪律及释放与时钟关系未提供。 | `inferred`，关联 `IB-OPEN-RESET-TIMING` |
| `IB-G-RESET-FIRST-SAMPLE` | 复位释放结算后的首个上升沿即可交付该沿样本。 | 复位恢复、producer 首样本有效域和消费者采样许可未提供。 | `inferred`，关联 `IB-OPEN-RESET-TIMING`、`IB-OPEN-INPUT-DOMAIN` |
| `IB-G-STARTUP` | 叶级只可观察启动、首次显式复位和首沿前后的电平；条件初始化仅提供当前构建线索。 | 同基线启动序列、首个有效输出和首次允许消费未提供。 | `open` |
| `IB-G-HANDOFF` | 叶级交接面只有 `auto_out_0` 的一位电平，可记录局部事件相位。 | 父级实例接线、消费者读点、字段、时钟域和交接延迟未提供。 | `open` |

由端口与状态反查，`auto_in_0` 与 `clock` 覆盖运行采样和沿间保持，`reset` 覆盖断言、持续优先、释放和首样本候选，`auto_out_0` 是这些候选的唯一运行输出；启动与父级交接仍由上层资料承接。由来源反查，RTL 第 53–59 行的运行时更新和第 80 行的直接连线只支持上述六条数字候选；第 60–79 行的条件初始化支持启动线索，但不足以确认生产启动或消费者有效点。

## 候选行为与实验前提

以下前提只界定可重复的叶级数字实验，不是生产合法输入域。先施加显式复位并等待结算，或用已结算的活动沿建立可区分前态；在待观察的上升沿前把 `reset` 与 `auto_in_0` 驱动到规定二值并保持到事件结算。沿前快照取自事件前稳定区，沿后快照取自非阻塞赋值和输出连线传播完成后、下一次驱动或事件之前。无边沿窗口分别在驱动前后取快照，并核对窗口内确实没有上升沿或复位断言。

| 稳定 ID | 可区分实验前提 | 沿前与结算后候选观察 | 来源定位 |
|---|---|---|---|
| `IB-SAMPLE` | `reset=0`、前态已知；在相邻上升沿前分别稳定输入与前态相反的 1、0，并覆盖相邻沿换值。 | 沿前仍为前值，沿结算后等于该沿输入；可区分组合直通、错沿与晚一沿。 | [RTL 54–59、80](../../../manifest/int_buffer.json) (L54-L59) |
| `IB-HOLD` | `reset=0` 且已有已知样本；在静止时钟和下降沿窗口把输入改为相反值。 | 输入变化和下降沿前后均保留上一上升沿样本，直到下一次活动更新。 | [RTL 53–59、80](../../../manifest/int_buffer.json) (L53-L59) |
| `IB-RESET-ASSERT` | 采样建立输出 1，保持输入 1 和时钟固定，再单独把 `reset` 从 0 升至 1。 | 断言前为 1，断言结算后、尚无任何时钟沿时为 0；可区分异步清零与等待时钟清零。 | [RTL 54–56、80](../../../manifest/int_buffer.json) (L54-L56) |
| `IB-RESET-PRIORITY` | 复位已独立断言并结算为零，`reset=1` 跨过活动沿；至少一个沿前输入稳定为 1，并以 0 对照。 | 复位期输入变化及受测沿前后输出均为 0；高输入可区分误采入。 | [RTL 54–59、80](../../../manifest/int_buffer.json) (L54-L59) |
| `IB-RESET-RELEASE` | 已显式清零；时钟固定且输入为 1，单独把 `reset` 从 1 降至 0。 | 释放前、释放结算后和首个上升沿前均为 0；可区分释放即采样。 | [RTL 54–59、80](../../../manifest/int_buffer.json) (L54-L59) |
| `IB-RESET-FIRST-SAMPLE` | 显式复位后独立释放；释放时输入 0，首个上升沿前稳定输入 1，并用首沿输入 0 作对照。 | 首沿前为 0，首沿结算后等于该沿输入；可区分额外等待一拍或继续清零。 | [RTL 54–59、80](../../../manifest/int_buffer.json) (L54-L59) |

六条运行行为均保持 `inferred`。它们只能从当前 RTL 的结构推出候选预期；没有同基线独立合同前，不能把候选比较写成已确认的硬件规格符合性。

## 观察精度与未证明义务

| 观察 ID | 字段或行为 | 内部语义宽度与读写者 | 实际观察端口 | 消费者需求 | 判断与关闭条件 | 承接方及影响 |
|---|---|---|---|---|---|---|
| `IB-OBS-INPUT` | 输入采样与合法历史 | RTL 第 58 行读取一位 `auto_in_0`；生产语义宽度未知。 | `auto_in_0`，1 位 | Producer 编码、稳定窗口和允许变化未提供。 | **未证明**；取得同基线 producer 接线、编码和时序合同后关闭。 | 接口/设计负责人；阻塞 `IB-OPEN-INPUT-DOMAIN` 与独立 expected。 |
| `IB-OBS-RESET` | 复位触发、保持与释放 | RTL 第 54–56 行读取一位 `reset`；第 73–74 行初始化分支也读取复位。 | `reset`，1 位 | 生产复位拓扑、脉宽、恢复和同刻规则未提供。 | **未证明**；取得复位源与约束合同并分配叶级/父级义务后关闭。 | 复位/父级负责人；阻塞 `IB-OPEN-RESET-TIMING`。 |
| `IB-OBS-CLOCK` | 活动边沿与同刻事件 | RTL 第 54 行使用 `posedge clock`；上升沿与复位并发的调度语义未提供。 | `clock`，1 位 | 父级时钟域、复位释放关系和精确同刻允许顺序未提供。 | **未证明**；由同基线时钟/复位合同及父级路径确认。 | 复位/集成负责人；当前只允许分离、结算的二值事件结论。 |
| `IB-OBS-OUTPUT` | 输出字段与父级消费 | 叶内 `REG_0` 为 1 位，RTL 第 80 行直接连接到 `auto_out_0`；未见叶内宽度裁剪。 | `auto_out_0`，1 位 | 父级字段映射、消费者读点、语义宽度和交接延迟未提供。 | **未证明**；取得当前基线父级实例与消费者合同后逐实例核对。 | 集成负责人；不能以端口只有一位关闭 `IB-OPEN-INTEGRATION`。 |
| `IB-OBS-STARTUP` | 条件初始化与首次消费 | 第 3–45 行定义宏，第 60–79 行仅在启用条件初始化时执行初始块。 | 启动及首沿前后的 `auto_out_0` | 生产启动序列、首个有效输出和首次允许读取时刻未提供。 | **未证明**；由复位与消费者负责人确认启动合同及父级首读证据。 | 复位/消费者负责人；阻塞 `IB-OPEN-STARTUP`。 |

端口没有地址、事务 ID、`valid`、`ready`、`enable`、响应确认、背压、flush/redirect 或异常字段。不能从现有窄端口反推消费者不需要额外语义，也不能虚构握手义务。端口形状只界定当前可观察的物理面。

## 检查点与完成义务

每个检查点都应在同相位记录 `clock`、`reset`、`auto_in_0`、`auto_out_0` 四个实际端口，并另存测试侧事件序号以区分数据变化、下降沿、上升沿、复位断言和释放。沿前快照从稳定区取得；沿后快照等待驱动求值、非阻塞更新和输出传播完成后取得。完成义务以每个检查点列出的有限事件与快照为界；缺事件、错相位、未结算或缺少应有比较均保持未完成。

六条运行检查点用独立记录的输入/复位历史计算候选 expected，再与实际输出比较；因当前没有独立行为合同，其规则状态仍为 `inferred`。四条 OPEN 检查点必须取得同基线外部资料后才能定义独立 expected 与关闭条件，当前不得算作已验证，也不得用 RTL 输出自证。

## 来源复核与节点对应

| 当前 RTL 或外部缺口 | 行为族、要求与检查点 | 当前确认状态 |
|---|---|---|
| RTL 46–59、80 行：单比特输入经上升沿进入 `REG_0` 并直接输出。 | `IB-G-SAMPLE` / `IB-HOLD` → `IB-SAMPLE` / `IB-HOLD` → `IB-C-SAMPLE` / `IB-C-HOLD`。 | `inferred`；生产输入域仍 `open`。 |
| RTL 54–56、80 行：复位上升可独立清零。 | `IB-G-RESET-ASSERT` → `IB-RESET-ASSERT` → `IB-C-RESET-ASSERT`。 | `inferred`；生产复位时序仍 `open`。 |
| RTL 54–59、80 行：复位为高时活动沿选择清零。 | `IB-G-RESET-PRIORITY` → `IB-RESET-PRIORITY` → `IB-C-RESET-PRIORITY`。 | `inferred`；精确同刻与保持纪律仍 `open`。 |
| RTL 54–59、80 行：复位下降本身不触发更新。 | `IB-G-RESET-RELEASE` → `IB-RESET-RELEASE` → `IB-C-RESET-RELEASE`。 | `inferred`；释放纪律仍 `open`。 |
| RTL 54–59、80 行：释放后首个上升沿走采样路径。 | `IB-G-RESET-FIRST-SAMPLE` → `IB-RESET-FIRST-SAMPLE` → `IB-C-RESET-FIRST-SAMPLE`。 | `inferred`；首样本与恢复时序仍 `open`。 |
| RTL 3–45、60–79 行：条件初始化块与运行时路径触发不同。 | `IB-G-STARTUP` → `IB-OPEN-STARTUP` → `IB-C-STARTUP`。 | `open`；缺生产启动与消费许可。 |
| RTL 46–51、80 行及无同基线父级原件：只导出单比特电平。 | `IB-G-HANDOFF` → `IB-OPEN-INTEGRATION` → `IB-C-INTEGRATION`。 | `open`；缺父级接线、消费者字段与读点。 |

历史交付的稳定 ID 结构可作节点对应线索，但其基线、RTL 指纹、firtool 版本和自写规格均不同；本表已按当前 RTL 重新定位，未把历史 PASS 或历史规格提升为 `confirmed`。当前没有可登记的原始独立规格逐行映射；后续若提供同基线规格，应重新盘点并核对受影响要求与检查点。

## 主要风险与候选边界

1. **独立 oracle 缺口**：当前输入只有生成 RTL，不能用 RTL 或历史自写规格自证正确性。所有候选行为必须保留 `inferred`，生产责任缺口保持 `open`；最终结论不得把候选比较写成已确认的硬件规格符合性。
2. **RTL 基线差异**：当前 RTL 与历史记录的文件指纹和 firtool 版本不同。即便端口形状与寄存器结构表面相似，也必须在新工作区重新构建，逐项核实环境、模型、检查器、覆盖和实际运行。
3. **复位与同刻事件**：异步复位、释放后首个上升沿、复位持续优先和精确同刻顺序对结果影响大。没有独立时序合同前，只能检验分离、结算的二值事件；不得把同刻调度结果宣称为生产合法域结论。
4. **启动与条件初始化**：`ENABLE_INITIAL_REG_`、随机初始化宏和初始块是否在原生构建中启用，需要由实际构建与运行证据确认；仿真初值不等于生产启动保证。
5. **历史残余**：上一交付仍为 `INCOMPLETE`，存在四条 OPEN。复用历史资产时必须登记节点对应和真实变更，保留原失败、反例、UNCERTAIN、SKIP 与未确认项，不能通过改标题或删场景制造全绿。
6. **证据绑定**：旧 receipt、旧原生包和旧覆盖文件不属于当前 RTL。所有正式结论必须来自本工作区的新构建与结果目录，并由当前 Checker 验证。

## 覆盖目标

- 原生覆盖门槛固定为 line **99%**、branch **99%**、toggle **90%**；用户要求最终原始行覆盖率严格大于 **60%**，该下界不放宽或替代 99/99/90。
- Toffee 功能覆盖按 `toffee-default-goals` 执行，每个正权重 cover group、point 和 cross 的目标均为 **100%**；本规格不声明例外。
- 必验场景和缺口审阅保持原要求。覆盖零点必须基于当前全量原生证据逐项审阅，区分缺要求、缺用例、缺观察、配置不适用与有独立依据的合法豁免；不得删分箱、降低目标、缩小交叉、扩大豁免或用 DUT 自身输出自证。
- 覆盖达标只说明相应观察面达到目标，不能替代独立 expected、实际比较、完成义务和功能正确性结论。

## 退出约定与报告交付边界

本阶段只完成输入盘点和范围约定，不提前声称任何行为已验证。后续阶段必须保持一条主线：新构建、冒烟、定向、稳定全量、原生覆盖审阅和证据复核均使用当前工作区的新结果。

**报告交付**可以在如实披露未完成范围的前提下成立：交付物应准确列出本轮实际执行的用例、通过/失败/错误/跳过/不确定数量、未执行范围、当前构建身份、实际 seed、精确 nodeid、原生与功能覆盖、真实 FAIL/ERROR/XFAIL/XPASS/SKIP/UNCERTAIN、四条 OPEN 或新增残余及其承接方。报告可结论为 `INCOMPLETE`，但不得把工作流结束写成硬件通过。

**硬件通过义务**要求：当前 RTL 有受管新构建；全部必验场景在合法输入下真实到达并完成逐事件比较；关键 expected 具备独立依据；所有完成义务结清；真实设计 FAIL、未解决 ERROR、必验 UNCERTAIN 和不可观察项均已处置；原生覆盖达到 99/99/90 且原始行覆盖率严格大于 60%，功能覆盖达到 100%，并完成覆盖缺口审阅。真实 FAIL、必验未执行、缺少独立 oracle 或仍为 OPEN 的必需条款会阻塞硬件接受，不能仅登记为 residual 后自动豁免。

当前残余责任如下；状态在后续阶段按新证据更新，不在本阶段提前关闭：

| 残余项 | 缺口类别 | 影响 | 证据现状 | 承接与下一动作 | 是否阻塞硬件通过 |
|---|---|---|---|---|---|
| `IB-OPEN-INPUT-DOMAIN` | 缺生产合同 | 采样、保持和首样本的合法输入域及关键 expected 无法独立确认 | 只有 RTL 候选与历史参考 | 接口/设计负责人提供同基线 producer 接线、数据语义和稳定窗口 | 是 |
| `IB-OPEN-RESET-TIMING` | 缺时序合同 | 复位脉宽、恢复、精确同刻和分层责任无法确认 | 只有 RTL 候选与历史参考 | 复位/父级负责人提供同基线拓扑、约束和允许事件 | 是 |
| `IB-OPEN-STARTUP` | 缺启动/消费许可 | 首个有效输出和首次消费时刻无法确认 | 仅有条件初始化代码线索 | 复位与消费者负责人提供启动序列、有效点和父级首读证据 | 是 |
| `IB-OPEN-INTEGRATION` | 缺父级与消费者合同 | 实际实例接线、字段、时钟域和交接顺序无法证明 | 历史实例仅作定位，当前无父级原件 | 集成负责人提供同基线父级实现、消费者合同并落实父级观察 | 是 |

```yaml
kind: design
dut: int_buffer
behavior_groups:
- id: IB-G-SAMPLE
  behavior: 正常运行时在上升沿结算后交付当沿的一位输入样本，沿前保持旧样本
  source: inputs/rtl/IntBuffer.sv#L46-L59
  responsibility: 叶级固定配置的采样候选；同基线 producer 接线、编码、合法输入域和稳定窗口由接口负责人确认
  requirements:
  - IB-SAMPLE
  - IB-OPEN-INPUT-DOMAIN
- id: IB-G-HOLD
  behavior: 无活动更新事件时保持上一已结算样本，包括静止时钟与下降沿
  source: inputs/rtl/IntBuffer.sv#L53-L59
  responsibility: 叶级固定配置的保持候选；生产可达输入扰动和独立保持义务由 producer 合同确认
  requirements:
  - IB-HOLD
  - IB-OPEN-INPUT-DOMAIN
- id: IB-G-RESET-ASSERT
  behavior: 时钟固定时，单独断言复位可将已知高输出清零
  source: inputs/rtl/IntBuffer.sv#L54-L56
  responsibility: 叶级数字清零候选；复位源、极性映射、脉宽和同刻规则由复位与父级负责人承接
  requirements:
  - IB-RESET-ASSERT
  - IB-OPEN-RESET-TIMING
- id: IB-G-RESET-PRIORITY
  behavior: 复位已稳定为高时，活动上升沿选择清零而不采入输入
  source: inputs/rtl/IntBuffer.sv#L54-L59
  responsibility: 叶级持续复位优先候选；生产复位保持纪律与活动沿关系由父级合同确认
  requirements:
  - IB-RESET-PRIORITY
  - IB-OPEN-RESET-TIMING
- id: IB-G-RESET-RELEASE
  behavior: 无时钟沿时释放复位保留已清零电平，直到下一次活动沿
  source: inputs/rtl/IntBuffer.sv#L54-L59
  responsibility: 叶级释放保持候选；父级释放纪律及释放与时钟关系由复位负责人确认
  requirements:
  - IB-RESET-RELEASE
  - IB-OPEN-RESET-TIMING
- id: IB-G-RESET-FIRST-SAMPLE
  behavior: 复位释放结算后的首个上升沿即可交付该沿输入样本
  source: inputs/rtl/IntBuffer.sv#L54-L59
  responsibility: 叶级首沿可见性候选；复位恢复与 producer 首样本有效域待确认，首次消费归启动和父级交接
  requirements:
  - IB-RESET-FIRST-SAMPLE
  - IB-OPEN-RESET-TIMING
  - IB-OPEN-INPUT-DOMAIN
- id: IB-G-STARTUP
  behavior: 上电启动、首个有效输出及首次允许消费
  source: inputs/rtl/IntBuffer.sv#L60-L80
  responsibility: 叶级只提供可观察电平和条件初始化线索；生产启动与首次消费由复位及消费者负责人确认
  requirements:
  - IB-OPEN-STARTUP
- id: IB-G-HANDOFF
  behavior: 叶级单比特输出与实际父实例消费者的交接
  source: inputs/rtl/IntBuffer.sv#L46-L51
  responsibility: 叶级可观测局部输出；集成负责人按当前基线确认父级接线、消费者字段、读点、时钟域和交接延迟
  requirements:
  - IB-OPEN-INTEGRATION
requirements:
- id: IB-SAMPLE
  statement: 稳定低复位的运行窗口内，每个上升沿结算后交付该沿的一位输入样本，沿前仍为上一已结算样本
  precondition: 显式复位并独立释放已结算，reset=0 跨沿保持；前态由有记录的激励建立，判别样本取与前态不同的稳定二值
  observation: 沿前 auto_out_0 为旧样本；上升沿结算后 auto_out_0 等于该沿 auto_in_0，且同相位记录四端口
  timing: 状态更新候选发生在 posedge clock，当前沿结算后可见；沿间数据变化不改变输出
  source: inputs/rtl/IntBuffer.sv#L54-L59
  basis: inferred
  next_action: 取得同基线独立采样合同及 producer 接线与时序，确认采样沿、稳定域和允许输入历史，关闭 IB-OPEN-INPUT-DOMAIN
- id: IB-HOLD
  statement: 活动更新事件之间保留上一已结算输入样本
  precondition: reset 持续为 0 且已有确定样本；在无上升沿窗口内将 auto_in_0 驱动为与该样本相反的二值，分别覆盖静止时钟与下降沿
  observation: 输入变化和下降沿前后 auto_out_0 均等于上一已结算样本，并核对窗口内无上升沿或复位断言
  timing: 保持至下一次 posedge clock 更新；下降沿和静止时钟区间的数据变化均不触发更新
  source: inputs/rtl/IntBuffer.sv#L54-L59
  basis: inferred
  next_action: 取得同基线独立保持合同及 producer 合法扰动窗口，关闭 IB-OPEN-INPUT-DOMAIN
- id: IB-RESET-ASSERT
  statement: 高有效复位断言可在没有时钟沿时清零已知高输出
  precondition: 先前上升沿采样建立 auto_out_0=1，保持 auto_in_0=1 与时钟固定，再以分离事件将 reset 从 0 升至 1
  observation: 断言前 auto_out_0=1，断言结算后且尚无任何时钟沿时 auto_out_0=0
  timing: posedge reset 触发清零候选，在后续任何时钟沿之前可见
  source: inputs/rtl/IntBuffer.sv#L54-L56
  basis: inferred
  next_action: 取得独立复位合同，确认断言路径、无活动沿响应、允许脉宽与同刻规则，关闭 IB-OPEN-RESET-TIMING
- id: IB-RESET-PRIORITY
  statement: 复位持续有效时输出保持零，活动上升沿优先执行复位而不采入数据
  precondition: 复位已独立断言并结算为零，reset 跨测试上升沿保持为 1；至少一个沿前 auto_in_0 稳定为 1，并以稳定 0 作对照
  observation: 复位期输入变化及受测沿前后的 auto_out_0 均为 0
  timing: 活动沿看到稳定高复位时置零，复位持续期间不采入 auto_in_0
  source: inputs/rtl/IntBuffer.sv#L54-L59
  basis: inferred
  next_action: 取得独立复位优先级、保持区间与活动沿约定；精确同刻事件按 IB-OPEN-RESET-TIMING 确认
- id: IB-RESET-RELEASE
  statement: 复位下降沿本身不采样输入，并在下一次活动沿前保留已清零电平
  precondition: 显式复位已结算为零；时钟固定且 auto_in_0=1，单独将 reset 从 1 降至 0，随后在首个上升沿前保持观察
  observation: 释放前、释放结算后及首个上升沿前的 auto_out_0 均为 0，且窗口内无时钟沿
  timing: negedge reset 不触发状态更新；保持至下一次 posedge clock
  source: inputs/rtl/IntBuffer.sv#L54-L59
  basis: inferred
  next_action: 取得同基线独立释放规则、释放时钟关系与消费者约束，关闭 IB-OPEN-RESET-TIMING
- id: IB-RESET-FIRST-SAMPLE
  statement: 复位释放结算后的首个活动上升沿即可采入该沿输入
  precondition: 显式复位建立零前态并独立释放；释放时 auto_in_0=0，首个上升沿前稳定改为 1；另以首沿输入 0 作对照
  observation: 首沿前 auto_out_0=0，首沿结算后等于该沿 auto_in_0；核对释放到该沿间无更早上升沿或复位再断言
  timing: 释放后的第一个 posedge clock 即可见更新
  source: inputs/rtl/IntBuffer.sv#L54-L59
  basis: inferred
  next_action: 取得同基线复位恢复与首样本条款，核对 producer 稳定域及消费者首次采样许可，关闭 IB-OPEN-RESET-TIMING 与 IB-OPEN-INPUT-DOMAIN
- id: IB-OPEN-INPUT-DOMAIN
  statement: 生产者驱动、数据语义、合法输入域及独立采样与保持义务尚待确认
  precondition: 同基线实际实例处于正常运行且复位释放；允许的输入编码、变化历史和稳定窗口待合同确认
  observation: 叶级可比较 auto_in_0、clock 与沿前后 auto_out_0；producer 实际写点、编码及允许历史待父级映射
  timing: 生产稳定窗口和允许电平变化相对活动沿的时刻待确认
  source: pending-owner-confirmation
  basis: open
  next_action: 接口/设计负责人提供同基线 producer 接线及独立数据合同，核对 IB-SAMPLE、IB-HOLD 和首样本前提与关键 expected
- id: IB-OPEN-RESET-TIMING
  statement: 生产复位拓扑及断言、持续优先、释放与首样本时序尚待确认
  precondition: 同基线父级施加复位；时钟关系、最小脉宽、恢复窗口和并发允许条件待合同确认
  observation: 叶级可观察数字引脚与事件前后 auto_out_0；生产复位树、精确同刻和物理边界需父级证据
  timing: 复位断言/释放与时钟的允许顺序、恢复约束及首个有效沿尚待确认
  source: pending-owner-confirmation
  basis: open
  next_action: 复位/父级负责人提供同基线复位拓扑、时序约束和独立复位合同，分配叶级与父级验证义务
- id: IB-OPEN-STARTUP
  statement: 上电至首个有效输出及首次允许消费的义务尚待确认
  precondition: 同基线上电或启动；初始复位波形与首次生产采样条件待合同确认
  observation: 叶级可在启动、首次显式断言及活动沿前后读出 auto_out_0；条件初始化值的生产语义待确认
  timing: 首个有效输出事件与消费者首次允许读取时刻的相对关系尚待确认
  source: pending-owner-confirmation
  basis: open
  next_action: 复位/消费者负责人提供同基线启动序列、首个有效输出和消费许可合同，并用父级启动或复位证据核对首次消费
- id: IB-OPEN-INTEGRATION
  statement: 真实实例的 producer/consumer 映射与父级交接责任尚待确认
  precondition: 取得同 commit、同 DefaultConfig 的父级实现后，在每个实际父实例中追踪 clock、reset、auto_in_0 和 auto_out_0 的接线
  observation: 叶级只能读出沿前与结算后的 auto_out_0 单比特电平；父级路由、消费者读点、时钟域与所需字段待确认
  timing: 本地输出事件到消费者采样的时钟域、先后及交接延迟尚待确认
  source: pending-owner-confirmation
  basis: open
  next_action: 集成负责人提供当前基线父级证据和消费者合同，逐实例追踪连接与语义，落实额外字段、跨域或延迟的集成验证
checkpoints:
- id: IB-C-SAMPLE
  requirement: IB-SAMPLE
  stimulus: 显式复位并独立释放建立零前态；保持 reset=0，在两个相邻上升沿前分别稳定输入 1 和 0，并在沿间换值。
  observation: 记录数据驱动后而上升沿尚未到来时、每个上升沿前及其结算后的四端口稳定快照，并保存测试侧沿序。
  comparison: 按记录的输入历史，两个沿前值应为 0、1，两个沿后值应为 1、0；该比较是 RTL 候选 expected，不能替代独立合同。
  completion: 核对两个上升沿、每沿沿前/沿后输出及沿前数据变化后的快照，每个事件和比较只计一次；漏采、错相或未结算仍为未完成。
- id: IB-C-HOLD
  requirement: IB-HOLD
  stimulus: reset=0 时先用稳定输入经上升沿建立已知样本；在时钟静止窗口把输入改为相反值并结算，再保持该输入跨过下降沿；以两个样本极性重复。
  observation: 在数据变化前后和下降沿前后记录四端口，逐段核对无上升沿、无复位断言。
  comparison: 由先前采样激励确定旧值，并比较静止与下降沿窗口内的 auto_out_0 始终等于该旧值；相反输入可区分组合直通或下降沿误采。
  completion: 每种极性的静止窗口和下降沿窗口均完成发生条件、前后输出和输入相反值核对；仅在下一次上升沿比较不能结清保持义务。
- id: IB-C-RESET-ASSERT
  requirement: IB-RESET-ASSERT
  stimulus: 显式复位后先经上升沿采样 1 建立高前态，保持 auto_in_0=1；时钟固定在稳定电平，另一个分离事件将 reset 从 0 升至 1。
  observation: 记录断言前及断言结算后的四端口，并核对断言到观察点之间没有任何时钟边沿。
  comparison: 由先前采样历史期望断言前 auto_out_0=1；按 RTL 候选期望断言结算后为 0，并核对无时钟沿条件。
  completion: 先确认并比较高前态，再完成断言前后输出比较和无时钟沿核对；后续时钟沿上的零不能补齐断言窗口。
- id: IB-C-RESET-PRIORITY
  requirement: IB-RESET-PRIORITY
  stimulus: 在固定时钟时断言复位并结算为零；维持 reset=1，分开改变输入，并让至少两个上升沿前分别稳定输入 0 和 1。
  observation: 检查断言后基点、复位期输入变化后及每个受测上升沿前后的四端口，核对复位断言早于测试沿且窗口内持续为高。
  comparison: 由已记录复位历史期望各快照 auto_out_0=0；输入 1 的受测沿区分误采入，输入 0 提供对照。
  completion: 完成清零基点、输入变化和 0/1 两类上升沿的前后输出比较，并核对跨沿复位持续有效；仅断言样本不能代替活动沿检查。
- id: IB-C-RESET-RELEASE
  requirement: IB-RESET-RELEASE
  stimulus: 经显式断言建立零前态，稳定 auto_in_0=1 并固定时钟，单独将 reset 从 1 降至 0；随后保持到首个上升沿之前的稳定快照。
  observation: 读取释放前、释放结算后及首个活动沿前的四端口，确认从释放前到最后快照均无时钟沿。
  comparison: 由显式复位历史期望三处 auto_out_0 均为 0；高输入可区分释放条件下直通或提前采样。
  completion: 完成三处输出比较及无边沿、输入为高、复位变化核对，结清释放窗口。
- id: IB-C-RESET-FIRST-SAMPLE
  requirement: IB-RESET-FIRST-SAMPLE
  stimulus: 经显式复位建立零前态，输入 0 时单独释放并结算；首个上升沿前稳定改为 1；另以相同复位历史且首沿输入 0 作对照。
  observation: 记录释放结算后、首沿输入驱动后、首沿前和首沿结算后的四端口，并核对释放到该沿之间无更早上升沿或复位再断言。
  comparison: 释放后和首沿前 auto_out_0 应为 0；首沿后按记录输入期望为 1 或 0，以区分沿前直通、额外等待一拍或继续清零。
  completion: 两条历史均完成首沿身份核对和沿前/沿后输出比较；第二个或更晚沿不能补齐首沿义务。
- id: IB-C-INPUT-DOMAIN
  requirement: IB-OPEN-INPUT-DOMAIN
  stimulus: 待接口负责人提供同基线 producer 接线、数据编码、稳定窗口和允许历史后，按其合法域选择采样、保持及首样本输入；当前二值激励仅作叶级候选实验。
  observation: 记录实际 producer 驱动与叶级 clock、reset、auto_in_0，以及事件前后的 auto_out_0；核对真实写点和时间窗口。
  comparison: 独立输入语义与生产域待外部合同确认；当前 RTL 输入历史只支持候选比较，不能作为独立 oracle。
  completion: 接口负责人交付同基线独立条款与接线，确认合法域和所需行为后再按独立依据完成相应比较；当前 OPEN。
- id: IB-C-RESET-TIMING
  requirement: IB-OPEN-RESET-TIMING
  stimulus: 待取得生产复位来源和约束后，选择合法的断言、保持和释放历史，并确认最小脉宽、恢复窗口及活动沿精确同刻事件的归属。
  observation: 叶级记录四端口稳定区间与数字事件前后值；父级需提供复位路径、精确同刻顺序和物理时序边界证据。
  comparison: 独立合同待确认；稳定分相实验不能给数字同刻、物理脉宽或亚稳态义务定论。
  completion: 复位/父级负责人交付同基线拓扑、时序条款和适用域，分配叶级与父级检查并核对生产证据；当前 OPEN。
- id: IB-C-STARTUP
  requirement: IB-OPEN-STARTUP
  stimulus: 待取得同基线启动序列及消费许可规则后，按上电、首次显式断言和首活动沿的实际顺序构造场景。
  observation: 在启动稳定点、首次断言及采样结算前后记录叶级四端口，同时取得父级实际首读时间和许可。
  comparison: 条件初始化与仿真初值只提供当前配置线索；首个有效值及最早可消费时刻必须由独立启动合同确定。
  completion: 复位与消费者负责人确认首个有效点、首次消费许可，并核对父级首读的实际顺序与数据；当前 OPEN。
- id: IB-C-INTEGRATION
  requirement: IB-OPEN-INTEGRATION
  stimulus: 待取得同基线实际父实例与消费者合同后，逐实例选择合法 producer 到消费者的交接历史。
  observation: 追踪 clock、reset、auto_in_0、auto_out_0，并结合父级接线、消费者实际字段、采样域和读点；叶级只导出一位输出。
  comparison: 由接收端独立合同比较端口映射、所需字段及本地输出到父级消费的先后关系；当前缺父级原件及独立语义。
  completion: 集成负责人逐实例核对字段、时钟域和交接时序；需要额外观察时从父级取得并执行验证；当前 OPEN。
```
