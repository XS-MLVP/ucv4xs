
# MbistPipeFrontend 来源逐行映射

## 关联与残余

本次对启动盘点列出的三份提供文档逐非空物理行归类。三文档均未给出可确认的具体接口、功能区或时序行为；它们只登记工程身份、草稿状态、TODO 和验证流程，因此没有功能行可诚实映射到 `CK-*`。所有功能检查点的来源仍是生成 RTL 候选与待补齐的独立合同。

```yaml
kind: line_map
dut: MbistPipeFrontend
sources:
  - path: MbistPipeFrontend/README.md
    lines:
      - start: 1
        end: 1
        checkpoint: IGNORE
        reason: "文档标题仅标识 DUT，不包含可观察功能或接口约束。"
      - start: 2
        end: 2
        checkpoint: IGNORE
        reason: "基线名与配置名是版本元数据，不定义 DUT 行为。"
      - start: 3
        end: 3
        checkpoint: IGNORE
        reason: "任务目标文字要求评审和建立验证，没有具体功能承诺；其实现映射见设计规格和后续验证规格。"
      - start: 4
        end: 4
        checkpoint: IGNORE
        reason: "验收原则禁止以结构或历史结果代替合同，属于流程约束而非本 DUT 端口行为。"
  - path: MbistPipeFrontend/design.md
    lines:
      - start: 1
        end: 1
        checkpoint: IGNORE
        reason: "文档标题仅标识设计资料。"
      - start: 3
        end: 3
        checkpoint: IGNORE
        reason: "草稿状态和基继承说明是资料元数据，不是功能要求。"
      - start: 5
        end: 5
        checkpoint: IGNORE
        reason: "章节标题没有独立可观察行为。"
      - start: 7
        end: 7
        checkpoint: IGNORE
        reason: "TODO 未提供职责或上下游合同；缺项已在设计规格标为待确认。"
      - start: 9
        end: 9
        checkpoint: IGNORE
        reason: "章节标题没有独立可观察行为。"
      - start: 11
        end: 11
        checkpoint: IGNORE
        reason: "TODO 未提供端口、配置或合法输入约束；缺项已在设计规格标为待确认。"
      - start: 13
        end: 13
        checkpoint: IGNORE
        reason: "章节标题没有独立可观察行为。"
      - start: 15
        end: 15
        checkpoint: IGNORE
        reason: "这是通用规格编写提醒，没有规定 reset、redirect、异常或不变量的具体期望。"
      - start: 17
        end: 17
        checkpoint: IGNORE
        reason: "章节标题没有独立可观察行为。"
      - start: 19
        end: 19
        checkpoint: IGNORE
        reason: "TODO 明确缺少独立来源和 review 结论，不作为功能依据。"
      - start: 20
        end: 30
        checkpoint: IGNORE
        reason: "身份、源码位置、实例、旧基线绑定和资料缺口属于版本与切分元数据；最后一行明确独立行为合同仍待评审，没有可确认的具体功能承诺。"
  - path: MbistPipeFrontend/verification.md
    lines:
      - start: 1
        end: 1
        checkpoint: IGNORE
        reason: "文档标题仅标识验证资料。"
      - start: 3
        end: 3
        checkpoint: IGNORE
        reason: "草稿状态说明验证未实现，不定义 DUT 功能。"
      - start: 5
        end: 5
        checkpoint: IGNORE
        reason: "章节标题没有独立可观察行为。"
      - start: 7
        end: 7
        checkpoint: IGNORE
        reason: "TODO 未提供范围或假设；缺项由设计规格的 open 项记录。"
      - start: 9
        end: 9
        checkpoint: IGNORE
        reason: "章节标题没有独立可观察行为。"
      - start: 11
        end: 12
        checkpoint: IGNORE
        reason: "空表头与分隔线没有具体要求行，不能据此建立检查映射。"
      - start: 14
        end: 14
        checkpoint: IGNORE
        reason: "章节标题没有独立可观察行为。"
      - start: 16
        end: 16
        checkpoint: IGNORE
        reason: "TODO 未提供完成条件或缺口内容。"
      - start: 17
        end: 17
        checkpoint: IGNORE
        reason: "接入状态日期标题是历史元数据。"
      - start: 19
        end: 19
        checkpoint: IGNORE
        reason: "该行描述旧工程接入状态和缺项，不是可确认的 DUT 行为。"
      - start: 21
        end: 21
        checkpoint: IGNORE
        reason: "该行规定跨接口责任和未执行状态，属于验证流程边界；没有具体阵列、握手、位宽或时序条款。"
```

## 复核结论

三份资料中不存在可映射到 `CK-*` 的具体功能条款，因此任何要求都不能仅凭这些文档标为 `confirmed`。后续若提供包含真实合同的新版本，须重新盘点并改写对应行映射。
