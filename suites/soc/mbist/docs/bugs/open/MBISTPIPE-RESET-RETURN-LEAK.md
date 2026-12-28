# MBISTPIPE-RESET-RETURN-LEAK — 复位后旧流水线返回仍可见

```ucv-bug
{
  "id": "MBISTPIPE-RESET-RETURN-LEAK",
  "title": "MbistPipeFrontend 复位后仍暴露复位前捕获的流水线返回标记",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/mbist_pipe_frontend/tests/test_mbist_functional.py::test_reset_suppresses_previously_captured_pipeline_return",
        "UCAgent toffee-ut:ut run 20261227T012618Z-ccd41d97: 14 PASS / 7 FAIL"
      ],
      "note": "FC-RESET-RESPONSE 仍为 open；保留真实 FAIL，不把候选复位合同写成已确认 RTL 缺陷"
    }
  ]
}
```

## 现象与独立预期

先捕获非零流水线返回 `0x35_1234_5678`，随后施加复位。复位期间 `mbist_outdata` 仍输出旧标记，而最小安全不变量要求旧请求不得在复位后继续表现为有效返回。

## 触发与复现

运行 `test_reset_suppresses_previously_captured_pipeline_return`。当前基线复跑结果为 `mbist_outdata` 期望 `0`、实测 `0x35_1234_5678`。

## 关闭条件

由设计负责人确认复位终态合同；若合同要求清除或无效，修复 `pipelineDataOutReg` 的复位/门控行为，并复跑原节点与 fresh-marker 对照。合同未确认前保持 open。
