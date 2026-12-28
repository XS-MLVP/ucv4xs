# MBISTPIPE-UNSELECTED-ACK-COMPLETE — 未选流水线 ack 误完成当前请求

```ucv-bug
{
  "id": "MBISTPIPE-UNSELECTED-ACK-COMPLETE",
  "title": "MbistPipeFrontend 当前请求被未选流水线 ack 提前完成",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/mbist_pipe_frontend/tests/test_mbist_functional.py::test_unselected_pipeline_ack_does_not_complete",
        "UCAgent toffee-ut:ut run 20261227T012618Z-ccd41d97: 14 PASS / 7 FAIL"
      ],
      "note": "FC-ACK-COMPLETION 为 open；按最小身份不变量保留 FAIL"
    }
  ]
}
```

## 现象与独立预期

对阵列 0 发出请求后，目标 pipeline 0 尚未 ack，仅 pipeline 2 拉高 ack 时顶层 `mbist_ack` 已变为 1。独立身份预期要求只有当前选中目标可以完成当前请求。

## 触发与复现

运行 `test_unselected_pipeline_ack_does_not_complete`。当前基线在未选 ack 拍得到 `mbist_ack=1`，期望为 0。

## 关闭条件

确认 ack 聚合合同并按当前选择隔离；复跑原节点与目标 ack 正对照。当前保持 open。
