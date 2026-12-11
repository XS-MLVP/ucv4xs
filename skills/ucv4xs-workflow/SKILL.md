---
name: ucv4xs-workflow
description: 维护 ucv4xs 香山单元测试仓库的基线、构建编排和工程接入，使用 ucv 完成项目内安装、完整 RTL 生成、DUT 构建和隔离回归；模块树切分及跨基线模块变化评审按需转入身份与生命周期方法。适用于本仓库的开发、运行与验证资产维护任务。
---

# ucv4xs 项目工作流

以包含根 `ucv.json`、`pyproject.toml` 和 `src/ucv/` 的目录为仓库根。遵循 [AGENTS.md](../../AGENTS.md)，从 [阶段状态](../../docs/status.md) 了解当前结构交付与硬件验收边界。

## 按任务选择入口

- 仅查看工程或继承：`PYTHONPATH=src python3.12 -m ucv list public --require-unified-baseline`；不需要为阅读配置启动完整构建。
- 查资源或初始化：`./scripts/ucv info <suite> --dut <dut>`、`ucv init`；由工具生成地图和骨架。
- 模块树、切分粒度或基线升级后模块消失：读取[模块身份与生命周期方法（待审核）](../pending/module-identity-and-lifecycle.md)。模块作为管理主记录，合同/任务/负责人关联其上；先用 `ucv modules diff` 对账持久 ID 与新观察，依据确认的承接关系 apply，再评估绑定和实现变更。命令格式见[模块维护契约](../../docs/reference/modules.md)。
- 只读源码/写规格：`ucv prepare <suite> --source-only`；不安装仿真工具，不生成 RTL。
- 资料维护：按[现有主题原位更新](../../docs/how-to/maintain-docs.md)，用 `ucv check` 检查路径，运行统计由 `ucv report` 提供。设计/验证 spec 使用工程结构。
- 工程规格放 `docs/spec/{design,verification}/`，问题放 `docs/bugs/{open,closed}/`；README
  是当前摘要入口，`ucv docs <suite> --write` 生成逐 DUT 工作索引、问题汇总与 DUT/shared README 工作入口。稳定 ID
  与各基线证据保存在同一问题记录，Git 固定迭代；不为每轮新增泛化历史目录。通用要求不
  硬编码具体设计。
- 工作按 DUT＋合同范围认领与验收；suite 只承担维护与运行。负责人、下一步、阻塞和证据
  沿用对应合同正文或关联任务，未知责任人保持待认领。工作索引的接入观察和运行标签统计
  不自动成为合同完成率；跨模块性质写入真实集成 DUT 的合同。
- 安装、编译或定位工具问题：读取 [编译构建经验](../../docs/lessons/build-and-toolchain.md)。实际配置以 `baselines/`、`dependencies/` 和工程 `ucv.json` 为准。
- 修改源码版本或 override：读取 [基线规则](../../docs/baselines.md)，建立完整命名基线，并在根、分组或整个工程引用。
- 接入镜像、internal 源码或旧证据：读取 [本地配置](../../docs/local-configuration.md)，只在 `.ucv/local.json` 保存机器路径。
- 修改验证语义：先查该工程的功能合同与 [经验来源](../../docs/lessons/README.md)；构建成功不能替代用例判定。
- 功能点、实现关联及未证明范围沿用既有规格正文；真实缺陷进入 `docs/bugs/`，配置、
  观察和集成边界留在规格中。工程根的 `verification_plan.json` 已删除，不恢复或改名
  重建；历史报告、日期记录与哈希清单中的旧提及保留原字节。

## 构建和回归

从根目录使用以下入口，按当前任务选择需要的阶段和集合。下面是 **BPU/MainBTB 示例**；
当前默认基线 `public-292ba8ef6` 已登记锁定 release（`xiangshan-292ba8ef6`），
默认走 release 路线，不需要 Java 17：

```sh
./scripts/ucv setup --jobs 2
.venv/bin/ucv doctor bpu --stage rtl
./scripts/ucv prepare bpu --dut mbtb
.venv/bin/ucv doctor bpu --stage run
.venv/bin/ucv build bpu --dut mbtb --jobs 2
.venv/bin/ucv run bpu --dut mbtb --workers 1 -- testbenches/mbtb/tests/testcase/test_reset.py::test_reset_completes_before_cold_lookup
.venv/bin/ucv report
```

需要从 Chisel 生成时改用 `setup --profile full`、`doctor --stage generate` 和
`prepare --rtl-source source`（需 Java 17）；Linux aarch64 与 macOS x86_64 没有该版本发布的 firtool，
需用 release 或自备 firtool。macOS aarch64 自动获取原生 firtool。见
[Linux ARM 主机准备](../../docs/how-to/linux-arm-host.md)和 [macOS 主机准备](../../docs/how-to/macos-host.md)。

`--jobs` 和 `--workers` 按宿主资源及任务范围选择；`run` 的 `--` 后传 pytest 选择条件。每次回归使用新结果目录。公开集合统一验收启用严格基线检查；当前 `full` 含 internal VAGQ，混合基线会被该检查拒绝。

本机完整生成使用 `setup --profile full` 和 `prepare --rtl-source source`；默认 auto
只复用核验过的本机生成或下载锁定 release，无匹配包时明确报错。release 导入写
`release.json`，不伪造生成收据。新用户逐步操作见[BPU 教程](../../docs/tutorials/bpu-first-ut.md)。

保持“完整香山 DefaultConfig → RTL → DUT 闭包 → Picker → UT”的链路。各工程按实际优化后端口适配；不添加单 DUT 的源码/配置 override 或 BPU 独立生成入口。缓存中的生成、闭包和构建凭据保存实际命令及哈希；出现不一致先定位输入，避免直接修改生成物绕过校验。

## 验证框架：toffee

所有工程的验证代码运行在 `uc-toffee` 上（导入名 `toffee`）。写 driver、monitor、agent
或新建工程前，先确认框架已提供什么；工程侧重复实现会丢掉框架已有的接受事件、丢拍
报错和原生覆盖自动收集。分层方式见
[验证包 driver/monitor 分层](../execution/package-layout.md)。

| 名称 | 含义 |
|---|---|
| `uc-toffee` | PyPI 分发名（导入名 `toffee`）；版本锁在 `dependencies/versions.json` 与 `dependencies/python.txt` |
| `toffee` | 导入名，例如 `from toffee import Execution, ClockCycles` |
| `XS-MLVP/toffee` | 源码与文档仓库；当前锁定 `v2.4.0`，`main` 是 Toffee 2，`master` 保留 Toffee Legacy |
| `XReactor` | 框架旧名；序列化的 `xreactor-*` 格式 ID 为兼容保留，不是另一套框架 |

锁定的完整源码检出在 `.tools/sources/toffee`，含 `docs/` 用户手册和 `examples/`。
`ucv` 在运行前校验安装包与该检出逐文件一致，因此读这里的文档和示例就是读当前框架：

```sh
ls .tools/sources/toffee/docs/zh/guides
sed -n 1,60p .tools/sources/toffee/docs/zh/guides/drivers.md
sed -n 1,60p .tools/sources/toffee/docs/zh/guides/monitors.md
.venv/bin/python -c "import toffee; print([n for n in dir(toffee) if n[0].isupper()])"
```

运行入口是 `toffee run`（`ucv run` 内部调用），pytest 插件为 `toffee._pytest_plugin`，
UNCERTAIN 插件为 `toffee._pytest_outcomes`，选项形如 `--toffee-output`、
`--toffee-native-coverage-tool`，覆盖标记为 `toffee_functional_coverage`。

`uc-toffee 2.4.0` 已正式提供 `@pytest.mark.uncertain(reason=..., reference=...)`：正常执行
已有检查，证据不足单列 `U`/`UNCERTAIN`，不计 PASS；真实错误优先，UNCERTAIN 本身不改变
退出码。未发布的本地框架开发仍使用[独立运行环境与源码凭据](../../docs/local-configuration.md#本地-toffee-开发环境)，
不改写公共构建锁或伪造原生重建记录。依赖升级和分发名变化的流程见待审核
[依赖升级与能力核对](../pending/dependency-upgrade-and-capability-audit.md)。

2.4.0 还提供 `toffee init/check` 的工程脚手架与静态检查、统一 RTL coverage 数据模型、
Verilator/VCS/UVS 报告导入和离线报告导航。ucv4xs 仍以 schema2 和 `ucv check` 为仓库结构
门禁；`toffee check` 可用于组件层补充检查，不能代替模块关联、基线和 suite 配方验收。

框架当前不支持、需要在工程侧补齐的能力。落地时在工程 `docs/` 写明原因、行为差异和
关闭条件，不要把自建版本当成框架等价物：

- **每拍合同谓词（不变量）监视器。** 框架只有事务 monitor。生成 RTL 去掉 `$fatal`
  后，需要工程侧补被动不变量检查，并说明它代替了哪些断言、遗漏什么。
- **monitor 的非消费式快照。** `SamplingMonitor` 只有 `await recv()`，没有 `peek()`；
  “走 N 拍后读当前状态”的用例要自行适配，注意不能因此绕过 monitor 的采样规则。
- **Picker 包加载器。** `InitClock`、`GetInternalSignal`、输入清零等步骤没有独立 API，
  现有写法见 `.tools/sources/toffee/examples/integration/e203/e203_toffee_env.py`。
- **工程有效覆盖口径。** 2.4.0 可归一化并展示 simulator 提供的 line、branch、toggle、
  condition 和 FSM 等原始数据，但不替项目决定 DUT 闭包范围、生成 wrapper 排除项、
  justified 点、有效分母或验收门槛。工程自建审计必须同时保留原始计数、工具输入和处置
  依据，不能只发布调整后的百分比。

升级框架时同时更新 `.tools/sources/toffee` 检出、`dependencies/versions.json` 和
`dependencies/python.txt`；三者不同步会在运行前被哈希校验拒绝。

## 修改工程与公共工具

### UCAgent 产物增量接入

已有 ToffeeUT 结果补测时，沿用原任务的规格、稳定功能 ID 和签名历史，从当前未完成阶段
恢复。先区分源码变化、纯路径变化和缺少实际执行：用原收据、源码哈希及受管 impact/preflight
判断哪些节点仍有效。路径迁移不修改原收据；不能将旧路径结果签成新仓库运行。源码改变后，
按实际影响补测，稳定后再发布当前完整选择的结果，不靠反复全量运行代替补缺。

发布 UCAgent ToffeeUT 全量前，在任务已有 `ut_project/docs/reviews/` 审阅文档中
用确切的 `results/<run-id>` 引用保留必要的旧签名定向、失败和中止原件。
工具可能清理未引用的旧运行目录，阶段日志中的引用不参与这项保留检查。
若已清理，优先核查同任务快照，按原目录恢复并验签，区分历史证据与当前验收；
不改签名索引，也不以重跑替换原件。

接入固定使用以下门禁；完成与否分别记录，不能由工作流终止状态推断：

1. 记录来源任务、阶段、run、签名、源码和构建哈希，以及真实失败、未完成项和覆盖目标。
   历史证据保留原字节；简短映射和哈希索引放工程已有 `manifest/`，完整结果留在忽略目录。
2. 按事务、env、model、checker、coverage、tests 六职责迁移最小差异。保留仓库包导入、
   fixture 注册、`ucv.runtime` 原生加载和标准 Toffee backend；任务私有 conftest、配置、
   native 包及工作目录不整体复制。功能 testcase 不装配 driver/monitor 或访问 DUT 引脚。
3. 将任务私有依据链接映射到工程现有设计/验证规格，保留来源版本与依据等级。实际采样、
   独立比较、逐 UID 完成和功能命中分别核对；条件性设计特征不升级为产品合同。
4. 执行 `ucv check <suite>`、`ucv modules check`、选定 DUT 的 collect-only 和相关布局检查。
   用 `doctor --stage run --require-unified-baseline` 核对基线和依赖；有构建输入变化时重新构建，
   无变化时可由 `ucv build <suite> --dut <dut>` 校验并复用受管缓存。
5. 在仓库实际 schema2 DUT 上用新结果目录运行 smoke、受影响用例及稳定全量，保留 seed、
   nodeid、构建身份、真实判定、原始 native 数据和逐组功能覆盖；用 `ucv report <directory>`
   汇总。补测选择已完整包含于稳定全量时，不为重复数字再次运行同一批节点。
6. 在原规格和唯一来源清单更新仓库验收结果。同 DUT 的初始任务、失败/取消尝试和后续增量
   合并到同一谱系，节点保留/迁移只在该清单登记；不并列保留第二套实现、主规格或发布清单。
   分别给出结构接入、build/smoke/regression、RTL 覆盖门槛、各功能组目标及产品合同结论；
   剩余 OPEN、缺失观察或功能零点维持未完成。
7. DUT 准备合并时，在 `workspace.json` 登记唯一 `source_manifest`，将 binding 标为实际
   `implemented` 基线后执行 `ucv accept <suite> --dut <dut>`。门检必须列出 schema2 实现树、
   设计主规格、验证主规格和来源清单的 SHA-256；它认证产物完整性和来源一致性，不把
   `semantic_verdict`、硬件正确性或系统签核自动升级为 PASS。

恢复遇到 budget checkpoint 时只追加已获授权的预算；等待新合同与执行中断分别处理。
仅当问题已定位为确定工具 bug 时修改工具源码，不以跳过 Checker、删除分箱或修改签名
解决等待状态。

新增工程/DUT 使用 `ucv init --module-id <id>`。新工程使用 workspace schema2，每个新 DUT 独立生成 `testbenches/<dut>/`
下的环境、事务、测试与 README，规格和问题保留工程 docs。现有工程的统一布局与
适用范围见[统一目录规范](../../docs/reference/module-layout.md#schema-版本与本轮范围)。
`ucv docs --write` 更新 DUT 与已有 shared 的独立入口，`ucv check` 按 schema 强制校验。
schema2 导入名为 `suites.<group>.<suite>.testbenches.<testbench>`；工程根保持 Python 包与唯一 pytest 根。
每个 DUT 配方声明真实 RTL top 和 Python 导出类。领域模型与检查器留在工程中，公共层
负责路径、基线、调度和报告。DUT 顶层的集成模型和用例归该 DUT；`workspace.json` 的
`duts.<name>.module_id` 关联管理身份，`testbench` 关联实际实现，`info` 同时显示两者。
schema2 每个 DUT 独占 testbench 和测试根，同族也保持独立；真正复用按职责提取到 shared。
schema2 配方 `tests` 为 `["testbenches"]`，`pytest.ini` 使用 `testpaths = testbenches`。
工程根、实现包层与集中资料层级按规范使用封闭白名单，检查实际磁盘条目及类型，
不忽略空目录、旧缓存目录或隐藏目录。固定层级的符号链接仅允许工程根 `XiangShan`；
`dut/rtl/results` 为工具管理的本地产物位置。`ucv init` 给已有工程增加 DUT 前也检查
布局，违规时不写入新骨架。清理残留先核对活动占用，保留归档路径与哈希清单，再执行
`ucv check all`；不通过新增例外目录绕过约束。

`testbenches/shared/` 只放实际跨 DUT 共享的组件，与 DUT 同用 env、transactions、model、
checker、coverage、tests 六职责且同名同义。tests 为目录，其余按需选文件或同名包；
不造空壳。shared 是保留名，无独立 DUT/top/本地原生库；实现不得反向导入具体 DUT 或
工程 tools，shared/tests 可以检查集成引用。单 DUT 专用内容回归其 DUT。
BPU 的通用绑定/驱动/监视器归 `shared/env/{bundle,driver,monitor}`，loader 登记
`testbenches/shared/env/dut.py`，通用 pytest 插件归 `shared/env/pytest_plugins/`，覆盖与
native/exports/local_guards 支持归 `shared/coverage/`；顶层 plain_sampler、replay、timing
分别归 bpu 的 env/bundle、coverage、tests/scenarios，完整路径见目录规范。

结构检查与语义验收分开：fixtures/pytest 插件在工程唯一 `conftest.py` 显式注册。
DUT 专用 fixture 与参数生成放 `testbenches/<testbench>/tests/fixtures.py` 或 tests 内插件，
离线汇总与审计命令放 tools；用例与自检分别归所属 DUT 或 shared 的 tests。
共享插件 `ucv.pytest_selftest` 提供自检分类。物理映射归 DUT 的 ports/bundle 层，只有确实
跨 DUT 共享时才进入 shared 的相应职责；不创建 common/pins.py。P.p_* / P.io(...) 只是旧接口
兼容别名，不是事务抽象，不能用消除 io_* 字面量证明迁移完成。事务 API、采样/所有权和
独立 checker 仍须按[正式分层方法](../execution/package-layout.md)逐项验收。
待审核的[迁移边界复核](../pending/pin-schema-and-suite-migration.md)记录本轮反例。

变更构建语义时同步缓存身份。公共工具或工具补丁变更运行根 `tests/`；工程语义变更运行相关用例与必要对照。文档和配置查看只做相应检查，不默认重跑各工程全量仿真。

修改验证语义（增删类别、改期望、补观测点）时，同时更新工程内的
**指令/事务来源映射**与**类别 × 响应结果域矩阵**，并跑该矩阵的可执行自检；
矩阵或来源映射缺行、`gap` 没有"缺什么 + 怎么补"，按未完成处理，不算覆盖提升。
LSQ 的实例见 [指令映射](../../suites/memblock/lsq/docs/spec/design/contracts/instruction-source-mapping.md)、
[kind × outcome 矩阵](../../suites/memblock/lsq/docs/spec/design/contracts/kind-outcome-matrix.md)与
`suites/memblock/lsq/testbenches/lsq_wrapper/coverage/function_points.py` +
`suites/memblock/lsq/testbenches/lsq_wrapper/tests/meta/test_function_points.py`。

**读字段时三层分开，不要用实现当规格。** 语义与期望答案只从 ISA/协议/接口合同来；
设计意图（状态机有哪些态、字段想表达什么）从 Scala 读；能驱动/能观测的端口面从生成
RTL/Picker 读。每读一个字段同时回答"规格要求 / 源码谁写 / 生成端口在不在"，第三问为
"否"必须判定为"被裁剪且有理由"或"未驱动（缺陷）"。注意生成阶段会丢弃 verification
layer（`--default-layer-specialization=disable` 后 `.sv` 里 `$fatal` 可能为 0），所以
源码里的 `assert` 不能指望被 DTU 触发。方法见
[观察点精度](../design/observation-precision.md#三个来源各管一段先分清再看字段)，
LSQ 的机械对账见 `suites/memblock/lsq/tools/audit_scala_rtl_fields.py`
（`--report` 分诊、`--strict` 校验
[`manifest/critical-fields.json`](../../suites/memblock/lsq/manifest/critical-fields.json)）。

```sh
python3.12 scripts/audit-assets.py
.venv/bin/python -m pytest -q tests
.venv/bin/python scripts/audit-suite-layout.py --strict
.venv/bin/python scripts/audit-skills.py --strict --check-framework
```

`audit-suite-layout.py --strict` 只检查结构接线。加 `--require-transaction-boundary`
会报告仍在用例中使用引脚字段/别名的工程；当前存在真实未迁移项，不能为了全绿关闭该检查。

分别报告实际执行的构建/冒烟、功能判定和覆盖缺口；缺少依赖、未执行和历史结果均明确说明。真实失败按原判定保留，不用修改模型对齐 RTL 或扩大 XFAIL 来取得通过。

## 发布生成 RTL 包

需要对外提供某基线的 RTL 时，发布的是**该 commit 的完整香山**，不是某个模块的闭包；
模块级 UT 结论只是这份 RTL 的一条验证记录，不改变包的范围。

1. 用 `ucv prepare --rtl-source source` 生成的整芯片缓存（`.cache/generated/<key>/rtl`）作为来源，不要
   从 DUT 闭包拼装。核对 `generation.json` 的 baseline commit 与生成命令。
   `scripts/publish-rtl-release.py <baseline>` 完成第 2–5 步的暂存、参数文件、README、
   `SHA256SUMS` 与 `tar.gz`，并拒绝 filelist 与实际文件不一致的缓存；它不联网、
   不 lint、不上传。
2. 打包 `*.sv`、`*.v` 和 **firtool 自带的 `filelist.f`**。`filelist.f` 是权威编译入口
   （依赖顺序，顶层在末行），不要用 `*.sv` 通配替代；也不要手改它——部分条目带 `./`
   前缀，改成裸名会与上游产物失去可比性，需要时另附说明而不是替换原文件。
3. 附 `BUILD-PARAMETERS.json`（commit、递归子模块数、design、chisel/firtool 参数、
   工具版本、`generation.json` 里的完整命令）、上游许可全文、逐文件 `SHA256SUMS`
   和一份说明用法的 README。
4. 在 README 和参数文件里如实写明两类边界，缺一项都会误导使用者：
   - **断言**：`--default-layer-specialization=disable` 会丢弃 Chisel 的
     verification layer，`.fir` 里有断言而 `.sv` 里 `$fatal` 为 0。需要不变量检查时
     由 testbench 提供。
   - **difftest**：`DiffExt*.v` 由 `` `ifdef DIFFTEST `` 保护；不定义该宏时可独立编译，
     定义时需另供 `DifftestMacros.svh` 与 difftest C++ 库。
5. 记录与上游 `make verilog` 的关系。`ucv` 复刻其默认参数但直接调 mill，产物内容相同，
   差别是缺少 Makefile 附加的 `// <commit>`、`// <git diff>` 注释头。`$fatal` →
   `xs_assert_v2` 的 sed 只存在于 `make sim-verilog` 规则，不要归到 `make verilog`。
6. 验证后再发布：解压副本执行 `sha256sum -c`，并用
   `verilator --lint-only -Wno-fatal -f filelist.f --top-module XSTop -I.` 确认可编译；
   发布后重新下载，比对压缩包 SHA-256 与逐文件校验和。
7. tag 与 release 以香山 commit 命名（如 `xiangshan-a0c2a26cb`、`xiangshan-e716c7658`，
   取 commit 前 9 位，与基线名后缀一致），不要用 ucv4xs 自身版本号，避免与仓库版本混淆。
   正文说明包是什么即可；模块级 PASS/FAIL 留在 `docs/status.md` 和对应工程文档，
   不写成这份 RTL 的属性。上传时同时提供 `<package>.tar.gz.sha256`。
8. 发布后把 `url`、压缩包 `sha256` 与 `digest(baseline)` 的 `baseline_sha256` 写入
   `baselines/rtl-releases.json`，再用 `ucv doctor <suite> --stage rtl` 与一次
   `ucv prepare` 确认导入成功；`fetch_release` 会重新核对压缩包和逐文件哈希。

## 产物与经验

Git 中保留配方、锁定版本、补丁、验证代码和经验。`.cache/`、`results/`、`.history/`、本地环境和 internal 证据按 [维护约定](../../docs/maintenance.md) 管理。按任务授权回收文件时核对活动状态和用途，记录删除清单；此 skill 本身不授权额外删除或远端写入。

新增构建或验证经验链接到 [经验总入口](../../docs/lessons/README.md)，保留原问题、修正依据和实际检查证据。历史日期与适用基线沿用原含义。
