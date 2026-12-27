# MBISTPIPE-PIPE-SWITCH-STALE-RETURN — 切换流水线时确认拍数据错配

```ucv-bug
{
  "id": "MBISTPIPE-PIPE-SWITCH-STALE-RETURN",
  "title": "MbistPipeFrontend 从 p0 切换 p2 时 ack 拍未携带当前返回标记",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/mbist_pipe_frontend/tests/test_mbist_functional.py::test_pipeline_return_switch_requires_current_identity",
        "UCAgent toffee-ut:ut run 20261227T012618Z-ccd41d97: 14 PASS / 7 FAIL"
      ],
      "note": "FC-PIPE-RETURN 细节为 open；最小身份不变量要求 ack 与当前数据配对"
    }
  ]
}
```

## 现象与独立预期

p0 返回后无复位切换到 p2，p2 在确认拍 ack 已成立，但顶层 `mbist_outdata` 为 0，当前目标标记下一拍才出现。最小不变量要求确认拍携带当前事务的返回标记，或由合同明确允许并配对延迟。

## 触发与复现

运行 `test_pipeline_return_switch_requires_current_identity`。当前基线期望 `0x2A_3333_4444`，实测 `0`。

## 关闭条件

确认返回选择与确认相位合同，修复选择/寄存时序并复跑原节点及背靠背对照。当前保持 open。
