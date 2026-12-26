

# Uncache 来源逐行映射

## 关联与残余

本文件按实际工作区路径 Uncache/design__uncache.md 与 Uncache/verification__uncache.md 记录非空物理行的归类；两文件均为工作区已有草稿，ut_project/results/input_inventory.json 的 documents 为空，因此映射只声明这些来源行与已声明 checkpoint 或 IGNORE 的关联，不把草稿内容提升为 confirmed 独立合同。空白行不承载行为或接口约束，不列出；各映射段均不超过 100 物理行。

```yaml
kind: line_map
dut: Uncache
sources:
  - path: Uncache/design__uncache.md
    lines:
      - start: 1
        end: 1
        checkpoint: IGNORE
        reason: "文档标题，不含 DUT 行为或接口约束。"
      - start: 3
        end: 3
        checkpoint: IGNORE
        reason: "草稿状态与基线说明，不含 DUT 行为或接口约束。"
      - start: 5
        end: 5
        checkpoint: IGNORE
        reason: "章节标题，正文为 TODO，未给出具体职责合同。"
      - start: 7
        end: 7
        checkpoint: IGNORE
        reason: "占位 TODO，未给出可检验要求。"
      - start: 9
        end: 9
        checkpoint: IGNORE
        reason: "章节标题，正文为 TODO，接口与合法域合同尚未给出。"
      - start: 11
        end: 11
        checkpoint: IGNORE
        reason: "占位 TODO，未给出可检验要求。"
      - start: 13
        end: 13
        checkpoint: IGNORE
        reason: "章节标题，正文未给出具体行为要求。"
      - start: 15
        end: 15
        checkpoint: IGNORE
        reason: "编写说明，未给出可检验的具体要求。"
      - start: 17
        end: 17
        checkpoint: IGNORE
        reason: "章节标题，无具体约束内容。"
      - start: 19
        end: 19
        checkpoint: IGNORE
        reason: "占位 TODO，规格来源与 review 结论尚未给出。"
      - start: 20
        end: 20
        checkpoint: C-DUT-IDENTITY
        reason: "切分与硬件绑定章节标题，承载 DUT 身份与来源映射。"
      - start: 22
        end: 22
        checkpoint: C-DUT-IDENTITY
        reason: "给出逻辑身份 dcache/uncache 与生成 top Uncache。"
      - start: 24
        end: 24
        checkpoint: C-DUT-IDENTITY
        reason: "给出源码位置 src/main/scala/xiangshan/cache/dcache/Uncache.scala:204。"
      - start: 26
        end: 26
        checkpoint: C-DUT-IDENTITY
        reason: "给出实例样本 XSTop.core_with_l2.core.memBlock.inner_uncache。"
      - start: 28
        end: 28
        checkpoint: C-DUT-IDENTITY
        reason: "给出绑定样本、父实例与 workspace 登记说明。"
      - start: 30
        end: 30
        checkpoint: C-DUT-IDENTITY
        reason: "明确仅确认设计身份与来源切点，接口、合法域与行为合同待评审，界定身份与范围核对。"
  - path: Uncache/verification__uncache.md
    lines:
      - start: 1
        end: 1
        checkpoint: IGNORE
        reason: "文档标题，不含 DUT 行为或接口约束。"
      - start: 3
        end: 3
        checkpoint: IGNORE
        reason: "草稿与实现状态说明，不含具体行为要求。"
      - start: 5
        end: 5
        checkpoint: IGNORE
        reason: "章节标题，正文为 TODO。"
      - start: 7
        end: 7
        checkpoint: IGNORE
        reason: "占位 TODO，无具体内容。"
      - start: 9
        end: 9
        checkpoint: IGNORE
        reason: "章节标题，映射表为空。"
      - start: 11
        end: 11
        checkpoint: IGNORE
        reason: "空表头，无任何要求到验证项的记录。"
      - start: 13
        end: 13
        checkpoint: IGNORE
        reason: "空表格式分隔行，无行为内容。"
      - start: 14
        end: 14
        checkpoint: IGNORE
        reason: "章节标题，正文为 TODO。"
      - start: 16
        end: 16
        checkpoint: IGNORE
        reason: "占位 TODO，无完成条件内容。"
      - start: 17
        end: 17
        checkpoint: IGNORE
        reason: "接入状态章节标题。"
      - start: 19
        end: 19
        checkpoint: IGNORE
        reason: "实现接入状态说明，不构成 DUT 行为或合法域要求；身份绑定引至设计规格。"
      - start: 21
        end: 21
        checkpoint: C-DUT-IDENTITY
        reason: "声明本 DUT 负责自身合同、父级负责跨接口协作的范围边界及未验证状态，属范围与身份核对。"
```
