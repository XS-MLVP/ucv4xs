
# LqPAddrModule_1 静态候选审查

本文件在静态审阅基础上完成阶段 16（静态候选动态验证）复核：对照 `ut_project/docs/spec/design/LqPAddrModule_1.md` 与 `ut_project/docs/spec/verification/LqPAddrModule_1.md`，按 `UTProject(action="inspect")` 盘点的 6 份真实 RTL 逐文件核对控制、状态、位宽、组合/时序与接口契约，并逐项核对候选的合法可达性、独立要求与现有原件证据。现有签名全量 `ut_project/results/20261225T145450Z-71d9f60b` 为 27 PASS / 0 FAIL，仅覆盖合法域（`ut_project/transactions.py:105-108,156-159` 在准入边界拒绝越界使能地址与同拍同地址多写）；三个候选均不在合法可动态验证域内或缺少可观察端口，故未安排新的定向仿真、未生成波形或 Bug 占位，处置维持原状。

## 逐源与待确认事项

已盘点来源：`LqPAddrModule_1/LoadQueueRAW.scala`、`LqPAddrModule_1/DelayNWithValid_65.sv`、`LqPAddrModule_1/DelayN_8.sv`、`LqPAddrModule_1/LoadQueueData.scala`、`LqPAddrModule_1/DelayNWithValid_62.sv`、`LqPAddrModule_1/LqPAddrModule_1.sv`。参数与端口按 `LoadQueueRAW.scala:93-103` 与生成端口核对：24 位键、56 槽位、8 bank×7 项、3 写口、2 查询口、写延迟 2 个上升沿、`enableCacheLineCheck=true`。

```yaml
kind: static_review
dut: LqPAddrModule_1
sources:
  - path: LqPAddrModule_1/LoadQueueRAW.scala
    review: >-
      父块实例化与消费接线核对：L93-103 以 gen=UInt(24.W)、numEntries=56、numWrite=3、
      numWBank=8、numWDelay=2、numCamPort=2、enableCacheLineCheck=true、
      paddrOffset=DCacheVWordOffset 实例化 paddrModule。L104 先 paddrModule.io := DontCare，
      随后仅在 needEnqueue(w) && enq.ready 时置 io.wen(w)=true 并驱动合法 enqIndex 0..55 的
      waddr/wdata（L137-175）；未使能写口保持 wen=false，payload 可为任意值，与 CAM-HOLD 一致。
      L305-308 用 RegEnable 驱动两个 violation 查询口。allocated/datavalid/robIdx 过滤与最老
      选择（L311-323）、redirect/revoke 属父层责任（OBS-PARENT），不列为该 DUT 的缺陷候选。
      genPartialPAddr（L62-64）取 paddr[DCacheVWordOffset+23:paddrOffset]，paddrOffset 与
      DCacheVWordOffset 相等，生成 24 位键；物理地址 hash 编码算法仍由父层承接，本层不证明。
  - path: LqPAddrModule_1/DelayNWithValid_65.sv
    review: >-
      24 位寄存器仅在 io_in_valid 为真时更新（L53-57），无复位，输出直接回送 io_out_bits；
      对应写数据流水 DelayNWithValid(depth=numWDelay-1=1)。每 bank×写口各一份实例，数据宽度
      与 io_wdata_0..2 的 24 位一致；写使能与 bank 地址译码的对齐在 LqPAddrModule_1.sv 的
      sx_entryWriteEnVec 中核对。静态检查未发现位宽裁剪或单独时序异常。
  - path: LqPAddrModule_1/DelayN_8.sv
    review: >-
      1 位单寄存器无条件延迟（L52-54，REG <= io_in），无复位/使能；对应
      LoadQueueData.scala:96 的 DelayN(depth=1)。在 LqPAddrModule_1.sv 中用于每个 bank×写口
      的写使能流水（如 L1017-1031），与 bank 地址译码、写数据同为 1 级流水，对齐到 data_*
      寄存器的第 2 个上升沿生效。静态检查未发现位宽裁剪或单独时序异常。
  - path: LqPAddrModule_1/LoadQueueData.scala
    review: >-
      核对 LqRawDataModule 端口、写通路与冲突断言（L32-133）及 LqPAddrModule 的 CAM 比较
      （L136-181）。写通路按 bank 切片 7 位 one-hot 译码、DelayNWithValid 地址/数据与 DelayN
      使能，entry 写使能为 bank 使能与对应译码位的与，数据经 Mux1H 选择。CAM 比较在
      needCacheLineCheck 分支按 cacheLineOffset=DCacheLineOffset-paddrOffset 比较高位段与低段，
      checkLine=1 时忽略低段；与生成 RTL 的 [23:2]/[1:0] 位段一致。L128-132 的写冲突断言
      在生成 RTL 中未保留（LqPAddrModule_1.sv 全文无 assert），见 S-MULTIWRITE-OR。L43-45 与
      L55-59 的 ren/raddr/rdata、releaseMdata/releaseMmask/releaseViolationMdata/
      releaseViolationMmask 在生成端口被裁剪，见 S-TRIM-READ-RELEASE；同步读经 RegEnable 的
      功能在本实例无端口可观察，保持未证明而非不适用。
  - path: LqPAddrModule_1/DelayNWithValid_62.sv
    review: >-
      7 位寄存器仅在 io_in_valid 为真时更新（L53-57），无复位；对应 bank 地址译码流水
      DelayNWithValid(depth=1)。生成 RTL 将 io_in_valid 接 io_wen_w 而非 bank 写使能：当
      io_wen=1 但地址不在本 bank 时捕获全 0；当 io_wen=0 时保持旧值，而对应 bank 的 DelayN_8
      使能已置 0，因此不会产生误写。位宽 7 与每 bank 7 项一致；静态检查未发现单独缺陷。
  - path: LqPAddrModule_1/LqPAddrModule_1.sv
    review: >-
      逐项核对端口清单（L46-173）、64 位 one-hot 写译码（L303-305）、8 bank 切片实例
      （L999-1406）、data_0..55 写入 always 块（L642-923）与组合查询（L1407-1742）。bank 切片
      [6:0]、[13:7]、[20:14]、[27:21]、[34:28]、[41:35]、[48:42]、[55:49] 对应 0..55，bank7
      取 [55:49]；3 写口各配 7 位 bank 地址译码、1 位 bank 写使能与 24 位写数据 DelayN 流水，
      加 data_* 寄存器形成 numWDelay=2（输入在上升沿 N 采样，N+1 后新键参与组合查询）。
      查询为 (io_violationMdata_p[23:2]==data_j[23:2]) & (io_violationCheckLine_p |
      io_violationMdata_p[1:0]==data_j[1:0])，两个查询口分别使用自己的 mdata/checkLine，
      输出 2×56 位完整 mask，无 valid/ready 握手。data_* 与 DelayN 寄存器无复位，仅
      ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT 初始化（L924-998），初值未定义属 OBS-RESET。
      静态发现候选 S-MULTIWRITE-OR（L643 附近）与 S-OOB-DROP（L303 等）；其余合法域路径的
      控制、位宽与相位未发现可疑偏差。
candidates:
  - id: S-MULTIWRITE-OR
    source: LqPAddrModule_1/LqPAddrModule_1.sv
    line: 643
    hypothesis: >-
      同一上升沿多个使能写口指向同一槽位时，data_* 的更新条件为多路写使能的或，数据为多路
      写数据的按位或（L643-647 等，非优先级选择或冲突拒绝）；源码 LoadQueueData.scala:128-132
      的冲突断言未在生成 RTL 保留，非法输入不会被断言捕获。
    status: out-of-domain
    evidence: >-
      阶段 16 复核（2026-12-25）：重新核对 `LqPAddrModule_1.sv:642-647` 的 data_* 写入条件与按位或
      数据选择、`LoadQueueData.scala:128-132` 的源码冲突断言以及 `LqPAddrModule_1.sv` 全文无 assert，
      假设机制成立。但合法触发条件在当前合同下不存在：设计规格 CAM-ILLEGAL（basis=open）与
      OBS-ILLEGAL 将同拍同地址多写列为非法域且无独立判据，源码断言只证明设计者视其为非法，不给出
      优先级语义；`ut_project/transactions.py:156-159` 在准入边界拒绝同拍重复使能地址，现有签名
      全量 `results/20261225T145450Z-71d9f60b`（27 PASS / 0 FAIL）不含该非法域激励，不能作为该候选
      的动态确认或反证。本阶段未做动态运行，不能声称 RTL 缺陷。后续实验：设计 owner 确认冲突语义后，
      用两个使能写口同址（如数据 24'h0F0F0F 与 24'hF0F0F0）做有界诊断探针，检查槽位键是否为按位或
      24'hFFFFFF，仅作诊断不纳入正常功能 PASS。承接方：设计 owner / CAM-ILLEGAL。
  - id: S-OOB-DROP
    source: LqPAddrModule_1/LqPAddrModule_1.sv
    line: 303
    hypothesis: >-
      io_waddr_i 取 56..63 时 writeAddrDec 的 64 位 one-hot 置位在 [63:56]，而 8 个 bank 只取
      [55:49] 等 [bank*7+6:bank*7] 切片（如 L1019、L1376），所有 bank 写使能为 0，越界写被
      静默丢弃且无越界标志或报错。
    status: out-of-domain
    evidence: >-
      阶段 16 复核（2026-12-25）：重新核对 `LqPAddrModule_1.sv:303-305` 的 64 位 one-hot 译码与
      bank 切片 `[6:0]`..`[55:49]`（如 L1019、L1376），56..63 置位落在未使用位 [63:56]，假设机制
      成立。合法写域 0..55 由设计规格端口表与 CAM-WRITE 前提约定；越界 56..63 语义为 open
      （CAM-ILLEGAL/OBS-ILLEGAL），不能把 RTL 丢弃现象当作规格；`ut_project/transactions.py:105-108`
      在准入边界拒绝越界使能写地址，现有签名全量 `results/20261225T145450Z-71d9f60b`（27 PASS /
      0 FAIL）不含越界激励，不能作为动态确认或反证。本阶段未做动态运行。后续实验：owner 确认越界
      合同后，在 56..63 做有界探针并查询全池确认是否应忽略或报错；当前不纳入正常功能场景。
      承接方：设计 owner / CAM-ILLEGAL。
  - id: S-TRIM-READ-RELEASE
    source: LqPAddrModule_1/LoadQueueData.scala
    line: 43
    hypothesis: >-
      源码接口声明 ren/raddr/rdata（L43-45）与 releaseMdata/releaseMmask/
      releaseViolationMdata/releaseViolationMmask（L55-59），但生成模块
      LqPAddrModule_1.sv:46-173 端口清单无这些字段，同步读与 release 查询路径在本实例不可
      驱动或观察。
    status: unconfirmed
    evidence: >-
      阶段 16 复核（2026-12-25）：重新核对 `LoadQueueData.scala:43-45,55-59` 的 ren/raddr/rdata 与
      releaseMdata/releaseMmask/releaseViolationMdata/releaseViolationMmask 声明、生成模块
      `LqPAddrModule_1.sv:46-173` 端口清单确认无这些字段、`LoadQueueRAW.scala:104` 对
      paddrModule.io := DontCare 且 L137-175、L305-308 仅驱动写口与 violation 查询口；本实例无
      read/release 消费者且无对应端口可驱动或观察，因此无法在本 DUT 做动态实验。缺失证据：设计
      owner 对生成裁剪的依据（或上层独立读取观察路径）；不能据端口现状认定不适用或已验证。
      后续实验/关闭条件：取得 owner 裁剪说明，或在上层提供独立读取观察路径后验证；当前保留
      未证明（OBS-READ/OBS-RELEASE）。承接方：设计 owner / 上层。
```

## 动态复核记录

- **现有原件核对**：`UTProject(action="runs")` 指向当前签名全量 `results/20261225T145450Z-71d9f60b`；其 `manifest.json` 为 `state=committed`、`pytest_exitstatus=0`、`tests.PASS=27`、`uncertain=[]`，`cases.json` 无 FAIL/ERROR，功能覆盖 7 组。该全量仅使用合法激励（`ut_project/transactions.py:105-108,156-159` 在准入边界拒绝越界使能地址与同拍同地址多写；`ut_project/tests/test_scenario_templates.py:22-23` 声明 S-ILLEGAL-OOB/S-ILLEGAL-MULTIWRITE 保持 deferred），不覆盖三个静态候选的非法域或已裁剪端口，因此既不能确认候选，也不能给出 `ruled-out` 反证。
- **S-MULTIWRITE-OR / S-OOB-DROP**：静态机制与源行核对成立；两者触发条件属 CAM-ILLEGAL（basis=open）/OBS-ILLEGAL 非法域，缺少独立要求与期望判据，动态探针无法区分“违反合同”与“未定义行为”，故不安排定向仿真，维持 `out-of-domain` 并写明承接方与后续实验。
- **S-TRIM-READ-RELEASE**：生成端口无 read/release 字段且本实例无消费者，当前 DUT 无观察路径，维持 `unconfirmed`；缺失证据为设计 owner 裁剪依据或上层独立观察路径，下一实验需在该证据到位后进行。
- **无 `rtl` 候选**：本阶段没有合法输入下的真实 DUT 失败节点，故无需也不调用 `WaveInfo` 生成失败节点信号窗口，不虚报 `run`/`nodeids`/`waveform_evidence`。

## 后续实验

1. `S-MULTIWRITE-OR`：先向设计 owner 确认同拍同地址多写的冲突语义；确认前不构造正常功能反例。确认后可用两个使能写口同址的有界探针观察目标槽位键是否变为按位或，并保留为诊断证据而非规格 PASS。
2. `S-OOB-DROP`：先确认越界写地址 56..63 的合同（忽略、报错或其他）；确认后用有界探针查询全池，核对是否存在越界副作用。
3. `S-TRIM-READ-RELEASE`：向设计 owner 获取裁剪依据，或在父层/上层建立独立读取观察路径；当前记录为未证明，不把生成端口现状当作不适用。

上述实验均待合法合同与独立判据明确后执行；本文件不预写运行结果、nodeid 或波形证据。

## 边界说明

本任务为 `ut_document_mode=derive`、`documents={}`，设计规格与验证规格中的行为依据仍为 `inferred`/`open`，没有设计 owner 确认的独立权威规格。因此本静态审阅只给出逐源结论和可证伪候选；`out-of-domain` 项已写明承接范围与独立依据，`unconfirmed` 项保留缺失证据与关闭条件，不宣称任何候选已被动态确认，也不把静态审阅通过等同于硬件验证通过。
