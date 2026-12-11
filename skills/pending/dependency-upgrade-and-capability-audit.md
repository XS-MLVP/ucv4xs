---
name: dependency-upgrade-and-capability-audit
description: 升级项目虚拟环境与锁定依赖，处理 Python 分发名变化、源码补丁和原生 ABI 校验，并确认框架实际提供的能力。适用于依赖落后、需要引入新框架能力或核对环境是否可复现时。
---

# 依赖升级与能力核对（待审核）

## 何时使用、准备什么

- 虚拟环境的框架版本落后于上游发布版；
- 需要确认某个能力（例如 UNCERTAIN、Agent、覆盖统计）是否真的由框架提供；
- 上游把 Python 分发名改了（`pytoffee` → `uc-toffee`、`xspcomm` → `uc-xcomm`）；
- 原生构建缓存身份会因为工具版本变化而变化，需要提前说明重建范围。

准备：可用的网络或镜像、仓库根目录、`.venv`、`.tools/sources/`、以及一次新的结果目录。
先记录当前事实，不要先改锁：

```sh
.venv/bin/python -m pip freeze > /tmp/venv-before.txt
git -C .tools/sources/toffee log -1 --format='%H %d %s'
git -C .tools/sources/xcomm log -1 --format='%H %d %s'
cat dependencies/versions.json
```

## 第一步：确认上游版本与分发名

查 PyPI 和源码 tag，不要只看 `pip list`：

```sh
.venv/bin/python -m pip index versions uc-toffee
.venv/bin/python -m pip index versions uc-xcomm
git -C .tools/sources/toffee ls-remote --tags origin | tail -20
git -C .tools/sources/xcomm ls-remote --tags origin | tail -20
```

当前锁定事实：`uc-toffee 2.4.0`（tag `v2.4.0`，commit
`6fd6e3568af8645f42c28597a3045e8c35b5c84a`）与 `uc-xcomm 2.0.2`（tag
`v2.0.2`，commit `cadf7dbf2b4e1985206c347d0109f95629533852`）；xcomm 保持
`native_abi=6`、`coverage_protocol=5`。分发名和导入名不同：安装名是
`uc-toffee`/`uc-xcomm`，导入名仍是 `toffee`/`xspcomm`。UNCERTAIN、工程静态检查、
统一 RTL coverage 数据模型和离线报告均来自正式发布版，不需要开发运行环境。

## 第二步：更新锁，而不是先装包

同时更新：

- `dependencies/versions.json`：完整 commit、`distribution`、`package_version`、
  `native_abi`、`coverage_protocol`、补丁清单与哈希；
- `dependencies/python.txt`：基础测试与构建依赖，按 `pyproject.toml` 的约束选择
  最高兼容版本（例如 `setuptools-scm` 若上游要求 `<10`，不能盲升到 10）；
- `.tools/sources/<name>`：精确检出到锁定的 commit；有补丁时先确认补丁能在新版本上
  `git apply --check`，再让 `ucv setup` 应用并写入 `.ucv-patches.json`。

原生 DUT 的缓存身份包含工具锁。升级工具后，已有 DUT 构建可能全部需要重建；这必须在
记录中说明，不能把旧 DUT 的 PASS 当成新工具链的 PASS。若升级只影响运行时且不影响
生成/构建，才考虑调整缓存身份；调整本身要有独立理由和验证。

### 恢复已发布检出时的宿主适配

拉取已有版本锁后安装环境，直接以该检出的清单为目标；这与选择上游新版本是两种任务，
不需要为解决本机安装问题再改依赖锁。上面的 2.1.0 / ABI 3 为历史升级示例，当前版本
从 `dependencies/versions.json` 读取。

- 在运行完整安装前，核对实际命中的 Python、CMake、编译器和标准库。`command -v`
  找不到 Python 3.12，不代表本机没有其它显式安装；`c++ --version` 通过也不证明能
  编译、链接所需的 C++20 与 LTO。以锁定依赖的构建要求检查头文件、链接器及运行库。
- 使用已有 Clang 时同时确认匹配的 LTO 链接支持。缺 `LLVMgold.so` 的错误可以通过匹配
  的 LLD 与显式链接参数解决；先验证实际链接，不能靠关闭源码检查或修改成功收据绕过。
  CMake 使用 `CXX`，独立自检也可能直接调用 `c++`；两条入口应使用兼容的 C++ 标准库，
  否则会把宿主 ABI 混用误判为工具或 DUT 缺陷。标准库选择还应覆盖实际链接命令；
  例如 Verilator 的可执行文件链接使用 `LDFLAGS`，不会自动带入 `CXXFLAGS`。
- 本机编译器路径、链接参数和代理放在忽略的本地配置或环境脚本；新增的宿主工具安装在
  项目 `.tools/`，保留版本、来源和下载哈希。不要把个人路径写入公共配方或 skill。
- 传输失败按日志修复连接后重试，仍检出清单中的精确 commit；例如 HTTP/2 中断可在
  本次命令中试用 HTTP/1.1。不能用另一个版本、缺失子依赖或不完整下载替代成功安装。

先确认 `ucv setup` 完成，包括项目的可编辑安装和原生工具安装，再执行依赖这些产物的
根测试与 `doctor --stage run`。提前运行得到的缺包、缺 Picker 和 SKIP 保留为环境未完成
的记录，安装完成后另存复验结果。结构检查、API 存在、原生构建/冒烟和功能回归分别报告；
缺少模块分工时可选择一个明确标为环境探针的小 DUT，不据此认领模块或签核工程。

构建/步进冒烟成功后，仍应检查原生事件路径。Clang/libc++ 下曾出现两套 SWIG 绑定各自
迭代正常、同进程加载后却因未捕获 `swig::stop_iteration` 中止的宿主问题；原生回溯显示
抛出端与捕获端属于不同扩展。先保留两套绑定的独立/联合空容器、非空容器及
`StopIteration` 对照，再核对动态库符号与异常 RTTI 的可见性。本机通过在加载 DUT 前
将已安装 xcomm 扩展以 `RTLD_GLOBAL` 提升可见性恢复这些对照；该适配仅在忽略的
本地启动脚本中启用，记录脚本哈希并另跑功能用例与公共自检，不自动推广为所有宿主的
通用修复。不要改为按长度索引、吞掉异常、改 RTL 或修改期望来掩盖原生迭代失败。

无时钟 DUT 还应区分两个表面相近的错误：`XTrigger must be awaited inside an
active Execution` 是在未激活 reactor 时进入依赖它的 driver，不是原生崩溃；
`backend._convert_native_result → SWIG __next__ → SIGABRT` 则发生在原生
事件结果转换路径。先用原始 trace 和独立小探针定位，不用已通过的 Bundle
绑定冒烟替代原生稳定窗测试。若该叶级本身没有时钟，且精确导出已支持
`RefreshComb`，可在验证侧选择不依赖该原生事件迭代的组合 settle 方式；
同步采集同一稳定窗，且仍需一份完整输入和输出快照、独占写端和检查后采样。
用真实 DUT 正例加过时输出/过时快照的反例验证比较链。该路径不证明 native
事件 ABI 已修复，也不适用于需要真实时钟或原生阶段次序的用例；不得伪造
事件、削弱预期或把环境自检计入功能覆盖。

## 第三步：处理分发名与安装接口

升级前先移除旧分发，避免两个发行版同时提供同一个导入包：

```sh
.venv/bin/python -m pip uninstall -y pytoffee xspcomm
.venv/bin/python -m pip install -U -r dependencies/python.txt
./scripts/ucv setup --jobs 2
```

`ucv setup` 需要与新分发名一致：

- setuptools-scm 的版本环境变量按规范化分发名生成，例如
  `SETUPTOOLS_SCM_PRETEND_VERSION_FOR_UC_XCOMM`；
- `.tools` 的 CMake 版本参数使用锁定的 `package_version`，不要再写死旧版本；
- `ucv.runtime` 读取版本时使用 `distribution`，保留旧名只作为显式兼容回退；
- pytest 插件名从 `toffee._outcomes` 更新为 `toffee._pytest_outcomes`。

源码补丁要重新核对，不可因为“版本升了”就假定补丁仍生效。用干净检出验证：

```sh
patch_file="$(pwd)/dependencies/patches/<patch>"
mkdir -p .cache/tmp
tmp=$(mktemp -d .cache/tmp/xcomm-patch-check.XXXXXX)
git -C .tools/sources/xcomm archive <commit> | tar -x -C "$tmp"
git -C "$tmp" init -q
git -C "$tmp" apply --check "$patch_file"
```

## 第四步：核对实际能力，不靠文档猜

```sh
.venv/bin/python -c "import toffee, xspcomm; print(toffee.__file__); print(xspcomm.abi_version(), xspcomm.XTriggerEngine.CoverageVersion())"
.venv/bin/python -c "import toffee; print([n for n in dir(toffee) if not n.startswith('_')])"
.venv/bin/python -c "import importlib.util; print(importlib.util.find_spec('toffee._pytest_outcomes'))"
.venv/bin/python -c "import importlib.metadata as m; print(m.version('uc-toffee'), m.version('uc-xcomm'))"
```

能力核对表（入口存在已核对；不代表对所有 API 的完整行为认证）：

| 能力 | 入口 | 工程侧责任 |
|---|---|---|
| UNCERTAIN 分类与 pytest 显示 | `toffee.outcomes`、`toffee._pytest_outcomes` | 只写声明，不伪造证据；真实 FAIL 优先 |
| Agent + 响应检查 | `toffee.Agent`、`Scoreboard` | 端口绑定、接受条件、参考模型 |
| 单/多周期驱动 | `SyncSingleCycleDriver`、`AsyncSingleCycleDriver`、`SyncMultiCycleDriver`、`AsyncDriver` | 协议时序、idle、撤销 |
| 被动采样 | `SamplingMonitor`、`ReadyValidMonitor` | 有效条件、解码、快照类型 |
| 功能覆盖 | `CoverGroupDef`、`CoverPointDef`、`CrossDef` | 覆盖点语义 |
| 原生行/分支覆盖 | `toffee run` + 原生 collector | 闭包映射与报告口径 |

## 第五步：验收与证据边界

```sh
.venv/bin/python -m pytest -q tests
.venv/bin/ucv list public --require-unified-baseline
.venv/bin/ucv doctor bpu
```

再选一个不依赖原生重建的纯模型用例目录（例如 BPU `testbenches/ubtb/tests/scoreboard`）验证新框架
能收集和执行。需要原生 DUT 时，必须按新缓存身份重建并保留构建/冒烟收据；未重建的
DUT 明确写“未验证”，不能用旧收据补位。

记录：升级前后版本、分发名、commit、补丁哈希、ABI、根测试计数、未重建范围。
