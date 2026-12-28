# MBISTPIPE-REVOKE-WRITEEN-LEAK — 撤销请求后写使能仍残留

```ucv-bug
{
  "id": "MBISTPIPE-REVOKE-WRITEEN-LEAK",
  "title": "MbistPipeFrontend 写请求撤销后 pipeline10_writeen 仍保持",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/mbist_pipe_frontend/tests/test_mbist_functional.py::test_backpressure_hold_resume_and_release",
        "UCAgent toffee-ut:ut run 20261227T012618Z-ccd41d97: 14 PASS / 7 FAIL"
      ],
      "note": "FC-BACKPRESSURE 的保持与撤销合同仍为 open"
    }
  ]
}
```

## 现象与独立预期

阵列 `0x24` 的写请求在背压后完成并撤销 `req/writeen`，但 `wenReg` 与 `toNextPipeline_10_writeen` 仍为 1。最小不变量要求请求撤销后写选通停止，背压期间才允许保持。

## 触发与复现

运行 `test_backpressure_hold_resume_and_release`。当前基线撤销拍期望写使能为 0，实测为 1。

## 关闭条件

确认背压保持与撤销合同，修复 `wenReg` 清除或请求门控，并复跑原节点及背压正对照。当前保持 open。
