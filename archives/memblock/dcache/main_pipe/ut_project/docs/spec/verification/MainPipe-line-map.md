
# MainPipe 来源逐行映射

## 关联与残余

本次 `UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`；工作区没有登记为独立输入文档的原始需求文本，只有 RTL 源文件与候选功能点说明，不能按独立输入文档生成逐物理行忠实映射。

按 `guide_doc/ut_stages.md` 的规则“未发现可逐物理行审阅的原始文档时，只跳过逐行映射；规格复核仍核对功能点、检查点与现有依据”，本文件显式记录逐行映射不适用及依据，不伪造来源行。

候选功能点文档（`MainPipe/design__functional-points-main-pipe.md`）与设计规格（`ut_project/docs/spec/design/MainPipe.md`）的语义核对见设计规格第 8 节复核记录与验证规格正文；它们是本轮候选来源，不提升为 `confirmed` 独立来源。

```yaml
kind: line_map
dut: MainPipe
sources: []
```
