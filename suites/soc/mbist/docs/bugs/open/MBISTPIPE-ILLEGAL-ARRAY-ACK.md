# MBISTPIPE-ILLEGAL-ARRAY-ACK — 非法阵列号仍产生请求和误确认

```ucv-bug
{
  "id": "MBISTPIPE-ILLEGAL-ARRAY-ACK",
  "title": "MbistPipeFrontend 对非法阵列号仍锁存请求并可能被未选 ack 确认",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/mbist_pipe_frontend/tests/test_mbist_functional.py::test_invalid_array_does_not_create_request_or_ack",
        "UCAgent toffee-ut:ut run 20261227T012618Z-ccd41d97: 14 PASS / 7 FAIL"
      ],
      "note": "FC-INVALID-ARRAY 为 open；需确认非法阵列的拒绝与副作用边界"
    }
  ]
}
```

## 现象与独立预期

输入 `array=0xF6`、`req=1` 时未命中任何合法阵列，但请求仍被锁存，并可由未选流水线 ack 形成顶层 `mbist_ack`。最小不变量要求非法阵列不得误选目标或产生确认副作用。

## 触发与复现

运行 `test_invalid_array_does_not_create_request_or_ack`。当前基线期望无请求、无 ack，实测请求寄存器保持且 `mbist_ack=1`。

## 关闭条件

确认非法阵列合同并补齐拒绝路径，复跑原节点与合法阵列对照。当前保持 open。
