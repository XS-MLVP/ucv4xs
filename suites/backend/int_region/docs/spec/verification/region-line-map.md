
# Region 来源逐行映射

## 关联与残余

本次对输入盘点中的 6 份文本资料逐个覆盖物理行，所有区间均不超过 100 行。`Region/vext_vset_insts.sail.md` 是独立架构语义来源；`Region/chisel.md` 和 `Region/vset-investigation.md` 内的源码片段只提供实现意图或调查入口，不替代独立合同。`execute_vsetvl_type` 等行同时包含合法性、VL 与 vtype 写入等多个子承诺，本表以主要关联检查点归类，完整的独立承诺仍由设计规格中的 FC/CK 分开追踪。

```yaml
kind: line_map
dut: Region
sources:
  - path: Region/README.md
    lines:
      - start: 1
        end: 4
        checkpoint: IGNORE
        reason: 仅为工程标题和任务概述，不含可判定的 DUT 行为条款
  - path: Region/chisel.md
    lines:
      - start: 1
        end: 100
        checkpoint: CK-REGION-SCHED-META
      - start: 101
        end: 200
        checkpoint: CK-REGION-SCHED-META
      - start: 201
        end: 300
        checkpoint: CK-REGION-SCHED-META
      - start: 301
        end: 400
        checkpoint: CK-REGION-SCHED-META
      - start: 401
        end: 500
        checkpoint: CK-REGION-SCHED-META
      - start: 501
        end: 600
        checkpoint: CK-REGION-SCHED-META
      - start: 601
        end: 700
        checkpoint: CK-REGION-SCHED-META
      - start: 701
        end: 800
        checkpoint: CK-REGION-SCHED-META
      - start: 801
        end: 900
        checkpoint: CK-REGION-SCHED-META
      - start: 901
        end: 1000
        checkpoint: CK-REGION-SCHED-META
      - start: 1001
        end: 1100
        checkpoint: CK-REGION-SCHED-META
      - start: 1101
        end: 1186
        checkpoint: CK-REGION-SCHED-META
  - path: Region/design.md
    lines:
      - start: 1
        end: 30
        checkpoint: IGNORE
        reason: 仅为待填草稿及切分/版本身份说明，未给出独立接口或行为合同
  - path: Region/verification.md
    lines:
      - start: 1
        end: 21
        checkpoint: IGNORE
        reason: 仅为验证草稿与接入状态，不包含可执行判据或独立 expected
  - path: Region/vext_vset_insts.sail.md
    lines:
      - start: 1
        end: 1
        checkpoint: IGNORE
        reason: 仅说明 Sail 来源、适用范围与版本，不含行为条款
      - start: 2
        end: 17
        checkpoint: CK-VSET-VTYPE
      - start: 18
        end: 60
        checkpoint: CK-VSET-VTYPE
      - start: 61
        end: 82
        checkpoint: CK-VSET-INVALID
      - start: 83
        end: 96
        checkpoint: CK-VSET-VL-AVL
      - start: 97
        end: 128
        checkpoint: CK-VSET-FIXED-MISMATCH
      - start: 129
        end: 151
        checkpoint: CK-VSET-VL-AVL
      - start: 152
        end: 177
        checkpoint: CK-VSET-FIXED-SAME
      - start: 178
        end: 203
        checkpoint: CK-VSET-FIXED-SAME
      - start: 204
        end: 222
        checkpoint: CK-VSET-VL-AVL
  - path: Region/vset-investigation.md
    lines:
      - start: 1
        end: 3
        checkpoint: CK-VSET-FIXED-SAME
      - start: 4
        end: 103
        checkpoint: CK-VSET-INVALID
      - start: 104
        end: 203
        checkpoint: CK-VSET-INVALID
      - start: 204
        end: 303
        checkpoint: CK-VSET-INVALID
      - start: 304
        end: 403
        checkpoint: CK-VSET-INVALID
      - start: 404
        end: 440
        checkpoint: CK-VSET-INVALID
      - start: 441
        end: 540
        checkpoint: CK-VSET-FIXED-SAME
      - start: 541
        end: 614
        checkpoint: CK-VSET-FIXED-SAME
      - start: 615
        end: 714
        checkpoint: CK-VSET-FIXED-SAME
      - start: 715
        end: 814
        checkpoint: CK-VSET-FIXED-SAME
      - start: 815
        end: 914
        checkpoint: CK-VSET-FIXED-SAME
      - start: 915
        end: 1014
        checkpoint: CK-VSET-FIXED-SAME
      - start: 1015
        end: 1114
        checkpoint: CK-VSET-FIXED-SAME
      - start: 1115
        end: 1214
        checkpoint: CK-VSET-FIXED-SAME
      - start: 1215
        end: 1314
        checkpoint: CK-VSET-FIXED-SAME
      - start: 1315
        end: 1414
        checkpoint: CK-VSET-FIXED-SAME
      - start: 1415
        end: 1514
        checkpoint: CK-VSET-FIXED-SAME
      - start: 1515
        end: 1614
        checkpoint: CK-VSET-FIXED-SAME
      - start: 1615
        end: 1714
        checkpoint: CK-VSET-FIXED-SAME
      - start: 1715
        end: 1796
        checkpoint: CK-VSET-FIXED-SAME
      - start: 1797
        end: 1896
        checkpoint: CK-VSET-VTYPE
      - start: 1897
        end: 1996
        checkpoint: CK-VSET-VTYPE
      - start: 1997
        end: 2005
        checkpoint: CK-VSET-VTYPE
```

## 未覆盖承诺与说明

映射完成只证明原始文本中的片段已建立追溯，不证明实现已经通过。`Region/chisel.md` 所指示的调度延迟、重放、取消和系统协作没有独立协议合同，仍关联到未决的 `CK-REGION-SCHED-META`。`Region/vset-investigation.md` 首段明确是 directed investigation，不是设计 sign-off；其中关于旧 `vtype` 的假设必须由真实 Region 顶层运行和独立 Sail 语义决定。
