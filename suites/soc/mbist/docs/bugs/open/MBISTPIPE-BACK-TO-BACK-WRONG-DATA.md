# MBISTPIPE-BACK-TO-BACK-WRONG-DATA — 背靠背第二笔确认数据为零

```ucv-bug
{
  "id": "MBISTPIPE-BACK-TO-BACK-WRONG-DATA",
  "title": "MbistPipeFrontend 背靠背第二笔请求在 ack 拍返回零而非目标标记",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/mbist_pipe_frontend/tests/test_mbist_functional.py::test_response_phase_and_back_to_back_pairing",
        "UCAgent toffee-ut:ut run 20261227T012618Z-ccd41d97: 14 PASS / 7 FAIL"
      ],
      "note": "FC-RESPONSE-PHASE 为 open；按 ack 与数据身份配对不变量保留 FAIL"
    }
  ]
}
```

## 现象与独立预期

第一笔 p0 返回正确；下一拍切换 p2 并立即 ack，第二笔在确认拍返回 0，目标标记 `0x22_6677_8899` 延后出现。独立预期要求第二笔 ack 与第二笔数据身份在同一完成窗口配对。

## 触发与复现

运行 `test_response_phase_and_back_to_back_pairing`。当前基线第二笔期望 `0x22_6677_8899`，实测 `0`。

## 关闭条件

确认背靠背返回相位合同，修复返回选择滞后并复跑原节点与单笔正对照。当前保持 open。
