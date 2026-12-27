# BUG-007 L3 Stash 首次请求的 AllowRetry 为零

```ucv-bug
{
  "id": "BUG-007",
  "title": "L3 Stash 首次请求的 AllowRetry 为零",
  "kind": "investigation",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "regress-t6P7O0 / logs/l2.log sha256 1aa362def5b8852f3c0ae43fe2000adaaf12b10bf50d4f40f3ccbe63f51a302e",
        "历史记录 BUG-001-CASE-001-chi-stash-allow-retry-zero / report.md sha256 1df16db8391fd17471e0982d4ce6c68c034cc51402b12484d7d33f74b064d519"
      ],
      "note": "保留比较差异，待复核适用范围。"
    }
  ]
}
```

## 复现条件与范围

使用 DefaultConfig 和种子 1 运行 `ucv run l2 --dut l2top --workers 4 --seed 1`，查看以下节点。

- `testbenches/l2top/tests/test_l3_stash_first_request.py::test_l3_stash_first_request[one]`

在单次 stash 请求中，首次非 PrefetchTgt 且没有预分配 P-Credit 的请求预期 AllowRetry=1，实测为 0。请核对该路径的协议类别、首发交易的信用条件以及完成响应的身份。

[验证合同](../../spec/verification/l2top.md) · [运行收据索引](../../../manifest/l2top.json)
