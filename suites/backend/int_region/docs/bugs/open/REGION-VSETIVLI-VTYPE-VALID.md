# REGION-VSETIVLI-VTYPE-VALID — 合法 vsetivli 返回配置字段但 io_vtype_valid 为 0

```ucv-bug
{
  "id": "REGION-VSETIVLI-VTYPE-VALID",
  "title": "Region 对合法 vsetivli 输出正确 vtype 字段但不置 io_vtype_valid",
  "kind": "rtl",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "UCAgent Region toffee-ut:ut run 20261228T033154Z-9a8fbb0a: 10 PASS / 5 FAIL",
        "tests/test_vset.py::test_vsetivli_vtype_fields[0..2] FAIL: io_vtype_valid expected 1, actual 0",
        "Region/rtl/Region.sv and VSetUnit.sv: legal e8/e16/e32 vsetivli writes VL but vtype valid remains low"
      ]
    }
  ]
}
```

## 现象

复位释放后，经 `io_fromDispatch_3_0` 接受合法 `vsetivli`（e8/m1、e16/m1、e32/m1，
AVL=1）。在真实响应拍，执行结果、VL 写回和 `illegal=0` 已出现，但 `io_vtype_valid`
实测为 0；独立 Sail 语义要求配置字段有效并置位 valid。

## 证据与影响

当前 Region UCAgent 全量运行 `20261228T033154Z-9a8fbb0a` 对三个合法配置分别得到
`io_vtype_valid: expected 1, actual 0`。如果下游以 `io_vtype_valid` 作为 CSR 写使能，
合法向量配置不会提交。该问题只证明 Region 顶层配置有效接口违约，不推断下游 CSR 存储。

## 关闭条件

设计侧确认 `VSetUnit` 到 Region 顶层的 `io_vtype_valid` 门控并修复；验证侧复跑三个
合法配置、`vsetvli`/`vsetvl` 相邻控制及 `VSET-KEEP-OLD-VTYPE` 两个 fixed-VLMAX 节点，
确认配置有效位、VL 写回和非法分支同时满足独立 Sail 合同。
