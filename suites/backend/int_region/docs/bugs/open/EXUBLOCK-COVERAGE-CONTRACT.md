# EXUBLOCK-COVERAGE-CONTRACT — 功能用例通过但原生覆盖与独立合同未闭环

```ucv-bug
{
  "id": "EXUBLOCK-COVERAGE-CONTRACT",
  "title": "ExuBlock 36 个功能用例通过，但原生覆盖零点和独立合同缺口阻止交付闭环",
  "kind": "verification",
  "versions": [
    {
      "baseline": "public-9b0eeb0a5",
      "status": "open",
      "evidence": [
        "UCAgent ExuBlock toffee-ut:ut run 20261227T041809Z-6c0d2b8b: 36 PASS, stage 35 INCOMPLETE",
        "ExuBlock native coverage: line 79.20%, branch 57.65%, toggle 64.95%; 63780 zero points and 10113 gap groups",
        "UCAgent ExuBlock tests/test_core_expansion.py"
      ]
    }
  ]
}
```

## 现象

当前基线真实运行 36 个用例全部 PASS，功能覆盖 8 组/56 bin 为 100%，但阶段 35 因
原生覆盖未闭环停止。剩余零点集中在 Mul 内部变量部分积、ExeUnitImp_6 clock-gate
TE、CSR/外围内部状态以及未展开的合法操作分支；另有 10,113 个 gap 组。

## 证据与边界

`I2F FLI` 的立即数编码/表常数没有独立合同，raw imm=2 的 Zfa 预期与 RTL 实测不一致，
不能判定是测试编码还是 RTL 表缺陷。非 VSet 执行单元的 10 条要求仍为 inferred，
非默认 oldVType 也没有可驱动的顶层输入。上述问题不等于已确认 RTL 缺陷，但也不允许
把 36 个 PASS 表述为 ExuBlock 全量通过。

## 关闭条件

设计/架构负责人补充 I2F FLI 立即数编码与表常数、Mul 内部部分积/clock-gate TE 的
观察或合同、非 VSet 独立合同和 DefaultConfig VLEN 依据；验证侧再针对受影响范围补
用例或记录有依据的 justified 排除，复跑全量并核对覆盖。当前保留 `INCOMPLETE`。
