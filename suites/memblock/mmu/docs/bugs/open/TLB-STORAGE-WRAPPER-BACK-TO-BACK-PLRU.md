# TLB-STORAGE-WRAPPER-BACK-TO-BACK-PLRU — 背靠背回填复用陈旧 tree-PLRU victim

```ucv-bug
{
  "id": "TLB-STORAGE-WRAPPER-BACK-TO-BACK-PLRU",
  "title": "TlbStorageWrapper 连续回填时使用 touch 更新前的 PLRU victim，覆盖前一条翻译",
  "kind": "rtl",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "UCAgent TlbStorageWrapper / tests/test_reset_and_replace.py::test_back_to_back_refills_use_updated_victim",
        "UCAgent toffee-ut:ut run 20261227T185524Z-261f066c: 24 PASS / 1 FAIL",
        "waveform obs-8a20db9a6edd4b31ae42cf45fbc4d725, window [4,20), at_time=13"
      ]
    }
  ]
}
```

## 现象与独立预期

复位后连续四个上升沿驱动四笔合法回填，VPN 为 `0x38000..0x38003`。独立
tree-PLRU 模型预期 victim 序列为 `0, 32, 16, 40`，四笔条目均应保留并可命中。
当前基线在背靠背回填时使用 touch 更新前的 `wayIdx`：第二笔覆盖第一笔的 way，
第四笔覆盖第三笔的 way；随后查找 `VPN 0x38000` 期望 `hit=1`、实测 `hit=0`。

## 触发与复现

运行 `test_back_to_back_refills_use_updated_victim`。同轮间隔一拍回填的
`test_tree_plru_sequence_covers_all_48_ways` 通过，说明单笔回填、PLRU 初始序列和
后续查找本身可用。UCAgent 波形在 `t=13` 确认 `v_0=1`、`v_32=1`、`v_16=0`，
且 `io_r_resp_0_bits_hit=0`，与 PLRU touch 延迟一拍吻合。

## 根因与关闭条件

`TlbStorageWrapper` 的 `refill_idx_state_reg` 在时钟沿消费延迟后的
`touch_ways_valid`，而下一笔回填的 `wayIdx` 来自该寄存器当前值，导致背靠背
回填看到旧 victim。候选修复是让下一笔回填使用上一笔 touch 更新后的结果，或由
设计负责人明确并实现上游禁止背靠背回填的合同。修复后复跑原节点、48-way 间隔
回填序列和单笔回填可见性对照；确认前保持 open。
