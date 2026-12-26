
# DCacheEccDetect RTL 静态候选审查

## 范围与依据

本次通过 `UTProject(action="inspect")` 确认工程 `ut_project` 的 RTL 盘点为三份来源：
`DCacheEccDetect/DCacheEccDetect.sv`、`DCacheEccDetect/DCacheEcc.scala`、
`DCacheEccDetect/BankedDataArray.scala`。逐文件阅读真实源码，并对照
`ut_project/docs/spec/design/DCacheEccDetect.md` 的端口、责任边界、行为族、要求和观察点，
检查控制、状态、位宽、语义与时序。设计规格当前全部要求为 `inferred` 或 `open`；
`utility.Code`、`dcacheParameters.dataCode` 与 `ucv.json` 未随工作区提供，不能作为独立正确性证明。

本阶段在静态阅读与位级算术核对的基础上完成动态复核：逐项核对候选的合法可达性、
独立要求依据与现有动态原件。当前已签发全量 `results/20261225T112834Z-31991416`
（20 个用例全部 PASS）的 `tests/test_scenario_templates.py::test_class_mutex_invariant`
节点已施加 ≥3 比特翻转样本，可通过 WaveInfo 读取 DUT 端口实际输出；本阶段未新增全量仿真。
S-SYNDROME-HIGH 保持 `unconfirmed`（动态行为与静态推导一致，但缺少权威 ≥3 比特保证域
合同与独立 oracle）；S-LOAD-MASK-UNUSED 归为 `out-of-domain`，承接 `BankedDataArray`
加载流水/`DCacheEccCorrect` 上层消费者合同。没有任何候选被标为 `rtl`，因为不存在针对
已确认 active 要求的真实 DUT 违约证据。

```yaml
kind: static_review
dut: DCacheEccDetect
sources:
  - path: DCacheEccDetect/DCacheEccDetect.sv
    review: >-
      已逐行审阅 1-43 行。端口位宽为 io_encoded[21:0]、io_valid、io_errorMask[15:0]、
      io_correctable、io_uncorrectable，与设计规格端口表一致。第 10-14 行 5 个 syndrome
      奇偶掩码按列位展开后，编码位 0..15 对应 Hamming 位置
      3,5,6,7,9,10,11,12,13,14,15,17,18,19,20,21，编码位 16..20 对应 1,2,4,8,16，编码位
      21 的 syndrome 列为 0，与规格中的 inferred 校验矩阵逐列一致，未发现掩码位错位。
      第 23-31、40-41 行由 ^io_encoded 作为总奇偶、~总奇偶 & |syndrome 作为不可纠正条件，
      correctable 与 uncorrectable 因奇偶条件互斥，io_valid=0 时两分类均被门控清零。
      第 32-39 行 errorMask 在 correctable 为 1 时取
      {OH[21:17],OH[15:9],OH[7:5],OH[3]}，按 OH 的 Hamming 位置升序映射到 16 个数据位，
      单数据位错产生对应 one-hot，校验位/总奇偶位单错（syndrome 1,2,4,8,16 或 0）产生 0；
      io_encoded[15:0]^io_encoded[15:0] 在静态上恒为 0，是生成器对 uncorrected^corrected
      的展开结果，不改变有效掩码。模块无时钟、复位、寄存器或 always 块，全部为连续赋值，
      输出只由当前输入决定。发现一个位于 ≥3 比特/非常规字边界的静态疑点 S-SYNDROME-HIGH。
  - path: DCacheEccDetect/DCacheEcc.scala
    review: >-
      已审阅 1-67 行。DCacheEccResult(21-25 行) 的 errorMask 宽度为 dataBits、correctable/
      uncorrectable 为 Bool；DCacheEccDetect(27-41 行) 端口与生成 RTL 一致。第 36-40 行
      decoded = code.decode(io.encoded)，correctable = valid && decoded.correctable &&
      !decoded.uncorrectable，uncorrectable = valid && decoded.uncorrectable，
      errorMask = Mux(correctable, decoded.uncorrected ^ decoded.corrected, 0) 与生成 RTL
      的分类门控和掩码选择在结构上对应；由于 utility.Code 定义缺失，decoded.correctable、
      decoded.uncorrectable、uncorrected 与 corrected 的精确位级定义无法独立确认，保持
      inferred/open，未发现可仅由本文件证实的控制或位宽错误。DCacheEccCorrect(43-66 行)
      不在生成顶层 DCacheEccDetect 内：tag/tagErrorMask 以 tagEnable 寄存，data 路径直接
      异或 dataErrorMask，注释说明 SRAM 响应已与掩码一同进入 s3；本工作区未提供其实例化，
      时序对齐与消费者连接无法静态闭合，按设计规格责任边界作为上层承接项，不计入本 DUT
      的静态缺陷候选。
  - path: DCacheEccDetect/BankedDataArray.scala
    review: >-
      已审阅 1-1025 行中与 ECC 生产/消费相关的路径。L1BankedDataReadResult(79-88 行) 以
      ecc[5:0] 与 raw_data[15:0] 通过 Cat(ecc, raw_data) 形成 22 位 io_encoded，数据在低位、
      校验在 21:16，位宽与 DUT 输入一致；写侧 getECCFromEncWord(331-338 行) 取编码字高 6 位，
      asECCData(344-350 行) 以 Cat(ecc,data) 组装，且 write_ecc_reg 与 write_data_reg 均用
      io.write.valid 寄存(440-441、637、641、722-723、975-980 行)，写入的 ECC 与数据同拍。
      readline 路径(277-290 行) 对每个 bank 实例化 DCacheEccDetect，encoded=resp(bank).
      asECCData()、valid=EnableDataEcc.B，并将 errorMask/correctable/uncorrectable 三路
      完整写入 DCacheEccResult 后由 io.readline_can_resp 寄存到 readline_ecc，三路观察无裁剪。
      加载路径两处实例化(578-585 与 897-904 行) 的 encoded 来自读返回数据、valid=RegNext
      (read_en/read_enable)，与 SRAM 读返回相位按源码注释和寄存器关系对齐；但两处只读取
      decoder.io.correctable/uncorrectable 到 bank_correctable/bank_uncorrectable，
      未读取 decoder.io.errorMask，registerLoadDataEcc(308-323 行) 也仅导出
      read_correctable_delayed/read_uncorrectable_delayed，形成候选 S-LOAD-MASK-UNUSED。
      另观察到 SramedDataArray 第 619 行 readline_r_div_addr 用 io.readline.valid 作使能，
      而 BankedDataArray 第 935 行用 io.readline.fire；两处为不同缓存类型的互斥实现，且
      Decoupled 协议下 valid&&!ready 时地址应稳定，未作为本 DUT 候选。其余状态与时钟行为
      属于 BankedDataArray 上层流水，不作为纯组合 DUT 的验证义务。
candidates:
  - id: S-SYNDROME-HIGH
    source: DCacheEccDetect/DCacheEccDetect.sv
    line: 31
    hypothesis: >-
      当 io_valid=1 且输入总奇偶为奇（^io_encoded=1）但 5 位 syndrome 落在 22..31 时，
      io_correctable_0 仍为 1，而第 32-38 行只截取 _hammBadBitOH_T 的 [21:17]、[15:9]、
      [7:5]、[3] 位，导致 io_correctable=1 且 io_errorMask=16'h0000；若输入 syndrome 在
      1..21 但来自 ≥3 位翻转，还可能输出错误的 one-hot 掩码。若上游把这类 ≥3 位翻转或
      非常规字纳入“可纠正数据掩码必须为 one-hot”或“必须判不可纠正”的合同，则构成反例；
      在 SECDED 单比特保证域内 syndrome 只能为 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,
      16,17,18,19,20,21，不触发该分支。
    status: unconfirmed
    evidence: >-
      动态复核后保持 unconfirmed。合法可达性：在 SECDED 0/1/2 比特保证域内，奇总奇偶且
      syndrome 落在 22..31 不可能成立——单比特错误 syndrome 只能为 1..21 且总奇偶为奇，
      双比特错误总奇偶为偶——因此该分支只由 ≥3 比特翻转 open 域可达；22 位端口任意组合可
      驱动不等于正常功能期望。现有原件：当前已签发全量 results/20261225T112834Z-31991416
      （20 个用例全部 PASS）中的节点 tests/test_scenario_templates.py::test_class_mutex_invariant
      已以 io_valid=1 施加 0x2AAAAA 与 0x155555；独立编码核对表明 0x2AAAAA 是合法码字
      0x2A02AA（数据 0x02AA）翻转编码位 11、13、15 的 3 比特错（syndrome=23、奇总奇偶），
      0x155555 是 0x050555（数据 0x0555）翻转 12、14、20（syndrome=22、奇总奇偶）。
      WaveInfo（run=results/20261225T112834Z-31991416，waveform=
      results/20261225T112834Z-31991416/waveforms/main/dut-3.fst）t=98 显示
      io_valid=1、io_encoded=1010101010101010101010、io_correctable=1、
      io_uncorrectable=0、io_errorMask=0000000000000000；t=100 对 0101010101010101010101
      同样得到 correctable=1、uncorrectable=0、errorMask=0。该动态观察证实 RTL 实际输出
      与静态推导一致，但属于 R-MULTI-OPEN 的 open 域特征化而非 active 要求反例，不能据此
      标为 rtl，也不以换标签消除残余。缺失证据：设计负责人对 ≥3 比特翻转是否属于保证域
      及分类/掩码期望的权威合同与由此定义的独立 oracle。下一实验：取得合同后将
      S-MULTI-BIT-OPEN 转为 active，用独立 expected 比较该 syndrome≥22 样本与相邻
      0/1/2 比特控制；在此之前保持现状，不新增全量或宣称 PASS/FAIL。
  - id: S-LOAD-MASK-UNUSED
    source: DCacheEccDetect/BankedDataArray.scala
    line: 584
    hypothesis: >-
      加载路径两处 DCacheEccDetect 实例化（第 578-585 与 897-904 行）只把
      decoder.io.correctable/uncorrectable 接入 bank_correctable/bank_uncorrectable，
      decoder.io.errorMask 没有读取者，registerLoadDataEcc(308-323 行) 也只输出
      read_correctable_delayed/read_uncorrectable_delayed；而 readline 路径第 284-288 行
      将 errorMask 完整寄存到 io.readline_ecc。若加载流水需要对单比特数据错误执行数据纠正，
      errorMask 在该边界丢失会使下游无法定位错误数据位，可能与 readline 路径的纠正能力不一致。
    status: out-of-domain
    evidence: >-
      动态复核后归为 out-of-domain（承接上层，不声称系统已排除）。合法可达性：加载路径两处
      实例化（578-585、897-904 行）在 EnableDataEcc 为真且读使能时可达，但两处只读取
      decoder.io.correctable/uncorrectable，未读取 decoder.io.errorMask；readline 路径
      284-288 行完整读取三路并寄存。独立依据与承接：生成顶层 DCacheEccDetect 已完整导出并
      驱动 16 位 io_errorMask（无裁剪），其 active 单错掩码行为已由当前全量
      results/20261225T112834Z-31991416 的 S-SEC-DATA-BIT 96 次三路全字段比较覆盖；设计规格
      责任边界（docs/spec/design/DCacheEccDetect.md#责任边界）明确将数据纠正归 DCacheEccCorrect、
      流水寄存器与消费者接线归 BankedDataArray 上层，工作区中 DCacheEccCorrect 未在生成顶层
      DCacheEccDetect 内且缺其实例化与加载流水消费者合同，因此本 DUT 端口输入输出行为无法
      区分加载路径是否需要 errorMask，属上层接线/消费者合同观察而非本层可达缺陷。承接范围：
      BankedDataArray 加载流水与 DCacheEccCorrect 集成负责人，需提供加载侧 read_resp/
      read_correctable_delayed 消费者合同与实例化并决定是否传递或应用 errorMask。缺失证据：
      上层加载流水消费者合同与 DCacheEccCorrect 实例化；本层无需额外动态实验，已在 active
      掩码场景核对端口输出。下一实验（上层承接后）：在上层/集成层面对单数据位错加载读
      构造合法读返回，核对数据纠正与 errorMask 绑定；不在本层伪造。
```

## 逐文件分析补充

### DCacheEccDetect/DCacheEccDetect.sv

- 控制与状态：第 10-41 行全部为组合连续赋值，无 `always`、无寄存器、无时钟或复位端口，
  与 G-COMB-STRUCTURE / R-COMB-NOCLK 的 inferred 行为一致；不存在状态保持、取消或背压路径。
- 位宽与语义：端口无裁剪；syndrome 5 位用于 32 位 one-hot 左移，随后只取 16 个数据位对应的
  Hamming 位置。校验矩阵逐列静态展开无差异，见下表。
- 门控与互斥：`io_correctable_0 = io_valid & uncorrectable_1 & ~uncorrectable_2` 中
  `uncorrectable_2 = ~uncorrectable_1 & |syndrome`，因此 `io_correctable` 与
  `io_uncorrectable` 不会同时为 1；`io_valid=0` 时两分类为 0，`errorMask` 由
  `io_correctable_0` 选择 0。
- 观察点：实际端口 `io_errorMask[15:0]`、`io_correctable`、`io_uncorrectable` 与规格
  三路输出一致；`io_errorMask` 只表达 16 个数据位，校验位/总奇偶位错误位置没有独立字段，
  与 OBS-PARITY-MASK 未决项一致。

| 编码位 | 静态 syndrome 列（十进制 Hamming 位置） | 设计规格 inferred 矩阵 |
|---|---|---|
| 0..15 | 3,5,6,7,9,10,11,12,13,14,15,17,18,19,20,21 | 一致 |
| 16..20 | 1,2,4,8,16 | 一致 |
| 21 | 0（总奇偶位，不进入 syndrome） | 一致 |

### DCacheEccDetect/DCacheEcc.scala

- `DCacheEccDetect` 第 36-40 行的组合门控与掩码选择在生成 RTL 第 23-41 行中均有对应结构；
  未发现 Scala 源与生成 RTL 在端口、位宽或控制分支上的静态分歧。
- `decoded` 来自未提供的 `utility.Code`，其 `correctable`、`uncorrectable`、
  `uncorrected`、`corrected` 的位级语义只能按生成 RTL 反推，保持 inferred；这是观察点
  OBS-ENC-LAYOUT / OBS-MASK-MAP / OBS-CLASS 的未证明来源，不另造候选。
- `DCacheEccCorrect` 的 tag 寄存与 data 组合路径依赖上层流水相位，且本工作区无实例化，
  不能由本文件单独判断时序错误；按责任边界作为上层承接项记录。

### DCacheEccDetect/BankedDataArray.scala

- 生产者位序与写侧对齐：`Cat(ecc, raw_data)` 和 `Cat(ecc, data)` 均为低位 16 位数据、
  高位 6 位校验；写侧 ECC 与数据使用同一 `io.write.valid` 寄存，未发现位宽或拍数错配。
- 消费者观察精度：readline 路径消费三路输出并寄存完整 `DCacheEccResult`；加载路径只消费
  两路分类位，形成 S-LOAD-MASK-UNUSED 的静态疑点。两处加载实例化的 `io_valid` 使用
  `RegNext(read_en/read_enable)` 与 SRAM 读返回寄存器对齐，静态上未见明显相位错位。
- 非本 DUT 范围：bank/way 仲裁、SRAM 读写时序、MBIST 路径与 readline 冲突控制由上层承接；
  本阶段只记录与 `DCacheEccDetect` 输入输出及 errorMask 消费相关的静态事实。

## 动态复核记录与未决项

1. **S-SYNDROME-HIGH（unconfirmed）**：已用当前已签发全量
   `results/20261225T112834Z-31991416` 的节点
   `tests/test_scenario_templates.py::test_class_mutex_invariant` 与 WaveInfo 实际波形
   （`results/20261225T112834Z-31991416/waveforms/main/dut-3.fst`，t=98 的 0x2AAAAA 与
   t=100 的 0x155555）核对：DUT 对 ≥3 比特翻转的奇总奇偶且 syndrome≥22 输入实际输出
   `correctable=1`、`uncorrectable=0`、`errorMask=0`，与静态推导一致。该观察属于 open 域
   特征化，不构成针对 active 要求的违约。缺失证据仍是设计负责人对 ≥3 比特翻转是否属于
   保证域及期望分类/掩码的权威合同与独立 oracle；取得后把 S-MULTI-BIT-OPEN 转为 active，
   在合法激励场景中补充独立 expected 比较与相邻 0/1/2 比特控制，再评估是否升级为 Bug。
   在此之前保持 `unconfirmed`，不重跑全量、不宣称 PASS/FAIL。
2. **S-LOAD-MASK-UNUSED（out-of-domain）**：现有原件已确认 `BankedDataArray` 加载路径两处
   实例化（578-585、897-904 行）未读取 `decoder.io.errorMask`，而 readline 路径（284-288 行）
   读取三路；本 DUT 端口已完整驱动 `io_errorMask` 且 active 单错掩码由全量 S-SEC-DATA-BIT
   96 次全字段比较覆盖。该问题承接 `BankedDataArray` 加载流水/`DCacheEccCorrect` 上层集成
   负责人，需补充加载侧消费者合同与实例化，再在上层/集成层面对合法单数据位错加载读核对
   数据纠正与 errorMask 绑定；本层无可用输入输出区分该上层需求。
3. **已观察但未列为候选**：`SramedDataArray` 第 619 行与 `BankedDataArray` 第 935 行
   readline div 地址寄存使能不同（`valid` vs `fire`），属上游不同缓存类型实现；在
   Decoupled 协议下地址在 `valid && !ready` 时应保持稳定，未证明会影响本 DUT 输入，不制造候选。
4. 本阶段未新增全量仿真，仅复用已签发全量原件与 WaveInfo 只读窗口完成候选动态复核；
   没有任何候选被登记为 `rtl` 或已确认 Bug，也没有把 open/上层承接项改写成 PASS。
