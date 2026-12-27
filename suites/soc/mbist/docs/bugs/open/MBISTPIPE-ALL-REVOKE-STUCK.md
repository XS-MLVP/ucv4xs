# MBISTPIPE-ALL-REVOKE-STUCK — 撤销全选后读写选通仍保持

```ucv-bug
{
  "id": "MBISTPIPE-ALL-REVOKE-STUCK",
  "title": "MbistPipeFrontend 撤销 all/req 后仍保持全选读写使能",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "testbenches/mbist_pipe_frontend/tests/test_mbist_functional.py::test_all_broadcast_and_deassertion",
        "UCAgent toffee-ut:ut run 20261227T012618Z-ccd41d97: 14 PASS / 7 FAIL"
      ],
      "note": "FC-ALL-BROADCAST 的保持与撤销合同仍为 open"
    }
  ]
}
```

## 现象与独立预期

`all=1` 广播后撤销 `all/req/readen/writeen`，`allReg`、`renReg`、`wenReg` 仍为 1，全部端点的读写选通持续有效。最小不变量要求撤销请求后不得继续保持读写选通。

## 触发与复现

运行 `test_all_broadcast_and_deassertion`。当前基线在撤销拍仍观察到全选及读写寄存器保持。

## 关闭条件

确认全选广播的保持、撤销和优先级合同，修复撤销路径并复跑原节点。当前保持 open。
